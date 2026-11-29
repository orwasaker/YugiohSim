extends Control

var art
var required := 1
var amount := 0
var shown := 0.0
var unit := "Level"
var empty_star: Texture2D
var full_star: Texture2D
var upper: Texture2D
var lower: Texture2D
var digits: Texture2D

func setup(source, requirement: Dictionary) -> void:
	art = source
	required = maxi(1, int(requirement.get("required", 1)))
	unit = str(requirement.get("unit", "Level"))
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	empty_star = load_star("level2")
	full_star = load_star("level")
	upper = art.bitmap("life/lp_b_up", Color.RED)
	lower = art.bitmap("life/lp_b_bo", Color.RED)
	digits = art.bitmap("life/lp_123", Color.RED)
	set_amount(int(requirement.get("mandatory_total", 0)))

func load_star(name: String) -> Texture2D:
	for path in ["dialog/" + name, "detail/" + name, "effect/" + name, name]:
		var texture: Texture2D = art.bitmap(path, Color.BLUE)
		if texture != null:
			return texture
	return null

func set_amount(value: int) -> void:
	amount = maxi(0, value)
	queue_redraw()

func _process(delta: float) -> void:
	if not is_equal_approx(shown, float(amount)):
		shown = move_toward(shown, float(amount), delta * maxf(1.0, required * 5.0))
		queue_redraw()

func _draw() -> void:
	if unit == "Level":
		var stride := minf(24.0, size.x / required)
		for index in range(required):
			var center := Vector2(size.x * 0.5 + (index - (required - 1) * 0.5) * stride, 18)
			var filled := shown >= index + 0.99
			var texture := full_star if filled else empty_star
			if texture != null:
				draw_texture_rect(texture, Rect2(center - Vector2(10,10), Vector2(20,20)), false)
			else:
				var points := PackedVector2Array()
				for j in range(10):
					var angle := -PI/2 + j * PI/5
					points.append(center + Vector2(cos(angle),sin(angle)) * (9.0 if j%2==0 else 4.0))
				draw_colored_polygon(points, Color("#ffcf50") if filled else Color("#52616e"))
		return
	var current := str(roundi(shown))
	var target := str(required)
	var font := ThemeDB.fallback_font
	var text := current + "/" + target + " ATK"
	if digits != null:
		var width := (current.length() + target.length()) * 14.0 + 43.0
		var left := (size.x - width) * 0.5
		art.draw_glyphs(self, digits, current, "0123456789", Vector2(19,16), Vector2(left+current.length()*7, 9), 14.0/19.0)
		left += current.length()*14
		draw_string(font, Vector2(left, 14), "/", HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color.WHITE)
		left += 9
		art.draw_glyphs(self, digits, target, "0123456789", Vector2(19,16), Vector2(left+target.length()*7,9), 14.0/19.0)
		draw_string(font, Vector2(left+target.length()*14+3,14), "ATK", HORIZONTAL_ALIGNMENT_LEFT,-1,13,Color.WHITE)
	else:
		draw_string(font, Vector2((size.x-font.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,14).x)*0.5,15),text)
	# One centered horizontal strip, using a single consistent LP sprite.
	# Keep the empty track continuous and clip the last segment to the
	# precise contribution rather than rounding down to a whole block.
	const BLOCKS := 24
	const CELL := 10.0
	var width := minf(240.0, size.x - 20.0)
	var scale_factor := width / (BLOCKS * CELL)
	var origin := Vector2((size.x - width) * 0.5, 23)
	var height := 9.0 * scale_factor
	draw_rect(Rect2(origin, Vector2(width, height)), Color("#111c26"))
	var progress := clampf(shown / required, 0.0, 1.0) * BLOCKS
	for index in range(BLOCKS):
		var fraction := clampf(progress - index, 0.0, 1.0)
		if fraction <= 0.0:
			break
		var cell_width := CELL * scale_factor
		var rect := Rect2(origin + Vector2(index * cell_width, 0), Vector2(cell_width * fraction, height))
		var texture := upper if upper != null else lower
		if texture != null:
			draw_texture_rect_region(texture, rect, Rect2((index % 12) * CELL, 0, CELL * fraction, 9))
		else:
			draw_rect(rect, Color("#47adff"))
	draw_rect(Rect2(origin, Vector2(width, height)), Color("#657d91"), false, 1.0)
