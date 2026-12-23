class_name Effects
extends Node3D
## Lingering area effects on the ground:
##   fire   - burning petrol (Molotov) or molten slag: hurts the other side's units standing in it
##   smoke  - a thick smoke screen: nobody inside can aim (rifles, snipers, searchlights, the balloon),
##            soldiers caught in it stumble about blind
##   gas    - tear gas from the riot police: the rebels inside cough, slow down and take damage;
##            the riot police themselves wear gas masks

static var fires: Array = []
static var smokes: Array = []
static var gases: Array = []

var kind := "fire"
var radius := 3.0
var duration := 6.0
var team := Game.TEAM_REBEL      # whose effect it is (fire hurts the other side)
var source: Node
var _age := 0.0
var _tick := 0.0
var _parts: CPUParticles3D
var _extra: Array[CPUParticles3D] = []   # further layers (embers, smoke) that stop with _parts
var _light: OmniLight3D
var _flicker := 0.0
var _snd: AudioStreamPlayer3D


static func fire_pool(pos: Vector3, r: float, dur: float, owner_team: int, src: Node = null) -> Effects:
	return _make("fire", pos, r, dur, owner_team, src)


static func smoke(pos: Vector3, r: float, dur: float) -> Effects:
	return _make("smoke", pos, r, dur, Game.TEAM_NEUTRAL, null)


static func gas(pos: Vector3, r: float, dur: float) -> Effects:
	return _make("gas", pos, r, dur, Game.TEAM_REGIME, null)


static func _make(k: String, pos: Vector3, r: float, dur: float, owner_team: int, src: Node) -> Effects:
	var parent: Node = Game.battle if Game.battle else Game.level
	if parent == null:
		return null
	var e := Effects.new()
	e.kind = k
	e.radius = r
	e.duration = dur
	e.team = owner_team
	e.source = src
	parent.add_child(e)
	e.global_position = Vector3(pos.x, 0.0, pos.z)
	return e


## True if p is inside a smoke screen.
static func in_smoke(p: Vector3) -> bool:
	for e in smokes:
		if is_instance_valid(e) and e._age < e.duration - 1.0 and \
				Vector2(p.x - e.global_position.x, p.z - e.global_position.z).length() < e.radius * e._grow():
			return true
	return false


## True if p is inside tear gas.
static func in_gas(p: Vector3) -> bool:
	for e in gases:
		if is_instance_valid(e) and e._age < e.duration - 0.8 and \
				Vector2(p.x - e.global_position.x, p.z - e.global_position.z).length() < e.radius * e._grow():
			return true
	return false


## Water puts out every pool of fire within `r` metres of `p`. Returns how many.
static func douse(p: Vector3, r: float) -> int:
	var n := 0
	for e in fires.duplicate():
		if not is_instance_valid(e):
			fires.erase(e)
		elif Vector2(p.x - e.global_position.x, p.z - e.global_position.z).length() < e.radius + r:
			fires.erase(e)
			e._age = maxf(e._age, e.duration)
			Fx.steam(e.global_position + Vector3(0, 0.5, 0), 1.4)
			n += 1
	return n


func _exit_tree() -> void:
	fires.erase(self)


func _grow() -> float:
	return clampf(0.35 + _age * 0.9, 0.35, 1.0)


func _ready() -> void:
	match kind:
		"fire":
			fires.append(self)
			# licking flames over the whole pool, hot embers spiralling up and dark smoke above
			_parts = _particles(46, 0.85, "flame", 1.6, 1.0, 2.6, Vector3(0, 1.4, 0))
			_parts.emission_sphere_radius = radius * 0.7
			_parts.spread = 25.0
			_parts.angle_min = -25.0
			_parts.angle_max = 25.0
			_parts.scale_amount_curve = FxAssets.curve([Vector2(0, 0.5), Vector2(0.3, 1.0), Vector2(1, 0.55)])
			_parts.color_ramp = FxAssets.grad([0.0, 0.15, 0.5, 1.0], [Color(2.2, 1.5, 0.6, 0.0),
				Color(2.2, 1.25, 0.4, 1.0), Color(1.6, 0.45, 0.1, 0.75), Color(0.3, 0.08, 0.03, 0.0)])
			_parts.position = Vector3(0, 0.55, 0)
			var em := _particles(14, 1.4, "spark", 0.05, 1.5, 3.5, Vector3(0, 1.6, 0), 0.45)
			em.particle_flag_align_y = true
			em.emission_sphere_radius = radius * 0.6
			em.tangential_accel_min = -2.0
			em.tangential_accel_max = 2.0
			em.lifetime_randomness = 0.5
			em.color_ramp = FxAssets.grad([0.0, 0.5, 1.0], [Color(3.0, 2.2, 1.2, 1.0), Color(2.2, 0.8, 0.2, 1.0),
				Color(0.8, 0.2, 0.05, 0.0)])
			em.position = Vector3(0, 0.5, 0)
			_extra.append(em)
			# smoke only starts above the flames (dark puffs in front of them would read as holes)
			var sm := _particles(12, 2.6, "smoke", 2.4, 1.0, 1.8, Vector3(0.3, 1.0, 0.1))
			sm.emission_sphere_radius = radius * 0.4
			sm.spread = 20.0
			sm.color_ramp = FxAssets.grad([0.0, 0.2, 0.45, 1.0], [Color(0.2, 0.17, 0.15, 0.0),
				Color(0.2, 0.17, 0.15, 0.0), Color(0.24, 0.22, 0.21, 0.4), Color(0.32, 0.31, 0.3, 0.0)])
			sm.scale_amount_curve = FxAssets.curve([Vector2(0, 0.5), Vector2(1, 1.8)])
			sm.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
			sm.position = Vector3(0, 2.6, 0)
			_extra.append(sm)
			_light = OmniLight3D.new()
			_light.light_color = Color(1.0, 0.5, 0.18)
			_light.light_energy = 2.5
			_light.omni_range = radius * 3.0
			_light.position = Vector3(0, 1.2, 0)
			add_child(_light)
			_light.add_to_group("glint")
			_snd = Sfx.loop3d(self, "fire_loop", -6.0, 30.0, 5.0)
		"smoke":
			smokes.append(self)
			_parts = _particles(60, 4.5, "smoke_thick", 4.6, 0.3, 1.0, Vector3(0, 0.12, 0))
			_parts.color_ramp = FxAssets.grad([0.0, 0.3, 0.75, 1.0], [Color(0.66, 0.66, 0.64, 0.0),
				Color(0.62, 0.62, 0.6, 0.9), Color(0.58, 0.58, 0.57, 0.7), Color(0.55, 0.55, 0.55, 0.0)])
		"gas":
			gases.append(self)
			_parts = _particles(48, 3.6, "smoke_thick", 3.7, 0.3, 1.0, Vector3(0, 0.1, 0))
			_parts.color_ramp = FxAssets.grad([0.0, 0.3, 0.75, 1.0], [Color(0.86, 0.9, 0.72, 0.0),
				Color(0.8, 0.86, 0.62, 0.7), Color(0.76, 0.82, 0.6, 0.5), Color(0.72, 0.78, 0.6, 0.0)])
	if kind != "fire":
		# a cloud: big, slowly turning and swelling puffs, lit from above, sorted back to front
		_parts.angle_max = 360.0
		_parts.angular_velocity_min = -10.0
		_parts.angular_velocity_max = 10.0
		_parts.scale_amount_curve = FxAssets.curve([Vector2(0, 0.7), Vector2(0.4, 1.0), Vector2(1, 1.2)])
		_parts.color_initial_ramp = FxAssets.grad([0.0, 1.0], [Color(0.9, 0.9, 0.9), Color(1.05, 1.05, 1.05)])
		_parts.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH


## One layer of the effect. tex: "flame", "spark", "smoke" (see FxAssets).
func _particles(n: int, life: float, tex: String, size: float, v0: float, v1: float, grav: Vector3,
		length: float = 0.0) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = n
	p.lifetime = life
	# smoke layers start pre-warmed: alpha-blended particles that have not spawned yet would show up
	# as a dark blot in the middle of the cloud (additive layers don't need it: black adds nothing).
	# Set before add_child - the emitter takes its first step as it enters the tree.
	p.preprocess = life if tex.begins_with("smoke") else 0.0
	if tex == "spark":
		p.mesh = FxAssets.quad("spark", size, length)
	else:
		p.mesh = FxAssets.quad(tex, size)
		p.angle_max = 360.0
		p.anim_offset_max = 1.0
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = radius * 0.8
	p.direction = Vector3.UP
	p.spread = 60.0
	p.initial_velocity_min = v0
	p.initial_velocity_max = v1
	p.gravity = grav
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.3
	p.position = Vector3(0, 0.6 if kind == "fire" else 1.2, 0)
	p.visibility_aabb = AABB(Vector3(-radius - 4, -2, -radius - 4), Vector3(radius * 2 + 8, 12, radius * 2 + 8))
	p.add_to_group("quality_particles")
	p.set_meta("base_amount", n)
	# sized before it enters the tree: resizing a running emitter can leave a stack of stale quads in
	# the middle of the cloud (seen in fixed-fps recordings)
	p.amount = maxi(mini(n, 8), int(n * [0.4, 0.7, 1.0][clampi(Settings.quality, 0, 2)]))
	add_child(p)
	return p


## How bright a cloud of smoke may look under the current sky: full by day, dim grey-blue at night.
static func _night_tint() -> Color:
	var b := 1.0
	var bt = Game.battle
	if bt and bt.get("day") and bt.day.env:
		var fog: Color = bt.day.env.fog_light_color
		b = clampf(fog.get_luminance() * 2.4, 0.5, 1.0)
	return Color(b, b, minf(1.0, b * 1.1), 1.0)


func _physics_process(delta: float) -> void:
	_age += delta
	if _age >= duration:
		if _parts:
			_parts.emitting = false
		for p in _extra:
			p.emitting = false
		if _light:
			_light.light_energy = move_toward(_light.light_energy, 0.0, delta * 4.0)
		if _snd:
			_snd.volume_db = move_toward(_snd.volume_db, -60.0, delta * 40.0)
		var linger := _parts.lifetime if _parts else 0.5
		for p in _extra:
			linger = maxf(linger, p.lifetime)
		fires.erase(self)
		if _age >= duration + linger:
			smokes.erase(self)
			gases.erase(self)
			queue_free()
		return
	if _light:
		# flicker: two out-of-step waves plus a little noise, softer than a new random value each frame
		_flicker += delta
		_light.light_energy = 2.5 + 0.45 * sin(_flicker * 13.0) * sin(_flicker * 4.7 + 1.3) + randf_range(-0.2, 0.2)
	_tick -= delta
	if _tick > 0.0:
		return
	_tick = 0.3 if kind == "fire" else 0.45
	match kind:
		"fire":
			_burn()
		"gas":
			_choke()
		"smoke":
			_blind()


func _burn() -> void:
	var foe := Game.TEAM_REGIME if team == Game.TEAM_REBEL else Game.TEAM_REBEL
	var src: Unit = source if is_instance_valid(source) and source is Unit else null
	for u in Game.units_near(global_position, radius * _grow(), foe):
		if u.ground_y > 1.0:
			continue
		var dmg := (11.0 if foe == Game.TEAM_REGIME else 6.0 * Game.difficulty)
		var res: int = u.take_hit({"damage": dmg, "kind": "burn", "dir": (u.global_position - global_position).normalized(),
			"force": 1.0, "source": src})
		if res > 0 and src == Game.player:
			Fx.damage_number(u.global_position + Vector3(0, 1.4, 0), dmg)
		if u is Enemy and not u.named and u.state in [Unit.State.IDLE, Unit.State.MOVE] and randf() < 0.25:
			# soldiers caught in the flames panic and run out
			u.knock += (u.global_position - global_position).normalized() * 4.0


func _choke() -> void:
	for u in Game.units_near(global_position, radius * _grow()):
		if u is Enemy and (u.kind == Enemy.Kind.RIOT or u.kind == Enemy.Kind.BOSS or u.kind == Enemy.Kind.DOG):
			continue   # gas masks
		if not u is Unit or u.ground_y > 1.0:
			continue
		var is_rebel: bool = u.team == Game.TEAM_REBEL
		var dmg := (4.0 if u == Game.player else 3.0) * (Game.difficulty if is_rebel else 0.5)
		u.take_hit({"damage": dmg, "kind": "burn", "dir": (u.global_position - global_position).normalized(),
			"force": 0.6})
		if randf() < 0.18:
			Sfx.play("cough", u.global_position + Vector3(0, 1.5, 0), -8.0 if u != Game.player else -2.0, 1.0, 0.1, 0.8)


func _blind() -> void:
	for u in Game.units_near(global_position, radius * _grow(), Game.TEAM_REGIME):
		if u is Enemy and not u is Boss:
			u.blind(1.0)
