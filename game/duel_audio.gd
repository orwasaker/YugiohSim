extends Node

signal cue_played(cue: StringName)

# The supplied WAVs have these silent lead-ins before the first audible sample.
const SILENT_LEAD_IN := {&"attack": 0.20, &"turn_change": 0.08, &"damage": 0.02,
	&"card_attacked_brake": 0.010, &"card_normal_brake": 0.024}
const BUS_NAME := &"Duel SFX"

var directory := ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir().path_join(".reference/internal")
var players := {}


func _ready() -> void:
	if AudioServer.get_bus_index(BUS_NAME) == -1:
		AudioServer.add_bus()
		var index := AudioServer.bus_count - 1
		AudioServer.set_bus_name(index, BUS_NAME)
		AudioServer.set_bus_send(index, &"Master")


func play(cue: StringName) -> void:
	if not players.has(cue):
		var path := directory.path_join(String(cue) + ".wav")
		if not FileAccess.file_exists(path):
			players[cue] = null
			return
		var stream := AudioStreamWAV.load_from_file(path)
		if stream == null:
			players[cue] = null
			return
		var created := AudioStreamPlayer.new()
		created.stream = stream
		created.bus = BUS_NAME
		var frequent := cue == &"card_move" or cue == &"card_open"
		created.max_polyphony = 4 if frequent else 1
		created.volume_db = -5.0 if cue == &"card_open" else -8.0
		add_child(created)
		players[cue] = created
	var voice: AudioStreamPlayer = players[cue]
	if voice != null:
		voice.play(SILENT_LEAD_IN.get(cue, 0.0))
		cue_played.emit(cue)


func stop_all() -> void:
	for voice in players.values():
		if voice != null:
			voice.stop()
