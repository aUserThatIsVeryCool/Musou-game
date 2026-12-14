class_name FoundryLevel
extends Level
## Stage 1 map: the Ironworks district on a smoky morning. A road runs north from the works gate to the
## blast furnace yard; a railway line crosses the district from west to east. Three workshops are held
## by the Directorate: the Rolling Mill (south-west), the Casting Shop (north-west) and the Rail Yard
## (east). A spotter balloon hangs over the eastern yards.

const H := 80.0
const MILL := Vector3(-49, 0, 39)
const CAST := Vector3(-49, 0, -29)
const YARD := Vector3(50, 0, 9)
const FURNACE := Vector3(0, 0, -58)
const WINCH := Vector3(38, 0, -40)
const CHARGES := [Vector3(-9, 0, -46), Vector3(9, 0, -46), Vector3(0, 0, -68)]

const F_OPEN := [
	Rect2(-9, -72, 18, 152),      # works road (north-south)
	Rect2(-80, 1, 160, 16),       # railway line (west-east)
	Rect2(-32, -78, 64, 50),      # blast furnace yard
	Rect2(-24, 48, 48, 32),       # works gate (start)
	Rect2(-68, 22, 38, 34),       # Rolling Mill yard
	Rect2(-68, -46, 38, 34),      # Casting Shop yard
	Rect2(30, -10, 42, 38),       # Rail Yard
	Rect2(-31, -46, 11, 100),     # west lane
	Rect2(20, -62, 11, 80),       # east lane
	Rect2(30, -52, 22, 24),       # balloon winch yard
]
const F_STREETS := [Rect2(-9, -72, 18, 152), Rect2(-80, 1, 160, 16), Rect2(-31, -46, 11, 100),
	Rect2(20, -62, 11, 80)]


func build() -> void:
	_init_world(H, 1931)
	steps = false
	streets = F_STREETS
	open_rects = F_OPEN
	facing_rects = F_STREETS + [F_OPEN[2], F_OPEN[4], F_OPEN[5], F_OPEN[6]]
	fill_names = ["bld_block_a", "bld_block_b", "bld_block_c", "bld_house_a", "bld_house_b", "bld_shop"]
	player_start = Vector3(0, 0, 66)
	spawns = [Vector3(-76, 0, 9), Vector3(76, 0, 9), Vector3(0, 0, -74), Vector3(-62, 0, -40), Vector3(64, 0, -4),
		Vector3(-62, 0, 48), Vector3(26, 0, -58)]
	map_areas = [[F_OPEN[2], Color(0.34, 0.14, 0.08, 0.75)], [F_OPEN[4], Color(0.3, 0.26, 0.22, 0.85)],
		[F_OPEN[5], Color(0.3, 0.26, 0.22, 0.85)], [F_OPEN[6], Color(0.3, 0.26, 0.22, 0.85)],
		[F_OPEN[3], Color(0.25, 0.3, 0.35, 0.8)]]
	_f_ground()
	_f_works()
	_f_rail()
	_f_yards()
	_fill_city()
	_f_street()
	_bounds()


func _f_ground() -> void:
	ground(Rect2(-H - 60, -H - 60, H * 2 + 120, H * 2 + 120), 0.0, "concrete", 6.0, Color(0.72, 0.7, 0.68))
	for s in F_STREETS:
		ground(s, 0.03, "asphalt", 6.0, Color(0.85, 0.83, 0.8))
	for i in [2, 4, 5, 6, 9]:
		ground(F_OPEN[i], 0.05, "gravel", 5.0, Color(0.62, 0.58, 0.54))
	ground(F_OPEN[3], 0.05, "concrete", 6.0, Color(0.8, 0.78, 0.75))


## The blast furnace with its smokestacks and the big halls around the yards.
func _f_works() -> void:
	var furnace := place("blast_furnace", FURNACE, 0.0)
	var glow := furnace.find_child("glow", true, false) as MeshInstance3D
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.45, 0.15)
	l.light_energy = 4.0
	l.omni_range = 22.0
	l.position = FURNACE + Vector3(0, 3, 7)
	add_child(l)
	var t := l.create_tween().set_loops()
	t.tween_property(l, "light_energy", 3.0, 0.4)
	t.tween_property(l, "light_energy", 4.5, 0.6)
	if glow:
		glow.set_meta("furnace_glow", true)
	for p in [Vector3(-22, 0, -70), Vector3(22, 0, -70), Vector3(-72, 0, 66), Vector3(70, 0, -70), Vector3(-72, 0, -64)]:
		place("smokestack", p, 0.0)
		_smoke_plume(p + Vector3(0, 27, 0))
	# halls facing their yards
	add_building("factory_hall", Vector3(-49, 0, 66), 180.0)     # Rolling Mill
	add_building("factory_hall", Vector3(-49, 0, -63), 0.0)      # Casting Shop
	add_building("factory_hall", Vector3(55, 0, 40), 180.0)      # Rail Yard sheds
	add_building("factory_hall", Vector3(62, 0, -62), 0.0)
	# sandbags, booths and watchtowers of the three occupied workshops
	_base_decor({"pos": MILL, "kind": "camp"})
	_base_decor({"pos": CAST, "kind": "checkpoint"})
	_base_decor({"pos": YARD, "kind": "barracks"})


## A column of dark smoke from a chimney.
func _smoke_plume(top: Vector3) -> void:
	var p := CPUParticles3D.new()
	p.amount = 26
	p.lifetime = 9.0
	p.preprocess = 9.0
	var q := QuadMesh.new()
	q.size = Vector2(3.5, 3.5)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = Fx.SOFT
	q.material = m
	p.mesh = q
	p.direction = Vector3(0.25, 1, 0.1)
	p.spread = 12.0
	p.initial_velocity_min = 2.0
	p.initial_velocity_max = 3.0
	p.gravity = Vector3(0.6, 0.3, 0.2)
	p.scale_amount_min = 1.0
	p.scale_amount_max = 2.2
	var c := Curve.new()
	c.add_point(Vector2(0, 0.4))
	c.add_point(Vector2(1, 2.6))
	p.scale_amount_curve = c
	var g := Gradient.new()
	g.set_color(0, Color(0.18, 0.17, 0.17, 0.55))
	g.set_color(1, Color(0.3, 0.29, 0.29, 0.0))
	p.color_ramp = g
	p.position = top
	p.visibility_aabb = AABB(Vector3(-20, -5, -20), Vector3(40, 60, 40))
	p.add_to_group("quality_particles")
	p.set_meta("base_amount", p.amount)
	add_child(p)


func _f_rail() -> void:
	var x := -H + 2.0
	while x < H:
		for z in [6.0, 12.0]:
			place("rail_track", Vector3(x + 6.0, 0, z), 0.0, false)
		x += 12.0
	# wagons standing on the tracks give cover (gaps left for the roads)
	for w in [[Vector3(-56, 0, 6), 0.0], [Vector3(-40, 0, 12), 0.0], [Vector3(44, 0, 6), 0.0], [Vector3(46, 0, 12), 0.0],
			[Vector3(62, 0, 6), 0.0], [Vector3(-68, 0, 12), 0.0]]:
		place("rail_wagon", w[0], w[1])


func _f_yards() -> void:
	var clutter := [
		["coal_pile", Vector3(-60, 0, 30), 20.0], ["steel_beams", Vector3(-38, 0, 46), 80.0],
		["crate", Vector3(-36, 0, 30), 10.0], ["coal_pile", Vector3(-60, 0, -20), 0.0],
		["steel_beams", Vector3(-38, 0, -38), 0.0], ["crate", Vector3(-58, 0, -40), 30.0],
		["coal_pile", Vector3(62, 0, 20), 40.0], ["steel_beams", Vector3(40, 0, -2), 90.0],
		["crate", Vector3(64, 0, -6), 0.0], ["pipe_rack", Vector3(-16, 0, -36), 90.0],
		["pipe_rack", Vector3(16, 0, -36), 90.0], ["steel_beams", Vector3(-22, 0, -60), 0.0],
		["coal_pile", Vector3(22, 0, -48), 0.0], ["barricade", Vector3(-4, 0, 40), 0.0],
		["hedgehog", Vector3(5, 0, 30), 20.0], ["car_wreck", Vector3(-5, 0, -14), 10.0],
		["rubble", Vector3(5, 0, -22), 0.0], ["crate", Vector3(14, 0, 56), 0.0], ["crate", Vector3(-15, 0, 60), 20.0],
	]
	for c in clutter:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-40, 0, 36), Vector3(42, 0, 18), Vector3(-6, 0, -40), Vector3(-40, 0, -22)])
	add_speaker(Vector3(-11, 0, 30), 90.0)
	add_speaker(Vector3(11, 0, -22), -90.0)
	add_speaker(Vector3(-33, 0, 0), 90.0)
	add_speaker(Vector3(30, 0, 30), 180.0)
	for b in [[Vector3(-11.5, 0, 20), 90.0], [Vector3(12, 0, 44), -90.0]]:
		Destructible.create(self, "billboard", "billboard", b[0], b[1], 260.0)
	# regime banners on the halls
	for b in buildings:
		if b.name == "factory_hall":
			var basis := Basis(Vector3.UP, deg_to_rad(b.rot))
			_banner(b.pos + basis * Vector3(0, 7.5, b.size.y * 0.5 + 0.2 if absf(b.rot) != 90.0 else b.size.x * 0.5 + 0.2),
					b.rot, false)


func _f_street() -> void:
	var z := -60.0
	var i := 0
	while z < 74.0:
		if z < 0.0 or z > 18.0:
			for side in [-1.0, 1.0]:
				add_lamp(Vector3(side * 9.2, 0, z), -90.0 * side, i % 2 == 0 and side > 0)
		z += 16.0
		i += 1
