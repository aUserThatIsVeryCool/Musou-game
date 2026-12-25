extends Node3D
## Visual effects: hit sparks, dust, shockwaves, explosions, muzzle flashes, flames and smoke.
## Every burst is a set of pooled one-shot CPUParticles3D emitters that are built once and restarted
## on demand, flash lights are pooled too and all materials / meshes / textures are shared (FxAssets),
## so hundreds of hits a minute with 150+ fighters stay cheap. Particle counts follow the graphics
## quality, and effects far from the camera are trimmed or skipped.

const SOFT := preload("res://assets/textures/particle_soft.png")
const SPARK := preload("res://assets/textures/particle_spark.png")
const FAR := 90.0          # effects further than this from the camera are not spawned at all
const DETAIL := 42.0       # beyond this only the main layer of small effects is spawned
const QUALITY := [0.5, 0.75, 1.0]
const LIGHTS := 10         # pooled flash lights (a burst of gunfire must not add dozens of lights)

var _pools := {}                         # name -> {"sets": [[CPUParticles3D, ...], ...], "i": next}
var _lights: Array[OmniLight3D] = []
var _light_age := PackedFloat32Array()
var _light_len := PackedFloat32Array()
var _light_e := PackedFloat32Array()
var _ghosts := {}                        # model name -> pooled afterimage ghosts, oldest first
var _numbers: Array[Label3D] = []
var _i_num := 0
var _num_font: Font
var _quality := -1
var _tint_t := 0.0
var _shot_pos := Vector3.ZERO            # the last bullet fired: muzzle_flash points the flash along it
var _shot_dir := Vector3.ZERO
var _shot_ms := -1000


## A flamethrower jet: the flame emitter itself plus a hot core, smoke and embers that follow its
## `emitting` flag (callers only ever switch the jet on and off).
class FlameJet extends CPUParticles3D:
	var subs: Array[CPUParticles3D] = []

	func _process(_delta: float) -> void:
		for s in subs:
			if s.emitting != emitting:
				s.emitting = emitting


## The Compatibility renderer does not set its blending again when the last solid thing it has drawn was lit by a lamp
## with a shadow: a glowing effect drawn right after that comes out as bright squares (the sparks in the main menu did).
## One see-through thing that is always drawn before all others (nothing of it can be seen) makes it do so.
func _reset_blending() -> void:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(0, 0, 0, 0)
	m.render_priority = Material.RENDER_PRIORITY_MIN
	var q := QuadMesh.new()
	q.size = Vector2.ONE * 0.01
	q.material = m
	var mi := MeshInstance3D.new()
	mi.mesh = q
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(Vector3.ONE * -5000.0, Vector3.ONE * 10000.0)   # wherever the camera looks
	add_child(mi)


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	_quality = Settings.quality
	if RenderingServer.get_current_rendering_method() == "gl_compatibility":
		_reset_blending()
	_pool("spark", 24, _make_spark_set.bind(false))
	_pool("spark_big", 14, _make_spark_set.bind(true))
	_pool("crit", 6, _make_crit_set)
	_pool("motes", 6, _make_motes)
	_pool("dust", 16, _make_dust)
	_pool("debris", 8, _make_debris)
	_pool("ring", 10, _make_ground_ring)
	_pool("boom", 6, _make_boom_set)
	_pool("scorch", 6, _make_scorch)
	_pool("muzzle", 12, _make_muzzle_set)
	_pool("splash", 14, _make_splash)
	_pool("steam", 6, _make_steam)
	_pool("feathers", 6, _make_feathers)
	_pool("casing", 8, _make_casing)
	for i in LIGHTS:
		var l := OmniLight3D.new()
		l.visible = false
		l.shadow_enabled = false
		add_child(l)
		_lights.append(l)
	_light_age.resize(LIGHTS)
	_light_len.resize(LIGHTS)
	_light_e.resize(LIGHTS)
	_num_font = Hud.heading_font()
	for i in 48:
		_numbers.append(_make_number())


## Hides the floating damage numbers still on screen (photo mode).
func hide_numbers() -> void:
	for n in _numbers:
		n.visible = false


func clear() -> void:
	for c in get_children():
		if c is CPUParticles3D:
			c.emitting = false
		elif c.has_meta("fx_temp"):
			c.queue_free()
	_ghosts.clear()
	for l in _lights:
		l.visible = false
	for n in _numbers:
		n.visible = false
	for l in _lines:
		l.visible = false


func _process(delta: float) -> void:
	_fade_lines(delta)
	for i in LIGHTS:
		var l := _lights[i]
		if not l.visible:
			continue
		_light_age[i] += delta
		var k := _light_age[i] / _light_len[i]
		if k >= 1.0:
			l.visible = false
		else:
			l.light_energy = _light_e[i] * (1.0 - k) * (1.0 - k)   # a sharp flash, then a quick fall-off
	_tint_t -= delta
	if _tint_t <= 0.0:
		_tint_t = 0.5
		_update_tint()
	if Settings.quality != _quality:
		_quality = Settings.quality
		for pool in _pools.values():
			for s in pool.sets:
				for p in s:
					(p as CPUParticles3D).amount = _scaled(int(p.get_meta("fx_base")))


## Smoke and dust are unshaded: dim them under a night sky so they don't glow in the dark.
func _update_tint() -> void:
	var t := Effects._night_tint()
	for m in FxAssets.tinted:
		var b: Color = m.get_meta("base_albedo", Color.WHITE)
		m.albedo_color = Color(b.r * t.r, b.g * t.g, b.b * t.b, b.a)


# --- pools ---------------------------------------------------------------------------------------

func _pool(pool_name: String, n: int, maker: Callable) -> void:
	var sets := []
	for i in n:
		sets.append(maker.call())
	_pools[pool_name] = {"sets": sets, "i": 0}


## The next set of a pool (round robin: the one that went off longest ago).
func _next(pool_name: String) -> Array:
	var pool: Dictionary = _pools[pool_name]
	var i: int = pool.i
	pool.i = (i + 1) % (pool.sets as Array).size()
	return pool.sets[i]


func _scaled(n: int) -> int:
	if n <= 2:
		return n
	return maxi(2, roundi(n * QUALITY[clampi(Settings.quality, 0, 2)]))


## A pooled one-shot emitter (all particles at once, world space, no gravity unless set). Keep them
## fully explosive: alpha-blended particles that have not been spawned yet are drawn as a dark blot at
## the emitter (so staggered one-shot smoke would flash a black puff the first time it is used).
func _ps(mesh: Mesh, amount: int, life: float) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.emitting = false
	p.one_shot = true
	p.explosiveness = 1.0
	p.set_meta("fx_base", amount)
	p.amount = _scaled(amount)
	p.lifetime = life
	p.mesh = mesh
	p.local_coords = false
	p.gravity = Vector3.ZERO
	p.layers = CharShading.LAYER   # blood and cracks on the ground must not be painted onto the dust above them
	add_child(p)
	return p


func _fire(p: CPUParticles3D, at: Vector3) -> void:
	p.global_position = at
	p.restart()


func _aim(p: CPUParticles3D, dir: Vector3, spread: float) -> void:
	if dir.length_squared() > 0.01:
		p.direction = dir.normalized()
		p.spread = spread
	else:
		p.direction = Vector3.UP
		p.spread = 180.0


func _ramp(p: CPUParticles3D, colors: Array) -> void:
	(p.color_ramp as Gradient).colors = PackedColorArray(colors)


func _cam_dist(p: Vector3) -> float:
	var c := get_viewport().get_camera_3d()
	return c.global_position.distance_to(p) if c else 0.0


static func _fade() -> Gradient:
	return FxAssets.grad([0.0, 1.0], [Color.WHITE, Color(1, 1, 1, 0)])


## A ramp whose colours are set on every spawn (white-hot -> colour -> faded).
static func _hot_ramp(mid: float = 0.3) -> Gradient:
	return FxAssets.grad([0.0, mid, 1.0], [Color.WHITE, Color.WHITE, Color(1, 1, 1, 0)])


# --- hit sparks ------------------------------------------------------------------------------------

func _make_spark_set(big: bool) -> Array:
	var flash := _ps(FxAssets.quad("flash", 1.6 if big else 1.0), 1, 0.12 if big else 0.08)
	flash.angle_max = 360.0
	flash.scale_amount_curve = FxAssets.curve([Vector2(0, 0.55), Vector2(0.2, 1.0), Vector2(1, 0.1)])
	flash.color_ramp = _fade()
	var st := _ps(FxAssets.quad("spark", 0.06 if big else 0.045, 0.8 if big else 0.5), 18 if big else 10,
			0.32 if big else 0.22)
	st.particle_flag_align_y = true
	st.spread = 180.0
	st.initial_velocity_min = 7.0 if big else 5.0
	st.initial_velocity_max = 17.0 if big else 11.0
	st.damping_min = 8.0
	st.damping_max = 18.0
	st.gravity = Vector3(0, -9.0, 0)
	st.lifetime_randomness = 0.45
	st.scale_amount_min = 0.6
	st.scale_amount_max = 1.2
	st.color_ramp = _hot_ramp()
	var set := [flash, st]
	if big:
		var em := _ps(FxAssets.quad("glow", 0.13), 8, 0.6)
		em.spread = 180.0
		em.initial_velocity_min = 2.0
		em.initial_velocity_max = 7.0
		em.damping_min = 2.0
		em.damping_max = 4.0
		em.gravity = Vector3(0, -6.0, 0)
		em.lifetime_randomness = 0.5
		em.scale_amount_min = 0.5
		em.scale_amount_max = 1.1
		em.scale_amount_curve = FxAssets.curve([Vector2(0, 1), Vector2(1, 0.2)])
		em.color_ramp = _hot_ramp(0.4)
		var ring := _ps(FxAssets.quad("ring", 1.0), 1, 0.16)
		ring.scale_amount_curve = FxAssets.curve([Vector2(0, 0.3), Vector2(0.35, 1.05), Vector2(1, 1.45)])
		ring.color_ramp = _fade()
		set.append_array([em, ring])
	return set


## Burst of sparks where a blow lands: a white-hot flash, streaks flying off and (heavy blows) glowing
## embers and a quick ring. `dir` (optional): the direction of the blow - the sparks spray along it.
func hit_spark(pos: Vector3, color: Color = Color(1.0, 0.6, 0.25), big: bool = false,
		dir: Vector3 = Vector3.ZERO) -> void:
	var d := _cam_dist(pos)
	if d > FAR:
		return
	var s: Array = _next("spark_big" if big else "spark")
	var hot := color.lerp(Color.WHITE, 0.6)
	var flash: CPUParticles3D = s[0]
	flash.color = FxAssets.hdr(color.lerp(Color.WHITE, 0.3), 2.6 if big else 2.0)
	_fire(flash, pos)
	if d > DETAIL and not big:
		return
	var st: CPUParticles3D = s[1]
	_ramp(st, [FxAssets.hdr(hot, 2.4), FxAssets.hdr(color, 1.8), Color(color.r, color.g * 0.45, color.b * 0.3, 0.0)])
	_aim(st, dir, 65.0)
	_fire(st, pos)
	if big:
		var em: CPUParticles3D = s[2]
		_ramp(em, [FxAssets.hdr(hot, 2.0), FxAssets.hdr(color, 1.6), Color(color.r, color.g * 0.3, color.b * 0.2, 0.0)])
		_aim(em, dir, 85.0)
		_fire(em, pos)
		var ring: CPUParticles3D = s[3]
		ring.color = FxAssets.hdr(color, 1.6)
		_fire(ring, pos)


func _make_crit_set() -> Array:
	var star := _ps(FxAssets.quad("flash", 3.0), 1, 0.2)
	star.angle_min = -12.0
	star.angle_max = 12.0
	star.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(0.18, 1.0), Vector2(1, 0.15)])
	star.color_ramp = _fade()
	var ring := _ps(FxAssets.quad("ring", 2.4), 1, 0.26)
	ring.scale_amount_curve = FxAssets.curve([Vector2(0, 0.15), Vector2(0.3, 0.85), Vector2(1, 1.25)])
	ring.color_ramp = _fade()
	return [star, ring]


func _make_motes() -> Array:
	var p := _ps(FxAssets.quad("glow", 0.14), 16, 0.8)
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.8
	p.direction = Vector3.UP
	p.spread = 35.0
	p.initial_velocity_min = 2.0
	p.initial_velocity_max = 6.0
	p.damping_min = 2.0
	p.damping_max = 3.0
	p.gravity = Vector3(0, 1.0, 0)
	p.lifetime_randomness = 0.4
	p.scale_amount_min = 0.4
	p.scale_amount_max = 1.1
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 1), Vector2(1, 0)])
	p.color_ramp = _hot_ramp(0.35)
	return [p]


## Rising glowing motes (fury, crits).
func _motes(pos: Vector3, color: Color, size: float) -> void:
	var p: CPUParticles3D = _next("motes")[0]
	p.emission_sphere_radius = 0.8 * size
	_ramp(p, [FxAssets.hdr(color.lerp(Color.WHITE, 0.5), 2.4), FxAssets.hdr(color, 2.0), Color(color, 0.0)])
	_fire(p, pos + Vector3(0, 0.4, 0))


func _big_flash(pos: Vector3, color: Color, ring_color: Color) -> void:
	var s: Array = _next("crit")
	(s[0] as CPUParticles3D).color = FxAssets.hdr(color, 2.6)
	_fire(s[0], pos)
	(s[1] as CPUParticles3D).color = FxAssets.hdr(ring_color, 1.6)
	_fire(s[1], pos)


## Strong feedback for a critical hit: big golden burst, star flash, rings, rising sparkles and light.
func crit_burst(pos: Vector3) -> void:
	if _cam_dist(pos) > FAR:
		return
	hit_spark(pos, Color(1.0, 0.82, 0.3), true)
	_big_flash(pos, Color(1.0, 0.92, 0.65), Color(1.0, 0.8, 0.3))
	_motes(pos - Vector3(0, 0.6, 0), Color(1.0, 0.78, 0.3), 0.7)
	flash_light(pos, Color(1.0, 0.8, 0.4), 6.0, 6.0, 0.2)


## Red energy burst used by the Fury (musou) attack.
func fury_burst(pos: Vector3) -> void:
	var c := Color(1.0, 0.2, 0.1)
	hit_spark(pos + Vector3(0, 1, 0), c, true)
	_big_flash(pos + Vector3(0, 1, 0), Color(1.0, 0.45, 0.3), c)
	_motes(pos, c, 1.5)
	shockwave(pos, 5.5, Color(1.0, 0.15, 0.1), 0.35)
	flash_light(pos + Vector3(0, 1.2, 0), Color(1.0, 0.25, 0.12), 5.0, 9.0, 0.3)


## Collecting a pickup (pos: where the item floated): a ring of its colour on the ground, motes rising
## and a quick light.
func pickup_burst(pos: Vector3, color: Color) -> void:
	if _cam_dist(pos) > FAR:
		return
	_floor_ring(Vector3(pos.x, 0.0, pos.z), 1.3, color, 0.4)
	_motes(Vector3(pos.x, 0.0, pos.z), color, 0.45)
	flash_light(pos + Vector3(0, 0.4, 0), color, 3.0, 4.5, 0.3)


const HEAL_COLOR := Color(0.42, 1.0, 0.5)

## Healing (a ration, a liberated outpost, freed prisoners): soft green motes spiral up around the fighter
## and follow them, a ring spreads at their feet and a warm light swells on them. frac: share of the
## health bar restored (more motes for a bigger heal).
func heal_glow(u: Node3D, frac: float) -> void:
	if not is_instance_valid(u) or _cam_dist(u.global_position) > FAR:
		return
	var c := HEAL_COLOR
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.3
	p.amount = maxi(6, _scaled(roundi(12.0 + 22.0 * clampf(frac / 0.3, 0.3, 1.0))))
	p.lifetime = 1.3
	p.mesh = FxAssets.quad("glow", 0.12)
	p.local_coords = true   # rises with the fighter as they run on
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
	p.emission_ring_axis = Vector3.UP
	p.emission_ring_radius = 0.6
	p.emission_ring_inner_radius = 0.3
	p.emission_ring_height = 1.2
	p.direction = Vector3.UP
	p.spread = 12.0
	p.initial_velocity_min = 0.5
	p.initial_velocity_max = 1.3
	p.gravity = Vector3(0, 0.9, 0)
	p.orbit_velocity_min = 0.25
	p.orbit_velocity_max = 0.45
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(0.3, 1.0), Vector2(1, 0.15)])
	p.color_ramp = FxAssets.grad([0.0, 0.2, 1.0], [Color(c, 0.0), FxAssets.hdr(c, 2.2), Color(c, 0.0)])
	p.position.y = 0.6
	u.add_child(p)
	p.emitting = true
	p.finished.connect(p.queue_free)
	_floor_ring(u.global_position, 1.6, c, 0.5)
	flash_light(u.global_position + Vector3(0, 1.2, 0), c.lerp(Color(1.0, 0.95, 0.8), 0.4), 2.6, 4.5, 0.5)


## A flat ring of light spreading on the ground (a shockwave without the dust).
func _floor_ring(pos: Vector3, radius: float, color: Color, time: float) -> void:
	var p: CPUParticles3D = _next("ring")[0]
	p.lifetime = maxf(time, 0.05)
	p.scale_amount_min = radius
	p.scale_amount_max = radius
	p.color = FxAssets.hdr(color, 1.4)
	_fire(p, pos + Vector3(0, 0.07, 0))


# --- water (see also Water, WaterJet) ---------------------------------------------------------------

func _make_splash() -> Array:
	var p := _ps(FxAssets.quad("water_drop", 0.036, 0.2), 26, 0.6)
	p.lifetime_randomness = 0.35
	p.particle_flag_align_y = true
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.16
	p.gravity = Vector3(0, -12.0, 0)
	p.color_ramp = FxAssets.grad([0.0, 0.7, 1.0], [Color(Water.TINT, 0.9), Color(Water.TINT, 0.7), Color(Water.TINT, 0.0)])
	var m := _ps(FxAssets.quad("mist", 0.9), 4, 0.6)
	m.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	m.emission_sphere_radius = 0.2
	m.angle_max = 360.0
	m.anim_offset_max = 1.0
	m.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(0.4, 1.0), Vector2(1, 1.5)])
	m.color_ramp = FxAssets.grad([0.0, 0.12, 1.0], [Color(Water.TINT, 0.0), Color(Water.TINT, 0.36), Color(Water.TINT, 0.0)])
	return [p, m]


## Water bursting on somebody or something, thrown on along `dir`.
func splash(pos: Vector3, dir: Vector3, size: float = 1.0) -> void:
	if _cam_dist(pos) > DETAIL:
		return
	var s := _next("splash")
	var p: CPUParticles3D = s[0]
	_aim(p, dir + Vector3(0, 0.45, 0), 52.0)
	p.initial_velocity_min = 1.8 * size
	p.initial_velocity_max = 6.4 * size
	p.scale_amount_min = 0.6 * size
	p.scale_amount_max = 1.4 * size
	_fire(p, pos)
	var m: CPUParticles3D = s[1]
	_aim(m, dir + Vector3(0, 0.3, 0), 60.0)
	m.initial_velocity_min = 0.6
	m.initial_velocity_max = 2.4 * size
	m.scale_amount_min = 0.6 * size
	m.scale_amount_max = 1.3 * size
	_fire(m, pos)


func _make_steam() -> Array:
	var p := _ps(FxAssets.quad("mist", 1.1), 12, 1.6)
	p.lifetime_randomness = 0.3
	p.explosiveness = 0.9
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.4
	p.direction = Vector3.UP
	p.spread = 38.0
	p.initial_velocity_min = 1.2
	p.initial_velocity_max = 3.4
	p.damping_min = 0.8
	p.damping_max = 1.6
	p.gravity = Vector3(0.2, 1.3, 0.1)
	p.angle_max = 360.0
	p.angular_velocity_min = -30.0
	p.angular_velocity_max = 30.0
	p.anim_offset_max = 1.0
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(0.4, 1.0), Vector2(1, 1.7)])
	p.color_ramp = FxAssets.grad([0.0, 0.1, 0.5, 1.0], [Color(0.94, 0.95, 0.96, 0.0), Color(0.94, 0.95, 0.96, 0.6),
		Color(0.92, 0.94, 0.95, 0.3), Color(0.92, 0.94, 0.95, 0.0)])
	p.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	return [p]


## Fire or a hot nozzle going out in a hiss.
func steam(pos: Vector3, size: float = 1.0) -> void:
	if _cam_dist(pos) > FAR:
		return
	var p: CPUParticles3D = _next("steam")[0]
	p.emission_sphere_radius = 0.4 * size
	p.scale_amount_min = 0.7 * size
	p.scale_amount_max = 1.5 * size
	_fire(p, pos)
	Sfx.event("steam", pos)


# --- dust, debris, shockwaves ----------------------------------------------------------------------

func _make_dust() -> Array:
	var p := _ps(FxAssets.quad("smoke", 1.0), 10, 1.1)
	p.lifetime_randomness = 0.35
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.5
	p.direction = Vector3.UP
	p.spread = 80.0
	p.flatness = 0.4
	p.initial_velocity_min = 1.0
	p.initial_velocity_max = 3.2
	p.damping_min = 2.5
	p.damping_max = 4.0
	p.gravity = Vector3(0, 0.7, 0)
	p.angle_max = 360.0
	p.angular_velocity_min = -40.0
	p.angular_velocity_max = 40.0
	p.scale_amount_min = 0.8
	p.scale_amount_max = 1.8
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.45), Vector2(0.35, 0.85), Vector2(1, 1.3)])
	p.anim_offset_max = 1.0
	var c := Color(0.66, 0.6, 0.53)
	p.color_ramp = FxAssets.grad([0.0, 0.1, 0.5, 1.0], [Color(c, 0.0), Color(c, 0.62), Color(c * 0.96, 0.36),
		Color(c, 0.0)])
	p.color_initial_ramp = FxAssets.grad([0.0, 1.0], [Color(0.85, 0.84, 0.82), Color(1.08, 1.06, 1.04)])
	p.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	return [p]


func dust(pos: Vector3, size: float = 1.0) -> void:
	var d := _cam_dist(pos)
	if d > FAR * 0.8:
		return
	var p: CPUParticles3D = _next("dust")[0]
	p.scale_amount_min = 0.8 * size
	p.scale_amount_max = 1.8 * size
	p.emission_sphere_radius = 0.5 * size
	p.initial_velocity_max = 3.2 * sqrt(maxf(size, 0.3))
	_fire(p, pos + Vector3(0, 0.2 + 0.12 * size, 0))
	if size >= 1.3 and d < DETAIL:
		_debris(pos, minf(size, 3.0) * 0.6, Color(0.38, 0.34, 0.3))


func _make_debris() -> Array:
	var p := _ps(FxAssets.quad("chip", 0.17), 12, 1.0)
	p.lifetime_randomness = 0.35
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.4
	p.direction = Vector3.UP
	p.spread = 55.0
	p.initial_velocity_min = 4.0
	p.initial_velocity_max = 9.0
	p.damping_min = 0.5
	p.damping_max = 1.0
	p.gravity = Vector3(0, -24.0, 0)
	p.angle_max = 360.0
	p.angular_velocity_min = -720.0
	p.angular_velocity_max = 720.0
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.3
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 1), Vector2(0.8, 1), Vector2(1, 0)])
	p.anim_offset_max = 1.0
	p.color_initial_ramp = FxAssets.grad([0.0, 1.0], [Color(0.7, 0.68, 0.66), Color(1.15, 1.1, 1.05)])
	p.color_ramp = FxAssets.grad([0.0, 0.3, 1.0], [Color.WHITE, Color.WHITE, Color.WHITE])
	return [p]


## Chips of stone / plaster thrown up by heavy impacts and explosions (they drop back into the ground).
func _debris(pos: Vector3, size: float, color: Color, hot := false) -> void:
	var p: CPUParticles3D = _next("debris")[0]
	p.color = color
	# chips blasted out of a fireball glow at first, then cool down
	_ramp(p, [Color(6.0, 3.2, 1.4), Color(1.0, 0.95, 0.9), Color.WHITE] if hot else [Color.WHITE, Color.WHITE,
		Color.WHITE])
	var k := sqrt(maxf(size, 0.2))
	p.initial_velocity_min = 3.5 * k
	p.initial_velocity_max = 8.0 * k
	p.emission_sphere_radius = 0.3 * size
	p.scale_amount_min = 0.5 * minf(k, 1.5)
	p.scale_amount_max = 1.3 * minf(k, 1.5)
	_fire(p, pos + Vector3(0, 0.3, 0))


## Somebody (or something) falls into the harbour: a crown of water, a spout and a ring that runs outwards.
func plunge(pos: Vector3, size: float = 1.0) -> void:
	var p := Vector3(pos.x, Sea.LEVEL + 0.05, pos.z)
	Sfx.event("body_splash", p, 3.0 * (size - 1.0), 1.0 / clampf(sqrt(size), 0.8, 1.3))
	if _cam_dist(p) > DETAIL:
		return
	splash(p, Vector3.UP, 1.5 * size)
	Water.foam(p, 2.0 * size, 4.5)
	if get_tree().get_node_count_in_group("spouts") < 6:
		var g := Water.geyser(p, 1.9 * size, 0.75 * size, 0.02)
		if g:
			g.add_to_group("spouts")


## Somebody has reached the bottom of a gorge: a puff of snow far below, and a thud.
func landed_below(pos: Vector3) -> void:
	if _cam_dist(pos) > 95.0:
		return
	Sfx.event("fall_far", pos)
	dust(pos + Vector3(0, 0.4, 0), 2.6)


## A shell (or a charge) goes off in the water: a white column that falls back as spray. No fire, no harm.
func water_blast(pos: Vector3, size: float = 1.0) -> void:
	var p := Vector3(pos.x, Water.surface(pos) + 0.05, pos.z)
	Sfx.event("water_blast", p, 3.0 * (size - 1.0), 1.0 / clampf(sqrt(size), 0.8, 1.3))
	get_tree().call_group("birds", "bang", p, 14.0 + 10.0 * size)
	if _cam_dist(p) < FAR:
		for i in 3:
			splash(p + Vector3(randf_range(-0.8, 0.8), 0.2, randf_range(-0.8, 0.8)) * size, Vector3.UP, 1.6 + 0.8 * size)
		Water.fountain(p, 8.0 * size)
	Game.shake(0.25 * size)


func _make_ground_ring() -> Array:
	var p := _ps(FxAssets.quad("shock", 2.0, 2.0, true), 1, 0.45)
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.1), Vector2(0.18, 0.6), Vector2(0.5, 0.88), Vector2(1, 1)])
	p.color_ramp = FxAssets.grad([0.0, 0.35, 1.0], [Color.WHITE, Color(1, 1, 1, 0.7), Color(1, 1, 1, 0)])
	return [p]


## Expanding ring on the ground (soft glowing ring with a faint shock disc inside), plus kicked-up dust.
func shockwave(pos: Vector3, radius: float, color: Color = Color(1.0, 0.5, 0.2), time: float = 0.45, dusty := true) -> void:
	if _cam_dist(pos) > FAR + radius:
		return
	var p: CPUParticles3D = _next("ring")[0]
	p.lifetime = maxf(time, 0.05)
	p.scale_amount_min = radius
	p.scale_amount_max = radius
	p.color = FxAssets.hdr(color, 1.3 if color.s > 0.35 else 0.85)   # dusty colours glow less
	_fire(p, pos + Vector3(0, 0.07, 0))
	if dusty:
		dust(pos, radius * 0.4)


# --- lights ----------------------------------------------------------------------------------------

## A short flash of light (pooled: when all lights are busy the faintest one is taken over).
func flash_light(pos: Vector3, color: Color, energy: float, rng: float, time: float) -> void:
	if _cam_dist(pos) - rng > 60.0:
		return
	var best := 0
	var best_left := INF
	for i in LIGHTS:
		if not _lights[i].visible:
			best = i
			break
		var left := _light_e[i] * (1.0 - _light_age[i] / _light_len[i])
		if left < best_left:
			best_left = left
			best = i
	var l := _lights[best]
	l.light_color = color
	l.light_energy = energy
	l.omni_range = rng
	l.global_position = pos
	l.visible = true
	_light_age[best] = 0.0
	_light_len[best] = maxf(time, 0.02)
	_light_e[best] = energy


# --- explosions ------------------------------------------------------------------------------------

func _make_boom_set() -> Array:
	var flash := _ps(FxAssets.quad("blast_flash", 5.0), 1, 0.18)
	flash.scale_amount_curve = FxAssets.curve([Vector2(0, 0.6), Vector2(0.15, 1.0), Vector2(1, 0.25)])
	flash.color_ramp = _fade()
	var fire := _ps(FxAssets.quad("fireball", 2.3), 18, 0.9)
	fire.lifetime_randomness = 0.35
	fire.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	fire.emission_sphere_radius = 0.7
	fire.direction = Vector3.UP
	fire.spread = 95.0
	fire.initial_velocity_min = 3.0
	fire.initial_velocity_max = 9.0
	fire.damping_min = 7.0
	fire.damping_max = 11.0
	fire.gravity = Vector3(0, 3.5, 0)
	fire.angle_max = 360.0
	fire.angular_velocity_min = -60.0
	fire.angular_velocity_max = 60.0
	fire.scale_amount_curve = FxAssets.curve([Vector2(0, 0.5), Vector2(0.15, 1.0), Vector2(1, 1.45)])
	fire.anim_offset_max = 1.0
	fire.color_ramp = FxAssets.grad([0.0, 0.1, 0.35, 0.7, 1.0], [Color(3.2, 2.8, 2.0, 1.0), Color(3.0, 1.6, 0.5, 1.0),
		Color(1.8, 0.55, 0.12, 0.85), Color(0.7, 0.16, 0.05, 0.45), Color(0.15, 0.05, 0.03, 0.0)])
	var smoke := _ps(FxAssets.quad("smoke", 2.7), 14, 3.0)
	smoke.lifetime_randomness = 0.3
	smoke.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	smoke.emission_sphere_radius = 1.0
	smoke.direction = Vector3.UP
	smoke.spread = 22.0
	smoke.initial_velocity_min = 1.2
	smoke.initial_velocity_max = 3.4
	smoke.damping_min = 0.8
	smoke.damping_max = 1.2
	smoke.gravity = Vector3(0.3, 0.9, 0.1)
	smoke.angle_max = 360.0
	smoke.angular_velocity_min = -20.0
	smoke.angular_velocity_max = 20.0
	smoke.scale_amount_curve = FxAssets.curve([Vector2(0, 0.5), Vector2(0.3, 1.0), Vector2(1, 1.8)])
	smoke.anim_offset_max = 1.0
	# the smoke only thickens once the fireball has burnt out (a dark puff in front of it reads as a hole)
	smoke.color_ramp = FxAssets.grad([0.0, 0.11, 0.3, 0.6, 1.0], [Color(0.14, 0.12, 0.1, 0.0),
		Color(0.14, 0.12, 0.1, 0.0), Color(0.18, 0.16, 0.14, 0.75), Color(0.27, 0.26, 0.25, 0.5),
		Color(0.36, 0.35, 0.35, 0.0)])
	smoke.color_initial_ramp = FxAssets.grad([0.0, 1.0], [Color(0.8, 0.8, 0.8), Color(1.2, 1.18, 1.15)])
	smoke.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	var st := _ps(FxAssets.quad("spark", 0.07, 1.0), 16, 0.6)
	st.particle_flag_align_y = true
	st.direction = Vector3.UP
	st.spread = 75.0
	st.initial_velocity_min = 10.0
	st.initial_velocity_max = 24.0
	st.damping_min = 4.0
	st.damping_max = 8.0
	st.gravity = Vector3(0, -14.0, 0)
	st.lifetime_randomness = 0.45
	st.scale_amount_min = 0.6
	st.scale_amount_max = 1.2
	st.color_ramp = FxAssets.grad([0.0, 0.3, 1.0], [Color(3.0, 2.4, 1.5, 1.0), Color(2.2, 0.9, 0.25, 1.0),
		Color(0.8, 0.2, 0.05, 0.0)])
	return [flash, fire, smoke, st]


func _make_scorch() -> Array:
	var p := _ps(FxAssets.quad("scorch", 1.0, 1.0, true), 1, 9.0)
	p.particle_flag_rotate_y = true
	p.angle_max = 360.0
	p.color = Color(0.06, 0.05, 0.045)
	p.color_ramp = FxAssets.grad([0.0, 0.02, 0.6, 1.0], [Color(1, 1, 1, 0), Color(1, 1, 1, 0.9),
		Color(1, 1, 1, 0.75), Color(1, 1, 1, 0)])
	return [p]


## Fireball, flash, smoke column, flying sparks and debris, a shock ring, a scorch mark and a light. `glow`: how bright the
## flash and the light are (less where several go off at once, or nothing but white is left of the picture).
func explosion(pos: Vector3, size: float = 1.0, glow := 1.0) -> void:
	Atmosphere.add_smoke(pos, 0.35 * size * glow)
	get_tree().call_group("birds", "bang", pos, 18.0 + 12.0 * size)
	var d := _cam_dist(pos)
	if d < FAR + 10.0 * size:
		var s: Array = _next("boom")
		var flash: CPUParticles3D = s[0]
		flash.scale_amount_min = size
		flash.scale_amount_max = size
		flash.color = FxAssets.hdr(Color(1.0, 0.8, 0.55), 2.5 * glow)
		_fire(flash, pos + Vector3(0, 1.0 * size, 0))
		var fire: CPUParticles3D = s[1]
		fire.scale_amount_min = 0.9 * size
		fire.scale_amount_max = 1.8 * size
		fire.emission_sphere_radius = 0.7 * size
		fire.initial_velocity_min = 3.0 * size
		fire.initial_velocity_max = 9.0 * size
		_fire(fire, pos + Vector3(0, 0.8, 0))
		var smoke: CPUParticles3D = s[2]
		smoke.scale_amount_min = 0.9 * size
		smoke.scale_amount_max = 1.8 * size
		smoke.emission_sphere_radius = 0.9 * size
		smoke.initial_velocity_min = 1.2 * size
		smoke.initial_velocity_max = 3.4 * size
		_fire(smoke, pos + Vector3(0, 1.0, 0))
		var st: CPUParticles3D = s[3]
		st.initial_velocity_min = 10.0 * sqrt(size)
		st.initial_velocity_max = 24.0 * sqrt(size)
		_fire(st, pos + Vector3(0, 0.6, 0))
		if d < DETAIL * 1.5:
			_debris(pos, 1.6 * size, Color(0.3, 0.27, 0.24), true)
		if pos.y < 2.0:
			var sc: CPUParticles3D = _next("scorch")[0]
			sc.scale_amount_min = 3.2 * size
			sc.scale_amount_max = 3.8 * size
			_fire(sc, Vector3(pos.x, 0.035, pos.z))
	shockwave(pos, 6.0 * size, Color(1.0, 0.45, 0.15), 0.6)
	flash_light(pos + Vector3(0, 2, 0), Color(1.0, 0.6, 0.3), 10.0 * glow, 14.0 * size, 0.7)
	Sfx.event("explosion", pos, 4.0 * (size - 1.0), 1.0 / clampf(sqrt(size), 0.8, 1.25))
	Game.shake(0.6 * size)
	var pl := Game.player as Node3D
	if is_instance_valid(pl):
		var near := 1.0 - clampf(pl.global_position.distance_to(pos) / 22.0, 0.0, 1.0)
		if near > 0.0:
			Game.rumble(0.6 * near, size * near, 0.35)


# --- guns ------------------------------------------------------------------------------------------

func _make_muzzle_set() -> Array:
	var star := _ps(FxAssets.quad("flash", 0.7), 1, 0.06)
	star.angle_max = 360.0
	star.scale_amount_curve = FxAssets.curve([Vector2(0, 0.8), Vector2(0.3, 1.0), Vector2(1, 0.2)])
	star.color_ramp = _fade()
	var cone := _ps(FxAssets.quad("muzzle", 0.28, 0.95), 1, 0.06)
	cone.particle_flag_align_y = true
	cone.spread = 0.0
	cone.initial_velocity_min = 0.4
	cone.initial_velocity_max = 0.4
	cone.scale_amount_curve = FxAssets.curve([Vector2(0, 0.7), Vector2(0.3, 1.0), Vector2(1, 0.4)])
	cone.color_ramp = _fade()
	var smoke := _ps(FxAssets.quad("smoke", 0.5), 4, 0.8)
	smoke.lifetime_randomness = 0.3
	smoke.spread = 20.0
	smoke.initial_velocity_min = 0.6
	smoke.initial_velocity_max = 1.8
	smoke.damping_min = 1.5
	smoke.damping_max = 2.5
	smoke.gravity = Vector3(0, 0.6, 0)
	smoke.angle_max = 360.0
	smoke.angular_velocity_min = -60.0
	smoke.angular_velocity_max = 60.0
	smoke.scale_amount_min = 0.6
	smoke.scale_amount_max = 1.1
	smoke.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(1, 1.7)])
	smoke.anim_offset_max = 1.0
	var c := Color(0.72, 0.7, 0.67)
	smoke.color_ramp = FxAssets.grad([0.0, 0.12, 1.0], [Color(c, 0.0), Color(c, 0.32), Color(c, 0.0)])
	var sp := _ps(FxAssets.quad("spark", 0.03, 0.32), 5, 0.14)
	sp.particle_flag_align_y = true
	sp.spread = 18.0
	sp.initial_velocity_min = 9.0
	sp.initial_velocity_max = 18.0
	sp.damping_min = 10.0
	sp.damping_max = 10.0
	sp.gravity = Vector3(0, -6.0, 0)
	sp.lifetime_randomness = 0.5
	sp.color_ramp = FxAssets.grad([0.0, 0.4, 1.0], [Color(3.0, 2.5, 1.6, 1.0), Color(2.2, 1.1, 0.35, 1.0),
		Color(1.0, 0.3, 0.1, 0.0)])
	return [star, cone, smoke, sp]


## Called by Projectile.launch: remembers the shot so muzzle_flash can point the flash along it.
func note_shot(from: Vector3, dir: Vector3) -> void:
	_shot_pos = from
	_shot_dir = dir.normalized()
	_shot_ms = Time.get_ticks_msec()


## Star flash and a forward flame tongue at the muzzle, a puff of smoke, a few sparks and a very short
## light. `dir` (optional): where the barrel points - taken from the bullet just fired if not given.
func muzzle_flash(pos: Vector3, dir: Vector3 = Vector3.ZERO) -> void:
	if dir == Vector3.ZERO and Time.get_ticks_msec() - _shot_ms < 80 and pos.distance_to(_shot_pos) < 0.8:
		dir = _shot_dir
	dir = dir.normalized() if dir.length_squared() > 0.01 else Vector3.ZERO
	Atmosphere.add_smoke(pos, 0.025)
	var d := _cam_dist(pos)
	if d > FAR * 0.8:
		return
	var s: Array = _next("muzzle")
	var star: CPUParticles3D = s[0]
	star.color = FxAssets.hdr(Color(1.0, 0.8, 0.5), 2.4)
	_fire(star, pos)
	if dir != Vector3.ZERO:
		var cone: CPUParticles3D = s[1]
		cone.direction = -dir           # the streak's bright head sits at the muzzle, the tail flares forward
		cone.color = Color(1.0, 0.72, 0.4)
		_fire(cone, pos + dir * 0.45)
	if d < DETAIL:
		var smoke: CPUParticles3D = s[2]
		_aim(smoke, dir if dir != Vector3.ZERO else Vector3.UP, 25.0)
		_fire(smoke, pos + dir * 0.2)
		var sp: CPUParticles3D = s[3]
		_aim(sp, dir, 20.0)
		_fire(sp, pos)
	if d < 32.0:
		flash_light(pos + dir * 0.3, Color(1.0, 0.75, 0.4), 3.0, 4.5, 0.07)


# --- the Owl's rifle -------------------------------------------------------------------------------

const LINES := 48
const BULLET := 420.0      # how fast the bullet runs ahead of its line (m/s of real time)

var _lines: Array[MeshInstance3D] = []       # made when the first one is needed
var _line_age := PackedFloat32Array()
var _line_len := PackedFloat32Array()
var _line_far := PackedFloat32Array()
var _i_line := 0


## The way of a bullet: a thin glowing line from `from` to `to` that hangs in the air, curls and falls apart within `time`
## real seconds (so it fades as fast as ever while time stands nearly still).
func shot_line(from: Vector3, to: Vector3, color := Color(1.0, 0.66, 0.26), width := 0.075, time := 0.45) -> void:
	var axis := to - from
	var far := axis.length()
	if far < 0.4 or _cam_dist((from + to) * 0.5) > FAR + far * 0.5:
		return
	if _lines.is_empty():
		var q := QuadMesh.new()
		for i in LINES:
			var mi := MeshInstance3D.new()
			mi.mesh = q
			mi.material_override = FxAssets.mat("shot_line")
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mi.extra_cull_margin = 1.0
			mi.layers = CharShading.LAYER
			mi.visible = false
			add_child(mi)
			_lines.append(mi)
		_line_age.resize(LINES)
		_line_len.resize(LINES)
		_line_far.resize(LINES)
	var l := _lines[_i_line]
	var side := axis.cross(Vector3.UP if absf(axis.y) < far * 0.95 else Vector3.RIGHT).normalized()
	l.global_transform = Transform3D(Basis(side * width, axis, side.cross(axis / far)), (from + to) * 0.5)
	var m := l.material_override as ShaderMaterial
	m.set_shader_parameter("tint", Vector3(color.r, color.g, color.b))
	m.set_shader_parameter("metres", far)
	m.set_shader_parameter("age", 0.0)
	m.set_shader_parameter("front", minf(5.0 / far, 1.0))
	l.visible = true
	_line_age[_i_line] = 0.0
	_line_len[_i_line] = maxf(time, 0.05)
	_line_far[_i_line] = far
	_i_line = (_i_line + 1) % LINES


func _fade_lines(delta: float) -> void:
	var real := delta / maxf(Engine.time_scale, 0.02)
	for i in _lines.size():
		if not _lines[i].visible:
			continue
		_line_age[i] += real
		var k := _line_age[i] / _line_len[i]
		if k >= 1.0:
			_lines[i].visible = false
			continue
		var m := _lines[i].material_override as ShaderMaterial
		m.set_shader_parameter("age", k)
		m.set_shader_parameter("front", minf((5.0 + _line_age[i] * BULLET) / _line_far[i], 1.0))


func _make_feathers() -> Array:
	var p := _ps(FxAssets.quad("feather", 0.055, 0.19), 8, 2.2)
	p.lifetime_randomness = 0.45
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.45
	p.direction = Vector3.UP
	p.spread = 80.0
	p.initial_velocity_min = 0.9
	p.initial_velocity_max = 2.6
	p.damping_min = 1.6
	p.damping_max = 2.4
	p.gravity = Vector3(0, -1.15, 0)
	p.scale_amount_min = 0.7
	p.scale_amount_max = 1.25
	p.color_ramp = FxAssets.grad([0.0, 0.75, 1.0], [Color.WHITE, Color.WHITE, Color(1, 1, 1, 0)])
	return [p]


## A few feathers come loose and float to the ground.
func feathers(pos: Vector3) -> void:
	if _cam_dist(pos) < DETAIL:
		_fire(_next("feathers")[0], pos)


func _make_casing() -> Array:
	var key := "casing"
	if not FxAssets._meshes.has(key):
		var c := CylinderMesh.new()
		c.top_radius = 0.0085
		c.bottom_radius = 0.011
		c.height = 0.075
		c.radial_segments = 7
		c.rings = 1
		c.material = FxAssets.mat("brass")
		FxAssets._meshes[key] = c
	var p := _ps(FxAssets._meshes[key], 1, 0.75)
	p.particle_flag_align_y = true
	p.spread = 14.0
	p.initial_velocity_min = 2.6
	p.initial_velocity_max = 3.4
	p.gravity = Vector3(0, -9.8, 0)
	return [p]


## An empty cartridge flies out of the bolt.
func casing(pos: Vector3, dir: Vector3) -> void:
	if _cam_dist(pos) < DETAIL * 0.5:
		var p: CPUParticles3D = _next("casing")[0]
		p.direction = (dir + Vector3(0, 0.9, 0)).normalized()
		_fire(p, pos)


# --- danger warnings -------------------------------------------------------------------------------

## Red warning before an attack that cannot be guarded and breaks through armour: a red star flares at
## the attacker's head (drawn over everything, so it shows through a crowd), with a red glint of light;
## wide slams also draw their reach on the ground as a red ring that fills up until the blow lands.
## lead: seconds until the blow. ring: reach of a slam (0 = none), centred `ring_offset` ahead.
func danger_flash(u: Node3D, lead: float, height: float = 1.75, ring: float = 0.0, ring_offset: float = 0.0) -> void:
	if u == null or not is_instance_valid(u) or _cam_dist(u.global_position) > FAR + 20.0:
		return
	var m := DangerMark.new()
	m.set_meta("fx_temp", true)
	m.unit = u
	m.life = maxf(lead, 0.2)
	m.height = height
	m.ring_r = ring
	m.ring_off = ring_offset
	add_child(m)
	flash_light(u.global_position + Vector3(0, height, 0), Settings.danger_color(), 3.5, 5.0, minf(lead, 0.4))


class DangerMark extends Node3D:
	static var _mats: Dictionary = {}
	static var _sign_tex: Texture2D
	var unit: Node3D
	var life := 0.5
	var height := 1.75
	var ring_r := 0.0
	var ring_off := 0.0
	var age := 0.0
	var _star: MeshInstance3D
	var _glow: MeshInstance3D
	var _ring: MeshInstance3D
	var _fill: MeshInstance3D
	var _sign: MeshInstance3D   # the colour-blind modes' "!" sign over the star

	static func _mat(tex: String, flat: bool) -> StandardMaterial3D:
		var key := tex + ("_flat" if flat else "") + str(Settings.colorblind)
		if not _mats.has(key):
			var m := StandardMaterial3D.new()
			m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
			m.albedo_texture = _sign_texture() if tex == "sign" else FxAssets.tex(tex)
			var energy := {"star": 2.4, "glow": 1.3, "ring": 1.6, "shock": 0.55}.get(tex, 1.5) as float
			m.albedo_color = FxAssets.hdr(Settings.danger_color(), energy)
			if tex == "sign":   # mixed, not added: it must read on a bright street too
				m.blend_mode = BaseMaterial3D.BLEND_MODE_MIX
				m.albedo_color = Settings.danger_color()
			if tex == "shock":
				m.albedo_color.a = 0.5   # the filling disc stays see-through: the fight must show through it
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
			m.disable_receive_shadows = true
			m.disable_fog = true
			if flat:
				m.render_priority = 2
			else:
				m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
				m.no_depth_test = true          # seen through the soldiers in between
				m.render_priority = 4
			_mats[key] = m
		return _mats[key]

	static func _quad(mat: Material, size: float, flat: bool) -> MeshInstance3D:
		var mi := MeshInstance3D.new()
		var q := QuadMesh.new()
		q.size = Vector2(size, size)
		if flat:
			q.orientation = PlaneMesh.FACE_Y
		mi.mesh = q
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		return mi

	## A warning triangle with a "!" in white on a dark ground (the material tints the white), drawn once.
	static func _sign_texture() -> Texture2D:
		if _sign_tex != null:
			return _sign_tex
		var n := 128
		var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
		img.fill(Color(0, 0, 0, 0))
		var a := Vector2(64, 8)
		var b := Vector2(122, 116)
		var c := Vector2(6, 116)
		for y in n:
			for x in n:
				var p := Vector2(x + 0.5, y + 0.5)
				var d := minf(minf(_edge_d(p, a, b), _edge_d(p, b, c)), _edge_d(p, c, a))
				var col := Color(0, 0, 0, 0)
				if _inside(p, a, b, c):
					col = Color(1, 1, 1, 1) if d < 11.0 else Color(0.06, 0.04, 0.03, 0.85)
				elif d < 3.0:
					col = Color(0.06, 0.04, 0.03, 0.85)   # a dark outline round the coloured edge
				if Rect2(57, 38, 14, 48).has_point(p) or p.distance_to(Vector2(64, 99)) < 8.0:
					col = Color(1, 1, 1, 1)
				img.set_pixel(x, y, col)
		img.generate_mipmaps()
		_sign_tex = ImageTexture.create_from_image(img)
		return _sign_tex

	static func _edge_d(p: Vector2, a: Vector2, b: Vector2) -> float:
		var ab := b - a
		var t := clampf((p - a).dot(ab) / ab.length_squared(), 0.0, 1.0)
		return p.distance_to(a + ab * t)

	static func _inside(p: Vector2, a: Vector2, b: Vector2, c: Vector2) -> bool:
		var d1 := (p - b).cross(a - b)
		var d2 := (p - c).cross(b - c)
		var d3 := (p - a).cross(c - a)
		return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))

	func _ready() -> void:
		_glow = _quad(_mat("glow", false), 1.2, false)
		_star = _quad(_mat("star", false), 1.35, false)
		add_child(_glow)
		add_child(_star)
		if Settings.danger_sign():
			_sign = _quad(_mat("sign", false), 0.95, false)
			add_child(_sign)
		if ring_r > 0.0:
			_ring = _quad(_mat("ring", true), ring_r * 2.0, true)
			_fill = _quad(_mat("shock", true), ring_r * 2.0, true)
			add_child(_ring)
			add_child(_fill)
		_follow()
		_shape()

	func _process(delta: float) -> void:
		age += delta
		if age >= life + 0.12 or not is_instance_valid(unit) or bool(unit.get("dead")):
			queue_free()
			return
		_follow()
		_shape()

	func _follow() -> void:
		var fwd: Vector3 = unit.global_transform.basis.z
		fwd.y = 0.0
		fwd = fwd.normalized() if fwd.length() > 0.01 else Vector3.FORWARD
		var base := unit.global_position
		_star.global_position = base + Vector3(0, height, 0) + fwd * 0.3
		_glow.global_position = _star.global_position
		if _sign:
			_sign.global_position = _star.global_position + Vector3(0, 0.95, 0)
		if _ring:
			var c := base + fwd * ring_off
			_ring.global_position = Vector3(c.x, 0.08, c.z)
			_fill.global_position = Vector3(c.x, 0.07, c.z)

	func _shape() -> void:
		# the star pops in big, flickers, then shrinks as the blow comes
		var pop := clampf(age / 0.06, 0.0, 1.0)
		var shrink := clampf((age - 0.12) / maxf(life - 0.12, 0.05), 0.0, 1.0)
		var s := pop * lerpf(1.25, 0.55, shrink) * (1.0 + 0.12 * sin(age * 60.0))
		if age > life:
			s *= 1.0 - (age - life) / 0.12
		_star.scale = Vector3.ONE * maxf(s, 0.001)
		_star.rotation.z = age * 2.5
		_glow.scale = Vector3.ONE * maxf(pop * lerpf(1.1, 0.7, shrink), 0.001)
		if _sign:   # the sign stays big and blinks: its shape, not only the colour, says "dodge"
			var blink := 1.0 if fmod(age, 0.16) < 0.11 or age > life else 0.6
			var out := 1.0 if age <= life else 1.0 - (age - life) / 0.12
			_sign.scale = Vector3.ONE * maxf(pop * blink * out, 0.001)
		if _ring:
			var k := clampf(age / life, 0.0, 1.0)
			_ring.scale = Vector3.ONE * (1.0 + 0.04 * sin(age * 30.0))
			_fill.scale = Vector3.ONE * maxf(k, 0.001)   # fills to the edge when the blow lands
			var fade := 1.0 if age <= life else 1.0 - (age - life) / 0.12
			_ring.transparency = 1.0 - fade
			_fill.transparency = 1.0 - fade * 0.8


# --- afterimages -----------------------------------------------------------------------------------

## A fading ghost of a unit in its current pose (dashes, blitz lunges): a glowing rim around a faint
## body. Ghosts are pooled per model (at most 4 alive per model).
func afterimage(u: Node3D, color: Color = Color(1.0, 0.25, 0.15)) -> void:
	if u == null or not is_instance_valid(u) or u.get("model_name") == null or String(u.model_name) == "":
		return
	var key := String(u.model_name)
	var list: Array = (_ghosts.get(key, []) as Array).filter(func(g): return is_instance_valid(g))
	var ghost: Node3D = null
	for g in list:
		if not (g as Node3D).visible:
			ghost = g
			break
	if ghost == null and list.size() >= 4:
		ghost = list[0]
	if ghost == null:
		ghost = _new_ghost(key)
	else:
		list.erase(ghost)
	list.append(ghost)
	_ghosts[key] = list
	ghost.global_transform = (u.model as Node3D).global_transform if u.get("model") else u.global_transform
	var src_ap: AnimationPlayer = u.get("anim")
	var ap := ghost.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and src_ap and src_ap.current_animation != "" and ap.has_animation(src_ap.current_animation):
		ap.play(src_ap.current_animation)
		ap.seek(src_ap.current_animation_position, true)
		ap.pause()
	var mat: ShaderMaterial = ghost.get_meta("mat")
	mat.set_shader_parameter("color", color)
	mat.set_shader_parameter("fade", 0.9)
	ghost.visible = true
	if ghost.has_meta("tween"):
		var old: Tween = ghost.get_meta("tween")
		if old and old.is_valid():
			old.kill()
	var t := ghost.create_tween()
	t.tween_property(mat, "shader_parameter/fade", 0.0, 0.45).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	t.tween_callback(func(): ghost.visible = false)
	ghost.set_meta("tween", t)


func _new_ghost(key: String) -> Node3D:
	var ghost: Node3D = Game.model(key).instantiate()
	ghost.set_meta("fx_temp", true)
	add_child(ghost)
	var mat := ShaderMaterial.new()
	mat.shader = FxAssets.shader("ghost")
	for mi in ghost.find_children("*", "MeshInstance3D", true, false):
		(mi as MeshInstance3D).material_override = mat
		(mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ghost.set_meta("mat", mat)
	ghost.visible = false
	return ghost


# --- continuous emitters (the caller owns them) ----------------------------------------------------

## Continuous flame jet (flamethrower troopers, burning wrecks). Returns the emitter; set .emitting.
## Shoots along local +Z: licking flame tongues (white-hot -> orange -> red), a bright core at the
## nozzle, embers and smoke rolling off the end.
func make_flame_jet(length: float = 6.0) -> CPUParticles3D:
	var q: float = QUALITY[clampi(Settings.quality, 0, 2)]
	var p := FlameJet.new()
	p.emitting = false
	p.amount = maxi(14, roundi(44 * q))
	p.lifetime = 0.45
	p.mesh = FxAssets.quad("flame", 0.95)
	p.direction = Vector3(0, 0, 1)
	p.spread = 9.0
	p.initial_velocity_min = length * 1.9
	p.initial_velocity_max = length * 2.5
	p.gravity = Vector3(0, 2.5, 0)
	p.damping_min = 1.0
	p.damping_max = 3.0
	p.angle_min = -30.0
	p.angle_max = 30.0
	p.angular_velocity_min = -40.0
	p.angular_velocity_max = 40.0
	p.scale_amount_min = 0.35
	p.scale_amount_max = 1.0
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.25), Vector2(0.5, 1.0), Vector2(1, 1.7)])
	p.anim_offset_max = 1.0
	# (dozens of overlapping additive tongues near the nozzle: keep the start warm, not white, or the
	# first metres of the jet burn out into one white glare under bloom)
	p.color_ramp = FxAssets.grad([0.0, 0.18, 0.55, 1.0], [Color(1.9, 1.45, 0.8, 0.85), Color(2.0, 0.9, 0.25, 0.9),
		Color(1.2, 0.3, 0.06, 0.6), Color(0.15, 0.05, 0.03, 0.0)])
	p.local_coords = false
	if length < 2.5:
		# short "jets" are burning wrecks rather than a pressurised nozzle: slower, wider, licking
		# tongues of flame (a dense, fast jet this short just reads as a white-hot blob)
		p.amount = maxi(10, roundi(26 * q))
		p.lifetime = 0.7
		p.spread = 26.0
		p.initial_velocity_min = 1.4
		p.initial_velocity_max = 2.8
		p.damping_min = 0.5
		p.damping_max = 1.5
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
		p.emission_sphere_radius = 0.35
		p.scale_amount_min = 0.7
		p.scale_amount_max = 1.3
		p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.5), Vector2(0.3, 1.0), Vector2(1, 0.5)])
		p.color_ramp = FxAssets.grad([0.0, 0.15, 0.5, 1.0], [Color(2.2, 1.5, 0.6, 0.0), Color(2.2, 1.2, 0.4, 1.0),
			Color(1.5, 0.42, 0.1, 0.7), Color(0.25, 0.07, 0.03, 0.0)])
	var k := maxf(1.0, length / 5.5)
	p.visibility_aabb = AABB(Vector3(-4, -2, -2) * k, Vector3(8, 6, 14) * k)
	if length >= 2.5:   # a pressurised jet: a hot, fast core straight out of the nozzle
		var core := _sub(p, FxAssets.quad("glow", 0.45), 10 * q, 0.16)
		core.direction = Vector3(0, 0, 1)
		core.spread = 4.0
		core.initial_velocity_min = length * 1.8
		core.initial_velocity_max = length * 2.2
		core.scale_amount_min = 0.6
		core.scale_amount_max = 1.0
		core.scale_amount_curve = FxAssets.curve([Vector2(0, 0.5), Vector2(1, 1.3)])
		core.color_ramp = FxAssets.grad([0.0, 1.0], [Color(2.2, 2.0, 1.6, 0.6), Color(2.2, 0.9, 0.2, 0.0)])
	var smoke := _sub(p, FxAssets.quad("smoke", 1.3), 12 * q, 1.3)
	smoke.preprocess = 1.3   # pre-warmed on first use: no dark blot from unspawned particles
	smoke.direction = Vector3(0, 0, 1)
	smoke.spread = 12.0
	smoke.initial_velocity_min = length * 1.2
	smoke.initial_velocity_max = length * 1.7
	smoke.damping_min = length * 1.1
	smoke.damping_max = length * 1.4
	smoke.gravity = Vector3(0, 2.2, 0)
	smoke.angle_max = 360.0
	smoke.angular_velocity_min = -30.0
	smoke.angular_velocity_max = 30.0
	smoke.scale_amount_min = 0.8
	smoke.scale_amount_max = 1.5
	smoke.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(1, 1.7)])
	smoke.anim_offset_max = 1.0
	smoke.color_ramp = FxAssets.grad([0.0, 0.25, 0.5, 1.0], [Color(0.1, 0.09, 0.08, 0.0),
		Color(0.12, 0.1, 0.09, 0.0), Color(0.16, 0.15, 0.14, 0.45), Color(0.25, 0.25, 0.25, 0.0)])
	smoke.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	var em := _sub(p, FxAssets.quad("spark", 0.04, 0.35), 10 * q, 0.6)
	em.particle_flag_align_y = true
	em.direction = Vector3(0, 0, 1)
	em.spread = 16.0
	em.initial_velocity_min = length * 1.4
	em.initial_velocity_max = length * 2.6
	em.damping_min = 2.0
	em.damping_max = 5.0
	em.gravity = Vector3(0, 2.0, 0)
	em.lifetime_randomness = 0.5
	em.color_ramp = FxAssets.grad([0.0, 0.4, 1.0], [Color(3.0, 2.4, 1.4, 1.0), Color(2.2, 0.8, 0.2, 1.0),
		Color(0.9, 0.2, 0.05, 0.0)])
	return p


func _sub(jet: FlameJet, mesh: Mesh, amount: float, life: float) -> CPUParticles3D:
	var s := CPUParticles3D.new()
	s.emitting = false
	s.amount = maxi(4, roundi(amount))
	s.lifetime = life
	s.mesh = mesh
	s.local_coords = false
	s.gravity = Vector3.ZERO
	jet.add_child(s)
	jet.subs.append(s)
	return s


## A steady fire (burning buildings, wrecks, barricades): licking flame tongues rising from a box of
## half size `extents`, optionally with sparks and embers whirled up by the heat. Always burning;
## add it where it should burn. Follows the graphics quality like the other ambient particles.
func make_burning(extents: Vector3, size: float = 1.1, embers: bool = true) -> CPUParticles3D:
	var qi := clampi(Settings.quality, 0, 2)
	var f := CPUParticles3D.new()
	f.amount = 22
	f.lifetime = 1.0
	f.mesh = FxAssets.quad("flame", size * 1.15)
	f.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	f.emission_box_extents = extents
	f.direction = Vector3.UP
	f.spread = 14.0
	f.initial_velocity_min = 1.4
	f.initial_velocity_max = 3.0
	f.gravity = Vector3(0, 1.5, 0)
	f.angle_min = -20.0
	f.angle_max = 20.0
	f.angular_velocity_min = -25.0
	f.angular_velocity_max = 25.0
	f.anim_offset_max = 1.0
	f.scale_amount_min = 0.7
	f.scale_amount_max = 1.6
	f.scale_amount_curve = FxAssets.curve([Vector2(0, 0.5), Vector2(0.3, 1.0), Vector2(1, 0.55)])
	f.color_ramp = FxAssets.grad([0.0, 0.12, 0.45, 1.0], [Color(2.4, 2.0, 1.2, 0.0), Color(2.4, 1.5, 0.5, 1.0),
		Color(1.8, 0.5, 0.1, 0.8), Color(0.25, 0.07, 0.03, 0.0)])
	f.visibility_aabb = AABB(-extents - Vector3(3, 2, 3), extents * 2.0 + Vector3(6, 10, 6))
	f.set_meta("base_amount", f.amount)
	f.add_to_group("quality_particles")
	f.amount = maxi(8, int(f.amount * [0.4, 0.7, 1.0][qi]))
	if not embers:
		return f
	var e := CPUParticles3D.new()
	e.amount = 16
	e.lifetime = 2.2
	e.local_coords = false
	e.mesh = FxAssets.quad("spark", 0.06, 0.4)
	e.particle_flag_align_y = true
	e.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	e.emission_box_extents = extents
	e.direction = Vector3.UP
	e.spread = 30.0
	e.initial_velocity_min = 2.5
	e.initial_velocity_max = 5.5
	e.gravity = Vector3(0.5, 1.2, 0.2)
	e.tangential_accel_min = -3.0
	e.tangential_accel_max = 3.0
	e.lifetime_randomness = 0.5
	e.color_ramp = FxAssets.grad([0.0, 0.3, 1.0], [Color(3.0, 2.1, 1.0, 1.0), Color(2.2, 0.75, 0.18, 1.0),
		Color(0.7, 0.15, 0.04, 0.0)])
	e.visibility_aabb = AABB(-extents - Vector3(8, 2, 8), extents * 2.0 + Vector3(16, 25, 16))
	e.set_meta("base_amount", e.amount)
	e.add_to_group("quality_particles")
	e.amount = maxi(8, int(e.amount * [0.4, 0.7, 1.0][qi]))
	f.add_child(e)
	return f


## Fury ready: fine glowing motes whirl up around the fighter, with a few rising sparks (child 0).
## Starts switched off; set `emitting` on both.
func make_fury_aura() -> CPUParticles3D:
	var aura := CPUParticles3D.new()
	aura.amount = 34
	aura.lifetime = 0.9
	aura.emitting = false
	aura.local_coords = false
	aura.mesh = FxAssets.quad("glow", 0.11)
	aura.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	aura.emission_sphere_radius = 0.6
	aura.direction = Vector3.UP
	aura.spread = 30.0
	aura.initial_velocity_min = 0.6
	aura.initial_velocity_max = 1.8
	aura.gravity = Vector3(0, 1.6, 0)
	aura.tangential_accel_min = -2.5
	aura.tangential_accel_max = 2.5
	aura.lifetime_randomness = 0.35
	aura.scale_amount_min = 0.5
	aura.scale_amount_max = 1.1
	aura.scale_amount_curve = FxAssets.curve([Vector2(0, 0.6), Vector2(0.2, 1.0), Vector2(1, 0.15)])
	aura.color_ramp = FxAssets.grad([0.0, 0.3, 1.0], [Color(2.6, 1.5, 0.6, 1.0), Color(2.0, 0.55, 0.15, 0.9),
		Color(0.9, 0.12, 0.04, 0.0)])
	aura.visibility_aabb = AABB(Vector3(-3, -2, -3), Vector3(6, 7, 6))
	var sp := CPUParticles3D.new()
	sp.amount = 10
	sp.emitting = false
	sp.lifetime = 0.6
	sp.local_coords = false
	sp.mesh = FxAssets.quad("spark", 0.025, 0.3)
	sp.particle_flag_align_y = true
	sp.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	sp.emission_sphere_radius = 0.5
	sp.direction = Vector3.UP
	sp.spread = 20.0
	sp.initial_velocity_min = 2.0
	sp.initial_velocity_max = 4.0
	sp.gravity = Vector3(0, 1.0, 0)
	sp.lifetime_randomness = 0.4
	sp.color_ramp = FxAssets.grad([0.0, 1.0], [Color(2.8, 1.8, 0.8, 1.0), Color(1.6, 0.3, 0.08, 0.0)])
	sp.visibility_aabb = AABB(Vector3(-3, -2, -3), Vector3(6, 8, 6))
	aura.add_child(sp)
	return aura


## Dark smoke column (damaged vehicles): billowing, slowly turning puffs that thin out as they rise.
func make_smoke() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = maxi(10, roundi(18 * QUALITY[clampi(Settings.quality, 0, 2)]))
	p.lifetime = 2.6
	p.preprocess = 2.6   # pre-warmed: unspawned particles would show as a dark blot
	p.mesh = FxAssets.quad("smoke", 1.5)
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.4
	p.direction = Vector3(0, 1, 0)
	p.spread = 12.0
	p.initial_velocity_min = 1.4
	p.initial_velocity_max = 2.4
	p.damping_min = 0.2
	p.damping_max = 0.4
	p.gravity = Vector3(0.45, 0.6, 0.1)
	p.angle_max = 360.0
	p.angular_velocity_min = -20.0
	p.angular_velocity_max = 20.0
	p.scale_amount_min = 0.8
	p.scale_amount_max = 1.6
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(0.4, 1.0), Vector2(1, 2.0)])
	p.anim_offset_max = 1.0
	p.color_ramp = FxAssets.grad([0.0, 0.1, 0.55, 1.0], [Color(0.08, 0.07, 0.07, 0.0),
		Color(0.1, 0.09, 0.08, 0.75), Color(0.2, 0.19, 0.18, 0.45), Color(0.28, 0.27, 0.27, 0.0)])
	p.color_initial_ramp = FxAssets.grad([0.0, 1.0], [Color(0.8, 0.8, 0.8), Color(1.2, 1.18, 1.15)])
	p.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
	p.local_coords = false
	p.visibility_aabb = AABB(Vector3(-4, -1, -4), Vector3(8, 12, 8))
	return p


# --- words over somebody's head ---------------------------------------------------------------------

## What somebody calls out: a line that rises from their head and fades. (Who may speak when is up to the caller.)
func speech(who: Node3D, text: String, color := Color(1.0, 0.88, 0.62)) -> void:
	if Settings.hud_mode == 2 or Game.film or Game.cinematic:
		return
	var l := Label3D.new()
	l.text = text
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.fixed_size = true
	l.pixel_size = 0.0007
	l.font = _num_font
	l.font_size = 40
	l.outline_size = 12
	l.modulate = color
	l.outline_modulate = Color(0, 0, 0, 0.9)
	l.render_priority = 10
	l.outline_render_priority = 9
	l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	who.add_child(l)
	l.position = Vector3(0, 2.4, 0)
	var t := l.create_tween().set_parallel()
	t.tween_property(l, "position:y", 2.9, 1.8)
	t.tween_property(l, "modulate:a", 0.0, 0.5).set_delay(1.3)
	t.chain().tween_callback(l.queue_free)


# --- damage numbers --------------------------------------------------------------------------------

func _make_number() -> Label3D:
	var l := Label3D.new()
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.fixed_size = true
	l.pixel_size = 0.0008
	l.font = _num_font
	l.font_size = 44
	l.outline_size = 12
	l.outline_modulate = Color(0, 0, 0, 0.9)
	l.render_priority = 10
	l.outline_render_priority = 9
	l.visible = false
	l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(l)
	return l


## Floating damage number (only for the player's blows; can be turned off in Settings).
var _recent_numbers: Array = []  # [position, msec] of numbers shown recently


func damage_number(pos: Vector3, amount: float, crit: bool = false) -> void:
	if not Settings.damage_numbers or amount < 1.0 or Game.film:
		return
	var l := _numbers[_i_num]
	_i_num = (_i_num + 1) % _numbers.size()
	if l.has_meta("tween"):
		var old: Tween = l.get_meta("tween")
		if old and old.is_valid():
			old.kill()
	l.text = ("%d!" % int(amount)) if crit else str(int(amount))
	l.modulate = Color(1.0, 0.82, 0.2) if crit else Color(1.0, 0.97, 0.9)
	l.font_size = 56 if crit else 40
	l.visible = true
	# numbers that pop up on the same spot in quick succession stack upwards instead of overlapping
	var now := int(Game.clock() * 1000.0)
	var stack := 0
	var keep: Array = []
	for r in _recent_numbers:
		if now - int(r[1]) < 450:
			keep.append(r)
			if (r[0] as Vector3).distance_to(pos) < 1.0:
				stack += 1
	keep.append([pos, now])
	_recent_numbers = keep
	stack = stack % 5
	var side := 0.0 if stack == 0 else (0.28 if stack % 2 == 1 else -0.28)
	var start := pos + Vector3(randf_range(-0.2, 0.2) + side, 0.5 + 0.36 * stack + randf_range(0.0, 0.1),
		randf_range(-0.2, 0.2))
	l.global_position = start
	l.scale = Vector3.ONE * (1.7 if crit else 1.0)
	var t := l.create_tween().set_parallel(true)
	t.tween_property(l, "global_position", start + Vector3(0, 1.3 if crit else 0.9, 0), 0.75) \
			.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	t.tween_property(l, "scale", Vector3.ONE * (1.15 if crit else 0.85), 0.25).set_trans(Tween.TRANS_BACK)
	t.tween_property(l, "modulate:a", 0.0, 0.3).set_delay(0.5)
	t.chain().tween_callback(func(): l.visible = false)
	l.set_meta("tween", t)
