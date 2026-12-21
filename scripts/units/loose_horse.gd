class_name LooseHorse
extends Node3D
## A riderless horse after its rider was thrown (MountedPolice): it rears, bolts away from the fight
## for about 25 m and fades out. Only scenery: nothing can hit it and it hits nothing.

const RUN := 25.0
const SPEED := 10.0

var _dir := Vector3.FORWARD
var _left := RUN
var _t := 0.0
var _anim: AnimationPlayer
var _model: Node3D
var _gallop: AudioStreamPlayer3D
var _rear := true


## `away`: the blow that threw the rider; the horse bolts that way, off to one side. `rear`: it rears
## first (not when it has just reared in the rider's fall).
static func bolt(parent: Node, pos: Vector3, yaw: float, away: Vector3, rear := true) -> LooseHorse:
	var h := LooseHorse.new()
	h._rear = rear
	away.y = 0.0
	if away.length() < 0.1:
		away = Vector3(sin(yaw), 0, cos(yaw))
	h._dir = away.normalized().rotated(Vector3.UP, randf_range(-0.5, 0.5))
	h.position = pos
	h.rotation.y = yaw
	parent.add_child(h)
	return h


func _ready() -> void:
	var name_ := "horse" if ResourceLoader.exists("res://assets/models/horse.glb") else "mounted_police"
	_model = Game.model(name_).instantiate()
	CharShading.apply(_model)
	add_child(_model)
	_anim = _model.find_child("AnimationPlayer", true, false)
	if not _rear:
		_t = 0.55   # straight into the gallop
		if _anim and _anim.has_animation("idle"):
			_anim.play("idle", 0.0)
	elif _anim and _anim.has_animation("rear"):
		_anim.play("rear", 0.1)
	_gallop = Sfx.loop3d(self, "horse_gallop_loop", -2.0, 60.0, 9.0, false)


func _physics_process(delta: float) -> void:
	_t += delta
	if _t < 0.7:
		return   # rears first
	if _anim and _anim.current_animation != "gallop" and _anim.has_animation("gallop"):
		_anim.get_animation("gallop").loop_mode = Animation.LOOP_LINEAR
		_anim.play("gallop", 0.2)
		if _gallop:
			_gallop.play()
	var want := atan2(_dir.x, _dir.z)
	rotation.y += clampf(wrapf(want - rotation.y, -PI, PI), -2.5 * delta, 2.5 * delta)
	var fwd := Vector3(sin(rotation.y), 0, cos(rotation.y))
	var step := fwd * SPEED * delta
	if Game.level and not Game.level.is_open(global_position + fwd * 2.0):
		_dir = _dir.rotated(Vector3.UP, 1.2 * delta * 4.0)   # wheels away from a wall
	else:
		global_position += step
	_left -= step.length()
	if _left <= 0.0 or _t > 6.0:
		set_physics_process(false)
		if _gallop:
			_gallop.stop()
		var tw := create_tween()
		tw.tween_property(self, "scale", Vector3.ONE * 0.01, 0.6).set_delay(0.2)
		tw.tween_callback(queue_free)
