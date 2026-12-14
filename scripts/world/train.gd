class_name ArmouredTrain
extends Node3D
## The Directorate's armoured train in Kaldor's rail yard: a locomotive pushing three armoured wagons up
## and down one track, with a pause at each end. Whoever stands on the track when it comes through -
## soldier, rebel or hero - is flung aside. Once the Rail Depot falls the rebels throw the points and the
## train stops where it stands (its wagons stay as cover). The same machinery drives Radio Kaldor's
## armoured tram along the tram street (setup_tram): its track runs along x instead of z.

const CARS := 4
const CAR_LEN := 10.6         # spacing of the cars along the track
const SPEED := 5.5
const PAUSE := 6.0
const HALF_W := 1.7           # half the width of the cars

var level: Node
var x := 0.0                  # the track's fixed coordinate (x; z for a track along x)
var z_min := 0.0              # lowest position of the train's rear end along the track
var z_max := 0.0              # highest position of its front end
var head := 0.0               # position of the low end along the track
var dir := 1.0                # +1 rolling towards z_max, -1 back
var along_x := false          # the track runs along x (a tram street) instead of z
var cars := CARS
var car_len := CAR_LEN
var speed := SPEED
var stopped := false
var _pause := 3.0
var _cars: Array[Node3D] = []
var _body: AnimatableBody3D
var _engine: AudioStreamPlayer3D
var _smoke: CPUParticles3D
var _lamp: SpotLight3D
var _hit: Dictionary = {}     # instance id -> time it was last flung (no double hits)


func setup(lvl: Node, track_x: float, from_z: float, to_z: float) -> void:
	var loco: String = "armored_loco" if ResourceLoader.exists("res://assets/models/armored_loco.glb") else "rail_wagon"
	var models: Array = [loco]
	for i in CARS - 1:
		models.append("rail_wagon")
	_build(lvl, track_x, from_z, to_z, models, true)


## A tram of `n` cars on a street track along x at z = track_z, running between x_from and x_to.
func setup_tram(lvl: Node, track_z: float, x_from: float, x_to: float, n := 2) -> void:
	along_x = true
	car_len = 12.4
	speed = 6.5
	var models: Array = []
	for i in n:
		models.append("tram")
	_build(lvl, track_z, x_from, x_to, models, false)


func _build(lvl: Node, track: float, from: float, to: float, models: Array, smoke: bool) -> void:
	level = lvl
	x = track
	z_min = from
	z_max = to
	head = z_min
	cars = models.size()
	rotation.y = PI * 0.5 if along_x else 0.0   # local +z runs along the track
	for i in cars:
		var n: Node3D = level.scene(models[i]).instantiate()
		add_child(n)
		level.surface_detail(n)
		n.rotation.y = PI * 0.5
		_cars.append(n)
	# one moving collision box round the whole train
	_body = AnimatableBody3D.new()
	_body.collision_layer = 1
	_body.sync_to_physics = false
	add_child(_body)
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(HALF_W * 2.0, 3.8, cars * car_len - 0.6)
	cs.shape = bs
	cs.position = Vector3(0, 1.9, 0)
	_body.add_child(cs)
	# a headlight at each end (only the leading one burns) and smoke from the locomotive
	_lamp = SpotLight3D.new()
	_lamp.light_color = Color(1.0, 0.9, 0.7)
	_lamp.light_energy = 3.0
	_lamp.spot_range = 26.0
	_lamp.spot_angle = 24.0
	_lamp.shadow_enabled = false
	add_child(_lamp)
	_smoke = CPUParticles3D.new()
	_smoke.amount = 14
	_smoke.lifetime = 3.0
	_smoke.mesh = FxAssets.quad("smoke_far", 1.6)
	_smoke.direction = Vector3(0, 1, 0)
	_smoke.spread = 15.0
	_smoke.initial_velocity_min = 2.0
	_smoke.initial_velocity_max = 3.0
	_smoke.gravity = Vector3(0.4, 0.5, 0)
	_smoke.scale_amount_min = 0.8
	_smoke.scale_amount_max = 1.8
	var g := Gradient.new()
	g.set_color(0, Color(0.16, 0.15, 0.15, 0.5))
	g.set_color(1, Color(0.3, 0.29, 0.29, 0.0))
	_smoke.color_ramp = g
	_smoke.local_coords = false
	_smoke.add_to_group("quality_particles")
	_smoke.set_meta("base_amount", _smoke.amount)
	_smoke.emitting = smoke
	add_child(_smoke)
	_engine = Sfx.loop3d(self, "engine_loop", -6.0, 50.0, 9.0)
	if _engine:
		_engine.pitch_scale = 0.6
	_place()


func length() -> float:
	return cars * car_len


## World position of a point given across and along the track.
func _world(across: float, along: float) -> Vector3:
	return Vector3(along, 0, across) if along_x else Vector3(across, 0, along)


func _place() -> void:
	var l := length()
	position = _world(x, head + l * 0.5)
	for i in _cars.size():
		_cars[i].position = Vector3(0, 0, -l * 0.5 + car_len * (i + 0.5))
	if _body:
		_body.global_position = global_position
	var front := -1.0 if dir < 0.0 else 1.0
	_lamp.position = Vector3(0, 2.4, front * l * 0.5)
	_lamp.rotation = Vector3(-0.15, 0.0 if front < 0.0 else PI, 0)
	_smoke.position = Vector3(0, 4.2, -l * 0.5 + car_len * 0.35)


## The rebels hold the points: the train stops for good.
func stop() -> void:
	if stopped:
		return
	stopped = true
	_smoke.emitting = false
	_lamp.visible = false
	if _engine:
		_engine.stop()
	Sfx.play("clang", global_position, 0.0, 0.6, 0.0)


func _physics_process(delta: float) -> void:
	if stopped or level == null or Game.cinematic:
		return
	if _pause > 0.0:
		_pause -= delta
		if _pause <= 0.0:
			Sfx.play("whistle", _world(x, head + length() * (0.5 + dir * 0.5)) + Vector3(0, 4, 0), 2.0,
					0.7 if not along_x else 1.3, 0.0)
		return
	head += dir * speed * delta
	if head <= z_min:
		head = z_min
		dir = 1.0
		_pause = PAUSE
	elif head + length() >= z_max:
		head = z_max - length()
		dir = -1.0
		_pause = PAUSE
	_place()
	_fling()


## Anyone on the track where the train is now is thrown off it.
func _fling() -> void:
	var now := Game.clock()
	var mid := _world(x, head + length() * 0.5)
	for u in Game.units_near(mid, length() * 0.5 + 2.0):
		if not is_instance_valid(u) or u.dead:
			continue
		var p: Vector3 = u.global_position
		var across: float = p.z if along_x else p.x
		var along: float = p.x if along_x else p.z
		if absf(across - x) > HALF_W + 0.6 or along < head - 0.8 or along > head + length() + 0.8:
			continue
		var id: int = u.get_instance_id()
		if now - float(_hit.get(id, -10.0)) < 1.0:
			continue
		_hit[id] = now
		var side := signf(across - x)
		if side == 0.0:
			side = 1.0 if randf() < 0.5 else -1.0
		var away := _world(side, dir * 0.6).normalized()
		var dmg: float = 90.0 if u == Game.player else 260.0
		u.take_hit({"damage": dmg, "kind": "launch", "dir": away, "force": 9.0, "lift": 5.0, "source": null,
			"guard_break": true})
		Sfx.play("hit_heavy", p + Vector3(0, 1, 0), 0.0, 0.7)
		Fx.dust(p, 0.8)
