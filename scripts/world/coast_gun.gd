class_name CoastGun
extends Node3D
## The Directorate's own coastal gun, turned on its cruiser. Three dockers serve it: two bring the shell on the trolley,
## the third works the breech. They only work while no soldier is near the gun; once it is loaded the hero fires it by
## standing on the ring behind it for a moment. This node stands in the gun's centre and looks north, over the sea (-z).

signal fired(shot: int)

const LOAD := 21.0               # seconds to load the next shell
const CLEAR := 11.0              # metres: the dockers take cover while a soldier is this near
const RING := Vector3(-4.8, 0, 8.6)
const RING_R := 2.4
const HOLD := 1.0                # seconds on the ring
const WAY := [Vector3(8.6, 0, 9.2), Vector3(5.0, 0, 10.4), Vector3(1.6, 0, 8.4), Vector3(0.7, 0, 5.6)]   # the trolley's
const RECOIL := 0.8

var manned := false              # the dockers are at the gun
var loaded := 1.0                # 0..1: the shell on its way into the breech
var shots := 0
var stalled := false             # soldiers keep the dockers from their work
var hold := 0.0                  # how long the hero has stood on the ring
var target: Node3D               # what it is laid on
var gun: Node3D                  # the model
var level: Level
var _mount: Node3D
var _barrel: Node3D
var _tube: Node3D
var _muzzle: Node3D
var _tube_rest := Vector3.ZERO
var _flash: Array = []           # [quad, metres ahead of the muzzle]
var _crew: Array = []            # [node, AnimationPlayer, model]
var _trolley: Node3D
var _shell: Node3D
var _ring: MeshInstance3D
var _ring_mat: StandardMaterial3D
var _check := 0.0
var _said := 0
var _busy := false               # a shot is being fired
var _t := 0.0
var _way_len := [0.0]


static func create(lv: Level, model: Node3D, at: Vector3) -> CoastGun:
	var g := CoastGun.new()
	g.name = "CoastGun"
	g.level = lv
	g.gun = model
	g.position = at
	lv.add_child(g)
	g._rig()
	return g


func _rig() -> void:
	_mount = gun.find_child("mount", true, false) as Node3D
	_barrel = gun.find_child("barrel", true, false) as Node3D
	_tube = gun.find_child("tube", true, false) as Node3D
	_muzzle = gun.find_child("muzzle*", true, false) as Node3D
	if _tube:
		_tube_rest = _tube.position
	for f in [["flash", 9.0, 0.4, Color(3.4, 2.4, 1.3)], ["glow", 9.0, 1.6, Color(2.6, 1.5, 0.6)], ["glow", 6.0, 4.4, Color(2.8, 1.8, 0.8)],
			["glow", 4.0, 6.8, Color(2.2, 1.2, 0.5)]]:
		_flash.append(_glow(f[0], f[1], f[2], f[3]))
	for i in range(1, WAY.size()):
		_way_len.append(float(_way_len[-1]) + (WAY[i] as Vector3).distance_to(WAY[i - 1]))
	_ring = MeshInstance3D.new()
	_ring.mesh = FxAssets.quad("ground_ring", RING_R * 2.0 / 0.84, RING_R * 2.0 / 0.84, true)
	_ring_mat = (FxAssets.mat("ground_ring") as StandardMaterial3D).duplicate() as StandardMaterial3D
	_ring_mat.vertex_color_use_as_albedo = false
	_ring.material_override = _ring_mat
	_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_ring.position = RING + Vector3(0, 0.1, 0)
	_ring.visible = false
	add_child(_ring)


## A part of the flash: a quad of light that stands ahead of the muzzle while the gun goes off.
func _glow(what: String, size: float, ahead: float, light: Color) -> Array:
	var q := MeshInstance3D.new()
	q.mesh = FxAssets.quad(what, size)
	var mat := (FxAssets.mat(what) as StandardMaterial3D).duplicate() as StandardMaterial3D
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	mat.billboard_keep_scale = true
	mat.vertex_color_use_as_albedo = false
	mat.albedo_color = light
	q.material_override = mat
	q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	q.visible = false
	(_muzzle if _muzzle else gun).add_child(q)
	q.position = Vector3(0, 0, ahead)
	return [q, light]


## The dockers take the gun over. The first shell is in it already: the crew was about to use it.
func take_over() -> void:
	if manned:
		return
	manned = true
	for c in [["worker_b", Vector3(-1.9, 0, 4.4), 150.0], ["worker_a", Vector3(9.6, 0, 9.6), -100.0], ["worker_a", Vector3(9.4, 0, 8.4), -90.0]]:
		_crew.append(_hand(c[0], c[1], c[2]))
	_trolley = level.place("shell_trolley", WAY[0], 0.0, false, self)
	_shell = level.place("heavy_shell", Vector3(0, 0.75, 0), 0.0, false, self)
	_shell.visible = false
	loaded = 1.0
	Game.say("The dockers man the gun - and there is a shell in the breech!", Game.COL_GOOD)


func _hand(model: String, at: Vector3, yaw: float) -> Array:
	var n := Game.model(model).instantiate() as Node3D
	CharShading.apply(n)
	FaceLife.add(n, model)
	add_child(n)
	n.position = at
	n.rotation.y = deg_to_rad(yaw)
	var an := n.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if an:
		for k in an.get_animation_list():
			if Game.anim_meta(model, k).get("loop", false):
				an.get_animation(k).loop_mode = Animation.LOOP_LINEAR
	return [n, an, model]


func _act(c: Array, n: String, pace := 1.0) -> void:
	var an := c[1] as AnimationPlayer
	if an and an.has_animation(n) and (an.current_animation != n or not an.is_playing()):
		an.play(n, 0.25)
	if an:
		an.speed_scale = pace


## Whether it waits for the hero to fire it.
func ready_to_fire() -> bool:
	return manned and loaded >= 1.0 and not _busy and shots < 3


func ring_pos() -> Vector3:
	return global_position + RING


func _physics_process(delta: float) -> void:
	_t += delta
	_lay(delta)
	if not manned:
		return
	_check -= delta
	if _check <= 0.0:
		_check = 0.25
		stalled = false
		for u in Game.units_near(global_position + Vector3(0, 0, 4.0), CLEAR, Game.TEAM_REGIME):
			if not u.dead and not u.puppet and u.ground_y < 1.0:
				stalled = true
				break
	var film := Game.cinematic
	if loaded < 1.0 and not stalled and not film and not _busy:
		var was := loaded
		loaded = minf(1.0, loaded + delta / LOAD)
		for m in [0.62, 0.78, 0.9]:
			if was < m and loaded >= m:
				Sfx.event("gun_load", global_position + Vector3(0, 1.4, 4.0), 0.0, 0.94 + 0.06 * randf())
		if loaded >= 1.0:
			Sfx.play("whistle", global_position, -4.0, 1.2, 0.0)
			Game.say("LOADED! Get to the ring and fire!", Game.COL_GOLD)
	_serve(delta)
	_ring.visible = ready_to_fire() and not film
	if not _ring.visible:
		hold = 0.0
		return
	var pl := Game.player as Unit
	var on := is_instance_valid(pl) and not pl.dead and Vector2(pl.global_position.x - global_position.x - RING.x,
			pl.global_position.z - global_position.z - RING.z).length() < RING_R
	hold = hold + delta if on else maxf(0.0, hold - delta)
	_ring_mat.albedo_color = Color(0.4, 1.0, 0.5, 0.95) if on else Color(1.0, 0.8, 0.25, 0.65 + 0.3 * sin(_t * 5.0))
	if hold >= HOLD:
		shoot()


## Laid on the cruiser: the mount turns, the barrel rises (it comes down to be loaded).
func _lay(delta: float) -> void:
	if _mount == null or not is_instance_valid(target):
		return
	var to := gun.to_local(target.global_position)
	_mount.rotation.y = rotate_toward(_mount.rotation.y, atan2(to.x, to.z) if manned else 0.0, 0.25 * delta)
	if _barrel:
		var up := 11.0 if loaded >= 1.0 else 1.5
		_barrel.rotation.x = rotate_toward(_barrel.rotation.x, deg_to_rad(-up), 0.12 * delta)


## Where the trolley is after the part `k` of its way.
func _along(k: float) -> Vector3:
	var d := k * float(_way_len[-1])
	var i := 0
	while i < WAY.size() - 2 and d > float(_way_len[i + 1]):
		i += 1
	return (WAY[i] as Vector3).lerp(WAY[i + 1], clampf((d - float(_way_len[i])) / (float(_way_len[i + 1]) - float(_way_len[i])), 0.0, 1.0))


## What the dockers do: the trolley there and back, the shell into the breech; heads down while there is fighting.
func _serve(delta: float) -> void:
	var there := smoothstep(0.08, 0.55, loaded) * (1.0 - smoothstep(0.72, 1.0, loaded))
	var at := _along(there)
	var ahead := _along(minf(there + 0.03, 1.0)) - _along(maxf(there - 0.03, 0.0))
	var yaw := atan2(ahead.x, ahead.z)
	var moving := loaded < 1.0 and not stalled and there > 0.01 and there < 0.99
	_trolley.position = at
	_trolley.rotation.y = lerp_angle(_trolley.rotation.y, yaw, 1.0 - exp(-6.0 * delta))
	var back := -Vector3(sin(yaw), 0, cos(yaw))
	var side := Vector3(cos(yaw), 0, -sin(yaw))
	for i in [1, 2]:
		var n: Node3D = _crew[i][0]
		var want := at + back * 1.25 + side * (0.45 if i == 1 else -0.45)
		if stalled:
			_act(_crew[i], "cower")
			continue
		n.position = n.position.move_toward(want, 3.2 * delta)
		n.rotation.y = lerp_angle(n.rotation.y, yaw, 1.0 - exp(-8.0 * delta))
		_act(_crew[i], "walk" if moving else ("pull" if loaded < 0.12 else ("cheer" if shots >= 3 else "idle")))
	_act(_crew[0], "cower" if stalled else ("pull" if loaded > 0.6 and loaded < 1.0 else ("wave" if ready_to_fire() else ("cheer" if shots >= 3 else "idle"))))
	# the shell: on the trolley, up onto the tray, into the breech
	_shell.visible = loaded < 0.92
	var on_top := at + Vector3(0, 0.78, 0)
	var tray := Vector3(0, 1.75, 3.6)
	var up := smoothstep(0.6, 0.76, loaded)
	_shell.position = on_top.lerp(tray, up) + Vector3(0, 0.5 * sin(up * PI), 0) + Vector3(0, 0, -2.0 * smoothstep(0.8, 0.92, loaded))
	_shell.rotation.y = lerp_angle(yaw, PI, up)


## The hero pulls the lanyard.
func shoot() -> void:
	if not ready_to_fire():
		return
	_busy = true
	shots += 1
	hold = 0.0
	_ring.visible = false
	fired.emit(shots)


## The shot itself: flash, smoke and thunder, and the tube flies back.
func report() -> void:
	var mz: Vector3 = _muzzle.global_position if _muzzle else global_position + Vector3(0, 3, -8)
	var way: Vector3 = -global_basis.z
	if _barrel:
		way = _barrel.global_basis.z.normalized()
	Sfx.event("coast_gun", mz)
	for f in _flash:
		var q: MeshInstance3D = f[0]
		var mat := q.material_override as StandardMaterial3D
		q.visible = true
		q.scale = Vector3.ONE * 0.7
		mat.albedo_color = f[1]
		var out := create_tween()
		out.tween_property(q, "scale", Vector3.ONE * 1.25, 0.05)
		out.tween_property(mat, "albedo_color", Color(0, 0, 0, 0), 0.13)
		out.tween_callback(q.hide)
	Fx.muzzle_flash(mz + way * 0.6, way)
	Fx.flash_light(mz + way * 1.5, Color(1.0, 0.78, 0.48), 14.0, 34.0, 0.22)
	Fx.dust(global_position + Vector3(0, 0.1, -6), 2.4)
	_smoke(mz, way)
	Game.shake(1.0)
	Game.rumble(0.9, 1.0, 0.5)
	get_tree().call_group("birds", "bang", global_position, 90.0)
	if _tube:
		var t := create_tween()
		t.tween_property(_tube, "position", _tube_rest - Vector3(0, 0, RECOIL), 0.07).set_ease(Tween.EASE_OUT)
		t.tween_property(_tube, "position", _tube_rest, 1.5).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


## One ball of smoke rolls out over the water and is gone in three seconds.
func _smoke(at: Vector3, way: Vector3) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.local_coords = false
	p.amount = 24
	p.lifetime = 3.0
	p.explosiveness = 0.92
	p.mesh = FxAssets.quad("smoke", 3.8)
	p.direction = way
	p.spread = 14.0
	p.initial_velocity_min = 4.0
	p.initial_velocity_max = 27.0
	p.damping_min = 10.0
	p.damping_max = 15.0
	p.gravity = Vector3(1.2, 0.8, -1.0)
	p.angle_max = 360.0
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.2
	p.scale_amount_curve = FxAssets.curve([Vector2(0, 0.3), Vector2(0.3, 0.9), Vector2(1, 1.7)])
	p.color_ramp = FxAssets.grad([0.0, 0.05, 0.4, 1.0], [Color(1.0, 0.85, 0.6, 0.0), Color(0.9, 0.84, 0.76, 0.9),
		Color(0.84, 0.83, 0.82, 0.5), Color(0.88, 0.9, 0.93, 0.0)])
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(p)
	p.global_position = at + way
	p.emitting = true
	get_tree().create_timer(4.0, false).timeout.connect(p.queue_free)


## The next shell is wanted (or, after the third, no more).
func reload() -> void:
	_busy = false
	if shots < 3:
		loaded = 0.0
