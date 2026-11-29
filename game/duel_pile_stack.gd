extends Control

const DuelArt = preload("res://duel_art.gd")
const FACE_SIZE := Vector2(50, 72)
const EDGE := Vector2(10, 10)
const SPRITE_SIZE := FACE_SIZE + EDGE

var face: TextureRect
var layers: NinePatchRect
var shadow: NinePatchRect
var seat := 0
var is_grave := false
var count := 0


func setup(source: DuelArt, top_card: TextureRect, player: int, grave: bool) -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	face = top_card
	seat = player
	is_grave = grave
	if not grave:
		shadow = make_patch(source.bitmap("card/deck_shadow", Color.WHITE), 0)
		shadow.modulate = Color(0.45, 0.50, 0.60, 0.51)
	layers = make_patch(source.bitmap("card/grave" if grave else "card/deck"), 0 if grave else player * SPRITE_SIZE.x)
	if grave and seat == 0:
		layers.rotation = PI
	face.resized.connect(fit_stack)
	face.item_rect_changed.connect(fit_stack)


func make_patch(sprite: Texture2D, x: float) -> NinePatchRect:
	var patch := NinePatchRect.new()
	patch.mouse_filter = Control.MOUSE_FILTER_IGNORE
	patch.texture = sprite
	patch.region_rect = Rect2(Vector2(x, 0), SPRITE_SIZE)
	for side in [SIDE_LEFT, SIDE_TOP, SIDE_RIGHT, SIDE_BOTTOM]:
		patch.set_patch_margin(side, 10)
	patch.draw_center = false
	add_child(patch)
	return patch


func set_count(amount: int) -> void:
	count = amount
	fit_stack()


func fit_stack() -> void:
	visible = count > 1 and face.size.x > 0.0 and face.size.y > 0.0
	if not visible:
		return
	var factor := clampf((count - 1) / 50.0, 0.0, 1.0)
	var pixel_scale := face.size / FACE_SIZE * factor
	var depth := EDGE * pixel_scale
	layers.scale = pixel_scale
	layers.size = (face.size + depth) / pixel_scale
	if is_grave:
		layers.position = face.position + (face.size + Vector2(depth.x, 0) if seat == 0 else Vector2(-depth.x, 0))
	else:
		layers.position = face.position - (Vector2(depth.x, 0) if seat == 0 else Vector2.ZERO)
	if shadow != null:
		# Keep the long side of the shadow tucked under the pile. The supplied
		# diagonal corner shows where the shadow extends past the foot.
		shadow.scale = pixel_scale * Vector2(0.35, 0.76)
		shadow.size = (face.size + depth) / shadow.scale
		shadow.position = layers.position + depth * Vector2(0.18, 0.62)
