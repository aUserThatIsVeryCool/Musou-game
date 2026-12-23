class_name MgNest
extends Node3D
## A machine-gun nest: a horseshoe of sandbags open at the back, a heavy machine gun on a tripod and
## its gunner (Enemy.Kind.GUNNER). The gun covers a front arc of 60 degrees to either side and fires long
## bursts, but it turns slowly: a fighter who comes round the side or from behind is on the gunner before
## the barrel is. From the front the sandbags take the blows meant for him (Enemy._try_block); dynamite,
## grenades and fire still reach him. Knock him off the gun and it falls silent until he is back on it.

const ARC := 1.0472            # 60 degrees each side of the nest's facing
const RANGE := 34.0
const TRAVERSE := 0.75         # radians per second: slow, so flanking works
const SPIN_UP := 0.5           # the bolt racks back before a burst (heard, not seen)
const BURST := 1.5
const PAUSE := 1.2
const RATE := 0.085            # seconds between rounds
const SPREAD := 0.045          # radians
## Where the parts sit in the nest (facing +Z); the gun's muzzle relative to its pivot.
const GUN_AT := Vector3(0, 0, 0.42)     # the gun's traverse pivot in the nest (mg_nest.glb)
const SEAT := Vector3(0, 0, -0.85)      # the gunner, behind the gun's pivot, turning with it (mg_gun.glb)
const MUZZLE := Vector3(0, 0.64, 0.86)  # in gun space

static var nests: Array = []   # the nests on the field (for the HUD, the trailer and tests)

var gunner: Enemy
var gun_yaw := 0.0             # the gun's turn, relative to the nest
var _pivot: Node3D
var _state := "idle"           # idle, spin, burst, pause
var _t := 0.0
var _shot_t := 0.0
var _target: Unit
var _snd: AudioStreamPlayer3D
var _lvl: Level


## Builds a nest at `pos` facing `yaw_deg` (0 = +Z) and mans it.
static func create(lv: Level, units_root: Node3D, pos: Vector3, yaw_deg: float, crew := true) -> MgNest:
	var n := MgNest.new()
	n.name = "MgNest%d" % nests.size()
	n._lvl = lv
	lv.props_root.add_child(n)
	n.global_position = pos
	n.rotation.y = deg_to_rad(yaw_deg)
	if ResourceLoader.exists("res://assets/models/mg_nest.glb"):
		lv.place("mg_nest", pos, yaw_deg)
	else:
		# stand-in: three sandbag walls round the front
		lv.place("sandbags", pos + Basis(Vector3.UP, deg_to_rad(yaw_deg)) * Vector3(0, 0, 1.9), yaw_deg + 180.0)
		for sx in [-1.0, 1.0]:
			lv.place("sandbags", pos + Basis(Vector3.UP, deg_to_rad(yaw_deg)) * Vector3(sx * 1.7, 0, 0.4),
					yaw_deg + 90.0 * sx)
	n._pivot = Node3D.new()
	n._pivot.name = "Gun"
	n.add_child(n._pivot)
	n._pivot.position = GUN_AT
	if ResourceLoader.exists("res://assets/models/mg_gun.glb"):
		lv.place("mg_gun", Vector3.ZERO, 0.0, false, n._pivot)
		n._pivot.get_child(0).position = Vector3.ZERO
	else:
		n._pivot.add_child(n._stand_in_gun())
	nests.append(n)
	if crew:
		n.man(units_root)
	return n


## Puts a (new) gunner on the gun; returns him (or the one already there).
func man(units_root: Node3D) -> Enemy:
	if gunner != null and is_instance_valid(gunner) and not gunner.dead:
		return gunner
	var g := Enemy.new().configure(Enemy.Kind.GUNNER)
	g.nest = self
	g.position = seat_pos()
	g.rotation.y = rotation.y
	units_root.add_child(g)
	gunner = g
	_state = "pause"
	_t = 1.5
	return g


func _exit_tree() -> void:
	nests.erase(self)


## A tripod and a barrel with a cooling jacket, for builds without the modelled gun.
func _stand_in_gun() -> Node3D:
	var root := Node3D.new()
	var dark := StandardMaterial3D.new()
	dark.albedo_color = Color(0.16, 0.17, 0.16)
	dark.metallic = 0.7
	dark.roughness = 0.45
	var jacket := CylinderMesh.new()
	jacket.top_radius = 0.07
	jacket.bottom_radius = 0.07
	jacket.height = 0.9
	var mi := MeshInstance3D.new()
	mi.mesh = jacket
	mi.material_override = dark
	mi.rotation = Vector3(PI * 0.5, 0, 0)
	mi.position = Vector3(0, 1.0, 0.55)
	root.add_child(mi)
	var body := BoxMesh.new()
	body.size = Vector3(0.18, 0.2, 0.5)
	var bi := MeshInstance3D.new()
	bi.mesh = body
	bi.material_override = dark
	bi.position = Vector3(0, 1.0, 0.0)
	root.add_child(bi)
	for a in [0.0, 2.1, -2.1]:
		var leg := CylinderMesh.new()
		leg.top_radius = 0.025
		leg.bottom_radius = 0.025
		leg.height = 1.05
		var li := MeshInstance3D.new()
		li.mesh = leg
		li.material_override = dark
		li.position = Vector3(sin(a) * 0.28, 0.48, cos(a) * 0.28 + 0.1)
		li.rotation = Vector3(cos(a) * 0.45, 0, -sin(a) * 0.45)
		root.add_child(li)
	return root


## Where the gunner kneels: behind the gun, so he swings round with it.
func seat_pos() -> Vector3:
	if is_inside_tree() and _pivot:
		return _pivot.global_transform * SEAT
	return position + Basis(Vector3.UP, rotation.y) * (GUN_AT + SEAT)


func facing() -> Vector3:
	return Vector3(sin(rotation.y), 0, cos(rotation.y))


## Is the gunner at the gun and on his feet?
func manned() -> bool:
	if gunner == null or not is_instance_valid(gunner) or gunner.dead:
		return false
	if not gunner.state in [Unit.State.IDLE, Unit.State.MOVE, Unit.State.ATTACK]:
		return false
	var d := gunner.global_position - seat_pos()
	return Vector2(d.x, d.z).length() < 0.7


func firing() -> bool:
	return _state == "burst"


## Whether a blow from `from` would land on the sandbags first (it comes from the nest's front).
func shields(from: Vector3) -> bool:
	var to := from - global_position
	to.y = 0.0
	return to.length() > 0.8 and facing().dot(to.normalized()) > 0.35


func _physics_process(delta: float) -> void:
	if Game.cinematic or Enemy.hold or not manned() or gunner.soaked():
		_stop_burst()
		return
	_t -= delta
	_target = _pick_target()
	var want := gun_yaw
	if _target:
		var to := _target.global_position - global_position
		want = clampf(wrapf(atan2(to.x, to.z) - rotation.y, -PI, PI), -ARC, ARC)
	gun_yaw = move_toward(gun_yaw, want, TRAVERSE * delta * (1.0 if _state != "burst" else 0.6))
	_pivot.rotation.y = gun_yaw
	gunner.rotation.y = rotation.y + gun_yaw
	var aimed := _target != null and absf(want - gun_yaw) < 0.12
	match _state:
		"idle", "pause":
			if _t <= 0.0 and aimed:
				_state = "spin"
				_t = SPIN_UP
				Thrown._sound("mg_start", "", _muzzle_pos(), 0.0)   # the bolt racks back
		"spin":
			if _t <= 0.0:
				_state = "burst"
				_t = BURST * randf_range(0.85, 1.2)
				_shot_t = 0.0
				if _snd == null:
					_snd = Sfx.loop3d(self, "mg_loop", -7.0, 140.0, 14.0, false, &"Combat")
				if _snd:
					_snd.global_position = _muzzle_pos()
					_snd.play()
		"burst":
			_shot_t -= delta
			while _shot_t <= 0.0:
				_shot_t += RATE
				_shoot()
			if _t <= 0.0 or _target == null:
				_stop_burst()
				_state = "pause"
				_t = PAUSE * randf_range(0.8, 1.3) / clampf(Game.difficulty, 0.7, 1.4)


func _stop_burst() -> void:
	if _state == "burst":
		if _snd and _snd.playing:
			_snd.stop()
		Thrown._sound("mg_tail", "", _muzzle_pos(), -2.0)
	if _state in ["burst", "spin"]:
		_state = "pause"
		_t = PAUSE


## The nearest rebel inside the arc, in range and in sight (the hero first).
func _pick_target() -> Unit:
	var best: Unit = null
	var best_d := INF
	for u in Game.units_near(global_position, RANGE, Game.TEAM_REBEL):
		if u.dead or not u is Unit or u.unseen():
			continue
		var to: Vector3 = u.global_position - global_position
		to.y = 0.0
		if to.length() < 1.0 or absf(wrapf(atan2(to.x, to.z) - rotation.y, -PI, PI)) > ARC + 0.1:
			continue
		if _lvl and not _lvl.line_clear(global_position + facing() * 3.2, u.global_position):
			continue
		var d := to.length() * (0.6 if u == Game.player else 1.0)
		if d < best_d:
			best_d = d
			best = u
	return best


func _muzzle_pos() -> Vector3:
	return _pivot.global_transform * Vector3(0, MUZZLE.y, MUZZLE.z) if _pivot else global_position


func _shoot() -> void:
	var from := _muzzle_pos()
	var aim: Vector3
	if _target and is_instance_valid(_target):
		aim = _target.global_position + Vector3(0, 1.0, 0) + _target.velocity * 0.1
	else:
		aim = from + _pivot.global_transform.basis.z * 20.0
	var dir := (aim - from).normalized()
	dir = dir.rotated(Vector3.UP, randf_range(-SPREAD, SPREAD))
	dir = (dir + Vector3(0, randf_range(-SPREAD, SPREAD) * 0.5, 0)).normalized()
	var b := Projectile.new()
	b.team = Game.TEAM_REGIME
	b.damage = 5.0 * Game.difficulty * Game.morale_mult(Game.TEAM_REGIME)
	b.source = gunner
	get_parent().add_child(b)
	b.launch(from, dir * 55.0)
	Fx.muzzle_flash(from, dir)
	if not (_snd and _snd.playing):
		Sfx.event("gunshot", from, -3.0, 1.15)
