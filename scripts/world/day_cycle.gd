class_name DayCycle
extends Node
## Time passes during the mission: dusk at the start, deep night in the middle, dawn at the
## victory. `target` (0..1) is set by the battle from the mission's progress; the sky, sun,
## fog and street lamps drift towards it. Rain (from Weather) darkens and greys everything,
## lightning flashes brighten it for a moment.
##
## The sky is a pair of photographs (StageSky) that fade into each other as time goes on: the stage's plan
## (`grade.skies`, else SKIES) says which one belongs to which time of day. Shade is lit by that sky and by an even,
## cool light of its own colour (ambient), so it is blue against the warm sun and never black.

const KEYS := [
	# t, sun pitch, sun yaw, sun colour, energy, sky top, sky horizon, ground horizon, ground bottom,
	# sky light on the characters, fog colour, fog density, lamps, exposure, sun disc size,
	# brightness of the sky photo, colour of the shade, strength of the shade light
	[0.0, -24.0, -35.0, Color(1.0, 0.78, 0.62), 1.15, Color(0.11, 0.12, 0.22), Color(0.72, 0.4, 0.3),
		Color(0.42, 0.3, 0.28), Color(0.08, 0.06, 0.06), 0.55, Color(0.46, 0.36, 0.32), 0.0036, 1.3, 1.05, 18.0,
		0.34, Color(0.66, 0.68, 0.92), 0.5],
	[0.18, -18.0, -20.0, Color(0.95, 0.55, 0.45), 0.8, Color(0.06, 0.07, 0.15), Color(0.42, 0.24, 0.26),
		Color(0.25, 0.18, 0.2), Color(0.05, 0.04, 0.05), 0.46, Color(0.28, 0.22, 0.24), 0.0042, 2.4, 1.12, 10.0,
		0.16, Color(0.5, 0.52, 0.8), 0.6],
	[0.4, -58.0, 25.0, Color(0.55, 0.66, 1.0), 0.42, Color(0.02, 0.03, 0.07), Color(0.12, 0.12, 0.2),
		Color(0.1, 0.09, 0.12), Color(0.02, 0.02, 0.03), 0.45, Color(0.11, 0.12, 0.19), 0.006, 4.0, 1.28, 3.0,
		0.07, Color(0.41, 0.49, 0.73), 0.58],
	[0.62, -55.0, 60.0, Color(0.55, 0.66, 1.0), 0.42, Color(0.02, 0.03, 0.08), Color(0.13, 0.13, 0.22),
		Color(0.1, 0.09, 0.13), Color(0.02, 0.02, 0.03), 0.45, Color(0.12, 0.13, 0.2), 0.006, 4.0, 1.28, 3.0,
		0.07, Color(0.41, 0.49, 0.73), 0.58],
	[0.84, -10.0, 110.0, Color(0.92, 0.64, 0.6), 0.6, Color(0.1, 0.13, 0.27), Color(0.62, 0.42, 0.4),
		Color(0.3, 0.24, 0.26), Color(0.05, 0.05, 0.07), 0.48, Color(0.36, 0.32, 0.34), 0.0042, 2.2, 1.15, 10.0,
		0.2, Color(0.6, 0.62, 0.86), 0.55],
	[1.0, -13.0, 120.0, Color(1.0, 0.74, 0.52), 1.35, Color(0.3, 0.44, 0.7), Color(1.0, 0.64, 0.44),
		Color(0.6, 0.45, 0.38), Color(0.1, 0.08, 0.08), 0.66, Color(0.74, 0.6, 0.5), 0.0026, 0.25, 1.0, 22.0,
		0.7, Color(0.72, 0.77, 0.95), 0.5],
]

## Which photograph the sky shows at which time of day (a stage can bring its own, `grade.skies`): [t, name] or
## [t, name, yaw of the light it is turned to]. Between two entries one fades into the other.
const SKIES := [[0.0, "rose"], [0.3, "moon_clouds", 45.0], [0.72, "moon_clouds", 45.0], [0.95, "fire"]]
## How much of the shade light comes from the sky itself (the rest has the even colour of the shade).
const SKY_SHARE := 0.5

## How strongly the sky outlines the characters (CharShading's rim light).
const RIM := 1.4
## The characters' own soft light (CharShading.set_fill), so nobody turns into a black shape against the
## sun: how strong it is on screen, and how far it takes the colour of the sky and the haze around them.
const OWN_LIGHT := 0.8
const OWN_LIGHT_HUE := 0.5
## Sunlight against sky light: a stronger sun, a little less fill, so the shadows read clearly.
const SUN_BOOST := 1.3
const FILL := 0.85

var env: Environment
var sky: StageSky
var sun: DirectionalLight3D
var lamps: Array[OmniLight3D] = []
var t := 0.0           # current time of day (0 dusk .. 0.5 night .. 1 sunrise)
var target := 0.0
var rate := 0.006      # how fast t follows target (per second)
var rain := 0.0        # 0..1, set by Weather
var fog_scale := 1.0   # Atmosphere lowers the distance fog while the volumetric fog is on
var _flash := 0.0
var _sky_t := 0.0
var _plan: Array = []      # [t, photograph, yaw]
var keys: Array = KEYS
## The stage's colour mood on top of the time of day (BattleBase._mood): any of
## sun (Color tint), sun_energy, fog (Color), fog_mix, fog_bright, fog_density, horizon (Color), sky_top (Color),
## sky_mix, sky_bright, skies (the photographs, see SKIES), sky_tint (Color), ambient, shade (Color tint of the shade),
## exposure, shadows / highlights (Color: split toning), saturation, contrast,
## own_light (x the characters' own light).
## The fog and sky colours give the hue only: how bright they are still follows the time of day (`_hue`).
var grade := {}


func setup(e: Environment, s: DirectionalLight3D, lamp_lights: Array[OmniLight3D]) -> void:
	env = e
	sky = e.sky.sky_material as StageSky
	for e2: Array in grade.get("skies", SKIES):
		var yaw: float = e2[2] if e2.size() > 2 else float(_sample(e2[0])[2])
		if not _plan.is_empty() and _plan[-1][1] == e2[1]:
			yaw = _plan[-1][2]
		_plan.append([e2[0], e2[1], yaw])
		StageSky.texture(e2[1])
	sun = s
	lamps = lamp_lights
	env.adjustment_enabled = true
	env.adjustment_saturation = grade.get("saturation", 1.08)
	env.adjustment_contrast = grade.get("contrast", 1.06)
	env.adjustment_color_correction = toning_lut(grade.get("shadows", Color(0.97, 0.99, 1.04)),
			grade.get("highlights", Color(1.04, 1.0, 0.94)))
	_apply(true)


## `key` moved towards the hue of `target` by `amount`, keeping the brightness of `key`.
static func _hue(key: Color, target: Color, amount: float) -> Color:
	var s := key.get_luminance() / maxf(target.get_luminance(), 0.001)
	var c := key.lerp(Color(target.r * s, target.g * s, target.b * s), amount)
	c.a = 1.0
	return c


## A 3D colour table for split toning: dark tones lean towards `shadows`, bright ones towards `highlights`
## (the mid-tones are left alone). Applied after tone mapping (Environment.adjustment_color_correction).
static func toning_lut(shadows: Color, highlights: Color, n := 17) -> ImageTexture3D:
	var slices: Array[Image] = []
	for bi in n:
		var img := Image.create(n, n, false, Image.FORMAT_RGB8)
		for gi in n:
			for ri in n:
				var c := Color(ri / float(n - 1), gi / float(n - 1), bi / float(n - 1))
				var l := c.r * 0.2126 + c.g * 0.7152 + c.b * 0.0722
				var ws := (1.0 - l) * (1.0 - l)
				var wh := l * l
				var k := Color(lerpf(1.0, shadows.r, ws) * lerpf(1.0, highlights.r, wh),
						lerpf(1.0, shadows.g, ws) * lerpf(1.0, highlights.g, wh),
						lerpf(1.0, shadows.b, ws) * lerpf(1.0, highlights.b, wh))
				img.set_pixel(ri, gi, Color(clampf(c.r * k.r, 0, 1), clampf(c.g * k.g, 0, 1), clampf(c.b * k.b, 0, 1)))
		slices.append(img)
	var t := ImageTexture3D.new()
	t.create(Image.FORMAT_RGB8, n, n, n, false, slices)
	return t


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
	StageSky.drift(delta)
	t = move_toward(t, target, rate * delta)
	_flash = maxf(0.0, _flash - delta * 3.5)
	_sky_t -= delta
	_apply(_sky_t <= 0.0 or _flash > 0.0)
	if _sky_t <= 0.0:
		_sky_t = 0.25


func _sample(at: float) -> Array:
	var a: Array = keys[0]
	var b: Array = keys[keys.size() - 1]
	for i in keys.size() - 1:
		if at >= keys[i][0] and at <= keys[i + 1][0]:
			a = keys[i]
			b = keys[i + 1]
			break
	var span: float = b[0] - a[0]
	var f := 0.0 if span <= 0.0 else clampf((at - a[0]) / span, 0.0, 1.0)
	f = f * f * (3.0 - 2.0 * f)
	var out: Array = [at]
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
	var k := _sample(t)
	var grey := Color(0.2, 0.2, 0.22)
	var r := rain
	var fl := _flash
	var g := grade
	sun.rotation_degrees = Vector3(k[1], k[2], 0.0)
	sun.light_color = ((k[3] as Color) * g.get("sun", Color.WHITE)).lerp(Color(0.7, 0.75, 0.85), r * 0.5)
	sun.light_energy = k[4] * SUN_BOOST * g.get("sun_energy", 1.0) * (1.0 - 0.45 * r) + fl * 1.5
	sun.light_specular = 0.5 * (1.0 - 0.75 * r)   # overcast: no blinding sun glare on the wet streets
	var amb: float = g.get("ambient", 1.0) * (1.0 - 0.12 * r)
	env.ambient_light_color = ((k[16] as Color) * g.get("shade", Color.WHITE)).lerp(Color(0.6, 0.64, 0.72), r * 0.4)
	env.ambient_light_energy = k[17] * amb + fl * 0.9
	var fog: Color = _hue(k[10], g.get("fog", k[10]), g.get("fog_mix", 0.0)) * float(g.get("fog_bright", 1.0))
	env.fog_light_color = fog.lerp(grey * 1.4, r * 0.55).lerp(Color(0.8, 0.85, 1.0), fl * 0.5)
	env.fog_density = k[11] * g.get("fog_density", 1.0) * (1.0 + 1.1 * r) * fog_scale
	env.tonemap_exposure = k[13] + g.get("exposure", 0.0) + fl * 0.25
	# the characters' faint rim light from the sky, and how wet they are (CharShading)
	var sm: float = g.get("sky_mix", 0.0)
	var sb: float = g.get("sky_bright", 1.0)
	var top: Color = _hue(k[5], g.get("sky_top", k[5]), sm) * sb
	var horizon: Color = _hue(k[6], g.get("horizon", k[6]), sm) * sb
	var hz: Color = horizon.lerp(grey * 1.2, r * 0.55)
	var rim := hz.srgb_to_linear() * 0.7 + env.fog_light_color.srgb_to_linear() * 0.3
	CharShading.set_sky(rim * ((k[9] * FILL * amb + fl * 0.9) * RIM * (1.0 - 0.4 * r)), r)   # flat light in the rain
	var lum := maxf(rim.get_luminance(), 0.0005)
	var hue := Color(minf(rim.r / lum, 2.2), minf(rim.g / lum, 2.2), minf(rim.b / lum, 2.2))
	CharShading.set_fill(Color.WHITE.lerp(hue, OWN_LIGHT_HUE)
			* (OWN_LIGHT * g.get("own_light", 1.0) / env.tonemap_exposure + fl * 0.5))
	for l in lamps:
		if is_instance_valid(l):
			l.light_energy = 1.25 * k[12]
	if update_sky:
		_show_sky(k, r, fl)


## The photographs for this moment, how bright they are, and the light the ground throws back up.
func _show_sky(k: Array, r: float, fl: float) -> void:
	var i := 0
	while i < _plan.size() - 2 and t > _plan[i + 1][0]:
		i += 1
	var a: Array = _plan[i]
	var b: Array = _plan[mini(i + 1, _plan.size() - 1)]
	var f := 0.0
	if a[1] != b[1]:
		f = smoothstep(a[0], b[0], t)
	sky.put(0, a[1], a[2])
	if f > 0.0:
		sky.put(1, b[1], b[2])
	if r > 0.0 or fl > 0.0:
		sky.put(2, StageSky.RAIN, k[2])
	var bright: float = k[15] * float(grade.get("sky_bright", 1.0))
	var tint: Color = grade.get("sky_tint", Color.WHITE)
	var dry := bright * (1.0 - 0.94 * r)
	var wet := bright * 0.75 * 0.94 * r + fl * 0.5
	var fog := env.fog_light_color.srgb_to_linear()
	var bounce := (sun.light_color * (sun.light_energy * sin(deg_to_rad(-k[1])) * 0.12)) + Color(1.0, 0.96, 0.9) * (bright * 0.16)
	sky.light(tint * (dry * (1.0 - f)), tint * (dry * f), Color(0.88, 0.95, 1.08) * wet, bounce, fog, 0.45 + 0.35 * r)
