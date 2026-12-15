extends RefCounted

const PHASE_FILES := {
	"draw": "dr", "standby": "st", "main": "m1",
	"battle": "ba", "main2": "m2", "end": "en",
}

var directory := ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir().path_join(".reference/k/duel")
var textures := {}
var regions := {}
var landed_coins := {}
var low_life_arcs := {}


func bitmap(file: String, key := Color.GREEN) -> Texture2D:
	if textures.has(file):
		return textures[file]
	var path := directory.path_join(file + ".bmp")
	var texture: Texture2D
	if FileAccess.file_exists(path):
		var pixels := Image.load_from_file(path)
		if pixels != null and not pixels.is_empty():
			if key.a > 0.0:
				pixels.convert(Image.FORMAT_RGBA8)
				var data := pixels.get_data()
				for offset in range(0, data.size(), 4):
					if data[offset] == key.r8 and data[offset + 1] == key.g8 and data[offset + 2] == key.b8:
						# Clear alpha and RGB to avoid key-colored fringes under filtering.
						data[offset] = 0
						data[offset + 1] = 0
						data[offset + 2] = 0
						data[offset + 3] = 0
				pixels = Image.create_from_data(pixels.get_width(), pixels.get_height(),
					false, Image.FORMAT_RGBA8, data)
			texture = ImageTexture.create_from_image(pixels)
	textures[file] = texture
	return texture


func crop(file: String, area: Rect2, key := Color.GREEN) -> Texture2D:
	var atlas := bitmap(file, key)
	if atlas == null:
		return null
	var identifier := file + str(area)
	if not regions.has(identifier):
		var sprite := AtlasTexture.new()
		sprite.atlas = atlas
		sprite.region = area
		sprite.filter_clip = true
		regions[identifier] = sprite
	return regions[identifier]


const MODERN_RACE_PIXELS := ["//////7///9c//8Y+PH/+O6Y4tf948tK3rSQ725Cn5aLYXMq/zSS/wBI/wA3iAgaGkxBIkIxJxoHE0tAD0I6BjYuBhwUAAAA////EAIFBRAQEBAQEP//////ExAQEBIDEBAQEwMD////CwMTEwMTAwMTCwMSEBD/FBEDEwMSAwsLAwASEAATABQUEgMKBgoUFAcXAhUGBwYUFBUGAAAAAAoUFBIDAgUCFAMGAQAAAAAAFhQAAAMHBw0JAwEAAAAAAAYVFQQHBwMADgMBAAAAAAAEDRUVCQMHAA4DBAAAAAAEBg0AFRIHCwAOAwYEAAAEBgwOFRUHCxINDAkHBgYGBgYOFRcMCwsSDw4MDgkGBgYNEg0BABISFf8SDg0MDg0NAwAADQ4SFf///xIEAAYOCQ4GAAQPFf//////EhIPDw8PDgoXFf///w==","//////+7//8A//cK/+QA/8MCuvr/kvj/ouPocOr/PevbU936+KUB95EA03kAfJ2vsE0BlS4AR0A2RRUXdQoASAQLAAJAAAAA////BwcHBwcHFAIAAv//////BwcHBwcGFQIAAgUQ////BwcHDxQUDgICAgwMAwT/BwcHBxQSFwAAAgUCAgQEEQcHBxQODRAUFAACAgMEEBEJCRQREBYRFAACAgMFEAwBCRQCABYAFgACBAUNFA0NDBUCAAIFFgICBQ4UDhEQBQAUAAACDBUCDBcCAg4QDQUVFAACBAwWFhYWERQUEQ4PCRQCFBUPCAYPFg0QEBEMDRQPFAkWAAAGDxYMDg0REQAUCwsLCRcABg8WBA4NEwwMFP8LCwsLFwgSFwIFBRcDBP///wsLCwsLCxUBAgIXEP//////CwsLCwsUAAICF////w==","//Wg/vGs/++t//x0//V4//9a//9C//1X//1G//hW/OmO+OJT+r0R1MNS77MNwaQ6sZ86pIwtoXMAc1wHUTwENRgAEQAAAAAA/////////////////////////xcPEBERDxUWERf//////xcOBxMPBwsFCAMKF////xcMEhMUDhMLFAQNCAMX//8MDAMVCwwLAxQEFAQGCf//EgMHEgsNDxMIBAMFBQT//wUSCxQIBQgLBQUDCAYL//8FBgYSDQ0CFwsNCA0PBP//BQYJFRACEwEADw8GCA3//xISFwAXAhQABAMUBBYU//8TFgwBAQIQEBMSBgUVC///DA4MEAICABcVFhUGERD//xcMDhYBAQECFRIIBw0X////FwwMFAEBARMLEgMX//////8XDAwWAgIKBAUX/////////////////////////w==","//7e/vyI+e+d7cR4ysKdT9fULfjjvpxpm5JoqGtRfHZPe1lAVVpRlTQrdzAjaTsgbSQdTjcuTykjTRoTJBoPHwoGFAAAAAAA////ERESFgEUFgISDv//////AQQMDAMLAQEUAxMP////CAoCFQETFgsWCQ8PDhf/BgoLCAEVBxMDDw4JAAAAABQMCAcLCwsCAxITFRMVBAwRFAsKFQMHFQQJDg4QDhYKFBERERERFxYAFhMODhMJDhcEDAQVFRYJBAAEDxMQDg0GBgUGFQ4SCQcKChITFRINBgYGBhYVEAsAFxITFQ8UFQYGBgYUCQ0KAAEIFAoPABUGBgUICwcHCAMXEhERFAkCBQUMCgwUBwQIAxMOEA0QDv8FCggEAg8SDwIRAgAVDf///wwHDAcIAxcLBwEBAf//////ChUKChYREQMBA////w==","////+f//1P75Ev//AP//APn/jNa0L6xlHr1kC8+YCrmURJt0DYuZF1x5R0W0MUmzQj/NRzvNLj+PDSVfChVBAABAAAAXAAAA/////////////////////////xYDDQQEBAQEBBf/////FwsIDQQTEBIMBAQEF////xcCFgsFFRARDhUNBAQX//8EDwQFEBEODg4QEBUEBP//DBADEBASAgsLAQ4QAwT//woQEg4CCAgICAgHExME//8EEBUGBwAACBcAFAYPBP//BAUVAg0IAAcCBwAIDwT//wQEDAAXCAIHAAgABxME//8EBAQUBwALCAcAFgITBP//BAQPEhYHCAgIBwIVEAz//xcEEBESDxMWFQ4VEBES////Fw8TBAQDCgUEBAoOF/////8XBAQEBAQEBAQX/////////////////////////w==","//v/5+rn6uPg4OPh39zazMjE56HNrqBZ/47/vZBp2Hmxmo9akYA6gWdA2To4dE1JxhsrTUUoLyEFOQMmHQAKBw4KEAANAAAA/////////////////////////xMIFAgPFAgKCBf//////xMICRQMDAwRChYIF////xMPERQNDBAQDAcLDwgW//8IDwQUDg4OEA4OEQUUCP//BBEEDw4QDg4ODgsECwX/FQMEBRIHEw4OFAwLDwMC//8FAgIMBwwCBQwREQEFA/8XAwELEgcHAg0MDAsBAwL//wIEBBISDRENDBEPCQsW//8TBQQPCxASDBANCwIBCP//CAUDDw8REg0MCA8BAgj//xcLAwgIBxEMDQgIBQQW//8XAwgICAkHDBQICBYB//8REf8WCAgKFBQICAgT/xH//////////////////////w=="]

func race_icon(race: int) -> Texture2D:
	# The core's race bits follow a different order than the legacy sprite sheet.
	const legacy_cells := [14, 17, 16, 2, 1, 6, 13, 3, 5, 15, 12, 9, 18, 0, 10, 11, 8, 7, 4, 19]
	var cell := -1
	for index in range(legacy_cells.size() + MODERN_RACE_PIXELS.size()):
		if race == (1 << index):
			cell = legacy_cells[index] if index < legacy_cells.size() else index
			break
	if cell == -1:
		return null
	if cell >= 20:
		var key := "modern_race_" + str(cell)
		if not regions.has(key):
			var bytes := Marshalls.base64_to_raw(MODERN_RACE_PIXELS[cell - 20])
			var image := Image.create_empty(16, 16, false, Image.FORMAT_RGBA8)
			for i in range(256):
				var index := int(bytes[72 + i])
				if index < 24:
					image.set_pixel(i % 16, i / 16, Color8(bytes[index * 3], bytes[index * 3 + 1], bytes[index * 3 + 2]))
			# Retain the supplied 16px silhouettes; soften only interior colours
			# so the modern icons do not look harsher than the original atlas.
			var softened := image.duplicate() as Image
			for y in range(16):
				for x in range(16):
					var center := image.get_pixel(x, y)
					if center.a == 0.0:
						continue
					var total := Color(center.r * 4.0, center.g * 4.0, center.b * 4.0, 0)
					var weight := 4.0
					for d in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
						var p: Vector2i = Vector2i(x, y) + d
						if not Rect2i(0, 0, 16, 16).has_point(p):
							continue
						var neighbor := image.get_pixelv(p)
						if neighbor.a > 0.0:
							total += Color(neighbor.r, neighbor.g, neighbor.b, 0)
							weight += 1.0
					var mixed := Color(total.r / weight, total.g / weight, total.b / weight, center.a)
					softened.set_pixel(x, y, center.lerp(mixed, 0.65))
			regions[key] = ImageTexture.create_from_image(softened)
		return regions[key]
	const file := "card/icon_syuzoku"
	var identifier := "race_icon_" + str(cell)
	if regions.has(identifier):
		return regions[identifier]
	var atlas := bitmap(file, Color("#55ff00"))
	if atlas == null:
		return null
	var pixels := atlas.get_image().get_region(Rect2i(cell * 16, 0, 16, 16))
	pixels.convert(Image.FORMAT_RGBA8)
	for y in range(16):
		for x in range(16):
			var color := pixels.get_pixel(x,y)
			if color.r8 == 85 and color.g8 == 255 and color.b8 == 0:
				pixels.set_pixel(x,y,Color.TRANSPARENT)
	var texture := ImageTexture.create_from_image(pixels)
	regions[identifier] = texture
	return texture


func coin_frame(index: int) -> Texture2D:
	return crop("effect/coin_rotate", Rect2(index * 40, 0, 40, 40))


func landed_coin_frame(index: int) -> Texture2D:
	if not landed_coins.has(index):
		var atlas := bitmap("effect/coin_rotate")
		if atlas == null:
			return null
		var face := atlas.get_image().get_region(Rect2i(index * 40, 0, 40, 40))
		face.resize(120, 120, Image.INTERPOLATE_CUBIC)
		landed_coins[index] = ImageTexture.create_from_image(face)
	return landed_coins[index]


func coin_face_index(heads: bool) -> int:
	return 6 if heads else 13


func phase_icon(phase: String, seat: int, frame: int) -> Texture2D:
	var file := "phase/ph_%s_%s" % ["b" if seat == 0 else "r", PHASE_FILES[phase]]
	return crop(file, Rect2(29 * frame, 0, 29, 65))


func life_arc(blocks: int, low_life: bool) -> Texture2D:
	var blue := bitmap("life/lp_b_cir%d" % blocks, Color.RED)
	if blue == null or not low_life:
		return blue
	if not low_life_arcs.has(blocks):
		var pixels := blue.get_image()
		var data := pixels.get_data()
		for offset in range(0, data.size(), 4):
			var red := data[offset]
			data[offset] = data[offset + 2]
			data[offset + 2] = red
			data[offset + 1] = roundi(data[offset + 1] * 0.58)
		var recolored := Image.create_from_data(pixels.get_width(), pixels.get_height(), false,
			Image.FORMAT_RGBA8, data)
		low_life_arcs[blocks] = ImageTexture.create_from_image(recolored)
	return low_life_arcs[blocks]


func banner_frames(phase: String, seat: int) -> Array[Texture2D]:
	var frames: Array[Texture2D] = []
	var file := "phase_name/e_%s_%s" % [PHASE_FILES[phase], "b" if seat == 0 else "r"]
	var base := bitmap(file)
	if base == null:
		return frames
	frames.append(base)
	if phase == "battle":
		for index in range(1, 8):
			var frame := bitmap(file + str(index))
			if frame != null:
				frames.append(frame)
	return frames


func next_turn_frames(seat: int) -> Array[Texture2D]:
	var from_color := "r" if seat == 0 else "b"
	var to_color := "b" if seat == 0 else "r"
	var prefix := "phase_name/nex_e_"
	var first := bitmap(prefix + from_color, Color.TRANSPARENT)
	var last := bitmap(prefix + to_color, Color.TRANSPARENT)
	var frames: Array[Texture2D] = []
	if first == null or last == null:
		return frames
	frames.append(first)
	for index in range(1, 9):
		var flash := bitmap(prefix + from_color + str(index), Color.TRANSPARENT)
		if flash != null:
			frames.append(flash)
	frames.append(last)
	return frames


func draw_glyphs(canvas: CanvasItem, atlas: Texture2D, value: String, characters: String,
		cell: Vector2, center: Vector2, factor: float) -> void:
	var size := cell * factor
	var origin := center - Vector2(size.x * value.length(), size.y) * 0.5
	for index in range(value.length()):
		var glyph := characters.find(value[index])
		if glyph >= 0:
			canvas.draw_texture_rect_region(atlas, Rect2(origin + Vector2(index * size.x, 0), size),
				Rect2(Vector2(glyph * cell.x, 0), cell))
