extends Control

signal closed
signal import_requested
signal save_requested(deck_name: String, link: String)
signal page_requested(request: Dictionary)

const Inspector = preload("res://duel_inspector.gd")
const Art = preload("res://duel_art.gd")
const BASE := Vector2(800, 600)
const EXTRA := 0x40 | 0x2000 | 0x800000 | 0x4000000
const FILTERS := ["all", "nor", "mag", "eff", "tra", "fus", "rit"]
const TITLES := ["ALL", "NORMAL", "SPELL", "EFFECT", "TRAP", "FUSION", "RITUAL"]
const ORDERS := ["name", "attack", "defense", "level", "attribute", "type"]
const PREFIX := "../deck_c/kabegami/"

var stage := Control.new()
var shelving := Control.new()
var browser := Control.new()
var details := Inspector.new()
var preview: TextureRect
var art: Art
var deck_picker := MenuButton.new()
var face_cache := {}
var face_for: Callable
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
var filter_word: Label
var track: VScrollBar
var context := PopupMenu.new()
var context_card: Dictionary
var context_section: String
var context_index := -1

func setup(data: Dictionary, graphics: Art, cover: Texture2D, lookup: Callable) -> void:
	deck = data.duplicate(true)
	art = graphics
	back = cover
	face_for = lookup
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

func fit() -> void:
	var factor := minf(size.x / BASE.x, size.y / BASE.y)
	stage.scale = Vector2.ONE * factor
	stage.position = (size - BASE * factor) / 2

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
	return image(parent, art.bitmap(PREFIX + file), rect)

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
	details.scroll.position = Vector2(10,388)
	details.scroll.size = Vector2(175,133)
	details.track.position = Vector2(191,398)
	details.track.size = Vector2(12,132)
	for i in range(2):
		details.arrows[i].position = Vector2(191,383 if i == 0 else 532)
		details.arrows[i].size = Vector2(12,12)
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
	var width := 361 if expanded else 461
	# Keep the count rail at its native width while compressing the grid.
	var bg := PREFIX + "kabegami_c"
	image(shelving, art.crop(bg, Rect2(0,0,38,600)), Rect2(217,0,38,600))
	image(shelving, art.crop(bg, Rect2(38,0,423,600)), Rect2(255,0,width-38,600))
	var counts := [0,0,0,0,0,deck.main.size(),deck.side.size(),deck.extra.size()]
	for card in deck.main:
		var flags := int(card.type_flags)
		var group := 2 if flags & 2 else 3 if flags & 4 else 4 if flags & 0x80 else 0 if flags & 16 else 1
		counts[group] += 1
	var ys := [71,118,165,212,259,346,451,555]
	for i in range(counts.size()):
		var digits := str(counts[i])
		for j in range(digits.length()):
			var glyph := art.crop("../deck_c/font/font_big",Rect2(int(digits[j])*10,0,10,15),Color.TRANSPARENT)
			image(shelving,glyph,Rect2(246-(digits.length()-j)*10,ys[i]+5,10,15))
	for section in ["main","side","extra"]:
		var entries: Array = deck[section]
		var columns := maxi(10, ceili(entries.size() / 4.0)) if section == "main" else maxi(10,entries.size())
		var step := float(width - 117) / (columns - 1)
		for index in range(entries.size()):
			var y := 23 + floori(float(index)/columns)*95 if section == "main" else 412 if section == "side" else 522
			var rect := Rect2(262 + (index % columns)*step,y,48,71)
			var card: Dictionary = entries[index]
			var tile := image(shelving, face_texture(card), rect)
			wire_card(tile,card,section,index)

func wire_card(tile: Control, card: Dictionary, section: String, index: int) -> void:
	tile.mouse_filter = MOUSE_FILTER_STOP
	tile.mouse_entered.connect(inspect.bind(card))
	tile.gui_input.connect(func(event):
		if event is InputEventMouseButton and event.pressed:
			match event.button_index:
				MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
					if section == "catalog":
						scroll_to(offset + (-1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1))
				MOUSE_BUTTON_LEFT:
					if section == "catalog":
						add_card(card, home_section(card))
					else:
						remove_card(section,index)
				MOUSE_BUTTON_RIGHT:
					show_context(card,section,index)
			tile.accept_event())

func build_browser() -> void:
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
		if used(int(card.id)) >= 3:
			face.modulate = Color(0.39,0.39,0.42)
		var flags := int(card.type_flags)
		if expanded:
			label(browser,str(card.name),Rect2(48,y,131,25),11,Color.WHITE)
			if flags & 1:
				draw_stat_line(stat(card.attack)+"/"+stat(card.defense),Vector2(48,y+30))
				draw_icons(card,y+28)
			else:
				image(browser,art.crop("../deck_c/icon/icon_zokusei",Rect2(7*16 if flags & 2 else 8*16,0,16,16),Color("#55ff00")),Rect2(109,y+28,16,16))
		elif flags & 1:
			draw_stat_line(stat(card.attack),Vector2(53,y+8))
			draw_stat_line(stat(card.defense),Vector2(53,y+25))
		var remaining := label(browser,str(maxi(0,3-used(int(card.id)))),Rect2(29,y+31,13,18),12,Color.WHITE)
		remaining.add_theme_constant_override("outline_size",3)
		var hit := Control.new()
		hit.position = Vector2(7,y)
		hit.size = Vector2(177 if expanded else 84,50)
		browser.add_child(hit)
		wire_card(hit,card,"catalog",i)
	plate(browser,"right",Rect2(769-x,0,31,600))
	if is_instance_valid(track):
		track.max_value = maxi(10,total)
		track.set_value_no_signal(offset)
		return
	track = VScrollBar.new()
	stage.add_child(track)
	track.position = Vector2(779,52)
	track.size = Vector2(13,533)
	track.max_value = maxi(10,total)
	track.page = 10
	track.step = 1
	track.value = offset
	track.add_theme_stylebox_override("scroll",StyleBoxEmpty.new())
	var knob := StyleBoxTexture.new()
	knob.texture = art.bitmap(PREFIX+"bar")
	for style in ["grabber","grabber_highlight","grabber_pressed"]:
		track.add_theme_stylebox_override(style,knob)
	track.value_changed.connect(func(value): scroll_to(int(value)))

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
		var path := str(card.image)
		var tex := back
		if code == 70781052:
			tex = face_texture(card)
		elif not path.is_empty():
			var pixels := Image.load_from_file(path)
			if pixels and not pixels.is_empty():
				pixels.resize(66,98,Image.INTERPOLATE_BILINEAR)
				tex = ImageTexture.create_from_image(pixels)
		if thumb_cache.size() >= 80:
			thumb_cache.erase(thumb_cache.keys()[0])
		thumb_cache[code] = tex
	return thumb_cache[code]

func stat(value: int) -> String:
	return "?" if value < 0 else str(value)

func draw_stat_line(value: String, origin: Vector2) -> void:
	for i in range(value.length()):
		var symbol := value[i]
		var rect := Rect2(origin + Vector2(6*i,0),Vector2(6,13))
		if symbol == "?":
			label(browser,symbol,rect,10,Color.PLUM)
		elif symbol == "/":
			image(browser,art.bitmap("../deck_c/font/font_k_sura"),rect)
		else:
			var glyph := art.crop("../deck_c/font/font_k_kousyu",Rect2(int(symbol)*6,0,6,13))
			image(browser,glyph,rect)

func draw_icons(card: Dictionary,y: int) -> void:
	var attr := int(card.get("attribute",0))
	var race := int(card.get("race",0))
	if attr > 0:
		image(browser,art.crop("../deck_c/icon/icon_zokusei",Rect2([4,2,3,5,0,1,9][clampi(roundi(log(attr)/log(2)),0,6)]*16,0,16,16),Color("#55ff00")),Rect2(112,y,16,16))
	if race > 0:
		var cell := roundi(log(race)/log(2))
		if cell < 26:
			image(browser,art.race_icon(cell),Rect2(129,y,16,16))
	image(browser,art.bitmap("../deck_c/icon/icon_star",Color("#55ff00")),Rect2(147,y,19,16))
	label(browser,"×"+str(int(card.level)),Rect2(159,y,25,17),11,Color.SKY_BLUE)

func build_filters() -> void:
	plate(browser,"filter_mini",Rect2(44,0,106,34))
	for i in range(7):
		var pos := Vector2(49,6) if i == 0 else Vector2(74+floori((i-1)/2.0)*25,6+((i-1)%2)*12)
		var stem := "f_"+str(FILTERS[i])
		var b := action(browser,stem+"_1",stem+"_2",Rect2(pos,Vector2(24,23 if i==0 else 11)),TITLES[i],change_filter.bind(i))
		b.mouse_entered.connect(func(): filter_word.hide())
		b.mouse_exited.connect(func(): filter_word.show())
	filter_word = label(browser,TITLES[category],Rect2(53,9,87,16),11,Color.WHITE)
	filter_word.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var dark := StyleBoxFlat.new()
	dark.bg_color = Color("#171324")
	dark.set_corner_radius_all(7)
	filter_word.add_theme_stylebox_override("normal",dark)
	var sort_button := TextureButton.new()
	sort_button.texture_normal = art.crop("../deck_c/icon/icon_sort",Rect2([0,1,2,5,4,3][ordering]*35,0,35,34))
	sort_button.position = Vector2(147,0)
	sort_button.accessibility_name = "Sort by "+str(ORDERS[ordering])
	browser.add_child(sort_button)
	sort_button.pressed.connect(func():
		ordering = (ordering+1)%ORDERS.size()
		change_filter(category))

func toggle_catalog() -> void:
	expanded = not expanded
	build_shelves()
	build_browser()

func change_filter(index: int) -> void:
	category = index
	offset = 0
	requested_offset = 0
	cards = []
	build_browser()
	request_page()

func scroll_to(value: int) -> void:
	requested_offset = clampi(value,0,maxi(0,total-10))
	if not waiting and requested_offset != offset:
		request_page()

func request_page() -> void:
	serial += 1
	waiting = true
	page_requested.emit({"command":"construction_page","serial":serial,"category":FILTERS[category],"order":ORDERS[ordering],"offset":requested_offset})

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

func home_section(card: Dictionary) -> String:
	return "extra" if int(card.type_flags) & EXTRA else "main"

func add_card(card: Dictionary, section: String) -> void:
	if used(int(card.id)) < 3 and deck[section].size() < (60 if section=="main" else 15):
		deck[section].append(card)
		changed()

func remove_card(section: String,index: int) -> void:
	deck[section].remove_at(index)
	changed()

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
		context.set_item_disabled(0,used(int(card.id))>=3 or deck.side.size()>=15)
	else:
		var target := home_section(card) if section=="side" else "side"
		context.add_item("Move to "+target.capitalize()+" Deck",1)
		context.set_item_disabled(0,deck[target].size()>=(60 if target=="main" else 15))
		context.add_item("Remove",2)
	context.position = Vector2i(DisplayServer.mouse_get_position()) if not context.is_embedded() else Vector2i(get_viewport().get_mouse_position())
	context.popup()

func context_choice(id: int) -> void:
	if id == 0:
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

func leave() -> void:
	if not dirty:
		closed.emit()
		return
	var prompt := ConfirmationDialog.new()
	prompt.title = "Save edited deck"
	var fields := VBoxContainer.new()
	prompt.add_child(fields)
	var caption := Label.new()
	caption.text = "Save a copy to your deck library?"
	fields.add_child(caption)
	prompt.ok_button_text = "Save copy"
	var entry := LineEdit.new()
	entry.text = (str(deck.name)+" (edited)").left(64)
	entry.max_length = 64
	fields.add_child(entry)
	prompt.add_button("Discard",true,"discard")
	add_child(prompt)
	prompt.custom_action.connect(func(_action): prompt.queue_free(); closed.emit())
	prompt.confirmed.connect(func(): save_requested.emit(entry.text,ydke()); prompt.queue_free())
	prompt.canceled.connect(prompt.queue_free)
	prompt.popup_centered(Vector2i(430,150))
