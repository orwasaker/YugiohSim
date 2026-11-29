extends Control

const CURSOR_SCALE := 1.75
const CLICK_POSE_MS := 133
const RING_DELAY := 0.066
const RING_DURATION := 0.5
const HOTSPOTS := {
	"default": Vector2(8, 14), "pressed": Vector2(5, 11),
	"surrender": Vector2(44, 15),
}
const FILES := {
	"default": "cursor00", "pressed": "cursor01", "attack": "cursor_e_atk",
	"summon": "cursor_e_summon", "set": "cursor_e_set", "activate": "cursor_e_act",
	"attack_position": "cursor_e_setatk",
	"defense_position": "cursor_e_setdef", "flip_summon": "cursor_e_flip",
	"draw": "cursor_e_draw", "surrender": "cursor_e_surrender",
}

var textures := {}
var ring_texture: Texture2D
var active := false
var context := ""
var displayed_shape := ""
var pressed_until := 0
var game_speed := 1.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	z_index = 20
	var project := ProjectSettings.globalize_path("res://").trim_suffix("/")
	var root := project.get_base_dir().path_join(".reference/cursor")
	for shape in FILES:
		var sprite := load_cursor_bitmap(root.path_join(FILES[shape] + ".bmp"), CURSOR_SCALE)
		if sprite != null:
			textures[shape] = sprite
	ring_texture = load_cursor_bitmap(root.path_join("cursor_pow.bmp"))


func load_cursor_bitmap(path: String, sprite_scale := 1.0) -> Texture2D:
	# These BMPs are top-down 32-bit bitfields. Read their BGRA bytes verbatim
	# before swapping channels so the original alpha survives.
	var bytes := FileAccess.get_file_as_bytes(path)
	if bytes.size() < 70 or bytes[0] != 66 or bytes[1] != 77:
		return null
	var offset := bytes.decode_u32(10)
	var width := bytes.decode_s32(18)
	var height := -bytes.decode_s32(22)
	if (offset < 70 or width < 1 or width > 128 or height < 1 or height > 128
			or bytes.decode_u16(28) != 32 or bytes.decode_u32(30) != 3
			or bytes.decode_u32(54) != 0x00ff0000 or bytes.decode_u32(58) != 0x0000ff00
			or bytes.decode_u32(62) != 0x000000ff or bytes.decode_u32(66) != 0xff000000):
		return null
	var end := offset + width * height * 4
	if end > bytes.size():
		return null
	var rgba := bytes.slice(offset, end)
	for index in range(0, rgba.size(), 4):
		var blue := rgba[index]
		rgba[index] = rgba[index + 2]
		rgba[index + 2] = blue
	var sprite := Image.create_from_data(width, height, false, Image.FORMAT_RGBA8, rgba)
	if sprite_scale != 1.0:
		sprite.resize(roundi(width * sprite_scale), roundi(height * sprite_scale), Image.INTERPOLATE_LANCZOS)
	return ImageTexture.create_from_image(sprite)


func set_active(enabled: bool) -> void:
	active = enabled
	if not active:
		context = ""
		pressed_until = 0
		for ring in get_children():
			ring.hide()
			ring.queue_free()
	update_shape()


func _exit_tree() -> void:
	set_active(false)


func set_context(shape: String) -> void:
	context = shape
	update_shape()


func _process(_delta: float) -> void:
	if active and pressed_until != 0 and (DuelAnimationClock.now_usec() / 1000.0) >= pressed_until:
		pressed_until = 0
		update_shape()


func update_shape() -> void:
	var shape := ""
	if active:
		shape = context
		if not textures.has(shape):
			shape = "pressed" if pressed_until != 0 and textures.has("pressed") else "default"
	if shape == displayed_shape:
		return
	displayed_shape = shape
	var sprite: Texture2D = textures.get(shape)
	var hotspot := Vector2.ZERO
	if sprite != null:
		var original: Vector2 = HOTSPOTS.get(shape, HOTSPOTS["default"])
		hotspot = (original * CURSOR_SCALE).round()
	for native_shape in [Input.CURSOR_ARROW, Input.CURSOR_POINTING_HAND]:
		Input.set_custom_mouse_cursor(sprite, native_shape, hotspot)


func click(point: Vector2) -> void:
	pressed_until = roundi(DuelAnimationClock.now_usec() / 1000.0) + roundi(CLICK_POSE_MS / game_speed)
	update_shape()
	if ring_texture == null:
		return
	var ring := TextureRect.new()
	ring.name = "DuelClickRing"
	ring.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ring.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ring.texture = ring_texture
	ring.size = ring_texture.get_size() / get_screen_transform().get_scale().abs()
	ring.pivot_offset = ring.size * 0.5
	ring.position = point - ring.pivot_offset
	ring.scale = Vector2.ONE * 0.02
	ring.hide()
	add_child(ring)
	var ripple := ring.create_tween()
	ripple.set_speed_scale(game_speed)
	ripple.tween_interval(RING_DELAY)
	ripple.tween_callback(ring.show)
	ripple.tween_property(ring, "scale", Vector2.ONE, RING_DURATION)
	ripple.parallel().tween_property(ring, "modulate:a", 0.0, RING_DURATION)
	ripple.tween_callback(ring.queue_free)
