shader_type canvas_item;
render_mode unshaded;

uniform float sweep_progress = 0.0;
uniform float strength = 0.0;

void fragment() {
	float sweep = mix(-0.23, 1.40, sweep_progress);
	float band = 1.0 - smoothstep(0.10, 0.29, abs(UV.x + UV.y * 0.17 - sweep));
	COLOR.rgb = mix(COLOR.rgb, vec3(1.0, 0.99, 0.77), band * strength);
}
