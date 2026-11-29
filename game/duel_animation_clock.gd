class_name DuelAnimationClock
extends RefCounted

static var updated_at := 0
static var animation_time := 0


static func now_usec() -> int:
	return animation_time + roundi((Time.get_ticks_usec() - updated_at) * Engine.time_scale)


static func set_speed(multiplier: float) -> void:
	var now := Time.get_ticks_usec()
	animation_time += roundi((now - updated_at) * Engine.time_scale)
	updated_at = now
	Engine.time_scale = multiplier
