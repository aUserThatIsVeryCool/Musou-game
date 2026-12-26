class_name Uniforms
## What the Directorate's soldiers wear on each map. Every stage has a troop of its own: works guards in the ironworks, warders in
## Blackwater, the propaganda company at Radio Kaldor, marines in the harbour, the mountain guard at the Kessel Dam, the Iron Guard in the
## city. They differ in
##  - colour: LOOKS repaints cells of the models' palette (one small texture per model), for the near models, the far crowd, the
##    severed parts and the vehicles alike, so it costs nothing;
##  - a body of their own (`own`, tools/gen_companies.py) that takes the place of a share of the rank and file.
## What tells the enemy types apart - shields, masks, tanks, helmets, the officers' sashes - stays what it is everywhere.

## Palette cells (tools/glb.py PALETTE; no colour's cell ever moves): name -> [index, its colour as the models are built]
const CELLS := {
	"uniform": [20, 58, 62, 70], "uniform_fold": [124, 42, 45, 52], "uniform_dark": [21, 36, 38, 44], "uniform_dark_fold": [125, 25, 26, 31],
	"trousers": [166, 47, 49, 55], "hood_dark": [165, 58, 60, 56], "army": [53, 70, 78, 62], "army_fold": [133, 52, 58, 47],
	"black": [18, 22, 22, 26], "black_sheen": [136, 50, 50, 56], "charcoal": [19, 44, 46, 52], "charcoal_fold": [123, 31, 32, 37],
	"denim": [15, 58, 70, 96], "denim_fold": [120, 43, 52, 73], "red_dark": [7, 122, 16, 22], "red_dark_fold": [127, 90, 12, 17],
	"camo": [59, 74, 80, 62], "camo_dark": [60, 52, 58, 44], "camo_fold": [129, 55, 59, 47], "olive_dark": [10, 56, 64, 40], "olive_dark_fold": [134, 41, 47, 30],
	"steel_dark": [28, 82, 86, 96], "gunmetal": [29, 52, 56, 62], "grey": [22, 98, 102, 110], "leather": [14, 84, 54, 34],
	"asbestos": [57, 128, 118, 98], "asbestos_dark": [58, 92, 84, 70], "asbestos_fold": [128, 95, 87, 74], "rubber_mask": [164, 78, 84, 76],
	"lacquer_army": [219, 66, 74, 56], "olive": [9, 82, 92, 56],
}
## The folds and dark sides that go with a colour.
const SHADES := {"uniform": ["uniform_fold"], "uniform_dark": ["uniform_dark_fold"], "army": ["army_fold"], "charcoal": ["charcoal_fold"], "denim": ["denim_fold"],
	"red_dark": ["red_dark_fold"], "camo": ["camo_fold"], "olive_dark": ["olive_dark_fold"], "asbestos": ["asbestos_fold"], "black": ["black_sheen"]}

## name: what they are called; own: [model, its share of the rank and file]; all: colours for everybody; the rest: colours of single models.
const LOOKS := {
	"foundry": {"name": "Works Guard", "own": ["soldier_works", 0.4],
		"all": {"uniform": Color8(108, 92, 70), "uniform_dark": Color8(72, 60, 47), "trousers": Color8(74, 67, 58), "hood_dark": Color8(94, 77, 57), "army": Color8(112, 80, 50),
			"denim": Color8(92, 81, 67), "camo": Color8(102, 90, 70), "camo_dark": Color8(72, 62, 50)},
		"officer": {"black": Color8(50, 34, 24), "charcoal": Color8(66, 48, 36)}, "duelist": {"black": Color8(50, 34, 24), "charcoal": Color8(72, 54, 40)},
		"shield_trooper": {"steel_dark": Color8(96, 72, 54), "charcoal": Color8(58, 48, 40)},
		"apc": {"army": Color8(104, 78, 52)}, "lorry_army": {"lacquer_army": Color8(104, 78, 52), "olive": Color8(110, 88, 58)}},
	"prison": {"name": "Blackwater Warders", "own": ["soldier_warder", 0.4],
		"all": {"uniform": Color8(54, 61, 82), "uniform_dark": Color8(36, 40, 55), "trousers": Color8(48, 52, 66), "hood_dark": Color8(52, 57, 70), "army": Color8(76, 82, 94),
			"denim": Color8(42, 47, 64), "camo": Color8(56, 60, 68), "camo_dark": Color8(38, 42, 50), "red_dark": Color8(94, 98, 110)},
		"shield_trooper": {"steel_dark": Color8(62, 68, 84), "charcoal": Color8(34, 37, 48)},
		"apc": {"army": Color8(60, 68, 90)}, "lorry_army": {"lacquer_army": Color8(60, 68, 90), "olive": Color8(66, 74, 94)}},
	"radio": {"name": "Propaganda Company", "own": ["soldier_herald", 0.4],
		"all": {"uniform": Color8(92, 100, 112), "uniform_dark": Color8(62, 68, 80), "trousers": Color8(70, 72, 78), "hood_dark": Color8(74, 78, 84), "army": Color8(172, 168, 156),
			"denim": Color8(76, 86, 108), "camo": Color8(84, 88, 92), "camo_dark": Color8(60, 64, 70), "leather": Color8(168, 160, 144)},
		"officer": {"black": Color8(58, 62, 74), "charcoal": Color8(80, 84, 94)}, "duelist": {"black": Color8(50, 54, 64)},
		"shield_trooper": {"steel_dark": Color8(112, 120, 134), "charcoal": Color8(62, 66, 76)},
		"apc": {"army": Color8(112, 118, 128)}, "lorry_army": {"lacquer_army": Color8(112, 118, 128), "olive": Color8(118, 122, 130)}},
	"harbour": {"name": "Marines", "own": ["soldier_marine", 0.45],
		"all": {"uniform": Color8(36, 54, 88), "uniform_dark": Color8(26, 38, 64), "trousers": Color8(158, 154, 142), "hood_dark": Color8(46, 62, 88), "army": Color8(124, 114, 92),
			"denim": Color8(38, 70, 92), "camo": Color8(64, 80, 92), "camo_dark": Color8(44, 58, 72), "charcoal": Color8(38, 46, 64)},
		"officer": {"black": Color8(24, 32, 56), "red_dark": Color8(168, 134, 60)}, "duelist": {"black": Color8(24, 32, 56)},
		"shield_trooper": {"steel_dark": Color8(74, 92, 120)},
		"apc": {"army": Color8(58, 78, 112)}, "lorry_army": {"lacquer_army": Color8(58, 78, 112), "olive": Color8(64, 84, 114)}},
	"dam": {"name": "Mountain Guard", "own": ["soldier_snow", 0.45],
		"all": {"uniform": Color8(132, 142, 152), "uniform_dark": Color8(92, 100, 112), "trousers": Color8(82, 88, 98), "hood_dark": Color8(160, 168, 176), "army": Color8(124, 116, 100),
			"denim": Color8(104, 118, 134), "camo": Color8(204, 210, 218), "camo_dark": Color8(150, 158, 168), "olive_dark": Color8(120, 126, 132), "charcoal": Color8(74, 80, 90),
			"asbestos": Color8(150, 146, 136), "asbestos_dark": Color8(110, 106, 98)},
		"officer": {"black": Color8(66, 72, 84)}, "duelist": {"black": Color8(66, 72, 84)},
		"shield_trooper": {"steel_dark": Color8(150, 158, 168), "gunmetal": Color8(96, 104, 114)},
		"apc": {"army": Color8(178, 184, 190), "olive_dark": Color8(120, 126, 130)}, "lorry_army": {"lacquer_army": Color8(170, 176, 182), "olive": Color8(150, 156, 160)}},
	"kaldor": {"name": "Iron Guard", "own": ["soldier_guard", 0.4],
		"all": {"uniform": Color8(50, 50, 56), "uniform_dark": Color8(30, 30, 34), "trousers": Color8(66, 28, 30), "hood_dark": Color8(48, 46, 48), "army": Color8(62, 58, 56)}},
}
const WEARERS := ["soldier", "soldier_b", "soldier_c", "soldier_d", "shield_trooper", "grenadier", "flamer", "sniper", "riot_police", "mg_gunner", "officer", "duelist",
	"mounted_police", "apc", "lorry_army", "soldier_works", "soldier_warder", "soldier_herald", "soldier_marine", "soldier_snow", "soldier_guard", "gore"]

static var worn := ""              # whose uniforms they wear now (a key of LOOKS; "": as the models are built)
static var _textures := {}         # "look/model/id of the palette" -> repainted texture


## Before a battle's first soldier is made.
static func wear(stage: String) -> void:
	worn = stage if LOOKS.has(stage) else ""


## The model of the body this map's troop has of its own ("" if there is none).
static func own_model() -> String:
	return "" if worn == "" else String(LOOKS[worn].get("own", [""])[0])


## The body this stage's troop has of its own, with its share; "" for the others (or if the model is missing).
static func own_body() -> String:
	if worn == "":
		return ""
	var own: Array = LOOKS[worn].get("own", ["", 0.0])
	return own[0] if randf() < float(own[1]) and ResourceLoader.exists("res://assets/models/%s.glb" % own[0]) else ""


## Paints the model under `root` (before CharShading.apply). Its materials are shared: the first soldier dresses them all.
static func dress(root: Node, model: String) -> void:
	if root == null or not model in WEARERS:
		return
	var meshes: Array = root.find_children("*", "MeshInstance3D", true, false)
	if root is MeshInstance3D:
		meshes.append(root)
	for m in meshes:
		var mesh := (m as MeshInstance3D).mesh
		if mesh == null:
			continue
		for s in mesh.get_surface_count():
			var src := mesh.surface_get_material(s) as StandardMaterial3D
			if src != null and src.albedo_texture != null and not CharShading.is_face(src):
				_paint(src, model)


static func _paint(src: StandardMaterial3D, model: String) -> void:
	if String(src.get_meta("worn", "")) == worn:
		return
	if not src.has_meta("issue"):
		src.set_meta("issue", src.albedo_texture)
	src.set_meta("worn", worn)
	src.albedo_texture = _cloth(src.get_meta("issue"), model)
	for k in ["char_mat", "char_mat_hero", "detail_mat", "frost_mat"]:
		if src.has_meta(k):
			(src.get_meta(k) as ShaderMaterial).set_shader_parameter("palette", src.albedo_texture)


static func _cloth(issue: Texture2D, model: String) -> Texture2D:
	if worn == "":
		return issue
	var key := "%s/%s/%d" % [worn, model, issue.get_instance_id()]
	if _textures.has(key):
		return _textures[key]
	var img := issue.get_image()
	if img == null:
		return issue
	img = img.duplicate()
	if img.is_compressed():
		img.decompress()
	var mips := img.has_mipmaps()
	img.clear_mipmaps()
	var look: Dictionary = LOOKS[worn]
	var paint: Dictionary = (look.all as Dictionary).duplicate()
	paint.merge(look.get(model, {}), true)
	for what in paint:
		var c: Color = paint[what]
		_fill(img, what, c)
		for sh in SHADES.get(what, []):
			var a: Array = CELLS[what]
			var b: Array = CELLS[sh]
			_fill(img, sh, Color(minf(c.r * b[1] / a[1], 1.0), minf(c.g * b[2] / a[2], 1.0), minf(c.b * b[3] / a[3], 1.0)))
	if mips:
		img.generate_mipmaps()
	var tex := ImageTexture.create_from_image(img)
	_textures[key] = tex
	return tex


static func _fill(img: Image, what: String, c: Color) -> void:
	var i: int = CELLS[what][0]
	var n: int = AssetMeta.PALETTE_CELL
	var r := Rect2i((i % AssetMeta.PALETTE_COLS) * n, (i / AssetMeta.PALETTE_COLS) * n, n, n)
	if r.end.x <= img.get_width() and r.end.y <= img.get_height():
		img.fill_rect(r, Color(c.r, c.g, c.b, 1.0))
