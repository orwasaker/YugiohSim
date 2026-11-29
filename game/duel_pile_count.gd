extends Label

const DuelArt = preload("res://duel_art.gd")
const CELL := Vector2(6, 8)

var art: DuelArt
var digits: Texture2D
var display_count := true


func setup(source: DuelArt, amount: int, show_count: bool) -> void:
	art = source
	display_count = show_count
	digits = art.bitmap("font/duel_fonts", Color("#8db328"))
	text = str(amount)
	horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_theme_font_size_override("font_size", 14)
	if digits == null:
		add_theme_color_override("font_color", Color("#eee9d9"))
		add_theme_color_override("font_outline_color", Color("#0d191b"))
		add_theme_constant_override("outline_size", 5)
	else:
		add_theme_color_override("font_color", Color.TRANSPARENT)
		texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	custom_minimum_size.y = get_minimum_size().y
	set_amount(amount)


func set_amount(amount: int) -> void:
	text = str(amount) if display_count and amount > 0 else ""
	queue_redraw()


func _draw() -> void:
	if digits != null:
		var screen := get_screen_transform()
		var screen_scale := screen.get_scale().abs()
		var pixel_scale := maxf(1.0, floorf(minf(screen_scale.x, screen_scale.y)))
		var half_size := Vector2(CELL.x * text.length(), CELL.y) * pixel_scale * 0.5
		var top_left := (screen * (size * 0.5) - half_size).round()
		draw_set_transform_matrix(screen.affine_inverse())
		art.draw_glyphs(self, digits, text, "0123456789", CELL, top_left + half_size, pixel_scale)
