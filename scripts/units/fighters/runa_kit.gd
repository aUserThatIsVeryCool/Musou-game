extends FighterKit
## Runa Lind, "the Owl".
## Her shots go through several soldiers and do more harm the farther they fly (worth); walls stop them. Tripwires
## (TripWire), a mark that sends everybody after one enemy (OwlMark), a bullet that jumps from helmet to helmet, and a leap
## over the crowd. Every officer she brings down is a notch less in the stock of her rifle, and each of those counts.
## Forty-One (Fury): time nearly stands still, every press of Attack is a shot.

const NEAR := Vector2(4.0, 0.75)        # closer than this (metres) a shot is worth so much ...
const SURE := 8.0                       # ... from here all of it ...
const FAR := Vector2(14.0, 1.35)        # ... and from beyond this so much
const NOTCHES := 41
const PER_NOTCH := 0.005                # what every notch she has scratched out adds to all her shots

const LEAP := Vector2(0.08, 0.46)       # atk5: when she leaps back (seconds) ...
const LEAP_SPEED := 11.0
const HOP := Vector2(0.44, 0.78)        # Tripwire: the hop back behind it
const HOP_SPEED := 14.5
const WINGS := Vector2(0.14, 1.08)      # Silent Wings: when she is in the air
const WINGS_SPEED := 8.8
const LINK := 0.05                      # Helmet to Helmet: seconds from one to the next

# Forty-One: the places in the animation (seconds) where she waits for the next shot, how long one takes, the last shot
const AIM := 0.50
const CYCLE := 0.25
const CLOSING := 0.80
const SLOW := 0.26                      # how fast the rest of the world moves
const FURY_TIME := 5.0                  # real seconds ...
const ROUNDS := 40                      # ... for so many shots
const QUICK := 0.085                    # real seconds between two shots, however fast the button is pressed
const HELD := 0.2                       # ... while it is held
const ALONE := 0.30                     # ... and if nobody presses anything
const VOLLEY := 0.06                    # Fury together with somebody (Duo): seconds between two shots ...
const VOLLEY_TIME := 1.9                # ... and for how long

const AMBER := Color(1.0, 0.66, 0.26)

var _row := Vector3.ZERO
var _chain: Array = []                  # Helmet to Helmet: who is still to come
var _chain_t := 0.0
var _chain_n := 0
var _chain_from := Vector3.ZERO
var _chain_hit := {}
var _fury := -1.0                       # real seconds since the shooting began, or -1
var _left := 0
var _gap := 0.0
var _cycle := 9.0
var _asked := false
var _closing := false
var _shot_who := {}                     # who has been shot in this Fury
var _paths: Array = []                  # the way of every shot of this Fury: they all light up once more at the end


# --- her rifle ------------------------------------------------------------------------------------------------------

static func notches() -> int:
	return mini(int(Campaign.deeds.get("notches", 0)), NOTCHES)


func worth(u: Unit) -> float:
	var k := 1.0 + PER_NOTCH * notches()
	if _fury >= 0.0:
		return k * (float(p.atk.musou.hits[0].again) if _shot_who.has(u.get_instance_id()) else 1.0)
	var d := p.flat_to(u.global_position).length()
	if d < SURE:
		return k * lerpf(NEAR.y, 1.0, clampf((d - NEAR.x) / (SURE - NEAR.x), 0.0, 1.0))
	return k * lerpf(1.0, FAR.y, clampf((d - SURE) / (FAR.x - SURE), 0.0, 1.0))


func streak(from: Vector3, to: Vector3, hit: Dictionary) -> void:
	var big: bool = hit.get("big", false)
	if _fury >= 0.0:
		_paths.append([from, to])
	Fx.shot_line(from, to, AMBER, 0.17 if big else 0.085, 0.7 if big else (0.8 if _fury >= 0.0 else 0.42))
	if big:
		Fx.flash_light(from, Color(1.0, 0.72, 0.36), 5.0, 9.0, 0.16)
		Game.shake(0.22)


## The empty cartridge out, the next one in.
func _bolt(after: float) -> void:
	var at := p.global_position + Vector3(0, 1.35, 0) + p.forward() * 0.25
	Sfx.later(after, "bolt_cycle", at, -3.0, randf_range(0.97, 1.05))
	Sfx.later(after + 0.55, "casing", p.global_position + Vector3(0, 0.1, 0), -6.0)
	p.get_tree().create_timer(after + 0.05, false).timeout.connect(func():
		if is_instance_valid(p):
			Fx.casing(p.global_position + Vector3(0, 1.38, 0) + p.forward() * 0.2, -Vector3.UP.cross(p.forward())))


## An officer, a duelist or a boss has fallen to her: one notch less.
func felled(u: Unit) -> void:
	var e := u as Enemy
	if e == null or not e.kind in [Enemy.Kind.OFFICER, Enemy.Kind.DUELIST, Enemy.Kind.BOSS] or Campaign.training:
		return
	if notches() >= NOTCHES:
		return
	Campaign.deed("notches")
	var n := NOTCHES - notches()
	Game.say("One notch less. %d to go." % n if n > 0 else "Not one notch left. It is her rifle now.", Game.COL_GOLD)


# --- her moves ------------------------------------------------------------------------------------------------------

func tick(delta: float) -> void:
	if not _chain.is_empty():
		_chain_t -= delta
		while _chain_t <= 0.0 and not _chain.is_empty():
			_chain_t += LINK
			_next_link()


func begin(n: String) -> void:
	match n:
		"charge2":
			_row = _longest_row(70.0)
		"atk5", "charge6":
			Fx.feathers(p.global_position + Vector3(0, 1.2, 0))
		"dodge":
			if randf() < 0.6:
				Fx.feathers(p.global_position + Vector3(0, 1.0, 0))
		"charge5":
			Fx.feathers(p.global_position + Vector3(0, 1.4, 0))
			Sfx.event("cloth", p.global_position + Vector3(0, 1.4, 0), 4.0, 0.8, true)
		"musou":
			_fury = -1.0
			_left = ROUNDS
			_gap = 0.0
			_cycle = 9.0
			_asked = false
			_closing = false
			_shot_who = {}
			_paths.clear()
			Fx.feathers(p.global_position + Vector3(0, 1.3, 0))
			Fx.feathers(p.global_position + Vector3(0, 1.0, 0))


static func _during(t: float, span: Vector2, soft := 0.07) -> float:
	return smoothstep(span.x, span.x + soft, t) * (1.0 - smoothstep(span.y - soft, span.y, t))


func control(n: String, t: float, delta: float) -> bool:
	match n:
		"atk5":
			p.extra_vel = -p.forward() * LEAP_SPEED * _during(t, LEAP)
			return true
		"charge2":
			if t < 0.56:
				if _locked():
					_row = p.flat_to(p.lock_target.global_position).normalized()
				elif p._wish.length() > 0.3 and t < 0.4 and p.forward().angle_to(p._wish) > 0.2:
					p.face(p._wish, 3.0, delta)
					_row = _longest_row(26.0)
				p.face(_row, 9.0, delta)
			return true
		"charge3":
			p.extra_vel = -p.forward() * HOP_SPEED * _during(t, HOP)
			return true
		"charge5":
			var k := _during(t, WINGS)
			if p._wish.length() > 0.2:
				p.face(p._wish, 1.8, delta)
			p.extra_vel = p.forward() * WINGS_SPEED * k
			p.invuln = t > WINGS.x and t < WINGS.y
			return true
		"charge6":
			if p._wish.length() > 0.2 and t < 0.9:
				p.extra_vel = p._wish * 4.0
			return true
		"musou":
			_fury_control(t, delta)
			return true
	return false


func special(n: String, i: int, hit: Dictionary) -> bool:
	match String(hit.special):
		"shot":
			hit["sound"] = "owl_shot_heavy" if hit.get("big", false) else "owl_shot"
			line_shot(n, hit)
			_bolt(0.1 if n == "atk6" and i == 0 else 0.17)
			return true
		"row":
			hit["sound"] = "owl_shot_heavy"
			p.face_now(_row if _row.length() > 0.5 else p.forward())
			var landed := shoot_at(n, hit, p._muzzle(), null)
			if landed >= 5:
				Game.say("%d with one bullet!" % landed, Game.COL_GOLD)
			_bolt(0.42)
			return true
		"wire":
			_string_up(hit)
			return true
		"mark":
			_mark(hit)
			return true
		"dive":
			_dive(n, i, hit)
			return true
		"chain":
			_start_chain(n, hit)
			return true
	return false


func ended(n: String) -> void:
	if n == "charge5":
		p.invuln = false
	if n == "musou":
		_fury = -1.0
		_left = 0
		if p.anim:
			p.anim.speed_scale = 1.0


func _locked() -> bool:
	return is_instance_valid(p.lock_target) and not p.lock_target.dead and p.flat_to(p.lock_target.global_position).length() < 34.0


## Through and Through goes through whoever is locked on, else along the row with the most soldiers in it.
func _longest_row(cone: float) -> Vector3:
	return p.flat_to(p.lock_target.global_position).normalized() if _locked() else best_row(32.0, 1.0, cone)


func _string_up(hit: Dictionary) -> void:
	var fwd := p.forward()
	var t := TripWire.string_up(p, p.global_position + fwd * 1.15, Vector3.UP.cross(fwd).normalized(),
			float(hit.damage) * p._power * p.atk_mult)
	if t == null:
		Game.say("No room for a tripwire here.", Game.COL_BAD)


## The one she marks: whoever is locked on, else the most dangerous one ahead, else anybody.
func _mark(hit: Dictionary) -> void:
	var best: Unit = null
	var most := -INF
	for u in Game.units_near(p.global_position, float(hit.range), Game.TEAM_REGIME):
		var e := u as Unit
		if e == null or e.dead or e.broken:
			continue
		var to := p.flat_to(e.global_position)
		var off := p.forward().angle_to(to) if to.length() > 0.5 else 0.0
		if e != p.lock_target and off > 1.3:
			continue
		var s := -to.length() * 0.12 - off * 1.5 + minf(e.max_hp / 400.0, 6.0)
		if e == p.lock_target:
			s += 100.0
		if e.get("named"):
			s += 4.0
		if not clear(p.global_position + Vector3(0, 1.4, 0), e.global_position + Vector3(0, 1.4, 0)) and e.ground_y < 1.0:
			s -= 12.0
		if s > most:
			most = s
			best = e
	Sfx.event("owl_call", p.global_position + Vector3(0, 1.7, 0), 0.0, 1.0, true)
	if best == null:
		return
	p.face_now(p.flat_to(best.global_position))
	OwlMark.put(best, p)
	Game.say("Marked: %s" % best.display_name if best.display_name != "" else "Marked!", Game.COL_GOLD)


## Silent Wings: a shot straight down at whoever is below and ahead of her, somebody else every time.
func _dive(n: String, i: int, hit: Dictionary) -> void:
	var ahead := p.global_position + p.forward() * 1.3
	var at := Vector3(ahead.x, 0.0, ahead.z) + Vector3(randf_range(-0.5, 0.5), 0, randf_range(-0.5, 0.5))
	var near := INF
	for u in Game.units_near(ahead, 3.6, Game.TEAM_REGIME):
		if u.dead or p._shot_at.has(u.get_instance_id()) or u.global_position.y > 1.5:
			continue
		var d: float = u.global_position.distance_to(ahead)
		if d < near and clear(p.global_position + Vector3(0, 1.8, 0), u.global_position + Vector3(0, 0.9, 0)):
			near = d
			at = u.global_position * Vector3(1, 0, 1)
	var chest := Vector3(0, 1.3, 0)
	var stop := wall(p.global_position + chest, at + chest)
	if stop != Vector3.INF:
		at = (stop - p.forward() * 0.35) * Vector3(1, 0, 1)
	for u in Game.units_near(at, float(hit.radius), Game.TEAM_REGIME):
		p._shot_at[u.get_instance_id()] = true
	var from := p._muzzle()
	Fx.muzzle_flash(from, (at - from).normalized())
	Fx.shot_line(from, at + Vector3(0, 0.05, 0), AMBER, 0.11, 0.5)
	Fx.shockwave(at, float(hit.radius), Color(1.0, 0.7, 0.35), 0.3, false)
	Sfx.event("owl_shot_heavy" if i == p.attack_hits.size() - 1 else "owl_shot", from, 0.0, 1.0 + 0.04 * i, true)
	var q := hit.duplicate()
	q.erase("special")
	q["center"] = at
	p.strike(n, q, false)
	if i < p.attack_hits.size() - 1:
		Sfx.later(0.07, "bolt_cycle", from, -6.0, 1.15)


# --- Helmet to Helmet -------------------------------------------------------------------------------------------------

func _start_chain(n: String, hit: Dictionary) -> void:
	var first := p._shot_target(p.forward(), float(hit.range), 0.75, false)
	var from := p._muzzle()
	if first and first.ground_y < 1.0 and not clear(p.global_position + Vector3(0, 1.3, 0),
			first.global_position + Vector3(0, 1.2, 0)):
		first = null
	Sfx.event("owl_shot_heavy", from, 0.0, 1.05, true)
	_bolt(0.35)
	if first == null:
		var end := from + p.forward() * float(hit.range)
		var w := wall(p.global_position + Vector3(0, 1.3, 0), end)
		Fx.muzzle_flash(from, p.forward())
		streak(from, end if w == Vector3.INF else w, {"big": true})
		return
	p.face_now(p.flat_to(first.global_position))
	Fx.muzzle_flash(from, p.forward())
	_chain = [first]
	var got := {first.get_instance_id(): true}
	var last := first
	while _chain.size() < int(hit.count):
		var next: Unit = null
		var near := INF
		for u in Game.units_near(last.global_position, float(hit.next), Game.TEAM_REGIME):
			if u.dead or got.has(u.get_instance_id()):
				continue
			var d: float = u.global_position.distance_to(last.global_position)
			if d < near and clear(last.global_position + Vector3(0, 1.6, 0), u.global_position + Vector3(0, 1.6, 0)):
				near = d
				next = u
		if next == null:
			break
		_chain.append(next)
		got[next.get_instance_id()] = true
		last = next
	_chain_from = from
	_chain_hit = hit.duplicate()
	_chain_hit["n"] = n
	_chain_hit["with"] = "shot"
	_chain_n = 0
	_chain_t = 0.0
	_next_link()


func _next_link() -> void:
	var u = _chain.pop_front()
	if not is_instance_valid(u) or u.dead:
		return
	var at: Vector3 = u.global_position + Vector3(0, 1.62, 0)
	Fx.shot_line(_chain_from, at, AMBER, 0.14 if _chain_n == 0 else 0.10, 0.75)
	Sfx.event("hit_armor", at, -1.0, 1.0 + 0.045 * _chain_n, true)
	var dir := (at - _chain_from) * Vector3(1, 0, 1)
	strike_all(String(_chain_hit.n), [u], _chain_hit, dir.normalized() if dir.length() > 0.2 else p.forward())
	_chain_from = at
	_chain_n += 1
	if _chain.is_empty() and _chain_n >= 6:
		Game.say("%d with one bullet!" % _chain_n, Game.COL_GOLD)


# --- Forty-One ----------------------------------------------------------------------------------------------------------

func _fury_control(t: float, delta: float) -> void:
	p.invuln = true
	if _closing:
		return
	var both := Duo.at_one()                   # side by side with somebody else: time runs on, and she shoots by herself
	var real := delta / maxf(Engine.time_scale, 0.02)
	if _fury < 0.0:
		if t < AIM:                            # she drops into place while time runs down
			if not both:
				Game.hold_slow(lerpf(1.0, SLOW, smoothstep(0.24, AIM, t)))
			return
		_fury = 0.0
		_gap = QUICK
		if p.cam and not both:
			p.cam.set_zoom(7.6, 70.0)
	_fury += real
	_gap += real
	_cycle += real
	if p.hands.tapped("attack") or p.hands.tapped("charge") or p.hands.tapped("musou"):
		_asked = true
	p.queued = ""
	if both:
		if _gap >= VOLLEY and _left > 0:
			_fury_shot()
	elif _left > 0 and (_asked and _gap >= QUICK or p.hands.held("attack") and _gap >= HELD or _gap >= ALONE):
		_fury_shot()
	if _left <= 0 and _gap > 0.16 or _fury > (VOLLEY_TIME if both else FURY_TIME):
		_close()
		return
	if not both:
		Game.hold_slow(SLOW)
	p.state_time = AIM + minf(_cycle * 1.6, CYCLE)       # her own time is not slow
	if p.anim:
		p.anim.speed_scale = 0.0
		p.anim.seek(p.state_time, true)


func _fury_shot() -> void:
	_asked = false
	_gap = 0.0
	_cycle = 0.0
	_left -= 1
	var hit: Dictionary = p.atk.musou.hits[0]
	var u := _next_one(float(hit.range))
	var dir := p.forward()
	if u:
		dir = p.flat_to(u.global_position).normalized()
	elif p._wish.length() > 0.3:
		dir = p._wish.normalized()
	else:
		dir = dir.rotated(Vector3.UP, -0.42)              # nobody left: she goes on turning
	p.face_now(dir)
	var from := p._muzzle()
	var q := hit.duplicate()
	q["sound"] = "owl_shot"
	shoot_at("musou", q, from, u)
	var gone := ROUNDS - _left
	if gone == 10 or gone == 20 or gone == 30:
		Game.say("%d ..." % gone, Game.COL_GOLD)


## The next one to be shot: where the stick points if it points anywhere, those not shot yet first, the locked-on one now and
## again, and otherwise the next one round the clock, so that she turns in one sweep.
func _next_one(far: float) -> Unit:
	var fwd := p.forward()
	var all: Array = []
	var lock: Unit = p.lock_target if is_instance_valid(p.lock_target) else null
	for u in Game.units_near(p.global_position, far, -1, p.team):
		if u.dead or u.broken or u.team == Game.TEAM_NEUTRAL:
			continue
		var to := p.flat_to(u.global_position)
		var turn := fposmod(-fwd.signed_angle_to(to, Vector3.UP), TAU) if to.length() > 0.3 else 0.0
		var s := turn + to.length() * 0.05
		if _shot_who.has(u.get_instance_id()):
			s += 40.0 - minf(u.max_hp / 500.0, 12.0)
		if p._wish.length() > 0.3 and p._wish.angle_to(to) > 0.95:
			s += 100.0
		if u == lock and (_left % 3 == 0 or not _shot_who.has(u.get_instance_id())):
			s -= 300.0
		all.append([s, u])
	all.sort_custom(func(a, b): return a[0] < b[0])
	var eye := p.global_position + Vector3(0, 1.35, 0)
	for e in all:
		if clear(eye, e[1].global_position + Vector3(0, 1.2, 0)) or e[1].ground_y > 1.0:
			return e[1]
	return null


## A shot of the Fury: who has been in its way counts as shot from now on, and its line will light up again at the end.
func shoot_at(n: String, hit: Dictionary, from: Vector3, aim: Unit) -> int:
	if _fury < 0.0 or n != "musou":
		return super.shoot_at(n, hit, from, aim)
	p._shot_at.clear()
	var landed := super.shoot_at(n, hit, from, aim)
	for id in p._shot_at:
		_shot_who[id] = true
	return landed


func _close() -> void:
	_closing = true
	_fury = -1.0
	if _left <= 0:
		p._power = 1.4                          # all forty: the last one is a heavier blow
		Game.say("Forty. And one.", Game.COL_GOLD)
	p.state_time = CLOSING
	if p.anim:
		p.anim.speed_scale = 1.0
		p.anim.seek(CLOSING, true)
	Sfx.event("bolt_cycle", p.global_position + Vector3(0, 1.3, 0), 2.0, 0.85, true)


## The forty-first: for a moment the ways of all the others light up again.
func finale() -> bool:
	var from := p._muzzle()
	var end := from + p.forward() * 34.0
	var w := wall(p.global_position + Vector3(0, 1.3, 0), end)
	if w != Vector3.INF:
		end = w
	for way in _paths:
		Fx.shot_line(way[0], way[1], AMBER, 0.13, 0.55)
	Fx.shot_line(from, end, Color(1.0, 0.8, 0.5), 0.3, 0.9)
	Fx.muzzle_flash(from, p.forward())
	Fx.shockwave(p.global_position, 10.0, Color(1.0, 0.62, 0.22), 0.5, false)
	Fx.flash_light(p.global_position + Vector3(0, 2.0, 0), Color(1.0, 0.7, 0.32), 8.0, 16.0, 0.5)
	Fx.feathers(p.global_position + Vector3(0, 1.4, 0))
	Sfx.event("owl_shot_heavy", from, 3.0, 0.9, true)
	_paths.clear()
	return true


func died() -> void:
	_chain.clear()


func badge() -> Dictionary:
	if p.state == Unit.State.ATTACK and p.attack_name == "musou":
		return {"icon": "eye", "text": "%d rounds" % (_left + 1), "fill": float(_left + 1) / (ROUNDS + 1), "on": true}
	if OwlMark.current() != null:
		return {"icon": "eye", "text": "Marked", "fill": OwlMark.remaining(), "on": true}
	var n := NOTCHES - notches()
	return {"icon": "eye", "text": "%d notches" % n if n != 1 else "1 notch", "fill": float(n) / NOTCHES, "on": false}
