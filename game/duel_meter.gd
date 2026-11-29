extends Label

const DuelArt = preload("res://duel_art.gd")
const PLATE_SIZE := Vector2(224, 62)
const STRIP_BLOCKS := 12
const ARC_BLOCKS := 8
const TOTAL_BLOCKS := STRIP_BLOCKS * 2 + ARC_BLOCKS

var art: DuelArt
var plate: Texture2D
var digits: Texture2D
var upper: Texture2D
var lower: Texture2D
var low: Texture2D


func setup(source: DuelArt, seat: int, amount: int) -> void:
	art = source
	plate = art.crop("detail/detail", Rect2(0, 0 if seat == 1 else 538, 224, 62), Color.TRANSPARENT)
	digits = art.bitmap("life/lp_123", Color.RED)
	text = "%d LP" % amount
	horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	add_theme_font_size_override("font_size", 22)
	if plate == null or digits == null:
		add_theme_color_override("font_color", Color("#92d2be") if seat == 0 else Color("#e3bd7d"))
		return
	upper = art.bitmap("life/lp_b_up", Color.RED)
	lower = art.bitmap("life/lp_b_bo", Color.RED)
	low = art.bitmap("life/lp_r_bo")
	custom_minimum_size.y = 57
	add_theme_color_override("font_color", Color.TRANSPARENT)
	resized.connect(queue_redraw)


func _draw() -> void:
	if plate == null or digits == null:
		return
	var factor := minf(size.x / PLATE_SIZE.x, size.y / PLATE_SIZE.y)
	var origin := (size - PLATE_SIZE * factor) * 0.5
	draw_texture_rect(plate, Rect2(origin, PLATE_SIZE * factor), false)
	var amount := text.to_int()
	var fraction := clampf(amount / 8000.0, 0.0, 1.0)
	var is_low := amount < 3000
	# Fill from the bottom right. Damage clears the same path in reverse.
	var blocks := ceili(fraction * TOTAL_BLOCKS)
	var bottom_blocks := mini(blocks, STRIP_BLOCKS)
	var arc_blocks := clampi(blocks - STRIP_BLOCKS, 0, ARC_BLOCKS)
	var top_blocks := maxi(0, blocks - STRIP_BLOCKS - ARC_BLOCKS)
	if arc_blocks > 0:
		var arc := art.life_arc(arc_blocks, is_low)
		if arc != null:
			draw_texture_rect(arc, Rect2(origin + Vector2(3, 2) * factor, Vector2(22, 58) * factor), false)
	for index in range(top_blocks):
		draw_light(upper, origin, factor, 2.0, index, index)
	for index in range(STRIP_BLOCKS - bottom_blocks, STRIP_BLOCKS):
		var red := is_low and low != null
		draw_light(low if red else lower, origin, factor, 52.0, index, 2 + index % 10 if red else index)
	art.draw_glyphs(self, digits, str(amount), "0123456789", Vector2(19, 16),
		origin + Vector2(92, 30) * factor, factor * 0.91)


func draw_light(sprite: Texture2D, origin: Vector2, factor: float, y: float, index: int, source: int) -> void:
	if sprite != null:
		draw_texture_rect_region(sprite, Rect2(origin + Vector2(28 + index * 10, y) * factor,
			Vector2(10, 9) * factor), Rect2(source * 10, 0, 10, 9))
