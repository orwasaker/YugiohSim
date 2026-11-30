extends Control

const Art = preload("res://duel_art.gd")
const Effects = preload("res://duel_effects.gd")
const RAIL_WIDTH := 92.0
const CHIP_SIZE := Vector2(29, 65)
const FIRST_SOCKET := Vector2(213, 65)
const SOCKET_STEP := 80.0
const RETRACT_AT := 10 * Effects.FIELD_VIDEO_FRAME
const EXTEND_AT := 34 * Effects.FIELD_VIDEO_FRAME
const STAGGER := 3 * Effects.FIELD_VIDEO_FRAME
const SLIDE := 7 * Effects.FIELD_VIDEO_FRAME
const PULSE_STEP := 2 * Effects.FIELD_VIDEO_FRAME

var buttons: Dictionary = {}
var faces: Dictionary = {}
var art: Art
var active := ""
var seat := 0
var timing := 1.0
var phase_started := 0
var swapping := false
var phase_pressed: Button = null


func setup(source: Art, time_scale: float) -> void:
	name = "PhaseSidebar"
	art = source
	timing = time_scale
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	z_index = 2


func add_phase(phase: String, description: String, callback: Callable, enabled: bool) -> Button:
	var chip := Button.new()
	chip.flat = true
	chip.clip_contents = true
	chip.focus_mode = Control.FOCUS_NONE
	chip.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	chip.tooltip_text = description
	chip.accessibility_name = description
	chip.disabled = not enabled
	chip.position = FIRST_SOCKET + Vector2(0.0, buttons.size() * SOCKET_STEP)
	chip.size = CHIP_SIZE
	var blank := StyleBoxEmpty.new()
	for state in ["normal", "hover", "pressed", "hover_pressed", "disabled"]:
		chip.add_theme_stylebox_override(state, blank)
	chip.pressed.connect(callback)
	add_child(chip)
	buttons[phase] = chip
	var face := TextureRect.new()
	face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	face.mouse_filter = Control.MOUSE_FILTER_IGNORE
	face.size = CHIP_SIZE
	chip.add_child(face)
	faces[phase] = face
	return chip


func set_phase(phase: String, player: int) -> void:
	if active != phase or seat != player:
		phase_started = DuelAnimationClock.now_usec()
	active = phase
	seat = player
	update_faces()


func _process(_delta: float) -> void:
	if not swapping:
		update_faces()


func update_faces() -> void:
	var pulse := int((DuelAnimationClock.now_usec() - phase_started) / (PULSE_STEP * timing * 1e6)) % 7
	for phase in faces:
		var face: TextureRect = faces[phase]
		var chip: Button = buttons[phase]
		var hover := not swapping and not chip.disabled and phase_contains(chip, get_viewport().get_mouse_position())
		var frame := 5 if hover else (1 + pulse if phase == active else 0)
		face.texture = art.phase_icon(phase, seat, frame)


func phase_contains(chip: Button, point: Vector2) -> bool:
	# The reference 29x65 frame includes the outer shell. Match that frame,
	# independently of GUI clipping, hover state and inspector scaling.
	var local := chip.get_global_transform_with_canvas().affine_inverse() * point
	return Rect2(Vector2.ZERO, CHIP_SIZE).has_point(local)


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or swapping:
		phase_pressed = null
		return
	if not event is InputEventMouseButton or event.button_index != MOUSE_BUTTON_LEFT:
		return
	if event.pressed:
		shell_pressed = null
		for chip: Button in buttons.values():
			if not chip.disabled and phase_contains(chip, event.position):
				shell_pressed = chip
				get_viewport().set_input_as_handled()
				return
	elif is_instance_valid(shell_pressed):
		var chip := shell_pressed
		shell_pressed = null
		get_viewport().set_input_as_handled()
		if not chip.disabled and (shell_contains(chip, get_global_mouse_position()) or chip.get_global_rect().has_point(get_global_mouse_position())):
			chip.pressed.emit()


func swap_turn(player: int, effects: Effects) -> void:
	if player == seat or swapping:
		return
	var turn_timing := effects.playback_scale
	swapping = true
	shell_pressed = null
	var last := EXTEND_AT + (buttons.size() - 1) * STAGGER + SLIDE
	await effects.play_timeline(last * turn_timing, func(seconds: float):
		var time := seconds / turn_timing
		var index := 0
		for phase in buttons:
			var face: TextureRect = faces[phase]
			var delay := index * STAGGER
			var incoming := time >= EXTEND_AT + delay
			var retracted := smoothstep(RETRACT_AT + delay, RETRACT_AT + delay + SLIDE, time)
			var exposed := smoothstep(EXTEND_AT + delay, EXTEND_AT + delay + SLIDE, time)
			var concealed := 1.0 - exposed if incoming else retracted
			face.position.x = -face.size.x * concealed
			face.visible = concealed < 1.0
			face.modulate = Color.WHITE
			face.texture = art.phase_icon(phase, player if incoming else seat, 0)
			index += 1)
	swapping = false
	set_phase("", player)


