shader_type canvas_item;
render_mode unshaded;

#include "res://duel_shade_mask.gdshaderinc"

uniform float illumination;
uniform vec3 glow_tint = vec3(0.94, 0.99, 1.0);
uniform float shade_coverage = 1.0;
uniform float shade_span = 1.0;

void fragment() {
	// Wash out the printed art while keeping the card's original silhouette.
	COLOR.rgb = mix(COLOR.rgb, glow_tint, illumination);
	if (shade_coverage < 1.0) {
		float viewport_y = 0.5 + (UV.y - 0.5) * shade_span;
		COLOR.a *= duel_shade_mask(viewport_y, shade_coverage);
	}
}
