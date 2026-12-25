class_name PartnerMind
extends Hands
## The head of whichever of the two fighters is not in the player's hands (Duo). It has the same buttons as the player and
## presses them like somebody who knows their trade.
##
## What to do it decides for itself. About once a second it weighs what there is (_ponder) and takes on an errand:
##   RESCUE  the hero is in a bad way: to their side, and whoever is on them first
##   MEND    badly hurt themselves: to the nearest ration, or out of the crowd until it is better
##   HOLD    a strongpoint of ours is being taken back while the hero is elsewhere: there, and drive them off
##   JOB     something the stage has to be done (BattleBase.errands: a charge to defuse, a post to hold ...)
##   HUNT    somebody who makes trouble from a distance (machine gunner, grenadier, riflemen, flamer), or an officer
##   STORM   the hero is storming a strongpoint: into it from another side
##   SCOUT   nothing is going on: ahead and to the side of where the hero is going, or a look round the place
##   BESIDE  a fight next to the hero, or nothing better to do
## Everybody weighs it their own way (TEMPER). They come back when called by the hero's plight, by a boss, or when the hero
## has gone far away. With Settings.partner_free off they stay at the hero's side as they used to.
##
## In a fight they strike in strings with a pause after each, raise the guard or roll away when a blow comes, and leave the
## officer the hero is busy with to them. The Fury it never touches: that is let loose by the player, or by both together.

enum { BESIDE, RESCUE, MEND, HUNT, STORM, HOLD, JOB, SCOUT }

const CLOSE := 3.0               # metres from the hero at which they are content ...
const LOOSE := 5.2               # ... and from where on they come closer again (on a short leash)
const FIGHT := 11.5              # they go for whoever is this near to the hero (on a short leash)
const CATCH_UP := 16.0           # farther from them than this they only think of catching up
const LOST := 30.0               # and from here on they turn up near them as soon as nobody can see it
const FREE_FIGHT := 15.0         # the same for somebody who thinks for themselves
const FREE_CATCH_UP := 24.0
const FREE_LOST := 62.0
const HUNT_R := 42.0             # how far from the hero they go after somebody ...
const HOLD_R := 120.0            # ... and how far for a strongpoint of ours
const STORM_R := 46.0            # the hero is storming a strongpoint this near to them
const STAY := 9.0                # an errand they are on weighs this much more: they see it through
## What each of them is drawn to: added to the weight of an errand ("officer": of an officer or a duelist to hunt).
const TEMPER := {
	"mara": {STORM: 8.0, "officer": 8.0}, "tomas": {HOLD: 12.0, STORM: 5.0, HUNT: -6.0},
	"vesna": {HUNT: 11.0, JOB: 6.0, HOLD: -5.0}, "ivo": {"officer": 14.0, HUNT: 4.0},
	"august": {RESCUE: 10.0, HOLD: 6.0, JOB: 4.0}, "halina": {RESCUE: 8.0, HOLD: 12.0, HUNT: -5.0},
	"nobody": {HUNT: 9.0, "officer": 6.0}, "radek": {HUNT: 6.0, STORM: 6.0}, "runa": {HUNT: 12.0, HOLD: 3.0}}
## What they call out as they set off (now and then, when the hero is near enough to hear it).
const CALLS := {
	RESCUE: ["Hold on! I'm coming!", "Get off them!", "I'm with you!"],
	MEND: ["I need a moment!", "Just catching my breath..."],
	HOLD: ["They want it back? Over my dead body!", "I'll hold that one!", "I'm off to help them!"],
	JOB: ["Leave that one to me!", "I'll see to it!"],
	STORM: ["I'll take them from the side!", "You here, me there!", "Round the back!"],
	SCOUT: ["I'll have a look ahead.", "Quiet here..."],
	"gun": ["The machine gun is mine!", "I'll get round that gun!"],
	"shooter": ["I'll see to the shooters!", "Those rifles are getting on my nerves!"],
	"officer": ["That officer is mine!", "I want the one with the whistle!"]}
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

var free := true                 # thinks for themselves (Settings.partner_free, see _leash)
var errand := BESIDE
var spot := Vector3.ZERO         # where it takes them
var span := 10.0                 # how far round that place they fight
var quarry: Unit                 # HUNT: whom they are after
var post: Outpost                # HOLD, STORM: which strongpoint
var about := ""                  # what they are up to, in a few words (HudPartner)
var about_t := 0.0               # how long it has been that
var _ponder_t := 0.6
var _call_t := 0.0
var _side_way := 1.0             # from which side they go round somebody
var _look_t := 0.0               # SCOUT: how long they stay to look about
var _plight := 0.0               # how long the hero's trouble keeps them coming
var _tired := {}                 # errand -> how much they have had of it lately (taken off its weight)
var _stands := false             # JOB: it takes standing there (a charge)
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
	errand = BESIDE
	quarry = null
	post = null
	about = ""
	about_t = 0.0
	_ponder_t = 0.6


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
	about_t += delta
	_call_t -= delta
	_plight -= delta
	for k in [BESIDE, HUNT, STORM]:           # nobody wants to do the same thing all the time
		_tired[k] = clampf(float(_tired.get(k, 0.0)) + delta * (1.1 if k == errand else -1.4), 0.0, 24.0)
	_ponder_t -= delta
	if _ponder_t <= 0.0:
		_ponder_t = randf_range(0.7, 1.1)
		_ponder(hero)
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
	elif errand == BESIDE or errand == MEND and not free:
		_beside(hero, delta)
	else:
		_on_the_way(hero, delta)


# --- what to do -----------------------------------------------------------------------------------------------------------

## Weighs what there is to be done and takes on what matters most. What they are on already weighs a little more, so that
## they see it through.
func _ponder(hero: Player) -> void:
	free = _leash()
	var best := BESIDE
	# the thicker the crowd round the hero, the more they belong there
	var crowd := 0
	for u in Game.units_near(hero.global_position, 8.0, Game.TEAM_REGIME):
		if not u.dead and u.get("target") == hero:
			crowd += 1
	var best_w := 20.0 + minf(crowd, 10) * 2.6 + (STAY * 0.5 if errand == BESIDE else 0.0) - float(_tired.get(BESIDE, 0.0)) * 0.5
	if _boss_fight(hero) != null:
		best_w += 14.0
	var what := {}                            # the errand's place, span, quarry, post and words
	var share := p.hp / p.max_hp
	var temper: Dictionary = TEMPER.get(p.char_id, {})
	if share < SHY.x or errand == MEND and share < SHY.y:
		best = MEND
		best_w = 88.0
		what = {"at": _ration(hero), "span": 4.0, "about": "catches breath"}
	if in_trouble(hero):
		_plight = 5.0                         # (they don't turn round again on the way there)
	if _plight > 0.0 and p.flat_to(hero.global_position).length() > 5.0:
		var w := (96.0 if share > SHY.x else 60.0) + float(temper.get(RESCUE, 0.0))
		if w > best_w:
			best = RESCUE
			best_w = w
			what = {"at": hero.global_position, "span": 8.0, "about": "is coming to help you"}
	if free:
		for c in [_to_hold(hero), _job(hero), _to_hunt(hero), _to_storm(hero), _to_scout(hero)]:
			if c.is_empty():
				continue
			var w := float(c.w) + float(temper.get(c.what, 0.0)) + (STAY if c.what == errand else 0.0) - float(_tired.get(c.what, 0.0))
			if w > best_w:
				best = c.what
				best_w = w
				what = c
	var fresh_one: bool = best != errand or what.get("quarry") != quarry or what.get("post") != post
	errand = best
	quarry = what.get("quarry")
	post = what.get("post")
	span = float(what.get("span", 10.0))
	_stands = bool(what.get("stand", false))
	if what.has("at"):
		spot = what.at
	if fresh_one:
		about = String(what.get("about", ""))
		about_t = 0.0
		_look_t = 0.0
		_side_way = 1.0 if randf() < 0.5 else -1.0
		var words = what.get("call", errand)
		if CALLS.has(words) and (best != SCOUT or randf() < 0.15):
			_call_out((CALLS[words] as Array).pick_random())


## May they go their own ways? Not on a short leash, and not in a fight with a boss: there they are needed.
func _leash() -> bool:
	return Settings.partner_free


## The boss the hero is fighting, or null.
func _boss_fight(hero: Player) -> Unit:
	var b = Game.battle.get("boss") if is_instance_valid(Game.battle) else null
	if b != null and is_instance_valid(b) and b is Unit and not b.dead and b.get("aggro") == true \
			and hero.flat_to(b.global_position).length() < 40.0:
		return b
	return null


## Badly hurt with somebody on them, or on the ground in the middle of a crowd.
static func in_trouble(h: Player) -> bool:
	if h.dead or h.fallen:
		return false
	var share := h.hp / h.max_hp
	var down := h.state in [Unit.State.DOWN, Unit.State.GETUP]
	if share > 0.45 and not down:
		return false
	var n := 0
	for u in Game.units_near(h.global_position, 7.0, Game.TEAM_REGIME):
		if not u.dead and u.get("target") == h:
			n += 1
	return n >= (1 if share < 0.3 else 4)


## The nearest ration that is not in the middle of a crowd; or away from whoever is near, towards the hero.
func _ration(hero: Player) -> Vector3:
	var best := Vector3.INF
	var best_d := 32.0
	for k in Pickup.lying:
		if is_instance_valid(k) and k.kind == "ration" and k.free_to_take():
			var d := p.flat_to(k.global_position).length()
			if d < best_d and Game.units_near(k.global_position, 5.0, Game.TEAM_REGIME).size() < 4:
				best_d = d
				best = k.global_position
	return best if best != Vector3.INF else hero.global_position


## A strongpoint of ours under attack, with nobody there who could turn it.
func _to_hold(hero: Player) -> Dictionary:
	var all = Game.battle.get("outposts") if is_instance_valid(Game.battle) else null
	if all == null or _boss_fight(hero) != null:
		return {}
	var best := {}
	for o: Outpost in all:
		if o.team != Game.TEAM_REBEL or not (o.contested or o.alert and o.attackers + o._foe_count(Outpost.ALERT_RADIUS, 4) >= 3):
			continue
		var d := p.flat_to(o.global_position).length()
		var his := hero.flat_to(o.global_position).length()
		if d > HOLD_R or his < 24.0:
			continue                          # (where the hero is they fight beside them)
		var w := 62.0 + (100.0 - o.control) * 0.25 - d * 0.22
		if best.is_empty() or w > float(best.w):
			best = {"what": HOLD, "w": w, "at": o.global_position, "span": Outpost.CONTEST_RADIUS + 3.0, "post": o,
				"about": "holds %s" % o.title}
	return best


## Something the stage has to be done.
func _job(hero: Player) -> Dictionary:
	if not is_instance_valid(Game.battle) or not Game.battle.has_method("errands"):
		return {}
	var best := {}
	var all: Array = Game.battle.errands(p, hero)
	for v in Ally.vips:                       # Ilya or Dana hard pressed while the hero is elsewhere
		if is_instance_valid(v) and not v.dead and hero.flat_to(v.global_position).length() > 20.0 \
				and Game.units_near(v.global_position, 9.0, Game.TEAM_REGIME).size() >= 3:
			all.append({"at": v.global_position, "w": 72.0, "span": 10.0, "about": "stands by %s" % (v.display_name if v.display_name != "" else "our people")})
	for j: Dictionary in all:
		var d := p.flat_to(j.at).length()
		var w := float(j.get("w", 55.0)) - d * 0.25
		if hero.flat_to(j.at).length() < float(j.get("apart", 9.0)):
			w -= 25.0                         # the hero is seeing to that one
		if best.is_empty() or w > float(best.w):
			best = {"what": JOB, "w": w, "at": j.at, "span": float(j.get("span", 8.0)), "about": String(j.get("about", "")),
				"stand": j.get("stand", false)}
	return best


## Somebody who makes trouble from a distance, or an officer nobody is dealing with.
func _to_hunt(hero: Player) -> Dictionary:
	var best := {}
	var c := hero.global_position
	var mine: Unit = hero.lock_target if is_instance_valid(hero.lock_target) else null
	var temper: Dictionary = TEMPER.get(p.char_id, {})
	var boss := _boss_fight(hero)
	for u in Game.units_near(c, HUNT_R if boss == null else 20.0, Game.TEAM_REGIME):
		var e := u as Enemy
		if e == null or e.dead or e.broken or e.passive > 0 or e == mine or not e.aggro:
			continue
		var w := 0.0
		var words: Variant = "shooter"
		var name := ""
		match e.kind:
			Enemy.Kind.GUNNER:
				w = 72.0
				words = "gun"
				name = "goes for the machine gun"
			Enemy.Kind.GRENADIER:
				w = 54.0
				name = "goes for a grenadier"
			Enemy.Kind.FLAMER:
				w = 46.0
				name = "goes for a flamethrower"
			Enemy.Kind.RIFLE:
				w = 43.0
				name = "goes for the riflemen"
			Enemy.Kind.SNIPER:
				# (as long as the Owl has not been won over, the snipers are left to the player: they count)
				if Fighters.locked("runa") or e.ground_y > 1.0 and float(REACHES.get(p.char_id, REACH)) < 6.0:
					continue
				w = 64.0
				name = "goes for a sniper"
			Enemy.Kind.OFFICER, Enemy.Kind.DUELIST, Enemy.Kind.MOUNTED:
				if e.duel != null:
					continue
				w = 42.0 + float(temper.get("officer", 0.0))
				words = "officer"
				name = "takes on %s" % (e.display_name if e.display_name != "" else ("an officer" if e.kind == Enemy.Kind.OFFICER else "a rider"))
			_:
				continue
		var off := hero.flat_to(e.global_position).length()
		if off < BUSY_R and e.named:
			continue                          # that one is the hero's
		if e.kind in [Enemy.Kind.OFFICER, Enemy.Kind.DUELIST, Enemy.Kind.MOUNTED] and off < 9.0:
			w -= 14.0
		w -= p.flat_to(e.global_position).length() * 0.45
		w -= maxf(0.0, Game.units_near(e.global_position, 6.0, Game.TEAM_REGIME).size() - 7.0) * 1.6     # not into the thick of it
		if e == quarry:
			w += 6.0
		if w > 20.0 and (best.is_empty() or w > float(best.w)):
			best = {"what": HUNT, "w": w, "at": e.global_position, "span": 6.0, "quarry": e, "about": name, "call": words}
	return best


## The hero is storming a strongpoint: into it from another side. Its commander is theirs, if the hero is busy elsewhere.
func _to_storm(hero: Player) -> Dictionary:
	var all = Game.battle.get("outposts") if is_instance_valid(Game.battle) else null
	if all == null:
		return {}
	var o := post if errand == STORM and post != null and is_instance_valid(post) else null
	if o == null:
		var best_d := STORM_R
		for q: Outpost in all:
			var d := hero.flat_to(q.global_position).length()
			if q.team == Game.TEAM_REGIME and d < best_d and not q.garrison.is_empty():
				best_d = d
				o = q
	if o == null or o.team != Game.TEAM_REGIME or hero.flat_to(o.global_position).length() > STORM_R + 8.0:
		return {}
	if hero.flat_to(o.global_position).length() > 22.0 and hero.calm_t > 5.0:
		return {}                             # the hero is only passing by: no fight is started for them
	var out := {"what": STORM, "w": 40.0, "post": o, "span": 11.0, "about": "storms %s from the side" % o.title}
	if o == post and errand == STORM and spot != Vector3.ZERO and p.flat_to(spot).length() > 3.0 and randf() < 0.8:
		out.at = spot                         # still the way in they have chosen
		return out
	var away := o.global_position - hero.global_position
	away.y = 0.0
	away = away.normalized() if away.length() > 0.5 else hero.forward()
	for turn in [0.9, -0.9, 0.3, -0.3, 1.6, -1.6]:
		var at: Vector3 = o.global_position + away.rotated(Vector3.UP, turn * _side_way) * 7.5
		if Duo._open(at):
			out.at = at
			return out
	out.at = o.global_position
	return out


## Nothing is going on: a look ahead and to the side of where the hero is going, or round the place where they stand.
func _to_scout(hero: Player) -> Dictionary:
	if hero.calm_t < 2.5 or p.calm_t < 2.0:
		return {}
	var out := {"what": SCOUT, "w": 24.0, "span": 8.0, "about": ""}
	var v := Vector3(hero.velocity.x, 0.0, hero.velocity.z)
	var c := hero.global_position
	if v.length() > 2.0:
		var fwd := v.normalized()
		var right := Vector3.UP.cross(fwd)
		var side := signf(p.flat_to(c).dot(right)) * -1.0
		if side == 0.0:
			side = _side_way
		for k in [[13.0, 5.5], [9.0, 7.0], [11.0, 0.0], [6.0, 4.0]]:
			for s in [side, -side]:
				var at: Vector3 = c + fwd * k[0] + right * s * k[1]
				if Duo._open(at) and Duo._clear(c + fwd * 2.0, at):
					out.at = at
					return out
		return {}
	if errand == SCOUT and (p.flat_to(spot).length() > 1.2 or _look_t < 2.6) and hero.flat_to(spot).length() < 17.0:
		out.at = spot
		return out
	for i in 8:
		var at := c + Vector3.FORWARD.rotated(Vector3.UP, randf() * TAU) * randf_range(5.0, 13.0)
		if Duo._open(at) and Duo._clear(c, at):
			out.at = at
			return out
	return {}


## On an errand, and nobody to fight right now: there.
func _on_the_way(hero: Player, delta: float) -> void:
	var d := p.flat_to(hero.global_position).length()
	_away = _away + delta if d > FREE_LOST and errand in [SCOUT, STORM, HUNT, MEND] else 0.0
	if _away > 1.5 and _turn_up(hero, d > FREE_LOST * 1.5):
		_away = 0.0
		errand = BESIDE
		return
	var to := p.flat_to(spot)
	match errand:
		RESCUE:
			_go(hero.global_position, 1.0, delta)
		HUNT:
			_go(spot, 1.0, delta)
		SCOUT:
			if to.length() > 1.0:
				_go(spot, 1.0 if Vector2(hero.velocity.x, hero.velocity.z).length() > 2.0 or d > 16.0 else 0.42, delta)
			else:                             # they stop and look about
				_look_t += delta
				p.face(Vector3.FORWARD.rotated(Vector3.UP, p.get_instance_id() % 7 + floorf(_look_t / 1.3) * 2.1), 2.2, delta)
		MEND:
			if to.length() > (0.6 if spot != hero.global_position else 4.5):
				_go(spot, 1.0, delta)
		_:                                    # HOLD, STORM, JOB: into the middle of it, and round it
			if to.length() > (1.4 if errand == JOB else 3.5):
				_go(spot, 1.0, delta)
			else:
				p.face(-p.flat_to(hero.global_position) if errand == HOLD else p.flat_to(spot), 2.0, delta)


## A few words over their head, if the hero is near enough to hear them.
func _call_out(text: String) -> void:
	if _call_t > 0.0 or not free:
		return
	_call_t = randf_range(9.0, 16.0)
	Fx.speech(p, text, Color(1.0, 0.84, 0.5))


# --- whom to fight ------------------------------------------------------------------------------------------------

func _choose(hero: Player) -> Unit:
	var c := hero.global_position
	var me := p.global_position
	if _shy and p.calm_t > 1.0:
		return null
	var r := maxf(sight, FREE_FIGHT) if free else sight
	match errand:
		HUNT:
			if quarry == null or not is_instance_valid(quarry) or quarry.dead or quarry.broken:
				_ponder_t = minf(_ponder_t, 0.1)
				return null
			var bar := _in_the_path(quarry.global_position)
			return bar if bar != null else quarry
		RESCUE:
			r = span
		SCOUT:
			c = me
			r = 9.0
		STORM, HOLD, JOB:
			if p.flat_to(spot).length() > span + 4.0 or _stands and p.flat_to(spot).length() > 1.6:
				return _in_the_path(spot)     # first they have to get there
			c = spot
			r = span if not _stands else 3.2
		_:
			if p.flat_to(c).length() > (FREE_CATCH_UP if free else CATCH_UP):
				return null
	var hiding := hero.unseen()
	var mine: Unit = hero.lock_target if is_instance_valid(hero.lock_target) else null
	var far := float(REACHES.get(p.char_id, REACH)) > 6.0
	var chief: Unit = post.commander if errand == STORM and post != null and is_instance_valid(post) and is_instance_valid(post.commander) else null
	var best: Unit = null
	var best_s := INF
	for u in Game.units_near(c, r, Game.TEAM_REGIME):
		if u.dead or u.broken or u is TrainingDummy or u.ground_y > 1.0 and not far:
			continue
		var e := u as Enemy
		var after_me: bool = u.get("target") == p
		var off := hero.flat_to(u.global_position)
		if e != null and (e.passive > 0 or not e.aggro and off.length() > ASLEEP):
			continue
		if (hiding or _shy) and not after_me:
			continue
		var s := me.distance_to(u.global_position) + off.length() * (0.35 if errand == BESIDE or errand == RESCUE else 0.0)
		if free:                                         # rather where several stand together
			s -= minf(Game.units_near(u.global_position, 2.6, Game.TEAM_REGIME).size() - 1.0, 5.0) * 0.45
		if errand == RESCUE and u.get("target") == hero:
			s -= 6.0
		if u == chief and off.length() > BUSY_R:         # the hero is busy elsewhere: the commander is theirs
			s -= 7.0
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


## Somebody who bars the way there: close in front of them, or on them.
func _in_the_path(goal: Vector3) -> Unit:
	var to := p.flat_to(goal)
	if to.length() < 3.0:
		return null
	var ahead := to.normalized() if p.move_dir.length() < 0.1 else p.move_dir.normalized()
	# in a hurry they run past whoever does not stand right before them
	var hurry := errand in [HOLD, RESCUE, JOB] and Vector2(p.velocity.x, p.velocity.z).length() > 2.5
	var best: Unit = null
	var best_d := INF
	for u in Game.units_near(p.global_position, 2.9, Game.TEAM_REGIME):
		if u.dead or u.broken or u.ground_y > 1.0 or u is Enemy and (u as Enemy).passive > 0:
			continue
		var off := p.flat_to(u.global_position)
		if off.normalized().dot(ahead) < (0.8 if hurry else (0.35 if u.get("target") != p else -0.2)) or hurry and off.length() > 2.0:
			continue
		if off.length() < best_d:
			best_d = off.length()
			best = u
	return best


## There is something going on that is none of their business: a duel (they watch it from the edge of the ring), or
## somebody beaten who waits for the hero's last blow.
func _stand_back(delta: float) -> bool:
	var d := Duel.current
	if d != null and is_instance_valid(d) and not d.done and not d.is_brawl() \
			and not (errand in [HOLD, JOB] and p.flat_to(d.global_position).length() > 26.0):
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
	if foe is Enemy and (foe as Enemy).kind == Enemy.Kind.GUNNER and _round_the_gun(foe, d, reach, delta):
		return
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


## A machine gun: never into its barrel. Round one side of the nest and in from the back, where it is open.
func _round_the_gun(gunner: Enemy, d: float, reach: float, delta: float) -> bool:
	var n: Node3D = gunner.nest
	if n == null or not is_instance_valid(n) or reach > 6.0:
		return false
	var ahead := n.global_basis.z
	ahead.y = 0.0
	ahead = ahead.normalized()
	var out := p.global_position - n.global_position
	out.y = 0.0
	var side := ahead.cross(Vector3.UP)
	if out.normalized().dot(ahead) > 0.1:
		var s := signf(out.dot(side)) if absf(out.dot(side)) > 2.0 else _side_way
		_go(n.global_position + side * s * 8.0 - ahead * 2.0, 1.0, delta)
		return true
	if d > reach:
		_go(n.global_position - ahead * 2.6, 1.0, delta)
		return true
	return false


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
	if errand in [RESCUE, HOLD, JOB, HUNT, STORM] and p.flat_to(spot).length() > 9.0:
		p.move_speed = maxf(own, float(hero._sheet.speed)) * 1.22       # they have somewhere to be
		return
	if errand == SCOUT and hero.calm_t > 1.0 and Vector2(hero.velocity.x, hero.velocity.z).length() > 2.0:
		p.move_speed = maxf(own, float(hero._sheet.speed)) * 1.25       # to get ahead of the hero
		return
	var d := p.flat_to(hero.global_position).length()
	p.move_speed = maxf(own, float(hero._sheet.speed)) * 1.18 if d > 7.0 else maxf(own, float(hero._sheet.speed))


func _go(goal: Vector3, pace: float, delta: float) -> void:
	p.nav_move(goal, pace, delta)
	_way = p.move_dir.limit_length(1.0)


func _beside(hero: Player, delta: float) -> void:
	var to := p.flat_to(hero.global_position)
	var d := to.length()
	var lost := FREE_LOST if free else LOST
	_away = _away + delta if d > lost or d > 12.0 and p._wedged > 0.3 else 0.0
	if _away > 1.0 and _turn_up(hero, d > lost * 1.6):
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
	if _there and d < (LOOSE if not free else LOOSE + 3.5) and not _in_the_way(hero):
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
