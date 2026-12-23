class_name WaterJet
extends MeshInstance3D
## A hard jet of water from a nozzle. It is made of packets that leave the nozzle one after the other and then fly on by
## themselves, so a swung nozzle draws a curved sheet of water. Whoever the water reaches is struck where and when it does
## (`touch`); walls and the ground stop it, and where it lands it splashes, wets the street and puts out fire.

const STEP := 0.3               # metres of water in a packet
const GRAVITY := 9.8
const MOST := 80                # packets in the air

var nozzle := Callable()        # () -> [place, direction] of the nozzle now
var touch := Callable()         # (units, directions): the water has reached these
var against := Callable()       # (from, to) -> the place on the way where a body stops it, or INF (Finisher)
var on := false: set = _turn
var speed := 25.0               # metres per second
var reach := 14.0               # metres it flies before it is nothing but spray
var thick := 1.0                # 1: as thick as a fire hose at full pressure makes it
var tear := 0.0                 # how torn it is from the start (1: hardly more than drops)
var again := INF                # seconds until the same jet can strike the same soldier once more
var team := Game.TEAM_REBEL

var _drops: Array[Packet] = []  # the oldest first
var _carry := 0.0               # metres of water not yet in a packet
var _made := 0.0                # metres of water so far
var _from := Vector3.ZERO       # the nozzle at the last tick
var _dir := Vector3.FORWARD
var _hit := {}                  # instance id -> when it was struck last
var _turns := 0
var _landed := 1.0              # seconds since the water last landed anywhere, and where
var _land := Vector3.ZERO
var _puddle_at := Vector3.INF
var _im: ImmediateMesh
var _spray: CPUParticles3D
var _splash: CPUParticles3D
var _mist: CPUParticles3D
var _snd: AudioStreamPlayer3D
var _ray := PhysicsRayQueryParameters3D.new()


class Packet:
	var at := Vector3.ZERO
	var last := Vector3.ZERO     # at the tick before (for the picture between two ticks)
	var vel := Vector3.ZERO
	var metre := 0.0             # how much water left before it
	var flown := 0.0
	var seen := Vector3.ZERO     # as far as a wall in the way has been looked for
	var gone := false


static func create(parent: Node, from: Callable) -> WaterJet:
	var j := WaterJet.new()
	j.nozzle = from
	parent.add_child(j)
	return j


func _ready() -> void:
	top_level = true
	global_transform = Transform3D.IDENTITY
	process_priority = 20        # after the fighter and their animation
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	extra_cull_margin = 16384.0
	_im = ImmediateMesh.new()
	mesh = _im
	material_override = FxAssets.mat("water")
	_ray.collision_mask = 1
	_spray = Water.emitter(self, "water_drop", 0.03, 0.42, 64, 0.5)
	_spray.spread = 4.0
	_spray.scale_amount_min = 0.5
	_spray.scale_amount_max = 1.4
	_splash = Water.emitter(self, "water_drop", 0.034, 0.17, 54, 0.55)
	_splash.emission_sphere_radius = 0.28
	_splash.spread = 62.0
	_splash.gravity = Vector3(0, -13.0, 0)
	_splash.initial_velocity_min = 1.6
	_splash.initial_velocity_max = 5.6
	_mist = Water.emitter(self, "mist", 1.0, 1.0, 12, 0.8)
	_mist.emission_sphere_radius = 0.35


func _turn(v: bool) -> void:
	if v == on:
		return
	on = v
	if v:
		_hit.clear()
		_carry = 0.0
		var n: Array = nozzle.call()
		_from = n[0]
		_dir = n[1]
		_spray.emitting = true
		Sfx.event("water_start", _from, 0.0, 1.0, true)
		if _snd == null:
			_snd = Sfx.loop3d(_spray, "water_jet_loop", -3.0, 60.0, 9.0, false, &"Combat")
		if _snd:
			_snd.volume_db = -3.0
			_snd.play()
	else:
		_spray.emitting = false
		Sfx.event("water_end", _from, 0.0, 1.0, true)
		if _snd:
			var t := create_tween()
			t.tween_property(_snd, "volume_db", -40.0, 0.25)
			t.tween_callback(func(): if not on: _snd.stop())


## The next push of the same jet: everyone can be struck again.
func fresh() -> void:
	_hit.clear()


func _physics_process(delta: float) -> void:
	_turns += 1
	_landed += delta
	for i in _drops.size():
		var d := _drops[i]
		if d.gone:
			continue
		d.last = d.at
		d.vel.y -= GRAVITY * delta
		d.at += d.vel * delta
		d.flown += speed * delta
		var body: Vector3 = against.call(d.last, d.at) if against.is_valid() else Vector3.INF
		if body != Vector3.INF:
			_lands(d, body, -d.vel.normalized())
		elif d.at.y <= Level.step_lift(d.at) + 0.03:
			_lands(d, d.at, Vector3.UP)
		elif (i + _turns) % 3 == 0:          # walls: every packet looks back over the way it came since it last did
			_look(d)
			if (i + _turns) % 6 == 0 and d.at.y < 1.8 + Level.step_lift(d.at):
				Effects.douse(d.at, half_width(d.flown))       # burning petrol it passes over goes out as well
		if d.flown > reach * 1.25:
			d.gone = true
	while not _drops.is_empty() and _drops[0].gone:
		_drops.pop_front()
	if on:
		_pour(delta)
	if touch.is_valid() and not _drops.is_empty():
		_strike()


## Is there a wall on the way it has come since it last looked? Then that is where it lands.
func _look(d: Packet) -> void:
	_ray.from = d.seen
	_ray.to = d.at
	d.seen = d.at
	var h := get_world_3d().direct_space_state.intersect_ray(_ray)
	if not h.is_empty():
		_lands(d, h.position, h.normal)


func _pour(delta: float) -> void:
	var n: Array = nozzle.call()
	var to: Vector3 = n[0]
	var dir: Vector3 = n[1]
	var way := speed * delta
	_carry += way
	while _carry >= STEP:
		_carry -= STEP
		var f := clampf(1.0 - _carry / way, 0.0, 1.0)      # when during this tick it left
		var d := Packet.new()
		_made += STEP
		d.metre = _made
		d.vel = _dir.slerp(dir, f) * speed if _dir.angle_to(dir) > 0.001 else dir * speed
		d.last = _from.lerp(to, f)
		d.flown = _carry
		d.at = d.last + d.vel * (_carry / speed)
		d.seen = d.last
		if _drops.size() < MOST:
			_drops.append(d)
	_from = to
	_dir = dir


func _lands(d: Packet, at: Vector3, normal: Vector3) -> void:
	d.gone = true
	d.at = at
	if _landed > 0.05:
		Water.douse(at, 1.6, 0.05)
	_landed = 0.0
	_land = at + normal * 0.06
	_splash.direction = (normal * 1.2 + d.vel.normalized().bounce(normal) * 0.7).normalized()
	if normal.y > 0.7 and (_puddle_at == Vector3.INF or _puddle_at.distance_to(at) > 1.1):
		_puddle_at = at
		Water.puddle(at, randf_range(0.8, 1.3) * thick)


## How far to the side the water reaches after so many metres.
func half_width(flown: float) -> float:
	return (0.06 + 0.62 * pow(clampf(flown / reach, 0.0, 1.2), 1.15)) * thick


func _strike() -> void:
	var a := _drops[0].at
	var b := _drops[-1].at
	var mid := (a + b) * 0.5
	var far := 0.0
	for d in _drops:
		far = maxf(far, Vector2(d.at.x - mid.x, d.at.z - mid.z).length())
	var now := Game.battle_time
	var units: Array = []
	var ways: Array = []
	for u in Game.units_near(mid, far + 1.5, -1, team):
		if u.dead or u.team == Game.TEAM_NEUTRAL or now - float(_hit.get(u.get_instance_id(), -INF)) < again:
			continue
		var at: Vector3 = u.global_position
		for d in _drops:
			var y := d.at.y - at.y
			if d.gone or y < -0.3 or y > 2.4:
				continue
			var r: float = u.radius + half_width(d.flown) + 0.1
			if Vector2(d.at.x - at.x, d.at.z - at.z).length_squared() < r * r:
				if d.seen != d.at:
					_look(d)                 # not through a wall
					if d.gone:
						continue
				_hit[u.get_instance_id()] = now
				units.append(u)
				ways.append(Vector3(d.vel.x, 0.0, d.vel.z).normalized())
				break
	if not units.is_empty():
		touch.call(units, ways)


# --- the picture --------------------------------------------------------------------------------------------------------

func _process(_delta: float) -> void:
	_splash.emitting = _landed < 0.09
	_mist.emitting = _splash.emitting
	if _splash.emitting:
		_splash.global_position = _land
		_mist.global_position = _land + Vector3(0, 0.25, 0)
	_im.clear_surfaces()
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var back := 1.0 - Engine.get_physics_interpolation_fraction()
	var pts: Array[Vector3] = []
	var info: Array[Vector2] = []            # metre, flown
	if on:
		var n: Array = nozzle.call()
		pts.append(n[0])
		info.append(Vector2(_made + _carry, 0.0))
		_spray.global_position = n[0]
		_spray.direction = n[1]
		_spray.initial_velocity_min = speed * 0.72
		_spray.initial_velocity_max = speed * 1.03
		_spray.lifetime = clampf(reach / speed, 0.2, 0.8)
	for i in range(_drops.size() - 1, -1, -1):
		var d := _drops[i]
		if d.flown < 0.2 and on:
			continue
		pts.append(d.at.lerp(d.last, back) if not d.gone else d.at)
		info.append(Vector2(d.metre, d.flown if not d.gone else -1.0))
	if pts.size() < 3:
		return
	var n := pts.size()
	var sides := _sides(pts, cam.global_position)
	# how much water there still is before the ends: they thin out into drops
	var front := PackedFloat32Array()
	var tail := PackedFloat32Array()
	front.resize(n)
	tail.resize(n)
	for i in range(1, n):
		tail[i] = tail[i - 1] + pts[i].distance_to(pts[i - 1])
		front[n - 1 - i] = front[n - i] + pts[n - 1 - i].distance_to(pts[n - i])
	for layer in 2:
		_im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
		for i in n:
			var flown := maxf(info[i].y, 0.0)
			var end := smoothstep(0.0, 2.6, front[i]) * (1.0 if on else smoothstep(0.0, 2.6, tail[i]))
			var w := half_width(flown) * (2.3 if layer == 0 else 1.15) * (0.8 if flown < 0.5 and layer == 0 else 1.0)
			w *= 0.45 + 0.55 * end
			if i > 0 and i < n - 1:         # not wider than the bend it flies
				var a := pts[i - 1] - pts[i]
				var b := pts[i] - pts[i + 1]
				var turn := a.angle_to(b)
				if turn > 0.05:
					w = minf(w, 0.9 * (a.length() + b.length()) * 0.5 / turn)
			var brk := clampf(0.1 + tear + clampf(flown / reach, 0.0, 1.0) * 0.75 + (0.35 if layer == 0 else 0.0)
					+ 0.6 * (1.0 - end), 0.0, 1.0)
			var al := (0.4 if layer == 0 else 1.0) * (1.0 - smoothstep(0.82, 1.2, flown / reach)) * end
			if info[i].y < 0.0:
				al = 0.0
			for s in [-1.0, 1.0]:
				_im.surface_set_normal(sides[i])
				_im.surface_set_color(Color(brk, float(layer), 0.0, al))
				_im.surface_set_uv(Vector2(info[i].x, 0.5 + 0.5 * s))
				_im.surface_add_vertex(pts[i] + sides[i] * w * s)
		_im.surface_end()


## Which way the ribbon is wide at each point so that it faces the eye, without flipping over where the water comes
## straight at it.
static func _sides(pts: Array[Vector3], eye: Vector3) -> PackedVector3Array:
	var n := pts.size()
	var raw := PackedVector3Array()
	var last := Vector3.ZERO
	for i in n:
		var t := (pts[maxi(i - 1, 0)] - pts[mini(i + 1, n - 1)]).normalized()
		var s := t.cross((eye - pts[i]).normalized())
		var sure := s.length()
		s = s / sure if sure > 1e-4 else Vector3.ZERO
		if last != Vector3.ZERO:
			if s.dot(last) < 0.0:
				s = -s
			s = last.lerp(s, clampf(sure * 2.0, 0.08, 1.0)).normalized()
		elif s == Vector3.ZERO:
			s = Vector3.RIGHT
		raw.append(s)
		last = s
	var out := PackedVector3Array()
	for i in n:
		var sum := Vector3.ZERO
		for k in range(maxi(i - 2, 0), mini(i + 3, n)):
			sum += raw[k]
		out.append(sum.normalized() if sum.length_squared() > 1e-6 else raw[i])
	return out
