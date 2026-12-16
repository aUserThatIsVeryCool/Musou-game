class_name CameraRig
extends Node3D
## Third-person orbit camera: mouse / right stick, wall collision, screen shake.

var target: Node3D
var yaw := 0.0
var pitch := -0.36
var distance := 7.2
var height := 1.6
var sensitivity := 0.0032
var stick_speed := 2.6
var spring: SpringArm3D
var cam: Camera3D
var _shake := 0.0
var _fov_target := 62.0
var _punch := 0.0          # 0..1 zoom-in punch (officer kills), runs in real time
var _punch_hold := 0.0
var _punch_fov := 0.0
var _punch_dist := 0.0
var _last_t := -1.0


func _ready() -> void:
	top_level = true
	spring = SpringArm3D.new()
	spring.spring_length = distance
	spring.collision_mask = 1
	spring.margin = 0.4
	var s := SphereShape3D.new()
	s.radius = 0.35
	spring.shape = s
	add_child(spring)
	cam = Camera3D.new()
	cam.fov = 62.0
	cam.far = 400.0
	spring.add_child(cam)
	cam.current = true
	Game.shake_requested.connect(func(a: float): _shake = maxf(_shake, a))
	if target:
		global_position = target.global_position + Vector3(0, height, 0)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var s := sensitivity * Game.mouse_sensitivity
		yaw -= event.relative.x * s
		pitch -= event.relative.y * s * (-1.0 if Game.invert_y else 1.0)
		pitch = clampf(pitch, -1.15, 0.3)


func _process(delta: float) -> void:
	if target == null or not is_instance_valid(target):
		return
	var rs := Vector2(Input.get_joy_axis(0, JOY_AXIS_RIGHT_X), Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y))
	if rs.length() > 0.15:
		yaw -= rs.x * stick_speed * delta
		pitch = clampf(pitch - rs.y * stick_speed * 0.7 * delta * (-1.0 if Game.invert_y else 1.0), -1.15, 0.3)
	if Input.is_action_just_pressed("cam_reset") and target is Unit:
		var f: Vector3 = (target as Unit).forward()
		yaw = atan2(-f.x, -f.z)
	# lock-on: swing the camera round so the locked enemy stays in view
	var lt = target.get("lock_target")
	if lt != null and is_instance_valid(lt) and not lt.dead:
		var d: Vector3 = lt.global_position - target.global_position
		d.y = 0.0
		if d.length() > 1.5:
			yaw = lerp_angle(yaw, atan2(-d.x, -d.z), 1.0 - exp(-4.5 * delta))
			pitch = lerpf(pitch, clampf(-0.3 + 0.04 * (lt.global_position.y - target.global_position.y), -0.9, 0.2),
					1.0 - exp(-2.0 * delta))
	# follow where the hero is drawn (between physics steps), not the body: else it shakes on screen
	var at: Vector3 = target.visual_origin() if target.has_method("visual_origin") else target.global_position
	var goal := at + Vector3(0, height, 0)
	global_position = global_position.lerp(goal, 1.0 - exp(-14.0 * delta))
	rotation = Vector3(pitch, yaw, 0.0)
	# zoom and fov ease in real time, so a slow-motion zoom-in still reads
	var now := Game.clock()
	var rdt := clampf(now - _last_t, 0.0, 0.1) if _last_t >= 0.0 else delta
	_last_t = now
	if _punch_hold > 0.0:
		_punch_hold -= rdt
		_punch = move_toward(_punch, 1.0, rdt * 7.0)
	else:
		_punch = move_toward(_punch, 0.0, rdt * 2.2)
	var pe := _punch * _punch * (3.0 - 2.0 * _punch)
	spring.spring_length = lerpf(spring.spring_length, distance - _punch_dist * pe, 1.0 - exp(-4.0 * rdt))
	cam.fov = lerpf(cam.fov, _fov_target - _punch_fov * pe, 1.0 - exp(-5.0 * rdt))
	if _shake > 0.0:
		_shake = maxf(0.0, _shake - delta * 2.2)
		var a := _shake * _shake * 0.35
		cam.h_offset = randf_range(-a, a)
		cam.v_offset = randf_range(-a, a)
	else:
		cam.h_offset = 0.0
		cam.v_offset = 0.0


func flat_forward() -> Vector3:
	return Vector3(-sin(yaw), 0.0, -cos(yaw))


func flat_right() -> Vector3:
	return Vector3(cos(yaw), 0.0, -sin(yaw))


func set_zoom(dist: float, fov: float) -> void:
	distance = dist
	_fov_target = fov


## A short dramatic zoom towards the hero (e.g. when an officer falls).
func punch(fov_delta: float, dist_delta: float, hold: float) -> void:
	_punch_fov = fov_delta
	_punch_dist = dist_delta
	_punch_hold = hold
