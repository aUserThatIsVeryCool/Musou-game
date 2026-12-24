class_name Atmosphere
extends Node3D
## Volumetric fog. It is the most expensive effect in the game, so it runs on High graphics quality only:
## - a thin haze in the air, so searchlights, street lamps, fires and muzzle flashes throw visible beams,
##   cones and halos into it (every light lights the fog);
## - ground mist that hangs in the streets around the camera, drifting slowly: thick in the dead of night,
##   thinning out towards dawn, a little heavier in the rain;
## - gun smoke: shots, blasts and the dust of a big fight collect in the street (cells of SMOKE_CELL metres)
##   and hang there as a haze before they thin out.
## How much of it there is, is the player's choice (Settings.fog, LEVELS): Light keeps the air round the hero
## clear, so nothing hides the fight; Off turns the volumetric fog off altogether.
## Below High nothing here runs: the ordinary distance fog and the particle smoke stay as they were.
## Battles make one (BattleBase), the title screen another with a fixed night (`night`).

const SMOKE_CELL := 12.0       # metres: the street is split into cells that collect gun smoke
const SMOKE_MAX := 12          # fog volumes for gun smoke at once (the smokiest cells near the camera)
## Settings.fog -> [ground mist, haze in the air, gun smoke (shares of the full amount), seconds for gun smoke to
## thin to about a third, radius of the clear air round the hero (m)]
const LEVELS := [
	[0.0, 0.0, 0.0, 10.0, 0.0],
	[0.3, 0.5, 0.2, 12.0, 20.0],
	[1.0, 1.0, 1.0, 38.0, 0.0],
]
const SMOKE_DENSITY := 0.06     # fog density of a cell with one unit of smoke
const SMOKE_GLOW := 0.3        # how bright the smoke is by itself (the fog weighs it by the density)
const SMOKE_RANGE := 75.0      # cells further from the camera than this are not drawn
const MIST_SIZE := Vector3(160.0, 40.0, 160.0)
const LAMP_FOG := 2.6         # street lamps light the fog this much more than they light the street
const FIRE_FOG := 2.0

## The air around the camera: ground mist, denser near the ground (exponential over `height` metres) and
## broken into slow drifting banks by a world-space noise (so the banks stay put while the volume follows the
## camera), over a thinner haze that fades with height over `air_height` metres (the lamps and searchlights
## shine through it). Faded out towards the sides of the volume.
const MIST_SHADER := "
shader_type fog;
uniform float density = 0.04;
uniform float air = 0.01;
uniform vec3 albedo : source_color = vec3(0.85, 0.86, 0.9);
uniform vec3 emission : source_color = vec3(0.0);
uniform float height = 1.8;
uniform float air_height = 14.0;
uniform float floor_y = 0.0;
uniform vec3 hero = vec3(0.0);
uniform float clear_r = 0.0;       // no mist this close to the hero (0: everywhere)
uniform sampler3D noise : repeat_enable, filter_linear;

void fog() {
	float h = max(WORLD_POSITION.y - floor_y, 0.0);
	vec3 p = WORLD_POSITION * vec3(0.03, 0.07, 0.03) + vec3(TIME * 0.004, -TIME * 0.0015, TIME * 0.0025);
	float n = texture(noise, p).r * 0.65 + texture(noise, p * 2.7 + 0.37).r * 0.35;
	float d = density * exp(-h / height) * mix(0.2, 1.7, smoothstep(0.32, 0.72, n));
	if (clear_r > 0.0) {
		d *= smoothstep(clear_r * 0.5, clear_r * 1.6, distance(WORLD_POSITION.xz, hero.xz));
	}
	d += air * exp(-h / air_height) * mix(0.7, 1.3, n);
	vec2 e = abs(UVW.xz * 2.0 - 1.0);
	d *= 1.0 - smoothstep(0.75, 1.0, max(e.x, e.y));
	DENSITY = d;
	ALBEDO = albedo;
	EMISSION = emission;
}
"

## Gun smoke: a soft ellipsoid of haze, thicker low down, torn into wisps by the same noise.
const SMOKE_SHADER := "
shader_type fog;
uniform float density = 0.0;
uniform vec3 albedo : source_color = vec3(0.62, 0.6, 0.57);
uniform vec3 glow = vec3(0.0);   // linear: a faint grey of its own, so the smoke reads in the dark too
uniform vec3 hero = vec3(0.0);
uniform float clear_r = 0.0;
uniform sampler3D noise : repeat_enable, filter_linear;

void fog() {
	vec3 q = UVW * 2.0 - 1.0;
	float r = length(q * vec3(1.0, 0.8, 1.0));
	float shape = 1.0 - smoothstep(0.35, 1.0, r);
	shape *= mix(1.0, 0.55, clamp(q.y * 0.5 + 0.5, 0.0, 1.0));
	vec3 p = WORLD_POSITION * 0.07 + vec3(TIME * 0.012, TIME * 0.004, -TIME * 0.008);
	float n = texture(noise, p).r * 0.6 + texture(noise, p * 2.3 + 0.61).r * 0.4;
	float k = shape * mix(0.2, 1.5, smoothstep(0.3, 0.75, n));
	if (clear_r > 0.0) {
		k *= smoothstep(clear_r * 0.5, clear_r, distance(WORLD_POSITION.xz, hero.xz));
	}
	DENSITY = density * k;
	ALBEDO = albedo;
	EMISSION = glow * k;
}
"

static var _me: Atmosphere = null
static var _noise: NoiseTexture3D
static var _shaders := {}

var env: Environment
var day: DayCycle             # null on the title screen
var weather: Weather
var night := 0.8              # the title screen's mist (0 none .. 1 the dead of night)
var floor_y := 0.0
var mist_scale := 1.0
var air_scale := 1.0          # how hazy the air of this stage is (sea air at noon: hardly at all)
var _can := false              # only the Forward+ renderer has fog volumes
var _on := false
var _mist: FogVolume
var _mist_mat: ShaderMaterial
var _cells: Dictionary = {}   # Vector2i -> smoke amount (0 .. 2)
var _puffs: Array[FogVolume] = []
var _puff_cell: Array = []    # the cell each puff shows (or null)
var _puff_dens: PackedFloat32Array = []
var _puff_want: PackedFloat32Array = []
var _scan := 0.0
var _ticks := 0


## True when volumetric fog is on (High quality, Forward+ renderer).
static func enabled() -> bool:
	return _me != null and is_instance_valid(_me) and _me._on


## Shots, blasts and fighting add smoke to the air around `pos`: a rifle shot about 0.025, a grenade 0.4.
static func add_smoke(pos: Vector3, amount: float) -> void:
	if not enabled():
		return
	var k := Vector2i(floori(pos.x / SMOKE_CELL), floori(pos.z / SMOKE_CELL))
	_me._cells[k] = minf(2.0, float(_me._cells.get(k, 0.0)) + amount)


static func noise() -> NoiseTexture3D:
	if _noise == null:
		var fn := FastNoiseLite.new()
		fn.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		fn.frequency = 0.06
		fn.fractal_octaves = 3
		fn.seed = 7
		_noise = NoiseTexture3D.new()
		_noise.width = 48
		_noise.height = 48
		_noise.depth = 48
		_noise.seamless = true
		_noise.noise = fn
	return _noise


static func _shader(n: String) -> Shader:
	if not _shaders.has(n):
		var s := Shader.new()
		s.code = MIST_SHADER if n == "mist" else SMOKE_SHADER
		_shaders[n] = s
	return _shaders[n]


func setup(e: Environment, dc: DayCycle = null, w: Weather = null) -> void:
	env = e
	day = dc
	weather = w
	_me = self
	add_to_group("atmosphere")
	_can = RenderingServer.get_current_rendering_method() == "forward_plus" and DisplayServer.get_name() != "headless"
	if _can:
		_make_volumes()
	if not Game.ko_changed.is_connected(_on_ko):
		Game.ko_changed.connect(_on_ko)
	apply_quality()


func _make_volumes() -> void:
	_mist = FogVolume.new()
	_mist.shape = RenderingServer.FOG_VOLUME_SHAPE_BOX
	_mist.size = MIST_SIZE
	_mist_mat = ShaderMaterial.new()
	_mist_mat.shader = _shader("mist")
	_mist_mat.set_shader_parameter("noise", noise())
	_mist.material = _mist_mat
	add_child(_mist)
	for i in SMOKE_MAX:
		var f := FogVolume.new()
		f.shape = RenderingServer.FOG_VOLUME_SHAPE_ELLIPSOID
		f.size = Vector3(SMOKE_CELL * 2.0, 7.0, SMOKE_CELL * 2.0)
		var m := ShaderMaterial.new()
		m.shader = _shader("smoke")
		m.set_shader_parameter("noise", noise())
		f.material = m
		f.visible = false
		add_child(f)
		_puffs.append(f)
		_puff_cell.append(null)
	_puff_dens.resize(SMOKE_MAX)
	_puff_want.resize(SMOKE_MAX)


func _exit_tree() -> void:
	if _me == self:
		_me = null


## Settings.apply_graphics calls this (group "atmosphere") when the quality changes.
func apply_quality() -> void:
	_on = _can and Settings.quality >= 2 and Settings.fog > 0
	if env == null:
		return
	env.volumetric_fog_enabled = _on
	if _on:
		env.volumetric_fog_density = 0.0015
		env.volumetric_fog_anisotropy = 0.55       # light scatters forwards: beams glow towards the camera
		env.volumetric_fog_length = 90.0
		env.volumetric_fog_detail_spread = 2.0
		env.volumetric_fog_ambient_inject = 0.7
		env.volumetric_fog_sky_affect = 0.0
		env.volumetric_fog_gi_inject = 0.0
		env.volumetric_fog_temporal_reprojection_enabled = true
		env.volumetric_fog_temporal_reprojection_amount = 0.85
	if _mist:
		_mist.visible = _on
	for i in _puffs.size():
		_puffs[i].visible = false
		_puff_cell[i] = null
		_puff_dens[i] = 0.0
	if day:
		day.fog_scale = 0.75 if _on else 1.0   # the volumetric haze takes over part of the distance fog
		for l in day.lamps:
			if is_instance_valid(l):
				l.light_volumetric_fog_energy = LAMP_FOG
	for l in get_tree().get_nodes_in_group("glint"):
		(l as Light3D).light_volumetric_fog_energy = FIRE_FOG


## The dust and smoke of a fight: every knock-out adds a little around the hero.
func _on_ko(_total: int) -> void:
	var pl := Game.player as Node3D
	if is_instance_valid(pl):
		add_smoke(pl.global_position, 0.012)


## 0 (none) .. 1 (the dead of night): how much ground mist the time of day brings.
func mist_amount() -> float:
	if day == null:
		return night
	var t := day.t
	var n := 0.5 + 0.5 * smoothstep(0.05, 0.35, t)
	n *= 1.0 - 0.85 * smoothstep(0.62, 1.0, t)     # dawn burns it off
	return n + 0.35 * day.rain


func _process(delta: float) -> void:
	if not _on:
		return
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var c := cam.global_position
	_mist.global_position = Vector3(snappedf(c.x, 2.0), floor_y + MIST_SIZE.y * 0.5 - 1.0, snappedf(c.z, 2.0))
	# the fog takes the colour of the distance fog, lifted towards white: the lights give it its colour
	var fc := env.fog_light_color
	var alb := fc.lerp(Color(0.86, 0.87, 0.9), 0.55)
	env.volumetric_fog_albedo = alb
	var lv: Array = LEVELS[Settings.fog]
	env.volumetric_fog_density = 0.0015 * air_scale
	env.volumetric_fog_emission = fc * 0.02 * float(lv[1]) * air_scale
	var m := mist_amount() * mist_scale
	var pl := Game.player as Node3D
	var hero := pl.global_position if is_instance_valid(pl) else c
	_mist_mat.set_shader_parameter("density", 0.075 * m * float(lv[0]))
	_mist_mat.set_shader_parameter("air", (0.006 + 0.01 * m) * float(lv[1]) * air_scale)
	_mist_mat.set_shader_parameter("albedo", alb)
	_mist_mat.set_shader_parameter("emission", fc * 0.035 * m * float(lv[0]))
	_mist_mat.set_shader_parameter("floor_y", floor_y)
	_mist_mat.set_shader_parameter("hero", hero)
	_mist_mat.set_shader_parameter("clear_r", lv[4])
	_scan -= delta
	if _scan <= 0.0:
		_update_cells(0.25 - _scan, c)
		_scan = 0.25
		_ticks += 1
		if _ticks % 8 == 0:   # fires that started since: they light the fog more
			for l in get_tree().get_nodes_in_group("glint"):
				(l as Light3D).light_volumetric_fog_energy = FIRE_FOG
	for i in _puffs.size():
		var d := move_toward(_puff_dens[i], _puff_want[i], delta * 0.02)
		_puff_dens[i] = d
		var f := _puffs[i]
		if d <= 0.0005 and _puff_want[i] <= 0.0:
			f.visible = false
			_puff_cell[i] = null
			continue
		f.visible = true
		var sm := f.material as ShaderMaterial
		sm.set_shader_parameter("density", d)
		sm.set_shader_parameter("albedo", alb.lerp(Color(0.6, 0.58, 0.55), 0.5))
		sm.set_shader_parameter("glow", Vector3(0.5, 0.52, 0.6) * SMOKE_GLOW * float(lv[2]))
		sm.set_shader_parameter("hero", hero)
		sm.set_shader_parameter("clear_r", lv[4])


## Smoke thins out; the smokiest cells near the camera get a fog volume, which fades in and out smoothly.
func _update_cells(dt: float, cam_pos: Vector3) -> void:
	var lv: Array = LEVELS[Settings.fog]
	var keep := exp(-dt / float(lv[3]))
	var dens := SMOKE_DENSITY * float(lv[2])
	var want: Array = []
	for k in _cells.keys():
		var a: float = _cells[k] * keep
		if a < 0.04:
			_cells.erase(k)
			continue
		_cells[k] = a
		var ctr := Vector3((k.x + 0.5) * SMOKE_CELL, 0.0, (k.y + 0.5) * SMOKE_CELL)
		var dist := Vector2(ctr.x - cam_pos.x, ctr.z - cam_pos.z).length()
		if a > 0.08 and dist < SMOKE_RANGE:
			want.append([a / (1.0 + dist / 40.0), k, a])
	want.sort_custom(func(x, y): return x[0] > y[0])
	want = want.slice(0, SMOKE_MAX)
	var wanted: Dictionary = {}
	for w in want:
		wanted[w[1]] = w[2]
	# puffs whose cell is no longer wanted fade out; the others follow their cell's smoke
	for i in _puffs.size():
		var k = _puff_cell[i]
		if k == null:
			continue
		if wanted.has(k):
			_puff_want[i] = dens * minf(float(wanted[k]), 1.5)
			wanted.erase(k)
		else:
			_puff_want[i] = 0.0
	# new cells take a free puff
	for k in wanted:
		for i in _puffs.size():
			if _puff_cell[i] == null:
				_puff_cell[i] = k
				_puff_dens[i] = 0.0
				_puff_want[i] = dens * minf(float(wanted[k]), 1.5)
				var ctr := Vector3((k.x + 0.5) * SMOKE_CELL, floor_y + 2.4, (k.y + 0.5) * SMOKE_CELL)
				_puffs[i].global_position = ctr
				break
