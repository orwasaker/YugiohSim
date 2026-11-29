shader_type canvas_item;
render_mode unshaded, blend_add;

uniform float flash_strength = 1.0;
uniform float rim_softness = 0.0;
varying float wave_opacity;

void vertex() {
	wave_opacity = COLOR.a;
}

void fragment() {
	float radius = length(UV - vec2(0.5));
	float rim = smoothstep(mix(0.445, 0.413, rim_softness), 0.468, radius)
		- smoothstep(0.471, mix(0.488, 0.499, rim_softness), radius);
	float halo = smoothstep(0.370, 0.463, radius) - smoothstep(0.471, 0.496, radius);
	float wash = 1.0 - smoothstep(0.42, 0.485, radius);
	float rim_strength = mix(0.37, 0.20, rim_softness);
	vec3 edge_light = vec3(1.0, 0.67, 0.90) * (rim_strength * rim + 0.28 * halo + 0.06 * wash);
	vec3 spokes = COLOR.rgb * COLOR.a * (0.37 * flash_strength);
	COLOR = vec4(spokes + edge_light * wave_opacity, 1.0);
}
