class_name SearchBeam
extends Node3D
## A sweeping searchlight: a spot light with a visible beam cone and a bright pool on the ground.
## The pool patrols between points; if it rests on the hero (not hidden in smoke) for `spot_time`
## seconds, `spotted` fires and the beam locks on and follows for a while.
## Used by the searchlight towers of Blackwater Prison and the Foundry's spotter balloon.

signal spotted(pos: Vector3)

const POOL_R := 4.2

var path: Array = []           # ground points the beam sweeps between
var speed := 6.0
var spot_time := 0.9
var color := Color(1.0, 0.96, 0.82)
var active := true
var source: Node3D             # the light sits at source's global position (+ offset)
var offset := Vector3.ZERO
var head: Node3D               # optional model part that turns towards the pool
var aim := Vector3.ZERO        # where the pool is now
var _i := 0
var _seen := 0.0
var _lock := 0.0
var _cool := 0.0
var _light: SpotLight3D
var _cone: MeshInstance3D
var _pool: MeshInstance3D
var _cone_mat: StandardMaterial3D
var _pool_mat: StandardMaterial3D
var _hum: AudioStreamPlayer3D


func _ready() -> void:
	_light = SpotLight3D.new()
	_light.light_color = color
	_light.light_energy = 9.0
	_light.spot_range = 60.0
	_light.spot_angle = 10.0
	_light.spot_attenuation = 0.4
	_light.shadow_enabled = false
	add_child(_light)
	# fake volumetric beam: an additive cone
	_cone = MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.25
	cm.bottom_radius = 1.0
	cm.height = 1.0
	cm.cap_top = false
	cm.cap_bottom = false
	cm.radial_segments = 16
	_cone.mesh = cm
	_cone_mat = StandardMaterial3D.new()
	_cone_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_cone_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_cone_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_cone_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_cone_mat.albedo_color = Color(color, 0.07)
	_cone.material_override = _cone_mat
	_cone.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_cone)
	_pool = MeshInstance3D.new()
	var pm := CylinderMesh.new()
	pm.top_radius = POOL_R
	pm.bottom_radius = POOL_R
	pm.height = 0.02
	pm.radial_segments = 24
	_pool.mesh = pm
	_pool_mat = StandardMaterial3D.new()
	_pool_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_pool_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_pool_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_pool_mat.albedo_texture = preload("res://assets/textures/particle_soft.png")
	_pool_mat.albedo_color = Color(color, 0.35)
	_pool.material_override = _pool_mat
	_pool.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_pool)
	_pool.top_level = true
	_cone.top_level = true
	_light.top_level = true
	if not path.is_empty():
		aim = path[0]


func set_active(on: bool) -> void:
	active = on
	_light.visible = on
	_cone.visible = on
	_pool.visible = on


func _physics_process(delta: float) -> void:
	if not active or source == null or not is_instance_valid(source):
		return
	var origin := source.global_position + offset
	var pl := Game.player as Unit
	var target := aim
	_cool -= delta
	if _lock > 0.0 and pl and not pl.dead:
		_lock -= delta
		target = pl.global_position
	elif not path.is_empty():
		target = path[_i]
		if Vector2(aim.x - target.x, aim.z - target.z).length() < 1.0:
			_i = (_i + 1) % path.size()
	var to := target - aim
	to.y = 0.0
	var sp := speed * (1.7 if _lock > 0.0 else 1.0)
	aim += to.limit_length(sp * delta)
	aim.y = 0.0
	# detection
	if pl and not pl.dead and not Game.cinematic:
		var d := Vector2(pl.global_position.x - aim.x, pl.global_position.z - aim.z).length()
		if d < POOL_R * 0.9 and not Effects.in_smoke(pl.global_position):
			_seen += delta
			if _seen >= spot_time and _cool <= 0.0:
				_seen = 0.0
				_lock = 5.0
				_cool = 9.0
				spotted.emit(pl.global_position)
		else:
			_seen = maxf(0.0, _seen - delta * 0.5)
	_place(origin)


func _place(origin: Vector3) -> void:
	var down := aim - origin
	var len := down.length()
	if len < 0.5:
		return
	_light.global_position = origin
	_light.look_at(aim, Vector3.UP if absf(down.normalized().y) < 0.99 else Vector3.FORWARD)
	_light.spot_range = len + 8.0
	var r := len * tan(deg_to_rad(_light.spot_angle))
	_cone.global_position = origin + down * 0.5
	var b := Basis()
	var yax := -down.normalized()
	var xax := yax.cross(Vector3.FORWARD if absf(yax.z) < 0.9 else Vector3.RIGHT).normalized()
	var zax := xax.cross(yax).normalized()
	b = Basis(xax * r, yax * len, zax * r)
	_cone.global_transform = Transform3D(b, origin + down * 0.5)
	_pool.global_position = aim + Vector3(0, 0.06, 0)
	var alarm := _lock > 0.0
	_pool_mat.albedo_color = Color(1.0, 0.35, 0.25, 0.45) if alarm else Color(color, 0.32 + _seen * 0.3)
	_cone_mat.albedo_color = Color(1.0, 0.4, 0.3, 0.09) if alarm else Color(color, 0.06)
	if head and is_instance_valid(head):
		head.look_at(head.global_position * 2.0 - aim, Vector3.UP)   # the lamp's +Z faces the pool
