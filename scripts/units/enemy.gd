class_name Enemy
extends Unit
## Soldiers of the Directorate. Crowds surround the target and only a few
## attack at once (melee tokens), riflemen keep their distance and shoot,
## shield troopers block frontal blows, officers guard and combo, and
## Grand Marshal Vorn has super armor, a poise meter and phase changes.
## Flamethrower troopers spray burning cones (their fuel tanks explode when
## they fall) and snipers on the watchtowers aim with a visible laser before
## they fire - strike the tower to bring them down. Attack dogs run in packs and
## lunge, riot police lob tear gas, and duelists challenge the hero (see Duel).

signal phase_changed(enemy: Enemy, phase: int)

enum Kind { GRUNT, RIFLE, SHIELD, OFFICER, BOSS, FLAMER, SNIPER, DOG, RIOT, DUELIST }

var kind := Kind.GRUNT
var target: Unit
var home := Vector3.ZERO
var aggro := false
var aggro_range := 18.0
var leash := 70.0
var damage := 20.0
var has_token := false
var cooldown := 0.0
var attack_set: Array = ["attack"]
var drop_chance := 0.05
var outpost: Node
var perch_tower: Node3D = null   # the watchtower a sniper stands on
var boss_phase := 0
var poise := 0.0
var poise_max := 650.0
var _think := 0.0
var _ring_angle := 0.0
var _ring_r := 4.0
var _strafe := 1.0
var _guard_t := 0.0
const GUARD_MAX := 70.0
var guard_hp := GUARD_MAX         # shield troopers: every blocked blow wears the guard down
var _guard_rest := 0.0            # seconds until a worn guard starts to recover
var _charge_t := 0.0
var passive := 0   # 1 = flee in panic, 2 = cheer (the hero has fallen), 3 = watch a duel
var watch_at := Vector3.ZERO
var _flee_dir := Vector3.ZERO
var _jet: CPUParticles3D       # flamethrower
var _jet_light: OmniLight3D
var _jet_snd: AudioStreamPlayer3D
var _flame_tick := 0.0
var _laser: MeshInstance3D     # sniper
var _laser_mat: StandardMaterial3D
var _glint: MeshInstance3D
var _aim_point := Vector3.ZERO
var _gas_cd := 0.0             # riot police: tear gas
var _barked := false           # dogs
var duel: Node                 # duelists: the Duel they started
var _blind_t := 0.0            # caught in a smoke screen


func configure(k: int) -> Enemy:
	kind = k
	team = Game.TEAM_REGIME
	_strafe = 1.0 if randf() < 0.5 else -1.0
	_ring_r = randf_range(3.4, 5.2)
	cooldown = randf_range(0.5, 2.0)
	match k:
		Kind.GRUNT:
			model_name = "soldier"
			max_hp = 60.0
			move_speed = randf_range(4.2, 4.8)
			damage = 15.0
		Kind.RIFLE:
			model_name = "soldier"
			max_hp = 50.0
			move_speed = 4.2
			damage = 18.0
			aggro_range = 26.0
			attack_set = ["shoot"]
		Kind.SHIELD:
			model_name = "shield_trooper"
			max_hp = 140.0
			move_speed = 3.7
			damage = 20.0
			weight = 1.8
			drop_chance = 0.1
		Kind.OFFICER:
			model_name = "officer"
			max_hp = 1000.0 * Game.difficulty
			move_speed = 5.2
			damage = 42.0
			weight = 2.5
			named = true
			aggro_range = 24.0
			attack_set = ["attack", "attack2"]
			drop_chance = 1.0
		Kind.BOSS:
			model_name = "general"
			max_hp = 9000.0 * Game.difficulty
			move_speed = 4.8
			damage = 75.0
			weight = 8.0
			radius = 0.75
			named = true
			super_armor = true
			aggro_range = 40.0
			leash = 200.0
			attack_set = ["attack", "attack2", "attack3"]
			drop_chance = 0.0
		Kind.FLAMER:
			model_name = "flamer"
			max_hp = 130.0
			move_speed = 3.9
			damage = 6.0  # per flame tick (every 0.15 s)
			weight = 1.7
			aggro_range = 20.0
			attack_set = ["flame"]
			drop_chance = 0.15
		Kind.SNIPER:
			model_name = "sniper"
			max_hp = 45.0
			move_speed = 4.0
			damage = 55.0
			aggro_range = 52.0
			leash = 100.0
			attack_set = ["shoot"]
			drop_chance = 0.2
		Kind.DOG:
			model_name = _model_or("dog", "soldier")
			max_hp = 42.0
			move_speed = randf_range(8.0, 9.0)
			damage = 12.0
			weight = 0.8
			radius = 0.4
			aggro_range = 24.0
			drop_chance = 0.02
		Kind.RIOT:
			model_name = _model_or("riot_police", "shield_trooper")
			max_hp = 110.0
			move_speed = 4.0
			damage = 18.0
			weight = 1.6
			aggro_range = 22.0
			attack_set = ["attack", "attack2"]
			drop_chance = 0.12
			_gas_cd = randf_range(3.0, 8.0)
		Kind.DUELIST:
			model_name = _model_or("duelist", "officer")
			max_hp = 1500.0 * Game.difficulty
			move_speed = 5.6
			damage = 46.0
			weight = 2.5
			named = true
			aggro_range = 24.0
			attack_set = ["attack", "attack2"]
			drop_chance = 1.0
	damage *= Game.difficulty
	return self


static func _model_or(want: String, fallback: String) -> String:
	return want if ResourceLoader.exists("res://assets/models/%s.glb" % want) else fallback


func _ready() -> void:
	super._ready()
	home = global_position
	if kind == Kind.BOSS:
		model.scale = Vector3.ONE  # model is already built at 1.32x
	elif kind == Kind.FLAMER:
		_jet = Fx.make_flame_jet(5.5)
		_jet.position = Vector3(-0.15, 1.2, 1.0)
		add_child(_jet)
		_jet_light = OmniLight3D.new()
		_jet_light.light_color = Color(1.0, 0.5, 0.15)
		_jet_light.light_energy = 0.0
		_jet_light.omni_range = 7.0
		_jet_light.position = Vector3(0, 1.4, 2.5)
		add_child(_jet_light)
		_jet_snd = Sfx.loop3d(self, "flamethrower_loop", 0.0, 40.0, 7.0, false)
	elif kind == Kind.SNIPER:
		_laser = MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(0.035, 0.035, 1.0)
		_laser.mesh = bm
		_laser_mat = StandardMaterial3D.new()
		_laser_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_laser_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_laser_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		_laser_mat.albedo_color = Color(1.0, 0.1, 0.05, 0.5)
		_laser.material_override = _laser_mat
		_laser.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_laser.top_level = true
		_laser.visible = false
		if _glint:
			_glint.visible = false
		add_child(_laser)
		# the scope glints while the sniper aims, so the shooter can be spotted from afar
		_glint = MeshInstance3D.new()
		var q := QuadMesh.new()
		q.size = Vector2(0.9, 0.9)
		_glint.mesh = q
		var gm := StandardMaterial3D.new()
		gm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		gm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		gm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		gm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		gm.no_depth_test = true
		var tex := GradientTexture2D.new()
		tex.fill = GradientTexture2D.FILL_RADIAL
		tex.fill_from = Vector2(0.5, 0.5)
		tex.fill_to = Vector2(1.0, 0.5)
		var gr := Gradient.new()
		gr.set_color(0, Color(1.0, 0.95, 0.85, 1.0))
		gr.set_color(1, Color(1.0, 0.2, 0.1, 0.0))
		tex.gradient = gr
		gm.albedo_texture = tex
		_glint.material_override = gm
		_glint.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_glint.position = Vector3(0, 1.62, 0.5)
		_glint.visible = false
		add_child(_glint)


## Puts a sniper on a watchtower platform.
func perch(height: float) -> void:
	ground_y = height
	position.y = height
	if Game.level and Game.level.has_method("tower_at"):
		perch_tower = Game.level.tower_at(global_position if is_inside_tree() else position)


## The platform is gone (the tower came down): a fall from that height is not survived.
func fall_from_perch(dir: Vector3) -> void:
	perch_tower = null
	if dead or ground_y <= 1.0:
		return
	var d := dir + Vector3(randf_range(-0.4, 0.4), 0.0, randf_range(-0.4, 0.4))
	take_hit({"damage": hp + max_hp, "kind": "launch", "dir": d.normalized(), "force": 6.0, "lift": 4.0,
		"source": Game.player, "guard_break": true})


func max_attackers() -> int:
	return 2 + int(round(Game.difficulty)) if target == Game.player else 2


# --- AI ---------------------------------------------------------------------------------------

func _tick(delta: float) -> void:
	move_dir = Vector3.ZERO
	if perch_tower != null and (not is_instance_valid(perch_tower) or not perch_tower.standing()):
		fall_from_perch(-forward())
		return
	if kind == Kind.SHIELD and guard_hp < GUARD_MAX:
		_guard_rest -= delta
		if _guard_rest <= 0.0:
			guard_hp = minf(GUARD_MAX, guard_hp + 22.0 * delta)
	if passive > 0:
		_passive(delta)
		return
	if _blind_t > 0.0:
		_blind_t -= delta
		if state in [State.IDLE, State.MOVE]:
			_stumble(delta)
			return
	cooldown -= delta
	_gas_cd -= delta
	_think -= delta
	if _think <= 0.0:
		_think = randf_range(0.25, 0.5)
		_choose_target()
	match state:
		State.IDLE, State.MOVE:
			_decide(delta)
			if state == State.IDLE or state == State.MOVE:
				_locomotion_anim()
		State.ATTACK:
			_attack_control(delta)
		State.GUARD:
			_guard_t -= delta
			if target:
				face(flat_to(target.global_position), 6.0, delta)
			if _guard_t <= 0.0:
				_to_idle()


func _passive(delta: float) -> void:
	_release()
	if not state in [State.IDLE, State.MOVE, State.GUARD]:
		return
	if ground_y > 0.0:
		ground_y = 0.0  # snipers climb down
	if passive == 3:
		state = State.GUARD
		face(flat_to(watch_at), 6.0, delta)
		play("cheer" if has_anim("cheer") else "idle", 0.3)
		return
	if passive == 2 or Game.player == null:
		state = State.GUARD
		play("cheer" if has_anim("cheer") else "idle", 0.3)
		return
	if _flee_dir == Vector3.ZERO:
		_flee_dir = -flat_to(Game.player.global_position).normalized().rotated(Vector3.UP, randf_range(-0.6, 0.6))
	state = State.MOVE
	nav_move(global_position + _flee_dir * 25.0, 1.15, delta)
	face(move_dir, 8.0, delta)
	play_run(0.15, 1.2)


## Caught in smoke: can't see, can't aim, stumbles about coughing.
func blind(t: float) -> void:
	if kind == Kind.BOSS or kind == Kind.DUELIST:
		return
	_blind_t = maxf(_blind_t, t)
	_release()


func _stumble(delta: float) -> void:
	if _flee_dir == Vector3.ZERO or randf() < 0.02:
		_flee_dir = Vector3(randf_range(-1, 1), 0, randf_range(-1, 1)).normalized()
	move_dir = _flee_dir * 0.35
	face(move_dir, 3.0, delta)
	state = State.MOVE
	play_run(0.2, 0.5)
	if randf() < 0.004:
		Sfx.play("cough", global_position + Vector3(0, 1.5, 0), -10.0, 1.0, 0.1, 1.0)


## Leaves the battlefield (used when the Directorate's soldiers flee).
func vanish() -> void:
	if dead:
		return
	if crowd:
		Game.crowd.drop(self)   # far off and fleeing: it just goes
	dead = true
	sinking = true
	Game.unregister(self)
	collision_layer = 0
	var t := create_tween()
	t.tween_property(self, "position:y", position.y - 2.2, 1.4)
	t.tween_callback(queue_free)


func _choose_target() -> void:
	var p := Game.player as Unit
	if duel != null and p and not p.dead:
		target = p   # a duelist has eyes only for the hero
		aggro = true
		return
	var best: Unit = null
	var bd := INF
	if p and not p.dead:
		best = p
		bd = global_position.distance_to(p.global_position) * 0.85
	for u in Game.units_near(global_position, 14.0, Game.TEAM_REBEL):
		if u == p:
			continue
		var d := global_position.distance_to(u.global_position)
		if d < bd:
			bd = d
			best = u
	if not aggro:
		if best and bd < aggro_range:
			alert()
		else:
			best = null
	elif bd > leash:
		aggro = false
		best = null
	if best != target:
		_release()
		target = best
		if target:
			var off := global_position - target.global_position
			_ring_angle = atan2(off.z, off.x)
	if target != null and target.crowd and not crowd:
		target.wake()   # a fully simulated foe is coming for it


## Wake up this soldier and its comrades nearby.
func alert() -> void:
	if aggro:
		return
	aggro = true
	if kind == Kind.DOG and not _barked:
		_barked = true
		Sfx.play("dog_bark", global_position + Vector3(0, 0.8, 0), -2.0, randf_range(0.9, 1.1), 0.1, 0.4)
	for u in Game.units_near(global_position, 12.0, Game.TEAM_REGIME):
		if u is Enemy and not u.aggro:
			u.aggro = true


func _release() -> void:
	if has_token:
		Game.release_token(target, self)
	has_token = false


func _locomotion_anim() -> void:
	var sp := move_dir.length()
	if sp > 0.05:
		state = State.MOVE
		play_run(0.15, clampf(sp * move_speed / 4.6, 0.5, 1.4))
	else:
		state = State.IDLE
		play("idle", 0.2)


func _decide(delta: float) -> void:
	if target == null or target.dead:
		var to_home := flat_to(home)
		if to_home.length() > 4.0:
			nav_move(home, 0.6, delta)
			face(move_dir, 6.0, delta)
		return
	var to := flat_to(target.global_position)
	var d := to.length()
	match kind:
		Kind.RIFLE:
			_rifle(d, to, delta)
		Kind.BOSS:
			_boss(d, to, delta)
		Kind.FLAMER:
			_flamer(d, to, delta)
		Kind.SNIPER:
			_sniper(d, to, delta)
		_:
			_melee(d, to, delta)


func _melee(d: float, to: Vector3, delta: float) -> void:
	var reach := 2.3 if kind in [Kind.GRUNT, Kind.SHIELD, Kind.RIOT] else 2.7
	if kind == Kind.DOG:
		reach = 3.6   # dogs leap at their prey
	if kind == Kind.RIOT and _gas_cd <= 0.0 and d > 6.0 and d < 15.0 and has_anim("throw"):
		_gas_cd = randf_range(9.0, 14.0)
		face_now(to)
		start_attack("throw")
		return
	if d > 9.0:
		_release()
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 10.0, delta)
		return
	if not has_token and cooldown <= 0.0:
		if kind == Kind.OFFICER or kind == Kind.DUELIST:
			has_token = true
		else:
			has_token = Game.take_token(target, self, max_attackers())
	if has_token:
		face(to, 10.0, delta)
		if d > reach:
			move_dir = to.normalized()
		elif cooldown <= 0.0:
			_start_melee(to)
	else:
		_surround(to, delta)


func _surround(to: Vector3, delta: float) -> void:
	_ring_angle += delta * 0.22 * _strafe
	var tp := target.global_position + Vector3(cos(_ring_angle), 0.0, sin(_ring_angle)) * _ring_r
	var to_p := flat_to(tp)
	if to_p.length() > 0.8:
		move_dir = to_p.normalized() * clampf(to_p.length() / 3.0, 0.3, 0.9)
	face(to, 8.0, delta)


func _start_melee(to: Vector3) -> void:
	face_now(to)
	var a: String = attack_set.pick_random()
	start_attack(a, 1.15 if kind == Kind.OFFICER or kind == Kind.DUELIST else 1.0)
	# elites now and then put everything into a blow that no guard stops: a red flash warns of it
	if target == Game.player:
		if kind == Kind.DUELIST and a == "attack2" or kind == Kind.OFFICER and a == "attack" and randf() < 0.4:
			mark_unblockable(0.5)
	match kind:
		Kind.OFFICER, Kind.DUELIST:
			cooldown = randf_range(0.6, 1.5)
		Kind.DOG:
			cooldown = randf_range(1.2, 2.4)
			Sfx.play("dog_growl", global_position + Vector3(0, 0.7, 0), -6.0, randf_range(0.9, 1.1), 0.1, 0.8)
		_:
			cooldown = randf_range(2.2, 4.2)


func _rifle(d: float, to: Vector3, delta: float) -> void:
	face(to, 8.0, delta)
	if d < 7.0:
		move_dir = -to.normalized() * 0.8
	elif d > 24.0 or (Game.level and not Game.level.line_clear(global_position, target.global_position)):
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 8.0, delta)
	elif cooldown <= 0.0 and not Effects.in_smoke(target.global_position):
		start_attack("shoot")
		cooldown = randf_range(3.5, 6.5)
	else:
		move_dir = to.normalized().cross(Vector3.UP) * 0.3 * _strafe


func _flamer(d: float, to: Vector3, delta: float) -> void:
	if d > 4.8:
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 8.0, delta)
	elif cooldown <= 0.0:
		face_now(to)
		start_attack("flame")
		cooldown = randf_range(2.2, 3.6)
	else:
		face(to, 6.0, delta)
		move_dir = to.normalized().cross(Vector3.UP) * 0.35 * _strafe


func _sniper(d: float, to: Vector3, delta: float) -> void:
	face(to, 5.0, delta)
	if ground_y > 1.0:  # on a watchtower: never moves, only aims and fires
		if cooldown <= 0.0 and d < 55.0 and _line_of_sight(target):
			start_attack("shoot", 0.45)
			cooldown = randf_range(3.5, 5.5)
		return
	if d < 9.0:
		move_dir = -to.normalized() * 0.8
	elif d > 32.0 or not _line_of_sight(target):
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 8.0, delta)
	elif cooldown <= 0.0:
		start_attack("shoot", 0.55)
		cooldown = randf_range(4.0, 6.0)


func _line_of_sight(u: Unit) -> bool:
	if Effects.in_smoke(u.global_position) or Effects.in_smoke(global_position):
		return false
	var from := global_position + Vector3(0, 1.6, 0)
	var to := u.global_position + Vector3(0, 1.2, 0)
	var q := PhysicsRayQueryParameters3D.create(from, to, 1)
	return get_world_3d().direct_space_state.intersect_ray(q).is_empty()


func _boss(d: float, to: Vector3, delta: float) -> void:
	face(to, 5.0, delta)
	if cooldown > 0.0:
		if d > 3.5:
			nav_move(target.global_position, 0.8, delta)
		return
	if d < 4.6:
		var r := randf()
		start_attack("attack" if r < 0.45 else ("attack3" if r < 0.75 else "attack2"))
		if attack_name == "attack2":
			mark_unblockable(0.55, 6.8, 1.5)
		face_now(to)
		cooldown = randf_range(0.8, 1.8) / (1.0 + boss_phase * 0.25)
	elif d < 11.0 and randf() < 0.5:
		start_attack("attack2")
		mark_unblockable(0.55, 6.8, 1.5)
		face_now(to)
		_charge_t = 0.7
		cooldown = randf_range(1.0, 2.0)
	else:
		nav_move(target.global_position, 1.0 + boss_phase * 0.15, delta)
		face(move_dir, 6.0, delta)
		play_run(0.2, 1.1)


func _attack_control(delta: float) -> void:
	extra_vel = Vector3.ZERO
	var t := attack_t()
	var first_hit := float(attack_hits[0]) if attack_hits.size() > 0 else attack_len
	if kind == Kind.FLAMER and attack_name == "flame":
		_flame_control(t, delta)
		return
	if kind == Kind.SNIPER and attack_name == "shoot":
		_aim_control(t, first_hit, delta)
		return
	if kind == Kind.DOG and attack_name == "attack":
		# the leap: closes the gap fast just before the bite
		if t > first_hit - 0.25 and t < first_hit + 0.05:
			extra_vel = forward() * 9.0
		elif target and is_instance_valid(target) and t < first_hit - 0.25:
			face(flat_to(target.global_position), 8.0, delta)
		return
	if target and is_instance_valid(target) and t < first_hit - 0.15:
		face(flat_to(target.global_position), 4.0 if kind != Kind.BOSS else 3.0, delta)
	if kind == Kind.BOSS and attack_name == "attack2" and _charge_t > 0.0 and target:
		# leaping slam: close the distance during the wind-up
		_charge_t -= delta
		var to := flat_to(target.global_position)
		if to.length() > 3.0:
			extra_vel = to.normalized() * minf(12.0, to.length() * 1.6)
	elif t > first_hit - 0.2 and t < first_hit + 0.05 and kind != Kind.RIFLE:
		extra_vel = forward() * 3.0


func _flame_control(t: float, delta: float) -> void:
	var spraying := t > 0.45 and t < 2.05
	if target and is_instance_valid(target):
		face(flat_to(target.global_position), 1.5, delta)  # slow sweep after the target
	if spraying and not _jet.emitting:
		if Sfx.stream("flame_start") != null:
			Sfx.play("flame_start", global_position + Vector3(0, 1.2, 0), -2.0, 1.0, 0.08, 0.2)
		else:
			Sfx.play("whoosh_super", global_position + Vector3(0, 1.2, 0), -6.0, 0.55, 0.1, 0.2)
	if _jet_snd:
		if spraying and not _jet_snd.playing:
			_jet_snd.play()
		elif not spraying and _jet_snd.playing:
			_jet_snd.stop()
	_jet.emitting = spraying
	_jet_light.light_energy = randf_range(2.0, 3.2) if spraying else 0.0
	if not spraying:
		return
	_flame_tick -= delta
	if _flame_tick <= 0.0:
		_flame_tick = 0.15
		Combat.melee(self, {"radius": 5.6, "arc": 46, "offset": 0.0, "damage": damage, "kind": "burn",
			"force": 1.0, "spark": Color(1.0, 0.45, 0.1)})


func _aim_control(t: float, hit_t: float, delta: float) -> void:
	# the laser tracks the target until shortly before the shot - dodge then!
	if target and is_instance_valid(target) and not target.dead and t < hit_t - 0.12:
		_aim_point = target.global_position + Vector3(0, 1.1, 0)
		face(flat_to(target.global_position), 6.0, delta)
	if _laser == null or t >= hit_t or _aim_point == Vector3.ZERO:
		if _laser:
			_laser.visible = false
			if _glint:
				_glint.visible = false
		return
	var muzzle := _muzzle()
	var dist := muzzle.distance_to(_aim_point)
	if dist < 0.5:
		return
	_laser.visible = true
	if _glint:
		_glint.visible = true
	_laser.global_transform = Transform3D(Basis.IDENTITY, (muzzle + _aim_point) * 0.5)
	_laser.look_at((muzzle + _aim_point) * 0.5 + (_aim_point - muzzle), Vector3.UP)
	_laser.scale = Vector3(1, 1, dist)
	var k := clampf(t / hit_t, 0.0, 1.0)
	var blink := 1.0 if k < 0.8 else (0.4 + 0.6 * float(int(t * 30.0) % 2))
	_laser_mat.albedo_color = Color(1.0, 0.12, 0.05, (0.15 + 0.7 * k) * blink)
	if _glint:
		_glint.scale = Vector3.ONE * (0.5 + 0.7 * k) * (0.6 + 0.4 * blink)


func _muzzle() -> Vector3:
	return global_position + Vector3(0, 1.52, 0) + forward() * 1.15


func _snipe() -> void:
	if _laser:
		_laser.visible = false
		if _glint:
			_glint.visible = false
	if _aim_point == Vector3.ZERO:
		return
	var muzzle := _muzzle()
	var b := Projectile.new()
	b.team = team
	b.damage = damage * Game.morale_mult(team)
	b.kind = "heavy"
	b.source = self
	get_parent().add_child(b)
	b.launch(muzzle, (_aim_point - muzzle).normalized() * 95.0)
	Fx.muzzle_flash(muzzle)
	if Sfx.stream("sniper_shot") != null:
		Sfx.play("sniper_shot", muzzle, 4.0, 1.0, 0.04, 0.05)
	else:
		Sfx.play("gunshot", muzzle, 2.0, 0.7, 0.05, 0.05)
	_aim_point = Vector3.ZERO


func _on_attack_hit(n: String, _i: int) -> void:
	if n == "shoot":
		if kind == Kind.SNIPER:
			_snipe()
		else:
			_fire()
		return
	if n == "throw" and kind == Kind.RIOT:
		if target and is_instance_valid(target):
			Thrown.launch(self, "gas", global_position + Vector3(0, 1.9, 0) + forward() * 0.5,
					target.global_position + target.velocity * 0.5)
		return
	var p := {"radius": 2.4, "arc": 90, "offset": 0.8, "damage": damage, "kind": "light", "force": 3.0}
	match kind:
		Kind.SHIELD:
			p = {"radius": 2.3, "arc": 110, "offset": 0.8, "damage": damage, "kind": "heavy", "force": 5.0}
		Kind.DOG:
			# a bite: knocks rebels flat, only staggers the hero
			p = {"radius": 1.9, "arc": 80, "offset": 0.9, "damage": damage, "kind": "light", "force": 3.0}
			for u in Game.units_near(global_position + forward() * 0.9, 1.9, Game.TEAM_REBEL):
				if u != Game.player and u is Unit and forward().dot(flat_to(u.global_position).normalized()) > 0.3:
					p["kind"] = "knockdown"
					break
			Sfx.play("dog_bark", global_position + Vector3(0, 0.7, 0), -8.0, 1.2, 0.1, 0.3)
		Kind.RIOT:
			p = {"radius": 2.5, "arc": 110, "offset": 0.8, "damage": damage, "kind": "heavy" if n == "attack2" else "light",
				"force": 4.0}
		Kind.DUELIST:
			if n == "attack":
				p = {"radius": 3.0, "arc": 120, "offset": 0.8, "damage": damage, "kind": "heavy", "force": 5.0}
			else:
				p = {"radius": 2.6, "arc": 60, "offset": 1.4, "damage": damage * 1.1, "kind": "knockdown", "force": 6.0}
		Kind.OFFICER:
			if n == "attack":
				p = {"radius": 2.9, "arc": 130, "offset": 0.7, "damage": damage, "kind": "heavy", "force": 5.0}
			else:
				p = {"radius": 3.1, "arc": 230, "offset": 0.4, "damage": damage * 0.8, "kind": "light", "force": 4.0}
		Kind.BOSS:
			match n:
				"attack":
					p = {"radius": 4.8, "arc": 230, "offset": 0.6, "damage": damage, "kind": "knockdown", "force": 9.0}
				"attack2":
					p = {"radius": 6.8, "arc": 360, "offset": 1.5, "damage": damage * 1.25, "kind": "launch",
						"lift": 9.0, "force": 7.0, "radial": true}
					var c := global_position + forward() * 1.5
					Fx.shockwave(c, 7.0, Color(1.0, 0.25, 0.15), 0.5)
					Fx.flash_light(c + Vector3(0, 1, 0), Color(1, 0.4, 0.2), 5.0, 12.0, 0.4)
					Sfx.play("explosion", c, -2.0, 1.3)
					Game.shake(0.7)
				_:
					p = {"radius": 4.4, "arc": 360, "damage": damage * 0.55, "kind": "heavy", "force": 7.0,
						"radial": true}
	p["guard_break"] = kind == Kind.BOSS or unblockable
	p["unblockable"] = unblockable
	p["spark"] = Color(1.0, 0.25, 0.15) if unblockable else Color(1.0, 0.85, 0.6)
	var landed := Combat.melee(self, p)
	if unblockable:
		_near_miss(float(p.get("radius", 3.0)) + float(p.get("offset", 0.0)))
	Sfx.play("swing_heavy" if kind == Kind.BOSS else "swing", global_position + Vector3(0, 1.2, 0), -6.0)
	if landed > 0:
		Sfx.play("hit_heavy" if kind == Kind.BOSS else "hit", global_position + forward() + Vector3(0, 1, 0), -4.0)


func _fire() -> void:
	if target == null or not is_instance_valid(target):
		return
	var muzzle := global_position + Vector3(0, 1.5, 0) + forward() * 1.05
	var aim := target.global_position + Vector3(0, 1.1, 0) + target.velocity * 0.15
	aim += Vector3(randf_range(-0.6, 0.6), randf_range(-0.2, 0.3), randf_range(-0.6, 0.6))
	var b := Projectile.new()
	b.team = team
	b.damage = damage * Game.morale_mult(team)
	b.source = self
	get_parent().add_child(b)
	b.launch(muzzle, (aim - muzzle).normalized() * 42.0)
	Fx.muzzle_flash(muzzle)
	Sfx.play("gunshot", muzzle, -3.0, 1.0, 0.1, 0.06)


func _on_attack_end(_n: String) -> void:
	extra_vel = Vector3.ZERO
	_stop_weapons()
	_release()
	_to_idle()


func _interrupt() -> void:
	super._interrupt()
	_stop_weapons()


func _stop_weapons() -> void:
	if _jet:
		_jet.emitting = false
		_jet_light.light_energy = 0.0
		if _jet_snd:
			_jet_snd.stop()
	if _laser:
		_laser.visible = false
		if _glint:
			_glint.visible = false


# --- reactions ------------------------------------------------------------------------------------

func _try_block(h: Dictionary, dir: Vector3) -> bool:
	if h.get("guard_break", false):
		return false
	var from_front := forward().dot(-dir) > 0.25
	if not from_front:
		return false
	if kind == Kind.SHIELD and state in [State.IDLE, State.MOVE, State.GUARD]:
		guard_hp -= float(h.get("damage", 10.0)) * (1.6 if h.get("kind") == "heavy" else 1.0)
		_guard_rest = 2.2
		if guard_hp <= 0.0:
			_guard_broken(dir)
			return true
		play("guard", 0.05, 1.0, true)
		state = State.GUARD
		_guard_t = 0.5
		return true
	if (kind == Kind.OFFICER or kind == Kind.DUELIST) and state == State.GUARD:
		return true
	return false


## Too many blows on the shield: it is knocked aside and the trooper reels, wide open.
func _guard_broken(dir: Vector3) -> void:
	guard_hp = GUARD_MAX
	_guard_rest = 0.0
	_stagger(dir, 3.0, 1.5)
	var at := global_position + Vector3(0, 1.2, 0) + forward() * 0.4
	Fx.hit_spark(at, Color(1.0, 0.85, 0.5), true)
	Sfx.play("clang", at, 0.0, 0.8)
	Sfx.play("hit_heavy", at, -6.0)


func _react(k: String, dir: Vector3, h: Dictionary) -> void:
	if kind == Kind.BOSS:
		poise += float(h.get("damage", 0.0))
		if poise >= poise_max and state != State.ATTACK or poise >= poise_max * 1.6:
			poise = 0.0
			super_armor = false
			if k in ["launch", "blast", "knockdown"]:
				_knockdown(dir, 4.0)
				down_duration = 1.6
			else:
				_stagger(dir, 2.0, 0.9)
			super_armor = true
			Game.say("%s staggers!" % display_name, Game.COL_GOLD)
		else:
			knock += dir * 0.3
		return
	var parry := 0.45 if kind == Kind.DUELIST else (0.3 if kind == Kind.OFFICER else (0.2 if kind == Kind.RIOT else 0.0))
	if parry > 0.0 and k == "light" and state in [State.IDLE, State.MOVE] and randf() < parry:
		state = State.GUARD
		_guard_t = randf_range(0.8, 1.4) if kind != Kind.RIOT else 0.6
		play("guard", 0.05, 1.0, true)
		return
	if (kind == Kind.OFFICER or kind == Kind.DUELIST) and state == State.ATTACK and k in ["light", "bullet"]:
		return  # officers power through light hits mid-swing
	super._react(k, dir, h)
	if state != State.ATTACK:
		_release()


func _on_damaged(h: Dictionary) -> void:
	if not aggro:
		alert()
	if ground_y > 1.0:  # struck off the watchtower
		ground_y = 0.0
		_stop_weapons()
		var d: Vector3 = h.get("dir", -forward())
		_launch(d, 4.0, 5.0)
		Game.say("A sniper tumbles from the watchtower!", Game.COL_INFO)
	if h.get("source") is Unit and h.get("source") != target and kind != Kind.BOSS and randf() < 0.5:
		_release()
		target = h.get("source")
	if randf() < 0.3:
		Sfx.play("pain", global_position + Vector3(0, 1.5, 0), -8.0, 1.0 if kind != Kind.BOSS else 0.7, 0.12, 0.1)
	if kind == Kind.BOSS:
		var frac := hp / max_hp
		var want := 0
		if frac < 0.66:
			want = 1
		if frac < 0.33:
			want = 2
		if want > boss_phase:
			boss_phase = want
			phase_changed.emit(self, boss_phase)
			_roar()


## Entrance roar for a cut-scene: the animation and the shock ring, no damage.
func cinematic_roar() -> void:
	_interrupt()
	state = State.ATTACK
	state_time = 0.0
	attack_name = "roar"
	attack_hits = []
	attack_len = anim_length("roar")
	_hit_i = 0
	play("roar", 0.1, 1.0, true)
	Fx.shockwave(global_position, 8.0, Color(1, 0.2, 0.1), 0.8)
	Game.shake(0.6)


func _roar() -> void:
	_interrupt()
	state = State.ATTACK
	state_time = 0.0
	attack_name = "roar"
	attack_hits = []
	attack_len = anim_length("roar")
	_hit_i = 0
	invuln = true
	play("roar", 0.1, 1.0, true)
	Sfx.play("alarm", null, -6.0, 0.9, 0.0)
	Fx.shockwave(global_position, 8.0, Color(1, 0.2, 0.1), 0.8)
	Combat.blast(self, global_position, 6.0, 30.0, "knockdown", 4.0, 8.0)
	await get_tree().create_timer(attack_len, false).timeout
	if is_instance_valid(self):
		invuln = false


func _on_death(h: Dictionary) -> void:
	_release()
	var src = h.get("source")
	if src == Game.player or kind in [Kind.OFFICER, Kind.BOSS, Kind.DUELIST]:
		Game.add_ko(Progression.ko_xp(kind))
	elif src is Unit and src.team == Game.TEAM_REBEL:
		Game.add_ko(Progression.ko_xp(kind))
	if kind == Kind.DOG:
		Sfx.play("dog_yelp", global_position + Vector3(0, 0.7, 0), -4.0, randf_range(0.9, 1.1), 0.1, 0.1)
	else:
		Sfx.play("death", global_position + Vector3(0, 1.4, 0), -5.0 if kind != Kind.BOSS else 2.0,
				1.0 if kind != Kind.BOSS else 0.75, 0.1, 0.12)
	if kind == Kind.FLAMER:
		_tank_explodes()
	if randf() < drop_chance:
		var pk := Pickup.new()
		var r := randf()
		pk.kind = "ration" if kind == Kind.OFFICER or r < 0.45 else ("supply" if r < 0.75 else "banner")
		if kind == Kind.DUELIST:
			pk.kind = "supply"
		get_parent().add_child(pk)
		pk.global_position = Vector3(global_position.x, 0.0, global_position.z)
	if (kind == Kind.OFFICER or kind == Kind.DUELIST) and src == Game.player and src.has_method("officer_finisher"):
		src.officer_finisher(self)
	if named and kind == Kind.OFFICER:
		Game.say("%s has been defeated!" % display_name, Game.COL_GOOD)
		Game.add_morale(8.0)


## A fallen flamethrower trooper's fuel tanks go up and take his comrades with them.
func _tank_explodes() -> void:
	await get_tree().create_timer(0.35, false).timeout
	if not is_instance_valid(self):
		return
	var p := global_position
	Fx.explosion(p, 0.7)
	var src: Unit = Game.player if is_instance_valid(Game.player) else null
	Combat.blast(src, p, 4.5, 80.0, "blast", 7.0, 7.0)


# --- crowd mode (far from the hero, see Crowd) -----------------------------------------------------------

func _crowd_allowed() -> bool:
	return super() and kind in [Kind.GRUNT, Kind.RIFLE, Kind.SHIELD, Kind.FLAMER, Kind.DOG, Kind.RIOT] \
			and duel == null and perch_tower == null


func _crowd_ready() -> bool:
	return _blind_t <= 0.0 and super()


func _crowd_enter() -> void:
	super._crowd_enter()
	_release()
	if state == State.GUARD and passive == 0:
		state = State.IDLE


## Cheap AI for crowd mode: march on the hero (or home), alert comrades, trade blows with rebels
## that are part of the crowd too (abstract damage).
func crowd_think(dt: float) -> bool:
	move_dir = Vector3.ZERO
	crowd_fight = false
	crowd_face = Vector3.ZERO
	if passive > 0:
		if passive == 1 and Game.player != null and is_instance_valid(Game.player):
			if _flee_dir == Vector3.ZERO:
				_flee_dir = -flat_to(Game.player.global_position).normalized().rotated(Vector3.UP, randf_range(-0.6, 0.6))
			crowd_nav(global_position + _flee_dir * 25.0, 1.15, dt)
			state = State.MOVE
		else:
			state = State.GUARD   # cheering, or watching a duel
			if passive == 3:
				crowd_face = flat_to(watch_at)
		return false
	cooldown -= dt
	_gas_cd -= dt
	_think -= dt
	if _think <= 0.0:
		_think = randf_range(0.8, 1.3)
		_choose_target()
	if target != null and (not is_instance_valid(target) or target.dead):
		target = null
	if target == null:
		if flat_to(home).length() > 4.0:
			crowd_nav(home, 0.6, dt)
	else:
		var to := flat_to(target.global_position)
		var d := to.length()
		if d < 9.0 and not target.crowd and not Game.crowd.joins_crowd(target):
			return true   # a foe that stays fully simulated (the hero's side, an officer) is at hand
		if d < 2.4:
			crowd_fight = true
			crowd_face = to
			target.crowd_damage(crowd_dps() * dt * Game.morale_mult(team), self)
		else:
			crowd_nav(target.global_position - to / maxf(d, 0.01) * 1.8, 1.0, dt)
	state = State.MOVE if move_dir != Vector3.ZERO else State.IDLE
	return false


func crowd_dps() -> float:
	match kind:
		Kind.FLAMER:
			return damage * 2.0   # flame ticks for most of a burst every few seconds
		Kind.RIFLE:
			return damage / 5.0
		Kind.SHIELD:
			return damage / 4.4
		Kind.DOG:
			return damage / 2.6
	return damage / 3.8


func _on_crowd_hurt(source: Unit) -> void:
	if not aggro:
		alert()
	if source != null and is_instance_valid(source) and source != target and randf() < 0.5:
		target = source
