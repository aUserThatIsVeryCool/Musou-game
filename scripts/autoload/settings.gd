extends Node
## Player settings: audio volumes, mouse, graphics quality, window mode and
## gameplay options. Saved to user://settings.cfg and applied on start.

signal changed

const PATH := "user://settings.cfg"
const QUALITY_NAMES := ["Low", "Medium", "High"]
## Edge smoothing: Auto follows the quality (Low: Fast, Medium and High: Smooth).
const AA_NAMES := ["Auto", "Fast (FXAA)", "Sharp (SMAA)", "Smooth (SMAA + TAA)"]
const WEATHER_NAMES := ["Clear", "Rain", "Random"]
const HUD_NAMES := ["Full", "Minimal", "Hidden"]
const TOUCH_NAMES := ["Auto", "On", "Off"]
const CROWD_NAMES := ["Low", "Medium", "High"]
const GORE_NAMES := ["Off", "Blood", "Full"]
const FOG_NAMES := ["Off", "Light", "Full"]
const FINISHER_NAMES := ["All", "Bosses only", "Off"]
const COLORBLIND_NAMES := ["Off", "Red-green", "Blue-yellow"]
## The warning before unblockable blows, per colour-blind mode: red; amber for red-green colour blindness
## (protanopia, deuteranopia: red turns dull brown and sinks into the street); a pinkish red for blue-yellow
## (tritanopia), well apart from the orange of fire. In both modes a "!" sign joins the star (see
## Fx.danger_flash), so the shape tells it too, not the colour alone.
const DANGER_COLORS := [Color(1.0, 0.1, 0.06), Color(1.0, 0.78, 0.04), Color(1.0, 0.08, 0.42)]

var music_volume := 0.8      # 0..1
var sfx_volume := 0.9        # 0..1 (every sound but the music)
var voice_volume := 1.0      # 0..1 (voices, within the effects)
var mouse_sensitivity := 1.0 # multiplier, 0.2..3.0
var invert_y := false
var quality := 2             # 0 low, 1 medium, 2 high
## The game picks the quality itself, by trying what the device can do (PictureTest): the first time it is started and the first
## time each stage is loaded. Off as soon as the player picks one.
var quality_auto := true
## Where that has been tried ("menu", or the id of a stage) -> on what (PictureTest.device). The [tested] section.
var tested: Dictionary = {}
var slow_processor := false     # looked at before the first test, right at the start, while nothing else keeps it busy
var smooth_edges := 0        # see AA_NAMES
var fullscreen := false
var damage_numbers := true
var weather := 2             # 0 clear, 1 rain, 2 random (decided per battle)
var hud_mode := 0            # 0 full, 1 minimal, 2 hidden (cinematic)
var vibration := true
var touch_controls := 0      # 0 auto (on with a touchscreen), 1 always, 2 never
## How far around the hero soldiers are fully simulated and animated (beyond that they march and
## fight as a batched crowd, see Crowd): 0 low (26 m), 1 medium (34 m), 2 high (46 m).
var crowd_detail := 1
## Blood and gore (see Gore): 0 off (hits show sparks only), 1 blood, 2 full (blood, dismemberment and gibs).
var gore := 2
## Fog and smoke in the air (Atmosphere, High quality) and the smoke of fires and blasts: 0 off, 1 light (a hint
## of mist in the distance, the air round the hero stays clear), 2 full (mist and gun smoke fill the streets).
var fog := 1
## Films of the last blow (see Finisher): 0 bosses, officers, riders and vehicles, 1 the stages' bosses only, 2 none.
var finishers := 0
## The second fighter thinks for themselves (PartnerMind); off: they stay at the hero's side.
var partner_free := true
## Colour-blind mode (0 off, 1 red-green, 2 blue-yellow): the danger warning's colour and a "!" sign.
var colorblind := 0
## Remapped buttons (see Bindings): "action/slot" -> codes. Only what differs from the defaults.
var bindings: Dictionary = {}
var outfits: Dictionary = {}   # fighter -> chosen outfit (Outfits; 0 = their own), the [outfits] section
## How often each contextual prompt ("[E] Throw", "Hit its legs", "Dodge!") has been shown; each one is shown a
## few times at most, then never again. Saved in the [tips] section.
var tips: Dictionary = {}
var tips_persist := true      # the automated test leaves the saved counts alone

var _bus_music := -1
var _bus_sfx := -1
var _bus_voice := -1


## Registers a parameter that all shaders share, or sets it if the project's settings list it already ([shader_globals] in project.godot:
## without it there, Godot's Shader Baker could not translate the shaders that use it during the export).
func shared_parameter(n: StringName, type: RenderingServer.GlobalShaderParameterType, value: Variant) -> void:
	if ProjectSettings.has_setting("shader_globals/" + n):
		RenderingServer.global_shader_parameter_set(n, value)
	else:
		RenderingServer.global_shader_parameter_add(n, type, value)


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_setup_buses()
	if OS.has_feature("mobile"):      # phones and tablets start small; the settings offer more
		quality = 0
		crowd_detail = 0
	load_settings()
	if quality_auto and tested.is_empty() and DisplayServer.get_name() != "headless":
		slow_processor = PictureTest.slow_processor()
	apply()


## The mixer (see AudioBuses): Music and SFX under Master, Combat / Voice / World / UI and the reverbs under SFX.
func _setup_buses() -> void:
	AudioBuses.setup()
	_bus_music = AudioServer.get_bus_index("Music")
	_bus_sfx = AudioServer.get_bus_index("SFX")
	_bus_voice = AudioServer.get_bus_index("Voice")


func load_settings() -> void:
	var cf := ConfigFile.new()
	if cf.load(PATH) != OK:
		return
	music_volume = clampf(float(cf.get_value("audio", "music", music_volume)), 0.0, 1.0)
	sfx_volume = clampf(float(cf.get_value("audio", "sfx", sfx_volume)), 0.0, 1.0)
	voice_volume = clampf(float(cf.get_value("audio", "voice", voice_volume)), 0.0, 1.0)
	mouse_sensitivity = clampf(float(cf.get_value("input", "mouse_sensitivity", mouse_sensitivity)), 0.2, 3.0)
	invert_y = bool(cf.get_value("input", "invert_y", invert_y))
	# (somebody who has played an older version keeps the quality they had)
	quality_auto = bool(cf.get_value("video", "quality_auto", not cf.has_section_key("video", "quality")))
	quality = clampi(int(cf.get_value("video", "quality", quality)), 0, 2)
	smooth_edges = clampi(int(cf.get_value("video", "smooth_edges", smooth_edges)), 0, AA_NAMES.size() - 1)
	fullscreen = bool(cf.get_value("video", "fullscreen", fullscreen))
	damage_numbers = bool(cf.get_value("gameplay", "damage_numbers", damage_numbers))
	weather = clampi(int(cf.get_value("video", "weather", weather)), 0, 2)
	hud_mode = clampi(int(cf.get_value("gameplay", "hud_mode", hud_mode)), 0, 2)
	vibration = bool(cf.get_value("input", "vibration", vibration))
	touch_controls = clampi(int(cf.get_value("input", "touch_controls", touch_controls)), 0, 2)
	crowd_detail = clampi(int(cf.get_value("video", "crowd_detail", crowd_detail)), 0, 2)
	fog = clampi(int(cf.get_value("video", "fog", fog)), 0, 2)
	gore = clampi(int(cf.get_value("gameplay", "gore", gore)), 0, 2)
	finishers = clampi(int(cf.get_value("gameplay", "finishers", finishers)), 0, 2)
	partner_free = bool(cf.get_value("gameplay", "partner_free", partner_free))
	colorblind = clampi(int(cf.get_value("gameplay", "colorblind", colorblind)), 0, 2)
	bindings = {}
	for k in (cf.get_section_keys("bindings") if cf.has_section("bindings") else PackedStringArray()):
		bindings[k] = str(cf.get_value("bindings", k, ""))
	Bindings.apply_saved(bindings)
	for k in (cf.get_section_keys("tips") if cf.has_section("tips") else PackedStringArray()):
		tips[k] = int(cf.get_value("tips", k, 0))
	outfits = {}
	for k in (cf.get_section_keys("outfits") if cf.has_section("outfits") else PackedStringArray()):
		outfits[k] = int(cf.get_value("outfits", k, 0))
	tested = {}
	for k in (cf.get_section_keys("tested") if cf.has_section("tested") else PackedStringArray()):
		tested[k] = str(cf.get_value("tested", k, ""))
	Game.character = String(cf.get_value("gameplay", "character", Game.character))
	Game.second = String(cf.get_value("gameplay", "second", Game.second))
	Game.difficulty = Game.difficulty_near(float(cf.get_value("gameplay", "difficulty", Game.difficulty)))


func save_settings() -> void:
	var cf := ConfigFile.new()
	cf.set_value("audio", "music", music_volume)
	cf.set_value("audio", "sfx", sfx_volume)
	cf.set_value("audio", "voice", voice_volume)
	cf.set_value("input", "mouse_sensitivity", mouse_sensitivity)
	cf.set_value("input", "invert_y", invert_y)
	_write_picture(cf)
	cf.set_value("video", "smooth_edges", smooth_edges)
	cf.set_value("video", "fullscreen", fullscreen)
	cf.set_value("gameplay", "damage_numbers", damage_numbers)
	cf.set_value("video", "weather", weather)
	cf.set_value("gameplay", "hud_mode", hud_mode)
	cf.set_value("input", "vibration", vibration)
	cf.set_value("input", "touch_controls", touch_controls)
	cf.set_value("video", "fog", fog)
	cf.set_value("gameplay", "gore", gore)
	cf.set_value("gameplay", "finishers", finishers)
	cf.set_value("gameplay", "partner_free", partner_free)
	cf.set_value("gameplay", "colorblind", colorblind)
	for k in bindings:
		cf.set_value("bindings", k, bindings[k])
	for k in outfits:
		cf.set_value("outfits", k, int(outfits[k]))
	cf.set_value("gameplay", "character", Game.character)
	cf.set_value("gameplay", "second", Game.second)
	cf.set_value("gameplay", "difficulty", Game.difficulty)
	var keep := tips
	if not tips_persist:   # a test: keep the counts on disk as they are
		keep = {}
		var old := ConfigFile.new()
		if old.load(PATH) == OK and old.has_section("tips"):
			for k in old.get_section_keys("tips"):
				keep[k] = old.get_value("tips", k)
	for k in keep:
		cf.set_value("tips", k, keep[k])
	cf.save(PATH)


func _write_picture(cf: ConfigFile) -> void:
	cf.set_value("video", "quality", quality)
	cf.set_value("video", "quality_auto", quality_auto)
	cf.set_value("video", "crowd_detail", crowd_detail)
	for k in tested:
		cf.set_value("tested", k, tested[k])


## Writes down what a test of the picture has found, and nothing else (see tip_shown).
func save_picture() -> void:
	var cf := ConfigFile.new()
	cf.load(PATH)
	if cf.has_section("tested"):
		cf.erase_section("tested")
	_write_picture(cf)
	cf.save(PATH)


## Whether a prompt may still be shown (seen fewer than `limit` times).
func tip_due(id: String, limit: int) -> bool:
	return int(tips.get(id, 0)) < limit


## Counts a prompt as shown and writes just the [tips] section (the other settings in memory may be
## temporary, e.g. set by a test, and are not written here).
func tip_shown(id: String) -> void:
	tips[id] = int(tips.get(id, 0)) + 1
	if not tips_persist:
		return
	var cf := ConfigFile.new()
	cf.load(PATH)
	cf.set_value("tips", id, tips[id])
	cf.save(PATH)


## The colour of danger warnings (red flash, ground ring, danger arrows) in the chosen colour-blind mode.
func danger_color() -> Color:
	return DANGER_COLORS[clampi(colorblind, 0, DANGER_COLORS.size() - 1)]


## Whether danger warnings also show the "!" sign.
func danger_sign() -> bool:
	return colorblind > 0


## On-screen touch controls: always, never, or whenever the device has a touchscreen.
func touch_active() -> bool:
	return touch_controls == 1 or (touch_controls == 0 and DisplayServer.is_touchscreen_available())


func apply() -> void:
	_apply_audio()
	Game.mouse_sensitivity = mouse_sensitivity
	Game.invert_y = invert_y
	_apply_window()
	apply_graphics()
	changed.emit()


func _apply_audio() -> void:
	for pair in [[_bus_music, music_volume], [_bus_sfx, sfx_volume], [_bus_voice, voice_volume]]:
		var bus: int = pair[0]
		var v: float = pair[1]
		if bus < 0:
			continue
		AudioServer.set_bus_mute(bus, v <= 0.001)
		AudioServer.set_bus_volume_db(bus, linear_to_db(maxf(v, 0.001)))


func _apply_window() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var want := DisplayServer.WINDOW_MODE_FULLSCREEN if fullscreen else DisplayServer.WINDOW_MODE_WINDOWED
	if DisplayServer.window_get_mode() != want:
		DisplayServer.window_set_mode(want)


## Edge smoothing. FXAA is cheap but soft and leaves thin things crawling; SMAA keeps edges sharp; TAA
## blends over frames, so spears, lamp posts, wires and rain stop flickering (Forward+ only; phones have the first two).
func _apply_edges(vp: Viewport) -> void:
	vp.use_taa = false
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	if RenderingServer.get_current_rendering_method() == "gl_compatibility":
		return
	var mode := smooth_edges
	if mode == 0:
		mode = 1 if quality == 0 else 3
	match mode:
		1:
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
		2:
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_SMAA
		_:
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_SMAA
			vp.use_taa = RenderingServer.get_current_rendering_method() == "forward_plus"


## Applies the quality preset to the viewport and to every node in the
## "world_env" (WorldEnvironment) and "sun" (DirectionalLight3D) groups.
## How simple a model may get with the distance (Viewport.mesh_lod_threshold), per quality: by how many pixels it may be off, on a
## picture 720 lines high - with more lines by as many more, on Low and Medium: it looks just as large on the screen, and a fine
## display is no reason for a weak device to draw more. High keeps to the engine's one pixel.
const COARSE := [3.0, 2.0, 1.0]
## That is for the models with simple versions made for the purpose (tools/far.py). So many times finer the others are drawn, people,
## and the hero and the big names.
const THINGS := [2.0, 1.5, 1.0]
const FIGURES := [1.5, 1.5, 1.0]
const HEROES := [3.0, 2.0, 1.0]


func _apply_coarseness() -> void:
	var vp := get_tree().root
	var lines := mini(vp.size.x, vp.size.y) if quality < 2 else 720
	vp.mesh_lod_threshold = COARSE[quality] * maxf(lines / 720.0, 1.0)


func figure_detail(big_name: bool) -> float:
	return HEROES[quality] if big_name else FIGURES[quality]


## A prop just set down: how soon it gets simpler with the distance.
func thing_detail(prop: Node) -> void:
	for n in prop.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh != null and not mi.mesh.has_meta("far"):
			mi.lod_bias = THINGS[quality]
			mi.add_to_group("things")


func apply_graphics() -> void:
	var vp := get_tree().root
	_apply_coarseness()
	if not vp.size_changed.is_connected(_apply_coarseness):
		vp.size_changed.connect(_apply_coarseness)
	for u in Game.units:
		if is_instance_valid(u) and u is Unit:
			(u as Unit).apply_detail()
	for mi: MeshInstance3D in get_tree().get_nodes_in_group("things"):
		mi.lod_bias = THINGS[quality]
	match quality:
		0:
			vp.msaa_3d = Viewport.MSAA_DISABLED
			vp.scaling_3d_scale = 0.75
			RenderingServer.directional_shadow_atlas_set_size(2048, true)
		1:
			vp.msaa_3d = Viewport.MSAA_DISABLED
			vp.scaling_3d_scale = 1.0
			RenderingServer.directional_shadow_atlas_set_size(2048, true)
		_:
			vp.msaa_3d = Viewport.MSAA_2X
			vp.scaling_3d_scale = 1.0
			RenderingServer.directional_shadow_atlas_set_size(4096, true)
	_apply_edges(vp)
	for we in get_tree().get_nodes_in_group("world_env"):
		var env: Environment = (we as WorldEnvironment).environment
		if env == null:
			continue
		env.ssao_enabled = quality >= 2
		env.glow_enabled = quality >= 1
		# High: light bounces - fires, lamps and blasts softly light the walls and the ground near them
		env.ssil_enabled = quality >= 2
		env.ssil_radius = 4.0
		env.ssil_intensity = 1.1
		env.ssil_sharpness = 0.98
		env.ssil_normal_rejection = 1.0
	# volumetric fog (High only), how thick smoke is, and the wet streets' reflections (Medium and High)
	FxAssets.apply_smoke()
	for a in get_tree().get_nodes_in_group("atmosphere"):
		a.apply_quality()
	for w in get_tree().get_nodes_in_group("wet_streets"):
		w.apply_quality()
	# the ground's relief (parallax: High marches, Medium offsets, Low flat) and how much lies about on it
	GroundShading.apply_quality(quality)
	for d in get_tree().get_nodes_in_group("street_dressing"):
		d.apply_quality()
	for p in get_tree().get_nodes_in_group("plants"):
		p.apply_quality()
	for s in get_tree().get_nodes_in_group("sun"):
		var sun := s as DirectionalLight3D
		sun.shadow_enabled = true
		sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL if quality == 0 \
				else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
		sun.directional_shadow_max_distance = [45.0, 70.0, 90.0][quality]
		# the Compatibility renderer cuts off whatever stands further than this in front of a shadow map (the others
		# press it flat): there the shadows of houses across the street would end at a line on the ground
		if RenderingServer.get_current_rendering_method() == "gl_compatibility":
			sun.directional_shadow_pancake_size = 180.0
	for p in get_tree().get_nodes_in_group("quality_particles"):
		(p as CPUParticles3D).amount = maxi(8, int(p.get_meta("base_amount", p.amount) * [0.4, 0.7, 1.0][quality]))


## Makes a batch of `count` things whose shader gets numbers of its own for each (INSTANCE_CUSTOM). The Compatibility renderer multiplies
## the vertex colours of such a batch by a colour per thing, and that is black if there is none: there it gets white ones.
func batch(mm: MultiMesh, count: int) -> void:
	if mm.instance_count == 0:
		mm.use_custom_data = true
		mm.use_colors = RenderingServer.get_current_rendering_method() == "gl_compatibility"
	mm.instance_count = count
	if mm.use_colors:
		for i in count:
			mm.set_instance_color(i, Color.WHITE)
