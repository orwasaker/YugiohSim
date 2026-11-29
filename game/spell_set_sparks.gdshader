shader_type canvas_item;
render_mode unshaded, blend_disabled;

uniform sampler2D scene_image : hint_screen_texture, repeat_disable, filter_nearest;
uniform sampler2D star_0 : repeat_disable, filter_linear;
uniform sampler2D star_1 : repeat_disable, filter_linear;
uniform bool has_star_0;
uniform bool has_star_1;
uniform vec2 region_size;
uniform vec4 sparks[8]; // xy center in the region, z radius, w opacity

void fragment() {
	vec3 color = texture(scene_image, SCREEN_UV).rgb;
	for (int i = 0; i < 8; i++) {
		vec4 spark = sparks[i];
		if (spark.w > 0.0) {
			vec2 offset = (UV * region_size - spark.xy) / spark.z;
			float r = clamp(length(offset) / 2.2, 0.0, 1.0);
			vec3 core = vec3(191.0, 250.0, 255.0) * (0.8 / 255.0);
			vec3 halo = vec3(70.0, 215.0, 255.0) * (0.35 / 255.0);
			vec3 light = r < 0.35 ? mix(core, halo, r / 0.35) : halo * (1.0 - r) / 0.65;
			color += (1.0 - color) * light * spark.w;
			vec2 star_uv = offset / vec2(2.0, 3.3) + 0.5;
			if (all(greaterThanEqual(star_uv, vec2(0.0))) && all(lessThanEqual(star_uv, vec2(1.0)))) {
				vec3 glint = vec3(0.0);
				if (i % 2 == 0 ? has_star_0 : has_star_1) {
					glint = i % 2 == 0 ? texture(star_0, star_uv).rgb : texture(star_1, star_uv).rgb;
				} else {
					float edge = sqrt(abs(offset.x)) + sqrt(abs(offset.y) / 1.65);
					glint = vec3(213.0, 251.0, 255.0) / 255.0 * (1.0 - smoothstep(0.94, 1.0, edge));
				}
				color += (1.0 - color) * glint * spark.w;
			}
		}
	}
	COLOR = vec4(color, 1.0);
}
