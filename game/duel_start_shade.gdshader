shader_type canvas_item;
render_mode unshaded;

#include "res://duel_shade_mask.gdshaderinc"

uniform float coverage : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	COLOR.a *= duel_shade_mask(UV.y, coverage);
}
