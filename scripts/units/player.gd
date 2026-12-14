class_name Player
extends Unit
## Mara Kade, "the Red Banner". Six-hit light combo, charge attacks that
## branch off any point of the combo, the Fury (musou) super attack, dodge.

signal fury_changed(value: float, max_value: float)
signal hp_changed(value: float, max_value: float)

const COMBO := ["atk1", "atk2", "atk3", "atk4", "atk5", "atk6"]
const CHARGE_FOR := ["charge1", "charge2", "charge3", "charge4", "charge3", "charge4"]
const FURY_MAX := 100.0

## Per-attack data. hits[i] applies to the i-th hit frame of the animation
## (the last entry repeats). lunge = forward speed during the first lunge_t s.
const ATK := {
	"atk1": {"cancel": 0.25, "lunge": 3.5, "lunge_t": 0.16, "hits": [
		{"radius": 3.4, "arc": 210, "offset": 0.3, "damage": 30, "kind": "light", "force": 3.0}]},
	"atk2": {"cancel": 0.25, "lunge": 3.5, "lunge_t": 0.16, "hits": [
		{"radius": 3.4, "arc": 210, "offset": 0.3, "damage": 30, "kind": "light", "force": 3.0}]},
	"atk3": {"cancel": 0.32, "lunge": 7.0, "lunge_t": 0.22, "hits": [
		{"radius": 3.9, "arc": 70, "offset": 1.0, "damage": 38, "kind": "heavy", "force": 5.0}]},
	"atk4": {"cancel": 0.42, "lunge": 2.5, "lunge_t": 0.3, "hits": [
		{"radius": 3.3, "arc": 360, "damage": 26, "kind": "light", "force": 3.5, "radial": true}]},
	"atk5": {"cancel": 0.42, "lunge": 4.0, "lunge_t": 0.28, "hits": [
		{"radius": 3.6, "arc": 130, "offset": 1.2, "damage": 45, "kind": "heavy", "force": 6.0, "fx": "small_wave"}]},
	"atk6": {"cancel": 0.8, "lunge": 2.0, "lunge_t": 0.6, "hits": [
		{"radius": 3.5, "arc": 360, "damage": 22, "kind": "light", "force": 2.5, "radial": true},
		{"radius": 3.5, "arc": 360, "damage": 22, "kind": "light", "force": 2.5, "radial": true},
		{"radius": 3.5, "arc": 360, "damage": 22, "kind": "light", "force": 2.5, "radial": true},
		{"radius": 4.3, "arc": 360, "damage": 60, "kind": "knockdown", "force": 9.0, "radial": true,
			"fx": "wave", "stop": true}]},
	"charge1": {"cancel": 0.6, "lunge": 4.0, "lunge_t": 0.3, "armor": true, "hits": [
		{"radius": 3.4, "arc": 140, "offset": 0.8, "damage": 42, "kind": "launch", "lift": 10.5, "force": 2.0,
			"guard_break": true, "fx": "small_wave"}]},
	"charge2": {"cancel": 0.95, "lunge": 2.5, "lunge_t": 0.8, "armor": true, "hits": [
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.2, "arc": 60, "offset": 1.0, "damage": 19, "kind": "light", "force": 1.5, "guard_break": true},
		{"radius": 4.4, "arc": 70, "offset": 1.0, "damage": 45, "kind": "heavy", "force": 8.0, "guard_break": true,
			"stop": true}]},
	"charge3": {"cancel": 0.85, "lunge": 5.5, "lunge_t": 0.5, "armor": true, "hits": [
		{"radius": 5.8, "arc": 360, "damage": 70, "kind": "launch", "lift": 8.5, "force": 6.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	"charge4": {"cancel": 1.15, "lunge": 1.5, "lunge_t": 1.0, "armor": true, "hits": [
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 3.7, "arc": 360, "damage": 22, "kind": "light", "force": 2.0, "radial": true, "guard_break": true},
		{"radius": 4.5, "arc": 360, "damage": 50, "kind": "blast", "lift": 7.0, "force": 11.0, "radial": true,
			"guard_break": true, "fx": "wave", "stop": true}]},
	"musou": {"cancel": 9.0, "lunge": 2.5, "lunge_t": 2.0, "armor": true, "hits": [
		{"radius": 5.2, "arc": 360, "damage": 48, "kind": "launch", "lift": 5.0, "force": 2.0, "radial": true,
			"guard_break": true, "fx": "fury"},
		{"radius": 5.2, "arc": 360, "damage": 48, "kind": "light", "lift": 5.0, "force": 2.0, "radial": true,
			"guard_break": true, "fx": "fury"}]},
}

var cam: CameraRig
var combo_step := 0
var queued := ""
var fury := 0.0
var trail: WeaponTrail
var aura: CPUParticles3D
var _dodge_dir := Vector3.ZERO
var _step_t := 0.0
var _power := 1.0
var _wish := Vector3.ZERO
var _last_hp_emit := -1.0


func _init() -> void:
	team = Game.TEAM_REBEL
	model_name = "hero"
	display_name = "Mara Kade"
	max_hp = 1400.0
	move_speed = 7.6
	weight = 2.5
	radius = 0.45
	getup_invuln = true


func _ready() -> void:
	super._ready()
	Game.player = self
	_setup_trail()
	_setup_aura()
	_setup_marker()
	hp_changed.emit(hp, max_hp)
	fury_changed.emit(fury, FURY_MAX)


func _setup_trail() -> void:
	if skeleton == null:
		return
	var ba := BoneAttachment3D.new()
	ba.bone_name = "weapon"
	skeleton.add_child(ba)
	var base := Node3D.new()
	base.position = Vector3(0, 0, 1.15)
	ba.add_child(base)
	var tip := Node3D.new()
	tip.position = Vector3(0, 0, 1.95)
	ba.add_child(tip)
	trail = WeaponTrail.new()
	trail.base_node = base
	trail.tip_node = tip
	add_child(trail)


## Faint red ring on the ground so Mara is easy to find in a crowd.
func _setup_marker() -> void:
	var ring := MeshInstance3D.new()
	var t := TorusMesh.new()
	t.inner_radius = 0.72
	t.outer_radius = 0.84
	t.rings = 32
	t.ring_segments = 4
	ring.mesh = t
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.albedo_color = Color(1.0, 0.25, 0.12, 0.55)
	ring.material_override = m
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ring.scale = Vector3(1, 0.04, 1)
	ring.position.y = 0.06
	add_child(ring)


func _setup_aura() -> void:
	aura = CPUParticles3D.new()
	aura.amount = 40
	aura.lifetime = 0.8
	aura.emitting = false
	aura.local_coords = false
	var q := QuadMesh.new()
	q.size = Vector2(0.18, 0.18)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = preload("res://assets/textures/particle_soft.png")
	q.material = m
	aura.mesh = q
	aura.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	aura.emission_sphere_radius = 0.7
	aura.direction = Vector3.UP
	aura.spread = 30.0
	aura.initial_velocity_min = 0.6
	aura.initial_velocity_max = 2.0
	aura.gravity = Vector3(0, 1.5, 0)
	aura.color = Color(1.0, 0.25, 0.1)
	aura.position = Vector3(0, 1.0, 0)
	add_child(aura)


# --- input & control ----------------------------------------------------------------------

func _tick(delta: float) -> void:
	extra_vel = Vector3.ZERO
	var iv := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	_wish = Vector3.ZERO
	if cam:
		_wish = cam.flat_right() * iv.x + cam.flat_forward() * (-iv.y)
	if _wish.length() > 1.0:
		_wish = _wish.normalized()
	aura.emitting = fury >= FURY_MAX or attack_name == "musou" and state == State.ATTACK

	var can_act := state in [State.IDLE, State.MOVE]
	if Input.is_action_just_pressed("musou"):
		if fury >= FURY_MAX and state in [State.IDLE, State.MOVE, State.ATTACK, State.HIT] \
				and attack_name != "musou":
			_start_musou()
			return
	if can_act:
		if Input.is_action_just_pressed("attack"):
			combo_step = 0
			_light()
			return
		if Input.is_action_just_pressed("charge"):
			combo_step = 0
			_charge()
			return
		if Input.is_action_just_pressed("dodge"):
			_dodge()
			return
		_locomotion(delta)
	elif state == State.ATTACK:
		_attack_control(delta)


func _locomotion(delta: float) -> void:
	if _wish.length() > 0.12:
		state = State.MOVE
		move_dir = _wish
		face(_wish, 14.0, delta)
		play("run", 0.15, clampf(_wish.length() * 1.1, 0.6, 1.1))
		_step_t -= delta * _wish.length()
		if _step_t <= 0.0:
			_step_t = 0.31
			Sfx.play("footstep", global_position, -14.0, 1.0, 0.12, 0.05)
	else:
		if state == State.MOVE:
			state = State.IDLE
		move_dir = Vector3.ZERO
		play("idle", 0.2)


func _attack_control(_delta: float) -> void:
	move_dir = Vector3.ZERO
	var data: Dictionary = ATK.get(attack_name, {})
	var t := attack_t()
	if attack_name == "dodge":
		var k := clampf(1.0 - t / 0.36, 0.0, 1.0)
		extra_vel = _dodge_dir * 17.0 * k
		invuln = t > 0.02 and t < 0.34
		return
	# lunge forward during the first part of the swing
	if t < float(data.get("lunge_t", 0.0)):
		var lunge: float = data.get("lunge", 0.0)
		if _wish.length() > 0.1 and attack_name in ["musou", "charge4", "atk6", "charge2"]:
			extra_vel = _wish * lunge * 1.6
		else:
			extra_vel = forward() * lunge
	# input buffer
	if Input.is_action_just_pressed("attack"):
		queued = "light"
	elif Input.is_action_just_pressed("charge"):
		queued = "charge"
	elif Input.is_action_just_pressed("dodge"):
		queued = "dodge"
	var cancel: float = data.get("cancel", attack_len)
	if t >= cancel and queued != "":
		var q := queued
		queued = ""
		if q == "light" and attack_name in COMBO and combo_step < COMBO.size():
			_light()
		elif q == "charge" and attack_name in COMBO:
			_charge()
		elif q == "dodge":
			_dodge()


func _auto_face() -> void:
	var dir := _wish if _wish.length() > 0.2 else forward()
	var best: Node = null
	var best_score := INF
	for u in Game.units_near(global_position, 6.5, Game.TEAM_REGIME):
		var to := flat_to(u.global_position)
		var ang := dir.angle_to(to.normalized()) if to.length() > 0.1 else 0.0
		if ang > deg_to_rad(75):
			continue
		var score := to.length() + ang * 2.0
		if score < best_score:
			best_score = score
			best = u
	if best:
		face_now(flat_to(best.global_position))
	elif _wish.length() > 0.2:
		face_now(_wish)


func _light() -> void:
	var n: String = COMBO[combo_step]
	combo_step += 1
	_begin(n, 1.0)


func _charge() -> void:
	var idx := clampi(combo_step, 0, CHARGE_FOR.size() - 1)
	combo_step = 0
	_begin(CHARGE_FOR[idx], 1.35 if idx >= 4 else 1.0)


func _begin(n: String, power: float) -> void:
	_auto_face()
	_power = power
	queued = ""
	super_armor = bool(ATK.get(n, {}).get("armor", false))
	start_attack(n, 1.0, 0.06)
	if trail:
		trail.emitting = n != "dodge"
		trail.color = Color(1.0, 0.25, 0.12) if n == "musou" or n.begins_with("charge") else Color(1.0, 0.62, 0.3)


func _dodge() -> void:
	_dodge_dir = _wish.normalized() if _wish.length() > 0.2 else -forward()
	face_now(_dodge_dir if _wish.length() > 0.2 else forward())
	combo_step = 0
	super_armor = false
	start_attack("dodge", 1.0, 0.05)
	if trail:
		trail.emitting = false
	Sfx.play("swing", global_position, -6.0, 0.7)


func _start_musou() -> void:
	fury = 0.0
	fury_changed.emit(fury, FURY_MAX)
	combo_step = 0
	invuln = true
	vy = 0.0
	position.y = 0.0
	knock = Vector3.ZERO
	_begin("musou", 1.0)
	invuln = true
	Sfx.play("battle_cry", null, 2.0, 1.0, 0.02)
	Sfx.play("whoosh_super", global_position, 0.0)
	Fx.shockwave(global_position, 4.0, Color(1.0, 0.2, 0.1))
	Fx.flash_light(global_position + Vector3(0, 2, 0), Color(1.0, 0.2, 0.1), 6.0, 12.0, 0.8)
	if cam:
		cam.set_zoom(9.5, 70.0)
	Game.say("REVOLUTIONARY FURY!", Color(1.0, 0.3, 0.2))


func _on_attack_hit(n: String, i: int) -> void:
	var data: Dictionary = ATK.get(n, {})
	var list: Array = data.get("hits", [])
	if list.is_empty():
		return
	var p: Dictionary = list[mini(i, list.size() - 1)].duplicate()
	var is_final_musou := n == "musou" and i == attack_hits.size() - 1
	if is_final_musou:
		p = {"radius": 9.5, "arc": 360, "damage": 260, "kind": "blast", "lift": 12.0, "force": 15.0,
			"radial": true, "guard_break": true}
	p["damage"] = float(p.get("damage", 20)) * _power
	if _power > 1.0:
		p["radius"] = float(p.get("radius", 3.0)) * 1.15
	p["spark"] = Color(1.0, 0.3, 0.15) if n == "musou" else Color(1.0, 0.65, 0.3)
	var landed := Combat.melee(self, p)
	# feedback
	var heavy := String(p.get("kind", "light")) != "light"
	Sfx.play("swing_heavy" if heavy else "swing", global_position + Vector3(0, 1.2, 0), -4.0)
	if landed > 0:
		Sfx.play("hit_heavy" if heavy else "hit", global_position + forward() * 1.5 + Vector3(0, 1, 0),
				-1.0 if heavy else -3.0)
		for k in landed:
			Game.add_hit()
		if n != "musou":
			add_fury(landed * (0.5 if n.begins_with("charge") else 0.85))
		Game.shake(0.25 if heavy else 0.12)
	var fx := String(p.get("fx", ""))
	var front := global_position + forward() * float(p.get("offset", 0.0))
	if is_final_musou:
		Fx.explosion(global_position, 1.6)
		Game.hitstop(0.12, 0.05)
		if cam:
			cam.set_zoom(7.2, 62.0)
	elif fx == "wave":
		Fx.shockwave(global_position, float(p.get("radius", 4.0)), Color(1.0, 0.55, 0.2))
		Sfx.play("hit_heavy", global_position, 0.0, 0.8)
		Game.shake(0.45)
		if landed > 0:
			Game.hitstop(0.06, 0.08)
	elif fx == "small_wave":
		Fx.dust(front, 1.0)
	elif fx == "fury":
		Fx.fury_burst(global_position)
	if p.get("stop", false) and landed > 0 and fx != "wave":
		Game.hitstop(0.05, 0.1)


func _on_attack_end(n: String) -> void:
	if n == "musou":
		invuln = false
		if cam:
			cam.set_zoom(7.2, 62.0)
	if n == "dodge":
		invuln = false
	super_armor = false
	if trail:
		trail.emitting = false
	if not n in COMBO or combo_step >= COMBO.size():
		combo_step = 0
	extra_vel = Vector3.ZERO
	var q := queued
	queued = ""
	if q == "light" and n in COMBO and combo_step < COMBO.size():
		_light()
		return
	if q == "charge" and n in COMBO:
		_charge()
		return
	combo_step = 0
	_to_idle()


func _interrupt() -> void:
	super._interrupt()
	if trail:
		trail.emitting = false
	combo_step = 0
	queued = ""
	super_armor = false
	if attack_name == "musou" or attack_name == "dodge":
		invuln = false


func add_fury(v: float) -> void:
	var was_full := fury >= FURY_MAX
	fury = minf(FURY_MAX, fury + v)
	fury_changed.emit(fury, FURY_MAX)
	if fury >= FURY_MAX and not was_full:
		Sfx.play("whoosh_super", null, -10.0, 1.4)
		Game.say("Fury ready! Press Q / B", Color(1.0, 0.4, 0.25))


func _react(kind: String, dir: Vector3, h: Dictionary) -> void:
	# stray bullets don't interrupt Mara's swings
	if kind == "bullet" and state == State.ATTACK:
		return
	super._react(kind, dir, h)


func _on_damaged(h: Dictionary) -> void:
	var dmg: float = h.get("damage", 0.0)
	add_fury(dmg * 0.06)
	hp_changed.emit(hp, max_hp)
	Sfx.play("player_hurt", null, -4.0, 1.0, 0.05, 0.4)
	Game.shake(0.2)


func heal(amount: float) -> void:
	super.heal(amount)
	hp_changed.emit(hp, max_hp)


func _on_death(_h: Dictionary) -> void:
	hp_changed.emit(0.0, max_hp)
	if trail:
		trail.emitting = false
	aura.emitting = false


func _fade_out() -> void:
	pass  # the player's body stays


func celebrate() -> void:
	state = State.GUARD
	invuln = true
	move_dir = Vector3.ZERO
	if trail:
		trail.emitting = false
	play("victory", 0.3)
