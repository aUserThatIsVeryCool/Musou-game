class_name TouchControls
extends Control
## On-screen controls for phones and tablets (Settings.touch_controls).
## Left side: a floating stick (touch anywhere there and drag). Right side: drag to turn the
## camera, plus buttons for Attack, Charge, Dodge, Fury and Lock-on; Pause and the Map sit at the top. With two fighters
## (Duo) the other one's face is a button, too: it swaps them (and lies in shadow, with a clock, until it works again).
## Every button simply presses the matching input action, so the game code needs no changes.
## During cut-scenes the controls hide and a tap skips.

const STICK_R := 120.0
const KNOB_R := 54.0
const CAM_SPEED := 0.0062      # radians per pixel of drag
const C_FILL := Color(0.075, 0.065, 0.065, 0.45)
const C_EDGE := Color(0.95, 0.91, 0.82, 0.55)
const C_PRESS := Color(0.80, 0.11, 0.09, 0.65)
const C_FURY := Color(1.0, 0.55, 0.2)

var hud: Node
var buttons: Array = []         # {id, action, label, pos, r, finger}
var _stick_finger := -1
var _stick_base := Vector2.ZERO
var _stick_rest := Vector2.ZERO
var _stick_vec := Vector2.ZERO
var _cam_finger := -1
var _font: Font
var _pulse := 0.0
var _alpha := 0.0
var _skip_alpha := 0.0
var _skip: Label
var _pad: Control               # holds everything below: it fades in and out as one
var _ring: Control
var _knob: Control
var _last_blow := false
var _face: Texture2D            # of the other fighter ...
var _face_of := ""              # ... and who it is


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	process_mode = Node.PROCESS_MODE_ALWAYS
	_font = Hud.heading_font()
	buttons = [
		{"id": "attack", "action": "attack", "label": "ATTACK", "off": Vector2(-200, -205), "r": 92.0},
		{"id": "charge", "action": "charge", "label": "CHARGE", "off": Vector2(-385, -140), "r": 66.0},
		{"id": "dodge", "action": "dodge", "label": "DODGE", "off": Vector2(-150, -400), "r": 62.0},
		{"id": "guard", "action": "guard", "label": "GUARD", "off": Vector2(-55, -300), "r": 50.0},
		{"id": "musou", "action": "musou", "label": "FURY", "off": Vector2(-350, -330), "r": 62.0},
		{"id": "swap", "action": "swap", "label": "SWAP", "off": Vector2(-300, -478), "r": 50.0},
		{"id": "lock", "action": "lock_on", "label": "LOCK", "off": Vector2(-530, -66), "r": 48.0},
		{"id": "sub", "action": "subweapon", "label": "ITEM", "off": Vector2(-545, -235), "r": 52.0},
		{"id": "subnext", "action": "sub_next", "label": ">", "off": Vector2(-520, -365), "r": 36.0},
		{"id": "pause", "action": "", "label": "II", "off": Vector2(-330, 70), "r": 40.0, "top": true},
		{"id": "map", "action": "map", "label": "MAP", "off": Vector2(-430, 70), "r": 34.0, "top": true},
	]
	_pad = _layer(self)
	_ring = _layer(_pad, _draw_ring)
	_knob = _layer(_pad, _draw_knob)
	for b in buttons:
		b.finger = -1
		b.layer = _layer(_pad)
		(b.layer as Control).draw.connect(_draw_button.bind(b))
	_skip = Hud.make_label("TAP TO SKIP  >>", 24, Color.WHITE, 5)
	_skip.label_settings.font = _font
	_skip.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_skip.position = Vector2(-300, 96)
	_skip.modulate.a = 0.0
	add_child(_skip)
	get_viewport().size_changed.connect(_layout)
	_layout()


func _layer(parent: Control, fn := Callable()) -> Control:
	var c := Control.new()
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if fn.is_valid():
		c.draw.connect(fn.bind(c))
	parent.add_child(c)
	return c


func _layout() -> void:
	var s := get_viewport_rect().size
	for b in buttons:
		var o: Vector2 = b.off
		b.pos = Vector2(s.x + o.x, o.y if b.get("top", false) else s.y + o.y)
	_stick_rest = Vector2(230, s.y - 230)
	if _stick_finger < 0:
		_stick_base = _stick_rest


func _active() -> bool:
	return is_visible_in_tree() and not get_tree().paused and not Game.cinematic and Game.in_battle \
			and is_instance_valid(Game.player) and not Game.player.dead


func _process(delta: float) -> void:
	_pulse += delta
	var show := not get_tree().paused and not Game.cinematic and Game.in_battle
	_alpha = move_toward(_alpha, 1.0 if show else 0.0, delta * 6.0)
	_skip_alpha = move_toward(_skip_alpha, 1.0 if Game.cinematic and not get_tree().paused else 0.0, delta * 3.0)
	_skip.modulate.a = _skip_alpha * 0.8
	if not _active():
		release_all()
	_refresh()


func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var t := event as InputEventScreenTouch
		if t.pressed:
			_touch_down(t.index, t.position)
		else:
			_touch_up(t.index)
	elif event is InputEventScreenDrag:
		var d := event as InputEventScreenDrag
		if d.index == _stick_finger:
			_move_stick(d.position)
		elif d.index == _cam_finger and _active():
			var cam = Game.player.get("cam")
			if cam:
				cam.yaw -= d.relative.x * CAM_SPEED * Game.mouse_sensitivity
				cam.set("_pitch_idle", 0.0)
				cam.pitch = clampf(cam.pitch - d.relative.y * CAM_SPEED * 0.8 * Game.mouse_sensitivity
						* (-1.0 if Game.invert_y else 1.0), -1.15, 0.3)


func _touch_down(index: int, pos: Vector2) -> void:
	if Game.cinematic and not get_tree().paused:
		_tap("skip")   # a tap skips the cut-scene
		return
	if not _active():
		return
	for b in buttons:
		if b.id == "swap" and Game.pal() == null:
			continue
		if pos.distance_to(b.pos) <= float(b.r) * 1.12:
			b.finger = index
			if b.id == "pause":
				if hud and hud.has_method("_pause"):
					hud._pause()
				release_all()
			else:
				Input.action_press(b.action)
			get_viewport().set_input_as_handled()
			return
	var s := get_viewport_rect().size
	if pos.x < s.x * 0.42 and _stick_finger < 0:
		_stick_finger = index
		_stick_base = Vector2(clampf(pos.x, STICK_R + 20.0, s.x * 0.42),
				clampf(pos.y, STICK_R + 20.0, s.y - STICK_R - 20.0))
		_move_stick(pos)
	elif _cam_finger < 0:
		_cam_finger = index
	get_viewport().set_input_as_handled()


func _touch_up(index: int) -> void:
	for b in buttons:
		if b.finger == index:
			b.finger = -1
			if b.action != "":
				Input.action_release(b.action)
	if index == _stick_finger:
		_stick_finger = -1
		_stick_base = _stick_rest
		_set_stick(Vector2.ZERO)
	if index == _cam_finger:
		_cam_finger = -1


func _move_stick(pos: Vector2) -> void:
	var v := (pos - _stick_base) / STICK_R
	if v.length() > 1.0:
		v = v.normalized()
	_set_stick(v)


## Presses the movement actions with analog strength, just like a gamepad stick.
func _set_stick(v: Vector2) -> void:
	_stick_vec = v
	for pair in [["move_left", -v.x], ["move_right", v.x], ["move_forward", -v.y], ["move_back", v.y]]:
		if pair[1] > 0.02:
			Input.action_press(pair[0], pair[1])
		else:
			Input.action_release(pair[0])


func _tap(action: String) -> void:
	Input.action_press(action)
	await get_tree().process_frame
	await get_tree().process_frame
	Input.action_release(action)


func release_all() -> void:
	for b in buttons:
		if b.finger >= 0 and b.action != "":
			Input.action_release(b.action)
		b.finger = -1
	if _stick_finger >= 0 or _stick_vec != Vector2.ZERO:
		_stick_finger = -1
		_stick_base = _stick_rest
		_set_stick(Vector2.ZERO)
	_cam_finger = -1


func _exit_tree() -> void:
	release_all()


# --- drawing -------------------------------------------------------------------------------------------------------

## Every button is a layer of its own, and so is the stick: on a phone all of them together are a good deal of work, and most of the time
## nothing about them has changed. `now` is what a layer shows; it is drawn again only when that is something else.
func _show(c: Control, now: Array) -> void:
	if c.get_meta("now", []) != now:
		c.set_meta("now", now)
		c.queue_redraw()


func _refresh() -> void:
	_pad.modulate.a = _alpha
	_pad.visible = _alpha > 0.01
	if not _pad.visible:
		return
	var held := _stick_finger >= 0
	_show(_ring, [_stick_base, held])
	_knob.position = _stick_base + _stick_vec * STICK_R
	_show(_knob, [held])
	var pl = Game.player
	var there := is_instance_valid(pl)
	var fury := clampf(float(pl.fury) / Player.FURY_MAX, 0.0, 1.0) if there and pl.get("fury") != null else 0.0
	var fin := Finisher.current()
	_last_blow = fin != null and fin.at_hand()   # the attack button gives the last blow (Finisher)
	var beat := floorf(_pulse * 30.0)               # what pulses is drawn 30 times a second
	for b in buttons:
		var c: Control = b.layer
		var down: bool = b.finger >= 0
		match String(b.id):
			"swap":
				var pal := Game.pal()
				c.visible = pal != null
				if pal != null:
					var wait := Duo.current.wait() if Duo.current and not pal.fallen else 0.0
					_show(c, [b.pos, down, pal.char_id, pal.fallen, roundi(100.0 * pal.hp / maxf(pal.max_hp, 1.0)), ceili(wait), roundi(wait * 6.0),
						roundi(100.0 * Duo.current.recovered()) if Duo.current and pal.fallen else 0, Duo.current.refused if Duo.current else 0.0])
			"musou":
				_show(c, [b.pos, down, roundi(fury * 90.0), beat if fury >= 1.0 else 0.0])
			"attack":
				_show(c, [b.pos, down, _last_blow, beat if _last_blow else 0.0])
			"lock":
				_show(c, [b.pos, down, there and pl.get("lock_target") != null])
			"sub":
				var k := String(Player.SUBS[pl.sub_sel]) if there and pl.get("subs") != null else ""
				_show(c, [b.pos, down, k, int(pl.subs[k]) if k != "" else 0])
			_:
				_show(c, [b.pos, down])


## Their face, and round it how much health they have (or how far they have come round).
func _draw_swap(c: Control, p: Vector2, r: float, down: bool, pal: Player) -> void:
	c.draw_circle(p, r, C_PRESS if down else C_FILL)
	if _face_of != pal.char_id:
		_face_of = pal.char_id
		var path := "res://assets/portraits/%s.png" % _face_of
		_face = load(path) if ResourceLoader.exists(path) else UiKit.emblem(true)
	var pts := PackedVector2Array()
	var uvs := PackedVector2Array()
	for i in 32:
		var d := Vector2.from_angle(TAU * i / 32.0)
		pts.append(p + d * (r - 9.0))
		uvs.append(Vector2(0.5, 0.5) + d * 0.46)
	c.draw_polygon(pts, PackedColorArray([Color(1, 1, 1, 0.92) if not pal.fallen else Color(0.45, 0.45, 0.45, 0.8)]), uvs, _face)
	var wait := Duo.current.wait() if Duo.current and not pal.fallen else 0.0
	if wait > 0.0:
		var left := minf(wait / Duo.AGAIN, 0.99)
		var shade := PackedVector2Array([p])
		for i in 33:
			shade.append(p + Vector2.from_angle(-PI * 0.5 + TAU * (1.0 - left * (1.0 - i / 32.0))) * (r - 9.0))
		c.draw_colored_polygon(shade, Color(0.03, 0.02, 0.02, 0.72))
		_text(c, p, str(ceili(wait)), 30, Color.WHITE.lerp(UiKit.RED_BRIGHT, Duo.current.refused))
	c.draw_arc(p, r - 4.0, 0.0, TAU, 40, Color(0, 0, 0, 0.5), 6.0, true)
	var k := clampf(pal.hp / maxf(pal.max_hp, 1.0), 0.0, 1.0) if not pal.fallen else Duo.current.recovered() if Duo.current else 0.0
	if k > 0.01:
		c.draw_arc(p, r - 4.0, -PI * 0.5, -PI * 0.5 + TAU * k, 40, UiKit.RED_BRIGHT if not pal.fallen else C_EDGE, 6.0, true)
	_text(c, p + Vector2(0, r + 14), "SWAP" if not pal.fallen else "DOWN", 17, Color(1, 1, 1, 0.8 if wait <= 0.0 else 0.45))


func _draw_ring(c: Control) -> void:
	var held := _stick_finger >= 0
	c.draw_circle(_stick_base, STICK_R, Color(C_FILL, C_FILL.a * (1.0 if held else 0.7)))
	c.draw_arc(_stick_base, STICK_R, 0.0, TAU, 48, Color(C_EDGE, C_EDGE.a * (1.0 if held else 0.6)), 3.0, true)
	if not held:
		_text(c, _stick_base + Vector2(0, STICK_R + 30), "MOVE", 20, Color(1, 1, 1, 0.45))


func _draw_knob(c: Control) -> void:
	c.draw_circle(Vector2.ZERO, KNOB_R, Color(0.95, 0.9, 0.85, 0.5 if _stick_finger >= 0 else 0.3))


func _draw_button(b: Dictionary) -> void:
	var c: Control = b.layer
	var p: Vector2 = b.pos
	var r: float = b.r
	var down: bool = b.finger >= 0
	var pl = Game.player
	if b.id == "swap":
		if Game.pal() != null:
			_draw_swap(c, p, r, down, Game.pal())
		return
	var fury := clampf(float(pl.fury) / Player.FURY_MAX, 0.0, 1.0) if is_instance_valid(pl) and pl.get("fury") != null else 0.0
	var fill := C_PRESS if down else C_FILL
	var edge := C_EDGE
	if b.id == "musou":
		if fury >= 1.0:
			var k := 0.5 + 0.5 * sin(_pulse * 7.0)
			fill = Color(C_FURY, 0.35 + 0.3 * k) if not down else C_PRESS
			edge = C_FURY.lerp(Color(1, 0.95, 0.6), k)
		else:
			edge = Color(C_EDGE, 0.3)
			# show how full the gauge is
			c.draw_arc(p, r - 5.0, -PI * 0.5, -PI * 0.5 + TAU * fury, 40, Color(C_FURY, 0.8), 6.0, true)
	if b.id == "attack" and _last_blow:
		var k := 0.5 + 0.5 * sin(_pulse * 8.0)
		fill = Color(UiKit.GOLD, 0.35 + 0.35 * k) if not down else C_PRESS
		edge = UiKit.GOLD.lerp(Color.WHITE, k)
		c.draw_arc(p, r + 10.0 + 8.0 * k, 0.0, TAU, 48, Color(UiKit.GOLD, 0.7 * (1.0 - k)), 5.0, true)
	if b.id == "lock" and is_instance_valid(pl) and pl.get("lock_target") != null:
		edge = Color(1.0, 0.85, 0.3, 0.9)
	if b.id == "sub" and is_instance_valid(pl) and pl.get("subs") != null:
		var k: String = Player.SUBS[pl.sub_sel]
		_text(c, p + Vector2(0, r + 18), "%s x%d" % [String(Player.SUB_NAMES[k]).to_upper(), int(pl.subs[k])], 16,
				Color(1, 0.85, 0.6, 0.85))
	c.draw_circle(p, r, fill)
	c.draw_arc(p, r, 0.0, TAU, 48, edge, 3.0 if b.id != "attack" else 4.0, true)
	_text(c, p, "FINISH" if b.id == "attack" and _last_blow else b.label, 30 if b.id == "attack" else (26 if b.id == "pause" else 21),
			Color(1, 1, 1, 0.9 if b.id != "musou" or fury >= 1.0 else 0.5))


func _text(c: Control, center: Vector2, s: String, size: int, col: Color) -> void:
	var w := _font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
	var pos := center + Vector2(-w * 0.5, size * 0.36)
	c.draw_string_outline(_font, pos, s, HORIZONTAL_ALIGNMENT_LEFT, -1, size, 5, Color(0, 0, 0, col.a * 0.8))
	c.draw_string(_font, pos, s, HORIZONTAL_ALIGNMENT_LEFT, -1, size, col)
