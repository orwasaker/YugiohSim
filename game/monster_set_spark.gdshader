shader_type canvas_item;
render_mode unshaded, blend_add;

void fragment() {
	COLOR.rgb = vec3(dot(COLOR.rgb, vec3(0.30, 0.59, 0.11)));
}
