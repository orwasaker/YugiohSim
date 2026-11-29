extends Node

signal received(message: Dictionary)
signal failed(message: String)

var socket := StreamPeerTCP.new()
var worker := -1
var manifest := ""
var token := ""
var deadline := 0
var buffer := PackedByteArray()
var greeted := false
var running := false


func start() -> void:
	var root := ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir()
	var python := root.path_join(".runtime/python-x86/tools/pythonw.exe")
	var server := root.path_join("duel_server.py")
	if not FileAccess.file_exists(python) or not FileAccess.file_exists(server):
		failed.emit("The duel engine files are missing from the simulator folder.")
		return
	var logs := root.path_join("logs")
	DirAccess.make_dir_recursive_absolute(logs)
	manifest = logs.path_join("duel-%d-%d.json" % [OS.get_process_id(), Time.get_ticks_usec()])
	var arguments := PackedStringArray(["-B", server, "--ready", manifest])
	if "--smoke" in OS.get_cmdline_user_args():
		var seed := "6" if "--special-check" in OS.get_cmdline_user_args() else "20261125"
		arguments.append_array(PackedStringArray(["--test-seed", seed]))
	worker = OS.create_process(python, arguments)
	if worker < 0:
		failed.emit("Windows could not start the duel engine.")
		return
	running = true
	deadline = Time.get_ticks_msec() + 20000


func _process(_delta: float) -> void:
	if not running:
		return
	if token.is_empty():
		var ready := read_startup_manifest()
		if ready.is_empty():
			if Time.get_ticks_msec() > deadline or not OS.is_process_running(worker):
				stop_with_error("The duel engine did not respond. Check the simulator logs.")
			return
		DirAccess.remove_absolute(manifest)
		if ready.has("error"):
			stop_with_error("The duel engine could not start. Check the simulator logs.")
			return
		token = ready.token
		if socket.connect_to_host("127.0.0.1", int(ready.port)) != OK:
			stop_with_error("The simulator could not connect to the duel engine.")
			return
	socket.poll()
	var status := socket.get_status()
	if status == StreamPeerTCP.STATUS_CONNECTED:
		if not greeted:
			greeted = true
			send({"command": "hello", "token": token})
		var available := socket.get_available_bytes()
		if available > 0:
			var data := socket.get_data(available)
			if data[0] != OK:
				stop_with_error("The duel engine connection was interrupted.")
				return
			buffer.append_array(data[1])
			read_frames()
	elif greeted or status == StreamPeerTCP.STATUS_ERROR:
		stop_with_error("The duel engine disconnected. Close and reopen the simulator to try again.")
	elif Time.get_ticks_msec() > deadline or not OS.is_process_running(worker):
		stop_with_error("The duel engine did not respond. Check the simulator logs.")


func read_startup_manifest() -> Dictionary:
	if not FileAccess.file_exists(manifest):
		return {}
	# A file can be visible on Windows before Godot can read it.
	var file := FileAccess.open(manifest, FileAccess.READ)
	if file == null or file.get_length() == 0:
		return {}
	var document := JSON.new()
	if document.parse(file.get_as_text()) != OK or not document.data is Dictionary:
		return {}
	var ready: Dictionary = document.data
	if ready.get("error") is String:
		return ready
	var address_port = ready.get("port")
	var address_token = ready.get("token")
	if (address_port is float or address_port is int) and address_port >= 1 and address_port <= 65535 \
			and address_token is String and not address_token.is_empty():
		return ready
	return {}


func read_frames() -> void:
	while true:
		var newline := buffer.find(10)
		if newline < 0:
			if buffer.size() > 2097152:
				stop_with_error("The duel engine sent an incomplete message.")
			return
		var message = JSON.parse_string(buffer.slice(0, newline).get_string_from_utf8())
		buffer = buffer.slice(newline + 1)
		if not message is Dictionary:
			stop_with_error("The duel engine sent an unreadable message.")
			return
		received.emit(message)


func send(command: Dictionary) -> void:
	if socket.get_status() != StreamPeerTCP.STATUS_CONNECTED:
		stop_with_error("The duel engine is offline.")
		return
	if socket.put_data((JSON.stringify(command) + "\n").to_utf8_buffer()) != OK:
		stop_with_error("The duel engine could not receive that action.")


func stop_with_error(message: String) -> void:
	running = false
	socket.disconnect_from_host()
	failed.emit(message)


func _exit_tree() -> void:
	socket.disconnect_from_host()
	if worker >= 0 and not greeted and OS.is_process_running(worker):
		OS.kill(worker)
	if not manifest.is_empty() and FileAccess.file_exists(manifest):
		DirAccess.remove_absolute(manifest)
