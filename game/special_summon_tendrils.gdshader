shader_type canvas_item;
render_mode unshaded, blend_add;

uniform float wash;
uniform float streaks;
uniform float progress;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float glow = 1.0 - smoothstep(0.30, 0.96, length(p * vec2(1.22, 0.95)));
	float drift = sin(progress * 12.0) * 0.026;
	float left = exp(-abs(p.x + 0.52 + drift) * 25.0);
	float right = exp(-abs(p.x - 0.48 + drift) * 34.0);
	float center = exp(-abs(p.x + 0.12 - drift) * 44.0);
	float taper = 1.0 - smoothstep(0.22, 1.0, abs(p.y - 0.06));
	float rays = (left * 0.44 + right * 0.30 + center * 0.15) * taper;
	COLOR = vec4(1.0, 0.985, 0.91, glow * wash + rays * streaks);
}
