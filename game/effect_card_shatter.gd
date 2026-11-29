extends Node2D

const GRID := Vector2i(25, 34)

var face: Texture2D
var fragment_size: Vector2
var source_size: Vector2
var origins := PackedVector2Array()
var velocities := PackedVector2Array()
var lifetimes := PackedFloat32Array()
var flash: Sprite2D
var card_span: float
var progress := 0.0


func setup(texture: Texture2D, card_size: Vector2, shine: Texture2D) -> void:
	face = texture
	fragment_size = card_size / Vector2(GRID)
	card_span = maxf(card_size.x, card_size.y)
	source_size = face.get_size() / Vector2(GRID)
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(position)
	for y in range(GRID.y):
		for x in range(GRID.x):
			var cell := Vector2(x, y)
			var center := (cell + Vector2(0.5, 0.5)) / Vector2(GRID) - Vector2(0.5, 0.5)
			var jitter := Vector2(rng.randf_range(-0.45, 0.45), rng.randf_range(-0.45, 0.45)) * fragment_size
			origins.append(center * card_size + jitter)
			var direction := center.normalized().rotated(rng.randf_range(-0.85, 0.85))
			velocities.append(direction * card_span * rng.randf_range(0.22, 1.42))
			lifetimes.append(rng.randf_range(0.58, 1.0))
	if shine != null:
		flash = Sprite2D.new()
		flash.texture = shine
		flash.show_behind_parent = true
		var additive := CanvasItemMaterial.new()
		additive.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
		flash.material = additive
		add_child(flash)


func set_progress(value: float) -> void:
	progress = value
	if flash != null:
		var bloom := smoothstep(0.0, 0.42, progress)
		var intensity := (0.83 + bloom * 0.17) * (1.0 - smoothstep(0.38, 0.99, progress))
		flash.scale = Vector2.ONE * (card_span / flash.texture.get_height()) * lerpf(1.05, 1.65, bloom)
		flash.self_modulate = Color(1.65, 1.65, 1.65, intensity)
	queue_redraw()


func _draw() -> void:
	if face == null:
		return
	var travel := 1.0 - pow(1.0 - progress, 1.3)
	var size_now := fragment_size * lerpf(0.98, 0.56, progress)
	for index in range(origins.size()):
		var end := lifetimes[index]
		if progress >= end:
			continue
		var opacity := 1.0 - smoothstep(end - 0.22, end, progress)
		var point := origins[index] + velocities[index] * travel - size_now * 0.5
		@warning_ignore("integer_division")
		var cell := Vector2(index % GRID.x, index / GRID.x)
		draw_texture_rect_region(face, Rect2(point, size_now), Rect2(cell * source_size, source_size),
			Color(1.0, 1.0, 1.0, opacity))
