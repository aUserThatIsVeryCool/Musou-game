class_name ShockRing
extends Node3D
## A ring of current that runs outwards over the ground from the chief engineer's lance (Boss: Strahl). It strikes everybody it runs
## under once; whoever rolls through it (or is in the air) gets away. Its front edge has the colour of the danger warnings.

const SPEED := 8.2
const FAR := 13.5
const BAND := 0.75            # metres it is deep
const SHADER := "
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform vec3 tint : source_color = vec3(1.0, 0.12, 0.06);
uniform float r = 1.0;
uniform float size = 30.0;
uniform float fade = 1.0;
float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}
float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
void fragment() {
	vec2 p = (UV - 0.5) * size;
	float d = length(p);
	if (abs(d - r) > 2.2) {
		discard;
	}
	float a = atan(p.y, p.x) / 6.2831853;
	float beat = floor(TIME * 22.0);
	float wob = (noise(vec2(a * r * 5.0, beat)) - 0.5) * 0.7 + (noise(vec2(a * r * 17.0, beat + 9.0)) - 0.5) * 0.3;
	float arc = smoothstep(0.12, 0.0, abs(d - r + 0.45 + wob * 0.9));
	float arc2 = smoothstep(0.08, 0.0, abs(d - r + 0.8 - wob * 0.7));
	float front = smoothstep(0.14, 0.02, abs(d - r));
	float body = smoothstep(1.7, 0.0, r - d) * step(d, r) * 0.32;
	ALBEDO = tint * front * 1.8 + vec3(0.45, 0.72, 1.0) * body + vec3(1.8, 2.2, 2.8) * max(arc, arc2 * 0.7);
	ALPHA = clamp(front * 0.9 + body + arc + arc2 * 0.7, 0.0, 1.0) * fade;
}
"

static var _shader: Shader

var by: Unit
var hurt := 50.0
var r := 0.6
var _struck := {}
var _mat: ShaderMaterial
var _spark_t := 0.0


static func send(source: Unit, at: Vector3, damage: float) -> ShockRing:
	var s := ShockRing.new()
	s.by = source
	s.hurt = damage
	source.get_parent().add_child(s)
	s.global_position = Vector3(at.x, 0.09, at.z)
	return s


func _ready() -> void:
	set_meta("fx_temp", true)
	if _shader == null:
		_shader = Shader.new()
		_shader.code = SHADER
	_mat = ShaderMaterial.new()
	_mat.shader = _shader
	_mat.render_priority = 2
	var c := Settings.danger_color()
	_mat.set_shader_parameter(&"tint", Vector3(c.r, c.g, c.b))
	var q := PlaneMesh.new()
	q.size = Vector2.ONE * (FAR * 2.0 + 3.0)
	_mat.set_shader_parameter(&"size", q.size.x)
	var mi := MeshInstance3D.new()
	mi.mesh = q
	mi.material_override = _mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	Sfx.event("arc_ring", global_position)


func _physics_process(delta: float) -> void:
	r += SPEED * delta
	_mat.set_shader_parameter(&"r", r)
	_mat.set_shader_parameter(&"fade", 1.0 - smoothstep(FAR - 2.5, FAR, r))
	if r >= FAR:
		queue_free()
		return
	_spark_t -= delta
	if _spark_t <= 0.0:
		_spark_t = 0.07
		var a := randf() * TAU
		var p := global_position + Vector3(cos(a), 0.05, sin(a)) * r
		Arcs.bolt(p, p + Vector3(cos(a + 1.4), 0.25, sin(a + 1.4)) * randf_range(0.8, 1.7), 0.09, 0.03, 0.25)
	if not is_instance_valid(by) or by.dead:
		return
	for u: Unit in Game.units_near(global_position, r + 1.0, Game.TEAM_REBEL):
		var id := u.get_instance_id()
		var d := Vector2(u.global_position.x - global_position.x, u.global_position.z - global_position.z).length()
		if _struck.has(id) or u.dead or d > r + 0.15 or d < r - BAND:
			continue
		if u.global_position.y > 0.7:
			continue
		_struck[id] = true
		var dir := (u.global_position - global_position) * Vector3(1, 0, 1)
		if u.take_hit({"damage": hurt, "kind": "heavy", "dir": dir.normalized() if dir.length() > 0.1 else Vector3.FORWARD, "force": 6.0, "source": by, "guard_break": true,
				"unblockable": true, "shock": true}) > 0:
			Arcs.crawl(u, 0.5)
