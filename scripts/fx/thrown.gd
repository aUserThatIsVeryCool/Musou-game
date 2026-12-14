class_name Thrown
extends Node3D
## Anything thrown in an arc: the hero's sub-weapons (Molotov, smoke grenade, dynamite, signal flare),
## the riot police's tear gas, Brask's molten slag and the stones of angry citizens. Flies a ballistic
## arc to its target point and goes off where it lands.

const GRAVITY := 22.0

var kind := "molotov"
var source: Node
var team := Game.TEAM_REBEL
var vel := Vector3.ZERO
var _spin := Vector3.ZERO
var _mesh: Node3D
var _trail: CPUParticles3D
var _fuse := -1.0
var _landed := false
var _age := 0.0
var _snd: AudioStreamPlayer3D


## Throws `kind` from `from` so that it lands at `at`.
static func launch(src: Node, what: String, from: Vector3, at: Vector3) -> Thrown:
	var t := Thrown.new()
	t.kind = what
	t.source = src
	if src is Unit:
		t.team = src.team
	var parent: Node = Game.battle if Game.battle else (Game.level if Game.level else null)
	if parent == null:
		return null
	parent.add_child(t)
	t.global_position = from
	if what == "flare":
		t.vel = Vector3(randf_range(-0.6, 0.6), 30.0, randf_range(-0.6, 0.6))
		return t
	at.y = 0.0
	var flat := Vector3(at.x - from.x, 0, at.z - from.z)
	var dist := flat.length()
	var time := clampf(dist / 15.0, 0.45, 1.25)
	var v := flat / time
	v.y = (at.y - from.y + 0.5 * GRAVITY * time * time) / time
	t.vel = v
	return t


func _ready() -> void:
	_mesh = Node3D.new()
	add_child(_mesh)
	_spin = Vector3(randf_range(6, 12), randf_range(-4, 4), randf_range(-3, 3))
	match kind:
		"molotov":
			_part(_cyl(0.06, 0.07, 0.24, Color(0.25, 0.4, 0.2, 0.9), 0.0), Vector3.ZERO)
			_part(_cyl(0.025, 0.03, 0.1, Color(0.85, 0.82, 0.75), 0.0), Vector3(0, 0.16, 0))
			_trail = _flame_trail(Color(1.0, 0.55, 0.15), 0.12)
		"smoke":
			_part(_cyl(0.055, 0.055, 0.2, Color(0.35, 0.37, 0.33), 0.4), Vector3.ZERO)
			_trail = _flame_trail(Color(0.75, 0.75, 0.75), 0.18, false)
		"gas":
			_part(_cyl(0.055, 0.055, 0.22, Color(0.35, 0.38, 0.22), 0.4), Vector3.ZERO)
			_trail = _flame_trail(Color(0.85, 0.9, 0.75), 0.2, false)
		"dynamite":
			for i in 3:
				_part(_cyl(0.03, 0.03, 0.26, Color(0.75, 0.15, 0.1), 0.0), Vector3((i - 1) * 0.062, 0, 0))
			_part(_cyl(0.075, 0.075, 0.04, Color(0.3, 0.25, 0.2), 0.0), Vector3(0, 0.04, 0))
			_trail = _flame_trail(Color(1.0, 0.8, 0.4), 0.05)
			_snd = Sfx.loop3d(self, "fuse_hiss", -4.0, 25.0, 4.0)
		"flare":
			_part(_cyl(0.03, 0.03, 0.16, Color(0.9, 0.2, 0.15), 0.0), Vector3.ZERO)
			_trail = _flame_trail(Color(1.0, 0.25, 0.15), 0.2)
			Sfx.play("flare_launch", global_position, 0.0, 1.0, 0.05, 0.0)
		"slag":
			var m := SphereMesh.new()
			m.radius = 0.28
			m.height = 0.5
			var mat := StandardMaterial3D.new()
			mat.albedo_color = Color(1.0, 0.45, 0.1)
			mat.emission_enabled = true
			mat.emission = Color(1.0, 0.4, 0.08)
			mat.emission_energy_multiplier = 4.0
			m.material = mat
			var mi := MeshInstance3D.new()
			mi.mesh = m
			_mesh.add_child(mi)
			_trail = _flame_trail(Color(1.0, 0.5, 0.15), 0.25)
			var l := OmniLight3D.new()
			l.light_color = Color(1.0, 0.5, 0.2)
			l.light_energy = 2.0
			l.omni_range = 6.0
			add_child(l)
		"stone":
			var m := SphereMesh.new()
			m.radius = 0.07
			m.height = 0.12
			var mat := StandardMaterial3D.new()
			mat.albedo_color = Color(0.45, 0.43, 0.4)
			m.material = mat
			var mi := MeshInstance3D.new()
			mi.mesh = m
			_mesh.add_child(mi)


func _cyl(r_top: float, r_bot: float, h: float, col: Color, metal: float) -> Mesh:
	var c := CylinderMesh.new()
	c.top_radius = r_top
	c.bottom_radius = r_bot
	c.height = h
	c.radial_segments = 8
	c.rings = 1
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.metallic = metal
	m.roughness = 0.4
	if col.a < 1.0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	c.material = m
	return c


func _part(mesh: Mesh, at: Vector3) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.position = at
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_mesh.add_child(mi)


func _flame_trail(col: Color, size: float, additive := true) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = 18
	p.lifetime = 0.45
	p.local_coords = false
	if not additive:
		p.preprocess = p.lifetime   # see Effects._particles: no dark blot from unspawned particles
	var q := QuadMesh.new()
	q.size = Vector2(size, size) * 2.0
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if additive:
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = Fx.SOFT
	q.material = m
	p.mesh = q
	p.direction = Vector3.UP
	p.spread = 40.0
	p.initial_velocity_min = 0.2
	p.initial_velocity_max = 0.8
	p.gravity = Vector3(0, 0.8, 0)
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.4
	var g := Gradient.new()
	g.set_color(0, Color(col, 0.9))
	g.set_color(1, Color(col.darkened(0.5), 0.0))
	p.color_ramp = g
	p.position = Vector3(0, 0.15, 0)
	add_child(p)
	return p


func _physics_process(delta: float) -> void:
	_age += delta
	if _landed:
		if _fuse > 0.0:
			_fuse -= delta
			if _fuse <= 0.0:
				_explode_dynamite()
		return
	vel.y -= GRAVITY * delta * (0.35 if kind == "flare" else 1.0)
	global_position += vel * delta
	_mesh.rotation += _spin * delta
	if kind == "flare":
		if vel.y <= 4.0 or _age > 2.2:
			_burst_flare()
		return
	if kind == "stone":
		for u in Game.units_near(global_position, 0.9, -1, team):
			if absf(u.global_position.y + 1.0 - global_position.y) < 1.2:
				u.take_hit({"damage": 6.0, "kind": "light", "dir": Vector3(vel.x, 0, vel.z).normalized(),
					"force": 1.5, "source": source})
				Sfx.play("hit", global_position, -10.0, 1.4)
				queue_free()
				return
	if global_position.y <= 0.06:
		global_position.y = 0.05
		_land()


func _land() -> void:
	_landed = true
	if _trail and kind != "dynamite":
		_trail.emitting = false
	var p := Vector3(global_position.x, 0.0, global_position.z)
	match kind:
		"molotov":
			Sfx.play("glass_break", p, 0.0, 1.0, 0.1, 0.0)
			Fx.flash_light(p + Vector3(0, 1, 0), Color(1.0, 0.5, 0.15), 4.0, 8.0, 0.4)
			Effects.fire_pool(p, 3.4, 6.0, team, source)
			_finish()
		"slag":
			Sfx.play("explosion", p, -6.0, 1.4)
			Fx.hit_spark(p + Vector3(0, 0.3, 0), Color(1.0, 0.6, 0.2), true)
			Combat.blast(source, p, 2.6, 40.0 * Game.difficulty, "knockdown", 3.0, 6.0, Game.TEAM_REBEL)
			Effects.fire_pool(p, 3.0, 5.0, team, source)
			_finish()
		"smoke":
			Sfx.play("gas_hiss", p, -2.0, 0.8, 0.05, 0.0)
			Effects.smoke(p, 6.5, 12.0)
			_finish()
		"gas":
			Sfx.play("gas_hiss", p, 0.0, 1.0, 0.05, 0.0)
			Effects.gas(p, 4.8, 8.0)
			_finish()
		"dynamite":
			_fuse = 0.9
			vel = Vector3.ZERO
		"stone":
			Sfx.play("footstep", p, -12.0, 1.6)
			_finish()


func _explode_dynamite() -> void:
	var p := Vector3(global_position.x, 0.0, global_position.z)
	if _snd:
		_snd.stop()
	Fx.explosion(p, 1.3)
	Game.shake(0.8)
	Game.rumble(0.6, 0.9, 0.4)
	Combat.blast(source if is_instance_valid(source) else null, p, 6.5, 170.0, "blast", 9.0, 11.0,
			Game.TEAM_REGIME if team == Game.TEAM_REBEL else Game.TEAM_REBEL)
	_finish()


func _burst_flare() -> void:
	_landed = true
	var p := global_position
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.25, 0.15)
	l.light_energy = 6.0
	l.omni_range = 60.0
	add_child(l)
	Fx.flash_light(p, Color(1.0, 0.3, 0.2), 10.0, 70.0, 1.0)
	var t := create_tween()
	t.tween_property(self, "global_position:y", 6.0, 7.0)
	t.parallel().tween_property(l, "light_energy", 0.0, 7.0).set_ease(Tween.EASE_IN)
	t.tween_callback(queue_free)
	if Game.battle and Game.battle.has_method("flare_called"):
		Game.battle.flare_called(Vector3(p.x, 0, p.z))


func _finish() -> void:
	_mesh.visible = false
	if _trail:
		_trail.emitting = false
	await get_tree().create_timer(0.6, false).timeout
	if is_instance_valid(self):
		queue_free()
