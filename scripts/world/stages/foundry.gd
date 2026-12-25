extends BattleBase
## Stage 1: The Foundry. The morning before the uprising. Liberate the six workshops of the
## ironworks (the workers rise with you), deal with the spotter balloon and its mortars, accept a
## duel at the crossing, stop the sappers from blowing up the blast furnace while the garrison's relief
## columns pour in through the Ore Yard behind it, and defeat Overseer Brask.

enum Phase { WORKSHOPS, SAPPERS, BOSS, WON, LOST }

const WORKSHOPS := [
	{"id": "mill", "name": "Rolling Mill", "pos": FoundryLevel.MILL, "commander": "Foreman Kassel", "kind": "camp"},
	{"id": "cast", "name": "Casting Shop", "pos": FoundryLevel.CAST, "commander": "Foreman Adler",
		"kind": "checkpoint"},
	{"id": "yard", "name": "Rail Yard", "pos": FoundryLevel.YARD, "commander": "Captain Rusk", "kind": "barracks"},
	{"id": "coke", "name": "Coke Ovens", "pos": FoundryLevel.COKE, "commander": "Foreman Grell",
		"kind": "checkpoint"},
	{"id": "ore", "name": "Ore Yard", "pos": FoundryLevel.ORE, "commander": "Major Halder", "kind": "barracks"},
	{"id": "quarter", "name": "Workers' Quarter", "pos": FoundryLevel.QUARTER, "commander": "Overseer Dask",
		"kind": "camp"},
]
const SQUADS := [
	# position, size, mix (grunt, rifle, shield, flamer, riot, dog)
	[Vector3(0, 0, 40), 8, [1.0, 0.2, 0.0]],
	[Vector3(0, 0, 20), 10, [1.0, 0.3, 0.2]],
	[Vector3(-25, 0, 9), 9, [1.0, 0.3, 0.2, 0.0, 0.0, 0.3]],
	[Vector3(25, 0, 9), 9, [1.0, 0.3, 0.2, 0.0, 0.0, 0.3]],
	[Vector3(-25, 0, -30), 9, [1.0, 0.3, 0.3]],
	[Vector3(25, 0, -30), 9, [1.0, 0.3, 0.3, 0.1, 0.0, 0.0, 0.25]],
	[Vector3(0, 0, -20), 10, [1.0, 0.3, 0.4, 0.1]],
	[Vector3(0, 0, -38), 10, [0.8, 0.3, 0.5, 0.15]],
	[Vector3(-14, 0, -62), 8, [0.8, 0.2, 0.6]],
	[Vector3(14, 0, -62), 8, [0.8, 0.2, 0.6]],
	# the railway east and the coke road
	[Vector3(60, 0, 9), 10, [1.0, 0.2, 0.1]],
	[Vector3(85, 0, 9), 12, [1.0, 0.2, 0.1, 0.0, 0.0, 0.2, 0.25]],
	[Vector3(85, 0, -30), 10, [1.0, 0.2, 0.2]],
	[Vector3(85, 0, 50), 10, [1.0, 0.2, 0.1]],
	# Coke Ovens
	[Vector3(100, 0, -76), 10, [1.0, 0.3, 0.2, 0.1]],
	[Vector3(112, 0, -44), 10, [1.0, 0.2, 0.2]],
	# north road and the Ore Yard
	[Vector3(-26, 0, -100), 10, [1.0, 0.2, 0.2]],
	[Vector3(40, 0, -100), 10, [1.0, 0.2, 0.2]],
	[Vector3(-40, 0, -126), 12, [1.0, 0.2, 0.3]],
	[Vector3(30, 0, -124), 12, [1.0, 0.3, 0.2, 0.1, 0.0, 0.0, 0.25]],
	[Vector3(4, 0, -106), 10, [1.0, 0.2, 0.4]],
	# Workers' Quarter and the gate road
	[Vector3(60, 0, 67), 10, [1.0, 0.2, 0.1, 0.0, 0.0, 0.2]],
	[Vector3(108, 0, 67), 10, [1.0, 0.2, 0.1]],
	[Vector3(126, 0, 30), 8, [1.0, 0.2, 0.0, 0.0, 0.3]],
	# the mounted police, in the open ore yard
	[Vector3(10, 0, -116), 3, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
]
## Relief columns of the second front: they march in from the north when the sappers go to work and
## again when Brask takes the field. [spawn, size]
const RELIEF := [[Vector3(-40, 0, -140), 14], [Vector3(56, 0, -140), 14], [Vector3(85, 0, -140), 12],
	[Vector3(-76, 0, -100), 12], [Vector3(140, 0, -100), 12]]
const CROSSING := Vector3(0, 0, 9)

var balloon: SpotterBalloon
var charges: Array = []
var _sapper_t := -1.0
var _helped := false       # the second fighter has defused one on their own
var _defused := 0
var _furnace_lost := false
var _duel: Duel
var _duel_state := 0           # 0 waiting, 1 running, 2 won, 3 lost
var _balloon_down := false
var _ev := 0.0


func stage_key() -> String:
	return "foundry"


func _make_level() -> Level:
	return FoundryLevel.new()


func _start_time() -> float:
	return 0.96   # sunrise over the ironworks


## A warm sunrise: low amber sun, a thin smoky-gold haze instead of the lilac dawn mist.
func _mood() -> Dictionary:
	return {"sun": Color(1.06, 0.9, 0.74), "sun_energy": 1.2, "fog": Color(0.66, 0.5, 0.36), "fog_mix": 0.8,
		"fog_density": 0.7, "horizon": Color(1.0, 0.6, 0.36), "sky_top": Color(0.32, 0.42, 0.62), "sky_mix": 0.6,
		"skies": [[0.0, "belfast"], [1.0, "belfast"]],
		"ambient": 1.1, "shadows": Color(1.02, 0.99, 0.96), "highlights": Color(1.08, 0.99, 0.86),
		"saturation": 1.12, "contrast": 1.08}


func _start_allies() -> int:
	return 5


func _fire_spots() -> Array:
	return [Vector3(-38, 0, 46), Vector3(40, 0, -2)]


func _burning_spots() -> Array:
	return [Vector3(-5, 0, -14), Vector3(-14, 0, 58)]


## Big, hard, metallic: the halls ring; the yards they enclose ring the most.
func _ambience() -> void:
	Sfx.play_ambience("ambience_battle", -15.0)
	var hall := {"factory_loop": -8.0, "battle_distant_loop": -27.0}
	Sfx.set_space("foundry", "hall", [{"rect": FoundryLevel.F_OPEN[4], "loops": hall},   # Rolling Mill yard
		{"rect": FoundryLevel.F_OPEN[5], "loops": hall},                                  # Casting Shop yard
		{"rect": FoundryLevel.F_OPEN[2], "send": 0.2, "loops": hall}],                   # blast furnace yard
		{"factory_loop": -11.0, "battle_distant_loop": -23.0})   # the factory recording is quiet


func _setup_stage() -> void:
	# a machine-gun nest on the furnace road, covering the way north from the works gate.
	# Flank it: the gunner is open from the sides and the back.
	MgNest.create(level, units_root, Vector3(0, 0, -24), 0.0)
	audio.use_tracks("", "music_battle2")
	day.target = 1.0
	for b in WORKSHOPS:
		var o := Outpost.new().setup(b, units_root)
		add_child(o)
		o.captured.connect(_on_workshop_captured)
		outposts.append(o)
	for s in SQUADS:
		queue_squad(s[0], s[1], s[2])
	wake_squads()
	balloon = SpotterBalloon.new()
	balloon.name = "SpotterBalloon"
	add_child(balloon)
	balloon.setup(level, FoundryLevel.WINCH, [Vector3(26, 0, -50), Vector3(0, 0, -40), Vector3(0, 0, -10),
		Vector3(26, 0, 0), Vector3(50, 0, 10), Vector3(85, 0, 9), Vector3(108, 0, -50), Vector3(85, 0, -100),
		Vector3(26, 0, -110), Vector3(26, 0, 20), Vector3(0, 0, 25), Vector3(-25, 0, 9), Vector3(0, 0, -30)])
	balloon.destroyed.connect(func():
		_balloon_down = true
		_radio("The balloon's gone! Their mortars are blind now."))
	civilians.use_models(["worker_a", "worker_b"])
	civilians.scatter([FoundryLevel.MILL + Vector3(-8, 0, 10), FoundryLevel.CAST + Vector3(-8, 0, -10),
		FoundryLevel.YARD + Vector3(10, 0, 12), Vector3(-26, 0, 30), Vector3(26, 0, -20), Vector3(-26, 0, -30),
		FoundryLevel.QUARTER + Vector3(-10, 0, 10), FoundryLevel.QUARTER + Vector3(10, 0, -10), Vector3(96, 0, 39),
		FoundryLevel.COKE + Vector3(-10, 0, 18), FoundryLevel.ORE + Vector3(-20, 0, 8), Vector3(60, 0, 67)], 40)
	civilians.crowd([Vector3(-14, 0, 64), Vector3(14, 0, 62)], 6)
	bonus = [["Bring down the spotter balloon", false], ["Save the blast furnace", false],
		["Win the duel at the crossing", false]]


func intro_done() -> void:
	audio.set_mode("auto")
	Sfx.event("rebel_cheer", null, -2.0)
	_first_words()
	_radio("Morning, comrade. The Directorate has turned the ironworks into a barracks and the workers into slaves.")
	_radio("Free the six workshops and the workers will rise with you. Watch that balloon - it calls in mortars.")
	Game.say("Liberate the six workshops of the ironworks.", Game.COL_GOLD)


func intro_data() -> Dictionary:
	return {"pts": [Vector3(-40, 44, -150), Vector3(10, 34, -128), Vector3(30, 28, -90), Vector3(96, 26, -84),
			Vector3(100, 22, -10), Vector3(96, 18, 60), Vector3(40, 12, 76), Vector3(6, 7, 84)],
		"looks": [FoundryLevel.ORE + Vector3(0, 2, 0), FoundryLevel.FURNACE + Vector3(0, 12, 0),
			FoundryLevel.FURNACE + Vector3(0, 8, 0), FoundryLevel.COKE + Vector3(10, 4, 0),
			FoundryLevel.YARD + Vector3(0, 2, 0), FoundryLevel.QUARTER + Vector3(0, 2, 0), Vector3(0, 1.5, 50),
			Vector3(0, 1.5, 64)],
		"title": "THE FOUNDRY", "subtitle": "Ironworks District  -  the morning before the uprising",
		"lines": [["brask", "Shift three, to the furnace! Anyone who stops working answers to me!", "broadcast"],
			["brask", "The Directorate needs steel. You will give it - or you will give your hands.", "broadcast"],
			["brask", "The coke shift, the ore gangs, the quarter - every hand to the furnace!", "broadcast"]],
		"broadcast": true, "duration": 24.0}


func _set_objective() -> void:
	match phase:
		Phase.WORKSHOPS:
			Game.objective_changed.emit("Liberate the workshops of the ironworks  (%d/%d)" % [captured,
					WORKSHOPS.size()])
		Phase.SAPPERS:
			Game.objective_changed.emit("Stop the sappers - defuse the charges on the blast furnace  (%d/3)" % _defused)
		Phase.BOSS:
			Game.objective_changed.emit("Defeat Overseer Brask")
		Phase.WON:
			Game.objective_changed.emit("The ironworks are free!")
		Phase.LOST:
			Game.objective_changed.emit("The uprising has been crushed")


func reinforce_active() -> bool:
	return phase == Phase.WORKSHOPS or phase == Phase.SAPPERS


func reinforce_mix() -> Array:
	return [1.0, 0.35, 0.3, 0.1, 0.0, 0.25, 0.08]


func end_text(victory: bool) -> String:
	return "The ironworks are free, and the workers of Kaldor are forging the weapons of the revolution." if victory \
			else "Brask's guards have retaken the ironworks... but the furnace still burns. Try again."


func result_lines() -> Array:
	return [["Workshops liberated", "%d / %d" % [captured, WORKSHOPS.size()]], ["Charges defused", "%d / 3" % _defused]]


# --- mission flow -----------------------------------------------------------------------------------------------

func _on_workshop_captured(o: Outpost) -> void:
	captured += 1
	if ended:
		return
	_set_objective()
	Game.add_morale(18.0, "The workers rise up!")
	level.liberate_area(o.global_position, 40.0)
	civilians.liberate(o.global_position, 42.0)
	_spawn_allies(o.global_position, 3)
	Sfx.play("crowd_cheer", null, -10.0, 1.0, 0.05)
	if captured == 1:
		Game.talk("worker", "Brothers, down tools! Pick up the hammers - the overseers are running!")
	if captured >= WORKSHOPS.size():
		_start_sappers()
	elif captured == WORKSHOPS.size() - 1:
		_radio("%s is ours. One workshop left - then Brask has nowhere to hide!" % o.title)
	else:
		_radio(["%s is free! The workers are pouring out of the halls." % o.title,
			"%s is ours. The whole shift is downing tools!" % o.title,
			"%s is free. Word is spreading through the works!" % o.title][(captured - 1) % 3])


func _start_sappers() -> void:
	phase = Phase.SAPPERS
	_set_objective()
	await get_tree().create_timer(2.5, false).timeout
	if ended:
		return
	Sfx.play("alarm", null, -4.0, 0.9, 0.0)
	Game.talk("brask", "If I can't have the ironworks, nobody will. Sappers - blow the furnace!", "broadcast")
	_radio("They're mining the blast furnace! Get to the charges before they go off!")
	for p in FoundryLevel.CHARGES:
		var c := PlantedCharge.new()
		add_child(c)
		c.global_position = p
		c.defused.connect(_on_charge_defused)
		charges.append(c)
		var sq := _spawn_squad(p + Vector3(0, 0, 4), 6, [1.0, 0.2, 0.4], false)
		for e in sq:
			e.home = p + Vector3(randf_range(-4, 4), 0, randf_range(-4, 4))
	_spawn_named(Enemy.Kind.OFFICER, FoundryLevel.FURNACE + Vector3(-6, 0, 14), "Sapper Captain Lenz")
	_sapper_t = 120.0
	_relief(3, "The garrison's relief is coming through the Ore Yard - hold the furnace!")


## The second front: `n` relief columns march from the north entrances on the furnace.
func _relief(n: int, line: String) -> void:
	var cols := RELIEF.duplicate()
	cols.shuffle()
	var sent := 0
	for c in cols:
		var room := enemy_room()
		if sent >= n or room < 8:
			break
		if is_instance_valid(player) and (c[0] as Vector3).distance_to(player.global_position) < SPAWN_MIN_DIST * 0.8:
			continue
		march(c[0], mini(c[1], room), wave_mix(), FoundryLevel.FURNACE + Vector3(0, 0, 18))
		sent += 1
	if sent > 0:
		Sfx.play("whistle", null, -6.0, 0.9, 0.0)
		_radio(line)


func _on_charge_defused(c: PlantedCharge) -> void:
	_defused += 1
	if player.global_position.distance_to(c.global_position) > PlantedCharge.RADIUS + 0.5:
		_helped = true
	_set_objective()
	Game.add_morale(5.0, "Charge defused!")
	if _defused >= 3:
		_sapper_t = -1.0
		Game.add_morale(10.0, "The blast furnace is saved!")
		_radio("All charges are safe! The furnace stays ours.")
		_start_boss()


## One of the charges on the furnace is the second fighter's business: one the hero is not at.
func errands(_who: Player, _hero: Player) -> Array:
	var out := []
	for c: PlantedCharge in charges if not _helped else []:
		if is_instance_valid(c) and not c.done and not c.exploded:
			out.append({"at": c.global_position, "w": 78.0, "span": 6.0, "stand": true, "apart": 8.0, "about": "defuses a charge"})
	return out


func _sapper_tick(delta: float) -> void:
	if _sapper_t <= 0.0:
		return
	_sapper_t -= delta
	if _sapper_t <= 0.0:
		_sapper_t = -1.0
		_furnace_lost = true
		for c in charges:
			c.explode()
		level.silence_speakers(FoundryLevel.FURNACE, 30.0)
		_burning(FoundryLevel.FURNACE + Vector3(-6, 0, 8))
		_burning(FoundryLevel.FURNACE + Vector3(7, 0, 6))
		Game.add_morale(-20.0, "The blast furnace has been blown up!")
		_radio("No! The furnace... We'll rebuild it. Now get Brask!")
		_start_boss()


func _start_boss() -> void:
	if phase == Phase.BOSS or ended:
		return
	phase = Phase.BOSS
	_set_objective()
	await get_tree().create_timer(2.0, false).timeout
	if ended:
		return
	_spawn_boss("brask", FoundryLevel.FURNACE + Vector3(0, 0, 12))
	# the first boss: enough men round him for a brawl, not so many that a new fighter is buried
	_spawn_squad(FoundryLevel.FURNACE + Vector3(-8, 0, 16), 5, [0.6, 0.2, 1.0], false)
	_spawn_squad(FoundryLevel.FURNACE + Vector3(8, 0, 16), 5, [0.6, 0.2, 1.0], false)
	_relief(2, "Brask has called in the garrison - columns on the north road and in the Ore Yard!")
	if not Game.skip_cutscenes:
		await cine.boss_entrance(boss)
		if ended or not is_instance_valid(boss):
			return
	boss.alert()
	Game.focus_changed.emit(boss)
	audio.set_mode("boss")
	_to_boss("Your shift is over, Brask!")


func _on_boss_phase(e: Enemy, p: int) -> void:
	if ended:
		return
	if p == 1:
		Game.talk("brask", "You think a shield is all I have? I broke men twice your size on the anvil!")
		_spawn_squad(e.global_position + Vector3(-8, 0, -6), 5, [0.6, 0.2, 0.6, 0.2], true)
	else:
		Game.talk("brask", "MORE HEAT! Pour the slag on them!")
		_radio("He's slowing down - don't let him corner you against the furnace!")
		_spawn_squad(e.global_position + Vector3(0, 0, -8), 5, [1.0, 0.3, 0.3, 0.3], true)
	Game.focus_changed.emit(e)


func _on_boss_died(_u: Unit) -> void:
	if ended:
		return
	phase = Phase.WON
	level.liberate_everything()
	stage_won("Overseer Brask has fallen!", "The ironworks are ours! Tonight the whole city will hear about this.")


func _on_player_died(u: Unit) -> void:
	if not ended:
		phase = Phase.LOST
	super._on_player_died(u)


func _stage_tick(delta: float) -> void:
	_sapper_tick(delta)
	_ev -= delta
	if _ev > 0.0:
		return
	_ev = 0.5
	if _duel_state == 0 and phase == Phase.WORKSHOPS and captured >= 1 and is_instance_valid(player) \
			and player.global_position.distance_to(CROSSING) < 22.0:
		_start_duel()
	bonus[0][1] = _balloon_down
	bonus[1][1] = phase >= Phase.BOSS and not _furnace_lost
	bonus[2][1] = _duel_state == 2


func _start_duel() -> void:
	_duel_state = 1
	var d := _spawn_named(Enemy.Kind.DUELIST, CROSSING + Vector3(0, 0, -5), "Lieutenant Varek Holt")
	d.aggro = true
	_duel = Duel.challenge(self, units_root, d, CROSSING)
	_duel.finished.connect(func(w: bool): _duel_state = 2 if w else 3)


func event_lines() -> PackedStringArray:
	var out := PackedStringArray()
	if ended:
		return out
	if _duel_state == 1 and is_instance_valid(_duel):
		out.append(_duel.event_line())
	if _sapper_t > 0.0:
		var t := int(_sapper_t)
		out.append("DEFUSE THE CHARGES  -  %d left  -  the furnace blows in %d:%02d" % [3 - _defused, t / 60, t % 60])
		for c in charges:
			if not c.done and c.progress > 0.02:
				out.append("Defusing...  %d %%" % int(c.progress * 100.0))
	return out


func map_markers() -> Array:
	var out: Array = []
	for c in charges:
		if not c.done and not c.exploded:
			out.append([c.global_position, Color(1.0, 0.6, 0.2)])
	if is_instance_valid(balloon) and not _balloon_down:
		out.append([FoundryLevel.WINCH, Color(1.0, 0.9, 0.3)])
	if _duel_state == 1:
		out.append([CROSSING, Color(1.0, 0.75, 0.3)])
	return out
