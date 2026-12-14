class_name Hud
extends CanvasLayer
## In-battle interface: health / fury, KO and combo counters, objective,
## morale tug-of-war, mission events, message log, minimap, officer health
## bar, lock-on reticle, pause menu (with settings) and end screen.

const C_PANEL := Color(0.06, 0.05, 0.06, 0.72)
const C_HP := Color(0.32, 0.78, 0.42)
const C_HP_LOW := Color(0.9, 0.25, 0.2)
const C_FURY := Color(1.0, 0.42, 0.12)
const C_RED := Color(0.85, 0.12, 0.1)
const C_GOLD := Color(1.0, 0.8, 0.3)

var battle: Node
var hp_bar: ProgressBar
var hp_lag: ProgressBar
var fury_bar: ProgressBar
var fury_label: Label
var hp_text: Label
var ko_label: Label
var combo_box: Control
var combo_label: Label
var objective_label: Label
var timer_label: Label
var focus_box: Control
var focus_name: Label
var focus_bar: ProgressBar
var focus_unit: Unit
var log_box: VBoxContainer
var minimap: Minimap
var outpost_box: VBoxContainer
var pause_layer: Control
var end_layer: Control
var name_label: Label
var level_label: Label
var xp_bar: ProgressBar
var _levelup_box: VBoxContainer
var sub_label: Label
var morale_bar: ProgressBar
var morale_label: Label
var event_label: Label
var reticle: Control
var _lock: Unit
var _morale_shown := 0.0
var _event_scan := 0.0
var _focus_scan := 0.0
var _combo_t := 0.0
var _fury_full := false
var _regen := false          # the hero is healing out of combat
var _pulse := 0.0
var _outpost_labels: Dictionary = {}
var dialogue: DialogueBox
var _elems: Dictionary = {}      # HUD groups that the HUD mode / cut-scenes hide
var _morale_row: Control
var _bars: Array[ColorRect] = []  # cinematic letterbox
var _title: Label
var _subtitle: Label
var _title_box: VBoxContainer
var _fade: ColorRect
var _hint: Label
var _root: Control
var touch: TouchControls          # on-screen controls (phones / tablets)
var _ko_shift := 0.0
var sub_bar: SubBar


static func label_settings(size: int, color := Color.WHITE, outline := 6) -> LabelSettings:
	var ls := LabelSettings.new()
	ls.font_size = size
	ls.font_color = color
	ls.outline_size = outline
	ls.outline_color = Color(0, 0, 0, 0.85)
	ls.shadow_size = 2
	ls.shadow_color = Color(0, 0, 0, 0.5)
	ls.shadow_offset = Vector2(2, 2)
	return ls


static func heading_font() -> Font:
	var f := SystemFont.new()
	f.font_names = PackedStringArray(["Impact", "Oswald", "Bebas Neue", "Arial Black", "DejaVu Sans Condensed",
		"Liberation Sans Narrow", "Sans"])
	f.font_weight = 800
	return f


static func make_label(text: String, size: int, color := Color.WHITE, outline := 6) -> Label:
	var l := Label.new()
	l.text = text
	l.label_settings = label_settings(size, color, outline)
	return l


static func make_bar(fill: Color, bg := Color(0.05, 0.04, 0.04, 0.85), h := 18.0) -> ProgressBar:
	var b := ProgressBar.new()
	b.show_percentage = false
	b.custom_minimum_size = Vector2(0, h)
	var sf := StyleBoxFlat.new()
	sf.bg_color = fill
	sf.set_corner_radius_all(2)
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = Color(0, 0, 0, 0.9)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(2)
	b.add_theme_stylebox_override("fill", sf)
	b.add_theme_stylebox_override("background", sb)
	b.max_value = 1.0
	b.step = 0.0001
	b.value = 1.0
	return b


static func make_button(text: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(320, 52)
	b.add_theme_font_size_override("font_size", 24)
	var n := StyleBoxFlat.new()
	n.bg_color = Color(0.1, 0.08, 0.08, 0.85)
	n.border_color = Color(0.55, 0.12, 0.1)
	n.set_border_width_all(2)
	n.set_corner_radius_all(3)
	var hv := n.duplicate() as StyleBoxFlat
	hv.bg_color = Color(0.55, 0.1, 0.08, 0.95)
	hv.border_color = C_GOLD
	b.add_theme_stylebox_override("normal", n)
	b.add_theme_stylebox_override("hover", hv)
	b.add_theme_stylebox_override("focus", hv)
	b.add_theme_stylebox_override("pressed", hv)
	b.add_theme_color_override("font_color", Color(0.95, 0.9, 0.85))
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_focus_color", Color.WHITE)
	b.pressed.connect(func():
		Sfx.play("ui_confirm", null, -6.0, 1.0, 0.0)
		cb.call())
	b.focus_entered.connect(func(): Sfx.play("ui_move", null, -12.0, 1.0, 0.05, 0.03))
	b.mouse_entered.connect(func(): b.grab_focus())
	return b


func _panel(rect_min: Vector2) -> PanelContainer:
	var p := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = C_PANEL
	sb.border_color = Color(0.55, 0.12, 0.1, 0.9)
	sb.border_width_left = 4
	sb.content_margin_left = 14
	sb.content_margin_right = 14
	sb.content_margin_top = 8
	sb.content_margin_bottom = 10
	p.add_theme_stylebox_override("panel", sb)
	p.custom_minimum_size = rect_min
	return p


func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	_root = root

	# --- player status (top left)
	var st := _panel(Vector2(420, 0))
	st.position = Vector2(24, 20)
	root.add_child(st)
	_elems["status"] = st
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 4)
	st.add_child(v)
	var name_row := HBoxContainer.new()
	var icon := TextureRect.new()
	icon.texture = load("res://assets/textures/icon_rebel.png")
	icon.custom_minimum_size = Vector2(34, 34)
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	name_row.add_child(icon)
	level_label = make_label("Lv 1", 22, C_GOLD, 5)
	level_label.label_settings.font = heading_font()
	level_label.custom_minimum_size = Vector2(0, 0)
	name_row.add_child(level_label)
	name_label = make_label("", 24, Color(1, 0.95, 0.9))
	name_label.label_settings.font = heading_font()
	name_row.add_child(name_label)
	sub_label = make_label("", 16, Color(0.95, 0.5, 0.4), 4)
	sub_label.size_flags_vertical = Control.SIZE_SHRINK_END
	name_row.add_child(sub_label)
	v.add_child(name_row)
	var hp_stack := Control.new()
	hp_stack.custom_minimum_size = Vector2(390, 20)
	v.add_child(hp_stack)
	hp_lag = make_bar(Color(1.0, 0.92, 0.8), Color(0.05, 0.04, 0.04, 0.85), 20)
	hp_lag.set_anchors_preset(Control.PRESET_FULL_RECT)
	hp_stack.add_child(hp_lag)
	hp_bar = make_bar(C_HP, Color(0, 0, 0, 0), 20)
	hp_bar.set_anchors_preset(Control.PRESET_FULL_RECT)
	hp_stack.add_child(hp_bar)
	hp_text = make_label("1400 / 1400", 13, Color.WHITE, 4)
	hp_text.set_anchors_preset(Control.PRESET_FULL_RECT)
	hp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hp_text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	hp_stack.add_child(hp_text)
	fury_bar = make_bar(C_FURY, Color(0.05, 0.04, 0.04, 0.85), 12)
	fury_bar.value = 0.0
	v.add_child(fury_bar)
	xp_bar = make_bar(C_GOLD.darkened(0.1), Color(0.05, 0.04, 0.04, 0.85), 5)
	xp_bar.value = 0.0
	xp_bar.tooltip_text = "Experience"
	v.add_child(xp_bar)
	fury_label = make_label("FURY", 15, Color(1, 0.7, 0.5), 4)
	v.add_child(fury_label)
	# sub-weapon pouch under the status panel
	sub_bar = SubBar.new()
	sub_bar.position = Vector2(28, 150)
	root.add_child(sub_bar)
	_elems["subs"] = sub_bar

	# --- objective (top center)
	var top := VBoxContainer.new()
	top.set_anchors_preset(Control.PRESET_CENTER_TOP)
	top.position = Vector2(-330, 18)
	top.custom_minimum_size = Vector2(660, 0)
	top.alignment = BoxContainer.ALIGNMENT_BEGIN
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(top)
	_elems["top"] = top
	objective_label = make_label("", 21, Color(1, 0.92, 0.75))
	objective_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	top.add_child(objective_label)
	timer_label = make_label("00:00", 16, Color(0.85, 0.8, 0.75), 4)
	timer_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	top.add_child(timer_label)
	# morale: blue (uprising) pushes against red (Directorate)
	var mrow := HBoxContainer.new()
	_morale_row = mrow
	mrow.alignment = BoxContainer.ALIGNMENT_CENTER
	mrow.add_theme_constant_override("separation", 10)
	top.add_child(mrow)
	var ml := make_label("UPRISING", 14, Color(0.55, 0.8, 1.0), 4)
	mrow.add_child(ml)
	morale_bar = make_bar(Color(0.3, 0.6, 1.0), Color(0.75, 0.12, 0.1, 0.95), 12)
	morale_bar.custom_minimum_size = Vector2(340, 12)
	morale_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	morale_bar.value = 0.5
	mrow.add_child(morale_bar)
	var mr := make_label("DIRECTORATE", 14, Color(1.0, 0.45, 0.4), 4)
	mrow.add_child(mr)
	morale_label = make_label("", 14, Color(0.9, 0.85, 0.8, 0.9), 4)
	morale_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	top.add_child(morale_label)
	event_label = make_label("", 18, C_GOLD, 5)
	event_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	event_label.visible = false
	top.add_child(event_label)
	focus_box = VBoxContainer.new()
	focus_box.visible = false
	top.add_child(focus_box)
	focus_name = make_label("", 20, Color(1, 0.55, 0.45))
	focus_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	focus_box.add_child(focus_name)
	focus_bar = make_bar(C_RED, Color(0.05, 0.04, 0.04, 0.85), 14)
	focus_bar.custom_minimum_size = Vector2(520, 14)
	focus_bar.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	focus_box.add_child(focus_bar)

	# --- minimap + outposts (top right)
	minimap = Minimap.new()
	minimap.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	minimap.position = Vector2(-254, 20)
	minimap.custom_minimum_size = Vector2(230, 230)
	minimap.size = Vector2(230, 230)
	root.add_child(minimap)
	_elems["minimap"] = minimap
	outpost_box = VBoxContainer.new()
	outpost_box.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	outpost_box.position = Vector2(-254, 258)
	outpost_box.custom_minimum_size = Vector2(230, 0)
	outpost_box.add_theme_constant_override("separation", 0)
	root.add_child(outpost_box)
	_elems["outposts"] = outpost_box

	# --- KO counter (right)
	var kob := VBoxContainer.new()
	kob.set_anchors_preset(Control.PRESET_CENTER_RIGHT)
	kob.position = Vector2(-250, -10)
	kob.custom_minimum_size = Vector2(226, 0)
	root.add_child(kob)
	_elems["ko"] = kob
	var kot := make_label("KO", 20, Color(0.9, 0.85, 0.8))
	kot.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	kob.add_child(kot)
	ko_label = make_label("0", 54, C_GOLD, 10)
	ko_label.label_settings.font = heading_font()
	ko_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	kob.add_child(ko_label)

	# --- combo (left middle)
	combo_box = Control.new()
	combo_box.set_anchors_preset(Control.PRESET_CENTER_LEFT)
	combo_box.position = Vector2(40, -60)
	combo_box.visible = false
	root.add_child(combo_box)
	combo_label = make_label("0", 64, Color(1, 0.95, 0.85), 10)
	combo_label.label_settings.font = heading_font()
	combo_box.add_child(combo_label)
	var ht := make_label("HITS", 24, Color(1, 0.5, 0.35), 6)
	ht.position = Vector2(4, 74)
	combo_box.add_child(ht)

	# --- message log (bottom left)
	log_box = VBoxContainer.new()
	log_box.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	log_box.position = Vector2(26, -250)
	log_box.custom_minimum_size = Vector2(760, 230)
	log_box.alignment = BoxContainer.ALIGNMENT_END
	log_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(log_box)
	_elems["log"] = log_box

	# --- lock-on reticle (drawn over the locked enemy)
	reticle = Control.new()
	reticle.set_anchors_preset(Control.PRESET_FULL_RECT)
	reticle.mouse_filter = Control.MOUSE_FILTER_IGNORE
	reticle.draw.connect(_draw_reticle)
	root.add_child(reticle)
	_elems["reticle"] = reticle

	# --- controls hint (bottom right)
	var hint := make_label("[LMB/J] Attack   [RMB/K] Charge   [Q] Fury   [Space] Dodge   [Ctrl] Guard   [E] Item  [1-4/Wheel] Pick   [Tab/F] Lock-on   [H] HUD   [Esc] Pause",
			14, Color(0.85, 0.8, 0.75, 0.8), 4)
	hint.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	hint.position = Vector2(-1020, -34)
	hint.custom_minimum_size = Vector2(1000, 0)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	root.add_child(hint)
	_elems["hint"] = hint
	_hint = hint
	_elems["combo"] = combo_box

	# --- cinematic layer: letterbox bars, title card, dialogue box, fade
	for i in 2:
		var bar := ColorRect.new()
		bar.color = Color.BLACK
		bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(bar)
		bar.anchor_left = 0.0
		bar.anchor_right = 1.0
		bar.anchor_top = 0.0 if i == 0 else 1.0
		bar.anchor_bottom = 0.0 if i == 0 else 1.0
		bar.offset_left = 0.0
		bar.offset_right = 0.0
		bar.offset_top = 0.0
		bar.offset_bottom = 0.0
		_bars.append(bar)
	_title_box = VBoxContainer.new()
	_title_box.set_anchors_preset(Control.PRESET_CENTER)
	_title_box.position = Vector2(-600, -170)
	_title_box.custom_minimum_size = Vector2(1200, 0)
	_title_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_title_box.modulate.a = 0.0
	root.add_child(_title_box)
	_title = make_label("", 66, Color(1.0, 0.92, 0.82), 12)
	_title.label_settings.font = heading_font()
	_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_title_box.add_child(_title)
	_subtitle = make_label("", 24, Color(1.0, 0.55, 0.45), 6)
	_subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_title_box.add_child(_subtitle)
	dialogue = DialogueBox.new()
	dialogue.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	dialogue.position = Vector2(-430, -270)
	root.add_child(dialogue)
	_fade = ColorRect.new()
	_fade.color = Color(0, 0, 0, 0)
	_fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_fade)

	_build_pause(root)
	Game.message.connect(_on_message)
	Game.ko_changed.connect(_on_ko)
	Game.combo_changed.connect(_on_combo)
	Game.objective_changed.connect(func(t: String): objective_label.text = t)
	Game.focus_changed.connect(_on_focus)
	Game.morale_changed.connect(_on_morale)
	_on_morale(Game.morale)
	Settings.changed.connect(_sync_touch)
	Settings.changed.connect(apply_hud_mode)
	Game.cinematic_changed.connect(func(_on: bool): apply_hud_mode())
	_sync_touch()
	apply_hud_mode()


func bind(b: Node) -> void:
	battle = b
	var p: Player = b.player
	p.hp_changed.connect(_on_hp)
	p.regen_changed.connect(_on_regen)
	p.fury_changed.connect(_on_fury)
	p.lock_changed.connect(func(u: Unit): _lock = u)
	p.xp_changed.connect(_on_xp)
	p.leveled_up.connect(_on_level_up)
	sub_bar.bind(p)
	var prog := Progression.progress(Campaign.fighter_xp(p.char_id))
	_on_xp(p.level, prog.x, prog.y)
	name_label.text = p.display_name.to_upper()
	sub_label.text = "  " + p.title
	_on_hp(p.hp, p.max_hp)
	hp_lag.value = 1.0
	minimap.battle = b
	_sync_outposts()


## Adds a row for every outpost of the battle that has none yet (stages can add outposts later on).
func _sync_outposts() -> void:
	if battle == null or not "outposts" in battle:
		return
	for o in battle.outposts:
		if _outpost_labels.has(o) or not is_instance_valid(o):
			continue
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 12)
		var l := make_label("", 15, Color.WHITE, 4)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(l)
		var bar := make_bar(C_RED, Color(0.05, 0.04, 0.04, 0.85), 8)
		bar.custom_minimum_size = Vector2(64, 8)
		bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		row.add_child(bar)
		outpost_box.add_child(row)
		_outpost_labels[o] = [l, bar]
		o.status_changed.connect(_on_outpost)
		_on_outpost(o)


## Adds or removes the on-screen touch controls to match Settings.touch_controls.
func _sync_touch() -> void:
	var want := Settings.touch_active()
	if want and touch == null:
		touch = TouchControls.new()
		touch.hud = self
		_root.add_child(touch)
		_root.move_child(touch, _fade.get_index())
	elif not want and touch != null:
		touch.release_all()
		touch.queue_free()
		touch = null
	# the KO counter moves up out of the way of the touch buttons
	var ko := _elems["ko"] as Control
	var dy := (-160.0 if touch != null else 0.0) - _ko_shift
	_ko_shift += dy
	ko.offset_top += dy
	ko.offset_bottom += dy


# --- HUD mode, cut-scenes ----------------------------------------------------------------------------------

## Full / Minimal / Hidden (Settings.hud_mode). During cut-scenes only the dialogue box stays.
func apply_hud_mode() -> void:
	var mode := Settings.hud_mode
	var cine := Game.cinematic
	var full := mode == 0 and not cine
	var minimal := mode <= 1 and not cine
	for k in ["minimap", "outposts", "ko", "hint", "log"]:
		_elems[k].visible = full
	_elems["hint"].visible = full and touch == null
	for k in ["status", "reticle", "subs"]:
		_elems[k].visible = minimal
	if not minimal:
		combo_box.visible = false
	_elems["top"].visible = minimal
	objective_label.visible = full
	timer_label.visible = full
	_morale_row.visible = full
	morale_label.visible = full


func cycle_hud_mode() -> void:
	Settings.hud_mode = (Settings.hud_mode + 1) % 3
	Settings.save_settings()
	Settings.apply()
	Game.say("HUD: %s" % Settings.HUD_NAMES[Settings.hud_mode], Game.COL_INFO)


func letterbox(on: bool, time: float = 0.6) -> void:
	var h := 92.0 if on else 0.0
	for i in _bars.size():
		var bar := _bars[i]
		var t := bar.create_tween().set_ignore_time_scale(true).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		if i == 0:
			t.tween_property(bar, "offset_bottom", h, time)
		else:
			t.tween_property(bar, "offset_top", -h, time)


## A big centred title, e.g. a boss name. Fades in, holds, fades out.
func title_card(title: String, subtitle: String = "", hold: float = 2.4) -> void:
	_title.text = title
	_subtitle.text = subtitle
	var t := _title_box.create_tween().set_ignore_time_scale(true)
	_title_box.modulate.a = 0.0
	_title_box.scale = Vector2(1.06, 1.06)
	_title_box.pivot_offset = Vector2(600, 60)
	t.tween_property(_title_box, "modulate:a", 1.0, 0.45)
	t.parallel().tween_property(_title_box, "scale", Vector2.ONE, 0.9).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_interval(hold)
	t.tween_property(_title_box, "modulate:a", 0.0, 0.6)


## Fades the screen to black (alpha 1) or back (alpha 0). Await the returned tween to wait.
func fade_to(alpha: float, time: float) -> Tween:
	var t := _fade.create_tween().set_ignore_time_scale(true)
	t.tween_property(_fade, "color:a", alpha, time)
	return t


# --- updates ----------------------------------------------------------------------------------------------

func _on_hp(v: float, m: float) -> void:
	var f := v / m
	hp_bar.value = f
	hp_text.text = ("+ %d / %d" if _regen else "%d / %d") % [ceili(v), int(m)]
	if not _regen:
		_hp_fill_color(0.0)


func _hp_fill_color(glow: float) -> void:
	var f := hp_bar.value
	var sf := hp_bar.get_theme_stylebox("fill") as StyleBoxFlat
	sf.bg_color = C_HP.lerp(C_HP_LOW, clampf(1.0 - f * 2.5, 0.0, 1.0)).lerp(Color(0.6, 1.0, 0.7), glow)


func _on_regen(on: bool) -> void:
	_regen = on
	var p := Game.player as Unit
	if p:
		_on_hp(p.hp, p.max_hp)


func _on_xp(level: int, into: int, needed: int) -> void:
	level_label.text = "Lv %d " % level
	xp_bar.value = float(into) / float(needed) if needed > 0 else 1.0


## Big "LEVEL UP" in the middle of the screen, with the moves it unlocked.
func _on_level_up(level: int, unlocks: Array) -> void:
	if end_layer != null:
		return   # the results screen lists it
	if _levelup_box and is_instance_valid(_levelup_box):
		_levelup_box.queue_free()
	_levelup_box = VBoxContainer.new()
	_levelup_box.set_anchors_preset(Control.PRESET_CENTER)
	_levelup_box.position = Vector2(-400, -190)
	_levelup_box.custom_minimum_size = Vector2(800, 0)
	_levelup_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pause_layer.get_parent().add_child(_levelup_box)
	var t := make_label("LEVEL UP!   Lv %d" % level, 58, C_GOLD, 12)
	t.label_settings.font = heading_font()
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_levelup_box.add_child(t)
	var sub := make_label("Health and attack up", 22, Color(1, 0.95, 0.85), 6)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_levelup_box.add_child(sub)
	for u in unlocks:
		var ul := make_label("NEW MOVE:  " + String(u), 26, Color(0.55, 1.0, 0.6), 7)
		ul.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_levelup_box.add_child(ul)
	_levelup_box.pivot_offset = Vector2(400, 40)
	_levelup_box.scale = Vector2(1.6, 1.6)
	_levelup_box.modulate.a = 0.0
	var box := _levelup_box
	var tw := box.create_tween()
	tw.tween_property(box, "modulate:a", 1.0, 0.12)
	tw.parallel().tween_property(box, "scale", Vector2.ONE, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_interval(2.2 + 0.8 * unlocks.size())
	tw.tween_property(box, "modulate:a", 0.0, 0.6)
	tw.tween_callback(box.queue_free)


func _on_fury(v: float, m: float) -> void:
	fury_bar.value = v / m
	_fury_full = v >= m
	if _fury_full:
		fury_label.text = "FURY READY!  Press [Q] / [Middle Mouse] / (B)"
	else:
		fury_label.text = "FURY"
		fury_label.modulate = Color.WHITE


func _on_morale(v: float) -> void:
	var t := morale_bar.create_tween()
	t.tween_property(morale_bar, "value", (v + 100.0) / 200.0, 0.6).set_trans(Tween.TRANS_CUBIC)
	var flash_col := Color(0.6, 0.85, 1.0) if v > _morale_shown else Color(1.0, 0.5, 0.4)
	_morale_shown = v
	morale_bar.modulate = flash_col * 1.6
	t.parallel().tween_property(morale_bar, "modulate", Color.WHITE, 0.6)
	if v >= 60.0:
		morale_label.text = "The uprising is unstoppable!  Rebels +%d %% damage" % int(v * 0.35)
	elif v >= 20.0:
		morale_label.text = "The uprising is gaining ground"
	elif v > -20.0:
		morale_label.text = "The battle hangs in the balance"
	elif v > -60.0:
		morale_label.text = "The Directorate is pushing back"
	else:
		morale_label.text = "The Directorate dominates!  Enemies +%d %% damage" % int(-v * 0.25)


func _on_ko(n: int) -> void:
	ko_label.text = str(n)
	ko_label.pivot_offset = ko_label.size * Vector2(1.0, 0.5)
	ko_label.scale = Vector2(1.15, 1.15)
	var t := ko_label.create_tween()
	t.tween_property(ko_label, "scale", Vector2.ONE, 0.15)


func _on_combo(n: int) -> void:
	if n <= 1:
		return  # a reset (0) lets the counter fade out on its own
	if Settings.hud_mode >= 2 or Game.cinematic:
		return
	combo_box.visible = true
	combo_box.modulate.a = 1.0
	_combo_t = 2.2
	combo_label.text = str(n)
	combo_label.pivot_offset = Vector2(0, combo_label.size.y * 0.5)
	combo_label.scale = Vector2(1.25, 1.25)
	var c := Color(1, 0.95, 0.85)
	if n >= 50:
		c = C_GOLD
	if n >= 100:
		c = Color(1.0, 0.4, 0.25)
	combo_label.label_settings.font_color = c
	var t := combo_label.create_tween()
	t.tween_property(combo_label, "scale", Vector2.ONE, 0.12)


func _on_message(text: String, color: Color) -> void:
	var l := make_label(text, 19, color, 5)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size = Vector2(760, 0)
	log_box.add_child(l)
	while log_box.get_child_count() > 6:
		var old := log_box.get_child(0)
		log_box.remove_child(old)
		old.queue_free()
	l.modulate.a = 0.0
	var t := l.create_tween()
	t.tween_property(l, "modulate:a", 1.0, 0.25)
	t.tween_interval(7.0)
	t.tween_property(l, "modulate:a", 0.0, 1.2)
	t.tween_callback(l.queue_free)


func _on_focus(u: Node) -> void:
	if u is Unit and not u.dead:
		focus_unit = u
		_focus_scan = 3.0


func _on_outpost(o: Outpost) -> void:
	var row: Array = _outpost_labels.get(o, [])
	if row.is_empty():
		return
	var l: Label = row[0]
	var bar: ProgressBar = row[1]
	l.text = o.title
	if o.team == Game.TEAM_REBEL:
		if o.contested or o.control < 99.5:
			l.text = "%s - %s" % [o.title, "UNDER ATTACK" if o.contested else "HOLDING"]
			l.label_settings.font_color = Color(1.0, 0.45, 0.35) if o.contested else Color(0.55, 0.8, 1.0)
			bar.visible = true
			bar.value = o.control / 100.0
			bar.modulate = Color(0.45, 0.7, 1.6)   # the uprising's hold, in blue
		else:
			l.text = "%s - %s" % [o.title, "NEW SENTRIES" if o.refilling else "LIBERATED"]
			l.label_settings.font_color = Color(0.55, 0.8, 1.0)
			bar.visible = false
	elif o.commander_spawned:
		l.text = "%s - COMMANDER!" % o.title
		l.label_settings.font_color = C_GOLD
		bar.visible = true
		bar.modulate = Color.WHITE
		bar.value = 0.0
	else:
		if o.refilling:
			l.text = "%s - reinforcing" % o.title
		l.label_settings.font_color = Color(1.0, 0.6, 0.5)
		bar.visible = true
		bar.modulate = Color.WHITE
		bar.value = float(o.strength) / float(o.strength_max)


func _process(delta: float) -> void:
	_pulse += delta
	if battle != null and "outposts" in battle and battle.outposts.size() != _outpost_labels.size():
		_sync_outposts()
	if Input.is_action_just_pressed("toggle_hud") and not get_tree().paused and not Game.cinematic \
			and Game.in_battle:
		cycle_hud_mode()
	if Game.in_battle:
		var t := int(Game.battle_time)
		timer_label.text = "%02d:%02d" % [t / 60, t % 60]
	hp_lag.value = move_toward(hp_lag.value, hp_bar.value, delta * 0.35) if hp_lag.value > hp_bar.value \
			else hp_bar.value
	if _regen:   # healing out of combat: the health bar breathes a lighter green
		_hp_fill_color(0.25 + 0.2 * sin(_pulse * 3.0))
	if _fury_full:
		fury_label.modulate = Color(1, 1, 1, 0.6 + 0.4 * sin(_pulse * 8.0))
		(fury_bar.get_theme_stylebox("fill") as StyleBoxFlat).bg_color = C_FURY.lerp(Color(1, 0.9, 0.4),
				0.5 + 0.5 * sin(_pulse * 8.0))
	else:
		(fury_bar.get_theme_stylebox("fill") as StyleBoxFlat).bg_color = C_FURY
	if combo_box.visible:
		_combo_t -= delta
		if _combo_t < 0.5:
			combo_box.modulate.a = maxf(0.0, _combo_t / 0.5)
			if _combo_t <= 0.0:
				combo_box.visible = false
	_update_focus(delta)
	reticle.queue_redraw()
	_event_scan -= delta
	if _event_scan <= 0.0 and battle and battle.has_method("hud_event_lines"):
		_event_scan = 0.2
		var lines: PackedStringArray = battle.hud_event_lines()
		event_label.visible = lines.size() > 0
		event_label.text = "\n".join(lines)
		if lines.size() > 0:
			event_label.modulate.a = 0.75 + 0.25 * sin(_pulse * 5.0)


func _draw_reticle() -> void:
	if _lock == null or not is_instance_valid(_lock) or _lock.dead or battle == null or battle.cam == null:
		return
	var cam: Camera3D = battle.cam.cam
	var wp := _lock.global_position + Vector3(0, 1.1 if _lock.radius < 1.0 else 1.6, 0)
	if cam.is_position_behind(wp):
		return
	var c := cam.unproject_position(wp)
	var sc := reticle.get_global_transform_with_canvas().affine_inverse()
	c = sc * c
	var r := 34.0 + sin(_pulse * 6.0) * 3.0
	if _lock.radius > 1.0:
		r *= 2.2
	var col := Color(1.0, 0.82, 0.3, 0.95)
	var rot := _pulse * 1.2
	for i in 4:
		var a := rot + i * PI * 0.5
		var d := Vector2(cos(a), sin(a))
		var n := Vector2(-d.y, d.x)
		var corner := c + (d + n).normalized() * r
		reticle.draw_line(corner, corner - d * 12.0, col, 3.0)
		reticle.draw_line(corner, corner - n * 12.0, col, 3.0)
	var dm := PackedVector2Array([c + Vector2(0, -6), c + Vector2(6, 0), c + Vector2(0, 6), c + Vector2(-6, 0)])
	reticle.draw_colored_polygon(dm, Color(1.0, 0.3, 0.15, 0.9))


func _update_focus(delta: float) -> void:
	_focus_scan -= delta
	if focus_unit != null and (not is_instance_valid(focus_unit) or focus_unit.dead):
		focus_unit = null
	if battle and battle.ended:
		focus_unit = null
		focus_box.visible = false
		return
	if _lock and is_instance_valid(_lock) and not _lock.dead:
		focus_unit = _lock
	if focus_unit == null and _focus_scan <= 0.0:
		_focus_scan = 0.3
		var p := Game.player as Unit
		if p and is_instance_valid(p):
			var best_d := 16.0
			for u in Game.units_near(p.global_position, 16.0, Game.TEAM_REGIME):
				if u.named and not u.dead:
					var d: float = u.global_position.distance_to(p.global_position)
					if d < best_d:
						best_d = d
						focus_unit = u
	if focus_unit:
		focus_box.visible = true
		focus_name.text = focus_unit.display_name if focus_unit.display_name != "" else "Officer"
		focus_bar.value = focus_unit.hp / focus_unit.max_hp
	else:
		focus_box.visible = false


# --- pause & end screens -------------------------------------------------------------------------------------

func _build_pause(root: Control) -> void:
	pause_layer = ColorRect.new()
	(pause_layer as ColorRect).color = Color(0, 0, 0, 0.6)
	pause_layer.set_anchors_preset(Control.PRESET_FULL_RECT)
	pause_layer.visible = false
	root.add_child(pause_layer)
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.position = Vector2(-260, -250)
	box.custom_minimum_size = Vector2(520, 0)
	box.add_theme_constant_override("separation", 12)
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	pause_layer.add_child(box)
	var t := make_label("PAUSED", 56, Color(1, 0.9, 0.8), 10)
	t.label_settings.font = heading_font()
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(t)
	var c := make_label(controls_text(), 16, Color(0.9, 0.85, 0.8), 4)
	c.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(c)
	for b in [make_button("Resume", _resume), make_button("Settings", _open_settings),
			make_button("Photo Mode", _photo_mode), make_button("Restart Stage", _restart),
			make_button("Quit to Main Menu", _to_menu)]:
		b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		box.add_child(b)


static func controls_text() -> String:
	return "\n".join([
		"Move: WASD / Left Stick      Camera: Mouse / Right Stick      Re-center camera: R",
		"Attack: Left Mouse / J / (X)      Charge Attack: Right Mouse / K / (Y)",
		"Charge after N attacks = a different finisher (C1 - C6)",
		"Fury (Musou) attack when the orange bar is full: Q / Middle Mouse / (B)",
		"Dodge: Space / Shift / (A)      Lock-on (officers first): Tab / F / (LB)      Pause: Esc / P / Start",
		"Guard (hold): Ctrl / U / Mouse side button / (LT) - blocks blows from the front; Attack right after = Counter",
		"A RED FLASH means the blow can't be guarded and breaks through armour: dodge it (a last-moment dodge slows time)",
		"Throw item: E / (RB)      Pick item: 1-4 / Mouse wheel / X, C / (D-pad left, right)",
		"Hide / show HUD: H / (Back)      Photo mode: V or Pause menu      Skip cut-scene: Enter / Space / Esc / Click / (A) / (Start)",
		"Touch: drag on the left to move, on the right to turn the camera; tap to skip a cut-scene",
	])


## Photo mode from the pause menu (or V in battle): the battle stays frozen behind a free camera.
func _photo_mode() -> void:
	if PhotoMode.active:
		return
	pause_layer.visible = false
	var pm := PhotoMode.open(battle)
	pm.closed.connect(func():
		pause_layer.visible = true
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		(pause_layer.get_child(0).get_child(4) as Button).grab_focus())


func _open_settings() -> void:
	var sp := SettingsPanel.new()
	pause_layer.get_parent().add_child(sp)
	sp.closed.connect(func(): (pause_layer.get_child(0).get_child(3) as Button).grab_focus())


func _unhandled_input(event: InputEvent) -> void:
	if end_layer != null:
		return
	for c in pause_layer.get_parent().get_children():
		if c is SettingsPanel:
			return
	if Game.cinematic or PhotoMode.active:
		return   # Esc / Start skip the cut-scene instead (or leave photo mode)
	if event.is_action_pressed("photo_mode") and not pause_layer.visible and Game.in_battle:
		_pause()
		_photo_mode()
		get_viewport().set_input_as_handled()
		return
	if event.is_action_pressed("pause"):
		if pause_layer.visible:
			_resume()
		else:
			_pause()
		get_viewport().set_input_as_handled()
	elif event is InputEventMouseButton and event.pressed and not pause_layer.visible \
			and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and pause_layer and not pause_layer.visible \
			and end_layer == null and Game.in_battle and not Game.cinematic:
		_pause()


func _pause() -> void:
	get_tree().paused = true
	pause_layer.visible = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	(pause_layer.get_child(0).get_child(2) as Button).grab_focus()


func _resume() -> void:
	get_tree().paused = false
	pause_layer.visible = false
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _restart() -> void:
	Campaign.flush()
	get_tree().paused = false
	Engine.time_scale = 1.0
	get_tree().reload_current_scene()


func _to_menu() -> void:
	Campaign.flush()
	get_tree().paused = false
	Engine.time_scale = 1.0
	Sfx.stop_music(0.5)
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")


const RANK_COLORS := {"S": Color(1.0, 0.82, 0.3), "A": Color(1.0, 0.45, 0.3), "B": Color(0.55, 0.8, 1.0),
	"C": Color(0.75, 0.72, 0.7)}
const RANK_TITLES := {"S": "Legend of the Revolution", "A": "Hero of the Uprising", "B": "Banner Bearer",
	"C": "Freedom Fighter"}


## The results screen: per-category grades, bonus objectives, the overall rank (S / A / B / C), the
## best record, and what to do next.
func show_end(victory: bool) -> void:
	if end_layer != null:
		return
	pause_layer.visible = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var res: Dictionary = battle.results(victory) if battle and battle.has_method("results") else {}
	var info := {"new_best": false, "unlocked": ""}
	var bonus_xp := {"rank": 0, "first_clear": 0, "total": 0}
	if victory and not res.is_empty():
		bonus_xp = Campaign.stage_bonus(String(res.get("rank", "C")))   # before the record is written
		info = Campaign.complete(res)
	var pl := Game.player as Player
	var ko_xp := 0
	if pl and is_instance_valid(pl):
		ko_xp = pl.xp_gained
		pl.gain_xp(int(bonus_xp.total))
	Campaign.flush()
	end_layer = ColorRect.new()
	(end_layer as ColorRect).color = Color(0.02, 0.02, 0.03, 0.0)
	end_layer.set_anchors_preset(Control.PRESET_FULL_RECT)
	pause_layer.get_parent().add_child(end_layer)
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.position = Vector2(-470, -410)
	box.custom_minimum_size = Vector2(940, 0)
	box.add_theme_constant_override("separation", 10)
	end_layer.add_child(box)
	var st: Dictionary = Campaign.stage()
	var head := make_label("%s  -  %s" % [st.chapter, st.title], 22, Color(0.95, 0.6, 0.5), 5)
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(head)
	var last := Campaign.current == Campaign.STAGES.size() - 1
	var title := make_label(("VICTORY" if last else "STAGE CLEAR") if victory else "DEFEAT", 84,
			Color(1.0, 0.82, 0.35) if victory else Color(0.9, 0.2, 0.15), 14)
	title.label_settings.font = heading_font()
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(title)
	var sub := make_label(battle.end_text(victory) if battle and battle.has_method("end_text") else "", 21,
			Color(0.95, 0.9, 0.85))
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(sub)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 34)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_child(row)
	# left: the graded categories, bonus objectives and extra lines
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 22)
	grid.add_theme_constant_override("v_separation", 4)
	row.add_child(grid)
	var delay := 0.6
	var reveal: Array = []
	for g in res.get("grades", []):
		grid.add_child(make_label(g[0], 22, Color(0.9, 0.85, 0.8), 5))
		grid.add_child(make_label(g[1], 22, Color.WHITE, 5))
		var gl := make_label(g[2] if victory else "-", 30, RANK_COLORS.get(g[2], Color.WHITE), 7)
		gl.label_settings.font = heading_font()
		grid.add_child(gl)
		reveal.append(gl)
	var mc := make_label("Max combo", 22, Color(0.9, 0.85, 0.8), 5)
	grid.add_child(mc)
	grid.add_child(make_label("%d" % Game.max_combo, 22, Color.WHITE, 5))
	grid.add_child(Control.new())
	for e in res.get("extra", []):
		grid.add_child(make_label(e[0], 20, Color(0.9, 0.85, 0.8), 5))
		grid.add_child(make_label(e[1], 20, Color.WHITE, 5))
		grid.add_child(Control.new())
	for b in res.get("bonus", []):
		grid.add_child(make_label("Bonus", 20, C_GOLD, 5))
		grid.add_child(make_label(b[0], 20, Color.WHITE if b[1] else Color(0.7, 0.66, 0.62), 5))
		var bl := make_label("DONE" if b[1] else "-", 20, Color(0.5, 1.0, 0.55) if b[1] else Color(0.6, 0.55, 0.5), 5)
		grid.add_child(bl)
	# right: the big rank letter
	var rbox := VBoxContainer.new()
	rbox.alignment = BoxContainer.ALIGNMENT_CENTER
	rbox.custom_minimum_size = Vector2(220, 0)
	row.add_child(rbox)
	var rank: String = res.get("rank", "")
	var rl := make_label("RANK", 24, Color(0.9, 0.85, 0.8), 5)
	rl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	rbox.add_child(rl)
	var big := make_label(rank if rank != "" else "-", 150, RANK_COLORS.get(rank, Color(0.6, 0.55, 0.5)), 16)
	big.label_settings.font = heading_font()
	big.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	big.pivot_offset = Vector2(110, 90)
	rbox.add_child(big)
	var rt := make_label(RANK_TITLES.get(rank, "Recruit" if Game.ko_count < 300 else "Martyr of the Uprising"), 20,
			RANK_COLORS.get(rank, Color(0.8, 0.75, 0.7)), 5)
	rt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	rbox.add_child(rt)
	if victory:
		var sc := make_label("Score  %d" % int(res.get("score", 0)), 20, Color(0.95, 0.9, 0.85), 5)
		sc.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		rbox.add_child(sc)
		var rec := Campaign.record(Campaign.stage_id(), Game.character)
		var best := make_label("NEW BEST!" if info.new_best else ("Best: %s  (%d)" % [rec.get("rank", "-"),
				int(rec.get("score", 0))] if not rec.is_empty() else ""), 18,
				C_GOLD if info.new_best else Color(0.8, 0.75, 0.7), 4)
		best.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		rbox.add_child(best)
	if pl and is_instance_valid(pl):
		_results_xp(box, pl, ko_xp, bonus_xp)
	if String(info.unlocked) != "":
		var ul := make_label("Unlocked:  %s" % info.unlocked, 22, Color(0.55, 1.0, 0.6), 5)
		ul.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		box.add_child(ul)

	var brow := HBoxContainer.new()
	brow.alignment = BoxContainer.ALIGNMENT_CENTER
	brow.add_theme_constant_override("separation", 14)
	box.add_child(brow)
	var first: Button
	if victory and Campaign.has_next():
		first = make_button("Next Stage", func(): Campaign.start_stage(Campaign.current + 1))
		brow.add_child(first)
	var retry := make_button("Retry Stage", _restart)
	brow.add_child(retry)
	brow.add_child(make_button("Stage Select", _to_stage_select))
	brow.add_child(make_button("Main Menu", _to_menu))
	for b in brow.get_children():
		(b as Button).custom_minimum_size = Vector2(210, 52)
	(first if first else retry).grab_focus()
	end_layer.modulate.a = 0.0
	var tw := end_layer.create_tween().set_parallel(true)
	tw.tween_property(end_layer, "modulate:a", 1.0, 1.0)
	tw.tween_property(end_layer, "color:a", 0.78, 1.0)
	# the grades drop in one after another, then the rank stamps down
	for gl in reveal:
		gl.modulate.a = 0.0
		var t2: Tween = gl.create_tween()
		t2.tween_interval(delay)
		t2.tween_property(gl, "modulate:a", 1.0, 0.15)
		t2.tween_callback(func(): Sfx.play("hit", null, -10.0, 1.3, 0.05))
		delay += 0.3
	big.modulate.a = 0.0
	big.scale = Vector2(2.2, 2.2)
	var t3 := big.create_tween()
	t3.tween_interval(delay + 0.3)
	t3.tween_callback(func(): Sfx.play("hit_heavy", null, -2.0, 0.8, 0.0))
	t3.tween_property(big, "modulate:a", 1.0, 0.08)
	t3.parallel().tween_property(big, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


## Experience on the results screen: what it came from, the level reached and the moves unlocked.
func _results_xp(box: VBoxContainer, pl: Player, ko_xp: int, bonus: Dictionary) -> void:
	var parts := ["KOs  +%d" % ko_xp]
	if int(bonus.rank) > 0:
		parts.append("Rank  +%d" % int(bonus.rank))
	if int(bonus.first_clear) > 0:
		parts.append("First clear  +%d" % int(bonus.first_clear))
	var lv := "Lv %d" % pl.level if pl.level == pl.start_level else "Lv %d  >  Lv %d" % [pl.start_level, pl.level]
	var head := make_label("EXPERIENCE  +%d      %s   %s" % [ko_xp + int(bonus.total), pl.display_name, lv], 22,
			C_GOLD, 5)
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(head)
	var src := make_label("   ".join(parts), 18, Color(0.9, 0.85, 0.8), 4)
	src.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(src)
	var prog := Progression.progress(Campaign.fighter_xp(pl.char_id))
	var bar := make_bar(C_GOLD.darkened(0.1), Color(0.05, 0.04, 0.04, 0.85), 8)
	bar.custom_minimum_size = Vector2(420, 8)
	bar.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	bar.value = float(prog.x) / float(prog.y) if prog.y > 0 else 1.0
	box.add_child(bar)
	for u in Progression.unlocks_between(pl.char_id, pl.start_level, pl.level):
		var ul := make_label("NEW MOVE:  %s" % u, 20, Color(0.55, 1.0, 0.6), 5)
		ul.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		box.add_child(ul)
	var nxt := Progression.next_unlock(pl.char_id, pl.level)
	if not nxt.is_empty():
		var nl := make_label("Next at Lv %d:  %s" % nxt, 17, Color(0.8, 0.75, 0.7), 4)
		nl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		box.add_child(nl)


func _to_stage_select() -> void:
	Campaign.open_select = true
	_to_menu()
