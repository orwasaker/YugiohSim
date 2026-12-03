extends Node

signal cue_played(cue: StringName)

# The supplied WAVs have these silent lead-ins before the first audible sample.
const SILENT_LEAD_IN := {&"attack": 0.20, &"turn_change": 0.08, &"damage": 0.02,
	&"card_attacked_brake": 0.010, &"card_normal_brake": 0.024}
const BUS_NAME := &"Duel SFX"
const MUSIC_BUS := &"Duel Music"

var directory := ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir().path_join(".reference/internal")
var players := {}
var music: AudioStreamPlayer
var music_volume := 0.5


func _ready() -> void:
	for bus in [BUS_NAME, MUSIC_BUS]:
		if AudioServer.get_bus_index(bus) >= 0:
			continue
		AudioServer.add_bus()
		var index := AudioServer.bus_count - 1
		AudioServer.set_bus_name(index, bus)
		AudioServer.set_bus_send(index, &"Master")
	set_music_volume(music_volume)
	var path := directory.get_base_dir().path_join("kaiba/english/stream/m_duel1.wav")
	if FileAccess.file_exists(path):
		var stream := AudioStreamWAV.load_from_file(path)
		if stream != null:
			stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
			stream.loop_end = roundi(stream.get_length() * stream.mix_rate)
			music = AudioStreamPlayer.new()
			music.name = "DuelMusic"
			music.stream = stream
			music.bus = MUSIC_BUS
			add_child(music)


func set_music_volume(level: float) -> void:
	music_volume = clampf(level, 0.0, 1.0)
	var index := AudioServer.get_bus_index(MUSIC_BUS)
	if index >= 0:
		AudioServer.set_bus_volume_db(index, linear_to_db(maxf(music_volume, 0.0001)))
		AudioServer.set_bus_mute(index, music_volume == 0.0)


func start_music() -> void:
	if music != null:
		music.play()


func stop_music() -> void:
	if music != null:
		music.stop()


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
	stop_music()
	for voice in players.values():
		if voice != null:
			voice.stop()
