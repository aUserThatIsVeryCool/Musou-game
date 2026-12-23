extends RefCounted
# temp (never commit): puts concept figures and soldiers on a loaded map and photographs them.
static var DIR := OS.get_environment("CONCEPTS_OUT") + "/"   # the built figures (studio.sh sets it)
const SOFT := "res://assets/textures/particle_soft.png"
var t: Node            # the live tool
var b: Node            # the battle
var root: Node3D       # everything put on the map goes under it
var _glb := {}

func start(tool: Node, battle: Node) -> void:
	t = tool
	b = battle
	CharShading._setup()
	CharShading._classes = ImageTexture.create_from_image(Image.load_from_file(DIR + "classes.png"))
	for m in CharShading._mats:
		if is_instance_valid(m):
			m.set_shader_parameter("classes", CharShading._classes)
	# drawn with 4x edge smoothing a shade value can slip below 0 between the corners of tiny triangles
	for k in CharShading._shaders:
		var s: Shader = CharShading._shaders[k]
		if s:
			s.code = s.code.replace("	float occ = COLOR.r;", "	float occ = clamp(COLOR.r, 0.0, 1.0);")
	new_set()

func new_set() -> void:
	if is_instance_valid(root):
		root.free()
	root = Node3D.new()
	root.process_mode = Node.PROCESS_MODE_ALWAYS
	t.get_tree().root.add_child(root)
	Fx.clear()                                # nothing left over from the scene before
	var g = Gore._mgr()
	if g:
		g._clear()

func fig(name: String, pos: Vector3, yaw: float, anim := "pose", at := 0.0, blood := Vector4.ZERO, tilt := Vector3.ZERO, scale := 1.0) -> Node3D:
	var n: Node3D
	if FileAccess.file_exists(DIR + "glb/" + name + ".glb"):
		if not _glb.has(name):
			var doc := GLTFDocument.new()
			var st := GLTFState.new()
			doc.append_from_file(DIR + "glb/" + name + ".glb", st)
			var ps := PackedScene.new()
			var s := doc.generate_scene(st)
			ps.pack(s)
			_glb[name] = ps
			s.free()
		n = (_glb[name] as PackedScene).instantiate()
	else:
		n = (load("res://assets/models/%s.glb" % name) as PackedScene).instantiate()
	CharShading.apply(n)
	root.add_child(n)
	n.global_position = pos
	n.rotation_degrees = Vector3(tilt.x, yaw, tilt.z)
	n.scale = Vector3.ONE * scale
	var ap := n.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if ap and ap.has_animation(anim):
		ap.play(anim)
		ap.seek(ap.get_animation(anim).length * at, true)
		ap.pause()
	elif ap:
		print("LIVE no animation ", anim, " in ", name, " ", ap.get_animation_list())
	if blood != Vector4.ZERO:
		CharShading.set_blood(n.find_children("*", "MeshInstance3D", true, false), blood)
	return n

func look(n: Node3D, shapes: Dictionary) -> void:
	for m in n.find_children("*", "MeshInstance3D", true, false):
		for k in shapes:
			var i := (m as MeshInstance3D).find_blend_shape_by_name(k)
			if i >= 0:
				(m as MeshInstance3D).set_blend_shape_value(i, shapes[k])

func ground(p: Vector3) -> Vector3:
	var q := PhysicsRayQueryParameters3D.create(p + Vector3(0, 6, 0), p - Vector3(0, 6, 0))
	var h: Dictionary = b.get_world_3d().direct_space_state.intersect_ray(q)
	return h.position if h else p

func bone(n: Node3D, name: String, off := Vector3.ZERO) -> Vector3:
	var sk := n.find_child("Skeleton3D", true, false) as Skeleton3D
	return sk.global_transform * (sk.get_bone_global_pose(sk.find_bone(name)) * off)

func lamp(pos: Vector3, at: Vector3, col: Color, energy: float, rng := 12.0, angle := 40.0, shadow := false, only_chars := true, size := 0.6) -> SpotLight3D:
	var l := SpotLight3D.new()
	l.light_color = col
	l.light_energy = energy
	l.spot_range = rng
	l.spot_angle = angle
	l.spot_attenuation = 0.6
	l.spot_angle_attenuation = 0.5
	l.shadow_enabled = shadow
	l.light_size = size if shadow else 0.0
	l.shadow_blur = 1.6
	l.light_volumetric_fog_energy = 0.0
	if only_chars:
		l.light_cull_mask = CharShading.LAYER
	root.add_child(l)
	l.look_at_from_position(pos, at)
	return l

func glow(pos: Vector3, col: Color, energy: float, rng := 6.0) -> void:
	var l := OmniLight3D.new()
	l.light_color = col
	l.light_energy = energy
	l.omni_range = rng
	l.light_volumetric_fog_energy = 0.0
	root.add_child(l)
	l.global_position = pos

func _mat(col: Color, add := false, tex := "", billboard := false, energy := 1.0, lit := false) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL if lit else BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = col * energy if not lit else col
	m.albedo_color.a = col.a
	m.vertex_color_use_as_albedo = true
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	if add:
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	if tex != "":
		m.albedo_texture = load(tex)
	if billboard:
		m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		m.billboard_keep_scale = true
	m.disable_receive_shadows = true
	return m

## Soft puffs: [[pos, size, colour], ...]
func puffs(list: Array, add := false, energy := 1.0, tex := SOFT) -> void:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	var q := QuadMesh.new()
	q.material = _mat(Color.WHITE, add, tex, true, energy)
	mm.mesh = q
	mm.instance_count = list.size()
	for i in list.size():
		mm.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * float(list[i][1])), list[i][0]))
		mm.set_instance_color(i, list[i][2])
	_put(mm)

func _put(mm: MultiMesh) -> void:
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)

## Drops flung along dir: each is stretched along its flight (blood, water, sparks).
func drops(pos: Vector3, dir: Vector3, n: int, reach: float, spread: float, size: float, col: Color, rng_seed := 1, stretch := 3.0, fall := 0.5, emissive := 0.0, metal := 0.0, near := 0.05) -> void:
	var r := RandomNumberGenerator.new()
	r.seed = rng_seed
	dir = dir.normalized()
	var side := dir.cross(Vector3.UP).normalized() if absf(dir.y) < 0.95 else Vector3.RIGHT
	var up := side.cross(dir).normalized()
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	var sp := SphereMesh.new()
	sp.radius = 1.0
	sp.height = 2.0
	sp.radial_segments = 8
	sp.rings = 5
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.12
	m.metallic = metal
	if emissive > 0.0:
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color(emissive, emissive, emissive)
	sp.material = m
	mm.mesh = sp
	mm.instance_count = n
	for i in n:
		var u := pow(r.randf(), 0.75)
		var d := near + reach * u
		var a := r.randf() * TAU
		var k := spread * sqrt(r.randf())
		var v := (dir + side * cos(a) * k + up * sin(a) * k).normalized()
		var p := pos + v * d + Vector3.DOWN * fall * d * d * r.randf_range(0.5, 1.0)
		var along := (v + Vector3.DOWN * fall * d * 1.4).normalized()
		var s := size * lerpf(1.2, 0.35, u) * r.randf_range(0.45, 1.6)
		var x := along.cross(Vector3.UP if absf(along.y) < 0.95 else Vector3.RIGHT).normalized()
		var z := x.cross(along)
		mm.set_instance_transform(i, Transform3D(Basis(x * s, along * s * r.randf_range(1.0, stretch), z * s), p))
		mm.set_instance_color(i, col * r.randf_range(0.75, 1.15))
	_put(mm)

func blood(pos: Vector3, dir: Vector3, size := 1.0, rng_seed := 1) -> void:
	var c := Color(0.36, 0.008, 0.010)
	drops(pos, dir, int(150 * size), 1.25 * size, 0.55, 0.014, c, rng_seed, 4.5, 0.28)
	drops(pos, dir, int(26 * size), 0.8 * size, 0.40, 0.030, c, rng_seed + 1, 3.0, 0.3)
	var r := RandomNumberGenerator.new()
	r.seed = rng_seed + 2
	var l := []
	for i in 14:
		var d := r.randf_range(0.02, 0.55) * size
		l.append([pos + dir.normalized() * d + Vector3(r.randfn(), r.randfn(), r.randfn()) * 0.10 * (0.4 + d), r.randf_range(0.14, 0.36) * size, Color(0.30, 0.01, 0.012, r.randf_range(0.18, 0.42))])
	puffs(l)

func sparks(pos: Vector3, dir: Vector3, n := 60, reach := 1.0, spread := 0.8, rng_seed := 1, col := Color(1.0, 0.62, 0.22)) -> void:
	drops(pos, dir, n, reach, spread, 0.0065, col, rng_seed, 14.0, 0.35, 5.0)
	puffs([[pos, 0.55, Color(1.0, 0.66, 0.30, 0.85)], [pos, 0.24, Color(1.0, 0.92, 0.75, 1.0)]], true, 2.2)

## A ribbon swept round `c` (the axis is `ax`): bright at its outer edge, fading towards its tail.
func arc(c: Vector3, ax: Vector3, from: Vector3, deg: float, r0: float, r1: float, col: Color, energy := 2.0, head := 1.0, grow := 0.0, add := true) -> void:
	ax = ax.normalized()
	from = (from - ax * from.dot(ax)).normalized()
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := 56
	var m := 7
	var pt := func(i: int, j: int) -> Vector3:
		var f := float(i) / n
		var v := from.rotated(ax, deg_to_rad(deg) * f)
		return c + v * (lerpf(r0, r1, float(j) / m) + grow * f)
	var cl := func(i: int, j: int) -> Color:
		var f := float(i) / n
		var w := float(j) / m
		var a := pow(f, 1.4) * (0.10 + 0.90 * pow(w, 3.0)) * (1.0 if f < 0.96 else head)
		if j == m:
			a *= 0.15
		return Color(1, 1, 1, clampf(a, 0.0, 1.0))
	for i in n:
		for j in m:
			for q in [[i, j], [i + 1, j], [i + 1, j + 1], [i, j], [i + 1, j + 1], [i, j + 1]]:
				st.set_color(cl.call(q[0], q[1]))
				st.add_vertex(pt.call(q[0], q[1]))
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = _mat(col, add, "", false, energy)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)

## A thin beam of light: a bullet's path.
func tracer(p0: Vector3, p1: Vector3, w: float, col: Color, energy := 4.0, tail := 0.15) -> void:
	for k in [[w * 5.0, 0.16], [w * 2.2, 0.35], [w, 1.0]]:
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var d := (p1 - p0).normalized()
		for o in [d.cross(Vector3.UP).normalized(), Vector3.UP]:
			var s: Vector3 = o * float(k[0])
			for q in [[p0 - s, tail], [p1 - s, 1.0], [p1 + s, 1.0], [p0 - s, tail], [p1 + s, 1.0], [p0 + s, tail]]:
				st.set_color(Color(1, 1, 1, float(q[1]) * float(k[1])))
				st.add_vertex(q[0])
		var mi := MeshInstance3D.new()
		mi.mesh = st.commit()
		mi.material_override = _mat(col, true, "", false, energy)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(mi)

## A jet of water along points: a dense white core that breaks up into spray.
func water(path: Array, w0: float, w1: float, tint := Color(0.80, 0.90, 0.98), rng_seed := 4) -> void:
	var c := Curve3D.new()
	for p in path:
		c.add_point(p)
	var L := c.get_baked_length()
	var r := RandomNumberGenerator.new()
	r.seed = rng_seed
	var l := []
	for i in 1500:
		var u := r.randf()
		var p := c.sample_baked(u * L, true)
		var w := lerpf(w0, w1, pow(u, 1.25))
		var o := Vector3(r.randfn(), r.randfn(), r.randfn()) * w * 0.40
		l.append([p + o, r.randf_range(0.7, 1.7) * (w * 0.75 + 0.02), Color(tint.r, tint.g, tint.b, r.randf_range(0.10, 0.34) * lerpf(1.6, 0.55, u))])
	puffs(l)
	# streaks inside the jet and drops that leave it
	for k in 26:
		var u0 := r.randf() * 0.92
		var p0 := c.sample_baked(u0 * L, true)
		var p1 := c.sample_baked(minf(u0 + 0.06, 1.0) * L, true)
		var w := lerpf(w0, w1, u0)
		drops(p0 + Vector3(r.randfn(), r.randfn(), r.randfn()) * w * 0.3, p1 - p0, 34, L * 0.14, 0.05 + w * 0.30, 0.011 + 0.006 * u0, tint, rng_seed + k, 7.0, 0.10)

## Photographs the map: size in pixels (drawn `ss` times larger), camera position, target, field of view, sharp distance.
func shot(out: String, size: Vector2i, from: Vector3, at: Vector3, fov := 35.0, sharp := 0.0, blur := 0.06, ss := 1.0, roll := 0.0, frames := 2) -> void:
	var t0 := Time.get_ticks_msec()
	var tree := t.get_tree()
	var vp := SubViewport.new()
	vp.size = Vector2i(Vector2(size) * ss)
	vp.own_world_3d = false
	vp.msaa_3d = Viewport.MSAA_4X
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
	vp.use_debanding = true
	vp.positional_shadow_atlas_size = 4096
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	tree.root.add_child(vp)
	var cam := Camera3D.new()
	cam.fov = fov
	cam.keep_aspect = Camera3D.KEEP_HEIGHT
	cam.far = 400.0
	cam.near = 0.05
	vp.add_child(cam)
	cam.look_at_from_position(from, at)
	cam.rotation_degrees.z = roll
	if sharp > 0.0:
		var ca := CameraAttributesPractical.new()
		ca.dof_blur_far_enabled = true
		ca.dof_blur_far_distance = sharp
		ca.dof_blur_far_transition = sharp * 1.6
		ca.dof_blur_amount = blur
		cam.attributes = ca
		RenderingServer.camera_attributes_set_dof_blur_quality(RenderingServer.DOF_BLUR_QUALITY_HIGH, true)
		RenderingServer.camera_attributes_set_dof_blur_bokeh_shape(RenderingServer.DOF_BOKEH_CIRCLE)
	cam.current = true
	tree.root.disable_3d = true          # the game's own view need not be drawn meanwhile
	for i in frames:
		await RenderingServer.frame_post_draw
	var img := vp.get_texture().get_image()
	if ss != 1.0:
		img.resize(size.x, size.y, Image.INTERPOLATE_LANCZOS)
	img.save_png(out)
	print("LIVE pic ", out, " ", Time.get_ticks_msec() - t0, " ms")
	vp.queue_free()
	tree.root.disable_3d = false

## A frame on the map: x to the right of the picture, z towards the camera, y up. Positions of a scene are given in it.
var O := Vector3.ZERO
var X := Vector3.RIGHT
var Z := Vector3.BACK
func frame(at: Vector3, to_camera: Vector3) -> void:
	O = ground(at)
	Z = Vector3(to_camera.x, 0, to_camera.z).normalized()
	X = Vector3.UP.cross(Z).normalized()
	t.cam.global_position = w(0, 1.5, 5)      # the game's effects are only made near its camera
	t.cam.look_at(w(0, 1, 0))
	t.cam.current = true
	Fx.process_mode = Node.PROCESS_MODE_ALWAYS
	var g = Gore._mgr()
	if g:
		g.process_mode = Node.PROCESS_MODE_ALWAYS

## Lets the game's effects run for n twentieths of a second without drawing.
func advance(n: int) -> void:
	RenderingServer.render_loop_enabled = false
	for i in n:
		await t.get_tree().process_frame
	RenderingServer.render_loop_enabled = true

func w(x: float, y: float, z: float) -> Vector3:
	return O + X * x + Z * z + Vector3.UP * y

func dir(x: float, y: float, z: float) -> Vector3:
	return X * x + Z * z + Vector3.UP * y

## yaw 0 = looks at the camera, positive = turns to the right of the picture
func put(name: String, x: float, z: float, yaw: float, anim := "pose", at := 0.0, y := 0.0, blood := Vector4.ZERO, tilt := Vector3.ZERO, scale := 1.0) -> Node3D:
	var p := w(x, 0, z)
	p.y = ground(p).y + y
	return fig(name, p, rad_to_deg(atan2(Z.x, Z.z)) + yaw, anim, at, blood, tilt, scale)

## Soft light on the fighter: a warm key from the left, a cool edge from behind.
func light(at: Vector3, key := 1.2, edge := 1.6, key_col := Color(1.0, 0.90, 0.78), edge_col := Color(1.0, 0.55, 0.38), edge2 := 0.8) -> void:
	lamp(at + X * -2.6 + Z * 2.6 + Vector3.UP * 1.5, at, key_col, key, 9.0, 30.0, true)
	lamp(at + X * 2.2 - Z * 2.4 + Vector3.UP * 1.6, at, edge_col, edge, 9.0, 35.0)
	lamp(at + X * -2.4 - Z * 2.2 + Vector3.UP * 1.4, at, Color(0.70, 0.82, 1.0), edge2, 9.0, 35.0)

func pic(out: String, size: Vector2i, fx: float, fy: float, fz: float, ax: float, ay: float, az: float, fov := 30.0, sharp := 0.0, blur := 0.06, roll := 0.0, frames := 2) -> void:
	await shot(out, size, w(fx, fy, fz), w(ax, ay, az), fov, sharp, blur, 1.0, roll, frames)

## The trail of something swung round a figure: points (in the picture's frame relative to it), from tail to head, a width each.
func ribbon(pts: Array, widths: Array, up: Vector3, col: Color, energy := 2.0) -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := pts.size()
	for i in n - 1:
		for j in 6:
			for q in [[i, j], [i + 1, j], [i + 1, j + 1], [i, j], [i + 1, j + 1], [i, j + 1]]:
				var f := float(q[0]) / (n - 1)
				var h := float(q[1]) / 6.0
				st.set_color(Color(1, 1, 1, pow(f, 1.6) * pow(1.0 - absf(h * 2.0 - 1.0), 1.6)))
				st.add_vertex(pts[q[0]] + up * (h - 0.5) * float(widths[q[0]]))
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = _mat(col, true, "", false, energy)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)

## A flat trail between two paths (inner, outer), from tail to head: brightest at the outer edge.
func swoosh(inner: Array, outer: Array, col: Color, energy := 2.0, edge := 3.0, base := 0.08) -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := inner.size()
	var m := 8
	for i in n - 1:
		for j in m:
			for q in [[i, j], [i + 1, j], [i + 1, j + 1], [i, j], [i + 1, j + 1], [i, j + 1]]:
				var f := float(q[0]) / (n - 1)
				var h := float(q[1]) / m
				st.set_color(Color(1, 1, 1, pow(f, 1.5) * (base + (1.0 - base) * pow(h, edge)) * (0.25 if q[1] == m else 1.0)))
				st.add_vertex((inner[q[0]] as Vector3).lerp(outer[q[0]], h))
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = _mat(col, true, "", false, energy)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)

## A hard jet of water from p0 to the point where it hits (p1): a bright rope of streaks, then a burst that is thrown on along dir.
func hose(p0: Vector3, p1: Vector3, onward: Vector3, reach := 1.5, w0 := 0.022, w1 := 0.075, rng_seed := 4) -> void:
	var r := RandomNumberGenerator.new()
	r.seed = rng_seed
	var d := p1 - p0
	var L := d.length()
	d /= L
	var side := d.cross(Vector3.UP).normalized()
	var up := side.cross(d)
	# the rope: long thin lights, dense at the nozzle
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	var sp := SphereMesh.new()
	sp.radius = 1.0
	sp.height = 2.0
	sp.radial_segments = 8
	sp.rings = 5
	sp.material = _mat(Color.WHITE)
	mm.mesh = sp
	mm.instance_count = 420
	for i in mm.instance_count:
		var u := r.randf()
		var w := lerpf(w0, w1, u)
		var a := r.randf() * TAU
		var k := sqrt(r.randf()) * w
		var len := r.randf_range(0.10, 0.26)
		var s := r.randf_range(0.004, 0.011) * lerpf(1.0, 1.35, u)
		var sag := up * (0.16 * u * (1.0 - u) * L * 0.5)
		var along := (d + up * 0.16 * (0.5 - u)).normalized()
		var x := along.cross(up).normalized()
		mm.set_instance_transform(i, Transform3D(Basis(x * s, along * len, x.cross(along) * s), p0 + d * L * clampf(u, 0.05, 0.99) + sag + side * cos(a) * k + up * sin(a) * k))
		var b := r.randf_range(0.55, 1.0)
		mm.set_instance_color(i, Color(0.55 * b + 0.10, 0.80 * b + 0.10, 1.0 * b + 0.10, r.randf_range(0.35, 0.85)))
	_put(mm)
	# drops that leave it on the way
	for k in 9:
		var u := r.randf_range(0.1, 0.95)
		drops(p0 + d * L * u, d, 14, 0.7, 0.16, 0.0055, Color(0.70, 0.87, 1.0), rng_seed + k, 7.0, 0.25, 1.0)
	# the burst where it hits, and the spray thrown on
	drops(p1, -d * 0.35 + Vector3.UP * 0.5, 260, 0.70, 1.9, 0.0042, Color(0.74, 0.90, 1.0), rng_seed + 20, 8.0, 0.55, 1.15)
	drops(p1, onward, 900, reach, 0.62, 0.0044, Color(0.66, 0.85, 1.0), rng_seed + 21, 11.0, 0.18, 1.05)
	drops(p1, onward + Vector3.UP * 0.35, 110, reach * 0.8, 0.5, 0.0085, Color(0.58, 0.78, 0.98), rng_seed + 22, 3.6, 0.22, 0.95)
	var l := []
	for i in 16:
		l.append([p1 + Vector3(r.randfn(), r.randfn(), r.randfn()) * 0.07, r.randf_range(0.16, 0.40), Color(0.92, 0.97, 1.0, r.randf_range(0.14, 0.34))])
	for i in 26:
		var q := r.randf_range(0.1, 0.85) * reach
		l.append([p1 + onward.normalized() * q + Vector3(r.randfn(), r.randfn(), r.randfn()) * 0.22 * q, r.randf_range(0.25, 0.6) * (0.5 + q), Color(0.80, 0.90, 1.0, r.randf_range(0.03, 0.09))])
	puffs(l)
