class_name WantedPoster
extends SubViewport
## The Directorate's wanted poster for the fighter you play: their portrait printed in coarse halftone on
## grey newsprint, their name, and a reward that goes up with every soldier they knock out. The poster is
## drawn once into this viewport (again when the reward changes, at most every couple of seconds) and every
## wanted poster in the level shows it. Posters in liberated districts are torn down with the propaganda
## (Level.liberate_area). The title screen has one too, showing the fighter in the spotlight.

const W := 384
const H := 512
const BASE_REWARD := 5000      # crowns, plus STAGE_REWARD per stage of the campaign
const STAGE_REWARD := 2500
const PER_KO := 25             # crowns per soldier knocked out

## The portrait as cheap print: luminance in rotated halftone dots of ink (the dot grid in poster pixels,
## so it does not change with the portrait's crop), a little contrast, the transparent background left bare.
const HALFTONE := "
shader_type canvas_item;
uniform vec4 ink : source_color = vec4(0.09, 0.08, 0.08, 1.0);
uniform float pitch = 4.2;

void fragment() {
	vec4 c = texture(TEXTURE, UV);
	float lum = dot(c.rgb, vec3(0.3, 0.59, 0.11));
	lum = clamp((lum - 0.16) * 1.65, 0.0, 1.0);
	float dark = (1.0 - lum) * c.a;
	vec2 p = FRAGCOORD.xy / pitch;
	vec2 q = vec2(p.x + p.y, p.y - p.x) * 0.7071;
	vec2 f = fract(q) - 0.5;
	float r = sqrt(dark) * 0.68;
	float d = 1.0 - smoothstep(r - 0.09, r + 0.09, length(f));
	COLOR = vec4(ink.rgb, d * ink.a * step(0.02, dark));
}
"

static var current: WantedPoster

var fighter := ""
var reward := 0
var follow_kos := true         # battles: the reward follows Game.ko_count
var _name: Label
var _title: Label
var _reward: Label
var _portrait: TextureRect
var _wait := 0.0
var _dirty := false


## The texture every wanted poster of the current level shows (made on first use, as a child of `host`).
static func texture_for(host: Node, in_battle := true) -> Texture2D:
	# a poster left over from the scene before (the title screen while a stage loads) is not reused
	if current == null or not is_instance_valid(current) or not current.is_inside_tree() \
			or current.follow_kos != in_battle:
		current = WantedPoster.new()
		current.follow_kos = in_battle
		host.add_child(current)
		current._build()
		current.set_fighter(Game.character)
		if in_battle:
			current._on_ko(Game.ko_count)
	return current.get_texture()


## A wanted poster for a wall: a Sprite3D the size of the propaganda posters.
static func sprite(host: Node) -> Sprite3D:
	var s := Sprite3D.new()
	s.texture = texture_for(host, Game.in_battle or Game.battle != null)
	s.pixel_size = 0.0034
	s.shaded = true
	s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	return s


func _build() -> void:
	size = Vector2i(W, H)
	transparent_bg = true
	disable_3d = true
	render_target_update_mode = SubViewport.UPDATE_ONCE
	var root := Control.new()
	root.size = Vector2(W, H)
	add_child(root)
	# the sheet: grey newsprint with torn edges
	var paper := Polygon2D.new()
	paper.polygon = UiKit.torn(Rect2(6, 5, W - 12, H - 10), 41, 4.0, 12.0)
	paper.texture = UiKit.tex("paper")
	paper.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	paper.color = Color(0.86, 0.85, 0.8)
	root.add_child(paper)
	var ink := UiKit.INK
	_label(root, "WANTED", 94, ink, Rect2(0, 2, W, 112), UiKit.display_font())
	var rule := ColorRect.new()
	rule.color = ink
	rule.position = Vector2(34, 112)
	rule.size = Vector2(W - 68, 3)
	root.add_child(rule)
	_label(root, "DEAD  OR  ALIVE", 22, UiKit.RED_DEEP, Rect2(0, 116, W, 28), UiKit.display_font())
	# the portrait in a printed frame
	var frame := ColorRect.new()
	frame.color = ink
	frame.position = Vector2(70, 150)
	frame.size = Vector2(244, 214)
	root.add_child(frame)
	var back := ColorRect.new()
	back.color = Color(0.78, 0.77, 0.72)
	back.position = Vector2(74, 154)
	back.size = Vector2(236, 206)
	root.add_child(back)
	_portrait = TextureRect.new()
	_portrait.position = Vector2(74, 154)
	_portrait.size = Vector2(236, 206)
	_portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var sm := ShaderMaterial.new()
	var sh := Shader.new()
	sh.code = HALFTONE
	sm.shader = sh
	_portrait.material = sm
	_portrait.clip_contents = true
	root.add_child(_portrait)
	_name = _label(root, "", 40, ink, Rect2(0, 366, W, 48), UiKit.display_font())
	_title = _label(root, "", 17, ink, Rect2(0, 410, W, 24), UiKit.bold_font())
	# the reward on a red band
	var band := ColorRect.new()
	band.color = UiKit.RED
	band.position = Vector2(22, 440)
	band.size = Vector2(W - 44, 56)
	root.add_child(band)
	_label(root, "REWARD", 15, UiKit.CREAM, Rect2(0, 440, W, 20), UiKit.bold_font())
	_reward = _label(root, "", 30, UiKit.CREAM, Rect2(0, 456, W, 40), UiKit.display_font())
	# a rubber stamp across the corner of the portrait
	var stamp := Control.new()
	stamp.position = Vector2(212, 322)
	stamp.rotation = deg_to_rad(-14.0)
	root.add_child(stamp)
	var st := _label(stamp, "ENEMY OF THE STATE", 15, Color(UiKit.RED, 0.85), Rect2(-92, -14, 184, 28),
			UiKit.display_font())
	var box := ReferenceRect.new()
	box.border_color = Color(UiKit.RED, 0.85)
	box.border_width = 2.5
	box.editor_only = false
	box.position = Vector2(-96, -14)
	box.size = Vector2(192, 28)
	stamp.add_child(box)
	st.z_index = 1
	if follow_kos and not Game.ko_changed.is_connected(_on_ko):
		Game.ko_changed.connect(_on_ko)


func _label(parent: Node, text: String, sz: int, col: Color, r: Rect2, font: Font) -> Label:
	var l := Label.new()
	l.text = text
	l.label_settings = UiKit.label_settings(sz, col, 0, font)
	l.position = r.position
	l.size = r.size
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	parent.add_child(l)
	return l


func set_fighter(id: String) -> void:
	if id == fighter:
		return
	fighter = id
	var ch: Dictionary = Player.CHARS.get(id, Player.CHARS["mara"])
	_name.text = String(ch.name).to_upper()
	_title.text = "CALLED \"%s\"" % String(ch.title).to_upper()
	var p := "res://assets/portraits/%s.png" % id
	_portrait.texture = load(p) if ResourceLoader.exists(p) else null
	_redraw()


func set_reward(crowns: int) -> void:
	if crowns == reward:
		return
	reward = crowns
	_reward.text = "%s CROWNS" % _grouped(crowns)
	_dirty = true


func _on_ko(total: int) -> void:
	set_reward(BASE_REWARD + STAGE_REWARD * maxi(0, Campaign.current) + PER_KO * total)


static func _grouped(n: int) -> String:
	var s := str(n)
	var out := ""
	while s.length() > 3:
		out = "," + s.substr(s.length() - 3) + out
		s = s.substr(0, s.length() - 3)
	return s + out


func _redraw() -> void:
	_dirty = false
	_wait = 2.0
	render_target_update_mode = SubViewport.UPDATE_ONCE


func _process(delta: float) -> void:
	_wait -= delta
	if _dirty and _wait <= 0.0:
		_redraw()
