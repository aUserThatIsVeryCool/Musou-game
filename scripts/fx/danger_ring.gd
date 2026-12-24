class_name DangerRing
extends MeshInstance3D
## A faint ring on the ground, as far as a weapon reaches that goes round and round (Commodore Skarn's whirl). It stays under
## him for as long as that lasts and moves along with him; short dashes in it run the way the weapon turns.

const SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform vec3 tint : source_color = vec3(1.0, 0.12, 0.06);
uniform float reach = 5.0;
uniform float size = 11.0;
uniform float turns = 1.0;                                    // rounds per second
uniform float fade = 0.0;

void fragment() {
	vec2 p = (UV - 0.5) * size;
	float d = length(p);
	float line = smoothstep(0.13, 0.04, abs(d - reach));
	float inside = smoothstep(1.5, 0.0, reach - d) * step(d, reach);
	float v = fract((atan(p.y, p.x) / 6.2831853 + TIME * turns) * 9.0);
	float dash = smoothstep(0.0, 0.7, v) * smoothstep(1.0, 0.93, v);
	ALBEDO = tint * 1.6;
	ALPHA = clamp((line * (0.27 + 0.40 * dash) + inside * inside * (0.05 + 0.09 * dash)) * fade, 0.0, 1.0);
}
"

static var _shader: Shader

var unit: Node3D
var reach := 5.0
var turns := 1.0               # rounds per second (against the clock, seen from above)
var _fade := 0.0
var _gone := false
var _mat: ShaderMaterial


static func show_for(u: Node3D, r: float, per_second: float) -> DangerRing:
	var g := DangerRing.new()
	g.unit = u
	g.reach = r
	g.turns = per_second
	u.get_parent().add_child(g)
	return g


func _ready() -> void:
	top_level = true
	set_meta("fx_temp", true)
	var q := PlaneMesh.new()
	q.size = Vector2.ONE * (reach * 2.0 + 0.6)
	mesh = q
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if _shader == null:
		_shader = Shader.new()
		_shader.code = DangerLane.shown(SHADER)
	_mat = ShaderMaterial.new()
	_mat.shader = _shader
	_mat.render_priority = 2
	var c := Settings.danger_color()
	_mat.set_shader_parameter(&"tint", Vector3(c.r, c.g, c.b))
	_mat.set_shader_parameter(&"reach", reach)
	_mat.set_shader_parameter(&"size", q.size.x)
	_mat.set_shader_parameter(&"turns", turns)
	material_override = _mat
	_follow()


## The weapon has come to rest: fades away.
func finish() -> void:
	_gone = true


func _process(delta: float) -> void:
	if not is_instance_valid(unit) or not unit.is_inside_tree():
		queue_free()
		return
	_fade = move_toward(_fade, 0.0 if _gone else 1.0, delta / 0.25)
	if _gone and _fade <= 0.0:
		queue_free()
		return
	_follow()
	_mat.set_shader_parameter(&"fade", _fade)


func _follow() -> void:
	var c := unit.global_position
	global_transform = Transform3D(Basis.IDENTITY, Vector3(c.x, Level.step_lift(c) + 0.085, c.z))
