class_name MenuEntry
extends Button
## A line of the main menu: plain words, no box. The line that has the focus stands on a strip of red print and
## moves in a little; all the others stay quiet. A line can carry a number in front (a stage's), a value behind its
## words (a stage's rank, or a setting that left and right change) and a small gold tag ("NEW FIGHTER").

signal stepped(by: int)       # left or right on a line with `steps`; a click steps on by one

const PAD := 24.0             # from the ends of the strip to the words
const QUIET := 0.82           # how strong the words of the other lines are

var words := "": set = _set_words
var value := "": set = _set_value
var lead := "": set = _set_lead
var tag := "": set = _set_tag
var reach := 0.0: set = _set_reach      # how far the strip goes, the value at its end; 0: as far as the words do
var closed := false: set = _set_closed  # cannot be chosen (yet): dim, with a padlock if there is no value
var strong := false           # the page's main action: its strip is always there
var steps := false            # the value is one of several: it stands between two arrows
var px := 40                  # size of the words
var _over := 0.0              # 0..1: how far the strip has come out
var _click := 1               # which way a click steps: back on the left arrow, on everywhere else


static func create(what: String, cb: Callable, size_px := 40) -> MenuEntry:
	var e := MenuEntry.new()
	e.px = size_px
	e.words = what
	e.pressed.connect(func():
		Sfx.event("ui_confirm")
		cb.call())
	return e


## A setting on one line: left, right or a click change it (`cb` gets -1 or 1).
static func setting(what: String, cb: Callable, size_px := 30) -> MenuEntry:
	var e := MenuEntry.new()
	e.px = size_px
	e.steps = true
	e.words = what
	e.stepped.connect(cb)
	e.pressed.connect(func():
		e._step(e._click)
		e._click = 1)
	return e


func _init() -> void:
	flat = true
	focus_mode = Control.FOCUS_ALL
	size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	for s in ["normal", "hover", "focus", "pressed", "hover_pressed", "disabled"]:
		add_theme_stylebox_override(s, StyleBoxEmpty.new())


func _ready() -> void:
	mouse_entered.connect(func():
		if not closed:
			grab_focus())
	focus_entered.connect(func():
		Sfx.event("ui_move")
		set_process(true))
	focus_exited.connect(func(): set_process(true))


func _set_words(s: String) -> void:
	words = s
	accessibility_name = s
	_measure()


func _set_value(s: String) -> void:
	value = s
	_measure()


func _set_lead(s: String) -> void:
	lead = s
	_measure()


func _set_tag(s: String) -> void:
	tag = s
	_measure()


func _set_reach(w: float) -> void:
	reach = w
	_measure()


func _set_closed(on: bool) -> void:
	closed = on
	disabled = on
	focus_mode = Control.FOCUS_NONE if on else Control.FOCUS_ALL
	queue_redraw()


func _measure() -> void:
	custom_minimum_size = Vector2(_strip() + (UiKit.tag_width(tag) + 18.0 if tag != "" else 0.0), roundf(px * 1.6))
	queue_redraw()


## How long the strip under the line is.
func _strip() -> float:
	if reach > 0.0:
		return reach
	var w := PAD * 2.0 + _lead_w() + UiKit.text_width(words, px)
	if value != "":
		w += px * 0.6 + _value_w()
	return w


func _lead_w() -> float:
	return px * 0.95 if lead != "" else 0.0


## Where the value begins while the line has the focus.
func _value_x() -> float:
	return reach - PAD - _value_w() if reach > 0.0 else PAD + _lead_w() + UiKit.text_width(words, px) + px * 0.6


func _value_w() -> float:
	return UiKit.text_width(value, px) + (px * 1.5 if steps else 0.0)


func _step(by: int) -> void:
	Sfx.event("ui_confirm")
	stepped.emit(by)


func _gui_input(event: InputEvent) -> void:
	if not steps or closed:
		return
	if event is InputEventMouseButton:
		_click = -1 if (event as InputEventMouseButton).position.x < _value_x() + px * 0.75 else 1
	for by in [-1, 1]:
		if event.is_action_pressed("ui_left" if by < 0 else "ui_right"):
			accept_event()
			_step(by)


func _process(delta: float) -> void:
	var to := 1.0 if has_focus() else 0.0
	_over = move_toward(_over, to, delta * 7.0)
	queue_redraw()
	if _over == to:
		set_process(false)


func _draw() -> void:
	var k := 1.0 - pow(1.0 - _over, 3.0)
	var x := PAD * (1.0 if strong else k)
	var base := size.y * 0.5 + px * 0.36
	if k > 0.0 or strong:
		var r := Rect2(0.0, 2.0, _strip() * (1.0 if strong else k), size.y - 6.0)
		var slant := size.y * 0.16
		draw_colored_polygon(UiKit.slanted(Rect2(r.position + Vector2(4, 5), r.size), slant), Color(0, 0, 0, 0.35))
		UiKit.draw_print(self, UiKit.slanted(r, slant), Color(UiKit.INK, 0.92).lerp(UiKit.RED, k) if strong else UiKit.RED,
				lerpf(0.12, 0.3, k))
		draw_colored_polygon(UiKit.slanted(Rect2(r.position, Vector2(slant + 6.0, r.size.y)), slant), UiKit.RED.lerp(UiKit.GOLD, k))
	var ink := Color(UiKit.CREAM, 0.42 if closed else (1.0 if strong else lerpf(QUIET, 1.0, k)))
	var gold := Color(UiKit.GOLD, ink.a)
	var line := 0 if k > 0.5 or strong else 6   # an ink outline where the street is behind the words
	if lead != "":
		UiKit.text(self, Vector2(x, base), lead, px, gold, line)
	x += _lead_w()
	UiKit.text(self, Vector2(x, base), words, px, ink, line)
	x += UiKit.text_width(words, px)
	if reach > 0.0 and closed and value == "":
		UiKit.padlock(self, Vector2(reach - PAD - px * 0.4, size.y * 0.5), px / 42.0, Color(UiKit.CREAM, 0.42))
	elif value != "":
		x = reach - PAD - _value_w() if reach > 0.0 else x + px * 0.6
		if steps and not closed:
			_arrow(Vector2(x + px * 0.2, size.y * 0.5), -1.0, gold)
			x += px * 0.75
			UiKit.text(self, Vector2(x, base), value, px, ink, line)
			_arrow(Vector2(x + UiKit.text_width(value, px) + px * 0.55, size.y * 0.5), 1.0, gold)
		else:
			UiKit.text(self, Vector2(x, base), value, px, gold if not closed else ink, line)
			x += UiKit.text_width(value, px)
	if tag != "":
		UiKit.tag(self, Vector2(x + lerpf(20.0, PAD + 18.0, k), size.y * 0.5), tag)


func _arrow(c: Vector2, dir: float, col: Color) -> void:
	var s := px * 0.2
	draw_colored_polygon(PackedVector2Array([c + Vector2(s * dir, 0), c + Vector2(-s * dir, -s), c + Vector2(-s * dir, s)]), col)
