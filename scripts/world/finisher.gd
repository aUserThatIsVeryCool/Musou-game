class_name Finisher
extends Node3D
## Finishers. A boss, an officer, a mounted policeman or the armoured car that runs out of health does not just drop: they
## break - down on one knee, out of breath, the soldiers around step back - and wait for the last blow. Any attack close
## by gives it (Player._tick), after a few seconds beside them it comes by itself, and if nobody comes they go down alone.
##
## The last blow is a short film: a choreography for two (assets/models/fin_*.glb, made by tools/gen_finishers.py) on a
## clear spot of ground, with cameras, slow motion, faces, sounds and blood after FinisherMeta (tools/finisher_shots.py).
## While it runs both are puppets of this node: it alone moves them, sets the pace of time (Game.film) and holds the
## picture. A camera whose place is taken by a wall looks for another one round the same point.
##
## Only when the film is over does the victim die, in the ordinary way (Unit._die): KOs, experience, morale, `died` and with
## it the missions work as they always did. Whatever cuts a film short ends it the same way.

const REACH := 3.9              # metres between the two (without the victim's own size) for the last blow
const AUTO_AFTER := 2.5         # seconds beside them until it comes by itself
const WAIT_MINE := 8.0          # seconds the beaten one waits for the hero who beat them ...
const WAIT_OTHERS := 3.5        # ... or if somebody else did
const COMMON_GAP := 60.0        # seconds of battle between two finishers of ordinary officers and riders
const FALL_MOST := 2.4           # seconds they may take to come down from wherever the blow caught them
const WAIT_MOST := 20.0          # ... and seconds from the blow until they are dead, whatever happens
const AWE_RADIUS := 9.5         # how far away the soldiers stop fighting and stare
const SKIP_LOCK := 0.7          # seconds before a film can be skipped
const HEROES := ["hero", "tomas", "vesna", "ivo", "halina", "nobody", "august", "runa", "radek"]
const GUNS := {"nobody": "rifle_shot", "runa": "owl_shot_heavy"}      # what their gun sounds like (default: Ivo's revolver)
const HATCH := Vector3(-0.5, 2.39, -1.4)      # the armoured car's rear hatch, in the car's space
const HATCH_R := 0.31
const CAR_BOX := Vector3(1.6, 2.6, 3.2)       # half its width, its height, half its length
## Whose voice a boss's model has (SoundEvents: effort_, hurt_, ko_). Everybody else cries as the soldiers do.
const VOICES := {"warden": "marr", "brask": "brask", "general": "vorn", "kreutz": "kreutz", "commodore": "skarn", "strahl": "strahl"}
## What a film costs the beaten one with "Blood and gore" at Full, by fighter and kind of film: [the mark of the take it happens at,
## seconds after it, what, which way it goes (on the stage: the fighter comes from -Z, X is to their left), how hard]. What: a part of
## the body (Dismember.sever), "burst": the head, under a hammer or a shot (Dismember.burst_head), "throat": a jet of blood from there.
const COSTS := {
	"hero_boss": [["cut", 0.01, "head", Vector3(-0.75, 0.45, -0.75), 1.0]],
	"hero_1": [["blow", 0.02, "arm_L", Vector3(-0.7, 0.8, 0.3), 1.0]],
	"hero_2": [["blow", 0.05, "throat"], ["pull", 0.04, "head", Vector3(0.5, 0.5, 0.6), 0.55]],
	"hero_rider": [["blow", 0.05, "throat"], ["blow", 0.46, "head", Vector3(0.5, 0.5, 0.6), 0.55]],
	"tomas_boss": [["slam", 0.02, "burst", Vector3(0.1, 0.7, 0.4), 1.2]],
	"tomas_1": [["blow", 0.02, "arm_R", Vector3(0.7, 0.5, 0.4), 1.2]],
	"tomas_2": [["blow", 0.02, "burst", Vector3(0.1, 0.7, 0.4), 1.0]],
	"tomas_rider": [["blow", 0.02, "burst", Vector3(0.1, 0.7, 0.4), 1.0]],
	"vesna_boss": [["blow", 0.03, "head", Vector3(0.3, 0.7, -0.6), 0.9]],
	"vesna_1": [["blow", 0.03, "head", Vector3(-0.3, 0.8, 0.5), 0.9]],
	"vesna_2": [["blow", 0.05, "throat"], ["pull", 0.03, "arm_R", Vector3(0.9, 0.6, 0.1), 0.8], ["pull", 0.08, "arm_L", Vector3(-0.9, 0.6, 0.1), 0.8]],
	"vesna_rider": [["blow", 0.05, "throat"], ["blow", 0.42, "head", Vector3(0.3, 0.6, 0.6), 0.6]],
	"ivo_boss": [["shot2", 0.01, "burst", Vector3(0.0, 0.3, 1.0), 1.3]],
	"ivo_1": [["blow", 0.02, "head", Vector3(-0.5, 0.3, -0.5), 0.6]],
	"ivo_2": [["wrist", 0.02, "arm_R", Vector3(0.7, 0.6, 0.2), 0.8]],
	"ivo_rider": [["blow", 0.05, "throat"], ["blow", 0.40, "head", Vector3(0.4, 0.5, 0.6), 0.5]],
	"halina_boss": [["blow", 0.02, "head", Vector3(0.2, 0.6, 0.8), 0.8]],
	"halina_1": [["blow", 0.02, "burst", Vector3(1.0, 0.3, 0.2), 1.1]],
	"halina_2": [["blow", 0.02, "head", Vector3(0.2, 0.6, 0.8), 0.7]],
	"halina_rider": [["blow", 0.02, "head", Vector3(0.2, 0.6, 0.8), 0.7]],
	"nobody_boss": [["blow", 0.02, "arm_L", Vector3(-0.5, 0.5, 0.9), 1.3]],
	"nobody_1": [["blow", 0.02, "arm_R", Vector3(0.6, 0.6, -0.6), 1.2]],
	"nobody_2": [["blow", 0.04, "throat"]],
	"nobody_rider": [["blow", 0.04, "throat"]],
	"august_boss": [["blow", 0.03, "arm_L", Vector3(-0.8, 0.3, 0.3), 0.9]],
	"august_1": [["blow", 0.03, "arm_R", Vector3(0.6, 0.3, 0.5), 0.9]],
	"august_2": [["blow", 0.02, "head", Vector3(0.2, 0.7, 0.6), 0.7]],
	"august_rider": [["blow", 0.02, "head", Vector3(0.2, 0.7, 0.6), 0.7]],
	"runa_boss": [["blow", 0.01, "burst", Vector3(0.0, 0.25, 1.0), 1.4]],
	"runa_1": [["blow", 0.01, "burst", Vector3(0.0, 0.25, 1.0), 1.4]],
	"runa_2": [["blow", 0.01, "burst", Vector3(-0.2, 0.4, -0.5), 1.1]],
	"runa_rider": [["blow", 0.01, "burst", Vector3(-0.6, 0.4, 0.8), 1.3]],
	"radek_boss": [["blow", 0.03, "head", Vector3(0.2, 0.8, -0.8), 1.0]],
	"radek_1": [["blow", 0.02, "burst", Vector3(0.2, 0.7, 0.4), 1.0]],
	"radek_2": [["blow", 0.05, "arm_R", Vector3(0.6, 0.4, 0.6), 0.9], ["thud", 0.05, "throat"]],
	"radek_rider": [["blow", 0.02, "head", Vector3(-0.3, 0.7, 0.5), 0.8]]}

## Ways round a blocked camera: the shot mirrored, turned about the point it looks at (degrees), nearer, higher, and
## how much we would rather not.
static var _ways: Array = []
## Places for the fight round the beaten one: turned (degrees), moved (metres), and the same.
static var _spots: Array = []
static var _libs := {}                        # model name -> AnimationLibrary, or null
static var _crack_tex: Texture2D

var battle: Node
var waiting: Array = []                       # those who are beaten: {unit, h, dir, rank, mine, t, near, asked, phase, ...}
var playing := false                          # a film is running
var take := ""                                # ... which one
var clock := 0.0                              # ... where in its clips we are (seconds)
var last_boss := -100.0                       # Game.clock() of the last boss's film (see BattleBase.stage_won)

var _meta: Dictionary = {}
var _e: Dictionary = {}
var _a: Player                                # the hero
var _b: Unit                                  # the victim (null: the armoured car)
var _car: ArmoredCar
var _xf := Transform3D.IDENTITY               # the stage: the hero comes from its -Z
var _lift := 0.0                              # how high the ground is there (the Ministry's steps)
var _shots: Array = []                        # [{keys, focus, hand, blur, way}]
var _shot := -1
var _next_event := 0
var _next_face := 0
var _mood_until := {}                         # "a" / "b" -> clip time the look on the face ends
var _hold := 0.0                              # real seconds the picture still stands still
var _real := 0.0                              # real seconds since the film began
var _shake := 0.0
var _trail_until := -1.0
var _costs: Array = []                        # what is still to come: [when, what, which way, how hard] (COSTS)
var _skip_asked := false
var _common_at := -1000.0                     # Game.battle_time of the last ordinary finisher
var _variant := {}
var _hidden: Array = []                       # units out of the picture for this shot
var _gone: Array = []                         # the dead who lay in the way, and supplies: out of the picture for the whole film
var _horse: Node3D
var _lid: Node3D
var _lid_v := Vector3.ZERO
var _charge: Node3D
var _charge_v := Vector3.ZERO
var _blown := false
var _jet: WaterJet                            # the Fire Chief's hose ...
var _jet_until := -1.0                        # ... and when it is shut
var _nine: Hound                              # the Houndmaster's dog waits out of the picture ...
var _dog: Node3D                              # ... while a stand-in plays her part
var _dog_anim: AnimationPlayer
var _dog_clip := -1
var cam: Camera3D
var _dof: CameraAttributesPractical
var _key: OmniLight3D
var _rim: OmniLight3D
var _noise: FastNoiseLite
var _hint: Label


## The finishers of the running battle, or null.
static func current() -> Finisher:
	var b = Game.battle
	if b == null or not is_instance_valid(b):
		return null
	var f = b.get("finisher")
	return f if f != null and is_instance_valid(f) else null


## Called by Unit.take_hit when a blow takes the last of a unit's health: true if the unit breaks instead of dying now.
static func claim(u: Unit, h: Dictionary, dir: Vector3) -> bool:
	var f := current()
	return f != null and f._claim(u, h, dir, true)


## Called by MountedPolice when the rider would be thrown: true if they sway in the saddle and wait for the hero instead.
static func claim_rider(u: Unit, h: Dictionary, dir: Vector3) -> bool:
	var f := current()
	return f != null and f._claim(u, h, dir, false)


func _ready() -> void:
	cam = Camera3D.new()
	cam.fov = 40.0
	cam.near = 0.05
	cam.far = 500.0
	add_child(cam)
	_dof = CameraAttributesPractical.new()
	_dof.dof_blur_far_transition = 5.0
	_dof.dof_blur_near_transition = 0.4
	_key = _lamp(Color(1.0, 0.92, 0.84))
	_rim = _lamp(Color(0.72, 0.84, 1.0))
	_noise = FastNoiseLite.new()
	_noise.frequency = 0.55
	process_priority = -20                    # the bodies are posed before anything looks at them
	if not Game.skip_cutscenes and Settings.finishers < 2:
		_prepare.call_deferred()


func _lamp(color: Color) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.light_color = color
	l.omni_range = 7.0
	l.omni_attenuation = 1.2
	l.light_specular = 0.35
	l.light_volumetric_fog_energy = 0.0
	l.shadow_enabled = false
	l.visible = false
	add_child(l)
	return l


## Reads the clips while the loading card is still up, so that nothing halts when the first one breaks.
func _prepare() -> void:
	for n in Game.heroes().map(func(h): return h.model_name) + ["officer", "duelist", "riot_police", battle.boss_model()]:
		library(n)
		Loader.pulse()
	_plan_ways()
	_cracks()


## The finisher clips of a model as an animation library, or null if it has none.
static func library(model: String) -> AnimationLibrary:
	if _libs.has(model):
		return _libs[model]
	var path := "res://assets/models/fin_%s.glb" % model
	var lib: AnimationLibrary = null
	if ResourceLoader.exists(path):
		var root: Node = (load(path) as PackedScene).instantiate()
		var ap: AnimationPlayer = root.find_child("AnimationPlayer", true, false)
		if ap:
			lib = ap.get_animation_library(&"")
			for n in lib.get_animation_list():
				var an := lib.get_animation(n)
				an.loop_mode = Animation.LOOP_LINEAR if n == &"broken" else Animation.LOOP_NONE
				for i in an.get_track_count():   # a curve through the keys: slow motion shows every corner
					if an.track_get_type(i) != Animation.TYPE_SCALE_3D:
						an.track_set_interpolation_type(i, Animation.INTERPOLATION_CUBIC)
		root.free()
	_libs[model] = lib
	return lib


## Gives a unit its finisher clips ("fin/..."); false if there are none.
static func equip(u: Unit) -> bool:
	if u.anim == null:
		return false
	if u.anim.has_animation_library(&"fin"):
		return true
	var lib := library(u.model_name)
	if lib == null:
		return false
	u.anim.add_animation_library(&"fin", lib)
	return true


# --- beaten, but not dead yet ----------------------------------------------------------------------------------------------

## 3: a boss, 2: a duelist, the armoured car or an officer with a part in the story, 1: other officers and riders, 0: nobody.
static func rank_of(u: Unit) -> int:
	if u is ArmoredCar:
		return 2
	if u is Enemy:
		match (u as Enemy).kind:
			Enemy.Kind.BOSS:
				return 3
			Enemy.Kind.DUELIST:
				return 2
			Enemy.Kind.OFFICER:
				return 2 if (u as Enemy).story else 1
			Enemy.Kind.MOUNTED:
				return 1
	return 0


## What the takes call the victim.
static func victim_name(u: Unit) -> String:
	if u is ArmoredCar:
		return "apc"
	if u is MountedPolice:
		return "rider"
	return u.model_name


func _claim(u: Unit, h: Dictionary, dir: Vector3, killed: bool) -> bool:
	var rank := rank_of(u)
	if rank == 0 or playing or Game.cinematic or Game.skip_cutscenes or battle.ended or h.get("no_finisher", false):
		return false
	if Settings.finishers == 2 or (Settings.finishers == 1 and rank < 3):
		return false
	var p: Player = battle.player
	var src = h.get("source")
	if not is_instance_valid(p) or p.dead or not (src is Unit and (src as Unit).team == Game.TEAM_REBEL):
		return false
	if not p.model_name in HEROES or library(p.model_name) == null or u.has_meta(&"no_finisher"):
		return false
	var mine: bool = src is Player or src is Hound        # (either of the two fighters, or the dog of one of them)
	var gap := _gap(u)
	if rank == 1 and (not mine or gap > 4.0 or Game.battle_time - _common_at < COMMON_GAP or not waiting.is_empty()):
		return false
	if rank == 2 and (gap > (20.0 if mine else 9.0) or not waiting.is_empty()):
		return false
	if rank < 3 and u.position.y > u.ground_y + 1.4 or u.ground_y > 1.0:
		return false                           # thrown high into the air: that was the last blow
	if not (u is ArmoredCar or u is MountedPolice) and not equip(u):
		return false
	_break(u, h, dir, rank, mine, killed)
	return true


## Down on one knee. From here on nothing can hurt them and nobody but this node decides what they do.
func _break(u: Unit, h: Dictionary, dir: Vector3, rank: int, mine: bool, killed: bool) -> void:
	var p: Player = battle.player
	u.wake()
	u._interrupt()
	u.broken = true
	u.state = Unit.State.HIT
	u._stun = INF
	u.state_time = 0.0
	u.move_dir = Vector3.ZERO
	u.extra_vel = Vector3.ZERO
	u.knock = dir * (1.6 if not u is ArmoredCar else 0.0)
	Game.unregister(u)
	u._on_broken()
	var e := {"unit": u, "h": h, "dir": dir, "rank": rank, "mine": mine, "killed": killed, "t": 0.0, "near": 0.0,
			"asked": false, "awe": 0.0, "phase": "break", "pose_t": 0.0, "age": 0.0, "off": Vector3.INF, "off_t": 0.0}
	waiting.append(e)
	if u is MountedPolice:
		u.play("rear" if u.has_anim("rear") else "idle", 0.1, 1.0, true)
		Sfx.event("horse_neigh", u.global_position + Vector3(0, 2.4, 0), 0.0, 1.05)
	elif not u is ArmoredCar:
		if u.position.y > u.ground_y + 0.25:
			e.phase = "fall"
			if not u._tumbling() and not u._floored_clip():
				u.play("air" if u.has_anim("air") else "knockdown", 0.12, 1.0, true)
		else:
			u.face_now(u.flat_to(p.global_position))
			var down := u._floored_clip()
			u.play("fin/broken" if down else "fin/break", 0.35 if down else 0.12, 1.0, true)
	var at := _head(u)
	Fx.flash_light(at, Color(1.0, 0.8, 0.45), 3.0, 6.0, 0.35)
	Sfx.event("hit_finisher", at, 2.0, 0.9, true)
	Sfx.event("slowmo", null, 0.0, 1.0)
	Sfx.duck(-8.0, 1.6, 1.2)
	if u is Enemy:
		_voice(u, "pain", at, 2.0)
		Sfx.later(0.45, "bodyfall_gear", u.global_position + Vector3(0, 0.3, 0), -3.0, 0.9)
	Game.rumble(0.4, 0.9, 0.3)
	Game.slowmo(0.3, 0.75)
	if mine and _gap(u) < 6.0 and is_instance_valid(battle.cam):
		battle.cam.punch(9.0, 1.2, 0.35)


func _physics_process(delta: float) -> void:
	if playing or waiting.is_empty() or Game.cinematic:
		return
	var real := delta / maxf(Engine.time_scale, 0.05)
	for e in waiting.duplicate():
		if not is_instance_valid(e.unit) or (e.unit as Unit).dead:
			waiting.erase(e)
			continue
		e.age += real
		if e.age > WAIT_MOST:                  # nobody stays on their knees for good: the stage waits for their death
			waiting.erase(e)
			_set_down(e.unit)
			_lay_down(e)
			continue
		_wait(e, real, delta)
		if playing:
			return


func _wait(e: Dictionary, real: float, delta: float) -> void:
	var u: Unit = e.unit
	var p: Player = battle.player
	e.pose_t += delta
	match String(e.phase):
		"fall":
			var low := u.position.y <= u.ground_y + 0.02
			if not low and e.pose_t > FALL_MOST:   # wedged in between two things
				_set_down(u)
				low = true
			elif not low and is_zero_approx(u.vy):
				_slide_off(e, delta)
			if low and e.pose_t > 0.15:
				e.phase = "break"
				e.pose_t = 0.5
				u.state = Unit.State.HIT
				u._stun = INF
				u.vy = 0.0
				u.face_now(u.flat_to(p.global_position) if is_instance_valid(p) else u.forward())
				u.play("fin/broken", 0.35, 1.0, true)
				Fx.dust(u.global_position, 1.0)
			return
		"break":
			if e.pose_t >= 0.97:
				e.phase = "kneel"
				u.play("idle" if u is MountedPolice else "fin/broken", 0.15, 1.0)
		"collapse":
			if e.pose_t >= 0.85 and not e.get("down", false):
				e.down = true
				_ground_hit(_body(u), 1.0)
			if e.pose_t >= 1.58:
				waiting.erase(e)
				_lay_down(e)
			return
	e.t += real
	e.awe -= real
	if e.awe <= 0.0:
		e.awe = 0.3
		_stand_back(u)
	if not is_instance_valid(p) or p.dead or battle.ended:
		_go_down(e)
		return
	var gap := _gap(u)
	if p.state == Unit.State.ATTACK and p.attack_name == "musou":
		e.t -= real                            # the hero's Fury runs its course first
		return
	if gap <= 0.8 and e.mine:
		e.near += real
		p.safe_t = 0.25                        # nobody can take the moment from them
	var ready: bool = e.t >= 0.85 and (p.position.y < p.ground_y + 0.3 or is_zero_approx(p.vy)) \
			and p.state in [Unit.State.IDLE, Unit.State.MOVE, Unit.State.ATTACK, Unit.State.GUARD]
	if ready and gap <= 0.8 and (e.asked or e.near >= AUTO_AFTER):
		if not _start(e):
			_go_down(e)
		return
	if e.t > (WAIT_MINE if e.mine else WAIT_OTHERS) and not (e.asked and gap <= 0.8 and e.t < 10.0):
		_go_down(e)


## They came down on something (sandbags, a crate, a cart), where they would never touch the ground: down its nearest side.
func _slide_off(e: Dictionary, delta: float) -> void:
	var u: Unit = e.unit
	e.off_t -= delta
	if e.off_t <= 0.0:
		e.off_t = 0.6
		e.off = _free_ground(u)
	if e.off != Vector3.INF:
		u.knock = u.flat_to(e.off).normalized() * 3.4


## The nearest free ground round `u`, on the hero's side if it can be; or INF.
func _free_ground(u: Unit) -> Vector3:
	var p: Player = battle.player
	var to := u.flat_to(p.global_position) if is_instance_valid(p) else u.forward()
	var turn := atan2(to.x, to.z)
	var cyl := CylinderShape3D.new()
	cyl.height = 1.2
	cyl.radius = maxf(u.radius, 0.4)
	var q := PhysicsShapeQueryParameters3D.new()
	q.shape = cyl
	q.collision_mask = 1
	q.exclude = [u.get_rid()]
	var space := get_world_3d().direct_space_state
	for r in [0.0, 0.7, 1.1, 1.5, 2.0, 2.6, 3.3, 4.2, 5.4, 7.0]:
		for i in (16 if r > 0.0 else 1):
			var a := turn + (1.0 if i % 2 else -1.0) * float((i + 1) / 2) * TAU / 16.0
			var at := Vector3(u.global_position.x + sin(a) * r, u.ground_y, u.global_position.z + cos(a) * r)
			if not battle.level.is_open(at):
				continue
			q.transform.origin = at + Vector3(0, 0.7, 0)
			if space.intersect_shape(q, 1).is_empty():
				return at
	return Vector3.INF


## Puts them on free ground at once.
func _set_down(u: Unit) -> void:
	if u is ArmoredCar or u is MountedPolice or u.position.y <= u.ground_y + 0.02:
		return
	var at := _free_ground(u)
	u.global_position = at if at != Vector3.INF else Vector3(u.global_position.x, u.ground_y, u.global_position.z)
	u._tick_from = u.global_position
	u.vy = 0.0
	u.knock = Vector3.ZERO


## Nobody came: they fall over by themselves (the car burns out, the rider slips from the saddle).
func _go_down(e: Dictionary) -> void:
	var u: Unit = e.unit
	if u is ArmoredCar or u is MountedPolice:
		waiting.erase(e)
		_lay_down(e)
		return
	if e.phase == "collapse":
		return
	e.phase = "collapse"
	e.pose_t = 0.0
	u.play("fin/collapse", 0.15, 1.0, true)
	_voice(u, "death", _head(u), 2.0)


## The end of it: from here on the unit is dead like any other.
func _lay_down(e: Dictionary, filmed := false) -> void:
	var u: Unit = e.unit
	if not is_instance_valid(u) or u.dead:
		return
	u.broken = false
	u.puppet = false
	u.vy = 0.0
	u.knock = Vector3.ZERO
	var h: Dictionary = (e.h as Dictionary).duplicate()
	if u is MountedPolice and not filmed:
		u.set_meta(&"no_finisher", true)
		if e.killed:
			u._die(h, e.dir)
		else:
			(u as MountedPolice)._dismount(e.dir)
		return
	if filmed:
		h.source = battle.player
	if u is ArmoredCar:
		if filmed:
			h.kind = "blast"
			h.lift = 4.0
		u._die(h, u.forward() if filmed else e.dir)
		return
	u.position.y = u.ground_y
	u.rest_time = 9.0
	u.state = Unit.State.DOWN                  # Unit._die leaves a body that is down in the pose it has
	h.kind = "heavy"
	h.force = 0.0
	h.finisher = true                          # ... and it has bled, screamed and fallen already
	u._die(h, e.dir)
	u.knock = Vector3.ZERO


## How far the hero is from being able to strike (metres; 0 or less: near enough).
func _gap(u: Unit) -> float:
	var p: Player = battle.player
	if not is_instance_valid(p):
		return INF
	if u is ArmoredCar:
		var q := u.global_transform.affine_inverse() * p.global_position
		return Vector2(maxf(absf(q.x) - CAR_BOX.x, 0.0), maxf(absf(q.z) - CAR_BOX.z, 0.0)).length() - 2.6
	return u.flat_to(p.global_position).length() - REACH - (1.0 if u is MountedPolice else u.radius)


## Whether an attack right now would be the last blow (Player._tick asks before it starts one; so do the HUD and the
## touch buttons).
func at_hand() -> bool:
	if playing or Game.cinematic:
		return false
	for e in waiting:
		if e.phase != "collapse" and e.t >= 0.4 and is_instance_valid(e.unit) and _gap(e.unit) <= 0.0:
			return true
	return false


## The hero strikes: the film starts as soon as both are ready for it.
func strike() -> void:
	for e in waiting:
		if e.phase != "collapse" and is_instance_valid(e.unit) and _gap(e.unit) <= 0.0:
			e.asked = true
			return


## For the HUD: the one who waits for the last blow {unit, near, left} (left: how much of the time is over, 0..1).
func prompt() -> Dictionary:
	if playing or Game.cinematic:
		return {}
	for e in waiting:
		if e.phase != "collapse" and e.t > 0.25 and is_instance_valid(e.unit):
			return {"unit": e.unit, "near": _gap(e.unit) <= 0.0, "left": clampf(e.near / AUTO_AFTER, 0.0, 1.0) if e.mine else 0.0}
	return {}


## Everyone near lowers the weapon, steps back and stares.
func _stand_back(u: Unit) -> void:
	for o in Game.units_near(u.global_position, AWE_RADIUS):
		if o == battle.player or not (o is Enemy or o is Ally):
			continue
		if o is Enemy:
			if o.kind == Enemy.Kind.BOSS or o.passive > 0:
				continue
			o._release()
		o.awe_t = 0.8
		o.awe_at = u.global_position


# --- where it happens --------------------------------------------------------------------------------------------------------

static func _plan_ways() -> void:
	if not _ways.is_empty():
		return
	for mirror in [false, true]:
		for turn in [0.0, 14.0, -14.0, 28.0, -28.0, 45.0, -45.0, 65.0, -65.0, 90.0, -90.0, 125.0, -125.0]:
			for near in [1.0, 0.8, 0.62]:
				for up in [0.0, 0.45, 0.9]:
					_ways.append([mirror, turn, near, up, (0.8 if mirror else 0.0) + absf(turn) / 30.0 + (1.0 - near) * 3.0 + up * 1.1])
	_ways.sort_custom(func(a, b): return a[4] < b[4])
	for turn in [0.0, 20.0, -20.0, 40.0, -40.0, 65.0, -65.0, 90.0, -90.0, 120.0, -120.0, 150.0, -150.0, 180.0]:
		for ring in [[0.0, 1], [0.8, 8], [1.6, 8], [2.6, 10], [4.0, 12], [6.0, 12]]:
			for i in int(ring[1]):
				var a := TAU * i / float(ring[1])
				_spots.append([turn, Vector3(sin(a), 0, cos(a)) * float(ring[0]), absf(turn) / 60.0 + float(ring[0]) * 0.7])
	_spots.sort_custom(func(a, b): return a[2] < b[2])


## Looks for clear, level ground for the take near the victim: the place that costs the least change, and from which the
## cameras see something. Sets the stage and returns true, or returns false.
func _find_place(u: Unit) -> bool:
	_plan_ways()
	var p: Player = battle.player
	var from := u.flat_to(p.global_position)
	var yaw := atan2(-from.x, -from.z) if from.length() > 0.1 else u.rotation.y + PI
	var is_car := u is ArmoredCar
	if is_car:
		yaw = u.rotation.y
	var skip: Array[RID] = [u.get_rid(), p.get_rid()]
	var best := INF
	var found := 0
	for s in _spots:
		if s[2] >= best:
			break
		var xf := Transform3D(Basis(Vector3.UP, yaw + deg_to_rad(s[0])), Vector3.ZERO)
		xf.origin = Vector3(u.global_position.x, 0.0, u.global_position.z) + Basis(Vector3.UP, yaw) * (s[1] as Vector3)
		if not _fits(xf, skip, is_car):
			continue
		var shots := _plan_shots(xf, skip, is_car)
		var cost: float = s[2] + float(shots[1])
		if cost < best:
			best = cost
			_xf = xf
			_shots = shots[0]
		found += 1
		if found >= 5:
			break
	_lift = Level.step_lift(_xf.origin)
	_xf.origin.y = _lift
	return best < INF


## Whether the ground the take needs is free and level at `xf`.
func _fits(xf: Transform3D, skip: Array[RID], is_car: bool) -> bool:
	var level: Level = battle.level
	var space := get_world_3d().direct_space_state
	var q := PhysicsShapeQueryParameters3D.new()
	q.collision_mask = 1
	q.exclude = skip
	var cyl := CylinderShape3D.new()
	cyl.height = 1.2
	q.shape = cyl
	var lift := Level.step_lift(xf.origin)
	if not level.is_open(xf * Vector3(_meta.to[0], 0.0, _meta.to[1])):   # the fight goes on from there
		return false
	if is_car:
		var box := BoxShape3D.new()
		box.size = Vector3(CAR_BOX.x * 2.0 - 0.3, 1.8, CAR_BOX.z * 2.0 - 0.3)
		var b := PhysicsShapeQueryParameters3D.new()
		b.collision_mask = 1
		b.exclude = skip
		b.shape = box
		b.transform = Transform3D(xf.basis, xf.origin + Vector3(0, 1.3, 0))
		if not space.intersect_shape(b, 1).is_empty():
			return false
	for d in _meta.ground:
		var at := xf * Vector3(d[0], 0.0, d[1])
		if absf(Level.step_lift(at) - lift) > 0.02:
			return false
		if is_car and absf(d[0]) < CAR_BOX.x and absf(d[1]) < CAR_BOX.z:
			continue                               # up on the car
		cyl.radius = d[2]
		q.transform.origin = at + Vector3(0, 0.95, 0)
		if not space.intersect_shape(q, 1).is_empty():
			return false
		if not level.is_open(at):                  # a lamp post in the same square, or water?
			cyl.radius = 1.9
			if space.intersect_shape(q, 1).is_empty():
				return false
	for o in Game.units_near(xf.origin, 9.0, Game.TEAM_NEUTRAL):
		if o is Barrel and _on_set(xf, o.global_position, 0.5):
			return false
	for o in battle.units_root.get_children():
		if o is ArmoredCar and o.dead and _on_set(xf, o.global_position, 3.4):
			return false
	return true


## Whether `pos` is within `margin` metres of the ground the two of them need.
func _on_set(xf: Transform3D, pos: Vector3, margin: float) -> bool:
	var q := xf.affine_inverse() * Vector3(pos.x, xf.origin.y, pos.z)
	for d in _meta.ground:
		if Vector2(q.x - float(d[0]), q.z - float(d[1])).length() < float(d[2]) + margin:
			return true
	return false


# --- cameras -------------------------------------------------------------------------------------------------------------------

## Finds a free place for every camera of the take. Returns [shots, cost].
func _plan_shots(xf: Transform3D, skip: Array[RID], is_car: bool) -> Array:
	var out: Array = []
	var total := 0.0
	for s in _meta.shots:
		var keys: Array = s.keys
		var n := keys.size() / 8
		var tries: Array = [0, n / 2, n - 1] if n < 9 else [0, n / 4, n / 2, 3 * n / 4, n - 1]
		var best := INF
		var way: Array = []
		var count := 0
		for w in _ways:
			if w[4] >= best or count > 90:
				break
			count += 1
			var c: float = w[4]
			for i in tries:
				c += _look_cost(xf, keys, i, w, skip, is_car, s.focus)
				if c >= best:
					break
			if c < best:
				best = c
				way = w
		if best >= 50.0:                           # nothing is free: the shot as it is, drawn in front of the wall
			way = _ways[0]
			best = 8.0
		out.append({"keys": keys, "focus": s.focus, "hand": s.hand, "blur": s.blur, "way": way, "tight": best >= 8.0})
		total += best
	return [out, total]


## A camera's place (stage space) after going the way `w` round the point it looks at.
static func _placed(at: Vector3, look: Vector3, w: Array) -> Vector3:
	var v := at - look
	if w[0]:
		v.x = -v.x
	v = v.rotated(Vector3.UP, deg_to_rad(w[1])) * float(w[2])
	var q := look + v
	q.y = maxf(q.y + float(w[3]), 0.16)
	return q


## What is wrong with the camera key `i` seen the way `w`: a wall in between (50 and more), or the wrong one in front.
func _look_cost(xf: Transform3D, keys: Array, i: int, w: Array, skip: Array[RID], is_car: bool, focus: String) -> float:
	var o := i * 8
	var look := Vector3(keys[o + 4], keys[o + 5], keys[o + 6])
	var at := _placed(Vector3(keys[o + 1], keys[o + 2], keys[o + 3]), look, w)
	var wat := xf * at
	var space := get_world_3d().direct_space_state
	var q := PhysicsShapeQueryParameters3D.new()
	var ball := SphereShape3D.new()
	ball.radius = 0.28
	q.shape = ball
	q.collision_mask = 1
	q.exclude = skip
	q.transform.origin = wat
	if not space.intersect_shape(q, 1).is_empty():
		return 60.0
	if is_car and w[4] > 0.0 and absf(at.x) < CAR_BOX.x + 0.3 and absf(at.z) < CAR_BOX.z + 0.3 and at.y < CAR_BOX.y + 0.2:
		return 60.0
	if _behind_steps(wat, xf * look):
		return 60.0
	var t := float(keys[o])
	var ha := _hips("a", t)
	var hb := _hips("b", t) if not is_car else look
	if not _clear(space, wat, xf * look, skip):
		return 60.0
	var c := 0.0
	if not _clear(space, wat, xf * (ha + Vector3(0, 0.3, 0)), skip):
		c += 60.0 if focus == "a" else 6.0
	if not _clear(space, wat, xf * (hb + Vector3(0, 0.3, 0)), skip):
		c += 60.0 if focus == "b" else 6.0
	if w[4] > 0.0 and not is_car and focus != "":
		# somebody else's back in the middle of the picture
		var main := ha if focus == "a" else hb
		var other := hb if focus == "a" else ha
		var v := main - at
		var k := clampf((other - at).dot(v) / maxf(v.length_squared(), 0.01), 0.0, 1.0)
		var off := (at + v * k - other) * Vector3(1, 0, 1)
		if k < 0.92 and off.length() < 0.42:
			c += 3.0
	return c


## Whether the Ministry's front steps stand in the view from `a` to `b`. They have no collision (everybody walks up them),
## so the rays do not find them.
static func _behind_steps(a: Vector3, b: Vector3) -> bool:
	for off in [Vector3.ZERO, Vector3(0.35, 0, 0), Vector3(-0.35, 0, 0), Vector3(0, 0, 0.35), Vector3(0, 0, -0.35)]:
		if a.y < Level.step_lift(a + off) + 0.1:
			return true
	for i in 6:
		var p := a.lerp(b, 0.1 + i * 0.16)
		if p.y < Level.step_lift(p) + 0.05:
			return true
	return false


func _clear(space: PhysicsDirectSpaceState3D, a: Vector3, b: Vector3, skip: Array[RID]) -> bool:
	var r := PhysicsRayQueryParameters3D.create(a, b, 1, skip)
	r.hit_from_inside = true
	return space.intersect_ray(r).is_empty()


## Where the hips of one of the two are at `t` (stage space), read from the clip.
func _hips(who: String, t: float) -> Vector3:
	var an: Animation = _clips.get(who)
	if an == null:
		return Vector3(0, 1, 0)
	return an.position_track_interpolate(_hip_track[who], t)


var _clips := {}
var _hip_track := {}


func _read_clip(who: String, model: String, clip: String) -> bool:
	var lib := library(model)
	if lib == null or not lib.has_animation(clip):
		return false
	var an := lib.get_animation(clip)
	for i in an.get_track_count():
		if an.track_get_type(i) == Animation.TYPE_POSITION_3D and String(an.track_get_path(i)).ends_with(":hips"):
			_clips[who] = an
			_hip_track[who] = i
			return true
	return false


# --- the film ---------------------------------------------------------------------------------------------------------------------

## Sets the stage for the last blow and rolls. Returns false if there is no room for it.
func _start(e: Dictionary) -> bool:
	var u: Unit = e.unit
	var p: Player = battle.player
	var hero := p.model_name
	var what := victim_name(u)
	var n := ""
	if what in ["officer", "duelist"]:
		var v: int = _variant.get(what, randi() % 2)
		_variant[what] = 1 - v
		n = "_%d" % (v + 1)
	take = "%s_%s%s" % [hero, what, n]
	if not FinisherMeta.TAKES.has(take) or not equip(p):
		return false
	_meta = FinisherMeta.TAKES[take]
	_clips.clear()
	if not _read_clip("a", hero, "f_%s%s" % [what, n]):
		return false
	var clip_b := "f_%s%s" % [hero, n]
	if what != "apc" and not _read_clip("b", "riot_police" if what == "rider" else u.model_name, clip_b):
		return false
	if not _find_place(u):
		return false
	waiting.erase(e)
	_e = e
	_a = p
	_car = u as ArmoredCar
	_b = null if _car else u
	_common_at = Game.battle_time
	if e.rank == 3:
		last_boss = Game.clock()
	playing = true
	clock = 0.0
	_shot = -1
	_next_event = 0
	_next_face = 0
	_mood_until.clear()
	_hold = 0.0
	_real = 0.0
	_shake = 0.0
	_trail_until = -1.0
	_skip_asked = false
	_blown = false
	Game.set_film(true)
	Game.set_cinematic(true)
	battle.hud.letterbox(true, 0.12)
	battle.hud.dialogue.clear()                # nobody talks over the last blow
	battle.hud.dialogue.modulate.a = 0.0
	battle.hud.drop_prompt()
	if p.lock_target != null:
		p.set_lock(null)
	p._interrupt()
	p.invuln = true
	_rings(false)
	if what == "rider":
		_saddle(u)
	_count_the_costs(hero, what, n)
	if _meta.has("dog"):
		_call_dog()
	_clear_set()
	Gore.wipe(0.2)
	_put(p, "fin/f_%s%s" % [what, n])
	if _b:
		_put(_b, "fin/" + clip_b)
	elif _car:
		_car.puppet = true
		_car.global_transform = Transform3D(_xf.basis, Vector3(_xf.origin.x, 0.0, _xf.origin.z))
		_car._tick_from = _car.global_position
		_car._tick_yaw = _car.rotation.y
	cam.attributes = _dof if Settings.quality > 0 else null
	cam.current = true
	_key.visible = true
	_rim.visible = true
	Sfx.duck(-9.0, float(_meta.seconds), 1.6, 0.1, 0.35)
	Sfx.event("slowmo", null, -3.0, 1.15)
	_frame(0.0, 0.0)
	return true


## What this film will cost the victim, in the order it happens: [when, what, which way, how hard].
func _count_the_costs(hero: String, what: String, n: String) -> void:
	_costs.clear()
	var kind := n.trim_prefix("_") if n != "" else ("rider" if what == "rider" else "boss")
	if _b == null or Gore.level() < 2 or not Dismember.has_parts(_b.model_name):
		return
	for c in COSTS.get("%s_%s" % [hero, kind], []):
		_costs.append([float(_meta.marks.get(c[0], _meta.marks.blow)) + float(c[1]), c[2], c[3] if c.size() > 3 else Vector3.UP, c[4] if c.size() > 4 else 1.0])
		if c[2] == "burst":
			Dismember.shards(_b.model_name)
	_costs.sort_custom(func(p, q): return p[0] < q[0])


## ... and now it is due.
func _pay(c: Array) -> void:
	var dir: Vector3 = (_xf.basis * (c[2] as Vector3)).normalized()
	var at := _head(_b)
	match String(c[1]):
		"burst":
			Dismember.burst_head(_b, dir, c[3])
			_jolt(0.7)
		"throat":
			var i := _b.skeleton.find_bone("neck") if _b.skeleton else -1
			if i < 0:
				return
			var hole := BoneAttachment3D.new()
			hole.bone_idx = i
			_b.skeleton.add_child(hole)
			hole.transform = _b.skeleton.get_bone_global_pose(i)
			at = hole.global_position
			Gore.spurt(hole, (Vector3.UP + _xf.basis * Vector3(0.25, 0.0, 0.1)).normalized(), 3.0, 1.7)
			Gore.burst(at, Vector3.UP, 1.3)
			hole.create_tween().tween_callback(hole.queue_free).set_delay(6.0)
		_:
			if not Dismember.sever(_b, c[1], dir, c[3], true):
				return
			at = (_b.get_meta("gore_" + String(c[1])) as Node3D).global_position
			Gore.burst(at, dir, 2.0)
			Gore.burst(at, Vector3.UP, 1.2)
			_jolt(0.35)
	Gore.stain(_a, 0.1)
	Gore.stain(_b, 0.25)
	Gore.pool(Vector3(at.x, _lift, at.z), 0.9, 5.0)


## The rings under the heroes' feet are no part of a film.
func _rings(on: bool) -> void:
	for h in Game.heroes():
		if is_instance_valid(h.marker):
			h.marker.visible = on


## Makes a unit a puppet that stands where the stage is; its clip carries it from there.
func _put(u: Unit, clip: String) -> void:
	u.puppet = true
	u.state = Unit.State.IDLE
	u.velocity = Vector3.ZERO
	u.knock = Vector3.ZERO
	u.vy = 0.0
	u._clear_danger()
	u._flash = 0.0
	u._set_overlay(null)
	u.global_position = Vector3(_xf.origin.x, 0.0, _xf.origin.z)
	u.rotation = Vector3(0, _xf.basis.get_euler().y, 0)
	u._tick_from = u.global_position
	u._tick_yaw = u.rotation.y
	if u.vis:
		u.vis.transform = Transform3D.IDENTITY
	u._lean = Vector2.ZERO
	u.model.transform = Transform3D(Basis.IDENTITY, Vector3(0, _lift, 0))   # everybody at the size the take was made for
	u.anim.active = true
	u.cur_anim = clip
	if u == _a and u.skeleton:
		u.skeleton.reset_bone_poses()          # whatever a take leaves alone is at rest in it (a hose, a hand grenade)
	u.anim.play(clip, 0.0)
	u.anim.speed_scale = 0.0
	u.anim.seek(0.0, true)


## The mounted policeman splits into a rider, who acts, and a horse that will run.
func _saddle(u: Unit) -> void:
	var rider := Enemy.create(Enemy.Kind.RIOT)
	rider.position = u.global_position
	rider.home = (u as Enemy).home
	rider.drop_chance = (u as Enemy).drop_chance
	battle.units_root.add_child(rider)
	Game.unregister(rider)
	rider.last_attacker = _a
	equip(rider)
	_b = rider
	u.visible = false
	u.puppet = true
	_horse = Game.model("horse").instantiate()
	CharShading.apply(_horse)
	add_child(_horse)
	_horse.global_transform = _xf * Transform3D(Basis(Vector3.UP, PI * 0.5), Vector3.ZERO)
	var ap: AnimationPlayer = _horse.find_child("AnimationPlayer", true, false)
	if ap and ap.has_animation("idle"):
		ap.play("idle")


## The Houndmaster's Nine has a part of her own: a stand-in plays it.
func _call_dog() -> void:
	var real = _a.kit.get("dog") if _a.kit else null
	_nine = real as Hound if is_instance_valid(real) else null
	if _nine:
		_nine.step_out()
	_dog = Game.model("nine").instantiate()
	CharShading.apply(_dog)
	add_child(_dog)
	_dog_clip = -1
	_dog_anim = _dog.find_child("AnimationPlayer", true, false)
	if _dog_anim:
		_dog_anim.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
		for n in _dog_anim.get_animation_list():
			if Game.anim_meta("nine", n).get("loop", false):
				_dog_anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	_dog_moves(0.0)


## Where she is (many times a second, in the stage's space) and which of her own clips she plays: [from, clip, its second,
## how fast, seconds of blending].
func _dog_moves(step: float) -> void:
	if not is_instance_valid(_dog):
		return
	var way: Array = _meta.dog.way
	var n := way.size() / 4
	var x := clampf(clock / float(_meta.length), 0.0, 1.0) * (n - 1)
	var i := mini(int(x), n - 2)
	var a := Vector3(way[i * 4], way[i * 4 + 1], way[i * 4 + 2])
	var b := Vector3(way[i * 4 + 4], way[i * 4 + 5], way[i * 4 + 6])
	var yaw := lerp_angle(deg_to_rad(way[i * 4 + 3]), deg_to_rad(way[i * 4 + 7]), x - i)
	_dog.global_transform = _xf * Transform3D(Basis(Vector3.UP, yaw), a.lerp(b, x - i))
	if _dog_anim == null:
		return
	_dog_anim.advance(step)
	var clips: Array = _meta.dog.clips
	while (_dog_clip + 1) * 5 < clips.size() and float(clips[(_dog_clip + 1) * 5]) <= clock:
		_dog_clip += 1
		var c := _dog_clip * 5
		var rate := float(clips[c + 3])
		_dog_anim.play(String(clips[c + 1]), float(clips[c + 4]) if _dog_clip > 0 else 0.0, rate)
		_dog_anim.seek(float(clips[c + 2]) + (clock - float(clips[c])) * rate, true)


## The film is over: Nine stands where it leaves her.
func _dismiss_dog() -> void:
	if not is_instance_valid(_dog):
		return
	_dog.queue_free()
	_dog = null
	_dog_anim = null
	if is_instance_valid(_nine):
		var way: Array = _meta.dog.way
		var n := way.size()
		_nine.step_in(_xf * Vector3(way[n - 4], 0.0, way[n - 2]), _xf.basis.get_euler().y + deg_to_rad(way[n - 1]))
	_nine = null


func _bolt() -> void:
	if not is_instance_valid(_horse):
		return
	LooseHorse.bolt(battle.units_root, _horse.global_position, _horse.global_rotation.y, _xf.basis.x, false)
	Sfx.event("horse_neigh", _horse.global_position + Vector3(0, 2.0, 0), 2.0, 1.08)
	_horse.queue_free()
	_horse = null


## Soldiers on the set step aside (nobody sees it: it happens on the cut), the dead who lie there are taken away.
func _clear_set() -> void:
	var level: Level = battle.level
	_clear_items()
	for o in battle.units_root.get_children():
		if not o is Unit or o == _a or o == _b or o == _car or o == _e.unit or o == _nine:
			continue
		var pos: Vector3 = o.global_position
		if absf(pos.x - _xf.origin.x) > 12.0 or absf(pos.z - _xf.origin.z) > 12.0:
			continue
		if o.dead:
			if _on_set(_xf, pos, 0.55):
				o.visible = false
				_gone.append(o)
			continue
		if o is Barrel or o is ArmoredCar or not _on_set(_xf, pos, 0.75):
			continue
		var out := (pos - _xf.origin) * Vector3(1, 0, 1)
		out = out.normalized() if out.length() > 0.2 else _xf.basis.x
		for i in 24:
			var q := _xf.origin + out.rotated(Vector3.UP, (i % 8 - 3.5) * 0.3) * (3.2 + 0.35 * i)
			q.y = pos.y
			if level.is_open(q) and not _on_set(_xf, q, 0.8):
				o.global_position = q
				o._tick_from = q
				o.face_now(_xf.origin - q)
				break


## No glowing supplies in the picture.
func _clear_items() -> void:
	for o in battle.units_root.get_children():
		if o is Pickup and o.visible:
			o.visible = false
			_gone.append(o)


func _process(delta: float) -> void:
	if not playing:
		return
	if not is_instance_valid(_a) or (_b == null and not is_instance_valid(_car)) or (_car == null and not is_instance_valid(_b)):
		_end(true)
		return
	var real := minf(delta / maxf(Engine.time_scale, 0.001), 1.0 / 15.0)
	_real += real
	if _wants_out() or _real > 16.0:
		_end(true)
		return
	var step := real * _pace(clock)
	if _hold > 0.0:                                # the picture stands still for a moment
		_hold -= real
		step = real * 0.02
	_frame(step, real)
	if clock >= float(_meta.length) - 0.001:
		_end(false)


## How fast time runs at `t` (the take's own slow motion).
func _pace(t: float) -> float:
	var k: Array = _meta.speed
	var i := 0
	while i + 3 < k.size() and float(k[i + 2]) <= t:
		i += 2
	if i + 3 >= k.size():
		return float(k[k.size() - 1])
	return lerpf(k[i + 1], k[i + 3], clampf((t - float(k[i])) / maxf(float(k[i + 2]) - float(k[i]), 0.001), 0.0, 1.0))


## Moves everything on by `step` seconds of the take.
func _frame(step: float, real: float) -> void:
	clock = minf(clock + step, float(_meta.length))
	Engine.time_scale = clampf(step / real, 0.02, 1.5) if real > 0.0 else 1.0
	_a.anim.seek(clock, true)
	if _b:
		_b.anim.seek(clock, true)
	_dog_moves(step)
	var evs: Array = _meta.events
	while _next_event < evs.size() and float(evs[_next_event][0]) <= clock:
		_next_event += 1
		_event(evs[_next_event - 1])
	while not _costs.is_empty() and float(_costs[0][0]) <= clock:
		_pay(_costs.pop_front())
	_faces()
	if _trail_until >= 0.0 and clock > _trail_until:
		_trail_until = -1.0
		_a._set_trail(false)
	if _jet_until >= 0.0 and clock > _jet_until:
		_jet_until = -1.0
		_jet.on = false
	_props(step)
	_camera(real)


## Who shows what on the face.
func _faces() -> void:
	var list: Array = _meta.faces
	while _next_face < list.size() and float(list[_next_face][0]) <= clock:
		var f: Array = list[_next_face]
		_next_face += 1
		var u := _a if f[1] == "a" else _b
		if u:
			FaceLife.hold(u, f[2])
			_mood_until[f[1]] = float(f[0]) + float(f[3])
	for who in _mood_until.keys():
		if clock > float(_mood_until[who]):
			_mood_until.erase(who)
			var u := _a if who == "a" else _b
			if u:
				FaceLife.hold(u, "calm")


func _camera(real: float) -> void:
	var i := maxi(_shot, 0)
	while i + 1 < _shots.size() and clock >= float((_shots[i + 1].keys as Array)[0]):
		i += 1
	if i != _shot:
		_shot = i
		_cut()
	var s: Dictionary = _shots[i]
	var k: Array = s.keys
	var n := k.size() / 8
	var j := 0
	while j + 2 < n and float(k[(j + 1) * 8]) <= clock:
		j += 1
	var u := clampf((clock - float(k[j * 8])) / maxf(float(k[(j + 1) * 8]) - float(k[j * 8]), 0.001), 0.0, 1.0)
	var v := PackedFloat32Array()
	v.resize(7)
	for c in 7:
		var p1 := float(k[j * 8 + 1 + c])
		var p2 := float(k[(j + 1) * 8 + 1 + c])
		var p0 := float(k[(j - 1) * 8 + 1 + c]) if j > 0 else 2.0 * p1 - p2
		var p3 := float(k[(j + 2) * 8 + 1 + c]) if j + 2 < n else 2.0 * p2 - p1
		v[c] = cubic_interpolate(p1, p2, p0, p3, u)
	var look := Vector3(v[3], v[4], v[5])
	var at := _placed(Vector3(v[0], v[1], v[2]), look, s.way)
	var wl := _xf * look
	var wa := _xf * at
	if s.tight:                                    # in front of whatever is in the way
		var r := PhysicsRayQueryParameters3D.create(wl, wa, 1, [_a.get_rid(), (_b if _b else _car).get_rid()])
		var hit := get_world_3d().direct_space_state.intersect_ray(r)
		if not hit.is_empty():
			var d := wl.distance_to(hit.position)
			wa = wl + (wa - wl).normalized() * maxf(d - 0.35, 0.5)
	# the hand that holds it, and the blows it feels
	_shake = maxf(0.0, _shake - real * 1.9)
	var amp := 0.009 * float(s.hand) + 0.06 * _shake * _shake
	var rate := 1.0 if _shake < 0.05 else 9.0
	var q := _real * rate
	wa += Vector3(_noise.get_noise_2d(q * 2.0, 3.0), _noise.get_noise_2d(q * 2.0, 40.0), _noise.get_noise_2d(q * 2.0, 90.0)) * amp * 2.0
	wl += Vector3(_noise.get_noise_2d(q * 2.3, 130.0), _noise.get_noise_2d(q * 2.3, 170.0), _noise.get_noise_2d(q * 2.3, 210.0)) * amp * 2.6
	cam.fov = v[6]
	cam.global_position = wa
	if wa.distance_squared_to(wl) > 0.0004:
		cam.look_at(wl, Vector3.UP if absf((wl - wa).normalized().y) < 0.98 else Vector3.FORWARD)
	_light(wa, wl, s, real)


## A soft lamp on the camera's side of the faces and a cooler one behind them, so that night does not swallow the two; and
## what is sharp.
func _light(at: Vector3, look: Vector3, s: Dictionary, real: float) -> void:
	var focus := _head(_a) if s.focus == "a" else (_head(_b) if s.focus == "b" and _b else look)
	var back := (at - focus) * Vector3(1, 0, 1)
	back = back.normalized() if back.length() > 0.05 else Vector3.BACK
	var side := back.cross(Vector3.UP)
	_key.global_position = focus + back * 1.9 + side * 1.5 + Vector3(0, 1.1, 0)
	_rim.global_position = focus - back * 2.0 - side * 1.2 + Vector3(0, 1.5, 0)
	_key.light_energy = 1.15
	_rim.light_energy = 1.3
	if cam.attributes == null:
		return
	var d := at.distance_to(focus)
	var f := lerpf(float(cam.get_meta(&"focus", d)), d, 1.0 - exp(-7.0 * real)) if real > 0.0 else d
	cam.set_meta(&"focus", f)
	var both: bool = s.focus == ""
	_dof.dof_blur_far_enabled = true
	_dof.dof_blur_far_distance = f + (1.6 if both else 0.7) + f * 0.12
	_dof.dof_blur_near_enabled = f > 1.4
	_dof.dof_blur_near_distance = maxf(f - (1.6 if both else 0.9), 0.35)
	_dof.dof_blur_amount = 0.045 * float(s.blur)


## A new shot: whoever stands between the camera and the two, or right before the lens, is out of it.
func _cut() -> void:
	_show_hidden()
	cam.remove_meta(&"focus")
	var s: Dictionary = _shots[_shot]
	var k: Array = s.keys
	var n := k.size() / 8
	var lines: Array = []
	for i in [0, n / 4, n / 2, 3 * n / 4, n - 1]:
		var look := Vector3(k[i * 8 + 4], k[i * 8 + 5], k[i * 8 + 6])
		lines.append([_xf * _placed(Vector3(k[i * 8 + 1], k[i * 8 + 2], k[i * 8 + 3]), look, s.way), _xf * look])
	for o in battle.units_root.get_children():
		if not o is Unit or o == _a or o == _b or o == _car or not o.visible:
			continue
		var c: Vector3 = o.global_position + Vector3(0, 1.0, 0)
		if c.distance_squared_to(_xf.origin) > 400.0:
			continue
		var r: float = 1.0 + o.radius
		for l in lines:
			var a: Vector3 = l[0]
			var ab: Vector3 = (l[1] as Vector3) - a
			var t := clampf((c - a).dot(ab) / maxf(ab.length_squared(), 0.01), 0.0, 1.0)
			if c.distance_to(a) < r + 0.9 or (t < 0.93 and ((a + ab * t - c) * Vector3(1, 0.4, 1)).length() < r):
				o.visible = false
				_hidden.append(o)
				break


func _show_hidden() -> void:
	for o in _hidden:
		if is_instance_valid(o):
			o.visible = true
	_hidden.clear()


# --- what is felt and heard -------------------------------------------------------------------------------------------------------

## One moment of the take: [time, kind, x, y, z, dx, dy, dz, power, seconds the picture stands still].
func _event(e: Array) -> void:
	var at := _xf * Vector3(e[2], e[3], e[4])
	var dir := _xf.basis * Vector3(e[5], e[6], e[7])
	var k: float = e[8]
	var fs: Dictionary = _a._fs
	_hold = maxf(_hold, float(e[9]))
	if float(e[9]) >= 0.08:                        # the blow it is all about: for a moment there is nothing else to hear
		Sfx.duck(-22.0, 0.7, 1.4, 0.04, 1.0)
		Sfx.slow_motion(0.25, 1.1)
		Game.rumble(0.7, 1.0, 0.35)
		Fx.flash_light(at, Color(1.0, 0.86, 0.7), 2.2, 4.0, 0.12)
	match String(e[1]):
		"step":
			Sfx.footstep(_a, false, true, 1.0)
		"swing_a":
			Sfx.event(String(fs.swing) + ("_heavy" if k >= 0.95 else ""), at, 1.0, 1.0, true)
			# only a thin line behind the tip: this close to the camera a wide ribbon stands there like a pale sheet
			_a._set_trail(true, Color(1.0, 0.62, 0.3), 0.4, 0.9, 0.1)
			_trail_until = clock + 0.3
		"swing_b":
			Sfx.event(String(SoundEvents.WEAPONS.get(_b.weapon if _b is Enemy else "", {"swing": "swing_blade"}).swing) + "_heavy", at, 1.0, 0.9, true)
		"effort_a", "shout_a":
			Sfx.event("effort_" + String(fs.voice), at, 3.0 if e[1] == "shout_a" else 0.0, float(fs.pitch), true)
		"gasp_b":
			_voice(_b, "pain", at, -4.0)
		"pain_b":
			_voice(_b, "pain", at, 3.0)
		"effort_b":
			_voice(_b, "effort", at, 1.0)
		"shout_b":
			_voice(_b, "effort", at, 4.0)
		"ko_b":
			_voice(_b, "death", at, 4.0)
		"clash":
			Fx.hit_spark(at, Color(1.0, 0.86, 0.55), false, dir)   # (never the big one: its ring would fill a close-up)
			Fx.flash_light(at, Color(1.0, 0.78, 0.45), 3.0 * k, 4.5, 0.16)
			Sfx.event("parry", at, 4.0, 0.95, true)
			_jolt(0.45 * k)
		"scrape":
			Fx.hit_spark(at, Color(1.0, 0.86, 0.55), false, dir)
			Sfx.event("hit_armor", at, -4.0, 1.25, true)
		"cut", "stab", "scissor":
			_wound(at, dir, k)
			Sfx.event("hit_blade_heavy", at, 3.0, 0.95, true)
			if e[1] == "scissor":
				Fx.hit_spark(at, Color(1.0, 0.95, 0.85), false, dir)   # (the big one's ring would hide the face)
				Sfx.event("parry", at, 0.0, 1.3, true)
			_jolt(0.4 * k)
		"pull":
			if Gore.level() > 0:
				Gore.burst(at, dir, 0.55 * k)
				Sfx.event("flesh_hit", at, 2.0, 0.9, true)
			else:
				Sfx.event("cloth", at, 0.0, 1.0, true)
		"flick":
			Gore.splat(at + dir * 0.8, 0.35 * k)
			Sfx.event(String(fs.swing), at, -2.0, 1.2, true)
		"bash", "butt":
			Fx.hit_spark(at, Color(1.0, 0.9, 0.75), false, dir)
			Sfx.event("hit_blunt_heavy", at, 2.0, 0.95, true)
			_jolt(0.45 * k)
		"grab":
			Sfx.event("cloth", at, 3.0, 0.9, true)
			Sfx.event("hit_blunt", at, 0.0, 0.85, true)
			_jolt(0.35 * k)
		"smash":
			_wound(at, dir, 0.8 * k)
			Fx.hit_spark(at, Color(1.0, 0.85, 0.6), false, dir)
			Sfx.event("hit_blunt_heavy", at, 4.0, 0.85, true)
			Sfx.event("hit_finisher", at, 3.0, 0.9, true)
			_jolt(0.8 * k)
		"slam":
			_slam(at, k)
		"shot":
			_shot_fired(at, dir, k)
		"cock":
			Sfx.event("revolver_cock", at, 2.0, 1.0, true)
		"kneel":
			Sfx.event("bodyfall_gear", at, 0.0, 0.95, true)
			Fx.dust(at, 0.7 * k)
			_jolt(0.15 * k)
		"plant":
			Sfx.event("hit_blunt", at, -2.0, 1.1, true)
			Fx.dust(Vector3(at.x, _lift, at.z), 0.5)
		"slide":
			Sfx.event("cloth", at, 1.0, 1.0, true)
			Fx.dust(at, 0.9)
		"land":
			Sfx.event("land", at, 2.0, 1.0, true)
			Fx.dust(at, 0.8 * k)
			_jolt(0.18 * k)
		"fall", "thud":
			_ground_hit(at, k)
			if e[1] == "thud" and _b:
				Gore.pool(_body(_b), 0.75 * k, 3.5)
		"clang":
			Sfx.play("clang", at, -5.0, 1.05, 0.05)
			Fx.hit_spark(Vector3(at.x, _lift + 0.05, at.z), Color(1.0, 0.8, 0.5), false, Vector3.UP)
		"stick":
			Sfx.event("hit_blade", at, 2.0, 0.8, true)
			Sfx.play("clang", at, -6.0, 1.3, 0.03)
			Fx.dust(Vector3(at.x, _lift, at.z), 0.6)
		"bolt":
			_bolt()
		"roof":
			Sfx.event("step_metal", at, 5.0, 0.8, true)
			Sfx.play("clang", at, -13.0, 0.55, 0.05)
			_jolt(0.12 * k)
		"hatch":
			Fx.hit_spark(at, Color(1.0, 0.85, 0.55), true, Vector3.UP)
			Fx.flash_light(at + Vector3(0, 0.4, 0), Color(1.0, 0.75, 0.4), 3.0, 4.0, 0.15)
			Sfx.event("hit_armor", at, 5.0, 0.7, true)
			Sfx.event("guard_break", at, 2.0, 0.8, true)
			_jolt(0.6 * k)
		"open":
			_open_hatch()
		"take":
			_take_charge("hand_R" if float(e[5]) < -0.5 else "hand_L")
		"throw":
			_throw_charge(at)
		"boom":
			_boom()
		"swing_s":                                 # what is in the other hand: a shield, a rifle's butt, a padded sleeve
			var s := String(_other(fs)[0])
			if s != "":
				Sfx.event(s + ("_heavy" if k >= 0.95 else ""), at, 1.0, 1.0, true)
		"shield":                                  # a heavy blow stops at the shield
			Fx.hit_spark(at, Color(1.0, 0.86, 0.55), false, dir)
			Fx.flash_light(at, Color(1.0, 0.78, 0.45), 2.6 * k, 4.5, 0.16)
			Sfx.event("perfect_block", at, 1.0, 0.95, true)
			_jolt(0.5 * k)
		"ram":                                     # ... and what the shield does then
			Fx.hit_spark(at, Color(1.0, 0.92, 0.8), false, dir)
			Sfx.event("hit_bash_heavy", at, 4.0, 0.95, true)
			if Gore.level() > 0:
				Gore.burst(at, dir, 0.4 * k)
			_jolt(0.6 * k)
		"gate":
			_wound(at, dir, 0.9 * k)
			Sfx.event("hit_bash_heavy", at, 4.0, 0.85, true)
			Sfx.event("shield_plant", at, 4.0, 0.9, true)
			Fx.dust(Vector3(at.x, _lift, at.z), 0.6)
			_jolt(0.85 * k)
		"chop":
			_wound(at, dir, k)
			Sfx.event(String(fs.hit) + "_heavy", at, 3.0, 0.95, true)
			_jolt(0.5 * k)
		"hook":                                    # a beard of steel, or a bayonet, catches something
			Fx.hit_spark(at, Color(1.0, 0.86, 0.55), false, dir)
			Sfx.event("hit_armor", at, -1.0, 1.15, true)
			Sfx.event("cloth", at, 2.0, 0.9, true)
			_jolt(0.25 * k)
		"shove":
			Sfx.event("cloth", at, 3.0, 0.9, true)
			Sfx.event("hit_blunt", at, 0.0, 0.85, true)
			_jolt(0.3 * k)
		"rack":                                    # the rifle's bolt: the empty case flies
			Sfx.event("bolt_cycle", at, 4.0, 1.0, true)
			Fx.casing(at, dir)
			Sfx.later(0.5, "casing", Vector3(at.x, _lift + 0.05, at.z), 0.0, 1.0, true)
		"jet":
			_open_hose(k)
		"splash":
			Fx.splash(at, dir, k)
			Sfx.event("water_burst", at, 1.0, 1.05, true)
			_soak()
			_jolt(0.35 * k)
		"cord":                                    # a stick grenade: the cord is out
			Sfx.event("grenade_fuse", at, 5.0, 1.0, true)
		"drop":
			Sfx.play("clang", at, -8.0, 0.8, 0.05)
			Sfx.event("grenade_bounce", at, 3.0, 0.85, true)
		"wrap":                                    # the chain goes round something
			Fx.hit_spark(at, Color(1.0, 0.86, 0.6), false, dir)
			Sfx.event("hit_chain", at, 4.0, 1.0, true)
			Sfx.event("chain_handle", at, 3.0, 1.1, true)
			_jolt(0.3 * k)
		"yank":                                    # ... and is hauled in
			Sfx.event("chain_handle", at, 6.0, 0.8, true)
			Sfx.event("swing_chain_heavy", at, 0.0, 0.9, true)
			_jolt(0.4 * k)
		"lash":
			_wound(at, dir, k)
			Sfx.event("hit_chain_heavy", at, 5.0, 0.95, true)
			_jolt(0.6 * k)
		"bark":
			Sfx.event("nine_bark", at, 4.0, 1.0, true)
		"growl":
			Sfx.event("nine_growl", at, 3.0, 1.0, true)
		"bite":
			if Gore.level() > 0:
				Gore.burst(at, dir, 0.45 * k)
			Sfx.event("hit_bite", at, 2.0, 1.0, true)
			Sfx.event("nine_growl", at, 3.0, 1.0, true)
			_jolt(0.3 * k)


## The sounds of the thing they strike with besides their main weapon: [swing, hit].
static func _other(fs: Dictionary) -> Array:
	for v in (fs.get("with", {}) as Dictionary).values():
		return v
	return [fs.swing, fs.hit]


func _jolt(a: float) -> void:
	_shake = maxf(_shake, a)
	if a > 0.3:
		Game.rumble(a * 0.6, a, 0.15)


## The voices: the bosses have their own.
func _voice(u: Unit, what: String, at: Vector3, vol: float) -> void:
	if u == null:
		return
	var v := String(VOICES.get(u.model_name, "")) if u is Boss else ""
	if v != "":
		Sfx.event({"pain": "hurt_", "effort": "effort_", "death": "ko_"}[what] + v, at, vol, 1.0, true)
	elif what == "effort":
		Sfx.event("effort_male", at, vol, 0.95, true)
	else:
		Sfx.event(what, at, vol + 3.0, 0.95, true)


func _wound(at: Vector3, dir: Vector3, k: float) -> void:
	if k >= 0.9:
		Sfx.event("hit_finisher", at, 3.0, 1.0, true)
	if Gore.level() == 0 or not Gore.bleeds(_b):
		Fx.hit_spark(at, Color(1.0, 0.9, 0.75), false, dir)
		return
	Gore.burst(at, dir, 1.15 * k)
	Sfx.event("flesh_heavy", at, 3.0, 1.0, true)
	Gore.stain(_b, 0.13 * k)
	Gore.stain(_a, 0.05 * k)
	if Gore.level() >= 2 and k >= 0.9 and _b.skeleton:
		var b := _b.skeleton.find_bone("chest")
		if b >= 0:
			var w := BoneAttachment3D.new()
			w.bone_idx = b
			_b.skeleton.add_child(w)
			Gore.spurt(w, dir, 1.1, 0.7 * k)
			w.create_tween().tween_callback(w.queue_free).set_delay(4.0)
		Sfx.event("blood_spurt", at, 1.0, 1.0, true)


func _ground_hit(at: Vector3, k: float) -> void:
	Sfx.event("bodyfall_gear", at, 4.0, 0.9, true)
	Fx.dust(Vector3(at.x, _lift if playing else at.y, at.z), minf(0.8 * k, 1.2))   # (more would throw stones at the lens)
	if playing:
		_jolt(0.3 * k)


## The hammer goes through him into the ground.
func _slam(at: Vector3, k: float) -> void:
	var g := Vector3(at.x, _lift, at.z)
	Fx.shockwave(g, 5.5 * k, Color(1.0, 0.7, 0.42), 0.5)
	Fx.dust(g, 1.1 * k)                  # (a bigger cloud would hide the two of them)
	Fx._debris(g, 1.2 * k, Color(0.5, 0.48, 0.45))
	Fx.hit_spark(at, Color(1.0, 0.85, 0.6), true, Vector3.UP)
	Sfx.event("hit_blunt_heavy", at, 4.0, 0.8, true)
	Sfx.event("ground_slam", g, 4.0, 0.95, true)
	Sfx.event("debris", g, 2.0, 1.0, true)
	if k > 0.9:
		Sfx.event("shockwave", g, 0.0, 0.9, true)
	if Gore.level() > 0:
		Gore.burst(at, Vector3.UP, 0.9 * k)
		Gore.stain(_b, 0.22 * k)
		Gore.pool(g, 0.8 * k, 4.0)
		Sfx.event("flesh_crunch", at, 3.0, 0.95, true)
	_crack(g, 3.4 * k)
	_jolt(1.0 * k)


func _shot_fired(at: Vector3, dir: Vector3, k: float) -> void:
	var muzzle := _a._muzzle()
	Fx.muzzle_flash(muzzle, (at - muzzle).normalized())
	Sfx.event(GUNS.get(_a.model_name, "revolver"), muzzle, 4.0, 1.0, true)
	if muzzle.distance_to(at) > 3.0:
		Fx.shot_line(muzzle, at)
	if k > 0.05:
		_wound(at, dir, k)
	else:                                          # the lock of the hatch
		Fx.hit_spark(at, Color(1.0, 0.85, 0.55), true, Vector3.UP)
		Sfx.event("hit_armor", at, 2.0, 1.2, true)
	_jolt(0.35)


# --- things ------------------------------------------------------------------------------------------------------------------------

## Water from the nozzle in his hand for `secs` seconds of the take, wherever it points; it breaks on the victim.
func _open_hose(secs: float) -> void:
	if not is_instance_valid(_jet):
		_jet = WaterJet.create(self, _nozzle)
		_jet.against = _in_the_way
	_jet.on = true
	_jet_until = clock + secs


func _nozzle() -> Array:
	var sk := _a.skeleton if is_instance_valid(_a) else null
	var m := sk.find_bone("muzzle") if sk else -1
	var w := sk.find_bone("weapon_L") if sk else -1
	if m < 0 or w < 0:
		return [_xf * Vector3(0, 1.2, -1.0), _xf.basis.z]
	var at := (sk.global_transform * sk.get_bone_global_pose(m)).origin
	return [at, (at - (sk.global_transform * sk.get_bone_global_pose(w)).origin).normalized()]


## Where water on its way from `a` to `b` meets the victim's body, or INF.
func _in_the_way(a: Vector3, b: Vector3) -> Vector3:
	if not is_instance_valid(_b) or _b.skeleton == null:
		return Vector3.INF
	var sk := _b.skeleton
	var q := Geometry3D.get_closest_points_between_segments(a, b,
			(sk.global_transform * sk.get_bone_global_pose(sk.find_bone("hips"))).origin,
			(sk.global_transform * sk.get_bone_global_pose(sk.find_bone("head"))).origin)
	if q[0].distance_to(q[1]) > 0.25:
		return Vector3.INF
	_soak()
	return q[0]


func _soak() -> void:
	if _b and not _b.has_meta(&"soaked"):
		_b.set_meta(&"soaked", true)
		CharShading.set_soaked(_b.meshes, 1.0)


## The hatch's lid flies off; below it is dark.
func _open_hatch() -> void:
	Sfx.play("clang", _xf * HATCH, 3.0, 0.7, 0.03)
	var hole := MeshInstance3D.new()
	var disc := CylinderMesh.new()
	disc.top_radius = HATCH_R
	disc.bottom_radius = HATCH_R
	disc.height = 0.012
	hole.mesh = disc
	var dark := StandardMaterial3D.new()
	dark.albedo_color = Color(0.008, 0.008, 0.008)
	dark.roughness = 1.0
	dark.metallic_specular = 0.0
	hole.material_override = dark
	hole.position = HATCH + Vector3(0, 0.075, 0)
	hole.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_car.model.add_child(hole)
	_lid = Node3D.new()
	var steel := StandardMaterial3D.new()
	steel.albedo_color = Color(0.2, 0.23, 0.18)
	steel.metallic = 0.6
	steel.roughness = 0.55
	for part in [[HATCH_R + 0.03, 0.07, 0.0], [HATCH_R * 0.62, 0.05, 0.05]]:
		var m := MeshInstance3D.new()
		var c := CylinderMesh.new()
		c.top_radius = part[0]
		c.bottom_radius = part[0]
		c.height = part[1]
		m.mesh = c
		m.position.y = part[2]
		m.material_override = steel
		_lid.add_child(m)
	add_child(_lid)
	_lid.global_transform = _xf * Transform3D(Basis.IDENTITY, HATCH + Vector3(0, 0.08, 0))
	_lid_v = _xf.basis * Vector3(-2.6, 6.2, 1.9)


func _take_charge(from: String) -> void:
	if _a.skeleton == null:
		return
	var b := _a.skeleton.find_bone(from)
	if b < 0:
		return
	var hand := BoneAttachment3D.new()
	hand.bone_idx = b
	_a.skeleton.add_child(hand)
	_charge = Node3D.new()
	hand.add_child(_charge)
	_charge.position = Vector3(0, -0.09, 0.02)
	for i in 3:
		_charge.add_child(_stick(0.03, 0.26, Color(0.4, 0.07, 0.05), Vector3((i - 1) * 0.062, 0, 0)))
	_charge.add_child(_stick(0.08, 0.05, Color(0.3, 0.25, 0.2), Vector3(0, 0.03, 0)))
	Sfx.event("cloth", hand.global_position, 1.0, 1.1, true)
	Sfx.play("fuse_hiss", hand.global_position, -2.0, 1.0, 0.0)


static func _stick(r: float, h: float, color: Color, at: Vector3) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var c := CylinderMesh.new()
	c.top_radius = r
	c.bottom_radius = r
	c.height = h
	c.radial_segments = 10
	m.mesh = c
	var s := StandardMaterial3D.new()
	s.albedo_color = color
	s.roughness = 0.85
	m.material_override = s
	m.position = at
	return m


func _throw_charge(at: Vector3) -> void:
	if not is_instance_valid(_charge):
		return
	var hand := _charge.get_parent()
	_charge.reparent(self)
	hand.queue_free()
	_charge.global_position = at
	var goal := _xf * (HATCH - Vector3(0, 0.3, 0))
	var t := 0.32
	_charge_v = (goal - at) / t + Vector3(0, 0.5 * 9.8 * t, 0)
	Sfx.event("swing_blade", at, -4.0, 1.2, true)


func _props(step: float) -> void:
	if is_instance_valid(_lid):
		_lid_v.y -= 9.8 * step
		_lid.global_position += _lid_v * step
		_lid.rotate_object_local(Vector3(0.7, 0.1, 0.7).normalized(), 9.0 * step)
		if _lid.global_position.y < 0.05 and _lid_v.y < 0.0:
			if _lid_v.length() > 1.5:
				Sfx.play("clang", _lid.global_position, -4.0, 0.9, 0.05)
			_lid_v = Vector3(_lid_v.x * 0.35, -_lid_v.y * 0.25, _lid_v.z * 0.35) if _lid_v.y < -1.0 else Vector3.ZERO
			_lid.global_position.y = 0.05
			if _lid_v == Vector3.ZERO:
				_lid.global_basis = Basis(Vector3.UP, _lid.rotation.y)
				_lid = null                    # stays where it lies until the battle is over
	if is_instance_valid(_charge) and _charge.get_parent() == self:
		_charge_v.y -= 9.8 * step
		_charge.global_position += _charge_v * step
		_charge.rotate_object_local(Vector3.RIGHT, 14.0 * step)
		if _charge_v.y < 0.0 and _charge.global_position.y < (_xf * HATCH).y - 0.1:
			_charge.queue_free()
			_charge = null


func _boom() -> void:
	if _blown or not is_instance_valid(_car):
		return
	_blown = true
	if is_instance_valid(_charge):
		_charge.queue_free()
		_charge = null
	Sfx.duck(-22.0, 0.5, 1.6, 0.03, 0.6)
	_car.puppet = false
	_lay_down(_e, true)
	if playing:
		_clear_items()
	Fx.flash_light(_xf * Vector3(0, 2.6, -1.4), Color(1.0, 0.62, 0.28), 9.0, 20.0, 1.2)
	Fx.explosion(_xf * Vector3(-0.5, 2.6, -1.4), 1.3)
	if Gore.level() >= 2:
		Dismember.crew_apart(_xf * Vector3(-0.5, 2.7, -1.4), 2)
	_jolt(1.1)
	Game.rumble(1.0, 1.0, 0.6)


## Cracks in the ground under the hammer: a decal that stays for a while.
func _crack(at: Vector3, size: float) -> void:
	crack(battle, at, size, 25.0)


## The same for anybody whose blow splits the stones (Skarn's anchor).
static func crack(parent: Node, at: Vector3, size: float, secs: float) -> void:
	var d := Decal.new()
	d.texture_albedo = _cracks()
	d.size = Vector3(size, 1.2, size)
	d.cull_mask = Gore.DECAL_MASK
	d.modulate = Color(1, 1, 1, 0.9)
	d.upper_fade = 0.1
	d.lower_fade = 0.1
	parent.add_child(d)
	d.global_position = at
	d.rotation.y = randf() * TAU
	var t := d.create_tween()
	t.tween_interval(secs)
	t.tween_property(d, "modulate:a", 0.0, 4.0)
	t.tween_callback(d.queue_free)


## Jagged lines that run out from a point and fork, drawn once.
static func _cracks() -> Texture2D:
	if _crack_tex:
		return _crack_tex
	const N := 256
	var img := Image.create(N, N, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.03, 0.028, 0.026, 0.0))
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var todo: Array = []                           # [x, y, angle, width, length left]
	for i in 11:
		todo.append([N * 0.5, N * 0.5, TAU * (i + rng.randf_range(-0.3, 0.3)) / 11.0, rng.randf_range(2.2, 3.6), rng.randf_range(0.26, 0.48) * N])
	while not todo.is_empty():
		var c: Array = todo.pop_back()
		var p := Vector2(c[0], c[1])
		var a: float = c[2]
		var w: float = c[3]
		var left: float = c[4]
		var whole := left
		var kink := 0.0
		while left > 0.0:
			if kink <= 0.0:
				kink = rng.randf_range(5.0, 13.0)
				a += rng.randf_range(-0.55, 0.55)
				if rng.randf() < 0.3 and w > 1.0 and left > 14.0:
					todo.append([p.x, p.y, a + rng.randf_range(0.5, 1.0) * (1.0 if rng.randf() < 0.5 else -1.0), w * 0.6, left * 0.55])
			p += Vector2.from_angle(a)
			left -= 1.0
			kink -= 1.0
			var r := w * (0.25 + 0.75 * left / whole) * 0.5 + 0.35
			for x in range(floori(p.x - r - 1.0), ceili(p.x + r + 1.0) + 1):
				for y in range(floori(p.y - r - 1.0), ceili(p.y + r + 1.0) + 1):
					if x >= 0 and y >= 0 and x < N and y < N:
						var v := clampf(r + 0.6 - Vector2(x, y).distance_to(p), 0.0, 1.0)
						if v > img.get_pixel(x, y).a:
							img.set_pixel(x, y, Color(0.03, 0.028, 0.026, v))
	img.generate_mipmaps()
	_crack_tex = ImageTexture.create_from_image(img)
	return _crack_tex


static func _head(u: Unit) -> Vector3:
	if u == null or not is_instance_valid(u):
		return Vector3.ZERO
	if u.skeleton:
		var b := u.skeleton.find_bone("head")
		if b >= 0:
			return u.skeleton.global_transform * (u.skeleton.get_bone_global_pose(b) * Vector3(0, 0.08, 0.05))
	return u.global_position + Vector3(0, 1.6, 0)


## Where somebody's body lies: the ground under the chest.
func _body(u: Unit) -> Vector3:
	if u.skeleton:
		var b := u.skeleton.find_bone("chest")
		if b >= 0:
			var q := u.skeleton.global_transform * u.skeleton.get_bone_global_pose(b).origin
			return Vector3(q.x, Level.step_lift(q), q.z)
	return u.global_position


# --- the end ------------------------------------------------------------------------------------------------------------------------

## Whether the player wants to skip. The keys that only skip do it at once; those that also strike (the mouse button, a
## tap) ask for a second press, so that nobody loses the film to the click that won it.
func _wants_out() -> bool:
	if _real < SKIP_LOCK or not Input.is_action_just_pressed("skip"):
		return false
	if _skip_asked or not (Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) or UiKit.device == "touch"
			or Input.is_action_pressed("attack") or Input.is_action_pressed("charge")):
		return true
	_skip_asked = true
	battle.hud.skip_hint(1.6)
	get_tree().create_timer(1.6, true, false, true).timeout.connect(func(): _skip_asked = false)
	return false


## Whether a boss's film has just ended (the victory needs no slow motion of its own then).
func just_shown() -> bool:
	return Game.clock() - last_boss < 1.0


## Ends a running film at once (another cut-scene needs the screen).
func cut_short() -> void:
	if playing:
		_end(true)


## Everything goes back to the game: time, camera, HUD, the hero on their feet where the take leaves them; and the victim
## is dead. `skipped`: whatever the film had not come to yet happens now.
func _end(skipped: bool) -> void:
	if not playing:
		return
	playing = false
	Game.set_film(false)
	_show_hidden()
	for o in _gone:
		if is_instance_valid(o):
			o.visible = true
	_gone.clear()
	cam.attributes = null
	_key.visible = false
	_rim.visible = false
	var last := float(_meta.length)
	if is_instance_valid(_horse):
		_bolt()
	if is_instance_valid(_charge):
		_charge.queue_free()
		_charge = null
	if is_instance_valid(_jet):                # what is in the air comes down, then it is gone
		_jet.on = false
		_jet_until = -1.0
		_jet.create_tween().tween_callback(_jet.queue_free).set_delay(1.2)
		_jet = null
	_dismiss_dog()
	if _car and not _blown and is_instance_valid(_car):
		_boom()
	if is_instance_valid(_b) and not _b.dead:
		_b.anim.seek(last, true)
		_b.anim.speed_scale = 1.0
		_b.anim.pause()
		# the node goes under the body, so that everything that looks for the dead finds them where they lie
		var lies: Array = _meta.get("lies", [0.0, 0.0])
		var off := Vector3(lies[0], 0.0, lies[1])
		_b.global_position = Vector3(_xf.origin.x, 0.0, _xf.origin.z) + _xf.basis * off
		_b._tick_from = _b.global_position
		_b.model.position = Vector3(-off.x, _lift, -off.z)
		FaceLife.hold(_b, "")
	var e := _e
	if is_instance_valid(_a):
		_release_hero()
	if _car and is_instance_valid(_car):
		_look_past(_car)
	if is_instance_valid(battle.cam) and battle.cam.cam:
		battle.cam.cam.current = true
	Game.set_cinematic(false)
	if skipped:
		battle.hud.fade_to(1.0, 0.0)
		battle.hud.fade_to(0.0, 0.4)
	if e.rank == 3:
		last_boss = Game.clock()
	# now they are dead
	if is_instance_valid(_b):
		for c in _costs:                           # (who does not watch to the end finds them in the same state)
			_pay(c)
	_costs.clear()
	if is_instance_valid(_b):
		if e.unit != _b and is_instance_valid(e.unit):   # the rider and the horse are two now
			(e.unit as MountedPolice).unhorsed.emit()
			(e.unit as MountedPolice).vanish_now()
		_lay_down({"unit": _b, "h": e.h, "dir": e.dir, "killed": true}, true)
	if e.rank < 3 and is_instance_valid(_b):
		Enemy.spread_fear(_b.global_position, 70.0)
	if not battle.ended:                       # (the victory keeps the black bars)
		battle.hud.letterbox(false, 0.45)
	_e = {}
	_b = null
	_car = null
	_a = null
	_clips.clear()


func _release_hero() -> void:
	var p := _a
	var to: Array = _meta.to
	FaceLife.hold(p, "")
	p._set_trail(false)
	p.puppet = false
	p.global_position = _xf * Vector3(to[0], 0.0, to[1])
	p.position.y = p.ground_y
	p.rotation.y = _xf.basis.get_euler().y + deg_to_rad(to[2])
	p._tick_from = p.global_position
	p._tick_yaw = p.rotation.y
	p.model.transform = Transform3D(Basis.IDENTITY, Vector3(0, Level.step_lift(p.global_position), 0))
	p.anim.speed_scale = 1.0
	p.cur_anim = ""
	p.state = Unit.State.IDLE
	p.state_time = 0.0
	if p.skeleton:
		p.skeleton.reset_bone_poses()          # the film also moved bones that the game's own clips leave alone (fingers, the grip)
	p.play("idle", 0.0)
	p.anim.advance(0.0)
	_rings(true)
	if not p.dead:
		p.invuln = false
		p.safe_t = 1.2
	if is_instance_valid(battle.cam):
		battle.cam.global_position = p.global_position + Vector3(0, battle.cam.height, 0)


## The hero comes down on the far side of the car: from where the game's camera was, they would now stand behind a burning
## wreck. It goes round them to the nearest side with a clear view.
func _look_past(car: Node3D) -> void:
	var rig: CameraRig = battle.cam
	if not is_instance_valid(rig):
		return
	var inv := car.global_transform.affine_inverse()
	var fire := AABB(Vector3(-3.2, -4.0, -5.4), Vector3(6.4, 12.0, 10.8))
	var at := rig.global_position
	var space := rig.get_world_3d().direct_space_state
	var second := NAN                          # free of the wreck, but close to a wall
	for i in 25:
		var y := rig.yaw + deg_to_rad(15.0 * ((i + 1) >> 1) * (1.0 if i & 1 else -1.0))
		var to := at + Vector3(sin(y), 0.0, cos(y)) * rig.distance
		if fire.intersects_segment(inv * at, inv * to) != null:
			continue
		if space.intersect_ray(PhysicsRayQueryParameters3D.create(at, to, 1)).is_empty():
			rig.yaw = y
			return
		if is_nan(second):
			second = y
	if not is_nan(second):
		rig.yaw = second


func _exit_tree() -> void:
	if playing:
		playing = false
		Game.set_film(false)
		Game.set_cinematic(false)
