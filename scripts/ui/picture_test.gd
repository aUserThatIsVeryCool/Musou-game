class_name PictureTest
extends RefCounted
## Finds the picture quality that suits the device by drawing with it: the game's own picture, for a second or two behind a
## card. It begins with the best level and goes down until a frame is ready in time.
##  - "menu": the first time the game is started, the main menu is tested. That rules out what the device can't manage at all.
##  - a stage's id: the first time a stage is loaded, it is tested as well, behind its loading card (Loader._test) - a battle is
##    a much bigger picture than the menu. Here the quality can only go down.
## Settings.quality_auto says whether the player leaves the quality to this ("Auto", the default), Settings.tested where it has
## been tested on what. Another graphics card or a much larger picture, and the test is due again.

## What a calm view may take of the graphics card's time (ms). At 60 pictures a second there are 16.7: the rest is for the thick of a
## battle, for smoke, blood and three dozen soldiers around the hero.
static var gpu_ms := 12.0
## What the processor may take to hand the picture over: the soldiers need the greater part of its time.
static var cpu_ms := 6.5
const HOPELESS := 3.5         # so many times too slow: the level below is not worth a try either
const LEAST_S := 0.5          # a graphics card that has been idle takes a moment to wake up ...
const MOST_S := 1.6           # ... and the shaders one to be ready. A level that has not made it by then won't ...
const PATIENCE_S := 4.0       # ... unless it is still getting faster: until then
const FEWEST := 10            # frames that count for a verdict
## What a fixed piece of a soldier's thinking (_think) takes on a processor that has just enough for a hundred and fifty of them.
const THINK_MS := 0.55


## Whether the picture is still to be tested at this place ("menu" or the id of a stage).
static func due(place: String) -> bool:
	if not Settings.quality_auto or DisplayServer.get_name() == "headless" or Engine.get_write_movie_path() != "":
		return false
	if place != "menu" and Settings.quality < 1:
		return false              # nothing is lighter than Low
	return String(Settings.tested.get(place, "")) != device(place)


## The device. For a stage also how large the picture is, in steps of about one and a half times as many pixels (as the menu
## opens, the window has not got its size yet).
static func device(place: String) -> String:
	var name := "%s, %s" % [RenderingServer.get_video_adapter_name(), RenderingServer.get_current_rendering_method()]
	if place == "menu":
		return name
	var size := (Engine.get_main_loop() as SceneTree).root.size
	return "%s, size %d" % [name, roundi(log(maxf(size.x * size.y, 1.0)) / log(1.6))]


## The best level this kind of device is tried with. (High has fog in the light beams and light that bounces off walls: not for phones.)
static func best() -> int:
	return 1 if OS.has_feature("mobile") or OS.has_feature("web") else 2


## Tests the picture as it stands, from this level down, sets the first one that is fast enough (Low is the last resort) and
## writes it down. Returns the level.
static func run(place: String, from: int) -> int:
	var tree := Engine.get_main_loop() as SceneTree
	var vp := tree.root.get_viewport_rid()
	var sync := DisplayServer.window_get_vsync_mode()
	var most := Engine.max_fps
	# as fast as it can: a graphics card that waits for the screen saves power, and is slow for that
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	RenderingServer.viewport_set_measure_render_time(vp, true)
	var found := 0
	var q := from
	while q > 0:
		_show(q)
		var need: float = await _need(tree, vp)
		print("PictureTest: %s, %s: needs %.0f %% of its time" % [place, Settings.QUALITY_NAMES[q], need * 100.0])
		if need <= 1.0:
			found = q
			break
		if need > HOPELESS:
			break
		q -= 1
	RenderingServer.viewport_set_measure_render_time(vp, false)
	DisplayServer.window_set_vsync_mode(sync)
	Engine.max_fps = most
	_show(found)
	if place == "menu":
		Settings.tested = {}               # every stage has to prove the new level once more
	elif Settings.tested.has(place):
		Settings.tested.erase("menu")      # the picture has changed its size: at the next start it may turn out that more is possible
	Settings.tested[place] = device(place)
	Settings.save_picture()
	print("PictureTest: %s on %s" % [Settings.QUALITY_NAMES[found], device(place)])
	return found


## (Only the picture: Settings.apply would also put a maximised window back to its size.)
static func _show(q: int) -> void:
	Settings.quality = q
	Settings.apply_graphics()
	Settings.changed.emit()


## How much of the time there is for a frame the device needs, for the picture as it is drawn now (1.0: all of it).
static func _need(tree: SceneTree, vp: RID) -> float:
	var t0 := Time.get_ticks_usec()
	var last := t0
	var seen: Array[float] = []
	var least := INF
	var before := INF         # how it was a third of a second ago ...
	var before_at := 0.0
	var n := 0
	while true:
		await RenderingServer.frame_post_draw
		if not is_instance_valid(tree):
			return INF
		var now := Time.get_ticks_usec()
		var frame := (now - last) / 1000.0
		var secs := (now - t0) / 1000000.0
		last = now
		n += 1
		if n < 3 or n < 6 and secs < 0.3:      # (the card's clock is read two frames later)
			continue
		var gpu := RenderingServer.viewport_get_measured_render_time_gpu(vp)
		var cpu := RenderingServer.viewport_get_measured_render_time_cpu(vp) + RenderingServer.get_frame_setup_time_cpu()
		seen.append(maxf((gpu if gpu > 0.01 else frame) / gpu_ms, cpu / cpu_ms))   # some drivers have no clock for the card: the whole frame, then
		if seen.size() >= FEWEST:
			var now_needs := _middle(seen.slice(-FEWEST))
			least = minf(least, now_needs)
			if secs >= LEAST_S and (now_needs <= 1.0 or now_needs > HOPELESS):
				return now_needs
			if secs - before_at >= 0.35:
				if secs >= MOST_S and (now_needs > before * 0.94 or secs >= PATIENCE_S):
					return least
				before = now_needs
				before_at = secs
		elif secs >= MOST_S and seen.size() >= 2:
			return _middle(seen)           # a few frames in all this time: enough said
	return INF


static func _middle(a: Array) -> float:
	var s := a.duplicate()
	s.sort()
	return s[s.size() / 2]


## Whether the processor is too slow for the crowd detail a PC starts with (Settings.crowd_detail). Not while anything is drawn:
## shaders that are being prepared keep every core busy.
static func slow_processor() -> bool:
	var took := INF
	for k in 6:
		var t := Time.get_ticks_usec()
		_think()
		took = minf(took, (Time.get_ticks_usec() - t) / 1000.0)
	print("PictureTest: a piece of thinking takes %.2f ms" % took)
	return took > THINK_MS


## What soldiers do all the time: look who stands near them, and keep apart.
static func _think() -> Vector3:
	var at := {}
	var push := Vector3.ZERO
	for i in 700:
		var p := Vector3(float(i % 41) * 1.3, 0.0, float(i % 29) * 1.7)
		var k := (floori(p.x / 3.0) + 32768) * 65536 + floori(p.z / 3.0) + 32768
		if not at.has(k):
			at[k] = []
		for o: Vector3 in at[k]:
			var d := p - o
			if d.length_squared() < 4.0:
				push += d.normalized() * 0.5
		at[k].append(p)
	return push


# --- in the main menu ------------------------------------------------------------------------------------------------

## The dark card over the menu while it is tested.
static func card(parent: Node) -> CanvasLayer:
	var layer := CanvasLayer.new()
	layer.layer = 100
	var dark := ColorRect.new()
	dark.color = UiKit.INK
	dark.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(dark)
	var middle := CenterContainer.new()
	middle.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dark.add_child(middle)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	middle.add_child(box)
	var head := PaperPanel.create(PaperPanel.Look.RED, Vector4(30, 0, 44, 6), 23)
	head.slant = 18.0
	head.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	head.add_child(UiKit.label("GETTING TO KNOW THIS DEVICE", UiKit.L, UiKit.CREAM, 0, UiKit.display_font()))
	box.add_child(head)
	var about := UiKit.label("The game picks the picture quality that runs smoothly here. It takes a few seconds, and only this once.",
			UiKit.S + 3, UiKit.CREAM_DIM, 0)
	about.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(about)
	parent.add_child(layer)
	return layer


## One small line at the bottom of the screen that says what has been picked, for a few seconds.
static func tell(parent: Node, q: int) -> void:
	var l := UiKit.label("Picture quality: %s. You can change it in the settings." % Settings.QUALITY_NAMES[q], UiKit.S + 3, UiKit.CREAM_DIM, 0)
	l.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_MINSIZE, 36)
	l.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	l.grow_vertical = Control.GROW_DIRECTION_BEGIN
	l.modulate.a = 0.0
	parent.add_child(l)
	var t := l.create_tween()
	t.tween_property(l, "modulate:a", 1.0, 0.6)
	t.tween_interval(6.0)
	t.tween_property(l, "modulate:a", 0.0, 1.0)
	t.tween_callback(l.queue_free)
