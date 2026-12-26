extends BattleBase
## Stage 3: Radio Kaldor, at dusk. Fight up the Boulevard of Unity and take the two relay stations and
## the three strongpoints that cover them (the Old Arcades, the Press House and the Tram Depot - which
## also stops the armoured tram), then hold the plaza in front of the broadcasting house while Dana puts
## Ilya's call to rise on the air and the Iron Guard storms in over the Mast Field. Colonel Kreutz, the
## Iron Guard's champion, answers the broadcast himself - with a duel.

enum Phase { RELAYS, HOLD, BOSS, WON, LOST }

const RELAYS := [
	{"id": "relay_w", "name": "West Relay", "pos": RadioLevel.RELAY_W, "commander": "Signals Major Oster",
		"kind": "checkpoint"},
	{"id": "relay_e", "name": "East Relay", "pos": RadioLevel.RELAY_E, "commander": "Captain Wendt", "kind": "camp"},
	{"id": "arcades", "name": "Old Arcades", "pos": RadioLevel.ARCADES, "commander": "Lieutenant Sobel",
		"kind": "camp"},
	{"id": "press", "name": "Press House", "pos": RadioLevel.PRESS, "commander": "Censor Grau",
		"kind": "checkpoint"},
	{"id": "depot", "name": "Tram Depot", "pos": RadioLevel.DEPOT, "commander": "Captain Lorenz",
		"kind": "barracks"},
]
const SQUADS := [
	# position, size, mix (grunt, rifle, shield, flamer, riot, dog)
	[Vector3(0, 0, 40), 8, [1.0, 0.2, 0.1]],
	[Vector3(0, 0, 24), 9, [1.0, 0.3, 0.2, 0.0, 0.2]],
	[Vector3(0, 0, 6), 10, [1.0, 0.3, 0.3, 0.0, 0.3]],
	[Vector3(-30, 0, 7), 8, [1.0, 0.3, 0.2, 0.0, 0.0, 0.3]],
	[Vector3(28, 0, 6), 8, [1.0, 0.3, 0.2, 0.1]],
	[Vector3(60, 0, 7), 7, [1.0, 0.3, 0.2]],
	[Vector3(0, 0, -12), 10, [0.8, 0.3, 0.4, 0.1, 0.4]],
	[Vector3(-20, 0, -28), 8, [1.0, 0.3, 0.3, 0.0, 0.3]],
	[Vector3(20, 0, -28), 8, [1.0, 0.3, 0.3, 0.0, 0.3, 0.2, 0.25]],
	[Vector3(0, 0, -46), 10, [0.6, 0.3, 0.5, 0.0, 0.6]],
	[Vector3(-58, 0, -28), 7, [1.0, 0.4, 0.2]],
	[Vector3(29, 0, 34), 6, [1.0, 0.3, 0.0, 0.0, 0.0, 0.4]],
	# the Old Arcades and the arcade lane
	[Vector3(-50, 0, 54), 10, [1.0, 0.2, 0.1]],
	[Vector3(-110, 0, 48), 10, [1.0, 0.2, 0.1, 0.0, 0.2]],
	[Vector3(-90, 0, 7), 12, [1.0, 0.2, 0.2, 0.0, 0.0, 0.0, 0.25]],
	# the Press House and the ring road
	[Vector3(-96, 0, -28), 10, [1.0, 0.3, 0.2]],
	[Vector3(-100, 0, -84), 10, [1.0, 0.2, 0.2, 0.1]],
	[Vector3(-40, 0, -84), 10, [1.0, 0.2, 0.3]],
	[Vector3(40, 0, -84), 10, [1.0, 0.2, 0.3]],
	# the Tram Depot, the mast road and the depot lane
	[Vector3(90, 0, 7), 12, [1.0, 0.2, 0.1, 0.0, 0.2]],
	[Vector3(56, 0, 44), 10, [1.0, 0.2, 0.1]],
	[Vector3(78, 0, -40), 10, [1.0, 0.3, 0.2, 0.0, 0.0, 0.0, 0.25]],
	[Vector3(100, 0, -28), 10, [1.0, 0.2, 0.2, 0.0, 0.3]],
	# the Mast Field
	[Vector3(-30, 0, -112), 12, [1.0, 0.3, 0.3]],
	[Vector3(30, 0, -112), 12, [1.0, 0.3, 0.3, 0.1]],
	# the mounted police: the boulevard and the Mast Field
	[Vector3(0, 0, 30), 3, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
	[Vector3(-30, 0, -112), 2, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
]
const HOLD_TIME := 120.0
const HOLD_R := 9.0
const DUEL_AT := Vector3(0, 0, -44)
const WAVES := [
	# seconds into the broadcast, entrance, size, mix: columns march on the transmitter from every side,
	# the heaviest over the Mast Field behind the broadcasting house
	[2.0, Vector3(-40, 0, -130), 14, [1.0, 0.2, 0.2, 0.0, 0.3]],
	[8.0, Vector3(120, 0, -28), 12, [1.0, 0.3, 0.3, 0.0, 0.4]],
	[16.0, Vector3(40, 0, -130), 14, [1.0, 0.3, 0.3, 0.1, 0.5]],
	[24.0, Vector3(-120, 0, -84), 12, [1.0, 0.2, 0.2, 0.0, 0.3]],
	[32.0, Vector3(-40, 0, -130), 14, [0.6, 0.2, 0.4, 0.0, 0.8, 0.3]],
	[42.0, Vector3(120, 0, -84), 12, [1.0, 0.4, 0.4, 0.2, 0.4]],
	[52.0, Vector3(40, 0, -130), 16, [1.0, 0.2, 0.2, 0.0, 0.3]],
	[62.0, Vector3(-120, 0, -28), 12, [0.8, 0.3, 0.6, 0.1, 0.6, 0.3]],
	[72.0, Vector3(-40, 0, -130), 16, [1.0, 0.2, 0.3, 0.1, 0.4]],
	[82.0, Vector3(120, 0, -28), 12, [0.6, 0.3, 0.6, 0.2, 0.8]],
	[92.0, Vector3(40, 0, -130), 16, [1.0, 0.2, 0.3, 0.1, 0.4]],
	[102.0, Vector3(-120, 0, -84), 14, [0.8, 0.3, 0.5, 0.1, 0.6]],
	[110.0, Vector3(-40, 0, -130), 14, [1.0, 0.3, 0.3, 0.1, 0.5]],
]

var dana: Ally
var _dana_state := 0           # 0 not here yet, 1 at the transmitter, 2 fallen
var broadcast := 0.0           # seconds of the broadcast sent
var _blocked := false
var _wave := 0
var _duel: Duel
var _duel_state := 0           # 0 none, 1 running, 2 won, 3 left the ring
var _billboards_total := 0
var _ev := 0.0
var _hum: Node


func stage_key() -> String:
	return "radio"


func _make_level() -> Level:
	return RadioLevel.new()


func _start_time() -> float:
	return 0.04   # the sun is going down over the boulevard


## A golden evening: a strong low gold sun down the boulevard, warm dust in the air.
func _mood() -> Dictionary:
	return {"sun": Color(1.08, 0.92, 0.66), "sun_energy": 1.2, "fog": Color(0.7, 0.52, 0.34), "fog_mix": 0.65,
		"fog_density": 0.8, "horizon": Color(1.0, 0.66, 0.34), "sky_top": Color(0.16, 0.2, 0.38), "sky_mix": 0.5,
		"shadows": Color(0.98, 0.96, 1.02), "highlights": Color(1.1, 0.99, 0.82), "saturation": 1.1,
		"contrast": 1.07, "skies": [[0.0, "evening"], [0.3, "evening"]]}


func _start_allies() -> int:
	return 6


func _fire_spots() -> Array:
	return [Vector3(-5, 0, 20), Vector3(60, 0, -28)]


func _burning_spots() -> Array:
	return [Vector3(-50, 0, -28)]


## Open boulevards; the plaza before the broadcasting house and the Old Arcades are enclosed and hum.
func _ambience() -> void:
	Sfx.play_ambience("ambience_battle", -14.0)
	Sfx.set_space("street", "broadcast", [
		{"rect": RadioLevel.R_OPEN[1], "loops": {"radio_hall_loop": -16.0, "wind_city_loop": -25.0}},   # radio plaza
		{"rect": RadioLevel.R_OPEN[13], "send": 0.34, "loops": {"wind_city_loop": -27.0}},              # the arcades
	], {"city_night_loop": -20.0, "wind_city_loop": -19.0, "battle_distant_loop": -24.0})


func _setup_stage() -> void:
	# a machine-gun nest on the broadcasting house plaza, aimed down the boulevard.
	# Flank it: the gunner is open from the sides and the back.
	MgNest.create(level, units_root, Vector3(0, 0, -44), 0.0)
	audio.use_tracks("", "music_battle2")
	for b in RELAYS:
		var o := Outpost.new().setup(b, units_root)
		add_child(o)
		o.captured.connect(_on_relay_captured)
		outposts.append(o)
	for s in SQUADS:
		queue_squad(s[0], s[1], s[2])
	wake_squads()
	_spawn_named(Enemy.Kind.OFFICER, Vector3(0, 0, -50), "Major Ilona Brandt")
	for d in level.destructibles:
		if d.kind == "billboard":
			_billboards_total += 1
	civilians.scatter([Vector3(-20, 0, 60), Vector3(20, 0, 56), Vector3(-8, 0, 30), Vector3(8, 0, -6),
		Vector3(-40, 0, 7), Vector3(40, 0, 7), Vector3(-29, 0, -10), Vector3(29, 0, 30), Vector3(0, 0, -30),
		Vector3(-60, 0, -28), Vector3(60, 0, -28), Vector3(-100, 0, 40), Vector3(-80, 0, 60), Vector3(-50, 0, 54),
		Vector3(56, 0, 44), Vector3(100, 0, 7), Vector3(-100, 0, -28), Vector3(-90, 0, -84)], 56)
	civilians.crowd([Vector3(-16, 0, 66), Vector3(16, 0, 66)], 10)
	bonus = [["Tear down every propaganda billboard", false], ["Dana survives the broadcast", false],
		["Beat Kreutz without leaving the ring", false]]


func intro_done() -> void:
	audio.set_mode("auto")
	Sfx.event("rebel_cheer", null, -2.0)
	_first_words()
	_radio("Dana here. The broadcasting house only goes out to the city through its two relay stations.")
	_radio("Take both relays - and the Arcades, the Press House and the Tram Depot that guard them. Then I can get Ilya's broadcast on the air.")
	Game.say("Take the relay stations of Radio Kaldor and the strongpoints round them.", Game.COL_GOLD)


func intro_data() -> Dictionary:
	return {"pts": [Vector3(-20, 50, -150), Vector3(30, 40, -110), Vector3(20, 30, -70), Vector3(80, 26, -20),
			Vector3(60, 20, 30), Vector3(-14, 20, -36), Vector3(-70, 18, 10), Vector3(-55, 17, 56),
			Vector3(-14, 10, 40)], "side": -1.0,
		"looks": [RadioLevel.RADIO_HOUSE + Vector3(0, 14, 0), RadioLevel.MAST + Vector3(0, 20, 0),
			RadioLevel.RADIO_HOUSE + Vector3(0, 8, 0), RadioLevel.DEPOT + Vector3(0, 2, 0), Vector3(0, 2, 7),
			Vector3(0, 4, -40), RadioLevel.ARCADES + Vector3(0, 2, 0), Vector3(-20, 2, 54), Vector3(0, 2, 56)],
		"title": "RADIO KALDOR", "subtitle": "Boulevard of Unity  -  dusk",
		"lines": [["kreutz", "This is Radio Kaldor. The disturbances at the ironworks and Blackwater are over.", "broadcast"],
			["kreutz", "Remain calm. Remain indoors. The Iron Guard has the city in hand.", "broadcast"]],
		"broadcast": true, "duration": 24.0}


func _set_objective() -> void:
	match phase:
		Phase.RELAYS:
			Game.objective_changed.emit("Take the relay stations and their strongpoints  (%d/%d)" % [captured,
					RELAYS.size()])
		Phase.HOLD:
			Game.objective_changed.emit("Hold the plaza - keep soldiers away from the transmitter  (%d %%)" %
					int(100.0 * broadcast / HOLD_TIME))
		Phase.BOSS:
			Game.objective_changed.emit("Defeat Colonel Kreutz")
		Phase.WON:
			Game.objective_changed.emit("Kaldor hears the call!")
		Phase.LOST:
			Game.objective_changed.emit("The uprising has been crushed")


func radio_speaker() -> String:
	return "dana"


func reinforce_active() -> bool:
	return phase == Phase.RELAYS


func reinforce_mix() -> Array:
	return [1.0, 0.35, 0.3, 0.1, 0.4, 0.2, 0.1, 0.04]


func end_text(victory: bool) -> String:
	return "Radio Kaldor calls the city to rise - and tonight, all of Kaldor is listening." if victory \
			else "The transmitter has gone silent... but somewhere, someone is still listening. Try again."


func result_lines() -> Array:
	return [["Relays and strongpoints taken", "%d / %d" % [captured, RELAYS.size()]],
		["Broadcast sent", "%d %%" % int(100.0 * broadcast / HOLD_TIME)],
		["Billboards torn down", "%d / %d" % [_billboards_down(), _billboards_total]]]


# --- mission flow -----------------------------------------------------------------------------------------------

func _on_relay_captured(o: Outpost) -> void:
	captured += 1
	if ended:
		return
	_set_objective()
	Game.add_morale(18.0, "%s taken!" % o.title)
	level.liberate_area(o.global_position, 40.0)
	civilians.liberate(o.global_position, 45.0)
	_spawn_allies(o.global_position, 3)
	day.target = 0.24 * captured / RELAYS.size()
	Sfx.play("crowd_cheer", null, -10.0, 1.0, 0.05)
	if o.id == "depot" and is_instance_valid(level.train):
		level.train.stop()
		_radio("The depot crew have cut the power - their armoured tram is stuck where it stands!")
	if captured >= RELAYS.size():
		_start_hold()
	elif captured == RELAYS.size() - 1:
		_radio("%s is ours! One more and the transmitter reaches the whole city." % o.title)
	else:
		_radio("%s is ours! %d to go." % [o.title, RELAYS.size() - captured])


func _start_hold() -> void:
	phase = Phase.HOLD
	_set_objective()
	day.target = 0.3
	_radio("The relays are ours! I'm going into the broadcasting house - keep them off the transmitter!")
	await get_tree().create_timer(2.0, false).timeout
	if ended:
		return
	dana = Ally.new()
	dana.model_name = "rebel_b"
	dana.size_spread = 0.0
	dana.display_name = "Dana Vell"
	dana.named = true
	dana.max_hp = 1300.0
	dana.damage = 28.0
	dana.guard_home = true
	dana.position = RadioLevel.TRANSMIT + Vector3(0, 0, -2)
	units_root.add_child(dana)
	dana.make_vip()   # the rebels nearby step in for her
	dana.home = RadioLevel.TRANSMIT + Vector3(0, 0, -2)
	dana.guard_dir = Vector3(0, 0, 1)
	dana.died.connect(func(_u):
		_dana_state = 2
		Game.add_morale(-15.0, "Dana has fallen!")
		Game.say("Dana has fallen! Stand at the transmitter yourself!", Game.COL_BAD))
	_dana_state = 1
	for a in _spawn_allies(RadioLevel.TRANSMIT + Vector3(0, 0, 4), 4):
		a.guard_home = true
		a.home = a.global_position
	Sfx.play("radio_on", null, -4.0, 1.0, 0.0)
	_hum = Sfx.loop3d(level, "radio_static_loop", -12.0, 30.0, 6.0)
	if _hum is Node3D:
		(_hum as Node3D).position = RadioLevel.TRANSMIT + Vector3(0, 3, -3)
	Game.say("Hold the plaza! The broadcast only runs while no soldier is near the transmitter.", Game.COL_GOLD)


## Whoever is in the ring round the transmitter keeps the broadcast from running: somebody has to be able to get at him.
func wanted() -> Array:
	return super.wanted() + (Game.units_near(RadioLevel.TRANSMIT, HOLD_R, Game.TEAM_REGIME) if phase == Phase.HOLD and _blocked else [])


## While the broadcast runs the ring round the transmitter has to stay clear.
func errands(_who: Player, _hero: Player) -> Array:
	if phase != Phase.HOLD or _dana_state == 0:
		return []
	var n := Game.units_near(RadioLevel.TRANSMIT, HOLD_R + 3.0, Game.TEAM_REGIME).size()
	return [{"at": RadioLevel.TRANSMIT, "w": 58.0 + minf(n, 8) * 3.0, "span": HOLD_R + 5.0, "apart": 7.0, "about": "holds the transmitter"}]


func _hold_tick(delta: float) -> void:
	if phase != Phase.HOLD or _dana_state == 0:
		return
	# who is at the transmitter: no soldier may be close; without Dana the hero has to work it
	var enemies := 0
	for u in Game.units_near(RadioLevel.TRANSMIT, HOLD_R, Game.TEAM_REGIME):
		if not u.dead and u.ground_y < 1.0:
			enemies += 1
	var operator := _dana_state == 1 or (is_instance_valid(player) and
			player.global_position.distance_to(RadioLevel.TRANSMIT) < 6.0)
	_blocked = enemies > 0 or not operator
	if not _blocked:
		var before := broadcast
		broadcast = minf(broadcast + delta, HOLD_TIME)
		for m in [0.25, 0.5, 0.75]:
			if before < HOLD_TIME * m and broadcast >= HOLD_TIME * m:
				_broadcast_line(int(m * 4.0))
	while _wave < WAVES.size() and broadcast + 0.001 >= float(WAVES[_wave][0]):
		var w: Array = WAVES[_wave]
		var n := mini(int(w[2]), enemy_room())
		if n >= 4:
			march(w[1], n, w[3], RadioLevel.TRANSMIT + Vector3(0, 0, 4))
		if _wave == 2:
			_spawn_named(Enemy.Kind.OFFICER, w[1], "Captain Feliks Durm").home = RadioLevel.TRANSMIT
		_wave += 1
		if _wave % 2 == 0:
			Sfx.play("whistle", null, -8.0, 1.0, 0.0)
			Game.say("More soldiers are marching on the broadcasting house - %s!" % (
				"over the Mast Field" if (w[1] as Vector3).z < -100.0 else "along the streets"), Game.COL_BAD)
	if broadcast >= HOLD_TIME:
		_broadcast_done()


func _broadcast_line(i: int) -> void:
	match i:
		1:
			Game.talk("ilya", "People of Kaldor. This is Ilya Sorn, free again - and speaking to you from Radio Kaldor.",
					"radio")
		2:
			Game.talk("ilya", "The ironworks are ours. Blackwater is empty. The Directorate is not as strong as it says.",
					"radio")
		3:
			Game.talk("ilya", "Tonight, open your doors. Take to the streets. Kaldor belongs to those who live in it!",
					"radio")


func _broadcast_done() -> void:
	phase = Phase.BOSS
	_set_objective()
	Sfx.play("crowd_cheer", null, -4.0, 1.0, 0.0)
	Game.add_morale(20.0, "The broadcast is on the air!")
	civilians.celebrate()
	level.silence_speakers(RadioLevel.TRANSMIT, 200.0)
	if is_instance_valid(_hum):
		_hum.queue_free()
	_radio("We're on the air! The whole city heard it - listen to them in the streets!")
	await get_tree().create_timer(3.0, false).timeout
	if ended:
		return
	_start_boss()


func _start_boss() -> void:
	_spawn_boss("kreutz", DUEL_AT + Vector3(0, 0, -6))
	# Dana and the plaza guard step back: this fight is the hero's alone
	for a in Game.units_near(DUEL_AT, 16.0, Game.TEAM_REBEL):
		if a is Ally:
			a.guard_home = true
			a.home = DUEL_AT + Vector3(signf(a.global_position.x + 0.01) * 20.0, 0, randf_range(-8, 2))
	if not Game.skip_cutscenes:
		await cine.boss_entrance(boss)
		if ended or not is_instance_valid(boss):
			return
	boss.alert()
	if is_instance_valid(player) and player.global_position.distance_to(DUEL_AT) > 9.0:
		player.global_position = DUEL_AT + Vector3(0, 0, 7)
		if duo:
			duo.gather()
	_duel_state = 1
	_duel = Duel.challenge(self, units_root, boss, DUEL_AT, 0.0, 11.0)
	_duel.finished.connect(func(w: bool):
		if _duel_state == 1:
			_duel_state = 2 if w else 3)
	Game.focus_changed.emit(boss)
	audio.set_mode("boss")
	_to_boss("You've had the airwaves for twenty years, Kreutz. Now it's our turn.")


## The duel is the hero's alone - until Kreutz calls in his riot squad, or the duel is over: then the
## camps send their fighters too.
func boss_aid_ready() -> bool:
	return _duel_state != 1 or (is_instance_valid(boss) and boss.boss_phase >= 1)


func _on_boss_phase(e: Enemy, p: int) -> void:
	if ended:
		return
	if p == 1:
		Game.talk("kreutz", "Enough fencing. Riot squad - break up this rabble!")
		var sq := _spawn_squad(e.global_position + Vector3(-16, 0, 10), 6, [0.3, 0.0, 0.3, 0.0, 1.0], true)
		sq.append_array(_spawn_squad(e.global_position + Vector3(16, 0, 10), 6, [0.3, 0.0, 0.3, 0.0, 1.0], true))
	else:
		Game.talk("kreutz", "Twenty years undefeated... I will NOT lose to street trash!")
		_radio("He's getting desperate - watch for those lunges!")
	Game.focus_changed.emit(e)


func _on_boss_died(_u: Unit) -> void:
	if ended:
		return
	if _duel_state == 1:
		_duel_state = 2   # he fell inside the ring (the duel itself hears of it a moment later)
	phase = Phase.WON
	_update_bonus()
	level.liberate_everything()
	stage_won("Colonel Kreutz has fallen!", "Radio Kaldor is free, and the whole city has heard us!")


func _on_player_died(u: Unit) -> void:
	if not ended:
		phase = Phase.LOST
	super._on_player_died(u)


func _billboards_down() -> int:
	var n := 0
	for d in level.destructibles:
		if d.kind == "billboard" and not d.standing():
			n += 1
	return n


func _stage_tick(delta: float) -> void:
	_hold_tick(delta)
	_ev -= delta
	if _ev > 0.0:
		return
	_ev = 0.5
	if phase == Phase.HOLD:
		_set_objective()
	_update_bonus()


func _update_bonus() -> void:
	bonus[0][1] = _billboards_total > 0 and _billboards_down() >= _billboards_total
	bonus[1][1] = phase >= Phase.BOSS and _dana_state == 1 and is_instance_valid(dana) and not dana.dead
	bonus[2][1] = _duel_state == 2


func event_lines() -> PackedStringArray:
	var out := PackedStringArray()
	if ended:
		return out
	if phase == Phase.HOLD and _dana_state > 0:
		var pct := int(100.0 * broadcast / HOLD_TIME)
		var bar := "|".repeat(pct / 5) + ".".repeat(20 - pct / 5)
		if _blocked:
			out.append("BROADCAST  [%s]  %d %%  -  INTERRUPTED: %s" % [bar, pct,
					"clear the transmitter!" if _dana_state == 1 else "stand at the transmitter!"])
		else:
			out.append("BROADCAST  [%s]  %d %%  -  on the air" % [bar, pct])
		if _dana_state == 1 and is_instance_valid(dana) and dana.hp < dana.max_hp * 0.5:
			out.append("PROTECT DANA  -  her health %d %%" % int(100.0 * dana.hp / dana.max_hp))
	if _duel_state == 1 and is_instance_valid(_duel):
		out.append(_duel.event_line())
	return out


func map_markers() -> Array:
	var out: Array = []
	if phase == Phase.HOLD:
		out.append([RadioLevel.TRANSMIT, Color(1.0, 0.85, 0.3) if not _blocked else Color(1.0, 0.3, 0.2)])
	if _dana_state == 1 and is_instance_valid(dana):
		out.append([dana.global_position, Color(0.4, 1.0, 0.5)])
	if _duel_state == 1:
		out.append([DUEL_AT, Color(1.0, 0.75, 0.3)])
	return out
