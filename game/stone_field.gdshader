shader_type canvas_item;
render_mode unshaded;

float hash_point(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float stone_noise(vec2 point) {
	vec2 cell = floor(point);
	vec2 f = fract(point);
	vec2 blend = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(hash_point(cell), hash_point(cell + vec2(1.0, 0.0)), blend.x),
		mix(hash_point(cell + vec2(0.0, 1.0)), hash_point(cell + vec2(1.0, 1.0)), blend.x),
		blend.y
	);
}

float carved(float shape, float size) {
	return 1.0 - smoothstep(0.0, size, abs(shape));
}

void fragment() {
	vec2 p = UV * vec2(8.0, 5.0);
	float broad = stone_noise(p * 0.7);
	float grain = stone_noise(p * 23.0) * 0.07 + stone_noise(p * 5.5) * 0.13;
	float fold = p.x * 0.57 + p.y * 0.67 + broad * 2.3 + stone_noise(p * 2.0) * 0.47;
	float vein = 1.0 - smoothstep(0.0, 0.19, abs(sin(fold * 3.6)));
	float vein_detail = 1.0 - smoothstep(0.01, 0.115, abs(sin(fold * 7.7 + 0.6)));
	vec3 dark_stone = vec3(0.18, 0.28, 0.27);
	vec3 light_stone = vec3(0.44, 0.49, 0.36);
	vec3 stone = mix(dark_stone, light_stone, broad * 0.8 + grain);
	stone -= vec3(0.19, 0.22, 0.18) * vein * (0.28 + grain);
	stone += vec3(0.14, 0.12, 0.07) * vein_detail * (0.26 + grain);
	vec2 center = (UV - vec2(0.5)) * vec2(1.58, 1.0);
	float radius = length(center);
	float mosaic = carved(radius - 0.22, 0.003) + carved(radius - 0.25, 0.002);
	float diamond = carved(abs(center.x) + abs(center.y) - 0.27, 0.003);
	stone += vec3(0.23, 0.17, 0.075) * (mosaic * 0.32 + diamond * 0.47);
	stone = mix(stone, stone * vec3(0.71, 0.87, 0.90), smoothstep(0.29, 0.88, radius));
	COLOR = vec4(stone, 1.0);
}
