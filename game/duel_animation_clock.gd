class_name DuelAnimationClock
extends RefCounted

static var updated_at := 0
static var animation_time := 0
static var paused := false


static func now_usec() -> int:
	if paused:
		return animation_time
	return animation_time + roundi((Time.get_ticks_usec() - updated_at) * Engine.time_scale)


static func set_speed(multiplier: float) -> void:
	var now := Time.get_ticks_usec()
	if not paused:
		animation_time += roundi((now - updated_at) * Engine.time_scale)
	updated_at = now
	Engine.time_scale = multiplier


static func set_paused(value: bool) -> void:
	if paused == value:
		return
	animation_time = now_usec()
	updated_at = Time.get_ticks_usec()
	paused = value


static func next_frame(tree: SceneTree) -> void:
	await tree.process_frame
	while tree.paused:
		await tree.process_frame
