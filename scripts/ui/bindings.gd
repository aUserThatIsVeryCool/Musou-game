class_name Bindings
## Button remapping. Every rebindable action has two slots: keyboard / mouse ("kb") and gamepad ("pad").
## Game._setup_input builds the defaults; the player's changes are saved by Settings (section [bindings]) as
## short codes and put back over the defaults on every start (apply_saved). A new binding that another
## action already uses swaps the two, so no action is ever left without a button. Movement on the gamepad
## stays on the left stick.

## [action, label, group]. Groups are the headings of the controls page.
const ACTIONS := [
	["attack", "Attack", "Fight"],
	["charge", "Charge attack", "Fight"],
	["musou", "Fury", "Fight"],
	["dodge", "Dodge", "Fight"],
	["guard", "Guard", "Fight"],
	["swap", "Swap fighters", "Fight"],
	["lock_on", "Lock on", "Fight"],
	["subweapon", "Throw sub-weapon", "Fight"],
	["sub_next", "Next sub-weapon", "Fight"],
	["sub_prev", "Previous sub-weapon", "Fight"],
	["move_forward", "Move forward", "Move"],
	["move_back", "Move back", "Move"],
	["move_left", "Move left", "Move"],
	["move_right", "Move right", "Move"],
	["cam_reset", "Reset camera", "Move"],
	["map", "Map", "Other"],
	["pause", "Pause", "Other"],
	["toggle_hud", "Hide HUD", "Other"],
	["photo_mode", "Photo mode", "Other"],
]
## Actions whose gamepad slot can't be changed (the left stick moves).
const KB_ONLY := ["move_forward", "move_back", "move_left", "move_right"]

static var _defaults := {}   # action -> Array[InputEvent], as Game._setup_input made them


static func label_of(action: String) -> String:
	for a in ACTIONS:
		if a[0] == action:
			return a[1]
	return action.capitalize()


static func rebindable(action: String) -> bool:
	for a in ACTIONS:
		if a[0] == action:
			return true
	return false


## Remembers the default events (once), so "Reset" and the saved changes always start from them.
static func capture_defaults() -> void:
	if not _defaults.is_empty():
		return
	for a in ACTIONS:
		var evs: Array = []
		for e in InputMap.action_get_events(a[0]):
			evs.append(e.duplicate())
		_defaults[a[0]] = evs


static func is_pad(e: InputEvent) -> bool:
	return e is InputEventJoypadButton or e is InputEventJoypadMotion


## The events of one slot of an action.
static func events(action: String, slot: String) -> Array:
	var out: Array = []
	if not InputMap.has_action(action):
		return out
	for e in InputMap.action_get_events(action):
		if is_pad(e) == (slot == "pad"):
			out.append(e)
	return out


## What to print on a button cap for an action, for the device in use ("key" or "pad").
static func label(action: String, device: String) -> String:
	var evs := events(action, "pad" if device == "pad" else "kb")
	if evs.is_empty():
		return "-"
	if device != "pad":   # a mouse button reads better than a far-off key for attack / charge (not every mouse has
		for e in evs:         # more than three, though)
			if e is InputEventMouseButton and (e as InputEventMouseButton).button_index <= MOUSE_BUTTON_MIDDLE:
				return event_label(e)
	return event_label(evs[0])


## A short name for an event: "E", "SPACE", "LMB", "RB", "LT".
static func event_label(e: InputEvent) -> String:
	if e is InputEventKey:
		var k := e as InputEventKey
		var code := k.physical_keycode if k.physical_keycode != KEY_NONE else k.keycode
		var shown := code   # the key's name on this keyboard layout (the headless server has no layout)
		if k.physical_keycode != KEY_NONE and DisplayServer.get_name() != "headless":
			shown = DisplayServer.keyboard_get_keycode_from_physical(code)
		var s := OS.get_keycode_string(shown)
		return ({"Escape": "ESC", "Control": "CTRL", "Space": "SPACE", "Shift": "SHIFT", "Enter": "ENTER",
			"Backspace": "BKSP", "Up": "UP", "Down": "DOWN", "Left": "LEFT", "Right": "RIGHT"} as Dictionary).get(s, s.to_upper())
	if e is InputEventMouseButton:
		return ({MOUSE_BUTTON_LEFT: "LMB", MOUSE_BUTTON_RIGHT: "RMB", MOUSE_BUTTON_MIDDLE: "MMB",
			MOUSE_BUTTON_WHEEL_UP: "WHEEL UP", MOUSE_BUTTON_WHEEL_DOWN: "WHEEL DOWN", MOUSE_BUTTON_XBUTTON1: "MOUSE 4",
			MOUSE_BUTTON_XBUTTON2: "MOUSE 5"} as Dictionary).get((e as InputEventMouseButton).button_index, "MOUSE")
	if e is InputEventJoypadButton:
		return ({JOY_BUTTON_A: "A", JOY_BUTTON_B: "B", JOY_BUTTON_X: "X", JOY_BUTTON_Y: "Y",
			JOY_BUTTON_LEFT_SHOULDER: "LB", JOY_BUTTON_RIGHT_SHOULDER: "RB", JOY_BUTTON_LEFT_STICK: "L3",
			JOY_BUTTON_RIGHT_STICK: "R3", JOY_BUTTON_START: "START", JOY_BUTTON_BACK: "BACK",
			JOY_BUTTON_DPAD_UP: "D-PAD UP", JOY_BUTTON_DPAD_DOWN: "D-PAD DOWN", JOY_BUTTON_DPAD_LEFT: "D-PAD LEFT",
			JOY_BUTTON_DPAD_RIGHT: "D-PAD RIGHT", JOY_BUTTON_GUIDE: "HOME"} as Dictionary).get(
			(e as InputEventJoypadButton).button_index, "BUTTON %d" % (e as InputEventJoypadButton).button_index)
	if e is InputEventJoypadMotion:
		var m := e as InputEventJoypadMotion
		match m.axis:
			JOY_AXIS_TRIGGER_LEFT:
				return "LT"
			JOY_AXIS_TRIGGER_RIGHT:
				return "RT"
			JOY_AXIS_LEFT_X:
				return "L-STICK " + ("RIGHT" if m.axis_value > 0 else "LEFT")
			JOY_AXIS_LEFT_Y:
				return "L-STICK " + ("DOWN" if m.axis_value > 0 else "UP")
		return "AXIS %d" % m.axis
	return "?"


## Short text code for saving an event; "" if it can't be saved.
static func encode(e: InputEvent) -> String:
	if e is InputEventKey:
		var k := e as InputEventKey
		return "k:%d" % (k.physical_keycode if k.physical_keycode != KEY_NONE else k.keycode)
	if e is InputEventMouseButton:
		return "m:%d" % (e as InputEventMouseButton).button_index
	if e is InputEventJoypadButton:
		return "b:%d" % (e as InputEventJoypadButton).button_index
	if e is InputEventJoypadMotion:
		var m := e as InputEventJoypadMotion
		return "a:%d:%d" % [m.axis, 1 if m.axis_value > 0 else -1]
	return ""


static func decode(code: String) -> InputEvent:
	var p := code.split(":")
	if p.size() < 2:
		return null
	match p[0]:
		"k":
			var e := InputEventKey.new()
			e.physical_keycode = int(p[1])
			return e
		"m":
			var e := InputEventMouseButton.new()
			e.button_index = int(p[1])
			return e
		"b":
			var e := InputEventJoypadButton.new()
			e.button_index = int(p[1])
			return e
		"a":
			if p.size() < 3:
				return null
			var e := InputEventJoypadMotion.new()
			e.axis = int(p[1])
			e.axis_value = 1.0 if int(p[2]) > 0 else -1.0
			return e
	return null


## Whether an event is the same button as another (ignores press state, modifiers, device id).
static func same(a: InputEvent, b: InputEvent) -> bool:
	return encode(a) != "" and encode(a) == encode(b)


static func _replace_slot(action: String, slot: String, evs: Array) -> void:
	for e in events(action, slot):
		InputMap.action_erase_event(action, e)
	for e in evs:
		InputMap.action_add_event(action, e)


## Binds `e` to the slot of `action` (replacing what was there). Another rebindable action using the same
## button gets this action's old binding instead. Returns the action that was swapped, or "".
static func bind(action: String, e: InputEvent) -> String:
	var slot := "pad" if is_pad(e) else "kb"
	var old := events(action, slot)
	var swapped := ""
	for a in ACTIONS:
		var other: String = a[0]
		if other == action:
			continue
		for oe in events(other, slot):
			if same(oe, e):
				InputMap.action_erase_event(other, oe)
				for o in old:
					if not same(o, e):
						InputMap.action_add_event(other, o.duplicate())
				swapped = other
				break
	_replace_slot(action, slot, [e])
	save()
	return swapped


## Puts every action back to the game's defaults and forgets the saved changes.
static func reset_all() -> void:
	capture_defaults()
	for a in ACTIONS:
		InputMap.action_erase_events(a[0])
		for e in _defaults.get(a[0], []):
			InputMap.action_add_event(a[0], e.duplicate())
	Settings.bindings = {}
	Settings.save_settings()


## Whether a slot differs from the default.
static func changed(action: String, slot: String) -> bool:
	capture_defaults()
	var cur: Array = events(action, slot)
	var def: Array = []
	for e in _defaults.get(action, []):
		if is_pad(e) == (slot == "pad"):
			def.append(e)
	if cur.size() != def.size():
		return true
	for i in cur.size():
		if not same(cur[i], def[i]):
			return true
	return false


## Writes the changed slots into Settings.bindings ("action/slot" -> codes joined by ",") and saves.
static func save() -> void:
	var out := {}
	for a in ACTIONS:
		for slot in ["kb", "pad"]:
			if changed(a[0], slot):
				var codes: PackedStringArray = []
				for e in events(a[0], slot):
					var c := encode(e)
					if c != "":
						codes.append(c)
				out["%s/%s" % [a[0], slot]] = ",".join(codes)
	Settings.bindings = out
	Settings.save_settings()


## Puts the saved changes over the defaults (called when the settings load).
static func apply_saved(saved: Dictionary) -> void:
	capture_defaults()
	for key in saved:
		var parts := String(key).split("/")
		if parts.size() != 2 or not rebindable(parts[0]) or not parts[1] in ["kb", "pad"]:
			continue
		var evs: Array = []
		for c in String(saved[key]).split(",", false):
			var e := decode(c)
			if e != null and is_pad(e) == (parts[1] == "pad"):
				evs.append(e)
		if not evs.is_empty():
			_replace_slot(parts[0], parts[1], evs)
