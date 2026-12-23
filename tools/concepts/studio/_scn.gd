extends RefCounted
# The scenes of the concept figures: <name>_hero (full figure) and <name>_action (fight), each on its own stage.
# k = size of the pictures (1 = 1620 pixels wide)
var c
func run(tool, battle, which: Array, k: float, out: String) -> void:
	c = ResourceLoader.load("res://tools/_cast.gd", "", ResourceLoader.CACHE_MODE_IGNORE).new()
	c.start(tool, battle)
	for n in which:
		c.new_set()
		var size := Vector2i(int(1620 * k), int((1500 if "_hero" in n else 780) * k))
		if "@" in n:                       # radek_hero@0.8: at another time of day
			now = float(n.get_slice("@", 1))
		await c.advance(14)
		await call(n.get_slice("@", 0), out + n + ".png", size)
	c.root.free()

func ranks(z0: float, rows: int, cols: int, dx: float, dz: float, anim := "guard", skip := []) -> void:
	seed(7)
	for r in rows:
		for i in cols:
			var x := (i - (cols - 1) / 2.0) * dx
			if [r, i] in skip:
				continue
			c.put(["soldier", "soldier", "soldier_c"][(i + r) % 3], x, z0 - r * dz, 0.0, anim, 0.25)

func halina_hero(o, s) -> void:
	c.frame(Vector3(131, 0, 8), Vector3(-1, 0, 0))
	c.put("halina_hero", 0.0, 0.0, 12.0)
	c.light(c.w(0, 1.4, 0), 0.62, 1.8)
	await c.pic(o, s, 0.05, 1.30, 4.6, 0.16, 1.10, 0.0, 26.0, 5.6, 0.05)

func halina_action(o, s) -> void:
	c.frame(Vector3(0, 0, 40), Vector3(0, 0, 1))
	var B := Vector4(0.3, 0, 3, 1)
	c.put("halina_action", -0.45, 0.0, 30.0)
	# carried along and thrown aside by the shield
	c.put("soldier", 0.62, 0.80, 212.0, "air", 0.25, 0.35, B, Vector3(-14, 0, 6))
	c.put("soldier_d", 1.75, 0.25, 235.0, "air", 0.45, 0.75, B, Vector3(-25, 0, -18))
	c.put("soldier_b", 2.6, -1.1, 250.0, "knockdown", 0.45, 0.25, B)
	c.put("soldier", -1.95, -0.3, 140.0, "air", 0.55, 0.55, B, Vector3(16, 0, 24))
	c.put("soldier_c", -3.0, -1.6, 120.0, "knockdown", 0.55, 0.1, B)
	c.put("soldier", 1.6, -3.2, 10.0, "cower", 0.5)
	c.put("soldier_b", 3.6, -3.6, -10.0, "backstep", 0.4)
	c.put("soldier", -1.1, -4.6, 0.0, "run", 0.6)
	c.put("soldier_d", -3.2, -4.8, 10.0, "run", 0.2)
	c.put("soldier_c", 0.5, -5.4, 10.0, "run", 0.4)
	c.light(c.w(-0.4, 1.3, 0), 1.2, 1.6)
	Fx.hit_spark(c.w(0.35, 1.45, 0.62), Color(1.0, 0.6, 0.25), true)
	Fx.hit_spark(c.w(0.10, 0.70, 0.66), Color(1.0, 0.6, 0.25), false)
	await c.pic(o, s, -0.75, 0.95, 4.3, 0.18, 1.08, 0.0, 34.0, 6.5, 0.04, -3.0)

func nobody_hero(o, s) -> void:
	c.frame(Vector3(0, 0, -20), Vector3(0, 0, 1))
	c.put("nobody_hero", 0.0, 0.0, 10.0)
	ranks(-2.4, 3, 9, 1.05, 1.5)
	c.light(c.w(0, 1.4, 0), 1.1, 1.8)
	await c.pic(o, s, -0.05, 1.32, 4.5, 0.05, 1.14, 0.0, 26.0, 5.2, 0.05)

func nobody_action(o, s) -> void:
	c.frame(Vector3(0, 0, 40), Vector3(0, 0, 1))
	var B := Vector4(0.35, 0, 3, 1)
	c.put("nobody_action", -0.55, 0.0, 76.0, "pose", 0.0, 0.0, Vector4(0.12, 0.8, 5, 1))
	c.put("soldier", 0.02, 0.08, 262.0, "hit", 0.35, 0.0, Vector4(0.4, 0, 2, 1))
	c.put("soldier_b", 1.55, -0.5, 285.0, "knockdown", 0.5, 0.15, B)
	c.put("soldier_c", 2.7, -2.2, 300.0, "guard", 0.4)
	c.put("soldier_d", 0.9, -2.6, 320.0, "cower", 0.6)
	c.put("soldier", -0.4, -3.2, 25.0, "guard", 0.7)
	c.put("soldier_c", -2.3, -1.9, 60.0, "hit2", 0.4)
	c.put("soldier", 3.1, -7.4, 200.0, "air", 0.4, 1.7, B, Vector3(-30, 0, 40))
	c.put("soldier_d", 5.0, -7.8, 160.0, "air", 0.6, 1.2, B, Vector3(20, 0, -50))
	c.light(c.w(-0.4, 1.2, 0), 1.3, 1.6)
	Fx.explosion(c.w(4.0, 0.2, -8.0), 1.5)
	await c.advance(3)
	Gore.burst(c.w(0.10, 1.15, 0.10), c.dir(1.0, 0.45, 0.25), 0.9)
	await c.advance(1)
	await c.pic(o, s, -0.05, 1.05, 4.0, 0.30, 1.05, 0.0, 34.0, 6.5, 0.04, 2.0)

var now := -1.0
func radek_hero(o, s) -> void:
	if now >= 0.0:
		c.b.day.set_now(now)
	c.frame(Vector3(-45.4, 0, 67), Vector3(-1, 0, 0))
	c.put("radek_hero", -0.30, 0.0, 14.0)
	c.put("nine", 0.78, 0.42, -20.0, "idle", 0.3)
	c.light(c.w(-0.1, 1.3, 0), 0.9, 2.0)
	c.lamp(c.w(-3.5, 4.5, 3.0), c.w(0.5, 0.0, -4.0), Color(0.78, 0.86, 1.0), 5.0, 22.0, 60.0, false, false)
	await c.pic(o, s, 0.12, 1.18, 4.6, 0.16, 1.08, 0.0, 26.0, 5.8, 0.05)

func radek_action(o, s) -> void:
	c.b.day.set_now(1.0)
	c.frame(Vector3(0, 0, 40), Vector3(0, 0, 1))
	var B := Vector4(0.3, 0, 3, 1)
	var r = c.put("radek_action", -0.45, 0.0, 14.0)
	c.put("nine", 1.02, 0.85, 72.0, "attack", 0.45, 0.30, Vector4(0.0, 0.0, 1, 1), Vector3(-14, 0, 0))
	c.put("officer", 2.02, 0.85, 262.0, "knockdown", 0.25, 0.0, B)
	c.put("soldier", -2.02, 0.1, 130.0, "air", 0.35, 0.45, B, Vector3(-16, 0, 26))
	c.put("soldier_d", 1.30, -1.7, 215.0, "air", 0.5, 0.65, B, Vector3(-20, 0, -30))
	c.put("soldier_b", -1.0, -2.6, 175.0, "air", 0.6, 0.45, B, Vector3(-26, 0, 10))
	c.put("soldier", -3.4, -2.6, 60.0, "backstep", 0.4)
	c.put("soldier_c", 3.4, -2.6, -40.0, "cower", 0.5)
	c.put("soldier", 0.4, -5.6, 0.0, "run", 0.4)
	c.put("soldier_d", -2.4, -6.0, 5.0, "run", 0.7)
	c.light(c.w(-0.4, 1.3, 0), 0.8, 1.6)
	# the chain's circle: the path f1_radek.py gives it, turned like the figure
	var pa := []
	var pb := []
	for i in 70:
		var q := 0.18 + 0.82 * float(i) / 69.0
		var a := deg_to_rad(-40.0 - 215.0 * pow(q, 0.9))
		var rad := lerpf(0.55, 1.62, 1.0 - pow(1.0 - q, 2.2))
		var y := 1.92 - 0.36 * q
		pa.append(r.global_transform * Vector3(sin(a) * rad * 0.70, y, cos(a) * rad * 0.70))
		pb.append(r.global_transform * Vector3(sin(a) * rad * 1.06, y, cos(a) * rad * 1.06))
	c.swoosh(pa, pb, Color(1.0, 0.74, 0.48), 1.6)
	Fx.hit_spark(c.w(-1.95, 1.05, 0.35), Color(1.0, 0.6, 0.25), false)
	await c.pic(o, s, -0.02, 2.45, 4.55, 0.10, 1.10, 0.0, 34.0, 7.7, 0.04, 2.0)

func irena_hero(o, s) -> void:
	if now >= 0.0:
		c.b.day.set_now(now)
	c.frame(Vector3(-12.2, 0, 6.6), Vector3(20, 0, 16))
	c.put("irena_hero", 0.0, 0.0, -4.0, "pose", 0.0, 0.0, Vector4(0.30, 0.6, 4, 1))
	c.light(c.w(0, 1.35, 0), 0.36, 1.5)
	c.lamp(c.w(-3.5, 4.5, 3.0), c.w(0.5, 0.0, -4.0), Color(0.78, 0.86, 1.0), 5.0, 22.0, 60.0, false, false)
	await c.pic(o, s, 0.05, 1.25, 4.0, 0.08, 1.07, 0.0, 26.0, 5.4, 0.05)

func irena_action(o, s) -> void:
	c.b.day.set_now(1.0)
	c.frame(Vector3(0, 0, 40), Vector3(0, 0, 1))
	var B := Vector4(0.45, 0, 3, 1)
	c.put("irena_action", -0.55, 0.0, 14.0, "pose", 0.0, 0.0, Vector4(0.26, 0.8, 4, 1))
	c.put("soldier", 0.78, 0.30, 236.0, "hit", 0.4, 0.0, B)
	c.put("soldier_d", 1.75, -0.2, 250.0, "knockdown", 0.35, 0.05, B)
	c.put("soldier_b", -1.85, -0.7, 100.0, "death", 0.35, 0.0, B)
	c.put("soldier", -2.7, -1.5, 80.0, "hit2", 0.5, 0.0, B)
	c.put("officer", 2.7, -2.4, 300.0, "guard", 0.4)
	c.put("soldier_c", 1.1, -3.0, 330.0, "backstep", 0.4)
	c.put("soldier", -0.6, -3.4, 10.0, "cower", 0.5)
	c.light(c.w(-0.4, 1.3, 0), 0.7, 1.6)
	c.arc(c.w(-0.45, 1.28, 0.05), c.dir(0.10, 1.0, 0.25), c.dir(-1.0, 0.0, 0.5), 175.0, 0.80, 1.16, Color(0.95, 0.97, 1.0), 1.0)
	c.arc(c.w(-0.45, 1.10, 0.05), c.dir(-0.35, 1.0, 0.10), c.dir(-0.9, 0.0, -0.3), 200.0, 0.82, 1.12, Color(1.0, 0.30, 0.26), 1.4)
	Gore.burst(c.w(0.62, 1.28, 0.55), c.dir(0.9, 0.5, 0.35), 0.9)
	Gore.burst(c.w(-1.65, 1.25, -0.2), c.dir(-0.8, 0.5, 0.3), 0.7)
	await c.advance(1)
	await c.pic(o, s, -0.15, 1.15, 3.6, 0.05, 1.08, 0.0, 34.0, 6.0, 0.04, -2.0)

func fire(x: float, z: float, ext: Vector3, size: float, y := 0.0) -> void:
	var f = Fx.make_burning(ext, size, true)
	c.root.add_child(f)
	f.global_position = c.w(x, y + ext.y, z)
	f.emitting = true

func brand_hero(o, s) -> void:
	c.frame(Vector3(0.6, 0, -37), Vector3(0, 0, 1))
	c.put("brand_hero", 0.0, 0.0, 10.0)
	fire(-1.7, -2.6, Vector3(0.5, 0.1, 0.3), 1.0)
	fire(1.9, -3.4, Vector3(0.7, 0.1, 0.4), 1.1)
	c.light(c.w(0, 1.4, 0), 0.9, 2.2)
	await c.advance(22)
	await c.pic(o, s, 0.0, 1.22, 4.6, 0.06, 1.08, 0.0, 26.0, 5.8, 0.05)

func brand_action(o, s) -> void:
	c.frame(Vector3(0, 0, -36), Vector3(0, 0, 1))
	var B := Vector4(0.0, 0, 3, 1)
	var r = c.put("brand_action", 1.32, 0.0, -80.0)
	var d: Vector3 = (r.global_basis * Vector3(0.22, 0.04, 1.0)).normalized()
	var m: Vector3 = c.bone(r, "weapon_L") + d * 0.285
	var hit: Vector3 = m + d * 1.30
	c.put("soldier", -0.72, 0.62, 84.0, "air", 0.25, 0.12, B, Vector3(-18, 0, -6))
	c.put("soldier_d", -1.95, 0.15, 96.0, "air", 0.5, 0.62, B, Vector3(-34, 0, 14))
	c.put("flamer", -2.1, -1.5, 78.0, "knockdown", 0.35, 0.05, B)
	c.put("soldier_b", -3.2, -1.7, 70.0, "knockdown", 0.45, 0.05, B)
	c.put("soldier", -0.5, -3.4, 30.0, "cower", 0.4)
	c.put("soldier_c", 0.7, -4.6, 0.0, "run", 0.4)
	c.put("soldier", 2.9, -3.4, -30.0, "run", 0.7)
	fire(-2.4, -4.4, Vector3(1.0, 0.1, 0.3), 1.2)
	fire(2.2, -5.0, Vector3(1.1, 0.1, 0.3), 1.2)
	c.light(c.w(0.6, 1.3, 0), 1.0, 1.8)
	c.lamp(c.w(0.2, 1.9, 2.6), c.w(1.25, 1.55, 0.0), Color(1.0, 0.90, 0.78), 2.6, 6.0, 20.0, false, true)
	c.hose(m, hit, d + Vector3.UP * 0.12, 1.9)
	c.lamp(c.w(-0.6, 3.2, 2.2), hit, Color(0.75, 0.88, 1.0), 2.0, 7.0, 34.0, false, true)
	await c.advance(22)
	await c.pic(o, s, -0.15, 1.15, 4.4, -0.20, 1.14, 0.0, 33.0, 6.3, 0.04, 2.0)

func runa_hero(o, s) -> void:
	c.frame(Vector3(0, 0, 33.4), Vector3(0, 0, 1))
	c.put("runa_hero", 0.05, 0.0, 14.0)
	c.light(c.w(0, 1.4, 0), 0.9, 1.6)
	await c.pic(o, s, 0.0, 1.30, 4.6, 0.02, 1.13, 0.0, 26.0, 5.8, 0.05)

func runa_action(o, s) -> void:
	c.frame(Vector3(0, 0, 26), Vector3(0, 0, 1))
	var B := Vector4(0.24, 0, 3, 1)
	var r = c.put("runa_action", 1.20, 0.0, -80.0)
	var m: Vector3 = c.bone(r, "weapon", Vector3(0, 0.02, 1.04))
	var d: Vector3 = (r.global_basis * Vector3(0.0, 0.035, 1.0)).normalized()
	# the row the shot goes through
	var row := [["soldier", "hit", 0.45, 0.98, 112.0], ["soldier_d", "hit2", 0.45, 1.66, 80.0], ["soldier_b", "knockdown", 0.28, 2.36, 95.0], ["soldier", "knockdown", 0.42, 3.1, 88.0]]
	for i in row.size():
		var q = row[i]
		var p: Vector3 = m + d * q[3]
		var n = c.fig(q[0], Vector3(p.x, 0, p.z), rad_to_deg(atan2(-d.x, -d.z)) + (q[4] - 90.0), q[1], q[2], B)
		Gore.burst(p + d * 0.12, (d + Vector3.UP * 0.35).normalized(), 0.85)
	c.put("soldier_c", 0.05, -3.0, 20.0, "cower", 0.5)
	c.put("soldier", 0.75, -4.8, 10.0, "backstep", 0.4)
	c.put("officer", -2.9, -3.8, 25.0, "guard", 0.4)
	c.put("soldier", 3.0, -4.6, -20.0, "run", 0.4)
	c.light(c.w(0.8, 1.2, 0), 0.9, 1.6)
	await c.advance(2)
	c.tracer(m, m + d * 4.6, 0.0045, Color(1.0, 0.82, 0.50), 3.2, 0.25)
	Fx.muzzle_flash(m, d)
	c.puffs([[m + d * 0.10, 0.50, Color(1.0, 0.62, 0.28, 0.75)], [m + d * 0.06, 0.20, Color(1.0, 0.92, 0.75, 1.0)]], true, 1.8)
	c.sparks(m + d * 0.05, d, 40, 0.5, 0.5, 5)
	c.glow(m + d * 0.15, Color(1.0, 0.75, 0.4), 1.4, 2.5)
	await c.pic(o, s, -0.05, 0.92, 3.75, -0.10, 1.00, 0.0, 33.0, 5.6, 0.04, 2.0)
