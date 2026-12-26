extends BattleBase
## Stage 4: The Harbour, the noon after Ilya's broadcast. The Directorate's reserves come by sea: the cruiser Obedience
## lies in the roads, shells the quays and sends marines ashore in landing barges. Free the six strongpoints of the docks:
## each sets something going that hurts the fleet. The unfinished ship on the stocks shuts the west basin, a crane's load
## the berth at the Crane Quay, the fishing boats the one at the Coal Pier, and without the Customs House's signals the
## cruiser fires blind. Then the dockers let down the bridge to Battery Point, where the Directorate's own coastal gun
## stands. Three shells, and the cruiser is gone - but not her commodore, who climbs out of the water with her anchor.

enum Phase { DOCKS, BATTERY, GUN, BOSS, WON, LOST }

const POINTS := [
	{"id": "market", "name": "Fish Market", "pos": HarbourLevel.MARKET, "commander": "Bosun Krell", "kind": "camp"},
	{"id": "customs", "name": "Customs House", "pos": HarbourLevel.CUSTOMS, "commander": "Major Lachner", "kind": "checkpoint"},
	{"id": "granary", "name": "Granary", "pos": HarbourLevel.GRANARY, "commander": "Quartermaster Ahlers", "kind": "barracks"},
	{"id": "yard", "name": "Shipyard", "pos": HarbourLevel.YARD, "commander": "Yardmaster Strom", "kind": "camp"},
	{"id": "pier", "name": "Coal Pier", "pos": HarbourLevel.PIER, "commander": "Captain Norr", "kind": "checkpoint"},
	{"id": "cranes", "name": "Crane Quay", "pos": HarbourLevel.CRANES, "commander": "Lieutenant Iversen", "kind": "barracks"},
]
const BATTERY := {"id": "battery", "name": "Battery Point", "pos": HarbourLevel.BATTERY, "commander": "Gunnery Captain Tessen",
	"kind": "barracks", "strength": 40}
const SQUADS := [
	# position, size, mix (grunt, rifle, shield, flamer, riot, dog, grenadier, mounted)
	# the town: Harbour Street and the two lanes
	[Vector3(0, 0, 69), 9, [1.0, 0.2, 0.1]],
	[Vector3(-27, 0, 69), 8, [1.0, 0.3, 0.2]],
	[Vector3(28, 0, 69), 8, [1.0, 0.3, 0.2]],
	[Vector3(-72, 0, 69), 10, [1.0, 0.2, 0.2, 0.0, 0.0, 0.3]],
	[Vector3(72, 0, 69), 10, [1.0, 0.2, 0.2, 0.0, 0.0, 0.3]],
	[Vector3(-108, 0, 69), 8, [1.0, 0.3, 0.1]],
	[Vector3(108, 0, 69), 8, [1.0, 0.3, 0.1]],
	[Vector3(-43, 0, 42), 9, [1.0, 0.2, 0.3]],
	[Vector3(43, 0, 42), 9, [1.0, 0.2, 0.3, 0.1]],
	# the Long Quay
	[Vector3(-30, 0, 15), 10, [1.0, 0.3, 0.2]],
	[Vector3(28, 0, 15), 10, [1.0, 0.3, 0.2]],
	[Vector3(-68, 0, 14), 10, [1.0, 0.2, 0.3, 0.1]],
	[Vector3(66, 0, 14), 10, [1.0, 0.3, 0.2, 0.0, 0.0, 0.0, 0.25]],
	[Vector3(-106, 0, 14), 9, [1.0, 0.2, 0.1, 0.0, 0.0, 0.3]],
	[Vector3(106, 0, 14), 9, [1.0, 0.3, 0.1]],
	# the shipyard and the lock
	[Vector3(-86, 0, -11), 10, [1.0, 0.2, 0.3]],
	[Vector3(-112, 0, -34), 9, [1.0, 0.3, 0.2]],
	[Vector3(-84, 0, -54), 10, [1.0, 0.2, 0.3, 0.1]],
	[Vector3(-66, 0, -30), 7, [0.6, 0.2, 0.8]],
	[Vector3(-31, 0, -30), 7, [1.0, 0.4, 0.1]],
	# the Coal Pier and the pontoon bridge
	[Vector3(4, 0, -4), 10, [1.0, 0.2, 0.3]],
	[Vector3(-2, 0, -33), 9, [0.8, 0.2, 0.3, 0.0, 0.4]],
	[Vector3(9, 0, -67), 10, [1.0, 0.3, 0.3, 0.1]],
	[Vector3(48, 0, -21), 8, [1.0, 0.2, 0.3]],
	# the Crane Quay
	[Vector3(90, 0, -12), 10, [1.0, 0.2, 0.2, 0.0, 0.0, 0.0, 0.25]],
	[Vector3(110, 0, -62), 10, [1.0, 0.3, 0.3]],
	[Vector3(84, 0, -46), 9, [1.0, 0.2, 0.3, 0.1]],
	# Battery Point
	[Vector3(4, 0, -108), 9, [0.7, 0.3, 0.6]],
	[Vector3(-30, 0, -112), 9, [1.0, 0.3, 0.2]],
	[Vector3(33, 0, -106), 9, [1.0, 0.3, 0.2, 0.1, 0.0, 0.0, 0.2]],
	# the mounted police, on the road along the quay and in Harbour Street
	[Vector3(-14, 0, 21), 3, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
	[Vector3(92, 0, 69), 2, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
]
## Where the barges land: what lies there, whom the marines are after, and the way in from the roads (the last point is
## the edge of the quay). The first three can be shut by freeing a strongpoint; the others serve once the gun is lost.
const BERTHS := {
	"yard": {"name": "Shipyard", "goal": HarbourLevel.YARD, "lane": [Vector3(-26, 0, -214), Vector3(-56, 0, -150),
		Vector3(-58, 0, -100), Vector3(-53, 0, -66), Vector3(-58, 0, -52), Vector3(-76, 0, -52)]},
	"pier": {"name": "Coal Pier", "goal": HarbourLevel.PIER, "lane": [Vector3(50, 0, -214), Vector3(58, 0, -150),
		Vector3(54, 0, -108), Vector3(49, 0, -78), Vector3(40, 0, -52), Vector3(22, 0, -52)]},
	"cranes": {"name": "Crane Quay", "goal": HarbourLevel.CRANES, "lane": [Vector3(92, 0, -214), Vector3(70, 0, -150),
		Vector3(67, 0, -122), Vector3(78, 0, -105), Vector3(92, 0, -96), Vector3(92, 0, -78)]},
	"east": {"name": "Battery Point", "goal": HarbourLevel.GUN, "lane": [Vector3(86, 0, -205), Vector3(74, 0, -140),
		Vector3(66, 0, -118), Vector3(46, 0, -116)]},
	"west": {"name": "Battery Point", "goal": HarbourLevel.BATTERY, "lane": [Vector3(-74, 0, -205), Vector3(-72, 0, -136),
		Vector3(-66, 0, -112), Vector3(-46, 0, -110)]},
}
const MARINES := [1.0, 0.35, 0.35, 0.06, 0.0, 0.0, 0.12]
const DUEL_AT := Vector3(0, 0, 14)
const SWIM := 30                 # soldiers to throw into the harbour (bonus)
const ANCHORAGE := Vector3(6, 0, -238)
const LANDFALL := Vector3(2, 0, -133)       # where Skarn comes ashore: a metre inside the edge

var docks: HarbourLevel
var cruiser: Cruiser
var coast: CoastGun
var swept := 0                   # soldiers who went into the harbour
var barges_landed := 0
var barges_lost := 0
var _barges: Array = []
var _barge_t := 32.0
var _barge_said := false
var _bell_t := 9.0
var _horn_t := 34.0
var _shut := {}
var _paid := {}                  # strongpoints that have already set their part going
var _duel: Duel
var _duel_state := 0             # 0 waiting, 1 running, 2 won, 3 lost
var _column_t := 8.0
var _side := 0
var _stall_t := 0.0
var _ev := 0.0


func stage_key() -> String:
	return "harbour"


func _make_level() -> Level:
	docks = HarbourLevel.new()
	return docks


func _start_time() -> float:
	return 0.0


## Noon: a high, clear sun from the west-north-west, white clouds, blue shade.
func _day_keys() -> Array:
	var a := [0.0, -37.0, -104.0, Color(1.0, 0.95, 0.86), 1.95, Color(0.2, 0.42, 0.78), Color(0.66, 0.8, 0.93), Color(0.5, 0.56, 0.6),
		Color(0.16, 0.18, 0.2), 0.8, Color(0.62, 0.74, 0.84), 0.0012, 0.0, 0.92, 20.0, 1.0, Color(0.68, 0.8, 1.0), 0.62]
	var b := a.duplicate()
	b[0] = 1.0
	b[1] = -31.0
	b[2] = -116.0
	return [a, b]


func _mood() -> Dictionary:
	return {"skies": [[0.0, "noon"], [1.0, "noon"]], "fog_density": 0.32, "shadows": Color(0.96, 1.0, 1.05),
		"highlights": Color(1.04, 1.01, 0.96), "saturation": 1.08, "contrast": 1.06}


func _start_allies() -> int:
	return 6


func _fire_spots() -> Array:
	return [Vector3(-47, 0, 33), Vector3(62, 0, 9)]


func _burning_spots() -> Array:
	return [Vector3(-66, 0, 66), Vector3(60, 0, 20)]


## Open water on three sides: wind in the rigging, gulls, lapping under the quays. The sheds keep the sound in a little.
func _ambience() -> void:
	Sfx.play_ambience("ambience_battle", -17.0)
	var water := {"harbour_loop": -13.0, "quay_water_loop": -15.0, "rigging_loop": -21.0, "battle_distant_loop": -27.0}
	Sfx.set_space("plaza", "stone_room", [{"rect": Rect2(-124, 24, 248, 80), "send": 0.16,
		"loops": {"harbour_loop": -21.0, "wind_city_loop": -25.0, "battle_distant_loop": -23.0}}], water)


func _setup_stage() -> void:
	atmosphere.mist_scale = 0.2
	atmosphere.air_scale = 0.12
	# The noon sky must not glow over the docks like a mist: only flashes, fire and explosions do.
	_env.glow_bloom = 0.0
	_env.glow_intensity = 0.6
	_env.glow_hdr_threshold = 2.4 if RenderingServer.get_current_rendering_method() == "forward_plus" else 1.6   # (the others hold less light)
	cruiser = Cruiser.create(level, docks.sea, ANCHORAGE, 4.0)
	coast = CoastGun.create(level, docks.gun, HarbourLevel.GUN)
	coast.target = cruiser.model
	coast.fired.connect(_on_gun_fired)
	# a machine-gun nest on the pier road, looking south to the Long Quay.
	# Flank it: the gunner is open from the sides and the back.
	MgNest.create(level, units_root, Vector3(0, 0, -15), 0.0)
	audio.use_tracks("music_harbour_calm", "music_harbour" if Sfx.stream("music_harbour") else "music_battle2", "music_skarn")
	for b in POINTS:
		_raise(b).captured.connect(_on_point_captured)
	for s in SQUADS:
		queue_squad(s[0], s[1], s[2])
	wake_squads()
	civilians.use_models(["worker_a", "worker_b", "civilian_a", "civilian_b"])
	civilians.scatter([Vector3(-18, 0, 84), Vector3(17, 0, 96), Vector3(-94, 0, 52), Vector3(-72, 0, 30), Vector3(-104, 0, 44),
		Vector3(-20, 0, 50), Vector3(16, 0, 30), Vector3(70, 0, 34), Vector3(98, 0, 52), Vector3(-43, 0, 28), Vector3(43, 0, 56),
		Vector3(-36, 0, 9), Vector3(38, 0, 10), Vector3(-116, 0, -14), Vector3(-90, 0, -26), Vector3(-114, 0, -52),
		Vector3(-12, 0, -34), Vector3(12, 0, -60), Vector3(92, 0, -26), Vector3(114, 0, -50), Vector3(96, 0, -8)], 50)
	civilians.crowd([Vector3(-15, 0, 90), Vector3(15, 0, 86)], 8)
	bonus = [["Throw %d soldiers into the harbour" % SWIM, false], ["Win the duel on the Long Quay", false],
		["Never lose a strongpoint", false]]


func _raise(data: Dictionary) -> Outpost:
	var o := Outpost.new().setup(data, units_root)
	add_child(o)
	outposts.append(o)
	return o


func intro_done() -> void:
	audio.set_mode("auto")
	Sfx.event("rebel_cheer", null, -2.0)
	_first_words()
	_radio("Bram here, dockers' union. We heard Ilya last night. Every one of us did.")
	_radio("Their reserves are coming in by ship. Take the six strongpoints, and my people will shut this harbour berth by berth.")
	Game.say("Free the six strongpoints of the docks.", Game.COL_GOLD)
	cruiser.firing = true


func intro_data() -> Dictionary:
	return {"pts": [Vector3(-92, 12, -196), Vector3(-30, 9, -184), Vector3(34, 12, -176), Vector3(58, 15, -146),
			Vector3(44, 17, -100), Vector3(4, 21, -66), Vector3(-46, 22, -26), Vector3(-46, 25, 20), Vector3(-17, 14.5, 62)], "side": -1.0,
		"looks": [ANCHORAGE + Vector3(-12, 9, 0), ANCHORAGE + Vector3(4, 10, 0), ANCHORAGE + Vector3(26, 9, 0), HarbourLevel.GUN + Vector3(0, 3, 0),
			HarbourLevel.PIER + Vector3(0, 4, -30), HarbourLevel.SLIP + Vector3(20, 4, 20), HarbourLevel.YARD + Vector3(16, 2, 20),
			HarbourLevel.CUSTOMS + Vector3(-22, 9, 0), HarbourLevel.CUSTOMS + Vector3(0, 3, 10)],
		"title": "THE HARBOUR", "subtitle": "Docks of Kaldor  -  noon",
		"lines": [["skarn", "This is Commodore Skarn of the cruiser Obedience. The harbour is under my guns.", "broadcast"],
			["skarn", "Two thousand marines will be ashore by nightfall. After that there will be no more broadcasts.", "broadcast"],
			["skarn", "Whoever is on my quays in one minute, I will take for a target.", "broadcast"]],
		"broadcast": true, "duration": 25.0}


func _set_objective() -> void:
	match phase:
		Phase.DOCKS:
			Game.objective_changed.emit("Free the strongpoints of the docks  (%d/%d)" % [captured, POINTS.size()])
		Phase.BATTERY:
			Game.objective_changed.emit("Cross the drawbridge and take Battery Point")
		Phase.GUN:
			Game.objective_changed.emit("Guard the gun while it is loaded, and fire it on the cruiser  (%d/3)" % coast.shots)
		Phase.BOSS:
			Game.objective_changed.emit("Defeat Commodore Skarn")
		Phase.WON:
			Game.objective_changed.emit("The harbour is ours!")
		Phase.LOST:
			Game.objective_changed.emit("The uprising has been crushed")


## Where the objective marker stands (Hud) in the phases that are not about strongpoints.
func objective_spot() -> Vector3:
	return coast.ring_pos() if phase == Phase.GUN else Vector3.INF


func radio_speaker() -> String:
	return "bram"


func reinforce_active() -> bool:
	return phase == Phase.DOCKS


## By land they are fewer than elsewhere: this time the reserves come by sea.
func reinforce_interval() -> Vector2:
	return Vector2(26, 36)


func reinforce_mix() -> Array:
	return [1.0, 0.35, 0.3, 0.1, 0.15, 0.2, 0.1, 0.04]


func wave_interval() -> float:
	return 150.0


func wave_columns() -> int:
	return 2


func counter_officers() -> Array:
	return ["Captain Rade", "Major Sievert", "Captain Lothar Emm", "Major Brandis"]


func end_text(victory: bool) -> String:
	return "The Obedience lies on the bottom of the harbour, and no help is coming for the Grand Marshal." if victory \
			else "The marines are ashore, and the quays are silent... but the tide always turns. Try again."


func result_lines() -> Array:
	return [["Strongpoints taken", "%d / %d" % [_held(), POINTS.size() + 1]], ["Soldiers thrown into the harbour", "%d" % swept],
		["Landing barges sunk", "%d" % barges_lost]]


func _held() -> int:
	return outposts.filter(func(o): return o.team == Game.TEAM_REBEL).size()


func _film(n: String, dur: float, view: Callable, events: Dictionary = {}) -> void:
	if ended:
		return
	if Game.skip_cutscenes:
		for k in events:          # nobody watches, but it happens all the same
			_later(float(k), events[k])
		return
	await cine.set_piece(n, dur, view, events)


func _later(secs: float, what: Callable) -> void:
	get_tree().create_timer(maxf(secs, 0.01), false).timeout.connect(what)


# --- the docks ------------------------------------------------------------------------------------------------

func _on_point_captured(o: Outpost) -> void:
	captured += 1
	if ended:
		return
	_set_objective()
	Game.add_morale(18.0, "%s taken!" % o.title)
	level.liberate_area(o.global_position, 40.0)
	civilians.liberate(o.global_position, 45.0)
	_spawn_allies(o.global_position, 3)
	day.target = float(captured) / POINTS.size()
	Sfx.play("crowd_cheer", null, -10.0, 1.0, 0.05)
	if not _paid.has(o.id):
		_paid[o.id] = true
		await _pay_off(o)
	else:
		_radio("%s is ours again. This time we keep it." % o.title)
	if not ended and phase == Phase.DOCKS and captured >= POINTS.size():
		_open_battery()


## What a strongpoint sets going when it is freed for the first time.
func _pay_off(o: Outpost) -> void:
	match o.id:
		"yard":
			await _launch()
		"cranes":
			await _drop()
		"market":
			_shut_berth("pier")
			_radio("The fishing fleet is putting out! They will lie across the middle basin, and nothing lands at the Coal Pier.")
			docks.bar_basin(15.0)
			Sfx.event("ship_horn", docks.fleet[0].global_position, -4.0, 1.5)
		"customs":
			cruiser.blind = true
			_radio("The Customs House sent her the ranges. Now the Obedience is firing blind - that will save us some skin!")
		"granary":
			_drop_items(o.global_position + Vector3(0, 0, 4), ["ration", "ration", "ration"])
			_spawn_allies(o.global_position + Vector3(4, 0, 0), 4)
			_radio("Bread for the whole town, locked up in there! Eat something - and take these four with you, they insist.")
		"pier":
			_drop_items(o.global_position + Vector3(0, 0, 4), ["supply", "banner", "supply"])
			_spawn_allies(o.global_position + Vector3(4, 0, 0), 4)
			_radio("The stokers have joined us - and they have brought the dynamite they had hidden under the coal.")
	if _shut.size() >= 3 and not _shut.has("said"):
		_shut["said"] = true
		Sfx.later(2.0, "ship_horn", cruiser.global_position + ANCHORAGE)
		_radio("That was the last berth! Not one more barge will land in this harbour.")
		Game.add_morale(10.0, "The harbour is shut!")


func _drop_items(at: Vector3, kinds: Array) -> void:
	for i in kinds.size():
		var pk := Pickup.new()
		pk.kind = kinds[i]
		pk.life = 90.0
		units_root.add_child(pk)
		var p := at + Vector3((i - (kinds.size() - 1) * 0.5) * 2.2, 0, 0)
		pk.global_position = p if level.is_open(p) else at


## The ship on the stocks goes down the slip, across the mouth of the west basin - and over a barge that is coming in.
func _launch() -> void:
	_radio("The yard hands are knocking out the wedges - there she goes!")
	Sfx.event("hull_launch", HarbourLevel.SLIP + Vector3(10, 3, 0))        # timber groans first, the water follows in the film
	await get_tree().create_timer(2.2, false).timeout
	if ended:
		return
	var prey := _barge_on("yard", 0.66)
	_shut_berth("yard", prey)
	docks.launch_hull(6.4)
	await _film("launch", 7.6, func(t: float):
		var e := smoothstep(0.0, 1.0, t)
		var x := docks.hull.position.x + 16.0
		return [Vector3(lerpf(-60, -35, e), lerpf(2.2, 5.0, e), lerpf(-45.5, -44.0, e)), Vector3(maxf(x, -80.0), lerpf(3.2, 1.0, e), -66)],
		{1.9: _bow_wave.bind(-74.0, 0.8), 2.3: _bow_wave.bind(-67.0, 1.3), 2.5: _wreck.bind(prey), 2.75: _bow_wave.bind(-58.0, 1.5),
		3.2: _bow_wave.bind(-50.0, 1.2), 3.7: _bow_wave.bind(-43.0, 0.8)})
	if ended:
		return
	Game.add_morale(8.0, "The west basin is shut!")
	_radio("She was never meant to sail, but nothing gets past her now. The west basin is shut!")


## Where her bow pushes the water aside, `x` along the slip.
func _bow_wave(x: float, power: float) -> void:
	Water.surge(Vector3(x, 0, -66), Vector3.RIGHT, 3.6, power)
	Game.shake(0.22 * power)


func _splash(at: Vector3, size: float) -> void:
	Fx.water_blast(at, size * 0.5)
	Game.shake(0.3)


func _wreck(b: LandingBarge) -> void:
	if is_instance_valid(b) and b.state != LandingBarge.WRECKED:
		barges_lost += 1
		b.wreck()
		Game.shake(0.6)


## The crane at the freighter swings its load round and lets go of it - on a barge, of course.
func _drop() -> void:
	_radio("The crane drivers have something for that berth. Watch the sky!")
	await get_tree().create_timer(2.0, false).timeout
	if ended:
		return
	var prey := _barge_on("cranes", 0.93)
	_shut_berth("cranes", prey)
	var motor := Sfx.loop3d(docks.cranes[2], "crane_loop", 3.0, 130.0, 14.0)
	if motor:
		_later(3.2, motor.queue_free)
	docks.drop_load(4.2)
	await _film("crane", 6.4, func(t: float):
		var e := smoothstep(0.0, 1.0, t)
		var drop := smoothstep(0.42, 0.66, t)
		var at: Vector3 = docks.cargo.global_position if docks.cargo.visible else HarbourLevel.BERTH_E
		return [Vector3(lerpf(106, 104, e), lerpf(2.4, 4.4, e), lerpf(-68, -66, e)), Vector3(92, 1.0, -82).lerp(at, 0.75 * (1.0 - drop) + 0.2)],
		{3.75: _crash.bind(prey)})
	if ended:
		return
	Game.add_morale(8.0, "The berth at the Crane Quay is shut!")
	_radio("Bull's-eye! That berth is a scrapyard now. Nothing ties up there any more.")


func _crash(b: LandingBarge) -> void:
	Sfx.event("cargo_crash", HarbourLevel.BERTH_E + Vector3(0, 1, 0))
	Fx.dust(HarbourLevel.BERTH_E + Vector3(0, 0.6, 1), 2.4)
	_splash(HarbourLevel.BERTH_E + Vector3(-2, 0, -6), 3.0)
	_wreck(b)


## Free all six: the dockers let down the drawbridge to Battery Point.
func _open_battery() -> void:
	phase = Phase.BATTERY
	_set_objective()
	_radio("All six are ours! That leaves Battery Point, and the big gun on it. My people are letting the bridge down.")
	await get_tree().create_timer(2.8, false).timeout
	if ended:
		return
	_raise(BATTERY).captured.connect(_on_battery_captured)
	MgNest.create(level, units_root, Vector3(-13, 0, -105), 42.0)
	var hinge := HarbourLevel.HINGE
	Sfx.event("drawbridge_move", hinge + Vector3(0, 3, 0))
	docks.lower_bridge(6.0)
	await _film("bridge", 7.4, func(t: float):
		var e := smoothstep(0.0, 1.0, t)
		return [Vector3(lerpf(-12, -7.5, e), lerpf(2.2, 3.4, e), lerpf(-65, -69, e)), Vector3(0, lerpf(9.0, 1.6, smoothstep(0.1, 0.85, t)), -90)],
		{5.95: func():
			Sfx.event("drawbridge_slam", hinge + Vector3(0, 0, -17))
			Fx.dust(hinge + Vector3(-2.5, 0.2, -17), 1.8)
			Fx.dust(hinge + Vector3(2.5, 0.2, -17), 1.8)
			Game.shake(0.5)})
	if ended:
		return
	Game.say("The drawbridge is down. Take Battery Point!", Game.COL_GOLD)


# --- landing barges ----------------------------------------------------------------------------------------------

## A barge that is putting its men ashore while the hero is elsewhere.
func errands(_who: Player, hero: Player) -> Array:
	var out := []
	for b: LandingBarge in _barges:
		if is_instance_valid(b) and b.state == LandingBarge.UNLOADING and hero.flat_to(b.goal).length() > 24.0:
			out.append({"at": b.goal, "w": 56.0, "span": 14.0, "about": "meets a landing barge"})
	return out


func _barge_tick(delta: float) -> void:
	_barges = _barges.filter(func(b): return is_instance_valid(b) and b.is_inside_tree())
	if phase == Phase.BATTERY or phase >= Phase.BOSS:
		return
	_barge_t -= delta
	if _barge_t > 0.0:
		return
	var under_way := _barges.filter(func(b): return b.state <= LandingBarge.UNLOADING).size()
	var open := ["east", "west"] if phase == Phase.GUN else ["yard", "pier", "cranes"].filter(func(k): return not _shut.has(k))
	open = open.filter(func(k): return not _barges.any(func(b): return b.berth == k))
	if open.is_empty() or under_way >= 2 or enemy_room() < 14:
		_barge_t = 4.0
		return
	_barge_t = (randf_range(24.0, 30.0) if phase == Phase.GUN else randf_range(38.0, 50.0)) / Game.difficulty
	_send_barge(open.pick_random())


func _send_barge(berth: String) -> LandingBarge:
	var d: Dictionary = BERTHS[berth]
	var b := LandingBarge.create(level, units_root, d.lane, int(round(12 * clampf(Game.difficulty, 0.7, 1.25))), MARINES)
	b.berth = berth
	b.goal = d.goal
	b.hunt = phase == Phase.GUN
	b.landed.connect(func(_men): barges_landed += 1)
	_barges.append(b)
	if not _barge_said:
		_barge_said = true
		_radio("Landing barge! It's making for the %s. Meet them on the edge - they swim badly." % d.name)
		Sfx.later(0.5, "ship_horn", cruiser.model.global_position)
	return b


## The barge that a film needs on its way into `berth`: the one that is on the water anyway, or a new one. `k`: where on
## its lane. (One that lies at the quay already stays there for good.)
func _barge_on(berth: String, k: float) -> LandingBarge:
	var b: LandingBarge = null
	for a: LandingBarge in _barges:
		if is_instance_valid(a) and a.berth == berth and a.state in [LandingBarge.COMING, LandingBarge.LEAVING]:
			b = a
	if b == null:
		b = _send_barge(berth)
	b.skip_to(k)
	return b


func _shut_berth(berth: String, prey: LandingBarge = null) -> void:
	_shut[berth] = true
	for b in _barges:
		if is_instance_valid(b) and b.berth == berth and b != prey and not b.turn_back():
			b.stay()


# --- the coastal gun ------------------------------------------------------------------------------------------------

## Whoever keeps the dockers from loading: somebody has to be able to get at him.
func wanted() -> Array:
	return super.wanted() + (Game.units_near(HarbourLevel.GUN + Vector3(0, 0, 4.0), CoastGun.CLEAR, Game.TEAM_REGIME) \
			if phase == Phase.GUN and coast.stalled else [])


func _on_battery_captured(o: Outpost) -> void:
	if ended:
		return
	Game.add_morale(20.0, "Battery Point is ours!")
	level.liberate_area(o.global_position, 60.0)
	_spawn_allies(o.global_position, 3)
	Sfx.play("crowd_cheer", null, -8.0, 1.0, 0.05)
	if phase != Phase.BATTERY:           # they had it back for a while; the gun has long been ours
		_radio("%s is ours again. This time we keep it." % o.title)
		return
	phase = Phase.GUN
	coast.take_over()
	_set_objective()
	for a in _spawn_allies(HarbourLevel.GUN + Vector3(0, 0, 13), 4):
		a.guard_home = true
		a.home = HarbourLevel.GUN + Vector3(randf_range(-7, 7), 0, randf_range(9, 14))
	_radio("That gun has pointed at our own boats for fourteen years. Turn it on the Obedience!")
	_radio("There is a shell in the breech already. Get on the ring behind the gun and fire!")
	cruiser.rounds = 4
	cruiser.gap = Vector2(11.0, 14.0)
	cruiser.zone = Rect2(-60, -140, 120, 70)
	cruiser.hold_fire(9.0)
	_storm(0.12)


## They come for the gun from both sides at once: two barges, `k` of their way behind them already, and a column over the
## bridge.
func _storm(k: float) -> void:
	for side in ["east", "west"]:
		if enemy_room() >= 12 and not _barges.any(func(b): return is_instance_valid(b) and b.berth == side and b.state != LandingBarge.LEAVING):
			_send_barge(side).skip_to(k)
			k -= 0.1
	_barge_t = 18.0
	_column_t = minf(_column_t, 3.0)


## While the dockers load, everything the Directorate has left comes for the gun: barges on both sides of the island and
## columns over the bridge.
func _gun_tick(delta: float) -> void:
	if phase != Phase.GUN or coast.shots >= 3:
		return
	_column_t -= delta
	if _column_t <= 0.0:
		_column_t = randf_range(17.0, 22.0) / Game.difficulty
		var n := mini(int(round(13 * clampf(Game.difficulty, 0.7, 1.25))), enemy_room())
		if n >= 5:
			_side += 1
			march(Vector3(0, 0, -62) if _side % 2 else Vector3(-4, 0, -40), n, [1.0, 0.25, 0.35, 0.05, 0.25, 0.15, 0.08], HarbourLevel.GUN + Vector3(-6, 0, 11))
			Game.say("Soldiers are coming over the bridge!", Game.COL_BAD)
	_stall_t = _stall_t + delta if coast.stalled and coast.loaded < 1.0 else 0.0
	if _stall_t > 5.0:
		_stall_t = -14.0
		Game.say("The dockers can't load - drive the soldiers away from the gun!", Game.COL_BAD)


func _on_gun_fired(n: int) -> void:
	_set_objective()
	var gun := HarbourLevel.GUN
	var ship := func(p: Vector3) -> Vector3: return cruiser.model.global_transform * p
	const CUT := 1.5                       # seconds at the gun before the picture changes to the ship
	match n:
		1:
			await _film("shot_1", 4.8, func(t: float):
				var s := t * 4.8
				if s < CUT:
					return [gun + Vector3(-9.5 + s, 2.0, 7.0), gun + Vector3(0.5, 2.6, -6)]
				return [ship.call(Vector3(-8 + 3 * s, 7.0 + 0.6 * s, 74)), ship.call(Vector3(0, 9, 14))],
				{0.5: coast.report, CUT + 0.7: cruiser.near_miss})
			if ended:
				return
			_radio("Short! Bring her up a hair. Load! And keep them off my crew!")
		2:
			await _film("shot_2", 5.4, func(t: float):
				var s := t * 5.4
				if s < CUT:
					return [gun + Vector3(8.0 - s * 0.6, 3.4, 8.5), gun + Vector3(-1.0, 2.8, -7)]
				return [ship.call(Vector3(-64 + 2 * s, 8.0, 50)), ship.call(Vector3(-32, 9, 0))],
				{0.5: coast.report, CUT + 0.7: cruiser.hit})
			if ended:
				return
			_radio("HIT! She's burning aft! One more, right under the fore turrets. LOAD!")
			cruiser.gap = Vector2(9.0, 12.0)
		3:
			cruiser.firing = false
			await _film("shot_3", 12.0, func(t: float):
				var s := t * 12.0
				if s < CUT:
					return [gun + Vector3(-5.5, 1.5, -9.5 - 0.5 * s), gun + Vector3(0.5, 2.6, 0)]
				if s < 5.4:
					return [ship.call(Vector3(66 - 2.0 * s, 6.5, 58)), ship.call(Vector3(24, 11, 0))]
				return [Vector3(-34 + 1.6 * s, 6.0 + 0.3 * s, -160), ANCHORAGE + Vector3(4, 5, 0)],
				{0.5: coast.report, CUT + 0.8: cruiser.blow_up, CUT + 2.8: cruiser.sink.bind(15.0)})
			if ended:
				return
			_sunk()
			return
	coast.reload()
	cruiser.hold_fire(5.0)
	_storm(0.55)
	_set_objective()


func _sunk() -> void:
	coast.reload()
	Game.add_morale(25.0, "The Obedience is sinking!")
	Sfx.play("crowd_cheer", null, -4.0, 1.0, 0.0)
	Game.say("THE OBEDIENCE IS GOING DOWN!", Game.COL_GOLD)
	_radio("She's going down! Listen to them - the whole waterfront is singing!")
	phase = Phase.BOSS
	_set_objective()
	for b in _barges:
		if is_instance_valid(b):
			b.turn_back()
	await get_tree().create_timer(6.0, false).timeout
	if not ended:
		_start_boss()


# --- the commodore ---------------------------------------------------------------------------------------------------

func _start_boss() -> void:
	_radio("Wait. Something is coming up the wall. Something big.")
	await get_tree().create_timer(1.6, false).timeout
	if ended:
		return
	_spawn_boss("skarn" if Boss.INFO.has("skarn") else "vorn", LANDFALL)
	_spawn_squad(LANDFALL + Vector3(-14, 0, 9), 5, [0.6, 0.2, 1.0], false)
	_spawn_squad(LANDFALL + Vector3(12, 0, 13), 5, [1.0, 0.3, 0.5], false)
	if not Game.skip_cutscenes:
		await cine.climb_entrance(boss)
		if ended or not is_instance_valid(boss):
			return
	boss.alert()
	Game.focus_changed.emit(boss)
	audio.set_mode("boss")
	_to_boss("Your ship is gone, Commodore. The tide is going out.")


func _on_boss_phase(e: Enemy, p: int) -> void:
	if ended:
		return
	if p == 1:
		Game.talk("skarn", "Hear that? That is the tide. It always comes in.")
		_spawn_squad(e.global_position + Vector3(-9, 0, 8), 6, [1.0, 0.2, 0.6, 0.1], true)
	else:
		Game.talk("skarn", "All hands... all hands are dead. Then I shall be the crew!")
		_radio("He's lost his mind! When he swings that thing round, stay out of the chain!")
		_spawn_squad(e.global_position + Vector3(9, 0, 8), 6, [1.0, 0.3, 0.4, 0.1], true)
	Game.focus_changed.emit(e)


func _on_boss_died(_u: Unit) -> void:
	if ended:
		return
	phase = Phase.WON
	_update_bonus()
	level.liberate_everything()
	stage_won("Commodore Skarn has fallen!", "The harbour is ours. Nobody is coming to help the Grand Marshal now.")


func _on_player_died(u: Unit) -> void:
	if not ended:
		phase = Phase.LOST
	super._on_player_died(u)


# --- every frame --------------------------------------------------------------------------------------------------

## Now and then a bell buoy out in the roads, or a ship's horn a long way off.
func _sea_sounds(delta: float) -> void:
	_bell_t -= delta
	if _bell_t <= 0.0:
		_bell_t = randf_range(16.0, 34.0)
		Sfx.event("buoy_bell", Vector3([-34.0, 58.0].pick_random(), 1.0, -152.0))
	_horn_t -= delta
	if _horn_t <= 0.0:
		_horn_t = randf_range(70.0, 120.0)
		Sfx.event("ship_horn", Vector3(randf_range(-70, 70), 6.0, -170.0), -8.0, randf_range(0.8, 1.0))


func _stage_tick(delta: float) -> void:
	_barge_tick(delta)
	_gun_tick(delta)
	_sea_sounds(delta)
	var pl := player as Unit
	if is_instance_valid(pl):          # she holds her fire while two are fencing, and lets the badly wounded catch their breath
		cruiser.spare = _duel_state == 1 or pl.hp < pl.max_hp * 0.2
	_ev -= delta
	if _ev > 0.0:
		return
	_ev = 0.5
	if _duel_state == 0 and phase == Phase.DOCKS and captured >= 1 and is_instance_valid(player) \
			and player.global_position.distance_to(DUEL_AT) < 21.0:
		_start_duel()
	_update_bonus()


func _start_duel() -> void:
	_duel_state = 1
	var d := _spawn_named(Enemy.Kind.DUELIST, DUEL_AT + Vector3(0, 0, -5), "Lieutenant Isak Thorne")
	d.aggro = true
	_duel = Duel.challenge(self, units_root, d, DUEL_AT, 60.0, 8.0)
	_duel.finished.connect(func(w: bool): _duel_state = 2 if w else 3)


## A soldier has gone into the harbour for good (Unit).
func went_under(u: Unit) -> void:
	if u.team != Game.TEAM_REGIME or ended or u.has_meta(&"shipwrecked"):
		return
	swept += 1
	if swept == 1:
		Game.say("OVERBOARD!", Game.COL_GOLD)
	elif swept == 5:
		_radio("Did you see them splash? Keep going - the harbour is deep enough for all of them.")
	elif swept == SWIM:
		Game.add_morale(12.0, "%d soldiers in the harbour!" % SWIM)


func _update_bonus() -> void:
	bonus[0][1] = swept >= SWIM
	bonus[1][1] = _duel_state == 2
	bonus[2][1] = phase == Phase.WON and outposts_lost == 0


func event_lines() -> PackedStringArray:
	var out := PackedStringArray()
	if ended:
		return out
	if _duel_state == 1 and is_instance_valid(_duel):
		out.append(_duel.event_line())
	if phase == Phase.GUN and coast.shots < 3:
		if coast.loaded >= 1.0:
			out.append("GUN LOADED  -  stand on the ring to fire" if coast.hold < 0.05 else "FIRE!  %d %%" % int(100.0 * minf(coast.hold / CoastGun.HOLD, 1.0)))
		elif coast.stalled:
			out.append("LOADING STOPPED  -  drive the soldiers from the gun  (%d %%)" % int(100.0 * coast.loaded))
		else:
			out.append("LOADING THE GUN  -  %d %%" % int(100.0 * coast.loaded))
	for b in _barges:
		if is_instance_valid(b) and b.state == LandingBarge.COMING:
			out.append("LANDING BARGE  -  %s  -  %d s" % [String(BERTHS[b.berth].name), b.eta()])
	return out


func map_markers() -> Array:
	var out: Array = []
	for b in _barges:
		if is_instance_valid(b) and b.state <= LandingBarge.UNLOADING:
			out.append([b.global_position, Color(1.0, 0.35, 0.25)])
	if _duel_state == 1:
		out.append([DUEL_AT, Color(1.0, 0.75, 0.3)])
	if phase == Phase.GUN:
		out.append([coast.ring_pos(), Color(1.0, 0.85, 0.3)])
	return out
