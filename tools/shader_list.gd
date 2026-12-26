extends Node
## Writes down every shader that the game makes in code (assets/shaders/list.tscn), for Godot's Shader Baker. While the game is
## exported, the baker translates the shaders of all materials it finds in the project's files. Most of ours only come into being while
## the game runs, so without the list the first start on every device has to translate them, and that takes a while.
## tools/shader_list.sh plays all stages with this scene and makes the list anew; do that after a shader has changed. Whatever is
## missing in the list is simply translated at the first start.
##
##   shader_list.tscn -- <folder> <arguments of the autotest>    plays a stage, writes what it has seen into <folder>/shaders.tscn
##   shader_list.tscn -- <folder> menu                           looks through the main menu
##   shader_list.tscn -- merge <list> <folder> ...               puts the folders' lists into one

const QUALITIES := [[20.0, 1], [32.0, 0], [44.0, 2]]     # when (seconds) the picture quality changes, and to which: some shaders depend on it

var _found := {}              # key -> Material with this shader and nothing else
var _seen := {}               # instance ids of the materials looked at
var _out := ""
var _written := 0
var _t := 0.0
var _look_t := 0.0
var _step := 0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	var args := OS.get_cmdline_user_args()
	if args[0] == "merge":
		for d in args.slice(2):
			_read(d.path_join("shaders.tscn"))
		DirAccess.make_dir_recursive_absolute(args[1].get_base_dir())
		_write(args[1])
		print("%d shaders in %s" % [_found.size(), args[1]])
		get_tree().quit()
		return
	DirAccess.make_dir_recursive_absolute(args[0])
	_out = args[0].path_join("shaders.tscn")
	Settings.quality_auto = false
	Settings.quality = 2
	get_tree().node_added.connect(func(n: Node): _look.call_deferred(n.get_instance_id()))
	_unseen()
	if args[1] == "menu":
		_menu()
	else:
		add_child((load("res://tools/autotest.gd") as GDScript).new())


## What is not drawn at all when the game runs without pictures: the far-off crowd and the fog.
func _unseen() -> void:
	var q := Settings.quality
	for low in [0, 2]:
		Settings.quality = low
		for kind in [[false, false], [true, false], [true, true]]:
			_note(_plain(Crowd._shader_for(kind[0], kind[1]).code))
	Settings.quality = q
	for n in ["mist", "smoke"]:
		_note(_plain(Atmosphere._shader(n).code))


func _menu() -> void:
	var m: Node = (load("res://scenes/main_menu.tscn") as PackedScene).instantiate()
	get_tree().root.add_child.call_deferred(m)
	await get_tree().create_timer(4.0).timeout
	for page in ["_show_stages", "_show_select", "_show_how_to_play", "_open_settings", "_open_photos"]:
		m.call(page)
		await get_tree().create_timer(2.0).timeout
	for q in [1, 0]:
		Settings.quality = q
		Settings.apply_graphics()
		await get_tree().create_timer(1.0).timeout
		_look_at_all()
	_write(_out)
	get_tree().quit()


func _process(delta: float) -> void:
	if _out == "":
		return
	var real := delta / maxf(Engine.time_scale, 0.05)
	_look_t -= real
	if Game.in_battle:
		_t += real
		if _step < QUALITIES.size() and _t > float(QUALITIES[_step][0]):
			Settings.quality = QUALITIES[_step][1]
			Settings.apply_graphics()
			_step += 1
	if _look_t <= 0.0:
		_look_t = 3.0
		_look_at_all()
		if _found.size() != _written:
			_write(_out)


func _look_at_all() -> void:
	for n in get_tree().root.find_children("*", "", true, false):
		_look(n.get_instance_id())


func _look(id: int) -> void:
	var n := instance_from_id(id) as Node
	if n == null:
		return
	if n is GeometryInstance3D:
		_take(n.material_override)
		_take(n.material_overlay)
	if n is MeshInstance3D:
		_take_mesh(n.mesh)
		for i in n.get_surface_override_material_count():
			_take(n.get_surface_override_material(i))
	elif n is MultiMeshInstance3D and n.multimesh != null:
		_take_mesh(n.multimesh.mesh)
	elif n is GPUParticles3D:
		_take(n.process_material)
		for i in n.draw_passes:
			_take_mesh(n.get_draw_pass_mesh(i))
	elif n is CPUParticles3D:
		_take_mesh(n.mesh)
	elif n is FogVolume or n is CanvasItem:
		_take(n.material)
	elif n is WorldEnvironment and n.environment != null and n.environment.sky != null:
		_take(n.environment.sky.sky_material)


func _take_mesh(m: Mesh) -> void:
	if m != null:
		for s in m.get_surface_count():
			_take(m.surface_get_material(s))


func _take(m: Material) -> void:
	if m == null or _seen.has(m.get_instance_id()):
		return
	_seen[m.get_instance_id()] = true
	_note(m)
	if not (m is ProceduralSkyMaterial or m is PanoramaSkyMaterial or m is PhysicalSkyMaterial or m is FogMaterial):
		_take(m.next_pass)


func _note(m: Material) -> void:
	var k := _key(m)
	if k == "" or _found.has(k):
		return
	_found[k] = _bare(m)
	if m is ShaderMaterial and "def LITE" in m.shader.code and not "#define LITE" in m.shader.code:      # the simple version for Low
		_note(_plain((m.shader.code as String).replace("shader_type spatial;", "shader_type spatial;\n#define LITE")))


## Two materials with the same key have the same shader. Godot writes the shader of its own materials from their switches; with
## particles it also counts which pictures and curves they have.
static func _key(m: Material) -> String:
	if m is ShaderMaterial:
		return "" if m.shader == null or m.shader.code == "" else "s" + (m.shader.code as String).md5_text()
	var parts := PackedStringArray([m.get_class()])
	for p in m.get_property_list():
		if p.usage & PROPERTY_USAGE_STORAGE == 0 or p.name in ["render_priority", "next_pass"]:
			continue
		if p.type == TYPE_BOOL or p.type == TYPE_INT:
			parts.append("%s=%s" % [p.name, m.get(p.name)])
		elif p.type == TYPE_OBJECT and m is ParticleProcessMaterial and m.get(p.name) != null:
			parts.append(p.name)
	return "m" + "|".join(parts).md5_text()


static func _plain(code: String) -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = code
	var out := ShaderMaterial.new()
	out.shader = sh
	return out


## The material without its pictures.
static func _bare(m: Material) -> Material:
	if m is ShaderMaterial:
		return _plain(m.shader.code)
	var out := m.duplicate() as Material
	out.set_script(null)
	out.next_pass = null
	for k in out.get_meta_list():
		out.remove_meta(k)
	for p in out.get_property_list():
		if p.type == TYPE_OBJECT and p.name != "next_pass" and out.get(p.name) is Texture:
			out.set(p.name, PlaceholderTexture2D.new() if m is ParticleProcessMaterial else null)
	return out


func _read(path: String) -> void:
	if not ResourceLoader.exists(path) and not FileAccess.file_exists(path):
		return
	var box: ResourcePreloader = (load(path) as PackedScene).instantiate()
	for k in box.get_resource_list():
		_note(box.get_resource(k))
	box.free()


func _write(path: String) -> void:
	var box := ResourcePreloader.new()
	box.name = "Shaders"
	var keys := _found.keys()
	keys.sort()
	for k: String in keys:
		var m: Material = _found[k]
		m.resource_path = ""
		m.resource_scene_unique_id = k.left(13)          # (the same names every time, so that the file only changes where a shader has)
		if m is ShaderMaterial:
			m.shader.resource_path = ""
			m.shader.resource_scene_unique_id = "c" + k.left(13)
		box.add_resource(k, m)
	var ps := PackedScene.new()
	ps.pack(box)
	var err := ResourceSaver.save(ps, path)
	if err != OK:
		push_error("%s could not be written (%d)" % [path, err])
	_written = _found.size()
	box.free()
