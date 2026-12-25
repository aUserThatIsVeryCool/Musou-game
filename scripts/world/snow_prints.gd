class_name SnowPrints
extends MultiMeshInstance3D
## Footprints in the snow (levels with `winter`): whoever is near enough for their steps to be heard leaves the print of a boot
## sole wherever they tread on snow. One MultiMesh used as a ring: the newest print takes the place of the oldest.

const MANY := [140, 320, 620]          # by quality
const SHADER := "
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, diffuse_burley, specular_disabled, shadows_disabled;
varying flat float left;
void vertex() {
	left = INSTANCE_CUSTOM.x;
}
void fragment() {
	vec2 p = (UV - 0.5) * vec2(0.19, 0.38);
	p.x += left * 0.012 * smoothstep(-0.1, 0.12, -p.y);
	float ball = length((p - vec2(0.0, -0.075)) / vec2(0.052, 0.088));
	float heel = length((p - vec2(0.0, 0.10)) / vec2(0.038, 0.050));
	float waist = length((p - vec2(0.0, 0.02)) / vec2(0.030, 0.085));
	float d = min(min(ball, heel), waist);
	float in_ = 1.0 - smoothstep(0.82, 1.0, d);
	float lip = smoothstep(0.96, 1.08, d) * (1.0 - smoothstep(1.12, 1.6, d));
	float tread = 0.86 + 0.14 * smoothstep(0.2, 0.6, abs(fract(p.y * 46.0) - 0.5) * 2.0);
	ALBEDO = mix(vec3(0.72, 0.77, 0.83), vec3(0.30, 0.355, 0.44) * tread, in_);
	// the wall of the print catches the light on the far side, the near one lies in the shade
	vec2 g = normalize(p + vec2(0.0001)) * (in_ > 0.02 ? smoothstep(0.55, 1.0, d) : 0.0);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(-g.x, 0.0, -g.y, 0.0)).xyz * 0.9);
	ROUGHNESS = 0.95;
	ALPHA = clamp(in_ * 0.78 + lip * 0.34, 0.0, 1.0) * INSTANCE_CUSTOM_FADE;
}
"

static var here: SnowPrints            # the one of the level being played

var _next := 0
var _side := {}                        # instance id -> which foot
var _n := 0


func _enter_tree() -> void:
	here = self


func _exit_tree() -> void:
	if here == self:
		here = null


func _ready() -> void:
	name = "SnowPrints"
	_n = MANY[clampi(Settings.quality, 0, 2)]
	var q := PlaneMesh.new()
	q.size = Vector2(0.19, 0.38)
	multimesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_custom_data = true
	multimesh.mesh = q
	multimesh.instance_count = _n
	for i in _n:
		multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * 0.001), Vector3(0, -50, 0)))
	var sh := Shader.new()
	sh.code = SHADER.replace("varying flat float left;", "varying flat float left;\nvarying flat float fade;").replace("	left = INSTANCE_CUSTOM.x;",
			"	left = INSTANCE_CUSTOM.x;\n	fade = INSTANCE_CUSTOM.y;").replace("INSTANCE_CUSTOM_FADE", "fade")
	var m := ShaderMaterial.new()
	m.shader = sh
	m.render_priority = -1
	material_override = m
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	custom_aabb = AABB(Vector3(-400, -2, -400), Vector3(800, 4, 800))


## `u` has set down a foot.
func step(u: Node3D) -> void:
	var id := u.get_instance_id()
	var s: float = -float(_side.get(id, 1.0))
	_side[id] = s
	if _side.size() > 300:
		_side.clear()
	var b := u.global_basis.orthonormalized()
	var p := u.global_position + b.x * 0.115 * s + b.z * 0.06
	_put(p, b.rotated(Vector3.UP, randf_range(-0.14, 0.14) - 0.09 * s), s, randf_range(0.75, 1.0))


func _put(p: Vector3, b: Basis, s: float, a: float) -> void:
	_next = (_next + 1) % _n
	multimesh.set_instance_transform(_next, Transform3D(b.rotated(Vector3.UP, PI), Vector3(p.x, 0.057 + 0.00002 * _next, p.z)))
	multimesh.set_instance_custom_data(_next, Color(s, a, 0, 0))
