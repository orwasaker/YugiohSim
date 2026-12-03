extends Control

const Art = preload("res://duel_art.gd")
const Meter = preload("res://duel_meter.gd")
const PANEL_SIZE := Vector2(230, 600)
const PICTURE_AREA := Rect2(8, 73, 194, 282)
const SCROLL_FILE := "detail/scroll_bar"
const TEXT_RATE := 150.0
const LINE_STEP := 18.0
const TEXT_SIZE := 12
const TITLE_COLOR := Color("#fff51e")
const TYPE_COLOR := Color("#45e43d")
const STAT_LABEL_COLOR := Color("#e9ed42")
const STAT_VALUE_COLOR := Color("#e3eda5")

var surface := Control.new()
var picture := TextureRect.new()
var scroll := ScrollContainer.new()
var description := RichTextLabel.new()
var stat_divider := TextureRect.new()
var stats := RichTextLabel.new()
var track := VScrollBar.new()
var arrows: Array[TextureButton] = []
var meters: Array[Label] = []
var shown_card: Dictionary = {}
var reveal_progress := 0.0
var scroll_animation: Tween
var field_pixel_width := 0.0
var proportional_thumb := false
var hide_spell_trap_type := false


func setup(art: Art) -> void:
	name = "CardDetails"
	custom_minimum_size.y = 330.0
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	size_flags_stretch_ratio = 1.0
	add_child(surface)
	surface.size = PANEL_SIZE

	var skin := TextureRect.new()
	skin.texture = art.crop("detail/detail", Rect2(Vector2.ZERO, PANEL_SIZE), Color.TRANSPARENT)
	skin.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	skin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	skin.size = PANEL_SIZE
	surface.add_child(skin)

	for seat in range(2):
		var meter := Meter.new()
		meter.setup(art, seat, 8000)
		meter.position.y = 0.0 if seat == 1 else 538.0
		meter.size = Meter.PLATE_SIZE
		meter.tooltip_text = "Opponent LP" if seat == 1 else "Your LP"
		meter.mouse_filter = Control.MOUSE_FILTER_STOP
		surface.add_child(meter)
		meters.append(meter)

	picture.name = "CardPicture"
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.stretch_mode = TextureRect.STRETCH_SCALE
	picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	picture.position = PICTURE_AREA.position
	picture.size = PICTURE_AREA.size
	surface.add_child(picture)

	scroll.position = Vector2(8, 367)
	scroll.size = Vector2(180, 144)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	surface.add_child(scroll)
	var regular := SystemFont.new()
	regular.font_names = PackedStringArray(["Tahoma", "Arial", "Liberation Sans"])
	regular.hinting = TextServer.HINTING_NORMAL
	var bold := regular.duplicate() as SystemFont
	bold.font_weight = 700
	description.name = "CardText"
	description.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	description.fit_content = true
	description.scroll_active = false
	description.visible_characters_behavior = TextServer.VC_CHARS_AFTER_SHAPING
	description.add_theme_font_override("normal_font", regular)
	description.add_theme_font_override("bold_font", bold)
	description.add_theme_font_size_override("normal_font_size", TEXT_SIZE)
	description.add_theme_font_size_override("bold_font_size", TEXT_SIZE)
	description.add_theme_constant_override("line_separation", 5)
	description.add_theme_color_override("default_color", Color("#eef4ff"))
	description.mouse_filter = Control.MOUSE_FILTER_IGNORE
	scroll.add_child(description)

	stat_divider.name = "StatDivider"
	stat_divider.texture = art.bitmap("detail/line", Color.TRANSPARENT)
	stat_divider.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	stat_divider.position = Vector2(8, 511)
	stat_divider.size = Vector2(177, 1)
	stat_divider.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stat_divider.hide()
	surface.add_child(stat_divider)

	stats.position = Vector2(8, 513)
	stats.size = Vector2(178, 16)
	stats.scroll_active = false
	stats.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stats.add_theme_font_override("normal_font", regular)
	stats.add_theme_font_size_override("normal_font_size", TEXT_SIZE)
	stats.add_theme_color_override("default_color", STAT_VALUE_COLOR)
	surface.add_child(stats)

	track.position = Vector2(189, 381)
	track.size = Vector2(16, 130)
	track.step = 1.0
	var channel := texture_style(art.crop(SCROLL_FILE, Rect2(0, 16, 16, 130)))
	track.add_theme_stylebox_override("scroll", channel)
	track.add_theme_stylebox_override("scroll_focus", channel)
	var knob := texture_style(art.crop(SCROLL_FILE, Rect2(16, 16, 16, 16)), 8.0)
	for style in ["grabber", "grabber_highlight", "grabber_pressed"]:
		track.add_theme_stylebox_override(style, knob)
	track.focus_mode = Control.FOCUS_NONE
	track.value_changed.connect(func(value: float): scroll.scroll_vertical = roundi(value))
	surface.add_child(track)

	for index in range(2):
		var button := TextureButton.new()
		button.name = "ScrollUp" if index == 0 else "ScrollDown"
		button.accessibility_name = "Scroll up" if index == 0 else "Scroll down"
		button.focus_mode = Control.FOCUS_NONE
		button.position = Vector2(189, 365 if index == 0 else 511)
		button.size = Vector2(16, 16)
		var row := 0 if index == 0 else 146
		button.texture_disabled = art.crop(SCROLL_FILE, Rect2(0, row, 16, 16))
		button.texture_normal = art.crop(SCROLL_FILE, Rect2(32, row, 16, 16))
		button.texture_hover = art.crop(SCROLL_FILE, Rect2(16, row, 16, 16))
		button.texture_pressed = button.texture_normal
		button.pressed.connect(turn_line.bind(-1 if index == 0 else 1))
		surface.add_child(button)
		arrows.append(button)

	var scrollbar := scroll.get_v_scroll_bar()
	scrollbar.changed.connect(sync_scrollbar)
	scrollbar.value_changed.connect(func(_value: float): sync_scrollbar())
	sync_scrollbar()
	resized.connect(fit_panel)
	fit_panel()


func fit_panel() -> void:
	var scale_x := size.x / PANEL_SIZE.x
	if field_pixel_width > 0.0:
		scale_x = minf(scale_x, field_pixel_width)
	surface.scale = Vector2(maxf(0.01, scale_x), maxf(0.01, size.y / PANEL_SIZE.y))
	surface.position.x = size.x - PANEL_SIZE.x * surface.scale.x
	fit_picture()


func fit_picture() -> void:
	var source := picture.texture.get_size() if picture.texture != null else PICTURE_AREA.size
	var bounds := PICTURE_AREA.size * surface.scale
	var factor := minf(bounds.x / source.x, bounds.y / source.y)
	picture.size = source * factor / surface.scale
	picture.position = PICTURE_AREA.get_center() - picture.size * 0.5


func fit_field_width(pixel_width: float) -> void:
	field_pixel_width = pixel_width
	fit_panel()


func show_card(card, face: Texture2D) -> void:
	var details: Dictionary = card if card != null else {}
	picture.texture = face
	fit_picture()
	stats.clear()
	var has_stats := bool(int(details.get("type_flags", 0)) & 1)
	stat_divider.visible = has_stats
	if has_stats:
		stats.push_paragraph(HORIZONTAL_ALIGNMENT_RIGHT)
		var link := bool(int(details.type_flags) & 0x4000000)
		stats.push_color(STAT_LABEL_COLOR)
		stats.add_text("ATK " if link else "ATK/")
		stats.pop()
		stats.add_text(stat_value(int(details.attack)))
		stats.push_color(STAT_LABEL_COLOR)
		stats.add_text("  LINK " if link else " DEF/")
		stats.pop()
		stats.add_text(str(int(details.get("level", 0))) if link else stat_value(int(details.defense)))
		stats.pop()
	if (details.get("id") == shown_card.get("id") and details.get("description") == shown_card.get("description")
			and description.get_total_character_count() > 0):
		return
	shown_card = details
	if scroll_animation != null and scroll_animation.is_valid():
		scroll_animation.kill()
	description.clear()
	scroll.scroll_vertical = 0
	if details.is_empty():
		description.visible_characters = -1
		set_process(false)
		return
	description.push_color(TITLE_COLOR)
	description.push_bold()
	description.add_text(str(details.name))
	description.pop()
	description.pop()
	description.add_text("\n")
	if not hide_spell_trap_type or not (int(details.get("type_flags", 0)) & 6):
		description.push_color(TYPE_COLOR)
		description.add_text("[%s]\n" % str(details.get("type_line", "Monster")))
		description.pop()
	description.add_text(str(details.description))
	description.visible_characters = 0
	reveal_progress = 0.0
	set_process(true)


func stat_value(amount: int) -> String:
	return "?" if amount < 0 else str(amount)


func _process(delta: float) -> void:
	reveal_progress += delta * TEXT_RATE
	description.visible_characters = mini(int(reveal_progress), description.get_total_character_count())
	if description.visible_characters >= description.get_total_character_count():
		set_process(false)


func texture_style(texture: Texture2D, vertical_margin := 0.0) -> StyleBoxTexture:
	var style := StyleBoxTexture.new()
	style.texture = texture
	style.set_texture_margin(SIDE_TOP, vertical_margin)
	style.set_texture_margin(SIDE_BOTTOM, vertical_margin)
	style.set_content_margin(SIDE_LEFT, 8)
	style.set_content_margin(SIDE_RIGHT, 8)
	return style


func sync_scrollbar() -> void:
	var scrollbar := scroll.get_v_scroll_bar()
	var limit := maxf(0.0, scrollbar.max_value - scrollbar.page)
	if proportional_thumb:
		track.set_block_signals(true)
		track.max_value = scrollbar.max_value
		track.page = scrollbar.page
		track.set_block_signals(false)
	else:
		track.max_value = limit
	track.set_value_no_signal(scrollbar.value)
	track.visible = limit > 0.0
	arrows[0].disabled = scrollbar.value <= 0.0
	arrows[1].disabled = scrollbar.value >= limit


func turn_line(direction: int) -> void:
	if scroll_animation != null and scroll_animation.is_valid():
		scroll_animation.kill()
	var scrollbar := scroll.get_v_scroll_bar()
	scroll_animation = create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	scroll_animation.tween_property(scrollbar, "value", clampf(scrollbar.value + direction * LINE_STEP,
		0.0, maxf(0.0, scrollbar.max_value - scrollbar.page)), 0.12)
