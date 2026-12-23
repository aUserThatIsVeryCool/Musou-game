class_name ArmoredCar
extends Unit
## Mid-boss: an armoured car of the Directorate. Drives like a vehicle (turns
## slowly, only moves forward), sprays machine-gun bursts from its turret and
## rams anything in front of it. Immune to knockback and launches.

var target: Unit
var turret: Node3D
var damage := 12.0
var passive := 0
var _turret_yaw := 0.0
var _burst := 0
var _burst_t := 0.0
var _fire_cd := 2.5
var _ram_cd := 6.0
var _ram_t := 0.0
var _rammed: Dictionary = {}
var _think := 0.0
var cine_drive := false     # entrance shot: just roll forwards
var _engine: AudioStreamPlayer3D
var _smoke: CPUParticles3D
var _smoke2: CPUParticles3D

## Wheels: eight nodes "wheel_<L|R><0-3>" with their origin on the hub (tools/gen_props.py apc()).
const AXLES := [-2.05, -0.95, 0.75, 1.85]   # wheel centres along z, rear to front
const WHEEL_X := 1.2                        # L wheels at +x, R wheels at -x
const WHEEL_R := 0.55
const TURN_Z := -1.5        # the car turns about a point between its two rear axles
const MAX_STEER := 0.5      # rad, front axle (the second axle steers less, by geometry)
var _wheels: Array = []     # [node, x, z, roll]
var _last_pos := Vector3.ZERO
var _last_yaw := 0.0
var _speed := 0.0           # smoothed speed along the hull (m/s, negative when reversing)
var _yaw_rate := 0.0        # smoothed turn rate (rad/s, positive turns towards +x)


func _init() -> void:
	team = Game.TEAM_REGIME
	model_name = "apc"
	display_name = "Armored Car \"Iron Fist\""
	max_hp = 4200.0 * Game.difficulty
	move_speed = 4.4
	radius = 2.0
	weight = 60.0
	named = true
	super_armor = true
	lean_scale = 0.3   # a heavy vehicle only rocks a little on its springs
	armored = true
	damage = 12.0 * Game.difficulty


func _make_shape() -> CollisionShape3D:
	var s := CollisionShape3D.new()
	var b := BoxShape3D.new()
	b.size = Vector3(2.8, 2.4, 5.8)
	s.shape = b
	s.position.y = 1.3
	return s


func _ready() -> void:
	super._ready()
	collision_layer = 3  # soldiers and the camera collide with the hull
	turret = model.find_child("turret", true, false) as Node3D
	for side in ["L", "R"]:
		for i in AXLES.size():
			var w := model.find_child("wheel_%s%d" % [side, i], true, false) as Node3D
			if w:
				_wheels.append([w, WHEEL_X if side == "L" else -WHEEL_X, AXLES[i], 0.0])
	_last_pos = global_position
	_last_yaw = rotation.y
	for m in meshes:
		m.visibility_range_end = 220.0
	_smoke = Fx.make_smoke()
	_smoke.emitting = false
	_smoke.position = Vector3(0.6, 2.3, -2.0)
	add_child(_smoke)
	_smoke2 = Fx.make_smoke()
	_smoke2.emitting = false
	_smoke2.position = Vector3(-0.7, 2.1, 1.6)
	add_child(_smoke2)
	_engine = Sfx.loop3d(self, "engine_loop", 0.0, 55.0, 10.0)


func _process(delta: float) -> void:
	_smooth_visual()
	_roll_wheels(delta)
	if _engine:
		var sp := (velocity * Vector3(1, 0, 1)).length() / maxf(move_speed, 0.1)
		_engine.pitch_scale = lerpf(_engine.pitch_scale, 0.8 + 0.45 * clampf(sp, 0.0, 1.6), 0.08)
		_engine.volume_db = lerpf(_engine.volume_db, -3.0 + 4.0 * clampf(sp, 0.0, 1.0), 0.08)


func set_smoothing(on: bool) -> void:
	super(on)
	set_process(true)   # the wheels and the engine sound run every frame wherever the car is


## The wheels follow the ground: each rolls by the distance its hub travelled (the outer side of a turn
## rolls further than the inner one) and the two front axles steer into the turn.
func _roll_wheels(delta: float) -> void:
	if _wheels.is_empty():
		return
	var moved := (global_position - _last_pos) * Vector3(1, 0, 1)
	var turn := angle_difference(_last_yaw, rotation.y)
	_last_pos = global_position
	_last_yaw = rotation.y
	if moved.length_squared() > 9.0:
		return   # put in place by a script, not driven
	var along := moved.dot(forward())
	if delta > 0.0001:
		var k := 1.0 - exp(-10.0 * delta)
		_speed = lerpf(_speed, along / delta, k)
		_yaw_rate = lerpf(_yaw_rate, turn / delta, k)
	var dir := 1.0 if _speed >= 0.0 else -1.0
	for w in _wheels:
		var x: float = w[1]
		var z: float = w[2]
		var ahead := along - turn * x            # the hub's travel along the hull
		var steer := 0.0
		if z > 0.0:
			# the hub also swings sideways in a turn: point the wheel where it goes and roll that far
			var side := turn * (z - TURN_Z)
			ahead = signf(ahead + 0.000001) * sqrt(ahead * ahead + side * side)
			steer = clampf(atan2(_yaw_rate * (z - TURN_Z) * dir, maxf(absf(_speed), 0.5)), -MAX_STEER, MAX_STEER)
		w[3] = fmod(w[3] + ahead / WHEEL_R, TAU)
		(w[0] as Node3D).rotation = Vector3(w[3], steer, 0.0)


func _tick(delta: float) -> void:
	move_dir = Vector3.ZERO
	if cine_drive:
		move_dir = forward() * 0.75
		return
	if passive > 0:
		_burst = 0
		extra_vel = Vector3.ZERO
		return
	_think -= delta
	if _think <= 0.0:
		_think = 0.5
		_choose_target()
	if target == null:
		extra_vel = Vector3.ZERO
		return
	var to := flat_to(target.global_position)
	var d := to.length()
	_aim_turret(to, d, delta)
	if _ram_t > 0.0:
		_ramming(delta)
		return
	extra_vel = Vector3.ZERO
	_ram_cd -= delta
	var facing := forward().angle_to(to.normalized()) if d > 0.1 else 0.0
	if d > 4.0 and d < 16.0 and _ram_cd <= 0.0 and facing < 0.3:
		_ram_t = 1.2
		_ram_cd = randf_range(6.0, 9.0)
		_rammed.clear()
		Sfx.play("swing_heavy", global_position, 4.0, 0.45, 0.0)
		Game.say("The armored car is ramming!", Game.COL_BAD)
		warn_danger(0.4)
		return
	if d > 8.0:
		nav_move(target.global_position, 1.0, delta)
		_drive(move_dir, delta)
	else:
		face(to, 0.9, delta)
		move_dir = -forward() * 0.35 if d < 4.5 else Vector3.ZERO


## Vehicle steering: turn towards the wanted direction, roll forwards only
## when roughly facing it.
func _drive(wish: Vector3, delta: float) -> void:
	if wish.length() < 0.05:
		move_dir = Vector3.ZERO
		return
	face(wish, 1.3, delta)
	var along := forward().dot(wish.normalized())
	move_dir = forward() * clampf(along, 0.15, 1.0)


func _ramming(delta: float) -> void:
	_ram_t -= delta
	extra_vel = forward() * 11.0 * clampf(_ram_t / 0.3, 0.3, 1.0)
	for u in Game.units_near(global_position + forward() * 2.6, 2.6, -1, team):
		var id: int = u.get_instance_id()
		if _rammed.has(id):
			continue
		_rammed[id] = true
		u.take_hit({"damage": damage * 6.0 * Game.morale_mult(team), "kind": "knockdown",
			"dir": (flat_to(u.global_position).normalized() + forward()).normalized(), "force": 12.0,
			"source": self, "guard_break": true, "unblockable": true})
		Fx.hit_spark(u.global_position + Vector3(0, 1.0, 0), Color(1.0, 0.8, 0.5), true)
		Sfx.play("hit_heavy", u.global_position, -2.0, 0.8)
		Game.shake(0.3)
	if _ram_t <= 0.0:
		extra_vel = Vector3.ZERO


func _choose_target() -> void:
	var p := Game.player as Unit
	target = null
	if p and not p.dead and not p.unseen() and global_position.distance_to(p.global_position) < 70.0:
		target = p
	else:
		target = Game.nearest_unit(global_position, 30.0, Game.TEAM_REBEL) as Unit


func _aim_turret(to: Vector3, d: float, delta: float) -> void:
	if turret == null:
		return
	var local := to.rotated(Vector3.UP, -rotation.y)
	var want := atan2(local.x, local.z)
	_turret_yaw = rotate_toward(_turret_yaw, want, 1.8 * delta)
	turret.rotation.y = _turret_yaw
	_fire_cd -= delta
	if _burst > 0:
		_burst_t -= delta
		if _burst_t <= 0.0:
			_burst_t = 0.09
			_burst -= 1
			_shoot()
	elif _fire_cd <= 0.0 and d < 38.0 and absf(angle_difference(_turret_yaw, want)) < 0.2 \
			and Game.level and Game.level.line_clear(global_position, target.global_position):
		_burst = 8
		_fire_cd = randf_range(2.6, 3.8)
		if Sfx.stream("mg_burst") != null:
			Sfx.play("mg_burst", global_position + Vector3(0, 2.9, 0), 0.0, 1.0, 0.05, 0.2)


func _shoot() -> void:
	if target == null or not is_instance_valid(target):
		return
	var yaw := rotation.y + _turret_yaw
	var dir := Vector3(sin(yaw), 0.0, cos(yaw))
	var muzzle := global_position + Vector3(0, 2.95, 0) + dir * 2.45
	var aim := target.global_position + Vector3(0, 1.1, 0)
	aim += Vector3(randf_range(-0.9, 0.9), randf_range(-0.2, 0.4), randf_range(-0.9, 0.9))
	var b := Projectile.new()
	b.team = team
	b.damage = damage * Game.morale_mult(team)
	b.source = self
	get_parent().add_child(b)
	b.launch(muzzle, (aim - muzzle).normalized() * 55.0)
	Fx.muzzle_flash(muzzle)
	if Sfx.stream("mg_burst") == null:
		Sfx.play("gunshot", muzzle, -2.0, 1.35, 0.1, 0.05)


func _react(_kind: String, _dir: Vector3, _h: Dictionary) -> void:
	pass  # tons of steel: no flinching, no knockback


func _on_damaged(_h: Dictionary) -> void:
	Sfx.play("clang", global_position + Vector3(0, 1.5, 0), -10.0, randf_range(0.8, 1.1), 0.1, 0.12)
	var f := hp / max_hp
	_smoke.emitting = f < 0.6
	_smoke2.emitting = f < 0.3


## The engine dies, smoke pours out of both ends: it stands and waits for somebody to open it (Finisher).
func _on_broken() -> void:
	_burst = 0
	_ram_t = 0.0
	extra_vel = Vector3.ZERO
	velocity = Vector3.ZERO
	if _engine:
		_engine.stop()
	_smoke.emitting = true
	_smoke2.emitting = true
	Fx.explosion(global_position + Vector3(0, 1.8, 0) + forward() * 2.2, 0.45)
	Sfx.play("clang", global_position + Vector3(0, 1.5, 0), 0.0, 0.55, 0.05)


func _on_death(_h: Dictionary) -> void:
	_burst = 0
	extra_vel = Vector3.ZERO
	knock = Vector3.ZERO
	if _engine:
		_engine.stop()
	Sfx.loop3d(self, "fire_loop", -4.0, 35.0)
	Game.rumble(0.7, 1.0, 0.5)
	vy = minf(vy, 3.0)
	Game.add_ko(150)
	Fx.explosion(global_position, 1.8)
	Fx.explosion(global_position + forward() * 2.0, 1.0)
	var src: Unit = Game.player if is_instance_valid(Game.player) else null
	Combat.blast(src, global_position, 8.0, 160.0, "blast", 10.0, 10.0)
	Game.hitstop(0.12, 0.05)
	_smoke.emitting = true
	_smoke2.emitting = true
	var burn := Fx.make_flame_jet(1.2)
	burn.rotation_degrees.x = -90.0
	burn.position = Vector3(0, 2.6, 0)
	add_child(burn)
	burn.emitting = true
	var dark := StandardMaterial3D.new()
	dark.albedo_color = Color(0.05, 0.04, 0.04, 0.75)
	dark.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flash = 0.0
	_set_overlay(dark)
	if turret:
		var t := turret.create_tween()
		t.tween_property(turret, "position:y", 2.0, 0.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		t.parallel().tween_property(turret, "rotation:z", 0.6, 0.5)
		t.tween_property(turret, "position:y", 0.3, 0.4).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)


func _fade_out() -> void:
	await get_tree().create_timer(12.0, false).timeout
	if not is_instance_valid(self):
		return
	sinking = true
	var t := create_tween()
	t.tween_property(self, "position:y", -3.0, 3.0)
	t.tween_callback(queue_free)


## The crew bails out when the Directorate falls.
func vanish() -> void:
	if dead:
		return
	passive = 1


func _body_event() -> String:
	return ""
