class_name DialogueBox
extends PanelContainer
## Spoken lines as subtitles low on the screen: a small portrait that blinks and speaks the line, the speaker's
## name and typewriter text on a soft ink band. Three styles: in person; "radio" (the portrait breaks up into static and scanlines, a crackling
## RADIO tag); "broadcast" (the regime's loudspeakers: a red-tinted portrait and a MINISTRY BROADCAST tag).
## Lines arrive through Game.talk(); they queue up and are shown one after another.

## Everybody who speaks and is not a fighter (those: Fighters.CARDS).
const SPEAKERS := {
	"brask": {"name": "Overseer Brask", "portrait": "brask", "side": "regime"},
	"marr": {"name": "Warden Ilse Marr", "portrait": "marr", "side": "regime"},
	"kreutz": {"name": "Colonel Anton Kreutz", "portrait": "kreutz", "side": "regime"},
	"skarn": {"name": "Commodore Skarn", "portrait": "skarn", "side": "regime"},
	"worker": {"name": "Foundry worker", "portrait": "worker", "side": "people"},
	"ilya": {"name": "Ilya Sorn", "portrait": "ilya", "side": "rebel"},
	"dana": {"name": "Dana, rebel radio", "portrait": "dana", "side": "rebel"},
	"vorn": {"name": "Grand Marshal Vorn", "portrait": "vorn", "side": "regime"},
	"bram": {"name": "Bram, dockers' union", "portrait": "bram", "side": "rebel"},
	"strahl": {"name": "Chief Engineer Strahl", "portrait": "strahl", "side": "regime"},
	"enna": {"name": "Enna, cableway", "portrait": "enna", "side": "rebel"},
	"officer": {"name": "Directorate officer", "portrait": "officer", "side": "regime"},
	"prisoner": {"name": "Freed prisoner", "portrait": "prisoner", "side": "people"},
	"rebel": {"name": "Rebel fighter", "portrait": "rebel", "side": "rebel"},
	"citizen": {"name": "Citizen of Kaldor", "portrait": "citizen", "side": "people"},
}
const WIDTH := 1040.0
const PORTRAIT := 92.0
const LETTERS := 48.0        # typed per second
const FACES := 4            # pictures in a portrait's strip (tools/portraits.gd): at rest, eyes shut, talking, mouth open

var _queue: Array = []
var _cur: Dictionary = {}
var _t := 0.0
var _portrait: TextureRect
var _frame: Control
var _name: Label
var _tag: PaperPanel
var _tag_label: Label
var _text: Label
var _side := "rebel"
var _mode := ""
var _tex_cache: Dictionary = {}
var _jitter := 0.0
var _moves := false         # the portrait has a strip of faces
var _blink := 2.0           # seconds until its eyes shut (below zero while they are shut)
var _syllable := 0.0        # seconds until its lips move on
var _mouth := 0             # which picture of the strip its lips are at


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_PAUSABLE
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var sb := StyleBoxEmpty.new()
	sb.content_margin_left = 24
	sb.content_margin_right = 24
	sb.content_margin_top = 10
	sb.content_margin_bottom = 10
	add_theme_stylebox_override("panel", sb)
	custom_minimum_size = Vector2(WIDTH, PORTRAIT + 20)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 18)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(row)
	_frame = Control.new()
	_frame.custom_minimum_size = Vector2(PORTRAIT, PORTRAIT)
	_frame.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	_frame.clip_contents = true
	_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_frame.draw.connect(_draw_frame_back)
	row.add_child(_frame)
	_portrait = TextureRect.new()
	_portrait.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var sm := ShaderMaterial.new()
	sm.shader = _portrait_shader()
	_portrait.material = sm
	_frame.add_child(_portrait)
	var rim := Control.new()   # the frame's rim over the portrait
	rim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	rim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	rim.draw.connect(func():
		var c := UiKit.RED if _side == "rebel" else (UiKit.STEEL if _side == "regime" else UiKit.CREAM_DIM)
		rim.draw_rect(Rect2(Vector2.ONE, rim.size - Vector2(2, 2)), c, false, 3.0))
	_frame.add_child(rim)
	var col := VBoxContainer.new()
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.add_theme_constant_override("separation", 2)
	col.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(col)
	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 12)
	head.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(head)
	_name = UiKit.label("", UiKit.S, UiKit.CREAM, 4, UiKit.display_font())
	_name.uppercase = true
	head.add_child(_name)
	_tag = PaperPanel.create(PaperPanel.Look.INK, Vector4(10, 1, 12, 2), 3)
	_tag.slant = 5.0
	_tag.shadow = 0.0
	_tag.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	head.add_child(_tag)
	_tag_label = UiKit.label("", 13, UiKit.CREAM, 0, UiKit.display_font())
	_tag.add_child(_tag_label)
	_text = UiKit.label("", UiKit.M, UiKit.CREAM, 5)
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text.custom_minimum_size = Vector2(WIDTH - PORTRAIT - 80, 0)
	col.add_child(_text)
	modulate.a = 0.0
	visible = false
	Game.dialogue.connect(push)


## The soft ink band behind the subtitles.
func _draw() -> void:
	draw_texture_rect(UiKit.band_texture(), Rect2(Vector2(-120, 0), size + Vector2(240, 0)), false,
			Color(UiKit.INK, 0.62))


func _draw_frame_back() -> void:
	_frame.draw_rect(Rect2(Vector2.ZERO, _frame.size), UiKit.INK if _mode != "" else Color(0.2, 0.15, 0.14))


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
		key = Game.in_hand()
	var info: Dictionary = SPEAKERS.get(key, {"name": key.capitalize(), "portrait": key, "side": "people"}).duplicate()
	if Fighters.exists(key):
		info = {"name": Fighters.known_as(key), "portrait": key, "side": "rebel"}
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
		UiKit.hide_item(self, UiKit.T_OUT, 0.0, Vector2(0, 10))
		Sfx.set_loop("radio_static_loop", -80.0, 0.2)
		return
	_cur = _queue.pop_front()
	var info := _speaker_info(_cur.speaker)
	_mode = _cur.mode
	_side = String(info.side)
	_name.text = info.name
	_name.label_settings.font_color = UiKit.CREAM
	_text.text = _cur.text
	_text.visible_ratio = 0.0
	_portrait.texture = _portrait_tex(info.portrait)
	var sm := _portrait.material as ShaderMaterial
	_moves = ResourceLoader.exists("res://assets/portraits/%s_face.png" % info.portrait)
	_mouth = 0
	_syllable = 0.15
	sm.set_shader_parameter("faces", FACES if _moves else 0)
	sm.set_shader_parameter("face", 0)
	if _moves:
		sm.set_shader_parameter("strip", _portrait_tex(info.portrait + "_face"))
	match _mode:
		"radio":
			_tag.visible = true
			_tag.look = PaperPanel.Look.INK
			_tag_label.text = "((( RADIO"
			sm.set_shader_parameter("mode", 1)
			Sfx.play("radio_on", null, -6.0, 1.0, 0.05, 0.0)
			Sfx.set_loop("radio_static_loop", -22.0, 0.15)
		"broadcast":
			_tag.visible = true
			_tag.look = PaperPanel.Look.RED
			_tag_label.text = "MINISTRY BROADCAST"
			_side = "regime"
			sm.set_shader_parameter("mode", 2)
			Sfx.set_loop("radio_static_loop", -80.0, 0.2)
		_:
			_tag.visible = false
			sm.set_shader_parameter("mode", 0)
			Sfx.set_loop("radio_static_loop", -80.0, 0.2)
	_tag.queue_redraw()
	_frame.queue_redraw()
	for c in _frame.get_children():
		(c as Control).queue_redraw()
	var n := String(_cur.text).length()
	_cur["type_time"] = n / LETTERS
	_cur["hold"] = _hold(n) * (0.7 if _queue.size() > 2 else 1.0)
	_t = _cur.type_time + _cur.hold
	# as long as it takes to say it, but no longer than it can be read
	_cur["speak"] = minf(0.4 + n / 15.0, _t - 0.5)
	FaceLife.say(_cur.speaker, _cur.text, _cur.speak, _mode)
	if not visible or modulate.a < 0.99:
		UiKit.show_item(self, Vector2(0, 14))


static func _hold(letters: int) -> float:
	return clampf(1.4 + letters * 0.045, 2.6, 7.5)


## How long a line stays on the screen (cut-scenes plan with it).
static func seconds(text: String) -> float:
	return text.length() / LETTERS + _hold(text.length())


func _process(delta: float) -> void:
	if _cur.is_empty():
		return
	var real := delta / maxf(Engine.time_scale, 0.01)
	_t -= real
	var total: float = _cur.type_time + _cur.hold
	var elapsed: float = total - _t
	_text.visible_ratio = clampf(elapsed / maxf(_cur.type_time, 0.01), 0.0, 1.0)
	if _moves:
		_move_face(real, elapsed / maxf(_cur.speak, 0.1))
	if _mode != "":
		_jitter += real
		(_portrait.material as ShaderMaterial).set_shader_parameter("t", _jitter)
		if _mode == "radio":   # the tag crackles
			_tag_label.modulate.a = 0.55 + 0.45 * float(int(_jitter * 13.0) % 3 != 0)
	if _t <= 0.0:
		if _cur.mode == "radio" and (_queue.is_empty() or _queue[0].mode != "radio"):
			Sfx.play("radio_off", null, -8.0, 1.0, 0.05, 0.0)
		_next()


## The portrait blinks now and then, and its lips move while the line is said (said: 0..1), resting at commas and
## full stops.
func _move_face(dt: float, said: float) -> void:
	_blink -= dt
	if _blink < -0.13:
		_blink = randf_range(1.6, 4.5)
	_syllable -= dt
	if _syllable <= 0.0:
		_syllable = randf_range(0.08, 0.15)
		var at := int(String(_cur.text).length() * said)
		var pause := false
		for c in String(_cur.text).substr(maxi(at - 2, 0), 3):
			pause = pause or c in ".,;:!?-"
		var now := _mouth
		while now == _mouth and said < 1.0 and not pause:   # another picture than before
			now = [0, 2, 2, 3][randi() % 4]
		_mouth = 0 if said >= 1.0 or pause else now
	(_portrait.material as ShaderMaterial).set_shader_parameter("face", 1 if _blink < 0.0 else _mouth)


## Skips the rest of the typewriter / the current line (used by cut-scenes when skipped).
func skip_current() -> void:
	_t = 0.0


static func _portrait_shader() -> Shader:
	var sh := Shader.new()
	sh.code = """shader_type canvas_item;
// mode 0: the portrait as it is. 1: radio - cream and ink static, scanlines, a rolling tear.
// 2: the Ministry's broadcast - the same in red.
uniform int mode = 0;
uniform float t = 0.0;
// the moving portrait: a strip of faces, and which of them to show
uniform sampler2D strip : filter_linear, repeat_disable;
uniform int faces = 0;
uniform int face = 0;
varying vec4 vcol;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

void vertex() {
	vcol = COLOR;
}

void fragment() {
	vec2 uv = UV;
	if (mode > 0) {
		float row = floor(uv.y * 26.0);
		float tear = step(0.9, hash(vec2(row, floor(t * 9.0))));
		uv.x += (hash(vec2(floor(uv.y * 70.0), floor(t * 22.0))) - 0.5) * 0.025 + tear * 0.05;
	}
	vec4 c;
	if (faces > 0) {
		c = texture(strip, vec2((float(face) + clamp(uv.x, 0.005, 0.995)) / float(faces), uv.y));
	} else {
		c = texture(TEXTURE, uv);
	}
	if (mode > 0) {
		float l = smoothstep(0.08, 0.8, dot(c.rgb, vec3(0.3, 0.59, 0.11)));
		vec3 lite = mode == 2 ? vec3(0.95, 0.32, 0.22) : vec3(0.95, 0.91, 0.82);
		vec3 d = mix(vec3(0.075, 0.065, 0.065), lite, l);
		float scan = 0.72 + 0.28 * step(0.5, fract(uv.y * 38.0 + t * 1.5));
		float n = hash(floor(uv * 64.0) + floor(t * 24.0));
		c.rgb = d * scan + (n - 0.5) * 0.25;
	}
	COLOR = c * vcol;
}
"""
	return sh
