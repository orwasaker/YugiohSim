extends RefCounted
## Local single-player battle bridge. No network or process-memory access.
var active_id: String = ""

func bridge_dir() -> String:
	var root := OS.get_environment("LOCALAPPDATA")
	return "" if root.is_empty() else root.path_join("YugiohSimBridge")

func request_id() -> String:
	var root := bridge_dir()
	if root.is_empty():
		return ""
	var path := root.path_join("request.json")
	if not FileAccess.file_exists(path):
		return ""
	var value = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not value is Dictionary:
		return ""
	if value.get("version") != 1 or value.get("side") not in ["attacker", "defender"]:
		return ""
	var id := str(value.get("id", ""))
	if id.length() != 32 or not id.is_valid_hex_number():
		return ""
	return id

func has_pending_request() -> bool:
	var id := request_id()
	return not id.is_empty() and not FileAccess.file_exists(result_path(id))

func result_path(id: String) -> String:
	return bridge_dir().path_join("result-" + id + ".json")

func on_command(command: String) -> void:
	match command:
		"menu":
			active_id = ""
		"start":
			active_id = request_id() if has_pending_request() else ""
		"rematch":
			# Preserve the link after a draw only. A finished battle cannot be reused.
			if active_id != request_id() or active_id.is_empty() or FileAccess.file_exists(result_path(active_id)):
				active_id = ""

func on_result(winner: Variant) -> String:
	if active_id.is_empty() or active_id != request_id():
		return ""
	if winner == null:
		return "Medieval II: draw — replay the duel. Battle is still pending."
	if winner != 0 and winner != 1:
		return "Medieval II: unknown duel result; no battle result sent."
	var path := result_path(active_id)
	if FileAccess.file_exists(path):
		return "Medieval II: duel result already delivered."
	var file := FileAccess.open(path + ".tmp", FileAccess.WRITE)
	if file == null:
		return "Medieval II: result could not be written. Battle is still pending."
	file.store_string(JSON.stringify({"version": 1, "id": active_id, "outcome": "WIN" if int(winner) == 0 else "LOSS"}))
	file.flush()
	file.close()
	if DirAccess.rename_absolute(path + ".tmp", path) != OK:
		return "Medieval II: result could not be published. Battle is still pending."
	return "Medieval II: duel result delivered."
