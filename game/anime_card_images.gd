extends RefCounted

const API := "https://yugipedia.com/api.php?action=query&format=json&formatversion=2&list=allimages&ailimit=100&aiprop=url%%7Csize&aiprefix=%s"
const IMAGE_HOSTS := ["https://img.yugipedia.com/", "https://ms.yugipedia.com/"]

var separators := RegEx.create_from_string("[^\\p{L}\\p{N}]")
var filename := RegEx.create_from_string("^(.+)-(en|jp)-(anime|manga)-[a-z0-9]+(?:-[0-9]+)?\\.(png|jpe?g|webp)$")


func lookup(name: String) -> Dictionary:
	var media := ""
	var title := name
	for variant in ["anime", "manga"]:
		var suffix := " (%s)" % variant
		if name.to_lower().ends_with(suffix):
			media = variant
			title = name.left(-suffix.length())
			break
	if title.ends_with(")"):
		return {}
	var prefix := separators.sub(title, "", true)
	if prefix.is_empty():
		return {}
	return {"prefix": prefix, "media": media}


func candidates(data: Variant, query: Dictionary) -> Array:
	if not data is Dictionary or not data.get("query") is Dictionary:
		return []
	var entries: Variant = data.query.get("allimages")
	if not entries is Array:
		return []
	var matches: Array[Dictionary] = []
	var media := {}
	for entry in entries:
		if not entry is Dictionary:
			continue
		var found := filename.search(str(entry.get("name", "")).to_lower())
		if found == null or found.get_string(1) != str(query.prefix).to_lower():
			continue
		var kind := found.get_string(3)
		if not str(query.media).is_empty() and kind != query.media:
			continue
		var url := str(entry.get("url", ""))
		if not IMAGE_HOSTS.any(func(host): return url.begins_with(host)):
			continue
		var size := Vector2i(int(entry.get("width", 0)), int(entry.get("height", 0)))
		if not is_card_image(size):
			continue
		media[kind] = true
		matches.append({"url": url, "english": found.get_string(2) == "en", "area": size.x * size.y})
	# An unqualified name can refer to either medium. Avoid guessing if both exist.
	if str(query.media).is_empty() and media.size() > 1:
		return []
	matches.sort_custom(func(a, b): return a.area > b.area if a.english == b.english else a.english)
	return matches.map(func(candidate): return candidate.url)


static func is_card_image(size: Vector2i) -> bool:
	return size.x >= 100 and size.y >= 150 and size.x <= 2500 and size.y <= 3500 \
		and size.x >= size.y * 0.50 and size.x <= size.y * 0.85
