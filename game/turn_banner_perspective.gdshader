shader_type canvas_item;
render_mode unshaded;

uniform float angle = 0.0;
uniform vec2 padding = vec2(1.35, 2.2);

void fragment() {
	vec2 projected = (UV - vec2(0.5)) * padding;
	float depth = 1.05 * sin(angle);
	float denominator = cos(angle) - projected.x * depth;
	float x = projected.x / max(denominator, 0.0001);
	vec2 sample_uv = vec2(x, projected.y * (1.0 + x * depth)) + vec2(0.5);
	if (denominator > 0.0 && all(greaterThanEqual(sample_uv, vec2(0.0))) &&
			all(lessThanEqual(sample_uv, vec2(1.0)))) {
		COLOR = texture(TEXTURE, sample_uv);
	} else {
		COLOR = vec4(0.0);
	}
}
