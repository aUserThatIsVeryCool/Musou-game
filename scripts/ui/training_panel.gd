class_name TrainingPanel
extends ColorRect
## The training yard's options (Pause > Training Options): call up soldiers or a commander to spar with,
## let them fight back or not, endless Fury, every move unlocked, another fighter, the move list.

signal closed

var yard: TrainingYard
var _status: Label
var _first: Control
var _moves: MoveListPanel
var _choice: ColorRect         # the list of all fighters while it is open
var _choice_back: Callable


static func open(parent: Node, y: TrainingYard) -> TrainingPanel:
	var layer := CanvasLayer.new()
	layer.layer = 92
	layer.process_mode = Node.PROCESS_MODE_ALWAYS
	parent.add_child(layer)
	var p := TrainingPanel.new()
	p.yard = y
	layer.add_child(p)
	return p


## Soldiers that can be called up: [button text, Enemy.Kind name, how many]. Kinds this build of the game
## does not have are left out.
const SOLDIERS := [
	["Soldier", "GRUNT", 1], ["Rifleman", "RIFLE", 1], ["Shield Trooper", "SHIELD", 1],
	["Flamethrower", "FLAMER", 1], ["Riot Police", "RIOT", 1], ["Attack Dogs", "DOG", 3],
	["Grenadier", "GRENADIER", 1], ["Mounted Police", "MOUNTED", 1], ["Officer", "OFFICER", 1],
	["Duelist", "DUELIST", 1], ["Five Soldiers", "GRUNT", 5],
]
const BOSSES := [["Overseer Brask", "brask"], ["Warden Marr", "marr"], ["Colonel Kreutz", "kreutz"],
	["Commodore Skarn", "skarn"], ["Chief Engineer Strahl", "strahl"], ["Marshal Vorn", "vorn"]]


func _ready() -> void:
	color = Color(UiKit.INK, 0.94)
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.position = Vector2(-700, -470)
	box.custom_minimum_size = Vector2(1400, 940)
	box.add_theme_constant_override("separation", 12)
	add_child(box)
	var head := PaperPanel.create(PaperPanel.Look.RED, Vector4(30, 0, 44, 6), 41)
	head.slant = 18.0
	head.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	head.add_child(UiKit.label("TRAINING OPTIONS", UiKit.L + 6, UiKit.CREAM, 0, UiKit.display_font()))
	box.add_child(head)

	var cols := HBoxContainer.new()
	cols.add_theme_constant_override("separation", 40)
	cols.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_child(cols)
	# left: who to spar with
	var left := VBoxContainer.new()
	left.add_theme_constant_override("separation", 8)
	cols.add_child(left)
	left.add_child(_heading("CALL UP A SPARRING PARTNER"))
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 8)
	left.add_child(grid)
	for s in SOLDIERS:
		if not Enemy.Kind.has(String(s[1])) or not Enemy.can_field(Enemy.Kind[String(s[1])]):
			continue
		var k: int = Enemy.Kind[String(s[1])]
		var n: int = s[2]
		var b := _button(String(s[0]), func(): _call(k, n, String(s[0])))
		grid.add_child(b)
		if _first == null:
			_first = b
	grid.add_child(_button("Mixed Squad", func():
		_report(yard.call_squad(), "the squad")))
	if yard.nest:
		grid.add_child(_button("Man the MG Nest", func():
			_say("A gunner takes the machine gun by the stores - come at him from the side!" if yard.man_nest()
					else "The machine gun is already manned.")))
	left.add_child(_heading("COMMANDERS  (one at a time)"))
	var bg := GridContainer.new()
	bg.columns = 2
	bg.add_theme_constant_override("h_separation", 12)
	bg.add_theme_constant_override("v_separation", 8)
	left.add_child(bg)
	for bs in BOSSES:
		var id := String(bs[1])
		var nm := String(bs[0])
		bg.add_child(_button(nm, func():
			if yard.call_boss(id):
				_say("%s steps into the ring." % nm)
			else:
				_say("One commander at a time - clear the yard first.")))
	# right: options
	var right := VBoxContainer.new()
	right.add_theme_constant_override("separation", 8)
	cols.add_child(right)
	right.add_child(_heading("OPTIONS"))
	right.add_child(_toggle("Soldiers fight back", func(): return TrainingYard.fight_back,
			func(on): yard.set_fight_back(on)))
	right.add_child(_toggle("Endless Fury", func(): return TrainingYard.endless_fury,
			func(on): yard.set_endless_fury(on)))
	right.add_child(_toggle("Every move (level 30)", func(): return TrainingYard.all_moves,
			func(on): yard.set_all_moves(on)))
	right.add_child(_button("Clear the yard", func():
		var n := yard.clear_yard()
		_say("The yard is clear." if n > 0 else "Nobody to send away - the dummies' tallies are reset.")))
	right.add_child(_heading("FIGHTER"))
	var fname := Fighters.known_as(Game.character)
	right.add_child(_button("Fighter:  %s" % fname, _switch_fighter.bind(false)))
	right.add_child(_button("Second fighter:  %s" % (Fighters.known_as(Game.second) if Fighters.exists(Game.second) else "nobody"),
			_switch_fighter.bind(true)))
	right.add_child(_button("Move List", _open_moves))
	var note := UiKit.label("No experience is earned in the yard, and nobody stays down for long.", UiKit.S,
			UiKit.CREAM_DIM, 3)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	note.custom_minimum_size = Vector2(440, 0)
	right.add_child(note)

	_status = UiKit.label("", UiKit.M, UiKit.GOLD, 3, UiKit.bold_font())
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(_status)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 24)
	box.add_child(row)
	row.add_child(_button("Fight!", _fight))
	row.add_child(_button("Back", close))
	if _first:
		_first.grab_focus.call_deferred()


func _heading(t: String) -> Label:
	var l := UiKit.label(t, UiKit.M, UiKit.RED_BRIGHT, 3, UiKit.display_font())
	return l


func _button(t: String, cb: Callable) -> Button:
	var b := Hud.make_button(t, cb)
	b.custom_minimum_size = Vector2(290, 50)
	b.add_theme_font_size_override("font_size", UiKit.S + 2)
	return b


func _toggle(t: String, get_on: Callable, set_on: Callable) -> Button:
	var b := _button("", func(): pass)
	b.custom_minimum_size = Vector2(440, 50)
	var show := func(): b.text = "%s:  %s" % [t, "ON" if get_on.call() else "OFF"]
	show.call()
	b.pressed.connect(func():
		set_on.call(not get_on.call())
		show.call())
	return b


func _call(k: int, n: int, what: String) -> void:
	_report(yard.call_up(k, n), what.to_lower())


func _report(n: int, what: String) -> void:
	if n <= 0:
		_say("The yard is full - clear it first.")
	else:
		_say("Called up: %s." % what)


func _say(t: String) -> void:
	_status.text = t


## Everybody's portrait: here even those can be tried who have not been won over yet. `second`: the one who goes along.
func _switch_fighter(second := false) -> void:
	if is_instance_valid(_choice):
		return
	var back := get_viewport().gui_get_focus_owner()
	_choice = ColorRect.new()
	_choice.color = UiKit.INK
	_choice.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_choice.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_choice)
	var v := VBoxContainer.new()
	v.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	v.grow_horizontal = Control.GROW_DIRECTION_BOTH
	v.grow_vertical = Control.GROW_DIRECTION_BOTH
	v.add_theme_constant_override("separation", 18)
	_choice.add_child(v)
	var h := _heading("SECOND FIGHTER" if second else "SWITCH FIGHTER")
	h.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(h)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 8)
	v.add_child(row)
	var who := UiKit.label("", UiKit.L, UiKit.CREAM, 0, UiKit.display_font())
	who.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(who)
	var now := Game.second if second else Game.character
	for id in Fighters.ORDER:
		var c := FighterCard.create(id, true)
		c.mouse_entered.connect(c.grab_focus)
		c.focus_entered.connect(func():
			who.text = "%s, %s" % [Fighters.known_as(id), Fighters.title_of(id)]
			for o in row.get_children():
				(o as FighterCard).chosen = o == c)
		c.pressed.connect(_take.bind(id, second))
		row.add_child(c)
		if id == now or not Fighters.exists(now) and id == Fighters.ORDER[0]:
			c.grab_focus.call_deferred()
	_choice_back = func():
		_choice.queue_free()
		if is_instance_valid(back):
			back.grab_focus()
	if second:
		var nobody := _button("Nobody", _take.bind("", true))
		nobody.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		v.add_child(nobody)
	var b := _button("Back", _choice_back)
	b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	v.add_child(b)


## This one, then. Whoever is taken for one place while they hold the other trades with the one who was there.
func _take(id: String, second: bool) -> void:
	Sfx.event("ui_confirm")
	if second:
		if id == Game.character:
			Game.character = Game.second if Fighters.exists(Game.second) else Game.character
			id = id if Fighters.exists(Game.second) else ""
		Game.second = id
	else:
		if id == Game.second:
			Game.second = Game.character
		Game.character = id
	if not Fighters.only_tried(Game.character, Game.second):      # (whoever is only tried here is not remembered)
		Settings.save_settings()
	closed.emit()
	Campaign.restart()


func _open_moves() -> void:
	var back := get_viewport().gui_get_focus_owner()
	_moves = MoveListPanel.open(self, Game.character)
	_moves.closed.connect(func():
		_moves = null
		if is_instance_valid(back):
			back.grab_focus())


func _fight() -> void:
	close()
	if is_instance_valid(yard) and is_instance_valid(yard.hud):
		yard.hud._resume()


func close() -> void:
	closed.emit()
	if get_parent() is CanvasLayer:
		get_parent().queue_free()
	else:
		queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if is_instance_valid(_moves):
		return
	if event.is_action_pressed("ui_cancel") or event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		if is_instance_valid(_choice) and not _choice.is_queued_for_deletion():
			_choice_back.call()
		else:
			close()
