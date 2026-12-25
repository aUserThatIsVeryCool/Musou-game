class_name SettingsPanel
extends ColorRect
## Full-screen settings overlay, used by the main menu and the pause menu, printed in the interface's poster
## style (see UiKit): two sheets with two groups each, and under them a line that explains the row the player is on.
## Changes apply immediately; "Back" saves them and emits `closed`.

signal closed

var _first: Control
var _controls: ControlsPanel   # the remapping page while it is open
var _hint: Label
var _quality: OptionButton


func _ready() -> void:
	color = Color(UiKit.INK, 0.93)
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	process_mode = Node.PROCESS_MODE_ALWAYS
	var middle := CenterContainer.new()
	middle.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(middle)
	var box := VBoxContainer.new()
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_theme_constant_override("separation", 14)
	middle.add_child(box)
	var head := PaperPanel.create(PaperPanel.Look.RED, Vector4(30, 0, 44, 6), 17)
	head.slant = 18.0
	head.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	head.add_child(UiKit.label("SETTINGS", UiKit.HEADLINE, UiKit.CREAM, 0, UiKit.display_font()))
	box.add_child(head)
	var sheets := HBoxContainer.new()
	sheets.alignment = BoxContainer.ALIGNMENT_CENTER
	sheets.add_theme_constant_override("separation", 28)
	box.add_child(sheets)
	var left := _sheet(sheets, 19)
	var right := _sheet(sheets, 31)

	_group(left, "Sound")
	_first = _slider(left, "Music volume", "", Settings.music_volume * 100.0, 0, 100, 5, "%d %%",
		func(v: float):
			Settings.music_volume = v / 100.0
			Settings.apply())
	_slider(left, "Effects volume", "", Settings.sfx_volume * 100.0, 0, 100, 5, "%d %%",
		func(v: float):
			Settings.sfx_volume = v / 100.0
			Settings.apply()
			Sfx.play("hit", null, -6.0, 1.0, 0.1, 0.12))
	_slider(left, "Voice volume", "", Settings.voice_volume * 100.0, 0, 100, 5, "%d %%",
		func(v: float):
			Settings.voice_volume = v / 100.0
			Settings.apply()
			Sfx.event("hurt_male" if randf() < 0.5 else "hurt_fem"))

	_group(left, "Game")
	_choice(left, "Boss finishers", "How a boss falls. All: every boss and mini boss gets a short film (officers, riders, the armored car).  "
			+ "Bosses only: just the four commanders.  Off: they fall at your last blow.",
			Settings.FINISHER_NAMES, Settings.finishers, func(i: int):
		Settings.finishers = i
		Settings.apply())
	_choice(left, "Second fighter", "On their own: goes after shooters, holds camps, flanks and scouts, and comes when you are in trouble.  "
			+ "By your side: never far from you.", ["On their own", "By your side"], 0 if Settings.partner_free else 1, func(i: int):
		Settings.partner_free = i == 0
		Settings.apply())
	_choice(left, "Blood and gore", "Full: blood and severed limbs.  Blood: blood only.  Off: neither.",
			Settings.GORE_NAMES, Settings.gore, func(i: int):
		Settings.gore = i
		Settings.apply())
	_choice(left, "Weather", "Applies to the next battle.", Settings.WEATHER_NAMES, Settings.weather, func(i: int):
		Settings.weather = i
		Settings.apply())
	_choice(left, "HUD  (H / Back)", "Full: everything when it matters.  Minimal: your status, items and markers.  Hidden: nothing.",
			Settings.HUD_NAMES, Settings.hud_mode, func(i: int):
		Settings.hud_mode = i
		Settings.apply())
	_toggle(left, "Damage numbers", "Shows how much every blow takes.", Settings.damage_numbers, func(on: bool):
		Settings.damage_numbers = on
		Settings.apply())
	_choice(left, "Colour-blind mode", "The warning before unblockable blows turns amber (red-green) or pink (blue-yellow) and gets a \"!\" sign.",
			Settings.COLORBLIND_NAMES, Settings.colorblind, func(i: int):
		Settings.colorblind = i
		Settings.apply())

	_group(right, "Picture")
	_quality = _choice(right, "Graphics quality", "Auto: the game tries out what runs smoothly on this device.  Low: fastest, plain surfaces.  "
			+ "Medium: real surfaces, wet-street reflections, grass.  High: deeper ground, light that bounces off walls.  Applies fully to the next battle.",
			["Auto"] + Settings.QUALITY_NAMES, 0 if Settings.quality_auto else Settings.quality + 1, _pick_quality)
	_name_auto()
	_choice(right, "Smooth edges", "Fast costs least.  Sharp keeps edges crisp.  Smooth also stops thin wires, spears and rain from flickering.  "
			+ "Auto: Fast on Low, Smooth on Medium and High.", Settings.AA_NAMES, Settings.smooth_edges, func(i: int):
		Settings.smooth_edges = i
		Settings.apply())
	_choice(right, "Crowd detail", "How far around you soldiers are fully animated. Beyond that they move as a simpler crowd.",
			Settings.CROWD_NAMES, Settings.crowd_detail, func(i: int):
		Settings.crowd_detail = i
		Settings.apply())
	_choice(right, "Fog and smoke", "Light: the air around you stays clear.  Full: mist and gun smoke fill the streets.  Off: no mist, very thin smoke.",
			Settings.FOG_NAMES, Settings.fog, func(i: int):
		Settings.fog = i
		Settings.apply())
	_toggle(right, "Fullscreen", "", Settings.fullscreen, func(on: bool):
		Settings.fullscreen = on
		Settings.apply())

	_group(right, "Controls")
	_slider(right, "Mouse sensitivity", "", Settings.mouse_sensitivity * 100.0, 20, 300, 10, "%d %%",
		func(v: float):
			Settings.mouse_sensitivity = v / 100.0
			Settings.apply())
	_toggle(right, "Invert mouse Y", "Pushing the mouse forward looks down.", Settings.invert_y, func(on: bool):
		Settings.invert_y = on
		Settings.apply())
	_toggle(right, "Controller vibration", "", Settings.vibration, func(on: bool):
		Settings.vibration = on
		Settings.apply()
		if on:
			Game.rumble(0.4, 0.6, 0.25))
	_choice(right, "Touch controls", "Buttons on the screen. Auto: only on devices with a touch screen.", Settings.TOUCH_NAMES, Settings.touch_controls, func(i: int):
		Settings.touch_controls = i
		Settings.apply())

	_hint = UiKit.label("", UiKit.S + 3, UiKit.CREAM, 0)
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_hint.custom_minimum_size = Vector2(1240, 58)
	box.add_child(_hint)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 24)
	row.add_child(Hud.make_button("Controls", _open_controls))
	var back := Hud.make_button("Back", close)
	row.add_child(back)
	box.add_child(row)
	_first.grab_focus.call_deferred()


## "Auto" says what it has come to.
func _name_auto() -> void:
	_quality.set_item_text(0, "Auto (%s)" % Settings.QUALITY_NAMES[Settings.quality] if Settings.quality_auto else "Auto")


func _pick_quality(i: int) -> void:
	Settings.quality_auto = i == 0
	if i > 0:
		Settings.quality = i - 1
		Settings.apply()
	else:       # tried out at once, on what lies behind this page (and again when a stage is loaded for the first time)
		_quality.disabled = true
		_quality.set_item_text(0, "Trying ...")
		Settings.tested = {}
		await PictureTest.run("menu", PictureTest.best())
		if not is_instance_valid(_quality):
			return
		_quality.disabled = false
		_quality.grab_focus()
	_name_auto()


## One of the two sheets, as the grid its rows go into (name, control, value).
func _sheet(into: Control, seed_n: int) -> GridContainer:
	var sheet := PaperPanel.create(PaperPanel.Look.INK, Vector4(40, 16, 32, 22), seed_n)
	sheet.slant = 10.0
	into.add_child(sheet)
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 20)
	grid.add_theme_constant_override("v_separation", 7)
	sheet.add_child(grid)
	return grid


func _group(grid: GridContainer, text: String) -> void:
	var l := UiKit.label(text.to_upper(), UiKit.S + 3, UiKit.GOLD, 0, UiKit.display_font())
	l.custom_minimum_size = Vector2(0, 34)
	l.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	grid.add_child(l)
	grid.add_child(Control.new())
	grid.add_child(Control.new())


## The name of a row. The line under the sheets explains the row that has the focus or the mouse on it.
func _row_label(grid: GridContainer, text: String, about: String, c: Control) -> void:
	var l := UiKit.label(text, UiKit.M, UiKit.CREAM, 0, UiKit.bold_font())
	l.custom_minimum_size = Vector2(230, 0)
	l.mouse_filter = Control.MOUSE_FILTER_PASS
	grid.add_child(l)
	var tell := func(): _hint.text = about
	l.mouse_entered.connect(tell)
	c.mouse_entered.connect(tell)
	c.focus_entered.connect(tell)


func _slider(grid: GridContainer, text: String, about: String, value: float, lo: float, hi: float, step: float,
		fmt: String, cb: Callable) -> HSlider:
	var s := HSlider.new()
	_row_label(grid, text, about, s)
	s.min_value = lo
	s.max_value = hi
	s.step = step
	s.value = value
	s.custom_minimum_size = Vector2(250, 40)
	s.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var track := StyleBoxFlat.new()
	track.bg_color = Color(0.0, 0.0, 0.0, 0.5)
	track.border_color = UiKit.CREAM_DIM
	track.set_border_width_all(1)
	track.skew = Vector2(0.3, 0.0)
	track.content_margin_top = 4
	track.content_margin_bottom = 4
	var fill := StyleBoxFlat.new()
	fill.bg_color = UiKit.RED
	fill.skew = Vector2(0.3, 0.0)
	fill.content_margin_top = 4
	fill.content_margin_bottom = 4
	s.add_theme_stylebox_override("slider", track)
	s.add_theme_stylebox_override("grabber_area", fill)
	s.add_theme_stylebox_override("grabber_area_highlight", fill)
	grid.add_child(s)
	var vl := UiKit.label(fmt % value, UiKit.M, UiKit.GOLD, 0, UiKit.display_font())
	vl.custom_minimum_size = Vector2(70, 0)
	grid.add_child(vl)
	s.value_changed.connect(func(v: float):
		vl.text = fmt % v
		cb.call(v))
	s.focus_entered.connect(func(): Sfx.event("ui_move"))
	return s


func _toggle(grid: GridContainer, text: String, about: String, on: bool, cb: Callable) -> CheckButton:
	var c := CheckButton.new()
	_row_label(grid, text, about, c)
	c.custom_minimum_size = Vector2(250, 40)
	c.button_pressed = on
	c.text = "On" if on else "Off"
	_style(c)
	c.toggled.connect(func(v: bool):
		c.text = "On" if v else "Off"
		Sfx.event("ui_confirm")
		cb.call(v))
	c.focus_entered.connect(func(): Sfx.event("ui_move"))
	grid.add_child(c)
	grid.add_child(Control.new())
	return c


func _choice(grid: GridContainer, text: String, about: String, names: Array, idx: int, cb: Callable) -> OptionButton:
	var o := OptionButton.new()
	_row_label(grid, text, about, o)
	for n in names:
		o.add_item(n)
	o.selected = idx
	o.custom_minimum_size = Vector2(250, 40)
	_style(o)
	o.item_selected.connect(func(i: int):
		Sfx.event("ui_confirm")
		cb.call(i))
	o.focus_entered.connect(func(): Sfx.event("ui_move"))
	grid.add_child(o)
	grid.add_child(Control.new())
	return o


## Ink buttons with a red edge (red when focused), in the display font.
func _style(b: Button) -> void:
	b.add_theme_font_override("font", UiKit.display_font())
	b.add_theme_font_size_override("font_size", UiKit.M - 2)
	var n := StyleBoxFlat.new()
	n.bg_color = Color(0, 0, 0, 0.45)
	n.border_color = UiKit.RED
	n.border_width_left = 4
	n.skew = Vector2(0.2, 0.0)
	n.content_margin_left = 16
	n.content_margin_right = 12
	var hv := n.duplicate() as StyleBoxFlat
	hv.bg_color = UiKit.RED
	hv.border_color = UiKit.GOLD
	for st in ["normal", "pressed"]:
		b.add_theme_stylebox_override(st, n)
	for st in ["hover", "focus", "hover_pressed"]:
		b.add_theme_stylebox_override(st, hv)
	for c in ["font_color", "font_hover_color", "font_focus_color", "font_pressed_color", "font_hover_pressed_color"]:
		b.add_theme_color_override(c, UiKit.CREAM)


## The button remapping page (ControlsPanel) over this one; focus comes back here when it closes.
func _open_controls() -> void:
	_controls = ControlsPanel.open(self)
	_controls.closed.connect(func():
		_controls = null
		_first.grab_focus.call_deferred())


func close() -> void:
	Settings.save_settings()
	closed.emit()
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if is_instance_valid(_controls):
		return
	if event.is_action_pressed("ui_cancel") or event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		close()
