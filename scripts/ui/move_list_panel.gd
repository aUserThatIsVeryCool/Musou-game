class_name MoveListPanel
extends ColorRect
## The move list, from the pause menu, the fighter select and the training yard: every move of a fighter
## with the buttons to press (as they are bound now), its name, what it does and the level that unlocks it.
## Left / right (or the arrows at the top) switch fighters.

signal closed

var fighter := "mara"
var _list: VBoxContainer
var _title: Label
var _sub: Label
var _scroll: ScrollContainer
var _left: Button
var _first: Control


## Opens the list over everything (its own canvas layer, freed with it).
static func open(parent: Node, who: String) -> MoveListPanel:
	var layer := CanvasLayer.new()
	layer.layer = 90
	layer.process_mode = Node.PROCESS_MODE_ALWAYS
	parent.add_child(layer)
	var p := MoveListPanel.new()
	p.fighter = who if Player.CHARS.has(who) else "mara"
	layer.add_child(p)
	return p


func _ready() -> void:
	color = Color(UiKit.INK, 0.95)
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.position = Vector2(-520, -460)
	box.custom_minimum_size = Vector2(1040, 920)
	box.add_theme_constant_override("separation", 10)
	add_child(box)
	var top := HBoxContainer.new()
	top.alignment = BoxContainer.ALIGNMENT_CENTER
	top.add_theme_constant_override("separation", 18)
	box.add_child(top)
	_left = Hud.make_button("<", func(): _switch(-1))
	_left.custom_minimum_size = Vector2(64, 52)
	top.add_child(_left)
	var head := PaperPanel.create(PaperPanel.Look.RED, Vector4(30, 0, 44, 6), 31)
	head.slant = 18.0
	var hv := VBoxContainer.new()
	hv.add_theme_constant_override("separation", -6)
	head.add_child(hv)
	_title = UiKit.label("", UiKit.L + 6, UiKit.CREAM, 0, UiKit.display_font())
	hv.add_child(_title)
	_sub = UiKit.label("", UiKit.S, UiKit.CREAM, 0, UiKit.bold_font())
	hv.add_child(_sub)
	top.add_child(head)
	var right := Hud.make_button(">", func(): _switch(1))
	right.custom_minimum_size = Vector2(64, 52)
	top.add_child(right)

	var sheet := PaperPanel.create(PaperPanel.Look.PAPER, Vector4(30, 18, 30, 18), 37)
	sheet.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	box.add_child(sheet)
	_scroll = ScrollContainer.new()
	_scroll.custom_minimum_size = Vector2(980, 700)
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.follow_focus = true
	sheet.add_child(_scroll)
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 4)
	_list.custom_minimum_size = Vector2(960, 0)
	_scroll.add_child(_list)

	var hint := UiKit.label("Left / right: other fighters      Up / down: scroll      Buttons as set in Settings > Controls",
		UiKit.S, UiKit.CREAM_DIM, 3)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(hint)
	var back := Hud.make_button("Back", close)
	back.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	box.add_child(back)
	_first = back
	_fill()
	back.grab_focus.call_deferred()


func _switch(d: int) -> void:
	var ids: Array = Player.CHARS.keys()
	fighter = String(ids[(ids.find(fighter) + d + ids.size()) % ids.size()])
	Sfx.event("ui_move")
	_fill()


func _fill() -> void:
	for c in _list.get_children():
		c.queue_free()
	var level := Campaign.fighter_level(fighter)
	_title.text = Fighters.known_as(fighter).to_upper()
	_sub.text = "%s      Level %d" % [Fighters.title_of(fighter), level]
	_about(level)
	var group := ""
	for r in MoveList.rows(fighter):
		if r.group != group:
			group = r.group
			var gl := UiKit.label(group, UiKit.M, UiKit.RED, 0, UiKit.display_font())
			if _list.get_child_count() > 0:
				var gap := Control.new()
				gap.custom_minimum_size = Vector2(0, 6)
				_list.add_child(gap)
			_list.add_child(gl)
			var rule := ColorRect.new()
			rule.color = UiKit.INK
			rule.custom_minimum_size = Vector2(0, 2)
			_list.add_child(rule)
		_list.add_child(_row(r, level))
	_scroll.scroll_vertical = 0


## Who they are, and what their level gives them.
func _about(level: int) -> void:
	var prog := Progression.progress(Campaign.fighter_xp(fighter))
	for e in [[String(Fighters.card(fighter).text), UiKit.italic_font()],
			["Health +%d%%, attack +%d%%%s" % [roundi((Progression.hp_mult(level) - 1.0) * 100.0),
			roundi((Progression.atk_mult(level) - 1.0) * 100.0),
			"      %d / %d experience to level %d" % [prog.x, prog.y, level + 1] if prog.y > 0 else ""], UiKit.bold_font()]]:
		var l := UiKit.label(e[0], 20, Color(UiKit.INK, 0.85), 0, e[1])
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.custom_minimum_size = Vector2(940, 0)
		_list.add_child(l)


func _row(r: Dictionary, level: int) -> Control:
	var locked := int(r.level) > level
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	row.focus_mode = Control.FOCUS_ALL   # so a gamepad can scroll the list row by row
	var caps := InputCaps.new()
	caps.inputs = r.inputs
	caps.custom_minimum_size = Vector2(300, 34)
	caps.dim = locked
	row.add_child(caps)
	var tv := VBoxContainer.new()
	tv.add_theme_constant_override("separation", 0)
	tv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var n := UiKit.label(String(r.name), UiKit.M, UiKit.INK if not locked else Color(UiKit.INK, 0.4), 0,
		UiKit.display_font())
	tv.add_child(n)
	var d := UiKit.label(String(r.desc), UiKit.S, Color(UiKit.INK, 0.8 if not locked else 0.35), 0, UiKit.body_font())
	d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	d.custom_minimum_size = Vector2(500, 0)
	tv.add_child(d)
	row.add_child(tv)
	var tag := UiKit.label("LEVEL %d" % int(r.level) if locked else "", UiKit.S, UiKit.RED, 0, UiKit.display_font())
	tag.custom_minimum_size = Vector2(90, 0)
	tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	row.add_child(tag)
	return row


func close() -> void:
	closed.emit()
	if get_parent() is CanvasLayer:
		get_parent().queue_free()
	else:
		queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel") or event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		close()
	elif event.is_action_pressed("ui_left"):
		get_viewport().set_input_as_handled()
		_switch(-1)
	elif event.is_action_pressed("ui_right"):
		get_viewport().set_input_as_handled()
		_switch(1)
	elif event.is_action_pressed("ui_down") or event.is_action_pressed("ui_up"):
		get_viewport().set_input_as_handled()
		_scroll.scroll_vertical += 90 if event.is_action_pressed("ui_down") else -90


## The buttons of a move, as key caps for the device in use ("x5" and "..." are printed plainly).
class InputCaps extends Control:
	var inputs: Array = []
	var dim := false

	func _draw() -> void:
		var x := 0.0
		var col := Color(UiKit.CREAM, 0.45 if dim else 1.0)
		for i in inputs.size():
			var a := String(inputs[i])
			if a == "..." or a.begins_with("x"):
				UiKit.text(self, Vector2(x + 2, 24), a, UiKit.M, Color(UiKit.INK, 0.45 if dim else 0.9), 0,
					UiKit.display_font())
				x += UiKit.text_width(a, UiKit.M) + 10.0
				continue
			x += UiKit.key_cap(self, Vector2(x, 24), UiKit.key_for(a), UiKit.S, col) + 6.0
