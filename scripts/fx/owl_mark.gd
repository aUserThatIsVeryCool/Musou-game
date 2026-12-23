class_name OwlMark
extends Node3D
## The Owl has marked somebody: two owl's eyes over their head, all comrades near by go for them (Ally), every blow hurts
## them more, and from the roofs all round shots of people nobody sees find them, wherever there is a clear line.

const TIME := 12.0
const MORE := 1.3               # how much more every blow hurts them
const CALL := 27.0              # metres the call carries
const SHOTS := 5                # from the roofs ...
const EVERY := Vector2(1.5, 2.4)     # ... seconds between them
const HARM := 72.0

static var _now: OwlMark

var unit: Unit
var by: Player
var left := TIME
var _was := 1.0
var _shots := SHOTS
var _shot_t := 1.0
var _eyes: MeshInstance3D
var _mat: ShaderMaterial
var _blink := 1.6
var _age := 0.0


## The one who is marked now, or null.
static func current() -> Unit:
	return _now.unit if is_instance_valid(_now) and is_instance_valid(_now.unit) and not _now.unit.dead \
			and not _now.unit.broken else null


## How much of the time is left (0..1).
static func remaining() -> float:
	return clampf(_now.left / TIME, 0.0, 1.0) if current() != null else 0.0


static func put(u: Unit, who: Player) -> OwlMark:
	if is_instance_valid(_now):
		_now.take_off()
	var m := OwlMark.new()
	m.unit = u
	m.by = who
	_now = m
	u.wake()
	m._was = u.damage_scale
	u.damage_scale *= MORE
	who.get_parent().add_child(m)
	return m


func _ready() -> void:
	_mat = FxAssets.mat("owl_eyes")
	_eyes = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(1.0, 0.62)
	_eyes.mesh = q
	_eyes.material_override = _mat
	_eyes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_eyes.layers = CharShading.LAYER
	_eyes.extra_cull_margin = 1.0
	add_child(_eyes)
	_follow()
	Fx.shockwave(unit.global_position, 2.6, Color(1.0, 0.62, 0.16), 0.4, false)
	Fx.flash_light(unit.global_position + Vector3(0, 2.4, 0), Color(1.0, 0.65, 0.25), 3.0, 6.0, 0.4)


func take_off() -> void:
	if is_instance_valid(unit) and _was > 0.0:
		unit.damage_scale = _was
	_was = 0.0
	if _now == self:
		_now = null
	queue_free()


func _exit_tree() -> void:
	if is_instance_valid(unit) and _was > 0.0:
		unit.damage_scale = _was
		_was = 0.0


func _follow() -> void:
	var up := 2.45
	if unit is ArmoredCar:
		up = 3.7
	elif unit is MountedPolice:
		up = 3.35
	global_position = unit.visual_origin() + Vector3(0, up + 0.04 * sin(_age * 2.6), 0)


func _process(delta: float) -> void:
	if not is_instance_valid(unit) or unit.dead or unit.broken or left <= 0.0:
		take_off()
		return
	_age += delta
	_follow()
	visible = not Game.cinematic
	# opens wide, blinks now and then, closes at the end
	_blink -= delta
	if _blink < -0.16:
		_blink = randf_range(1.2, 3.2)
	var shut := 1.0 - clampf(absf(_blink + 0.08) / 0.08, 0.0, 1.0) if _blink < 0.0 else 0.0
	shut = maxf(shut, 1.0 - clampf(left / 0.25, 0.0, 1.0))
	_eyes.scale = Vector3.ONE * (0.78 + 0.5 * exp(-_age * 9.0))
	_mat.set_shader_parameter("shut", shut)
	_mat.set_shader_parameter("left", left / TIME)
	_mat.set_shader_parameter("strength", clampf(_age / 0.08, 0.0, 1.0))


func _physics_process(delta: float) -> void:
	if Game.cinematic or not is_instance_valid(unit) or unit.dead:
		return
	left -= delta
	_shot_t -= delta
	if _shot_t <= 0.0 and _shots > 0 and left > 0.3:
		_shot_t = randf_range(EVERY.x, EVERY.y)
		if _from_the_roofs():
			_shots -= 1


## Somebody up there has a clear line to them: a shot. (No line, no shot: they stand under a roof or close to a wall.)
func _from_the_roofs() -> bool:
	if not is_instance_valid(by) or unit.invuln:
		return false
	var at := unit.global_position + Vector3(0, 1.1, 0)
	for i in 12:
		var a := randf() * TAU
		var from := at + Vector3(sin(a), 0, cos(a)) * randf_range(13.0, 23.0) * (1.0 if i < 8 else 0.45) \
				+ Vector3(0, randf_range(9.0, 13.0), 0)
		if not FighterKit.clear(from, at):
			continue
		var dir := (at - from).normalized()
		Fx.shot_line(from, at, Color(1.0, 0.5, 0.34), 0.055, 0.4)
		Fx.muzzle_flash(from, dir)
		Sfx.event("owl_shot", from, -5.0, randf_range(0.86, 0.96))
		by.hit_one(unit, {"damage": HARM * by.atk_mult, "kind": "heavy" if not unit.super_armor else "light",
				"force": 3.0, "dir": Vector3(dir.x, 0, dir.z).normalized(), "with": "shot"})
		return true
	return false
