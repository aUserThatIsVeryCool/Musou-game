class_name DialogueBox
extends PanelContainer
## Spoken lines with a portrait, a name plate and typewriter text. Three styles:
## in person, "radio" (static, squelch, green tint) and "broadcast" (the regime's loudspeakers).
## Lines arrive through Game.talk(); they queue up and are shown one after another.

const SPEAKERS := {
	"mara": {"name": "Mara Kade", "portrait": "mara", "color": Color(0.55, 0.85, 1.0)},
	"tomas": {"name": "Tomas Varga", "portrait": "tomas", "color": Color(0.55, 0.85, 1.0)},
	"vesna": {"name": "Vesna Dray", "portrait": "vesna", "color": Color(0.55, 0.85, 1.0)},
	"brask": {"name": "Overseer Brask", "portrait": "brask", "color": Color(1.0, 0.35, 0.3)},
	"marr": {"name": "Warden Ilse Marr", "portrait": "marr", "color": Color(1.0, 0.35, 0.3)},
	"kreutz": {"name": "Colonel Anton Kreutz", "portrait": "kreutz", "color": Color(1.0, 0.35, 0.3)},
	"worker": {"name": "Foundry worker", "portrait": "worker", "color": Color(0.85, 0.9, 0.8)},
	"ilya": {"name": "Ilya Sorn", "portrait": "ilya", "color": Color(1.0, 0.8, 0.4)},
	"dana": {"name": "Dana, rebel radio", "portrait": "dana", "color": Color(1.0, 0.8, 0.4)},
	"vorn": {"name": "Grand Marshal Vorn", "portrait": "vorn", "color": Color(1.0, 0.35, 0.3)},
	"officer": {"name": "Directorate officer", "portrait": "officer", "color": Color(1.0, 0.45, 0.4)},
	"prisoner": {"name": "Freed prisoner", "portrait": "prisoner", "color": Color(0.85, 0.9, 0.8)},
	"rebel": {"name": "Rebel fighter", "portrait": "rebel", "color": Color(0.85, 0.9, 0.8)},
	"citizen": {"name": "Citizen of Kaldor", "portrait": "citizen", "color": Color(0.85, 0.9, 0.8)},
}

var _queue: Array = []
var _cur: Dictionary = {}
var _t := 0.0
var _portrait: TextureRect
var _scan: ColorRect
var _name: Label
var _tag: Label
var _text: Label
var _style: StyleBoxFlat
var _tex_cache: Dictionary = {}
var _jitter := 0.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_style = StyleBoxFlat.new()
	_style.bg_color = Color(0.05, 0.045, 0.05, 0.86)
	_style.border_color = Color(0.7, 0.2, 0.15)
	_style.set_border_width_all(2)
	_style.set_corner_radius_all(4)
	_style.set_content_margin_all(12)
	add_theme_stylebox_override("panel", _style)
	custom_minimum_size = Vector2(860, 136)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(row)
	var frame := Control.new()
	frame.custom_minimum_size = Vector2(112, 112)
	frame.clip_contents = true
	row.add_child(frame)
	var bg := ColorRect.new()
	bg.color = Color(0.16, 0.12, 0.12)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	frame.add_child(bg)
	_portrait = TextureRect.new()
	_portrait.set_anchors_preset(Control.PRESET_FULL_RECT)
	_portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	frame.add_child(_portrait)
	_scan = ColorRect.new()  # radio / broadcast scanlines
	_scan.set_anchors_preset(Control.PRESET_FULL_RECT)
	var sh := Shader.new()
	sh.code = """shader_type canvas_item;
uniform vec4 tint : source_color = vec4(0.3, 1.0, 0.5, 0.25);
uniform float t = 0.0;
void fragment() {
	float line = step(0.5, fract(UV.y * 56.0 + t * 3.0));
	float n = fract(sin(dot(floor(UV * 64.0) + floor(t * 20.0), vec2(12.9898, 78.233))) * 43758.5453);
	COLOR = vec4(tint.rgb, tint.a * (0.55 + 0.45 * line) + n * 0.12);
}"""
	var sm := ShaderMaterial.new()
	sm.shader = sh
	_scan.material = sm
	_scan.visible = false
	frame.add_child(_scan)
	var col := VBoxContainer.new()
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.add_theme_constant_override("separation", 4)
	row.add_child(col)
	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 14)
	col.add_child(head)
	_name = Hud.make_label("", 22, Color.WHITE, 5)
	_name.label_settings.font = Hud.heading_font()
	head.add_child(_name)
	_tag = Hud.make_label("", 14, Color(0.5, 1.0, 0.6), 4)
	_tag.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	head.add_child(_tag)
	_text = Hud.make_label("", 20, Color(0.96, 0.93, 0.88), 4)
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text.custom_minimum_size = Vector2(690, 0)
	col.add_child(_text)
	modulate.a = 0.0
	visible = false
	Game.dialogue.connect(push)


## Queues a line. Ambient broadcasts are dropped while someone else is talking.
func push(speaker: String, text: String, mode: String = "") -> void:
	if mode == "broadcast_ambient":
		if not _cur.is_empty() or not _queue.is_empty():
			return
		mode = "broadcast"
	_queue.append({"speaker": speaker, "text": text, "mode": mode})
	if _cur.is_empty():
		_next()


func clear() -> void:
	_queue.clear()
	if not _cur.is_empty():
		_t = 0.0


func busy() -> bool:
	return not _cur.is_empty() or not _queue.is_empty()


func _speaker_info(key: String) -> Dictionary:
	var override_name := ""
	if ":" in key:  # "officer:Warden Kroll"
		override_name = key.get_slice(":", 1)
		key = key.get_slice(":", 0)
	if key == "player":
		key = Game.character
	var info: Dictionary = SPEAKERS.get(key, {"name": key.capitalize(), "portrait": key, "color": Color.WHITE}).duplicate()
	if override_name != "":
		info.name = override_name
	return info


func _portrait_tex(n: String) -> Texture2D:
	if not _tex_cache.has(n):
		var path := "res://assets/portraits/%s.png" % n
		_tex_cache[n] = load(path) if ResourceLoader.exists(path) else load("res://assets/textures/icon_rebel.png")
	return _tex_cache[n]


func _next() -> void:
	if _queue.is_empty():
		_cur = {}
		var t := create_tween()
		t.tween_property(self, "modulate:a", 0.0, 0.25)
		t.tween_callback(func(): visible = _cur.size() > 0)
		Sfx.set_loop("radio_static_loop", -80.0, 0.2)
		return
	_cur = _queue.pop_front()
	var info := _speaker_info(_cur.speaker)
	var mode: String = _cur.mode
	_name.text = info.name
	_name.label_settings.font_color = info.color
	_text.text = _cur.text
	_text.visible_ratio = 0.0
	_portrait.texture = _portrait_tex(info.portrait)
	var sm := _scan.material as ShaderMaterial
	match mode:
		"radio":
			_tag.text = "RADIO"
			_tag.label_settings.font_color = Color(0.5, 1.0, 0.6)
			_style.border_color = Color(0.3, 0.75, 0.4)
			_scan.visible = true
			sm.set_shader_parameter("tint", Color(0.3, 1.0, 0.5, 0.22))
			_portrait.modulate = Color(0.75, 1.0, 0.8)
			Sfx.play("radio_on", null, -6.0, 1.0, 0.05, 0.0)
			Sfx.set_loop("radio_static_loop", -22.0, 0.15)
		"broadcast":
			_tag.text = "MINISTRY BROADCAST"
			_tag.label_settings.font_color = Color(1.0, 0.4, 0.35)
			_style.border_color = Color(0.75, 0.1, 0.08)
			_scan.visible = true
			sm.set_shader_parameter("tint", Color(1.0, 0.2, 0.15, 0.2))
			_portrait.modulate = Color(1.0, 0.75, 0.7)
			Sfx.set_loop("radio_static_loop", -80.0, 0.2)
		_:
			_tag.text = ""
			_style.border_color = Color(0.7, 0.2, 0.15)
			_scan.visible = false
			_portrait.modulate = Color.WHITE
			Sfx.set_loop("radio_static_loop", -80.0, 0.2)
	var n := String(_cur.text).length()
	_cur["type_time"] = n / 48.0
	_cur["hold"] = clampf(1.4 + n * 0.045, 2.6, 7.5) * (0.7 if _queue.size() > 2 else 1.0)
	_t = _cur.type_time + _cur.hold
	if not visible or modulate.a < 0.99:
		visible = true
		var t := create_tween()
		t.tween_property(self, "modulate:a", 1.0, 0.2)


func _process(delta: float) -> void:
	if _cur.is_empty():
		return
	var real := delta / maxf(Engine.time_scale, 0.01)
	_t -= real
	var total: float = _cur.type_time + _cur.hold
	var elapsed: float = total - _t
	_text.visible_ratio = clampf(elapsed / maxf(_cur.type_time, 0.01), 0.0, 1.0)
	if _scan.visible:
		_jitter += real
		(_scan.material as ShaderMaterial).set_shader_parameter("t", _jitter)
	if _t <= 0.0:
		if _cur.mode == "radio" and (_queue.is_empty() or _queue[0].mode != "radio"):
			Sfx.play("radio_off", null, -8.0, 1.0, 0.05, 0.0)
		_next()


## Skips the rest of the typewriter / the current line (used by cut-scenes when skipped).
func skip_current() -> void:
	_t = 0.0
