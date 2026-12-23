class_name Boss
extends Enemy
## The stage bosses. Each fights in three phases (above 66 % health, 66-33 %, below 33 %) and
## changes tactics at every phase change - announced with a roar and a banner:
##   Overseer Brask (foundry)   shield wall  ->  throws the shield away, bull rushes  ->  hurls molten slag
##   Warden Ilse Marr (prison)  baton + pistol  ->  whistles for the dogs, tear gas  ->  smoke ambushes
##   Colonel Anton Kreutz (radio)  parrying duelist  ->  riot police and side-step dashes  ->  blitz lunges
##   Grand Marshal Vorn (Kaldor)  sweeps and leaping slams  ->  calls the Iron Guard  ->  slam chains and fire

const INFO := {
	"vorn": {"model": "general", "name": "Grand Marshal Vorn", "subtitle": "Supreme Commander of the Iron Guard",
		"hp": 8000.0, "speed": 4.8, "damage": 62.0, "speaker": "vorn",
		"line": "So the rats crawl to my door. Come, then - I will end this myself.",
		"phases": ["", "The Iron Guard rallies to the Marshal!", "IRON STORM - the Marshal goes berserk!"]},
	"brask": {"model": "brask", "fallback": "general", "name": "Overseer Brask", "subtitle": "Master of the Ironworks",
		"hp": 5000.0, "speed": 4.3, "damage": 50.0, "speaker": "brask",
		"line": "Back to your shifts, vermin. I'll hammer the rebellion out of you myself!",
		"phases": ["", "Brask hurls his shield away - watch for his charge!", "MOLTEN RAGE - Brask throws slag!"]},
	"marr": {"model": "warden", "fallback": "officer", "name": "Warden Ilse Marr", "subtitle": "Commandant of Blackwater",
		"hp": 6000.0, "speed": 5.0, "damage": 48.0, "speaker": "marr",
		"line": "An escape? From MY prison? Guards - nobody leaves Blackwater alive.",
		"phases": ["", "Marr whistles for her dogs - tear gas incoming!", "LIGHTS OUT - Marr strikes from the smoke!"]},
	"kreutz": {"model": "kreutz", "fallback": "officer", "name": "Colonel Anton Kreutz",
		"subtitle": "Champion of the Iron Guard", "hp": 6500.0, "speed": 6.0, "damage": 55.0, "speaker": "kreutz",
		"line": "A duel, then. I have not lost one in twenty years. En garde!",
		"phases": ["", "Kreutz calls in the riot police!", "BLITZ - Kreutz lunges like lightning!"]},
}

var boss_id := "vorn"
var subtitle := ""
var _info: Dictionary = {}
var _special := 6.0          # seconds until the next special move
const RUSH_DAMAGE := 1.5    # Brask: bull rush hit, x his base damage (once per unit and rush)
var _rush_t := 0.0           # Brask: bull rush time left
var _rush_dir := Vector3.ZERO
var _rush_hit: Array = []    # Brask: units this rush has already run over
const BRASK_SHIELD := 180.0  # Brask: the blows his shield soaks before his guard breaks (phase 0)
const BRASK_DAZE := 2.6      # Brask: seconds he reels after his guard breaks

var _shield_hp := BRASK_SHIELD
var _hidden_t := 0.0         # Marr: hidden in smoke
var _blitz_n := 0            # Kreutz: lunges left in a blitz
var _parry_t := 0.0          # Kreutz: parrying
var _aura: CPUParticles3D


func setup_boss(id: String) -> Boss:
	boss_id = id if INFO.has(id) else "vorn"
	_info = INFO[boss_id]
	configure(Kind.BOSS)
	var m: String = _info.model
	if not ResourceLoader.exists("res://assets/models/%s.glb" % m):
		m = String(_info.get("fallback", "general"))
	model_name = m
	display_name = _info.name
	subtitle = _info.subtitle
	max_hp = float(_info.hp) * Game.difficulty
	move_speed = _info.speed
	damage = float(_info.damage) * Game.difficulty
	if boss_id != "vorn":
		radius = 0.65
		weight = 6.0
	# Vorn's mace and Brask's hammer are blunt and they wear plate; Marr swings a baton, Kreutz a sabre
	weapon = {"vorn": "mace", "brask": "mace", "marr": "baton", "kreutz": "saber"}[boss_id]
	armored = boss_id == "vorn" or boss_id == "brask"
	phase_changed.connect(_enter_phase)
	return self


func _ready() -> void:
	super._ready()
	if model_name != "general":
		model.scale = Vector3.ONE
	if not Game.skip_cutscenes:
		Finisher.library(model_name)   # read now, not in the middle of the fight
	_aura = CPUParticles3D.new()
	_aura.amount = 36
	_aura.lifetime = 0.9
	_aura.emitting = false
	_aura.local_coords = false
	_aura.mesh = FxAssets.quad("glow", 0.2)
	_aura.lifetime_randomness = 0.35
	_aura.tangential_accel_min = -2.0
	_aura.tangential_accel_max = 2.0
	_aura.scale_amount_curve = FxAssets.curve([Vector2(0, 0.6), Vector2(0.2, 1.0), Vector2(1, 0.15)])
	_aura.color_ramp = FxAssets.grad([0.0, 1.0], [Color(1, 1, 1, 1), Color(1, 1, 1, 0)])
	_aura.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	_aura.emission_sphere_radius = 0.9
	_aura.direction = Vector3.UP
	_aura.spread = 25.0
	_aura.initial_velocity_min = 0.8
	_aura.initial_velocity_max = 2.2
	_aura.gravity = Vector3(0, 1.2, 0)
	_aura.color = Color(1.0, 0.3, 0.1)
	_aura.position = Vector3(0, 1.3, 0)
	add_child(_aura)


func entrance_info() -> Dictionary:
	return {"title": display_name.to_upper(), "subtitle": subtitle, "line": _info.line, "speaker": _info.speaker}


func _on_broken() -> void:
	super._on_broken()
	_aura.emitting = false
	_rush_t = 0.0
	_blitz_n = 0
	_parry_t = 0.0
	_hidden_t = 0.0
	visible = true
	collision_layer = 2
	if has_shield() or (boss_id == "brask" and skeleton and skeleton.find_bone("shield") >= 0
			and skeleton.get_bone_pose_scale(skeleton.find_bone("shield")).x > 0.5):
		_drop_shield()   # struck down in one blow: he never came to throw it away


func has_shield() -> bool:
	return boss_id == "brask" and boss_phase == 0


# --- phases --------------------------------------------------------------------------------------------

func _enter_phase(_e: Enemy, p: int) -> void:
	var txt: String = _info.phases[clampi(p, 0, 2)]
	if txt != "":
		Game.say(txt, Game.COL_GOLD)
	_aura.emitting = true
	_aura.color = Color(1.0, 0.35, 0.1) if p == 1 else Color(1.0, 0.12, 0.08)
	_special = 2.5
	match boss_id:
		"vorn":
			if p == 2:
				move_speed *= 1.2
				damage *= 1.15
		"brask":
			if p == 1:
				_drop_shield()
				move_speed *= 1.1
			elif p == 2:
				damage *= 1.1
		"marr":
			move_speed *= 1.08
		"kreutz":
			move_speed *= 1.12
			if p == 2:
				damage *= 1.1


func _drop_shield() -> void:
	if skeleton:
		var i := skeleton.find_bone("shield")
		if i >= 0:
			skeleton.set_bone_pose_scale(i, Vector3.ONE * 0.001)
	var at := global_position + Vector3(0, 1.0, 0) - forward().cross(Vector3.UP) * 1.2
	Fx.dust(at, 1.4)
	Fx.hit_spark(at, Color(1.0, 0.8, 0.5), true)
	Sfx.event("guard_break", at, 3.0, 0.7, true)
	Game.shake(0.4)


# --- AI ------------------------------------------------------------------------------------------------------

func _tick(delta: float) -> void:
	_special -= delta
	if _parry_t > 0.0:
		_parry_t -= delta
	if _hidden_t > 0.0:
		_hidden_t -= delta
		if _hidden_t <= 0.0:
			_ambush()
		return
	super._tick(delta)


func _boss(d: float, to: Vector3, delta: float) -> void:
	match boss_id:
		"brask":
			_brask(d, to, delta)
		"marr":
			_marr(d, to, delta)
		"kreutz":
			_kreutz(d, to, delta)
		_:
			_vorn(d, to, delta)


func _vorn(d: float, to: Vector3, delta: float) -> void:
	if boss_phase >= 2 and _special <= 0.0 and d < 18.0:
		# Iron Storm: three leaping slams in a row
		_special = randf_range(11.0, 14.0)
		_blitz_n = 2
		_leap(to)
		return
	super._boss(d, to, delta)


func _leap(to: Vector3) -> void:
	face_now(to)
	start_attack("attack2", 1.15)
	mark_unblockable(0.55, 6.8, 1.5)
	_charge_t = 0.7


func _brask(d: float, to: Vector3, delta: float) -> void:
	face(to, 5.0, delta)
	if boss_phase >= 1 and _special <= 0.0 and d > 5.0 and d < 26.0:
		if boss_phase >= 2 and randf() < 0.5 and has_anim("throw"):
			_special = randf_range(5.0, 7.0)
			face_now(to)
			start_attack("throw")
			cooldown = 1.0
			return
		_special = randf_range(6.0, 8.5)
		_start_rush(to)
		return
	if cooldown > 0.0:
		if d > 3.2:
			nav_move(target.global_position, 0.75, delta)
		if boss_phase == 0 and d < 7.0 and has_anim("guard") and state != State.GUARD and randf() < 0.02:
			state = State.GUARD
			_guard_t = 0.9
			play("guard", 0.1, 1.0, true)
		return
	if d < 4.0:
		var r := randf()
		var a := "attack" if r < 0.4 else ("attack2" if r < 0.7 else "attack3")
		if boss_phase >= 1 and a == "attack2":
			a = "attack3"   # no shield to bash with any more
		face_now(to)
		start_attack(a)
		if a == "attack3":
			mark_unblockable(0.55, 6.5, 1.6)
		cooldown = randf_range(1.3, 2.3) / (1.0 + boss_phase * 0.2)   # the first boss leaves openings
	else:
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 6.0, delta)
		play_run(0.2, 1.0)


func _start_rush(to: Vector3) -> void:
	face_now(to)
	_rush_dir = to.normalized()
	_rush_t = 1.7
	state = State.ATTACK
	state_time = 0.0
	attack_name = "rush"
	attack_hits = []
	_rush_hit.clear()
	attack_len = 1.7
	_hit_i = 0
	var rush_anim := "charge" if has_anim("charge") else "run"
	play(rush_anim, 0.1, move_rate(rush_anim, 13.0, 1.3), true)
	unblockable = true
	warn_danger(0.5)
	Sfx.play("battle_cry", global_position, 2.0, 0.6, 0.0)
	Sfx.duck(-4.0, 1.2, 0.8)
	Game.say("Brask charges!", Game.COL_BAD)


func _marr(d: float, to: Vector3, delta: float) -> void:
	face(to, 6.0, delta)
	if _special <= 0.0:
		if boss_phase >= 2 and d < 20.0:
			_special = randf_range(9.0, 12.0)
			_vanish_in_smoke()
			return
		if boss_phase >= 1 and d > 4.0 and d < 16.0 and has_anim("throw"):
			_special = randf_range(7.0, 9.0)
			face_now(to)
			start_attack("throw")
			cooldown = 1.0
			return
	if cooldown > 0.0:
		if d > 3.0:
			nav_move(target.global_position, 0.7, delta)
		return
	if d < 3.6:
		var r := randf()
		face_now(to)
		start_attack("attack" if r < 0.45 else ("attack2" if r < 0.75 else "attack3"), 1.1)
		cooldown = randf_range(0.7, 1.5) / (1.0 + boss_phase * 0.2)
	elif d < 15.0 and has_anim("shoot") and randf() < 0.5:
		face_now(to)
		start_attack("shoot")
		cooldown = randf_range(1.6, 2.6)
	else:
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 7.0, delta)
		play_run(0.2, 1.1)


func _vanish_in_smoke() -> void:
	Effects.smoke(global_position, 5.0, 6.0)
	Sfx.play("gas_hiss", global_position, 0.0, 0.8, 0.0)
	Game.say("Marr vanishes into the smoke...", Game.COL_BAD)
	_interrupt()
	state = State.GUARD
	invuln = true
	_hidden_t = 2.6
	visible = false
	collision_layer = 0


func _ambush() -> void:
	var p := target if target and is_instance_valid(target) and not target.dead else Game.player as Unit
	visible = true
	collision_layer = 2
	invuln = false
	if p == null:
		_to_idle()
		return
	var behind: Vector3 = p.global_position - p.forward() * 2.6
	if Game.level and not Game.level.is_open(behind):
		behind = p.global_position + p.forward().rotated(Vector3.UP, PI * 0.5) * 2.6
	global_position = Vector3(behind.x, ground_y, behind.z)
	Fx.dust(global_position, 1.2)
	face_now(flat_to(p.global_position))
	start_attack("attack3" if has_anim("attack3") else "attack", 1.2)
	mark_unblockable(0.45)   # out of the smoke behind you: dodge!
	cooldown = 1.0


func _kreutz(d: float, to: Vector3, delta: float) -> void:
	face(to, 8.0, delta)
	if _special <= 0.0 and d < 16.0:
		if boss_phase >= 2:
			_special = randf_range(7.0, 9.0)
			_blitz_n = 2
			_lunge(to)
			return
		if boss_phase >= 1 and has_anim("dash"):
			_special = randf_range(3.0, 5.0)
			_dash_side(to)
			return
	if cooldown > 0.0:
		if d > 3.0:
			nav_move(target.global_position, 0.8, delta)
		elif d < 2.2:
			move_dir = -to.normalized() * 0.5
		return
	if d < 3.6:
		face_now(to)
		start_attack("attack" if randf() < 0.6 else "attack3", 1.15)
		cooldown = randf_range(0.6, 1.3) / (1.0 + boss_phase * 0.2)
	elif d < 9.0 and randf() < 0.6:
		_lunge(to)
		cooldown = randf_range(1.0, 1.8)
	else:
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 8.0, delta)
		play_run(0.2, 1.15)


func _lunge(to: Vector3) -> void:
	face_now(to)
	start_attack("attack2", 1.25 if boss_phase >= 2 else 1.0)
	if boss_phase >= 1:
		mark_unblockable(0.45)
	_charge_t = 0.5
	if boss_phase >= 2:
		Fx.afterimage(self)


func _dash_side(to: Vector3) -> void:
	face_now(to)
	start_attack("dash", 1.0)
	_rush_dir = to.normalized().cross(Vector3.UP) * (1.0 if randf() < 0.5 else -1.0)
	Fx.afterimage(self)
	Sfx.play("swing", global_position, -2.0, 0.7)


# --- attacks ------------------------------------------------------------------------------------------------

func _attack_control(delta: float) -> void:
	if attack_name == "rush":
		_rush_control(delta)
		return
	if attack_name == "dash":
		var k := clampf(1.0 - attack_t() / maxf(attack_len, 0.1), 0.0, 1.0)
		extra_vel = _rush_dir * 14.0 * k
		return
	if boss_id == "kreutz" and attack_name == "attack2" and _charge_t > 0.0 and target:
		_charge_t -= delta
		var to := flat_to(target.global_position)
		if to.length() > 2.0:
			extra_vel = forward() * (16.0 if boss_phase >= 2 else 11.0)
		return
	if boss_id == "brask" and attack_name == "attack2":
		extra_vel = Vector3.ZERO
		var t := attack_t()
		if t < 0.4:
			extra_vel = forward() * 5.0
		return
	super._attack_control(delta)


func _rush_control(delta: float) -> void:
	_rush_t -= delta
	extra_vel = _rush_dir * 13.0
	face(_rush_dir, 4.0, delta)
	if target and is_instance_valid(target):
		# steers a little after the target
		var to := flat_to(target.global_position).normalized()
		_rush_dir = _rush_dir.slerp(to, clampf(0.6 * delta, 0.0, 1.0)).normalized()
	var hit := false
	for u in Game.units_near(global_position + forward() * 1.2, 2.0, Game.TEAM_REBEL):
		if u in _rush_hit:
			continue   # one hit per rush: he tramples you once, he does not grind you into the floor
		_rush_hit.append(u)
		if u.take_hit({"damage": damage * RUSH_DAMAGE, "kind": "knockdown", "dir": _rush_dir, "force": 10.0,
				"source": self, "guard_break": true, "unblockable": true}) > 0:
			hit = true
	if hit:
		Sfx.event("hit_blunt_heavy", global_position + Vector3(0, 1, 0), 2.0, 0.8, true)
		Sfx.event("hit_finisher", global_position + Vector3(0, 1, 0), -2.0, 0.85, true)
		Game.shake(0.4)
	# running into a wall: he crashes and is left dazed - the moment to strike
	var ahead := global_position + _rush_dir * 1.6
	if Game.level and not Game.level.is_open(ahead):
		_rush_t = 0.0
		extra_vel = Vector3.ZERO
		Fx.dust(ahead, 1.6)
		Sfx.play("clang", ahead, 4.0, 0.5, 0.0)
		Sfx.event("ground_slam", ahead, 0.0, 0.8, true)
		Game.shake(0.6)
		Game.say("Brask crashes into the wall - strike now!", Game.COL_GOOD)
		_stagger(-_rush_dir, 2.0, 2.2)
		return
	if _rush_t <= 0.0:
		extra_vel = Vector3.ZERO
		_on_attack_end("rush")


func _on_attack_hit(n: String, i: int) -> void:
	if boss_id == "vorn":
		super._on_attack_hit(n, i)
		return
	var p := {"radius": 3.6, "arc": 140, "offset": 0.8, "damage": damage, "kind": "heavy", "force": 6.0}
	match n:
		"shoot":
			_pistol()
			return
		"throw":
			_throw_special()
			return
		"attack":
			if boss_id == "brask":
				p = {"radius": 4.0, "arc": 180, "offset": 0.6, "damage": damage * 0.85, "kind": "knockdown", "force": 9.0}
			elif boss_id == "kreutz":
				p = {"radius": 3.4, "arc": 120, "offset": 0.8, "damage": damage * 0.55, "kind": "light", "force": 3.0}
			else:
				p = {"radius": 3.2, "arc": 140, "offset": 0.7, "damage": damage * 0.7, "kind": "heavy", "force": 5.0}
		"attack2":
			if boss_id == "brask":
				p = {"radius": 3.0, "arc": 100, "offset": 1.2, "damage": damage * 0.8, "kind": "knockdown",
					"force": 11.0}
			elif boss_id == "kreutz":
				p = {"radius": 2.6, "arc": 50, "offset": 1.6, "damage": damage * 1.2, "kind": "heavy", "force": 7.0}
			else:
				p = {"radius": 3.4, "arc": 100, "offset": 0.9, "damage": damage, "kind": "knockdown", "force": 7.0}
		"attack3":
			if boss_id == "brask":
				p = {"radius": 6.5, "arc": 360, "offset": 1.6, "damage": damage, "kind": "launch", "lift": 9.0,
					"force": 7.0, "radial": true}
				var c := global_position + forward() * 1.6
				Fx.shockwave(c, 6.5, Color(1.0, 0.45, 0.2), 0.5)
				Sfx.play("explosion", c, -3.0, 1.2)
				Game.shake(0.6)
			else:
				p = {"radius": 4.2, "arc": 360, "damage": damage * 0.9, "kind": "launch", "lift": 7.0, "force": 6.0,
					"radial": true}
				Fx.shockwave(global_position, 4.2, Color(1.0, 0.85, 0.6), 0.3)
	p["guard_break"] = true
	p["unblockable"] = unblockable
	p["spark"] = Color(1.0, 0.25, 0.15) if unblockable else Color(1.0, 0.85, 0.6)
	var landed := Combat.melee(self, p)
	if unblockable:
		_near_miss(float(p.get("radius", 3.0)) + float(p.get("offset", 0.0)))
	weapon_sfx(String(p.get("kind", "light")) != "light" or boss_id != "kreutz", landed)


func _on_attack_end(n: String) -> void:
	if n == "attack2" and _blitz_n > 0 and target and is_instance_valid(target) and not target.dead:
		_blitz_n -= 1
		var to := flat_to(target.global_position)
		if boss_id == "kreutz":
			_lunge(to)
		else:
			_leap(to)
		return
	super._on_attack_end(n)


func _pistol() -> void:
	if target == null or not is_instance_valid(target):
		return
	var muzzle := global_position + Vector3(0, 1.7, 0) + forward() * 1.0
	var aim := target.global_position + Vector3(0, 1.1, 0)
	aim += Vector3(randf_range(-0.5, 0.5), randf_range(-0.2, 0.3), randf_range(-0.5, 0.5))
	var b := Projectile.new()
	b.team = team
	b.damage = damage * 0.35 * Game.morale_mult(team)
	b.source = self
	get_parent().add_child(b)
	b.launch(muzzle, (aim - muzzle).normalized() * 48.0)
	Fx.muzzle_flash(muzzle)
	Sfx.event("gunshot", muzzle, 2.0, 1.15)


func _throw_special() -> void:
	if target == null or not is_instance_valid(target):
		return
	var from := global_position + Vector3(0, 2.0, 0) + forward() * 0.6
	var at := target.global_position + target.velocity * 0.6
	if boss_id == "brask":
		Thrown.launch(self, "slag", from, at)
	else:
		Thrown.launch(self, "gas", from, at)


# --- reactions --------------------------------------------------------------------------------------------------

func _try_block(h: Dictionary, dir: Vector3) -> bool:
	if h.get("guard_break", false) and not has_shield():
		return false
	var from_front := forward().dot(-dir) > 0.25
	if not from_front or state == State.ATTACK and attack_name == "rush":
		return false
	if has_shield() and state != State.HIT and state != State.DOWN:
		# the iron shield soaks the blows until it is battered aside
		_shield_hp -= float(h.get("damage", 10.0)) * (0.5 if h.get("guard_break", false) else 1.0)
		if _shield_hp <= 0.0:
			_shield_hp = BRASK_SHIELD
			_stagger(dir, 2.0, BRASK_DAZE)
			Sfx.event("guard_break", global_position + Vector3(0, 1.4, 0), 3.0, 0.7, true)
			Game.say("Brask's guard is broken!", Game.COL_GOOD)
			return true
		play("guard" if has_anim("guard") else "hit", 0.05, 1.0, true)
		Fx.hit_spark(global_position + Vector3(0, 1.4, 0) + forward() * 0.8, Color(1.0, 0.8, 0.5), false)
		Sfx.event("hit_shield", global_position + Vector3(0, 1.4, 0), 2.0, 0.85, true)
		return true
	if boss_id == "kreutz" and boss_phase == 0 and state in [State.IDLE, State.MOVE] and \
			String(h.get("kind", "light")) == "light" and randf() < 0.35:
		# parry - and a riposte right after
		play("guard" if has_anim("guard") else "hit", 0.05, 1.0, true)
		Fx.hit_spark(global_position + Vector3(0, 1.4, 0) + forward() * 0.7, Color(1.0, 0.95, 0.8), false)
		Sfx.event("parry", global_position + Vector3(0, 1.4, 0), 2.0, 1.0, true)
		cooldown = 0.0
		_parry_t = 0.4
		return true
	return false


## The bosses' guards make their own sound (see _try_block).
func block_event() -> String:
	return ""


func _react(k: String, dir: Vector3, h: Dictionary) -> void:
	if attack_name == "rush" and state == State.ATTACK:
		return   # nothing stops a bull rush
	if _hidden_t > 0.0:
		return
	super._react(k, dir, h)


func _on_death(h: Dictionary) -> void:
	_aura.emitting = false
	visible = true
	super._on_death(h)
