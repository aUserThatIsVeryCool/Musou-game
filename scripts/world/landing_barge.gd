class_name LandingBarge
extends Node3D
## A landing barge: it follows its lane in from the sea, drops its bow ramp on the edge of the quay and puts a dozen
## marines ashore; then it backs out again. While they are aboard nobody can reach the men. If its berth is shut while it
## is on the way it turns back - or is crushed by what shuts the berth.

signal landed(men: Array)

const SPEED := 6.5               # m/s on the way in
const BACK := 4.0                # ... and out
const DECK := 0.9                # the deck over the water line
const HINGE := 7.32              # where the ramp hangs, from the barge's middle
const GAP := 1.85                # from there to the edge of the quay once the ramp lies on it
const REST := deg_to_rad(-68.5)  # the ramp's turn when it does (0: up)
const RUN := 5.2                 # m/s: the men over the ramp
const EVERY := 0.24              # seconds between two men leaving

enum { COMING, LANDING, UNLOADING, LEAVING, STAYING, WRECKED }

var state := COMING
var berth := ""                  # where it is going (the stage's name for the place)
var goal := Vector3.ZERO         # what the men are after once they are ashore
var hunt := false                # they go for the hero at once
var men: Array = []              # [unit, place on the deck, seconds since they set off (< 0: still waiting)]
var model: Node3D
var _ramp: Node3D
var _curve := Curve3D.new()
var _s := 0.0
var _v := SPEED
var _t := 0.0
var _seed := randf() * 20.0
var _wake: Array = []
var _snd: AudioStreamPlayer3D
var _shut_in := false            # its way out is barred: it stays at the quay


## `lane`: from the open sea to the berth; its last point is where the bow touches the quay.
static func create(level: Level, units_root: Node3D, lane: Array, n: int, mix: Array) -> LandingBarge:
	var b := LandingBarge.new()
	b._lay(lane)
	b.model = level.place("landing_barge", Vector3.ZERO, 0.0, false, b)
	level.add_child(b)
	b._ramp = b.model.find_child("ramp", true, false) as Node3D
	b._ride()
	for i in n:
		var e := Enemy.create(Game.battle._mix_kind(mix))
		var seat := Vector3(4.6 - 1.9 * float(i / 3), DECK, (i % 3 - 1) * 1.05 + randf_range(-0.12, 0.12))
		e.patient = true
		units_root.add_child(e)
		e.puppet = true
		e.wakeful = true
		e.set_smoothing(false)
		b.men.append([e, seat, -1.0])
	b._carry()
	for sz in [-1.0, 1.0]:
		var w := Water.emitter(b, "mist", 1.5, 0.8, 9, 0.8)
		w.position = Vector3(6.4, 0.1, 1.9 * sz)
		w.direction = Vector3(-0.4, 0.5, sz)
		w.initial_velocity_max = 2.4
		w.emitting = true
		b._wake.append(w)
	b._snd = Sfx.loop3d(b, "barge_engine_loop" if Sfx.stream("barge_engine_loop") else "engine_loop", -5.0, 90.0, 10.0)
	return b


func _lay(lane: Array) -> void:
	var pts := lane.duplicate()
	# the barge's middle stops short of the quay by its bow and the ramp's gap
	var last: Vector3 = pts[-1]
	var way: Vector3 = (last - (pts[-2] as Vector3)).normalized()
	pts[-1] = last - way * (HINGE + GAP)
	for i in pts.size():
		var a: Vector3 = pts[maxi(i - 1, 0)]
		var b: Vector3 = pts[mini(i + 1, pts.size() - 1)]
		var tan := (b - a) * 0.22
		if i == pts.size() - 1:
			tan = way * 7.0          # it comes in square to the quay
		_curve.add_point(pts[i], -tan, tan)


func _where(s: float) -> Vector3:
	return _curve.sample_baked(clampf(s, 0.0, _curve.get_baked_length()), true)


func _ride() -> void:
	var p := _where(_s)
	var h := _where(_s + 1.2) - _where(_s - 1.2)
	var bob := sin(_t * 1.5 + _seed) * 0.05
	position = Vector3(p.x, Sea.LEVEL + bob, p.z)
	if h.length_squared() > 0.001:
		rotation = Vector3(sin(_t * 1.1 + _seed) * 0.012, atan2(-h.z, h.x), 0.02 * clampf(_v / SPEED, -1.0, 1.0) + sin(_t * 0.9 + _seed) * 0.01)


## Who is still on board.
func _aboard() -> Array:
	return men.map(func(m): return m[0]).filter(func(e): return is_instance_valid(e) and e.puppet)


## The men stand where the deck takes them.
func _carry() -> void:
	for m in men:
		if float(m[2]) >= 0.0 or not is_instance_valid(m[0]):
			continue
		var e: Enemy = m[0]
		e.global_position = global_transform * (m[1] as Vector3)
		e.rotation.y = rotation.y + PI * 0.5


func _physics_process(delta: float) -> void:
	_t += delta
	var end := _curve.get_baked_length()
	match state:
		COMING:
			_v = minf(SPEED, sqrt(2.0 * 1.1 * maxf(end - _s, 0.0)) + 0.35)
			_s += _v * delta
			if _s >= end - 0.02:
				_touch()
		LANDING, UNLOADING:
			_v = 0.0
			if state == UNLOADING:
				_unload(delta)
		LEAVING:
			_v = maxf(_v - 1.6 * delta, -BACK)
			_s += _v * delta
			if _s <= 1.0:
				_gone()
				return
		STAYING:
			_v = 0.0
		WRECKED:
			return
	_ride()
	_carry()
	for w in _wake:
		w.emitting = absf(_v) > 1.2


func _touch() -> void:
	state = LANDING
	_s = _curve.get_baked_length()
	var bow := global_transform * Vector3(HINGE, 0, 0)
	Fx.splash(bow, Vector3.UP, 1.4)
	Water.foam(bow, 3.4, 5.0)
	Sfx.event("barge_land", bow + Vector3(0, 1, 0))          # the chains run, and after a second the ramp drops
	var t := create_tween()
	t.tween_interval(0.5)
	if _ramp:
		t.tween_property(_ramp, "rotation:z", REST, 0.55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	else:
		t.tween_interval(0.55)
	await t.finished
	if not is_inside_tree() or state != LANDING:
		return
	Fx.dust(bow + global_basis.x * (GAP + 0.3) + Vector3(0, 1.6, 0), 1.0)
	Sfx.event("enemy_charge", bow + Vector3(0, 2.6, 0), 2.0)
	state = UNLOADING
	_t0 = 0.0
	var out := _aboard()
	landed.emit(out)


var _t0 := 0.0


## One after the other they run over the ramp; on the quay each is a soldier like any other again.
func _unload(delta: float) -> void:
	_t0 += delta
	var left := 0
	for i in men.size():
		var m: Array = men[i]
		if not is_instance_valid(m[0]) or not (m[0] as Enemy).puppet:
			continue
		var e: Enemy = m[0]
		left += 1
		if _t0 < i * EVERY:
			continue
		if float(m[2]) < 0.0:
			m[2] = 0.0
			e.play_run(0.1, 1.0)
		m[2] = float(m[2]) + delta * RUN
		var seat: Vector3 = m[1]
		var x := seat.x + float(m[2])                    # along the barge
		var p := global_transform * Vector3(x, DECK, seat.z)
		p.y = position.y + DECK
		if x > HINGE + GAP:
			p.y = 0.0
		elif x > HINGE:
			p.y = lerpf(p.y, 0.11, (x - HINGE) / GAP)
		e.global_position = p
		if x > HINGE + GAP + 0.95:
			_ashore(e)
	if left == 0:
		_away()


func _ashore(e: Enemy) -> void:
	e.puppet = false
	e.position.y = 0.0
	e.state = Unit.State.IDLE
	e.stand_here()
	e.set_smoothing(true)
	if e.dead:
		return
	e.home = goal + Vector3(randf_range(-9, 9), 0, randf_range(-9, 9))
	if not Game.level.is_open(e.home):
		e.home = goal
	var pl := Game.player as Node3D
	if hunt or is_instance_valid(pl) and pl.global_position.distance_to(e.global_position) < 48.0:
		e.aggro = true
		e.leash = 160.0
	var him: WeakRef = weakref(e)
	get_tree().create_timer(50.0, false).timeout.connect(func():
		if him.get_ref():
			him.get_ref().wakeful = false)   # by now they are where they were going


func _away() -> void:
	if _shut_in:
		state = STAYING
		if _snd:
			_snd.stop()
		return
	state = LEAVING
	if _ramp:
		create_tween().tween_property(_ramp, "rotation:z", 0.0, 1.4)


## The berth has been shut: it backs off again with everybody aboard. False if it is too late for that.
func turn_back() -> bool:
	if state == LEAVING:
		return _s < _curve.get_baked_length() * 0.72
	if state != COMING or _s > _curve.get_baked_length() * 0.72:
		return false
	state = LEAVING
	return true


## Its way out is barred: it lands its men, if it still has any, and lies at the quay for good.
func stay() -> void:
	_shut_in = true
	if state == LEAVING:
		state = STAYING


## Puts it somewhere on its lane (0: out in the roads, 1: at the quay), under way.
func skip_to(k: float) -> void:
	state = COMING
	_s = k * _curve.get_baked_length()
	if _ramp:
		_ramp.rotation.z = 0.0
	_ride()
	_carry()
	for e: Enemy in _aboard():
		e.stand_here()


## Seconds until it touches the quay.
func eta() -> int:
	return int(ceil(maxf(_curve.get_baked_length() - _s, 0.0) / SPEED)) + 1


## Something heavy comes down on it: it goes under with whoever is still aboard.
func wreck() -> void:
	if state == WRECKED:
		return
	state = WRECKED
	if _snd:
		_snd.stop()
	Fx.explosion(global_position + Vector3(0, 1, 0), 1.6)
	Fx.water_blast(global_position, 1.2)
	for w in _wake:
		w.emitting = false
	for e: Enemy in _aboard():
		e.puppet = false
		e.set_meta(&"shipwrecked", true)
		e.position.y = maxf(e.position.y, 0.05)
		e.stand_here()
		e._launch(Vector3(randf_range(-1, 1), 0, randf_range(-1, 1)).normalized(), randf_range(5.0, 9.0), 5.0)
		e.last_attacker = Game.player
	var t := create_tween().set_parallel()
	t.tween_property(self, "position:y", Sea.LEVEL - 4.0, 3.2).set_ease(Tween.EASE_IN)
	t.tween_property(self, "rotation:x", 0.7 * signf(randf() - 0.5), 3.2)
	await t.finished
	queue_free()


func _gone() -> void:
	for e: Enemy in _aboard():
		Game.unregister(e)
		e.queue_free()
	queue_free()
