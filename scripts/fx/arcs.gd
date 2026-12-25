class_name Arcs
extends Node3D
## Electricity: jagged bolts between two points (electric fences, the lance and the coils of Chief Engineer Strahl, lightning).
## A bolt is one ribbon that the shader bends, turns to the camera and lets jump to a new shape two dozen times a second; the
## nodes are used again and again. `strike` adds what belongs to a hit: a flash of blue light, sparks, the crack.

const POOL := 26
const SEGMENTS := 22
const BLUE := Color(0.55, 0.78, 1.0)
const SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled, skip_vertex_transform;
instance uniform vec3 from;
instance uniform vec3 to;
instance uniform vec4 shape = vec4(0.05, 0.35, 0.0, 1.0);     // half the width (m), how far it strays (m), a number of its own, how bright
uniform vec3 tint : source_color = vec3(0.55, 0.78, 1.0);
float hash(float n) {
	return fract(sin(n * 127.1) * 43758.5453) * 2.0 - 1.0;
}
void vertex() {
	float beat = floor(TIME * 24.0) * 3.7 + shape.z * 91.0;
	float t = UV.x;
	float cell = t * 11.0;
	float i = floor(cell);
	float f = fract(cell);
	vec3 a = vec3(hash(i + beat), hash(i + beat + 31.0), hash(i + beat + 67.0));
	vec3 b = vec3(hash(i + 1.0 + beat), hash(i + 1.0 + beat + 31.0), hash(i + 1.0 + beat + 67.0));
	vec3 off = mix(a, b, f) + 0.4 * vec3(hash(floor(t * 23.0) + beat * 1.3), hash(floor(t * 23.0) + beat * 1.7), 0.0);
	vec3 p = mix(from, to, t) + off * shape.y * sin(t * 3.14159);
	vec3 v = (VIEW_MATRIX * vec4(p, 1.0)).xyz;
	vec3 d = (VIEW_MATRIX * vec4(to - from, 0.0)).xyz;
	vec2 side = normalize(vec2(-d.y, d.x) + vec2(1e-4, 0.0));
	v.xy += side * (UV.y - 0.5) * 2.0 * shape.x * (1.0 + max(-v.z - 8.0, 0.0) * 0.045);
	VERTEX = v;
}
void fragment() {
	float r = abs(UV.y - 0.5) * 2.0;
	float core = smoothstep(0.30, 0.05, r);
	float glow = (1.0 - r) * (1.0 - r);
	ALBEDO = mix(tint * 1.5, vec3(3.2, 3.4, 3.6), core) * (core + glow * 0.6) * shape.w;
}
"""

static var _mesh: ArrayMesh
static var _mat: ShaderMaterial
static var _pool: Array = []
static var _next := 0


static func _make() -> void:
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	for i in SEGMENTS + 1:
		for s in 2:
			v.append(Vector3(float(i) / SEGMENTS, s, 0))
			uv.append(Vector2(float(i) / SEGMENTS, s))
	for i in SEGMENTS:
		var k := i * 2
		idx.append_array([k, k + 1, k + 2, k + 1, k + 3, k + 2])
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = v
	a[Mesh.ARRAY_TEX_UV] = uv
	a[Mesh.ARRAY_INDEX] = idx
	_mesh = ArrayMesh.new()
	_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	var sh := Shader.new()
	sh.code = SHADER
	_mat = ShaderMaterial.new()
	_mat.shader = sh


static func _take() -> MeshInstance3D:
	var host := Game.battle as Node
	if host == null or not is_instance_valid(host):
		return null
	if _mesh == null:
		_make()
	_pool = _pool.filter(func(q): return is_instance_valid(q))
	var m: MeshInstance3D
	if _pool.size() < POOL:
		m = MeshInstance3D.new()
		m.mesh = _mesh
		m.material_override = _mat
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.top_level = true
		m.custom_aabb = AABB(Vector3(-20, -20, -20), Vector3(40, 60, 40))
		m.set_meta("fx_temp", true)
		host.add_child(m)
		_pool.append(m)
	else:
		_next = (_next + 1) % _pool.size()
		m = _pool[_next]
	return m


## One bolt from a to b for `secs`. `wide`: half its width, `wild`: how far it strays from the straight line.
static func bolt(a: Vector3, b: Vector3, secs := 0.16, wide := 0.045, wild := -1.0, bright := 1.0) -> void:
	if Fx._cam_dist(a) > 85.0:
		return
	var m := _take()
	if m == null:
		return
	if m.has_meta("t") and is_instance_valid(m.get_meta("t")):
		(m.get_meta("t") as Tween).kill()
	m.global_position = (a + b) * 0.5
	m.visible = true
	m.set_instance_shader_parameter(&"from", a)
	m.set_instance_shader_parameter(&"to", b)
	var s := Vector4(wide, wild if wild >= 0.0 else clampf(a.distance_to(b) * 0.16, 0.08, 0.9), randf(), bright)
	m.set_instance_shader_parameter(&"shape", s)
	var t := m.create_tween()
	t.tween_interval(secs * 0.6)
	t.tween_method(func(k: float): m.set_instance_shader_parameter(&"shape", Vector4(s.x, s.y, s.z, s.w * k)), 1.0, 0.0, secs * 0.4)
	t.tween_callback(func(): m.visible = false)
	m.set_meta("t", t)


## A discharge from `a` into `b`: two bolts, a flash, sparks and the crack. `power` 1 is what an electric fence does.
static func strike(a: Vector3, b: Vector3, power := 1.0) -> void:
	for i in 2 + int(power > 1.5):
		bolt(a + Vector3(randf_range(-0.12, 0.12), 0, randf_range(-0.12, 0.12)), b, 0.2 + 0.06 * power, 0.04 + 0.022 * power, -1.0, 1.0)
	Fx.flash_light(b + Vector3(0, 0.4, 0), BLUE, 3.0 + 2.0 * power, 5.0 + 3.0 * power, 0.22)
	Fx.hit_spark(b, BLUE, power > 0.9)
	Sfx.event("arc_big" if power > 1.4 else "arc", b, 2.0 * (power - 1.0))


## Small arcs that crawl over somebody who has just been struck (or carries the current).
static func crawl(u: Node3D, secs: float, height := 1.7, wide := 0.45) -> void:
	var n := int(secs / 0.09)
	var t := u.create_tween()
	for i in n:
		t.tween_callback(func():
			var o := u.global_position
			var p := o + Vector3(randf_range(-wide, wide), randf_range(0.2, height), randf_range(-wide, wide))
			bolt(p, o + Vector3(randf_range(-wide, wide), randf_range(0.1, height), randf_range(-wide, wide)), 0.1, 0.022, 0.12, 0.9))
		t.tween_interval(0.09)
