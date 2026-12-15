extends Node3D
## Dev tool: renders a contact sheet of a model's animations.
## godot --path . res://tools/preview.tscn -- <model> <out.png> <anim1,anim2,...> [frames]

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var model_path: String = args[0]
	var out: String = args[1]
	var anims: PackedStringArray = args[2].split(",")
	var frames: int = int(args[3]) if args.size() > 3 else 6
	var times: PackedFloat32Array = []
	if args.size() > 4:
		for t in args[4].split(","):
			times.append(float(t))
		frames = times.size()
	var packed: PackedScene = load(model_path)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.42, 0.45, 0.5)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.6, 0.6, 0.65)
	env.environment.ambient_light_energy = 0.8
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, -30, 0)
	add_child(sun)
	var row := 0
	for an in anims:
		for view in 2:
			for f in frames:
				var inst: Node3D = packed.instantiate()
				CharShading.apply(inst)
				add_child(inst)
				inst.position = Vector3(f * 1.6, -row * 2.3, 0)
				inst.rotation_degrees.y = 35.0 if view == 0 else 90.0
				var ap: AnimationPlayer = inst.find_child("AnimationPlayer", true, false)
				if ap and ap.has_animation(an):
					var length := ap.get_animation(an).length
					ap.play(an)
					ap.seek(times[f] if times.size() > 0 else length * f / max(1, frames - 1), true)
					ap.pause()
				if f == 0 and view == 0:
					var l := Label3D.new()
					l.text = an
					l.font_size = 64
					l.position = Vector3(-1.4, -row * 2.3 + 1.0, 0)
					add_child(l)
			row += 1
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	var w := frames * 1.6 + 1.6
	var h := row * 2.3
	cam.size = max(h, w * 9.0 / 16.0) * 1.02
	cam.position = Vector3((frames - 1) * 0.8 - 0.4, -h / 2.0 + 2.1, 10)
	add_child(cam)
	cam.current = true
	for i in 4:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out)
	print("saved ", out)
	get_tree().quit()
