extends Node3D
## The main menu. Behind it a square at night: the fighter who was played last stands in the light, the others
## gather round a fire. In front of it one page at a time, always in the same column on the left: the front page
## (with "Extras" in the same place), the campaign, the fighter select, and a page for longer texts. On every page
## one thing stands out, the line that has the focus (MenuEntry); what is not needed to choose is one step further.

const STORY := """Kaldor, the fourteenth year of the Directorate.

The Supreme Director's statue watches over a city of curfews, informants and labor camps. Grand Marshal Vorn's Iron Guard rules the streets; dissent ends in the camps or on the gallows.

The uprising begins with a handful of people. Mara Kade, a foundry worker whose brother vanished into Labor Camp 7. Tomas Varga, the blacksmith who forged their weapons in secret. Vesna Dray, a railway saboteur the Iron Guard has hunted for years. Ivo Raszek, a lieutenant who would not fire on strikers. August Brand, the fire chief who was told to let the workers' quarter burn.

Others are still on the wrong side of the barricades. Fight well enough, and they will come over.

Free the ironworks. Break open Blackwater Prison. Seize Radio Kaldor and call the city to rise. Shut the harbour before Vorn's reserves come ashore. Take the Kessel Dam before he drowns the city with it. Then bring down the Grand Marshal himself. One fighter. One city. A thousand soldiers of the regime."""

const CREDITS := """RED BANNER: UPRISING  -  a Musou-style action game made with Godot 4.8.
All 3D models, animations, textures and portraits were made procedurally for this game (tools/ folder).
The people start from the public-domain human base of the MakeHuman community (MPFB2) and "Face Units 01" by Mika Suominen (CC0).

MUSIC
"JRPG Epic Rock Battle Theme #1" by HydroGene (CC0)  -  "Ruined City Theme" by CleytonKauffman (CC0)
"Ashbringer (Epic Main Menu Theme)" by William Hector (CC-BY 4.0)  -  "The Enemy Marches" by peastman (CC-BY 3.0)
"Colossal Boss Battle Theme" by Matthew Pablo (CC-BY 3.0)  -  "Fantasy Orchestral Theme" by Joth (CC0)
"Victory Fanfare Short" by cynicmusic (CC0)  -  "Lose Game Short Music Clip" by Robin Lamb (CC0)
"Determined Pursuit" by Emma_MA (CC0)  -  "Midnight Creeping" composed by Jonathan Shaw, www.jshaw.co.uk (CC-BY 3.0)
"Blackmoor Tides" by Matthew Pablo, www.matthewpablo.com (CC-BY 3.0)  -  "Impending Boom" and "Crusade" by Kevin MacLeod, incompetech.com (CC-BY 4.0)
'Anabasis I' by Scott Buckley - released under CC-BY 4.0. www.scottbuckley.com.au  -  "When Snow Become Ashes" by Alexandr Zhelanov (CC-BY 4.0)  -  "Volatile Reaction" by Kevin MacLeod (CC-BY 4.0)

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
Harbour and artillery recordings by YleArkisto  -  "Seagull Calls" by iamaviolin  -  "Sinking_Submarine" by gkillhour  -  "Metallic gong" by juskiddink  (CC-BY 4.0)
"Sukhapha anchor chain" by phonoflora  -  "chains" by mshahen  -  "Rail Cars Slam Hard" by WeenyBeany  -  "Open Vault" by Funkelfang  -  "Oil Drum 03" by Department64  (CC-BY 4.0)
"Metal Creaks_Groans" by Cell31_Sound_Productions  -  "Boards Fall 2" by AleXZavesa  -  "Heavy_Steel_Pipe_On_Concrete" by dheming  -  "Metal clangs" by snapssound  (CC-BY 4.0)
"Metal heavy mechanics" by jorickhoofd  -  "Bubbling, Large, A" by InspectorJ  -  "heavy large metal scraping" by jerry.berumen  -  "Water Splash, Big" by designerschoice  (CC-BY 4.0)
"ship2_bergen" by milo  -  "industrial_skipbin" by gilly11  -  "big_metal_unlock_and_slam" by simpsi  -  "Thick Gurgling Water Drain" by Tomlija  (CC-BY 3.0)
"VideoGameMaleVoice" by C.E.Bailey  -  "woman fighting" by drotzruhn  -  "Fighting Game grunts" and "Terrified Screams" by AderuMoro  (CC-BY 4.0 / 3.0)
"warcry" by JPolito  -  "Warcry Yarghh!" by theuncertainman  -  "Screaming Yeaaaah" by Sirderf  -  "small crowd yelling YEAH" by Tomlija  -  "rowdy crowd" by xtrgamr  (CC-BY 3.0)
"K183" by doubletrigger  -  "steam train 02" by klankbeeld  -  "steam train horn 02" by eliasheuninck  -  "train_breaking_outside" by Anton  -  "boo 01" by Corsica_S  (CC-BY 3.0)
"MedievalArmyMarchingAndChanting" by Yap_Audio_Production  -  "RunningPast" by edwar64896  -  "splashing footsteps" by soundmary  -  "old clock" by Sempoo  (CC-BY 3.0)
"big-gate-close" by newagesoup  -  "steel_doors" by zaphodikus  -  "CHAIN_DOOR_SQUEAK" by JoelAudio  -  "Nikon FM Shutter" by joshuaempyre  -  "scream_group_women" by thanvannispen  (CC-BY 3.0)
"snow_5 / 6 / 9 / 22 / 24" by iujhu  -  "Running, Snow, A" by InspectorJ (www.jshaw.co.uk)  -  "Montcel, France - Avalanche" by georgescastagne  -  "Falling logs 01" by Jagadamba  (CC-BY 3.0)
"lightning_strike" by artifact  -  "Thunderstrikes very close" by jus  -  "JacobsLadderSingle2" by Halleck  -  "Arc Welding" by kev_durr  -  "Crack and Stress" by JustinBW  (CC-BY 3.0)
"WWS Signalbell" and "WWS Crankwheel" by Konrad Gutkowski, "WWS Hydropowerplant" by the Technical Museum of Slovenia, "WWS Hoist" by Torsten Nilsson, all Work With Sounds  (CC-BY 4.0)
The falls, wires, ice and cableway of the Kessel Dam: radio aporee (abyssence, Justin Bennett, Lucien Geissler, Maciej Janasik, Matt Todd, mike, Peter Cusack, Pierrot Desperes, ymurayama)
Mountain wind, ravens and crows: U.S. National Park Service (David Restivo, Jacob Job)  -  Loudspeaker voice: LibriVox reading of the Aeneid by Malone (public domain)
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
birdswkaren, breiti, j1987, jdr3productions, jedg, ldezem, mael46, oscaraudiogeek, pwausc1, tonalt, wolfdoctor, serøutōnin--deprivəd,
13FPanska_Mokrolusky_Tomas, 1urker, Canardo55, NIkhill Kumar, Nic3_one, Pfannkuchn, RealSquink, Rmutt, RutgerMuller, Urkki69, achats57, actioncircus, belanhud,
deleted_user_229898, genel, genghisattenborough, gokalp_gonen, hinchinbrook, klakmart, morosopher, schneidi67, soundskeep, tbsounddesigns, tierrafilm, tosha73, yurkobb,
Adam_N, akennedybrewer, ani_music, BaggoNotes, benjaminharveydesign, bertiehs, celadon_noise, cognito perceptu, gpag1, Halgrimm, Heigh-hoo, JohnsonBrandEditing,
Reitanna, Rhulk, ShadowFlayer, SnowFightStudios, Sojan, tcrocker68, Volvion, WelvynZPorterSamples, Yin_Yang_Jake007,
AslakHostaker, Aurelon, dADDoiT, obhas, timbreknight, Nicholas A. Judy (Designer's Choice) and the USC Cinema / Sunset Editorial Collection, digitised by Craig Smith (Freesound, FSD50K, OGA, archive.org).
Sounds were trimmed, filtered, layered, looped and normalized. Full list: assets/sfx/CREDITS.md
CC-BY licenses: creativecommons.org/licenses/by/3.0  and  /by/4.0

All characters, places and organizations are fictional."""

const STAT_NAMES := ["Speed", "Power", "Reach", "Toughness"]
const FIRST_HEAD := "CHOOSE YOUR FIGHTER"
const LEFT := 96.0            # the column every page is set in: its left edge ...
const COLUMN := 620.0         # ... its width ...
const MARGIN := 72.0          # ... and how far it keeps from the top and the bottom of the screen
const BIG := 42               # the lines that lead somewhere, and the smaller ones under them
const SMALL := 30
## The fighter in the light stands here, in the middle of what is right of PANEL_EDGE. The camera looks YAW degrees
## to the right of the street, so that their wanted poster is in the picture: from a few steps away on the front
## page and the campaign page (WIDE), head to foot in the fighter select (CLOSE).
const FRONT := Vector3(4.6, 0.0, 2.6)
const PANEL_EDGE := 840.0
const YAW := 12.0
const WIDE := {"dist": 5.9, "fov": 32.0, "eye": 1.05, "at": 1.42}
const CLOSE := {"dist": 4.5, "fov": 30.0, "eye": 1.3, "at": 1.02}
const ROOM := 0.75            # metres it steps back for two of them
const RUN_UP := 5.6           # m/s
## The fire, and where the others stand round it (from its middle). The side towards the camera stays open.
const FIRE := Vector3(4.4, 0.0, -4.6)
const HOMES := {
	"mara": Vector3(-1.35, 0, 0.35), "tomas": Vector3(1.9, 0, -0.6), "vesna": Vector3(1.25, 0, 0.3),
	"ivo": Vector3(-1.85, 0, -0.45), "august": Vector3(-1.15, 0, -1.25), "halina": Vector3(-1.75, 0, -2.2),
	"nobody": Vector3(1.6, 0, -2.1), "radek": Vector3(0.85, 0, -1.5), "runa": Vector3(-0.4, 0, -1.9),
}
const FIRE_ROOM := 1.1        # nobody runs through the flames
const FROM_THE_DARK := Vector3(-7.0, 0.0, -5.0)   # whoever is late comes from over there (from the fire)
const NINE_AT := Vector3(0.66, 0.0, 0.12)  # Radek's dog sits at his left hand (as RadekKit.celebrate has it)
const TAP := 400              # ms: a portrait has to have been shown for so long before a second tap starts the battle
const WAKE := 0.9             # s: the picture comes up out of the dark

static var _picked := -1       # the picture quality just found (see _test_picture), to be mentioned once
static var _free := "mara"    # the last fighter looked at who can be played (kept while a stage or the yard runs) ...
static var _mate := "?"       # ... and who went along with them ("": nobody)
var cam: Camera3D
var _t := 0.0
var _dark_more: TextureRect    # more darkness behind the words of the pages after the front page
# the pages, each full screen with one column; only one of them is there at a time
var _front: Control
var _stages: Control
var _select: Control
var _panel: Control            # longer texts: the story, how to play, the credits
# front page
var _menu: VBoxContainer
var _extras: VBoxContainer
var _campaign_line: MenuEntry
var _photos_line: MenuEntry
var _settings_line: MenuEntry
var _extras_line: MenuEntry
# campaign
var _stage_buttons: Array = []
var _stage_place: Label
var _stage_info: Label
var _stage_more: Label
var _diff_line: MenuEntry
var _stage_i := 0
# fighter select
var _cards: Dictionary = {}    # fighter -> their FighterCard
var _sel_name: Label
var _sel_title: Label
var _sel_desc: Label
var _sel_stats: Array = []
var _sel_head: Label
var _sel_alone: MenuEntry
var _first := ""               # the first fighter is chosen: now it is about the second (or "")
var _two := 0.0                # 0..1: the camera makes room for both of them
var _sel_goal: Control         # what it takes to win over somebody who is not with us yet
var _sel_goal_text: Label
var _sel_goal_bar: ProgressBar
var _sel_goal_done: Label
var _sel_go: MenuEntry
var _sel_outfit: MenuEntry
var _moves: MoveListPanel      # the move list while it is open
var _training_pick := false    # the fighter select leads to the training yard, not a stage
# long texts
var _panel_head: Label
var _panel_scroll: ScrollContainer
var _panel_back: MenuEntry
var _panel_from: MenuEntry     # the line that opened the page
# the scene
var _heroes: Dictionary = {}
var _homes: Dictionary = {}    # fighter -> their place by the fire (position, turn)
var _doing: Dictionary = {}    # fighter -> the animation they play
var _habit_t: Dictionary = {}  # fighter -> seconds until they do something of their own again
var _shown := ""               # the fighter in the light
var _shown_at := 0             # since when (ms)
var _ready_press := false      # the portrait being pressed was already shown before
var _coming: Array = []        # models being loaded in the background
var _nine: Node3D              # Radek's dog
var _nine_doing := ""
var _lit := 1.0                # 0..1: the light on the chosen one (somebody not won over yet stays in the dark)
var _close := 0.0              # 0..1: the camera at the chosen fighter
var _flare := 0.0              # 0..1: their light flares up as the stage starts
var _spot: SpotLight3D
var _back: SpotLight3D
var _blur: CameraAttributesPractical
var _leaving := false
var _leave := 0.0              # 0..1: the camera pushing in on the chosen fighter as the stage starts
var _wanted: WantedPoster      # the wanted poster on the wall: shows the fighter in the light


func _ready() -> void:
	get_tree().paused = false
	Engine.time_scale = 1.0
	Game.reset()
	Fx.clear()
	if Fighters.only_tried(Game.character, Game.second):   # the pair from before that comes back
		Game.character = _free
		Game.second = _mate
	_free = Game.character
	_mate = Game.second
	_shown = Game.character
	_scene()
	_ui()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	Sfx.play_music("music_menu", -8.0, 2.0)
	Campaign.training = false
	_stage_i = clampi(Campaign.current, 0, Campaign.unlocked - 1)
	if Campaign.open_select:
		Campaign.open_select = false
		_show_stages()
	else:
		_show_front(_campaign_line)
	if PictureTest.due("menu") and get_tree().current_scene == self:
		_test_picture()
	else:
		_gather()


func _exit_tree() -> void:
	Sfx.stop_loops(1.0)


## The others gather round the fire as soon as their models are there.
func _gather() -> void:
	for id in Fighters.ready_to_play():
		_call_up(id)
	if _picked >= 0:
		PictureTest.tell(_front.get_parent(), _picked)
		_picked = -1


## The first start on this device: behind a dark card the menu finds out which picture quality suits it.
func _test_picture() -> void:
	var card := PictureTest.card(self)
	var first := Settings.tested.is_empty()
	var rich := Settings.quality > 0         # how the square behind the card has been built
	get_viewport().gui_disable_input = true
	_picked = await PictureTest.run("menu", PictureTest.best())
	get_viewport().gui_disable_input = false
	if first and Settings.slow_processor:
		Settings.crowd_detail = 0    # fewer soldiers who think for themselves at a time, the others move as a crowd
		Settings.save_picture()
	if not is_inside_tree():
		return
	if _picked == 0 and rich:
		get_tree().reload_current_scene()   # with the richer surfaces on the walls and the ground: once more, for Low
		return
	var t := create_tween()
	t.tween_property(card.get_child(0), "modulate:a", 0.0, 0.7)
	t.tween_callback(card.queue_free)
	_gather()


func _model(n: String, pos: Vector3, rot: float, anim_name := "", speed := 1.0) -> Node3D:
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
	# from behind, the warm fire and the street lamp as the only strong lights (the red is in the banner)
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

	# whoever was played last stands in the light; behind them a fire, their banner and a quiet street
	_join(_shown, FRONT)
	_model("campfire", FIRE, 0.0)
	# it crackles where it burns, and beyond it lies the city at night
	var crackle := Sfx.loop3d(self, "fire_loop", 1.0, 60.0, 7.0)
	if crackle:
		crackle.position = FIRE + Vector3(0, 0.4, 0)
	Sfx.set_loop("city_night_loop", -26.0, 3.0)
	_model("flag_rebel", Vector3(7.1, 0, -7.5), 0.0, "wave")
	_model("bld_block_b", Vector3(-14, 0, -22), 0.0)
	_model("bld_block_a", Vector3(4, 0, -26), 0.0)
	_model("bld_house_b", Vector3(20, 0, -18), -30.0)
	_model("ministry", Vector3(0, 0, -70), 0.0)
	_model("lamp", Vector3(12.65, 0, -6.95), 0.0)
	_model("wall", Vector3(12.6, 0, -8.6), -36.0)
	_model("tree_yellow", Vector3(-1.6, 0, -12.5), 30.0)
	_model("tree_c", Vector3(9.8, 0, -13.5), 200.0)
	_wanted_poster(Vector3(12.6, 0, -8.6), -36.0)
	var fire := OmniLight3D.new()
	fire.light_color = Color(1.0, 0.52, 0.22)
	fire.light_energy = 3.4
	fire.omni_range = 13.0
	fire.shadow_enabled = true
	fire.shadow_bias = 0.08
	fire.position = FIRE + Vector3(0, 1.2, 0)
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
	lamp.position = Vector3(12.3, 4.9, -6.2)
	lamp.light_volumetric_fog_energy = Atmosphere.LAMP_FOG
	add_child(lamp)
	_light_windows()
	# the lights on the fighter in front: a warm one from the front, the fire's from behind
	_spot = _light_on(FRONT + Vector3(-2.6, 3.3, 3.2), FRONT + Vector3(0, 0.95, 0), Color(1.0, 0.9, 0.76), 20.0)
	_spot.shadow_enabled = true
	_back = _light_on(FRONT + Vector3(2.4, 2.7, -2.4), FRONT + Vector3(0, 1.25, 0), Color(1.0, 0.5, 0.28), 24.0)
	_back.light_specular = 0.2
	# everybody's own soft light, as DayCycle gives it in the stages (dry: the last stage may have been a wet one)
	CharShading.set_sky(Color(0.05, 0.036, 0.034), 0.0)
	CharShading.set_fill(Color(0.075, 0.07, 0.075), 0.03)

	var embers := CPUParticles3D.new()
	embers.amount = 22
	embers.lifetime = 4.0
	embers.preprocess = 4.0
	embers.mesh = FxAssets.quad("glow", 0.06)
	embers.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	embers.emission_box_extents = Vector3(0.8, 0.3, 0.8)
	embers.position = FIRE + Vector3(0, 0.8, 0)
	embers.direction = Vector3.UP
	embers.spread = 25.0
	embers.initial_velocity_min = 0.6
	embers.initial_velocity_max = 1.6
	embers.gravity = Vector3(0.3, 0.4, 0)
	embers.color = Color(1.0, 0.5, 0.2)
	add_child(embers)

	cam = Camera3D.new()
	_blur = CameraAttributesPractical.new()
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


## On the old wall at the edge of the square hangs a wanted poster of the fighter in the light (WantedPoster; the
## reward grows with their level): one poster, above the heads of the people, so it can be read.
func _wanted_poster(at: Vector3, rot: float) -> void:
	var s := Sprite3D.new()
	s.texture = WantedPoster.texture_for(self, false)
	s.pixel_size = 0.0039
	s.shaded = true
	s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	s.position = at + Basis(Vector3.UP, deg_to_rad(rot)) * Vector3(0, 0, 0.47) + Vector3(0, 3.25, 0)   # just off the panel
	s.rotation.y = deg_to_rad(rot)
	add_child(s)
	_wanted_level()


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
	var c := smoothstep(0.0, 1.0, _close)
	var dist := lerpf(WIDE.dist, CLOSE.dist + ROOM * smoothstep(0.0, 1.0, _two), c)
	cam.fov = lerpf(WIDE.fov, CLOSE.fov, c)
	var yaw := deg_to_rad(YAW)
	var ahead := Vector3(sin(yaw), 0.0, -cos(yaw))
	var right := Vector3(cos(yaw), 0.0, sin(yaw))
	var view := get_viewport().get_visible_rect().size
	var shape := view.x / maxf(view.y, 1.0)
	# on a squarer screen (a tablet) nobody grows into the words: there is more of the sky and the ground instead
	cam.fov = rad_to_deg(2.0 * atan(tan(deg_to_rad(cam.fov * 0.5)) * maxf(1.0, 16.0 / 9.0 / shape)))
	var half := dist * tan(deg_to_rad(cam.fov * 0.5)) * shape
	var sway := sin(_t * 0.2) * lerpf(0.12, 0.05, c)
	var foot := FRONT - ahead * dist - right * (half * PANEL_EDGE / maxf(view.x, 1.0) + sway)
	var pos := foot + Vector3(0, lerpf(WIDE.eye, CLOSE.eye, c), 0)
	var look := foot + ahead * dist + Vector3(0, lerpf(WIDE.at, CLOSE.at, c), 0)
	if _leave > 0.0 and _heroes.has(Game.character):
		# leaving for a stage: the camera pushes in on the chosen fighter, to head and shoulders (on both, if there are two)
		var hero: Node3D = _heroes[Game.character]
		var fwd := Vector3(sin(hero.rotation.y), 0.0, cos(hero.rotation.y))
		var mid := hero.position
		var near := 2.3
		if _heroes.has(Game.second):
			mid = (mid + (_heroes[Game.second] as Node3D).position) * 0.5
			fwd = ((pos - mid) * Vector3(1, 0, 1)).normalized()
			near = 3.7
		var k := _leave * _leave * (3.0 - 2.0 * _leave)
		pos = pos.lerp(mid + fwd * near + Vector3(0.3, 1.62, 0.0), k)
		look = look.lerp(mid + Vector3(0.0, 1.45, 0.0), k)
	cam.position = pos
	cam.look_at(look, Vector3.UP)
	_blur.dof_blur_far_enabled = Settings.quality >= 1
	_blur.dof_blur_far_distance = dist + 0.9
	_blur.dof_blur_amount = 0.07


func _process(delta: float) -> void:
	_t += delta
	_close = move_toward(_close, 1.0 if _select.visible else 0.0, delta / 0.9)
	_two = move_toward(_two, 1.0 if _first != "" else 0.0, delta / 0.6)
	_dark_more.modulate.a = move_toward(_dark_more.modulate.a, 0.0 if _front.visible else 1.0 - _leave, delta * 4.0)
	_lit = move_toward(_lit, 0.06 if _kept_away(_shown) else 1.0, delta * 2.5)
	_spot.light_energy = (5.0 + 3.5 * _flare) * _lit
	_back.light_energy = lerpf(9.0, 6.0, _lit)
	_fetch()
	for id in _heroes:
		_move_hero(id, delta)
	_move_nine(delta)
	_update_cam()


## Whoever is looked at in the fighter select but has not been won over (and this is not for the training yard).
func _kept_away(id: String) -> bool:
	return not _training_pick and Fighters.locked(id)


# --- the fighters ---------------------------------------------------------------------------------------

## Puts a fighter into the scene; whoever does not start at their place walks there.
func _join(id: String, at: Vector3) -> void:
	var off: Vector3 = HOMES[id]
	var h := _model(String(Player.CHARS[id].model), at, rad_to_deg(atan2(-off.x, -off.z)), "idle")   # facing the fire
	_heroes[id] = h
	_homes[id] = [FIRE + off, h.rotation.y]
	if id == _shown:
		h.rotation.y = _facing(id)
	_doing[id] = "idle"
	Outfits.apply(h, id, Outfits.chosen(id))
	if id == "radek":
		_nine = _model("nine", h.global_transform * NINE_AT, rad_to_deg(h.rotation.y), "sit")
		_nine_doing = "sit"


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


## Where somebody who has been chosen stands: in the light, or, once there are two, side by side in it.
func _front_place(id: String) -> Vector3:
	if _first == "":
		return FRONT
	var yaw := deg_to_rad(YAW)
	var right := Vector3(cos(yaw), 0.0, sin(yaw))
	return FRONT + (right * 0.62 + Vector3(sin(yaw), 0.0, -cos(yaw)) * 0.4 if id == _first else right * -0.5)


## Those whose models are loaded by now join, one per frame.
func _fetch() -> void:
	for id in _coming:
		var names := [String(Player.CHARS[id].model)] + (["nine"] if id == "radek" else [])
		if names.any(func(n): return ResourceLoader.load_threaded_get_status(_model_path(n)) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
			continue
		for n in names:
			if ResourceLoader.load_threaded_get_status(_model_path(n)) == ResourceLoader.THREAD_LOAD_LOADED:
				ResourceLoader.load_threaded_get(_model_path(n))   # Game.model finds it in the cache now
		_coming.erase(id)
		# the chosen one comes straight into the light; the others are at the fire already when the picture comes up,
		# or come out of the dark if they are late
		var at: Vector3 = FIRE + (HOMES[id] if _t < WAKE * 0.5 else FROM_THE_DARK)
		_join(id, FRONT + Vector3(3.4, 0, 0.4) if id == _shown else at)
		return


## The chosen fighter runs forward into the light, faces the camera and raises their weapon once; the others go
## back to their places by the fire. Whoever is not with us (yet) goes back into the dark.
func _move_hero(id: String, delta: float) -> void:
	var h: Node3D = _heroes[id]
	var chosen := id == _shown or id == _first
	var away := not chosen and Fighters.locked(id)
	var goal: Vector3 = _front_place(id) if chosen else (FIRE + FROM_THE_DARK if away else _homes[id][0])
	var to := goal - h.position
	var left := to.length()
	h.visible = not away or left > 0.5
	if left > 0.02:
		h.position += to * minf(1.0, RUN_UP * delta / left)
		var off := h.position - FIRE
		if off.length() < FIRE_ROOM:
			h.position = FIRE + off.normalized() * FIRE_ROOM
		if left > 0.35:
			h.rotation.y = lerp_angle(h.rotation.y, atan2(to.x, to.z), 1.0 - exp(-14.0 * delta))
			var run: Dictionary = AssetMeta.ANIMS[Player.CHARS[id].model].run
			_hero_anim(id, "run", 0.12, RUN_UP / float(run.ground_speed))   # the feet do not slide
			return
	h.rotation.y = lerp_angle(h.rotation.y, _facing(id) if chosen else float(_homes[id][1]), 1.0 - exp(-9.0 * delta))
	if _doing[id] == "run":
		_hero_anim(id, "victory" if chosen else "idle")
		if chosen:
			_salute(id)
	elif _doing[id] == "victory":
		var ap := h.find_child("AnimationPlayer", true, false) as AnimationPlayer
		if ap == null or ap.current_animation_position > ap.current_animation_length - 0.3 or not chosen:
			_hero_anim(id, "pose" if chosen and ap and ap.has_animation("pose") else "idle", 0.45)
	elif _doing[id] == "pose" and not chosen:
		_hero_anim(id, "idle", 0.35)
	elif _doing[id] == "idle_b":
		var ap := h.find_child("AnimationPlayer", true, false) as AnimationPlayer
		if ap == null or not ap.is_playing() or ap.current_animation_position > ap.current_animation_length - 0.2:
			_hero_anim(id, "pose" if chosen and ap and ap.has_animation("pose") else "idle", 0.3)
	else:                      # now and then each of them does something of their own
		_habit_t[id] = float(_habit_t.get(id, randf_range(4.0, 8.0) if chosen else randf_range(7.0, 22.0))) - delta
		if _habit_t[id] <= 0.0:
			_habit_t[id] = randf_range(9.0, 15.0) if chosen else randf_range(14.0, 34.0)
			var ap := h.find_child("AnimationPlayer", true, false) as AnimationPlayer
			if ap and ap.has_animation("idle_b"):
				_hero_anim(id, "idle_b", 0.3)


## They raise their weapon: a swing and a short shout, not loud.
func _salute(id: String) -> void:
	var f: Dictionary = SoundEvents.FIGHTERS.get(id, {})
	if f.is_empty():
		return
	var at: Vector3 = (_heroes[id] as Node3D).global_position + Vector3(0, 1.4, 0)
	Sfx.later(0.1, String(f.swing) + "_heavy", at, -7.0)
	Sfx.later(0.22, "effort_" + String(f.voice), at, -11.0, float(f.pitch))


## How the fighter in the light is turned: past the camera a little, each in their own way.
func _facing(id: String) -> float:
	var at := cam.position if cam else FRONT + Vector3(-2.3, 0, 5.6)
	return atan2(at.x - FRONT.x, at.z - FRONT.z) + float(Fighters.STANCE[id])


func _hero_anim(id: String, an: String, blend := 0.3, speed := 1.0) -> void:
	if _doing[id] == an:
		return
	_doing[id] = an
	var ap := (_heroes[id] as Node3D).find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.has_animation(an):
		ap.get_animation(an).loop_mode = Animation.LOOP_NONE if an == "idle_b" else Animation.LOOP_LINEAR
		ap.play(an, blend, speed)


## Nine runs with Radek and sits down at his left hand.
func _move_nine(delta: float) -> void:
	if _nine == null:
		return
	var h: Node3D = _heroes["radek"]
	_nine.visible = h.visible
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


# --- the pages ------------------------------------------------------------------------------------------

func _ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	layer.add_child(root)
	# the left side of the picture lies in the dark: the words stand on it without any boxes. Pages with sentences
	# get a second layer, so that nobody at the fire stands behind them
	_dark(root, [0.0, 0.45, 1.0], [0.9, 0.66, 0.0])
	_dark_more = _dark(root, [0.0, 0.62, 1.0], [0.6, 0.6, 0.0])
	_dark_more.modulate.a = 0.0
	_build_front(root)
	_build_stages(root)
	_build_select(root)
	_build_panel(root)
	# the picture comes up out of the dark (while the others gather round the fire)
	var dark := ColorRect.new()
	dark.color = Color.BLACK
	dark.set_anchors_preset(Control.PRESET_FULL_RECT)
	dark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(dark)
	var tw := dark.create_tween()
	tw.tween_property(dark, "color:a", 0.0, WAKE).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.tween_callback(dark.queue_free)


## Darkness over the left of the picture: so strong at these places between the edge (0) and the middle (1).
func _dark(root: Control, at: Array, strength: Array) -> TextureRect:
	var grad := Gradient.new()
	grad.offsets = PackedFloat32Array(at)
	grad.colors = PackedColorArray(strength.map(func(a): return Color(0, 0, 0, a)))
	var gt := GradientTexture2D.new()
	gt.gradient = grad
	var r := TextureRect.new()
	r.texture = gt
	r.set_anchors_preset(Control.PRESET_LEFT_WIDE)
	r.offset_right = 1100.0
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(r)
	return r


## A new page; returns its column.
func _page(root: Control) -> VBoxContainer:
	var page := Control.new()
	page.set_anchors_preset(Control.PRESET_FULL_RECT)
	page.visible = false
	root.add_child(page)
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_LEFT_WIDE)
	v.offset_left = LEFT
	v.offset_right = LEFT + COLUMN
	v.offset_top = MARGIN
	v.offset_bottom = -MARGIN
	v.add_theme_constant_override("separation", 0)
	page.add_child(v)
	return v


## Air between the parts of a page: so many pixels, or (0) all there is to spare.
func _air(v: VBoxContainer, px := 0.0) -> void:
	var c := Control.new()
	c.custom_minimum_size.y = px
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if px <= 0.0:
		c.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(c)


func _heading(v: VBoxContainer, t: String, px := UiKit.HEADLINE) -> Label:
	var l := UiKit.label(t, px, UiKit.CREAM, 5, UiKit.display_font())
	v.add_child(l)
	return l


## A few lines of text, as wide as the column.
func _words(v: Container, px: int, col: Color, font: Font = null) -> Label:
	var l := UiKit.label("", px, col, 5, font if font else UiKit.body_font())
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size.x = COLUMN
	l.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	v.add_child(l)
	return l


## Turns to a page: it fades in with the focus on one of its lines, the others are gone.
func _turn_to(page: Control, line: Control) -> void:
	for p in [_front, _stages, _select, _panel]:
		(p as Control).visible = p == page
	(page.get_child(0) as Control).show()
	page.modulate.a = 0.0
	page.create_tween().tween_property(page, "modulate:a", 1.0, 0.2)
	line.grab_focus()


## The settings, the photo album or a move list lies over a page: its lines are gone until the sheet is closed
## (`done`), so nothing shines through and the focus cannot stray to them.
func _cover(page: Control, sheet: Control, done: Callable) -> void:
	(page.get_child(0) as Control).hide()
	sheet.closed.connect(done)


# --- front page -----------------------------------------------------------------------------------------

func _build_front(root: Control) -> void:
	var v := _page(root)
	_front = v.get_parent()
	# the title as a poster: cream letters knocked out of a red block, the subtitle on a strip of paper
	var block := PaperPanel.create(PaperPanel.Look.RED, Vector4(30, 0, 50, 4), 3)
	block.slant = 22.0
	block.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	block.add_child(UiKit.label("RED BANNER", 96, UiKit.CREAM, 0, UiKit.display_font()))
	v.add_child(block)
	var strip := PaperPanel.create(PaperPanel.Look.PAPER, Vector4(22, 2, 26, 4), 4)
	strip.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	strip.add_child(UiKit.label("U P R I S I N G", 32, UiKit.INK, 0, UiKit.display_font()))
	v.add_child(strip)
	_air(v)
	# the menu, and in the same place what is behind "Extras"
	var both := MarginContainer.new()
	both.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	v.add_child(both)
	_menu = _lines(both)
	_campaign_line = _line(_menu, "Campaign", func():
		_training_pick = false
		_show_stages())
	_line(_menu, "Training Yard", func():
		_training_pick = true
		_show_select())
	_photos_line = _line(_menu, "Photos", _open_photos)
	_extras_line = _line(_menu, "Extras", _open_extras)
	_settings_line = _line(_menu, "Settings", _open_settings)
	_line(_menu, "Quit", Loader.leave)
	_extras = _lines(both)
	_line(_extras, "The Story", _show_story)
	_line(_extras, "How to Play", _show_how_to_play)
	_line(_extras, "Credits", _show_credits)
	_line(_extras, "Back", _close_extras)
	both.custom_minimum_size.y = _menu.get_combined_minimum_size().y   # "The Story" stands where "Campaign" was


func _lines(parent: Control) -> VBoxContainer:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	parent.add_child(v)
	return v


func _line(v: VBoxContainer, words: String, cb: Callable, px := BIG) -> MenuEntry:
	var e := MenuEntry.create(words, cb, px)
	v.add_child(e)
	return e


## Is the front page open, with nothing over it? (There a phone's back button leaves the game, see Loader.)
func at_front() -> bool:
	return _front.visible and (_front.get_child(0) as Control).visible and _menu.visible and not _leaving


func _show_front(line: Control) -> void:
	_menu.visible = not _extras.is_ancestor_of(line)
	_extras.visible = not _menu.visible
	var n := Campaign.unseen.size()
	_campaign_line.tag = "NEW STAGE" if not Campaign.fresh.is_empty() \
			else "" if n == 0 else ("NEW FIGHTER" if n == 1 else "%d NEW FIGHTERS" % n)
	var shots := PhotoGallery.count()
	_photos_line.value = str(shots) if shots > 0 else ""
	_turn_to(_front, line)


func _open_extras() -> void:
	_menu.visible = false
	_extras.visible = true
	(_extras.get_child(0) as Control).grab_focus()


func _close_extras() -> void:
	_extras.visible = false
	_menu.visible = true
	_extras_line.grab_focus()


func _open_settings() -> void:
	var sheet := SettingsPanel.new()
	_front.get_parent().add_child(sheet)
	_cover(_front, sheet, _show_front.bind(_settings_line))


## The photo album: every picture taken in photo mode, with the folder one click away.
func _open_photos() -> void:
	var sheet := PhotoGallery.new()
	_front.get_parent().add_child(sheet)
	_cover(_front, sheet, _show_front.bind(_photos_line))


# --- campaign -------------------------------------------------------------------------------------------

func _build_stages(root: Control) -> void:
	var v := _page(root)
	_stages = v.get_parent()
	_heading(v, "CAMPAIGN")
	_air(v, 26)
	for i in Campaign.STAGES.size():
		var e := _line(v, _plain(Campaign.STAGES[i].title), _stage_chosen.bind(i))
		e.lead = str(i + 1)
		e.reach = COLUMN
		e.focus_entered.connect(_stage_pick.bind(i))
		_stage_buttons.append(e)
	_air(v, 34)
	_stage_place = _words(v, 24, UiKit.GOLD)
	_air(v, 4)
	_stage_info = _words(v, 26, UiKit.CREAM)
	_air(v, 12)
	_stage_more = _words(v, 22, UiKit.CREAM_DIM)
	_air(v)
	_diff_line = MenuEntry.setting("Difficulty", _change_difficulty, SMALL)
	v.add_child(_diff_line)
	_line(v, "Back", _leave_stages, SMALL)


## A title out of the stage data ("THE BATTLE OF KALDOR") as it reads best among other lines.
func _plain(title: String) -> String:
	return title.capitalize().replace(" Of ", " of ")


func _show_stages() -> void:
	for i in _stage_buttons.size():
		var e: MenuEntry = _stage_buttons[i]
		e.closed = not Campaign.is_unlocked(i)
		e.value = "NEW" if Campaign.fresh.has(Campaign.STAGES[i].id) else Campaign.best_rank(Campaign.STAGES[i].id)
	if not Campaign.fresh.is_empty():
		_stage_i = Campaign.index_of(Campaign.fresh[0])
	_change_difficulty(0)
	_stage_i = clampi(_stage_i, 0, Campaign.unlocked - 1)
	_turn_to(_stages, _stage_buttons[_stage_i])
	_stage_pick(_stage_i)


func _leave_stages() -> void:
	_show_front(_campaign_line)


## What the stage under the focus is about: where, one sentence, who waits at the end and the best run so far (the
## whole briefing is on the loading card).
func _stage_pick(i: int) -> void:
	if not Campaign.is_unlocked(i):
		return
	_stage_i = i
	var st: Dictionary = Campaign.STAGES[i]
	Campaign.saw_stage(st.id)
	_stage_place.text = String(st.place).replace("  -  ", ", ")
	_stage_info.text = st.short
	var best := {}
	var who := ""
	for id in Fighters.ORDER:
		var r := Campaign.record(st.id, id)
		if not r.is_empty() and int(r.get("score", 0)) > int(best.get("score", -1)):
			best = r
			who = Fighters.known_as(id)
	_stage_more.text = "Boss: %s%s" % [st.boss,
			"\nBest run: %s, %d points" % [who, int(best.get("score", 0))] if who != "" else ""]


func _stage_chosen(i: int) -> void:
	if not Campaign.is_unlocked(i):
		return
	_stage_i = i
	_show_select()


func _change_difficulty(by: int) -> void:
	var all := Game.DIFFICULTIES
	var now := maxi(0, all.map(func(d): return d[1]).find(Game.difficulty))
	var i := posmod(now + by, all.size())
	_diff_line.value = all[i][0]
	if by != 0:
		Game.difficulty = all[i][1]
		Settings.save_settings()


# --- fighter select ------------------------------------------------------------------------------------

func _build_select(root: Control) -> void:
	var v := _page(root)
	_select = v.get_parent()
	_sel_head = _heading(v, FIRST_HEAD, UiKit.L)
	_air(v, 18)
	# everybody's portrait, in one row
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	v.add_child(row)
	for id in Fighters.ORDER:
		var c := FighterCard.create(id)
		c.focus_entered.connect(_pick.bind(id))
		# a click or a tap on somebody else only shows them; a second one starts, as Enter or (A) always does
		c.button_down.connect(func(): _ready_press = Input.is_action_just_pressed("ui_accept") \
				or (_shown == id and Time.get_ticks_msec() - _shown_at > TAP))
		c.pressed.connect(func():
			if _ready_press:
				_try_start())
		row.add_child(c)
		_cards[id] = c
	_air(v, 40)
	# the one in the light: who, how they fight, four numbers
	_sel_name = _words(v, 88, UiKit.CREAM, UiKit.display_font())
	_sel_title = _words(v, 28, UiKit.GOLD, UiKit.italic_font())
	_air(v, 16)
	_sel_desc = _words(v, 26, UiKit.CREAM)
	_sel_desc.custom_minimum_size.y = 68.0   # room for two lines: what is below does not jump
	_air(v, 22)
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 18)
	grid.add_theme_constant_override("v_separation", 2)
	v.add_child(grid)
	for n in STAT_NAMES:
		grid.add_child(UiKit.label(n, 22, UiKit.CREAM_DIM, 4, UiKit.body_font()))
		var p := Pips.new()
		grid.add_child(p)
		_sel_stats.append(p)
	_air(v)
	_build_goal(v)
	_sel_go = _line(v, "Start", _go)
	_sel_go.strong = true
	_air(v, 10)
	_sel_alone = _line(v, "Go Alone", _go_alone, SMALL)
	_sel_outfit = MenuEntry.setting("Outfit", _next_outfit, SMALL)
	v.add_child(_sel_outfit)
	_line(v, "Move List", _open_moves, SMALL)
	_line(v, "Back", _back_from_select, SMALL)


## The row of portraits goes round, and down from it always leads to the start button. Whoever has been chosen already is
## passed over.
func _link_cards() -> void:
	var row := Fighters.ORDER.filter(func(id): return id != _first)
	for i in row.size():
		var c: FighterCard = _cards[row[i]]
		c.focus_neighbor_left = c.get_path_to(_cards[row[i - 1]])
		c.focus_neighbor_right = c.get_path_to(_cards[row[(i + 1) % row.size()]])
		c.focus_neighbor_bottom = c.get_path_to(_sel_go)
	for id in _cards:
		(_cards[id] as FighterCard).taken = id == _first


## In place of a start: what it takes to win over somebody who is not with us yet, and how far it is.
func _build_goal(v: VBoxContainer) -> void:
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 6)
	v.add_child(box)
	_sel_goal = box
	_sel_goal_text = _words(box, 24, UiKit.GOLD, UiKit.bold_font())
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	box.add_child(row)
	_sel_goal_bar = Hud.make_bar(UiKit.GOLD, Color(UiKit.CREAM, 0.18), 10)
	_sel_goal_bar.custom_minimum_size = Vector2(320, 10)
	_sel_goal_bar.max_value = 1.0
	_sel_goal_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(_sel_goal_bar)
	_sel_goal_done = UiKit.label("", 22, UiKit.CREAM, 4, UiKit.body_font())
	row.add_child(_sel_goal_done)
	_air(box, 8)


func _show_select() -> void:
	var id := Game.character if not Fighters.locked(Game.character) else _free
	for c in _cards.values():
		(c as FighterCard).open_to_all = _training_pick
	_ask_for("", id)


## Turns the page to the first fighter (`first`: "") or to the one who goes along with `first`; `id` is in the light.
func _ask_for(first: String, id: String) -> void:
	_first = first
	_sel_head.text = FIRST_HEAD if first == "" else "WHO GOES WITH %s?" % Fighters.short_name(first).to_upper()
	_sel_alone.visible = first != ""
	_link_cards()
	_shown = ""
	_turn_to(_select, _cards[id])
	_pick(id)
	if first != "" and Game.second == "":
		_sel_alone.grab_focus()                # alone the last time: once more is only one press away


## Who goes along: the one from the last battle, else whoever has come farthest of all the others.
func _companion() -> String:
	if Fighters.exists(Game.second) and Game.second != _free and not Fighters.locked(Game.second):
		return Game.second
	var best := ""
	for id in Fighters.ready_to_play():
		if id != Game.character and (best == "" or Campaign.fighter_xp(id) > Campaign.fighter_xp(best)):
			best = id
	return best


func _back_from_select() -> void:
	if _first != "":
		_ask_for("", _first)
	else:
		_back_to_stages()


func _back_to_stages() -> void:
	if Fighters.locked(_shown):   # looked at, but not won over: whoever was here before comes back
		_shown = _free
		Game.character = _free
		_wanted_level()
	if _training_pick:
		_training_pick = false
		_show_front(_menu.get_child(1))
	else:
		_show_stages()


func _pick(id: String) -> void:
	if _shown == id or _leaving:
		return
	_shown = id
	_shown_at = Time.get_ticks_msec()
	_call_up(id)
	if _first == "":
		Game.character = id
		if not Fighters.locked(id):
			_free = id
	for c in _cards:
		(_cards[c] as FighterCard).chosen = c == id
	Campaign.seen(id)
	var f: Dictionary = Fighters.card(id)
	var away := _kept_away(id)
	_sel_name.text = f.name
	_sel_title.text = String(f.title) if away else "%s, level %d" % [f.title, Campaign.fighter_level(id)]
	_sel_desc.text = f.short
	for i in _sel_stats.size():
		(_sel_stats[i] as Pips).show_value(f.stats[i])
	_sel_goal.visible = away
	if away:
		var need := int(Fighters.LOCKS[id].need)
		_sel_goal_text.text = "To win %s over: %s" % [Fighters.pronoun(id), Fighters.how(id)]
		_sel_goal_bar.get_parent().visible = need > 1
		_sel_goal_bar.value = float(Fighters.progress(id)) / float(need)
		_sel_goal_done.text = Fighters.progress_short(id)
	_sel_go.reach = 0.0 if away else 300.0
	_sel_go.words = "Choose" if _first == "" and not away else ("Start Training" if _training_pick else "Start")
	if away:
		_sel_go.words = "Try in the Training Yard"
	_sel_go.focus_neighbor_top = _sel_go.get_path_to(_cards[id])
	_outfit_text(id)
	_wanted_level()


## The next (or the one before) of the unlocked outfits of the fighter in the light, shown on the model at once.
func _next_outfit(by: int) -> void:
	var id := _shown
	var n := Outfits.count(id)
	if n == 0:
		return
	var i := Outfits.chosen(id)
	for k in n:
		i = posmod(i + by, n)
		if Outfits.unlocked(id, i):
			break
	Outfits.choose(id, i)
	if _heroes.has(id):
		Outfits.apply(_heroes[id], id, i)
	_outfit_text(id)


func _outfit_text(id: String) -> void:
	var more := range(1, Outfits.count(id)).filter(func(i): return Outfits.unlocked(id, i))
	_sel_outfit.visible = not _kept_away(id)
	_sel_outfit.closed = more.is_empty()
	_sel_outfit.value = Outfits.outfit_name(id, Outfits.chosen(id)) if not more.is_empty() else "from level %d" % Outfits.LEVELS[1]


func _open_moves() -> void:
	var back := get_viewport().gui_get_focus_owner()
	_moves = MoveListPanel.open(self, _shown)
	_cover(_select, _moves, func():
		_moves = null
		_turn_to(_select, back))


## The start button: the first fighter is chosen, now the second; then they are off. For somebody who is not with us yet it
## leads to the training yard, where anybody can be tried.
func _go() -> void:
	if _kept_away(_shown):
		_training_pick = true
		if _first == "":
			Game.second = ""           # to have a look at them, alone
			_start()
			return
	if _first == "":
		Sfx.event("ui_open")
		_ask_for(_shown, _companion())
		return
	Game.second = _shown
	_start()


func _go_alone() -> void:
	Game.second = ""
	_start()


## Enter, or a second tap, on a portrait: that is the one, or it shakes its head (somebody not won over yet).
func _try_start() -> void:
	if _leaving:
		return
	if _kept_away(_shown):
		(_cards[_shown] as FighterCard).refuse()
		return
	Sfx.event("ui_confirm")
	_go()


# --- longer texts ---------------------------------------------------------------------------------------

func _build_panel(root: Control) -> void:
	var v := _page(root)
	_panel = v.get_parent()
	var dark := ColorRect.new()
	dark.color = Color(UiKit.INK, 0.8)
	dark.set_anchors_preset(Control.PRESET_FULL_RECT)
	_panel.add_child(dark)
	_panel.move_child(dark, 0)
	_panel_head = _heading(v, "")
	_air(v, 26)
	_panel_scroll = ScrollContainer.new()
	_panel_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_panel_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(_panel_scroll)
	_air(v, 26)
	_panel_back = _line(v, "Back", _hide_panel, SMALL)


func _show_panel(heading: String, body: Control) -> void:
	_panel_from = get_viewport().gui_get_focus_owner() as MenuEntry
	_panel_head.text = heading
	for c in _panel_scroll.get_children():
		if not c is ScrollBar:
			c.free()
	_panel_scroll.add_child(body)
	_panel_scroll.scroll_vertical = 0
	_turn_to(_panel, _panel_back)


func _hide_panel() -> void:
	_show_front(_panel_from if _panel_from else _campaign_line)


func _long_text(t: String, px: int, width: float) -> Label:
	var l := UiKit.label(t, px, UiKit.CREAM, 0, UiKit.body_font())
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size.x = width
	return l


func _show_story() -> void:
	_show_panel("THE CITY OF KALDOR", _long_text(STORY, 26, 1000.0))


func _show_credits() -> void:
	_show_panel("CREDITS", _long_text(CREDITS, 20, 1640.0))


## The buttons as they are set now, and the three things to know.
func _show_how_to_play() -> void:
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 60)
	grid.add_theme_constant_override("v_separation", 6)
	box.add_child(grid)
	var rows := [["", "Keyboard and mouse", "Gamepad"],
		["Move", " ".join(["move_forward", "move_left", "move_back", "move_right"].map(func(a): return Bindings.label(a, "key"))), "Left stick"],
		["Look around", "Mouse", "Right stick"]]
	for a in [["Attack", "attack"], ["Charge attack", "charge"], ["Fury", "musou"], ["Dodge", "dodge"],
			["Guard (hold)", "guard"], ["Swap fighters", "swap"], ["Lock on", "lock_on"], ["Throw item", "subweapon"], ["Next item", "sub_next"],
			["Map", "map"], ["Photo mode", "photo_mode"], ["Pause", "pause"]]:
		rows.append([a[0], _buttons_of(a[1], "kb"), _buttons_of(a[1], "pad")])
	for i in rows.size():
		for k in 3:
			var l := UiKit.label(rows[i][k], 24, UiKit.GOLD if i == 0 or k == 0 else UiKit.CREAM, 0,
					UiKit.bold_font() if i == 0 or k == 0 else UiKit.body_font())
			l.custom_minimum_size.x = [200.0, 340.0, 200.0][k]
			grid.add_child(l)
	_air(box, 12)
	for t in ["Attack a few times, then charge: every number of attacks has a finisher of its own.",
			"A red flash means that the blow breaks through your guard. Dodge it.",
			"Attack right after you have stopped a blow with your guard: a counter.",
			"Two fighters go into battle. Swap every 30 seconds: the other one gets their breath back. Both Furies full: together."]:
		box.add_child(UiKit.label(t, 24, UiKit.CREAM, 0, UiKit.body_font()))
	_show_panel("HOW TO PLAY", box)


## The button the game's own hints name, and one more if there is one.
func _buttons_of(action: String, slot: String) -> String:
	var names := [Bindings.label(action, slot)]
	for e in Bindings.events(action, slot):
		if not names.has(Bindings.event_label(e)):
			names.append(Bindings.event_label(e))
	return " or ".join(names.slice(0, 2)) if names[0] != "-" else "in the pause menu"


# --- back, and off to a stage -----------------------------------------------------------------------------

func _unhandled_input(event: InputEvent) -> void:
	if is_instance_valid(_moves) or _leaving:
		return
	if event.is_action_pressed("ui_cancel") or event.is_action_pressed("pause"):
		if _panel.visible:
			_hide_panel()
		elif _select.visible:
			_back_from_select()
		elif _stages.visible:
			_leave_stages()
		elif _extras.visible:
			_close_extras()
	elif _panel.visible:
		for way in [["ui_down", 90], ["ui_up", -90]]:   # the only line there is "Back": up and down turn the text
			if event.is_action_pressed(way[0], true):
				_panel_scroll.scroll_vertical += way[1]


## The fighter is chosen: the menu slides away, the light on the fighter flares, the camera pushes in on
## them and the loading card (Loader) fades in over the end of the move while the music fades out.
func _start() -> void:
	if _leaving:
		return
	_leaving = true
	var one := _first if _first != "" else _shown
	var two := Game.second
	if not Fighters.only_tried(one, two):
		_mate = two
	Game.character = _free         # (somebody who is only tried in the yard is not remembered)
	Game.second = _mate
	Settings.save_settings()
	Game.character = one
	Game.second = two
	Sfx.stop_music(3.0)
	Sfx.play("cinematic_boom", null, -9.0, 1.15, 0.0)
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


## A number out of five as five short strokes.
class Pips extends Control:
	const N := 5
	const STROKE := Vector2(34, 10)
	var _value := 0.0: set = _set_value

	func _init() -> void:
		custom_minimum_size = Vector2(N * (STROKE.x + 5.0), 30)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func show_value(v: float) -> void:
		create_tween().tween_property(self, "_value", v, 0.25)

	func _set_value(v: float) -> void:
		_value = v
		queue_redraw()

	func _draw() -> void:
		for i in N:
			var r := Rect2(Vector2(i * (STROKE.x + 5.0), (size.y - STROKE.y) * 0.5), STROKE)
			draw_colored_polygon(UiKit.slanted(r, 4.0), Color(UiKit.CREAM, 0.16))
			var part := clampf(_value - i, 0.0, 1.0)
			if part > 0.15:
				draw_colored_polygon(UiKit.slanted(Rect2(r.position, Vector2(STROKE.x * part, STROKE.y)), 4.0), UiKit.RED_BRIGHT)
