extends Node

const ORDER := ["activate", "tribute_summon", "normal_summon", "place", "tribute", "tribute_group", "finish_selection",
	"battle_phase", "attack", "attack_target", "effect_target", "discard", "discard_group", "end_phase", "main_phase_2", "yes", "no"]
const ACTIVE_CUES := [&"start", &"turn_change", &"battle_turn", &"card_move", &"card_open",
	&"attack", &"damage", &"card_attacked_brake", &"ikenie", &"life_up"]

var room
var stage := 0
var special_slot := -1
var last_frame := -1
var visited := {}
var inspected := false
var handling := false
var capture := false
var capture_directory := ""
var captured_board := false
var checked_graveyard := false
var set_rematch_card := false
var saw_hidden_monster := false
var changed_position := false
var saw_face_up_defense := false
var captured_defense := false
var manual_slot := -1
var verified_manual_slot := false
var verified_opposing_slot := false
var captured_battle := false
var attack_used_slot := -1
var attack_used_turn := -1
var verified_spent_attack := false
var verified_sword_aim := false
var saw_lunge := false
var saw_damage := false
var saw_meter_change := false
var saw_destruction := false
var captured_lunge := false
var captured_damage := false
var captured_destruction := false
var saw_draw := false
var saw_summon := false
var saw_set := false
var checked_speed := false
var saw_position_change := false
var saw_tribute := false
var verified_skull_art := false
var captured_skull := false
var saw_discard := false
var awaiting_double_tribute := false
var double_tribute_rings := 0
var last_tribute_silhouette := 0
var verified_double_tribute := false
var captured_piles := false
var verified_grave_card_size := false
var verified_hand_card_size := false
var verified_hand_overlap := false
var saw_hand_pack_in_flight := false
var saw_hand_slide_on_departure := false
var special_mode := false
var special_attack := false
var special_hand_count := 0
var special_frames := {}
var special_beats := {}
var special_clicked_at := -1
var special_peak_started_at := -1
var special_peak_ended_at := -1
var special_last_brightness := 0.0
var special_reveal_frame: Image
var special_silhouette_frame: Image
var special_recording: Array[Image] = []
var special_frame_ms: PackedStringArray = []
var special_stats_frame_at := -1
var check_supplied_art := false
var captured_start := false
var captured_phase := false
var captured_contact := false
var captured_summon_ring := false
var captured_low_life := false
var verified_direct_hit := false
var damage_popup_id := 0
var initial_popup_amount := 0
var check_supplied_audio := false
var heard_cues := {}
var captured_turn := false
var saw_set_front := false
var saw_set_back_in_flight := false
var saw_drawn_card := false
var saw_destruction_shake := false
var checked_sword_clear := false


func start(target) -> void:
	room = target
	special_mode = "--special-check" in OS.get_cmdline_user_args()
	special_attack = "--special-attack-check" in OS.get_cmdline_user_args()
	check_supplied_art = FileAccess.file_exists(room.duel_art.directory.path_join("effect/duel_start_e.bmp"))
	check_supplied_audio = FileAccess.file_exists(room.effects.sfx.directory.path_join("start.wav"))
	if check_supplied_audio:
		room.effects.sfx.cue_played.connect(check_cue_timing)
	capture = "--capture" in OS.get_cmdline_user_args()
	capture_directory = ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir().path_join("logs")
	get_tree().create_timer(245).timeout.connect(func():
		fail_check("Timed out at turn %s, frame %d, stage %d (animation %s, command pending %s, check busy %s)." %
			[room.snapshot.get("turn", "menu"), room.frame_number, stage, room.playing_animation, room.pending, handling]))


func _process(_delta: float) -> void:
	if room == null or handling:
		return
	if special_mode:
		handling = true
		await check_special_duel()
		handling = false
		return
	if room.playing_animation:
		handling = true
		await check_visual_playback()
		handling = false
		return
	if room.pending or room.frame_number == last_frame:
		return
	last_frame = room.frame_number
	handling = true
	await proceed()
	handling = false


func proceed() -> void:
	if room.snapshot.is_empty():
		if stage == 3 and room.ui_buttons.has("start"):
			if not await check_recovery_countdown():
				return
			if not check_stat_colors():
				return
			room.effects.sfx.stop_all()
			await get_tree().create_timer(0.10).timeout
			print("UI CHECK PASSED. Duel cues, turn banners, phase sidebar, synchronized LP, and rematch verified.")
			get_tree().quit()
		elif stage == 0 and room.ui_buttons.has("start"):
			if not room.automatic_placement or not choose_placement(1):
				fail_check("Placement must default to Automatic and allow selecting Manual.")
				return
			for pair in [["deck:0", 0], ["deck:1", 2]]:
				var picker: OptionButton = room.ui_buttons[pair[0]]
				picker.select(pair[1])
				picker.item_selected.emit(pair[1])
			await save_frame("menu")
			stage = 1
			room.ui_buttons["start"].pressed.emit()
		return

	var snapshot: Dictionary = room.snapshot
	if is_instance_valid(room.prompt_window) and not room.prompt_window.options.is_empty():
		await answer_confirmation(room.find_action("pass_chain").is_empty())
		return
	if not check_board_art(snapshot) or not check_field_layout(snapshot):
		return
	if check_supplied_art and not captured_low_life:
		for seat in range(2):
			var meter = room.lp_meters[seat]
			if int(snapshot.lp[seat]) > 0 and int(snapshot.lp[seat]) < 3000 and meter.low != null:
				captured_low_life = true
				await save_frame("low-life")
				break
	for opposing_monster in snapshot.board[1]:
		if not bool(opposing_monster.face_up):
			saw_hidden_monster = true
			if opposing_monster.card != null:
				fail_check("Opponent’s face-down identity reached the UI.")
				return
	if stage == 2 and snapshot.prompt != null:
		if int(snapshot.turn) != 1 or snapshot.decks != ["Heavy Assault", "Iron Guard"]:
			fail_check("Rematch did not reset the duel with the chosen decks.")
			return
		if not set_rematch_card:
			if not choose_placement(0):
				return
			var option: Dictionary = room.find_action("set_monster")
			if option.is_empty():
				fail_check("No legal set on the first rematch turn.")
				return
			set_rematch_card = true
			await press_hand_offer(option, "set")
		elif not room.find_action("place").is_empty():
			fail_check("Automatic placement still required a slot click.")
		else:
			var monsters: Array = snapshot.board[0]
			if monsters.size() != 1 or int(monsters[0].slot) != 0 or bool(monsters[0].face_up) or monsters[0].card == null:
				fail_check("Automatic placement did not set the player's first card in the leftmost zone.")
				return
			if not saw_draw or not saw_summon or not saw_set or not checked_speed:
				fail_check("The duel missed card movement or the sword-speed slider.")
				return
			if not saw_set_front or not saw_set_back_in_flight:
				fail_check("The Set animation missed the in-flight change from card face to back.")
				return
			if not saw_drawn_card or not saw_destruction_shake or not checked_sword_clear:
				fail_check("The duel missed immediate card art, the pre-burst shake, or Battle Phase sword cleanup.")
				return
			if not verified_grave_card_size:
				fail_check("The duel missed a size comparison between a Graveyard card and an upright monster.")
				return
			if not verified_hand_card_size:
				fail_check("The duel missed a size comparison between both hands.")
				return
			if not verified_hand_overlap or not saw_hand_pack_in_flight:
				fail_check("The duel missed centered hand packing during a draw.")
				return
			if not saw_hand_slide_on_departure:
				fail_check("The duel missed a gradual hand slide during an outgoing card's flight.")
				return
			stage = 3
			room.back_button.pressed.emit()
		return
	if snapshot.result != null:
		if not captured_turn:
			fail_check("The next-player turn banner did not appear.")
			return
		if check_supplied_art and not (captured_start and captured_phase and captured_contact
				and captured_summon_ring and captured_low_life):
			fail_check("The duel missed supplied art for the start, phase, sword impact, summon, or low LP.")
			return
		if not verified_double_tribute or not saw_discard:
			fail_check("The duel missed two sequential tribute animations or a discard.")
			return
		if not saw_lunge or not saw_damage or not saw_meter_change or not saw_destruction or not saw_position_change:
			fail_check("Missing battle coverage (lunge %s, damage %s, LP %s, destruction %s, position %s)." %
				[saw_lunge, saw_damage, saw_meter_change, saw_destruction, saw_position_change])
			return
		if not verified_direct_hit:
			fail_check("No direct attack landed at the far edge of the defending Spell/Trap row.")
			return
		if not saw_tribute or not verified_skull_art:
			fail_check("The duel missed a tribute going to the Graveyard or the Summoned Skull art check.")
			return
		if not verified_manual_slot or not verified_opposing_slot or not verified_spent_attack or not verified_sword_aim:
			fail_check("The duel missed manual placement, the opponent's first placement, or a spent sword.")
			return
		if not checked_graveyard or not saw_hidden_monster or not saw_face_up_defense:
			fail_check("The UI duel missed Graveyard inspection, a set card, or a face-up defender.")
			return
		for required in ["normal_summon", "place", "attack", "end_phase"]:
			if not visited.has(required):
				fail_check("The UI duel missed " + required)
				return
		await save_frame("result")
		print("UI duel finished after %d turns (winner %s)." %
			[int(snapshot.turn), str(snapshot.result.winner)])
		stage = 2
		room.ui_buttons["rematch"].pressed.emit()
		return
	if snapshot.prompt == null:
		return
	if stage != 1:
		fail_check("Unexpected duel state in UI check.")
		return
	if snapshot.decks != ["Heavy Assault", "Iron Guard"]:
		fail_check("The selected decks were not used.")
		return
	if capture and not captured_piles and (not snapshot.grave[0].is_empty() or not snapshot.grave[1].is_empty()):
		captured_piles = true
		await save_frame("field-piles")
	if capture and verified_skull_art and not captured_skull:
		for seat in range(2):
			for monster in snapshot.board[seat]:
				if bool(monster.face_up) and int(monster.card.id) == 70781052:
					captured_skull = true
					room.selected_card = monster.card
					room.update_inspector()
					await save_frame("summoned-skull")
	var target: Dictionary = room.find_action("attack_target")
	if not verified_sword_aim and not target.is_empty():
		var tile: Button = room.ui_buttons["field:0:%d" % attack_used_slot]
		var sword = tile.get_node_or_null("AttackSword")
		if sword == null or not sword.targeting or not is_equal_approx(sword.self_modulate.a, 1.0):
			fail_check("The selected attacker did not have a fully opaque aiming sword.")
			return
		var defender: Button = room.ui_buttons["field:1:%d" % int(target.location[2])]
		var target_art := defender.find_child("CardArt", true, false) as TextureRect
		defender.mouse_exited.emit()
		if target_art == null or target_art.self_modulate != Color.WHITE or defender.get_theme_stylebox("normal") != defender.get_theme_stylebox("hover"):
			fail_check("An idle legal target must retain its normal appearance.")
			return
		defender.mouse_entered.emit()
		if target_art.self_modulate.r <= 1.0:
			fail_check("Hovering a legal attack target did not brighten its artwork.")
			return
		defender.mouse_exited.emit()
		if target_art.self_modulate != Color.WHITE:
			fail_check("Leaving an attack target did not restore its normal brightness.")
			return
		var original_center: Vector2 = sword.position + sword.size * 0.5
		sword.aim_at(sword.size * 0.5 + Vector2(60, 0), 1.0)
		if not is_zero_approx(angle_difference(sword.aim_angle, PI * 0.5)) or sword.position + sword.size * 0.5 != original_center:
			fail_check("The sword did not rotate toward the cursor around its fixed center.")
			return
		verified_sword_aim = true
		if capture:
			await get_tree().process_frame
			var cursor: Vector2 = sword.get_global_transform().affine_inverse() * defender.get_global_rect().get_center()
			sword.aim_at(cursor, 1.0)
			sword.set_process(false)
			await save_frame("aim")
			sword.set_process(true)
	if not verified_manual_slot and manual_slot >= 0 and not snapshot.board[0].is_empty():
		if int(snapshot.board[0][0].slot) != manual_slot:
			fail_check("Manual placement did not honor the chosen zone.")
			return
		verified_manual_slot = true
	if not captured_battle and not room.find_action("attack").is_empty():
		captured_battle = true
		await save_frame("battle")
	if saw_face_up_defense and not captured_defense:
		captured_defense = true
		await save_frame("defense")
	if not checked_graveyard and snapshot.prompt != null and not snapshot.grave[0].is_empty():
		checked_graveyard = true
		room.ui_buttons["grave:0"].pressed.emit()
		var list = room.deck_list
		if not is_instance_valid(list) or not list.graveyard or not list.card_tiles.has(0):
			fail_check("Clicking the Graveyard did not open its cards.")
			return
		while is_instance_valid(list) and not list.contents.visible:
			await get_tree().process_frame
		if not is_instance_valid(list):
			fail_check("The Graveyard closed before opening.")
			return
		list.card_tiles[0].pressed.emit()
		while is_instance_valid(list):
			await get_tree().process_frame
		if room.selected_card.name != snapshot.grave[0][-1].name:
			fail_check("Clicking a Graveyard card did not inspect it.")
			return
	if not inspected:
		var hand_card: Button = room.ui_buttons["hand:0"]
		hand_card.mouse_entered.emit()
		var picture: TextureRect = room.inspector.picture
		if room.selected_card == null or picture == null or picture.texture != room.card_texture(snapshot.hand[0]):
			fail_check("Hovering a hand card did not open its details.")
			return
		var detail: String = room.inspector.description.get_parsed_text()
		if not detail.begins_with("%s\n[%s]" % [snapshot.hand[0].name, snapshot.hand[0].type_line]):
			fail_check("The inspector did not show the selected card's name and type.")
			return
		inspected = true
		await save_frame("duel")
		var art_layer := hand_card.get_node("HandVisual") as Control
		if not hand_card.get_theme_stylebox("normal") is StyleBoxEmpty:
			fail_check("A hand card still sits inside a button frame.")
			return
		if capture and art_layer.position.y >= room.HAND_LIFT:
			fail_check("The hovered hand card did not lift.")
			return
		hand_card.mouse_exited.emit()
		var blocked: Button
		for index in range(snapshot.hand.size()):
			if room.card_offers([0, 2, index]).is_empty():
				blocked = room.ui_buttons["hand:%d" % index]
				break
		if blocked == null:
			fail_check("The opening hand did not include an unavailable card for the hover check.")
			return
		blocked.mouse_entered.emit()
		await get_tree().create_timer(0.18).timeout
		var blocked_art := blocked.find_child("CardArt", true, false) as Control
		var corners := blocked_art.get_node("OwnerHoverCorners") as Control
		if not corners.visible or corners.modulate.b <= corners.modulate.r:
			fail_check("Hovering an owned hand card did not show blue corners.")
			return
		var hand_viewport: Control = room.hand_strip.get_parent()
		if corners.get_global_rect().position.y - hand_viewport.get_global_rect().position.y < 3.0 or hand_viewport.z_index <= 0:
			fail_check("The lifted card's top corners must clear the hand viewport and appear over the field.")
			return
		var blocked_layer := blocked.get_node("HandVisual") as Control
		var back_row := room.find_child("SpellTrapZones0", true, false) as Control
		var back_row_rect := back_row.get_global_rect()
		var overlap := back_row_rect.end.y - blocked_art.get_global_rect().position.y
		if not room.active_badge.is_empty() or blocked_layer.modulate != Color.WHITE:
			fail_check("An unavailable hand card showed a bubble or highlight.")
			return
		if overlap < back_row_rect.size.y * 0.10 or overlap > back_row_rect.size.y * 0.15:
			fail_check("The hovered hand card did not rise into 10–15% of the Spell/Trap row.")
			return
		await save_frame("unavailable-hand-hover")
		blocked.mouse_exited.emit()
		if corners.visible:
			fail_check("Hand card corners persisted after the pointer left.")
			return
	elif not captured_board and not snapshot.board[0].is_empty() and not snapshot.board[1].is_empty():
		captured_board = true
		var slot := int(snapshot.board[0][0].slot)
		room.selected_card = snapshot.board[0][0].card
		room.update_inspector()
		await save_frame("board")
	var chosen: Dictionary = {}
	if not changed_position:
		chosen = room.find_action("reposition")
		changed_position = not chosen.is_empty()
	if chosen.is_empty():
		for choice in room.legal_actions():
			if str(choice.action) == "tribute_summon" and int(snapshot.hand[int(choice.location[2])].id) == 46986414:
				chosen = choice
				break
	if chosen.is_empty():
		for priority in ORDER:
			chosen = room.find_action(priority)
			if not chosen.is_empty():
				break
	if chosen.is_empty():
		fail_check("The test could not choose a displayed action.")
		return
	var action := str(chosen.action)
	if action == "place" and int(chosen.location[1]) == 4 and manual_slot < 0:
		manual_slot = 2
		var requested: Array = room.offered_at([0, 4, manual_slot])
		if requested.is_empty() or room.automatic_placement:
			fail_check("The first placement did not offer a manual choice of the middle zone.")
			return
		chosen = requested[0]
	if action == "attack":
		attack_used_slot = int(chosen.location[2])
		attack_used_turn = int(snapshot.turn)
		var attacker: Button = room.ui_buttons["field:0:%d" % attack_used_slot]
		var ready_sword := attacker.get_node_or_null("AttackSword") as Control
		if ready_sword == null or ready_sword.self_modulate.a >= 1.0 or bool(ready_sword.get("targeting")):
			fail_check("An unselected attack-ready sword should be translucent and stationary.")
			return
		if room.duel_cursor.textures.has("attack"):
			attacker.mouse_entered.emit()
			var artwork := attacker.find_child("CardArt", true, false) as TextureRect
			if artwork == null or artwork.self_modulate.r <= 1.0 or room.duel_cursor.displayed_shape != "attack":
				fail_check("Hovering an eligible attacker did not brighten it and show Attack.")
				return
			attacker.mouse_exited.emit()
			if artwork.self_modulate != Color.WHITE or room.duel_cursor.displayed_shape == "attack":
				fail_check("The attack highlight or cursor persisted after the pointer left.")
				return
	if action == "reposition":
		var slot := int(chosen.location[2])
		var tile: Button = room.ui_buttons["field:0:%d" % slot]
		for monster in snapshot.board[0]:
			if int(monster.slot) != slot:
				continue
			var expected := "flip_summon" if not bool(monster.face_up) else ("defense_position" if bool(monster.attack) else "attack_position")
			tile.mouse_entered.emit()
			if room.duel_cursor.textures.has(expected) and room.duel_cursor.displayed_shape != expected:
				fail_check("The cursor did not show the legal position change.")
				return
			tile.mouse_exited.emit()
			break
	visited[action] = true
	var location = chosen.location
	if action in room.PHASE_ACTIONS:
		room.ui_buttons["phase:" + action].pressed.emit()
		if snapshot.phase[0] == "battle":
			for slot in range(5):
				var tile: Button = room.ui_buttons["field:0:%d" % slot]
				var marker := tile.get_node_or_null("AttackSword") as Control
				if marker != null and marker.visible:
					fail_check("A sword remained visible after clicking to leave Battle Phase.")
					return
			checked_sword_clear = true
	elif action == "attack":
		press_location(location)
		if not room.pending or room.selected_attacker != attack_used_slot:
			fail_check("Selecting an attack-ready monster did not immediately submit the attack.")
	elif action == "tribute_group":
		awaiting_double_tribute = true
		double_tribute_rings = 0
		last_tribute_silhouette = 0
		for slot in chosen.targets:
			press_location(slot)
		if not room.pending:
			fail_check("Two selected tribute slots did not submit the engine's group.")
	elif action == "discard_group":
		for slot in chosen.targets.slice(0, int(chosen.count)):
			press_location(slot)
		if not room.pending:
			fail_check("The selected hand cards did not submit the engine's discard group.")
	elif action == "activate":
		var tile: Button = room.ui_buttons["hand:%d" % int(location[2])] if int(location[1]) == 2 else \
			room.ui_buttons["spell:0:%d" % int(location[2])]
		tile.mouse_entered.emit()
		if room.active_badge != "activate":
			fail_check("Hovering over Pot of Greed did not show Activate.")
			return
		tile.pressed.emit()
	elif action in room.SLOT_ACTIONS:
		press_location(location)
	elif action in ["normal_summon", "tribute_summon"]:
		await press_hand_offer(chosen, "summon")
	else:
		if location != null:
			press_location(location)
		var button_key := "choice:%d" % int(chosen.id)
		if not room.ui_buttons.has(button_key):
			fail_check("No button for " + action)
			return
		room.ui_buttons[button_key].pressed.emit()


func check_visual_playback() -> void:
	var effects = room.effects
	if effects.moving_card != null and room.instructions.text in ["Summoning monster…", "Discarding to the Graveyard…"]:
		var strip: Control = room.hand_strip
		var count := strip.get_child_count()
		if count > 0 and count < room.snapshot.hand.size():
			var width: float = strip.get_parent().size.x
			var first := strip.get_child(0) as Control
			var centered: float = room.hand_card_x(0, 0, count, width)
			if absf(first.position.x - centered) > 1.0:
				saw_hand_slide_on_departure = true
	if room.instructions.text == "Drawing cards…" and effects.moving_card != null:
		for seat in range(2):
			var strip: Control = room.hand_strip if seat == 0 else room.opposing_hand_strip
			var count := strip.get_child_count()
			if count >= 5:
				var first := strip.get_child(0) as Control
				var second := strip.get_child(1) as Control
				var rest_stride: float = room.hand_stride(count, strip.get_parent().size.x)
				if absf(second.position.x - first.position.x) < rest_stride - 0.5:
					saw_hand_pack_in_flight = true
	if not verified_hand_overlap and room.hand_strip.get_child_count() >= 6:
		var first := room.hand_strip.get_child(0) as Control
		var second := room.hand_strip.get_child(1) as Control
		var stride := second.position.x - first.position.x
		if stride > 0.0 and stride < first.size.x:
			verified_hand_overlap = true
			await save_frame("compressed-hand")
	if not verified_hand_card_size:
		var player_tile: Control = room.ui_buttons.get("hand:0")
		var opponent_tile: Control = room.ui_buttons.get("opponent-hand:0")
		if player_tile != null and opponent_tile != null:
			var player_art := player_tile.find_child("CardArt", true, false) as Control
			var opponent_art := opponent_tile.find_child("CardArt", true, false) as Control
			if player_art != null and opponent_art != null and player_art.size.y > 0 and opponent_art.size.y > 0:
				if not player_art.size.is_equal_approx(opponent_art.size):
					fail_check("The two hands displayed different card sizes.")
					return
				if not is_equal_approx(player_art.size.y, 176.0):
					fail_check("Hand artwork did not scale to 110 percent of its old size.")
					return
				verified_hand_card_size = true
	if not verified_grave_card_size:
		for seat in range(2):
			if room.snapshot.grave[seat].is_empty():
				continue
			var grave_art: TextureRect = room.pile_art["grave:%d" % seat]
			for monster in room.snapshot.board[seat]:
				if not bool(monster.face_up) or not bool(monster.attack):
					continue
				var tile: Control = room.ui_buttons["field:%d:%d" % [seat, int(monster.slot)]]
				var monster_art := tile.find_child("CardArt", true, false) as TextureRect
				if monster_art == null or monster_art.size.y <= 0.0 or grave_art.size.y <= 0.0:
					continue
				if not monster_art.size.is_equal_approx(grave_art.size):
					fail_check("The Graveyard card size %s did not match the field card size %s." % [grave_art.size, monster_art.size])
					return
				verified_grave_card_size = true
	if not saw_drawn_card and room.instructions.text == "Drawing cards…" and int(room.snapshot.turn) == 0:
		var card_tile: Button = room.ui_buttons.get("hand:0")
		if card_tile != null:
			var art := card_tile.find_child("CardArt", true, false) as TextureRect
			if art == null or art.texture == room.card_back or card_tile.find_child("CardCaption", true, false) != null:
				fail_check("A just-drawn card must show its face immediately with no hand stats.")
				return
			saw_drawn_card = true
			await save_frame("hand-draw")
	if not saw_destruction_shake and effects.shaking_card != null:
		var moving: Control = effects.shaking_card
		var rest: Vector2 = room.fitted_card_position(moving)
		if absf(moving.position.x - rest.x) > 1.5:
			if not is_equal_approx(moving.position.y, rest.y) or effects.destruction_progress < 1.0:
				fail_check("Battle destruction must shake horizontally before starting the burst.")
				return
			saw_destruction_shake = true
			await save_frame("battle-shake")
	if not captured_turn and effects.turn_banner != null:
		captured_turn = true
		await save_frame("turn-banner")
	if not verified_direct_hit and effects.sword != null and effects.sword.embedded:
		for seat in range(2):
			if effects.impact_point.is_equal_approx(room.direct_attack_point(seat)):
				verified_direct_hit = true
				await save_frame("direct-hit")
				break
	if check_supplied_art:
		if effects.banner != null and effects.banner.modulate.a > 0.65:
			if not captured_start and effects.banner.texture == room.duel_art.bitmap("effect/duel_start_e"):
				captured_start = true
				await save_frame("start-banner")
			elif not captured_phase and int(room.snapshot.turn) > 0:
				captured_phase = true
				await save_frame("phase-banner")
		if not captured_contact and effects.sword != null and effects.sword.embedded and effects.sword.contact_texture != null:
			captured_contact = true
			await save_frame("sword-contact")
		if not captured_summon_ring and effects.summon_ring != null:
			captured_summon_ring = true
			await save_frame("summon-ring")
	if awaiting_double_tribute and is_instance_valid(effects.departing_card):
		var silhouette: int = effects.departing_card.get_instance_id()
		if silhouette != last_tribute_silhouette:
			double_tribute_rings += 1
			last_tribute_silhouette = silhouette
	if effects.moving_card != null:
		match room.instructions.text:
			"Drawing cards…":
				if not saw_draw:
					saw_draw = true
					await save_frame("card-draw")
			"Summoning monster…":
				if awaiting_double_tribute:
					if double_tribute_rings != 2 or effects.departing_card == null:
						fail_check("The new monster did not start moving during the second tribute's spin.")
						return
					verified_double_tribute = true
					awaiting_double_tribute = false
				if not saw_summon:
					saw_summon = true
					await save_frame("card-summon")
			"Setting monster…":
				saw_set = true
				if stage == 2:
					var flight: TextureRect = effects.moving_card
					if flight.texture != room.card_back:
						saw_set_front = true
					elif saw_set_front and flight.rotation < PI * 0.47 and not saw_set_back_in_flight:
						saw_set_back_in_flight = true
						await save_frame("set-flip")
			"Discarding to the Graveyard…":
				if not saw_discard:
					saw_discard = true
					await save_frame("discard")
	if effects.sword_in_flight and effects.sword != null:
		saw_lunge = true
		if not captured_lunge:
			captured_lunge = true
			await save_frame("sword-flight")
	if effects.damage_text != null:
		var popup: Label = effects.damage_text
		var center: Vector2 = popup.position + popup.size * 0.5
		if not room.last_strike_points.values().any(func(point): return center.is_equal_approx(point)):
			fail_check("Battle damage did not center on the relevant strike point.")
			return
		if not saw_lunge or (not popup.text.begins_with("-") and popup.text != "0"):
			fail_check("Damage appeared before the sword traveled or without an amount.")
			return
		if check_supplied_art and effects.damage_text.glyphs == null:
			fail_check("The damage popup did not load its supplied glyphs.")
			return
		saw_damage = true
		var remaining := absi(popup.text.to_int())
		if damage_popup_id != popup.get_instance_id():
			damage_popup_id = popup.get_instance_id()
			initial_popup_amount = remaining
		for seat in range(2):
			var meter: Label = room.lp_meters[seat]
			var start := int(room.displayed_lp[seat])
			var current := meter.text.to_int()
			if current != start:
				if current != maxi(0, start - initial_popup_amount + remaining):
					fail_check("The damage countdown and LP meter fell out of sync.")
					return
				saw_meter_change = true
		if saw_meter_change and not captured_damage:
			captured_damage = true
			await save_frame("battle-damage")
	if effects.tribute_progress > 0.26 and effects.tribute_progress < 0.82 and not saw_tribute:
		saw_tribute = true
		await save_frame("tribute-rings")
	if (not saw_position_change and effects.turning_card != null
			and room.instructions.text in ["Changing position…", "Flip Summoning…"]):
		saw_position_change = true
		await save_frame("position-change")
	if effects.destruction_progress > 0.29 and effects.destruction_progress < 0.82:
		saw_destruction = true
		if not captured_destruction and effects.destruction_progress > 0.54:
			captured_destruction = true
			await save_frame("battle-destruction")


func check_recovery_countdown() -> bool:
	var effects = room.effects
	var mixer_probe: AudioEffectCapture
	var sfx_bus := AudioServer.get_bus_index(&"Duel SFX")
	if not AudioServer.is_bus_mute(0):
		fail_check("Automated launches must mute the master audio bus.")
		return false
	if check_supplied_audio:
		mixer_probe = AudioEffectCapture.new()
		mixer_probe.buffer_length = 0.65
		AudioServer.add_bus_effect(sfx_bus, mixer_probe)
	var meter := Label.new()
	meter.text = "6000 LP"
	meter.hide()
	add_child(meter)
	effects.show_damage(250, 6000, 6250, meter, Vector2(-500, -500))
	while effects.damage_text == null:
		await get_tree().process_frame
	var expected := ["+250", "+150", "+50", "+40", "+30", "+20", "+10"]
	var observed: Array[String] = []
	while effects.damage_text != null:
		var amount: String = effects.damage_text.text
		if not expected.has(amount) or 6250 - amount.to_int() != meter.text.to_int():
			fail_check("The recovery countdown and LP meter fell out of sync.")
			return false
		if observed.is_empty() or observed.back() != amount:
			observed.append(amount)
		await get_tree().process_frame
	meter.queue_free()
	if observed != expected or meter.text.to_int() != 6250:
		fail_check("Recovery skipped a 100-point or 10-point step.")
		return false
	if mixer_probe != null:
		var mixed_samples := mixer_probe.get_buffer(mixer_probe.get_frames_available())
		AudioServer.remove_bus_effect(sfx_bus, AudioServer.get_bus_effect_count(sfx_bus) - 1)
		var has_audio := false
		for sample in mixed_samples:
			if sample.length_squared() > 0.000001:
				has_audio = true
				break
		if not has_audio:
			fail_check("The recovery cue produced no output on the audio mixer.")
			return false
		for cue in ACTIVE_CUES:
			if not heard_cues.has(cue):
				fail_check("The duel missed the " + String(cue) + " cue.")
				return false
	return true


func check_cue_timing(cue: StringName) -> void:
	if (cue == &"card_open" and room.instructions.text in ["Summoning monster…", "Special Summoning…"]
			or cue == &"reborn" and room.instructions.text != "Special Summoning…"):
		fail_check("A summon played the wrong sound cue.")
		return
	heard_cues[cue] = true
	var effects = room.effects
	match cue:
		&"attack":
			if effects.sword == null or not effects.sword.embedded:
				fail_check("The attack cue played before the sword hit.")
		&"card_attacked_brake":
			if not is_zero_approx(effects.destruction_progress):
				fail_check("The battle destruction cue missed the first flash frame.")
		&"damage":
			if effects.shaking_card == null and effects.damage_text != null:
				fail_check("Damage audio missed the card shake or the start of its LP pop-up.")
		&"life_up":
			if effects.damage_text != null:
				fail_check("Recovery audio did not start ahead of its LP pop-up.")
		&"turn_change":
			if effects.banner != null or effects.turn_banner == null:
				fail_check("The turn-change cue overlapped the End Phase banner.")


func choose_placement(index: int) -> bool:
	room.options_button.pressed.emit()
	var dialog := room.get_node_or_null("DuelOptions") as PopupPanel
	var picker := dialog.find_child("PlacementMode", true, false) as OptionButton if dialog != null else null
	if picker == null or picker.selected != (0 if room.automatic_placement else 1):
		fail_check("The placement menu did not show the current option.")
		return false
	if not checked_speed:
		var speed := dialog.find_child("SwordSpeed", true, false) as HSlider
		if speed == null or not is_equal_approx(speed.value, (speed.min_value + speed.max_value) * 0.5):
			fail_check("Sword speed did not keep the original timing at the slider midpoint.")
			return false
		speed.value = speed.max_value
		if not is_equal_approx(room.effects.sword_speed, 1.5):
			fail_check("The slider did not apply the faster sword speed.")
			return false
		speed.value = speed.min_value
		if not is_equal_approx(room.effects.sword_speed, 0.5):
			fail_check("The slider did not apply the slower sword speed.")
			return false
		speed.value = 1.0
		var hand_speed := dialog.find_child("HandSpeed", true, false) as HSlider
		if hand_speed == null or not is_equal_approx(hand_speed.value, 0.75):
			fail_check("Hand movement must default to 75 percent speed.")
			return false
		hand_speed.value = 1.25
		if not is_equal_approx(room.effects.hand_speed, 1.25) or not is_equal_approx(room.effects.sword_speed, 1.0):
			fail_check("The hand movement slider did not change hand speed independently of the sword.")
			return false
		hand_speed.value = 0.75
		var game_speed := dialog.find_child("GameSpeed", true, false) as HSlider
		if game_speed == null or game_speed.value != 1.0 or game_speed.min_value != 1.0 or game_speed.max_value != 5.0:
			fail_check("Game speed must default to 100% and range from 100% to 500%.")
			return false
		var normal_pacing: float = room.effects.playback_scale
		game_speed.value = 5.0
		if (not is_equal_approx(room.effects.playback_scale, normal_pacing / 5.0)
				or not is_equal_approx(room.effects.attack_time_scale(), normal_pacing / 5.0)
				or room.duel_cursor.game_speed != 5.0):
			fail_check("Game speed did not apply to duel pacing, attacks, and cursor effects.")
			return false
		game_speed.value = 1.0
		checked_speed = true
	picker.select(index)
	picker.item_selected.emit(index)
	dialog.hide()
	if room.automatic_placement != (index == 0):
		fail_check("The placement menu did not apply the selected option.")
		return false
	return true


func check_field_layout(snapshot: Dictionary) -> bool:
	var sidebar: Control = room.phase_rail
	if sidebar == null or room.phase_rail.buttons.size() != 6:
		fail_check("The board needs a sidebar with six phase markers.")
		return false
	var inspector_panel := room.find_child("InspectorSidebar", true, false) as Control
	if inspector_panel == null or not inspector_panel.is_ancestor_of(sidebar):
		fail_check("The phase controls must sit in the inspector's sockets.")
		return false
	var dock_parent: Control = room.control_buttons.get_parent()
	if room.menu_header.visible or dock_parent != room.board_surface.get_parent():
		fail_check("The duel controls must move to the right of the arena and release the top header.")
		return false
	var grid: GridContainer = room.control_buttons
	if grid.columns != 1 or grid.get_child_count() != 6:
		fail_check("The right dock needs a single stack of button slots.")
		return false
	for slot in room.reserved_button_slots:
		if not slot.visible or slot.mouse_filter != Control.MOUSE_FILTER_IGNORE:
			fail_check("Reserved button slots must occupy space and accept no input.")
			return false
	for action in room.PHASE_ACTIONS:
		var chip: Button = room.ui_buttons["phase:" + action]
		if not sidebar.is_ancestor_of(chip) or chip.disabled != room.find_action(action).is_empty():
			fail_check("Phase buttons must be in the sidebar and match the engine's legal actions.")
			return false
	for seat in range(2):
		if check_supplied_art and (room.lp_meters[seat].plate == null or room.lp_meters[seat].digits == null):
			fail_check("An LP meter did not load its supplied plate and digits.")
			return false
		var first: Button = room.ui_buttons["field:%d:0" % seat]
		var spells := room.find_child("SpellTrapZones%d" % seat, true, false) as HBoxContainer
		if first.get_index() != (0 if seat == 0 else 4) or spells == null or spells.get_child_count() != 5:
			fail_check("Monster zones were not mirrored or the Spell/Trap row was incomplete.")
			return false
		for kind in ["field", "spell", "deck", "grave", "extra"]:
			var slots := 6 if kind == "spell" else (5 if kind == "field" else 1)
			for slot in range(slots):
				var key := "%s:%d:%d" % [kind, seat, slot] if slots > 1 else "%s:%d" % [kind, seat]
				var zone: Button = room.ui_buttons[key]
				for state in room.BOARD_BUTTON_STATES:
					if not zone.get_theme_stylebox(state) is StyleBoxEmpty:
						fail_check("A board button drew a background or outline in " + key + ".")
						return false
		var deck: Button = room.ui_buttons["deck:%d" % seat]
		var grave: Button = room.ui_buttons["grave:%d" % seat]
		var deck_face := deck.get_node("PileArt") as TextureRect
		var grave_face := grave.get_node("PileArt") as TextureRect
		var expected_angle := 0.0 if seat == 0 else -PI
		if not is_zero_approx(angle_difference(deck_face.rotation, expected_angle)) or not is_zero_approx(angle_difference(grave_face.rotation, expected_angle)):
			fail_check("The Deck and Graveyard must follow their owner's orientation.")
			return false
		var right_side := seat == 0
		var deck_on_right: bool = deck.get_parent().anchor_left > 0.5
		var grave_on_right: bool = grave.get_parent().anchor_left > 0.5
		if deck_on_right != right_side or grave_on_right != right_side:
			fail_check("The card piles were not mirrored across the field.")
			return false
		if int(snapshot.deck_counts[seat]) > 0 and deck_face.texture != room.card_back:
			fail_check("A nonempty Deck did not show the card back.")
			return false
		if not snapshot.grave[seat].is_empty() and grave_face.texture != room.card_texture(snapshot.grave[seat].back()):
			fail_check("The pile did not show the Graveyard's latest card.")
			return false
		var strip: Control = room.hand_strip if seat == 0 else room.opposing_hand_strip
		if strip.get_child_count() > 0 and strip.get_parent().size.x > 0.0:
			var first_card := strip.get_child(0) as Control
			var last_card := strip.get_child(strip.get_child_count() - 1) as Control
			var row_center := (first_card.position.x + last_card.position.x + first_card.size.x) * 0.5
			if absf(row_center - strip.get_parent().size.x * 0.5) > 1.0:
				fail_check("Seat %d hand center %.1f did not match the viewport center %.1f." %
					[seat, row_center, strip.get_parent().size.x * 0.5])
				return false
	for index in range(mini(int(snapshot.opposing_hand), 10)):
		var tile: Control = room.ui_buttons["opponent-hand:%d" % index]
		var art := tile.find_child("CardArt", true, false) as TextureRect
		if art == null or art.texture != room.card_back or not is_zero_approx(angle_difference(art.rotation, -PI)):
			fail_check("The opponent's hand must show upside-down card backs.")
			return false
	if not verified_opposing_slot and not snapshot.board[1].is_empty():
		if int(snapshot.board[1][0].slot) != 0:
			fail_check("The opponent did not place its first monster in the rightmost displayed zone.")
			return false
		verified_opposing_slot = true
	if snapshot.prompt != null and int(snapshot.prompt.kind) == 10:
		for slot in range(5):
			var tile: Button = room.ui_buttons["field:0:%d" % slot]
			var can_attack := false
			for choice in room.offered_at([0, 4, slot]):
				if str(choice.action) == "attack":
					can_attack = true
			if (tile.get_node_or_null("AttackSword") != null) != can_attack:
				fail_check("A sword marker did not match the engine's legal attack choices.")
				return false
		if int(snapshot.turn) == attack_used_turn and not verified_spent_attack:
			var spent: Button = room.ui_buttons["field:0:%d" % attack_used_slot]
			if spent.get_node_or_null("AttackSword") != null:
				fail_check("A monster kept its sword after it attacked.")
				return false
			verified_spent_attack = true
	return true


func check_board_art(snapshot: Dictionary) -> bool:
	for seat in range(2):
		for monster in snapshot.board[seat]:
			var tile: Button = room.ui_buttons["field:%d:%d" % [seat, int(monster.slot)]]
			var art := tile.find_child("CardArt", true, false) as TextureRect
			var facedown: bool = not bool(monster.face_up)
			if not facedown and str(monster.card.image).is_empty():
				continue
			if art == null or art.texture == null or (art.texture == room.card_back) != facedown:
				fail_check("A field card displayed the wrong side.")
				return false
			var expected := (0.0 if seat == 0 else -PI) + (0.0 if bool(monster.attack) else PI * 0.5)
			if not is_zero_approx(angle_difference(art.rotation, expected)):
				fail_check("A field card displayed the wrong position.")
				return false
			if facedown and seat == 1:
				var hidden_stats := tile.find_child("CardCaption", true, false) as Label
				if hidden_stats != null and not hidden_stats.text.is_empty():
					fail_check("An opponent's face-down monster displayed stats.")
					return false
			if not facedown or seat == 0:
				var stats := tile.find_child("CardCaption", true, false) as Label
				var pair := "%d / %d" % [int(monster.card.attack), int(monster.card.defense)]
				if stats == null or stats.text != pair or stats.get("stance") != ("ATK" if bool(monster.attack) else "DEF"):
					fail_check("A visible monster stat pair did not match its card and position.")
					return false
			if not facedown and not bool(monster.attack):
				saw_face_up_defense = true
			if not verified_skull_art and not facedown and int(monster.card.id) == 70781052:
				if not saw_tribute:
					fail_check("Summoned Skull appeared before the tribute traveled to the Graveyard.")
					return false
				var actual := art.texture.get_image()
				var stock := Image.load_from_file(str(monster.card.image))
				var sample := Vector2i(Vector2(401, 530) * Vector2(actual.get_size()) / Vector2(813, 1185))
				if actual.get_pixelv(sample).is_equal_approx(stock.get_pixelv(sample)):
					fail_check("Summoned Skull still shows the installed alternate artwork.")
					return false
				verified_skull_art = true
	return true


func check_stat_colors() -> bool:
	var caption = load("res://duel_stats.gd").new()
	caption.setup(room.stat_glyphs)
	for range_test in [[1850, "white"], [2550, "blue"], [925, "red"]]:
		caption.set_stats({"id": 7359741, "attack": range_test[0], "defense": 800, "original_attack": 1850}, "ATK", true)
		if caption.attack_palette != range_test[1] or room.stat_glyphs.get(range_test[1]) == null:
			caption.free()
			fail_check("The field stat colors did not match original, increased, and reduced ATK.")
			return false
	caption.set_stats({"id": 7359741, "attack": 1850, "defense": 800, "original_attack": 1850,
		"base_attack": 1850, "attack_palette_override": "blue"}, "ATK", true)
	if caption.attack_palette != "blue":
		caption.free()
		fail_check("Increasing ATK must be blue from the first animation frame.")
		return false
	caption.set_stats({"id": 7359741, "attack": 1000, "defense": 800, "original_attack": 1850,
		"base_attack": 1000}, "ATK", true)
	if caption.attack_palette != "grey" or caption.defense_palette != "white":
		caption.free()
		fail_check("A changed original ATK must be grey without recoloring DEF.")
		return false
	caption.free()
	return true


func check_special_duel() -> void:
	if room.playing_animation:
		if room.instructions.text == "Special Summoning…":
			await check_special_reveal()
		return
	if room.pending or last_frame == room.frame_number:
		return
	last_frame = room.frame_number
	if room.snapshot.is_empty():
		if stage == 0 and room.ui_buttons.has("start"):
			for pair in [["deck:0", 1], ["deck:1", 2]]:
				var picker: OptionButton = room.ui_buttons[pair[0]]
				picker.select(pair[1])
				picker.item_selected.emit(pair[1])
			stage = 1
			room.ui_buttons["start"].pressed.emit()
		return
	if stage == 1 and int(room.snapshot.turn) == 1:
		var defenders: Array = room.legal_actions().filter(func(choice): return choice.action == "set_monster")
		defenders.sort_custom(func(a, b):
			return int(room.snapshot.hand[int(a.location[2])].defense) > int(room.snapshot.hand[int(b.location[2])].defense))
		if not defenders.is_empty():
			stage = 2
			await press_hand_offer(defenders[0], "set")
			return
	for monster in room.snapshot.board[0]:
		if monster.card != null and int(monster.card.id) == 66362965:
			var tile: Control = room.ui_buttons["field:0:%d" % int(monster.slot)]
			var caption := tile.find_child("CardCaption", true, false) as Label
			var elapsed_ms := (Time.get_ticks_usec() - special_clicked_at) / 1000.0
			if special_stats_frame_at >= 0:
				elapsed_ms = (special_stats_frame_at - special_clicked_at) / 1000.0
			var beats := ["charge", "card appears", "peak", "hand reflow", "fade", "static",
				"streaks after glow", "static after glow", "settled before stats"]
			if (special_frames.size() != 4 or not beats.all(func(beat): return special_beats.has(beat))
					or caption == null or caption.text != "2200 / 1200"
					or (check_supplied_audio and not heard_cues.has(&"reborn"))
					or not bool(monster.face_up) or bool(monster.attack) != special_attack):
				fail_check("Megacyber skipped a reveal beat, displayed the wrong stats, or landed in the wrong position. %s" % str(special_beats))
				return
			if elapsed_ms < 1467.0 or elapsed_ms > 1600.0:
				fail_check("Special Summon stats appeared %.0f ms after the click." % elapsed_ms)
				return
			var peak_ms := (special_peak_ended_at - special_peak_started_at) / 1000.0
			if peak_ms < 100.0 or peak_ms > 240.0:
				fail_check("Special Summon stayed at peak for %.0f ms." % peak_ms)
				return
			var capture_name := "special-summon-attack" if special_attack else "special-summon-defense"
			if capture:
				await RenderingServer.frame_post_draw
				record_special_frame()
				RenderingServer.frame_post_draw.disconnect(record_special_frame)
				var directory := capture_directory.path_join(capture_name)
				DirAccess.make_dir_recursive_absolute(directory)
				var timestamps := FileAccess.open(directory.path_join("timestamps-ms.txt"), FileAccess.WRITE)
				if timestamps == null:
					fail_check("Could not save the Special Summon frame timestamps.")
					return
				timestamps.store_string("\n".join(special_frame_ms))
				timestamps.close()
				for index in range(special_recording.size()):
					if special_recording[index].save_png(directory.path_join("%03d.png" % index)) != OK:
						fail_check("Could not save the Special Summon recording.")
						return
			if special_silhouette_frame != null:
				if special_silhouette_frame.save_png(capture_directory.path_join("prototype-" + capture_name + "-glow.png")) != OK:
					fail_check("Could not write the Special Summon glow screenshot.")
					return
			if special_reveal_frame != null:
				if special_reveal_frame.save_png(capture_directory.path_join("prototype-" + capture_name + "-static.png")) != OK:
					fail_check("Could not write the Special Summon reveal screenshot.")
					return
			await save_frame(capture_name)
			print("SPECIAL CHECK PASSED. %s glow and frame alignment, sound cue, and click-to-stats at %.0f ms verified." %
				["Attack" if special_attack else "Defense", elapsed_ms])
			get_tree().quit()
			return
	if room.snapshot.result != null or int(room.snapshot.turn) > 7:
		fail_check("The duel did not reach a legal Special Summon.")
		return
	var special: Dictionary = room.find_action("special_summon")
	if not special.is_empty():
		special_slot = 0
		while room.snapshot.board[0].any(func(monster): return int(monster.slot) == special_slot):
			special_slot += 1
		special_hand_count = room.hand_strip.get_child_count()
		room.effects.test_playback_scale = 1.0
		var tile: Button = room.ui_buttons["hand:%d" % int(special.location[2])]
		tile.mouse_entered.emit()
		if room.active_badge != "special-attack" or not room.action_badge.visible:
			fail_check("Megacyber did not show its Special Summon Attack badge.")
			return
		var right_click := InputEventMouseButton.new()
		right_click.button_index = MOUSE_BUTTON_RIGHT
		right_click.pressed = true
		var badges: Array = room.card_offers(special.location).map(
			func(offer): return str(offer.get("badge", room.PRIMARY_BADGES.get(str(offer.action), "set"))))
		for index in range(1, badges.size() + 1):
			var badge: String = badges[index % badges.size()]
			tile.gui_input.emit(right_click)
			if room.active_badge != badge or room.pending:
				fail_check("Megacyber's right-click cycle failed at the %s badge." % badge)
				return
		if not special_attack:
			tile.gui_input.emit(right_click)
		special_clicked_at = Time.get_ticks_usec()
		if capture:
			record_special_frame()
			RenderingServer.frame_post_draw.connect(record_special_frame)
		tile.pressed.emit()
	elif not room.find_action("discard").is_empty():
		press_location(room.find_action("discard").location)
	elif not room.find_action("end_phase").is_empty():
		room.ui_buttons["phase:end_phase"].pressed.emit()


func check_special_reveal() -> void:
	var energy := room.effects.get_node_or_null("SpecialSummonEnergy") as TextureRect
	var preview := room.effects.get_node_or_null("SpecialSummonPreview") as TextureRect
	var light := room.effects.get_node_or_null("SpecialSummonZoneLight") as TextureRect
	if preview == null:
		return
	if preview.has_node("OwnerHoverCorners"):
		fail_check("Special Summon displayed hover corners during materialization.")
		return
	var tile: Control = room.ui_buttons["field:0:%d" % special_slot]
	var caption := tile.find_child("CardCaption", true, false) as Label
	if caption != null and not caption.text.is_empty():
		fail_check("Stats appeared before the reveal finished.")
		return
	if energy == null or light == null or preview.material == null:
		return
	var size_expected := Vector2(96, 118) if special_attack else Vector2(116, 94)
	if energy.texture.get_size() != size_expected:
		fail_check("Special Summon loaded the wrong position's sprites.")
		return
	special_frames[energy.texture.get_instance_id()] = true
	var material := preview.material as ShaderMaterial
	var opacity: float = material.get_shader_parameter("opacity")
	var intensity: float = material.get_shader_parameter("interference")
	var brightness: float = material.get_shader_parameter("illumination")
	var streaks: float = light.material.get_shader_parameter("streaks")
	var hand_count: int = room.hand_strip.get_child_count()
	var margin: float = material.get_shader_parameter("margin")
	var portrait := Vector2(preview.size.x / (1.0 + 2.0 * margin), preview.size.y)
	var card_bounds := portrait if special_attack else Vector2(portrait.y, portrait.x)
	if (not room.effects.center_of(energy).is_equal_approx(room.effects.center_of(preview))
			or not is_equal_approx(energy.size.aspect(), energy.texture.get_size().aspect())
			or minf(energy.size.x / card_bounds.x, energy.size.y / card_bounds.y) < 1.35):
		fail_check("The tendrils' inner boundary did not match the card and corner frame.")
		return
	if is_zero_approx(opacity) and energy.modulate.a > 0.0 and hand_count == special_hand_count:
		special_beats["charge"] = true
	if ((not special_beats.has("peak") and brightness < special_last_brightness - 0.001)
			or (special_beats.has("fade") and brightness > special_last_brightness + 0.001)):
		fail_check("Special Summon had an illumination reset or a second flash.")
		return
	special_last_brightness = brightness
	if opacity > 0.0 and opacity < 1.0 and brightness > 0.0 and hand_count == special_hand_count:
		special_beats["card appears"] = true
	if brightness >= 0.998:
		if special_peak_started_at < 0:
			special_peak_started_at = Time.get_ticks_usec()
			special_beats["peak"] = true
			if capture:
				RenderingServer.frame_post_draw.connect(func():
					special_silhouette_frame = get_viewport().get_texture().get_image(), CONNECT_ONE_SHOT)
	elif special_beats.has("peak"):
		if special_peak_ended_at < 0:
			special_peak_ended_at = Time.get_ticks_usec()
		special_beats["fade"] = true
	if hand_count == special_hand_count - 1 and energy.modulate.a > 0.0:
		var strip: Control = room.hand_strip
		var width: float = strip.get_parent().size.x
		for index in range(hand_count):
			var card := strip.get_child(index) as Control
			var final_x: float = room.hand_card_x(0, index, hand_count, width)
			if absf(card.position.x - final_x) > 0.05:
				special_beats["hand reflow"] = true
				break
	if is_zero_approx(energy.modulate.a) and streaks > 0.0:
		special_beats["streaks after glow"] = true
	if is_zero_approx(energy.modulate.a) and intensity > 0.0:
		special_beats["static after glow"] = true
	if special_beats.has("static after glow") and is_zero_approx(intensity) and is_zero_approx(streaks):
		special_beats["settled before stats"] = true
	if intensity > 0.4 and brightness < 0.40 and not special_beats.has("static"):
		special_beats["static"] = true
		if capture:
			RenderingServer.frame_post_draw.connect(func():
				special_reveal_frame = get_viewport().get_texture().get_image(), CONNECT_ONE_SHOT)


func record_special_frame() -> void:
	var now := Time.get_ticks_usec()
	var tile: Control = room.ui_buttons.get("field:0:%d" % special_slot)
	var caption := tile.find_child("CardCaption", true, false) as Label if tile != null else null
	if special_stats_frame_at < 0 and caption != null and not caption.text.is_empty():
		special_stats_frame_at = now
	var screen := get_viewport().get_texture().get_image()
	if screen != null:
		screen.resize(screen.get_width() / 2, screen.get_height() / 2, Image.INTERPOLATE_BILINEAR)
		special_recording.append(screen)
		special_frame_ms.append(str((now - special_clicked_at) / 1000.0))


func press_location(location: Array) -> void:
	var key := "hand:%d" % int(location[2]) if int(location[1]) == 2 else \
		("spell:%d:%d" if int(location[1]) == 8 else "field:%d:%d") % [int(location[0]), int(location[2])]
	if room.ui_buttons.has(key):
		room.ui_buttons[key].pressed.emit()
	else:
		fail_check("No slot control for " + key)


func press_hand_offer(choice: Dictionary, badge: String) -> void:
	var tile: Button = room.ui_buttons["hand:%d" % int(choice.location[2])]
	tile.mouse_entered.emit()
	if room.active_badge != "summon":
		fail_check("Hovering a summonable monster did not show the Summon badge.")
		return
	var visual := tile.get_node("HandVisual") as Control
	if visual.modulate == Color.WHITE:
		fail_check("An actionable hand card did not highlight with its badge.")
		return
	if badge == "set":
		var right_click := InputEventMouseButton.new()
		right_click.button_index = MOUSE_BUTTON_RIGHT
		right_click.pressed = true
		tile.gui_input.emit(right_click)
		if room.pending or room.active_badge != "set":
			fail_check("Right-click must switch to the Set badge without submitting an action.")
			return
		await save_frame("set-badge")
	tile.pressed.emit()
	if str(choice.action) in ["tribute_summon", "tribute_set"]:
		if not is_instance_valid(room.prompt_window) or room.pending:
			fail_check("The tribute offer did not wait for confirmation.")
			return
		await answer_confirmation(true)
	elif not room.pending or not room.active_badge.is_empty():
		fail_check("Left-click did not submit the shown card action and clear its badge.")


func answer_confirmation(accepted: bool) -> void:
	var dialog = room.prompt_window
	var button: TextureButton = dialog.options[0 if accepted or dialog.options.size() == 1 else 1]
	while is_instance_valid(dialog) and button.disabled:
		await get_tree().process_frame
	if is_instance_valid(dialog):
		button.pressed.emit()
		await dialog.answered


func save_frame(name: String) -> void:
	if not capture:
		return
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var screen := get_viewport().get_texture().get_image()
	if screen.save_png(capture_directory.path_join("prototype-" + name + ".png")) != OK:
		fail_check("Could not write the " + name + " screenshot.")


func fail_check(message: String) -> void:
	push_error(message)
	get_tree().quit(1)
