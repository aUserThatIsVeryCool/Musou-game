class_name TrainingLevel
extends Level
## The training yard: the walled courtyard of an old brickworks where the underground drills its fighters.
## A row of straw dummies along the north wall, a sparring ring of sandbags in the middle, the rebels'
## tents and cook fire on the west side, the quartermaster's crates and racks on the east side, and the
## closed works gate behind the hero. The kilns' chimneys and the works' sheds stand past the walls.

const BOUNDS_T := Rect2(-40, -40, 80, 80)
const START := Vector3(0, 0, 16)
const RING := Rect2(-15, -16, 30, 26)            # the sparring ring (where called-up soldiers appear)
const DUMMIES := [Vector3(-16, 0, -26), Vector3(-8, 0, -27), Vector3(0, 0, -27.5), Vector3(8, 0, -27),
	Vector3(16, 0, -26)]
const T_OPEN := [Rect2(-38, -38, 76, 76)]
const NEST := Vector3(27, 0, -3)                  # the machine-gun nest by the stores, covering the ring
const NEST_YAW := -90.0


func build() -> void:
	_init_world_rect(BOUNDS_T, 1905)
	steps = false
	streets = []
	open_rects = T_OPEN
	facing_rects = T_OPEN
	player_start = START
	spawns = [Vector3(0, 0, 30), Vector3(-30, 0, 0), Vector3(30, 0, 0)]
	map_areas = [[RING, Color(0.36, 0.3, 0.25, 0.85)], [Rect2(-22, -34, 44, 12), Color(0.42, 0.36, 0.22, 0.8)],
		[Rect2(-38, -14, 16, 34), Color(0.25, 0.3, 0.22, 0.8)], [Rect2(22, -14, 16, 34), Color(0.3, 0.27, 0.24, 0.8)]]
	_t_ground()
	_t_walls()
	_t_dummy_line()
	_t_ring()
	_t_camp()
	_t_stores()
	_t_outside()
	_bounds()
	keep_open.append(RING.grow(3.0))                  # the ring, the hero's way to the dummies and the machine gun's lane
	keep_open.append(Rect2(-22, -33, 44, 60))
	keep_open.append(Rect2(12, -9, 18, 12))
	life = {
		"pieces": [["lorry_open", Vector3(25, 0, 15), 205.0], ["lorry_army", Vector3(-30, 0, 22), 75.0], ["crate_stack", Vector3(35.4, 0, -15), -90.0], ["crate_stack", Vector3(35.4, 0, -20), -90.0],
			["coal_sacks", Vector3(24, 0, 24), 180.0], ["handcart", Vector3(-25, 0, 27), 60.0], ["street_pump", Vector3(-35, 0, 10), 90.0], ["bins", Vector3(35.8, 0, -4), -90.0],
			["coal_sacks", Vector3(-35.6, 0, -16), 90.0], ["stone_blocks", Vector3(-33.4, 0, -24), 20.0], ["planter", Vector3(-11, 0, 35), 0.0], ["planter", Vector3(11, 0, 35), 0.0]],
		"wires": [[Vector3(-37, 0, -36), Vector3(-37, 0, 36), 18.0], [Vector3(-14, 0, 37), Vector3(-36, 0, 37), 22.0]],
		"bushes": [[Rect2(-38, -38, 76, 76), 16, ["bush_c", "bush_c", "bush_b"]]],
		"flocks": [[Rect2(-20, 20, 40, 15), 1]],
	}
	backdrop({"seed": 1905, "n": "industry", "w": "houses", "e": "houses", "s": "houses", "far": "industry",
		"hills": 0.7, "ground": ["dirt", "earth", Color(1.0, 0.88, 0.78)],
		"clear": [Rect2(-36, -62, 12, 12), Rect2(22, -60, 12, 12)]})


func _t_ground() -> void:
	soil = {"dirt": 0.7, "dirt_tint": Color(1.0, 0.88, 0.78), "moss": 0.25}
	ground(bounds.grow(60.0), 0.0, "dirt", "earth", Color(1.0, 0.88, 0.78))       # brick dust and packed clay
	ground(Rect2(-3, -24, 6, 64), 0.03, "cobblestone", "setts", Color(0.95, 0.88, 0.8))   # the path from the gate
	ground(RING, 0.05, "dirt", "clods", Color(1.42, 1.26, 1.0))          # trampled sand
	ground(Rect2(-22, -34, 44, 12), 0.04, "gravel", "clods", Color(1.1, 1.0, 0.82))     # straw on the dummy line


## Brick walls all round; the works gate (closed) in the south wall behind the hero.
func _t_walls() -> void:
	for x in [-35.0, -25.0, -15.0, -5.0, 5.0, 15.0, 25.0, 35.0]:
		place("wall_brick", Vector3(x, 0, -39.5), 0.0)
	for x in [-35.0, -25.0, -15.0, 15.0, 25.0, 35.0]:
		place("wall_brick", Vector3(x, 0, 39.5), 0.0)
	for z in [-35.0, -25.0, -15.0, -5.0, 5.0, 15.0, 25.0, 35.0]:
		place("wall_brick", Vector3(-39.5, 0, z), 90.0)
		place("wall_brick", Vector3(39.5, 0, z), 90.0)
	place("gate", Vector3(0, 0, 39.5), 0.0)
	add_box(Vector3(0, 0, 39.5), 0.0, Vector3(0, 4, 0), Vector3(10.4, 8, 1.2))   # the closed doors
	for p in [Vector3(-20, 0, 21), Vector3(20, 0, 21), Vector3(-20, 0, -19), Vector3(20, 0, -19)]:
		add_lamp(p, 0.0 if p.z > 0 else 180.0, true)


## The dummies stand in a shallow arc along the north wall; straw bales and racks behind them.
func _t_dummy_line() -> void:
	var bales := _have("straw_bales", "crate")
	var rack := _have("weapon_rack", "barricade")
	for x in [-24.0, 24.0]:
		place(bales, Vector3(x, 0, -31), 90.0)
	place(bales, Vector3(-12, 0, -34), 0.0)
	place(bales, Vector3(12, 0, -34), 0.0)
	place(rack, Vector3(-4, 0, -35.5), 0.0)
	place(rack, Vector3(4, 0, -35.5), 0.0)
	place("crate", Vector3(-30, 0, -34), 15.0)
	place("crate", Vector3(-31.2, 0, -33.4), 40.0)
	place("kiln_round", Vector3(31.5, 0, -31.5), -38.0)        # the old works: a kiln and bricks nobody came to fetch
	place("brick_stack", Vector3(22.0, 0, -36.6), 0.0)
	place("brick_stack", Vector3(36.4, 0, -23.6), 90.0)
	place("brick_stack", Vector3(-22.0, 0, -36.6), 180.0)
	place("flag_rebel", Vector3(-28, 0, -24), 0.0)
	place("flag_rebel", Vector3(25, 0, -26), 0.0)


## The sparring ring: sandbags at the corners, a pair of benches for the ones waiting their turn.
func _t_ring() -> void:
	for sx in [-1.0, 1.0]:
		place("sandbags", Vector3(sx * 16.5, 0, -12), 90.0 * sx)
		place("sandbags", Vector3(sx * 16.5, 0, 6), 90.0 * sx)
	place("bench", Vector3(-19.5, 0, -3), -90.0)   # (the east side is the machine gun's lane)
	place("hedgehog", Vector3(-12, 0, 13), 30.0)
	place("hedgehog", Vector3(12, 0, 13), 60.0)
	barrel_spots.append(Vector3(-17.5, 0, 10))
	barrel_spots.append(Vector3(17.5, 0, -16))


## West: the fighters' tents round a cook fire.
func _t_camp() -> void:
	place("tent", Vector3(-32, 0, -10), 90.0)
	place("tent", Vector3(-32, 0, -3), 90.0)
	place("tent", Vector3(-32, 0, 4), 90.0)
	place("tent", Vector3(-27, 0, 15), 160.0)
	place("campfire", Vector3(-25, 0, 2))
	var fire := OmniLight3D.new()
	fire.light_color = Color(1.0, 0.55, 0.2)
	fire.light_energy = 2.2
	fire.omni_range = 10.0
	fire.position = Vector3(-25, 1.5, 2)
	add_child(fire)
	fire.add_to_group("glint")
	var flick := fire.create_tween().set_loops()
	flick.tween_property(fire, "light_energy", 1.6, 0.17)
	flick.tween_property(fire, "light_energy", 2.5, 0.23)
	place("bench", Vector3(-25, 0, 5.5), 0.0)
	place("bench", Vector3(-25, 0, -1.5), 180.0)
	place("tree_b", Vector3(-33, 0, 31), 20.0)
	place("tree_yellow", Vector3(-33, 0, -33), 140.0)


## East: the quartermaster's booth, a market stall for an armoury table, stacked crates and coal.
func _t_stores() -> void:
	place("booth", Vector3(33, 0, -8), -90.0)
	place("market_stall", Vector3(31, 0, 2), -90.0)
	place("market_stall", Vector3(31, 0, 7), -90.0)
	place("coal_pile", Vector3(32, 0, 22), 10.0)
	place("steel_beams", Vector3(27, 0, 30), 0.0)
	for p in [Vector3(34, 0, 13), Vector3(35.1, 0, 13.6), Vector3(34.5, 1, 13.3), Vector3(26, 0, -30)]:
		place("crate", p, rng.randf_range(0, 90), p.y < 0.5)
	place("car_wreck", Vector3(-30, 0, 28), 75.0)
	place("tree", Vector3(34, 0, 33), 70.0)
	place("flag_rebel", Vector3(-7, 0, 33), 0.0)
	place("flag_rebel", Vector3(7, 0, 33), 0.0)
	paint(5, Vector3(-13.9, 0, -39.27), Vector3.BACK, 5.6, true, 2.2)      # what the fighters wrote on their own walls
	paint(0, Vector3(39.27, 0, -13.8), Vector3.LEFT, 3.4, true, 2.1)
	paint(2, Vector3(16.2, 0, -39.27), Vector3.BACK, 2.6, false, 2.2)
	paint(1, Vector3(-39.27, 0, 8.7), Vector3.RIGHT, 3.6, true, 2.1)


## Past the walls: the brick kilns' chimneys and the works' long shed.
func _t_outside() -> void:
	place("smokestack", Vector3(-30, 0, -56), 0.0)
	place("smokestack", Vector3(28, 0, -54), 0.0)
	_footprints.append(Rect2(-33, -59, 6, 6))
	_footprints.append(Rect2(25, -57, 6, 6))
