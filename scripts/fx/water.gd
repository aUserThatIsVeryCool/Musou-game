class_name Water
extends RefCounted
## Everything the Fire Chief makes wet: geysers out of a burst main (Water.Geyser), splashes, puddles, steam, spray that
## rains down, and water dripping off soaked soldiers. The jet from his hose is WaterJet. All of it is thin enough to see
## through, and next to nothing of it is drawn between the play camera and the hero (the "water" and "mist" materials).

const TINT := Color(0.86, 0.93, 0.98)
const NEAR := 55.0              # nothing of it is made further than this from the camera
const PUDDLES := 26
const FOAMS := 26
const DRIPS := 14

static var _puddles: Array = []
static var _foams: Array = []
static var _drips: Array = []


## A particle emitter for water: "water_drop" (stretched along its flight), "mist" or "spray". It starts switched off.
static func emitter(parent: Node, mat: String, w: float, h: float, amount: int, life: float) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.emitting = false
	p.local_coords = false
	p.set_meta("base_amount", amount)
	p.add_to_group("quality_particles")
	p.amount = maxi(4, int(amount * [0.45, 0.75, 1.0][clampi(Settings.quality, 0, 2)]))
	p.lifetime = life
	p.mesh = FxAssets.quad(mat, w, h)
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.02
	p.direction = Vector3.UP
	p.layers = CharShading.LAYER
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.visibility_aabb = AABB(Vector3(-16, -6, -16), Vector3(32, 18, 32))
	if mat != "water_drop":
		p.lifetime_randomness = 0.3
		p.angle_max = 360.0
		p.anim_offset_max = 1.0
		p.spread = 85.0
		p.gravity = Vector3(0, 0.4, 0)
		p.initial_velocity_min = 0.5
		p.initial_velocity_max = 1.7
		p.damping_min = 0.8
		p.damping_max = 1.6
		p.scale_amount_min = 0.7
		p.scale_amount_max = 1.5
		p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.45), Vector2(0.4, 1.0), Vector2(1, 1.5)])
		p.color_ramp = FxAssets.grad([0.0, 0.15, 0.55, 1.0], [Color(TINT, 0.0), Color(TINT, 0.3), Color(TINT, 0.15),
			Color(TINT, 0.0)])
		p.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	else:
		p.particle_flag_align_y = true
		p.gravity = Vector3(0, -WaterJet.GRAVITY, 0)
		p.lifetime_randomness = 0.35
		p.scale_amount_min = 0.6
		p.scale_amount_max = 1.5
		p.color_ramp = FxAssets.grad([0.0, 0.7, 1.0], [Color(TINT, 0.85), Color(TINT, 0.7), Color(TINT, 0.0)])
	parent.add_child(p)
	return p


static func _host() -> Node:
	if Game.battle != null and is_instance_valid(Game.battle):
		return Game.battle
	return Game.level if Game.level != null and is_instance_valid(Game.level) else null


## Whether there is water below `p` instead of ground (the harbour), or a gorge.
static func under(p: Vector3) -> bool:
	var lv := Game.level as Level
	return lv != null and lv.deep and lv.over_water(p)


## The height of the ground, or of the water (or the bottom of the gorge), at `p`.
static func surface(p: Vector3) -> float:
	return (Game.level as Level).below(p) if under(p) else Level.step_lift(p)


static func _far(at: Vector3, most := NEAR) -> bool:
	return Fx._cam_dist(at) > most


## Wet ground: a dark, glossy patch that dries again. The oldest makes room for a new one.
static func puddle(at: Vector3, radius: float, secs := 11.0) -> void:
	var host := _host()
	if host == null or _far(at) or under(at):
		return
	_puddles = _puddles.filter(func(q): return is_instance_valid(q))
	var m: MeshInstance3D
	if _puddles.size() >= PUDDLES:
		m = _puddles.pop_front()
		(m.get_meta("dry") as Tween).kill()
	else:
		m = MeshInstance3D.new()
		m.mesh = FxAssets.quad("puddle", 2.0, 2.0, true)
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		host.add_child(m)
	_puddles.append(m)
	m.global_transform = Transform3D(Basis(Vector3.UP, randf() * TAU).scaled(Vector3.ONE * radius),
			Vector3(at.x, Level.step_lift(at) + 0.022 + 0.0007 * (_puddles.size() % 9), at.z))
	m.set_instance_shader_parameter(&"shape", randf() * 40.0)
	var wet := func(v: float): m.set_instance_shader_parameter(&"wet", v)
	wet.call(0.05)
	var t := m.create_tween()
	t.tween_method(wet, 0.05, 1.0, 0.35).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	t.tween_interval(secs * 0.55)
	t.tween_method(wet, 1.0, 0.0, secs * 0.45)
	m.set_meta("dry", t)


## White water on the harbour, where something went in at `at`: a patch that spreads to `r` metres round, tears into lace
## and is gone after `secs` seconds. The oldest makes room for a new one.
static func foam(at: Vector3, r: float, secs := 6.0) -> void:
	var host := _host()
	if host == null or _far(at, 60.0 + 14.0 * r) or not under(at):
		return
	_foams = _foams.filter(func(q): return is_instance_valid(q))
	if _foams.size() >= FOAMS:
		(_foams.pop_front() as Node).queue_free()
	var m := MeshInstance3D.new()
	m.mesh = FxAssets.quad("foam", 2.0, 2.0, true)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	host.add_child(m)
	_foams.append(m)
	m.global_transform = Transform3D(Basis(Vector3.UP, randf() * TAU).scaled(Vector3(r, 1.0, r) * 1.2),
			Vector3(at.x, Sea.LEVEL + 0.12 + 0.0015 * (_foams.size() % 9), at.z))
	m.set_instance_shader_parameter(&"shape", randf() * 40.0)
	m.set_instance_shader_parameter(&"age", 0.0)
	var t := m.create_tween()
	t.tween_method(func(v: float): m.set_instance_shader_parameter(&"age", v), 0.0, 1.0, secs)
	t.tween_callback(m.queue_free)


## A shell goes off in the water, or something as heavy comes down in it: a white column of `high` metres that falls back
## as spray, a foot of white water round it.
static func fountain(at: Vector3, high: float) -> void:
	var host := _host()
	if host == null or _far(at, 70.0 + 14.0 * high):
		return
	var p := Vector3(at.x, surface(at), at.z)
	var k := high / 15.0                   # as big as the near miss at the cruiser: 1
	var up := sqrt(2.0 * 15.0 * high)
	var white := [Color(0.93, 0.97, 1.0, 0.0), Color(0.93, 0.97, 1.0, 0.95), Color(0.88, 0.93, 0.97, 0.75), Color(0.85, 0.91, 0.95, 0.0)]
	var secs := 2.4 * sqrt(k)
	for e in [[26, 5.0, 4.0, 0.25, 1.05, secs, 2.0], [22, 3.6, 13.0, 0.1, 0.6, secs * 0.8, 2.6], [16, 6.0, 78.0, 0.12, 0.34, secs, 5.0]]:
		var s := emitter(host, "spray", float(e[1]) * k, float(e[1]) * 1.25 * k, e[0], e[5])      # core, spray, foot
		s.position = p
		s.one_shot = true
		s.explosiveness = 0.86
		s.lifetime_randomness = 0.15
		s.emission_sphere_radius = float(e[6]) * k
		s.spread = e[2]
		s.gravity = Vector3(0.6, -15.0 if float(e[2]) < 60.0 else -4.0, 0)
		s.damping_min = 0.0
		s.damping_max = 0.5
		s.initial_velocity_min = up * float(e[3])
		s.initial_velocity_max = up * float(e[4])
		s.scale_amount_curve = FxAssets.curve([Vector2(0, 0.45), Vector2(0.35, 0.8), Vector2(1, 1.7)])
		s.color_ramp = FxAssets.grad([0.0, 0.05, 0.55, 1.0], white)
		s.visibility_aabb = AABB(Vector3(-40, -10, -40), Vector3(80, 70, 80))
		s.emitting = true
		_later(s, secs + 1.0)
	foam(p, high * 0.62, 5.0 + high * 0.25)


## A hull goes in, moving along `way`: the water is thrown up on both sides of it, low and wide (`half`: metres from its
## middle to its side).
static func surge(at: Vector3, way: Vector3, half: float, power := 1.0) -> void:
	var host := _host()
	if host == null or _far(at, 150.0):
		return
	var turn := Basis(Vector3.UP, atan2(-way.z, way.x))         # x runs along `way`
	for s in [-1.0, 1.0]:
		var p := emitter(host, "spray", 3.0 * power, 2.6 * power, 54, 1.5)
		p.global_transform = Transform3D(turn, Vector3(at.x, Sea.LEVEL + 0.2, at.z) + turn.z * half * s)
		p.one_shot = true
		p.explosiveness = 0.5
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
		p.emission_box_extents = Vector3(4.5, 0.3, 0.8)
		p.direction = Vector3(0.5, 1.0, 0.95 * s).normalized()
		p.spread = 20.0
		p.gravity = Vector3(0, -13.0, 0)
		p.damping_min = 0.0
		p.damping_max = 0.6
		p.initial_velocity_min = 3.5 * power
		p.initial_velocity_max = 12.0 * power
		p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(0.4, 0.9), Vector2(1, 1.6)])
		p.color_ramp = FxAssets.grad([0.0, 0.06, 0.55, 1.0], [Color(0.93, 0.97, 1.0, 0.0), Color(0.93, 0.97, 1.0, 0.9),
				Color(0.9, 0.95, 0.98, 0.6), Color(0.88, 0.93, 0.97, 0.0)])
		p.visibility_aabb = AABB(Vector3(-30, -10, -30), Vector3(60, 40, 60))
		p.emitting = true
		_later(p, 4.0)
		var d := emitter(host, "water_drop", 0.08, 0.7, 90, 1.5)
		d.global_transform = p.global_transform
		d.one_shot = true
		d.explosiveness = 0.6
		d.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
		d.emission_box_extents = Vector3(4.0, 0.2, 0.6)
		d.direction = p.direction
		d.spread = 26.0
		d.initial_velocity_min = 6.0 * power
		d.initial_velocity_max = 15.0 * power
		d.visibility_aabb = p.visibility_aabb
		d.emitting = true
		_later(d, 4.0)
		foam(p.global_position + turn.z * s * 2.0 * power, 6.5 * power, 9.0)
	Sfx.event("water_blast", Vector3(at.x, Sea.LEVEL, at.z), 3.0 * power, 0.85)


static func _later(p: Node, secs: float) -> void:
	p.create_tween().tween_callback(p.queue_free).set_delay(secs)


## Water puts out what burns within `r` metres of `at`: pools of burning petrol at once, a burning building little by
## little (`amount`: 1 puts one out).
static func douse(at: Vector3, r: float, amount := 1.0) -> void:
	Effects.douse(at, r)
	var bt = Game.battle
	if bt != null and is_instance_valid(bt) and bt.get("fires") != null:
		(bt.fires as Fires).douse(at, r, amount)


## Soaked to the skin for `secs` seconds: they drip, and slowly dry again. Soldiers can't shoot meanwhile (Enemy.soak).
static func drench(u: Unit, secs := 9.0) -> void:
	if u is Enemy and (u as Enemy).kind != Enemy.Kind.BOSS:
		(u as Enemy).soak(secs)
		return
	CharShading.set_soaked(u.meshes, 1.0)
	drip(u, minf(secs, 6.0))
	if u.has_meta("drying"):
		var old = u.get_meta("drying")
		if old is Tween and (old as Tween).is_valid():
			(old as Tween).kill()
	var t := u.create_tween()
	t.tween_interval(secs * 0.4)
	t.tween_method(func(v: float): CharShading.set_soaked(u.meshes, v), 1.0, 0.0, secs * 0.6)
	u.set_meta("drying", t)


## Drops running off a soaked soldier for a while.
static func drip(u: Node3D, secs: float) -> void:
	if _far(u.global_position, 26.0):
		return
	_drips = _drips.filter(func(q): return is_instance_valid(q) and q.is_inside_tree())
	if _drips.size() >= DRIPS or u.has_node("drip"):
		return
	var p := emitter(u, "water_drop", 0.016, 0.12, 9, 0.45)
	p.name = "drip"
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(0.24, 0.42, 0.18)
	p.position = Vector3(0, 1.15, 0)
	p.initial_velocity_min = 0.0
	p.initial_velocity_max = 0.3
	p.emitting = true
	_drips.append(p)
	var t := p.create_tween()
	t.tween_interval(secs)
	t.tween_callback(p.queue_free)


## Spray raining down on a circle of `r` metres for `secs` seconds.
static func rain(at: Vector3, r: float, secs: float) -> void:
	var host := _host()
	if host == null or _far(at):
		return
	var p := emitter(host, "water_drop", 0.018, 0.34, int(26 * r), 0.62)
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
	p.emission_ring_axis = Vector3.UP
	p.emission_ring_radius = r
	p.emission_ring_inner_radius = r * 0.24         # not on the hero in the middle of it
	p.emission_ring_height = 1.6
	p.spread = 8.0
	p.direction = Vector3.DOWN
	p.initial_velocity_min = 4.0
	p.initial_velocity_max = 6.0
	p.color_ramp = FxAssets.grad([0.0, 0.15, 0.85, 1.0], [Color(TINT, 0.0), Color(TINT, 0.5), Color(TINT, 0.45), Color(TINT, 0.0)])
	p.global_position = at + Vector3(0, 4.6, 0)
	p.emitting = true
	var t := p.create_tween()
	t.tween_interval(secs)
	t.tween_callback(func(): p.emitting = false)
	t.tween_interval(0.8)
	t.tween_callback(p.queue_free)


## A geyser out of the street: `high` metres, `wide` metres across, kept up for `hold` seconds. Null if it is too far off.
static func geyser(at: Vector3, high: float, wide: float, hold: float) -> Geyser:
	var host := _host()
	if host == null or _far(at):
		return null
	var g := Geyser.new()
	g.high = high
	g.wide = wide
	g.hold = hold
	g.position = Vector3(at.x, surface(at), at.z)
	host.add_child(g)
	puddle(at, wide * 1.7)
	Fx.splash(g.position + Vector3(0, 0.1, 0), Vector3.UP, 1.4)
	return g


class Geyser extends MeshInstance3D:
	const RISE := 0.2           # seconds until it stands
	const FALL := 0.45          # and until it has sunk back
	const ROWS := 12

	var high := 4.0
	var wide := 0.6
	var hold := 0.5
	var _age := 0.0
	var _kick := 0.0            # a fresh push from below: it shoots up higher for a moment
	var _im := ImmediateMesh.new()
	var _drops: CPUParticles3D
	var _mist: CPUParticles3D
	var _seed := randf() * 30.0

	func _ready() -> void:
		mesh = _im
		material_override = FxAssets.mat("water")
		cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		extra_cull_margin = 12.0
		var up := sqrt(2.0 * 13.0 * high)
		_drops = Water.emitter(self, "water_drop", 0.04, 0.26, int(18 + 12 * high), 2.0 * up / 13.0 * 0.9)
		_drops.emission_sphere_radius = wide * 0.22
		_drops.spread = 9.0
		_drops.gravity = Vector3(0, -13.0, 0)
		_drops.initial_velocity_min = up * 0.62
		_drops.initial_velocity_max = up * 1.04
		_drops.emitting = true
		_mist = Water.emitter(self, "mist", 1.3, 1.3, 9, 0.9)
		_mist.emission_sphere_radius = wide * 0.9
		_mist.position.y = 0.3
		_mist.emitting = true

	## The pressure rises for a moment (`by`: how much higher it goes, 1: twice as high).
	func push(by: float) -> void:
		_kick = maxf(_kick, by)
		Fx.splash(global_position + Vector3(0, high * 0.6, 0), Vector3.UP, 1.5)

	## It has `secs` seconds left.
	func last(secs: float) -> void:
		hold = maxf(_age - RISE, 0.0) + secs

	func _process(delta: float) -> void:
		_age += delta
		_kick = maxf(0.0, _kick - _kick * 3.2 * delta - 0.05 * delta)
		var over := _age - RISE - hold
		if over > 0.0 and _drops.emitting:
			_drops.emitting = false
			_mist.emitting = false
		if over > FALL + _drops.lifetime:
			queue_free()
			return
		_im.clear_surfaces()
		var cam := get_viewport().get_camera_3d()
		if cam == null or over > FALL:
			return
		var h := high * (1.0 - pow(1.0 - clampf(_age / RISE, 0.0, 1.0), 2.4)) * (0.95 + 0.05 * sin(_age * 23.0 + _seed)) \
				* (1.0 + _kick * 0.6)
		var fade := 1.0
		if over > 0.0:
			var k := over / FALL
			h *= 1.0 - k * k * 0.8
			fade = 1.0 - k
		var to := cam.global_position - global_position
		var side := Vector3(to.z, 0.0, -to.x).normalized()
		for layer in 2:
			_im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
			for i in ROWS + 1:
				var f := float(i) / ROWS
				var w := wide * (0.3 + 0.32 * f + 0.62 * smoothstep(0.62, 1.0, f)) * (1.9 if layer == 0 else 1.0) * 0.5
				var brk := clampf(0.12 + 0.8 * f * f + (0.3 if layer == 0 else 0.0), 0.0, 1.0)
				var al := (0.42 if layer == 0 else 1.0) * fade * (1.0 - smoothstep(0.78, 1.0, f)) * smoothstep(0.0, 0.05, f + 0.03)
				var at := Vector3(0, h * f, 0) + side * sin(f * 5.0 + _age * 9.0 + _seed) * 0.04 * f * wide
				for s in [-1.0, 1.0]:
					_im.surface_set_normal(side)
					_im.surface_set_color(Color(brk, float(layer), 0.0, al))
					_im.surface_set_uv(Vector2(_seed + h * f * 1.1 - _age * 13.0, 0.5 + 0.5 * s))
					_im.surface_add_vertex(at + side * w * s)
			_im.surface_end()
