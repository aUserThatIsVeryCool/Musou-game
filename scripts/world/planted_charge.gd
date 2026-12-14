class_name PlantedCharge
extends Node3D
## A demolition charge the Directorate's sappers have planted (Foundry: on the blast furnace). The hero
## defuses it by standing next to it for a few seconds; if the mission timer runs out first it blows up.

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
var _t := 0.0


func _ready() -> void:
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
	_light = OmniLight3D.new()
	_light.light_color = Color(1.0, 0.15, 0.1)
	_light.light_energy = 2.0
	_light.omni_range = 4.0
	_light.position = Vector3(0, 0.8, 0)
	add_child(_light)
	_ring = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = RADIUS - 0.12
	tm.outer_radius = RADIUS
	tm.rings = 40
	tm.ring_segments = 4
	_ring.mesh = tm
	_ring_mat = StandardMaterial3D.new()
	_ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ring_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_ring_mat.albedo_color = Color(1.0, 0.5, 0.15, 0.6)
	_ring.material_override = _ring_mat
	_ring.scale = Vector3(1, 0.05, 1)
	_ring.position.y = 0.07
	add_child(_ring)
	_snd = Sfx.loop3d(self, "fuse_hiss", -10.0, 18.0, 3.0)


func _physics_process(delta: float) -> void:
	if done or exploded:
		return
	_t += delta
	_light.light_energy = 2.5 if fmod(_t, 0.8) < 0.15 else 0.3
	var pl := Game.player as Unit
	if pl and not pl.dead and not Game.cinematic and \
			Vector2(pl.global_position.x - global_position.x, pl.global_position.z - global_position.z).length() < RADIUS:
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
