class_name SettingsPanel
extends ColorRect
## Full-screen settings overlay, used by the main menu and the pause menu, printed in the interface's poster
## style (see UiKit). Changes apply immediately; "Back" saves them and emits `closed`.

signal closed

var _first: Control
var _controls: ControlsPanel   # the remapping page while it is open
var _value_labels: Dictionary = {}


func _ready() -> void:
	color = Color(UiKit.INK, 0.93)
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	process_mode = Node.PROCESS_MODE_ALWAYS
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.position = Vector2(-380, -420)
	box.custom_minimum_size = Vector2(760, 840)
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_theme_constant_override("separation", 16)
	add_child(box)
	var head := PaperPanel.create(PaperPanel.Look.RED, Vector4(30, 0, 44, 6), 17)
	head.slant = 18.0
	head.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	head.add_child(UiKit.label("SETTINGS", UiKit.HEADLINE, UiKit.CREAM, 0, UiKit.display_font()))
	box.add_child(head)

	var sheet := PaperPanel.create(PaperPanel.Look.INK, Vector4(40, 22, 40, 24), 19)
	sheet.slant = 10.0
	sheet.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	box.add_child(sheet)
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 24)
	grid.add_theme_constant_override("v_separation", 7)
	sheet.add_child(grid)

	_first = _slider(grid, "Music volume", Settings.music_volume * 100.0, 0, 100, 5, "%d %%",
		func(v: float):
			Settings.music_volume = v / 100.0
			Settings.apply())
	_slider(grid, "Effects volume", Settings.sfx_volume * 100.0, 0, 100, 5, "%d %%",
		func(v: float):
			Settings.sfx_volume = v / 100.0
			Settings.apply()
			Sfx.play("hit", null, -6.0, 1.0, 0.1, 0.12))
	_slider(grid, "Voice volume", Settings.voice_volume * 100.0, 0, 100, 5, "%d %%",
		func(v: float):
			Settings.voice_volume = v / 100.0
			Settings.apply()
			Sfx.event("hurt_male" if randf() < 0.5 else "hurt_fem"))
	_slider(grid, "Mouse sensitivity", Settings.mouse_sensitivity * 100.0, 20, 300, 10, "%d %%",
		func(v: float):
			Settings.mouse_sensitivity = v / 100.0
			Settings.apply())
	_toggle(grid, "Invert mouse Y", Settings.invert_y, func(on: bool):
		Settings.invert_y = on
		Settings.apply())
	_choice(grid, "Graphics quality", Settings.QUALITY_NAMES, Settings.quality, func(i: int):
		Settings.quality = i
		Settings.apply())
	_choice(grid, "Smooth edges", Settings.AA_NAMES, Settings.smooth_edges, func(i: int):
		Settings.smooth_edges = i
		Settings.apply())
	_choice(grid, "Crowd detail", Settings.CROWD_NAMES, Settings.crowd_detail, func(i: int):
		Settings.crowd_detail = i
		Settings.apply())
	_choice(grid, "Fog and smoke", Settings.FOG_NAMES, Settings.fog, func(i: int):
		Settings.fog = i
		Settings.apply())
	_toggle(grid, "Fullscreen", Settings.fullscreen, func(on: bool):
		Settings.fullscreen = on
		Settings.apply())
	_choice(grid, "Weather", Settings.WEATHER_NAMES, Settings.weather, func(i: int):
		Settings.weather = i
		Settings.apply())
	_choice(grid, "HUD  (H / Back)", Settings.HUD_NAMES, Settings.hud_mode, func(i: int):
		Settings.hud_mode = i
		Settings.apply())
	_choice(grid, "Blood and gore", Settings.GORE_NAMES, Settings.gore, func(i: int):
		Settings.gore = i
		Settings.apply())
	_choice(grid, "Boss finishers", Settings.FINISHER_NAMES, Settings.finishers, func(i: int):
		Settings.finishers = i
		Settings.apply())
	_choice(grid, "Colour-blind mode", Settings.COLORBLIND_NAMES, Settings.colorblind, func(i: int):
		Settings.colorblind = i
		Settings.apply())
	_toggle(grid, "Damage numbers", Settings.damage_numbers, func(on: bool):
		Settings.damage_numbers = on
		Settings.apply())
	_toggle(grid, "Controller vibration", Settings.vibration, func(on: bool):
		Settings.vibration = on
		Settings.apply()
		if on:
			Game.rumble(0.4, 0.6, 0.25))
	_choice(grid, "Touch controls", Settings.TOUCH_NAMES, Settings.touch_controls, func(i: int):
		Settings.touch_controls = i
		Settings.apply())

	var hint := UiKit.label("Low: 75 % render scale, flat ground, no glow / SSAO / surface grain  -  Medium: ground relief, wet-street reflections, smooth edges (TAA)  -  High: deep ground relief, volumetric fog, light bouncing off walls (SSIL).\nSmooth edges: Fast (FXAA) is cheapest, Sharp (SMAA) keeps edges crisp, Smooth adds TAA so thin spears, wires and rain stop flickering.\nFog and smoke: Light keeps the air around you clear, Full fills the streets with mist and gun smoke.  Weather and quality apply fully to the next battle.\nCrowd detail: how far around you soldiers are fully animated (beyond that they march as a batched crowd).\nHUD: Full shows everything when it matters, Minimal keeps your status, items and markers, Hidden shows nothing.\nColour-blind mode: the warning before unblockable blows turns amber (red-green) or pink (blue-yellow) and adds a \"!\" sign.",
			UiKit.S, UiKit.CREAM_DIM, 3)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(hint)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 24)
	row.add_child(Hud.make_button("Controls", _open_controls))
	var back := Hud.make_button("Back", close)
	row.add_child(back)
	box.add_child(row)
	_first.grab_focus.call_deferred()


func _row_label(grid: GridContainer, text: String) -> void:
	var l := UiKit.label(text, UiKit.M, UiKit.CREAM, 0, UiKit.bold_font())
	l.custom_minimum_size = Vector2(250, 0)
	grid.add_child(l)


func _slider(grid: GridContainer, text: String, value: float, lo: float, hi: float, step: float, fmt: String,
		cb: Callable) -> HSlider:
	_row_label(grid, text)
	var s := HSlider.new()
	s.min_value = lo
	s.max_value = hi
	s.step = step
	s.value = value
	s.custom_minimum_size = Vector2(320, 32)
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
	vl.custom_minimum_size = Vector2(80, 0)
	grid.add_child(vl)
	s.value_changed.connect(func(v: float):
		vl.text = fmt % v
		cb.call(v))
	s.focus_entered.connect(func(): Sfx.event("ui_move"))
	return s


func _toggle(grid: GridContainer, text: String, on: bool, cb: Callable) -> CheckButton:
	_row_label(grid, text)
	var c := CheckButton.new()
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


func _choice(grid: GridContainer, text: String, names: Array, idx: int, cb: Callable) -> OptionButton:
	_row_label(grid, text)
	var o := OptionButton.new()
	for n in names:
		o.add_item(n)
	o.selected = idx
	o.custom_minimum_size = Vector2(200, 40)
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
