extends CanvasLayer
## Between the menu (or a finished stage) and the next stage: a loading card instead of a frozen black
## screen. start() fades the card in and loads the stage's scene in the background; then the stage is built
## (that takes the main thread, so Level and Unit call pulse() and the card's fuse is redrawn from there
## with RenderingServer.force_draw); when the stage is ready (BattleBase calls stage_ready()) the game stays
## paused behind the card for a few frames, so the first, slow frames of the new stage are not seen, and
## then the card dissolves into the stage's intro flight. The build time of each stage is remembered
## (user://loader.cfg) to pace the fuse.

signal revealed

const CFG := "user://loader.cfg"
const FADE_IN := 0.5
const MIN_SHOW := 1.4        # the card stays at least this long before the build starts (time to read it)
const FADE_OUT := 0.9
const FETCH_SHARE := 0.12    # part of the fuse for loading the scene file; the build gets the rest
const PULSE_MS := 50         # redraw the card at most this often while the stage is built ...
const PULSE_SHARE := 0.2     # ... and spend at most about this part of the build time on redrawing it
const LEAVE_MS := 20000      # leave() waits at most this long for work in the background

var _card: LoadCard
var _phase := ""             # "", "fetch", "build", "hold", "test", "out"
var _stage := 0
var _st: Dictionary = {}     # what is being loaded: a stage of Campaign.STAGES or Campaign.TRAINING
var _path := ""
var _t := 0.0
var _shown := false
var _build_t0 := 0
var _expect_ms := 3000.0
var _last_pulse := 0
var _draw_ms := 0.0          # what the last redraw of the card cost
var _hold_t := 0.0
var _hold_frames := 0
var _air: AudioStreamPlayer
var _tip_i := -1
var _leaving := false


func _ready() -> void:
	layer = 110
	process_mode = Node.PROCESS_MODE_ALWAYS
	get_tree().auto_accept_quit = false   # the window's close button goes through leave() too
	get_tree().quit_on_go_back = false


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		leave()
	elif what == NOTIFICATION_WM_GO_BACK_REQUEST:
		_go_back()


## A phone's back button, or the swipe in from the edge of the screen (which happens by accident with a thumb on the stick):
## one page back in the menus, in a battle the pause menu and out of it again. Only on the front page of the main menu it
## ends the game.
func _go_back() -> void:
	var at := get_tree().current_scene
	if at != null and at.has_method("at_front") and at.at_front():
		leave()
		return
	for down in [true, false]:
		var e := InputEventAction.new()
		e.action = "pause"
		e.pressed = down
		Input.parse_input_event(e)


## Ends the game. Godot 4.8 never comes back from closing down when more work is queued in the background than it has
## threads for it (a stage that is loading, materials that are being prepared). So from here on nothing new is drawn
## or started, and the last piece of work in that queue is awaited before the engine is told to stop.
func leave() -> void:
	if _leaving:
		return
	_leaving = true
	Campaign.flush()
	set_process(false)
	get_tree().paused = true
	AudioServer.set_bus_mute(0, true)
	RenderingServer.render_loop_enabled = false
	var last := WorkerThreadPool.add_task(func() -> void: pass)
	var t0 := Time.get_ticks_msec()
	while not WorkerThreadPool.is_task_completed(last):
		if Time.get_ticks_msec() - t0 > LEAVE_MS:
			OS.kill(OS.get_process_id())   # something is stuck: better gone at once than hanging about
		await get_tree().process_frame
	WorkerThreadPool.wait_for_task_completion(last)
	get_tree().quit()


## Is the card (still) covering the screen? The intro skips its own fade from black then.
func covering() -> bool:
	return _phase != "" and _phase != "out"


## Is a stage being loaded or revealed?
func busy() -> bool:
	return _phase != ""


## Loads campaign stage i behind the loading card.
func start(i: int) -> void:
	if _phase != "":
		return
	_stage = clampi(i, 0, Campaign.STAGES.size() - 1)
	start_scene(Campaign.STAGES[_stage])


## Loads a stage-like scene ({id, scene, title, ...}) behind the loading card.
func start_scene(st: Dictionary) -> void:
	if _phase != "":
		return
	_st = st
	_path = String(st.scene)
	if ResourceLoader.load_threaded_request(_path) != OK:
		_path = ""
	var cf := ConfigFile.new()
	cf.load(CFG)
	_expect_ms = float(cf.get_value("build_ms", String(st.id), 3000.0))
	Engine.time_scale = 1.0
	if Game.in_battle:
		get_tree().paused = true   # a restart or the next stage: the old battle freezes under the card
	_tip_i = (_tip_i + 1 + randi() % (LoadCard.TIPS.size() - 1)) % LoadCard.TIPS.size()
	_card = LoadCard.new()
	_card.setup(st, Game.character, _tip_i, Game.second if Game.second != Game.character else "")
	_card.modulate.a = 0.0
	add_child(_card)
	_card.set_progress(0.0)
	var tw := _card.create_tween()
	tw.tween_property(_card, "modulate:a", 1.0, FADE_IN).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_callback(func(): _shown = true)
	_shown = false
	_t = 0.0
	_phase = "fetch"
	_start_air()


# --- what will be needed later -----------------------------------------------------------------------

var _to_fetch := {}          # paths, in this order
var _fetching := ""
var _kept := {}              # path -> Resource, until the next stage

## Loads files in the background, one after the other. load() then finds them there, and the picture does not halt when something is
## seen or heard for the first time in the middle of a battle.
func fetch(paths: Array) -> void:
	for p in paths:
		if not _kept.has(p):
			_to_fetch[p] = true


func _fetch() -> void:
	if _fetching != "":
		if ResourceLoader.load_threaded_get_status(_fetching) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return
		_kept[_fetching] = ResourceLoader.load_threaded_get(_fetching)
		_fetching = ""
	for p in _to_fetch.keys():
		if _leaving:
			return
		_to_fetch.erase(p)
		if ResourceLoader.exists(p) and ResourceLoader.load_threaded_request(p) == OK:
			_fetching = p
			return


func _process(delta: float) -> void:
	if _fetching != "" or not _to_fetch.is_empty():
		_fetch()
	match _phase:
		"fetch":
			_t += delta
			var prog := []
			var st := ResourceLoader.load_threaded_get_status(_path, prog) if _path != "" \
					else ResourceLoader.THREAD_LOAD_FAILED
			var f: float = prog[0] if not prog.is_empty() else 0.0
			_card.set_progress(FETCH_SHARE * minf(f, _t / MIN_SHOW))
			if st == ResourceLoader.THREAD_LOAD_IN_PROGRESS or not _shown or _t < MIN_SHOW:
				return
			_card.set_progress(FETCH_SHARE)
			var ps: PackedScene = ResourceLoader.load_threaded_get(_path) if st == ResourceLoader.THREAD_LOAD_LOADED \
					else load(String(_st.scene))
			if not Campaign.training:
				Campaign.current = _stage
			Engine.time_scale = 1.0
			_phase = "build"
			_build_t0 = Time.get_ticks_msec()
			_last_pulse = 0
			_draw_ms = 0.0
			get_tree().change_scene_to_packed(ps)
		"build":
			pulse()
			if Time.get_ticks_msec() - _build_t0 > 30000:
				_release()   # the stage never reported in: don't hide the game forever
		"hold":
			_hold_t += delta / maxf(Engine.time_scale, 0.05)
			_hold_frames += 1
			# a few frames for the renderer to settle (shaders, shadows), then until a frame comes quickly
			if _hold_frames >= 4 and _hold_t >= 0.3 and (delta < 0.05 or _hold_t > 2.5):
				if PictureTest.due(String(_st.get("id", "stage"))):
					_test()
				else:
					_release()


## Called often while a stage is built (Level.place, Unit.setup_model): advances the fuse by the time
## spent against the time this stage took last time, and redraws the card now and then.
func pulse() -> void:
	if _phase != "build" or _card == null:
		return
	var now := Time.get_ticks_msec()
	if now - _last_pulse < maxf(PULSE_MS, _draw_ms * (1.0 - PULSE_SHARE) / PULSE_SHARE):
		return
	var f := float(now - _build_t0) / maxf(_expect_ms, 300.0)
	_card.set_progress(FETCH_SHARE + (0.97 - FETCH_SHARE) * (1.0 - exp(-2.0 * f)))
	RenderingServer.force_draw()
	_last_pulse = Time.get_ticks_msec()
	_draw_ms = float(_last_pulse - now)


## BattleBase, at the end of its _ready: the stage is built. Holds it paused behind the card for a moment.
func stage_ready() -> void:
	if _phase != "build":
		return
	var ms := float(Time.get_ticks_msec() - _build_t0)
	var cf := ConfigFile.new()
	cf.load(CFG)
	var key := String(_st.get("id", "stage"))
	cf.set_value("build_ms", key, lerpf(float(cf.get_value("build_ms", key, ms)), ms, 0.6))
	cf.save(CFG)
	_card.set_progress(1.0)
	_card.set_status("READY", UiKit.GOLD)
	_phase = "hold"
	_hold_t = 0.0
	_hold_frames = 0
	get_tree().paused = true


## The first time a stage is loaded on a device its picture is tried out, with the view the player will have of it (PictureTest).
## If nothing but Low is left, the stage is built once more: its simpler surfaces and scenery belong to the building of it.
func _test() -> void:
	_phase = "test"
	_card.set_status("TRYING OUT THE PICTURE", UiKit.GOLD)
	var before := Settings.quality
	var shown := get_viewport().get_camera_3d()
	var eye := _eye()
	var q: int = await PictureTest.run(String(_st.get("id", "stage")), before)
	if _phase != "test":
		return
	if is_instance_valid(eye):
		eye.queue_free()
	if is_instance_valid(shown):
		shown.make_current()
	if q != before:
		_card.set_status("PICTURE QUALITY FOR THIS DEVICE: %s" % String(Settings.QUALITY_NAMES[q]).to_upper(), UiKit.GOLD)
		await get_tree().create_timer(1.2, true, false, true).timeout
	if _phase != "test":
		return
	if q < 1 and before > 0:
		_phase = "build"
		_build_t0 = Time.get_ticks_msec()
		_last_pulse = 0
		get_tree().change_scene_to_file(String(_st.scene))
	else:
		_release()


## A camera behind the player's shoulders, as in the battle (the intro's own is somewhere over the roofs).
func _eye() -> Camera3D:
	var b = Game.battle
	if b == null or not is_instance_valid(b) or b.player == null:
		return null
	var p: Node3D = b.player
	var ahead := Vector3(sin(p.rotation.y), 0.0, cos(p.rotation.y))
	var c := Camera3D.new()
	c.fov = CameraRig.BASE_FOV
	c.far = 400.0
	b.add_child(c)
	c.global_position = p.global_position - ahead * 6.0 + Vector3(0.0, 3.0, 0.0)
	c.look_at(p.global_position + ahead * 8.0 + Vector3(0.0, 1.0, 0.0))
	c.make_current()
	return c


func _release() -> void:
	get_tree().paused = false
	_phase = "out"
	_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var card := _card
	var tw := card.create_tween()
	tw.tween_property(card, "modulate:a", 0.0, FADE_OUT).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tw.tween_callback(func():
		card.queue_free()
		if _card == card:
			_card = null
			_phase = ""
		revealed.emit())
	_stop_air(FADE_OUT + 1.2)


## A distant battle under the card: the city is already fighting while the stage loads. It runs on its own
## player and fades out under the stage's own ambience.
func _start_air() -> void:
	var s := Sfx.stream("battle_distant_loop")
	if s == null:
		return
	if s is AudioStreamOggVorbis:
		s.loop = true
	if _air == null:
		_air = AudioStreamPlayer.new()
		_air.bus = &"World"
		add_child(_air)
	_air.stream = s
	_air.volume_db = -40.0
	_air.play()
	_air.create_tween().tween_property(_air, "volume_db", -20.0 + linear_to_db(Sfx.master_volume), 1.5)


func _stop_air(t: float) -> void:
	if _air == null or not _air.playing:
		return
	var air := _air
	var tw := air.create_tween()
	tw.tween_property(air, "volume_db", -50.0, t).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	tw.tween_callback(air.stop)
