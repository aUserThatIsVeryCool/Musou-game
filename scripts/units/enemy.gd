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

enum Kind { GRUNT, RIFLE, SHIELD, OFFICER, BOSS, FLAMER, SNIPER, DOG, RIOT, DUELIST, GRENADIER, GUNNER, MOUNTED }

static var barks := true          # shouts over soldiers' heads (off while filming the trailer)
static var hold := false          # the training yard with "fight back" off: soldiers stand and take it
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
var weapon := "rifle"            # its sounds: SoundEvents.WEAPONS
var drop_chance := 0.05
var outpost: Node
var perch_tower: Node3D = null   # the watchtower a sniper stands on
var boss_phase := 0
var poise := 0.0
var poise_max := 650.0
var _think := 0.0
var _ring_angle := 0.0
var _search_t := 0.0          # looking for a hero who has vanished among them
var _ring_r := 4.0
var _detour := 0.0            # seconds on the way round a wall that keeps him from his place in the ring
var _strafe := 1.0
var _sight := true            # shooters: nothing stands between him and the target ...
var _look_t := 0.0            # ... (he looks again after this)
var _backing := false         # he is giving ground
var _cover_t := 0.0           # he has got out of sight and stays there for a moment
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
var _sight_t := 0.0            # sniper: next line-of-sight check while aiming
var _sight_wall := Vector3.ZERO   # sniper: where a wall cuts the line to the target (ZERO: clear)
var _unseen_t := 0.0           # sniper: how long the target has been out of sight during the aim
const LOSE_AIM := 0.3          # sniper: out of sight this long while aiming and the shot is called off
var _gas_cd := 0.0             # riot police: tear gas
var _barked := false           # dogs
var duel: Node                 # duelists: the Duel they started
var nest: MgNest               # machine gunners: the nest they man
var story := false             # an officer with a part in the stage's story (BattleBase._spawn_named)
# officers and duelists grow with the heroes (Progression.officer)
var skill := 0.0               # 0: as they have always been .. 1: the best the regime has
var steady_t := 0.0            # > 0: no blow throws him off his feet
var _beaten := 0.0             # how long he has been knocked about without a chance to strike (see _pull_through)
var _twice := false            # this blow follows straight on another
const PULLS_THROUGH := Vector2(5.0, 1.9)  # seconds of that until he has had enough: a beginner, the best
const STEADY := Vector2(1.0, 2.0)         # ... and seconds nothing staggers him then
var _blind_t := 0.0            # caught in a smoke screen
const SOAKED := 11.0           # seconds until a soaked soldier's powder is dry again
const CLUBS := ["attack", "attack2"]     # what those who shoot do with a rifle that won't
var _wet_t := 0.0              # soaked (see soak)
var _no_shield := false        # the Fire Axe has split it (see split_shield)
# awareness (see _aware): fear of the hero, keeping clear of the hero's spins, officers' orders, riflemen's lanes
const FEAR_DECAY := 9.0        # fear lost per second (twice as fast with an officer nearby)
var fear := 0.0                # 0..100: grows when comrades nearby are sent flying or cut down
var _fear_act := 0             # 0 none, 1 stepping back, 2 cowering
var _fear_t := 0.0
var _officer: Enemy = null     # an officer within 12 m (steadies the men), refreshed a few times a second
var _brace := false            # waiting at the edge of the hero's spin
var _surge_t := 0.0             # the spin just ended: rushing in
var _order_cd := 0.0           # officers: time until the next shouted order
var _lane_t := 0.0             # riflemen: sidestepping to get a comrade out of the line of fire
static var officers: Array = []          # officers on the field (for the men to look to)
static var _last_cower_morale := -10.0
static var _last_bark := -10.0
static var ai_stats := {}      # how often each kind of awareness fired (read by the autotest)


static func _count(what: String) -> void:
	ai_stats[what] = ai_stats.get(what, 0) + 1


## The rank and file come in four builds and kits (tools/gen_characters.py build_soldier): with a field
## pack, a heavy man in a greatcoat, a slight one with a wireless set, a storm trooper. shares: how many
## of each (adding up to 1).
const SOLDIERS := ["soldier", "soldier_b", "soldier_c", "soldier_d"]


static func _soldier(shares: Array) -> String:
	var r := randf()
	for i in SOLDIERS.size():
		r -= float(shares[i])
		if r < 0.0:
			return SOLDIERS[i]
	return SOLDIERS[0]


func configure(k: int) -> Enemy:
	kind = k
	team = Game.TEAM_REGIME
	size_spread = 0.0 if k in [Kind.BOSS, Kind.DOG, Kind.MOUNTED, Kind.GUNNER] else 0.045
	think_every = 1 if k in [Kind.BOSS, Kind.DUELIST, Kind.MOUNTED] else 2
	_strafe = 1.0 if randf() < 0.5 else -1.0
	_ring_r = randf_range(3.4, 5.2)
	cooldown = randf_range(0.5, 2.0)
	match k:
		Kind.GRUNT:
			model_name = _soldier([0.34, 0.2, 0.18, 0.28])
			max_hp = 60.0
			move_speed = randf_range(4.2, 4.8)
			damage = 15.0
		Kind.RIFLE:
			model_name = _soldier([0.4, 0.3, 0.3, 0.0])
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
			weapon = "shield"
			armored = true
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
			weapon = "saber"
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
			weapon = "mace"
			armored = true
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
			weapon = "bite"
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
			weapon = "baton"
			armored = true
		Kind.GRENADIER:
			model_name = _model_or("grenadier", "soldier")
			max_hp = 55.0
			move_speed = 4.3
			damage = 40.0   # the blast of a grenade (Thrown)
			aggro_range = 26.0
			attack_set = ["throw"]
			drop_chance = 0.1
			_gas_cd = randf_range(2.0, 4.0)
		Kind.GUNNER:
			model_name = _model_or("mg_gunner", "soldier")
			max_hp = 90.0
			move_speed = 4.0
			damage = 5.0
			weight = 3.0
			aggro_range = 34.0
			drop_chance = 0.3
		Kind.MOUNTED:
			model_name = "mounted_police"
			max_hp = 380.0
			move_speed = 9.5     # the gallop
			damage = 30.0        # the trample; the sabre cut does 0.8 of it
			weight = 6.0
			radius = 0.9
			super_armor = true
			aggro_range = 32.0
			leash = 90.0
			attack_set = ["attack"]
			drop_chance = 0.25
			weapon = "saber"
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
			weapon = "saber"
	damage *= Game.difficulty
	if k == Kind.OFFICER or k == Kind.DUELIST:
		var o := Progression.officer(Game.heroes().map(func(h): return h.level))
		max_hp *= o.hp
		damage *= o.damage
		skill = o.skill
	return self


## The service stripes behind an officer's name (HUD): none, or one to three, the better he has become.
func stripes() -> int:
	return 0 if skill < 0.05 else (1 if skill < 0.4 else (2 if skill < 0.8 else 3))


## A new soldier of `kind`, configured (the mounted police are their own class).
static func create(k: int) -> Enemy:
	var e: Enemy = MountedPolice.new() if k == Kind.MOUNTED else Enemy.new()
	return e.configure(k)


## Whether this build can field a kind (the mounted police need their horse model).
static func can_field(k: int) -> bool:
	if k == Kind.MOUNTED:
		return ResourceLoader.exists("res://assets/models/mounted_police.glb")
	return k != Kind.GUNNER   # gunners come with their nest (MgNest)


static func _model_or(want: String, fallback: String) -> String:
	return want if ResourceLoader.exists("res://assets/models/%s.glb" % want) else fallback


func _ready() -> void:
	super._ready()
	home = global_position
	if kind == Kind.OFFICER:
		officers.append(self)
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
		"source": Game.player, "guard_break": true, "no_finisher": true})


## How many soldiers may swing at the hero at once: Easy 2, Normal 3, Hard 4, and one more as long as two heroes are on
## their feet, but never more than 4 (at others: 2).
func max_attackers() -> int:
	if target != Game.player:
		return 2
	var n := 2 if Game.difficulty < 0.85 else (3 if Game.difficulty < 1.2 else 4)
	var pal := Game.pal()
	return mini(n + 1, 4) if pal != null and not pal.fallen else n


# --- AI ---------------------------------------------------------------------------------------

func _tick(delta: float) -> void:
	move_dir = Vector3.ZERO
	if _wet_t > 0.0:
		_wet_t -= delta
		if _wet_t < 2.0 or _wet_t <= 0.0:
			CharShading.set_soaked(meshes, clampf(_wet_t / 2.0, 0.0, 1.0))
	if perch_tower != null and (not is_instance_valid(perch_tower) or not perch_tower.standing()):
		fall_from_perch(-forward())
		return
	if kind == Kind.SHIELD and guard_hp < GUARD_MAX and not _no_shield:
		_guard_rest -= delta
		if _guard_rest <= 0.0:
			guard_hp = minf(GUARD_MAX, guard_hp + 22.0 * delta)
	if passive > 0:
		_passive(delta)
		return
	if _awed(delta):
		return
	if hold:
		_hold_ground(delta)
		return
	if kind == Kind.GUNNER and nest != null and is_instance_valid(nest):
		_man_the_gun(delta)
		return
	if _blind_t > 0.0:
		_blind_t -= delta
		if state in [State.IDLE, State.MOVE]:
			_stumble(delta)
			return
	cooldown -= delta
	_gas_cd -= delta
	_surge_t -= delta
	_order_cd -= delta
	if skill > 0.0:
		_pull_through(delta)
	if fear > 0.0:
		fear = maxf(0.0, fear - delta * FEAR_DECAY * (2.0 if _officer != null else 1.0))
	_think -= delta
	if _think <= 0.0:
		_think = randf_range(0.25, 0.5)
		_choose_target()
		_look_around()
	match state:
		State.IDLE, State.MOVE:
			if not _aware(delta):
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


## Training yard, "fight back" off: stand, face the hero and never swing or shoot (shields still block).
func _hold_ground(delta: float) -> void:
	_release()
	if not state in [State.IDLE, State.MOVE]:
		return
	if state == State.MOVE:
		state = State.IDLE
	if is_instance_valid(Game.player):
		face(flat_to(Game.player.global_position), 4.0, delta)
	play("idle", 0.25)


## Machine gunners stay at their gun (MgNest does the aiming and shooting); knocked off it, they get up
## and go straight back.
func _man_the_gun(delta: float) -> void:
	_release()
	if not state in [State.IDLE, State.MOVE]:
		return
	var seat := nest.seat_pos()
	var off := flat_to(seat)
	if off.length() > 0.9:
		nav_move(seat, 1.0, delta)
		face(move_dir, 8.0, delta)
		_locomotion_anim()
		return
	move_dir = Vector3.ZERO
	if off.length() > 0.05:
		global_position = Vector3(seat.x, global_position.y, seat.z)
	state = State.IDLE
	var a := "gun_fire" if nest.firing() and has_anim("gun_fire") else ("gun_idle" if has_anim("gun_idle") else "idle")
	play(a, 0.15)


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
	if _flee_dir == Vector3.ZERO or randf() < delta * 1.2:
		_flee_dir = Vector3(randf_range(-1, 1), 0, randf_range(-1, 1)).normalized()
	move_dir = _flee_dir * 0.35
	face(move_dir, 3.0, delta)
	state = State.MOVE
	step_towards(move_dir, 0.2)
	if randf() < delta * 0.24:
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
	var lost := p != null and p.unseen() and not _knows(p)
	if lost and target == p:
		_search_t = randf_range(3.5, 6.5)
		_flee_dir = Vector3.ZERO
	if p and not p.dead and not lost:
		best = p
		bd = global_position.distance_to(p.global_position) * 0.85
	for u in Game.units_near(global_position, 14.0, Game.TEAM_REBEL):
		if u == p or u is Player and u.unseen() and not _knows(u):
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


## Tells the Nobody from the other coats and masks: a boss always, a dog by the smell, officers from close up.
func _knows(p: Unit) -> bool:
	var d := global_position.distance_to(p.global_position)
	match kind:
		Kind.BOSS:
			return true
		Kind.DOG:
			return d < 5.0
		Kind.OFFICER, Kind.DUELIST, Kind.MOUNTED:
			return d < 2.6
	return false


## The hero stood here a moment ago: look round, take a few steps this way and that.
func _search(delta: float) -> void:
	_search_t -= delta
	if _flee_dir == Vector3.ZERO or randf() < delta * 0.8:
		_flee_dir = Vector3(randf_range(-1, 1), 0, randf_range(-1, 1)).normalized()
	face(_flee_dir, 3.5, delta)
	if forward().dot(_flee_dir) > 0.9 and get_instance_id() % 3 > 0:
		move_dir = _flee_dir * 0.3
	if randf() < delta * 0.25 and kind != Kind.DOG:
		bark(["Where did he go?", "He was right here!", "Check their papers!", "Is that one of ours?"].pick_random())


## Throws in with the uprising (the Nobody's mutiny): gone from the regime's ranks like one who fell, only without the
## fall. A Helper in his shape steps into his place (NobodyKit).
func change_sides() -> void:
	if dead:
		return
	_release()
	officers.erase(self)
	if crowd:
		Game.crowd.drop(self)
	dead = true
	state = State.DEAD
	Game.unregister(self)
	collision_layer = 0
	Game.add_ko(Progression.ko_xp(kind))
	died.emit(self)
	queue_free()


## Wake up this soldier and its comrades nearby.
func alert() -> void:
	if aggro:
		return
	aggro = true
	if kind == Kind.DOG and not _barked:
		_barked = true
		Sfx.play("dog_bark", global_position + Vector3(0, 0.8, 0), -2.0, randf_range(0.9, 1.1), 0.1, 0.4)
	elif kind != Kind.DOG:
		Sfx.event("enemy_alert", global_position + Vector3(0, 1.6, 0), 2.0 if kind == Kind.OFFICER else 0.0,
				0.9 if kind == Kind.BOSS else 1.0)
		FaceLife.shout(self, 0.7, 0.85)
	var r := 12.0
	if kind == Kind.OFFICER:
		# an officer blows a whistle and calls the whole street
		r = 28.0
		_count("officer_alarm")
		Sfx.play("whistle", global_position + Vector3(0, 1.6, 0), -6.0, randf_range(0.95, 1.1), 0.0)
		bark(["There - the rebel!", "To me! All of you!", "Sound the alarm!"].pick_random())
	for u in Game.units_near(global_position, r, Game.TEAM_REGIME):
		if u is Enemy and not u.aggro:
			u.aggro = true
			u._think = minf(u._think, randf_range(0.05, 0.5))   # they turn at the whistle


func _release() -> void:
	if has_token:
		Game.release_token(target, self)
	has_token = false


func _exit_tree() -> void:
	officers.erase(self)


# --- awareness: fear, the hero's spins, officers' orders --------------------------------------------

## Rank-and-file soldiers can lose their nerve; officers, named foes, bosses and dogs never do.
func _fearful() -> bool:
	return kind in [Kind.GRUNT, Kind.RIFLE, Kind.SHIELD, Kind.FLAMER, Kind.RIOT, Kind.GRENADIER] and not named \
			and duel == null and passive == 0 and not crowd


## A comrade sent flying or cut down shakes the soldiers who see it (within 7 m). Fear builds
## faster while the uprising is winning (morale) and during the hero's Fury, slower on harder
## difficulties and next to an officer. Shield troopers and riot police are steadier.
static func spread_fear(at: Vector3, amount: float) -> void:
	var m := (1.0 + Game.morale / 100.0 * 0.6) / maxf(Game.difficulty, 0.5)
	var p = Game.player
	if p != null and is_instance_valid(p) and p.state == State.ATTACK and p.attack_name == "musou":
		m *= 1.5
	for u in Game.units_near(at, 7.0, Game.TEAM_REGIME):
		if not (u is Enemy) or u.dead or not u._fearful():
			continue
		var d := Vector2(u.global_position.x - at.x, u.global_position.z - at.z).length()
		var f: float = amount * m * clampf(1.0 - d / 9.0, 0.2, 1.0)
		if u.kind == Kind.SHIELD:
			f *= 0.7
		elif u.kind == Kind.RIOT:
			f *= 0.5
		if u._officer != null:
			f *= 0.5
		u.fear = minf(100.0, u.fear + f)


## Called a few times a second: look for an officer to steady them, keep clear of the hero's
## spins (and rush in when one ends), and as an officer, shout the shaken men back into line.
func _look_around() -> void:
	if _fearful():
		_officer = null
		for o in officers:
			if is_instance_valid(o) and not o.dead and o.global_position.distance_squared_to(global_position) < 144.0:
				_officer = o
				break
	if kind == Kind.OFFICER and aggro and _order_cd <= 0.0:
		_officer_orders()
	var p = Game.player
	if target != null and target == p and duel == null and not crowd \
			and not kind in [Kind.BOSS, Kind.DOG, Kind.SNIPER, Kind.RIFLE]:
		var r: float = p.threat_radius()
		if r > 0.0:
			if not _brace and state != State.ATTACK and randf() < 0.75 \
					and global_position.distance_to(p.global_position) < r + 3.5:
				_brace = true
				_release()
				_count("brace")
		elif _brace:
			# the spin is over and the hero is open: the ring surges in
			_brace = false
			_surge_t = randf_range(0.9, 1.4)
			_count("surge")
			Sfx.event("enemy_charge", global_position + Vector3(0, 1.6, 0))
			FaceLife.shout(self, 0.9)
			cooldown = minf(cooldown, 0.35)
			if state in [State.IDLE, State.MOVE]:
				extra_vel += flat_to(p.global_position).normalized() * 3.5
	elif _brace:
		_brace = false


## Fear and caution come before the plan: stepping back, cowering, waiting out a spin.
## Returns true while one of them is in control this frame.
func _aware(delta: float) -> bool:
	if _fear_act > 0:
		_fear_t -= delta
		if _fear_t <= 0.0 or target == null or target.dead:
			if _fear_act == 2:
				fear = minf(fear, 45.0)   # the worst has passed: back on their feet
			_fear_act = 0
	if _fear_act == 0 and fear >= 55.0 and target != null and not target.dead and randf() < delta * 3.0:
		_release()
		if fear >= 80.0:
			_fear_act = 2
			_fear_t = randf_range(1.4, 2.4)
			_cower_morale()
			_count("cower")
		else:
			_fear_act = 1
			_fear_t = randf_range(0.7, 1.3)
			_count("step_back")
	if _fear_act == 2:
		state = State.IDLE
		face(flat_to(target.global_position), 4.0, delta)
		play("cower" if has_anim("cower") else "guard", 0.2)
		return true
	if _fear_act == 1:
		var to := flat_to(target.global_position)
		face(to, 6.0, delta)
		step_off(-to.normalized() * 0.55, delta)
		_locomotion_anim()
		return true
	if _brace:
		var p = Game.player
		if p == null or not is_instance_valid(p) or p.dead:
			_brace = false
			return false
		var to := flat_to(p.global_position)
		var d := to.length()
		face(to, 8.0, delta)
		if d < p.threat_radius() + 1.5:
			step_off(-to / maxf(d, 0.01) * 0.75, delta)   # back off to the edge of the blades
			_locomotion_anim()
		else:
			state = State.IDLE
			play("guard" if has_anim("guard") else "idle", 0.15)   # braced, waiting for an opening
		return true
	return false


## A soldier cowering before the hero lifts the uprising's spirits (a little, and not too often).
func _cower_morale() -> void:
	var now := Game.clock()
	if now - _last_cower_morale >= 0.6:
		_last_cower_morale = now
		Game.add_morale(0.25)


## Officers: when three or more men around are shaken, blow the whistle and order them back in line.
func _officer_orders() -> void:
	var shaken: Array = []
	for u in Game.units_near(global_position, 12.0, Game.TEAM_REGIME):
		if u is Enemy and u != self and not u.dead and u.fear >= 35.0:
			shaken.append(u)
	if shaken.size() < 3:
		_order_cd = randf_range(1.5, 2.5)
		return
	_order_cd = randf_range(7.0, 11.0)
	_count("rally")
	for u in shaken:
		u.fear *= 0.4
		u._fear_act = 0
	Sfx.play("whistle", global_position + Vector3(0, 1.6, 0), -8.0, randf_range(0.95, 1.1), 0.0)
	Sfx.later(0.35, "enemy_alert", global_position + Vector3(0, 1.6, 0), 3.0, 0.92)
	bark(["Hold the line!", "Stand your ground!", "Back in line, cowards!"].pick_random())


## A shouted line floating above the soldier's head: only near the hero, one at a time.
func bark(text: String) -> void:
	var p = Game.player
	if not barks or p == null or not is_instance_valid(p) or global_position.distance_to(p.global_position) > 30.0:
		return
	var now := Game.clock()
	if now - _last_bark < 2.5:
		return
	_last_bark = now
	var l := Label3D.new()
	l.text = text
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.fixed_size = true
	l.pixel_size = 0.0007
	l.font = Fx._num_font
	l.font_size = 40
	l.outline_size = 12
	l.modulate = Color(1.0, 0.88, 0.62)
	l.outline_modulate = Color(0, 0, 0, 0.9)
	l.render_priority = 10
	l.outline_render_priority = 9
	l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(l)
	l.position = Vector3(0, 2.4, 0)
	var t := l.create_tween().set_parallel()
	t.tween_property(l, "position:y", 2.9, 1.8)
	t.tween_property(l, "modulate:a", 0.0, 0.5).set_delay(1.3)
	t.chain().tween_callback(l.queue_free)


func _eyes_on() -> Vector3:
	return target.global_position + Vector3(0, 1.4, 0) if target != null and is_instance_valid(target) and not target.dead else Vector3.INF


func _locomotion_anim() -> void:
	var sp := move_dir.length()
	if sp > 0.05:
		state = State.MOVE
		step_towards(move_dir, 0.15)
	else:
		state = State.IDLE
		play("idle", 0.2)
		if target == null:
			_stand_about(get_physics_process_delta_time())


func _decide(delta: float) -> void:
	if target == null or target.dead:
		if _search_t > 0.0:
			_search(delta)
			return
		var to_home := flat_to(home)
		if to_home.length() > 4.0:
			nav_move(home, 0.6, delta)
			face(move_dir, 6.0, delta)
		return
	var to := flat_to(target.global_position)
	var d := to.length()
	if soaked() and kind in [Kind.RIFLE, Kind.FLAMER, Kind.SNIPER, Kind.GRENADIER]:
		if ground_y < 1.0:
			_melee(d, to, delta)   # it won't fire: they come with the butt
		else:
			face(to, 5.0, delta)
		return
	match kind:
		Kind.RIFLE:
			_rifle(d, to, delta)
		Kind.BOSS:
			_boss(d, to, delta)
		Kind.FLAMER:
			_flamer(d, to, delta)
		Kind.SNIPER:
			_sniper(d, to, delta)
		Kind.GRENADIER:
			_grenadier(d, to, delta)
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
	if has_token and fear >= 30.0 and state != State.ATTACK:
		_release()   # loses their nerve and falls back into the ring
		_count("hesitate")
	if not has_token and cooldown <= 0.0 and fear < 30.0:
		if kind == Kind.OFFICER or kind == Kind.DUELIST:
			has_token = true
		else:
			# right after the hero's spin the ring surges in: more of them may strike at once
			has_token = Game.take_token(target, self, max_attackers() + (2 if _surge_t > 0.0 else 0))
	if has_token:
		if d > reach:
			nav_move(target.global_position, 1.0, delta)
			face(to if _direct or move_dir == Vector3.ZERO else move_dir, 10.0, delta)   # eyes on the way round a wall
			return
		face(to, 10.0, delta)
		if cooldown <= 0.0:
			if target is Player and target.state in [State.DOWN, State.GETUP]:
				_surround(to, delta)   # nobody kicks a hero who is down: they wait for them to rise
			else:
				_start_melee(to)
	else:
		_surround(to, delta)


func _surround(to: Vector3, delta: float) -> void:
	_ring_angle += delta * 0.22 * _strafe
	var rr := _ring_r + (fear * 0.05 if fear > 30.0 else 0.0)   # the frightened keep a wider berth
	var tp := target.global_position + Vector3(cos(_ring_angle), 0.0, sin(_ring_angle)) * rr
	var to_p := flat_to(tp)
	if _detour > 0.0:
		_detour -= delta
		nav_move(target.global_position, 0.9, delta)
		if _detour <= 0.0 and not _direct:
			_detour = 0.4   # not round it yet
		face(move_dir if move_dir.length() > 0.1 else to, 8.0, delta)
		return
	if to_p.length() > 0.8:
		move_dir = to_p.normalized() * clampf(to_p.length() / 3.0, 0.3, 0.9)
		if held_up():   # that place cannot be reached: the one on this side of the target, then
			_ring_angle = atan2(-to.z, -to.x)
			_strafe = -_strafe
			if Game.level and not Game.level.line_clear(global_position, target.global_position):
				_detour = 0.8   # and round what stands between the two of them
	face(to, 8.0, delta)


## Sideways round the target; at a wall he turns back.
func _sidle(to: Vector3, pace: float, delta: float) -> void:
	move_dir = to.normalized().cross(Vector3.UP) * pace * _strafe
	if held_up():
		_strafe = -_strafe
		move_dir = -move_dir


## Shooters keep their distance: they give ground when the target comes nearer than `near` and go on with it until
## there is some room again, and they come up when it is farther off than `far` or something stands in between. Who
## gets out of sight while giving ground stays there for a moment before he comes out again. True while he is
## busy with all this, false when he stands well. (He looks at the target, or where he is going.)
func _hold_off(d: float, to: Vector3, near: float, far: float, pace: float, delta: float) -> bool:
	_look_t -= delta
	if _look_t <= 0.0:
		_look_t = randf_range(0.25, 0.4)
		_sight = Game.level == null or Game.level.line_clear(global_position, target.global_position)
	if _cover_t > 0.0:
		_cover_t = _cover_t - delta if d < far and not _sight else 0.0
		face(to, 8.0, delta)
		return true
	if (d > far or not _sight) and not _backing:
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 8.0, delta)
		return true
	face(to, 8.0, delta)
	if d > far or not _sight:
		_backing = false
		_cover_t = randf_range(1.0, 2.0)
		return true
	_backing = d < (near + 1.0 if _backing else near)
	if _backing:
		step_off(-to.normalized() * pace, delta)
	return _backing


func _start_melee(to: Vector3) -> void:
	face_now(to)
	var a: String = (CLUBS if soaked() and kind != Kind.DOG and not attack_set.has("attack") else attack_set).pick_random()
	start_attack(a if has_anim(a) else "attack", 1.15 if kind == Kind.OFFICER or kind == Kind.DUELIST else 1.0)
	# elites now and then put everything into a blow that no guard stops: a red flash warns of it
	if target == Game.player:
		if kind == Kind.DUELIST and a == "attack2" or kind == Kind.OFFICER and a == "attack" and randf() < 0.4:
			mark_unblockable(0.5)
	match kind:
		Kind.OFFICER, Kind.DUELIST:
			cooldown = randf_range(0.6, 1.5) * (1.0 - 0.3 * skill)
			if a == "attack2" and kind == Kind.DUELIST:
				cooldown = randf_range(2.0, 3.2)   # the knockdown lunge: a breather after it
		Kind.DOG:
			cooldown = randf_range(1.2, 2.4)
			Sfx.play("dog_growl", global_position + Vector3(0, 0.7, 0), -6.0, randf_range(0.9, 1.1), 0.1, 0.8)
		_:
			cooldown = randf_range(2.2, 4.2)


func _rifle(d: float, to: Vector3, delta: float) -> void:
	if _lane_t > 0.0:   # sidestepping until no comrade stands in the line of fire
		_lane_t -= delta
		face(to, 8.0, delta)
		_sidle(to, 0.65, delta)
		return
	if _hold_off(d, to, 9.0, 24.0, 0.8, delta):   # keeps their distance, backing away with the rifle levelled
		return
	if cooldown <= 0.0 and not Effects.in_smoke(target.global_position):
		if _lane_blocked(target):
			_lane_t = randf_range(0.5, 0.9)
			_count("lane")
			if randf() < 0.4:
				_strafe = -_strafe
			cooldown = 0.25
		else:
			start_attack("shoot")
			_count("rifle_shot")
			cooldown = randf_range(3.5, 6.5)
	else:
		_sidle(to, 0.3, delta)


## Grenadiers keep 9-14 m off, like riflemen, and lob a stick grenade every 5-7 seconds at where the
## target is going. It lies fizzing for a moment inside a warning ring - and it does not care whose side
## it hurts.
func _grenadier(d: float, to: Vector3, delta: float) -> void:
	if _hold_off(d, to, 8.0, 18.0, 0.85, delta):
		return
	if _gas_cd <= 0.0 and not Effects.in_smoke(target.global_position):
		_gas_cd = randf_range(5.0, 7.0) / clampf(Game.difficulty, 0.7, 1.4)
		face_now(to)
		start_attack("throw" if has_anim("throw") else "attack")
		_count("grenade")
	else:
		_sidle(to, 0.35, delta)


func _throw_grenade() -> void:
	if target == null or not is_instance_valid(target):
		return
	var at := target.global_position + target.velocity * 0.7
	at += Vector3(randf_range(-1.5, 1.5), 0, randf_range(-1.5, 1.5)) / clampf(Game.difficulty, 0.7, 1.4)
	var from := global_position + Vector3(0, 1.9, 0) + forward() * 0.4
	if skeleton and skeleton.find_bone("grenade") >= 0:   # the grenadier's left fist at the release
		from = (skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone("grenade"))).origin
	var g := Thrown.launch(self, "grenade", from, at)
	if g:
		g.power = damage * Game.morale_mult(team)


## A comrade in the line of fire: riflemen don't shoot through their own side.
func _lane_blocked(t: Unit) -> bool:
	var a := global_position
	var ab := t.global_position - a
	ab.y = 0.0
	var l2 := ab.length_squared()
	if l2 < 4.0:
		return false
	for u in Game.units_near(a + ab * 0.5, sqrt(l2) * 0.5, Game.TEAM_REGIME):
		if u == self or u.dead:
			continue
		var ap: Vector3 = u.global_position - a
		ap.y = 0.0
		var k := ap.dot(ab) / l2
		if k > 0.06 and k < 0.94 and (ap - ab * k).length_squared() < 0.6:
			return true
	return false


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
		_sidle(to, 0.35, delta)


func _sniper(d: float, to: Vector3, delta: float) -> void:
	face(to, 5.0, delta)
	if ground_y > 1.0:  # on a watchtower: never moves, only aims and fires
		if cooldown <= 0.0 and d < 55.0 and _line_of_sight(target):
			start_attack("shoot", 0.45)
			cooldown = randf_range(3.5, 5.5)
		return
	if d < 9.0:
		step_off(-to.normalized() * 0.8, delta)
	elif d > 32.0 or not _line_of_sight(target):
		nav_move(target.global_position, 1.0, delta)
		face(move_dir, 8.0, delta)
	elif cooldown <= 0.0:
		start_attack("shoot", 0.55)
		cooldown = randf_range(4.0, 6.0)


func _line_of_sight(u: Unit) -> bool:
	if Effects.in_smoke(u.global_position) or Effects.in_smoke(global_position):
		return false
	return _wall_between(u.global_position + Vector3(0, 1.2, 0)) == Vector3.ZERO


## Where the world (walls, buildings, props) cuts the line from this soldier's eyes to `to`, or ZERO if it
## doesn't. The eyes, not the muzzle: a rifle poking into a wall must not see through it.
func _wall_between(to: Vector3) -> Vector3:
	var from := global_position + Vector3(0, 1.6, 0)
	var q := PhysicsRayQueryParameters3D.create(from, to, 1)
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	return Vector3.ZERO if hit.is_empty() else hit.position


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
		# the pause starts when the swing is over: after every blow there is an opening to strike back
		cooldown = attack_len / maxf(attack_speed, 0.1) + randf_range(0.9, 1.6) / (1.0 + boss_phase * 0.2)
	elif d < 11.0 and randf() < 0.5:
		start_attack("attack2")
		mark_unblockable(0.55, 6.8, 1.5)
		face_now(to)
		_charge_t = 0.7
		cooldown = attack_len / maxf(attack_speed, 0.1) + randf_range(1.0, 1.8)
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
	var tracking: bool = target != null and is_instance_valid(target) and not target.dead and t < hit_t - 0.12
	if tracking:
		_aim_point = target.global_position + Vector3(0, 1.1, 0)
		face(flat_to(target.global_position), 6.0, delta)
	if t < 0.05:
		_sight_t = 0.0
		_unseen_t = 0.0
		_sight_wall = Vector3.ZERO
	# no shooting through walls: the line to the target is checked ten times a second while aiming. A wall
	# in the way stops the laser on it; out of sight for LOSE_AIM seconds (round a corner, behind a building,
	# into smoke) and the sniper lowers the rifle and looks for the target again
	_sight_t -= delta
	if _sight_t <= 0.0 and _aim_point != Vector3.ZERO and t < hit_t:
		_sight_t = 0.1
		_sight_wall = _wall_between(_aim_point)
		if _sight_wall == Vector3.ZERO and tracking and Effects.in_smoke(target.global_position):
			_sight_wall = _aim_point   # lost in the smoke: the laser fades into it
	if tracking:
		_unseen_t = _unseen_t + delta if _sight_wall != Vector3.ZERO else 0.0
		if _unseen_t >= LOSE_AIM:
			_lose_aim()
			return
	if _laser == null or t >= hit_t or _aim_point == Vector3.ZERO:
		if _laser:
			_laser.visible = false
			if _glint:
				_glint.visible = false
		return
	var muzzle := _muzzle()
	var end := _sight_wall if _sight_wall != Vector3.ZERO else _aim_point
	var dist := muzzle.distance_to(end)
	if dist < 0.5:
		_laser.visible = false
		return
	_laser.visible = true
	if _glint:
		_glint.visible = _sight_wall == Vector3.ZERO   # the scope only glints at someone it can see
	_laser.global_transform = Transform3D(Basis.IDENTITY, (muzzle + end) * 0.5)
	_laser.look_at((muzzle + end) * 0.5 + (end - muzzle), Vector3.UP)
	_laser.scale = Vector3(1, 1, dist)
	var k := clampf(t / hit_t, 0.0, 1.0)
	var blink := 1.0 if k < 0.8 else (0.4 + 0.6 * float(int(t * 30.0) % 2))
	_laser_mat.albedo_color = Color(1.0, 0.12, 0.05, (0.15 + 0.7 * k) * blink)
	if _glint:
		_glint.scale = Vector3.ONE * (0.5 + 0.7 * k) * (0.6 + 0.4 * blink)


## The target slipped out of sight while the sniper aimed: no shot. The rifle comes down and the sniper is
## ready again a moment later, if the target shows itself.
func _lose_aim() -> void:
	_aim_point = Vector3.ZERO
	_unseen_t = 0.0
	_sight_wall = Vector3.ZERO
	if _laser:
		_laser.visible = false
	if _glint:
		_glint.visible = false
	cooldown = randf_range(0.9, 1.5)
	_count("sniper_lost_aim")
	_on_attack_end(attack_name)


func _muzzle() -> Vector3:
	return global_position + Vector3(0, 1.52, 0) + forward() * 1.15


func _snipe() -> void:
	if _laser:
		_laser.visible = false
		if _glint:
			_glint.visible = false
	if _aim_point == Vector3.ZERO:
		return
	_count("sniper_shot")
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
	if soaked() and (n == "shoot" or n == "throw"):
		_misfire()
		return
	if n == "shoot":
		if kind == Kind.SNIPER:
			_snipe()
		else:
			_fire()
		return
	if kind == Kind.GRENADIER and (n == "throw" or not has_anim("throw")):
		_throw_grenade()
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
				if not u is Player and forward().dot(flat_to(u.global_position).normalized()) > 0.3:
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
	weapon_sfx(String(p.get("kind", "light")) != "light" or kind == Kind.BOSS, landed)


## The swing of this soldier's weapon (SoundEvents.WEAPONS) and, if it landed, the hit. A blow that
## lands on the hero is the hero's own sound: it is never lost in the crowd.
func weapon_sfx(heavy: bool, landed: int) -> void:
	var w: Dictionary = SoundEvents.WEAPONS.get(weapon, SoundEvents.WEAPONS.rifle)
	var big := kind == Kind.BOSS
	var vol := 0.0 if big else -3.0
	var pitch := 0.88 if big else 1.0
	if String(w.swing) != "":
		Sfx.event(_heavy_event(String(w.swing), heavy), global_position + Vector3(0, 1.2, 0), vol, pitch)
	if landed <= 0:
		return
	var at := global_position + forward() + Vector3(0, 1.0, 0)
	var own := Combat.last_hit_player
	var h = w.hit
	if h is Array:
		h = (h as Array).pick_random()
	Sfx.event(_heavy_event(String(h), heavy), at, vol + (2.0 if own else 0.0), pitch, own)
	if Combat.last_armored > 0:
		Sfx.event("hit_armor", at, -2.0, 1.0, own)
	if big and heavy:
		Sfx.event("hit_finisher", at, -4.0, 0.9, own)


static func _heavy_event(base: String, heavy: bool) -> String:
	return base + "_heavy" if heavy and SoundEvents.EVENTS.has(base + "_heavy") else base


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
	Sfx.event("gunshot", muzzle)


# --- soaked, and split shields (the Fire Chief) --------------------------------------------------------------

## Drenched by a fire hose: rifles, the machine gun and the snipers' long guns only click, grenades fizzle, a flamethrower
## goes out in a cloud of steam. Until the powder is dry again (`t` seconds) they have nothing but the butt to fight with.
## Bosses don't care. True if it changes anything for this soldier (it could still shoot a moment ago).
func soak(t := SOAKED) -> bool:
	if dead or kind == Kind.BOSS:
		return false
	var dry := _wet_t <= 0.0
	_wet_t = maxf(_wet_t, t)
	CharShading.set_soaked(meshes, 1.0)
	if not dry:
		return false
	Water.drip(self, minf(t, 5.0))
	if kind == Kind.FLAMER:
		if _jet != null and _jet.emitting:
			Fx.steam(_jet.global_position + forward() * 1.2, 1.6)
		else:
			Fx.steam(global_position + Vector3(0, 1.2, 0) + forward() * 0.7, 0.8)
		_stop_weapons()
		if state == State.ATTACK and attack_name == "flame":
			_stagger(-forward(), 2.0, 0.6)
	elif state == State.ATTACK and attack_name == "shoot":
		if kind == Kind.SNIPER:
			_lose_aim()
		else:
			_misfire()
			_on_attack_end(attack_name)
	return kind in [Kind.RIFLE, Kind.FLAMER, Kind.SNIPER, Kind.GRENADIER, Kind.GUNNER, Kind.RIOT]


func soaked() -> bool:
	return _wet_t > 0.0


## Wet powder: a click and a few drops, no shot.
func _misfire() -> void:
	var at := _muzzle()
	Sfx.event("misfire", at)
	Fx.splash(at, forward(), 0.3)


## An axe goes right through the shield: its halves fly off and the trooper reels. From then on he has only his baton.
func split_shield(dir: Vector3) -> bool:
	if kind != Kind.SHIELD or _no_shield or dead or broken:
		return false
	wake()
	_no_shield = true
	armored = false
	guard_hp = 0.0
	var at := global_position + Vector3(0, 1.15, 0) + forward() * 0.4
	Dismember.split_shield(self, dir)
	Fx.hit_spark(at, Color(1.0, 0.9, 0.7), true, dir)
	Sfx.event("metal_split", at, 0.0, 1.0, true)
	_stagger(dir, 3.0, 1.1)
	return true


func _on_attack_end(n: String) -> void:
	extra_vel = Vector3.ZERO
	_stop_weapons()
	_release()
	_to_idle()
	if skill > 0.0 and not _twice and n in attack_set and randf() < 0.5 * skill and target != null and is_instance_valid(target) \
			and not target.dead and flat_to(target.global_position).length() < 3.4 and not hold:
		_twice = true            # one blow straight after the other
		face_now(flat_to(target.global_position))
		start_attack("attack" if n == "attack2" or not has_anim("attack2") or kind == Kind.DUELIST else "attack2", 1.2)
	else:
		_twice = false


## An officer who knows his trade does not let himself be knocked about for ever: when he has had enough he plants his feet,
## shoves the pain aside and for a moment no blow staggers him (a red ring on the ground shows it). They still hurt him.
func _pull_through(delta: float) -> void:
	steady_t = maxf(steady_t - delta, 0.0)
	if state in [State.HIT, State.AIR, State.DOWN, State.GETUP]:
		_beaten += delta
	elif state == State.ATTACK:
		_beaten = maxf(0.0, _beaten - delta * 2.0)
	if _beaten < lerpf(PULLS_THROUGH.x, PULLS_THROUGH.y, skill) or steady_t > 0.0 or not state in [State.HIT, State.DOWN] \
			or state == State.DOWN and state_time < 0.35:
		return
	_beaten = 0.0
	steady_t = lerpf(STEADY.x, STEADY.y, skill)
	if state == State.DOWN:
		state_time = down_duration          # up at once
	else:
		knock = Vector3.ZERO
		_to_idle()
	cooldown = minf(cooldown, 0.15)
	Fx.shockwave(global_position + Vector3(0, 0.25, 0), 2.6, Color(1.0, 0.28, 0.2), 0.35, false)
	Sfx.event("enemy_charge", global_position + Vector3(0, 1.6, 0), 1.0, 0.95)
	FaceLife.shout(self, 0.8)
	bark(["Enough!", "Is that all you have?", "You will have to do better!"].pick_random())
	_count("pulled_through")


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
	if kind == Kind.GUNNER and nest != null and is_instance_valid(nest) and nest.manned() \
			and String(h.get("kind", "")) != "burn":
		# the sandbags in front of the gun take blows (and bullets) from the front
		var src = h.get("source")
		var from: Vector3 = src.global_position if src is Node3D and is_instance_valid(src) \
				else global_position - dir * 3.0
		return nest.shields(from)
	var from_front := forward().dot(-dir) > 0.25
	if not from_front:
		return false
	if kind == Kind.SHIELD and not _no_shield and state in [State.IDLE, State.MOVE, State.GUARD]:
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
	Sfx.event("guard_break", at, 0.0, 1.0, true)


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
	if steady_t > 0.0:
		knock += dir * 0.6 / weight
		if life != null and is_processing():
			life.jolt(dir, 0.8)      # he feels it, and stands
		return
	var parry := 0.45 if kind == Kind.DUELIST else (0.3 if kind == Kind.OFFICER else (0.2 if kind == Kind.RIOT else 0.0))
	parry += 0.2 * skill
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
	if k in ["launch", "blast", "knockdown"]:
		var src = h.get("source")
		if src is Unit and src.team == Game.TEAM_REBEL:
			spread_fear(global_position, 6.0 if src is Player else 2.5)


func _on_damaged(h: Dictionary) -> void:
	_fear_act = 0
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
	if randf() < 0.3 and kind != Kind.DOG:
		Sfx.event("pain", global_position + Vector3(0, 1.5, 0), 0.0 if kind != Kind.BOSS else 4.0,
				1.0 if kind != Kind.BOSS else 0.72)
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
func cinematic_roar(dusty := true) -> void:
	_interrupt()
	state = State.ATTACK
	state_time = 0.0
	attack_name = "roar"
	attack_hits = []
	attack_len = anim_length("roar")
	_hit_i = 0
	play("roar", 0.1, 1.0, true)
	Fx.shockwave(global_position, 8.0, Color(1, 0.2, 0.1), 0.8, dusty)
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


func _on_broken() -> void:
	_release()
	_fear_act = 0
	_charge_t = 0.0
	officers.erase(self)   # nobody takes heart from them any more


## Ordinary soldiers can be thrown off a quay; officers, duelists and bosses hold on to something.
func _can_fall() -> bool:
	return not kind in [Kind.BOSS, Kind.MOUNTED] and not scripted and (dead or not named and not kind in [Kind.OFFICER, Kind.DUELIST])


func _on_death(h: Dictionary) -> void:
	_release()
	officers.erase(self)
	var src = h.get("source")
	if src is Unit and src.team == Game.TEAM_REBEL and kind != Kind.BOSS:
		spread_fear(global_position, (10.0 if src is Player else 4.0) * (2.0 if kind == Kind.OFFICER else 1.0))
	if src == Game.player and kind == Kind.SNIPER:
		Campaign.deed("snipers")
	if src is Player:
		(src as Player).kit.felled(self)
	if src is Player or kind in [Kind.OFFICER, Kind.BOSS, Kind.DUELIST]:
		Game.add_ko(Progression.ko_xp(kind))
	elif src is Unit and src.team == Game.TEAM_REBEL:
		Game.add_ko(Progression.ko_xp(kind))
	if h.get("finisher", false):
		pass   # the last cry was heard in the film
	elif kind == Kind.DOG:
		Sfx.play("dog_yelp", global_position + Vector3(0, 0.7, 0), -4.0, randf_range(0.9, 1.1), 0.1, 0.1)
	else:
		Sfx.event("death", global_position + Vector3(0, 1.4, 0), 0.0 if kind != Kind.BOSS else 7.0,
				1.0 if kind != Kind.BOSS else 0.75, kind == Kind.BOSS)
	if kind == Kind.FLAMER:
		_tank_explodes()
	if randf() < drop_chance:
		var pk := Pickup.new()
		var r := randf()
		pk.kind = "ration" if kind == Kind.OFFICER or r < 0.45 else ("supply" if r < 0.75 else "banner")
		if kind == Kind.DUELIST:
			pk.kind = "supply"
		get_parent().add_child(pk)
		var at := global_position
		if _quay != null and _quay.over_water(at):
			at = _quay.ashore(at)
		pk.global_position = Vector3(at.x, 0.0, at.z)
	if (kind == Kind.OFFICER or kind == Kind.DUELIST) and src == Game.player and not h.get("finisher", false):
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
			and duel == null and perch_tower == null and not _no_shield


func _crowd_ready() -> bool:
	return _blind_t <= 0.0 and _wet_t <= 0.0 and super()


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


func _footstep() -> void:
	if kind != Kind.DOG:
		Sfx.footstep(self, armored, false, 1.0 if kind == Kind.BOSS else -4.0)


func _body_event() -> String:
	return "bodyfall" if kind == Kind.DOG else "bodyfall_gear"


## Shields bang, sabres ring (see Combat.melee).
func block_event() -> String:
	if kind == Kind.GUNNER:
		return "hit_blunt"   # a sandbag
	return "hit_shield" if kind == Kind.SHIELD or kind == Kind.RIOT else "parry"


func _on_crowd_hurt(source: Unit) -> void:
	if not aggro:
		alert()
	if source != null and is_instance_valid(source) and source != target and randf() < 0.5:
		target = source
