extends Node3D
## Dev tool: renders contact sheets of the visual effects (rows: effects, columns: moments in time),
## to check how they look without playing a battle. Needs a display (xvfb-run works):
##   godot --path . --fixed-fps 60 res://tools/fx_gallery.tscn -- <out_dir> [sheet|all] [t1,t2,...] [night]
## Sheets: combat, blasts, fire, thrown, world - or "all" - or the name of a single effect.

const SHEETS := {
	"combat": ["spark_light", "spark_heavy", "spark_block", "crit", "fury", "muzzle", "trail", "afterimage", "fury_aura"],
	"blasts": ["dust_small", "dust_big", "shockwave", "explosion", "explosion_big", "quake"],
	"fire": ["flame_jet", "fire_pool", "building_fire", "vehicle_smoke", "burning_car"],
	"thrown": ["molotov", "dynamite", "smoke_grenade", "tear_gas", "flare"],
	"world": ["rain", "search_beam", "planted_charge", "tracer"],
}
## The moments captured for each sheet (seconds after the effect starts).
const TIMES := {
	"combat": [0.03, 0.1, 0.25, 0.6],
	"blasts": [0.05, 0.2, 0.6, 1.5],
	"fire": [0.3, 1.0, 2.0, 3.5],
	"thrown": [0.4, 1.0, 1.8, 3.0],
	"world": [0.1, 0.5, 1.0, 2.0],
}
const CELL := Vector2i(480, 270)

var out := "user://fx_gallery"
var times: Array[float] = []
var night := false
var zoom := 1.0
var cam: Camera3D
var label: Label
var stage: Node3D         # everything one effect spawns goes in here
var _arm: Node3D


class FakeUnit extends Node3D:
	var model_name := "hero"
	var model: Node3D
	var anim: AnimationPlayer


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		out = args[0]
	var which := args[1] if args.size() > 1 else "all"
	night = "night" in args
	for a in args:
		if String(a).begins_with("zoom="):
			zoom = float(String(a).substr(5))
	if args.size() > 2 and String(args[2]) != "night" and not String(args[2]).begins_with("zoom="):
		for t in String(args[2]).split(","):
			times.append(float(t))
	DirAccess.make_dir_recursive_absolute(out)
	Game._movie = true                 # Game.clock() follows the rendered frames
	Game.movie_step = 1.0 / 60.0
	Game.battle = self                 # Effects / Thrown spawn into the battle node
	_build_world()
	await get_tree().process_frame
	var names: Array = SHEETS.keys() if which == "all" else [which]
	for sheet in names:
		if SHEETS.has(sheet):
			await _sheet(sheet, SHEETS[sheet])
		else:
			await _sheet(sheet, [sheet])
	get_tree().quit()


func _build_world() -> void:
	var env := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.02, 0.025, 0.05) if night else Color(0.11, 0.12, 0.22)
	sm.sky_horizon_color = Color(0.08, 0.07, 0.1) if night else Color(0.72, 0.4, 0.3)
	sm.ground_bottom_color = Color(0.08, 0.06, 0.06)
	sm.ground_horizon_color = Color(0.42, 0.3, 0.28)
	sky.sky_material = sm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.15 if night else 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = 1.05
	env.glow_enabled = true
	env.glow_intensity = 0.7
	env.glow_bloom = 0.08
	env.glow_hdr_threshold = 0.9
	env.fog_enabled = true
	env.fog_light_color = Color(0.42, 0.34, 0.36)
	env.fog_density = 0.0045
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.78, 0.62)
	sun.light_energy = 0.12 if night else 1.15
	sun.rotation_degrees = Vector3(-24, -35, 0)
	sun.shadow_enabled = true
	add_child(sun)
	var floor_mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(120, 120)
	floor_mi.mesh = pm
	var fm := StandardMaterial3D.new()
	fm.albedo_texture = load("res://assets/textures/cobblestone.png")
	fm.uv1_scale = Vector3(30, 30, 1)
	fm.roughness = 0.9
	floor_mi.material_override = fm
	add_child(floor_mi)
	# a wall behind the effects to catch their light, and a dark backdrop further away
	var wall := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(30, 5, 1)
	wall.mesh = bm
	var wm := StandardMaterial3D.new()
	wm.albedo_color = Color(0.42, 0.38, 0.35)
	wall.material_override = wm
	wall.position = Vector3(0, 2.5, -7)
	add_child(wall)
	var back := MeshInstance3D.new()
	var bb := BoxMesh.new()
	bb.size = Vector3(200, 40, 1)
	back.mesh = bb
	var bkm := StandardMaterial3D.new()
	bkm.albedo_color = Color(0.2, 0.19, 0.2)
	back.material_override = bkm
	back.position = Vector3(0, 20, -30)
	add_child(back)
	# a soldier for scale
	var s: Node3D = Game.model("soldier").instantiate()
	s.position = Vector3(-2.6, 0, -1.0)
	s.rotation_degrees.y = 30.0
	add_child(s)
	cam = Camera3D.new()
	cam.fov = 62.0
	add_child(cam)
	cam.current = true
	var cl := CanvasLayer.new()
	add_child(cl)
	label = Label.new()
	label.position = Vector2(16, 10)
	label.add_theme_font_size_override("font_size", 40)
	label.add_theme_color_override("font_outline_color", Color.BLACK)
	label.add_theme_constant_override("outline_size", 10)
	cl.add_child(label)
	stage = Node3D.new()
	add_child(stage)


func _aim(dist: float, height: float = 1.0) -> void:
	var pitch := deg_to_rad(-21.0)
	var back := Vector3(0, -sin(pitch), cos(pitch)) * dist
	cam.global_position = Vector3(0, height, 0) + back
	cam.look_at(Vector3(0, height, 0), Vector3.UP)


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


func _sheet(sheet_name: String, effects: Array) -> void:
	var keep := times.duplicate()
	if times.is_empty():
		times.assign(TIMES.get(sheet_name, [0.05, 0.15, 0.4, 1.0]))
	var img := Image.create(CELL.x * times.size(), CELL.y * effects.size(), false, Image.FORMAT_RGB8)
	for row in effects.size():
		var fx_name: String = effects[row]
		await _clear()
		var setup := _setup(fx_name)
		var t := 0.0
		var col := 0
		var frame := 0
		while col < times.size():
			if frame == 0:
				setup.call()
			await get_tree().process_frame
			frame += 1
			t = frame / 60.0
			_tick(fx_name, t)
			if t + 0.0001 >= times[col]:
				label.text = "%s  %.2fs" % [fx_name, times[col]]
				await RenderingServer.frame_post_draw
				var shot := get_viewport().get_texture().get_image()
				shot.convert(Image.FORMAT_RGB8)
				if zoom > 1.0:
					var sz := Vector2i(Vector2(shot.get_size()) / zoom)
					shot = shot.get_region(Rect2i((shot.get_size() - sz) / 2, sz))
				shot.resize(CELL.x, CELL.y, Image.INTERPOLATE_BILINEAR)
				img.blit_rect(shot, Rect2i(Vector2i.ZERO, CELL), Vector2i(col * CELL.x, row * CELL.y))
				col += 1
	var file := out.path_join("fx_%s%s%s.png" % [sheet_name, "_night" if night else "",
		"_zoom" if zoom > 1.0 else ""])
	img.save_png(file)
	print("saved ", file)
	times.assign(keep)


func _clear() -> void:
	Fx.clear()
	for c in stage.get_children():
		c.queue_free()
	for c in get_children():
		if c is Effects or c is Thrown or c is Projectile:
			c.queue_free()
	_arm = null
	label.text = ""
	await _frames(40)


## Per-frame driving of effects that need it (moving trails, the flame jet).
func _tick(fx_name: String, t: float) -> void:
	if fx_name == "trail" and _arm:
		_arm.rotation.y = -PI * 0.2 + t * 9.0
	if fx_name == "afterimage" and _arm:
		_arm.position.x = -3.0 + t * 7.0
		if fmod(t, 0.1) < 1.0 / 60.0:
			Fx.afterimage(_arm)


func _setup(fx_name: String) -> Callable:
	var p := Vector3(0, 1.1, 0)
	match fx_name:
		"spark_light":
			_aim(4.5, 1.1)
			return func(): Fx.hit_spark(p, Color(1.0, 0.65, 0.3), false)
		"spark_heavy":
			_aim(4.5, 1.1)
			return func(): Fx.hit_spark(p, Color(1.0, 0.65, 0.3), true)
		"spark_block":
			_aim(4.5, 1.1)
			return func(): Fx.hit_spark(p, Color(0.8, 0.9, 1.0), false)
		"crit":
			_aim(5.0, 1.1)
			return func(): Fx.crit_burst(p)
		"fury":
			_aim(8.0, 1.0)
			return func(): Fx.fury_burst(Vector3.ZERO)
		"muzzle":
			_aim(3.5, 1.5)
			return func():
				var m := Vector3(-0.6, 1.5, 0)
				var b := Projectile.new()
				b.team = Game.TEAM_REGIME
				add_child(b)
				b.launch(m, Vector3(1, 0, -0.35).normalized() * 42.0)
				Fx.muzzle_flash(m)
		"trail":
			_aim(4.5, 1.2)
			return func():
				_arm = Node3D.new()
				_arm.position = Vector3(0, 1.2, 0)
				stage.add_child(_arm)
				var a := Node3D.new()
				a.position = Vector3(0, 0, 0.5)
				_arm.add_child(a)
				var b := Node3D.new()
				b.position = Vector3(0, 0.25, 1.7)
				_arm.add_child(b)
				var tr := WeaponTrail.new()
				tr.base_node = a
				tr.tip_node = b
				tr.color = Color(1.0, 0.62, 0.3)
				tr.emitting = true
				stage.add_child(tr)
		"afterimage":
			_aim(6.0, 1.0)
			return func():
				var u := FakeUnit.new()
				u.model_name = "hero"
				stage.add_child(u)
				u.model = Game.model("hero").instantiate()
				u.add_child(u.model)
				u.model.rotation_degrees.y = 90.0
				u.anim = u.model.find_child("AnimationPlayer", true, false)
				if u.anim and u.anim.get_animation_list().size() > 0:
					var an := "run" if u.anim.has_animation("run") else u.anim.get_animation_list()[0]
					u.anim.play(an)
				_arm = u
		"fury_aura":
			_aim(3.2, 1.2)
			return func():
				var u := Game.model("hero").instantiate() as Node3D
				stage.add_child(u)
				var ap := u.find_child("AnimationPlayer", true, false) as AnimationPlayer
				if ap and ap.has_animation("idle"):
					ap.play("idle")
				var a := Fx.make_fury_aura()
				a.position = Vector3(0, 1.0, 0)
				stage.add_child(a)
				a.emitting = true
				(a.get_child(0) as CPUParticles3D).emitting = true
		"dust_small":
			_aim(5.0, 0.6)
			return func(): Fx.dust(Vector3.ZERO, 1.0)
		"dust_big":
			_aim(9.0, 1.0)
			return func(): Fx.dust(Vector3.ZERO, 3.0)
		"shockwave":
			_aim(9.0, 0.5)
			return func(): Fx.shockwave(Vector3.ZERO, 4.0, Color(1.0, 0.55, 0.2))
		"explosion":
			_aim(11.0, 1.5)
			return func(): Fx.explosion(Vector3.ZERO, 1.0)
		"explosion_big":
			_aim(15.0, 2.0)
			return func(): Fx.explosion(Vector3.ZERO, 1.8)
		"quake":
			_aim(14.0, 1.0)
			return func():
				Fx.explosion(Vector3.ZERO, 0.9)
				Fx.shockwave(Vector3.ZERO, 8.0, Color(1.0, 0.5, 0.15), 0.6)
		"flame_jet":
			_aim(7.0, 1.2)
			return func():
				var j := Fx.make_flame_jet(5.5)
				j.position = Vector3(-2.5, 1.2, 0)
				j.rotation_degrees.y = 90.0
				stage.add_child(j)
				j.emitting = true
		"fire_pool":
			_aim(9.0, 0.8)
			return func(): Effects.fire_pool(Vector3.ZERO, 3.4, 6.0, Game.TEAM_REBEL)
		"building_fire":
			_aim(22.0, 6.0)
			return func():
				var f := Fires.new()
				stage.add_child(f)
				var root := Node3D.new()
				root.position = Vector3(0, 0, -6)
				stage.add_child(root)
				var mi := MeshInstance3D.new()
				mi.name = "mesh"
				var bx := BoxMesh.new()
				bx.size = Vector3(8, 10, 7)
				mi.mesh = bx
				mi.position.y = 5.0
				root.add_child(mi)
				f.ignite({"pos": Vector3(0, 0, -6), "rot": 0.0, "size": Vector2(8, 7), "h": 10.0, "node": root}, true)
		"vehicle_smoke":
			_aim(10.0, 2.5)
			return func():
				var s := Fx.make_smoke()
				s.position = Vector3(0, 1.5, 0)
				stage.add_child(s)
				s.emitting = true
		"burning_car":
			_aim(8.0, 1.8)
			return func():
				var burn := Fx.make_flame_jet(1.2)
				burn.rotation_degrees.x = -90.0
				burn.position = Vector3(0, 1.2, 0)
				stage.add_child(burn)
				burn.emitting = true
		"molotov":
			_aim(9.0, 1.0)
			return func(): Thrown.launch(null, "molotov", Vector3(-2.0, 1.6, 0.5), Vector3(0.5, 0, 0))
		"dynamite":
			_aim(10.0, 1.0)
			return func(): Thrown.launch(null, "dynamite", Vector3(-1.0, 1.0, 0), Vector3(0, 0, 0))
		"smoke_grenade":
			_aim(14.0, 1.5)
			return func(): Thrown.launch(null, "smoke", Vector3(-1.0, 1.0, 0), Vector3(0, 0, 0))
		"tear_gas":
			_aim(12.0, 1.5)
			return func(): Thrown.launch(null, "gas", Vector3(-1.0, 1.0, 0), Vector3(0, 0, 0))
		"flare":
			# it climbs some 60 m before it bursts: look up at the sky from further away
			cam.global_position = Vector3(0, 20, 50)
			cam.look_at(Vector3(0, 45, 0), Vector3.UP)
			return func(): Thrown.launch(null, "flare", Vector3(0, 7.0, 0), Vector3.ZERO)
		"rain":
			_aim(7.0, 1.5)
			return func():
				var w := Weather.new()
				stage.add_child(w)
				var r: CPUParticles3D = w._make_rain()
				stage.add_child(r)
				r.global_position = Vector3(0, 12, 0)
				var s: CPUParticles3D = w._make_splash()
				stage.add_child(s)
				s.global_position = Vector3(0, 0.08, 0)
				if w.has_method("_make_ripples"):
					var rp: CPUParticles3D = w._make_ripples()
					stage.add_child(rp)
					rp.global_position = Vector3(0, 0.03, 0)
		"search_beam":
			_aim(14.0, 3.0)
			return func():
				var src := Node3D.new()
				src.position = Vector3(-6, 12, -10)
				stage.add_child(src)
				var b := SearchBeam.new()
				b.source = src
				b.path = [Vector3(0, 0, 0), Vector3(3, 0, 0)]
				stage.add_child(b)
		"planted_charge":
			_aim(5.0, 0.6)
			return func():
				var c := PlantedCharge.new()
				stage.add_child(c)
		"tracer":
			_aim(6.0, 1.3)
			return func():
				for i in 3:
					var b := Projectile.new()
					b.team = Game.TEAM_REGIME
					add_child(b)
					b.launch(Vector3(-8, 1.3 + i * 0.3, -i * 0.8), Vector3(1, 0, 0.05) * 42.0)
	return func(): pass
