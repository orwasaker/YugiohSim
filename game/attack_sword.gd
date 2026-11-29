extends Control

const READY_OPACITY := 0.55

var targeting := false
var ready_angle := 0.0
var aim_angle := 0.0
var blade_texture: Texture2D
var contact_texture: Texture2D
var embedded := false


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_process(targeting)
	resized.connect(queue_redraw)


func set_targeting(active: bool) -> void:
	targeting = active
	self_modulate.a = 1.0 if active else READY_OPACITY
	set_process(active)
	if active:
		aim_at(get_local_mouse_position(), 1.0)
	else:
		aim_angle = ready_angle
	queue_redraw()


func _process(delta: float) -> void:
	aim_at(get_local_mouse_position(), minf(1.0, delta * 25.0))


func aim_at(cursor: Vector2, weight: float) -> void:
	var direction := cursor - size * 0.5
	if direction.length_squared() > 4.0:
		aim_angle = lerp_angle(aim_angle, direction.angle() + PI * 0.5, weight)
		queue_redraw()


func _draw() -> void:
	var scale_factor := minf(size.x, size.y) / 86.0
	draw_set_transform(size * 0.5, aim_angle, Vector2.ONE * scale_factor)
	var sprite := contact_texture if embedded and contact_texture != null else blade_texture
	if sprite != null:
		draw_texture(sprite, -sprite.get_size() * 0.5)
		return
	var blade := PackedVector2Array([
		Vector2(-5, 12), Vector2(-5, -19), Vector2(0, -33), Vector2(5, -19),
		Vector2(5, 12),
	])
	draw_line(Vector2(0, 12), Vector2(0, 28), Color("#251813"), 8.0, true)
	draw_line(Vector2(0, 15), Vector2(0, 26), Color("#8e613f"), 4.0, true)
	for y in range(17, 27, 4):
		draw_line(Vector2(-2, y), Vector2(2, y + 1), Color("#c9965e"), 1.0, true)
	draw_circle(Vector2(0, 28), 4.0, Color("#e4b56b"), true, -1.0, true)
	draw_colored_polygon(blade, Color("#f0f7ed") if targeting else Color("#dce7e6"))
	draw_colored_polygon(PackedVector2Array([
		Vector2(0, -33), Vector2(5, -19), Vector2(5, 12), Vector2(0, 12),
	]), Color("#a8c5c6") if targeting else Color("#8da9af"))
	draw_polyline(blade + PackedVector2Array([blade[0]]), Color("#172a31"), 1.6, true)
	var crossguard := PackedVector2Array([
		Vector2(-13, 10), Vector2(-7, 12), Vector2(7, 12), Vector2(13, 10),
		Vector2(11, 16), Vector2(-11, 16),
	])
	draw_colored_polygon(crossguard, Color("#ffe4a2") if targeting else Color("#d0ac64"))
	draw_polyline(crossguard + PackedVector2Array([crossguard[0]]), Color("#403024"), 1.4, true)
