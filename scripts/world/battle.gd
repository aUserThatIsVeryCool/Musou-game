extends BattleBase
## Stage 4: the Battle of Kaldor. Cross the river, liberate seven of the city's nine outposts, storm the
## Ministry, defeat Vorn. Mission events along the way: rescue the rebel leader Ilya Sorn, free a prisoner
## convoy, an armoured car, the parade on the parade ground, the armoured train in the rail yard,
## counterattacks on liberated outposts and a time limit at the Ministry gate. Soldiers knocked into the
## river do not come back.

enum Phase { OUTPOSTS, MINISTRY, BOSS, WON, LOST }

## Outposts to liberate before the workers can seize the Ministry's gate machinery (of Level.BASES).
const OUTPOSTS_NEEDED := 7
const SQUADS := [
	# position, size, mix (grunt, rifle, shield[, flamethrower[, riot[, dog[, grenadier]]]] weights)
	# the old centre
	[Vector3(0, 0, 58), 8, [1.0, 0.3, 0.0]],
	[Vector3(-26, 0, 40), 9, [1.0, 0.3, 0.2]],
	[Vector3(26, 0, 40), 9, [1.0, 0.3, 0.2]],
	[Vector3(0, 0, 40), 10, [1.0, 0.4, 0.3]],
	[Vector3(-12, 0, 8), 12, [1.0, 0.3, 0.4, 0.12, 0.15]],
	[Vector3(12, 0, 18), 12, [1.0, 0.3, 0.4, 0.12, 0.15]],
	[Vector3(-49, 0, 8), 9, [1.0, 0.2, 0.2]],
	[Vector3(49, 0, 8), 9, [1.0, 0.2, 0.2]],
	[Vector3(-30, 0, -25), 10, [1.0, 0.3, 0.3, 0.0, 0.0, 0.3]],
	[Vector3(30, 0, -25), 10, [1.0, 0.3, 0.3, 0.0, 0.2, 0.0, 0.25]],
	[Vector3(0, 0, -28), 12, [1.0, 0.4, 0.5, 0.15, 0.2]],
	[Vector3(0, 0, -46), 8, [0.6, 0.2, 0.6]],
	# the river: the south bank, the bridges' north ends, the quay
	[Vector3(-56, 0, 142), 7, [1.0, 0.2, 0.0]],
	[Vector3(56, 0, 142), 7, [1.0, 0.2, 0.0]],
	[Vector3(0, 0, 112), 10, [1.0, 0.4, 0.3, 0.0, 0.0, 0.0, 0.25]],
	[Vector3(-144, 0, 112), 9, [1.0, 0.4, 0.2]],
	[Vector3(144, 0, 112), 9, [1.0, 0.4, 0.2]],
	[Vector3(-72, 0, 114), 8, [1.0, 0.2, 0.1]],
	[Vector3(72, 0, 114), 8, [1.0, 0.2, 0.1]],
	# the Tenements
	[Vector3(-144, 0, 20), 9, [1.0, 0.2, 0.2]],
	[Vector3(-160, 0, 7), 8, [1.0, 0.1, 0.1, 0.0, 0.2]],
	[Vector3(-128, 0, 40), 10, [1.0, 0.3, 0.2, 0.0, 0.0, 0.0, 0.25]],
	[Vector3(-144, 0, 103), 8, [1.0, 0.2, 0.1]],
	[Vector3(-100, 0, 78), 8, [1.0, 0.2, 0.1, 0.0, 0.2]],
	# the Old Market
	[Vector3(130, 0, 40), 10, [1.0, 0.3, 0.2]],
	[Vector3(160, 0, 78), 9, [1.0, 0.2, 0.1, 0.0, 0.3]],
	[Vector3(144, 0, 60), 8, [1.0, 0.2, 0.2]],
	[Vector3(100, 0, 78), 8, [1.0, 0.2, 0.1]],
	# the rail yard
	[Vector3(-138, 0, -60), 10, [1.0, 0.3, 0.2, 0.0, 0.0, 0.3]],
	[Vector3(-140, 0, -40), 8, [1.0, 0.3, 0.2, 0.1]],
	[Vector3(-91, 0, -62), 7, [1.0, 0.3, 0.2]],
	# the park and the parade ground
	[Vector3(104, 0, -62), 8, [1.0, 0.3, 0.2]],
	[Vector3(150, 0, -44), 10, [1.0, 0.3, 0.2, 0.0, 0.2]],
	[Vector3(91, 0, -82), 7, [1.0, 0.3, 0.2]],
	# the mounted police: the avenue south of the plaza and the quay
	[Vector3(0, 0, 70), 2, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
	[Vector3(-26, 0, 106), 2, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
]
## Where Ilya can be ambushed: [position, street].
const ILYA_SPOTS := [
	[Vector3(-36, 0, 40), "Market Street"], [Vector3(36, 0, 40), "Market Street"],
	[Vector3(-28, 0, -25), "Foundry Street"], [Vector3(28, 0, -25), "Foundry Street"],
	[Vector3(-128, 0, 40), "Market Street"], [Vector3(128, 0, 40), "Market Street"],
	[Vector3(-70, 0, 78), "Weavers' Lane"], [Vector3(70, 0, 78), "Stall Row"],
	[Vector3(-60, 0, 114), "the quay"], [Vector3(60, 0, 114), "the quay"],
]
const PARADE_AT := Vector3(124, 0, -86)

var _boss_intro := false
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
var apc: ArmoredCar
var _apc_state := 0           # 0 waiting, 1 rolling, 2 destroyed
var _ev_tick := 0.0
var _gate_warned := 0
var _duel: Duel
var _duel_state := 0          # 0 waiting, 1 running, 2 won, 3 lost
var _gate_closed_once := false
var _parade: Array = []
var _parade_state := 0        # 0 not formed up, 1 standing in ranks, 2 charging
var _river_t := 0.0
var drowned := 0


func _setup_stage() -> void:
	# a machine-gun nest on the Ministry approach: the gate road is covered from the sandbags.
	# Flank it: the gunner is open from the sides and the back.
	MgNest.create(level, units_root, Vector3(6, 0, -40), 0.0)
	for b in Level.BASES:
		var o := Outpost.new().setup(b, units_root)
		add_child(o)
		o.captured.connect(_on_outpost_captured)
		outposts.append(o)
	for s in SQUADS:
		queue_squad(s[0], s[1], s[2])
	wake_squads()
	civilians.scatter([Vector3(-30, 0, 40), Vector3(30, 0, 40), Vector3(-20, 0, 12), Vector3(20, 0, 14),
		Vector3(-49, 0, 0), Vector3(49, 0, 0), Vector3(-30, 0, -25), Vector3(30, 0, -25), Vector3(0, 0, 66),
		Vector3(136, 0, 40), Vector3(150, 0, 70), Vector3(120, 0, 78), Vector3(-144, 0, 40), Vector3(-150, 0, 7),
		Vector3(-110, 0, 78), Vector3(-40, 0, 142), Vector3(40, 0, 143), Vector3(-90, 0, 113), Vector3(100, 0, 113),
		Vector3(120, 0, -46)], 48)
	civilians.crowd([Vector3(-14, 0, 150), Vector3(14, 0, 150)], 6)
	# the regime's billboards along the avenue, on the plaza, the quay and in the market
	for b in [[Vector3(-13.5, 0, 52), 90.0], [Vector3(13.5, 0, -22), -90.0], [Vector3(-26, 0, 22), 45.0],
			[Vector3(30, 0, 52), 180.0], [Vector3(-26, 0, 106), 0.0], [Vector3(118, 0, 28), 90.0],
			[Vector3(-118, 0, 51), 0.0], [Vector3(118, 0, -50), 0.0]]:
		if level.is_open(b[0]):
			Destructible.create(level, "billboard", "billboard", b[0], b[1], 260.0)
	bonus = [["Rescue Ilya Sorn", false], ["Free the prisoner convoy", false], ["Destroy the armored car", false],
		["Win the duel on Unity Plaza", false], ["Hold the Ministry gate open", true]]


func stage_key() -> String:
	return "kaldor"


func end_text(victory: bool) -> String:
	return "Kaldor is free. The Directorate has fallen." if victory else \
			"The uprising was crushed... but the red banner will rise again."


func result_lines() -> Array:
	return [["Outposts liberated", "%d / %d" % [captured, outposts.size()]],
			["Counterattacks repelled", "%d" % counter_repelled], ["Outposts lost again", "%d" % outposts_lost],
			["Soldiers sent into the river", "%d" % drowned]]


func _update_bonus() -> void:
	bonus[0][1] = _ilya_state == 2
	bonus[1][1] = _convoy_state == 2
	bonus[2][1] = _apc_state == 2
	bonus[3][1] = _duel_state == 2
	bonus[4][1] = not _gate_closed_once


func _fire_spots() -> Array:
	return [Vector3(-34, 0, 48), Vector3(30, 0, -18), Vector3(22, 0, 62), Vector3(-150, 0, 36), Vector3(-70, 0, 108)]


func _burning_spots() -> Array:
	return [Vector3(-30, 0, 44), Vector3(28, 0, -22), Vector3(-62, 0, 34), Vector3(-5, 0, 62),
		Vector3(-104, 0, 34), Vector3(106, 0, -20), Vector3(-70, 0, 112), Vector3(130, 0, 40),
		Vector3(-150, 0, -25)]


func reinforce_active() -> bool:
	return phase == Phase.OUTPOSTS or phase == Phase.MINISTRY


func reinforce_mix() -> Array:
	return [1.0, 0.25, 0.22, 0.08, 0.12, 0.1, 0.12, 0.03]


## Called when the intro flight is over (or skipped): the uprising begins.
func intro_done() -> void:
	audio.set_mode("auto")
	Sfx.play("battle_cry", null, -4.0, 1.0, 0.0)
	match player.char_id:
		"tomas":
			Game.talk("player", "Twenty years I forged their chains. Tonight we break them! With me, comrades!")
		"vesna":
			Game.talk("player", "Every train they ran to the camps, I stopped one tonight. Now the city! Follow me!")
		"ivo":
			Game.talk("player", "I wore their uniform on this square once. Tonight I take it back - for the people I was told to shoot. Forward!")
		_:
			Game.talk("player", "Today the city takes back its streets. With me, comrades!")
	_radio("This is Ilya. The whole city heard that broadcast - now let them hear us.")
	_radio("They hold the bridges and nine outposts across the city. Take seven and the gate machinery is ours.")
	Game.say("Cross the river and liberate %d of the %d outposts to break open the Ministry gate." % [OUTPOSTS_NEEDED,
			outposts.size()], Game.COL_GOLD)


## Ilya on the radio - or Dana, if Ilya has fallen.
func radio_speaker() -> String:
	return "dana" if _ilya_state == 3 else "ilya"


func intro_data() -> Dictionary:
	# over the Ministry and the statue, out over the parade ground and the market, back across the
	# centre to the river and the bridges, down to the rebels' camp on the south bank
	return {"pts": [Vector3(-36, 58, -152), Vector3(-22, 36, -114), Vector3(12, 17, -84), Vector3(9, 13, -58),
			Vector3(60, 34, -70), Vector3(118, 30, -40), Vector3(110, 26, 30), Vector3(40, 18, 70),
			Vector3(-30, 16, 104), Vector3(-14, 12, 132), Vector3(8, 10, 152), Vector3(10, 9, 176)],
		# one look-at point per camera point; the last ones circle the rebel camp and end behind the hero
		"looks": [Vector3(0, 6, -72), Vector3(0, 8, -76), Vector3(0, 7, -72), Vector3(0, 6, -44),
			Vector3(138, 4, -90), Vector3(138, 2, -74), Vector3(144, 1, 10), Vector3(0, 2, 60),
			Vector3(0, 1, 124), Vector3(0, 1, 140), Vector3(0, 1, 160), Vector3(0, 1.5, 159)],
		"title": "KALDOR", "subtitle": "The 14th year of the Directorate", "broadcast": true,
		"lines": Cinematics.INTRO_LINES.map(func(l): return ["vorn", l, "broadcast"]), "duration": 30.0}


func _stage_tick(delta: float) -> void:
	if phase == Phase.MINISTRY and not _boss_intro and is_instance_valid(player) \
			and player.global_position.z < Level.GATE_POS.z - 4.0:
		_boss_intro = true
		_engage_boss()
	_events(delta)
	_river_tick(delta)
	_update_bonus()


# --- mission flow ----------------------------------------------------------------------------------------------

func _set_objective() -> void:
	match phase:
		Phase.OUTPOSTS:
			Game.objective_changed.emit("Liberate the Directorate outposts  (%d/%d  -  %d in the city)" % [
					mini(captured, OUTPOSTS_NEEDED), OUTPOSTS_NEEDED, outposts.size()])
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
	if o.id == "depot" and level.train and not level.train.stopped:
		level.train.stop()
		_radio("Our railwaymen have thrown the points - that armoured train isn't going anywhere now.")
	_spawn_allies(o.global_position + Vector3(0, 0, 6), 3)
	civilians.liberate(o.global_position, 46.0)
	if captured >= OUTPOSTS_NEEDED and phase == Phase.OUTPOSTS:
		_open_ministry()
	else:
		var left := OUTPOSTS_NEEDED - captured
		Game.say("%d outpost%s to go. The people are joining the uprising!" % [left, "" if left == 1 else "s"],
				Game.COL_INFO)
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
	Game.say("The outposts have fallen! The workers have seized the gate machinery!", Game.COL_GOLD)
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
	_spawn_boss("vorn", Vector3(0, 0, -85))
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
		Game.talk("vorn", "Iron Guard! Crush %s!" % player.pronoun())
		_spawn_squad(e.global_position + Vector3(-8, 0, -6), 7, [1.0, 0.3, 0.5], true)
		_spawn_squad(e.global_position + Vector3(8, 0, -6), 7, [1.0, 0.3, 0.5], true)
	else:
		Game.talk("vorn", "ENOUGH! I am the ORDER of this city!")
		_radio("He's wounded! The sky is getting light - finish it!")
		_spawn_squad(e.global_position + Vector3(0, 0, -8), 8, [1.0, 0.5, 0.5, 0.0, 0.4], true)
	Game.focus_changed.emit(e)


func _on_boss_died(_u: Unit) -> void:
	if ended:
		return
	ended = true
	won = true
	phase = Phase.WON
	_set_objective()
	var filmed := finisher.just_shown()   # the last blow was a film: the moment has been seen
	if not filmed:
		Engine.time_scale = 0.3
	Game.say("Grand Marshal Vorn has fallen!", Game.COL_GOLD)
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
	if is_instance_valid(player) and not player.dead:
		player.celebrate()
	for u in Game.units:
		if u is Ally:
			u.cheer()
	civilians.celebrate()
	audio.toll()
	await get_tree().create_timer(2.2, false).timeout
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


func _on_player_died(u: Unit) -> void:
	if not ended:
		phase = Phase.LOST
	super._on_player_died(u)


# --- mission events ------------------------------------------------------------------------------------------------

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
		if _duel_state == 0 and captured >= 2 and player.global_position.distance_to(Vector3(0, 0, 10)) < 30.0:
			_start_duel()
	_check_ilya()
	_check_convoy()
	_parade_tick()


## Lines for the HUD's event panel.
func event_lines() -> PackedStringArray:
	var out := PackedStringArray()
	if ended:
		return out
	if _ilya_state == 1 and is_instance_valid(ilya):
		out.append("RESCUE ILYA SORN on %s  -  his health %d %%" % [_ilya_street, int(100.0 * ilya.hp / ilya.max_hp)])
	if _convoy_state == 1:
		out.append("FREE THE PRISONER CONVOY before it reaches the Ministry  -  guards left: %d" % _escort.size())
	if _apc_state == 1 and is_instance_valid(apc) and not apc.dead:
		out.append("DESTROY THE ARMORED CAR  -  hull %d %%" % int(100.0 * apc.hp / apc.max_hp))
	if _duel_state == 1 and is_instance_valid(_duel):
		out.append(_duel.event_line())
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
	if _apc_state == 1 and is_instance_valid(apc) and not apc.dead:
		out.append([apc.global_position, Color(1.0, 0.85, 0.3)])
	if _gate_timer > 0.0 or _gate_reopen > 0.0:
		out.append([Level.GATE_POS, Color(0.5, 0.8, 1.0)])
	return out


# Ilya Sorn: the uprising's organiser is ambushed in the streets -------------------

func _start_ilya() -> void:
	var best: Vector3 = ILYA_SPOTS[0][0]
	var best_score := INF
	for spot in ILYA_SPOTS:
		var sp: Vector3 = spot[0]
		var d: float = sp.distance_to(player.global_position)
		var score := absf(d - 55.0)
		if d < 30.0:
			score += 100.0
		if score < best_score:
			best_score = score
			best = sp
			_ilya_street = spot[1]
	_ilya_state = 1
	ilya = Ally.new()
	ilya.model_name = "rebel_a"
	ilya.size_spread = 0.0
	ilya.display_name = "Ilya Sorn"
	ilya.named = true
	ilya.max_hp = 1100.0
	ilya.damage = 30.0
	ilya.guard_home = true
	ilya.position = best
	units_root.add_child(ilya)
	ilya.make_vip()
	ilya.died.connect(_on_ilya_died)
	_ilya_ambush = _spawn_squad(best + Vector3(0, 0, 5), 12, [1.0, 0.3, 0.3], false)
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
	_escort = _spawn_squad(_convoy_pos + Vector3(0, 0, 3), 10, [1.0, 0.5, 0.5], false)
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
			pr.slot = level.player_start
			get_tree().create_timer(14.0, false).timeout.connect(func():
				if is_instance_valid(pr):
					pr.leave())
		n += 1
	prisoners.clear()


# The armoured car ------------------------------------------------------------------------------------------------

func _spawn_apc() -> void:
	await get_tree().create_timer(6.0, false).timeout
	if ended or not is_instance_valid(player):
		return
	var options: Array = []
	for sp in level.spawns:
		var d: float = sp.distance_to(player.global_position)
		if d > 60.0 and d < 140.0 and sp.z > Level.GATE_POS.z + 2.0:
			options.append(sp)
	var sp: Vector3 = options.pick_random() if not options.is_empty() else level.spawns[level.spawns.size() - 1]
	apc = ArmoredCar.new()
	apc.position = sp
	apc.rotation.y = atan2(player.global_position.x - sp.x, player.global_position.z - sp.z)
	units_root.add_child(apc)
	apc.died.connect(_on_apc_died)
	_spawn_squad(sp + Vector3(0, 0, 6), 10, [1.0, 0.5, 0.5], true)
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
		audio.breath(1.2)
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
			_gate_closed_once = true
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


# A duel on Unity Plaza ---------------------------------------------------------------------------------------------

func _start_duel() -> void:
	_duel_state = 1
	var c := Vector3(0, 0, 10)
	var d := _spawn_named(Enemy.Kind.DUELIST, c + Vector3(0, 0, -5), "Captain Lysander Kreil")
	d.aggro = true
	_duel = Duel.challenge(self, units_root, d, c)
	_duel.finished.connect(func(w: bool): _duel_state = 2 if w else 3)


# The parade on the parade ground ------------------------------------------------------------------------------

## A whole company drawn up in ranks before the reviewing stand: they stand to attention until the hero
## comes close, then the major sends them all at once.
func _parade_tick() -> void:
	if not is_instance_valid(player) or ended:
		return
	var d := player.global_position.distance_to(PARADE_AT)
	if _parade_state == 0:
		if phase != Phase.OUTPOSTS or d > LAZY_SQUAD_DIST or enemy_room() < 30:
			return
		_parade_state = 1
		var rows := 5
		var cols := 6
		for r in rows:
			for c in cols:
				var e := Enemy.new().configure(Enemy.Kind.GRUNT if r > 0 else Enemy.Kind.SHIELD)
				e.position = PARADE_AT + Vector3((c - (cols - 1) * 0.5) * 2.2, 0, r * 2.4)
				e.rotation.y = PI   # facing the reviewing stand (north)
				units_root.add_child(e)
				_parade.append(e)
		var major := _spawn_named(Enemy.Kind.OFFICER, PARADE_AT + Vector3(0, 0, -6), "Major Lenk")
		major.rotation.y = 0.0
		_parade.append(major)
		return
	if _parade_state == 1:
		var roused := d < 42.0
		for e in _parade:
			if is_instance_valid(e) and not e.dead and e.aggro:
				roused = true
				break
		if not roused:
			return
		_parade_state = 2
		for e in _parade:
			if is_instance_valid(e) and not e.dead:
				e.aggro = true
				e.leash = 120.0
		Sfx.play("whistle", PARADE_AT, 0.0, 1.0, 0.0)
		Game.talk("officer:Major Lenk", "Company - fix bayonets! For the Directorate - CHARGE!")
		Game.say("The parade breaks ranks and charges!", Game.COL_BAD)


# The river ----------------------------------------------------------------------------------------------------

## Soldiers knocked over the railings into the Kalda are gone; a rebel (or the hero) climbs out again.
func _river_tick(delta: float) -> void:
	_river_t -= delta
	if _river_t > 0.0:
		return
	_river_t = 0.3
	var r := Level.RIVER
	for u in Game.units_near(Vector3(0, 0, r.get_center().y), r.size.x * 0.5 + 4.0):
		if not is_instance_valid(u) or u.dead:
			continue
		var p: Vector3 = u.global_position
		if p.z < r.position.y + 0.6 or p.z > r.end.y - 0.6 or p.y > 2.0:
			continue
		if Level.BRIDGES.any(func(b): return (b as Rect2).grow(-0.4).has_point(Vector2(p.x, p.z))):
			continue
		Fx.dust(Vector3(p.x, -0.9, p.z), 1.4)
		Sfx.play("hit_heavy", p, -2.0, 0.5)
		if u is Enemy and u.kind != Enemy.Kind.BOSS:
			drowned += 1
			u.take_hit({"damage": u.hp + u.max_hp, "kind": "knockdown", "dir": Vector3.DOWN, "source": player,
				"no_finisher": true})
			u.sinking = true   # goes under
			u.create_tween().tween_property(u, "position:y", -2.6, 1.4).set_ease(Tween.EASE_IN)
		else:
			# back up the nearest quay steps
			var bank := r.position.y - 1.5 if p.z < r.get_center().y else r.end.y + 1.5
			u.global_position = Vector3(p.x, 0, bank)
			if u == player:
				player.take_hit({"damage": 40.0, "kind": "knockdown", "dir": Vector3(0, 0, signf(bank - p.z)),
					"source": null})
