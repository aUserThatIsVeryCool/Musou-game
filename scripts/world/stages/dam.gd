extends BattleBase
## Stage 5: The Kessel Dam, the winter afternoon before the uprising. Vorn has given his last order, Nightfall: if the city rises, the
## dam above it is to be blown up. Free the strongpoints on both banks of the gorge; each sets something going: the station stops the
## troop trains, the sawyers and the quarrymen join in (one of them with an avalanche), the cableway brings comrades up from the city,
## the switchyard's current dies in the electric fences, the forced labourers of the camp pick up their tools. With five of the six
## in our hands the workers open the gates of the crest. There the engineers send charges on electric trolleys to the shafts, from
## both sides at once - two fighters can be in two places. Then only the man who built the dam is left.

enum Phase { VALLEY, CREST, BOSS, WON, LOST }

const NEEDED := 5
const POINTS := [
	{"id": "station", "name": "Kesselbach Station", "pos": DamLevel.STATION, "commander": "Captain Merz", "kind": "camp"},
	{"id": "sawmill", "name": "Sawmill", "pos": DamLevel.SAWMILL, "commander": "Lieutenant Harro Pohl", "kind": "camp"},
	{"id": "cableway", "name": "Cableway", "pos": DamLevel.CABLEWAY, "commander": "Major Tilda Voss", "kind": "checkpoint"},
	{"id": "gravel", "name": "Gravel Works", "pos": DamLevel.GRAVEL, "commander": "Foreman Dressler", "kind": "barracks"},
	{"id": "switchyard", "name": "Switchyard", "pos": DamLevel.SWITCHYARD, "commander": "Engineer Captain Lenk", "kind": "checkpoint"},
	{"id": "camp", "name": "Labour Camp", "pos": DamLevel.CAMP, "commander": "Commandant Rohde", "kind": "barracks"},
]
const SQUADS := [
	# position, size, mix (grunt, rifle, shield, flamer, riot, dog, grenadier, mounted)
	# the village
	[Vector3(0, 0, 66), 9, [1.0, 0.2, 0.1]],
	[Vector3(-24, 0, 67), 9, [1.0, 0.3, 0.2]],
	[Vector3(26, 0, 67), 9, [1.0, 0.3, 0.2]],
	[Vector3(-62, 0, 67), 9, [1.0, 0.2, 0.2, 0.0, 0.0, 0.3]],
	[Vector3(62, 0, 67), 9, [1.0, 0.2, 0.2, 0.0, 0.0, 0.3]],
	[Vector3(-113, 0, 66), 8, [1.0, 0.3, 0.1]],
	[Vector3(108, 0, 67), 8, [1.0, 0.3, 0.1]],
	[Vector3(-36, 0, 97), 7, [1.0, 0.2, 0.1]],
	[Vector3(3, 0, 50), 9, [0.8, 0.2, 0.4]],
	# the west bank
	[Vector3(-79, 0, 44), 10, [1.0, 0.2, 0.3, 0.0, 0.0, 0.2]],
	[Vector3(-80, 0, 8), 10, [1.0, 0.3, 0.2, 0.0, 0.0, 0.0, 0.2]],
	[Vector3(-56, 0, 14), 8, [1.0, 0.2, 0.2, 0.0, 0.0, 0.4]],
	[Vector3(-79, 0, -24), 10, [1.0, 0.2, 0.3, 0.1]],
	[Vector3(-50, 0, -12), 9, [0.8, 0.3, 0.4]],
	[Vector3(-108, 0, -34), 8, [1.0, 0.3, 0.2]],
	[Vector3(-79, 0, -62), 10, [1.0, 0.2, 0.3, 0.0, 0.0, 0.0, 0.25]],
	[Vector3(-66, 0, -84), 9, [1.0, 0.3, 0.3, 0.1]],
	[Vector3(-68, 0, -101), 9, [0.7, 0.2, 0.7]],
	# the bridges
	[Vector3(0, 0, -29), 9, [0.7, 0.2, 0.6]],
	[Vector3(90, 0, 26), 8, [0.8, 0.2, 0.5]],
	# the east bank
	[Vector3(90, 0, 47), 9, [1.0, 0.2, 0.3, 0.0, 0.0, 0.2]],
	[Vector3(58, 0, 8), 9, [1.0, 0.2, 0.2, 0.1]],
	[Vector3(90, 0, -2), 10, [1.0, 0.3, 0.2, 0.0, 0.0, 0.0, 0.2]],
	[Vector3(112, 0, 0), 10, [1.0, 0.2, 0.2]],
	[Vector3(50, 0, -18), 8, [1.0, 0.3, 0.3]],
	[Vector3(89, 0, -46), 10, [1.0, 0.2, 0.3, 0.1]],
	[Vector3(66, 0, -56), 8, [1.0, 0.2, 0.2, 0.0, 0.0, 0.4]],
	[Vector3(89, 0, -78), 10, [1.0, 0.2, 0.3, 0.0, 0.2]],
	[Vector3(68, 0, -101), 9, [0.7, 0.2, 0.7]],
	# the crest
	[Vector3(-36, 0, -100), 9, [0.7, 0.3, 0.5, 0.1]],
	[Vector3(36, 0, -100), 9, [0.7, 0.3, 0.5, 0.1]],
	[Vector3(0, 0, -98), 9, [0.6, 0.2, 0.8]],
	# the mounted police, in the village and on the east road
	[Vector3(-86, 0, 67), 3, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
	[Vector3(90, 0, -20), 2, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
]
const DUEL_AT := Vector3(2, 0, 51)
const OVER := 40                 # soldiers to throw down (bonus)
## Where the trolleys start, and the shafts they are bound for.
const DOORS := {"west": Vector3(-37, 0, -103.4), "east": Vector3(37, 0, -103.4)}
const SHAFTS := {"west": Vector3(-9.5, 0, -100), "east": Vector3(9.5, 0, -100)}
const WAVES := [["near"], ["west", "east"], ["west", "east"]]
const MAY_BLOW := 1              # so many shafts the dam can take
const PASS_BURIED := Rect2(103, -9, 27, 19)
const LOGS := [[Vector3(-46, 0, -20.4), 0.0], [Vector3(47, 0, -20.0), 0.0], [Vector3(80.4, 0, 45), 90.0], [Vector3(-46, 0, 46.4), 0.0], [Vector3(58, 0, 77.4), 0.0], [Vector3(-67, 0, -58), 90.0]]

var map: DamLevel
var fence: ElectricFence
var cable: Cableway
var slide: Avalanche
var swept := 0                   # soldiers who went over an edge
var blown := 0                   # shafts that have gone up
var trolleys: Array = []
var _waters: Array = []          # the loops of the falls and turbines, silent once the dam is shut
var _wave := -1
var _next_t := 0.0
var _paid := {}
var _duel: Duel
var _duel_state := 0             # 0 waiting, 1 running, 2 won, 3 lost
var _ev := 0.0
var _crow_t := 12.0
var _bell_t := 40.0
var _crest_t := 0.0              # how long the gates have been open
var _guests := 0                 # comrades the cableway has brought


func stage_key() -> String:
	return "dam"


func _make_level() -> Level:
	map = DamLevel.new()
	return map


func _start_time() -> float:
	return 0.0


## A clear winter afternoon: a low sun out of the open valley in the south-south-west, long blue shadows. Towards the end the sun
## goes down behind the ridge and the lights come on, down in the city too.
func _day_keys() -> Array:
	var a := [0.0, -25.0, -26.0, Color(1.0, 0.91, 0.78), 1.75, Color(0.2, 0.36, 0.68), Color(0.7, 0.82, 0.95), Color(0.62, 0.68, 0.76),
		Color(0.3, 0.33, 0.38), 0.85, Color(0.66, 0.77, 0.9), 0.0011, 0.0, 0.8, 20.0, 0.92, Color(0.62, 0.76, 1.0), 0.6]
	var b := a.duplicate()
	b[0] = 0.6
	b[3] = Color(1.0, 0.84, 0.64)
	b[4] = 1.5
	var c := [1.0, -19.0, -26.0, Color(1.0, 0.62, 0.4), 0.95, Color(0.16, 0.24, 0.5), Color(0.8, 0.62, 0.6), Color(0.5, 0.5, 0.6),
		Color(0.2, 0.2, 0.26), 0.62, Color(0.6, 0.58, 0.72), 0.0014, 2.6, 0.92, 20.0, 0.5, Color(0.55, 0.64, 1.0), 0.62]
	# nightfall, only for the last film (_lights_out)
	var d := [1.5, -16.0, -26.0, Color(0.55, 0.66, 1.0), 0.24, Color(0.03, 0.04, 0.1), Color(0.2, 0.17, 0.27), Color(0.13, 0.13, 0.19),
		Color(0.03, 0.03, 0.05), 0.5, Color(0.15, 0.15, 0.24), 0.0013, 4.0, 1.05, 6.0, 0.1, Color(0.42, 0.5, 0.86), 0.5]
	return [a, b, c, d]


func _mood() -> Dictionary:
	return {"skies": [[0.0, "alpine"], [0.6, "alpine"], [1.0, "rose"]], "fog_density": 0.4, "shadows": Color(0.95, 1.0, 1.07),
		"highlights": Color(1.03, 1.0, 0.97), "saturation": 1.06, "contrast": 1.05}


func _start_allies() -> int:
	return 6


func _fire_spots() -> Array:
	return [Vector3(-10, 0, 88), Vector3(64, 0, 82)]


func _burning_spots() -> Array:
	return [Vector3(-80, 0, 24)]


## Thin, cold air: wind over the snow, the water under the dam from afar, the wires humming.
func _ambience() -> void:
	Sfx.play_ambience("ambience_battle", -20.0)
	var open := {"mountain_wind_loop": -15.0, "wind_wires_loop": -25.0, "battle_distant_loop": -29.0}
	Sfx.set_space("plaza", "stone_room", [{"rect": Rect2(-128, 42, 256, 68), "send": 0.1, "loops": {"mountain_wind_loop": -19.0, "wind_city_loop": -27.0, "battle_distant_loop": -26.0}}], open)
	# the roar out of the gorge, the water going over the edge right under the crest, the turbines behind their windows
	for w in [["spillway_loop", Vector3(0, -14, -78), -15.0, 230.0, 34.0], ["spillway_near_loop", DamLevel.DAM + Vector3(0, -9.0, 15.0), -17.0, 70.0, 12.0],
			["turbine_loop", Vector3(35.5, Valley.BED + 6.0, -55.0), -11.0, 90.0, 14.0]]:
		var n := Node3D.new()
		add_child(n)
		n.position = w[1]
		var s := Sfx.loop3d(n, w[0], w[2], w[3], w[4])
		if s:
			_waters.append(s)


func _setup_stage() -> void:
	atmosphere.mist_scale = 0.12
	atmosphere.air_scale = 0.1
	# snow in the sun must not glow like a lamp: only flashes, fire and electricity do
	_env.glow_bloom = 0.0
	_env.glow_intensity = 0.55
	_env.glow_hdr_threshold = 2.6 if RenderingServer.get_current_rendering_method() == "forward_plus" else 1.7
	fence = ElectricFence.new()
	level.add_child(fence)
	fence.setup(map.fences)
	var yard := Node3D.new()
	add_child(yard)
	yard.position = DamLevel.SWITCHYARD + Vector3(0, 3, 0)
	fence.hum(yard, -3.0, 45.0, 7.0)
	cable = Cableway.new()
	level.add_child(cable)
	cable.setup(level, DamLevel.CABLE_HOUSE, DamLevel.CABLE_TOWERS, DamLevel.ROPE_END)
	cable.arrived.connect(_on_cabin)
	slide = Avalanche.new()
	level.add_child(slide)
	slide.setup(level, PASS_BURIED)
	for l in LOGS:
		LogStack.create(level, l[0], l[1])
	# machine guns: at the eastern end of the arch bridge, and at the northern end of the stone bridge
	MgNest.create(level, units_root, Vector3(42, 0, -29), -90.0)
	MgNest.create(level, units_root, Vector3(90, 0, 9), 0.0)
	audio.use_tracks(_music("music_dam_calm", "music_radio_calm"), _music("music_dam", "music_battle2"), _music("music_strahl", "music_boss"))
	for b in POINTS:
		_raise(b).captured.connect(_on_point_captured)
	for s in SQUADS:
		queue_squad(s[0], s[1], s[2])
	wake_squads()
	civilians.use_models(["civilian_a", "civilian_b", "worker_a", "worker_b"])
	civilians.scatter([Vector3(-14, 0, 94), Vector3(14, 0, 86), Vector3(-44, 0, 76), Vector3(44, 0, 74), Vector3(-52, 0, 62), Vector3(34, 0, 60), Vector3(-90, 0, 60), Vector3(-104, 0, 90),
		Vector3(112, 0, 70), Vector3(98, 0, 92), Vector3(80, 0, 78), Vector3(-10, 0, 46), Vector3(14, 0, 57), Vector3(-56, 0, 26), Vector3(60, 0, 8), Vector3(-114, 0, 14),
		Vector3(116, 0, -76), Vector3(108, 0, -98), Vector3(114, 0, -64)], 44)
	civilians.crowd([Vector3(-15, 0, 92), Vector3(15, 0, 88)], 8)
	bonus = [["Throw %d soldiers over the edge" % OVER, false], ["Win the duel on the terrace", false], ["No shaft of the dam goes up", false]]


func _music(n: String, other: String) -> String:
	return n if Sfx.stream(n) else other


func _raise(data: Dictionary) -> Outpost:
	var o := Outpost.new().setup(data, units_root)
	add_child(o)
	outposts.append(o)
	return o


func intro_done() -> void:
	audio.set_mode("auto")
	Sfx.event("rebel_cheer", null, -2.0)
	_first_words()
	_radio("Enna here. I ran the cableway up here until they took it from me. Did you hear him? He means it.")
	_radio("There are six strongpoints round the gorge. Free five, and the workers on the dam will open the gates of the crest from inside.")
	Game.say("Free five of the six strongpoints.", Game.COL_GOLD)


func intro_data() -> Dictionary:
	return {"pts": [Vector3(-32, 17, -180), Vector3(-22, 14, -156), Vector3(-27, 10, -128), Vector3(-25, 7, -88), Vector3(-10, 5, -54),
			Vector3(8, 6, -14), Vector3(9, 10, 14), Vector3(6, 11, 46)], "side": 1.0,
		"looks": [Vector3(2, 8, -118), Vector3(0, 9, -118), Vector3(2, 6, -112), Vector3(2, -20, -76), Vector3(0, -14, -90),
			Vector3(-2, -6, -86), Vector3(-4, -2, -60), Vector3(-2, 2, 20)],
		"title": "THE KESSEL DAM", "subtitle": "Kessel Valley  -  winter afternoon",
		"lines": [["strahl", "This is Chief Engineer Strahl. Every stone of this dam was laid to my plans. Four hundred men lie under it.", "broadcast"],
			["strahl", "The Grand Marshal has signed the order Nightfall. When Kaldor rises, the lake will come down on it.", "broadcast"],
			["strahl", "The water needs eleven minutes to the city. I have calculated it myself.", "broadcast"]],
		"broadcast": true, "duration": 26.0}


func _set_objective() -> void:
	match phase:
		Phase.VALLEY:
			Game.objective_changed.emit("Free the strongpoints round the gorge  (%d/%d)" % [mini(captured, NEEDED), NEEDED])
		Phase.CREST:
			Game.objective_changed.emit("Storm the crest of the dam" if _wave < 0 else "Stop the charges before they reach the shafts")
		Phase.BOSS:
			Game.objective_changed.emit("Defeat Chief Engineer Strahl")
		Phase.WON:
			Game.objective_changed.emit("The dam is ours!")
		Phase.LOST:
			Game.objective_changed.emit("The dam is breaking")


func objective_spot() -> Vector3:
	if phase != Phase.CREST:
		return Vector3.INF
	var best: ChargeTrolley = null
	for t in _live():
		if best == null or t.eta() < best.eta():
			best = t
	return best.global_position if best else DamLevel.DAM


func radio_speaker() -> String:
	return "enna"


func reinforce_active() -> bool:
	return phase == Phase.VALLEY


func reinforce_interval() -> Vector2:
	return Vector2(24, 34)


func who_may_come() -> Array:
	var who := super.who_may_come()
	who[1] += ["prisoner_a", "prisoner_b"]
	return who


func reinforce_mix() -> Array:
	return [1.0, 0.35, 0.3, 0.1, 0.15, 0.2, 0.12, 0.04]


func wave_interval() -> float:
	return 140.0


func wave_columns() -> int:
	return 2


func counter_officers() -> Array:
	return ["Captain Ruppert", "Major Edda Klamm", "Captain Fenn", "Major Zeller"]


func end_text(victory: bool) -> String:
	if victory:
		return "The turbines stand still. Down in the city the searchlights have gone out, and the loudspeakers with them."
	return "The dam has broken, and the water is on its way to the city... but nobody has to let it come to that. Try again." if blown > MAY_BLOW \
			else "The gates of the crest are shut again, and the order still stands... but not every worker obeys it. Try again."


func result_lines() -> Array:
	return [["Strongpoints taken", "%d / %d" % [outposts.filter(func(o): return o.team == Game.TEAM_REBEL).size(), POINTS.size()]],
		["Soldiers thrown over the edge", "%d" % swept], ["Charges stopped", "%d" % trolleys.filter(func(t): return not is_instance_valid(t) or t.done).size()]]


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


# --- the valley -----------------------------------------------------------------------------------------------

func _on_point_captured(o: Outpost) -> void:
	captured += 1
	if ended:
		return
	_set_objective()
	Game.add_morale(18.0, "%s taken!" % o.title)
	level.liberate_area(o.global_position, 40.0)
	civilians.liberate(o.global_position, 45.0)
	_spawn_allies(o.global_position, 3)
	day.target = maxf(day.target, 0.1 * captured)
	Sfx.play("crowd_cheer", null, -10.0, 1.0, 0.05)
	if not _paid.has(o.id):
		_paid[o.id] = true
		await _pay_off(o)
	else:
		_radio("%s is ours again. This time we keep it." % o.title)
	if not ended and phase == Phase.VALLEY and captured >= NEEDED:
		_open_crest()


## What a strongpoint sets going when it is freed for the first time.
func _pay_off(o: Outpost) -> void:
	match o.id:
		"station":
			_close_road(Vector3(-124, 0, 100))
			Sfx.event("train_whistle", Vector3(-124, 3, 104), -2.0)
			_drop_items(o.global_position + Vector3(0, 0, 4), ["ration", "ration", "supply"])
			_radio("The stationmaster has set every signal in the valley to red. Not one more troop train gets up here.")
		"sawmill":
			_drop_items(o.global_position + Vector3(0, 0, 4), ["supply", "banner", "supply"])
			_spawn_allies(o.global_position + Vector3(4, 0, 0), 4)
			_radio("The sawyers are with us. They say: strike the stacks of logs beside the roads, and mind your own feet!")
		"cableway":
			cable.start()
			Sfx.event("station_bell", DamLevel.CABLE_HOUSE + Vector3(0, 6, 0))
			_radio("My cableway! The first cabin is on its way down. The whole city wants to come up - I'll bring you as many as it holds.")
		"gravel":
			await _blast_the_pass()
		"switchyard":
			_cut_the_current()
		"camp":
			var men := _spawn_allies(o.global_position + Vector3(6, 0, 0), 9, ["prisoner_a", "prisoner_b"])
			for m in men:
				m.cheer()
			_radio("Six hundred of them carried the stones for this dam. Now they are carrying picks. They know every door in it.")


func _close_road(sp: Vector3) -> void:
	level.spawns = level.spawns.filter(func(s): return (s as Vector3).distance_to(sp) > 12.0)


func _drop_items(at: Vector3, kinds: Array) -> void:
	for i in kinds.size():
		var pk := Pickup.new()
		pk.kind = kinds[i]
		pk.life = 90.0
		units_root.add_child(pk)
		var p := at + Vector3((i - (kinds.size() - 1) * 0.5) * 2.2, 0, 0)
		pk.global_position = p if level.is_open(p) else at


## A cabin with comrades has come up.
func _on_cabin(_at: Vector3) -> void:
	if ended or phase >= Phase.BOSS:
		return
	var home: Outpost = null
	for o in outposts:
		if o.id == "cableway" and o.team == Game.TEAM_REBEL:
			home = o
	if home == null or Game.count_team(Game.TEAM_REBEL) > 40:
		return
	var men := _spawn_allies(DamLevel.CABLE_HOUSE + Vector3(4, 0, -8), 3)
	_guests += men.size()
	Sfx.event("station_bell", DamLevel.CABLE_HOUSE + Vector3(0, 6, 0), -4.0)
	if _guests <= 3 or _guests % 9 == 0:
		_radio("Another cabin is up. These three have come straight from their shift.")


## The quarrymen's last charge: the slope above the pass comes down.
func _blast_the_pass() -> void:
	_radio("The quarrymen have kept one charge back for years. It hangs under the slope above the pass road. Cover your ears!")
	_close_road(Vector3(124, 0, 0))
	_spawn_squad(Vector3(121, 0, 0), 9, [1.0, 0.3, 0.2], true)      # one more column is on its way
	await get_tree().create_timer(2.0, false).timeout
	if ended:
		return
	var blast := func(v: float, u: float, big: float):
		var p := slide.at(v, u)
		Fx.explosion(p, big)
		Sfx.play("explosion", p, 6.0, 0.7, 0.0)
	_later(0.35, blast.bind(0.05, -0.5, 1.6))
	_later(0.6, blast.bind(0.03, 0.55, 2.2))
	_later(0.9, slide.go)
	await _film("avalanche", 8.4, func(t: float):
		var s := t * 8.4
		var e := smoothstep(0.0, 1.0, t)
		var eye := Vector3(lerpf(91, 87, e), lerpf(3.2, 4.6, e), lerpf(2.6, 3.4, e))
		var aim := slide.at(0.1).lerp(slide.at(0.8), smoothstep(1.4, 5.6, s))      # down the slope with it
		return [eye, aim.lerp(Vector3(112, 3.0, 0), smoothstep(4.4, 7.0, s))],
		{0.4: func(): Game.shake(0.4), 2.6: func(): Game.shake(0.5), 4.6: func(): Game.shake(0.8), 5.8: func():
			Game.shake(1.0)
			Game.rumble(0.8, 1.0, 0.8)})
	if ended:
		return
	Game.add_morale(10.0, "The pass road is buried!")
	_radio("That was the pass! Whoever was marching on it won't be coming. Nobody else will either.")


## The switchyard: no current for the fences, the searchlights and the loudspeakers.
func _cut_the_current() -> void:
	Sfx.event("power_down", DamLevel.SWITCHYARD + Vector3(0, 3, 0))
	for p in [Vector3(-119, 4, -98), Vector3(-111, 4, -98), Vector3(-119, 4, -61)]:
		Arcs.strike(p, p + Vector3(randf_range(-2, 2), -2.6, 1.5), 1.4)
	fence.power_off()
	level.silence_speakers(Vector3.ZERO, 400.0)
	Game.add_morale(10.0, "The current is off!")
	_radio("Listen... the loudspeakers have stopped. The fences are dead too. You did that!")


## Five are free: the workers inside open both gates.
func _open_crest() -> void:
	phase = Phase.CREST
	_set_objective()
	day.target = 0.6
	_radio("Five of six! Stand back from the gates of the crest - our people are at the levers.")
	await get_tree().create_timer(2.6, false).timeout
	if ended:
		return
	MgNest.create(level, units_root, Vector3(-23, 0, -100), -90.0)
	MgNest.create(level, units_root, Vector3(23, 0, -100), 90.0)
	var near := DamLevel.GATES[0] if player.global_position.x < 0.0 else DamLevel.GATES[1]
	var s := signf(near.x)
	Sfx.event("gate_open", near + Vector3(0, 3, 0))
	map.open_crest(3.0)
	await _film("gates", 6.0, func(t: float):
		var e := smoothstep(0.0, 1.0, t)
		return [near + Vector3(s * lerpf(17, 11, e), lerpf(2.6, 5.4, e), lerpf(6, 3, e)), near + Vector3(-s * lerpf(4, 26, e), lerpf(3.6, 2.0, e), -1)],
		{3.0: func(): Sfx.event("gate_slam", near + Vector3(0, 2, 0))})
	if ended:
		return
	Game.say("The gates are open. Storm the crest!", Game.COL_GOLD)
	Game.talk("strahl", "Nightfall. I repeat: Nightfall. Charges to the shafts, from both ends.", "broadcast")
	_crest_t = 0.0


# --- the crest ------------------------------------------------------------------------------------------------

func _live() -> Array:
	return trolleys.filter(func(t): return is_instance_valid(t) and not t.done and not t.exploded)


func _crest_tick(delta: float) -> void:
	if phase != Phase.CREST or not map.crest_open or Game.cinematic:
		return
	_crest_t += delta
	if _wave < 0:
		var there := Game.heroes().any(func(h): return h.global_position.z < -91.0 and absf(h.global_position.x) < 53.0)
		if there or _crest_t > 45.0:
			_next_wave()
		return
	if not _live().is_empty():
		_next_t = 5.0
		return
	_next_t -= delta
	if _next_t > 0.0:
		return
	if _wave + 1 < WAVES.size():
		_next_wave()
	else:
		_wave = 99
		_start_boss()


func _next_wave() -> void:
	_wave += 1
	_next_t = 5.0
	var sides: Array = WAVES[_wave]
	if sides[0] == "near":
		sides = ["west" if player.global_position.x < 0.0 else "east"]
	for s: String in sides:
		var pace := (0.62 + 0.07 * _wave) * lerpf(0.86, 1.14, clampf((Game.difficulty - 0.78) / 0.8, 0.0, 1.0))
		var t := ChargeTrolley.send(level, units_root, DOORS[s], SHAFTS[s], pace, s)
		t.defused.connect(_on_stopped)
		t.blown.connect(_on_blown)
		trolleys.append(t)
		var at: Vector3 = DOORS[s]
		_spawn_squad(at + Vector3(0, 0, 5), 5 + _wave, [0.6, 0.25, 0.8, 0.1, 0.3], true)
		Sfx.event("gate_open", at + Vector3(0, 2, -2), -4.0)
	_set_objective()
	match _wave:
		0:
			_radio("There! A trolley, full of dynamite, and it is rolling for the shaft! Get beside it, it stops - then cut the wires!")
			Game.say("Stop the trolley: stand beside it", Game.COL_GOLD)
		1:
			_radio("Two of them, one from each end! You can't be in both places... but there are two of you." if Game.partner else "Two of them, one from each end! Take the nearer one, then run!")
		2:
			_radio("The last two. They are running faster now. Don't let them through!")


func _on_stopped(c: PlantedCharge) -> void:
	if ended:
		return
	var who: String = Game.partner.display_name if Game.partner and player.global_position.distance_to(c.global_position) > PlantedCharge.RADIUS + 0.6 else ""
	Game.add_morale(6.0, "Charge stopped" if who == "" else "%s has stopped a charge" % who)


func _on_blown(_t: ChargeTrolley) -> void:
	if ended:
		return
	blown += 1
	Game.shake(1.2)
	Game.rumble(1.0, 1.0, 1.2)
	Sfx.event("ice_crack", DamLevel.DAM)
	Water.fountain(DamLevel.DAM + Vector3(0, -2.0, 14.0), 9.0)
	if blown > MAY_BLOW:
		_dam_breaks()
		return
	Game.add_morale(-15.0, "A shaft has gone up!")
	Game.say("A shaft has gone up. The dam will not stand another!", Game.COL_BAD)
	_radio("I can feel it in my feet, all the way over here! It is holding... it will not hold a second time.")


## The second shaft: the dam gives way.
func _dam_breaks() -> void:
	phase = Phase.LOST
	Sfx.event("avalanche", DamLevel.DAM)
	for i in 5:
		_later(0.5 * i, func():
			Fx.explosion(DamLevel.DAM + Vector3(randf_range(-16, 16), 0.5, randf_range(-6, 10)), 1.8)
			Game.shake(0.9))
	super._on_player_died(player)


## The trolleys are the second fighter's business too: they take the one the hero is not at.
func errands(_who: Player, hero: Player) -> Array:
	var out := []
	for t: ChargeTrolley in _live():
		var other := _live().size() > 1 or hero.flat_to(t.global_position).length() > 22.0
		if other:
			out.append({"at": t.global_position, "w": 84.0, "span": 7.0, "stand": true, "apart": 7.0, "about": "stops the %sern charge" % t.side})
	return out


# --- the man who built it ---------------------------------------------------------------------------------------

func _start_boss() -> void:
	phase = Phase.BOSS
	_set_objective()
	Game.add_morale(15.0, "The charges are stopped!")
	_radio("That was the last one! The dam is standing. Now for him - he's up there, by the big wheel.")
	await get_tree().create_timer(3.4, false).timeout
	if ended:
		return
	var at := map.wheel.global_position * Vector3(1, 0, 1) + Vector3(1.04, 0, 0.165)     # his left hand lies on the wheel (tools/moves_strahl.py, WHEEL)
	_spawn_boss("strahl" if Boss.INFO.has("strahl") else "vorn", at)
	_spawn_squad(Vector3(-14, 0, -106), 5, [0.6, 0.2, 1.0], false)
	_spawn_squad(Vector3(14, 0, -106), 5, [1.0, 0.3, 0.5], false)
	if not Game.skip_cutscenes:
		if cine.has_method("wheel_entrance"):
			await cine.call("wheel_entrance", boss, map.wheel, Vector3.BACK)
		else:
			await cine.boss_entrance(boss)
		if ended or not is_instance_valid(boss):
			return
	boss.alert()
	Game.focus_changed.emit(boss)
	audio.set_mode("boss")
	_to_boss("You built it to keep the water back. So let it.")


func _on_boss_phase(e: Enemy, p: int) -> void:
	if ended:
		return
	if p == 1:
		Game.talk("strahl", "Concrete does not feel. Water does not feel. Why should I?")
		_radio("He's driving that lance into the ground! When the circles run out from it, roll through them!")
		_spawn_squad(e.global_position + Vector3(-9, 0, 8), 6, [1.0, 0.2, 0.6, 0.1], true)
	else:
		day.target = 1.0
		Game.talk("strahl", "Then I shall take the whole current upon myself. All of it!")
		_radio("Watch the ground! Where it glows blue, it strikes. When he has burnt himself out, he's yours!")
		_spawn_squad(e.global_position + Vector3(9, 0, 8), 6, [1.0, 0.3, 0.4, 0.1], true)
	Game.focus_changed.emit(e)


func _on_boss_died(_u: Unit) -> void:
	if ended:
		return
	phase = Phase.WON
	_update_bonus()
	level.liberate_everything()
	if finisher.just_shown():
		await get_tree().create_timer(0.6, false).timeout
	await _lights_out()
	stage_won("Chief Engineer Strahl has fallen!", "Did you see it? Not one lamp left in the whole of Kaldor. Tonight they won't see us coming.")


## The turbines run down. From the terrace one sees the lamps of the city, far down in the plain, go out quarter by quarter.
func _lights_out() -> void:
	day.set_now(1.0)
	Sfx.event("power_down", DamLevel.DAM)
	map.valley.dry_up(4.0)
	for s: AudioStreamPlayer3D in _waters:
		create_tween().tween_property(s, "volume_db", -60.0, 6.0).set_ease(Tween.EASE_IN)
	var dark := func():
		map.set_meta("blackout", true)              # (Backdrop: the quarters of the city, one after the other)
		for l: OmniLight3D in map.lamp_lights:
			if is_instance_valid(l):
				l.visible = false
	await _film("lights_out", 9.8, func(t: float):
		var s := t * 9.8
		if s < 3.2:
			var e := smoothstep(0.0, 3.2, s)
			return [Vector3(lerpf(20, 16, e), lerpf(4, 2, e), -38), Vector3(0, lerpf(-12, -16, e), -86)]
		var e := smoothstep(3.2, 9.8, s)
		return [Vector3(lerpf(9, 4, e), lerpf(13.0, 15.5, e), lerpf(66, 72, e)), Vector3(lerpf(11, 8, e), lerpf(8.0, 9.6, e), 180)],
		{0.2: func(): Sfx.event("sluice_open", DamLevel.DAM), 3.2: func(): day.set_now(1.45), 5.0: dark, 5.1: func(): Sfx.event("arc_big", null, -12.0),
		7.4: func(): Sfx.event("arc_big", null, -18.0)})
	day.set_now(1.1)
	if not map.has_meta("blackout"):
		dark.call()


func _on_player_died(u: Unit) -> void:
	if not ended:
		phase = Phase.LOST
	super._on_player_died(u)


# --- every frame --------------------------------------------------------------------------------------------------

func _air(delta: float) -> void:
	_crow_t -= delta
	if _crow_t <= 0.0:
		_crow_t = randf_range(14.0, 34.0)
		var p := player.global_position + Vector3(randf_range(-40, 40), randf_range(10, 20), randf_range(-40, 10))
		Sfx.event("crow", p)
	_bell_t -= delta
	if _bell_t <= 0.0:
		_bell_t = randf_range(80.0, 130.0)
		if phase == Phase.VALLEY:
			Sfx.event("church_bell_far", Vector3(20, 14, 51))


func _stage_tick(delta: float) -> void:
	_crest_tick(delta)
	_air(delta)
	_ev -= delta
	if _ev > 0.0:
		return
	_ev = 0.5
	if _duel_state == 0 and phase == Phase.VALLEY and captured >= 1 and is_instance_valid(player) and player.global_position.distance_to(DUEL_AT) < 21.0:
		_start_duel()
	_update_bonus()


func _start_duel() -> void:
	_duel_state = 1
	var d := _spawn_named(Enemy.Kind.DUELIST, DUEL_AT + Vector3(0, 0, -5), "Captain Irina Dorn")
	d.aggro = true
	_duel = Duel.challenge(self, units_root, d, DUEL_AT, 60.0, 8.0)
	_duel.finished.connect(func(w: bool): _duel_state = 2 if w else 3)


## A soldier has gone over an edge for good (Unit).
func went_under(u: Unit) -> void:
	if u.team != Game.TEAM_REGIME or ended:
		return
	swept += 1
	if swept == 1:
		Game.say("OVER THE EDGE!", Game.COL_GOLD)
	elif swept == 6:
		_radio("It is fifty-six metres down there. I measured it for the cableway. Send them all down!")
	elif swept == OVER:
		Game.add_morale(12.0, "%d soldiers over the edge!" % OVER)


func _update_bonus() -> void:
	bonus[0][1] = swept >= OVER
	bonus[1][1] = _duel_state == 2
	bonus[2][1] = phase in [Phase.BOSS, Phase.WON] and blown == 0


func event_lines() -> PackedStringArray:
	var out := PackedStringArray()
	if ended:
		return out
	if _duel_state == 1 and is_instance_valid(_duel):
		out.append(_duel.event_line())
	for t: ChargeTrolley in _live():
		var name := "%s CHARGE" % t.side.to_upper()
		if t.progress > 0.0:
			out.append("%s  -  cutting the wires  %d %%" % [name, int(100.0 * t.progress)])
		elif t.at_shaft:
			out.append("%s  -  AT THE SHAFT  -  blows in %d s" % [name, t.eta()])
		else:
			out.append("%s  -  %d s to the shaft" % [name, t.eta()])
	return out


func map_markers() -> Array:
	var out: Array = []
	for t in _live():
		out.append([t.global_position, Color(1.0, 0.35, 0.25)])
	if _duel_state == 1:
		out.append([DUEL_AT, Color(1.0, 0.75, 0.3)])
	return out
