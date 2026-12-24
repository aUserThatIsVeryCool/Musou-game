class_name MountedPolice
extends Enemy
## The Directorate's mounted police: a rider on a big horse. A horse can't turn on the spot, so it rides
## in wide arcs: it lines up on its target, rears up with a neigh (a red warning flash: dodge!) and
## charges straight through, trampling everyone in its way (knocked down; a guard does not stop a horse),
## then rides on, wheels round and comes again. Close by and between charges the rider cuts down from the
## saddle, and a man right in front of the horse is stamped on (rearing, another red flash). Light and heavy blows don't stagger a horse; a launch, a blast or a knockdown throws the rider
## off, and so does losing about half his health: he is thrown from the saddle (the "fall" animation),
## lands on his back as a riot policeman and the riderless horse bolts.

signal unhorsed                # the rider is thrown (the start of the fall)

const TURN := 1.75             # radians a second: how fast the horse comes round
const REAR_T := 0.8            # the telegraph before a charge
const CHARGE_T := 1.7          # how long a charge runs at most
const CHARGE_SPEED := 1.2      # x move_speed
const TRAMPLE_R := 1.35        # how close in front of the horse a body gets trampled
const DISMOUNT_AT := 0.45      # of max_hp: the rider falls off below this
const WALK := 0.33             # of move_speed: the walk
const FALL_LAND := 0.95        # the thrown rider hits the ground (mounted_police.glb "fall")
## Where the thrown rider lies at the end of "fall", in the horse's frame: riot_police's "down" pose
## at this offset, turned a quarter right (feet to the horse).
const FALL_AT := Vector3(1.65, 0.0, -0.35)
const FALL_YAW := -PI / 2.0

var _mode := "ride"            # ride, rear, charge, wheel
var _mode_t := 0.0
var _charge_cd := 0.0
var _charge_dir := Vector3.ZERO
var _trampled: Dictionary = {}
var _gallop: AudioStreamPlayer3D
var _snort_t := 0.0
var _falling := -1.0           # time into the fall from the saddle; -1 while he rides
var _fall_dir := Vector3.ZERO


func _ready() -> void:
	super._ready()
	lean_scale = 0.35   # a horse banks a little into its turns, it doesn't lean like a runner
	_charge_cd = randf_range(1.0, 3.0)
	_snort_t = randf_range(3.0, 8.0)
	_gallop = Sfx.loop3d(self, "horse_gallop_loop", -2.0, 60.0, 9.0, false)


func max_attackers() -> int:
	return 0


func _crowd_allowed() -> bool:
	return false


func _fearful() -> bool:
	return false


func _tick(delta: float) -> void:
	move_dir = Vector3.ZERO
	if _falling >= 0.0:
		_fall_tick(delta)
		return
	_charge_cd -= delta
	cooldown -= delta
	_mode_t -= delta
	_snort_t -= delta
	if _snort_t <= 0.0:
		_snort_t = randf_range(5.0, 11.0)
		if _mode != "charge":
			Sfx.event("horse_snort", global_position + Vector3(0, 2.0, 0) + forward() * 1.2)
	awe_t = maxf(awe_t - delta, 0.0)
	if passive > 0 or hold or awe_t > 0.0:
		_mode = "ride"
		if state in [State.IDLE, State.MOVE]:
			if hold and Game.player:
				_steer(flat_to(Game.player.global_position), delta)
			_gait(0.0)
		_gallop_sound()
		return
	_think -= delta
	if _think <= 0.0:
		_think = randf_range(0.3, 0.6)
		_choose_target()
	if state == State.ATTACK:
		# a cut from the saddle: the horse walks on through it (it stands for the stamp)
		extra_vel = forward() * move_speed * WALK if cur_anim == "attack" else Vector3.ZERO
	elif state in [State.IDLE, State.MOVE]:
		_ride(delta)
	_gallop_sound()


func _ride(delta: float) -> void:
	if target == null or target.dead:
		_mode = "ride"
		var home_to := flat_to(home)
		if home_to.length() > 5.0:
			_find_way(home, home_to, delta)
			_gait(WALK)
		else:
			_gait(0.0)
		return
	var to := flat_to(target.global_position)
	var d := to.length()
	match _mode:
		"rear":
			_gait(0.0, "rear")
			if _mode_t <= 0.0:
				_mode = "charge"
				_mode_t = CHARGE_T
				_charge_dir = to.normalized() if d > 0.5 else forward()
				face_now(_charge_dir)
				_trampled.clear()
		"charge":
			face_now(_charge_dir)
			_gait(CHARGE_SPEED)
			_trample()
			# runs out, or comes up against a wall
			if _mode_t <= 0.0 or (_mode_t < CHARGE_T - 0.3 and get_real_velocity().length() < move_speed * 0.3):
				_end_charge()
		"wheel":
			# rides on a little (past the target, not into it), then comes round in a wide arc
			if _mode_t > 0.0:
				var ahead := forward()
				if d < 4.0 and d > 0.1 and ahead.dot(to / d) > 0.5:
					ahead -= to / d * 0.9
				_steer(ahead, delta)
			else:
				_steer(to, delta)
				if d > 16.0 or forward().angle_to(to.normalized()) < 0.5:
					_mode = "ride"
			_gait(1.0)
			_cut_in_passing(d, to)
		_:
			if d > 30.0:
				_find_way(target.global_position, to, delta)
				_gait(1.0)
				return
			var facing := forward().angle_to(to.normalized()) if d > 0.5 else 0.0
			if _charge_cd <= 0.0 and d > 6.0 and d < 24.0 and facing < 0.45 and _clear_run(to, d):
				_mode = "rear"
				_mode_t = REAR_T
				Sfx.event("horse_neigh", global_position + Vector3(0, 2.4, 0) + forward() * 1.4)
				Fx.danger_flash(self, REAR_T, 3.4)
				_gait(0.0, "rear")
				return
			if d < 7.0:
				# a man right in front: the horse rears and stamps down on him (red flash: dodge)
				if d < 3.4 and facing < 0.6 and cooldown <= 0.0 and has_anim("attack2"):
					start_attack("attack2")
					Fx.danger_flash(self, 0.85, 3.4)
					cooldown = randf_range(2.5, 3.5)
					return
				# too close to charge: ride on past (cutting at anyone in reach), then wheel round for a run.
				# Steering straight back at him from here only circles him: a horse turns too wide.
				_mode = "wheel"
				_mode_t = 1.3
				_gait(1.0)
				_cut_in_passing(d, to)
			else:
				_find_way(target.global_position, to, delta)
				_gait(0.55 if d < 14.0 else 1.0)


## Turns the horse the way to `goal` (which lies `to` from here): straight at it, or round what stands between.
func _find_way(goal: Vector3, to: Vector3, delta: float) -> void:
	nav_move(goal, 1.0, delta)
	_steer(move_dir if move_dir.length() > 0.1 else to, delta)


## Turns the horse towards `dir` no faster than a horse can.
func _steer(dir: Vector3, delta: float) -> void:
	dir.y = 0.0
	if dir.length() < 0.01:
		return
	var want := atan2(dir.x, dir.z)
	rotation.y += clampf(wrapf(want - rotation.y, -PI, PI), -TURN * delta, TURN * delta)


## Moves on along the horse's heading at `pace` (x move_speed) and picks the gait to go with it.
func _gait(pace: float, override := "") -> void:
	move_dir = forward() * minf(pace, CHARGE_SPEED) if pace > 0.0 else Vector3.ZERO
	if override != "":
		state = State.MOVE if pace > 0.0 else State.IDLE
		if cur_anim != override:
			play(override, 0.1, 1.0, true)
		return
	if pace > 0.6:
		state = State.MOVE
		play("gallop", 0.2, move_rate("gallop", pace * move_speed, 1.0))
	elif pace > 0.02:
		state = State.MOVE
		play("walk" if has_anim("walk") else "gallop", 0.2, move_rate("walk", pace * move_speed, 0.6))
	else:
		state = State.IDLE
		play("idle", 0.25)


## Whether the ground ahead is open enough for a charge.
func _clear_run(to: Vector3, d: float) -> bool:
	return Game.level == null or Game.level.line_clear(global_position, global_position + to.normalized() * minf(d + 4.0, 18.0))


## Knocks down everyone the charge runs into (once each per charge).
func _trample() -> void:
	var front := global_position + forward() * 1.0
	for u in Game.units_near(front, TRAMPLE_R + 0.6, -1, team):
		if u.dead or u.team == Game.TEAM_NEUTRAL or _trampled.has(u.get_instance_id()):
			continue
		var off: Vector3 = u.global_position - front
		off.y = 0.0
		if off.length() > TRAMPLE_R + u.radius:
			continue
		_trampled[u.get_instance_id()] = true
		var side := forward().cross(Vector3.UP)
		var push := (forward() + side * (1.0 if off.dot(side) > 0.0 else -1.0) * 0.8).normalized()
		var res: int = u.take_hit({"damage": damage, "kind": "knockdown", "dir": push, "force": 9.0,
			"source": self, "guard_break": true, "unblockable": true})
		if res > 0:
			Fx.hit_spark(u.global_position + Vector3(0, 1.0, 0), Color(1.0, 0.7, 0.5), true, push)
			Sfx.event("hit_blunt_heavy", u.global_position + Vector3(0, 1.0, 0), 0.0, 0.8, u == Game.player)
			if u == Game.player:
				Game.shake(0.5)


func _end_charge() -> void:
	_mode = "wheel"
	_mode_t = randf_range(0.6, 1.2)
	_charge_cd = randf_range(3.5, 5.5) / maxf(Game.difficulty, 0.5)


## A cut from the saddle at anyone close on the sword side (the right) or in front.
func _cut_in_passing(d: float, to: Vector3) -> void:
	if cooldown > 0.0 or d > 4.2 or not has_anim("attack"):
		return
	var right := -forward().cross(Vector3.UP)
	if to.normalized().dot(right) < -0.2:
		return
	start_attack("attack")
	cooldown = randf_range(1.8, 2.8)


func _on_attack_hit(n: String, _i: int) -> void:
	if n == "attack2":
		# both forehooves and the sabre come down in front of the horse
		var hit := Combat.melee(self, {"radius": 2.6, "arc": 90, "offset": 1.5, "damage": damage,
			"kind": "knockdown", "force": 7.0, "guard_break": true, "unblockable": true,
			"spark": Color(1.0, 0.85, 0.6)})
		Fx.dust(global_position + forward() * 1.6, 1.0)
		Sfx.event("hit_blunt_heavy", global_position + forward() * 1.6, -2.0, 0.8)
		weapon_sfx(true, hit)
		return
	if n != "attack":
		return
	var right := -forward().cross(Vector3.UP)
	var saved := rotation.y
	# the sabre sweeps down on the right side of the horse: aim the cut there
	rotation.y = atan2((forward() + right).x, (forward() + right).z)
	var landed := Combat.melee(self, {"radius": 3.4, "arc": 120, "offset": 1.0, "damage": damage * 0.8,
		"kind": "heavy", "force": 5.0, "spark": Color(1.0, 0.85, 0.6)})
	rotation.y = saved
	weapon_sfx(true, landed)


func _on_attack_end(n: String) -> void:
	super._on_attack_end(n)
	extra_vel = Vector3.ZERO


func _try_block(_h: Dictionary, _dir: Vector3) -> bool:
	return false


func _react(k: String, dir: Vector3, h: Dictionary) -> void:
	if k in ["launch", "blast", "knockdown"] or hp < max_hp * DISMOUNT_AT:
		if not Finisher.claim_rider(self, h, dir):
			_dismount(dir)
		return
	knock += dir * 0.3   # a horse doesn't flinch at a sword cut
	if randf() < 0.25:
		Sfx.event("horse_snort", global_position + Vector3(0, 2.0, 0) + forward() * 1.2, 2.0, 1.2)


func _on_broken() -> void:
	super._on_broken()
	_mode = "ride"
	if _gallop:
		_gallop.stop()


## Throws the rider. With the "fall" animation he is pitched out of the saddle and lands on his back
## beside the horse; then the riot policeman and the riderless horse take over from this unit.
func _dismount(dir: Vector3) -> void:
	if dead or _falling >= 0.0:
		return
	unhorsed.emit()
	if not has_anim("fall"):
		_split(dir)
		return
	# out of the fight while he falls: nothing can hit him or aim at him
	_falling = 0.0
	_fall_dir = dir
	invuln = true
	Game.unregister(self)
	collision_layer = 0
	_interrupt()
	state = State.HIT
	_stun = 10.0
	knock = Vector3.ZERO
	extra_vel = Vector3.ZERO
	play("fall", 0.08, 1.0, true)
	Sfx.event("horse_neigh", global_position + Vector3(0, 2.4, 0), 0.0, 1.08)
	if _gallop:
		_gallop.stop()
	if Game.player and last_attacker == Game.player:
		Game.say("Unhorsed!", Game.COL_GOLD)


func _fall_tick(delta: float) -> void:
	var was := _falling
	_falling += delta
	if was < FALL_LAND and _falling >= FALL_LAND:
		var at := global_position + Basis(Vector3.UP, rotation.y) * FALL_AT
		Sfx.event("horse_fall", at + Vector3(0, 0.5, 0))
		Fx.dust(at + Vector3(0, 0.2, 0), 1.2)
	if _falling >= anim_length("fall") - 0.02:
		_split(_fall_dir)


## The rider and the horse go their own ways: a riot policeman on his back (lying where the fall left
## him, or knocked down beside the horse without the animation) and a riderless horse that bolts.
func _split(dir: Vector3) -> void:
	if dead:
		return
	var thrown := _falling >= 0.0
	var parent := get_parent()
	var side := forward().cross(Vector3.UP) * (1.0 if dir.dot(forward().cross(Vector3.UP)) >= 0.0 else -1.0)
	var at := global_position + side * 1.5
	if Game.level and not Game.level.is_open(at):
		at = global_position
	if thrown:
		var lie := global_position + Basis(Vector3.UP, rotation.y) * FALL_AT
		if Game.level == null or Game.level.is_open(lie):
			at = lie   # where the fall left him (not inside a wall the horse stood against)
	var rider := Enemy.create(Enemy.Kind.RIOT)
	rider.position = at
	rider.rotation.y = rotation.y + (FALL_YAW if thrown else 0.0)
	rider.home = home
	rider.aggro = true
	rider.drop_chance = drop_chance
	parent.add_child(rider)
	rider.hp = rider.max_hp * 0.75
	if thrown:
		rider.state = State.DOWN
		rider.state_time = 0.0
		rider.down_duration = 0.9
		rider.play("down", 0.0, 1.0, true)
	else:
		rider._knockdown((dir + side).normalized(), 3.0)
		rider.down_duration = 1.4
		Sfx.event("horse_fall", global_position + Vector3(0, 1.0, 0))
		Sfx.event("horse_neigh", global_position + Vector3(0, 2.4, 0), 0.0, 1.08)
		Fx.dust(at + Vector3(0, 0.2, 0), 1.2)
		if Game.player and last_attacker == Game.player:
			Game.say("Unhorsed!", Game.COL_GOLD)
	LooseHorse.bolt(parent, global_position, rotation.y, dir, not thrown)
	vanish_now()


## Gone at once (the rider and the horse take over): no KO, no corpse.
func vanish_now() -> void:
	if crowd:
		Game.crowd.drop(self)
	_release()
	dead = true
	Game.unregister(self)
	collision_layer = 0
	queue_free()


func _gallop_sound() -> void:
	if _gallop == null:
		return
	var moving := state == State.MOVE and move_dir.length() > 0.6 and not dead
	if moving and not _gallop.playing:
		_gallop.play()
	elif not moving and _gallop.playing:
		_gallop.stop()


func block_event() -> String:
	return ""
