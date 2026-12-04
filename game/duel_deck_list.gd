extends Control

const DuelArt = preload("res://duel_art.gd")
const DuelEffects = preload("res://duel_effects.gd")
const DuelPopup = preload("res://duel_popup.gd")
const FRAME_SIZE := Vector2(412, 178)
const EXTRA_FRAME_SIZE := Vector2(420, 170)
const GRAVE_FRAME_SIZE := Vector2(418, 170)
const BANISH_FRAME_SIZE := Vector2(426, 186)
const PAGE_SIZE := 5
const STAT_CELL := Vector2(6, 8)
const STAT_WIDTH := 58.0
const SLIDER_LEFT := 49.0
const SLIDER_RIGHT := 363.0
const SLIDER_Y := 147.0
const THUMB_LEFT := SLIDER_LEFT + 20.0
const THUMB_RIGHT := SLIDER_RIGHT - 20.0
const THUMB_SIZE := Vector2(29, 20)
const LIST_INTERIOR := Rect2(25, 23, 362, 132)
const SCROLL_ART_KEY := Color("#5d7b3f")
const OPEN_TIME := 0.233
const CLOSE_TIME := 0.200
const ORDER_HOLD := 0.200
const SELECTION_FLASH_STEP := 0.060
const SELECTION_FLASH_TIME := 7 * SELECTION_FLASH_STEP
const GRAVE_PICK_FLASH_TIME := DuelEffects.EFFECT_TARGET_FLASH_BEATS * DuelEffects.EFFECT_TARGET_BEAT
const LAMP_STEP := 6 * DuelEffects.FIELD_VIDEO_FRAME
const SPINNER_STEP := 4 * DuelEffects.FIELD_VIDEO_FRAME
const INDICATOR_POSITIONS := [Vector2(36, 6), Vector2(7, 36), Vector2(381, 147)]
const INDICATOR_SIZES := [Vector2(41, 12), Vector2(11, 43), Vector2(31, 31)]
const PILE_EDGE_STEP := 2 * DuelEffects.FIELD_VIDEO_FRAME
# The four strips travel outward from the center, then wrap around the corners.
const EXTRA_EDGE_RIGHT_X := [210, 210, 210, 210, 210, 210, 225, 238, 254, 264, 281, 297, 314, 325, 341, 354, 377]
const EXTRA_EDGE_TOP_Y := [4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 5, 6]
const EXTRA_EDGE_BOTTOM_Y := [157, 157, 157, 157, 157, 157, 157, 157, 157, 157, 157, 157, 143, 141, 140, 141, 141]
const GRAVE_EDGE_LEFT_X := [187, 171, 157, 141, 125, 110, 99, 78, 60, 44, 28, 17, 13, 11, 10, 9, 6, 6, 6, 6]
const GRAVE_EDGE_RIGHT_X := [209, 209, 209, 209, 209, 209, 224, 235, 254, 268, 283, 295, 294, 294, 305, 313, 359, 384, 384, 400]
const GRAVE_EDGE_TOP_Y := [0, 0, 0, 0, 0, 1, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 4, 4, 36]
const GRAVE_EDGE_BOTTOM_Y := [162, 158, 154, 153, 153, 153, 153, 153, 153, 153, 153, 142, 133, 120, 105, 91, 84, 84, 84, 90]
const EXTRA_INTERIOR := [
	Vector2(63, 14), Vector2(357, 14), Vector2(400, 57), Vector2(400, 113),
	Vector2(357, 156), Vector2(63, 156), Vector2(20, 113), Vector2(20, 57),
]
const GRAVE_INTERIOR := [
	Vector2(24, 17), Vector2(168, 17), Vector2(189, 8), Vector2(209, 5),
	Vector2(229, 8), Vector2(250, 17), Vector2(394, 17), Vector2(401, 46),
	Vector2(401, 124), Vector2(394, 153), Vector2(250, 153), Vector2(229, 162),
	Vector2(209, 165), Vector2(189, 162), Vector2(168, 153), Vector2(24, 153),
	Vector2(17, 124), Vector2(17, 46),
]
const LOCATION_ICONS := {1: "deck", 2: "hand", 4: "board", 8: "board", 16: "grave", 32: "exception", 64: "fusion"}
const PROPERTY_ICONS := ["board", "deck", "exception", "fusatu", "fusion", "grave", "hand", "hole", "material", "summon"]

var frame := Control.new()
var contents := Control.new()
var row := Control.new()
var thumb: TextureRect
var scrollbar: Control
var board: Control
var art: DuelArt
var entries: Array
var pictures: Callable
var inspect: Callable
var inspector_scroll_hit: Callable
var owner_corners: Callable
var complete: Callable
var cancel: Callable
var confirm: Callable
var can_pick: Callable
var board_bounds: Callable
var card_back: Texture2D
var stat_atlas: Texture2D
var indicators: Array[TextureRect] = []
var strips: Array[Array] = []
var ranks: Array[int] = []
var card_tiles := {}
var selected_at := {}
var seat := 0
var timing := 1.0
var first_visible := 0
var frame_offset := Vector2.ZERO
var dragging_frame := false
var dragging_thumb := false
var thumb_grab_offset := 0.0
var opened_at := 0
var ordering := false
var partial := false
var minimum := 1
var maximum := 0
var locations: Array = []
var marked: Array = []
var interactive := true
var finishing := false
var extra_deck := false
var graveyard := false
var banished := false
var dismissible := false
var live_pick := Callable()
var flash_pick := false
var flash_grave_picks := false
var pile_edge_frame := -1


func setup(field: Control, source: DuelArt, cards: Array, options: Dictionary) -> void:
	board = field
	art = source
	entries = cards
	seat = options.get("seat", 0)
	timing = options.timing
	ordering = options.get("ordering", false)
	partial = options.get("partial", false)
	minimum = int(options.get("minimum", 1))
	maximum = int(options.get("maximum", entries.size()))
	locations = options.get("locations", [])
	marked = options.get("marked", [])
	interactive = options.get("interactive", true)
	extra_deck = options.get("extra_deck", false)
	graveyard = options.get("graveyard", false)
	banished = options.get("banished", false)
	dismissible = options.get("dismissible", false)
	flash_pick = options.get("flash_pick", false)
	flash_grave_picks = options.get("flash_grave_picks", false)
	pictures = options.pictures
	inspect = options.get("inspect", Callable())
	inspector_scroll_hit = options.get("inspector_scroll_hit", Callable())
	owner_corners = options.get("owner_corners", Callable())
	complete = options.get("complete", Callable())
	live_pick = options.get("live_pick", Callable())
	cancel = options.get("cancel", Callable())
	confirm = options.get("confirm", Callable())
	can_pick = options.get("can_pick", Callable())
	board_bounds = options.bounds
	card_back = options.back
	stat_atlas = art.bitmap("font/duel_fonts", Color("#8db328"))
	mouse_filter = Control.MOUSE_FILTER_STOP
	z_index = 16
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(frame)
	frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	frame.size = EXTRA_FRAME_SIZE if extra_deck else (GRAVE_FRAME_SIZE if graveyard else FRAME_SIZE)
	if banished:
		frame.size = BANISH_FRAME_SIZE
	frame.pivot_offset = frame.size * 0.5
	if banished:
		var panel := ColorRect.new()
		panel.color = Color(0.025, 0.05, 0.08, 0.40)
		panel.position = Vector2(25, 24)
		panel.size = frame.size - panel.position * 2
		panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
		frame.add_child(panel)
		sprite(art.bitmap("list/waku_jyoga_" + ("jibu" if seat == 0 else "aite"), Color.BLACK),
			Vector2.ZERO, frame.size)
	elif extra_deck or graveyard:
		build_pile_frame()
	else:
		build_selection_frame()
	frame.add_child(contents)
	contents.mouse_filter = Control.MOUSE_FILTER_IGNORE
	contents.add_child(row)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if scroll_limit() > 0:
		build_scrollbar()
	draw_cards()
	contents.hide()
	opened_at = DuelAnimationClock.now_usec()
	update_frame(0.0)


func replace_entries(cards: Array) -> void:
	if finishing or entries == cards:
		return
	entries = cards
	if scroll_limit() == 0 and is_instance_valid(scrollbar):
		scrollbar.hide()
		scrollbar.queue_free()
		scrollbar = null
		thumb = null
	elif scroll_limit() > 0 and thumb == null:
		build_scrollbar()
	first_visible = mini(first_visible, scroll_limit())
	draw_cards()
	set_first_visible(first_visible)


func _has_point(point: Vector2) -> bool:
	if not Rect2(Vector2.ZERO, size).has_point(point):
		return false
	var viewport_point := get_global_transform_with_canvas() * point
	if inspector_scroll_hit.is_valid() and not contains_point(viewport_point):
		if inspector_scroll_hit.call(viewport_point):
			return false
	return true


func contains_point(point: Vector2) -> bool:
	var local := frame.get_global_transform_with_canvas().affine_inverse() * point
	return Rect2(Vector2.ZERO, frame.size).has_point(local)


func build_selection_frame() -> void:
	var panel := ColorRect.new()
	panel.color = Color(0.025, 0.05, 0.08, 0.40)
	panel.position = Vector2(25, 23)
	panel.size = Vector2(366, 131)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	frame.add_child(panel)
	sprite(art.bitmap("list/waku_sentaku_" + ("b" if seat == 0 else "r"), Color.BLACK),
		Vector2.ZERO, FRAME_SIZE)
	var names := ["matataki01", "matataki02", "kaiten01"] if seat == 0 else ["matataki03", "matataki04", "kaiten02"]
	for i in range(names.size()):
		var frames: Array[Texture2D] = []
		for index in range(1, 7 if i == 2 else 8):
			frames.append(art.bitmap("list/anm/%s-%02d" % [names[i], index],
				Color("#5d7b3f") if i == 2 else Color.TRANSPARENT))
		strips.append(frames)
		indicators.append(sprite(frames[0], INDICATOR_POSITIONS[i], INDICATOR_SIZES[i]))


func build_pile_frame() -> void:
	var panel := Polygon2D.new()
	panel.polygon = PackedVector2Array(GRAVE_INTERIOR if graveyard else EXTRA_INTERIOR)
	panel.color = Color(0.025, 0.05, 0.08, 0.40)
	frame.add_child(panel)
	var side := "jibu" if seat == 0 else "aite"
	sprite(art.bitmap(("list/waku_boti_" if graveyard else "list/waku_yugo_") + side, Color.BLACK),
		Vector2.ZERO, frame.size)
	var sheet := seat + (3 if graveyard else 1)
	var frame_count := GRAVE_EDGE_RIGHT_X.size() if graveyard else EXTRA_EDGE_RIGHT_X.size()
	for edge in range(4):
		var frames: Array[Texture2D] = []
		for index in range(1, frame_count + 1):
			var key := Color("#80ff00") if extra_deck and index == 14 else Color("#009600")
			frames.append(art.bitmap("list/anm/%d-%d-%d" % [sheet, edge + 1, index], key))
		strips.append(frames)
		indicators.append(sprite(null, Vector2.ZERO, Vector2.ZERO))
	update_pile_edges(0)


func update_pile_edges(index: int) -> void:
	if pile_edge_frame == index:
		return
	pile_edge_frame = index
	for edge in range(indicators.size()):
		var overlay := indicators[edge]
		overlay.texture = strips[edge][index]
		overlay.visible = overlay.texture != null
		if overlay.visible:
			overlay.size = overlay.texture.get_size()
			if graveyard:
				var x: float = GRAVE_EDGE_RIGHT_X[index] if edge % 2 == 1 else GRAVE_EDGE_LEFT_X[index]
				var y: float = GRAVE_EDGE_TOP_Y[index] if edge < 2 else GRAVE_EDGE_BOTTOM_Y[index]
				if edge == 3 and index >= 16:
					y += 1.0
				overlay.position = Vector2(x, y)
			else:
				var right_x: float = EXTRA_EDGE_RIGHT_X[index]
				var x := right_x if edge % 2 == 1 else frame.size.x - right_x - overlay.size.x
				var y: float = EXTRA_EDGE_TOP_Y[index] if edge < 2 else EXTRA_EDGE_BOTTOM_Y[index]
				overlay.position = Vector2(x, y)


func sprite(texture: Texture2D, at: Vector2, dimensions: Vector2, parent: Control = null) -> TextureRect:
	var image := TextureRect.new()
	image.texture = texture
	image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	image.mouse_filter = Control.MOUSE_FILTER_IGNORE
	image.position = at
	image.size = dimensions
	if parent == null:
		parent = frame
	parent.add_child(image)
	return image


func age() -> float:
	return (DuelAnimationClock.now_usec() - opened_at) / (1000000.0 * timing)


func _process(_delta: float) -> void:
	if not is_instance_valid(board):
		return
	var elapsed := age()
	if extra_deck or graveyard:
		update_pile_edges(floori(elapsed / PILE_EDGE_STEP) % strips[0].size())
	else:
		for i in range(indicators.size()):
			var tick := floori(elapsed / (SPINNER_STEP if i == 2 else LAMP_STEP))
			indicators[i].texture = strips[i][tick % strips[i].size()]
	for index in card_tiles:
		var tile: TextureButton = card_tiles[index]
		if live_pick.is_valid() and tile.disabled:
			tile.modulate = Color(0.52, 0.52, 0.52)
			continue
		var since_selection := elapsed - float(selected_at.get(index, -SELECTION_FLASH_TIME))
		if is_grave_pick(index) and since_selection < GRAVE_PICK_FLASH_TIME:
			tile.modulate = Color.WHITE
			tile.self_modulate = DuelEffects.EFFECT_TARGET_FLASH_COLOR if DuelEffects.is_target_flash_lit(
				since_selection, DuelEffects.EFFECT_TARGET_BEAT) else Color.WHITE
			continue
		tile.self_modulate = Color.WHITE
		var flash := since_selection < SELECTION_FLASH_TIME and int(since_selection / SELECTION_FLASH_STEP) % 2 == 1
		tile.modulate = Color(1.42, 1.42, 1.42) if flash else (
			Color(1.18, 1.18, 1.18) if interactive and (index in marked or (live_pick.is_valid() and index in ranks) or (tile.is_hovered() and selectable(index)))
			else Color.WHITE)
	if not finishing:
		update_frame(smoothstep(0.0, OPEN_TIME, elapsed))
		if elapsed >= OPEN_TIME and not contents.visible:
			contents.show()
			focus_first_grave_target()


func update_frame(opening: float) -> void:
	var area: Rect2 = board_bounds.call()
	if not area.has_area():
		return
	var board_transform := get_global_transform_with_canvas().affine_inverse() * board.get_global_transform_with_canvas()
	frame.position = (board_transform * (board.size * 0.5)) - frame.pivot_offset + frame_offset
	var zoom := board_transform.basis_xform(area.size) / frame.size
	frame.scale = Vector2(maxf(0.01, opening), lerpf(0.35, 1.0, opening)) * zoom
	var card_zoom := Vector2.ONE * minf(zoom.x, zoom.y) / zoom
	for child in row.get_children():
		if child is TextureButton or child is DuelPopup:
			child.scale = card_zoom


func focus_first_grave_target() -> void:
	if not flash_grave_picks or not interactive or not get_window().has_focus():
		return
	for index in range(entries.size()):
		if not is_grave_pick(index) or not selectable(index) or index in marked:
			continue
		if not card_tiles.has(index):
			set_first_visible(index)
			update_frame(1.0)
		var tile: TextureButton = card_tiles[index]
		var center := tile.get_global_transform_with_canvas() * (tile.size * 0.5)
		get_viewport().warp_mouse(center)
		return


func draw_cards() -> void:
	card_tiles.clear()
	for child in row.get_children():
		row.remove_child(child)
		child.queue_free()
	var visible_count := mini(PAGE_SIZE, entries.size() - first_visible)
	var extra_row_y := 81.0 if thumb != null else 89.0
	var row_y := 90.0 if banished else 81.0
	for slot in range(visible_count):
		var index := first_visible + slot
		var card = entries[index]
		var center := Vector2(81.0 + slot * 64.0, extra_row_y) if extra_deck else (
			Vector2(frame.size.x * 0.5 + (slot - (PAGE_SIZE - 1) * 0.5) * 65.0, row_y))
		add_markers(index, card, center)
		var tile := TextureButton.new()
		tile.name = "DeckListCard%d" % index
		tile.ignore_texture_size = true
		tile.stretch_mode = TextureButton.STRETCH_SCALE
		var texture: Texture2D = pictures.call(card) if card != null else card_back
		tile.texture_normal = texture if texture != null else card_back
		tile.position = center - Vector2(25, 36)
		tile.size = Vector2(50, 72)
		tile.pivot_offset = tile.size * 0.5
		row.add_child(tile)
		card_tiles[index] = tile
		tile.disabled = not interactive or (live_pick.is_valid() and not selectable(index))
		if owner_corners.is_valid() and tile.texture_normal != null:
			var owner := int(locations[index][0]) if index < locations.size() else seat
			if card != null:
				owner = int(card.get("owner", owner))
			var corners: Control = owner_corners.call(tile, owner)
			corners.hide()
			tile.mouse_entered.connect(func():
				if not live_pick.is_valid() or selectable(index):
					corners.show())
			tile.mouse_exited.connect(corners.hide)
		tile.mouse_entered.connect(func():
			if interactive:
				if card != null and inspect.is_valid():
					inspect.call(card))
		tile.pressed.connect(pick.bind(index))
		if card != null and not bool(card.get("spell", false)) and not bool(card.get("trap", false)):
			add_caption(index, card, center + Vector2(0, 45))
		var rank := ranks.find(index)
		if rank >= 0:
			var number := DuelPopup.new()
			number.name = "DeckOrderRank%d" % index
			number.glyphs = art.bitmap("font/damage01" if seat == 0 else "font/damage00")
			number.glyph_scale = 0.88
			number.add_theme_color_override("font_color", Color.TRANSPARENT)
			number.mouse_filter = Control.MOUSE_FILTER_IGNORE
			number.text = str(rank + 1)
			number.size = Vector2(50, 72)
			number.position = tile.position
			number.pivot_offset = number.size * 0.5
			number.set_entrance_time(DuelPopup.ENTRANCE_DURATION)
			row.add_child(number)


func add_markers(index: int, card, center: Vector2) -> void:
	var location := "grave" if graveyard else ("fusion" if extra_deck else "deck")
	if banished:
		location = "exception"
	var controller := seat
	if index < locations.size():
		location = LOCATION_ICONS.get(int(locations[index][1]), "board")
		controller = int(locations[index][0])
	var markers: Array[String] = [location]
	if card != null:
		# Keep additional badges on the individual list entry.
		for property in card.get("list_properties", []):
			if property in PROPERTY_ICONS and property not in markers:
				markers.append(property)
	var strip := art.bitmap("list_icon/list_myself" if controller == 0 else "list_icon/list_oppo")
	sprite(strip, center + Vector2(-25, -47), Vector2(50, 6), row)
	var extent := minf(16.0, 50.0 / markers.size())
	for i in range(markers.size()):
		var texture := art.bitmap("list_icon/list_" + markers[i])
		var x := (i - markers.size() * 0.5) * extent
		var marker := sprite(texture, center + Vector2(x, -44.0 - extent * 0.5), Vector2.ONE * extent, row)
		marker.name = "CardListMarker%d_%s" % [index, markers[i]]


func add_caption(index: int, card: Dictionary, center: Vector2) -> void:
	var caption := Control.new()
	caption.name = "DeckListStats%d" % index
	caption.mouse_filter = Control.MOUSE_FILTER_IGNORE
	caption.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	caption.modulate = Color(0.94, 0.94, 0.94)
	caption.position = center - Vector2(STAT_WIDTH, STAT_CELL.y) * 0.5
	caption.size = Vector2(STAT_WIDTH, STAT_CELL.y)
	var attack := str(int(card.attack)) if int(card.attack) >= 0 else "?"
	var defense := str(int(card.defense)) if int(card.defense) >= 0 else "?"
	var value := attack + "/" + defense
	caption.draw.connect(func():
		var factor := minf(0.86, STAT_WIDTH / (STAT_CELL.x * value.length()))
		var midpoint := caption.size * 0.5
		if stat_atlas == null:
			var font := ThemeDB.fallback_font
			var width := font.get_string_size(value, HORIZONTAL_ALIGNMENT_LEFT, -1, 8).x
			caption.draw_string(font, Vector2(midpoint.x - width * 0.5, STAT_CELL.y), value,
				HORIZONTAL_ALIGNMENT_LEFT, -1, 8)
			return
		art.draw_glyphs(caption, stat_atlas, value, "0123456789/", STAT_CELL, midpoint, factor)
		for i in range(value.length()):
			if value[i] == "?":
				var x := midpoint.x + (i - value.length() * 0.5) * STAT_CELL.x * factor
				caption.draw_string(ThemeDB.fallback_font, Vector2(x, midpoint.y + 3), "?",
					HORIZONTAL_ALIGNMENT_LEFT, -1, 8))
	row.add_child(caption)


func build_scrollbar() -> void:
	scrollbar = Control.new()
	scrollbar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	contents.add_child(scrollbar)
	sprite(art.bitmap("list/line_bar", SCROLL_ART_KEY), Vector2(SLIDER_LEFT, SLIDER_Y - 14),
		Vector2(SLIDER_RIGHT - SLIDER_LEFT, 14), scrollbar)
	for side in [-1, 1]:
		var x := SLIDER_LEFT if side < 0 else SLIDER_RIGHT
		var texture := art.bitmap("list/yajirushi_" + ("hidari" if side < 0 else "migi"), SCROLL_ART_KEY)
		sprite(texture, Vector2(x - 7, SLIDER_Y - 13), Vector2(14, 14), scrollbar)
	thumb = sprite(art.bitmap("list/yajirushi_mannaka", SCROLL_ART_KEY), Vector2.ZERO, THUMB_SIZE, scrollbar)
	thumb.name = "DeckListThumb"
	position_thumb(THUMB_LEFT)


func scroll_limit() -> int:
	return maxi(0, entries.size() - PAGE_SIZE)


func set_first_visible(index: int) -> void:
	var next := clampi(index, 0, scroll_limit())
	if first_visible != next:
		first_visible = next
		draw_cards()
	if thumb != null and not dragging_thumb:
		position_thumb(lerpf(THUMB_LEFT, THUMB_RIGHT, float(first_visible) / scroll_limit()))


func position_thumb(x: float) -> void:
	thumb.position = Vector2(x - THUMB_SIZE.x * 0.5, SLIDER_Y - THUMB_SIZE.y + 3)


func drag_thumb(x: float) -> void:
	x = clampf(x - thumb_grab_offset, THUMB_LEFT, THUMB_RIGHT)
	position_thumb(x)
	set_first_visible(roundi(inverse_lerp(THUMB_LEFT, THUMB_RIGHT, x) * scroll_limit()))


func pick(index: int) -> void:
	if not interactive or finishing or age() < OPEN_TIME:
		return
	if not selectable(index):
		if graveyard and dismissible and not complete.is_valid() and not live_pick.is_valid() and inspect.is_valid():
			finish(inspect.bind(entries[index]))
		return
	if live_pick.is_valid():
		live_pick.call(index)
		return
	if not ordering:
		if complete.is_valid():
			var hold := GRAVE_PICK_FLASH_TIME if is_grave_pick(index) else (SELECTION_FLASH_TIME if flash_pick else 0.0)
			if hold > 0.0:
				selected_at[index] = age()
			finish(complete.bind(index), hold)
		return
	var position := ranks.find(index)
	if position < 0:
		if ranks.size() >= maximum:
			return
		ranks.append(index)
		selected_at[index] = age()
	else:
		ranks.remove_at(position)
		selected_at.erase(index)
	draw_cards()
	if not partial and ranks.size() == entries.size():
		finish_order()


func selectable(index: int) -> bool:
	return (ordering or complete.is_valid() or live_pick.is_valid()) and (not can_pick.is_valid() or bool(can_pick.call(index)))


func is_grave_pick(index: int) -> bool:
	return flash_grave_picks and index < locations.size() and int(locations[index][1]) == 16


func finish_order() -> void:
	var hold := ORDER_HOLD
	for index in selected_at:
		var flash_time := GRAVE_PICK_FLASH_TIME if is_grave_pick(index) else SELECTION_FLASH_TIME
		hold = maxf(hold, float(selected_at[index]) + flash_time - age())
	finish(complete.bind(ranks.duplicate()), hold)


func show_private_order() -> void:
	await get_tree().create_timer(OPEN_TIME * timing).timeout
	for index in range(entries.size()):
		ranks.append(index)
		selected_at[index] = age()
		var next := clampi(index - PAGE_SIZE + 1, 0, scroll_limit())
		if next == first_visible:
			draw_cards()
		else:
			set_first_visible(next)
		await get_tree().create_timer(0.133 * timing).timeout
	await finish(Callable(), ORDER_HOLD)


func finish(callback: Callable, hold := 0.0) -> void:
	if finishing:
		return
	finishing = true
	update_frame(1.0)
	if hold > 0.0:
		await get_tree().create_timer(hold * timing).timeout
	contents.hide()
	var fold := create_tween()
	fold.tween_method(update_frame, 1.0, 0.0, CLOSE_TIME * timing)
	await fold.finished
	hide()
	queue_free()
	if callback.is_valid():
		callback.call()


func _input(event: InputEvent) -> void:
	if finishing:
		return
	if (interactive and partial and age() >= OPEN_TIME and event is InputEventMouseButton
			and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT):
		get_viewport().set_input_as_handled()
		if ranks.size() >= minimum:
			finish_order()
		return
	if (interactive and confirm.is_valid() and age() >= OPEN_TIME and event is InputEventMouseButton
			and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT):
		get_viewport().set_input_as_handled()
		finish(confirm)
		return
	if interactive and (dismissible or cancel.is_valid()) and (
			event.is_action_pressed("ui_cancel") or
			(event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT and event.pressed)):
		get_viewport().set_input_as_handled()
		finish(cancel)
		return
	if not interactive or age() < OPEN_TIME or not event is InputEventMouse:
		return
	var local: Vector2 = frame.get_global_transform_with_canvas().affine_inverse() * event.position
	if event is InputEventMouseMotion:
		if dragging_frame:
			frame_offset += get_global_transform_with_canvas().affine_inverse().basis_xform(event.relative)
			update_frame(1.0)
		elif dragging_thumb:
			drag_thumb(local.x)
		else:
			return
		get_viewport().set_input_as_handled()
	elif event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT and not event.pressed:
			if dragging_frame or dragging_thumb:
				dragging_frame = false
				dragging_thumb = false
				set_first_visible(first_visible)
				get_viewport().set_input_as_handled()
		elif event.pressed and Rect2(Vector2.ZERO, frame.size).has_point(local):
			if thumb != null and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
				set_first_visible(first_visible + (-1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1))
			elif event.button_index != MOUSE_BUTTON_LEFT or not begin_drag(local):
				return
			get_viewport().set_input_as_handled()


func begin_drag(local: Vector2) -> bool:
	if thumb != null:
		var thumb_rect := Rect2(thumb.position, thumb.size)
		var track := Rect2(SLIDER_LEFT - 9, SLIDER_Y - 14, SLIDER_RIGHT - SLIDER_LEFT + 18, 17)
		if thumb_rect.has_point(local) or track.has_point(local):
			if not thumb_rect.has_point(local) and absf(local.x - SLIDER_LEFT) <= 7.0:
				set_first_visible(first_visible - 1)
			elif not thumb_rect.has_point(local) and absf(local.x - SLIDER_RIGHT) <= 7.0:
				set_first_visible(first_visible + 1)
			else:
				dragging_thumb = true
				thumb_grab_offset = local.x - thumb_rect.get_center().x if thumb_rect.has_point(local) else 0.0
				drag_thumb(local.x)
			return true
	if extra_deck or graveyard:
		var interior := PackedVector2Array(GRAVE_INTERIOR if graveyard else EXTRA_INTERIOR)
		dragging_frame = not Geometry2D.is_point_in_polygon(local, interior)
	else:
		dragging_frame = not LIST_INTERIOR.has_point(local)
	return dragging_frame
