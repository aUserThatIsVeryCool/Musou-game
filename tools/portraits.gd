extends Node
## Dev tool: renders the dialogue portraits (head close-ups with a transparent background)
## from the game's own character models into res://assets/portraits/.
## xvfb-run godot --path . --rendering-method gl_compatibility res://tools/portraits.tscn [-- id1 id2 ...]
## (with ids after "--" only those portraits are rendered)

const LIST := [
	# portrait id, model, yaw (degrees), extra zoom
	["mara", "hero", 24.0, 1.0],
	["tomas", "tomas", 24.0, 1.0],
	["ilya", "rebel_a", 22.0, 1.0],
	["dana", "rebel_b", 26.0, 1.0],
	["vorn", "general", 18.0, 0.74, true],
	["officer", "officer", 22.0, 0.9],
	["prisoner", "prisoner_a", 26.0, 1.0],
	["rebel", "rebel_a", -26.0, 1.0],
	["citizen", "civilian_a", 24.0, 1.0],
	["vesna", "vesna", 24.0, 1.0],
	["ivo", "ivo", 24.0, 1.0],
	["brask", "brask", 20.0, 0.9],
	["marr", "warden", 22.0, 0.84],
	["kreutz", "kreutz", 20.0, 0.84],
	["worker", "worker_a", 24.0, 1.0],
]


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://assets/portraits"))
	var only := OS.get_cmdline_user_args()
	for e in LIST:
		if only.is_empty() or only.has(e[0]):
			await _render(e[0], e[1], e[2], e[3], e.size() > 4)
	print("portraits done")
	get_tree().quit()


func _render(id: String, model: String, yaw: float, zoom: float, hide_weapon := false) -> void:
	var vp := SubViewport.new()
	vp.size = Vector2i(256, 256)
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
	env.environment.ambient_light_energy = 0.7
	env.environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	vp.add_child(env)
	var key := DirectionalLight3D.new()
	key.light_color = Color(1.0, 0.85, 0.72)
	key.light_energy = 1.3
	key.rotation_degrees = Vector3(-25, -38, 0)
	vp.add_child(key)
	var rim := DirectionalLight3D.new()
	rim.light_color = Color(1.0, 0.45, 0.3)
	rim.light_energy = 1.1
	rim.rotation_degrees = Vector3(-10, 150, 0)
	vp.add_child(rim)
	var inst: Node3D = (load("res://assets/models/%s.glb" % model) as PackedScene).instantiate()
	CharShading.apply(inst)
	vp.add_child(inst)
	inst.rotation_degrees.y = yaw
	var ap := inst.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.has_animation("idle"):
		ap.play("idle")
		ap.seek(0.2, true)
		ap.pause()
	await get_tree().process_frame
	var head := Vector3(0, 1.62, 0)
	var sk := inst.find_child("Skeleton3D", true, false) as Skeleton3D
	if sk and hide_weapon:   # e.g. Vorn holds his hammer right across his face
		for i in sk.get_bone_count():
			if sk.get_bone_name(i).begins_with("weapon"):
				sk.set_bone_pose_scale(i, Vector3.ONE * 0.001)
		await get_tree().process_frame
	if sk:
		var b := sk.find_bone("head")
		if b >= 0:
			head = sk.global_transform * sk.get_bone_global_pose(b).origin + Vector3(0, 0.1, 0)
	var cam := Camera3D.new()
	cam.fov = 26.0 / zoom
	vp.add_child(cam)
	# the mesh's own height is the reliable measure (some models carry an extra scale)
	var top := 0.0
	for m in inst.find_children("*", "MeshInstance3D", true, false):
		var bb: AABB = (m as MeshInstance3D).global_transform * (m as MeshInstance3D).get_aabb()
		top = maxf(top, bb.end.y)
	if top > head.y * 1.35:
		head = Vector3(head.x * top / head.y, top * 0.9, head.z * top / head.y)
	var sc := head.y / 1.72
	var dist := 1.5 * sc
	print(id, " head ", head)
	cam.position = head + Vector3(0, 0.0, dist)
	cam.look_at(head - Vector3(0, 0.13 * sc, 0))
	cam.current = true
	for i in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var img := vp.get_texture().get_image()
	img.save_png(ProjectSettings.globalize_path("res://assets/portraits/%s.png" % id))
	print("saved ", id)
	vp.queue_free()
	await get_tree().process_frame
