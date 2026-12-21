class_name ControlsPanel
extends ColorRect
## Button remapping, opened from the settings. One row per action (see Bindings.ACTIONS) with its
## keyboard / mouse button and its gamepad button. Pick one, then press the new key or button; a button
## another action uses is swapped with this action's old one. Changes are saved at once.

signal closed

const WAIT_PAD := 6.0   # a gamepad capture gives up after this long (Esc cancels either)

var _buttons: Dictionary = {}     # "action/slot" -> Button
var _first: Control
var _note: Label
var _waiting := ""                # "action/slot" being captured, or ""
var _wait_t := 0.0


func _ready() -> void:
	color = Color(UiKit.INK, 1.0)   # opaque: the settings sheet must not show through
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.position = Vector2(-430, -440)
	box.custom_minimum_size = Vector2(860, 880)
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_theme_constant_override("separation", 12)
	add_child(box)
	var head := PaperPanel.create(PaperPanel.Look.RED, Vector4(30, 0, 44, 6), 23)
	head.slant = 18.0
	head.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	head.add_child(UiKit.label("CONTROLS", UiKit.HEADLINE, UiKit.CREAM, 0, UiKit.display_font()))
	box.add_child(head)

	var sheet := PaperPanel.create(PaperPanel.Look.INK, Vector4(34, 16, 34, 18), 29)
	sheet.slant = 8.0
	sheet.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	box.add_child(sheet)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(780, 600)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sheet.add_child(scroll)
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 20)
	grid.add_theme_constant_override("v_separation", 6)
	scroll.add_child(grid)

	grid.add_child(Control.new())
	grid.add_child(_head_label("KEYBOARD / MOUSE"))
	grid.add_child(_head_label("GAMEPAD"))
	var group := ""
	for a in Bindings.ACTIONS:
		if a[2] != group:
			group = a[2]
			var gl := UiKit.label(group.to_upper(), UiKit.S, UiKit.GOLD, 0, UiKit.display_font())
			grid.add_child(gl)
			grid.add_child(Control.new())
			grid.add_child(Control.new())
		var l := UiKit.label(a[1], UiKit.M, UiKit.CREAM, 0, UiKit.bold_font())
		l.custom_minimum_size = Vector2(270, 0)
		grid.add_child(l)
		for slot in ["kb", "pad"]:
			if slot == "pad" and a[0] in Bindings.KB_ONLY:
				grid.add_child(UiKit.label("LEFT STICK", UiKit.S, UiKit.CREAM_DIM, 0, UiKit.display_font()))
				continue
			var b := Button.new()
			b.custom_minimum_size = Vector2(230, 38)
			_style(b)
			var key := "%s/%s" % [a[0], slot]
			b.pressed.connect(_start_capture.bind(key))
			b.focus_entered.connect(func(): Sfx.event("ui_move"))
			grid.add_child(b)
			_buttons[key] = b
			if _first == null:
				_first = b

	_note = UiKit.label("Pick a button, then press the new key or button.  Esc cancels.", UiKit.S, UiKit.CREAM_DIM, 3)
	_note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_note.custom_minimum_size = Vector2(820, 0)
	box.add_child(_note)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 24)
	row.add_child(Hud.make_button("Reset to defaults", _reset))
	row.add_child(Hud.make_button("Back", close))
	box.add_child(row)
	_refresh()
	_first.grab_focus.call_deferred()


func _head_label(t: String) -> Label:
	var l := UiKit.label(t, UiKit.S, UiKit.CREAM_DIM, 0, UiKit.display_font())
	l.custom_minimum_size = Vector2(230, 0)
	return l


func _slot_text(action: String, slot: String) -> String:
	var names: PackedStringArray = []
	for e in Bindings.events(action, slot):
		names.append(Bindings.event_label(e))
	return " / ".join(names) if names.size() > 0 else "-"


func _refresh() -> void:
	for key in _buttons:
		var p := String(key).split("/")
		var b: Button = _buttons[key]
		b.text = _slot_text(p[0], p[1]) + ("  *" if Bindings.changed(p[0], p[1]) else "")


func _start_capture(key: String) -> void:
	_waiting = key
	_wait_t = 0.0
	var p := key.split("/")
	(_buttons[key] as Button).text = "PRESS A KEY..." if p[1] == "kb" else "PRESS A BUTTON..."
	_note.text = "%s: press the new %s.  Esc cancels." % [Bindings.label_of(p[0]),
		"key or mouse button" if p[1] == "kb" else "gamepad button or trigger"]
	Sfx.event("ui_open")


func _process(delta: float) -> void:
	if _waiting != "" and _waiting.ends_with("/pad"):
		_wait_t += delta
		if _wait_t > WAIT_PAD:
			_cancel()


func _cancel() -> void:
	_waiting = ""
	_note.text = "Pick a button, then press the new key or button.  Esc cancels."
	_refresh()


func _input(event: InputEvent) -> void:
	if _waiting == "":
		return
	var p := _waiting.split("/")
	var want_pad := p[1] == "pad"
	var got: InputEvent = null
	if event is InputEventKey and event.pressed and not event.echo:
		if (event as InputEventKey).physical_keycode == KEY_ESCAPE or (event as InputEventKey).keycode == KEY_ESCAPE:
			get_viewport().set_input_as_handled()
			_cancel()
			return
		if not want_pad:
			var k := InputEventKey.new()
			k.physical_keycode = (event as InputEventKey).physical_keycode
			got = k
	elif event is InputEventMouseButton and event.pressed and not want_pad:
		var m := InputEventMouseButton.new()
		m.button_index = (event as InputEventMouseButton).button_index
		got = m
	elif event is InputEventJoypadButton and event.pressed and want_pad:
		var j := InputEventJoypadButton.new()
		j.button_index = (event as InputEventJoypadButton).button_index
		got = j
	elif event is InputEventJoypadMotion and want_pad:
		var jm := event as InputEventJoypadMotion
		if jm.axis in [JOY_AXIS_TRIGGER_LEFT, JOY_AXIS_TRIGGER_RIGHT] and jm.axis_value > 0.6:
			var t := InputEventJoypadMotion.new()
			t.axis = jm.axis
			t.axis_value = 1.0
			got = t
	if got == null:
		if event is InputEventMouseMotion or event is InputEventJoypadMotion:
			return
		get_viewport().set_input_as_handled()
		return
	get_viewport().set_input_as_handled()
	var action := p[0]
	var swapped := Bindings.bind(action, got)
	_waiting = ""
	Sfx.event("ui_confirm")
	if swapped != "":
		_note.text = "%s is now on %s.  %s had it, so %s gets the old button." % [Bindings.label_of(action),
			Bindings.event_label(got), Bindings.label_of(swapped), Bindings.label_of(swapped)]
	else:
		_note.text = "%s is now on %s." % [Bindings.label_of(action), Bindings.event_label(got)]
	_refresh()
	var b: Button = _buttons.get("%s/%s" % [action, p[1]])
	if b:
		b.grab_focus.call_deferred()


func _reset() -> void:
	Bindings.reset_all()
	Sfx.event("ui_confirm")
	_note.text = "All buttons are back to the defaults."
	_refresh()


## Ink buttons with a red edge, as in the settings.
func _style(b: Button) -> void:
	b.add_theme_font_override("font", UiKit.display_font())
	b.add_theme_font_size_override("font_size", UiKit.S + 2)
	var n := StyleBoxFlat.new()
	n.bg_color = Color(0, 0, 0, 0.45)
	n.border_color = UiKit.RED
	n.border_width_left = 4
	n.skew = Vector2(0.2, 0.0)
	n.content_margin_left = 14
	n.content_margin_right = 10
	var hv := n.duplicate() as StyleBoxFlat
	hv.bg_color = UiKit.RED
	hv.border_color = UiKit.GOLD
	for st in ["normal", "pressed"]:
		b.add_theme_stylebox_override(st, n)
	for st in ["hover", "focus", "hover_pressed"]:
		b.add_theme_stylebox_override(st, hv)
	for c in ["font_color", "font_hover_color", "font_focus_color", "font_pressed_color", "font_hover_pressed_color"]:
		b.add_theme_color_override(c, UiKit.CREAM)


## Opens the page over everything (its own canvas layer, freed with it).
static func open(parent: Node) -> ControlsPanel:
	var layer := CanvasLayer.new()
	layer.layer = 95
	layer.process_mode = Node.PROCESS_MODE_ALWAYS
	parent.add_child(layer)
	var p := ControlsPanel.new()
	layer.add_child(p)
	return p


func close() -> void:
	Settings.save_settings()
	closed.emit()
	if get_parent() is CanvasLayer:
		get_parent().queue_free()
	else:
		queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if _waiting != "":
		return
	if event.is_action_pressed("ui_cancel") or event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		close()
