class_name Gulls
extends Node3D
## Gulls over the harbour: they sail round in wide circles that drift about over the basins, beat their wings a few times
## now and then, and cry. A bang sends them up and away for a while. All of them are one MultiMesh; the wing beat is done
## in the shader.

const BIRD := """
shader_type spatial;
render_mode cull_disabled;
varying vec4 part;                   // r beak and feet, g along the wing, b head and tail (white)
varying float shade;
void vertex() {
	float beat = INSTANCE_CUSTOM.y * TAU;
	float flap = INSTANCE_CUSTOM.x;                 // 0 sailing, 1 beating its wings
	float r = abs(VERTEX.x);
	part = COLOR;
	shade = INSTANCE_CUSTOM.z;
	if (COLOR.g > 0.0) {
		// the inner wing rises, the outer one droops a little: an M from the front
		float up = 0.2 + sin(TIME * 8.5 + beat) * 0.62 * flap;
		float out_ = -0.16 + sin(TIME * 8.5 + beat - 0.8) * 0.75 * flap;
		float elbow = min(r, 0.3);
		float rest_ = max(r - 0.3, 0.0);
		float side = sign(VERTEX.x);
		VERTEX.x = side * (elbow * cos(up) + rest_ * cos(out_));
		VERTEX.y += elbow * sin(up) + rest_ * sin(out_);
	}
}
void fragment() {
	vec3 white = vec3(0.8, 0.82, 0.83) * mix(0.9, 1.05, shade);
	vec3 back = vec3(0.4, 0.45, 0.5) * mix(0.9, 1.1, shade);
	float wing = smoothstep(0.0, 0.05, part.g);
	vec3 tone = mix(white, FRONT_FACING ? back : white * 0.92, wing);
	tone = mix(tone, vec3(0.04, 0.045, 0.05), smoothstep(0.8, 0.86, part.g) * (1.0 - smoothstep(0.965, 0.98, part.g)));
	ALBEDO = mix(tone, vec3(0.78, 0.5, 0.08), part.r);
	ROUGHNESS = 0.75;
	SPECULAR = 0.2;
	BACKLIGHT = vec3(0.25) * wing;       // the sun shines through the wings
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
"""

static var _mesh: ArrayMesh
static var _mat: ShaderMaterial

var gulls: Array = []             # {c, to, r, w, a, h, beat, flap, rest, fear}
var _mm := MultiMesh.new()
var _areas: Array = []
var _rng := RandomNumberGenerator.new()
var _cry := 4.0


## `areas`: rectangles (x, z) over which they circle; `n`: how many.
func build(areas: Array, n: int, seed_: int) -> void:
	name = "Gulls"
	add_to_group("birds")
	_rng.seed = seed_
	_areas = areas
	n = [n / 2, n, n][clampi(Settings.quality, 0, 2)]
	_mm.transform_format = MultiMesh.TRANSFORM_3D
	_mm.use_custom_data = true
	_mm.mesh = mesh()
	_mm.instance_count = n
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = _mm
	mi.material_override = _mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(Vector3(-400, -10, -400), Vector3(800, 120, 800))
	add_child(mi)
	for i in n:
		var c := _place(i)
		gulls.append({"c": c, "to": c, "r": _rng.randf_range(7.0, 17.0), "w": (1.0 if i % 2 else -1.0) * _rng.randf_range(5.0, 7.5),
			"a": _rng.randf() * TAU, "h": _rng.randf_range(6.0, 17.0), "beat": _rng.randf(), "shade": _rng.randf(), "flap": 0.0,
			"rest": _rng.randf_range(0.0, 6.0), "fear": 0.0})


func _place(i: int) -> Vector3:
	var a: Rect2 = _areas[i % _areas.size()]
	return Vector3(_rng.randf_range(a.position.x, a.end.x), 0.0, _rng.randf_range(a.position.y, a.end.y))


## Something loud: they go up and away from it for a while.
func bang(at: Vector3, r := 30.0) -> void:
	for g in gulls:
		var away: Vector3 = _at(g) - at
		away.y = 0.0
		if away.length() < r + 12.0:
			g.fear = 1.0
			g.to = (g.c as Vector3) + away.normalized() * 24.0


func _at(g: Dictionary) -> Vector3:
	return (g.c as Vector3) + Vector3(cos(g.a) * g.r, g.h + sin(float(g.a) * 1.7 + float(g.beat) * TAU) * 1.3, sin(g.a) * g.r * 0.75)


func _process(delta: float) -> void:
	for i in gulls.size():
		var g: Dictionary = gulls[i]
		g.fear = move_toward(g.fear, 0.0, delta / 9.0)
		var speed: float = g.w * (1.0 + 0.8 * float(g.fear))
		g.a = fposmod(float(g.a) + speed / float(g.r) * delta, TAU)
		var c: Vector3 = g.c
		c = c.move_toward(g.to, (1.1 + 5.0 * float(g.fear)) * delta)
		c.y = lerpf(c.y, 14.0 * float(g.fear), 1.0 - exp(-0.9 * delta))
		if Vector2(c.x - g.to.x, c.z - g.to.z).length() < 1.0:
			g.to = _place(i)
		g.c = c
		g.rest = float(g.rest) - delta
		if g.rest < -1.6:                          # a few strokes, then it sails on
			g.rest = _rng.randf_range(2.5, 8.0)
		g.flap = move_toward(g.flap, 1.0 if g.rest < 0.0 or float(g.fear) > 0.25 else 0.0, delta * 2.5)
		var ahead := Vector3(-sin(g.a) * g.r, 0.0, cos(g.a) * g.r * 0.75) * signf(speed)
		var basis_ := Basis(Vector3.UP, atan2(ahead.x, ahead.z)) * Basis(Vector3.BACK, 0.42 * signf(speed)) \
				* Basis(Vector3.RIGHT, -0.25 * float(g.fear))
		_mm.set_instance_transform(i, Transform3D(basis_, _at(g)))
		_mm.set_instance_custom_data(i, Color(g.flap, g.beat, g.shade, 0.0))
	_cry -= delta
	if _cry <= 0.0:
		_cry = _rng.randf_range(3.5, 11.0)
		var cam := get_viewport().get_camera_3d()
		if cam and not gulls.is_empty():
			var near := gulls.filter(func(q): return _at(q).distance_to(cam.global_position) < 70.0)
			if not near.is_empty():
				Sfx.event("gull", _at(near[_rng.randi() % near.size()]))


## A herring gull, 1.35 m from tip to tip, looking along +z. Vertex colours: r beak, g along the wing (0.01 at the shoulder ..
## 1 at the tip), b unused.
static func mesh() -> ArrayMesh:
	if _mesh:
		return _mesh
	var sh := Shader.new()
	sh.code = BIRD
	_mat = ShaderMaterial.new()
	_mat.shader = sh
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	# body: rings along z  [z, y, half width, half height, beak]
	var rings := [[-0.3, 0.0, 0.07, 0.006, 0.0], [-0.2, 0.0, 0.045, 0.028, 0.0], [-0.08, 0.0, 0.07, 0.065, 0.0], [0.06, 0.0, 0.075, 0.075, 0.0],
		[0.16, 0.012, 0.05, 0.053, 0.0], [0.22, 0.03, 0.038, 0.04, 0.0], [0.265, 0.03, 0.02, 0.022, 0.0], [0.268, 0.027, 0.012, 0.013, 1.0], [0.33, 0.016, 0.003, 0.005, 1.0]]
	var sides := 8
	for i in rings.size() - 1:
		for k in sides:
			for c in [[0, 0], [1, 1], [1, 0], [0, 0], [0, 1], [1, 1]]:
				var r: Array = rings[i + c[0]]
				var a: float = TAU * float(k + c[1]) / sides
				var n := Vector3(sin(a), cos(a), 0.0)
				st.set_color(Color(maxf(rings[i][4], 0.0), 0.0, 0.0))
				st.set_normal(n)
				st.add_vertex(Vector3(n.x * r[2], r[1] + n.y * r[3], r[0]))
	for s in [-1.0, 1.0]:                       # wings: shoulder - elbow - wrist - tip  [x, front z, back z, along]
		var out := [[0.05, 0.1, -0.09, 0.01], [0.3, 0.135, -0.07, 0.42], [0.46, 0.07, -0.085, 0.68], [0.6, -0.03, -0.12, 0.9], [0.68, -0.13, -0.15, 1.0]]
		for i in out.size() - 1:
			var p: Array = out[i]
			var q: Array = out[i + 1]
			var v := [Vector3(s * p[0], 0.04, p[1]), Vector3(s * p[0], 0.03, p[2]), Vector3(s * q[0], 0.04, q[1]), Vector3(s * q[0], 0.03, q[2])]
			var g := [p[3], p[3], q[3], q[3]]
			for k in ([0, 1, 2, 2, 1, 3] if s < 0.0 else [0, 2, 1, 2, 3, 1]):
				st.set_color(Color(0.0, g[k], 0.0))
				st.set_normal(Vector3.UP)
				st.add_vertex(v[k])
	_mesh = st.commit()
	return _mesh
