extends Node3D
## Title screen: a small 3D scene of the rebel camp at dusk behind the menu.

const STORY := """Kaldor, the fourteenth year of the Directorate.

The Supreme Director's statue watches over a city of curfews, informants and labor camps. Grand Marshal Vorn's Iron Guard rules the streets; dissent ends in the camps or on the gallows.

The uprising begins with a handful of people: Mara Kade - the Red Banner - a foundry worker whose brother vanished into Labor Camp 7; Tomas Varga - the Anvil - the blacksmith who forged the uprising's weapons in secret; Vesna Dray - the Wildcat - a railway saboteur the Iron Guard has hunted for years; Ivo Raszek - the Deserter - a lieutenant who would not fire on strikers; and August Brand - the Fire Chief - who was told to let the workers' quarter burn. Others are still on the wrong side of the barricades. Fight well enough, and they will come over.

Free the ironworks. Break open Blackwater Prison. Seize Radio Kaldor and call the city to rise. Then bring down Grand Marshal Vorn. One fighter. One city. A thousand soldiers of the regime."""

const CREDITS := """RED BANNER: UPRISING  -  a Musou-style action game made with Godot 4.8.
All 3D models, animations, textures and portraits were made procedurally for this game (tools/ folder).
The people start from the public-domain human base of the MakeHuman community (MPFB2) and "Face Units 01" by Mika Suominen (CC0).

MUSIC
"JRPG Epic Rock Battle Theme #1" by HydroGene (CC0)  -  "Ruined City Theme" by CleytonKauffman (CC0)
"Ashbringer (Epic Main Menu Theme)" by William Hector (CC-BY 4.0)  -  "The Enemy Marches" by peastman (CC-BY 3.0)
"Colossal Boss Battle Theme" by Matthew Pablo (CC-BY 3.0)  -  "Fantasy Orchestral Theme" by Joth (CC0)
"Victory Fanfare Short" by cynicmusic (CC0)  -  "Lose Game Short Music Clip" by Robin Lamb (CC0)
"Determined Pursuit" by Emma_MA (CC0)  -  "Midnight Creeping" composed by Jonathan Shaw, www.jshaw.co.uk (CC-BY 3.0)

SOUND (real recordings from opengameart.org, freesound.org, Wikimedia Commons and LibriVox)
"Battlecry" and "Breaking Bottle" by spookymodem  -  "11 male human pain/death sounds" by Michel Baradari  (CC-BY 3.0)
"Gunshot Sounds" by Tabasco / Vincent Sevedge  -  "Big Explosion" (Yo Frankie!) by the Blender Foundation  (CC-BY 3.0)
"Fire Loop" and "3 Background Crash Explosion Bang Sounds" by qubodup  -  "Golpe_hueso" by Eirikr  (CC-BY 3.0)
"Free Crowd Cheering Sounds" by Gregor Quendel  -  "splats" and "sandbag" by FreqMan  -  "Liquid splatter on floor" by JakLocke  (CC-BY 4.0)
"WWS Bonfire burning" and "WWS John Deere Tractor" by Work With Sounds / Werstas (CC BY 4.0)
"Plate Armor" hits, drops and rustles by sgossner  -  "Heavy Impacts" by RICHERlandTV  -  "Distant WW2 Gunfire Kent" by Cheeseheadburger  (CC-BY 4.0)
"Power up yells" and "Female battle cries/grunts" by AmeAngelofSin  -  "Male Yell Ha" by jorickhoofd  -  "HAH! 01" by sandyrb  (CC-BY 4.0)
"Sword Hitting Armor" and "Wooden Shield hitting Armor" by Goten151  -  "Trash Can Hit" by Ev-Dawg  -  "Sledgehammer" by SoundsnapFX  (CC-BY 3.0)
"Stab, Metal Knife in Lettuce" and "Horse Whinny, Close, A" by InspectorJ (www.jshaw.co.uk)  -  "Smashing head on wall" by pfranzen  -  "Melon Stab" by d.n.audio.uk  (CC-BY 4.0)
"Male Attack Grunt", "Male Attack Cry" and "Male Death Cry" by F.M.Audio  -  "Horse Whinny 1" by GoodListener  (CC-BY 4.0)
"Voice Pack: Universal Spurts" by Alba MacKenna  -  "Effort Grunts" and "Death Groans" by VoiceBosch / SoundBiter  -  "Henchman #1 Fight Vocalizations" by Beyer Creative  (CC-BY 4.0)
"Ropeswoosh", "Anchor Chain 2" and "Bullroarer Flyby" by Benboncan  -  "Metal chain hits wood" by Kamix0  -  "Metal chain - suddenly dropped" by 221098HariPotter  (CC-BY 4.0)
"Bolt Cycle Fast" by Bunny_Clark  -  "Rifle-223 cal" by knufds  -  "Rifle (army), cocking" by YleArkisto  -  "Tawny owl sound night" by leonseptavaux  (CC-BY 4.0)
"Cutting steel wire" by alexarje  -  "Wire explosions / vibrations" by mlteenie  -  "Pounding a metal stake with hammer" by CGEffex  -  "Breathing through C3 gas mask" by DamTheGreat  (CC-BY 4.0)
"Big Splash" by darcydunes  -  "Splashing a cup of soda" by pfranzen  -  "metal plate striking wall" by DC2014  -  "metal impact" sounds by jerry.berumen  (CC-BY 4.0)
"Steam water on hot plate" by KBarbie  -  "Incoming Ricochets 2" by rakurka  (CC-BY 3.0)
Loudspeaker voice: LibriVox reading of the Aeneid by Malone (public domain)
CC0 sounds by qubodup, Independent.nu, rubberduck, Still North Media, the Free Firearm Sound Library team, Jan Schupke, EmoPreben, thebardofblasphemy, wolfwoot, Joth,
untamedpixels, lentikula, artisticdude, Eldritch Grim, aquinn, Fantozzi, Kenney, StarNinjas, HaelDB, Kresiek The Furry, WuxiaScrub, Tsorthan Grove, Sheyvan, unfa, Seidolon,
Iamgiorgio, strongbot, magnuswaker, CleytonKauffman, BMacZero, kyles, SamsterBirdies, OwlishMedia, frosty ham, decadylan, TheLittleCrow, xkeril, dersinnsspace, PKCubed, v23,
FillMat, AuraVoice, Versilian Studios (VSCO 2 CE), Garuda1982, Sadiquecat, Vrymaa, Wigglesworth, MWsfx, Rudmer_Rotteveel, martian, MrFossy, ale-batec, slamaxu, craigsmith,
Evan Cruder, felix.blume, ShangusBurger, SpaceJoe, BenjaminNelan, bmacphail, brandondelehoy, courtneyeck, Daphne_in_Wonderland, Department64, EricsSoundschmiede,
eyesonlegs, florianreichelt, I.fekry, IENBA, iwanPlays, JesterWhoo, jmdh, kermite607, kingsrow, leonelmail, loganzsound, mincedbeats, MTJohnson, Nox_Sound, rsellick,
saturdaysoundguy, SoundDesignForYou, speedygonzo, sturmankin, thebondman, trijohnstone, FlaxGod, gmsmith1918, GreatNate98, greenlinker, lolamadeus, MaddieCooper,
minituffy, mrickey13, neilsher, NinjaSharkStudios, ProductionNow, sound_and_fury, Valerie-Vivegnis, Vinni_R, klangfabrik, Dredile, C-V, elonen,
Alex_hears_things, Stefan021, Tim_Verberne, bruno.auzet, CHallSmith, Laughingfish78, FocusBay, sit_walk, 15GPanskaBokstefflova_Nicola, 17nflores2, 7of9Designs,
AugustSandberg, Bandslam33, C_Sander, GryffDavid, Hano_van_Dalen, JackMenhorn, Profispiesser, Robo9418, Sonic-ranger, Volonda, Walking.With.Microphones, betchkal,
birdswkaren, breiti, j1987, jdr3productions, jedg, ldezem, mael46, oscaraudiogeek, pwausc1, tonalt, wolfdoctor and serøutōnin--deprivəd (Freesound / OGA).
Sounds were trimmed, filtered, layered, looped and normalized. Full list: assets/sfx/CREDITS.md
CC-BY licenses: creativecommons.org/licenses/by/3.0  and  /by/4.0

All characters, places and organizations are fictional."""

const DIFFS := [["Easy", 0.7], ["Normal", 1.0], ["Hard", 1.4]]
const STAT_NAMES := ["Speed", "Power", "Reach", "Toughness"]
const BEST_SHOWN := 4         # so many of the best results stand under a stage's briefing
# the fighter select: the chosen fighter runs forward to this spot, where a light waits, and the camera comes close
const FRONT := Vector3(4.6, 0.0, 2.6)
const CLOSE_YAW := 12.0       # degrees to the right of the street: their wanted poster stays in view
const CLOSE_DIST := 4.5
const CLOSE_FOV := 30.0
const RUN_UP := 5.6           # m/s
const COLUMN := 640.0
const PANEL_EDGE := 750.0     # right edge of the menu column; the fighter stands in the middle of the rest
## Where they stand by the fire (position, turned by so many degrees). Mara, Tomas, Vesna and Ivo have always been
## there; the others come walking up once their models are loaded, if they have been won over.
const HOMES := {
	"mara": [Vector3(3.0, 0, 0), 20.0], "tomas": [Vector3(4.9, 0, -1.3), -12.0],
	"vesna": [Vector3(1.2, 0, 0.3), 32.0], "ivo": [Vector3(6.6, 0, 0.9), -32.0],
	"august": [Vector3(3.95, 0, -2.6), 8.0], "halina": [Vector3(-0.35, 0, -0.9), 30.0],
	"nobody": [Vector3(8.7, 0, -1.7), -40.0], "radek": [Vector3(6.35, 0, -1.9), -20.0],
	"runa": [Vector3(1.9, 0, -1.75), 14.0],
}
const OLD_HANDS := ["mara", "tomas", "vesna", "ivo"]
const ENTRY := Vector3(12.5, 0.0, 3.4)     # where newcomers come from (outside the picture)
const NINE_AT := Vector3(0.66, 0.0, 0.12)  # Radek's dog sits at his left hand (as RadekKit.celebrate has it)
const TAP := 160      # ms: a card has to have been shown for so long before pressing it starts the battle

var cam: Camera3D
var _t := 0.0
var _menu: VBoxContainer
var _panel: Control
var _panel_text: Label
var _panel_buttons: HBoxContainer
var _diff_button: Button
var _diff_i := 1
var _col: VBoxContainer
var _select: Control
var _cards: Dictionary = {}    # fighter -> their FighterCard
var _sel_name: Label
var _sel_title: Label
var _sel_level: Label
var _sel_hint: Label
var _sel_outfit: Button
var _sel_desc: Label
var _sel_stats: Array = []
var _moves: MoveListPanel     # the move list while it is open
var _training_pick := false   # the fighter select leads to the training yard, not a stage
var _heroes: Dictionary = {}
var _homes: Dictionary = {}    # fighter -> their place by the fire (position, turn)
var _doing: Dictionary = {}    # fighter -> the animation they play
var _shown := ""               # the fighter whose sheet is shown
var _shown_at := 0             # since when (ms)
var _ready_press := false      # the card being pressed was already shown before
var _free := "mara"            # the last fighter looked at who can be played
var _coming: Array = []        # models being loaded in the background
var _nine: Node3D              # Radek's dog
var _nine_doing := ""
var _lit := 1.0                # 0..1: the light on the chosen one (somebody not won over yet stays in the dark)
var _close := 0.0              # 0..1: the camera at the chosen fighter
var _flare := 0.0              # 0..1: their light flares up as the stage starts
var _spot: SpotLight3D
var _back: SpotLight3D
var _blur: CameraAttributesPractical
var _settings_button: Button
var _news: NewsTag             # "NEW FIGHTER" beside the Campaign button
var _photos_button: Button
var _stages: Control
var _stage_buttons: Array = []
var _stage_info: Label
var _stage_head: Label
var _stage_i := 0
var _leaving := false
var _leave := 0.0      # 0..1: the camera pushing in on the chosen fighter as the stage starts
var _wanted: WantedPoster   # the wanted poster on the wall: shows the fighter in the spotlight


func _ready() -> void:
	get_tree().paused = false
	Engine.time_scale = 1.0
	Game.reset()
	Fx.clear()
	_diff_i = DIFFS.map(func(d): return d[1]).find(Game.difficulty)
	if _diff_i < 0:
		_diff_i = 1
	_scene()
	_ui()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	Sfx.play_music("music_menu", -8.0, 2.0)
	Campaign.training = false
	_stage_i = clampi(Campaign.current, 0, Campaign.unlocked - 1)
	if Campaign.open_select:
		Campaign.open_select = false
		_show_stages()
	for id in Fighters.ready_to_play():   # those who joined later come walking up to the fire
		_call_up(id)


func _model(n: String, pos: Vector3, rot: float, anim_name: String, speed := 1.0) -> Node3D:
	var m: Node3D = Game.model(n).instantiate()
	if m.find_child("Skeleton3D", true, false):
		CharShading.apply(m)
		FaceLife.add(m, n)
	else:
		SurfaceShading.apply(m, n)
		Plants.dress(m, n)
	add_child(m)
	m.position = pos
	m.rotation.y = deg_to_rad(rot)
	var ap := m.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.has_animation(anim_name):
		ap.get_animation(anim_name).loop_mode = Animation.LOOP_LINEAR
		ap.play(anim_name)
		ap.speed_scale = speed
		ap.seek(randf() * ap.current_animation_length, true)
	return m


func _scene() -> void:
	# night over the city: a deep blue sky with the last of the dusk low behind the houses, cool moonlight
	# from behind, the warm fire and the street lamp as the only strong lights (the red is in the banners)
	var env := Environment.new()
	var sky := Sky.new()
	var sm := StageSky.new()
	sm.put(0, "moon_clouds", 205.0)
	sm.light(Color(1, 1, 1) * 0.075, Color.BLACK, Color.BLACK, Color(0.012, 0.01, 0.012), Color(0.2, 0.075, 0.045), 0.62)
	sky.sky_material = sm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_sky_contribution = 0.5
	env.ambient_light_color = Color(0.42, 0.47, 0.68)
	env.ambient_light_energy = 0.42
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_agx_contrast = 1.25
	env.tonemap_exposure = 1.25
	env.glow_enabled = true
	env.glow_intensity = 0.75
	env.glow_bloom = 0.05
	env.glow_hdr_threshold = 0.9
	env.fog_enabled = true
	env.fog_light_color = Color(0.17, 0.16, 0.22)
	env.fog_density = 0.008
	env.fog_sky_affect = 0.0
	env.ssao_enabled = true
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.1
	env.adjustment_saturation = 1.02
	var we := WorldEnvironment.new()
	we.environment = env
	we.add_to_group("world_env")
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.add_to_group("sun")
	sun.light_color = Color(0.62, 0.7, 1.0)
	sun.light_energy = 0.42
	sun.light_specular = 0.3
	sun.rotation_degrees = Vector3(-32, 205, 0)
	sun.shadow_enabled = true
	add_child(sun)
	# volumetric fog on High quality: the fire, the lamp and the spotlight on a fighter throw light into the
	# mist (Atmosphere, with a fixed night)
	var atmo := Atmosphere.new()
	atmo.night = 0.62
	atmo.mist_scale = 0.8
	add_child(atmo)
	atmo.setup(env)

	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(120, 120)
	ground.mesh = pm
	GroundShading.clear_grime()
	ground.material_override = GroundShading.material("setts", Rect2(-60, -60, 120, 120), Color(0.9, 0.87, 0.85),
			{"dirt": 0.55, "dirt_tint": Color(0.7, 0.66, 0.63), "moss": 0.25})
	ground.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(ground)

	# Mara, Tomas and their comrades around the fire, the regime's city behind them
	for id in OLD_HANDS:
		_join(id, HOMES[id][0])
	_model("flag_rebel", Vector3(6.4, 0, -3.4), 0.0, "wave")
	_model("rebel_a", Vector3(0.6, 0, -2.0), 15.0, "idle", 0.9)
	_model("rebel_b", Vector3(7.8, 0, -3.2), -25.0, "cheer")
	_model("rebel_a", Vector3(-0.6, 0, -4.6), 20.0, "cheer", 0.85)
	_model("rebel_b", Vector3(7.6, 0, -0.2), -40.0, "idle", 1.1)
	_model("barricade", Vector3(-3.2, 0, 1.0), 55.0, "")
	_model("sandbags", Vector3(9.0, 0, 1.6), -60.0, "")
	_model("car_wreck", Vector3(-5.5, 0, -2.5), 70.0, "")
	_model("crate", Vector3(8.4, 0, -3.4), 25.0, "")
	_model("campfire", Vector3(2.4, 0, -3.6), 0.0, "")
	_model("bld_block_b", Vector3(-14, 0, -22), 0.0, "")
	_model("bld_block_a", Vector3(4, 0, -26), 0.0, "")
	_model("bld_house_b", Vector3(20, 0, -18), -30.0, "")
	_model("ministry", Vector3(0, 0, -70), 0.0, "")
	_model("watchtower", Vector3(-24, 0, -30), 0.0, "")
	_model("lamp", Vector3(8, 0, -6), 0.0, "")
	_model("wall", Vector3(12.6, 0, -8.6), -36.0, "")
	# the street behind the fighters: trees, a lorry with their supplies, a bicycle against the lamp
	_model("tree_yellow", Vector3(-1.6, 0, -12.5), 30.0, "")
	_model("tree_c", Vector3(9.8, 0, -13.5), 200.0, "")
	_model("tree_c", Vector3(-8.0, 0, -14.0), 80.0, "")
	_model("lorry_open", Vector3(5.4, 0, -11.0), 98.0, "")
	_model("bicycle", Vector3(7.5, 0, -6.2), 12.0, "")
	_model("coal_sacks", Vector3(10.6, 0, -6.0), 144.0, "")
	_model("bins", Vector3(-3.4, 0, -21.2), 0.0, "")
	_posters(Vector3(12.6, 0, -8.6), -36.0)
	var fire := OmniLight3D.new()
	fire.light_color = Color(1.0, 0.52, 0.22)
	fire.light_energy = 3.4
	fire.omni_range = 13.0
	fire.shadow_enabled = true
	fire.shadow_bias = 0.08
	fire.position = Vector3(2.4, 1.2, -3.6)
	fire.light_volumetric_fog_energy = Atmosphere.FIRE_FOG
	add_child(fire)
	var tw := fire.create_tween().set_loops()
	tw.tween_property(fire, "light_energy", 2.6, 0.15)
	tw.tween_property(fire, "light_energy", 3.8, 0.2)
	# the street lamp's light (the model only has the glowing glass)
	var lamp := OmniLight3D.new()
	lamp.light_color = Color(1.0, 0.76, 0.48)
	lamp.light_energy = 2.2
	lamp.omni_range = 11.0
	lamp.position = Vector3(8.0, 4.9, -5.1)
	lamp.light_volumetric_fog_energy = Atmosphere.LAMP_FOG
	add_child(lamp)
	# a warm rim from the fire side, so the fighters stand out from the night
	var rim := OmniLight3D.new()
	rim.light_color = Color(1.0, 0.45, 0.25)
	rim.light_energy = 1.1
	rim.omni_range = 8.0
	rim.position = Vector3(5, 3, 3)
	add_child(rim)
	_light_windows()
	# the lights of the fighter select, dark until it opens: a warm one from the front, the fire's from behind
	_spot = _light_on(FRONT + Vector3(-2.6, 3.3, 3.2), FRONT + Vector3(0, 0.95, 0), Color(1.0, 0.9, 0.76), 20.0)
	_spot.shadow_enabled = true
	_back = _light_on(FRONT + Vector3(2.4, 2.7, -2.4), FRONT + Vector3(0, 1.25, 0), Color(1.0, 0.5, 0.28), 24.0)
	_back.light_specular = 0.2
	# everybody's own soft light, as DayCycle gives it in the stages (dry: the last stage may have been a wet one)
	CharShading.set_sky(Color(0.05, 0.036, 0.034), 0.0)
	CharShading.set_fill(Color(0.075, 0.07, 0.075), 0.03)

	var embers := CPUParticles3D.new()
	embers.amount = 60
	embers.lifetime = 4.0
	embers.preprocess = 4.0
	embers.mesh = FxAssets.quad("glow", 0.06)
	embers.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	embers.emission_box_extents = Vector3(6, 0.5, 6)
	embers.position = Vector3(2.4, 0.5, -3)
	embers.direction = Vector3.UP
	embers.spread = 25.0
	embers.initial_velocity_min = 0.6
	embers.initial_velocity_max = 1.6
	embers.gravity = Vector3(0.3, 0.4, 0)
	embers.color = Color(1.0, 0.5, 0.2)
	add_child(embers)

	cam = Camera3D.new()
	cam.fov = 50.0
	_blur = CameraAttributesPractical.new()
	_blur.dof_blur_far_distance = CLOSE_DIST + 0.9
	_blur.dof_blur_far_transition = 3.5
	cam.attributes = _blur
	add_child(cam)
	cam.current = true
	_update_cam()


func _light_on(pos: Vector3, at: Vector3, col: Color, angle: float) -> SpotLight3D:
	var l := SpotLight3D.new()
	l.light_color = col
	l.light_energy = 0.0
	l.light_volumetric_fog_energy = 0.35
	l.spot_range = 9.0
	l.spot_angle = angle
	l.spot_attenuation = 0.7
	add_child(l)
	l.position = pos
	l.look_at(at, Vector3.UP)
	return l


## Posters on the old wall at the edge of the square: the Directorate's, one half torn away, and a wanted
## poster of the fighter in the spotlight (WantedPoster; the reward grows with their level).
func _posters(at: Vector3, rot: float) -> void:
	var b := Basis(Vector3.UP, deg_to_rad(rot))
	var front := b * Vector3(0, 0, 0.47)   # just off the panel face (the pilasters stand out to 0.56)
	var right := b * Vector3(1, 0, 0)
	# one poster per wall panel (the pilasters are 2 m apart, 1.58 m clear between them), above the
	# heads of the people in the square, so the wanted poster can be read
	var list := [["poster_1", -2.0, 3.35, 0.0], ["wanted", 0.0, 3.25, 0.0], ["poster_3", 2.0, 3.4, 0.05]]
	for e in list:
		var s := Sprite3D.new()
		if e[0] == "wanted":
			s.texture = WantedPoster.texture_for(self, false)
			s.pixel_size = 0.0039
			_wanted_level()
		else:
			s.texture = load("res://assets/textures/%s.png" % e[0])
			s.pixel_size = 0.00185
		s.shaded = true
		s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
		s.position = at + front + right * float(e[1]) + Vector3(0, float(e[2]), 0)
		s.rotation = Vector3(0, deg_to_rad(rot), float(e[3]))
		add_child(s)


func _wanted_level() -> void:
	if _wanted == null:
		_wanted = WantedPoster.current
	if is_instance_valid(_wanted):
		_wanted.set_fighter(Game.character if Fighters.exists(Game.character) else "mara")
		_wanted.set_reward(WantedPoster.BASE_REWARD + 1000 * Campaign.fighter_level(_wanted.fighter))


## A few lit windows in the houses round the square: people are still awake.
func _light_windows() -> void:
	var m: Material
	if Settings.quality > 0 and SurfaceShading.ready():
		m = SurfaceShading.lit_material(0.8)
	else:
		var flat := StandardMaterial3D.new()
		flat.albedo_color = Color(1.0, 0.74, 0.42)
		flat.emission_enabled = true
		flat.emission = Color(1.0, 0.7, 0.38)
		flat.emission_energy_multiplier = 1.2
		m = flat
	for c in get_children():
		if c is Node3D and (c.scene_file_path.contains("bld_house") or c.scene_file_path.contains("bld_block_b")):
			var w := (c as Node3D).find_child("win_a", true, false) as MeshInstance3D
			if w:
				w.material_override = m


func _update_cam() -> void:
	var a := -0.2 + sin(_t * 0.12) * 0.18
	var pos := Vector3(2.0 + sin(a) * 7.8, 1.45, cos(a) * 7.8 + 0.5)
	var look := Vector3(1.6, 2.0, -1.2)
	cam.fov = 50.0
	if _close > 0.0:
		# the fighter select: head to foot, in the middle of the space beside the menu
		var c := smoothstep(0.0, 1.0, _close)
		var yaw := deg_to_rad(CLOSE_YAW)
		var ahead := Vector3(sin(yaw), 0.0, -cos(yaw))
		var right := Vector3(cos(yaw), 0.0, sin(yaw))
		var view := get_viewport().get_visible_rect().size
		var half := CLOSE_DIST * tan(deg_to_rad(CLOSE_FOV * 0.5)) * view.x / maxf(view.y, 1.0)
		var eye := FRONT - ahead * CLOSE_DIST - right * (half * PANEL_EDGE / maxf(view.x, 1.0) + sin(_t * 0.3) * 0.05)
		pos = pos.lerp(eye + Vector3(0, 1.3, 0), c)
		look = look.lerp(eye + ahead * CLOSE_DIST + Vector3(0, 1.02, 0), c)
		cam.fov = lerpf(50.0, CLOSE_FOV, c)
	if _leave > 0.0 and _heroes.has(Game.character):
		# leaving for a stage: the camera pushes in on the chosen fighter, to head and shoulders
		var hero: Node3D = _heroes[Game.character]
		var fwd := Vector3(sin(hero.rotation.y), 0.0, cos(hero.rotation.y))
		var k := _leave * _leave * (3.0 - 2.0 * _leave)
		pos = pos.lerp(hero.position + fwd * 2.3 + Vector3(0.3, 1.62, 0.0), k)
		look = look.lerp(hero.position + Vector3(0.0, 1.45, 0.0), k)
	cam.position = pos
	cam.look_at(look, Vector3.UP)


func _process(delta: float) -> void:
	_t += delta
	_close = move_toward(_close, 1.0 if _select.visible else 0.0, delta / 0.9)
	var c := smoothstep(0.0, 1.0, _close)
	_lit = move_toward(_lit, 0.06 if _kept_away(_shown) else 1.0, delta * 2.5)
	_spot.light_energy = c * (5.0 + 3.5 * _flare) * _lit
	_back.light_energy = c * lerpf(9.0, 6.0, _lit)
	_fetch()
	_blur.dof_blur_far_enabled = c > 0.02 and Settings.quality >= 1
	_blur.dof_blur_amount = 0.07 * c
	for id in _heroes:
		_move_hero(id, delta)
	_move_nine(delta)
	_update_cam()


## Whoever is looked at in the fighter select but has not been won over (and this is not for the training yard).
func _kept_away(id: String) -> bool:
	return id != "" and not _training_pick and Fighters.locked(id)


# --- the fighters by the fire --------------------------------------------------------------------------

## Puts a fighter into the scene; whoever does not start by the fire walks there.
func _join(id: String, at: Vector3) -> void:
	var h := _model(String(Player.CHARS[id].model), at, float(HOMES[id][1]), "idle")
	_heroes[id] = h
	_homes[id] = [HOMES[id][0], h.rotation.y]
	_doing[id] = "idle"
	Outfits.apply(h, id, Outfits.chosen(id))
	if id == "radek":
		_nine = _model("nine", at + Vector3(0.8, 0, -0.6), 0.0, "idle")
		_nine_doing = "idle"


func _model_path(n: String) -> String:
	return "res://assets/models/%s.glb" % n


## Asks for a fighter's model in the background (nothing happens if they are here or on their way).
func _call_up(id: String) -> void:
	if _heroes.has(id) or _coming.has(id):
		return
	_coming.append(id)
	ResourceLoader.load_threaded_request(_model_path(String(Player.CHARS[id].model)))
	if id == "radek":
		ResourceLoader.load_threaded_request(_model_path("nine"))


## Those whose models are loaded by now come in from the side, one per frame.
func _fetch() -> void:
	for id in _coming:
		var names := [String(Player.CHARS[id].model)] + (["nine"] if id == "radek" else [])
		if names.any(func(n): return ResourceLoader.load_threaded_get_status(_model_path(n)) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
			continue
		for n in names:
			if ResourceLoader.load_threaded_get_status(_model_path(n)) == ResourceLoader.THREAD_LOAD_LOADED:
				ResourceLoader.load_threaded_get(_model_path(n))   # Game.model finds it in the cache now
		_coming.erase(id)
		# the chosen one comes straight into the light; the others walk to their place by the fire
		_join(id, FRONT + Vector3(3.4, 0, 0.4) if id == _shown else ENTRY)
		return


## The chosen fighter runs forward into the light, faces the camera and raises their weapon once; the others go
## back to their places by the fire.
func _move_hero(id: String, delta: float) -> void:
	var h: Node3D = _heroes[id]
	var chosen := _select.visible and id == _shown
	var to: Vector3 = (FRONT if chosen else _homes[id][0] as Vector3) - h.position
	var left := to.length()
	if left > 0.02:
		h.position += to * minf(1.0, RUN_UP * delta / left)
		if left > 0.35:
			h.rotation.y = lerp_angle(h.rotation.y, atan2(to.x, to.z), 1.0 - exp(-14.0 * delta))
			var run: Dictionary = AssetMeta.ANIMS[Player.CHARS[id].model].run
			_hero_anim(id, "run", 0.12, RUN_UP / float(run.ground_speed))   # the feet do not slide
			return
	var turn: float = atan2(cam.position.x - FRONT.x, cam.position.z - FRONT.z) + float(Fighters.STANCE[id]) if chosen else _homes[id][1]
	h.rotation.y = lerp_angle(h.rotation.y, turn, 1.0 - exp(-9.0 * delta))
	if _doing[id] == "run":
		_hero_anim(id, "victory" if chosen else "idle")
	elif _doing[id] == "victory":
		var ap := h.find_child("AnimationPlayer", true, false) as AnimationPlayer
		if ap == null or ap.current_animation_position > ap.current_animation_length - 0.3 or not chosen:
			_hero_anim(id, "pose" if chosen and ap and ap.has_animation("pose") else "idle", 0.45)
	elif _doing[id] == "pose" and not chosen:
		_hero_anim(id, "idle", 0.35)


## Nine runs with Radek and sits down at his left hand.
func _move_nine(delta: float) -> void:
	if _nine == null:
		return
	var h: Node3D = _heroes["radek"]
	var seat := h.global_transform * NINE_AT
	var to := seat - _nine.position
	to.y = 0.0
	var left := to.length()
	if left > 0.06:
		var v := minf(RUN_UP * 1.15, maxf(1.6, left * 5.0))
		_nine.position += to * minf(1.0, v * delta / left)
		if left > 0.3:
			_nine.rotation.y = lerp_angle(_nine.rotation.y, atan2(to.x, to.z), 1.0 - exp(-12.0 * delta))
			_nine_anim("run", 0.14, clampf(v / 7.2, 0.6, 1.3))
			return
	_nine.rotation.y = lerp_angle(_nine.rotation.y, h.rotation.y, 1.0 - exp(-7.0 * delta))
	if _doing["radek"] != "run":
		_nine_anim("sit", 0.35)


func _nine_anim(an: String, blend: float, speed := 1.0) -> void:
	if _nine_doing == an:
		return
	_nine_doing = an
	var ap := _nine.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.has_animation(an):
		ap.get_animation(an).loop_mode = Animation.LOOP_LINEAR
		ap.play(an, blend, speed)


# --- UI ----------------------------------------------------------------------------------------------

func _ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	layer.add_child(root)
	var shade := TextureRect.new()
	var grad := Gradient.new()
	grad.offsets = PackedFloat32Array([0.0, 0.55, 1.0])
	grad.colors = PackedColorArray([Color(0, 0, 0, 0.85), Color(0, 0, 0, 0.35), Color(0, 0, 0, 0.0)])
	var gt := GradientTexture2D.new()
	gt.gradient = grad
	gt.fill_from = Vector2(0, 0)
	gt.fill_to = Vector2(1, 0)
	shade.texture = gt
	shade.set_anchors_preset(Control.PRESET_LEFT_WIDE)
	shade.offset_right = 900.0
	shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(shade)

	# the title block, top left: the emblem beside the poster-style title, the tagline under both
	var col := VBoxContainer.new()
	_col = col
	col.position = Vector2(84, 56)
	col.add_theme_constant_override("separation", 8)
	root.add_child(col)
	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 18)
	col.add_child(head)
	var emblem := TextureRect.new()
	emblem.texture = load("res://assets/textures/icon_rebel.png")
	emblem.custom_minimum_size = Vector2(118, 118)
	emblem.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	emblem.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
	emblem.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	head.add_child(emblem)
	var titles := VBoxContainer.new()
	titles.add_theme_constant_override("separation", 6)
	head.add_child(titles)
	# the title as a poster: cream letters knocked out of a red block, the subtitle on a paper strip
	var title_block := PaperPanel.create(PaperPanel.Look.RED, Vector4(30, 0, 48, 4), 3)
	title_block.slant = 22.0
	title_block.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	title_block.add_child(UiKit.label("RED BANNER", 88, UiKit.CREAM, 0, UiKit.display_font()))
	titles.add_child(title_block)
	var sub_strip := PaperPanel.create(PaperPanel.Look.PAPER, Vector4(22, 2, 26, 4), 4)
	sub_strip.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	sub_strip.add_child(UiKit.label("U P R I S I N G", 32, UiKit.INK, 0, UiKit.display_font()))
	titles.add_child(sub_strip)
	var tag := UiKit.label("One fighter. One city. A thousand soldiers of the Directorate.", 20, UiKit.CREAM, 4,
			UiKit.italic_font())
	col.add_child(tag)
	var spacer := Control.new()
	spacer.custom_minimum_size = Vector2(0, 22)
	col.add_child(spacer)
	_menu = VBoxContainer.new()
	_menu.add_theme_constant_override("separation", 8)
	col.add_child(_menu)
	var start := Hud.make_button("Campaign", func():
		_training_pick = false
		_show_stages())
	_menu.add_child(start)
	_news = NewsTag.new()
	start.add_child(_news)
	_menu.add_child(Hud.make_button("Training Yard", func():
		_training_pick = true
		_show_select()))
	_menu.add_child(Hud.make_button("The Story", _show_story))
	_diff_button = Hud.make_button("", _cycle_difficulty)
	_menu.add_child(_diff_button)
	_update_diff()
	_settings_button = Hud.make_button("Settings", _open_settings)
	_menu.add_child(_settings_button)
	_menu.add_child(Hud.make_button("Controls", func(): _show_panel("CONTROLS", Hud.controls_text(), false)))
	_photos_button = Hud.make_button("", _open_photos)
	_menu.add_child(_photos_button)
	_update_photos_button()
	_menu.add_child(Hud.make_button("Credits", func(): _show_panel("CREDITS", CREDITS, false)))
	_menu.add_child(Hud.make_button("Quit", Loader.leave))
	for b in _menu.get_children():
		(b as Button).custom_minimum_size = Vector2(380, 47)
	start.grab_focus()
	_update_news()

	var ver := Hud.make_label("Godot 4.8  -  fictional setting", 13, Color(1, 1, 1, 0.5), 3)
	ver.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	ver.position = Vector2(-260, -30)
	root.add_child(ver)

	# overlay panel for story / controls / credits
	_panel = ColorRect.new()
	(_panel as ColorRect).color = Color(UiKit.INK, 0.9)
	_panel.set_anchors_preset(Control.PRESET_FULL_RECT)
	_panel.visible = false
	root.add_child(_panel)
	var pv := VBoxContainer.new()
	pv.set_anchors_preset(Control.PRESET_CENTER)
	pv.grow_horizontal = Control.GROW_DIRECTION_BOTH   # stays in the middle however long the text is
	pv.grow_vertical = Control.GROW_DIRECTION_BOTH
	pv.custom_minimum_size = Vector2(960, 660)
	pv.alignment = BoxContainer.ALIGNMENT_CENTER
	pv.add_theme_constant_override("separation", 18)
	_panel.add_child(pv)
	var ph := Hud.make_label("", 48, UiKit.RED_BRIGHT, 5)
	ph.label_settings.font = Hud.heading_font()
	ph.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ph.name = "Heading"
	pv.add_child(ph)
	_panel_text = Hud.make_label("", 19, Color(0.95, 0.9, 0.85), 4)
	_panel_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_panel_text.custom_minimum_size = Vector2(960, 0)
	_panel_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	pv.add_child(_panel_text)
	_panel_buttons = HBoxContainer.new()
	_panel_buttons.alignment = BoxContainer.ALIGNMENT_CENTER
	_panel_buttons.add_theme_constant_override("separation", 20)
	pv.add_child(_panel_buttons)
	_build_select(root)
	_build_stages(root)


# --- fighter select ------------------------------------------------------------------------------------

func _build_select(root: Control) -> void:
	_select = Control.new()
	_select.set_anchors_preset(Control.PRESET_FULL_RECT)
	_select.visible = false
	root.add_child(_select)
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_CENTER_LEFT)
	v.position = Vector2(76, -478)
	v.custom_minimum_size = Vector2(COLUMN, 0)
	v.add_theme_constant_override("separation", 9)
	_select.add_child(v)
	var h := Hud.make_label("CHOOSE YOUR FIGHTER", 50, UiKit.RED_BRIGHT, 5)
	h.label_settings.font = Hud.heading_font()
	v.add_child(h)
	# their cards, three in a row
	var cards := GridContainer.new()
	cards.columns = 3
	cards.add_theme_constant_override("h_separation", 8)
	cards.add_theme_constant_override("v_separation", 6)
	v.add_child(cards)
	for id in Fighters.ORDER:
		var c := FighterCard.create(id)
		c.focus_entered.connect(_pick.bind(id))
		c.button_down.connect(func(): _ready_press = _shown == id and Time.get_ticks_msec() - _shown_at > TAP)
		c.pressed.connect(func():
			if _ready_press:   # on a touch screen the first tap only shows them
				_try_start())
		cards.add_child(c)
		_cards[id] = c
	# the one in the light
	var row1 := HBoxContainer.new()
	row1.add_theme_constant_override("separation", 14)
	v.add_child(row1)
	_sel_name = UiKit.label("", 40, UiKit.CREAM, 5, UiKit.display_font())
	row1.add_child(_sel_name)
	_sel_title = UiKit.label("", 24, UiKit.GOLD, 4, UiKit.italic_font())
	_sel_title.size_flags_vertical = Control.SIZE_SHRINK_END
	row1.add_child(_sel_title)
	_sel_level = Hud.make_label("", 18, Hud.C_GOLD, 4)
	_sel_level.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_sel_level.custom_minimum_size = Vector2(COLUMN, 76)
	v.add_child(_sel_level)
	_sel_desc = Hud.make_label("", 18, Color(0.95, 0.9, 0.85), 4)
	_sel_desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_sel_desc.custom_minimum_size = Vector2(COLUMN, 126)
	v.add_child(_sel_desc)
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 4)
	v.add_child(grid)
	for n in STAT_NAMES:
		var l := Hud.make_label(n, 17, Color(0.9, 0.85, 0.8), 4)
		l.custom_minimum_size = Vector2(92, 0)
		grid.add_child(l)
		var bar := Hud.make_bar(Color(0.85, 0.2, 0.12), Color(0.05, 0.04, 0.04, 0.85), 13)
		bar.custom_minimum_size = Vector2(200, 13)
		bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		grid.add_child(bar)
		_sel_stats.append(bar)
	_sel_hint = Hud.make_label("", 16, Color(0.8, 0.75, 0.7, 0.9), 3)
	v.add_child(_sel_hint)
	_sel_outfit = Hud.make_button("Outfit", _next_outfit)
	_sel_outfit.custom_minimum_size = Vector2(COLUMN - 12, 44)
	v.add_child(_sel_outfit)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	v.add_child(row)
	for b in [Hud.make_button("Move List", _open_moves), Hud.make_button("Back", _back_to_stages)]:
		b.custom_minimum_size = Vector2((COLUMN - 26) * 0.5, 48)
		row.add_child(b)


func _show_select() -> void:
	_panel.visible = false
	_col.visible = false
	_stages.visible = false
	_select.visible = true
	var id := Game.character if Fighters.exists(Game.character) else "mara"
	if _kept_away(id):   # last tried in the training yard
		id = _free
	for c in _cards:
		(_cards[c] as FighterCard).open_to_all = _training_pick
		(_cards[c] as FighterCard).queue_redraw()
	_shown = ""
	(_cards[id] as FighterCard).grab_focus()
	_pick(id)


func _back_to_stages() -> void:
	_hide_select()
	if _training_pick:
		_training_pick = false
	else:
		_show_stages()


func _hide_select() -> void:
	if _select.visible and Fighters.locked(Game.character):   # looked at, but not won over
		Game.character = _free
		_wanted_level()
	_select.visible = false
	_stages.visible = false
	_col.visible = true
	_update_news()
	_menu.get_child(0).grab_focus()


func _pick(id: String) -> void:
	if _shown == id or _leaving:
		return
	_shown = id
	_shown_at = Time.get_ticks_msec()
	_call_up(id)
	Game.character = id
	if not Fighters.locked(id):
		_free = id
	for c in _cards:
		(_cards[c] as FighterCard).chosen = c == id
	Campaign.seen(id)
	var f: Dictionary = Fighters.card(id)
	_sel_name.text = f.name
	_sel_title.text = f.title
	_sel_desc.text = f.text
	var lv := Campaign.fighter_level(id)
	if _kept_away(id):
		var done := Fighters.progress_text(id)
		_sel_level.text = "Not with us yet. To win %s over:\n%s%s" % [Fighters.pronoun(id), Fighters.how(id),
				("\nSo far: %s" % done) if done != "" else ""]
		_sel_hint.text = "You can try %s in the Training Yard already." % Fighters.pronoun(id)
	else:
		var prog := Progression.progress(Campaign.fighter_xp(id))
		var nxt := Progression.next_unlock(id, lv)
		_sel_level.text = "Level %d   %s\nHealth +%d%%   Attack +%d%%   %d-hit combo, %d charge attacks%s" % [lv,
			("XP %d / %d" % [prog.x, prog.y]) if prog.y > 0 else "(highest level)",
			roundi((Progression.hp_mult(lv) - 1.0) * 100.0), roundi((Progression.atk_mult(lv) - 1.0) * 100.0),
			Progression.lights(id, lv), Progression.charges(id, lv),
			("\nNext at Lv %d: %s" % nxt) if not nxt.is_empty() else ""]
		_sel_hint.text = "Select a fighter to %s." % ("start training" if _training_pick else "raise the banner")
	for i in _sel_stats.size():
		var bar: ProgressBar = _sel_stats[i]
		bar.create_tween().tween_property(bar, "value", f.stats[i] / 5.0, 0.25)
	_outfit_text(id)
	_wanted_level()


## A card was pressed: off to the stage, or the card shakes its head (somebody not won over yet).
func _try_start() -> void:
	if _leaving:
		return
	if _kept_away(_shown):
		(_cards[_shown] as FighterCard).refuse()
		return
	Sfx.event("ui_confirm")
	_start()


func _open_moves() -> void:
	var back := get_viewport().gui_get_focus_owner()
	_moves = MoveListPanel.open(self, Game.character)
	_moves.closed.connect(func():
		_moves = null
		if is_instance_valid(back):
			back.grab_focus())


# --- stage select -------------------------------------------------------------------------------------

func _build_stages(root: Control) -> void:
	_stages = Control.new()
	_stages.set_anchors_preset(Control.PRESET_FULL_RECT)
	_stages.visible = false
	root.add_child(_stages)
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_CENTER_LEFT)
	v.position = Vector2(90, -350)
	v.custom_minimum_size = Vector2(640, 700)
	v.add_theme_constant_override("separation", 12)
	_stages.add_child(v)
	var h := Hud.make_label("THE CAMPAIGN", 52, UiKit.RED_BRIGHT, 5)
	h.label_settings.font = Hud.heading_font()
	v.add_child(h)
	for i in Campaign.STAGES.size():
		var b := Hud.make_button("", _stage_chosen.bind(i))
		b.custom_minimum_size = Vector2(620, 54)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		var dis := StyleBoxFlat.new()
		dis.bg_color = Color(0.06, 0.05, 0.05, 0.7)
		dis.border_color = Color(0.25, 0.1, 0.09)
		dis.set_border_width_all(2)
		dis.set_corner_radius_all(3)
		b.add_theme_stylebox_override("disabled", dis)
		b.add_theme_color_override("font_disabled_color", Color(0.55, 0.5, 0.48))
		b.focus_entered.connect(_stage_pick.bind(i))
		b.mouse_entered.connect(_stage_pick.bind(i))
		v.add_child(b)
		_stage_buttons.append(b)
	_stage_head = Hud.make_label("", 22, Color(1.0, 0.82, 0.45), 5)
	_stage_head.custom_minimum_size = Vector2(620, 0)
	v.add_child(_stage_head)
	_stage_info = Hud.make_label("", 17, Color(0.95, 0.9, 0.85), 4)
	_stage_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_stage_info.custom_minimum_size = Vector2(620, 190)
	v.add_child(_stage_info)
	v.add_child(Hud.make_button("Back", _hide_select))


func _show_stages() -> void:
	_panel.visible = false
	_col.visible = false
	_select.visible = false
	_stages.visible = true
	for i in _stage_buttons.size():
		var st: Dictionary = Campaign.STAGES[i]
		var b: Button = _stage_buttons[i]
		var open := Campaign.is_unlocked(i)
		var best := Campaign.best_rank(st.id)
		b.text = "%s   %s%s" % [st.chapter, st.title if open else "- locked -", ("     [ %s ]" % best) if best != "" else ""]
		b.disabled = not open
	_stage_i = clampi(_stage_i, 0, Campaign.unlocked - 1)
	(_stage_buttons[_stage_i] as Button).grab_focus()
	_stage_pick(_stage_i)


func _stage_pick(i: int) -> void:
	if not Campaign.is_unlocked(i):
		return
	_stage_i = i
	var st: Dictionary = Campaign.STAGES[i]
	_stage_head.text = "%s  -  %s\nBoss: %s" % [st.title, st.place, st.boss]
	var runs := []
	for id in Fighters.ORDER:
		var r := Campaign.record(st.id, id)
		if not r.is_empty():
			runs.append([int(r.get("score", 0)), id, r])
	runs.sort_custom(func(a, b): return a[0] > b[0])
	var lines := PackedStringArray()
	for e in runs.slice(0, BEST_SHOWN):
		var t := float(e[2].get("time", 0.0))
		lines.append("%s:  rank %s,  %d points,  %02d:%02d" % [Fighters.known_as(e[1]), e[2].get("rank", "-"), e[0],
				int(t) / 60, int(t) % 60])
	if runs.size() > BEST_SHOWN:
		lines.append("... and won with %d more" % (runs.size() - BEST_SHOWN))
	var best := "\n\nBest results\n" + "\n".join(lines) if not lines.is_empty() else ""
	_stage_info.text = String(st.briefing) + best


## The next unlocked outfit of the fighter in the spotlight (see Outfits), shown on the model at once.
func _next_outfit() -> void:
	var id := Game.character
	var n := Outfits.count(id)
	if n == 0:
		return
	var i := Outfits.chosen(id)
	for k in range(1, n + 1):
		if Outfits.unlocked(id, (i + k) % n):
			i = (i + k) % n
			break
	Outfits.choose(id, i)
	if _heroes.has(id):
		Outfits.apply(_heroes[id], id, i)
	_outfit_text(id)


func _outfit_text(id: String) -> void:
	var n := Outfits.count(id)
	var have := 0
	var next_lv := 0
	for i in n:
		if Outfits.unlocked(id, i):
			have += 1
		elif next_lv == 0:
			next_lv = Outfits.LEVELS[i]
	_sel_outfit.text = "Outfit:  %s      %s" % [Outfits.outfit_name(id, Outfits.chosen(id)),
		("%d / %d  -  next at Lv %d" % [have, n, next_lv]) if next_lv > 0 else "%d / %d" % [have, n]]


func _stage_chosen(i: int) -> void:
	if not Campaign.is_unlocked(i):
		return
	_stage_i = i
	Sfx.event("ui_confirm")
	_show_select()


func _hero_anim(id: String, an: String, blend := 0.3, speed := 1.0) -> void:
	if _doing[id] == an:
		return
	_doing[id] = an
	var ap := (_heroes[id] as Node3D).find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.has_animation(an):
		ap.get_animation(an).loop_mode = Animation.LOOP_LINEAR
		ap.play(an, blend, speed)


func _open_settings() -> void:
	var sp := SettingsPanel.new()
	_panel.get_parent().add_child(sp)
	sp.closed.connect(func(): _settings_button.grab_focus())


## The photo album: every picture taken in photo mode, with the folder one click away.
func _open_photos() -> void:
	var g := PhotoGallery.new()
	_panel.get_parent().add_child(g)
	g.closed.connect(func():
		_update_photos_button()
		_photos_button.grab_focus())


## A tag on the Campaign button while somebody new has not been looked at.
func _update_news() -> void:
	_news.visible = not Campaign.unseen.is_empty()
	_news.words = "NEW FIGHTER" if Campaign.unseen.size() < 2 else "%d NEW FIGHTERS" % Campaign.unseen.size()
	_news.queue_redraw()


func _update_photos_button() -> void:
	var n := PhotoGallery.count()
	_photos_button.text = "Photos  (%d)" % n if n > 0 else "Photos"


func _show_panel(heading: String, text: String, story: bool) -> void:
	_panel.visible = true
	(_panel.get_child(0).get_node("Heading") as Label).text = heading
	_panel_text.text = text
	var credits := heading == "CREDITS"   # the credits are long: smaller and wider
	if _panel_text.label_settings:
		_panel_text.label_settings.font_size = 15 if credits else 19
	_panel_text.custom_minimum_size.x = 1240.0 if credits else 960.0
	for c in _panel_buttons.get_children():
		c.queue_free()
	var back := Hud.make_button("Back", _hide_panel)
	if story:
		var go := Hud.make_button("Campaign", _show_stages)
		_panel_buttons.add_child(go)
		_panel_buttons.add_child(back)
		go.grab_focus()
	else:
		_panel_buttons.add_child(back)
		back.grab_focus()


func _hide_panel() -> void:
	_panel.visible = false
	_menu.get_child(0).grab_focus()


func _show_story() -> void:
	_show_panel("THE CITY OF KALDOR", STORY, true)


func _cycle_difficulty() -> void:
	_diff_i = (_diff_i + 1) % DIFFS.size()
	_update_diff()


func _update_diff() -> void:
	Game.difficulty = DIFFS[_diff_i][1]
	_diff_button.text = "Difficulty: %s" % DIFFS[_diff_i][0]


func _unhandled_input(event: InputEvent) -> void:
	if is_instance_valid(_moves):
		return
	if _leaving or not (event.is_action_pressed("ui_cancel") or event.is_action_pressed("pause")):
		return
	if _panel.visible:
		_hide_panel()
	elif _select.visible:
		_back_to_stages()
	elif _stages.visible:
		_hide_select()


## The fighter is chosen: the menu slides away, the light on the fighter flares, the camera pushes in on
## them and the loading card (Loader) fades in over the end of the move while the music fades out.
func _start() -> void:
	if _leaving:
		return
	_leaving = true
	Settings.save_settings()
	Sfx.stop_music(3.0)
	Sfx.play("cinematic_boom", null, -9.0, 1.15, 0.0)
	_select.mouse_filter = Control.MOUSE_FILTER_STOP
	var v := _select.get_child(0) as Control
	var tw := create_tween().set_parallel()
	tw.tween_property(_select, "modulate:a", 0.0, 0.35).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.tween_property(v, "position:x", v.position.x - 80.0, 0.35).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.tween_property(self, "_leave", 1.0, 1.6)
	tw.tween_property(self, "_flare", 1.0, 0.6).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	get_tree().create_timer(0.85).timeout.connect(func():
		if _training_pick:
			Campaign.start_training()
		else:
			Campaign.start_stage(_stage_i))


## A small gold tag, a little askew, to the right of a button's words.
class NewsTag extends Control:
	const SIZE := 22
	var words := ""

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var w := UiKit.text_width(words, SIZE) + 28.0
		draw_set_transform(Vector2(436, 25), deg_to_rad(-3.0))
		UiKit.draw_print(self, UiKit.slanted(Rect2(4, -13, w, 33), 6.0), Color(UiKit.INK, 0.55), 0.0)
		UiKit.draw_print(self, UiKit.slanted(Rect2(0, -17, w, 33), 6.0), UiKit.GOLD, 0.15)
		UiKit.text(self, Vector2(14, 8), words, SIZE, UiKit.INK)
