shader_type canvas_item;
render_mode unshaded;

uniform sampler2D rainbow : filter_linear, repeat_enable;
uniform float progress;
uniform float strength;
uniform bool upside_down;

void fragment() {
	vec2 board_uv = upside_down ? vec2(1.0) - UV : UV;
	vec2 bands_uv = vec2(mix(0.15, 0.85, board_uv.x), board_uv.y * 0.80 + 0.54 + progress * 0.88);
	vec3 bands = texture(rainbow, bands_uv).rgb;
	COLOR.rgb = mix(COLOR.rgb, bands, strength);
}
