shader_type canvas_item;
render_mode unshaded, blend_add;

void fragment() {
	// Follow the bitmap's diagonal centerline so widening the beam keeps its slant.
	float centerline = mix(0.69, 0.27, UV.y);
	float source_x = (UV.x - 0.5) * 1.35 + 0.5;
	source_x = centerline + (source_x - centerline) / 1.45;
	COLOR = (source_x >= 0.0 && source_x <= 1.0)
		? texture(TEXTURE, vec2(source_x, UV.y)) : vec4(0.0);
}
