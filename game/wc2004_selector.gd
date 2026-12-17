extends MarginContainer

signal selection_changed(id: String, available: bool)

const PROFILE_ORDER := [
	"", "tea", "tristan", "bakura", "trusdale", "yugi",
	"rex", "espa", "weevil", "bonz", "mako", "mai",
	"keith", "joey", "pegasus", "arkana", "rare_hunter", "umbra_lumis",
	"strings", "odion", "ishizu", "marik", "kaiba", "shadi",
	"simon", "yami_bakura", "yami_marik", "duel_computer", "yami_yugi", "ghouls",
]
const GOLD := Color("#ffe475")
const INK := Color("#211337")
const LAVENDER := Color("#e0c3ff")
const SLOT_COUNT := 7
const CENTER_SLOT := 3

var roster: Array
var deck_id: String
var current := 0
var profiles: Texture2D
var locked_profile: Texture2D
var portrait_cache := {}
var slots: Array[Button] = []
var nameplate: Label
var details: Label
var status: Label
var hero: TextureRect
var records: Array[Label] = []
var display_font := SystemFont.new()
var number_font := SystemFont.new()


func setup(entries: Array, selected: String, player_deck: String, sheet: Texture2D) -> void:
	roster = entries
	profiles = sheet
	deck_id = player_deck
	custom_minimum_size = Vector2(660, 424)
	size_flags_horizontal = SIZE_EXPAND_FILL
	for edge in ["left", "right", "top", "bottom"]:
		add_theme_constant_override("margin_" + edge, 16)
	resized.connect(queue_redraw)
	display_font.font_names = PackedStringArray(["Arial Black", "Bahnschrift", "Arial"])
	display_font.font_weight = 800
	display_font.font_italic = true
	number_font.font_names = PackedStringArray(["Consolas", "Courier New"])
	number_font.font_weight = 700
	locked_profile = make_locked_profile()

	var layout := VBoxContainer.new()
	layout.add_theme_constant_override("separation", 13)
	add_child(layout)
	var strip := HBoxContainer.new()
	strip.add_theme_constant_override("separation", 6)
	layout.add_child(strip)
	add_arrow(strip, "‹", -1)
	for slot in range(SLOT_COUNT):
		var tile := Button.new()
		tile.custom_minimum_size = Vector2(64, 69)
		tile.size_flags_horizontal = SIZE_EXPAND_FILL
		tile.add_theme_stylebox_override("hover", frame(Color("#9064d6")))
		tile.add_theme_stylebox_override("pressed", frame(GOLD))
		tile.add_theme_stylebox_override("focus", frame(Color("#c5adfb")))
		tile.pressed.connect(move_selection.bind(slot - CENTER_SLOT))
		strip.add_child(tile)
		# The inset keeps the glyph clear of the selected slot's gold edge.
		var portrait := TextureRect.new()
		portrait.name = "Portrait"
		portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		portrait.texture_filter = TEXTURE_FILTER_NEAREST
		portrait.mouse_filter = MOUSE_FILTER_IGNORE
		tile.add_child(portrait)
		portrait.set_anchors_and_offsets_preset(PRESET_FULL_RECT, PRESET_MODE_MINSIZE, 5)
		slots.append(tile)
	add_arrow(strip, "›", 1)

	var feature := HBoxContainer.new()
	feature.size_flags_vertical = SIZE_EXPAND_FILL
	feature.add_theme_constant_override("separation", 16)
	layout.add_child(feature)
	var copy := VBoxContainer.new()
	copy.size_flags_horizontal = SIZE_EXPAND_FILL
	copy.alignment = BoxContainer.ALIGNMENT_CENTER
	copy.add_theme_constant_override("separation", 9)
	feature.add_child(copy)
	details = add_label(copy, "", 17, GOLD, number_font)
	nameplate = add_label(copy, "", 37, Color.WHITE, display_font)
	nameplate.custom_minimum_size.x = 350
	nameplate.size.x = 350
	nameplate.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	nameplate.add_theme_color_override("font_outline_color", Color("#160d20"))
	nameplate.add_theme_constant_override("outline_size", 8)
	status = add_label(copy, "", 15, LAVENDER)
	status.custom_minimum_size = Vector2(350, 60)
	status.size.x = 350
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var hero_frame := PanelContainer.new()
	hero_frame.custom_minimum_size = Vector2(190, 190)
	hero_frame.size_flags_vertical = SIZE_SHRINK_CENTER
	hero_frame.add_theme_stylebox_override("panel", frame(Color("#b078ef"), 4))
	feature.add_child(hero_frame)
	hero = TextureRect.new()
	hero.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	hero.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	hero.texture_filter = TEXTURE_FILTER_NEAREST
	hero_frame.add_child(hero)

	var record_strip := HBoxContainer.new()
	record_strip.add_theme_constant_override("separation", 7)
	layout.add_child(record_strip)
	for i in range(3):
		var badge := PanelContainer.new()
		badge.size_flags_horizontal = SIZE_EXPAND_FILL
		badge.add_theme_stylebox_override("panel", frame([GOLD, Color("#ff9ea9"), Color("#89dafa")][i], 1))
		record_strip.add_child(badge)
		var value := add_label(badge, "", 18, [GOLD, Color("#ff9ea9"), Color("#89dafa")][i], number_font)
		value.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		value.custom_minimum_size.y = 31
		value.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		records.append(value)
	var empty_band := Control.new()
	empty_band.custom_minimum_size.y = 33
	layout.add_child(empty_band)

	var preferred := roster.find_custom(func(duelist): return duelist.id == selected)
	var first_open := roster.find_custom(func(duelist): return restriction(duelist).is_empty())
	current = preferred if preferred >= 0 else maxi(0, first_open)
	refresh()


func add_arrow(strip: HBoxContainer, glyph: String, step: int) -> void:
	var arrow := Button.new()
	arrow.text = glyph
	arrow.accessibility_name = "Previous duelist" if step < 0 else "Next duelist"
	arrow.custom_minimum_size.x = 45
	arrow.add_theme_font_size_override("font_size", 30)
	arrow.add_theme_stylebox_override("normal", frame(Color("#67469a")))
	arrow.add_theme_stylebox_override("hover", frame(GOLD))
	arrow.pressed.connect(move_selection.bind(step))
	strip.add_child(arrow)


func add_label(parent: Control, value: String, points: int, color: Color, font: Font = null) -> Label:
	var label := Label.new()
	label.text = value
	label.add_theme_font_size_override("font_size", points)
	label.add_theme_color_override("font_color", color)
	if font != null:
		label.add_theme_font_override("font", font)
	parent.add_child(label)
	return label


func frame(accent: Color, weight := 2) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = INK
	style.border_color = accent
	style.set_border_width_all(weight)
	return style


func set_player_deck(id: String) -> void:
	deck_id = id
	refresh()


func move_selection(offset: int) -> void:
	if not roster.is_empty():
		current = posmod(current + offset, roster.size())
		refresh()


func restriction(duelist: Dictionary) -> String:
	if not duelist.available:
		return duelist.get("locked_reason", "Opponent unavailable.")
	return duelist.get("blocked_decks", {}).get(deck_id, "")


func refresh() -> void:
	if roster.is_empty():
		nameplate.text = "No duelists available"
		selection_changed.emit("", false)
		return
	for slot in range(slots.size()):
		var index := posmod(current + slot - CENTER_SLOT, roster.size())
		var duelist: Dictionary = roster[index]
		var reason := restriction(duelist)
		var tile := slots[slot]
		tile.accessibility_name = str(duelist.name)
		tile.tooltip_text = str(duelist.name) if reason.is_empty() else "%s\n%s" % [duelist.name, reason]
		tile.add_theme_stylebox_override("normal", frame(GOLD, 4) if index == current else frame(Color("#67469a")))
		var icon := tile.get_node("Portrait") as TextureRect
		icon.texture = profile(duelist.id) if duelist.available else locked_profile
	var selected: Dictionary = roster[current]
	var reason := restriction(selected)
	nameplate.text = selected.name
	details.text = "LEVEL %d   /   %s" % [selected.level, str(selected.theme).to_upper()]
	status.text = reason
	hero.texture = profile(selected.id) if selected.available else locked_profile
	for i in range(records.size()):
		records[i].text = "%s  %03d" % [["W", "L", "D"][i], int(selected.record[i])]
		records[i].tooltip_text = ["Wins", "Losses", "Draws"][i]
	selection_changed.emit(selected.id, reason.is_empty())


func profile(id: String) -> Texture2D:
	var index := PROFILE_ORDER.find(id)
	if profiles == null or index < 0:
		return locked_profile
	if not portrait_cache.has(id):
		var sprite := AtlasTexture.new()
		sprite.atlas = profiles
		sprite.region = Rect2(19 + (index % 6) * 32, 32 + floori(index / 6.0) * 31, 31, 30)
		sprite.filter_clip = true
		portrait_cache[id] = sprite
	return portrait_cache[id]


func make_locked_profile() -> Texture2D:
	var pixels := Image.create_empty(31, 30, false, Image.FORMAT_RGBA8)
	pixels.fill(Color("#130e29"))
	for y in range(2, 28):
		var color := Color("#244379") if y % 3 < 2 else Color("#3893b2")
		pixels.fill_rect(Rect2i(2, y, 27, 1), color.darkened(0.35 - y * 0.01))
	return ImageTexture.create_from_image(pixels)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), INK)
	draw_rect(Rect2(Vector2(4, 4), size - Vector2(8, 8)), Color("#6336a0"))
	for y in range(8, int(size.y) - 6, 4):
		var color := Color("#6d3dad").lerp(Color("#4b2b7c"), y / maxf(1, size.y))
		draw_rect(Rect2(7, y, size.x - 14, 2), color)
	for x in range(28, int(size.x) - 90, 94):
		var y := 130 + (x % 3) * 35
		draw_polyline(PackedVector2Array([Vector2(x, y), Vector2(x + 37, y - 28),
			Vector2(x + 83, y - 28), Vector2(x + 110, y)]), Color(0.15, 0.08, 0.26, 0.28), 2)
	draw_line(Vector2(7, 96), Vector2(size.x - 7, 96), Color("#b886ec"), 2)
	draw_line(Vector2(7, size.y - 56), Vector2(size.x - 7, size.y - 56), Color("#b886ec"), 2)
