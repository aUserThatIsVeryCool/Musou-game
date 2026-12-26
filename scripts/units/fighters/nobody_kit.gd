extends FighterKit
## No. 307, "the Nobody".
## One of Them: he still wears the regime's coat and mask. When he has stood still for a moment its soldiers lose him among
## their own (Enemy._knows says who does not); with Guard held he marches through their ranks unseen, and his first blow
## out of them does far more harm. Rifle shots that go through a row, grenades that spare his own side, a bayonet rush.
## Mutiny (Fury): the soldiers round him tie on a red cloth and fight for the uprising for a while.

const STILL := 1.1              # seconds of standing still until they have lost him
const MARCH := 2.4              # how fast he can walk unnoticed (m/s)
const SHOW := 0.25              # running for this long gives him away
const EYES := 26.0              # metres from which its soldiers could see him at all
const AMBUSH := 2.3             # what the first blow from hiding is worth
const RUSH := Vector2(0.2, 0.76)        # Over the Top: when he runs (seconds) ...
const RUSH_SPEED := 17.0                # ... and how fast
const CALL := 15.0              # metres the call to mutiny carries
const PER_CALL := 3             # soldiers who come over with each of the three calls ...
const MUTINY := 8               # ... and at most in all
const LEAST := 5                # so many at least, even where no soldiers are: the rest come running from behind
const STAY := 26.0              # seconds they fight on for the uprising

var _still := 0.0
var _hid := false
var _watched := true            # soldiers of the regime are near
var _look_t := 0.0
var _run := 0.0
var _strike := false            # the attack now running comes out of hiding
var _said := -20.0
var _rushed: Dictionary = {}
var _rush: Dictionary = {}
var _mutiny: Array = []


func brings() -> Array:
	return ["red_cloth"]


func tick(delta: float) -> void:
	if p.state == Unit.State.ATTACK or p.state == Unit.State.HIT or p.state == Unit.State.AIR or p.state == Unit.State.DOWN:
		_still = 0.0
		return
	if _hid:
		_run = _run + delta if p.state == Unit.State.MOVE else 0.0
		if _run > SHOW:
			_show()
	elif p.state == Unit.State.IDLE and p._wish.length() < 0.12:
		_still += delta
		if _still >= STILL:
			_hide()
	else:
		_still = 0.0
	# he falls in: heels together, rifle across the chest. With nobody there to be fooled he stands at ease.
	_look_t -= delta
	if _look_t <= 0.0:
		_look_t = 0.4
		_watched = not Game.units_near(p.global_position, EYES, Game.TEAM_REGIME).is_empty()
	rest = "hide" if _watched and (_hid or _still > 0.45) else "idle"


func hidden() -> bool:
	return _hid


func _hide() -> void:
	_hid = true
	_run = 0.0
	var fooled := false
	for u in Game.units_near(p.global_position, EYES, Game.TEAM_REGIME):
		var e := u as Enemy
		if e and not e.dead and e.target == p and not e._knows(p):
			fooled = true
			e._think = minf(e._think, randf_range(0.0, 0.3))
	if fooled:
		Sfx.event("mask_breath", p.global_position + Vector3(0, 1.6, 0), 0.0, 1.0, true)
		if Game.battle_time - _said > 12.0:
			_said = Game.battle_time
			Game.say("They have lost you among their own.", Game.COL_GOLD)


func _show() -> void:
	_hid = false
	_still = 0.0
	_run = 0.0


# --- marching along ------------------------------------------------------------------------------------------------

func guard_up() -> void:
	if _hid:
		p.play("march" if p._wish.length() > 0.15 else "hide", 0.15)


func guarding(delta: float) -> bool:
	if not _hid:
		return false
	var w := minf(p._wish.length(), 1.0)
	if w > 0.15:
		p.face(p._wish, 5.0, delta)
		p.extra_vel = p._wish.normalized() * MARCH * w
		p.play("march", 0.2, w)
	else:
		p.play("hide", 0.25)
	return true


## Whoever is hit has been noticed.
func hurt(h: Dictionary) -> bool:
	if _hid and h.get("source") is Unit:
		_show()
	return true


# --- his moves -----------------------------------------------------------------------------------------------------

func begin(n: String) -> void:
	_strike = false
	if _hid:
		if n != "dodge" and n != "throw" and n != "musou":
			_strike = true
			p._power *= AMBUSH
			_startle()
		_show()
	_still = 0.0


## He steps out of the ranks: the men next to him have no idea what is happening.
func _startle() -> void:
	Sfx.event("counter", p.global_position + Vector3(0, 1.2, 0), 0.0, 1.0, true)
	for u in Game.units_near(p.global_position, 5.0, Game.TEAM_REGIME):
		var e := u as Enemy
		if e and not e.dead and e.kind != Enemy.Kind.BOSS:
			e.cooldown = maxf(e.cooldown, 1.0)


func struck(_n: String, _i: int, _hit: Dictionary, landed: int) -> void:
	_out_of_the_ranks(landed)


func _out_of_the_ranks(landed: int) -> void:
	if not _strike or landed <= 0:
		return
	_strike = false
	var at := p.global_position + p.forward() * 1.8 + Vector3(0, 1.1, 0)
	Fx.crit_burst(at)
	Fx.shockwave(p.global_position + p.forward() * 1.2, 3.6, Color(1.0, 0.35, 0.2), 0.3)
	Game.hitstop(0.1, 0.06)
	Game.shake(0.3)
	Enemy.spread_fear(at, 26.0)
	Game.say("Out of the ranks!", Game.COL_GOLD)


func control(n: String, t: float, delta: float) -> bool:
	match n:
		"charge2":
			# the drill moves forward step by step, the last lunge is a long one
			if p._wish.length() > 0.2:
				p.face(p._wish, 2.4, delta)
			p.extra_vel = p.forward() * (12.0 if t > 0.93 and t < 1.07 else (2.2 if t < 0.9 else 0.0))
			return true
		"charge6":
			if t > RUSH.x and t < RUSH.y:
				if p._wish.length() > 0.2:
					p.face(p._wish, 1.6, delta)
				var k := smoothstep(RUSH.x, RUSH.x + 0.08, t) * (1.0 - smoothstep(RUSH.y - 0.1, RUSH.y, t))
				p.extra_vel = p.forward() * RUSH_SPEED * k
				if not _rush.is_empty():
					var landed := p.strike(n, _rush, false)      # each of them once
					_out_of_the_ranks(landed)
			return true
		"musou":
			p.invuln = true
			if p._wish.length() > 0.2:
				p.face(p._wish, 3.0, delta)
			if t > 2.02 and t < 2.24:
				p.extra_vel = p.forward() * 9.0
			return true
	return false


func special(n: String, i: int, hit: Dictionary) -> bool:
	match String(hit.special):
		"shot":
			var landed := line_shot(n, hit)
			_out_of_the_ranks(landed)
			if i < p.attack_hits.size() - 1:
				Sfx.later(0.09, "bolt_cycle", p.global_position + Vector3(0, 1.3, 0), -4.0, 1.1)
			return true
		"rush":
			_rushed = {}
			_rush = hit.duplicate()
			_rush.skip = _rushed
			Sfx.event("swing_polearm_heavy", p.global_position + Vector3(0, 1.2, 0), 0.0, 1.0, true)
			Fx.dust(p.global_position, 0.8)
			return true
		"grenade", "bundle":
			_grenade(hit)
			return true
		"call":
			_call(i)
			return true
		"volley":
			_volley(n, hit)
			return true
	return false


func ended(n: String) -> void:
	if n == "charge6":
		_rush = {}
	_strike = false


# --- grenades --------------------------------------------------------------------------------------------------------

## Into the thickest of the crowd ahead, never behind a wall.
func _grenade(hit: Dictionary) -> void:
	var big: bool = hit.special == "bundle"
	var fwd := p.forward()
	var from := p.global_position + Vector3(0, 1.75, 0) + fwd * 0.35
	var at := p.global_position + fwd * (6.5 if big else 7.5)
	var best := -1.0
	var around := Game.units_near(p.global_position + fwd * 7.0, 8.0, Game.TEAM_REGIME)
	for u in around:
		var to := p.flat_to(u.global_position)
		if u.dead or to.length() < 3.0 or fwd.angle_to(to) > 0.75 or not clear(from, u.global_position + Vector3(0, 1.2, 0)):
			continue
		var n := 0.0
		for v in around:
			if not v.dead and v.global_position.distance_to(u.global_position) < float(hit.radius) * 0.75:
				n += 3.0 if v.get("named") else 1.0
		if u == p.lock_target:
			n += 4.0
		if n > best:
			best = n
			at = u.global_position
	var w := wall(from, at + Vector3(0, 0.6, 0))
	if w != Vector3.INF:
		at = w - fwd * 0.6
	var t := Thrown.launch(p, "bundle" if big else "stick", from, at)
	if t:
		t.power = float(hit.damage) * p._power * p.atk_mult
		t.reach = float(hit.radius)
	_strike = false
	Sfx.event("cloth", from, 2.0, 1.0, true)


# --- Mutiny ----------------------------------------------------------------------------------------------------------

## The rifle goes up, and with every call more of his old company come over.
func _call(i: int) -> void:
	if i == 0:
		_mutiny.clear()
	Fx.shockwave(p.global_position, 7.0 + 3.5 * i, Color(1.0, 0.28, 0.16), 0.45, false)     # no dust in front of him
	Fx.flash_light(p.global_position + Vector3(0, 2.4, 0), Color(1.0, 0.35, 0.2), 4.0, 10.0, 0.4)
	Sfx.event("mutiny_call", p.global_position + Vector3(0, 1.8, 0), 0.0, 1.0 + 0.04 * i, true)
	Game.shake(0.2)
	Enemy.spread_fear(p.global_position, 14.0)
	var near: Array = []
	for u in Game.units_near(p.global_position, CALL, Game.TEAM_REGIME):
		var e := u as Enemy
		if e and not e.dead and not e.broken and not e.named and e.ground_y < 1.0 and e.duel == null \
				and e.kind in [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.SHIELD]:
			near.append(e)
	near.sort_custom(func(a, b): return a.global_position.distance_squared_to(p.global_position) \
			< b.global_position.distance_squared_to(p.global_position))
	for e in near.slice(0, mini(PER_CALL, MUTINY - _mutiny.size())):
		_win_over(e)
	if i == 2:
		while _mutiny.size() < LEAST:
			_newcomer(_mutiny.size())


func _win_over(e: Enemy) -> void:
	var h := _mutineer(e.model_name, e.global_position * Vector3(1, 0, 1))
	h.rotation.y = e.rotation.y
	e.change_sides()


## Where there is nobody to win over (alone with a boss), comrades who mutinied before come running from behind.
func _newcomer(k: int) -> void:
	var fwd := p.forward()
	var side := Vector3.UP.cross(fwd) * (1.4 * ((k + 1) / 2) * (1.0 if k % 2 == 0 else -1.0))
	var at := p.global_position - fwd * 2.4 + side
	if not clear(p.global_position + Vector3(0, 1.2, 0), at + Vector3(0, 1.2, 0)):
		at = p.global_position - fwd * 0.8 + side * 0.4
	_mutineer(["soldier", "soldier_b", "soldier_c", "soldier_d"][k % 4], at).face_now(fwd)


func _mutineer(model: String, at: Vector3) -> Helper:
	var h := Helper.recruit(model, STAY)
	h.red_cloth = true
	h.rifle = true
	h.position = Vector3(at.x, 0.0, at.z)
	p.get_parent().add_child(h)
	h.play("cheer", 0.1)
	_mutiny.append(h)
	Fx.hit_spark(h.global_position + Vector3(0, 1.55, 0), Color(1.0, 0.25, 0.2), true)
	Fx.dust(h.global_position, 0.6)
	return h


## All of them together, the way he looks.
func _volley(n: String, hit: Dictionary) -> void:
	var fwd := p.forward()
	Fx.muzzle_flash(p._muzzle(), fwd)
	Sfx.event("rifle_shot", p._muzzle(), 0.0, 1.0, true)
	var k := 0
	for h in _mutiny:
		if is_instance_valid(h) and not h.dead:
			h.salute_volley(fwd, 0.03 * k)
			k += 1
	Sfx.event("volley", p.global_position + fwd * 2.0, 0.0, 1.0, true)
	Game.shake(0.45)
	var rows: Array = []
	for u in Game.units_near(p.global_position, float(hit.radius), Game.TEAM_REGIME):
		var to := p.flat_to(u.global_position)
		if not u.dead and (to.length() < 1.5 or fwd.angle_to(to) < deg_to_rad(float(hit.arc)) * 0.5) \
				and clear(p.global_position + Vector3(0, 1.3, 0), u.global_position + Vector3(0, 1.3, 0)):
			rows.append(u)
	strike_all(n, rows, hit)


func died() -> void:
	_show()


func badge() -> Dictionary:
	return {"icon": "mask", "text": "One of Them" if _hid else "Stand still", "fill": 1.0 if _hid else clampf(_still / STILL, 0.0, 1.0),
		"on": _hid}
