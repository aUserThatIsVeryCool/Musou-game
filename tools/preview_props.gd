extends Node3D
## Dev tool: renders a lineup of static props.
## godot --path . res://tools/preview_props.tscn -- <out.png> <model1,model2,...> [spacing] [yaw] [detail]
## "detail" applies the in-game surface detail (Level.surface_detail).

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var out: String = args[0]
	var models: PackedStringArray = args[1].split(",")
	var spacing: float = float(args[2]) if args.size() > 2 else 12.0
	var yaw: float = float(args[3]) if args.size() > 3 else 0.0
	var detail: Level = Level.new() if "detail" in args else null
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.45, 0.5, 0.58)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.6, 0.6, 0.65)
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-45, -40, 0)
	sun.shadow_enabled = true
	add_child(sun)
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(400, 400)
	ground.mesh = pm
	add_child(ground)
	var x := 0.0
	for m in models:
		var inst: Node3D = load("res://assets/models/%s.glb" % m).instantiate()
		add_child(inst)
		if detail:
			detail.surface_detail(inst)
		inst.position = Vector3(x, 0, 0)
		inst.rotation_degrees.y = yaw
		var ap: AnimationPlayer = inst.find_child("AnimationPlayer", true, false)
		if ap and ap.get_animation_list().size() > 0:
			ap.play(ap.get_animation_list()[0])
		x += spacing
	var cam := Camera3D.new()
	cam.fov = 50
	add_child(cam)
	cam.position = Vector3(x / 2.0 - spacing / 2.0, spacing * 0.9, x * 0.55 + spacing)
	cam.look_at(Vector3(x / 2.0 - spacing / 2.0, 3, 0))
	cam.current = true
	for i in 6:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out)
	print("saved ", out)
	if detail:
		detail.free()
	get_tree().quit()
