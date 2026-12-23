class_name Watchtower
extends Node3D
## A Directorate watchtower the hero can bring down. Blows and blasts make it sway and
## lean; when its legs give out it tips over like a felled tree (a falling rigid
## stick), throws its sniper off, crushes the soldiers where it lands and leaves a
## wreck of splintered timber. Its collision and its navigation cells are freed.

const MAX_HP := 360.0
const REACH := 1.9          # how far from the centre a blow still hits the legs
const HINGE := 1.45         # the tower pivots on the feet of the legs on the side it falls to
const GRAVITY := 9.8
const WOOD := Color(0.36, 0.25, 0.15)

enum Phase { STANDING, GIVING, FALLING, DOWN }

var reach := REACH
var hp := MAX_HP
var phase := Phase.STANDING
var model: Node3D
var body: StaticBody3D
var cells: Array[Vector2i] = []

var _level: Node
var _tilt := Vector3.ZERO       # (x, z) tilt of the standing tower, radians, toward the tilt direction
var _tilt_v := Vector3.ZERO
var _lean := Vector3.ZERO       # permanent lean as the legs give way
var _fall_dir := Vector3.FORWARD
var _axis := Vector3.RIGHT
var _angle := 0.0
var _omega := 0.0
var _land := 1.45               # angle where the roof meets the ground
var _height := 9.9
var _t := 0.0
var _bounces := 0
var _debris: Array = []
var _smoke: CPUParticles3D
static var _wood_mat: StandardMaterial3D


## Called by the level once the tower is in the tree.
func setup(level: Node, scene: PackedScene) -> void:
	_level = level
	model = scene.instantiate()
	add_child(model)
	level.surface_detail(model)
	body = StaticBody3D.new()
	body.collision_layer = 1
	level.add_child(body)
	if AssetMeta.PROPS.has("watchtower"):
		for bx in AssetMeta.PROPS["watchtower"]["boxes"]:
			cells.append_array(level.add_box(global_position, rad_to_deg(rotation.y),
					Vector3(bx.c[0], bx.c[1], bx.c[2]), Vector3(bx.s[0], bx.s[1], bx.s[2]), body))
	# the roof edge decides how far it turns before it lies on the ground
	var box := AABB()
	var first := true
	var inv := model.global_transform.affine_inverse()
	for mi in model.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		var a: AABB = (inv * m.global_transform) * m.get_aabb()
		box = a if first else box.merge(a)
		first = false
	if not first:
		_height = box.end.y
		var w := maxf(maxf(absf(box.position.x), absf(box.end.x)), maxf(absf(box.position.z), absf(box.end.z)))
		_land = clampf(atan2(_height, maxf(w - HINGE, 0.1)), 1.2, 1.53)


func standing() -> bool:
	return phase == Phase.STANDING


## A blow or blast from the hero. Returns true if it landed.
func damage(amount: float, dir: Vector3, heavy: bool) -> bool:
	if phase != Phase.STANDING:
		return false
	dir.y = 0.0
	dir = dir.normalized() if dir.length() > 0.01 else Vector3.FORWARD
	hp -= amount * (1.35 if heavy else 1.0)
	# sway away from the blow, and lean more as the legs crack
	_tilt_v += dir * (0.10 if heavy else 0.06)
	var worn := 1.0 - clampf(hp / MAX_HP, 0.0, 1.0)
	_lean = _lean.lerp(dir * worn * 0.07, 0.5)
	var at := global_position + Vector3(0, randf_range(1.0, 2.6), 0) - dir * 1.2
	Fx.hit_spark(at, Color(0.95, 0.75, 0.45), heavy)
	Fx.dust(global_position - dir * 1.0, 0.5 + worn)
	Sfx.play("hit_heavy", at, -4.0, 0.72, 0.1, 0.05)
	if worn > 0.35:
		Sfx.play("statue_creak", global_position + Vector3(0, 5, 0), -6.0 + worn * 6.0, 1.6, 0.1, 2.5)
	if _level and not _level.get_meta("tower_hint", false):
		_level.set_meta("tower_hint", true)
		Game.say("The watchtower creaks - keep hitting its legs to bring it down!", Game.COL_INFO)
	if hp <= 0.0:
		_give_way(dir)
	return true


func _give_way(dir: Vector3) -> void:
	phase = Phase.GIVING
	_t = 0.0
	_fall_dir = dir
	_axis = Vector3.UP.cross(dir).normalized()
	Sfx.play("statue_creak", global_position + Vector3(0, 4, 0), 4.0, 1.25, 0.05, 0.0)
	Sfx.play("hit_heavy", global_position + Vector3(0, 1, 0), 2.0, 0.55, 0.05, 0.0)
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			Fx.dust(global_position + Vector3(sx * 1.5, 0, sz * 1.5), 0.9)
	Game.shake(0.25)
	# free the ground it stood on
	if is_instance_valid(body):
		body.queue_free()
	body = null
	for c in cells:
		_level.astar.set_point_solid(c, false)
	cells.clear()
	if _level.get("tower_spots") != null:
		_level.tower_spots.erase(global_position)
	# whoever stands on the platform comes down with it - a fall nobody survives
	for u in Game.units_near(global_position, 6.0):
		if not is_instance_valid(u) or u.dead:
			continue
		var on_it: bool = u.get("perch_tower") == self
		if not on_it and u.ground_y > 1.0:
			var d: Vector3 = u.global_position - global_position
			on_it = Vector2(d.x, d.z).length() < 4.0
		if not on_it:
			continue
		if u.has_method("fall_from_perch"):
			u.fall_from_perch(dir)
		else:
			u.ground_y = 0.0
			u.take_hit({"damage": u.hp + u.max_hp, "kind": "launch", "dir": dir, "force": 6.0, "lift": 4.0,
				"source": Game.player, "guard_break": true, "no_finisher": true})


func _physics_process(delta: float) -> void:
	match phase:
		Phase.STANDING:
			if _tilt_v.length() < 0.0001 and (_tilt - _lean).length() < 0.0005:
				return
			# a stiff, damped spring around the current lean
			var acc := (_lean - _tilt) * 70.0 - _tilt_v * 5.0
			_tilt_v += acc * delta
			_tilt += _tilt_v * delta
			_pose(_tilt, Vector3.ZERO)
		Phase.GIVING:
			# the legs crack: a shudder, then it starts to go
			_t += delta
			var shudder := sin(_t * 55.0) * 0.012 * (1.0 - _t / 0.45)
			_tilt = _tilt.lerp(_fall_dir * 0.09, delta * 6.0)
			_pose(_tilt + _axis.cross(Vector3.UP) * shudder, Vector3.ZERO)
			if _t >= 0.45:
				phase = Phase.FALLING
				_angle = maxf(_tilt.dot(_fall_dir), 0.06)
				_omega = 0.25
		Phase.FALLING:
			# a rigid stick pivoting on its foot: angular acceleration 3g/(2L) sin(angle)
			var alpha := 1.5 * GRAVITY / maxf(_height * 0.85, 4.0) * sin(_angle) + 0.2
			_omega += alpha * delta
			_angle += _omega * delta
			if _angle >= _land:
				_angle = _land
				_impact()
			_pose(_fall_dir * _angle, _fall_dir * HINGE)
		Phase.DOWN:
			_t += delta
			if _bounces > 0:
				# the small rebound falls back under the same pull as the fall
				_omega += 1.5 * GRAVITY / maxf(_height * 0.85, 4.0) * sin(_angle) * delta
				_angle += _omega * delta
				if _angle >= _land:
					_angle = _land
					_omega = 0.0
					_bounces = 0
				_pose(_fall_dir * _angle, _fall_dir * HINGE)
			_update_debris(delta)
			if _smoke and _t > 5.0 and _smoke.emitting:
				_smoke.emitting = false
			if _t > 24.0 and _debris.is_empty():
				set_physics_process(false)


## Tilts the model by the vector's length toward its direction, pivoting on `hinge` (local).
func _pose(tilt: Vector3, hinge: Vector3) -> void:
	var ang := tilt.length()
	if ang < 0.00001:
		model.transform = Transform3D.IDENTITY
		return
	var axis := Vector3.UP.cross(tilt / ang).normalized()
	var b := Basis(axis, ang)
	model.transform = Transform3D(b, hinge - b * hinge)


func _impact() -> void:
	phase = Phase.DOWN
	_t = 0.0
	_omega = -_omega * 0.16   # a small bounce
	_bounces = 1
	var base := global_position + _fall_dir * HINGE
	var mid := base + _fall_dir * _height * 0.55
	for i in 4:
		Fx.dust(base + _fall_dir * (1.5 + i * 2.4), 1.8 + i * 0.3)
	Fx.shockwave(mid, 7.0, Color(0.85, 0.75, 0.6), 0.7)
	Sfx.play("statue_crash", mid, 3.0, 1.2, 0.05, 0.0)
	Sfx.play("hit_heavy", mid, 2.0, 0.5, 0.05, 0.0)
	var pl := Game.player as Node3D
	var near := 1.0
	if is_instance_valid(pl):
		near = 1.0 - clampf(pl.global_position.distance_to(mid) / 30.0, 0.0, 1.0)
	Game.shake(0.2 + 0.7 * near)
	Game.rumble(0.5 * near, 0.9 * near, 0.4)
	# crush whatever stood where it came down
	var hits := 0
	for u in Game.units_near(mid, _height * 0.6 + 1.5, -1, Game.TEAM_REBEL):
		if not is_instance_valid(u) or u.dead:
			continue
		var rel: Vector3 = u.global_position - base
		rel.y = 0.0
		var along := rel.dot(_fall_dir)
		var across := absf(rel.dot(_axis))
		if along < -0.5 or along > _height + 1.0 or across > 2.4:
			continue
		var side := _axis * signf(rel.dot(_axis))
		if side == Vector3.ZERO:
			side = _axis
		# ten metres of timber: rank and file don't get up again, officers and bosses take a heavy blow
		var tough: bool = u.get("named") == true or u.get("super_armor") == true
		var dmg: float = 240.0 if tough else maxf(240.0, u.hp + 1.0)
		if u.take_hit({"damage": dmg, "kind": "knockdown", "dir": (side + _fall_dir * 0.5).normalized(),
				"force": 7.0, "lift": 6.0, "source": Game.player, "guard_break": true, "no_finisher": not u is Boss}) > 0:
			hits += 1
			if u.team != Game.TEAM_NEUTRAL:
				Fx.damage_number(u.global_position + Vector3(0, 1.1, 0), dmg)
	Game.add_morale(4.0, "Watchtower brought down!" if hits == 0 else "Watchtower brought down on %d soldiers!" % hits)
	_detach_top()
	_spawn_debris(base)
	_smoke = Fx.make_smoke()
	_smoke.amount = 14
	_smoke.lifetime = 3.5
	add_child(_smoke)
	_smoke.global_position = mid + Vector3(0, 0.6, 0)
	_smoke.emitting = true


## The roof breaks off and skids on a little further.
func _detach_top() -> void:
	var top := model.find_child("top", true, false) as Node3D
	if top == null:
		return
	var g := top.global_transform
	top.get_parent().remove_child(top)
	add_child(top)
	top.global_transform = g
	var spin := Basis(Vector3.UP, randf_range(-0.5, 0.5))
	var end := Transform3D(spin * g.basis, g.origin + _fall_dir * 1.8 + Vector3(0, -0.15, 0))
	var tw := top.create_tween()
	tw.tween_property(top, "global_transform", end, 0.7).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


func _spawn_debris(base: Vector3) -> void:
	if _wood_mat == null:
		_wood_mat = StandardMaterial3D.new()
		_wood_mat.albedo_color = WOOD
		_wood_mat.roughness = 0.9
	for i in 10:
		var m := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(randf_range(0.1, 0.18), randf_range(0.06, 0.12), randf_range(0.6, 1.5))
		m.mesh = bm
		m.material_override = _wood_mat
		add_child(m)
		var along := randf_range(1.0, _height)
		m.global_position = base + _fall_dir * along + _axis * randf_range(-1.2, 1.2) + Vector3(0, 0.6, 0)
		m.rotation = Vector3(randf() * TAU, randf() * TAU, randf() * TAU)
		var v := _axis * randf_range(-4.0, 4.0) + _fall_dir * randf_range(0.0, 3.0) + Vector3(0, randf_range(3.0, 7.0), 0)
		_debris.append({"n": m, "v": v, "s": Vector3(randf_range(-8, 8), randf_range(-8, 8), randf_range(-8, 8))})


func _update_debris(delta: float) -> void:
	for i in range(_debris.size() - 1, -1, -1):
		var d: Dictionary = _debris[i]
		var n := d.n as MeshInstance3D
		var v: Vector3 = d.v
		var s: Vector3 = d.s
		v.y -= 18.0 * delta
		n.global_position += v * delta
		n.rotation += s * delta
		if n.global_position.y < 0.06:
			n.global_position.y = 0.06
			if absf(v.y) > 2.0:
				v = Vector3(v.x * 0.5, -v.y * 0.3, v.z * 0.5)
				s *= 0.5
			else:
				n.rotation = Vector3(0, n.rotation.y, 0)
				_debris.remove_at(i)
				continue
		d.v = v
		d.s = s


func number_height() -> float:
	return 2.2
