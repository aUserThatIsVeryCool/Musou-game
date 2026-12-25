class_name CameraRig
extends Node3D
## Third-person orbit camera: mouse / right stick, wall collision, screen shake.
##
## Framing: a low, slightly long lens, the hero in the lower half of the picture, so the streets, the
## house fronts, the skyline and the sky fill the frame rather than the paving under the hero's feet.
## Left alone for a while, the camera tilts back to that height on its own while the hero runs.
## Walls, posts and people right in front of the lens fade out (dithered, see Level / CharShading).

## The resting tilt (radians, negative = looking down), field of view and distance.
const BASE_PITCH := -0.2
const BASE_FOV := 55.0
const BASE_DIST := 7.8
## The point the camera looks at, above the hero's feet: above the head, so the hero sits low.
const BASE_HEIGHT := 2.05
## Seconds without vertical camera input before it tilts back, and how fast (radians per second).
const RECENTER_AFTER := 3.0
const RECENTER_SPEED := 0.35
## Anything closer to the lens than NEAR_FADE.y fades out, fully gone at NEAR_FADE.x (metres).
const NEAR_FADE := Vector2(1.2, 3.4)

## Shader code for the near fade, shared by the props' detail shader (Level) and the characters
## (CharShading): screen-door dithering through the alpha-scissor path, so it stays in the opaque pass.
## (A plain early `discard` breaks the texture filtering of the pixels next to the holes on Vulkan.)
## `cam_near_fade` (global) is 1 only while this camera is the one in use - cut-scene close-ups and
## photo mode keep everything solid.
const NEAR_FADE_GLSL := """
	{
		float nf_a = 1.0;
		if (cam_near_fade > 0.5%s) {
			float nf_k = smoothstep(%.2f, %.2f, length(VERTEX));
			nf_a = step(fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715)))), nf_k);
		}
		ALPHA = nf_a;
		ALPHA_SCISSOR_THRESHOLD = 0.5;
	}
"""

var target: Node3D
var yaw := 0.0
var pitch := BASE_PITCH
var distance := BASE_DIST
var height := BASE_HEIGHT
var _pitch_idle := 0.0      # seconds since the player last tilted the camera
var _near_on := false
var sensitivity := 0.0032
var stick_speed := 2.6
var spring: SpringArm3D
var cam: Camera3D
var _shake := 0.0
var _fov_target := BASE_FOV
var _punch := 0.0          # 0..1 zoom-in punch (officer kills), runs in real time
var _punch_hold := 0.0
var _punch_fov := 0.0
var _punch_dist := 0.0
var _last_t := -1.0
var _going_over := 0.0     # seconds of a softer pan: the player has the other fighter in their hands now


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
	cam.fov = BASE_FOV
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
		if absf(event.relative.y) > 0.5:
			_pitch_idle = 0.0


func _process(delta: float) -> void:
	_update_near_fade()
	if target == null or not is_instance_valid(target):
		return
	var rs := Vector2(Input.get_joy_axis(0, JOY_AXIS_RIGHT_X), Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y))
	if rs.length() > 0.15:
		yaw -= rs.x * stick_speed * delta
		pitch = clampf(pitch - rs.y * stick_speed * 0.7 * delta * (-1.0 if Game.invert_y else 1.0), -1.15, 0.3)
		if absf(rs.y) > 0.15:
			_pitch_idle = 0.0
	# left alone, the camera tilts back to its resting height while the hero is on the move
	_pitch_idle += delta
	if _pitch_idle > RECENTER_AFTER and target is Unit and (target as Unit).velocity.length() > 1.5:
		pitch = move_toward(pitch, BASE_PITCH, RECENTER_SPEED * delta)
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
			pitch = lerpf(pitch, clampf(BASE_PITCH - 0.06 + 0.04 * (lt.global_position.y - target.global_position.y), -0.9, 0.2),
					1.0 - exp(-2.0 * delta))
	# follow where the hero is drawn (between physics steps), not the body: else it shakes on screen
	var at: Vector3 = target.visual_origin() if target.has_method("visual_origin") else target.global_position
	var goal := at + Vector3(0, height, 0)
	_going_over = maxf(_going_over - delta, 0.0)
	global_position = global_position.lerp(goal, 1.0 - exp(-lerpf(14.0, 6.0, _going_over / GO_OVER) * delta))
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


## The near-fade code for a shader's fragment() (it needs `global uniform float cam_near_fade;`).
## `extra` is one more condition, e.g. " && near_fade > 0.5" (the hero never fades).
static func near_fade_code(extra := "") -> String:
	return NEAR_FADE_GLSL % [extra, NEAR_FADE.x, NEAR_FADE.y]


## Registers the near-fade switch for the shaders (once; before any of them compiles). Off by default.
static func register_globals() -> void:
	if _globals_done:
		return
	_globals_done = true
	RenderingServer.global_shader_parameter_add(&"cam_near_fade", RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.0)


static var _globals_done := false
static var _xray: ShaderMaterial


## The stencil value of the pixels where the hero is in plain view (CharShading.mark_hero).
const HERO_STENCIL := 1

## The hero seen through whatever stands in front of them (soldiers in a crowd, a post): a faint
## silhouette, drawn only where the hero is hidden (no part of the hero in plain view on that pixel),
## and only through the play camera.
const XRAY_SHADER := """
shader_type spatial;
render_mode unshaded, depth_test_disabled, depth_draw_never, cull_back, blend_mix, shadows_disabled;
stencil_mode read, compare_not_equal, 1;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform vec4 color : source_color = vec4(1.0, 0.55, 0.25, 0.45);
global uniform float cam_near_fade;

void fragment() {
	float scene = fx_scene_z(texture(depth_tex, SCREEN_UV).r, SCREEN_UV, INV_PROJECTION_MATRIX);
	if (cam_near_fade < 0.5 || -VERTEX.z < scene + 0.25) {
		discard;   // the hero is in plain view here
	}
	float rim = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	ALBEDO = color.rgb;
	ALPHA = color.a * mix(0.1, 1.0, rim * rim * rim);   // a glowing outline, barely filled
}
"""


## The material for the hero's silhouette (MeshInstance3D.material_overlay).
static func xray_material() -> ShaderMaterial:
	if _xray == null:
		register_globals()
		var sh := Shader.new()
		sh.code = FxAssets.with_depth(XRAY_SHADER)
		_xray = ShaderMaterial.new()
		_xray.shader = sh
	return _xray


func _update_near_fade() -> void:
	var on := cam.current and not Game.cinematic and not PhotoMode.active
	if on != _near_on:
		_near_on = on
		register_globals()
		RenderingServer.global_shader_parameter_set(&"cam_near_fade", 1.0 if on else 0.0)


func _exit_tree() -> void:
	if _near_on:
		_near_on = false
		RenderingServer.global_shader_parameter_set(&"cam_near_fade", 0.0)


func flat_forward() -> Vector3:
	return Vector3(-sin(yaw), 0.0, -cos(yaw))


func flat_right() -> Vector3:
	return Vector3(cos(yaw), 0.0, -sin(yaw))


const GO_OVER := 0.45

## From one fighter to the other (Duo): the same view, in one quick sweep.
func go_over_to(who: Node3D) -> void:
	target = who
	_going_over = GO_OVER


## Back to the normal framing (after the Fury pull-back).
func reset_zoom() -> void:
	set_zoom(BASE_DIST, BASE_FOV)


func set_zoom(dist: float, fov: float) -> void:
	distance = dist
	_fov_target = fov


## A short dramatic zoom towards the hero (e.g. when an officer falls).
func punch(fov_delta: float, dist_delta: float, hold: float) -> void:
	_punch_fov = fov_delta
	_punch_dist = dist_delta
	_punch_hold = hold
