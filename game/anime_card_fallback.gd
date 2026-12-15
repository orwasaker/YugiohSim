extends Node

const SIZE := Vector2i(360, 520)
const BACKGROUND := Color("#172138")
const PANEL := Color("#243754")
const INK := Color("#f7f8fb")

var faces: Dictionary = {}


func render(card: Dictionary, display: ImageTexture = null) -> ImageTexture:
	var code := int(card.id)
	if display == null:
		var saved: WeakRef = faces.get(code)
		var existing := saved.get_ref() as ImageTexture if saved != null else null
		if existing != null:
			return existing
		var blank := Image.create_empty(SIZE.x, SIZE.y, false, Image.FORMAT_RGBA8)
		blank.fill(BACKGROUND)
		display = ImageTexture.create_from_image(blank)
	faces[code] = weakref(display)
	if DisplayServer.get_name() != "headless":
		bake(card, display)
	return display


func bake(card: Dictionary, display: ImageTexture) -> void:
	var canvas := build_card(card)
	add_child(canvas)
	await RenderingServer.frame_post_draw
	var pixels := canvas.get_texture().get_image()
	canvas.queue_free()
	if pixels != null and not pixels.is_empty():
		display.set_image(pixels)


func build_card(card: Dictionary) -> SubViewport:
	var canvas := SubViewport.new()
	canvas.size = SIZE
	canvas.disable_3d = true
	canvas.render_target_update_mode = SubViewport.UPDATE_ONCE
	panel(canvas, Rect2(Vector2.ZERO, Vector2(SIZE)), BACKGROUND)
	panel(canvas, Rect2(14, 86, 332, 257), PANEL)
	var name := str(card.name)
	var edition := "Anime / Manga"
	if name.ends_with(" (Anime)"):
		edition = "Anime"
		name = name.left(-8)
	elif name.ends_with(" (Manga)"):
		edition = "Manga"
		name = name.left(-8)
	text_box(canvas, name, Rect2(14, 11, 332, 58), 23)
	text_box(canvas, edition, Rect2(14, 66, 332, 20), 14, Color("#a5c9f4"))
	var printed: Dictionary = card.get("printed_artwork", {})
	var illustration := crop_illustration(printed)
	if illustration != null:
		var art := TextureRect.new()
		art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		art.texture = ImageTexture.create_from_image(illustration)
		canvas.add_child(art)
		art.position = Vector2(14, 86)
		art.size = Vector2(332, 257)
	else:
		var unavailable := text_box(canvas, "Artwork unavailable", Rect2(14, 86, 332, 257), 18, Color("#a5c9f4"))
		unavailable.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		unavailable.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	text_box(canvas, str(card.get("type_line", "")), Rect2(14, 350, 332, 23), 15, Color("#a5c9f4"))
	text_box(canvas, str(card.get("description", "")), Rect2(14, 378, 332, 101), 14)
	if int(card.get("type_flags", 0)) & 1:
		var stats := "ATK %s" % stat_text(int(card.get("attack", -1)))
		if not int(card.get("type_flags", 0)) & 0x4000000:
			stats += "     DEF %s" % stat_text(int(card.get("defense", -1)))
		var stat_line := text_box(canvas, stats, Rect2(14, 487, 332, 25), 16)
		stat_line.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	return canvas


static func crop_illustration(printed: Dictionary) -> Image:
	var path := str(printed.get("image", ""))
	if path.is_empty():
		return null
	var face := Image.load_from_file(path)
	if face == null or face.is_empty() or face.get_width() < face.get_height() * 0.6 or face.get_width() > face.get_height() * 0.8:
		return null
	var dimensions := Vector2(face.get_size())
	var crop := Rect2(0.125, 0.188, 0.75, 0.512)
	if bool(printed.get("pendulum", false)):
		crop = Rect2(0.07, 0.176, 0.86, 0.39)
	return face.get_region(Rect2i(Rect2(crop.position * dimensions, crop.size * dimensions)))


func panel(parent: Node, rect: Rect2, color: Color) -> void:
	var background := ColorRect.new()
	background.color = color
	background.position = rect.position
	background.size = rect.size
	parent.add_child(background)


func text_box(parent: Node, value: String, rect: Rect2, font_size: int, color := INK) -> Label:
	var label := Label.new()
	label.clip_contents = true
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	label.max_lines_visible = maxi(1, floori(rect.size.y / (font_size * 1.25)))
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	label.text = value
	parent.add_child(label)
	label.position = rect.position
	label.size = rect.size
	return label


static func stat_text(value: int) -> String:
	return str(value) if value >= 0 else "?"
