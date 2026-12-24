class_name DangerLane
extends MeshInstance3D
## A red lane on the ground: along here the blow will come (Commodore Skarn's anchor, and the wave he calls up). It fills from
## him outwards and is full at the moment of the blow. It lies ahead of a unit and turns with it until the unit has made up its
## mind (`hold`), and goes at once when that unit is interrupted.

const SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform vec3 tint : source_color = vec3(1.0, 0.12, 0.06);
uniform vec2 size = vec2(1.0, 10.0);
uniform float k = 0.0;
uniform float fade = 1.0;

void fragment() {
	float across = abs(UV.x - 0.5) * size.x;                  // metres from the middle
	float along = (1.0 - UV.y) * size.y;                      // metres from his feet
	float edge = size.x * 0.5 - across;
	float line = smoothstep(0.17, 0.05, edge) * smoothstep(0.0, 0.02, edge);
	line = max(line, smoothstep(0.17, 0.05, size.y - along) * step(0.02, edge));
	float full = step(along, k * size.y);
	float front = smoothstep(0.9, 0.0, k * size.y - along) * full;
	// arrow heads that run outwards say which way it comes
	float v = fract((along - across * 0.8) / 2.0 - TIME * 1.6);
	float arrow = smoothstep(0.62, 0.68, v) * smoothstep(0.98, 0.92, v);
	float a = line * 0.95 + full * (0.16 + 0.24 * arrow) + front * 0.45 + 0.05;
	ALBEDO = tint * 1.7;
	ALPHA = clamp(a * fade * smoothstep(0.0, 0.7, along), 0.0, 1.0);
}
"

static var _shader: Shader

var unit: Node3D
var life := 0.6
var ahead := 0.0               # metres from his feet to where it begins
var length := 10.0
var width := 1.8
var _age := 0.0
var _end := 0.16               # seconds it takes to fade
var _mat: ShaderMaterial


## The lane ahead of `u`: it is full after `lead` seconds.
static func show_for(u: Node3D, lead: float, from: float, len: float, wide: float) -> DangerLane:
	var l := DangerLane.new()
	l.unit = u
	l.life = maxf(lead, 0.2)
	l.ahead = from
	l.length = len
	l.width = wide
	u.get_parent().add_child(l)
	return l


## Red light added to bright stone turns pale in the simple renderer, whose light ends at white: there it is laid over the
## ground like paint.
static func shown(code: String) -> String:
	return code.replace("blend_add", "blend_mix") if RenderingServer.get_current_rendering_method() == "gl_compatibility" else code


func _ready() -> void:
	top_level = true
	set_meta("fx_temp", true)
	var q := PlaneMesh.new()
	q.size = Vector2(width, length)
	mesh = q
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if _shader == null:
		_shader = Shader.new()
		_shader.code = shown(SHADER)
	_mat = ShaderMaterial.new()
	_mat.shader = _shader
	_mat.render_priority = 2
	var c := Settings.danger_color()
	_mat.set_shader_parameter(&"tint", Vector3(c.r, c.g, c.b))
	_mat.set_shader_parameter(&"size", Vector2(width, length))
	material_override = _mat
	_follow()


## It has happened (or will not happen any more): fades away.
func finish() -> void:
	_age = maxf(_age, life)


func _process(delta: float) -> void:
	_age += delta
	if _age > life + _end or not is_instance_valid(unit) or not unit.is_inside_tree():
		queue_free()
		return
	_follow()
	_mat.set_shader_parameter(&"k", clampf(_age / life, 0.0, 1.0))
	_mat.set_shader_parameter(&"fade", 1.0 - clampf((_age - life) / _end, 0.0, 1.0))


func _follow() -> void:
	var f: Vector3 = unit.global_transform.basis.z
	f.y = 0.0
	f = f.normalized() if f.length() > 0.01 else Vector3.BACK
	var c := unit.global_position + f * (ahead + length * 0.5)
	# (UV.y runs along the plane's +z, so its far end is turned away from him)
	global_transform = Transform3D(Basis(Vector3.UP, atan2(-f.x, -f.z)), Vector3(c.x, Level.step_lift(c) + 0.09, c.z))
