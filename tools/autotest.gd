extends Node
## Automated smoke test: plays through the whole battle with scripted input
## and cheats, saving screenshots. Covers lock-on, the new enemy types and
## every mission event. Run with:
##   godot --path . res://tools/autotest.tscn -- <out_dir> [<fighter>] [cine] [rain|clear] [stage=<id>]
## stage=foundry / prison / radio / harbour / dam plays that campaign stage instead of the Battle of Kaldor.
## second=<fighter> takes a second fighter along (Duo): every few seconds the two trade places for a moment.
## "cine" plays the cut-scenes (intro, entrances, ending) instead of skipping them;
## "quick" takes the camps without fighting them down first (Foundry, Radio, Harbour);
## "cineonly" shows only the cut-scenes and a liberated district, "introonly" only the intro.
## "stress=<n>" is a crowd benchmark on the Kaldor map: it keeps <n> Directorate soldiers (plus
## rebels) about the city for "secs=<s>" seconds (default 60) while the hero fights his way round,
## and logs frame times, fully simulated / crowd units and draw calls. "nolod" switches the crowd
## level of detail off (everybody fully simulated) for comparison; "shots" saves crowd screenshots.

var out := "user://autotest"
var battle: Node
var t := 0.0
var step := 0
var _shot_i := 0
var _log: Array[String] = []
var events_tested := false
var cine := false
var cine_only := false
var quick := false          # no long fights before a camp is taken
var intro_only := false
var ui_test := false
var _hp_held := false   # the UI test shows low health: _keep_alive leaves it alone
var ally_test := false
var tower_test := false
var touch_test := false
var photo_test := false
var danger_test := false
var fear_test := false
var stage := "kaldor"
var _t_load := 0
# performance over the play-through (sampled once a second by _monitor)
var _perf := {"min_fps": 100000, "fps_sum": 0.0, "n": 0, "max_phys": 0.0, "phys_sum": 0.0, "max_regime": 0,
	"max_units": 0, "slow": 0}


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		out = args[0]
	if args.size() > 1:
		Game.character = args[1]
	cine_only = "cineonly" in args
	intro_only = "introonly" in args
	ui_test = "uitest" in args
	Settings.tips_persist = false   # prompts show as for a new player, and the saved counts stay as they are
	Settings.tips = {}
	ally_test = "allytest" in args
	tower_test = "towertest" in args
	touch_test = "touch" in args
	photo_test = "phototest" in args
	danger_test = "dangertest" in args
	fear_test = "feartest" in args
	if touch_test:
		Settings.touch_controls = 1
	quick = "quick" in args
	cine = "cine" in args or cine_only or intro_only
	Game.skip_cutscenes = not cine
	if "rain" in args:
		Settings.weather = 1
	elif "clear" in args:
		Settings.weather = 0
	for a in args:
		if String(a).begins_with("stage="):
			stage = String(a).substr(6)
		elif String(a).begins_with("second="):
			Game.second = String(a).substr(7)
			Fighters.all_open = true         # whoever it is (nobody is won over for good by that)
		elif String(a).begins_with("stress="):
			stress = int(String(a).substr(7))
		elif String(a).begins_with("secs="):
			stress_secs = float(String(a).substr(5))
		elif String(a).begins_with("crowdr="):
			Crowd.radius_override = float(String(a).substr(7))
		elif String(a).begins_with("detail="):
			Settings.crowd_detail = int(String(a).substr(7))
		elif String(a).begins_with("fps="):
			# Movie Maker: --fixed-fps is hidden from scripts, so a recording made with it passes the same
			# rate here, or the unscaled clock (sound spacing, trails, zoom punches) runs at the wrong speed
			Game.movie_step = 1.0 / maxf(1.0, float(String(a).substr(4)))
		elif String(a).begins_with("gore="):
			Settings.gore = clampi(int(String(a).substr(5)), 0, 2)   # blood and gore: 0 off, 1 blood, 2 full
	if "nolod" in args:
		Crowd.enabled = false
	stress_shots = "shots" in args
	stress_calm = "calm" in args
	DirAccess.make_dir_recursive_absolute(out)
	Campaign.current = maxi(0, Campaign.index_of(stage))
	_t_load = Time.get_ticks_msec()
	battle = load(String(Campaign.stage().scene)).instantiate()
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
		# from behind, so shields and parries cannot stop the test's shortcuts
		u.take_hit({"damage": 99999.0, "kind": kind, "source": Game.player, "dir": u.forward(),
			"guard_break": true})


## With the cut-scenes on, a beaten boss waits on one knee for the last blow (Finisher): steps up to them, strikes and
## waits until the film is over.
func finish(u: Unit) -> void:
	if not cine or not is_instance_valid(u):
		return
	await wait(0.7)
	if not is_instance_valid(u) or not u.broken:
		log_line("finisher: %s is not waiting for one" % ("nobody" if not is_instance_valid(u) else str(u.name)))
		return
	teleport(u.global_position + Vector3(0, 0, 5.6 if u is ArmoredCar else 2.6), 0.0)
	await wait(0.3)
	await press("attack")
	var f: Finisher = battle.finisher
	var t0 := 0.0
	while not f.playing and is_instance_valid(u) and u.broken and t0 < 10.0:
		await wait(0.1)
		t0 += 0.1
	var began := f.playing
	while f.playing and t0 < 60.0:
		await wait(0.1)
		t0 += 0.1
	log_line("finisher %s: film=%s dead=%s cinematic=%s time=%.2f hero invuln=%s" % [f.take if began else "-", began,
		not is_instance_valid(u) or u.dead, Game.cinematic, Engine.time_scale, (Game.player as Unit).invuln])


func force_capture(o: Outpost) -> void:
	var pl: Player = Game.player
	o.strength = 1
	for e in o.garrison.duplicate():
		if is_instance_valid(e) and not e.dead and not e.broken and e != o.commander:
			kill(e, "launch")
			break
	await wait(1.5)
	if is_instance_valid(o.commander):
		kill(o.commander)
	pl.hp = pl.max_hp
	await wait(1.0)
	# an officer struck down at arm's length kneels first and falls a few seconds later (Finisher)
	var t0 := 0.0
	while o.team == Game.TEAM_REGIME and t0 < 14.0 and o.garrison.any(func(e): return is_instance_valid(e) and e.broken):
		await wait(0.5)
		t0 += 0.5
		if is_instance_valid(o.commander) and not o.commander.dead and not o.commander.broken:
			kill(o.commander)
	if o.team == Game.TEAM_REGIME:
		log_line("not taken: %s strength=%d garrison=%s commander=%s room=%d" % [o.title, o.strength,
			o.garrison.map(func(e): return "gone" if not is_instance_valid(e) else "%s%s %.0fm" % [e.display_name,
				" (kneeling)" if e.broken else (" (dead)" if e.dead else ""), e.global_position.distance_to(o.global_position)]),
			"none" if not o.commander_spawned else ("gone" if not is_instance_valid(o.commander) else str(o.commander.global_position.round())),
			battle.enemy_room()])


## Films keep the real time, however fast the test runs: waits for the end of the one that is running.
func film_over(limit := 120.0) -> void:
	var t0 := Time.get_ticks_msec()
	while Game.cinematic and (Time.get_ticks_msec() - t0) / 1000.0 < limit:
		await get_tree().process_frame


## Waits until the running cut-scene has finished, taking a few screenshots on the way.
func wait_cine(n: String, limit: float, shots: Array = []) -> void:
	var t0 := Time.get_ticks_msec()
	var si := 0
	await get_tree().process_frame
	log_line("cut-scene %s: playing=%s cinematic=%s" % [n, battle.cine.playing, Game.cinematic])
	var titled := false
	while Game.cinematic and battle.cine.playing != "ending_done" and (Time.get_ticks_msec() - t0) / 1000.0 < limit:
		if si < shots.size() and battle.cine.elapsed > float(shots[si]):
			await shot("cine_%s_%d" % [n, si])
			si += 1
		# title cards run on real time, which at a few frames per second is much faster than the camera
		# time the shots above use, so catch them separately
		elif not titled and battle.hud._title_box.modulate.a > 0.97:
			titled = true
			await shot("cine_%s_title" % n)
		await get_tree().process_frame
	log_line("cut-scene %s over after %.1f s real, %.1f s camera time (cinematic=%s, playing=%s)" % [n,
		(Time.get_ticks_msec() - t0) / 1000.0, battle.cine.elapsed, Game.cinematic, battle.cine.playing])


func lit_count() -> int:
	return Game.level.buildings.filter(func(b): return b.get("lit", false)).size()


## The scripted hero doesn't defend itself; at a few frames per second (software rendering) the
## soldiers would win, so keep it alive.
func _keep_alive() -> void:
	while is_inside_tree():
		var pl := Game.player as Player
		if is_instance_valid(pl) and not pl.dead and pl.hp < pl.max_hp * 0.5 and not _hp_held:
			pl.hp = pl.max_hp
			pl.hp_changed.emit(pl.hp, pl.max_hp)
		await get_tree().create_timer(0.25, false).timeout


## With a second fighter along: every few seconds the two trade places, in the middle of whatever is going on, and back
## again a moment later (the steps of this test go on with the first one). It does not wait the half minute between two swaps.
func _swapper() -> void:
	while is_inside_tree() and battle.duo:
		await wait(8.0)
		battle.duo._again = 0.0
		if battle.ended or Game.cinematic or not battle.duo.can_swap():
			continue
		var before := Game.player
		await press("swap")
		await wait(1.0)
		battle.duo._again = 0.0
		for i in 40:
			if Game.player == before or battle.ended:
				break
			await press("swap")
			await wait(0.15)


## Samples frame rate, physics time and the number of soldiers once a second (after the first seconds).
func _monitor() -> void:
	await get_tree().create_timer(4.0, false).timeout
	while is_inside_tree():
		var fps := Engine.get_frames_per_second()
		var ph := Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0
		_perf.min_fps = mini(_perf.min_fps, fps)
		_perf.fps_sum += fps
		_perf.n += 1
		_perf.max_phys = maxf(_perf.max_phys, ph)
		_perf.phys_sum += ph
		if ph > 16.7:
			_perf.slow += 1
		if ph > 100.0:
			log_line("hitch: physics %.0f ms  units=%d regime=%d" % [ph, Game.units.size(), Game.count_team(Game.TEAM_REGIME)])
		_perf.max_regime = maxi(_perf.max_regime, Game.count_team(Game.TEAM_REGIME))
		_perf.max_units = maxi(_perf.max_units, Game.units.size())
		_check_corpses(battle)
		_check_walls()
		await get_tree().create_timer(1.0, false).timeout


## Nobody may stay hanging on a wall or a prop: who wants to walk, touches something and has not got on for a second.
var _walls := {"walk": 0, "hang": 0, "worst": 0, "who": "-"}
var _walls_at := {}          # unit id -> [where it was a second ago, for how many seconds it has been hanging there]
func _check_walls() -> void:
	var now := {}
	for u in Game.units:
		if not is_instance_valid(u) or u.dead or u == Game.player or u.crowd or u.dormant or u.state != Unit.State.MOVE \
				or u.move_dir.length() * u.move_speed < 1.2:
			continue
		var id: int = u.get_instance_id()
		var old: Array = _walls_at.get(id, [Vector3.INF, 0])
		var hung: int = old[1] + 1 if u.is_on_wall() and u.global_position.distance_to(old[0]) < 0.25 else 0
		now[id] = [u.global_position, hung]
		_walls.walk += 1
		_walls.hang += 1 if hung > 0 else 0
		if hung > _walls.worst:
			_walls.worst = hung
			_walls.who = "%s at (%.0f, %.0f)" % [Enemy.Kind.keys()[u.kind] if u is Enemy else u.name, u.global_position.x, u.global_position.z]
	_walls_at = now


## Bodies must come to rest in a lying pose: a corpse still in the "air" (falling) pose that has not
## moved up or down for a second is lying on the ground or on something, frozen mid-fall.
var _corpses := {"seen": 0, "stuck": 0}
func _check_corpses(n: Node) -> void:
	for c in n.get_children():
		if c is Unit:
			var u := c as Unit
			if u.dead and not u.sinking:
				if not u.has_meta("_at_y"):
					_corpses.seen += 1
				elif u.cur_anim == "air" and absf(u.global_position.y - float(u.get_meta("_at_y"))) < 0.01 \
						and not u.has_meta("_stuck") and (u.model == null or u.model.visible):   # not torn apart
					u.set_meta("_stuck", true)
					_corpses.stuck += 1
					if _corpses.stuck <= 5:
						log_line("corpse frozen: %s y=%.2f ground=%.2f vy=%.2f floor=%s state=%d" % [u.name,
								u.global_position.y, u.ground_y, u.vy, u.is_on_floor(), u.state])
				u.set_meta("_at_y", u.global_position.y)
		elif c.get_child_count() > 0 and not c is Unit:
			_check_corpses(c)


func log_perf() -> void:
	var n := maxi(1, _perf.n)
	log_line("perf: fps min=%d avg=%.0f  physics max=%.1fms avg=%.1fms (%d s over 16.7 ms)  regime max=%d (battle max_alive=%d) units max=%d  time=%.0f s" % [
		_perf.min_fps, _perf.fps_sum / n, _perf.max_phys, _perf.phys_sum / n, _perf.slow, _perf.max_regime,
		battle.max_alive, _perf.max_units, Game.battle_time])
	log_line("ai: %s" % JSON.stringify(Enemy.ai_stats))
	log_line("corpses: %d seen, %d frozen in the falling pose" % [_corpses.seen, _corpses.stuck])
	if battle.duo:
		var pal: Player = battle.duo.pal()
		log_line("pair: %s and %s, traded places %d times, Fury together %d times, experience +%d and +%d" % [battle.player.char_id,
			pal.char_id, battle.duo.swaps, battle.duo.unleashed, battle.player.xp_gained, pal.xp_gained])
	log_line("walls: %.2f %% of the walking time spent hanging on one (longest: %d s, %s)" % [
		100.0 * _walls.hang / maxf(1.0, _walls.walk), _walls.worst, _walls.who])
	log_line("gore: %s" % JSON.stringify(Dismember.stats))


## An open spot near `p` (the hero is teleported there instead of walking).
func open_near(p: Vector3, r := 3.0) -> Vector3:
	p.y = 0.0
	if Game.level.is_open(p):
		return p
	for ring in range(1, 6):
		for k in 12:
			var a := TAU * k / 12.0
			var q := p + Vector3(cos(a), 0, sin(a)) * r * ring
			if Game.level.is_open(q):
				return q
	return p


## The scripted hero fights round `center` for up to `limit` seconds or until `done` returns true: it goes
## for the thickest knot of soldiers within `radius` of `center` (teleporting stands in for walking there),
## strings combos and lets its Fury go whenever the gauge is full. The KOs this earns are what a player
## sweeping the district would earn.
func brawl(center: Vector3, limit: float, done := Callable(), radius := 45.0) -> void:
	var pl: Player = Game.player
	var t0 := Game.battle_time
	while Game.battle_time - t0 < limit and not (done.is_valid() and done.call()):
		if Game.units_near(pl.global_position, 7.0, Game.TEAM_REGIME).size() < 3:
			# head for the thickest knot of soldiers round the objective
			var e := _crowd(center, radius)
			if e == null:
				e = Game.nearest_unit(pl.global_position, 10.0, Game.TEAM_REGIME) as Unit
			if e == null:
				await wait(1.0)
				continue
			var to := pl.flat_to(e.global_position)
			if to.length() > 4.0:
				var at := open_near(e.global_position - to.normalized() * 2.5)
				teleport(at, atan2(-to.x, -to.z))
				await wait(0.3)
		face_nearest_enemy()
		if pl.fury >= Player.FURY_MAX:
			await press("musou")
			if pl.state == Unit.State.ATTACK and pl.attack_name == "musou":
				await wait(3.2)
			else:
				await press("attack")   # floored: up again at once and try once more, as a person would
				await wait(0.1)
		else:
			await combo(4, true)


## The soldier (within r of center) with the most comrades round him.
func _crowd(center: Vector3, r: float) -> Unit:
	var best: Unit = null
	var most := 0
	var cand: Array = Game.units_near(center, r, Game.TEAM_REGIME)
	cand.shuffle()
	for u in cand.slice(0, 30):
		if u.dead or (u as Unit).ground_y > 1.0:
			continue
		var n: int = Game.units_near(u.global_position, 6.0, Game.TEAM_REGIME).size()
		if n > most:
			most = n
			best = u
	return best


func _run() -> void:
	log_line("load: %s built in %d ms (nav %dx%d cells, %d buildings, %d units)" % [stage,
		Time.get_ticks_msec() - _t_load, Game.level.nav_w, Game.level.nav_h, Game.level.buildings.size(),
		Game.units.size()])
	_keep_alive()
	_swapper()
	_monitor()
	await wait(0.5)
	if cine:
		await wait_cine("intro", 900.0, [2.0, 9.0, 16.0, 21.0, 23.5, 25.0])
	if intro_only:
		await wait(1.0)
		await shot("after_intro")
		Loader.leave()
		return
	if cine_only:
		await _run_cine_only()
		return
	if ui_test:
		await _run_ui_test()
		return
	if ally_test:
		await _run_ally_test()
		return
	if tower_test:
		await _run_tower_test()
		return
	if touch_test:
		await _run_touch_test()
		return
	if photo_test:
		await _run_photo_test()
		return
	if danger_test:
		await _run_danger_test()
		return
	if fear_test:
		await _run_fear_test()
		return
	if stress > 0:
		await _run_stress()
		return
	if stage != "kaldor":
		await _run_stage()
		return
	var pl: Player = Game.player
	log_line("start: character=%s units=%d nav=%d snipers=%d" % [pl.char_id, Game.units.size(),
		Game.level.nav_size, Game.units.filter(func(u): return u is Enemy and u.kind == Enemy.Kind.SNIPER).size()])
	log_line("world: buildings=%d speakers=%d fires=%d raining=%s day=%.2f music=%s" % [Game.level.buildings.size(),
		Game.level.speakers.size(), battle.fires.burning.size(), battle.weather.raining, battle.day.t,
		Sfx.current_music()])
	await _test_progression()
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
		var side := -1.0 if o.global_position.x > 0.0 else 1.0
		teleport(open_near(o.global_position + Vector3(side * 16.0, 0, 0)), PI / 2.0 if side > 0 else -PI / 2.0)
		await wait(2.0)
		var ko0: int = Game.ko_count
		await brawl(o.global_position, 50.0, func(): return o.team != Game.TEAM_REGIME or o.strength <= 0)
		log_line("brawl at %s: %d KOs, strength %d/%d, regime alive=%d" % [o.title, Game.ko_count - ko0,
			o.strength, o.strength_max, Game.count_team(Game.TEAM_REGIME)])
		if o == battle.outposts[0]:
			await shot("outpost_fight")
			await _test_sniper(o)
		var spk: int = Game.level.active_speakers_near(Vector3.ZERO, 999.0).size()
		await force_capture(o)
		await wait(5.5)
		log_line("outpost %s team=%d captured=%d  lit windows=%d speakers %d->%d guards=%d day target=%.2f" % [o.title,
			o.team, battle.captured, lit_count(), spk, Game.level.active_speakers_near(Vector3.ZERO, 999.0).size(),
			o.guards.size(), battle.day.target])
		if battle.captured == 1:
			await _test_ilya()
		if battle.captured == 2 and not events_tested:
			events_tested = true
			await _test_counterattack()
			await _test_refill_and_regen()
			await _test_guard_and_danger()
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
	await wait(1.0)
	if cine:
		await wait_cine("vorn", 300.0, [1.0, 2.5])
	await wait(2.0)
	face_nearest_enemy()
	await combo(3, true)
	await shot("ministry")
	pl.hp = pl.max_hp
	if is_instance_valid(battle.boss):
		var b: Unit = battle.boss
		teleport(b.global_position + Vector3(0, 0, 7), 0.0)
		await wait(2.5)
		await shot("boss")
		b.take_hit({"damage": b.max_hp * 0.4, "kind": "heavy", "source": pl, "dir": b.forward()})
		await wait(2.0)
		b.take_hit({"damage": b.max_hp * 0.35, "kind": "heavy", "source": pl, "dir": b.forward()})
		await wait(2.0)
		await shot("boss_phase2")
		b.take_hit({"damage": b.max_hp, "kind": "blast", "source": pl, "dir": Vector3.FORWARD})
		await finish(b)
	if cine:
		var left := 14.0
		while battle.cine.playing != "ending" and left > 0.0:   # it begins some seconds after his fall
			await wait(0.25)
			left -= 0.25
		await wait_cine("ending", 900.0, [2.5, 5.0, 8.0, 10.5, 13.0, 17.0])
		await wait(3.0)
		await shot("end_screen")
		log_line("done (cine): phase=%d day=%.2f statue=%.0f deg flags_left=%d" % [battle.phase, battle.day.t,
			rad_to_deg(Game.level.statue_pivot.rotation.x), Game.level.regime_banners.size()])
		Loader.leave()
		return
	await wait(3.5)
	teleport(Vector3(0, 0, -52), PI)
	battle.cam.yaw = 0.0
	await wait(1.0)
	await shot("victory")
	await wait(5.5)
	await shot("end_screen")
	log_perf()
	log_line("done: KO=%d max_combo=%d phase=%d morale=%.1f events: ilya=%d convoy=%d apc=%d counter_repelled=%d" % [
		Game.ko_count, Game.max_combo, battle.phase, Game.morale, battle._ilya_state, battle._convoy_state,
		battle._apc_state, battle.counter_repelled])
	log_line("world: day=%.2f fires=%d lit=%d/%d speakers=%d banners_left=%d music=%s" % [battle.day.t,
		battle.fires.burning.size(), lit_count(), Game.level.buildings.size(),
		Game.level.active_speakers_near(Vector3.ZERO, 999.0).size(), Game.level.regime_banners.size(),
		Sfx.current_music()])
	var hero := Game.player as Player
	log_line("xp: %s Lv %d -> %d, gained %d (KOs and bonus), total %d, saved %d" % [hero.char_id, hero.start_level,
		hero.level, hero.xp_gained, Campaign.fighter_xp(hero.char_id), _saved_xp(hero.char_id)])
	Loader.leave()


func _saved_xp(fighter: String) -> int:
	var cf := ConfigFile.new()
	if cf.load(Campaign.PATH) != OK:
		return -1
	return int((cf.get_value("fighters", "xp", {}) as Dictionary).get(fighter, -1))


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
	battle._counter_t = 0.0
	battle._start_counterattack()
	if battle._counter.is_empty():
		log_line("counterattack: not started")
		return
	var c: Dictionary = battle._counter
	var o: Outpost = c.outpost
	log_line("counterattack on %s by %s, control=%.0f" % [o.title, c.officer.display_name, o.control])
	# the squad arrives while the hero is far away, and the outpost's guards have already fallen
	var squad: Array = [c.officer]
	for e in Game.units:
		if e is Enemy and not e.dead and e.home.distance_to(o.global_position) < 9.0:
			squad.append(e)
	for e in squad:
		e.global_position = o.global_position + Vector3(randf_range(-5, 5), 0, randf_range(-5, 5))
		e.home = e.global_position
	for a in Game.units_near(o.global_position, Outpost.CONTEST_RADIUS + 2.0, Game.TEAM_REBEL):
		if a is Ally and a != battle.get("ilya"):
			kill(a)
	var t0 := Game.battle_time
	var mid := -1.0
	while o.team == Game.TEAM_REBEL and Game.battle_time - t0 < 40.0:
		await wait(1.0)
		if int(Game.battle_time - t0) % 5 == 0:
			log_line("counterattack: control=%.0f contested=%s attackers=%d" % [o.control, o.contested, o.attackers])
		if mid < 0.0 and o.control < 60.0:
			mid = Game.battle_time - t0
			await shot("outpost_retaken_hud")
	log_line("counterattack: %d attackers, outpost team=%d after %.1fs (60%% at %.1fs) captured=%d lost=%d morale=%.1f" % [
		squad.size(), o.team, Game.battle_time - t0, mid, battle.captured, battle.outposts_lost, Game.morale])


## Quiet outposts replace their fallen men, and the hero heals out of combat.
func _test_refill_and_regen() -> void:
	var pl := Game.player as Player
	var ours: Outpost = null
	var theirs: Outpost = null
	for o in battle.outposts:
		if o.team == Game.TEAM_REBEL and ours == null:
			ours = o
		elif o.team == Game.TEAM_REGIME and o.strength < o.strength_max and theirs == null:
			theirs = o
	if ours == null:
		log_line("refill: no liberated outpost to test")
		return
	# the hero rests at the rebels' camp, away from the fighting (soldiers hunt the hero, so resting
	# next to the outpost would draw them to it)
	for e in Game.units_near(ours.global_position, 40.0, Game.TEAM_REGIME):
		kill(e)
	for e in Game.units_near(Game.level.player_start, 40.0, Game.TEAM_REGIME):
		kill(e)
	teleport(Game.level.player_start, 0.0)
	var dead_guards := 0
	for g in ours.guards.duplicate():
		if dead_guards < 2 and is_instance_valid(g) and not g.dead:
			kill(g)
			dead_guards += 1
	pl.hp = pl.max_hp * 0.6
	pl.hp_changed.emit(pl.hp, pl.max_hp)
	pl.calm_t = 0.0
	var hp0 := pl.hp
	var s0: int = theirs.strength if theirs else 0
	await wait(2.0)
	log_line("refill start: %s guards=%d missing=%d | %s strength=%d/%d (hero %.0f m away) | hp=%.0f" % [
		ours.title, ours._live_guards().size(), ours.missing(), theirs.title if theirs else "-", s0,
		theirs.strength_max if theirs else 0, pl.global_position.distance_to(theirs.global_position) if theirs else 0.0,
		pl.hp])
	await wait(5.0)
	log_line("regen at 7 s: regenerating=%s hp=%.0f (was %.0f)" % [pl.regenerating, pl.hp, hp0])
	await wait(8.0)
	log_line("regen at 15 s: regenerating=%s hp=%.0f (+%.0f)" % [pl.regenerating, pl.hp, pl.hp - hp0])
	await wait(22.0)
	log_line("refill after 37 s: %s guards=%d missing=%d refilling=%s | %s strength=%d (+%d) refilling=%s" % [
		ours.title, ours._live_guards().size(), ours.missing(), ours.refilling, theirs.title if theirs else "-",
		theirs.strength if theirs else 0, (theirs.strength - s0) if theirs else 0, theirs.refilling if theirs else false])
	await shot("refill_regen")
	# a soldier close by keeps the hero in combat
	var e := Enemy.new().configure(Enemy.Kind.GRUNT)
	e.position = pl.global_position + Vector3(3, 0, 0)
	battle.units_root.add_child(e)
	pl.hp = pl.max_hp * 0.7
	await wait(1.0)
	var h1 := pl.hp
	await wait(2.0)
	log_line("regen with a foe 3 m away: regenerating=%s hp change=%.0f" % [pl.regenerating, pl.hp - h1])
	kill(e)


## Fighter levels: stats and unlocked moves now, then two levels' worth of XP at once.
func _test_progression() -> void:
	var pl := Game.player as Player
	var desc := func() -> String:
		return "Lv %d xp=%d hp=%.0f atk x%.2f combo=%d %s charges=%d %s" % [pl.level, Campaign.fighter_xp(pl.char_id),
			pl.max_hp, pl.atk_mult, pl.combo_list.size(), pl.combo_list, pl.charge_for.size(), pl.charge_for]
	log_line("progression start: " + desc.call())
	var ups := []
	pl.leveled_up.connect(func(l: int, u: Array): ups.append([l, u]))
	var target := mini(pl.level + 2, Progression.MAX_LEVEL)
	pl.gain_xp(Progression.xp_at(target) - Campaign.fighter_xp(pl.char_id))
	log_line("progression after +2 levels: %s | level-ups=%s | next=%s" % [desc.call(), ups,
		Progression.next_unlock(pl.char_id, pl.level)])
	await wait(0.5)


## Guard blocks a normal blow; a red-flash blow goes through the guard; a last-moment dodge through
## one slows time (evade); Attack right after is a counter.
func _test_guard_and_danger() -> void:
	var pl := Game.player as Player
	for e in Game.units_near(Game.level.player_start, 40.0, Game.TEAM_REGIME):
		kill(e)
	teleport(Game.level.player_start, 0.0)
	pl.hp = pl.max_hp
	await wait(0.6)
	var off := Enemy.new().configure(Enemy.Kind.OFFICER)
	off.position = pl.global_position + pl.forward() * 2.3
	battle.units_root.add_child(off)
	off.max_hp = 99999.0
	off.hp = off.max_hp
	await wait(0.2)
	off.cooldown = 99.0
	for u in Game.units_near(pl.global_position, 25.0, Game.TEAM_REBEL):
		if u != pl and u is Unit and not u.dead:
			u.global_position += (u.global_position - pl.global_position).normalized() * 20.0   # keep allies out of it
	var hit_wait := func() -> float:
		return float(off.attack_hits[0]) / off.attack_speed if off.attack_hits.size() > 0 else 0.5
	# 1) a normal blow against the guard
	Input.action_press("guard")
	await wait(0.25)
	var guarding: bool = pl.state == Unit.State.GUARD
	off.face_now(off.flat_to(pl.global_position))
	pl.face_now(pl.flat_to(off.global_position))
	var hp0 := pl.hp
	off.target = pl
	off.start_attack("attack")
	await wait(hit_wait.call() + 0.15)
	log_line("guard: guarding=%s blocks=%d hp change=%.0f state=%d" % [guarding, Game.blocks, pl.hp - hp0, pl.state])
	await wait(0.6)
	# 2) a red-flash blow breaks through the guard
	off.face_now(off.flat_to(pl.global_position))
	pl.face_now(pl.flat_to(off.global_position))
	hp0 = pl.hp
	off.target = pl
	off.start_attack("attack")
	off.mark_unblockable(0.5)
	await wait(maxf(hit_wait.call() - 0.35, 0.05))
	var marks := Fx.get_children().filter(func(c): return c.has_meta("fx_temp") and "ring_r" in c).size()
	await shot("danger_flash")
	await wait(0.6)
	log_line("unblockable: warning marks=%d blocks=%d hp change=%.0f state=%d (guard=%d)" % [marks, Game.blocks,
		pl.hp - hp0, pl.state, Unit.State.GUARD])
	Input.action_release("guard")
	await wait(2.5)
	# 3) dodge sideways through a red-flash blow at the last moment, then counter
	teleport(off.global_position + off.forward() * 2.3, 0.0)
	off.face_now(off.flat_to(pl.global_position))
	pl.face_now(pl.flat_to(off.global_position))
	await wait(0.2)
	off.target = pl
	off.start_attack("attack")
	off.mark_unblockable(0.5)
	await wait(maxf(hit_wait.call() - 0.07, 0.05))
	Input.action_press("move_left")
	await press("dodge")
	Input.action_release("move_left")
	await wait(0.5)
	var ev := Game.evades
	await wait(0.1)
	await press("attack")
	await wait(0.1)
	log_line("evade: evades=%d counter attack=%s (expected %s) hp=%.0f/%.0f" % [ev, pl.attack_name,
		pl.charge_for[0], pl.hp, pl.max_hp])
	await wait(1.2)
	kill(off)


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
	if cine:
		await wait_cine("apc", 300.0, [1.0, 2.5])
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
	await finish(car)
	await wait(1.2)
	await shot("armored_car_destroyed")
	pl.hp = pl.max_hp
	log_line("apc: state=%d morale=%.1f" % [battle._apc_state, Game.morale])


## "cineonly": the cut-scenes and a liberated district, without the full play-through.
func _run_cine_only() -> void:
	var pl: Player = Game.player
	# a liberated district: lights, red banners, guards at the sandbags
	var o: Outpost = battle.outposts[0]
	teleport(o.global_position + Vector3(10, 0, 0), -PI / 2.0)
	await force_capture(o)
	for e in Game.units_near(o.global_position, 40.0, Game.TEAM_REGIME):
		kill(e)
	await wait(7.0)
	teleport(o.global_position + Vector3(24, 0, 10), -PI / 2.0 - 0.5)
	battle.cam.pitch = -0.12
	await wait(2.0)
	await shot("liberated_district")
	log_line("liberated: lit=%d guards=%d banners_left=%d" % [lit_count(), o.guards.size(),
		Game.level.regime_banners.size()])
	# the armored car's entrance
	battle._apc_state = 1
	battle._spawn_apc()
	await wait(6.5)
	await wait_cine("apc", 300.0, [0.5, 2.0])
	if is_instance_valid(battle.apc):
		kill(battle.apc)
		await finish(battle.apc)
	await wait(1.0)
	# the gate opens; Vorn's entrance
	for ob in battle.outposts:
		if ob.team != Game.TEAM_REBEL:
			ob._liberate()
	await wait(8.0)
	teleport(Vector3(0, 0, -64), 0.0)
	await wait(0.5)
	await wait_cine("vorn", 300.0, [0.5, 1.5, 3.0])
	await wait(1.0)
	await shot("boss_fight")
	# the ending
	if is_instance_valid(battle.boss):
		var vorn: Unit = battle.boss
		vorn.take_hit({"damage": 999999.0, "kind": "blast", "source": pl, "dir": Vector3.FORWARD})
		await finish(vorn)
	await wait(1.0)
	await shot("vorn_falls")
	var t0 := Time.get_ticks_msec()
	while battle.cine.playing != "ending" and Time.get_ticks_msec() - t0 < 60000:
		await get_tree().process_frame
	await wait_cine("ending", 900.0, [1.5, 4.0, 6.5, 9.0, 11.0, 13.0, 16.0, 19.0])
	await wait(3.0)
	await shot("end_screen")
	log_line("done (cineonly): phase=%d day=%.2f statue=%.0f deg" % [battle.phase, battle.day.t,
		rad_to_deg(Game.level.statue_pivot.rotation.x)])
	Loader.leave()


## Rebels against shield troopers, without the hero: how long the shields hold, how many rebels fall.
func _run_ally_test() -> void:
	var pl: Player = Game.player
	teleport(Level.PLAYER_START + Vector3(0, 0, -40))
	pl.invuln = true
	var allies: Array = Game.units.filter(func(u): return u is Ally)
	for a in allies:
		a.guard_home = true
		a.home = a.global_position
	for round_i in 3:
		var foes: Array = []
		var n_shield := 3 if round_i < 2 else 4
		for i in n_shield:
			var e := Enemy.new().configure(Enemy.Kind.SHIELD)
			e.position = Level.PLAYER_START + Vector3((i - (n_shield - 1) * 0.5) * 2.2, 0, -10)
			e.rotation.y = 0.0
			e.aggro = true
			battle.units_root.add_child(e)
			foes.append(e)
		if round_i == 1:
			for i in 2:
				var g := Enemy.new().configure(Enemy.Kind.GRUNT)
				g.position = Level.PLAYER_START + Vector3(-5 + i * 10, 0, -12)
				g.aggro = true
				battle.units_root.add_child(g)
				foes.append(g)
		var alive0: int = allies.filter(func(a): return is_instance_valid(a) and not a.dead).size()
		var t0 := Game.battle_time
		var shoves := 0
		var breaks := 0
		var was_shove := {}
		var guard_prev := {}
		var next_log := 0.0
		while Game.battle_time - t0 < 120.0:
			await get_tree().physics_frame
			for a in allies:
				if is_instance_valid(a) and not a.dead:
					var sv: bool = a.get("_shove") == true
					if sv and not was_shove.get(a, false) and a.state == Unit.State.ATTACK:
						shoves += 1
					was_shove[a] = sv and a.state == Unit.State.ATTACK
			for e in foes:
				if is_instance_valid(e) and not e.dead and e.get("guard_hp") != null:
					var gp: float = e.guard_hp
					if guard_prev.has(e) and gp > guard_prev[e] + 30.0:
						breaks += 1
					guard_prev[e] = gp
			var left: Array = foes.filter(func(e): return is_instance_valid(e) and not e.dead)
			if Game.battle_time - t0 >= next_log:
				next_log += 5.0
				log_line("allytest r%d t=%.0f foes=%d allies=%d hp=%s" % [round_i, Game.battle_time - t0, left.size(),
					allies.filter(func(a): return is_instance_valid(a) and not a.dead).size(),
					str(left.map(func(e): return int(e.hp)))])
			if left.is_empty():
				break
			# fallen rebels get back up between rounds only; keep the arena busy
		var alive1: int = allies.filter(func(a): return is_instance_valid(a) and not a.dead).size()
		log_line("allytest round %d: %s in %.1fs, rebels %d -> %d, shoves=%d guard_breaks=%d" % [round_i,
			"cleared" if foes.all(func(e): return not is_instance_valid(e) or e.dead) else "NOT cleared",
			Game.battle_time - t0, alive0, alive1, shoves, breaks])
		# heal the survivors for the next round
		for a in allies:
			if is_instance_valid(a) and not a.dead:
				a.hp = a.max_hp
		await wait(2.0)
	log_line("allytest done")
	Loader.leave()


## The hero hacks at the West Checkpoint's watchtower until it comes down.
func _run_tower_test() -> void:
	var pl: Player = Game.player
	var lv = Game.level
	var w: Watchtower = null
	for t in lv.towers:
		if w == null or t.global_position.distance_to(Vector3(-88, 0, 52)) < w.global_position.distance_to(Vector3(-88, 0, 52)):
			w = t
	var tp: Vector3 = w.global_position
	var sniper: Unit = null
	for u in Game.units:
		if u is Enemy and u.ground_y > 1.0 and Vector2(u.global_position.x - tp.x, u.global_position.z - tp.z).length() < 1.0:
			sniper = u
	log_line("towertest: %d towers, %d spots, target at %s hp=%.0f sniper=%s" % [lv.towers.size(),
		lv.tower_spots.size(), str(tp), w.hp, sniper != null])
	# a second sniper at the platform's edge
	var edge := Enemy.new().configure(Enemy.Kind.SNIPER)
	edge.position = tp + Vector3(1.3, 0, 0.9)
	battle.units_root.add_child(edge)
	edge.perch(7.23)
	# a few soldiers stand on the far side, where it will fall
	var crush: Array = []
	for i in 3:
		var e := Enemy.new().configure(Enemy.Kind.GRUNT)
		e.position = tp + Vector3(-1.0 + i * 1.0, 0, -5.0 - i * 1.6)
		battle.units_root.add_child(e)
		crush.append(e)
	var stand := tp + Vector3(0.3, 0, 3.0)
	teleport(stand, 0.0)
	pl.rotation.y = 0.0 + PI
	await wait(0.5)
	await shot("tower_before")
	var swings := 0
	while w.standing() and swings < 80:
		pl.global_position = stand
		pl.rotation.y = atan2(tp.x - stand.x, tp.z - stand.z)
		for e in crush:   # keep them in place for the test
			if is_instance_valid(e) and not e.dead:
				e.global_position.x = clampf(e.global_position.x, tp.x - 1.5, tp.x + 1.5)
		await press("attack", 0.05)
		await wait(0.18)
		swings += 1
		if swings % 6 == 0:
			log_line("towertest: swings=%d tower hp=%.0f" % [swings, w.hp])
	log_line("towertest: gave way after %d swings, phase=%d, solid cells freed=%s, spots=%d" % [swings, w.phase,
		w.cells.is_empty(), lv.tower_spots.size()])
	if sniper:
		log_line("towertest: sniper ground_y=%.1f state=%d dead=%s" % [sniper.ground_y, sniper.state, sniper.dead])
	await wait(0.9)
	await shot("tower_falling")
	var t0 := Game.battle_time
	while w.phase != Watchtower.Phase.DOWN and Game.battle_time - t0 < 10.0:
		await get_tree().physics_frame
	log_line("towertest: down after %.1fs (angle %.2f of %.2f)" % [Game.battle_time - t0, w._angle, w._land])
	var perched := 0
	for u in Game.units:
		if is_instance_valid(u) and not u.dead and u.ground_y > 1.0 \
				and Vector2(u.global_position.x - tp.x, u.global_position.z - tp.z).length() < 8.0:
			perched += 1
	log_line("towertest: sniper dead=%s, units still standing in the air=%d" % [
		sniper == null or not is_instance_valid(sniper) or sniper.dead, perched])
	await wait(0.3)
	await shot("tower_impact")
	await wait(2.5)
	await shot("tower_wreck")
	# look at the wreck from the side
	teleport(tp + Vector3(9.0, 0, -4.5), PI * 0.5)
	battle.cam.pitch = -0.32
	await wait(0.6)
	await shot("tower_wreck_side")
	log_line("towertest: wreck angle %.2f (rest %.2f), phase=%d" % [w._angle, w._land, w.phase])
	var crushed := crush.filter(func(e): return not is_instance_valid(e) or e.dead or e.hp < e.max_hp).size()
	log_line("towertest: soldiers hit by the fall: %d of %d; morale=%.0f" % [crushed, crush.size(), Game.morale])
	# walk through where the tower stood
	var from := tp + Vector3(0, 0, 4)
	var to := tp + Vector3(0, 0, -4)
	var path: PackedVector2Array = lv.astar.get_point_path(lv.world_to_cell(from), lv.world_to_cell(to))
	log_line("towertest: nav path through the old footprint: %d points" % path.size())
	log_line("towertest done")
	Loader.leave()


## "uitest": screenshots of the interface in its main states: combat, a KO milestone with a toast, dialogue,
## a radio line, a danger arrow, the calm (out of combat) HUD, the full map, a LIBERATED stamp, low health, the
## level-up banner, the pause menu and both results pages.
func _run_ui_test() -> void:
	var hud: Hud = battle.hud
	var pl := Game.player as Player
	var rwait := func(s: float) -> void:
		await get_tree().create_timer(s, true, false, true).timeout
	# at a few frames per second the HUD's real-time animations run ahead of the game clock: shots of
	# short-lived pieces (stamps, banners) are taken a couple of frames after they start
	var frames := func(n: int) -> void:
		for i in n:
			await get_tree().process_frame
	teleport(Vector3(0, 0, 30), 0.0)
	await wait(1.5)
	for i in 3:
		face_nearest_enemy()
		await combo(i + 3, true)
	await shot("ui_combat")
	var o0: Outpost = battle.outposts[0] if not battle.outposts.is_empty() else null
	hud._on_ko(250)
	if o0:
		hud._show_toast(String(o0.title).to_upper(), "UNDER ATTACK", o0.global_position, UiKit.RED)
	await frames.call(2)
	await shot("ui_milestone")
	Game.talk("tomas", "Hold the line at the fountain - they're coming down Market Street!")
	await wait(2.0)
	await shot("ui_dialogue")
	await wait(4.0)
	Game.talk("ilya", "This is Ilya. The whole city heard that broadcast - now let them hear us.", "radio")
	await wait(2.0)
	await shot("ui_radio")
	await wait(5.0)
	# a red-flash blow from out of sight (behind the camera): the danger arrow on the edge
	for e in Game.units_near(pl.global_position, 30.0, Game.TEAM_REGIME):
		kill(e)
	await wait(0.5)
	var fwd: Vector3 = battle.cam.flat_forward()
	var right := fwd.cross(Vector3.UP).normalized()
	var off := Enemy.new().configure(Enemy.Kind.OFFICER)
	off.position = pl.global_position - fwd * 12.0 + right * 3.0
	battle.units_root.add_child(off)
	off.max_hp = 99999.0
	off.hp = off.max_hp
	await wait(0.3)
	off.cooldown = 99.0
	off.target = pl
	off.face_now(off.flat_to(pl.global_position))
	off.start_attack("attack")
	off.mark_unblockable(0.6, 3.6, 0.7)
	await frames.call(2)
	await shot("ui_danger")
	kill(off)
	# out of a fight: the HUD calms down to the health banner
	for e in Game.units_near(pl.global_position, 60.0, Game.TEAM_REGIME):
		kill(e)
	await wait(7.0)
	log_line("ui calm: fight=%s calm=%.2f awake=%.1f calm_t=%.1f" % [hud._fight, hud._calm, hud._awake,
			float(pl.get("calm_t"))])
	await shot("ui_calm")
	Input.action_press("map")
	await frames.call(2)
	Input.action_release("map")
	await frames.call(2)
	await shot("ui_map")
	Input.action_press("map")
	await frames.call(2)
	Input.action_release("map")
	await wait(0.6)
	# an outpost falls
	var target: Outpost = null
	for o in battle.outposts:
		if o.team != Game.TEAM_REBEL and (target == null or o.global_position.distance_to(pl.global_position)
				< target.global_position.distance_to(pl.global_position)):
			target = o
	if target:
		target._liberate()
		await frames.call(2)
		await shot("ui_liberated")
		await wait(2.0)
	# low health
	var hp0 := pl.hp
	_hp_held = true
	pl.hp = pl.max_hp * 0.14
	pl.hp_changed.emit(pl.hp, pl.max_hp)
	await frames.call(4)
	await shot("ui_lowhp")
	pl.hp = hp0
	pl.hp_changed.emit(pl.hp, pl.max_hp)
	_hp_held = false
	hud._on_level_up(pl.level + 1, ["Red Whirlwind"])
	await frames.call(2)
	await shot("ui_levelup")
	await wait(3.5)
	hud._pause()
	await rwait.call(0.4)
	await shot("ui_pause")
	hud._resume()
	await wait(0.5)
	hud.show_end(true)
	await wait(5.0)
	var page: Control = hud.end_layer.get("_page")
	log_line("ui results page: size=%s (screen %s)" % [str(page.size), str(page.get_viewport_rect().size)])
	await shot("ui_results")
	hud.end_layer.queue_free()
	hud.end_layer = null
	hud._ending = false
	hud.show_end(false)
	await wait(5.0)
	await shot("ui_results_defeat")
	log_line("ui test done")
	Loader.leave()


## Screenshots of the red warning (an officer's swing, a slam with its ground ring), the guard and a level up.
func _run_danger_test() -> void:
	var pl := Game.player as Player
	teleport(Vector3(0, 0, 60), 0.0)
	await wait(1.0)
	for e in Game.units_near(pl.global_position, 30.0, Game.TEAM_REGIME):
		kill(e)
	var spawn := func(k: int, at: Vector3) -> Enemy:
		var e := Enemy.new().configure(k)
		e.position = at
		battle.units_root.add_child(e)
		e.max_hp = 99999.0
		e.hp = e.max_hp
		return e
	var off: Enemy = spawn.call(Enemy.Kind.OFFICER, pl.global_position + Vector3(-0.8, 0, -2.6))
	var duel: Enemy = spawn.call(Enemy.Kind.DUELIST, pl.global_position + Vector3(3.5, 0, -2.5))
	for i in 6:
		spawn.call(Enemy.Kind.GRUNT, pl.global_position + Vector3(randf_range(-7, 7), 0, randf_range(-9, -4)))
	await wait(0.4)
	for e in [off, duel]:
		e.cooldown = 99.0
		e.target = pl
	battle.cam.yaw = 0.0
	pl.face_now(pl.flat_to(off.global_position))
	await wait(0.6)
	Input.action_press("guard")
	await wait(0.4)
	await shot("guard")
	off.face_now(off.flat_to(pl.global_position))
	off.start_attack("attack")
	off.mark_unblockable(0.6, 3.6, 0.7)
	duel.face_now(duel.flat_to(pl.global_position))
	duel.start_attack("attack2")
	duel.mark_unblockable(0.6)
	var lead := float(off.attack_hits[0]) / off.attack_speed - 0.6
	await wait(maxf(lead, 0.0) + 0.12)
	await shot("red_flash")
	await wait(0.2)
	await shot("red_flash_late")
	Input.action_release("guard")
	await wait(2.0)
	pl.gain_xp(Progression.xp_at(pl.level + 1) - Campaign.fighter_xp(pl.char_id))
	await wait(0.35)
	await shot("level_up")
	Loader.leave()


## Awareness: a ring of soldiers backs off from a spin and surges in after it, then panics, then an
## officer shouts them back into line.
func _run_fear_test() -> void:
	var pl := Game.player as Player
	teleport(Vector3(0, 0, 60), 0.0)
	await wait(1.0)
	for e in Game.units_near(pl.global_position, 40.0, Game.TEAM_REGIME):
		kill(e)
	for a in Game.units_near(pl.global_position, 40.0, Game.TEAM_REBEL):
		if a != pl:
			a.global_position += Vector3(0, 0, 30)   # rebels out of the way
	for u in Game.units.duplicate():
		if u is Enemy and u.kind == Enemy.Kind.SNIPER:
			kill(u)   # no laser across the shots
	battle.hud.visible = false
	var men: Array = []
	for i in 14:
		var k := Enemy.Kind.RIFLE if i % 5 == 4 else (Enemy.Kind.SHIELD if i % 7 == 3 else Enemy.Kind.GRUNT)
		var e := Enemy.new().configure(k)
		var a := TAU * i / 14.0
		e.position = pl.global_position + Vector3(cos(a), 0, sin(a)) * randf_range(3.5, 6.0)
		battle.units_root.add_child(e)
		e.max_hp = 99999.0
		e.hp = e.max_hp
		e.aggro = true
		men.append(e)
	await wait(1.0)
	battle.cam.yaw = 0.0
	battle.cam.distance = 5.6
	battle.cam.pitch = -0.45
	# a spin attack: the first charge with three or more all-round cuts
	var spin := ""
	for n in pl.charge_for:
		var c := 0
		for hd in pl.atk.get(n, {}).get("hits", []):
			if float(hd.get("arc", 0)) >= 300.0:
				c += 1
		if c >= 3:
			spin = n
			break
	log_line("fear test: spin=%s" % spin)
	for e in men:
		e.cooldown = 1.0
	pl._begin(spin, 1.0)
	await wait(0.15)
	for e in men:
		e._think = 0.0   # look up now
	await wait(0.35)
	var braced := men.filter(func(e): return e._brace).size()
	log_line("fear test: spin r=%.1f braced=%d of %d" % [pl.threat_radius(), braced, men.size()])
	await shot("spin_backoff")
	while pl.state == Unit.State.ATTACK:
		await wait(0.05)
	await wait(0.45)
	var surging := men.filter(func(e): return e._surge_t > 0.0).size()
	log_line("fear test: surging=%d" % surging)
	await shot("spin_rush_in")
	await wait(1.5)
	for i in men.size():
		var e: Enemy = men[i]
		if not e.dead:
			e.fear = 95.0 if i % 2 == 0 else 70.0
			e._think = 0.0
	await wait(1.2)
	var cower := men.filter(func(e): return e._fear_act == 2).size()
	var back := men.filter(func(e): return e._fear_act == 1).size()
	log_line("fear test: cowering=%d stepping back=%d" % [cower, back])
	await shot("fear")
	var off := Enemy.new().configure(Enemy.Kind.OFFICER)
	off.position = pl.global_position + Vector3(0, 0, -7)
	battle.units_root.add_child(off)
	off.max_hp = 99999.0
	off.hp = off.max_hp
	off.cooldown = 99.0
	await wait(0.2)
	off.alert()
	off.aggro = true
	off._order_cd = 99.0
	await wait(2.7)   # the whistle's shout has faded
	for e in men:
		if not e.dead:
			e.fear = maxf(e.fear, 60.0)
	off._order_cd = 0.0
	off._think = 0.0
	await wait(0.5)
	var shaken := men.filter(func(e): return e.fear >= 35.0).size()
	log_line("fear test: after the officer's order shaken=%d  ai=%s" % [shaken, JSON.stringify(Enemy.ai_stats)])
	await shot("officer_rally")
	Loader.leave()


## Photo mode: pause in a fight, open it from the pause menu, shoot a few looks, close it again.
func _run_photo_test() -> void:
	var rwait := func(t: float) -> void:
		await get_tree().create_timer(t, true, false, true).timeout
	teleport(Vector3(0, 0, 30), 0.0)
	await wait(1.5)
	for i in 3:
		face_nearest_enemy()
		await combo(i + 3, true)
	var hud: Hud = battle.hud
	hud._pause()
	await rwait.call(0.3)
	var cam0 := get_viewport().get_camera_3d()
	hud._photo_mode()
	await rwait.call(0.5)
	var pm: PhotoMode = null
	for c in get_tree().root.get_children():
		if c is PhotoMode:
			pm = c
	log_line("photo mode open=%s paused=%s camera switched=%s hud hidden=%s" % [pm != null, get_tree().paused,
		get_viewport().get_camera_3d() != cam0, not hud.visible])
	if pm == null:
		Loader.leave()
		return
	var looks := [
		["plain", {}],
		["portrait_blur", {"face": true}],
		["war_photo", {"filter": 2, "vignette": 0.55, "grain": 0.07, "bars": 0.1, "back": 9.0}],
		["poster_noir", {"filter": 4, "vignette": 0.3, "fov": 75.0, "up": 5.0}],
		["noir", {"filter": 1, "grain": 0.1, "fov": 30.0, "roll": 12.0}],
	]
	for l in looks:
		var o: Dictionary = l[1]
		if o.get("face", false):
			pm._face_hero()
		if o.has("back"):
			pm._pos -= Basis.from_euler(Vector3(pm._pitch, pm._yaw, 0)).z * -float(o.back)
		if o.has("up"):
			pm._pos.y += float(o.up)
			pm._pitch -= 0.35
		for k in ["fov", "vignette", "grain", "bars", "roll"]:
			if o.has(k):
				pm._set_slider(k, float(o[k]))
		pm._overlay_mat.set_shader_parameter("mode", int(o.get("filter", 0)))
		await rwait.call(0.3)
		var path: String = await pm.take_photo()
		log_line("photo %s -> %s exists=%s" % [l[0], path, FileAccess.file_exists(path)])
		if path != "" and DisplayServer.get_name() != "headless":
			DirAccess.copy_absolute(ProjectSettings.globalize_path(path), "%s/photo_%s.png" % [out, l[0]])
	pm.close()
	await rwait.call(0.3)
	log_line("photo mode closed: active=%s camera restored=%s pause menu=%s hud=%s env contrast=%.2f" % [
		PhotoMode.active, get_viewport().get_camera_3d() == cam0, hud.pause_layer.visible, hud.visible,
		(get_tree().get_first_node_in_group("world_env") as WorldEnvironment).environment.adjustment_contrast])
	hud._resume()
	await wait(1.0)
	await shot("after_photo")
	Loader.leave()


func _finger(index: int, pos: Vector2, pressed: bool) -> void:
	var t := InputEventScreenTouch.new()
	t.index = index
	t.position = _to_window(pos)
	t.pressed = pressed
	Input.parse_input_event(t)


func _drag(index: int, pos: Vector2, rel: Vector2) -> void:
	var d := InputEventScreenDrag.new()
	d.index = index
	d.position = _to_window(pos)
	d.relative = rel * get_viewport().get_final_transform().get_scale()
	Input.parse_input_event(d)


func _to_window(canvas_pos: Vector2) -> Vector2:
	return get_viewport().get_final_transform() * canvas_pos


## On-screen controls: stick, buttons, camera drag and pause, driven by simulated fingers.
func _run_touch_test() -> void:
	var pl: Player = Game.player
	var hud = battle.hud
	await wait(1.0)
	var tc: TouchControls = hud.touch
	log_line("touch: controls present=%s" % [tc != null])
	if tc == null:
		Loader.leave()
		return
	await wait(0.5)
	await shot("touch_hud")
	var s := tc.get_viewport_rect().size
	# stick: put a finger down on the left and push it up (= forward)
	var p0 := pl.global_position
	var at := Vector2(300, s.y - 300)
	_finger(0, at, true)
	for i in 6:
		_drag(0, at + Vector2(0, -20.0 * (i + 1)), Vector2(0, -20))
		await get_tree().process_frame
	await wait(1.2)
	var moved := pl.global_position.distance_to(p0)
	var iv := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	log_line("touch: stick vector=%s, hero moved %.1f m, state=%d" % [str(iv), moved, pl.state])
	await shot("touch_stick")
	_finger(0, at + Vector2(0, -120), false)
	await wait(0.2)
	log_line("touch: stick released, vector=%s" % [str(Input.get_vector("move_left", "move_right", "move_forward", "move_back"))])
	# attack button
	var button := func(id: String) -> Vector2: return tc.buttons.filter(func(b): return b.id == id)[0].pos
	var atk: Vector2 = button.call("attack")
	_finger(1, atk, true)
	await get_tree().physics_frame
	await get_tree().physics_frame
	log_line("touch: attack button -> state=%d attack=%s" % [pl.state, pl.get("attack_name")])
	_finger(1, atk, false)
	await wait(0.8)
	# camera drag on the right
	var yaw0: float = battle.cam.yaw
	var cp := Vector2(s.x * 0.62, s.y * 0.35)
	_finger(2, cp, true)
	for i in 5:
		_drag(2, cp + Vector2(40.0 * (i + 1), 0), Vector2(40, 0))
		await get_tree().process_frame
	_finger(2, cp + Vector2(200, 0), false)
	log_line("touch: camera yaw %.2f -> %.2f" % [yaw0, battle.cam.yaw])
	# dodge, then pause
	var dg: Vector2 = button.call("dodge")
	_finger(3, dg, true)
	await get_tree().physics_frame
	await get_tree().physics_frame
	log_line("touch: dodge button -> state=%d attack=%s" % [pl.state, pl.get("attack_name")])
	_finger(3, dg, false)
	await wait(0.8)
	var pz: Vector2 = button.call("pause")
	_finger(4, pz, true)
	await get_tree().process_frame
	log_line("touch: pause button -> paused=%s" % [get_tree().paused])
	_finger(4, pz, false)
	await shot("touch_paused")
	hud._resume()
	await wait(0.5)
	log_line("touch: resumed paused=%s" % [get_tree().paused])
	# the phone's back button (or the swipe from the edge): the pause menu, and out of it again
	for i in 2:
		Loader.notification(NOTIFICATION_WM_GO_BACK_REQUEST)
		await get_tree().process_frame
		await get_tree().process_frame
		log_line("touch: back button -> paused=%s, on the way out=%s" % [get_tree().paused, Loader._leaving])
	log_line("touch done")
	Loader.leave()


# --- campaign stages ---------------------------------------------------------------------------------------------

func _run_stage() -> void:
	var pl: Player = Game.player
	log_line("stage %s start: character=%s model=%s units=%d buildings=%d breakables=%d civilians=%d nav=%d" % [
		stage, pl.char_id, pl.model_name, Game.units.size(), Game.level.buildings.size(),
		Game.level.breakables().size(), battle.civilians.people.size(), Game.level.nav_size])
	await wait(2.0)
	await shot("start")
	# the four sub-weapons
	var sq := Game.nearest_unit(pl.global_position, 200.0, Game.TEAM_REGIME) as Unit
	if sq:
		teleport(sq.global_position + Vector3(0, 0, 11), 0.0)
		await wait(0.5)
	for i in 4:
		pl.select_sub(i)
		face_nearest_enemy()
		await wait(0.2)
		await press("subweapon")
		await wait(1.4 if i != 2 else 2.2)
		await shot("sub_%s" % Player.SUBS[i])
	log_line("subs left: %s  smoke=%d gas=%d" % [pl.subs, Effects.smokes.size(), Effects.gases.size()])
	await combo(6, true)
	await combo(3, true)
	await shot("fight")
	match stage:
		"foundry":
			await _foundry()
		"prison":
			await _prison()
		"radio":
			await _radio()
		"harbour":
			await _harbour()
		"dam":
			await _dam()
	await _boss_steps()


func _capture_all() -> void:
	for attempt in 8:   # anything a counterattack takes back meanwhile is taken again
		for o in battle.outposts:
			if o.team == Game.TEAM_REGIME and battle.phase == 0:
				teleport(open_near(o.global_position + Vector3(0, 0, 14)), 0.0)
				await wait(1.0)
				if attempt == 0 and not quick:   # fight the garrison down first, as a player would
					var ko0: int = Game.ko_count
					await brawl(o.global_position, 45.0, func(): return o.team != Game.TEAM_REGIME or o.strength <= 0)
					log_line("brawl at %s: %d KOs, strength %d/%d, regime alive=%d" % [o.title, Game.ko_count - ko0,
						o.strength, o.strength_max, Game.count_team(Game.TEAM_REGIME)])
				await force_capture(o)
				log_line("outpost %s team=%d captured=%d allies=%d" % [o.title, o.team, battle.captured,
					Game.count_team(Game.TEAM_REBEL)])
				await _stage_hook_after_capture()


func _stage_hook_after_capture() -> void:
	while Game.cinematic:
		await wait(0.5)
	if stage in ["foundry", "harbour", "dam"] and battle._duel_state == 0:
		teleport((battle.CROSSING if stage == "foundry" else battle.DUEL_AT) + Vector3(0, 0, 6), 0.0)
		await wait(1.5)
		log_line("duel: state=%d" % battle._duel_state)
		if battle._duel_state == 1:
			await shot("duel")
			var foe: Unit = battle._duel.duelist
			kill(foe)
			await finish(foe)
			await wait(1.5)
			log_line("duel over: state=%d morale=%.0f" % [battle._duel_state, Game.morale])


func _foundry() -> void:
	var pl: Player = Game.player
	var b: SpotterBalloon = battle.balloon
	# stand in the searchlight's pool: the mortars should come
	# hold the pool on open ground in the east lane (its patrol path crosses the rail wagons)
	var spot := Vector3(25, 0, -24)
	teleport(spot, 0.0)
	for i in 12:
		b.beam.aim = spot
		pl.global_position = spot
		await wait(0.25)
	await wait(1.2)
	await shot("balloon_spotted")
	await wait(1.5)
	await shot("mortars")
	log_line("balloon: lock=%.1f hp=%d" % [b.beam._lock, int(pl.hp)])
	teleport(FoundryLevel.WINCH + Vector3(0, 0, 6), 0.0)
	await wait(0.5)
	face_nearest_enemy()
	b.winch.damage(9999.0, Vector3.FORWARD, true)
	await wait(2.0)
	await shot("balloon_free")
	log_line("balloon down: %s" % battle._balloon_down)
	await _capture_all()
	await wait(4.0)
	log_line("sappers: phase=%d charges=%d timer=%.0f" % [battle.phase, battle.charges.size(), battle._sapper_t])
	for c in battle.charges:
		teleport(c.global_position + Vector3(0, 0, 1.0), 0.0)
		for i in 16:
			pl.global_position = c.global_position + Vector3(0, 0, 1.0)
			await wait(0.25)
		if c == battle.charges[0]:
			await shot("defuse")
	log_line("defused=%d furnace_lost=%s phase=%d" % [battle._defused, battle._furnace_lost, battle.phase])
	# the relief columns of the second front reach the furnace yard
	var ko0: int = Game.ko_count
	await brawl(FoundryLevel.FURNACE + Vector3(0, 0, 20), 30.0)
	log_line("second front: %d KOs at the furnace, regime alive=%d" % [Game.ko_count - ko0,
		Game.count_team(Game.TEAM_REGIME)])


func _prison() -> void:
	var pl: Player = Game.player
	var b: SearchBeam = battle.beams[0]
	teleport(Vector3(-24, 0, 62), PI * 0.8)
	await wait(1.0)
	await shot("searchlight")
	for i in 10:
		pl.global_position = b.aim
		await wait(0.25)
	await wait(1.5)
	await shot("alarm")
	log_line("alarm: alarms=%d dogs=%d" % [battle.alarms,
		Game.units.filter(func(u): return u is Enemy and u.kind == Enemy.Kind.DOG).size()])
	var lvl: PrisonLevel = Game.level
	for sl in lvl.searchlights:
		teleport(sl.tower.global_position + Vector3(0, 0, 5), 0.0)
		await wait(0.6)
		sl.tower.damage(9999.0, Vector3(0, 0, -1), true)
		await wait(1.0)
	await wait(5.0)
	log_line("lights out=%d phase=%d gate_open=%s" % [battle._lights_out, battle.phase, lvl.gate_open])
	teleport(PrisonLevel.GATE + Vector3(0, 0, 8), 0.0)
	await wait(1.0)
	await shot("gate_open")
	for i in battle.doors.size():
		var d: Destructible = battle.doors[i]
		teleport(d.global_position + Vector3(0, 0, 4), 0.0)
		await wait(1.0)
		await brawl(d.global_position, 15.0)
		teleport(d.global_position + Vector3(0, 0, 4), 0.0)
		d.damage(9999.0, Vector3(0, 0, -1), true)
		await wait(2.0)
		if i == 0 or i == 2:
			await shot("cell_block_%d" % i)
	log_line("blocks=%d ilya=%d phase=%d civilians=%d KO=%d" % [battle._blocks_open, battle._ilya_state, battle.phase,
		battle.civilians.people.size(), Game.ko_count])
	# the breakout: through the work gate and down the quarry road, roadblock by roadblock
	await wait(3.0)
	log_line("breakout: phase=%d roadblocks=%d north_gate_open=%s" % [battle.phase, battle.roadblocks.size(),
		lvl.north_body == null])
	if is_instance_valid(battle.ilya):
		var il: Ally = battle.ilya
		il.died.connect(func(_u): log_line("Ilya fell at %s (hero at %s, %d regime within 12 m)" % [
			il.global_position.snapped(Vector3.ONE), Game.player.global_position.snapped(Vector3.ONE),
			Game.units_near(il.global_position, 12.0, Game.TEAM_REGIME).size()]))
	teleport(PrisonLevel.NORTH_GATE + Vector3(0, 0, -8), 0.0)
	await wait(1.0)
	await shot("breakout")
	for i in PrisonLevel.ROADBLOCKS.size():
		var rb: Vector3 = PrisonLevel.ROADBLOCKS[i]
		teleport(open_near(rb + Vector3(0, 0, 14)), 0.0)
		await wait(1.0)
		var ko0: int = Game.ko_count
		# beat the roadblock's defenders until its officer comes forward, then bring him down - without
		# running on to the next roadblock
		var broken := func() -> bool:
			return battle._blocks_cleared > i
		await brawl(rb, 120.0, broken, 24.0)
		var off = battle.roadblocks[i]
		if battle._blocks_cleared <= i and not is_instance_valid(off):
			log_line("roadblock %d: officer never came forward (%d defenders left)" % [i, battle._block_left])
			battle._block_left = 0
			battle._officer_forward(i)
			await wait(1.0)
			off = battle.roadblocks[i]
		if battle._blocks_cleared <= i and is_instance_valid(off) and not off.dead:
			kill(off)
		await wait(1.5)
		log_line("roadblock %d: %d KOs, cleared=%d phase=%d regime alive=%d ilya=%s" % [i, Game.ko_count - ko0,
			battle._blocks_cleared, battle.phase, Game.count_team(Game.TEAM_REGIME),
			"%d/%d" % [battle.ilya.hp, battle.ilya.max_hp] if is_instance_valid(battle.ilya) and not battle.ilya.dead
			else "fallen"])
		if i == 1:
			await shot("quarry_road")


func _radio() -> void:
	var pl: Player = Game.player
	var bbs: Array = Game.level.destructibles.filter(func(d): return d.kind == "billboard")
	log_line("radio: billboards=%d speakers=%d" % [bbs.size(), Game.level.speakers.size()])
	teleport(Vector3(-4, 0, 32), -PI * 0.5)
	await wait(1.0)
	await shot("billboard")
	for d in bbs:
		d.damage(9999.0, Vector3(-1, 0, 0), true)
	await wait(2.0)
	await shot("billboard_down")
	await _capture_all()
	await wait(4.0)
	log_line("hold: phase=%d dana=%d" % [battle.phase, battle._dana_state])
	teleport(RadioLevel.TRANSMIT + Vector3(0, 0, 6), 0.0)
	# hold the plaza: fight the columns round the transmitter, clearing its surroundings now and then
	var ko0: int = Game.ko_count
	for i in 20:
		await brawl(RadioLevel.TRANSMIT, 4.0)
		for u in Game.units_near(RadioLevel.TRANSMIT, battle.HOLD_R + 2.0, Game.TEAM_REGIME):
			kill(u)
		pl.hp = pl.max_hp
		if i == 6:
			await shot("broadcast")
		if battle.phase != 1:
			break
	log_line("hold: %d KOs during the broadcast, waves=%d" % [Game.ko_count - ko0, battle._wave])
	log_line("broadcast=%.1f blocked=%s wave=%d" % [battle.broadcast, battle._blocked, battle._wave])
	battle.broadcast = battle.HOLD_TIME - 2.0
	for i in 12:
		if battle.phase == 1:
			for u in Game.units_near(RadioLevel.TRANSMIT, 14.0, Game.TEAM_REGIME):
				kill(u)
		await wait(0.5)
	log_line("broadcast done: phase=%d dana=%d" % [battle.phase, battle._dana_state])


func _harbour() -> void:
	var pl: Player = Game.player
	var gun: CoastGun = battle.coast
	await _capture_all()
	log_line("docks: berths shut=%s barges landed=%d sunk=%d salvos=%d in the harbour=%d" % [battle._shut.keys(), battle.barges_landed,
		battle.barges_lost, battle.cruiser.salvos, battle.swept])
	var t0 := 0.0
	while battle.phase == 0 or battle.outposts.size() < 7 or not Game.level.bridge_down:
		await film_over()
		await wait(0.5)
		t0 += 0.5
		if t0 > 30.0:
			break
	var way: PackedVector3Array = Game.level.find_path(HarbourLevel.PIER, HarbourLevel.BATTERY)
	log_line("bridge: down=%s after %.1f s, path over it=%d points, %.0f m" % [Game.level.bridge_down, t0, way.size(), _length(way)])
	var o: Outpost = battle.outposts[-1]
	teleport(open_near(o.global_position + Vector3(0, 0, 8)), 0.0)
	await wait(1.0)
	var ko0: int = Game.ko_count
	if not quick:
		await brawl(o.global_position, 45.0, func(): return o.team != Game.TEAM_REGIME or o.strength <= 0)
		log_line("brawl at %s: %d KOs, strength %d/%d" % [o.title, Game.ko_count - ko0, o.strength, o.strength_max])
	await force_capture(o)
	await wait(1.5)
	await film_over()
	log_line("battery: team=%d phase=%d gun manned=%s loaded=%.2f" % [o.team, battle.phase, gun.manned, gun.loaded])
	for i in 3:
		t0 = Game.battle_time
		ko0 = Game.ko_count
		var idle := 0
		if quick:
			gun.loaded = 1.0
		while gun.loaded < 1.0 and Game.battle_time - t0 < 80.0:      # keep the dockers' backs free
			await brawl(HarbourLevel.GUN + Vector3(0, 0, 8), 4.0, func(): return gun.loaded >= 1.0, 24.0)
			idle += 1 if gun.stalled else 0
			pl.hp = pl.max_hp
		log_line("loading %d: %.0f s, held up in %d of the checks, %d KOs, allies=%d" % [i + 1, Game.battle_time - t0, idle, Game.ko_count - ko0,
			Game.count_team(Game.TEAM_REBEL)])
		var shot0 := gun.shots
		for k in 40:
			teleport(gun.ring_pos(), PI)
			await wait(0.25)
			if gun.shots > shot0:
				break
		await wait(1.6)
		await shot("gun_%d" % (i + 1))
		while Game.cinematic:
			await wait(0.5)
		await wait(1.0)
		log_line("shot %d: fired=%s cruiser hits=%d down=%s phase=%d" % [i + 1, gun.shots > shot0, battle.cruiser.hits, battle.cruiser.down, battle.phase])


func _dam() -> void:
	var pl: Player = Game.player
	# whoever is thrown over an edge falls
	var foe := Enemy.create(Enemy.Kind.GRUNT)
	foe.position = Vector3(-33.2, 0, -14)
	battle.units_root.add_child(foe)
	await wait(0.3)
	foe.take_hit({"damage": 5.0, "kind": "launch", "dir": Vector3.RIGHT, "force": 14.0, "lift": 5.0, "source": pl})
	var low := 0.0
	for i in 60:
		await wait(0.05)
		if is_instance_valid(foe):
			low = minf(low, foe.position.y)
	log_line("gorge: a soldier thrown in fell to %.0f m, counted %d" % [low, battle.swept])
	# the electric fence bites whoever is driven against it
	var seg: Array = battle.map.fences[1]
	var at: Vector3 = ((seg[0] as Vector3) + seg[1]) * 0.5
	teleport(open_near(at + Vector3(8, 0, 0)), 0.0)
	var foe2 := Enemy.create(Enemy.Kind.GRUNT)
	foe2.position = at + Vector3(2.4, 0, 0)
	battle.units_root.add_child(foe2)
	await wait(0.3)
	foe2.take_hit({"damage": 5.0, "kind": "knockdown", "dir": Vector3.LEFT, "force": 14.0, "source": pl})
	await wait(1.2)
	log_line("fence: live=%s struck=%d" % [battle.fence.live, battle.fence.struck])
	# a stack of logs
	var stack: Destructible = Game.level.destructibles.filter(func(d): return d.kind == "logs")[0]
	teleport(open_near(stack.global_position + Vector3(0, 0, -6)), 0.0)
	await wait(0.4)
	stack.damage(999.0, Vector3.BACK, true)
	await wait(3.0)
	await shot("logs")
	log_line("logs: broken=%s counted over the edge=%d" % [stack.is_broken, battle.swept])
	await _capture_all()
	log_line("valley: captured=%d fences live=%s cabins up=%d avalanche took %d over the edge=%d" % [battle.captured, battle.fence.live, battle.cable.rides, battle.slide.taken, battle.swept])
	var t0 := 0.0
	while not battle.map.crest_open and t0 < 30.0:
		await film_over()
		await wait(0.5)
		t0 += 0.5
	await film_over()
	await wait(4.0)
	var way: PackedVector3Array = Game.level.find_path(Vector3(-79, 0, -101), DamLevel.DAM)
	log_line("crest: open=%s phase=%d, path from the west road=%d points, %.0f m" % [battle.map.crest_open, battle.phase, way.size(), _length(way)])
	teleport(Vector3(-46, 0, -100), 0.0)
	t0 = 0.0
	while battle.phase == 1 and t0 < 220.0:
		var live: Array = battle._live()
		if live.is_empty():
			await wait(0.5)
			t0 += 0.5
			continue
		var t: ChargeTrolley = live[0]
		teleport(t.global_position + Vector3(0, 0, 1.2), 0.0)
		pl.hp = pl.max_hp
		await wait(0.25)
		t0 += 0.25
		if t.progress > 0.4 and not has_meta("trolley"):
			set_meta("trolley", true)
			await shot("trolley")
	log_line("charges: sent=%d stopped=%d blown=%d wave=%d phase=%d after %.0f s" % [battle.trolleys.size(), battle.trolleys.filter(func(x): return not is_instance_valid(x) or x.done).size(),
		battle.blown, battle._wave, battle.phase, t0])


func _length(way: PackedVector3Array) -> float:
	var out := 0.0
	for i in range(1, way.size()):
		out += way[i].distance_to(way[i - 1])
	return out


func _boss_steps() -> void:
	var pl: Player = Game.player
	var t0 := 0.0
	while not is_instance_valid(battle.boss) and t0 < 40.0:
		await wait(0.5)
		t0 += 0.5
	if is_instance_valid(battle.boss) and cine:
		await wait_cine("boss", 300.0)
	if not is_instance_valid(battle.boss):
		log_line("NO BOSS after %.0f s (phase=%d)" % [t0, battle.phase])
		Loader.leave()
		return
	var b: Unit = battle.boss
	log_line("boss %s: model=%s hp=%d" % [b.display_name, b.model_name, int(b.hp)])
	teleport(b.global_position + Vector3(0, 0, 7), 0.0)
	await wait(2.5)
	await shot("boss")
	face_nearest_enemy()
	await combo(4, true)
	if not is_instance_valid(b) or b.dead:
		log_line("boss already down")
		Loader.leave()
		return
	b.take_hit({"damage": b.hp - b.max_hp * 0.6, "kind": "heavy", "source": pl, "dir": b.forward()})
	await wait(4.0)
	await shot("boss_phase2")
	log_line("boss phase=%d hp=%d state=%d attack=%s" % [b.boss_phase, int(b.hp), b.state, b.attack_name])
	await wait(4.0)
	b.take_hit({"damage": b.hp - b.max_hp * 0.3, "kind": "heavy", "source": pl, "dir": b.forward()})
	await wait(5.0)
	await shot("boss_phase3")
	log_line("boss phase=%d hp=%d state=%d attack=%s" % [b.boss_phase, int(b.hp), b.state, b.attack_name])
	await wait(3.0)
	if stage == "radio":
		log_line("duel: state=%d" % battle._duel_state)
		await shot("duel_ring")
	kill(b)
	await finish(b)
	await wait(2.5)
	await shot("victory")
	var t1 := 0.0
	while battle.hud.end_layer == null and t1 < 30.0:
		await wait(0.5)
		t1 += 0.5
	await wait(4.5)
	await shot("results")
	log_perf()
	var r: Dictionary = battle.results(true)
	log_line("results: rank=%s score=%d grades=%s bonus=%s" % [r.rank, r.score,
		r.grades.map(func(g): return "%s:%s" % [g[0], g[2]]), r.bonus])
	log_line("campaign: unlocked=%d record=%s" % [Campaign.unlocked, Campaign.record(stage, Game.character)])
	var hero := Game.player as Player
	log_line("xp: %s Lv %d -> %d, gained %d (KOs and bonus), total %d, saved %d" % [hero.char_id, hero.start_level,
		hero.level, hero.xp_gained, Campaign.fighter_xp(hero.char_id), _saved_xp(hero.char_id)])
	Loader.leave()


# --- crowd benchmark ---------------------------------------------------------------------------------------------

var stress := 0             # "stress=N": N regime soldiers about the city (see _run_stress)
var stress_secs := 60.0
var stress_shots := false
var stress_calm := false    # "calm": the hero stands still in the plaza, the soldiers stand about him


## Times the scripted part of every physics frame: from before the first node's _physics_process
## (priority -100000) to after the last one's (priority 100000).
class PhysMark extends Node:
	var on_tick: Callable

	func _physics_process(_delta: float) -> void:
		on_tick.call()


var _phys_t0 := 0
var _phys_ms: Array[float] = []
var _frame_ms: Array[float] = []
var _proc_ms: Array[float] = []
var _crowd_ms: Array[float] = []
var _draws: Array[float] = []
var _prims: Array[float] = []
var _counts: Array[Vector2i] = []   # (fully simulated, crowd) units, sampled every 5th frame
var _last_frame := 0
var _measuring := false
var _cpu0 := -1.0   # process CPU time (ms) and wall clock (usec) when the measurement began
var _wall0 := 0


## CPU time used by this process so far (all threads, user + system), in ms; -1 where unknown.
## Unlike wall-clock timings it is barely affected by other programs competing for the cores.
static func _cpu_ms() -> float:
	var f := FileAccess.open("/proc/self/stat", FileAccess.READ)
	if f == null:
		return -1.0
	var line := f.get_line()
	var fields := line.substr(line.rfind(")") + 2).split(" ")
	if fields.size() < 13:
		return -1.0
	return (float(fields[11]) + float(fields[12])) * 10.0   # clock ticks of 10 ms


func _process(_delta: float) -> void:
	if not _measuring:
		return
	var now := Time.get_ticks_usec()
	if _cpu0 < 0.0:
		_cpu0 = _cpu_ms()
		_wall0 = now
	if _last_frame > 0:
		_frame_ms.append((now - _last_frame) / 1000.0)
	_last_frame = now
	_proc_ms.append(Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0)
	if DisplayServer.get_name() != "headless":
		_draws.append(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
		_prims.append(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
	if _frame_ms.size() % 5 != 0:
		return
	var full := 0
	var crowd := 0
	for u in Game.units:
		if is_instance_valid(u) and u != Game.player:
			if u.crowd:
				crowd += 1
			else:
				full += 1
	_counts.append(Vector2i(full, crowd))


func _stress_marks() -> void:
	var a := PhysMark.new()
	a.process_physics_priority = -100000
	a.on_tick = func(): _phys_t0 = Time.get_ticks_usec()
	add_child(a)
	var b := PhysMark.new()
	b.process_physics_priority = 100000
	b.on_tick = func():
		if _measuring and _phys_t0 > 0:
			_phys_ms.append((Time.get_ticks_usec() - _phys_t0) / 1000.0)
			var c := Game.crowd_lod()
			_crowd_ms.append(c.think_usec / 1000.0 if c != null else 0.0)
	add_child(b)


## A random open spot of the city (streets, squares, outposts; not the walled Ministry district),
## at least `min_d` from the hero.
func _open_spot(min_d: float) -> Vector3:
	var lv: Level = Game.level
	var pl: Unit = Game.player
	for i in 60:
		var r: Rect2 = lv.open_rects.pick_random()
		if r.position.y < -54.0:
			continue
		var p := Vector3(randf_range(r.position.x + 2, r.end.x - 2), 0, randf_range(r.position.y + 2, r.end.y - 2))
		if lv.is_open(p) and (pl == null or pl.global_position.distance_to(p) >= min_d):
			return p
	return lv.player_start


## A squad: "post" (stands guard), "march" (hunts the hero) or "skirmish" (fights a band of rebels).
func _stress_squad(at: Vector3, n: int, mode: String) -> void:
	var lv: Level = Game.level
	for i in n:
		var p := at + Vector3(randf_range(-5, 5), 0, randf_range(-5, 5))
		if not lv.is_open(p):
			p = at
		var e := Enemy.new().configure(battle._mix_kind([1.0, 0.35, 0.4, 0.12, 0.1, 0.08]))
		e.position = p
		e.rotation.y = randf() * TAU
		battle.units_root.add_child(e)
		if mode == "march":
			e.aggro = true
			e.leash = 500.0
	if mode == "skirmish":
		var base := at + Vector3(randf_range(-7, 7), 0, randf_range(-7, 7))
		if not lv.is_open(base):
			base = at
		for i in maxi(3, n / 2):
			var a := Ally.new()
			a.guard_home = true
			a.position = base + Vector3(randf_range(-3, 3), 0, randf_range(-3, 3))
			battle.units_root.add_child(a)
			a.home = a.global_position


func _stress_mode() -> String:
	var r := randf()
	return "march" if r < 0.15 else ("skirmish" if r < 0.3 else "post")


func _stress_topup() -> void:
	var want := stress - Game.count_team(Game.TEAM_REGIME)
	while want > 0:
		var n := mini(want, randi_range(8, 12))
		_stress_squad(_open_spot(60.0), n, _stress_mode())
		want -= n


static func _pct(a: Array[float], q: float) -> float:
	if a.is_empty():
		return 0.0
	var s := a.duplicate()
	s.sort()
	return s[clampi(int(q * (s.size() - 1)), 0, s.size() - 1)]


static func _avg(a: Array) -> float:
	if a.is_empty():
		return 0.0
	var t := 0.0
	for v in a:
		t += float(v)
	return t / a.size()


## Why the fully simulated units are not part of the crowd right now (benchmark diagnostics).
func _full_reasons() -> String:
	var c := Game.crowd_lod()
	if c == null:
		return "-"
	var why := {}
	for u in Game.units:
		if not is_instance_valid(u) or u == Game.player or u.crowd:
			continue
		var k := "pending"
		if not c.far(u.global_position):
			k = "near"
		elif not c.can_batch(u):
			k = "kind"
		elif not u.state in [Unit.State.IDLE, Unit.State.MOVE]:
			k = "state%d" % u.state
		elif Game.battle_time - u.hurt_t <= 4.0:
			k = "hurt"
		elif not u._crowd_ready():
			k = "busy"
		why[k] = why.get(k, 0) + 1
	return str(why)


func _stress_report(tag: String) -> void:
	var fulls: Array = _counts.map(func(c): return c.x)
	var crowds: Array = _counts.map(func(c): return c.y)
	var cpu := _cpu_ms() - _cpu0
	var wall := (Time.get_ticks_usec() - _wall0) / 1000.0
	if _cpu0 >= 0.0 and wall > 0.0:
		log_line("%s: cpu %.0f ms over %.1f s = %.2f cores, %.2f ms per physics tick" % [tag, cpu, wall / 1000.0,
			cpu / wall, cpu / maxf(1.0, _phys_ms.size())])
	log_line(("%s: frames=%d frame avg=%.2f p50=%.2f p95=%.2f p99=%.2f max=%.2f ms | physics scripts avg=%.2f p95=%.2f " +
		"max=%.2f ms (crowd %.3f ms) | process avg=%.2f ms | units full=%.0f crowd=%.0f (max full %d) | draws=%.0f " +
		"prims=%.0f | regime=%d rebels=%d KO=%d") % [tag, _frame_ms.size(), _avg(_frame_ms), _pct(_frame_ms, 0.5),
		_pct(_frame_ms, 0.95), _pct(_frame_ms, 0.99), _pct(_frame_ms, 1.0), _avg(_phys_ms), _pct(_phys_ms, 0.95),
		_pct(_phys_ms, 1.0), _avg(_crowd_ms), _avg(_proc_ms), _avg(fulls), _avg(crowds),
		fulls.max() if not fulls.is_empty() else 0, _avg(_draws), _avg(_prims), Game.count_team(Game.TEAM_REGIME),
		Game.count_team(Game.TEAM_REBEL), Game.ko_count])


func _run_stress() -> void:
	var pl: Player = Game.player
	# a controlled population: no mission reinforcements or counterattacks
	battle._reinforce_t = 1e9
	battle._counter_t = 1e9
	_stress_marks()
	for i in 28:   # rebels about the city
		var a := Ally.new()
		a.position = _open_spot(10.0)
		battle.units_root.add_child(a)
	_stress_topup()
	await wait(3.0)
	var c := Game.crowd_lod()
	log_line("stress: n=%d lod=%s detail=%d radius=%.0f units=%d regime=%d rebels=%d crowd=%d" % [stress, Crowd.enabled,
		Settings.crowd_detail, c.radius() if c else 0.0, Game.units.size(), Game.count_team(Game.TEAM_REGIME),
		Game.count_team(Game.TEAM_REBEL), c.count() if c else 0])
	if stress_shots:
		await _stress_shots()
	if stress_calm:
		await _stress_calm()
		return
	var tour := [Vector3(0, 0, 30), Vector3(-40, 0, 40), Vector3(-76, 0, 52), Vector3(-30, 0, -25), Vector3(0, 0, -40),
		Vector3(40, 0, -25), Vector3(76, 0, 52), Vector3(40, 0, 40), Vector3(0, 0, 70)]
	var t_end := Game.battle_time + stress_secs
	var leg := 0
	var next_log := Game.battle_time + 10.0
	var next_top := Game.battle_time + 2.0
	_measuring = true
	while Game.battle_time < t_end:
		teleport(tour[leg % tour.size()], randf() * TAU)
		leg += 1
		var t_leg := Game.battle_time + 8.0
		while Game.battle_time < t_leg and Game.battle_time < t_end:
			face_nearest_enemy()
			await combo(4, true)
			if Game.battle_time >= next_top:
				next_top = Game.battle_time + 2.0
				_stress_topup()
			if Game.battle_time >= next_log:
				next_log = Game.battle_time + 10.0
				var cl := Game.crowd_lod()
				log_line("stress t=%.0f fps=%d units=%d regime=%d crowd=%d promoted=%d demoted=%d KO=%d full: %s" % [
					stress_secs - (t_end - Game.battle_time), Engine.get_frames_per_second(), Game.units.size(),
					Game.count_team(Game.TEAM_REGIME), cl.count() if cl else 0, cl.promoted if cl else 0,
					cl.demoted if cl else 0, Game.ko_count, _full_reasons()])
	_measuring = false
	_stress_report("stress n=%d %s" % [stress, "lod" if Crowd.enabled else "nolod"])
	Loader.leave()


## Per-unit cost: the hero stands in the plaza with all soldiers placed 12-40 m around him, idle.
func _stress_calm() -> void:
	var pl: Player = Game.player
	teleport(Vector3(0, 0, 12), 0.0)
	pl.invuln = true
	for u in Game.units.duplicate():
		if u is Enemy and not u.named and u.ground_y < 0.5 and u.kind != Enemy.Kind.SNIPER:
			var p := Vector3.ZERO
			for i in 20:
				var a := randf() * TAU
				p = Vector3(0, 0, 12) + Vector3(cos(a), 0, sin(a)) * randf_range(12.0, 40.0)
				if Game.level.is_open(p):
					break
			u.wake()
			u.global_position = p
			u.home = p
			u.aggro = false
			u.target = null
			u.passive = 3
			u.watch_at = pl.global_position
	await wait(3.0)
	_measuring = true
	await wait(stress_secs)
	_measuring = false
	_stress_report("calm n=%d %s r=%.0f" % [stress, "lod" if Crowd.enabled else "nolod",
		Game.crowd_lod().radius() if Game.crowd_lod() else 0.0])
	Loader.leave()


## Screenshots of the crowd from the game camera: close by, down a long street, from high up.
func _stress_shots() -> void:
	var cam: CameraRig = battle.cam
	# the same squad close up, fully simulated and then batched: same build, colours, light, pose
	# (everybody holds still meanwhile, as in a cut-scene, so nobody walks into the picture)
	Game.cinematic = true
	var kinds := [Enemy.Kind.GRUNT, Enemy.Kind.RIFLE, Enemy.Kind.SHIELD, Enemy.Kind.GRUNT, Enemy.Kind.FLAMER,
		Enemy.Kind.RIOT, Enemy.Kind.GRUNT, Enemy.Kind.DOG, Enemy.Kind.RIFLE]
	var spots: Array[Vector3] = []
	for tries in 80:
		var at := _open_spot(40.0)
		spots.clear()
		if not Game.level.is_open(at + Vector3(0, 0, 9)):   # room for the camera behind the hero
			continue
		if Game.units_near(at + Vector3(0, 0, -6), 16.0).size() > 2:   # away from the outposts' posts and booths
			continue
		for i in kinds.size():
			var q := at + Vector3(-3.0 + (i % 3) * 3.0, 0, -8.0 - (i / 3) * 2.5)
			if Game.level.is_open(q) and Game.units_near(q, 2.0).is_empty() \
					and Game.level.line_clear(at + Vector3(0, 0, 9), q):   # nothing between it and the camera
				spots.append(q)
		if spots.size() == kinds.size():
			teleport(at, 0.0)
			cam.distance = 9.0
			cam.pitch = -0.32
			break
	var squad: Array[Enemy] = []
	for i in spots.size():
		var e := Enemy.new().configure(kinds[i])
		e.position = spots[i]
		e.rotation.y = randf_range(-0.8, 0.8)
		battle.units_root.add_child(e)
		squad.append(e)
	Crowd.radius_override = 1000.0
	Game.crowd_lod()._apply_settings()
	await wait(1.5)
	await shot("crowd_cmp_full")
	Crowd.radius_override = 2.0
	Game.crowd_lod()._apply_settings()
	await wait(2.5)
	await shot("crowd_cmp_batched")
	log_line("showcase squad: %d of %d batched" % [squad.filter(func(e): return e.crowd).size(), squad.size()])
	Crowd.radius_override = 0.0
	Game.crowd_lod()._apply_settings()
	Game.cinematic = false
	cam.distance = 7.2
	cam.pitch = -0.36
	teleport(Vector3(0, 0, 62), 0.0)
	await wait(2.0)
	await shot("crowd_near")
	teleport(Vector3(-20, 0, 40), -PI / 2.0)
	cam.pitch = -0.12
	await wait(2.0)
	await shot("crowd_street")
	teleport(Vector3(0, 0, 22), 0.0)
	cam.distance = 30.0
	cam.pitch = -0.55
	await wait(2.0)
	await shot("crowd_far")
	cam.distance = 7.2
	cam.pitch = -0.36
