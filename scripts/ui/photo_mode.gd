class_name PhotoMode
extends CanvasLayer
## Photo mode: the battle stays frozen while a free camera flies around the hero. Lens (field of view,
## roll, focus and blur), exposure, contrast, saturation, film looks, vignette, grain and letterbox
## bars; the hero can be hidden. Photos are saved as PNG to user://screenshots; the album (PhotoGallery,
## G or "Photos" here, "Photos" in the main menu) shows them all.
##
## Mouse: hold the right button (or drag on the picture) to look, wheel = zoom. WASD fly, Q / E down /
## up, Shift faster, Z / X roll, F12 / Enter take the photo, G the album, Tab hide the panel, Esc back.
## Gamepad: sticks fly and look, triggers down / up, bumpers roll, (A) photo, (Y) panel, (B) back.

signal closed

static var active := false

const MAX_DIST := 45.0          # how far the camera may fly from the hero
const LOOK := 0.0032
const FILTERS := ["None", "Noir", "War photo", "Cold dawn", "Poster", "Faded film"]
const DIR := "user://screenshots"

const SHADER := "
shader_type canvas_item;
uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform int mode = 0;
uniform float strength = 1.0;
uniform float vignette = 0.0;
uniform float grain = 0.0;
uniform float seed = 0.0;
float rnd(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + seed) * 43758.5453); }
void fragment() {
	vec3 c = texture(screen_tex, SCREEN_UV).rgb;
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	vec3 o = c;
	if (mode == 1) {            // noir: hard black and white
		o = vec3(smoothstep(0.04, 0.9, l));
	} else if (mode == 2) {     // war photo: warm sepia print
		o = vec3(l) * vec3(1.08, 0.9, 0.68) + vec3(0.035, 0.02, 0.0);
	} else if (mode == 3) {     // cold dawn: steel blue, washed out
		o = mix(c, vec3(l) * vec3(0.82, 0.93, 1.1), 0.6);
	} else if (mode == 4) {     // poster: black, cream and banner red only
		float k = smoothstep(0.28, 0.5, l);
		float red = smoothstep(0.06, 0.25, c.r - max(c.g, c.b));
		o = mix(vec3(0.07, 0.05, 0.05), vec3(0.93, 0.87, 0.74), k);
		o = mix(o, vec3(0.82, 0.11, 0.07), red);
	} else if (mode == 5) {     // faded film: lifted blacks, warm and soft
		o = mix(c, vec3(l), 0.35) * vec3(1.02, 0.97, 0.88) * 0.88 + vec3(0.07, 0.06, 0.05);
	}
	o = mix(c, o, strength);
	vec2 d = (SCREEN_UV - 0.5) * vec2(1.0, 0.8);
	o *= 1.0 - vignette * smoothstep(0.2, 0.75, length(d) * 1.35);
	o += (rnd(floor(FRAGCOORD.xy)) - 0.5) * grain;
	COLOR = vec4(o, 1.0);
}
"

var battle: Node
var cam: Camera3D
var _old_cam: Camera3D
var _attr: CameraAttributesPractical
var _env: Environment
var _env_saved := {}
var _hidden: Array = []         # [node, was_visible] of the HUD layers hidden while shooting
var _pos := Vector3.ZERO
var _yaw := 0.0
var _pitch := 0.0
var _roll := 0.0
var _fov := 62.0
var _focus := 7.0
var _blur := 0.0
var _looking := false
var _last_us := 0
var _overlay: ColorRect
var _overlay_mat: ShaderMaterial
var _flash: ColorRect
var _bars: Array[ColorRect] = []
var _panel: PanelContainer
var _status: Label
var _sliders := {}
var _hero_hidden := false
var _first: Control
var _root: Control
var _gallery: PhotoGallery        # the album, while it is open on top
var _print: PanelContainer        # the last photo, shown small for a moment after it is taken
var _print_tex: TextureRect
var _print_tween: Tween


static func open(b: Node) -> PhotoMode:
	var pm := PhotoMode.new()
	pm.battle = b
	b.get_tree().root.add_child(pm)
	return pm


func _ready() -> void:
	active = true
	layer = 50
	process_mode = Node.PROCESS_MODE_ALWAYS
	_old_cam = get_viewport().get_camera_3d()
	cam = Camera3D.new()
	cam.process_mode = Node.PROCESS_MODE_ALWAYS
	if _old_cam:
		_fov = _old_cam.fov
		cam.near = _old_cam.near
		cam.far = _old_cam.far
	battle.add_child(cam)
	if _old_cam:
		cam.global_transform = _old_cam.global_transform
	_pos = cam.global_position
	var e := cam.global_basis.get_euler()
	_pitch = e.x
	_yaw = e.y
	_roll = 0.0
	_attr = CameraAttributesPractical.new()
	cam.attributes = _attr
	cam.make_current()
	var we := get_tree().get_first_node_in_group("world_env") as WorldEnvironment
	_env = we.environment if we else null
	if _env:
		for k in ["adjustment_enabled", "adjustment_brightness", "adjustment_contrast", "adjustment_saturation"]:
			_env_saved[k] = _env.get(k)
		_env.adjustment_enabled = true
	if Game.player and is_instance_valid(Game.player):
		_focus = clampf(_pos.distance_to(Game.player.global_position + Vector3(0, 1.2, 0)), 0.5, 60.0)
	_hide_hud()
	Fx.hide_numbers()
	_set_marker(false)
	_build_ui()
	_apply()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_last_us = Time.get_ticks_usec()


func _hide_hud() -> void:
	for n in get_tree().root.find_children("*", "CanvasLayer", true, false):
		if n != self and (n as CanvasLayer).visible:
			_hidden.append(n)
			(n as CanvasLayer).visible = false


func close() -> void:
	active = false
	if _old_cam and is_instance_valid(_old_cam):
		_old_cam.make_current()
	cam.queue_free()
	if _env:
		for k in _env_saved:
			_env.set(k, _env_saved[k])
	for n in _hidden:
		if is_instance_valid(n):
			(n as CanvasLayer).visible = true
	_set_hero_hidden(false)
	_set_marker(true)
	closed.emit()
	queue_free()


func _exit_tree() -> void:
	active = false


# --- camera ---------------------------------------------------------------------------------------

func _process(_delta: float) -> void:
	# real time: the tree is paused and Engine.time_scale may still hold a slow-motion moment
	var now := Time.get_ticks_usec()
	var dt := clampf((now - _last_us) / 1e6, 0.0, 0.1)
	_last_us = now
	if is_instance_valid(_gallery):
		return   # browsing the album: the camera stays put
	var heading := Basis.from_euler(Vector3(_pitch, _yaw, 0.0))
	var mv := Vector3.ZERO
	var typing := get_viewport().gui_get_focus_owner() is LineEdit
	if not typing:
		if Input.is_physical_key_pressed(KEY_W): mv.z -= 1.0
		if Input.is_physical_key_pressed(KEY_S): mv.z += 1.0
		if Input.is_physical_key_pressed(KEY_A): mv.x -= 1.0
		if Input.is_physical_key_pressed(KEY_D): mv.x += 1.0
		if Input.is_physical_key_pressed(KEY_E): mv.y += 1.0
		if Input.is_physical_key_pressed(KEY_Q): mv.y -= 1.0
		if Input.is_physical_key_pressed(KEY_Z): _roll += dt * 0.8
		if Input.is_physical_key_pressed(KEY_X): _roll -= dt * 0.8
	# gamepad
	var ls := Vector2(Input.get_joy_axis(0, JOY_AXIS_LEFT_X), Input.get_joy_axis(0, JOY_AXIS_LEFT_Y))
	var rs := Vector2(Input.get_joy_axis(0, JOY_AXIS_RIGHT_X), Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y))
	if ls.length() > 0.15:
		mv.x += ls.x
		mv.z += ls.y
	mv.y += Input.get_joy_axis(0, JOY_AXIS_TRIGGER_RIGHT) - Input.get_joy_axis(0, JOY_AXIS_TRIGGER_LEFT)
	if rs.length() > 0.15:
		_yaw -= rs.x * dt * 2.0
		_pitch = clampf(_pitch - rs.y * dt * 1.6, -1.5, 1.5)
	if Input.is_joy_button_pressed(0, JOY_BUTTON_LEFT_SHOULDER): _roll += dt * 0.8
	if Input.is_joy_button_pressed(0, JOY_BUTTON_RIGHT_SHOULDER): _roll -= dt * 0.8
	_roll = clampf(_roll, -0.8, 0.8)
	var speed := 16.0 if Input.is_physical_key_pressed(KEY_SHIFT) or Input.is_joy_button_pressed(0, JOY_BUTTON_LEFT_STICK) else 5.0
	var flat := Vector3(mv.x, 0.0, mv.z)
	_pos += (heading * flat) * speed * dt + Vector3.UP * mv.y * speed * 0.7 * dt
	_clamp_pos()
	cam.global_transform = Transform3D(Basis.from_euler(Vector3(_pitch, _yaw, _roll)), _pos)
	cam.fov = _fov
	if _sliders.has("roll") and absf(_sliders.roll.value - rad_to_deg(_roll)) > 0.5:
		_sliders.roll.set_value_no_signal(rad_to_deg(_roll))
		_sliders.roll.get_meta("value_label").text = "%d°" % roundi(rad_to_deg(_roll))
	if _overlay_mat:
		_overlay_mat.set_shader_parameter("seed", float(now % 1000000) * 0.001)


func _clamp_pos() -> void:
	var hero := Game.player as Node3D
	if hero and is_instance_valid(hero):
		var c := hero.global_position + Vector3(0, 1.2, 0)
		var off := _pos - c
		if off.length() > MAX_DIST:
			_pos = c + off.normalized() * MAX_DIST
	_pos.y = clampf(_pos.y, 0.25, 60.0)


func _unhandled_input(event: InputEvent) -> void:
	if is_instance_valid(_gallery):
		return
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_RIGHT or mb.button_index == MOUSE_BUTTON_LEFT:
			_looking = mb.pressed
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			_set_slider("fov", _fov - 2.0)
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_set_slider("fov", _fov + 2.0)
		get_viewport().set_input_as_handled()
	elif event is InputEventMouseMotion and _looking:
		var mm := event as InputEventMouseMotion
		_yaw -= mm.relative.x * LOOK * (_fov / 62.0)
		_pitch = clampf(_pitch - mm.relative.y * LOOK * (_fov / 62.0), -1.5, 1.5)
		get_viewport().set_input_as_handled()
	elif event is InputEventScreenDrag:
		var sd := event as InputEventScreenDrag
		_yaw -= sd.relative.x * LOOK
		_pitch = clampf(_pitch - sd.relative.y * LOOK, -1.5, 1.5)
		get_viewport().set_input_as_handled()
	elif event is InputEventAction and event.is_action_pressed("pause"):       # (a phone's back button, see Loader)
		close()
		get_viewport().set_input_as_handled()
	elif event is InputEventKey and event.pressed and not event.echo:
		match (event as InputEventKey).physical_keycode:
			KEY_F12, KEY_ENTER, KEY_KP_ENTER:
				take_photo()
			KEY_TAB, KEY_H:
				_panel.visible = not _panel.visible
			KEY_G:
				open_gallery()
			KEY_ESCAPE, KEY_P:
				close()
			KEY_R:
				_roll = 0.0
		get_viewport().set_input_as_handled()
	elif event is InputEventJoypadButton and event.pressed:
		match (event as InputEventJoypadButton).button_index:
			JOY_BUTTON_A:
				if not _panel.visible:
					take_photo()
			JOY_BUTTON_Y:
				_panel.visible = not _panel.visible
				if _panel.visible and _first:
					_first.grab_focus()
			JOY_BUTTON_X:
				open_gallery()
			JOY_BUTTON_B, JOY_BUTTON_START:
				close()
		get_viewport().set_input_as_handled()   # (the pause menu under it would take the same button for itself)


# --- look -----------------------------------------------------------------------------------------

func _apply() -> void:
	cam.fov = _fov
	var on := _blur > 0.001
	_attr.dof_blur_far_enabled = on
	_attr.dof_blur_near_enabled = on and _focus > 1.2
	_attr.dof_blur_far_distance = _focus * 1.1 + 0.3
	_attr.dof_blur_far_transition = _focus * 0.6 + 1.5
	_attr.dof_blur_near_distance = _focus * 0.6
	_attr.dof_blur_near_transition = _focus * 0.35
	_attr.dof_blur_amount = _blur


func _env_set(key: String, v: float) -> void:
	if _env:
		_env.set(key, v)


## The ring under the hero's feet is a gameplay aid: not in the photos.
func _set_marker(on: bool) -> void:
	for h in Game.heroes():
		if h.marker:
			h.marker.visible = on


func _set_hero_hidden(on: bool) -> void:
	_hero_hidden = on
	for h in Game.heroes():
		h.visible = not on


# --- taking the photo -----------------------------------------------------------------------------

func take_photo() -> String:
	var panel_was := _panel.visible
	_panel.visible = false
	_status.visible = false
	if _print_tween:
		_print_tween.kill()
	_print.visible = false   # the last print must not end up in the next photo
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	DirAccess.make_dir_recursive_absolute(DIR)
	var stamp := Time.get_datetime_string_from_system().replace(":", "-").replace("T", "_")
	var path := "%s/red_banner_%s.png" % [DIR, stamp]
	var n := 2
	while FileAccess.file_exists(path):
		path = "%s/red_banner_%s_%d.png" % [DIR, stamp, n]
		n += 1
	var err := img.save_png(path)
	_panel.visible = panel_was
	_status.visible = true
	if err == OK:
		_status.text = "Saved as %s  -  G or \"Photos\" opens the album (also in the main menu)" % path.get_file()
		Sfx.play("ui_confirm", null, -2.0, 0.7, 0.0)
		_flash.color = Color(1, 1, 1, 0.85)
		var t := create_tween()
		t.tween_property(_flash, "color:a", 0.0, 0.35)
		_show_print(img)
	else:
		_status.text = "Could not save the photo (error %d)" % err
	return path if err == OK else ""


## The album on top of photo mode; the camera waits where it is.
func open_gallery() -> void:
	if is_instance_valid(_gallery):
		return
	_gallery = PhotoGallery.new()
	_root.add_child(_gallery)
	_looking = false
	_gallery.closed.connect(func():
		_gallery = null
		if _panel.visible and _first:
			_first.grab_focus.call_deferred())


## The photo just taken, as a small print in the corner for a few seconds: proof it was saved.
func _show_print(img: Image) -> void:
	var small := img.duplicate() as Image
	var k := 300.0 / maxf(1.0, small.get_width())
	small.resize(maxi(1, roundi(small.get_width() * k)), maxi(1, roundi(small.get_height() * k)),
			Image.INTERPOLATE_BILINEAR)
	_print_tex.texture = ImageTexture.create_from_image(small)
	if _print_tween:
		_print_tween.kill()
	_print.visible = true
	_print.modulate.a = 0.0
	_print.rotation = deg_to_rad(-3.0)
	_print_tween = create_tween()
	_print_tween.tween_property(_print, "modulate:a", 1.0, 0.2)
	_print_tween.tween_interval(3.0)
	_print_tween.tween_property(_print, "modulate:a", 0.0, 0.6)
	_print_tween.tween_callback(func(): _print.visible = false)


func _build_print(root: Control) -> void:
	_print = PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = UiKit.PAPER
	sb.set_content_margin_all(8)
	sb.content_margin_bottom = 6
	sb.shadow_color = Color(0, 0, 0, 0.5)
	sb.shadow_size = 3
	sb.shadow_offset = Vector2(6, 7)
	_print.add_theme_stylebox_override("panel", sb)
	_print.anchor_left = 1.0
	_print.anchor_right = 1.0
	_print.anchor_top = 1.0
	_print.anchor_bottom = 1.0
	_print.offset_left = -360
	_print.offset_top = -250
	_print.offset_right = -40
	_print.offset_bottom = -40
	_print.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_print.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_print.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_print.visible = false
	root.add_child(_print)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 4)
	_print.add_child(v)
	_print_tex = TextureRect.new()
	_print_tex.stretch_mode = TextureRect.STRETCH_KEEP
	v.add_child(_print_tex)
	var l := UiKit.label("SAVED  -  G: open the album", 15, UiKit.INK, 0, UiKit.bold_font())
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(l)


# --- UI -------------------------------------------------------------------------------------------

func _build_ui() -> void:
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	_root = root
	_overlay = ColorRect.new()
	_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overlay_mat = ShaderMaterial.new()
	var sh := Shader.new()
	sh.code = SHADER
	_overlay_mat.shader = sh
	_overlay.material = _overlay_mat
	root.add_child(_overlay)
	for top in [true, false]:
		var bar := ColorRect.new()
		bar.color = Color.BLACK
		bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
		bar.anchor_right = 1.0
		if top:
			bar.anchor_bottom = 0.0
		else:
			bar.anchor_top = 1.0
			bar.anchor_bottom = 1.0
		bar.visible = false
		root.add_child(bar)
		_bars.append(bar)
	_flash = ColorRect.new()
	_flash.set_anchors_preset(Control.PRESET_FULL_RECT)
	_flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_flash.color = Color(1, 1, 1, 0)
	root.add_child(_flash)

	_panel = PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.05, 0.04, 0.04, 0.82)
	sb.border_color = Color(0.55, 0.12, 0.1)
	sb.set_border_width_all(2)
	sb.set_content_margin_all(14)
	_panel.add_theme_stylebox_override("panel", sb)
	_panel.position = Vector2(24, 24)
	root.add_child(_panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 6)
	_panel.add_child(box)
	var t := Hud.make_label("PHOTO MODE", 34, Color(1, 0.9, 0.8), 6)
	t.label_settings.font = Hud.heading_font()
	box.add_child(t)
	box.add_child(Hud.make_label("Right mouse / drag: look   WASD: fly   Q / E: down / up   Shift: fast\n"
		+ "Wheel: zoom   Z / X: roll   R: level   F12 / Enter: photo   G: album   Tab: hide panel   Esc: back", 14,
		Color(0.85, 0.8, 0.75), 3))
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 10)
	box.add_child(grid)
	_slider(grid, "fov", "Field of view", _fov, 15.0, 100.0, 1.0, "%d°", func(v): _fov = v)
	_slider(grid, "roll", "Roll", 0.0, -45.0, 45.0, 1.0, "%d°", func(v): _roll = deg_to_rad(v))
	_slider(grid, "focus", "Focus distance", _focus, 0.5, 60.0, 0.1, "%.1f m", func(v):
		_focus = v
		_apply())
	_slider(grid, "blur", "Background blur", 0.0, 0.0, 0.3, 0.005, "%.2f", func(v):
		_blur = v
		_apply())
	_slider(grid, "exposure", "Exposure", 1.0, 0.3, 2.5, 0.05, "%.2f", func(v): _attr.exposure_multiplier = v)
	_slider(grid, "contrast", "Contrast", float(_env_saved.get("adjustment_contrast", 1.0)), 0.5, 1.8, 0.01,
		"%.2f", func(v): _env_set("adjustment_contrast", v))
	_slider(grid, "saturation", "Saturation", float(_env_saved.get("adjustment_saturation", 1.0)), 0.0, 2.0,
		0.01, "%.2f", func(v): _env_set("adjustment_saturation", v))
	_slider(grid, "brightness", "Brightness", float(_env_saved.get("adjustment_brightness", 1.0)), 0.5, 1.6,
		0.01, "%.2f", func(v): _env_set("adjustment_brightness", v))
	_row(grid, "Film look")
	var ob := OptionButton.new()
	for f in FILTERS:
		ob.add_item(f)
	ob.add_theme_font_size_override("font_size", 18)
	ob.item_selected.connect(func(i: int): _overlay_mat.set_shader_parameter("mode", i))
	grid.add_child(ob)
	grid.add_child(Control.new())
	_slider(grid, "strength", "Look strength", 1.0, 0.0, 1.0, 0.05, "%.2f",
		func(v): _overlay_mat.set_shader_parameter("strength", v))
	_slider(grid, "vignette", "Vignette", 0.0, 0.0, 1.0, 0.05, "%.2f",
		func(v): _overlay_mat.set_shader_parameter("vignette", v))
	_slider(grid, "grain", "Film grain", 0.0, 0.0, 0.25, 0.01, "%.2f",
		func(v): _overlay_mat.set_shader_parameter("grain", v))
	_slider(grid, "bars", "Letterbox", 0.0, 0.0, 0.2, 0.01, "%.2f", func(v):
		_bars[0].anchor_bottom = v
		_bars[1].anchor_top = 1.0 - v
		for b in _bars:
			b.offset_top = 0.0
			b.offset_bottom = 0.0
			b.visible = v > 0.001)
	_row(grid, "Hide the hero")
	var hide_cb := CheckButton.new()
	hide_cb.add_theme_font_size_override("font_size", 18)
	hide_cb.toggled.connect(func(on: bool): _set_hero_hidden(on))
	grid.add_child(hide_cb)
	grid.add_child(Control.new())
	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", 8)
	box.add_child(buttons)
	for spec in [["Take Photo", take_photo], ["Face the hero", _face_hero], ["Photos", open_gallery], ["Back", close]]:
		var b := Hud.make_button(spec[0], spec[1])
		b.custom_minimum_size = Vector2(150, 44)
		b.add_theme_font_size_override("font_size", 20)
		buttons.add_child(b)
	_status = Hud.make_label("Photos are saved to %s  -  see them all under \"Photos\" (G)"
		% ProjectSettings.globalize_path(DIR), 14, Color(0.85, 0.8, 0.75), 3)
	_status.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	_status.custom_minimum_size = Vector2(540, 0)
	box.add_child(_status)
	_build_print(root)
	if _first:
		_first.grab_focus.call_deferred()


## Puts the camera in front of the hero for a portrait, in focus.
func _face_hero() -> void:
	var hero := Game.player as Node3D
	if hero == null or not is_instance_valid(hero):
		return
	var fwd := Vector3(sin(hero.rotation.y), 0.0, cos(hero.rotation.y))
	var head := hero.global_position + Vector3(0, 1.45, 0)
	_pos = head + fwd * 3.2 + Vector3(0, 0.25, 0)
	var look := (head - _pos).normalized()
	_yaw = atan2(-look.x, -look.z)
	_pitch = asin(clampf(look.y, -1.0, 1.0))
	_roll = 0.0
	_set_slider("fov", 40.0)
	_set_slider("focus", _pos.distance_to(head))
	if _blur < 0.02:
		_set_slider("blur", 0.08)


func _set_slider(key: String, v: float) -> void:
	if _sliders.has(key):
		(_sliders[key] as HSlider).value = v   # runs the slider's callback too


func _row(grid: GridContainer, text: String) -> void:
	var l := Hud.make_label(text, 18, Color(0.95, 0.9, 0.85), 3)
	l.custom_minimum_size = Vector2(170, 0)
	grid.add_child(l)


func _slider(grid: GridContainer, key: String, text: String, value: float, lo: float, hi: float, step: float,
		fmt: String, cb: Callable) -> HSlider:
	_row(grid, text)
	var s := HSlider.new()
	s.min_value = lo
	s.max_value = hi
	s.step = step
	s.value = value
	s.custom_minimum_size = Vector2(260, 26)
	s.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var track := StyleBoxFlat.new()
	track.bg_color = Color(0.12, 0.1, 0.1, 0.9)
	track.border_color = Color(0.55, 0.12, 0.1)
	track.set_border_width_all(1)
	track.content_margin_top = 3
	track.content_margin_bottom = 3
	var fill := StyleBoxFlat.new()
	fill.bg_color = Color(0.75, 0.18, 0.12)
	fill.content_margin_top = 3
	fill.content_margin_bottom = 3
	s.add_theme_stylebox_override("slider", track)
	s.add_theme_stylebox_override("grabber_area", fill)
	s.add_theme_stylebox_override("grabber_area_highlight", fill)
	grid.add_child(s)
	var vl := Hud.make_label(fmt % (roundi(value) if fmt.contains("%d") else value), 16, Hud.C_GOLD, 3)
	vl.custom_minimum_size = Vector2(70, 0)
	grid.add_child(vl)
	s.set_meta("value_label", vl)
	s.value_changed.connect(func(v: float):
		vl.text = fmt % (roundi(v) if fmt.contains("%d") else v)
		cb.call(v))
	_sliders[key] = s
	if _first == null:
		_first = s
	return s
