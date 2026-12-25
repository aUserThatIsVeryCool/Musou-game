class_name LogStack
extends Node3D
## A stack of tree trunks beside the road (Kessel Dam). One good blow knocks its stakes out, and the trunks roll away from whoever
## struck it: over everybody in their way, across the road and, if the gorge lies there, down it with all they have caught.
## Breakable like a billboard (Destructible, kind "logs"), the rest happens here.

const LONG := 8.0
const THICK := 0.25             # radius
const HURT := 78.0
const SLOWS := 1.9              # m/s per second on the snow
const LIES := 9.0               # seconds a trunk stays where it came to rest

var level: Level
var caught := 0                 # soldiers struck
var _logs: Array = []           # [node, velocity, spin so far, height speed, rest, {struck}, over the edge]
var _dir := Vector3.FORWARD
var _along := Vector3.RIGHT
var _snd: AudioStreamPlayer3D
var _by: Unit


static func create(lv: Level, pos: Vector3, rot_deg: float) -> Destructible:
	var d := Destructible.create(lv, "logs", "log_stack", pos, rot_deg, 40.0)
	d.broken.connect(func(what: Destructible):
		var s := LogStack.new()
		lv.add_child(s)
		s.let_go(lv, what))
	return d


## The stakes are out. They roll across their length, to the side the blow came towards.
func let_go(lv: Level, d: Destructible) -> void:
	level = lv
	_by = Game.player as Unit
	_along = d.global_basis.x.normalized()
	_dir = d.global_basis.z.normalized()
	if _dir.dot(d._wobble_dir) < 0.0:
		_dir = -_dir
	global_position = d.global_position
	var scene := lv.scene("log")
	var rows := [[0.25, 4], [0.7, 4], [1.15, 3], [1.6, 3], [2.05, 2]]
	for r in rows:
		for i in int(r[1]):
			var n := scene.instantiate() as Node3D
			lv.surface_detail(n, "log")
			add_child(n)
			n.global_position = d.global_position + Vector3(0, r[0], 0) + _dir * ((i - (int(r[1]) - 1) * 0.5) * 0.56) + _along * randf_range(-0.35, 0.35)
			n.global_basis = Basis(_along, Vector3.UP, _along.cross(Vector3.UP))
			var v := _dir * (randf_range(6.5, 9.0) + float(r[0]) * 1.6)
			_logs.append([n, v, 0.0, randf_range(0.0, 1.2), 0.0, {}, false])
	Sfx.event("logs_roll", global_position)
	Fx.dust(global_position + _dir, 1.6)
	Game.shake(0.4)
	Game.rumble(0.4, 0.7, 0.5)


func _physics_process(delta: float) -> void:
	_logs = _logs.filter(func(l): return is_instance_valid(l[0]))
	if _logs.is_empty():
		queue_free()
		return
	for l in _logs:
		var n: Node3D = l[0]
		var v: Vector3 = l[1]
		var p := n.global_position
		if l[6]:                                           # on its way down the gorge
			l[3] -= Unit.GRAVITY * delta
			p += v * delta + Vector3(0, l[3] * delta, 0)
			n.rotate(_dir, 0.7 * delta)
			n.global_position = p
			if p.y < Level.ABYSS + 1.0:
				if Fx._cam_dist(p) < 95.0:
					Fx.dust(p, 2.0)
					Sfx.event("fall_far", p)
				n.queue_free()
			continue
		if v.length() < 0.3:
			l[4] += delta
			if l[4] > LIES:
				n.position.y -= 0.25 * delta
				if l[4] > LIES + 2.5:
					n.queue_free()
			continue
		# down to the ground, hopping a little
		l[3] -= Unit.GRAVITY * delta
		p.y += float(l[3]) * delta
		if p.y < THICK:
			p.y = THICK
			l[3] = absf(float(l[3])) * 0.28 if absf(float(l[3])) > 1.5 else 0.0
		v = v.move_toward(Vector3.ZERO, SLOWS * delta)
		p += v * delta
		if p.y <= THICK + 0.05 and level.over_water(p):
			l[6] = true
			l[3] = 0.0
		elif _stopped(p):
			Sfx.event("log_hit", p, -4.0)
			v = -v * 0.12
		n.global_position = p
		n.global_basis = Basis(_dir.cross(Vector3.UP).normalized(), -v.length() * delta / THICK) * n.global_basis
		l[1] = v
		_run_over(l, p, v)


## Whether something solid stands in the way of the middle or either end.
func _stopped(p: Vector3) -> bool:
	for k in [-0.36, 0.0, 0.36]:
		var q: Vector3 = p + _along * LONG * k + _dir * 0.35
		if level._solid(level.world_to_cell(q)) and not level.over_water(q):
			return true
	return false


func _run_over(l: Array, p: Vector3, v: Vector3) -> void:
	if v.length() < 2.4 or p.y > 1.6:
		return
	for u: Unit in Game.units_near(p, LONG * 0.5 + 0.8):
		var id := u.get_instance_id()
		if u.dead or l[5].has(id):
			continue
		var o := u.global_position - p
		if absf(o.dot(_along)) > LONG * 0.5 + 0.2 or absf(o.dot(_dir)) > 0.75 or u.global_position.y > 1.0:
			continue
		l[5][id] = true
		if u.team == Game.TEAM_REBEL and not u is Player:
			continue                                       # our people jump over it
		if u is Player and u == Game.partner:
			continue
		if u.team == Game.TEAM_REGIME:
			caught += 1
		u.take_hit({"damage": HURT if u.team == Game.TEAM_REGIME else u.max_hp * 0.06, "kind": "knockdown", "dir": _dir, "force": 6.0 + v.length() * 0.8, "lift": 4.0,
			"source": _by if u.team == Game.TEAM_REGIME and is_instance_valid(_by) else null, "guard_break": true})
		Sfx.event("log_hit", u.global_position, -2.0)
