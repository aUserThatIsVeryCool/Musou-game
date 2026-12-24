class_name BodyLife
extends SkeletonModifier3D
## What a body does on top of its clips, near the camera only: the head follows whoever matters, and a blow that does not
## stop somebody (plate, a boss in the middle of his attack) still goes through the body.

const TURN := 1.15               # radians the head turns at most, to a side ...
const NOD := 0.55                # ... up and down
const QUICK := 7.0               # how fast the eyes get there (per second)
const SPRING := 20.0             # the jolt: how stiff (radians a second) ...
const DAMP := 0.32               # ... and how soon it dies down (1: at once)
const SHARE := {"spine": 0.45, "chest": 0.75, "neck": -0.35, "head": -0.55}   # who takes how much of it (the head lags behind)

var unit: Unit
var at := Vector3.INF            # what the head looks at (a place in the world), INF: nothing
var _w := 0.0
var _yaw := 0.0
var _pitch := 0.0
var _neck := -1
var _head := -1
var _chest := -1
var _bones: Array = []           # [bone, share]
var _jolt := Vector3.ZERO        # how far the trunk is thrown out of its pose (pitch, turn, roll) ...
var _jolt_v := Vector3.ZERO      # ... and how fast


static func add(u: Unit) -> BodyLife:
	if u.skeleton == null or u.skeleton.find_bone("chest") < 0 or u.skeleton.find_bone("head") < 0:
		return null
	var b := BodyLife.new()
	b.name = "BodyLife"
	b.unit = u
	b._neck = u.skeleton.find_bone("neck")
	b._head = u.skeleton.find_bone("head")
	b._chest = u.skeleton.find_bone("chest")
	for n in SHARE:
		var i := u.skeleton.find_bone(n)
		if i >= 0:
			b._bones.append([i, float(SHARE[n])])
	u.skeleton.add_child(b)
	b.active = false
	return b


## A blow from outside that throws the trunk towards `dir` (in the world), power 1: a heavy one.
func jolt(dir: Vector3, power: float) -> void:
	var f := dir.dot(unit.forward())
	var s := dir.dot(unit.global_basis.x)
	_jolt_v += Vector3(f * 5.2, s * 1.6 + randf_range(-0.8, 0.8), -s * 4.6) * power
	_jolt_v = _jolt_v.limit_length(9.0)
	active = true


func busy() -> bool:
	return _w > 0.01 or _jolt.length_squared() > 1e-5 or _jolt_v.length_squared() > 1e-3


func _process_modification_with_delta(delta: float) -> void:
	var sk := get_skeleton()
	if sk == null or unit == null or delta <= 0.0:
		return
	var dt := minf(delta, 0.05)
	_gaze(sk, dt)
	# a damped spring, in small steps
	if _jolt.length_squared() < 1e-6 and _jolt_v.length_squared() < 1e-4:
		return
	var n := maxi(1, ceili(dt / 0.012))
	for i in n:
		var h := dt / n
		_jolt_v += (-_jolt * SPRING * SPRING - _jolt_v * 2.0 * DAMP * SPRING) * h
		_jolt += _jolt_v * h
	for b in _bones:
		var e: Vector3 = _jolt * float(b[1])
		var q := Quaternion.from_euler(Vector3(e.x, e.y, e.z))
		sk.set_bone_pose_rotation(b[0], (sk.get_bone_pose_rotation(b[0]) * q).normalized())


func _gaze(sk: Skeleton3D, dt: float) -> void:
	var want := 0.0
	var y := 0.0
	var p := 0.0
	if at != Vector3.INF:
		var chest := sk.global_transform * sk.get_bone_global_pose(_chest)
		var eyes := (sk.global_transform * sk.get_bone_global_pose(_head)).origin
		var d := chest.basis.orthonormalized().inverse() * (at - eyes)
		y = atan2(d.x, d.z)
		p = -atan2(d.y, Vector2(d.x, d.z).length())
		if absf(y) < 2.0:
			want = 0.85 * (1.0 - smoothstep(1.3, 2.0, absf(y)))
			y = clampf(y, -TURN, TURN)
			p = clampf(p, -NOD, NOD)
	var k := 1.0 - exp(-QUICK * dt)
	_w = lerpf(_w, want, 1.0 - exp(-5.0 * dt))
	if want > 0.0:
		if _w < 0.05:
			_yaw = y
			_pitch = p
		_yaw = lerpf(_yaw, y, k)
		_pitch = lerpf(_pitch, p, k)
	if _w < 0.01:
		return
	if _neck >= 0:
		sk.set_bone_pose_rotation(_neck, sk.get_bone_pose_rotation(_neck).slerp(Quaternion.from_euler(Vector3(_pitch * 0.38, _yaw * 0.38, 0.0)), _w))
	sk.set_bone_pose_rotation(_head, sk.get_bone_pose_rotation(_head).slerp(Quaternion.from_euler(Vector3(_pitch * 0.62, _yaw * 0.62, 0.0)), _w))
