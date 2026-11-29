shader_type canvas_item;
render_mode unshaded;

uniform sampler2D next_field : source_color, filter_linear, repeat_disable;
uniform int next_tiles = 0;

void fragment() {
	vec2 pixel = UV * vec2(570.0, 600.0);
	int row = -1;
	if (pixel.y >= 88.0 && pixel.y < 290.0) {
		row = pixel.y < 190.0 ? 0 : 1;
	} else if (pixel.y >= 308.0 && pixel.y < 510.0) {
		row = pixel.y < 410.0 ? 2 : 3;
	}

	COLOR = texture(TEXTURE, UV);
	if (row >= 0 && pixel.x >= 98.0 && pixel.x < 492.0) {
		int column = int((pixel.x - 98.0) / 78.8);
		if ((next_tiles & (1 << (5 * row + column))) != 0) {
			COLOR = texture(next_field, UV);
		}
	}
}
