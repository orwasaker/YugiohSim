extends TextureRect

enum Message {
	NONE, NEED_TRIBUTE, SET_THIS_TURN, NORMAL_SUMMON_USED, POSITION_LOCKED,
	ACTIVATION_CONDITIONS, NORMAL_SPELL_IN_BATTLE, SUMMON_IN_BATTLE, POSITION_IN_BATTLE,
	ATTACK_FINISHED, INVALID_TARGET, NO_EQUIP_TARGET, MONSTER_ZONES_FULL,
	BACKROW_FULL, SPECIAL_SUMMON_CONDITIONS, FUSION_MATERIALS, SET_TRAP_IN_BATTLE,
}

const TYPE_RITUAL := 0x80
const TYPE_QUICKPLAY := 0x10000
const TYPE_FIELD := 0x80000
const TYPE_SPECIAL_SUMMON := 0x2000000
const NORMAL_SPELL := 0x2
const SWORD_OF_DEEP_SEATED := 98495314
const POLYMERIZATION := 24094653
const TARGET_ACTIONS := ["attack_target", "effect_target", "effect_group", "equip_target", "grave_target"]
const BANNER_DIRECTORY := ".reference/k/duel/help"

var anchor: Control
var source_tile: Control
var entrance: Tween
var textures := {}


func _ready() -> void:
	name = "CardActionHelp"
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	z_index = 6
	hide()


func show_message(message: int, tile: Control, game_speed: float) -> void:
	var picture := banner_texture(message)
	if picture == null or (visible and source_tile == tile and texture == picture):
		return
	dismiss()
	source_tile = tile
	anchor = tile.find_child("CardArt", true, false) as Control
	if anchor == null:
		anchor = tile
	texture = picture
	size = picture.get_size()
	pivot_offset = size * 0.5
	scale = Vector2(1.0, 0.04)
	reposition()
	show()
	entrance = create_tween()
	entrance.set_speed_scale(game_speed)
	entrance.tween_property(self, "scale:y", 1.0, 0.20).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


func dismiss() -> void:
	if entrance != null and entrance.is_valid():
		entrance.kill()
	hide()
	anchor = null
	source_tile = null


func leave_card(tile: Control) -> void:
	if tile == source_tile:
		dismiss()


func pointer_moved(point: Vector2) -> void:
	if is_instance_valid(anchor):
		var local := anchor.get_global_transform_with_canvas().affine_inverse() * point
		if not Rect2(Vector2.ZERO, anchor.size).has_point(local):
			dismiss()


func _process(_delta: float) -> void:
	if visible and is_instance_valid(anchor):
		reposition()


func reposition() -> void:
	var parent := get_parent() as Control
	var transform := parent.get_global_transform_with_canvas().affine_inverse() * anchor.get_global_transform_with_canvas()
	var center := transform * (anchor.size * 0.5)
	var height := absf(transform.x.y * anchor.size.x) + absf(transform.y.y * anchor.size.y)
	position = Vector2(clampf(center.x - size.x * 0.5, 0.0, maxf(0.0, parent.size.x - size.x)),
		maxf(0.0, center.y - height * 0.5 - size.y - 3.0)).round()


func banner_texture(message: int) -> Texture2D:
	if textures.has(message):
		return textures[message]
	var workspace := ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir()
	var path := workspace.path_join(BANNER_DIRECTORY).path_join("help%02d_e.bmp" % message)
	var bmp := FileAccess.get_file_as_bytes(path)
	if bmp.size() < 54:
		return null
	# The supplied 32-bit BMPs include useful alpha even when stored as BI_RGB.
	var start := bmp.decode_u32(10)
	var width := bmp.decode_s32(18)
	var height := bmp.decode_s32(22)
	if width <= 0 or height <= 0 or bmp.decode_u16(28) != 32 or start + width * height * 4 > bmp.size():
		return null
	var pixels := PackedByteArray()
	pixels.resize(width * height * 4)
	for row in range(height):
		for col in range(width):
			var source := start + ((height - row - 1) * width + col) * 4
			var target := (row * width + col) * 4
			pixels[target] = bmp[source + 2]
			pixels[target + 1] = bmp[source + 1]
			pixels[target + 2] = bmp[source]
			pixels[target + 3] = bmp[source + 3]
	var picture := ImageTexture.create_from_image(Image.create_from_data(width, height, false, Image.FORMAT_RGBA8, pixels))
	textures[message] = picture
	return picture


static func reason(snapshot: Dictionary, location: Array, card) -> int:
	var prompt = snapshot.get("prompt")
	if prompt == null or snapshot.get("result") != null:
		return Message.NONE
	var seat := int(location[0])
	var zone := int(location[1])
	var slot := int(location[2])
	var row: Array = snapshot.board[seat] if zone == 4 else (snapshot.spells[seat] if zone == 8 else [])
	var field_card: Dictionary = {}
	for item in row:
		if int(item.slot) == slot:
			field_card = item
			break
	if card == null and field_card.is_empty():
		return Message.NONE
	if prompt.actions.any(func(choice): return choice.action in TARGET_ACTIONS):
		return Message.INVALID_TARGET if zone in [4, 8] else Message.NONE
	if seat != 0:
		return Message.NONE
	var phase := str(snapshot.phase[0])
	var battle := phase == "battle"
	var idle := int(prompt.kind) == 11
	var flags := int(card.get("type_flags", 0)) if card != null else 0
	var trap := card != null and bool(card.get("trap", false))
	var spell := card != null and bool(card.get("spell", false))
	if zone == 4:
		if battle and int(prompt.kind) == 10:
			return Message.ATTACK_FINISHED if bool(field_card.get("attacked", false)) else Message.POSITION_IN_BATTLE
		if idle and (bool(field_card.get("position_locked", false)) or bool(field_card.get("attacked", false))):
			return Message.POSITION_LOCKED
		return Message.NONE
	if zone == 8:
		if bool(field_card.get("face_up", false)) or not (idle or battle or int(prompt.kind) == 16):
			return Message.NONE
		if bool(field_card.get("set_this_turn", false)) and (trap or flags & TYPE_QUICKPLAY):
			return Message.SET_THIS_TURN
		if battle and flags == NORMAL_SPELL:
			return Message.NORMAL_SPELL_IN_BATTLE
		return spell_failure(snapshot, card) if spell or trap else Message.NONE
	if zone != 2 or not (idle or (battle and int(prompt.kind) == 10)):
		return Message.NONE
	if spell or trap:
		if battle and trap:
			return Message.SET_TRAP_IN_BATTLE
		if battle and flags == NORMAL_SPELL:
			return Message.NORMAL_SPELL_IN_BATTLE
		if idle and not flags & TYPE_FIELD and snapshot.spells[0].filter(func(item): return int(item.slot) < 5).size() >= 5:
			return Message.BACKROW_FULL
		return spell_failure(snapshot, card)
	if battle:
		return Message.SUMMON_IN_BATTLE
	var level := int(card.get("level", 0))
	var monsters: Array = snapshot.board[0]
	var special_only := bool(flags & (TYPE_RITUAL | TYPE_SPECIAL_SUMMON))
	if monsters.filter(func(item): return int(item.slot) < 5).size() >= 5 and (level <= 4 or special_only):
		return Message.MONSTER_ZONES_FULL
	if special_only:
		return Message.SPECIAL_SUMMON_CONDITIONS
	if bool(snapshot.get("normal_placement_used", false)) and not bool(snapshot.get("debug_mode", false)):
		return Message.NORMAL_SUMMON_USED
	if level >= 5:
		var required_units := 4 if level >= 7 else 2
		var units := monsters.size() * 2
		if snapshot.get("native_house_rules", {}).get("grave_tribute", false):
			var grave_units: Array[int] = []
			for material in snapshot.grave[0]:
				var material_type := int(material.get("type_flags", 0))
				if material_type & 7:
					grave_units.append(2 if material_type & 1 else 1)
			grave_units.sort()
			for index in range(mini(4, grave_units.size())):
				units += grave_units[grave_units.size() - index - 1]
		if units < required_units:
			return Message.NEED_TRIBUTE
	return Message.NONE


static func spell_failure(snapshot: Dictionary, card: Dictionary) -> int:
	var code := int(card.id)
	if code == SWORD_OF_DEEP_SEATED:
		var monsters: Array = snapshot.board[0] + snapshot.board[1]
		if not monsters.any(func(monster): return bool(monster.face_up)):
			return Message.NO_EQUIP_TARGET
	if code == POLYMERIZATION and snapshot.board[0].is_empty() and not snapshot.hand.any(
			func(item): return bool(int(item.get("type_flags", 0)) & 1)):
		return Message.FUSION_MATERIALS
	return Message.ACTIVATION_CONDITIONS
