class_name ObjectiveBeacon
extends Node3D
## The current objective, marked in the world: a column of red signal smoke rising over the target with a
## burning flare at its foot, seen from across the city; or, for a unit such as a boss, a red flare floating over
## its head. The smoke thins out as the hero comes close, and the beacon stays out of cut-scenes and photo mode.
## Placed and aimed by the HUD (Hud._update_objective).

const HEIGHT := 70.0

var target := Vector3.INF
var follow: Node3D            # a unit to hang the flare over (instead of a smoke column)
var hud: CanvasLayer          # hidden with the HUD (HUD mode Hidden, the trailer)
var _col: MeshInstance3D
var _flare: MeshInstance3D
var _mat: ShaderMaterial
var _fmat: StandardMaterial3D
var _show := 0.0              # fades in on a new target
var _t := 0.0


func _ready() -> void:
	top_level = true
	_col = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(9.0, HEIGHT)
	q.center_offset = Vector3(0, HEIGHT * 0.5, 0)
	_col.mesh = q
	_mat = ShaderMaterial.new()
	_mat.shader = _smoke_shader()
	_col.material_override = _mat
	_col.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_col.extra_cull_margin = 8.0
	add_child(_col)
	_flare = MeshInstance3D.new()
	var fq := QuadMesh.new()
	fq.size = Vector2(2.4, 2.4)
	_flare.mesh = fq
	_fmat = StandardMaterial3D.new()
	_fmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_fmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_fmat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_fmat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	_fmat.disable_fog = true
	_fmat.albedo_texture = load("res://assets/textures/particle_glow.png")
	_fmat.albedo_color = Color(1.0, 0.25, 0.12)
	_flare.material_override = _fmat
	_flare.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_flare)
	visible = false


## Points the beacon at a place (or a unit's head with `unit`); Vector3.INF clears it.
func aim(p: Vector3, unit: Node3D = null) -> void:
	if p == Vector3.INF:
		target = p
		follow = null
		return
	if (target == Vector3.INF or target.distance_to(p) > 6.0) and unit == null:
		_show = 0.0
	target = p
	follow = unit


func _process(delta: float) -> void:
	_t += delta
	var pl := Game.player as Node3D
	var on := target != Vector3.INF and not Game.cinematic and not PhotoMode.active and pl != null \
			and is_instance_valid(pl) and (hud == null or (hud.visible and Settings.hud_mode < 2))
	visible = on
	if not on:
		return
	_show = minf(1.0, _show + delta / 0.8)
	var unit := follow != null and is_instance_valid(follow)
	var base := follow.global_position if unit else target
	global_position = Vector3(base.x, 0.0, base.z)
	var d := Vector2(base.x - pl.global_position.x, base.z - pl.global_position.z).length()
	_col.visible = not unit
	if not unit:
		# the smoke thins out near the target, so it never hides the fight
		var a := clampf((d - 8.0) / 22.0, 0.0, 1.0) * _show
		_mat.set_shader_parameter("alpha", 0.15 + 0.85 * a)
		_flare.position = Vector3(0, 1.2, 0)
		_flare.scale = Vector3.ONE * (1.0 + 0.25 * sin(_t * 23.0) * sin(_t * 7.0))
		_fmat.albedo_color = Color(1.0, 0.25, 0.12, _show)
	else:
		var h := 2.4 * ((follow as Unit).model.scale.y if follow is Unit and (follow as Unit).model else 1.0) + 1.2
		_flare.position = Vector3(0, base.y + h + 0.15 * sin(_t * 3.0), 0)
		_flare.scale = Vector3.ONE * (0.8 + 0.15 * sin(_t * 9.0))
		_fmat.albedo_color = Color(1.0, 0.22, 0.1, _show * clampf((d - 4.0) / 6.0, 0.0, 1.0))


static func _smoke_shader() -> Shader:
	var sh := Shader.new()
	sh.code = """shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, fog_disabled, shadows_disabled;
// A column of red signal smoke: a camera-facing (Y-locked) quad with rising, drifting noise.
uniform float alpha = 1.0;
uniform vec4 tint : source_color = vec4(0.82, 0.08, 0.05, 1.0);

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 4; i++) {
		v += a * noise(p);
		p *= 2.03;
		a *= 0.5;
	}
	return v;
}

void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(normalize(cross(vec3(0.0, 1.0, 0.0), INV_VIEW_MATRIX[2].xyz)), 0.0),
		vec4(0.0, 1.0, 0.0, 0.0), vec4(normalize(cross(INV_VIEW_MATRIX[0].xyz, vec3(0.0, 1.0, 0.0))), 0.0), MODEL_MATRIX[3]);
	MODELVIEW_NORMAL_MATRIX = mat3(MODELVIEW_MATRIX);
}

void fragment() {
	float y = max(1.0 - UV.y, 0.0);
	float t = TIME;
	float width = mix(0.07, 0.46, pow(y, 0.65));
	float drift = (fbm(vec2(y * 2.2 - t * 0.12, 3.1)) - 0.5) * 0.45 * y;
	float x = (UV.x - 0.5 - drift) / width;
	float body = smoothstep(1.0, 0.2, abs(x));
	float n = fbm(vec2(UV.x * 3.0 / (0.35 + y) + t * 0.05, y * 7.0 - t * 0.8));
	float dens = body * smoothstep(0.2, 0.7, n + 0.3 * (1.0 - y));
	dens *= smoothstep(0.0, 0.03, y) * (1.0 - smoothstep(0.45, 1.0, y));
	vec3 col = mix(tint.rgb * 1.3, tint.rgb * 0.45, smoothstep(0.0, 0.7, y));
	col = mix(col, vec3(1.0, 0.6, 0.35), (1.0 - smoothstep(0.0, 0.06, y)) * 0.8);
	ALBEDO = col * (0.7 + 0.45 * n);
	ALPHA = clamp(dens * alpha * 0.9, 0.0, 1.0);
}
"""
	return sh
