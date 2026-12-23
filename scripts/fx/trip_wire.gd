class_name TripWire
extends Node3D
## The Owl's trap: a wire between two stakes, a stick grenade at one end. Whoever of the regime walks into it sets it off;
## her own side steps over it.

const TIME := 25.0              # seconds it stays
const MOST := 3                 # so many at once: a fourth takes the oldest away
const LENGTH := 4.8
const HEIGHT := 0.36
const ARMED := 0.35             # seconds until it can go off
const REACH := 3.8

static var all: Array = []
static var _parts := {}

var by: Player
var damage := 150.0
var _a := Vector3.ZERO
var _b := Vector3.ZERO
var _age := 0.0
var _gone := false


## Strung across the way at `at`, `across` being the direction it runs in. Null if there is no room for it.
static func string_up(who: Player, at: Vector3, across: Vector3, harm: float) -> TripWire:
	at.y = 0.0
	var ends: Array = []
	for s in [1.0, -1.0]:
		var from := at + Vector3(0, HEIGHT, 0)
		var w := FighterKit.wall(from, from + across * s * (LENGTH * 0.5 + 0.25))
		ends.append(at + across * s * (LENGTH * 0.5 if w == Vector3.INF else maxf(0.0, w.distance_to(from) - 0.25)))
	if ends[0].distance_to(ends[1]) < 1.0:
		return null
	var t := TripWire.new()
	t.by = who
	t.damage = harm
	t._a = ends[0]
	t._b = ends[1]
	all = all.filter(func(x): return is_instance_valid(x) and not x._gone)
	while all.size() >= MOST:
		(all.pop_front() as TripWire).take_down()
	all.append(t)
	who.get_parent().add_child(t)
	return t


## How many are out there.
static func count() -> int:
	return all.filter(func(x): return is_instance_valid(x) and not x._gone).size()


func _ready() -> void:
	global_position = (_a + _b) * 0.5
	var way := (_b - _a).normalized()
	var up := Vector3(0, HEIGHT, 0)
	for e in [_a, _b]:
		var lean: Vector3 = way * (-0.09 if e == _a else 0.09)
		_seg(e + Vector3(0, -0.05, 0) - lean, e + up + Vector3(0, 0.12, 0) + lean, 0.018, "wood")
	# the wire: never thinner on the screen than a pixel, a glint runs along it
	var mi := MeshInstance3D.new()
	mi.mesh = QuadMesh.new()
	var m: ShaderMaterial = FxAssets.mat("shot_line")
	m.set_shader_parameter("steady", 1.0)
	m.set_shader_parameter("energy", 0.9)
	m.set_shader_parameter("metres", _a.distance_to(_b))
	mi.material_override = m
	mi.extra_cull_margin = 0.5
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	var side := way.cross(Vector3.UP).normalized()
	mi.global_transform = Transform3D(Basis(side * 0.02, _b - _a, side.cross(way)), (_a + _b) * 0.5 + up)
	# a strip of light on the ground under it: the player finds their traps again
	var strip := MeshInstance3D.new()
	var sm := PlaneMesh.new()
	sm.size = Vector2(0.62, _a.distance_to(_b) + 0.5)
	strip.mesh = sm
	strip.material_override = FxAssets.mat("trip_strip")
	strip.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(strip)
	strip.global_transform = Transform3D(Basis(side, Vector3.UP, way), (_a + _b) * 0.5 + Vector3(0, 0.05, 0))
	# rags on the wire, so that her own people see it
	for k in 5:
		var at := _a.lerp(_b, (k + 0.7) / 5.4) + up
		_rag(at, way, 0.13 + 0.05 * (k % 3))
	# the grenade, tied to the first stake
	var g := _a + way * 0.10 + Vector3(0, HEIGHT - 0.03, 0)
	_seg(g, g + Vector3(0, -0.20, 0), 0.016, "wood")
	_seg(g + Vector3(0, 0.0, 0), g + Vector3(0, 0.10, 0), 0.042, "iron")
	Sfx.event("wire_set", global_position + Vector3(0, 0.4, 0), 0.0, 1.0, true)


func _seg(a: Vector3, b: Vector3, r: float, what: String) -> void:
	if not _parts.has(what):
		var c := CylinderMesh.new()
		c.top_radius = 1.0
		c.bottom_radius = 1.0
		c.height = 1.0
		c.radial_segments = 8
		c.rings = 1
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.36, 0.25, 0.15) if what == "wood" else Color(0.24, 0.26, 0.24)
		m.metallic = 0.0 if what == "wood" else 0.7
		m.roughness = 0.85 if what == "wood" else 0.45
		c.material = m
		_parts[what] = c
	var mi := MeshInstance3D.new()
	mi.mesh = _parts[what]
	mi.layers = CharShading.LAYER
	add_child(mi)
	var y := b - a
	var x := y.cross(Vector3.FORWARD if absf(y.normalized().z) < 0.9 else Vector3.RIGHT).normalized()
	mi.global_transform = Transform3D(Basis(x * r, y, x.cross(y).normalized() * r), (a + b) * 0.5)


func _rag(at: Vector3, way: Vector3, ln: float) -> void:
	if not _parts.has("rag"):
		var q := QuadMesh.new()
		q.size = Vector2(0.075, 1.0)
		q.center_offset = Vector3(0, -0.5, 0)
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.68, 0.075, 0.06)
		m.emission_enabled = true
		m.emission = Color(0.26, 0.02, 0.015)
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.roughness = 0.95
		q.material = m
		_parts["rag"] = q
	var mi := MeshInstance3D.new()
	mi.mesh = _parts["rag"]
	mi.layers = CharShading.LAYER
	add_child(mi)
	var side := way.cross(Vector3.UP).normalized()
	mi.global_transform = Transform3D(Basis(way, Vector3.UP * ln, side).rotated(way, randf_range(-0.3, 0.3)), at)
	mi.rotate_object_local(Vector3.FORWARD, randf_range(-0.18, 0.18))


func take_down() -> void:
	_gone = true
	all.erase(self)
	queue_free()


func _physics_process(delta: float) -> void:
	if _gone or Game.cinematic:
		return
	_age += delta
	if _age > TIME:
		take_down()
		return
	if _age < ARMED:
		return
	var mid := (_a + _b) * 0.5
	var ab := _b - _a
	for u in Game.units_near(mid, ab.length() * 0.5 + 1.2, Game.TEAM_REGIME):
		if u.dead or u.global_position.y > 0.7:
			continue
		var k := clampf((u.global_position - _a).dot(ab) / maxf(ab.length_squared(), 0.01), 0.0, 1.0)
		var near := _a + ab * k
		if Vector2(u.global_position.x - near.x, u.global_position.z - near.z).length() < 0.25 + u.radius * 0.8:
			_go_off(near)
			return


func _go_off(at: Vector3) -> void:
	_gone = true
	all.erase(self)
	Sfx.event("wire_snap", at + Vector3(0, 0.4, 0), 0.0, 1.0, true)
	await get_tree().create_timer(0.09, false).timeout
	if not is_inside_tree():
		return
	Fx.explosion(at + Vector3(0, 0.3, 0), 0.95)
	Game.shake(0.35)
	if is_instance_valid(by):
		var n := Combat.blast(by, at, REACH, damage, "blast", 8.5, 8.0, Game.TEAM_REGIME)
		for i in n:
			Game.add_hit()
		by.add_fury(n * 0.5)
	queue_free()
