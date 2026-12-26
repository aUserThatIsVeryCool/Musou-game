class_name Avalanche
extends Node3D
## The charge the quarrymen set off high above the pass road: the slope comes down over the road in the east and shuts it for
## good, with everybody of the Directorate who is on it. A slab breaks loose, runs down its track as a tongue of snow with
## blocks tumbling on it and a wall of powder in front, and what stays behind is a hill nobody marches over.
## Its way and the ground under it come from the mountains themselves (tools/gen_mountains.py -> KesselWoods.SLIDE).

const TIME := 6.2              # seconds from the crack to the road
const LUMPS := 170
const ROAD := 0.76             # where on its way it reaches the edge of the map
const FLOW := """
shader_type spatial;
render_mode cull_disabled;
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform sampler2D snow_n : repeat_enable, filter_linear_mipmap;
uniform float front = -0.1;          // how far down it has come: 0 the crack, 1 its end on the road
uniform float run = 0.0;             // how far the snow has flowed (stands still when it does)
varying vec3 at;
varying float loose;
void vertex() {
	float wave = textureLod(noise, vec2(UV.x * 0.8 + 0.1, 0.37), 0.0).r - 0.5;
	float s = front - UV.y + 0.09 * wave * (1.0 - UV.y * 0.6);
	float on = smoothstep(0.0, 0.03, s);
	float nose = exp(-pow(max(s - 0.02, 0.0) / 0.10, 2.0));
	float side = abs(UV.x * 2.0 - 1.0);
	float ragged = textureLod(noise, vec2(UV.y * 3.1 + step(0.5, UV.x) * 0.5, 0.71), 0.0).b * 0.7 + textureLod(noise, vec2(UV.y * 9.7, 0.2 + step(0.5, UV.x) * 0.5), 0.0).r * 0.3;
	side = min(side * (1.0 + 0.42 * ragged), 1.0);
	float rim = 1.0 - side * side * side * side;
	float deep = mix(0.75, 2.4, smoothstep(0.55, 0.95, UV.y)) + 2.6 * nose * (1.0 - smoothstep(0.96, 1.05, front) * 0.6);
	vec2 q = vec2(UV.x * 1.3, UV.y * 5.2 - run);
	float lumps = textureLod(noise, q, 0.0).b * 0.65 + textureLod(noise, q * 2.7 + 0.3, 0.0).r * 0.35;
	float h = on * rim * deep * (0.35 + 1.3 * lumps);
	loose = on;
	VERTEX.y += h - (1.0 - on * step(side, 0.985)) * 2.5;
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
	if (loose < 0.02) discard;
	vec3 n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	n = dot(n, VIEW) < 0.0 ? -n : n;
	vec2 d = texture(snow_n, at.xz / 3.1).rg * 2.0 - 1.0;
	NORMAL = normalize(n + (VIEW_MATRIX * vec4(d.x, 0.0, d.y, 0.0)).xyz * 0.7);
	float k = texture(noise, at.xz / 7.0).b;
	ALBEDO = vec3(0.60, 0.66, 0.74) * (0.82 + 0.34 * k);
	ROUGHNESS = 0.9;
	SPECULAR = 0.2;
}
"""

var level: Level
var zone := Rect2()            # what it buries
var taken := 0                 # soldiers under it
var _flow: ShaderMaterial
var _tongue: MeshInstance3D
var _mm: MultiMesh
var _lumps: Array = []         # [side, how far behind the front, size, spin, hop]
var _hill: MeshInstance3D
var _powder: Array = []        # [emitter, side, how far behind the front]
var _t := -1.0
var _struck := {}


func setup(lv: Level, r: Rect2) -> void:
	name = "Avalanche"
	level = lv
	zone = r
	var rng := RandomNumberGenerator.new()
	rng.seed = 9
	_tongue = MeshInstance3D.new()
	_tongue.name = "Tongue"
	_tongue.mesh = _way_mesh()
	var sh := Shader.new()
	sh.code = FLOW
	_flow = ShaderMaterial.new()
	_flow.shader = sh
	_flow.set_shader_parameter("noise", GroundShading.map("weather"))
	_flow.set_shader_parameter("snow_n", GroundShading.map("snow_n"))
	_tongue.material_override = _flow
	_tongue.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_tongue.extra_cull_margin = 12.0
	_tongue.visible = false
	add_child(_tongue)
	_mm = MultiMesh.new()
	_mm.transform_format = MultiMesh.TRANSFORM_3D
	_mm.mesh = _block(rng)
	_mm.instance_count = LUMPS
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = _mm
	mi.material_override = _white()
	mi.visible = false
	mi.name = "Lumps"
	mi.custom_aabb = AABB(Vector3(90, -10, -80), Vector3(140, 110, 100))
	add_child(mi)
	for i in LUMPS:
		var big := rng.randf()
		_lumps.append([rng.randf_range(-0.85, 0.85), rng.randf_range(-0.035, 0.05) + 0.3 * pow(rng.randf(), 2.2), 0.2 + 0.7 * big * big * big, rng.randf_range(20.0, 60.0), rng.randf()])
	_hill = MeshInstance3D.new()
	_hill.mesh = _mound(r, rng.randi())
	_hill.material_override = _white()
	_hill.position = Vector3(r.get_center().x, -0.1, r.get_center().y)
	_hill.visible = false
	add_child(_hill)


func _white() -> Material:
	return SurfaceShading.plain("plaster", Color(0.98, 1.0, 1.06))


## A broken block of snow: a cube whose corners and faces lie anywhere but where they belong, every face flat.
func _block(rng: RandomNumberGenerator) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(-1)
	var at_ := {}
	for x in 3:
		for y in 3:
			for z in 3:
				var p := Vector3(x - 1, y - 1, z - 1)
				if p != Vector3.ZERO:
					at_[Vector3i(x, y, z)] = p.normalized() * rng.randf_range(0.72, 1.18) * Vector3(1.15, 0.8, 1.0)
	for axis in 3:
		for side in [0, 2]:
			for i in 2:
				for j in 2:
					var c := []
					for o in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 1)]:
						var k := Vector3i.ZERO
						k[axis] = side
						k[(axis + 1) % 3] = i + o.x
						k[(axis + 2) % 3] = j + o.y
						c.append(at_[k])
					for t in ([0, 2, 1, 0, 3, 2] if side == 2 else [0, 1, 2, 0, 2, 3]):
						st.add_vertex(c[t])
	st.generate_normals()
	return st.commit()


## A place on its way: v from the crack (0) down to its end on the road (1), u from one side (-1) to the other (1).
func at(v: float, u: float = 0.0) -> Vector3:
	var f := clampf(v, 0.0, 1.0) * (KesselWoods.SLIDE_ROWS - 1)
	var i := mini(int(f), KesselWoods.SLIDE_ROWS - 2)
	return _row(i, u).lerp(_row(i + 1, u), f - i)


func _row(i: int, u: float) -> Vector3:
	var d := KesselWoods.SLIDE
	var o := i * 12
	var c := clampf(u * 0.5 + 0.5, 0.0, 1.0) * 6.0
	var j := mini(int(c), 5)
	var w: float = d[o + 2] * u
	return Vector3(d[o] + d[o + 3] * w, lerpf(d[o + 5 + j], d[o + 6 + j], c - j), d[o + 1] + d[o + 4] * w)


## The bed it runs in as a grid, which the shader fills with snow behind the front.
func _way_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var nv := 90
	var nu := 18
	for i in nv + 1:
		for j in nu + 1:
			st.set_uv(Vector2(float(j) / nu, float(i) / nv))
			st.set_normal(Vector3.UP)
			st.add_vertex(at(float(i) / nv, float(j) / nu * 2.0 - 1.0))
	for i in nv:
		for j in nu:
			var a := i * (nu + 1) + j
			for k in [a, a + 1, a + nu + 1, a + 1, a + nu + 2, a + nu + 1]:
				st.add_index(k)
	return st.commit()


## A lumpy hill over the rectangle, steep towards the map.
func _mound(r: Rect2, s: int) -> ArrayMesh:
	var n := FastNoiseLite.new()
	n.seed = s
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = 0.13
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var nx := int(r.size.x / 1.6)
	var nz := int(r.size.y / 1.6)
	for j in nz + 1:
		for i in nx + 1:
			var u := float(i) / nx
			var v := float(j) / nz
			var side := smoothstep(0.0, 0.26, v) * smoothstep(1.0, 0.74, v) * smoothstep(0.0, 0.3, u)
			var h := side * (4.4 + 3.6 * u + 1.5 * n.get_noise_2d(i * 1.6, j * 1.6) + 0.5 * n.get_noise_2d(i * 5.0, j * 5.0)) - (1.0 - side) * 0.35
			st.set_color(Color.WHITE)
			st.add_vertex(Vector3((u - 0.5) * r.size.x, h, (v - 0.5) * r.size.y))
	for j in nz:
		for i in nx:
			var a := j * (nx + 1) + i
			for k in [a, a + 1, a + nx + 1, a + 1, a + nx + 2, a + nx + 1]:
				st.add_index(k)
	st.generate_normals()
	return st.commit()


func go() -> void:
	_t = 0.0
	_tongue.visible = true
	(get_node("Lumps") as Node3D).visible = true
	_hill.visible = true
	_hill.scale = Vector3(1, 0.01, 1)
	Sfx.event("snow_slide", at(0.4))
	Sfx.event("avalanche", at(0.7))
	for u in [-0.75, -0.25, 0.25, 0.75]:
		for back in [0.0, 0.07]:
			var p := Water.emitter(self, "smoke", 7.0, 7.0, 22 if back == 0.0 else 12, 3.4)
			p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
			p.emission_sphere_radius = 3.2
			var way := (at(0.7, u) - at(0.2, u)).normalized()        # the cloud runs down with the snow, and rises
			p.direction = way + Vector3(0, 0.5, 0)
			p.spread = 28.0
			p.initial_velocity_min = 7.0
			p.initial_velocity_max = 17.0
			p.damping_min = 3.0
			p.damping_max = 5.5
			p.gravity = Vector3(0, 0.9, 0)
			p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(0.3, 1.0), Vector2(1, 1.9)])
			var c := Color(0.93, 0.96, 1.0)
			p.color_ramp = FxAssets.grad([0.0, 0.08, 0.45, 1.0], [Color(c, 0.0), Color(c, 0.85), Color(c, 0.5), Color(c, 0.0)])
			p.visibility_aabb = AABB(Vector3(-60, -40, -60), Vector3(120, 100, 120))
			p.position = at(0.0, u)
			p.emitting = true
			_powder.append([p, u, back])


## How far down the front is after t seconds: slowly at first, then faster than anybody can run, and it dies away on the road.
func _front(t: float) -> float:
	var k := clampf(t / TIME, 0.0, 1.0)
	return lerpf(pow(k, 1.7), sin(k * PI * 0.5), smoothstep(0.55, 1.0, k)) * 1.03


func _process(delta: float) -> void:
	if _t < 0.0:
		return
	_t += delta
	var f := _front(_t)
	var pace := (_front(_t + 0.05) - f) / 0.05 * TIME        # 1: about its average pace
	_flow.set_shader_parameter("front", f)
	_flow.set_shader_parameter("run", f * 4.3)
	for i in LUMPS:
		var l: Array = _lumps[i]
		var v := f - float(l[1])
		if v <= 0.0:
			_mm.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * 0.001), Vector3(180, -20, -40)))
			continue
		var p := at(v, l[0])
		p.y += 0.9 + float(l[2]) * 0.4 + minf(pace, 1.4) * 1.5 * float(l[4]) * absf(sin(v * 55.0 + i))
		_mm.set_instance_transform(i, Transform3D(Basis.from_euler(Vector3(v * float(l[3]), i, v * float(l[3]) * 0.6)).scaled(Vector3.ONE * float(l[2])), p))
	for e: Array in _powder:
		var p := e[0] as CPUParticles3D
		p.position = at(f - float(e[2]) + 0.015, e[1]) + Vector3(0, 2.2, 0)
		if _t > TIME - 0.3:
			p.emitting = false
	_hill.scale.y = maxf(0.01, smoothstep(0.86, 1.02, f))
	if f > ROAD:
		_sweep((f - ROAD) / (1.0 - ROAD))
	if _t > TIME and not has_meta("shut"):
		set_meta("shut", true)
		_shut()
	if _t > TIME + 5.0:
		set_process(false)
		for e: Array in _powder:
			(e[0] as Node).queue_free()


## It takes everybody of the Directorate along; whoever is on our side is thrown clear.
func _sweep(k: float) -> void:
	var c := Vector3(zone.get_center().x, 0, zone.get_center().y)
	var front := lerpf(zone.end.x + 4.0, zone.position.x, minf(k, 1.0))
	for u: Unit in Game.units_near(c, zone.size.length() * 0.5 + 2.0):
		var p := Vector2(u.global_position.x, u.global_position.z)
		if u.dead or not zone.has_point(p) or p.x < front or _struck.has(u.get_instance_id()):
			continue
		_struck[u.get_instance_id()] = true
		if u.team == Game.TEAM_REGIME:
			taken += 1
			u.take_hit({"damage": 9999.0, "kind": "blast", "dir": Vector3(-1, 0, 0), "force": 9.0, "lift": 6.0, "source": Game.player, "guard_break": true, "no_finisher": true})
		else:
			var out := Vector3(zone.position.x - 3.0, 0, clampf(p.y, zone.position.y + 2.0, zone.end.y - 2.0))
			u.global_position = level.cell_to_world(level._free_cell(level.world_to_cell(out)))


func _shut() -> void:
	var c := Vector3(zone.get_center().x + 2.0, 0, zone.get_center().y)
	level.add_box(c, 0.0, Vector3(0, 3, 0), Vector3(zone.size.x - 4.0, 6, zone.size.y - 3.0))
