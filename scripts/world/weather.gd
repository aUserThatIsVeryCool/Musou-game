class_name Weather
extends Node3D
## Optional rain: streaks and splashes that follow the camera, wet and glossy streets with reflections
## and puddles (WetStreets), lightning and thunder. Turned on per battle by Settings.weather (Clear / Rain / Random).
## Up in the mountains (Level.winter) it snows instead (Snow): a few flakes on a clear day, a thick fall on a grey one.

var day: DayCycle
var level: Level
var raining := false
var amount := 0.0            # 0..1, fades in and out
var _target := 0.0
var _rain: CPUParticles3D
var _splash: CPUParticles3D
var _ripples: CPUParticles3D
var _thunder_t := 30.0
var _snow: Snow


func _exit_tree() -> void:
	Sfx.wet = 0.0
	if _snow:
		Snow.lie(0.0)


func setup(lv: Level, dc: DayCycle) -> void:
	level = lv
	day = dc
	match Settings.weather:
		0:
			raining = false
		1:
			raining = true
		_:
			raining = randf() < 0.5
	if level.winter:
		Snow.lie(1.0)
		_snow = Snow.new()
		add_child(_snow)
		_target = 1.0 if raining else 0.0
		amount = _target
		_apply()
		return
	if not raining:
		return
	_target = 1.0
	amount = 0.85
	_rain = _make_rain()
	add_child(_rain)
	_splash = _make_splash()
	add_child(_splash)
	_ripples = _make_ripples()
	add_child(_ripples)
	_thunder_t = randf_range(12.0, 30.0)
	# reflections, puddles and the streaks of the lamps on the wet cobbles (Medium and High quality)
	var wet := WetStreets.new()
	wet.name = "WetStreets"
	add_child(wet)
	wet.setup(self, level, day.env if day else null)
	_apply()


## The ending: the sky has cleared.
func clear_now() -> void:
	_target = 0.0
	amount = 0.0
	if _snow:
		_apply()
	elif raining:
		_rain.emitting = false
		_splash.emitting = false
		_ripples.emitting = false
		_apply()


## Dawn: the rain eases off.
func stop() -> void:
	_target = 0.0


func _streak_mesh() -> ArrayMesh:
	# two crossed quads, so the streak reads from every side without billboarding
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var w := 0.012
	var h := 0.75
	for axis in [Vector3(1, 0, 0), Vector3(0, 0, 1)]:
		var a: Vector3 = -axis * w
		var b: Vector3 = axis * w
		var top := Color(0.75, 0.8, 0.9, 0.0)
		var bot := Color(0.75, 0.8, 0.9, 0.45)
		for v in [[a, bot], [b, bot], [b + Vector3(0, h, 0), top], [a, bot], [b + Vector3(0, h, 0), top],
				[a + Vector3(0, h, 0), top]]:
			st.set_color(v[1])
			st.add_vertex(v[0])
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.vertex_color_use_as_albedo = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.albedo_color = Color(1, 1, 1, 0.8)
	# drops right in front of the lens would show up as big white bars: fade them out up close
	m.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_ALPHA
	m.distance_fade_min_distance = 1.5
	m.distance_fade_max_distance = 6.0
	st.set_material(m)
	return st.commit()


func _make_rain() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = 1600
	p.lifetime = 0.95
	p.preprocess = 1.0
	p.mesh = _streak_mesh()
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(24, 3, 24)
	p.direction = Vector3(0.12, -1, 0.05)
	p.spread = 2.0
	p.gravity = Vector3.ZERO
	p.initial_velocity_min = 19.0
	p.initial_velocity_max = 23.0
	p.visibility_aabb = AABB(Vector3(-30, -30, -30), Vector3(60, 40, 60))
	p.set_meta("base_amount", p.amount)
	p.add_to_group("quality_particles")
	return p


## Droplets jumping up where the rain hits the street.
func _make_splash() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = 220
	p.lifetime = 0.3
	p.preprocess = 0.3   # pre-warmed: alpha particles that have not spawned yet show up as a dark blot
	p.mesh = FxAssets.quad("droplet", 0.09)
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(16, 0, 16)
	p.direction = Vector3.UP
	p.spread = 35.0
	p.gravity = Vector3(0, -9, 0)
	p.initial_velocity_min = 0.9
	p.initial_velocity_max = 1.8
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.1
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 1.0), Vector2(1, 0.4)])
	p.color_ramp = FxAssets.grad([0.0, 1.0], [Color(0.85, 0.9, 1.0, 0.6), Color(0.8, 0.85, 0.95, 0.0)])
	p.visibility_aabb = AABB(Vector3(-20, -2, -20), Vector3(40, 4, 40))
	p.set_meta("base_amount", p.amount)
	p.add_to_group("quality_particles")
	return p


## Rings spreading on the wet ground where drops land.
func _make_ripples() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = 150
	p.lifetime = 0.5
	p.mesh = FxAssets.quad("ground_ring", 0.55, 0.55, true)
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(14, 0, 14)
	p.gravity = Vector3.ZERO
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.2
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.15), Vector2(0.4, 0.75), Vector2(1, 1.0)])
	p.color_ramp = FxAssets.grad([0.0, 0.15, 1.0], [Color(0.32, 0.35, 0.4, 0.0), Color(0.32, 0.35, 0.4, 0.8),
		Color(0.3, 0.33, 0.38, 0.0)])
	p.visibility_aabb = AABB(Vector3(-18, -1, -18), Vector3(36, 2, 36))
	p.set_meta("base_amount", p.amount)
	p.add_to_group("quality_particles")
	return p


func _process(delta: float) -> void:
	if not raining and _snow == null:
		return
	amount = move_toward(amount, _target, delta * 0.08)
	if _snow:
		_apply()
		return
	var c := get_viewport().get_camera_3d()
	if c:
		var f := c.global_position
		_rain.global_position = Vector3(f.x, f.y + 11.0, f.z) - c.global_basis.z * 8.0
		var pl := Game.player as Node3D
		var g := pl.global_position if is_instance_valid(pl) else f
		_splash.global_position = Vector3(g.x, 0.08, g.z)
		_ripples.global_position = Vector3(g.x, 0.03, g.z)
	_rain.emitting = amount > 0.05
	_splash.emitting = amount > 0.2
	_ripples.emitting = amount > 0.2
	_apply()
	if amount > 0.5 and not Game.cinematic:
		_thunder_t -= delta
		if _thunder_t <= 0.0:
			_thunder_t = randf_range(28.0, 60.0)
			lightning()


func lightning() -> void:
	if day:
		day.flash(1.0)
		get_tree().create_timer(0.16, false).timeout.connect(func(): day.flash(0.7))
	get_tree().create_timer(randf_range(0.5, 1.6), false).timeout.connect(
			func(): Sfx.play("thunder", null, -4.0, randf_range(0.9, 1.05), 0.0))


func _apply() -> void:
	var w := amount
	if _snow:
		if day:
			day.rain = w * 0.8
			if day.sun:
				var c := day.sun.light_color.lerp(Color(0.85, 0.92, 1.0), 0.45 + 0.4 * w) * clampf(day.sun.light_energy * 0.62, 0.55, 1.05)
				_snow.light_up(Color(c.r, c.g, c.b))
		_snow.heavy = w
		_snow.wind = Vector3(lerpf(0.5, 2.6, w), 0.0, lerpf(0.2, 0.9, w))
		return
	if day:
		day.rain = w
	Sfx.set_loop("rain_loop", lerpf(-60.0, -11.0, sqrt(w)), 0.5)
	Sfx.wet = w
	for m in level.ground_mats:
		m.set_shader_parameter("wet", w)   # darker, glossy, water standing in the joints (GroundShading)
