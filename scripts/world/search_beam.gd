class_name SearchBeam
extends Node3D
## A sweeping searchlight: a real spot light that throws a soft, hot-centred pool on whatever it hits, a
## beam of lit air (two tapered cones: a bright core and a faint halo, see FxAssets BEAM_SHADER) and the
## glare of the lamp, which only blinds when the lamp looks at the camera.
## The pool patrols between points, easing into each turn; if it rests on the hero (not hidden in smoke)
## for `spot_time` seconds, `spotted` fires and the beam locks on and follows for a while.
## Used by the searchlight towers of Blackwater Prison and the Foundry's spotter balloon.

signal spotted(pos: Vector3)

const POOL_R := 4.2            # the pool's radius on the ground (the hero is spotted inside 0.9 of it)
const RUN_ON := 1.45           # the cones run on past the aim point into the ground, which hides their ends
const ALARM := Color(1.0, 0.3, 0.2)
const LIGHT_AHEAD := 1.8         # metres between the lens and the light that throws the pool
const VOLUMETRIC_CONES := 0.4    # the painted cones' strength while the volumetric fog is on (High)
const FOG_ENERGY := 0.6          # how strongly the lamp lights the volumetric fog

var path: Array = []           # ground points the beam sweeps between
var speed := 6.0
var spot_time := 0.9
var color := Color(1.0, 0.96, 0.82)
var active := true
var source: Node3D             # the light sits at source's global position (+ offset)
var offset := Vector3.ZERO
var lens_r := 0.3              # radius of the lamp's front glass (where the beam starts)
var head: Node3D               # optional model part that turns towards the pool
var aim := Vector3.ZERO        # where the pool is now
var _vel := Vector3.ZERO
var _i := 0
var _seen := 0.0
var _lock := 0.0
var _cool := 0.0
var _light: SpotLight3D
var _core: MeshInstance3D
var _halo: MeshInstance3D
var _core_mat: ShaderMaterial
var _halo_mat: ShaderMaterial
var _glare: MeshInstance3D
var _streak: MeshInstance3D
var _glare_mat: StandardMaterial3D
var _streak_mat: StandardMaterial3D
var _hum: AudioStreamPlayer3D
static var _pool_tex: ImageTexture


func _ready() -> void:
	_light = SpotLight3D.new()
	_light.light_color = color
	_light.light_energy = 5.5
	_light.light_specular = 0.6
	_light.spot_attenuation = 0.0   # no fall-off with distance: a searchlight's beam barely spreads
	_light.spot_angle_attenuation = 0.6
	_light.light_projector = _pool_texture()
	# figures caught in the pool throw long shadows (one shadow map per lamp: High quality only)
	_light.shadow_enabled = Settings.quality >= 2
	_light.shadow_bias = 0.06
	_light.shadow_normal_bias = 1.2
	_light.light_volumetric_fog_energy = FOG_ENERGY
	add_child(_light)
	_core = _cone()
	_core_mat = _core.material_override
	_core_mat.set_shader_parameter("edge", 2.6)
	_core_mat.set_shader_parameter("dust", 0.55)
	_halo = _cone()
	_halo_mat = _halo.material_override
	_halo_mat.set_shader_parameter("edge", 1.1)
	_halo_mat.set_shader_parameter("dust", 0.3)
	_halo_mat.set_shader_parameter("scatter", 1.0)
	# the glare of the lamp and the streak it draws across the lens of whoever it looks at
	_glare_mat = _flare_mat("star")
	_glare = MeshInstance3D.new()
	_glare.mesh = FxAssets.quad("flash", 1.0)
	_glare.material_override = _glare_mat
	_streak_mat = _flare_mat("glow")
	_streak = MeshInstance3D.new()
	_streak.mesh = FxAssets.quad("glow", 1.0)
	_streak.material_override = _streak_mat
	for m in [_glare, _streak]:
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(m)
		m.top_level = true
	_light.top_level = true
	if not path.is_empty():
		aim = path[0]


func _cone() -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var cm := CylinderMesh.new()   # tapered in the shader
	cm.top_radius = 1.0
	cm.bottom_radius = 1.0
	cm.height = 1.0
	cm.cap_top = false
	cm.cap_bottom = false
	cm.radial_segments = 24
	cm.rings = 6
	mi.mesh = cm
	var mat := ShaderMaterial.new()
	mat.shader = FxAssets.shader("beam")
	mat.set_shader_parameter("reach", 1.0 / RUN_ON)
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.top_level = true
	add_child(mi)
	return mi


func _flare_mat(tex_name: String) -> StandardMaterial3D:
	var m := (FxAssets.mat("glow") as StandardMaterial3D).duplicate() as StandardMaterial3D
	m.albedo_texture = FxAssets.tex(tex_name)
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.billboard_keep_scale = true
	m.vertex_color_use_as_albedo = false
	m.albedo_color = Color(1.5, 1.45, 1.3, 0.0)
	return m


## The light's projector: a hot centre, an even plateau and a soft rim (a carbon arc behind a parabolic
## mirror), so the pool has a readable edge without a hard line.
static func _pool_texture() -> ImageTexture:
	if _pool_tex == null:
		var n := 128
		var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
		for y in n:
			for x in n:
				var d := Vector2(x + 0.5 - n * 0.5, y + 0.5 - n * 0.5).length() / (n * 0.5)
				var v := 0.55 + 0.45 * exp(-d * d * 9.0)          # hot centre over the plateau
				v *= 1.0 - smoothstep(0.74, 0.98, d)              # soft rim
				v += 0.06 * (1.0 - smoothstep(0.98, 1.0, d))      # faint spill just outside it
				v = clampf(v, 0.0, 1.0)
				img.set_pixel(x, y, Color(v, v, v, 1.0))
		_pool_tex = ImageTexture.create_from_image(img)
	return _pool_tex


func set_active(on: bool) -> void:
	active = on
	for n in [_light, _core, _halo, _glare, _streak]:
		n.visible = on


func _physics_process(delta: float) -> void:
	if not active or source == null or not is_instance_valid(source):
		return
	var origin := source.global_position + offset
	var pl := Game.player as Unit
	var target := aim
	_cool -= delta
	var hidden: bool = pl != null and pl.unseen()     # just another soldier in the light
	var locked := _lock > 0.0 and pl and not pl.dead and not hidden
	if locked:
		_lock -= delta
		target = pl.global_position
	elif not path.is_empty():
		_i = _i % path.size()
		target = path[_i]
		if Vector2(aim.x - target.x, aim.z - target.z).length() < 1.5:
			_i = (_i + 1) % path.size()
	# steer the pool: full speed on the long runs, easing into each turn (an operator swinging a heavy lamp)
	var to := target - aim
	to.y = 0.0
	var sp := speed * (1.7 if locked else 1.0)
	var want := to.normalized() * sp * clampf(to.length() / 3.0, 0.25, 1.0) if to.length() > 0.05 else Vector3.ZERO
	_vel = _vel.move_toward(want, sp * (2.6 if locked else 1.6) * delta)
	aim += _vel * delta
	aim.y = 0.0
	# detection
	if pl and not pl.dead and not hidden and not Game.cinematic:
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
	var dir := down / len
	var alarm := _lock > 0.0
	var warn := clampf(_seen / maxf(0.1, spot_time), 0.0, 1.0)   # the hero is being picked out
	var col := ALARM if alarm else color.lerp(Color(1.0, 0.86, 0.6), warn * 0.6)
	# the light: its cone always covers the pool. It starts a little in front of the lens, so the lamp, its
	# glazing strips and the tower's railing do not shadow the pool
	var lit := minf(LIGHT_AHEAD, len * 0.5)
	_light.global_position = origin + dir * lit
	_light.look_at(aim, Vector3.UP if absf(dir.y) < 0.99 else Vector3.FORWARD)
	_light.spot_range = (len - lit) * 1.5 + 6.0
	_light.spot_angle = rad_to_deg(atan(POOL_R * 1.08 / (len - lit)))
	_light.light_color = col
	_light.light_energy = (4.5 if alarm else 5.5) * (1.0 + warn * 0.5)
	# the beam: from the lens out past the aim point into the ground
	var far_r := POOL_R * RUN_ON
	var cone_len := len * RUN_ON
	var yax := -dir
	var xax := yax.cross(Vector3.FORWARD if absf(yax.z) < 0.9 else Vector3.RIGHT).normalized()
	var zax := xax.cross(yax).normalized()
	var mid := origin + dir * cone_len * 0.5
	var a := 0.085 if alarm else 0.06 + warn * 0.03
	if Atmosphere.enabled():
		a *= VOLUMETRIC_CONES   # the real light in the volumetric fog draws most of the beam
	_core.global_transform = Transform3D(Basis(xax * far_r * 0.7, yax * cone_len, zax * far_r * 0.7), mid)
	_core_mat.set_shader_parameter("top_r", lens_r * 0.9 / (far_r * 0.7))
	_core_mat.set_shader_parameter("color", Color(col, a))
	_halo.global_transform = Transform3D(Basis(xax * far_r, yax * cone_len, zax * far_r), mid)
	_halo_mat.set_shader_parameter("top_r", lens_r * 1.6 / far_r)
	_halo_mat.set_shader_parameter("color", Color(col, a * 0.25))
	# the glare: a lit lens from the side, blinding straight down the beam, nothing from behind the lamp
	var lens := origin + dir * 0.06
	var cam := get_viewport().get_camera_3d()
	var on := 0.0
	var k := -1.0
	if cam:
		k = (cam.global_position - lens).normalized().dot(dir)
		on = clampf((k - 0.6) / 0.4, 0.0, 1.0)
		on *= on
	var side := clampf((k + 0.15) / 0.5, 0.0, 1.0)
	_glare.global_position = lens
	_glare.scale = Vector3.ONE * (lens_r * 3.2 + 4.6 * on)
	_glare_mat.albedo_color = Color(col.r * 1.6, col.g * 1.5, col.b * 1.35, 0.35 * side + 0.65 * on)
	_streak.global_position = lens
	_streak.scale = Vector3(lens_r * 4.0 + 13.0 * on, 0.18 + 0.5 * on, 1.0)
	_streak_mat.albedo_color = Color(col.r * 1.3, col.g * 1.3, col.b * 1.4, 0.55 * on)
	_streak.visible = active and on > 0.01
	if head and is_instance_valid(head):
		head.look_at(head.global_position * 2.0 - aim, Vector3.UP)   # the lamp's +Z faces the pool
