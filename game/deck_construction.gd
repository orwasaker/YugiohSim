extends Control

signal closed
signal import_requested
signal save_requested(deck_name: String, link: String)
signal overwrite_requested(deck_id: String, link: String, stay_editor: bool)
signal page_requested(request: Dictionary)
signal random_deck_requested

const Inspector = preload("res://duel_inspector.gd")
const Art = preload("res://duel_art.gd")
const CardImageFetcher = preload("res://card_image_fetcher.gd")
const BASE := Vector2(800, 600)
const TYPE_XYZ := 0x800000
const TYPE_LINK := 0x4000000
const TYPE_PENDULUM := 0x1000000
const TYPE_LABEL_CELLS := [0,1,4,2,5,3,6,7,8,9,10]
const ICON_PATH := "../deck_c/icon/"
const ICON_KEY := Color("#55ff00")
const CARD_HOVER_GLOW := Color(1.19, 1.19, 1.19)
const PANEL_SHADER = preload("res://deck_panel_sharpness.gdshader")
const DOCK_WIDTH := 125.0
const DOCK_GAP := 8.0
const EXTRA := 0x40 | 0x2000 | 0x800000 | 0x4000000
const FILTERS := ["all", "nor", "mag", "eff", "tra", "fus", "rit", "sync", "xyz", "pend", "link"]
const TITLES := ["ALL", "NORMAL", "SPELL", "EFFECT", "TRAP", "FUSION", "RITUAL", "SYNCHRO", "XYZ", "PENDULUM", "LINK"]
const ORDERS := ["name", "attack", "defense", "level", "attribute", "type"]
const PREFIX := "../deck_c/kabegami/"
const SORT_ART := "../deck_c/filter_small_e/"
const SORT_WINDOW := Rect2(151, 230, 406, 144)
const SORT_DURATION := 0.27
const SORT_REORDER_DURATION := 0.33

var panel_material := ShaderMaterial.new()
var rank_icon: Texture2D
var link_icon: Texture2D
var pendulum_icon: Texture2D
var type_filter_sheet: Texture2D
var stage := Control.new()
var filter_dock := VBoxContainer.new()
var filter_buttons: Array[Button] = []
var show_anime := true
var owned_only := false
var trunk_editor := false
var name_query := ""
var text_query := ""
var shelving := Control.new()
var browser := Control.new()
var details := Inspector.new()
var preview: TextureRect
var filters: Control
var shelf_grid: TextureRect
var shelf_tiles: Array[Control] = []
var catalogue_motion: Tween
var drag_card: Dictionary = {}
var drag_section := ""
var drag_index := -1
var drag_start := Vector2.ZERO
var dragged_face: TextureRect
var drag_face: TextureRect
var drag_original := Color.WHITE
var art: Art
var deck_picker := MenuButton.new()
var face_cache := {}
var face_for: Callable
var is_artwork_rejected: Callable
var toggle_artwork: Callable
var back: Texture2D
var deck: Dictionary
var expanded := false
var dirty := false
var category := 0
var ordering := 0
var offset := 0
var total := 0
var cards: Array = []
var serial := 0
var waiting := false
var requested_offset := 0
var flip: Tween
var inspected := -1
var thumb_cache := {}
var filter_word: TextureRect
var type_buttons: Array[TextureButton] = []
var track: VScrollBar
var context := PopupMenu.new()
var context_card: Dictionary
var context_section: String
var context_index := -1
var sort_menu: Control
var sort_motion: Tween
var sort_closing := false
var sort_dragging := false
var sort_drag_offset := Vector2.ZERO

func setup(data: Dictionary, graphics: Art, cover: Texture2D, lookup: Callable) -> void:
	deck = data.duplicate(true)
	trunk_editor = bool(deck.get("wc2004_trunk", false))
	art = graphics
	back = cover
	face_for = lookup
	panel_material.shader = PANEL_SHADER
	var link_pixels := Image.load_from_file(ProjectSettings.globalize_path("res://assets/deck_link_rating.png"))
	# Clear the small multiplier so the row can render a legible one.
	link_pixels.fill_rect(Rect2i(13,11,6,5), Color.TRANSPARENT)
	link_icon = ImageTexture.create_from_image(link_pixels)
	pendulum_icon = ImageTexture.create_from_image(Image.load_from_file(
		ProjectSettings.globalize_path("res://assets/deck_pendulum_scale.png")))
	rank_icon = ImageTexture.create_from_image(Image.load_from_file(
		ProjectSettings.globalize_path("res://assets/deck_xyz_rank.png")))
	type_filter_sheet = ImageTexture.create_from_image(Image.load_from_file(
		ProjectSettings.globalize_path("res://assets/deck_type_filters.png")))
	size_flags_vertical = SIZE_EXPAND_FILL
	size_flags_horizontal = SIZE_EXPAND_FILL
	add_child(stage)
	stage.size = BASE
	stage.clip_contents = true
	plate(stage, "kabegami_l_e", Rect2(0,0,217,600))
	deck_picker.flat = true
	deck_picker.accessibility_name = "Choose deck"
	deck_picker.tooltip_text = str(deck.name)
	deck_picker.size = Vector2(214,49)
	deck_picker.self_modulate.a = 0.0
	stage.add_child(deck_picker)
	stage.add_child(shelving)
	stage.add_child(browser)
	plate(stage, "right", Rect2(769,0,31,600))
	build_catalogue_scrollbar()
	build_inspector()
	action(stage, "back_1_e", "back_2_e", Rect2(60,553,95,39), "Back", leave)
	action(stage, "export_1_e", "export_2_e", Rect2(17,55,87,23), "Export YDKE", export_deck)
	action(stage, "import_1_e", "import_2_e", Rect2(107,55,88,23), "Import YDKE", import_clicked)
	add_child(context)
	context.id_pressed.connect(context_choice)
	resized.connect(fit)
	fit()
	build_shelves()
	build_browser()

func add_catalogue_controls(style: Callable) -> void:
	add_child(filter_dock)
	filter_dock.add_theme_constant_override("separation", 6)
	var callbacks: Array[Callable] = [
		toggle_anime,
		toggle_owned,
		show_search.bind(true),
		show_search.bind(false),
	]
	for callback in callbacks:
		var button := Button.new()
		style.call(button)
		button.clip_text = false
		button.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		button.pressed.connect(callback)
		filter_dock.add_child(button)
		filter_buttons.append(button)
	var save := Button.new()
	style.call(save)
	save.text = "Save Changes"
	save.disabled = not bool(deck.get("can_overwrite", false))
	save.tooltip_text = "Update the original deck file." if not save.disabled else "Use Save As Copy to name and save this deck."
	save.pressed.connect(func(): overwrite_requested.emit(str(deck.id), ydke(), true))
	filter_dock.add_child(save)
	var copy := Button.new()
	style.call(copy)
	copy.text = "Save As Copy"
	copy.pressed.connect(save_copy)
	filter_dock.add_child(copy)
	if trunk_editor:
		var random_deck := Button.new()
		style.call(random_deck)
		random_deck.clip_text = false
		random_deck.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		random_deck.text = "Generate Random Deck"
		random_deck.tooltip_text = "Build from your Trunk and replace the previous Random Trunk Deck."
		random_deck.pressed.connect(func(): confirm_replacement(random_deck_requested.emit))
		filter_dock.add_child(random_deck)
	update_catalogue_controls()
	fit()


func fit() -> void:
	var layout_width := BASE.x + DOCK_WIDTH + DOCK_GAP * 2
	var factor := minf(size.x / layout_width, size.y / BASE.y)
	stage.scale = Vector2.ONE * factor
	var centered := (size - BASE * factor) / 2
	stage.position = Vector2(minf(centered.x, size.x - layout_width * factor), centered.y)
	filter_dock.scale = Vector2.ONE * factor
	filter_dock.position = stage.position + Vector2(BASE.x + DOCK_GAP, 12) * factor
	filter_dock.size.x = DOCK_WIDTH


func toggle_anime() -> void:
	show_anime = not show_anime
	apply_catalogue_filters()


func toggle_owned() -> void:
	owned_only = not owned_only
	apply_catalogue_filters()


func update_catalogue_controls() -> void:
	filter_buttons[0].text = "Anime/Manga: " + ("On" if show_anime else "Off")
	filter_buttons[1].text = "Owned Cards" if owned_only else "All Cards"
	filter_buttons[1].tooltip_text = "Owned cards appear in a saved deck or a bundled Training deck."
	if trunk_editor:
		filter_buttons[0].hide()
		filter_buttons[1].text = "WC 2004 Trunk"
		filter_buttons[1].tooltip_text = "Available copies from your WC 2004 booster collection."
		filter_buttons[1].disabled = true
	filter_buttons[2].text = "Search Name" if name_query.is_empty() else "Search Name (On)"
	filter_buttons[3].text = "Search Textbox" if text_query.is_empty() else "Search Textbox (On)"
	filter_buttons[2].tooltip_text = name_query
	filter_buttons[3].tooltip_text = text_query


func show_search(search_name: bool) -> void:
	var dialog := ConfirmationDialog.new()
	dialog.title = "Search Name" if search_name else "Search Textbox"
	dialog.ok_button_text = "Search"
	dialog.add_button("Clear", true, "clear")
	var field := LineEdit.new()
	field.placeholder_text = "Card name" if search_name else "Card text"
	field.accessibility_name = field.placeholder_text
	field.text = name_query if search_name else text_query
	field.max_length = 100
	dialog.add_child(field)
	add_child(dialog)
	dialog.register_text_enter(field)
	var apply := func(query: String):
		if search_name:
			name_query = query.strip_edges()
		else:
			text_query = query.strip_edges()
		apply_catalogue_filters()
		dialog.queue_free()
	dialog.confirmed.connect(func(): apply.call(field.text))
	dialog.custom_action.connect(func(_action): apply.call(""))
	dialog.canceled.connect(dialog.queue_free)
	dialog.popup_centered(Vector2i(420,110))
	field.grab_focus()
	field.select_all()


func apply_catalogue_filters() -> void:
	update_catalogue_controls()
	if not expanded:
		toggle_catalog()
	change_filter(category)


func image(parent: Control, tex: Texture2D, rect: Rect2) -> TextureRect:
	var tile := TextureRect.new()
	tile.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tile.mouse_filter = MOUSE_FILTER_IGNORE
	tile.texture = tex
	tile.position = rect.position
	tile.size = rect.size
	parent.add_child(tile)
	return tile

func plate(parent: Control, file: String, rect: Rect2) -> TextureRect:
	var panel := image(parent, art.bitmap(PREFIX + file), rect)
	panel.material = panel_material
	return panel

func label(parent: Control, value: String, rect: Rect2, pixels: int, color: Color) -> Label:
	var item := Label.new()
	item.text = value
	item.position = rect.position
	item.size = rect.size
	item.clip_text = true
	item.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	item.mouse_filter = MOUSE_FILTER_IGNORE
	item.add_theme_font_size_override("font_size", pixels)
	item.add_theme_color_override("font_color", color)
	parent.add_child(item)
	return item

func action(parent: Control, normal: String, hover: String, rect: Rect2, title: String, callback: Callable) -> TextureButton:
	var b := TextureButton.new()
	b.accessibility_name = title
	b.tooltip_text = title
	if normal.ends_with("_e") or normal.begins_with("yajirusi"):
		var base := "kabegami_l_e" if normal.ends_with("_e") else "kaban2"
		b.texture_normal = art.crop(PREFIX + base,rect)
		b.texture_hover = art.bitmap(PREFIX + normal,Color("#bf11ff"))
		b.texture_pressed = art.bitmap(PREFIX + hover,Color("#bf11ff"))
	else:
		b.texture_normal = art.bitmap(PREFIX + normal)
		b.texture_hover = art.bitmap(PREFIX + hover)
		b.texture_pressed = b.texture_hover
	b.ignore_texture_size = true
	b.stretch_mode = TextureButton.STRETCH_SCALE
	b.position = rect.position
	b.size = rect.size
	parent.add_child(b)
	b.pressed.connect(callback)
	return b

func clear(parent: Control) -> void:
	for child in parent.get_children():
		parent.remove_child(child)
		child.queue_free()

func build_inspector() -> void:
	stage.add_child(details)
	details.setup(art)
	details.custom_minimum_size = Vector2.ZERO
	details.mouse_filter = MOUSE_FILTER_IGNORE
	details.surface.mouse_filter = MOUSE_FILTER_IGNORE
	details.surface.get_child(0).hide()
	for meter in details.meters:
		meter.hide()
	details.size = Inspector.PANEL_SIZE
	details.picture.hide()
	details.proportional_thumb = true
	details.hide_spell_trap_type = true
	details.scroll.position = Vector2(15,388)
	details.scroll.size = Vector2(164,133)
	details.track.position = Vector2(194,396)
	details.track.size = Vector2(10,135)
	for style in ["scroll", "scroll_focus"]:
		details.track.add_theme_stylebox_override(style, StyleBoxEmpty.new())
	var knob := details.texture_style(art.bitmap(PREFIX+"bar"), 5.0)
	knob.set_content_margin(SIDE_LEFT, 0)
	knob.set_content_margin(SIDE_RIGHT, 0)
	for style in ["grabber","grabber_highlight","grabber_pressed"]:
		details.track.add_theme_stylebox_override(style, knob)
	details.track.set_deferred("size", Vector2(10,135))
	for i in range(2):
		var arrow := details.arrows[i]
		var bounds := Rect2(193, 384 if i == 0 else 531, 12, 12)
		var arrow_tex := art.crop(PREFIX + "kabegami_l_e", bounds, Color.TRANSPARENT)
		arrow.ignore_texture_size = true
		arrow.stretch_mode = TextureButton.STRETCH_SCALE
		arrow.position = bounds.position
		arrow.size = bounds.size
		arrow.texture_normal = arrow_tex
		arrow.texture_disabled = arrow_tex
		arrow.texture_hover = arrow_tex
		arrow.texture_pressed = arrow_tex
	details.sync_scrollbar()
	details.stat_divider.position.y = 523
	details.stats.position.y = 525
	preview = image(stage, back, Rect2(7,88,201,291))
	preview.pivot_offset = preview.size / 2

func inspect(card: Dictionary) -> void:
	if inspected == int(card.id):
		return
	inspected = int(card.id)
	var face: Texture2D = face_texture(card)
	details.show_card(card, face)
	if flip:
		flip.kill()
	flip = create_tween()
	flip.tween_property(preview, "scale:x", 0.0, 0.2 * preview.scale.x)
	flip.tween_callback(func(): preview.texture = face if face else back)
	flip.tween_property(preview, "scale:x", 1.0, 0.2)

func build_shelves() -> void:
	clear(shelving)
	shelf_tiles.clear()
	var width := 361 if expanded else 461
	# Keep the count rail at its native width while compressing the grid.
	var bg := PREFIX + "kabegami_c"
	image(shelving, art.crop(bg, Rect2(0,0,38,600)), Rect2(217,0,38,600)).material = panel_material
	shelf_grid = image(shelving, art.crop(bg, Rect2(38,0,423,600)), Rect2(255,0,width-38,600))
	shelf_grid.material = panel_material
	var counts := [0,0,0,0,0,deck.main.size(),deck.side.size(),deck.extra.size()]
	for card in deck.main:
		var flags := int(card.type_flags)
		var group := 2 if flags & 2 else 3 if flags & 4 else 4 if flags & 0x80 else 0 if flags & 16 else 1
		counts[group] += 1
	var ys := [71,118,165,212,259,346,460,564]
	for i in range(counts.size()):
		var digits := str(counts[i])
		for j in range(digits.length()):
			var glyph := art.crop("../deck_c/font/font_big",Rect2(int(digits[j])*10,0,10,15),Color.TRANSPARENT)
			var start_x := 233.0 - digits.length() * 5 if i >= 6 else 246.0 - digits.length() * 10
			var y: int = ys[i] if i >= 6 else ys[i] + 5
			image(shelving,glyph,Rect2(start_x+j*10,y,10,15))
	for section in ["main","side","extra"]:
		var entries: Array = deck[section]
		for index in range(entries.size()):
			var card: Dictionary = entries[index]
			var tile := image(shelving, face_texture(card), shelf_slot(section, index, width))
			tile.set_meta("section", section)
			tile.set_meta("index", index)
			shelf_tiles.append(tile)
			wire_card(tile,tile,card,section,index)


func shelf_slot(section: String, index: int, width: float) -> Rect2:
	var count: int = deck[section].size()
	var columns := maxi(10, ceili(count / 4.0)) if section == "main" else maxi(10,count)
	var step := (width - 117.0) / (columns - 1)
	var y := 23 + floori(float(index)/columns)*95 if section == "main" else 412 if section == "side" else 522
	return Rect2(262 + (index % columns)*step,y,48,71)


func wire_card(tile: Control, face: TextureRect, card: Dictionary, section: String, index: int) -> void:
	tile.mouse_filter = MOUSE_FILTER_STOP
	var normal := face.self_modulate
	tile.mouse_entered.connect(func():
		face.self_modulate = normal * CARD_HOVER_GLOW
		inspect(card))
	tile.mouse_exited.connect(func(): face.self_modulate = normal)
	tile.gui_input.connect(func(event):
		if event is InputEventMouseButton and event.pressed:
			match event.button_index:
				MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
					if section == "catalog":
						wheel_catalogue(event.button_index)
				MOUSE_BUTTON_LEFT:
					if catalogue_motion == null or not catalogue_motion.is_running():
						if section != "catalog" or available_copies(card) > 0:
							drag_card = card
							drag_section = section
							drag_index = index
							drag_start = stage_point(tile.get_global_transform_with_canvas() * event.position)
							drag_face = face
				MOUSE_BUTTON_RIGHT:
					if event.shift_pressed:
						show_context(card,section,index)
			tile.accept_event())


func build_browser() -> void:
	if catalogue_motion != null and catalogue_motion.is_running():
		return
	clear(browser)
	var x := 578 if expanded else 678
	browser.position = Vector2(x,0)
	plate(browser,"kaban2",Rect2(0,0,190,600))
	action(browser,"yajirusi_1","yajirusi_2",Rect2(8,4,29,29),"Card details",toggle_catalog)
	if expanded:
		build_filters()
	for i in range(cards.size()):
		var card: Dictionary = cards[i]
		var y := 39 + i*56
		var face := image(browser, thumbnail(card), Rect2(9,y,33,49))
		var copies := available_copies(card)
		if copies == 0:
			face.self_modulate = Color(0.39,0.39,0.42)
		var flags := int(card.type_flags)
		var is_link := bool(flags & TYPE_LINK)
		var is_pendulum := bool(flags & TYPE_PENDULUM)
		if expanded:
			var title_window := Control.new()
			title_window.position = Vector2(48, y - 3 if is_pendulum else y)
			title_window.size = Vector2(130, 25)
			title_window.clip_contents = true
			title_window.mouse_filter = MOUSE_FILTER_IGNORE
			browser.add_child(title_window)
			label(title_window, str(card.name), Rect2(Vector2.ZERO, title_window.size), 11, Color.WHITE)
			if flags & 1:
				var stats := stat(card.attack) if is_link else stat(card.attack)+"/"+stat(card.defense)
				var stats_y := y + (19 if is_pendulum else 28)
				draw_stat_line(stats,Vector2(48,stats_y+2))
				draw_icons(card,stats_y)
				if is_pendulum:
					draw_pendulum_scale(card, Vector2(111,y+35))
			else:
				draw_spell_trap_icons(flags, y+28)
		elif flags & 1:
			draw_stat_line(stat(card.attack),Vector2(53,y+(1 if is_pendulum else 8)))
			if is_link:
				draw_rating(card, Vector2(49,y+24))
			else:
				draw_stat_line(stat(card.defense),Vector2(53,y+(15 if is_pendulum else 25)))
				if is_pendulum:
					draw_pendulum_scale(card, Vector2(47,y+29))
		var remaining := label(browser,str(copies),Rect2(29,y+31,13,18),12,Color.WHITE)
		remaining.add_theme_constant_override("outline_size",3)
		var hit := Control.new()
		hit.position = Vector2(7,y)
		hit.size = Vector2(177 if expanded else 84,50)
		browser.add_child(hit)
		wire_card(hit,face,card,"catalog",i)
	track.max_value = maxi(0, total - 10)
	track.visible = total > 10
	track.set_value_no_signal(requested_offset)


func build_catalogue_scrollbar() -> void:
	# Leave the two painted arrow buttons and the cyan rails exposed.
	track = VScrollBar.new()
	track.position = Vector2(781,64)
	track.size = Vector2(10,502)
	track.step = 1
	track.hide()
	stage.add_child(track)
	for style in ["scroll", "scroll_focus"]:
		track.add_theme_stylebox_override(style, StyleBoxEmpty.new())
	var knob := StyleBoxTexture.new()
	knob.texture = art.bitmap(PREFIX+"bar")
	for edge in [SIDE_TOP, SIDE_BOTTOM]:
		knob.set_content_margin(edge, 12.0)
	for edge in [SIDE_LEFT, SIDE_RIGHT]:
		knob.set_content_margin(edge, 0.0)
	for style in ["grabber","grabber_highlight","grabber_pressed"]:
		track.add_theme_stylebox_override(style, knob)
	track.value_changed.connect(func(value): scroll_to(int(value)))
	track.gui_input.connect(func(event: InputEvent):
		if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			wheel_catalogue(event.button_index)
			track.accept_event())
	for direction: int in [-1, 1]:
		var arrow := Button.new()
		arrow.accessibility_name = "Scroll catalogue up" if direction < 0 else "Scroll catalogue down"
		arrow.position = Vector2(780, 52 if direction < 0 else 567)
		arrow.size = Vector2(12, 12)
		arrow.flat = true
		arrow.pressed.connect(func(): scroll_to(requested_offset + direction))
		stage.add_child(arrow)


func wheel_catalogue(button: MouseButton) -> void:
	var rows := maxi(1, ceili(float(total - 10) / 180.0))
	scroll_to(requested_offset + (-rows if button == MOUSE_BUTTON_WHEEL_UP else rows))


func face_texture(card: Dictionary) -> Texture2D:
	var code := int(card.id)
	if not face_cache.has(code):
		if face_cache.size() >= 96:
			face_cache.erase(face_cache.keys()[0])
		face_cache[code] = face_for.call(card)
	return face_cache[code]

func thumbnail(card: Dictionary) -> Texture2D:
	var code := int(card.id)
	if not thumb_cache.has(code):
		var texture: Texture2D
		var path := str(card.image)
		var pixels := Image.load_from_file(path) if not path.is_empty() and code != 70781052 else null
		if pixels != null and not pixels.is_empty() and not card.get("anime_manga", false) and (
				card.get("artwork_selected", false) or CardImageFetcher.is_hd(pixels.get_size())):
			pixels.resize(66, 98, Image.INTERPOLATE_BILINEAR)
			texture = ImageTexture.create_from_image(pixels)
		else:
			# Share the live texture so a sharper download also updates the visible thumbnail.
			texture = face_for.call(card)
		if thumb_cache.size() >= 80:
			thumb_cache.erase(thumb_cache.keys()[0])
		thumb_cache[code] = texture if texture != null else back
	return thumb_cache[code]

func stat(value: int) -> String:
	return "?" if value < 0 else str(value)

func draw_stat_line(value: String, origin: Vector2) -> void:
	for symbol in value:
		if symbol == "?":
			label(browser, symbol, Rect2(origin + Vector2(0,-1), Vector2(9,15)), 14, Color.PLUM)
			origin.x += 9
			continue
		var rect := Rect2(origin, Vector2(6,13))
		if symbol == "/":
			image(browser,art.bitmap("../deck_c/font/font_k_sura"),rect)
		else:
			var glyph := art.crop("../deck_c/font/font_k_kousyu",Rect2(int(symbol)*6,0,6,13))
			image(browser,glyph,rect)
		origin.x += 6


func draw_icons(card: Dictionary,y: int) -> void:
	var attr := int(card.get("attribute",0))
	var race := int(card.get("race",0))
	if attr > 0:
		draw_row_icon(icon_cell("icon_zokusei", [4,2,3,5,0,1,9][clampi(roundi(log(attr)/log(2)),0,6)]), Vector2(112,y))
	var race_texture := art.race_icon(race)
	if race_texture != null:
		draw_row_icon(race_texture, Vector2(129,y))
	draw_rating(card, Vector2(147,y))


func icon_cell(file: String, cell: int) -> Texture2D:
	return art.crop(ICON_PATH + file, Rect2(cell*16,0,16,16), ICON_KEY)


func draw_row_icon(texture: Texture2D, origin: Vector2, width := 16) -> void:
	image(browser, texture, Rect2(origin, Vector2(width,16))).texture_filter = TEXTURE_FILTER_LINEAR


func draw_spell_trap_icons(flags: int, y: int) -> void:
	draw_row_icon(icon_cell("icon_zokusei", 7 if flags & 2 else 8), Vector2(109,y))
	var masks := [0x100000, 0x80000, 0x40000, 0x20000, 0x10000, 0x80]
	for i in range(masks.size()):
		if flags & masks[i]:
			draw_row_icon(icon_cell("icon_mahouwana", i), Vector2(126,y))
			break


func draw_rating(card: Dictionary, origin: Vector2) -> void:
	var flags := int(card.type_flags)
	var icon := art.bitmap(ICON_PATH + "icon_star", ICON_KEY)
	if flags & TYPE_LINK:
		icon = link_icon
	elif flags & TYPE_XYZ:
		icon = rank_icon
	draw_row_icon(icon, origin, 19)
	if flags & TYPE_LINK:
		var multiplier := label(browser, "×", Rect2(origin + Vector2(11,5), Vector2(9,13)), 12, Color("#d4e4ff"))
		multiplier.add_theme_color_override("font_outline_color", Color("#161b50"))
		multiplier.add_theme_constant_override("outline_size", 2)
	label(browser, str(int(card.level)), Rect2(origin + Vector2(19,0), Vector2(15,17)),
		11, Color.SKY_BLUE)


func draw_pendulum_scale(card: Dictionary, origin: Vector2) -> void:
	draw_row_icon(pendulum_icon, origin, 19)
	var left := str(int(card.get("left_scale", 0)))
	var right := str(int(card.get("right_scale", 0)))
	var value := RichTextLabel.new()
	value.position = origin + Vector2(19,1)
	value.size = Vector2(32 if expanded else 25,15)
	value.scroll_active = false
	value.mouse_filter = MOUSE_FILTER_IGNORE
	value.add_theme_font_size_override("normal_font_size", 10 if expanded else 8)
	value.push_color(Color.SKY_BLUE)
	value.add_text(left)
	value.pop()
	value.add_text("/")
	value.push_color(Color.SALMON)
	value.add_text(right)
	value.pop()
	browser.add_child(value)


func _process(_delta: float) -> void:
	if is_instance_valid(filter_word) and filter_word.is_inside_tree():
		filter_word.visible = not type_buttons.has(get_viewport().gui_get_hovered_control() as TextureButton)


func build_filters() -> void:
	type_buttons.clear()
	filters = Control.new()
	browser.add_child(filters)
	plate(filters,"filter_mini",Rect2(44,0,106,34))
	var inset := ColorRect.new()
	inset.position = Vector2(49,6)
	inset.size = Vector2(99,23)
	inset.color = Color("#181c36")
	inset.mouse_filter = MOUSE_FILTER_IGNORE
	filters.add_child(inset)
	for i in range(FILTERS.size()):
		var pos := Vector2(49,6) if i == 0 else Vector2(69+floori((i-1)/2.0)*16,6+((i-1)%2)*12)
		var cell := Rect2(pos, Vector2(19,23) if i == 0 else Vector2(15,11))
		var button: TextureButton
		if i < 7:
			var stem := "f_"+str(FILTERS[i])
			button = action(filters,stem+"_1",stem+"_2",cell,TITLES[i],change_filter.bind(i))
		else:
			var sprite := AtlasTexture.new()
			sprite.atlas = type_filter_sheet
			sprite.region = Rect2(12,23+(i-7)*142,360,110)
			sprite.filter_clip = true
			button = TextureButton.new()
			button.texture_normal = sprite
			button.ignore_texture_size = true
			button.stretch_mode = TextureButton.STRETCH_SCALE
			button.position = cell.position
			button.size = cell.size
			button.accessibility_name = TITLES[i]
			button.mouse_entered.connect(func(): button.self_modulate = CARD_HOVER_GLOW)
			button.mouse_exited.connect(func(): button.self_modulate = Color.WHITE)
			button.pressed.connect(change_filter.bind(i))
			filters.add_child(button)
		button.tooltip_text = ""
		type_buttons.append(button)
	var word := art.crop(ICON_PATH + "icon_syurui_extended_full_e",
		Rect2(TYPE_LABEL_CELLS[category]*89,0,89,14), ICON_KEY)
	filter_word = image(filters, word, Rect2(54,10,89,14))
	var sort_button := TextureButton.new()
	sort_button.texture_normal = art.crop("../deck_c/icon/icon_sort",Rect2([0,1,2,5,4,3][ordering]*35,0,35,34))
	sort_button.position = Vector2(147,0)
	sort_button.accessibility_name = "Sort by "+str(ORDERS[ordering]).capitalize()
	sort_button.tooltip_text = sort_button.accessibility_name
	filters.add_child(sort_button)
	sort_button.pressed.connect(func():
		ordering = (ordering+1)%ORDERS.size()
		change_filter(category))

func toggle_catalog() -> void:
	if catalogue_motion != null and catalogue_motion.is_running():
		return
	var opening := not expanded
	catalogue_motion = create_tween().set_trans(Tween.TRANS_LINEAR)
	if opening:
		expanded = true
		var animation := catalogue_motion
		catalogue_motion = null
		build_browser()
		catalogue_motion = animation
		browser.position.x = 678
		filters.position.y = -34
	else:
		catalogue_motion.tween_property(filters, "position:y", -34.0, 0.13)
	var target_x := 578.0 if opening else 678.0
	catalogue_motion.tween_method(place_catalogue, browser.position.x, target_x, 0.23)
	if opening:
		catalogue_motion.tween_property(filters, "position:y", 0.0, 0.13)
	catalogue_motion.finished.connect(func():
		catalogue_motion = null
		expanded = opening
		build_browser())


func place_catalogue(x: float) -> void:
	browser.position.x = x
	var width := x - 217.0
	shelf_grid.size.x = width - 38.0
	for tile in shelf_tiles:
		tile.position = shelf_slot(str(tile.get_meta("section")), int(tile.get_meta("index")), width).position


func change_filter(index: int) -> void:
	category = index
	offset = 0
	requested_offset = 0
	cards = []
	build_browser()
	request_page()


func open_deck_sort() -> void:
	sort_menu = image(stage, art.bitmap(SORT_ART + "w_filter_small"), SORT_WINDOW)
	sort_menu.name = "DeckSortMenu"
	sort_menu.z_index = 4
	sort_menu.mouse_filter = MOUSE_FILTER_STOP
	sort_menu.gui_input.connect(func(event: InputEvent):
		if not sort_closing and event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
			var pointer: Vector2 = sort_menu.get_global_transform_with_canvas() * event.position
			sort_drag_offset = stage_point(pointer) - sort_menu.position
			sort_dragging = true)
	sort_menu.pivot_offset = SORT_WINDOW.size * 0.5
	sort_menu.scale = Vector2.ONE * 1.10
	sort_menu.modulate.a = 0.0
	var columns := [["name", "atk", "def"], ["type", "attribute", "level"]]
	for column_index in range(columns.size()):
		for row_index in range(columns[column_index].size()):
			var key: String = columns[column_index][row_index]
			var sprite := art.bitmap(SORT_ART + key + "_1")
			if sprite == null:
				continue
			var button := TextureButton.new()
			button.accessibility_name = "Sort deck by " + key.capitalize()
			button.texture_hover = sprite
			button.texture_pressed = art.bitmap(SORT_ART + key + "_2")
			button.ignore_texture_size = true
			button.stretch_mode = TextureButton.STRETCH_SCALE
			button.position = Vector2(34 if column_index == 0 else 212, 30 + row_index * 33)
			button.size = sprite.get_size()
			button.pressed.connect(close_deck_sort.bind(key))
			sort_menu.add_child(button)
	sort_motion = create_tween().set_parallel()
	sort_motion.tween_property(sort_menu, "scale", Vector2.ONE, SORT_DURATION)
	sort_motion.tween_property(sort_menu, "modulate:a", 1.0, SORT_DURATION)


func close_deck_sort(key := "") -> void:
	if sort_closing:
		return
	sort_closing = true
	sort_dragging = false
	sort_motion.kill()
	sort_motion = create_tween().set_parallel()
	sort_motion.tween_property(sort_menu, "scale", Vector2.ONE * 0.91, SORT_DURATION)
	sort_motion.tween_property(sort_menu, "modulate:a", 0.0, SORT_DURATION)
	if not key.is_empty():
		sort_motion.chain().tween_interval(0.05)
	sort_motion.finished.connect(func():
		sort_menu.queue_free()
		sort_menu = null
		sort_closing = false
		if not key.is_empty():
			sort_deck(key))


func sort_deck(key: String) -> void:
	var field: String = {"atk": "attack", "def": "defense", "type": "type_flags"}.get(key, key)
	var old_positions := {}
	var width := browser.position.x - 217.0
	for section in ["main", "side", "extra"]:
		var entries: Array = deck[section]
		var sorted := entries.duplicate()
		sorted.sort_custom(func(a: Dictionary, b: Dictionary):
			var a_group := int(a.type_flags) & 7
			var b_group := int(b.type_flags) & 7
			if a_group != b_group:
				return a_group < b_group
			if field != "name" and int(a.get(field, 0)) != int(b.get(field, 0)):
				return int(a.get(field, 0)) > int(b.get(field, 0))
			var names := str(a.name).naturalnocasecmp_to(str(b.name))
			return names < 0 if names != 0 else int(a.id) < int(b.id))
		if entries != sorted:
			var positions := {}
			for index in range(entries.size()):
				var id := int(entries[index].id)
				if not positions.has(id):
					positions[id] = []
				positions[id].append(shelf_slot(section, index, width).position)
			old_positions[section] = positions
			deck[section] = sorted
	if old_positions.is_empty():
		return
	changed()
	for tile in shelf_tiles:
		var section: String = tile.get_meta("section")
		if not old_positions.has(section):
			continue
		var index: int = tile.get_meta("index")
		var id := int(deck[section][index].id)
		var destination := tile.position
		tile.position = old_positions[section][id].pop_front()
		if tile.position != destination:
			tile.create_tween().tween_property(tile, "position", destination, SORT_REORDER_DURATION)

func scroll_to(value: int) -> void:
	requested_offset = clampi(value,0,maxi(0,total-10))
	track.set_value_no_signal(requested_offset)
	if not waiting and requested_offset != offset:
		request_page()

func request_page() -> void:
	serial += 1
	waiting = true
	page_requested.emit({
		"command": "construction_page", "serial": serial, "category": FILTERS[category],
		"order": ORDERS[ordering], "offset": requested_offset, "show_anime": show_anime,
		"owned_only": owned_only, "wc2004_trunk": trunk_editor,
		"name_query": name_query, "text_query": text_query,
	})

func receive_page(data: Dictionary) -> void:
	if int(data.serial) != serial:
		return
	waiting = false
	total = int(data.total)
	offset = int(data.offset)
	if clampi(requested_offset,0,maxi(0,total-10)) != offset:
		request_page()
		return
	cards = data.cards
	build_browser()

func used(code: int) -> int:
	var count := 0
	for section in ["main","extra","side"]:
		for card in deck[section]:
			if int(card.id) == code:
				count += 1
	return count


func available_copies(card: Dictionary) -> int:
	var limit := mini(3, int(card.get("owned_copies", 0))) if trunk_editor else 3
	return maxi(0, limit - used(int(card.id)))

func home_section(card: Dictionary) -> String:
	return "extra" if int(card.type_flags) & EXTRA else "main"

func add_card(card: Dictionary, section: String) -> void:
	if available_copies(card) > 0 and deck[section].size() < (60 if section=="main" else 15):
		deck[section].append(card)
		changed()

func remove_card(section: String,index: int) -> void:
	deck[section].remove_at(index)
	changed()

func stage_point(viewport_point: Vector2) -> Vector2:
	return stage.get_global_transform_with_canvas().affine_inverse() * viewport_point


func _input(event: InputEvent) -> void:
	if is_instance_valid(sort_menu):
		if sort_dragging:
			if event is InputEventMouseMotion:
				var destination := stage_point(event.position) - sort_drag_offset
				sort_menu.position = destination.clamp(Vector2.ZERO, BASE - sort_menu.size)
				get_viewport().set_input_as_handled()
				return
			if event is InputEventMouseButton and not event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
				sort_dragging = false
				get_viewport().set_input_as_handled()
				return
		var escape: bool = event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE
		var outside_click: bool = event is InputEventMouseButton and event.pressed and (
			event.button_index == MOUSE_BUTTON_RIGHT or (event.button_index == MOUSE_BUTTON_LEFT
				and not sort_menu.get_global_rect().has_point(event.position)))
		if escape or outside_click:
			close_deck_sort()
			get_viewport().set_input_as_handled()
		return
	if (drag_card.is_empty() and not context.visible and event is InputEventMouseButton
			and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT
			and not event.shift_pressed and Rect2(Vector2.ZERO, BASE).has_point(stage_point(event.position))):
		open_deck_sort()
		get_viewport().set_input_as_handled()
		return
	if drag_card.is_empty() and event is InputEventMouseButton and event.pressed:
		if event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN] and scroll_description_wheel(event):
			get_viewport().set_input_as_handled()
			return
	if drag_card.is_empty():
		return
	if event is InputEventMouseMotion:
		var point := stage_point(event.position)
		if not is_instance_valid(dragged_face) and point.distance_to(drag_start) >= 5.0:
			if not is_instance_valid(drag_face):
				cancel_drag()
				return
			dragged_face = image(stage, drag_face.texture, Rect2(point, drag_face.size))
			dragged_face.z_index = 5
			var outline := ReferenceRect.new()
			outline.editor_only = false
			outline.border_color = Color.GOLD
			outline.border_width = 1.5
			outline.mouse_filter = MOUSE_FILTER_IGNORE
			outline.size = dragged_face.size
			dragged_face.add_child(outline)
			if drag_section != "catalog" and is_instance_valid(drag_face):
				drag_original = drag_face.modulate
				drag_face.modulate.a = 0.35
		if is_instance_valid(dragged_face):
			dragged_face.position = point - dragged_face.size * 0.5
	elif event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT and not event.pressed:
			finish_drag(stage_point(event.position))
		elif event.button_index == MOUSE_BUTTON_RIGHT and event.pressed:
			cancel_drag()
			get_viewport().set_input_as_handled()


func scroll_description_wheel(event: InputEventMouseButton) -> bool:
	var point := stage_point(event.position)
	# Keep wheel scrolling available to the catalogue while the pointer is over it.
	if inspected < 0 or point.x >= browser.position.x or not Rect2(Vector2.ZERO, BASE).has_point(point):
		return false
	var scrollbar := details.scroll.get_v_scroll_bar()
	if scrollbar.max_value <= scrollbar.page:
		return false
	if details.scroll_animation != null and details.scroll_animation.is_valid():
		details.scroll_animation.kill()
	var direction := -1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1
	scrollbar.value += direction * Inspector.LINE_STEP * event.factor
	return true


func cancel_drag() -> void:
	if is_instance_valid(dragged_face):
		dragged_face.queue_free()
		dragged_face = null
		if drag_section != "catalog" and is_instance_valid(drag_face):
			drag_face.modulate = drag_original
	drag_card = {}


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		cancel_drag()


func finish_drag(point: Vector2) -> void:
	var moved := is_instance_valid(dragged_face)
	var card := drag_card
	cancel_drag()
	if not moved or not Rect2(Vector2.ZERO, BASE).has_point(point):
		return
	if point.x >= browser.position.x and point.y >= 37.0:
		if drag_section != "catalog":
			remove_card(drag_section, drag_index)
		return
	if point.x < 255 or point.x >= browser.position.x:
		return
	var section := "main" if point.y < 392 else "side" if point.y < 497 else "extra"
	if section != "side" and section != home_section(card):
		return
	if drag_section == "catalog" and available_copies(card) == 0:
		return
	if section != drag_section and deck[section].size() >= (60 if section == "main" else 15):
		return
	var insertion: int = deck[section].size()
	# Place before the card under the pointer, or append in free space.
	for i in range(deck[section].size()-1, -1, -1):
		if shelf_slot(section, i, browser.position.x - 217.0).has_point(point):
			insertion = i
			break
	if drag_section != "catalog":
		deck[drag_section].remove_at(drag_index)
		if section == drag_section and insertion > drag_index:
			insertion -= 1
	deck[section].insert(insertion, card)
	changed()
	for tile in shelf_tiles:
		if tile.get_meta("section") == section and tile.get_meta("index") == insertion:
			var destination := tile.position
			tile.position = point - tile.size * 0.5
			create_tween().tween_property(tile, "position", destination, 0.10)
			break


func changed() -> void:
	dirty = true
	build_shelves()
	build_browser()

func show_context(card: Dictionary, section: String,index: int) -> void:
	context_card = card
	context_section = section
	context_index = index
	context.clear()
	if section == "catalog":
		context.add_item("Add to Side Deck",0)
		context.set_item_disabled(0,available_copies(card)==0 or deck.side.size()>=15)
		var home := home_section(card)
		context.add_item("Add to "+home.capitalize()+" Deck",3)
		context.set_item_disabled(1,available_copies(card)==0 or deck[home].size()>=(60 if home=="main" else 15))
	else:
		var target := home_section(card) if section=="side" else "side"
		context.add_item("Move to "+target.capitalize()+" Deck",1)
		context.set_item_disabled(0,deck[target].size()>=(60 if target=="main" else 15))
		context.add_item("Remove",2)
	if bool(card.get("anime_manga", false)) and not bool(card.get("artwork_selected", false)) and toggle_artwork.is_valid():
		context.add_separator()
		context.add_item("Restore Artwork" if is_artwork_rejected.call(card) else "Reject Artwork", 4)
	context.position = Vector2i(DisplayServer.mouse_get_position()) if not context.is_embedded() else Vector2i(get_viewport().get_mouse_position())
	context.popup()

func context_choice(id: int) -> void:
	if id == 4:
		if toggle_artwork.call(context_card):
			var code := int(context_card.id)
			face_cache.erase(code)
			thumb_cache.erase(code)
			build_shelves()
			build_browser()
			inspected = -1
			inspect(context_card)
	elif id == 3:
		add_card(context_card,home_section(context_card))
	elif id == 0:
		add_card(context_card,"side")
	elif id == 2:
		remove_card(context_section,context_index)
	else:
		var target := home_section(context_card) if context_section=="side" else "side"
		deck[context_section].remove_at(context_index)
		deck[target].append(context_card)
		changed()

func ydke() -> String:
	var link := "ydke://"
	for section in ["main","extra","side"]:
		var bytes := PackedByteArray()
		for card in deck[section]:
			var start := bytes.size()
			bytes.resize(start+4)
			bytes.encode_u32(start,int(card.id))
		if not bytes.is_empty():
			link += Marshalls.raw_to_base64(bytes)
		link += "!"
	return link

func export_deck() -> void:
	DisplayServer.clipboard_set(ydke())
	var notice := AcceptDialog.new()
	notice.dialog_text = "Deck copied as YDKE."
	add_child(notice)
	notice.confirmed.connect(notice.queue_free)
	notice.canceled.connect(notice.queue_free)
	notice.popup_centered()

func import_clicked() -> void:
	confirm_replacement(import_requested.emit)

func confirm_replacement(proceed: Callable) -> void:
	if not dirty:
		proceed.call()
		return
	var prompt := ConfirmationDialog.new()
	prompt.dialog_text = "Leave these edits and open another deck?"
	add_child(prompt)
	prompt.confirmed.connect(func(): proceed.call(); prompt.queue_free())
	prompt.canceled.connect(prompt.queue_free)
	prompt.popup_centered()

func save_copy() -> void:
	var prompt := ConfirmationDialog.new()
	prompt.title = "Save As Copy"
	prompt.dialog_text = "Create a separate deck with these cards."
	prompt.ok_button_text = "Save copy"
	var entry := LineEdit.new()
	entry.text = (str(deck.name)+" (edited)").left(64)
	entry.max_length = 64
	prompt.add_child(entry)
	add_child(prompt)
	prompt.confirmed.connect(func(): save_requested.emit(entry.text, ydke()); prompt.queue_free())
	prompt.canceled.connect(prompt.queue_free)
	prompt.popup_centered(Vector2i(430,150))


func leave() -> void:
	if not dirty:
		closed.emit()
		return
	var prompt := ConfirmationDialog.new()
	prompt.title = "Save edited deck"
	prompt.dialog_text = "Save your changes before leaving?"
	var can_overwrite := bool(deck.get("can_overwrite", false))
	prompt.ok_button_text = "Save Changes" if can_overwrite else "Save As Copy"
	if can_overwrite:
		prompt.add_button("Save As Copy", true, "copy")
	prompt.add_button("Discard", true, "discard")
	add_child(prompt)
	prompt.custom_action.connect(func(action):
		prompt.queue_free()
		if action == "copy":
			save_copy()
		elif action == "discard":
			closed.emit())
	prompt.confirmed.connect(func():
		prompt.queue_free()
		if can_overwrite:
			overwrite_requested.emit(str(deck.id), ydke(), false)
		else:
			save_copy())
	prompt.canceled.connect(prompt.queue_free)
	prompt.popup_centered(Vector2i(500,150))
