@tool
extends EditorScenePostImport
## Import script of the static models that come with simple versions of themselves for far away ("<part>_far1" and "<part>_far2",
## tools/far.py): turns these into levels of detail of the part itself, so that Godot picks the version by how large the thing is on
## the screen (Settings.apply_graphics: Viewport.mesh_lod_threshold), without any node more. The levels that Godot's own importer
## makes of such a model are of no use (houses are heaps of small boxes) and are left out.

## How large, in metres, the difference between a version and the model counts. On a screen of 1280 x 720 that puts the first version
## at 39 m from the camera and the second at 116 m on Low (3 pixels), at 59 and 174 m on Medium (2) and three times as far as on Low
## on High (1), where nobody can see it any more.
const COUNTS_AS := {"_far1": 0.17, "_far2": 0.505}


func _post_import(scene: Node) -> Object:
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		if not is_instance_valid(node) or String(node.name).contains("_far"):
			continue
		var mi := node as MeshInstance3D
		var levels := {}
		for suffix in COUNTS_AS:
			var other := mi.get_parent().get_node_or_null(NodePath(String(mi.name) + suffix)) as MeshInstance3D
			if other != null:
				levels[COUNTS_AS[suffix]] = other
		if levels.is_empty():
			continue
		mi.mesh = _merged(mi.mesh as ArrayMesh, levels)
		for key in levels:
			var other: Node = levels[key]
			other.get_parent().remove_child(other)
			other.free()
	return scene


## The mesh with the surfaces of its simple versions as levels of detail (level -> MeshInstance3D).
func _merged(mesh: ArrayMesh, levels: Dictionary) -> ArrayMesh:
	var out := ArrayMesh.new()
	var bare := ArrayMesh.new()          # the same with nothing but positions, for shadows and depth
	var keys := levels.keys()
	keys.sort()
	for s in mesh.get_surface_count():
		var mat := mesh.surface_get_material(s)
		var arrays := mesh.surface_get_arrays(s)
		var lods := {}
		for key in keys:
			var far := (levels[key] as MeshInstance3D).mesh as ArrayMesh
			var part := -1
			for k in far.get_surface_count():
				if far.surface_get_name(k) == mesh.surface_get_name(s) \
						or _name(far.surface_get_material(k)) == _name(mat) and _name(mat) != "":
					part = k
			if part < 0:
				lods[key] = PackedInt32Array([0, 0, 0])      # nothing of it shows from there
			elif not _same(mesh, s, far, part):
				lods[key] = _append(arrays, far.surface_get_arrays(part))
		# a level must be smaller than the model: window panes, moved out to the wall, are not. Empty triangles make up for it
		var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		for key in lods:
			while index.size() <= (lods[key] as PackedInt32Array).size():
				index.append_array([0, 0, 0])
		arrays[Mesh.ARRAY_INDEX] = index
		var flags := mesh.surface_get_format(s) & Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], lods, flags)
		out.surface_set_material(s, mat)
		out.surface_set_name(s, mesh.surface_get_name(s))
		_add_bare(bare, arrays, lods, flags)
	out.resource_name = mesh.resource_name
	out.set_meta("far", true)            # (Level.place: its versions keep what matters, those of the importer lose the writing first)
	out.shadow_mesh = bare
	return out


static func _same(a: ArrayMesh, s: int, b: ArrayMesh, k: int) -> bool:
	return a.surface_get_array_len(s) == b.surface_get_array_len(k) \
			and a.surface_get_arrays(s)[Mesh.ARRAY_VERTEX] == b.surface_get_arrays(k)[Mesh.ARRAY_VERTEX]


static func _name(m: Material) -> String:
	return "" if m == null else m.resource_name


## Puts the vertices of `more` behind those of `arrays`; returns its triangles as indices into the whole.
static func _append(arrays: Array, more: Array) -> PackedInt32Array:
	var start := (arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
	var index: PackedInt32Array = more[Mesh.ARRAY_INDEX]
	for i in index.size():
		index[i] += start
	for a in arrays.size():
		if a == Mesh.ARRAY_INDEX or arrays[a] == null:
			continue
		var both = arrays[a]
		both.append_array(more[a])
		arrays[a] = both
	return index


## A surface of the shadow mesh: every place once, whatever the normals and colours there.
static func _add_bare(bare: ArrayMesh, arrays: Array, lods: Dictionary, flags: int) -> void:
	var at := {}
	var places := PackedVector3Array()
	var to := PackedInt32Array()
	for v in (arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array):
		if not at.has(v):
			at[v] = places.size()
			places.append(v)
		to.append(at[v])
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = places
	a[Mesh.ARRAY_INDEX] = _moved(arrays[Mesh.ARRAY_INDEX], to)
	var l := {}
	for key in lods:
		l[key] = _moved(lods[key], to)
	bare.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], l, flags)


static func _moved(index: PackedInt32Array, to: PackedInt32Array) -> PackedInt32Array:
	var out := PackedInt32Array()
	out.resize(index.size())
	for i in index.size():
		out[i] = to[index[i]]
	return out
