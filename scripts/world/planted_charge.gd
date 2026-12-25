class_name PlantedCharge
extends Node3D
## A demolition charge the Directorate's sappers have planted (Foundry: on the blast furnace). The hero, or whoever fights
## beside them, defuses it by standing next to it for a few seconds; if the mission timer runs out first it blows up.

signal defused(c: PlantedCharge)

const RADIUS := 2.6
const TIME := 3.0

var progress := 0.0
var done := false
var exploded := false
var _light: OmniLight3D
var _ring: MeshInstance3D
var _ring_mat: StandardMaterial3D
var _snd: AudioStreamPlayer3D
var _sparks: CPUParticles3D
var _blink: MeshInstance3D
var _blink_mat: StandardMaterial3D
var _t := 0.0


## Whether whoever derives from this brings a model of its own.
func _own_look() -> bool:
	return false


func _box() -> void:
	var crate := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.7, 0.4, 0.45)
	crate.mesh = bm
	var cm := StandardMaterial3D.new()
	cm.albedo_color = Color(0.3, 0.32, 0.22)
	crate.material_override = cm
	crate.position.y = 0.2
	add_child(crate)
	for i in 4:   # dynamite sticks strapped on top
		var st := MeshInstance3D.new()
		var cy := CylinderMesh.new()
		cy.top_radius = 0.045
		cy.bottom_radius = 0.045
		cy.height = 0.5
		st.mesh = cy
		var sm := StandardMaterial3D.new()
		sm.albedo_color = Color(0.72, 0.12, 0.08)
		st.material_override = sm
		st.rotation.z = PI * 0.5
		st.position = Vector3(0, 0.45, -0.15 + i * 0.1)
		add_child(st)


func _ready() -> void:
	if not _own_look():
		_box()
	_light = OmniLight3D.new()
	_light.light_color = Color(1.0, 0.15, 0.1)
	_light.light_energy = 2.0
	_light.omni_range = 4.0
	_light.position = Vector3(0, 0.8, 0)
	add_child(_light)
	# the defuse radius: a soft glowing ring on the ground (the ring texture's ring sits at 84 % radius)
	_ring = MeshInstance3D.new()
	_ring.mesh = FxAssets.quad("ground_ring", RADIUS * 2.0 / 0.84, RADIUS * 2.0 / 0.84, true)
	_ring_mat = (FxAssets.mat("ground_ring") as StandardMaterial3D).duplicate() as StandardMaterial3D
	_ring_mat.vertex_color_use_as_albedo = false
	_ring_mat.albedo_color = Color(1.0, 0.5, 0.15, 0.6)
	_ring.material_override = _ring_mat
	_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_ring.position.y = 0.07
	add_child(_ring)
	# the lit fuse spitting sparks, and a blinking red glow on the detonator
	_sparks = CPUParticles3D.new()
	_sparks.amount = 14
	_sparks.lifetime = 0.35
	_sparks.local_coords = false
	_sparks.mesh = FxAssets.quad("spark", 0.03, 0.24)
	_sparks.particle_flag_align_y = true
	_sparks.direction = Vector3.UP
	_sparks.spread = 60.0
	_sparks.initial_velocity_min = 2.0
	_sparks.initial_velocity_max = 5.0
	_sparks.gravity = Vector3(0, -9.0, 0)
	_sparks.lifetime_randomness = 0.5
	_sparks.color_ramp = FxAssets.grad([0.0, 0.4, 1.0], [Color(3.0, 2.4, 1.4, 1.0), Color(2.2, 0.9, 0.3, 1.0),
		Color(0.9, 0.25, 0.05, 0.0)])
	_sparks.position = Vector3(0.25, 0.5, 0.15)
	add_child(_sparks)
	_blink = MeshInstance3D.new()
	_blink.mesh = FxAssets.quad("glow", 0.9)
	_blink_mat = (FxAssets.mat("glow") as StandardMaterial3D).duplicate() as StandardMaterial3D
	_blink_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	_blink_mat.vertex_color_use_as_albedo = false
	_blink_mat.albedo_color = Color(2.5, 0.3, 0.2, 1.0)
	_blink.material_override = _blink_mat
	_blink.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_blink.position = Vector3(0, 0.5, 0)
	add_child(_blink)
	_snd = Sfx.loop3d(self, "fuse_hiss", -10.0, 18.0, 3.0)


func _physics_process(delta: float) -> void:
	if done or exploded:
		return
	_t += delta
	var on := fmod(_t, 0.8) < 0.15
	_light.light_energy = 2.5 if on else 0.3
	_blink.visible = on
	if not Game.cinematic and Game.heroes().any(func(h): return not h.dead and not h.fallen \
			and Vector2(h.global_position.x - global_position.x, h.global_position.z - global_position.z).length() < RADIUS):
		progress += delta / TIME
		_ring_mat.albedo_color = Color(0.4, 1.0, 0.5, 0.5 + 0.4 * progress)
		if progress >= 1.0:
			_defuse()
	else:
		progress = maxf(0.0, progress - delta * 0.15)
		_ring_mat.albedo_color = Color(1.0, 0.5, 0.15, 0.4 + 0.2 * sin(_t * 6.0))


func _defuse() -> void:
	done = true
	_light.light_color = Color(0.3, 1.0, 0.4)
	_light.light_energy = 1.0
	_sparks.emitting = false
	_blink.visible = true
	_blink_mat.albedo_color = Color(0.4, 2.0, 0.6, 1.0)
	Fx.hit_spark(global_position + Vector3(0, 0.5, 0), Color(0.5, 1.0, 0.6), false)
	if _snd:
		_snd.stop()
	Sfx.play("ui_confirm", null, -4.0, 0.9, 0.0)
	Sfx.play("clang", global_position + Vector3(0, 0.5, 0), -6.0, 1.4)
	var t := _ring.create_tween()
	t.tween_property(_ring_mat, "albedo_color:a", 0.0, 0.8)
	defused.emit(self)


## The timer ran out.
func explode() -> void:
	if done or exploded:
		return
	exploded = true
	if _snd:
		_snd.stop()
	Fx.explosion(global_position, 2.0)
	Fx.shockwave(global_position, 8.0, Color(1.0, 0.45, 0.15), 0.6)
	Sfx.play("explosion", global_position, 6.0, 0.8, 0.0)
	Game.shake(0.8)
	Game.rumble(0.8, 1.0, 0.6)
	Combat.blast(null, global_position, 7.0, 160.0, "blast", 10.0, 12.0, -1)
	visible = false
