extends Node

const SOURCE := "https://images.ygoprodeck.com/images/cards/%d.jpg"
const DIRECTORY := "user://hd_card_images"
const MIN_SIZE := Vector2i(400, 580)
const HD_SIZE := Vector2i(600, 850)
const MAX_PENDING := 64
const REQUEST_GAP_MS := 350
const NETWORK_RETRY_MS := 30000

var http := HTTPRequest.new()
var pending: Dictionary = {}
var unavailable: Dictionary = {}
var textures: Dictionary = {}
var active := 0
var next_request_at := 0
var online := true


func _ready() -> void:
	set_process(false)
	http.timeout = 8.0
	http.body_size_limit = 2 * 1024 * 1024
	http.max_redirects = 0
	add_child(http)
	http.request_completed.connect(finish)
	online = DirAccess.make_dir_recursive_absolute(DIRECTORY) == OK


func artwork(code: int, local: Texture2D, back: Texture2D) -> Texture2D:
	var size := Vector2i(local.get_size()) if local != null else Vector2i.ZERO
	if code <= 0 or code > 99999999 or is_hd(size) or not online:
		return local
	var saved: WeakRef = textures.get(code)
	var existing := saved.get_ref() as Texture2D if saved != null else null
	if existing != null:
		return existing
	var path := cache_path(code)
	if FileAccess.file_exists(path):
		var cached := Image.load_from_file(path)
		if cached != null and improves(cached, size):
			var texture := ImageTexture.create_from_image(cached)
			remember(code, texture)
			return texture
	if unavailable.has(code):
		return local
	if not pending.has(code) and pending.size() >= MAX_PENDING:
		return local
	var fallback := local if local != null else back
	if fallback == null:
		return null
	# Each pending card owns its texture so a download cannot alter another card
	# that shares the same fallback art, including a face-down card.
	var display := ImageTexture.create_from_image(fallback.get_image())
	remember(code, display)
	pending[code] = size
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
	if http.request(SOURCE % active) != OK:
		next_request_at = now + NETWORK_RETRY_MS
		active = 0


func finish(result: int, status: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	var code := active
	active = 0
	if (status == 0 and result != HTTPRequest.RESULT_BODY_SIZE_LIMIT_EXCEEDED) or status == 429 or status >= 500:
		next_request_at = Time.get_ticks_msec() + NETWORK_RETRY_MS
		# Try the other visible cards first if the failure is specific to this one.
		var size: Vector2i = pending[code]
		pending.erase(code)
		pending[code] = size
		return
	var minimum: Vector2i = pending[code]
	pending.erase(code)
	unavailable[code] = true
	if status == 403:
		next_request_at = Time.get_ticks_msec() + NETWORK_RETRY_MS
	if result != HTTPRequest.RESULT_SUCCESS or status != 200:
		return
	var picture := Image.new()
	if picture.load_jpg_from_buffer(body) != OK or not improves(picture, minimum):
		return
	var path := cache_path(code)
	var temporary := path + ".tmp"
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file != null:
		file.store_buffer(body)
		file.close()
		if DirAccess.rename_absolute(temporary, path) != OK:
			DirAccess.remove_absolute(temporary)
	var target: WeakRef = textures.get(code)
	var display := target.get_ref() as ImageTexture if target != null else null
	if display != null:
		display.set_image(picture)


static func cache_path(code: int) -> String:
	return DIRECTORY.path_join("%d.jpg" % code)


static func is_hd(size: Vector2i) -> bool:
	return size.x >= HD_SIZE.x and size.y >= HD_SIZE.y


static func improves(picture: Image, size: Vector2i) -> bool:
	var candidate := picture.get_size()
	return candidate.x >= MIN_SIZE.x and candidate.y >= MIN_SIZE.y \
		and candidate.x > size.x and candidate.y > size.y \
		and candidate.x >= candidate.y * 0.6 and candidate.x <= candidate.y * 0.8
