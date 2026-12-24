class_name WeaponTrail
extends MeshInstance3D
## Glowing ribbon that follows the blade between two markers while `emitting`.
## The blade is sampled once per frame; between samples the ribbon is smoothed with a Catmull-Rom
## spline (so fast spins stay round even at a low frame rate). Older parts of the ribbon fade out and
## narrow towards the blade tip; the shader adds a white-hot edge along the tip.
## With `blood` > 0 (Gore: the hero's kills) the ribbon turns crimson and leaves a dark smear of blood.

const SUBDIV := 4              # spline points per frame sample

var base_node: Node3D
var tip_node: Node3D
var emitting := false
var lifetime := 0.16
var color := Color(1.0, 0.55, 0.25)
var taper := 0.7               # how much the ribbon narrows towards its tail (0 = not at all)
var strength := 1.0            # how bright it is
var inner := 0.0               # where on the blade it begins (0 the hilt .. 1 the tip)
var pure := 0.0                # 0: its edge is white-hot .. 1: it has the ribbon's own colour
var blood := 0.0:              # 0 the glowing ribbon .. 1 a dark red smear (see FxAssets "trail_blood")
	set(v):
		blood = clampf(v, 0.0, 1.0)
		if not is_inside_tree():
			return
		if blood > 0.004:
			if _blood_mat == null:
				_blood_mat = FxAssets.mat("trail_blood") as ShaderMaterial
			_blood_mat.set_shader_parameter("blood", blood)
			material_override = _blood_mat
		else:
			material_override = FxAssets.mat("trail")
var _blood_mat: ShaderMaterial
var _pts: Array = []           # [hilt, tip, time] samples, oldest first
var _im: ImmediateMesh


## A ribbon for `u` between two points that a bone of its skeleton carries (or the second one a bone of its own).
static func on_bone(u: Node3D, skeleton: Skeleton3D, bone: String, from: Vector3, to: Vector3, tip_bone := "") -> WeaponTrail:
	var ba := BoneAttachment3D.new()
	ba.bone_name = bone
	skeleton.add_child(ba)
	var base := Node3D.new()
	base.position = from
	ba.add_child(base)
	if tip_bone != "":
		ba = BoneAttachment3D.new()
		ba.bone_name = tip_bone
		skeleton.add_child(ba)
	var tip := Node3D.new()
	tip.position = to
	ba.add_child(tip)
	var t := WeaponTrail.new()
	t.base_node = base
	t.tip_node = tip
	u.add_child(t)
	return t


func _ready() -> void:
	top_level = true
	global_transform = Transform3D.IDENTITY
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_im = ImmediateMesh.new()
	mesh = _im
	material_override = FxAssets.mat("trail")
	extra_cull_margin = 16384.0


func _process(_delta: float) -> void:
	if base_node == null or not is_instance_valid(base_node) or tip_node == null or not is_instance_valid(tip_node):
		return
	var now := Game.clock()
	if emitting:
		var b := base_node.global_position
		var t := tip_node.global_position
		if _pts.size() > 0 and (_pts[_pts.size() - 1][1] as Vector3).distance_squared_to(t) < 0.0004:
			_pts[_pts.size() - 1] = [b, t, now]     # the blade barely moved: refresh the newest sample
		else:
			_pts.append([b, t, now])
	while _pts.size() > 0 and now - float(_pts[0][2]) > lifetime:
		_pts.pop_front()
	_im.clear_surfaces()
	var n := _pts.size()
	if n < 2:
		return
	_im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for i in n - 1:
		var p0: Array = _pts[maxi(i - 1, 0)]
		var p1: Array = _pts[i]
		var p2: Array = _pts[i + 1]
		var p3: Array = _pts[mini(i + 2, n - 1)]
		var len1 := ((p1[1] as Vector3) - (p1[0] as Vector3)).length()
		var len2 := ((p2[1] as Vector3) - (p2[0] as Vector3)).length()
		var steps := SUBDIV + (1 if i == n - 2 else 0)
		for k in steps:
			var f := float(k) / SUBDIV
			var b := _catmull(p0[0], p1[0], p2[0], p3[0], f)
			var t := _catmull(p0[1], p1[1], p2[1], p3[1], f)
			# keep the blade length: a spline through a fast arc would otherwise cut the corner
			var blade := t - b
			if blade.length_squared() > 1e-6:
				t = b + blade.normalized() * lerpf(len1, len2, f)
			var age := clampf((now - lerpf(float(p1[2]), float(p2[2]), f)) / lifetime, 0.0, 1.0)
			b = b.lerp(t, maxf(inner, age * taper))
			var a := (1.0 - age) * (1.0 - age) * 0.9 * strength
			_im.surface_set_color(Color(color.r, color.g, color.b, a))
			_im.surface_set_uv(Vector2(age, 0.0))
			_im.surface_set_uv2(Vector2(pure, 0.0))
			_im.surface_add_vertex(b)
			_im.surface_set_color(Color(color.r, color.g, color.b, a))
			_im.surface_set_uv(Vector2(age, 1.0))
			_im.surface_add_vertex(t)
	_im.surface_end()


## The direction the blade tip is moving in right now (ZERO if it is not moving or not emitting).
func tip_motion() -> Vector3:
	var n := _pts.size()
	if not emitting or n < 2:
		return Vector3.ZERO
	var d: Vector3 = (_pts[n - 1][1] as Vector3) - (_pts[n - 2][1] as Vector3)
	return d.normalized() if d.length_squared() > 1e-6 else Vector3.ZERO


## Night and dusk dim the smear like the other blood (Gore).
func set_tint(c: Color) -> void:
	if _blood_mat:
		_blood_mat.set_shader_parameter("tint", Vector3(c.r, c.g, c.b))


static func _catmull(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, f: float) -> Vector3:
	return p1.cubic_interpolate(p2, p0, p3, f)
