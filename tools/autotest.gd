extends Node
## Automated smoke test: plays through the whole battle with scripted input
## and cheats, saving screenshots. Run with:
##   godot --path . res://tools/autotest.tscn -- <out_dir>

var out := "user://autotest"
var battle: Node
var t := 0.0
var step := 0
var _shot_i := 0
var _log: Array[String] = []


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		out = args[0]
	DirAccess.make_dir_recursive_absolute(out)
	battle = load("res://scenes/battle.tscn").instantiate()
	get_tree().root.add_child.call_deferred(battle)
	_run.call_deferred()


func log_line(s: String) -> void:
	var line := "[autotest %.1f] %s" % [Game.battle_time, s]
	print(line)
	var f := FileAccess.open(out + "/log.txt", FileAccess.READ_WRITE if FileAccess.file_exists(out + "/log.txt")
			else FileAccess.WRITE)
	if f:
		f.seek_end()
		f.store_line(line)
		f.close()


func shot(n: String) -> void:
	_shot_i += 1
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		img.save_png("%s/%02d_%s.png" % [out, _shot_i, n])
	log_line("%s  fps=%d  physics=%.1fms  process=%.1fms  units=%d  regime=%d  rebels=%d  KO=%d" % [n,
		Engine.get_frames_per_second(), Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0,
		Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0, Game.units.size(),
		Game.count_team(Game.TEAM_REGIME), Game.count_team(Game.TEAM_REBEL), Game.ko_count])


func wait(s: float) -> void:
	await get_tree().create_timer(s, false).timeout


func press(action: String, hold := 0.06) -> void:
	Input.action_press(action)
	await get_tree().create_timer(hold, false).timeout
	Input.action_release(action)


func combo(lights: int, charge: bool) -> void:
	for i in lights:
		await press("attack")
		await wait(0.16)
	if charge:
		await press("charge")
	await wait(0.9)


func teleport(p: Vector3, yaw := 0.0) -> void:
	var pl: Unit = Game.player
	pl.global_position = p
	pl.rotation.y = yaw + PI
	battle.cam.yaw = yaw
	battle.cam.global_position = p + Vector3(0, 1.6, 0)


func face_nearest_enemy() -> void:
	var pl: Unit = Game.player
	var e := Game.nearest_unit(pl.global_position, 30.0, Game.TEAM_REGIME) as Unit
	if e:
		var d := pl.flat_to(e.global_position)
		battle.cam.yaw = atan2(-d.x, -d.z)


func _run() -> void:
	await wait(0.5)
	var pl: Player = Game.player
	log_line("start: units=%d nav=%d" % [Game.units.size(), Game.level.nav_size])
	await wait(2.0)
	await shot("start_camp")
	# walk north up the avenue
	Input.action_press("move_forward")
	await wait(2.5)
	Input.action_release("move_forward")
	await shot("walking")
	# fight in the plaza
	teleport(Vector3(0, 0, 30), 0.0)
	await wait(1.5)
	for i in 4:
		face_nearest_enemy()
		await combo(i + 2, true)
	await shot("plaza_fight")
	pl.add_fury(100.0)
	face_nearest_enemy()
	await press("musou")
	await wait(0.9)
	await shot("musou")
	await wait(2.5)
	await shot("after_musou")
	await press("dodge")
	await wait(0.6)
	# outposts
	for o in battle.outposts:
		teleport(o.global_position + Vector3(-sign(o.global_position.x) * 18.0, 0, 0),
				-PI / 2.0 if o.global_position.x < 0 else PI / 2.0)
		await wait(2.0)
		for i in 2:
			face_nearest_enemy()
			await combo(4, true)
		if o == battle.outposts[0]:
			await shot("outpost_fight")
		o.strength = 1
		for e in o.garrison.duplicate():
			if is_instance_valid(e) and not e.dead:
				e.take_hit({"damage": 9999.0, "kind": "launch", "source": pl, "dir": Vector3.FORWARD, "guard_break": true})
				break
		await wait(1.5)
		if o == battle.outposts[0]:
			await shot("commander")
		if o.commander:
			o.commander.take_hit({"damage": 99999.0, "kind": "blast", "source": pl, "dir": Vector3.FORWARD, "guard_break": true})
		await wait(1.0)
		log_line("outpost %s team=%d captured=%d" % [o.title, o.team, battle.captured])
	await wait(4.0)
	log_line("phase=%d gate open" % battle.phase)
	teleport(Vector3(0, 0, -40), 0.0)
	await wait(4.0)
	await shot("gate")
	teleport(Vector3(0, 0, -64), 0.0)
	await wait(3.0)
	face_nearest_enemy()
	await combo(3, true)
	await shot("ministry")
	pl.hp = pl.max_hp
	if is_instance_valid(battle.boss):
		var b: Unit = battle.boss
		teleport(b.global_position + Vector3(0, 0, 7), 0.0)
		await wait(2.5)
		await shot("boss")
		b.take_hit({"damage": b.max_hp * 0.4, "kind": "heavy", "source": pl, "dir": Vector3.FORWARD})
		await wait(2.0)
		b.take_hit({"damage": b.max_hp * 0.35, "kind": "heavy", "source": pl, "dir": Vector3.FORWARD})
		await wait(2.0)
		await shot("boss_phase2")
		b.take_hit({"damage": b.max_hp, "kind": "blast", "source": pl, "dir": Vector3.FORWARD})
	await wait(3.5)
	teleport(Vector3(0, 0, -52), PI)
	battle.cam.yaw = 0.0
	await wait(1.0)
	await shot("victory")
	await wait(5.5)
	await shot("end_screen")
	log_line("done: KO=%d max_combo=%d phase=%d" % [Game.ko_count, Game.max_combo, battle.phase])
	get_tree().quit()
