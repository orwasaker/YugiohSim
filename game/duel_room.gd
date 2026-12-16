extends Control

const Connection = preload("res://duel_connection.gd")
const ArenaBackdrop = preload("res://arena_backdrop.gd")
const DuelArt = preload("res://duel_art.gd")
const FieldSpellAssets = preload("res://field_spell_assets.gd")
const DuelStats = preload("res://duel_stats.gd")
const DuelTurnTimer = preload("res://duel_turn_timer.gd")
const DuelInspector = preload("res://duel_inspector.gd")
const DuelPhaseRail = preload("res://duel_phase_rail.gd")
const DuelPileCount = preload("res://duel_pile_count.gd")
const DuelDeckList = preload("res://duel_deck_list.gd")
const DuelPileStack = preload("res://duel_pile_stack.gd")
const DuelEffects = preload("res://duel_effects.gd")
const DuelCursor = preload("res://duel_cursor.gd")
const DuelActionHelp = preload("res://duel_action_help.gd")
const DuelPrompt = preload("res://duel_prompt.gd")
const StoneField = preload("res://stone_field.gdshader")
const SETTINGS_PATH := "user://settings.cfg"
const FIELD_REGION := Rect2(0, 0, 570, 600)
# Centers of the painted openings in the original field bitmap, by player.
const SIDE_WELL_CENTERS := {
	"field": [Vector2(59.5, 360), Vector2(530.5, 240)],
	"grave": [Vector2(530.5, 360), Vector2(59.5, 240)],
	"deck": [Vector2(530.5, 460), Vector2(59.5, 140)],
	"extra": [Vector2(59.5, 460), Vector2(530.5, 140)],
}
const FIELD_WIDTH_RATIO := 0.92
const DUEL_DOCK_MARGIN := 4.0
const BANISH_CENTERS := [Vector2(530.5, 300), Vector2(59.5, 300)]
const BANISH_MARKER_SIZE := Vector2(62, 32)
const CARD_HOVER_GLOW := Color(1.16, 1.16, 1.16)
const GRAVE_WELL_SIZE := Vector2(67, 91)
const GRAVE_WELL_OPENING := Rect2(7, 7, 52, 75)
const FIELD_WELL_HALF_WIDTH := 25.0
const DECK_WELL_HALF_HEIGHT := 36.0
const FIELD_CARD_WIDTH_SCALE := 0.97
const FIELD_CARD_SCALE := 0.86
const CARD_ASPECT := 59.0 / 86.0
const CHANGE_OF_HEART := 4031928
const SWORDS_OF_REVEALING_LIGHT := 72302403
const FIELD_CARD_PADDING := Vector2(6, 4)
const CARD_CAPTION_GAP := 2
const BOARD_BUTTON_STATES := ["normal", "hover", "pressed", "hover_pressed", "disabled", "focus"]
const HAND_GAP := 16
const HAND_LIFT := 37.0
const HAND_HOVER_GUTTER := 5.0
const HAND_CARD_SIZE := Vector2(112, 160) * 1.10 + Vector2(0, HAND_LIFT)
const PACKED_HAND_WIDTH := HAND_CARD_SIZE.x * 5.5
const PLAYER_HAND_AREA := Rect2(30, 496, 510, 104)
const OPPONENT_HAND_AREA := Rect2(30, 0, 510, 102)
const ACTION_BADGE_SCALE := 0.62
const CLASSIC_BADGE_SCALE := 0.72
const IVORY := Color("#eee9d9")
const MUTED := Color("#9aaaa3")
const GOLD := Color("#e3bd7d")
const GREEN := Color("#92d2be")
const PANEL := Color("#102124")
const DEEP := Color("#0d191b")
const BORDER := Color("#324946")
const ACTIONS := {
	"normal_summon": "Normal Summon", "set_monster": "Set in Defense",
	"special_summon": "Special Summon",
	"activate": "Activate", "set_spell_trap": "Set Spell / Trap",
	"pass_chain": "Pass",
	"tribute_summon": "Tribute Summon", "tribute_set": "Tribute Set",
	"reposition": "Change Position",
	"battle_phase": "Battle Phase", "main_phase_2": "Main Phase 2", "end_phase": "End Turn",
	"place": "Place Monster", "attack_target": "Attack Target", "discard": "Discard",
	"tribute": "Tribute", "finish_selection": "Confirm",
	"yes": "Yes", "no": "No",
	"summon_attack": "Attack Position", "summon_defense": "Defense Position",
	"summon_set_attack": "Face-down Attack", "summon_set_defense": "Face-down Defense",
}
const PHASE_ACTIONS := ["battle_phase", "main_phase_2", "end_phase"]
const PHASE_COMMANDS := {"battle": "battle_phase", "main2": "main_phase_2", "end": "end_phase"}
const PHASE_LABELS := {"draw": "DRAW", "standby": "STANDBY", "main": "MAIN 1",
	"battle": "BATTLE", "main2": "MAIN 2", "end": "END"}
const SLOT_ACTIONS := ["place", "attack_target", "effect_target", "equip_target", "grave_target", "tribute",
	"untribute", "discard", "reposition", "hand_to_deck_target", "opponent_hand_target", "select_toggle", "unselect_toggle"]
const EFFECT_TARGET_ACTIONS := ["effect_target", "equip_target", "grave_target", "effect_group"]
const GROUP_ACTIONS := ["tribute_group", "discard_group", "effect_group", "hand_to_deck_group"]
const DEBUG_ACTIONS := ["debug_enable", "debug_disable", "debug_deck", "debug_grave",
	"debug_take_card", "debug_close_pile", "debug_coin_heads", "debug_coin_tails"]
const PRIMARY_BADGES := {"normal_summon": "summon", "tribute_summon": "summon", "activate": "activate"}
const SET_ACTIONS := ["set_monster", "tribute_set", "set_spell_trap"]

var connection := Connection.new()
var body: VBoxContainer
var screen_margins: MarginContainer
var menu_header: VBoxContainer
var deck_view_id := ""
const DeckConstruction = preload("res://deck_construction.gd")
const CardImageFetcher = preload("res://card_image_fetcher.gd")
var construction: DeckConstruction
var menu_row: HBoxContainer
var screen_frame: VBoxContainer
var control_buttons: GridContainer
var reserved_button_slots: Array[Control] = []
var duel_details: VBoxContainer
var back_button: Button
var options_button: Button
var options_dialog: PopupPanel
var step_schedule := 0
var debug_button: Button
var chain_button: Button
var pause_button: Button
var ai_log_button: Button
var ai_log_entries: Array = []
var ai_log_id := ""
var ai_log_path := ""
var ai_log_error := ""
var ai_log_dialog: Window
var duel_paused := false
var pause_started_at := 0
var chain_priority := 0 # Normal, On, Off
var chain_selecting := false
var chain_query := false
var chain_right_return := false
var inspector := DuelInspector.new()
var decision_row: HBoxContainer
var card_menu: PanelContainer
var prompt_window: DuelPrompt
var effect_target_clicked_at := -1
var spell_activation_clicked_at := -1
var clicked_monster_flash := Vector3i(-1, -1, -1)
var clicked_monster_flash_running := false
var set_activation_clicked_at := -1
var monster_placement_clicked_at := -1
var flip_summon_clicked_at := -1
var flip_effect_ready_at := -1
var battle_destruction_ready := {}
var battle_preview_shakes := {}
var deck_list: DuelDeckList
var pile_list: DuelDeckList
var pile_list_kind := ""
var pile_list_seat := 0
var special_summon_clicked_at := -1
var fusion_material_notice := false
var ritual_selected: Array = []
var fusion_mark_started := {}
var fusion_position_ready_at := -1
var instructions: Label
var overlay: Control
var snapshot: Dictionary = {}
var deck_options: Array = []
const WC2004_PORTRAIT_CROPS := {
	"rare_hunter": Rect2(54, 0, 254, 254),
	"strings": Rect2(132, 0, 226, 226),
	"shadi": Rect2(62, 0, 330, 330),
	"simon": Rect2(141, 9, 97, 97),
	"duel_computer": Rect2(135, 4, 103, 103),
}
var wc2004_roster: Array = []
var wc2004_boosters: Array = []
var wc2004_rewards := 0
var wc2004_trunk_size := 0
var wc2004_open := false
var wc2004_deck_library_open := false
var wc2004_opponent := ""
var artwork_dialog: Window
var artwork_entries: Array = []
var artwork_list: ItemList
var artwork_filter: LineEdit
var artwork_choices: OptionButton
var artwork_preview: TextureRect
var artwork_status: Label
var artwork_save: Button
var artwork_current := -1
var artwork_visible_entries: Array[int] = []
var selected_location: Array = []
var selected_group: Array = []
var previewed_discards: Array[int] = []
var placement_tributes: Array = []
var selected_card = null
var deck_indices := [1, 2]
var deck_folders: Array[String] = ["Training", "Training"]
var pending := false
var sent_at := 0
var frame_number := 0
var notice := ""
var images := {}
var card_image_fetcher := CardImageFetcher.new()
var card_back: Texture2D
var duel_cursor := DuelCursor.new()
var active_badge := ""
var field_cursor := ""
var hovered_action_art: TextureRect
var passive_list_corners: Control
var passive_list_hand_tile: Button
var surrender_armed := false
var surrender_requested := false
var stat_glyphs := {}
# Presentation-only stat timelines survive rebuilding the board for a new prompt.
var active_stat_changes: Dictionary = {}
var pending_equip_stat_keys: Dictionary = {}
var stat_animation_serial := 0
var action_badge := TextureRect.new()
var action_help := DuelActionHelp.new()
var badge_textures := {}
var hovered_tile: Button
var hovered_location: Array = []
var hovered_choice := 0
var automatic_placement := true
var classic_field_spells := true
var house_rules := {"draw_two": false, "normal_two": false, "grave_tribute": false, "generic": false, "stat_fusion": false}
var grave_tribute_list: DuelDeckList
var house_rule_buttons: Dictionary = {}
var outside_card_button: Button
var card_picker_button: Button
var outside_card_speed := 1.0
var house_rules_changed := false
var attack_ready := {}
var damage_cost_landed_at := -1
var selected_attacker := -1
var attack_clicked_at := -1
var direct_attack_art: TextureRect
var direct_unhighlight_at := -1
var preferred_summon_position := ""
var deck_summon_mode := 0
var deck_summon_hovered := false
var grave_action_hovered := false
var grave_action_mode := 0
var duel_art := DuelArt.new()
var effects := DuelEffects.new()
var board_surface: TextureRect
var board_texture: Texture2D
var field_boards := {}
var field_titles := {}
var field_assets := FieldSpellAssets.new()
var field_side_wells := Image.load_from_file("res://assets/field_side_wells.png")
var field_asset_tasks := {}
var displayed_field_code := -1
var displayed_field: Texture2D
var phase_rail: DuelPhaseRail
var playing_animation := false
var requested_debug_mode: Variant = null
var lp_meters := {}
var displayed_lp := [8000, 8000]
var last_strike_points := {}
var battle_damage_ready_at := -1
var battle_reveal_ready_at := -1
var battle_flip_ready_at := -1
var battle_flip_departure_at := -1
var battle_flip_resolved := false
var hidden_battle_caption := Vector3i(-1, -1, -1)
var tab_boost := false
signal game_speed_changed(multiplier: float)
var last_battle_reveal := Vector2i(-1, -1)
var hand_strip: Control
var opposing_hand_strip: Control
var displayed_decks := [40, 40]
var displayed_extra := [0, 0]
var deck_meters := {}
var grave_meters := {}
var extra_meters := {}
var banish_markers := {}
var displayed_grave_tops := {}
var displayed_grave_cards: Array = [[], []]
var displayed_banished_cards: Array = [[], []]
var pile_art := {}

# The automated UI check uses the same pressed signals as the visible controls.
var ui_buttons := {}
var smoke_mode := false


func _ready() -> void:
	smoke_mode = "--smoke" in OS.get_cmdline_user_args()
	add_child(card_image_fetcher)
	if smoke_mode:
		card_image_fetcher.online = false
	if smoke_mode:
		AudioServer.set_bus_mute(0, true)
	if not smoke_mode:
		var settings := ConfigFile.new()
		if settings.load(SETTINGS_PATH) == OK:
			var saved_folders = settings.get_value("deck_menu", "folders", [])
			if saved_folders is Array and saved_folders.size() == deck_folders.size():
				for seat in range(deck_folders.size()):
					if saved_folders[seat] is String:
						deck_folders[seat] = saved_folders[seat]
			automatic_placement = bool(settings.get_value("duel", "automatic_placement", true))
			classic_field_spells = bool(settings.get_value("duel", "classic_field_spells", true))
			for rule in house_rules:
				house_rules[rule] = bool(settings.get_value("house_rules", rule, false))
			outside_card_speed = clampf(float(settings.get_value("duel", "outside_card_speed", 1.0)), 0.5, 2.0)
			effects.phase_speed = snappedf(clampf(float(settings.get_value("duel", "phase_speed", 1.0)), 1.0, 2.0), 0.5)
			effects.sfx.set_music_volume(float(settings.get_value("duel", "music_volume", effects.sfx.music_volume)))
			set_game_speed(snappedf(clampf(float(settings.get_value("duel", "game_speed", 1.0)), 1.0, 5.0), 0.05))
	card_back = texture_at(ProjectSettings.globalize_path("res://assets/card_back.png"))
	add_child(duel_cursor)
	duel_cursor.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	get_window().mouse_exited.connect(disarm_surrender)
	var font_key := Color("#8db328")
	stat_glyphs = {
		"white": duel_art.bitmap("font/duel_fontm", font_key),
		"blue": duel_art.bitmap("font/duel_fontm_b", font_key),
		"red": duel_art.bitmap("font/duel_fontm_r", font_key),
	}
	board_texture = field_texture(0, false)
	for name in ["summon", "set", "activate", "special-attack", "special-defense"]:
		badge_textures[name] = texture_at(ProjectSettings.globalize_path("res://assets/action-%s.png" % name))
	action_badge.name = "CardActionBadge"
	action_badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	action_badge.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	action_badge.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	action_badge.z_index = 5
	action_badge.hide()
	add_child(action_badge)
	add_child(action_help)
	get_window().min_size = Vector2i(1010, 640)
	var backdrop := ArenaBackdrop.new()
	add_child(backdrop)
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	screen_margins = MarginContainer.new()
	add_child(screen_margins)
	screen_margins.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	padding(screen_margins, 30, 22)
	screen_frame = column(screen_margins, 14)
	menu_header = column(screen_frame, 14)
	menu_row = row(menu_header, 16)
	menu_row.custom_minimum_size.y = 52
	var nameplate := column(menu_row, 2)
	title(nameplate, "Yu-Gi-Oh! Simulator", 30)
	label_item(nameplate, "Single-player duel room", 14, MUTED)
	spacer(menu_row)
	control_buttons = GridContainer.new()
	control_buttons.columns = 3
	control_buttons.add_theme_constant_override("h_separation", 7)
	control_buttons.add_theme_constant_override("v_separation", 7)
	menu_row.add_child(control_buttons)
	back_button = button_item(control_buttons, "Deck Menu", func(): send({"command": "menu"}))
	back_button.hide()
	options_button = button_item(control_buttons, "Options", show_options)
	debug_button = button_item(control_buttons, "Debug Mode", request_debug_toggle)
	debug_button.toggle_mode = true
	debug_button.process_mode = Node.PROCESS_MODE_ALWAYS
	debug_button.hide()
	chain_button = button_item(control_buttons, "Chain: Normal", cycle_chain_priority)
	chain_button.hide()
	pause_button = button_item(control_buttons, "Pause", toggle_duel_pause)
	pause_button.process_mode = Node.PROCESS_MODE_ALWAYS
	pause_button.hide()
	ai_log_button = button_item(control_buttons, "AI Log", show_ai_log)
	ai_log_button.process_mode = Node.PROCESS_MODE_ALWAYS
	ai_log_button.hide()
	var rule_labels := {"draw_two": "Draw 2", "normal_two": "N2", "grave_tribute": "Tribute using GY", "generic": "Generic Yu-Gi-Oh", "stat_fusion": "Stat Fusion"}
	for rule in house_rules:
		var toggle := button_item(control_buttons, rule_labels[rule], request_house_rule_toggle.bind(rule))
		toggle.toggle_mode = true
		toggle.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		toggle.hide()
		house_rule_buttons[rule] = toggle
	outside_card_button = button_item(control_buttons, "Random Spell/Trap", request_outside_card)
	outside_card_button.tooltip_text = "Add a random Spell or Trap from outside the duel."
	outside_card_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	outside_card_button.hide()
	card_picker_button = button_item(control_buttons, "Add Card", request_card_picker)
	card_picker_button.tooltip_text = "Search all installed cards and add one from outside the duel."
	card_picker_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	card_picker_button.hide()
	get_tree().process_frame.connect(inspect_while_paused)
	for button in [back_button, options_button, debug_button, chain_button, pause_button, ai_log_button]:
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for index in range(3):
		var slot := Control.new()
		slot.custom_minimum_size = Vector2(70, back_button.custom_minimum_size.y)
		slot.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		slot.mouse_filter = Control.MOUSE_FILTER_IGNORE
		slot.hide()
		control_buttons.add_child(slot)
		reserved_button_slots.append(slot)
	menu_header.add_child(rule())
	duel_details = column(screen_frame, 4)
	duel_details.mouse_filter = Control.MOUSE_FILTER_IGNORE
	duel_details.z_index = 5
	duel_details.hide()
	instructions = label_item(duel_details, "", 13, IVORY)
	instructions.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	instructions.mouse_filter = Control.MOUSE_FILTER_IGNORE
	instructions.add_theme_color_override("font_shadow_color", Color("#0a121a"))
	instructions.add_theme_constant_override("shadow_offset_y", 2)
	instructions.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	decision_row = row(duel_details, 6)
	decision_row.alignment = BoxContainer.ALIGNMENT_CENTER
	decision_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	body = column(screen_frame, 14)
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_child(inspector)
	inspector.process_mode = Node.PROCESS_MODE_ALWAYS
	inspector.setup(duel_art)
	inspector.hide()
	show_waiting("Preparing the duel engine…")
	effects.art_source = duel_art
	add_child(effects)
	effects.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	effects.z_index = 3
	if smoke_mode:
		effects.test_playback_scale = 0.46

	add_child(connection)
	connection.received.connect(receive)
	connection.failed.connect(connection_failed)
	connection.start()
	if smoke_mode:
		var check = load("res://playtest_check.gd").new()
		add_child(check)
		check.start(self)


func _input(event: InputEvent) -> void:
	if is_instance_valid(prompt_window) and not is_instance_valid(pile_list) and prompt_window.handle_drag_input(event):
		get_viewport().set_input_as_handled()
		return
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT and not pending and not playing_animation and not is_instance_valid(deck_list) and not is_instance_valid(pile_list):
		var sum_choice := find_action("select_sum")
		if not sum_choice.is_empty() and is_instance_valid(prompt_window) and prompt_window.mode == DuelPrompt.Mode.NOTICE:
			var index := sum_material_at_point(sum_choice, event.position)
			if index >= 0:
				get_viewport().set_input_as_handled()
				pick_sum_material(sum_choice, index)
				return
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_RIGHT and not event.pressed:
			chain_right_return = false
		if event.pressed and event.button_index == MOUSE_BUTTON_LEFT and is_instance_valid(chain_button) and chain_button.is_visible_in_tree() and chain_button.get_global_rect().has_point(event.position):
			cycle_chain_priority()
			get_viewport().set_input_as_handled()
			return
		if event.pressed and event.button_index == MOUSE_BUTTON_RIGHT and chain_selecting and not pending and not playing_animation and not is_instance_valid(prompt_window):
			chain_right_return = true
			chain_selecting = false
			clear_card_badge()
			close_card_menu()
			show_chain_query()
			get_viewport().set_input_as_handled()
			return
	if event is InputEventKey:
		if event.keycode == KEY_TAB and not event.echo:
			if event.pressed and not has_speed_modifier(event):
				tab_boost = true
				DuelAnimationClock.set_speed(5.0 / effects.game_speed)
				get_viewport().set_input_as_handled()
			elif tab_boost:
				stop_tab_boost()
				get_viewport().set_input_as_handled()
		elif tab_boost and has_speed_modifier(event):
			stop_tab_boost()
	if not duel_cursor.active:
		return
	if not deck_view_id.is_empty():
		if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
			var editor_point: Vector2 = duel_cursor.get_global_transform_with_canvas().affine_inverse() * event.position
			duel_cursor.click(editor_point)
		return
	if event is InputEventMouseMotion:
		action_help.pointer_moved(event.position)
	if event is InputEventMouseMotion and surrender_armed:
		var pile := ui_buttons.get("deck:0") as Control
		if pile == null or not pile.get_global_rect().has_point(event.position):
			disarm_surrender()
	if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
		var point: Vector2 = duel_cursor.get_global_transform_with_canvas().affine_inverse() * event.position
		duel_cursor.click(point)
		if event.button_index == MOUSE_BUTTON_LEFT and browse_pile_around_overlay(event.position):
			get_viewport().set_input_as_handled()
			return
		if (event.button_index == MOUSE_BUTTON_RIGHT and not pending and not playing_animation and not is_instance_valid(deck_list)
				and not is_instance_valid(pile_list)
				and (not is_instance_valid(prompt_window) or prompt_window.mode == DuelPrompt.Mode.NOTICE)):
			var finish := find_action("finish_selection")
			if finish.is_empty():
				finish = find_action("cancel_selection")
			if not finish.is_empty():
				act(finish)
				get_viewport().set_input_as_handled()
			elif not is_instance_valid(prompt_window) and cycle_deck_summon(event.position):
				get_viewport().set_input_as_handled()
			elif not is_instance_valid(prompt_window) and not right_click_card_offer_at(event.position):
				if show_phase_menu():
					get_viewport().set_input_as_handled()


func right_click_card_offer_at(point: Vector2) -> bool:
	# Preserve the existing right-click action cycling on hand/backrow cards.
	if not is_instance_valid(hovered_tile) or hovered_location.is_empty():
		return false
	return hovered_tile.get_global_rect().has_point(point) and card_offers(hovered_location).size() >= 2


func show_phase_menu() -> bool:
	if snapshot.is_empty() or snapshot.result != null or snapshot.prompt == null:
		return false
	if int(snapshot.turn_player) != 0 or int(snapshot.prompt.kind) not in [10, 11]:
		return false
	if is_instance_valid(options_dialog) or is_instance_valid(card_menu) or surrender_armed:
		return false
	var end_turn := find_action("end_phase")
	var battle := find_action("battle_phase")
	var main2 := find_action("main_phase_2")
	var phase := str(snapshot.phase[0])
	if phase == "main" and not battle.is_empty():
		var entries: Array[String] = ["Enter [color=#ef8ab5]Battle Phase[/color]", "Complete turn", "Continue [color=#75c9ef]Main Phase[/color]"]
		var callbacks: Array[Dictionary] = [battle, end_turn, {}]
		if end_turn.is_empty():
			entries.remove_at(1)
			callbacks.remove_at(1)
		open_prompt_window("End your [color=#75c9ef]Main Phase[/color]?", DuelPrompt.Mode.SELECT_OPTION,
			func(index: int): 
				if not callbacks[index].is_empty():
					act(callbacks[index]), Callable(), entries)
		prompt_window.dismissible_options = true
		return true
	if phase == "battle" and not main2.is_empty():
		var entries: Array[String] = ["Proceed to [color=#ef8ab5]Main Phase 2[/color].", "Complete your turn.", "Continue [color=#75c9ef]Battle Phase[/color]."]
		var callbacks: Array[Dictionary] = [main2, end_turn, {}]
		if end_turn.is_empty():
			entries.remove_at(1)
			callbacks.remove_at(1)
		open_prompt_window("End your [color=#75c9ef]Battle Phase[/color]?", DuelPrompt.Mode.SELECT_OPTION,
			func(index: int):
				if not callbacks[index].is_empty():
					act(callbacks[index]), Callable(), entries)
		prompt_window.dismissible_options = true
		return true
	if phase in ["main", "main2", "battle"] and not end_turn.is_empty():
		show_yes_no("End your turn?", act.bind(end_turn), Callable())
		return true
	return false


func has_speed_modifier(event: InputEventKey) -> bool:
	return event.alt_pressed or event.ctrl_pressed or event.shift_pressed or event.meta_pressed \
		or event.keycode in [KEY_ALT, KEY_CTRL, KEY_SHIFT, KEY_META]


func stop_tab_boost() -> void:
	if tab_boost:
		tab_boost = false
		DuelAnimationClock.set_speed(1.0)
		set_game_speed(1.0)


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		stop_tab_boost()


func sync_duel_cursor() -> void:
	var shape := field_cursor
	if not active_badge.is_empty():
		shape = active_badge
	if deck_summon_hovered:
		shape = deck_action_cursor()
	elif grave_action_hovered and grave_action_mode == 0 and not pile_activation_choices(16).is_empty():
		shape = "activate"
	if surrender_armed:
		shape = "surrender"
	duel_cursor.set_context(shape)



func toggle_duel_pause() -> void:
	if snapshot.is_empty() or not pause_button.is_visible_in_tree():
		return
	duel_paused = not duel_paused
	if duel_paused:
		pause_started_at = Time.get_ticks_msec()
	else:
		if pending:
			sent_at += Time.get_ticks_msec() - pause_started_at
	DuelAnimationClock.set_paused(duel_paused)
	get_tree().paused = duel_paused
	pause_button.text = "Resume" if duel_paused else "Pause"


func inspect_while_paused() -> void:
	if duel_paused:
		update_live_card_inspection()


func request_debug_toggle() -> void:
	if snapshot.is_empty() or snapshot.result != null:
		return
	requested_debug_mode = debug_button.button_pressed
	refresh_debug_button()
	flush_debug_request()


func refresh_debug_button() -> void:
	if snapshot.is_empty():
		return
	var desired: bool = bool(snapshot.debug_mode) if requested_debug_mode == null else bool(requested_debug_mode)
	debug_button.set_pressed_no_signal(desired)
	debug_button.disabled = snapshot.result != null
	debug_button.tooltip_text = "Debug Mode"
	if desired != bool(snapshot.get("native_debug_mode", snapshot.debug_mode)):
		debug_button.tooltip_text = "Debug rules will apply at the next legal native command."


func flush_debug_request() -> void:
	if requested_debug_mode == null or duel_paused or pending or playing_animation:
		return
	if snapshot.is_empty() or snapshot.result != null or not connection.running:
		requested_debug_mode = null
		return
	var desired: bool = bool(requested_debug_mode)
	requested_debug_mode = null
	if desired == bool(snapshot.debug_mode):
		refresh_debug_button()
		return
	# Do not dismiss an existing prompt or rebuild a partially animated board.
	pending = true
	sent_at = Time.get_ticks_msec()
	connection.send({"command": "set_debug_mode", "enabled": desired})


func apply_debug_state(message: Dictionary) -> void:
	pending = false
	snapshot.debug_mode = message.debug_mode
	snapshot["native_debug_mode"] = message.native_debug_mode
	snapshot["revealed_opposing_hand"] = message.revealed_opposing_hand
	if not bool(message.debug_mode):
		selected_card = null
	if is_instance_valid(opposing_hand_strip):
		for index in range(opposing_hand_strip.get_child_count()):
			var tile := opposing_hand_strip.get_child(index) as Control
			var card = message.revealed_opposing_hand.get(str(index))
			tile.set_meta("PassiveInspectCard", card)
			var art := tile.find_child("CardArt", true, false) as TextureRect
			if art != null:
				art.texture = card_texture(card) if card != null else card_back
	refresh_debug_button()
	update_inspector()
	if snapshot.prompt == null and snapshot.result == null:
		schedule_duel_step()


func request_card_picker() -> void:
	if not find_action("add_random_spell_trap").is_empty():
		send({"command": "outside_catalog"})


func open_card_picker(cards: Array) -> void:
	var dialog := Window.new()
	dialog.title = "Add Card from Outside the Duel"
	dialog.transient = true
	dialog.exclusive = true
	dialog.min_size = Vector2i(530, 420)
	add_child(dialog)
	dialog.close_requested.connect(dialog.queue_free)
	var margin := MarginContainer.new()
	dialog.add_child(margin)
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	padding(margin, 12, 12)
	var content := column(margin, 8)
	var search := LineEdit.new()
	search.placeholder_text = "Type a card name..."
	content.add_child(search)
	var results := ItemList.new()
	results.size_flags_vertical = Control.SIZE_EXPAND_FILL
	content.add_child(results)
	var status := label_item(content, "", 13, IVORY)
	var confirm := Button.new()
	confirm.text = "Add selected card"
	confirm.disabled = true
	content.add_child(confirm)
	var refresh := func(query: String):
		results.clear()
		confirm.disabled = true
		var needle := query.strip_edges().to_lower()
		var matches := 0
		for card in cards:
			if needle.is_empty() or str(card.name).to_lower().contains(needle):
				matches += 1
				if results.item_count < 250:
					var index := results.add_item(str(card.name) + ("  [Extra Deck]" if card.extra else ""))
					results.set_item_metadata(index, int(card.id))
		status.text = "%d matches%s" % [matches, " — showing first 250; refine search" if matches > 250 else ""]
	var choose := func(index: int):
		var code := int(results.get_item_metadata(index))
		dialog.queue_free()
		send({"command": "add_outside_card", "code": code})
	search.text_changed.connect(refresh)
	results.item_selected.connect(func(_index: int): confirm.disabled = false)
	results.item_activated.connect(choose)
	confirm.pressed.connect(func():
		var selection := results.get_selected_items()
		if not selection.is_empty():
			choose.call(selection[0]))
	refresh.call("")
	dialog.popup_centered(Vector2i(600, 540))
	search.grab_focus()


func request_outside_card() -> void:
	var choice := find_action("add_random_spell_trap")
	if not choice.is_empty():
		act(choice)


func request_house_rule_toggle(rule: String) -> void:
	if snapshot.is_empty() or snapshot.result != null:
		return
	house_rules[rule] = house_rule_buttons[rule].button_pressed
	house_rules_changed = true
	save_settings()
	refresh_house_rule_buttons()
	flush_house_rules_request()


func refresh_house_rule_buttons() -> void:
	if snapshot.is_empty():
		return
	var native: Dictionary = snapshot.get("native_house_rules", {})
	for rule in house_rule_buttons:
		var button: Button = house_rule_buttons[rule]
		button.set_pressed_no_signal(house_rules[rule])
		button.disabled = snapshot.result != null
		button.tooltip_text = "Applies at your next available command" if house_rules[rule] != native.get(rule, false) else ""


func flush_house_rules_request() -> void:
	if not house_rules_changed or duel_paused or pending or playing_animation:
		return
	if snapshot.is_empty() or snapshot.result != null or not connection.running:
		house_rules_changed = false
		return
	house_rules_changed = false
	pending = true
	sent_at = Time.get_ticks_msec()
	connection.send({"command": "set_house_rules", "rules": house_rules})


func _process(_delta: float) -> void:
	flush_debug_request()
	flush_house_rules_request()
	refresh_chain_button()
	update_list_background_hover()
	update_live_card_inspection()
	update_deck_summon_hover()
	for code in field_asset_tasks.keys():
		var task := int(field_asset_tasks[code])
		if WorkerThreadPool.is_task_completed(task):
			WorkerThreadPool.wait_for_task_completion(task)
			field_asset_tasks.erase(code)
	if direct_unhighlight_at >= 0 and DuelAnimationClock.now_usec() >= direct_unhighlight_at:
		direct_unhighlight_at = -1
		clear_card_highlight(direct_attack_art)
	if action_badge.visible:
		position_card_badge(get_local_mouse_position())
	if pending and Time.get_ticks_msec() - sent_at > 15000:
		connection.stop_with_error("The duel engine did not answer. Close and reopen the simulator.")
	if surrender_requested and not pending and not playing_animation:
		surrender_requested = false
		if not snapshot.is_empty() and snapshot.result == null and not bool(snapshot.debug_mode):
			send({"command": "surrender"})


func send(request: Dictionary, keep_deck_list := false) -> void:
	if duel_paused or pending or playing_animation:
		return
	if is_instance_valid(deck_list) and not keep_deck_list:
		deck_list.hide()
		deck_list.queue_free()
		deck_list = null
	action_help.dismiss()
	if is_instance_valid(prompt_window) and prompt_window.mode == DuelPrompt.Mode.NOTICE and request.get("command") == "act":
		prompt_window.dismiss_notice()
	else:
		close_prompt_window()
	duel_details.hide()
	pending = true
	disable_phase_choices()
	clear_card_badge()
	clear_field_cursor()
	sent_at = Time.get_ticks_msec()
	connection.send(request)


func receive(message: Dictionary) -> void:
	if message.get("type") == "outside_catalog":
		pending = false
		open_card_picker(message.cards)
		return
	if message.get("type") == "construction_page":
		if is_instance_valid(construction) and construction.is_inside_tree() and not construction.is_queued_for_deletion():
			construction.receive_page(message)
		return
	if message.get("type") == "house_rules_state":
		pending = false
		snapshot.house_rules = message.house_rules
		snapshot.native_house_rules = message.native_house_rules
		refresh_house_rule_buttons()
		if snapshot.prompt == null and snapshot.result == null:
			schedule_duel_step()
		return
	if str(message.get("type", "")) == "debug_state":
		apply_debug_state(message)
		return
	if str(message.get("type", "")) == "deck_view":
		pending = false
		if snapshot.is_empty():
			render_deck_view(message)
		return
	if str(message.get("type", "")) == "deck_view_error":
		pending = false
		var alert := AcceptDialog.new()
		alert.title = "Deck Viewer"
		alert.dialog_text = str(message.message)
		add_child(alert)
		alert.confirmed.connect(alert.queue_free)
		alert.canceled.connect(alert.queue_free)
		alert.popup_centered(Vector2i(540, 160))
		return
	if str(message.get("type", "")).begins_with("artwork_"):
		pending = false
		receive_artwork(message)
		return
	if str(message.get("type", "")) == "duel":
		var incoming_id := str(message.get("ai_log_id", ""))
		if incoming_id != ai_log_id:
			ai_log_entries.clear()
			ai_log_id = incoming_id
		ai_log_path = str(message.get("ai_log_path", ""))
		ai_log_error = str(message.get("ai_log_error", ""))
		ai_log_entries.append_array(message.get("ai_decisions", []))
	while duel_paused or clicked_monster_flash_running:
		await get_tree().process_frame
	pending = false
	ritual_selected.clear()
	chain_selecting = false
	chain_query = false
	for card in message.get("field_assets", []):
		prepare_field_assets(card)
	if str(message.get("type", "")) in ["duel", "menu"]:
		selected_group.clear()
	if str(message.get("type", "")) == "duel" and not snapshot.is_empty():
		var visual_events: Array = placement_tributes + message.get("visual_events", [])
		placement_tributes.clear()
		playing_animation = true
		if is_instance_valid(grave_tribute_list) and not grave_tribute_list.finishing:
			if message.prompt != null and message.prompt.get("grave_tribute", false) and visual_events.is_empty():
				snapshot = message
				playing_animation = false
				frame_number += 1
				update_grave_tribute_list()
				return
			var selection := grave_tribute_list
			grave_tribute_list = null
			deck_list = null
			await selection.finish(Callable())
		if (message.prompt != null and not visual_events.is_empty()
				and visual_events.front().type == "tribute"
				and visual_events.all(func(event): return event.type == "tribute" or event.get("lost_equip_target", false))
				and (int(message.prompt.kind) == 19 or message.prompt.actions.any(
					func(choice): return choice.action == "place" and int(choice.location[1]) == 4))):
			# Preserve the field across both the position and zone prompts so the summon can overlap the tribute.
			playing_animation = false
			placement_tributes = visual_events
			snapshot.prompt = message.prompt
			notice = ""
			frame_number += 1
			if not try_preferred_summon_position() and not try_automatic_placement():
				show_tribute_placement()
			return
		if not visual_events.is_empty():
			await play_visual_events(visual_events, message.board)
			if visual_events.back().type == "discard" and message.prompt != null and message.prompt.actions.any(
					func(choice): return choice.action in EFFECT_TARGET_ACTIONS):
				await get_tree().create_timer(0.333 * effects.playback_scale, false).timeout
		if message.result != null or (message.prompt != null and int(message.prompt.kind) in [10, 11]):
			clicked_monster_flash = Vector3i(-1, -1, -1)
		previewed_discards.clear()
		animate_stat_changes(message.board)
		if message.prompt != null and int(message.prompt.kind) == 16 and message.prompt.actions.any(
				func(choice): return choice.action == "pass_chain" and chain_should_prompt(choice)):
			await get_tree().create_timer(DuelEffects.CHAIN_OFFER_DELAY * effects.playback_scale, false).timeout
		playing_animation = false
		if not connection.running:
			return
	frame_number += 1
	match str(message.get("type", "")):
		"menu":
			clicked_monster_flash = Vector3i(-1, -1, -1)
			fusion_material_notice = false
			fusion_mark_started.clear()
			fusion_position_ready_at = -1
			for seat in range(2):
				effects.discard_pending_damage(seat)
			damage_cost_landed_at = -1
			displayed_field_code = -1
			previewed_discards.clear()
			preferred_summon_position = ""
			effect_target_clicked_at = -1
			spell_activation_clicked_at = -1
			set_activation_clicked_at = -1
			monster_placement_clicked_at = -1
			flip_summon_clicked_at = -1
			flip_effect_ready_at = -1
			special_summon_clicked_at = -1
			surrender_requested = false
			close_prompt_window()
			effects.sfx.stop_all()
			var selected_deck_ids: Array = []
			for seat_index in range(2):
				var old_index: int = deck_indices[seat_index]
				selected_deck_ids.append(str(deck_options[old_index].id) if old_index >= 0 and old_index < deck_options.size() else "")
			deck_options = message.decks
			wc2004_roster = message.get("wc2004", [])
			wc2004_boosters = message.get("wc2004_boosters", [])
			wc2004_rewards = int(message.get("wc2004_rewards", 0))
			wc2004_trunk_size = int(message.get("wc2004_trunk_size", 0))
			for seat_index in range(2):
				deck_indices[seat_index] = clampi(deck_indices[seat_index], 0, maxi(0, deck_options.size()-1))
				for item_index in range(deck_options.size()):
					if str(deck_options[item_index].id) == selected_deck_ids[seat_index]:
						deck_indices[seat_index] = item_index
						break
			if message.has("imported_id"):
				for index in range(deck_options.size()):
					if deck_options[index].id == message.imported_id:
						deck_indices[0] = index
						deck_folders[0] = deck_folder(deck_options[index])
						save_settings()
						break
			snapshot = {}
			requested_debug_mode = null
			house_rules_changed = false
			displayed_grave_tops.clear()
			effects.clear_chain_links()
			attack_ready.clear()
			selected_attacker = -1
			last_strike_points.clear()
			battle_damage_ready_at = -1
			battle_destruction_ready.clear()
			battle_preview_shakes.clear()
			battle_reveal_ready_at = -1
			battle_flip_ready_at = -1
			battle_flip_departure_at = -1
			battle_flip_resolved = false
			hidden_battle_caption = Vector3i(-1, -1, -1)
			last_battle_reveal = Vector2i(-1, -1)
			notice = ""
			if message.has("editor"):
				render_deck_view(message.editor)
			else:
				render_menu()
			if message.has("wc2004_prizes"):
				show_wc2004_prizes(message.wc2004_prizes)
		"duel":
			if not bool(message.get("in_damage_step", false)):
				hidden_battle_caption = Vector3i(-1, -1, -1)
			if not snapshot.is_empty() and bool(snapshot.get("debug_mode", false)) and not bool(message.get("debug_mode", false)):
				selected_card = null
			snapshot = message
			if fusion_prompt().get("stage") != "materials":
				fusion_mark_started.clear()
			notice = ""
			refresh_attack_markers()
			# An effect selection notice must not block the next placement response.
			if snapshot.prompt != null and int(snapshot.prompt.kind) == 18:
				close_prompt_window()
			if try_preferred_summon_position() or try_automatic_placement():
				return
			render_duel()
			show_effect_prompt()
			if snapshot.prompt == null and snapshot.result == null:
				schedule_duel_step()
		"wc2004_error":
			show_wc2004_dialog("WC 2004", str(message.message))
		"import_error", "random_deck_error", "save_deck_error":
			var alert := AcceptDialog.new()
			alert.title = {"random_deck_error": "Random deck generation failed", "save_deck_error": "Deck save failed", "import_error": "Deck import failed"}.get(str(message.type), "Deck error")
			alert.dialog_text = str(message.message)
			add_child(alert)
			alert.confirmed.connect(alert.queue_free)
			alert.canceled.connect(alert.queue_free)
			alert.popup_centered(Vector2i(640, 180))
		"error":
			clicked_monster_flash = Vector3i(-1, -1, -1)
			previewed_discards.clear()
			attack_clicked_at = -1
			effect_target_clicked_at = -1
			spell_activation_clicked_at = -1
			set_activation_clicked_at = -1
			monster_placement_clicked_at = -1
			flip_summon_clicked_at = -1
			flip_effect_ready_at = -1
			special_summon_clicked_at = -1
			preferred_summon_position = ""
			notice = str(message.message)
			if bool(message.fatal) or snapshot.is_empty():
				show_waiting(notice, true)
			elif not placement_tributes.is_empty():
				show_tribute_placement()
			else:
				render_duel()
				show_effect_prompt()


func schedule_duel_step() -> void:
	var expected_frame := frame_number
	var delay := (0.01 if smoke_mode else 0.24) / effects.game_speed
	step_schedule += 1
	var scheduled := step_schedule
	get_tree().create_timer(delay, false).timeout.connect(func():
		if (step_schedule == scheduled and frame_number == expected_frame and not surrender_requested
				and not is_instance_valid(prompt_window)):
			flush_debug_request()
			flush_house_rules_request()
			if not pending and not playing_animation:
				send({"command": "step"}))


func connection_failed(message: String) -> void:
	deck_view_id = ""
	pending = false
	effects.sfx.stop_music()
	show_waiting(message)
	if smoke_mode:
		push_error(message)
		get_tree().quit(2)


func show_tribute_placement() -> void:
	for choice in legal_actions():
		if str(choice.action) != "place" or int(choice.location[1]) != 4:
			continue
		var tile: Button = ui_buttons.get(tribute_key(choice.location))
		if tile != null:
			show_placement_mark(tile)
	update_actions()


func play_visual_events(events: Array, next_board: Array = []) -> void:
	close_card_menu()
	clear_children(decision_row)
	disable_phase_choices()
	var presented_event := -1
	var effect_destroy_end := 0
	var tribute_end := 0
	var deck_send_end := 0
	var fusion_transfer_end := 0
	var started_timers := {}
	var dice_departures := {}
	var crush_reveals := [0]
	var crush_destructions := [0]
	var banish_targets := {}
	var fusion_order := {}
	var mutual_prepared := {}
	var next_fusion_mark_at := -1
	pending_equip_stat_keys.clear()
	for event in events:
		var equip: Dictionary = event if event.type == "equip" else event.get("equip", {})
		if not equip.is_empty():
			var key := stat_zone_key(int(equip.target_player), int(equip.target_slot))
			pending_equip_stat_keys[key] = int(pending_equip_stat_keys.get(key, 0)) + 1
		if event.type == "banish" and int(event.location) == 4:
			banish_targets[Vector2i(int(event.player), int(event.slot))] = false
	for event_index in range(events.size()):
		if event_index == presented_event or event_index < maxi(
				maxi(effect_destroy_end, tribute_end), maxi(deck_send_end, fusion_transfer_end)):
			continue
		var event: Dictionary = events[event_index]
		if event.type != "crush_check" and not bool(event.get("crush_destruction", false)):
			while crush_destructions[0] > 0:
				await DuelAnimationClock.next_frame(get_tree())
		var seat := int(event.player)
		var tile: Control = ui_buttons.get("field:%d:%d" % [seat, int(event.get("slot", -1))])
		match str(event.type):
			"duel_start":
				phase_rail.set_phase("", seat)
				await effects.show_duel_start()
			"fusion_marks_out":
				fusion_order.clear()
				var last_mark_started := -1
				for index in range(event.locations.size()):
					var location: Array = event.locations[index]
					var source := effect_target_art(location)
					if source != null:
						fusion_order[source] = index
						last_mark_started = maxi(last_mark_started, int(fusion_mark_started.get(fusion_mark_key(location), -1)))
				next_fusion_mark_at = last_mark_started + roundi((DuelEffects.FUSION_MARK_IN
					+ DuelEffects.FUSION_MARK_READY_HOLD) * effects.playback_scale * 1000000.0) if last_mark_started >= 0 else -1
				if not events.slice(event_index + 1).any(func(item): return item.type == "fusion_to_grave"):
					await wait_until_animation_time(next_fusion_mark_at)
					for source in fusion_order:
						await effects.fade_fusion_mark(source)
					await get_tree().create_timer(DuelEffects.FUSION_TRANSFER_LEAD * effects.playback_scale, false).timeout
			"fusion_to_grave":
				fusion_transfer_end = event_index + 1
				while fusion_transfer_end < events.size() and events[fusion_transfer_end].type == "fusion_to_grave":
					fusion_transfer_end += 1
				next_fusion_mark_at = await animate_fusion_transfers(
					events.slice(event_index, fusion_transfer_end), fusion_order, next_fusion_mark_at)
			"fusion_scene":
				var materials: Array[Texture2D] = []
				for card in event.materials:
					if card != null:
						materials.append(card_texture(card))
				if event.card != null:
					await effects.show_fusion_scene(materials, card_texture(event.card), board_surface.size.x)
				fusion_material_notice = false
				fusion_position_ready_at = DuelAnimationClock.now_usec() + roundi(3 * DuelEffects.FIELD_VIDEO_FRAME
					* effects.playback_scale * 1000000.0)
			"turn":
				# End-of-turn modifiers have expired in the authoritative board.
				# Refresh before the next turn banner, not after its draw/main animations.
				if not next_board.is_empty():
					animate_stat_changes(next_board)
				clear_attack_markers()
				phase_rail.set_phase("", phase_rail.seat)
				await effects.show_turn(seat, effects.center_of(board_surface), phase_rail.swap_turn.bind(seat, effects))
				while phase_rail.swapping:
					await DuelAnimationClock.next_frame(get_tree())
			"phase":
				var phase := str(event.phase)
				if phase == "draw":
					await effects.wait_for_draw_phase()
				if phase != "battle":
					clear_attack_markers()
				if phase == "battle" and str(snapshot.phase[0]) != "battle":
					last_strike_points.clear()
				if phase == "battle":
					for slot in event.get("attack_slots", []):
						var ready_tile: Control = ui_buttons.get("field:%d:%d" % [seat, int(slot)])
						if ready_tile != null:
							add_attack_marker(ready_tile, seat)
				phase_rail.set_phase(phase, seat)
				var start_timer := Callable()
				if phase == "end" and event_index + 1 < events.size() and events[event_index + 1].type == "swords_tick":
					start_timer = func():
						var index := event_index + 1
						while index < events.size() and events[index].type == "swords_tick":
							started_timers[index] = start_swords_tick(events[index])
							index += 1
				await effects.show_banner(phase, seat, effects.center_of(board_surface), start_timer)
			"swords_tick":
				var timer: DuelTurnTimer = started_timers[event_index] if started_timers.has(event_index) else start_swords_tick(event)
				while is_instance_valid(timer) and timer.animating:
					await DuelAnimationClock.next_frame(get_tree())
			"draw":
				instructions.text = "Drawing cards…"
				var next_is_draw: bool = event_index + 1 < events.size() and events[event_index + 1].type == "draw"
				await animate_draw(event, seat, next_is_draw)
			"deck_top":
				set_deck_top(seat, event.card)
			"add_to_hand":
				await animate_add_to_hand(event, seat)
			"grave_rise":
				await animate_grave_rise(event, seat)
			"grave_departure":
				await animate_grave_departure(event, seat)
			"debug_hand_refresh":
				refresh_debug_hand(event.cards)
			"hand_reveal":
				await animate_hand_reveal(event, seat)
			"crush_check":
				if int(event.location) == 2 and not bool(event.get("destroy_follows", false)):
					crush_reveals[0] += 1
					play_overlapping_crush_check(event, seat, crush_reveals)
					var next_check: Dictionary = events[event_index + 1] if event_index + 1 < events.size() else {}
					if next_check.get("type") == "crush_check" and int(next_check.get("location", -1)) == 2:
						await get_tree().create_timer((6 * DuelEffects.HAND_REVEAL_PULSE + DuelEffects.HAND_REVEAL_FLIP * 0.5) * effects.playback_scale, false).timeout
					else:
						while crush_reveals[0] > 0:
							await DuelAnimationClock.next_frame(get_tree())
				else:
					await animate_crush_check(event, seat)
					while crush_reveals[0] > 0:
						await DuelAnimationClock.next_frame(get_tree())
			"center_activate":
				await animate_center_activation(event, seat)
			"hand_destroy":
				if bool(event.get("crush_destruction", false)):
					crush_destructions[0] += 1
					play_crush_destruction(event, crush_destructions)
				else:
					await animate_hand_destruction(event, seat)
			"hand_show", "hand_conceal":
				await animate_hand_visibility(event, seat)
				if event.type == "hand_show" and event_index + 1 < events.size():
					var next: Dictionary = events[event_index + 1]
					if next.type in ["hand_conceal", "hand_to_deck"] and int(next.player) == seat:
						await get_tree().create_timer(0.40 * effects.playback_scale, false).timeout
			"hand_to_deck":
				await animate_hand_to_deck(event, seat)
			"deck_shuffle":
				await animate_deck_shuffle(seat, int(event.count))
			"opposing_deck_order":
				var hidden: Array = []
				hidden.resize(int(event.count))
				var panel := open_deck_card_list(hidden, {"seat": seat, "ordering": true, "interactive": false})
				await panel.show_private_order()
			"deck_to_grave", "banish":
				if is_deck_send(event):
					deck_send_end = event_index + 1
					while deck_send_end < events.size() and is_deck_send(events[deck_send_end]):
						deck_send_end += 1
					await animate_deck_sends(events.slice(event_index, deck_send_end))
				elif bool(event.get("ritual_material", false)) and int(event.location) in [2, 4]:
					await animate_ritual_banish(event)
				else:
					await animate_banish(event, bool(banish_targets.get(Vector2i(seat, int(event.slot)), false)))
			"banish_count":
				remove_banished_list_card(seat, int(event.slot))
				set_banish_count(seat, int(event.count))
			"deck_reveal":
				var next: Dictionary = events[event_index + 1] if event_index + 1 < events.size() else {}
				var followed_by_draw: bool = next.get("type") == "draw" and int(next.player) == seat
				await reveal_deck_top(seat, event.card, followed_by_draw or bool(event.get("keep_visible", false)))
			"summon":
				await present_summon(event)
			"discard":
				instructions.text = "Discarding to the Graveyard…"
				var preview := previewed_discards.find(int(event.card.id)) if seat == 0 else -1
				if preview >= 0:
					previewed_discards.remove_at(preview)
					advance_grave_pile(event)
				else:
					await animate_discard(event, seat)
				if not effects.pending_damage.is_empty():
					damage_cost_landed_at = DuelAnimationClock.now_usec()
			"random_hand_selection":
				var following: Dictionary = events[event_index + 1] if event_index + 1 < events.size() else {}
				var discard_follows: bool = following.get("type") == "discard" and int(following.get("player", -1)) == seat
				await animate_random_hand_selection(seat, event.slots, discard_follows)
			"spell_arrive", "spell_activate", "spell_to_grave":
				if event.type == "spell_to_grave":
					var departure_key := Vector2i(seat, int(event.slot))
					if dice_departures.has(departure_key):
						await wait_until_animation_time(int(dice_departures[departure_key]))
						dice_departures.erase(departure_key)
				await animate_spell(event, seat)
			"backrow_transfer":
				await animate_backrow_transfer(event)
				if event.has("equip"):
					refresh_equip_stats(event.equip, next_board)
			"race_badge":
				var race_art := effect_target_art([seat, 8, int(event.slot)])
				if race_art != null:
					show_race_badge(race_art, int(event.race_mask), seat)
			"field_scene":
				await animate_field_scene(event, next_board)
			"self_equip_preview":
				await animate_self_equip_preview(event)
			"effect_targets", "hand_selection":
				await animate_effect_targets(event.locations, event.type == "hand_selection", banish_targets)
			"equip":
				await animate_equip(event)
				refresh_equip_stats(event, next_board)
			"monster_activate":
				await animate_monster_activation(event, seat)
			"chain_links":
				var links: Array[Dictionary] = []
				for link in event.links:
					var source := effect_target_art([int(link.player), int(link.location), int(link.slot)])
					if source != null:
						links.append({"link": int(link.link), "center": effects.center_of(source), "size": effect_card_size(source)})
				await effects.show_chain_links(links)
			"chain_negate":
				var source := effect_target_art([seat, int(event.location), int(event.slot)])
				if source != null:
					await effects.show_chain_negation(effects.center_of(source), effect_card_size(source))
			"chain_link_exit":
				await effects.hide_resolving_chain_link(int(event.link))
			"chain_clear":
				effects.clear_chain_links()
			"coin_toss":
				await animate_coin_toss(event)
			"dice_toss":
				await animate_dice_toss(event)
				if not next_board.is_empty():
					animate_stat_changes(next_board)
				var origin = event.get("origin")
				if origin != null and int(origin[1]) == 8:
					dice_departures[Vector2i(int(origin[0]), int(origin[2]))] = DuelAnimationClock.now_usec() + roundi(6 * DuelEffects.FIELD_VIDEO_FRAME * effects.playback_scale * 1000000.0)
			"lp_cost":
				await animate_life_change(event, seat, false, Callable(), DuelEffects.LP_COST_HOLD)
				await get_tree().create_timer(DuelEffects.LP_COST_PROMPT_GAP * effects.playback_scale, false).timeout
			"return_to_hand":
				if not event.get("outside_game", false):
					instructions.text = "Returning a card to the hand…"
				var from_tile: Control = ui_buttons.get("spell:%d:%d" % [seat, int(event.slot)]) if int(event.get("location", 4)) == 8 else tile
				await animate_return_to_hand(event, from_tile)
			"hand_shuffle":
				await animate_hand_shuffle(seat)
			"control_transfer":
				if event_index + 1 < events.size():
					var next: Dictionary = events[event_index + 1]
					if next.type == "spell_to_grave" and int(next.player) == seat and int(next.card.id) == CHANGE_OF_HEART:
						presented_event = event_index + 1
						await animate_spell(next, seat)
				await animate_control_transfer(event, tile)
			"effect_destroy":
				if bool(event.get("crush_destruction", false)):
					crush_destructions[0] += 1
					play_crush_destruction(event, crush_destructions)
					continue
				effect_destroy_end = event_index + 1
				while (effect_destroy_end < events.size() and events[effect_destroy_end].type == "effect_destroy"
						and events[effect_destroy_end].get("resolution") == event.get("resolution")):
					effect_destroy_end += 1
				var destroyed := events.slice(event_index, effect_destroy_end)
				var burn: Dictionary = {}
				if effect_destroy_end < events.size():
					var next: Dictionary = events[effect_destroy_end]
					if (next.type == "life_change" and next.get("resolution") != null
							and next.resolution == event.get("resolution")):
						burn = next
						effect_destroy_end += 1
				var departing_spell: Dictionary = {}
				if effect_destroy_end < events.size():
					var next: Dictionary = events[effect_destroy_end]
					if next.type == "spell_to_grave" and event.get("source_spell") == [next.player, next.slot, next.card.id]:
						departing_spell = next
						presented_event = effect_destroy_end
				await animate_effect_destruction(destroyed, departing_spell, burn)
			"attack":
				instructions.text = "Resolving battle…"
				damage_cost_landed_at = -1
				battle_destruction_ready.clear()
				battle_preview_shakes.clear()
				last_battle_reveal = Vector2i(-1, -1)
				battle_flip_ready_at = -1
				battle_flip_departure_at = -1
				battle_flip_resolved = false
				hidden_battle_caption = Vector3i(-1, -1, -1)
				var target_seat := int(event.target_player)
				var direct: bool = event.target_slot == null
				var target_slot := 2 if direct else int(event.target_slot)
				var target: Control = ui_buttons.get("field:%d:%d" % [target_seat, target_slot])
				if tile == null or target == null:
					continue
				var start := field_card_center(tile)
				var finish := direct_attack_point(target_seat) if direct else field_card_center(target)
				last_strike_points = {Vector2i(seat, int(event.slot)): start}
				if not direct:
					last_strike_points[Vector2i(target_seat, target_slot)] = finish
				# The declared attack consumes the ready marker even across effect prompts.
				attack_ready.erase(int(event.slot))
				if seat == 0 and selected_attacker == int(event.slot):
					selected_attacker = -1
				var marker := tile.get_node_or_null("AttackSword") as Control
				var initial_angle := float(marker.get("aim_angle")) if marker != null else (0.0 if seat == 0 else PI)
				var redirected := bool(event.get("redirected", false))
				var elapsed := (DuelAnimationClock.now_usec() - attack_clicked_at) / 1000000.0 \
					if seat == 0 and attack_clicked_at >= 0 and not redirected else 0.0
				attack_clicked_at = -1
				var target_art := target.find_child("CardArt", true, false) as TextureRect
				var target_span := maxf(target_art.size.x, target_art.size.y) if not direct and target_art != null else 0.0
				var attack_costs: Array = event.get("attack_costs", [])
				var pay_at_impact := Callable()
				if not attack_costs.is_empty():
					pay_at_impact = animate_attack_costs.bind(attack_costs)
				await effects.strike(start, finish, direct, elapsed, initial_angle, marker, target_span,
					seat == 1, minf(tile.size.x, maxf(1.0, tile.size.y - 16.0)), redirected, pay_at_impact)
				var impact_end := DuelAnimationClock.now_usec()
				battle_damage_ready_at = impact_end + roundi(DuelEffects.BATTLE_DAMAGE_DELAY * effects.playback_scale * 1000000.0)
				battle_reveal_ready_at = -1 if direct else impact_end + roundi(DuelEffects.BATTLE_REVEAL_DELAY * effects.playback_scale * 1000000.0)
			"reveal":
				last_battle_reveal = Vector2i(seat, int(event.slot))
				if battle_reveal_ready_at >= 0 and bool(event.get("battle_flip", false)):
					battle_reveal_ready_at += roundi(DuelEffects.BATTLE_FLIP_REVEAL_LEAD * effects.playback_scale * 1000000.0)
				while DuelAnimationClock.now_usec() < battle_reveal_ready_at:
					await DuelAnimationClock.next_frame(get_tree())
				battle_reveal_ready_at = -1
				await animate_position(event, tile)
				battle_damage_ready_at = DuelAnimationClock.now_usec() + roundi(DuelEffects.BATTLE_REVEAL_SETTLE * effects.playback_scale * 1000000.0)
				battle_flip_ready_at = DuelAnimationClock.now_usec() + roundi(
					DuelEffects.BATTLE_FLIP_ACTIVATION_DELAY * effects.playback_scale * 1000000.0)
			"battle_defender_survived":
				if last_battle_reveal == Vector2i(seat, int(event.slot)) and battle_damage_ready_at >= 0:
					battle_damage_ready_at += roundi(DuelEffects.DEFENSE_SWEEP_EXTRA_REVEAL_GAP * effects.playback_scale * 1000000.0)
				await wait_for_battle_result()
				var defender := effect_target_art([seat, 4, event.slot])
				if defender != null:
					await effects.show_defense_sweep(effects.center_of(defender), effect_card_size(defender))
				await get_tree().create_timer(DuelEffects.DEFENSE_SWEEP_SETTLE * effects.playback_scale, false).timeout
			"battle_no_damage":
				await get_tree().create_timer(DuelEffects.DEFENSE_NO_DAMAGE_HOLD * effects.playback_scale, false).timeout
			"battle_damage_preview":
				await wait_for_battle_result()
				var anchor := damage_anchor(event)
				var on_appearance := Callable()
				var location = event.get("damage_location")
				if location != null:
					var key := Vector2i(int(location[0]), int(location[1]))
					var damaged := effect_target_art([key.x, 4, key.y])
					if damaged != null and damaged.texture != null and damaged.texture != card_back:
						battle_preview_shakes[key] = true
						on_appearance = effects.shake_battle_card.bind(damaged, DuelEffects.FACE_UP_DAMAGE_SHAKE)
				await effects.show_pending_damage(seat, int(event.amount), anchor, on_appearance)
			"battle_damage_clear":
				var hold := DuelEffects.PREVENTED_DAMAGE_HOLD * effects.playback_scale
				if damage_cost_landed_at >= 0:
					hold -= (DuelAnimationClock.now_usec() - damage_cost_landed_at) / 1000000.0
				if hold > 0.0:
					await get_tree().create_timer(hold, false).timeout
				effects.discard_pending_damage(seat)
			"position", "flip_summon":
				await animate_position(event, tile)
			"backrow_position":
				var art := effect_target_art([seat, 8, event.slot])
				if art != null:
					var face := card_texture(event.card) if bool(event.face_up) else card_back
					if face != null and art.texture != face:
						if bool(event.face_up):
							await effects.flip_set_backrow(art, face, -1)
						else:
							await effects.turn_card(art, face, art.rotation, 0.290, Callable(), 0.290, false)
			"live_stats":
				apply_live_stat_event(event)
			"battle_stats":
				await apply_live_stat_event(event, true)
			"life_change":
				var battle_damage: bool = bool(event.battle) and int(event.lp) < displayed_lp[seat]
				var location = event.get("damage_location")
				if battle_damage and location != null and battle_preview_shakes.has(Vector2i(int(location[0]), int(location[1]))):
					await animate_life_change(event, seat, true)
					var defeat_slot := int(event.get("defeat_slot", -1))
					if defeat_slot >= 0:
						battle_destruction_ready[Vector2i(seat, defeat_slot)] = DuelAnimationClock.now_usec() \
							+ roundi(DuelEffects.FACE_UP_DAMAGE_FLASH_GAP * effects.playback_scale * 1000000.0)
					continue
				if battle_damage and event_index + 1 < events.size():
					var next: Dictionary = events[event_index + 1]
					if str(next.type) == "destroy" and bool(next.battle) and int(next.player) == seat:
						presented_event = event_index + 1
						await animate_battle_damage_and_destruction(event, next, seat)
						continue
				var survivor: TextureRect
				var defeat_slot := int(event.get("defeat_slot", -1))
				if battle_damage and defeat_slot >= 0:
					var defeated := effect_target_art([seat, 4, defeat_slot])
					if defeated != null and defeated.texture != null and defeated.texture != card_back:
						var defeated_tile: Control = ui_buttons["field:%d:%d" % [seat, defeat_slot]]
						var caption := defeated_tile.find_child("CardCaption", true, false) as Control
						await animate_life_change(event, seat, true,
							effects.react_to_face_up_damage.bind(defeated, caption), DuelEffects.FACE_UP_DAMAGE_HOLD)
						battle_destruction_ready[Vector2i(seat, defeat_slot)] = DuelAnimationClock.now_usec() \
							+ roundi(DuelEffects.FACE_UP_DAMAGE_FLASH_GAP * effects.playback_scale * 1000000.0)
						continue
				if battle_damage and event.has("shake_slot"):
					survivor = effect_target_art([seat, 4, int(event.shake_slot)])
				var on_appearance := effects.shake_battle_card.bind(survivor, DuelEffects.FACE_UP_DAMAGE_SHAKE) \
					if survivor != null else Callable()
				await animate_life_change(event, seat, battle_damage, on_appearance)
			"tribute":
				var offered: Array = []
				tribute_end = event_index
				while tribute_end < events.size():
					var related: Dictionary = events[tribute_end]
					if related.type == "tribute":
						offered.append({"event": related, "equips": []})
					elif related.get("lost_equip_target", false):
						offered.back().equips.append(related)
					else:
						break
					tribute_end += 1
				var summon: Dictionary = {}
				if tribute_end < events.size():
					var next: Dictionary = events[tribute_end]
					if (next.type == "summon" and int(next.player) == seat
							and (not bool(next.get("special", false)) or bool(next.get("special_tribute", false)))):
						summon = next
						presented_event = tribute_end
				await play_tribute_sequence(offered, summon)
			"destroy":
				var key := Vector2i(seat, int(event.slot))
				var reacted := false
				var after_flip := false
				if bool(event.get("battle", false)):
					await wait_for_battle_result()
					var mutual: Array = event.get("mutual_battle", [])
					if mutual.size() == 2:
						var pair_key := str(mutual)
						if not mutual_prepared.has(pair_key):
							mutual_prepared[pair_key] = true
							var shaken := [0]
							var count := [0]
							var captions: Array[Control] = []
							var shake := func(art: Control):
								await effects.shake_battle_card(art, DuelEffects.BATTLE_SHAKE_TIME)
								shaken[0] += 1
							for combatant in mutual:
								var combat_tile: Control = ui_buttons.get("field:%d:%d" % [int(combatant[0]), int(combatant[1])])
								if combat_tile == null:
									continue
								var combat_art := combat_tile.find_child("CardArt", true, false) as Control
								var combat_caption := combat_tile.find_child("CardCaption", true, false) as Control
								if combat_caption != null:
									captions.append(combat_caption)
								if combat_art != null:
									count[0] += 1
									shake.call(combat_art)
							while shaken[0] < count[0]:
								await DuelAnimationClock.next_frame(get_tree())
							await get_tree().create_timer(DuelEffects.BATTLE_STATS_HOLD * effects.playback_scale, false).timeout
							for combat_caption in captions:
								if is_instance_valid(combat_caption):
									effects.hide_monster_stats(combat_caption, true)
							await get_tree().create_timer(DuelEffects.BATTLE_FLASH_DELAY * effects.playback_scale, false).timeout
						else:
							# The original starts the next flash about three frames after the first cloud clears.
							await get_tree().create_timer(3.0 * DuelEffects.FIELD_VIDEO_FRAME * effects.playback_scale, false).timeout
						await animate_field_departure(event, tile, false, true)
						continue
					after_flip = battle_flip_resolved and key == last_battle_reveal
					var ready := int(battle_destruction_ready.get(key, -1))
					reacted = battle_preview_shakes.erase(key) or ready >= 0
					battle_destruction_ready.erase(key)
					if after_flip:
						ready = maxi(ready, battle_flip_departure_at)
					await wait_until_animation_time(ready)
				await animate_field_departure(event, tile, reacted, after_flip)

	while crush_destructions[0] > 0 or crush_reveals[0] > 0:
		await DuelAnimationClock.next_frame(get_tree())
	pending_equip_stat_keys.clear()


func wait_for_battle_result() -> void:
	while DuelAnimationClock.now_usec() < battle_damage_ready_at:
		await DuelAnimationClock.next_frame(get_tree())
	battle_damage_ready_at = -1


func animate_dice_toss(event: Dictionary) -> void:
	var seat := int(event.player)
	var source := effect_target_art(event.origin) if event.origin != null else null
	var reference: Control = ui_buttons["field:%d:2" % seat]
	var origin := effects.center_of(source) if source != null else effects.center_of(reference)
	var center := effects.point_on(board_surface, board_surface.size * Vector2(295.0 / 570.0, 0.5))
	var second_zone: Control = ui_buttons["field:%d:%d" % [seat, 1 if seat == 0 else 3]]
	var third_zone_center := effects.center_of(reference)
	var row_edge := effects.point_on(reference, Vector2(reference.size.x * 0.5, reference.size.y if seat == 0 else 0.0))
	var first_landing := Vector2((effects.center_of(second_zone).x + third_zone_center.x) * 0.5, row_edge.y)
	var second_landing := effects.point_on(reference, reference.size * Vector2(0.5, 0.62 if seat == 0 else 0.38))
	await effects.show_dice_toss(origin, center, reference.size.x * 0.65, board_surface.size.y,
		event.results, seat, first_landing, second_landing)


func animate_coin_toss(event: Dictionary) -> void:
	var source := effect_target_art(event.origin) if event.origin != null else null
	var center := effects.point_on(board_surface, board_surface.size * Vector2(295.0 / 570.0, 0.5))
	var reference: Control = ui_buttons["field:%d:2" % int(event.player)]
	var origin := effects.center_of(source) if source != null else effects.center_of(reference)
	await effects.show_coin_toss(origin, center, reference.size.x * 0.53, board_surface.size.y,
		event.results, event.call, event.get("success"))


func animate_effect_destruction(events: Array, departing_spell: Dictionary, burn := {}, during_tribute := false,
		grave_update := Callable()) -> void:
	if not during_tribute:
		instructions.text = "Resolving card destruction…"
	var targets: Array[Dictionary] = []
	for event in events:
		if int(event.location) == 4:
			cancel_stat_change(int(event.player), int(event.slot))
		var art := effect_target_art([event.player, event.location, event.slot])
		if art != null and event.has("reveal_before_destroy"):
			var face := card_texture(event.reveal_before_destroy)
			if face != null and art.texture != face:
				await effects.turn_card(art, face, art.rotation, 0.290, Callable(), 0.290, true)
		var tile: Control = ui_buttons.get("field:%d:%d" % [int(event.player), int(event.slot)]) if int(event.location) == 4 else null
		var caption := tile.find_child("CardCaption", true, false) as Control if tile != null else null
		var on_grave := advance_grave_pile.bind(event, during_tribute) if event.has("grave_player") else Callable()
		if on_grave.is_valid() and grave_update.is_valid():
			on_grave = grave_update.bind(event)
		targets.append({"art": art, "caption": caption, "on_grave": on_grave})
	var spell_finished := [departing_spell.is_empty()]
	var burn_finished := [burn.is_empty()]
	var send_spell := func():
		await animate_spell(departing_spell, int(departing_spell.player))
		spell_finished[0] = true
	var show_burn := func():
		await animate_life_change(burn, int(burn.player), false, Callable())
		burn_finished[0] = true
	await effects.shatter_cards(targets, send_spell if not departing_spell.is_empty() else Callable(),
		show_burn if not burn.is_empty() else Callable())
	while not spell_finished[0] or not burn_finished[0]:
		await DuelAnimationClock.next_frame(get_tree())


func animate_battle_damage_and_destruction(damage: Dictionary, defeat: Dictionary, seat: int) -> void:
	var tile: Control = ui_buttons.get("field:%d:%d" % [seat, int(defeat.slot)])
	var art := tile.find_child("CardArt", true, false) as TextureRect if tile != null else null
	if art == null:
		await animate_life_change(damage, seat, true)
		await animate_field_departure(defeat, tile)
		return
	var revealed_during_battle := last_battle_reveal == Vector2i(seat, int(defeat.slot))
	if not revealed_during_battle and art.texture != null and art.texture != card_back:
		var caption := tile.find_child("CardCaption", true, false) as Control
		await animate_life_change(damage, seat, true, effects.react_to_face_up_damage.bind(art, caption),
			DuelEffects.FACE_UP_DAMAGE_HOLD)
		await get_tree().create_timer(DuelEffects.FACE_UP_DAMAGE_FLASH_GAP * effects.playback_scale, false).timeout
		await animate_field_departure(defeat, tile, true)
		return
	var departure_running := [false]
	var on_appearance := func():
		departure_running[0] = true
		await animate_field_departure(defeat, tile)
		departure_running[0] = false
	await animate_life_change(damage, seat, true, on_appearance)
	while departure_running[0]:
		await DuelAnimationClock.next_frame(get_tree())


func animate_attack_costs(costs: Array) -> void:
	for cost in costs:
		await animate_life_change(cost, int(cost.player), false, Callable(), DuelEffects.LP_COST_HOLD)


func animate_life_change(event: Dictionary, seat: int, battle_damage: bool,
		on_appearance := Callable(), hold := DuelEffects.DAMAGE_HOLD) -> void:
	var meter: Label = lp_meters[seat]
	var anchor: Vector2
	if event.type == "lp_cost":
		anchor = field_card_center(ui_buttons["spell:%d:2" % seat])
	else:
		# Recovery and effect damage share the same player-side popup center.
		anchor = damage_anchor(event)
	if battle_damage:
		await wait_for_battle_result()
	await effects.show_damage(int(event.amount), displayed_lp[seat], int(event.lp), meter, anchor,
		on_appearance, hold, seat if battle_damage else -1)
	displayed_lp[seat] = int(event.lp)


func damage_anchor(event: Dictionary) -> Vector2:
	var seat := int(event.player)
	# Center LP popups in the back row, away from the adjacent hand.
	var back_row: Control = find_child("SpellTrapZones%d" % seat, true, false)
	var anchor := effects.point_on(back_row, back_row.size * 0.5)
	var location = event.get("damage_location")
	if location == null:
		return anchor
	return last_strike_points.get(Vector2i(int(location[0]), int(location[1])), anchor)


func animate_position(event: Dictionary, tile: Control) -> void:
	if tile == null:
		return
	var art := tile.find_child("CardArt", true, false) as TextureRect
	var caption := tile.find_child("CardCaption", true, false) as DuelStats
	var face_up := bool(event.face_up)
	var in_attack := bool(event.attack)
	var seat := int(event.player)
	if not face_up:
		cancel_stat_change(seat, int(event.slot))
	var angle := monster_card_angle(seat, in_attack)
	var stance := "ATK" if in_attack else "DEF"
	var texture := card_texture(event.card) if face_up else card_back
	if event.type == "flip_summon" and art != null and texture != null:
		instructions.text = "Flip Summoning…"
		var clicked_at := flip_summon_clicked_at if seat == 0 else -1
		if seat == 0:
			flip_summon_clicked_at = -1
		var stats := show_entry_stats.bind(caption, seat, int(event.slot), event.card, stance) if caption != null else Callable()
		await effects.show_flip_summon(art, texture, angle, caption, clicked_at, stats)
		flip_effect_ready_at = DuelAnimationClock.now_usec() + roundi(DuelEffects.FLIP_EFFECT_DELAY * effects.playback_scale * 1000000.0)
		return
	if str(event.type) == "position":
		instructions.text = "Changing position…"
	var rotate_only := str(event.type) == "position" and art != null and art.texture == texture
	var battle_reveal := str(event.type) == "reveal"
	if caption != null and (rotate_only or battle_reveal):
		effects.hide_monster_stats(caption, true)
	var duration := DuelEffects.BATTLE_REVEAL_FLIP if battle_reveal else (0.233 if rotate_only else 0.290)
	await effects.turn_card(art, texture, angle, duration, Callable(), duration, face_up, battle_reveal)
	if art != null and art.texture != null:
		fit_card_picture(art)
	if caption != null:
		caption.modulate.a = 1.0
		var card = event.card
		if card != null and face_up:
			for previous in snapshot.board[int(event.player)]:
				if (int(previous.slot) == int(event.slot) and bool(previous.face_up) and previous.card != null
						and int(previous.card.id) == int(card.id)):
					card = previous.card
					break
		caption.set_stats(card, stance, card != null)


func animate_field_departure(event: Dictionary, tile: Control, reacted_to_damage := false,
		after_flip_effect := false) -> void:
	cancel_stat_change(int(event.player), int(event.slot))
	var grave: Button = ui_buttons.get("grave:%d" % int(event.grave_player))
	if tile == null or grave == null:
		return
	var origin := field_card_center(tile)
	var art := tile.find_child("CardArt", true, false) as Control
	var caption := tile.find_child("CardCaption", true, false) as Control
	instructions.text = "Monster destroyed…"
	await effects.destroy_card(origin, art, caption, bool(event.battle), reacted_to_damage,
		advance_grave_pile.bind(event), after_flip_effect)


func tribute_key(location: Array) -> String:
	return "field:%d:%d" % [int(location[0]), int(location[2])]


func tribute_spin_lead(index: int, count: int) -> float:
	if count == 1:
		return DuelEffects.TRIBUTE_SINGLE_SPIN_AT
	if count >= 3 and index == count - 1:
		return DuelEffects.TRIBUTE_NEXT_SPIN_AT + DuelEffects.FIELD_VIDEO_FRAME
	return DuelEffects.TRIBUTE_FIRST_SPIN_AT if index == 0 else DuelEffects.TRIBUTE_NEXT_SPIN_AT


func wait_until_animation_time(at_usec: int) -> void:
	while DuelAnimationClock.now_usec() < at_usec:
		await DuelAnimationClock.next_frame(get_tree())


func play_tribute_sequence(offered: Array, summon: Dictionary) -> void:
	var ordered := offered.all(func(entry): return entry.event.has("tribute_order"))
	if ordered:
		offered.sort_custom(func(a, b): return int(a.event.tribute_order) < int(b.event.tribute_order))
	if summon.is_empty():
		await animate_tributes(offered, ordered)
		return
	var timing := effects.playback_scale * 1000000.0
	var special := bool(summon.get("special", false))
	var launch_at := [-1]
	var normal_delay := DuelEffects.TRIBUTE_SPIN_TIME * 0.5
	if offered.size() == 1:
		normal_delay += 5 * DuelEffects.FIELD_VIDEO_FRAME
	var after_spin := func():
		launch_at[0] = DuelAnimationClock.now_usec() + roundi(normal_delay * timing)
	var before_spin := func(spin_at: float):
		# Move the previous five-frame offset eleven frames earlier.
		var lead := 6 * DuelEffects.FIELD_VIDEO_FRAME
		launch_at[0] = DuelAnimationClock.now_usec() + roundi((spin_at - lead) * timing)
	var tribute_finished := [false]
	var play_offerings := func():
		await animate_tributes(offered, ordered, Callable() if special else after_spin, before_spin if special else Callable())
		tribute_finished[0] = true
	play_offerings.call()
	while launch_at[0] < 0:
		await DuelAnimationClock.next_frame(get_tree())
	monster_placement_clicked_at = -1
	await present_summon(summon, int(launch_at[0]))
	while not tribute_finished[0]:
		await DuelAnimationClock.next_frame(get_tree())


func animate_tributes(offerings: Array, ordered: bool, on_final_spin := Callable(), on_final_start := Callable()) -> void:
	instructions.text = "Offering a tribute…"
	for offering in offerings:
		var event: Dictionary = offering.event
		var location := [event.player, 4, event.slot]
		effects.mark_tribute(tribute_key(location), effect_target_art(location))
	var finished := [0]
	var shattering := [0]
	var top_slots := [-1, -1]
	var grave_update := func(event: Dictionary):
		if not ordered:
			advance_grave_pile(event)
			return
		# A released card can enter under one already shown when animations run in selection order.
		var seat := int(event.grave_player)
		var count: int = grave_meters[seat].text.to_int() + 1
		if int(event.grave_count) > top_slots[seat]:
			top_slots[seat] = int(event.grave_count)
			advance_grave_pile(event.merged({"grave_count": count}, true))
		else:
			update_grave_list(seat, count, event)
			update_grave_count(seat, count)
	var play_tribute := func(event: Dictionary, spin_at: float, equips: Array, on_spin: Callable):
		cancel_stat_change(int(event.player), int(event.slot))
		var key := tribute_key([event.player, 4, event.slot])
		var tile: Control = ui_buttons.get(key)
		var on_grave := func():
			grave_update.call(event)
			if not equips.is_empty():
				shattering[0] += 1
				await animate_effect_destruction(equips, {}, {}, true, grave_update if ordered else Callable())
				shattering[0] -= 1
		var art := tile.find_child("CardArt", true, false) as TextureRect if tile != null else null
		if art == null:
			if on_spin.is_valid():
				on_spin.call()
			on_grave.call()
		else:
			var caption := tile.find_child("CardCaption", true, false) as Control
			await effects.send_tribute(key, art, caption, on_grave, spin_at, on_spin)
		finished[0] += 1
	for index in range(offerings.size()):
		var spin_at := tribute_spin_lead(index, offerings.size())
		var last := index == offerings.size() - 1
		if last and on_final_start.is_valid():
			on_final_start.call(spin_at)
		play_tribute.call(offerings[index].event, spin_at, offerings[index].equips, on_final_spin if last else Callable())
		if not last:
			var gap := spin_at + DuelEffects.TRIBUTE_NEXT_GLOW_AFTER_SPIN
			await get_tree().create_timer(gap * effects.playback_scale, false).timeout
	while finished[0] < offerings.size() or shattering[0] > 0:
		await DuelAnimationClock.next_frame(get_tree())


func animate_hand_shuffle(seat: int) -> void:
	var strip := hand_strip if seat == 0 else opposing_hand_strip
	if not is_instance_valid(strip) or strip.get_child_count() < 2:
		return
	var cards: Array[Control] = []
	var resting: Array[Vector2] = []
	for child in strip.get_children():
		var card := child as Control
		if card != null and card.visible:
			cards.append(card)
			resting.append(card.position)
	if cards.size() < 2:
		return
	# Each card converges on a shared off-screen point, then fans out.
	var center_x: float = (resting[0].x + resting.back().x) * 0.5
	var center_y: float = resting[0].y + (HAND_CARD_SIZE.y + HAND_HOVER_GUTTER) * (1 if seat == 0 else -1)
	var convergence := Vector2(center_x, center_y)
	instructions.text = "Shuffling hand…"
	await effects.play_timeline(0.150 * effects.playback_scale, func(seconds: float):
		var progress := smoothstep(0.0, 0.150 * effects.playback_scale, seconds)
		for index in range(cards.size()):
			cards[index].position = resting[index].lerp(convergence, progress))
	for card in cards:
		card.hide()
	await get_tree().create_timer(0.300 * effects.playback_scale, false).timeout
	for card in cards:
		card.show()
	await effects.play_timeline(0.150 * effects.playback_scale, func(seconds: float):
		var progress := smoothstep(0.0, 0.150 * effects.playback_scale, seconds)
		for index in range(cards.size()):
			cards[index].position = convergence.lerp(resting[index], progress))
	layout_hand(strip, seat)


func animate_return_to_hand(event: Dictionary, tile: Control) -> void:
	if int(event.get("location", 4)) == 4:
		cancel_stat_change(int(event.player), int(event.slot))
	var outside := bool(event.get("outside_game", false))
	var speed := outside_card_speed if outside else 1.0
	if tile == null and not outside:
		return
	var art: TextureRect
	var origin: Vector2
	var texture := card_back
	var outside_size := Vector2.ZERO
	if outside:
		origin = effects.point_on(board_surface, board_surface.size * 0.5)
		outside_size = field_picture_size(monster_picture_bounds(ui_buttons["field:0:2"]))
		texture = card_texture(event.card)
		if texture == null:
			texture = card_back
		var popup := effects.card_sprite(texture, origin, outside_size.y, outside_size.x)
		popup.name = "OutsideCardReveal"
		popup.scale = Vector2.ZERO
		var grow := popup.create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		grow.tween_property(popup, "scale", Vector2.ONE, 0.15 * effects.playback_scale / speed)
		await grow.finished
		popup.hide()
		popup.queue_free()
	else:
		art = tile.find_child("CardArt", true, false) as TextureRect
		var caption := tile.find_child("CardCaption", true, false) as Control
		origin = field_card_center(tile)
		if caption != null:
			effects.hide_monster_stats(caption)
		if art != null:
			texture = art.texture
			art.hide()
	var owner_seat := int(event.hand_player)
	var destination := hand_card_point(owner_seat, int(event.hand_index), true)
	var hand_texture := card_texture(event.card) if event.card != null and (owner_seat == 0 or bool(snapshot.debug_mode)) else card_back
	var flip_to := hand_texture if hand_texture != texture else null
	var starting_height := outside_size.y if outside else art.size.y if art != null else 88.0
	var starting_angle := art.rotation if art != null else monster_card_angle(int(event.player), bool(event.get("attack", true)))
	var hand_size := portrait_card_size(Vector2(HAND_CARD_SIZE.x, hand_art_height()))
	var landed := await effects.move_card(texture, flip_to, origin, destination,
		Vector2(starting_height, hand_art_height()), 0.267 / speed,
		monster_card_angle(owner_seat, true), starting_angle, false, hand_arrival(owner_seat, int(event.hand_index), 0.0),
		Vector2(outside_size.x if outside else art.size.x if art != null else hand_size.x, hand_size.x), false, flip_to != null)
	finish_hand_arrival(owner_seat, int(event.hand_index), event.card, landed)


func animate_discard(event: Dictionary, seat: int) -> void:
	var grave: TextureRect = pile_art["grave:%d" % int(event.grave_player)]
	var index := int(event.hand_index)
	var source: Control = ui_buttons.get(("hand:%d" if seat == 0 else "opponent-hand:%d") % index)
	var origin := hand_card_point(seat, index)
	if source != null:
		origin = field_card_center(source)
	var face := card_texture(event.card)
	var source_art := source.find_child("CardArt", true, false) as TextureRect if source != null else null
	var texture := source_art.texture if source_art != null and source_art.texture != null else card_back
	var hand_size := source_art.size if source_art != null else portrait_card_size(Vector2(HAND_CARD_SIZE.x, hand_art_height()))
	await effects.move_hand_to_pile(texture, face, origin, effects.center_of(grave), hand_size, grave.size,
		monster_card_angle(seat, true), monster_card_angle(int(event.grave_player), true), hand_departure(seat, index))
	advance_grave_pile(event)


func animate_fusion_transfers(events: Array, selected: Dictionary, next_mark_at: int) -> int:
	# Resolve engine hand slots before reordering the visual departures.
	var hands := [hand_strip.get_children(), opposing_hand_strip.get_children()]
	var transfers: Array[Dictionary] = []
	var grave_updates := [[], []]
	for event in events:
		var seat := int(event.player)
		var slot := int(event.slot)
		var hand_tile: Control
		var source: TextureRect
		if int(event.location) == 2 and slot >= 0 and slot < hands[seat].size():
			hand_tile = hands[seat].pop_at(slot)
			source = hand_tile.find_child("CardArt", true, false) as TextureRect
		else:
			source = effect_target_art([seat, event.location, slot])
		transfers.append({"event": event, "hand_tile": hand_tile, "source": source,
			"order": int(selected.get(source, selected.size() + transfers.size()))})
		grave_updates[int(event.grave_player)].append(event)
	transfers.sort_custom(func(a, b): return a.order < b.order)
	for transfer in transfers:
		await wait_until_animation_time(next_mark_at)
		var source := transfer.source as TextureRect
		if source != null and source.has_node("FusionMaterialMark"):
			await effects.fade_fusion_mark(source)
			var departure_at := DuelAnimationClock.now_usec() + roundi(
				DuelEffects.FUSION_TRANSFER_LEAD * effects.playback_scale * 1000000.0)
			await wait_until_animation_time(departure_at)
		var event: Dictionary = transfer.event.duplicate()
		var hand_tile := transfer.hand_tile as Control
		if hand_tile != null:
			event.slot = hand_tile.get_index()
		var updates: Array = grave_updates[int(event.grave_player)]
		var recorded: Dictionary = updates.pop_front()
		var arrival := event.duplicate()
		arrival.grave_count = recorded.grave_count
		# The final visible pile must agree with the engine even if the flights were reordered.
		if updates.is_empty():
			arrival.card = recorded.card
		var landed_at := await animate_fusion_material(event, arrival)
		next_mark_at = landed_at + roundi(DuelEffects.FUSION_LANDING_HOLD * effects.playback_scale * 1000000.0)
	return next_mark_at


func animate_fusion_material(event: Dictionary, arrival: Dictionary) -> int:
	var seat := int(event.player)
	var slot := int(event.slot)
	var in_hand := int(event.location) == 2
	if int(event.location) == 4:
		cancel_stat_change(seat, slot)
	var source := effect_target_art([seat, int(event.location), slot])
	var grave: TextureRect = pile_art["grave:%d" % int(event.grave_player)]
	var face := card_texture(event.card)
	if source == null or source.texture == null:
		advance_grave_pile(arrival)
		return DuelAnimationClock.now_usec()
	var origin := effects.center_of(source)
	var start_size := source.size
	var start_angle := source.rotation
	var texture := source.texture
	var travel_scale := DuelEffects.DEFAULT_HAND_SPEED / effects.hand_speed if in_hand else 1.0
	var reflow_finished := [true]
	if in_hand:
		var reflow := hand_departure(seat, slot, 1.0, 1.0 / 3.0)
		if reflow.is_valid():
			reflow_finished[0] = false
			var duration := DuelEffects.FUSION_HAND_REFLOW * effects.playback_scale * travel_scale
			var settle_hand := func():
				await effects.play_timeline(duration, func(seconds: float): reflow.call(seconds / duration))
				reflow_finished[0] = true
			settle_hand.call()
	else:
		var tile: Control = ui_buttons.get("field:%d:%d" % [seat, slot])
		var caption := tile.find_child("CardCaption", true, false) if tile != null else null
		if caption != null:
			effects.hide_monster_stats(caption)
		source.texture = null
	await effects.move_to_pile(texture, face, origin, effects.center_of(grave), start_size, grave.size,
		start_angle, grave.rotation, DuelEffects.FUSION_TRANSFER_TIME * travel_scale, Vector2(0.24, 0.86),
		Callable(), func(progress: float): return sin(progress * PI * 0.5))
	advance_grave_pile(arrival)
	var landed_at := DuelAnimationClock.now_usec()
	while not reflow_finished[0]:
		await DuelAnimationClock.next_frame(get_tree())
	return landed_at


func animate_random_hand_selection(seat: int, slots: Array, hold_for_discard := false) -> void:
	var strip := hand_strip if seat == 0 else opposing_hand_strip
	var selection := {}
	for slot in slots:
		selection[int(slot)] = true
	var cards: Array[TextureRect] = []
	var picked: Array[TextureRect] = []
	for index in range(strip.get_child_count()):
		var art := strip.get_child(index).find_child("CardArt", true, false) as TextureRect
		if art != null and art.visible:
			cards.append(art)
			if selection.has(index):
				picked.append(art)
	cards.sort_custom(func(a, b): return a.global_position.x < b.global_position.x)
	await effects.show_random_hand_selection(cards, picked, seat, hold_for_discard)


func advance_grave_pile(event: Dictionary, skip_stale := false) -> void:
	var seat := int(event.grave_player)
	var count := int(event.grave_count)
	if skip_stale and grave_meters[seat].text.to_int() >= count:
		return
	displayed_grave_tops.erase(seat)
	var art: TextureRect = pile_art["grave:%d" % seat]
	art.texture = card_texture(event.card) if event.card != null else null
	update_grave_list(seat, count, event)
	update_grave_count(seat, count)


func update_grave_list(seat: int, count: int, event: Dictionary) -> void:
	var cards: Array = displayed_grave_cards[seat]
	if cards.size() < count and event.card != null:
		cards.append(event.card)
	elif cards.size() > count:
		cards.remove_at(clampi(int(event.get("grave_source_slot", cards.size() - 1)), 0, cards.size() - 1))
	if pile_list_kind == "grave" and pile_list_seat == seat:
		refresh_pile_list()


func update_grave_count(seat: int, count: int) -> void:
	grave_meters[seat].set_amount(count)
	ui_buttons["grave:%d" % seat].disabled = count == 0
	var art: TextureRect = pile_art["grave:%d" % seat]
	(art.get_node("../PileStack") as DuelPileStack).set_count(count)


func animate_grave_rise(event: Dictionary, seat: int) -> void:
	var pile: TextureRect = pile_art["grave:%d" % seat]
	var face := card_texture(event.card)
	if face == null:
		face = card_back
	var featured: Dictionary = displayed_grave_tops.get(seat, {})
	var already_featured: bool = (featured.get("slot") == event.slot
		and featured.get("grave_count") == event.grave_count
		and featured.get("grave_top_id") == event.grave_top_id)
	var on_top := int(event.slot) == int(event.grave_count) - 1 and pile.texture == face
	if not already_featured and not on_top and pile.texture != null:
		var raised := effects.card_sprite(face, effects.center_of(pile), pile.size.y, pile.size.x)
		raised.rotation = pile.rotation
		await effects.raise_grave_card(raised, pile, seat)
		raised.hide()
		raised.queue_free()
	pile.texture = face
	displayed_grave_tops[seat] = event


func animate_grave_departure(event: Dictionary, seat: int) -> void:
	var source: TextureRect = pile_art["grave:%d" % seat]
	var from := effects.center_of(source)
	var face := source.texture if source.texture != null else card_back
	var destination_seat := int(event.destination_player)
	var location := int(event.destination)
	advance_grave_pile({"grave_player": seat, "grave_count": event.grave_count, "card": event.grave_top,
		"grave_source_slot": event.grave_source_slot})
	var destination: TextureRect
	match location:
		1: destination = pile_art["deck:%d" % destination_seat]
		8: destination = effect_target_art([destination_seat, location, int(event.slot)])
		64: destination = pile_art["extra:%d" % destination_seat]
		_: return
	if destination == null:
		return
	var face_up := bool(event.face_up)
	await effects.move_to_pile(face, null if face_up else card_back, from, effects.center_of(destination),
		source.size, destination.size, source.rotation, destination.rotation, 0.233)
	match location:
		1:
			displayed_decks[destination_seat] = int(event.deck_count)
			show_deck_count(destination_seat, displayed_decks[destination_seat])
			if bool(event.deck_top) or destination.texture == null:
				set_deck_top(destination_seat, event.card if face_up else null)
		8:
			destination.texture = face if face_up else card_back
		64:
			displayed_extra[destination_seat] += 1
			extra_meters[destination_seat].set_amount(displayed_extra[destination_seat])
			destination.texture = face if face_up else card_back
			destination.show()


func is_deck_send(event: Dictionary) -> bool:
	return event.type == "deck_to_grave" or (event.type == "banish" and int(event.location) == 1)


func animate_deck_sends(events: Array) -> void:
	var next_launch := DuelAnimationClock.now_usec()
	var launch_interval := roundi(DuelEffects.DECK_SEND_INTERVAL * effects.playback_scale * 1000000.0)
	var entries := [0]
	for event in events:
		await wait_until_animation_time(next_launch)
		next_launch += launch_interval
		var seat := int(event.player)
		var deck: TextureRect = pile_art["deck:%d" % seat]
		if bool(event.get("destroyed", false)):
			await effects.shatter_cards([{"art": deck, "caption": null, "keep_art": true,
				"on_grave": func():
					displayed_decks[seat] = int(event.deck_count)
					show_deck_count(seat, displayed_decks[seat])
					set_deck_top(seat, null)
					advance_grave_pile(event)}], Callable())
			continue
		var source := deck_card_texture(event.get("source_card"))
		var face := card_texture(event.card) if event.card != null else card_back
		var banish: bool = event.type == "banish"
		var owner := int(event.owner if banish else event.grave_player)
		var destination: Control = banish_markers[owner] if banish else pile_art["grave:%d" % owner]
		var landing_size := destination.size
		if banish:
			var zone: Control = ui_buttons["field:%d:0" % owner]
			landing_size = field_picture_size(monster_picture_bounds(zone))
		displayed_decks[seat] = int(event.deck_count)
		show_deck_count(seat, displayed_decks[seat])
		set_deck_top(seat, null)
		var center := effects.center_of(destination)
		var flight := await effects.move_to_pile(source, face if face != null else card_back,
			effects.center_of(deck), center, deck.size, landing_size, deck.rotation,
			monster_card_angle(owner, true), DuelEffects.DECK_SEND_TRAVEL,
			Vector2(0.0, 1.0), Callable(), func(progress: float): return progress, banish)
		if banish:
			finish_deck_banish(flight, center, landing_size.y, event, entries)
		else:
			advance_grave_pile(event)
	while entries[0] > 0:
		await DuelAnimationClock.next_frame(get_tree())
	if battle_flip_resolved:
		battle_flip_departure_at = DuelAnimationClock.now_usec() + roundi(
			DuelEffects.BATTLE_FLIP_DESTRUCTION_DELAY * effects.playback_scale * 1000000.0)


func finish_deck_banish(flight: TextureRect, center: Vector2, height: float, event: Dictionary,
		entries: Array) -> void:
	var owner := int(event.owner)
	var count := int(event.count)
	present_banish_landing(event)
	set_banish_button_flash(owner, false)
	if flight == null:
		return
	entries[0] += 1
	effects.sfx.play(&"ignore")
	var meter := banish_markers[owner].get_node("PileCount") as DuelPileCount
	await effects.banish_transport(flight, center, height, func(lit: bool):
		if meter.text.to_int() == count:
			set_banish_button_flash(owner, lit))
	entries[0] -= 1


func animate_ritual_banish(event: Dictionary) -> void:
	var seat := int(event.player)
	var owner := int(event.owner)
	var slot := int(event.slot)
	var source := effect_target_art([seat, int(event.location), slot])
	if int(event.location) == 4:
		cancel_stat_change(seat, slot)
		var tile: Control = ui_buttons.get("field:%d:%d" % [seat, slot])
		if source != null and tile != null:
			var caption := tile.find_child("CardCaption", true, false) as Control
			await effects.send_tribute(tribute_key([seat,4,slot]), source, caption,
				present_banish_landing.bind(event), tribute_spin_lead(0,1))
		else:
			present_banish_landing(event)
		return
	var face := card_texture(event.card) if event.card != null else card_back
	var texture := source.texture if source != null and source.texture != null else card_back
	var origin := effects.center_of(source) if source != null else hand_card_point(seat, slot)
	var marker: TextureButton = banish_markers[owner]
	var hand_size := source.size if source != null else portrait_card_size(Vector2(HAND_CARD_SIZE.x, hand_art_height()))
	var landing_size := field_picture_size(monster_picture_bounds(ui_buttons["field:%d:0" % owner]))
	await effects.move_hand_to_pile(texture, face, origin, effects.center_of(marker), hand_size, landing_size,
		monster_card_angle(seat,true), monster_card_angle(owner,true), hand_departure(seat,slot))
	present_banish_landing(event)


func animate_banish(event: Dictionary, targeted := false) -> void:
	var seat := int(event.player)
	var owner := int(event.owner)
	var location := int(event.location)
	var slot := int(event.slot)
	if location == 4:
		cancel_stat_change(seat, slot)
	var marker: TextureButton = banish_markers[owner]
	var destination := effects.center_of(marker)
	var active_zone: Control = ui_buttons["field:%d:0" % owner]
	var landing_size := field_picture_size(monster_picture_bounds(active_zone))
	var source := effect_target_art([seat, location, slot])
	var uses_card_tile := location in [2, 4, 8]
	if location == 64:
		source = pile_art["extra:%d" % seat]
	var origin := effects.center_of(source) if source != null else effects.point_on(
		board_surface, board_surface.size * Vector2(0.5, 0.62 if seat == 0 else 0.38))
	var starting_size := source.size if source != null and source.size.y > 0.0 else landing_size
	var portrait := monster_card_angle(seat, true)
	var angle := source.rotation if source != null else portrait
	var face := card_texture(event.card) if event.card != null else card_back
	if face == null:
		face = card_back
	var texture := card_back
	var caption: DuelStats
	var sword: Control
	if uses_card_tile and source != null:
		texture = source.texture if source.texture != null else card_back
		source.hide()
		if location == 4:
			var tile: Control = ui_buttons["field:%d:%d" % [seat, slot]]
			caption = tile.find_child("CardCaption", true, false) as DuelStats
			sword = tile.find_child("AttackSword", true, false) as Control
	elif location == 16:
		texture = source.texture if source != null and source.texture != null else face
	elif location == 64 and source != null and source.texture != null:
		texture = source.texture
	var depart := func():
		if caption != null:
			effects.hide_monster_stats(caption)
		if sword != null:
			sword.hide()
		match location:
			16:
				advance_grave_pile({"grave_player": seat, "grave_count": event.grave_count, "card": event.grave_top,
					"grave_source_slot": slot})
			64:
				displayed_extra[seat] = maxi(0, displayed_extra[seat] - 1)
				extra_meters[seat].set_amount(displayed_extra[seat])
				source.visible = displayed_extra[seat] > 0
	var slide := hand_departure(seat, slot) if location == 2 else Callable()
	var reveal_stats := Callable()
	var revealing_monster := location == 4 and texture == card_back and face != card_back
	if revealing_monster and caption != null:
		reveal_stats = func():
			var stance := "DEF" if absf(sin(angle)) > 0.5 else "ATK"
			caption.set_stats(event.card, stance, true)
			caption.show()
	await effects.banish_card(texture, face, origin, destination, starting_size, landing_size.y,
		angle, monster_card_angle(owner, true), depart, slide,
		present_banish_landing.bind(event), reveal_stats, targeted and revealing_monster,
		func(lit: bool): set_banish_button_flash(owner, lit),
		location in [4, 8] and texture == card_back and face != card_back)


func set_banish_count(seat: int, count: int) -> void:
	var marker: TextureButton = banish_markers[seat]
	(marker.get_node("PileCount") as DuelPileCount).set_amount(count)
	marker.visible = count > 0


func present_banish_landing(event: Dictionary) -> void:
	var seat := int(event.owner)
	displayed_banished_cards[seat].append(event.card)
	set_banish_count(seat, int(event.count))
	if pile_list_kind == "banish" and pile_list_seat == seat:
		refresh_pile_list()


func remove_banished_list_card(seat: int, slot: int) -> void:
	var cards: Array = displayed_banished_cards[seat]
	if slot >= 0 and slot < cards.size():
		cards.remove_at(slot)
		if pile_list_kind == "banish" and pile_list_seat == seat:
			refresh_pile_list()


func set_banish_button_flash(seat: int, lit: bool) -> void:
	var marker: TextureButton = banish_markers[seat]
	marker.self_modulate = CARD_HOVER_GLOW if lit else Color.WHITE


func refresh_equip_stats(event: Dictionary, board: Array) -> void:
	# This is called only after the equip-copy has finished.
	var seat := int(event.target_player)
	var slot := int(event.target_slot)
	var equip_key := stat_zone_key(seat, slot)
	var remaining := int(pending_equip_stat_keys.get(equip_key, 1)) - 1
	if remaining <= 0:
		pending_equip_stat_keys.erase(equip_key)
	else:
		pending_equip_stat_keys[equip_key] = remaining
	if event.has("post_equip_stats"):
		apply_live_stat_event(event.post_equip_stats)
		return
	if remaining > 0:
		return
	if board.size() <= seat:
		return
	for monster in board[seat]:
		if int(monster.slot) != slot or not bool(monster.face_up) or monster.card == null:
			continue
		var key := stat_zone_key(seat, slot)
		var card: Dictionary = monster.card
		var caption := stat_caption(key)
		if not is_instance_valid(caption) or not caption.visible or caption.card_id != int(card.id):
			return
		var active: Dictionary = active_stat_changes.get(key, {})
		if not active.is_empty() and stat_targets_match(active.card, card):
			return
		if not stat_caption_matches(caption, card):
			start_stat_change(key, seat, card, caption.attack.to_int(), caption.defense.to_int())
		return


func animate_equip(event: Dictionary, immediate := false) -> void:
	var spell := effect_target_art([event.player, 8, event.slot])
	var monster := effect_target_art([event.target_player, 4, event.target_slot])
	if spell != null and monster != null:
		await effects.show_equip(spell, monster, monster_card_angle(int(event.target_player), true),
			bool(event.get("after_revival", false)), immediate)


func animate_self_equip_preview(event: Dictionary) -> void:
	var seat := int(event.player)
	var source := effect_target_art([seat, int(event.location), int(event.slot)])
	var destination := effect_target_art([seat, 8, int(event.preview_slot)])
	if source == null or destination == null:
		return
	var face := card_texture(event.card)
	if face == null:
		return
	var origin := effects.center_of(source)
	var texture := source.texture if source.texture != null else card_back
	var revealed := face if texture != face else null
	var reflow := Callable()
	if int(event.location) == 2:
		reflow = hand_departure(seat, int(event.slot), 0.8, 0.48, true)
	source.hide()
	var landed := await effects.move_card(texture, revealed, origin, effects.center_of(destination),
		Vector2(source.size.y, destination.size.y), 0.300 * DuelEffects.DEFAULT_HAND_SPEED / effects.hand_speed,
		monster_card_angle(seat,true), source.rotation, false, reflow,
		Vector2(source.size.x, destination.size.x), true)
	destination.texture = face
	destination.show()
	remove_landed_card(landed)
	await animate_landed_monster_activation(destination, event)


func restore_self_equip_preview() -> void:
	var preview = snapshot.get("equip_preview")
	if preview == null:
		return
	var seat := int(preview.player)
	var source := effect_target_art([seat, int(preview.location), int(preview.slot)])
	var destination := effect_target_art([seat,8,int(preview.preview_slot)])
	if source != null:
		source.hide()
	if int(preview.location) == 2:
		var reflow := hand_departure(seat, int(preview.slot), 0.8, 0.48, true)
		if reflow.is_valid():
			reflow.call(1.0)
	if destination != null:
		destination.texture = card_texture(preview.card)
		destination.show()


func finish_self_equip_preview(event: Dictionary) -> bool:
	if not bool(event.get("self_equip_previewed", false)):
		return false
	var seat := int(event.player)
	var old_art := effect_target_art([seat,8,int(event.equip_preview_slot)])
	var destination := effect_target_art([seat,8,int(event.slot)])
	if destination == null:
		return false
	if old_art != null and old_art != destination:
		old_art.texture = null
	destination.texture = card_texture(event.card)
	destination.show()
	var source_location: Array = event.source
	if int(source_location[1]) == 2:
		var departure := hand_departure(int(source_location[0]), int(source_location[2]))
		if departure.is_valid():
			departure.call(1.0)
	elif int(source_location[1]) == 4:
		var source := effect_target_art(source_location)
		if source != null:
			source.texture = null
		var tile: Control = ui_buttons.get("field:%d:%d" % [int(source_location[0]),int(source_location[2])])
		if tile != null:
			for label_name in ["CardCaption","AttackSword"]:
				var decoration := tile.find_child(label_name,true,false) as Control
				if decoration != null:
					decoration.hide()
		cancel_stat_change(int(source_location[0]),int(source_location[2]))
	return true


func animate_backrow_transfer(event: Dictionary) -> void:
	if finish_self_equip_preview(event):
		return
	var destination := effect_target_art([event.player, 8, event.slot])
	if destination == null:
		return
	var from: Array = event.source
	var seat := int(from[0])
	var location := int(from[1])
	var slot := int(from[2])
	if location == 4:
		cancel_stat_change(seat, slot)
	var source := effect_target_art(from)
	match location:
		1: source = pile_art.get("deck:%d" % seat)
		64: source = pile_art.get("extra:%d" % seat)
		128: source = effect_target_art([seat, 4, slot])
	var destination_point := effects.center_of(destination)
	var landing_size := destination.size
	var face := card_texture(event.card) if bool(event.face_up) and event.card != null else card_back
	if face == null:
		face = card_back
	var origin := effects.center_of(source if source != null else board_surface)
	var origin_size := source.size if source != null and source.size.y > 0.0 else landing_size
	var origin_angle := source.rotation if source != null and location != 128 else monster_card_angle(seat, true)
	var texture := source.texture if source != null and source.texture != null and location != 128 else card_back
	var pile_face := card_texture(event.source_face) if event.has("source_face") else null
	var slide := Callable()
	match location:
		1:
			texture = pile_face if pile_face != null else card_back
			displayed_decks[seat] = int(event.deck_count)
			show_deck_count(seat, displayed_decks[seat])
			set_deck_top(seat, null)
		2:
			slide = hand_departure(seat, slot)
		4, 8:
			if source != null:
				clear_card_highlight(source)
				source.texture = null
			if location == 4:
				var tile: Control = ui_buttons.get("field:%d:%d" % [seat, slot])
				if tile != null:
					for label_name in ["CardCaption", "AttackSword"]:
						var decoration := tile.find_child(label_name, true, false) as Control
						if decoration != null:
							decoration.hide()
		16:
			advance_grave_pile({"grave_player": seat, "grave_count": event.grave_count, "card": event.grave_top,
				"grave_source_slot": slot})
		32:
			origin = effects.center_of(banish_markers[seat])
			texture = pile_face if pile_face != null else card_back
			var emerging := effects.card_sprite(texture, origin, origin_size.y, origin_size.x)
			emerging.rotation = origin_angle
			var flash := func(lit: bool): set_banish_button_flash(seat, lit)
			await effects.banish_transport(emerging, origin, origin_size.y, flash, true)
			set_banish_button_flash(seat, false)
			remove_banished_list_card(seat, slot)
			set_banish_count(seat, int(event.banished_count))
		64:
			displayed_extra[seat] = maxi(0, displayed_extra[seat] - 1)
			extra_meters[seat].set_amount(displayed_extra[seat])
			if source != null:
				source.visible = displayed_extra[seat] > 0
	var forced := event.has("equip")
	var duration := DuelEffects.FORCED_EQUIP_TRAVEL if forced else 0.233
	var landing_angle := monster_card_angle(int(event.player), true)
	await effects.move_to_pile(texture, face, origin, destination_point, origin_size, landing_size,
		origin_angle, landing_angle, duration, Vector2(0.18, 0.82), slide)
	destination.texture = face
	destination.show()
	if event.has("monster_equip_activation"):
		await animate_landed_monster_activation(destination, event.monster_equip_activation)
	if forced:
		await animate_equip(event.equip, true)


func animate_spell(event: Dictionary, seat: int) -> void:
	var tile: Control = ui_buttons["spell:%d:%d" % [seat, int(event.slot)]]
	var art := tile.find_child("CardArt", true, false) as TextureRect
	var angle := monster_card_angle(seat, true)
	var field_spell := int(event.slot) == 5
	match str(event.type):
		"spell_arrive":
			if finish_self_equip_preview(event):
				return
			var face_up := bool(event.face_up)
			instructions.text = "Playing a Spell…" if face_up else "Setting a Spell…"
			var index := int(event.hand_index)
			if seat == 0 and event.has("monster_equip_activation") and event.card != null:
				# The engine can shuffle the hand before resolving the equip. Match the
				# visible card identity rather than removing an unrelated hand tile.
				var expected_id := int(event.card.id)
				var indexed_tile: Control = ui_buttons.get("hand:%d" % index)
				if indexed_tile == null or int(indexed_tile.get_meta("HandCardId", -1)) != expected_id:
					for visible_index in range(hand_strip.get_child_count()):
						var visible_tile := hand_strip.get_child(visible_index) as Control
						if int(visible_tile.get_meta("HandCardId", -1)) == expected_id:
							index = visible_index
							break
			var source: Control = ui_buttons.get(("hand:%d" if seat == 0 else "opponent-hand:%d") % index)
			var origin := field_card_center(source) if source != null else hand_card_point(seat, index)
			var face := card_texture(event.card) if event.card != null else null
			var source_art := source.find_child("CardArt", true, false) as TextureRect if source != null else null
			var starting := source_art.texture if source_art != null and source_art.texture != null else card_back
			var source_size := source_art.size if source_art != null else portrait_card_size(HAND_CARD_SIZE)
			if not face_up:
				await effects.show_spell_set(starting, card_back, origin, source_size, art, hand_departure(seat, index))
				return
			var revealed := face if starting != face else null
			var flight_time := DuelEffects.FIELD_SPELL_TRAVEL if field_spell else 0.300
			var travel := flight_time * DuelEffects.DEFAULT_HAND_SPEED / effects.hand_speed
			if seat == 0 and spell_activation_clicked_at >= 0:
				var elapsed := (DuelAnimationClock.now_usec() - spell_activation_clicked_at) / (1000000.0 * effects.playback_scale)
				if field_spell and elapsed < 2 * DuelEffects.FIELD_VIDEO_FRAME:
					await get_tree().create_timer((2 * DuelEffects.FIELD_VIDEO_FRAME - elapsed) * effects.playback_scale, false).timeout
				elif not field_spell and elapsed < travel * 0.5:
					travel -= elapsed
				spell_activation_clicked_at = -1
			var landed := await effects.move_card(starting, revealed,
				origin, effects.center_of(art), Vector2(source_size.y, art.size.y), travel,
				angle, angle, false, hand_departure(seat, index), Vector2(source_size.x, art.size.x), true)
			art.texture = face
			remove_landed_card(landed)
			if event.has("monster_equip_activation"):
				await animate_landed_monster_activation(art, event.monster_equip_activation)
		"spell_activate":
			instructions.text = "Activating %s…" % str(event.card.name)
			var clicked_at := set_activation_clicked_at if seat == 0 else -1
			if seat == 0:
				set_activation_clicked_at = -1
			var was_set := art.texture == card_back
			if was_set:
				var corners := art.get_node_or_null("OwnerHoverCorners") as Control
				if corners != null:
					corners.hide()
				await effects.flip_set_backrow(art, card_texture(event.card), clicked_at)
			var hold := DuelEffects.SET_ACTIVATION_HOLD if was_set else DuelEffects.FACE_UP_ACTIVATION_HOLD
			if bool(event.get("from_hand", false)):
				hold = DuelEffects.SPELL_FIELD_HOLD
			var flash_time := DuelEffects.SET_ACTIVATION_FLASH if was_set else DuelEffects.SPELL_FLASH_TIME
			if field_spell:
				flash_time = DuelEffects.FIELD_SPELL_FLASH
			await animate_activation_flash(art, event, hold, false, flash_time, true)
		"spell_to_grave":
			var grave: TextureRect = pile_art["grave:%d" % int(event.grave_player)]
			var landed := await effects.send_backrow_to_grave(art, grave, card_texture(event.card))
			advance_grave_pile(event)
			remove_landed_card(landed)


func animate_field_scene(event: Dictionary, next_board: Array = []) -> void:
	var code := int(event.code)
	var title: Texture2D
	if bool(event.activated) and code != 0:
		if event.get("card") != null:
			prepare_field_assets(event.card)
		await get_tree().create_timer(DuelEffects.FIELD_SCENE_PAUSE * effects.playback_scale, false).timeout
		title = field_texture(code, true, true)
	var texture := field_texture(code, false, true)
	if not next_board.is_empty():
		animate_stat_changes(next_board)
	await effects.change_field(board_surface, texture if texture != null else board_texture, title)
	displayed_field_code = code
	displayed_field = board_surface.texture


func prepare_field_assets(card: Dictionary) -> void:
	var code := int(card.id)
	if field_asset_tasks.has(code):
		return
	field_asset_tasks[code] = WorkerThreadPool.add_task(func(): FieldSpellAssets.new().ensure(card))


func _exit_tree() -> void:
	if duel_paused:
		DuelAnimationClock.set_paused(false)
		get_tree().paused = false
	stop_tab_boost()
	for task in field_asset_tasks.values():
		WorkerThreadPool.wait_for_task_completion(int(task))


func field_texture(code: int, title: bool, refresh := false) -> Texture2D:
	var cache := field_titles if title else field_boards
	var cached: Dictionary = cache.get(code, {})
	if not refresh and not cached.is_empty():
		return cached.texture
	var asset := field_assets.resolve(code, title, true, cached)
	if asset.is_empty():
		cache.erase(code)
		return null
	if asset.has("texture"):
		return asset.texture
	var image: Image = asset.image
	if not title:
		if field_side_wells != null and field_side_wells.get_size() == image.get_size():
			image.convert(Image.FORMAT_RGBA8)
			image.blend_rect(field_side_wells, Rect2i(Vector2i.ZERO, image.get_size()), Vector2i.ZERO)
		image.resize(image.get_width() * 2, image.get_height() * 2, Image.INTERPOLATE_LANCZOS)
	elif asset.keyed:
		image.convert(Image.FORMAT_RGBA8)
		var pixels := image.get_data()
		for offset in range(0, pixels.size(), 4):
			if pixels[offset] == 0 and pixels[offset + 1] == 255 and pixels[offset + 2] == 0:
				pixels[offset + 1] = 0
				pixels[offset + 3] = 0
		image.set_data(image.get_width(), image.get_height(), false, Image.FORMAT_RGBA8, pixels)
	asset.erase("image")
	asset["texture"] = ImageTexture.create_from_image(image)
	cache[code] = asset
	return asset.texture


func summon_activation_hold(hold: float) -> float:
	var remaining := (flip_effect_ready_at - DuelAnimationClock.now_usec()) / (1000000.0 * effects.playback_scale)
	flip_effect_ready_at = -1
	return maxf(hold, remaining)


func animate_activation_flash(art: TextureRect, event: Dictionary, hold: float, monster: bool,
		flash_time := DuelEffects.SPELL_FLASH_TIME, backrow := false) -> void:
	var resolve := DuelEffects.SPELL_RESOLVE_DELAY
	if bool(event.get("after_battle_damage", false)):
		hold = DuelEffects.DAMAGE_TRIGGER_HOLD
		flash_time = DuelEffects.DAMAGE_TRIGGER_FLASH
		resolve = DuelEffects.DAMAGE_TRIGGER_RESOLVE
	await effects.show_card_activation(art, summon_activation_hold(hold), monster, flash_time, resolve, false, backrow)


func animate_landed_monster_activation(art: TextureRect, event: Dictionary) -> void:
	instructions.text = "%s activated its %s…" % [event.name, event.effect]
	# Exactly the existing monster-effect flash, at the landed backrow card.
	await animate_activation_flash(art, event, DuelEffects.SPELL_FIELD_HOLD, true)


func animate_monster_activation(event: Dictionary, seat: int) -> void:
	instructions.text = "%s activated its %s…" % [event.name, event.effect]
	var location := int(event.location)
	var slot := int(event.slot)
	var card_id := int(event.card.id) if event.card != null else -1
	# The local click already played the flash for this native activation.
	if seat == 0 and clicked_monster_flash == Vector3i(location, slot, card_id):
		clicked_monster_flash = Vector3i(-1, -1, -1)
		flip_effect_ready_at = -1
		return
	var source := effect_target_art([seat, location, slot])
	if location == 4 and source != null and source.texture != null and source.texture != card_back:
		if event.effect == "Flip effect" and Vector2i(seat, slot) == last_battle_reveal and battle_flip_ready_at >= 0:
			var flash_at := battle_flip_ready_at
			if bool(event.get("battle_destroyed", false)):
				var stats_lead := roundi(DuelEffects.BATTLE_FLIP_STATS_LEAD * effects.playback_scale * 1000000.0)
				flash_at = maxi(flash_at, DuelAnimationClock.now_usec() + stats_lead)
				var key := Vector2i(seat, slot)
				if not battle_destruction_ready.has(key) and not battle_preview_shakes.has(key):
					var shake_lead := roundi(DuelEffects.BATTLE_FLIP_SHAKE_LEAD * effects.playback_scale * 1000000.0)
					flash_at = maxi(flash_at, DuelAnimationClock.now_usec() + shake_lead)
					await wait_until_animation_time(flash_at - shake_lead)
					await effects.shake_battle_card(source, DuelEffects.BATTLE_SHAKE_TIME)
				await wait_until_animation_time(flash_at - stats_lead)
				hidden_battle_caption = Vector3i(seat, slot, int(event.card.id))
				var caption := ui_buttons["field:%d:%d" % [seat, slot]].find_child("CardCaption", true, false) as Control
				if caption != null:
					effects.hide_monster_stats(caption, true)
			await wait_until_animation_time(flash_at)
			await effects.show_card_activation(source, 0.0, true, DuelEffects.SPELL_FLASH_TIME,
				DuelEffects.BATTLE_FLIP_RESOLVE_DELAY, true)
			battle_flip_resolved = true
			battle_flip_ready_at = -1
		else:
			await animate_activation_flash(source, event, DuelEffects.SPELL_FIELD_HOLD, true)
		return
	if location == 2:
		if source != null and source.texture != null and source.texture != card_back:
			await animate_activation_flash(source, event, DuelEffects.HAND_EFFECT_HOLD, true)
			return
	if location == 8 and source != null and source.texture != null and source.texture != card_back:
		# Some scripts enter the S/T Zone before CHAINING; flash the landed monster directly.
		await animate_activation_flash(source, event, DuelEffects.SPELL_FIELD_HOLD, bool(event.get("monster", true)))
		return
	var revealed_face := card_texture(event.card) if event.card != null else null
	if revealed_face == null:
		effects.sfx.play(&"magic_active")
		return
	if location == 16 and source != null:
		# The grave rise has already put this card in the pile's resting pose.
		source.texture = revealed_face
		await animate_activation_flash(source, event, 0.0, bool(event.get("monster", true)))
		return
	# A public activation can expose a card over a hand slot or pile without altering its contents.
	var center := effects.center_of(source if source != null else board_surface)
	var height := source.size.y if source != null else 90.0
	var revealed := effects.card_sprite(revealed_face, center, height, source.size.x if source != null else 0.0)
	revealed.rotation = source.rotation if source != null else monster_card_angle(seat, true)
	var hold := DuelEffects.HAND_EFFECT_HOLD if location == 2 else DuelEffects.SPELL_FIELD_HOLD
	await animate_activation_flash(revealed, event, 0.0 if location == 16 else hold,
		bool(event.get("monster", true)))
	revealed.hide()
	revealed.queue_free()


func effect_target_art(location: Array) -> TextureRect:
	var key := "%d:%d" % [int(location[0]), int(location[2])]
	var tile: Control
	match int(location[1]):
		2: tile = ui_buttons.get(("hand:%d" if int(location[0]) == 0 else "opponent-hand:%d") % int(location[2]))
		4: tile = ui_buttons.get("field:" + key)
		8: tile = ui_buttons.get("spell:" + key)
		16: return pile_art.get("grave:%d" % int(location[0]))
	return tile.find_child("CardArt", true, false) as TextureRect if tile != null else null


func effect_card_size(source: TextureRect) -> Vector2:
	return Vector2(source.size.y, source.size.x) if absf(sin(source.rotation)) > 0.5 else source.size


func animate_effect_targets(locations: Array, hand_selection := false, banish_targets := {}) -> void:
	var targets: Array[CanvasItem] = []
	var outlined: Array[CanvasItem] = []
	var temporary: Array[TextureRect] = []
	for location in locations:
		var art := effect_target_art(location)
		if art == null or (hand_selection and art.texture == card_back):
			continue
		if int(location[1]) == 16:
			var seat := int(location[0])
			var grave: Array = displayed_grave_cards[seat]
			var featured: Dictionary = displayed_grave_tops.get(seat, {})
			if int(featured.get("slot", -1)) != int(location[2]) and int(location[2]) < grave.size() - 1:
				var face := card_texture(grave[int(location[2])])
				if face != null:
					var raised := effects.card_sprite(face, effects.center_of(art), art.size.y, art.size.x)
					raised.rotation = art.rotation
					temporary.append(raised)
					art = raised
		if not targets.has(art):
			targets.append(art)
			if int(location[1]) == 4:
				var key := Vector2i(int(location[0]), int(location[2]))
				if banish_targets.has(key):
					banish_targets[key] = true
					outlined.append(art)
	var elapsed := (DuelAnimationClock.now_usec() - effect_target_clicked_at) / 1000000.0 if effect_target_clicked_at >= 0 else 0.0
	effect_target_clicked_at = -1
	await effects.confirm_effect_targets(targets, elapsed, hand_selection, outlined)
	for art in temporary:
		art.hide()
		art.queue_free()


func stat_zone_key(seat: int, slot: int) -> String:
	return "field:%d:%d" % [seat, slot]


func stat_caption(key: String) -> DuelStats:
	var tile: Control = ui_buttons.get(key)
	if not is_instance_valid(tile):
		return null
	return tile.find_child("CardCaption", true, false) as DuelStats


func resolve_stat_caption(key: String, serial: int, card_id: int) -> DuelStats:
	var active: Dictionary = active_stat_changes.get(key, {})
	if int(active.get("serial", -1)) != serial:
		return null
	var caption := stat_caption(key)
	if not is_instance_valid(caption) or caption.card_id != card_id or not caption.is_visible_in_tree():
		return null
	return caption


func cancel_stat_change(seat: int, slot: int) -> void:
	active_stat_changes.erase(stat_zone_key(seat, slot))


func stat_base(card: Dictionary, stat: String) -> int:
	return int(card.get("base_" + stat, card.get("original_" + stat, card[stat])))


func stat_targets_match(left: Dictionary, right: Dictionary) -> bool:
	return int(left.id) == int(right.id) and int(left.attack) == int(right.attack) and int(left.defense) == int(right.defense) and stat_base(left, "attack") == stat_base(right, "attack") and stat_base(left, "defense") == stat_base(right, "defense")


func stat_caption_matches(caption: DuelStats, card: Dictionary) -> bool:
	return caption.card_id == int(card.id) and caption.attack.to_int() == int(card.attack) and caption.defense.to_int() == int(card.defense) and caption.base_attack == stat_base(card, "attack") and caption.base_defense == stat_base(card, "defense")


func apply_live_stat_event(event: Dictionary, wait_for_finish := false) -> void:
	# The engine has already attached equip-related early telemetry to the
	# equip landing. Independent effects must still play at their own timing.
	var seat := int(event.player)
	var key := stat_zone_key(seat, int(event.slot))
	var caption := stat_caption(key)
	if not is_instance_valid(caption) or not caption.visible or caption.card_id != int(event.card_id):
		return
	var card := {"id": int(event.card_id), "attack": int(event.attack), "defense": int(event.defense),
		"original_attack": int(event.get("original_attack", caption.printed_attack)),
		"original_defense": int(event.get("original_defense", caption.printed_defense)),
		"base_attack": int(event.get("base_attack", caption.base_attack)),
		"base_defense": int(event.get("base_defense", caption.base_defense))}
	var active: Dictionary = active_stat_changes.get(key, {})
	if not active.is_empty() and stat_targets_match(active.card, card):
		return
	if stat_caption_matches(caption, card):
		return
	if wait_for_finish:
		await start_stat_change(key, seat, card, caption.attack.to_int(), caption.defense.to_int())
	else:
		start_stat_change(key, seat, card, caption.attack.to_int(), caption.defense.to_int())


func start_stat_change(key: String, seat: int, card: Dictionary,
		old_attack: int, old_defense: int) -> void:
	# Replacing an active change invalidates its resolver immediately. Its arrows
	# are hidden on the next animation frame and cannot modify a replacement card.
	stat_animation_serial += 1
	var serial := stat_animation_serial
	var target := card.duplicate()
	var caption := stat_caption(key)
	target["original_attack"] = int(card.get("original_attack", caption.printed_attack if is_instance_valid(caption) else old_attack))
	target["original_defense"] = int(card.get("original_defense", caption.printed_defense if is_instance_valid(caption) else old_defense))
	target["base_attack"] = int(card.get("base_attack", target.original_attack))
	target["base_defense"] = int(card.get("base_defense", target.original_defense))
	var change := {"seat": seat, "card": target,
		"old_attack": old_attack, "old_defense": old_defense, "serial": serial,
		"old_base_attack": caption.base_attack if is_instance_valid(caption) else target.base_attack,
		"old_base_defense": caption.base_defense if is_instance_valid(caption) else target.base_defense,
		"resolve_caption": resolve_stat_caption.bind(key, serial, int(card.id))}
	active_stat_changes[key] = change
	# Only this detached presentation coroutine waits; the duel loop never does.
	var changes: Array[Dictionary] = [change]
	await effects.show_stat_changes(changes)
	if int(active_stat_changes.get(key, {}).get("serial", -1)) == serial:
		active_stat_changes.erase(key)


func animate_stat_changes(board: Array) -> void:
	var live_zones := {}
	for seat in range(2):
		for monster in board[seat]:
			if not bool(monster.face_up) or monster.card == null:
				continue
			var key := stat_zone_key(seat, int(monster.slot))
			var card: Dictionary = monster.card
			live_zones[key] = true
			if pending_equip_stat_keys.has(key):
				continue
			var active: Dictionary = active_stat_changes.get(key, {})
			if not active.is_empty() and int(active.card.id) == int(card.id):
				# An unchanged authoritative target must not restart its animation on every prompt.
				if stat_targets_match(active.card, card):
					continue
			var caption := stat_caption(key)
			active_stat_changes.erase(key)
			if not is_instance_valid(caption) or not caption.visible or caption.card_id != int(card.id):
				continue
			var attack := caption.attack.to_int()
			var defense := caption.defense.to_int()
			if not stat_caption_matches(caption, card):
				start_stat_change(key, seat, card, attack, defense)
	for key in active_stat_changes.keys():
		if not live_zones.has(key):
			active_stat_changes.erase(key)


func restore_stat_presentation() -> void:
	# render_duel() replaces the labels. Restore their current animated values
	# synchronously, before the next drawn frame; the timeline rebinds its arrows.
	for key in active_stat_changes.keys():
		var change: Dictionary = active_stat_changes[key]
		var caption := resolve_stat_caption(key, int(change.serial), int(change.card.id))
		if is_instance_valid(caption) and change.has("display"):
			caption.set_stats(change.display, caption.stance, true)


func animate_draw(event: Dictionary, seat: int, next_is_draw: bool) -> void:
	var pile_face: TextureRect = pile_art["deck:%d" % seat]
	var count: int = event.cards.size()
	var angle := monster_card_angle(seat, true)
	var strip := hand_strip if seat == 0 else opposing_hand_strip
	var hand_size := portrait_card_size(Vector2(HAND_CARD_SIZE.x, hand_art_height()))
	var faces: Array[Texture2D] = []
	for card in event.cards:
		faces.append(card_texture(card) if card != null and (seat == 0 or bool(snapshot.debug_mode)) else card_back)
	var flight_faces: Array = event.flight_faces
	for index in range(count):
		var hand_index := int(event.start_index) + index
		var top_texture := deck_card_texture(flight_faces[index]) if flight_faces[index] != null else pile_face.texture
		displayed_decks[seat] -= 1
		show_deck_count(seat, displayed_decks[seat])
		set_deck_top(seat, flight_faces[index + 1] if index + 1 < count else event.deck_top)
		var land := finish_hand_arrival.bind(seat, hand_index, event.cards[index], null, false)
		await effects.draw_card(top_texture, faces[index], effects.center_of(pile_face),
			hand_card_point(seat, hand_index, true), pile_face.size, hand_size, angle,
			index + 1 < count or next_is_draw, hand_arrival(seat, hand_index, 0.0), land)
		layout_hand(strip, seat)


func animate_add_to_hand(event: Dictionary, seat: int) -> void:
	var source_zone := int(event.old_location)
	var source_name := "grave" if source_zone == 16 else ("extra" if source_zone == 64 else "deck")
	var source_seat := int(event.old_player)
	var pile: TextureRect = pile_art["%s:%d" % [source_name, source_seat]]
	var moving_face := card_texture(event.source_card) if event.source_card != null else card_back
	var arriving_face := card_texture(event.card) if event.card != null and (seat == 0 or bool(snapshot.debug_mode)) else card_back
	if source_zone == 1:
		displayed_decks[source_seat] -= 1
		show_deck_count(source_seat, displayed_decks[source_seat])
		set_deck_top(source_seat, null)
	elif source_zone == 16:
		advance_grave_pile({"grave_player": source_seat, "grave_count": event.grave_count, "card": event.grave_top,
			"grave_source_slot": event.grave_source_slot})
	var index := int(event.start_index)
	var hand_size := portrait_card_size(Vector2(HAND_CARD_SIZE.x, hand_art_height()))
	var land := finish_hand_arrival.bind(seat, index, event.card, null, false)
	await effects.draw_card(moving_face, arriving_face, effects.center_of(pile), hand_card_point(seat, index, true),
		pile.size, hand_size, monster_card_angle(seat, true), false, hand_arrival(seat, index, 0.0), land)
	if event.get("reveal_card") != null:
		await animate_hand_reveal({"slot": index, "card": event.reveal_card}, seat)


func refresh_debug_hand(cards: Array) -> void:
	if not is_instance_valid(opposing_hand_strip):
		return
	for index in range(mini(cards.size(), opposing_hand_strip.get_child_count())):
		var tile := opposing_hand_strip.get_child(index) as Control
		var art := tile.find_child("CardArt", true, false) as TextureRect
		tile.set_meta("PassiveInspectCard", cards[index])
		if art != null:
			art.texture = card_texture(cards[index])


func play_overlapping_crush_check(event: Dictionary, seat: int, running: Array) -> void:
	await animate_crush_check(event, seat)
	running[0] -= 1


func play_crush_destruction(event: Dictionary, running: Array) -> void:
	if event.type == "hand_destroy":
		await animate_hand_destruction(event, int(event.player))
	else:
		await animate_effect_destruction([event], {})
	running[0] -= 1


func animate_crush_check(event: Dictionary, seat: int) -> void:
	var art := effect_target_art([seat, int(event.location), int(event.slot)])
	var face := card_texture(event.card)
	if art == null or art.texture == null or face == null:
		return
	if int(event.location) == 2:
		await effects.reveal_hand_card(art, face, seat, 6, create_owner_corners)
		return
	var original := art.texture
	var angle := art.rotation
	var original_scale := art.scale
	if original == card_back:
		await effects.turn_card(art, face, angle, 0.290, Callable(), 0.290, true)
	var targets: Array[CanvasItem] = [art]
	await effects.confirm_effect_targets(targets, 0.0, false, targets, 6)
	art.self_modulate = Color.WHITE
	var corners := art.get_node_or_null("OwnerHoverCorners") as Control
	if corners != null:
		corners.hide()
	if original == card_back:
		await effects.turn_card(art, original, angle, 0.290, Callable(), 0.290, false)
	art.scale = original_scale


func animate_center_activation(event: Dictionary, _seat: int) -> void:
	if event.card == null:
		return
	var face := card_texture(event.card)
	if face == null:
		return
	var raised := effects.card_sprite(face, effects.center_of(board_surface), board_surface.size.y * 0.26)
	raised.scale = Vector2.ONE * 0.12
	raised.modulate.a = 0.0
	var growth := raised.create_tween().set_parallel(true)
	growth.tween_property(raised, "scale", Vector2.ONE, 0.20 * effects.playback_scale)
	growth.tween_property(raised, "modulate:a", 1.0, 0.20 * effects.playback_scale)
	await growth.finished
	await animate_activation_flash(raised, event, 0.0, bool(event.get("monster", false)))
	raised.hide()
	raised.queue_free()


func animate_hand_destruction(event: Dictionary, seat: int) -> void:
	var index := int(event.hand_index)
	var art := effect_target_art([seat, 2, index])
	var face := card_texture(event.card)
	var departure := hand_departure(seat, index)
	if art == null or face == null:
		if departure.is_valid():
			departure.call(1.0)
		advance_grave_pile(event)
		return
	var raised := effects.card_sprite(face, effects.center_of(art), art.size.y, art.size.x)
	raised.rotation = art.rotation
	art.hide()
	var targets: Array[Dictionary] = [{"art": raised, "caption": null,
		"on_grave": func():
			if departure.is_valid():
				departure.call(1.0)
			advance_grave_pile(event)}]
	await effects.shatter_cards(targets, Callable())
	raised.hide()
	raised.queue_free()


func animate_hand_reveal(event: Dictionary, seat: int) -> void:
	var strip := hand_strip if seat == 0 else opposing_hand_strip
	var index := int(event.slot)
	if index >= strip.get_child_count():
		return
	var tile := strip.get_child(index) as Control
	tile.set_meta("PassiveInspectCard", event.card)
	var art := tile.find_child("CardArt", true, false) as TextureRect
	var face := card_texture(event.card)
	if art != null and art.texture != null and face != null:
		await effects.reveal_hand_card(art, face, seat, DuelEffects.HAND_REVEAL_FLASHES, create_owner_corners)
		if seat == 1 and not bool(snapshot.debug_mode):
			tile.set_meta("PassiveInspectCard", null)


func animate_hand_visibility(event: Dictionary, seat: int, conceal_own := false) -> void:
	var strip := hand_strip if seat == 0 else opposing_hand_strip
	var showing := str(event.type) == "hand_show"
	if seat == 1 and bool(snapshot.debug_mode) and not showing:
		return
	var entries: Array = event.cards if showing else event.slots
	var changes: Array[Dictionary] = []
	for entry in entries:
		var index := int(entry.slot) if showing else int(entry)
		if index >= strip.get_child_count():
			continue
		var art := strip.get_child(index).find_child("CardArt", true, false) as TextureRect
		if art == null:
			continue
		if seat == 1:
			strip.get_child(index).set_meta("PassiveInspectCard", entry.card if showing else null)
		var texture := card_texture(entry.card) if showing else card_back
		# A player already sees their own hand from this side of the board.
		if seat == 0 and not conceal_own:
			texture = art.texture
		if texture != null and texture != art.texture:
			changes.append({"art": art, "texture": texture, "angle": monster_card_angle(seat, true),
				"width": art.scale.x})
	await effects.flip_hand_row(changes)


func animate_hand_to_deck(event: Dictionary, seat: int) -> void:
	var deck_seat := int(event.deck_player)
	var pile: TextureRect = pile_art["deck:%d" % deck_seat]
	var index := int(event.slot)
	var slots := [index] if seat == 0 else range(opposing_hand_strip.get_child_count())
	await animate_hand_visibility({"type": "hand_conceal", "slots": slots}, seat, seat == 0)
	var source: Control = ui_buttons.get(("hand:%d" if seat == 0 else "opponent-hand:%d") % index)
	var art := source.find_child("CardArt", true, false) as TextureRect if source != null else null
	var origin := effects.center_of(art) if art != null else hand_card_point(seat, index)
	var hand_size := art.size if art != null else portrait_card_size(Vector2(HAND_CARD_SIZE.x, hand_art_height()))
	await effects.move_hand_to_pile(card_back, null, origin, effects.center_of(pile), hand_size, pile.size,
		monster_card_angle(seat, true), monster_card_angle(deck_seat, true), hand_departure(seat, index))
	displayed_decks[deck_seat] = int(event.deck_count)
	show_deck_count(deck_seat, displayed_decks[deck_seat])
	set_deck_top(deck_seat, null)


func show_deck_count(seat: int, count: int) -> void:
	var face: TextureRect = pile_art["deck:%d" % seat]
	deck_meters[seat].set_amount(count)
	(face.get_node("../PileStack") as DuelPileStack).set_count(count)
	face.visible = count > 0


func animate_deck_shuffle(seat: int, count: int) -> void:
	displayed_decks[seat] = count
	var pile: TextureRect = pile_art["deck:%d" % seat]
	if count > 1:
		if pile.texture == null:
			pile.texture = card_back
		await effects.shuffle_deck(effects.center_of(pile), effects.center_of(board_surface), pile.size, count,
			func(amount: int): show_deck_count(seat, amount), set_deck_top.bind(seat, null))
	else:
		show_deck_count(seat, count)
		set_deck_top(seat, null)


func deck_card_texture(card) -> Texture2D:
	var front := card_texture(card) if card != null else null
	return front if front != null else card_back


func set_deck_top(seat: int, card) -> void:
	var face: TextureRect = pile_art["deck:%d" % seat]
	face.texture = deck_card_texture(card) if displayed_decks[seat] > 0 else null


func reveal_deck_top(seat: int, card: Dictionary, followed_by_draw: bool) -> void:
	var face: TextureRect = pile_art["deck:%d" % seat]
	var previous := face.texture
	var revealed := deck_card_texture(card)
	if revealed != null:
		# Keep the next card on the deck stationary beneath the flipping top.
		var under: TextureRect
		if displayed_decks[seat] > 1:
			under = TextureRect.new()
			under.texture = card_back
			under.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			under.mouse_filter = Control.MOUSE_FILTER_IGNORE
			under.size = face.size
			under.position = face.position
			under.pivot_offset = face.pivot_offset
			under.rotation = face.rotation
			face.get_parent().add_child(under)
			face.get_parent().move_child(under, face.get_index())
		await effects.turn_card(face, revealed, face.rotation, 0.290, Callable(), 0.290, true)
		if is_instance_valid(under):
			under.hide()
			under.queue_free()
	await get_tree().create_timer(0.360 * effects.playback_scale, false).timeout
	if not followed_by_draw:
		face.texture = previous


func present_summon(event: Dictionary, launch_at_usec := -1) -> void:
	var seat := int(event.player)
	var tile: Control = ui_buttons.get("field:%d:%d" % [seat, int(event.slot)])
	if bool(event.get("special", false)):
		instructions.text = "Special Summoning…"
	else:
		instructions.text = "Summoning monster…" if bool(event.face_up) else "Setting monster…"
	await animate_summon(event, seat, tile, launch_at_usec)


func animate_summon(event: Dictionary, seat: int, tile: Control, launch_at_usec: int) -> void:
	if tile == null:
		return
	var index := int(event.get("hand_index", -1))
	var source: Control = ui_buttons.get(("hand:%d" if seat == 0 else "opponent-hand:%d") % index)
	var origin := hand_card_point(seat, index)
	var source_art: TextureRect
	var special := bool(event.get("special", false))
	var follows_tribute := launch_at_usec >= 0
	if source != null:
		source_art = source.find_child("CardArt", true, false) as TextureRect
		origin = field_card_center(source)
	var texture := source_art.texture if source_art != null and source_art.texture != null else card_back
	var face_up := bool(event.face_up)
	var sideways := not bool(event.attack)
	var stance := "DEF" if sideways else "ATK"
	var animate_entry := face_up and entry_stats_changed(event.card)
	var flip_to: Texture2D
	if face_up:
		var face := card_texture(event.card)
		if face != null and texture != face:
			flip_to = face
	elif texture != card_back:
		flip_to = card_back
	var bounds := monster_picture_bounds(tile)
	var picture_size := field_picture_size(bounds)
	var caption_side := 1 if seat == 0 else -1
	var shift := monster_caption_offset(bounds.y, picture_size.y, caption_side)
	shift -= caption_side * (DuelStats.CAPTION_HEIGHT + CARD_CAPTION_GAP) * 0.5
	var destination := effects.point_on(tile, tile.size * 0.5 + Vector2(0.0, shift))
	var height := picture_size.y
	if special:
		# Reuse the outgoing slot while its tribute silhouette and the summon overlap.
		var art := tile.find_child("CardArt", true, false) as TextureRect if follows_tribute else null
		if art == null:
			art = prepare_monster_slot(tile, seat, sideways, event.card)
			await DuelAnimationClock.next_frame(get_tree())
		var caption := tile.find_child("CardCaption", true, false) as DuelStats
		await wait_until_animation_time(launch_at_usec)
		if bool(event.get("fusion", false)):
			await wait_until_animation_time(fusion_position_ready_at)
			fusion_position_ready_at = -1
		preferred_summon_position = ""
		var elapsed := 0.0
		if seat == 0 and special_summon_clicked_at >= 0:
			if index >= 0:
				elapsed = (DuelAnimationClock.now_usec() - special_summon_clicked_at) / 1000000.0
			special_summon_clicked_at = -1
		if follows_tribute:
			# The tribute sequence has already supplied the lead-in to the zone glow.
			elapsed = DuelEffects.SPECIAL_LIGHT_ON * effects.playback_scale
		var depart := hand_departure(seat, index, 1.0)
		var deck_source = event.get("deck_source")
		var cyber := bool(event.get("cyber_jar", false)) and deck_source != null
		var release_deck := Callable()
		if deck_source != null:
			var deck_seat := int(deck_source)
			release_deck = func():
				displayed_decks[deck_seat] = int(event.deck_count)
				show_deck_count(deck_seat, displayed_decks[deck_seat])
				set_deck_top(deck_seat, null)
			if not cyber:
				release_deck.call()
		var grave_source = event.get("grave_source")
		if grave_source != null:
			await get_tree().create_timer(DuelEffects.REVIVAL_ZONE_DELAY * effects.playback_scale, false).timeout
			depart = advance_grave_pile.bind(grave_source)
		var show_stats := show_entry_stats.bind(caption, seat, int(event.slot), event.card, stance)
		var face := flip_to if face_up and flip_to != null else texture
		if not face_up:
			face = card_back
		var cyber_release := Callable()
		if cyber:
			cyber_release = func():
				release_deck.call()
				if face_up or seat == 0:
					show_stats.call()
		await effects.special_summon(face, art, monster_card_angle(seat, not sideways), sideways,
			depart, elapsed, grave_source != null, cyber_release, seat == 1)
		if not cyber:
			show_stats.call()
		return
	var hand_size := source_art.size if source_art != null else portrait_card_size(Vector2(HAND_CARD_SIZE.x, hand_art_height()))
	var hand := Rect2(origin - hand_size * 0.5, hand_size)
	var clicked_at := monster_placement_clicked_at if seat == 0 else -1
	if seat == 0:
		monster_placement_clicked_at = -1
	if not face_up and card_back != null:
		var art := prepare_monster_slot(tile, seat, sideways, event.card)
		var caption := tile.find_child("CardCaption", true, false) as DuelStats
		await DuelAnimationClock.next_frame(get_tree())
		await wait_until_animation_time(launch_at_usec)
		await effects.set_monster(texture if texture != null else card_back, card_back, hand, art, clicked_at,
			hand_departure(seat, index, 1.0), follows_tribute)
		caption.set_stats(event.card, "DEF", event.card != null)
		return
	if face_up and event.card != null and (flip_to != null or texture != card_back):
		var face := flip_to if flip_to != null else texture
		var art := prepare_monster_slot(tile, seat, sideways, event.card)
		var caption := tile.find_child("CardCaption", true, false) as DuelStats
		await DuelAnimationClock.next_frame(get_tree())
		await wait_until_animation_time(launch_at_usec)
		await effects.show_normal_summon(texture if texture != null else face, face, hand, art,
			clicked_at, hand_departure(seat, index, 1.0), show_entry_stats.bind(caption, seat, int(event.slot), event.card, stance),
			follows_tribute, animate_entry)
		return
	await wait_until_animation_time(launch_at_usec)
	await effects.move_card(texture, flip_to, origin, destination, Vector2(hand_art_height(), height),
		(0.52 if not face_up else 0.35) / effects.hand_speed, monster_card_angle(seat, not sideways),
		monster_card_angle(seat, true), seat == 0 and not face_up, hand_departure(seat, index))
	await effects.show_summon_ring(destination, face_up)


func printed_stats(card):
	if card == null:
		return null
	var result: Dictionary = card.duplicate()
	result.attack = stat_base(card, "attack")
	result.defense = stat_base(card, "defense")
	return result


func entry_stats_changed(card) -> bool:
	return card != null and (int(card.attack) != stat_base(card, "attack")
		or int(card.defense) != stat_base(card, "defense"))


func show_entry_stats(caption: DuelStats, seat: int, slot: int, card, stance: String) -> void:
	var printed = printed_stats(card)
	caption.modulate.a = 1.0
	caption.set_stats(printed, stance, printed != null)
	if entry_stats_changed(card):
		start_stat_change(stat_zone_key(seat, slot), seat, card,
			int(printed.attack), int(printed.defense))


func prepare_monster_slot(tile: Control, seat: int, sideways: bool, card) -> TextureRect:
	# A new monster must never inherit an outgoing monster's stat timeline.
	for key in active_stat_changes.keys():
		if ui_buttons.get(key) == tile:
			active_stat_changes.erase(key)
	var contents := tile.find_child("CardContents", true, false) as VBoxContainer
	clear_children(contents)
	var stance := "DEF" if sideways else "ATK"
	var frame := card_art(contents, null, monster_card_angle(seat, not sideways), true, 1 if seat == 0 else -1)
	add_card_stats(contents, card, stance, false, seat == 1)
	return frame.get_node("CardArt") as TextureRect


func animate_control_transfer(event: Dictionary, tile: Control) -> void:
	var old_seat := int(event.old_player)
	var old_slot := int(event.old_slot)
	cancel_stat_change(old_seat, old_slot)
	var source := effect_target_art([old_seat, 4, old_slot])
	if source == null or source.texture == null or tile == null:
		return
	instructions.text = "Changing control…"
	var old_tile: Control = ui_buttons["field:%d:%d" % [old_seat, old_slot]]
	var old_caption := old_tile.find_child("CardCaption", true, false) as Control
	var seat := int(event.player)
	var in_attack := bool(event.attack)
	var art := prepare_monster_slot(tile, seat, not in_attack, event.card)
	var caption := tile.find_child("CardCaption", true, false) as DuelStats
	var prior = printed_stats(event.card)
	if prior != null and old_caption is DuelStats and old_caption.card_id == int(prior.id):
		prior.attack = old_caption.attack.to_int()
		prior.defense = old_caption.defense.to_int()
	await DuelAnimationClock.next_frame(get_tree())
	if old_caption != null:
		effects.hide_monster_stats(old_caption, true)
	await effects.transfer_monster(source, art)
	caption.set_stats(prior, "ATK" if in_attack else "DEF", prior != null)


func hand_card_point(seat: int, index: int, adding := false) -> Vector2:
	var strip := hand_strip if seat == 0 else opposing_hand_strip
	var count := maxi(strip.get_child_count() + int(adding), 1)
	var x := hand_card_x(seat, clampi(index, 0, count - 1), count, strip.get_parent().size.x)
	var y := hand_tile_y(strip, seat) + (HAND_LIFT if seat == 0 else 0.0)
	return effects.point_on(strip, Vector2(x + HAND_CARD_SIZE.x * 0.5, y + hand_art_height() * 0.5))


func hand_art_height() -> float:
	return HAND_CARD_SIZE.y - HAND_LIFT


func hand_stride(count: int, viewport_width: float) -> float:
	if count < 2 or viewport_width <= 0.0:
		return HAND_CARD_SIZE.x + HAND_GAP
	var row_width := minf(viewport_width, PACKED_HAND_WIDTH) if count >= 6 else viewport_width
	var fit := (row_width - HAND_CARD_SIZE.x) / (count - 1)
	return clampf(fit, 24.0, HAND_CARD_SIZE.x + HAND_GAP)


func hand_card_x(seat: int, index: int, count: int, viewport_width: float) -> float:
	var stride := hand_stride(count, viewport_width)
	var width := HAND_CARD_SIZE.x + (count - 1) * stride
	var visual_index := index if seat == 0 else count - 1 - index
	return maxf(0.0, (viewport_width - width) * 0.5) + visual_index * stride


func hand_tile_y(strip: Control, seat: int) -> float:
	return HAND_HOVER_GUTTER if seat == 0 else strip.size.y - HAND_CARD_SIZE.y - HAND_HOVER_GUTTER


func hand_arrival(seat: int, incoming_index: int, push_start := 0.45) -> Callable:
	var strip := hand_strip if seat == 0 else opposing_hand_strip
	var cards := strip.get_children()
	var count := cards.size()
	if count == 0:
		return Callable()
	return func(progress: float):
		var push := smoothstep(push_start, 1.0, progress)
		var viewport_width: float = strip.get_parent().size.x
		for index in range(count):
			var tile := cards[index] as Control
			var before := hand_card_x(seat, index, count, viewport_width)
			var after := hand_card_x(seat, index + int(index >= incoming_index), count + 1, viewport_width)
			tile.position.x = lerpf(before, after, push)


func finish_hand_arrival(seat: int, index: int, card, landed: TextureRect, reflow_existing := true) -> void:
	if seat == 0 and card != null:
		add_hand_card(card, index, reflow_existing)
	elif seat == 1:
		add_opposing_hand_card(index, reflow_existing, card if bool(snapshot.debug_mode) else null)
	remove_landed_card(landed)


func remove_landed_card(landed: TextureRect) -> void:
	if landed != null:
		effects.landed_cards.erase(landed)
		landed.hide()
		landed.queue_free()


func hand_departure(seat: int, outgoing_index: int, slide_end := 0.8, slide_curve := 0.48, preview_only := false) -> Callable:
	var strip := hand_strip if seat == 0 else opposing_hand_strip
	if outgoing_index < 0 or outgoing_index >= strip.get_child_count():
		return Callable()
	var departing: WeakRef = weakref(strip.get_child(outgoing_index))
	var starts: Array[float] = []
	var key := "hand:%d" if seat == 0 else "opponent-hand:%d"
	if preview_only:
		# Keep the native-index placeholder until the engine confirms the move.
		# The visible cards use the exact same reflow curve as normal departures.
		var staged := strip.get_child(outgoing_index) as Control
		for tile in strip.get_children():
			if tile != staged:
				starts.append(tile.position.x)
		staged.set_meta("StagedEquipDeparture", true)
		staged.hide()
		return func(progress: float):
			var slide := ease(minf(progress / slide_end, 1.0), slide_curve)
			var width: float = strip.get_parent().size.x
			var visible_index := 0
			for tile in strip.get_children():
				if tile.has_meta("StagedEquipDeparture"):
					continue
				tile.position.x = lerpf(starts[visible_index], hand_card_x(seat, visible_index, starts.size(), width), slide)
				visible_index += 1
			if progress >= 1.0:
				layout_hand(strip, seat)
	return func(progress: float):
		var outgoing := departing.get_ref() as Control
		if outgoing != null and outgoing.get_parent() == strip:
			strip.remove_child(outgoing)
			outgoing.queue_free()
			for index in range(strip.get_child_count()):
				var tile := strip.get_child(index) as Control
				starts.append(tile.position.x)
				ui_buttons[key % index] = tile
			ui_buttons.erase(key % strip.get_child_count())
		var slide := ease(minf(progress / slide_end, 1.0), slide_curve)
		var width: float = strip.get_parent().size.x
		for index in range(strip.get_child_count()):
			var tile := strip.get_child(index) as Control
			tile.position.x = lerpf(starts[index], hand_card_x(seat, index, starts.size(), width), slide)
		if progress >= 1.0:
			layout_hand(strip, seat)


func layout_hand(strip: Control, seat: int, only_index := -1) -> void:
	var count := strip.get_child_count()
	var visible_count := count
	for tile in strip.get_children():
		if tile.has_meta("StagedEquipDeparture"):
			visible_count -= 1
	var viewport_width: float = strip.get_parent().size.x
	if only_index < 0:
		strip.custom_minimum_size.x = HAND_CARD_SIZE.x + maxi(0, visible_count - 1) * hand_stride(visible_count, viewport_width)
	var key := "hand:%d" if seat == 0 else "opponent-hand:%d"
	var visible_index := 0
	for index in range(count):
		var tile := strip.get_child(index) as Control
		ui_buttons[key % index] = tile
		if tile.has_meta("StagedEquipDeparture"):
			continue
		if only_index < 0 or index == only_index:
			tile.size = HAND_CARD_SIZE
			tile.position = Vector2(hand_card_x(seat, visible_index, visible_count, viewport_width), hand_tile_y(strip, seat))
		visible_index += 1


func field_card_center(tile: Control) -> Vector2:
	var art := tile.find_child("CardArt", true, false) as Control
	return effects.center_of(art if art != null else tile)


func direct_attack_point(seat: int) -> Vector2:
	var back_row: Control = find_child("SpellTrapZones%d" % seat, true, false)
	var edge := 8.0 if seat == 1 else back_row.size.y - 8.0
	return effects.point_on(back_row, Vector2(back_row.size.x * 0.5, edge))


func compact_ai_log() -> String:
	var records: Array = []
	var previous_catalog: Dictionary = {}
	for original in ai_log_entries:
		var entry: Dictionary = original.duplicate(true)
		var observation: Dictionary = entry["observation"]
		var catalog: Dictionary = {}
		for key in ["card_types", "races", "original_attacks"]:
			if observation.has(key):
				catalog[key] = observation[key]
				observation.erase(key)
		if catalog != previous_catalog:
			records.append({"catalog": catalog})
			previous_catalog = catalog
		records.append(entry)
	return JSON.stringify(records)


func show_ai_log() -> void:
	if is_instance_valid(ai_log_dialog):
		ai_log_dialog.grab_focus()
		return
	if not duel_paused:
		toggle_duel_pause()
	var dialog := Window.new()
	ai_log_dialog = dialog
	dialog.title = "AI Decision Log"
	dialog.process_mode = Node.PROCESS_MODE_ALWAYS
	dialog.transient = true
	dialog.exclusive = true
	dialog.min_size = Vector2i(640, 420)
	add_child(dialog)
	dialog.close_requested.connect(func():
		ai_log_dialog = null
		dialog.queue_free())
	var margin := MarginContainer.new()
	dialog.add_child(margin)
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	padding(margin, 12, 12)
	var content := column(margin, 8)
	var status := label_item(content, "Recorded decisions: %d" % ai_log_entries.size(), 14, IVORY)
	if not ai_log_error.is_empty():
		status.text += " | File write error: " + ai_log_error
	var picker := OptionButton.new()
	picker.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content.add_child(picker)
	var details := TextEdit.new()
	details.editable = false
	details.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	details.size_flags_vertical = Control.SIZE_EXPAND_FILL
	content.add_child(details)
	var selected := [-1]
	var refresh := func(index: int):
		selected[0] = index
		if index < 0 or index >= ai_log_entries.size():
			details.text = "No scored AI decisions have been recorded yet."
			return
		var entry: Dictionary = ai_log_entries[index]
		var chosen: Dictionary = entry.selected
		var lines: Array[String] = [
			"Decision #%d | Turn %d | %s" % [int(entry.sequence), int(entry.turn), str(entry.phase[1])],
			"Selected: " + str(chosen.action), "",
			"Candidate scores (higher is better):"
		]
		for candidate in entry.scores:
			var marker := "SELECTED  " if int(candidate.index) == int(chosen.index) else "          "
			lines.append(marker + str(candidate.action) + " " + str(candidate.name) + "  |  " + str(candidate.score if candidate.score != null else candidate.status))
			if int(candidate.get("priority", 0)) != 0:
				lines.append("    Selection priority: " + str(candidate.priority))
			for key in candidate.contributions:
				lines.append("    %s: %s" % [str(key), str(candidate.contributions[key])])
		lines.append("")
		lines.append("Predicted sequences (estimates, not actual engine actions):")
		for prediction in entry.get("predictions", []):
			lines.append("%s %s | gain %.2f" % [str(prediction.action), str(prediction.code), float(prediction.gain)])
			for step in prediction.get("sequence", []):
				lines.append("    " + str(step.action) + " " + str(step.code) + " | gain %.2f" % float(step.evaluation_gain))
			if prediction.has("retain_gain"):
				lines.append("    Alternative retaining card | gain %.2f" % float(prediction.retain_gain))
				for step in prediction.get("retain_sequence", []):
					lines.append("        " + str(step.action) + " " + str(step.code))
		lines.append("")
		lines.append("Recorded scoring input and prediction estimates:")
		lines.append(JSON.stringify(entry, "  "))
		details.text = "\n".join(lines)
	for entry in ai_log_entries:
		picker.add_item("#%d | T%d | %s | %s" % [int(entry.sequence), int(entry.turn), str(entry.phase[1]), str(entry.selected.action)])
	picker.item_selected.connect(refresh)
	if not ai_log_entries.is_empty():
		picker.select(ai_log_entries.size() - 1)
	refresh.call(ai_log_entries.size() - 1)
	var buttons := row(content, 8)
	button_item(buttons, "Copy decision", func():
		if selected[0] >= 0:
			DisplayServer.clipboard_set(JSON.stringify(ai_log_entries[selected[0]], "  ")))
	button_item(buttons, "Copy all", func():
		DisplayServer.clipboard_set(compact_ai_log()))
	button_item(buttons, "Open log folder", func():
		if not ai_log_path.is_empty():
			OS.shell_open(ai_log_path.get_base_dir()))
	button_item(buttons, "Close", func(): dialog.close_requested.emit())
	var path_label := label_item(content, ai_log_path, 12, MUTED)
	path_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	dialog.popup_centered(Vector2i(850, 620))


func show_options() -> void:
	if playing_animation or pending or is_instance_valid(options_dialog):
		return
	clear_card_badge()
	step_schedule += 1
	var dialog := PopupPanel.new()
	options_dialog = dialog
	dialog.name = "DuelOptions"
	add_child(dialog)
	dialog.popup_hide.connect(func():
		options_dialog = null
		dialog.queue_free()
		if not snapshot.is_empty() and snapshot.prompt == null and snapshot.result == null:
			schedule_duel_step())
	var content := padded_column(dialog, 20, 16, 10)
	title(content, "Options", 28)
	add_option_slider(content, "Music volume", "MusicVolume", effects.sfx.music_volume, effects.sfx.set_music_volume,
		Vector3(0.0, 1.0, 0.01), func(level: float): return "%d%%" % roundi(level * 100.0))
	add_option_slider(content, "Game speed", "GameSpeed", effects.game_speed, set_game_speed,
		Vector3(1.0, 5.0, 0.05), func(multiplier: float): return "%d%%" % roundi(multiplier * 100.0))
	label_item(content, "Monster placement", 15, GOLD)
	var picker := OptionButton.new()
	picker.name = "PlacementMode"
	style_button(picker)
	picker.add_item("Automatic")
	picker.add_item("Manual")
	picker.select(0 if automatic_placement else 1)
	content.add_child(picker)
	picker.item_selected.connect(func(mode: int): set_automatic_placement(mode == 0))
	label_item(content, "Field Spell rules (next duel)", 15, GOLD)
	var field_rules := OptionButton.new()
	field_rules.name = "FieldSpellRules"
	style_button(field_rules)
	field_rules.add_item("Classic — one active Field Spell total")
	field_rules.add_item("Modern — one per player")
	field_rules.select(0 if classic_field_spells else 1)
	content.add_child(field_rules)
	field_rules.item_selected.connect(func(mode: int):
		classic_field_spells = mode == 0
		save_settings())
	add_option_slider(content, "Speed of random card adding animation", "OutsideCardSpeed", outside_card_speed,
		func(multiplier: float): outside_card_speed = multiplier,
		Vector3(0.5, 2.0, 0.05), func(multiplier: float): return "%d%%" % roundi(multiplier * 100.0))
	var phase_labels := {1.0: "Normal (100%)", 1.5: "Fast (150%)", 2.0: "Very Fast (200%)"}
	add_option_slider(content, "Phase speed", "PhaseSpeed", effects.phase_speed,
		func(multiplier: float): effects.phase_speed = multiplier,
		Vector3(1.0, 2.0, 0.5), func(multiplier: float): return phase_labels[multiplier])
	button_item(content, "Done", dialog.hide, true)
	dialog.popup_centered(Vector2i(410, 520))


func add_option_slider(content: Control, caption: String, control_name: String, initial: float, apply: Callable,
		limits := Vector3(0.5, 1.5, 0.05), format_value := Callable()) -> void:
	var heading := row(content, 10)
	label_item(heading, caption, 15, GOLD)
	spacer(heading)
	var formatter := format_value if format_value.is_valid() else func(multiplier: float): return "%.2f×" % multiplier
	var value := label_item(heading, formatter.call(initial), 15, IVORY)
	var speed := HSlider.new()
	speed.name = control_name
	speed.min_value = limits.x
	speed.max_value = limits.y
	speed.step = limits.z
	speed.tick_count = 3
	speed.ticks_on_borders = true
	speed.value = initial
	speed.custom_minimum_size.y = 26
	content.add_child(speed)
	speed.value_changed.connect(func(multiplier: float):
		apply.call(multiplier)
		value.text = formatter.call(multiplier)
		save_settings())
	if control_name == "GameSpeed":
		var sync_speed := func(multiplier: float):
			speed.set_value_no_signal(multiplier)
			value.text = formatter.call(multiplier)
		game_speed_changed.connect(sync_speed)
		speed.tree_exiting.connect(func(): game_speed_changed.disconnect(sync_speed))


func set_automatic_placement(enabled: bool) -> void:
	automatic_placement = enabled
	save_settings()
	try_automatic_placement()


func set_game_speed(multiplier: float) -> void:
	effects.game_speed = multiplier
	duel_cursor.game_speed = multiplier
	if tab_boost:
		DuelAnimationClock.set_speed(5.0 / multiplier)
	if is_instance_valid(phase_rail):
		phase_rail.timing = effects.playback_scale
	game_speed_changed.emit(multiplier)


func save_settings() -> void:
	if not smoke_mode:
		var settings := ConfigFile.new()
		settings.load(SETTINGS_PATH)
		settings.set_value("duel", "automatic_placement", automatic_placement)
		settings.set_value("duel", "classic_field_spells", classic_field_spells)
		for rule in house_rules:
			settings.set_value("house_rules", rule, house_rules[rule])
		settings.set_value("duel", "outside_card_speed", outside_card_speed)
		settings.set_value("duel", "phase_speed", effects.phase_speed)
		settings.set_value("duel", "game_speed", effects.game_speed)
		settings.set_value("duel", "music_volume", effects.sfx.music_volume)
		settings.set_value("deck_menu", "folders", deck_folders)
		if settings.save(SETTINGS_PATH) != OK:
			push_warning("Could not save the duel settings.")


func try_preferred_summon_position() -> bool:
	if snapshot.prompt == null or int(snapshot.prompt.kind) != 19:
		return false
	var preferred := find_action(preferred_summon_position)
	preferred_summon_position = ""
	if preferred.is_empty():
		return false
	# A passive notice from the preceding selection may still be folding
	# away. It must not block an automatic response to the new prompt.
	close_prompt_window()
	act(preferred)
	return pending


func try_automatic_placement() -> bool:
	if pending or snapshot.is_empty() or snapshot.prompt == null:
		return false
	var effect_placement := bool(snapshot.prompt.get("effect_placement", false))
	if not automatic_placement and not effect_placement:
		return false
	var first: Dictionary = {}
	for choice in legal_actions():
		if str(choice.action) != "place" or int(choice.location[0]) != 0:
			continue
		var zone := int(choice.location[1])
		var slot := int(choice.location[2])
		if effect_placement and not automatic_placement and zone != 4:
			continue
		if zone not in [4, 8] or slot > (4 if zone == 4 else 5):
			continue
		if first.is_empty() or int(choice.location[2]) < int(first.location[2]):
			first = choice
	if first.is_empty():
		return false
	close_prompt_window()
	act(first)
	return pending


func attack_mode_pending() -> bool:
	return selected_attacker >= 0 and not find_action("yes").is_empty() and not find_action("no").is_empty()


func refresh_attack_markers() -> void:
	if str(snapshot.phase[0]) != "battle" or snapshot.result != null:
		attack_ready.clear()
		selected_attacker = -1
	elif int(snapshot.turn_player) == 1:
		attack_ready.clear()
		for slot in snapshot.get("attack_slots", []):
			attack_ready[int(slot)] = true
	elif snapshot.prompt != null and int(snapshot.prompt.kind) == 10:
		attack_ready.clear()
		selected_attacker = -1
		for choice in legal_actions():
			if str(choice.action) == "attack":
				attack_ready[int(choice.location[2])] = true
	# Preserve other ready swords during target selection and effect prompts.
	# Only the actual attack event consumes the attacking monster’s marker.


func clear_attack_markers() -> void:
	attack_ready.clear()
	selected_attacker = -1
	attack_clicked_at = -1
	battle_damage_ready_at = -1
	battle_reveal_ready_at = -1
	battle_flip_ready_at = -1
	battle_flip_departure_at = -1
	battle_flip_resolved = false
	hidden_battle_caption = Vector3i(-1, -1, -1)
	last_battle_reveal = Vector2i(-1, -1)
	if field_cursor == "attack":
		clear_field_cursor()
	for seat in range(2):
		for slot in range(7):
			var tile: Control = ui_buttons.get("field:%d:%d" % [seat, slot])
			if tile != null:
				var marker := tile.get_node_or_null("AttackSword") as Control
				if marker != null:
					marker.hide()


func add_attack_marker(tile: Control, seat: int, targeting := false) -> void:
	if tile.get_node_or_null("AttackSword") != null:
		return
	# A snapshot may still contain an attack-ready slot during a departure.
	# Never recreate a field sword over a card whose stats have been hidden.
	var caption := tile.find_child("CardCaption", true, false) as DuelStats
	if caption == null or not caption.visible or caption.modulate.a <= 0.0 or caption.card_id == 0:
		return
	var sword := effects.make_sword()
	sword.name = "AttackSword"
	sword.ready_angle = 0.0 if seat == 0 else PI
	tile.add_child(sword)
	var art := tile.find_child("CardArt", true, false) as Control
	var align := func():
		if not is_instance_valid(sword):
			return
		var center := tile.size * 0.5
		if is_instance_valid(art):
			var card_center := art.get_global_transform_with_canvas() * (art.size * 0.5)
			center = tile.get_global_transform_with_canvas().affine_inverse() * card_center
		sword.size = Vector2(tile.size.x, maxf(0.0, tile.size.y - 16.0))
		sword.position = center - sword.size * 0.5
	tile.resized.connect(align)
	if art != null:
		art.item_rect_changed.connect(align)
	align.call()
	sword.set_targeting(targeting)


func render_menu() -> void:
	deck_view_id = ""
	active_stat_changes.clear()
	duel_cursor.set_active(false)
	disarm_surrender()
	reset_body()
	back_button.hide()
	instructions.text = ""
	if wc2004_deck_library_open:
		render_wc2004_deck_library()
		return
	if wc2004_open:
		render_wc2004_menu()
		return
	var center := CenterContainer.new()
	center.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_child(center)
	var card := panel(center, PANEL, Color("#776142"), 14)
	card.custom_minimum_size.x = 780
	var content := padded_column(card, 34, 28, 17)
	title(content, "Choose your deck", 48)
	label_item(content, "Play a full offline duel against Beatdown AI.", 19, MUTED)
	content.add_child(rule())
	var split := row(content, 16)
	for index in range(2):
		var seat := panel(split, DEEP, BORDER, 8)
		seat.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var section := padded_column(seat, 19, 18, 12)
		label_item(section, "YOUR DECK" if index == 0 else "OPPONENT DECK", 13, GOLD)
		add_menu_deck_selectors(section, index)

	var footer := row(content, 16)
	button_item(footer, "Import Deck (YDKE)", show_ydke_import)
	button_item(footer, "Refresh Decks", func(): send({"command": "menu"}))
	button_item(footer, "Card Artwork", show_artwork_menu)
	button_item(footer, "WC 2004", func():
		wc2004_open = true
		render_menu())
	spacer(footer)
	var launch := button_item(footer, "Start Duel", func():
		selected_card = null
		selected_location = []
		send({"command": "start", "deck": deck_options[deck_indices[0]].id,
			"opponent": deck_options[deck_indices[1]].id, "classic_field_spells": classic_field_spells, "house_rules": house_rules}), true)
	launch.custom_minimum_size = Vector2(172, 48)
	ui_buttons["start"] = launch


func render_wc2004_menu() -> void:
	var center := CenterContainer.new()
	center.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_child(center)
	var card := panel(center, PANEL, Color("#776142"), 14)
	var content := padded_column(card, 28, 22, 14)
	title(content, "World Championship Tournament 2004", 36)
	content.add_child(rule())

	var split := row(content, 16)
	var roster_panel := panel(split, DEEP, BORDER, 8)
	roster_panel.custom_minimum_size.x = 462
	var roster_content := padded_column(roster_panel, 14, 14, 7)
	var header := row(roster_content, 8)
	label_item(header, "DUELIST", 13, GOLD)
	spacer(header)
	label_item(header, "W  /  L  /  D", 13, GOLD).custom_minimum_size.x = 92

	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size.y = 312
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.follow_focus = true
	roster_content.add_child(scroll)
	var roster := column(scroll, 7)
	roster.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var opponents := ButtonGroup.new()
	var buttons := {}
	var level := 0
	for duelist: Dictionary in wc2004_roster:
		if int(duelist.level) != level:
			level = int(duelist.level)
			label_item(roster, "LEVEL %d" % level, 12, MUTED)
		var line := row(roster, 8)
		var accent := Color.html(duelist.color)
		var badge := panel(line, accent.darkened(0.78), accent.darkened(0.38), 6)
		badge.custom_minimum_size.x = 42
		var portrait_path := ProjectSettings.globalize_path("res://assets/wc2004_portraits/%s.png" % duelist.id)
		var portrait := texture_at(portrait_path) if FileAccess.file_exists(portrait_path) else null
		if portrait != null:
			# The Duel Links files place the character to the right of a wide banner.
			var face := AtlasTexture.new()
			var side := minf(portrait.get_width(), portrait.get_height())
			face.atlas = portrait
			face.region = WC2004_PORTRAIT_CROPS.get(duelist.id, Rect2(portrait.get_width() - side, 0, side, side))
			face.filter_clip = true
			var icon := TextureRect.new()
			icon.texture = face
			icon.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
			icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
			badge.add_child(icon)
		else:
			var icon := label_item(badge, duelist.icon, 22, accent)
			icon.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		var selection := button_item(line, "%s  ·  %s" % [duelist.name, duelist.theme],
			func(): wc2004_opponent = duelist.id)
		selection.alignment = HORIZONTAL_ALIGNMENT_LEFT
		selection.clip_text = true
		selection.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		selection.custom_minimum_size.y = 42
		selection.toggle_mode = true
		selection.button_group = opponents
		buttons[duelist.id] = selection
		label_item(line, "%d  /  %d  /  %d" % duelist.record, 15, IVORY).custom_minimum_size.x = 92

	var player_panel := panel(split, DEEP, BORDER, 8)
	player_panel.custom_minimum_size.x = 355
	var player := padded_column(player_panel, 18, 14, 12)
	label_item(player, "YOUR DECK", 13, GOLD)
	add_menu_deck_selectors(player, 0)
	button_item(player, "Game Specific Deck Editor", func():
		wc2004_deck_library_open = true
		render_menu())
	var random_deck := button_item(player, "Generate Random Deck", func():
		send({"command": "wc2004_random_deck"}))
	random_deck.tooltip_text = "45–50 Main Deck cards, balanced Monsters / Spells / Traps; 0–15 Extra Deck cards. Replaces the previous random deck."
	var boosters := button_item(player, "Booster Packs (%d)" % wc2004_rewards, show_wc2004_boosters)
	boosters.tooltip_text = "%d different cards in your Trunk" % wc2004_trunk_size

	var footer := row(content, 12)
	button_item(footer, "Back to Main Menu", func():
		wc2004_open = false
		render_menu())
	spacer(footer)
	var launch := button_item(footer, "Start Duel", func():
		selected_card = null
		selected_location = []
		send({"command": "start", "deck": deck_options[deck_indices[0]].id,
			"wc2004_duelist": wc2004_opponent, "classic_field_spells": classic_field_spells,
			"house_rules": house_rules}), true)
	launch.custom_minimum_size = Vector2(172, 44)
	ui_buttons["start"] = launch
	var refresh_opponents := func(_index: int):
		var deck_id := str(deck_options[deck_indices[0]].id)
		var first := ""
		for duelist: Dictionary in wc2004_roster:
			var selection: Button = buttons[duelist.id]
			var deck_reason := str(duelist.get("blocked_decks", {}).get(deck_id, ""))
			selection.disabled = not duelist.available or not deck_reason.is_empty()
			selection.tooltip_text = str(duelist.get("locked_reason", "")) if deck_reason.is_empty() else deck_reason
			if first.is_empty() and not selection.disabled:
				first = duelist.id
		if not buttons.has(wc2004_opponent) or buttons[wc2004_opponent].disabled:
			wc2004_opponent = first
		if buttons.has(wc2004_opponent):
			buttons[wc2004_opponent].set_pressed_no_signal(true)
		launch.disabled = wc2004_opponent.is_empty()
	refresh_opponents.call(0)
	ui_buttons["folder:0"].item_selected.connect(refresh_opponents)
	ui_buttons["deck:0"].item_selected.connect(refresh_opponents)
	if buttons.has(wc2004_opponent):
		scroll.ensure_control_visible.call_deferred(buttons[wc2004_opponent])


func show_wc2004_dialog(heading: String, message: String) -> void:
	var dialog := AcceptDialog.new()
	dialog.title = heading
	dialog.dialog_text = message
	add_child(dialog)
	dialog.confirmed.connect(dialog.queue_free)
	dialog.canceled.connect(dialog.queue_free)
	dialog.popup_centered()


func render_wc2004_deck_library() -> void:
	var center := CenterContainer.new()
	center.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_child(center)
	var card := panel(center, PANEL, Color("#776142"), 14)
	var content := padded_column(card, 28, 22, 14)
	title(content, "WC 2004 Decks", 36)
	label_item(content, "%d different cards in your Trunk" % wc2004_trunk_size, 15, MUTED)
	content.add_child(rule())
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(570, 290)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.follow_focus = true
	content.add_child(scroll)
	var decks := column(scroll, 8)
	decks.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for index in range(deck_options.size()):
		var deck: Dictionary = deck_options[index]
		if not deck.get("wc2004_trunk", false):
			continue
		var line := row(decks, 12)
		var deck_label := label_item(line, str(deck.name), 15, IVORY)
		deck_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		deck_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		label_item(line, deck_count_text(deck), 14, MUTED)
		button_item(line, "Edit", request_deck_view.bind(str(deck.id)))
		button_item(line, "Use Deck", func():
			deck_indices[0] = index
			deck_folders[0] = deck_folder(deck)
			wc2004_deck_library_open = false
			save_settings()
			render_menu())
	if decks.get_child_count() == 0:
		label_item(decks, "No saved Trunk decks yet.", 16, MUTED)
	var footer := row(content, 12)
	button_item(footer, "Back to WC 2004", func():
		wc2004_deck_library_open = false
		render_menu())
	spacer(footer)
	var random_deck := button_item(footer, "Generate Random Deck", generate_trunk_deck.bind(false))
	random_deck.tooltip_text = "Build from your Trunk and replace the previous Random Trunk Deck."
	button_item(footer, "New Deck", request_deck_view.bind(""), true)


func generate_trunk_deck(stay_editor: bool) -> void:
	send({"command": "wc2004_random_deck", "wc2004_trunk": true, "stay_editor": stay_editor})


func show_wc2004_prizes(cards: Array) -> void:
	var dialog := AcceptDialog.new()
	dialog.title = "Cards added to your Trunk"
	add_child(dialog)
	var gallery := HBoxContainer.new()
	gallery.add_theme_constant_override("separation", 12)
	dialog.add_child(gallery)
	for card: Dictionary in cards:
		var tile := column(gallery, 6)
		var face := TextureRect.new()
		face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		face.custom_minimum_size = Vector2(124, 180)
		var art := card_texture(card)
		face.texture = art if art != null else card_back
		face.tooltip_text = str(card.name)
		tile.add_child(face)
		var caption := label_item(tile, str(card.name), 14, IVORY)
		caption.custom_minimum_size = Vector2(124, 0)
		caption.size.x = 124
		caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	dialog.confirmed.connect(dialog.queue_free)
	dialog.canceled.connect(dialog.queue_free)
	dialog.popup_centered()


func show_wc2004_boosters() -> void:
	var dialog := AcceptDialog.new()
	dialog.title = "WC 2004 Booster Packs"
	dialog.ok_button_text = "Close"
	add_child(dialog)
	var details := VBoxContainer.new()
	details.add_theme_constant_override("separation", 8)
	dialog.add_child(details)
	label_item(details, "%d different cards in your Trunk  ·  %d packs to open" % [wc2004_trunk_size, wc2004_rewards], 15, IVORY)
	for pack: Dictionary in wc2004_boosters:
		var item := button_item(details, "%s  ·  %d/%d" % [pack.name, pack.owned, pack.total], func():
			dialog.queue_free()
			send({"command": "wc2004_open_booster", "pack": pack.id}))
		item.disabled = wc2004_rewards == 0 or not str(pack.unlock).is_empty()
		item.tooltip_text = str(pack.unlock) if not str(pack.unlock).is_empty() else "Win a WC 2004 duel to earn a pack."
	dialog.confirmed.connect(dialog.queue_free)
	dialog.canceled.connect(dialog.queue_free)
	dialog.popup_centered(Vector2i(415, 355))


func deck_folder(deck: Dictionary) -> String:
	return "/".join(deck.get("folder", []))


func add_menu_deck_selectors(section: VBoxContainer, seat: int) -> void:
	var groups := {}
	for index in range(deck_options.size()):
		var deck: Dictionary = deck_options[index]
		if seat == 1 and not bool(deck.opponent_allowed):
			continue
		if deck.get("wc2004_trunk", false) and not wc2004_open:
			continue
		var folder := deck_folder(deck)
		if not groups.has(folder):
			groups[folder] = []
		groups[folder].append(index)
	var folders := groups.keys()
	folders.sort()
	if not groups.has(deck_folders[seat]):
		var previous_folder := deck_folder(deck_options[deck_indices[seat]])
		deck_folders[seat] = previous_folder if groups.has(previous_folder) else folders[0]

	var selectors := GridContainer.new()
	selectors.columns = 2
	selectors.add_theme_constant_override("h_separation", 12)
	selectors.add_theme_constant_override("v_separation", 8)
	section.add_child(selectors)
	var folder_picker := add_deck_menu_picker(selectors, "Folder")
	var deck_picker := add_deck_menu_picker(selectors, "Deck")
	ui_buttons["folder:%d" % seat] = folder_picker
	ui_buttons["deck:%d" % seat] = deck_picker
	for folder: String in folders:
		var label := "Decks root" if folder.is_empty() else folder.replace("/", " / ")
		folder_picker.add_item(label)

	var summary := label_item(section, "", 16, IVORY)
	summary.custom_minimum_size = Vector2(285, 47)
	# Give the label its minimum width before it measures wrapped text on a rebuild.
	summary.size.x = summary.custom_minimum_size.x
	summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var count_label := label_item(section, "", 14, MUTED)
	var show_deck := func(deck_index: int):
		var deck: Dictionary = deck_options[deck_index]
		deck_indices[seat] = deck_index
		deck_picker.tooltip_text = str(deck.name)
		summary.text = str(deck.description)
		count_label.text = deck_count_text(deck)
	var show_folder := func(folder_index: int):
		deck_folders[seat] = folders[folder_index]
		folder_picker.tooltip_text = folder_picker.get_item_text(folder_index)
		var indices: Array = groups[deck_folders[seat]]
		deck_picker.clear()
		for deck_index: int in indices:
			deck_picker.add_item(str(deck_options[deck_index].name), deck_index)
		var current := maxi(0, indices.find(deck_indices[seat]))
		deck_picker.select(current)
		show_deck.call(indices[current])

	folder_picker.select(folders.find(deck_folders[seat]))
	show_folder.call(folder_picker.selected)
	folder_picker.item_selected.connect(func(folder_index: int):
		show_folder.call(folder_index)
		save_settings())
	deck_picker.item_selected.connect(func(item: int): show_deck.call(deck_picker.get_item_id(item)))
	button_item(section, "Deck Editor", func(): request_deck_view(str(deck_options[deck_indices[seat]].id)))


func add_deck_menu_picker(parent: Control, caption: String) -> OptionButton:
	label_item(parent, caption, 15, MUTED)
	var picker := OptionButton.new()
	style_button(picker)
	picker.fit_to_longest_item = false
	picker.clip_text = true
	picker.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	picker.custom_minimum_size = Vector2(220, 42)
	parent.add_child(picker)
	return picker


func request_deck_view(id: String) -> void:
	if not pending and snapshot.is_empty():
		send({"command": "deck_view", "id": id})


func construction_face(card: Dictionary) -> Texture2D:
	# The catalogue can visit thousands of cards. Let the editor own those textures.
	var path := str(card.get("image", ""))
	var shared := images.has(path)
	var texture := card_texture(card)
	if not shared:
		images.erase(path)
	return texture


func render_deck_view(data: Dictionary) -> void:
	reset_body()
	deck_view_id = str(data.id) if not str(data.id).is_empty() else "new_trunk_deck"
	duel_cursor.set_active(true)
	menu_header.hide()
	padding(screen_margins, 0, 0)
	construction = DeckConstruction.new()
	body.add_child(construction)
	construction.is_artwork_rejected = card_image_fetcher.is_rejected
	construction.toggle_artwork = card_image_fetcher.toggle_rejection
	construction.setup(data, duel_art, card_back, construction_face)
	construction.add_catalogue_controls(func(button: Button): style_button(button, false, true))
	var trunk_editor := bool(data.get("wc2004_trunk", false))
	var editable_decks := range(deck_options.size()).filter(func(index):
		return bool(deck_options[index].get("wc2004_trunk", false)) == trunk_editor)
	fill_deck_popup(construction.deck_picker.get_popup(), editable_decks, 0, func(index):
		construction.confirm_replacement(request_deck_view.bind(str(deck_options[index].id))))
	construction.closed.connect(render_menu)
	construction.random_deck_requested.connect(generate_trunk_deck.bind(true))
	construction.import_requested.connect(show_ydke_import.bind(trunk_editor))
	construction.save_requested.connect(func(deck_name, link):
		send({"command": "import_ydke", "name": deck_name, "ydke": link, "wc2004_trunk": trunk_editor}))
	construction.overwrite_requested.connect(func(deck_id, link, stay_editor):
		send({"command": "save_deck", "id": deck_id, "ydke": link, "stay_editor": stay_editor}))
	construction.page_requested.connect(connection.send)
	construction.request_page()


func deck_count_text(deck: Dictionary) -> String:
	var main := int(deck.get("main_count", 40))
	var extra := int(deck.get("extra_count", 0))
	return "%d Main / %d Extra" % [main, extra] if extra > 0 else "%d cards" % main


func fill_deck_popup(popup: PopupMenu, indices: Array, depth: int, choose: Callable) -> void:
	# Native submenus keep ancestor menus open during navigation.
	popup.id_pressed.connect(choose)
	var groups: Dictionary = {}
	var leaves: Array = []
	for deck_index in indices:
		var deck: Dictionary = deck_options[int(deck_index)]
		var folders: Array = deck.get("folder", [])
		if depth >= folders.size():
			leaves.append(deck_index)
		else:
			var folder := str(folders[depth])
			if not groups.has(folder):
				groups[folder] = []
			groups[folder].append(deck_index)
	var folder_names := groups.keys()
	folder_names.sort()
	var group_index := 0
	for folder in folder_names:
		var submenu := PopupMenu.new()
		submenu.name = "DeckFolder%d" % group_index
		group_index += 1
		popup.add_child(submenu)
		fill_deck_popup(submenu, groups[folder], depth + 1, choose)
		popup.add_submenu_item(str(folder), str(submenu.name), 100000+group_index)
	if not folder_names.is_empty() and not leaves.is_empty():
		popup.add_separator()
	for deck_index in leaves:
		var deck: Dictionary = deck_options[int(deck_index)]
		var label := str(deck.name)
		var folders: Array = deck.get("folder", [])
		if not folders.is_empty():
			label = label.trim_prefix(str(folders.back()) + " • ")
		popup.add_item(label, int(deck_index))


func show_artwork_menu() -> void:
	if pending or not snapshot.is_empty():
		return
	if is_instance_valid(artwork_dialog):
		artwork_dialog.grab_focus()
		return
	var dialog := Window.new()
	artwork_dialog = dialog
	dialog.title = "Card Artwork"
	dialog.transient = true
	dialog.exclusive = true
	dialog.min_size = Vector2i(640, 450)
	add_child(dialog)
	dialog.close_requested.connect(func():
		artwork_dialog = null
		dialog.queue_free())
	var margin := MarginContainer.new()
	dialog.add_child(margin)
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	padding(margin, 14, 14)
	var content := column(margin, 10)
	title(content, "Choose card artwork", 24)
	var split := row(content, 14)
	split.size_flags_vertical = Control.SIZE_EXPAND_FILL
	var left := column(split, 8)
	left.custom_minimum_size.x = 280
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	artwork_filter = LineEdit.new()
	artwork_filter.placeholder_text = "Search card name..."
	left.add_child(artwork_filter)
	artwork_filter.text_changed.connect(func(_value: String): filter_artwork_list())
	artwork_list = ItemList.new()
	artwork_list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	left.add_child(artwork_list)
	artwork_list.item_selected.connect(select_artwork_card)
	var right := column(split, 8)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	artwork_choices = OptionButton.new()
	style_button(artwork_choices)
	artwork_choices.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.add_child(artwork_choices)
	artwork_choices.item_selected.connect(func(_index: int): preview_artwork())
	artwork_preview = TextureRect.new()
	artwork_preview.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	artwork_preview.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	artwork_preview.size_flags_vertical = Control.SIZE_EXPAND_FILL
	artwork_preview.custom_minimum_size = Vector2(220, 280)
	right.add_child(artwork_preview)
	var buttons := row(right, 8)
	button_item(buttons, "Previous", func(): step_artwork(-1))
	button_item(buttons, "Next", func(): step_artwork(1))
	artwork_save = button_item(right, "Use this artwork", save_artwork_choice, true)
	artwork_save.disabled = true
	artwork_status = label_item(content, "Finding available artwork...", 14, IVORY)
	artwork_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var footer := row(content, 8)
	button_item(footer, "Open HD Image Folder", open_hd_image_folder)
	button_item(footer, "Close", func(): dialog.close_requested.emit())
	artwork_entries.clear()
	artwork_current = -1
	dialog.popup_centered(Vector2i(790, 650))
	send({"command": "artwork_catalog"})


func open_hd_image_folder() -> void:
	var folder := ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir().path_join("card_images")
	if DirAccess.make_dir_recursive_absolute(folder) != OK or OS.shell_open(folder) != OK:
		artwork_status.text = "Could not open the HD image folder."
		return
	artwork_status.text = "Add full card images named by passcode, then reopen Card Artwork."


func receive_artwork(message: Dictionary) -> void:
	if not is_instance_valid(artwork_dialog):
		return
	match str(message.type):
		"artwork_catalog":
			artwork_entries = message.entries
			filter_artwork_list()
		"artwork_saved":
			var entry = message.get("entry")
			if entry is Dictionary:
				for index in range(artwork_entries.size()):
					if artwork_entries[index].key == entry.key:
						artwork_entries[index] = entry
						break
			artwork_status.text = "Saved. The selected artwork will be used in every subsequent duel."
			artwork_save.disabled = false
		"artwork_error":
			artwork_status.text = str(message.get("message", "Could not load artwork."))
			artwork_save.disabled = artwork_current < 0


func filter_artwork_list() -> void:
	if not is_instance_valid(artwork_list):
		return
	var query := artwork_filter.text.strip_edges().to_lower()
	var previous := artwork_current
	artwork_list.clear()
	artwork_visible_entries.clear()
	var keep := -1
	for index in range(artwork_entries.size()):
		var entry: Dictionary = artwork_entries[index]
		if not query.is_empty() and not str(entry.name).to_lower().contains(query):
			continue
		if index == previous:
			keep = artwork_visible_entries.size()
		artwork_visible_entries.append(index)
		artwork_list.add_item(str(entry.name))
	artwork_status.text = "%d matching cards" % artwork_visible_entries.size()
	if artwork_visible_entries.is_empty():
		artwork_current = -1
		artwork_choices.clear()
		artwork_preview.texture = null
		artwork_save.disabled = true
		return
	var index := maxi(0, keep)
	artwork_list.select(index)
	select_artwork_card(index)


func select_artwork_card(index: int) -> void:
	if index < 0 or index >= artwork_visible_entries.size():
		return
	artwork_current = artwork_visible_entries[index]
	var entry: Dictionary = artwork_entries[artwork_current]
	artwork_choices.clear()
	artwork_choices.add_item("Automatic (prefer HD import)")
	artwork_choices.set_item_metadata(0, {"id": "", "image": entry.default_image})
	var selected := 0
	for variant in entry.variants:
		artwork_choices.add_item(str(variant.label))
		var item := artwork_choices.item_count - 1
		artwork_choices.set_item_metadata(item, variant)
		if variant.id == entry.selected:
			selected = item
	artwork_choices.select(selected)
	preview_artwork()


func preview_artwork() -> void:
	if artwork_current < 0 or artwork_choices.selected < 0:
		return
	var entry: Dictionary = artwork_entries[artwork_current]
	var option: Dictionary = artwork_choices.get_item_metadata(artwork_choices.selected)
	artwork_preview.texture = card_texture({"id": entry.code, "image": option.image,
		"artwork_selected": not str(option.id).is_empty()}, false)
	artwork_save.disabled = pending
	artwork_status.text = "%s — %d available images%s" % [entry.name, entry.variants.size(),
		" (currently saved)" if option.id == entry.selected else ""]


func step_artwork(direction: int) -> void:
	if artwork_choices.item_count == 0:
		return
	artwork_choices.select(posmod(artwork_choices.selected + direction, artwork_choices.item_count))
	preview_artwork()


func save_artwork_choice() -> void:
	if pending or artwork_current < 0 or artwork_choices.selected < 0:
		return
	var entry: Dictionary = artwork_entries[artwork_current]
	var option: Dictionary = artwork_choices.get_item_metadata(artwork_choices.selected)
	artwork_save.disabled = true
	send({"command": "artwork_select", "key": entry.key, "variant": option.id})


func show_ydke_import(trunk_editor := false) -> void:
	if pending:
		return
	var dialog := ConfirmationDialog.new()
	dialog.title = "Import Deck (YDKE)"
	dialog.ok_button_text = "Import"
	var fields := VBoxContainer.new()
	fields.custom_minimum_size = Vector2(620, 230)
	dialog.add_child(fields)
	label_item(fields, "Deck name", 15, IVORY)
	var deck_name := LineEdit.new()
	deck_name.placeholder_text = "My deck"
	deck_name.max_length = 64
	fields.add_child(deck_name)
	label_item(fields, "Paste your ydke:// link", 15, IVORY)
	var code := TextEdit.new()
	code.custom_minimum_size.y = 145
	code.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	fields.add_child(code)
	add_child(dialog)
	dialog.confirmed.connect(func():
		send({"command": "import_ydke", "name": deck_name.text, "ydke": code.text, "wc2004_trunk": trunk_editor})
		dialog.queue_free())
	dialog.canceled.connect(dialog.queue_free)
	dialog.popup_centered(Vector2i(660, 300))
	deck_name.grab_focus()


func render_duel() -> void:
	var tribute_picks: Array = snapshot.prompt.get("tribute_materials", []) if snapshot.prompt != null else []
	reset_body(not tribute_picks.is_empty(), snapshot.result == null)
	duel_cursor.set_active(snapshot.result == null)
	if bool(snapshot.debug_mode) or snapshot.result != null:
		disarm_surrender()
	menu_header.hide()
	padding(screen_margins, 0, 0)
	displayed_lp = [int(snapshot.lp[0]), int(snapshot.lp[1])]
	displayed_decks = [int(snapshot.deck_counts[0]), int(snapshot.deck_counts[1])]
	displayed_extra = [int(snapshot.extra_counts[0]), int(snapshot.extra_counts[1])]
	displayed_grave_cards = snapshot.grave.duplicate(true)
	displayed_banished_cards = snapshot.banished.map(func(cards): return cards.map(func(entry): return entry.card))
	back_button.show()
	var layout := row(body, 0)
	layout.size_flags_vertical = Control.SIZE_EXPAND_FILL
	var field_column := Control.new()
	field_column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	layout.add_child(field_column)
	add_board(field_column)
	restore_stat_presentation()
	var opposing_scroller := ScrollContainer.new()
	opposing_scroller.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	opposing_scroller.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	opposing_scroller.z_index = 1
	board_surface.add_child(opposing_scroller)
	anchor_to_field(opposing_scroller, OPPONENT_HAND_AREA)
	opposing_scroller.offset_top = -HAND_CARD_SIZE.y
	opposing_scroller.offset_bottom = HAND_HOVER_GUTTER
	opposing_hand_strip = Control.new()
	opposing_scroller.add_child(opposing_hand_strip)
	opposing_hand_strip.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	opposing_hand_strip.size_flags_vertical = Control.SIZE_EXPAND_FILL
	opposing_scroller.resized.connect(layout_hand.bind(opposing_hand_strip, 1))
	opposing_hand_strip.resized.connect(layout_hand.bind(opposing_hand_strip, 1))
	for index in range(int(snapshot.opposing_hand)):
		add_opposing_hand_card(index, true, snapshot.get("revealed_opposing_hand", {}).get(str(index)))
	var scroller := ScrollContainer.new()
	scroller.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroller.z_index = 1
	board_surface.add_child(scroller)
	anchor_to_field(scroller, PLAYER_HAND_AREA)
	scroller.offset_top = -HAND_HOVER_GUTTER
	hand_strip = Control.new()
	scroller.add_child(hand_strip)
	hand_strip.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hand_strip.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroller.resized.connect(layout_hand.bind(hand_strip, 0))
	hand_strip.resized.connect(layout_hand.bind(hand_strip, 0))
	for index in range(snapshot.hand.size()):
		add_hand_card(snapshot.hand[index], index)
	restore_self_equip_preview()

	var sidebar := Panel.new()
	sidebar.add_theme_stylebox_override("panel", box(Color("#0b1116"), Color.TRANSPARENT, 0, 0))
	sidebar.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sidebar.name = "InspectorSidebar"
	layout.add_child(sidebar)
	inspector.reparent(sidebar, false)
	inspector.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	inspector.show()
	for seat in range(2):
		lp_meters[seat] = inspector.meters[seat]
		effects.update_meter(displayed_lp[seat], lp_meters[seat])
	update_inspector()
	debug_button.show()
	chain_button.show()
	pause_button.show()
	ai_log_button.show()
	refresh_chain_button()
	refresh_debug_button()
	for slot in reserved_button_slots:
		slot.show()
	# Keep the same arena rectangle while fitting the inspector and sockets into the left lane.
	sidebar.custom_minimum_size.x = maxf(292.0, control_buttons.get_combined_minimum_size().x + 34.0) + DuelPhaseRail.RAIL_WIDTH
	var fit_inspector := func(): inspector.fit_field_width(board_surface.size.x / FIELD_REGION.size.x)
	board_surface.resized.connect(fit_inspector)
	fit_inspector.call()
	dock_duel_controls(field_column)
	for button in house_rule_buttons.values():
		button.show()
	refresh_house_rule_buttons()
	outside_card_button.show()
	outside_card_button.disabled = find_action("add_random_spell_trap").is_empty()
	card_picker_button.show()
	card_picker_button.disabled = outside_card_button.disabled
	duel_details.reparent(board_surface, false)
	anchor_to_field(duel_details, Rect2(90, 12, 390, 46))
	add_phase_sidebar(inspector.surface)
	if is_instance_valid(phase_rail):
		phase_rail.process_mode = Node.PROCESS_MODE_PAUSABLE
	layout.move_child(field_column, layout.get_child_count() - 1)
	update_actions()
	refresh_pile_list()
	if snapshot.result != null:
		show_result()


func add_hand_card(card: Dictionary, index: int, reflow_existing := true) -> void:
	var location := [0, 2, index]
	var tile := card_tile(hand_strip, card, false, "", HAND_CARD_SIZE,
		location, choose_location.bind(location, card))
	var slot := mini(index, hand_strip.get_child_count() - 1)
	hand_strip.move_child(tile, slot)
	layout_hand(hand_strip, 0, -1 if reflow_existing else slot)


func add_opposing_hand_card(index: int, reflow_existing := true, card = null) -> void:
	var location := [1, 2, index]
	var selectable := not offered_at(location).is_empty() or group_slot_available(location)
	var click := choose_location.bind(location, card) if selectable else Callable()
	var tile := card_tile(opposing_hand_strip, card, card == null, "", HAND_CARD_SIZE, location, click)
	var slot := mini(index, opposing_hand_strip.get_child_count() - 1)
	opposing_hand_strip.move_child(tile, slot)
	layout_hand(opposing_hand_strip, 1, -1 if reflow_existing else slot)


func dock_duel_controls(field_column: Control) -> void:
	control_buttons.reparent(field_column, false)
	control_buttons.columns = 1
	for button in [back_button, options_button, debug_button, chain_button, pause_button, ai_log_button, outside_card_button, card_picker_button] + house_rule_buttons.values():
		style_button(button, false, true)
	for slot in reserved_button_slots:
		slot.custom_minimum_size.x = 0.0
	var fit := func():
		var edge := field_column.size.x * FIELD_WIDTH_RATIO
		var width := maxf(1.0, field_column.size.x - edge - DUEL_DOCK_MARGIN * 2.0)
		control_buttons.position = Vector2(edge + DUEL_DOCK_MARGIN, 12.0)
		for button: Button in [back_button, options_button, debug_button, chain_button, pause_button, ai_log_button, outside_card_button, card_picker_button] + house_rule_buttons.values():
			var label: String = button.text.replace("\n", " ")
			if button == chain_button:
				label = "Chain: Normal"
			var font := button.get_theme_font("font")
			var longest := 1.0
			for word in label.split(" "):
				longest = maxf(longest, font.get_string_size(word, HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x)
			var font_size := clampi(floori(12.0 * (width - 8.0) / longest), 8, 12)
			button.add_theme_font_size_override("font_size", font_size)
			var text_width := font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
			if button == chain_button:
				refresh_chain_button()
			else:
				button.text = label if text_width + 8.0 <= width else label.replace(" ", "\n")
		control_buttons.size.x = width
	field_column.resized.connect(fit)
	fit.call()


func add_board(parent: Control) -> void:
	board_surface = TextureRect.new()
	board_surface.name = "DuelField"
	board_surface.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	var code := int(snapshot.get("field_scene", 0))
	if displayed_field_code != code:
		var scene_texture := field_texture(code, false, true)
		displayed_field = scene_texture if scene_texture != null else board_texture
		displayed_field_code = code
	board_surface.texture = displayed_field
	board_surface.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(board_surface)
	board_surface.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	board_surface.set_anchor_and_offset(SIDE_RIGHT, FIELD_WIDTH_RATIO, 0)
	if board_texture == null:
		var stone := ColorRect.new()
		stone.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var stone_material := ShaderMaterial.new()
		stone_material.shader = StoneField
		stone.material = stone_material
		board_surface.add_child(stone)
		stone.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	make_spell_trap_row(board_surface, 1)
	make_field_row(board_surface, 1)
	make_field_row(board_surface, 0)
	make_spell_trap_row(board_surface, 0)
	var opponent_field := Control.new()
	board_surface.add_child(opponent_field)
	add_field_spell_zone(opponent_field, 1, Rect2(505, 203, 54, 84))
	var player_field := Control.new()
	board_surface.add_child(player_field)
	add_field_spell_zone(player_field, 0, Rect2(31, 324, 54, 84))
	connect_backrow_artwork()
	connect_card_links()
	pile_side(board_surface, 1, "deck", Rect2(31, 101, 54, 96))
	pile_side(board_surface, 1, "grave", Rect2(31, 200, 54, 96))
	pile_side(board_surface, 1, "extra", Rect2(505, 101, 54, 96))
	pile_side(board_surface, 0, "extra", Rect2(31, 420, 54, 96))
	pile_side(board_surface, 0, "grave", Rect2(505, 316, 54, 96))
	pile_side(board_surface, 0, "deck", Rect2(505, 420, 54, 96))
	for seat in range(2):
		add_banish_marker(seat, int(snapshot.get("banished_counts", [0, 0])[seat]))


func add_banish_marker(seat: int, count: int) -> void:
	var marker := TextureButton.new()
	marker.name = "BanishMarker%d" % seat
	marker.ignore_texture_size = true
	marker.stretch_mode = TextureButton.STRETCH_SCALE
	var stem := "card/jyogai_ji" if seat == 0 else "card/jyogai_ai"
	marker.texture_normal = duel_art.bitmap(stem + "1")
	marker.texture_pressed = duel_art.bitmap(stem + "3")
	marker.mouse_entered.connect(func(): marker.self_modulate = Color(1.28, 1.28, 1.28))
	marker.mouse_exited.connect(func(): marker.self_modulate = Color.WHITE)
	marker.pressed.connect(show_banished_cards.bind(seat))
	board_surface.add_child(marker)
	anchor_to_field(marker, Rect2(BANISH_CENTERS[seat] - BANISH_MARKER_SIZE * 0.5, BANISH_MARKER_SIZE))
	var meter := DuelPileCount.new()
	meter.name = "PileCount"
	marker.add_child(meter)
	meter.setup(duel_art, count, true)
	meter.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	banish_markers[seat] = marker
	set_banish_count(seat, count)


func add_field_spell_zone(zone: Control, seat: int, area: Rect2) -> void:
	anchor_to_field(zone, area)
	var tile := add_spell_tile(zone, seat, 5)
	tile.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var art := tile.find_child("CardArt", true, false) as TextureRect
	if art != null:
		art.set_meta("WellOffset", SIDE_WELL_CENTERS.field[seat] - area.get_center())


func anchor_to_field(control: Control, area: Rect2) -> void:
	var start := (area.position - FIELD_REGION.position) / FIELD_REGION.size
	var finish := (area.end - FIELD_REGION.position) / FIELD_REGION.size
	control.set_anchor_and_offset(SIDE_RIGHT, finish.x, 0)
	control.set_anchor_and_offset(SIDE_BOTTOM, finish.y, 0)
	control.set_anchor_and_offset(SIDE_LEFT, start.x, 0)
	control.set_anchor_and_offset(SIDE_TOP, start.y, 0)


func add_phase_sidebar(parent: Control) -> void:
	phase_rail = DuelPhaseRail.new()
	phase_rail.setup(duel_art, effects.playback_scale)
	parent.add_child(phase_rail)
	for phase in PHASE_LABELS:
		var action := str(PHASE_COMMANDS.get(phase, ""))
		var option := {} if action.is_empty() else find_action(action)
		var chip := phase_rail.add_phase(phase, str(ACTIONS.get(action, PHASE_LABELS[phase])),
			act.bind(option), not option.is_empty())
		if not action.is_empty():
			ui_buttons["phase:" + action] = chip
	phase_rail.set_phase(str(snapshot.phase[0]), int(snapshot.turn_player))


func disable_phase_choices() -> void:
	for action in PHASE_ACTIONS:
		var button: Button = ui_buttons.get("phase:" + action)
		if button != null:
			button.disabled = true


func zone_lane(parent: Control, y: float) -> HBoxContainer:
	var zone := row(parent, 0)
	anchor_to_field(zone, Rect2(98, y, 394, 100))
	return zone


func make_spell_trap_row(parent: Control, seat: int) -> void:
	var zone := zone_lane(parent, 410 if seat == 0 else 88)
	zone.name = "SpellTrapZones%d" % seat
	for slot in range(5) if seat == 0 else range(4, -1, -1):
		add_spell_tile(zone, seat, slot).size_flags_horizontal = Control.SIZE_EXPAND_FILL


func add_spell_tile(parent: Control, seat: int, slot: int) -> Button:
	var spell: Dictionary = {}
	for candidate in snapshot.spells[seat]:
		if int(candidate.slot) == slot:
			spell = candidate
			break
	var location := [seat, 8, slot]
	var card = spell.get("card")
	var facedown := not spell.is_empty() and not bool(spell.face_up)
	var tile := card_tile(parent, card, facedown, "", Vector2.ZERO, location, choose_location.bind(location, card))
	if not facedown and int(spell.get("race_mask", 0)) != 0:
		var race_art := tile.find_child("CardArt", true, false) as TextureRect
		if race_art != null:
			show_race_badge(race_art, int(spell.race_mask), seat)
	var elapsed := int(spell.get("elapsed_turns", 0))
	if elapsed > 0 and not facedown and card != null and int(card.id) in [SWORDS_OF_REVEALING_LIGHT, 40240595]:
		var art := tile.find_child("CardArt", true, false) as TextureRect
		if art != null:
			swords_timer(art, seat, elapsed)
	ui_buttons["spell:%d:%d" % [seat, slot]] = tile
	return tile


func show_race_badge(card: TextureRect, mask: int, seat: int = 0) -> void:
	var frame := card.get_parent() as Control
	var previous := frame.get_node_or_null("AnnouncedRace")
	if previous != null:
		frame.remove_child(previous)
		previous.queue_free()
	var badge := TextureRect.new()
	badge.name = "AnnouncedRace"
	badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	badge.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	badge.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	badge.z_index = 2
	badge.texture = duel_art.race_icon(mask)
	if badge.texture == null:
		badge.free()
		return
	frame.add_child(badge)
	# Keep the icon upright even when the underlying monster is in defense.
	# Anchor to the displayed card bounds rather than its rotated local axes.
	var fit := func():
		if not is_instance_valid(badge) or not is_instance_valid(card):
			return
		var extent := card.size.x * 0.30
		var bounds := Rect2()
		var transform := card.get_transform()
		for corner: Vector2 in [Vector2.ZERO, Vector2(card.size.x, 0), card.size, Vector2(0, card.size.y)]:
			var point: Vector2 = transform * corner
			if corner == Vector2.ZERO:
				bounds = Rect2(point, Vector2.ZERO)
			else:
				bounds = bounds.expand(point)
		badge.size = Vector2.ONE * extent
		badge.position = bounds.position - Vector2(extent * 0.35, extent * 0.45) if seat == 0 else bounds.end - Vector2(extent * 0.65, extent * 0.55)
	card.item_rect_changed.connect(fit)
	fit.call()


func swords_timer(card: TextureRect, seat: int, elapsed: int) -> DuelTurnTimer:
	var frame := card.get_parent()
	var timer := frame.get_node_or_null("SwordsTimer") as DuelTurnTimer
	if timer == null:
		timer = DuelTurnTimer.new()
		timer.name = "SwordsTimer"
		frame.add_child(timer)
		timer.setup(duel_art, card, seat, elapsed)
	return timer


func start_swords_tick(event: Dictionary) -> DuelTurnTimer:
	var seat := int(event.player)
	var art := effect_target_art([seat, 8, int(event.slot)])
	if art == null:
		return null
	var elapsed := int(event.elapsed_turns)
	var timer := swords_timer(art, seat, elapsed)
	timer.tick(elapsed, effects.playback_scale)
	return timer


func make_field_row(parent: Control, seat: int) -> void:
	var zone := zone_lane(parent, 308 if seat == 0 else 190)
	for slot in range(5) if seat == 0 else range(4, -1, -1):
		var monster: Dictionary = {}
		for candidate in snapshot.board[seat]:
			if int(candidate.slot) == slot:
				monster = candidate
				break
		var location := [seat, 4, slot]
		var card = monster.get("card")
		var facedown: bool = not monster.is_empty() and not bool(monster.face_up)
		var stance := "" if monster.is_empty() else ("ATK" if bool(monster.attack) else "DEF")
		var tile := card_tile(zone, card, facedown, stance, Vector2.ZERO,
			location, choose_location.bind(location, card))
		tile.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		ui_buttons["field:%d:%d" % [seat, slot]] = tile


func connect_backrow_artwork() -> void:
	for seat in range(2):
		for slot in range(6):
			var tile: Control = ui_buttons["spell:%d:%d" % [seat, slot]]
			var artwork := tile.find_child("CardArt", true, false) as TextureRect
			if artwork != null:
				var reference_slot := 0 if slot == 5 else slot
				var monster: Control = ui_buttons["field:%d:%d" % [seat, reference_slot]]
				artwork.set_meta("SizeReference", weakref(monster))
				monster.resized.connect(func(): fit_card_picture(artwork))
				fit_card_picture(artwork)


func connect_card_links() -> void:
	var links := {}
	for link in snapshot.get("card_links", []):
		for index in range(2):
			var location: Array = link[index]
			var stem := "field" if int(location[1]) == 4 else "spell"
			var tile: Button = ui_buttons.get("%s:%d:%d" % [stem, int(location[0]), int(location[2])])
			if tile != null:
				if not links.has(tile):
					links[tile] = []
				links[tile].append({"location": link[1 - index], "kind": str(link[2]) if link.size() > 2 else "equip"})
	for tile in links:
		tile.mouse_entered.connect(hover_linked_cards.bind(links[tile]))
		tile.mouse_exited.connect(effects.hide_equip_halos)


func pile_side(parent: Control, seat: int, kind: String, area: Rect2) -> void:
	var lane := column(parent, 1)
	anchor_to_field(lane, area)

	var is_deck := kind == "deck"
	var is_grave := kind == "grave"
	var is_extra := kind == "extra"
	var grave: Array = snapshot.grave[seat]
	var extra: Array = snapshot.get("extra", [[], []])[seat] if is_extra else []
	var count := grave.size() if is_grave else int(snapshot["%s_counts" % kind][seat])
	var pile := Button.new()
	clear_board_button_styles(pile)
	pile.custom_minimum_size.y = 32
	pile.size_flags_vertical = Control.SIZE_EXPAND_FILL
	var debug_deck := is_deck and seat == 0 and not find_action("debug_deck").is_empty()
	lane.add_child(pile)
	if is_grave:
		pile.pressed.connect(show_grave.bind(seat))
	elif is_deck and seat == 0:
		pile.pressed.connect(click_player_deck)
	elif is_extra:
		pile.pressed.connect(show_extra_deck.bind(seat))
	if is_deck:
		pile.disabled = seat == 1 or snapshot.result != null or (bool(snapshot.debug_mode) and not debug_deck and deck_summon_choices().is_empty())
	else:
		pile.disabled = extra.is_empty() if is_extra else count == 0
	var art := TextureRect.new()
	art.name = "PileArt"
	art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.stretch_mode = TextureRect.STRETCH_SCALE
	if count > 0:
		if is_grave:
			var featured: Dictionary = displayed_grave_tops.get(seat, {})
			var same_pile := int(featured.get("grave_count", -1)) == count and int(featured.get("grave_top_id", -1)) == int(grave.back().id)
			if not same_pile:
				displayed_grave_tops.erase(seat)
			art.texture = card_texture(featured.card if same_pile else grave.back())
		else:
			art.texture = deck_card_texture(snapshot.deck_tops[seat]) if is_deck else card_back
	var grave_well: TextureRect
	if is_grave:
		grave_well = TextureRect.new()
		grave_well.name = "GraveWell"
		grave_well.mouse_filter = Control.MOUSE_FILTER_IGNORE
		grave_well.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		var region := AtlasTexture.new()
		region.atlas = texture_at(ProjectSettings.globalize_path("res://assets/grave_wells.png"))
		region.region = Rect2(Vector2(GRAVE_WELL_SIZE.x * seat, 0), GRAVE_WELL_SIZE)
		region.filter_clip = true
		grave_well.texture = region
		pile.add_child(grave_well)
	if is_deck or is_grave:
		var stack := DuelPileStack.new()
		stack.name = "PileStack"
		pile.add_child(stack)
		stack.setup(effects.star_art, art, seat, is_grave)
		stack.set_count(count)
	pile.add_child(art)
	var monster_zone: Control = ui_buttons["field:%d:0" % seat]
	var well_center: Vector2 = SIDE_WELL_CENTERS[kind][seat] - area.position
	var fit_pile_card := func():
		art.size = field_picture_size(monster_picture_bounds(monster_zone))
		art.pivot_offset = art.size * 0.5
		art.position = well_center * board_surface.size / FIELD_REGION.size - pile.position - art.pivot_offset
		if grave_well != null:
			var well_scale := art.size / GRAVE_WELL_OPENING.size
			grave_well.size = GRAVE_WELL_SIZE * well_scale
			grave_well.position = art.position - GRAVE_WELL_OPENING.position * well_scale
	monster_zone.resized.connect(fit_pile_card)
	pile.resized.connect(fit_pile_card)
	fit_pile_card.call()
	art.rotation = monster_card_angle(seat, true)
	add_hover_corners(pile, art, seat, not is_deck or not pile.disabled, not is_deck)
	var meter := DuelPileCount.new()
	meter.name = "PileCount"
	meter.setup(duel_art, count, is_grave or seat == 0 or bool(snapshot.debug_mode))
	lane.add_child(meter)
	var key := "%s:%d" % [kind, seat]
	ui_buttons[key] = pile
	pile_art[key] = art
	pile.set_meta("PassivePileKey", key)
	if is_deck:
		deck_meters[seat] = meter
	elif is_grave:
		grave_meters[seat] = meter
	else:
		extra_meters[seat] = meter


func disarm_surrender() -> void:
	surrender_armed = false
	sync_duel_cursor()


# Native ignition offers from hidden Deck or public GY. Only offered
# cards are shown; the rest of the Deck remains hidden.
func pile_activation_choices(zone: int) -> Array:
	return legal_actions().filter(func(choice):
		var location = choice.get("location")
		return choice.action == "activate" and location != null and int(location[0]) == 0 and int(location[1]) == zone and choice.get("card") != null)


func show_pile_activations(offers: Array) -> void:
	disarm_surrender()
	open_deck_card_list(offers.map(func(choice): return choice.card), {
		"locations": offers.map(func(choice): return choice.location),
		"graveyard": int(offers[0].location[1]) == 16,
		"flash_pick": true, "dismissible": true,
		"complete": func(index: int):
			act(offers[index])})


func deck_summon_choices() -> Array:
	return legal_actions().filter(func(choice):
		var location = choice.get("location")
		return choice.action == "special_summon" and location != null and int(location[0]) == 0 and int(location[1]) == 1 and choice.get("card") != null)


func deck_summon_hover_allowed(point: Vector2) -> bool:
	if pending or playing_animation or is_instance_valid(deck_list) or is_instance_valid(pile_list) or is_instance_valid(prompt_window):
		return false
	var pile := ui_buttons.get("deck:0") as Control
	return is_instance_valid(pile) and pile.is_visible_in_tree() and pile.get_global_rect().has_point(point) and deck_action_modes().size() > 1


func deck_action_modes() -> Array[String]:
	var modes: Array[String] = []
	if not pile_activation_choices(1).is_empty():
		modes.append("activate")
	if not deck_summon_choices().is_empty():
		modes.append_array(["special-attack", "special-defense"])
	modes.append("default" if bool(snapshot.get("debug_mode", false)) else "surrender")
	return modes


func deck_action_cursor() -> String:
	var modes := deck_action_modes()
	return modes[deck_summon_mode % modes.size()]


func grave_action_hover_allowed(point: Vector2) -> bool:
	if pending or playing_animation or is_instance_valid(deck_list) or is_instance_valid(pile_list) or is_instance_valid(prompt_window):
		return false
	var pile := ui_buttons.get("grave:0") as Control
	return is_instance_valid(pile) and pile.is_visible_in_tree() and pile.get_global_rect().has_point(point) and not pile_activation_choices(16).is_empty()


func update_deck_summon_hover() -> void:
	var hovering := deck_summon_hover_allowed(get_viewport().get_mouse_position())
	var grave_hovering := grave_action_hover_allowed(get_viewport().get_mouse_position())
	if hovering == deck_summon_hovered and grave_hovering == grave_action_hovered:
		return
	deck_summon_hovered = hovering
	grave_action_hovered = grave_hovering
	if not hovering:
		deck_summon_mode = 0
	if not grave_hovering:
		grave_action_mode = 0
	refresh_deck_summon_badge()


func refresh_deck_summon_badge() -> void:
	var badge := deck_action_cursor() if deck_summon_hovered else ("activate" if grave_action_hovered and grave_action_mode == 0 else "")
	if not badge.is_empty() and not surrender_armed:
		action_badge.texture = badge_textures.get(badge)
		action_badge.visible = not duel_cursor.textures.has(badge) and action_badge.texture != null
		if action_badge.visible:
			action_badge.size = (action_badge.texture.get_size() * ACTION_BADGE_SCALE).round()
			position_card_badge(get_local_mouse_position())
	elif hovered_tile == null or deck_summon_hovered or grave_action_hovered:
		action_badge.hide()
	sync_duel_cursor()


func cycle_deck_summon(point: Vector2) -> bool:
	if grave_action_hover_allowed(point):
		grave_action_hovered = true
		grave_action_mode = (grave_action_mode + 1) % 2
		refresh_deck_summon_badge()
		return true
	if not deck_summon_hover_allowed(point):
		return false
	deck_summon_hovered = true
	disarm_surrender()
	deck_summon_mode = (deck_summon_mode + 1) % deck_action_modes().size()
	refresh_deck_summon_badge()
	return true


func click_player_deck() -> void:
	if snapshot.is_empty() or snapshot.result != null:
		return
	if pending or playing_animation or is_instance_valid(deck_list) or is_instance_valid(pile_list) or is_instance_valid(prompt_window):
		return
	var activations := pile_activation_choices(1)
	var summons := deck_summon_choices()
	var mode := deck_action_cursor()
	if mode == "activate" and not activations.is_empty() and not surrender_armed:
		show_pile_activations(activations)
		return
	if not summons.is_empty() and mode in ["special-attack", "special-defense"] and not surrender_armed:
		var position := "summon_attack" if mode == "special-attack" else "summon_defense"
		var offers: Array = []
		var seen := {}
		for choice in summons:
			if seen.has(choice.card.id):
				continue
			seen[choice.card.id] = true
			offers.append(choice)
		open_deck_card_list(offers.map(func(choice): return choice.card), {
			"flash_pick": true, "dismissible": true,
			"complete": func(index: int): act(offers[index].merged({"preferred_position": position}, true))})
		return
	if bool(snapshot.debug_mode):
		act(find_action("debug_deck"))
		return
	if is_instance_valid(prompt_window) or surrender_requested:
		return
	if not surrender_armed:
		surrender_armed = true
		sync_duel_cursor()
		return
	disarm_surrender()
	var keep_playing := func():
		if not pending and not playing_animation and snapshot.prompt == null and snapshot.result == null:
			schedule_duel_step()
	show_yes_no("Do you want to surrender this duel?", func(): surrender_requested = true, keep_playing)


func grave_list_already_open(seat: int) -> bool:
	# A Graveyard selection list (including debug mode) must not be
	# covered by a second, read-only Graveyard browser.
	if is_instance_valid(deck_list) and deck_list.graveyard:
		return true
	return is_instance_valid(pile_list) and pile_list_kind == "grave" and pile_list_seat == seat


func show_grave(seat: int) -> void:
	if snapshot.is_empty() or snapshot.result != null:
		return
	if seat == 0 and grave_tribute_prompt_active():
		open_pile_list("grave", seat)
		return
	if grave_list_already_open(seat):
		return
	if seat == 0 and not pending and not playing_animation and not is_instance_valid(deck_list) and not is_instance_valid(prompt_window) and not is_instance_valid(pile_list):
		var activations := pile_activation_choices(16)
		if not activations.is_empty() and grave_action_mode == 0:
			show_pile_activations(activations)
			return
	var debug_grave := find_action("debug_grave")
	if (seat == 0 and not debug_grave.is_empty() and not pending and not playing_animation
			and not is_instance_valid(deck_list) and not is_instance_valid(prompt_window) and not is_instance_valid(pile_list)):
		act(debug_grave)
		return
	open_pile_list("grave", seat)


func grave_tribute_prompt_active() -> bool:
	return not snapshot.is_empty() and snapshot.prompt != null and snapshot.prompt.get("grave_tribute", false)


func show_grave_tribute_picks() -> bool:
	if not grave_tribute_prompt_active() or pending or playing_animation:
		return false
	if is_instance_valid(grave_tribute_list) and not grave_tribute_list.finishing:
		return true
	var cards := pile_cards("grave", 0)
	if cards.is_empty():
		return false
	var locations: Array = []
	for index in range(cards.size()):
		locations.append([0, 16, cards.size() - index - 1])
	if not locations.any(func(location): return not grave_tribute_choice(location).is_empty()):
		return false
	close_pile_list()
	grave_tribute_list = open_deck_card_list(cards, {
		"seat": 0, "graveyard": true, "dismissible": true, "locations": locations,
		"can_pick": func(index: int): return not pending and not grave_tribute_choice(locations[index]).is_empty(),
		"live_pick": func(index: int):
			var choice := grave_tribute_choice(locations[index])
			if choice.is_empty():
				return
			if choice.action == "select_toggle":
				grave_tribute_list.ranks.append(index)
			else:
				grave_tribute_list.ranks.erase(index)
			grave_tribute_list.draw_cards()
			act(choice),
	})
	update_grave_tribute_list()
	return true


func grave_tribute_choice(location: Array) -> Dictionary:
	for choice in offered_at(location):
		if choice.action in ["select_toggle", "unselect_toggle"]:
			return choice
	return {}


func update_grave_tribute_list() -> void:
	var panel := grave_tribute_list
	panel.ranks.clear()
	for slot in snapshot.prompt.get("grave_tribute_slots", []):
		var index := panel.entries.size() - int(slot) - 1
		if index >= 0 and index < panel.entries.size():
			panel.ranks.append(index)
	panel.draw_cards()


func show_extra_deck(seat: int) -> void:
	open_pile_list("extra", seat)


func show_banished_cards(seat: int) -> void:
	open_pile_list("banish", seat)


func pile_cards(kind: String, seat: int) -> Array:
	var cards: Array
	match kind:
		"grave":
			cards = displayed_grave_cards[seat].duplicate()
		"extra":
			return snapshot.extra[seat].map(func(entry): return entry.card)
		"banish":
			cards = displayed_banished_cards[seat].duplicate()
	cards.reverse()
	return cards


func open_pile_list(kind: String, seat: int) -> void:
	if snapshot.is_empty() or snapshot.result != null:
		return
	if kind == "grave" and seat == 0 and grave_tribute_prompt_active():
		show_grave_tribute_picks()
		return
	if kind == "grave" and grave_list_already_open(seat):
		return
	if is_instance_valid(pile_list) and pile_list_kind == kind and pile_list_seat == seat:
		return
	var cards := pile_cards(kind, seat)
	if cards.is_empty():
		return
	close_pile_list()
	pile_list_kind = kind
	pile_list_seat = seat
	pile_list = create_card_list(cards, {"seat": seat, "graveyard": kind == "grave",
		"extra_deck": kind == "extra", "banished": kind == "banish", "dismissible": true})
	pile_list.z_index = 17
	var viewer := pile_list
	viewer.tree_exited.connect(func():
		if pile_list == viewer:
			pile_list = null
			sync_pile_list_input())
	sync_pile_list_input()


func refresh_pile_list() -> void:
	if is_instance_valid(pile_list):
		pile_list.board = board_surface
		pile_list.replace_entries(pile_cards(pile_list_kind, pile_list_seat))


func close_pile_list() -> void:
	if is_instance_valid(pile_list):
		pile_list.hide()
		pile_list.queue_free()
	pile_list = null
	sync_pile_list_input()


func sync_pile_list_input() -> void:
	var browsing := is_instance_valid(pile_list)
	if is_instance_valid(deck_list):
		deck_list.set_process_input(not browsing)
	if is_instance_valid(prompt_window):
		prompt_window.set_process_input(not browsing)


func browse_pile_around_overlay(point: Vector2) -> bool:
	if is_instance_valid(pile_list) or is_instance_valid(deck_list):
		return false
	if not (is_instance_valid(pile_list) or is_instance_valid(deck_list) or is_instance_valid(prompt_window)):
		return false
	if is_instance_valid(pile_list) and pile_list.contains_point(point):
		return false
	if not is_instance_valid(pile_list):
		if is_instance_valid(deck_list) and deck_list.contains_point(point):
			return false
		if is_instance_valid(prompt_window) and prompt_window.frame.get_global_rect().has_point(point):
			return false
	for seat in range(2):
		for kind in ["grave", "extra", "banish"]:
			var button: BaseButton = banish_markers.get(seat) if kind == "banish" else ui_buttons.get("%s:%d" % [kind, seat])
			if is_instance_valid(button) and button.visible and not button.disabled and button.get_global_rect().has_point(point):
				open_pile_list(kind, seat)
				return true
	return false


func card_tile(parent: Control, card, facedown: bool, stance: String, dimensions: Vector2,
		location: Array, on_click: Callable) -> Button:
	var tile := Button.new()
	clear_board_button_styles(tile)
	var in_hand := int(location[1]) == 2
	if in_hand and card != null:
		tile.set_meta("HandCardId", int(card.id))
	var art_angle := monster_card_angle(int(location[0]), stance != "DEF")
	var monster_zone := int(location[1]) == 4
	var spell_zone := int(location[1]) == 8
	var field_zone := monster_zone or spell_zone
	var card_choices := offered_at(location)
	var fusion := fusion_prompt()
	var fusion_selected: bool = fusion.get("stage") == "materials" and contains_location(fusion.selected, location)
	var tribute_picks: Array = snapshot.prompt.get("tribute_materials", []) if snapshot.prompt != null else []
	var tribute_selected := contains_location(tribute_picks, location)
	var group_available := group_slot_available(location)
	tile.custom_minimum_size = dimensions
	if not fusion_selected and card_choices.any(func(choice): return choice.action == "unselect_toggle"):
		tile.modulate = Color(0.82, 1.14, 1.22)
	if in_hand:
		tile.set_meta("PassiveHandSeat", int(location[0]))
		if contains_location(selected_group, location):
			tile.modulate = Color(0.68, 1.12, 1.22)
		var on_top := int(location[0]) == 1
		tile.size_flags_vertical = Control.SIZE_SHRINK_END if on_top else Control.SIZE_SHRINK_BEGIN
		tile.mouse_entered.connect(set_hand_hover.bind(tile, HAND_LIFT if on_top else 0.0, true))
		tile.mouse_exited.connect(set_hand_hover.bind(tile, 0.0 if on_top else HAND_LIFT, false))
	parent.add_child(tile)
	if on_click.is_valid():
		tile.pressed.connect(on_click)
		tile.mouse_exited.connect(action_help.leave_card.bind(tile))
	if monster_zone and card != null:
		tile.mouse_entered.connect(inspect_card_on_hover.bind(card))
	if int(location[0]) == 0 and (int(location[1]) in [2, 8]
			or (monster_zone and card_choices.any(func(choice): return choice.action == "activate"))):
		tile.mouse_entered.connect(hover_card.bind(tile, location, card))
		tile.mouse_exited.connect(leave_card.bind(tile))
		tile.gui_input.connect(switch_card_offer.bind(tile, location, card))
	var margins := MarginContainer.new()
	tile.add_child(margins)
	margins.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	if in_hand:
		margins.name = "HandVisual"
		if int(location[0]) == 0:
			margins.offset_top = HAND_LIFT
		else:
			margins.offset_bottom = -HAND_LIFT
	else:
		padding(margins, int(FIELD_CARD_PADDING.x), int(FIELD_CARD_PADDING.y))
	margins.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var inner := column(margins, CARD_CAPTION_GAP)
	inner.name = "CardContents"
	inner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var caption_side := (1 if int(location[0]) == 0 else -1) if monster_zone else 0
	if card != null and not facedown:
		var texture := card_texture(card)
		if texture != null:
			card_art(inner, texture, art_angle, field_zone, caption_side)
		else:
			var fallback := label_item(inner, str(card.name), 12, IVORY)
			fallback.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			fallback.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			fallback.size_flags_vertical = Control.SIZE_EXPAND_FILL
			fallback.mouse_filter = Control.MOUSE_FILTER_IGNORE
		if monster_zone:
			var caption := add_card_stats(inner, card, stance, true, int(location[0]) == 1)
			if hidden_battle_caption == Vector3i(int(location[0]), int(location[2]), int(card.id)):
				effects.hide_monster_stats(caption, true)
	elif facedown:
		if card_back != null:
			card_art(inner, card_back, art_angle, field_zone, caption_side)
		else:
			var stamp := label_item(inner, "◇", 42, GOLD)
			stamp.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			stamp.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
			stamp.size_flags_vertical = Control.SIZE_EXPAND_FILL
			stamp.mouse_filter = Control.MOUSE_FILTER_IGNORE
		if monster_zone:
			add_card_stats(inner, card, stance, card != null, int(location[0]) == 1)
	elif spell_zone:
		card_art(inner, null, art_angle, true)
	else:
		var mark := label_item(inner, "·" if board_texture == null else "", 30, MUTED)
		mark.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		mark.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		mark.size_flags_vertical = Control.SIZE_EXPAND_FILL
		mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var artwork := inner.find_child("CardArt", true, false) as TextureRect
	if monster_zone and not facedown and card != null and artwork != null and int(card.get("changed_race", 0)) != 0:
		show_race_badge(artwork, int(card.changed_race), int(location[0]))
	var attack_slot := int(location[2])
	if monster_zone and int(location[0]) == 0 and not stance.is_empty():
		var cursor_shape := ""
		if card_choices.any(func(choice): return choice.action == "attack"):
			cursor_shape = "attack"
		elif card_choices.any(func(choice): return choice.action == "reposition"):
			cursor_shape = "flip_summon" if facedown else ("defense_position" if stance == "ATK" else "attack_position")
		if not cursor_shape.is_empty():
			tile.mouse_entered.connect(set_field_cursor.bind(cursor_shape))
			tile.mouse_exited.connect(clear_field_cursor)
	if artwork != null and (card != null or facedown):
		var owner := int(card.get("owner", location[0])) if card != null else int(location[0])
		if fusion_selected:
			show_fusion_material_mark(artwork, location)
		if tribute_selected:
			effects.mark_tribute(tribute_key(location), artwork)
		var pick_from_hand := (card_choices.any(func(choice): return choice.action in ["hand_to_deck_target", "opponent_hand_target"])
			or (in_hand and group_available and not find_action("hand_to_deck_group").is_empty()))
		tile.set_meta("PassiveInspectCard", card)
		tile.set_meta("HoverLocation", location)
		add_hover_corners(tile, artwork, owner, not fusion_selected and not tribute_selected and
			(pick_from_hand or (not in_hand and (not card_choices.is_empty() or group_available))))
	if (not stance.is_empty() and int(location[0]) == int(snapshot.turn_player) and int(location[1]) == 4
			and (attack_ready.has(attack_slot) or attack_slot == selected_attacker)):
		add_attack_marker(tile, int(location[0]), int(location[0]) == 0 and attack_slot == selected_attacker and not attack_mode_pending())
	if card_choices.any(func(choice): return choice.action == "place"):
		show_placement_mark(tile)
	return tile


func clear_board_button_styles(button: Button) -> void:
	button.focus_mode = Control.FOCUS_NONE
	var empty := StyleBoxEmpty.new()
	for state in BOARD_BUTTON_STATES:
		button.add_theme_stylebox_override(state, empty)


func show_placement_mark(tile: Button) -> void:
	if tile.has_node("PlacementMark"):
		return
	var mark := label_item(tile, "+", 30, GOLD)
	mark.name = "PlacementMark"
	mark.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	mark.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mark.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mark.add_theme_color_override("font_outline_color", Color("#142626"))
	mark.add_theme_constant_override("outline_size", 6)


func set_field_cursor(shape: String) -> void:
	if pending or playing_animation:
		return
	field_cursor = shape
	sync_duel_cursor()


func clear_field_cursor() -> void:
	if is_instance_valid(hovered_action_art):
		set_hover_glow(hovered_action_art, false)
	hovered_action_art = null
	field_cursor = ""
	sync_duel_cursor()


func clear_card_highlight(art: TextureRect) -> void:
	if not is_instance_valid(art):
		return
	art.self_modulate = Color.WHITE
	var corners := art.get_node_or_null("OwnerHoverCorners") as Control
	if corners != null:
		corners.hide()


func set_hover_glow(artwork: TextureRect, enabled: bool, browsing := false) -> void:
	if enabled:
		if (browsing or (not pending and not playing_animation)) and snapshot.result == null:
			hovered_action_art = artwork
			artwork.self_modulate = CARD_HOVER_GLOW
	elif artwork != direct_attack_art and not effects.pulsing_targets.has(artwork):
		artwork.self_modulate = Color.WHITE
		if artwork == hovered_action_art:
			hovered_action_art = null


func add_hover_corners(tile: Button, artwork: TextureRect, owner: int, interactive: bool, browsing := false) -> void:
	var corners := create_owner_corners(artwork, owner)
	corners.hide()
	tile.add_to_group("DuelPassiveHover")
	tile.set_meta("PassiveHoverArt", artwork)
	tile.mouse_entered.connect(func():
		if artwork != direct_attack_art and artwork.texture != null:
			corners.show()
			var can_act := interactive
			if tile.has_meta("HoverLocation"):
				var location: Array = tile.get_meta("HoverLocation")
				if not find_action("select_sum").is_empty():
					can_act = group_slot_available(location)
				elif snapshot.prompt != null and snapshot.prompt.get("grave_tribute", false):
					can_act = offered_at(location).any(func(choice): return choice.action == "tribute")
			if can_act and not tile.disabled:
				set_hover_glow(artwork, true, browsing))
	tile.mouse_exited.connect(func():
		if artwork != direct_attack_art:
			corners.hide()
			set_hover_glow(artwork, false))


func update_list_background_hover() -> void:
	var active_list: DuelDeckList = pile_list if is_instance_valid(pile_list) else deck_list
	var next_corners: Control
	var next_hand_tile: Button
	var preview = null
	if (is_instance_valid(active_list) and active_list.is_visible_in_tree() and not pending
			and not playing_animation and not snapshot.is_empty() and snapshot.result == null):
		var point := get_viewport().get_mouse_position()
		if not active_list.contains_point(point) and not inspector_scroll_hit(point):
			var tiles := get_tree().get_nodes_in_group("DuelPassiveHover")
			tiles.reverse()
			for tile in tiles:
				if not is_instance_valid(tile) or tile.is_queued_for_deletion() or not tile.is_visible_in_tree():
					continue
				var art := tile.get_meta("PassiveHoverArt", null) as TextureRect
				if not is_instance_valid(art) or not art.is_visible_in_tree() or art.texture == null:
					continue
				var local: Vector2 = art.get_global_transform_with_canvas().affine_inverse() * point
				var hit := Rect2(Vector2.ZERO, art.size).has_point(local)
				if tile.has_meta("PassiveHandSeat"):
					var scroller := tile.get_parent().get_parent() as Control
					hit = scroller != null and scroller.get_global_rect().has_point(point) and tile.get_global_rect().has_point(point)
				if not hit:
					continue
				if int(tile.get_meta("PassiveHandSeat", -1)) == 0:
					next_hand_tile = tile as Button
				next_corners = art.get_node_or_null("OwnerHoverCorners") as Control
				preview = tile.get_meta("PassiveInspectCard", null)
				var key := str(tile.get_meta("PassivePileKey", ""))
				if not key.is_empty():
					var parts := key.split(":")
					var seat := int(parts[1])
					if parts[0] in ["grave", "extra"]:
						var cards := pile_cards(parts[0], seat)
						preview = cards[0] if not cards.is_empty() else null
				break
	if passive_list_hand_tile != next_hand_tile:
		if is_instance_valid(passive_list_hand_tile) and not passive_list_hand_tile.is_queued_for_deletion():
			set_hand_hover(passive_list_hand_tile, HAND_LIFT, false)
		passive_list_hand_tile = next_hand_tile
		if is_instance_valid(passive_list_hand_tile):
			set_hand_hover(passive_list_hand_tile, 0.0, true)
	if is_instance_valid(passive_list_corners) and passive_list_corners != next_corners:
		passive_list_corners.hide()
	passive_list_corners = next_corners
	if is_instance_valid(passive_list_corners):
		passive_list_corners.show()
		if preview != null:
			inspect_card_on_hover(preview)


func create_owner_corners(artwork: Control, owner: int) -> Control:
	var corners := Control.new()
	corners.name = "OwnerHoverCorners"
	corners.mouse_filter = Control.MOUSE_FILTER_IGNORE
	artwork.add_child(corners)
	corners.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var tone := Color("#68d5ff") if owner == 0 else Color("#ff696e")
	corners.modulate = tone
	corners.draw.connect(func():
		var length := clampf(corners.size.x * 0.075, 4.0, 9.0)
		for x in [0.0, 1.0]:
			for y in [0.0, 1.0]:
				var point := corners.size * Vector2(x, y) - Vector2(1.0 - 2.0 * x, 1.0 - 2.0 * y)
				var inward := Vector2(1.0 - 2.0 * x, 1.0 - 2.0 * y) * length
				corners.draw_polyline(PackedVector2Array([point + Vector2(0, inward.y), point,
					point + Vector2(inward.x, 0)]), Color("#232a30"), 3.0, true)
				corners.draw_polyline(PackedVector2Array([point + Vector2(0, inward.y), point,
					point + Vector2(inward.x, 0)]), Color.WHITE, 1.25, true))
	corners.resized.connect(corners.queue_redraw)
	return corners


func add_card_stats(parent: Control, card, stance: String, visible_stats: bool, above: bool) -> DuelStats:
	var caption := DuelStats.new()
	caption.name = "CardCaption"
	caption.setup(stat_glyphs)
	caption.set_stats(card, stance, visible_stats)
	parent.add_child(caption)
	if above:
		parent.move_child(caption, 0)
	return caption


func set_hand_hover(tile: Button, target_y: float, active: bool) -> void:
	var visual := tile.get_node_or_null("HandVisual") as Control
	if visual == null:
		return
	if visual.has_meta("HoverTween"):
		var previous := visual.get_meta("HoverTween") as Tween
		if previous.is_valid():
			previous.kill()
	visual.z_index = 1 if active else 0
	var lift := tile.create_tween().set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	visual.set_meta("HoverTween", lift)
	lift.tween_property(visual, "position:y", target_y, 0.16 / effects.game_speed)


func sync_hand_highlight() -> void:
	if is_instance_valid(hovered_tile):
		var visual := hovered_tile.get_node_or_null("HandVisual") as Control
		if visual != null:
			var interactive := not pending and not playing_animation and (
				not offered_at(hovered_location).is_empty() or group_slot_available(hovered_location))
			var fusion := fusion_prompt()
			if fusion.get("stage") == "materials" and contains_location(fusion.selected, hovered_location):
				interactive = false
			visual.modulate = Color(1.12, 1.14, 1.17) if interactive else Color.WHITE


func card_offers(location: Array) -> Array[Dictionary]:
	var offers: Array[Dictionary] = []
	var legal := offered_at(location)
	for choice in legal:
		if choice.action == "effect_summon_target":
			for mode in choice.summon_modes:
				var offer: Dictionary = choice.duplicate()
				offer["badge"] = mode
				offer["preferred_position"] = "" if bool(choice.get("effect_special_summon", false)) else ("summon_attack" if mode == "summon" else "summon_set_defense")
				offers.append(offer)
	if not offers.is_empty():
		return offers
	if int(location[1]) == 4:
		for choice in legal:
			if choice.action == "activate":
				offers.append(choice)
		if not offers.is_empty():
			for choice in legal:
				if choice.action == "reposition":
					offers.append(choice.merged({"badge": ""}))
		return offers
	# Activation and normal summon may both be legal (e.g. Cocoon).
	for action in ["activate", "special_summon", "normal_summon", "tribute_summon"]:
		for choice in legal:
			if choice.action != action:
				continue
			if action == "special_summon":
				for mode in ["attack", "defense"]:
					var special: Dictionary = choice.duplicate()
					special["badge"] = "special-" + mode
					special["preferred_position"] = "summon_" + mode
					offers.append(special)
			else:
				offers.append(choice)
			break
	for choice in legal:
		if choice.action in SET_ACTIONS:
			offers.append(choice)
			break
	return offers


func hover_card(tile: Button, location: Array, card) -> void:
	inspect_card_on_hover(card)
	if pending or playing_animation or snapshot.is_empty() or snapshot.result != null:
		return
	if tile != hovered_tile:
		clear_card_badge()
		hovered_tile = tile
		hovered_location = location
		hovered_choice = 0
	inspect_card_on_hover(card)
	refresh_card_badge(card_offers(location))


func update_live_card_inspection() -> void:
	if snapshot.is_empty() or not is_instance_valid(board_surface) or not board_surface.is_visible_in_tree():
		return
	var point := get_viewport().get_mouse_position()
	if inspector_scroll_hit(point):
		return
	var active_list: DuelDeckList = pile_list if is_instance_valid(pile_list) else deck_list
	if is_instance_valid(active_list) and active_list.is_visible_in_tree() and active_list.contains_point(point):
		return
	var tiles := get_tree().get_nodes_in_group("DuelPassiveHover")
	tiles.reverse()
	var best_tile: Control
	var best_z := -2147483648
	var best_card = null
	for node in tiles:
		var tile := node as Control
		if not is_instance_valid(tile) or tile.is_queued_for_deletion() or not tile.is_visible_in_tree():
			continue
		var art := tile.get_meta("PassiveHoverArt", null) as TextureRect
		if not is_instance_valid(art) or not art.is_visible_in_tree() or art.texture == null:
			continue
		var local: Vector2 = art.get_global_transform_with_canvas().affine_inverse() * point
		if not Rect2(Vector2.ZERO, art.size).has_point(local):
			continue
		var z := art.z_index + tile.z_index
		if tile.has_meta("PassiveHandSeat"):
			var scroller := tile.get_parent().get_parent() as Control
			if scroller == null or not scroller.get_global_rect().has_point(point):
				continue
			var visual := tile.get_node_or_null("HandVisual") as Control
			if visual != null:
				z += visual.z_index
			z += 100
		if best_tile != null and z <= best_z:
			continue
		best_tile = tile
		best_z = z
		best_card = tile.get_meta("PassiveInspectCard") if tile.has_meta("PassiveInspectCard") else null
		var key := str(tile.get_meta("PassivePileKey", ""))
		if not key.is_empty():
			var parts := key.split(":")
			if parts[0] == "grave":
				var cards: Array = displayed_grave_cards[int(parts[1])]
				best_card = cards.back() if not cards.is_empty() else null
	if best_card != null:
		inspect_card_on_hover(best_card)


func inspect_card_on_hover(card) -> void:
	if card != null and selected_card != card and not snapshot.is_empty():
		selected_card = card
		update_inspector()


func leave_card(tile: Button) -> void:
	if hovered_tile == tile:
		clear_card_badge()


func hover_linked_cards(locations: Array) -> void:
	if pending or playing_animation or snapshot.result != null:
		return
	var entries: Array = []
	for link in locations:
		var art := effect_target_art(link.location)
		if art != null and art.texture != null:
			entries.append({"art": art, "kind": link.kind})
	effects.show_relationship_halos(entries)


func clear_card_badge() -> void:
	active_badge = ""
	effects.hide_equip_halos()
	action_badge.hide()
	if is_instance_valid(hovered_tile):
		var visual := hovered_tile.get_node_or_null("HandVisual") as Control
		if visual != null:
			visual.modulate = Color.WHITE
	hovered_tile = null
	hovered_location = []
	hovered_choice = 0
	sync_duel_cursor()


func switch_card_offer(event: InputEvent, tile: Button, location: Array, card) -> void:
	if not event is InputEventMouseButton or event.button_index != MOUSE_BUTTON_RIGHT or not event.pressed:
		return
	if pending or playing_animation or snapshot.is_empty() or snapshot.result != null:
		return
	var offers := card_offers(location)
	if offers.size() < 2:
		return
	hover_card(tile, location, card)
	hovered_choice = (hovered_choice + 1) % offers.size()
	refresh_card_badge(offers)
	tile.accept_event()


func refresh_card_badge(offers: Array[Dictionary]) -> void:
	if offers.is_empty():
		active_badge = ""
		action_badge.hide()
		sync_duel_cursor()
		sync_hand_highlight()
		return
	var choice := offers[hovered_choice]
	var badge := str(choice.get("badge", PRIMARY_BADGES.get(str(choice.action), "set")))
	action_badge.texture = badge_textures.get(badge)
	var has_cursor := duel_cursor.textures.has(badge)
	active_badge = badge if has_cursor or action_badge.texture != null else ""
	close_card_menu()
	action_badge.visible = not has_cursor and action_badge.texture != null
	if action_badge.visible:
		var badge_scale := CLASSIC_BADGE_SCALE if badge in ["summon", "set", "activate"] else ACTION_BADGE_SCALE
		action_badge.size = (action_badge.texture.get_size() * badge_scale).round()
		position_card_badge(get_local_mouse_position())
	sync_duel_cursor()
	sync_hand_highlight()


func position_card_badge(cursor: Vector2) -> void:
	var point := cursor + Vector2(9.0, -action_badge.size.y * 0.44)
	action_badge.position = point.clamp(Vector2.ZERO, (size - action_badge.size).max(Vector2.ZERO)).round()


func choose_location(location: Array, card) -> void:
	if pending or playing_animation:
		return
	if chain_selecting:
		var responses := offered_at(location).filter(func(choice): return choice.action == "activate")
		if responses.size() == 1:
			act(responses[0])
		elif responses.size() > 1:
			var labels: Array[String] = []
			for choice in responses:
				labels.append(str(choice.get("card_name", "Effect")) + " — " + str(labels.size() + 1))
			open_prompt_window("Choose an effect to activate.", DuelPrompt.Mode.SELECT_OPTION,
				func(index: int): act(responses[index]), func():
					chain_selecting = false
					show_chain_query(), labels)
			prompt_window.dismissible_options = true
		return
	selected_location = location
	if card != null or selected_attacker < 0:
		selected_card = card
		update_inspector()
	if group_slot_available(location):
		pick_group_slot(location)
		return
	if int(location[0]) == 0 and int(location[1]) == 4:
		var offers := card_offers(location)
		if not offers.is_empty():
			act(offers[hovered_choice if same_location(location, hovered_location) else 0])
			return
	for choice in offered_at(location):
		if str(choice.action) in SLOT_ACTIONS or str(choice.action) == "attack":
			act(choice)
			return
	if int(location[0]) == 0 and int(location[1]) in [2, 8]:
		var offers := card_offers(location)
		if not offers.is_empty():
			var index := hovered_choice if same_location(location, hovered_location) else 0
			act(offers[index])
			return
	var message := DuelActionHelp.reason(snapshot, location, card)
	if message != DuelActionHelp.Message.NONE:
		var key := "hand:%d" % int(location[2]) if int(location[1]) == 2 else "%s:%d:%d" % [
			"field" if int(location[1]) == 4 else "spell", int(location[0]), int(location[2])]
		var tile: Control = ui_buttons.get(key)
		if tile != null:
			action_help.show_message(message, tile, effects.game_speed)
	update_actions()


func update_inspector() -> void:
	var face := card_texture(selected_card) if selected_card != null else card_back
	inspector.show_card(selected_card, face)


func update_actions() -> void:
	duel_details.hide()
	close_card_menu()
	clear_children(decision_row)
	for key in ui_buttons.keys():
		if str(key).begins_with("choice:"):
			ui_buttons.erase(key)
	if snapshot.result != null:
		instructions.text = "Duel complete"
		return
	if is_summon_position_prompt() or not find_action("select_option").is_empty():
		instructions.hide()
		return
	instructions.text = notice
	instructions.visible = not notice.is_empty()
	var card_choices: Array = []
	for choice in legal_actions():
		var action := str(choice.action)
		if not find_action("pass_chain").is_empty() and action in ["pass_chain", "activate"]:
			continue
		if action in SLOT_ACTIONS or action in PHASE_ACTIONS or action in GROUP_ACTIONS or action in DEBUG_ACTIONS \
				or action in ["attack", "search_card", "effect_summon_target", "ritual_target", "select_sum", "cancel_selection", "coin_heads", "coin_tails",
					"select_group", "add_random_spell_trap"] or (action == "finish_selection" and bool(choice.get("variable_selection", false))):
			continue
		if choice.location == null:
			var control := button_item(decision_row, str(ACTIONS[action]), act.bind(choice), true)
			ui_buttons["choice:%d" % int(choice.id)] = control
		elif same_location(choice.location, selected_location):
			# Cursor-based actions must never produce a second floating button,
			# including when a house-rule refresh makes a selected card legal.
			if card_offers(choice.location).any(func(offer): return offer.id == choice.id):
				continue
			card_choices.append(choice)
	refresh_duel_prompt_controls()
	if card_choices.is_empty():
		return
	var slot := int(selected_location[2])
	var key := ("hand:%d" % slot if int(selected_location[1]) == 2
		else "field:%d:%d" % [int(selected_location[0]), slot])
	var anchor: Control = ui_buttons.get(key)
	if anchor == null:
		return
	card_menu = panel(self, DEEP, GOLD, 7)
	card_menu.name = "CardActions"
	card_menu.z_index = 4
	var contents := padded_column(card_menu, 6, 5, 4)
	for choice in card_choices:
		var control := button_item(contents, str(ACTIONS[choice.action]), act.bind(choice))
		ui_buttons["choice:%d" % int(choice.id)] = control
	var anchor_rect := anchor.get_global_rect()
	card_menu.size = card_menu.get_combined_minimum_size()
	card_menu.position = Vector2(
		clampf(anchor_rect.get_center().x - card_menu.size.x * 0.5, 12.0, size.x - card_menu.size.x - 12.0),
		maxf(12.0, anchor_rect.position.y - card_menu.size.y - 6.0))


func close_card_menu() -> void:
	if is_instance_valid(card_menu):
		remove_child(card_menu)
		card_menu.queue_free()
		card_menu = null


func effective_chain_priority() -> int:
	if not chain_right_return and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		return 2
	if Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
		return 1
	return chain_priority


func refresh_chain_button() -> void:
	if not is_instance_valid(chain_button):
		return
	var mode: int = effective_chain_priority()
	var wording: String = ["Normal", "On", "Off"][mode]
	var label := "Chain:\n" + wording
	# Always reserve the same two-line footprint for the held and resting modes.
	if chain_button.text != label:
		chain_button.text = label


func cycle_chain_priority() -> void:
	chain_priority = (chain_priority + 1) % 3
	refresh_chain_button()
	if chain_priority == 2 and (chain_query or chain_selecting) and not pending and not playing_animation and int(find_action("pass_chain").get("chain_special_count", 1)) != 127:
		close_prompt_window()
		chain_query = false
		act(find_action("pass_chain"))


func chain_should_prompt(passing: Dictionary) -> bool:
	var special: int = int(passing.get("chain_special_count", 1))
	# EDOPro treats optional trigger selection separately from fast responses.
	if special == 127:
		return true
	var mode: int = effective_chain_priority()
	return mode == 1 or (mode == 0 and special > 0)


func show_chain_query() -> void:
	var passing := find_action("pass_chain")
	if passing.is_empty():
		return
	chain_query = true
	show_yes_no("Do you want to chain a card or effect?", func():
		chain_query = false
		chain_selecting = true
		begin_chain_selection(), func():
		chain_query = false
		chain_selecting = false
		act(passing))


func begin_chain_selection() -> void:
	var offers := legal_actions().filter(func(choice): return choice.action == "activate")
	# Field and hand cards are selected directly. Off-field effects require a list.
	if offers.any(func(choice): return choice.location == null or int(choice.location[1]) not in [2, 4, 8]):
		var labels: Array[String] = []
		for choice in offers:
			labels.append(str(choice.get("card_name", "Effect")))
		open_prompt_window("Choose an effect to activate.", DuelPrompt.Mode.SELECT_OPTION,
			func(index: int): act(offers[index]), func():
				chain_selecting = false
				show_chain_query(), labels)
		prompt_window.dismissible_options = true
		return
	update_actions()


func show_effect_prompt() -> void:
	if grave_tribute_prompt_active():
		if is_instance_valid(pile_list) and pile_list_kind == "grave" and pile_list_seat == 0:
			show_grave_tribute_picks()
		return
	var debug_heads := find_action("debug_coin_heads")
	if not debug_heads.is_empty():
		var debug_tails := find_action("debug_coin_tails")
		var dialog := AcceptDialog.new()
		dialog.dialog_text = "Debug Mode\nShould the coin land on heads or tails?"
		dialog.ok_button_text = "Heads"
		dialog.dialog_close_on_escape = false
		dialog.borderless = true
		dialog.exclusive = true
		add_child(dialog)
		dialog.add_button("Tails", true, "tails")
		dialog.confirmed.connect(func():
			dialog.queue_free()
			act(debug_heads))
		dialog.custom_action.connect(func(_action):
			dialog.queue_free()
			act(debug_tails))
		dialog.popup_centered()
		return
	var close_pile := find_action("debug_close_pile")
	if not close_pile.is_empty():
		show_debug_pile(close_pile)
		return
	var mandatory_choices := legal_actions().filter(func(choice): return choice.get("mandatory_chain_order", false))
	if not mandatory_choices.is_empty():
		var labels: Array[String] = []
		for choice in mandatory_choices:
			var label := str(choice.card_name)
			var location: Array = choice.get("location", [])
			if location.size() >= 3:
				var zone := str({2: "Hand", 4: "Monster", 8: "Spell/Trap", 16: "Graveyard", 32: "Banished"}.get(int(location[1]), "Other"))
				label += " (%s %d)" % [zone, int(location[2]) + 1]
			labels.append(label)
		# Keep identical card/zone effects selectable as separate native choices.
		for index in range(labels.size()):
			labels[index] = "%d. %s" % [index + 1, labels[index]]
		open_prompt_window("Choose the next mandatory effect to activate.", DuelPrompt.Mode.PICK_CARD,
			func(index: int): act(mandatory_choices[index]), Callable(), labels)
		return
	var pass_choice := find_action("pass_chain")
	if not pass_choice.is_empty() and not chain_should_prompt(pass_choice):
		act(pass_choice)
		return
	var damage_choices := legal_actions().filter(func(choice): return choice.get("damage_calculation", false))
	if not damage_choices.is_empty():
		if damage_choices.size() == 1:
			var choice: Dictionary = damage_choices[0]
			if pass_choice.is_empty():
				act(choice)
			else:
				var question := "Activate [color=#75c9ef]%s[/color] during damage calculation?" % str(choice.card_name)
				if int(choice.card_id) == 40640057:
					question = "You’ve suffered damage from battle. Do you wish to reduce the damage to 0 by discarding [color=#75c9ef]Kuriboh[/color]?"
				show_yes_no(question, act.bind(choice), act.bind(pass_choice))
		else:
			var labels: Array[String] = []
			for choice in damage_choices:
				labels.append(str(choice.card_name))
			var choose := func(): open_prompt_window("Choose an effect to activate.", DuelPrompt.Mode.PICK_CARD,
				func(index: int): act(damage_choices[index]), Callable(), labels)
			if pass_choice.is_empty():
				choose.call()
			else:
				show_chain_query()
		return
	if not pass_choice.is_empty():
		show_chain_query()
		return
	if snapshot.prompt == null:
		return
	if legal_actions().any(func(choice): return choice.get("tribute_notice", false)):
		open_prompt_window("Tribute one of your monsters", DuelPrompt.Mode.NOTICE)
		return
	var fusions := legal_actions().filter(func(choice): return choice.action == "fusion_target" and choice.has("card"))
	if not fusions.is_empty():
		fusion_material_notice = false
		open_prompt_window("Select from the list a [color=#75c9ef]Fusion Monster[/color] that you wish to [color=#ef8ab5]Special Summon[/color].",
			DuelPrompt.Mode.OK, func():
				var cancel := find_action("cancel_selection")
				open_deck_card_list(fusions.map(func(choice): return choice.card), {
					"locations": fusions.map(func(choice): return choice.location), "flash_pick": true,
					"complete": func(index: int): act(fusions[index]),
					"cancel": act.bind(cancel) if not cancel.is_empty() else Callable()}))
		return
	var fusion := fusion_prompt()
	if fusion.get("stage") == "materials" and not fusion_material_notice:
		fusion_material_notice = true
		var count := int(fusion.minimum)
		var wording := "[color=#ef8ab5]%d[/color] monsters" % count if count > 1 else "monsters"
		open_prompt_window("Select %s that you wish to use as [color=#75c9ef]Fusion material[/color]." % wording,
			DuelPrompt.Mode.OK, show_effect_prompt)
		return
	if is_summon_position_prompt():
		show_summon_position(snapshot.prompt.get("position_card", fusion.get("card")),
			fusion.get("stage") == "position")
		return
	var ritual_targets := legal_actions().filter(func(choice): return choice.action == "ritual_target")
	if not ritual_targets.is_empty():
		open_prompt_window("Select the monster you wish to [color=#ef8ab5]Ritual Summon[/color].",
			DuelPrompt.Mode.OK, func():
				open_deck_card_list(ritual_targets.map(func(choice): return choice.card), {
					"locations": ritual_targets.map(func(choice): return choice.location),
					"flash_pick": true, "complete": func(index: int): act(ritual_targets[index])}))
		return
	var sum_choice := find_action("select_sum")
	if not sum_choice.is_empty():
		show_ritual_requirement(sum_choice)
		return
	var group := find_action("select_group")
	if not group.is_empty():
		var cancel := find_action("cancel_selection")
		var options := target_list_options(group.targets)
		options.merge({"ordering": true, "partial": true, "minimum": group.minimum,
			"maximum": group.maximum, "locations": group.targets, "flash_grave_picks": true,
			"complete": func(indices: Array): act(group, false, indices),
			"cancel": act.bind(cancel) if not cancel.is_empty() else Callable()})
		open_deck_card_list(group.cards, options)
		return
	var toggles := legal_actions().filter(func(choice): return choice.action in ["select_toggle", "unselect_toggle"])
	if toggles.any(func(choice): return int(choice.location[1]) not in [2, 4, 8]):
		var marked: Array = []
		for i in range(toggles.size()):
			if toggles[i].action == "unselect_toggle":
				marked.append(i)
		var confirm := find_action("finish_selection")
		var cancel := find_action("cancel_selection")
		var locations := toggles.map(func(choice): return choice.location)
		var options := target_list_options(locations)
		options.merge({"locations": locations, "marked": marked, "flash_grave_picks": true,
			"complete": func(index: int): act(toggles[index]),
			"confirm": act.bind(confirm) if not confirm.is_empty() else Callable(),
			"cancel": act.bind(cancel) if not cancel.is_empty() else Callable()})
		open_deck_card_list(toggles.map(func(choice): return choice.card), options)
		return
	var heads := find_action("coin_heads")
	var tails := find_action("coin_tails")
	if not heads.is_empty() and not tails.is_empty():
		open_prompt_window("Coin-toss Selection", DuelPrompt.Mode.COIN, act.bind(heads), act.bind(tails))
		return
	var effect_options := legal_actions().filter(func(choice): return choice.action == "select_option")
	if not effect_options.is_empty():
		var labels: Array[String] = []
		for choice in effect_options:
			labels.append(str(choice.option_text))
		open_prompt_window(str(effect_options[0].option_question), DuelPrompt.Mode.SELECT_OPTION,
			func(index: int): act(effect_options[index]), Callable(), labels)
		return
	var races := legal_actions().filter(func(choice): return choice.action == "announce_race")
	if not races.is_empty():
		var portraits: Array = []
		for choice in races:
			portraits.append({"label": choice.race_name, "race": int(choice.race_mask)})
		open_prompt_window("Choose a monster Type.", DuelPrompt.Mode.RACE,
			func(index: int): act(races[index]), Callable(), [], 0, portraits)
		return
	var numbers := legal_actions().filter(func(choice): return choice.action == "announce_number")
	if not numbers.is_empty():
		var names: Array[String] = []
		for choice in numbers:
			names.append(str(int(choice.number)))
		open_prompt_window("Choose a number.", DuelPrompt.Mode.PICK_CARD,
			func(index: int): act(numbers[index]), Callable(), names)
		return
	var order := find_action("sort_deck")
	if not order.is_empty():
		open_prompt_window("Switch the order of the cards.", DuelPrompt.Mode.OK, func():
			open_deck_card_list(order.cards, {"ordering": true, "partial": order.get("partial", false),
				"complete": func(slots: Array): act(order, false, slots)}))
		return
	var targets := legal_actions().filter(func(choice):
		return (choice.action in ["effect_target", "equip_target", "grave_target", "search_card"]
			and choice.get("location") != null))
	if targets.any(func(choice): return int(choice.location[1]) in [1, 16, 32, 64]):
		if targets.all(func(choice): return choice.action == "search_card"):
			show_deck_search(targets)
		else:
			show_pile_targets(targets)
		return
	var opponent_hand_target := find_action("opponent_hand_target")
	if not opponent_hand_target.is_empty():
		var cancel := find_action("cancel_selection")
		open_prompt_window("Select a card from your opponent’s hand.", DuelPrompt.Mode.OK, Callable(),
			act.bind(cancel) if not cancel.is_empty() else Callable())
		return
	var hand_target := find_action("hand_to_deck_target")
	var hand_group := find_action("hand_to_deck_group")
	if not hand_target.is_empty() or not hand_group.is_empty():
		var from_opponent := not hand_target.is_empty() and int(hand_target.location[0]) == 1
		var count := int(hand_group.get("count", 1))
		var question := ("Select a card from your opponent’s hand." if from_opponent
			else "Select %s from your hand to return to the Deck." % ("a card" if count == 1 else "%d cards" % count))
		var cancel := find_action("cancel_selection")
		open_prompt_window(question, DuelPrompt.Mode.OK, Callable(),
			act.bind(cancel) if not cancel.is_empty() else Callable())
		return
	if not find_action("effect_summon_target").is_empty():
		open_prompt_window("Select monster to summon.", DuelPrompt.Mode.NOTICE)
		return
	var discard_group := find_action("discard_group")
	if not find_action("discard").is_empty() or not discard_group.is_empty():
		open_prompt_window("Discard from your hand.", DuelPrompt.Mode.NOTICE,
			Callable(), Callable(), [], int(discard_group.get("count", 1)))
		return
	var yes := find_action("yes")
	var no := find_action("no")
	if not yes.is_empty() and not no.is_empty():
		var question := "Do you want to use the effect?" if selected_attacker < 0 else "Attack directly?"
		if yes.has("card_name") and selected_attacker < 0:
			question = "Activate the effect of [color=#75c9ef]%s[/color]?" % str(yes.card_name)
		show_yes_no(question, act.bind(yes), act.bind(no))
	elif legal_actions().any(func(choice): return choice.action in EFFECT_TARGET_ACTIONS):
		var cancel := find_action("cancel_selection")
		open_prompt_window(target_prompt_text(), DuelPrompt.Mode.OK, Callable(),
			act.bind(cancel) if not cancel.is_empty() else Callable())


func show_debug_pile(close_choice: Dictionary) -> void:
	var choices := legal_actions().filter(func(choice): return choice.action == "debug_take_card")
	if choices.is_empty():
		act(close_choice)
		return
	var deck := int(choices[0].location[1]) == 1
	if deck:
		choices.sort_custom(func(a, b): return str(a.card.name).nocasecmp_to(str(b.card.name)) < 0)
	open_deck_card_list(choices.map(func(choice): return choice.card), {
		"graveyard": not deck, "complete": func(index: int): act(choices[index]),
		"cancel": act.bind(close_choice)})


func show_yes_no(question: String, on_yes: Callable, on_no: Callable) -> void:
	open_prompt_window(question, DuelPrompt.Mode.YES_NO, on_yes, on_no)


func show_deck_search(choices: Array) -> void:
	var offers: Array[Dictionary] = []
	var seen := {}
	for choice in choices:
		var card = choice.get("card")
		if card != null:
			if seen.has(card.id):
				continue
			seen[card.id] = true
		offers.append(choice)
	show_pile_targets(offers)


func show_pile_targets(choices: Array) -> void:
	var locations := choices.map(func(choice): return choice.location)
	var cancel := find_action("cancel_selection")
	var options := target_list_options(locations)
	options.merge({"locations": locations, "flash_grave_picks": true, "complete": func(index: int): act(choices[index]),
		"cancel": act.bind(cancel) if not cancel.is_empty() else Callable()})
	open_deck_card_list(choices.map(func(choice): return choice.get("card")), options)


func target_list_options(locations: Array) -> Dictionary:
	if locations.is_empty():
		return {}
	var seat := int(locations[0][0])
	var zone := int(locations[0][1])
	if locations.all(func(location): return int(location[0]) == seat and int(location[1]) == zone):
		return {"seat": seat, "graveyard": zone == 16, "extra_deck": zone == 64}
	return {}


func open_deck_card_list(cards: Array, options: Dictionary) -> DuelDeckList:
	deck_list = create_card_list(cards, options)
	sync_pile_list_input()
	return deck_list


func inspector_scroll_hit(point: Vector2) -> bool:
	if not inspector.is_visible_in_tree():
		return false
	var local := inspector.surface.get_global_transform_with_canvas().affine_inverse() * point
	return Rect2(8, 365, 197, 162).has_point(local)


func create_card_list(cards: Array, options: Dictionary) -> DuelDeckList:
	var panel := DuelDeckList.new()
	panel.name = "DuelDeckList"
	add_child(panel)
	if is_instance_valid(pile_list):
		move_child(pile_list, -1)
	options.merge({"bounds": card_list_bounds.bind(int(options.get("seat", 0))),
		"timing": effects.playback_scale, "pictures": card_texture,
		"inspect": inspect_card_on_hover, "inspector_scroll_hit": inspector_scroll_hit,
		"back": card_back, "owner_corners": create_owner_corners})
	panel.setup(board_surface, duel_art, cards, options)
	return panel


func card_list_bounds(seat: int) -> Rect2:
	var board_scale := board_surface.size / FIELD_REGION.size
	var pile: Button = ui_buttons["grave:%d" % seat]
	var well: Control = pile.get_node("GraveWell")
	var to_board := board_surface.get_global_transform_with_canvas().affine_inverse()
	var well_rect := (to_board * well.get_global_transform_with_canvas()) * Rect2(Vector2.ZERO, well.size)
	var side := 1.0 if seat == 0 else -1.0
	var field_edge: float = (SIDE_WELL_CENTERS.field[seat].x + side * FIELD_WELL_HALF_WIDTH) * board_scale.x
	var grave_edge := well_rect.position.x if seat == 0 else well_rect.end.x
	var deck_edge: float = (SIDE_WELL_CENTERS.deck[seat].y + side * DECK_WELL_HALF_HEIGHT) * board_scale.y
	var top := well_rect.position.y if seat == 0 else deck_edge
	var bottom := deck_edge if seat == 0 else well_rect.end.y
	return Rect2(minf(field_edge, grave_edge), top, absf(grave_edge - field_edge), bottom - top)


func fusion_prompt() -> Dictionary:
	var prompt = snapshot.get("prompt")
	return prompt.get("fusion", {}) if prompt != null else {}


func fusion_mark_key(location: Array) -> Vector3i:
	return Vector3i(int(location[0]), int(location[1]), int(location[2]))


func show_fusion_material_mark(art: TextureRect, location: Array) -> void:
	var key := fusion_mark_key(location)
	if not fusion_mark_started.has(key):
		fusion_mark_started[key] = DuelAnimationClock.now_usec()
	effects.add_fusion_mark(art, int(fusion_mark_started[key]))


func is_summon_position_prompt() -> bool:
	return not snapshot.is_empty() and snapshot.prompt != null and int(snapshot.prompt.kind) == 19


func show_summon_position(card, fusion := false) -> void:
	var offers := legal_actions().filter(func(choice): return str(choice.action).begins_with("summon_"))
	if offers.size() == 1:
		act(offers[0])
		return
	var portraits: Array = []
	var face := card_texture(card) if card != null else card_back
	for offer in offers:
		var action := str(offer.action)
		portraits.append({"label": ACTIONS.get(action, action),
			"owner": int(card.get("owner", 0)) if card != null else 0,
			"texture": card_back if action.begins_with("summon_set") else face,
			"angle": PI * 0.5 if action.ends_with("defense") else 0.0})
	var prompt_id := int(snapshot.prompt.id)
	await get_tree().create_timer(DuelEffects.FIELD_VIDEO_FRAME * effects.playback_scale, false).timeout
	if not is_summon_position_prompt() or int(snapshot.prompt.id) != prompt_id or pending:
		return
	open_prompt_window("Select display position of card.", DuelPrompt.Mode.POSITION,
		func(index: int):
			if fusion:
				fusion_position_ready_at = DuelAnimationClock.now_usec() + roundi(3 * DuelEffects.FIELD_VIDEO_FRAME
					* effects.playback_scale * 1000000.0)
			act(offers[index]), Callable(), [], 0, portraits)


func open_prompt_window(question: String, mode: DuelPrompt.Mode, on_yes := Callable(), on_no := Callable(),
		entries: Array[String] = [], discard_count := 0, portraits: Array = [], requirement: Dictionary = {}) -> void:
	close_prompt_window()
	clear_card_badge()
	clear_field_cursor()
	action_help.dismiss()
	var dialog := DuelPrompt.new()
	dialog.name = "DuelPrompt"
	prompt_window = dialog
	duel_details.hide()
	add_child(dialog)
	if is_instance_valid(pile_list):
		move_child(pile_list, -1)
		sync_pile_list_input()
	dialog.setup(board_surface, duel_art, question, effects.playback_scale, mode, entries, discard_count, card_back, portraits, create_owner_corners, requirement)
	var finish := func(accepted: bool):
		if prompt_window != dialog:
			return
		prompt_window = null
		refresh_duel_prompt_controls()
		var callback := on_yes if accepted else on_no
		if mode in [DuelPrompt.Mode.PICK_CARD, DuelPrompt.Mode.POSITION, DuelPrompt.Mode.SELECT_OPTION, DuelPrompt.Mode.RACE] and accepted:
			callback.call(dialog.picked_index)
		elif callback.is_valid():
			callback.call()
	dialog.answered.connect(finish, CONNECT_ONE_SHOT)


func close_prompt_window() -> void:
	if is_instance_valid(prompt_window):
		prompt_window.hide()
		prompt_window.queue_free()
		prompt_window = null


func refresh_duel_prompt_controls() -> void:
	duel_details.visible = (not is_instance_valid(prompt_window)
		and (instructions.visible or decision_row.get_child_count() > 0))


func sum_group_contains(group: Array, index: int) -> bool:
	return group.any(func(value): return int(value) == index)


func sum_material_available(choice: Dictionary, index: int) -> bool:
	return ritual_selected.has(index) or choice.valid_groups.any(
		func(group): return sum_group_contains(group, index) and ritual_selected.all(
			func(i): return sum_group_contains(group, int(i))))


func sum_material_at_point(choice: Dictionary, point: Vector2) -> int:
	# Use the actual displayed artwork bounds, even under the notice frame.
	var best := -1
	var best_z := -2147483648
	for index in range(choice.targets.size()):
		var location: Array = choice.targets[index]
		if int(location[1]) not in [2, 4, 8]:
			continue
		var art := effect_target_art(location)
		if not is_instance_valid(art) or not art.is_visible_in_tree() or art.texture == null:
			continue
		var local: Vector2 = art.get_global_transform_with_canvas().affine_inverse() * point
		if not Rect2(Vector2.ZERO, art.size).has_point(local):
			continue
		var z := art.z_index
		var parent := art.get_parent()
		while parent != null and parent != board_surface:
			if parent is CanvasItem:
				z += parent.z_index
			parent = parent.get_parent()
		if z >= best_z:
			best_z = z
			best = index
	return best


func show_ritual_requirement(choice: Dictionary) -> void:
	var requirement := str(choice.get("unit", "Level"))
	var question := "Select monsters to offer as [color=#75c9ef]Ritual material[/color]."
	if not choice.has("ritual"):
		question = "Select materials to satisfy the required " + requirement + "."
	open_prompt_window(question, DuelPrompt.Mode.NOTICE, Callable(), Callable(), [], 0, [], choice)
	if choice.targets.any(func(location): return int(location[1]) not in [2,4,8]):
		var labels: Array = choice.cards
		# Mixed hand/field/GY materials must stay selectable across multiple
		# picks, rather than closing the browser after the first material.
		var material_list := open_deck_card_list(labels, {"locations": choice.targets,
			"partial": false, "can_pick": func(index: int): return sum_material_available(choice, index),
			"live_pick": func(index: int):
				pick_sum_material(choice, index)
				if is_instance_valid(deck_list):
					deck_list.ranks.assign(ritual_selected)
					deck_list.draw_cards()})
		material_list.ranks.assign(ritual_selected)
		

func pick_sum_material(choice: Dictionary, index: int) -> void:
	if pending or playing_animation or index < 0 or index >= choice.targets.size():
		return
	if ritual_selected.has(index):
		ritual_selected.erase(index)
	else:
		var proposed := ritual_selected + [index]
		if not choice.valid_groups.any(func(group): return proposed.all(func(i): return sum_group_contains(group, int(i)))):
			return
		ritual_selected.append(index)
	var total := int(choice.get("mandatory_total", 0))
	for i in ritual_selected:
		total += int(choice.values[i])
	if is_instance_valid(prompt_window) and is_instance_valid(prompt_window.ritual_progress):
		prompt_window.ritual_progress.set_amount(total)
	if choice.valid_groups.any(func(group): return group.size() == ritual_selected.size() and ritual_selected.all(func(i): return sum_group_contains(group, int(i)))):
		playing_animation = true
		await get_tree().create_timer(0.35 * effects.playback_scale, false).timeout
		playing_animation = false
		close_prompt_window()
		act(choice, false, ritual_selected.duplicate())


func target_prompt_text() -> String:
	for item in legal_actions():
		match str(item.action):
			"effect_target": return str(item.get("prompt_text", "Choose a target for the effect."))
			"equip_target": return "Choose the monster you want to equip."
			"effect_group": return "Choose %d of your monsters for the effect." % (item.targets.size() - selected_group.size())
			"grave_target": return "Choose a card from the Graveyard."
	return ""


func show_result() -> void:
	close_prompt_window()
	effects.sfx.stop_music()
	surrender_requested = false
	var winner = snapshot.result.winner
	var headline := "Draw" if winner == null else ("Victory" if int(winner) == 0 else "Defeat")
	var reasons := {1: "Life Points reached zero.", 2: "A player could not draw a card."}
	var message := str(reasons.get(int(snapshot.result.reason), "The duel has ended."))
	if bool(snapshot.result.get("surrendered", false)):
		effects.sfx.stop_all()
		message = "You surrendered."
	var center := result_layer()
	var card := panel(center, PANEL, GOLD, 12)
	card.custom_minimum_size.x = 440
	var content := padded_column(card, 26, 24, 14)
	title(content, headline, 42)
	label_item(content, message, 17, MUTED)
	if snapshot.get("wc2004_record_error", false):
		label_item(content, "The WC 2004 record could not be saved.", 15, GOLD)
	var buttons := row(content, 10)
	ui_buttons["rematch"] = button_item(buttons, "Rematch", func():
		selected_card = null
		selected_location = []
		send({"command": "rematch", "classic_field_spells": classic_field_spells, "house_rules": house_rules}), true)
	ui_buttons["result_menu"] = button_item(buttons, "WC 2004" if wc2004_open else "Deck Menu",
		func(): send({"command": "menu"}))


func result_layer() -> CenterContainer:
	var shade := ColorRect.new()
	shade.color = Color(0.019, 0.036, 0.039, 0.82)
	add_child(shade)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.z_index = 2
	overlay = shade
	var center := CenterContainer.new()
	shade.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	return center


func show_waiting(message: String, can_return := false) -> void:
	active_stat_changes.clear()
	disarm_surrender()
	duel_cursor.set_active(false)
	reset_body()
	instructions.text = ""
	back_button.visible = can_return
	var center := CenterContainer.new()
	center.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_child(center)
	var card := panel(center, PANEL, BORDER, 10)
	var content := padded_column(card, 26, 22, 12)
	label_item(content, message, 18, IVORY)
	if can_return:
		button_item(content, "Deck Menu", func(): send({"command": "menu"}))


func reset_body(preserve_tribute_markers := false, preserve_pile_list := false) -> void:
	close_prompt_window()
	if not preserve_pile_list:
		close_pile_list()
	direct_attack_art = null
	direct_unhighlight_at = -1
	clear_card_badge()
	clear_field_cursor()
	action_help.dismiss()
	if not preserve_tribute_markers:
		effects.clear_tribute_markers()
	placement_tributes.clear()
	debug_button.hide()
	chain_button.hide()
	pause_button.hide()
	ai_log_button.hide()
	outside_card_button.hide()
	card_picker_button.hide()
	for button in house_rule_buttons.values():
		button.hide()
	if control_buttons.get_parent() != menu_row:
		control_buttons.reparent(menu_row, false)
		control_buttons.columns = 3
		for button: Button in [back_button, options_button, debug_button, chain_button, pause_button, ai_log_button]:
			button.text = button.text.replace("\n", " ")
			style_button(button)
	for slot in reserved_button_slots:
		slot.custom_minimum_size.x = 70.0
		slot.hide()
	if is_instance_valid(phase_rail):
		phase_rail.get_parent().remove_child(phase_rail)
		phase_rail.queue_free()
		phase_rail = null
	if duel_details.get_parent() != screen_frame:
		duel_details.reparent(screen_frame, false)
	duel_details.hide()
	if inspector.get_parent() != self:
		inspector.reparent(self, false)
	inspector.hide()
	menu_header.show()
	padding(screen_margins, 30, 22)
	effects.clear_landed_cards()
	close_card_menu()
	clear_children(decision_row)
	clear_children(body)
	if is_instance_valid(overlay):
		remove_child(overlay)
		overlay.queue_free()
		overlay = null
	ui_buttons.clear()


func legal_actions() -> Array:
	if snapshot.is_empty() or snapshot.prompt == null:
		return []
	return snapshot.prompt.actions


func same_location(first: Array, second: Array) -> bool:
	return first.size() == 3 and second.size() == 3 and int(first[0]) == int(second[0]) and \
		int(first[1]) == int(second[1]) and int(first[2]) == int(second[2])


func contains_location(locations: Array, location: Array) -> bool:
	return locations.any(func(item): return same_location(item, location))


func group_slot_available(location: Array) -> bool:
	var sum_choice := find_action("select_sum")
	if not sum_choice.is_empty():
		for index in range(sum_choice.targets.size()):
			if same_location(location, sum_choice.targets[index]):
				return sum_material_available(sum_choice, index)
		return false
	if contains_location(selected_group, location):
		return true
	for choice in legal_actions():
		if (str(choice.action) in GROUP_ACTIONS and contains_location(choice.targets, location)
				and selected_group.all(func(pick): return contains_location(choice.targets, pick))):
			return true
	return false


func is_tribute_selection() -> bool:
	return not find_action("tribute_group").is_empty() or not find_action("tribute").is_empty()


func pick_group_slot(location: Array) -> void:
	var sum_choice := find_action("select_sum")
	if not sum_choice.is_empty():
		for index in range(sum_choice.targets.size()):
			if same_location(location, sum_choice.targets[index]):
				await pick_sum_material(sum_choice, index)
				return
		return
	var discard := find_action("discard_group")
	if not discard.is_empty():
		await pick_discard(location, discard)
		return
	var tribute := is_tribute_selection()
	for index in range(selected_group.size()):
		if same_location(selected_group[index], location):
			selected_group.remove_at(index)
			if tribute:
				effects.clear_tribute_marker(tribute_key(location))
				update_actions()
			else:
				render_duel()
			return
	selected_group.append(location)
	if tribute:
		effects.mark_tribute(tribute_key(location), effect_target_art(location))
	for choice in legal_actions():
		if (str(choice.action) in GROUP_ACTIONS and int(choice.get("count", choice.targets.size())) == selected_group.size()
				and selected_group.all(func(pick): return contains_location(choice.targets, pick))):
			act(choice)
			return
	if tribute:
		update_actions()
	else:
		render_duel()


func pick_discard(location: Array, choice: Dictionary) -> void:
	if contains_location(selected_group, location) or not contains_location(choice.targets, location):
		return
	var slot := int(location[2])
	var visible_slot := slot - selected_group.filter(func(pick): return int(pick[2]) < slot).size()
	var card: Dictionary = snapshot.hand[slot]
	var owner := int(card.get("owner", 0))
	selected_group.append(location)
	var remaining := int(choice.count) - selected_group.size()
	if is_instance_valid(prompt_window):
		prompt_window.set_remaining_discards(remaining)
		if remaining == 0:
			prompt_window.dismiss_notice()
	playing_animation = true
	clear_card_badge()
	await animate_discard({"hand_index": visible_slot, "card": card, "grave_player": owner,
		"grave_count": grave_meters[owner].text.to_int() + 1}, 0)
	# The engine accepts the full selection together. Its moves confirm these flights.
	previewed_discards.append(int(card.id))
	playing_animation = false
	if remaining == 0:
		act(choice)


func offered_at(location: Array) -> Array:
	return legal_actions().filter(func(choice):
		return choice.location != null and same_location(choice.location, location))


func find_action(name: String) -> Dictionary:
	for choice in legal_actions():
		if str(choice.action) == name:
			return choice
	return {}


func act(choice: Dictionary, tribute_confirmed := false, deck_order := []) -> void:
	if choice.is_empty() or duel_paused or pending or playing_animation or snapshot.prompt == null:
		return
	var action := str(choice.action)
	if is_instance_valid(prompt_window) and (prompt_window.mode != DuelPrompt.Mode.NOTICE
			or (action not in ["discard", "discard_group", "cancel_selection", "effect_summon_target"] and not choice.get("tribute_notice", false))):
		return
	chain_selecting = false
	chain_query = false
	if action == "place":
		for tile in ui_buttons.values():
			var mark := tile.get_node_or_null("PlacementMark") as Label
			if mark != null:
				mark.hide()
	if action in ["tribute_summon", "tribute_set"] and not tribute_confirmed:
		var monster: Dictionary = snapshot.hand[int(choice.location[2])]
		var tribute_count := 2 if int(monster.level) >= 7 else 1
		var verb := "Summoning" if action == "tribute_summon" else "Setting"
		var action_text := "Summon" if action == "tribute_summon" else "Set"
		var cost := "1 Tribute" if tribute_count == 1 else "2 Tributes"
		var question := "%s this monster requires [color=#ef8ab5]%s[/color].\nDo you wish to [color=#75c9ef]%s[/color]?" \
			% [verb, cost, action_text]
		show_yes_no(question, act.bind(choice, true), Callable())
		return
	if action == "cancel_selection":
		clicked_monster_flash = Vector3i(-1, -1, -1)
		previewed_discards.clear()
		effects.clear_tribute_markers()
		special_summon_clicked_at = -1
	elif action == "tribute":
		var offering := effect_target_art(choice.location)
		clear_card_highlight(offering)
		effects.mark_tribute(tribute_key(choice.location), offering)
	elif action == "untribute":
		effects.clear_tribute_marker(tribute_key(choice.location))
	if action == "activate" and not choice.has("activation_flash_card") and choice.location != null and int(choice.location[1]) == 2:
		spell_activation_clicked_at = DuelAnimationClock.now_usec()
	elif action == "activate" and choice.location != null and int(choice.location[1]) == 8:
		set_activation_clicked_at = DuelAnimationClock.now_usec()
	elif action == "place" and not automatic_placement and spell_activation_clicked_at >= 0:
		spell_activation_clicked_at = DuelAnimationClock.now_usec()
	if action in ["normal_summon", "set_monster"] or (action == "place" and not automatic_placement and monster_placement_clicked_at >= 0):
		monster_placement_clicked_at = DuelAnimationClock.now_usec()
	if action == "reposition":
		var art := effect_target_art(choice.location)
		if art != null and art.texture == card_back:
			flip_summon_clicked_at = DuelAnimationClock.now_usec()
			clear_card_highlight(art)
	if action in EFFECT_TARGET_ACTIONS or action in ["hand_to_deck_target", "hand_to_deck_group", "opponent_hand_target"]:
		var locations: Array = selected_group if action == "hand_to_deck_group" else choice.get("targets", [choice.location])
		for location in locations:
			if int(location[1]) != 16:
				effect_target_clicked_at = DuelAnimationClock.now_usec()
				clear_card_highlight(effect_target_art(location))
	if fusion_prompt().get("stage") == "materials" and action in ["select_toggle", "unselect_toggle"]:
		var material := effect_target_art(choice.location)
		if material != null:
			clear_card_highlight(material)
			if action == "select_toggle":
				show_fusion_material_mark(material, choice.location)
			else:
				fusion_mark_started.erase(fusion_mark_key(choice.location))
				var mark := material.get_node_or_null("FusionMaterialMark")
				if mark != null:
					mark.queue_free()
	var request := {"command": "act", "prompt": int(snapshot.prompt.id), "action": int(choice.id)}
	if action in ["discard_group", "hand_to_deck_group", "tribute_group"]:
		request["slots"] = selected_group.map(func(location): return int(location[2]))
	elif action in ["sort_deck", "select_group", "select_sum"]:
		request["slots"] = deck_order
	if action == "effect_summon_target":
		preferred_summon_position = str(choice.get("preferred_position", "" if bool(choice.get("effect_special_summon", false)) else "summon_attack"))
		monster_placement_clicked_at = DuelAnimationClock.now_usec()
		# This is an engine-selected effect summon, not an ordinary
		# tribute-summon request. Do not retain the old notice as a gate.
		close_prompt_window()
	if action == "special_summon":
		preferred_summon_position = str(choice.get("preferred_position", ""))
		special_summon_clicked_at = DuelAnimationClock.now_usec()
	elif action == "place" and not automatic_placement and special_summon_clicked_at >= 0 and int(choice.location[1]) == 4:
		special_summon_clicked_at = DuelAnimationClock.now_usec()
	if str(snapshot.phase[0]) == "battle" and action in ["main_phase_2", "end_phase"]:
		clear_attack_markers()
	if action == "attack":
		selected_attacker = int(choice.location[2])
		attack_ready.erase(selected_attacker)
		var tile: Button = ui_buttons["field:0:%d" % selected_attacker]
		var marker = tile.get_node_or_null("AttackSword")
		attack_clicked_at = DuelAnimationClock.now_usec()
		if snapshot.board[1].is_empty():
			direct_attack_art = tile.find_child("CardArt", true, false) as TextureRect
			direct_unhighlight_at = attack_clicked_at + roundi(DuelEffects.DIRECT_UNHIGHLIGHT * effects.attack_time_scale() * 1000000.0)
		elif marker != null:
			# Wait for the engine to publish the target or direct-attack prompt.
			attack_clicked_at = -1
			marker.set_targeting(false)
	elif selected_attacker >= 0 and action in ["attack_target", "cancel_selection", "yes", "no"]:
		var tile: Button = ui_buttons["field:0:%d" % selected_attacker]
		var marker := tile.get_node_or_null("AttackSword")
		attack_clicked_at = DuelAnimationClock.now_usec() if action in ["attack_target", "yes"] else -1
		if marker != null:
			if action == "no":
				marker.set_targeting(true)
			else:
				marker.set_process(false)
				if attack_clicked_at < 0:
					marker.hide()
		if action == "attack_target":
			var defender: Control = ui_buttons.get("field:%d:%d" % [int(choice.location[0]), int(choice.location[2])])
			if defender != null:
				clear_card_highlight(defender.find_child("CardArt", true, false) as TextureRect)
		if action != "no":
			selected_attacker = -1
	selected_location = []
	selected_group.clear()
	close_card_menu()
	if is_instance_valid(instructions):
		instructions.text = "Resolving…"
	var keep_list := is_instance_valid(grave_tribute_list) and deck_list == grave_tribute_list \
		and action in ["select_toggle", "unselect_toggle"] and int(choice.location[1]) == 16
	send(request, keep_list)
	if action == "activate" and pending:
		play_clicked_monster_flash(choice)


func play_clicked_monster_flash(choice: Dictionary) -> void:
	clicked_monster_flash = Vector3i(-1, -1, -1)
	if not choice.has("activation_flash_card") or choice.get("damage_calculation", false) \
			or choice.get("mandatory_chain_order", false):
		return
	var location: Array = choice.location
	var source := effect_target_art(location)
	if source == null or source.texture == null or source.texture == card_back:
		return
	clicked_monster_flash = Vector3i(int(location[1]), int(location[2]), int(choice.activation_flash_card))
	clicked_monster_flash_running = true
	await effects.show_card_activation(source, 0.0, true, DuelEffects.SPELL_FLASH_TIME,
		DuelEffects.SPELL_RESOLVE_DELAY, false, false, true)
	clicked_monster_flash_running = false


func texture_at(path: String) -> Texture2D:
	if not path.is_empty() and not images.has(path):
		var picture := Image.load_from_file(path)
		images[path] = ImageTexture.create_from_image(picture) if picture != null and not picture.is_empty() else null
	return images.get(path, null)


func card_texture(card: Dictionary, fetch_upgrade := true) -> Texture2D:
	var path := str(card.get("image", ""))
	var frame := texture_at(path)
	var code := int(card.id)
	# A custom card is local-only; never replace it with an online lookup.
	if code == 90002004:
		return frame if frame != null else card_back
	var anime_manga := bool(card.get("anime_manga", false))
	if bool(card.get("artwork_selected", false)):
		return frame
	if anime_manga and fetch_upgrade and card_image_fetcher.is_rejected(card):
		return card_image_fetcher.blank_face
	if code != 70781052:
		if fetch_upgrade and (path.is_empty() or path.get_file().get_basename() == str(code)):
			if anime_manga:
				return card_image_fetcher.artwork(code, frame, card_back, str(card.name))
			return card_image_fetcher.artwork(code, frame, card_back)
		return frame
	const key := "summoned-skull-original"
	if not images.has(key):
		var artwork := Image.load_from_file(ProjectSettings.globalize_path("res://assets/summoned_skull.png"))
		if artwork == null or artwork.is_empty():
			images[key] = frame
		elif frame == null:
			images[key] = ImageTexture.create_from_image(artwork)
		else:
			var face := frame.get_image()
			# The local card scan supplies the frame, title, and printed stats.
			var size_scale := Vector2(face.get_size()) / Vector2(813, 1185)
			var opening := Rect2i(Vector2i(Vector2(97, 217) * size_scale),
				Vector2i(Vector2(620, 619) * size_scale))
			artwork.convert(face.get_format())
			artwork.resize(opening.size.x, opening.size.y, Image.INTERPOLATE_LANCZOS)
			face.blit_rect(artwork, Rect2i(Vector2i.ZERO, artwork.get_size()), opening.position)
			images[key] = ImageTexture.create_from_image(face)
	return images[key]


func monster_card_angle(seat: int, in_attack: bool) -> float:
	return (0.0 if seat == 0 else -PI) + (0.0 if in_attack else PI * 0.5)


func card_art(parent: Control, texture: Texture2D, angle: float, on_field: bool, caption_side := 0) -> Control:
	var frame := Control.new()
	frame.size_flags_vertical = Control.SIZE_EXPAND_FILL
	frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var picture := TextureRect.new()
	picture.name = "CardArt"
	picture.texture = texture
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	picture.rotation = angle
	picture.set_meta("OnField", on_field)
	picture.set_meta("CaptionSide", caption_side)
	frame.add_child(picture)
	var fit := func(): fit_card_picture(picture)
	frame.resized.connect(fit)
	parent.add_child(frame)
	fit.call()
	return frame


func fit_card_picture(picture: TextureRect) -> void:
	var frame := picture.get_parent() as Control
	var reference: WeakRef = picture.get_meta("SizeReference", null) if picture.has_meta("SizeReference") else null
	var tile := reference.get_ref() as Control if reference != null else null
	var bounds := monster_picture_bounds(tile) if tile != null else frame.size
	picture.size = field_picture_size(bounds) if picture.get_meta("OnField", false) else portrait_card_size(bounds)
	picture.pivot_offset = picture.size * 0.5
	picture.position = fitted_card_position(picture)


func fitted_card_position(picture: Control) -> Vector2:
	var frame := picture.get_parent() as Control
	var centered := (frame.size - picture.size) * 0.5
	centered.y += monster_caption_offset(frame.size.y, picture.size.y, int(picture.get_meta("CaptionSide", 0)))
	if picture.has_meta("WellOffset"):
		centered += Vector2(picture.get_meta("WellOffset")) * board_surface.size / FIELD_REGION.size
	return centered


func monster_caption_offset(frame_height: float, visual_height: float, side: int) -> float:
	return side * maxf(0.0, frame_height - visual_height) * 0.325


func monster_picture_bounds(tile: Control) -> Vector2:
	return tile.size - FIELD_CARD_PADDING * 2.0 - Vector2(0, DuelStats.CAPTION_HEIGHT + CARD_CAPTION_GAP)


func field_picture_size(bounds: Vector2) -> Vector2:
	return portrait_card_size(bounds) * FIELD_CARD_SCALE * Vector2(FIELD_CARD_WIDTH_SCALE, 1.0)


func portrait_card_size(bounds: Vector2) -> Vector2:
	var height := maxf(0.0, minf(bounds.y, bounds.x / CARD_ASPECT))
	return Vector2(height * CARD_ASPECT, height)


func padded_column(parent: Node, horizontal: int, vertical: int, separation: int) -> VBoxContainer:
	var margins := MarginContainer.new()
	parent.add_child(margins)
	if parent is Window:
		margins.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	padding(margins, horizontal, vertical)
	return column(margins, separation)


func padding(margins: MarginContainer, horizontal: int, vertical: int) -> void:
	margins.add_theme_constant_override("margin_left", horizontal)
	margins.add_theme_constant_override("margin_right", horizontal)
	margins.add_theme_constant_override("margin_top", vertical)
	margins.add_theme_constant_override("margin_bottom", vertical)


func column(parent: Control, separation: int) -> VBoxContainer:
	var layout := VBoxContainer.new()
	layout.add_theme_constant_override("separation", separation)
	parent.add_child(layout)
	return layout


func row(parent: Control, separation: int) -> HBoxContainer:
	var layout := HBoxContainer.new()
	layout.add_theme_constant_override("separation", separation)
	parent.add_child(layout)
	return layout


func title(parent: Control, text: String, points: int) -> Label:
	var result := label_item(parent, text, points, IVORY)
	var font := SystemFont.new()
	font.font_names = PackedStringArray(["Georgia", "Cambria"])
	result.add_theme_font_override("font", font)
	return result


func label_item(parent: Control, text: String, points: int, color: Color) -> Label:
	var item := Label.new()
	item.text = text
	item.add_theme_font_size_override("font_size", points)
	item.add_theme_color_override("font_color", color)
	parent.add_child(item)
	return item


func button_item(parent: Control, text: String, on_click: Callable, primary := false) -> Button:
	var item := Button.new()
	item.text = text
	style_button(item, primary)
	item.pressed.connect(on_click)
	parent.add_child(item)
	return item


func style_button(item: Button, primary := false, compact := false) -> void:
	item.custom_minimum_size.y = 42 if compact else 32
	item.clip_text = compact
	item.add_theme_font_size_override("font_size", 12 if compact else 15)
	item.add_theme_color_override("font_color", Color("#152322") if primary else IVORY)
	item.add_theme_color_override("font_hover_color", Color("#152322") if primary else IVORY)
	item.add_theme_color_override("font_pressed_color", Color("#152322") if primary else IVORY)
	item.add_theme_color_override("font_disabled_color", Color("#687b73"))
	var inset := 4 if compact else 12
	item.add_theme_stylebox_override("normal", box(Color("#d5ad70") if primary else DEEP, BORDER, 5, 1, inset))
	item.add_theme_stylebox_override("hover", box(GOLD if primary else Color("#1f3f3a"), GOLD, 5, 1, inset))
	item.add_theme_stylebox_override("pressed", box(Color("#f2d096") if primary else Color("#2a5549"), GOLD, 5, 1, inset))
	item.add_theme_stylebox_override("disabled", box(Color("#0e1c1c"), Color("#263c36"), 5, 1, inset))
	var focus := box(Color.TRANSPARENT, GREEN, 5, 1)
	item.add_theme_stylebox_override("focus", focus)


func panel(parent: Control, fill: Color, outline: Color, radius: int) -> PanelContainer:
	var card := PanelContainer.new()
	card.add_theme_stylebox_override("panel", box(fill, outline, radius, 1))
	parent.add_child(card)
	return card


func box(fill: Color, outline: Color, radius: int, border: int, inset := 0) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = outline
	style.set_border_width_all(border)
	style.set_corner_radius_all(radius)
	style.content_margin_left = inset
	style.content_margin_right = inset
	return style


func rule() -> HSeparator:
	var line := HSeparator.new()
	var color := StyleBoxLine.new()
	color.color = BORDER
	color.thickness = 1
	line.add_theme_stylebox_override("separator", color)
	return line


func spacer(parent: Control) -> void:
	var item := Control.new()
	item.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(item)


func clear_children(parent: Node) -> void:
	for item in parent.get_children():
		parent.remove_child(item)
		item.queue_free()
