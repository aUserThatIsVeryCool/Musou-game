extends BattleBase
## Stage 2: Blackwater Prison, at night. Knock out the three searchlight towers (if a beam catches the
## hero the alarm goes off and the dogs are let loose), get through the gate, smash open the three cell
## blocks to free the political prisoners and Ilya Sorn, and defeat Warden Ilse Marr.

enum Phase { LIGHTS, CELLS, BOSS, WON, LOST }

const SQUADS := [
	# position, size, mix (grunt, rifle, shield, flamer, riot, dog)
	[Vector3(-20, 0, 52), 7, [1.0, 0.3, 0.0, 0.0, 0.0, 0.3]],
	[Vector3(20, 0, 50), 7, [1.0, 0.3, 0.0, 0.0, 0.0, 0.3]],
	[Vector3(0, 0, 38), 9, [1.0, 0.3, 0.4]],
	[Vector3(-34, 0, 48), 6, [1.0, 0.5, 0.2]],
	[Vector3(34, 0, 48), 6, [1.0, 0.5, 0.2]],
	[Vector3(-28, 0, 6), 9, [1.0, 0.3, 0.3, 0.0, 0.4]],
	[Vector3(28, 0, 6), 9, [1.0, 0.3, 0.3, 0.0, 0.4]],
	[Vector3(0, 0, 0), 10, [1.0, 0.3, 0.3, 0.0, 0.3, 0.2]],
	[Vector3(-20, 0, -30), 8, [1.0, 0.3, 0.3, 0.0, 0.3]],
	[Vector3(20, 0, -30), 8, [1.0, 0.3, 0.3, 0.0, 0.3]],
	[Vector3(0, 0, -36), 10, [0.6, 0.2, 0.4, 0.0, 0.8]],
]
const SWEEPS := [
	[Vector3(-44, 0, 34), Vector3(-30, 0, 56), Vector3(-10, 0, 66), Vector3(-6, 0, 44), Vector3(-24, 0, 40)],
	[Vector3(44, 0, 34), Vector3(30, 0, 56), Vector3(10, 0, 66), Vector3(6, 0, 44), Vector3(24, 0, 40)],
	[Vector3(-20, 0, 70), Vector3(0, 0, 50), Vector3(20, 0, 70), Vector3(0, 0, 36), Vector3(-16, 0, 46)],
]

var beams: Array = []          # SearchBeam per searchlight tower
var doors: Array = []          # Destructible cell doors (A, B, C)
var _lights_out := 0
var _blocks_open := 0
var alarms := 0
var ilya: Ally
var _ilya_state := 0           # 0 locked up, 1 free, 2 fallen
var _ev := 0.0
var _alarm_t := 0.0


func stage_key() -> String:
	return "prison"


func _make_level() -> Level:
	return PrisonLevel.new()


func _start_time() -> float:
	return 0.46   # deep night


func _start_allies() -> int:
	return 4


func _burning_spots() -> Array:
	return [Vector3(-12, 0, 50), Vector3(-40, 0, 18)]


func _ambience() -> void:
	Sfx.play_ambience("ambience_battle", -18.0)
	Sfx.set_loop("prison_night_loop", -14.0, 3.0)


func radio_speaker() -> String:
	return "ilya" if _ilya_state == 1 else "dana"


func _setup_stage() -> void:
	audio.use_tracks("music_tension", "")
	var lvl := level as PrisonLevel
	for s in SQUADS:
		_spawn_squad(s[0], s[1], s[2], false)
	# searchlights on the approach towers, snipers beside them
	for i in lvl.searchlights.size():
		var sl: Dictionary = lvl.searchlights[i]
		var b := SearchBeam.new()
		var lamp: Node3D = sl.lamp
		b.source = lamp.find_child("lens", true, false) as Node3D
		if b.source == null:
			b.source = lamp
			b.offset = Vector3(0, 0.8, 0)
		b.head = lamp.find_child("head", true, false) as Node3D
		b.path = SWEEPS[i % SWEEPS.size()]
		b.speed = 5.5
		b.spot_time = 0.8
		add_child(b)
		b.spotted.connect(_on_spotted)
		beams.append(b)
		_spawn_sniper(sl.tower.global_position)
	# cell doors
	for i in PrisonLevel.BLOCKS.size():
		var blk: Dictionary = PrisonLevel.BLOCKS[i]
		var part: Node3D = lvl.cell_doors[i]
		var basis := Basis(Vector3.UP, deg_to_rad(blk.rot))
		var at: Vector3 = blk.pos + basis * Vector3(0, 0, lvl.prop_size("cell_block").z * 0.5 + 0.4)
		if part:
			at = Vector3(part.global_position.x, 0, part.global_position.z) + basis * Vector3(0, 0, 0.4)
		var d := Destructible.create(level, "door", "", at, blk.rot, 700.0 if blk.id == "C" else 420.0, part)
		d.title = "Cell block %s" % blk.id
		d.broken.connect(_on_door_broken.bind(i))
		doors.append(d)
	_spawn_named(Enemy.Kind.OFFICER, Vector3(0, 0, -36), "Chief Guard Hollis")
	# townsfolk on the road outside, too scared to come near the walls
	civilians.scatter([Vector3(-50, 0, 66), Vector3(50, 0, 66), Vector3(-26, 0, 72), Vector3(28, 0, 70)], 14)
	bonus = [["Raise no more than one alarm", true], ["Silence every loudspeaker", false],
		["Ilya Sorn survives", false]]


func intro_done() -> void:
	audio.set_mode("auto")
	match player.char_id:
		"tomas":
			Game.talk("player", "Walls, wire and searchlights. They built this place to keep people like Ilya quiet.")
		"vesna":
			Game.talk("player", "Lights first, then the gate. Quiet as a cat... for about a minute.")
		_:
			Game.talk("player", "Hold on, Ilya. We're coming for you.")
	_radio("This is Dana. They dragged Ilya to Blackwater last night - cell block C.")
	_radio("Knock out the three searchlight towers. If a beam finds you, the whole garrison and their dogs come running.")
	Game.say("Knock out the searchlight towers - stay out of the beams!", Game.COL_GOLD)


func intro_data() -> Dictionary:
	return {"pts": [Vector3(-30, 34, -90), Vector3(-20, 24, -50), Vector3(10, 18, -10), Vector3(26, 14, 26),
			Vector3(12, 9, 60), Vector3(4, 6, 86)],
		"looks": [Vector3(0, 4, -40), Vector3(0, 3, -20), Vector3(0, 2, 10), Vector3(0, 5, 40), Vector3(0, 3, 58),
			Vector3(0, 1.5, 70)],
		"title": "BLACKWATER PRISON", "subtitle": "The night after the Foundry",
		"lines": [["marr", "Lights out in Blackwater. Any prisoner seen at a window will be shot.", "broadcast"],
			["marr", "And the rebel Ilya Sorn will hang at dawn. Let the city watch.", "broadcast"]],
		"broadcast": true, "duration": 16.0}


func _set_objective() -> void:
	match phase:
		Phase.LIGHTS:
			Game.objective_changed.emit("Knock out the searchlight towers  (%d/3)" % _lights_out)
		Phase.CELLS:
			Game.objective_changed.emit("Break open the cell blocks  (%d/3)  -  Ilya is in block C" % _blocks_open)
		Phase.BOSS:
			Game.objective_changed.emit("Defeat Warden Ilse Marr")
		Phase.WON:
			Game.objective_changed.emit("Blackwater is open!")
		Phase.LOST:
			Game.objective_changed.emit("The uprising has been crushed")


func reinforce_active() -> bool:
	return phase == Phase.LIGHTS or phase == Phase.CELLS


func reinforce_mix() -> Array:
	return [1.0, 0.3, 0.3, 0.0, 0.35, 0.3]


func end_text(victory: bool) -> String:
	return "Blackwater is open. Ilya Sorn and hundreds of prisoners walk free into the night." if victory else \
			"The alarm bells ring over Blackwater... but the prisoners are still waiting. Try again."


func result_lines() -> Array:
	return [["Alarms raised", "%d" % alarms], ["Cell blocks opened", "%d / 3" % _blocks_open]]


# --- searchlights and alarms -----------------------------------------------------------------------------------

func _on_spotted(pos: Vector3) -> void:
	if ended or phase != Phase.LIGHTS:
		return
	alarms += 1
	_alarm_t = 8.0
	Sfx.play("alarm", null, -2.0, 1.0, 0.0)
	Sfx.play("searchlight_on", pos + Vector3(0, 4, 0), 0.0, 1.0, 0.0)
	Game.add_morale(-4.0, "The searchlight has found you - ALARM!")
	Game.talk("marr", "Intruder on the approach! Release the dogs!", "broadcast")
	var kennel: Vector3 = PrisonLevel.KENNELS[0]
	for k in PrisonLevel.KENNELS:
		if k.distance_to(pos) < kennel.distance_to(pos):
			kennel = k
	var pack := _spawn_squad(kennel + Vector3(0, 0, 3), 4, [0.0, 0.0, 0.0, 0.0, 0.0, 1.0], true)
	pack.append_array(_spawn_squad(kennel + Vector3(2, 0, 4), 3, [1.0, 0.5, 0.0], true))
	for e in pack:
		e.home = pos
	Game.say("ALARM! The dogs are loose!", Game.COL_BAD)


func _check_lights() -> void:
	var lvl := level as PrisonLevel
	var out := 0
	for i in beams.size():
		var t: Watchtower = lvl.searchlights[i].tower
		if not t.standing():
			out += 1
			if beams[i].active:
				beams[i].set_active(false)
				Sfx.play("radio_off", t.global_position + Vector3(0, 7, 0), 0.0, 0.6)
				Game.say("A searchlight goes dark!", Game.COL_GOOD)
				Game.add_morale(5.0)
	if out != _lights_out:
		_lights_out = out
		_set_objective()
		if _lights_out >= 3:
			_open_gate()


func _open_gate() -> void:
	phase = Phase.CELLS
	_set_objective()
	await get_tree().create_timer(1.5, false).timeout
	if ended:
		return
	level.open_gate()
	Sfx.play("door_break", PrisonLevel.GATE, 4.0, 0.7, 0.0)
	Sfx.play("alarm", null, -6.0, 0.8, 0.0)
	Game.shake(0.4)
	Game.say("The searchlights are dark - our people have cut the gate lock!", Game.COL_GOLD)
	_radio("Lights out, gate open! Cell blocks A, B and C - break the doors. Ilya's in C, at the back.")
	civilians.liberate(Vector3(0, 0, 60), 60.0)
	_spawn_allies(Vector3(0, 0, 66), 4)
	Game.add_morale(10.0, "Blackwater's gate is open!")


# --- cell blocks -----------------------------------------------------------------------------------------------------

func _on_door_broken(_d: Destructible, i: int) -> void:
	_blocks_open += 1
	_set_objective()
	if ended:
		return
	var blk: Dictionary = PrisonLevel.BLOCKS[i]
	var at: Vector3 = doors[i].global_position + Basis(Vector3.UP, deg_to_rad(blk.rot)) * Vector3(0, 0, 2.5)
	Game.add_morale(10.0, "Cell block %s is open - the prisoners pour out!" % blk.id)
	Sfx.play("crowd_cheer", at, -4.0, 1.0, 0.05)
	civilians.crowd([at + Vector3(-3, 0, 2), at + Vector3(3, 0, 2)], 6, ["prisoner_a", "prisoner_b"])
	_spawn_allies(at, 3, ["prisoner_a", "prisoner_b"] if _prisoners_can_fight() else [])
	if blk.id == "C":
		_free_ilya(at)
	else:
		Game.talk("prisoner", ["Free! Give us their batons - we fight with you!",
			"They told us nobody ever leaves Blackwater. Watch us!"][_blocks_open % 2])
	if _blocks_open >= 3:
		_start_boss()


func _prisoners_can_fight() -> bool:
	return not Game.anim_meta("prisoner_a", "attack").is_empty()


func _free_ilya(at: Vector3) -> void:
	ilya = Ally.new()
	ilya.model_name = "rebel_a"
	ilya.display_name = "Ilya Sorn"
	ilya.named = true
	ilya.max_hp = 1100.0
	ilya.damage = 30.0
	ilya.position = at
	units_root.add_child(ilya)
	ilya.died.connect(func(_u):
		_ilya_state = 2
		Game.add_morale(-20.0, "Ilya Sorn has fallen!")
		Game.talk("dana", "Ilya... no. Don't stop now - get Marr!", "radio"))
	_ilya_state = 1
	player.add_fury(40.0)
	Game.talk("ilya", "%s! I knew you'd come. Give me a rifle - Marr is mine to see fall." % Game.player_short_name())


func _start_boss() -> void:
	if phase == Phase.BOSS or ended:
		return
	phase = Phase.BOSS
	_set_objective()
	await get_tree().create_timer(2.5, false).timeout
	if ended:
		return
	var at := PrisonLevel.WARDEN_HOUSE + Vector3(-4, 0, 9)
	_spawn_boss("marr", at)
	_spawn_squad(at + Vector3(-6, 0, 4), 6, [0.0, 0.0, 0.0, 0.0, 0.0, 1.0], false)
	_spawn_squad(at + Vector3(6, 0, 4), 7, [0.6, 0.2, 0.4, 0.0, 0.8], false)
	if not Game.skip_cutscenes:
		await cine.boss_entrance(boss)
		if ended or not is_instance_valid(boss):
			return
	boss.alert()
	Game.focus_changed.emit(boss)
	audio.set_mode("boss")
	Game.talk("player", "Your prison is empty, Warden. Only you are left.")


func _on_boss_phase(e: Enemy, p: int) -> void:
	if ended:
		return
	if p == 1:
		Game.talk("marr", "Dogs! TEAR THEM APART!")
		_spawn_squad(e.global_position + Vector3(-5, 0, 5), 4, [0.0, 0.0, 0.0, 0.0, 0.0, 1.0], true)
		_spawn_squad(e.global_position + Vector3(5, 0, 5), 5, [0.3, 0.0, 0.0, 0.0, 1.0], true)
	else:
		Game.talk("marr", "You can't fight what you can't see...")
		_radio("She's hiding in her own smoke - keep moving and watch your back!")
	Game.focus_changed.emit(e)


func _on_boss_died(_u: Unit) -> void:
	if ended:
		return
	phase = Phase.WON
	level.liberate_everything()
	stage_won("Warden Ilse Marr has fallen!", "Blackwater is open! Ilya is free - now the whole city must hear it.")


func _on_player_died(u: Unit) -> void:
	if not ended:
		phase = Phase.LOST
	super._on_player_died(u)


func _stage_tick(delta: float) -> void:
	_alarm_t -= delta
	_ev -= delta
	if _ev > 0.0:
		return
	_ev = 0.4
	if phase == Phase.LIGHTS:
		_check_lights()
	bonus[0][1] = alarms <= 1
	var speakers_up := 0
	for sp in level.speakers:
		if sp.active:
			speakers_up += 1
	bonus[1][1] = speakers_up == 0
	bonus[2][1] = _ilya_state == 1 and is_instance_valid(ilya) and not ilya.dead


func event_lines() -> PackedStringArray:
	var out := PackedStringArray()
	if ended:
		return out
	if _alarm_t > 0.0:
		out.append("ALARM!  The dogs are loose  -  alarms raised: %d" % alarms)
	if phase == Phase.LIGHTS:
		for b in beams:
			if b.active and b._seen > 0.15:
				out.append("A SEARCHLIGHT IS ON YOU - get out of the beam!")
				break
	if _ilya_state == 1 and is_instance_valid(ilya) and ilya.hp < ilya.max_hp * 0.4:
		out.append("PROTECT ILYA SORN  -  his health %d %%" % int(100.0 * ilya.hp / ilya.max_hp))
	return out


func map_markers() -> Array:
	var out: Array = []
	var lvl := level as PrisonLevel
	if phase == Phase.LIGHTS:
		for sl in lvl.searchlights:
			if sl.tower.standing():
				out.append([sl.tower.global_position, Color(1.0, 0.9, 0.35)])
		for b in beams:
			if b.active:
				out.append([b.aim, Color(1.0, 1.0, 0.8, 0.6)])
	elif phase == Phase.CELLS:
		for d in doors:
			if d.standing():
				out.append([d.global_position, Color(1.0, 0.6, 0.2)])
	if _ilya_state == 1 and is_instance_valid(ilya):
		out.append([ilya.global_position, Color(0.4, 1.0, 0.5)])
	return out
