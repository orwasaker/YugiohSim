shader_type canvas_item;
render_mode unshaded;

uniform float illumination;
uniform float card_aspect = 0.673684;
uniform bool shadow_only = false;
uniform vec2 shadow_size;
uniform vec2 shadow_frame;
uniform float shadow_blur = 1.0;

float gaussian_cdf(float x) {
	float k = 1.0 / (1.0 + 0.2316419 * abs(x));
	float tail = exp(-0.5 * x * x) * 0.39894228 * k * (0.31938153 + k *
		(-0.35656378 + k * (1.781478 + k * (-1.821256 + k * 1.330274))));
	return x < 0.0 ? tail : 1.0 - tail;
}

void fragment() {
	if (shadow_only) {
		vec2 p = (UV - 0.5) * shadow_frame;
		vec2 a = (p + shadow_size * 0.5) / shadow_blur;
		vec2 b = (p - shadow_size * 0.5) / shadow_blur;
		float coverage = (gaussian_cdf(a.x) - gaussian_cdf(b.x)) *
			(gaussian_cdf(a.y) - gaussian_cdf(b.y));
		COLOR = vec4(0.0, 0.0, 0.0, coverage * 0.52);
	} else {
		vec4 card = texture(TEXTURE, UV);
		float r = clamp(length((UV - 0.5) * vec2(card_aspect, 1.0)) / 0.70, 0.0, 1.0);
		vec3 center = vec3(255.0, 253.0, 243.0) / 255.0;
		vec3 middle = vec3(223.0, 249.0, 255.0) / 255.0;
		vec3 edge = vec3(143.0, 199.0, 220.0) / 255.0;
		vec3 glow = r < 0.52 ? mix(center, middle, r / 0.52) : mix(middle, edge, (r - 0.52) / 0.48);
		// Apply the two Canvas 2D screen passes in their original order.
		card.rgb += (1.0 - card.rgb) * glow * illumination;
		card.rgb += (1.0 - card.rgb) * illumination * 0.28;
		COLOR = card;
	}
}
