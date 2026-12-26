class_name Dismember
extends RefCounted
## Dismemberment and gibs ("Blood and gore": Full). In a fight only the Directorate's rank and file lose parts:
## grunts, riflemen, shield troopers, officers, flamethrower troopers, snipers and riot police (never
## dogs, duelists, bosses, the heroes or the rebels), and only near the camera. Bosses and duelists lose
## theirs in the film of the last blow (Finisher.COSTS), and there a head can burst, too (burst_head).
##
## - Severing. A heavy blade blow that kills can take off the head or an arm (now and then a leg): about
##   a third of heavy kills, most finishers (the last blow of the combo or a charge attack, Fury, the
##   blow that fells an officer), a few light ones. What has no edge (the hammer, the shield, the chain, a
##   rifle butt) knocks the head off in its heaviest finishers only; shots, teeth and boots take nothing.
##   The body falls and dies as it would, without the part: its bone is shrunk to nothing on the
##   skeleton, a wound cap rides on the bone it hung from, and a jet of blood pumps from it.
## - The part flies off with the blow (the head in its helmet or cap, an arm with its hand, a leg in its
##   boot; the right arm drops the weapon), spins, bounces and rolls, bleeding, and leaves a splatter
##   where it lands. Parts lie for LIE seconds, then sink like bodies; at most MAX_PIECES lie about.
## - Gibs. An explosion (dynamite, a barrel, a mortar shell, the armoured car or a flamer's tanks going
##   up, Fury's final blast) tears the soldiers near its centre apart: no body, the head, arms, legs and
##   trunk thrown outwards in a burst of blood. Further out it may take a limb.
## A budget per second keeps it special: a Fury sweep severs a few, not the whole crowd.
## The parts and caps come from tools/gen_gore.py (assets/models/gore.glb), cut from every soldier
## model in its rest pose. A piece is a plain mesh moved here (gravity, bounces off the ground and walls
## by ray casts while it flies), not a physics body.

const PATH := "res://assets/models/gore.glb"
const PATH_OWN := "res://assets/models/gore_%s.glb"     # the troop this map has of its own (Uniforms), a boss, the duelist
const NEAR := 40.0              # no gore further than this from the camera
const MAX_PIECES := 40          # parts lying about (Low quality: half); the oldest go first
const LIE := 30.0               # seconds a part lies before it sinks
const SINK := 2.0               # seconds it takes to sink
const GRAVITY := 24.0
## Severing blows per second at most (and how many may come at once), the same for gibs.
const SEVER_RATE := 2.0
const SEVER_BURST := 3.0
const GIB_RATE := 2.0
const GIB_BURST := 4.0
## Where each part is cut off (the bone shrunk on the body) and the bone it is placed on.
const CUT := {"head": "neck", "arm_L": "upperarm_L", "arm_R": "upperarm_R", "leg_L": "thigh_L", "leg_R": "thigh_R"}
const ROOT := {"head": "neck", "arm_L": "upperarm_L", "arm_R": "upperarm_R", "leg_L": "thigh_L", "leg_R": "thigh_R",
		"torso": "hips", "weapon": "weapon", "shield": "shield"}
const GIB_PARTS := ["torso", "head", "arm_L", "arm_R", "leg_L", "leg_R", "weapon", "shield"]
## How a severed part is thrown (by the first three letters of its name): the share of the body's
## knock-back it keeps, its own speed along the blow and its speed upwards (m/s).
const FLING := {"hea": Vector3(0.8, 3.1, 3.8), "arm": Vector3(0.6, 2.6, 2.9), "leg": Vector3(0.25, 1.2, 1.8)}

## How often the heaviest finishers of something blunt knock the head off: by what struck ("with", see
## Combat.melee), or else by the fighter. Whatever is not listed has an edge.
const BLUNT := {"shot": 0.0, "teeth": 0.0, "boot": 0.0, "sleeve": 0.0, "butt": 0.25, "shield": 0.3,
		"tomas": 0.45, "halina": 0.3, "radek": 0.25}

static var _lib := {}           # model -> part -> {"mesh", "xf" (on its bone), "wound" (on the part), "aabb"}
static var _state := 0          # 0 not asked for, 1 loading, 2 ready, -1 not there
static var _own := ""            # whose parts have been asked for on top of these ...
static var _own_state := 2      # ... and how far that is (as _state)
static var _more := {}          # model -> how far the parts of somebody special are (ask_for): 0 loading, 1 there, -1 there are none
static var _shards := {}        # model -> the pieces a head bursts into: [[mesh, direction], ...]; null while they are being made
static var _sever := SEVER_BURST
static var _gib := GIB_BURST
static var _bucket_t := -1.0
static var _field: Field = null
## What happened (read by the tests): eligible deaths, severed parts by name, gibbed soldiers, pieces.
static var stats := {}
## Tests and stills: every eligible death severs this part ("gib": tears the soldier apart), whatever
## the blow and the odds. Empty in the game.
static var force := ""


## Called by Unit._die (Full gore only): severs or gibs `u` if this death calls for it. True if it did.
static func on_death(u: Unit, h: Dictionary, dir: Vector3) -> bool:
	if not _loaded() or not eligible(u) or h.get("water", false):
		return false
	var m: Dictionary = _lib.get(u.model_name, {})
	if m.is_empty() or u.skeleton == null:
		return false
	stats["deaths"] = int(stats.get("deaths", 0)) + 1
	_refill()
	var kind := String(h.get("kind", "light"))
	var src = h.get("source")
	if force != "":
		if force == "gib":
			gib(u, h.get("at", u.global_position - dir), dir)
			return true
		return sever(u, force, dir, 1.0)
	if kind == "blast" and h.has("at"):   # an explosion (Combat.blast)
		return _blast(u, m, h.at, float(h.get("radius", 5.0)), dir)
	var pl := src as Player
	if pl == null or not is_instance_valid(pl) or kind in ["burn", "bullet"]:
		return false
	var an := pl.attack_name
	var last := pl.state == Unit.State.ATTACK and pl._hit_i >= pl.attack_hits.size()
	if an == "musou" and kind == "blast":   # Fury's final blast round the hero
		return _blast(u, m, pl.global_position, 6.2, dir)
	var finisher := last and (an == "musou" or an.begins_with("charge")
			or (not pl.combo_list.is_empty() and an == String(pl.combo_list[-1])))
	if u is Enemy and (u as Enemy).kind == Enemy.Kind.OFFICER:
		finisher = true   # the officer's fall is played in slow motion
	var chance := 0.0
	var part := ""
	var blunt := float(BLUNT.get(h.get("with", ""), BLUNT.get(pl.char_id, -1.0)))
	if blunt >= 0.0:   # only its heaviest blows, and only the head
		if finisher and kind != "light":
			chance = blunt
		part = "head"
	else:
		chance = 0.75 if finisher else (0.33 if kind != "light" else 0.05)
		part = _blade_part(pl.char_id, u, dir)
	if randf() >= chance or _sever < 1.0:
		return false
	_sever -= 1.0
	return sever(u, part, dir, 1.25 if finisher else 1.0)


## Whether this unit may lose parts at all (and is close enough to the camera to be worth it).
static func eligible(u: Unit) -> bool:
	if not u is Enemy or u is Boss or u.crowd or u.model == null or not u.model.visible:
		return false
	var k: int = (u as Enemy).kind
	if k == Enemy.Kind.DOG or k == Enemy.Kind.DUELIST or k == Enemy.Kind.BOSS:
		return false
	var cam := u.get_viewport().get_camera_3d() if u.is_inside_tree() else null
	return cam == null or cam.global_position.distance_to(u.global_position) < NEAR


## The library of parts, loaded in the background the first time it is asked for.
static func _loaded() -> bool:
	if _state == 2:
		if _own_state < 2 and _own_state >= 0 or _own != Uniforms.own_model():
			_ask_for_own()
		return true
	if _state == 0:
		if not ResourceLoader.exists(PATH):
			_state = -1
			return false
		ResourceLoader.load_threaded_request(PATH)
		_state = 1
	if _state == 1:
		var st := ResourceLoader.load_threaded_get_status(PATH)
		if st == ResourceLoader.THREAD_LOAD_LOADED:
			_build_lib(ResourceLoader.load_threaded_get(PATH) as PackedScene)
		elif st != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			_state = -1
	if _state == 2:
		_ask_for_own()
	return _state == 2


## The parts of the troop only this map has: one more file, and the last map's go.
static func _ask_for_own() -> void:
	var want := Uniforms.own_model()
	if want != _own:
		_lib.erase(_own)
		_own = want
		_own_state = 0 if want != "" and ResourceLoader.exists(PATH_OWN % want) else -1
	if _own_state == 0:
		ResourceLoader.load_threaded_request(PATH_OWN % _own)
		_own_state = 1
	elif _own_state == 1:
		var st := ResourceLoader.load_threaded_get_status(PATH_OWN % _own)
		if st == ResourceLoader.THREAD_LOAD_LOADED:
			_build_lib(ResourceLoader.load_threaded_get(PATH_OWN % _own) as PackedScene)
			_own_state = 2
		elif st != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			_own_state = -1


## Loads the parts in the background; to be asked again and again until it says true (Muster does, while the opening flight is on).
static func made_ready() -> bool:
	return Gore.level() < 2 or _loaded() or _state == -1


## Loads the parts now (tools and tests).
static func warm() -> void:
	if _state == 0 or _state == 1:
		_build_lib(load(PATH) as PackedScene)


## Somebody whose parts are not among everybody's has come into the battle (a boss, the duelist): they are loaded in the background,
## for the film of the last blow.
static func ask_for(model: String) -> void:
	if Gore.level() < 2 or _more.has(model) or _lib.has(model):
		return
	if not ResourceLoader.exists(PATH_OWN % model):
		_more[model] = -1
		return
	ResourceLoader.load_threaded_request(PATH_OWN % model)
	_more[model] = 0


## Whether there are parts of `model`; waits for them if they are still on their way.
static func has_parts(model: String) -> bool:
	if not _lib.has(model):
		ask_for(model)
		if _more.get(model, -1) == 0:
			var keep := _state
			_build_lib(ResourceLoader.load_threaded_get(PATH_OWN % model) as PackedScene)
			_state = keep                       # (everybody's own are another matter)
			_more[model] = 1
		elif not _loaded():
			warm()
	return _lib.has(model)


## A new battle: the parts of the last one's bosses are not needed any more.
static func forget() -> void:
	for m in _more:
		if _more[m] == 0:
			ResourceLoader.load_threaded_get(PATH_OWN % m)
		_lib.erase(m)
	_more.clear()
	_shards.clear()


static func _build_lib(ps: PackedScene) -> void:
	_state = -1
	if ps == null:
		return
	var root := ps.instantiate()
	for c in root.find_children("*__*", "MeshInstance3D", true, false):
		var mi := c as MeshInstance3D
		var bits := String(mi.name).split("__")
		if bits.size() != 2:
			continue
		var e := {"mesh": mi.mesh, "xf": mi.transform, "aabb": mi.mesh.get_aabb()}
		for w in mi.get_children():
			if String(w.name).ends_with("__wound"):
				e["wound"] = (w as Node3D).transform
		if not _lib.has(bits[0]):
			_lib[bits[0]] = {}
		_lib[bits[0]][bits[1]] = e
	root.free()
	_state = 2


static func _refill() -> void:
	var now := Game.battle_time
	if _bucket_t < 0.0 or now < _bucket_t:
		_bucket_t = now
	var dt := now - _bucket_t
	_bucket_t = now
	_sever = minf(SEVER_BURST, _sever + dt * SEVER_RATE)
	_gib = minf(GIB_BURST, _gib + dt * GIB_RATE)


## Which part a blade takes: Mara's glaive goes for the neck, Vesna's machetes for the arms; the arm
## or leg on the side the blow came from.
static func _blade_part(char_id: String, u: Unit, dir: Vector3) -> String:
	var head_p := 0.5 if char_id == "mara" else 0.38
	var r := randf()
	if r < head_p:
		return "head"
	var right := u.global_transform.basis * Vector3(-1, 0, 0)   # a model's right is its -X
	var side := "R" if (-dir).dot(right) > 0.0 else "L"
	if randf() < 0.2:
		side = "L" if side == "R" else "R"
	return ("leg_" if r > 0.88 else "arm_") + side


static func _blast(u: Unit, m: Dictionary, at: Vector3, radius: float, dir: Vector3) -> bool:
	var d := Vector2(u.global_position.x - at.x, u.global_position.z - at.z).length()
	if d < maxf(1.6, radius * 0.42) and _gib >= 1.0:
		_gib -= 1.0
		gib(u, at, dir)
		return true
	if d < radius * 0.85 and randf() < 0.4 and _sever >= 1.0:
		_sever -= 1.0
		var parts := ["arm_L", "arm_R", "leg_L", "leg_R", "leg_L", "leg_R", "head"]
		return sever(u, parts.pick_random(), dir, 1.5)
	return false


# --- severing ------------------------------------------------------------------------------------------------

## Takes `part` ("head", "arm_L", "arm_R", "leg_L", "leg_R") off the body of `u` (dead or dying) and
## throws it along `dir`. `filmed`: in a finisher, close to the lens (it bleeds longer, and the weapon is the film's business).
static func sever(u: Unit, part: String, dir: Vector3, power: float = 1.0, filmed := false) -> bool:
	if filmed and not has_parts(u.model_name):
		return false
	var m: Dictionary = _lib.get(u.model_name, {})
	var sk := u.skeleton
	if not m.has(part) or not m.has("stump_" + part) or sk == null or u.has_meta("gore_" + part):
		return false
	var bi := sk.find_bone(CUT[part])
	var pi := sk.get_bone_parent(bi) if bi >= 0 else -1
	if pi < 0:
		return false
	var sk_xf := sk.global_transform
	var piece_xf: Transform3D = sk_xf * sk.get_bone_global_pose(bi) * m[part].xf
	var weapon_xf := Transform3D()
	var wi := sk.find_bone("weapon")
	var drop_weapon := part == "arm_R" and m.has("weapon") and wi >= 0
	var held := true                     # (in a film it may be lying on the ground already: there it stays)
	if drop_weapon:
		weapon_xf = sk_xf * sk.get_bone_global_pose(wi) * m.weapon.xf
		var hand := sk.find_bone("hand_R")
		held = not filmed or hand < 0 or sk.get_bone_global_pose(wi).origin.distance_to(sk.get_bone_global_pose(hand).origin) < 0.35
	if part == "arm_L" and m.has("shield") and not filmed and not u.has_meta("gore_shield"):   # so does the shield with the left one
		_loose(u, m.shield, "shield", u.knock * 0.4 + dir * 1.4 + Vector3(0, 1.6, 0) + _jitter(0.6), _jitter(1.0) * 4.0)
	var cap := _stump(u, part, bi, pi, m)
	if filmed:
		Gore.spurt(cap, cap.global_basis.y.normalized(), randf_range(3.2, 4.2), 1.7)
	else:
		Gore.spurt(cap, cap.global_basis.y.normalized(), randf_range(1.2, 2.0), 1.0)
	# the part flies off with the blow: a head further than the body it came off, an arm with it, a leg
	# drops more or less where the soldier stood
	var k: Vector3 = FLING[part.left(3)]   # share of the body's knock-back, own speed along the blow, upwards
	var v := Vector3(u.knock.x, 0.0, u.knock.z) * k.x + dir * k.y * randf_range(0.8, 1.25) * power \
			+ Vector3(0, k.z * randf_range(0.8, 1.2) + maxf(u.vy, 0.0) * 0.4, 0) + _jitter(0.7)
	var spin := _jitter(1.0).normalized() * randf_range(6.0, 12.0)
	var p := _spawn(m[part], piece_xf, v, spin, u)
	if p != null:
		Gore.stain(p.node, randf_range(0.2, 0.4))
		if p.wound != null:
			Gore.spurt(p.wound, p.wound.global_basis.y.normalized(), randf_range(0.8, 1.3), 0.55)
	if drop_weapon:
		var w := _spawn(m.weapon, weapon_xf, v * 0.4 + Vector3(0, 1.2, 0) + _jitter(0.6) if held else Vector3.ZERO, _jitter(1.0) * 4.0 if held else Vector3.ZERO, u)
		w.clean = true
	Sfx.event("sever", cap.global_position)
	stats[part] = int(stats.get(part, 0)) + 1
	return true


## The body without `part`: that shrinks to nothing, and a wound cap rides on the bone it hung from.
static func _stump(u: Unit, part: String, bi: int, pi: int, m: Dictionary) -> MeshInstance3D:
	var sk := u.skeleton
	sk.set_bone_pose_scale(bi, Vector3.ONE * 0.001)
	var ba := BoneAttachment3D.new()
	ba.bone_name = sk.get_bone_name(pi)
	sk.add_child(ba)
	ba.transform = sk.get_bone_global_pose(pi)   # placed now: the jet starts from it
	var cap := MeshInstance3D.new()
	cap.mesh = m["stump_" + part].mesh
	cap.transform = m["stump_" + part].xf
	cap.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ba.add_child(cap)
	Uniforms.dress(cap, "gore")
	CharShading.apply_mesh(cap)
	u.set_meta("gore_" + part, cap)
	return cap


# --- a head bursts (Finisher) ---------------------------------------------------------------------------------

const SHARDS := 7                # the pieces it bursts into

## A hammer, or a shot from close up: nothing is left of the head of `u` but the pieces that fly. `dir`: where to, mostly.
static func burst_head(u: Unit, dir: Vector3, power: float = 1.0) -> bool:
	if not has_parts(u.model_name) or u.skeleton == null or u.has_meta("gore_head"):
		return false
	var m: Dictionary = _lib[u.model_name]
	var list = shards(u.model_name, true)
	if list == null or not m.has("stump_head"):
		return sever(u, "head", dir, power, true)
	var sk := u.skeleton
	var bi := sk.find_bone(CUT.head)
	var pi := sk.get_bone_parent(bi) if bi >= 0 else -1
	if pi < 0:
		return false
	var xf: Transform3D = sk.global_transform * sk.get_bone_global_pose(bi) * m.head.xf
	var cap := _stump(u, "head", bi, pi, m)
	Gore.spurt(cap, cap.global_basis.y.normalized(), randf_range(2.6, 3.4), 1.5)
	for s in list:
		var out: Vector3 = (xf.basis * (s[1] as Vector3)).normalized()
		var v := out * randf_range(1.6, 3.6) * power + dir * randf_range(1.4, 4.2) * power + Vector3(0, randf_range(1.0, 3.4), 0)
		var p := _spawn({"mesh": s[0], "aabb": (s[0] as Mesh).get_aabb()}, xf, v, _jitter(1.0).normalized() * randf_range(8.0, 20.0), u)
		if p != null:
			Gore.stain(p.node, randf_range(0.5, 0.9))
	Gore.burst(xf.origin, (dir + Vector3.UP * 0.5).normalized(), 2.4)
	Gore.burst(xf.origin, Vector3.ZERO, 1.5)
	Sfx.event("gib", xf.origin, 2.0)
	Sfx.event("sever", xf.origin, 1.0)
	stats["burst"] = int(stats.get("burst", 0)) + 1
	return true


## The pieces the head of `model` bursts into, or null as long as they are not there. They are made on another thread the first time
## somebody asks. `now`: whoever asks needs them at once.
static func shards(model: String, now := false):
	if _shards.has(model):
		var got = _shards[model]
		if got is int:                           # the number of the task that makes them
			if not now and not WorkerThreadPool.is_task_completed(got):
				return null
			WorkerThreadPool.wait_for_task_completion(got)
			_shards[model] = _made.get(model)
			_made.erase(model)
		return _shards[model]
	if not has_parts(model) or not _lib[model].has("head"):
		return null
	var mesh: Mesh = _lib[model].head.mesh
	_shards[model] = WorkerThreadPool.add_task(func(): _shatter(model, mesh))
	return shards(model, true) if now else null


static var _made := {}


## Breaks a head into SHARDS pieces, with whatever it wears, and gives each of them an inside.
static func _shatter(model: String, mesh: Mesh) -> void:
	var box := mesh.get_aabb()
	var c := box.get_center()
	var ways: Array[Vector3] = []
	for i in SHARDS:                             # evenly spread all round
		var y := 1.0 - 2.0 * (i + 0.5) / SHARDS
		var a := i * 2.39996 + 0.6
		ways.append(Vector3(cos(a) * sqrt(1.0 - y * y), y, sin(a) * sqrt(1.0 - y * y)))
	var out: Array = []
	for w in ways:
		out.append([ArrayMesh.new(), w])
	for s in mesh.get_surface_count():
		var arr := mesh.surface_get_arrays(s)
		var at: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX] if arr[Mesh.ARRAY_INDEX] != null else PackedInt32Array(range(at.size()))
		var mine: Array[PackedInt32Array] = []
		for i in SHARDS:
			mine.append(PackedInt32Array())
		for t in range(0, idx.size() - 2, 3):
			var k := _toward(ways, (at[idx[t]] + at[idx[t + 1]] + at[idx[t + 2]]) / 3.0 - c)
			mine[k].append(idx[t])
			mine[k].append(idx[t + 1])
			mine[k].append(idx[t + 2])
		var custom := 0
		for n in 4:
			var shift: int = Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT + n * Mesh.ARRAY_FORMAT_CUSTOM_BITS
			custom |= int(mesh.surface_get_format(s)) & (Mesh.ARRAY_FORMAT_CUSTOM_MASK << shift)
		for i in SHARDS:
			if mine[i].is_empty():
				continue
			var am: ArrayMesh = out[i][0]
			am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _only(arr, mine[i], at.size()), [], {}, custom)
			am.surface_set_material(am.get_surface_count() - 1, mesh.surface_get_material(s))
	# what was in it: lumps of meat that line every piece
	var half := box.size * 0.5
	var r := Vector3(minf(half.x, 0.085), minf(half.y, 0.11), minf(half.z, 0.095)) * 0.86
	var noise := FastNoiseLite.new()
	noise.frequency = 9.0
	var stuff := _meat_material()
	var tools: Array[SurfaceTool] = []
	for i in SHARDS:
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		tools.append(st)
	const RINGS := 10
	const SIDES := 16
	for ring in RINGS:
		for side in SIDES:
			var q: Array[Vector3] = []
			for o in [[0, 0], [1, 0], [1, 1], [0, 1]]:
				var th: float = PI * (ring + o[0]) / RINGS
				var ph: float = TAU * (side + o[1]) / SIDES
				var d := Vector3(sin(th) * cos(ph), cos(th), sin(th) * sin(ph))
				q.append(c + d * r * (1.0 + 0.28 * noise.get_noise_3dv(d)))
			var k := _toward(ways, (q[0] + q[2]) * 0.5 - c)
			var deep := c + (q[0] + q[2] - c * 2.0) * 0.27        # (it reaches some way in: a lump, not a skin)
			for tri in [[q[0], q[1], q[2]], [q[0], q[2], q[3]], [q[1], q[0], deep], [q[2], q[1], deep], [q[3], q[2], deep], [q[0], q[3], deep]]:
				for v: Vector3 in tri:
					tools[k].set_smooth_group(-1)
					tools[k].add_vertex(v)
	for i in SHARDS:
		tools[i].generate_normals()
		var am: ArrayMesh = out[i][0]
		tools[i].commit(am)
		am.surface_set_material(am.get_surface_count() - 1, stuff)
	_made[model] = out.filter(func(e): return (e[0] as ArrayMesh).get_surface_count() > 1)


static func _toward(ways: Array[Vector3], d: Vector3) -> int:
	var best := 0
	var most := -INF
	for i in ways.size():
		var k := ways[i].dot(d)
		if k > most:
			most = k
			best = i
	return best


## The arrays of a surface with only the triangles `idx` left in them. `n`: how many vertices it had.
static func _only(arr: Array, idx: PackedInt32Array, n: int) -> Array:
	var to := PackedInt32Array()
	to.resize(n)
	to.fill(-1)
	var keep := PackedInt32Array()
	var now := PackedInt32Array()
	now.resize(idx.size())
	for i in idx.size():
		var v := idx[i]
		if to[v] < 0:
			to[v] = keep.size()
			keep.append(v)
		now[i] = to[v]
	var out: Array = []
	out.resize(Mesh.ARRAY_MAX)
	for a in Mesh.ARRAY_MAX:
		if a == Mesh.ARRAY_INDEX:
			out[a] = now
		elif arr[a] != null and a != Mesh.ARRAY_BONES and a != Mesh.ARRAY_WEIGHTS:
			var src = arr[a]
			var step: int = src.size() / n
			var dst = src.duplicate()
			dst.resize(keep.size() * step)
			for i in keep.size():
				for k in step:
					dst[i * step + k] = src[keep[i] * step + k]
			out[a] = dst
	return out


static var _meat: StandardMaterial3D

static func _meat_material() -> StandardMaterial3D:
	if _meat == null:
		_meat = StandardMaterial3D.new()
		_meat.albedo_color = Color(0.36, 0.035, 0.035)
		_meat.roughness = 0.28
		_meat.metallic_specular = 0.6
		_meat.cull_mode = BaseMaterial3D.CULL_DISABLED
	return _meat


## The shield of a shield trooper bursts under an axe: its halves spin away to both sides of the blow. (No blood in it:
## this happens with every "Blood and gore" setting.)
static func split_shield(u: Unit, dir: Vector3) -> void:
	warm()
	var m: Dictionary = _lib.get(u.model_name, {})
	if u.has_meta("gore_shield") or u.skeleton == null:
		return
	var across := dir.cross(Vector3.UP).normalized()
	for part in ["shield_a", "shield_b"]:
		if m.has(part):
			var side := (u.global_transform.basis.x * (1.0 if part == "shield_a" else -1.0)).dot(across)
			_loose(u, m[part], part, across * signf(side) * randf_range(3.0, 4.4) + dir * randf_range(1.6, 3.0)
					+ Vector3(0, randf_range(3.6, 5.2), 0), Vector3(randf_range(-4.0, 4.0), randf_range(-6.0, 6.0), 0)
					+ dir * signf(side) * randf_range(6.0, 10.0))
	_hide(u, "shield")


## Lets go of something the soldier held on a bone of its own.
static func _loose(u: Unit, e: Dictionary, part: String, v: Vector3, spin: Vector3) -> void:
	var bi := u.skeleton.find_bone("shield")
	if bi < 0:
		return
	var p := _spawn(e, u.skeleton.global_transform * u.skeleton.get_bone_global_pose(bi) * (e.xf as Transform3D), v, spin, u)
	p.clean = true
	if part == "shield":
		_hide(u, part)


static func _hide(u: Unit, bone: String) -> void:
	var bi := u.skeleton.find_bone(bone)
	if bi >= 0:
		u.skeleton.set_bone_pose_scale(bi, Vector3.ONE * 0.001)
		u.set_meta("gore_" + bone, true)


## Tears `u` apart: no body, its parts thrown away from the blast at `at`.
static func gib(u: Unit, at: Vector3, dir: Vector3) -> void:
	var m: Dictionary = _lib.get(u.model_name, {})
	var sk := u.skeleton
	if m.is_empty() or sk == null:
		return
	var sk_xf := sk.global_transform
	var centre := u.global_position + Vector3(0, 1.0, 0)
	var out := Vector3(centre.x - at.x, 0.0, centre.z - at.z)
	out = out.normalized() if out.length() > 0.2 else dir
	for part in GIB_PARTS:
		if not m.has(part) or u.has_meta("gore_" + part):
			continue
		var bi := sk.find_bone(ROOT[part])
		if bi < 0:
			continue
		var xf: Transform3D = sk_xf * sk.get_bone_global_pose(bi) * m[part].xf
		var away := xf.origin - centre
		away = away.normalized() if away.length() > 0.05 else _jitter(1.0).normalized()
		var v := out * randf_range(3.5, 7.5) + away * randf_range(1.5, 3.5) + Vector3(0, randf_range(4.5, 8.5), 0)
		if part == "torso":
			v *= 0.6
		var p := _spawn(m[part], xf, v, _jitter(1.0).normalized() * randf_range(5.0, 14.0), u)
		if p == null:
			continue
		p.clean = part in ["weapon", "shield"]
		if not p.clean:
			Gore.stain(p.node, randf_range(0.4, 0.7))
		if p.wound != null and randf() < 0.6:
			Gore.spurt(p.wound, p.wound.global_basis.y.normalized(), randf_range(0.6, 1.1), 0.5)
	u.model.visible = false
	if u.anim:
		u.anim.active = false
	Gore.burst(centre, out, 2.0)
	Sfx.event("gib", centre)
	stats["gib"] = int(stats.get("gib", 0)) + 1


## An armoured car goes up with its crew: what is left of `n` of them flies out of the hatch at `at`.
static func crew_apart(at: Vector3, n: int) -> void:
	warm()
	var m: Dictionary = _lib.get("soldier", {})
	for i in n:
		for part in ["torso", "head", "arm_L", "arm_R", "leg_L", "leg_R"]:
			if not m.has(part) or randf() < 0.15:
				continue
			var v := Vector3(randf_range(-4.0, 4.0), randf_range(6.0, 12.5), randf_range(-4.0, 4.0)) * (0.7 if part == "torso" else 1.0)
			var p := _spawn(m[part], Transform3D(Basis.from_euler(_jitter(PI)), at + _jitter(0.25)), v, _jitter(1.0).normalized() * randf_range(5.0, 14.0), null)
			if p != null:
				Gore.stain(p.node, randf_range(0.5, 0.9))
				if p.wound != null and randf() < 0.5:
					Gore.spurt(p.wound, p.wound.global_basis.y.normalized(), randf_range(0.8, 1.4), 0.6)
	Gore.burst(at, Vector3.UP, 2.4)
	Sfx.event("gib", at, 2.0)


static func _jitter(k: float) -> Vector3:
	return Vector3(randf_range(-k, k), randf_range(-k, k), randf_range(-k, k))


# --- the parts on the ground ---------------------------------------------------------------------------------

static func _spawn(e: Dictionary, xf: Transform3D, v: Vector3, spin: Vector3, u: Unit) -> Piece:
	if _field == null or not is_instance_valid(_field) or not _field.is_inside_tree():
		_field = Field.new()
		_field.name = "GoreField"
		var host: Node = Game.battle if Game.battle != null and is_instance_valid(Game.battle) else u.get_parent()
		host.add_child(_field)
	return _field.add(e, xf, v, spin, u.ground_y if u != null else 0.0)


## One severed part: a mesh and how it moves.
class Piece:
	var node: MeshInstance3D
	var wound: Node3D
	var vel := Vector3.ZERO
	var spin := Vector3.ZERO
	var aabb := AABB()
	var age := 0.0
	var state := 0              # 0 flying, 1 settling, 2 lying, 3 sinking
	var ground := 0.0
	var ground_t := 0.0
	var landed := false
	var clean := false          # a weapon, a shield: it rings on the ground and leaves no blood
	var bounces := 0
	var t := 0.0                # time in the current state
	var from_b := Basis()
	var to_b := Basis()


## Moves every severed part of the battle (one node, one loop).
class Field extends Node3D:
	var pieces: Array[Piece] = []
	var _ray := PhysicsRayQueryParameters3D.new()

	func _init() -> void:
		_ray.collision_mask = 1

	func cap() -> int:
		return MAX_PIECES / 2 if Settings.quality < 1 else MAX_PIECES

	func add(e: Dictionary, xf: Transform3D, v: Vector3, spin: Vector3, ground_y: float) -> Piece:
		var lying := 0
		for q in pieces:
			if q.state < 3:
				lying += 1
		var i := 0
		while lying >= cap() and i < pieces.size():   # the oldest make room
			if pieces[i].state < 3:
				_sink(pieces[i], 3.0)
				lying -= 1
			i += 1
		var p := Piece.new()
		p.node = MeshInstance3D.new()
		p.node.mesh = e.mesh
		p.node.visibility_range_end = 70.0
		add_child(p.node)
		Uniforms.dress(p.node, "gore")
		CharShading.apply_mesh(p.node)
		p.node.global_transform = xf.orthonormalized()
		if e.has("wound"):
			p.wound = Node3D.new()
			p.wound.transform = e.wound
			p.node.add_child(p.wound)
		p.aabb = e.aabb
		p.vel = v
		p.spin = spin
		p.ground = ground_y if ground_y > 0.5 else _ground_at(xf.origin)
		pieces.append(p)
		Dismember.stats["pieces"] = int(Dismember.stats.get("pieces", 0)) + 1
		return p

	func _physics_process(delta: float) -> void:
		if delta <= 0.0:
			return
		var i := 0
		while i < pieces.size():
			var p := pieces[i]
			if not is_instance_valid(p.node):
				pieces.remove_at(i)
				continue
			p.age += delta
			p.t += delta
			match p.state:
				0:
					_fly(p, delta)
				1:
					var k := clampf(p.t / 0.22, 0.0, 1.0)
					var b := p.from_b.slerp(p.to_b, k * k * (3.0 - 2.0 * k))
					var pos := p.node.global_position
					pos.y = p.ground - _low(b, p.aabb)
					p.node.global_transform = Transform3D(b, pos)
					if k >= 1.0:
						p.state = 2
						p.t = 0.0
						p.node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				2:
					if p.age > LIE:
						_sink(p, 1.0)
				3:
					p.node.global_position.y -= delta * 0.5 / SINK * (3.0 if p.age < LIE else 1.0)
					if p.t > SINK:
						p.node.queue_free()
						pieces.remove_at(i)
						continue
			i += 1

	func _sink(p: Piece, _speed: float) -> void:
		p.state = 3
		p.t = 0.0 if _speed <= 1.0 else SINK * 0.67   # making room: sink quickly
		p.node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	func _fly(p: Piece, dt: float) -> void:
		var n := p.node
		var pos := n.global_position
		p.vel.y -= GRAVITY * dt
		var nxt := pos + p.vel * dt
		var space := get_world_3d().direct_space_state
		if p.vel.length_squared() > 1.0 and space != null:   # walls, crates, vehicles
			_ray.from = pos
			_ray.to = nxt + p.vel.normalized() * 0.12
			var hit := space.intersect_ray(_ray)
			if not hit.is_empty():
				var nrm: Vector3 = hit.normal
				if nrm.y > 0.6:   # something to land on
					p.ground = maxf(p.ground, (hit.position as Vector3).y)
				else:
					nxt = (hit.position as Vector3) + nrm * 0.12
					p.vel = p.vel.bounce(nrm) * 0.35
					p.spin *= 0.6
		p.ground_t -= dt
		if p.ground_t <= 0.0:
			p.ground_t = 0.15
			p.ground = _ground_at(nxt)
		var w := p.spin.length()
		var b := n.global_basis
		if w > 0.01:
			b = (Basis(p.spin / w, w * dt) * b).orthonormalized()
		var low := _low(b, p.aabb)
		if nxt.y + low <= p.ground:
			nxt.y = p.ground - low
			if not p.landed:
				p.landed = true
				if p.clean:
					Sfx.event("gear_drop", nxt)
				else:
					Gore.splat(Vector3(nxt.x, p.ground, nxt.z), clampf(p.aabb.size.length() * 0.9, 0.4, 1.2))
					Sfx.event("gore_thud", nxt)
			var hv := Vector3(p.vel.x, 0.0, p.vel.z)
			var r := maxf(0.08, minf(p.aabb.size.x, minf(p.aabb.size.y, p.aabb.size.z)) * 0.5)
			if p.vel.y < -2.0 and p.bounces < 3:
				p.bounces += 1
				p.vel.y = -p.vel.y * 0.3
				hv *= 0.55
				# it tumbles on along the ground, turning about the axis across its path
				var roll := Vector3.UP.cross(hv) / r
				p.spin = p.spin * 0.3 + roll * 0.7
			else:
				p.vel.y = 0.0
				hv *= exp(-5.0 * dt)
				p.spin = p.spin.lerp(Vector3.UP.cross(hv) / r, 1.0 - exp(-8.0 * dt))
				if hv.length() < 0.35:
					_settle(p, b, nxt)
					return
			p.vel.x = hv.x
			p.vel.z = hv.z
		n.global_transform = Transform3D(b, nxt)
		if nxt.y < -20.0:
			_settle(p, b, nxt)

	## Comes to rest lying on its broadest side, keeping its heading.
	func _settle(p: Piece, b: Basis, pos: Vector3) -> void:
		var s := p.aabb.size
		var axes := [b.x.normalized(), b.y.normalized(), b.z.normalized()]
		var sizes := [s.x, s.y, s.z]
		# the shortest axis stands up (whichever way it points now), the longest lies along the ground
		var up_i := 0
		for k in 3:
			if sizes[k] < sizes[up_i]:
				up_i = k
		var up: Vector3 = axes[up_i] * (1.0 if (axes[up_i] as Vector3).y >= 0.0 else -1.0)
		var tilt := up.cross(Vector3.UP)
		var nb := b
		if tilt.length() > 1e-4:
			nb = Basis(tilt.normalized(), up.angle_to(Vector3.UP)) * b
		p.from_b = b
		p.to_b = nb.orthonormalized()
		p.state = 1
		p.t = 0.0
		p.vel = Vector3.ZERO
		p.node.global_transform = Transform3D(b, pos)

	## The height of the lowest corner of the part's box below its origin, turned by `b`.
	static func _low(b: Basis, box: AABB) -> float:
		var c := box.get_center()
		var e := box.size * 0.5
		return (b * c).y - (absf(b.x.y) * e.x + absf(b.y.y) * e.y + absf(b.z.y) * e.z)

	func _ground_at(p: Vector3) -> float:
		if Water.under(p):
			return (Game.level as Level).depth_at(p)
		var g := Level.step_lift(p)
		var space := get_world_3d().direct_space_state if is_inside_tree() else null
		if space != null:
			_ray.from = p + Vector3(0, 0.6, 0)
			_ray.to = Vector3(p.x, -1.0, p.z)
			var hit := space.intersect_ray(_ray)
			if not hit.is_empty() and (hit.normal as Vector3).y > 0.5:
				g = maxf(g, (hit.position as Vector3).y)
		return g
