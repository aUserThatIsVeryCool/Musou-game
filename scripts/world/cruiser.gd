class_name Cruiser
extends Node3D
## The cruiser Obedience in the roads off the harbour, broadside on. Her turrets follow the hero, and every quarter of a
## minute a salvo comes down round them: red circles on the ground first, then the shells (into the water: white columns).
## Taking the Customs House blinds her (fewer, wider salvos). The coastal gun hits her three times: a near miss, a hit
## aft, the magazine. Then she heels over and settles until only her masts stand out of the water.

const MARK_R := 5.0              # metres: the circle a shell is announced with, and its blast
const DAMAGE := 105.0            # in the middle of the blast (x difficulty)
const FLIGHT := 2.3              # seconds between the circle and the shell
const TRAVERSE := 0.22           # rad/s: how fast the turrets turn
const MASTS := 32.0              # height of her masts over the waterline

var firing := false              # she shells the hero whenever they are inside `zone`
var zone := Rect2(-130, -140, 260, 204)
var blind := false               # her spotters ashore are gone
var spare := false               # she holds her fire for now
var rounds := 3                  # shells in a salvo
var gap := Vector2(14.0, 18.0)   # seconds between two salvos
var salvos := 0                  # how many she has fired (for tests)
var hits := 0
var down := false                # sunk (or sinking)
var sea: Sea
var model: Node3D
var _turrets: Array[Node3D] = []
var _muzzles: Array[Node3D] = []
var _flashes: Array[MeshInstance3D] = []
var _puffs: Array[CPUParticles3D] = []
var _next_gun := 0
var _t := 16.0
var _aim := Vector3(0, 0, 40)
var _fires: Array[Node3D] = []
var _silent: Array = []          # turrets that are out of action


static func create(level: Level, water: Sea, pos: Vector3, yaw_deg: float) -> Cruiser:
	var c := Cruiser.new()
	c.name = "Cruiser"
	c.sea = water
	level.add_child(c)
	c.model = level.place("cruiser", Vector3(pos.x, Sea.LEVEL, pos.z), yaw_deg, false, c)
	c._rig()
	water.float_on(c.model, 110.0, 14.0, 0.22)
	return c


func _rig() -> void:
	for n in ["turret_a", "turret_b", "turret_c"]:
		var t := model.find_child(n, true, false) as Node3D
		if t == null:
			continue
		if n == "turret_c":
			t.rotation.y = PI         # the after turret looks astern
		_turrets.append(t)
		var m := t.find_child("muzzle*", true, false) as Node3D
		_muzzles.append(m if m else t)
	if _muzzles.is_empty():           # (a stand-in without turrets)
		_muzzles.append(model)
	for m in _muzzles:
		var f := MeshInstance3D.new()
		f.mesh = FxAssets.quad("glow", 26.0)
		var mat := (FxAssets.mat("glow") as StandardMaterial3D).duplicate() as StandardMaterial3D
		mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		mat.vertex_color_use_as_albedo = false
		mat.albedo_color = Color(3.2, 2.0, 0.9)
		mat.disable_fog = true
		f.material_override = mat
		f.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		f.visible = false
		m.add_child(f)
		_flashes.append(f)
		_puffs.append(_puff(m))


## The burst of brown smoke a gun throws out over the water.
func _puff(at: Node3D) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.emitting = false
	p.one_shot = true
	p.local_coords = false
	p.amount = 9
	p.lifetime = 3.6
	p.explosiveness = 0.9
	p.mesh = FxAssets.quad("smoke", 9.0)
	p.direction = Vector3(1, 0.15, 0)
	p.spread = 16.0
	p.initial_velocity_min = 6.0
	p.initial_velocity_max = 26.0
	p.damping_min = 9.0
	p.damping_max = 14.0
	p.gravity = Vector3(1.4, 0.7, 0.4)
	p.angle_max = 360.0
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.2
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.35), Vector2(0.3, 0.9), Vector2(1, 1.7)])
	p.color_ramp = FxAssets.grad([0.0, 0.06, 0.4, 1.0], [Color(1.0, 0.8, 0.55, 0.0), Color(0.75, 0.68, 0.6, 0.75),
		Color(0.62, 0.62, 0.63, 0.45), Color(0.66, 0.68, 0.7, 0.0)])
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	at.add_child(p)
	return p


func _process(delta: float) -> void:
	if down:
		return
	var pl := Game.player as Node3D
	if is_instance_valid(pl):
		_aim = pl.global_position
	for i in _turrets.size():
		if i in _silent:
			continue
		var t := _turrets[i]
		var to := model.to_local(_aim) - t.position
		var want := atan2(-to.z, to.x)
		t.rotation.y = rotate_toward(t.rotation.y, want, TRAVERSE * delta)
	if not firing or Game.cinematic or not is_instance_valid(pl) or (pl as Unit).dead:
		return
	if not zone.has_point(Vector2(pl.global_position.x, pl.global_position.z)):
		return
	_t -= delta
	if _t <= 0.0 and not spare:
		_t = randf_range(gap.x, gap.y) * (1.7 if blind else 1.0) / clampf(Game.difficulty, 0.8, 1.25)
		salvo(pl.global_position, rounds, blind)


## Puts the next salvo off by at least `secs`.
func hold_fire(secs: float) -> void:
	_t = maxf(_t, secs)


## `n` shells round `at`. The first one leads the hero (unless she fires blind); none falls right on top of another.
func salvo(at: Vector3, n: int, wide := false) -> void:
	if down:
		return
	salvos += 1
	var pl := Game.player as Unit
	var a0 := randf() * TAU
	for i in n:
		var p := at
		if i == 0 and not wide and is_instance_valid(pl) and pl.global_position.distance_to(at) < 3.0:
			p += pl.velocity * 0.9
		else:
			var a := a0 + TAU * i / float(maxi(n, 1))
			p += Vector3(cos(a), 0, sin(a)) * randf_range(9.0, 17.0 if wide else 12.0)
		p.y = 0.0
		var delay := 0.32 * i + randf() * 0.08
		_shoot(delay)
		SpotterBalloon.shell_mark(_root(), p, delay + FLIGHT + 0.25, MARK_R)
		_later(delay + FLIGHT - 1.15, func(): Sfx.event("shell_incoming", p + Vector3(0, 8, 0)))
		_later(delay + FLIGHT + 0.25, _lands.bind(p))


func _root() -> Node:
	return Game.battle if is_instance_valid(Game.battle) else self


func _later(secs: float, what: Callable) -> void:
	get_tree().create_timer(maxf(secs, 0.01), false).timeout.connect(what)


func _lands(p: Vector3) -> void:
	if not is_instance_valid(Game.battle) or Game.battle.ended or Game.cinematic:
		return
	impact(p, 1.0)


## A shell strikes: a fountain where there is water, else an explosion that spares nobody.
static func impact(p: Vector3, size: float) -> void:
	if Water.under(p):
		Fx.water_blast(p, 1.15 * size)
		return
	Fx.explosion(p, 1.3 * size)
	var pl := Game.player as Node3D
	Game.shake(0.5 if is_instance_valid(pl) and pl.global_position.distance_to(p) < 14.0 else 0.18)
	Combat.blast(null, p, MARK_R * size, DAMAGE * Game.difficulty, "blast", 8.0, 9.0, -1)


## One gun goes off: a flash out in the roads, and the thunder as long after it as sound needs.
func _shoot(delay: float) -> void:
	var i := _next_gun % _muzzles.size()
	while i in _silent and _silent.size() < _muzzles.size():
		_next_gun += 1
		i = _next_gun % _muzzles.size()
	_next_gun += 1
	_later(delay, func():
		if down:
			return
		_flashes[i].visible = true
		_puffs[i].restart()
		_later(0.11, func(): _flashes[i].visible = false)
		var cam := get_viewport().get_camera_3d()
		var d := cam.global_position.distance_to(model.global_position) if cam else 200.0
		_later(d / 340.0, func(): Sfx.event("naval_gun_far" if d > 80.0 else "naval_gun", model.global_position + Vector3(0, 8, 0))))


# --- hit by the coastal gun ---------------------------------------------------------------------------------------

## The shell goes down just short of her: a column as high as her bridge.
func near_miss() -> void:
	fountain(model.global_transform * Vector3(4, 0, 17), 25.0)


## A column of water far out, big enough to be seen from the quays: it shoots up, spreads at the top and comes down again
## as a curtain of spray, over a ring of foam.
func fountain(at: Vector3, high: float) -> void:
	var p := Vector3(at.x, Sea.LEVEL, at.z)
	var up := sqrt(2.0 * 15.0 * high)
	var white := [Color(0.93, 0.97, 1.0, 0.0), Color(0.93, 0.97, 1.0, 0.95), Color(0.88, 0.93, 0.97, 0.75), Color(0.85, 0.91, 0.95, 0.0)]
	for k in [[26, 5.0, 4.0, 0.25, 1.05, 2.4, 2.0], [22, 3.6, 13.0, 0.1, 0.6, 1.9, 2.6], [16, 6.0, 78.0, 0.12, 0.34, 2.4, 5.0]]:
		var s := Water.emitter(_root(), "mist", k[1], float(k[1]) * 1.25, k[0], k[5])      # core, spray, foot
		s.position = p
		s.one_shot = true
		s.explosiveness = 0.86
		s.lifetime_randomness = 0.15
		s.emission_sphere_radius = k[6]
		s.spread = k[2]
		s.gravity = Vector3(0.6, -15.0 if float(k[2]) < 60.0 else -4.0, 0)
		s.damping_min = 0.0
		s.damping_max = 0.5
		s.initial_velocity_min = up * float(k[3])
		s.initial_velocity_max = up * float(k[4])
		s.scale_amount_curve = FxAssets.curve([Vector2(0, 0.45), Vector2(0.35, 0.8), Vector2(1, 1.7)])
		s.color_ramp = FxAssets.grad([0.0, 0.05, 0.55, 1.0], white)
		s.visibility_aabb = AABB(Vector3(-40, -10, -40), Vector3(80, 70, 80))
		s.emitting = true
		_later(4.0, s.queue_free)
	Sfx.event("water_blast", p, 6.0, 0.8)


## A shell goes in under the after turret: she burns aft, and that turret is silent.
func hit() -> void:
	hits += 1
	var at := model.global_transform * Vector3(-40, 6, 0)
	Fx.explosion(at, 4.0)
	_later(0.25, func(): Fx.explosion(model.global_transform * Vector3(-34, 8, 1), 2.6))
	_burn(Vector3(-40, 5.6, 0), Vector3(5, 0.5, 2.6), 5.0)
	Sfx.later(0.5, "ship_groan", model.global_position)
	if _muzzles.size() > 2:
		_silence(2)


func _silence(i: int) -> void:
	_silent.append(i)


func _burn(at: Vector3, box: Vector3, size: float) -> void:
	var f := Fx.make_burning(box, size, false)
	f.position = at
	model.add_child(f)
	_fires.append(f)
	var s := CPUParticles3D.new()        # a thin dark plume, blown out to sea
	s.amount = 14
	s.lifetime = 5.0
	s.local_coords = false
	s.mesh = FxAssets.quad("smoke", 8.0)
	s.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	s.emission_box_extents = box
	s.direction = Vector3(0.6, 1, -0.4)
	s.spread = 12.0
	s.initial_velocity_min = 3.0
	s.initial_velocity_max = 6.0
	s.gravity = Vector3(1.6, 0.6, -0.8)
	s.angle_max = 360.0
	s.scale_amount_min = 0.5
	s.scale_amount_max = 1.0
	s.scale_amount_curve = FxAssets.curve([Vector2(0, 0.4), Vector2(1, 1.8)])
	s.color_ramp = FxAssets.grad([0.0, 0.15, 0.5, 1.0], [Color(0.2, 0.18, 0.17, 0.0), Color(0.16, 0.15, 0.15, 0.6),
		Color(0.24, 0.24, 0.25, 0.32), Color(0.35, 0.36, 0.38, 0.0)])
	s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	s.position = at + Vector3(0, 2, 0)
	model.add_child(s)
	_fires.append(s)


## The magazine goes up under the fore turrets, her back breaks and she goes down.
func blow_up() -> void:
	hits += 1
	firing = false
	var at := model.global_transform * Vector3(33, 7, 0)
	Fx.explosion(at, 7.0)
	Fx.flash_light(at + Vector3(0, 6, 0), Color(1.0, 0.75, 0.45), 16.0, 180.0, 0.9)
	for i in 5:
		_later(0.18 + 0.22 * i, func(): Fx.explosion(model.global_transform * Vector3(33 - 13 * i, 7, randf_range(-3, 3)), randf_range(2.5, 4.5)))
	_burn(Vector3(28, 7.0, 0), Vector3(10, 0.8, 3.0), 9.0)
	_burn(Vector3(6, 8.0, 0), Vector3(8, 1.0, 3.0), 6.0)
	Game.shake(0.9)
	Game.rumble(0.9, 1.0, 1.0)


## She heels over and settles (`time` seconds; 0: at once) until only her masts stand out of the water.
func sink(time := 15.0) -> void:
	if down:
		return
	down = true
	firing = false
	sea.let_go(model)
	var flag := model.find_child("ensign", true, false) as Node3D
	var rest := model.transform
	var keel := func(k: float):
		var heel := deg_to_rad(27.0) * smoothstep(0.0, 0.75, k)
		var trim := deg_to_rad(-7.0) * smoothstep(0.1, 0.9, k)       # by the bow, where the magazine was
		var y := -(MASTS * 0.72) * pow(smoothstep(0.08, 1.0, k), 1.25)
		model.transform = Transform3D(rest.basis * Basis(Vector3.BACK, trim) * Basis(Vector3.RIGHT, heel), rest.origin + Vector3(0, y, 0))
	if time <= 0.0:
		keel.call(1.0)
		_put_out()
		if flag:
			flag.visible = false
		return
	Sfx.event("ship_sink", model.global_position + Vector3(0, 5, 0))
	var foam: Array = []
	for i in 6:             # the water boils along her side
		var m := Water.emitter(_root(), "mist", 7.0, 3.2, 34, 1.7)
		m.global_transform = Transform3D(rest.basis.orthonormalized(), rest * Vector3(-45 + 18 * i, 0, 8.0))
		m.angle_max = 40.0
		m.angle_min = -40.0
		m.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
		m.emission_box_extents = Vector3(10, 0.2, 1.6)
		m.spread = 50.0
		m.gravity = Vector3(0, -3.0, 0)
		m.initial_velocity_min = 1.0
		m.initial_velocity_max = 4.5
		m.color_ramp = FxAssets.grad([0.0, 0.15, 0.55, 1.0], [Color(0.93, 0.97, 1.0, 0.0), Color(0.93, 0.97, 1.0, 0.62),
			Color(0.9, 0.95, 0.98, 0.36), Color(0.88, 0.93, 0.97, 0.0)])
		m.visibility_aabb = AABB(Vector3(-40, -10, -40), Vector3(80, 50, 80))
		m.emitting = true
		foam.append(m)
	for s in 3:
		_later(2.0 + 3.6 * s, func(): Sfx.event("ship_groan", model.global_position))
	var t := create_tween()
	t.tween_method(keel, 0.0, 1.0, time)
	await t.finished
	for m in foam:
		if is_instance_valid(m):
			m.emitting = false
			m.create_tween().tween_callback(m.queue_free).set_delay(3.0)
	_put_out()


## The fires go out with the deck under water.
func _put_out() -> void:
	for f in _fires:
		if is_instance_valid(f):
			for p in [f] + f.get_children():
				if p is CPUParticles3D:
					p.emitting = false
	for f in _flashes:
		f.visible = false
