class_name Ally
extends Unit
## Rebel fighters. They follow the hero and attack nearby Directorate soldiers.

var target: Unit
var damage := 16.0
var cooldown := 0.0
var _think := 0.0
var _follow_offset := Vector3.ZERO
var home := Vector3.ZERO
var guard_home := false
var guard_dir := Vector3.ZERO   # sentries look out over their barricade


func _init() -> void:
	team = Game.TEAM_REBEL
	model_name = "rebel_a" if randf() < 0.5 else "rebel_b"
	max_hp = 220.0
	move_speed = randf_range(5.4, 6.2)
	radius = 0.42
	var a := randf() * TAU
	_follow_offset = Vector3(cos(a), 0, sin(a)) * randf_range(2.5, 5.0)


func _ready() -> void:
	super._ready()
	home = global_position


func _tick(delta: float) -> void:
	move_dir = Vector3.ZERO
	cooldown -= delta
	_think -= delta
	if _think <= 0.0:
		_think = randf_range(0.3, 0.6)
		_choose_target()
	if state == State.ATTACK:
		if target and is_instance_valid(target) and attack_t() < 0.4:
			face(flat_to(target.global_position), 6.0, delta)
		return
	if not state in [State.IDLE, State.MOVE]:
		return
	if target and is_instance_valid(target) and not target.dead:
		var to := flat_to(target.global_position)
		var d := to.length()
		if d > 2.3:
			nav_move(target.global_position, 1.0, delta)
			face(move_dir, 10.0, delta)
		else:
			face(to, 10.0, delta)
			if cooldown <= 0.0:
				start_attack("attack" if randf() < 0.6 else "attack2", 1.1)
				face_now(to)
				cooldown = randf_range(1.2, 2.4)
				return
	else:
		var goal := home
		var p := Game.player as Unit
		if not guard_home and p and not p.dead:
			goal = p.global_position + _follow_offset
		var d := flat_to(goal).length()
		if d > (0.8 if guard_dir != Vector3.ZERO else 2.0):
			nav_move(goal, 1.0 if d > 8.0 else 0.55, delta)
			face(move_dir, 8.0, delta)
		elif guard_home and guard_dir != Vector3.ZERO:
			face(guard_dir, 4.0, delta)
	var sp := move_dir.length()
	if sp > 0.05:
		state = State.MOVE
		play("run", 0.15, clampf(sp * move_speed / 4.6, 0.5, 1.4))
	else:
		state = State.IDLE
		play("idle", 0.2)


func _choose_target() -> void:
	var center := global_position
	var p := Game.player as Unit
	if not guard_home and p and not p.dead and global_position.distance_to(p.global_position) > 20.0:
		target = null  # catch up with the hero first
		return
	target = Game.nearest_unit(center, 16.0, Game.TEAM_REGIME) as Unit


func _on_attack_hit(_n: String, _i: int) -> void:
	var landed := Combat.melee(self, {"radius": 2.5, "arc": 100, "offset": 0.8, "damage": damage,
		"kind": "light", "force": 2.5, "spark": Color(0.6, 0.8, 1.0)})
	Sfx.play("swing", global_position + Vector3(0, 1.2, 0), -10.0)
	if landed > 0:
		Sfx.play("hit", global_position + forward() + Vector3(0, 1, 0), -8.0)


func _on_death(_h: Dictionary) -> void:
	Sfx.play("pain", global_position + Vector3(0, 1.4, 0), -6.0, 1.1)
	Game.add_morale(-0.5)


func cheer() -> void:
	if dead:
		return
	state = State.GUARD
	move_dir = Vector3.ZERO
	play("cheer", 0.3)
