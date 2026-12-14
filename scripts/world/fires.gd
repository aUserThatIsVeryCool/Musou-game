class_name Fires
extends Node3D
## Buildings set alight in the fighting. Each burning building gets flames in its windows and
## on the roof, a flickering light and a tall smoke column that can be seen across the city.
## Every so often the fire jumps to a neighbouring building.

const MAX_FIRES := 8

var level: Level
var burning: Array = []      # building dictionaries from Level.buildings
var _spread_t := 50.0
var _smoke_mat: StandardMaterial3D
var _fire_mat: StandardMaterial3D


func setup(lv: Level, seeds: Array) -> void:
	level = lv
	for p in seeds:
		var b := _nearest_building(p, 30.0)
		if not b.is_empty():
			ignite(b, true)
	_spread_t = randf_range(40.0, 60.0)


func _nearest_building(p: Vector3, max_d: float) -> Dictionary:
	var best := {}
	var bd := max_d
	for b in level.buildings:
		if b.get("burning", false):
			continue
		var d := (b.pos as Vector3).distance_to(Vector3(p.x, 0, p.z))
		if d < bd:
			bd = d
			best = b
	return best


func _process(delta: float) -> void:
	if burning.size() >= MAX_FIRES or burning.is_empty() or Game.cinematic:
		return
	_spread_t -= delta
	if _spread_t > 0.0:
		return
	_spread_t = randf_range(40.0, 70.0)
	var from: Dictionary = burning.pick_random()
	var b := _nearest_building(from.pos, 34.0)
	if not b.is_empty():
		ignite(b)


func ignite(b: Dictionary, instant := false) -> void:
	b["burning"] = true
	burning.append(b)
	var root := Node3D.new()
	root.position = b.pos
	root.rotation.y = deg_to_rad(b.rot)
	add_child(root)
	var size: Vector2 = b.size
	var h: float = b.h
	# flames: one on the roof, a couple bursting from the front windows
	_flames(root, Vector3(0, h + 0.3, 0), Vector3(size.x * 0.3, 0.3, size.y * 0.3), 1.6)
	for i in 2:
		var x := randf_range(-size.x * 0.3, size.x * 0.3)
		var y := randf_range(3.0, maxf(3.5, h - 3.0))
		_flames(root, Vector3(x, y, size.y * 0.5 + 0.2), Vector3(0.8, 0.4, 0.2), 0.9)
	# the smoke column
	var s := _smoke()
	s.position = Vector3(0, h + 1.0, 0)
	root.add_child(s)
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.48, 0.18)
	l.light_energy = 0.0
	l.omni_range = maxf(size.x, size.y) + 8.0
	l.position = Vector3(0, h * 0.6, size.y * 0.5 + 2.0)
	root.add_child(l)
	var t := l.create_tween()
	t.tween_property(l, "light_energy", 3.0, 0.1 if instant else 4.0)
	t.tween_callback(func():
		var f := l.create_tween().set_loops()
		f.tween_property(l, "light_energy", 2.2, randf_range(0.14, 0.24))
		f.tween_property(l, "light_energy", 3.2, randf_range(0.14, 0.28)))
	Sfx.loop3d(root, "fire_loop", -2.0, 42.0, 9.0)
	if not instant:
		Sfx.play("explosion", b.pos + Vector3(0, h * 0.6, 0), -10.0, 0.7)
		Game.say("A building is on fire!", Game.COL_INFO)
	# the facade blackens
	var mi := (b.node as Node3D).find_child("mesh", true, false) as MeshInstance3D
	if mi:
		var tint := mi.create_tween()
		tint.tween_method(func(v: float): _scorch(mi, v), 0.0, 1.0, 0.1 if instant else 8.0)


func _scorch(mi: MeshInstance3D, v: float) -> void:
	# darken by overlaying a black transparent pass
	if mi.material_overlay == null:
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_color = Color(0.03, 0.02, 0.02, 0.0)
		mi.material_overlay = m
	(mi.material_overlay as StandardMaterial3D).albedo_color.a = 0.45 * v


func _flames(parent: Node3D, pos: Vector3, ext: Vector3, size: float) -> void:
	var f := CPUParticles3D.new()
	f.amount = 22
	f.lifetime = 1.0
	var q := QuadMesh.new()
	q.size = Vector2(size, size)
	if _fire_mat == null:
		_fire_mat = StandardMaterial3D.new()
		_fire_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_fire_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_fire_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		_fire_mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		_fire_mat.vertex_color_use_as_albedo = true
		_fire_mat.albedo_texture = Fx.SOFT
	q.material = _fire_mat
	f.mesh = q
	f.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	f.emission_box_extents = ext
	f.direction = Vector3.UP
	f.spread = 14.0
	f.initial_velocity_min = 1.4
	f.initial_velocity_max = 3.0
	f.gravity = Vector3(0, 1.5, 0)
	f.scale_amount_min = 0.7
	f.scale_amount_max = 1.6
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.35, 1.0])
	g.colors = PackedColorArray([Color(1.0, 0.82, 0.4, 1.0), Color(1.0, 0.32, 0.06, 0.85), Color(0.1, 0.08, 0.08, 0.0)])
	f.color_ramp = g
	f.position = pos
	f.visibility_aabb = AABB(Vector3(-6, -2, -6), Vector3(12, 10, 12))
	f.set_meta("base_amount", f.amount)
	f.add_to_group("quality_particles")
	parent.add_child(f)
	f.amount = maxi(8, int(f.amount * [0.4, 0.7, 1.0][Settings.quality]))


func _smoke() -> CPUParticles3D:
	var s := CPUParticles3D.new()
	s.amount = 34
	s.lifetime = 11.0
	s.preprocess = 11.0
	var q := QuadMesh.new()
	q.size = Vector2(4.5, 4.5)
	if _smoke_mat == null:
		_smoke_mat = StandardMaterial3D.new()
		_smoke_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED   # lit by the fire and the city
		_smoke_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_smoke_mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		_smoke_mat.vertex_color_use_as_albedo = true
		_smoke_mat.albedo_texture = Fx.SOFT
		_smoke_mat.roughness = 1.0
		_smoke_mat.disable_receive_shadows = true
		# fade out close to the lens, so a camera flying through a column doesn't see a brown wall
		_smoke_mat.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_ALPHA
		_smoke_mat.distance_fade_min_distance = 3.0
		_smoke_mat.distance_fade_max_distance = 14.0
	q.material = _smoke_mat
	s.mesh = q
	s.local_coords = false
	s.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	s.emission_sphere_radius = 1.5
	s.direction = Vector3(0.15, 1, 0.05)
	s.spread = 10.0
	s.initial_velocity_min = 2.6
	s.initial_velocity_max = 3.6
	s.gravity = Vector3(0.45, 0.25, 0.12)   # the wind leans the column over the city
	s.damping_min = 0.05
	s.damping_max = 0.15
	s.angle_min = 0.0
	s.angle_max = 360.0
	s.angular_velocity_min = -12.0
	s.angular_velocity_max = 12.0
	var sc := Curve.new()
	sc.add_point(Vector2(0.0, 0.35))
	sc.add_point(Vector2(1.0, 2.6))
	s.scale_amount_curve = sc
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.12, 0.6, 1.0])
	g.colors = PackedColorArray([Color(0.6, 0.32, 0.15, 0.0), Color(0.34, 0.23, 0.18, 0.7),
		Color(0.21, 0.2, 0.21, 0.5), Color(0.18, 0.18, 0.2, 0.0)])
	s.color_ramp = g
	s.visibility_aabb = AABB(Vector3(-20, -4, -20), Vector3(60, 60, 40))
	s.set_meta("base_amount", s.amount)
	s.add_to_group("quality_particles")
	s.amount = maxi(8, int(s.amount * [0.4, 0.7, 1.0][Settings.quality]))
	return s
