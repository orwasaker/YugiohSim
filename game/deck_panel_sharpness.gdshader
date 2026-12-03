shader_type canvas_item;

void fragment() {
	vec4 pixel = texture(TEXTURE, UV);
	vec3 neighbors = (texture(TEXTURE, UV + vec2(TEXTURE_PIXEL_SIZE.x, 0.0)).rgb
		+ texture(TEXTURE, UV - vec2(TEXTURE_PIXEL_SIZE.x, 0.0)).rgb
		+ texture(TEXTURE, UV + vec2(0.0, TEXTURE_PIXEL_SIZE.y)).rgb
		+ texture(TEXTURE, UV - vec2(0.0, TEXTURE_PIXEL_SIZE.y)).rgb) * 0.25;
	COLOR = vec4(clamp(pixel.rgb + (pixel.rgb - neighbors) * 0.27, 0.0, 1.0), pixel.a);
}
