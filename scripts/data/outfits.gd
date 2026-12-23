class_name Outfits
## Alternate colours for the fighters: their own outfit and three more, earned at levels 10, 20 and 30
## and chosen in the fighter select. An outfit repaints the palette cells of the fighter's main garment,
## second garment and accent (AssetMeta.OUTFIT_SLOTS) and their shades for folds, trims and wear
## (AssetMeta.OUTFIT_SHADES, as ratios to the slot colour). Skin, hair, metal and leather stay as they are.
## The repainted palette is a copy per fighter and outfit, set on copies of that model's materials.

const LEVELS := [1, 10, 20, 30]

## Per fighter: [name, {slot: colour (sRGB)}] for the default and the three unlockable outfits (the later
## fighters' are in their data files, see sets()).
const SETS := {
	"mara": [
		["Red Banner", {}],
		["Night Raid", {"main": Color(0.17, 0.19, 0.24), "second": Color(0.11, 0.1, 0.1),
			"accent": Color(0.55, 0.08, 0.08)}],
		["Winter Partisan", {"main": Color(0.78, 0.77, 0.72), "second": Color(0.36, 0.33, 0.3),
			"accent": Color(0.72, 0.12, 0.1)}],
		["Banner of Gold", {"main": Color(0.5, 0.06, 0.07), "second": Color(0.13, 0.11, 0.1),
			"accent": Color(0.86, 0.64, 0.2)}],
	],
	"tomas": [
		["The Anvil", {}],
		["Foundry Ash", {"main": Color(0.3, 0.29, 0.28), "second": Color(0.52, 0.5, 0.47),
			"accent": Color(0.9, 0.45, 0.1)}],
		["Rail Yard", {"main": Color(0.24, 0.33, 0.5), "second": Color(0.2, 0.26, 0.4),
			"accent": Color(0.92, 0.74, 0.15)}],
		["Iron Anvil", {"main": Color(0.62, 0.1, 0.08), "second": Color(0.12, 0.12, 0.13),
			"accent": Color(0.86, 0.64, 0.2)}],
	],
	"vesna": [
		["The Wildcat", {}],
		["Street Cat", {"main": Color(0.38, 0.12, 0.14), "second": Color(0.12, 0.11, 0.12),
			"accent": Color(0.85, 0.84, 0.8)}],
		["Green Fields", {"main": Color(0.33, 0.38, 0.22), "second": Color(0.55, 0.49, 0.36),
			"accent": Color(0.88, 0.48, 0.12)}],
		["Wildfire", {"main": Color(0.62, 0.12, 0.08), "second": Color(0.12, 0.1, 0.09),
			"accent": Color(0.95, 0.62, 0.12)}],
	],
	"ivo": [
		["The Deserter", {}],
		["Night Patrol", {"main": Color(0.14, 0.16, 0.22), "second": Color(0.1, 0.1, 0.11),
			"accent": Color(0.62, 0.1, 0.09)}],
		["Winter Coat", {"main": Color(0.68, 0.68, 0.66), "second": Color(0.28, 0.28, 0.3),
			"accent": Color(0.72, 0.12, 0.1)}],
		["Hussar", {"main": Color(0.46, 0.07, 0.08), "second": Color(0.12, 0.11, 0.12),
			"accent": Color(0.86, 0.64, 0.2)}],
	],
}

static var _palettes: Dictionary = {}   # "fighter/outfit/source texture id" -> repainted ImageTexture


static func sets(fighter: String) -> Array:
	return SETS[fighter] if SETS.has(fighter) else Fighters.own(fighter, "OUTFITS", [])


static func count(fighter: String) -> int:
	return sets(fighter).size()


static func outfit_name(fighter: String, i: int) -> String:
	var all := sets(fighter)
	return String(all[i][0]) if i >= 0 and i < all.size() else ""


static func unlocked(fighter: String, i: int) -> bool:
	return i >= 0 and i < mini(count(fighter), LEVELS.size()) and Campaign.fighter_level(fighter) >= LEVELS[i]


## The fighter's chosen outfit (0 = their own), if it is still unlocked.
static func chosen(fighter: String) -> int:
	var i := int(Settings.outfits.get(fighter, 0))
	return i if unlocked(fighter, i) else 0


static func choose(fighter: String, i: int) -> void:
	Settings.outfits[fighter] = i
	Settings.save_settings()


## Puts outfit `i` of `fighter` on the model under `root` (after CharShading.apply). 0 puts the default
## colours back.
static func apply(root: Node, fighter: String, i: int) -> void:
	if root == null:
		return
	var meta: Dictionary = (AssetMeta as Script).get_script_constant_map()
	var slots: Dictionary = meta.get("OUTFIT_SLOTS", {}).get(fighter, {})
	if slots.is_empty() or count(fighter) == 0:
		return
	i = clampi(i, 0, count(fighter) - 1)
	for m in root.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		if mi.mesh == null:
			continue
		for s in mi.mesh.get_surface_count():
			var cur := mi.get_surface_override_material(s)
			var src := CharShading.source(cur if cur else mi.mesh.surface_get_material(s))
			if src == null or src.albedo_texture == null:
				continue
			var base: Material = cur
			if cur and cur.has_meta("outfit_of"):
				base = cur.get_meta("outfit_of")   # already dressed: start again from the shared material
			if i == 0:
				if base != cur:
					mi.set_surface_override_material(s, base)
				continue
			var tex := _palette(src.albedo_texture, fighter, i, slots, meta)
			if tex == null:
				continue
			var mat: Material = (base if base else src).duplicate()
			mat.set_meta("outfit_of", base if base else src)
			if mat is ShaderMaterial:
				(mat as ShaderMaterial).set_shader_parameter("palette", tex)
			elif mat is BaseMaterial3D:
				(mat as BaseMaterial3D).albedo_texture = tex
			mi.set_surface_override_material(s, mat)


static func _palette(src: Texture2D, fighter: String, i: int, slots: Dictionary, meta: Dictionary) -> Texture2D:
	var key := "%s/%d/%d" % [fighter, i, src.get_instance_id()]
	if _palettes.has(key):
		return _palettes[key]
	var img := src.get_image()
	if img == null:
		return null
	img = img.duplicate()
	if img.is_compressed():
		img.decompress()
	var cell: int = meta.get("PALETTE_CELL", 8)
	var cols: int = meta.get("PALETTE_COLS", 16)
	var shades: Dictionary = meta.get("OUTFIT_SHADES", {}).get(fighter, {})
	var colours: Dictionary = sets(fighter)[i][1]
	for slot in colours:
		if not slots.has(slot):
			continue
		var c: Color = colours[slot]
		_fill(img, int(slots[slot]), c, cell, cols)
		for sh in shades.get(slot, []):
			_fill(img, int(sh[0]), Color(clampf(c.r * float(sh[1]), 0.0, 1.0), clampf(c.g * float(sh[2]), 0.0, 1.0),
					clampf(c.b * float(sh[3]), 0.0, 1.0)), cell, cols)
	var tex := ImageTexture.create_from_image(img)
	_palettes[key] = tex
	return tex


static func _fill(img: Image, idx: int, c: Color, cell: int, cols: int) -> void:
	var r := Rect2i((idx % cols) * cell, (idx / cols) * cell, cell, cell)
	if r.end.x <= img.get_width() and r.end.y <= img.get_height():
		img.fill_rect(r, c)
