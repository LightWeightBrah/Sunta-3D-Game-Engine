"""The Chain Blade - the second form of the king's Grave Greatsword - built from the greatsword's own mesh (Blender,
headless). From the repository root:
    python Projects/GraveCrown/Tools/chain_blade_texture.py   (the atlas with the iron and violet-fire patches)
    "C:/Program Files (x86)/Steam/steamapps/common/Blender/blender.exe" --background --factory-startup \
        --python Projects/GraveCrown/Tools/chain_blade_generator.py -- \
        Projects/GraveCrown/res/Models/Characters/GraveKing/grave_greatsword.gltf \
        Projects/GraveCrown/res/Models/Characters/GraveKing \
        Projects/GraveCrown/res/Models/Characters/GraveKing/grave_chain_blade_patches.json [<debug .blend>]
    python Projects/GraveCrown/Tools/glow_maps.py   (grave_chain_blade_emissive.png: the burning cut faces)
The hilt (grip, guard and a stub of the blade) stays as the greatsword's, vertex for vertex, at the same origin; the rest
of the blade is cut along chevrons into 7 shards, each stretched along the blade and slightly tapered (arrowheads that
nest), strung on a chain of iron rings, the cut faces burning violet. Bones: Blade_Grip (the hilt), Whip_1..Whip_7 (one
per shard, with the chain below it; rigid weights) and the leaf Blade_Tip; rest pose straight along +Y (glTF); one
still clip 'Chain_Rest' for the engine's animator. The spring bones ('Whip_') make it a whip."""
import bmesh, bpy, json, math, os, sys
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, PATCHES = os.path.abspath(argv[0]), os.path.abspath(argv[1]), json.load(open(argv[2]))
NAME = "grave_chain_blade"
STUB_TOP = 0.38          # the blade's base stays on the hilt (the grip bone)
BLADE_TIP = 1.435
SHARDS = 7
STRETCH = 1.7            # each shard longer than its piece of the greatsword
REACH = 3.70             # the tip from the grip's origin
TAPER = 0.15             # each shard narrows to (1 - TAPER) of its width at its top: a tooth pointing to the tip
SLOPE = 0.6              # the cuts are chevrons pointing to the tip: the shards nest like arrowheads
OVERLAP = 0.025          # the chain sinks this far into the shards it joins
RING_LONG, RING_WIDE, WIRE = 0.058, 0.032, 0.011

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
source = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
piece_length = (BLADE_TIP - STUB_TOP) / SHARDS
shard_length = piece_length * STRETCH
gap = (REACH - STUB_TOP - SHARDS * shard_length) / SHARDS
print("piece %.4f shard %.4f gap %.4f" % (piece_length, shard_length, gap))


def rect(name):
    """a patch of the atlas in Blender UVs (glTF v flipped)"""
    u0, v0, u1, v1 = PATCHES[name]
    return u0, 1.0 - v1, u1, 1.0 - v0


base = bmesh.new()
base.from_mesh(source.data)
bmesh.ops.remove_doubles(base, verts=base.verts, dist=1e-5)
cap_faces_total = 0


def cut(bm, height, keep_above, slope):
    """Cuts along a chevron, z = height - slope * |x| (a point towards the tip; slope 0: straight across), keeping the
    part above or below it, and closes the cut with a violet-burning cap"""
    global cap_faces_total
    line = lambda co: height - slope * abs(co.x)
    planes = [((0, 0, 1), (0, 0, 0))] if slope == 0 else [((slope, 0, 1), (0, 0, 0)), ((-slope, 0, 1), (0, 0, 0)), ((1, 0, 0), None)]
    for normal, _ in planes:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        co = (0, 0, height) if normal[0] != 1 else (0, 0, 0)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=normal, dist=1e-6)
    gone = [f for f in bm.faces if (f.calc_center_median().z < line(f.calc_center_median())) == keep_above]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    on_line = lambda v: abs(v.co.z - line(v.co)) < 2e-4
    rim = [e for e in bm.edges if e.is_boundary and all(on_line(v) for v in e.verts)]
    # the rim walked as loops and each filled in the blade's cross-section (x, y): a chevron cap is not flat, and a
    # fill in its own best plane spanned the open V across the blade's face
    faces, left = [], set(rim)
    while left:
        edge = left.pop()
        loop = [edge.verts[0], edge.verts[1]]
        while True:
            nxt = [e for e in loop[-1].link_edges if e in left]
            if not nxt:
                break
            left.discard(nxt[0])
            other = nxt[0].other_vert(loop[-1])
            if other == loop[0]:
                break
            loop.append(other)
        # each side of the chevron is flat: filled on its own, in its own plane (along the cut line, across the blade);
        # one fill over both spanned the open V between its arms
        halves = [loop] if slope == 0 else [[v for v in loop if v.co.x * side >= -1e-5] for side in (1, -1)]
        for half, side in zip(halves, (1, -1)):
            along = Vector((side, 0, -slope)).normalized()
            flat = [Vector((v.co.dot(along), v.co.y, 0.0)) for v in half]
            for a, b, c in tessellate_polygon([flat]):
                if (flat[b] - flat[a]).cross(flat[c] - flat[a]).length < 1e-9:
                    continue       # three points along one face of the blade: no area
                try:
                    faces.append(bm.faces.new((half[a], half[b], half[c])))
                except ValueError:
                    pass
    for face in faces:
        face.normal_update()
    wrong = [f for f in faces if (f.normal.z > 0) == keep_above]   # a cap faces away from the kept side
    if wrong:
        bmesh.ops.reverse_faces(bm, faces=wrong)
    uv = bm.loops.layers.uv.active
    u0, v0, u1, v1 = rect("fire")
    for face in faces:
        face.material_index = 0
        for loop in face.loops:
            x, y = loop.vert.co.x, loop.vert.co.y
            loop[uv].uv = (u0 + (x / 0.19 + 0.5) * (u1 - u0), v0 + (y / 0.19 + 0.5) * (v1 - v0))
    cap_faces_total += len(faces)
    open_edges = [e for e in bm.edges if e.is_boundary and all(on_line(v) for v in e.verts)]
    print("cut %.3f %s: rim %d edges, %d cap faces, %d left open" % (height, "above" if keep_above else "below",
                                                                      len(rim), len(faces), len(open_edges)))
    return faces


def to_object(bm, name, group):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.vertex_groups.new(name=group).add(range(len(mesh.vertices)), 1.0, "REPLACE")
    return obj


pieces = []
# the hilt and the stub of the blade: the grip bone
hilt = base.copy()
cut(hilt, STUB_TOP, keep_above=False, slope=SLOPE)
pieces.append(to_object(hilt, "hilt", "Blade_Grip"))
shard_bottoms, shard_tops = [], []
for i in range(SHARDS):
    low, high = STUB_TOP + i * piece_length, STUB_TOP + (i + 1) * piece_length
    shard = base.copy()
    cut(shard, low, keep_above=True, slope=SLOPE)
    if i < SHARDS - 1:
        cut(shard, high, keep_above=False, slope=SLOPE)
    bottom = STUB_TOP + (i + 1) * gap + i * shard_length
    for v in shard.verts:
        t = (v.co.z - low) / piece_length
        if i < SHARDS - 1:
            v.co.x *= 1.0 - TAPER * max(0.0, min(1.0, t)) ** 1.6
        v.co.z = bottom + (v.co.z - low) * STRETCH
    shard_bottoms.append(bottom)
    shard_tops.append(bottom + shard_length if i < SHARDS - 1 else max(v.co.z for v in shard.verts))
    pieces.append(to_object(shard, "shard_%d" % (i + 1), "Whip_%d" % (i + 1)))
print("tip at %.4f" % shard_tops[-1])


def link_mesh(center, across, name, group):
    """one oval iron ring around 'center', in the plane of 'across' and Z"""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    big, small = 12, 6
    side = Vector((0, 0, 1)).cross(across)
    verts = []
    for i in range(big):
        a = 2 * math.pi * i / big
        point = center + across * (RING_WIDE * math.cos(a)) + Vector((0, 0, RING_LONG * math.sin(a)))
        outward = (across * (RING_LONG * math.cos(a)) + Vector((0, 0, RING_WIDE * math.sin(a)))).normalized()
        row = []
        for j in range(small):
            b = 2 * math.pi * j / small
            row.append(bm.verts.new(point + outward * (WIRE * math.cos(b)) + side * (WIRE * math.sin(b))))
        verts.append(row)
    u0, v0, u1, v1 = rect("iron")
    for i in range(big):
        for j in range(small):
            quad = [verts[i][j], verts[(i + 1) % big][j], verts[(i + 1) % big][(j + 1) % small], verts[i][(j + 1) % small]]
            face = bm.faces.new(quad)
            for loop, (di, dj) in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                loop[uv].uv = (u0 + (i + di) / big * (u1 - u0), v0 + (j + dj) / small * (v1 - v0))
    bm.normal_update()
    if sum(f.normal.dot(f.calc_center_median() - center) for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    obj = to_object(bm, name, group)
    return obj


links = 0
tops = [STUB_TOP] + shard_tops[:-1]
for i in range(SHARDS):
    start, end = tops[i] - OVERLAP, shard_bottoms[i] + OVERLAP
    span = end - start
    # odd: the first and last ring lie flat in the blade's plane, inside the shards; close enough to interlock
    most = 2 * RING_LONG - 2 * WIRE - 0.01
    count = 3
    while (span - 2 * RING_LONG) / (count - 1) > most:
        count += 2
    step = (span - 2 * RING_LONG) / max(count - 1, 1)
    for k in range(count):
        across = Vector((1, 0, 0)) if k % 2 == 0 else Vector((0, 1, 0))
        pieces.append(link_mesh(Vector((0, 0, start + RING_LONG + k * step)), across, "link_%d_%d" % (i, k), "Whip_%d" % (i + 1)))
        links += 1
print("links", links, "per gap", count, "step %.4f" % step)

# one mesh, the greatsword's material and the new atlas
material = source.data.materials[0]
image = bpy.data.images.load(os.path.join(OUT, NAME + "_diffuse.png"))
image.name = NAME + "_diffuse"
for node in material.node_tree.nodes:
    if node.type == "TEX_IMAGE":
        node.image = image
material.name = NAME
bpy.ops.object.select_all(action="DESELECT")
for obj in pieces:
    obj.data.materials.clear()
    obj.data.materials.append(material)
    if obj.data.uv_layers:
        obj.data.uv_layers[0].name = "UVMap"
    obj.select_set(True)
bpy.context.view_layer.objects.active = pieces[0]
bpy.ops.object.join()
blade = bpy.context.view_layer.objects.active
blade.name = blade.data.name = NAME
bpy.data.objects.remove(source)
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))

# the bones: the grip, one per shard (its chain below it and the shard), and a leaf at the tip (the last bone's length)
armature_data = bpy.data.armatures.new(NAME + "_rig")
rig = bpy.data.objects.new(NAME + "_rig", armature_data)
bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
grip = armature_data.edit_bones.new("Blade_Grip")
grip.head, grip.tail = (0, 0, 0), (0, 0, STUB_TOP)
parent, joints = grip, [STUB_TOP] + shard_tops
for i in range(SHARDS):
    bone = armature_data.edit_bones.new("Whip_%d" % (i + 1))
    bone.head, bone.tail = (0, 0, joints[i]), (0, 0, joints[i + 1])
    bone.parent, bone.use_connect = parent, True
    parent = bone
tip = armature_data.edit_bones.new("Blade_Tip")
tip.head, tip.tail = (0, 0, joints[-1]), (0, 0, joints[-1] + 0.1)
tip.parent, tip.use_connect = parent, True
bpy.ops.object.mode_set(mode="OBJECT")
blade.parent = rig
modifier = blade.modifiers.new("Armature", "ARMATURE")
modifier.object = rig

# a still clip (the engine's animator needs one to pose the bones; the spring bones do the rest)
action = bpy.data.actions.new("Chain_Rest")
rig.animation_data_create()
rig.animation_data.action = action
for frame in (1, 31):
    for pose_bone in rig.pose.bones:
        pose_bone.rotation_mode = "QUATERNION"
        pose_bone.keyframe_insert("rotation_quaternion", frame=frame)
        pose_bone.keyframe_insert("location", frame=frame)
bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 31

tris = sum(len(p.vertices) - 2 for p in blade.data.polygons)
print("TRIS", tris, "VERTS", len(blade.data.vertices), "CAP FACES", cap_faces_total)
bpy.ops.object.select_all(action="DESELECT")
blade.select_set(True); rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, NAME + ".gltf"), export_format="GLTF_SEPARATE", use_selection=True,
                          export_yup=True, export_apply=False, export_texcoords=True, export_normals=True,
                          export_materials="EXPORT", export_image_format="AUTO", export_skins=True,
                          export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
                          export_optimize_animation_size=False, export_def_bones=False, export_current_frame=False)
if len(argv) > 3:
    bpy.ops.wm.save_as_mainfile(filepath=argv[3])
print("EXPORTED")
