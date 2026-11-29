extends Control

signal answered(accepted: bool)

enum Mode { YES_NO, OK, PICK_CARD, NOTICE, COIN, POSITION, SELECT_OPTION, RACE }

const DuelArt = preload("res://duel_art.gd")
const OPEN_TIME := 0.233
const CLOSE_HOLD := 0.067
const CLOSE_FOLD := 0.067
const TEXT_RATE := 150.0
const FRAME_WIDTH := 368.0
const MID_MIN := 48.0
const TOP_COVER_Y := 24
const MID_RAIL_ROW := 8
const MID_BOTTOM_OVERLAP := 25
const YES_NO_OFFSETS := [Vector2(80, 15), Vector2(254, 15)]
const OK_OFFSET := Vector2(165, 42)
const POSITION_FLASH_STEP := 0.060
const POSITION_FLASH_TIME := 7 * POSITION_FLASH_STEP
const RACE_IDLE_ALPHA := 0.54

var frame := Control.new()
var field: Control
var message := RichTextLabel.new()
var options: Array[TextureButton] = []
var opened_at := 0
var picked_at := -1
var answer := false
var timing := 1.0
var mode := Mode.YES_NO
var choices: ItemList
var picked_index := -1
var discard_markers: Array[TextureRect] = []
var effect_rows: Array[TextureButton] = []
var effect_planets: Array[TextureRect] = []
var effect_highlights: Array[Texture2D] = []
var planet_frames: Array[Texture2D] = []
var effect_row_idle: Texture2D
var effect_scroll: ScrollContainer
var effect_labels: Array[RichTextLabel] = []
var effect_right_planets: Array[TextureRect] = []
var dismissible_options := false
var ritual_progress: Control
var drag_offset := Vector2.ZERO
var dragging := false
var drag_anchor := Vector2.ZERO
var race_name_label: Label


func setup(board: Control, art: DuelArt, question: String, time_scale: float, prompt_mode: Mode,
		entries: Array[String] = [], discard_count := 0, card_back: Texture2D = null, portraits: Array = [], owner_corners := Callable(), requirement: Dictionary = {}) -> void:
	field = board
	timing = time_scale
	mode = prompt_mode
	mouse_filter = Control.MOUSE_FILTER_IGNORE if mode == Mode.NOTICE else Control.MOUSE_FILTER_STOP
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	z_index = 15
	frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(frame)

	var top := art.bitmap("dialog/win_top")
	var middle := art.bitmap("dialog/win_mid")
	var single_button := mode != Mode.YES_NO
	var blank_bottom := mode in [Mode.NOTICE, Mode.COIN, Mode.POSITION, Mode.SELECT_OPTION, Mode.RACE]
	var bottom_file := "win_bot_non" if blank_bottom else ("win_bot_ok_e" if single_button else "win_bot_yes_e")
	var bottom := art.bitmap("dialog/" + bottom_file)
	var top_height := float(top.get_height()) if top != null else 48.0
	var bottom_height := float(bottom.get_height()) if bottom != null else 119.0
	var prompt_font := SystemFont.new()
	prompt_font.font_names = PackedStringArray(["Tahoma", "Arial", "Liberation Sans"])
	message.add_theme_font_override("normal_font", prompt_font)
	message.add_theme_font_size_override("normal_font_size", 15)
	message.add_theme_color_override("default_color", Color("#fff5de"))
	message.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.75))
	message.add_theme_constant_override("shadow_offset_y", 1)
	message.bbcode_enabled = true
	message.scroll_active = false
	message.text = "Select [color=#e78acb]Type[/color]." if mode == Mode.RACE else question
	message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	message.visible_characters = 0
	message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	message.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var text_width := FRAME_WIDTH - 46.0
	var text_height := message.get_theme_font("normal_font").get_multiline_string_size(message.get_parsed_text(),
		HORIZONTAL_ALIGNMENT_LEFT, text_width, 15).y
	var list_height := minf(entries.size(), 6) * 24.0 if mode in [Mode.PICK_CARD, Mode.SELECT_OPTION] else 0.0
	var mid_height := maxf(MID_MIN, ceilf(text_height) + 15.0) + list_height
	if mode == Mode.POSITION:
		mid_height += 78.0
	if mode == Mode.RACE:
		mid_height += ceilf(portraits.size() / 10.0) * 29.0 + 29.0
	if not requirement.is_empty():
		mid_height += 45.0
	var bottom_y := top_height + mid_height

	var backing := ColorRect.new()
	backing.name = "DialogBacking"
	backing.color = Color(0.045, 0.08, 0.11, 0.69)
	backing.mouse_filter = Control.MOUSE_FILTER_IGNORE
	backing.position = Vector2(15.0, top_height - 2.0)
	backing.size = Vector2(FRAME_WIDTH - 30.0, ceilf(text_height) + 11.0 + (36.0 if discard_count > 0 else 0.0))
	if mode in [Mode.POSITION, Mode.SELECT_OPTION, Mode.RACE] or not requirement.is_empty():
		backing.size.y = bottom_y - backing.position.y
	frame.add_child(backing)
	var border := TextureRect.new()
	border.name = "DialogBorder"
	border.texture = compose_border(top, middle, bottom, int(bottom_y))
	border.mouse_filter = Control.MOUSE_FILTER_IGNORE
	frame.add_child(border)
	message.position = Vector2(23.0, top_height + 3.0)
	message.size = Vector2(text_width, mid_height)
	frame.add_child(message)
	if not requirement.is_empty():
		ritual_progress = preload("res://ritual_progress.gd").new()
		ritual_progress.position = Vector2(25, top_height + ceilf(text_height) + 10)
		ritual_progress.size = Vector2(FRAME_WIDTH - 50, 40)
		frame.add_child(ritual_progress)
		ritual_progress.setup(art, requirement)
	if discard_count > 0:
		var stride := minf(36.0, 256.0 / discard_count)
		var width := minf(25.0, stride * 0.75)
		for index in range(discard_count):
			var marker := TextureRect.new()
			marker.texture = card_back
			marker.mouse_filter = Control.MOUSE_FILTER_IGNORE
			marker.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			marker.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			marker.position = Vector2(56.0 + index * stride, top_height + ceilf(text_height) + 9.0)
			marker.size = Vector2(width, 36.0)
			frame.add_child(marker)
			discard_markers.append(marker)
	if mode == Mode.PICK_CARD:
		choices = ItemList.new()
		choices.position = Vector2(23.0, top_height + ceilf(text_height) + 9.0)
		choices.size = Vector2(text_width, list_height)
		choices.add_theme_font_size_override("font_size", 14)
		choices.add_theme_constant_override("v_separation", 5)
		for entry in entries:
			choices.add_item(entry)
		choices.item_selected.connect(func(_index: int): options[0].disabled = false)
		choices.item_activated.connect(func(_index: int): choose(true))
		frame.add_child(choices)
	if mode == Mode.SELECT_OPTION:
		build_effect_options(art, entries, top_height + maxf(MID_MIN, ceilf(text_height) + 15.0), list_height, prompt_font)
	var stems := [] if blank_bottom else (["ok"] if single_button else ["yes", "no"])
	for index in range(stems.size()):
		var stem: String = stems[index]
		var option := TextureButton.new()
		option.name = "OK" if single_button else stem.capitalize()
		option.accessibility_name = option.name
		option.texture_hover = art.bitmap("dialog/%s_e01" % stem, Color.RED if single_button else Color.GREEN)
		option.texture_pressed = art.bitmap("dialog/%s_e02" % stem, Color.RED)
		option.disabled = true
		option.ignore_texture_size = true
		option.stretch_mode = TextureButton.STRETCH_SCALE
		option.size = Vector2(38, 34) if single_button else Vector2(34, 37)
		option.position = Vector2(0, bottom_y) + (OK_OFFSET if single_button else YES_NO_OFFSETS[index])
		option.pressed.connect(choose.bind(index == 0))
		option.focus_mode = Control.FOCUS_NONE
		frame.add_child(option)
		options.append(option)
	if mode == Mode.RACE:
		race_name_label = Label.new()
		race_name_label.position = Vector2(23.0, bottom_y - 27.0)
		race_name_label.size = Vector2(text_width, 25.0)
		race_name_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		race_name_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		race_name_label.add_theme_font_override("font", prompt_font)
		race_name_label.add_theme_font_size_override("font_size", 17)
		race_name_label.add_theme_color_override("font_color", Color("#9aff70"))
		race_name_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
		frame.add_child(race_name_label)
		for index in range(portraits.size()):
			var entry: Dictionary = portraits[index]
			var icon := TextureButton.new()
			icon.name = "Race%d" % index
			icon.accessibility_name = entry.label
			var cell := int(entry.cell)
			icon.texture_normal = art.race_icon(cell)
			icon.texture_disabled = icon.texture_normal
			icon.ignore_texture_size = true
			icon.stretch_mode = TextureButton.STRETCH_SCALE
			icon.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
			icon.size = Vector2(24, 24)
			var row := index / 10
			var columns := mini(10, portraits.size() - row * 10)
			icon.position = Vector2((FRAME_WIDTH - columns * 29.0) * 0.5 + (index % 10) * 29.0,
				top_height + maxf(MID_MIN, ceilf(text_height) + 15.0) + row * 29.0)
			icon.disabled = true
			icon.focus_mode = Control.FOCUS_NONE
			if icon.texture_normal == null:
				var label := Label.new()
				label.text = str(entry.label).substr(0, 3)
				label.add_theme_font_size_override("font_size", 9)
				label.mouse_filter = Control.MOUSE_FILTER_IGNORE
				icon.add_child(label)
			icon.modulate = Color(1, 1, 1, RACE_IDLE_ALPHA)
			icon.mouse_entered.connect(func():
				if not icon.disabled and picked_at < 0:
					icon.modulate = Color.WHITE
					race_name_label.text = str(entry.label))
			icon.mouse_exited.connect(func():
				if picked_at < 0:
					icon.modulate = Color(1, 1, 1, RACE_IDLE_ALPHA)
					if race_name_label.text == str(entry.label):
						race_name_label.text = "")
			icon.pressed.connect(pick_position.bind(index))
			frame.add_child(icon)
			options.append(icon)
	if mode == Mode.COIN:
		for index in range(2):
			var coin := TextureButton.new()
			coin.name = "Heads" if index == 0 else "Tails"
			coin.accessibility_name = coin.name
			var face := art.coin_frame(art.coin_face_index(index == 0))
			coin.texture_normal = face
			coin.texture_hover = face
			coin.texture_pressed = face
			coin.texture_disabled = face
			coin.ignore_texture_size = true
			coin.stretch_mode = TextureButton.STRETCH_SCALE
			coin.position = Vector2(115 + 100 * index, bottom_y - 6)
			coin.size = Vector2(40, 40)
			coin.modulate.a = 0.54
			coin.mouse_entered.connect(func(): coin.modulate.a = 1.0)
			coin.mouse_exited.connect(func():
				if picked_at < 0:
					coin.modulate.a = 0.54)
			coin.disabled = true
			coin.pressed.connect(choose.bind(index == 0))
			frame.add_child(coin)
			options.append(coin)
	if mode == Mode.POSITION:
		for index in range(portraits.size()):
			var entry: Dictionary = portraits[index]
			var option := TextureButton.new()
			option.name = "SummonPosition%d" % index
			option.accessibility_name = entry.label
			option.texture_normal = entry.texture
			option.ignore_texture_size = true
			option.stretch_mode = TextureButton.STRETCH_SCALE
			option.size = Vector2(47, 68)
			option.pivot_offset = option.size * 0.5
			var x := FRAME_WIDTH * 0.5 + (index - (portraits.size() - 1) * 0.5) * 88.0
			option.position = Vector2(x, bottom_y - 43.0) - option.pivot_offset
			option.rotation = entry.angle
			option.disabled = true
			option.focus_mode = Control.FOCUS_NONE
			option.mouse_entered.connect(func():
				if not option.disabled:
					option.modulate = Color(1.25, 1.25, 1.25))
			option.mouse_exited.connect(func(): option.modulate = Color.WHITE)
			option.pressed.connect(pick_position.bind(index))
			frame.add_child(option)
			if owner_corners.is_valid() and option.texture_normal != null:
				var corners: Control = owner_corners.call(option, int(entry.get("owner", 0)))
				corners.hide()
				option.mouse_entered.connect(func():
					if picked_at < 0:
						corners.show())
				option.mouse_exited.connect(corners.hide)
			options.append(option)
	frame.size = Vector2(FRAME_WIDTH, bottom_y + bottom_height)
	frame.pivot_offset = frame.size * 0.5
	opened_at = DuelAnimationClock.now_usec()
	_process(0.0)


func build_effect_options(art: DuelArt, entries: Array[String], y: float, height: float, font: Font) -> void:
	effect_row_idle = art.bitmap("dialog/3taku_off", Color.BLACK)
	for index in range(6):
		effect_highlights.append(art.crop("dialog/3taku_on", Rect2(0, index * 22, 299, 22), Color.BLACK))
	for index in range(12):
		planet_frames.append(art.crop("dialog/planet", Rect2(index * 26, 0, 26, 26), Color.BLACK))
	effect_scroll = ScrollContainer.new()
	effect_scroll.position = Vector2(21.5, y)
	effect_scroll.size = Vector2(325, height)
	effect_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	effect_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO if entries.size() > 6 else ScrollContainer.SCROLL_MODE_DISABLED
	frame.add_child(effect_scroll)
	var rows := VBoxContainer.new()
	rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	rows.add_theme_constant_override("separation", 4)
	effect_scroll.add_child(rows)
	for index in range(entries.size()):
		var button := TextureButton.new()
		button.name = "EffectOption%d" % index
		button.accessibility_name = entries[index]
		button.ignore_texture_size = true
		button.stretch_mode = TextureButton.STRETCH_SCALE
		button.texture_normal = effect_row_idle
		button.texture_disabled = effect_row_idle
		button.custom_minimum_size = Vector2(0, 20)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.focus_mode = Control.FOCUS_NONE
		button.disabled = true
		rows.add_child(button)
		var label := RichTextLabel.new()
		label.bbcode_enabled = true
		label.scroll_active = false
		label.autowrap_mode = TextServer.AUTOWRAP_OFF
		label.text = entries[index]
		label.mouse_filter = Control.MOUSE_FILTER_IGNORE
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		label.add_theme_font_override("normal_font", font)
		label.add_theme_font_size_override("normal_font_size", 13)
		label.add_theme_color_override("default_color", Color.WHITE)
		button.tooltip_text = entries[index]
		button.add_child(label)
		label.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		label.offset_left = 22
		label.offset_right = -22
		var planet := TextureRect.new()
		planet.mouse_filter = Control.MOUSE_FILTER_IGNORE
		planet.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		planet.position = Vector2(-3, -3)
		planet.size = Vector2(26, 26)
		planet.hide()
		button.add_child(planet)
		var right_planet := TextureRect.new()
		right_planet.mouse_filter = Control.MOUSE_FILTER_IGNORE
		right_planet.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		button.add_child(right_planet)
		right_planet.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
		right_planet.offset_left = -23
		right_planet.offset_right = 3
		right_planet.offset_top = -3
		right_planet.offset_bottom = 23
		right_planet.hide()
		effect_right_planets.append(right_planet)
		button.pressed.connect(pick_effect_option.bind(index))
		effect_rows.append(button)
		effect_planets.append(planet)
		effect_labels.append(label)


func pick_effect_option(index: int) -> void:
	if picked_at >= 0 or effect_rows[index].disabled:
		return
	picked_index = index
	answer = true
	picked_at = DuelAnimationClock.now_usec()
	for row in effect_rows:
		row.disabled = true


func animate_effect_options(age: float) -> void:
	var tick := maxi(0, floori(age / 0.067))
	for index in range(effect_rows.size()):
		var row := effect_rows[index]
		row.disabled = age < OPEN_TIME or picked_at >= 0
		var lit := (row.is_hovered() and not row.disabled) or picked_index == index
		var texture := effect_highlights[tick % 6] if lit else effect_row_idle
		row.texture_normal = texture
		row.texture_disabled = texture
		effect_planets[index].visible = lit
		effect_planets[index].texture = planet_frames[tick % 12]
		effect_right_planets[index].visible = lit
		effect_right_planets[index].texture = planet_frames[tick % 12]


func compose_border(top: Texture2D, middle: Texture2D, bottom: Texture2D, bottom_y: int) -> Texture2D:
	if top == null or middle == null or bottom == null:
		return null
	var body := middle.get_image()
	var width := body.get_width()
	var border := Image.create_empty(width, bottom_y + bottom.get_height(), false, Image.FORMAT_RGBA8)
	# The curved rails match at a 25-pixel overlap. Keep the brackets attached to that join.
	var body_y := bottom_y - body.get_height() + MID_BOTTOM_OVERLAP
	var source_y := maxi(MID_RAIL_ROW, TOP_COVER_Y - body_y)
	var target_y := body_y + source_y
	if target_y > TOP_COVER_Y:
		var rail := body.get_region(Rect2i(0, MID_RAIL_ROW, width, 1))
		# Extend just the straight rails once the text exceeds the original middle sprite.
		rail.fill_rect(Rect2i(15, 0, width - 30, 1), Color.TRANSPARENT)
		rail.resize(width, target_y - TOP_COVER_Y, Image.INTERPOLATE_NEAREST)
		border.blit_rect(rail, Rect2i(Vector2i.ZERO, rail.get_size()), Vector2i(0, TOP_COVER_Y))
	border.blit_rect(body, Rect2i(0, source_y, width, body.get_height() - source_y), Vector2i(0, target_y))
	# The keyed gaps in the button artwork let the middle brackets show through.
	for layer in [bottom, top]:
		var image: Image = layer.get_image()
		border.blend_rect(image, Rect2i(Vector2i.ZERO, image.get_size()), Vector2i(0, bottom_y if layer == bottom else 0))
	return ImageTexture.create_from_image(border)


func drag_surface_hit(point: Vector2) -> bool:
	var local := frame.get_global_transform_with_canvas().affine_inverse() * point
	if not Rect2(Vector2.ZERO, frame.size).has_point(local):
		return false
	# Buttons and selection lists retain normal click/scroll behavior.
	for control in options + effect_rows:
		if control.is_visible_in_tree() and Rect2(Vector2.ZERO, control.size).has_point(
				control.get_global_transform_with_canvas().affine_inverse() * point):
			return false
	for control in [choices, effect_scroll]:
		if is_instance_valid(control) and control.is_visible_in_tree() and control.get_global_rect().has_point(point):
			return false
	var backing := frame.get_node_or_null("DialogBacking") as Control
	if backing != null and Rect2(backing.position, backing.size).has_point(local):
		return true
	var border := frame.get_node_or_null("DialogBorder") as TextureRect
	if border != null and border.texture != null:
		var pixels := border.texture.get_image()
		var pixel := Vector2i(local)
		if pixels != null and Rect2i(Vector2i.ZERO, pixels.get_size()).has_point(pixel):
			return pixels.get_pixelv(pixel).a > 0.1
	return false


func handle_drag_input(event: InputEvent) -> bool:
	if not is_visible_in_tree() or picked_at >= 0:
		dragging = false
		return false
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed and drag_surface_hit(event.position):
			dragging = true
			drag_anchor = get_global_transform_with_canvas().affine_inverse() * event.position - drag_offset
			return true
		if not event.pressed and dragging:
			dragging = false
			return true
	if event is InputEventMouseMotion and dragging:
		if not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
			dragging = false
			return false
		drag_offset = get_global_transform_with_canvas().affine_inverse() * event.position - drag_anchor
		return true
	return false


func _input(event: InputEvent) -> void:
	if mode == Mode.SELECT_OPTION and dismissible_options:
		if (event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT) or (event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE):
			if picked_at < 0:
				answer = false
				picked_at = DuelAnimationClock.now_usec()
				message.visible_characters = 0
				effect_scroll.hide()
			get_viewport().set_input_as_handled()
		return
	if mode in [Mode.NOTICE, Mode.POSITION, Mode.SELECT_OPTION, Mode.RACE]:
		return
	if mode == Mode.COIN:
		if event is InputEventKey and event.pressed and not event.echo and event.keycode in [KEY_H, KEY_T]:
			choose(event.keycode == KEY_H)
			get_viewport().set_input_as_handled()
		return
	if event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_Y, KEY_ENTER, KEY_KP_ENTER:
				choose(true)
			KEY_N, KEY_ESCAPE:
				choose(false)
			_:
				return
		get_viewport().set_input_as_handled()
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
		choose(false)
		get_viewport().set_input_as_handled()


func choose(accepted: bool) -> void:
	if picked_at >= 0 or DuelAnimationClock.now_usec() - opened_at < OPEN_TIME * timing * 1000000.0:
		return
	if choices != null:
		if not accepted or not choices.is_anything_selected():
			return
		picked_index = choices.get_selected_items()[0]
		choices.hide()
	answer = accepted
	picked_at = DuelAnimationClock.now_usec()
	message.visible_characters = 0
	var selected := options[1 if not accepted and mode in [Mode.YES_NO, Mode.COIN] else 0]
	if mode == Mode.COIN:
		selected.modulate.a = 1.0
	selected.texture_disabled = selected.texture_hover
	for option in options:
		option.disabled = true


func pick_position(index: int) -> void:
	if picked_at >= 0 or options[index].disabled:
		return
	picked_index = index
	answer = true
	picked_at = DuelAnimationClock.now_usec()
	if mode == Mode.RACE:
		race_name_label.text = options[index].accessibility_name
	for option in options:
		option.modulate = Color(1, 1, 1, RACE_IDLE_ALPHA) if mode == Mode.RACE else Color.WHITE
		option.disabled = true
		var corners := option.get_node_or_null("OwnerHoverCorners") as Control
		if corners != null:
			corners.hide()


func dismiss_notice() -> void:
	if mode == Mode.NOTICE and picked_at < 0:
		picked_at = DuelAnimationClock.now_usec()
		message.visible_characters = 0
		set_remaining_discards(0)


func set_remaining_discards(count: int) -> void:
	for index in range(discard_markers.size()):
		discard_markers[index].visible = index < count


func _process(_delta: float) -> void:
	if not is_instance_valid(field):
		return
	var now := DuelAnimationClock.now_usec()
	var age := (now - opened_at) / (1000000.0 * timing)
	var board := field.get_global_rect()
	var center := get_global_transform().affine_inverse() * board.get_center()
	var zoom := clampf(board.size.x / 640.0, 0.65, 1.48)
	frame.position = center + drag_offset - frame.pivot_offset
	var open_fraction := smoothstep(0.09, OPEN_TIME, age)
	frame.scale = Vector2(lerpf(0.012, 1.0, open_fraction), lerpf(1.56, 1.0, open_fraction)) * zoom
	if mode == Mode.SELECT_OPTION:
		animate_effect_options(age)
	if picked_at < 0:
		message.visible_characters = maxi(0, floori((age - OPEN_TIME) * TEXT_RATE))
		if age >= OPEN_TIME and not options.is_empty() and options[0].disabled and (choices == null or choices.is_anything_selected()):
			for option in options:
				option.disabled = false
		if mode == Mode.RACE:
			for option in options:
				var hovered := option.is_hovered() and not option.disabled
				option.modulate = Color.WHITE if hovered else Color(1, 1, 1, RACE_IDLE_ALPHA)
				if hovered:
					race_name_label.text = option.accessibility_name
	else:
		var close_age := (now - picked_at) / (1000000.0 * timing)
		if mode == Mode.SELECT_OPTION and answer:
			if close_age < POSITION_FLASH_TIME:
				return
			message.visible_characters = 0
			effect_scroll.hide()
			close_age -= POSITION_FLASH_TIME
		if mode in [Mode.POSITION, Mode.RACE]:
			if close_age < POSITION_FLASH_TIME:
				var lit := int(close_age / POSITION_FLASH_STEP) % 2 == 1
				if mode == Mode.RACE:
					options[picked_index].modulate = Color(1, 1, 1, RACE_IDLE_ALPHA if lit else 1.0)
				else:
					options[picked_index].modulate = Color(1.42, 1.42, 1.42) if lit else Color.WHITE
				return
			message.visible_characters = 0
			close_age -= POSITION_FLASH_TIME
		if close_age >= CLOSE_HOLD + CLOSE_FOLD:
			hide()
			answered.emit(answer)
			queue_free()
			set_process(false)
			return
		var fold := smoothstep(CLOSE_HOLD, CLOSE_HOLD + CLOSE_FOLD, close_age)
		frame.scale = Vector2(1.0 + fold * 0.28, lerpf(1.0, 0.01, fold)) * zoom
