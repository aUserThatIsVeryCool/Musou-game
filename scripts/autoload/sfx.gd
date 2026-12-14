extends Node
## Sound effects and music. Sounds live in res://assets/sfx (see CREDITS.md).
## play("hit") picks a random variant hit_1 .. hit_4 automatically.

const DIR := "res://assets/sfx/"
const VARIANTS := {
	"swing": 3, "hit": 4, "pain": 4, "death": 3, "player_hurt": 2, "gunshot": 2,
	"explosion": 2, "footstep": 2,
}
const POOL_3D := 32
const POOL_2D := 10

var master_volume := 1.0   # internal mix levels; the player's volumes are the
var music_volume := 0.7    # "Music" / "SFX" buses (see Settings)

var _cache: Dictionary = {}
var _p3d: Array[AudioStreamPlayer3D] = []
var _p2d: Array[AudioStreamPlayer] = []
var _i3d := 0
var _i2d := 0
var _last: Dictionary = {}
var music: AudioStreamPlayer
var ambience: AudioStreamPlayer
var _music_name := ""


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for i in POOL_3D:
		var p := AudioStreamPlayer3D.new()
		p.unit_size = 8.0
		p.max_distance = 70.0
		p.attenuation_filter_cutoff_hz = 12000.0
		p.bus = &"SFX"
		add_child(p)
		_p3d.append(p)
	for i in POOL_2D:
		var p := AudioStreamPlayer.new()
		p.bus = &"SFX"
		add_child(p)
		_p2d.append(p)
	music = AudioStreamPlayer.new()
	music.bus = &"Music"
	add_child(music)
	ambience = AudioStreamPlayer.new()
	ambience.bus = &"SFX"
	add_child(ambience)


func stream(sound: String) -> AudioStream:
	var n := sound
	if VARIANTS.has(sound):
		n = "%s_%d" % [sound, randi_range(1, VARIANTS[sound])]
	if _cache.has(n):
		return _cache[n]
	var s: AudioStream = null
	for ext in [".wav", ".ogg"]:
		if ResourceLoader.exists(DIR + n + ext):
			s = load(DIR + n + ext)
			break
	_cache[n] = s
	return s


## Plays a sound. pos = null -> non-positional. min_gap avoids stacking the
## same sound dozens of times in one frame when many enemies are hit at once.
func play(sound: String, pos = null, volume_db: float = 0.0, pitch: float = 1.0, pitch_rand: float = 0.08,
		min_gap: float = 0.035) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	if now - float(_last.get(sound, -10.0)) < min_gap:
		return
	_last[sound] = now
	var s := stream(sound)
	if s == null:
		return
	var vol := volume_db + linear_to_db(master_volume)
	var ps := pitch * randf_range(1.0 - pitch_rand, 1.0 + pitch_rand)
	if pos == null:
		var p := _p2d[_i2d]
		_i2d = (_i2d + 1) % POOL_2D
		p.stream = s
		p.volume_db = vol
		p.pitch_scale = ps
		p.play()
	else:
		var p := _pick3d()
		p.global_position = pos
		p.stream = s
		p.volume_db = vol
		p.pitch_scale = ps
		p.play()


func _pick3d() -> AudioStreamPlayer3D:
	for i in POOL_3D:
		var p := _p3d[(_i3d + i) % POOL_3D]
		if not p.playing:
			_i3d = (_i3d + i + 1) % POOL_3D
			return p
	var q := _p3d[_i3d]
	_i3d = (_i3d + 1) % POOL_3D
	return q


func play_music(track: String, volume_db: float = -6.0, fade: float = 1.5) -> void:
	if track == _music_name and music.playing:
		return
	_music_name = track
	var s := stream(track)
	if s == null:
		return
	if s is AudioStreamOggVorbis:
		s.loop = true
	var target := volume_db + linear_to_db(music_volume * master_volume)
	if music.playing:
		var t := create_tween()
		t.tween_property(music, "volume_db", -40.0, fade * 0.5)
		await t.finished
	music.stream = s
	music.volume_db = -40.0
	music.play()
	create_tween().tween_property(music, "volume_db", target, fade)


func stop_music(fade: float = 1.0) -> void:
	_music_name = ""
	if not music.playing:
		return
	var t := create_tween()
	t.tween_property(music, "volume_db", -50.0, fade)
	t.tween_callback(music.stop)


func play_ambience(track: String, volume_db: float = -12.0) -> void:
	var s := stream(track)
	if s == null:
		return
	if s is AudioStreamOggVorbis:
		s.loop = true
	ambience.stream = s
	ambience.volume_db = volume_db + linear_to_db(master_volume)
	ambience.play()


func stop_ambience() -> void:
	ambience.stop()
