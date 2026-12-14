extends Node3D
## The Battle of Kaldor. Sets up the world, spawns the armies and runs the
## mission: liberate the four outposts, storm the Ministry, defeat Vorn.

enum Phase { OUTPOSTS, MINISTRY, BOSS, WON, LOST }

const SQUADS := [
	# position, size, mix (grunt, rifle, shield weights)
	[Vector3(0, 0, 58), 7, [1.0, 0.3, 0.0]],
	[Vector3(-26, 0, 40), 8, [1.0, 0.3, 0.2]],
	[Vector3(26, 0, 40), 8, [1.0, 0.3, 0.2]],
	[Vector3(0, 0, 40), 10, [1.0, 0.4, 0.3]],
	[Vector3(-12, 0, 8), 12, [1.0, 0.3, 0.4]],
	[Vector3(12, 0, 18), 12, [1.0, 0.3, 0.4]],
	[Vector3(-49, 0, 8), 8, [1.0, 0.2, 0.2]],
	[Vector3(49, 0, 8), 8, [1.0, 0.2, 0.2]],
	[Vector3(-30, 0, -25), 10, [1.0, 0.3, 0.3]],
	[Vector3(30, 0, -25), 10, [1.0, 0.3, 0.3]],
	[Vector3(0, 0, -28), 12, [1.0, 0.4, 0.5]],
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
	Sfx.play_music("music_battle", -9.0, 2.0)
	Sfx.play_ambience("ambience_battle", -14.0)
	Sfx.play("battle_cry", null, -4.0, 1.0, 0.0)
	_intro()


func _intro() -> void:
	_set_objective()
	Game.say("Kaldor, the 14th year of the Directorate.", Game.COL_INFO)
	await get_tree().create_timer(2.0, false).timeout
	Game.say("Mara: \"Today the city takes back its streets. With me, comrades!\"", Game.COL_GOOD)
	await get_tree().create_timer(3.0, false).timeout
	Game.say("Liberate the four outposts to break open the Ministry gate.", Game.COL_GOLD)


# --- world dressing --------------------------------------------------------------------------------

func _environment() -> void:
	var env := Environment.new()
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
	add_child(we)
	_sun = DirectionalLight3D.new()
	_sun.light_color = Color(1.0, 0.78, 0.62)
	_sun.light_energy = 1.15
	_sun.rotation_degrees = Vector3(-24, -35, 0)
	_sun.shadow_enabled = true
	_sun.directional_shadow_max_distance = 90.0
	_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	add_child(_sun)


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
	add_child(_embers)


# --- spawning -------------------------------------------------------------------------------------------

func _mix_kind(mix: Array) -> int:
	var total: float = mix[0] + mix[1] + mix[2]
	var r := randf() * total
	if r < mix[0]:
		return Enemy.Kind.GRUNT
	if r < mix[0] + mix[1]:
		return Enemy.Kind.RIFLE
	return Enemy.Kind.SHIELD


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
	if phase == Phase.OUTPOSTS or phase == Phase.MINISTRY:
		_reinforce_t -= delta
		if _reinforce_t <= 0.0:
			_reinforce_t = randf_range(28.0, 40.0) / Game.difficulty
			_reinforce()
	if phase == Phase.MINISTRY and not _boss_intro and is_instance_valid(player) \
			and player.global_position.z < Level.GATE_POS.z - 4.0:
		_boss_intro = true
		_engage_boss()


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
	_spawn_squad(sp, randi_range(7, 10), [1.0, 0.35, 0.35], true)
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


func _on_outpost_captured(_o: Outpost) -> void:
	captured += 1
	if ended:
		return
	_set_objective()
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


func _open_ministry() -> void:
	phase = Phase.MINISTRY
	_set_objective()
	await get_tree().create_timer(2.0, false).timeout
	if ended:
		return
	Sfx.play("alarm", null, -4.0, 0.9, 0.0)
	Game.say("All outposts have fallen! The workers have seized the gate machinery!", Game.COL_GOLD)
	level.open_gate()
	Game.shake(0.5)
	# the Ministry's last defenders
	_spawn_squad(Vector3(-18, 0, -66), 10, [1.0, 0.2, 0.6], false)
	_spawn_squad(Vector3(18, 0, -66), 10, [1.0, 0.2, 0.6], false)
	_spawn_squad(Vector3(0, 0, -80), 12, [0.8, 0.4, 0.8], false)
	_spawn_squad(Vector3(-36, 0, -92), 8, [1.0, 0.5, 0.3], false)
	_spawn_squad(Vector3(36, 0, -92), 8, [1.0, 0.5, 0.3], false)
	_spawn_named(Enemy.Kind.OFFICER, Vector3(-14, 0, -76), "Major Kessel")
	_spawn_named(Enemy.Kind.OFFICER, Vector3(14, 0, -76), "Major Ruhn")
	boss = _spawn_named(Enemy.Kind.BOSS, Vector3(0, 0, -85), "Grand Marshal Vorn")
	boss.phase_changed.connect(_on_boss_phase)
	boss.died.connect(_on_boss_died)
	await get_tree().create_timer(2.5, false).timeout
	if ended:
		return
	Game.say("Vorn: \"So the rats crawl to my door. Come, then - I will end this myself.\"", Game.COL_BAD)


func _engage_boss() -> void:
	phase = Phase.BOSS
	_set_objective()
	if is_instance_valid(boss) and not boss.dead:
		boss.alert()
		Game.focus_changed.emit(boss)
	Sfx.play("battle_cry", null, -6.0, 0.85, 0.0)
	Game.say("Mara: \"Vorn! Your Directorate ends tonight!\"", Game.COL_GOOD)


func _on_boss_phase(e: Enemy, p: int) -> void:
	if ended:
		return
	if p == 1:
		Game.say("Vorn: \"Iron Guard! Crush her!\"", Game.COL_BAD)
		_spawn_squad(e.global_position + Vector3(-8, 0, -6), 8, [0.6, 0.2, 1.0], true)
		_spawn_squad(e.global_position + Vector3(8, 0, -6), 8, [0.6, 0.2, 1.0], true)
	else:
		Game.say("Vorn: \"ENOUGH! I am the ORDER of this city!\"", Game.COL_BAD)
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
	await get_tree().create_timer(1.6, true, false, true).timeout
	Engine.time_scale = 1.0
	for u in Game.units.duplicate():
		if u is Enemy:
			u.passive = 1
	Game.say("The Directorate's soldiers throw down their weapons and flee!", Game.COL_GOOD)
	if is_instance_valid(player) and not player.dead:
		player.celebrate()
	for u in Game.units:
		if u is Ally:
			u.cheer()
	level.topple_statue()
	level.liberate_banners()
	Sfx.play("victory", null, -2.0, 1.0, 0.0)
	Game.say("The statue of the Supreme Director falls. Kaldor is free!", Game.COL_GOOD)
	await get_tree().create_timer(3.0, false).timeout
	for u in Game.units.duplicate():
		if u is Enemy:
			u.vanish()
	await get_tree().create_timer(2.0, false).timeout
	hud.show_end(true)


func _on_player_died(_u: Unit) -> void:
	if ended:
		return
	ended = true
	phase = Phase.LOST
	_set_objective()
	Engine.time_scale = 0.35
	Game.say("Mara has fallen...", Game.COL_BAD)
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
