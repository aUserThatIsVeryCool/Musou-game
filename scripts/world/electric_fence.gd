class_name ElectricFence
extends Node3D
## The electric fences of the switchyard and the labour camp (DamLevel): whoever is thrown or driven against the wires gets the
## current. It does not ask for sides: a soldier who flies into them is as good as gone, a fighter loses a little health. Once
## the switchyard is taken they are dead (`power_off`).

const REACH := 1.0            # metres from the wires
const HURT := 95.0            # a soldier
const HURT_HERO := 0.05       # a fighter: this share of their health
const FAST := 3.2             # m/s: somebody who only walks past is not drawn in
const AGAIN := 1.4            # seconds until the same one can be struck again

var live := true
var struck := 0               # soldiers (for the results and tests)
var _segs: Array = []         # [from, to]
var _last := {}               # instance id -> clock
var _t := 0.0
var _spark_t := 0.0
var _hums: Array = []


func setup(segments: Array) -> void:
	name = "ElectricFence"
	_segs = segments
	for i in range(0, _segs.size(), 2):
		var n := Node3D.new()
		add_child(n)
		n.position = ((_segs[i][0] as Vector3) + _segs[i][1]) * 0.5 + Vector3(0, 1.4, 0)
		hum(n, -13.0, 22.0, 4.0)


## Something hums as long as there is current (the wires, the transformers of the switchyard).
func hum(at: Node3D, volume: float, reach: float, near: float) -> void:
	var s := Sfx.loop3d(at, "transformer_hum_loop", volume, reach, near)
	if s:
		_hums.append(s)


func _physics_process(delta: float) -> void:
	if not live:
		return
	_t -= delta
	if _t > 0.0:
		return
	_t = 0.05
	var hero := Game.player as Node3D
	for s in _segs:
		var a: Vector3 = s[0]
		var b: Vector3 = s[1]
		var mid := (a + b) * 0.5
		if hero != null and hero.global_position.distance_to(mid) > 60.0:
			continue
		for u: Unit in Game.units_near(mid, a.distance_to(b) * 0.5 + REACH):
			if u.dead or u.sinking or u.invuln or Game.clock() - float(_last.get(u.get_instance_id(), -9.0)) < AGAIN:
				continue
			var p := Geometry3D.get_closest_point_to_segment(Vector3(u.global_position.x, 0, u.global_position.z), a, b)
			if Vector2(u.global_position.x - p.x, u.global_position.z - p.z).length() > REACH:
				continue
			if u.knock.length() + (3.0 if u.state == Unit.State.AIR else 0.0) < FAST:
				continue
			_bite(u, p)
	# now and then a spark jumps over an insulator
	_spark_t -= 0.05
	if _spark_t <= 0.0 and hero != null:
		_spark_t = randf_range(0.5, 1.6)
		var s: Array = _segs[randi() % _segs.size()]
		var p: Vector3 = (s[0] as Vector3).lerp(s[1], randf()) + Vector3(0, randf_range(0.5, 2.4), 0)
		if p.distance_to(hero.global_position) < 34.0:
			Arcs.bolt(p, p + Vector3(randf_range(-0.3, 0.3), randf_range(-0.35, 0.35), randf_range(-0.3, 0.3)), 0.12, 0.025, 0.1)
			Sfx.event("arc_small", p)


func _bite(u: Unit, p: Vector3) -> void:
	_last[u.get_instance_id()] = Game.clock()
	var chest := u.global_position + Vector3(0, 1.1, 0)
	Arcs.strike(p + Vector3(0, 1.9, 0), chest, 1.0)
	Arcs.crawl(u, 0.7)
	var away := Vector3(u.global_position.x - p.x, 0, u.global_position.z - p.z)
	away = away.normalized() if away.length() > 0.05 else Vector3.FORWARD
	var by: Unit = u.last_attacker if is_instance_valid(u.last_attacker) and u.last_attacker is Unit else null
	if u is Player:
		u.take_hit({"damage": u.max_hp * HURT_HERO, "kind": "heavy", "dir": away, "force": 5.0, "source": null, "guard_break": true, "shock": true})
		return
	if u.team == Game.TEAM_REGIME:
		struck += 1
	u.take_hit({"damage": HURT, "kind": "knockdown", "dir": away, "force": 5.0, "source": by, "guard_break": true, "shock": true})


## The switchyard is ours: no more current.
func power_off() -> void:
	if not live:
		return
	live = false
	for h in _hums:
		if is_instance_valid(h):
			(h as Node).queue_free()
	for s in _segs:
		var p: Vector3 = ((s[0] as Vector3) + s[1]) * 0.5 + Vector3(0, 2.0, 0)
		Arcs.bolt(p + Vector3(-2, 0, 0), p + Vector3(2, 0, 0), 0.3, 0.04)
