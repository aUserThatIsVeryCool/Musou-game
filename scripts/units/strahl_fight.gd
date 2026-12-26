class_name StrahlFight
extends RefCounted
## How Chief Engineer Viktor Strahl fights (Boss "strahl"): a lineman's lance with a copper fork, the current for it on his back.
##   1  sweeps with the lance, a blow into the ground, and a thrust from whose fork an arc jumps nine metres on (a lane shows where)
##   2  drives the lance into the dam: rings of current run outwards, to be rolled through (ShockRing)
##   3  takes the whole current upon himself: lightning strikes at marked places again and again - until his condenser bursts. Then he
##      kneels, and every blow counts half as much again
## Boss calls these; everything he shares with the other bosses stays there.

const PACE := [1.0, 1.08, 1.16]
const HURTS := {"sweep": 1.05, "smash": 1.5, "shove": 0.6, "stab": 1.5, "arc": 1.35, "ring": 1.15, "bolt": 1.5, "crash": 1.6}
const LANE := 9.2                    # metres the arc reaches
const LANE_WIDE := 1.7
const FORK := Vector3(0, 1.1, 1.75)  # where the fork is when he stabs (his own frame), if his model does not say
const WINDED := 3.4                  # seconds he kneels
const OPEN := 1.5                    # how much more a blow does to him then
const HOLDS := ["plant_in", "plant", "plant_out", "charge_in", "charge", "charge_out", "spent_in", "spent", "spent_out"]
const RINGS := [0, 3, 4]
const RING_GAP := 0.95
const BOLTS := [0, 0, 11]
const BOLT_LEAD := 0.95              # seconds between the mark and the strike
const BOLT_R := 2.3

var b: Boss
var _left := 0                       # rings or bolts still to come
var _t := 0.0
var _again := false
var _last := ""
var _next := ""                      # what a new phase begins with
var _lane: DangerLane
var _spark_t := 0.0
var _hiss: AudioStreamPlayer3D       # the current on his back
var _hiss_v := 0.0


func _init(boss: Boss) -> void:
	b = boss


func enter_phase(p: int) -> void:
	b.move_speed *= 1.07
	_next = "plant_in" if p == 1 else "charge_in"


## The fork of the lance in the world.
func fork() -> Vector3:
	if b.skeleton:
		var i := b.skeleton.find_bone("fork")
		if i >= 0:
			return (b.skeleton.global_transform * b.skeleton.get_bone_global_pose(i)).origin
	return b.global_transform * FORK


func coils() -> Vector3:
	return b.global_position + Vector3(0, 1.75, 0) - b.forward() * 0.35


func tick(d: float, to: Vector3, delta: float) -> void:
	_hum(delta)
	b.face(to, 5.0, delta)
	if b._floored():
		b.cooldown = maxf(b.cooldown, 0.25)
	if b.cooldown > 0.0:
		if d > 3.6:
			b.nav_move(b.target.global_position, 0.8, delta)
		return
	if b._special <= 0.0 and _special(d, to):
		return
	if d < 4.4:
		b.face_now(to)
		var r := randf()
		if d < 2.2 and _last != "bash" and r < 0.24:
			_go("bash")
		elif r < 0.72:
			_go("attack")
			_again = randf() < [0.45, 0.6, 0.75][b.boss_phase]
		else:
			_go("attack3")
			b.mark_unblockable(0.6, 4.6, 2.2)
	elif d < LANE and b._way_open(to, d) and randf() < 0.5:
		b.face_now(to)
		_stab()
	else:
		b.nav_move(b.target.global_position, 1.0, delta)
		b.face(b.move_dir, 5.0, delta)
		b.play_run(0.2, 1.0)


func _go(n: String, blend := 0.1) -> void:
	_again = false
	_last = n
	b.start_attack(n, PACE[b.boss_phase], blend)


func _stab() -> void:
	_go("thrust")
	b.mark_unblockable(0.62)


func _special(d: float, to: Vector3) -> bool:
	var a := _next
	_next = ""
	if a == "":
		var can := ["thrust"] if d < LANE and b._way_open(to, d) else []
		if b.boss_phase >= 1 and d < 11.0:
			can.append("plant_in")
		if b.boss_phase >= 2 and d < 20.0:
			can.append("charge_in")
			can.append("charge_in")
		can = can.filter(func(x): return x != _last or can.size() == 1)
		if can.is_empty():
			return false
		a = can.pick_random()
	b.face_now(to)
	b._special = randf_range(8.0, 11.0) - 1.5 * b.boss_phase
	if a == "thrust":
		b._special -= 3.0
		_stab()
		return true
	_go(a)
	b.speak("roar", -2.0)
	if a == "plant_in":
		_left = RINGS[b.boss_phase]
		b.mark_unblockable(0.7, 3.0)
	else:
		_left = BOLTS[b.boss_phase]
		_t = 0.2
		Sfx.event("coil_charge", coils())
	return true


func warn(lead: float) -> void:
	if b.attack_name != "thrust":
		return
	drop_lane()
	_lane = DangerLane.show_for(b, lead, 1.2, LANE, LANE_WIDE)


## He has fallen: no more current.
func over() -> void:
	drop_lane()
	if _hiss != null and is_instance_valid(_hiss):
		_hiss.queue_free()
	_hiss = null


func drop_lane() -> void:
	if _lane != null and is_instance_valid(_lane):
		_lane.finish()
	_lane = null


## The current one hears: hardly anything at first, a crackle once he has lost his temper, loud while he holds it.
func _hum(delta: float) -> void:
	if _hiss == null:
		_hiss = Sfx.loop3d(b, "arc_loop", 0.0, 40.0, 7.0)
		if _hiss == null:
			return
		_hiss_v = _hiss.volume_db
		_hiss.position = Vector3(0, 1.6, 0)
		_hiss.volume_db = -60.0
	var on := b.state == Unit.State.ATTACK and b.attack_name in ["plant_in", "plant", "charge_in", "charge"]
	var want: float = -5.0 if on else [-60.0, -20.0, -15.0][b.boss_phase]
	if b.dead or b.state == Unit.State.ATTACK and b.attack_name in ["spent_in", "spent", "spent_out"]:
		want = -60.0
	_hiss.volume_db = move_toward(_hiss.volume_db, _hiss_v + want, delta * 60.0)


func control(delta: float) -> void:
	_hum(delta)
	b.extra_vel = Vector3.ZERO
	var t: float = b.attack_t()
	var to := b.forward()
	if b.target != null and is_instance_valid(b.target) and not b.target.dead:
		to = b.flat_to(b.target.global_position)
	match b.attack_name:
		"attack", "attack2":
			if t < 0.42:
				b.face(to, 3.4, delta)
				if to.length() > 2.6:
					b.extra_vel = b.forward() * 2.6
		"attack3", "thrust":
			if b._warn_at >= 0.0:
				b.face(to, 4.2, delta)
			elif b.attack_name == "thrust" and t > 0.86 and t < 1.04:
				b.extra_vel = b.forward() * 6.0
		"plant", "plant_in":
			_glow(delta, 0.10)
		"charge", "charge_in":
			_glow(delta, 0.06)
			if b.attack_name == "charge":
				_storm(delta)


## Arcs between the coils on his back and the fork.
func _glow(delta: float, gap: float) -> void:
	_spark_t -= delta
	if _spark_t > 0.0:
		return
	_spark_t = gap
	Arcs.bolt(coils() + Vector3(randf_range(-0.2, 0.2), randf_range(-0.2, 0.3), 0), fork(), 0.09, 0.028, 0.3)
	if randf() < 0.35:
		var a := randf() * TAU
		Arcs.bolt(fork(), b.global_position + Vector3(cos(a), 0.04, sin(a)) * randf_range(0.8, 2.0), 0.1, 0.03, 0.3)


## Lightning at marked places: where a hero stands, or a little ahead of where they run.
func _storm(delta: float) -> void:
	_t -= delta
	if _t > 0.0 or _left <= 0:
		return
	_t = randf_range(0.42, 0.56)
	_left -= 1
	var who: Array = Game.heroes().filter(func(h): return not h.dead and not h.fallen and b.flat_to(h.global_position).length() < 24.0)
	var spots: Array = []
	for h: Unit in who:
		spots.append(h.global_position + Vector3(h.velocity.x, 0, h.velocity.z) * randf_range(0.0, 0.75) + Vector3(randf_range(-0.7, 0.7), 0, randf_range(-0.7, 0.7)))
	if spots.is_empty() or _left % 3 == 0:
		var a := randf() * TAU
		spots.append(b.global_position + Vector3(cos(a), 0, sin(a)) * randf_range(3.5, 9.0))
	for p: Vector3 in spots:
		_bolt_at(Vector3(p.x, 0, p.z))


func _bolt_at(p: Vector3) -> void:
	var parent := b.get_parent()
	SpotterBalloon.shell_mark(parent, p, BOLT_LEAD, BOLT_R)
	var hurt := b.damage * float(HURTS.bolt)
	var from := b
	var t := b.get_tree().create_timer(BOLT_LEAD, false)
	t.timeout.connect(func():
		if not is_instance_valid(from) or from.dead or not is_instance_valid(Game.battle) or Game.battle.ended:
			return
		Arcs.strike(p + Vector3(randf_range(-3, 3), 17.0, randf_range(-3, 3)), p, 2.2)
		Fx.shockwave(p, BOLT_R, Color(0.5, 0.75, 1.0), 0.3, false)
		Game.shake(0.16)
		Combat.blast(from, p, BOLT_R - 0.4, hurt, "knockdown", 4.0, 7.0, Game.TEAM_REBEL))


## True: he goes on with another part of the same move.
func goes_on(n: String) -> bool:
	match n:
		"attack":
			if _again and not b._floored():
				_go("attack2", 0.06)
				b._special = maxf(b._special, 0.6)
				return true
		"plant_in":
			_part("plant")
			return true
		"plant":
			if _left > 0:
				_part("plant")
			else:
				_part("plant_out")
			return true
		"charge_in":
			_part("charge")
			return true
		"charge":
			if _left > 0:
				_part("charge")
			else:
				_part("charge_out")
				b.mark_unblockable(0.55, 6.2, 1.4)
			return true
		"charge_out":
			_burst()
			_part("spent_in")
			return true
		"spent_in":
			_t = WINDED
			_part("spent")
			return true
		"spent":
			if _t > 0.0:
				_part("spent")
			else:
				_part("spent_out")
			return true
		"plant_out", "spent_out":
			b.cooldown = maxf(b.cooldown, 0.7)
			if b._roar_due:                 # a new phase has begun in the middle of it
				b._roar_due = false
				b._roar()
				return true
	return false


func _part(n: String) -> void:
	if n == "spent":
		_t -= 2.4
	b.start_attack(n, 1.0, 0.12)
	if n == "plant" and _left > 0:
		_left -= 1
		ShockRing.send(b, b.global_position + b.forward() * 0.7, b.damage * float(HURTS.ring))
		Game.shake(0.14)


## The condenser on his back gives out.
func _burst() -> void:
	Fx.explosion(coils(), 0.5, 0.4)
	Arcs.crawl(b, 1.6, 2.0, 0.6)
	Sfx.event("arc_big", coils())
	Fx.steam(coils(), 1.4)
	Game.say("Strahl has burnt himself out - strike now!", Game.COL_GOOD)


## How much more a blow does to him just now.
func weak() -> float:
	return OPEN if b.state == Unit.State.ATTACK and b.attack_name in ["spent_in", "spent", "spent_out"] else 1.0


func unstoppable() -> bool:
	return b.state == Unit.State.ATTACK and b.attack_name in HOLDS


func hit(n: String, _i: int) -> void:
	var f := b.forward()
	var p := {"radius": 4.1, "arc": 170, "offset": 0.7, "damage": b.damage * float(HURTS.sweep), "kind": "heavy", "force": 7.0}
	match n:
		"attack":
			pass
		"attack2":
			p.kind = "knockdown"
			p.force = 9.0
		"bash":
			p = {"radius": 2.4, "arc": 130, "offset": 0.8, "damage": b.damage * float(HURTS.shove), "kind": "heavy", "force": 11.0}
		"attack3", "charge_out", "plant_in":
			var big := n == "charge_out"
			var c := b.global_position + f * (2.2 if n == "attack3" else (1.4 if big else 0.7))
			var r := 6.2 if big else (4.6 if n == "attack3" else 3.0)
			p = {"center": c, "radius": r, "arc": 360, "damage": b.damage * float(HURTS.crash if big else HURTS.smash) * (0.6 if n == "plant_in" else 1.0), "kind": "launch", "lift": 7.0, "force": 7.0, "radial": true}
			Fx.shockwave(c, r, Color(0.5, 0.75, 1.0), 0.45)
			for k in 5:
				var a := TAU * (k + randf()) / 5.0
				Arcs.bolt(c + Vector3(0, 0.3, 0), c + Vector3(cos(a), 0.05, sin(a)) * r * randf_range(0.7, 1.0), 0.24, 0.05)
			Fx.flash_light(c + Vector3(0, 1, 0), Arcs.BLUE, 7.0, 10.0, 0.3)
			Sfx.event("ground_slam", c, 0.0, 0.9, true)
			Sfx.event("arc_big", c)
			Game.shake(0.5)
		"thrust":
			drop_lane()
			_arc_on()
			p = {"radius": 2.0, "arc": 80, "offset": 1.6, "damage": b.damage * float(HURTS.stab), "kind": "knockdown", "force": 11.0}
		_:
			return
	p["guard_break"] = true
	p["unblockable"] = b.unblockable
	p["spark"] = Color(0.6, 0.8, 1.0)
	var landed := Combat.melee(b, p)
	if n in ["attack", "attack2"]:
		Arcs.bolt(fork(), fork() + f * 0.9 + Vector3(0, -0.6, 0), 0.12, 0.03)
		if landed > 0:
			Sfx.event("arc", fork())
	b.weapon_sfx(true, landed)


## The arc jumps on from the fork, along the lane, through everybody in it.
func _arc_on() -> void:
	var f := b.forward()
	var a := fork()
	var o := b.global_position
	var end := o + f * LANE
	for i in 3:
		Arcs.bolt(a, Vector3(end.x, 0.25 + 0.5 * i, end.z), 0.3, 0.075 - 0.015 * i, 0.5 + 0.25 * i, 1.2)
	Fx.flash_light(o + f * 5.0 + Vector3(0, 1, 0), Arcs.BLUE, 6.0, 10.0, 0.28)
	Sfx.event("arc_big", a)
	Game.shake(0.3)
	var side := f.cross(Vector3.UP)
	for u: Unit in Game.units_near(o + f * LANE * 0.5, LANE * 0.5 + 1.0):
		if u == b or u.dead:
			continue
		var q := u.global_position - o
		if q.dot(f) < 1.8 or q.dot(f) > LANE + 0.3 or absf(q.dot(side)) > LANE_WIDE * 0.5 + 0.35 or u.global_position.y > 1.6:
			continue
		var mine := u.team == Game.TEAM_REGIME        # his own men are in the way? too bad for them
		if u.take_hit({"damage": b.damage * float(HURTS.arc), "kind": "knockdown", "dir": f, "force": 8.0, "source": null if mine else b, "guard_break": true, "unblockable": true, "shock": true}) > 0:
			Arcs.crawl(u, 0.6)
