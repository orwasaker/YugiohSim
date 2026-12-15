extends Node

const AnimeCardImages = preload("res://anime_card_images.gd")
const SOURCE := "https://images.ygoprodeck.com/images/cards/%d.jpg"
const DIRECTORY := "user://hd_card_images"
const MIN_SIZE := Vector2i(400, 580)
const HD_SIZE := Vector2i(600, 850)
const MAX_PENDING := 64
const REQUEST_GAP_MS := 350
const NETWORK_RETRY_MS := 30000
const REJECTIONS := "user://rejected_card_artwork.cfg"
const BARREL_DRAGON_ANIME := 511000769

var http := HTTPRequest.new()
var anime_images := AnimeCardImages.new()
var pending: Dictionary = {}
var unavailable: Dictionary = {}
var textures: Dictionary = {}
var active := 0
var next_request_at := 0
var online := true
var rejections := ConfigFile.new()


func _ready() -> void:
	set_process(false)
	http.timeout = 8.0
	http.body_size_limit = 2 * 1024 * 1024
	http.max_redirects = 0
	add_child(http)
	http.request_completed.connect(finish)
	online = DirAccess.make_dir_recursive_absolute(DIRECTORY) == OK
	rejections.load(REJECTIONS)


func is_rejected(card: Dictionary) -> bool:
	var code := int(card.id)
	var default := code == BARREL_DRAGON_ANIME and not bool(card.get("artwork_selected", false))
	return bool(rejections.get_value("cards", str(code), default))


func toggle_rejection(card: Dictionary) -> bool:
	var code := int(card.id)
	var old := is_rejected(card)
	rejections.set_value("cards", str(code), not old)
	if rejections.save(REJECTIONS) != OK:
		rejections.set_value("cards", str(code), old)
		return false
	if active == code:
		http.cancel_request()
		active = 0
	pending.erase(code)
	textures.erase(code)
	unavailable.erase(code)
	return true


func artwork(code: int, local: Texture2D, back: Texture2D, anime_name := "",
		make_fallback := Callable()) -> Texture2D:
	var size := Vector2i(local.get_size()) if local != null else Vector2i.ZERO
	var unofficial := not anime_name.is_empty()
	if not online or code <= 0 or (not unofficial and (code > 99999999 or is_hd(size))):
		return make_fallback.call(null) if local == null and make_fallback.is_valid() else local
	var saved: WeakRef = textures.get(code)
	var existing := saved.get_ref() as Texture2D if saved != null else null
	if existing != null:
		return existing
	var path := cache_path(code, unofficial)
	if FileAccess.file_exists(path):
		var cached := Image.load_from_file(path)
		if cached != null and (AnimeCardImages.is_card_image(cached.get_size()) if unofficial else improves(cached, size)):
			var texture := ImageTexture.create_from_image(cached)
			remember(code, texture)
			return texture
	if unavailable.has(code):
		return make_fallback.call(null) if local == null and make_fallback.is_valid() else local
	if not pending.has(code) and pending.size() >= MAX_PENDING:
		return local
	var query := anime_images.lookup(anime_name) if unofficial else {}
	if unofficial and query.is_empty():
		return make_fallback.call(null) if local == null and make_fallback.is_valid() else local
	var fallback := local if local != null else back
	if fallback == null:
		return null
	# Each pending card owns its texture so a download cannot alter another card
	# that shares the same fallback art, including a face-down card.
	var display := ImageTexture.create_from_image(fallback.get_image())
	remember(code, display)
	if not pending.has(code):
		pending[code] = {"size": size, "query": query, "urls": [], "fallback": make_fallback}
	set_process(true)
	return display


func remember(code: int, texture: Texture2D) -> void:
	if textures.size() >= 256:
		for old_code in textures.keys():
			if textures[old_code].get_ref() == null:
				textures.erase(old_code)
	textures[code] = weakref(texture)


func _process(_delta: float) -> void:
	if active != 0:
		return
	if pending.is_empty():
		set_process(false)
		return
	var now := Time.get_ticks_msec()
	if now < next_request_at:
		return
	active = int(pending.keys()[0])
	next_request_at = now + REQUEST_GAP_MS
	var entry: Dictionary = pending[active]
	var url := SOURCE % active
	if not entry.query.is_empty():
		url = str(entry.urls[0]) if not entry.urls.is_empty() else AnimeCardImages.API % str(entry.query.prefix).uri_encode()
	if http.request(url) != OK:
		next_request_at = now + NETWORK_RETRY_MS
		active = 0


func finish(result: int, status: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	var code := active
	active = 0
	if not pending.has(code):
		return
	if (status == 0 and result != HTTPRequest.RESULT_BODY_SIZE_LIMIT_EXCEEDED) or status == 429 or status >= 500:
		next_request_at = Time.get_ticks_msec() + NETWORK_RETRY_MS
		# Try the other visible cards first if the failure is specific to this one.
		var entry: Dictionary = pending[code]
		pending.erase(code)
		pending[code] = entry
		return
	var entry: Dictionary = pending[code]
	var unofficial: bool = not entry.query.is_empty()
	var succeeded := result == HTTPRequest.RESULT_SUCCESS and status == 200
	if unofficial and entry.urls.is_empty():
		if succeeded:
			entry.urls = anime_images.candidates(JSON.parse_string(body.get_string_from_utf8()), entry.query)
			if not entry.urls.is_empty():
				return
		finish_request(code, true)
		return
	if status == 403:
		next_request_at = Time.get_ticks_msec() + NETWORK_RETRY_MS
	var picture := Image.new()
	if succeeded:
		if unofficial and body.size() >= 4 and body[0] == 137 and body[1] == 80:
			succeeded = picture.load_png_from_buffer(body) == OK
		elif unofficial and body.size() >= 12 and body.slice(8, 12).get_string_from_ascii() == "WEBP":
			succeeded = picture.load_webp_from_buffer(body) == OK
		else:
			succeeded = picture.load_jpg_from_buffer(body) == OK
		succeeded = succeeded and (AnimeCardImages.is_card_image(picture.get_size()) if unofficial else improves(picture, entry.size))
	if not succeeded:
		if unofficial:
			entry.urls.pop_front()
			if not entry.urls.is_empty():
				return
		finish_request(code, true)
		return
	finish_request(code)
	var path := cache_path(code, unofficial)
	var temporary := path + ".tmp"
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file != null:
		file.store_buffer(picture.save_png_to_buffer() if unofficial else body)
		file.close()
		if DirAccess.rename_absolute(temporary, path) != OK:
			DirAccess.remove_absolute(temporary)
	var target: WeakRef = textures.get(code)
	var display := target.get_ref() as ImageTexture if target != null else null
	if display != null:
		display.set_image(picture)


func finish_request(code: int, missing := false) -> void:
	var entry: Dictionary = pending[code]
	pending.erase(code)
	unavailable[code] = true
	if missing and entry.size == Vector2i.ZERO and entry.fallback.is_valid():
		var target: WeakRef = textures.get(code)
		var display := target.get_ref() as ImageTexture if target != null else null
		if display != null:
			entry.fallback.call(display)


static func cache_path(code: int, unofficial := false) -> String:
	return DIRECTORY.path_join("%d.%s" % [code, "png" if unofficial else "jpg"])


static func is_hd(size: Vector2i) -> bool:
	return size.x >= HD_SIZE.x and size.y >= HD_SIZE.y


static func improves(picture: Image, size: Vector2i) -> bool:
	var candidate := picture.get_size()
	return candidate.x >= MIN_SIZE.x and candidate.y >= MIN_SIZE.y \
		and candidate.x > size.x and candidate.y > size.y \
		and candidate.x >= candidate.y * 0.6 and candidate.x <= candidate.y * 0.8
