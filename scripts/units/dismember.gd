class_name Dismember
extends RefCounted
## Dismemberment and gibs ("Blood and gore": Full). Only the Directorate's rank and file lose parts:
## grunts, riflemen, shield troopers, officers, flamethrower troopers, snipers and riot police (never
## dogs, duelists, bosses, the heroes or the rebels), and only near the camera.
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
const PATH_OWN := "res://assets/models/gore_%s.glb"     # the troop this map has of its own (Uniforms)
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


## Loads the parts now (tools and tests).
static func warm() -> void:
	if _state == 0 or _state == 1:
		_build_lib(load(PATH) as PackedScene)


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
## throws it along `dir`.
static func sever(u: Unit, part: String, dir: Vector3, power: float = 1.0) -> bool:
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
	if drop_weapon:
		weapon_xf = sk_xf * sk.get_bone_global_pose(wi) * m.weapon.xf
	if part == "arm_L" and m.has("shield") and not u.has_meta("gore_shield"):   # so does the shield with the left one
		_loose(u, m.shield, "shield", u.knock * 0.4 + dir * 1.4 + Vector3(0, 1.6, 0) + _jitter(0.6), _jitter(1.0) * 4.0)
	# the body: the part shrinks to nothing, a wound cap rides on the bone it hung from
	sk.set_bone_pose_scale(bi, Vector3.ONE * 0.001)
	var ba := BoneAttachment3D.new()
	ba.bone_name = sk.get_bone_name(pi)
	sk.add_child(ba)
	ba.transform = sk.get_bone_global_pose(pi)   # placed now: the jet below starts from it
	var cap := MeshInstance3D.new()
	cap.mesh = m["stump_" + part].mesh
	cap.transform = m["stump_" + part].xf
	cap.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ba.add_child(cap)
	Uniforms.dress(cap, "gore")
	CharShading.apply_mesh(cap)
	u.set_meta("gore_" + part, cap)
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
		var w := _spawn(m.weapon, weapon_xf, v * 0.4 + Vector3(0, 1.2, 0) + _jitter(0.6), _jitter(1.0) * 4.0, u)
		w.clean = true
	Sfx.event("sever", cap.global_position)
	stats[part] = int(stats.get(part, 0)) + 1
	return true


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


static func _jitter(k: float) -> Vector3:
	return Vector3(randf_range(-k, k), randf_range(-k, k), randf_range(-k, k))


# --- the parts on the ground ---------------------------------------------------------------------------------

static func _spawn(e: Dictionary, xf: Transform3D, v: Vector3, spin: Vector3, u: Unit) -> Piece:
	if _field == null or not is_instance_valid(_field) or not _field.is_inside_tree():
		_field = Field.new()
		_field.name = "GoreField"
		var host: Node = Game.battle if Game.battle != null and is_instance_valid(Game.battle) else u.get_parent()
		host.add_child(_field)
	return _field.add(e, xf, v, spin, u.ground_y)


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
