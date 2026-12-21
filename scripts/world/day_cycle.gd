class_name DayCycle
extends Node
## Time passes during the mission: dusk at the start, deep night in the middle, dawn at the
## victory. `target` (0..1) is set by the battle from the mission's progress; the sky, sun,
## fog and street lamps drift towards it. Rain (from Weather) darkens and greys everything,
## lightning flashes brighten it for a moment.

const KEYS := [
	# t, sun pitch, sun yaw, sun colour, energy, sky top, sky horizon, ground horizon, ground bottom,
	# ambient, fog colour, fog density, lamps, exposure, sun disc size
	[0.0, -24.0, -35.0, Color(1.0, 0.78, 0.62), 1.15, Color(0.11, 0.12, 0.22), Color(0.72, 0.4, 0.3),
		Color(0.42, 0.3, 0.28), Color(0.08, 0.06, 0.06), 0.6, Color(0.42, 0.34, 0.36), 0.0045, 1.0, 1.05, 18.0],
	[0.18, -18.0, -20.0, Color(0.95, 0.55, 0.45), 0.8, Color(0.06, 0.07, 0.15), Color(0.42, 0.24, 0.26),
		Color(0.25, 0.18, 0.2), Color(0.05, 0.04, 0.05), 0.5, Color(0.26, 0.2, 0.26), 0.005, 1.35, 1.12, 10.0],
	[0.4, -58.0, 25.0, Color(0.55, 0.66, 1.0), 0.42, Color(0.02, 0.03, 0.07), Color(0.12, 0.12, 0.2),
		Color(0.1, 0.09, 0.12), Color(0.02, 0.02, 0.03), 0.45, Color(0.11, 0.12, 0.19), 0.006, 1.9, 1.28, 3.0],
	[0.62, -55.0, 60.0, Color(0.55, 0.66, 1.0), 0.42, Color(0.02, 0.03, 0.08), Color(0.13, 0.13, 0.22),
		Color(0.1, 0.09, 0.13), Color(0.02, 0.02, 0.03), 0.45, Color(0.12, 0.13, 0.2), 0.006, 1.9, 1.28, 3.0],
	[0.84, -10.0, 110.0, Color(0.88, 0.6, 0.7), 0.5, Color(0.1, 0.12, 0.26), Color(0.56, 0.38, 0.46),
		Color(0.3, 0.24, 0.28), Color(0.05, 0.05, 0.07), 0.52, Color(0.35, 0.3, 0.38), 0.005, 1.4, 1.15, 10.0],
	[1.0, -13.0, 120.0, Color(1.0, 0.74, 0.52), 1.35, Color(0.3, 0.44, 0.7), Color(1.0, 0.64, 0.44),
		Color(0.6, 0.45, 0.38), Color(0.1, 0.08, 0.08), 0.78, Color(0.72, 0.58, 0.52), 0.0032, 0.25, 1.0, 22.0],
]

## How strongly the sky outlines the characters (CharShading's rim light).
const RIM := 1.4

var env: Environment
var sky: ProceduralSkyMaterial
var sun: DirectionalLight3D
var lamps: Array[OmniLight3D] = []
var t := 0.0           # current time of day (0 dusk .. 0.5 night .. 1 sunrise)
var target := 0.0
var rate := 0.006      # how fast t follows target (per second)
var rain := 0.0        # 0..1, set by Weather
var fog_scale := 1.0   # Atmosphere lowers the distance fog while the volumetric fog is on
var _flash := 0.0
var _sky_t := 0.0


func setup(e: Environment, s: DirectionalLight3D, lamp_lights: Array[OmniLight3D]) -> void:
	env = e
	sky = e.sky.sky_material as ProceduralSkyMaterial
	sun = s
	lamps = lamp_lights
	_apply(true)


## Jumps straight to a time of day (cut-scenes).
func set_now(v: float) -> void:
	t = v
	target = v
	_apply(true)


## Lightning: a short bright flash.
func flash(amount: float = 1.0) -> void:
	_flash = maxf(_flash, amount)


func _process(delta: float) -> void:
	if env == null:
		return
	t = move_toward(t, target, rate * delta)
	_flash = maxf(0.0, _flash - delta * 3.5)
	_sky_t -= delta
	_apply(_sky_t <= 0.0 or _flash > 0.0)
	if _sky_t <= 0.0:
		_sky_t = 0.25


func _sample() -> Array:
	var a: Array = KEYS[0]
	var b: Array = KEYS[KEYS.size() - 1]
	for i in KEYS.size() - 1:
		if t >= KEYS[i][0] and t <= KEYS[i + 1][0]:
			a = KEYS[i]
			b = KEYS[i + 1]
			break
	var span: float = b[0] - a[0]
	var f := 0.0 if span <= 0.0 else clampf((t - a[0]) / span, 0.0, 1.0)
	f = f * f * (3.0 - 2.0 * f)
	var out: Array = [t]
	for i in range(1, a.size()):
		var va = a[i]
		var vb = b[i]
		if va is Color:
			out.append((va as Color).lerp(vb, f))
		elif i == 2:
			out.append(rad_to_deg(lerp_angle(deg_to_rad(va), deg_to_rad(vb), f)))
		else:
			out.append(lerpf(va, vb, f))
	return out


func _apply(update_sky: bool) -> void:
	var k := _sample()
	var grey := Color(0.2, 0.2, 0.22)
	var r := rain
	var fl := _flash
	sun.rotation_degrees = Vector3(k[1], k[2], 0.0)
	sun.light_color = (k[3] as Color).lerp(Color(0.7, 0.75, 0.85), r * 0.5)
	sun.light_energy = k[4] * (1.0 - 0.45 * r) + fl * 1.5
	sun.light_specular = 0.5 * (1.0 - 0.75 * r)   # overcast: no blinding sun glare on the wet streets
	env.ambient_light_energy = k[9] * (1.0 - 0.12 * r) + fl * 0.9
	env.fog_light_color = (k[10] as Color).lerp(grey * 1.4, r * 0.55).lerp(Color(0.8, 0.85, 1.0), fl * 0.5)
	env.fog_density = k[11] * (1.0 + 1.1 * r) * fog_scale
	env.tonemap_exposure = k[13] + fl * 0.25
	# the characters' faint rim light from the sky, and how wet they are (CharShading)
	var hz: Color = (k[6] as Color).lerp(grey * 1.2, r * 0.55)
	var rim := hz.srgb_to_linear() * 0.7 + env.fog_light_color.srgb_to_linear() * 0.3
	CharShading.set_sky(rim * (env.ambient_light_energy * RIM * (1.0 - 0.4 * r)), r)   # flat light in the rain
	for l in lamps:
		if is_instance_valid(l):
			l.light_energy = 1.25 * k[12]
	if update_sky:
		var dim := 1.0 - 0.35 * r
		sky.sky_top_color = (k[5] as Color).lerp(grey * 0.5, r * 0.6).lerp(Color(0.6, 0.65, 0.85), fl * 0.6) * dim
		sky.sky_horizon_color = (k[6] as Color).lerp(grey * 1.2, r * 0.55).lerp(Color(0.8, 0.82, 0.95), fl * 0.6) * dim
		sky.ground_horizon_color = (k[7] as Color).lerp(grey, r * 0.5) * dim
		sky.ground_bottom_color = k[8]
		sky.sun_angle_max = lerpf(k[14], 2.0, r)
