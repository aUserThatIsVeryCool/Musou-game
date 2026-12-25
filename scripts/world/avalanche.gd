class_name Avalanche
extends Node3D
## The charge the quarrymen set off high above the pass road: a slope of snow comes down over the road in the east and shuts it for
## good, with everybody of the Directorate who is on it. Lumps that tumble, a wall of powder in front of them, and what stays
## behind: a hill of snow and splintered firs that nobody marches over.

const LUMPS := 90
const TIME := 5.2

var level: Level
var zone := Rect2()            # what it buries
var taken := 0                 # soldiers under it
var _from := Vector3.ZERO
var _mm: MultiMesh
var _lumps: Array = []         # [start, end, delay, size, spin]
var _hill: MeshInstance3D
var _powder: Array = []
var _t := -1.0
var _front := 0.0
var _struck := {}


func setup(lv: Level, r: Rect2, from: Vector3) -> void:
	name = "Avalanche"
	level = lv
	zone = r
	_from = from
	var rng := RandomNumberGenerator.new()
	rng.seed = 9
	var rock := SphereMesh.new()
	rock.radius = 1.0
	rock.height = 1.7
	rock.radial_segments = 9
	rock.rings = 5
	_mm = MultiMesh.new()
	_mm.transform_format = MultiMesh.TRANSFORM_3D
	_mm.mesh = rock
	_mm.instance_count = LUMPS
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = _mm
	mi.material_override = _white()
	mi.visible = false
	mi.name = "Lumps"
	mi.custom_aabb = AABB(Vector3(-200, -10, -200), Vector3(400, 200, 400))
	add_child(mi)
	for i in LUMPS:
		var e := Vector3(rng.randf_range(r.position.x + 2, r.end.x + 6), 0.4, rng.randf_range(r.position.y + 1, r.end.y - 1))
		var s := from + Vector3(rng.randf_range(-6, 26), rng.randf_range(-6, 14), rng.randf_range(-20, 20))
		_lumps.append([s, e, rng.randf_range(0.0, 1.5), rng.randf_range(0.6, 2.3), rng.randf_range(4.0, 9.0)])
	_hill = MeshInstance3D.new()
	_hill.mesh = _mound(r, rng.randi())
	_hill.material_override = _white()
	_hill.position = Vector3(r.get_center().x, -0.1, r.get_center().y)
	_hill.visible = false
	add_child(_hill)


func _white() -> Material:
	return SurfaceShading.plain("plaster", Color(0.98, 1.0, 1.06))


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
	(get_node("Lumps") as Node3D).visible = true
	_hill.visible = true
	_hill.scale = Vector3(1, 0.01, 1)
	Sfx.event("avalanche", _from.lerp(Vector3(zone.get_center().x, 0, zone.get_center().y), 0.5))
	for i in 3:
		var p := Water.emitter(self, "mist", 13.0, 13.0, 26, 3.2)
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
		p.emission_box_extents = Vector3(4, 2, zone.size.y * 0.28)
		p.direction = Vector3(-1, 0.35, 0)
		p.initial_velocity_min = 2.0
		p.initial_velocity_max = 7.0
		p.visibility_aabb = AABB(Vector3(-60, -30, -60), Vector3(120, 90, 120))
		p.emitting = true
		_powder.append(p)


func _process(delta: float) -> void:
	if _t < 0.0:
		return
	_t += delta
	var end := Vector3(zone.get_center().x, 0, zone.get_center().y)
	var k := clampf(_t / TIME, 0.0, 1.0)
	for i in LUMPS:
		var l: Array = _lumps[i]
		var q := clampf((_t - float(l[2])) / (TIME - 1.6), 0.0, 1.0)
		var s: Vector3 = l[0]
		var e: Vector3 = l[1]
		var p := s.lerp(e, q * q * (1.6 - 0.6 * q))
		p.y = lerpf(s.y, e.y, pow(q, 0.8)) + absf(sin(q * 17.0 + i)) * 2.2 * (1.0 - q)
		var size := float(l[3]) * (1.0 - 0.65 * smoothstep(0.96, 1.0, q))
		_mm.set_instance_transform(i, Transform3D(Basis.from_euler(Vector3(q * float(l[4]) * 2.0, i, q * float(l[4]))).scaled(Vector3.ONE * size), p))
	for i in _powder.size():
		var q := clampf((_t - 0.35 * i) / (TIME - 1.2), 0.0, 1.0)
		var p := _from.lerp(end + Vector3(-zone.size.x * 0.3, 1.0, (i - 1) * zone.size.y * 0.28), q * q * (1.6 - 0.6 * q))
		p.y = lerpf(_from.y, 2.0, pow(q, 0.8))
		(_powder[i] as CPUParticles3D).position = p
		if _t > TIME + 0.6:
			(_powder[i] as CPUParticles3D).emitting = false
	_hill.scale.y = maxf(0.01, smoothstep(TIME * 0.62, TIME, _t))
	if _t > TIME * 0.6:
		_sweep(clampf((_t - TIME * 0.6) / (TIME * 0.4), 0.0, 1.0))
	if _t > TIME + 5.0:
		set_process(false)
		for p in _powder:
			(p as Node).queue_free()
	if k >= 1.0 and not has_meta("shut"):
		set_meta("shut", true)
		_shut()


## It takes everybody of the Directorate along; whoever is on our side is thrown clear.
func _sweep(k: float) -> void:
	var c := Vector3(zone.get_center().x, 0, zone.get_center().y)
	var front := lerpf(zone.end.x + 10.0, zone.position.x, k)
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
