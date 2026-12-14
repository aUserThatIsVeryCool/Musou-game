extends Node3D
## The Battle of Kaldor. Sets up the world, spawns the armies and runs the
## mission: liberate the four outposts, storm the Ministry, defeat Vorn.
## Mission events along the way: rescue the rebel leader Ilya Sorn, free a
## prisoner convoy, an armoured car, counterattacks on liberated outposts
## and a time limit at the Ministry gate.

enum Phase { OUTPOSTS, MINISTRY, BOSS, WON, LOST }

const SQUADS := [
	# position, size, mix (grunt, rifle, shield[, flamethrower] weights)
	[Vector3(0, 0, 58), 7, [1.0, 0.3, 0.0]],
	[Vector3(-26, 0, 40), 8, [1.0, 0.3, 0.2]],
	[Vector3(26, 0, 40), 8, [1.0, 0.3, 0.2]],
	[Vector3(0, 0, 40), 10, [1.0, 0.4, 0.3]],
	[Vector3(-12, 0, 8), 12, [1.0, 0.3, 0.4, 0.12]],
	[Vector3(12, 0, 18), 12, [1.0, 0.3, 0.4, 0.12]],
	[Vector3(-49, 0, 8), 8, [1.0, 0.2, 0.2]],
	[Vector3(49, 0, 8), 8, [1.0, 0.2, 0.2]],
	[Vector3(-30, 0, -25), 10, [1.0, 0.3, 0.3]],
	[Vector3(30, 0, -25), 10, [1.0, 0.3, 0.3]],
	[Vector3(0, 0, -28), 12, [1.0, 0.4, 0.5, 0.15]],
	[Vector3(0, 0, -46), 8, [0.6, 0.2, 0.6]],
]

var level: Level
var player: Player
var cam: CameraRig
var hud: Hud
var units_root: Node3D
var outposts: Array[Outpost] = []
var phase := Phase.OUTPOSTS
var boss: Enemy
var captured := 0
var ended := false
var _reinforce_t := 40.0
var _boss_intro := false
var _embers: CPUParticles3D
var _sun: DirectionalLight3D
# mission events
var ilya: Ally
var _ilya_state := 0          # 0 waiting, 1 ambushed, 2 rescued, 3 fallen
var _ilya_street := ""
var _ilya_ambush: Array = []
var _convoy_state := 0        # 0 waiting, 1 marching, 2 freed, 3 lost, 4 cancelled
var _convoy_path: PackedVector3Array
var _convoy_d := 0.0
var _convoy_pos := Vector3.ZERO
var _convoy_len := 0.0
var prisoners: Array = []
var _escort: Array = []
var _gate_timer := -1.0
var _gate_reopen := -1.0
var _counter_t := 80.0
var _counter_n := 0
var _counter: Dictionary = {}
var apc: ArmoredCar
var _apc_state := 0           # 0 waiting, 1 rolling, 2 destroyed
var _ev_tick := 0.0
var _gate_warned := 0
# atmosphere and cut-scenes
var day: DayCycle
var weather: Weather
var fires: Fires
var audio: BattleAudio
var cine: Cinematics
var _env: Environment


func _ready() -> void:
	get_tree().paused = false
	Engine.time_scale = 1.0
	Game.reset()
	Game.battle = self
	Game.in_battle = true
	Fx.clear()
	_environment()
	level = Level.new()
	level.name = "Level"
	add_child(level)
	Game.level = level
	level.build()
	day = DayCycle.new()
	day.name = "DayCycle"
	add_child(day)
	day.setup(_env, _sun, level.lamp_lights)
	weather = Weather.new()
	weather.name = "Weather"
	add_child(weather)
	weather.setup(level, day)
	fires = Fires.new()
	fires.name = "Fires"
	add_child(fires)
	fires.setup(level, [Vector3(-34, 0, 48), Vector3(30, 0, -18), Vector3(22, 0, 62)])
	audio = BattleAudio.new()
	audio.battle = self
	add_child(audio)
	cine = Cinematics.new()
	cine.battle = self
	add_child(cine)
	units_root = Node3D.new()
	units_root.name = "Units"
	add_child(units_root)

	player = Player.new()
	player.position = Level.PLAYER_START
	player.rotation.y = PI
	units_root.add_child(player)
	cam = CameraRig.new()
	cam.target = player
	add_child(cam)
	player.cam = cam
	player.died.connect(_on_player_died)

	for i in 6:
		var a := Ally.new()
		a.position = Level.PLAYER_START + Vector3(randf_range(-6, 6), 0, randf_range(2, 7))
		a.rotation.y = PI
		units_root.add_child(a)
	for b in Level.BASES:
		var o := Outpost.new().setup(b, units_root)
		add_child(o)
		o.captured.connect(_on_outpost_captured)
		outposts.append(o)
	for s in SQUADS:
		_spawn_squad(s[0], s[1], s[2], false)
	for p in level.barrel_spots:
		var br := Barrel.new()
		br.position = p
		units_root.add_child(br)
	for p in [Vector3(-30, 0, 44), Vector3(28, 0, -22), Vector3(-62, 0, 34), Vector3(-5, 0, 62),
			Vector3(-96, 0, 34), Vector3(98, 0, -20)]:
		_burning(p)
	_setup_embers()

	hud = Hud.new()
	add_child(hud)
	hud.bind(self)
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	Sfx.play_ambience("ambience_battle", -14.0)
	Sfx.set_loop("city_night_loop", -22.0, 3.0)
	_set_objective()
	if Game.skip_cutscenes:
		intro_done()
	else:
		cine.intro()


## Called when the intro flight is over (or skipped): the uprising begins.
func intro_done() -> void:
	audio.set_mode("auto")
	Sfx.play("battle_cry", null, -4.0, 1.0, 0.0)
	if player.char_id == "tomas":
		Game.talk("player", "Twenty years I forged their chains. Tonight we break them! With me, comrades!")
	else:
		Game.talk("player", "Today the city takes back its streets. With me, comrades!")
	_radio("This is Ilya. The whole city heard that broadcast - now let them hear us.")
	_radio("Four Directorate outposts hold the districts. Take them and the gate machinery is ours.")
	Game.say("Liberate the four outposts to break open the Ministry gate.", Game.COL_GOLD)


## Ilya on the radio - or Dana, if Ilya has fallen.
func _radio(text: String) -> void:
	Game.talk("dana" if _ilya_state == 3 else "ilya", text, "radio")


# --- world dressing --------------------------------------------------------------------------------

func _environment() -> void:
	var env := Environment.new()
	_env = env
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.11, 0.12, 0.22)
	sm.sky_horizon_color = Color(0.72, 0.4, 0.3)
	sm.sky_curve = 0.12
	sm.ground_bottom_color = Color(0.08, 0.06, 0.06)
	sm.ground_horizon_color = Color(0.42, 0.3, 0.28)
	sm.sun_angle_max = 18.0
	sm.sun_curve = 0.08
	sky.sky_material = sm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = 1.05
	env.glow_enabled = true
	env.glow_intensity = 0.7
	env.glow_bloom = 0.08
	env.glow_hdr_threshold = 0.9
	env.fog_enabled = true
	env.fog_light_color = Color(0.42, 0.34, 0.36)
	env.fog_density = 0.0045
	env.fog_sky_affect = 0.25
	env.ssao_enabled = true
	env.adjustment_enabled = true
	env.adjustment_saturation = 0.95
	env.adjustment_contrast = 1.05
	var we := WorldEnvironment.new()
	we.environment = env
	we.add_to_group("world_env")
	add_child(we)
	_sun = DirectionalLight3D.new()
	_sun.add_to_group("sun")
	_sun.light_color = Color(1.0, 0.78, 0.62)
	_sun.light_energy = 1.15
	_sun.rotation_degrees = Vector3(-24, -35, 0)
	_sun.shadow_enabled = true
	_sun.directional_shadow_max_distance = 90.0
	_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	add_child(_sun)
	Settings.apply_graphics.call_deferred()


func _burning(p: Vector3) -> void:
	var f := CPUParticles3D.new()
	f.amount = 24
	f.lifetime = 1.1
	var q := QuadMesh.new()
	q.size = Vector2(1.1, 1.1)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = Fx.SOFT
	q.material = m
	f.mesh = q
	f.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	f.emission_box_extents = Vector3(0.7, 0.2, 1.2)
	f.direction = Vector3.UP
	f.spread = 12.0
	f.initial_velocity_min = 1.2
	f.initial_velocity_max = 2.6
	f.gravity = Vector3(0, 1.2, 0)
	f.scale_amount_min = 0.6
	f.scale_amount_max = 1.5
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.35, 1.0])
	g.colors = PackedColorArray([Color(1.0, 0.8, 0.35, 1.0), Color(1.0, 0.3, 0.06, 0.8), Color(0.1, 0.08, 0.08, 0.0)])
	f.color_ramp = g
	f.position = p + Vector3(0, 1.4, 0)
	f.visibility_aabb = AABB(Vector3(-3, -1, -3), Vector3(6, 8, 6))
	add_child(f)
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.5, 0.2)
	l.light_energy = 2.0
	l.omni_range = 9.0
	l.position = p + Vector3(0, 2.2, 0)
	add_child(l)
	Sfx.loop3d(l, "fire_loop", -9.0, 24.0, 5.0)
	var t := l.create_tween().set_loops()
	t.tween_property(l, "light_energy", 1.4, randf_range(0.12, 0.2))
	t.tween_property(l, "light_energy", 2.3, randf_range(0.15, 0.25))


func _setup_embers() -> void:
	_embers = CPUParticles3D.new()
	_embers.amount = 70
	_embers.lifetime = 5.0
	_embers.preprocess = 5.0
	var q := QuadMesh.new()
	q.size = Vector2(0.07, 0.07)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = Fx.SOFT
	q.material = m
	_embers.mesh = q
	_embers.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_embers.emission_box_extents = Vector3(22, 1, 22)
	_embers.direction = Vector3(0.3, 1, 0.1)
	_embers.spread = 40.0
	_embers.initial_velocity_min = 0.4
	_embers.initial_velocity_max = 1.2
	_embers.gravity = Vector3(0.25, 0.35, 0)
	_embers.color = Color(1.0, 0.45, 0.15)
	_embers.local_coords = false
	_embers.visibility_aabb = AABB(Vector3(-30, -5, -30), Vector3(60, 30, 60))
	_embers.set_meta("base_amount", _embers.amount)
	_embers.add_to_group("quality_particles")
	add_child(_embers)


# --- spawning -------------------------------------------------------------------------------------------

func _mix_kind(mix: Array) -> int:
	var fl: float = mix[3] if mix.size() > 3 else 0.0
	var total: float = mix[0] + mix[1] + mix[2] + fl
	var r := randf() * total
	if r < mix[0]:
		return Enemy.Kind.GRUNT
	if r < mix[0] + mix[1]:
		return Enemy.Kind.RIFLE
	if r < mix[0] + mix[1] + mix[2]:
		return Enemy.Kind.SHIELD
	return Enemy.Kind.FLAMER


func _spawn_squad(center: Vector3, n: int, mix: Array, hunting: bool) -> Array:
	var out: Array = []
	n = int(round(n * clampf(Game.difficulty, 0.7, 1.4)))
	for i in n:
		var p := center + Vector3(randf_range(-4, 4), 0, randf_range(-4, 4))
		if not level.is_open(p):
			p = center
		var e := Enemy.new().configure(_mix_kind(mix))
		e.position = p
		e.rotation.y = randf() * TAU
		units_root.add_child(e)
		if hunting:
			e.aggro = true
			e.leash = 160.0
		out.append(e)
	return out


func _spawn_named(k: int, pos: Vector3, title: String) -> Enemy:
	var e := Enemy.new().configure(k)
	e.display_name = title
	e.position = pos
	e.rotation.y = 0.0
	units_root.add_child(e)
	return e


func _physics_process(delta: float) -> void:
	if ended:
		return
	if is_instance_valid(player) and _embers:
		_embers.global_position = player.global_position + Vector3(0, 2, 0)
	if Game.cinematic:
		return   # the mission clock stops during cut-scenes
	_update_day()
	if phase == Phase.OUTPOSTS or phase == Phase.MINISTRY:
		_reinforce_t -= delta
		if _reinforce_t <= 0.0:
			_reinforce_t = randf_range(28.0, 40.0) / Game.difficulty
			_reinforce()
	if phase == Phase.MINISTRY and not _boss_intro and is_instance_valid(player) \
			and player.global_position.z < Level.GATE_POS.z - 4.0:
		_boss_intro = true
		_engage_boss()
	_events(delta)


## Dusk at the start, deep night while the outposts fall, the first light during the fight with Vorn.
func _update_day() -> void:
	var t := 0.0
	match phase:
		Phase.OUTPOSTS:
			t = 0.05 + 0.1 * clampf(Game.battle_time / 360.0, 0.0, 1.0) + 0.33 * captured / 4.0
		Phase.MINISTRY:
			t = 0.55
		Phase.BOSS:
			t = 0.62 + (0.05 * boss.boss_phase if is_instance_valid(boss) else 0.0)
		_:
			return
	day.target = maxf(day.target, t)


func _reinforce() -> void:
	if Game.count_team(Game.TEAM_REGIME) > 130 or not is_instance_valid(player):
		return
	var options: Array = []
	for s in Level.SPAWNS:
		var d: float = s.distance_to(player.global_position)
		if d > 35.0 and d < 95.0:
			options.append(s)
	if options.is_empty():
		return
	var sp: Vector3 = options.pick_random()
	_spawn_squad(sp, randi_range(7, 10), [1.0, 0.35, 0.35, 0.15], true)
	Game.add_morale(-3.0)
	var dir := "north" if sp.z < player.global_position.z - 20 else ("south" if sp.z > player.global_position.z + 20 else
			("west" if sp.x < player.global_position.x else "east"))
	Game.say("Directorate reinforcements approaching from the %s!" % dir, Game.COL_BAD)


# --- mission flow ----------------------------------------------------------------------------------------------

func _set_objective() -> void:
	match phase:
		Phase.OUTPOSTS:
			Game.objective_changed.emit("Liberate the Directorate outposts  (%d/4)" % captured)
		Phase.MINISTRY:
			Game.objective_changed.emit("Storm the Ministry of Order through the open gate")
		Phase.BOSS:
			Game.objective_changed.emit("Defeat Grand Marshal Vorn")
		Phase.WON:
			Game.objective_changed.emit("Kaldor is free!")
		Phase.LOST:
			Game.objective_changed.emit("The uprising has been crushed")


func _on_outpost_captured(o: Outpost) -> void:
	captured += 1
	if ended:
		return
	_set_objective()
	Game.add_morale(20.0, "The people of Kaldor rise up!")
	level.liberate_area(o.global_position, 46.0)
	Sfx.play("crowd_cheer", null, -10.0, 1.0, 0.05)
	if not _counter.is_empty() and _counter.outpost == o:
		_counter = {}
	if o.id == "camp" and _convoy_state == 0:
		_convoy_state = 4  # the camp is free before the convoy could leave
	for i in 3:
		var a := Ally.new()
		a.position = Level.PLAYER_START + Vector3(randf_range(-5, 5), 0, randf_range(-3, 3))
		if Game.count_team(Game.TEAM_REBEL) < 30:
			units_root.add_child(a)
		else:
			a.free()
	if captured >= 4:
		_open_ministry()
	else:
		Game.say("%d outpost%s left. The people are joining the uprising!" % [4 - captured,
				"" if 4 - captured == 1 else "s"], Game.COL_INFO)
		var lines := ["%s is ours! Look - the lights are coming on in the windows." % o.title,
			"%s has fallen! People are tearing down the posters out there." % o.title,
			"One more district free. Keep going, %s!" % Game.player_short_name()]
		_radio(lines[(captured - 1) % lines.size()])


func _open_ministry() -> void:
	phase = Phase.MINISTRY
	_set_objective()
	await get_tree().create_timer(2.0, false).timeout
	if ended:
		return
	Sfx.play("alarm", null, -4.0, 0.9, 0.0)
	Game.say("All outposts have fallen! The workers have seized the gate machinery!", Game.COL_GOLD)
	level.open_gate()
	level.silence_speakers(Vector3.ZERO, 999.0)
	Game.shake(0.5)
	Game.rumble(0.4, 0.6, 0.6)
	_counter = {}
	_gate_timer = 150.0
	Game.say("The workers can only hold the gate machinery for a short while - get inside, quickly!",
			Game.COL_GOLD)
	_radio("The gate is open! Our people can only hold the machinery for a few minutes - move!")
	_gate_warned = 0
	# the Ministry's last defenders
	_spawn_squad(Vector3(-18, 0, -66), 10, [1.0, 0.2, 0.6, 0.15], false)
	_spawn_squad(Vector3(18, 0, -66), 10, [1.0, 0.2, 0.6, 0.15], false)
	_spawn_squad(Vector3(0, 0, -80), 12, [0.8, 0.4, 0.8, 0.2], false)
	for t in level.tower_spots:
		if t.z < Level.GATE_POS.z:
			_spawn_sniper(t)
	_spawn_squad(Vector3(-36, 0, -92), 8, [1.0, 0.5, 0.3], false)
	_spawn_squad(Vector3(36, 0, -92), 8, [1.0, 0.5, 0.3], false)
	_spawn_named(Enemy.Kind.OFFICER, Vector3(-14, 0, -76), "Major Kessel")
	_spawn_named(Enemy.Kind.OFFICER, Vector3(14, 0, -76), "Major Ruhn")
	boss = _spawn_named(Enemy.Kind.BOSS, Vector3(0, 0, -85), "Grand Marshal Vorn")
	boss.phase_changed.connect(_on_boss_phase)
	boss.died.connect(_on_boss_died)
	await get_tree().create_timer(4.0, false).timeout
	if ended:
		return
	Game.talk("vorn", "Iron Guard, to the Ministry! Nobody passes that gate alive!", "broadcast")


func _engage_boss() -> void:
	phase = Phase.BOSS
	_set_objective()
	if _gate_timer > 0.0:
		_gate_timer = -1.0
		Game.add_morale(10.0, "We are through the Ministry gate!")
	if is_instance_valid(boss) and not boss.dead:
		if not Game.skip_cutscenes:
			await cine.boss_entrance(boss)
			if ended or not is_instance_valid(boss):
				return
		boss.alert()
		Game.focus_changed.emit(boss)
	audio.set_mode("boss")
	Sfx.play("battle_cry", null, -6.0, 0.85, 0.0)
	Game.talk("player", "Vorn! Your Directorate ends tonight!")


func _on_boss_phase(e: Enemy, p: int) -> void:
	if ended:
		return
	if p == 1:
		Game.talk("vorn", "Iron Guard! Crush %s!" % ("her" if player.char_id == "mara" else "him"))
		_spawn_squad(e.global_position + Vector3(-8, 0, -6), 8, [0.6, 0.2, 1.0], true)
		_spawn_squad(e.global_position + Vector3(8, 0, -6), 8, [0.6, 0.2, 1.0], true)
	else:
		Game.talk("vorn", "ENOUGH! I am the ORDER of this city!")
		_radio("He's wounded! The sky is getting light - finish it!")
		e.move_speed *= 1.2
		e.damage *= 1.15
		_spawn_squad(e.global_position + Vector3(0, 0, -8), 10, [1.0, 0.5, 0.5], true)
	Game.focus_changed.emit(e)


func _on_boss_died(_u: Unit) -> void:
	if ended:
		return
	ended = true
	phase = Phase.WON
	_set_objective()
	Engine.time_scale = 0.3
	Game.say("Grand Marshal Vorn has fallen!", Game.COL_GOLD)
	Sfx.stop_music(2.0)
	hud.letterbox(true, 0.4)
	if is_instance_valid(cam):
		cam.punch(18.0, 2.5, 1.4)
	Game.rumble(0.8, 1.0, 0.8)
	await get_tree().create_timer(1.6, true, false, true).timeout
	Engine.time_scale = 1.0
	for u in Game.units.duplicate():
		if u is Enemy or u is ArmoredCar:
			u.passive = 1
	Game.say("The Directorate's soldiers throw down their weapons and flee!", Game.COL_GOOD)
	if is_instance_valid(player) and not player.dead:
		player.celebrate()
	for u in Game.units:
		if u is Ally:
			u.cheer()
	Sfx.play("victory", null, -2.0, 1.0, 0.0)
	Sfx.play("crowd_cheer", null, -6.0, 1.0, 0.0)
	_radio("He's down! Vorn is down! Kaldor... Kaldor is free!")
	await get_tree().create_timer(3.0, false).timeout
	for u in Game.units.duplicate():
		if u is Enemy or u is ArmoredCar:
			u.vanish()
	if Game.skip_cutscenes:
		day.target = 1.0
		day.rate = 0.08
		level.topple_statue()
		level.liberate_everything()
		Game.say("Vorn's statue falls. Kaldor is free!", Game.COL_GOOD)
		await get_tree().create_timer(2.0, false).timeout
		hud.show_end(true)
	else:
		hud.letterbox(false, 0.2)
		await get_tree().create_timer(1.0, false).timeout
		cine.ending()


func _on_player_died(_u: Unit) -> void:
	if ended:
		return
	ended = true
	phase = Phase.LOST
	_set_objective()
	Engine.time_scale = 0.35
	Game.say("%s has fallen..." % player.display_name, Game.COL_BAD)
	Sfx.stop_music(1.5)
	await get_tree().create_timer(1.2, true, false, true).timeout
	Engine.time_scale = 1.0
	for u in Game.units:
		if u is Enemy:
			u.passive = 2
	Sfx.play("defeat", null, -2.0, 1.0, 0.0)
	await get_tree().create_timer(3.0, false).timeout
	hud.show_end(false)


func _exit_tree() -> void:
	Engine.time_scale = 1.0
	Game.in_battle = false
	Sfx.stop_ambience()


# --- mission events ------------------------------------------------------------------------------------------------

func _spawn_sniper(tower: Vector3) -> Enemy:
	var e := Enemy.new().configure(Enemy.Kind.SNIPER)
	e.position = tower
	e.rotation.y = randf() * TAU
	units_root.add_child(e)
	e.perch(7.23)
	return e


func _events(delta: float) -> void:
	_ev_tick -= delta
	_convoy_move(delta)
	_gate_events(delta)
	if _ev_tick > 0.0:
		return
	_ev_tick = 0.5
	var t := Game.battle_time
	if phase == Phase.OUTPOSTS:
		if _ilya_state == 0 and (t > 70.0 or captured >= 1):
			_start_ilya()
		if _convoy_state == 0 and (t > 140.0 or captured >= 2):
			_start_convoy()
		if _apc_state == 0 and captured >= 2:
			_apc_state = 1
			_spawn_apc.call_deferred()
		if captured >= 1 and _counter.is_empty() and _counter_n < 3:
			_counter_t -= 0.5
			if _counter_t <= 0.0:
				_start_counterattack()
	_check_ilya()
	_check_convoy()
	_check_counterattack()


## Lines for the HUD's event panel.
func event_lines() -> PackedStringArray:
	var out := PackedStringArray()
	if ended:
		return out
	if _ilya_state == 1 and is_instance_valid(ilya):
		out.append("RESCUE ILYA SORN on %s  -  his health %d %%" % [_ilya_street, int(100.0 * ilya.hp / ilya.max_hp)])
	if _convoy_state == 1:
		out.append("FREE THE PRISONER CONVOY before it reaches the Ministry  -  guards left: %d" % _escort.size())
	if not _counter.is_empty():
		out.append("DEFEND %s  -  %s is retaking it (%d / 10 s)" % [_counter.outpost.title,
				_counter.officer.display_name, int(_counter.hold)])
	if _apc_state == 1 and is_instance_valid(apc) and not apc.dead:
		out.append("DESTROY THE ARMORED CAR  -  hull %d %%" % int(100.0 * apc.hp / apc.max_hp))
	if _gate_timer > 0.0:
		out.append("GET THROUGH THE GATE  -  it closes in %d:%02d" % [int(_gate_timer) / 60, int(_gate_timer) % 60])
	elif _gate_reopen > 0.0:
		out.append("THE GATE IS SHUT  -  the workers will force it open again in %d s" % int(_gate_reopen))
	return out


## [position, color] markers for the minimap.
func map_markers() -> Array:
	var out: Array = []
	if _ilya_state == 1 and is_instance_valid(ilya):
		out.append([ilya.global_position, Color(0.4, 1.0, 0.5)])
	if _convoy_state == 1:
		out.append([_convoy_pos, Color(1.0, 0.65, 0.2)])
	if not _counter.is_empty():
		out.append([_counter.outpost.global_position, Color(1.0, 0.3, 0.25)])
	if _apc_state == 1 and is_instance_valid(apc) and not apc.dead:
		out.append([apc.global_position, Color(1.0, 0.85, 0.3)])
	if _gate_timer > 0.0 or _gate_reopen > 0.0:
		out.append([Level.GATE_POS, Color(0.5, 0.8, 1.0)])
	return out


# Ilya Sorn: the uprising's organiser is ambushed in the streets -------------------

func _start_ilya() -> void:
	var spots := [Vector3(-36, 0, 40), Vector3(36, 0, 40), Vector3(-28, 0, -25), Vector3(28, 0, -25),
		Vector3(-18, 0, 40), Vector3(18, 0, 40)]
	var best: Vector3 = spots[0]
	var best_score := INF
	for sp in spots:
		var d: float = sp.distance_to(player.global_position)
		var score := absf(d - 48.0)
		if d < 30.0:
			score += 100.0
		if score < best_score:
			best_score = score
			best = sp
	_ilya_state = 1
	_ilya_street = "Market Street" if best.z > 0.0 else "Foundry Street"
	ilya = Ally.new()
	ilya.model_name = "rebel_a"
	ilya.display_name = "Ilya Sorn"
	ilya.named = true
	ilya.max_hp = 1100.0
	ilya.damage = 30.0
	ilya.guard_home = true
	ilya.position = best
	units_root.add_child(ilya)
	ilya.died.connect(_on_ilya_died)
	_ilya_ambush = _spawn_squad(best + Vector3(0, 0, 5), 9, [1.0, 0.3, 0.3], false)
	_ilya_ambush.append(_spawn_named(Enemy.Kind.OFFICER, best + Vector3(4, 0, -4), "Lieutenant Graf"))
	for e in _ilya_ambush:
		e.aggro = true
		e.leash = 60.0
	Sfx.play("alarm", null, -10.0, 1.1, 0.0)
	Game.talk("ilya", "They found me on %s! %s, I can't hold them for long!" % [_ilya_street,
			Game.player_short_name()], "radio")
	Game.say("Rescue Ilya Sorn on %s!" % _ilya_street, Game.COL_GOLD)


func _check_ilya() -> void:
	if _ilya_state != 1 or not is_instance_valid(ilya) or ilya.dead:
		return
	_ilya_ambush = _ilya_ambush.filter(func(e): return is_instance_valid(e) and not e.dead)
	for e in _ilya_ambush:
		if e.global_position.distance_to(ilya.global_position) < 22.0:
			return
	_ilya_state = 2
	ilya.guard_home = false
	ilya.heal(ilya.max_hp * 0.5)
	player.add_fury(30.0)
	Game.add_morale(15.0, "Ilya Sorn is safe!")
	Game.talk("ilya", "Thank you, comrade. I'll fight at your side!")


func _on_ilya_died(_u: Unit) -> void:
	if _ilya_state != 1:
		return
	_ilya_state = 3
	Game.add_morale(-20.0, "Ilya Sorn has been killed!")
	Game.talk("dana", "Ilya is gone... This is Dana, I have the radio now. Make them pay for him.", "radio")


# Prisoner convoy from Labor Camp 7 to the Ministry ----------------------------------------

func _start_convoy() -> void:
	var camp: Outpost = null
	for o in outposts:
		if o.id == "camp":
			camp = o
	if camp == null or camp.team != Game.TEAM_REGIME:
		_convoy_state = 4
		return
	var start := camp.global_position + Vector3(16, 0, 0)
	var goal := Level.GATE_POS + Vector3(0, 0, 3.5)
	_convoy_path = level.find_path(start, goal)
	if _convoy_path.is_empty():
		_convoy_state = 4
		return
	_convoy_path.insert(0, start)
	_convoy_len = 0.0
	for i in range(1, _convoy_path.size()):
		_convoy_len += _convoy_path[i - 1].distance_to(_convoy_path[i])
	_convoy_d = 10.0
	_convoy_pos = _path_point(_convoy_d)
	_convoy_state = 1
	for i in 6:
		var pr := Prisoner.new()
		pr.position = _path_point(_convoy_d - 1.8 * i) + Vector3(0.7 if i % 2 == 0 else -0.7, 0, 0)
		units_root.add_child(pr)
		prisoners.append(pr)
	_escort = _spawn_squad(_convoy_pos + Vector3(0, 0, 3), 8, [1.0, 0.5, 0.5], false)
	_escort.append(_spawn_named(Enemy.Kind.OFFICER, _convoy_pos + Vector3(2, 0, 0), "Warden Kroll"))
	Sfx.play("alarm", null, -10.0, 0.9, 0.0)
	Game.say("A prisoner convoy is leaving Labor Camp 7 for the Ministry's cells! Stop it!", Game.COL_GOLD)
	_radio("A prisoner convoy is leaving Labor Camp 7! If it reaches the Ministry, we'll never see them again.")


func _path_point(d: float) -> Vector3:
	d = maxf(d, 0.0)
	for i in range(1, _convoy_path.size()):
		var seg: float = _convoy_path[i - 1].distance_to(_convoy_path[i])
		if d <= seg:
			return _convoy_path[i - 1].lerp(_convoy_path[i], d / maxf(seg, 0.01))
		d -= seg
	return _convoy_path[_convoy_path.size() - 1]


func _convoy_move(delta: float) -> void:
	if _convoy_state != 1:
		return
	# the column only marches while its guards are with it
	var guarded := false
	for e in _escort:
		if is_instance_valid(e) and not e.dead and e.global_position.distance_to(_convoy_pos) < 14.0:
			guarded = true
			break
	if guarded:
		_convoy_d += 1.7 * delta
	_convoy_pos = _path_point(_convoy_d)
	var ahead := (_path_point(_convoy_d + 1.0) - _convoy_pos).normalized()
	var side := ahead.cross(Vector3.UP)
	for i in prisoners.size():
		var pr: Prisoner = prisoners[i]
		if is_instance_valid(pr):
			pr.slot = _path_point(_convoy_d - 1.8 * i) + side * (0.7 if i % 2 == 0 else -0.7)


func _check_convoy() -> void:
	if _convoy_state != 1:
		return
	_escort = _escort.filter(func(e): return is_instance_valid(e) and not e.dead)
	for i in _escort.size():
		var e: Enemy = _escort[i]
		var a := TAU * i / maxf(1.0, _escort.size())
		e.home = _convoy_pos + Vector3(cos(a), 0, sin(a)) * 3.5
	if _escort.is_empty():
		_free_prisoners()
	elif _convoy_d >= _convoy_len - 0.5:
		_convoy_state = 3
		for pr in prisoners:
			if is_instance_valid(pr):
				pr.leave()
		prisoners.clear()
		for e in _escort:
			e.home = e.global_position
		Game.add_morale(-15.0, "The prisoners have been dragged into the Ministry...")


func _free_prisoners() -> void:
	_convoy_state = 2
	for pr in prisoners:
		if is_instance_valid(pr):
			pr.freed = true
			pr.walking = false
	Game.add_morale(12.0, "The prisoners are free!")
	Game.talk("prisoner", "Give us their rifles - we fight with you!")
	player.heal(player.max_hp * 0.15)
	Sfx.play("capture", null, -6.0, 1.1, 0.0)
	await get_tree().create_timer(2.5, false).timeout
	if ended:
		return
	var n := 0
	for pr in prisoners:
		if not is_instance_valid(pr):
			continue
		if n < 4:
			var a := Ally.new()
			a.position = pr.global_position
			units_root.add_child(a)
			Fx.dust(pr.global_position, 0.6)
			pr.queue_free()
		else:
			pr.walking = true
			pr.slot = Level.PLAYER_START
			get_tree().create_timer(14.0, false).timeout.connect(func():
				if is_instance_valid(pr):
					pr.leave())
		n += 1
	prisoners.clear()


# Counterattacks on liberated outposts ---------------------------------------------------------------

func _start_counterattack() -> void:
	var options: Array = []
	for o in outposts:
		if o.team == Game.TEAM_REBEL and o.global_position.distance_to(player.global_position) > 35.0:
			options.append(o)
	if options.is_empty():
		_counter_t = 10.0
		return
	var o: Outpost = options.pick_random()
	var from: Vector3 = Level.SPAWNS[0]
	for sp in Level.SPAWNS:
		if sp.distance_to(o.global_position) < from.distance_to(o.global_position):
			from = sp
	var names := ["Captain Morrow", "Captain Viktor Hale", "Major Szabo", "Captain Ines Roth"]
	var officer := _spawn_named(Enemy.Kind.OFFICER, from, names[_counter_n % names.size()])
	officer.home = o.global_position
	var squad := _spawn_squad(from + Vector3(0, 0, 3), 7, [1.0, 0.3, 0.4, 0.1], false)
	for e in squad:
		e.home = o.global_position + Vector3(randf_range(-6, 6), 0, randf_range(-6, 6))
	_counter = {"outpost": o, "officer": officer, "squad": squad, "hold": 0.0}
	_counter_n += 1
	Sfx.play("alarm", null, -8.0, 1.0, 0.0)
	Game.say("The Directorate is counterattacking %s! Defend it!" % o.title, Game.COL_BAD)
	_radio("%s is under attack - %s is leading them. Get back there!" % [o.title, officer.display_name])


func _check_counterattack() -> void:
	if _counter.is_empty():
		return
	var o: Outpost = _counter.outpost
	var officer: Enemy = _counter.officer
	if not is_instance_valid(officer) or officer.dead:
		_counter = {}
		_counter_t = randf_range(75.0, 100.0) / Game.difficulty
		Game.add_morale(8.0, "The counterattack on %s has been repelled!" % o.title)
		return
	if o.team != Game.TEAM_REBEL:
		_counter = {}
		return
	if officer.global_position.distance_to(o.global_position) < 7.0:
		_counter["hold"] = float(_counter["hold"]) + 0.5
		if float(_counter["hold"]) >= 10.0:
			_counter = {}
			_counter_t = randf_range(80.0, 110.0) / Game.difficulty
			var squad: Array = [officer]
			for e in Game.units_near(o.global_position, 25.0, Game.TEAM_REGIME):
				if e is Enemy and not e in squad:
					squad.append(e)
			o.recapture(squad)
			captured = maxi(0, captured - 1)
			_set_objective()
			Game.add_morale(-25.0, "%s has fallen back into Directorate hands!" % o.title)


# The armoured car ------------------------------------------------------------------------------------------------

func _spawn_apc() -> void:
	await get_tree().create_timer(6.0, false).timeout
	if ended or not is_instance_valid(player):
		return
	var options: Array = []
	for sp in Level.SPAWNS:
		var d: float = sp.distance_to(player.global_position)
		if d > 35.0 and d < 90.0 and sp.z > Level.GATE_POS.z + 2.0:
			options.append(sp)
	var sp: Vector3 = options.pick_random() if not options.is_empty() else Level.SPAWNS[6]
	apc = ArmoredCar.new()
	apc.position = sp
	apc.rotation.y = atan2(player.global_position.x - sp.x, player.global_position.z - sp.z)
	units_root.add_child(apc)
	apc.died.connect(_on_apc_died)
	_spawn_squad(sp + Vector3(0, 0, 6), 6, [1.0, 0.5, 0.5], true)
	Sfx.play("alarm", null, -6.0, 0.8, 0.0)
	Game.say("An armored car of the Iron Guard is rolling into the city!", Game.COL_BAD)
	if not Game.skip_cutscenes:
		await cine.vehicle_entrance(apc)
		if ended:
			return
	audio.set_mode("boss")
	_radio("That's the Iron Fist! Hit it with charge attacks and Fury - its gun can't track you up close.")


func _on_apc_died(_u: Unit) -> void:
	_apc_state = 2
	if ended:
		return
	player.add_fury(40.0)
	Game.add_morale(15.0, "The armored car is burning!")
	if phase != Phase.BOSS:
		audio.set_mode("auto")
	_radio("The Iron Fist is burning! Did you see that?")


# The gate machinery: a time limit to get into the Ministry district --------------------------

func _gate_events(delta: float) -> void:
	if phase != Phase.MINISTRY:
		return
	if _gate_timer > 0.0:
		_gate_timer -= delta
		if _gate_timer < 60.0 and _gate_warned < 1:
			_gate_warned = 1
			_radio("One minute left on the gate! They're cutting through to the machinery room!")
		elif _gate_timer < 20.0 and _gate_warned < 2:
			_gate_warned = 2
			_radio("Twenty seconds! Run!")
		if _gate_timer <= 0.0:
			_gate_timer = -1.0
			_gate_reopen = 40.0
			level.close_gate()
			Sfx.play("alarm", null, -4.0, 0.8, 0.0)
			Game.add_morale(-15.0, "The Directorate has retaken the gate machinery - the gate is closing!")
			_radio("They've retaken the machinery! Hold on, the workers are regrouping...")
	elif _gate_reopen > 0.0:
		_gate_reopen -= delta
		if _gate_reopen <= 0.0:
			_gate_reopen = -1.0
			_gate_timer = 120.0
			_gate_warned = 0
			level.open_gate()
			Game.say("The workers have forced the gate open again! Go, go!", Game.COL_GOLD)
