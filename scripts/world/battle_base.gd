class_name BattleBase
extends Node3D
## The shell every stage shares: world, hero, camera, HUD, atmosphere (time of day, weather,
## fires, music), allies, reinforcements, spawning helpers, victory and defeat. A stage script
## (battle.gd = the Battle of Kaldor, stages/*.gd = the other stages) builds its map and runs
## its mission through the hooks below.

## Most Directorate soldiers alive at once (soft cap). Reinforcements, waves and the outposts' squads
## wait while this many are on the field, so a long fight never piles up more than the frame can take.
## Distant soldiers are simulated and drawn cheaply as a crowd (Crowd), which keeps 400-500 smooth.
const MAX_ALIVE_ENEMIES := 450
## Reinforcements appear at the stage's street entrances at least this far from the hero (off-screen)
## and march in along the streets.
const SPAWN_MIN_DIST := 75.0
const SPAWN_MAX_DIST := 240.0
## A marching column breaks into a charge this close to the hero.
const MARCH_ENGAGE_DIST := 50.0
## Marching soldiers step out a little faster than their patrol walk.
const MARCH_PACE := 1.45
## A stage's waiting squads (queue_squad) take the field once the hero comes this close.
const LAZY_SQUAD_DIST := 115.0

## Stage results shown on the results screen: [title, done] for every bonus objective.
var bonus: Array = []
var level: Level
var player: Player               # the fighter in the player's hands
var duo: Duo                     # the two of them, if the player has taken a second one along
var cam: CameraRig
var hud: Hud
var units_root: Node3D
var outposts: Array[Outpost] = []
var boss: Enemy
var captured := 0
var ended := false
var won := false
var phase := 0
var day: DayCycle
var weather: Weather
var fires: Fires
var atmosphere: Atmosphere
var audio: BattleAudio
var cine: Cinematics
var finisher: Finisher           # the last blow on bosses and officers
var civilians: Civilians
var _env: Environment
var _embers: CPUParticles3D
var _sun: DirectionalLight3D
var _reinforce_t := 40.0
# counterattacks on liberated outposts
var counter_repelled := 0
var outposts_lost := 0
var _counter_t := 80.0
var _counter: Dictionary = {}   # {outpost, officer}
# reinforcements on the march: [{units, path, i}]
var _columns: Array = []
var _column_tick := 0.0
var _wave_t := 100.0
var max_alive := 0              # most Directorate soldiers alive at once so far (for tests)
var enemy_cap := MAX_ALIVE_ENEMIES   # this stage's soft cap (a small map with narrow roads sets a lower one)
var _waiting: Array = []        # squads waiting for the hero to come near: [pos, n, mix]
var _waiting_t := 0.0
# comrades from the liberated camps who march out to fight the stage's boss (see _boss_aid_tick)
var boss_aid: Array = []
var _aid_groups := 0
var _aid_t := 0.0


func _ready() -> void:
	get_tree().paused = false
	Engine.time_scale = 1.0
	Game.reset()
	Game.battle = self
	Game.in_battle = true
	Sfx.warm()
	for n in will_need():
		Game.model_ready(n)      # on another core, while the stage is being built
	var si := Campaign.index_of(stage_key())
	if si >= 0:
		Campaign.current = si
	Campaign.joined.clear()
	Uniforms.wear(stage_key())
	Fx.clear()
	_environment()
	level = _make_level()
	level.name = "Level"
	add_child(level)
	Game.level = level
	level.build()
	if not Campaign.training:
		level.add_wanted_posters()
	Loader.pulse()
	day = DayCycle.new()
	day.name = "DayCycle"
	add_child(day)
	day.grade = _mood()
	var own_day := _day_keys()
	if not own_day.is_empty():
		day.keys = own_day
	day.setup(_env, _sun, level.lamp_lights)
	day.set_now(_start_time())
	weather = Weather.new()
	weather.name = "Weather"
	add_child(weather)
	weather.setup(level, day)
	atmosphere = Atmosphere.new()
	atmosphere.name = "Atmosphere"
	add_child(atmosphere)
	atmosphere.setup(_env, day, weather)
	level.area_liberated.connect(func(_c: Vector3): audio.breath())
	fires = Fires.new()
	fires.name = "Fires"
	add_child(fires)
	fires.setup(level, _fire_spots())
	audio = BattleAudio.new()
	audio.battle = self
	add_child(audio)
	cine = Cinematics.new()
	cine.battle = self
	add_child(cine)
	finisher = Finisher.new()
	finisher.battle = self
	add_child(finisher)
	units_root = Node3D.new()
	units_root.name = "Units"
	add_child(units_root)
	var muster := Muster.new()
	muster.name = "Muster"
	add_child(muster)

	player = Player.new()
	player.position = level.player_start
	player.rotation.y = _start_yaw()
	units_root.add_child(player)
	cam = CameraRig.new()
	cam.target = player
	add_child(cam)
	player.cam = cam
	player.died.connect(_on_player_died)
	if Fighters.exists(Game.second) and Game.second != player.char_id \
			and (Campaign.training or not Fighters.locked(Game.second)):
		duo = Duo.new()
		duo.name = "Duo"
		add_child(duo)
		duo.setup(self, Game.second)
		duo.pal().died.connect(_on_player_died)
	for i in _start_allies():
		var a := Ally.new()
		a.position = level.player_start + Vector3(randf_range(-6, 6), 0, randf_range(2, 7)).rotated(Vector3.UP,
				_start_yaw() - PI)
		a.rotation.y = _start_yaw()
		units_root.add_child(a)
	civilians = Civilians.new()
	civilians.name = "Civilians"
	add_child(civilians)
	civilians.setup(self)
	Loader.pulse()
	_setup_stage()
	Loader.pulse()
	for o in outposts:
		o.lost.connect(_on_outpost_lost)
	for p in level.barrel_spots:
		var br := Barrel.new()
		br.position = level.off_tower_ground(p)   # explosive barrels keep off a watchtower's ground too
		units_root.add_child(br)
	for p in _burning_spots():
		_burning(p)
	_setup_embers()

	hud = Hud.new()
	add_child(hud)
	hud.bind(self)
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	_ambience()
	for n in will_need():
		Game.break_in(n)
		Loader.pulse()
	if not outposts.is_empty():
		level.scene("flag_rebel")
	UiKit.tex("stamp_mask")
	Gore.warm()
	Dismember.ask_for("duelist")
	Loader.fetch(_later_files())
	_set_objective()
	Loader.stage_ready()   # the loading card holds the first frames, then dissolves into the intro
	if Game.skip_cutscenes:
		intro_done()
	else:
		cine.intro()


# --- hooks for the stages --------------------------------------------------------------------

## Campaign id of this stage (Campaign.STAGES).
func stage_key() -> String:
	return "kaldor"


## Text under VICTORY / DEFEAT on the results screen.
func end_text(victory: bool) -> String:
	return "The stage is won." if victory else "The uprising was crushed... but the red banner will rise again."

func _make_level() -> Level:
	return Level.new()


## Time of day at the start (see DayCycle: 0 dusk, 0.4 night, 1 sunrise).
func _start_time() -> float:
	return 0.0


## The stage's colour mood (DayCycle.grade). Kaldor: dusk to dawn, a light teal-and-amber split.
func _mood() -> Dictionary:
	return {"shadows": Color(0.96, 0.99, 1.04), "highlights": Color(1.04, 1.0, 0.95), "saturation": 1.0}


## The stage's own table of the day (rows like DayCycle.KEYS), if dusk, night and dawn won't do.
func _day_keys() -> Array:
	return []


func _start_yaw() -> float:
	return PI   # facing north (-Z)


func _start_allies() -> int:
	return 6


func _fire_spots() -> Array:
	return []


func _burning_spots() -> Array:
	return []


func _setup_stage() -> void:
	pass


## The stage's ambience and acoustics (Sfx.set_space). The Battle of Kaldor: open streets, a short slap
## off the facades, wind through the streets and the fighting elsewhere in the city.
func _ambience() -> void:
	Sfx.play_ambience("ambience_battle", -14.0)
	Sfx.set_space("street", "plaza", [{"rect": Rect2(-60, -110, 120, 54)}, {"rect": Rect2(-28, -6, 56, 34)}],
			{"city_night_loop": -22.0, "wind_city_loop": -20.0, "battle_distant_loop": -22.0})


## Called when the intro cut-scene is over (or skipped).
func intro_done() -> void:
	audio.set_mode("auto")


## Camera path, title and spoken lines of the intro flight (see Cinematics.intro).
func intro_data() -> Dictionary:
	var s := level.player_start
	return {"pts": [s + Vector3(30, 30, -60), s + Vector3(14, 16, -20), s + Vector3(6, 8, 8)],
		"looks": [s + Vector3(0, 2, -60), s + Vector3(0, 2, -30), s + Vector3(0, 1.5, -2)],
		"title": Campaign.stage().title, "subtitle": Campaign.stage().place, "lines": [], "duration": 12.0}


func _stage_tick(_delta: float) -> void:
	pass


func _update_day() -> void:
	pass


func reinforce_active() -> bool:
	return not ended and boss == null


## Mix of a reinforcement squad: weights for grunt, rifle, shield, flamer, riot, dog.
func reinforce_mix() -> Array:
	return [1.0, 0.35, 0.35, 0.15]


## Seconds between two reinforcement columns (before difficulty).
func reinforce_interval() -> Vector2:
	return Vector2(18.0, 26.0)


## Soldiers in one reinforcement column (before difficulty).
func reinforce_size() -> Vector2i:
	return Vector2i(10, 14)


## Seconds between two big waves (several columns at once, from different sides); 0 = none.
func wave_interval() -> float:
	return 110.0


## Columns in a big wave.
func wave_columns() -> int:
	return 3


## What a stage needs only later on: its boss, who speaks (besides Ilya and Dana, the officers and the two fighters) and what sounds.
const LATER := {
	"foundry": ["brask", ["worker"], []],
	"prison": ["marr", ["prisoner"], ["prison_interior_loop"]],
	"radio": ["kreutz", [], ["radio_hall_loop"]],
	"harbour": ["skarn", ["bram"], ["crane_loop"]],
	"dam": ["strahl", ["enna"], ["cable_car_loop", "trolley_loop"]],
	"kaldor": ["vorn", ["prisoner"], []],
}


## The model of this stage's boss ("" if there is none).
func boss_model() -> String:
	return String(Boss.INFO[LATER[stage_key()][0]].model) if LATER.has(stage_key()) and Boss.INFO.has(LATER[stage_key()][0]) else ""


## Models that will be needed in the middle of the battle: they are loaded and set up while the stage is being built.
func will_need() -> Array:
	var out := []
	if LATER.has(stage_key()):
		out = ["duelist", "horse", "mounted_police", boss_model()]
	for id in [Game.character, Game.second]:
		if Fighters.exists(id):
			out.append_array(FighterKit.make(id).brings())
	return out.filter(func(n): return n != "" and ResourceLoader.exists("res://assets/models/%s.glb" % n))


## Music, sounds and faces that come up later: fetched in the background.
func _later_files() -> Array:
	var l: Array = LATER.get(stage_key(), ["", [], []])
	var out := []
	for who in ["ilya", "dana", "officer", l[0], Game.character, Game.second] + l[1]:
		for f in [who, who + "_face"]:
			out.append("res://assets/portraits/%s.png" % f)
	return out + Sfx.rest(audio.tracks() + l[2])


## Who may still come on this stage: [kinds of enemies, models of others]. They are made ready in the background (Muster).
func who_may_come() -> Array:
	var kinds := {Enemy.Kind.GRUNT: 1, Enemy.Kind.RIFLE: 1, Enemy.Kind.SHIELD: 1, Enemy.Kind.OFFICER: 1}
	if not outposts.is_empty():
		kinds[Enemy.Kind.FLAMER] = 1
		kinds[Enemy.Kind.GRENADIER] = 1
	for mix in [reinforce_mix(), wave_mix()]:
		for i in mini(mix.size(), MIX.size()):
			if float(mix[i]) > 0.0 and Enemy.can_field(MIX[i]):
				kinds[MIX[i]] = 1
	return [kinds.keys(), ["militia_a", "militia_b"] if not outposts.is_empty() else []]


## Mix of a big wave: mostly fodder.
func wave_mix() -> Array:
	return [1.0, 0.18, 0.12, 0.04, 0.06, 0.05]


func _set_objective() -> void:
	pass


func radio_speaker() -> String:
	return "ilya"


## Lines for the HUD's event panel.
func event_lines() -> PackedStringArray:
	return PackedStringArray()


## [position, color] markers for the minimap.
func map_markers() -> Array:
	return []


## What the HUD shows: the stage's own event lines plus every outpost under attack.
func hud_event_lines() -> PackedStringArray:
	var out := event_lines()
	for o in outposts:
		if o.team == Game.TEAM_REBEL and (o.contested or o.control < 99.5):
			out.append("DEFEND %s  -  %s  %d %%" % [o.title.to_upper(),
					"being retaken" if o.contested else "holding", int(ceil(o.control))])
	if not _counter.is_empty() and is_instance_valid(_counter.officer) and not _counter.outpost.contested \
			and _counter.outpost.team == Game.TEAM_REBEL:
		out.append("%s marches on %s" % [_counter.officer.display_name, _counter.outpost.title])
	var marching := boss_aid.filter(func(a): return is_instance_valid(a) and not a.dead and is_instance_valid(boss) \
			and a.global_position.distance_to(boss.global_position) > 14.0).size()
	if marching > 0 and is_instance_valid(boss) and not boss.dead:
		out.append("%d %s on the way to %s" % [marching, "comrade" if marching == 1 else "comrades", boss.display_name])
	return out


func hud_map_markers() -> Array:
	var out := map_markers()
	if not _counter.is_empty() and is_instance_valid(_counter.officer):
		out.append([_counter.officer.global_position, Color(1.0, 0.3, 0.25)])
	return out


## Whether the Directorate may win back a liberated outpost now: only while the stage is
## still about taking them (phase 0), not once it has moved on to its finale.
func can_retake(_o: Outpost) -> bool:
	return not ended and phase == 0 and boss == null


## Officers who lead counterattacks.
func counter_officers() -> Array:
	return ["Captain Morrow", "Captain Viktor Hale", "Major Szabo", "Captain Ines Roth", "Major Teller"]


## Extra lines for the results screen: [[label, value text], ...]
func result_lines() -> Array:
	return []


## Grades the run for the results screen:
## {rank, score, time, ko, combo, grades: [[label, value text, grade]], bonus: [[title, done]]}
func results(victory: bool) -> Dictionary:
	var st: Dictionary = Campaign.stage()
	var par := float(st.get("par_time", 900.0))
	var t := Game.battle_time
	var g_time := _grade(-t, [-par * 0.75, -par, -par * 1.35])
	var kr := float(Game.ko_count) / maxf(1.0, float(st.get("ko_target", 400)))
	var g_ko := _grade(kr, [1.0, 0.75, 0.5])
	var dr := Game.damage_taken / maxf(1.0, player.max_hp if is_instance_valid(player) else 1400.0)
	# stages run 18 to 25 minutes against hundreds of soldiers: taking a beating worth one health bar is still S
	var g_dmg := _grade(-dr, [-1.0, -2.5, -5.0])
	var saved := 1.0 - float(Game.allies_lost) / maxf(1.0, float(Game.allies_total))
	var g_ally := _grade(saved, [0.75, 0.55, 0.35])
	var grades := [
		["Clear time", "%02d:%02d  (par %02d:%02d)" % [int(t) / 60, int(t) % 60, int(par) / 60, int(par) % 60], g_time],
		["KOs", "%d  /  %d" % [Game.ko_count, int(st.get("ko_target", 400))], g_ko],
		["Damage taken", "%d" % int(Game.damage_taken), g_dmg],
		["Comrades saved", "%d%%  (%d of %d)" % [int(round(saved * 100.0)), Game.allies_total - Game.allies_lost,
				Game.allies_total], g_ally],
	]
	var pts := 0.0
	for g in grades:
		pts += float(Campaign.RANK_POINTS[g[2]])
	pts /= grades.size()
	var done := 0
	for b in bonus:
		if b[1]:
			done += 1
	if not bonus.is_empty():
		pts += 0.6 * float(done) / bonus.size() - 0.15
	if Game.max_combo >= 150:
		pts += 0.15
	var rank := "S" if pts >= 3.5 else ("A" if pts >= 2.75 else ("B" if pts >= 2.0 else "C"))
	var score := Game.ko_count * 10 + Game.max_combo * 20 + done * 500 + int(maxf(0.0, par * 1.5 - t) * 5.0) \
			- int(Game.damage_taken * 0.2) + Game.allies_total * 20 - Game.allies_lost * 30
	if not victory:
		rank = ""
	return {"rank": rank, "score": maxi(0, score), "time": t, "ko": Game.ko_count, "combo": Game.max_combo,
		"grades": grades, "bonus": bonus, "extra": result_lines()}


## S / A / B / C from a value and three thresholds (higher is better).
static func _grade(v: float, th: Array) -> String:
	if v >= th[0]:
		return "S"
	if v >= th[1]:
		return "A"
	if v >= th[2]:
		return "B"
	return "C"


# --- shared helpers ------------------------------------------------------------------------------

## What the hero says as the battle begins (Fighters.lines).
func _first_words() -> void:
	for l in Fighters.lines(player.char_id, stage_key()):
		Game.talk(l[0], l[1])


## The hero's words to the stage's boss: their own if the two have met before, or `common`.
func _to_boss(common: String) -> void:
	for h in Game.heroes():               # (whichever of the two has met the boss before)
		var own := Fighters.lines(h.char_id, stage_key() + "_boss")
		if not own.is_empty():
			for l in own:
				Game.talk(h.char_id, l[1])
			return
	Game.talk("player", common)


func _radio(text: String) -> void:
	Game.talk(radio_speaker(), text, "radio")


func _environment() -> void:
	var env := Environment.new()
	_env = env
	var sky := Sky.new()
	sky.sky_material = StageSky.new()   # DayCycle puts the photographs in
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.6
	env.ambient_light_sky_contribution = DayCycle.SKY_SHARE
	env.tonemap_mode = Environment.TONE_MAPPER_AGX   # holds bright fires and skies without burning them flat
	env.tonemap_agx_contrast = 1.25
	env.tonemap_exposure = 1.05
	env.glow_enabled = true
	env.glow_intensity = 0.7
	env.glow_bloom = 0.08
	env.glow_hdr_threshold = 0.9
	env.fog_enabled = true
	env.fog_light_color = Color(0.42, 0.34, 0.36)
	env.fog_density = 0.0045
	env.fog_sky_affect = 0.0           # the sky has its own haze at the horizon (StageSky)
	env.fog_aerial_perspective = 0.5   # what is far away takes the colour of the sky behind it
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
	_sun.shadow_blur = 0.6   # crisper shadow edges
	add_child(_sun)
	Settings.apply_graphics.call_deferred()


func _burning(p: Vector3) -> void:
	var f := Fx.make_burning(Vector3(0.7, 0.2, 1.2), 1.1)
	f.position = p + Vector3(0, 1.4, 0)
	add_child(f)
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.5, 0.2)
	l.light_energy = 2.0
	l.omni_range = 9.0
	l.position = p + Vector3(0, 2.2, 0)
	add_child(l)
	l.add_to_group("glint")
	Sfx.loop3d(l, "fire_loop", -9.0, 24.0, 5.0)
	var t := l.create_tween().set_loops()
	t.tween_property(l, "light_energy", 1.4, randf_range(0.12, 0.2))
	t.tween_property(l, "light_energy", 2.3, randf_range(0.15, 0.25))


func _setup_embers() -> void:
	_embers = CPUParticles3D.new()
	_embers.amount = 70
	_embers.lifetime = 5.0
	_embers.preprocess = 5.0
	_embers.mesh = FxAssets.quad("glow", 0.07)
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


# --- spawning ---------------------------------------------------------------------------------------

## The kinds that the weights of a mix stand for.
const MIX := [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.SHIELD, Enemy.Kind.FLAMER, Enemy.Kind.RIOT, Enemy.Kind.DOG,
		Enemy.Kind.GRENADIER, Enemy.Kind.MOUNTED]


## mix: weights for grunt, rifle, shield[, flamer[, riot[, dog[, grenadier[, mounted]]]]].
func _mix_kind(mix: Array) -> int:
	var kinds := MIX
	var total := 0.0
	for i in mini(mix.size(), kinds.size()):
		total += float(mix[i])
	var r := randf() * total
	for i in mini(mix.size(), kinds.size()):
		r -= float(mix[i])
		if r < 0.0:
			return kinds[i] if Enemy.can_field(kinds[i]) else Enemy.Kind.GRUNT
	return Enemy.Kind.GRUNT


func _spawn_squad(center: Vector3, n: int, mix: Array, hunting: bool) -> Array:
	var out: Array = []
	n = int(round(n * clampf(Game.difficulty, 0.7, 1.4)))
	for i in n:
		var p := center + Vector3(randf_range(-4, 4), 0, randf_range(-4, 4))
		if not level.is_open(p):
			p = center
		var e := Enemy.create(_mix_kind(mix))
		e.position = p
		e.rotation.y = randf() * TAU
		e.patient = true
		units_root.add_child(e)
		if hunting:
			e.aggro = true
			e.leash = 160.0
		out.append(e)
	return out


## A squad that stands at `pos` from the moment the hero first comes within LAZY_SQUAD_DIST (and there
## is room for it under the soft cap): the whole city is manned, but only the part around the hero is
## on the field. Call wake_squads() after queueing the start positions to place the ones nearby at once.
func queue_squad(pos: Vector3, n: int, mix: Array) -> void:
	_waiting.append([pos, n, mix])


func wake_squads() -> void:
	if _waiting.is_empty() or not is_instance_valid(player) or ended:
		return
	var room := enemy_room()
	for w in _waiting.duplicate():
		if room <= 0:
			break
		if (w[0] as Vector3).distance_to(player.global_position) > LAZY_SQUAD_DIST:
			continue
		_waiting.erase(w)
		room -= _spawn_squad(w[0], mini(w[1], room), w[2], false).size()


func _spawn_named(k: int, pos: Vector3, title: String) -> Enemy:
	var e := Enemy.create(k)
	e.display_name = title
	e.story = true
	e.position = pos
	e.rotation.y = 0.0
	units_root.add_child(e)
	return e


func _spawn_boss(id: String, pos: Vector3) -> Boss:
	var b := Boss.new().setup_boss(id)
	b.position = pos
	b.rotation.y = 0.0
	units_root.add_child(b)
	Dismember.ask_for(b.model_name)
	boss = b
	b.phase_changed.connect(_on_boss_phase)
	b.died.connect(_on_boss_died)
	return b


## The hero fired a signal flare: a few comrades from the side streets come running.
func flare_called(pos: Vector3) -> void:
	if ended:
		return
	var from := pos
	for i in 10:
		var a := randf() * TAU
		var p := pos + Vector3(cos(a), 0, sin(a)) * randf_range(13.0, 18.0)
		if level.is_open(p):
			from = p
			break
	var n := _spawn_allies(from, 4).size()
	Game.add_morale(5.0, "Comrades answer the flare!" if n > 0 else "The flare lights up the night")
	if n > 0:
		Sfx.event("rebel_cheer", from + Vector3(0, 1.6, 0))


func _spawn_sniper(tower: Vector3) -> Enemy:
	var e := Enemy.create(Enemy.Kind.SNIPER)
	e.position = tower
	e.rotation.y = randf() * TAU
	units_root.add_child(e)
	e.perch(7.23)
	return e


func _spawn_allies(at: Vector3, n: int, models: Array = []) -> Array:
	var out: Array = []
	for i in n:
		if Game.count_team(Game.TEAM_REBEL) >= 34:
			break
		var a := Ally.new()
		if not models.is_empty():
			a.model_name = models[i % models.size()]
		a.position = at + Vector3(randf_range(-3, 3), 0, randf_range(-3, 3))
		a.patient = true
		units_root.add_child(a)
		out.append(a)
	return out


# --- frame update -----------------------------------------------------------------------------------

func _physics_process(delta: float) -> void:
	if ended:
		return
	if is_instance_valid(player) and _embers:
		_embers.global_position = player.global_position + Vector3(0, 2, 0)
	if Game.cinematic:
		return   # the mission clock stops during cut-scenes
	_update_day()
	if reinforce_active():
		_reinforce_t -= delta
		if _reinforce_t <= 0.0:
			var iv := reinforce_interval()
			_reinforce_t = randf_range(iv.x, iv.y) / Game.difficulty
			_reinforce()
		if wave_interval() > 0.0:
			_wave_t -= delta
			if _wave_t <= 0.0:
				_wave_t = wave_interval() * randf_range(0.85, 1.15) / Game.difficulty
				_send_wave()
	_column_tick -= delta
	if _column_tick <= 0.0:
		_column_tick = 0.4
		_march_columns()
	_waiting_t -= delta
	if _waiting_t <= 0.0:
		_waiting_t = 1.0
		wake_squads()
	_stage_tick(delta)
	_counter_tick(delta)
	_boss_aid_tick(delta)
	_astray_t -= delta
	if _astray_t <= 0.0:
		_astray_t = 0.5
		_look_for_the_lost(0.5)


# --- nobody who has to be beaten is out of reach ---------------------------------------------------

const ASTRAY := 3.0              # seconds somebody who has to be beaten may stand where nobody gets at him ...
const ASTRAY_NEAR := 45.0        # ... with the hero this near
var _astray := {}                # Enemy -> how long he has been standing there
var _astray_t := 0.0
var fetched := 0                 # (for tests)


## Whom the stage waits for: the boss, the commanders and the last few soldiers of an outpost. A stage adds whoever stands in the
## way of something else.
func wanted() -> Array:
	var out: Array = [boss]
	for o in outposts:
		out.append_array(o.wanted())
	return out


## A blow can send a man through a gap into a house or behind a wall, and there he would stand for good while everybody waits for
## him. Whoever is wanted and cannot be got at comes out by himself after a moment.
func _look_for_the_lost(dt: float) -> void:
	var still := {}
	for u in wanted():
		if not is_instance_valid(u) or not u is Enemy or u.dead or u.broken or u.puppet or u.crowd or u.ground_y > 1.0 \
				or u.state == Unit.State.AIR or player.flat_to(u.global_position).length() > ASTRAY_NEAR or in_reach(u):
			continue
		still[u] = float(_astray.get(u, 0.0)) + dt
		if still[u] >= ASTRAY:
			still.erase(u)
			_fetch(u)
	_astray = still


## Whether the hero can get at `u`: a way leads to him, and there is no wall between its end and him.
func in_reach(u: Unit) -> bool:
	var from := level._free_cell(level.world_to_cell(player.global_position))
	var c := level.world_to_cell(u.global_position)
	if not level._solid(c):
		return level.joined(from, c)
	var space := get_world_3d().direct_space_state
	for dx in [0, -1, 1]:
		for dy in [0, -1, 1]:
			var n := c + Vector2i(dx, dy)
			if level._solid(n):
				continue
			var q := PhysicsRayQueryParameters3D.create(level.cell_to_world(n) + Vector3(0, 1.1, 0), u.global_position + Vector3(0, 1.1, 0), 1)
			if space.intersect_ray(q).is_empty() and level.joined(from, n):
				return true
	return false


## Brings `u` to the nearest place the hero can get to.
func _fetch(u: Enemy) -> void:
	var from := level._free_cell(level.world_to_cell(player.global_position))
	var c := level.world_to_cell(u.global_position)
	var near: Array = []
	for dx in range(-9, 10):
		for dy in range(-9, 10):
			var n := c + Vector2i(dx, dy)
			if not level._solid(n):
				near.append(n)
	near.sort_custom(func(a: Vector2i, b: Vector2i): return (a - c).length_squared() < (b - c).length_squared())
	var goal := from
	var k := 0
	while k < near.size():
		if level.joined(from, near[k]):
			goal = near[k]
			break
		k += maxi(1, near.size() / 14)      # (a closed yard is full of places that will not do)
	var at := level.cell_to_world(goal)
	u.global_position = Vector3(at.x, u.ground_y, at.z)
	u.vy = 0.0
	u.knock = Vector3.ZERO
	u.stand_here()
	u.home = at
	fetched += 1
	Fx.dust(u.global_position, 0.8)


# --- counterattacks on liberated outposts ---------------------------------------------------------

func _counter_tick(delta: float) -> void:
	if outposts.is_empty():
		return
	if not _counter.is_empty():
		var o: Outpost = _counter.outpost
		var officer: Enemy = _counter.officer
		if o.team != Game.TEAM_REBEL:
			_counter = {}
		elif not is_instance_valid(officer) or officer.dead:
			_counter = {}
			_counter_t = randf_range(75.0, 100.0) / Game.difficulty
			counter_repelled += 1
			Game.add_morale(8.0, "The counterattack on %s has been repelled!" % o.title)
		return
	var held := outposts.any(func(o): return o.team == Game.TEAM_REBEL)
	if not held or not can_retake(null):
		return
	_counter_t -= delta
	if _counter_t <= 0.0:
		_start_counterattack()


## An officer and a squad march from the nearest street entrance to a liberated outpost far
## from the hero; once there they outnumber its guards and start taking it back.
func _start_counterattack() -> void:
	var options: Array = []
	for o in outposts:
		if o.team == Game.TEAM_REBEL and is_instance_valid(player) \
				and o.global_position.distance_to(player.global_position) > 35.0:
			options.append(o)
	if options.is_empty() or level.spawns.is_empty():
		_counter_t = 10.0
		return
	var o: Outpost = options.pick_random()
	# the street entrance nearest the outpost that the hero cannot see from where he stands
	var from: Vector3 = level.spawns[0]
	var best := INF
	for sp in level.spawns:
		var d: float = sp.distance_to(o.global_position)
		if sp.distance_to(player.global_position) < SPAWN_MIN_DIST * 0.8:
			d += 1000.0
		if d < best:
			best = d
			from = sp
	var names := counter_officers()
	var officer := _spawn_named(Enemy.Kind.OFFICER, from, names[(counter_repelled + outposts_lost) % names.size()])
	officer.home = o.global_position
	officer.story = false   # one of many
	officer.wakeful = true
	var squad := _spawn_squad(from + Vector3(0, 0, 3), 11, reinforce_mix(), false)
	for e in squad:
		e.home = o.global_position + Vector3(randf_range(-6, 6), 0, randf_range(-6, 6))
		e.wakeful = true
	_counter = {"outpost": o, "officer": officer}
	Sfx.play("alarm", null, -8.0, 1.0, 0.0)
	Game.say("The Directorate is counterattacking %s! Defend it!" % o.title, Game.COL_BAD)
	var sent := o.call_relief(3)
	if sent > 0:
		Game.say("%d comrades are running to help hold %s." % [sent, o.title], Game.COL_GOOD)
	_radio("%s is under attack - %s is leading them. Get back there!" % [o.title, officer.display_name])


## The Directorate has taken a liberated outpost back.
func _on_outpost_lost(o: Outpost) -> void:
	captured = maxi(0, captured - 1)
	outposts_lost += 1
	if not _counter.is_empty() and _counter.outpost == o:
		_counter = {}
	_counter_t = randf_range(80.0, 110.0) / Game.difficulty
	if ended:
		return
	_set_objective()
	Game.add_morale(-20.0, "%s has fallen back into Directorate hands!" % o.title)
	_radio("We've lost %s! Their flag is going back up - take it again!" % o.title)
	_outpost_lost(o)


## Stage hook: a liberated outpost was retaken.
func _outpost_lost(_o: Outpost) -> void:
	pass


## What there is to do on this stage for the second fighter on their own (PartnerMind): a list of {at, w (weight, about 55),
## span (how far round it they fight), about (what the HUD says), stand (it takes standing right there), apart (the hero sees
## to it if they are this near)}. Strongpoints and shooters they find by themselves.
func errands(_who: Player, _hero: Player) -> Array:
	return []


## " at the Rail Depot" for a place near a strongpoint, or "".
func near_what(at: Vector3) -> String:
	for o in outposts:
		if o.global_position.distance_to(at) < 26.0:
			return " at %s" % o.title
	return ""


## Room for more Directorate soldiers under the stage's soft cap (enemy_cap).
func enemy_room() -> int:
	var n := Game.count_team(Game.TEAM_REGIME)
	max_alive = maxi(max_alive, n)
	return enemy_cap - n


## A street entrance between min_d and max_d from the hero, preferring ones he has no clear view of.
## Returns Vector3.INF if there is none; `avoid` keeps away from entrances already used.
func far_spawn(min_d := SPAWN_MIN_DIST, max_d := SPAWN_MAX_DIST, avoid: Array = []) -> Vector3:
	if not is_instance_valid(player):
		return Vector3.INF
	var hidden: Array = []
	var seen: Array = []
	for s in level.spawns:
		var d: float = s.distance_to(player.global_position)
		if d < min_d or d > max_d or avoid.any(func(a): return a.distance_to(s) < 30.0):
			continue
		if level.line_clear(s, player.global_position):
			seen.append(s)
		else:
			hidden.append(s)
	if not hidden.is_empty():
		return hidden.pick_random()
	if not seen.is_empty():
		return seen.pick_random()
	return Vector3.INF


func _reinforce() -> void:
	if not is_instance_valid(player):
		return
	var room := enemy_room()
	if room < 6:
		_reinforce_t = minf(_reinforce_t, 5.0)   # the field is full: try again shortly
		return
	var sp := far_spawn()
	if sp == Vector3.INF:
		return
	var sz := reinforce_size()
	var n := mini(randi_range(sz.x, sz.y), room)
	march(sp, n, reinforce_mix(), player.global_position)
	Game.add_morale(-3.0)
	Game.say("Directorate reinforcements approaching from the %s!" % _direction(sp), Game.COL_BAD)


## A big wave: several columns at once from different sides, mostly fodder.
func _send_wave() -> void:
	if not is_instance_valid(player):
		return
	var room := enemy_room()
	if room < 20:
		_wave_t = 15.0
		return
	var used: Array = []
	var total := 0
	var sz := reinforce_size()
	for i in wave_columns():
		var sp := far_spawn(SPAWN_MIN_DIST, SPAWN_MAX_DIST, used)
		if sp == Vector3.INF:
			break
		used.append(sp)
		var n := mini(randi_range(sz.x + 2, sz.y + 4), room - total)
		if n < 4:
			break
		march(sp, n, wave_mix(), player.global_position)
		total += n
	if total == 0:
		return
	Sfx.play("whistle", null, -6.0, 0.9, 0.0)
	Game.add_morale(-5.0)
	var dirs := PackedStringArray()
	for sp in used:
		var d := _direction(sp)
		if not d in dirs:
			dirs.append(d)
	Game.say("A wave of Directorate troops is marching in from the %s!" % " and ".join(dirs), Game.COL_BAD)


func _direction(sp: Vector3) -> String:
	var to := sp - player.global_position
	if absf(to.z) > absf(to.x):
		return "north" if to.z < 0.0 else "south"
	return "west" if to.x < 0.0 else "east"


## A column of n soldiers forms up at a street entrance and marches along the streets towards `goal`;
## close to the hero (or once attacked) it breaks into a charge. Returns the soldiers.
func march(from: Vector3, n: int, mix: Array, goal: Vector3) -> Array:
	var path := level.find_path(from, goal)
	if path.is_empty():
		path = PackedVector3Array([goal])
	var head := path[0] - from
	head.y = 0.0
	var dir := head.normalized() if head.length() > 0.5 else Vector3(-from.x, 0, -from.z).normalized()
	var right := dir.cross(Vector3.UP)
	n = int(round(n * clampf(Game.difficulty, 0.7, 1.4)))
	var out: Array = []
	for k in n:
		var row := k / 3
		var p := from + dir * (8.0 - row * 1.9) + right * ((k % 3) - 1) * 1.7
		if not level.is_open(p):
			p = from + Vector3(randf_range(-2, 2), 0, randf_range(-2, 2))
			if not level.is_open(p):
				p = from
		var e := Enemy.create(_mix_kind(mix))
		e.position = p
		e.rotation.y = atan2(dir.x, dir.z)
		e.patient = true
		units_root.add_child(e)
		e.wakeful = true
		e.move_speed *= MARCH_PACE
		e.home = path[0]
		out.append(e)
	# many boots in step, from the middle of the column
	var boots := Node3D.new()
	units_root.add_child(boots)
	boots.position = from
	var tramp := Sfx.loop3d(boots, "march_loop", -40.0, 120.0, 20.0)   # it carries: you hear them come
	if tramp:
		tramp.create_tween().tween_property(tramp, "volume_db", 6.0, 1.5)
	_columns.append({"units": out, "path": path, "i": 0, "dir": dir, "boots": boots})
	return out


## The column is gone or runs: its tramp fades.
func _still_boots(c: Dictionary) -> void:
	var b: Node3D = c.get("boots")
	if b == null or not is_instance_valid(b):
		return
	c.boots = null
	var t := b.create_tween()
	for p in b.get_children():
		t.tween_property(p, "volume_db", -50.0, 0.8)
	t.tween_callback(b.queue_free)


## Moves the marching columns on: each soldier heads for the column's current waypoint (keeping his
## place in the ranks); the waypoint moves on once the column has reached it.
func _march_columns() -> void:
	if _columns.is_empty():
		return
	var pp := player.global_position if is_instance_valid(player) else Vector3.ZERO
	for c in _columns.duplicate():
		var alive: Array = c.units.filter(func(e): return is_instance_valid(e) and not e.dead)
		c.units = alive
		if alive.is_empty():
			_still_boots(c)
			_columns.erase(c)
			continue
		var mid := Vector3.ZERO
		var engaged := false
		for e in alive:
			mid += e.global_position
			if e.aggro or e.passive > 0:
				engaged = true
		mid /= alive.size()
		if is_instance_valid(c.boots):
			c.boots.position = mid
		var path: PackedVector3Array = c.path
		var i: int = c.i
		while i < path.size() and Vector2(mid.x - path[i].x, mid.z - path[i].z).length() < 7.0:
			i += 1
		c.i = i
		if engaged or i >= path.size() or mid.distance_to(pp) < MARCH_ENGAGE_DIST or ended:
			_release_column(c)
			_columns.erase(c)
			continue
		var wp: Vector3 = path[i]
		var to := wp - (path[i - 1] if i > 0 else mid)
		to.y = 0.0
		var dir: Vector3 = to.normalized() if to.length() > 0.5 else c.dir
		c.dir = dir
		var right := dir.cross(Vector3.UP)
		for k in alive.size():
			var e: Enemy = alive[k]
			var h := wp + right * ((k % 3) - 1) * 1.7 - dir * (k / 3) * 1.9
			e.home = h if level.is_open(h) else wp


## The column has arrived: its soldiers charge the hero (or keep fighting whoever they met).
func _release_column(c: Dictionary) -> void:
	_still_boots(c)
	var lead: Node3D = null
	for e in c.units:
		if is_instance_valid(e) and not e.dead:
			lead = e
			break
	if lead != null and not ended:
		Sfx.event("enemy_charge", lead.global_position + Vector3(0, 1.6, 0), 2.0)
	for e in c.units:
		if not is_instance_valid(e) or e.dead:
			continue
		e.move_speed /= MARCH_PACE
		e.wakeful = false
		if e.passive == 0 and not ended:
			e.aggro = true
			e.leash = 160.0


# --- comrades join the boss fight ------------------------------------------------------------------------

## Once the hero closes in on the stage's boss, fighters from the liberated camps leave their posts and
## march over to fight him at the hero's side - and while he stands, a few more come whenever the last
## group is nearly spent. The camps refill their empty posts once they are quiet (Outpost).
const BOSS_AID_FIRST := 5        # fighters in the first group
const BOSS_AID_MORE := 3         # fighters in each later group
const BOSS_AID_GROUPS := 4       # groups in all
const BOSS_AID_RANGE := 45.0     # the first group sets out once the hero is this close to the boss
const BOSS_AID_GAP := 25.0       # at least this many seconds between two groups
const BOSS_AID_PER_CAMP := 3     # most sentries one camp sends (its riflemen stay on the sandbags)
const BOSS_AID_CAP := 40         # rebels on the field, a little over the usual 34: these must come
const BOSS_AID_HP := 360.0       # their health (a common fighter has 220)


func _boss_aid_tick(delta: float) -> void:
	if _aid_groups >= BOSS_AID_GROUPS or not is_instance_valid(boss) or not (boss is Boss) or boss.dead:
		return
	_aid_t -= delta
	if _aid_t > 0.0:
		return
	_aid_t = 1.0
	if not boss_aid_ready() or not is_instance_valid(player) or player.dead:
		return
	boss_aid = boss_aid.filter(func(a): return is_instance_valid(a) and not a.dead)
	if _aid_groups == 0 and player.global_position.distance_to(boss.global_position) > BOSS_AID_RANGE:
		return
	if boss_aid.size() > 1:
		return   # the last group is still fighting
	if _send_boss_aid(BOSS_AID_FIRST if _aid_groups == 0 else BOSS_AID_MORE) > 0:
		_aid_t = BOSS_AID_GAP
		_aid_groups += 1
	else:
		_aid_t = 8.0   # nobody could be spared (the field is full): try again shortly


## Stage hook: whether comrades may join the boss fight yet (a duel waits until it turns into a brawl).
func boss_aid_ready() -> bool:
	return true


## Sends `n` comrades against the boss: sentries from the liberated camps nearest to him first, then
## new fighters from the nearest camp (else from the rebels' own camp at the start). Returns how many.
func _send_boss_aid(n: int) -> int:
	var camps: Array = outposts.filter(func(o): return o.team == Game.TEAM_REBEL)
	var bp := boss.global_position
	camps.sort_custom(func(a, b):
		return a.global_position.distance_to(bp) + (60.0 if a.contested else 0.0) \
				< b.global_position.distance_to(bp) + (60.0 if b.contested else 0.0))
	var sent: Array = []
	var from := ""
	for o in camps:
		if sent.size() >= n:
			break
		if o.contested:
			continue   # a camp under attack keeps its men
		var got: Array = o.send_to_boss(mini(BOSS_AID_PER_CAMP, n - sent.size()))
		if not got.is_empty() and from == "":
			from = o.title
		sent.append_array(got)
	if sent.size() < n:
		var at: Vector3 = camps[0].global_position if not camps.is_empty() else _aid_road(level.player_start)
		if from == "":
			from = camps[0].title if not camps.is_empty() else "the rebel camp"
		for i in n - sent.size():
			if Game.count_team(Game.TEAM_REBEL) >= BOSS_AID_CAP:
				break
			var p := at + Vector3(randf_range(-4, 4), 0, randf_range(-4, 4))
			var a := Ally.new()
			a.position = p if level.is_open(p) else at
			a.patient = true
			units_root.add_child(a)
			Game.allies_total -= 1   # not one of the hero's comrades for the results (see Ally.uncounted)
			sent.append(a)
	for a in sent:
		a.hunt = boss
		a.uncounted = true
		a.target = boss
		a.move_speed = maxf(a.move_speed, 5.8)
		# the camp sends its best: tougher than a common fighter, so they last in the brawl round him
		a.max_hp = BOSS_AID_HP
		a.hp = BOSS_AID_HP
		a.damage = maxf(a.damage, 20.0)
	boss_aid.append_array(sent)
	if not sent.is_empty():
		Game.say("%d fighters from %s march on %s!" % [sent.size(), from, boss.display_name], Game.COL_GOOD)
		Sfx.event("rebel_cheer", sent[0].global_position + Vector3(0, 1.6, 0))
	return sent.size()


## Where fighters from a far-off camp come into the boss fight: on the road from the camp to the
## boss, about BOSS_AID_ROAD metres out (they were already on their way), out of the hero's sight.
const BOSS_AID_ROAD := 55.0


func _aid_road(camp: Vector3) -> Vector3:
	var bp := boss.global_position
	if camp.distance_to(bp) <= BOSS_AID_ROAD * 1.3:
		return camp
	var path: PackedVector3Array = level.find_path(camp, bp)
	for i in range(path.size() - 1, -1, -1):
		var p := path[i]
		if p.distance_to(bp) >= BOSS_AID_ROAD and p.distance_to(player.global_position) >= 30.0 and level.is_open(p):
			return p
	return camp


# --- bosses, victory, defeat -----------------------------------------------------------------------------

## A boss reached a new phase (Boss handles its own tactics; the stage adds lines and troops).
func _on_boss_phase(_e: Enemy, _p: int) -> void:
	pass


func _on_boss_died(_u: Unit) -> void:
	stage_won("%s has fallen!" % boss.display_name if is_instance_valid(boss) else "Victory!")


## The stage is won: a moment of slow motion, the regime's soldiers flee, the rebels cheer, then the
## results screen.
func stage_won(headline: String, radio_line: String = "") -> void:
	if ended:
		return
	ended = true
	won = true
	_set_objective()
	var filmed := finisher.just_shown()   # the last blow was a film: the moment has been seen
	if not filmed:
		Engine.time_scale = 0.3
		Sfx.slow_motion(0.3, 1.6)
		Sfx.duck(-8.0, 1.2, 1.0)
	Game.say(headline, Game.COL_GOLD)
	Sfx.stop_music(2.0)
	hud.letterbox(true, 0.4)
	if is_instance_valid(cam) and not filmed:
		cam.punch(18.0, 2.5, 1.4)
		Game.rumble(0.8, 1.0, 0.8)
	await get_tree().create_timer(0.5 if filmed else 1.6, true, false, true).timeout
	Engine.time_scale = 1.0
	for u in Game.units.duplicate():
		if u is Enemy or u is ArmoredCar:
			u.passive = 1
	Game.say("The Directorate's soldiers throw down their weapons and flee!", Game.COL_GOOD)
	celebrate()
	for u in Game.units:
		if u is Ally:
			u.cheer()
	civilians.celebrate()
	# a moment of silence first: the wind and a bell over the city, then the fanfare
	audio.toll()
	await get_tree().create_timer(2.2, false).timeout
	Sfx.play("victory", null, -2.0, 1.0, 0.0)
	Sfx.play("crowd_cheer", null, -6.0, 1.0, 0.0)
	if radio_line != "":
		_radio(radio_line)
	await get_tree().create_timer(3.0, false).timeout
	for u in Game.units.duplicate():
		if u is Enemy or u is ArmoredCar:
			u.vanish()
	await get_tree().create_timer(2.5, false).timeout
	hud.letterbox(false, 0.3)
	hud.show_end(true)


## The heroes show that it is won.
func celebrate() -> void:
	for h in Game.heroes():
		if h.fallen:
			duo.rise()
		elif not h.dead:
			h.celebrate()


func _on_player_died(_u: Unit) -> void:
	if ended:
		return
	ended = true
	_set_objective()
	Engine.time_scale = 0.35
	Sfx.slow_motion(0.35, 1.2)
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
	Dismember.forget()
	Sfx.stop_ambience()
	Sfx.stop_loops(1.0)
	Sfx.clear_space()
