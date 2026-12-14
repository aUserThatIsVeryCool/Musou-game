class_name WeaponTrail
extends MeshInstance3D
## Ribbon that follows the blade between two markers while `emitting`.

var base_node: Node3D
var tip_node: Node3D
var emitting := false
var lifetime := 0.14
var color := Color(1.0, 0.55, 0.25)
var _pts: Array = []
var _im: ImmediateMesh


func _ready() -> void:
	top_level = true
	global_transform = Transform3D.IDENTITY
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_im = ImmediateMesh.new()
	mesh = _im
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.vertex_color_use_as_albedo = true
	material_override = mat
	extra_cull_margin = 16384.0


func _process(_delta: float) -> void:
	if base_node == null or not is_instance_valid(base_node):
		return
	var now := Time.get_ticks_msec() / 1000.0
	if emitting:
		var b := base_node.global_position
		var t := tip_node.global_position
		if _pts.size() > 0:
			# add an interpolated sample so fast spins stay smooth
			var last: Array = _pts[_pts.size() - 1]
			var mid_b: Vector3 = (last[0] + b) * 0.5
			var mid_t: Vector3 = ((last[1] - last[0]) + (t - b)) * 0.5
			mid_t = mid_b + mid_t.normalized() * (t - b).length()
			_pts.append([mid_b, mid_t, now - 0.004])
		_pts.append([b, t, now])
	while _pts.size() > 0 and now - float(_pts[0][2]) > lifetime:
		_pts.pop_front()
	_im.clear_surfaces()
	if _pts.size() < 2:
		return
	_im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	var n := _pts.size()
	for i in n:
		var a := float(i) / float(n - 1)
		var c := Color(color.r, color.g, color.b, a * a * 0.85)
		_im.surface_set_color(Color(c.r, c.g, c.b, c.a * 0.25))
		_im.surface_add_vertex(_pts[i][0])
		_im.surface_set_color(c)
		_im.surface_add_vertex(_pts[i][1])
	_im.surface_end()
