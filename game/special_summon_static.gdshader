shader_type canvas_item;
render_mode unshaded;

uniform float interference;
uniform float tick;
uniform float opacity = 1.0;
uniform float illumination;
uniform float margin;

float noise_at(vec2 point) {
	return fract(sin(dot(point, vec2(127.1, 311.7))) * 43758.5453);
}

void fragment() {
	float line = floor(UV.y * 78.0);
	float band = noise_at(vec2(floor((line + mod(tick, 3.0)) / 3.0), tick));
	float jitter = noise_at(vec2(line, tick));
	float offset = ((jitter - 0.5) * 0.061 + (band - 0.5) * 0.100) * interference;
	vec2 sample_uv = vec2(UV.x * (1.0 + 2.0 * margin) - margin + offset, UV.y);
	vec4 art = texture(TEXTURE, clamp(sample_uv, vec2(0.0), vec2(1.0)));
	float scanline = mod(line + tick, 2.0);
	art.rgb *= 1.0 - interference * (0.13 * scanline + 0.12 * band);
	const vec3 glow_color = vec3(1.0, 0.997, 0.975);
	art.rgb = mix(art.rgb, glow_color, illumination);
	float inside_card = step(0.0, sample_uv.x) * step(sample_uv.x, 1.0);
	COLOR = vec4(art.rgb, art.a * opacity * inside_card);
}
