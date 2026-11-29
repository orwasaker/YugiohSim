shader_type canvas_item;
render_mode unshaded;

uniform sampler2D bands : filter_linear, repeat_enable;
uniform float age;
uniform float opacity;

void fragment() {
	// The blue channel of ico_equip is the mask, including its soft edges.
	float mask = texture(TEXTURE, UV).b;
	vec3 halo = texture(bands, vec2(0.5, UV.y + age * 0.65)).rgb;
	COLOR = vec4(halo, mask * opacity);
}
