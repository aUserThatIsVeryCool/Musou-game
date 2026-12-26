extends Node
## Dev tool: renders the portraits (head and shoulders, transparent background) from the game's own character
## models into res://assets/portraits/: <id>.png, and <id>_face.png, a strip of small close-ups in which the same
## face rests, blinks, talks and has its mouth wide open (scripts/ui/dialogue_box.gd plays it).
## xvfb-run godot --path . --rendering-method forward_plus --rendering-driver vulkan res://tools/portraits.tscn [-- id1 id2 ...]
## (with ids after "--" only those portraits are rendered)

const LIST := [
	# portrait id, model, the way the body faces and the way the head looks (degrees off the camera),
	# and as needed: "wide" (how much more than head and shoulders), "hat" (room for it above the head, metres),
	# "look" (its expression), "hide" (its weapon and shield)
	["mara", "hero", 34.0, 14.0, {}],
	["tomas", "tomas", 30.0, 14.0, {"wide": 1.06, "hide": true}],
	["ilya", "rebel_a", 30.0, 16.0, {"hat": 0.02}],
	["dana", "rebel_b", 32.0, 14.0, {"hat": 0.02, "look": {"smile": 0.35}}],
	["vorn", "general", 26.0, 12.0, {"wide": 1.12, "hat": 0.065, "hide": true}],
	["officer", "officer", 30.0, 14.0, {"wide": 1.10, "hat": 0.07, "hide": true}],
	["prisoner", "prisoner_a", 30.0, 12.0, {}],
	["rebel", "rebel_a", -30.0, -14.0, {"hat": 0.02}],
	["citizen", "civilian_a", 28.0, 14.0, {"hat": 0.02}],
	["vesna", "vesna", 32.0, 14.0, {}],
	["ivo", "ivo", 32.0, 16.0, {}],
	["august", "august", 30.0, 14.0, {"wide": 1.17, "hat": 0.095, "hide": true}],
	["halina", "halina", 32.0, 14.0, {"wide": 1.04, "hide": true}],
	["nobody", "nobody", 30.0, 14.0, {"wide": 1.06, "hat": 0.03, "hide": true}],
	["radek", "radek", 30.0, 14.0, {"wide": 1.10, "hat": 0.05, "hide": true}],
	["runa", "runa", 32.0, 14.0, {"wide": 1.13, "hat": 0.06, "hide": true}],
	["brask", "brask", 26.0, 12.0, {"wide": 1.12, "hat": 0.05}],
	["marr", "warden", 30.0, 14.0, {"wide": 1.10, "hat": 0.07}],
	["kreutz", "kreutz", 34.0, 16.0, {"wide": 1.10, "hat": 0.07}],
	["skarn", "commodore", 0.0, -9.0, {"wide": 1.16, "hat": 0.07}],
	["strahl", "strahl", 28.0, 13.0, {"wide": 1.12, "hat": 0.045, "hide": true}],
	["worker", "worker_a", 30.0, 14.0, {"hat": 0.02}],
	["bram", "worker_b", 30.0, 14.0, {"hat": 0.02}],
	["enna", "civilian_b", -31.0, -14.0, {"hat": 0.03, "look": {"smile": 0.2}}],
]
const SIZE := 384
const FRAME := 192
const CLOSE := 0.60     # how much of the portrait a frame of the strip shows
const SHARP := 2        # drawn this many times larger, then scaled down
const FRAMES := [{}, {"blink": 1.0}, {"talk": 0.85}, {"talk": 0.6, "oh": 0.75}]   # the strip


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://assets/portraits"))
	CharShading.set_fill(Color(0.17, 0.16, 0.17), 0.05)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_ULTRA)
	RenderingServer.directional_shadow_atlas_set_size(8192, true)
	var only := OS.get_cmdline_user_args()
	for e in LIST:
		if only.is_empty() or only.has(e[0]):
			await _render(e[0], e[1], e[2], e[3], e[4])
	print("portraits done")
	Loader.leave()


func _render(id: String, model: String, body: float, turn: float, opt: Dictionary) -> void:
	var vp := SubViewport.new()
	vp.size = Vector2i(SIZE, SIZE) * SHARP
	vp.transparent_bg = true
	vp.own_world_3d = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_CLEAR_COLOR
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.55, 0.5, 0.52)
	env.environment.ambient_light_energy = 0.55
	env.environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	vp.add_child(env)
	# a low key light from the left (so that the peak of a cap leaves the eyes free) and light from behind; the
	# key is five lights side by side, which gives a wide lamp's soft shadows without their grain
	for o in [Vector3(0, 0, 0), Vector3(5, 0, 0), Vector3(-5, 0, 0), Vector3(0, 6, 0), Vector3(0, -6, 0)]:
		_light(vp, Vector3(-13, -42, 0) + o, Color(1.0, 0.87, 0.75), 1.75 / 5.0, true)
	_light(vp, Vector3(-12, 148, 0), Color(1.0, 0.50, 0.34), 1.5)
	_light(vp, Vector3(-20, -150, 0), Color(0.75, 0.82, 1.0), 0.7)
	var inst: Node3D = (load("res://assets/models/%s.glb" % model) as PackedScene).instantiate()
	CharShading.apply(inst)
	vp.add_child(inst)
	inst.rotation_degrees.y = body
	var ap := inst.find_child("AnimationPlayer", true, false) as AnimationPlayer
	ap.play("idle")
	ap.seek(0.2, true)
	ap.pause()
	await get_tree().process_frame
	var sk := inst.find_child("Skeleton3D", true, false) as Skeleton3D
	if opt.get("hide", false):   # held across the face, or cut off by the edge
		for i in sk.get_bone_count():
			if sk.get_bone_name(i).begins_with("weapon") or sk.get_bone_name(i).begins_with("shield"):
				sk.set_bone_pose_scale(i, Vector3.ONE * 0.001)
	_face_to(sk, "neck", turn, 0.5)
	_face_to(sk, "head", turn, 1.0)
	await get_tree().process_frame
	var b := sk.find_bone("head")
	var at := sk.global_transform * sk.get_bone_global_pose(b)
	var tall := at.origin.y / 1.62      # of someone as tall as Mara
	var eyes := at * Vector3(0, 0.085, 0.06)
	var cam := Camera3D.new()
	cam.fov = 18.0
	vp.add_child(cam)
	var high: float = 0.53 * tall * float(opt.get("wide", 1.0))
	cam.position = eyes + Vector3(0, (float(opt.get("hat", 0.0)) - 0.035) * tall, high * 0.5 / tan(deg_to_rad(9.0)))
	cam.current = true
	var dir := ProjectSettings.globalize_path("res://assets/portraits/%s" % id)
	var side := int(SIZE * SHARP * CLOSE)
	var mid := cam.unproject_position(eyes) + Vector2(0, side * 0.09)
	var part := Rect2i(Vector2i(mid) - Vector2i(side, side) / 2, Vector2i(side, side))
	var strip := Image.create(FRAME * FRAMES.size(), FRAME, false, Image.FORMAT_RGBA8)
	for i in FRAMES.size():
		var look: Dictionary = (opt.get("look", {}) as Dictionary).duplicate()
		look.merge(FRAMES[i], true)
		var img := await _shoot(vp, inst, look)
		var small := img.get_region(part)
		small.resize(FRAME, FRAME, Image.INTERPOLATE_LANCZOS)
		strip.blit_rect(small, Rect2i(0, 0, FRAME, FRAME), Vector2i(FRAME * i, 0))
		if i == 0:
			img.resize(SIZE, SIZE, Image.INTERPOLATE_LANCZOS)
			img.save_png(dir + ".png")
	strip.save_png(dir + "_face.png")
	print("saved ", id)
	vp.queue_free()
	await get_tree().process_frame


func _light(vp: Node, rot: Vector3, col: Color, energy: float, shadow := false) -> void:
	var l := DirectionalLight3D.new()
	l.rotation_degrees = rot
	l.light_color = col
	l.light_energy = energy
	l.shadow_enabled = shadow
	l.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	l.directional_shadow_max_distance = 3.0
	l.shadow_blur = 2.0
	vp.add_child(l)


## Turns a bone so that the face looks `turn` degrees past the camera, level (amount: 0..1 of the way).
func _face_to(sk: Skeleton3D, bone: String, turn: float, amount: float) -> void:
	var i := sk.find_bone(bone)
	var pose := sk.get_bone_global_pose(i)
	var to := sk.global_basis.orthonormalized().inverse() * Vector3(sin(deg_to_rad(turn)), -0.02, cos(deg_to_rad(turn)))
	var q := Quaternion(pose.basis.orthonormalized().z, to.normalized())
	pose.basis = Basis(Quaternion.IDENTITY.slerp(q, amount)) * pose.basis
	sk.set_bone_global_pose(i, pose)


## A picture of the head with this expression {blend shape: strength}.
func _shoot(vp: SubViewport, inst: Node3D, look: Dictionary) -> Image:
	for n in inst.find_children("*", "MeshInstance3D", true, false):
		var m := n as MeshInstance3D
		for i in m.get_blend_shape_count():
			m.set_blend_shape_value(i, look.get(String((m.mesh as ArrayMesh).get_blend_shape_name(i)), 0.0))
	for i in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var img := vp.get_texture().get_image()
	img.convert(Image.FORMAT_RGBA8)
	return img
