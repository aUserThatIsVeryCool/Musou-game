class_name RadioLevel
extends Level
## Stage 3 map: the Boulevard of Unity at dusk. The hero starts on the market square in the south and
## fights up the boulevard to Radio Kaldor, the broadcasting house on the plaza in the north. A tram
## street crosses the boulevard (the Directorate's armoured tram runs up and down it); the two relay
## stations stand in yards off the cross streets (west on the tram street, east on the north street).
## Further out: the Old Arcades (south-west, a square of market stalls under the arcades), the Press House
## (north-west, where the regime prints its papers), the Tram Depot (east) and, behind the broadcasting
## house across the ring road, the Mast Field - the antenna field the Iron Guard storms over while the
## broadcast runs. The boulevard is lined with propaganda billboards, loudspeakers, kiosks - and
## townsfolk who have come out to see what happens.

const BOUNDS_R := Rect2(-124, -136, 248, 216)   # x -124..124, z -136..80
const RADIO_HOUSE := Vector3(0, 0, -68)
const TRANSMIT := Vector3(0, 0, -54)        # in front of the broadcasting house doors
const MAST := Vector3(27, 0, -70)
const RELAY_W := Vector3(-46, 0, 10)
const RELAY_E := Vector3(46, 0, -28)
const PRESS := Vector3(-96, 0, -57)
const DEPOT := Vector3(99, 0, 34)
const ARCADES := Vector3(-92, 0, 48)
const MAST_FIELD := Rect2(-64, -132, 128, 44)
const TRAM_Z := 10.0        # the armoured tram's track on the tram street
const BILLBOARDS := [
	[Vector3(-11.4, 0, 32), 90.0], [Vector3(11.4, 0, 26), -90.0], [Vector3(-11.4, 0, -12), 90.0],
	[Vector3(11.4, 0, -16), -90.0], [Vector3(-20, 0, 46.6), 0.0], [Vector3(20, 0, 46.6), 0.0],
	[Vector3(-30, 0, -41), 0.0], [Vector3(-38, 0, 27), 180.0],
]

const R_OPEN := [
	Rect2(-12, -40, 24, 120),       # 0 Boulevard of Unity (south-north)
	Rect2(-36, -80, 72, 40),        # 1 radio plaza
	Rect2(-124, 0, 248, 14),        # 2 tram street (west-east)
	Rect2(-124, -34, 248, 12),      # 3 north street (west-east)
	Rect2(-30, 46, 60, 30),         # 4 market square (start)
	Rect2(-66, -8, 40, 36),         # 5 west relay yard
	Rect2(26, -46, 40, 36),         # 6 east relay yard
	Rect2(-34, -34, 10, 48),        # 7 west lane
	Rect2(24, 14, 10, 40),          # 8 east lane
	Rect2(-124, -88, 248, 8),       # 9 ring road (behind the plaza)
	MAST_FIELD,                     # 10 the Mast Field
	Rect2(-118, -80, 44, 46),       # 11 Press House yard
	Rect2(78, 14, 46, 40),          # 12 Tram Depot yard
	Rect2(-124, 30, 56, 36),        # 13 the Old Arcades square
	Rect2(-68, 50, 38, 8),          # 14 arcade lane (to the market square)
	Rect2(74, -88, 8, 88),          # 15 mast road (ring road - tram street, east)
	Rect2(34, 40, 44, 8),           # 16 depot lane
]
const R_STREETS := [Rect2(-12, -40, 24, 120), Rect2(-124, 0, 248, 14), Rect2(-124, -34, 248, 12),
	Rect2(-34, -34, 10, 48), Rect2(24, 14, 10, 40), Rect2(-124, -88, 248, 8), Rect2(-68, 50, 38, 8),
	Rect2(74, -88, 8, 88), Rect2(34, 40, 44, 8)]


func build() -> void:
	_init_world_rect(BOUNDS_R, 1967)
	steps = false
	streets = R_STREETS
	open_rects = R_OPEN
	facing_rects = R_STREETS + [R_OPEN[1], R_OPEN[4], R_OPEN[5], R_OPEN[6], R_OPEN[10], R_OPEN[11], R_OPEN[12],
		R_OPEN[13]]
	fill_names = ["bld_block_a", "bld_block_b", "bld_block_c", "bld_house_a", "bld_house_b", "bld_shop", "bld_shop"]
	fill_zones = [
		[Rect2(-124, 14, 94, 66), ["bld_shop", "bld_house_a", "bld_shop", "bld_house_b", "bld_block_c"],
			["bld_shop", "bld_house_c", "bld_shop"]],
		[Rect2(-124, -136, 248, 48), ["bld_block_c", "bld_block_a", "bld_house_b"], ["bld_house_b", "bld_house_c"]],
	]
	player_start = Vector3(0, 0, 70)
	slogans = [8, 8, 2, 4, 5]
	spawns = [Vector3(-120, 0, 7), Vector3(120, 0, 7), Vector3(-120, 0, -28), Vector3(120, 0, -28),
		Vector3(-120, 0, -84), Vector3(120, 0, -84), Vector3(-40, 0, -130), Vector3(40, 0, -130),
		Vector3(-120, 0, 48), Vector3(78, 0, -60), Vector3(-32, 0, -76), Vector3(34, 0, -50), Vector3(-29, 0, 30)]
	map_areas = [[R_OPEN[1], Color(0.3, 0.22, 0.2, 0.8)], [R_OPEN[4], Color(0.32, 0.3, 0.26, 0.8)],
		[R_OPEN[5], Color(0.3, 0.26, 0.22, 0.85)], [R_OPEN[6], Color(0.3, 0.26, 0.22, 0.85)],
		[R_OPEN[10], Color(0.2, 0.24, 0.18, 0.85)], [R_OPEN[11], Color(0.3, 0.26, 0.22, 0.85)],
		[R_OPEN[12], Color(0.28, 0.26, 0.24, 0.85)], [R_OPEN[13], Color(0.33, 0.27, 0.2, 0.85)]]
	_r_ground()
	_r_radio()
	_r_relays()
	_r_boulevard()
	_r_trams()
	_r_mast_field()
	_r_press()
	_r_depot()
	_r_arcades()
	_fill_city()
	_r_lamps()
	_bounds()
	keep_open.append(Rect2(-6, -58, 12, 134))        # the middle of the boulevard
	keep_open.append(Rect2(-124, 8, 248, 4))         # the armoured tram's track
	life = {
		"pieces": [
			["monument_voice", Vector3(0, 0, -20), 0.0, true], ["metro_entrance", Vector3(20, 0, 71), -90.0], ["metro_entrance", Vector3(-20, 0, -4), 90.0],
			["street_clock", Vector3(-13.6, 0, 44.6), 0.0], ["street_clock", Vector3(14, 0, -36), 0.0], ["ad_column", Vector3(13.4, 0, 48), 0.0], ["ad_column", Vector3(-13.4, 0, 68), 30.0],
			["ad_column", Vector3(-28, 0, -44), 0.0], ["ad_column", Vector3(28, 0, -54), 40.0], ["ad_column", Vector3(-72, 0, 2.2), 0.0], ["ad_column", Vector3(88, 0, -34.6), 0.0],
			["planter", Vector3(-13, 0, -45), 0.0], ["planter", Vector3(13, 0, -45), 0.0], ["planter", Vector3(-20, 0, -56), 0.0], ["planter", Vector3(20, 0, -56), 0.0],
			["planter", Vector3(-7, 0, 66), 0.0], ["planter", Vector3(7, 0, 66), 0.0], ["post_box", Vector3(13, 0, 15.4), -90.0], ["post_box", Vector3(-13, 0, -35), 90.0],
			["lorry_army", Vector3(-46, 0, -110), 20.0], ["lorry_army", Vector3(30, 0, -100), 90.0], ["lorry_army", Vector3(-26, 0, -62), 0.0], ["lorry_army", Vector3(-88, 0, -58), 0.0],
			["lorry_open", Vector3(-102, 0, -58), 90.0], ["lorry_open", Vector3(92, 0, 44), 0.0], ["handcart", Vector3(-88, 0, 52), 60.0], ["handcart", Vector3(-104, 0, 46), 200.0],
			["handcart", Vector3(24, 0, 60), 120.0], ["crate_stack", Vector3(-84, 0, -74), 0.0], ["crate_stack", Vector3(88, 0, 34), 90.0], ["crate_stack", Vector3(44, 0, -106), 30.0],
			["bins", Vector3(-80, 0, 34.4), 0.0], ["street_pump", Vector3(-92, 0, 44), 0.0],
		],
		"tram": [[Vector3(-108, 0, 7), Vector3(108, 0, 7), 0.0, 24.0, true]],
		"wires": [[Vector3(-120, 0, -79.4), Vector3(120, 0, -79.4), 24.0], [Vector3(83, 0, -72), Vector3(83, 0, -4), 20.0], [Vector3(-34.6, 0, -18), Vector3(-34.6, 0, -2), 16.0],
			[Vector3(36, 0, 48.6), Vector3(76, 0, 48.6), 20.0]],
		"cars": [[Vector3(-122, 0, -32.4), Vector3(-38, 0, -32.4), 0.5], [Vector3(122, 0, -25.4), Vector3(86, 0, -25.4), 0.5], [Vector3(-8.2, 0, 72), Vector3(-8.2, 0, 16), 0.42],
			[Vector3(8.2, 0, -2), Vector3(8.2, 0, 72), 0.36], [Vector3(-122, 0, -81.6), Vector3(-40, 0, -81.6), 0.35], [Vector3(122, 0, -81.6), Vector3(86, 0, -81.6), 0.35],
			[Vector3(25.6, 0, 18), Vector3(25.6, 0, 50), 0.4]],
		"walls": [[Rect2(-124, -84, 248, 82), 30, ["bins", "bicycle", "bicycle", "crate_stack", "bins"]], [Rect2(-124, 14, 248, 66), 34, ["bins", "bicycle", "bicycle", "handcart", "coal_sacks", "crate_stack"]]],
		"cafes": 8, "scaffolds": 3, "laundry": 18,
		"flocks": [[Rect2(-26, 48, 52, 26), 2], [Rect2(-30, -57, 60, 16), 1], [Rect2(-118, 34, 46, 28), 1], [Rect2(-56, -132, 112, 38), 2]],
		"rows": [[Vector3(-10.6, 0, 74), Vector3(-10.6, 0, -34), ["tree_c"], 9.0], [Vector3(10.6, 0, 74), Vector3(10.6, 0, -34), ["tree_c"], 9.0],
			[Vector3(-120, 0, -86.8), Vector3(120, 0, -86.8), ["poplar", "poplar", "tree"], 12.0],
			[Vector3(-120, 0, -23.4), Vector3(-40, 0, -23.4), ["tree_c", "tree_yellow"], 12.0], [Vector3(40, 0, -23.4), Vector3(120, 0, -23.4), ["tree_c", "tree_yellow"], 12.0]],
		"spots": [["tree_b", Vector3(-26, 0, 72)], ["tree", Vector3(26, 0, 72)], ["tree_yellow", Vector3(26, 0, 50)], ["tree_b", Vector3(-118, 0, 35)],
			["tree", Vector3(-74, 0, 61)], ["tree_b", Vector3(-117, 0, 61)]],
		"bushes": [[MAST_FIELD, 22, ["bush_a", "bush_b", "bush_c"]], [Rect2(-124, 30, 56, 36), 8, ["bush_b"]], [Rect2(-118, -80, 44, 46), 6, ["bush_c"]],
			[Rect2(78, 14, 46, 40), 7, ["bush_c"]], [Rect2(-30, 46, 60, 30), 6, ["bush_b"]]],
	}
	backdrop({"seed": 1967, "n": "houses", "s": "city", "w": "city", "e": "city", "far": "city", "far_n": "town",
		"hills": 1.2, "ground": ["cobblestone", "setts", Color(0.92, 0.9, 0.88)],
		"vistas": {"s": ["land_dome"], "w": ["church_c", "land_townhall", "tower_b"], "e": ["tower_a", "church_b"]},
		"land": [["land_cathedral", 214, -96, -90.0], ["land_castle", -60, -300, 0.0, 1.1]]})


func _r_ground() -> void:
	soil = {"dirt": 0.5, "dirt_tint": Color(0.8, 0.76, 0.72), "moss": 0.3}
	ground(bounds.grow(60.0), 0.0, "cobblestone", "setts", Color(0.92, 0.9, 0.88))
	for s in R_STREETS:
		ground(s, 0.03 + (0.004 if s.size.y > s.size.x else 0.0), "asphalt", "asphalt")
	ground(R_OPEN[1], 0.05, "plaza_tiles", "slabs_square", Color(1.0, 0.97, 0.92))
	ground(R_OPEN[4], 0.05, "cobblestone", "setts_fan")
	for i in [5, 6, 11, 12]:
		ground(R_OPEN[i], 0.05, "gravel", "gravel", Color(0.86, 0.82, 0.78))
	ground(R_OPEN[10], 0.05, "dirt", "grass", Color(1.05, 1.16, 0.95))          # the mast field's trampled grass
	ground(R_OPEN[13], 0.05, "cobblestone", "setts_fan", Color(1.0, 0.95, 0.88))
	# the boulevard's central strip of paving
	ground(Rect2(-2.5, -40, 5, 86), 0.06, "concrete", "slabs", Color(0.96, 0.93, 0.88))


## The broadcasting house, its mast and the sandbagged plaza in front of it.
func _r_radio() -> void:
	add_building("radio_house", RADIO_HOUSE, 0.0)
	_banner(RADIO_HOUSE + Vector3(-12, 9, prop_size("radio_house").z * 0.5 + 0.25), 0.0, false)
	_banner(RADIO_HOUSE + Vector3(12, 9, prop_size("radio_house").z * 0.5 + 0.25), 0.0, false)
	var sign_light := OmniLight3D.new()
	sign_light.light_color = Color(1.0, 0.35, 0.25)
	sign_light.light_energy = 2.0
	sign_light.omni_range = 16.0
	sign_light.position = RADIO_HOUSE + Vector3(0, 12, prop_size("radio_house").z * 0.5 + 3.0)
	add_child(sign_light)
	lamp_lights.append(sign_light)
	place("radio_mast", MAST, 0.0)
	_mast_beacon(MAST + Vector3(0, prop_size("radio_mast").y + 0.5, 0))
	for p in [[Vector3(-8, 0, -46), 0.0], [Vector3(8, 0, -46), 0.0], [Vector3(-16, 0, -52), 90.0],
			[Vector3(16, 0, -52), 90.0]]:
		place("sandbags", p[0], p[1])
	for p in [Vector3(-22, 0, -48), Vector3(22, 0, -48), Vector3(-30, 0, -66)]:
		place("hedgehog", p, randf_range(0, 90))
	place("crate", Vector3(-26, 0, -58), 15.0)
	place("crate", Vector3(-27.2, 0, -57.4), 40.0)
	place("apc", Vector3(30, 0, -54), 180.0)
	barrel_spots.append_array([Vector3(-24, 0, -62), Vector3(20, 0, -44)])


func _mast_beacon(at: Vector3) -> void:
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.15, 0.1)
	l.light_energy = 3.0
	l.omni_range = 12.0
	l.position = at
	add_child(l)
	var t := l.create_tween().set_loops()
	t.tween_property(l, "light_energy", 0.2, 0.6)
	t.tween_property(l, "light_energy", 3.0, 0.6)


## The two relay stations, held like outposts (Outpost spawns the garrison and the flag).
func _r_relays() -> void:
	for r in [[RELAY_W, "checkpoint"], [RELAY_E, "camp"]]:
		var p: Vector3 = r[0]
		var sx := -1.0 if p.x < 0 else 1.0
		_base_decor({"pos": p, "kind": r[1]})
		place("relay_station", p + Vector3(sx * 5, 0, 6 if sx < 0 else 3), -90.0 * sx)   # west: clear of the tram track
	_base_decor({"pos": PRESS, "kind": "checkpoint"})
	_base_decor({"pos": DEPOT, "kind": "barracks"})
	_base_decor({"pos": ARCADES, "kind": "camp"})
	# a small aerial next to each relay (scaled-down mast)
	for p in [RELAY_W + Vector3(-15, 0, 5), RELAY_E + Vector3(15, 0, 0)]:
		var m := place("radio_mast", p, 0.0, false)
		m.scale = Vector3(0.45, 0.45, 0.45)
		add_box(p, 0.0, Vector3(0, 4, 0), Vector3(1.4, 8, 1.4))


## Billboards, loudspeakers, kiosks, benches and a fountain along the boulevard.
func _r_boulevard() -> void:
	for b in BILLBOARDS:
		Destructible.create(self, "billboard", "billboard", b[0], b[1], 260.0)
	add_speaker(Vector3(-10.8, 0, 44), 90.0)
	add_speaker(Vector3(10.8, 0, 18), -90.0)
	add_speaker(Vector3(-10.8, 0, -4), 90.0)
	add_speaker(Vector3(10.8, 0, -36), -90.0)
	add_speaker(Vector3(-34, 0, -60), 90.0)
	add_speaker(Vector3(34, 0, -64), -90.0)
	add_speaker(Vector3(-62, 0, 16), 90.0)
	for k in [[Vector3(-10.2, 0, 52), 90.0], [Vector3(10.2, 0, 40), -90.0], [Vector3(-10.2, 0, -20), 90.0],
			[Vector3(10.2, 0, -2), -90.0], [Vector3(-26, 0, 62), 45.0], [Vector3(26, 0, 70), -30.0]]:
		place("kiosk", k[0], k[1])
	for b in [[Vector3(-10.5, 0, 22), 90.0], [Vector3(10.5, 0, 34), -90.0], 
			[Vector3(-14, 0, 72), 0.0], [Vector3(14, 0, 72), 0.0]]:
		place("bench", b[0], b[1])
	place("fountain", Vector3(0, 0, 56), 0.0)
	var clutter := [
		["car_wreck", Vector3(-5, 0, 20), 15.0], ["barricade", Vector3(4, 0, 38), 0.0],
		["rubble", Vector3(6, 0, -8), 0.0], ["crate", Vector3(-18, 0, 50), 10.0],
		["crate", Vector3(19, 0, 62), 30.0], ["car_wreck", Vector3(-50, 0, -28), 80.0],
		["car_wreck", Vector3(60, 0, -28), 100.0], ["barricade", Vector3(-4, 0, -26), 0.0],
		["tree_dead", Vector3(-7.5, 0, 28), 0.0], ["tree_dead", Vector3(7.5, 0, 20), 0.0],
		["tree_dead", Vector3(-7.5, 0, -16), 0.0], ["tree_dead", Vector3(7.5, 0, -38), 0.0],
	]
	for c in clutter:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-6, 0, 30), Vector3(5, 0, -12), Vector3(-40, 0, 4), Vector3(40, 0, -20)])
	# regime banners on the boulevard's facades
	for b in buildings:
		if b.name == "radio_house":
			continue
		if absf(b.pos.x) < 30.0 and rng.randf() < 0.5:
			var basis := Basis(Vector3.UP, deg_to_rad(b.rot))
			_banner(b.pos + basis * Vector3(0, minf(b.h - 2.0, 8.0), b.size.y * 0.5 + 0.2), b.rot, false)


## Tram tracks along the tram street, with two trams stopped across them.
func _r_trams() -> void:
	for z in [4.0, TRAM_Z]:   # grooved rails set into the road (StreetDressing lays them)
		tram_lines.append([Vector3(bounds.position.x - 60.0, 0, z), Vector3(bounds.end.x + 60.0, 0, z)])
	place("tram", Vector3(-22, 0, 4), 0.0)
	place("tram", Vector3(36, 0, 4), 0.0)
	place("tram", Vector3(66, 0, 4), 0.0)
	# the armoured tram runs between the west relay yard and the depot (it stops once the depot falls)
	var t := ArmouredTrain.new()
	t.name = "ArmouredTram"
	add_child(t)
	t.setup_tram(self, TRAM_Z, -24.0, 120.0, 2)
	train = t


## North: the Mast Field behind the broadcasting house - aerial masts on concrete feet, transformer huts,
## sandbagged positions and wire; while the broadcast runs the Iron Guard comes across it.
func _r_mast_field() -> void:
	var r: Rect2 = R_OPEN[10]
	for m in [Vector3(-42, 0, -112), Vector3(42, 0, -112), Vector3(0, 0, -126)]:
		place("radio_mast", m, 0.0)
		_mast_beacon(m + Vector3(0, prop_size("radio_mast").y + 0.5, 0))
	for h in [[Vector3(-22, 0, -120), 0.0], [Vector3(22, 0, -120), 0.0], [Vector3(-54, 0, -98), 90.0],
			[Vector3(54, 0, -98), -90.0]]:
		place("relay_station", h[0], h[1])
	for f in [[Vector3(-30, 0, -104), 0.0], [Vector3(30, 0, -104), 0.0], [Vector3(-12, 0, -116), 90.0],
			[Vector3(12, 0, -116), 90.0], [Vector3(-48, 0, -124), 0.0], [Vector3(48, 0, -124), 0.0]]:
		place("barbed_fence", f[0], f[1])
	for c in [["sandbags", Vector3(-8, 0, -96), 0.0], ["sandbags", Vector3(8, 0, -96), 0.0],
			["sandbags", Vector3(-36, 0, -92), 0.0], ["sandbags", Vector3(36, 0, -92), 0.0],
			["hedgehog", Vector3(-20, 0, -92), 20.0], ["hedgehog", Vector3(20, 0, -92), 70.0],
			["apc", Vector3(-58, 0, -116), 0.0], ["crate", Vector3(58, 0, -114), 10.0],
			["crate", Vector3(59.2, 0, -113), 35.0], ["booth", Vector3(0, 0, -102), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-26, 0, -98), Vector3(26, 0, -128)])
	add_speaker(Vector3(-62.6, 0, -110), 90.0)
	add_speaker(Vector3(62.6, 0, -106), -90.0)
	for x in [-48.0, -16.0, 16.0, 48.0]:
		add_lamp(Vector3(x, 0, -88.6), 0.0, int(x) % 32 == 16)


## North-west: the Press House - the printing hall where the regime's papers come off the presses, with
## its loading yard of paper bales and delivery vans, off the ring road.
func _r_press() -> void:
	add_building("factory_hall", Vector3(-94, 0, -112), 0.0)
	for c in [["crate", Vector3(-112, 0, -72), 0.0], ["crate", Vector3(-111, 0, -70.8), 30.0],
			["crate", Vector3(-77, 0, -37), 10.0], ["car_wreck", Vector3(-110, 0, -40), 90.0],
			["steel_beams", Vector3(-80, 0, -74), 0.0], ["kiosk", Vector3(-116, 0, -36), 0.0]]:
		place(c[0], c[1], c[2])
	for b in [[Vector3(-118.6, 0, -50), 90.0], [Vector3(-100, 0, -79.4), 0.0]]:
		Destructible.create(self, "billboard", "billboard", b[0], b[1], 260.0)
	barrel_spots.append_array([Vector3(-104, 0, -44), Vector3(-84, 0, -66)])
	add_speaker(Vector3(-74.6, 0, -60), -90.0)
	_banner(Vector3(-94, 7.5, -103 + 0.2), 0.0, false)


## East: the Tram Depot - a yard of tracks and parked trams in front of the depot shed.
func _r_depot() -> void:
	add_building("factory_hall", Vector3(101, 0, 66), 180.0)
	for z in [22.0, 30.0, 52.0]:
		var x := 82.0
		while x < 120.0:
			place("rail_track", Vector3(x + 6.0, 0, z), 0.0, false)
			x += 12.0
	place("tram", Vector3(100, 0, 52), 0.0)
	place("tram", Vector3(116, 0, 30), 0.0)
	for c in [["crate", Vector3(82, 0, 50), 0.0], ["barricade", Vector3(78.6, 0, 34), 90.0],
			["steel_beams", Vector3(120, 0, 18), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(84, 0, 38), Vector3(118, 0, 52)])
	add_speaker(Vector3(78.6, 0, 26), 90.0)
	_banner(Vector3(101, 7.5, 57 - 0.2), 180.0, false)


## South-west: the Old Arcades - a square of market stalls in front of the arcaded shops.
func _r_arcades() -> void:
	var stall := _have("market_stall", "kiosk")
	var r: Rect2 = R_OPEN[13]
	for x in range(-120, -72, 6):
		place(stall, Vector3(x, 0, r.position.y + 2.2), 0.0)
		if absf(x - ARCADES.x) > 8:
			place(stall, Vector3(x, 0, r.end.y - 2.2), 180.0)
	for k in [[Vector3(-70, 0, 34), 0.0], [Vector3(-122, 0, 60), 0.0]]:
		place("kiosk", k[0], k[1])
	for c in [["crate", Vector3(-110, 0, 40), 15.0], ["crate", Vector3(-109, 0, 41.2), 40.0],
			["car_wreck", Vector3(-48, 0, 54), 80.0], ["bench", Vector3(-60, 0, 49.4), 0.0]]:
		place(c[0], c[1], c[2])
	barrel_spots.append_array([Vector3(-76, 0, 60), Vector3(-116, 0, 36)])
	add_speaker(Vector3(-67.4, 0, 40), -90.0)
	for x in [-112.0, -84.0]:
		add_lamp(Vector3(x, 0, 65.4), 180.0, int(x) % 56 == 0)


func _r_lamps() -> void:
	var z := -36.0
	var i := 0
	while z < 46.0:
		if not (z > -2.0 and z < 16.0) and not (z > -36.0 and z < -20.0):
			for side in [-1.0, 1.0]:
				add_lamp(Vector3(side * 9.4, 0, z), -90.0 * side, i % 2 == 0 and side > 0)
		z += 12.0
		i += 1
	for p in [[Vector3(-28, 0, 74), 0.0], [Vector3(28, 0, 48), 180.0], [Vector3(-34, 0, -44), 90.0],
			[Vector3(34, 0, -44), -90.0]]:
		add_lamp(p[0], p[1], true)
