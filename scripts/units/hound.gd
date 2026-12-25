class_name Hound
extends Helper
## A dog on the uprising's side.
##
## Nine never leaves the Houndmaster: she runs at his left, sits down when he stands, goes for whoever comes close to him and
## does what he tells her (hold, fetch). Nobody can kill her: when she has had enough she lies down, and a little later she
## is back. The dogs of his pack hunt on their own for a while and then run home.

enum Order { FREE, HOLD, FETCH, REST, SIT }

const HEEL := Vector2(1.05, -0.45)      # her place: metres to his left and ahead of him
const GUARD_R := 7.5            # she goes for enemies this close to him ...
const LEASH := 13.0             # ... and never follows one farther from him than this
const HUNT_R := 17.0            # how far the pack ranges
const RUN := 11.0               # metres per second at a gallop
const DART := 15.5              # ... and when he has given her an order
const REACH := 2.1              # from here she leaps
const LEAP := 9.5
const REST_TIME := 11.0         # how long she lies there when she has had enough
const PIN_TIME := 4.0           # how long she holds somebody down ...
const PIN_ELITE := 2.4          # ... or a duelist
const HANG_TIME := 2.6          # ... and how long she hangs on to a boss's coat
const HELD := 1.35              # what a blow at somebody she holds is worth
const FAR := 13.0               # how far ahead she runs when she is sent to fetch

var master: Player
var nine := false
var order := Order.FREE
var quarry: Unit                # whom she holds, or has been told to
var bite := 24.0
var _bite_cd := 0.0
var _look := 0.0
var _hold_t := -1.0             # how long she has held them, or -1 on the way there
var _chase := 0.0               # how long she has been after them
var _hanging := false           # a big one: she only hangs on to them
var _scale := 1.0               # their own damage_scale
var _snap := 0.0
var _goal := Vector3.ZERO       # Fetch: where she turns round
var _back := false
var _find := ""                 # ... what she has found, or is to find
var _lying: Pickup              # ... what lies there already
var _mouth: Node3D
var _ran := {}                  # ... whom she has knocked over on the way
var _run_hit := {}
var _run_dmg := 1.0
var _still := 0.0
var _howl := 0.0
var _lost := 0.0


static func create(who: Player, model: String) -> Hound:
	var d := Hound.new()
	d.master = who
	d.model_name = model if ResourceLoader.exists("res://assets/models/%s.glb" % model) else "dog"
	d.max_hp = 170.0
	d.move_speed = RUN * randf_range(0.93, 1.03)
	d.bite = 24.0 * who.atk_mult
	d.size_spread = 0.05
	d.radius = 0.35
	d.weight = 0.6
	d.sturdy = 0.6
	d.damage_scale = d.sturdy
	d.stay = 20.0
	d.lean_scale = 0.6
	d.think_every = 1    # quick as she is
	return d


## Radek's own.
static func create_nine(who: Player) -> Hound:
	var d := create(who, "nine")
	d.nine = true
	d.companion = true
	d.display_name = "Nine"
	d.max_hp = 460.0
	d.move_speed = RUN
	d.size_spread = 0.0
	d.weight = 0.3       # he never stumbles over her
	d.wakeful = true
	return d


func _make_shape() -> CollisionShape3D:
	var shape := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.28
	cap.height = 0.9
	shape.shape = cap
	shape.position.y = 0.48
	return shape


## Where she walks.
func heel() -> Vector3:
	var fwd := master.forward()
	return master.global_position + Vector3.UP.cross(fwd) * HEEL.x + fwd * HEEL.y


func resting() -> bool:
	return order == Order.REST


func busy() -> bool:
	return order in [Order.HOLD, Order.FETCH, Order.REST]


# --- every frame ---------------------------------------------------------------------------------------------------

func _tick(delta: float) -> void:
	move_dir = Vector3.ZERO
	if not is_instance_valid(master):
		if not _going:
			leave()
		_run_off(delta)
		return
	_bite_cd -= delta
	if order == Order.REST:
		return
	if order == Order.SIT:
		_sit(delta)
		return
	if _awed(delta):
		_let_go()
		return
	if not nine:
		stay -= delta
		if stay <= 0.0 and not _going:
			leave()
		if _going and state in [State.IDLE, State.MOVE]:
			_run_off(delta)
			return
	if _howl > 0.0:
		_howl -= delta
		return
	if order == Order.HOLD:
		_holding_them(delta)
		return
	if state == State.ATTACK:
		_leaping(delta)
		return
	if not state in [State.IDLE, State.MOVE]:
		return
	if order == Order.FETCH:
		_fetching(delta)
		return
	_look -= delta
	if _look <= 0.0:
		_look = randf_range(0.2, 0.35)
		_choose_target()
	if target != null and is_instance_valid(target) and not target.dead:
		_still = 0.0
		_hunt(delta)
	elif nine:
		_at_heel(delta)
	else:
		_range(delta)


## Whoever comes too close to him first, above all the ones behind his back; the pack takes whoever is nearest.
func _choose_target() -> void:
	var c := master.global_position
	if nine and flat_to(c).length() > LEASH:
		target = null
		return
	var best: Unit = null
	var best_s := INF
	var marked := master.lock_target if is_instance_valid(master.lock_target) else null
	for u in Game.units_near(c, GUARD_R if nine else HUNT_R, Game.TEAM_REGIME):
		var e := u as Enemy
		if e == null or e.dead or e.broken or e.passive > 0 or e.ground_y > 1.0 or e.kind == Enemy.Kind.DOG or e is MountedPolice:
			continue
		var d := global_position.distance_to(e.global_position)
		var s := d
		if nine:
			var to := master.flat_to(e.global_position)
			s = to.length() * 0.8 + d * 0.5
			if e.state == State.ATTACK and e.target == master:
				s -= 3.0
			if master.forward().dot(to.normalized()) < -0.1:
				s -= 1.5
		else:
			for h in Helper.all:
				if h != self and is_instance_valid(h) and h is Hound and h.target == e:
					s += 4.0
		if e == marked:
			s -= 2.5
		if e == target:
			s -= 1.0
		if e.state == State.DOWN:
			s += 3.0
		if s < best_s and Game.level.line_clear(global_position, e.global_position):
			best_s = s
			best = e
	target = best


func _hunt(delta: float) -> void:
	var to := flat_to(target.global_position)
	var d := to.length()
	if d > REACH + target.radius:
		_run_to(target.global_position, move_speed, delta)
		return
	face(to, 12.0, delta)
	if _bite_cd <= 0.0:
		face_now(to)
		start_attack("attack", 1.3)
		_bite_cd = randf_range(1.0, 1.6)
		if randf() < 0.35:
			Sfx.event("nine_bark" if nine else "pack_bark", global_position + Vector3(0, 0.7, 0), -5.0, 1.0 if nine else randf_range(0.85, 1.0))
	else:                                        # round them, out of the way of the next blow
		var side := to.normalized().cross(Vector3.UP) * (1.0 if get_instance_id() % 2 == 0 else -1.0)
		move_dir = (side * 0.35 - to.normalized() * (0.25 if d < 1.7 else 0.0))
		_gait(move_dir.length() * move_speed)


func _leaping(delta: float) -> void:
	extra_vel = Vector3.ZERO
	var t := attack_t()
	var hit := float(attack_hits[0]) if attack_hits.size() > 0 else 0.35
	if t > hit - 0.22 and t < hit + 0.03:
		var gap := flat_to(target.global_position).length() - 0.9 if is_instance_valid(target) and target != null else 9.0
		extra_vel = forward() * clampf(gap * 7.0, 0.0, LEAP)
	elif t < hit - 0.2 and is_instance_valid(target) and target != null:
		face(flat_to(target.global_position), 9.0, delta)


func _on_attack_hit(_n: String, _i: int) -> void:
	extra_vel = Vector3.ZERO
	var at := global_position + forward() * 0.9
	var hurt := 0
	if nine:                                     # her bites are his blows
		var u := target if is_instance_valid(target) and target != null and not target.dead \
				and flat_to(target.global_position).length() < 1.9 + target.radius else null
		if u:
			hurt = 1 if master.hit_one(u, {"damage": bite * 1.35, "kind": "light", "force": 2.5, "dir": forward(),
					"with": "teeth"}, Color(1.0, 0.55, 0.4)) > 0 else 0
	else:
		hurt = Combat.melee(self, {"radius": 1.6, "arc": 120, "offset": 0.7, "damage": bite, "kind": "light", "force": 2.5,
			"spark": Color(1.0, 0.55, 0.4)})
	if hurt > 0:
		Sfx.event("hit_blunt", at + Vector3(0, 0.9, 0), -7.0, 1.25)


# --- getting about ---------------------------------------------------------------------------------------------------

## Runs there, round whatever stands in the way.
func _run_to(goal: Vector3, speed: float, delta: float) -> void:
	nav_move(goal, speed / move_speed, delta)
	face(move_dir, 13.0, delta)
	_gait(move_dir.length() * move_speed)


## Trot or gallop, in step with the ground.
func _gait(speed: float) -> void:
	if speed < 0.25:
		state = State.IDLE
		play("idle", 0.2)
		return
	state = State.MOVE
	if speed < 4.6:
		play("trot", 0.16, clampf(speed / 2.3, 0.6, 1.9))
	else:
		play("run", 0.14, clampf(speed / 7.2, 0.75, 1.75))


func _at_heel(delta: float) -> void:
	var goal := heel()
	var to := flat_to(goal)
	var d := to.length()
	var his := Vector3(master.velocity.x, 0.0, master.velocity.z)
	var quiet := his.length() < 0.6 and master.state in [State.IDLE, State.GUARD]
	if d > 40.0 or _lost > 5.0:                   # shut out somewhere: she finds a way when nobody looks
		global_position = goal if Game.level == null or Game.level.line_clear(master.global_position, goal) else master.global_position
		_lost = 0.0
		return
	_lost = _lost + delta if d > 14.0 else 0.0
	if d > 5.0 or d > 1.6 and Game.level != null and not Game.level.line_clear(global_position, goal):
		_still = 0.0
		_run_to(goal, minf(move_speed * 1.15, his.length() + 3.0 + d), delta)
		return
	if quiet and d < 0.75:
		_still += delta
		face(master.forward(), 5.0, delta)
		state = State.IDLE
		play("sit" if _still > 2.2 else "idle", 0.35 if _still > 2.2 else 0.2)
		return
	if quiet and cur_anim == "sit" and d < 1.8:   # he only shifted his feet
		face(to if d > 1.0 else master.forward(), 3.0, delta)
		return
	_still = 0.0
	var v := his + to * 3.2
	v = v.limit_length(move_speed * 1.15)
	if his.length() < 0.6:
		v = v.limit_length(3.4)
	move_dir = v / move_speed
	face(v if v.length() > 1.0 else master.forward(), 9.0, delta)
	_gait(v.length())


## The pack without prey: round him, sniffing.
func _range(delta: float) -> void:
	var a := float(get_instance_id() % 628) * 0.01 + Game.battle_time * 0.25
	var goal := master.global_position + Vector3(cos(a), 0.0, sin(a)) * 3.6
	var d := flat_to(goal).length()
	if d > 1.2:
		_run_to(goal, clampf(d * 1.8, 2.0, move_speed), delta)
	else:
		_gait(0.0)


## Beside him when the battle is won: she sits, and he scratches her neck.
func sit_by(at: Vector3, dir: Vector3) -> void:
	_let_go()
	_drop()
	order = Order.SIT
	scripted = true
	invuln = true
	_goal = at
	_flee_look = dir


## Up again, and on with it: he is back on his feet (Duo).
func come_along() -> void:
	if order != Order.SIT:
		return
	order = Order.FREE
	scripted = false
	invuln = false


var _flee_look := Vector3.FORWARD


func _sit(delta: float) -> void:
	if state in [State.DOWN, State.GETUP, State.AIR, State.HIT]:
		return
	var to := flat_to(_goal)
	if to.length() > 0.12:
		move_dir = to * minf(3.0, 7.0 / maxf(to.length(), 0.01)) / move_speed
		face(to if to.length() > 0.5 else _flee_look, 10.0, delta)
		_gait(move_dir.length() * move_speed)
		return
	face(_flee_look, 6.0, delta)
	state = State.IDLE
	play("sit", 0.3)


## One long howl beside him: the others answer.
func howl() -> void:
	if order == Order.REST or dead:
		return
	_let_go()
	order = Order.FREE
	if state in [State.IDLE, State.MOVE, State.ATTACK]:
		extra_vel = Vector3.ZERO
		state = State.IDLE
		_howl = anim_length("howl") * 0.9
		play("howl", 0.15, 1.0, true)


## A finisher has a stand-in for her: until it is over she is out of the picture ...
func step_out() -> void:
	_let_go()
	_drop()
	_interrupt()
	target = null
	puppet = true
	visible = false


## ... and then she stands where it leaves her, back on her feet even if she lay there hurt before.
func step_in(at: Vector3, yaw: float) -> void:
	puppet = false
	visible = true
	global_position = Vector3(at.x, ground_y, at.z)
	rotation.y = yaw
	_tick_from = global_position
	_tick_yaw = yaw
	vy = 0.0
	knock = Vector3.ZERO
	state = State.IDLE
	state_time = 0.0
	play("idle", 0.0)


# --- "Nine, hold!" -----------------------------------------------------------------------------------------------------

func hold_on(u: Unit) -> void:
	if order == Order.REST or dead:
		return
	_let_go()
	_drop()
	order = Order.HOLD
	quarry = u
	_hold_t = -1.0
	_chase = 0.0
	if state == State.ATTACK or state == State.HIT:
		_to_idle()


## Only bites, but them first.
func go_for(u: Unit) -> void:
	if order == Order.FREE and not dead:
		target = u
		_look = 1.5


func _holding_them(delta: float) -> void:
	var u := quarry
	if u == null or not is_instance_valid(u) or u.dead or u.broken or not nine and _going:
		_let_go()
		return
	if _hold_t < 0.0:                            # on her way
		_chase += delta
		if _chase > 3.5 or not state in [State.IDLE, State.MOVE]:
			if _chase > 3.5 or state in [State.DOWN, State.AIR]:
				_let_go()
			return
		var to := flat_to(u.global_position)
		if to.length() > 1.5 + u.radius or not FighterKit.clear(global_position + Vector3(0, 0.6, 0), u.global_position + Vector3(0, 0.6, 0)):
			_run_to(u.global_position, DART, delta)
		else:
			_seize(u, to)
		return
	_hold_t += delta
	extra_vel = Vector3.ZERO
	if _hanging:
		var side := u.global_position - global_position
		var gap := flat_to(u.global_position).length() - (0.75 + u.radius)
		move_dir = side.normalized() * clampf(gap * 5.0, -1.0, 1.0) * 1.2
		move_dir.y = 0.0
		face(side, 12.0, delta)
		state = State.IDLE
		play("tug", 0.15)
	else:
		if u.state != State.DOWN:                 # somebody has thrown them up in the air
			_let_go()
			return
		u.state_time = minf(u.state_time, u.down_duration * 0.5 if u.down_duration > 1.2 else 0.5)
		var place := _beside(u)
		global_position = global_position.lerp(Vector3(place.x, 0.0, place.z), minf(1.0, delta * 16.0))
		face(_chest(u) - global_position, 16.0, delta)
		state = State.IDLE
		play("pin", 0.12)
	_snap -= delta
	if _snap <= 0.0:
		_snap = 0.5
		master.hit_one(u, {"damage": bite * (0.8 if _hanging else 0.45), "kind": "burn", "force": 0.0, "dir": forward()},
				Color(1.0, 0.5, 0.35))
		if randf() < 0.4:
			Sfx.event("nine_growl", global_position + Vector3(0, 0.6, 0), 0.0)
	var most := HANG_TIME if _hanging else (PIN_ELITE if u is Enemy and (u as Enemy).kind == Enemy.Kind.DUELIST else PIN_TIME)
	if _hold_t > most:
		_let_go()


## She has them: a man goes down on his back, somebody bigger has a dog on his coat.
func _seize(u: Unit, to: Vector3) -> void:
	_hanging = u.super_armor or u.weight > 5.0 or not u is Enemy or u.ground_y > 1.0
	face_now(to)
	_hold_t = 0.0
	_snap = 0.35
	Sfx.event("nine_growl", global_position + Vector3(0, 0.6, 0), 3.0, 1.0, true)
	if _hanging:
		if u is Enemy:                           # with a dog on his arm he can't strike for a moment
			var e := u as Enemy
			e.cooldown = maxf(e.cooldown, 0.0) + 1.3
		return
	master.hit_one(u, {"damage": bite * 1.6, "kind": "knockdown", "force": 1.0, "dir": forward(), "guard_break": true,
		"unblockable": true, "with": "teeth"}, Color(1.0, 0.6, 0.4))
	if u.dead or u.state != State.DOWN:
		_let_go()
		return
	_scale = u.damage_scale
	u.damage_scale = _scale * HELD
	Fx.dust(u.global_position, 0.7)
	Game.shake(0.12)


func _chest(u: Unit) -> Vector3:
	return u.global_position - u.forward() * 0.95


## Beside the one who lies there, on the side she came from.
func _beside(u: Unit) -> Vector3:
	var side := Vector3.UP.cross(u.forward())
	var c := _chest(u)
	return c + side * 0.44 * (1.0 if side.dot(global_position - c) >= 0.0 else -1.0)


func _let_go() -> void:
	if order != Order.HOLD:
		return
	order = Order.FREE
	var u := quarry
	quarry = null
	if _hold_t >= 0.0 and not _hanging and u != null and is_instance_valid(u) and not u.dead:
		u.damage_scale = _scale
		if u.state == State.DOWN:
			u.state_time = maxf(u.state_time, u.down_duration - 0.25)
	_hold_t = -1.0
	_hanging = false
	_bite_cd = 0.6


## Whom she is holding down (or hanging on to) right now.
func held() -> Unit:
	return quarry if order == Order.HOLD and _hold_t >= 0.0 else null


# --- "Nine, fetch!" ----------------------------------------------------------------------------------------------------

## Off through the crowd the way he points, and back. `lying`: something that lies there already; `find`: what she comes
## back with if there is nothing ("": only a run).
func fetch(dir: Vector3, hit: Dictionary, power: float, lying: Pickup, find: String) -> void:
	if order == Order.REST or dead:
		return
	_let_go()
	_drop()
	order = Order.FETCH
	_back = false
	_ran = {}
	_run_hit = hit
	_run_dmg = power
	_lying = lying
	_find = find
	_chase = 0.0
	if state == State.ATTACK or state == State.HIT:
		_to_idle()
	if lying != null:
		_goal = lying.global_position
		return
	_goal = global_position + dir * FAR
	var from := global_position + Vector3(0, 0.6, 0)
	var w := FighterKit.wall(from, _goal + Vector3(0, 0.6, 0))
	if w != Vector3.INF:
		_goal = Vector3(w.x, 0.0, w.z) - dir * 1.0


func _fetching(delta: float) -> void:
	_chase += delta
	var goal := master.global_position if _back else _goal
	var d := flat_to(goal).length()
	if not _back:
		if d < 1.0 or _chase > 2.6:
			_turn_round()
			return
	elif d < 1.5 or _chase > 8.0:
		_give()
		return
	_run_to(goal, DART, delta)
	# straight through their legs
	var n := Combat.melee(master, {"center": global_position, "radius": 1.05, "arc": 360, "skip": _ran, "dir": forward(),
		"damage": float(_run_hit.get("damage", 60.0)) * _run_dmg, "kind": String(_run_hit.get("kind", "knockdown")),
		"force": float(_run_hit.get("force", 4.0)), "guard_break": true, "with": "teeth",
		"spark": Color(1.0, 0.7, 0.45)})
	if n > 0:
		for k in n:
			Game.add_hit()
		master.add_fury(0.5 * n)
		Sfx.event("hit_blunt", global_position + Vector3(0, 0.8, 0), -3.0, 1.1, true)
		Fx.dust(global_position, 0.5)


func _turn_round() -> void:
	_back = true
	_chase = 0.0
	_ran = {}
	var kind := ""
	if _lying != null and is_instance_valid(_lying) and _lying._taken < 0.0 \
			and flat_to(_lying.global_position).length() < 2.0:
		kind = _lying.kind
		_lying.queue_free()
	elif _find != "":
		kind = _find
	_lying = null
	_find = ""
	if kind != "":
		_carry(kind)
		Sfx.event("nine_bark", global_position + Vector3(0, 0.7, 0), -4.0, 1.1)


## Between her teeth.
func _carry(kind: String) -> void:
	_drop()
	if skeleton == null:
		return
	var ba := BoneAttachment3D.new()
	ba.bone_name = "jaw"
	skeleton.add_child(ba)
	var m: Node3D = (Pickup.MODELS[kind] as PackedScene).instantiate()
	m.scale = Vector3.ONE * 0.62
	m.position = Vector3(0.0, -0.13 if kind != "banner" else -0.02, 0.13)
	if kind == "banner":
		m.rotation = Vector3(0.0, 0.0, PI * 0.5)
	ba.add_child(m)
	ba.set_meta(&"kind", kind)
	_mouth = ba


func _drop() -> void:
	if _mouth != null and is_instance_valid(_mouth):
		_mouth.queue_free()
	_mouth = null


## At his feet, and into his hands.
func _give() -> void:
	order = Order.FREE
	_bite_cd = 0.5
	if _mouth == null or not is_instance_valid(_mouth):
		return
	var pk := Pickup.new()
	pk.kind = String(_mouth.get_meta(&"kind"))
	get_parent().add_child(pk)
	pk.global_position = Vector3(global_position.x, 0.0, global_position.z).lerp(master.global_position, 0.4)
	_drop()


# --- blows she takes ---------------------------------------------------------------------------------------------------

## She can't be killed. What would do it makes her lie down for a while; a dog of the pack runs home.
func take_hit(h: Dictionary) -> int:
	if order == Order.REST or dead or invuln:
		return 0
	if hp - float(h.get("damage", 10.0)) * damage_scale <= 0.0:
		var dir: Vector3 = h.get("dir", -forward())
		_give_in(Vector3(dir.x, 0.0, dir.z).normalized())
		return 1
	return super.take_hit(h)


func _give_in(dir: Vector3) -> void:
	hp = 1.0
	_let_go()
	_drop()
	_interrupt()
	Sfx.event("nine_whine", global_position + Vector3(0, 0.6, 0), 0.0, 1.0, nine)
	if not nine:
		leave()
		_stagger(dir, 3.0, 0.3)
		return
	order = Order.REST
	invuln = true
	Game.unregister(self)                        # nobody kicks a dog that lies there
	state = State.DOWN
	state_time = 0.0
	down_duration = REST_TIME
	vy = 0.0
	position.y = 0.0
	knock = dir * 4.0
	play("knockdown", 0.08, 1.0, true)
	Game.say("Nine is down. She needs a moment.", Game.COL_BAD)


func _update_state(delta: float) -> void:
	super._update_state(delta)
	if order != Order.REST:
		return
	if state == State.DOWN:
		if state_time > 0.7 and cur_anim != "down":
			play("down", 0.25)
		hp = lerpf(1.0, max_hp, clampf(state_time / REST_TIME, 0.0, 1.0))
	elif state in [State.IDLE, State.MOVE]:
		order = Order.FREE
		invuln = false
		hp = max_hp
		Game.register(self)
		Sfx.event("nine_bark", global_position + Vector3(0, 0.7, 0), 0.0, 1.0, true)
		if not Game.cinematic:
			Game.say("Nine is back on her feet.", Game.COL_GOOD)


## How much of her rest is over (0..1).
func rested() -> float:
	return clampf(state_time / REST_TIME, 0.0, 1.0) if state == State.DOWN else 1.0


## Light blows make her flinch, heavy ones knock her over: she is only a dog.
func _react(kind: String, dir: Vector3, h: Dictionary) -> void:
	var q := h.duplicate()
	q["force"] = minf(float(h.get("force", 3.0)), 6.0) * weight
	if order == Order.HOLD and _hold_t >= 0.0 or order == Order.FETCH:
		return                                   # teeth shut, nothing shakes her off
	if kind in ["light", "bullet", "burn"]:
		if randf() < 0.35 and state in [State.IDLE, State.MOVE]:
			super._react(kind, dir, q)
		return
	q["lift"] = minf(float(h.get("lift", 7.0)), 6.0)
	super._react(kind, dir, q)


func _try_block(_h: Dictionary, _dir: Vector3) -> bool:
	return false


## She licks her wounds while nobody is near.
func mend(delta: float) -> void:
	if order != Order.REST and Game.battle_time - hurt_t > 5.0:
		hp = minf(max_hp, hp + max_hp * 0.06 * delta)


func _on_death(_h: Dictionary) -> void:
	vips.erase(self)


func _footstep() -> void:
	pass


func _body_event() -> String:
	return "bodyfall"


func cheer() -> void:
	pass
