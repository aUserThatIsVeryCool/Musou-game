extends BattleBase
## Stage 2: Blackwater Prison, at night. Knock out the three searchlight towers (if a beam catches the
## hero the alarm goes off and the dogs are let loose), get through the gate, smash open the three cell
## blocks to free the political prisoners and Ilya Sorn - then lead the breakout: out through the work
## gate and the exercise yard, down the quarry road past the garrison's roadblocks while the whole
## garrison of the town converges on it, to the quarry halt where Warden Ilse Marr makes her stand.

enum Phase { LIGHTS, CELLS, BREAKOUT, BOSS, WON, LOST }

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
	[Vector3(20, 0, -30), 8, [1.0, 0.3, 0.3, 0.0, 0.3, 0.0, 0.25]],
	[Vector3(0, 0, -36), 10, [0.6, 0.2, 0.4, 0.0, 0.8]],
	# the mounted police: the exercise yard and the lower town (the breakout)
	[Vector3(0, 0, -90), 2, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
	[Vector3(0, 0, -130), 2, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]],
]
## The lower town's garrison behind the north wall: shut out of the prison until the breakout opens the
## work gate (they take the field once the hero is inside the walls).
const NORTH_SQUADS := [
	[Vector3(-26, 0, -84), 12, [1.0, 0.2, 0.2, 0.0, 0.3]],
	[Vector3(26, 0, -96), 12, [1.0, 0.2, 0.2, 0.0, 0.3, 0.2, 0.25]],
	[Vector3(0, 0, -124), 12, [1.0, 0.2, 0.3]],
	[Vector3(44, 0, -126), 12, [1.0, 0.3, 0.2]],
	[Vector3(-52, 0, -126), 10, [1.0, 0.2, 0.1]],
	[Vector3(-60, 0, -147), 10, [1.0, 0.2, 0.1, 0.0, 0.2]],
	[Vector3(60, 0, -147), 10, [1.0, 0.2, 0.1, 0.0, 0.2]],
	[Vector3(0, 0, -160), 12, [1.0, 0.3, 0.3, 0.0, 0.4, 0.0, 0.25]],
	[Vector3(-30, 0, -184), 12, [1.0, 0.2, 0.2]],
	[Vector3(30, 0, -184), 12, [1.0, 0.2, 0.2, 0.0, 0.3]],
]
const ROADBLOCK_OFFICERS := ["Sergeant Major Krall", "Lieutenant Odo Fenn", "Captain Mira Stahl"]
## A roadblock's officer gives up the chase (and goes back behind his barricade) once his foe is this far.
const ROADBLOCK_LEASH := 18.0
## Defenders to beat at each roadblock (KOs made within ROADBLOCK_R of it) before its officer comes forward;
## the garrison keeps feeding columns to the roadblock under attack until then.
const ROADBLOCK_HOLD := [80, 100, 120]
const ROADBLOCK_R := 34.0
const ROADBLOCK_FEED := 9.0     # seconds between two columns sent to the roadblock under attack
const NORTH_GATE_REAR := PrisonLevel.NORTH_GATE + Vector3(0, 0, 7)   # Ilya and the prisoners wait here
const GATE_GUARDS := 5          # freed prisoners who hold the work gate with Ilya
const GATE_RELIEF := 8.0        # seconds until the next one runs over from the cells while soldiers are at the gate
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
var _ilya_hp_seen := 0.0
var _ilya_calm := 0.0          # seconds since Ilya last lost health
var gate_guards: Array = []    # the prisoners at the work gate, each in his own place in the half ring round Ilya
var _relief_t := 0.0
var _ev := 0.0
var _alarm_t := 0.0
var roadblocks: Array = []     # the officer of each roadblock once he has come forward (null before / once down)
var _blocks_cleared := 0       # = the roadblock under attack
var _block_left := 0           # its defenders still to beat before the officer comes forward
var _block_ko := 0             # Game.ko_count when last counted
var _feed_t := 0.0
var _lonely_t := 0.0           # how long the hero has stood at a barricade with nobody behind it


func stage_key() -> String:
	return "prison"


func _make_level() -> Level:
	return PrisonLevel.new()


func _start_time() -> float:
	return 0.46   # deep night


## A cold blue night: blue moonlight and air, the lamps and fires the only warm things.
func _mood() -> Dictionary:
	return {"sun": Color(1.0, 1.02, 1.02), "sun_energy": 1.12, "fog": Color(0.09, 0.12, 0.21), "fog_mix": 0.75, "fog_bright": 0.8,
		"horizon": Color(0.1, 0.14, 0.26), "sky_top": Color(0.01, 0.02, 0.06), "sky_mix": 0.7, "ambient": 0.95,
		"shadows": Color(0.9, 0.96, 1.1), "highlights": Color(1.0, 1.0, 1.02), "saturation": 0.9,
		"contrast": 1.1, "skies": [[0.0, "moon_clouds", 45.0]]}


func _start_allies() -> int:
	return 4


func _burning_spots() -> Array:
	return [Vector3(-12, 0, 50), Vector3(-40, 0, 18)]


## Stone everywhere: the walls throw the sound back; inside them (the courtyard, the exercise yard) it is
## wetter still, and wettest in the gateways through the walls.
func _ambience() -> void:
	Sfx.play_ambience("ambience_battle", -18.0)
	var inside := {"prison_interior_loop": -15.0, "prison_night_loop": -17.0, "battle_distant_loop": -29.0}
	var gate := {"prison_interior_loop": -10.0, "prison_night_loop": -19.0, "battle_distant_loop": -31.0}
	Sfx.set_space("prison", "stone_room", [
		{"rect": Rect2(-8, 22, 16, 16), "send": 0.45, "loops": gate},          # the main gateway
		{"rect": Rect2(-8, -70, 16, 12), "send": 0.45, "loops": gate},         # the work gate
		{"rect": Rect2(-PrisonLevel.WALL_X, PrisonLevel.WALL_N, PrisonLevel.WALL_X * 2.0,
				PrisonLevel.WALL_S - PrisonLevel.WALL_N), "send": 0.2, "loops": inside},   # the courtyard
		{"rect": PrisonLevel.YARD, "send": 0.2, "loops": inside},              # the exercise yard
	], {"prison_night_loop": -14.0, "wind_city_loop": -22.0, "battle_distant_loop": -24.0})


func radio_speaker() -> String:
	return "ilya" if _ilya_state == 1 else "dana"


func _setup_stage() -> void:
	# a machine-gun nest in the courtyard, aimed at the main gate.
	# Flank it: the gunner is open from the sides and the back.
	MgNest.create(level, units_root, Vector3(0, 0, 6), 0.0)
	enemy_cap = 300   # the smallest map: everything funnels down one quarry road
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
	for s in NORTH_SQUADS:
		queue_squad(s[0], s[1], s[2])
	# townsfolk on the road outside, too scared to come near the walls
	civilians.scatter([Vector3(-50, 0, 66), Vector3(50, 0, 66), Vector3(-26, 0, 72), Vector3(28, 0, 70),
		Vector3(-70, 0, -147), Vector3(70, 0, -147), Vector3(-30, 0, -180), Vector3(30, 0, -182)], 26)
	bonus = [["Raise no more than one alarm", true], ["Silence every loudspeaker", false],
		["Ilya Sorn survives", false]]


func intro_done() -> void:
	audio.set_mode("auto")
	_first_words()
	_radio("This is Dana. They dragged Ilya to Blackwater last night - cell block C.")
	_radio("Knock out the three searchlight towers. If a beam finds you, the whole garrison and their dogs come running.")
	Game.say("Knock out the searchlight towers - stay out of the beams!", Game.COL_GOLD)


func intro_data() -> Dictionary:
	return {"pts": [Vector3(-30, 40, -200), Vector3(20, 32, -160), Vector3(-30, 34, -100), Vector3(-20, 24, -50),
			Vector3(10, 18, -10), Vector3(24, 14, 26)], "side": 1.0,
		"looks": [PrisonLevel.HALT + Vector3(0, 2, 0), Vector3(0, 2, -120), Vector3(0, 4, -60), Vector3(0, 4, -40),
			Vector3(0, 2, 10), Vector3(0, 5, 46)],
		"title": "BLACKWATER PRISON", "subtitle": "The night after the Foundry",
		"lines": [["marr", "Lights out in Blackwater. Any prisoner seen at a window will be shot.", "broadcast"],
			["marr", "And the rebel Ilya Sorn will hang at dawn. Let the city watch.", "broadcast"]],
		"broadcast": true, "duration": 20.0}


func _set_objective() -> void:
	match phase:
		Phase.LIGHTS:
			Game.objective_changed.emit("Knock out the searchlight towers  (%d/3)" % _lights_out)
		Phase.CELLS:
			Game.objective_changed.emit("Break open the cell blocks  (%d/3)  -  Ilya is in block C" % _blocks_open)
		Phase.BREAKOUT:
			var n := PrisonLevel.ROADBLOCKS.size()
			var i := mini(_blocks_cleared, n - 1)
			if i < roadblocks.size() and is_instance_valid(roadblocks[i]):
				Game.objective_changed.emit("Break out! Bring down %s at roadblock %d/%d" % [
					roadblocks[i].display_name, i + 1, n])
			else:
				Game.objective_changed.emit("Break out! Beat the defenders of roadblock %d/%d  (%d left)" % [
					i + 1, n, maxi(_block_left, 0)])
		Phase.BOSS:
			Game.objective_changed.emit("Defeat Warden Ilse Marr")
		Phase.WON:
			Game.objective_changed.emit("Blackwater is open!")
		Phase.LOST:
			Game.objective_changed.emit("The uprising has been crushed")


func reinforce_active() -> bool:
	return phase == Phase.LIGHTS or phase == Phase.CELLS or phase == Phase.BREAKOUT


## The breakout brings the whole town garrison: columns come thick and fast.
func reinforce_interval() -> Vector2:
	return Vector2(10.0, 14.0) if phase == Phase.BREAKOUT else Vector2(18.0, 26.0)


func wave_interval() -> float:
	return 55.0 if phase == Phase.BREAKOUT else 110.0


func who_may_come() -> Array:
	var who := super.who_may_come()
	who[1] += ["prisoner_a", "prisoner_b"]
	return who


func reinforce_mix() -> Array:
	return [1.0, 0.3, 0.3, 0.0, 0.35, 0.3, 0.06]


func end_text(victory: bool) -> String:
	return "Blackwater is open. Ilya Sorn and hundreds of prisoners walk free into the night." if victory else \
			"The alarm bells ring over Blackwater... but the prisoners are still waiting. Try again."


func result_lines() -> Array:
	return [["Alarms raised", "%d" % alarms], ["Cell blocks opened", "%d / 3" % _blocks_open],
		["Roadblocks broken", "%d / %d" % [_blocks_cleared, PrisonLevel.ROADBLOCKS.size()]]]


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
	var at := _cell_door(i)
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
		_start_breakout()


## In front of the door of cell block `i`.
func _cell_door(i: int) -> Vector3:
	return doors[i].global_position + Basis(Vector3.UP, deg_to_rad(PrisonLevel.BLOCKS[i].rot)) * Vector3(0, 0, 2.5)


func _prisoners_can_fight() -> bool:
	return not Game.anim_meta("prisoner_a", "attack").is_empty()


func _free_ilya(at: Vector3) -> void:
	ilya = Ally.new()
	ilya.model_name = "rebel_a"
	ilya.size_spread = 0.0
	ilya.display_name = "Ilya Sorn"
	ilya.named = true
	ilya.max_hp = 1600.0
	ilya.damage = 30.0
	ilya.position = at
	units_root.add_child(ilya)
	ilya.make_vip()
	ilya.died.connect(func(_u):
		_ilya_state = 2
		Game.add_morale(-20.0, "Ilya Sorn has fallen!")
		Game.talk("dana", "Ilya... no. Don't stop now - get Marr!", "radio"))
	_ilya_state = 1
	player.add_fury(40.0)
	Game.talk("ilya", "%s! I knew you'd come. Give me a rifle - Marr is mine to see fall." % Game.player_short_name())


# --- the breakout ------------------------------------------------------------------------------------------------

func wanted() -> Array:
	return super.wanted() + roadblocks


## The cells are open: the prisoners break out to the north while the garrison of the town comes down on
## the prison. The work gate opens, the roadblocks on the quarry road are manned, the entrances switch to
## the lower town's, and the first wave is already marching.
func _start_breakout() -> void:
	if phase != Phase.CELLS or ended:
		return
	phase = Phase.BREAKOUT
	_set_objective()
	await get_tree().create_timer(2.0, false).timeout
	if ended:
		return
	var lvl := level as PrisonLevel
	lvl.open_north_gate()
	lvl.spawns = PrisonLevel.NORTH_SPAWNS
	Sfx.play("door_break", PrisonLevel.NORTH_GATE, 4.0, 0.6, 0.0)
	Sfx.play("alarm", null, -4.0, 0.8, 0.0)
	Game.shake(0.4)
	Game.talk("marr", "All units to Blackwater! Seal the quarry road - not one of them reaches the halt!", "broadcast")
	_radio("The work gate is open! Dana's train waits at the quarry halt - fight your way down the quarry road!")
	Game.say("BREAKOUT! Lead the prisoners through the work gate to the quarry halt.", Game.COL_GOLD)
	_ilya_hold(NORTH_GATE_REAR)
	if _ilya_state == 1:
		Game.talk("ilya", "I'll hold the work gate with the prisoners. Break the roadblocks - Dana's train won't wait!")
	# each roadblock is held by a squad that fights whoever comes to the barricade but never leaves it, so
	# the road has to be broken one roadblock at a time; its officer comes forward once enough of its
	# defenders are down
	for i in PrisonLevel.ROADBLOCKS.size():
		var at: Vector3 = PrisonLevel.ROADBLOCKS[i]
		roadblocks.append(null)
		for e in _spawn_squad(at + Vector3(0, 0, -4), 14 + i * 4, [1.0, 0.4, 0.4, 0.0, 0.5], false):
			_hold_roadblock(e, at)
	_block_left = ROADBLOCK_HOLD[0]
	_block_ko = Game.ko_count
	_feed_t = 6.0
	_set_objective()
	# the freed prisoners gather in the courtyard and follow the hero out
	_spawn_allies(PrisonLevel.NORTH_GATE + Vector3(0, 0, 8), 6, ["prisoner_a", "prisoner_b"] if _prisoners_can_fight() else [])
	_reinforce_t = 4.0
	_wave_t = 20.0
	Game.add_morale(8.0, "The prisoners break out!")


func _hold_roadblock(e: Enemy, at: Vector3) -> void:
	e.home = at + Vector3(randf_range(-6, 6), 0, randf_range(-8, 2))
	e.leash = ROADBLOCK_LEASH + 8.0


## Counts the KOs made at the roadblock under attack, brings its officer forward once its defenders are
## beaten, and meanwhile keeps feeding it columns from the lower town.
func _breakout_tick(dt: float) -> void:
	var i := _blocks_cleared
	if i >= PrisonLevel.ROADBLOCKS.size() or not is_instance_valid(player):
		return
	var at: Vector3 = PrisonLevel.ROADBLOCKS[i]
	var ko := Game.ko_count
	if player.global_position.distance_to(at) < ROADBLOCK_R and _block_left > 0 and ko > _block_ko:
		_block_left -= ko - _block_ko
		if _block_left <= 0:
			_officer_forward(i)
		_set_objective()
	_block_ko = ko
	if _block_left <= 0:
		return
	# nobody at the barricade any more and nobody coming: the officer steps forward instead of keeping everybody waiting
	var alone := player.global_position.distance_to(at) < ROADBLOCK_R * 0.7 \
			and not Game.units_near(at, ROADBLOCK_R, Game.TEAM_REGIME).any(func(u): return not u.dead and u.ground_y < 1.0)
	_lonely_t = _lonely_t + dt if alone else 0.0
	if _lonely_t > 5.0:
		_lonely_t = 0.0
		_block_left = 0
		_officer_forward(i)
		_set_objective()
		return
	_feed_t -= dt
	if _feed_t > 0.0:
		return
	_feed_t = ROADBLOCK_FEED / Game.difficulty
	var room := enemy_room()
	if room < 10:
		return
	# the entrance nearest the roadblock that is out of the hero's sight
	var from := Vector3.INF
	var best := INF
	for sp in PrisonLevel.NORTH_SPAWNS:
		var d: float = sp.distance_to(at)
		if sp.distance_to(player.global_position) < 40.0 or level.line_clear(sp, player.global_position):
			d += 500.0
		if d < best:
			best = d
			from = sp
	march(from, mini(randi_range(10, 13), room), reinforce_mix(), at)


func _officer_forward(i: int) -> void:
	var at: Vector3 = PrisonLevel.ROADBLOCKS[i]
	var o := _spawn_named(Enemy.Kind.OFFICER, at + Vector3(0, 0, -3), ROADBLOCK_OFFICERS[i])
	o.home = at + Vector3(0, 0, -3)
	o.leash = ROADBLOCK_LEASH
	o.died.connect(_on_roadblock_down.bind(i))
	roadblocks[i] = o
	for e in _spawn_squad(at + Vector3(0, 0, -6), 6, [0.6, 0.3, 0.6, 0.0, 0.6], false):
		_hold_roadblock(e, at)
	Sfx.play("whistle", at, 0.0, 1.0, 0.05)
	Game.say("%s takes command of the roadblock - bring the officer down!" % o.display_name, Game.COL_GOLD)
	Game.focus_changed.emit(o)


func _on_roadblock_down(_u: Unit, i: int) -> void:
	if ended or phase != Phase.BREAKOUT:
		return
	roadblocks[i] = null
	_blocks_cleared += 1
	if _blocks_cleared < PrisonLevel.ROADBLOCKS.size():
		_block_left = ROADBLOCK_HOLD[_blocks_cleared]
		_block_ko = Game.ko_count
		_feed_t = 4.0
	_set_objective()
	Game.add_morale(8.0, "Roadblock broken!")
	Sfx.play("crowd_cheer", null, -8.0, 1.0, 0.05)
	audio.breath(0.8)
	_spawn_allies(PrisonLevel.ROADBLOCKS[i] + Vector3(0, 0, 6), 3, ["prisoner_a", "prisoner_b"] if _prisoners_can_fight() else [])
	if _blocks_cleared >= PrisonLevel.ROADBLOCKS.size():
		_start_boss()
	else:
		_radio(["The yard gate is ours! Down the road - Mill Street is next.",
			"Mill Street is clear! One more roadblock before the halt."][_blocks_cleared - 1])


func _start_boss() -> void:
	if phase == Phase.BOSS or ended:
		return
	phase = Phase.BOSS
	_set_objective()
	await get_tree().create_timer(2.5, false).timeout
	if ended:
		return
	var at := PrisonLevel.HALT + Vector3(0, 0, 6)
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
	_to_boss("Your prison is empty, Warden, and the train is waiting. Only you are left.")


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


## During the breakout Ilya holds the work gate with a handful of freed prisoners, away from the columns that
## march on the roadblocks (the "Ilya Sorn survives" bonus is about getting him that far).
func _ilya_hold(at: Vector3) -> void:
	if _ilya_state != 1 or not is_instance_valid(ilya) or ilya.dead:
		return
	ilya.guard_home = true
	ilya.sturdy = 0.5   # behind the gate posts
	ilya.home = at
	ilya.guard_dir = Vector3(0, 0, -1)
	ilya.target = null
	gate_guards.resize(GATE_GUARDS)
	for i in GATE_GUARDS:
		_post_gate_guard(i, at)


## A freed prisoner comes from `from` and takes place `i` in the half ring in front of Ilya.
func _post_gate_guard(i: int, from: Vector3) -> void:
	var got := _spawn_allies(from, 1, [["prisoner_a", "prisoner_b"][i % 2]] if _prisoners_can_fight() else [])
	if got.is_empty():
		return
	var a: Ally = got[0]
	var out := Vector3.FORWARD.rotated(Vector3.UP, lerpf(-PI * 0.5, PI * 0.5, float(i) / (GATE_GUARDS - 1)))
	a.guard_home = true
	a.wakeful = true   # keeps running even far from the hero
	a.home = NORTH_GATE_REAR + out * 3.5
	a.guard_dir = out
	a.sturdy = 0.6
	a.uncounted = true   # they hold the gate on their own account
	Game.allies_total -= 1
	gate_guards[i] = a


## While soldiers are at the gate, prisoners from the cells fill the gaps one by one.
func _gate_relief(dt: float) -> void:
	_relief_t -= dt
	if _relief_t > 0.0 or _ilya_state != 1 or not is_instance_valid(ilya) or ilya.dead \
			or Game.units_near(ilya.global_position, 16.0, Game.TEAM_REGIME).is_empty():
		return
	for i in gate_guards.size():
		if not is_instance_valid(gate_guards[i]) or gate_guards[i].dead:
			_relief_t = GATE_RELIEF
			_post_gate_guard(i, _cell_door(2))
			return


## Ilya catches his breath between fights: after 6 s without a wound he slowly recovers (the breakout is long).
func _ilya_mend(dt: float) -> void:
	if _ilya_state != 1 or not is_instance_valid(ilya) or ilya.dead:
		return
	_ilya_calm = 0.0 if ilya.hp < _ilya_hp_seen - 0.5 else _ilya_calm + dt
	if _ilya_calm > 6.0 and ilya.hp < ilya.max_hp:
		ilya.hp = minf(ilya.max_hp, ilya.hp + ilya.max_hp * 0.03 * dt)
	_ilya_hp_seen = ilya.hp


func _stage_tick(delta: float) -> void:
	_alarm_t -= delta
	_ev -= delta
	if _ev > 0.0:
		return
	_ev = 0.4
	if phase == Phase.LIGHTS:
		_check_lights()
	elif phase == Phase.BREAKOUT:
		_breakout_tick(0.4)
	_ilya_mend(0.4)
	_gate_relief(0.4)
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
	elif phase == Phase.BREAKOUT:
		# the roadblock under attack (its officer once he is out), then the way on to the halt
		var i := _blocks_cleared
		if i < roadblocks.size():
			var r = roadblocks[i]
			out.append([r.global_position if is_instance_valid(r) and not r.dead else PrisonLevel.ROADBLOCKS[i],
				Color(1.0, 0.6, 0.2)])
		out.append([PrisonLevel.HALT, Color(0.4, 1.0, 0.5)])
	if _ilya_state == 1 and is_instance_valid(ilya):
		out.append([ilya.global_position, Color(0.4, 1.0, 0.5)])
	return out
