extends Control


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	resized.connect(queue_redraw)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color("#081416"))
	var center := Vector2(size.x * 0.42, size.y * 0.51)
	var reach := size.x * 0.54
	for index in range(22, 0, -1):
		var radius := reach * float(index) / 22.0
		draw_circle(center, radius, Color(0.14, 0.34, 0.31, 0.018), true, -1.0, true)
	for index in range(5):
		draw_arc(center, size.y * (0.27 + index * 0.085), 0, TAU, 160,
			Color(0.54, 0.75, 0.69, 0.065), 1.0, true)
	for index in range(16):
		var angle := TAU * float(index) / 16.0
		var direction := Vector2.from_angle(angle)
		draw_line(center + direction * size.y * 0.61, center + direction * size.y * 0.65,
			Color(0.71, 0.60, 0.39, 0.19), 1.0, true)
	draw_line(Vector2(0, size.y * 0.5), Vector2(size.x, size.y * 0.5), Color("#31534e"), 1.0)
