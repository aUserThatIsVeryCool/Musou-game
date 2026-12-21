class_name PhotoGallery
extends ColorRect
## The photo album: every picture taken in photo mode (PhotoMode.DIR), newest first, as a grid of
## prints. Pick one to see it full size, step through them, delete one, or open the folder on disk.
## Opened from the main menu ("Photos") and from photo mode (G / "Photos"). Emits `closed` on Back.

signal closed

const COLS := 4
const THUMB := Vector2i(352, 198)

## Thumbnails already made, so the album opens at once the next time: {path: [modified time, texture]}.
static var _thumbs: Dictionary = {}

var _files: Array[String] = []    # newest first
var _buttons: Array[Button] = []
var _todo: Array[int] = []        # thumbnails still to load (one a frame, so opening never stalls)
var _grid: GridContainer
var _count: Label
var _empty: Label
var _back: Button
var _folder: Button
var _viewer: ColorRect
var _view_tex: TextureRect
var _view_info: Label
var _del: Button
var _view_i := -1
var _armed := false               # Delete pressed once: the second press deletes


## How many photos there are (for the menu button).
static func count() -> int:
	return _list().size()


## Whether this platform can show a folder in the file manager.
static func can_open_folder() -> bool:
	return not OS.has_feature("web") and not OS.has_feature("mobile")


## Opens the photo folder in the system's file manager.
static func open_folder() -> void:
	DirAccess.make_dir_recursive_absolute(PhotoMode.DIR)
	OS.shell_open(ProjectSettings.globalize_path(PhotoMode.DIR))


static func _list() -> Array[String]:
	var out: Array[String] = []
	var d := DirAccess.open(PhotoMode.DIR)
	if d == null:
		return out
	for f in d.get_files():
		if f.get_extension().to_lower() == "png":
			out.append(PhotoMode.DIR + "/" + f)
	out.sort_custom(func(a: String, b: String):
		var ta := FileAccess.get_modified_time(a)
		var tb := FileAccess.get_modified_time(b)
		return ta > tb if ta != tb else a > b)
	return out


func _ready() -> void:
	color = Color(UiKit.INK, 0.95)
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	box.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	box.offset_left = 80
	box.offset_right = -80
	box.offset_top = 40
	box.offset_bottom = -36
	box.add_theme_constant_override("separation", 14)
	add_child(box)
	var head := PaperPanel.create(PaperPanel.Look.RED, Vector4(30, 0, 44, 6), 23)
	head.slant = 18.0
	head.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	head.add_child(UiKit.label("PHOTOS", UiKit.HEADLINE, UiKit.CREAM, 0, UiKit.display_font()))
	box.add_child(head)
	_count = UiKit.label("", UiKit.S, UiKit.CREAM_DIM, 3, UiKit.bold_font())
	_count.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(_count)

	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.follow_focus = true
	box.add_child(scroll)
	var center := CenterContainer.new()
	center.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(center)
	_grid = GridContainer.new()
	_grid.columns = COLS
	_grid.add_theme_constant_override("h_separation", 18)
	_grid.add_theme_constant_override("v_separation", 18)
	center.add_child(_grid)
	_empty = UiKit.label("No photos yet.\n\nIn battle, press %s (or open the pause menu and choose Photo Mode),\n"
			% UiKit.key_for("photo_mode") + "frame your shot and press Enter / F12. Your photos then show up here.",
			UiKit.M, UiKit.CREAM, 3, UiKit.body_font())
	_empty.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_empty.visible = false
	box.add_child(_empty)

	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 24)
	box.add_child(row)
	if can_open_folder():
		_folder = Hud.make_button("Open Folder", open_folder)
		row.add_child(_folder)
	_back = Hud.make_button("Back", close)
	row.add_child(_back)
	_build_viewer()
	_fill()


func _fill() -> void:
	_files = _list()
	for b in _buttons:
		b.queue_free()
	_buttons.clear()
	_todo.clear()
	var where := ProjectSettings.globalize_path(PhotoMode.DIR) if can_open_folder() else ""
	if _files.is_empty():
		_count.text = "Saved in  %s" % where if where != "" else ""
	else:
		_count.text = ("%d %s" % [_files.size(), "photo" if _files.size() == 1 else "photos"]) \
				+ ("   -   saved in  %s" % where if where != "" else "")
	_empty.visible = _files.is_empty()
	for i in _files.size():
		var b := _thumb_button(i)
		_grid.add_child(b)
		_buttons.append(b)
		var c: Array = _thumbs.get(_files[i], [])
		if not c.is_empty() and c[0] == FileAccess.get_modified_time(_files[i]):
			b.icon = c[1]
		else:
			_todo.append(i)
	if not _buttons.is_empty():
		_buttons[0].grab_focus.call_deferred()
	else:
		_back.grab_focus.call_deferred()


func _thumb_button(i: int) -> Button:
	var b := Button.new()
	b.custom_minimum_size = Vector2(THUMB) + Vector2(16, 44)
	b.expand_icon = true
	b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.vertical_icon_alignment = VERTICAL_ALIGNMENT_TOP
	b.text = _date_of(_files[i])
	b.add_theme_font_override("font", UiKit.bold_font())
	b.add_theme_font_size_override("font_size", 15)
	var n := StyleBoxFlat.new()
	n.bg_color = UiKit.PAPER   # a print on photo paper: a white border round the picture
	n.set_content_margin_all(8)
	n.content_margin_bottom = 10
	n.shadow_color = Color(0, 0, 0, 0.45)
	n.shadow_size = 2
	n.shadow_offset = Vector2(5, 6)
	var hv := n.duplicate() as StyleBoxFlat
	hv.border_color = UiKit.GOLD
	hv.set_border_width_all(4)
	b.add_theme_stylebox_override("normal", n)
	b.add_theme_stylebox_override("hover", hv)
	b.add_theme_stylebox_override("focus", hv)
	b.add_theme_stylebox_override("pressed", hv)
	b.add_theme_color_override("font_color", UiKit.INK)
	b.add_theme_color_override("font_hover_color", UiKit.RED)
	b.add_theme_color_override("font_focus_color", UiKit.RED)
	b.pressed.connect(func(): _view(_buttons.find(b)))
	return b


## "21 Dec 2026, 18:04" from the time stamp in the file name (else the file's own time).
func _date_of(path: String) -> String:
	var unix := FileAccess.get_modified_time(path)
	var d := Time.get_datetime_dict_from_unix_time(unix + int(Time.get_time_zone_from_system().get("bias", 0)) * 60)
	const MONTHS := ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
	return "%d %s %d, %02d:%02d" % [d.day, MONTHS[clampi(d.month - 1, 0, 11)], d.year, d.hour, d.minute]


func _process(_delta: float) -> void:
	if _todo.is_empty():
		return
	var i: int = _todo.pop_front()
	if i >= _files.size() or i >= _buttons.size():
		return
	var img := Image.load_from_file(ProjectSettings.globalize_path(_files[i]))
	if img == null or img.is_empty():
		return
	# fit the picture into the print, whatever its shape
	var k := minf(float(THUMB.x) / img.get_width(), float(THUMB.y) / img.get_height())
	img.resize(maxi(1, roundi(img.get_width() * k)), maxi(1, roundi(img.get_height() * k)), Image.INTERPOLATE_BILINEAR)
	var tex := ImageTexture.create_from_image(img)
	_thumbs[_files[i]] = [FileAccess.get_modified_time(_files[i]), tex]
	_buttons[i].icon = tex


# --- the photo, full size -----------------------------------------------------------------------------

func _build_viewer() -> void:
	_viewer = ColorRect.new()
	_viewer.color = Color(0, 0, 0, 1.0)
	_viewer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_viewer.mouse_filter = Control.MOUSE_FILTER_STOP
	_viewer.visible = false
	add_child(_viewer)
	var v := VBoxContainer.new()
	v.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	v.offset_left = 40
	v.offset_right = -40
	v.offset_top = 30
	v.offset_bottom = -30
	v.add_theme_constant_override("separation", 14)
	_viewer.add_child(v)
	_view_tex = TextureRect.new()
	_view_tex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_view_tex.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_view_tex.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_view_tex.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(_view_tex)
	_view_info = UiKit.label("", UiKit.S, UiKit.CREAM_DIM, 3, UiKit.bold_font())
	_view_info.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(_view_info)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 18)
	v.add_child(row)
	for spec in [["<  Previous", func(): _step(-1)], ["Next  >", func(): _step(1)]]:
		var b := Hud.make_button(spec[0], spec[1])
		b.custom_minimum_size = Vector2(240, 52)
		row.add_child(b)
	_del = Hud.make_button("Delete", _delete)
	_del.custom_minimum_size = Vector2(260, 52)
	row.add_child(_del)
	var back := Hud.make_button("Back", _close_view)
	back.custom_minimum_size = Vector2(240, 52)
	back.name = "Back"
	row.add_child(back)


func _view(i: int) -> void:
	if i < 0 or i >= _files.size():
		return
	_view_i = i
	_disarm()
	var img := Image.load_from_file(ProjectSettings.globalize_path(_files[i]))
	_view_tex.texture = ImageTexture.create_from_image(img) if img and not img.is_empty() else null
	_view_info.text = "%d / %d   -   %s   -   %s" % [i + 1, _files.size(), _date_of(_files[i]), _files[i].get_file()]
	if not _viewer.visible:
		_viewer.visible = true
		(_viewer.find_child("Back", true, false) as Button).grab_focus()
	Sfx.event("ui_move")


func _step(d: int) -> void:
	if _files.is_empty():
		return
	_view(posmod(_view_i + d, _files.size()))


func _close_view() -> void:
	_viewer.visible = false
	_view_tex.texture = null
	_disarm()
	if _view_i >= 0 and _view_i < _buttons.size():
		_buttons[_view_i].grab_focus()
	else:
		_back.grab_focus()


func _delete() -> void:
	if _view_i < 0 or _view_i >= _files.size():
		return
	if not _armed:
		_armed = true
		_del.text = "Really delete?"
		return
	var path := _files[_view_i]
	DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	_thumbs.erase(path)
	var at := _view_i
	_fill()
	if _files.is_empty():
		_close_view()
		return
	_view(mini(at, _files.size() - 1))


func _disarm() -> void:
	_armed = false
	if _del:
		_del.text = "Delete"


func close() -> void:
	closed.emit()
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if _viewer.visible:
		if event.is_action_pressed("ui_left"):
			_step(-1)
		elif event.is_action_pressed("ui_right"):
			_step(1)
		elif event is InputEventKey and event.pressed and not event.echo \
				and (event as InputEventKey).physical_keycode == KEY_DELETE:
			_delete()
		elif event.is_action_pressed("ui_cancel") or event.is_action_pressed("pause"):
			_close_view()
		else:
			return
		get_viewport().set_input_as_handled()
		return
	if event.is_action_pressed("ui_cancel") or event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		close()
	elif event is InputEventKey and event.pressed and not event.echo \
			and (event as InputEventKey).physical_keycode == KEY_G:
		get_viewport().set_input_as_handled()
		close()
