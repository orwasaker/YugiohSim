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
var clock_frames: Array[Texture2D] = []
static var cached_clock_frames: Array[Texture2D] = []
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
	if cached_clock_frames.is_empty():
		var atlas := art.bitmap("card/pas_eff_suna")
		if atlas != null:
			var image := atlas.get_image()
			for index in range(floori(image.get_width() / CELL.x)):
				var cell := image.get_region(Rect2i(Vector2i(index * int(CELL.x), 0), Vector2i(CELL)))
				cell.convert(Image.FORMAT_RGBA8)
				# Isolate each frame before enlarging to avoid sampling adjacent
				# animation cells. Scale2x preserves the original outline and
				# smooths pixel stair-steps without blurring the glass details.
				cell = scale2x(scale2x(cell))
				cell.fix_alpha_edges()
				cached_clock_frames.append(ImageTexture.create_from_image(cell))
	clock_frames = cached_clock_frames
	accents = art.bitmap("card/pas_eff" if seat == 0 else "card/pas_eff2")
	source.resized.connect(queue_redraw)
	source.visibility_changed.connect(queue_redraw)
	set_process(false)
	queue_redraw()


static func scale2x(image: Image) -> Image:
	var w := image.get_width()
	var h := image.get_height()
	var output := Image.create(w * 2, h * 2, false, Image.FORMAT_RGBA8)
	for y in range(h):
		for x in range(w):
			var e := image.get_pixel(x, y)
			var b := image.get_pixel(x, maxi(0, y - 1))
			var d := image.get_pixel(maxi(0, x - 1), y)
			var f := image.get_pixel(mini(w - 1, x + 1), y)
			var hpx := image.get_pixel(x, mini(h - 1, y + 1))
			var edge := b != hpx and d != f
			output.set_pixel(x * 2, y * 2, d if edge and d == b else e)
			output.set_pixel(x * 2 + 1, y * 2, f if edge and b == f else e)
			output.set_pixel(x * 2, y * 2 + 1, d if edge and d == hpx else e)
			output.set_pixel(x * 2 + 1, y * 2 + 1, f if edge and hpx == f else e)
	return output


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
	if not clock_frames.is_empty():
		var icon := 0
		if frame >= ORBIT_FRAMES and frame < ORBIT_FRAMES + TURN_FRAMES:
			icon = 3 + floori((frame - ORBIT_FRAMES) / 4.0)
		var clock := clock_frames[clampi(icon, 0, clock_frames.size() - 1)]
		draw_texture_rect(clock, Rect2(origin, CELL * unit), false)
	if digits != null:
		art.draw_glyphs(self, digits, value, "0123456789", DIGIT, digit_center, unit)
	if accents != null and frame < ORBIT_FRAMES:
		var region := Rect2(Vector2(ORBIT.x * (frame % 8), 0.0), ORBIT)
		draw_texture_rect_region(accents, Rect2(digit_center - ORBIT * unit * 0.5, ORBIT * unit), region)
