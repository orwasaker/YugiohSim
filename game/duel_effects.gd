extends Control

const AttackSword = preload("res://attack_sword.gd")
const DuelArt = preload("res://duel_art.gd")
const DuelStats = preload("res://duel_stats.gd")
const DuelAudio = preload("res://duel_audio.gd")
const DuelPopup = preload("res://duel_popup.gd")
const SpellSetAnimation = preload("res://spell_set_animation.gd")
const EffectCardShatter = preload("res://effect_card_shatter.gd")
const SPELL_ACTIVATION_CARD = preload("res://spell_activation_card.gdshader")
const EQUIP_HALO = preload("res://equip_halo.gdshader")
const SPECIAL_STATIC = preload("res://special_summon_static.gdshader")
const SPECIAL_ZONE_LIGHT = preload("res://special_summon_tendrils.gdshader")
const NORMAL_SUMMON_RAINBOW = preload("res://normal_summon_rainbow.gdshader")
const MONSTER_SET_SPARK = preload("res://monster_set_spark.gdshader")
const DUEL_START_SHADE = preload("res://duel_start_shade.gdshader")
const TURN_PERSPECTIVE = preload("res://turn_banner_perspective.gdshader")
const FIELD_TILES = preload("res://field_tiles.gdshader")
const COIN_REFLECTION = preload("res://coin_reflection.gdshader")
const IVORY := Color("#fff0c6")
const GOLD := Color("#ebb463")
const LP_STEP := 100
const LP_FINAL_STEP := 10
const LP_TICK := 1.0 / 30.0
const LP_COST_HOLD := 1.067
const LP_COST_PROMPT_GAP := 0.133
const DIRECT_UNHIGHLIGHT := 0.033
const DIRECT_READY := DIRECT_UNHIGHLIGHT + 0.067
const DIRECT_AIM := 0.30
const ATTACK_TRAVEL := 0.500
const MONSTER_ATTACK_TRAVEL := 0.267
const HIT_RING_DELAY := 0.067
const HIT_RING_DURATION := 0.476
const HIT_FADE_START := 0.233
const BATTLE_DAMAGE_DELAY := 0.533
const BATTLE_REVEAL_DELAY := 0.333
const BATTLE_REVEAL_SETTLE := 0.467
const DAMAGE_HOLD := 1.0
const FACE_UP_DAMAGE_HOLD := 1.100
const FACE_UP_DAMAGE_SHAKE := 0.533
const FACE_UP_DAMAGE_STATS_AT := 1.100
const FACE_UP_DAMAGE_FLASH_GAP := 0.333
const DRAW_TRAVEL := 0.233
const DRAW_GAP := 0.133
const HAND_TO_PILE_TRAVEL := 0.233
const BANISH_REVEAL := 0.167
const BANISH_TARGET_PAUSE := 0.500
const BANISH_REVEAL_HOLD := 0.233
const BANISH_TRAVEL := 0.233
const BANISH_BEAM_BUILD := 0.100
const BANISH_WHITE_AT := 0.167
const BANISH_FADE_AT := 0.267
const BANISH_END := 0.533
const BANISH_PARTICLE_FRAME := 0.067
const GRAVE_RISE_TIME := 0.233
const HAND_REVEAL_FLIP := 0.167
const HAND_REVEAL_PULSE := 4.0 / 30.0
const HAND_REVEAL_FLASHES := 8
const HAND_ROW_FLIP := 0.200
const SHUFFLE_PICKUP := 0.233
const SHUFFLE_LOOP := 0.934
const SHUFFLE_CLOSE := 0.167
const SHUFFLE_SOUND_START := SHUFFLE_PICKUP - 0.067
const SHUFFLE_SOUND_INTERVAL := 0.277
const PHASE_MERGE_TIME := 0.270
const PHASE_AFTER_MERGE := 0.767
const END_PHASE_TIMER_LEAD := 0.167
const PHASE_FLASH_TIME := 0.33
const PHASE_FADE_START := 0.37
const START_SHADE_OPEN := 0.267
const START_TITLE_OPACITY := 0.167
const START_TITLE_SETTLE := 0.233
const START_TITLE_HOLD := 0.834
const START_TITLE_FADE := 0.200
const START_SHADE_CLOSE := 0.300
const TURN_DELAY := 0.350
const TURN_SPIN_IN := 0.210
const TURN_FLASH := 0.560
const TURN_HOLD := 0.535
const TURN_SPIN_OUT := 0.265
const TURN_TO_DRAW_DELAY := 0.567
const SPELL_FIELD_HOLD := 0.400
const SET_ACTIVATION_PRESS := 0.117
const SET_ACTIVATION_PRESS_DELAY := 0.067
const SET_ACTIVATION_FLIP := 0.233
const SET_ACTIVATION_RELEASE := 0.067
const FACE_UP_ACTIVATION_HOLD := 0.117
const SET_ACTIVATION_HOLD := 0.150
const SET_ACTIVATION_FLASH := 0.467
const SPELL_GRAVE_TRAVEL := 0.267
const SPELL_FLASH_TIME := 0.533
const SPELL_FLASH_PEAK_SCALE := 1.8
const SPELL_FLASH_LAYER_ANGLE := PI / 4.0
const SPELL_FLASH_CARD_LIGHT := 0.40
const BACKROW_RAY_OPACITY := 0.55
const SPELL_RESOLVE_DELAY := 0.100
const DAMAGE_TRIGGER_HOLD := 0.133
const DAMAGE_TRIGGER_FLASH := 0.467
const DAMAGE_TRIGGER_RESOLVE := 0.133
const FIELD_VIDEO_FRAME := 1001.0 / 30000.0
const DECK_SEND_TRAVEL := 6 * FIELD_VIDEO_FRAME
const DECK_SEND_INTERVAL := 11 * FIELD_VIDEO_FRAME
const BATTLE_FLIP_REVEAL_LEAD := 4 * FIELD_VIDEO_FRAME
const BATTLE_FLIP_ACTIVATION_DELAY := 56 * FIELD_VIDEO_FRAME
const BATTLE_FLIP_SHAKE_LEAD := 43 * FIELD_VIDEO_FRAME
const BATTLE_FLIP_STATS_LEAD := 9 * FIELD_VIDEO_FRAME
const BATTLE_FLIP_RESOLVE_DELAY := 15 * FIELD_VIDEO_FRAME
const BATTLE_FLIP_DESTRUCTION_DELAY := 5 * FIELD_VIDEO_FRAME
const BATTLE_REVEAL_FLIP := 0.290 - FIELD_VIDEO_FRAME
const DEFENSE_SWEEP_EXTRA_REVEAL_GAP := 3 * FIELD_VIDEO_FRAME
const DEFENSE_SWEEP_DURATION := 12 * FIELD_VIDEO_FRAME
const DEFENSE_SWEEP_SETTLE := 20 * FIELD_VIDEO_FRAME
const DEFENSE_NO_DAMAGE_HOLD := 1.0
const DAMAGE_DECISION_PAUSE := 25 * FIELD_VIDEO_FRAME
const PREVENTED_DAMAGE_HOLD := 3 * FIELD_VIDEO_FRAME
const HAND_EFFECT_HOLD := 11 * FIELD_VIDEO_FRAME
const RANDOM_HAND_STEP := 2 * FIELD_VIDEO_FRAME
const RANDOM_HAND_STEPS := 17
const RANDOM_HAND_RISE := 6 * FIELD_VIDEO_FRAME
const RANDOM_HAND_SETTLE := 13 * FIELD_VIDEO_FRAME
const FIELD_SPELL_TRAVEL := 8 * FIELD_VIDEO_FRAME
const FIELD_SPELL_HOLD := 8 * FIELD_VIDEO_FRAME
const FIELD_SPELL_FLASH := 15 * FIELD_VIDEO_FRAME
const FIELD_SCENE_PAUSE := 19 * FIELD_VIDEO_FRAME - SPELL_RESOLVE_DELAY
const FIELD_MOSAIC_FRAMES := 45
# Each mask selects the new artwork for one instant in the clip, in screen order
# from the opponent's Spell/Trap row down to the player's Spell/Trap row.
const FIELD_TILE_MASKS := [
	4, 524416, 4608, 528416, 401536, 9028, 79908, 199008, 534276, 84044, 214624, 65895,
	370185, 748880, 351250, 257589, 593712, 1026382, 730073, 361469, 880971, 948333, 998783,
]
const EFFECT_TARGET_BEAT := 0.060
const EFFECT_TARGET_FLASH_BEATS := 6
const EFFECT_TARGET_FLASH_COLOR := Color(1.33, 1.33, 1.33)
const CHAIN_OFFER_DELAY := 0.200
const EQUIP_DELAY := 0.300
const REVIVAL_EQUIP_DELAY := 0.067
const EQUIP_GROW := 0.500
const EQUIP_TRAVEL := 0.267
const EQUIP_CONTACT := 0.033
const EQUIP_HALO_PERIOD := 1.067
const EQUIP_HALO_FADE := 0.40
const STAT_TICK := 1.0 / 30.0
const FORCED_EQUIP_TRAVEL := 8 * FIELD_VIDEO_FRAME

const DEFAULT_HAND_SPEED := 0.75
const NORMAL_SUMMON_START := 0.167
const NORMAL_SUMMON_TRAVEL := 0.233
const NORMAL_SUMMON_REFLOW := 0.367
const NORMAL_SUMMON_BEAT := 0.033
const NORMAL_SUMMON_ECHO := 0.234
const NORMAL_SUMMON_SHINE := 0.801
const FLIP_SUMMON_START := 0.167
const FLIP_SUMMON_TURN := 0.233
const FLIP_SUMMON_SETTLE := 0.100
const FLIP_EFFECT_DELAY := 14 * FIELD_VIDEO_FRAME
const MONSTER_SET_LEAD := 4 * FIELD_VIDEO_FRAME
const MONSTER_SET_TRAVEL := 9 * FIELD_VIDEO_FRAME
const MONSTER_SET_RING_DELAY := 2 * FIELD_VIDEO_FRAME
const MONSTER_SET_RING_TIME := 20 * FIELD_VIDEO_FRAME
const FUSION_MARK_IN := 8 * FIELD_VIDEO_FRAME
const FUSION_MARK_OUT := 9 * FIELD_VIDEO_FRAME
const FUSION_MARK_REVOLUTION := 120 * FIELD_VIDEO_FRAME
const FUSION_MARK_OPACITY := 0.60
const FUSION_MARK_ARTWORK := Rect2(0.119, 0.183, 0.764, 0.522)
const FUSION_MARK_READY_HOLD := 6 * FIELD_VIDEO_FRAME
const FUSION_TRANSFER_LEAD := 4 * FIELD_VIDEO_FRAME
const FUSION_TRANSFER_TIME := 7 * FIELD_VIDEO_FRAME
const FUSION_LANDING_HOLD := 18 * FIELD_VIDEO_FRAME
const FUSION_HAND_REFLOW := 12 * FIELD_VIDEO_FRAME
const FUSION_SHADE_GAP := 8 * FIELD_VIDEO_FRAME
const FUSION_MATERIAL_TURN := 7 * FIELD_VIDEO_FRAME
const FUSION_TIGHT_ORBIT_FRAME := 74.0
const FUSION_POSE_END_FRAME := 90.0
const FUSION_COLLAPSE_FRAME := FUSION_POSE_END_FRAME + 5.0
const FUSION_COLLAPSE_AT := FUSION_COLLAPSE_FRAME * FIELD_VIDEO_FRAME
const FUSION_VORTEX_OPACITY := 0.77
const FUSION_RELEASE_AT := 2 * FIELD_VIDEO_FRAME
const FUSION_RELEASE_END := 19 * FIELD_VIDEO_FRAME
const FUSION_VORTEX_END := 10 * FIELD_VIDEO_FRAME
const FUSION_LIGHT_END := 27 * FIELD_VIDEO_FRAME
const FUSION_RESULT_LIGHT := 0.68
const FUSION_CLOSE_AT := 71 * FIELD_VIDEO_FRAME
const FUSION_VORTEX_DEGREES_PER_FRAME := -7.8
# Elapsed frames, radius in card heights, and continuous angle in degrees.
const FUSION_MATERIAL_ORBIT := [
	Vector3(0, 3.85, 180.0), Vector3(23, 3.85, 180.0),
	Vector3(32, 3.82, 175.0), Vector3(36, 3.72, 170.0),
	Vector3(40, 3.61, 160.0), Vector3(44, 3.47, 144.0),
	Vector3(48, 3.31, 120.0), Vector3(52, 3.07, 88.0),
	Vector3(56, 2.82, 44.0), Vector3(59, 2.65, 4.0),
	Vector3(62, 2.43, -45.0), Vector3(65, 2.21, -101.0),
	Vector3(68, 1.96, -162.0), Vector3(71, 1.79, -226.0),
	Vector3(74, 1.45, -304.0), Vector3(77, 1.21, -394.0),
	Vector3(80, 1.01, -498.0), Vector3(83, 0.64, -614.0),
	Vector3(86, 0.39, -741.0), Vector3(88, 0.18, -826.0),
	Vector3(FUSION_POSE_END_FRAME, 0.0, -914.0),
]
const CONTROL_TRANSFER_TIME := 0.267
const MONSTER_SET_SPARKS := [Vector3(-0.49, -0.42, 0.03), Vector3(0.35, -0.31, 0.12),
	Vector3(-0.53, 0.19, 0.15), Vector3(0.54, 0.35, 0.22),
	Vector3(0.13, 0.54, 0.07), Vector3(-0.21, -0.60, 0.28), Vector3(0.57, -0.08, 0.31)]
const BATTLE_SHAKE_TICK := 1.0 / 30.0
const BATTLE_SHAKE_TIME := 0.500
const BATTLE_STATS_HOLD := 0.567
const BATTLE_FLASH_DELAY := 0.300
const BATTLE_FLASH_TIME := 0.467
const FACE_UP_DAMAGE_FLASH_TIME := 0.500
const BATTLE_CLOUD_TIME := 0.300
const BATTLE_CLOUD_FRAME_ENDS := [0.067, 0.134, 0.167, 0.267]
const EFFECT_SHATTER_TIME := 0.500
const EFFECT_SHATTER_STATS_DELAY := 0.033
const EFFECT_SHATTER_SPEED := 0.75
const EFFECT_SHATTER_STAGGER := 0.165
const EFFECT_SHATTER_GRAVE := 0.067
const EFFECT_SHATTER_SPELL := 0.300
const DESTRUCTION_BURN_DELAY := 6.0 * 1001.0 / 30000.0
const COIN_WINDUP := 0.50
const COIN_FLIGHT_TIME := 31 * FIELD_VIDEO_FRAME
const COIN_FLIGHT_HEIGHT := 0.18
const COIN_AIR_SCALE := 0.63
const COIN_SPIN_FRAME := 0.01478
const COIN_IMPACT := 6 * FIELD_VIDEO_FRAME
const COIN_RIPPLE_START := 1.48
const COIN_RIPPLE_END := 1.62
const COIN_SHINE_AT := 13 * FIELD_VIDEO_FRAME
const COIN_SHINE_TIME := 8 * FIELD_VIDEO_FRAME
const COIN_SHINE_INTENSITY := 0.96
const COIN_HOLD := 42 * FIELD_VIDEO_FRAME
const COIN_FADE := 6 * FIELD_VIDEO_FRAME
const COIN_RESOLUTION_GAP := 0.200
const COIN_THROW_SPACING := 17 * FIELD_VIDEO_FRAME
const COIN_GROUP_GAP := 2.65
const SPECIAL_LIGHT_ON := 0.150
const SPECIAL_FACE_ON := 0.350
const SPECIAL_PEAK_AT := 0.434
const SPECIAL_FADE_AT := 0.567
const SPECIAL_WHITE_OUT := 0.900
const SPECIAL_STATIC_OUT := 1.365
const SPECIAL_END := 1.502
const SPECIAL_HAND_RELEASE := 0.467
const SPECIAL_HAND_SLIDE := 0.267
const REVIVAL_ZONE_DELAY := 0.367
const REVIVAL_GRAVE_RELEASE := 0.734
const SPECIAL_FRAME_TIME := 1.0 / 30.0
const SPECIAL_SILHOUETTE_HEIGHT := 77.0
const SPECIAL_STATIC_MARGIN := 0.085
const TRIBUTE_RING_DELAY := 5 * FIELD_VIDEO_FRAME
const TRIBUTE_RING_GROW := 11 * FIELD_VIDEO_FRAME
const TRIBUTE_RING_OPACITY := 0.34
const TRIBUTE_SINGLE_SPIN_AT := 30 * FIELD_VIDEO_FRAME
const TRIBUTE_FIRST_SPIN_AT := 18 * FIELD_VIDEO_FRAME
const TRIBUTE_NEXT_SPIN_AT := 16 * FIELD_VIDEO_FRAME
const TRIBUTE_GLOW_RISE := 13 * FIELD_VIDEO_FRAME
const TRIBUTE_GLOW_HOLD := 3 * FIELD_VIDEO_FRAME
const TRIBUTE_SPIN_TIME := 15 * FIELD_VIDEO_FRAME
const TRIBUTE_NEXT_GLOW_AFTER_SPIN := 5 * FIELD_VIDEO_FRAME
const TRIBUTE_RING_END_EXPANSION := 1.30 * 1.20
const TRIBUTE_SPIN_ANGLE := TAU * (2.0 / 3.0)
const TRIBUTE_GRAVE_AT := 0.067
const TRIBUTE_SILHOUETTE_CORE := Vector2(48.0, 70.0)
const TRIBUTE_SILHOUETTE_SCALE := 0.99
const TRIBUTE_SPARK_TIME := 0.21
const TRIBUTE_SPARKS := [
	Vector3(-0.47, -0.51, 0.10), Vector3(0.52, 0.28, 0.18), Vector3(0.34, -0.48, 0.25),
	Vector3(-0.59, 0.10, 0.33), Vector3(-0.21, -0.43, 0.42), Vector3(0.56, -0.15, 0.48),
	Vector3(-0.33, 0.48, 0.53), Vector3(-0.49, -0.28, 0.60), Vector3(0.20, 0.49, 0.66),
]

var game_speed := 1.0
var test_playback_scale := 1.0
var playback_scale: float:
	get: return test_playback_scale / game_speed
var hand_speed := DEFAULT_HAND_SPEED
var art_source: DuelArt
var star_art := DuelArt.new()
var chain_art := DuelArt.new()
var chain_markers: Dictionary = {}
var sfx := DuelAudio.new()
var sword_speed := 1.0
var phase_speed := 1.0
var equip_halos: Array[TextureRect] = []
var equip_halo_tween: Tween
var sword: Control
var hit_ring: TextureRect
var hit_ring_texture: Texture2D
var banner: TextureRect
var turn_banner: Control
var end_phase_hidden_at := -1
var turn_banner_hidden_at := -1
var summon_ring: TextureRect
var damage_text: DuelPopup
var pending_damage := {}
var departing_card: TextureRect
var moving_card: TextureRect
var softened_backrow_rays := {}
var turning_card: TextureRect
var pulsing_targets: Array[CanvasItem] = []
var landed_cards: Array[TextureRect] = []
var sword_in_flight := false
var impact_point := Vector2.ZERO
var impact_progress := 1.0
var impact_tween: Tween
var destruction_point := Vector2.ZERO
var destruction_progress := 1.0
var battle_explosion: Array[Texture2D] = []
var battle_explosion_scale := 0.0
var battle_flash_time := BATTLE_FLASH_TIME
var shaking_card: Control
var fire_glow := GradientTexture2D.new()
var tribute_progress := 1.0
var tribute_ring: Texture2D
var tribute_silhouette: Texture2D
var tribute_markers := {}


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(sfx)
	star_art.directory = art_source.directory.get_base_dir().get_base_dir().path_join("y/duel")
	for number in range(1, 8):
		var frame := star_art.bitmap("effect/expl%d" % number, Color.TRANSPARENT)
		if frame == null:
			battle_explosion.clear()
			break
		battle_explosion.append(frame)
	tribute_ring = art_source.bitmap("effect/eff_set_y")
	tribute_silhouette = art_source.bitmap("effect/card_pika_h", Color.BLACK)
	hit_ring_texture = star_art.bitmap("effect/atk_eff", Color.TRANSPARENT)
	var heat := Gradient.new()
	heat.offsets = PackedFloat32Array([0.0, 0.28, 0.53, 0.77, 1.0])
	heat.colors = PackedColorArray([Color("#fff7bd"), Color("#fff15a"), Color("#ffba20"),
		Color(1.0, 0.37, 0.03, 0.56), Color(1.0, 0.21, 0.02, 0.0)])
	fire_glow.gradient = heat
	fire_glow.fill = GradientTexture2D.FILL_RADIAL
	fire_glow.fill_from = Vector2(0.5, 0.5)
	fire_glow.fill_to = Vector2(1.0, 0.5)
	fire_glow.width = 128
	fire_glow.height = 128


func _process(_delta: float) -> void:
	var now := DuelAnimationClock.now_usec()
	var timing := playback_scale
	for key in tribute_markers.keys():
		var marker: Dictionary = tribute_markers[key]
		var art := marker.anchor.get_ref() as Control
		var ring: TextureRect = marker.ring
		var age := (now - int(marker.started)) / (1000000.0 * timing)
		var progress := smoothstep(TRIBUTE_RING_DELAY, TRIBUTE_RING_DELAY + TRIBUTE_RING_GROW, age)
		if art != null and art.is_inside_tree():
			marker.center = center_of(art)
			marker.height = art.size.y
		var diameter := float(marker.height) * lerpf(0.50, 1.14, progress) * float(marker.expansion)
		ring.position = marker.center - ring.pivot_offset
		ring.scale = Vector2.ONE * diameter / ring.size.y
		ring.rotation = age * 2.6
		ring.visible = age >= TRIBUTE_RING_DELAY
		ring.modulate.a = (lerpf(0.08, TRIBUTE_RING_OPACITY, progress) + float(marker.charge)) * float(marker.opacity)


func mark_tribute(key: String, art: Control) -> void:
	if art == null or tribute_ring == null:
		return
	if tribute_markers.has(key):
		tribute_markers[key].anchor = weakref(art)
		return
	var ring := card_sprite(tribute_ring, center_of(art), art.size.y)
	ring.name = "TributeSelectionRing"
	ring.hide()
	var additive := CanvasItemMaterial.new()
	additive.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	ring.material = additive
	tribute_markers[key] = {"anchor": weakref(art), "center": center_of(art), "height": art.size.y,
		"ring": ring, "started": DuelAnimationClock.now_usec(), "opacity": 1.0, "charge": 0.0, "expansion": 1.0}


func clear_tribute_marker(key: String) -> void:
	var marker: Dictionary = tribute_markers.get(key, {})
	if not marker.is_empty():
		marker.ring.hide()
		marker.ring.queue_free()
		tribute_markers.erase(key)


func clear_tribute_markers() -> void:
	for key in tribute_markers.keys():
		clear_tribute_marker(key)


func center_of(control: Control) -> Vector2:
	return point_on(control, control.size * 0.5)


func point_on(control: Control, point: Vector2) -> Vector2:
	return get_global_transform_with_canvas().affine_inverse() * (
		control.get_global_transform_with_canvas() * point)


func attack_time_scale() -> float:
	return playback_scale / sword_speed


func play_timeline(duration: float, update: Callable, elapsed := 0.0) -> void:
	# Start at the current animation time so the previous frame never advances a new effect.
	var started := DuelAnimationClock.now_usec()
	var time := elapsed
	while time < duration:
		update.call(time)
		await DuelAnimationClock.next_frame(get_tree())
		time = elapsed + (DuelAnimationClock.now_usec() - started) / 1000000.0
	update.call(duration)


func strike(start: Vector2, target: Vector2, direct: bool, elapsed := 0.0,
		initial_angle := 0.0, marker: Control = null, target_span := 0.0, aim_from_ready := false,
		fallback_span := 86.0, already_aimed := false, pay_at_impact := Callable()) -> void:
	var started := DuelAnimationClock.now_usec()
	var timing := attack_time_scale()
	var target_angle := start.angle_to_point(target) + PI * 0.5
	var blade := make_sword()
	blade.size = Vector2.ONE * fallback_span
	if is_instance_valid(marker):
		# Keep the replacement sword the same size as the existing field marker.
		var edge := minf(marker.size.x, marker.size.y)
		if edge > 0.0:
			blade.size = Vector2.ONE * edge
		marker.hide()
	add_child(blade)
	sword = blade
	var turns_before_launch := not already_aimed and (direct or aim_from_ready)
	var aim_at := DIRECT_READY if direct and not already_aimed else 0.0
	var launch_at := aim_at + (DIRECT_AIM if turns_before_launch else 0.0)
	var travel := ATTACK_TRAVEL - DIRECT_AIM if direct else MONSTER_ATTACK_TRAVEL
	var hit_at := launch_at + travel
	var age := (elapsed + (DuelAnimationClock.now_usec() - started) / 1000000.0) / timing
	# If the engine is unusually slow to confirm, play the full animation on receipt.
	if age >= launch_at + (hit_at - launch_at) * 0.5:
		age = 0.0
	var update_flight := func(seconds: float):
		var time := seconds / timing
		var readiness := 0.0 if time < aim_at else 1.0
		var aim_progress := smoothstep(aim_at, launch_at, time) if turns_before_launch else 1.0
		blade.aim_angle = lerp_angle(initial_angle, target_angle, aim_progress)
		blade.self_modulate.a = lerpf(AttackSword.READY_OPACITY, 1.0, readiness)
		var progress := clampf(inverse_lerp(launch_at, hit_at, time), 0.0, 1.0)
		blade.position = start.lerp(target, pow(progress, 2.0 if direct else 1.65)) - blade.size * 0.5
		sword_in_flight = progress > 0.0 and progress < 1.0
		blade.queue_redraw()
	await play_timeline(hit_at * timing, update_flight, age * timing)
	blade.embedded = true
	blade.queue_redraw()
	impact_point = target
	sfx.play(&"attack")
	await show_attack_impact(blade, target, timing, target_span, pay_at_impact.is_valid())
	if pay_at_impact.is_valid():
		# The ring is gone but the embedded sword remains until LP payment ends.
		await pay_at_impact.call()
		await play_timeline((HIT_RING_DURATION - HIT_FADE_START) * timing, func(seconds: float):
			blade.self_modulate.a = 1.0 - clampf(seconds / ((HIT_RING_DURATION - HIT_FADE_START) * timing), 0.0, 1.0))
	blade.hide()
	blade.queue_free()
	sword = null


func show_attack_impact(blade: AttackSword, point: Vector2, timing: float, target_span: float, hold_blade := false) -> void:
	if hit_ring_texture != null:
		var height := target_span if target_span > 0.0 else float(hit_ring_texture.get_height())
		hit_ring = card_sprite(hit_ring_texture, point, height)
		hit_ring.name = "AttackHitRing"
		move_child(hit_ring, blade.get_index())
	await play_timeline((HIT_RING_DELAY + HIT_RING_DURATION) * timing, func(seconds: float):
		var ring_age := seconds / timing - HIT_RING_DELAY
		var progress := clampf(ring_age / HIT_RING_DURATION, 0.0, 1.0)
		var opacity := 1.0 - clampf(inverse_lerp(HIT_FADE_START, HIT_RING_DURATION, ring_age), 0.0, 1.0)
		blade.self_modulate.a = 1.0 if hold_blade else opacity
		if hit_ring != null:
			hit_ring.visible = ring_age >= 0.0
			hit_ring.scale = Vector2.ONE * lerpf(0.25 if target_span > 0.0 else 0.34, 1.4, progress)
			hit_ring.modulate.a = opacity)
	if hit_ring != null:
		hit_ring.hide()
		hit_ring.queue_free()
		hit_ring = null


func make_sword() -> AttackSword:
	var blade := AttackSword.new()
	blade.blade_texture = art_source.bitmap("effect/atk_icon")
	blade.contact_texture = art_source.bitmap("effect/atk_icon2")
	return blade


func show_banner(phase: String, seat: int, center: Vector2, start_timer := Callable()) -> void:
	if phase == "battle":
		sfx.play(&"battle_turn")
	var frames := art_source.banner_frames(phase, seat)
	if not frames.is_empty():
		await show_phase_banner(frames, center, start_timer)
	elif start_timer.is_valid():
		start_timer.call()
	if phase == "end":
		end_phase_hidden_at = DuelAnimationClock.now_usec()


func show_duel_start() -> void:
	end_phase_hidden_at = -1
	turn_banner_hidden_at = -1
	sfx.stop_all()
	sfx.start_music()
	var texture := art_source.bitmap("effect/duel_start_e")
	if texture == null:
		return
	var shade := add_duel_shade("DuelStartShade")
	var mask := shade.material as ShaderMaterial

	var title_height := size.x * 0.62 * texture.get_height() / texture.get_width()
	banner = card_sprite(texture, size * 0.5, title_height)
	banner.name = "DuelStartTitle"
	banner.modulate.a = 0.0
	banner.hide()
	var fade_at := START_SHADE_OPEN + START_TITLE_SETTLE + START_TITLE_HOLD
	var close_at := fade_at + START_TITLE_FADE
	var total := close_at + START_SHADE_CLOSE
	await play_timeline(total * playback_scale, func(seconds: float):
		var time := seconds / playback_scale
		var opening := clampf(time / START_SHADE_OPEN, 0.0, 1.0)
		var closing := clampf((time - close_at) / START_SHADE_CLOSE, 0.0, 1.0)
		mask.set_shader_parameter("coverage", opening * (1.0 - closing))
		var was_visible := banner.visible
		banner.visible = time >= START_SHADE_OPEN and time < close_at
		if banner.visible:
			var title_age := time - START_SHADE_OPEN
			var opacity := clampf(title_age / START_TITLE_OPACITY, 0.0, 1.0)
			var settle := clampf(title_age / START_TITLE_SETTLE, 0.0, 1.0)
			var fade := clampf((time - fade_at) / START_TITLE_FADE, 0.0, 1.0)
			banner.scale = Vector2.ONE * lerpf(1.62, 1.0, settle)
			banner.modulate.a = lerpf(0.05, 1.0, opacity) * (1.0 - fade)
			if not was_visible:
				sfx.play(&"start"))
	banner.queue_free()
	banner = null
	shade.hide()
	shade.queue_free()


func add_duel_shade(node_name: String) -> ColorRect:
	var shade := ColorRect.new()
	shade.name = node_name
	shade.color = Color(0.0, 0.0, 0.0, 0.48)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mask := ShaderMaterial.new()
	mask.shader = DUEL_START_SHADE
	shade.material = mask
	add_child(shade)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	return shade


func add_fusion_mark(card: TextureRect, started_at: int) -> void:
	if card.has_node("FusionMaterialMark"):
		return
	var picture := art_source.bitmap("effect/fusion_mark", Color.BLACK)
	if picture == null:
		return
	var artwork := Control.new()
	artwork.name = "FusionMaterialMark"
	artwork.mouse_filter = Control.MOUSE_FILTER_IGNORE
	artwork.clip_contents = true
	card.add_child(artwork)
	var mark := TextureRect.new()
	mark.name = "Spiral"
	mark.texture = picture
	mark.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var ink := ShaderMaterial.new()
	ink.shader = preload("res://fusion_vortex.gdshader")
	mark.material = ink
	artwork.add_child(mark)
	var fit := func():
		artwork.position = card.size * FUSION_MARK_ARTWORK.position
		artwork.size = card.size * FUSION_MARK_ARTWORK.size
		# A slight overscan lets the outer arms meet the artwork edges throughout the turn.
		var span := maxf(artwork.size.x, artwork.size.y) * 1.07
		mark.size = picture.get_size() * (span / picture.get_width())
		mark.pivot_offset = mark.size * 0.5
		mark.position = artwork.size * 0.5 - mark.pivot_offset
	card.resized.connect(fit)
	artwork.tree_exiting.connect(func(): card.resized.disconnect(fit), CONNECT_ONE_SHOT)
	fit.call()
	var timing := playback_scale
	var animate := func(_progress: float):
		var age := (DuelAnimationClock.now_usec() - started_at) / (1000000.0 * timing)
		mark.rotation = -fposmod(age / FUSION_MARK_REVOLUTION, 1.0) * TAU
		if not mark.has_meta("Dismissing"):
			var growth := smoothstep(0.0, FUSION_MARK_IN, age)
			mark.scale = Vector2.ONE * lerpf(0.22, 1.0, growth)
			mark.modulate.a = growth * FUSION_MARK_OPACITY
	animate.call(0.0)
	mark.create_tween().set_loops().tween_method(animate, 0.0, 1.0, 1.0)


func fade_fusion_mark(card: TextureRect) -> void:
	var artwork := card.get_node_or_null("FusionMaterialMark") as Control
	if artwork == null:
		return
	var mark := artwork.get_node("Spiral") as TextureRect
	mark.set_meta("Dismissing", true)
	var initial_scale := mark.scale
	var initial_opacity := mark.modulate.a
	var duration := FUSION_MARK_OUT * playback_scale
	await play_timeline(duration, func(elapsed: float):
		var fraction := smoothstep(0.0, duration, elapsed)
		mark.modulate.a = initial_opacity * (1.0 - fraction)
		mark.scale = initial_scale * lerpf(1.0, 1.18, fraction))
	artwork.hide()
	artwork.queue_free()


func fusion_blend() -> CanvasItemMaterial:
	var material := CanvasItemMaterial.new()
	material.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	return material


func fusion_material_pose(frame: float) -> Vector2:
	var opening: Vector3 = FUSION_MATERIAL_ORBIT[1]
	if frame <= opening.x:
		return Vector2.LEFT * opening.y
	for i in range(2, FUSION_MATERIAL_ORBIT.size()):
		var end: Vector3 = FUSION_MATERIAL_ORBIT[i]
		if frame > end.x:
			continue
		var start: Vector3 = FUSION_MATERIAL_ORBIT[i - 1]
		var before: Vector3 = FUSION_MATERIAL_ORBIT[i - 2]
		var after: Vector3 = FUSION_MATERIAL_ORBIT[mini(i + 1, FUSION_MATERIAL_ORBIT.size() - 1)]
		var span := end.x - start.x
		var from := Vector2(start.y, start.z)
		var to := Vector2(end.y, end.z)
		var incoming := (from - Vector2(before.y, before.z)) / (start.x - before.x)
		var movement := (to - from) / span
		var outgoing := (Vector2(after.y, after.z) - to) / maxf(after.x - end.x, 1.0)
		# Limit both tangents so the orbit cannot change direction or move back out.
		var from_tangent := Vector2(fusion_orbit_tangent(incoming.x, movement.x),
			fusion_orbit_tangent(incoming.y, movement.y))
		var to_tangent := Vector2(fusion_orbit_tangent(movement.x, outgoing.x),
			fusion_orbit_tangent(movement.y, outgoing.y))
		var polar := from.bezier_interpolate(from + from_tangent * span / 3.0, to - to_tangent * span / 3.0,
			to, inverse_lerp(start.x, end.x, frame))
		return Vector2.from_angle(deg_to_rad(polar.y)) * polar.x
	return Vector2.ZERO


func fusion_orbit_tangent(incoming: float, outgoing: float) -> float:
	return 2.0 * incoming * outgoing / (incoming + outgoing) if incoming * outgoing > 0.0 else 0.0


func update_fusion_sparks(particles: Array[TextureRect], particle_frames: Array[Array], center: Vector2,
		spread: float, frame: float, opacity: float) -> void:
	for index in range(particles.size()):
		var spark := particles[index]
		var lifetime := 24.0 + (index % 4) * 2.0
		var offset := index * 1.73
		var emission := floorf((frame + offset) / lifetime)
		var born := emission * lifetime - offset
		spark.visible = opacity > 0.0 and born <= FUSION_COLLAPSE_FRAME - 8.0
		if not spark.visible:
			continue
		var end := minf(born + lifetime, FUSION_COLLAPSE_FRAME)
		var cycle := clampf(inverse_lerp(born, end, frame), 0.0, 1.0)
		var angle := index * 2.39996 + emission * 1.67
		var distance := lerpf(0.48, 1.0, fposmod(index * 0.618 + emission * 0.293, 1.0))
		var travel := 1.0 - cycle
		var orbit := Vector2.from_angle(angle - TAU * 0.70 * cycle) * spread * distance * travel
		var pulse := sin(PI * cycle)
		var frames: Array = particle_frames[index % 2]
		spark.texture = frames[mini(frames.size() - 1, int(pulse * frames.size()))]
		spark.position = center + orbit - spark.pivot_offset
		spark.scale = Vector2.ONE * lerpf(0.68, 1.16, pulse)
		spark.modulate.a = opacity * pow(pulse, 2.0)


func show_fusion_scene(materials: Array[Texture2D], result: Texture2D, width: float) -> void:
	var vortex_texture := art_source.bitmap("effect/fusion_uzu", Color.BLACK)
	var circle_texture := art_source.bitmap("effect/fusion_cir", Color.BLACK)
	if result == null or vortex_texture == null or circle_texture == null:
		return
	var center := size * 0.5
	var timing := playback_scale
	await get_tree().create_timer(FUSION_SHADE_GAP * timing, false).timeout
	var shade := add_duel_shade("FusionShade")
	var mask := shade.material as ShaderMaterial
	await play_timeline(START_SHADE_OPEN * timing, func(seconds: float):
		mask.set_shader_parameter("coverage", seconds / (START_SHADE_OPEN * timing)))
	var blend := fusion_blend()
	var height := width * 0.125
	var vortex := card_sprite(vortex_texture, center, height * 3.57)
	vortex.name = "FusionVortex"
	var vortex_light := ShaderMaterial.new()
	vortex_light.shader = preload("res://fusion_vortex.gdshader")
	vortex.material = vortex_light
	var cards: Array[TextureRect] = []
	for texture in materials:
		if texture != null:
			var card := card_sprite(texture, center, height)
			card.name = "FusionMaterialPortrait"
			cards.append(card)
	var particle_frames := white_spark_frames()
	var particles: Array[TextureRect] = []
	if not particle_frames[0].is_empty() and not particle_frames[1].is_empty():
		for index in range(22):
			var spark := card_sprite(particle_frames[index % 2][0], center, height * 0.13)
			spark.name = "FusionSparkle"
			spark.material = blend
			particles.append(spark)
	var spark_spread := minf(size.x * 0.46, height * 4.8)
	var portrait := card_sprite(result, center, height * 1.04)
	portrait.name = "FusionResult"
	portrait.hide()
	var illumination := ShaderMaterial.new()
	illumination.shader = SPELL_ACTIVATION_CARD
	illumination.set_shader_parameter("glow_tint", Vector3(1.0, 0.93, 1.0))
	illumination.set_shader_parameter("illumination", FUSION_RESULT_LIGHT)
	illumination.set_shader_parameter("shade_span", portrait.size.y / size.y)
	portrait.material = illumination
	sfx.play(&"fusion1")
	await play_timeline(FUSION_COLLAPSE_AT * timing, func(seconds: float):
		var time := seconds / timing
		var frame := time / FIELD_VIDEO_FRAME
		vortex.rotation = deg_to_rad(frame * FUSION_VORTEX_DEGREES_PER_FRAME - 9.0)
		vortex.scale = Vector2.ONE * lerpf(0.035, 1.0, smoothstep(4.0, 41.0, frame))
		vortex.modulate.a = lerpf(0.12, FUSION_VORTEX_OPACITY, smoothstep(4.0, 28.0, frame))
		var pose_frame := frame
		if frame > FUSION_TIGHT_ORBIT_FRAME:
			pose_frame = remap(frame, FUSION_TIGHT_ORBIT_FRAME, FUSION_COLLAPSE_FRAME,
				FUSION_TIGHT_ORBIT_FRAME, FUSION_POSE_END_FRAME)
		var pose := fusion_material_pose(pose_frame)
		var turn := sin(clampf(time / FUSION_MATERIAL_TURN, 0.0, 1.0) * PI * 0.5)
		var shrink := lerpf(1.0, 0.72, smoothstep(83.0, FUSION_POSE_END_FRAME, pose_frame))
		for index in range(cards.size()):
			var card := cards[index]
			var phase := PI + TAU * index / cards.size()
			var orbit := pose.rotated(phase) * height
			card.position = center + orbit - card.pivot_offset
			card.scale = Vector2(maxf(0.025, turn), 1.0) * shrink
		update_fusion_sparks(particles, particle_frames, center, spark_spread, frame,
			0.94 * smoothstep(17.0, 33.0, frame))
	)
	for item in cards + particles:
		item.hide()
		item.queue_free()
	portrait.show()
	var circle := card_sprite(circle_texture, center, height * 5.40)
	circle.name = "FusionCircle"
	var wave := ShaderMaterial.new()
	wave.shader = preload("res://fusion_wave.gdshader")
	circle.material = wave
	sfx.play(&"fusion2")
	await play_timeline((FUSION_CLOSE_AT + START_SHADE_CLOSE) * timing, func(seconds: float):
		var time := seconds / timing
		var burst := clampf(inverse_lerp(FUSION_RELEASE_AT, FUSION_RELEASE_END, time), 0.0, 1.0)
		var close := 1.0 - clampf((time - FUSION_CLOSE_AT) / START_SHADE_CLOSE, 0.0, 1.0)
		var collapse := 1.0 - smoothstep(0.0, FUSION_VORTEX_END, time)
		vortex.visible = collapse > 0.0
		vortex.scale = Vector2.ONE * maxf(0.02, collapse)
		vortex.modulate.a = FUSION_VORTEX_OPACITY * (1.0 - smoothstep(3 * FIELD_VIDEO_FRAME, FUSION_VORTEX_END, time))
		vortex.rotation = deg_to_rad((FUSION_COLLAPSE_AT + time) / FIELD_VIDEO_FRAME * FUSION_VORTEX_DEGREES_PER_FRAME - 9.0)
		circle.scale = Vector2.ONE * lerpf(0.22, 1.0, ease(burst, 0.47))
		circle.rotation = time * TAU * 1.05
		circle.visible = time < FUSION_RELEASE_END
		var rim_softness := smoothstep(0.38, 0.96, burst)
		circle.modulate.a = 0.82 * (1.0 - smoothstep(0.17, 1.0, burst)) * (1.0 - 0.10 * rim_softness)
		wave.set_shader_parameter("rim_softness", rim_softness)
		wave.set_shader_parameter("flash_strength", 1.0 - smoothstep(0.08, 0.82, burst))
		if time < FUSION_RELEASE_AT:
			var seed := smoothstep(0.0, FUSION_RELEASE_AT, time)
			circle.scale = Vector2.ONE * lerpf(0.13, 0.22, seed)
			circle.modulate.a *= seed
		var light := lerpf(FUSION_RESULT_LIGHT, 0.34, smoothstep(3 * FIELD_VIDEO_FRAME, 12 * FIELD_VIDEO_FRAME, time))
		light *= 1.0 - smoothstep(12 * FIELD_VIDEO_FRAME, FUSION_LIGHT_END, time)
		illumination.set_shader_parameter("illumination", light)
		mask.set_shader_parameter("coverage", close)
		illumination.set_shader_parameter("shade_coverage", close))
	for node in [portrait, circle, vortex, shade]:
		node.hide()
		node.queue_free()


func show_phase_banner(frames: Array[Texture2D], center: Vector2, start_timer := Callable()) -> void:
	banner = card_sprite(frames[0], center, 49.0)
	var other := card_sprite(frames[0], center, banner.size.y)
	other.name = "PhaseBannerRight"
	var settled_position := banner.position
	var initial_offset := banner.size.x * 0.32
	var total := PHASE_MERGE_TIME + PHASE_AFTER_MERGE
	var timing := playback_scale / phase_speed
	var timer_started := [false]
	await play_timeline(total * timing, func(seconds: float):
		var time := seconds / timing
		if start_timer.is_valid() and not timer_started[0] and time >= total - END_PHASE_TIMER_LEAD:
			timer_started[0] = true
			start_timer.call()
		if time < PHASE_MERGE_TIME:
			var approach := time / PHASE_MERGE_TIME
			var offset := Vector2(initial_offset * (1.0 - approach), 0)
			banner.position = settled_position - offset
			other.position = settled_position + offset
			banner.modulate.a = approach * 0.50
			other.modulate.a = banner.modulate.a
			return
		other.hide()
		banner.position = settled_position
		var age := time - PHASE_MERGE_TIME
		var opacity := 1.0 - clampf(inverse_lerp(PHASE_FADE_START, PHASE_AFTER_MERGE, age), 0.0, 1.0)
		var brightness := 1.0
		if frames.size() > 1:
			var frame := 0
			if age < PHASE_FLASH_TIME:
				frame = mini(1 + int(age / PHASE_FLASH_TIME * (frames.size() - 1)), frames.size() - 1)
			banner.texture = frames[frame]
		else:
			brightness += 0.40 * (1.0 - smoothstep(0.07, PHASE_FLASH_TIME, age))
		banner.modulate = Color(brightness, brightness, brightness, opacity))
	banner.hide()
	banner.queue_free()
	other.queue_free()
	banner = null


func show_turn(seat: int, center: Vector2, on_begin := Callable()) -> void:
	var frames := star_art.next_turn_frames(seat)
	var ended := end_phase_hidden_at if end_phase_hidden_at >= 0 else DuelAnimationClock.now_usec()
	end_phase_hidden_at = -1
	var begins := ended + roundi(TURN_DELAY * playback_scale * 1000000.0)
	while DuelAnimationClock.now_usec() < begins:
		await DuelAnimationClock.next_frame(get_tree())
	if on_begin.is_valid():
		on_begin.call()

	if frames.is_empty():
		var label := Label.new()
		label.text = "Next Player’s Turn"
		label.mouse_filter = Control.MOUSE_FILTER_IGNORE
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		label.add_theme_font_size_override("font_size", 38)
		label.add_theme_color_override("font_color", Color("#bedaff") if seat == 0 else Color("#ffd4dc"))
		label.size = Vector2(420, 76)
		label.position = center - label.size * 0.5
		add_child(label)
		turn_banner = label
		sfx.play(&"turn_change")
		await get_tree().create_timer((TURN_SPIN_IN + TURN_FLASH + TURN_HOLD + TURN_SPIN_OUT) * playback_scale, false).timeout
	else:
		await show_turn_art(frames, center)
	turn_banner.hide()
	turn_banner.queue_free()
	turn_banner = null
	turn_banner_hidden_at = DuelAnimationClock.now_usec()


func wait_for_draw_phase() -> void:
	if turn_banner_hidden_at < 0:
		return
	var draw_at := turn_banner_hidden_at + roundi(TURN_TO_DRAW_DELAY * playback_scale * 1000000.0)
	turn_banner_hidden_at = -1
	while DuelAnimationClock.now_usec() < draw_at:
		await DuelAnimationClock.next_frame(get_tree())


func show_turn_art(frames: Array[Texture2D], center: Vector2) -> void:
	var padding := Vector2(1.35, 2.2)
	var edge_angle := deg_to_rad(87.0)
	var plate := card_sprite(frames[0], center, 72.0)
	plate.size *= padding
	plate.pivot_offset = plate.size * 0.5
	plate.position = center - plate.pivot_offset
	var material := ShaderMaterial.new()
	material.shader = TURN_PERSPECTIVE
	material.set_shader_parameter("padding", padding)
	material.set_shader_parameter("angle", edge_angle)
	plate.material = material
	turn_banner = plate
	sfx.play(&"turn_change")

	var flash_ends := TURN_SPIN_IN + TURN_FLASH
	var spin_out_at := flash_ends + TURN_HOLD
	var total := spin_out_at + TURN_SPIN_OUT
	await play_timeline(total * playback_scale, func(seconds: float):
		var time := seconds / playback_scale
		var entrance := clampf(time / TURN_SPIN_IN, 0.0, 1.0)
		var exit := clampf((time - spin_out_at) / TURN_SPIN_OUT, 0.0, 1.0)
		material.set_shader_parameter("angle", edge_angle * (1.0 - entrance - exit))
		var flash := clampf((time - TURN_SPIN_IN) / TURN_FLASH, 0.0, 1.0)
		plate.texture = frames[int(flash * (frames.size() - 1))])


func show_summon_ring(point: Vector2, face_up: bool) -> void:
	var sprite := art_source.bitmap("effect/eff_set_y" if face_up else "effect/eff_set_b")
	if sprite == null:
		if face_up:
			flash_at(point)
		return
	var ring := card_sprite(sprite, point, 100.0)
	summon_ring = ring
	ring.scale = Vector2.ONE * 0.58
	var duration := 0.26 * playback_scale
	var tween := create_tween().set_parallel(true)
	tween.tween_property(ring, "scale", Vector2.ONE * 1.12, duration).set_trans(Tween.TRANS_CUBIC)
	tween.tween_property(ring, "rotation", 0.53 if face_up else -0.53, duration)
	tween.tween_property(ring, "modulate:a", 0.0, duration * 0.64).set_delay(duration * 0.36)
	await tween.finished
	ring.queue_free()
	summon_ring = null


func show_normal_summon(starting_face: Texture2D, face: Texture2D, hand: Rect2, field_art: TextureRect,
		clicked_at: int, reflow: Callable, reveal_stats: Callable, from_tribute := false, stats_on_landing := false) -> void:
	var speed := DEFAULT_HAND_SPEED / hand_speed
	var start := 0.0 if from_tribute else NORMAL_SUMMON_START
	var landing := start + NORMAL_SUMMON_TRAVEL * speed
	var stats_at := start + NORMAL_SUMMON_REFLOW * speed
	var timing := playback_scale

	var flight := card_sprite(starting_face, hand.get_center(), hand.size.y)
	flight.name = "NormalSummonFlight"
	flight.rotation = field_art.rotation
	flight.hide()
	var beat := [0]
	var elapsed := (DuelAnimationClock.now_usec() - clicked_at) / 1000000.0 if clicked_at >= 0 else 0.0
	await play_timeline(stats_at * timing, func(seconds: float):
		var time := seconds / timing
		if time < start:
			return
		if beat[0] == 0:
			beat[0] = 1
			flight.show()
			moving_card = flight
			sfx.play(&"card_move")
		if reflow.is_valid():
			reflow.call(clampf(inverse_lerp(start, stats_at, time), 0.0, 1.0))
		if time < landing:
			var progress := inverse_lerp(start, landing, time)
			var travel := ease(progress, 0.72)
			var zoom := hand.size.lerp(field_art.size, travel) / flight.size
			if starting_face != face:
				zoom.x *= hand_reveal_width(flight, face, progress)
			flight.scale = zoom
			flight.position = hand.get_center().lerp(center_of(field_art), travel) - flight.pivot_offset
			return
		if beat[0] == 1:
			beat[0] = 2
			flight.hide()
			moving_card = null
			field_art.texture = face
			if stats_on_landing:
				reveal_stats.call()
	, minf(elapsed, start * timing))
	if not stats_on_landing:
		reveal_stats.call()
	flight.queue_free()
	await show_summon_finish(field_art, face)


func show_flip_summon(art: TextureRect, face: Texture2D, angle: float, caption: Control,
		clicked_at: int, reveal_stats: Callable) -> void:
	var timing := playback_scale
	var opening_angle := art.rotation
	var starting_scale := art.scale
	var land := FLIP_SUMMON_START + FLIP_SUMMON_TURN
	var elapsed := (DuelAnimationClock.now_usec() - clicked_at) / 1000000.0 if clicked_at >= 0 else 0.0
	await play_timeline(land * timing, func(seconds: float):
		var time := seconds / timing
		if time < FLIP_SUMMON_START:
			return
		if turning_card != art:
			turning_card = art
			if caption != null:
				hide_monster_stats(caption, true)
		var progress := clampf(inverse_lerp(FLIP_SUMMON_START, land, time), 0.0, 1.0)
		art.rotation = lerp_angle(opening_angle, angle, progress)
		var width := absf(cos(PI * progress))
		art.scale = starting_scale * Vector2(width, 1.0)
		art.visible = width >= 0.24
		if progress >= 0.5 and face != art.texture:
			art.texture = face
			sfx.play(&"card_open")
	, minf(elapsed, FLIP_SUMMON_START * timing))
	turning_card = null
	if reveal_stats.is_valid():
		reveal_stats.call()
	await get_tree().create_timer(FLIP_SUMMON_SETTLE * timing, false).timeout
	await show_summon_finish(art, face)


func show_summon_finish(field_art: TextureRect, face: Texture2D) -> void:
	var echo_at := NORMAL_SUMMON_BEAT
	var shine_at := echo_at + NORMAL_SUMMON_ECHO + NORMAL_SUMMON_BEAT
	var end := shine_at + NORMAL_SUMMON_SHINE
	var timing := playback_scale
	var echo := card_sprite(face, center_of(field_art), field_art.size.y)
	echo.name = "NormalSummonEcho"
	echo.rotation = field_art.rotation
	echo.size = field_art.size
	echo.pivot_offset = echo.size * 0.5
	echo.hide()
	var rainbow := art_source.bitmap("effect/eff_rainbow", Color.TRANSPARENT)
	var original_material := field_art.material
	var sheen := ShaderMaterial.new()
	if rainbow != null:
		sheen.shader = NORMAL_SUMMON_RAINBOW
		sheen.set_shader_parameter("rainbow", rainbow)
		sheen.set_shader_parameter("upside_down", cos(field_art.rotation) < 0.0)
		sheen.set_shader_parameter("strength", 0.0)
		field_art.material = sheen

	await play_timeline(end * timing, func(seconds: float):
		var time := seconds / timing
		echo.visible = time >= echo_at and time < echo_at + NORMAL_SUMMON_ECHO
		if echo.visible:
			var growth := (time - echo_at) / NORMAL_SUMMON_ECHO
			echo.position = center_of(field_art) - echo.pivot_offset
			echo.scale = Vector2.ONE * lerpf(1.0, 1.90, growth)
			echo.modulate.a = 0.59 * (1.0 - growth)
		if rainbow != null and time >= shine_at:
			var progress := clampf((time - shine_at) / NORMAL_SUMMON_SHINE, 0.0, 1.0)
			var light := minf(progress / 0.44, (1.0 - progress) / 0.56)
			sheen.set_shader_parameter("progress", progress)
			sheen.set_shader_parameter("strength", 0.16 + 0.48 * light)
	)
	field_art.material = original_material
	echo.queue_free()


func transfer_monster(source: TextureRect, target: TextureRect) -> void:
	var center := center_of(source)
	var flight := card_sprite(source.texture, center, source.size.y)
	flight.name = "ControlTransferFlight"
	flight.size = source.size
	flight.pivot_offset = source.size * 0.5
	flight.rotation = source.rotation
	var initial_angle := source.rotation
	var angle_delta := angle_difference(initial_angle, target.rotation)
	source.texture = null
	moving_card = flight
	sfx.play(&"card_move")
	var duration := CONTROL_TRANSFER_TIME * playback_scale
	await play_timeline(duration, func(seconds: float):
		var progress := seconds / duration
		flight.position = center.lerp(center_of(target), ease(progress, 0.85)) - flight.pivot_offset
		flight.rotation = initial_angle + angle_delta * progress)
	target.texture = flight.texture
	flight.hide()
	flight.queue_free()
	moving_card = null


func set_monster(front: Texture2D, back: Texture2D, hand: Rect2, target: TextureRect,
		clicked_at: int, reflow: Callable, from_tribute := false) -> void:
	var timing := playback_scale
	var elapsed := (DuelAnimationClock.now_usec() - clicked_at) / 1000000.0 if clicked_at >= 0 else 0.0
	var lead := MONSTER_SET_LEAD * timing - elapsed
	if not from_tribute and lead > 0.0:
		await get_tree().create_timer(lead, false).timeout
	var flight := card_sprite(front, hand.get_center(), hand.size.y)
	flight.name = "MonsterSetFlight"
	flight.size = target.size
	flight.pivot_offset = target.size * 0.5
	moving_card = flight
	sfx.play(&"card_move")
	var angle := target.rotation - PI * 0.5
	var duration := MONSTER_SET_TRAVEL * DEFAULT_HAND_SPEED / hand_speed * timing
	await play_timeline(duration, func(seconds: float):
		var progress := seconds / duration
		var travel := ease(progress, 0.82)
		var flip := smoothstep(0.18, 0.93, progress)
		var width := absf(cos(PI * flip)) if front != back else 1.0
		flight.visible = width > 0.16
		flight.scale = hand.size.lerp(target.size, travel) / flight.size * Vector2(maxf(width, 0.01), 1.0)
		flight.position = hand.get_center().lerp(center_of(target), travel) - flight.pivot_offset
		flight.rotation = angle + (target.rotation - angle) * travel
		if front != back and flip >= 0.5 and flight.texture != back:
			flight.texture = back
		if reflow.is_valid():
			reflow.call(clampf(progress, 0.0, 1.0)))
	target.texture = back
	flight.hide()
	flight.queue_free()
	moving_card = null
	await get_tree().create_timer(MONSTER_SET_RING_DELAY * timing, false).timeout
	await show_monster_set_ring(target)


func show_monster_set_ring(card: TextureRect) -> void:
	var sprite := art_source.bitmap("effect/eff_set_y")
	var original_material := card.material
	var illumination := ShaderMaterial.new()
	illumination.shader = SPELL_ACTIVATION_CARD
	illumination.set_shader_parameter("glow_tint", Vector3(1.0, 0.79, 0.33))
	card.material = illumination
	var ring: TextureRect
	var material := CanvasItemMaterial.new()
	material.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	if sprite != null:
		ring = card_sprite(sprite, center_of(card), card.size.y)
		ring.name = "MonsterSetRing"
		ring.material = material
		summon_ring = ring
	var spark_frames: Array[Texture2D] = []
	for step in range(2):
		var star := art_source.bitmap("effect/eff_star%d_y" % step, Color.BLACK)
		if star != null:
			spark_frames.append(star)
	var sparks: Array[TextureRect] = []
	var short_edge := minf(card.size.x, card.size.y)
	var long_edge := maxf(card.size.x, card.size.y)
	if not spark_frames.is_empty():
		for index in range(MONSTER_SET_SPARKS.size()):
			var spark := card_sprite(spark_frames[0], center_of(card), short_edge * 0.20)
			spark.name = "MonsterSetSpark"
			spark.material = material
			spark.hide()
			sparks.append(spark)
	var duration := MONSTER_SET_RING_TIME * playback_scale
	await play_timeline(duration, func(seconds: float):
		var progress := seconds / duration
		var center := center_of(card)
		var light := smoothstep(0.0, 0.36, progress) * (1.0 - smoothstep(0.58, 1.0, progress))
		illumination.set_shader_parameter("illumination", 0.095 * light)
		if ring != null:
			# The first visible arc reaches the card edges. Most of the growth
			# follows the bright pulse as the ring spreads into the zone.
			var reach := 1.12 + 0.29 * smoothstep(0.0, 0.33, progress)
			reach += 0.93 * smoothstep(0.42, 1.0, progress)
			var diameter := short_edge * reach
			ring.position = center - ring.pivot_offset
			ring.scale = Vector2.ONE * (diameter / ring.size.y)
			ring.rotation = progress * TAU * 0.56
			var fade_in := lerpf(0.15, 0.65, smoothstep(0.0, 0.24, progress))
			ring.modulate.a = fade_in * (1.0 - smoothstep(0.52, 1.0, progress))
		for index in range(sparks.size()):
			var spark := sparks[index]
			var plan: Vector3 = MONSTER_SET_SPARKS[index]
			var age := (progress - plan.z) / 0.52
			spark.visible = age > 0.0 and age < 1.0
			if spark.visible:
				var glint := sin(age * PI)
				var frame := roundi(glint * (spark_frames.size() - 1))
				spark.texture = spark_frames[frame]
				spark.scale = Vector2.ONE * lerpf(0.64, 1.04, glint)
				var offset := Vector2(plan.x * long_edge, (plan.y - 0.15 * age) * short_edge)
				spark.position = center + offset - spark.pivot_offset
				spark.modulate.a = glint * 0.83)
	card.material = original_material
	if ring != null:
		ring.hide()
		ring.queue_free()
	summon_ring = null
	for spark in sparks:
		spark.hide()
		spark.queue_free()


func white_spark_frames() -> Array[Array]:
	var frames: Array[Array] = [[], []]
	for family in range(2):
		for step in range(1, 4):
			var name := "effect/fu_kira_%s%d" % ["a" if family == 0 else "b", step]
			var texture := star_art.bitmap(name, Color.BLACK)
			if texture != null:
				frames[family].append(texture)
	return frames


func show_spell_set(front: Texture2D, back: Texture2D, origin: Vector2, start_size: Vector2,
		field_art: TextureRect, on_departure: Callable) -> void:
	var animation := SpellSetAnimation.new()
	animation.name = "SpellSetAnimation"
	add_child(animation)
	var stars: Array[Texture2D] = [
		star_art.bitmap("effect/eff_star0_b", Color.TRANSPARENT),
		star_art.bitmap("effect/eff_star1_b", Color.TRANSPARENT),
	]
	sfx.play(&"card_move")
	await animation.play(front, back, art_source.bitmap("effect/eff_set_b"), stars,
		origin, center_of(field_art), start_size, field_art, playback_scale,
		DEFAULT_HAND_SPEED / hand_speed, on_departure)
	animation.hide()
	animation.queue_free()


func flip_set_backrow(art: TextureRect, face: Texture2D, clicked_at: int) -> void:
	var rest := art.position
	var normal_scale := art.scale
	var pressed_scale := Vector2(0.94, 0.98)
	var pressed_offset := art.size * Vector2(0.02, 0.008)
	var flip_end := SET_ACTIVATION_PRESS + SET_ACTIVATION_FLIP
	var timing := playback_scale
	var elapsed := (DuelAnimationClock.now_usec() - clicked_at) / 1000000.0 if clicked_at >= 0 else 0.0
	await play_timeline((flip_end + SET_ACTIVATION_RELEASE) * timing, func(seconds: float):
		var time := seconds / timing
		var compression := smoothstep(SET_ACTIVATION_PRESS_DELAY, SET_ACTIVATION_PRESS, time) * (1.0 - smoothstep(flip_end,
			flip_end + SET_ACTIVATION_RELEASE, time))
		var flip := clampf((time - SET_ACTIVATION_PRESS) / SET_ACTIVATION_FLIP, 0.0, 1.0)
		var width := absf(cos(PI * flip))
		art.position = rest + pressed_offset * compression
		art.scale = normal_scale * Vector2.ONE.lerp(pressed_scale, compression) * Vector2(maxf(width, 0.01), 1.0)
		art.visible = width > 0.19
		if flip >= 0.5 and art.texture != face:
			art.texture = face
			sfx.play(&"card_open")
	, minf(elapsed, SET_ACTIVATION_PRESS * timing))


func change_field(board: TextureRect, next_field: Texture2D, title: Texture2D) -> void:
	var timing := playback_scale
	if board.texture != next_field:
		sfx.play(&"scene_change")
		if board.texture != null and next_field != null:
			var mosaic := ShaderMaterial.new()
			mosaic.shader = FIELD_TILES
			mosaic.set_shader_parameter("next_field", next_field)
			board.material = mosaic
			await play_timeline(FIELD_MOSAIC_FRAMES * FIELD_VIDEO_FRAME * timing, func(seconds: float):
				var frame := floori(seconds / (FIELD_VIDEO_FRAME * timing))
				var mask := int(FIELD_TILE_MASKS[frame >> 1]) if frame < FIELD_MOSAIC_FRAMES else 1048575
				mosaic.set_shader_parameter("next_tiles", mask))
			board.material = null
		board.texture = next_field
	if title == null:
		return
	await get_tree().create_timer(FIELD_VIDEO_FRAME * timing, false).timeout
	var sprite_scale := minf(board.size.x / 570.0, board.size.y / 600.0)
	var center := point_on(board, board.size * Vector2(295.0 / 570.0, 0.5))
	var banner := card_sprite(title, center, title.get_height() * sprite_scale)
	var grow := 7 * FIELD_VIDEO_FRAME
	var hold := 17 * FIELD_VIDEO_FRAME
	var collapse := 7 * FIELD_VIDEO_FRAME
	await play_timeline((grow + hold + collapse) * timing, func(seconds: float):
		var time := seconds / timing
		var opening := smoothstep(0.0, grow, time)
		var closing := smoothstep(grow + hold, grow + hold + collapse, time)
		banner.scale = Vector2(lerpf(0.68, 1.0, opening) + 0.32 * closing,
			lerpf(0.035, 1.0, opening) * lerpf(1.0, 0.035, closing))
		banner.modulate.a = opening * (1.0 - closing))
	banner.hide()
	banner.queue_free()


func show_card_activation(art: TextureRect, hold := SPELL_FIELD_HOLD, monster := false,
		flash_time := SPELL_FLASH_TIME, resolve_delay := SPELL_RESOLVE_DELAY, battle_flip := false,
		backrow := false, immediate := false) -> void:
	if hold > 0.0 or (not battle_flip and not immediate):
		await get_tree().create_timer(hold * playback_scale, false).timeout
	var original_material := art.material
	var illumination := ShaderMaterial.new()
	illumination.shader = SPELL_ACTIVATION_CARD
	var card_light := SPELL_FLASH_CARD_LIGHT
	var peak_scale := SPELL_FLASH_PEAK_SCALE
	if battle_flip:
		card_light = 0.55
		peak_scale *= 1.12
		illumination.set_shader_parameter("glow_tint", Vector3(1.0, 0.96, 0.81))
	art.material = illumination
	var flashes: Array[TextureRect] = []
	var glow := CanvasItemMaterial.new()
	glow.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	var center := center_of(art)
	var color := "y" if monster else "b"
	var source := art_source if monster else star_art
	for layer in ["sita", "ue"]:
		var file := "kouka_%s_%s" % [layer, color]
		var sprite := source.bitmap("effect/" + file, Color.TRANSPARENT)
		if sprite == null:
			continue
		if backrow:
			var softened: Texture2D = softened_backrow_rays.get(file)
			if softened == null:
				var bitmap := sprite.get_image()
				var dimensions := Vector2i(Vector2(bitmap.get_size()) * 0.67)
				bitmap.resize(dimensions.x, dimensions.y, Image.INTERPOLATE_BILINEAR)
				softened = ImageTexture.create_from_image(bitmap)
				softened_backrow_rays[file] = softened
			sprite = softened
		var flash := card_sprite(sprite, center, art.size.y * peak_scale)
		flash.name = file
		flash.material = glow
		if backrow:
			flash.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		if battle_flip and layer == "ue":
			flash.modulate.a = 0.87
		flashes.append(flash)
	sfx.play(&"magic_active")
	var duration := flash_time * playback_scale
	await play_timeline(duration, func(seconds: float):
		var progress := seconds / duration
		var pulse := sin(PI * progress)
		var scale_at_time := Vector2.ONE * maxf(0.01, pulse)
		illumination.set_shader_parameter("illumination", card_light * pow(maxf(0.0, pulse), 0.6))
		for index in range(flashes.size()):
			flashes[index].rotation = TAU * progress + index * SPELL_FLASH_LAYER_ANGLE
			flashes[index].scale = scale_at_time
			if backrow:
				flashes[index].modulate.a = BACKROW_RAY_OPACITY * smoothstep(0.0, 0.55, pulse))
	for flash in flashes:
		flash.hide()
		flash.queue_free()
	if is_instance_valid(art):
		art.material = original_material
	await get_tree().create_timer(resolve_delay * playback_scale, false).timeout


func send_backrow_to_grave(source: TextureRect, grave: TextureRect, face: Texture2D) -> TextureRect:
	var starting_texture := source.texture if source.texture != null else face
	source.texture = null
	if starting_texture == null:
		return null
	var flight := card_sprite(starting_texture, center_of(source), source.size.y)
	flight.name = "BackrowGraveFlight"
	flight.size = source.size
	flight.pivot_offset = flight.size * 0.5
	moving_card = flight
	sfx.play(&"card_move")
	var duration := SPELL_GRAVE_TRAVEL * playback_scale
	await play_timeline(duration, func(seconds: float):
		var progress := seconds / duration
		var travel := sin(progress * PI * 0.5)
		var width := flight_flip_width(flight, face, progress) if face != starting_texture else 1.0
		flight.visible = width >= 0.20
		flight.position = center_of(source).lerp(center_of(grave), travel) - flight.pivot_offset
		flight.rotation = lerp_angle(source.rotation, grave.rotation, travel)
		flight.scale = source.size.lerp(grave.size, travel) / flight.size * Vector2(width, 1.0))
	moving_card = null
	return flight


static func is_target_flash_lit(seconds: float, beat: float) -> bool:
	return seconds >= 0.0 and seconds < EFFECT_TARGET_FLASH_BEATS * beat and int(seconds / beat) % 2 == 1


func confirm_effect_targets(art: Array[CanvasItem], elapsed := 0.0, hand_selection := false,
		outlined: Array[CanvasItem] = [], flash_cycles := 0) -> void:
	if art.is_empty():
		return
	pulsing_targets = art.duplicate()
	var beat := (2.0 / 30.0 if hand_selection else EFFECT_TARGET_BEAT) * playback_scale
	var beats := flash_cycles * 2 if flash_cycles > 0 else EFFECT_TARGET_FLASH_BEATS
	await play_timeline(beats * beat, func(seconds: float):
		var lit := (seconds < beats * beat and int(seconds / beat) % 2 == 0) if flash_cycles > 0 else is_target_flash_lit(seconds, beat)
		for target in art:
			if is_instance_valid(target):
				target.self_modulate = EFFECT_TARGET_FLASH_COLOR if lit else Color.WHITE
				if hand_selection or outlined.has(target):
					var corners := target.get_node_or_null("OwnerHoverCorners") as Control
					if corners != null:
						corners.visible = lit
	, minf(elapsed, beat * 0.75))
	pulsing_targets.clear()


func show_random_hand_selection(cards: Array[TextureRect], picked: Array[TextureRect], seat: int,
		_hold_for_discard := false) -> void:
	if picked.is_empty() or cards.is_empty():
		return
	var resting: Array[Dictionary] = []
	for card in cards:
		var visual := card.get_parent() as Control
		while visual != null and visual.name != "HandVisual":
			visual = visual.get_parent() as Control
		if visual == null:
			return
		var tile := visual.get_parent() as Control
		if visual.has_meta("HoverTween"):
			var hover := visual.get_meta("HoverTween") as Tween
			if hover != null and hover.is_valid():
				hover.kill()
		var travel := maxf(0.0, tile.size.y - visual.size.y)
		var home := travel if seat == 0 else 0.0
		var corners := card.get_node_or_null("OwnerHoverCorners") as Control
		resting.append({"visual": visual, "home": home, "travel": travel,
			"corners": corners, "outlined": corners != null and corners.visible,
			"tint": visual.modulate, "art_tint": card.self_modulate})
	var timing := playback_scale
	var scan_end := RANDOM_HAND_STEPS * RANDOM_HAND_STEP
	var total := scan_end + RANDOM_HAND_RISE + RANDOM_HAND_SETTLE
	# Match the regular hand hover tween: quadratic ease-out over 160 ms.
	# Compute each card's most recent hover interval so returning cards
	# continue sliding down while the next card begins lifting.
	const HOVER_DURATION := 0.16
	const HOVER_TINT := Color(1.12, 1.14, 1.17)
	await play_timeline(total * timing, func(seconds: float):
		var age := seconds / timing
		var scanning := age < scan_end
		var step := mini(floori(age / RANDOM_HAND_STEP), RANDOM_HAND_STEPS - 1)
		var chosen := step % cards.size()
		var flash_age := age - scan_end
		var flash := not scanning and floori(flash_age / (2 * FIELD_VIDEO_FRAME)) % 2 == 0
		for index in range(cards.size()):
			var entry := resting[index]
			var visual: Control = entry.visual
			var last_step := step - posmod(step - index, cards.size())
			var lift := 0.0
			if last_step >= 0:
				var since_start := age - last_step * RANDOM_HAND_STEP
				var active_duration := minf(since_start, RANDOM_HAND_STEP)
				var up := 1.0 - pow(1.0 - clampf(active_duration / HOVER_DURATION, 0.0, 1.0), 2.0)
				var down := clampf((since_start - RANDOM_HAND_STEP) / HOVER_DURATION, 0.0, 1.0)
				lift = up * pow(1.0 - down, 2.0)
			# The final selection flashes at the resting hand position.
			if not scanning and picked.has(cards[index]):
				lift = 0.0
			var highlighted := index == chosen if scanning else picked.has(cards[index]) and flash
			visual.position.y = float(entry.home) + float(entry.travel) * lift * (1.0 if seat == 1 else -1.0)
			visual.z_index = 1 if highlighted and scanning else 0
			visual.modulate = HOVER_TINT if highlighted else Color.WHITE
			cards[index].self_modulate = Color(1.32, 1.32, 1.32) if highlighted and not scanning else Color.WHITE
			if entry.corners != null:
				entry.corners.visible = highlighted)
	for index in range(cards.size()):
		var entry := resting[index]
		var visual: Control = entry.visual
		visual.position.y = float(entry.home)
		visual.z_index = 0
		visual.modulate = Color.WHITE
		cards[index].self_modulate = Color.WHITE
		if entry.corners != null:
			entry.corners.visible = false


func show_equip(source: TextureRect, target: TextureRect, portrait_angle: float,
		after_revival := false, immediate := false) -> void:
	if source.texture == null:
		return
	if not immediate:
		var delay := REVIVAL_EQUIP_DELAY if after_revival else EQUIP_DELAY
		await get_tree().create_timer(delay * playback_scale, false).timeout
	var origin := center_of(source)
	var destination := center_of(target)
	var copy := card_sprite(source.texture, origin, source.size.y, source.size.x)
	copy.name = "EquipCard"
	copy.rotation = source.rotation
	copy.modulate.a = 0.40
	var flight_end := EQUIP_GROW + EQUIP_TRAVEL
	await play_timeline((flight_end + EQUIP_CONTACT) * playback_scale, func(seconds: float):
		var time := seconds / playback_scale
		var growth := clampf(time / EQUIP_GROW, 0.0, 1.0)
		var travel := clampf((time - EQUIP_GROW) / EQUIP_TRAVEL, 0.0, 1.0)
		copy.position = origin.lerp(destination, travel) - copy.pivot_offset
		var grown := lerpf(1.0, 1.65, growth)
		copy.scale = (Vector2.ONE * grown).lerp(target.size / copy.size, travel)
		copy.rotation = lerp_angle(source.rotation, portrait_angle, travel)
		copy.modulate.a = lerpf(0.40, 0.30, travel))
	copy.hide()
	copy.queue_free()
	sfx.play(&"equip")


func show_equip_halos(cards: Array[TextureRect]) -> void:
	var entries: Array = []
	for card in cards:
		entries.append({"art": card, "kind": "equip"})
	show_relationship_halos(entries)


func show_relationship_halos(entries: Array) -> void:
	hide_equip_halos()
	var bands := art_source.bitmap("effect/loop_blue", Color.TRANSPARENT)
	if entries.is_empty() or bands == null:
		return
	var material := ShaderMaterial.new()
	material.shader = EQUIP_HALO
	material.set_shader_parameter("bands", bands)
	material.set_shader_parameter("age", 0.0)
	material.set_shader_parameter("opacity", 0.0)
	var seen := {}
	for entry in entries:
		var card: TextureRect = entry.art
		var kind := str(entry.kind)
		var key := "%s:%s" % [card.get_instance_id(), kind]
		if seen.has(key):
			continue
		seen[key] = true
		var mask := art_source.bitmap("effect/ico_" + kind, Color.TRANSPARENT)
		if mask == null:
			continue
		var halo := TextureRect.new()
		halo.name = "RelationshipHoverHalo"
		halo.texture = mask
		halo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		halo.mouse_filter = Control.MOUSE_FILTER_IGNORE
		halo.material = material
		halo.flip_v = cos(card.rotation) < 0.0
		card.add_child(halo)
		var half_height := 0.5 * card.size.aspect()
		halo.anchor_right = 1.0
		halo.anchor_top = 0.5 - half_height
		halo.anchor_bottom = 0.5 + half_height
		halo.offset_top = 0.0
		halo.offset_right = 0.0
		halo.offset_bottom = 0.0
		equip_halos.append(halo)
	if equip_halos.is_empty():
		return
	equip_halo_tween = create_tween().set_loops()
	equip_halo_tween.tween_method(func(age: float):
		var envelope := minf(age, EQUIP_HALO_PERIOD - age) / EQUIP_HALO_FADE
		material.set_shader_parameter("age", age)
		material.set_shader_parameter("opacity", minf(1.0, envelope) * 0.88)
	, 0.0, EQUIP_HALO_PERIOD, EQUIP_HALO_PERIOD * playback_scale)


func hide_equip_halos() -> void:
	if equip_halo_tween != null:
		equip_halo_tween.kill()
		equip_halo_tween = null
	for halo in equip_halos:
		if is_instance_valid(halo):
			halo.hide()
			halo.queue_free()
	equip_halos.clear()


func stat_steps(from: int, to: int) -> Array[int]:
	var values: Array[int] = [from]
	while values.back() != to:
		var remaining: int = to - values.back()
		var step := ceili(absi(remaining) / 8.0)
		values.append(values.back() + (step if remaining > 0 else -step))
	return values


func show_stat_changes(changes: Array[Dictionary]) -> void:
	var steps := 0
	for change in changes:
		# A change to original (base) ATK/DEF is immediate, independently for
		# each stat. Only ordinary current-stat modifiers get ticks and arrows.
		change["attack_steps"] = [int(change.card.attack)] if int(change.old_base_attack) != int(change.card.base_attack) else stat_steps(change.old_attack, int(change.card.attack))
		change["defense_steps"] = [int(change.card.defense)] if int(change.old_base_defense) != int(change.card.base_defense) else stat_steps(change.old_defense, int(change.card.defense))
		change["steps"] = maxi(change.attack_steps.size(), change.defense_steps.size()) - 1
		steps = maxi(steps, change.steps)
		var arrows: Array[Dictionary] = []
		for stat in ["attack", "defense"]:
			var values: Array = change[stat + "_steps"]
			if values.size() < 2:
				continue
			var direction := "ue" if values.back() > values[0] else "sita"
			var first := art_source.bitmap("card/yaji_" + direction + "2")
			var second := art_source.bitmap("card/yaji_" + direction + "1")
			if first == null or second == null:
				continue
			var arrow := card_sprite(first, Vector2.ZERO, 16.0)
			arrow.name = "StatChangeArrow"
			arrow.hide()
			arrows.append({"node": arrow, "stat": stat, "frames": [first, second],
				"finish_tick": values.size() - 1})
		change["arrows"] = arrows
		change["display"] = change.card.duplicate()
		change.display.attack = change.attack_steps[0]
		change.display.defense = change.defense_steps[0]
		for stat in ["attack", "defense"]:
			var values: Array = change[stat + "_steps"]
			var base := int(change.card["base_" + stat])
			# Paint the destination modifier color at the very first frame.
			# Returning to base uses the live value until it reaches base.
			if values.size() > 1 and int(values.back()) != base:
				change.display[stat + "_palette_override"] = DuelStats.stat_palette(int(values.back()), base, int(change.card["original_" + stat]))
		change["last_tick"] = -1
		var resolve: Callable = change.resolve_caption
		var caption: DuelStats = resolve.call() if resolve.is_valid() else null
		if is_instance_valid(caption):
			caption.set_stats(change.display, caption.stance, true)
	if steps == 0:
		return
	var tick_duration := STAT_TICK * playback_scale
	await play_timeline(steps * tick_duration, func(seconds: float):
		var tick := mini(int(seconds / tick_duration + 0.00001), steps)
		var time := seconds / playback_scale
		var frame := int(time / 0.130) % 2
		var lifted := fmod(time, 0.130) >= 0.080
		for change in changes:
			# The old board can have been freed while the player makes another move.
			# Re-resolve the current caption every frame; no stale Node references.
			var resolve: Callable = change.resolve_caption
			var caption: DuelStats = resolve.call() if resolve.is_valid() else null
			var current := mini(tick, int(change.steps))
			var changed: bool = current != change.last_tick
			if changed:
				change["last_tick"] = current
				change.display.attack = change.attack_steps[mini(current, change.attack_steps.size() - 1)]
				change.display.defense = change.defense_steps[mini(current, change.defense_steps.size() - 1)]
			if is_instance_valid(caption) and (changed or caption.attack.to_int() != int(change.display.attack) or caption.defense.to_int() != int(change.display.defense)):
				caption.set_stats(change.display, caption.stance, true)
			for arrow in change.arrows:
				if not is_instance_valid(arrow.node):
					continue
				arrow.node.visible = is_instance_valid(caption) and caption.modulate.a > 0.0 and tick <= int(arrow.finish_tick)
				if arrow.node.visible:
					var y := -7.0 if change.seat == 0 else caption.size.y + 7.0
					var point := point_on(caption, Vector2(caption.size.x * (0.24 if arrow.stat == "attack" else 0.76), y))
					arrow.node.texture = arrow.frames[frame]
					arrow.node.position = point - arrow.node.pivot_offset + Vector2(0, -5.0 if lifted else 0.0))
	await DuelAnimationClock.next_frame(get_tree())
	for change in changes:
		for arrow in change.arrows:
			if is_instance_valid(arrow.node):
				arrow.node.hide()
				arrow.node.queue_free()


func flash_at(point: Vector2) -> void:
	if impact_tween != null and impact_tween.is_running():
		impact_tween.kill()
	impact_point = point
	set_impact_progress(0.0)
	impact_tween = create_tween()
	impact_tween.tween_method(set_impact_progress, 0.0, 1.0, 0.31 * playback_scale)


func set_impact_progress(progress: float) -> void:
	impact_progress = progress
	queue_redraw()


func _draw() -> void:
	if impact_progress < 1.0:
		var fade := 1.0 - impact_progress
		draw_circle(impact_point, lerpf(15.0, 38.0, impact_progress), Color(GOLD, fade * 0.23), true, -1.0, true)
		draw_arc(impact_point, lerpf(12.0, 56.0, impact_progress), 0.0, TAU, 48,
			Color(GOLD, fade * 0.86), 2.5, true)
		for index in range(10):
			var radial := Vector2.from_angle(float(index) * TAU / 10.0 + 0.19)
			var radius := lerpf(9.0, 51.0, impact_progress)
			draw_line(impact_point + radial * radius, impact_point + radial *
				(radius + (22.0 if index % 2 == 0 else 13.0) * fade), Color(IVORY, fade), 2.6, true)
	if destruction_progress < 1.0:
		draw_destruction()


func draw_destruction() -> void:
	var progress := destruction_progress
	if battle_explosion_scale > 0.0:
		draw_battle_explosion(progress * (battle_flash_time + BATTLE_CLOUD_TIME))
		return
	var plume := clampf((progress - 0.18) / 0.82, 0.0, 1.0)
	var opacity := smoothstep(0.0, 0.23, plume) * (1.0 - smoothstep(0.53, 1.0, plume))
	if opacity > 0.0:
		for index in range(9):
			var angle := index * TAU / 9.0 + sin(index * 3.1) * 0.33
			var spread := (13.0 + (index % 4) * 5.0) * (0.55 + plume)
			var offset := Vector2.from_angle(angle) * spread - Vector2(0, plume * 10.0)
			var radius := (20.0 + (index % 3) * 4.0) * (0.8 + plume * 0.6)
			var bounds := Rect2(destruction_point + offset - Vector2.ONE * radius, Vector2.ONE * radius * 2.0)
			var flame := Color(1.0, lerpf(1.0, 0.47, plume), lerpf(0.98, 0.46, plume), opacity)
			draw_texture_rect(fire_glow, bounds, false, flame)
	var white_flash := smoothstep(0.0, 0.07, progress) * (1.0 - smoothstep(0.18, 0.48, progress))
	if white_flash > 0.0:
		var rays := PackedVector2Array()
		for index in range(16):
			var length := 8.0 if index % 2 else 27.0 + (index % 3) * 8.0
			rays.append(destruction_point + Vector2.from_angle(index * TAU / 16.0 + 0.22) * length)
		draw_circle(destruction_point, 17.0, Color("#fff7c0", 0.48 * white_flash), true, -1.0, true)
		draw_colored_polygon(rays, Color("#fff9e6", white_flash))


func draw_battle_explosion(age: float) -> void:
	var cloud_start := battle_flash_time
	var core_end := cloud_start + 2.0 * FIELD_VIDEO_FRAME
	var progress := clampf(age / battle_flash_time, 0.0, 1.0)
	var yellow := smoothstep(0.14, 0.97, progress)
	# The yellow disc remains behind the first cloud frame; the white
	# rays vanish exactly when that cloud appears.
	if age < core_end and yellow > 0.0:
		var core := battle_explosion[1]
		var extent := core.get_size() * battle_explosion_scale * lerpf(0.15, 1.10, yellow)
		var opacity := yellow * 0.94 * (1.0 - smoothstep(cloud_start, core_end, age))
		draw_texture_rect(core, Rect2(destruction_point - extent * 0.5, extent), false,
			Color(1.0, 1.0, 1.0, opacity))
	if age < cloud_start:
		var rays := battle_explosion[0]
		var ray_scale := battle_explosion_scale * lerpf(0.72, 1.10, progress)
		draw_set_transform(destruction_point, lerpf(-0.20, 0.28, progress), Vector2.ONE * ray_scale)
		draw_texture(rays, -rays.get_size() * 0.5, Color(1.0, 1.0, 1.0, 0.86))
		draw_set_transform(Vector2.ZERO)
		return
	var cloud_age := age - cloud_start
	var frame := 2
	for frame_end in BATTLE_CLOUD_FRAME_ENDS:
		if cloud_age < frame_end:
			break
		frame += 1
	var cloud := battle_explosion[frame]
	var extent := cloud.get_size() * battle_explosion_scale
	var opacity := 1.0 - smoothstep(0.267, BATTLE_CLOUD_TIME, cloud_age)
	draw_texture_rect(cloud, Rect2(destruction_point - extent * 0.5, extent), false, Color(1.0, 1.0, 1.0, opacity))


func make_damage_popup(value: String, gain: bool, anchor: Vector2) -> DuelPopup:
	var popup := DuelPopup.new()
	popup.glyphs = art_source.bitmap("font/damage01" if gain else "font/damage00")
	popup.ink = Color("#a9e6ff") if gain else Color("#ffb39b")
	popup.mouse_filter = Control.MOUSE_FILTER_IGNORE
	popup.text = value
	popup.add_theme_color_override("font_color", Color.TRANSPARENT)
	add_child(popup)
	damage_text = popup
	popup.size = Vector2(maxf(180.0, popup.text.length() * DuelPopup.CELL.x * DuelPopup.SCALE), 64)
	popup.position = anchor - popup.size * 0.5
	return popup


func animate_damage_digits(popup: DuelPopup, hold: float) -> void:
	var entrance_duration := DuelPopup.ENTRANCE_DURATION
	await play_timeline((entrance_duration + hold) * playback_scale, func(seconds: float):
		var age := minf(entrance_duration, seconds / playback_scale)
		if age != popup.entrance_time:
			popup.set_entrance_time(age))


func show_pending_damage(seat: int, amount: int, anchor: Vector2, on_appearance := Callable()) -> void:
	var popup := make_damage_popup("-" + str(amount), false, anchor)
	pending_damage[seat] = popup
	if on_appearance.is_valid():
		on_appearance.call()
	else:
		sfx.play(&"damage")
	await animate_damage_digits(popup, DAMAGE_DECISION_PAUSE)


func discard_pending_damage(seat: int) -> void:
	var popup: DuelPopup = pending_damage.get(seat)
	pending_damage.erase(seat)
	if is_instance_valid(popup):
		popup.hide()
		popup.queue_free()
		if damage_text == popup:
			damage_text = null


func show_damage(amount: int, from_lp: int, to_lp: int, meter: Label, anchor: Vector2,
		on_appearance := Callable(), hold := DAMAGE_HOLD, preview_seat := -1) -> void:
	var gain := to_lp > from_lp
	var sign := "+" if gain else "-"
	var popup: DuelPopup = pending_damage.get(preview_seat)
	var already_visible := is_instance_valid(popup)
	if already_visible:
		pending_damage.erase(preview_seat)
		popup.position = anchor - popup.size * 0.5
		popup.text = sign + str(amount)
		popup.queue_redraw()
	else:
		if gain or not on_appearance.is_valid():
			sfx.play(&"life_up" if gain else &"damage")
		popup = make_damage_popup(sign + str(amount), gain, anchor)
	if on_appearance.is_valid():
		on_appearance.call()
	if not already_visible:
		await animate_damage_digits(popup, hold)

	var remaining := amount
	var final_step := LP_FINAL_STEP if amount % LP_STEP == 50 else LP_STEP
	var countdown: Array[int] = []
	while remaining > final_step:
		remaining -= LP_STEP if remaining > LP_STEP else final_step
		countdown.append(remaining)
	if not countdown.is_empty():
		var tick_duration := LP_TICK * playback_scale
		var duration := countdown.size() * tick_duration
		var last_tick := [-1]
		var terminal_step_needs_frame := [false]
		await play_timeline(duration, func(seconds: float):
			var tick := mini(int(seconds / tick_duration), countdown.size() - 1)
			if tick == last_tick[0]:
				return
			last_tick[0] = tick
			terminal_step_needs_frame[0] = seconds >= duration
			var shown := countdown[tick]
			popup.text = sign + str(shown)
			popup.queue_redraw()
			var applied := amount - shown
			var lp := mini(from_lp + applied, to_lp) if gain else maxi(from_lp - applied, to_lp)
			update_meter(lp, meter))
		if terminal_step_needs_frame[0]:
			await DuelAnimationClock.next_frame(get_tree())
	popup.hide()
	popup.queue_free()
	if damage_text == popup:
		damage_text = null
	update_meter(to_lp, meter)


func update_meter(value: int, meter: Label) -> void:
	if is_instance_valid(meter):
		meter.text = "%d LP" % value
		meter.queue_redraw()


func turn_card(art: TextureRect, face: Texture2D, angle: float, duration := 0.290, on_reveal := Callable(),
		flip_duration := 0.290, face_up := true, hide_edge := false) -> void:
	if art == null:
		return
	turning_card = art
	var flipping := face != null and art.texture != face
	if not flipping or not face_up:
		sfx.play(&"card_move")
	art.z_index = 1
	var tween := create_tween().set_parallel(true)
	tween.tween_property(art, "rotation", angle, duration * playback_scale).set_trans(Tween.TRANS_SINE)
	if flipping:
		var half_turn := flip_duration * (0.13 / 0.29) * playback_scale
		var set_width := func(width: float):
			art.scale.x = width
			if hide_edge:
				art.visible = width >= 0.18
		tween.tween_method(set_width, art.scale.x, 0.045, half_turn)
		tween.tween_callback(func():
			art.texture = face
			if face_up:
				sfx.play(&"card_open")
			if on_reveal.is_valid():
				on_reveal.call()
		).set_delay(half_turn)
		tween.tween_method(set_width, 0.045, 1.0, flip_duration * playback_scale - half_turn).set_delay(half_turn)
	await tween.finished
	art.z_index = 0
	turning_card = null


func banish_card(source: Texture2D, face: Texture2D, origin: Vector2, destination: Vector2,
		start_size: Vector2, height: float, start_angle: float, landing_angle: float,
		leave: Callable, slide_hand: Callable, publish_count: Callable,
		on_reveal := Callable(), targeted := false, flash_button := Callable(), reveal_face := true) -> void:
	if source == null:
		leave.call()
		if slide_hand.is_valid():
			slide_hand.call(1.0)
		publish_count.call()
		return
	var card := card_sprite(source, origin, start_size.y, start_size.x)
	card.name = "BanishFlight"
	card.rotation = start_angle
	if targeted:
		await get_tree().create_timer(BANISH_TARGET_PAUSE * playback_scale, false).timeout
	var flip_in_flight := face != null and face != source and not targeted
	if face != null and face != source and targeted:
		await turn_card(card, face, start_angle, BANISH_REVEAL, Callable(), BANISH_REVEAL, reveal_face)
		if on_reveal.is_valid():
			on_reveal.call()
			await get_tree().create_timer(BANISH_REVEAL_HOLD * playback_scale, false).timeout
	leave.call()
	var end_size := start_size * (height / start_size.y)
	var duration := BANISH_TRAVEL * playback_scale
	moving_card = card
	sfx.play(&"card_move")
	await play_timeline(duration, func(seconds: float):
		var progress := seconds / duration
		var width := 1.0
		if flip_in_flight:
			if reveal_face and progress >= 0.5 and card.texture != face:
				sfx.play(&"card_open")
			width = flight_flip_width(card, face, progress)
		card.visible = width >= 0.20
		card.scale = Vector2.ONE.lerp(end_size / start_size, progress) * Vector2(width, 1.0)
		card.position = origin.lerp(destination, progress) - card.pivot_offset
		card.rotation = lerp_angle(start_angle, landing_angle, progress)
		if slide_hand.is_valid():
			slide_hand.call(progress))
	moving_card = null
	sfx.play(&"ignore")
	await banish_transport(card, destination, height, flash_button, false, publish_count)


func banish_transport(card: TextureRect, center: Vector2, height: float, flash_button: Callable,
		reverse := false, on_vanish := Callable()) -> void:
	var scale := height / 80.0
	var beam_art := art_source.bitmap("effect/jyoga_hikatate", Color.TRANSPARENT)
	var white_art := art_source.bitmap("effect/jyoga_hikacard", Color.TRANSPARENT)
	var patterns: Array[Texture2D] = []
	for index in range(1, 7):
		var particle := art_source.bitmap("effect/jyoga_ryusi%d" % index, Color("#01ff00"))
		if particle != null:
			patterns.append(particle)
	var beams: Array[TextureRect] = []
	if beam_art != null:
		for offset in [-17.0, 0.0, 17.0]:
			var beam := card_sprite(beam_art, center + Vector2(offset * scale, 0), 144.0 * scale)
			beam.name = "BanishBeam"
			beam.modulate.a = 0.0
			beams.append(beam)
	var white := card_sprite(white_art, center, height) if white_art != null else null
	var particles := card_sprite(patterns[0], center, 72.0 * scale) if not patterns.is_empty() else null
	if white != null:
		white.name = "BanishSilhouette"
		white.modulate.a = 0.0
	if particles != null:
		particles.name = "BanishParticles"
		particles.modulate.a = 0.0
	var timing := playback_scale
	var published := [false]
	await play_timeline(BANISH_END * timing, func(seconds: float):
		var age := BANISH_END - seconds / timing if reverse else seconds / timing
		var bloom := smoothstep(0.025, BANISH_WHITE_AT, age)
		var fade := 1.0 - smoothstep(BANISH_FADE_AT, BANISH_END, age)
		var beam_strength := lerpf(0.12, 0.73, smoothstep(0.0, BANISH_BEAM_BUILD, age))
		for beam in beams:
			beam.modulate.a = beam_strength * (1.0 - smoothstep(BANISH_BEAM_BUILD, BANISH_FADE_AT, age))
		# The artwork disappears at peak white so it cannot show through the fade.
		card.modulate.a = (1.0 - bloom if white == null else 1.0) * fade
		card.visible = age < BANISH_WHITE_AT
		if white != null:
			white.modulate.a = bloom * fade
		if particles != null:
			var start := BANISH_FADE_AT + 0.025
			particles.texture = patterns[clampi(floori((age - start) / BANISH_PARTICLE_FRAME), 0, patterns.size() - 1)]
			particles.modulate.a = smoothstep(start, start + BANISH_PARTICLE_FRAME, age) * fade * 0.40
		if not reverse and age >= BANISH_FADE_AT and not published[0]:
			published[0] = true
			if on_vanish.is_valid():
				on_vanish.call()
		if flash_button.is_valid() and age >= BANISH_FADE_AT:
			flash_button.call(age < BANISH_FADE_AT + 2.0 * FIELD_VIDEO_FRAME))
	if not published[0] and on_vanish.is_valid():
		on_vanish.call()
	if flash_button.is_valid():
		flash_button.call(false)
	for sprite in beams + [white, particles, card]:
		if sprite != null:
			sprite.hide()
			sprite.queue_free()


func show_defense_sweep(center: Vector2, card_size: Vector2) -> void:
	var texture := art_source.bitmap("effect/dmg_ref", Color.TRANSPARENT)
	if texture == null:
		await get_tree().create_timer(DEFENSE_SWEEP_DURATION * playback_scale, false).timeout
		return
	var clip := Control.new()
	clip.name = "DefenseSweep"
	clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip.clip_contents = true
	clip.size = card_size
	clip.position = center - card_size * 0.5
	add_child(clip)
	var stripe := card_sprite(texture, Vector2.ZERO, card_size.y, card_size.x * 1.08)
	stripe.reparent(clip, false)
	var glow := ShaderMaterial.new()
	glow.shader = preload("res://defense_sweep.gdshader")
	stripe.material = glow
	var duration := DEFENSE_SWEEP_DURATION * playback_scale
	await play_timeline(duration, func(seconds: float):
		var ray_center := clip.size.x * lerpf(1.32, -0.32, seconds / duration)
		stripe.position = Vector2(ray_center - stripe.size.x * 0.5, 0))
	clip.hide()
	clip.queue_free()


func shake_battle_card(art: Control, shake_time: float) -> void:
	if art == null:
		return
	var at_rest := art.position
	shaking_card = art
	var timing := playback_scale
	var amplitude := maxf(art.size.x, art.size.y) * 0.105
	await play_timeline(shake_time * timing, func(seconds: float):
		var tick := int(seconds / (BATTLE_SHAKE_TICK * timing))
		var remaining := maxf(0.0, 1.0 - tick * BATTLE_SHAKE_TICK / shake_time)
		art.position = at_rest + Vector2(amplitude * remaining * (-1.0 if tick % 2 else 1.0), 0.0)
		if is_zero_approx(seconds):
			sfx.play(&"damage"))
	art.position = at_rest
	shaking_card = null


# Field swords and stats are one presentation unit. Removing the marker here
# keeps the timing identical for battle, shatter, tribute and zone movement.
func hide_monster_stats(caption: Control, transparent := false) -> void:
	if not is_instance_valid(caption):
		return
	if transparent:
		caption.modulate.a = 0.0
	else:
		caption.hide()
	var ancestor := caption.get_parent()
	while ancestor != null:
		var marker := ancestor.get_node_or_null("AttackSword") as Control
		if marker != null:
			marker.hide()
			marker.set_process(false)
			break
		ancestor = ancestor.get_parent()


func react_to_face_up_damage(art: Control, caption: Control) -> void:
	await shake_battle_card(art, FACE_UP_DAMAGE_SHAKE)
	await get_tree().create_timer((FACE_UP_DAMAGE_STATS_AT - FACE_UP_DAMAGE_SHAKE) * playback_scale, false).timeout
	if caption != null:
		hide_monster_stats(caption, true)


func destroy_card(origin: Vector2, art: Control, caption: Control, battle: bool, reacted_to_damage: bool,
		show_in_grave: Callable, after_flip_effect := false) -> void:
	if battle:
		if not reacted_to_damage and not after_flip_effect:
			await shake_battle_card(art, BATTLE_SHAKE_TIME)
			await get_tree().create_timer(BATTLE_STATS_HOLD * playback_scale, false).timeout
			if caption != null:
				hide_monster_stats(caption, true)
			await get_tree().create_timer(BATTLE_FLASH_DELAY * playback_scale, false).timeout
		elif caption != null:
			hide_monster_stats(caption, true)
		if not battle_explosion.is_empty():
			await play_battle_explosion(origin, art, FACE_UP_DAMAGE_FLASH_TIME if reacted_to_damage else BATTLE_FLASH_TIME,
				show_in_grave)
			return
	destruction_point = origin
	destruction_progress = 0.0
	queue_redraw()
	sfx.play(&"card_attacked_brake" if battle else &"card_normal_brake")
	var burst := create_tween().set_parallel(true)
	burst.tween_method(func(value: float):
		destruction_progress = value
		queue_redraw()
	, 0.0, 1.0, 0.53 * playback_scale)
	burst.tween_callback(func():
		if art != null:
			art.hide()
		if caption != null:
			hide_monster_stats(caption)
		show_in_grave.call()
	).set_delay(0.24 * playback_scale)
	await burst.finished


func shatter_cards(targets: Array[Dictionary], send_spell: Callable, on_burn := Callable()) -> void:
	var shine := art_source.bitmap("effect/shine", Color.TRANSPARENT)
	var shards: Array[Node2D] = []
	shards.resize(targets.size())
	var burst_time := EFFECT_SHATTER_TIME / EFFECT_SHATTER_SPEED
	var final_start := (targets.size() - 1) * EFFECT_SHATTER_STAGGER
	var timing := playback_scale
	var last_time := [-1.0]
	await play_timeline((final_start + burst_time) * timing, func(seconds: float):
		var time := seconds / timing
		var previous: float = last_time[0]
		last_time[0] = time
		for index in range(targets.size()):
			var age := time - index * EFFECT_SHATTER_STAGGER
			if age < 0.0:
				break
			var previous_age := previous - index * EFFECT_SHATTER_STAGGER
			var target := targets[index]
			var art := target.art as TextureRect
			if previous_age < 0.0:
				if art != null and art.texture != null:
					var shatter := EffectCardShatter.new()
					shatter.name = "EffectCardShatter"
					shatter.position = center_of(art)
					shatter.rotation = art.rotation
					shatter.setup(art.texture, art.size, shine)
					add_child(shatter)
					shards[index] = shatter
					if not bool(target.get("keep_art", false)):
						art.hide()
				sfx.play(&"card_normal_brake")
			if target.caption != null and age >= EFFECT_SHATTER_STATS_DELAY:
				hide_monster_stats(target.caption)
			if previous_age < 0.0 and target.on_grave.is_valid():
				target.on_grave.call()
			if shards[index] != null:
				shards[index].set_progress(clampf(age / burst_time, 0.0, 1.0))
		var spell_time := final_start + EFFECT_SHATTER_SPELL
		if time >= spell_time and previous < spell_time and send_spell.is_valid():
			send_spell.call()
		var burn_time := final_start + DESTRUCTION_BURN_DELAY
		if time >= burn_time and previous < burn_time and on_burn.is_valid():
			on_burn.call())
	for shatter in shards:
		if shatter != null:
			shatter.hide()
			shatter.queue_free()


func closest_dice_pose(frames: Array[Texture2D], face: Texture2D) -> int:
	# Compare the original atlas poses with the result texture, including alpha.
	# This avoids assuming that each result starts at the same atlas offset.
	if face == null:
		return 0
	var reference := face.get_image()
	if reference == null or reference.is_empty():
		return 0
	reference.convert(Image.FORMAT_RGBA8)
	reference.resize(32, 39, Image.INTERPOLATE_NEAREST)
	var best := 0
	var best_error := INF
	for index in range(frames.size()):
		if frames[index] == null:
			continue
		var candidate := frames[index].get_image()
		if candidate == null or candidate.is_empty():
			continue
		candidate.convert(Image.FORMAT_RGBA8)
		candidate.resize(32, 39, Image.INTERPOLATE_NEAREST)
		var error := 0.0
		for y in range(39):
			for x in range(32):
				var a := candidate.get_pixel(x, y)
				var b := reference.get_pixel(x, y)
				error += absf(a.a - b.a)
				if a.a > 0.0 and b.a > 0.0:
					error += absf(a.r - b.r) + absf(a.g - b.g) + absf(a.b - b.b)
		if error < best_error:
			best_error = error
			best = index
	return best


func show_dice_toss(origin: Vector2, center: Vector2, diameter: float, board_height: float,
		results: Array, seat: int, first_landing: Vector2, second_landing: Vector2) -> void:
	var rolling: Array[Texture2D] = []
	var roll_shadows: Array[Texture2D] = []
	var settling_shadows: Array[Texture2D] = []
	for index in range(6):
		rolling.append(art_source.crop("effect/dice_random", Rect2(index * 45, 0, 45, 46), Color("#00ff00")))
		roll_shadows.append(art_source.crop("effect/dice_shadow", Rect2(index * 48, 0, 48, 48), Color.TRANSPARENT))
	for index in range(4):
		settling_shadows.append(art_source.crop("effect/dice_shadow2", Rect2(index * 38, 0, 38, 43), Color.TRANSPARENT))
	if rolling[0] == null or results.is_empty():
		return
	var settled_shadow := art_source.bitmap("effect/dice_dci_sha", Color.TRANSPARENT)
	var dice: Array[Dictionary] = []
	for index in range(results.size()):
		var result := clampi(int(results[index]), 1, 6)
		var face := art_source.bitmap("effect/dice_decide%d" % result, Color("#00ff00"))
		var strip := "effect/dice_ani_5621" if result in [1, 2, 5, 6] else "effect/dice_ani_2453"
		var frames: Array[Texture2D] = []
		for frame_index in range(16):
			frames.append(art_source.crop(strip, Rect2(frame_index * 32, 0, 32, 39), Color("#00ff00")))
		# Each strip represents four quarter-turns, four frames per turn.
		# Find the pose closest to the actual result bitmap, then play the
		# preceding eight frames in order (two connected quarter-turns).
		var end_frame := closest_dice_pose(frames, face)
		var target := center + Vector2((index - (results.size() - 1) * 0.5) * diameter * 1.45, 0)
		var shadow: TextureRect
		if roll_shadows[0] != null:
			shadow = card_sprite(roll_shadows[0], origin, diameter * 1.25)
		var die := card_sprite(rolling[0], origin, diameter)
		die.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		die.name = "TossedDie"
		die.hide()
		if shadow != null:
			shadow.hide()
		dice.append({"die": die, "shadow": shadow, "face": face, "frames": frames, "target": target,
			"delay": index * 0.10, "end_frame": end_frame})
	var timing := playback_scale
	# Reference: low first arc, smaller rebound, then two connected quarter-turns.
	var windup := 0.80
	var appearance_time := 0.30
	var flight_time := 1.00
	var settle_time := 0.53
	var bounce_time := 0.26
	var roll_time := settle_time - bounce_time
	var hold := 1.10
	var fade_time := 0.30
	var total := windup + flight_time + settle_time + hold + fade_time + 0.10 * (dice.size() - 1)
	await play_timeline(total * timing, func(seconds: float):
		for item in dice:
			var age: float = seconds / timing - float(item.delay)
			var die: TextureRect = item.die
			var shadow: TextureRect = item.shadow
			var target: Vector2 = item.target
			var flight := clampf((age - windup) / flight_time, 0.0, 1.0)
			var settle := clampf((age - windup - flight_time) / settle_time, 0.0, 1.0)
			var arc := sin(PI * flight)
			var offset := target - center
			var contact := first_landing + offset
			var second_contact := second_landing + offset
			var landing_age := age - windup - flight_time
			var fade := 1.0 - clampf((landing_age - settle_time - hold) / fade_time, 0.0, 1.0)
			var ground := origin.lerp(contact, flight)
			var roll_frame := posmod(floori(age * 30.0), 6)
			var pose := ground - Vector2(0, board_height * 0.19 * arc * (1 if seat == 0 else -1))
			var size_factor := 0.82 + arc * 0.65
			die.visible = age >= 0.0
			die.modulate.a = fade
			var appearance := clampf(age / appearance_time, 0.0, 1.0)
			size_factor *= appearance
			if landing_age >= 0.0 and landing_age < bounce_time:
				var bounce := clampf(landing_age / bounce_time, 0.0, 1.0)
				ground = contact.lerp(second_contact, bounce)
				pose = ground - Vector2(0, 4.0 * bounce * (1.0 - bounce) * diameter * 0.42 * (1 if seat == 0 else -1))
				# One full airborne revolution plus the original two-frame advance.
				# Preserve both contact poses and the forward rotation direction.
				var bounce_step := mini(18, floori(bounce * 18.0))
				var bounce_frame := posmod(int(item.end_frame) + 10 - bounce_step, 16)
				var bounce_texture: Texture2D = item.frames[bounce_frame]
				die.texture = bounce_texture if bounce_texture != null else rolling[roll_frame]
				size_factor = lerpf(0.82, 1.0, bounce)
			elif landing_age >= bounce_time:
				var roll := clampf((landing_age - bounce_time) / roll_time, 0.0, 1.0)
				ground = second_contact.lerp(target, roll)
				pose = ground
				var step := mini(8, floori(roll * 8.0))
				var frame_index := posmod(int(item.end_frame) + 8 - step, 16)
				var face: Texture2D = item.face if step == 8 else item.frames[frame_index]
				die.texture = face if face != null else rolling[0]
				size_factor = 1.0
			else:
				var impact_frame := posmod(int(item.end_frame) + 10, 16)
				var impact: Texture2D = item.frames[impact_frame]
				die.texture = impact if flight > 0.90 and impact != null else rolling[roll_frame]
			die.size = die.texture.get_size() * (diameter / 46.0)
			die.pivot_offset = die.size * 0.5
			die.position = pose - die.pivot_offset
			die.scale = Vector2.ONE * size_factor
			if shadow != null:
				shadow.visible = die.visible
				var tex: Texture2D = roll_shadows[roll_frame]
				if settle > 0.0:
					tex = settling_shadows[mini(3, floori(settle * 4.0))]
				if settle >= 1.0 and settled_shadow != null:
					tex = settled_shadow
				if tex != null:
					shadow.texture = tex
					shadow.size = tex.get_size() * (diameter / 46.0)
					shadow.pivot_offset = shadow.size * 0.5
				shadow.position = ground + Vector2(diameter * 0.09, diameter * 0.12) - shadow.pivot_offset
				shadow.scale = Vector2.ONE * lerpf(1.0, 0.73, arc) * appearance
				shadow.modulate.a = lerpf(1.0, 0.65, arc) * fade)
	for item in dice:
		for node in [item.die, item.shadow]:
			if is_instance_valid(node):
				node.hide()
				node.queue_free()


func show_coin_toss(origin: Vector2, center: Vector2, diameter: float, board_height: float,
		results: Array, call, success = null) -> void:
	var faces: Array[Texture2D] = []
	for index in range(14):
		faces.append(art_source.coin_frame(index))
	var ripple := art_source.bitmap("effect/coin_ripple", Color.TRANSPARENT)
	if faces[0] == null or results.is_empty():
		return
	var shadows: Array[Texture2D] = []
	var stars: Array[Texture2D] = []
	for index in range(4):
		shadows.append(art_source.crop("effect/coin_sha", Rect2(index * 42, 0, 42, 42), Color.TRANSPARENT))
		stars.append(art_source.crop("effect/coin_kirari", Rect2(index * 14, 0, 14, 14), Color.TRANSPARENT))
	var coins: Array[Dictionary] = []
	var spacing := COIN_GROUP_GAP if results.size() > 1 else 1.0
	var fade_time := 12 * FIELD_VIDEO_FRAME if results.size() > 1 else COIN_FADE
	for index in range(results.size()):
		var target := center + Vector2((index - (results.size() - 1) * 0.5) * diameter * spacing, 0.0)
		var shadow := card_sprite(shadows[0], origin, diameter) if shadows[0] != null else null
		if shadow != null:
			shadow.name = "CoinShadow"
			shadow.hide()
		var flash := card_sprite(ripple, target, diameter) if ripple != null else null
		if flash != null:
			flash.name = "CoinImpact"
			flash.hide()
		var shown := art_source.coin_face_index(bool(call)) if call != null else 6
		var coin := card_sprite(faces[shown], origin, diameter)
		coin.name = "TossedCoin"
		coin.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		coin.modulate.a = 0.0
		var result := int(results[index])
		var end_face := art_source.coin_face_index(result == 1)
		var reflection: ShaderMaterial
		var glints: Array[TextureRect] = []
		# A group success (Barrel Dragon) means heads are the successful individual results.
		# Called tosses instead compare each coin against the selected face.
		var won := result == 1 if success != null else (call != null and result == int(call))
		if won:
			reflection = ShaderMaterial.new()
			reflection.shader = COIN_REFLECTION
			if stars[0] != null:
				for offset in [Vector2(-0.37, -0.43), Vector2(-0.27, 0.39)]:
					var star := card_sprite(stars[0], target + offset * diameter, diameter * 0.29)
					star.name = "CoinWinGlint"
					star.hide()
					glints.append(star)
		coins.append({"coin": coin, "shadow": shadow, "flash": flash, "glints": glints, "reflection": reflection,
			"target": target, "start_face": shown, "end_face": end_face, "settled": art_source.landed_coin_frame(end_face),
			"takeoff": COIN_WINDUP + index * COIN_THROW_SPACING, "launched": false, "landed": false})
	var final_landing := COIN_WINDUP + (coins.size() - 1) * COIN_THROW_SPACING + COIN_FLIGHT_TIME
	var lift := board_height * COIN_FLIGHT_HEIGHT
	var timing := playback_scale
	await play_timeline((final_landing + COIN_HOLD + fade_time) * timing, func(seconds: float):
		var time := seconds / timing
		var group_age := time - final_landing
		var fade := 1.0 - smoothstep(COIN_HOLD, COIN_HOLD + fade_time, group_age)
		for item in coins:
			var coin: TextureRect = item.coin
			var target: Vector2 = item.target
			var takeoff := float(item.takeoff)
			var age := time - takeoff - COIN_FLIGHT_TIME
			var flight := clampf((time - takeoff) / COIN_FLIGHT_TIME, 0.0, 1.0)
			var airborne := time >= takeoff and age < 0.0
			if time >= takeoff and not item.launched:
				item.launched = true
				sfx.play(&"coin")
			if age >= 0.0 and not item.landed:
				item.landed = true
				if item.settled != null:
					coin.texture = item.settled
					coin.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
					coin.material = item.reflection
				else:
					coin.texture = faces[item.end_face]
				coin.self_modulate = Color(0.93, 0.92, 0.90)
			var ground := origin.lerp(target, flight)
			var arc := sin(PI * flight)
			# Work backward from a full face so the last pose before contact is nearly flat.
			var remaining_frames := ceili((1.0 - flight) * COIN_FLIGHT_TIME / COIN_SPIN_FRAME)
			var frame := posmod(int(item.end_face) - remaining_frames, faces.size())
			if not item.landed:
				coin.texture = faces[frame if airborne else item.start_face]
			coin.position = ground - Vector2(0.0, lift * arc) - coin.pivot_offset
			coin.scale = Vector2.ONE * (1.0 + COIN_AIR_SCALE * arc)
			var show_at := 0.0 if takeoff == COIN_WINDUP else takeoff - COIN_THROW_SPACING
			coin.modulate.a = smoothstep(show_at, show_at + 0.23, time) * fade
			var shadow: TextureRect = item.shadow
			if shadow != null:
				shadow.visible = airborne
				shadow.texture = shadows[mini(3, roundi((1.0 - absf(cos(float(frame) * TAU / 14.0))) * 3.0))]
				shadow.position = ground + Vector2(6.0, 9.0) * arc - shadow.pivot_offset
				shadow.scale = Vector2.ONE * (0.86 + 0.20 * arc)
			var flash: TextureRect = item.flash
			if flash != null:
				flash.visible = age >= 0.0 and age < COIN_IMPACT
				var impact := clampf(age / COIN_IMPACT, 0.0, 1.0)
				flash.scale = Vector2.ONE * lerpf(COIN_RIPPLE_START, COIN_RIPPLE_END, impact)
				flash.modulate.a = 1.0 - smoothstep(0.0, 1.0, impact)
			if item.reflection != null:
				var shine := clampf((group_age - COIN_SHINE_AT) / COIN_SHINE_TIME, 0.0, 1.0)
				item.reflection.set_shader_parameter("sweep_progress", shine)
				var intensity := smoothstep(0.0, 0.22, shine) * (1.0 - smoothstep(0.82, 1.0, shine))
				item.reflection.set_shader_parameter("strength", COIN_SHINE_INTENSITY * intensity)
				for index in range(item.glints.size()):
					var star: TextureRect = item.glints[index]
					var glint := (group_age - COIN_SHINE_AT - (5 + index * 2) * FIELD_VIDEO_FRAME) / (4 * FIELD_VIDEO_FRAME)
					star.visible = glint >= 0.0 and glint < 1.0
					if star.visible:
						star.texture = stars[mini(3, int(glint * 4.0))])
	for item in coins:
		for node in [item.coin, item.shadow, item.flash] + item.glints:
			if node != null:
				node.hide()
				node.queue_free()
	await get_tree().create_timer(COIN_RESOLUTION_GAP * timing, false).timeout


func play_battle_explosion(origin: Vector2, art: Control, flash_time: float, show_in_grave: Callable) -> void:
	destruction_point = origin
	battle_explosion_scale = maxf(art.size.x, art.size.y) / 90.0 if art != null else 1.0
	battle_flash_time = flash_time
	var duration := flash_time + BATTLE_CLOUD_TIME
	destruction_progress = 0.0
	queue_redraw()
	sfx.play(&"card_attacked_brake")
	var grave_shown := [false]
	await play_timeline(duration * playback_scale, func(seconds: float):
		var age := seconds / playback_scale
		if age >= flash_time and not grave_shown[0]:
			grave_shown[0] = true
			if art != null:
				art.hide()
			show_in_grave.call()
		destruction_progress = clampf(age / duration, 0.0, 1.0)
		queue_redraw())
	battle_explosion_scale = 0.0


func send_tribute(key: String, art: TextureRect, caption: Control, show_in_grave: Callable,
		spin_at: float, on_spin := Callable()) -> void:
	mark_tribute(key, art)
	var center := center_of(art)
	var texture := tribute_silhouette if tribute_silhouette != null else art.texture
	if texture == null:
		art.hide()
		if caption != null:
			hide_monster_stats(caption)
		clear_tribute_marker(key)
		if on_spin.is_valid():
			on_spin.call()
		show_in_grave.call()
		return
	var silhouette := card_sprite(texture, center, art.size.y)
	silhouette.name = "TributeSilhouette"
	# Fit the white rectangle in card_pika_h, with the gold fringe outside the card.
	silhouette.size = art.size * (texture.get_size() / TRIBUTE_SILHOUETTE_CORE) if texture == tribute_silhouette else art.size
	silhouette.size *= TRIBUTE_SILHOUETTE_SCALE
	silhouette.pivot_offset = silhouette.size * 0.5
	silhouette.rotation = art.rotation
	silhouette.hide()
	var original_angle := art.rotation
	var card_size := art.size
	var spark_frames := white_spark_frames()
	var sparks: Array[TextureRect] = []
	var spark_material := CanvasItemMaterial.new()
	spark_material.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	for index in range(TRIBUTE_SPARKS.size()):
		var frames: Array = spark_frames[index % 2]
		var spark: TextureRect
		if not frames.is_empty():
			spark = card_sprite(frames[0], center, card_size.y * 0.070)
			spark.name = "TributeSpark"
			spark.material = spark_material
			spark.hide()
		sparks.append(spark)
	var timing := playback_scale
	var glow_peak := spin_at - TRIBUTE_GLOW_HOLD
	var glow_start := glow_peak - TRIBUTE_GLOW_RISE
	var duration := spin_at + TRIBUTE_SPIN_TIME
	var markers := tribute_markers.get(key, {}) as Dictionary
	var artwork: WeakRef = weakref(art)
	var stats: WeakRef = weakref(caption) if caption != null else null
	var grave_shown := [false]
	var spin_started := [false]
	await play_timeline(duration * timing, func(seconds: float):
		var time := seconds / timing
		tribute_progress = minf(time / duration, 1.0)
		for index in range(sparks.size()):
			var spark := sparks[index]
			if spark == null:
				continue
			var plan: Vector3 = TRIBUTE_SPARKS[index]
			var age := (time - glow_start - plan.z) / TRIBUTE_SPARK_TIME
			spark.visible = age > 0.0 and age < 1.0
			if spark.visible:
				var frames: Array = spark_frames[index % 2]
				var opacity := sin(age * PI)
				spark.texture = frames[roundi(opacity * (frames.size() - 1))]
				var offset := (Vector2(plan.x, plan.y) * card_size).rotated(original_angle)
				spark.position = center + offset - Vector2(0.0, age * card_size.y * 0.10) - spark.pivot_offset
				spark.modulate.a = opacity
		if time < spin_at:
			var already_glowing := silhouette.visible
			silhouette.position = center - silhouette.pivot_offset
			var charge := sin(clampf(inverse_lerp(glow_start, glow_peak, time), 0.0, 1.0) * PI * 0.5)
			silhouette.modulate.a = charge
			silhouette.visible = silhouette.modulate.a > 0.0
			markers["charge"] = charge * 0.18
			if silhouette.visible and not already_glowing:
				sfx.play(&"ikenie")
			return
		var spin_time := time - spin_at
		if not spin_started[0]:
			spin_started[0] = true
			var source := artwork.get_ref() as Control
			if source != null:
				source.hide()
			var caption_node := stats.get_ref() as Control if stats != null else null
			if caption_node != null:
				hide_monster_stats(caption_node, true)
			if not silhouette.visible:
				silhouette.show()
				sfx.play(&"ikenie")
			departing_card = silhouette
			if on_spin.is_valid():
				on_spin.call()
		var progress := clampf(spin_time / TRIBUTE_SPIN_TIME, 0.0, 1.0)
		var fade := 1.0 - smoothstep(0.25, 1.0, progress)
		var angle := TRIBUTE_SPIN_ANGLE * progress
		silhouette.position = center - silhouette.pivot_offset
		silhouette.rotation = original_angle + angle
		silhouette.scale = Vector2.ONE * lerpf(1.0, 0.68, progress)
		silhouette.modulate.a = fade
		markers["opacity"] = fade
		markers["expansion"] = lerpf(1.0, TRIBUTE_RING_END_EXPANSION, progress)
		if spin_time >= TRIBUTE_GRAVE_AT and not grave_shown[0]:
			grave_shown[0] = true
			show_in_grave.call()
	)
	clear_tribute_marker(key)
	for spark in sparks:
		if spark != null:
			spark.queue_free()
	silhouette.queue_free()
	if departing_card == silhouette:
		departing_card = null
	tribute_progress = 1.0


func special_summon(face: Texture2D, field_art: TextureRect, landing_angle: float, sideways: bool, on_departure: Callable,
		elapsed := 0.0, from_grave := false, on_deck_release := Callable(), opponent := false) -> void:
	var destination := center_of(field_art)
	var card_size := field_art.size
	var strip := "d" if sideways else "a"
	var frames: Array[Texture2D] = []
	for index in range(1, 5):
		var texture := star_art.bitmap("effect/sp_sum_%s%d" % [strip, index], Color.TRANSPARENT)
		if texture != null:
			frames.append(texture)
	if frames.is_empty():
		frames.append(fire_glow)
	var field_size := Vector2(card_size.y, card_size.x) if sideways else card_size
	var energy_scale := card_size.y / SPECIAL_SILHOUETTE_HEIGHT
	var energy_size := frames[0].get_size() * energy_scale
	var light := card_sprite(frames[0], destination, field_size.y * 1.54, field_size.x * 1.53)
	light.name = "SpecialSummonZoneLight"
	light.rotation = PI if opponent else 0.0
	var zone_light := ShaderMaterial.new()
	zone_light.shader = SPECIAL_ZONE_LIGHT
	light.material = zone_light
	var energy := card_sprite(frames[0], destination, energy_size.y, energy_size.x)
	energy.name = "SpecialSummonEnergy"
	energy.rotation = PI if opponent else 0.0
	energy.modulate.a = 0.0
	var card := card_sprite(face, destination, card_size.y, card_size.x * (1.0 + 2.0 * SPECIAL_STATIC_MARGIN))
	card.name = "SpecialSummonPreview"
	card.rotation = landing_angle
	var interference := ShaderMaterial.new()
	interference.shader = SPECIAL_STATIC
	interference.set_shader_parameter("margin", SPECIAL_STATIC_MARGIN)
	card.material = interference
	var last_time := [0.0]
	var deck_released := [false]
	await play_timeline(SPECIAL_END * playback_scale, func(seconds: float):
		var time := seconds / playback_scale
		var previous: float = last_time[0]
		last_time[0] = time
		var light_time := maxf(time - SPECIAL_LIGHT_ON, 0.0)
		if on_deck_release.is_valid() and not deck_released[0] and light_time >= 11.0 * FIELD_VIDEO_FRAME:
			deck_released[0] = true
			on_deck_release.call()
		if previous < SPECIAL_LIGHT_ON and time >= SPECIAL_LIGHT_ON:
			sfx.play(&"reborn")
		var frame := floori(light_time / SPECIAL_FRAME_TIME) % frames.size()
		energy.texture = frames[frame]
		var charge := smoothstep(SPECIAL_LIGHT_ON, 0.360, time)
		var loops := smoothstep(SPECIAL_LIGHT_ON, SPECIAL_PEAK_AT, time)
		loops *= 1.0 - smoothstep(SPECIAL_FADE_AT, 0.942, time)
		energy.modulate.a = loops
		zone_light.set_shader_parameter("wash", charge * (1.0 - smoothstep(0.602, 1.005, time)) * 0.38)
		zone_light.set_shader_parameter("streaks", smoothstep(0.250, 0.485, time)
			* (1.0 - smoothstep(0.730, 1.245, time)))
		zone_light.set_shader_parameter("progress", light_time)
		var face_opacity := smoothstep(SPECIAL_FACE_ON, SPECIAL_PEAK_AT, time)
		var white_fade := 1.0 - smoothstep(SPECIAL_FADE_AT, SPECIAL_WHITE_OUT, time)
		var illumination := (0.77 + 0.23 * smoothstep(SPECIAL_FACE_ON, SPECIAL_PEAK_AT, time)) \
			* pow(white_fade, 0.67)
		if from_grave:
			if time >= REVIVAL_GRAVE_RELEASE and previous < REVIVAL_GRAVE_RELEASE:
				on_departure.call()
		elif (on_departure.is_valid() and time >= SPECIAL_HAND_RELEASE
				and previous < SPECIAL_HAND_RELEASE + SPECIAL_HAND_SLIDE):
			if previous < SPECIAL_HAND_RELEASE:
				sfx.play(&"card_move")
			on_departure.call(clampf((time - SPECIAL_HAND_RELEASE) / SPECIAL_HAND_SLIDE, 0.0, 1.0))
		var intensity := smoothstep(0.630, 0.860, time) * (1.0 - smoothstep(0.960, SPECIAL_STATIC_OUT, time))
		interference.set_shader_parameter("tick", floorf(time * 30.0))
		interference.set_shader_parameter("interference", intensity)
		interference.set_shader_parameter("illumination", illumination)
		interference.set_shader_parameter("opacity", face_opacity)
		if time >= SPECIAL_STATIC_OUT and card.visible:
			field_art.rotation = landing_angle
			field_art.texture = face
			field_art.show()
			card.hide()
	, minf(elapsed, SPECIAL_LIGHT_ON * playback_scale))
	light.hide()
	light.queue_free()
	energy.hide()
	energy.queue_free()
	card.queue_free()


func raise_grave_card(card: TextureRect, pile: TextureRect, seat: int) -> void:
	var center := center_of(pile)
	var top := card_sprite(pile.texture, center, pile.size.y)
	top.size = pile.size
	top.pivot_offset = pile.size * 0.5
	top.position = center - top.pivot_offset
	top.rotation = pile.rotation
	card.size = pile.size
	card.pivot_offset = pile.size * 0.5
	var offset := pile.size * Vector2(-0.73 if seat == 0 else 0.73, 0.14)
	await play_timeline(GRAVE_RISE_TIME * playback_scale, func(seconds: float):
		var progress := seconds / (GRAVE_RISE_TIME * playback_scale)
		var slide := smoothstep(0.0, 0.48, progress) * (1.0 - smoothstep(0.48, 1.0, progress))
		card.position = center + offset * slide - card.pivot_offset
		top.visible = progress < 0.48)
	top.hide()
	top.queue_free()


func chain_vortex_frames() -> Array[Texture2D]:
	var opening: Array[Texture2D] = []
	for frame in range(1, 16):
		opening.append(chain_art.bitmap("chain/cha_ani_e%02d" % frame, Color.RED))
	return opening


func show_chain_links(links: Array[Dictionary]) -> void:
	clear_chain_links()
	var opening := chain_vortex_frames()
	var flashing: Array[Texture2D] = []
	for frame in range(1, 10):
		flashing.append(chain_art.bitmap("chain/cha_hyou_e%d" % frame, Color.RED))
	if flashing.back() == null or links.is_empty():
		return
	var titles: Array[Dictionary] = []
	for link in links:
		var center: Vector2 = link.center
		var size: Vector2 = link.size
		var zoom := size.x * 1.26 / 75.0
		var title_center := center - Vector2(0, size.y * 0.27)
		var marker := Control.new()
		marker.mouse_filter = Control.MOUSE_FILTER_IGNORE
		marker.z_index = 3
		add_child(marker)
		chain_markers[int(link.link)] = marker
		var title := card_sprite(flashing.back(), title_center, 42.0 * zoom)
		title.name = "ChainTitle"
		title.reparent(marker, false)
		titles.append({"sprite": title, "center": title_center, "zoom": zoom})
		var digits := str(link.link)
		for index in range(digits.length()):
			var digit := chain_art.crop("chain/chain_font", Rect2(digits[index].to_int() * 10, 0, 10, 22), Color.RED)
			if digit != null:
				var digit_center := center + Vector2((index - (digits.length() - 1) * 0.5) * 10.0 * zoom, size.y * 0.21)
				var sprite := card_sprite(digit, digit_center, 22.0 * zoom)
				sprite.reparent(marker, false)
				sprite.hide()
	sfx.play(&"chain")
	await play_timeline(1.53 * playback_scale, func(seconds: float):
		var time := seconds / playback_scale
		var opening_frame := floori(time * 30.0)
		var frame: Texture2D = opening[opening_frame] if opening_frame < opening.size() else flashing[
			mini(floori((time - 0.5) * 15.0), flashing.size() - 1)]
		for entry in titles:
			var title: TextureRect = entry.sprite
			set_chain_title_frame(title, frame, entry.center, float(entry.zoom))
			for digit in title.get_parent().get_children():
				if digit != title:
					digit.visible = opening_frame >= opening.size())


func set_chain_title_frame(title: TextureRect, frame: Texture2D, center: Vector2, zoom: float) -> void:
	if frame != null:
		title.texture = frame
		title.size = frame.get_size() * zoom
		title.position = center - title.size * 0.5


func hide_resolving_chain_link(link: int) -> void:
	var marker: Control = chain_markers.get(link)
	if not is_instance_valid(marker):
		return
	var title := marker.get_node("ChainTitle") as TextureRect
	var vortex := chain_vortex_frames()
	var center := title.position + title.size * 0.5
	var zoom := title.size.y / title.texture.get_height()
	var duration := vortex.size() * FIELD_VIDEO_FRAME * playback_scale
	await play_timeline(duration, func(seconds: float):
		if not is_instance_valid(marker) or not marker.visible:
			return
		var progress := seconds / duration
		var index := maxi(0, vortex.size() - 1 - floori(progress * vortex.size()))
		set_chain_title_frame(title, vortex[index], center, zoom)
		for digit in marker.get_children():
			if digit != title:
				digit.modulate.a = 1.0 - smoothstep(0.0, 0.8, progress))
	if is_instance_valid(marker) and chain_markers.get(link) == marker:
		clear_chain_link(link)


func clear_chain_link(link: int) -> void:
	var marker: Control = chain_markers.get(link)
	if marker != null:
		marker.hide()
		marker.queue_free()
		chain_markers.erase(link)


func clear_chain_links() -> void:
	for link in chain_markers.keys():
		clear_chain_link(link)


func show_chain_negation(center: Vector2, size: Vector2) -> void:
	var lightning: Array[Texture2D] = []
	for frame in range(1, 7):
		lightning.append(chain_art.bitmap("chain/cha_mukou%d" % frame, Color.TRANSPARENT))
	if lightning[0] == null:
		return
	var flash := card_sprite(lightning[0], center, size.y, size.x)
	await play_timeline(0.800 * playback_scale, func(seconds: float):
		var frame := floori(seconds / playback_scale * 15.0)
		flash.texture = lightning[frame % lightning.size()])
	flash.hide()
	flash.queue_free()


func reveal_hand_card(art: TextureRect, face: Texture2D, seat: int, flash_count := HAND_REVEAL_FLASHES) -> void:
	var origin := center_of(art)
	var lift := Vector2(0.0, art.size.y * (-0.37 if seat == 0 else 0.37))
	var back := art.texture
	var card := card_sprite(back, origin, art.size.y)
	card.size = art.size
	card.pivot_offset = art.size * 0.5
	card.rotation = art.rotation
	var frame := Panel.new()
	var border := StyleBoxFlat.new()
	border.draw_center = false
	border.border_color = Color("#68d5ff") if seat == 0 else Color("#ff696e")
	border.set_border_width_all(2)
	frame.add_theme_stylebox_override("panel", border)
	frame.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	card.add_child(frame)
	var illumination := ShaderMaterial.new()
	illumination.shader = SPELL_ACTIVATION_CARD
	card.material = illumination
	var hold := flash_count * HAND_REVEAL_PULSE
	var duration := HAND_REVEAL_FLIP * 2.0 + hold
	art.hide()
	await play_timeline(duration * playback_scale, func(seconds: float):
		var time := seconds / playback_scale
		var rising := smoothstep(0.0, HAND_REVEAL_FLIP, time)
		var lowering := smoothstep(duration - HAND_REVEAL_FLIP, duration, time)
		var lifting := rising * (1.0 - lowering)
		var width := absf(cos(PI * lifting)) if back != face else 1.0
		var shown := lifting > 0.5
		var flash_time := time - HAND_REVEAL_FLIP
		var lit := (flash_time >= 0.0 and flash_time < hold
			and fposmod(flash_time, HAND_REVEAL_PULSE) < HAND_REVEAL_PULSE * 0.5)
		card.texture = face if shown else back
		card.visible = width >= 0.20
		card.position = origin + lift * lifting - card.pivot_offset
		card.scale = Vector2(width, 1.0) * lerpf(1.0, 1.15, lifting)
		frame.visible = shown
		frame.modulate.a = 1.0 if lit else (0.0 if flash_count == 6 else 0.32)
		illumination.set_shader_parameter("illumination", 0.24 if lit else 0.0))
	card.hide()
	card.queue_free()
	art.show()


func flip_hand_row(cards: Array[Dictionary]) -> void:
	if cards.is_empty():
		return
	await play_timeline(HAND_ROW_FLIP * playback_scale, func(seconds: float):
		var progress := seconds / (HAND_ROW_FLIP * playback_scale)
		var width := absf(cos(PI * progress))
		for entry in cards:
			var art: TextureRect = entry.art
			if progress >= 0.5:
				art.texture = entry.texture
				art.rotation = entry.angle
			art.visible = width >= 0.20
			art.scale.x = entry.width * width)


func shuffle_deck(origin: Vector2, center: Vector2, top_size: Vector2, count: int,
		show_count: Callable, hide_old_top: Callable) -> void:
	var texture := art_source.bitmap("effect/deck_shuf_waku_e", Color.BLACK)
	var frames: Array[Texture2D] = []
	for index in range(1, 6):
		var frame := art_source.bitmap("effect/deck_shuf%d" % index)
		if frame != null:
			frames.append(frame)
	var panel: TextureRect
	var cards: TextureRect
	if texture != null:
		panel = card_sprite(texture, origin, top_size.y * 1.45)
		if not frames.is_empty():
			cards = card_sprite(frames[0], origin, 1.0)
			cards.reparent(panel, false)
			cards.size = panel.size * Vector2(150.0 / 168.0, 73.0 / 109.0)
			cards.position = panel.size * Vector2(9.0 / 168.0, 26.0 / 109.0)
	var return_at := SHUFFLE_PICKUP + SHUFFLE_LOOP
	var restored := [false]
	var next_sound := [SHUFFLE_SOUND_START]
	await play_timeline((return_at + SHUFFLE_CLOSE) * playback_scale, func(seconds: float):
		var time := seconds / playback_scale
		if time >= next_sound[0] and time < return_at:
			sfx.play(&"card_move")
			var completed := floori((time - SHUFFLE_SOUND_START) / SHUFFLE_SOUND_INTERVAL)
			next_sound[0] = SHUFFLE_SOUND_START + (completed + 1) * SHUFFLE_SOUND_INTERVAL
		var pickup := clampf(time / SHUFFLE_PICKUP, 0.0, 1.0)
		var closing := smoothstep(return_at, return_at + SHUFFLE_CLOSE, time)
		if time <= SHUFFLE_PICKUP:
			show_count.call(ceili(lerpf(float(count), 0.0, pickup)))
		elif not restored[0]:
			show_count.call(0)
		if time >= return_at and not restored[0]:
			hide_old_top.call()
			show_count.call(count)
			restored[0] = true
		if panel != null:
			var growth := smoothstep(0.0, SHUFFLE_PICKUP, time) * (1.0 - closing)
			panel.position = origin.lerp(center, growth) - panel.pivot_offset
			panel.scale = Vector2.ONE * lerpf(0.2, 1.0, growth)
			panel.modulate.a = growth
		if cards != null:
			cards.visible = time >= SHUFFLE_PICKUP and time < return_at
			if cards.visible:
				var index := floori((time - SHUFFLE_PICKUP) * 30.0) % frames.size()
				cards.texture = frames[index])
	if panel != null:
		panel.hide()
		panel.queue_free()


func draw_card(back: Texture2D, face: Texture2D, origin: Vector2, destination: Vector2,
		deck_size: Vector2, hand_size: Vector2, angle: float, wait_for_next: bool,
		reflow: Callable, land: Callable) -> void:
	var card: TextureRect
	var starting_texture := back if back != null else face
	var reveal := face != null and face != starting_texture
	if starting_texture != null:
		card = card_sprite(starting_texture, origin, hand_size.y)
		card.size = hand_size
		card.pivot_offset = hand_size * 0.5
		card.rotation = angle
		moving_card = card
	sfx.play(&"card_move")
	var cycle := DRAW_TRAVEL + DRAW_GAP
	var duration := cycle if wait_for_next or reflow.is_valid() else DRAW_TRAVEL
	var landed := [false]
	await play_timeline(duration * playback_scale, func(seconds: float):
		var time := seconds / playback_scale
		if reflow.is_valid():
			reflow.call(clampf(time / cycle, 0.0, 1.0))
		if landed[0]:
			return
		var progress := clampf(time / DRAW_TRAVEL, 0.0, 1.0)
		if is_equal_approx(progress, 1.0):
			landed[0] = true
			land.call()
			if is_instance_valid(card):
				card.hide()
			moving_card = null
			return
		if card == null:
			return
		var width := 1.0
		if reveal:
			var flip := clampf(inverse_lerp(0.12, 0.98, progress), 0.0, 1.0)
			width = flight_flip_width(card, face, flip)
			# The card disappears briefly when it turns edge-on.
			card.visible = width >= 0.20
		card.position = origin.lerp(destination, sin(progress * PI * 0.5)) - card.pivot_offset
		card.scale = deck_size.lerp(hand_size, progress) / hand_size * Vector2(width, 1.0))
	if is_instance_valid(card):
		card.queue_free()


func move_hand_to_pile(texture: Texture2D, landing_texture: Texture2D, origin: Vector2, destination: Vector2,
		hand_size: Vector2, pile_size: Vector2, starting_angle: float, landing_angle: float,
		reflow: Callable) -> void:
	var travel := HAND_TO_PILE_TRAVEL * DEFAULT_HAND_SPEED / hand_speed
	await move_to_pile(texture, landing_texture, origin, destination, hand_size, pile_size,
		starting_angle, landing_angle, travel, Vector2(0.25, 0.95), reflow)


func move_to_pile(texture: Texture2D, landing_texture: Texture2D, origin: Vector2, destination: Vector2,
		start_size: Vector2, pile_size: Vector2, starting_angle: float, landing_angle: float,
		travel_time: float, flip_window := Vector2(0.18, 0.82), reflow := Callable(),
		distance_curve := Callable(), keep_landed := false) -> TextureRect:
	if texture == null:
		if reflow.is_valid():
			reflow.call(1.0)
		return null
	var card := card_sprite(texture, origin, pile_size.y)
	card.size = pile_size
	card.pivot_offset = pile_size * 0.5
	moving_card = card
	sfx.play(&"card_move")
	var duration := travel_time * playback_scale
	var flip := landing_texture != null and landing_texture != texture
	await play_timeline(duration, func(seconds: float):
		var progress := clampf(seconds / duration, 0.0, 1.0)
		var distance := float(distance_curve.call(progress)) if distance_curve.is_valid() else smoothstep(0.0, 1.0, progress)
		var width := flight_flip_width(card, landing_texture,
			smoothstep(flip_window.x, flip_window.y, progress)) if flip else 1.0
		card.visible = width >= 0.20
		card.position = origin.lerp(destination, distance) - card.pivot_offset
		card.rotation = lerp_angle(starting_angle, landing_angle, progress)
		card.scale = start_size.lerp(pile_size, progress) / pile_size * Vector2(width, 1.0)
		if reflow.is_valid():
			reflow.call(progress))
	moving_card = null
	if keep_landed:
		return card
	card.hide()
	card.queue_free()
	return null


func flight_flip_width(card: TextureRect, revealed: Texture2D, progress: float) -> float:
	if revealed == null:
		return 1.0
	if progress >= 0.5 and card.texture != revealed:
		card.texture = revealed
	return absf(cos(PI * progress))


func hand_reveal_width(card: TextureRect, revealed: Texture2D, progress: float) -> float:
	return maxf(0.06, flight_flip_width(card, revealed, progress))


func move_card(texture: Texture2D, revealed: Texture2D, origin: Vector2, destination: Vector2,
		heights: Vector2, duration: float, landing_angle := 0.0, starting_angle := 0.0,
		setting := false, on_progress := Callable(), widths := Vector2.ZERO,
		reveal_from_hand := false, full_travel_flip := false) -> TextureRect:
	if texture == null:
		if on_progress.is_valid():
			on_progress.call(1.0)
		return null
	var card := card_sprite(texture, origin, heights.y, widths.y)
	var start_scale := Vector2.ONE * (heights.x / heights.y)
	if widths.x > 0.0 and widths.y > 0.0:
		start_scale.x = widths.x / widths.y
	moving_card = card
	sfx.play(&"card_move")
	card.scale = start_scale
	card.rotation = starting_angle
	if on_progress.is_valid():
		on_progress.call(0.0)
	var travel := create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	travel.tween_method(func(progress: float):
		var arc := Vector2(0, -sin(progress * PI) * 19.0)
		card.position = origin.lerp(destination, progress) + arc - card.pivot_offset
		card.rotation = lerp_angle(starting_angle, landing_angle, progress)
		var zoom := start_scale.lerp(Vector2.ONE, progress)
		if full_travel_flip:
			zoom.x *= maxf(0.025, flight_flip_width(card, revealed, progress))
		elif reveal_from_hand and revealed != null:
			zoom.x *= hand_reveal_width(card, revealed, progress)
		elif revealed != null or setting:
			var flip_progress := smoothstep(0.12, 0.87, progress) if setting else progress
			var flip_point := 0.5 if setting else 0.61
			if revealed != null and flip_progress >= flip_point and card.texture != revealed:
				card.texture = revealed
			if setting:
				zoom.x *= maxf(0.025, absf(cos(PI * flip_progress)))
			else:
				zoom.x *= clampf(absf(progress - flip_point) * 7.5, 0.08, 1.0)
		card.scale = zoom
		if on_progress.is_valid():
			on_progress.call(progress)
	, 0.0, 1.0, duration * playback_scale)
	await travel.finished
	landed_cards.append(card)
	moving_card = null
	return card


func clear_landed_cards() -> void:
	for card in landed_cards:
		card.hide()
		card.queue_free()
	landed_cards.clear()


func card_sprite(texture: Texture2D, center: Vector2, height: float, width := 0.0) -> TextureRect:
	var card := TextureRect.new()
	card.texture = texture
	card.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	card.size = texture.get_size() * (height / texture.get_height())
	if width > 0.0:
		card.size.x = width
	card.pivot_offset = card.size * 0.5
	card.position = center - card.pivot_offset
	add_child(card)
	return card
