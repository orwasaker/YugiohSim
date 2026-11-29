shader_type canvas_item;
render_mode unshaded, blend_mix;

void fragment() {
	float luminance = dot(COLOR.rgb, vec3(0.2126, 0.7152, 0.0722));
	COLOR.a *= smoothstep(0.02, 0.76, luminance);
}
