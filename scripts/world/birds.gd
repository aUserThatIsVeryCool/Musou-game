class_name Birds
extends Node3D
## Pigeons on the squares: they walk about and peck, and take off in a flock when somebody runs at them or something
## explodes nearby; a while later they come down somewhere else. Each flock is one MultiMesh; the wing beat, the pecking
## and the steps are done in the shader.

const SCARE := 7.5             # m: how close the hero gets
const SCARE_UNIT := 3.0        # m: how close any other fighter gets
const AWAY := 38.0             # s until they come back
const BIRD := """
shader_type spatial;
render_mode cull_disabled;
varying vec3 tone;
void vertex() {
	float fly = INSTANCE_CUSTOM.x;                  // 0 on the ground, 1 in the air
	float beat = INSTANCE_CUSTOM.y * TAU;
	float shade = INSTANCE_CUSTOM.z;
	float wing = COLOR.g;                           // 0 body .. 1 wing tip
	float head = COLOR.b;
	if (wing > 0.0) {
		float a = sin(TIME * 34.0 + beat) * 1.15 * wing + 0.12;
		float side = sign(VERTEX.x);
		float r = abs(VERTEX.x);
		vec3 open = vec3(side * r * cos(a), VERTEX.y + r * sin(a), VERTEX.z);
		vec3 shut = vec3(side * (0.045 + 0.012 * wing), VERTEX.y - 0.012 - 0.02 * wing, VERTEX.z - r * 0.55);
		VERTEX = mix(shut, open, fly);
	}
	float step_ = TIME * 5.0 + beat * 3.0;
	float walks = smoothstep(0.1, 0.4, sin(TIME * 0.37 + beat)) * (1.0 - fly);
	float pecks = smoothstep(0.55, 0.8, sin(TIME * 0.61 + beat * 2.0)) * (1.0 - fly);
	VERTEX.z += head * (0.02 * sin(step_) * walks + 0.05 * pecks);
	VERTEX.y -= head * 0.13 * pecks * (0.6 + 0.4 * sin(TIME * 9.0 + beat));
	VERTEX.y += abs(sin(step_ * 0.5)) * 0.008 * walks;
	vec3 grey = mix(vec3(0.17, 0.19, 0.24), vec3(0.36, 0.38, 0.42), shade);
	tone = shade > 0.9 ? vec3(0.6, 0.58, 0.55) : grey;
	tone = mix(tone, vec3(0.05, 0.12, 0.1), head * 0.65);
	tone = mix(tone, tone * 0.42, smoothstep(0.6, 1.0, wing));
	tone = mix(tone, vec3(0.45, 0.14, 0.08), COLOR.r);      // feet and beak
}
void fragment() {
	ALBEDO = tone;
	ROUGHNESS = 0.7;
	SPECULAR = 0.25;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
"""

static var _mesh: ArrayMesh
static var _mat: ShaderMaterial

var level: Level
var flocks: Array = []        # {mm, at, birds: [{p, v, yaw, delay}], state, t, area}
var _rng := RandomNumberGenerator.new()
var _look := 0.0
var _coo := 6.0


func build(lv: Level, areas: Array, seed_: int) -> void:
	level = lv
	_rng.seed = seed_
	add_to_group("birds")
	if Settings.quality < 1:
		return
	for a in areas:
		for i in int(a[1]):
			var at := _spot(a[0])
			if at != Vector3.INF:
				_flock(at, a[0])


func _spot(area: Rect2) -> Vector3:
	for i in 60:
		var p := Vector3(_rng.randf_range(area.position.x, area.end.x), 0, _rng.randf_range(area.position.y, area.end.y))
		if level.is_open(p) and level.is_open(p + Vector3(2, 0, 0)) and level.is_open(p + Vector3(-2, 0, 0)) \
				and flocks.all(func(f): return f.at.distance_to(p) > 14.0):
			return p
	return Vector3.INF


func _flock(at: Vector3, area: Rect2) -> void:
	var n := _rng.randi_range(7, 13)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = mesh()
	mm.instance_count = n
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = _mat
	mi.visibility_range_end = 75.0
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	add_child(mi)
	var f := {"mm": mm, "node": mi, "at": at, "area": area, "state": 0, "t": 0.0, "birds": []}
	for i in n:
		f.birds.append({"shade": _rng.randf(), "beat": _rng.randf()})
	flocks.append(f)
	_settle(f, at)


func _settle(f: Dictionary, at: Vector3) -> void:
	f.at = at
	f.state = 0
	(f.node as Node3D).position = at
	(f.node as MultiMeshInstance3D).custom_aabb = AABB(Vector3(-4, -1, -4), Vector3(8, 3, 8))
	for i in f.birds.size():
		var b: Dictionary = f.birds[i]
		for k in 8:
			var a := _rng.randf() * TAU
			var d := sqrt(_rng.randf()) * 2.6
			b.p = Vector3(cos(a) * d, 0, sin(a) * d)
			if level.is_open(at + b.p):
				break
		b.p.y = _ground(at + b.p)
		b.yaw = _rng.randf() * TAU
		b.v = Vector3.ZERO
		_show(f, i, 0.0)
	f.node.visible = true


func _ground(p: Vector3) -> float:
	var y := 0.0
	for s in level._surfaces:
		if (s[0] as Rect2).has_point(Vector2(p.x, p.z)):
			y = maxf(y, float(s[1]))
	return y + 0.005 if y < 0.3 else 0.005


func _show(f: Dictionary, i: int, fly: float) -> void:
	var b: Dictionary = f.birds[i]
	var basis_ := Basis(Vector3.UP, b.yaw)
	if fly > 0.0:
		basis_ = basis_ * Basis(Vector3.RIGHT, -clampf(b.v.y * 0.09, -0.4, 0.7))
	(f.mm as MultiMesh).set_instance_transform(i, Transform3D(basis_, b.p))
	(f.mm as MultiMesh).set_instance_custom_data(i, Color(fly, b.beat, b.shade, 0.0))


func _process(delta: float) -> void:
	if flocks.is_empty() or not is_instance_valid(Game.player):
		return
	_look -= delta
	var hero := Game.player.global_position
	if _look <= 0.0:
		_look = 0.2
		for f in flocks:
			if f.state == 0 and f.at.distance_to(hero) < 70.0:
				_watch(f, hero)
	_coo -= delta
	if _coo <= 0.0:              # now and then one of the nearest flock coos
		_coo = _rng.randf_range(5.0, 12.0)
		for f in flocks:
			if f.state == 0 and f.at.distance_to(hero) < 26.0:
				Sfx.play("pigeon_coo", f.at, -7.0)
				break
	for f in flocks:
		if f.state == 1:
			_fly(f, delta)
		elif f.state == 2:
			f.t -= delta
			if f.t <= 0.0:
				var at := _spot(f.area)
				if at != Vector3.INF and at.distance_to(hero) > 32.0:
					_settle(f, at)
				else:
					f.t = 5.0


func _watch(f: Dictionary, hero: Vector3) -> void:
	if f.at.distance_to(hero) < SCARE:
		scare(f, hero)
		return
	for u in Game.units:
		if is_instance_valid(u) and (u as Node3D).global_position.distance_squared_to(f.at) < SCARE_UNIT * SCARE_UNIT:
			scare(f, (u as Node3D).global_position)
			return


## Something loud: every flock within `r` goes up.
func bang(at: Vector3, r := 30.0) -> void:
	for f in flocks:
		if f.state == 0 and f.at.distance_to(at) < r:
			scare(f, at)


func scare(f: Dictionary, from: Vector3) -> void:
	f.state = 1
	f.t = 0.0
	var away: Vector3 = f.at - from
	away.y = 0.0
	away = away.normalized() if away.length() > 0.1 else Vector3.FORWARD.rotated(Vector3.UP, _rng.randf() * TAU)
	(f.node as MultiMeshInstance3D).custom_aabb = AABB(Vector3(-70, -1, -70), Vector3(140, 40, 140))
	for b in f.birds:
		var dir := away.rotated(Vector3.UP, _rng.randf_range(-0.7, 0.7))
		b.delay = _rng.randf_range(0.0, 0.35)
		b.v = Vector3.ZERO
		b.to = dir * _rng.randf_range(6.5, 9.0) + Vector3.UP * _rng.randf_range(3.0, 4.4)
		b.turn = _rng.randf_range(-0.35, 0.35)
	Sfx.play("pigeons_up", f.at)


func _fly(f: Dictionary, delta: float) -> void:
	f.t += delta
	for i in f.birds.size():
		var b: Dictionary = f.birds[i]
		if f.t < b.delay:
			continue
		b.to = (b.to as Vector3).rotated(Vector3.UP, b.turn * delta)
		b.v = (b.v as Vector3).lerp(b.to, 1.0 - exp(-3.2 * delta))
		b.p += b.v * delta
		b.yaw = lerp_angle(b.yaw, atan2(b.v.x, b.v.z), 1.0 - exp(-7.0 * delta))
		_show(f, i, 1.0)
	if f.t > 7.0:
		f.state = 2
		f.t = AWAY * _rng.randf_range(0.7, 1.4)
		f.node.visible = false


## A pigeon, 32 cm long, looking along +z. Vertex colours: r feet and beak, g wing (0 at the shoulder .. 1 at the tip), b head.
static func mesh() -> ArrayMesh:
	if _mesh:
		return _mesh
	var sh := Shader.new()
	sh.code = BIRD
	_mat = ShaderMaterial.new()
	_mat.shader = sh
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	# body: rings along z  [z, y, half width, half height, head]
	var rings := [[-0.19, 0.12, 0.012, 0.004, 0.0], [-0.1, 0.125, 0.035, 0.022, 0.0], [-0.02, 0.13, 0.058, 0.05, 0.0], [0.05, 0.14, 0.055, 0.052, 0.1],
		[0.09, 0.175, 0.034, 0.036, 0.6], [0.1, 0.21, 0.026, 0.026, 1.0], [0.125, 0.215, 0.018, 0.018, 1.0], [0.14, 0.212, 0.004, 0.005, 1.0]]
	var sides := 7
	for i in rings.size() - 1:
		for k in sides:
			for c in [[0, 0], [1, 1], [1, 0], [0, 0], [0, 1], [1, 1]]:
				var r: Array = rings[i + c[0]]
				var a: float = TAU * float(k + c[1]) / sides
				var n := Vector3(sin(a), cos(a), 0.0)
				st.set_color(Color(0.0, 0.0, r[4]))
				st.set_normal(n)
				st.add_vertex(Vector3(n.x * r[2], r[1] + n.y * r[3], r[0]))
	for t in [[Vector3(-0.006, 0.212, 0.138), Vector3(0.006, 0.212, 0.138), Vector3(0.0, 0.2, 0.168)],
			[Vector3(-0.025, 0.085, 0.02), Vector3(-0.018, 0.085, 0.02), Vector3(-0.022, 0.0, 0.03)],
			[Vector3(0.018, 0.085, 0.02), Vector3(0.025, 0.085, 0.02), Vector3(0.022, 0.0, 0.03)],
			[Vector3(-0.036, 0.002, 0.045), Vector3(-0.008, 0.002, 0.045), Vector3(-0.022, 0.006, 0.0)],
			[Vector3(0.008, 0.002, 0.045), Vector3(0.036, 0.002, 0.045), Vector3(0.022, 0.006, 0.0)]]:
		for v in t:
			st.set_color(Color(1.0, 0.0, 1.0 if v.y > 0.15 else 0.0))
			st.set_normal(Vector3.UP)
			st.add_vertex(v)
	for s in [-1.0, 1.0]:                       # wings: shoulder - wrist - tip
		var out := [[0.03, 0.055, -0.075, 0.0001], [0.15, 0.075, -0.05, 0.5], [0.3, 0.01, -0.03, 1.0]]
		for i in 2:
			var p: Array = out[i]
			var q: Array = out[i + 1]
			var v := [Vector3(s * p[0], 0.165, p[1]), Vector3(s * p[0], 0.16, p[2]), Vector3(s * q[0], 0.165, q[1]), Vector3(s * q[0], 0.16, q[2])]
			var g := [p[3], p[3], q[3], q[3]]
			for k in [0, 1, 2, 2, 1, 3]:
				st.set_color(Color(0.0, maxf(g[k], 0.02), 0.0))
				st.set_normal(Vector3.UP)
				st.add_vertex(v[k])
	for c in [Vector3(-0.012, 0.122, -0.17), Vector3(0.012, 0.122, -0.17), Vector3(0.045, 0.118, -0.27), Vector3(-0.012, 0.122, -0.17), Vector3(0.045, 0.118, -0.27), Vector3(-0.045, 0.118, -0.27)]:
		st.set_color(Color(0.0, 0.0, 0.0))
		st.set_normal(Vector3.UP)
		st.add_vertex(c)
	_mesh = st.commit()
	return _mesh
