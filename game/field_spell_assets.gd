extends RefCounted

const SIZE := Vector2i(570, 600)
const PLAYING_AREA := Rect2i(110, 108, 371, 384)
const MASK := "res://assets/field_spell_zone_mask.png"
const ASSETS := "res://assets/field_spells"
const TITLE_SAMPLES := 3
const ORIGINALS := {
	19384334: "burn", 18161786: "dark", 45778932: "desert", 56594520: "gaia",
	23424603: "kouya", 87430998: "mori", 81380218: "sanctu", 81777047: "shine",
	86318356: "sougen", 22702055: "umi", 82999629: "water", 50913601: "yama", 59197169: "yami",
}

var originals := ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir().path_join(".reference/k/duel/field")
var asset_root := ProjectSettings.globalize_path(ASSETS)


func resolve(code: int, title: bool, include_generated := true, cached := {}) -> Dictionary:
	var suffix := "_fe" if title else ""
	var paths: Array[String] = []
	if code == 0 or ORIGINALS.has(code):
		paths.append(originals.path_join("fie_%s%s.bmp" % [ORIGINALS.get(code, "normal"), suffix]))
	paths.append(asset_root.path_join("custom/fie_%d%s.bmp" % [code, suffix]))
	if include_generated:
		paths.append(generated_path(code, title))
	for path in paths:
		if not FileAccess.file_exists(path):
			continue
		var modified := FileAccess.get_modified_time(path)
		if path == cached.get("path") and modified == cached.get("modified"):
			return cached
		var image := Image.load_from_file(path)
		if image != null and not image.is_empty() and (title or image.get_size() == SIZE):
			return {"path": path, "modified": modified, "image": image,
				"keyed": title and path.get_base_dir() != originals and image.detect_alpha() == Image.ALPHA_NONE}
	return {}


func ensure(card: Dictionary, regenerate := false, title_only := false) -> Dictionary:
	var code := int(card.id)
	var needed: Array[bool] = []
	var status := {}
	for title in ([true] if title_only else [false, true]):
		var name := "title" if title else "background"
		if resolve(code, title, not regenerate).is_empty():
			needed.append(title)
		else:
			status[name] = "existing"
	if needed.is_empty():
		return status
	var settings := read_settings(code)
	var artwork := load_artwork(card, settings)
	for title in needed:
		var name := "title" if title else "background"
		var path := generated_path(code, title)
		if not regenerate and FileAccess.file_exists(path):
			status[name] = "invalid existing file preserved"
			continue
		var image := render_title(str(card.name), artwork, settings) if title else render_background(artwork, settings)
		if image == null:
			status[name] = "missing artwork or template" if not title else "title rendering failed"
		else:
			status[name] = "generated" if save_bitmap(image, path, regenerate, title) else "write failed"
	return status


func generated_path(code: int, title: bool) -> String:
	return asset_root.path_join("generated/fie_%d%s.bmp" % [code, "_fe" if title else ""])


func read_settings(code: int) -> Dictionary:
	var path := asset_root.path_join("custom/%d.json" % code)
	if FileAccess.file_exists(path):
		var settings = JSON.parse_string(FileAccess.get_file_as_string(path))
		if settings is Dictionary:
			return settings
	return {}


func load_artwork(card: Dictionary, settings: Dictionary) -> Image:
	for extension in ["png", "jpg", "webp", "bmp"]:
		var path := asset_root.path_join("artwork/%d.%s" % [int(card.id), extension])
		if FileAccess.file_exists(path):
			var standalone := Image.load_from_file(path)
			if standalone != null and not standalone.is_empty():
				return standalone
	var path := str(card.get("image", ""))
	if path.is_empty() or not FileAccess.file_exists(path):
		return null
	var scan := Image.load_from_file(path)
	if scan == null or scan.is_empty():
		return null
	var crop = settings.get("artwork_rect", [97.0 / 813.0, 217.0 / 1185.0, 620.0 / 813.0, 620.0 / 1185.0])
	if not crop is Array or crop.size() != 4:
		return null
	var dimensions := Vector2(scan.get_size())
	var opening := Rect2i(Vector2i(Vector2(float(crop[0]), float(crop[1])) * dimensions),
		Vector2i(Vector2(float(crop[2]), float(crop[3])) * dimensions)).intersection(Rect2i(Vector2i.ZERO, scan.get_size()))
	return scan.get_region(opening) if opening.has_area() else null


func render_background(artwork: Image, settings: Dictionary) -> Image:
	if artwork == null:
		return null
	var base := Image.load_from_file(originals.path_join("fie_normal.bmp"))
	var mask := Image.load_from_file(ProjectSettings.globalize_path(MASK))
	if base == null or mask == null or base.get_size() != SIZE or mask.get_size() != SIZE:
		return null
	var height := float(PLAYING_AREA.size.y)
	var width := float(PLAYING_AREA.size.x)
	var scale := maxf(width / artwork.get_width(), height / artwork.get_height()) * clampf(float(settings.get("scale", 1.0)), 1.0, 4.0)
	var resize := Vector2i(ceilf(artwork.get_width() * scale), ceilf(artwork.get_height() * scale))
	var excess := resize - PLAYING_AREA.size
	var origin := Vector2i(
		clampi(excess.x / 2 - int(settings.get("offset_x", 0)), 0, excess.x),
		clampi(excess.y / 2 - int(settings.get("offset_y", 0)), 0, excess.y))
	var picture := artwork.duplicate() as Image
	picture.resize(resize.x, resize.y, Image.INTERPOLATE_LANCZOS)
	var brightness := clampf(float(settings.get("brightness", 0.94)), 0.0, 2.0)
	var saturation := clampf(float(settings.get("saturation", 0.92)), 0.0, 2.0)
	var contrast := clampf(float(settings.get("contrast", 1.10)), 0.0, 2.0)
	var opacity := clampf(float(settings.get("opacity", 0.91)), 0.0, 1.0)
	var scanline := clampf(float(settings.get("scanline_intensity", 0.16)), 0.0, 0.8)
	var spacing := clampi(int(settings.get("scanline_spacing", 4)), 2, 24)
	for y in range(PLAYING_AREA.position.y, PLAYING_AREA.end.y):
		var lighting := brightness * (1.0 - scanline * (0.5 + 0.5 * cos(TAU * y / spacing)))
		for x in range(PLAYING_AREA.position.x, PLAYING_AREA.end.x):
			var coverage := mask.get_pixel(x, y).a
			if coverage == 0.0:
				continue
			var old := base.get_pixel(x, y)
			var pixel := picture.get_pixel(x - PLAYING_AREA.position.x + origin.x, y - PLAYING_AREA.position.y + origin.y)
			var gray := pixel.get_luminance()
			var light := lighting * (0.86 + 0.22 * old.get_luminance())
			for channel in range(3):
				var value := lerpf(gray, pixel[channel], saturation)
				pixel[channel] = clampf(((value - 0.5) * contrast + 0.5) * light, 0.0, 1.0)
			base.set_pixel(x, y, old.lerp(pixel, coverage * opacity))
	return base


func artwork_palette(artwork: Image, settings: Dictionary) -> Array[Color]:
	var primary := Color("#6f83ae")
	var secondary := Color("#acaed3")
	if artwork != null:
		var sample := artwork.duplicate() as Image
		sample.resize(48, 48, Image.INTERPOLATE_BILINEAR)
		var buckets := {}
		var hues := {}
		for y in range(48):
			for x in range(48):
				var pixel := sample.get_pixel(x, y)
				var bucket := Vector3i(int(pixel.h * 18), int(pixel.s * 4), int(pixel.v * 4))
				var weight := (0.08 + pow(pixel.s, 1.5)) * (0.25 + pixel.v)
				var item: Vector4 = buckets.get(bucket, Vector4.ZERO)
				var contribution := Vector4(pixel.r * weight, pixel.g * weight, pixel.b * weight, weight)
				buckets[bucket] = item + contribution
				if pixel.s >= 0.18:
					hues[bucket.x] = hues.get(bucket.x, Vector4.ZERO) + contribution
		var rank: Array = buckets.values()
		rank.sort_custom(func(a: Vector4, b: Vector4): return a.w > b.w)
		var lead: Vector4 = rank[0]
		if not hues.is_empty():
			# Rank color families across light and dark samples so neutral steel or
			# white highlights cannot drown out the illustration's main hue.
			var chromatic: Array = hues.values()
			chromatic.sort_custom(func(a: Vector4, b: Vector4): return a.w > b.w)
			lead = chromatic[0]
		var base := Color(lead.x / lead.w, lead.y / lead.w, lead.z / lead.w)
		if base.s > 0.14:
			primary = Color.from_hsv(base.h, clampf(base.s * 1.34, 0.48, 0.90), clampf(base.v, 0.72, 0.93))
		else:
			primary = Color.from_hsv(base.h if base.s > 0.025 else 0.62, clampf(base.s * 1.7, 0.22, 0.42), 0.73)
		secondary = Color.from_hsv(fposmod(primary.h - 0.04, 1.0), primary.s * 0.75, 0.99)
		for item: Vector4 in rank:
			var shade := Color(item.x / item.w, item.y / item.w, item.z / item.w)
			var delta := absf(wrapf(shade.h - primary.h, -0.5, 0.5))
			if shade.s > 0.25 and shade.v > 0.39 and delta > 0.025 and delta < 0.14:
				secondary = Color.from_hsv(shade.h, clampf(shade.s, 0.36, 0.80), 0.98)
				break
	primary = Color.from_string(str(settings.get("primary", "")), primary)
	secondary = Color.from_string(str(settings.get("secondary", "")), secondary)
	return [primary, secondary,
		Color.from_string(str(settings.get("shadow", "")), primary.darkened(0.63)),
		Color.from_string(str(settings.get("highlight", "")), secondary.lightened(0.84)),
		Color.from_string(str(settings.get("outline", "")), secondary.lightened(0.69))]


func render_title(name: String, artwork: Image, settings: Dictionary) -> Image:
	var lettering := glyph_mask(name, settings)
	if lettering == null:
		return null
	var size := lettering.get_size()
	var palette := artwork_palette(artwork, settings)
	var fringe := distance_map(lettering, true)
	var bevel := distance_map(lettering, false)
	var image := Image.create_empty(size.x, size.y, false, Image.FORMAT_RGBA8)
	var light_step := TITLE_SAMPLES * 2
	var diagonal := light_step * (size.x + 1)
	for y in range(size.y):
		var row := clampf((float(y) - 14 * TITLE_SAMPLES) / (size.y - 28 * TITLE_SAMPLES), 0.0, 1.0)
		var outline_color := palette[4].lerp(palette[3], (1.0 - row) * 0.42)
		for x in range(size.x):
			var position := y * size.x + x
			var outside := fringe[position] / TITLE_SAMPLES
			if outside >= 10.3:
				continue
			var color := outline_color
			if outside < 0.95:
				var gradient := palette[0].lerp(palette[1], sin(row * PI) * 0.90)
				var highlight_center := 0.46 + 0.09 * sin(float(x) / size.x * TAU * 0.88 + 0.55)
				var gloss := exp(-pow((row - highlight_center) / 0.135, 2.0))
				var shine := exp(-pow((row - highlight_center + 0.026) / 0.047, 2.0))
				var body := gradient.lerp(palette[3], gloss * 0.48 + shine * 0.43)
				body = body.lerp(palette[2], smoothstep(0.63, 1.0, row) * 0.38)
				var depth := bevel[position] / TITLE_SAMPLES
				var slope := (bevel[position + diagonal] - bevel[position - diagonal]) / (4.0 * TITLE_SAMPLES)
				var rim := 1.0 - smoothstep(0.4, 5.0, depth)
				body = body.lerp(palette[3], maxf(slope, 0.0) * rim * 0.62)
				body = body.lerp(palette[2], minf(maxf(-slope, 0.0) * rim * 0.81, 1.0))
				var ink := palette[2].lerp(body, smoothstep(0.22, 1.80, depth))
				color = outline_color.lerp(ink, 1.0 - smoothstep(0.35, 0.95, outside))
			color.a = 1.0 - smoothstep(9.45, 10.3, outside)
			image.set_pixel(x, y, color)
	# Filter premultiplied color to keep the outline smooth against any board.
	image.premultiply_alpha()
	image.resize(roundi(float(size.x) / TITLE_SAMPLES), roundi(float(size.y) / TITLE_SAMPLES), Image.INTERPOLATE_LANCZOS)
	for y in range(image.get_height()):
		for x in range(image.get_width()):
			var pixel := image.get_pixel(x, y)
			if pixel.a > 0.0:
				image.set_pixel(x, y, Color(minf(pixel.r / pixel.a, 1.0),
					minf(pixel.g / pixel.a, 1.0), minf(pixel.b / pixel.a, 1.0), pixel.a))
			else:
				image.set_pixel(x, y, palette[4] * Color(1, 1, 1, 0))
	return image


func glyph_mask(name: String, settings: Dictionary) -> Image:
	if name.strip_edges().is_empty():
		return null
	var font := SystemFont.new()
	font.font_names = [str(settings.get("font", "Comic Sans MS")), "Segoe UI"]
	font.font_italic = true
	font.font_weight = clampi(int(settings.get("font_weight", 700)), 400, 800)
	var ts := TextServerManager.get_primary_interface()
	var rids := font.get_rids()
	var glyph_size := clampi(roundi(108.0 - 1.8 * name.length()), 64, 100) * TITLE_SAMPLES
	var native := Vector2i(glyph_size, 0)
	var padding := 36 * TITLE_SAMPLES
	var condense := clampf(1.10 - (name.length() - 7) * 0.039, 0.64, 1.0)
	var mask := Image.create_empty(glyph_size * name.length() + 2 * padding, glyph_size + 3 * padding, false, Image.FORMAT_RGBA8)
	var cursor := float(padding)
	for index in range(name.length()):
		var glyph := 0
		var rid: RID
		for candidate: RID in rids:
			rid = candidate
			glyph = ts.font_get_glyph_index(rid, native.x, name.unicode_at(index), 0)
			if glyph != 0:
				break
		if not rid.is_valid():
			continue
		if glyph == 0:
			glyph = ts.font_get_glyph_index(rid, native.x, 63, 0)
		var advance := ts.font_get_glyph_advance(rid, native.x, glyph).x
		var offset := ts.font_get_glyph_offset(rid, native, glyph)
		var uv := Rect2i(ts.font_get_glyph_uv_rect(rid, native, glyph))
		var texture := ts.font_get_glyph_texture_idx(rid, native, glyph)
		if uv.has_area() and texture >= 0:
			var atlas := ts.font_get_texture_image(rid, native, texture)
			if atlas != null:
				var wave := sin(index * 0.75 - 0.70)
				var sweep := sin(float(index) / maxi(1, name.length() - 1) * PI)
				var shape := Vector2(condense, 1.0 + cos(index * 1.23) * 0.10 + (0.11 if index == 0 else 0.0))
				var baseline := glyph_size + 1.7 * padding + glyph_size * (0.115 * wave + 0.075 * sweep)
				var position := Vector2(cursor, baseline) + offset * shape
				draw_letter(mask, atlas.get_region(uv), position, wave * 0.112 + cos(index * 1.27) * 0.025, shape)
		cursor += maxf(4.0, advance * condense - TITLE_SAMPLES)
	var bounds := mask.get_used_rect()
	if not bounds.has_area():
		return null
	var letters := mask.get_region(bounds)
	var limit := 446 * TITLE_SAMPLES
	if letters.get_width() > limit:
		letters.resize(limit, maxi(1, roundi(float(limit) * letters.get_height() / letters.get_width())), Image.INTERPOLATE_LANCZOS)
	var border := 14 * TITLE_SAMPLES
	var padded := Image.create_empty(letters.get_width() + 2 * border, letters.get_height() + 2 * border, false, Image.FORMAT_RGBA8)
	padded.blit_rect(letters, Rect2i(Vector2i.ZERO, letters.get_size()), Vector2i(border, border))
	return padded


func draw_letter(mask: Image, glyph: Image, position: Vector2, angle: float, shape: Vector2) -> void:
	var span := Vector2(glyph.get_size()) * shape
	var center := span * 0.5
	var margin := ceili(center.length() * 0.17) + 1
	var area := Rect2i(Vector2i(position) - Vector2i.ONE * margin, Vector2i(span.ceil()) + Vector2i.ONE * 2 * margin)
	area = area.intersection(Rect2i(Vector2i.ZERO, mask.get_size()))
	for y in range(area.position.y, area.end.y):
		for x in range(area.position.x, area.end.x):
			var offset := (Vector2(x, y) - position - center).rotated(-angle)
			var source := Vector2i(((offset + center) / shape).round())
			if source.x >= 0 and source.y >= 0 and source.x < glyph.get_width() and source.y < glyph.get_height():
				var alpha := glyph.get_pixelv(source).a
				if alpha > mask.get_pixel(x, y).a:
					mask.set_pixel(x, y, Color(1, 1, 1, alpha))


func distance_map(image: Image, inside: bool) -> PackedFloat32Array:
	var width := image.get_width()
	var height := image.get_height()
	var distance := PackedFloat32Array()
	distance.resize(width * height)
	for y in range(height):
		for x in range(width):
			var here := y * width + x
			if (image.get_pixel(x, y).a >= 0.5) == inside:
				continue
			var score := 10000.0
			if x > 0:
				score = distance[here - 1] + 1.0
			if y > 0:
				score = minf(score, distance[here - width] + 1.0)
				if x > 0:
					score = minf(score, distance[here - width - 1] + 1.414)
				if x + 1 < width:
					score = minf(score, distance[here - width + 1] + 1.414)
			distance[here] = score
	for y in range(height - 1, -1, -1):
		for x in range(width - 1, -1, -1):
			var here := y * width + x
			var score := distance[here]
			if x + 1 < width:
				score = minf(score, distance[here + 1] + 1.0)
			if y + 1 < height:
				score = minf(score, distance[here + width] + 1.0)
				if x > 0:
					score = minf(score, distance[here + width - 1] + 1.414)
				if x + 1 < width:
					score = minf(score, distance[here + width + 1] + 1.414)
			distance[here] = score
	return distance


func save_bitmap(image: Image, path: String, regenerate: bool, alpha := false) -> bool:
	var width := image.get_width()
	var height := image.get_height()
	var channels := 4 if alpha else 3
	var stride := (width * channels + 3) & ~3
	var bytes := PackedByteArray()
	bytes.resize(54 + stride * height)
	bytes[0] = 66
	bytes[1] = 77
	bytes.encode_u32(2, bytes.size())
	bytes.encode_u32(10, 54)
	bytes.encode_u32(14, 40)
	bytes.encode_u32(18, width)
	bytes.encode_u32(22, height)
	bytes.encode_u16(26, 1)
	bytes.encode_u16(28, channels * 8)
	bytes.encode_u32(34, stride * height)
	for y in range(height):
		for x in range(width):
			var pixel := image.get_pixel(x, height - 1 - y)
			var index := 54 + y * stride + x * channels
			bytes[index] = pixel.b8
			bytes[index + 1] = pixel.g8
			bytes[index + 2] = pixel.r8
			if alpha:
				bytes[index + 3] = pixel.a8
	if DirAccess.make_dir_recursive_absolute(path.get_base_dir()) != OK:
		return false
	var temporary := "%s.%d.%d.tmp" % [path, OS.get_process_id(), Time.get_ticks_usec()]
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return false
	var written := file.store_buffer(bytes)
	file.close()
	if written and (regenerate or not FileAccess.file_exists(path)):
		written = DirAccess.rename_absolute(temporary, path) == OK
	else:
		written = false
	if not written:
		DirAccess.remove_absolute(temporary)
	return written
