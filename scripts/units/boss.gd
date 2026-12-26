class_name Boss
extends Enemy
## The stage bosses. Each fights in three phases (above 66 % health, 66-33 %, below 33 %) and
## changes tactics at every phase change - announced with a roar and a banner:
##   Overseer Brask (foundry)   shield wall  ->  throws the shield away, bull rushes  ->  hurls molten slag
##   Warden Ilse Marr (prison)  baton + pistol  ->  whistles for the dogs, tear gas  ->  smoke ambushes
##   Colonel Anton Kreutz (radio)  parrying duelist  ->  riot police and side-step dashes  ->  blitz lunges
##   Commodore Jorund Skarn (harbour)  sweeps with his ship's anchor and casts it  ->  calls up a wave, hauls the anchor back
##       through everyone in its way  ->  whirls it round him
##   Chief Engineer Viktor Strahl (Kessel Dam)  sweeps, blows and arcs from his lance  ->  rings of current out of the ground  ->
##       lightning, until he burns himself out (StrahlFight)
##   Grand Marshal Vorn (Kaldor)  sweeps and leaping slams  ->  calls the Iron Guard  ->  slam chains and fire

## "two": against two fighters at once (Duo) he has that many times the health; "haste": see _haste. The others are hard enough
## on two of them as they are.
const INFO := {
	"vorn": {"model": "general", "name": "Grand Marshal Vorn", "subtitle": "Supreme Commander of the Iron Guard",
		"hp": 8000.0, "speed": 4.8, "damage": 62.0, "speaker": "vorn", "two": 1.2, "haste": 0.3,
		"line": "So the rats crawl to my door. Come, then - I will end this myself.",
		"phases": ["", "The Iron Guard rallies to the Marshal!", "IRON STORM - the Marshal goes berserk!"]},
	"brask": {"model": "brask", "fallback": "general", "name": "Overseer Brask", "subtitle": "Master of the Ironworks",
		"hp": 5000.0, "speed": 4.3, "damage": 50.0, "speaker": "brask", "two": 1.2,
		"line": "Back to your shifts, vermin. I'll hammer the rebellion out of you myself!",
		"phases": ["", "Brask hurls his shield away - watch for his charge!", "MOLTEN RAGE - Brask throws slag!"]},
	"marr": {"model": "warden", "fallback": "officer", "name": "Warden Ilse Marr", "subtitle": "Commandant of Blackwater",
		"hp": 6000.0, "speed": 5.0, "damage": 48.0, "speaker": "marr", "two": 1.15, "haste": 0.2,
		"line": "An escape? From MY prison? Guards - nobody leaves Blackwater alive.",
		"phases": ["", "Marr whistles for her dogs - tear gas incoming!", "LIGHTS OUT - Marr strikes from the smoke!"]},
	"kreutz": {"model": "kreutz", "fallback": "officer", "name": "Colonel Anton Kreutz",
		"subtitle": "Champion of the Iron Guard", "hp": 6200.0, "speed": 6.0, "damage": 52.0, "speaker": "kreutz",
		"line": "A duel, then. I have not lost one in twenty years. En garde!",
		"phases": ["", "Kreutz calls in the riot police!", "BLITZ - Kreutz lunges like lightning!"]},
	"skarn": {"model": "commodore", "fallback": "general", "name": "Commodore Jorund Skarn",
		"subtitle": "Commodore of the Obedience", "hp": 7000.0, "speed": 3.9, "damage": 52.0, "speaker": "skarn",
		"line": "You have sunk my ship. Good. Now there is nothing left for me to do but you.",
		"phases": ["", "Skarn calls up the sea!", "DOWN WITH ALL HANDS - Skarn whirls his anchor!"]},
	"strahl": {"model": "strahl", "fallback": "general", "name": "Chief Engineer Viktor Strahl",
		"subtitle": "Builder of the Kessel Dam", "hp": 7500.0, "speed": 4.5, "damage": 62.0, "speaker": "strahl",
		"line": "You have stopped the charges. A pity. Then I shall have to do the arithmetic by hand.",
		"phases": ["", "Strahl earths his lance - roll through the rings!", "OVERLOAD - Strahl takes the whole current!"]},
}

const MUTE := ["taunt", "shoot", "dash", "haul", "whirl_in", "whirl", "whirl_out", "plant_in", "plant", "plant_out", "charge_in", "charge",
		"spent_in", "spent", "spent_out"]   # moves without a shout of their own

var boss_id := "vorn"
var subtitle := ""
var _info: Dictionary = {}
var _special := 6.0          # seconds until the next special move
var _hush := -100.0          # when he may cry out again (Game.clock)
var _haste := 0.0            # against two fighters: that much sooner he is through with his pauses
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

## Skarn: the anchor is a bone of his model. While it is out on its chain it strikes whoever it passes, where it really is,
## and everyone only once per blow.
const CAST := 10.4           # metres from him to where the anchor bites after a throw
## How hard his blows hit, x his damage. He strikes seldom, each blow strikes everyone only once and leaves him open: so each one counts.
const HURTS := {"sweep": 3.5, "bash": 1.6, "smash": 4.2, "cast": 3.4, "haul": 2.5, "wave": 3.7, "whirl": 3.7, "crash": 3.5}
const ROOM := 1.9            # metres he needs before him to cast the anchor
const ANCHOR_OUT := ["throw", "haul", "whirl_in", "whirl", "whirl_out"]   # it is far from his hand: nothing breaks these off
const PACE := [1.10, 1.18, 1.25]     # how fast he moves in each phase
const SALT := 80.0           # seconds until his coat is dry
const WHIRL_REACH := 5.0     # metres from him the whirl strikes
const WHIRL_ROUND := 0.85    # seconds it takes the anchor to go round him once
const SWUNG := {"attack": Vector2(0.46, 1.04), "attack2": Vector2(0.28, 0.90), "whirl_in": Vector2(0.42, 9.0),
		"whirl": Vector2(0.0, 9.0), "whirl_out": Vector2(0.0, 0.47)}   # when the anchor flies in a curve (seconds of the clip)

var _anchor_i := -1          # the anchor's bone
var _anchor_was := Vector3.INF   # where it was at the last tick
var _struck := {}            # instance ids of those this blow has struck
var _again := false          # a second sweep follows the first
var _rounds := 0             # turns of the whirl left
var _last_blow := ""
var _last_special := ""
var _next_special := ""      # what a new phase begins with
var _lane: DangerLane
var _roar_due := false       # a new phase has begun, but first the anchor has to come back
var _salt := 1.0             # sea water in his coat (1: dripping)
var _drip_t := 0.0
var _spark_t := 0.0
var _swoosh: WeaponTrail     # behind the anchor where it flies in a curve
var _spray: CPUParticles3D   # the sea it flings off
var _reach: DangerRing
var _own: StrahlFight        # Strahl: how he fights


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
	# the first boss has once been too much for beginners: he stays as he was when everybody else got harder
	var hard := Game.difficulty / (Game.RAISED if boss_id == "brask" else 1.0)
	var two := Game.heroes().size() > 1
	max_hp = float(_info.hp) * hard * (float(_info.get("two", 1.0)) if two else 1.0)
	_haste = float(_info.get("haste", 0.0)) if two else 0.0
	move_speed = _info.speed
	walks_up_to = 3.4            # between his blows he does not run after anybody
	damage = float(_info.damage) * hard
	if boss_id != "vorn":
		radius = 0.65
		weight = 6.0
	# Vorn's mace and Brask's hammer are blunt and they wear plate; Marr swings a baton, Kreutz a sabre
	weapon = {"vorn": "mace", "brask": "mace", "marr": "baton", "kreutz": "saber", "skarn": "anchor", "strahl": "mace"}[boss_id]
	_own = StrahlFight.new(self) if boss_id == "strahl" else null
	armored = boss_id == "vorn" or boss_id == "brask"
	phase_changed.connect(_enter_phase)
	return self


func _ready() -> void:
	super._ready()
	if model_name != "general":
		model.scale = Vector3.ONE
	if not Game.skip_cutscenes:
		Finisher.library(model_name)   # read now, not in the middle of the fight
	if boss_id == "skarn":
		poise_max = 1000.0       # he stands like a bollard
		_anchor_i = skeleton.find_bone("anchor_c") if skeleton else -1
		CharShading.set_soaked(meshes, 1.0)   # straight out of the harbour
		if _anchor_i >= 0:
			_make_swoosh()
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


## His own voice (or hers): "roar", "effort", "hurt", "ko" (SoundEvents: roar_brask ...). No two of them sound alike.
func speak(what: String, vol := 0.0, own := false, delay := 0.0) -> void:
	var now := Game.clock() + delay
	if now < _hush and what in ["effort", "hurt"]:
		return   # one mouth, one cry at a time
	_hush = now + (1.0 if what in ["effort", "hurt"] else 2.0)
	Sfx.later(delay, what + "_" + boss_id, global_position + Vector3(0, 1.75, 0), vol, 1.0, own)


func _cry(what: String) -> void:
	speak("ko" if what == "death" else "hurt", 0.0, what == "death")


func cinematic_roar(dusty := true) -> void:
	super.cinematic_roar(dusty)
	speak("roar", 0.0, true)


## Most of the blows come with a shout, just before they land.
func start_attack(n: String, speed: float = 1.0, blend: float = 0.08) -> void:
	super.start_attack(n, speed, blend)
	if n in MUTE or randf() > 0.72:
		return
	speak("effort", 0.0, false, maxf(0.0, (float(attack_hits[0]) if not attack_hits.is_empty() else 0.3) / speed - 0.2))


func entrance_info() -> Dictionary:
	return {"title": display_name.to_upper(), "subtitle": subtitle, "line": _info.line, "speaker": _info.speaker}


func _on_broken() -> void:
	super._on_broken()
	_aura.emitting = false
	_rush_t = 0.0
	_blitz_n = 0
	_parry_t = 0.0
	_hidden_t = 0.0
	_rounds = 0
	_again = false
	_roar_due = false
	_struck.clear()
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
		"skarn":
			move_speed *= 1.08
			_next_special = "wave" if p == 1 else "whirl_in"
			if p == 2:
				damage *= 1.08
		"strahl":
			_aura.color = Color(0.35, 0.65, 1.0) if p == 1 else Color(0.6, 0.85, 1.4)
			_own.enter_phase(p)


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
	cooldown -= delta * _haste
	if _salt > 0.0 and boss_id == "skarn":
		_dry(delta)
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
		"skarn":
			_skarn(d, to, delta)
		"strahl":
			_own.tick(d, to, delta)
		_:
			_vorn(d, to, delta)


func _vorn(d: float, to: Vector3, delta: float) -> void:
	if boss_phase >= 2 and _special <= 0.0 and d < 18.0:
		# Iron Storm: three leaping slams in a row
		_special = randf_range(11.0, 14.0)
		_blitz_n = 2
		speak("roar", -2.0)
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
	speak("roar", -1.0, true)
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
	speak("laugh", 0.0, false, 0.7)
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
			step_off(-to.normalized() * 0.5, delta)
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


# --- Commodore Skarn ------------------------------------------------------------------------------------------

func _skarn(d: float, to: Vector3, delta: float) -> void:
	face(to, 4.5, delta)
	if _floored():
		cooldown = maxf(cooldown, 0.3)      # he lets them get up first
	if cooldown > 0.0:
		if d > 3.4:
			nav_move(target.global_position, 0.75, delta)
		return
	if _special <= 0.0 and _skarn_special(d, to):
		return
	if d < 4.3:
		face_now(to)
		var r := randf()
		if d < 2.4 and _last_blow != "bash" and r < 0.28:
			_blow("bash")
		elif r < 0.74:
			_blow("attack")
			_again = randf() < [0.35, 0.55, 0.7][boss_phase]
		else:
			_blow("attack3")
			mark_unblockable(0.62, 2.8, 1.9)
	else:
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 5.0, delta)
		play_run(0.2, 1.0)


## The anchor on the long chain, the wave, the whirl: whichever of them reaches the target. False: none does.
func _skarn_special(d: float, to: Vector3) -> bool:
	var can: Array = []
	if d > ROOM and d < CAST + 1.0 and _way_open(to, minf(d, CAST)):
		can.append("throw")
	elif d <= ROOM and _last_blow != "bash" and (boss_phase == 0 or _last_special != "throw" and randf() < 0.5):
		face_now(to)                   # they cling to him: he shoves them out to arm's length first (see _skarn_goes_on)
		_blow("bash")
		return true
	if boss_phase >= 1 and d < 14.0 and _way_open(to, minf(d, 8.0)):
		can.append("wave")
	if boss_phase >= 2 and d < 7.0:
		can.append("whirl_in")
	if can.is_empty():
		return false
	var a: String = _next_special if _next_special in can else ""
	if a == "":
		if can.size() > 1:
			can.erase(_last_special)
		a = can.pick_random()
	if a == _next_special:
		_next_special = ""
	_last_special = a
	face_now(to)
	_blow(a)
	match a:
		"throw":
			mark_unblockable(0.62)
		"wave":
			mark_unblockable(0.76)
		"whirl_in":
			_rounds = 3
			mark_unblockable(0.5, WHIRL_REACH)
	if a != "throw":
		speak("roar", -2.0)
	return true


func _floored() -> bool:
	return target != null and is_instance_valid(target) and target.state in [State.DOWN, State.GETUP, State.AIR]


func _way_open(to: Vector3, far: float) -> bool:
	return Game.level == null or Game.level.line_clear(global_position, global_position + to.normalized() * far)


## Starts one of his moves: whoever the last one struck can be struck again.
func _blow(n: String, blend := 0.1) -> void:
	_struck.clear()
	_anchor_was = Vector3.INF
	_again = false
	_last_blow = n
	start_attack(n, PACE[boss_phase], blend)


## The red flash; for the throw, the haul and the wave also the lane on the ground.
func warn_danger(lead: float) -> void:
	super.warn_danger(lead)
	if _own:
		_own.warn(lead)
	if boss_id != "skarn" or not attack_name in ["throw", "haul", "wave"]:
		return
	if _lane != null and is_instance_valid(_lane):
		_lane.finish()
	if attack_name == "wave":
		_lane = DangerLane.show_for(self, lead, 1.6, SeaWave.FAR + 1.2, SeaWave.WIDE)
	else:
		_lane = DangerLane.show_for(self, lead, ROOM, CAST + 1.4 - ROOM, 1.9)


## Where the anchor is: the middle of its arms.
func _anchor_at() -> Vector3:
	if _anchor_i < 0:
		return global_position + forward() * 3.5
	var x := skeleton.global_transform * skeleton.get_bone_global_pose(_anchor_i)
	return x.origin + x.basis.z.normalized() * 0.82


func _skarn_control(delta: float) -> void:
	extra_vel = Vector3.ZERO
	var t := attack_t()
	var to := forward()
	if target != null and is_instance_valid(target) and not target.dead:
		to = flat_to(target.global_position)
	match attack_name:
		"attack", "attack2":
			var from := 0.50 if attack_name == "attack" else 0.32
			if t < from:
				face(to, 2.6, delta)
			elif t < (1.03 if attack_name == "attack" else 0.86):
				if _anchor_was == Vector3.INF:
					Sfx.event("swing_anchor", global_position + Vector3(0, 1.2, 0), 2.0)
				_anchor_sweeps({"damage": damage * HURTS.sweep, "kind": "knockdown", "force": 9.0})
			if attack_name == "attack" and t >= 1.0 and _again and not _floored():
				_blow("attack2", 0.05)          # whoever still stands gets the way back as well
			elif t >= (1.36 if attack_name == "attack" else 1.24):
				_on_attack_end(attack_name)     # (the rest of the clip only settles him)
		"bash":
			if t < 0.2:
				face(to, 5.0, delta)
		"attack3", "wave":
			if _warn_at >= 0.0:          # until the red flash he turns with them; then he has made up his mind
				face(to, 3.5, delta)
		"throw":
			if _warn_at >= 0.0:
				face(to, 3.5, delta)
			elif t >= 0.80 and t < 1.20:    # (from over his head: who stands right in front of him is hit as well)
				_anchor_flies({"damage": damage * HURTS.cast, "kind": "knockdown", "force": 9.0, "dir": forward()})
			elif t >= 2.0 and boss_phase >= 1 and _hit_i == 2:
				_hit_i = 3                 # (once) it will come back the same way
				attack_name = "haul"       # (the lane is the haul's, see warn_danger)
				unblockable = true
				warn_danger((attack_len - t) / attack_speed + 0.32)
				attack_name = "throw"
		"haul":
			if t > 0.30 and t < 0.90:
				if boss_phase >= 1:
					unblockable = true
					_anchor_flies({"damage": damage * HURTS.haul, "kind": "knockdown", "force": 13.0, "dir": -forward()})
				_scrape(delta)
		"whirl_in", "whirl", "whirl_out":
			if attack_name != "whirl_out" or t < 0.45:
				face(to, 1.1, delta)
				if attack_name == "whirl":
					extra_vel = forward() * 1.2 * attack_speed
				_anchor_sweeps({"damage": damage * HURTS.whirl, "kind": "knockdown", "force": 9.0})
				Sfx.event("swing_anchor", _anchor_at(), 1.0, 0.94)


## The anchor and its chain go round him: strikes whoever they have passed since the last tick.
func _anchor_sweeps(p: Dictionary) -> void:
	var now := _anchor_at()
	var was := _anchor_was
	_anchor_was = now
	if was == Vector3.INF or now.y - global_position.y > 2.4:
		return
	var a := was - global_position
	var b := now - global_position
	a.y = 0.0
	b.y = 0.0
	var turn := a.signed_angle_to(b, Vector3.UP)
	if b.length() < 1.6 or absf(turn) > 1.6:
		return
	p["dir"] = b.rotated(Vector3.UP, -turn * 0.5).normalized()
	p["arc"] = rad_to_deg(absf(turn)) + 16.0
	p["radius"] = maxf(a.length(), b.length()) + 0.55
	p["radial"] = true
	_strike(p)


## The anchor flies out, or is torn back, along a straight line: strikes whoever stands on the way it has come since the last tick.
func _anchor_flies(p: Dictionary) -> void:
	var now := _anchor_at()
	var was := _anchor_was
	_anchor_was = now
	if was == Vector3.INF:
		return
	var f := forward()
	var s := f.cross(Vector3.UP)
	var z0 := maxf(minf((was - global_position).dot(f), (now - global_position).dot(f)), ROOM + 0.4)
	var z1 := maxf((was - global_position).dot(f), (now - global_position).dot(f))
	if z1 < z0:
		return
	for u in Game.units_near(global_position + f * (z0 + z1) * 0.5, (z1 - z0) * 0.5 + 2.0, Game.TEAM_REBEL):
		var to: Vector3 = u.global_position - global_position
		if absf(to.dot(s)) > 0.8 + u.radius * 0.6 or to.dot(f) < z0 - 0.6 or to.dot(f) > z1 + 0.6:
			continue
		p["center"] = Vector3(u.global_position.x, global_position.y, u.global_position.z)
		p["radius"] = 0.05
		_strike(p)


## A blow of the anchor: everyone at most once, and the sound of it if it lands.
func _strike(p: Dictionary) -> int:
	p["skip"] = _struck
	p["guard_break"] = true
	p["unblockable"] = unblockable
	p["spark"] = Color(1.0, 0.25, 0.15) if unblockable else Color(1.0, 0.85, 0.6)
	var landed := Combat.melee(self, p)
	if landed > 0:
		var own := Combat.last_hit_player
		var at := global_position + forward() + Vector3(0, 1.0, 0)
		if own:
			at = Game.player.global_position + Vector3(0, 1.0, 0)
			Game.shake(0.35)
		Sfx.event("hit_anchor", at, 2.0 if own else 0.0, 0.94, own)
		Sfx.event("hit_finisher", at, -4.0, 0.9, own)
	return landed


## The anchor comes down at `c`: the ground jumps.
func _slam(c: Vector3, r: float, dmg: float, lift: float, dry := true) -> void:
	_strike({"center": c, "radius": r, "arc": 360.0, "damage": damage * dmg, "kind": "launch", "lift": lift, "force": 7.0, "radial": true,
			"dir": forward()})
	Fx.shockwave(c, r + 0.6, Color(1.0, 0.5, 0.25), 0.4, false)
	if dry:
		Fx.dust(c, 0.7)
	Finisher.crack(get_parent(), c, r * 1.1, 9.0)
	Fx.hit_spark(c + Vector3(0, 0.25, 0), Color(1.0, 0.75, 0.45), true)
	Sfx.event("anchor_slam", c, 2.0, 1.0, true)
	var pl := Game.player as Unit
	var near := pl != null and is_instance_valid(pl) and pl.global_position.distance_to(c) < 14.0
	Game.shake(0.55 if near else 0.2)


## The anchor scrapes over the stones: sparks and a rattle.
func _scrape(delta: float) -> void:
	_spark_t -= delta
	if _spark_t > 0.0:
		return
	_spark_t = 0.09
	var at := _anchor_at()
	if at.y - global_position.y < 1.0:
		Fx.hit_spark(Vector3(at.x, global_position.y + 0.12, at.z), Color(1.0, 0.7, 0.35), false, Vector3.UP - forward() * 0.6)
	Sfx.event("anchor_drag", at, 0.0)


func _skarn_hit(n: String, i: int) -> void:
	var f := forward()
	var here := global_position
	match n:
		"bash":
			var landed := Combat.melee(self, {"radius": 2.4, "arc": 120, "offset": 0.7, "damage": damage * HURTS.bash, "kind": "heavy", "force": 19.0,
					"guard_break": true, "unblockable": false, "spark": Color(1.0, 0.85, 0.6)})
			Sfx.event("swing_blunt", here + Vector3(0, 1.2, 0), 0.0, 0.85)
			if landed > 0:
				Sfx.event("hit_chain_heavy", here + f + Vector3(0, 1.2, 0), 2.0, 0.9, Combat.last_hit_player)
		"attack3":
			_slam(here + f * 1.9, 2.8, HURTS.smash, 8.0)
			_near_miss(4.7)
		"wave":
			var c := here + f * 1.9
			_slam(c, 2.3, HURTS.wave, 7.0, false)
			var w := SeaWave.launch(self, here + f * 2.2, f, damage * HURTS.wave)
			w.spare(_struck)
			Water.geyser(c + f * 0.6, 2.4, 1.3, 0.12)
		"throw":
			if i == 0:
				Sfx.event("chain_run", here + Vector3(0, 1.4, 0) + f, 3.0, 1.0, true)
				Sfx.event("swing_anchor", here + Vector3(0, 1.8, 0), 2.0, 1.05)
			else:
				_slam(here + f * CAST, 1.9, HURTS.cast, 6.5)
				_near_miss(CAST)
		"haul":
			if i == 0:
				Sfx.event("chain_run", here + Vector3(0, 1.4, 0) + f, 1.0, 0.9, true)
			else:
				Sfx.event("chain_handle", here + Vector3(0, 1.3, 0) + f * 0.5, 4.0, 0.8, true)
		"whirl_out":
			var a := _anchor_at()
			_slam(Vector3(a.x, here.y, a.z), 2.2, HURTS.crash, 6.5)


## What follows a move of his without a pause. True: it goes on.
func _skarn_goes_on(n: String) -> bool:
	match n:
		"throw":
			_blow("haul", 0.05)
			unblockable = boss_phase >= 1
			return true
		"whirl_in":
			_go_round()
			return true
		"whirl":
			if _rounds > 0:
				_go_round()
			else:
				_goes_over_to("whirl_out")
			return true
	if _roar_due:
		_roar_due = false
		super._roar()
		return true
	if n == "bash" and _special <= 0.0 and target != null and is_instance_valid(target) and not target.dead:
		var to := flat_to(target.global_position)
		if to.length() > ROOM and _skarn_special(to.length(), to):
			return true                # shoved out to arm's length - and now the long chain
	var heavy := n in ["attack3", "wave", "haul", "whirl_out"]
	cooldown = randf_range(0.3, 0.65) / (1.0 + boss_phase * 0.25) + (0.2 if heavy else 0.0)
	if n in ["wave", "haul", "whirl_out"]:
		_special = [randf_range(5.0, 7.0), randf_range(4.0, 5.5), randf_range(3.0, 4.5)][boss_phase]
	return false


## One more turn. The clip goes round by itself; it struck whom it struck: nobody is hit twice by the same whirl.
func _go_round() -> void:
	_rounds -= 1
	if attack_name != "whirl":
		_goes_over_to("whirl")
	else:
		state_time -= attack_len / attack_speed


## The next clip of the whirl takes over exactly where the last one has got to: the anchor neither stops nor jumps.
func _goes_over_to(n: String) -> void:
	var hit := _struck.duplicate()
	var was := _anchor_was
	var past := maxf(0.0, attack_t() - attack_len)
	_blow(n, 0.0)
	anim.speed_scale = attack_speed        # (loops run at a slightly personal tempo otherwise)
	state_time = past / attack_speed
	anim.seek(past, true)
	_struck = hit
	_anchor_was = was
	unblockable = true


## The ribbon behind his anchor runs from its stock to its crown; drops fly off the arms.
func _make_swoosh() -> void:
	_swoosh = WeaponTrail.on_bone(self, skeleton, "anchor_c", Vector3(0, 0, -0.3), Vector3(0, 0, 1.08))
	_swoosh.taper = 0.5
	_spray = Water.emitter(_swoosh.tip_node, "water_drop", 0.03, 0.2, 44, 0.5)
	_spray.position = Vector3(0, 0, -0.35)
	_spray.emission_sphere_radius = 0.4
	_spray.direction = Vector3(0, 0, 1)
	_spray.spread = 38.0
	_spray.initial_velocity_min = 1.0
	_spray.initial_velocity_max = 4.2


## Where the anchor flies in a curve one can see it: pale steel, or the colour of danger while it cannot be guarded against.
## As long as the whirl goes round, a ring on the ground says how far it reaches.
func _show_swing() -> void:
	if _swoosh == null:
		return
	var t := attack_t()
	var when: Vector2 = SWUNG.get(attack_name, Vector2.ZERO) if state == State.ATTACK and not dead else Vector2.ZERO
	var on := t >= when.x and t < when.y
	_spray.emitting = on
	_swoosh.emitting = on
	if on:
		_swoosh.color = Settings.danger_color() if unblockable else Color(0.70, 0.84, 1.0)
		_swoosh.pure = 0.75 if unblockable else 0.0
		_swoosh.lifetime = 0.38 if unblockable else 0.24
		_swoosh.strength = 1.1 if unblockable else 0.8
	var round_him := on and attack_name.begins_with("whirl")
	if round_him and _reach == null:
		_reach = DangerRing.show_for(self, WHIRL_REACH, PACE[boss_phase] / WHIRL_ROUND)
	elif not round_him and _reach != null:
		if is_instance_valid(_reach):
			_reach.finish()
		_reach = null


## The sea runs out of his coat, and it slowly dries.
func _dry(delta: float) -> void:
	var was := _salt
	_salt = maxf(0.0, _salt - delta / SALT)
	if int(was * 40.0) != int(_salt * 40.0):
		CharShading.set_soaked(meshes, smoothstep(0.0, 0.55, _salt))
	_drip_t -= delta
	if _drip_t <= 0.0 and _salt > 0.3:
		_drip_t = 4.6
		Water.drip(self, 4.4)


# --- attacks ------------------------------------------------------------------------------------------------

func _update_attack() -> void:
	super._update_attack()
	_show_swing()


func _attack_control(delta: float) -> void:
	if attack_name == "rush":
		_rush_control(delta)
		return
	if boss_id == "skarn":
		_skarn_control(delta)
		return
	if _own:
		_own.control(delta)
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
	if boss_id == "skarn":
		_skarn_hit(n, i)
		return
	if _own:
		_own.hit(n, i)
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
	if boss_id == "skarn" and _skarn_goes_on(n) or _own and _own.goes_on(n):
		return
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

func take_hit(h: Dictionary) -> int:
	if _own and _own.weak() > 1.0:
		h = h.duplicate()
		h["damage"] = float(h.get("damage", 10.0)) * _own.weak()
	return super.take_hit(h)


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
	if boss_id == "skarn" and state == State.ATTACK and attack_name in ANCHOR_OUT:
		# nothing tears the chain out of his hands, but he will feel it as soon as he has the anchor back
		poise = minf(poise + float(h.get("damage", 0.0)), poise_max * 1.5)
		return
	if _own and _own.unstoppable():
		return
	super._react(k, dir, h)


func _stagger(dir: Vector3, force: float, stun: float) -> void:
	super._stagger(dir, force, stun)
	if boss_id == "skarn":
		cooldown = maxf(cooldown, stun + 0.5)
		if stun > 0.8 and has_anim("dazed"):     # out of breath: he hangs on his anchor
			_stun = stun + 0.9
			cooldown = _stun + 0.4
			play("dazed", 0.22, 1.0, true)


func _interrupt() -> void:
	super._interrupt()
	if _lane != null and is_instance_valid(_lane):
		_lane.finish()
	_lane = null
	if _own:
		_own.drop_lane()


func _roar() -> void:
	if boss_id == "skarn" and state == State.ATTACK and attack_name in ANCHOR_OUT or _own and _own.unstoppable():
		_roar_due = true
		return
	super._roar()
	speak("roar", 0.0, true)


func _on_death(h: Dictionary) -> void:
	_aura.emitting = false
	_show_swing()
	visible = true
	if _own:
		_own.over()
	super._on_death(h)
