extends Node
## Global game state: unit registry, spatial queries, melee "tokens",
## KO / combo counters, hitstop and the input map.

signal message(text: String, color: Color)
signal ko_changed(total: int)
signal combo_changed(hits: int)
signal objective_changed(text: String)
signal focus_changed(unit: Node)
signal shake_requested(amount: float)
signal morale_changed(value: float)
## A spoken line for the dialogue box. mode: "" (in person), "radio" or "broadcast".
signal dialogue(speaker: String, text: String, mode: String)
signal cinematic_changed(on: bool)

const TEAM_REBEL := 0
const TEAM_REGIME := 1
const TEAM_NEUTRAL := 2
const CELL := 4.0

## How hard the game is. Everything the regime has goes by this value: how hard its people hit, how much its officers and
## bosses can take, how big its columns are and how often they come.
const DIFFICULTIES := [["Easy", 0.78], ["Normal", 1.1], ["Hard", 1.5]]
const RAISED := 1.1          # that much more than it once was; not for the first boss (Boss)

const COL_INFO := Color(1.0, 0.92, 0.75)
const COL_GOOD := Color(0.55, 0.85, 1.0)
const COL_BAD := Color(1.0, 0.35, 0.3)
const COL_GOLD := Color(1.0, 0.8, 0.3)

var player: Node3D            # the fighter in the player's hands
var partner: Node3D           # the other one of the two (Duo), or null
var level: Node3D
var battle: Node3D
var units: Array = []
var ko_count := 0
var combo := 0
var max_combo := 0
var battle_time := 0.0
var in_battle := false
var difficulty: float = DIFFICULTIES[1][1]
var mouse_sensitivity := 1.0
var invert_y := false
var character := "mara"     # the fighter being played (Fighters.ORDER) ...
var second := "?"           # ... and who goes along with them ("": nobody, "?": the player has not been asked yet)
## True while the second fighter does something on their own (Player): it shakes no camera, stops no time, announces
## nothing and counts for no combo. The picture and the pace belong to the one in the player's hands.
var aside := false
## Battle morale, -100 (the Directorate dominates) .. +100 (the uprising is winning).
## Rebels hit harder and the regime's soldiers weaker the higher it is.
var morale := 0.0
# results screen counters
var damage_taken := 0.0
var blocks := 0      # blows stopped with the guard
var evades := 0      # red-flash attacks dodged at the last moment
var allies_total := 0
var allies_lost := 0
## True while a cut-scene runs: the player has no control, the AI and the mission clock pause.
var cinematic := false
## True while a finisher's film sets the pace of time itself (Finisher): slow motion from elsewhere waits.
var film := false
var skip_cutscenes := false   # automated tests
## Level of detail for big crowds (Crowd), created with the first unit of a battle.
var crowd: Crowd = null

var _grid: Dictionary = {}
var _combo_timer := 0.0
var _tokens: Dictionary = {}
var _models: Dictionary = {}
var _hitstop_serial := 0
var _slowmo_until := 0.0
var _held_until := -1.0          # time is held slow until then (hold_slow) ...
var _held := 1.0                 # ... at this pace


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_setup_input()
	_movie = not Engine.get_write_movie_path().is_empty()
	if _movie:
		# --fixed-fps is not visible to scripts: recorders that pass it set movie_step themselves
		# (tools/autotest.gd takes fps=N for this)
		movie_step = 1.0 / maxf(1.0, float(ProjectSettings.get_setting("editor/movie_writer/fps", 60)))
	process_priority = -1000   # the clock ticks before anything reads it


# --- clock -------------------------------------------------------------------------------

var _movie := false
var _movie_clock := 0.0
## Length of one recorded frame in Movie Maker mode (1 / fps of the video).
var movie_step := 1.0 / 60.0


## Seconds of unscaled time, for effects that must ignore slow motion (trails, zoom punches, sound
## spacing). Normally the wall clock; while recording a video (Movie Maker mode) every frame takes
## much longer than it lasts in the video, so the clock follows the recorded frames instead.
func clock() -> float:
	if _movie:
		return _movie_clock
	return Time.get_ticks_usec() / 1000000.0


## Every recorded frame lasts exactly 1/fps of the video. (Dividing `delta` by the time scale is not
## enough: a hit in the physics step can change the scale after this frame's delta was taken.)
func _process(_delta: float) -> void:
	if _movie:
		_movie_clock += movie_step
	if _held_until >= 0.0 and clock() > _held_until:      # nobody holds it any more
		_held_until = -1.0
		slowmo(_held, 0.25)


func reset() -> void:
	units.clear()
	_grid.clear()
	_tokens.clear()
	crowd = null
	ko_count = 0
	combo = 0
	max_combo = 0
	battle_time = 0.0
	player = null
	partner = null
	aside = false
	level = null
	battle = null
	in_battle = false
	morale = 0.0
	damage_taken = 0.0
	blocks = 0
	evades = 0
	allies_total = 0
	allies_lost = 0
	cinematic = false
	film = false
	_held_until = -1.0
	Engine.time_scale = 1.0


# --- assets -------------------------------------------------------------------

func model(model_name: String) -> PackedScene:
	if not _models.has(model_name):
		var path := "res://assets/models/%s.glb" % model_name
		if _coming.erase(model_name):
			_models[model_name] = ResourceLoader.load_threaded_get(path)
		else:
			_models[model_name] = load(path)
	return _models[model_name]


var _coming := {}                # models that are being loaded in the background

## Loads a model in the background, so that nothing halts when it is needed. Returns whether it is there.
func model_ready(model_name: String) -> bool:
	if _models.has(model_name):
		return true
	var path := "res://assets/models/%s.glb" % model_name
	if not _coming.has(model_name):
		if not ResourceLoader.exists(path) or ResourceLoader.load_threaded_request(path) != OK:
			return true                 # (whoever asks for it finds out)
		_coming[model_name] = true
	return ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_IN_PROGRESS


var _broken_in := {}

## Takes a model out of its box once, while the stage is being built: its materials are made and its pictures are there, so that whoever
## comes on in the middle of a battle only has to be placed.
func break_in(model_name: String) -> void:
	if _broken_in.has(model_name) or not ResourceLoader.exists("res://assets/models/%s.glb" % model_name):
		return
	_broken_in[model_name] = true
	var m: Node = model(model_name).instantiate()
	Uniforms.dress(m, model_name)
	CharShading.apply(m)
	m.free()


func anim_meta(model_name: String, anim_name: String) -> Dictionary:
	var m: Dictionary = AssetMeta.ANIMS.get(model_name, {})
	return m.get(anim_name, {})


# --- frame update ---------------------------------------------------------------

func _physics_process(delta: float) -> void:
	if get_tree().paused:
		return
	_rebuild_grid()
	if in_battle and not cinematic and not (battle and battle.ended):
		battle_time += delta
	if combo > 0:
		_combo_timer -= delta
		if _combo_timer <= 0.0:
			combo = 0
			combo_changed.emit(0)


func register(u: Node) -> void:
	units.append(u)
	if battle != null and (crowd == null or not is_instance_valid(crowd)):
		var root = battle.get("units_root")   # hidden with the units (the ending)
		if not root is Node3D:
			root = u.get_parent()
		if root is Node3D:
			crowd = Crowd.new()
			crowd.name = "Crowd"
			root.add_child.call_deferred(crowd)


## The crowd level of detail of the running battle, or null (none yet, or switched off).
func crowd_lod() -> Crowd:
	if crowd != null and is_instance_valid(crowd) and crowd.is_inside_tree() and Crowd.enabled:
		return crowd
	return null


func unregister(u: Node) -> void:
	units.erase(u)
	release_token_all(u)


## Cells are keyed by an int ((x + 32768) * 65536 + z + 32768): cheaper to hash than a Vector2i.
func _rebuild_grid() -> void:
	_grid.clear()
	for each in units:
		if not is_instance_valid(each):
			continue
		var u: Unit = each         # (here and below: a variable that knows its type is read faster)
		if u.dead or not u.is_inside_tree():   # (out of it: the stage is being left)
			continue
		var p := u.global_position
		var k := (floori(p.x / CELL) + 32768) * 65536 + floori(p.z / CELL) + 32768
		var cell = _grid.get(k)
		if cell == null:
			_grid[k] = [u]
		else:
			cell.append(u)


## Living units within radius r (XZ plane). team = -1 for all teams,
## otherwise only that team. exclude_team skips one team instead.
func units_near(pos: Vector3, r: float, team: int = -1, exclude_team: int = -1) -> Array:
	var out: Array = []
	var r2 := r * r
	var x0 := floori((pos.x - r) / CELL)
	var x1 := floori((pos.x + r) / CELL)
	var z0 := floori((pos.z - r) / CELL)
	var z1 := floori((pos.z + r) / CELL)
	for gx in range(x0, x1 + 1):
		var kx := (gx + 32768) * 65536 + 32768
		for gz in range(z0, z1 + 1):
			var cell = _grid.get(kx + gz)
			if cell == null:
				continue
			for each in cell:
				if not is_instance_valid(each):
					continue         # freed since the grid was built
				var u: Unit = each
				if team != -1 and u.team != team:
					continue
				if exclude_team != -1 and u.team == exclude_team:
					continue
				var p := u.global_position
				var dx := p.x - pos.x
				var dz := p.z - pos.z
				if dx * dx + dz * dz <= r2:
					out.append(u)
	return out


## What those who stand too close to `me` push it aside with, in metres a second (Unit._separation): the light give way to the
## heavy. The commonest question of all, so it is answered right from the grid, without a list in between.
func pressing(me: Unit) -> Vector3:
	var radius := me.radius
	var weight := me.weight
	var push := Vector3.ZERO
	var pos := me.global_position
	var r := radius + 0.9
	var r2 := r * r
	var z0 := floori((pos.z - r) / CELL)
	var z1 := floori((pos.z + r) / CELL)
	for gx in range(floori((pos.x - r) / CELL), floori((pos.x + r) / CELL) + 1):
		var kx := (gx + 32768) * 65536 + 32768
		for gz in range(z0, z1 + 1):
			var cell = _grid.get(kx + gz)
			if cell == null:
				continue
			for each in cell:
				if not is_instance_valid(each):
					continue
				var o: Unit = each
				var p := o.global_position
				var dx := pos.x - p.x
				var dz := pos.z - p.z
				var d2 := dx * dx + dz * dz
				if d2 > r2 or o == me:
					continue
				var least := radius + o.radius
				if d2 >= least * least:
					continue
				var dist := sqrt(d2)
				if dist < 0.01:
					dx = randf() - 0.5
					dz = randf() - 0.5
					dist = 0.01
				push += Vector3(dx, 0.0, dz) * ((least - dist) * 9.0 * o.weight / ((weight + o.weight) * dist))
	return push.limit_length(6.0)


func nearest_unit(pos: Vector3, r: float, team: int) -> Node:
	var best: Node = null
	var bd := INF
	for u in units_near(pos, r, team):
		var d: float = pos.distance_squared_to(u.global_position)
		if d < bd:
			bd = d
			best = u
	return best


func count_team(team: int) -> int:
	var n := 0
	for u in units:
		if is_instance_valid(u) and not u.dead and u.team == team:
			n += 1
	return n


# --- melee tokens: limits how many enemies attack one target at once -------------

func take_token(target: Node, holder: Node, max_n: int) -> bool:
	var id := target.get_instance_id()
	var holders: Array = _tokens.get(id, [])
	holders = holders.filter(func(h): return is_instance_valid(h) and not h.dead)
	if holder in holders:
		return true
	if holders.size() >= max_n:
		_tokens[id] = holders
		return false
	holders.append(holder)
	_tokens[id] = holders
	return true


## target is untyped on purpose: it may already have been freed (e.g. a wreck that faded out).
func release_token(target, holder: Node) -> void:
	if target == null or not is_instance_valid(target):
		return
	var id: int = target.get_instance_id()
	if _tokens.has(id):
		_tokens[id].erase(holder)


func release_token_all(holder: Node) -> void:
	for id in _tokens:
		_tokens[id].erase(holder)


# --- feedback ------------------------------------------------------------------------

func say(text: String, color: Color = COL_INFO) -> void:
	if not aside:
		message.emit(text, color)


## The same, even if it was the second fighter who set it off.
func say_anyway(text: String, color: Color = COL_INFO) -> void:
	message.emit(text, color)


## A character speaks (dialogue box with portrait). See Hud / DialogueBox for the speakers.
func talk(speaker: String, text: String, mode: String = "") -> void:
	dialogue.emit(speaker, text, mode)


## Hands the pace of time to a finisher's film, or takes it back.
func set_film(on: bool) -> void:
	film = on
	_hitstop_serial += 1   # whatever slow motion was on its way back lets go
	_slowmo_until = 0.0
	Engine.time_scale = 1.0
	FxAssets.apply_smoke()


func set_cinematic(on: bool) -> void:
	if cinematic == on:
		return
	cinematic = on
	cinematic_changed.emit(on)


## Controller vibration (if enabled in the settings). weak / strong motor 0..1, duration in seconds.
func rumble(weak: float, strong: float, duration: float) -> void:
	if aside or not Settings.vibration:
		return
	for d in Input.get_connected_joypads():
		Input.start_joy_vibration(d, clampf(weak, 0.0, 1.0), clampf(strong, 0.0, 1.0), duration)


func add_hit() -> void:
	if aside:
		return
	combo += 1
	_combo_timer = 2.2
	max_combo = maxi(max_combo, combo)
	combo_changed.emit(combo)


## A regime soldier is down (by the heroes or the rebels): counts for the stage and gives the fighter in the player's
## hands experience (more for officers, armoured cars and bosses, see Progression.ko_xp), and the one beside them a
## little of it (Duo.LEARNS).
func add_ko(xp: int = 2) -> void:
	ko_count += 1
	Campaign.deed("kos")
	ko_changed.emit(ko_count)
	for h in heroes():
		h.gain_xp(xp * Duo.LEARNS if h.partner else float(xp))
	if ko_count % 100 == 0:
		add_morale(3.0)   # the HUD makes a pop-up of the milestones (100, 250, 500, 1000...)


func add_morale(amount: float, reason: String = "") -> void:
	if battle != null and battle.ended:
		return
	var before := morale
	morale = clampf(morale + amount, -100.0, 100.0)
	if is_equal_approx(before, morale):
		return
	morale_changed.emit(morale)
	if reason != "":
		say("%s  (Morale %s%d)" % [reason, "+" if amount > 0 else "", int(round(amount))],
				COL_GOOD if amount > 0 else COL_BAD)


## Damage multiplier from morale for a team (the player's own blows are unaffected).
func morale_mult(team: int) -> float:
	if team == TEAM_REBEL:
		return 1.0 + morale / 100.0 * 0.35
	if team == TEAM_REGIME:
		return 1.0 - morale / 100.0 * 0.25
	return 1.0


## The fighter in the player's hands, or both, if there are two.
func heroes() -> Array:
	return [player, partner].filter(func(h): return h != null and is_instance_valid(h) and h is Player)


## Whoever fights beside the one in the player's hands (Duo), or null.
func pal() -> Player:
	return partner as Player if partner != null and is_instance_valid(partner) else null


## Who is being played right now (Fighters.ORDER): in a battle with two fighters it can be either.
func in_hand() -> String:
	return (player as Player).char_id if player != null and is_instance_valid(player) and player is Player else character


func player_short_name() -> String:
	var id := in_hand()
	return Fighters.short_name(id if Fighters.exists(id) else "mara")


func shake(amount: float) -> void:
	if not aside:
		shake_requested.emit(amount)


## Slow motion for a moment (real seconds), easing back to full speed at the end.
func slowmo(scale: float, duration: float) -> void:
	if film or aside:
		return
	_hitstop_serial += 1
	var serial := _hitstop_serial
	_slowmo_until = clock() + duration
	Engine.time_scale = scale
	Sfx.slow_motion(scale, duration)
	await get_tree().create_timer(duration * 0.7, true, false, true).timeout
	var steps := 6
	for i in steps:
		if serial != _hitstop_serial:
			return
		Engine.time_scale = lerpf(scale, 1.0, float(i + 1) / steps)
		await get_tree().create_timer(duration * 0.3 / steps, true, false, true).timeout
	if serial == _hitstop_serial:
		Engine.time_scale = 1.0


## Holds time at `scale` as long as this is called every frame. It runs on by itself a moment after the last call, whatever
## it was that ended it.
func hold_slow(scale: float) -> void:
	if aside:
		return
	if film:
		_held_until = -1.0
		return
	_hitstop_serial += 1
	_held = scale
	_held_until = clock() + 0.12
	_slowmo_until = _held_until
	Engine.time_scale = scale
	Sfx.slow_hold(scale)


## The difficulty a saved value stands for: the nearest one (they used to be 0.7, 1 and 1.4).
func difficulty_near(value: float) -> float:
	var best: float = DIFFICULTIES[1][1]
	for d in DIFFICULTIES:
		if absf(log(maxf(value, 0.1) / float(d[1]))) < absf(log(maxf(value, 0.1) / best)):
			best = d[1]
	return best


## Briefly slows time to sell heavy impacts.
func hitstop(duration: float = 0.06, scale: float = 0.05) -> void:
	if film or aside or clock() < _slowmo_until:
		return  # a slow-motion moment is already playing (or it is none of the player's business)
	_hitstop_serial += 1
	var serial := _hitstop_serial
	Engine.time_scale = scale
	await get_tree().create_timer(duration, true, false, true).timeout
	if serial == _hitstop_serial:
		Engine.time_scale = 1.0


# --- input map -------------------------------------------------------------------------

func _setup_input() -> void:
	_action("move_forward", [KEY_W, KEY_UP], [], [], [[JOY_AXIS_LEFT_Y, -1.0]])
	_action("move_back", [KEY_S, KEY_DOWN], [], [], [[JOY_AXIS_LEFT_Y, 1.0]])
	_action("move_left", [KEY_A, KEY_LEFT], [], [], [[JOY_AXIS_LEFT_X, -1.0]])
	_action("move_right", [KEY_D, KEY_RIGHT], [], [], [[JOY_AXIS_LEFT_X, 1.0]])
	_action("attack", [KEY_J], [MOUSE_BUTTON_LEFT], [JOY_BUTTON_X], [])
	_action("charge", [KEY_K], [MOUSE_BUTTON_RIGHT], [JOY_BUTTON_Y], [])
	_action("musou", [KEY_Q, KEY_L], [MOUSE_BUTTON_MIDDLE], [JOY_BUTTON_B], [])
	_action("dodge", [KEY_SPACE, KEY_SHIFT], [], [JOY_BUTTON_A], [[JOY_AXIS_TRIGGER_RIGHT, 1.0]])
	_action("pause", [KEY_ESCAPE, KEY_P], [], [JOY_BUTTON_START], [])
	_action("cam_reset", [KEY_R], [], [JOY_BUTTON_RIGHT_STICK], [])
	_action("lock_on", [KEY_TAB, KEY_F], [], [JOY_BUTTON_LEFT_SHOULDER], [])
	_action("toggle_hud", [KEY_H], [], [JOY_BUTTON_BACK], [])
	_action("photo_mode", [KEY_V], [], [], [])
	_action("map", [KEY_M], [], [JOY_BUTTON_DPAD_UP], [])
	_action("guard", [KEY_CTRL, KEY_U], [MOUSE_BUTTON_XBUTTON1], [], [[JOY_AXIS_TRIGGER_LEFT, 1.0]])
	_action("subweapon", [KEY_E], [], [JOY_BUTTON_RIGHT_SHOULDER], [])
	_action("swap", [KEY_T, KEY_G], [MOUSE_BUTTON_XBUTTON2], [JOY_BUTTON_DPAD_DOWN], [])
	_action("sub_next", [KEY_C], [MOUSE_BUTTON_WHEEL_DOWN], [JOY_BUTTON_DPAD_RIGHT], [])
	_action("sub_prev", [KEY_X], [MOUSE_BUTTON_WHEEL_UP], [JOY_BUTTON_DPAD_LEFT], [])
	_action("sub_1", [KEY_1], [], [], [])
	_action("sub_2", [KEY_2], [], [], [])
	_action("sub_3", [KEY_3], [], [], [])
	_action("sub_4", [KEY_4], [], [], [])
	_action("skip", [KEY_ENTER, KEY_SPACE, KEY_ESCAPE], [MOUSE_BUTTON_LEFT], [JOY_BUTTON_A, JOY_BUTTON_START], [])
	# in menus the engine itself knows only the stick and the D-pad of a gamepad: (A) chooses, (B) goes back
	_action("ui_accept", [], [], [JOY_BUTTON_A], [])
	_action("ui_cancel", [], [], [JOY_BUTTON_B], [])


func _action(action: String, keys: Array, mouse: Array, joy_buttons: Array, joy_axes: Array) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.25)
	for k in keys:
		var e := InputEventKey.new()
		e.physical_keycode = k
		InputMap.action_add_event(action, e)
	for b in mouse:
		var e := InputEventMouseButton.new()
		e.button_index = b
		InputMap.action_add_event(action, e)
	for b in joy_buttons:
		var e := InputEventJoypadButton.new()
		e.button_index = b
		InputMap.action_add_event(action, e)
	for a in joy_axes:
		var e := InputEventJoypadMotion.new()
		e.axis = a[0]
		e.axis_value = a[1]
		InputMap.action_add_event(action, e)
