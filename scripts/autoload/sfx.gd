extends Node
## Sound effects and music. Sounds live in res://assets/sfx (see CREDITS.md).
## play("hit") picks a random variant hit_1 .. hit_4 automatically.

const DIR := "res://assets/sfx/"
const VARIANTS := {
	"swing": 3, "hit": 4, "pain": 4, "death": 3, "player_hurt": 2, "gunshot": 2,
	"explosion": 2, "footstep": 2, "bullet_whiz": 2, "thunder": 1, "broadcast": 4, "dog_bark": 2, "cough": 2,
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


# --- music and ambience layers ---------------------------------------------------------------------------
# Every music track and looping 2D ambience runs in its own player and fades towards a target volume,
# so the battle can crossfade between calm, combat, boss and ending music without restarting tracks.

const RESUME := ["music_explore", "music_battle"]   # these pause when silent and resume where they were

var _layers: Dictionary = {}   # name -> {player, vol, target, rate, music}


func _layer(sound: String, music_layer: bool) -> Dictionary:
	if _layers.has(sound):
		return _layers[sound]
	var s := stream(sound)
	if s == null:
		return {}
	if s is AudioStreamOggVorbis:
		s.loop = true
	elif s is AudioStreamWAV:
		s.loop_mode = AudioStreamWAV.LOOP_FORWARD
		s.loop_end = int(s.get_length() * s.mix_rate)
	var p := AudioStreamPlayer.new()
	p.bus = &"Music" if music_layer else &"SFX"
	p.stream = s
	p.volume_db = -60.0
	add_child(p)
	var l := {"player": p, "vol": -60.0, "target": -60.0, "rate": 40.0, "music": music_layer}
	_layers[sound] = l
	return l


func _fade_layer(l: Dictionary, target_db: float, fade: float) -> void:
	l.target = target_db
	l.rate = 60.0 / maxf(fade, 0.05)
	var p: AudioStreamPlayer = l.player
	if target_db > -59.0:
		if p.stream_paused:
			p.stream_paused = false
		elif not p.playing:
			p.play()


## Crossfades to a music track; every other track fades out.
func play_music(track: String, volume_db: float = -6.0, fade: float = 1.5) -> void:
	var l := _layer(track, true)
	if l.is_empty():
		return
	_music_name = track
	for k in _layers:
		var o: Dictionary = _layers[k]
		if o.music and k != track:
			_fade_layer(o, -60.0, fade)
	_fade_layer(l, volume_db + linear_to_db(music_volume * master_volume), fade)


func stop_music(fade: float = 1.0) -> void:
	_music_name = ""
	for k in _layers:
		if _layers[k].music:
			_fade_layer(_layers[k], -60.0, fade)


func current_music() -> String:
	return _music_name


## Fades out every looping ambience layer (not the music).
func stop_loops(fade: float = 1.0) -> void:
	for k in _layers:
		if not _layers[k].music:
			_fade_layer(_layers[k], -60.0, fade)


## A looping non-positional ambience layer (rain, crowd, radio static ...). volume_db <= -60 fades it out.
func set_loop(sound: String, volume_db: float, fade: float = 1.0) -> void:
	var l := _layer(sound, false)
	if l.is_empty():
		return
	_fade_layer(l, volume_db + linear_to_db(master_volume) if volume_db > -59.0 else -60.0, fade)


func _process(delta: float) -> void:
	for k in _layers:
		var l: Dictionary = _layers[k]
		if is_equal_approx(l.vol, l.target):
			continue
		l.vol = move_toward(l.vol, l.target, l.rate * delta)
		var p: AudioStreamPlayer = l.player
		p.volume_db = l.vol
		if l.vol <= -59.9 and l.target <= -59.9:
			if k in RESUME:
				p.stream_paused = true
			else:
				p.stop()


## A looping positional sound attached to a node (fire, engine, flamethrower). Returns null if missing.
func loop3d(parent: Node3D, sound: String, volume_db: float = 0.0, max_distance: float = 45.0,
		unit_size: float = 8.0, autoplay: bool = true) -> AudioStreamPlayer3D:
	var s := stream(sound)
	if s == null:
		return null
	if s is AudioStreamOggVorbis:
		s.loop = true
	elif s is AudioStreamWAV and s.loop_mode == AudioStreamWAV.LOOP_DISABLED:
		s.loop_mode = AudioStreamWAV.LOOP_FORWARD
		s.loop_end = int(s.get_length() * s.mix_rate)
	var p := AudioStreamPlayer3D.new()
	p.stream = s
	p.bus = &"SFX"
	p.volume_db = volume_db + linear_to_db(master_volume)
	p.max_distance = max_distance
	p.unit_size = unit_size
	p.attenuation_filter_cutoff_hz = 9000.0
	parent.add_child(p)
	if autoplay:
		p.play(randf() * maxf(0.0, s.get_length() - 0.1))
	return p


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
	for k in _layers:
		if not _layers[k].music:
			_fade_layer(_layers[k], -60.0, 0.5)
