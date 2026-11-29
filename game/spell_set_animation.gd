extends Control

# Time the flight, landing pause, and ring separately against the set recording.
const VIDEO_FRAME := 1001.0 / 30000.0
const FLIGHT := 6.0 * VIDEO_FRAME
const LAND_HOLD := 3.0 * VIDEO_FRAME
const IMPACT := 19.0 * VIDEO_FRAME
const FLIGHT_DISTANCE := [0.0, 0.45, 0.64, 0.79, 0.91, 0.97, 1.0]
const FLIGHT_SHRINK := [0.0, 0.31, 0.45, 0.55, 0.72, 0.86, 1.0]
const REFERENCE_CARD := Vector2(64, 95)
const CARD_SHADER = preload("res://spell_set_card.gdshader")
const SPARK_SHADER = preload("res://spell_set_sparks.gdshader")
const SPARKS := [
	[-0.49, 0.42, 0.02, 0.71, 4.7], [0.36, 0.31, 0.10, 0.75, 4.1],
	[-0.25, 0.08, 0.18, 0.66, 3.9], [0.48, -0.10, 0.08, 0.67, 4.8],
	[0.02, -0.34, 0.14, 0.70, 4.2], [-0.56, -0.24, 0.24, 0.64, 3.4],
	[0.18, 0.53, 0.30, 0.64, 3.5], [0.58, 0.38, 0.34, 0.60, 3.0],
]

var card := TextureRect.new()
var ring := TextureRect.new()
var shadow := ColorRect.new()
var sparks := ColorRect.new()
var back_buffer := BackBufferCopy.new()
var card_material := ShaderMaterial.new()
var shadow_material := ShaderMaterial.new()
var spark_material := ShaderMaterial.new()
var travel_finished := false
var flipped := false


func play(front: Texture2D, back: Texture2D, ring_texture: Texture2D, stars: Array[Texture2D],
		origin: Vector2, target: Vector2, start_size: Vector2, field_art: TextureRect,
		time_scale: float, hand_time_scale: float, on_departure: Callable) -> void:
	var field_size := field_art.size
	var field_material := field_art.material
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	for part in [shadow, card, ring, sparks]:
		part.mouse_filter = Control.MOUSE_FILTER_IGNORE
	card.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	card.texture = front
	card.rotation = field_art.rotation
	card_material.shader = CARD_SHADER
	card.material = card_material
	shadow_material.shader = CARD_SHADER
	shadow_material.set_shader_parameter("shadow_only", true)
	shadow.material = shadow_material
	ring.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ring.texture = ring_texture
	var region_size := field_size * Vector2(2.4, 2.2)
	sparks.size = region_size
	sparks.position = target - region_size * 0.5
	back_buffer.copy_mode = BackBufferCopy.COPY_MODE_VIEWPORT
	spark_material.shader = SPARK_SHADER
	spark_material.set_shader_parameter("region_size", region_size)
	for index in range(stars.size()):
		spark_material.set_shader_parameter("star_%d" % index, stars[index])
		spark_material.set_shader_parameter("has_star_%d" % index, stars[index] != null)
	sparks.material = spark_material
	for part in [shadow, card, ring, back_buffer, sparks]:
		add_child(part)

	var flight_time := FLIGHT * hand_time_scale
	var impact_start := flight_time + LAND_HOLD
	var duration := impact_start + IMPACT
	var render_frame := func(time: float):
		var q := clampf(time / flight_time, 0.0, 1.0)
		var step := q * (FLIGHT_DISTANCE.size() - 1)
		var previous := mini(floori(step), FLIGHT_DISTANCE.size() - 2)
		var weight := step - previous
		var travel := lerpf(FLIGHT_DISTANCE[previous], FLIGHT_DISTANCE[previous + 1], weight)
		var shrink := lerpf(FLIGHT_SHRINK[previous], FLIGHT_SHRINK[previous + 1], weight)
		var center := origin.lerp(target, travel)
		var extent := start_size.lerp(field_size, shrink)
		var turn := smoothstep(0.14, 0.86, q)
		var width := absf(cos(PI * turn)) if front != back else 1.0
		if turn >= 0.5 and not flipped:
			flipped = true
			card.texture = back
		card.size = extent
		card.pivot_offset = extent * 0.5
		card.position = center - card.pivot_offset
		card.scale = Vector2(maxf(0.01, width), 1.0)
		card.visible = q < 1.0 and width >= 0.08
		if q >= 1.0 and not travel_finished:
			field_art.texture = back
			field_art.material = card_material
		card_material.set_shader_parameter("card_aspect", extent.x / extent.y)
		update_shadow(center, extent * card.scale, 1.0 - travel, field_size.y / REFERENCE_CARD.y)
		update_impact(time - impact_start, target, field_size)
		if not travel_finished and on_departure.is_valid():
			on_departure.call(q)
		travel_finished = q >= 1.0
	render_frame.call(0.0)
	var timeline := create_tween()
	timeline.tween_method(render_frame, 0.0, duration, duration * time_scale)
	await timeline.finished
	field_art.material = field_material


func update_shadow(center: Vector2, extent: Vector2, depth: float, pixel_scale: float) -> void:
	shadow.visible = depth > 0.0
	if not shadow.visible:
		return
	var blur := depth * 10.0 * pixel_scale
	shadow.size = extent + Vector2.ONE * blur * 3.0
	shadow.position = center + Vector2(0.0, depth * 7.0 * pixel_scale) - shadow.size * 0.5
	shadow_material.set_shader_parameter("shadow_frame", shadow.size)
	shadow_material.set_shader_parameter("shadow_size", extent)
	shadow_material.set_shader_parameter("shadow_blur", maxf(0.01, blur * 0.5))


func update_impact(time: float, center: Vector2, field_size: Vector2) -> void:
	var active := time >= 0.0 and time < IMPACT
	ring.visible = active and ring.texture != null
	sparks.visible = active
	back_buffer.visible = active
	if not active:
		card_material.set_shader_parameter("illumination", 0.0)
		return
	var u := time / IMPACT
	var light := 0.08 * smoothstep(0.0, 0.24, u) * (1.0 - smoothstep(0.6, 0.96, u))
	card_material.set_shader_parameter("illumination", light)
	var frame := time / VIDEO_FRAME
	var spread := clampf((frame - 8.5) / 10.5, 0.0, 1.0)
	var diameter := field_size.x * lerpf(1.60, 3.05, spread)
	if ring.texture != null:
		ring.size = ring.texture.get_size() * (diameter / ring.texture.get_width())
	ring.pivot_offset = ring.size * 0.5
	ring.position = center - ring.pivot_offset
	ring.rotation = card.rotation + deg_to_rad(minf(frame, 7.0) * 5.0 + maxf(frame - 7.0, 0.0) * 10.5)
	ring.modulate.a = 0.84 * smoothstep(0.0, 0.35, u) * (1.0 - smoothstep(0.60, 1.0, u))

	var point_scale := field_size / REFERENCE_CARD
	var points := PackedVector4Array()
	for spark in SPARKS:
		var v := (u - float(spark[2])) / float(spark[3])
		if v <= 0.0 or v >= 1.0:
			points.append(Vector4.ZERO)
			continue
		var sine := sin(PI * v)
		var alpha := pow(sine, 1.25) * (1.0 - 0.24 * u)
		var offset := Vector2(float(spark[0]), float(spark[1])) * field_size
		offset += Vector2(sin(v * 2.4 + float(spark[0])) * 2.0, -v * 22.0) * point_scale
		var position_in_region := sparks.size * 0.5 + offset
		var radius := float(spark[4]) * (0.7 + 0.3 * sine) * point_scale.y
		points.append(Vector4(position_in_region.x, position_in_region.y, radius, alpha))
	spark_material.set_shader_parameter("sparks", points)
