class_name Ally
extends Unit
## Rebel fighters. They follow the hero and attack nearby Directorate soldiers.

var target: Unit
var damage := 16.0
var cooldown := 0.0
var _think := 0.0
var _follow_offset := Vector3.ZERO
var _room := 1.0                 # how much of that offset is open ground (see _follow_room) ...
var _room_t := 0.0               # ... and when to look again
var _settled := false            # has got to its place (and does not set off again for every step it is pushed)
var home := Vector3.ZERO
var guard_home := false
var guard_dir := Vector3.ZERO   # sentries look out over their barricade
# sentries of a liberated outpost (see Outpost): they hold its ring, not just their own post
var outpost: Node               # the Outpost this sentry holds, if any
var rifleman := false           # stays behind its sandbags and shoots
var ring_slot := Vector3.ZERO   # its place round the flag (offset) once the outpost is attacked
# fighting shield troopers: work round to the open side, or shoulder-charge through the guard
var _flank := 0.0               # +1 / -1: which side of the shield to go round
var _flank_t := 0.0             # how long this ally has been stuck in front of the shield
var _shove_cd := 0.0
var _shove := false
var swing_cd := Vector2(1.2, 2.4)   # seconds between its blows (Militia swing slower)
var hunt: Unit                  # the boss this ally was sent to fight (BattleBase._send_boss_aid)
var uncounted := false          # fights on its own account - sent against the boss by the camps, or one of the
                                # prisoners who hold a gate: left out of "Comrades saved"
var sturdy := 1.0               # the share of a blow that story comrades feel (Ilya behind the gate posts)
static var vips: Array = []     # comrades the rebels must keep alive (Ilya, Dana): see make_vip


func _init() -> void:
	team = Game.TEAM_REBEL
	model_name = "rebel_a" if randf() < 0.5 else "rebel_b"
	size_spread = 0.04
	max_hp = 220.0
	move_speed = randf_range(5.4, 6.2)
	radius = 0.42
	think_every = 2
	var a := randf() * TAU
	_follow_offset = Vector3(cos(a), 0, sin(a)) * randf_range(2.5, 5.0)


func _ready() -> void:
	super._ready()
	home = global_position
	Game.allies_total += 1


## Marks this ally as someone the others protect: soldiers going for a VIP are cut down first.
func make_vip() -> void:
	if not vips.has(self):
		vips.append(self)


func _exit_tree() -> void:
	vips.erase(self)


func _tick(delta: float) -> void:
	move_dir = Vector3.ZERO
	cooldown -= delta
	_shove_cd -= delta
	_think -= delta
	if _awed(delta):
		return
	var holding := _holding()
	damage_scale = sturdy * (HOLD_DAMAGE if holding and _in_ring(global_position) else 1.0)
	if _think <= 0.0:
		_think = randf_range(0.3, 0.6)
		_choose_target()
	if holding and target and is_instance_valid(target) and _left_ring(target):
		target = null   # a sentry stops at the edge of the outpost's ring
	if state == State.ATTACK:
		if target and is_instance_valid(target) and attack_t() < 0.4:
			face(flat_to(target.global_position), 6.0, delta)
		return
	if not state in [State.IDLE, State.MOVE]:
		return
	if rifleman and target and is_instance_valid(target) and not target.dead \
			and flat_to(target.global_position).length() > 2.6:
		if _marksman(delta):
			return
	elif target and is_instance_valid(target) and not target.dead:
		var to := flat_to(target.global_position)
		var d := to.length()
		if _shield_facing_me(target):
			_flank_t += delta
			if d < 2.6 and _shove_cd <= 0.0 and _flank_t > 1.8:
				_shoulder_charge(to)
				return
			# go round to the open side of the shield
			var ef := target.forward()
			var side := ef.cross(Vector3.UP)
			if _flank == 0.0:
				var s := side.dot(global_position - target.global_position)
				_flank = signf(s) if absf(s) > 0.2 else (1.0 if randf() < 0.5 else -1.0)
			var goal := target.global_position + side * _flank * 2.0 - ef * 0.8
			nav_move(goal, 1.0, delta)
			face(move_dir if flat_to(goal).length() > 0.6 else to, 10.0, delta)
		elif (_elite(target) or target == hunt) and target.get("target") != self and not _behind(target) and d < 7.0:
			# surround an officer: while he deals with someone else, come round to his back or side,
			# out of the sweep of his sabre
			var ef := target.forward()
			var side := ef.cross(Vector3.UP)
			if _flank == 0.0:
				var sd := side.dot(global_position - target.global_position)
				_flank = signf(sd) if absf(sd) > 0.2 else (1.0 if randf() < 0.5 else -1.0)
			var goal := target.global_position - ef * 1.6 + side * _flank * 1.1
			nav_move(goal, 1.0, delta)
			face(move_dir if flat_to(goal).length() > 0.5 else to, 10.0, delta)
		elif d > 2.3:
			_flank_t = 0.0
			nav_move(target.global_position, 1.0, delta)
			face(move_dir, 10.0, delta)
		else:
			_flank_t = 0.0
			face(to, 10.0, delta)
			if cooldown <= 0.0:
				_shove = false
				start_attack("attack" if randf() < 0.6 else "attack2", 1.1)
				face_now(to)
				cooldown = randf_range(swing_cd.x, swing_cd.y)
				return
	else:
		var goal := _rest_goal()
		var d := flat_to(goal).length()
		var there := d <= (0.8 if guard_dir != Vector3.ZERO else (3.0 if _settled else 2.0))
		_settled = there
		if not there:
			# a sentry hurries back to the ring when its outpost is attacked
			var hurry: bool = d > 8.0 or (holding and outpost.alert)
			nav_move(goal, 1.0 if hurry else 0.55, delta)
			face(move_dir, 8.0, delta)
		elif guard_home and guard_dir != Vector3.ZERO:
			face(_rest_look(), 4.0, delta)
	var sp := move_dir.length()
	if sp > 0.05:
		state = State.MOVE
		step_towards(move_dir)
	else:
		state = State.IDLE
		play("idle", 0.2)
		if target == null:
			_stand_about(delta)


func _eyes_on() -> Vector3:
	return target.global_position + Vector3(0, 1.4, 0) if target != null and is_instance_valid(target) and not target.dead else Vector3.INF


## How far an ally holding a post (guard_home) goes after a foe before returning to it.
const POST_LEASH := 14.0


func _choose_target() -> void:
	if _holding():
		_choose_ring_target()
		return
	if hunt != null:
		if is_instance_valid(hunt) and not hunt.dead:
			# sent against the boss: he comes first, unless a soldier is hitting this one at close range
			if not (target and is_instance_valid(target) and not target.dead and target != hunt \
					and target.get("target") == self and global_position.distance_to(target.global_position) < 3.0):
				target = hunt
			return
		hunt = null
	# an ally holding a post only fights foes near that post, so a chase never drags it away
	var center := home if guard_home else global_position
	var p := Game.player as Unit
	if not guard_home and p and not p.dead and global_position.distance_to(p.global_position) > 20.0:
		target = null  # catch up with the hero first
		return
	if guard_home and global_position.distance_to(home) > POST_LEASH + 4.0:
		target = null  # chased too far: back to the post first
		return
	# the nearest foe, but rather one without a raised shield (or a tough officer) if there is
	# one about as close - and don't drop a shield trooper that is busy hitting this ally
	if target and is_instance_valid(target) and not target.dead and target.get("target") == self \
			and global_position.distance_to(target.global_position) < 6.0:
		return
	# first a soldier going for a VIP, then the foe the hero has locked on to, then the nearest
	var best: Unit = _vip_threat()
	if best != null:
		Enemy._count("ally_guards_vip")
	else:
		best = _lock_on_target(p)
		if best != null:
			Enemy._count("ally_on_lock")
	if best == null:
		var best_s := INF
		for u in Game.units_near(center, POST_LEASH if guard_home else 16.0, Game.TEAM_REGIME):
			var e := u as Unit
			if e == null or e.dead:
				continue
			var sc := global_position.distance_to(e.global_position)
			if _is_shield(e) and e.state in [State.IDLE, State.MOVE, State.GUARD]:
				sc += 3.5
			if e.get("named"):
				sc += 2.0
			if sc < best_s:
				best_s = sc
				best = e
	if best != target:
		_flank = 0.0
		_flank_t = 0.0
	target = best
	if target != null and target.crowd and not crowd:
		target.wake()   # a fully simulated rebel is coming for it


# --- holding a liberated outpost --------------------------------------------------------------------

const HOLD_R := 10.0             # melee sentries fight inside this radius round the flag (they stay together;
                                # the riflemen cover the rest of the 13 m circle)
const HOLD_DAMAGE := 0.75       # damage a sentry takes inside its outpost's ring (it holds good ground)
const RIFLE_RANGE := 26.0
const RIFLE_DAMAGE := 20.0


## A sentry of a liberated outpost that is still the uprising's.
func _holding() -> bool:
	return guard_home and outpost != null and is_instance_valid(outpost) and outpost.team == team


func _in_ring(p: Vector3, margin := 0.0) -> bool:
	var c: Vector3 = outpost.global_position
	return Vector2(p.x - c.x, p.z - c.z).length() < Outpost.CONTEST_RADIUS + margin


## The foe has left the ring, or chasing it has taken this sentry out of it.
func _left_ring(t: Unit) -> bool:
	if rifleman:
		return t.dead or global_position.distance_to(t.global_position) > RIFLE_RANGE + 2.0
	return _flag_dist(t.global_position) > HOLD_R + 1.5 or _flag_dist(global_position) > HOLD_R + 1.0


func _flag_dist(p: Vector3) -> float:
	var c: Vector3 = outpost.global_position
	return Vector2(p.x - c.x, p.z - c.z).length()


## Where an idle ally stands: by the hero, at its post, or (its outpost under attack) in the ring
## round the flag. Riflemen keep to their sandbags.
func _rest_goal() -> Vector3:
	if not guard_home:
		var p := Game.player as Unit
		if p and not p.dead:
			return p.global_position + _follow_offset * _follow_room(p.global_position)
		return home
	if _holding() and outpost.alert and not rifleman and ring_slot != Vector3.ZERO:
		return outpost.global_position + ring_slot
	return home


## How much of the way from the hero to this one's place beside them is open ground: with a wall or the water
## in the way, the comrades close up instead of pushing towards a place that nobody can reach.
func _follow_room(from: Vector3) -> float:
	if Game.battle_time >= _room_t and Game.level:
		_room_t = Game.battle_time + randf_range(0.4, 0.7)
		_room = 1.0
		while _room > 0.3 and not (Game.level.is_open(from + _follow_offset * _room) \
				and Game.level.line_clear(from, from + _follow_offset * _room)):
			_room -= 0.25
	return _room


func _rest_look() -> Vector3:
	if _holding() and outpost.alert and not rifleman and ring_slot != Vector3.ZERO:
		return ring_slot   # facing out from the flag
	return guard_dir


## The foe a sentry goes for: only foes that have pushed in to within HOLD_R of the flag - those are the
## ones taking it - the officer leading them above all (up to three sentries on him), then whoever is
## nearest. A rifleman picks from everything in range it can see, the 13 m circle first.
func _choose_ring_target() -> void:
	if target and is_instance_valid(target) and not target.dead and target.get("target") == self \
			and global_position.distance_to(target.global_position) < 6.0 and not _left_ring(target):
		return   # don't turn your back on the man hitting you
	var best: Unit = _vip_threat()
	var best_s := INF
	if best == null:
		var c: Vector3 = outpost.global_position
		var around := global_position if rifleman else c
		var reach := RIFLE_RANGE if rifleman else HOLD_R
		for u in Game.units_near(around, reach, Game.TEAM_REGIME):
			var e := u as Unit
			if e == null or e.dead or (e is Enemy and (e as Enemy).passive > 0):
				continue
			var inside := _in_ring(e.global_position)
			if not rifleman and _flag_dist(e.global_position) > HOLD_R:
				continue
			var sc := global_position.distance_to(e.global_position)
			if rifleman and sc > 2.6 and Game.level and not Game.level.line_clear(global_position, e.global_position):
				continue
			if inside:
				sc -= 6.0
			if (e is Enemy and (e as Enemy).kind == Enemy.Kind.OFFICER or e.get("named")) and _room_on(e):
				sc -= 10.0   # cut the head off the attack: it counts triple and leads the rest
			if _is_shield(e) and e.state in [State.IDLE, State.MOVE, State.GUARD]:
				sc += 3.5
			if sc < best_s:
				best_s = sc
				best = e
	if best != target:
		_flank = 0.0
		_flank_t = 0.0
	target = best
	if target != null and target.crowd and not crowd:
		target.wake()


## Fewer than three other rebels are already on `e` (or this ally is one of them).
func _room_on(e: Unit) -> bool:
	if target == e:
		return true
	var n := 0
	for a in Game.units_near(e.global_position, 4.0, Game.TEAM_REBEL):
		if a != self and a.get("target") == e:
			n += 1
	return n < 3


## A rifleman holds its sandbags: it turns to its target and fires when the line is clear.
func _marksman(delta: float) -> bool:
	var to := flat_to(target.global_position)
	var back := flat_to(home)
	if back.length() > 0.8:   # pushed off its post: back behind the sandbags, rifle on the foe
		nav_move(home, 0.8, delta)
	face(to, 8.0, delta)
	if cooldown <= 0.0 and move_dir == Vector3.ZERO and not Effects.in_smoke(target.global_position) \
			and (Game.level == null or Game.level.line_clear(global_position, target.global_position)):
		start_attack("shoot")
		face_now(to)
		cooldown = randf_range(1.8, 3.0)
		return true
	return false


func _fire() -> void:
	if target == null or not is_instance_valid(target) or target.dead:
		return
	var muzzle := global_position + Vector3(0, 1.5, 0) + forward() * 1.05
	var aim := target.global_position + Vector3(0, 1.1, 0) + target.velocity * 0.15
	aim += Vector3(randf_range(-0.5, 0.5), randf_range(-0.2, 0.3), randf_range(-0.5, 0.5))
	var b := Projectile.new()
	b.team = team
	b.damage = RIFLE_DAMAGE * Game.morale_mult(team)
	b.source = self
	get_parent().add_child(b)
	b.launch(muzzle, (aim - muzzle).normalized() * 42.0)
	Fx.muzzle_flash(muzzle)
	Sfx.event("gunshot", muzzle)


## A soldier attacking (or right next to) a VIP within 22 m of this ally.
func _vip_threat() -> Unit:
	var best: Unit = null
	var bd := INF
	for v in vips:
		if v == self or not is_instance_valid(v) or v.dead \
				or global_position.distance_to(v.global_position) > 22.0:
			continue
		for e in Game.units_near(v.global_position, 9.0, Game.TEAM_REGIME):
			if e.dead:
				continue
			var after_vip: bool = e.get("target") == v
			if not after_vip and e.global_position.distance_to(v.global_position) > 6.0:
				continue
			if _holding():
				if not _in_ring(e.global_position):
					continue
			elif guard_home and e.global_position.distance_to(home) > POST_LEASH:
				continue
			var d := global_position.distance_to(e.global_position) - (4.0 if after_vip else 0.0)
			if d < bd:
				bd = d
				best = e
	return best


## The foe the hero has locked on to, if the hero is close and it isn't swamped by rebels already.
func _lock_on_target(p: Unit) -> Unit:
	if p == null or p.dead:
		return null
	var marked := OwlMark.current()            # the Owl has marked somebody: everybody goes for that one
	if marked != null and (marked.global_position.distance_to(home) < POST_LEASH if guard_home \
			else marked.global_position.distance_to(global_position) < OwlMark.CALL):
		return marked
	var lt = p.get("lock_target")
	if not is_instance_valid(lt) or lt.dead or lt.team == team:
		return null
	if guard_home:
		if lt.global_position.distance_to(home) > POST_LEASH:
			return null
	elif p.global_position.distance_to(global_position) > 22.0 or global_position.distance_to(lt.global_position) > 18.0:
		return null
	if lt == target:
		return lt
	var n := 0
	for a in Game.units_near(lt.global_position, 3.5, Game.TEAM_REBEL):
		if a != p and a.get("target") == lt:
			n += 1
	return lt if n < 3 else null


static func _elite(u: Unit) -> bool:
	return u is Enemy and ((u as Enemy).kind == Enemy.Kind.OFFICER or (u as Enemy).kind == Enemy.Kind.DUELIST)


## This ally stands behind `u` or well to its side (outside the front of its swing).
func _behind(u: Unit) -> bool:
	var rel := (global_position - u.global_position) * Vector3(1, 0, 1)
	return rel.length() > 0.1 and u.forward().dot(rel.normalized()) < 0.1


static func _is_shield(u: Unit) -> bool:
	return u is Enemy and (u as Enemy).kind == Enemy.Kind.SHIELD


## A shield trooper with its guard up, facing this ally (so its blows would be blocked).
func _shield_facing_me(u: Unit) -> bool:
	if not _is_shield(u) or not u.state in [State.IDLE, State.MOVE, State.GUARD]:
		return false
	var rel := (global_position - u.global_position) * Vector3(1, 0, 1)
	return rel.length() > 0.1 and u.forward().dot(rel.normalized()) > 0.1


## Lowered shoulder, full run: knocks the shield aside so the others can strike.
func _shoulder_charge(to: Vector3) -> void:
	face_now(to)
	_shove = true
	_shove_cd = randf_range(5.0, 8.0)
	_flank_t = 0.0
	start_attack("attack2", 1.25)
	extra_vel = forward() * 4.5
	Sfx.play("swing_heavy", global_position + Vector3(0, 1.2, 0), -12.0, 1.1)
	shout("attack")


func _on_attack_hit(n: String, _i: int) -> void:
	if n == "shoot":
		_fire()
		return
	if _shove:
		_shove = false
		extra_vel = Vector3.ZERO
		var hit := Combat.melee(self, {"radius": 2.4, "arc": 70, "offset": 0.7, "damage": damage * 0.5,
			"kind": "heavy", "force": 4.5, "guard_break": true, "spark": Color(1.0, 0.85, 0.5)})
		if hit > 0:
			Sfx.event("hit_shield", global_position + forward() + Vector3(0, 1.1, 0), -2.0, 0.9)
		return
	var landed := Combat.melee(self, {"radius": 2.5, "arc": 100, "offset": 0.8, "damage": damage,
		"kind": "light", "force": 2.5, "spark": Color(0.6, 0.8, 1.0)})
	Sfx.event("swing_blade", global_position + Vector3(0, 1.2, 0), -5.0, 0.92)
	if randf() < 0.22:
		shout("attack")
	if landed > 0:
		var at := global_position + forward() + Vector3(0, 1, 0)
		Sfx.event("hit_blunt" if randf() < 0.5 else "hit_blade", at, -5.0)
		if Combat.last_armored > 0:
			Sfx.event("hit_armor", at, -6.0)


## Behind Halina's raised shield nothing from the front gets through to a comrade (see FighterKit.shelters).
func _try_block(_h: Dictionary, dir: Vector3) -> bool:
	for h in Game.heroes():
		if not h.dead and not h.fallen and h.kit.shelters(self, dir):
			return true
	return false


func _on_death(_h: Dictionary) -> void:
	vips.erase(self)
	if not uncounted:
		Game.allies_lost += 1
	shout("down")
	Game.add_morale(-0.5)


func cheer() -> void:
	if dead:
		return
	state = State.GUARD
	move_dir = Vector3.ZERO
	play("cheer", 0.3)
	Sfx.event("rebel_cheer", global_position + Vector3(0, 1.6, 0))


## "attack" or "down", in a man's or a woman's voice.
func shout(what: String) -> void:
	Sfx.event(("rebelf_" if model_name == "rebel_b" else "rebel_") + what, global_position + Vector3(0, 1.5, 0))


# --- crowd mode (far from the hero, see Crowd) -----------------------------------------------------------

func _crowd_enter() -> void:
	super._crowd_enter()
	_shove = false


## Cheap AI for crowd mode: catch up with the hero or hold the post, and trade blows with Directorate
## soldiers that are part of the crowd too (abstract damage).
func crowd_think(dt: float) -> bool:
	move_dir = Vector3.ZERO
	crowd_fight = false
	crowd_face = Vector3.ZERO
	if state == State.GUARD:   # cheering
		return false
	cooldown -= dt
	_think -= dt
	var holding := _holding()
	damage_scale = sturdy * (HOLD_DAMAGE if holding and _in_ring(global_position) else 1.0)
	if _think <= 0.0:
		_think = randf_range(0.8, 1.3)
		_choose_target()
	if holding and target != null and is_instance_valid(target) and _left_ring(target):
		target = null
	if target != null and is_instance_valid(target) and not target.dead:
		var to := flat_to(target.global_position)
		var d := to.length()
		if d < 9.0 and not target.crowd and not Game.crowd.joins_crowd(target):
			return true   # a foe that stays fully simulated (an officer, the armored car) is at hand
		if rifleman and d >= 2.4:
			crowd_fight = true   # shooting from the sandbags (abstract hits)
			crowd_face = to
			target.crowd_damage(RIFLE_DAMAGE / 2.4 * dt * Game.morale_mult(team), self)
			if flat_to(home).length() > 0.8:
				crowd_nav(home, 0.8, dt)
		elif d < 2.4:
			crowd_fight = true
			crowd_face = to
			var dps := crowd_dps() * (0.5 if _is_shield(target) else 1.0)
			target.crowd_damage(dps * dt * Game.morale_mult(team), self)
		else:
			crowd_nav(target.global_position - to / maxf(d, 0.01) * 1.8, 1.0, dt)
	else:
		var goal := _rest_goal()
		var d := flat_to(goal).length()
		if d > (0.8 if guard_dir != Vector3.ZERO else 2.0):
			crowd_nav(goal, 1.0 if d > 8.0 or holding and outpost.alert else 0.55, dt)
		elif guard_home and guard_dir != Vector3.ZERO:
			crowd_face = _rest_look()
	state = State.MOVE if move_dir != Vector3.ZERO else State.IDLE
	return false


func crowd_dps() -> float:
	return damage / 2.8


func _on_crowd_hurt(source: Unit) -> void:
	if target == null and source != null and is_instance_valid(source):
		target = source
