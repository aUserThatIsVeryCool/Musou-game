extends Node
## Automated smoke test: plays through the whole battle with scripted input
## and cheats, saving screenshots. Covers lock-on, the new enemy types and
## every mission event. Run with:
##   godot --path . res://tools/autotest.tscn -- <out_dir> [mara|tomas]

var out := "user://autotest"
var battle: Node
var t := 0.0
var step := 0
var _shot_i := 0
var _log: Array[String] = []
var events_tested := false


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		out = args[0]
	if args.size() > 1:
		Game.character = args[1]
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


func kill(u: Unit, kind := "blast") -> void:
	if is_instance_valid(u) and not u.dead:
		u.take_hit({"damage": 99999.0, "kind": kind, "source": Game.player, "dir": Vector3.FORWARD,
			"guard_break": true})


func force_capture(o: Outpost) -> void:
	var pl: Player = Game.player
	o.strength = 1
	for e in o.garrison.duplicate():
		if is_instance_valid(e) and not e.dead and e != o.commander:
			kill(e, "launch")
			break
	await wait(1.5)
	if o.commander:
		kill(o.commander)
	pl.hp = pl.max_hp
	await wait(1.0)


func _run() -> void:
	await wait(0.5)
	var pl: Player = Game.player
	log_line("start: character=%s units=%d nav=%d snipers=%d" % [pl.char_id, Game.units.size(),
		Game.level.nav_size, Game.units.filter(func(u): return u is Enemy and u.kind == Enemy.Kind.SNIPER).size()])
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
	# lock-on
	await press("lock_on")
	await wait(0.6)
	log_line("lock-on target: %s" % (pl.lock_target.display_name if pl.lock_target and pl.lock_target.named
		else str(pl.lock_target)))
	face_nearest_enemy()
	await combo(3, false)
	await shot("lock_on")
	await press("lock_on")
	# a flamethrower trooper
	var fl: Array = battle._spawn_squad(pl.global_position + pl.forward() * 7.0, 1, [0.0, 0.0, 0.0, 1.0], true)
	await wait(4.0)
	await shot("flamer")
	log_line("flamer kind=%d hp=%.0f  player hp=%.0f" % [fl[0].kind, fl[0].hp, pl.hp])
	kill(fl[0])
	await wait(1.2)
	log_line("morale=%.1f" % Game.morale)
	pl.hp = pl.max_hp
	pl.add_fury(100.0)
	face_nearest_enemy()
	await press("musou")
	await wait(0.9)
	await shot("musou")
	await wait(2.5)
	await shot("after_musou")
	await press("dodge")
	await wait(0.6)
	# outposts (+ the events they trigger)
	for o in battle.outposts:
		teleport(o.global_position + Vector3(-sign(o.global_position.x) * 18.0, 0, 0),
				-PI / 2.0 if o.global_position.x < 0 else PI / 2.0)
		await wait(2.0)
		for i in 2:
			face_nearest_enemy()
			await combo(4, true)
		if o == battle.outposts[0]:
			await shot("outpost_fight")
			await _test_sniper(o)
		await force_capture(o)
		log_line("outpost %s team=%d captured=%d" % [o.title, o.team, battle.captured])
		if battle.captured == 1:
			await _test_ilya()
		if battle.captured == 2 and not events_tested:
			events_tested = true
			await _test_counterattack()
			await _test_convoy()
			await _test_apc()
	for o in battle.outposts:  # anything lost to a counterattack is taken back
		if o.team != Game.TEAM_REBEL:
			teleport(o.global_position + Vector3(0, 0, 14), 0.0)
			await wait(1.0)
			await force_capture(o)
			log_line("re-captured %s team=%d captured=%d" % [o.title, o.team, battle.captured])
	await wait(4.0)
	log_line("phase=%d gate_open=%s gate_timer=%.0f" % [battle.phase, Game.level.gate_open, battle._gate_timer])
	teleport(Vector3(0, 0, -40), 0.0)
	await wait(4.0)
	await shot("gate")
	# the gate timer runs out: the gate closes and reopens
	battle._gate_timer = 0.05
	await wait(1.5)
	log_line("gate closed: open=%s reopen_in=%.0f morale=%.1f" % [Game.level.gate_open, battle._gate_reopen,
		Game.morale])
	await shot("gate_closed")
	battle._gate_reopen = 0.05
	await wait(1.5)
	log_line("gate reopened: open=%s timer=%.0f" % [Game.level.gate_open, battle._gate_timer])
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
	log_line("done: KO=%d max_combo=%d phase=%d morale=%.1f events: ilya=%d convoy=%d apc=%d counter=%d" % [
		Game.ko_count, Game.max_combo, battle.phase, Game.morale, battle._ilya_state, battle._convoy_state,
		battle._apc_state, battle._counter_n])
	get_tree().quit()


func _test_sniper(o: Outpost) -> void:
	var sn: Enemy = null
	for e in o.garrison:
		if is_instance_valid(e) and not e.dead and e.kind == Enemy.Kind.SNIPER:
			sn = e
			break
	if sn == null:
		log_line("sniper: none found")
		return
	var pl: Player = Game.player
	var to := sn.global_position - o.global_position
	to.y = 0.0
	teleport(o.global_position + to.normalized() * (to.length() + 16.0), 0.0)
	var d := pl.flat_to(sn.global_position)
	battle.cam.yaw = atan2(-d.x, -d.z)
	battle.cam.pitch = -0.1
	sn.alert()
	sn.cooldown = 0.0
	await wait(1.4)
	await shot("sniper_aim")
	log_line("sniper: y=%.1f state=%d attack=%s t=%.2f target=%s laser=%s" % [sn.global_position.y, sn.state,
		sn.attack_name, sn.attack_t(), sn.target, sn._laser.visible if sn._laser else false])
	await wait(1.5)
	pl.hp = pl.max_hp
	teleport(sn.global_position - Vector3(0, sn.global_position.y, 0) + to.normalized() * 2.6, 0.0)
	pl.face_now(pl.flat_to(sn.global_position))
	battle.cam.yaw = atan2(to.x, to.z)
	for i in 4:
		if not is_instance_valid(sn) or sn.ground_y < 1.0:
			break
		pl.hp = pl.max_hp
		pl.state = Unit.State.IDLE
		pl.face_now(pl.flat_to(sn.global_position))
		await press("attack")
		await wait(0.7)
	log_line("sniper after tower strike: y=%.1f ground_y=%.1f dead=%s" % [sn.global_position.y if is_instance_valid(sn)
		else -1.0, sn.ground_y if is_instance_valid(sn) else -1.0, sn.dead if is_instance_valid(sn) else true])


func _test_ilya() -> void:
	await wait(1.0)
	if battle.ilya == null:
		log_line("ilya: not spawned (state %d)" % battle._ilya_state)
		return
	teleport(battle.ilya.global_position + Vector3(0, 0, 9), 0.0)
	await wait(2.0)
	await shot("ilya_ambush")
	log_line("ilya: state=%d hp=%.0f ambush=%d" % [battle._ilya_state, battle.ilya.hp, battle._ilya_ambush.size()])
	for e in battle._ilya_ambush.duplicate():
		kill(e)
	await wait(1.5)
	log_line("ilya: state=%d (2 = rescued) morale=%.1f" % [battle._ilya_state, Game.morale])


func _test_counterattack() -> void:
	var target: Outpost = battle.outposts[0]
	battle._start_counterattack()
	if battle._counter.is_empty():
		log_line("counterattack: not started")
		return
	var c: Dictionary = battle._counter
	log_line("counterattack on %s by %s" % [c.outpost.title, c.officer.display_name])
	var off: Enemy = c.officer
	off.global_position = c.outpost.global_position + Vector3(2, 0, 0)
	off.home = off.global_position
	await wait(11.5)
	log_line("counterattack: outpost team=%d captured=%d morale=%.1f" % [c.outpost.team, battle.captured, Game.morale])
	if target != c.outpost:
		pass


func _test_convoy() -> void:
	await wait(1.0)
	if battle._convoy_state != 1:
		log_line("convoy: state %d" % battle._convoy_state)
		return
	await wait(4.0)
	log_line("convoy: d=%.1f / %.1f prisoners=%d escort=%d" % [battle._convoy_d, battle._convoy_len,
		battle.prisoners.size(), battle._escort.size()])
	teleport(battle._convoy_pos + Vector3(0, 0, 10), 0.0)
	var d: Vector3 = Game.player.flat_to(battle._convoy_pos)
	battle.cam.yaw = atan2(-d.x, -d.z)
	await wait(1.5)
	await shot("convoy")
	for e in battle._escort.duplicate():
		kill(e)
	await wait(1.0)
	await shot("convoy_freed")
	await wait(2.5)
	log_line("convoy: state=%d (2 = freed) morale=%.1f rebels=%d" % [battle._convoy_state, Game.morale,
		Game.count_team(Game.TEAM_REBEL)])


func _test_apc() -> void:
	var t0 := Game.battle_time
	while not is_instance_valid(battle.apc) and Game.battle_time - t0 < 12.0:
		await wait(0.5)
	if not is_instance_valid(battle.apc):
		log_line("apc: not spawned")
		return
	var car: ArmoredCar = battle.apc
	if car == null:
		log_line("apc: not spawned")
		return
	var pl: Player = Game.player
	teleport(car.global_position + car.forward() * 14.0, 0.0)
	var d := pl.flat_to(car.global_position)
	battle.cam.yaw = atan2(-d.x, -d.z)
	await wait(3.0)
	await shot("armored_car")
	face_nearest_enemy()
	await combo(3, true)
	log_line("apc: hp=%.0f/%.0f player hp=%.0f" % [car.hp, car.max_hp, pl.hp])
	kill(car)
	await wait(1.2)
	await shot("armored_car_destroyed")
	pl.hp = pl.max_hp
	log_line("apc: state=%d morale=%.1f" % [battle._apc_state, Game.morale])
