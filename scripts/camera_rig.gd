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
	var goal := target.global_position + Vector3(0, height, 0)
	global_position = global_position.lerp(goal, 1.0 - exp(-14.0 * delta))
	rotation = Vector3(pitch, yaw, 0.0)
	spring.spring_length = lerpf(spring.spring_length, distance, 1.0 - exp(-4.0 * delta))
	cam.fov = lerpf(cam.fov, _fov_target, 1.0 - exp(-5.0 * delta))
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
