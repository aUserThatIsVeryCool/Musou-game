extends "res://tools/trailer.gd"
## Films the third trailer, the one about the whole game: five stages, nine fighters, five bosses. One take per
## fighter; every shot sets its own scene, so any of them can be filmed again on its own.
##
##   godot --path . --rendering-method forward_plus --write-movie <dir>/<take>.avi --fixed-fps 30 \
##       res://tools/trailer_full.tscn -- <dir> <take> [only=<shot>,<shot>]
##
## To look at a take first, without a movie, as a few stills of every shot (<dir>/<take>.<shot>.<second>.jpg):
##
##   godot --path . --fixed-fps 30 --resolution 960x540 res://tools/trailer_full.tscn -- <dir> <take> stills=2
##
## The frame range of every shot goes to <dir>/<take>.json, with the moments to cut on (a blow, a blast);
## trailer/build_trailer.py cuts the shots out of the video and edits them to the music.

const Unpack := preload("res://tools/unpack_textures.gd")

const PLAN := {
	"mara": {"stage": "kaldor", "shots": ["ministry", "guards", "wanted", "people", "reveal", "army", "charge", "whirl",
		"clash", "tower", "free", "play", "vorn", "vorn_last", "statue"]},
	"tomas": {"stage": "foundry", "shots": ["works", "fire", "mortars", "look", "quake", "brask", "car_last"]},
	"august": {"stage": "foundry", "shots": ["look", "water", "hydrant", "brask_last"]},
	"radek": {"stage": "prison", "shots": ["walls", "beam", "look", "chain", "pack", "cells", "marr", "marr_last"]},
	"vesna": {"stage": "radio", "shots": ["look", "tornado", "rider_last", "cavalry"]},
	"ivo": {"stage": "radio", "shots": ["boulevard", "look", "rain", "tram", "kreutz", "kreutz_last"]},
	"runa": {"stage": "radio", "shots": ["look", "through", "billboard", "officer_last"]},
	"halina": {"stage": "harbour", "shots": ["cruise", "docks", "salvo", "look", "ram", "skarn", "climb", "skarn_last", "gun", "sink"]},
	"nobody": {"stage": "kaldor", "rain": true, "shots": ["look", "ranks", "mutiny", "nest", "officer_last"]},
	"menu": {"stage": "menu", "hero": "mara", "shots": ["fighters", "campaign"]},
}
const RHYTHM := {
	"august": [["attack", 0.34], ["attack", 0.34], ["attack", 0.36], ["charge", 1.5]],
	"halina": [["attack", 0.3], ["attack", 0.3], ["attack", 0.3], ["charge", 1.4]],
	"nobody": [["attack", 0.26], ["attack", 0.26], ["attack", 0.26], ["charge", 1.3]],
	"radek": [["attack", 0.3], ["attack", 0.3], ["attack", 0.3], ["charge", 1.4]],
	"runa": [["attack", 0.28], ["attack", 0.28], ["charge", 1.4]],
}
const SOUTH := Vector3(0, 0, 1)
const NORTH := Vector3(0, 0, -1)
const EAST := Vector3(1, 0, 0)
const WEST := Vector3(-1, 0, 0)
const LEAD := 3                  # frames before a shot starts: shadows and edge smoothing settle

var stills := 0.0                # pictures a second instead of a movie
var scale3d := 1.0               # "scale=0.8": draws smaller and sharpens it up (faster)
var only: PackedStringArray = []

var _o := Vector3.ZERO           # where the hero stood when the shot was set up ...
var _f := NORTH                  # ... the way they looked ...
var _r := EAST                   # ... and what was to their right
var _opt := {}                   # the lens of the running shot (see film)
var _noise := FastNoiseLite.new()
var _jolt := 0.0
var _dof := CameraAttributesPractical.new()
var _key: OmniLight3D            # a soft lamp on the camera's side of a face ...
var _rim: OmniLight3D            # ... and a cooler one behind it
var _hud := false                # the player's own view, with everything on the screen
var _set: Array = []             # figures and things placed for a shot
var _cuts := {}                  # shot -> [[from, to], ...]: the seconds the edit shows (all others stay black: it saves hours)
var menu: Node                   # the front page (take "menu")


func _ready() -> void:
	process_priority = 100   # after the units have moved: the camera sees where they are now
	var args := OS.get_cmdline_user_args()
	out = args[0]
	take = args[1]
	for a in args.slice(2):
		if a.begins_with("stills="):
			stills = float(a.substr(7))
		elif a.begins_with("only="):
			only = a.substr(5).split(",")
		elif a.begins_with("scale="):
			scale3d = float(a.substr(6))
	DirAccess.make_dir_recursive_absolute(out)
	RenderingServer.render_loop_enabled = false      # nobody sees the loading
	get_tree().root.disable_3d = true
	Game._movie = true                               # one frame, one step of the clock - also without a movie
	Game.movie_step = 1.0 / FPS
	if FileAccess.file_exists(out + "/cuts.json"):
		_cuts = JSON.parse_string(FileAccess.get_file_as_string(out + "/cuts.json")).get(take, {})
	var cfg: Dictionary = PLAN[take]
	Game.character = cfg.get("hero", take)
	Settings.weather = 1 if cfg.get("rain", false) else 0
	Settings.damage_numbers = false
	Settings.gore = 1                                # blood, nothing severed
	Settings.fog = 1
	Settings.finishers = 0
	Settings.quality = 2
	Settings.crowd_detail = 2
	Settings.colorblind = 0
	Settings.outfits = {}
	Settings.tips_persist = false
	Settings.tips = {}
	Enemy.barks = false
	Game.skip_cutscenes = true
	Campaign.training = false
	Campaign.current = maxi(0, Campaign.index_of(cfg.stage))
	_pattern = PATTERNS.get(Game.character, RHYTHM.get(Game.character, PATTERNS.mara))
	_noise.seed = 7
	_noise.frequency = 0.55
	dcam = Camera3D.new()
	dcam.far = 900.0
	add_child(dcam)
	_key = _lamp(Color(1.0, 0.91, 0.8), 7.0)
	_rim = _lamp(Color(0.72, 0.84, 1.0), 6.0)
	Game.shake_requested.connect(func(a: float): _jolt = maxf(_jolt, a))
	seed(11)
	if cfg.stage == "menu":
		_run_menu.call_deferred()
		return
	battle = load(String(Campaign.stage().scene)).instantiate()
	get_tree().root.add_child.call_deferred(battle)
	_run.call_deferred()


func _lamp(c: Color, reach: float) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.light_color = c
	l.omni_range = reach
	l.shadow_enabled = false
	l.visible = false
	add_child(l)
	return l


func _run() -> void:
	for i in 12:
		await get_tree().process_frame
	AudioServer.set_bus_mute(AudioServer.get_bus_index("Music"), true)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	Dismember.warm()
	var pl: Player = battle.player
	pl.level = Progression.MAX_LEVEL                 # every move
	pl._apply_level()
	pl.heal(pl.max_hp)
	battle._waiting.clear()                          # only the shots' own soldiers take the field
	battle.set_physics_process(false)                # and the mission stands still
	_light_work()
	await prerun(1.0)
	for n in PLAN[take].shots:
		if only.is_empty() or only.has(n):
			await call("s_" + n)
			_strike_set()
			_save()
	_save()
	print("[trailer] %s done: %d shots, %d frames" % [take, shots.size(), Engine.get_process_frames()])
	Loader.leave()


## The game's front page instead of a battle: everybody has joined, the campaign is on its way.
func _run_menu() -> void:
	for id in Fighters.ORDER:
		Campaign.xp[id] = 30000
	Campaign.won_over = ["halina", "nobody", "radek", "runa"]
	Campaign.unseen = []
	Campaign.unlocked = Campaign.STAGES.size()
	for r in [["foundry", "S", 9420], ["prison", "S", 9130], ["radio", "A", 8640], ["harbour", "A", 8210]]:
		Campaign.records["%s:mara" % r[0]] = {"rank": r[1], "score": r[2], "time": 742.0, "ko": 1240, "combo": 380}
	menu = load("res://scenes/main_menu.tscn").instantiate()
	get_tree().root.add_child(menu)
	Settings.apply_graphics()
	get_tree().root.msaa_3d = Viewport.MSAA_DISABLED
	var t0 := Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < 60000 and (Time.get_ticks_msec() - t0 < 3000 or not menu._coming.is_empty()):
		await get_tree().process_frame
	RenderingServer.render_loop_enabled = true
	for n in PLAN[take].shots:
		if only.is_empty() or only.has(n):
			await call("s_" + n)
	_save()
	print("[trailer] %s done: %d shots, %d frames" % [take, shots.size(), Engine.get_process_frames()])
	Loader.leave()


func _save() -> void:
	var file := "%s/%s.json" % [out, take]
	var all := shots.duplicate()
	if stills > 0.0 and FileAccess.file_exists(file):      # looking at a few shots again: the others stay known
		for s in JSON.parse_string(FileAccess.get_file_as_string(file)).shots:
			if not all.any(func(x): return x.name == s.name):
				all.append(s)
	var f := FileAccess.open(file, FileAccess.WRITE)
	f.store_string(JSON.stringify({"take": take, "fps": FPS, "offset": 0, "shots": all},      # (frame n of the game is picture n)
			"  "))
	f.close()


## The game's High quality without what costs a renderer on the processor most and shows least in a moving picture.
func _light_work() -> void:
	Settings.apply_graphics()
	get_tree().root.msaa_3d = Viewport.MSAA_DISABLED
	if scale3d < 1.0:
		get_tree().root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR
		get_tree().root.scaling_3d_scale = scale3d
		get_tree().root.fsr_sharpness = 0.3
	for w in get_tree().get_nodes_in_group("world_env"):
		var e: Environment = (w as WorldEnvironment).environment
		e.ssao_enabled = _opt.get("ao", false)
		e.ssil_enabled = false
		e.volumetric_fog_enabled = _opt.get("beams", false)


# --- every frame ---------------------------------------------------------------------------------------------------

func _process(delta: float) -> void:
	super(delta)
	if battle == null or not is_instance_valid(battle) or battle.hud == null:
		return
	if _hud:
		battle.hud.visible = true
	var real := 1.0 / FPS
	_jolt = maxf(0.0, _jolt - real * 2.4)
	if not _use_dcam:
		return
	# the hand that holds the camera, and the blows it feels
	var amp := 0.012 * float(_opt.get("hand", 0.6))
	var c := Game.clock()
	var way := Vector3(_noise.get_noise_2d(c, 3.0), _noise.get_noise_2d(c, 40.0), _noise.get_noise_2d(c, 90.0))
	dcam.global_position += dcam.global_basis * way * amp * 2.0
	dcam.rotate_object_local(Vector3.RIGHT, _noise.get_noise_2d(c * 1.2, 130.0) * amp * 0.8)
	dcam.rotate_object_local(Vector3.UP, _noise.get_noise_2d(c * 1.2, 170.0) * amp * 0.8)
	var j := minf(_jolt, 1.2) * minf(_jolt, 1.2) * float(_opt.get("jolt", 1.0))
	if j > 0.001:
		dcam.rotate_object_local(Vector3.RIGHT, _noise.get_noise_2d(c * 26.0, 210.0) * j * 0.05)
		dcam.rotate_object_local(Vector3.UP, _noise.get_noise_2d(c * 26.0, 250.0) * j * 0.05)
	if _opt.has("fov1"):
		dcam.fov = lerpf(_opt.fov, _opt.fov1, _ease(clampf((c - _shot_t0) / _shot_dur, 0.0, 1.0)))
	var at := _focus()
	if at.x != INF:
		_sharp(dcam.global_position.distance_to(at))
		var back := ((dcam.global_position - at) * Vector3(1, 0, 1)).normalized()
		var side := back.cross(Vector3.UP)
		_key.global_position = at + back * 2.1 + side * 1.6 + Vector3(0, 1.2, 0)
		_rim.global_position = at - back * 2.0 - side * 1.3 + Vector3(0, 1.5, 0)


## What the shot keeps sharp: a point, a figure's head, or nothing in particular.
func _focus() -> Vector3:
	var w = _opt.get("focus")
	if w is Vector3:
		return w
	if w is Node3D and is_instance_valid(w):
		return w.global_position + Vector3(0, float(_opt.get("head", 1.6)), 0)
	return Vector3(INF, INF, INF)


func _sharp(d: float) -> void:
	var soft := float(_opt.get("blur", 0.0))
	if soft <= 0.0:
		return
	_dof.dof_blur_far_enabled = true
	_dof.dof_blur_far_distance = d + 0.6 + d * 0.15
	_dof.dof_blur_far_transition = 2.0 + d * 0.8
	_dof.dof_blur_near_enabled = d > 1.6
	_dof.dof_blur_near_distance = maxf(d - 1.0, 0.3)
	_dof.dof_blur_near_transition = 0.6
	_dof.dof_blur_amount = soft


## Plays like a person: runs where the fight is, the stick held in the camera's space, while the camera drifts after them.
func _drive(delta: float) -> void:
	var pl: Player = battle.player
	var e := Game.nearest_unit(pl.global_position, 60.0, Game.TEAM_REGIME) as Unit
	for a in ["move_forward", "move_back", "move_left", "move_right"]:
		Input.action_release(a)
	if e == null:
		return
	var to := pl.flat_to(e.global_position)
	var want := atan2(-to.x, -to.z)
	battle.cam.yaw = lerp_angle(battle.cam.yaw, want, 1.0 - exp(-0.55 * delta))
	if to.length() > 2.4 + e.radius:
		var v := to.normalized().rotated(Vector3.UP, -battle.cam.yaw)
		Input.action_press("move_forward" if v.z < 0.0 else "move_back", absf(v.z))
		Input.action_press("move_right" if v.x > 0.0 else "move_left", absf(v.x))
		if to.length() > 4.5:
			return
	_ai_t -= delta
	if _ai_t <= 0.0:
		var step: Array = _pattern[_pi % _pattern.size()]
		_pi += 1
		tap(step[0])
		_ai_t = step[1]


func _hero(delta: float) -> void:
	if not _hud:
		super(delta)
		return
	battle.player.invuln = true
	_drive(delta)


# --- filming -------------------------------------------------------------------------------------------------------

## As in the first trailers, and `o` is the lens: fov (to fov1), focus (a figure or a point that is lit softly and stays
## sharp), blur (how soft the rest is), key (the lamps on a face), hand (how much the camera sways), jolt (how much it
## feels blows), ao, beams.
func film(n: String, dur: float, f: Callable, events: Dictionary = {}, o: Dictionary = {}) -> void:
	_lens(o)
	_cam_fn = f
	_use_dcam = true
	_shot_dur = dur
	await _roll(n, dur, events)
	_blank()


## A piece of something the game films itself: `job` is one of its cut-scenes, `parts` are [name, from, seconds] - or
## [name, from, seconds, camera move, lens], to film that part from somewhere else.
func film_parts(job: Callable, parts: Array, o: Dictionary = {}) -> void:
	var t0 := Game.clock()
	job.call()
	for p in parts:
		while Game.clock() - t0 < float(p[1]) - (LEAD + 0.5) / FPS:
			await get_tree().process_frame
		_lens(p[4] if p.size() > 4 else o)
		_use_dcam = p.size() > 3
		if _use_dcam:
			_cam_fn = p[3]
			_shot_dur = p[2]
		else:
			battle.cine.cam.current = true
		await _roll(p[0], p[2], {})
		_blank()
	battle.cine._skipped = true
	await prerun(0.8)


func _roll(n: String, dur: float, events: Dictionary) -> void:
	Unpack.all(get_tree().root)
	_marks = {}
	get_tree().root.disable_3d = stills > 0.0
	_shot_t0 = Game.clock()
	for i in LEAD:
		await get_tree().process_frame
	_shot_t0 = Game.clock()
	var start := Engine.get_process_frames()
	var fired := {}
	var next := 0.0
	var ms := Time.get_ticks_msec()
	var used: Array = _cuts.get(n, [])
	while Game.clock() - _shot_t0 < dur - 0.001:
		var t := Game.clock() - _shot_t0
		if _marks.has("stop"):
			break
		if not used.is_empty() and stills == 0.0:
			if used.all(func(w): return t > w[1]):
				break
			get_tree().root.disable_3d = not used.any(func(w): return t >= w[0] and t <= w[1])
		for k in events:
			if t >= float(k) and not fired.has(k):
				fired[k] = true
				(events[k] as Callable).call()
		await get_tree().process_frame
		if stills > 0.0 and t >= next - 0.001:
			next += 1.0 / stills
			_still(n, t)
	var stop := Engine.get_process_frames()
	shots.append({"name": n, "start": start, "end": stop, "marks": _marks.duplicate()})
	var at := {}
	for k in _marks:
		at[k] = snappedf(float(_marks[k] - start) / FPS, 0.01)
	print("[trailer] %s %.1f s, %d frames, %.2f s each, %d figures, marks %s" % [n, float(stop - start) / FPS, stop - start,
		(Time.get_ticks_msec() - ms) / 1000.0 / maxi(1, stop - start), Game.units.size(), at])
	_marks = {}


func _still(n: String, t: float) -> void:
	get_tree().root.disable_3d = false
	RenderingServer.force_draw(false, 1.0 / FPS)
	get_tree().root.disable_3d = true
	get_tree().root.get_texture().get_image().save_jpg("%s/%s.%s.%05.2f.jpg" % [out, take, n, t], 0.88)


## Notes the moment when `so` comes true, as mark `n` ("stop" ends the shot).
func watch(n: String, so: Callable) -> void:
	while not so.call():
		await get_tree().process_frame
	mark(n)


func mark(n: String) -> void:
	if not _marks.has(n):
		_marks[n] = Engine.get_process_frames()


func _lens(o: Dictionary) -> void:
	_opt = o
	_jolt = 0.0
	dcam.fov = o.get("fov", 45.0)
	dcam.attributes = _dof if float(o.get("blur", 0.0)) > 0.0 else null
	_key.light_energy = float(o.get("key", 0.0))
	_rim.light_energy = float(o.get("key", 0.0)) * 1.1
	_key.visible = _key.light_energy > 0.0
	_rim.visible = _key.visible
	_light_work()


## Nobody sees what happens now: black pictures. (Without any, the graphics driver would never clear the particles' upload
## buffers and stop dead at every splash of blood.)
func _blank() -> void:
	_use_dcam = false
	_hud = false
	_key.visible = false
	_rim.visible = false
	if battle and is_instance_valid(battle) and battle.hud:
		battle.hud.visible = false
	get_tree().root.disable_3d = true
	RenderingServer.render_loop_enabled = true


## The last blow on a beaten boss or officer, filmed by the game itself (Finisher) at the place `at`: from `from` (one of
## the film's moments, and seconds before or after it) on for `dur` seconds. Its moments become marks.
func film_last(n: String, what: String, at: Vector3, yaw: float, from: String, off: float, dur: float, v := 1,
		dist := 3.6) -> void:
	var fin: Finisher = battle.finisher
	var pl: Player = battle.player
	var fwd := Vector3(sin(deg_to_rad(yaw)), 0, cos(deg_to_rad(yaw)))     # from the hero to the beaten
	Game.skip_cutscenes = false
	Enemy.hold = true
	wipe(at, 60.0, 9.0)
	stand(at - fwd * dist, fwd)
	var u := _victim(what)
	u.position = at
	battle.units_root.add_child(u)
	u.face_now(-fwd)
	for i in 16:
		var an := deg_to_rad(yaw) + (i - 7.5) * 0.34
		var q := at + Vector3(sin(an), 0, cos(an)) * (6.2 + (i % 3) * 1.4)
		if battle.level.is_open(q):
			soldier(Enemy.Kind.GRUNT if i % 4 else Enemy.Kind.SHIELD, q, at - q)
	await prerun(0.2)
	fin._variant[what] = v - 1
	fin._common_at = -1000.0
	u.last_attacker = pl
	for i in 6:
		if not u.broken and not u.dead:
			u.take_hit({"damage": 99999.0, "kind": "heavy", "dir": fwd, "source": pl, "force": 4.0, "guard_break": true})
	for i in 30:                                       # the last phase sends out a shock wave: let it pass
		pl.global_position = at - fwd * dist
		await get_tree().process_frame
	var tries := 0
	while not fin.playing and tries < 160:
		fin.strike()
		tries += 1
		await get_tree().process_frame
	if not fin.playing:
		push_warning("trailer: no film of the last blow on %s" % what)
		return
	var moments: Dictionary = FinisherMeta.TAKES[fin.take].marks
	var t0 := float(moments.get(from, 0.0)) + off
	print("[trailer] last blow %s, %s, from %.2f" % [fin.take, moments, t0])
	while fin.playing and fin.clock < t0:
		await get_tree().process_frame
	_lens({"head": 1.4})
	var watch := func():
		while fin.playing:
			for k in moments:
				if fin.clock >= float(moments[k]):
					mark(k)
			await get_tree().process_frame
	watch.call()
	await _roll(n, dur, {})
	_blank()
	fin._skip_asked = true
	for i in 40:
		if not fin.playing:
			break
		fin._real = 99.0
		await get_tree().process_frame
	Game.skip_cutscenes = true
	Enemy.hold = false


func _victim(what: String) -> Unit:
	match what:
		"officer":
			var o := Enemy.create(Enemy.Kind.OFFICER)
			o.story = true
			return o
		"duelist":
			return Enemy.create(Enemy.Kind.DUELIST)
		"rider":
			return Enemy.create(Enemy.Kind.MOUNTED)
		"apc":
			return ArmoredCar.new()
	return Boss.new().setup_boss(what)


# --- setting a scene -----------------------------------------------------------------------------------------------

## A point seen from where the hero stood when the shot was set up: right, up, ahead (metres).
func at(r: float, u: float, f: float) -> Vector3:
	return _o + _r * r + Vector3.UP * u + _f * f


## The hero stands at `p` and looks along `face`; the shot's directions start here.
func stand(p: Vector3, face: Vector3) -> void:
	var pl: Player = battle.player
	fight(false)
	pl._interrupt()
	pl.state = Unit.State.IDLE
	pl.knock = Vector3.ZERO
	pl.hp = pl.max_hp
	place_hero(p, face)
	pl.face_now(face)
	pl._tick_from = p
	pl.play("idle", 0.0)
	_o = p
	_f = (face * Vector3(1, 0, 1)).normalized()
	_r = _f.cross(Vector3.UP)


## Everybody else within `r` metres of `p` is gone, and so are their weapons, their blood and what they dropped - and
## the sandbags, crates and barriers within `bare` metres, which would hide who stands behind them.
func wipe(p: Vector3, r: float, bare := 0.0) -> void:
	for n in battle.level.props_root.get_children():
		var what := String(n.get_meta("prop", ""))
		if n is Node3D and (what in Level.MOVABLE and what != "car_wreck" or what == "mg_nest") \
				and n.global_position.distance_to(p) < bare:
			n.visible = false
	for n in battle.find_children("*", "MgNest", true, false):
		if n.global_position.distance_to(p) < bare:
			n.visible = false
	for u in battle.units_root.get_children():
		if u == battle.player or u is Helper and u.companion:
			continue
		if u is Unit and u.global_position.distance_to(p) < r:
			Game.unregister(u)
			u.queue_free()
	for c in battle.civilians.people:
		if c.node.global_position.distance_to(p) < r:
			c.node.visible = false
	_clear_pickups(p, r)
	Gore.wipe(0.0)
	battle.finisher.waiting.clear()


func soldier(kind: int, p: Vector3, face: Vector3, hp := 0.0) -> Enemy:
	var e := Enemy.create(kind)
	e.position = p
	e.drop_chance = 0.0
	battle.units_root.add_child(e)
	e.face_now(face)
	if hp > 0.0:
		e.max_hp = hp
		e.hp = hp
	return e


## Ranks of soldiers `cols` wide and `rows` deep, their front `first` metres ahead of the hero, facing them. `mix`: the kinds.
func ranks(cols: int, rows: int, first: float, dx := 1.35, dz := 1.7, mix: Array = [Enemy.Kind.GRUNT], hp := 0.0,
		shift := 0.0) -> Array:
	var men := []
	for j in rows:
		for i in cols:
			var q := at(shift + (i - (cols - 1) * 0.5) * dx + randf_range(-0.08, 0.08), 0.0, first + j * dz
					+ randf_range(-0.08, 0.08))
			if battle.level.is_open(q):
				men.append(soldier(mix[(i * 7 + j * 3) % mix.size()], q, -_f, hp))
	return men


## `n` soldiers scattered round `c` between `r0` and `r1` metres, all looking at it.
func round_up(c: Vector3, n: int, r0: float, r1: float, mix: Array = [Enemy.Kind.GRUNT], hp := 0.0, a0 := 0.0,
		a1 := 360.0) -> Array:
	var men := []
	for i in n:
		var a := deg_to_rad(lerpf(a0, a1, (i + 0.5) / n))
		var q := c + (_f * cos(a) + _r * sin(a)) * lerpf(r0, r1, fmod(i * 0.618, 1.0))
		if battle.level.is_open(q):
			men.append(soldier(mix[i % mix.size()], q, c - q, hp))
	return men


## Somebody who only plays a part: a model with a face, doing `anim`.
func extra(model: String, p: Vector3, face: Vector3, anim := "idle", pace := 1.0) -> Node3D:
	var n: Node3D = Game.model(model).instantiate()
	CharShading.apply(n)
	FaceLife.add(n, model)
	battle.add_child(n)
	n.position = p
	n.rotation.y = atan2(face.x, face.z)
	act(n, anim, pace, randf())
	_set.append(n)
	return n


func act(n: Node3D, anim: String, pace := 1.0, from := 0.0, blend := 0.2) -> void:
	var ap := n.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.has_animation(anim):
		if anim in ["idle", "cheer", "walk", "run", "cower", "wave", "pull"]:
			ap.get_animation(anim).loop_mode = Animation.LOOP_LINEAR
		ap.play(anim, blend, pace)
		if from > 0.0:
			ap.seek(from * ap.get_animation(anim).length, true)


## A thing that stands about in this shot only.
func prop(what: String, p: Vector3, yaw := 0.0) -> Node3D:
	var n: Node3D = battle.level.place(what, p, yaw, false)
	_set.append(n)
	return n


## All nine, one after the other, in the light of the fighter select.
func s_fighters() -> void:
	menu._show_stages()
	menu._show_select()
	menu._pick("runa")
	await prerun(3.0)
	var ev := {}
	for i in Fighters.ORDER.size():
		ev[0.3 + i * 0.45] = _into_the_light.bind(Fighters.ORDER[i])
	await _roll("fighters", 5.0, ev)
	_blank()


## Without the run from the camp fire.
func _into_the_light(id: String) -> void:
	var was: String = menu._shown
	menu._pick(id)
	for who in [was, id]:
		if menu._heroes.has(who):
			var h: Node3D = menu._heroes[who]
			var here: bool = who == id
			h.position = menu.FRONT if here else menu._homes[who][0]
			h.rotation.y = menu._facing(who) if here else float(menu._homes[who][1])
			menu._doing[who] = ""
			menu._hero_anim(who, "victory" if here else "idle", 0.0)


func s_campaign() -> void:
	menu._pick("mara")
	menu._show_stages()
	menu._stage_pick(0)
	await prerun(3.0)
	var ev := {}
	for i in Campaign.STAGES.size():
		ev[0.3 + i * 0.45] = (menu._stage_buttons[i] as Control).grab_focus
	await _roll("campaign", 3.4, ev)
	_blank()


func _strike_set() -> void:
	for n in _set:
		if is_instance_valid(n):
			n.queue_free()
	_set.clear()
	Enemy.hold = false
	Engine.time_scale = 1.0


## Along the stage's own flight over the map, from `s0` to `s1` of the way.
func flight(n: String, dur: float, s0: float, s1: float, o: Dictionary = {}) -> void:
	var d: Dictionary = battle.intro_data()
	var ln := Cinematics._lengths(d.pts)
	await film(n, dur, func(t: float) -> Array:
		var s := lerpf(s0, s1, _ease(t) * 0.25 + t * 0.75)
		return [Cinematics._spline(d.pts, ln, s), Cinematics._spline(d.looks, ln, s)], {}, o)


## A straight move seen from the hero: positions and look-at points as right, up, ahead.
func glide(p0: Vector3, p1: Vector3, l0: Vector3, l1: Vector3, smooth := true) -> Callable:
	return dolly(at(p0.x, p0.y, p0.z), at(p1.x, p1.y, p1.z), at(l0.x, l0.y, l0.z), at(l1.x, l1.y, l1.z), smooth)


## Rides along with the hero; the same measures, from where they are.
func along(p0: Vector3, p1: Vector3, l0: Vector3, l1: Vector3, lag := 9.0) -> Callable:
	var turn := func(v: Vector3) -> Vector3: return _r * v.x + Vector3.UP * v.y + _f * v.z
	var c := [battle.player.visual_origin()]        # (an array, so that the function below can change it)
	return func(t: float) -> Array:
		var e := _ease(t) * 0.4 + t * 0.6
		c[0] = (c[0] as Vector3).lerp(battle.player.visual_origin(), 1.0 - exp(-lag / FPS))
		return [c[0] + turn.call(p0.lerp(p1, e)), c[0] + turn.call(l0.lerp(l1, e))]


## The hero's move `n`, now.
func go(n: String) -> void:
	var pl: Player = battle.player
	walk(Vector3.ZERO)
	pl.move_dir = Vector3.ZERO
	pl.face_now(_f)
	if n == "musou":
		pl.fury = Player.FURY_MAX
		pl._start_musou()
	else:
		pl._begin(n, 1.0)


## The stage's whole flight, for looking round (never in the trailer).
func s_scout() -> void:
	await prerun(0.4)
	await flight("scout", 16.0, 0.0, 1.0, {"fov": 50.0})


## Towards the sun, on the level.
func _sunward() -> Vector3:
	var suns := get_tree().get_nodes_in_group("sun")
	var v: Vector3 = (suns[0] as DirectionalLight3D).global_basis.z * Vector3(1, 0, 1)
	return v.normalized() if v.length() > 0.05 else SOUTH


## A close look at the fighter: half lit by the sun, everything behind them soft. `turn`: degrees between their eyes and the
## sun, `side`: on which side of them the camera stands, `anim`: what they do, from `cue` seconds on.
func _look_at(p: Vector3, turn: float, side := 1.0, anim := "victory", cue := 0.25, o := {}) -> void:
	var pl: Player = battle.player
	wipe(p, 45.0, 11.0)
	stand(p, _sunward().rotated(Vector3.UP, deg_to_rad(turn)))
	FaceLife.hold(pl, String(o.get("mood", "angry")))
	await prerun(0.6)
	var near := float(o.get("near", 1.95))
	var lens := {"fov": 36.0, "focus": pl, "blur": 0.06, "key": 0.55, "hand": 0.5}
	lens.merge(o, true)
	await film("look", 2.8, glide(Vector3(0.75 * side, 1.38, near + 0.55), Vector3(0.6 * side, 1.5, near), Vector3(0.0, 1.42, 0),
		Vector3(0.0, 1.5, 0)), {cue: func(): perform(anim)}, lens)
	FaceLife.hold(pl, "")
	pl.puppet = false
	pl.state = Unit.State.IDLE


## The hero plays one of their poses and nothing else.
func perform(anim: String, pace := 1.0) -> void:
	var pl: Player = battle.player
	if anim == "victory":
		pl.celebrate()
	elif pl.has_anim(anim):
		pl.puppet = true
		pl.play(anim, 0.2, pace, true)


## One of the five who hold the city: close, from below, roaring. `men`: who stands behind them.
func _tyrant(n: String, id: String, c: Vector3, face: Vector3, men: Array, o := {}) -> void:
	wipe(c, 60.0, 14.0)
	stand(c + face * 14.0, -face)
	battle.player.visible = false
	Enemy.hold = true
	var b: Boss = _victim(id)
	b.position = c
	battle.units_root.add_child(b)
	b.face_now(face)
	var r := face.cross(Vector3.UP)
	for i in 12:
		var x := (1.9 + (i / 2) * 1.25) * (1.0 if i % 2 else -1.0)
		var q := c + r * x - face * (2.2 + (i % 3) * 0.9)
		if battle.level.is_open(q):
			soldier(men[(i / 2) % men.size()], q, face)
	await prerun(0.7)
	var up := float(o.get("tall", 1.0))
	var lens := {"fov": 40.0, "focus": b, "head": 1.75 * up, "blur": 0.045, "key": 0.8, "hand": 0.7, "jolt": 1.2}
	lens.merge(o, true)
	var far := float(o.get("far", 1.0))
	r *= float(o.get("side", 1.0))
	await film(n, float(o.get("dur", 3.0)), dolly(c + (face * 3.7 + r * 1.35) * far + Vector3(0, 0.75, 0), c + (face * 2.9 + r * 1.0) * far + Vector3(0, 0.85, 0),
		c + Vector3(0, 1.6 * up, 0), c + Vector3(0, 1.72 * up, 0)), {0.3: func():
			b.cinematic_roar(false)          # without the shock wave: its dust would hide them
			mark("roar")}, lens)
	battle.player.visible = true


func s_brask() -> void:
	time_of_day(0.965)
	await _tyrant("brask", "brask", Vector3(3, 0, -43), SOUTH, [Enemy.Kind.SHIELD, Enemy.Kind.FLAMER, Enemy.Kind.GRUNT])


func s_marr() -> void:
	time_of_day(0.46)
	await _tyrant("marr", "marr", Vector3(0, 0, 6), SOUTH, [Enemy.Kind.DOG, Enemy.Kind.RIOT, Enemy.Kind.GRUNT], {"key": 1.7})


func s_kreutz() -> void:
	time_of_day(0.02)
	await _tyrant("kreutz", "kreutz", Vector3(0, 0, -48), SOUTH, [Enemy.Kind.OFFICER, Enemy.Kind.RIFLE, Enemy.Kind.GRUNT])


# --- Mara: the city, its people, the army, Vorn ----------------------------------------------------------------------

## The Ministry and its clock tower before the endless roofs.
func s_ministry() -> void:
	time_of_day(0.05)
	stand(Vector3(0, 0, 160), NORTH)
	await prerun(0.5)
	await film("ministry", 7.4, dolly(Vector3(-47, 42.5, -159), Vector3(-33, 34.5, -145), Vector3(4, 17, -60),
		Vector3(5, 18, -50)), {}, {"fov": 42.0, "ao": true})


## What the Directorate thinks of her: a wanted poster, and a patrol that does not even look.
func s_wanted() -> void:
	time_of_day(0.05)
	var w := _poster()
	var n := (w.global_basis.z * Vector3(1, 0, 1)).normalized()
	var q := w.global_position * Vector3(1, 0, 1)
	var s := Vector3.UP.cross(n)                    # along the wall, to the right of who looks at it
	wipe(q, 60.0, 9.0)
	stand(q + n * 24.0, n)
	Enemy.hold = true
	for i in 4:
		var e := soldier(Enemy.Kind.RIFLE if i == 1 else Enemy.Kind.GRUNT, q + n * 1.25 + s * (0.9 - i * 1.25), s)
		e.puppet = true
		e.play("walk", 0.0)
		e.create_tween().tween_property(e, "global_position", e.global_position + s * 9.0, 6.0)
	await prerun(0.2)
	await film("wanted", 3.6, dolly(q + n * 3.1 + s * 0.9 + Vector3.UP * 1.55, q + n * 1.75 + s * 0.35 + Vector3.UP * 1.7,
		q + Vector3.UP * 1.72, q + Vector3.UP * 1.76), {}, {"fov": 40.0, "focus": w.global_position, "blur": 0.06, "hand": 0.4})


## The wanted poster on the south side of the market: brick, and the evening sun on it.
func _poster() -> Sprite3D:
	var best: Sprite3D = null
	for p in battle.level.posters:
		if p is Sprite3D and p.texture == WantedPoster.texture_for(battle.level) \
				and (best == null or p.global_position.distance_to(Vector3(20, 1.7, -38.7)) < best.global_position.distance_to(Vector3(20, 1.7, -38.7))):
			best = p
	return best


## The Iron Guard at attention on the square.
func s_guards() -> void:
	time_of_day(0.05)
	wipe(Vector3(0, 0, 20), 90.0)
	stand(Vector3(0, 0, 40), NORTH)
	Enemy.hold = true
	ranks(16, 5, 6.0, 1.3, 1.6, [Enemy.Kind.GRUNT, Enemy.Kind.GRUNT, Enemy.Kind.RIFLE])
	await prerun(0.6)
	var near: Vector3 = at(-1.0, 1.55, 6.0)
	await film("guards", 3.4, glide(Vector3(-6.4, 0.75, 3.2), Vector3(-3.4, 1.0, 3.5), Vector3(-1.6, 1.5, 7.5),
		Vector3(1.6, 1.6, 7.5)), {}, {"fov": 40.0, "focus": near, "blur": 0.04})


## The people nobody asked: shoulder to shoulder at the rebels' camp, tools in their hands.
func s_people() -> void:
	time_of_day(0.06)
	var p: Vector3 = battle.level.player_start
	wipe(p, 60.0)
	stand(p + Vector3(0, 0, 14), NORTH)
	var who := ["civilian_c", "worker_a", "civilian_b", "militia_b", "civilian_a", "rebel_b", "militia_a", "worker_b"]
	var row := []
	for i in who.size():
		row.append(extra(who[i], p + Vector3(-3.6 + i * 1.02, 0, 0.12 * (i % 2)), NORTH, "idle", 0.9))
	for i in 9:
		extra(["rebel_a", "civilian_b", "worker_b", "civilian_c", "rebel_b"][(i + 2) % 5], p + Vector3(-4.2 + i * 1.05, 0, 1.5 + 0.2 * (i % 2)),
			NORTH, "idle", 1.0)
	await prerun(0.6)
	await film("people", 6.0, dolly(p + Vector3(-3.9, 1.5, -2.5), p + Vector3(2.4, 1.55, -2.3), p + Vector3(-2.4, 1.48, 0.5),
		p + Vector3(3.2, 1.5, 0.5), false), {}, {"fov": 38.0, "focus": p + Vector3(0, 1.5, 0), "blur": 0.05, "key": 0.5})


func s_reveal() -> void:
	time_of_day(0.06)
	var pl: Player = battle.player
	var p: Vector3 = battle.level.player_start
	wipe(p, 60.0)
	stand(p, NORTH)
	for i in 12:
		var x := (-3.3 - (i % 3) * 1.5) if i % 2 else (3.3 + (i % 3) * 1.5)
		extra(["rebel_a", "rebel_b", "militia_a", "worker_a"][i % 4], p + Vector3(x, 0, 1.6 + (i / 4) * 1.5), NORTH, "idle", 0.9)
	await prerun(0.5)
	FaceLife.hold(pl, "angry")
	await film("reveal", 6.2, dolly(p + Vector3(2.9, 0.5, -5.2), p + Vector3(1.55, 1.45, -1.9), p + Vector3(0, 1.4, 0),
		p + Vector3(-0.05, 1.62, 0)), {2.6: func():
			pl.celebrate()
			for n in _set: act(n, "cheer", randf_range(0.9, 1.1), randf() * 0.3)},
		{"fov": 42.0, "fov1": 34.0, "focus": pl, "blur": 0.05, "key": 0.6})
	FaceLife.hold(pl, "")


## One against the whole Guard: nobody moves yet.
func s_army() -> void:
	time_of_day(0.07)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, 10), 110.0)
	stand(Vector3(0, 0, 44), NORTH)
	Enemy.hold = true
	ranks(19, 15, 11.0, 1.55, 2.0, [Enemy.Kind.GRUNT, Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.GRUNT, Enemy.Kind.SHIELD])
	await prerun(0.8)
	await film("army", 3.8, glide(Vector3(0.9, 1.2, -3.6), Vector3(1.1, 4.4, -5.6), Vector3(-0.4, 1.7, 10.0),
		Vector3(-0.2, 0.6, 14.0)), {}, {"fov": 46.0, "focus": pl, "hand": 0.4})


## ... and then she runs at them.
func s_charge() -> void:
	time_of_day(0.07)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, 10), 110.0)
	stand(Vector3(0, 0, 50), NORTH)
	Enemy.hold = true
	ranks(17, 11, 16.5, 1.55, 1.9, [Enemy.Kind.GRUNT, Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.SHIELD], 1.0)
	await prerun(0.6)
	walk(NORTH)
	await film("charge", 4.4, along(Vector3(1.5, 0.7, -2.6), Vector3(1.9, 1.3, -4.6), Vector3(-0.3, 1.5, 8.0), Vector3(0, 1.2, 6.0)),
		{0.6: func(): Enemy.hold = false, 1.85: func(): go("charge5")}, {"fov": 54.0, "focus": pl, "hand": 1.6})


## The Red Whirlwind in the thick of it.
func s_whirl() -> void:
	time_of_day(0.07)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, 10), 110.0)
	stand(Vector3(0, 0, 30), NORTH)
	Enemy.hold = true
	round_up(_o, 52, 1.6, 6.6, [Enemy.Kind.GRUNT, Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.SHIELD], 1.0, -138.0, 138.0)
	await prerun(0.5)
	await film("whirl", 4.0, orbit_at(_o, 6.0, 1.3, -14.0, 16.0, 1.5), {0.5: func(): go("charge4"), 1.95: func(): go("charge5")},
		{"fov": 48.0, "focus": pl, "hand": 1.0})


## The uprising runs into the Guard.
func s_clash() -> void:
	time_of_day(0.07)
	var c := Vector3(0, 0, 34)
	wipe(c, 110.0)
	stand(c + Vector3(-4, 0, 9), NORTH)
	for i in 60:
		var e := soldier([Enemy.Kind.GRUNT, Enemy.Kind.SHIELD, Enemy.Kind.GRUNT][i % 3], c + Vector3(-11.0 + (i % 15) * 1.6, 0, -7.0 - (i / 15) * 1.7), SOUTH, 140.0)
		e.alert()
	for i in 46:
		var a := Militia.new() if i % 4 == 3 else Ally.new()
		a.position = c + Vector3(-10.5 + (i % 15) * 1.55, 0, 7.5 + (i / 15) * 1.7)
		battle.units_root.add_child(a)
	await prerun(0.35)
	fight(true)
	await film("clash", 4.4, dolly(c + Vector3(-12.5, 1.5, 4.0), c + Vector3(-9.0, 1.7, 5.0), c + Vector3(2, 1.4, -0.5), c + Vector3(3, 1.2, -7.0)),
		{}, {"fov": 46.0, "hand": 1.5, "jolt": 1.2})
	fight(false)


## A watchtower comes down on the squad below.
func s_tower() -> void:
	time_of_day(0.1)
	var tower: Watchtower = null
	for w in battle.level.towers:
		if w.standing() and (tower == null or w.global_position.distance_to(Vector3(0, 0, 40)) < tower.global_position.distance_to(Vector3(0, 0, 40))):
			tower = w
	if tower == null:
		return
	var tp := tower.global_position
	var fall := ((Vector3(0, 0, 34) - tp) * Vector3(1, 0, 1)).normalized()
	wipe(tp, 60.0)
	stand(tp - fall * 3.4 + fall.cross(Vector3.UP) * 1.6, fall)
	Enemy.hold = true
	for i in 14:
		var q := tp + fall * (4.0 + (i / 4) * 1.5) + fall.cross(Vector3.UP) * ((i % 4) - 1.5) * 1.6
		if battle.level.is_open(q):
			soldier(Enemy.Kind.GRUNT, q, fall)
	await prerun(0.5)
	var side := fall.cross(Vector3.UP)
	for d in [16.5, -16.5, 14.5, -14.5, 12.5, -12.5]:      # from the side where no house stands
		if range(12).all(func(k): return battle.level.is_open(tp + fall * 4.5 + side * d * (0.3 + k * 0.07))):
			side *= d / 16.5
			break
	await film("tower", 4.6, dolly(tp + fall * 4.0 + side * 16.5 + Vector3(0, 1.3, 0), tp + fall * 5.5 + side * 14.0 + Vector3(0, 1.4, 0),
		tp + Vector3(0, 5.0, 0) + fall * 2.0, tp + Vector3(0, 3.0, 0) + fall * 5.0), {0.4: func(): go("charge3"),
		0.95: func(): tower.damage(99999.0, fall, true)}, {"fov": 52.0, "hand": 0.8, "jolt": 1.4})


## A strongpoint changes hands: the red flag goes up and the quarter comes out to cheer.
func s_free() -> void:
	time_of_day(0.12)
	var pl: Player = battle.player
	var o: Outpost = battle.outposts[1]
	var c := o.global_position
	wipe(c, 70.0)
	stand(c + Vector3(0, 0, 4.6), SOUTH)
	battle.level.liberate_area(c, 45.0)
	battle.level.place("flag_rebel", c, 0.0, false)
	if is_instance_valid(o._flag):
		o._flag.visible = false
	for i in 20:
		var a := deg_to_rad(-100.0 + i * 10.5)
		var q := c + Vector3(sin(a), 0, cos(a)) * (3.4 + (i % 3) * 1.25) + Vector3(0, 0, 0.6)
		if absf(q.x - c.x - 1.0) < 1.7 and q.z > c.z + 2.0:
			q.x += 3.4 if q.x > c.x + 1.0 else -2.6
		extra(["rebel_a", "civilian_b", "militia_a", "rebel_b", "worker_a", "militia_b", "civilian_a"][i % 7], q, c + Vector3(0, 0, 9) - q, "cheer",
			randf_range(0.85, 1.15))
	await prerun(0.4)
	await film("free", 4.6, dolly(c + Vector3(3.6, 0.7, 12.0), c + Vector3(2.4, 1.2, 9.6), c + Vector3(0, 3.6, 0), c + Vector3(0, 2.7, 0)),
		{0.15: func(): pl.celebrate()}, {"fov": 46.0, "hand": 0.7})


## What it looks like to play it: her own camera, everything on the screen, and the thousandth soldier.
func s_play() -> void:
	time_of_day(0.08)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, 10), 110.0)
	stand(Vector3(0, 0, 46), NORTH)
	battle.cam.yaw = 0.0
	Game.ko_count = 950
	round_up(at(0, 0, 9), 70, 1.5, 13.0, [Enemy.Kind.GRUNT, Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.SHIELD, Enemy.Kind.GRUNT], 60.0)
	ranks(14, 4, 24.0, 1.7, 1.9, [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE], 60.0)
	for u in battle.units_root.get_children():
		if u is Enemy:
			u.alert()
	await prerun(0.4)
	_hud = true
	_opt = {}
	battle.cam.cam.current = true
	var mute := Control.new()                       # nobody talks into this one
	mute.visible = false
	battle.hud.add_child(mute)
	battle.hud.dialogue.reparent(mute)
	watch("thousand", func(): return Game.ko_count >= 1000)
	watch("stop", func(): return _marks.has("thousand") and Engine.get_process_frames() > int(_marks.thousand) + 1.7 * FPS)
	await _roll("play", 6.6, {1.0: func(): Game.ko_count = maxi(Game.ko_count, 975)})      # (the counter is not in the trailer yet)
	_blank()


func s_vorn() -> void:
	time_of_day(0.12)
	battle.level.open_gate()
	await _tyrant("vorn", "vorn", Vector3(6.4, 0, -78.8), SOUTH, [Enemy.Kind.SHIELD, Enemy.Kind.RIFLE, Enemy.Kind.GRUNT],
		{"tall": 1.16, "dur": 3.6, "far": 1.3, "side": -1.0})


func s_vorn_last() -> void:
	time_of_day(0.12)
	battle.level.open_gate()
	await film_last("vorn_last", "vorn", Vector3(0, 0, -85), 180.0, "sweep", -0.1, 5.6)


## The statue comes down at sunrise.
func s_statue() -> void:
	wipe(Vector3(0, 0, -70), 90.0, 18.0)
	stand(Vector3(0, 0, -50), NORTH)
	Game.skip_cutscenes = false
	battle.level.open_gate()
	var bronze: Node3D = battle.level.statue_pivot
	watch("crash", func(): return not is_instance_valid(bronze) or bronze.rotation.x > deg_to_rad(87.0))
	await film_parts(func(): battle.cine.ending(), [
		["heave", 2.2, 2.6, dolly(Vector3(2.5, 0.75, -65.2), Vector3(1.9, 0.95, -64.6), Vector3(0.6, 1.25, -59), Vector3(0.9, 1.3, -59)),
			{"fov": 40.0, "hand": 1.2, "focus": Vector3(0.4, 1.4, -61.4), "blur": 0.05}],
		["pull", 5.0, 2.35],
		["fall", 7.5, 5.8, dolly(Vector3(8.6, 0.6, -58.6), Vector3(7.8, 0.8, -59.4), Vector3(-1.5, 5.5, -71), Vector3(-1.5, 4.3, -70), false),
			{"fov": 47.0, "hand": 0.9, "ao": true}],
		["dawn", 13.9, 4.6]], {"ao": true})




# --- Tomas: the Foundry ---------------------------------------------------------------------------------------------

func s_works() -> void:
	time_of_day(0.965)
	stand(Vector3(0, 0, 66), NORTH)
	await prerun(0.6)
	await flight("works", 4.4, 0.125, 0.245, {"fov": 48.0, "ao": true})


func s_look() -> void:
	match take:
		"tomas":
			time_of_day(0.965)
			await _look_at(Vector3(0, 0, -30), 40.0, 1.0)
		"august":
			time_of_day(0.965)
			await _look_at(Vector3(4, 0, -34), 150.0, -1.0, "pose")
		"radek":
			time_of_day(0.46)
			await _look_at(Vector3(0, 0, 46), 30.0, 1.0, "pose", 0.25, {"key": 1.3, "near": 2.2})
		"vesna":
			time_of_day(0.0)
			await _look_at(Vector3(0, 0, 14), 42.0, -1.0, "victory", 0.25, {"near": 1.35})
		"ivo":
			time_of_day(0.0)
			await _look_at(Vector3(0, 0, 14), -40.0, 1.0)
		"runa":
			time_of_day(0.0)
			await _look_at(Vector3(0, 0, -44), 40.0, 1.0, "pose")
		"halina":
			await _look_at(Vector3(0, 0, -44), 45.0, 1.0)
		"nobody":
			time_of_day(0.42)
			await _look_at(Vector3(0, 0, 40), 180.0, 1.0, "march", 0.1, {"key": 1.5})


## Three flamethrowers, and one man with a hammer who runs straight through.
func s_fire() -> void:
	time_of_day(0.965)
	wipe(Vector3(0, 0, -34), 60.0, 16.0)
	stand(Vector3(0, 0, -23.0), NORTH)
	for i in 3:
		var f := soldier(Enemy.Kind.FLAMER, at((i - 1) * 2.4, 0, 12.6 + absf(i - 1) * 0.4), -_f, 30.0)
		f.alert()
		f.cooldown = 0.0
	await prerun(0.3)
	walk(_f)
	await film("fire", 2.6, along(Vector3(1.75, 1.0, -3.4), Vector3(1.5, 1.2, -2.9), Vector3(-0.35, 1.25, 5.0), Vector3(-0.35, 1.25, 5.0)),
		{0.62: func(): go("charge3")}, {"fov": 47.0, "hand": 1.2, "jolt": 1.4})


## The balloon has seen them: mortars fall on the works, and on the Directorate's own men.
func s_mortars() -> void:
	time_of_day(0.965)
	var c := Vector3(0, 0, -38)
	wipe(c, 60.0, 14.0)
	stand(c + Vector3(0, 0, 13), NORTH)
	Enemy.hold = true
	ranks(7, 4, 8.0, 1.7, 1.8, [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.SHIELD], 1.0)
	await prerun(0.3)
	SpotterBalloon.strike(c + Vector3(0, 0, 1.0), 6, 4.5)
	await prerun(0.7)
	await film("mortars", 4.0, glide(Vector3(2.4, 1.2, -1.0), Vector3(2.0, 1.4, 0.0), Vector3(-0.6, 1.9, 12), Vector3(-0.6, 1.9, 12)),
		{}, {"fov": 46.0, "hand": 1.1, "jolt": 1.6})


## Earthshaker: a leap, and the ground gives way under the whole squad.
func s_quake() -> void:
	time_of_day(0.965)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, -36), 60.0, 14.0)
	stand(Vector3(0, 0, -34), SOUTH)
	Enemy.hold = true
	round_up(_o, 40, 1.7, 6.4, [Enemy.Kind.GRUNT, Enemy.Kind.SHIELD, Enemy.Kind.GRUNT, Enemy.Kind.RIFLE], 1.0, 42.0, 318.0)
	await prerun(0.5)
	await film("quake", 3.6, glide(Vector3(1.3, 0.7, 6.8), Vector3(0.8, 0.8, 5.8), Vector3(0, 1.9, 0), Vector3(0, 1.4, 0)),
		{0.45: func(): go("charge5"), 1.22: func(): Game.slowmo(0.3, 0.5)}, {"fov": 46.0, "focus": pl, "hand": 0.8, "jolt": 1.6})



## The armoured car's last seconds: Tomas on its roof with a charge in his hand.
func s_car_last() -> void:
	time_of_day(0.965)
	await film_last("car_last", "apc", Vector3(22, 0, 9), 90.0, "hatch", -0.5, 4.6, 1, 5.5)


# --- August: the Foundry --------------------------------------------------------------------------------------------

## The Water Cannon sweeps a whole front away, the furnace behind them.
func s_water() -> void:
	time_of_day(0.965)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, -36), 60.0, 14.0)
	stand(Vector3(6.5, 0, -35), WEST)
	Enemy.hold = true
	ranks(4, 8, 3.2, 1.15, 1.2, [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.GRUNT, Enemy.Kind.SHIELD], 1.0, 0.3)
	await prerun(0.5)
	await film("water", 3.6, glide(Vector3(-5.6, 1.15, 1.3), Vector3(-5.0, 1.3, 2.0), Vector3(0, 1.45, 2.4), Vector3(0, 1.45, 3.2)),
		{0.3: func(): go("charge2"), 1.95: func(): go("charge7")}, {"fov": 52.0, "focus": pl, "hand": 0.8})


## His Fury: the hydrant.
func s_hydrant() -> void:
	time_of_day(0.965)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, -36), 60.0, 14.0)
	stand(Vector3(0, 0, -34), SOUTH)
	Enemy.hold = true
	round_up(_o, 50, 2.0, 8.0, [Enemy.Kind.GRUNT, Enemy.Kind.SHIELD, Enemy.Kind.GRUNT, Enemy.Kind.RIFLE], 1.0, 55.0, 305.0)
	round_up(_o, 8, 2.0, 3.6, [Enemy.Kind.GRUNT], 1.0, -48.0, 48.0)
	await prerun(0.5)
	await film("hydrant", 4.4, orbit_at(_o, 10.0, 2.2, -16.0, 14.0, 2.0), {0.35: func(): go("musou")},
		{"fov": 48.0, "hand": 0.8})


func s_brask_last() -> void:
	time_of_day(0.965)
	await film_last("brask_last", "brask", Vector3(0, 0, -44), 180.0, "draw", -0.3, 5.2)


# --- Radek: Blackwater ----------------------------------------------------------------------------------------------

func s_walls() -> void:
	time_of_day(0.46)
	stand(Vector3(0, 0, 72), NORTH)
	await prerun(0.8)
	await flight("walls", 4.4, 0.775, 0.9, {"fov": 48.0, "beams": true, "ao": true})


## A searchlight finds him.
func s_beam() -> void:
	time_of_day(0.46)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, 50), 60.0)
	stand(Vector3(1.5, 0, 45), SOUTH)
	var beam: SearchBeam = battle.beams[2]
	var src := beam.source.global_position
	var away := ((_o - src) * Vector3(1, 0, 1)).normalized()
	stand(_o, -away)
	beam.aim = _o + Vector3(5.5, 0, 2.5)
	await prerun(0.1)
	var ev := {1.35: func():
		beam.aim = _o
		beam._lock = 5.0
		beam._cool = 9.0}
	for i in 7:
		ev[0.04 + i * 0.18] = func(): beam.aim = _o + Vector3(5.5, 0, 2.5) * (1.0 - i / 7.0)
	await film("beam", 3.6, dolly(_o + away * 6.4 + Vector3(1.6, 0.9, 0), _o + away * 5.2 + Vector3(1.1, 1.0, 0), src - Vector3(0, 2.0, 0),
		src - Vector3(0, 3.0, 0)), ev, {"fov": 48.0, "beams": true})


## Five metres of chain, and Nine.
func s_chain() -> void:
	time_of_day(0.46)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, 0), 60.0, 24.0)
	stand(Vector3(0, 0, 0), SOUTH)
	Enemy.hold = true
	round_up(_o, 34, 2.0, 5.6, [Enemy.Kind.GRUNT, Enemy.Kind.RIOT, Enemy.Kind.GRUNT, Enemy.Kind.SHIELD], 1.0, 52.0, 308.0)
	await prerun(0.5)
	await film("chain", 3.8, orbit_at(_o, 7.4, 1.5, 12.0, -14.0, 1.4), {0.35: func(): go("charge3"), 2.05: func(): go("charge7")},
		{"fov": 46.0, "focus": pl, "key": 1.0, "hand": 0.8})


## The Pack: every dog of the kennels.
func s_pack() -> void:
	time_of_day(0.46)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, 0), 60.0, 16.0)
	stand(Vector3(0, 0, -6), SOUTH)
	Enemy.hold = true
	ranks(6, 5, 4.0, 1.5, 1.6, [Enemy.Kind.GRUNT, Enemy.Kind.RIOT, Enemy.Kind.RIFLE], 1.0)
	await prerun(0.5)
	await film("pack", 4.6, glide(Vector3(-6.6, 1.9, 4.5), Vector3(-6.0, 1.6, 6.5), Vector3(0, 1.0, 2.0), Vector3(0, 0.9, 4.5)),
		{0.3: func(): go("musou")}, {"fov": 50.0, "key": 1.0, "hand": 0.9})


## A cell block is broken open and the prisoners pour out.
func s_cells() -> void:
	time_of_day(0.46)
	battle.level.open_gate()
	var door: Destructible = battle.doors[0]
	var dp := door.global_position
	var way: Vector3 = Basis(Vector3.UP, deg_to_rad(PrisonLevel.BLOCKS[0].rot)) * Vector3(0, 0, 1)
	var side := way.cross(Vector3.UP)
	wipe(dp, 40.0)
	stand(dp + way * 3.0 + side * 0.6, -way)
	await prerun(0.4)
	await film("cells", 4.0, dolly(dp + way * 14.5 + side * 7.5 + Vector3(0, 1.5, 0), dp + way * 13.0 + side * 6.5 + Vector3(0, 1.7, 0),
		dp + Vector3(0, 1.7, 0), dp + way * 2.0 + Vector3(0, 1.3, 0)), {0.35: func(): go("charge7"), 1.25: func():
			door.damage(99999.0, -way, true)
			for i in 14:
				var n := extra("prisoner_a" if i % 2 else "prisoner_b", dp - way * (1.0 + (i / 3) * 1.1) + side * ((i % 3) - 1) * 0.9, way, "run", 1.1)
				var goal := n.position + way * 14.0 + side * (((i % 3) - 1) * 3.5 + randf_range(-1.0, 1.0))
				n.create_tween().tween_property(n, "position", goal, n.position.distance_to(goal) / 4.4)},
		{"fov": 36.0, "focus": dp + way * 3.0 + Vector3(0, 1.4, 0), "key": 1.6, "hand": 0.8, "jolt": 1.4})



func s_marr_last() -> void:
	time_of_day(0.46)
	await film_last("marr_last", "marr", Vector3(0, 0, -178), 180.0, "bite", -0.5, 5.6)


# --- Vesna, Ivo, Runa: Radio Kaldor ---------------------------------------------------------------------------------

## The Blade Tornado.
func s_tornado() -> void:
	time_of_day(0.0)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, 14), 60.0, 12.0)
	stand(Vector3(0, 0, 14), SOUTH)
	Enemy.hold = true
	round_up(_o, 46, 1.6, 6.4, [Enemy.Kind.GRUNT, Enemy.Kind.GRUNT, Enemy.Kind.RIOT, Enemy.Kind.RIFLE], 1.0, 40.0, 320.0)
	for n in battle.level.props_root.get_children():
		if n.get_meta("prop", "") == "car_wreck" and n.global_position.distance_to(_o) < 22.0:
			n.visible = false                      # she would whirl behind it
	await prerun(0.5)
	await film("tornado", 3.6, orbit(6.0, 2.3, -26.0, 10.0, 1.1), {0.35: func(): go("charge7"), 1.75: func(): go("charge5")},
		{"fov": 46.0, "focus": pl, "hand": 0.9})


func s_rider_last() -> void:
	time_of_day(0.0)
	await film_last("rider_last", "rider", Vector3(0, 0, 14), 180.0, "hook", -0.45, 3.6)


## The mounted police come down the boulevard, straight at the rebels' line.
func s_cavalry() -> void:
	time_of_day(0.0)
	var c := Vector3(0, 0, 22)
	wipe(c, 90.0, 30.0)
	stand(c + Vector3(0, 0, 9), NORTH)
	for i in 14:
		var a := Ally.new()
		a.position = c + Vector3(-7.0 + (i % 7) * 2.35 + (0.9 if i < 7 else 0.0), 0, 1.5 + (i / 7) * 2.0)
		battle.units_root.add_child(a)
		a.guard_home = true
		a.home = a.position
		a.guard_dir = NORTH
	for i in 9:
		var m := soldier(Enemy.Kind.MOUNTED, c + Vector3(-5.6 + (i % 3) * 5.6 + (i / 3) * 1.4, 0, -25.0 - (i / 3) * 5.0), SOUTH)
		m.alert()
		m._charge_cd = 0.6 + (i / 3) * 0.3
	await prerun(0.5)
	await film("cavalry", 4.4, dolly(c + Vector3(1.6, 1.1, 5.4), c + Vector3(1.2, 1.2, 4.6), c + Vector3(-0.4, 1.9, -12), c + Vector3(-0.6, 1.7, -6)),
		{}, {"fov": 40.0, "hand": 1.4, "jolt": 1.4})


func s_boulevard() -> void:
	time_of_day(0.02)
	stand(Vector3(0, 0, 70), NORTH)
	await prerun(0.6)
	await film("boulevard", 4.4, dolly(Vector3(3.5, 3.0, 50), Vector3(2.0, 6.5, 30), Vector3(0, 7.0, -40), Vector3(0, 9.0, -60)), {},
		{"fov": 42.0, "ao": true})


## Iron Rain: he leaps, and fires down into the crowd all round.
func s_rain() -> void:
	time_of_day(0.0)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, 14), 60.0, 12.0)
	stand(Vector3(0, 0, 14), SOUTH)
	Enemy.hold = true
	round_up(_o, 40, 1.9, 7.0, [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.GRUNT, Enemy.Kind.SHIELD], 1.0, 50.0, 310.0)
	await prerun(0.5)
	await film("rain", 3.6, orbit_at(_o, 7.2, 0.7, -16.0, 10.0, 2.3), {0.35: func(): go("charge7"), 2.15: func(): go("charge2")},
		{"fov": 48.0, "focus": pl, "hand": 0.9})


## The armoured tram on the tram street.
func s_tram() -> void:
	time_of_day(0.0)
	var tram: ArmouredTrain = battle.level.train
	wipe(Vector3(20, 0, 10), 60.0)
	stand(Vector3(0, 0, 40), NORTH)
	tram._pause = 0.0
	tram.dir = -1.0
	tram.head = 18.0
	await prerun(0.4)
	await film("tram", 3.6, dolly(Vector3(-6.5, 1.0, 16.5), Vector3(-7.5, 1.2, 16.0), Vector3(18, 2.4, 9.5), Vector3(4, 2.4, 10)), {},
		{"fov": 46.0, "hand": 1.2})



func s_kreutz_last() -> void:
	time_of_day(0.02)
	await film_last("kreutz_last", "kreutz", Vector3(0, 0, -50), 180.0, "disarm", -0.3, 6.2)


## One shot through a whole row.
func s_through() -> void:
	time_of_day(0.0)
	var pl: Player = battle.player
	wipe(Vector3(0, 0, -44), 60.0, 20.0)
	stand(Vector3(8, 0, -44), WEST)
	Enemy.hold = true
	for i in 9:
		soldier([Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.GRUNT, Enemy.Kind.OFFICER][i % 4], at(0.12 * sin(i * 2.0), 0, 5.0 + i * 1.25), -_f, 1.0)
	for i in 10:
		soldier(Enemy.Kind.GRUNT, at(3.2 + (i % 2) * 1.2, 0, 5.0 + i * 1.3), -_f)
	await prerun(0.5)
	await film("through", 3.4, glide(Vector3(-5.4, 1.1, 1.4), Vector3(-5.0, 1.2, 2.6), Vector3(0.4, 1.3, 2.9), Vector3(0.3, 1.3, 4.6)),
		{0.35: func(): go("charge2"), 0.96: func(): Game.slowmo(0.12, 0.6)}, {"fov": 54.0, "hand": 0.5})


## A lie comes down.
func s_billboard() -> void:
	time_of_day(0.02)
	var bb: Destructible = null
	for d in battle.level.destructibles:
		if d is Destructible and d.kind == "billboard" and d.standing():
			if bb == null or d.global_position.distance_to(Vector3(11.4, 0, 26)) < bb.global_position.distance_to(Vector3(11.4, 0, 26)):
				bb = d
	if bb == null:
		return
	var p := bb.global_position
	var way := ((Vector3(0, 0, p.z) - p) * Vector3(1, 0, 1)).normalized()
	var side := way.cross(Vector3.UP)
	wipe(p, 40.0, 16.0)
	stand(p + way * 2.6, -way)
	for i in 7:
		extra(["worker_a", "rebel_a", "civilian_b", "militia_a", "rebel_b", "civilian_a", "worker_b"][i], p + way * (6.0 + (i % 2) * 1.0) + side * (i - 3.0) * 1.25,
			-way, "cheer", randf_range(0.9, 1.1))
	await prerun(0.4)
	await film("billboard", 3.6, dolly(p + way * 11.5 + side * 5.5 + Vector3(0, 1.5, 0), p + way * 10.5 + side * 4.2 + Vector3(0, 1.7, 0),
		p + Vector3(0, 3.2, 0), p + way * 1.5 + Vector3(0, 1.8, 0)), {0.2: func(): go("charge1"), 0.75: func(): bb.damage(99999.0, -way, true)},
		{"fov": 44.0, "hand": 0.8, "jolt": 1.3})


func s_officer_last() -> void:
	if take == "runa":
		time_of_day(0.0)
		await film_last("officer_last", "officer", Vector3(0, 0, -44), 180.0, "butt", -0.4, 3.0)
	else:
		time_of_day(0.42)
		await film_last("officer_last", "officer", Vector3(0, 0, 36), 180.0, "butt", -0.4, 3.0)


# --- Halina: the harbour --------------------------------------------------------------------------------------------

## Past the cruiser Obedience in the roads.
func s_cruise() -> void:
	stand(Vector3(0, 0, 94), NORTH)
	battle.cruiser.firing = false
	await prerun(0.6)
	await flight("cruise", 3.4, 0.075, 0.2, {"fov": 46.0})


func s_docks() -> void:
	stand(Vector3(0, 0, 94), NORTH)
	battle.cruiser.firing = false
	await prerun(0.6)
	await film("docks", 4.4, dolly(Vector3(38, 25, 44), Vector3(26, 21, 26), Vector3(-8, 3, -60), Vector3(-2, 4, -80)), {}, {"fov": 46.0, "ao": true})


## The cruiser shells her own soldiers' quay.
func s_salvo() -> void:
	var pl: Player = battle.player
	var c := Vector3(0, 0, -36)
	battle.cruiser.firing = false
	wipe(c, 70.0, 22.0)
	stand(c + Vector3(3.0, 0, 13.0), NORTH)
	for n in battle.level.props_root.get_children():
		if String(n.get_meta("prop", "")).contains("lamp") and n.global_position.distance_to(c) < 20.0:
			n.visible = false                      # (it stands between the lens and the shells)
	Enemy.hold = true
	ranks(9, 5, 7.0, 1.7, 1.9, [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.GRUNT, Enemy.Kind.SHIELD])
	await prerun(0.4)
	battle.cruiser.salvo(c + Vector3(0, 0, -2.0), 5)
	SpotterBalloon.shell_mark(battle, c, 2.6, 5.0)
	get_tree().create_timer(2.6, false).timeout.connect(func(): Cruiser.impact(c, 1.0))
	await prerun(1.7)
	await film("salvo", 4.2, glide(Vector3(2.2, 1.3, -4.6), Vector3(1.8, 1.5, -3.8), Vector3(-0.8, 1.7, 10), Vector3(-1.0, 1.8, 10)), {},
		{"fov": 48.0, "hand": 1.1, "jolt": 1.7})


## The Battering Ram: a whole squad goes over the edge of the pier.
func s_ram() -> void:
	battle.cruiser.firing = false
	wipe(Vector3(-14, 0, -58), 60.0)
	stand(Vector3(-11.5, 0, -60), WEST)
	Enemy.hold = true
	ranks(5, 3, 2.6, 1.0, 1.35, [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.GRUNT], 1.0e5)
	await prerun(0.5)
	await film("ram", 4.0, dolly(Vector3(-28.5, 1.5, -54.5), Vector3(-29.0, 1.2, -55.2), Vector3(-19, 1.4, -60), Vector3(-22, 0.6, -60)),
		{0.4: func(): go("charge2")}, {"fov": 46.0, "hand": 0.8, "jolt": 1.2})


## The Directorate's own coastal gun, and what it does to the Obedience.
func s_gun() -> void:
	_arm()
	await film_parts(func(): battle._on_gun_fired(2), [["gun", 0.1, 1.38], ["hit", 1.55, 3.7]], {"ao": false, "jolt": 0.0})


## The last shot of the take: once she is down, the stage goes on by itself.
func s_sink() -> void:
	_arm()
	await film_parts(func(): battle._on_gun_fired(3), [["blow_up", 1.55, 3.8], ["sink", 6.2, 5.6]])


func _arm() -> void:
	wipe(HarbourLevel.GUN, 80.0)
	stand(HarbourLevel.GUN + Vector3(0, 0, 9), NORTH)
	Game.skip_cutscenes = false
	battle.phase = battle.Phase.GUN
	battle.coast.take_over()
	battle.cruiser.firing = false
	await prerun(0.6)


func s_skarn() -> void:
	battle.cruiser.firing = false
	await _tyrant("skarn", "skarn", Vector3(-6, 0, -126), SOUTH, [Enemy.Kind.RIFLE, Enemy.Kind.GRUNT, Enemy.Kind.SHIELD], {"key": 0.5})


## He comes out of the water, up the chain of his anchor.
func s_climb() -> void:
	battle.cruiser.firing = false
	var c: Vector3 = battle.LANDFALL
	wipe(c, 60.0)
	stand(c + Vector3(0, 0, 12), NORTH)
	Enemy.hold = true
	var b: Boss = _victim("skarn")
	b.position = c
	battle.units_root.add_child(b)
	b.face_now(SOUTH)
	await prerun(0.5)
	await film_parts(func(): battle.cine.climb_entrance(b), [["climb", 2.9, 1.9]])


func s_skarn_last() -> void:
	battle.cruiser.firing = false
	await film_last("skarn_last", "skarn", Vector3(0, 0, -120), 180.0, "rim", -0.35, 5.4)


# --- No. 307: Kaldor by night, in the rain -----------------------------------------------------------------------------

## A rank like any other - until one of them moves.
func s_ranks() -> void:
	time_of_day(0.42)
	var pl: Player = battle.player
	var c := Vector3(0, 0, 36)
	wipe(c, 70.0)
	stand(c, SOUTH)
	Enemy.hold = true
	var men := ranks(13, 3, -1.8 - 1.7 * 2, 1.15, 1.7, [Enemy.Kind.GRUNT], 1.0)
	for i in 13:
		if i != 6:
			men.append(soldier(Enemy.Kind.GRUNT, at((i - 6) * 1.15, 0, 0), _f, 1.0))
	await prerun(0.4)
	for u in men:                     # nobody looks at him: he is one of them
		u.puppet = true
		u.face_now(_f)
		u.play("idle", 0.0)
	perform("march", 0.01)
	await film("ranks", 4.4, glide(Vector3(-5.2, 1.5, 2.7), Vector3(-0.9, 1.5, 3.1), Vector3(-2.4, 1.5, 0), Vector3(0.2, 1.4, 0), false),
		{2.4: func():
			for u in men:
				if is_instance_valid(u):
					u.puppet = false
			pl.puppet = false
			pl.state = Unit.State.IDLE
			_f = EAST
			_r = _f.cross(Vector3.UP)
			go("charge6")}, {"fov": 42.0, "focus": pl, "blur": 0.04, "key": 1.4})


## Mutiny: soldiers tear off their armbands.
func s_mutiny() -> void:
	time_of_day(0.42)
	var pl: Player = battle.player
	var c := Vector3(0, 0, 36)
	wipe(c, 70.0)
	stand(c, SOUTH)
	Enemy.hold = true
	round_up(_o, 44, 2.0, 7.0, [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.GRUNT], 1.0, 50.0, 310.0)
	await prerun(0.5)
	await film("mutiny", 4.6, orbit_at(_o, 7.6, 1.2, -14.0, 14.0, 1.6), {0.35: func(): go("musou")},
		{"fov": 48.0, "focus": pl, "key": 1.2, "hand": 0.9})


## A machine gun sweeps the street.
func s_nest() -> void:
	time_of_day(0.42)
	var n := _nest_near(Vector3(6, 0, -40))
	if n == null:
		return
	var c := n.global_position
	var f := n.facing()
	var side := f.cross(Vector3.UP)
	wipe(c, 60.0)
	n.visible = true
	for q in battle.level.props_root.get_children():
		if q.get_meta("prop", "") == "mg_nest":
			q.visible = true
	stand(c - f * 16.0 + side * 8.0, f)
	var g := n.man(battle.units_root)
	g.drop_chance = 0.0
	for i in 12:
		var a := Ally.new()
		a.position = c + f * (24.0 + (i % 3) * 3.0) + side * (i - 6.0) * 1.3
		battle.units_root.add_child(a)
	await prerun(1.6)
	await film("nest", 3.4, dolly(c + side * 2.3 - f * 2.0 + Vector3(0, 1.5, 0), c + side * 1.8 - f * 1.7 + Vector3(0, 1.6, 0),
		c + f * 20.0 + Vector3(0, 0.6, 0), c + f * 20.0 + side * 2.0 + Vector3(0, 0.6, 0)), {}, {"fov": 46.0, "hand": 1.3})
