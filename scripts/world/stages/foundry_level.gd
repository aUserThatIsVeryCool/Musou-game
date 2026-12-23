class_name FoundryLevel
extends Level
## Stage 1 map: the Ironworks district on a smoky morning. A road runs north from the works gate to the
## blast furnace yard; a railway line crosses the district from west to east. Six workshops are held by
## the Directorate: the Rolling Mill (south-west), the Casting Shop (north-west) and the Rail Yard (centre
## east) in the old works; the Coke Ovens (north-east, a battery of ovens and quench towers on the coke
## road), the Ore Yard (the big open courtyard of ore heaps and sidings behind the furnace, north) and the
## Workers' Quarter (south-east, the company barracks round a square). A spotter balloon hangs over the
## eastern yards. Reinforcements come in along the railway, the coke road and the north road.

const BOUNDS_F := Rect2(-80, -144, 224, 224)    # x -80..144, z -144..80
const MILL := Vector3(-49, 0, 39)
const CAST := Vector3(-49, 0, -29)
const YARD := Vector3(50, 0, 9)
const COKE := Vector3(108, 0, -62)
const ORE := Vector3(4, 0, -122)
const QUARTER := Vector3(120, 0, 39)
const FURNACE := Vector3(0, 0, -58)
const WINCH := Vector3(38, 0, -40)
const CHARGES := [Vector3(-9, 0, -46), Vector3(9, 0, -46), Vector3(0, 0, -68)]

const F_OPEN := [
	Rect2(-9, -72, 18, 152),      # 0 works road (north-south)
	Rect2(-80, 1, 224, 16),       # 1 railway line (west-east)
	Rect2(-32, -78, 64, 50),      # 2 blast furnace yard
	Rect2(-24, 48, 48, 32),       # 3 works gate (start)
	Rect2(-68, 22, 38, 34),       # 4 Rolling Mill yard
	Rect2(-68, -46, 38, 34),      # 5 Casting Shop yard
	Rect2(30, -10, 42, 38),       # 6 Rail Yard
	Rect2(-31, -96, 11, 150),     # 7 west lane
	Rect2(20, -96, 11, 114),      # 8 east lane
	Rect2(30, -52, 22, 24),       # 9 balloon winch yard
	Rect2(-64, -140, 136, 36),    # 10 Ore Yard (the courtyard behind the furnace)
	Rect2(-80, -104, 224, 8),     # 11 north road (west-east)
	Rect2(80, -144, 10, 224),     # 12 coke road (north-south, east edge of the old works)
	Rect2(92, -88, 32, 52),       # 13 Coke Ovens yard
	Rect2(104, 24, 32, 30),       # 14 Workers' Quarter square
	Rect2(24, 62, 120, 10),       # 15 gate road (east from the works gate)
	Rect2(90, 36, 14, 6),         # 16 quarter lane (coke road - square)
	Rect2(116, 17, 8, 7),         # 17 quarter lane (railway - square)
	Rect2(116, 54, 8, 8),         # 18 quarter lane (square - gate road)
	Rect2(-9, -96, 18, 18),       # 19 furnace back road (north of the furnace yard)
]
const F_STREETS := [Rect2(-9, -72, 18, 152), Rect2(-80, 1, 224, 16), Rect2(-31, -96, 11, 150),
	Rect2(20, -96, 11, 114), Rect2(-80, -104, 224, 8), Rect2(80, -144, 10, 224), Rect2(24, 62, 120, 10),
	Rect2(90, 36, 14, 6), Rect2(116, 17, 8, 7), Rect2(116, 54, 8, 8), Rect2(-9, -96, 18, 18)]


func build() -> void:
	_init_world_rect(BOUNDS_F, 1931)
	steps = false
	streets = F_STREETS
	open_rects = F_OPEN
	facing_rects = F_STREETS + [F_OPEN[2], F_OPEN[4], F_OPEN[5], F_OPEN[6], F_OPEN[10], F_OPEN[13], F_OPEN[14]]
	fill_names = ["bld_block_a", "bld_block_b", "bld_block_c", "bld_house_a", "bld_house_b", "bld_shop"]
	# the company houses of the Workers' Quarter; sheds and offices round the north yards
	fill_zones = [
		[Rect2(90, 17, 54, 63), ["bld_house_c", "bld_house_a", "bld_house_b", "bld_house_c"],
			["bld_house_c", "bld_house_a"]],
		[Rect2(-80, -144, 224, 48), ["bld_block_c", "bld_house_b", "bld_block_c"], ["bld_house_b", "bld_house_c"]],
	]
	player_start = Vector3(0, 0, 66)
	slogans = [6, 6, 2, 1, 5]
	spawns = [Vector3(-76, 0, 9), Vector3(140, 0, 9), Vector3(-76, 0, -100), Vector3(140, 0, -100),
		Vector3(-40, 0, -140), Vector3(56, 0, -140), Vector3(85, 0, -140), Vector3(85, 0, 76), Vector3(140, 0, 67),
		Vector3(-62, 0, 48), Vector3(-62, 0, -40), Vector3(26, 0, -58), Vector3(4, 0, -94)]
	map_areas = [[F_OPEN[2], Color(0.34, 0.14, 0.08, 0.75)], [F_OPEN[4], Color(0.3, 0.26, 0.22, 0.85)],
		[F_OPEN[5], Color(0.3, 0.26, 0.22, 0.85)], [F_OPEN[6], Color(0.3, 0.26, 0.22, 0.85)],
		[F_OPEN[3], Color(0.25, 0.3, 0.35, 0.8)], [F_OPEN[10], Color(0.27, 0.2, 0.17, 0.85)],
		[F_OPEN[13], Color(0.22, 0.18, 0.16, 0.85)], [F_OPEN[14], Color(0.3, 0.28, 0.24, 0.85)]]
	_f_ground()
	_f_works()
	_f_rail()
	_f_yards()
	_f_ore_yard()
	_f_coke()
	_f_quarter()
	_fill_city()
	_f_street()
	_bounds()
	life = {
		"pieces": [
			["pipe_bridge", Vector3(0, 0, 32.4), 0.0, true], ["pipe_bridge", Vector3(-25.5, 0, -78), 0.0, true], ["pipe_bridge", Vector3(25.5, 0, -30), 0.0, true],
			["pipe_bridge", Vector3(85, 0, -32), 0.0, true], ["portal_crane", Vector3(-38, 0, 9), 90.0, true], ["portal_crane", Vector3(-34, 0, -134), 90.0, true],
			["lorry_open", Vector3(-15, 0, -47), 5.0], ["lorry_open", Vector3(36, 0, -112), 80.0], ["lorry_army", Vector3(20, 0, -124), 0.0], ["lorry_army", Vector3(112, 0, -84), 90.0],
			["lorry_open", Vector3(-40, 0, 48), 0.0], ["crate_stack", Vector3(14, 0, -40), 90.0], ["crate_stack", Vector3(-46, 0, -20), 0.0], ["crate_stack", Vector3(100, 0, -46), 90.0],
			["crate_stack", Vector3(-13, 0, 70), 0.0], ["coal_sacks", Vector3(-12, 0, -58), 90.0], ["coal_sacks", Vector3(-58, 0, 40), 0.0], ["coal_sacks", Vector3(-20, 0, -118), 40.0],
			["handcart", Vector3(108, 0, 44), 30.0], ["handcart", Vector3(16, 0, 68), 200.0], ["handcart", Vector3(-58, 0, -30), 70.0], ["street_pump", Vector3(112, 0, 30), 0.0],
			["street_clock", Vector3(11, 0, 58), -90.0], ["ad_column", Vector3(-11, 0, 64), 0.0], ["ad_column", Vector3(108, 0, 50), 0.0], ["bins", Vector3(120, 0, 26), 0.0],
			["planter", Vector3(114, 0, 34), 0.0], ["planter", Vector3(122, 0, 44), 0.0],
		],
		"wires": [[Vector3(91.4, 0, -100), Vector3(91.4, 0, 56), 22.0], [Vector3(28, 0, 71.4), Vector3(140, 0, 71.4), 22.4], [Vector3(-31.6, 0, -92), Vector3(-31.6, 0, 50), 21.0],
			[Vector3(-76, 0, -96.6), Vector3(76, 0, -96.6), 22.0]],
		"cars": [[Vector3(29.6, 0, -92), Vector3(29.6, 0, -4), 0.35, ["lorry_open", "lorry_open", "lorry_army"]], [Vector3(-21.4, 0, -90), Vector3(-21.4, 0, -30), 0.3, ["lorry_open", "car_black"]],
			[Vector3(140, 0, 69.6), Vector3(30, 0, 69.6), 0.35, ["car_black", "car_green", "lorry_open"]], [Vector3(88.6, 0, 56), Vector3(88.6, 0, 20), 0.35, ["car_black", "lorry_open"]]],
		"walls": [[Rect2(-80, -110, 224, 190), 46, ["coal_sacks", "bins", "crate_stack", "bicycle", "bicycle", "handcart"]]],
		"cafes": 2, "scaffolds": 2, "laundry": 18,
		"flocks": [[Rect2(104, 24, 32, 30), 1], [Rect2(-22, 50, 44, 28), 1]],
		"rows": [[Vector3(28, 0, 63.2), Vector3(140, 0, 63.2), ["poplar"], 7.0, 0.9], [Vector3(-70, 0, 55), Vector3(-30, 0, 55), ["tree_dead", "tree_yellow"], 11.0, 0.9]],
		"spots": [["tree", Vector3(108, 0, 28)], ["tree_yellow", Vector3(132, 0, 50)], ["tree", Vector3(131, 0, 29)], ["tree_dead", Vector3(-20, 0, 74)],
			["tree_yellow", Vector3(20, 0, 75)]],
		"bushes": [[Rect2(-68, 22, 38, 34), 6, ["bush_c"]], [Rect2(-64, -140, 136, 36), 14, ["bush_c", "bush_c", "bush_b"]],
			[Rect2(92, -88, 32, 52), 7, ["bush_c"]], [Rect2(100, 20, 40, 40), 9, ["bush_a", "bush_b"]], [Rect2(-24, 48, 48, 32), 7, ["bush_b", "bush_c"]],
			[Rect2(30, -10, 42, 38), 6, ["bush_c"]]],
	}
	backdrop({"seed": 1931, "n": "industry", "w": "industry", "e": "houses", "s": "houses", "far": "industry",
		"hills": 0.6, "ground": ["cobblestone", "setts_dark", Color.WHITE],
		"vistas": {"n": ["works_headframe"], "w": ["", "works_gasholder"], "s": ["church_c", "land_townhall"], "e": ["", "works_conveyor"]},
		"land": [["works_cooling", 238, -62, 0.0], ["works_cooling", 262, -118, 0.0], ["works_cooling", 226, -168, 0.0],
			["works_furnace", -164, -44, 90.0, 1.1], ["works_furnace", -10, -232, 0.0, 1.2]]})


func _f_ground() -> void:
	soil = {"dirt": 0.7, "dirt_tint": Color(0.68, 0.63, 0.59), "moss": 0.1}   # soot and cinders
	ground(bounds.grow(60.0), 0.0, "cobblestone", "setts_dark")   # sooty setts of the works district
	for s in F_STREETS:
		ground(s, 0.03 + (0.004 if s.size.y > s.size.x else 0.0), "asphalt", "asphalt", Color(0.92, 0.9, 0.88))
	for i in [2, 4, 5, 6, 9]:
		ground(F_OPEN[i], 0.05, "gravel", "stones")
	ground(F_OPEN[3], 0.05, "cobblestone", "setts", Color(0.85, 0.78, 0.7))   # worn setts before the works gate
	ground(F_OPEN[10], 0.05, "dirt", "earth", Color(1.08, 0.8, 0.68))      # red ore dust
	ground(F_OPEN[13], 0.05, "gravel", "gravel", Color(0.42, 0.4, 0.39))    # coke breeze
	ground(F_OPEN[14], 0.05, "cobblestone", "setts_fan", Color(0.8, 0.75, 0.7))
	surface_remap = {"concrete": "gravel"}   # footsteps: the works' concrete lies under cinders and slag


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
	l.add_to_group("glint")
	var t := l.create_tween().set_loops()
	t.tween_property(l, "light_energy", 3.0, 0.4)
	t.tween_property(l, "light_energy", 4.5, 0.6)
	if glow:
		glow.set_meta("furnace_glow", true)
	for p in [Vector3(-22, 0, -70), Vector3(22, 0, -70), Vector3(-72, 0, 66), Vector3(70, 0, -70), Vector3(-72, 0, -64)]:
		_stack(p)
	# halls facing their yards
	add_building("factory_hall", Vector3(-49, 0, 66), 180.0)     # Rolling Mill
	add_building("factory_hall", Vector3(-49, 0, -63), 0.0)      # Casting Shop
	add_building("factory_hall", Vector3(55, 0, 40), 180.0)      # Rail Yard sheds
	add_building("factory_hall", Vector3(62, 0, -62), 0.0)
	# sandbags, booths and watchtowers of the three occupied workshops
	_base_decor({"pos": MILL, "kind": "camp"})
	_base_decor({"pos": CAST, "kind": "checkpoint"})
	_base_decor({"pos": YARD, "kind": "barracks"})
	_base_decor({"pos": COKE, "kind": "checkpoint"})
	_base_decor({"pos": ORE, "kind": "barracks"})
	_base_decor({"pos": QUARTER, "kind": "camp"})


## A factory chimney with its plume (the city fill keeps clear of it).
func _stack(p: Vector3) -> void:
	place("smokestack", p, 0.0)
	_smoke_plume(p + Vector3(0, 27, 0))
	_footprints.append(Rect2(p.x - 2.5, p.z - 2.5, 5, 5))


## A column of dark smoke from a chimney.
func _smoke_plume(top: Vector3) -> void:
	var p := CPUParticles3D.new()
	p.amount = 26
	p.lifetime = 9.0
	p.preprocess = 9.0
	p.mesh = FxAssets.quad("smoke_far", 3.5)
	p.angle_max = 360.0
	p.anim_offset_max = 1.0
	p.draw_order = CPUParticles3D.DRAW_ORDER_VIEW_DEPTH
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
	var x := bounds.position.x + 2.0
	while x < bounds.end.x:
		for z in [6.0, 12.0]:
			place("rail_track", Vector3(x + 6.0, 0, z), 0.0, false)
		x += 12.0
	for z in [6.0, 12.0]:
		surface(Rect2(bounds.position.x, z - 1.0, bounds.size.x, 2.0), "metal")   # footsteps ring on the rails
	# wagons standing on the tracks give cover (gaps left for the roads)
	for w in [[Vector3(-56, 0, 6), 0.0], [Vector3(-40, 0, 12), 0.0], [Vector3(44, 0, 6), 0.0], [Vector3(46, 0, 12), 0.0],
			[Vector3(62, 0, 6), 0.0], [Vector3(-68, 0, 12), 0.0], [Vector3(104, 0, 12), 0.0],
			[Vector3(132, 0, 6), 0.0], [Vector3(116, 0, 6), 0.0]]:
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


## North: the Ore Yard, the works' big courtyard behind the furnace - heaps of ore and coal, a siding of
## loaded wagons across it, an ore bridge (pipe racks on legs) and the stores along its north side. The
## Directorate's garrison barracks hold its middle; the relief columns come down the coke road and the
## north road into it.
func _f_ore_yard() -> void:
	var r: Rect2 = F_OPEN[10]
	# a siding across the yard with a gap in the middle for the works road
	var x := r.position.x + 2.0
	while x < r.end.x - 4.0:
		if absf(x + 6.0 - ORE.x) > 14.0:
			place("rail_track", Vector3(x + 6.0, 0, -134), 0.0, false)
		x += 12.0
	surface(Rect2(r.position.x, -135.0, r.size.x, 2.0), "metal")
	for w in [-52.0, -36.0, 40.0, 58.0]:
		place("rail_wagon", Vector3(w, 0, -134), 0.0)
	# ore heaps and coal in rows, the ore bridge between them
	for h in [[Vector3(-50, 0, -116), 0.0], [Vector3(-40, 0, -112), 40.0], [Vector3(-26, 0, -124), 80.0],
			[Vector3(34, 0, -116), 20.0], [Vector3(46, 0, -127), 70.0], [Vector3(60, 0, -112), 0.0]]:
		place("coal_pile", h[0], h[1])
	for p in [Vector3(-34, 0, -118), Vector3(52, 0, -118)]:
		place("pipe_rack", p, 0.0)
	for c in [["steel_beams", Vector3(-58, 0, -128), 0.0], ["steel_beams", Vector3(-18, 0, -110), 90.0],
			["crate", Vector3(24, 0, -128), 10.0], ["crate", Vector3(25.2, 0, -129), 40.0],
			["barricade", Vector3(-12, 0, -100), 0.0], ["barricade", Vector3(20, 0, -100), 0.0],
			["car_wreck", Vector3(66, 0, -128), 75.0], ["rubble", Vector3(-62, 0, -102), 0.0]]:
		place(c[0], c[1], c[2])
	for p in [Vector3(-64, 0, -142), Vector3(70, 0, -142)]:
		_stack(p)
	barrel_spots.append_array([Vector3(-30, 0, -106), Vector3(30, 0, -132), Vector3(12, 0, -108)])
	add_speaker(Vector3(-10.5, 0, -88), 90.0)
	add_speaker(Vector3(66, 0, -106), 180.0)
	for p in [Vector3(-44, 0, -103.5), Vector3(-8, 0, -103.5), Vector3(28, 0, -103.5), Vector3(62, 0, -103.5)]:
		add_lamp(p, 180.0, int(p.x) % 2 == 0)


## North-east: the Coke Ovens - a battery of ovens (a long hall) with quench towers and coal bunkers, on a
## yard black with coke breeze, between the coke road and the eastern edge of the works.
func _f_coke() -> void:
	add_building("factory_hall", Vector3(133, 0, -62), -90.0)    # the oven battery
	add_building("factory_hall", Vector3(106, 0, -120), 0.0)    # the coal bunker hall
	for p in [Vector3(136, 0, -94), Vector3(136, 0, -30)]:
		_stack(p)
	for c in [["coal_pile", Vector3(98, 0, -82), 30.0], ["coal_pile", Vector3(98, 0, -44), 70.0],
			["pipe_rack", Vector3(108, 0, -86), 0.0], ["pipe_rack", Vector3(118, 0, -40), 0.0],
			["steel_beams", Vector3(120, 0, -70), 90.0], ["crate", Vector3(94, 0, -60), 15.0],
			["barricade", Vector3(85, 0, -36), 0.0], ["hedgehog", Vector3(86, 0, -92), 30.0],
			["rail_wagon", Vector3(85, 0, -122), 90.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(96, 0, -70), Vector3(118, 0, -52)])
	add_speaker(Vector3(91, 0, -62), -90.0)
	for z in [-120.0, -80.0, -40.0, 30.0, 76.0]:
		add_lamp(Vector3(89.4, 0, z), -90.0, int(z) % 80 == 0)
	_banner(Vector3(124 - 0.2, 7.5, -62), -90.0, false)


## South-east: the Workers' Quarter - the company's barracks of brick houses round a square where the
## overseers hold roll call; the city fill puts up the houses.
func _f_quarter() -> void:
	for c in [["bench", Vector3(108, 0, 50), 0.0], ["bench", Vector3(132, 0, 28), 180.0],
			["crate", Vector3(110, 0, 27), 20.0], ["car_wreck", Vector3(60, 0, 67), 100.0],
			["rubble", Vector3(98, 0, 67), 0.0], ["sandbags", Vector3(112, 0, 58), 90.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(132, 0, 50), Vector3(70, 0, 66)])
	add_speaker(Vector3(104.6, 0, 39), 90.0)
	for x in [40.0, 72.0, 104.0, 136.0]:
		add_lamp(Vector3(x, 0, 62.6), 0.0, int(x) % 64 == 40)


func _f_street() -> void:
	var z := -60.0
	var i := 0
	while z < 74.0:
		if z < 0.0 or z > 18.0:
			for side in [-1.0, 1.0]:
				add_lamp(Vector3(side * 9.2, 0, z), -90.0 * side, i % 2 == 0 and side > 0)
		z += 16.0
		i += 1
