class_name Pickup
extends Node3D
## Dropped items. "ration" restores health, "banner" fills the Fury gauge, "supply" refills the
## sub-weapon pouch (Molotovs, smoke, dynamite, flares).

var kind := "ration"
var life := 45.0
var _t := 0.0
var _body: Node3D


func _ready() -> void:
	_body = Node3D.new()
	add_child(_body)
	var mat := StandardMaterial3D.new()
	mat.emission_enabled = true
	mat.emission_energy_multiplier = 1.5
	if kind == "ration":
		var box := BoxMesh.new()
		box.size = Vector3(0.55, 0.32, 0.4)
		mat.albedo_color = Color(0.75, 0.55, 0.3)
		mat.emission = Color(0.5, 0.35, 0.1)
		_add(box, mat, Vector3.ZERO)
		var band := BoxMesh.new()
		band.size = Vector3(0.58, 0.08, 0.42)
		var bm := StandardMaterial3D.new()
		bm.albedo_color = Color(0.85, 0.1, 0.1)
		_add(band, bm, Vector3.ZERO)
	elif kind == "supply":
		var crate := BoxMesh.new()
		crate.size = Vector3(0.62, 0.36, 0.42)
		mat.albedo_color = Color(0.36, 0.4, 0.24)
		mat.emission = Color(0.25, 0.3, 0.1)
		_add(crate, mat, Vector3.ZERO)
		var lid := BoxMesh.new()
		lid.size = Vector3(0.66, 0.06, 0.46)
		var lm := StandardMaterial3D.new()
		lm.albedo_color = Color(0.22, 0.24, 0.16)
		_add(lid, lm, Vector3(0, 0.2, 0))
		for x in [-0.14, 0.0, 0.14]:   # bottle necks poking out
			var neck := CylinderMesh.new()
			neck.top_radius = 0.025
			neck.bottom_radius = 0.035
			neck.height = 0.16
			var nm := StandardMaterial3D.new()
			nm.albedo_color = Color(0.3, 0.45, 0.25)
			_add(neck, nm, Vector3(x, 0.3, 0.08))
	else:
		var pole := CylinderMesh.new()
		pole.top_radius = 0.03
		pole.bottom_radius = 0.03
		pole.height = 1.1
		var pm := StandardMaterial3D.new()
		pm.albedo_color = Color(0.3, 0.2, 0.12)
		_add(pole, pm, Vector3(0, 0.3, 0))
		var flag := BoxMesh.new()
		flag.size = Vector3(0.5, 0.32, 0.02)
		mat.albedo_color = Color(0.85, 0.1, 0.1)
		mat.emission = Color(0.9, 0.1, 0.05)
		_add(flag, mat, Vector3(0.26, 0.68, 0))
	var light := OmniLight3D.new()
	light.light_color = Color(1.0, 0.6, 0.3) if kind == "ration" else (Color(0.7, 1.0, 0.4) if kind == "supply"
			else Color(1.0, 0.2, 0.1))
	light.light_energy = 1.5
	light.omni_range = 3.0
	light.position = Vector3(0, 0.8, 0)
	add_child(light)


func _add(mesh: Mesh, mat: Material, pos: Vector3) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	_body.add_child(mi)


func _process(delta: float) -> void:
	_t += delta
	life -= delta
	_body.rotation.y += delta * 2.0
	_body.position.y = 0.6 + sin(_t * 3.0) * 0.12
	if life < 5.0:
		visible = fmod(_t, 0.3) < 0.2
	if life <= 0.0:
		queue_free()
		return
	var p := Game.player as Player
	if p and not p.dead and p.global_position.distance_to(global_position) < 1.7:
		if kind == "ration":
			p.heal(p.max_hp * 0.3)
			Game.say("Ration: +30% health", Game.COL_GOOD)
		elif kind == "supply":
			var got := p.resupply()
			if got == "":
				return   # pouch full: leave the crate for later
			Game.say("Supplies: " + got, Color(0.75, 1.0, 0.5))
		else:
			p.add_fury(50.0)
			Game.say("Rebel banner: Fury +50", Color(1.0, 0.4, 0.3))
		Sfx.play("pickup", null, -2.0)
		queue_free()
