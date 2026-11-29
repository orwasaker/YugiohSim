extends Control

const DuelArt = preload("res://duel_art.gd")
const CELL := Vector2(13, 13)
const DIGIT := Vector2(7, 10)
const ORBIT := Vector2(24, 24)
const FRAME_TIME := 1001.0 / 30000.0
const ORBIT_FRAMES := 16
const TURN_FRAMES := 12

var source: TextureRect
var art: DuelArt
var seat := 0
var digits: Texture2D
var clock: Texture2D
var accents: Texture2D
var elapsed_turns := 0
var animating := false
var frame := ORBIT_FRAMES + TURN_FRAMES
var started_at := 0
var frame_time := FRAME_TIME


func setup(art_source: DuelArt, card: TextureRect, owner: int, value: int) -> void:
	art = art_source
	source = card
	seat = owner
	elapsed_turns = value
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	digits = art.bitmap("font/duel_fontm_y", Color("#8db328"))
	clock = art.bitmap("card/pas_eff_suna")
	accents = art.bitmap("card/pas_eff" if seat == 0 else "card/pas_eff2")
	source.resized.connect(queue_redraw)
	source.visibility_changed.connect(queue_redraw)
	set_process(false)
	queue_redraw()


func tick(value: int, speed_scale: float) -> void:
	elapsed_turns = value
	frame = 0
	started_at = DuelAnimationClock.now_usec()
	frame_time = FRAME_TIME * speed_scale
	animating = true
	set_process(true)
	queue_redraw()


func _process(_delta: float) -> void:
	var next := floori((DuelAnimationClock.now_usec() - started_at) / (1000000.0 * frame_time))
	if next != frame:
		frame = next
		queue_redraw()
	if frame >= ORBIT_FRAMES + TURN_FRAMES:
		animating = false
		set_process(false)


func _draw() -> void:
	if not is_instance_valid(source) or not source.visible or source.texture == null or elapsed_turns == 0:
		return
	var unit := source.size.x / 50.0
	var value := str(elapsed_turns)
	var width := 16.0 + DIGIT.x * value.length()
	var offset := (Vector2(0.0, source.size.y - CELL.y * unit) if seat == 0
		else Vector2(source.size.x - width * unit, 0.0))
	var origin := source.position + offset
	var digit_center := origin + Vector2(16.0 + DIGIT.x * value.length() / 2.0, 6.5) * unit
	if clock != null:
		var icon := 0
		if frame >= ORBIT_FRAMES and frame < ORBIT_FRAMES + TURN_FRAMES:
			icon = 3 + floori((frame - ORBIT_FRAMES) / 4.0)
		draw_texture_rect_region(clock, Rect2(origin, CELL * unit), Rect2(Vector2(CELL.x * icon, 0), CELL))
	if digits != null:
		art.draw_glyphs(self, digits, value, "0123456789", DIGIT, digit_center, unit)
	if accents != null and frame < ORBIT_FRAMES:
		var region := Rect2(Vector2(ORBIT.x * (frame % 8), 0.0), ORBIT)
		draw_texture_rect_region(accents, Rect2(digit_center - ORBIT * unit * 0.5, ORBIT * unit), region)
