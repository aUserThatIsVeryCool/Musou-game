extends Node
## Films the shots for the game trailer. Each run films one "take": it loads a stage, hides the HUD,
## mutes the game's music (the trailer gets its own) and plays a list of scripted shots with its own
## camera, while the hero fights by itself. Godot's Movie Maker mode records every frame at a fixed
## rate, however long a frame takes to render:
##   godot --path . --rendering-method forward_plus --write-movie <dir>/<take>.avi --fixed-fps 30 \
##       --resolution 1920x1080 res://tools/trailer.tscn -- <dir> <take>
## Takes: kaldor, foundry, prison, radio. The frame range of every shot goes to <dir>/<take>.json;
## trailer/build_trailer.py cuts the shots out of the video and edits them to the music.
## Between shots the 3D view is switched off, so the frames nobody will see are cheap to render.

const TAKES := {
	"kaldor": {"stage": "kaldor", "hero": "mara", "intro": true},
	"foundry": {"stage": "foundry", "hero": "tomas"},
	"prison": {"stage": "prison", "hero": "vesna"},
	"radio": {"stage": "radio", "hero": "mara"},
	"camp": {"stage": "kaldor", "hero": "mara"},   # only the hero's reveal at the rebel camp (a short take)
}
const PATTERNS := {
	# the hero's button rhythm: [action, seconds until the next press]
	"mara": [["attack", 0.2], ["attack", 0.2], ["attack", 0.2], ["attack", 0.22], ["charge", 0.85]],
	"tomas": [["attack", 0.32], ["attack", 0.32], ["charge", 1.0], ["attack", 0.32], ["attack", 0.32],
		["attack", 0.34], ["charge", 1.1]],
	"vesna": [["attack", 0.16], ["attack", 0.16], ["attack", 0.16], ["attack", 0.16], ["attack", 0.18],
		["charge", 0.7]],
}
const FPS := 30                                     # must match --fixed-fps on the command line
const GRUNTS := [1.0, 0.3, 0.3]                     # grunt, rifle, shield weights (see BattleBase._mix_kind)
const MIXED := [1.0, 0.3, 0.4, 0.12, 0.15]          # ... flamethrower, riot police

var out := "user://trailer"
var take := "kaldor"
var battle: BattleBase
var dcam: Camera3D
var shots: Array = []

var _use_dcam := false
var _cam_fn := Callable()
var _shot_t0 := 0.0
var _shot_dur := 1.0
var _follow: Node3D
var _center := Vector3.ZERO
var _center_ok := false
var _fight := false
var _walk := Vector3.ZERO           # hero walks this way (no fighting)
var _target: Unit                   # preferred enemy (bosses, duelists)
var _pattern: Array = []
var _pi := 0
var _ai_t := 0.0
var _release: Array = []            # [action, frames left]
var _frames := 0
var _marks := {}                    # moments inside the shot being filmed: name -> frame (see mark())


func _ready() -> void:
	process_priority = 100   # after the units have moved: the camera sees where they are now
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		out = args[0]
	if args.size() > 1:
		take = args[1]
	DirAccess.make_dir_recursive_absolute(out)
	Game.movie_step = 1.0 / FPS
	var cfg: Dictionary = TAKES[take]
	Game.character = cfg.hero
	Settings.weather = 1 if cfg.get("rain", false) else 0
	Settings.damage_numbers = false
	Settings.gore = 2                 # blood and gore: Full
	Enemy.barks = false               # no shouts written over the soldiers' heads
	Settings.quality = 2
	Game.skip_cutscenes = not cfg.get("intro", false)
	Campaign.current = maxi(0, Campaign.index_of(cfg.stage))
	_pattern = PATTERNS[cfg.hero]
	dcam = Camera3D.new()
	dcam.fov = 50.0
	dcam.far = 600.0
	add_child(dcam)
	battle = load(String(Campaign.stage().scene)).instantiate()
	get_tree().root.add_child.call_deferred(battle)
	_run.call_deferred()


func _run() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	Settings.apply_graphics()
	var bus := AudioServer.get_bus_index("Music")
	if bus >= 0:
		AudioServer.set_bus_mute(bus, true)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	Dismember.warm()
	await call("_take_" + take)
	var f := FileAccess.open("%s/%s.json" % [out, take], FileAccess.WRITE)
	f.store_string(JSON.stringify({"take": take, "fps": FPS, "final_frame": Engine.get_frames_drawn(),
		"shots": shots}, "  "))
	f.close()
	print("[trailer] %s done: %d shots, %d frames" % [take, shots.size(), Engine.get_frames_drawn()])
	get_tree().quit()


# --- every frame ---------------------------------------------------------------------------------------------

func _process(delta: float) -> void:
	_frames += 1
	if battle == null or not is_instance_valid(battle) or battle.hud == null:
		return
	battle.hud.visible = false
	if battle.player and is_instance_valid(battle.player) and battle.player.marker:
		battle.player.marker.visible = false   # the ring under the hero's feet is a gameplay aid
	for r in _release.duplicate():
		r[1] -= 1
		if r[1] <= 0:
			Input.action_release(r[0])
			_release.erase(r)
	_hero(delta)
	var rdt := delta / maxf(Engine.time_scale, 0.001)
	if _follow != null and is_instance_valid(_follow):
		var goal := _follow.global_position
		_center = goal if not _center_ok else _center.lerp(goal, 1.0 - exp(-3.5 * rdt))
		_center_ok = true
	if _use_dcam and _cam_fn.is_valid():
		if not dcam.current:
			dcam.current = true
		var t := clampf((Game.clock() - _shot_t0) / _shot_dur, 0.0, 1.0)
		var pl: Array = _cam_fn.call(t)
		dcam.global_position = pl[0]
		if (pl[1] as Vector3).distance_to(pl[0]) > 0.01:
			dcam.look_at(pl[1], Vector3.UP)


## The hero plays by itself: runs at the nearest enemy (or the chosen one) and fights in a rhythm.
func _hero(delta: float) -> void:
	var pl: Player = battle.player
	if pl == null or not is_instance_valid(pl) or pl.dead:
		return
	# the hero is the star of the trailer: no flinching, no dying, no white hit flash - also in the shots
	# where she stands among soldiers without fighting (a Molotov thrown into a squad)
	pl.invuln = true
	pl.hp = pl.max_hp
	if _walk != Vector3.ZERO:
		battle.cam.yaw = atan2(-_walk.x, -_walk.z)
		Input.action_press("move_forward")
		return
	if not _fight:
		return
	var e: Unit = _target if _target != null and is_instance_valid(_target) and not _target.dead else null
	if e == null:
		e = Game.nearest_unit(pl.global_position, 45.0, Game.TEAM_REGIME) as Unit
	if e == null:
		Input.action_release("move_forward")
		return
	var d := pl.flat_to(e.global_position)
	battle.cam.yaw = atan2(-d.x, -d.z)   # "forward" now means "at that enemy"
	if d.length() > 2.6 + e.radius:
		Input.action_press("move_forward")
		return
	Input.action_release("move_forward")
	_ai_t -= delta
	if _ai_t <= 0.0:
		var step: Array = _pattern[_pi % _pattern.size()]
		_pi += 1
		tap(step[0])
		_ai_t = step[1]


func tap(action: String) -> void:
	Input.action_press(action)
	_release.append([action, 2])


# --- shots ---------------------------------------------------------------------------------------------------

## Films `dur` seconds (of real time, so slow motion plays slowly) with the camera function
## f(t: 0..1) -> [camera position, look-at point]. `events` maps seconds into the shot to Callables.
func film(n: String, dur: float, f: Callable, events: Dictionary = {}) -> void:
	get_tree().root.disable_3d = false
	_cam_fn = f
	_use_dcam = true
	# two lead-in frames let the renderer settle (shadows, temporal effects); the cut starts after them
	_shot_t0 = Game.clock()
	_shot_dur = dur
	await get_tree().process_frame
	await get_tree().process_frame
	_shot_t0 = Game.clock()
	var start := Engine.get_frames_drawn()
	var fired := {}
	while Game.clock() - _shot_t0 < dur:
		for k in events:
			if Game.clock() - _shot_t0 >= float(k) and not fired.has(k):
				fired[k] = true
				(events[k] as Callable).call()
		await get_tree().process_frame
	shots.append({"name": n, "start": start, "end": Engine.get_frames_drawn(), "marks": _marks})
	print("[trailer] shot %s: frames %d-%d %s" % [n, start, Engine.get_frames_drawn(), _marks])
	_marks = {}
	_blank()


## Remembers the frame where something happens in the shot being filmed (a kill to cut on).
func mark(name: String) -> void:
	if not _marks.has(name):
		_marks[name] = Engine.get_frames_drawn()


## Films one of the game's own cut-scenes (its camera, not ours) while `job` runs.
func film_cine(n: String, job: Callable, skip_start := 0.0) -> void:
	get_tree().root.disable_3d = false
	_use_dcam = false
	var t0 := Game.clock()
	var start := -1
	var done := [false]
	var runner := func():
		await job.call()
		done[0] = true
	runner.call()
	while not done[0]:
		if start < 0 and Game.clock() - t0 >= skip_start:
			start = Engine.get_frames_drawn()
		await get_tree().process_frame
	if start < 0:
		start = Engine.get_frames_drawn()
	shots.append({"name": n, "start": start, "end": Engine.get_frames_drawn()})
	print("[trailer] cut-scene %s: frames %d-%d" % [n, start, Engine.get_frames_drawn()])
	_blank()


func _blank() -> void:
	get_tree().root.disable_3d = true
	_use_dcam = false


## Lets game time pass off camera (cheap frames).
func prerun(sec: float) -> void:
	_blank()
	await get_tree().create_timer(sec, false).timeout


func wait(sec: float) -> void:
	await get_tree().create_timer(sec, false).timeout


# --- camera moves --------------------------------------------------------------------------------------------

static func _ease(t: float) -> float:
	return t * t * (3.0 - 2.0 * t)


## Circles the followed unit: radius r, height h, from angle a0 to a1 (degrees, 0 = south of it).
func orbit(r: float, h: float, a0: float, a1: float, look_h := 1.2, r1 := -1.0, h1 := -1.0) -> Callable:
	return func(t: float) -> Array:
		var e := _ease(t) * 0.3 + t * 0.7
		var a := deg_to_rad(lerpf(a0, a1, e))
		var rr := lerpf(r, r1 if r1 > 0.0 else r, e)
		var hh := lerpf(h, h1 if h1 > 0.0 else h, e)
		return [_center + Vector3(sin(a) * rr, hh, cos(a) * rr), _center + Vector3(0, look_h, 0)]


## Circles a fixed point.
func orbit_at(c: Vector3, r: float, h: float, a0: float, a1: float, look_h := 1.2) -> Callable:
	return func(t: float) -> Array:
		var e := _ease(t) * 0.3 + t * 0.7
		var a := deg_to_rad(lerpf(a0, a1, e))
		return [c + Vector3(sin(a) * r, h, cos(a) * r), c + Vector3(0, look_h, 0)]


## A straight camera move from p0 to p1 while the look-at point moves from l0 to l1.
func dolly(p0: Vector3, p1: Vector3, l0: Vector3, l1: Vector3, smooth := true) -> Callable:
	return func(t: float) -> Array:
		var e := _ease(t) if smooth else t
		return [p0.lerp(p1, e), l0.lerp(l1, e)]


## Rides along with the followed unit at a fixed world offset (moving from o0 to o1).
func ride(o0: Vector3, o1: Vector3, look0: Vector3, look1: Vector3) -> Callable:
	return func(t: float) -> Array:
		var e := _ease(t) * 0.4 + t * 0.6
		return [_center + o0.lerp(o1, e), _center + look0.lerp(look1, e)]


# --- staging helpers -----------------------------------------------------------------------------------------

func follow(u: Node3D) -> void:
	_follow = u
	_center_ok = false
	if u:
		_center = u.global_position


func place_hero(p: Vector3, face: Vector3) -> void:
	var pl: Player = battle.player
	pl.global_position = p
	pl.velocity = Vector3.ZERO
	var yaw := atan2(-face.x, -face.z)
	pl.rotation.y = yaw + PI
	battle.cam.yaw = yaw
	battle.cam.global_position = p + Vector3(0, 1.6, 0)
	follow(pl)


func fight(on: bool, target: Unit = null) -> void:
	_fight = on
	_target = target
	_walk = Vector3.ZERO
	_ai_t = 0.0
	if not on:
		Input.action_release("move_forward")


func walk(dir: Vector3) -> void:
	_fight = false
	_walk = dir.normalized() if dir != Vector3.ZERO else Vector3.ZERO
	if _walk == Vector3.ZERO:
		Input.action_release("move_forward")


func crowd(c: Vector3, n: int, mix: Array = GRUNTS, aggro := true) -> Array:
	return battle._spawn_squad(c, n, mix, aggro)


## Sends the rebels (not the named ones) away from a point, so they don't walk through a shot.
func clear_allies(c: Vector3, r: float) -> void:
	for u in Game.units_near(c, r, Game.TEAM_REBEL):
		if u is Ally and not u.named:
			retire(u)


## Clears the regime's soldiers (not bosses) around a point, so a shot starts from a clean stage.
## They are retired like the dead, not freed: the stage's own lists may still point at them.
func clear(c: Vector3, r: float) -> void:
	for u in Game.units_near(c, r, Game.TEAM_REGIME):
		if u is Enemy and not (u is Boss) and not u.named:
			retire(u)


func retire(u: Unit) -> void:
	if not is_instance_valid(u):
		return
	Game.unregister(u)
	u.dead = true
	u.visible = false
	u.collision_layer = 0
	u.process_mode = Node.PROCESS_MODE_DISABLED
	u.global_position.y = -50.0


func time_of_day(v: float) -> void:
	battle.day.set_now(v)
	battle.day.target = v


func use_sub(kind: String) -> void:
	var pl: Player = battle.player
	var i := Player.SUBS.find(kind)
	pl.subs[kind] = 3
	pl.select_sub(i)
	tap("subweapon")


func fury_now() -> void:
	var pl: Player = battle.player
	pl.fury = Player.FURY_MAX
	tap("musou")


## Knocks a boss down to the given share of its health (from behind, so shields don't block it).
func boss_to(b: Enemy, share: float) -> void:
	if b == null or not is_instance_valid(b) or b.dead:
		return
	var dmg := b.hp - b.max_hp * share
	if dmg > 0.0:
		b.take_hit({"damage": dmg, "kind": "heavy", "source": battle.player, "dir": b.forward(),
			"guard_break": true})


func kill(u: Unit, kind := "blast") -> void:
	if is_instance_valid(u) and not u.dead:
		u.take_hit({"damage": 99999.0, "kind": kind, "source": battle.player, "dir": u.forward(),
			"guard_break": true})


# --- take: the Battle of Kaldor (Mara) -------------------------------------------------------------------------

## The hero at the rebel camp (where the stage starts), raising her glaive.
func _reveal() -> void:
	var pl: Player = battle.player
	time_of_day(0.06)
	var p: Vector3 = battle.level.player_start * Vector3(1, 0, 1)
	clear(p, 40.0)
	place_hero(p, Vector3(0, 0, -1))
	# the camp's own rebels march off past the lens: in their place a few flank her and hold still
	for u in Game.units_near(p, 40.0, Game.TEAM_REBEL):
		if u is Ally and not u.named:
			retire(u)
		elif u is Ally:
			u.global_position = p + Vector3(randf_range(-7.0, 7.0), 0, 10.0)
			u.home = u.global_position
			u.guard_home = true
			u.guard_dir = Vector3(0, 0, -1)
	for o in [Vector3(-3.4, 0, 1.2), Vector3(3.6, 0, 1.6), Vector3(-5.8, 0, 3.4), Vector3(6.2, 0, 3.0),
			Vector3(-1.9, 0, 4.4), Vector3(2.4, 0, 4.8)]:
		var a := Ally.new()
		a.position = p + o
		battle.units_root.add_child(a)
		a.guard_home = true
		a.guard_dir = Vector3(0, 0, -1)
	await prerun(0.5)
	await film("reveal", 4.2, dolly(p + Vector3(1.8, 0.45, -6.4), p + Vector3(0.7, 1.25, -3.1),
		p + Vector3(0, 1.45, 0), p + Vector3(0, 1.6, 0)), {0.9: func(): pl.celebrate()})
	pl.state = Unit.State.IDLE


func _take_camp() -> void:
	await _reveal()


func _take_kaldor() -> void:
	# the game's own intro: the flight over Kaldor at dusk during Vorn's broadcast
	await film_cine("intro", func():
		while battle.cine.playing == "":
			await get_tree().process_frame
		var t0 := Game.clock()
		while battle.cine.playing != "":
			if Game.clock() - t0 > 6.5:
				battle.cine._skipped = true   # the trailer only uses the start of the flight
			await get_tree().process_frame)
	Game.skip_cutscenes = true
	var pl: Player = battle.player
	await _reveal()

	# the Iron Guard on the Avenue of the Revolution
	await film("guards", 3.6, dolly(Vector3(-6.5, 0.7, 49), Vector3(-5.0, 1.3, 45.5),
		Vector3(0, 1.8, 38), Vector3(0, 1.9, 38)))

	# the Iron Guard marches down the avenue: a wall of soldiers coming at one woman
	var p := Vector3(0, 0, 40)
	clear(Vector3(0, 0, 20), 40.0)
	clear(p, 60.0)   # the tower snipers behind the camera too: their lasers would cut across the frame
	place_hero(p, Vector3(0, 0, -1))
	clear_allies(p, 30.0)
	for row in 4:
		for col in 3:
			crowd(Vector3(-9.0 + col * 9.0, 0, 12.0 - row * 9.0), 11, GRUNTS if (row + col) % 2 == 0 else MIXED)
	await prerun(0.3)
	await film("army", 4.6, dolly(p + Vector3(2.2, 0.5, 4.5), p + Vector3(1.4, 3.6, 6.5),
		p + Vector3(0, 1.6, -12), p + Vector3(0, 0.8, -22)))
	clear(Vector3(0, 0, 20), 45.0)

	# Unity Plaza: one against a crowd
	p = Vector3(0, 0, 14)
	clear(p, 30.0)
	place_hero(p, Vector3(0, 0, -1))
	crowd(p + Vector3(-6, 0, -6), 10, GRUNTS)
	crowd(p + Vector3(7, 0, -4), 10, MIXED)
	crowd(p + Vector3(0, 0, 9), 9, GRUNTS)
	fight(true)
	await prerun(1.6)
	await film("plaza_fight", 6.0, orbit(7.5, 2.8, -50.0, 25.0, 1.1))
	crowd(pl.global_position + Vector3(-5, 0, 5), 9, GRUNTS)
	crowd(pl.global_position + Vector3(5, 0, 5), 9, MIXED)
	await prerun(1.2)
	await film("plaza_fury", 5.0, orbit(10.5, 5.2, 30.0, 95.0, 1.0, 12.0, 6.0), {0.25: fury_now})
	fight(false)

	# an officer goes down in slow motion: the glaive takes his head. On a fixed open spot east of the
	# fountain (which stands behind them), so the camera never lands in a prop
	var fp := Vector3(9, 0, 13)
	clear(fp, 14.0)
	var officer := Enemy.new().configure(Enemy.Kind.OFFICER)
	officer.position = fp + Vector3(0, 0, -2.6)
	battle.units_root.add_child(officer)
	officer.face_now(Vector3(0, 0, 1))
	# the onlookers stand on the far side, behind the two of them: none can walk into the lens
	crowd(fp + Vector3(-2.5, 0, -6.5), 4, GRUNTS, false)
	crowd(fp + Vector3(-3.0, 0, 3.0), 4, GRUNTS, false)
	officer.died.connect(func(_u):
		mark("kill")
		Dismember.force = "", CONNECT_ONE_SHOT)
	clear_allies(fp, 25.0)
	place_hero(fp, Vector3(0, 0, -1))
	fight(true, officer)
	await prerun(0.4)
	# from the side, so neither hides the other, and a step back towards where the head flies
	await film("finisher", 4.4, orbit_at(fp + Vector3(0, 0, -2.4), 5.0, 1.35, 80.0, 98.0, 1.2), {1.0: func():
		if is_instance_valid(officer) and not officer.dead:
			officer.hp = 1.0
			Dismember.force = "head"})
	Dismember.force = ""
	fight(false)

	# the plaza afterwards: blood on the stones, the hero alone
	var ap := fp     # where it happened: the officer and his head lie just beyond her
	clear(ap, 30.0)
	clear_allies(ap, 30.0)
	place_hero(ap, Vector3(-0.5, 0, 1))
	await prerun(0.3)
	await film("aftermath", 4.6, dolly(ap + Vector3(-7.5, 0.55, 5.5), ap + Vector3(-3.5, 1.1, 6.0),
		ap + Vector3(1.5, 0.2, -1.0), ap + Vector3(0, 1.2, 0)))

	# a watchtower comes down on a squad
	var tower: Watchtower = null
	for w in battle.level.towers:
		if w.standing() and (tower == null or w.global_position.distance_to(p) < tower.global_position.distance_to(p)):
			tower = w
	if tower:
		var tp := tower.global_position
		var fall_dir := (Vector3(0, 0, 14) - tp) * Vector3(1, 0, 1)
		fall_dir = fall_dir.normalized() if fall_dir.length() > 0.5 else Vector3(0, 0, 1)
		clear(tp, 18.0)
		crowd(tp + fall_dir * 6.0, 9, GRUNTS, false)
		place_hero(tp - fall_dir * 3.0 + fall_dir.cross(Vector3.UP) * 2.5, fall_dir)
		await prerun(0.6)
		var side := fall_dir.cross(Vector3.UP)
		await film("tower", 5.0, dolly(tp + fall_dir * 5.0 + side * 17.0 + Vector3(0, 3.0, 0),
			tp + fall_dir * 6.0 + side * 15.0 + Vector3(0, 2.4, 0), tp + Vector3(0, 6.0, 0) + fall_dir * 2.0,
			tp + Vector3(0, 2.0, 0) + fall_dir * 6.0), {0.7: func():
				tap("charge")
				tower.damage(99999.0, fall_dir, true)})

	# the armoured car "Iron Fist" rolls in (the game's entrance shot)
	clear(Vector3(0, 0, 0), 40.0)
	place_hero(Vector3(0, 0, 26), Vector3(0, 0, -1))
	var apc := ArmoredCar.new()
	apc.position = Vector3(0, 0, -16)
	apc.rotation.y = 0.0
	battle.units_root.add_child(apc)
	battle.apc = apc
	crowd(Vector3(0, 0, -10), 6, GRUNTS, false)
	await prerun(0.4)
	await film_cine("apc", func(): await battle.cine.vehicle_entrance(apc))
	retire(apc)

	# mortars fall on the Iron Guard in Market Street
	p = Vector3(-30, 0, 40)
	clear(p, 25.0)
	place_hero(p + Vector3(9, 0, 4), Vector3(-1, 0, -0.4))
	crowd(p, 12, GRUNTS, false)
	await prerun(0.3)
	# the camera stays inside Market Street (z 31..49): the shops line both sides
	await film("mortars", 4.6, dolly(p + Vector3(17, 3.2, 6.5), p + Vector3(14, 4.4, 5.0),
		p + Vector3(0, 1.0, 0), p + Vector3(0, 1.5, 0)), {0.1: func(): SpotterBalloon.strike(p, 6, 5.5)})

	# Grand Marshal Vorn at the Ministry
	battle.level.open_gate()
	clear(Vector3(0, 0, -70), 40.0)
	place_hero(Vector3(0, 0, -63), Vector3(0, 0, -1))
	var vorn: Boss = battle._spawn_boss("vorn", Vector3(0, 0, -84))
	crowd(Vector3(-9, 0, -80), 7, [0.6, 0.2, 1.0], false)
	crowd(Vector3(9, 0, -80), 7, [0.6, 0.2, 1.0], false)
	await prerun(0.5)
	await film_cine("vorn", func(): await battle.cine.boss_entrance(vorn), 0.2)
	# the duel moves beside the statue (0,0,-72), so the camera can look up at the Ministry
	vorn.global_position = Vector3(8, 0, -83)
	place_hero(Vector3(8, 0, -77), Vector3(0, 0, -1))
	vorn.alert()
	fight(true, vorn)
	await prerun(1.2)
	await film("vorn_fight", 5.5, orbit(8.5, 2.6, 25.0, 70.0, 1.6), {1.6: func(): boss_to(vorn, 0.45)})
	fight(false)

	# the ending: the crowd pulls Vorn's statue down at sunrise
	if is_instance_valid(vorn):
		kill(vorn)
	await prerun(0.5)
	await film_cine("ending", func(): await battle.cine.ending(), 1.3)


# --- take: the Foundry (Tomas) -------------------------------------------------------------------------------

func _take_foundry() -> void:
	var f: Node = battle
	var pl: Player = battle.player
	time_of_day(0.965)
	await prerun(0.5)
	# the ironworks at sunrise
	await film("works", 4.2, dolly(Vector3(7, 2.5, 44), Vector3(4, 8.5, 24), Vector3(0, 9, -40),
		Vector3(0, 11, -58)))
	# Tomas walks to work - with a sledgehammer
	var p := Vector3(0, 0, 30)
	place_hero(p, Vector3(0, 0, -1))
	walk(Vector3(0, 0, -1))
	await film("tomas_walk", 4.0, ride(Vector3(2.0, 1.0, 4.4), Vector3(1.4, 1.2, 3.2), Vector3(0, 1.9, -6),
		Vector3(0, 2.2, -8)))
	walk(Vector3.ZERO)
	# the furnace yard
	p = Vector3(0, 0, -30)
	clear(p, 30.0)
	place_hero(p, Vector3(0, 0, -1))
	crowd(p + Vector3(-6, 0, -6), 11, GRUNTS)
	crowd(p + Vector3(6, 0, -6), 10, MIXED)
	crowd(p + Vector3(0, 0, 8), 9, GRUNTS)
	fight(true)
	await prerun(1.5)
	await film("tomas_fight", 6.0, orbit(7.2, 2.6, 160.0, 230.0, 1.2))
	crowd(pl.global_position + Vector3(0, 0, -7), 12, MIXED)
	await prerun(1.0)
	await film("tomas_fury", 4.6, orbit(10.0, 4.6, 230.0, 290.0, 1.0, 11.5, 5.4), {0.2: fury_now})
	fight(false)
	# the spotter balloon breaks loose
	var b: SpotterBalloon = f.balloon
	if b and is_instance_valid(b) and b.balloon:
		var w := FoundryLevel.WINCH
		place_hero(w + Vector3(-3, 0, 6), Vector3(1, 0, -1))
		await prerun(0.3)
		await film("balloon", 4.6, func(t: float) -> Array:
			var bp: Vector3 = b.balloon.global_position if is_instance_valid(b.balloon) else w + Vector3(0, 20, 0)
			var c := w + Vector3(-13, 1.2, 15) + Vector3(1.5, 0.4, -1.5) * t
			return [c, bp.lerp(w + Vector3(0, 6, 0), 0.25)], {0.8: func():
				if b.winch and is_instance_valid(b.winch):
					b.winch.damage(99999.0, Vector3(1, 0, 0), true)})
	# Overseer Brask
	var fp := FoundryLevel.FURNACE
	clear(fp + Vector3(0, 0, 14), 30.0)
	place_hero(fp + Vector3(0, 0, 24), Vector3(0, 0, -1))
	var brask: Boss = battle._spawn_boss("brask", fp + Vector3(0, 0, 13))
	crowd(fp + Vector3(-8, 0, 16), 8, [0.6, 0.2, 1.0], false)
	crowd(fp + Vector3(8, 0, 16), 8, [0.6, 0.2, 1.0], false)
	await prerun(0.4)
	await film_cine("brask", func(): await battle.cine.boss_entrance(brask), 0.2)
	brask.alert()
	fight(true, brask)
	await prerun(1.0)
	await film("brask_fight", 6.0, orbit(8.0, 3.0, 140.0, 215.0, 1.4), {0.6: func(): boss_to(brask, 0.55),
		3.6: func(): boss_to(brask, 0.28)})
	fight(false)
	if is_instance_valid(brask):
		kill(brask)
	# a duel at the rail crossing
	var cr := Vector3(0, 0, 9)          # Foundry.CROSSING
	clear(cr, 30.0)
	place_hero(cr + Vector3(0, 0, 4), Vector3(0, 0, -1))
	f._start_duel()
	var duelist: Unit = f._duel.duelist if f._duel else null
	fight(true, duelist)
	await prerun(1.0)
	await film("duel", 5.0, orbit_at(cr, 15.0, 8.0, 20.0, 50.0, 0.5))
	fight(false)


# --- take: Blackwater Prison (Vesna) ---------------------------------------------------------------------------

func _take_prison() -> void:
	var pr: Node = battle
	var pl: Player = battle.player
	time_of_day(0.46)
	await prerun(0.6)
	# the prison at night: walls, towers, searchlights
	await film("prison", 4.6, dolly(Vector3(-6, 9, 92), Vector3(-3, 6.5, 78), Vector3(0, 6, 30),
		Vector3(0, 5, 34)))
	# a searchlight finds her - the alarm, the dogs
	var p := Vector3(-14, 0, 52)
	clear(p, 20.0)
	place_hero(p, Vector3(0, 0, -1))
	var beam: SearchBeam = pr.beams[0] if not pr.beams.is_empty() else null
	var src := Vector3(-34, 8, 40)
	if beam and beam.source:
		src = beam.source.global_position
		beam.aim = p + Vector3(5, 0, 2)
	var away := ((p - src) * Vector3(1, 0, 1)).normalized()
	var hold := func():
		if beam:
			beam.aim = p
	var ev := {1.3: func():
		if beam:
			beam.aim = p
			beam._lock = 5.0
			beam._cool = 9.0
			beam.spotted.emit(p)}
	for i in 6:
		ev[0.05 + i * 0.2] = hold
	await film("spotted", 4.4, dolly(p + away * 5.5 + Vector3(1.5, 1.6, 0), p + away * 4.2 + Vector3(1.0, 1.5, 0),
		src, p + Vector3(0, 1.5, 0)), ev)
	# the dogs come
	fight(true)
	await prerun(1.2)
	await film("dogs", 4.6, orbit(5.2, 0.9, 200.0, 150.0, 0.9))
	# riot police and the Wildcat
	crowd(pl.global_position + Vector3(-6, 0, -5), 8, [0.4, 0.0, 0.0, 0.0, 1.0])
	crowd(pl.global_position + Vector3(6, 0, -5), 9, MIXED)
	crowd(pl.global_position + Vector3(0, 0, 7), 8, GRUNTS)
	await prerun(1.4)
	await film("vesna_fight", 6.0, orbit(7.2, 2.6, 120.0, 190.0, 1.1), {3.2: func(): use_sub("dynamite")})
	await prerun(0.6)
	await film("vesna_fury", 4.6, orbit(9.5, 4.4, 190.0, 250.0, 1.0), {0.2: fury_now})
	fight(false)
	# a cell block door gives way - the prisoners pour out
	battle.level.open_gate()
	if not pr.doors.is_empty():
		var door: Destructible = pr.doors[0]
		var dp := door.global_position
		var blk: Dictionary = PrisonLevel.BLOCKS[0]
		var outdir := Basis(Vector3.UP, deg_to_rad(blk.rot)) * Vector3(0, 0, 1)
		clear(dp, 20.0)
		place_hero(dp + outdir * 3.0, -outdir)
		await prerun(0.4)
		var side := outdir.cross(Vector3.UP)
		# a long lens from further back: the freed prisoners wander up to 6 m from where they come out,
		# and from closer one walked right into the lens
		dcam.fov = 34.0
		await film("cells", 5.0, dolly(dp + outdir * 15.5 + side * 5.5 + Vector3(0, 3.0, 0),
			dp + outdir * 14.0 + side * 4.5 + Vector3(0, 2.5, 0), dp + Vector3(0, 1.8, 0), dp + Vector3(0, 1.4, 0)),
			{0.6: func():
				tap("charge")
				door.damage(99999.0, -outdir, true)})
		dcam.fov = 50.0
	# Warden Ilse Marr
	var at: Vector3 = PrisonLevel.WARDEN_HOUSE + Vector3(-4, 0, 9)
	clear(at, 30.0)
	place_hero(at + Vector3(0, 0, 10), Vector3(0, 0, -1))
	var marr: Boss = battle._spawn_boss("marr", at)
	crowd(at + Vector3(-6, 0, 4), 6, [0.0, 0.0, 0.0, 0.0, 0.0, 1.0], false)
	crowd(at + Vector3(6, 0, 4), 7, [0.6, 0.2, 0.4, 0.0, 0.8], false)
	await prerun(0.4)
	await film_cine("marr", func(): await battle.cine.boss_entrance(marr), 0.2)
	marr.alert()
	fight(true, marr)
	await prerun(1.0)
	await film("marr_fight", 6.5, orbit(8.0, 3.0, 160.0, 225.0, 1.3), {0.5: func(): boss_to(marr, 0.6),
		3.4: func(): boss_to(marr, 0.3)})
	fight(false)


# --- take: Radio Kaldor (Mara) ---------------------------------------------------------------------------------

func _take_radio() -> void:
	var pl: Player = battle.player
	time_of_day(0.05)
	await prerun(0.6)
	# the Boulevard of Unity: billboards, loudspeakers, the broadcasting house
	await film("boulevard", 4.8, dolly(Vector3(3, 2.2, 52), Vector3(2, 3.2, 30), Vector3(0, 6, -40),
		Vector3(0, 7, -60)))
	# a propaganda billboard comes down
	var bb: Destructible = null
	for d in battle.level.destructibles:
		if d is Destructible and d.kind == "billboard" and d.standing():
			if bb == null or d.global_position.distance_to(Vector3(11.4, 0, 26)) < bb.global_position.distance_to(Vector3(11.4, 0, 26)):
				bb = d
	if bb:
		var bp := bb.global_position
		var toward := ((Vector3(0, 0, bp.z) - bp) * Vector3(1, 0, 1)).normalized()
		if toward.length() < 0.5:
			toward = Vector3(0, 0, 1)
		clear(bp, 20.0)
		place_hero(bp + toward * 2.4, -toward)
		var side := toward.cross(Vector3.UP)
		await prerun(0.4)
		await film("billboard", 4.4, dolly(bp + toward * 9.0 + side * 6.0 + Vector3(0, 1.6, 0),
			bp + toward * 8.0 + side * 4.5 + Vector3(0, 1.9, 0), bp + Vector3(0, 3.0, 0), bp + Vector3(0, 1.5, 0)),
			{0.3: func(): tap("charge"), 0.9: func(): bb.damage(99999.0, -toward, true)})
	# a Molotov and a stick of dynamite on the Iron Guard
	var p := Vector3(0, 0, 8)
	clear(p, 30.0)
	place_hero(p + Vector3(0, 0, 9), Vector3(0, 0, -1))
	crowd(p, 11, GRUNTS, false)
	await prerun(0.4)
	await film("molotov", 4.0, ride(Vector3(1.6, 2.2, 4.2), Vector3(1.2, 2.0, 3.6), Vector3(0, 1.0, -9),
		Vector3(0, 1.0, -9)), {0.25: func(): use_sub("molotov")})
	clear(p, 30.0)
	crowd(p + Vector3(0, 0, -1), 11, GRUNTS, false)
	await prerun(0.3)
	await film("dynamite", 4.0, ride(Vector3(-1.8, 2.2, 4.4), Vector3(-1.4, 2.4, 3.8), Vector3(0, 1.0, -9),
		Vector3(0, 1.4, -9)), {0.25: func(): use_sub("dynamite")})
	# Colonel Kreutz: a duel in front of the broadcasting house
	var duel_at := Vector3(0, 0, -44)   # Radio.DUEL_AT
	clear(duel_at, 35.0)
	place_hero(duel_at + Vector3(0, 0, 6), Vector3(0, 0, -1))
	var kreutz: Boss = battle._spawn_boss("kreutz", duel_at + Vector3(0, 0, -6))
	Duel.challenge(battle, battle.units_root, kreutz, duel_at, 0.0, 11.0)
	await prerun(0.6)
	await film_cine("kreutz", func(): await battle.cine.boss_entrance(kreutz), 0.2)
	kreutz.alert()
	fight(true, kreutz)
	await prerun(1.0)
	await film("kreutz_fight", 6.0, orbit(9.0, 3.6, 150.0, 220.0, 1.3), {0.8: func(): boss_to(kreutz, 0.62),
		3.6: func(): boss_to(kreutz, 0.3)})
	await film("duel_ring", 4.2, orbit_at(duel_at, 16.5, 9.0, 220.0, 258.0, 0.5))
	fight(false)
