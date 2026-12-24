extends RefCounted
## Swaps block-compressed textures for plain ones, in memory only. A graphics card decodes them for free; a machine
## that draws in software (no graphics card, as when the trailer is filmed on a server) spends most of a frame on it.
## The picture stays the same, a 1080p frame takes a third of the time and the game needs about 1.5 GB more memory.

static var _plain := {}       # texture -> its unpacked twin


static func _open(tx):
	if not (tx is Texture2D or tx is TextureLayered) or tx is ViewportTexture:
		return tx
	if _plain.has(tx):
		return _plain[tx]
	var out = tx
	if tx is TextureLayered:
		var ims: Array[Image] = []
		var packed := false
		for i in tx.get_layers():
			var im: Image = tx.get_layer_data(i)
			if im and im.is_compressed():
				packed = true
				im.decompress()
			ims.append(im)
		if packed:
			var a := Texture2DArray.new()
			if a.create_from_images(ims) == OK:
				out = a
	else:
		var im: Image = tx.get_image()
		if im and im.is_compressed():
			im.decompress()
			out = ImageTexture.create_from_image(im)
	_plain[tx] = out
	return out


static func _material(m: Material, seen: Dictionary) -> void:
	if m == null or seen.has(m):
		return
	seen[m] = true
	if m is ShaderMaterial and m.shader:
		for p in m.shader.get_shader_uniform_list():
			var x = m.get_shader_parameter(p.name)
			if x is Texture:
				var y = _open(x)
				if y != x:
					m.set_shader_parameter(p.name, y)
	elif m is BaseMaterial3D:
		for i in BaseMaterial3D.TEXTURE_MAX:
			var x: Texture2D = m.get_texture(i)
			if x:
				var y = _open(x)
				if y != x:
					m.set_texture(i, y)
	_material(m.next_pass, seen)


## Everything that is drawn below `root`. Cheap to call again: what has been unpacked stays so.
static func all(root: Node) -> void:
	var seen := {}
	for g in root.find_children("*", "GeometryInstance3D", true, false):
		_material(g.material_override, seen)
		_material(g.material_overlay, seen)
		var ms: Mesh = null
		if g is MeshInstance3D or g is CPUParticles3D:
			ms = g.mesh
		elif g is MultiMeshInstance3D and g.multimesh:
			ms = g.multimesh.mesh
		if ms == null:
			continue
		for i in ms.get_surface_count():
			_material(ms.surface_get_material(i), seen)
			if g is MeshInstance3D:
				_material(g.get_surface_override_material(i), seen)
	for w in root.find_children("*", "WorldEnvironment", true, false):
		var e: Environment = w.environment
		if e and e.sky:
			_material(e.sky.sky_material, seen)
