extends FighterKit
## Halina Mur, "the Wall".
## Perfect Block: a guard raised in the last moment before a blow lands throws it back, even one that flashed red.
## Cover: her shield keeps fire and blasts off her, and every blow from the front off the rebels behind her.
## Battering Ram: soldiers in the way are pushed along in front of the shield. Shield Throw: FlyingShield.
## Shield Wall (Fury): six comrades with captured shields form up beside her, advance with her and stay a while.

const PERFECT := 0.27           # seconds after the guard goes up in which a blow is thrown back
const REST := 0.35              # a guard raised again sooner than this is only a guard (no hammering the button)
const COVER := 7.5              # metres behind her in which rebels are safe
const RAM := Vector2(0.24, 1.12)        # when in the Battering Ram she runs (seconds)
const RAM_SPEED := 10.6
const RAM_LOAD := 14            # how many the shield can push along
const WALL := 6                 # comrades in the Shield Wall
const WALL_STAY := 24.0         # seconds they stay afterwards

var _lowered := -10.0           # Game.battle_time when the guard last went down
var _sharp := false             # this guard can still turn out perfect
var _slow_at := -10.0
var _load: Array = []           # Battering Ram: [unit, place in front of her (right, forward)]
var _shield: FlyingShield
var _wall: Array = []           # Shield Wall: the comrades beside her while the Fury lasts
var _fire_t := 0.0


func _init() -> void:
	guard_walk = 0.46
	chip_scale = 0.5


func brings() -> Array:
	return ["rebel_shield_a", "rebel_shield_b"]


func tick(delta: float) -> void:
	_fire_t -= delta
	if p.state == Unit.State.GUARD:
		_lowered = Game.battle_time
	if not _load.is_empty():
		_push_load(delta)
	if not _wall.is_empty():
		_hold_wall(delta)


# --- the guard ---------------------------------------------------------------------------------------------------

func guard_up() -> void:
	_sharp = Game.battle_time - _lowered > REST or p._counter_t > 0.0


func block(h: Dictionary, dir: Vector3) -> int:
	if p.state != Unit.State.GUARD or p.forward().dot(-dir) < 0.12:
		return 0
	if _sharp and p.state_time <= PERFECT:
		_throw_back(h, dir)
		return 1
	if String(h.get("kind", "")) == "blast" and not h.get("unblockable", false):
		p.chip(float(h.get("damage", 10.0)) * 0.2)
		p.guard_shock(dir, true)
		return 1
	return 0


## Flames lick round the shield and do nothing while she holds it against them.
func hurt(h: Dictionary) -> bool:
	if String(h.get("kind", "")) != "burn" or p.state != Unit.State.GUARD or not h.get("source") is Enemy:
		return true
	var dir: Vector3 = h.get("dir", Vector3.ZERO)
	if p.forward().dot(-dir) < 0.12:
		return true
	if _fire_t <= 0.0:
		_fire_t = 0.25
		Fx.hit_spark(_face(), Color(1.0, 0.55, 0.2), false, p.forward())
	return false


func shelters(u: Unit, dir: Vector3) -> bool:
	if p.state != Unit.State.GUARD and not (p.state == Unit.State.ATTACK and p.attack_name in ["musou", "charge2"]):
		return false
	var fwd := p.forward()
	var rel := u.global_position - p.global_position
	rel.y = 0.0
	return rel.length() < COVER and rel.dot(fwd) < 0.4 and dir.dot(fwd) < -0.15


## The middle of the shield's face.
func _face() -> Vector3:
	return p.global_position + p.forward() * 0.75 + Vector3(0, 1.2, 0)


func _throw_back(h: Dictionary, _dir: Vector3) -> void:
	var fwd := p.forward()
	var at := _face()
	var src = h.get("source")
	p.guard_shock(-fwd, false)
	p.play("parry", 0.03, 1.0, true)
	p._guard_hit_t = p.anim_length("parry")
	p._counter_t = Player.COUNTER_WINDOW + 0.5
	p.add_fury(8.0)
	Fx.crit_burst(at)
	Fx.shockwave(p.global_position + fwd * 0.7, 3.4, Color(1.0, 0.86, 0.55), 0.3)
	Fx.flash_light(at, Color(1.0, 0.85, 0.55), 4.0, 7.0, 0.2)
	Sfx.event("perfect_block", at, 0.0, 1.0, true)
	Game.shake(0.3)
	Game.rumble(0.4, 0.9, 0.16)
	if Game.clock() - _slow_at > 1.6:
		_slow_at = Game.clock()
		Game.slowmo(0.3, 0.38)
		Game.say("Perfect block!", Game.COL_GOLD)
	else:
		Game.hitstop(0.06, 0.08)
	var bullet: bool = String(h.get("kind", "")) == "bullet" or src is Enemy and (src as Enemy).kind == Enemy.Kind.SNIPER
	if bullet and src is Unit and is_instance_valid(src) and not src.dead:
		_send_back(src, at)
	# whoever struck her, and whoever stands beside them, takes the force of the blow
	for u in Game.units_near(p.global_position + fwd * 1.5, 3.0, Game.TEAM_REGIME):
		var e := u as Enemy
		if e == null or e.dead or p.flat_to(e.global_position).dot(fwd) < -0.2:
			continue
		var away := p.flat_to(e.global_position).normalized()
		var dmg := (62.0 if e == src else 24.0) * p.atk_mult
		if e.kind == Enemy.Kind.BOSS:
			if e == src:
				e.poise += 160.0
				p.hit_one(e, {"damage": dmg * 1.4, "kind": "heavy", "dir": away, "force": 3.0, "guard_break": true})
				if e.poise >= e.poise_max and not e.dead and not e.broken:
					e.poise = e.poise_max * 1.7       # off balance for good, in the middle of the blow
					e._react("heavy", away, {"damage": 0.0, "force": 3.0})
		elif e.named or e.kind == Enemy.Kind.MOUNTED:
			p.hit_one(e, {"damage": dmg, "kind": "heavy", "dir": away, "force": 7.0, "guard_break": true})
			if not e.dead and e.state == Unit.State.HIT:
				e._stun = 1.5   # wide open
		else:
			p.hit_one(e, {"damage": dmg, "kind": "knockdown", "dir": away, "force": 9.0, "guard_break": true})


## The bullet goes back the way it came.
func _send_back(shooter: Unit, at: Vector3) -> void:
	var b := Projectile.new()
	b.team = p.team
	b.damage = 85.0 * p.atk_mult
	b.kind = "heavy"
	b.source = p
	p.get_parent().add_child(b)
	var chest := shooter.global_position + Vector3(0, 1.1, 0)
	b.launch(at, (chest - at).normalized() * 85.0)


# --- Battering Ram -------------------------------------------------------------------------------------------------

func control(n: String, t: float, delta: float) -> bool:
	match n:
		"charge2":
			if t > RAM.x and t < RAM.y:
				var k := smoothstep(RAM.x, RAM.x + 0.16, t) * (1.0 - smoothstep(RAM.y - 0.12, RAM.y, t))
				if p._wish.length() > 0.2:
					p.face(p._wish, 2.6, delta)
				p.extra_vel = p.forward() * RAM_SPEED * k
			return true
		"musou":
			var adv := t > 1.0 and t < 2.1
			p.extra_vel = p.forward() * 4.4 if adv else Vector3.ZERO
			if p._wish.length() > 0.2:
				p.face(p._wish, 2.2, delta)
			return true
	return false


## Those on the shield are carried along with her: each keeps a place in front of it.
func _push_load(delta: float) -> void:
	var fwd := p.forward()
	var right := Vector3.UP.cross(fwd)
	for l in _load.duplicate():
		var u: Unit = l[0] if is_instance_valid(l[0]) else null
		if u == null or u.dead or u.broken:
			_load.erase(l)
			continue
		var to: Vector3 = p.global_position + fwd * float(l[1].y) + right * float(l[1].x)
		var gap := u.flat_to(to)
		if gap.length() > 3.2:
			_load.erase(l)   # lost round a corner
			continue
		u.knock = p.extra_vel + (gap / maxf(delta, 0.001) * 0.18).limit_length(9.0)
		if u.state == Unit.State.HIT:
			u._stun = maxf(u._stun, 0.18)


func _pick_up() -> void:
	var fwd := p.forward()
	var right := Vector3.UP.cross(fwd)
	for u in Game.units_near(p.global_position + fwd * 1.3, 2.4, Game.TEAM_REGIME):
		var e := u as Enemy
		if _load.size() >= RAM_LOAD:
			return
		if e == null or e.dead or e.broken or e.kind in [Enemy.Kind.BOSS, Enemy.Kind.MOUNTED, Enemy.Kind.GUNNER] \
				or not e.state in [Unit.State.HIT, Unit.State.DOWN, Unit.State.AIR] \
				or _load.any(func(l): return l[0] == e):
			continue
		var row := _load.size() / 5
		_load.append([e, Vector2(clampf(p.flat_to(e.global_position).dot(right), -1.25, 1.25), 1.15 + 0.4 * row)])


func special(n: String, i: int, hit: Dictionary) -> bool:
	match String(hit.special):
		"ram":
			p.strike(n, hit)
			_pick_up()
			Fx.dust(p.global_position - p.forward() * 0.3, 0.7)
			return true
		"ram_end":
			_load.clear()
			p.strike(n, hit)
			return true
		"throw":
			_shield = FlyingShield.launch(p, n, hit, anim_hit(p.model_name, n, 1) - anim_hit(p.model_name, n, 0))
			Sfx.event("shield_throw", _face(), 0.0, 1.0, true)
			return true
		"catch":
			Fx.hit_spark(_face(), Color(1.0, 0.9, 0.7), false)
			Sfx.event("shield_catch", _face(), 0.0, 1.0, true)
			Game.shake(0.1)
			return true
		"beat", "muster":
			Sfx.event("shield_beat", _face(), 0.0, 1.0 + 0.03 * i, true)
			Fx.hit_spark(_face(), Color(1.0, 0.85, 0.6), false)
			Game.shake(0.12)
			if String(hit.special) == "muster":
				_muster(i)
			else:
				_look_here()
			return true
		"make_way":
			_make_way(n, hit)
			return true
		"advance":
			p.strike(n, hit)
			for w in _wall:
				if is_instance_valid(w):
					w.shove()
			var at := p.global_position + p.forward() * 1.6
			Fx.shockwave(at, 5.0, Color(1.0, 0.35, 0.18), 0.3)
			Fx.dust(at, 1.4)
			return true
	return false


# --- Make Way -------------------------------------------------------------------------------------------------------

## Baton on steel: everybody within earshot turns round, and the nearer ones flinch.
func _look_here() -> void:
	Enemy.spread_fear(p.global_position + p.forward() * 3.0, 16.0)
	for u in Game.units_near(p.global_position, 14.0, Game.TEAM_REGIME):
		var e := u as Enemy
		if e and not e.dead and e.state in [Unit.State.IDLE, Unit.State.MOVE]:
			e.face_now(e.flat_to(p.global_position))
			if not e.aggro:
				e.alert()


func _make_way(n: String, hit: Dictionary) -> void:
	p.strike(n, hit)
	var fwd := p.forward()
	for k in 3:
		var at := p.global_position + fwd * (1.8 + k * 2.2)
		Fx.shockwave(at, 2.4 + k * 1.1, Color(1.0, 0.75, 0.42), 0.3 + 0.06 * k)
		Fx.dust(at, 1.2 + 0.3 * k)
	Sfx.event("shockwave", _face(), 2.0, 0.85, true)
	Game.shake(0.5)


# --- Shield Wall ------------------------------------------------------------------------------------------------------

## With every beat two more comrades step up beside her.
func _muster(i: int) -> void:
	for side in [-1.0, 1.0]:
		var k := i * 2 + (0 if side < 0.0 else 1)
		if k >= WALL:
			continue
		var h := Helper.recruit("rebel_shield", WALL_STAY)
		h.line = p
		h.line_at = Vector2(side * (1.25 + 1.12 * i), -0.18 * i)
		h.position = h.line_pos() - p.forward() * 2.6
		p.get_parent().add_child(h)
		h.face_now(p.forward())
		_wall.append(h)
		Fx.dust(h.global_position, 0.8)


func _hold_wall(_delta: float) -> void:
	if p.state == Unit.State.ATTACK and p.attack_name == "musou":
		return
	for w in _wall:
		if is_instance_valid(w):
			w.line = null    # the wall breaks up: from here on each fights for themselves
	_wall.clear()


func ended(n: String) -> void:
	if n == "charge2":
		_load.clear()
	elif n == "charge4" and is_instance_valid(_shield):
		_shield.queue_free()     # knocked out of the throw: it is back on her arm at once


func died() -> void:
	_load.clear()
	_hold_wall(0.0)
