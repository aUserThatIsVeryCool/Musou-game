class_name FlyingShield
extends Node3D
## Halina's shield on its way out and back: spins flat through the crowd, strikes everyone once on the way out and once
## on the way back, turns at a wall, and always ends in her hand.

const REACH := 12.5             # metres out
const HEIGHT := 1.15
const TILT := 38.0              # it leans back by this much, so the thrower sees the red hand on its face
const SPIN := 30.0

static var _scene: PackedScene

var p: Player
var move := ""
var hit: Dictionary = {}
var time := 0.6                 # seconds out and back
var _t := 0.0
var _from := Vector3.ZERO
var _dir := Vector3.FORWARD
var _reach := REACH
var _wall := false
var _struck: Dictionary = {}
var _back := false
var _body: Node3D


static func launch(who: Player, n: String, h: Dictionary, seconds: float) -> FlyingShield:
	var s := FlyingShield.new()
	s.p = who
	s.move = n
	s.hit = h.duplicate()
	s.time = maxf(seconds, 0.3)
	who.get_parent().add_child(s)
	s._dir = who.forward()
	s._from = who.global_position + who.forward() * 0.8 + Vector3(0, HEIGHT, 0)
	s.global_position = s._from
	var end := s._from + s._dir * REACH
	var w := FighterKit.wall(who.global_position + Vector3(0, HEIGHT, 0), end)
	if w != Vector3.INF:
		s._wall = true
		s._reach = maxf(0.5, s._from.distance_to(w) - 0.45)
	return s


func _ready() -> void:
	if _scene == null and ResourceLoader.exists("res://assets/models/thrown_shield.glb"):
		_scene = load("res://assets/models/thrown_shield.glb")
	var tilt := Node3D.new()
	add_child(tilt)
	tilt.rotation = Vector3(deg_to_rad(-TILT), atan2(p.forward().x, p.forward().z) if p else 0.0, 0.0)
	_body = Node3D.new()
	tilt.add_child(_body)
	_body.scale = Vector3.ONE * 1.15
	if _scene:
		var m: Node3D = _scene.instantiate()
		CharShading.apply(m)
		if p and p.model_name == "halina":
			Outfits.apply(m, "halina", Outfits.chosen("halina"))
		m.rotation_degrees.x = -90.0      # lying flat, its face to the sky
		_body.add_child(m)
	# a band behind it shows the lane it cuts, one ribbon its spin
	for r in [[tilt, Vector3(-0.55, 0.0, 0.0), Vector3(0.55, 0.0, 0.0), 0.24, 0.55], [_body, Vector3(0.0, 0.0, 0.22), Vector3(0.0, 0.0, 0.66), 0.15, 1.2]]:
		var ends := []
		for q in [r[1], r[2]]:
			var m := Node3D.new()
			m.position = q
			(r[0] as Node3D).add_child(m)
			ends.append(m)
		var t := WeaponTrail.new()
		t.base_node = ends[0]
		t.tip_node = ends[1]
		t.color = Color(1.0, 0.42, 0.2)
		t.lifetime = r[3]
		t.strength = r[4]
		t.taper = 0.45
		t.emitting = true
		add_child(t)
	var glow := OmniLight3D.new()
	glow.light_color = Color(1.0, 0.6, 0.35)
	glow.light_energy = 1.6
	glow.omni_range = 4.5
	add_child(glow)


func _physics_process(delta: float) -> void:
	_t += delta
	if p == null or not is_instance_valid(p) or p.dead:
		queue_free()
		return
	var k := clampf(_t / time, 0.0, 1.0)
	var out := sin(PI * k)
	var side := Vector3.UP.cross(_dir) * -1.1 * sin(TAU * k) * minf(1.0, _reach / 6.0)
	var home := _from
	if k > 0.5:                            # it comes back to where she is now
		var hand := p.global_position + p.forward() * 0.7 + Vector3(0, HEIGHT, 0)
		home = _from.lerp(hand, smoothstep(0.5, 1.0, k))
	global_position = home + _dir * _reach * out + side
	_body.rotation.y += delta * SPIN
	if k > 0.5 and not _back:
		_back = true
		_struck.clear()
		if _wall:
			Fx.hit_spark(global_position, Color(1.0, 0.85, 0.5), true, -_dir)
			Sfx.event("shield_ricochet", global_position, 0.0, 1.0, true)
	var q := hit.duplicate()
	q["center"] = global_position - Vector3(0, HEIGHT, 0)
	q["dir"] = _dir if not _back else -_dir
	q["skip"] = _struck
	p.strike(move, q, false)
	if k >= 1.0:
		queue_free()
