class_name Outpost
extends Node3D
## A Directorate outpost. Its garrison keeps sending soldiers while the hero is
## near. When enough of them have fallen the commander steps out; defeating
## the commander liberates the outpost.
##
## A liberated outpost can be lost again: while Directorate troops near it outnumber
## its defenders, the uprising's hold on it ("control") drains; at zero the regime's
## flag goes back up and the attackers become its new garrison.
##
## Whoever holds an outpost slowly replaces its fallen men while nobody is attacking it:
## the regime refills its garrison (and its strength), the uprising its sentries.
##
## While a liberated outpost is attacked, the district fights for it: a volunteer runs in about
## every 20 s, and the freed townspeople nearby take up arms as militia (Militia) until it is over.

signal captured(outpost: Outpost)
signal status_changed(outpost: Outpost)
signal lost(outpost: Outpost)

const CONTEST_RADIUS := 13.0
const CONTEST_STEP := 0.4
const QUIET_DELAY := 10.0       # seconds without a threat before fallen men are replaced
const REGIME_REFILL := 5.0      # seconds per Directorate soldier
const REBEL_REFILL := 12.0      # seconds per rebel sentry
const GARRISON_IDLE := 12       # soldiers standing about a quiet Directorate outpost
const STRENGTH := 50            # soldiers to defeat before the commander steps out (x difficulty)
const ALIVE_MAX := 26           # most of its soldiers on the field at once while it is under attack
const SQUAD := Vector2i(4, 7)   # soldiers per squad that marches out of the barracks door
const HOME_R := 28.0            # who has run off farther than this is no longer waited for: others come in his place
const ALWAYS := 9               # so many of its soldiers may be there however crowded the rest of the map is
const EMPTY := 1.6              # seconds the flag stands alone, with a hero beside it, before somebody comes at once
const FEW := 3                  # for so few no squad comes any more: the commander steps out himself
const ROUT := 0.6               # seconds in which the rest of a garrison goes down when its outpost falls
const THREAT_RADIUS := 16.0     # foes this close count as an attack (just outside the contest ring)
const ALERT_RADIUS := 24.0      # Directorate troops this close: the sentries fall back into the ring
const RING_R := 6.5             # radius of the ring the sentries hold round the flag when attacked
const STRAGGLERS := 5           # this few soldiers left to beat: they are marked for a hero nearby
const MARK_RANGE := 55.0
const ATTACK_MIN := 3           # Directorate soldiers within ALERT_RADIUS that make a real attack
const VOLUNTEER_EVERY := 20.0   # seconds between volunteers while the outpost is attacked
const VOLUNTEERS_MAX := 4       # volunteers holding the ring at once on top of the six sentries
const MILITIA := 5              # townspeople who take up arms when the outpost is attacked
const MILITIA_RANGE := 45.0     # freed townspeople this close to the flag answer the call
const CALM := 12.0              # seconds without an alert before the militia go home
const REBEL_CAP := 34           # the most rebels on the field (as Battle._spawn_allies)

var id := ""
var title := ""
var commander_name := ""
var kind := "checkpoint"
var team: int = Game.TEAM_REGIME
var strength := 30
var strength_max := 30
var garrison: Array = []
var commander: Enemy
var commander_spawned := false
var units_root: Node3D
var _spawn_t := 0.0
var _flag: Node3D
var _beacon: OmniLight3D
var _squad := 0
var _post_flag: Node3D
var guards: Array = []
var _rout: Array = []       # [seconds, soldier]: who still goes down after the outpost has fallen
var _rout_t := 0.0
var control := 100.0        # the uprising's hold on a liberated outpost, 0-100
var contested := false      # Directorate troops outnumber the defenders right now
var attackers := 0          # Directorate soldiers inside the contest radius
var _contest_t := 0.0
var _warned := 0            # 0 = quiet, 1 = "being retaken" said, 2 = "about to fall" said
var quiet_t := 0.0          # how long nobody has threatened the outpost
var refilling := false      # fallen men are being replaced right now
var _refill_tick := 0.0
var _refill_t := 0.0
var alert := false          # a liberated outpost's sentries are holding the ring round the flag
var relief: Array = []      # comrades sent from another outpost to help against a counterattack
var _posts: Array = []
var marked := false         # its last soldiers are marked on the HUD and the map
var here := 0               # its soldiers on the ground round the flag (not the snipers up on the towers)
var _here_t := 0.0
var _empty_t := 0.0         # how long nobody has been there while a hero was
var _marked_said := false
var volunteers: Array = []  # fighters from the district who came running during an attack
var militia: Array = []     # townspeople who took up arms (Militia) for the current attack
var militia_up := false
var _volunteer_t := VOLUNTEER_EVERY
var _volunteer_said := false
var _calm_t := 0.0


func setup(data: Dictionary, root: Node3D) -> Outpost:
	id = data.id
	title = data.name
	commander_name = data.commander
	kind = data.kind
	position = data.pos
	units_root = root
	strength_max = int(round(float(data.get("strength", STRENGTH)) * Game.difficulty))
	strength = strength_max
	return self


func _ready() -> void:
	_flag = Game.level.place("flag_regime", global_position + Vector3(0, 0, 0), 0.0, false)
	_beacon = OmniLight3D.new()
	_beacon.light_color = Color(1.0, 0.15, 0.1)
	_beacon.light_energy = 2.5
	_beacon.omni_range = 14.0
	_beacon.position = Vector3(0, 7.5, 0)
	add_child(_beacon)
	for i in GARRISON_IDLE:
		_spawn_one(_pick_kind(), global_position + _ring(4.0, 11.0), false)
	# snipers on the outpost's watchtowers
	for t in Game.level.tower_spots:
		if t.distance_to(global_position) < 20.0:
			var e := _spawn_one(Enemy.Kind.SNIPER, t, false)
			e.perch(7.23)


func _ring(r0: float, r1: float) -> Vector3:
	var a := randf() * TAU
	var p := Vector3(cos(a), 0, sin(a)) * randf_range(r0, r1)
	for i in 6:
		if Game.level.is_open(global_position + p):
			break
		a = randf() * TAU
		p = Vector3(cos(a), 0, sin(a)) * randf_range(r0, r1)
	return p


func _pick_kind() -> int:
	var r := randf()
	match kind:
		"camp":
			if r < 0.07:
				return Enemy.Kind.FLAMER
			return Enemy.Kind.SHIELD if r < 0.35 else (Enemy.Kind.RIFLE if r < 0.45 else Enemy.Kind.GRUNT)
		"barracks":
			if r < 0.12:
				return Enemy.Kind.FLAMER
			if r > 0.92:
				return Enemy.Kind.GRENADIER
			return Enemy.Kind.SHIELD if r < 0.35 else (Enemy.Kind.RIFLE if r < 0.58 else Enemy.Kind.GRUNT)
		_:
			if r > 0.93:
				return Enemy.Kind.GRENADIER
			return Enemy.Kind.RIFLE if r < 0.3 else (Enemy.Kind.SHIELD if r < 0.4 else Enemy.Kind.GRUNT)


func _spawn_one(k: int, pos: Vector3, aggro: bool) -> Enemy:
	var e := Enemy.create(k)
	e.outpost = self
	e.position = pos
	e.rotation.y = randf() * TAU
	e.patient = aggro and k != Enemy.Kind.OFFICER       # (one of a squad)
	units_root.add_child(e)
	e.died.connect(_on_unit_died)
	garrison.append(e)
	if aggro:
		e.aggro = true
		e.leash = 120.0
	return e


func _physics_process(delta: float) -> void:
	if not _rout.is_empty():
		_lose_heart(delta)
	_refill(delta)
	if team == Game.TEAM_REBEL:
		if _rout.is_empty():
			_hold(delta)
		return
	if team != Game.TEAM_REGIME or Game.player == null or not is_instance_valid(Game.player):
		return
	var d := INF                       # (the second fighter may be here alone)
	for h in Game.heroes():
		if not h.dead and not h.fallen:
			d = minf(d, global_position.distance_to(h.global_position))
	_here_t -= delta
	if _here_t <= 0.0:
		_here_t = 0.3
		_count()
		_update_marked(global_position.distance_to(Game.player.global_position))
		if commander_spawned:
			_mind_commander()
	if commander_spawned:
		return
	if d > 55.0:
		_empty_t = 0.0
		return
	# nobody left to fight, and not taken: that must never last
	_empty_t = _empty_t + delta if here == 0 and d < HOME_R and not Game.cinematic else 0.0
	if _empty_t > EMPTY:
		if strength <= FEW:
			strength = 0
			_spawn_commander()
			return
		_spawn_t = 0.0
	_spawn_t -= delta
	if _spawn_t > 0.0:
		return
	_spawn_t = randf_range(2.6, 3.8)
	var budget := strength - here
	if here >= ALIVE_MAX or budget <= 0:
		return
	var room: int = Game.battle.enemy_room() if Game.battle and Game.battle.has_method("enemy_room") else 99
	room = maxi(room, ALWAYS - here)
	if room <= 0:
		return
	# a squad marches out of the barracks door, opposite side from the street (the door further from
	# the hero, so they don't appear at his elbow)
	var side := -1.0 if global_position.x < 0.0 else 1.0
	var door := global_position + Vector3(side * 10.0, 0, (-1.0 if _squad % 2 == 0 else 1.0) * 7.0)
	var other := global_position + Vector3(side * 10.0, 0, (1.0 if _squad % 2 == 0 else -1.0) * 7.0)
	if door.distance_to(Game.player.global_position) < other.distance_to(Game.player.global_position):
		door = other
	_squad += 1
	for i in mini(mini(budget, room), randi_range(SQUAD.x, SQUAD.y)):
		var p := door + Vector3(randf_range(-2, 2), 0, randf_range(-2, 2))
		_spawn_one(_pick_kind(), p if Game.level.is_open(p) else door, true)


## Who of the garrison still counts: on his feet, on the ground and near the flag. Snipers up on the watchtowers and whoever has
## chased somebody out of the district are not waited for (they count when they fall, all the same).
func _count() -> void:
	here = 0
	for i in range(garrison.size() - 1, -1, -1):
		var g = garrison[i]
		if not is_instance_valid(g) or g.dead or g.is_queued_for_deletion():
			garrison.remove_at(i)
		elif g.ground_y < 1.0 and g.passive == 0 and global_position.distance_squared_to(g.global_position) < HOME_R * HOME_R:
			here += 1


## Whom everybody is waiting for here (BattleBase.wanted): the commander, or the last few soldiers.
func wanted() -> Array:
	if team != Game.TEAM_REGIME:
		return []
	return [commander] if commander_spawned else (garrison if marked else [])


## The commander is out: if he is gone for any reason, the outpost is ours; if he has run off, he is called back to his flag.
func _mind_commander() -> void:
	if not is_instance_valid(commander) or commander.dead and not commander.broken:
		if team == Game.TEAM_REGIME and not (Game.battle and Game.battle.ended):
			_liberate()
		return
	if commander.global_position.distance_to(global_position) > HOME_R - 4.0 and not commander.broken \
			and Game.player.global_position.distance_to(commander.global_position) > 14.0:
		commander.home = global_position
		commander.aggro = false


## The last few soldiers of a Directorate outpost are marked while the hero is near, so the clean-up
## at the end is a hunt, not a search.
func _update_marked(d: float) -> void:
	var m := not commander_spawned and strength > 0 and strength <= STRAGGLERS and d < MARK_RANGE \
			and not garrison.is_empty()
	if m and not _marked_said:
		_marked_said = true
		Game.say("%s: only %d left. They are marked." % [title, strength], Game.COL_GOLD)
	marked = m


# --- replacing fallen men --------------------------------------------------------------------

## Fallen men come back one by one while the outpost is left in peace: for the regime no rebel
## within THREAT_RADIUS and the hero not close enough to draw out its squads, and the commander
## not yet called out; for the uprising no Directorate soldier within THREAT_RADIUS.
func _refill(delta: float) -> void:
	_refill_tick -= delta
	if _refill_tick > 0.0:
		return
	var step := 0.5
	_refill_tick = step
	if Game.cinematic or (Game.battle and Game.battle.ended):
		return
	var was := refilling
	if team == Game.TEAM_REBEL:
		var near := _foe_count(ALERT_RADIUS)
		alert = contested or near > 0
		_district_rises(step, contested or near >= ATTACK_MIN)
	if _threatened():
		quiet_t = 0.0
		_refill_t = 0.0
		refilling = false
	else:
		quiet_t += step
		refilling = quiet_t >= QUIET_DELAY and missing() > 0
		if refilling:
			_refill_t -= step
			if _refill_t <= 0.0:
				_refill_t = REGIME_REFILL if team == Game.TEAM_REGIME else REBEL_REFILL
				if team == Game.TEAM_REGIME:
					_reinforce_regime()
				elif team == Game.TEAM_REBEL:
					_reinforce_rebels()
	if was != refilling:
		status_changed.emit(self)


func _threatened() -> bool:
	if team == Game.TEAM_REGIME:
		if commander_spawned:
			return true
		var pl := Game.player as Unit
		if pl and is_instance_valid(pl) and not pl.dead and global_position.distance_to(pl.global_position) < 55.0:
			return true
		for u in Game.units_near(global_position, THREAT_RADIUS, Game.TEAM_REBEL):
			if is_instance_valid(u) and not u.dead:
				return true
		return false
	return contested or _foes_near(THREAT_RADIUS)


## Active Directorate soldiers within `r` of a liberated outpost.
func _foes_near(r: float) -> bool:
	return _foe_count(r, 1) > 0


func _foe_count(r: float, enough := 999) -> int:
	var n := 0
	for u in Game.units_near(global_position, r, Game.TEAM_REGIME):
		if is_instance_valid(u) and not u.dead and u is Enemy and (u as Enemy).passive == 0:
			n += 1
			if n >= enough:
				break
	return n


## Men the holder of the outpost is short of: lost strength for the regime, empty sandbag posts
## for the uprising.
func missing() -> int:
	if team == Game.TEAM_REGIME:
		return maxi(strength_max - strength, GARRISON_IDLE - garrison.size() if garrison.size() < strength else 0)
	if team == Game.TEAM_REBEL:
		return _guard_posts().size() - _live_guards().size()
	return 0


## One soldier marches out of the barracks door to his post; the outpost's strength grows back.
func _reinforce_regime() -> void:
	if strength < strength_max:
		strength += 1
	if garrison.size() < GARRISON_IDLE and garrison.size() < strength:
		var e := _spawn_one(_pick_kind(), _door(), false)
		e.home = global_position + _ring(4.0, 11.0)
	status_changed.emit(self)


## A volunteer from the liberated district takes over an empty sentry post (one who came running
## during the last attack, if any is still about).
func _reinforce_rebels() -> void:
	var live := _live_guards()
	guards = live
	volunteers = _alive(volunteers)
	for post in _guard_posts():
		var at: Vector3 = global_position + post[0]
		if live.any(func(g): return g.home.distance_to(at) < 0.5):
			continue
		if volunteers.is_empty():
			_add_guard(post, global_position + _ring(2.0, 4.0))
		else:
			var v: Ally = volunteers.pop_back()
			_man_post(v, post)
			guards.append(v)
		break
	status_changed.emit(self)


func _door() -> Vector3:
	var side := -1.0 if global_position.x < 0.0 else 1.0
	return global_position + Vector3(side * 9.0, 0, randf_range(-6.0, 6.0))


## The sentry posts of a liberated outpost: [offset, direction the sentry looks, rifleman, its place in
## the ring round the flag when the outpost is attacked]. Two riflemen behind the sandbags facing the
## street, and four more on every side: two behind the front sandbags, one at the back, one on the yard
## side. A post that falls inside a prop moves towards the flag until it is clear.
func _guard_posts() -> Array:
	if not _posts.is_empty():
		return _posts
	var sx := -1.0 if global_position.x < 0.0 else 1.0
	var d := RING_R * 0.7071
	for p in [[Vector3(-sx * 10.7, 0, 6), Vector3(-sx, 0, 0), true, Vector3.ZERO],
			[Vector3(-sx * 10.7, 0, -6), Vector3(-sx, 0, 0), true, Vector3.ZERO],
			[Vector3(-sx * 2.0, 0, 11.4), Vector3(0, 0, 1), false, Vector3(-sx * d, 0, d)],
			[Vector3(sx * 1.5, 0, 11.4), Vector3(0, 0, 1), false, Vector3(sx * d, 0, d)],
			[Vector3(0, 0, -10.0), Vector3(0, 0, -1), false, Vector3(-sx * d, 0, -d)],
			[Vector3(sx * 7.5, 0, -3.5), Vector3(sx, 0, 0), false, Vector3(sx * d, 0, -d)]]:
		p[0] = _clear_spot(p[0])
		p[3] = _clear_spot(p[3]) if p[3] != Vector3.ZERO else Vector3.ZERO
		_posts.append(p)
	return _posts


## `off` (from the flag), moved towards the flag until nothing stands there.
func _clear_spot(off: Vector3) -> Vector3:
	if Game.level == null:
		return off
	var o := off
	for i in 12:
		if Game.level.is_open(global_position + o):
			return o
		o = o.move_toward(Vector3.ZERO, 0.6)
	return off


func _live_guards() -> Array:
	return guards.filter(func(g): return is_instance_valid(g) and not g.dead)


## The next of a fallen outpost's garrison go down, two in a step at most.
func _lose_heart(delta: float) -> void:
	_rout_t += delta
	var n := 0
	while not _rout.is_empty() and n < 2 and float(_rout[0][0]) <= _rout_t:
		var e = _rout.pop_front()[1]
		if is_instance_valid(e) and not e.dead:
			n += 1
			e.take_hit({"damage": e.hp + 1.0, "kind": "knockdown", "dir": (e.global_position - global_position),
				"force": 3.0, "source": Game.player, "no_finisher": true})


func _add_guard(post: Array, from: Vector3) -> Ally:
	var g := Ally.new()
	g.patient = true
	g.guard_home = true
	g.outpost = self
	g.position = from
	units_root.add_child(g)
	_man_post(g, post)
	guards.append(g)
	return g


func _man_post(g: Ally, post: Array) -> void:
	g.guard_home = true
	g.outpost = self
	g.guard_dir = post[1]
	g.rifleman = post[2]
	g.ring_slot = post[3]
	g.home = global_position + post[0]


static func _alive(list: Array) -> Array:
	return list.filter(func(g): return is_instance_valid(g) and not g.dead)


## Puts `a` (not yet in the battle) at `from`; it runs to `slot` in the ring round the flag and holds it.
func _add_defender(a: Ally, from: Vector3, slot: Vector3) -> Ally:
	a.guard_home = true
	a.outpost = self
	a.wakeful = true   # keeps running even far from the hero
	a.patient = true
	a.position = from
	units_root.add_child(a)
	a.ring_slot = slot
	a.home = global_position + slot
	a.guard_dir = slot.normalized()
	return a


## The first of `slots` (offsets round the flag) that none of `users` holds yet.
func _free_slot(slots: Array, users: Array) -> Vector3:
	for sl in slots:
		if not users.any(func(u): return is_instance_valid(u) and u.ring_slot.distance_to(sl) < 0.5):
			return sl
	return slots[users.size() % slots.size()]


## `n` places round the flag at radius `r`, starting at angle `a0`, each moved clear of props.
func _slots(n: int, r: float, a0: float) -> Array:
	var out: Array = []
	for i in n:
		var a := a0 + TAU * i / n
		out.append(_clear_spot(Vector3(cos(a), 0, sin(a)) * r))
	return out


## Where help from the district comes running from: an open spot 16-24 m out, on the side away from
## the attackers, not right next to one of them and not under the hero's nose.
func _entry_point() -> Vector3:
	var c := Vector3.ZERO
	var n := 0
	for u in Game.units_near(global_position, ALERT_RADIUS + 8.0, Game.TEAM_REGIME):
		if is_instance_valid(u) and not u.dead:
			c += u.global_position
			n += 1
	var away := (global_position - c / n) if n > 0 else Vector3(randf_range(-1, 1), 0, randf_range(-1, 1))
	away.y = 0.0
	away = away.normalized() if away.length() > 0.1 else Vector3.RIGHT
	var pl := Game.player as Node3D
	for i in 16:
		var dir := away.rotated(Vector3.UP, randf_range(-1.0, 1.0) * minf(PI, 0.6 + i * 0.15))
		var p := global_position + dir * randf_range(16.0, 24.0)
		if not Game.level.is_open(p) or Game.nearest_unit(p, 7.0, Game.TEAM_REGIME) != null:
			continue
		if i < 10 and pl and is_instance_valid(pl) and p.distance_to(pl.global_position) < 12.0:
			continue
		return p
	return global_position + _ring(8.0, 12.0)


# --- the district fights for its outpost ------------------------------------------------------

## Called every half second for a liberated outpost: while it is attacked a volunteer runs in about every
## VOLUNTEER_EVERY seconds, and a real attack calls out the militia. After CALM seconds of peace the
## militia go home.
func _district_rises(step: float, attacked: bool) -> void:
	_calm_t = 0.0 if alert else _calm_t + step
	if alert:
		_volunteer_t -= step
		if _volunteer_t <= 0.0:
			_volunteer_t = VOLUNTEER_EVERY * randf_range(0.85, 1.15)
			_send_volunteer()
	elif _calm_t >= 4.0:
		_volunteer_t = VOLUNTEER_EVERY * randf_range(0.85, 1.15)
	if attacked and not militia_up:
		_raise_militia()
	if _calm_t >= CALM:
		_volunteer_said = false
		if militia_up:
			stand_down_militia()


## One fighter from the district comes running: he takes an empty sentry post, or else joins the ring.
func _send_volunteer() -> void:
	if Game.count_team(Game.TEAM_REBEL) >= REBEL_CAP or Game.level == null:
		return
	var posts := _guard_posts()
	guards = _live_guards()
	volunteers = _alive(volunteers)
	var from := _entry_point()
	if guards.size() < posts.size():
		for post in posts:
			var at: Vector3 = global_position + post[0]
			if guards.any(func(g): return g.home.distance_to(at) < 0.5):
				continue
			_add_guard(post, from).wakeful = true
			break
	elif volunteers.size() < VOLUNTEERS_MAX:
		var slot := _free_slot(_slots(VOLUNTEERS_MAX, RING_R, PI / 8.0), volunteers)
		volunteers.append(_add_defender(Ally.new(), from, slot))
	else:
		return
	Fx.dust(from, 0.5)
	if not _volunteer_said:
		_volunteer_said = true
		Game.say("Volunteers from the district are running to %s!" % title, Game.COL_GOOD)
	status_changed.emit(self)


## The freed townspeople near the outpost take up arms: the nearest of them leave the crowd and fight
## as militia; if there are too few about, the rest come out of the houses.
func _raise_militia() -> void:
	militia_up = true
	militia = _alive(militia)
	var want := MILITIA - militia.size()
	if want <= 0 or Game.level == null:
		return
	var civ = Game.battle.get("civilians") if Game.battle else null
	var people: Array = civ.take_up_arms(global_position, MILITIA_RANGE, want) if civ else []
	var slots := _slots(MILITIA, 4.2, 0.3)
	var first := Vector3.INF
	for i in want:
		if Game.count_team(Game.TEAM_REBEL) >= REBEL_CAP:
			break
		var m := Militia.new()
		var from: Vector3
		if i < people.size():
			from = people[i].pos
			if people[i].model in ["worker_a", "worker_b"]:
				m.model_name = "militia_b" if people[i].model == "worker_b" else "militia_a"
		else:
			from = _entry_point()
		Fx.dust(from, 0.6)
		militia.append(_add_defender(m, from, _free_slot(slots, militia)))
		if first == Vector3.INF:
			first = from
	if first != Vector3.INF:
		Sfx.event("rebel_cheer", first + Vector3(0, 1.6, 0))
		Game.say("The workers of the district take up arms to defend %s!" % title, Game.COL_GOOD)
		status_changed.emit(self)


## The fight is over (or lost): the militia put down their tools and are townspeople again.
func stand_down_militia() -> void:
	militia_up = false
	var civ = Game.battle.get("civilians") if Game.battle else null
	for m in _alive(militia):
		Fx.dust(m.global_position, 0.5)
		if civ:
			civ.welcome_back(m.global_position, m.civilian_model())
		m.go_home()
	militia.clear()


## The stage's boss is on the field: up to `n` sentries leave their posts to fight him (the riflemen
## stay on the sandbags, and one sentry always keeps the flag). The camp fills the empty posts again
## once it is quiet. Returns the fighters who set off.
func send_to_boss(n: int) -> Array:
	var out: Array = []
	if team != Game.TEAM_REBEL or contested:
		return out
	var melee := _live_guards().filter(func(g): return not g.rifleman)
	melee.sort_custom(func(a, b): return a.global_position.distance_to(global_position) \
			> b.global_position.distance_to(global_position))
	for g in melee:
		if out.size() >= n or melee.size() - out.size() <= 1:
			break
		guards.erase(g)
		g.outpost = null
		g.guard_home = false
		g.guard_dir = Vector3.ZERO
		g.ring_slot = Vector3.ZERO
		out.append(g)
	if not out.is_empty():
		status_changed.emit(self)
	return out


## A counterattack is coming: up to `n` comrades run over from the nearest other liberated outpost
## (else from the rebels' camp) and hold the ring with the sentries. Returns how many set off.
func call_relief(n: int) -> int:
	relief = relief.filter(func(g): return is_instance_valid(g) and not g.dead)
	var want := n - relief.size()
	if want <= 0 or team != Game.TEAM_REBEL:
		return 0
	var from: Vector3 = Game.level.player_start
	var bd := INF
	if Game.battle and "outposts" in Game.battle:
		for o in Game.battle.outposts:
			if o != self and o.team == Game.TEAM_REBEL and o.global_position.distance_to(global_position) < bd:
				bd = o.global_position.distance_to(global_position)
				from = o.global_position
	var slots := _slots(4, RING_R, 0.0)
	for i in want:
		var at := from + _ring(3.0, 6.0)
		relief.append(_add_defender(Ally.new(), at if Game.level.is_open(at) else from, _free_slot(slots, relief)))
	return want


func _on_unit_died(u: Unit) -> void:
	garrison.erase(u)
	if Game.battle and Game.battle.ended:
		return
	if u == commander:
		_liberate()
		return
	if team != Game.TEAM_REGIME:
		return
	strength = maxi(0, strength - 1)
	status_changed.emit(self)
	if strength <= 0 and not commander_spawned:
		_spawn_commander()


func _spawn_commander() -> void:
	commander_spawned = true
	marked = false
	var p := global_position + _ring(3.0, 5.0)
	commander = _spawn_one(Enemy.Kind.OFFICER, p, true)
	commander.display_name = commander_name
	for i in 3:
		_spawn_one(Enemy.Kind.SHIELD, p + _ring(2.0, 3.5), true)
	Fx.shockwave(p, 4.0, Color(1, 0.2, 0.1), 0.5)
	Sfx.play("alarm", null, -10.0, 1.0, 0.0)
	var taunts := ["You will hang in the square, rebel!", "Hold the line! For the Directorate!",
		"Nobody leaves my post alive!", "Order will be restored!"]
	Game.talk("officer:" + commander_name, taunts.pick_random())
	Game.say("The commander of %s has appeared!" % title, Game.COL_GOLD)
	Game.focus_changed.emit(commander)
	status_changed.emit(self)


func _liberate() -> void:
	team = Game.TEAM_REBEL
	marked = false
	strength = 0
	control = 100.0
	contested = false
	_warned = 0
	if _flag:
		_flag.queue_free()
	_flag = Game.level.place("flag_rebel", global_position, 0.0, false)
	_beacon.light_color = Color(0.35, 0.65, 1.0)
	Fx.shockwave(global_position, 10.0, Color(0.4, 0.7, 1.0), 0.8)
	Fx.fury_burst(global_position + Vector3(0, 1, 0))
	Sfx.play("capture", null, -2.0, 1.0, 0.0)
	Sfx.later(0.9, "rebel_cheer", global_position + Vector3(0, 1.6, 0))
	Game.say("%s has been liberated!" % title, Game.COL_GOOD)
	# the remaining garrison loses heart, one after the other from the flag outwards (all of them in one frame, and the picture halts)
	_rout_t = 0.0
	for e in garrison:
		if is_instance_valid(e) and not e.dead:
			_rout.append([minf(e.global_position.distance_to(global_position) / HOME_R, 1.0) * ROUT + randf() * 0.15, e])
			e.awe_t = 2.0
			e.awe_at = global_position
	_rout.sort_custom(func(x, y): return x[0] < y[0])
	garrison.clear()
	# freed prisoners / defectors join the uprising: some follow the hero, the rest man the sandbags
	for i in 2:
		var a := Ally.new()
		a.position = global_position + _ring(3.0, 7.0)
		a.patient = true
		units_root.add_child(a)
	var sx := -1.0 if global_position.x < 0.0 else 1.0
	var posts := _guard_posts()
	guards = _live_guards()
	for i in range(guards.size(), posts.size()):
		_add_guard(posts[i], global_position + _ring(3.0, 6.0))
	quiet_t = 0.0
	if not is_instance_valid(_post_flag):
		_post_flag = Game.level.place("flag_rebel", global_position + Vector3(-sx * 12.4, 0, 0), 90.0 * sx, false)
		_post_flag.scale = Vector3(0.7, 0.7, 0.7)
	for h in Game.heroes():
		if not h.dead and not h.fallen:
			h.heal(h.max_hp * 0.25)
			h.add_fury(35.0)
	status_changed.emit(self)
	captured.emit(self)


## Weighs the troops around a liberated outpost. Officers count triple, a hero four times;
## dogs don't take ground. The more the Directorate outnumbers the defenders, the faster the
## hold drains (about 80 s for a one-soldier edge, 10 s for a big one); it recovers when they
## are driven off.
func _hold(delta: float) -> void:
	_contest_t -= delta
	if _contest_t > 0.0:
		return
	_contest_t = CONTEST_STEP
	if Game.cinematic or (Game.battle and Game.battle.ended):
		return
	var foes := 0.0
	var friends := 0.0
	var n_foes := 0
	for u in Game.units_near(global_position, CONTEST_RADIUS):
		if not is_instance_valid(u) or u.dead:   # far-off (dormant) troops count too
			continue
		if u.team == Game.TEAM_REGIME and u is Enemy:
			var e := u as Enemy
			if e.passive > 0 or e.kind == Enemy.Kind.DOG or e.ground_y > 1.0:
				continue
			foes += 3.0 if (e.kind == Enemy.Kind.OFFICER or e.named) else 1.0
			n_foes += 1
		elif u.team == Game.TEAM_REBEL:
			friends += 4.0 if u is Player else (Militia.HOLD_WEIGHT if u is Militia else 1.0)
	attackers = n_foes
	var can: bool = Game.battle == null or not Game.battle.has_method("can_retake") or Game.battle.can_retake(self)
	var net := foes - friends
	var before := control
	var was := contested
	contested = can and n_foes > 0 and net > 0.0
	if contested:
		control -= clampf(net, 1.0, 8.0) * 1.2 * CONTEST_STEP
	else:
		control = minf(100.0, control + (6.0 if n_foes == 0 else 2.0) * CONTEST_STEP)
	if contested and _warned == 0 and control < 95.0:
		_warned = 1
		Sfx.play("alarm", null, -10.0, 1.1, 0.0)
		Game.say("The Directorate is retaking %s! Drive them off!" % title, Game.COL_BAD)
	elif contested and _warned == 1 and control < 40.0:
		_warned = 2
		Game.say("%s is about to fall!" % title, Game.COL_BAD)
	elif not contested and control >= 100.0:
		_warned = 0
	if control <= 0.0:
		var squad: Array = []
		for u in Game.units_near(global_position, CONTEST_RADIUS + 6.0, Game.TEAM_REGIME):
			if u is Enemy and not u.dead and (u as Enemy).passive == 0:
				squad.append(u)
		recapture(squad)
		lost.emit(self)
		return
	if was != contested or int(before) != int(control):
		status_changed.emit(self)


## A Directorate counterattack has retaken the outpost: the regime's flag goes
## back up and the attackers become its new garrison.
func recapture(squad: Array) -> void:
	team = Game.TEAM_REGIME
	control = 0.0
	contested = false
	attackers = 0
	_warned = 0
	strength = maxi(8, strength_max / 2)
	commander_spawned = false
	_marked_said = false
	quiet_t = 0.0
	commander = null
	if _flag:
		_flag.queue_free()
	_flag = Game.level.place("flag_regime", global_position, 0.0, false)
	_beacon.light_color = Color(1.0, 0.15, 0.1)
	if is_instance_valid(_post_flag):
		_post_flag.queue_free()
	_post_flag = null
	Game.level.occupy_area(global_position, 42.0)
	Fx.shockwave(global_position, 10.0, Color(1.0, 0.2, 0.1), 0.8)
	Sfx.play("alarm", null, -6.0, 0.8, 0.0)
	# the surviving defenders fall back to the hero; the militia run home
	for g in guards + relief + volunteers:
		if is_instance_valid(g) and not g.dead:
			g.guard_home = false
			g.outpost = null
			g.rifleman = false
	guards.clear()
	relief.clear()
	volunteers.clear()
	stand_down_militia()
	_volunteer_said = false
	alert = false
	for e in squad:
		if is_instance_valid(e) and not e.dead and not e in garrison:
			e.outpost = self
			e.home = global_position + _ring(4.0, 11.0)
			garrison.append(e)
			if not e.died.is_connected(_on_unit_died):
				e.died.connect(_on_unit_died)
	status_changed.emit(self)
