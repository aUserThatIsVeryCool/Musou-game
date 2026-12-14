class_name RadioLevel
extends Level
## Stage 3 map: the Boulevard of Unity at dusk. The hero starts on the market square in the south and
## fights up the boulevard to Radio Kaldor, the broadcasting house on the plaza in the north. A tram
## street crosses the boulevard; the two relay stations stand in yards off the cross streets (west on
## the tram street, east on the north street). The boulevard is lined with propaganda billboards,
## loudspeakers, kiosks - and townsfolk who have come out to see what happens.

const H := 80.0
const RADIO_HOUSE := Vector3(0, 0, -68)
const TRANSMIT := Vector3(0, 0, -54)        # in front of the broadcasting house doors
const MAST := Vector3(27, 0, -70)
const RELAY_W := Vector3(-46, 0, 10)
const RELAY_E := Vector3(46, 0, -28)
const BILLBOARDS := [
	[Vector3(-11.4, 0, 32), 90.0], [Vector3(11.4, 0, 26), -90.0], [Vector3(-11.4, 0, -12), 90.0],
	[Vector3(11.4, 0, -16), -90.0], [Vector3(-20, 0, 46.6), 0.0], [Vector3(20, 0, 46.6), 0.0],
	[Vector3(-30, 0, -41), 0.0], [Vector3(-38, 0, 27), 180.0],
]

const R_OPEN := [
	Rect2(-12, -40, 24, 120),       # 0 Boulevard of Unity (south-north)
	Rect2(-36, -80, 72, 40),        # 1 radio plaza
	Rect2(-80, 0, 160, 14),         # 2 tram street (west-east)
	Rect2(-80, -34, 160, 12),       # 3 north street (west-east)
	Rect2(-30, 46, 60, 30),         # 4 market square (start)
	Rect2(-66, -8, 40, 36),         # 5 west relay yard
	Rect2(26, -46, 40, 36),         # 6 east relay yard
	Rect2(-34, -34, 10, 48),        # 7 west lane
	Rect2(24, 14, 10, 40),          # 8 east lane
]
const R_STREETS := [Rect2(-12, -40, 24, 120), Rect2(-80, 0, 160, 14), Rect2(-80, -34, 160, 12),
	Rect2(-34, -34, 10, 48), Rect2(24, 14, 10, 40)]


func build() -> void:
	_init_world(H, 1967)
	steps = false
	streets = R_STREETS
	open_rects = R_OPEN
	facing_rects = R_STREETS + [R_OPEN[1], R_OPEN[4], R_OPEN[5], R_OPEN[6]]
	fill_names = ["bld_block_a", "bld_block_b", "bld_block_c", "bld_house_a", "bld_house_b", "bld_shop", "bld_shop"]
	player_start = Vector3(0, 0, 70)
	spawns = [Vector3(-76, 0, 7), Vector3(76, 0, 7), Vector3(-76, 0, -28), Vector3(76, 0, -28),
		Vector3(-32, 0, -76), Vector3(34, 0, -50), Vector3(-29, 0, 30)]
	map_areas = [[R_OPEN[1], Color(0.3, 0.22, 0.2, 0.8)], [R_OPEN[4], Color(0.32, 0.3, 0.26, 0.8)],
		[R_OPEN[5], Color(0.3, 0.26, 0.22, 0.85)], [R_OPEN[6], Color(0.3, 0.26, 0.22, 0.85)]]
	_r_ground()
	_r_radio()
	_r_relays()
	_r_boulevard()
	_r_trams()
	_fill_city()
	_r_lamps()
	_bounds()


func _r_ground() -> void:
	ground(Rect2(-H - 60, -H - 60, H * 2 + 120, H * 2 + 120), 0.0, "cobblestone", 5.0, Color(0.7, 0.68, 0.66))
	for s in R_STREETS:
		ground(s, 0.03, "asphalt", 6.0, Color(0.85, 0.83, 0.8))
	ground(R_OPEN[1], 0.05, "concrete", 6.0, Color(0.82, 0.8, 0.78))
	ground(R_OPEN[4], 0.05, "cobblestone", 4.0, Color(0.8, 0.76, 0.72))
	for i in [5, 6]:
		ground(R_OPEN[i], 0.05, "gravel", 5.0, Color(0.62, 0.58, 0.54))
	# the boulevard's central strip of paving
	ground(Rect2(-2.5, -40, 5, 86), 0.06, "concrete", 4.0, Color(0.74, 0.72, 0.7))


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
		place("relay_station", p + Vector3(sx * 5, 0, 3), -90.0 * sx)
	# a small aerial next to each relay (scaled-down mast)
	for p in [RELAY_W + Vector3(-15, 0, 0), RELAY_E + Vector3(15, 0, 0)]:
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
		["car_wreck", Vector3(60, 0, 8), 100.0], ["barricade", Vector3(-4, 0, -26), 0.0],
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
	var x := -H + 2.0
	while x < H:
		for z in [4.0, 10.0]:
			place("rail_track", Vector3(x + 6.0, 0, z), 0.0, false)
		x += 12.0
	place("tram", Vector3(-22, 0, 4), 0.0)
	place("tram", Vector3(36, 0, 10), 0.0)
	place("tram", Vector3(66, 0, 4), 0.0)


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
