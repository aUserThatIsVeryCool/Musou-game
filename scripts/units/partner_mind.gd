class_name PartnerMind
extends Hands
## The head of whichever of the two fighters is not in the player's hands (Duo). It has the same buttons as the player and
## presses them like somebody who knows their trade but leaves the stage to the hero: it stays near them, takes on whoever
## is around (rather the shooters and those behind the hero's back than the officer they are busy with), strikes in strings
## with a pause after each, raises the guard or rolls away when a blow comes, and keeps out of it when badly hurt. The Fury
## it never touches: that is let loose by the player, or by both together.

const CLOSE := 3.0               # metres from the hero at which they are content ...
const LOOSE := 5.2               # ... and from where on they come closer again
const FIGHT := 11.5              # they go for whoever is this near to the hero
const CATCH_UP := 16.0           # farther from them than this they only think of catching up
const LOST := 30.0               # and from here on they turn up near them as soon as nobody can see it
const ASLEEP := 6.0              # soldiers who have not noticed anybody yet are left alone unless they are this near
const SEES := Vector2(0.05, 0.36)        # seconds before a blow lands in which they can answer it
const ANSWERS := 0.6             # the share of the blows that they do answer
const BREATH := Vector2(1.0, 2.2)        # seconds between two strings ...
const THEIRS := Vector2(1.8, 3.4)        # ... and against an officer or a boss the hero is busy with: he is left to them, mostly
const BUSY_R := 6.0              # (they are busy with somebody of rank who is this near to them)
const SHY := Vector2(0.28, 0.5)  # below this share of their health they keep out of it, until they have this much again
const REACH := 2.5               # how near they go before they strike ...
const REACHES := {"radek": 4.3, "runa": 11.0}
const TOO_NEAR := {"runa": 4.5}  # ... and who would rather have some room

var sight := FIGHT
var answers := ANSWERS
var foe: Unit
var _tap := ""
var _held := {}                  # button -> seconds it stays down
var _way := Vector3.ZERO
var _look := 0.0
var _eyes := 0.0
var _breath := 0.0
var _blows := 0                  # light blows of this string still to come ...
var _charge := false             # ... and a charge at the end of it
var _striking := false
var _judged := {}                # blows they have seen coming: attacker -> battle time
var _side := 1.0
var _there := true               # has got to their place beside the hero
var _shy := false
var _away := 0.0                 # how long they have been too far off
var _quiet := 0.0                # seconds since they last struck
var _circle := 1.0


## Starts with an empty head.
func fresh() -> void:
	foe = null
	_tap = ""
	_held.clear()
	_way = Vector3.ZERO
	_look = 0.0
	_breath = 0.4
	_blows = 0
	_charge = false
	_striking = false
	_judged.clear()
	_away = 0.0
	_quiet = 0.0


func tapped(action: String) -> bool:
	return _tap == action


func held(action: String) -> bool:
	return _held.has(action)


func way() -> Vector3:
	return _way


## The hero is hiding (the Nobody among his own): so does whoever is with them, as long as they do nothing.
func lying_low() -> bool:
	var h := Game.player as Player
	return h != null and is_instance_valid(h) and h != p and h.kit.hidden() and _quiet > 1.5


## The one they fight beside. Override (the tests have a head that leads itself).
func _leader() -> Player:
	var h := Game.player as Player
	return h if h != null and is_instance_valid(h) and h != p else null


func think(delta: float) -> void:
	_tap = ""
	_way = Vector3.ZERO
	for b in _held.keys():
		_held[b] -= delta
		if _held[b] <= 0.0:
			_held.erase(b)
	_look -= delta
	_eyes -= delta
	_breath -= delta
	_quiet += delta
	var hero := _leader()
	if hero == null:
		return
	if Duo.at_one():
		_side_by_side(hero)
		return
	if is_instance_valid(Game.battle) and Game.battle.ended:
		return                                # won: there is nothing more to do
	match p.state:
		Unit.State.HIT:
			if p.state_time > 0.3 and randf() < delta * 5.0:
				_roll(-p.forward())
			return
		Unit.State.DOWN:
			if p.state_time > 0.7:
				_tap = "dodge"
			return
		Unit.State.AIR, Unit.State.GETUP:
			return
	if _eyes <= 0.0:
		_eyes = 0.08
		if _watch_out():
			return
	if p.state == Unit.State.GUARD:
		if p._counter_t > 0.0 and randf() < delta * 6.0:
			_tap = "attack"                   # a blow stopped: back at them
			_held.clear()
		elif foe != null and is_instance_valid(foe):
			_way = _round(foe) * 0.6
		return
	if p.state == Unit.State.ATTACK:
		_go_on(delta)
		return
	if _striking:                             # that string is over
		_striking = false
		_blows = 0
		_charge = false
		var his := foe != null and is_instance_valid(foe) and foe.named and hero.flat_to(foe.global_position).length() < BUSY_R
		_breath = randf_range(THEIRS.x, THEIRS.y) if his else randf_range(BREATH.x, BREATH.y)
	if _look <= 0.0:
		_look = randf_range(0.2, 0.32)
		_shy = p.hp < p.max_hp * (SHY.y if _shy else SHY.x)
		foe = _choose(hero)
		p.lock_target = foe
	_pace(hero)
	if _stand_back(delta):
		return
	if foe != null and is_instance_valid(foe) and not foe.dead and not foe.broken:
		_fight(delta)
	else:
		_beside(hero, delta)


# --- whom to fight ------------------------------------------------------------------------------------------------

func _choose(hero: Player) -> Unit:
	var c := hero.global_position
	var me := p.global_position
	if p.flat_to(c).length() > CATCH_UP or _shy and p.calm_t > 1.0:
		return null
	var hiding := hero.unseen()
	var mine: Unit = hero.lock_target if is_instance_valid(hero.lock_target) else null
	var far := float(REACHES.get(p.char_id, REACH)) > 6.0
	var best: Unit = null
	var best_s := INF
	for u in Game.units_near(c, sight, Game.TEAM_REGIME):
		if u.dead or u.broken or u is TrainingDummy or u.ground_y > 1.0 and not far:
			continue
		var e := u as Enemy
		var after_me: bool = u.get("target") == p
		var off := hero.flat_to(u.global_position)
		if e != null and (e.passive > 0 or not e.aggro and off.length() > ASLEEP):
			continue
		if (hiding or _shy) and not after_me:
			continue
		var s := me.distance_to(u.global_position) + off.length() * 0.35
		if after_me:
			s -= 2.5
		if hero.forward().dot(off) < 0.0:                # behind the hero's back
			s -= 1.5
		if e != null and e.kind in [Enemy.Kind.RIFLE, Enemy.Kind.GRENADIER, Enemy.Kind.FLAMER, Enemy.Kind.SNIPER]:
			s -= 3.0
		if u == mine or u.named and off.length() < BUSY_R:
			s += 9.0
		if u.state == Unit.State.DOWN or u.state == Unit.State.AIR:
			s += 2.0
		if u == foe:
			s -= 1.5
		if s < best_s and Duo._clear(me, u.global_position):
			best_s = s
			best = u
	return best


## There is something going on that is none of their business: a duel (they watch it from the edge of the ring), or
## somebody beaten who waits for the hero's last blow.
func _stand_back(delta: float) -> bool:
	var d := Duel.current
	if d != null and is_instance_valid(d) and not d.done and not d.is_brawl():
		foe = null
		p.lock_target = null
		var c := d.global_position
		var out := p.global_position - c
		out.y = 0.0
		out = out.normalized() if out.length() > 0.3 else Vector3.RIGHT
		var spot := c + out * (d.ring_r + 0.6)
		if p.flat_to(spot).length() > 0.7:
			_go(spot, 1.0, delta)
		else:
			p.face(p.flat_to(c), 6.0, delta)
		return true
	var f := Finisher.current()
	if f != null:
		for w in f.waiting:
			var u = w.unit
			if is_instance_valid(u) and p.flat_to(u.global_position).length() < Finisher.AWE_RADIUS:
				foe = null
				p.lock_target = null
				var to := p.flat_to(u.global_position)
				if to.length() < Unit.AWE_DIST + u.radius:
					p.step_off(-to.normalized() * 0.5, delta)
					_way = p.move_dir
				else:
					p.face(to, 6.0, delta)
				return true
	return false


# --- fighting ---------------------------------------------------------------------------------------------------------

func _fight(delta: float) -> void:
	var to := p.flat_to(foe.global_position)
	var d := to.length() - foe.radius
	var reach := float(REACHES.get(p.char_id, REACH))
	if d > reach:
		_go(foe.global_position, 1.0, delta)
		return
	if _breath > 0.0:
		var room := float(TOO_NEAR.get(p.char_id, 0.0))
		if d < room:
			p.step_off(-to.normalized() * 0.8, delta)     # she needs some distance for her rifle
			_way = p.move_dir
		elif _breath > 0.25 and d < 6.0:
			_held["guard"] = _breath                      # on their guard, and round him
			_way = to.normalized()
		return
	# some light blows, and mostly a charge after them: against a raised shield nothing else helps
	var most := p.combo_list.size()
	var shield := foe is Enemy and (foe as Enemy).kind == Enemy.Kind.SHIELD and foe.armored
	_blows = randi_range(1, 2 if shield else most)
	_charge = shield or randf() < 0.7
	if _charge:
		_blows = clampi(_blows, 1, p.charge_for.size() - 1)
	_striking = true
	_quiet = 0.0
	_way = to.normalized()
	_tap = "attack"
	_blows -= 1
	_circle = 1.0 if randf() < 0.5 else -1.0


## In the middle of a string: the next blow is on its way before this one is over.
func _go_on(_delta: float) -> void:
	_quiet = 0.0
	if foe != null and is_instance_valid(foe) and not foe.dead:
		_way = p.flat_to(foe.global_position).normalized() * 0.6
	if not _striking or p.queued != "" or not p.attack_name in p.combo_list:
		return
	if _blows > 0:
		_blows -= 1
		_tap = "attack"
	elif _charge:
		_charge = false
		_tap = "charge"


## Sideways round somebody.
func _round(u: Unit) -> Vector3:
	return p.flat_to(u.global_position).normalized().cross(Vector3.UP) * _circle


## A blow is coming: the guard goes up, or, where no guard helps, they roll out of its way. Not every time.
func _watch_out() -> bool:
	for u in Game.units_near(p.global_position, 8.0, Game.TEAM_REGIME):
		var e := u as Enemy
		if e == null or e.dead or e.state != Unit.State.ATTACK or e._hit_i >= e.attack_hits.size():
			continue
		var left := (float(e.attack_hits[e._hit_i]) - e.attack_t()) / maxf(e.attack_speed, 0.1)
		if left < SEES.x or left > SEES.y:
			continue
		var to := p.flat_to(e.global_position)
		var big := e.kind == Enemy.Kind.BOSS
		if to.length() > (7.5 if big else 3.9) or e.target != p and e.forward().dot(-to.normalized()) < 0.6:
			continue
		if e.kind in [Enemy.Kind.RIFLE, Enemy.Kind.SNIPER, Enemy.Kind.GRENADIER]:
			continue
		var id := e.get_instance_id()
		if Game.battle_time - float(_judged.get(id, -9.0)) < 0.7:
			continue
		_judged[id] = Game.battle_time
		if randf() > answers:
			continue
		if p.state == Unit.State.ATTACK and (p.super_armor or p.attack_name == "dodge"):
			return false
		if e.unblockable or big or e.kind == Enemy.Kind.FLAMER:
			_roll(-to if to.length() < 2.5 and not big else to.cross(Vector3.UP) * _circle)
		elif p.state != Unit.State.ATTACK:
			_held["guard"] = randf_range(0.5, 0.8)
			_way = to.normalized()
		else:
			continue
		return true
	return false


func _roll(dir: Vector3) -> void:
	_way = dir.normalized()
	_tap = "dodge"
	_held.clear()


# --- beside the hero ----------------------------------------------------------------------------------------------------

## They keep up with whoever they follow, and run when they have fallen behind.
func _pace(hero: Player) -> void:
	var own := float(p._sheet.speed)
	var d := p.flat_to(hero.global_position).length()
	p.move_speed = maxf(own, float(hero._sheet.speed)) * 1.18 if d > 7.0 else maxf(own, float(hero._sheet.speed))


func _go(goal: Vector3, pace: float, delta: float) -> void:
	p.nav_move(goal, pace, delta)
	_way = p.move_dir.limit_length(1.0)


func _beside(hero: Player, delta: float) -> void:
	var to := p.flat_to(hero.global_position)
	var d := to.length()
	_away = _away + delta if d > LOST or d > 12.0 and p._wedged > 0.3 else 0.0
	if _away > 1.0 and _turn_up(hero, d > LOST * 1.8):
		_away = 0.0
		return
	var v := Vector3(hero.velocity.x, 0.0, hero.velocity.z)
	var goal: Vector3
	# their places go by the camera: to the hero's left or right in the picture and a little beyond them, never before them
	var right := hero.cam.flat_right() if hero.cam else Vector3.UP.cross(hero.forward())
	var beyond := hero.cam.flat_forward() if hero.cam else hero.forward()
	if v.length() > 1.5:                      # on the way
		var fwd := v.normalized()
		var across := fwd.dot(right)
		if absf(across) > 0.6:                # across the picture: behind the hero's back
			_side = -signf(across)
		elif _there:                          # (they set off on the side where they are)
			_side = -1.0 if to.dot(right) > 0.0 else 1.0
		goal = _place(hero, right, beyond * 0.6, 2.1) + v * 0.2
		_there = false
		var gap := p.flat_to(goal).length()
		if gap > 0.5:
			_go(goal, clampf(gap / 2.2, 0.35, 1.0), delta)
			_way = _way.lerp(fwd * minf(1.0, v.length() / p.move_speed), clampf(1.2 - gap * 0.4, 0.0, 0.85))
		else:
			_way = fwd * minf(1.0, v.length() / p.move_speed)
		return
	if _there and d < LOOSE and not _in_the_way(hero):
		if d < 0.9:                           # not in the hero's shoes
			p.step_off(-to.normalized() * 0.4 if d > 0.05 else Vector3.RIGHT * 0.4, delta)
			_way = p.move_dir
			return
		p.face(hero.forward(), 2.5, delta)    # they look the same way
		return
	goal = _place(hero, right, beyond * 0.5, CLOSE * 0.85)
	var left := p.flat_to(goal).length()
	_there = left < 0.7
	if not _there:
		_go(goal, clampf(left / 2.5, 0.33, 1.0) if d < 9.0 else 1.0, delta)


## A place to one side of the hero, on the side where there is room; if there is none, as near to them as it takes.
func _place(hero: Player, side: Vector3, more: Vector3, far: float) -> Vector3:
	var c := hero.global_position
	for k in [far, far * 0.6]:
		for s in [_side, -_side]:
			var at: Vector3 = c + side * s * k + more
			if Duo._open(at) and Duo._clear(c, at):
				_side = s
				return at
	return c + more


## Between the camera and the hero nobody stands.
func _in_the_way(hero: Player) -> bool:
	if hero.cam == null:
		return false
	var eye := hero.cam.cam.global_position
	var line := hero.global_position - eye
	line.y = 0.0
	var off := p.global_position - eye
	off.y = 0.0
	var k := off.dot(line) / maxf(line.length_squared(), 0.01)
	return k > 0.0 and k < 0.97 and (off - line * k).length() < 0.95


## Left far behind (a gate that has shut, a film in another place): they come round some corner near the hero, where the
## player isn't looking. `anyway`: even if they are.
func _turn_up(hero: Player, anyway: bool) -> bool:
	var c := hero.global_position
	var cam := hero.get_viewport().get_camera_3d()
	var back := -hero.cam.flat_forward() if hero.cam else -hero.forward()
	for i in 14:
		var spot := c + back.rotated(Vector3.UP, randf_range(-1.2, 1.2)) * randf_range(6.5, 10.0)
		if not Duo._open(spot) or not Duo._clear(c, spot) or Game.nearest_unit(spot, 3.0, Game.TEAM_REGIME) != null:
			continue
		if not anyway and cam != null and cam.is_position_in_frustum(spot + Vector3(0, 1.0, 0)):
			continue
		Duo.current.put(p, spot)
		return true
	return false


## While both Furies run they stay together: towards whoever is near, but never far from the hero.
func _side_by_side(hero: Player) -> void:
	var back := p.flat_to(hero.global_position)
	if back.length() > 5.5:
		_way = back.normalized()
		return
	var u := Game.nearest_unit(p.global_position, 8.0, Game.TEAM_REGIME) as Unit
	if u != null:
		_way = p.flat_to(u.global_position).normalized()
