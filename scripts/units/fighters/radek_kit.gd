extends FighterKit
## Radek Wolny, "the Houndmaster".
## Nine (Hound) fights at his side and does two things on command: she holds somebody down, or runs through the crowd and
## brings something back. The regime's guard dogs know his voice: they never bite him, and those that come near change
## sides. The Leash drags one enemy in; Full Length runs on along the ground.
## The Pack (Fury): every dog around comes over, and six more from Blackwater's kennels hunt with him for a while.

const VOICE := 6.5              # metres within which the regime's dogs know him ...
const CALL := 34.0              # ... and how far the whistle carries
const EARN := 40.0              # seconds until she finds something new
const SEE := 24.0               # ... and how far she sees what lies there already
const PACK := 6                 # dogs that come running
const STAY := 24.0              # seconds the pack hunts
const FRIEND := 18.0            # ... or a single dog that has changed sides
const BREATH := 9.0             # seconds before she can hold an officer, a duelist or a boss again
const PULL := Vector2(0.42, 0.62)       # Leash: when it is hauled in (seconds)
const STEP := 1.75              # Full Length: metres from one crack in the ground to the next ...
const STRIDE := 0.034           # ... and seconds
const STEEL := Color(1.0, 0.72, 0.42)

var dog: Hound
var _fetch_cd := 0.0
var _hold_cd := 0.0
var _voice_cd := 0.0
var _said := -30.0
var _leash: Unit
var _wave: Dictionary = {}
var _wave_i := 0
var _wave_n := 0
var _wave_t := 0.0
var _wave_skip := {}
var _wave_from := Vector3.ZERO
var _wave_dir := Vector3.FORWARD
var _whistled := false
var _done := false


func ready() -> void:
	chip_scale = 0.55            # the bite sleeve: thirty years of dogs have hung on it
	Game.model("pack_dog")   # so that nothing has to be loaded when the first one comes over
	_bring_her.call_deferred()


func _bring_her() -> void:
	if not is_instance_valid(p) or not p.is_inside_tree() or p.get_parent() == null:
		return
	dog = Hound.create_nine(p)
	dog.position = dog.heel()
	dog.rotation.y = p.rotation.y
	p.get_parent().add_child(dog)


func _here() -> bool:
	return dog != null and is_instance_valid(dog) and not dog.dead


func tick(delta: float) -> void:
	_fetch_cd = maxf(_fetch_cd - delta, 0.0)
	_hold_cd = maxf(_hold_cd - delta, 0.0)
	_voice_cd -= delta
	if _here():
		dog.bite = 24.0 * p.atk_mult
		dog.mend(delta)
	if _voice_cd <= 0.0:
		_voice_cd = 0.25
		_call_over(VOICE, 1, FRIEND)
	if not _wave.is_empty():
		_wave_t -= delta
		while _wave_t <= 0.0 and not _wave.is_empty():
			_wave_t += STRIDE
			_next_crack()


# --- they know his voice ----------------------------------------------------------------------------------------------

## Up to `most` of the regime's dogs within `reach` metres come over to him.
func _call_over(reach: float, most: int, seconds: float) -> int:
	var n := 0
	for u in Game.units_near(p.global_position, reach, Game.TEAM_REGIME):
		var e := u as Enemy
		if e == null or e.dead or e.kind != Enemy.Kind.DOG or n >= most:
			continue
		var h := _pack_dog(e.global_position * Vector3(1, 0, 1), seconds)
		h.rotation.y = e.rotation.y
		e.change_sides()
		n += 1
	if n > 0 and Game.battle_time - _said > 12.0 and most == 1:
		_said = Game.battle_time
		Game.say("The dog knows his voice. It changes sides.", Game.COL_GOLD)
	return n


func _pack_dog(at: Vector3, seconds: float) -> Hound:
	var h := Hound.create(p, "pack_dog")
	h.stay = seconds
	h.position = Vector3(at.x, 0.0, at.z)
	p.get_parent().add_child(h)
	Fx.hit_spark(h.global_position + Vector3(0, 0.75, 0), Color(1.0, 0.25, 0.2), true)
	Sfx.event("pack_bark", h.global_position + Vector3(0, 0.7, 0), -3.0, randf_range(0.9, 1.05))
	return h


func hurt(h: Dictionary) -> bool:
	var e := h.get("source") as Enemy
	return e == null or e.kind != Enemy.Kind.DOG


# --- his moves -----------------------------------------------------------------------------------------------------------

func begin(n: String) -> void:
	_leash = null
	match n:
		"charge2", "charge5":
			Sfx.event("dog_command", p.global_position + Vector3(0, 1.7, 0), 0.0, 1.0, true)
		"musou":
			_whistled = false
			_done = false
		"atk1", "atk4", "charge1", "charge3":
			Sfx.event("chain_handle", p.global_position + Vector3(0, 1.0, 0), 0.0, 1.0, true)
		"charge7":                               # along the fullest row, unless somebody is locked on
			if p.lock_target == null or not is_instance_valid(p.lock_target) \
					or p.flat_to(p.lock_target.global_position).length() > 10.0:
				p.face_now(best_row(10.0, 1.9, 50.0))
			Sfx.event("chain_handle", p.global_position + Vector3(0, 1.0, 0), 0.0, 1.0, true)


func control(n: String, t: float, delta: float) -> bool:
	match n:
		"charge6":
			if _leash != null and is_instance_valid(_leash) and not _leash.dead and t > PULL.x and t < PULL.y:
				_haul(t, delta)
			return true
		"charge7":
			if t < 0.62 and p._wish.length() > 0.2:
				p.face(p._wish, 2.6, delta)
			if t > 0.74 and t < 0.98:
				p.extra_vel = p.forward() * 4.5
			return true
		"musou":
			p.invuln = true
			if not _whistled and t > 0.34:
				_whistled = true
				_the_pack()
			if p._wish.length() > 0.2:
				p.face(p._wish, 3.0, delta)
				if t > 0.7 and t < 2.0:
					p.extra_vel = p._wish * 3.2
			return true
	return false


func special(n: String, i: int, hit: Dictionary) -> bool:
	match String(hit.special):
		"hold":
			_hold(n, i, hit)
			return true
		"fetch":
			_fetch(hit)
			return true
		"leash":
			_throw_leash(n, hit)
			return true
		"length":
			_wave = hit.duplicate()
			_wave.erase("special")
			_wave_i = 0
			_wave_n = ceili(float(hit.range) / STEP)
			_wave_t = 0.0
			_wave_skip = {}
			_wave_dir = p.forward()
			_wave_from = p.global_position + _wave_dir * 1.0
			Sfx.event("swing_chain_heavy", p.global_position + Vector3(0, 1.2, 0), 2.0, 0.9, true)
			Sfx.event("ground_slam", p.global_position + _wave_dir * 2.5, 2.0, 0.95, true)
			Sfx.event("hit_finisher", p.global_position + _wave_dir * 2.5, 0.0, 1.0, true)
			Game.shake(0.55)
			Game.rumble(0.6, 0.9, 0.35)
			return true
	return false


func ended(_n: String) -> void:
	_leash = null


# --- "Nine, hold!" --------------------------------------------------------------------------------------------------------

func _hold(n: String, i: int, hit: Dictionary) -> void:
	var u := _strongest(15.0, 65.0)
	p.kit.struck(n, i, hit, p.strike(n, hit))           # the chain cracks on the stones, and on whoever stands there
	if not _here() or dog.resting():
		return
	if u == null:
		dog.fetch(p.forward(), {"damage": 50.0, "kind": "knockdown", "force": 4.0}, p.atk_mult, null, "")
		return
	if _big(u):
		if _hold_cd > 0.0:                       # she goes for them all the same
			dog.go_for(u)
			Game.say("Nine is still catching her breath.", Game.COL_BAD)
			return
		_hold_cd = BREATH
	dog.hold_on(u)
	Game.say("Nine, hold!", STEEL)


## Those who would be helpless if she could hold them all the time.
func _big(u: Unit) -> bool:
	return u.super_armor or u.named or u is Enemy and (u as Enemy).kind in [Enemy.Kind.OFFICER, Enemy.Kind.DUELIST,
			Enemy.Kind.BOSS, Enemy.Kind.MOUNTED]


## Whom she is sent to: the locked-on enemy, else the one worth it most ahead of him.
func _strongest(far: float, cone: float) -> Unit:
	var fits := func(u: Unit) -> bool:
		return u is Enemy and not u.dead and not u.broken and u.ground_y < 1.0 and (u as Enemy).passive == 0 \
				and (u as Enemy).kind != Enemy.Kind.DOG
	if p.lock_target != null and is_instance_valid(p.lock_target) and fits.call(p.lock_target) \
			and p.flat_to(p.lock_target.global_position).length() < far + 4.0:
		return p.lock_target
	var best: Unit = null
	var best_s := -INF
	for u in Game.units_near(p.global_position, far, Game.TEAM_REGIME):
		if not fits.call(u) or _hold_cd > 0.0 and _big(u):
			continue
		var to := p.flat_to(u.global_position)
		if to.length() > 2.5 and p.forward().angle_to(to) > deg_to_rad(cone) \
				or Game.level != null and not Game.level.line_clear(p.global_position, u.global_position):
			continue
		var s := minf(u.max_hp, 1200.0) * 0.01 - to.length() * 0.35
		match (u as Enemy).kind:
			Enemy.Kind.OFFICER, Enemy.Kind.DUELIST:
				s += 14.0
			Enemy.Kind.FLAMER, Enemy.Kind.GRENADIER, Enemy.Kind.SHIELD, Enemy.Kind.RIOT, Enemy.Kind.MOUNTED:
				s += 4.0
			Enemy.Kind.RIFLE:
				s += 2.5
		if s > best_s:
			best_s = s
			best = u
	return best


# --- "Nine, fetch!" -------------------------------------------------------------------------------------------------------

func _fetch(hit: Dictionary) -> void:
	if not _here() or dog.resting():
		Game.say("Nine is still resting.", Game.COL_BAD)
		return
	var lying := _lying_there()
	var find := ""
	if lying == null and _fetch_cd <= 0.0:
		find = _needs()
		_fetch_cd = EARN
	dog.fetch(p.forward(), {"damage": float(hit.damage), "kind": String(hit.kind), "force": float(hit.force)},
			p._power * p.atk_mult, lying, find)
	Game.say("Nine, fetch!", STEEL)


## The nearest dropped item she can see, that he has not reached himself.
func _lying_there() -> Pickup:
	var best: Pickup = null
	var best_d := SEE
	for c in p.get_parent().get_children():
		var k := c as Pickup
		if k == null or k._taken >= 0.0 or k.life < 3.0 or k.kind == "supply" and _full():
			continue
		var d := p.global_position.distance_to(k.global_position)
		if d > 2.5 and d < best_d:
			best_d = d
			best = k
	return best


func _full() -> bool:
	for k in Player.SUBS:
		if int(p.subs[k]) < int(Player.SUB_MAX[k]):
			return false
	return true


## What would help him most right now.
func _needs() -> String:
	if p.hp < p.max_hp * 0.6:
		return "ration"
	var left := 0
	for k in Player.SUBS:
		left += int(p.subs[k])
	if left <= 1:
		return "supply"
	return "banner" if p.fury < Player.FURY_MAX * 0.7 else ("ration" if p.hp < p.max_hp * 0.92 else ("banner" if _full() else "supply"))


# --- Leash ----------------------------------------------------------------------------------------------------------------

func _throw_leash(n: String, hit: Dictionary) -> void:
	var far := float(hit.range)
	var u: Unit = null
	var lock := p.lock_target
	if lock != null and is_instance_valid(lock) and not lock.dead and p.flat_to(lock.global_position).length() < far + 1.0:
		u = lock
	else:                                        # the farthest worth having, straight ahead
		var best_s := -INF
		for e in Game.units_near(p.global_position, far, Game.TEAM_REGIME):
			var to := p.flat_to(e.global_position)
			var ang := p.forward().angle_to(to)
			if e.dead or e.broken or ang > deg_to_rad(32.0) or e.ground_y > 1.0 or e is Enemy and (e as Enemy).passive > 0:
				continue
			var s := to.length() - ang * 5.0 + (6.0 if e.named else 0.0) + minf(e.max_hp, 400.0) * 0.006
			if s > best_s:
				best_s = s
				u = e
	var dir := p.forward()
	if u != null:
		dir = p.flat_to(u.global_position).normalized()
		p.face_now(dir)
	Sfx.event("swing_chain_heavy", p.global_position + Vector3(0, 1.2, 0), 0.0, 1.15, true)
	# whoever stands between them feels it too
	var along: Array = []
	var reach := p.flat_to(u.global_position).length() if u != null else far
	for e in Game.units_near(p.global_position + dir * reach * 0.5, reach * 0.5 + 1.0, -1, p.team):
		var to := p.flat_to(e.global_position)
		var k := to.dot(dir)
		if not e.dead and k > 0.0 and k < reach + 0.3 and (to - dir * k).length() < float(hit.width) * 0.5 + e.radius \
				and clear(p.global_position + Vector3(0, 1.3, 0), e.global_position + Vector3(0, 1.1, 0)):
			along.append(e)
	if u != null and not along.has(u):
		u = null                                 # a wall
	strike_all(n, along, hit, dir)
	if u == null or not is_instance_valid(u) or u.dead:
		return
	_leash = u
	var at := u.global_position + Vector3(0, 1.45, 0)
	Fx.hit_spark(at, STEEL, true, -dir)
	Sfx.event("hit_chain_heavy", at, 2.0, 1.2, true)
	Sfx.event("chain_handle", at, 3.0, 1.15, true)
	if u is Enemy and not u.super_armor and u.state != Unit.State.DOWN:
		u._stagger(-dir, 0.5, 0.75)


## Hauled in, or, if they are too heavy, he is.
func _haul(t: float, _delta: float) -> void:
	var u := _leash
	var to := p.flat_to(u.global_position)
	var gap := to.length() - (1.45 + u.radius * 0.5)
	if gap <= 0.05:
		return
	var left := maxf(PULL.y - t, 0.03)
	var v := minf(gap / left, 34.0)
	if u.super_armor or u.weight > 5.0:
		p.extra_vel = to.normalized() * v
		return
	if u.state == Unit.State.AIR or u.state == Unit.State.DOWN:
		u.global_position -= to.normalized() * minf(gap, v * _delta)
	else:
		u.knock = -to.normalized() * v
		u.state_time = 0.0
		u._stun = 0.55


# --- Full Length ------------------------------------------------------------------------------------------------------------

## The ground breaks open a piece farther along, until something solid stops it.
func _next_crack() -> void:
	var c := _wave_from + _wave_dir * STEP * (_wave_i + 0.5)
	var up := Vector3(0, 0.7, 0)
	if _wave_i >= _wave_n or not clear(_wave_from - _wave_dir * 0.8 + up, c + up):
		_wave = {}
		return
	var q := _wave.duplicate()
	q["center"] = Vector3(c.x, 0.0, c.z)
	q["radius"] = float(_wave.width)
	q["arc"] = 360
	q["offset"] = 0.0
	q["skip"] = _wave_skip
	q["dir"] = _wave_dir
	var landed := p.strike("charge7", q, false)
	if landed > 0 and _wave_i < 3:
		Game.hitstop(0.05, 0.1)
	Fx.shockwave(q.center, 2.1, Color(1.0, 0.6, 0.3), 0.26, _wave_i > 1)
	if _wave_i > 1:
		Fx.dust(q.center, 1.3)
		Sfx.event("ground_slam", q.center, -9.0, 1.15 + 0.05 * _wave_i)
	Fx.hit_spark(q.center + Vector3(0, 0.15, 0), STEEL, true, Vector3.UP)
	_wave_i += 1


# --- The Pack ---------------------------------------------------------------------------------------------------------------

func _the_pack() -> void:
	Sfx.event("pack_howl", p.global_position + Vector3(0, 1.5, 0), 0.0, 1.0, true)
	Fx.shockwave(p.global_position, 13.0, Color(1.0, 0.3, 0.18), 0.7, false)
	if _here():
		dog.howl()
	Enemy.spread_fear(p.global_position, 34.0)
	var n := _call_over(CALL, 12, STAY)
	if n > 0:
		Game.say("Every dog in earshot changes sides!" if n > 1 else "The guard dog changes sides!", Game.COL_GOLD)
	# the rest come running from behind him
	var back := -p.forward()
	if p.cam:
		back = -p.cam.flat_forward()
	var side := Vector3.UP.cross(back)
	for k in PACK:
		var at := p.global_position + back * (12.0 + 1.7 * (k % 3)) + side * (k - (PACK - 1) * 0.5) * 2.1
		if Game.level != null:
			if not Game.level.line_clear(p.global_position, at):
				at = p.global_position + back * (4.0 + 0.8 * (k % 3)) + side * (k - (PACK - 1) * 0.5) * 1.1
			if not Game.level.line_clear(p.global_position, at):
				at = p.global_position + side * (0.6 if k % 2 == 0 else -0.6)
		var h := _pack_dog(at, STAY)
		h.face_now(-back)


## All of the chain on the ground: the stones jump all round.
func finale() -> bool:
	var fwd := p.forward()
	var c := p.global_position + fwd * 2.6
	Fx.shockwave(c, 9.5, Color(1.0, 0.5, 0.25), 0.55, false)
	Fx.flash_light(c + Vector3(0, 1.2, 0), Color(1.0, 0.6, 0.3), 7.0, 14.0, 0.35)
	for k in 10:
		var a := TAU * k / 10.0
		var at := p.global_position + Vector3(cos(a), 0.0, sin(a)) * 6.4
		if clear(p.global_position + Vector3(0, 0.8, 0), at + Vector3(0, 0.8, 0)):
			Fx.dust(at, 1.7)
	for k in 4:
		Fx.hit_spark(p.global_position + fwd * (1.4 + 1.2 * k) + Vector3(0, 0.15, 0), STEEL, true, Vector3.UP)
	Sfx.event("ground_slam", c, 4.0, 0.9, true)
	Game.shake(0.8)
	return true


# --- the end of the battle ---------------------------------------------------------------------------------------------------

func celebrate() -> void:
	if not _here():
		return
	var fwd := p.forward()
	dog.sit_by(p.global_position + Vector3.UP.cross(fwd) * 0.66 + fwd * 0.12, fwd)


func died() -> void:
	if _here():
		dog.sit_by(p.global_position + Vector3.UP.cross(p.forward()) * 1.0 + p.forward() * 0.4, -Vector3.UP.cross(p.forward()))
		Sfx.event("nine_whine", dog.global_position + Vector3(0, 0.6, 0), 2.0, 0.95, true)


func risen() -> void:
	if _here():
		dog.come_along()
		Sfx.event("nine_bark", dog.global_position + Vector3(0, 0.7, 0), 0.0, 1.0, true)


func badge() -> Dictionary:
	if not _here():
		return {}
	if dog.resting():
		return {"icon": "dog", "text": "Nine rests", "fill": dog.rested(), "on": false}
	var text := "Nine"
	match dog.order:
		Hound.Order.HOLD:
			text = "Nine holds" if dog.held() != null else "Nine goes for them"
		Hound.Order.FETCH:
			text = "Nine fetches"
	return {"icon": "dog", "text": text, "fill": dog.hp / dog.max_hp, "on": _fetch_cd <= 0.0}
