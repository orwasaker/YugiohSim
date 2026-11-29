extends Label

const SYMBOLS := "0123456789+-"
const CELL := Vector2(16, 40)
const SCALE := 1.45
const STAGGER := 0.035
const ENTRANCE_DURATION := 0.5
const FIRST_LANDING_FRACTION := 0.245 / 0.39

var glyphs: Texture2D
var ink := Color.WHITE
var entrance_time := 0.0
var glyph_scale := SCALE


func set_entrance_time(value: float) -> void:
	entrance_time = value
	queue_redraw()


func _draw() -> void:
	var cell := CELL * glyph_scale
	var origin := (size - Vector2(cell.x * text.length(), cell.y)) * 0.5
	var stagger := minf(STAGGER, ENTRANCE_DURATION * 0.4 / maxi(1, text.length() - 1))
	var jump_duration := ENTRANCE_DURATION - (text.length() - 1) * stagger
	for index in range(text.length()):
		var age := entrance_time - (text.length() - 1 - index) * stagger
		if age < 0.0:
			continue
		var position := origin + Vector2(index * cell.x, vertical_offset(age / jump_duration))
		var symbol := text[index]
		if glyphs != null:
			draw_texture_rect_region(glyphs, Rect2(position, cell),
				Rect2(Vector2(SYMBOLS.find(symbol) * CELL.x, 0), CELL))
		else:
			var font := get_theme_font("font")
			var baseline := position + Vector2(0, cell.y * 0.76)
			draw_string_outline(font, baseline, symbol, HORIZONTAL_ALIGNMENT_LEFT, -1.0, 31, 6, Color("#301b24"))
			draw_string(font, baseline, symbol, HORIZONTAL_ALIGNMENT_LEFT, -1.0, 31, ink)


func vertical_offset(progress: float) -> float:
	if progress < FIRST_LANDING_FRACTION:
		var jump := progress / FIRST_LANDING_FRACTION
		return -42.0 * 4.0 * jump * (1.0 - jump)
	if progress < 1.0:
		var rebound := inverse_lerp(FIRST_LANDING_FRACTION, 1.0, progress)
		return -13.0 * 4.0 * rebound * (1.0 - rebound)
	return 0.0
