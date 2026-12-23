class_name TrainingYard
extends BattleBase
## The training yard (main menu > Training Yard): practise every move on straw dummies that never fall
## and show the damage of each string, and call up any soldier of the Directorate - or one of its
## commanders - to spar with (Pause > Training Options). No experience is earned here, no results are
## kept, and the hero is patched up before they can fall.

const MAX_SPARRING := 40       # called-up soldiers alive at once
const PATCH_UP_BELOW := 0.3    # the hero's health is topped up below this share

## The options last until the game is closed (a restart or a fighter switch keeps them).
static var fight_back := true
static var endless_fury := false
static var all_moves := false

var dummies: Array[TrainingDummy] = []
var nest: MgNest               # the machine-gun nest by the stores (manned on request)
var _patched := 0.0


func stage_key() -> String:
	return "yard"


func end_text(_victory: bool) -> String:
	return ""


func _make_level() -> Level:
	return TrainingLevel.new()


func _start_time() -> float:
	return 0.97   # a clear morning


## Fresh morning light under a pale sky: the one place in Kaldor without a fight.
func _mood() -> Dictionary:
	return {"sun": Color(1.0, 0.97, 0.9), "sun_energy": 1.15, "fog": Color(0.66, 0.68, 0.7), "fog_mix": 0.6,
		"fog_density": 0.6, "horizon": Color(0.9, 0.86, 0.8), "sky_mix": 0.4, "shadows": Color(0.97, 0.99, 1.04),
		"highlights": Color(1.05, 1.0, 0.93), "saturation": 1.06, "skies": [[0.0, "morning"], [1.0, "morning"]]}


func _start_allies() -> int:
	return 0


func _setup_stage() -> void:
	audio.use_tracks("music_explore", "music_battle2")
	day.target = 0.97
	if Settings.weather != 1:
		weather.clear_now()   # dry for drill unless the player wants it always raining
	Enemy.hold = not fight_back
	for p in TrainingLevel.DUMMIES:
		var d := TrainingDummy.new().setup_dummy()
		d.position = p
		d.rotation.y = 0.0   # facing south, towards the yard
		units_root.add_child(d)
		dummies.append(d)
	nest = MgNest.create(level, units_root, TrainingLevel.NEST, TrainingLevel.NEST_YAW, false)
	if all_moves:
		_apply_moves()


func _exit_tree() -> void:
	Enemy.hold = false


func _ambience() -> void:
	Sfx.play_ambience("ambience_battle", -26.0)
	Sfx.set_space("street", "plaza", [{"rect": TrainingLevel.BOUNDS_T}],
			{"wind_city_loop": -19.0, "battle_distant_loop": -30.0})


func intro_data() -> Dictionary:
	var s := level.player_start
	return {"pts": [Vector3(-26, 14, -30), Vector3(-10, 8, -6), s + Vector3(4, 4, 6)],
		"looks": [Vector3(0, 1.5, -27), Vector3(0, 1.4, -18), s + Vector3(0, 1.4, -4)],
		"title": Campaign.stage().title, "subtitle": Campaign.stage().place, "lines": [], "duration": 7.0}


func intro_done() -> void:
	audio.set_mode("auto")
	Game.say("Try your moves on the straw dummies. Pause > Training Options calls up soldiers to spar with.",
			Game.COL_GOLD)


func _set_objective() -> void:
	Game.objective_changed.emit("Training: practise on the dummies  -  Pause > Training Options to spar")


func reinforce_active() -> bool:
	return false


func wave_interval() -> float:
	return 0.0


func can_retake(_o: Outpost) -> bool:
	return false


func results(_victory: bool) -> Dictionary:
	return {}


func _stage_tick(delta: float) -> void:
	if not is_instance_valid(player) or player.dead:
		return
	if endless_fury and player.fury < Player.FURY_MAX and not (player.attack_name == "musou"
			and player.state == Unit.State.ATTACK):
		player.add_fury(Player.FURY_MAX)
	_patched -= delta
	if player.hp < player.max_hp * PATCH_UP_BELOW and _patched <= 0.0:
		_patched = 2.0
		player.heal(player.max_hp)
		Game.say("Patched up - keep going!", Game.COL_INFO)


## The hero fell all the same (a blow bigger than the patch-up margin): back on their feet in a moment.
func _on_player_died(_u: Unit) -> void:
	if ended:
		return
	ended = true
	Game.say("%s is carried off the yard..." % player.display_name, Game.COL_BAD)
	await get_tree().create_timer(1.6, true, false, true).timeout
	Campaign.restart()


# --- what the options panel calls ----------------------------------------------------------------------

## The options and spawn list over the pause menu (Hud calls this from "Training Options").
func open_options(parent: Node) -> Control:
	return TrainingPanel.open(parent, self)


## Soldiers called up to spar (the dummies not counted).
func sparring() -> Array:
	var out: Array = []
	for u in Game.units:
		if is_instance_valid(u) and u is Enemy and not u is TrainingDummy and not u.dead:
			out.append(u)
	return out


## Where called-up soldiers appear: in front of the hero, inside the sparring ring if possible.
func spawn_point() -> Vector3:
	var fwd := cam.flat_forward() if cam else -player.global_basis.z
	var p := player.global_position + fwd * 9.0
	var r: Rect2 = TrainingLevel.RING
	p.x = clampf(p.x, r.position.x + 2.0, r.end.x - 2.0)
	p.z = clampf(p.z, r.position.y + 2.0, r.end.y - 2.0)
	if p.distance_to(player.global_position) < 5.0:
		p = Vector3(r.get_center().x, 0, r.get_center().y)
	p.y = 0.0
	return p


## Calls up n soldiers of a kind. Returns how many came (the yard holds MAX_SPARRING).
func call_up(k: int, n: int = 1) -> int:
	var room := MAX_SPARRING - sparring().size()
	n = mini(n, room)
	var c := spawn_point()
	for i in n:
		var a := TAU * float(i) / maxf(n, 1)
		var p := c + (Vector3(cos(a), 0, sin(a)) * randf_range(1.0, 3.5) if n > 1 else Vector3.ZERO)
		if not level.is_open(p):
			p = c
		var e := Enemy.create(k)
		e.position = p
		e.rotation.y = atan2(player.global_position.x - p.x, player.global_position.z - p.z)
		if e.named:
			e.display_name = {Enemy.Kind.OFFICER: "Sparring Officer", Enemy.Kind.DUELIST: "Sparring Duelist"}.get(
					k, "Sparring Partner")
		units_root.add_child(e)
		e.aggro = true
		e.leash = 90.0
		Fx.dust(p + Vector3(0, 0.3, 0), 0.9)
	if n > 0:
		Sfx.event("enemy_alert", c + Vector3(0, 1.5, 0))
	return n


## Calls up a squad of mixed soldiers.
func call_squad() -> int:
	var n := 0
	for k in [Enemy.Kind.GRUNT, Enemy.Kind.GRUNT, Enemy.Kind.GRUNT, Enemy.Kind.GRUNT, Enemy.Kind.RIFLE,
			Enemy.Kind.RIFLE, Enemy.Kind.SHIELD, Enemy.Kind.SHIELD]:
		n += call_up(k)
	return n


## One of the four commanders (only one at a time).
func call_boss(id: String) -> bool:
	for u in sparring():
		if u is Boss:
			return false
	var b := Boss.new().setup_boss(id)
	b.position = spawn_point()
	b.rotation.y = atan2(player.global_position.x - b.position.x, player.global_position.z - b.position.z)
	units_root.add_child(b)
	b.aggro = true
	b.leash = 120.0
	Fx.dust(b.position + Vector3(0, 0.3, 0), 1.6)
	Sfx.event("enemy_alert", b.position + Vector3(0, 1.5, 0), 3.0, 0.8)
	return true


## Puts a gunner on the nest's machine gun; false if one is on it already.
func man_nest() -> bool:
	if nest == null or nest.manned():
		return false
	nest.man(units_root)
	return true


## Sends every called-up soldier away (they sink out of sight) and clears the dummies' tallies.
func clear_yard() -> int:
	var n := 0
	for u in sparring():
		(u as Enemy).vanish()
		n += 1
	for d in dummies:
		if is_instance_valid(d):
			d.reset_tally()
	return n


func set_fight_back(on: bool) -> void:
	fight_back = on
	Enemy.hold = not on


func set_endless_fury(on: bool) -> void:
	endless_fury = on


func set_all_moves(on: bool) -> void:
	all_moves = on
	_apply_moves()


## Level 30 (every move unlocked) or the fighter's own level.
func _apply_moves() -> void:
	if not is_instance_valid(player):
		return
	player.level = Progression.MAX_LEVEL if all_moves else player.start_level
	player._apply_level()
	player.heal(player.max_hp)
