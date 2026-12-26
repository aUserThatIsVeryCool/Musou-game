extends Node
## The game's sound: named sound events (SoundEvents: layered sample groups per weapon, material,
## voice and foley), voice limits with stealing, footsteps, ducking, the slow-motion and low-health
## filter, the acoustics of each stage, music and ambience. Sounds live in res://assets/sfx (see
## CREDITS.md); a group "hit" is hit_1 .. hit_n, however many there are.
##   Sfx.event("hit_blade", pos)          a named event (positional; null = non-positional)
##   Sfx.play("hit", pos, -4.0)           a single sample group, as the older code calls it
## Every category has a voice limit: when it is full the farthest / quietest voice of it is stolen if the
## new sound would be louder, else the new sound is dropped. The hero's own sounds always win.

const DIR := "res://assets/sfx/"
const POOL_3D := 40
const POOL_2D := 12
const MAX_VARIANTS := 40
## Reverb areas (see set_space). A positional sound inside an Area3D that sends to a reverb is only heard
## through its own bus if the area routes it there, so every place has one area per bus below, each on its
## own physics layer: layer bit AREA_BIT0 + 3 * place + bus (place 0 = the whole stage, 1.. its zones).
const AREA_BUSES: Array[StringName] = [&"Combat", &"Voice", &"World"]
const AREA_BIT0 := 14
const MAX_ZONES := 5
const OWN_BONUS := 60.0        # score bonus of the hero's own sounds: never stolen by anything else
const ASIDE_DB := -4.0         # the second fighter, while they fight on their own (Game.aside)
const AGE_FADE := 10.0         # a voice's score drops this much per second it has played
const LOW_HP := 0.35           # the heartbeat starts below this share of health (as the HUD's vignette)
const FOLEY_UNITS := 4         # footsteps of this many units nearest the hero (and the hero's own)

var master_volume := 1.0   # internal mix levels; the player's volumes are the
var music_volume := 0.7    # "Music" / "SFX" / "Voice" buses (see Settings)

var ambience: AudioStreamPlayer

var _streams: Dictionary = {}     # path -> AudioStream
var _groups: Dictionary = {}      # group -> PackedStringArray of file paths (numbered variants or one file)
var _last_pick: Dictionary = {}   # group -> index played last (never twice in a row)
var _last: Dictionary = {}        # sound / event -> clock of the last play (min_gap, cooldowns)
var _v3: Array[Dictionary] = []   # voices: {p, cat, ev, score, t0, pitch, own}
var _v2: Array[Dictionary] = []
var _pending: Array = []          # delayed layers: [time, event, layer, pos, vol, pitch, own]
var _later: Array = []            # delayed events: [time, event, pos, vol, pitch, own]
var _listener := Vector3.ZERO
var _prev_clock := 0.0
var _music_name := ""

# ducking of the music and the ambience: [start, depth dB, hold s, release s]
var _ducks: Array = []
var _duck_now := 0.0
# slow motion and low health: a low-pass on SFX and a slight drop in pitch
var _slow_t0 := -100.0
var _slow_len := 0.0
var _slow_k := 0.0
var _slow_pitch := 1.0
var _cutoff := 20000.0
var _heart := false
var wet := 0.0                    # how wet the streets are (Weather): steps splash
var _foley: Dictionary = {}       # unit id -> [squared distance from the hero, clock] (foley_slot)
# the stage's acoustics (set_space)
var _areas: Array[Area3D] = []
var _zones: Array = []            # [{rect, loops, place}]
var _base_loops: Dictionary = {}
var _zone_i := -2
var _zone_t := 0.0
var _has_space := false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for i in POOL_3D:
		var p := AudioStreamPlayer3D.new()
		p.bus = &"Combat"
		p.attenuation_filter_db = -18.0
		add_child(p)
		_v3.append({"p": p, "cat": "", "ev": "", "score": -1000.0, "t0": 0.0, "pitch": 1.0, "own": false})
	for i in POOL_2D:
		var p := AudioStreamPlayer.new()
		p.bus = &"UI"
		add_child(p)
		_v2.append({"p": p, "cat": "", "ev": "", "score": -1000.0, "t0": 0.0, "pitch": 1.0, "own": false})
	ambience = AudioStreamPlayer.new()
	ambience.bus = &"World"
	add_child(ambience)


# --- sample groups ------------------------------------------------------------------------------------------

## Files of a group: <group>_1, <group>_2 ... (a gap of up to two numbers is skipped), else <group>.wav/.ogg.
func _group(g: String) -> PackedStringArray:
	if _groups.has(g):
		return _groups[g]
	var list := PackedStringArray()
	if SoundEvents.SUBSETS.has(g):   # some files of another group
		for f in SoundEvents.SUBSETS[g]:
			var path := _find(String(f))
			if path != "":
				list.append(path)
		_groups[g] = list
		return list
	var n := String(SoundEvents.ALIAS.get(g, g))
	var miss := 0
	for i in range(1, MAX_VARIANTS + 1):
		var path := _find("%s_%d" % [n, i])
		if path == "":
			miss += 1
			if miss >= 3:
				break
			continue
		miss = 0
		list.append(path)
	if list.is_empty():
		var path := _find(n)
		if path != "":
			list.append(path)
	_groups[g] = list
	return list


func _find(n: String) -> String:
	for ext in [".wav", ".ogg"]:
		if ResourceLoader.exists(DIR + n + ext):
			return DIR + n + ext
	return ""


func _load(path: String) -> AudioStream:
	if not _streams.has(path):
		_streams[path] = load(path)
	return _streams[path]


## The files of whatever else may sound in a battle (`warm` loads the events' sounds): a loudspeaker's chime, the alarm, the boots of a
## column. `more`: groups that this stage needs besides, such as its music. The other long recordings are left out.
func rest(more: Array) -> Array:
	var out := []
	for g in more + SoundEvents.LOOPS:
		out.append_array(_group(String(g)))
	for f in ResourceLoader.list_directory(DIR):
		if f.get_extension() in ["wav", "ogg"] and not (f.begins_with("music_") or f.begins_with("ambience_") or "_loop." in f):
			out.append(DIR + f)
	return out.filter(func(p): return not _streams.has(p))


## How many recordings a group has (0 = none).
func variants(g: String) -> int:
	return _group(g).size()


## A random variant of a group (never the one played last), or null if the group has no files.
func stream(sound: String) -> AudioStream:
	var list := _group(sound)
	if list.is_empty():
		return null
	var i := 0
	if list.size() > 1:
		var last := int(_last_pick.get(sound, -1))
		i = randi() % (list.size() - (1 if last >= 0 and last < list.size() else 0))
		if last >= 0 and i >= last:
			i += 1
	_last_pick[sound] = i
	return _load(list[i])


## A group's sample, or its fallback's (layer fb / SoundEvents.FALLBACK): [stream, pitch, volume dB] or [].
func _resolve(g: String, layer: Dictionary = {}) -> Array:
	var s := stream(g)
	if s != null:
		return [s, 1.0, _trim(s)]
	if layer.has("fb"):
		var r := _resolve(String(layer.fb))
		if not r.is_empty():
			return [r[0], r[1] * float(layer.get("fbp", 1.0)), r[2] + float(layer.get("fbv", 0.0))]
	var fb = SoundEvents.FALLBACK.get(g)
	if fb != null:
		var r := _resolve(String(fb[0]))
		if not r.is_empty():
			return [r[0], r[1] * float(fb[1]), r[2] + float(fb[2])]
	return []


## A recording's own volume trim (SoundEvents.TRIM), for the odd file that sits off its group.
func _trim(s: AudioStream) -> float:
	return float(SoundEvents.TRIM.get(s.resource_path.get_file().get_basename(), 0.0))


## Loads every sample the events can play (call while a stage loads, not in the middle of a fight).
func warm() -> void:
	for e in SoundEvents.EVENTS.values():
		for l in e.layers:
			for g in [String(l.g), String(l.get("fb", "")), String(SoundEvents.FALLBACK.get(l.g, [""])[0])]:
				if g != "":
					for path in _group(g):
						_load(path)


# --- playing --------------------------------------------------------------------------------------------------

## Plays a named event from SoundEvents.EVENTS. pos = null: non-positional. own: the hero's own sound
## (always wins a voice). Returns whether anything started (or was scheduled).
func event(ev_name: String, pos = null, vol_db: float = 0.0, pitch: float = 1.0, own: bool = false) -> bool:
	var ev: Dictionary = SoundEvents.EVENTS.get(ev_name, {})
	if ev.is_empty():
		push_warning("Sfx: no sound event '%s'" % ev_name)
		return false
	var now := Game.clock()
	var key := ev_name
	if Game.aside:                 # the second fighter: a little quieter, and never in place of the hero's own sounds
		own = false
		vol_db += ASIDE_DB
		key = "2 " + ev_name
	if now - float(_last.get(key, -100.0)) < float(ev.get("cd", 0.0)):
		return false
	var cat: Dictionary = SoundEvents.CATS[ev.cat]
	var dist := 0.0
	if pos != null:
		dist = _listener.distance_to(pos)
		if ev.has("far") and dist > float(ev.far[1]):
			return event(String(ev.far[0]), pos, vol_db - (ASIDE_DB if Game.aside else 0.0), pitch, own)
		if dist > float(cat.far):
			return false
	_last[key] = now
	var any := false
	for l in ev.layers:
		if l.has("c") and randf() > float(l.c):
			continue
		var d := float(l.get("d", 0.0))
		if d > 0.0:
			_pending.append([now + d, ev_name, l, pos, vol_db, pitch, own])
			any = true
		elif _layer(ev_name, l, pos, vol_db, pitch, own):
			any = true
	if ev.has("duck"):
		var k := 1.0 if pos == null else clampf(1.0 - dist / 45.0, 0.0, 1.0)
		if k > 0.05:
			duck(float(ev.duck[0]) * k, float(ev.duck[1]), float(ev.duck[2]))
	return any


## Plays an event `delay` real seconds from now (a body that hits the ground part-way through its fall).
func later(delay: float, ev_name: String, pos = null, vol_db: float = 0.0, pitch: float = 1.0,
		own: bool = false) -> void:
	if delay <= 0.0:
		event(ev_name, pos, vol_db, pitch, own)
	elif pos == null or _listener.distance_to(pos) <= float(SoundEvents.CATS[SoundEvents.EVENTS[ev_name].cat].far):
		_later.append([Game.clock() + delay, ev_name, pos, vol_db, pitch, own])


func _layer(ev_name: String, l: Dictionary, pos, vol_db: float, pitch: float, own: bool) -> bool:
	var ev: Dictionary = SoundEvents.EVENTS[ev_name]
	var r := _resolve(String(l.g), l)
	if r.is_empty():
		return false
	var pr: Array = l.get("p", [0.97, 1.03])
	var cat: Dictionary = SoundEvents.CATS[ev.cat]
	var vr := 0.6 if ev.cat == "ui" else 1.2
	var vol := float(l.get("v", 0.0)) + vol_db + float(r[2]) + randf_range(-vr, vr) + linear_to_db(master_volume)
	var ps := randf_range(float(pr[0]), float(pr[1])) * pitch * float(r[1])
	return _start(String(ev.cat), ev_name, int(ev.get("max", 0)), r[0], pos, vol, ps, own)


## Plays a sample group directly (the older calls). pos = null -> non-positional. min_gap avoids stacking
## the same sound dozens of times in one frame when many enemies are hit at once.
func play(sound: String, pos = null, volume_db: float = 0.0, pitch: float = 1.0, pitch_rand: float = 0.08,
		min_gap: float = 0.035) -> void:
	var now := Game.clock()
	if now - float(_last.get(sound, -100.0)) < min_gap:
		return
	var cat := String(SoundEvents.LEGACY_CAT.get(sound, "misc"))
	if pos != null and _listener.distance_to(pos) > float(SoundEvents.CATS[cat].far):
		return
	_last[sound] = now
	var s := stream(sound)
	if s == null:
		return
	_start(cat, sound, 0, s, pos, volume_db + _trim(s) + linear_to_db(master_volume),
			pitch * randf_range(1.0 - pitch_rand, 1.0 + pitch_rand), false)


## Starts a voice, within the category's and the event's limits (stealing the weakest voice if the new
## one is stronger). The score is the loudness the listener would hear plus the category's priority.
func _start(cat_name: String, ev_name: String, ev_max: int, s: AudioStream, pos, vol: float, pitch: float,
		own: bool) -> bool:
	var cat: Dictionary = SoundEvents.CATS[cat_name]
	var now := Game.clock()
	var is3d := pos != null
	var est := vol
	if is3d:
		est += minf(3.0, linear_to_db(float(cat.unit) / maxf(_listener.distance_to(pos), 0.1)))
	var score := est + float(cat.prio) * 6.0 + (OWN_BONUS if own else 0.0)
	var pool := _v3 if is3d else _v2
	var free: Dictionary = {}
	var w_all: Dictionary = {}
	var w_cat: Dictionary = {}
	var w_ev: Dictionary = {}
	var s_all := INF
	var s_cat := INF
	var s_ev := INF
	var n_cat := 0
	var n_ev := 0
	for v in pool:
		if not v.p.playing:
			if free.is_empty():
				free = v
			continue
		var vs: float = v.score - (now - float(v.t0)) * AGE_FADE
		if vs < s_all:
			s_all = vs
			w_all = v
		if v.cat == cat_name:
			n_cat += 1
			if vs < s_cat:
				s_cat = vs
				w_cat = v
		if v.ev == ev_name:
			n_ev += 1
			if vs < s_ev:
				s_ev = vs
				w_ev = v
	var use: Dictionary = free
	var rival := -INF
	if ev_max > 0 and n_ev >= ev_max:
		use = w_ev
		rival = s_ev
	elif n_cat >= int(cat.max):
		use = w_cat
		rival = s_cat
	elif free.is_empty():
		use = w_all
		rival = s_all
	if use.is_empty() or rival > score:
		return false
	var p = use.p
	p.stop()
	p.stream = s
	p.volume_db = vol
	p.pitch_scale = maxf(0.05, pitch * _slow_pitch)
	p.bus = cat.bus
	if is3d:
		var p3 := p as AudioStreamPlayer3D
		p3.global_position = pos
		p3.unit_size = float(cat.unit)
		p3.max_distance = float(cat.far)
		p3.attenuation_filter_cutoff_hz = float(cat.cut)
		p3.area_mask = _area_mask_at(pos, cat.bus)
	p.play()
	use.cat = cat_name
	use.ev = ev_name
	use.score = score
	use.t0 = now
	use.pitch = pitch
	use.own = own
	return true


# --- footsteps -------------------------------------------------------------------------------------------------

## A footstep of `u` on the ground under it (Level.surface_at), with the clank of armour for armoured kinds and,
## in the rain, a splash with most of them.
func footstep(u: Node3D, armored := false, own := false, vol_db := 0.0) -> void:
	var pos := u.global_position
	var surf := "stone"
	if Game.level != null and is_instance_valid(Game.level) and Game.level.has_method("surface_at"):
		surf = String(SoundEvents.SURFACES.get(Game.level.surface_at(pos), "stone"))
	if surf == "snow" and SnowPrints.here != null and pos.y < 0.3:
		SnowPrints.here.step(u)
	if surf == "snow" and u is CharacterBody3D and Vector2(u.velocity.x, u.velocity.z).length() > 4.2:
		surf = "snow_run"
	event("step_" + surf, pos, vol_db, 1.0, own)
	if wet > 0.3 and randf() < 0.7:
		event("step_wet", pos, vol_db + linear_to_db(wet), 1.0, own)
	if armored:
		event("armor_step", pos, vol_db, 1.0, own)


## Whether unit `u` (`d2`: its squared distance from the hero) is among the FOLEY_UNITS nearest ones that
## play footsteps. Units ask with their level-of-detail update, so the ranking is at most half a second old.
func foley_slot(u: Node, d2: float) -> bool:
	var now := Game.clock()
	var id := u.get_instance_id()
	_foley[id] = [d2, now]
	var closer := 0
	for k in _foley.keys():
		var e: Array = _foley[k]
		if now - float(e[1]) > 0.75:
			_foley.erase(k)   # gone, dead or out of range
		elif k != id and float(e[0]) < d2:
			closer += 1
	return closer < FOLEY_UNITS


# --- mix: ducking, slow motion, low health ----------------------------------------------------------------------

## Lowers the music (and the ambience by `world` times as much) by depth_db over `attack` seconds, holds
## it for `hold` seconds, then lets it back up over `release` seconds. Overlapping requests keep the deepest.
func duck(depth_db: float, hold: float = 0.6, release: float = 1.0, attack: float = 0.06, world: float = 0.7) -> void:
	_ducks.append([Game.clock(), minf(depth_db, 0.0), maxf(hold, 0.0), maxf(release, 0.05), maxf(attack, 0.01), world])


## The ducking now: x for the music, y for the ambience (World).
func _duck_level(now: float) -> Vector2:
	var lvl := Vector2.ZERO
	for i in range(_ducks.size() - 1, -1, -1):
		var d: Array = _ducks[i]
		var t := now - float(d[0])
		var at := float(d[4])
		var g := 0.0
		if t < at:
			g = float(d[1]) * t / at
		elif t < at + float(d[2]):
			g = float(d[1])
		elif t < at + float(d[2]) + float(d[3]):
			g = float(d[1]) * (1.0 - (t - at - float(d[2])) / float(d[3]))
		else:
			_ducks.remove_at(i)
			continue
		lvl.x = minf(lvl.x, g)
		lvl.y = minf(lvl.y, g * float(d[5]))
	return lvl


## Time slows (Game.slowmo, the last blow of a stage): the sound goes muffled and a little lower for
## `duration` real seconds. The slower the time scale, the deeper the effect.
func slow_motion(scale: float, duration: float) -> void:
	_slow_t0 = Game.clock()
	_slow_len = maxf(duration, 0.1)
	_slow_k = clampf((1.0 - scale) / 0.8, 0.0, 1.0)


## The same for as long as this is called every frame (Game.hold_slow).
func slow_hold(scale: float) -> void:
	var now := Game.clock()
	if _slow_amount(now) <= 0.0:
		_slow_t0 = now
	elif now - _slow_t0 > 0.1:
		_slow_t0 = now - 0.1
	_slow_len = 0.4
	_slow_k = clampf((1.0 - scale) / 0.8, 0.0, 1.0)


func _slow_amount(now: float) -> float:
	var t := now - _slow_t0
	if t < 0.0 or t > _slow_len + 0.4:
		return 0.0
	if t < 0.05:
		return _slow_k * t / 0.05
	if t < _slow_len * 0.7:
		return _slow_k
	return _slow_k * (1.0 - (t - _slow_len * 0.7) / (_slow_len * 0.3 + 0.4))


func _update_mix(now: float) -> void:
	var dk := _duck_level(now)
	_duck_now = dk.x
	var amp := AudioBuses.effect("Music", AudioBuses.FX_DUCK) as AudioEffectAmplify
	if amp:
		amp.volume_db = dk.x
	amp = AudioBuses.effect("World", AudioBuses.FX_DUCK) as AudioEffectAmplify
	if amp:
		amp.volume_db = dk.y
	# low health: a heartbeat and a gentle muffle
	var low := 0.0
	var pl = Game.player
	if Game.in_battle and pl != null and is_instance_valid(pl) and not pl.dead and pl.max_hp > 0.0 \
			and not Game.cinematic:
		low = clampf((LOW_HP - pl.hp / pl.max_hp) / 0.25, 0.0, 1.0)
	if low > 0.0:
		set_loop("heartbeat_loop", lerpf(-18.0, -5.0, low), 0.6, &"Voice")
		_heart = true
	elif _heart:
		_heart = false
		set_loop("heartbeat_loop", -60.0, 1.2, &"Voice")
	var slow := _slow_amount(now)
	var want := minf(20000.0 * pow(800.0 / 20000.0, slow), 20000.0 * pow(4500.0 / 20000.0, low))
	if absf(want - _cutoff) > 1.0:
		_cutoff = want
		var sfx := AudioServer.get_bus_index("SFX")
		var lp := AudioBuses.effect("SFX", AudioBuses.FX_LOWPASS) as AudioEffectFilter
		if lp:
			lp.cutoff_hz = _cutoff
			AudioServer.set_bus_effect_enabled(sfx, AudioBuses.FX_LOWPASS, _cutoff < 19000.0)
	var sp := 1.0 - 0.08 * slow
	if absf(sp - _slow_pitch) > 0.002:
		_slow_pitch = sp
		for v in _v3 + _v2:
			if v.p.playing:
				v.p.pitch_scale = maxf(0.05, float(v.pitch) * _slow_pitch)


# --- the stage's acoustics -----------------------------------------------------------------------------------

## Sets the stage's acoustics: `outdoor` and `room` are SoundEvents.SPACES presets for the open-air and
## the enclosed reverb; every positional sound sends to the open-air one, or to the room one inside a
## zone ({rect: Rect2 (x, z), send: optional, loops: {loop: volume dB}}; the first listed wins where they
## overlap). `loops`: the stage's ambience layers (volume dB); while the hero is in a zone, its loops
## set those layers' volumes instead (layers it does not name keep the stage's).
func set_space(outdoor: String, room: String = "", zones: Array = [], loops: Dictionary = {}) -> void:
	clear_space()
	var root: Node = Game.battle if Game.battle != null and is_instance_valid(Game.battle) else get_tree().current_scene
	if root == null:
		return
	var o: Dictionary = SoundEvents.SPACES.get(outdoor, SoundEvents.SPACES.street)
	var r: Dictionary = SoundEvents.SPACES.get(room, o)
	AudioBuses.set_reverb("Reverb", o)
	AudioBuses.set_reverb("ReverbRoom", r)
	_reverb_areas(root, Rect2(-3000, -3000, 6000, 6000), 0, &"Reverb", float(o.send), float(o.uni))
	for z in zones.slice(0, MAX_ZONES):
		var rect: Rect2 = z.rect
		_zones.append({"rect": rect, "loops": z.get("loops", {}), "place": _zones.size() + 1})
		_reverb_areas(root, rect, _zones.size(), &"ReverbRoom", float(z.get("send", r.send)), float(r.uni))
	_base_loops = loops
	_has_space = true
	_zone_i = -2
	_zone_t = 0.0


func _reverb_areas(root: Node, rect: Rect2, place: int, reverb: StringName, send: float, uni: float) -> void:
	for bus in AREA_BUSES:
		var a := Area3D.new()
		a.name = "ReverbArea"
		a.monitoring = false
		a.collision_layer = _area_layer(place, bus)
		a.collision_mask = 0
		a.audio_bus_override = true   # keeps the dry sound on its own bus
		a.audio_bus_name = bus
		a.reverb_bus_enabled = true
		a.reverb_bus_name = reverb
		a.reverb_bus_amount = send
		a.reverb_bus_uniformity = uni
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = Vector3(rect.size.x, 80.0, rect.size.y)
		cs.shape = bs
		a.add_child(cs)
		root.add_child(a)
		a.global_position = Vector3(rect.get_center().x, 20.0, rect.get_center().y)
		_areas.append(a)


func _area_layer(place: int, bus: StringName) -> int:
	var b := AREA_BUSES.find(bus)
	return 0 if b < 0 else 1 << (AREA_BIT0 + 3 * place + b)


func clear_space() -> void:
	for a in _areas:
		if is_instance_valid(a):
			a.queue_free()
	_areas.clear()
	_zones.clear()
	_base_loops = {}
	_has_space = false


## The reverb area a sound on `bus` at `pos` uses (0: none).
func _area_mask_at(pos: Vector3, bus: StringName) -> int:
	if not _has_space:
		return 0
	for z in _zones:   # the first zone listed wins where they overlap
		if (z.rect as Rect2).has_point(Vector2(pos.x, pos.z)):
			return _area_layer(int(z.place), bus)
	return _area_layer(0, bus)


## The ambience follows the hero from zone to zone.
func _update_zone_loops() -> void:
	var pl = Game.player
	var at := _listener
	if pl != null and is_instance_valid(pl):
		at = pl.global_position
	var zi := -1
	for i in _zones.size():
		if (_zones[i].rect as Rect2).has_point(Vector2(at.x, at.z)):
			zi = i
			break
	if zi == _zone_i:
		return
	_zone_i = zi
	var over: Dictionary = _zones[zi].loops if zi >= 0 else {}
	var names: Dictionary = _base_loops.duplicate()
	for z in _zones:
		for k in z.loops:
			names[k] = true
	for k in names:
		var vol := float(over.get(k, _base_loops.get(k, -60.0)))
		set_loop(String(k), vol, 2.5)


# --- per frame -------------------------------------------------------------------------------------------------

func _process(delta: float) -> void:
	var now := Game.clock()
	var dt := clampf(now - _prev_clock, 0.0, 0.1) if _prev_clock > 0.0 else delta
	_prev_clock = now
	var cam := get_viewport().get_camera_3d()
	if cam != null:
		_listener = cam.global_position
	elif Game.player != null and is_instance_valid(Game.player) and Game.player.is_inside_tree():
		_listener = Game.player.global_position
	for i in range(_pending.size() - 1, -1, -1):
		var e: Array = _pending[i]
		if now >= float(e[0]):
			_pending.remove_at(i)
			_layer(e[1], e[2], e[3], e[4], e[5], e[6])
	for i in range(_later.size() - 1, -1, -1):
		var e: Array = _later[i]
		if now >= float(e[0]):
			_later.remove_at(i)
			event(e[1], e[2], e[3], e[4], e[5])
	_update_mix(now)
	if _has_space:
		_zone_t -= dt
		if _zone_t <= 0.0:
			_zone_t = 0.3
			_update_zone_loops()
	for k in _layers:
		var l: Dictionary = _layers[k]
		if is_equal_approx(l.vol, l.target):
			continue
		l.vol = move_toward(l.vol, l.target, l.rate * dt)
		var p: AudioStreamPlayer = l.player
		p.volume_db = l.vol
		if l.vol <= -59.9 and l.target <= -59.9:
			if k in RESUME:
				p.stream_paused = true
			else:
				p.stop()


# --- music and ambience layers ---------------------------------------------------------------------------
# Every music track and looping 2D ambience runs in its own player and fades towards a target volume,
# so the battle can crossfade between calm, combat, boss and ending music without restarting tracks.

const RESUME := ["music_explore", "music_battle"]   # these pause when silent and resume where they were

var _layers: Dictionary = {}   # name -> {player, vol, target, rate, music}


func _layer_of(sound: String, music_layer: bool, bus: StringName = &"World") -> Dictionary:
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
	p.bus = &"Music" if music_layer else bus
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
			p.play(randf() * maxf(0.0, p.stream.get_length() - 0.5) if not l.music else 0.0)


## Crossfades to a music track; every other track fades out.
func play_music(track: String, volume_db: float = -6.0, fade: float = 1.5) -> void:
	var l := _layer_of(track, true)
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
## Missing recordings are simply silent.
func set_loop(sound: String, volume_db: float, fade: float = 1.0, bus: StringName = &"World") -> void:
	if volume_db <= -59.0 and not _layers.has(sound):
		return
	var l := _layer_of(sound, false, bus)
	if l.is_empty():
		return
	_fade_layer(l, volume_db + linear_to_db(master_volume) if volume_db > -59.0 else -60.0, fade)


## Brings the stage's ambience layers back to what the hero's place wants (after a moment of silence, see
## BattleAudio.breath); `extra` layers that the stage does not use fade out.
func restore_loops(extra: Array = [], fade: float = 2.5) -> void:
	var used: Dictionary = _base_loops.duplicate()
	for z in _zones:
		for k in z.loops:
			used[k] = true
	if _has_space:
		_zone_i = -2   # the next zone update sets every layer again
		_zone_t = 0.0
	for k in extra:
		if not used.has(k):
			set_loop(String(k), -60.0, fade)


## A looping positional sound attached to a node (fire, engine, flamethrower). Returns null if missing.
func loop3d(parent: Node3D, sound: String, volume_db: float = 0.0, max_distance: float = 45.0,
		unit_size: float = 8.0, autoplay: bool = true, bus: StringName = &"World") -> AudioStreamPlayer3D:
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
	p.bus = bus
	p.volume_db = volume_db + linear_to_db(master_volume)
	p.max_distance = max_distance
	p.unit_size = unit_size
	p.attenuation_filter_cutoff_hz = 6000.0
	p.attenuation_filter_db = -18.0
	parent.add_child(p)
	p.area_mask = _area_mask_at(p.global_position, bus)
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
