extends RefCounted

const PHASE_FILES := {
	"draw": "dr", "standby": "st", "main": "m1",
	"battle": "ba", "main2": "m2", "end": "en",
}

var directory := ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir().path_join(".reference/k/duel")
var textures := {}
var regions := {}
var landed_coins := {}
var low_life_arcs := {}


func bitmap(file: String, key := Color.GREEN) -> Texture2D:
	if textures.has(file):
		return textures[file]
	var path := directory.path_join(file + ".bmp")
	var texture: Texture2D
	if FileAccess.file_exists(path):
		var pixels := Image.load_from_file(path)
		if pixels != null and not pixels.is_empty():
			if key.a > 0.0:
				pixels.convert(Image.FORMAT_RGBA8)
				var data := pixels.get_data()
				for offset in range(0, data.size(), 4):
					if data[offset] == key.r8 and data[offset + 1] == key.g8 and data[offset + 2] == key.b8:
						# Clear alpha and RGB to avoid key-colored fringes under filtering.
						data[offset] = 0
						data[offset + 1] = 0
						data[offset + 2] = 0
						data[offset + 3] = 0
				pixels = Image.create_from_data(pixels.get_width(), pixels.get_height(),
					false, Image.FORMAT_RGBA8, data)
			texture = ImageTexture.create_from_image(pixels)
	textures[file] = texture
	return texture


func crop(file: String, area: Rect2, key := Color.GREEN) -> Texture2D:
	var atlas := bitmap(file, key)
	if atlas == null:
		return null
	var identifier := file + str(area)
	if not regions.has(identifier):
		var sprite := AtlasTexture.new()
		sprite.atlas = atlas
		sprite.region = area
		sprite.filter_clip = true
		regions[identifier] = sprite
	return regions[identifier]


func race_icon(cell: int) -> Texture2D:
	if cell < 0 or cell >= 20:
		return null
	const file := "card/icon_syuzoku"
	var identifier := "race_icon_" + str(cell)
	if regions.has(identifier):
		return regions[identifier]
	var atlas := bitmap(file)
	if atlas == null:
		return null
	var pixels := atlas.get_image().get_region(Rect2i(cell * 16, 0, 16, 16))
	pixels.convert(Image.FORMAT_RGBA8)
	# The original atlas contains near-green key pixels as well as pure green.
	# Only clear green-screen colors connected to the outside of the sprite.
	var pending: Array[Vector2i] = []
	for i in range(16):
		pending.append_array([Vector2i(i,0), Vector2i(i,15), Vector2i(0,i), Vector2i(15,i)])
	var visited := {}
	while not pending.is_empty():
		var p: Vector2i = pending.pop_back()
		if not Rect2i(0,0,16,16).has_point(p) or visited.has(p):
			continue
		visited[p] = true
		var c := pixels.get_pixelv(p)
		if c.a > 0.0 and not (c.g > 0.75 and c.r < 0.25 and c.b < 0.25):
			continue
		pixels.set_pixelv(p, Color(0,0,0,0))
		for d in [Vector2i.LEFT,Vector2i.RIGHT,Vector2i.UP,Vector2i.DOWN]:
			pending.append(p+d)
	var texture := ImageTexture.create_from_image(pixels)
	regions[identifier] = texture
	return texture


func coin_frame(index: int) -> Texture2D:
	return crop("effect/coin_rotate", Rect2(index * 40, 0, 40, 40))


func landed_coin_frame(index: int) -> Texture2D:
	if not landed_coins.has(index):
		var atlas := bitmap("effect/coin_rotate")
		if atlas == null:
			return null
		var face := atlas.get_image().get_region(Rect2i(index * 40, 0, 40, 40))
		face.resize(120, 120, Image.INTERPOLATE_CUBIC)
		landed_coins[index] = ImageTexture.create_from_image(face)
	return landed_coins[index]


func coin_face_index(heads: bool) -> int:
	return 6 if heads else 13


func phase_icon(phase: String, seat: int, frame: int) -> Texture2D:
	var file := "phase/ph_%s_%s" % ["b" if seat == 0 else "r", PHASE_FILES[phase]]
	return crop(file, Rect2(29 * frame, 0, 29, 65))


func life_arc(blocks: int, low_life: bool) -> Texture2D:
	var blue := bitmap("life/lp_b_cir%d" % blocks, Color.RED)
	if blue == null or not low_life:
		return blue
	if not low_life_arcs.has(blocks):
		var pixels := blue.get_image()
		var data := pixels.get_data()
		for offset in range(0, data.size(), 4):
			var red := data[offset]
			data[offset] = data[offset + 2]
			data[offset + 2] = red
			data[offset + 1] = roundi(data[offset + 1] * 0.58)
		var recolored := Image.create_from_data(pixels.get_width(), pixels.get_height(), false,
			Image.FORMAT_RGBA8, data)
		low_life_arcs[blocks] = ImageTexture.create_from_image(recolored)
	return low_life_arcs[blocks]


func banner_frames(phase: String, seat: int) -> Array[Texture2D]:
	var frames: Array[Texture2D] = []
	var file := "phase_name/e_%s_%s" % [PHASE_FILES[phase], "b" if seat == 0 else "r"]
	var base := bitmap(file)
	if base == null:
		return frames
	frames.append(base)
	if phase == "battle":
		for index in range(1, 8):
			var frame := bitmap(file + str(index))
			if frame != null:
				frames.append(frame)
	return frames


func next_turn_frames(seat: int) -> Array[Texture2D]:
	var from_color := "r" if seat == 0 else "b"
	var to_color := "b" if seat == 0 else "r"
	var prefix := "phase_name/nex_e_"
	var first := bitmap(prefix + from_color, Color.TRANSPARENT)
	var last := bitmap(prefix + to_color, Color.TRANSPARENT)
	var frames: Array[Texture2D] = []
	if first == null or last == null:
		return frames
	frames.append(first)
	for index in range(1, 9):
		var flash := bitmap(prefix + from_color + str(index), Color.TRANSPARENT)
		if flash != null:
			frames.append(flash)
	frames.append(last)
	return frames


func draw_glyphs(canvas: CanvasItem, atlas: Texture2D, value: String, characters: String,
		cell: Vector2, center: Vector2, factor: float) -> void:
	var size := cell * factor
	var origin := center - Vector2(size.x * value.length(), size.y) * 0.5
	for index in range(value.length()):
		var glyph := characters.find(value[index])
		if glyph >= 0:
			canvas.draw_texture_rect_region(atlas, Rect2(origin + Vector2(index * size.x, 0), size),
				Rect2(Vector2(glyph * cell.x, 0), cell))
