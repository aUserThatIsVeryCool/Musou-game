extends Node
# Loads a stage once, then runs small scripts dropped into a folder and photographs views (studio.sh drives it).
#   <live_dir> <stage> [rain] [day=..] [hero]
# A command is <live_dir>/<n>.gd (n = 1, 2, ...): `extends RefCounted`, `func run(t, b)` (t = this tool, b = battle).
# It may set t.views (arrays [px, pz, tx, tz]) and t.prefix. After it: photos, <n>.done.
var battle: Node
var cam: Camera3D
var views: Array = []
var prefix := ""
var full := 1.0
var hidden := true
var a: PackedStringArray
var keep := {}          # for the commands: things to hold on to between them

func _ready() -> void:
	a = OS.get_cmdline_user_args()
	Settings.weather = 1 if "rain" in a else 0
	var day := -1.0
	for x in a:
		if x.begins_with("day="):
			day = float(x.substr(4))
	Game.skip_cutscenes = true
	Game.character = "mara"
	Campaign.current = maxi(0, Campaign.index_of(a[1]))
	Campaign.training = a[1] == "training"
	battle = load(String(Campaign.stage().scene)).instantiate()
	get_tree().root.add_child.call_deferred(battle)
	var root := get_tree().root
	for i in 3:
		await get_tree().process_frame
	full = root.scaling_3d_scale
	root.scaling_3d_scale = 0.1
	for i in 30:
		await get_tree().process_frame
	for c in battle.find_children("*", "CanvasLayer", true, false):
		(c as CanvasLayer).visible = false
	if not "units" in a:
		for u in Game.units.duplicate():
			if is_instance_valid(u) and not ("hero" in a and u == Game.player):
				(u as Node3D).visible = false
				(u as Node).process_mode = Node.PROCESS_MODE_DISABLED
		for u in battle.units_root.get_children():
			if u != Game.player:
				u.process_mode = Node.PROCESS_MODE_DISABLED
				if u is Node3D:
					u.visible = false
	if day >= 0.0 and battle.day:
		battle.day.set_now(day)
	for i in 4:
		await get_tree().process_frame
	cam = Camera3D.new()
	cam.process_mode = Node.PROCESS_MODE_ALWAYS
	cam.far = 400.0
	cam.fov = CameraRig.BASE_FOV
	root.add_child(cam)
	get_tree().paused = true
	print("LIVE ready ", Time.get_ticks_msec() / 1000)
	var n := 1
	var idle := 0
	while true:
		var f := "%s/%d.gd" % [a[0], n]
		if FileAccess.file_exists(f):
			idle = 0
			await get_tree().create_timer(0.2).timeout
			RenderingServer.render_loop_enabled = true
			await _run(f, n)
			n += 1
		else:
			RenderingServer.render_loop_enabled = false
			OS.delay_msec(300)
			await get_tree().process_frame
			idle += 1
			if idle > 4000 or FileAccess.file_exists(a[0] + "/quit"):
				break
	print("LIVE quit")
	Loader.leave()


func _run(f: String, n: int) -> void:
	var t0 := Time.get_ticks_msec()
	views = []
	prefix = "%s/%d" % [a[0], n]
	var s := GDScript.new()
	s.source_code = FileAccess.get_file_as_string(f)
	var err := s.reload()
	if err == OK:
		var o = s.new()
		await o.run(self, battle)
		for v in views:
			await shoot(v)
	else:
		print("LIVE compile error ", err)
	var d := FileAccess.open("%s/%d.done" % [a[0], n], FileAccess.WRITE)
	d.store_string("%d ms err=%d" % [Time.get_ticks_msec() - t0, err])
	d.close()


func place(q: Array) -> void:
	var p := Vector3(q[0], 0, q[1])
	var d := (Vector3(q[2], 0, q[3]) - p).normalized()
	if Game.player and "hero" in a:
		Game.player.global_position = p
		Game.player.rotation.y = atan2(d.x, d.z)
	cam.current = true
	cam.position = p + Vector3(0, CameraRig.BASE_HEIGHT - sin(CameraRig.BASE_PITCH) * CameraRig.BASE_DIST, 0) - d * cos(CameraRig.BASE_PITCH) * CameraRig.BASE_DIST
	cam.look_at(p + Vector3(0, CameraRig.BASE_HEIGHT, 0))
	if q.size() > 4:   # free camera: [px, pz, tx, tz, py, ty]
		cam.position = Vector3(q[0], q[4], q[1])
		cam.look_at(Vector3(q[2], q[5], q[3]))


func shoot(v: Array) -> void:
	place(v)
	var root := get_tree().root
	for i in 2:
		await get_tree().process_frame
	root.scaling_3d_scale = full
	for i in 5:
		await RenderingServer.frame_post_draw
	var nm := "c%d_%d" % [int(v[0]), int(v[1])]
	get_viewport().get_texture().get_image().save_png("%s_%s.png" % [prefix, nm])
	print("LIVE shot ", prefix, " ", nm, " prims=", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
			" draws=", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
	root.scaling_3d_scale = 0.1
