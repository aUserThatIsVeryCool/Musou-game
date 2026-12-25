class_name FighterCard
extends Button
## One fighter in the row of the fighter select and of the training yard's list: their photograph on a scrap of
## paper and nothing else (the name stands under the row). The one in the light has a red edge and stands out a
## little. Somebody who still has to be earned is a black shape with a padlock; whoever has just been earned carries
## a NEW tag.

const SIZE := Vector2(100, 112)
const PHOTO := 96.0
const LIFT := 8.0
const SHAPE := Color(0.045, 0.04, 0.045)   # the black shape of somebody not won over yet

var id := "mara"
var chosen := false: set = _set_chosen
var open_to_all := false: set = _set_open_to_all   # the training yard: everybody can be tried, locked or not
var taken := false: set = _set_taken               # they are the first of the two already: only a mark, no choice
var _photo: Texture2D
var _over := 0.0               # 0..1: how far it has come out
var _shake := 0.0              # a locked one shakes its head


static func create(who: String, anyone := false) -> FighterCard:
	var c := FighterCard.new()
	c.id = who
	c.open_to_all = anyone
	return c


func _ready() -> void:
	flat = true
	focus_mode = Control.FOCUS_ALL
	custom_minimum_size = SIZE
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS   # the photograph is much smaller than the picture
	for s in ["normal", "hover", "focus", "pressed", "hover_pressed", "disabled"]:
		add_theme_stylebox_override(s, StyleBoxEmpty.new())
	var p := "res://assets/portraits/%s.png" % id
	_photo = load(p) if ResourceLoader.exists(p) else UiKit.emblem(true)
	accessibility_name = Fighters.known_as(id)
	mouse_entered.connect(queue_redraw)
	mouse_exited.connect(queue_redraw)
	focus_entered.connect(func(): Sfx.event("ui_move"))


## Cannot be picked (yet): it shakes its head.
func refuse() -> void:
	_shake = 1.0
	Sfx.event("ui_open", null, 2.0, 0.72)
	set_process(true)


func _set_chosen(on: bool) -> void:
	chosen = on
	set_process(true)
	queue_redraw()


func _set_open_to_all(on: bool) -> void:
	open_to_all = on
	queue_redraw()


func _set_taken(on: bool) -> void:
	taken = on
	disabled = on
	focus_mode = Control.FOCUS_NONE if on else Control.FOCUS_ALL
	mouse_filter = Control.MOUSE_FILTER_IGNORE if on else Control.MOUSE_FILTER_STOP
	queue_redraw()


func _process(delta: float) -> void:
	_over = move_toward(_over, 1.0 if chosen else 0.0, delta * 7.0)
	_shake = maxf(0.0, _shake - delta * 2.6)
	queue_redraw()
	if _shake <= 0.0 and (_over <= 0.0 or _over >= 1.0):
		set_process(false)


func _draw() -> void:
	var dim := Fighters.locked(id) and not open_to_all
	var off := Vector2(sin(_shake * 26.0) * 7.0 * _shake, 0.0)
	draw_set_transform(off)
	var r := Rect2(Vector2(2, LIFT + 4.0 - LIFT * _over), Vector2(PHOTO, PHOTO))
	if _over > 0.0:
		var edge := UiKit.slanted(Rect2(r.position - Vector2(4, 4), r.size + Vector2(8, 12)), 5.0)
		UiKit.draw_print(self, edge, Color(UiKit.RED if not dim else UiKit.RED_DEEP, _over), 0.3)
	UiKit.draw_paper(self, UiKit.torn(r, 20 + Fighters.ORDER.find(id), 2.0, 9.0),
			UiKit.PAPER if not dim else UiKit.PAPER_GREY.darkened(0.45), 0.25)
	var light := maxf(_over, 1.0 if is_hovered() else 0.0)
	draw_texture_rect(_photo, r.grow(-3.0), false, SHAPE if dim else Color.WHITE.darkened(0.22 * (1.0 - light)))
	if dim:
		UiKit.padlock(self, r.end - Vector2(21, 21), 0.8)
	if taken:
		draw_polyline(UiKit.slanted(r.grow(1.0), 2.0) + PackedVector2Array([UiKit.slanted(r.grow(1.0), 2.0)[0]]), UiKit.GOLD, 3.0)
		UiKit.tag(self, r.position + Vector2(-2, 12), "1", 17)
	elif Campaign.unseen.has(id):
		UiKit.tag(self, r.position + off + Vector2(-2, 12), "NEW", 17)
	draw_set_transform(Vector2.ZERO)
