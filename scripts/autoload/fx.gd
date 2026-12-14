extends Node3D
## Visual effects: hit sparks, dust, shockwaves, explosions, muzzle flashes.
## Particle emitters are pooled so hundreds of hits per minute stay cheap.

const SOFT := preload("res://assets/textures/particle_soft.png")
const SPARK := preload("res://assets/textures/particle_spark.png")

var _sparks: Array[CPUParticles3D] = []
var _dust: Array[CPUParticles3D] = []
var _fire: Array[CPUParticles3D] = []
var _i_spark := 0
var _i_dust := 0
var _i_fire := 0
var _ring_mesh: Mesh
var _flash_mat: StandardMaterial3D


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	for i in 28:
		_sparks.append(_make_sparks())
	for i in 14:
		_dust.append(_make_dust())
	for i in 8:
		_fire.append(_make_fire())
	var torus := TorusMesh.new()
	torus.inner_radius = 0.9
	torus.outer_radius = 1.0
	torus.rings = 32
	torus.ring_segments = 6
	_ring_mesh = torus


func clear() -> void:
	for c in get_children():
		if c is CPUParticles3D:
			c.emitting = false
		elif c.has_meta("fx_temp"):
			c.queue_free()


func _particle_mat(tex: Texture2D, additive: bool) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD if additive else BaseMaterial3D.BLEND_MODE_MIX
	m.vertex_color_use_as_albedo = true
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.albedo_texture = tex
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


func _quad(size: float, mat: Material) -> QuadMesh:
	var q := QuadMesh.new()
	q.size = Vector2(size, size)
	q.material = mat
	return q


func _make_sparks() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.emitting = false
	p.one_shot = true
	p.amount = 14
	p.lifetime = 0.35
	p.explosiveness = 1.0
	p.mesh = _quad(0.22, _particle_mat(SOFT, true))
	p.direction = Vector3(0, 1, 0)
	p.spread = 180.0
	p.initial_velocity_min = 4.0
	p.initial_velocity_max = 10.0
	p.gravity = Vector3(0, -12, 0)
	p.scale_amount_min = 0.3
	p.scale_amount_max = 1.0
	var curve := Curve.new()
	curve.add_point(Vector2(0, 1))
	curve.add_point(Vector2(1, 0))
	p.scale_amount_curve = curve
	p.local_coords = false
	add_child(p)
	return p


func _make_dust() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.emitting = false
	p.one_shot = true
	p.amount = 12
	p.lifetime = 0.9
	p.explosiveness = 0.95
	p.mesh = _quad(1.0, _particle_mat(SOFT, false))
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.5
	p.direction = Vector3(0, 1, 0)
	p.spread = 80.0
	p.initial_velocity_min = 1.0
	p.initial_velocity_max = 3.0
	p.gravity = Vector3(0, 0.5, 0)
	p.damping_min = 2.0
	p.damping_max = 3.0
	p.scale_amount_min = 0.8
	p.scale_amount_max = 1.8
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 1.0])
	g.colors = PackedColorArray([Color(0.55, 0.5, 0.45, 0.55), Color(0.4, 0.38, 0.35, 0.0)])
	p.color_ramp = g
	p.local_coords = false
	add_child(p)
	return p


func _make_fire() -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.emitting = false
	p.one_shot = true
	p.amount = 40
	p.lifetime = 0.9
	p.explosiveness = 0.9
	p.mesh = _quad(1.6, _particle_mat(SOFT, true))
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 1.0
	p.direction = Vector3(0, 1, 0)
	p.spread = 180.0
	p.initial_velocity_min = 3.0
	p.initial_velocity_max = 9.0
	p.gravity = Vector3(0, 3, 0)
	p.damping_min = 4.0
	p.damping_max = 6.0
	p.scale_amount_min = 0.8
	p.scale_amount_max = 2.2
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.3, 1.0])
	g.colors = PackedColorArray([Color(1.0, 0.85, 0.4, 1.0), Color(1.0, 0.35, 0.08, 0.9), Color(0.15, 0.1, 0.1, 0.0)])
	p.color_ramp = g
	p.local_coords = false
	add_child(p)
	return p


## Burst of sparks where a blow lands.
func hit_spark(pos: Vector3, color: Color = Color(1.0, 0.6, 0.25), big: bool = false) -> void:
	var p := _sparks[_i_spark]
	_i_spark = (_i_spark + 1) % _sparks.size()
	p.global_position = pos
	p.color = color
	p.amount = 22 if big else 12
	p.initial_velocity_max = 14.0 if big else 9.0
	p.restart()


func dust(pos: Vector3, size: float = 1.0) -> void:
	var p := _dust[_i_dust]
	_i_dust = (_i_dust + 1) % _dust.size()
	p.global_position = pos + Vector3(0, 0.2, 0)
	p.scale_amount_max = 1.8 * size
	p.emission_sphere_radius = 0.5 * size
	p.restart()


## Expanding ring on the ground.
func shockwave(pos: Vector3, radius: float, color: Color = Color(1.0, 0.5, 0.2), time: float = 0.45) -> void:
	var m := MeshInstance3D.new()
	m.set_meta("fx_temp", true)
	m.mesh = _ring_mesh
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.albedo_color = color
	m.material_override = mat
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(m)
	m.global_position = pos + Vector3(0, 0.25, 0)
	m.scale = Vector3(0.3, 2.0, 0.3)
	var t := m.create_tween().set_parallel(true)
	t.tween_property(m, "scale", Vector3(radius, 0.6, radius), time).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	t.tween_property(mat, "albedo_color:a", 0.0, time)
	t.chain().tween_callback(m.queue_free)
	dust(pos, radius * 0.4)


func flash_light(pos: Vector3, color: Color, energy: float, rng: float, time: float) -> void:
	var l := OmniLight3D.new()
	l.set_meta("fx_temp", true)
	l.light_color = color
	l.light_energy = energy
	l.omni_range = rng
	l.shadow_enabled = false
	add_child(l)
	l.global_position = pos
	var t := l.create_tween()
	t.tween_property(l, "light_energy", 0.0, time)
	t.tween_callback(l.queue_free)


func explosion(pos: Vector3, size: float = 1.0) -> void:
	var p := _fire[_i_fire]
	_i_fire = (_i_fire + 1) % _fire.size()
	p.global_position = pos + Vector3(0, 0.8, 0)
	p.emission_sphere_radius = 1.0 * size
	p.scale_amount_max = 2.2 * size
	p.initial_velocity_max = 9.0 * size
	p.restart()
	shockwave(pos, 6.0 * size, Color(1.0, 0.45, 0.15), 0.6)
	flash_light(pos + Vector3(0, 2, 0), Color(1.0, 0.6, 0.3), 8.0, 14.0 * size, 0.6)
	dust(pos, 2.0 * size)
	Sfx.play("explosion", pos, 2.0)
	Game.shake(0.6 * size)


func muzzle_flash(pos: Vector3) -> void:
	flash_light(pos, Color(1.0, 0.8, 0.4), 4.0, 5.0, 0.08)
	hit_spark(pos, Color(1.0, 0.8, 0.3))


## Red energy burst used by the Fury (musou) attack.
func fury_burst(pos: Vector3) -> void:
	hit_spark(pos + Vector3(0, 1, 0), Color(1.0, 0.2, 0.1), true)
	shockwave(pos, 5.5, Color(1.0, 0.15, 0.1), 0.35)
