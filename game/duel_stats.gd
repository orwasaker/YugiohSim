extends Label

const CELL := Vector2(7, 10)
const CAPTION_HEIGHT := 15.0
const STAT_GAP := 2.75
const INACTIVE := Color(0.61, 0.61, 0.61)
const ATTACK_COLORS := {"white": Color.WHITE, "blue": Color("#84dfff"), "red": Color("#ff969c"), "grey": INACTIVE}

var glyphs: Dictionary
var attack_palette := "white"
var defense_palette := "white"
var attack := ""
var defense := ""
var stance := ""
var card_id := 0
var printed_attack := 0
var printed_defense := 0
var base_attack := 0
var base_defense := 0
var entry_animation_active := false


func setup(atlases: Dictionary) -> void:
	glyphs = atlases
	custom_minimum_size.y = CAPTION_HEIGHT
	horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_theme_font_size_override("font_size", 10)
	add_theme_color_override("font_color", Color.TRANSPARENT)
	add_theme_color_override("font_outline_color", Color.TRANSPARENT)
	resized.connect(queue_redraw)


func set_stats(card, position: String, visible_stats: bool) -> void:
	stance = position
	card_id = int(card.id) if visible_stats else 0
	attack = str(int(card.attack)) if visible_stats else ""
	defense = str(int(card.defense)) if visible_stats else ""
	text = attack + " / " + defense if visible_stats else ""
	if visible_stats:
		printed_attack = int(card.get("original_attack", card.attack))
		printed_defense = int(card.get("original_defense", card.defense))
		base_attack = int(card.get("base_attack", printed_attack))
		base_defense = int(card.get("base_defense", printed_defense))
		attack_palette = str(card.get("attack_palette_override", stat_palette(attack.to_int(), base_attack, printed_attack)))
		defense_palette = str(card.get("defense_palette_override", stat_palette(defense.to_int(), base_defense, printed_defense)))
	else:
		attack_palette = "white"
		defense_palette = "white"
	queue_redraw()


static func stat_palette(value: int, base: int, printed: int) -> String:
	if value > base:
		return "blue"
	if value < base:
		return "red"
	return "grey" if base != printed else "white"


func _draw() -> void:
	if attack.is_empty():
		return
	var white: Texture2D = glyphs.get("white")
	var defense_active := stance == "DEF"
	if white == null:
		draw_fallback(defense_active)
		return
	var span := (attack.length() + defense.length() + 1) * CELL.x + STAT_GAP * 2.0
	var factor := minf(1.35, size.x / span)
	var cell := CELL * factor
	var origin := (size - Vector2(span * factor, cell.y)) * 0.5
	var attack_atlas: Texture2D = glyphs.get(attack_palette)
	var defense_atlas: Texture2D = glyphs.get(defense_palette)
	var attack_tint: Color = INACTIVE if defense_active and attack_palette != "grey" else Color.WHITE
	var defense_tint: Color = INACTIVE if not defense_active and defense_palette != "grey" else Color.WHITE
	if attack_atlas == null:
		attack_atlas = white
		attack_tint *= ATTACK_COLORS[attack_palette]
	if defense_atlas == null:
		defense_atlas = white
		defense_tint *= ATTACK_COLORS[defense_palette]
	draw_glyphs(attack, origin, cell, attack_atlas, attack_tint)
	origin.x += attack.length() * cell.x + STAT_GAP * factor
	draw_glyphs("/", origin, cell, white, INACTIVE)
	origin.x += cell.x + STAT_GAP * factor
	draw_glyphs(defense, origin, cell, defense_atlas, defense_tint)


func draw_fallback(defense_active: bool) -> void:
	var font := get_theme_font("font")
	var font_size := get_theme_font_size("font_size")
	var parts := [attack, "/", defense]
	var colors := [ATTACK_COLORS[attack_palette] * (INACTIVE if defense_active and attack_palette != "grey" else Color.WHITE), INACTIVE,
		ATTACK_COLORS[defense_palette] * (INACTIVE if not defense_active and defense_palette != "grey" else Color.WHITE)]
	var width := font.get_string_size(attack + "/" + defense, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
	var origin := Vector2((size.x - width) * 0.5 - STAT_GAP,
		(size.y - font.get_height(font_size)) * 0.5 + font.get_ascent(font_size))
	for index in range(parts.size()):
		var part: String = parts[index]
		draw_string_outline(font, origin, part, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, 3, Color("#152027"))
		draw_string(font, origin, part, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, colors[index])
		origin.x += font.get_string_size(part, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x + STAT_GAP


func draw_glyphs(value: String, origin: Vector2, cell: Vector2, atlas: Texture2D, color: Color) -> void:
	for index in range(value.length()):
		var symbol := value[index]
		var target := Rect2(origin + Vector2(index * cell.x, 0), cell)
		if symbol == "-":
			draw_line(target.get_center() - Vector2(cell.x * 0.32, 0),
				target.get_center() + Vector2(cell.x * 0.32, 0), color, 2.0)
			continue
		var glyph := 10 if symbol == "/" else int(symbol)
		draw_texture_rect_region(atlas, target, Rect2(Vector2(glyph * CELL.x, 0), CELL), color)
