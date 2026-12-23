class_name PrintStamp
extends Control
## A rubber stamp in worn ink: a heading and an optional line under it in a double frame (or knocked out of a
## solid block), slammed onto the screen at a slant. Used for "LIBERATED", the KO milestones, the rank and
## "NEW BEST" on the results page.

var heading := ""
var line := ""
var ink := UiKit.RED
var size_head := UiKit.L
var size_line := UiKit.S
var solid := false
var tilt := -7.0
var _w := 0.0
var _h := 0.0
static var _sh: Shader


static func create(h: String, l := "", col := UiKit.RED, head_size := UiKit.L, filled := false,
		line_size := UiKit.S) -> PrintStamp:
	var s := PrintStamp.new()
	s.heading = h
	s.line = l
	s.ink = col
	s.size_head = head_size
	s.size_line = line_size
	s.solid = filled
	s._measure()   # known at once, so that it can be centred before it is on screen
	return s


func _measure() -> void:
	var f := UiKit.display_font()
	_w = maxf(f.get_string_size(heading, HORIZONTAL_ALIGNMENT_LEFT, -1, size_head).x,
			f.get_string_size(line, HORIZONTAL_ALIGNMENT_LEFT, -1, size_line).x) + size_head * 0.9
	_h = size_head * 1.25 + (size_line * 1.4 if line != "" else 0.0) + size_head * 0.3
	custom_minimum_size = Vector2(_w, _h)
	size = custom_minimum_size


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_measure()
	pivot_offset = size * 0.5
	rotation_degrees = tilt
	var sm := ShaderMaterial.new()
	sm.shader = _shader()
	sm.set_shader_parameter("mask", UiKit.tex("stamp_mask"))
	sm.set_shader_parameter("offset", Vector2(randf(), randf()))
	material = sm


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	var f := UiKit.display_font()
	if solid:
		draw_colored_polygon(UiKit.torn(r, 5, 3.0, 12.0), ink)
	else:
		draw_polyline(_ring(r.grow(-3.0)), ink, 6.0)
		draw_polyline(_ring(r.grow(-12.0)), ink, 2.0)
	var tc := UiKit.CREAM if solid else ink
	var hy := size_head * 0.3 + size_head * 1.0
	draw_string(f, Vector2(0, hy), heading, HORIZONTAL_ALIGNMENT_CENTER, size.x, size_head, tc)
	if line != "":
		draw_string(f, Vector2(0, hy + size_line * 1.35), line, HORIZONTAL_ALIGNMENT_CENTER, size.x, size_line, tc)


func _ring(r: Rect2) -> PackedVector2Array:
	var p := UiKit.torn(r, 9, 1.5, 14.0)
	p.append(p[0])
	return p


## Slams the stamp down (from big and faint to its size), holds it, then fades it out. hold < 0: it stays.
func slam(delay := 0.0, hold := 1.6) -> void:
	modulate.a = 0.0
	scale = Vector2(2.1, 2.1)
	var tw := create_tween().set_ignore_time_scale(true)
	if delay > 0.0:
		tw.tween_interval(delay)
	tw.tween_callback(func(): Sfx.event("ui_stamp"))
	tw.tween_property(self, "modulate:a", 1.0, 0.1)
	tw.parallel().tween_property(self, "scale", Vector2.ONE, 0.16).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.tween_property(self, "scale", Vector2(1.04, 1.04), 0.06)
	tw.tween_property(self, "scale", Vector2.ONE, 0.1)
	if hold >= 0.0:
		tw.tween_interval(hold)
		tw.tween_property(self, "modulate:a", 0.0, UiKit.T_OUT)
		tw.tween_callback(queue_free)


static func _shader() -> Shader:
	if _sh != null:
		return _sh
	var sh := Shader.new()
	sh.code = """shader_type canvas_item;
// Worn ink: the stamp mask eats holes into whatever the stamp draws (lines and letters alike).
uniform sampler2D mask : repeat_enable, filter_linear;
uniform vec2 offset = vec2(0.0);
varying vec2 local;

void vertex() {
	local = VERTEX;
}

void fragment() {
	COLOR.a *= texture(mask, local / 220.0 + offset).r;
}
"""
	_sh = sh
	return sh
