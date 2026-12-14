class_name Effects
extends Node3D
## Lingering area effects on the ground:
##   fire   - burning petrol (Molotov) or molten slag: hurts the other side's units standing in it
##   smoke  - a thick smoke screen: nobody inside can aim (rifles, snipers, searchlights, the balloon),
##            soldiers caught in it stumble about blind
##   gas    - tear gas from the riot police: the rebels inside cough, slow down and take damage;
##            the riot police themselves wear gas masks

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
var _light: OmniLight3D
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


func _grow() -> float:
	return clampf(0.35 + _age * 0.9, 0.35, 1.0)


func _ready() -> void:
	match kind:
		"fire":
			_parts = _particles(46, 0.9, Vector2(1.2, 1.2), true, [Color(1.0, 0.8, 0.35, 1.0),
				Color(1.0, 0.32, 0.06, 0.8), Color(0.12, 0.08, 0.08, 0.0)], 1.5, 3.0, Vector3(0, 1.0, 0))
			_light = OmniLight3D.new()
			_light.light_color = Color(1.0, 0.5, 0.18)
			_light.light_energy = 2.5
			_light.omni_range = radius * 3.0
			_light.position = Vector3(0, 1.2, 0)
			add_child(_light)
			_snd = Sfx.loop3d(self, "fire_loop", -6.0, 30.0, 5.0)
		"smoke":
			smokes.append(self)
			_parts = _particles(60, 4.5, Vector2(4.5, 4.5), false, [Color(0.62, 0.62, 0.6, 0.0),
				Color(0.6, 0.6, 0.58, 0.85), Color(0.5, 0.5, 0.5, 0.0)], 0.3, 1.0, Vector3(0, 0.12, 0))
		"gas":
			gases.append(self)
			_parts = _particles(48, 3.6, Vector2(3.6, 3.6), false, [Color(0.85, 0.9, 0.75, 0.0),
				Color(0.82, 0.88, 0.7, 0.6), Color(0.75, 0.8, 0.65, 0.0)], 0.3, 1.0, Vector3(0, 0.1, 0))


func _particles(n: int, life: float, size: Vector2, additive: bool, cols: Array, v0: float, v1: float,
		grav: Vector3) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = n
	p.lifetime = life
	# smoke and gas start pre-warmed: particles that have not spawned yet would show up as a dark
	# blot in the middle of the cloud (seen with the Compatibility renderer)
	p.preprocess = 0.0 if additive else life
	var q := QuadMesh.new()
	q.size = size
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if additive:
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	else:
		m.albedo_color = _night_tint()   # fire glows by itself; smoke and gas must not glow at night
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = Fx.SOFT
	q.material = m
	p.mesh = q
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = radius * 0.8
	p.direction = Vector3.UP
	p.spread = 60.0
	p.initial_velocity_min = v0
	p.initial_velocity_max = v1
	p.gravity = grav
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.3
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.3, 1.0])
	g.colors = PackedColorArray(cols)
	p.color_ramp = g
	p.position = Vector3(0, 0.6 if additive else 1.2, 0)
	p.visibility_aabb = AABB(Vector3(-radius - 4, -2, -radius - 4), Vector3(radius * 2 + 8, 12, radius * 2 + 8))
	p.add_to_group("quality_particles")
	p.set_meta("base_amount", n)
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
		if _light:
			_light.light_energy = move_toward(_light.light_energy, 0.0, delta * 4.0)
		if _snd:
			_snd.volume_db = move_toward(_snd.volume_db, -60.0, delta * 40.0)
		if _age >= duration + (_parts.lifetime if _parts else 0.5):
			smokes.erase(self)
			gases.erase(self)
			queue_free()
		return
	if _light:
		_light.light_energy = randf_range(2.0, 3.0)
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
