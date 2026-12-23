class_name Fires
extends Node3D
## Buildings set alight in the fighting. Each burning building gets flames in its windows and
## on the roof, a flickering light and a tall smoke column that can be seen across the city.
## Every so often the fire jumps to a neighbouring building.

const MAX_FIRES := 8

var level: Level
var burning: Array = []      # building dictionaries from Level.buildings
var _spread_t := 50.0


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
		if b.get("burning", false) or float(b.get("wet_till", 0.0)) > Game.battle_time:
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
	b["water"] = 0.0
	burning.append(b)
	var root := Node3D.new()
	b["fire"] = root
	root.position = b.pos
	root.rotation.y = deg_to_rad(b.rot)
	add_child(root)
	var size: Vector2 = b.size
	var h: float = b.h
	# flames: one on the roof, a couple bursting from the front windows
	_flames(root, Vector3(0, h + 0.3, 0), Vector3(size.x * 0.3, 0.3, size.y * 0.3), 1.6, true)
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
	l.add_to_group("glint")   # its reflection on a wet street (WetStreets)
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


## Water reaches within `r` metres of `at`: a building that burns there goes out once it has had enough of it (1).
func douse(at: Vector3, r: float, amount: float) -> void:
	for b in burning.duplicate():
		var q := (at - (b.pos as Vector3)).rotated(Vector3.UP, -deg_to_rad(b.rot))
		var half := (b.size as Vector2) * 0.5
		if absf(q.x) > half.x + r or absf(q.z) > half.y + r:
			continue
		b["water"] = float(b.get("water", 0.0)) + amount
		if float(b.water) >= 1.0:
			put_out(b, at)
		elif randf() < 0.25:
			Fx.steam(Vector3(at.x, randf_range(1.0, 3.0), at.z), 1.2)


## The flames die down in steam, the smoke thins out, and the building cannot catch fire again for a while.
func put_out(b: Dictionary, at: Vector3) -> void:
	if not b.get("burning", false):
		return
	b["burning"] = false
	b["wet_till"] = Game.battle_time + 120.0
	burning.erase(b)
	var root: Node3D = b.get("fire")
	b.erase("fire")
	Fx.steam(Vector3(at.x, 1.6, at.z), 2.4)
	if is_instance_valid(root):
		Fx.steam(root.global_position + Vector3(0, float(b.h) + 0.6, 0), 3.0)
		for n in root.find_children("*", "", true, false):
			if n is CPUParticles3D:
				n.emitting = false
			elif n is AudioStreamPlayer3D:
				(n as AudioStreamPlayer3D).stop()
			elif n is OmniLight3D:
				(n as OmniLight3D).visible = false
		get_tree().create_timer(12.0, false).timeout.connect(root.queue_free)
	Game.say("The fire is out!", Game.COL_GOOD)
	Game.add_morale(6.0)


func _scorch(mi: MeshInstance3D, v: float) -> void:
	# darken by overlaying a black transparent pass
	if mi.material_overlay == null:
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_color = Color(0.03, 0.02, 0.02, 0.0)
		mi.material_overlay = m
	(mi.material_overlay as StandardMaterial3D).albedo_color.a = 0.45 * v


func _flames(parent: Node3D, pos: Vector3, ext: Vector3, size: float, embers := false) -> void:
	var f := Fx.make_burning(ext, size, embers)
	f.position = pos
	parent.add_child(f)


func _smoke() -> CPUParticles3D:
	var s := CPUParticles3D.new()
	s.amount = 34
	s.lifetime = 11.0
	s.preprocess = 11.0
	# lit by the fire, the sun and the lamps (FxAssets "smoke_far"), and faded out
	# close to the lens so a camera flying through a column doesn't see a brown wall
	s.mesh = FxAssets.quad("smoke_far", 4.8)
	s.local_coords = false
	s.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	s.emission_sphere_radius = 1.1
	s.direction = Vector3(0.15, 1, 0.05)
	s.spread = 7.0
	s.initial_velocity_min = 2.9
	s.initial_velocity_max = 3.3
	s.gravity = Vector3(0.45, 0.25, 0.12)   # the wind leans the column over the city
	s.damping_min = 0.05
	s.damping_max = 0.15
	s.angle_min = 0.0
	s.angle_max = 360.0
	s.angular_velocity_min = -12.0
	s.angular_velocity_max = 12.0
	s.anim_offset_max = 1.0
	var sc := Curve.new()
	sc.max_value = 3.2
	sc.add_point(Vector2(0.0, 1.05))
	sc.add_point(Vector2(1.0, 3.2))
	s.scale_amount_curve = sc
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.1, 0.6, 1.0])
	# the smoke is lit now (FxAssets "smoke_far"): the fire's own light warms it, so the colours stay grey
	g.colors = PackedColorArray([Color(0.4, 0.3, 0.23, 0.0), Color(0.25, 0.225, 0.21, 0.62),
		Color(0.22, 0.21, 0.22, 0.46), Color(0.2, 0.2, 0.22, 0.0)])
	s.color_ramp = g
	s.color_initial_ramp = FxAssets.grad([0.0, 1.0], [Color(0.8, 0.8, 0.8), Color(1.15, 1.12, 1.1)])
	s.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	s.visibility_aabb = AABB(Vector3(-20, -4, -20), Vector3(60, 60, 40))
	s.set_meta("base_amount", s.amount)
	s.add_to_group("quality_particles")
	s.amount = maxi(8, int(s.amount * [0.4, 0.7, 1.0][Settings.quality]))
	return s
