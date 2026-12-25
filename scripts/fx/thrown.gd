class_name Thrown
extends Node3D
## Anything thrown in an arc: the hero's sub-weapons (Molotov, smoke grenade, dynamite, signal flare),
## the riot police's tear gas, Brask's molten slag and the stones of angry citizens. Flies a ballistic
## arc to its target point and goes off where it lands.

const GRAVITY := 22.0

var kind := "molotov"
var power := 40.0            # a grenade's blast damage (at the centre)
var reach := 3.5             # ... and how far it goes (the Nobody's own)
var dead := false            # (read by the danger mark that follows a live grenade)
var source: Node
var team := Game.TEAM_REBEL
var vel := Vector3.ZERO
var _spin := Vector3.ZERO
var _mesh: Node3D
var _trail: CPUParticles3D
var _glow: CPUParticles3D
var _glow_light: OmniLight3D
var _flare_sparks: CPUParticles3D
var _flare_light: OmniLight3D
var _flare_core: CPUParticles3D
var _flare_e := 6.0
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
			_trail = _flame_trail(Color(1.0, 0.55, 0.15), 0.16)
			_fuse_glow(Color(1.0, 0.55, 0.2), 0.9, 3.0, Vector3(0, 0.22, 0))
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
			_trail = _fuse_sparks()
			_fuse_glow(Color(1.0, 0.7, 0.35), 0.7, 2.5, Vector3(0, 0.2, 0))
			_snd = Sfx.loop3d(self, "fuse_hiss", -4.0, 25.0, 4.0)
		"flare":
			_part(_cyl(0.03, 0.03, 0.16, Color(0.9, 0.2, 0.15), 0.0), Vector3.ZERO)
			_trail = _flame_trail(Color(1.0, 0.3, 0.18), 0.2)
			_flare_sparks = _fuse_sparks(Color(1.0, 0.45, 0.3))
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
		"grenade", "stick", "bundle":   # a stick grenade: wooden handle, sheet-metal head, a wisp from the fuse
			if kind == "bundle":        # six more heads tied round it
				for k in 6:
					var a := TAU * k / 6.0
					_part(_cyl(0.050, 0.050, 0.105, Color(0.3, 0.32, 0.3), 0.6), Vector3(cos(a) * 0.092, 0.05, sin(a) * 0.092))
			_part(_cyl(0.022, 0.022, 0.28, Color(0.45, 0.32, 0.2), 0.0), Vector3(0, -0.12, 0))
			_part(_cyl(0.052, 0.052, 0.11, Color(0.3, 0.32, 0.3), 0.6), Vector3(0, 0.06, 0))
			_trail = _flame_trail(Color(0.82, 0.8, 0.76), 0.08, false)
			Thrown._sound("grenade_fuse", "", global_position, -4.0)   # pulled as it is thrown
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


static var _cyls := {}


func _cyl(r_top: float, r_bot: float, h: float, col: Color, metal: float) -> Mesh:
	var key := "%s|%s|%s|%s|%s" % [r_top, r_bot, h, col, metal]
	if _cyls.has(key):
		return _cyls[key]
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
	_cyls[key] = c
	return c


func _part(mesh: Mesh, at: Vector3) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.position = at
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_mesh.add_child(mi)


## A trail of flame (additive: Molotov rag, slag, flare) or of smoke (canisters) behind the throw.
func _flame_trail(col: Color, size: float, additive := true) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = 22 if additive else 18
	p.lifetime = 0.45 if additive else 0.8
	p.local_coords = false
	if not additive:
		p.preprocess = p.lifetime   # see Effects._particles: no dark blot from unspawned particles
	p.mesh = FxAssets.quad("flame" if additive else "smoke", size * (2.0 if additive else 3.0))
	p.direction = Vector3.UP
	p.spread = 40.0
	p.initial_velocity_min = 0.2
	p.initial_velocity_max = 0.8
	p.gravity = Vector3(0, 1.2 if additive else 0.6, 0)
	p.angle_min = -30.0 if additive else 0.0
	p.angle_max = 30.0 if additive else 360.0
	p.anim_offset_max = 1.0
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.4
	if additive:
		p.scale_amount_curve = FxAssets.curve([Vector2(0, 1.0), Vector2(1, 0.3)])
		p.color_ramp = FxAssets.grad([0.0, 0.3, 1.0], [FxAssets.hdr(col.lerp(Color.WHITE, 0.5), 2.4),
			FxAssets.hdr(col, 1.6), Color(col.r * 0.4, col.g * 0.15, col.b * 0.1, 0.0)])
	else:
		p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(1, 1.6)])
		p.angular_velocity_min = -40.0
		p.angular_velocity_max = 40.0
		p.color_ramp = FxAssets.grad([0.0, 0.15, 1.0], [Color(col, 0.0), Color(col, 0.8), Color(col.darkened(0.2), 0.0)])
	p.position = Vector3(0, 0.15, 0)
	add_child(p)
	return p


## Fizzing fuse: bright sparks spitting out in all directions (dynamite, the flare).
func _fuse_sparks(col := Color(1.0, 0.75, 0.4)) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = 26
	p.lifetime = 0.35
	p.local_coords = false
	p.mesh = FxAssets.quad("spark", 0.03, 0.26)
	p.particle_flag_align_y = true
	p.direction = Vector3.UP
	p.spread = 70.0
	p.initial_velocity_min = 2.5
	p.initial_velocity_max = 6.5
	p.gravity = Vector3(0, -9.0, 0)
	p.lifetime_randomness = 0.5
	p.color_ramp = FxAssets.grad([0.0, 0.4, 1.0], [FxAssets.hdr(col.lerp(Color.WHITE, 0.6), 2.6),
		FxAssets.hdr(col, 1.8), Color(col.r, col.g * 0.3, col.b * 0.2, 0.0)])
	p.position = Vector3(0, 0.2, 0)
	add_child(p)
	return p


## A small glowing core and a faint flickering light where something burns (rag, fuse).
func _fuse_glow(col: Color, size: float, light_range: float, at: Vector3) -> void:
	var p := CPUParticles3D.new()
	p.amount = 3
	p.lifetime = 0.12
	p.local_coords = false
	p.mesh = FxAssets.quad("glow", size * 0.5)
	p.gravity = Vector3.ZERO
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.2
	p.color = FxAssets.hdr(col, 2.2)
	p.position = at
	add_child(p)
	_glow = p
	_glow_light = OmniLight3D.new()
	_glow_light.light_color = col
	_glow_light.light_energy = 0.8
	_glow_light.omni_range = light_range
	_glow_light.shadow_enabled = false
	_glow_light.position = at
	add_child(_glow_light)


func _physics_process(delta: float) -> void:
	_age += delta
	if _glow_light and _glow_light.visible:
		_glow_light.light_energy = randf_range(0.5, 1.1)
	if _flare_light:
		# a magnesium flare: bright and restless
		_flare_light.light_energy = _flare_e * (0.92 + 0.14 * sin(_age * 23.0) * sin(_age * 7.3 + 0.5) + randf_range(-0.05, 0.05))
	if _landed:
		if _fuse > 0.0:
			_fuse -= delta
			if _fuse <= 0.0:
				if kind == "grenade":
					_explode_grenade()
				elif kind in ["stick", "bundle"]:
					_explode_stick()
				else:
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
		if Water.under(global_position):
			if global_position.y < Water.surface(global_position):
				_into_the_water()
			return
		global_position.y = 0.05
		_land()


## Over the edge: it goes out, or goes off down there and only throws up water (in a gorge: snow).
func _into_the_water() -> void:
	_landed = true
	dead = true
	if _snd:
		_snd.stop()
	if (Game.level as Level).chasm(global_position):
		if kind in ["dynamite", "grenade", "stick", "bundle"]:
			Fx.explosion(global_position, 0.8)
	elif kind in ["dynamite", "grenade", "stick", "bundle"]:
		Fx.water_blast(global_position, 0.8 if kind == "grenade" else 1.0)
	else:
		Fx.splash(global_position, Vector3.UP, 0.7)
		if kind in ["molotov", "slag"]:
			Fx.steam(global_position, 0.8)
	_finish()


func _land() -> void:
	_landed = true
	if _trail and kind != "dynamite":
		_trail.emitting = false
	if kind != "dynamite":
		_stop_glow()
	var p := Vector3(global_position.x, 0.0, global_position.z)
	match kind:
		"molotov":
			Sfx.play("glass_break", p, 0.0, 1.0, 0.1, 0.0)
			Fx.flash_light(p + Vector3(0, 1, 0), Color(1.0, 0.5, 0.15), 4.0, 8.0, 0.4)
			Fx.hit_spark(p + Vector3(0, 0.3, 0), Color(1.0, 0.55, 0.2), true)   # the petrol catching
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
			Fx.dust(p, 1.2)
			Effects.smoke(p, 6.5, 12.0)
			_finish()
		"gas":
			Sfx.play("gas_hiss", p, 0.0, 1.0, 0.05, 0.0)
			Fx.dust(p, 0.9)
			Effects.gas(p, 4.8, 8.0)
			_finish()
		"dynamite":
			_fuse = 0.9
			vel = Vector3.ZERO
		"grenade":
			# it lies there, fizzing: a warning ring shows how far the blast will reach
			_fuse = 1.4
			vel = Vector3.ZERO
			_mesh.rotation = Vector3(PI * 0.5, randf() * TAU, 0)
			Thrown._sound("grenade_bounce", "footstep", p, -4.0)
			Fx.danger_flash(self, _fuse, 0.55, GRENADE_RADIUS, 0.0)
		"stick", "bundle":     # the Nobody counts before he throws: hardly time to see it lie there
			_fuse = 0.16
			vel = Vector3.ZERO
			_mesh.rotation = Vector3(PI * 0.5, randf() * TAU, 0)
			Thrown._sound("grenade_bounce", "footstep", p, -4.0)
		"stone":
			Sfx.play("footstep", p, -12.0, 1.6)
			Fx.dust(p, 0.35)
			_finish()


func _explode_dynamite() -> void:
	var p := Vector3(global_position.x, 0.0, global_position.z)
	if _snd:
		_snd.stop()
	_stop_glow()
	Fx.explosion(p, 1.3)
	Game.shake(0.8)
	Game.rumble(0.6, 0.9, 0.4)
	Combat.blast(source if is_instance_valid(source) else null, p, 6.5, 170.0, "blast", 9.0, 11.0,
			Game.TEAM_REGIME if team == Game.TEAM_REBEL else Game.TEAM_REBEL)
	_finish()


const GRENADE_RADIUS := 3.5


## The grenade goes off: it hurts everyone in reach, the thrower's own side too.
func _explode_grenade() -> void:
	dead = true
	var p := Vector3(global_position.x, 0.0, global_position.z)
	_stop_glow()
	Fx.explosion(p, 0.75)
	if is_instance_valid(Game.player) and Game.player.global_position.distance_to(p) < 14.0:
		Game.shake(0.45)
		Game.rumble(0.35, 0.6, 0.25)
	Combat.blast(null, p, GRENADE_RADIUS, power, "blast", 7.0, 8.0)
	_finish()


## The Nobody's grenades: `power` and `reach` come from his move, and they do nothing to his own side.
func _explode_stick() -> void:
	var p := Vector3(global_position.x, 0.0, global_position.z)
	var big := kind == "bundle"
	_stop_glow()
	Fx.explosion(p, 1.45 if big else 0.95)
	Game.shake(0.8 if big else 0.45)
	Game.rumble(0.5, 0.8, 0.35 if big else 0.2)
	Combat.blast(source if is_instance_valid(source) else null, p, reach, power, "blast", 9.5 if big else 8.0,
			11.0 if big else 8.0, Game.TEAM_REGIME if team == Game.TEAM_REBEL else Game.TEAM_REBEL)
	_finish()


## A sound event if this build has it, else a plain sound (or nothing).
static func _sound(ev: String, fallback: String, at: Vector3, vol := 0.0) -> void:
	if SoundEvents.EVENTS.has(ev):
		Sfx.event(ev, at, vol)
	elif fallback != "":
		Sfx.play(fallback, at, vol - 6.0, 1.3)


func _burst_flare() -> void:
	_landed = true
	var p := global_position
	_flare_light = OmniLight3D.new()
	_flare_light.light_color = Color(1.0, 0.25, 0.15)
	_flare_light.light_energy = 6.0
	_flare_light.omni_range = 60.0
	add_child(_flare_light)
	Fx.flash_light(p, Color(1.0, 0.3, 0.2), 10.0, 70.0, 1.0)
	Fx.hit_spark(p, Color(1.0, 0.35, 0.25), true)
	# the burning flare itself: a hard red-white star that sputters as it drifts down on its chute
	var core := CPUParticles3D.new()
	core.amount = 6
	core.lifetime = 0.15
	core.local_coords = false
	core.mesh = FxAssets.quad("flash", 2.2)
	core.gravity = Vector3.ZERO
	core.angle_max = 360.0
	core.scale_amount_min = 0.6
	core.scale_amount_max = 1.1
	core.color = FxAssets.hdr(Color(1.0, 0.45, 0.35), 2.6)
	add_child(core)
	_flare_core = core
	# a wide red halo around it, so it reads as a signal star from across the battlefield
	var halo := CPUParticles3D.new()
	halo.amount = 3
	halo.lifetime = 0.3
	halo.local_coords = false
	halo.mesh = FxAssets.quad("glow", 9.0)
	halo.gravity = Vector3.ZERO
	halo.scale_amount_min = 0.8
	halo.scale_amount_max = 1.0
	halo.color = FxAssets.hdr(Color(1.0, 0.3, 0.2, 0.3), 1.4)
	core.add_child(halo)
	if _trail:
		# (amount is left alone: resizing a running emitter can leave stale quads behind in recordings)
		_trail.lifetime = 1.2
		_trail.mesh = FxAssets.quad("smoke", 0.9)
		_trail.color_ramp = FxAssets.grad([0.0, 0.1, 1.0], [Color(0.9, 0.5, 0.45, 0.0), Color(0.75, 0.55, 0.52, 0.5),
			Color(0.6, 0.55, 0.55, 0.0)])
		_trail.scale_amount_curve = FxAssets.curve([Vector2(0, 0.3), Vector2(1, 1.8)])
		_trail.gravity = Vector3(0.3, 0.8, 0.1)
	var t := create_tween()
	t.tween_property(self, "global_position:y", 6.0, 7.0)
	t.parallel().tween_property(self, "_flare_e", 0.0, 7.0).set_ease(Tween.EASE_IN)
	t.parallel().tween_property(core, "scale_amount_max", 0.4, 7.0).set_ease(Tween.EASE_IN)
	t.parallel().tween_property(halo, "scale_amount_max", 0.3, 7.0).set_ease(Tween.EASE_IN)
	t.tween_callback(queue_free)
	if Game.battle and Game.battle.has_method("flare_called"):
		Game.battle.flare_called(Vector3(p.x, 0, p.z))


func _stop_glow() -> void:
	if _glow:
		_glow.emitting = false
	if _glow_light:
		_glow_light.visible = false


func _finish() -> void:
	_mesh.visible = false
	_stop_glow()
	if _trail:
		_trail.emitting = false
	await get_tree().create_timer(0.6, false).timeout
	if is_instance_valid(self):
		queue_free()
