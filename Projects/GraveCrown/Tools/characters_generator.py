"""
Generates the characters of Grave Crown from their rigged Meshy models (Tools/Blender/Generated/GraveCrown), with their
weapons and Mixamo animations retargeted onto them - the same machinery as Scrap Souls' enemies (enemies_generator.py)

Run from the repository root:
    blender --background --factory-startup --python Projects/GraveCrown/Tools/characters_generator.py -- --out Projects/GraveCrown/res/Models/Characters
    (--only grave_king, --preview <folder>, --hands <folder> for close-ups of the fists)
    then: python Projects/GraveCrown/Tools/glow_maps.py   (the glowing parts of the textures)

Where they come from: the A-pose concepts in Tools/Blender/Concepts/ThirdGame/Variants (picked by the user), Meshy Image
to 3D and Rigging (all in Tools/Blender/Generated/meshy_log.json). Mixamo animation packs are downloaded by hand into
Tools/Blender/Mixamo (not in the repository: their license allows only the characters with the motion baked in)
"""

import dataclasses
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Tools", "Blender"))
sys.path.insert(0, BLENDER)

import enemies_generator  # noqa: E402
import finish_character  # noqa: E402
from enemies_generator import Enemy, Weapon, TWO_HANDED, ONE_HANDED  # noqa: E402
import motion_retarget  # noqa: E402
import root_motion  # noqa: E402
from motion_retarget import MotionClip  # noqa: E402

# The models of this game live in their own folder
enemies_generator.ENEMIES_FOLDER = os.path.join(BLENDER, "Generated", "GraveCrown")
# The blows, rolls and dodges carry the character by root motion (root_motion.py: <name>_root.json beside each model)
root_motion.ENABLED = True

import character_from_mesh  # noqa: E402

# The knights' capes (the user, 2026-12-05: "the enemy knights' capes mix with the bones / armor"). The shared
# add_cloth_bones gives the cape chain every vertex far enough behind the spine below the chest - on these Meshy knights
# that was ~45% of the mesh: the backs of the arms, of the thighs, the calves and the boots' greaves went with the cape
# and tore off the limbs in every stride and blow. Here the chains are made the same way, but a vertex goes to them only
# if it is cloth: outside the limbs' armor (capsules around the arm and leg bones, their radii measured on the limbs'
# own front and sides); the share is blurred over the mesh so the cloth's edge has no seam. Where Meshy welded the cape
# to the legs' sides, the strip between them blends from the leg to the cape over ~10 cm instead of tearing
_shared_cloth_bones = character_from_mesh.add_cloth_bones


def _smooth(value, low, high):
    t = min(max((value - low) / max(high - low, 1e-6), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def _neighbours(mesh):
    """Each vertex's neighbours, the vertices glTF split along UV seams joined (by position)"""
    import bmesh
    from mathutils import kdtree
    vertices = mesh.data.vertices
    tree = kdtree.KDTree(len(vertices))
    for vertex in vertices:
        tree.insert(vertex.co, vertex.index)
    tree.balance()
    same = list(range(len(vertices)))
    for vertex in vertices:
        for _, other, _ in tree.find_range(vertex.co, 1e-5):
            same[vertex.index] = min(same[vertex.index], other)
    links = [set() for _ in vertices]
    for edge in mesh.data.edges:
        a, b = (same[i] for i in edge.vertices)
        links[a].add(b)
        links[b].add(a)
    return same, links


def _in_hues(hue, hues):
    low, high = hues
    return low <= hue <= high if low <= high else (hue >= low or hue <= high)


def _paint_faces(image, pixels, uv_layer, faces, hues):
    """The texels under 'faces' (their UV triangles) painted the texture's own armor color: the median of the texels
    that are not of the cloth's hues. The image is changed in place (make_engine_textures reads it after)"""
    import colorsys
    import numpy
    height, width = pixels.shape[:2]
    sample = pixels[::16, ::16, :3].reshape(-1, 3)
    keep = [p for p in sample if p.max() > 0.02 and not (_in_hues(colorsys.rgb_to_hsv(*map(float, p))[0], hues)
                                                          and colorsys.rgb_to_hsv(*map(float, p))[1] > 0.2)]
    armor = numpy.median(numpy.array(keep), axis=0) if keep else numpy.array([0.04, 0.04, 0.045])
    for face in faces:
        uvs = [(loop[uv_layer].uv.x % 1.0 * width, loop[uv_layer].uv.y % 1.0 * height) for loop in face.loops]
        for k in range(1, len(uvs) - 1):
            (x0, y0), (x1, y1), (x2, y2) = uvs[0], uvs[k], uvs[k + 1]
            left, right = int(max(min(x0, x1, x2) - 1, 0)), int(min(max(x0, x1, x2) + 2, width))
            bottom, up = int(max(min(y0, y1, y2) - 1, 0)), int(min(max(y0, y1, y2) + 2, height))
            if right <= left or up <= bottom:
                continue
            xs, ys = numpy.meshgrid(numpy.arange(left, right) + 0.5, numpy.arange(bottom, up) + 0.5)
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-9:
                continue
            a = ((x1 - xs) * (y2 - ys) - (x2 - xs) * (y1 - ys)) / area
            b = ((x2 - xs) * (y0 - ys) - (x0 - xs) * (y2 - ys)) / area
            c = 1.0 - a - b
            # (a texel's margin round the triangle, so no red line stays at its edges)
            inside = (a > -0.08) & (b > -0.08) & (c > -0.08)
            pixels[bottom:up, left:right, :3][inside] = armor
    image.pixels.foreach_set(pixels.ravel())


def _vertex_cloth_color(mesh, hues):
    """Each vertex's share of its corners whose texel is of the cloth's hues (0..1), or None without a texture"""
    import colorsys
    material = mesh.data.materials[0] if mesh.data.materials else None
    image = character_from_mesh.find_texture(material, "Base Color") if material and material.use_nodes else None
    uv_layer = mesh.data.uv_layers.active
    if image is None or uv_layer is None:
        return None
    pixels = character_from_mesh.image_pixels(image)
    height, width = pixels.shape[:2]
    total = [0.0] * len(mesh.data.vertices)
    count = [0] * len(mesh.data.vertices)
    for loop in mesh.data.loops:
        u, v = uv_layer.data[loop.index].uv
        r, g, b = pixels[min(max(int((v % 1.0) * height), 0), height - 1), min(max(int((u % 1.0) * width), 0), width - 1), :3]
        hue, sat, value = colorsys.rgb_to_hsv(float(r), float(g), float(b))
        total[loop.vertex_index] += 1.0 if _in_hues(hue, hues) and sat > 0.35 and value > 0.04 else 0.0
        count[loop.vertex_index] += 1
    return [t / c if c else 0.0 for t, c in zip(total, count)]


def _split_cape_from_legs(mesh, cloth, loin, top, fade, hues, behind_y):
    """Meshy welded the hollow knight's cape to the sides of its legs: a kicked-back leg dragged the cape round it like
    a sack. Below 'top' the faces that are mostly cloth are cut off the rest along the weld (their vertices doubled),
    the cape's side becoming wholly cloth and the leg's side wholly leg (eased in over 'fade' below 'top', where
    nothing is cut). Returns the cloth and loin shares of the new vertices"""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bm.verts.ensure_lookup_table()
    cloth_layer = bm.verts.layers.float.new("cloth_share")
    loin_layer = bm.verts.layers.float.new("loin_share")
    for vertex in bm.verts:
        vertex[cloth_layer] = cloth[vertex.index]
        vertex[loin_layer] = loin[vertex.index]

    # (the second round: the strip of the weld left on the leg was the cape's red - a red band along the kicked-back
    # leg: a face of the cloth's color goes with the cape though it lies near the leg; the steel is grey)
    import colorsys
    material = mesh.data.materials[0] if mesh.data.materials else None
    image = character_from_mesh.find_texture(material, "Base Color") if material and material.use_nodes else None
    pixels = character_from_mesh.image_pixels(image) if image else None
    uv_layer = bm.loops.layers.uv.active

    def cloth_color(face, least_saturation=0.35):
        if pixels is None or uv_layer is None:
            return False
        u = sum(loop[uv_layer].uv.x for loop in face.loops) / len(face.loops)
        v = sum(loop[uv_layer].uv.y for loop in face.loops) / len(face.loops)
        height, width = pixels.shape[:2]
        r, g, b = pixels[min(max(int((v % 1.0) * height), 0), height - 1), min(max(int((u % 1.0) * width), 0), width - 1), :3]
        hue, sat, value = colorsys.rgb_to_hsv(float(r), float(g), float(b))
        return _in_hues(hue, hues) and sat > least_saturation and value > 0.04

    def share(face):
        return sum(v[cloth_layer] for v in face.verts) / len(face.verts)

    cape_faces = {face for face in bm.faces
                  if share(face) >= 0.5 or (share(face) >= 0.05 and max(v.co.z for v in face.verts) < top
                                            and cloth_color(face))}

    def is_cape(face):
        return face in cape_faces

    # (the third review: a thin red strip stayed on the back of the kicked-back thigh and shin - Meshy painted the
    # cape's color on the legs' backs where they were welded: those texels painted the armor's color)
    def loose_color(face):
        return cloth_color(face, 0.2)

    strip = [face for face in bm.faces if face not in cape_faces and max(v.co.z for v in face.verts) < top
             and face.calc_center_median().y < behind_y and loose_color(face)]
    if strip and pixels is not None:
        _paint_faces(image, pixels, uv_layer, strip, hues)
    print("CAPE_STRIP_PAINTED {} faces".format(len(strip)))

    cut = [edge for edge in bm.edges if len(edge.link_faces) >= 2 and max(v.co.z for v in edge.verts) < top
           and len({is_cape(face) for face in edge.link_faces}) == 2]
    bmesh.ops.split_edges(bm, edges=cut)
    side = {}
    for face in bm.faces:
        cape_face = is_cape(face)
        for vertex in face.verts:
            side[vertex.index] = side.get(vertex.index, False) or cape_face
    for vertex in bm.verts:
        ramp = _smooth(top - vertex.co.z, 0.0, fade)
        share = vertex[cloth_layer]
        vertex[cloth_layer] = share + ((1.0 if side.get(vertex.index) else 0.0) - share) * ramp
    bm.to_mesh(mesh.data)
    new_cloth = [v[cloth_layer] for v in bm.verts]
    new_loin = [v[loin_layer] for v in bm.verts]
    bm.free()
    mesh.data.update()
    print("CAPE_SPLIT {} edges cut, {} vertices now".format(len(cut), len(mesh.data.vertices)))
    return new_cloth, new_loin


# Whose cape is cut off its legs (set for each character as it is made, see make_enemy below)
# (name -> the cloth's hues, 0..1 round the color wheel: the hollow knight's red, the court knight's violet - the
# rusty steel is orange-brown)
SPLIT_CAPE = {"hollow_knight": (0.93, 0.03), "court_knight": (0.68, 0.93)}
_split_cape_now = None
_making = None
# Whose cape is drawn back from the front of the body (see knight_cloth_bones)
# (left, right): from what angle off the middle of the back the cape's cloth is drawn in, on each side (it ends ~13-15
# degrees further); the sword side narrower, so a raised sword arm is not behind a broadside of cape
PULL_BACK_CAPE = {"court_knight": (50.0, 30.0), "hollow_knight": (50.0, 30.0)}
_shared_make_enemy = enemies_generator.make_enemy


def _make_enemy(enemy, arguments):
    global _split_cape_now, _making
    _split_cape_now = SPLIT_CAPE.get(enemy.name)
    _making = enemy.name
    return _shared_make_enemy(enemy, arguments)


enemies_generator.make_enemy = _make_enemy


def knight_cloth_bones(armature, mesh, cape_bones=3, loin_bones=2):
    bones = armature.data.bones
    vertices = mesh.data.vertices
    groups = mesh.vertex_groups
    # The skin as it was (the shared function's weighting is undone: only its chains of bones are kept)
    before = [[(slot.group, slot.weight) for slot in vertex.groups] for vertex in vertices]
    _shared_cloth_bones(armature, mesh, cape_bones, loin_bones)
    for vertex in vertices:
        for slot in list(vertex.groups):
            groups[slot.group].remove([vertex.index])
    for index, slots in enumerate(before):
        for group, weight in slots:
            groups[group].add([index], weight, "REPLACE")
    name_of = {group.index: group.name for group in groups}

    hips, chest = bones["Hips"].head_local.copy(), bones["Chest"].head_local.copy()
    scale = chest.z - hips.z
    half = (abs(bones["Thigh_L"].head_local.x - hips.x) + abs(bones["Thigh_R"].head_local.x - hips.x)) * 0.5

    # The limbs: a capsule along each bone, its radius how far the limb's own vertices lie from it in front and at the
    # sides (80%: the cape is behind, a loincloth or a plate's flare is not the limb; Meshy's shin bones run near the
    # shin's front, so a front-only measure was half the leg)
    limb_chains = [("UpperArm_L", "LowerArm_L", "Hand_L"), ("UpperArm_R", "LowerArm_R", "Hand_R"),
                   ("Thigh_L", "Shin_L", "Foot_L"), ("Thigh_R", "Shin_R", "Foot_R")]
    segments = []
    for chain in limb_chains:
        for name in chain:
            if name in bones:
                bone = bones[name]
                segments.append((name, bone.head_local.copy(), bone.tail_local.copy(), name.startswith(("Thigh", "Shin", "Foot"))))

    def closest(co, head, tail):
        axis = tail - head
        along = min(max((co - head).dot(axis) / max(axis.dot(axis), 1e-9), 0.0), 1.0)
        return head + axis * along

    reach = {name: [] for name, _, _, _ in segments}
    behind = {name: [] for name, _, _, _ in segments}
    for index, slots in enumerate(before):
        if not slots:
            continue
        top = name_of[max(slots, key=lambda slot: slot[1])[0]]
        for name, head, tail, _ in segments:
            if name == top:
                co = vertices[index].co
                away = co - closest(co, head, tail)
                if away.length > 1e-6:
                    (reach if away.y >= -0.5 * away.length else behind)[name].append(away.length)
    radius, back_radius = {}, {}
    for name, distances in reach.items():
        distances.sort()
        radius[name] = distances[int(len(distances) * 0.8)] if distances else 0.08 * scale / 0.4
        # The calves and the heels stand out behind the shin and the foot bones (the ankle is the foot's head): their
        # own reach behind, the cape hanging further back left out
        near = sorted(d for d in behind[name] if d < 1.6 * radius[name])
        back_radius[name] = max(radius[name], near[int(len(near) * 0.9)]) if name.startswith(("Shin", "Foot")) and near else radius[name]
    print("LIMB_RADII", {name: (round(radius[name], 3), round(back_radius[name], 3)) for name in radius})

    band = 0.1 * scale / 0.4  # (meters at the knight's size: the cloth's share rises over this beyond the armor)

    def outside(co, legs_only=False):
        gaps = []
        for name, head, tail, is_leg in segments:
            if is_leg or not legs_only:
                away = co - closest(co, head, tail)
                length = away.length
                back = min(max(-away.y / length, 0.0), 1.0) if length > 1e-6 else 0.0
                gaps.append(length - (radius[name] + (back_radius[name] - radius[name]) * back))
        return min(gaps, default=1.0)

    same, links = _neighbours(mesh)

    def blurred(values, rounds):
        # over the welded mesh, vertices split by seams kept equal
        values = list(values)
        for index in range(len(values)):
            values[index] = values[same[index]] if same[index] != index else values[index]
        for _ in range(rounds):
            nxt = list(values)
            for index, near in enumerate(links):
                if near and same[index] == index:
                    nxt[index] = 0.5 * values[index] + 0.5 * sum(values[k] for k in near) / len(near)
            values = [nxt[same[index]] for index in range(len(values))]
        return values

    # (the second review: the cape slid off the shoulders in a quick cut - its top ~27% is pinned to the spine, no swing:
    # the chain takes the cloth only below that, fully a little lower)
    low = min(vertex.co.z for vertex in vertices)
    pin = chest.z - 0.27 * (chest.z - low)

    def behind_share(co):
        return _smooth(chest.y - co.y, 0.12 * scale, 0.26 * scale)

    def cape_share(co):
        return 1.0 - _smooth(co.z, pin - 0.25 * scale, pin)

    # The cloth's own weights: the spine bone at its height (not the Meshy rig's shoulders, arms or thighs)
    spine = [(bones[name].head_local.z, name) for name in ("Hips", "Spine02", "Spine", "Chest") if name in bones]
    spine.sort()

    def spine_weights(z):
        if z <= spine[0][0]:
            return [(spine[0][1], 1.0)]
        for (z0, n0), (z1, n1) in zip(spine, spine[1:]):
            if z <= z1:
                t = (z - z0) / max(z1 - z0, 1e-6)
                return [(n0, 1.0 - t), (n1, t)]
        return [(spine[-1][1], 1.0)]

    def loin_share(co):
        return ((1.0 - _smooth(abs(co.x - hips.x) / max(half, 1e-4), 0.35, 0.8))
                * _smooth(co.y - hips.y, 0.06 * scale, 0.14 * scale)
                * (1.0 - _smooth(co.z, hips.z - 0.2 * scale, hips.z - 0.02 * scale)))

    cloth_raw, loin_raw = [], []
    for index, vertex in enumerate(vertices):
        co = vertex.co
        # (over the shoulder blades the cape lies on the plates: the rig's weights, the shoulders still lift them)
        cloth_raw.append(behind_share(co) * _smooth(outside(co), 0.0, band)
                         * (1.0 - _smooth(co.z, chest.z - 0.15 * scale, chest.z + 0.05 * scale)))
        loin_raw.append(loin_share(co) * _smooth(outside(co, legs_only=True), 0.0, band))
    # (the third review: the court knight's cape panels hang down the sides of the body, beside the arms and the
    # thighs, where the limbs' capsules kept the rig's weights - in a cut the left one swung with the arm round to the
    # front of the torso and the thigh: the cloth's color, at the sides or behind, below the shoulders, is cloth)
    colors = _vertex_cloth_color(mesh, _split_cape_now) if _split_cape_now else None
    if colors:
        colors = blurred(colors, 1)
        for index, vertex in enumerate(vertices):
            co = vertex.co
            side_share = (colors[index] * (1.0 - _smooth(co.y, chest.y + 0.0 * scale, chest.y + 0.08 * scale))
                          * (1.0 - _smooth(co.z, chest.z - 0.15 * scale, chest.z + 0.05 * scale))
                          * _smooth(abs(co.x - hips.x), half * 0.9, half * 1.3))
            cloth_raw[index] = max(cloth_raw[index], side_share)
        # (the fourth review: still a purple panel down the front of the chest and the thigh - the cape wraps round
        # the sides to the front: its cloth drawn back round the body to within ~65 degrees of the back; the fifth: in
        # the light cut the chest turns ~40 degrees and the sword arm goes up and back - from the sword side the whole
        # knight was a sheet of cape: on that side only to ~42 degrees)
        import math
        center_x, center_y = hips.x, chest.y
        right_sign = 1.0 if bones["UpperArm_R"].head_local.x > hips.x else -1.0
        pulled = 0
        for index, vertex in enumerate(vertices if _making in PULL_BACK_CAPE else ()):
            co = vertex.co
            # (from the hips up only: below them the cape hides the backs of the legs, which Meshy never modelled)
            share = colors[index] * _smooth(co.z, hips.z - 0.1 * scale, hips.z + 0.1 * scale)
            if share <= 0.01:
                continue
            dx, dy = co.x - center_x, co.y - center_y
            angle = math.degrees(math.atan2(abs(dx), -dy))
            start = PULL_BACK_CAPE[_making][1 if dx * right_sign > 0.0 else 0]
            if angle <= start or angle >= 140.0:
                continue
            reach = 12.0 if start < 45.0 else 15.0
            wanted = start + reach * (1.0 - math.exp(-(angle - start) / reach))
            turned = math.radians(angle + (wanted - angle) * share)
            radius = math.hypot(dx, dy)
            co.x = center_x + math.copysign(radius * math.sin(turned), dx)
            co.y = center_y - radius * math.cos(turned)
            pulled += 1
        if _making in PULL_BACK_CAPE:
            print("CAPE_PULLED_BACK", pulled, "vertices")
    cloth = blurred(cloth_raw, 2)
    loin = blurred(loin_raw, 2)
    if _split_cape_now:
        cloth, loin = _split_cape_from_legs(mesh, cloth, loin, hips.z - 0.05 * scale, 0.25 * scale, _split_cape_now, hips.y)
        vertices = mesh.data.vertices
    cape = [c * cape_share(vertices[index].co) for index, c in enumerate(cloth)]

    # The cloth goes from the rig's weights to the spine's, as much as it is cloth (the strip welded to a leg blends)
    spine_groups = {name: groups.get(name) or groups.new(name=name) for _, name in spine}
    for index, share in enumerate(cloth):
        if share <= 0.01:
            continue
        vertex = vertices[index]
        for slot in vertex.groups:
            slot.weight *= 1.0 - share
        for name, weight in spine_weights(vertex.co.z):
            if weight > 0.0:
                spine_groups[name].add([index], share * weight, "ADD")
    print("CAPE_ON_SPINE {} vertices".format(sum(1 for share in cloth if share > 0.01)))

    def chain_weights(prefix, shares):
        names = sorted((g.name for g in groups if g.name.startswith(prefix + "_")), key=lambda n: int(n.split("_")[-1]))
        if not names:
            return 0
        top, bottom = bones[names[0]].head_local, bones[names[-1]].tail_local
        moved = 0
        for index, share in enumerate(shares):
            if share <= 0.01:
                continue
            vertex = vertices[index]
            for slot in vertex.groups:
                slot.weight *= 1.0 - share
            t = min(max((top.z - vertex.co.z) / max(top.z - bottom.z, 1e-4), 0.0), 1.0) * len(names)
            first = min(int(t), len(names) - 1)
            second = min(first + 1, len(names) - 1)
            blend = min(max(t - first, 0.0), 1.0) if second != first else 0.0
            groups[names[first]].add([index], share * (1.0 - blend), "ADD")
            if blend > 0.0:
                groups[names[second]].add([index], share * blend, "ADD")
            moved += 1
        return moved

    print("CAPE_BONES {} vertices (of {})".format(chain_weights("Cape", cape), len(vertices)))
    print("LOIN_BONES {} vertices".format(chain_weights("Loin", loin)))


# (only this generator's knights have cloth bones made by enemies_generator.make_enemy; the king is finished apart)
character_from_mesh.add_cloth_bones = knight_cloth_bones

GREAT_SWORD = "Mixamo/GreatSword/great sword "

# The dead king: Mixamo's Auto-Rigger rigged him (2026-11-27; Meshy's rig twisted his shoulders and wrists in every
# blow), and every clip is Mixamo's own for that skeleton - the Great Sword Pack's moves, a roll and a dodge, the bonfire
# and the flask - exported for it (Tools/Blender/Mixamo/GraveKing/, not in the repository). A block is the great sword
# held across (no shield: the posture takes the blows), the parry a short beat of it


def king(name, first_frame=None, last_frame=None, **settings):
    """A clip Mixamo exported for the king's own skeleton"""
    return MotionClip("Mixamo/GraveKing/{}.fbx".format(name), first_frame, last_frame, rig=motion_retarget.MIXAMO_NATIVE, **settings)


KING = {
    "Idle":           king("GS_Idle"),
    "Walk":           king("GS_Walk"),
    "Run":            king("GS_Run"),
    "Walk_Back":      king("GS_Walk_Back"),
    "Strafe_Left":    king("GS_Strafe_Left"),
    "Strafe_Right":   king("GS_Strafe_Right"),
    # Only blows that never whirl round (the pack's power slash, combo, high spin and jump attack turn the body 360-730
    # degrees: taken out by clip_finish.unspin, the arms swung through motions nobody made and the user found every
    # blow "strange"). The light combo opens with the first two cuts of one two-handed combo (blade speed peaks at
    # its frames ~18 and ~40), each its own clip
    # (an independent review: the combo's cuts, cut out of one long combo, ended with both arms over the head and
    # the trunk turned 90 degrees away - each now a whole cut of the great sword pack that ends back in guard, facing
    # the enemy: the diagonal cut from above, then the level sweep; moveset_lab: no blade in the body, the left fist
    # on the grip)
    # (the user, 2026-12-04: the heavy chop reads well, every light cut "very strange" - slash (4) hid its cut and
    # ended with the blade behind the shoulder, "attack" never cut in front of him: the light combo is made like the
    # heavy, short clean cuts in front of him from guard back to guard - the diagonal cut down across the body, then
    # the chop, quicker than the heavy's)
    # (the user, 2026-12-04 evening: attacking with the left button "he starts to levitate a little" - slash.fbx opens
    # with a hop, a knee high and both feet off the ground: the stable outward cut, a diagonal cut from guard with the
    # feet planted; no blow lifts the hips above the stance any more: hips_rise_limit)
    # (an independent animation audit, 2026-12-05: the stable outward cut missed a foe at any distance - its blade
    # arced out to the right and behind in the hit window - with a double wind-up and a deep squat: a short diagonal
    # cut keyed by hand over his guard (keyed_moves.diagonal_cut), from the right shoulder down through the foe's
    # middle, the front foot stepping 0.35 m in)
    "Attack_Light_1": king("GS_Idle", 0, 33),
    "Attack_Light_2": king("GS_Downward_Slash", speed=1.3, hips_rise_limit=0.03),
    # (the combo's third cut swings his shoulders round ~240 degrees, the pack's GS_Hilt is a pommel jab, not a
    # cut: the low sweeping cut, quicker than the heavy follow-up that also uses it)
    # (the second review of his clips: the sweep crossed the foe's left at 1.2 m, the hilt on his shoulder - turned
    # 25 degrees to the right so it crosses the centreline further out, at ~1.5 m)
    "Attack_Light_3": king("GS_Low_Slash", speed=1.1, hips_rise_limit=0.03, turn_degrees=-25.0),
    # (the fourth review: the power slash "ends raised, a pose, not an impact" - the heavy and the riposte chop down
    # into the ground in front of him)
    "Attack_Heavy":   king("GS_Downward_Slash", speed=0.8, hips_rise_limit=0.03),
    # (the third review, 2026-12-04: "slash (3)" is the very motion Mixamo exported as GS_Low_Slash - the light combo's
    # third cut again: the pack's raised cut down across the body; the running blow a leap into a chop, not the heavy)
    # (the heavy follow-up a wide level swing with the feet planted, not slash.fbx's hop; the running blow - Shift with
    # the left button, which "doesn't fit at all", the user, 2026-12-04: a leap with the sword over the head - a lunging
    # thrust carried by the run)
    # (the audit, 2026-12-05: the level swing lasted 4.3 s, two of them standing square to the camera with the
    # sword across the shoulders: an overhead two-handed chop keyed by hand, 1.8 s, chest to the foe all through -
    # keyed_moves.overhead_chop; the library's chops whirl round, hop, or swing an axe in one hand)
    "Attack_Heavy_2": king("GS_Idle", 0, 54),
    # (the audit: the thrust passed at head height, carried him only ~0.45 m out of a 5 m/s run, and the recovery
    # swung twice more - a running thrust keyed by hand: two quick steps and a lunge, the blade driven in at the chest,
    # ~1.9 m along the ground, one return to guard: keyed_moves.running_thrust, 1.2 s)
    "Attack_Running": king("GS_Idle", 0, 36),
    # (the fourth review: the riposte was the heavy chop again - a thrust through the staggered foe, the left hand
    # off the grip as it drives the blade in)
    # (the audit, 2026-12-05: its step-in closed to 1.06 m between the bodies and the blade crossed the chest sideways
    # - a two-handed thrust keyed by hand, straight in from the front at the chest: keyed_moves.thrust, 1.8 s)
    "Riposte":        king("GS_Idle", 0, 54),
    # (the audit, 2026-12-05: the roll dived 0.5 m through the air upside down and ended 0.12 m above his stance - a
    # roll from standing kept on the ground every frame (keyed_moves.grounded: the shoulder, back and hips touch down
    # in turn, the hips never above the Idle's), the heavy-armoured "fat" roll, eased into his guard at the end)
    # (the second review of his clips: still a head-first dive, both feet off the ground, the hips popping 0.3 m in a
    # frame and the blade stuck into the ground - a shoulder roll keyed by hand over his guard (keyed_moves.keyed_roll):
    # a crouch, the right shoulder down, curled up over the back, on his feet in a crouch by 0.7 s and up into the
    # stance; the sword along the roll's axis, the tip back and out, so it never sweeps the ground)
    "Roll":           king("GS_Idle", 0, 30),
    # (the review of the moves in a fight, 2026-12-04: 2.2 s and 4 m, standing still a while before and after a
    # skipping hop - its push-off and landing only, quicker)
    # (the audit, 2026-12-05: still a leap with a hip-high kick, the trunk turned 60 degrees away - a low dodge back
    # on both feet, facing the foe, the hips never above his stance)
    "Backstep":       MotionClip("Mixamo/Standing Dodge Backward.fbx", speed=1.5, hips_rise_limit=0.0),
    # The guard is his own stance with the blade brought across the front of the chest (the pack's block crouched
    # deep and side-on with the blade over the head: in the game he turned his back to the enemy, and the parry,
    # the first frames of raising that guard, showed nothing - the user found both "very strange", 2026-12-02): the
    # block holds it, a blow taken on it knocks the trunk back, the parry snaps the blade across and back
    "Block":          king("GS_Idle", 0, 30),
    "Block_Impact":   king("GS_Idle", 0, 20),
    "Parry":          king("GS_Idle", 0, 12),
    "Hit":            king("GS_Unblocked_Impact"),
    # (the review of the enemies' round 6: thrown back by the giant's shockwave he slid back in his flinch, bent forward
    # toward it, the feet never stepping - thrown back keyed by hand over his guard (keyed_moves.thrown_back): the chest
    # snapped back, two stumbling steps over 0.65 m (its root curve: the engine stretches it to the throw), into guard)
    "Knockback":      king("GS_Idle", 0, 36),
    "Parried":        king("GS_Head_Impact", speed=0.6),
    "Death":          king("Death_Forward"),
    "Rest":           king("Campfire", 50, 110, speed=1.2),
    # (run rise_arms.py after this generator: it keys the arms of this clip again)
    "Stand_Up":       king("Campfire", 188, 238, speed=1.3),
    "Drink":          king("Drinking", 60, 180, speed=1.6),
    "Taunt":          king("GS_Power_Up"),
    # The chain on his wrist (C), keyed by hand over his guard (keyed_moves.tether_cast): the cast, on the upper body
    # (0.67 s) - the left fist off the haft, cocked by the ear, whipped forward at chest height (the chain let go from
    # the open hand ~0.2 s in), back onto the haft, the sword up in the right fist all through; and the zip, on the
    # whole body (1.1 s) as the chain hooks a foe too heavy to drag and pulls him to it - pitched forward off his feet
    # along the chain, the left arm out holding it, the sword cocked over the right shoulder, then landing deep into a
    # crouched guard (the engine carries him: no root travel)
    "Tether_Throw":   king("GS_Idle", 0, 20),
    "Tether_Zip":     king("GS_Idle", 0, 33),
    # The greatsword's first sword skill, Sovereign's Arc (plan item 25: one press, three heavy cuts in a flowing chain,
    # each from guard back to guard, the next begun at the last one's cancel point), and the weapon's change of form
    # (itself a blow): keyed by hand over his guard and passing through their keys at speed (keyed_moves.arc_rising,
    # arc_cleave, arc_finisher, weapon_whirl) - a rising diagonal cut out of the tail guard, a level cleave out of a
    # cocked guard over the right shoulder with the hips unwinding round, an overhead chop that ends planted, and the
    # blade snapped out to the side, whipped round through the front and over the head into guard
    "Skill_Arc_1":    king("GS_Idle", 0, 30),
    "Skill_Arc_2":    king("GS_Idle", 0, 33),
    "Skill_Arc_3":    king("GS_Idle", 0, 45),
    "Weapon_Transform": king("GS_Idle", 0, 36),
    # The skills the weapon drinks from the bosses (plan item 25), keyed by hand over his guard and passing through
    # their keys at speed: the chain blade's Grave Whirl (keyed_moves.grave_whirl, 2.2 s) - a low wind-up wound round to
    # the right, one whole turn to the left over the front foot with the whip flown out level (the back foot
    # stepping round in four steps), a hard stop and a heavy heave back over the head into guard; and the great sword's
    # Crownfall (keyed_moves.crownfall, 2.3 s) - a coiled crouch, a leap 1.5 m forward with the blade high over the head,
    # one two-handed slam into the ground ahead and a long planted beat before he rises
    "Skill_GraveWhirl": king("GS_Idle", 0, 78),
    "Skill_Crownfall":  king("GS_Idle", 0, 69),
    # The Chain Blade's own blows (plan item 25; keyed_moves.chain_sweep, chain_backhand, chain_crack, chain_lash): lashes
    # of a 4 m whip - quicker than the great sword's cuts - a flat sweep to the left, a backhand to the right, an
    # overhead crack down in front, and the heavy: a long wind-up over the shoulder and a lash straight ahead
    "Chain_Light_1": king("GS_Idle", 0, 30),
    "Chain_Light_2": king("GS_Idle", 0, 30),
    "Chain_Light_3": king("GS_Idle", 0, 36),
    "Chain_Heavy":   king("GS_Idle", 0, 54),
    # In the saddle (Mesh2Motion's riding clips, CC0; baked by bake_mount_clips.py): the sword in the right fist, the
    # left hand on the reins
    "Ride_Idle":      MotionClip("Mesh2Motion/human/Mount_Idle.glb", rig=motion_retarget.QUATERNIUS, action="Mount_Idle"),
    "Ride_Walk":      MotionClip("Mesh2Motion/human/Mount_Walk.glb", rig=motion_retarget.QUATERNIUS, action="Mount_Walk"),
    "Ride_Gallop":    MotionClip("Mesh2Motion/human/Mount_Gallop.glb", rig=motion_retarget.QUATERNIUS, action="Mount_Gallop"),
    # Cuts from the saddle (QA 2026-12-14: the rider was a sitting duck; the engine swings the one to the side of the
    # nearest foe): keyed by hand over the riding pose (keyed_moves.saddle_cut, 1.2 s) - the seat and the legs kept as
    # Ride_Idle has them, the trunk leaning out over the flank, the sword in the right fist alone sweeping down through
    # a man standing beside the horse, the left hand on the reins; the left one a backhand across the body
    "Ride_Attack_L":  MotionClip("Mesh2Motion/human/Mount_Idle.glb", 0, 36, rig=motion_retarget.QUATERNIUS, action="Mount_Idle"),
    "Ride_Attack_R":  MotionClip("Mesh2Motion/human/Mount_Idle.glb", 0, 36, rig=motion_retarget.QUATERNIUS, action="Mount_Idle"),
    # Stealth (plan item 27): crouched on Left Ctrl - Mixamo's sneaking crouch and crouched walk (Pro Magic pack, made
    # without a weapon), stood off their tiptoes onto flat feet with the hips brought down to a low crouch, the walk
    # re-strided, the great sword in a low guard at the right hip (keyed_moves.crouch); and the deathblow from stealth,
    # keyed by hand (keyed_moves.stealth_thrust, 1.9 s): from 1.6 m behind, out of the low guard, a silent step in with the
    # blade drawn back at the hip, one lunging two-handed drive into the unaware foe's back, borne down with him as he
    # dies, drawn straight back out along its line with a step back, up into guard once he is down
    "Crouch_Idle":    MotionClip("Mixamo/ProMagic/Crouch Idle.fbx"),
    "Crouch_Walk":    MotionClip("Mixamo/ProMagic/Crouch Walk Forward.fbx"),
    "Attack_Stealth": king("GS_Idle", 0, 57),
}
# Climbing (plan item 28: the Earth Titan's walls, ledges and chains; the engine's ClimbSystem moves him along the surface
# and stows the great sword on his back, so every clip is in place, the wall or rope ahead of him, both hands on it).
# Mixamo's climbing mocap could not be fetched (the Mixamo session in the browser was signed out, 2026-12-16), and
# Quaternius' climbing clips (Mesh2Motion, CC0) put the knees and feet 20-47 cm through the wall once retargeted onto the
# king: every climb clip is keyed by hand (keyed_moves.climb, IK against the hold - hands pinned on it, feet on the face,
# limbs on a hold sliding back at the loop's speed). The source below only gives each clip its length. The root: the hang's
# soles; the wall's face CLIMB_WALL (0.42 m) ahead, the hold CLIMB_HOLD (1.74 m) up; a rope's line 0.30 m ahead and
# 0.13 m to the right (keyed_moves.CLIMB_ROPE, CLIMB_ROPE_SIDE); Climb_Over ends standing on the top 0.50 m ahead
CLIMB_SOURCE = "Mesh2Motion/human-addon-animations.glb"


def climb(action, first_frame=None, last_frame=None, **settings):
    return MotionClip(CLIMB_SOURCE, first_frame, last_frame, rig=motion_retarget.QUATERNIUS, action=action, hips_sway=False,
                      **settings)


KING.update({
    "Climb_Hang":         climb("Ledge Hang"),
    "Climb_Up":           climb("Climb Wall"),
    "Climb_Down":         climb("Climb Wall"),
    "Climb_Shimmy_Left":  climb("Ledge Hang", 1, 28),
    "Climb_Shimmy_Right": climb("Ledge Hang", 1, 28),
    "Climb_Over":         climb("Ledge Hang", 1, 46),
    "Climb_Hop":          climb("Ledge Hang", 1, 24),
    "Climb_Drop":         climb("Ledge Hang", 1, 22),
    "Climb_Stab":         climb("Ledge Hang", 1, 34),
    "Rope_Climb":         climb("Pipe Climb"),
    "Rope_Hang":          climb("Pipe Climb", 1, 46),
})
CLIMBING = ("Climb_Hang", "Climb_Up", "Climb_Down", "Climb_Shimmy_Left", "Climb_Shimmy_Right", "Climb_Over", "Climb_Hop",
            "Climb_Drop", "Rope_Climb", "Rope_Hang")
RIDING = ("Ride_Idle", "Ride_Walk", "Ride_Gallop", "Ride_Attack_L", "Ride_Attack_R")

# The Chain Warden, the gods' hand at the edge of the plains: the horned black knight (the rider's model, on foot), half a
# head taller than the king, with the boss's great sword cuts; he guards (Sekiro) and answers with a great spinning blow
WARDEN = dict(TWO_HANDED)
WARDEN.update({
    # (an independent review, 2026-12-02: his block turned side-on with bowed legs, his hit was a still crouch - the
    # pack's "impact" barely moves -, his light cuts and heavy were one and the same slash, the second light cut a squat
    # held to the end: the steady high guard, a real flinch, and four different cuts)
    # (the third review, 2026-12-04: the pack's guard stood side-on, the blade level over the horns, and a blow on it
    # showed nothing: his own stance with the blade across the chest, knocked back by a blow)
    "Block":          dataclasses.replace(TWO_HANDED["Idle"], first_frame=0, last_frame=30),
    "Block_Impact":   dataclasses.replace(TWO_HANDED["Idle"], first_frame=0, last_frame=20),
    "Hit":            MotionClip(GREAT_SWORD + "impact (2).fbx", speed=1.15),
    # (1.8 s, a long walk on after the cut - the second review in a fight: quicker)
    "Attack_Light_1": MotionClip(GREAT_SWORD + "slash (4).fbx", speed=1.3),
    "Attack_Light_3": MotionClip(GREAT_SWORD + "slash (3).fbx", speed=0.9),
    "Attack_Heavy_2": MotionClip(GREAT_SWORD + "high spin attack.fbx", speed=0.9),
    "Taunt":          MotionClip(GREAT_SWORD + "power up.fbx"),
    # (the audit of the warden, 2026-12-13: the pack's "attack" only loaded the blade back over the right shoulder and
    # raised it again - it never came forward, and missed the king twice beside and over him (gap 1.2-1.5 m, 0.7 m
    # aside): the third cut's level sweep mirrored - from his right across the foe's front to his left, the third cut
    # then sweeping back the other way; the source is the third cut's, as the mirror keys it frame by frame)
    "Attack_Light_2": MotionClip(GREAT_SWORD + "slash (3).fbx", speed=0.9),
    # (the pack's "slash (2)" whirls him round 363 degrees: a heavy chop that stays facing the player)
    "Attack_Heavy":   MotionClip(GREAT_SWORD + "slash.fbx", speed=0.7),
    # (his defeat, 2026-12-12: the pack's two-handed death cut at his knees - down onto them, then over onto his face -
    # and keyed over by keyed_moves.defeat_kneel: on one knee on his planted sword, then toppling; the fall starts at
    # the very frame the kneel ends on; the hips only rise and sink in both - their drift, taken out of each part on its
    # own, would not meet)
    "Defeat_Kneel":   MotionClip("Mixamo/GreatSword/two handed sword death (2).fbx", 0, 24, speed=0.85, hips_sway=False),
    "Defeat_Fall":    MotionClip("Mixamo/GreatSword/two handed sword death (2).fbx", 24, None, speed=0.9, hips_sway=False),
})

# The undead rider of the plains (QA 2026-12-14: "no rider on a skeleton horse"): a gaunt lancer of the gods' church in
# rusted plate, a tattered hood over his helm crowned with broken iron thorns, a long glaive; he rides the skeleton
# horse (beasts_generator.py) and fights on foot when thrown from it. From Tools/Blender/Generated/meshy_log.json:
# Concepts/ThirdGame/Variants/undead_rider_v1.png (Meshy Text to Image), undead_rider_body.png (the same knight in an
# A-pose, hands empty) -> Image to 3D -> Rigging (Generated/GraveCrown/undead_rider.glb, undead_rider_rigged.glb);
# undead_rider_glaive.png -> weapon_rider_glaive.glb.
# On foot: the Chain Warden's two-handed great sword moves (no polearm clips are in the project's free packs; a glaive
# held in both hands swings through them as a great blade does). In the saddle: the king's riding clips (Mesh2Motion,
# CC0), the glaive in the right fist, the left hand on the reins, and his cuts from the saddle keyed over them by
# keyed_moves.saddle_cut on this rig's spine (Spine02, Spine, Chest)
SADDLE = RIDING
RIDER = dict(WARDEN)
RIDER.update({name: KING[name] for name in SADDLE})
# Thrown from the saddle when his skeleton horse dies under him (the engine pins him at the seat while the horse plays
# its own Death, then leaves him where this clip put him): keyed by keyed_moves.saddle_fall over the riding pose, 1.8 s,
# into the lying pose his on-foot Death ends on - pitched off over the horse's left flank, lying on his back ~2 m out
RIDER["Ride_Death"] = MotionClip("Mesh2Motion/human/Mount_Idle.glb", 0, 54, rig=motion_retarget.QUATERNIUS, action="Mount_Idle")
# (the review of the horseman, round 2: thrown always off the left flank he landed through the king on half the passes -
# the same fall off the right flank, the glaive still in the right fist, for the engine to pick the side away from him)
RIDER["Ride_Death_R"] = MotionClip("Mesh2Motion/human/Mount_Idle.glb", 0, 54, rig=motion_retarget.QUATERNIUS, action="Mount_Idle")
# The glaive (weapon_rider_glaive.glb, made upright, the blade at the top): 2.3 m end to end; the right fist a little
# under the middle of the shaft (the left one closes a fist below it in the two-handed moves)
GLAIVE_LENGTH = 2.3
GLAIVE_GRIP = 0.42

# The obsidian golem (an optional giant on the plains): Mixamo's mutant moves - a heavy breathing idle, a lumbering walk,
# punches, a swipe, a jump that crashes down (his perilous blow), a roar, a fall
MUTANT = "Mixamo/Brawl/Mutant "
GOLEM = {
    "Idle":           MotionClip(MUTANT + "Breathing Idle.fbx"),
    "Walk":           MotionClip(MUTANT + "Walking.fbx"),
    "Run":            MotionClip(MUTANT + "Run.fbx"),
    "Walk_Back":      MotionClip(MUTANT + "Walking.fbx"),
    # (the review of the enemies, 2026-12-13: its steps aside were the walk forward, the feet sliding - the mutant
    # pack has none: the gods' cultist's own steps aside, Mixamo clips of a heavy man. Its step back walks side-on:
    # the walk forward played backwards stays)
    "Strafe_Left":    MotionClip("Mixamo/GraveEnemies/GC_Walk_Left.fbx"),
    "Strafe_Right":   MotionClip("Mixamo/GraveEnemies/GC_Walk_Right.fbx"),
    # (the same review: the punch was chambered in 0.15 s - quick for a giant -, its fist over the king's head: the
    # chamber drawn out to ~0.47 s, the strike played on after it as taken, the arm lowered onto the chest (passes))
    "Attack_Light_1": MotionClip(MUTANT + "Punch.fbx", 0, 7, speed=0.5),
    "Punch_Strike":   MotionClip(MUTANT + "Punch.fbx", 7, None),
    "Attack_Light_2": MotionClip(MUTANT + "Swiping.fbx"),
    # (the same review: the leap threw the hips 4.5 m up, hung there and crashed down a meter to its right - its arc a
    # quarter as high (the hips ~2.5 m), a little quicker, the body turned into the target through the wind-up (passes))
    "Attack_Heavy":   MotionClip(MUTANT + "Jump Attack.fbx", speed=1.15, hips_rise_scale=0.25),
    "Taunt":          MotionClip(MUTANT + "Roaring.fbx"),
    # (the review of round 4: with the king too close for its leap it takes one slow, heavy step back first, to make
    # room - the walk's first 0.3 s played backwards at a third of its pace, ~1 s, a committed move (a backstep) and not
    # a walk that flickered on and off)
    "Backstep":       MotionClip(MUTANT + "Walking.fbx", 0, 9, speed=0.3),
    # (the great sword pack's "impact" is a still crouch: its flinch)
    "Hit":            MotionClip(GREAT_SWORD + "impact (2).fbx"),
    "Parried":        MotionClip(GREAT_SWORD + "impact (3).fbx", speed=0.6),
    "Death":          MotionClip(MUTANT + "Dying.fbx"),
}

# The God of Chains (plan item 28: the duel in the shrine on the Earth Titan's back): a gaunt masked god, 2.6 m, in a
# long torn robe bound with chains, a chain-wrapped sickle on a long haft in his right hand (god_of_chains_meshy.py).
# One weapon in one hand: Mixamo's Pro Melee Axe Pack (the executioner's) - its one-handed cuts swing a long-hafted
# blade as a sickle is swung, its stance and steps stand square to the foe. The long reaping sweep, the backhand
# return, a lunge across the gap, the overhead slam with the chain behind it (his perilous blow), and a three-blow
# combo for his second phase; a battle cry for the phase change; a one-handed death (the sword and shield pack's)
AXE = enemies_generator.AXE
GOD_OF_CHAINS = {
    "Idle":           MotionClip(AXE + "standing idle.fbx"),
    "Walk":           MotionClip(AXE + "standing walk forward.fbx"),
    "Run":            MotionClip(AXE + "standing run forward.fbx"),
    "Walk_Back":      MotionClip(AXE + "standing walk back.fbx"),
    "Strafe_Left":    MotionClip(AXE + "standing walk left.fbx"),
    "Strafe_Right":   MotionClip(AXE + "standing walk right.fbx"),
    "Attack_Light_1": MotionClip(AXE + "standing melee attack horizontal.fbx"),
    "Attack_Light_2": MotionClip(AXE + "standing melee attack backhand.fbx"),
    # (the lunge: a run and a leap across the gap, the sickle reaping down at the end - its leap a quarter as high,
    # ~0.45 m: the whole take threw the hips 1.7 m up; its travel is root motion, ~3.7 m)
    "Attack_Light_3": MotionClip(AXE + "standing melee run jump attack.fbx", hips_rise_scale=0.25),
    "Attack_Heavy":   MotionClip(AXE + "standing melee attack downward.fbx", speed=0.8),
    "Attack_Heavy_2": MotionClip(AXE + "standing melee combo attack ver. 2.fbx"),
    "Block":          MotionClip(AXE + "standing block idle.fbx"),
    "Block_Impact":   MotionClip(AXE + "standing block react large.fbx"),
    "Hit":            MotionClip(AXE + "standing react large gut.fbx"),
    "Parried":        MotionClip(AXE + "standing react large from left.fbx", speed=0.7),
    "Taunt":          MotionClip(AXE + "standing taunt battlecry.fbx"),
    "Death":          MotionClip("Mixamo/ProSwordShield/sword and shield death.fbx"),
}
# The sickle (weapon_god_chain.glb, made upright, 1.9 m: the chain's loose end at the bottom, the wrapped grip at
# 0.25-0.48 of its length, the haft at x -0.058 of the model's middle, the hook curling over the top with its point
# to +X): the fist on the middle of the wrap, the hook turned so its point leads the swing
GOD_CHAIN_LENGTH = 1.9
GOD_CHAIN_GRIP = 0.36


# The God of Chains' own passes (the review of his clips, 2026-12-16: the robe tore off the legs in the strides, the
# feet skated through the recoveries, the lunge began mid-run, a forearm popped in the combo, the slam did not read)

def _god_smooth01(value, low, high):
    t = min(max((value - low) / max(high - low, 1e-6), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def _god_vertex_brightness(mesh, hues=(0.05, 0.2), saturation=0.2, value=0.18):
    """Each vertex's share of its corners whose texel is the robe's pale gold (its hues, saturated and bright enough
    - the boots and the leg wraps are near-black or grey), or None without a texture"""
    import colorsys
    material = mesh.data.materials[0] if mesh.data.materials else None
    image = character_from_mesh.find_texture(material, "Base Color") if material and material.use_nodes else None
    uv_layer = mesh.data.uv_layers.active
    if image is None or uv_layer is None:
        return None
    pixels = character_from_mesh.image_pixels(image)
    height, width = pixels.shape[:2]
    total = [0.0] * len(mesh.data.vertices)
    count = [0] * len(mesh.data.vertices)
    for loop in mesh.data.loops:
        u, v = uv_layer.data[loop.index].uv
        r, g, b = pixels[min(max(int((v % 1.0) * height), 0), height - 1), min(max(int((u % 1.0) * width), 0), width - 1), :3]
        hue, sat, val = colorsys.rgb_to_hsv(float(r), float(g), float(b))
        total[loop.vertex_index] += 1.0 if _in_hues(hue, hues) and sat > saturation and val > value else 0.0
        count[loop.vertex_index] += 1
    return [t / c if c else 0.0 for t, c in zip(total, count)]


def god_robe_weights(armature, action, most=0.4, cloth_from=(0.06, 0.09), pale=(0.2, 0.6), blur=6):
    """Not a motion - his robe's skin (run once, as a pass on his Idle; every clip shares the weights): below the knee
    the robe's panels hung on the legs (Meshy's weights, blurred) and swung out with the trailing shin, the shin
    through them. A vertex there that is robe - its texels the robe's pale gold, and further from the shin's bone
    than the leg itself reaches (the leg lies within ~6 cm of it, the robe from ~8 cm out: measured) - keeps at most
    'most' of its weight on that leg (thigh, shin, foot), the rest goes to the hips. The share is blurred over the
    mesh ('blur' rounds over the neighbours) and eased in over the knee and over the gap, so no seam or spike"""
    import bpy
    from mathutils.geometry import intersect_point_line
    body = next(o for o in bpy.data.objects
                if o.type == "MESH" and o.find_armature() == armature and "Shin_L" in o.vertex_groups)
    # (the robe is pale gold cloth, the boots and the leg wraps near-black: by distance alone the boots' insteps and
    # the wraps' straps went with the hips and smeared; the texels' colour is noisy vertex to vertex, so blurred)
    pale_share = _god_vertex_brightness(body)
    same, links = _neighbours(body)

    def blurred(values, rounds):
        values = list(values)
        for _ in range(rounds):
            values = [values[i] if same[i] != i else
                      (values[i] + sum(values[j] for j in links[i])) / (1 + len(links[i])) for i in range(len(values))]
            values = [values[same[i]] for i in range(len(values))]
        return values
    vertices = body.data.vertices
    robe = blurred([_god_smooth01(v, *pale) for v in pale_share], blur) if pale_share else [1.0] * len(vertices)
    world = armature.matrix_world
    groups = body.vertex_groups
    hips = groups["Hips"]
    eased = 0
    for side, toe in (("_L", "LeftToeBase"), ("_R", "RightToeBase")):
        shin = armature.data.bones["Shin" + side]
        knee, ankle = world @ shin.head_local, world @ shin.tail_local
        leg = [groups[name].index for name in ("Thigh" + side, "Shin" + side, "Foot" + side, toe) if name in groups]
        shares = []
        for vertex in vertices:
            point = body.matrix_world @ vertex.co
            _, along = intersect_point_line(point, knee, ankle)
            nearest = knee.lerp(ankle, min(max(along, 0.0), 1.0))
            shares.append(_god_smooth01((point - nearest).length, *cloth_from)
                          * _god_smooth01(knee.z + 0.10 - point.z, 0.0, 0.15) * robe[vertex.index])
        shares = blurred(shares, blur)
        for vertex, share in zip(vertices, shares):
            weights = {g.group: g.weight for g in vertex.groups}
            on_leg = sum(weights.get(index, 0.0) for index in leg)
            if on_leg <= most or share <= 0.01:
                continue
            keep = on_leg + (most - on_leg) * share
            for index in leg:
                if index in weights:
                    groups[index].add([vertex.index], weights[index] * keep / on_leg, "REPLACE")
            hips.add([vertex.index], weights.get(hips.index, 0.0) + on_leg - keep, "REPLACE")
            eased += 1
    return {"robe_vertices_eased_off_the_legs": eased}


def god_lead_in(armature, action, frames=10, reference="Idle"):
    """The clip played 'frames' later, its new first frames eased out of the reference's first pose into the clip's
    own first (the lunge began mid-run, 0.9 m from the Idle, a foot 0.34 m up); the root curves wait at their start"""
    import clip_finish
    first, last = (int(f) for f in action.frame_range)
    for curve in clip_finish.channel_curves(action):
        values = [curve.evaluate(frame) for frame in range(first, last + 1)]
        values = [values[0]] * frames + values
        curve.keyframe_points.clear()
        curve.keyframe_points.add(len(values))
        for i, value in enumerate(values):
            curve.keyframe_points[i].co = (first + i, value)
            curve.keyframe_points[i].interpolation = "LINEAR"
        curve.update()
    action.frame_range = (first, last + frames)
    clip_finish.settle_into(armature, action, reference=reference, share=frames / (last + frames - first), at_start=True)
    return {"frames_added": frames}


def god_ease_span(armature, action, bones=("UpperArm_L", "LowerArm_L", "Hand_L"), span=(0.5, 0.55)):
    """The bones' turns inside 'span' (parts of the clip) re-keyed as an eased blend between the poses at its two
    ends: a turn the capture made in one frame spread over the span"""
    import bpy
    scene = bpy.context.scene
    first, last = (int(f) for f in action.frame_range)
    start, end = (first + int(round(part * (last - first))) for part in span)
    armature.animation_data.action = action
    poses = {}
    for frame in (start, end):
        scene.frame_set(frame)
        poses[frame] = {name: armature.pose.bones[name].rotation_quaternion.copy() for name in bones}
    for frame in range(start + 1, end):
        t = _god_smooth01(frame, start, end)
        for name in bones:
            begin, finish = poses[start][name], poses[end][name]
            if begin.dot(finish) < 0.0:
                finish = -finish
            bone = armature.pose.bones[name]
            bone.rotation_quaternion = begin.slerp(finish, t)
            bone.keyframe_insert("rotation_quaternion", frame=frame)
    return {"frames": [start, end]}


def god_planted_steps(armature, action, most=0.04, lift=0.06, within=(0.0, 1.0), reference="Idle"):
    """No foot skates while it carries him: each stretch where a foot is down (its ankle and ball as low as the
    reference stands them, within 3 cm) and the capture slid it further than 'most' (measured on the ground, the
    clip's root travel added) becomes a planted foot and a short step - the ball held where it came down, lifted
    'lift' and set down where the capture's foot ends the stretch (eased, over its middle third), held again. The
    knees and hips follow by IK; the root curves are untouched"""
    import bpy
    import keyed_moves
    from mathutils import Matrix, Vector
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    forward, side = root_motion.character_frame(armature)
    curves = root_motion.curves_of(action)

    def travel(frame):
        shift = Vector((0.0, 0.0, 0.0))
        if "root_forward" in curves:
            shift += forward * curves["root_forward"].evaluate(frame)
        if "root_right" in curves:
            shift += side * curves["root_right"].evaluate(frame)
        return shift
    toes = {"Foot_L": "LeftToeBase", "Foot_R": "RightToeBase"}
    standing = bpy.data.actions[reference]
    armature.animation_data.action = standing
    scene.frame_set(int(standing.frame_range[0]))
    rest = {foot: ((world @ bones[foot].head).z, (world @ bones[toe].head).z) for foot, toe in toes.items()}
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    count = last - first + 1
    tracks = {foot: [] for foot in toes}
    balls = {foot: [] for foot in toes}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        shift = travel(frame)
        for foot, toe in toes.items():
            tracks[foot].append(Matrix.Translation(shift) @ (world @ bones[foot].matrix))
            balls[foot].append(world @ bones[toe].head + shift)
    targets = {foot: list(tracks[foot]) for foot in toes}
    stepped = []
    for foot in toes:
        down = [tracks[foot][i].translation.z < rest[foot][0] + 0.03 and balls[foot][i].z < rest[foot][1] + 0.03
                and within[0] <= i / max(count - 1, 1) <= within[1] for i in range(count)]
        stretches, run = [], []
        for i, is_down in enumerate(down):
            if is_down:
                run.append(i)
            elif run:
                stretches.append(run)
                run = []
        if run:
            stretches.append(run)
        for run in stretches:
            begin, end = run[0], run[-1]

            def flat(vector):
                return Vector((vector.x, vector.y, 0.0)).length
            slid = max(flat(balls[foot][i] - balls[foot][begin]) for i in run)
            if slid <= most:
                continue
            length = max(4, min(12, (end - begin) // 2))
            middle = (begin + end) / 2.0
            a, b = middle - length / 2.0, middle + length / 2.0
            for i in run:
                t = min(max((i - a) / (b - a), 0.0), 1.0)
                ball = balls[foot][begin].lerp(balls[foot][end], t * t * (3.0 - 2.0 * t))
                ball.z = balls[foot][i].z + lift * math.sin(math.pi * t)
                targets[foot][i] = Matrix.Translation(ball - balls[foot][i]) @ tracks[foot][i]
            stepped.append("{} f{}-{} {:.0f}cm".format(foot, first + begin, first + end, slid * 100))

    def foot_at(foot, progress):
        i = int(round(progress * (count - 1)))
        return Matrix.Translation(-travel(first + i)) @ targets[foot][i]
    if stepped:
        keyed_moves.keep_feet(armature, action, foot_at)
    return {"stepped": stepped}


def god_cap_wrists(armature, action, most=55.0, sides=("_R", "_L")):
    """Each hand turned no further than 'most' degrees from its forearm: first its twist (around its own length) is
    handed to the forearm - the hand and what it holds stay where they are, the forearm turns over (later passes
    share it with the upper arm) - then what is left, the bend of the wrist, is scaled back where it goes past 'most'"""
    import bpy
    import hand_pinning
    from mathutils import Quaternion
    scene = bpy.context.scene
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    worst = 0.0
    for side in sides:
        upper, lower, hand_name = hand_pinning.arm_bones(side)
        hand = armature.pose.bones[hand_name]
        previous = None
        for frame in range(first, last + 1):
            scene.frame_set(frame)
            twist = hand_pinning.unwrapped(hand_pinning.signed_twist(armature, hand_name), previous)
            previous = twist
            lower_rotation = hand_pinning.world_matrix(armature, lower).to_quaternion()
            hand_rotation = hand_pinning.world_matrix(armature, hand_name).to_quaternion()
            axis = (lower_rotation @ hand_pinning.toward_child(armature, lower, hand_name)).normalized()
            hand_pinning.key_rotations(armature, {lower: Quaternion(axis, twist) @ lower_rotation,
                                                  hand_name: hand_rotation}, frame)
            scene.frame_set(frame)
            rotation = hand.rotation_quaternion.normalized()
            if rotation.w < 0.0:
                rotation.negate()
            angle = math.degrees(rotation.angle)
            worst = max(worst, angle)
            if angle > most:
                hand.rotation_quaternion = Quaternion().slerp(rotation, most / angle)
                hand.keyframe_insert("rotation_quaternion", frame=frame)
    return {"bend_before": round(worst, 1)}


def god_slam(armature, action, top=0.28, hold_seconds=0.47, drop=0.22, bend=12.0, arm=0.0, twist=-30.0, rest=0.4,
             keys=((0.0, 0.0), (0.38, 0.0), (0.47, 1.0), (0.68, 1.0), (0.9, 0.0), (1.0, 0.0))):
    """The overhead slam made to read: held at the top of its wind-up ('top', a part of the clip: the capture
    slows to a stop there and starts again, 'hold_seconds' longer), then driven down - the hips sinking 'drop' m into
    it (the feet kept where they stand: the knees bend), the trunk bowing 'bend' degrees over it, turned 'twist' and
    the arm brought down 'arm' more, so the blade ends on the ground before him ('keys': the share of these through the
    clip, after the hold); everything back up into the recovery"""
    import bpy
    import clip_finish
    import hand_pinning
    import keyed_moves
    scene = bpy.context.scene
    first, last = (int(f) for f in action.frame_range)
    extra = int(round(hold_seconds * scene.render.fps))
    middle = first + top * (last - first)
    window = 2 * extra
    start = middle - extra / 2.0

    def old_time(frame):
        if frame <= start:
            return frame
        if frame >= start + window:
            return frame - extra
        u = (frame - start) / window
        # (its speed cos^2: full at the window's ends, nil at its middle)
        return start + window * (u / 2.0 + math.sin(2.0 * math.pi * u) / (4.0 * math.pi))
    for curve in clip_finish.channel_curves(action):
        values = [curve.evaluate(old_time(frame)) for frame in range(first, last + extra + 1)]
        curve.keyframe_points.clear()
        curve.keyframe_points.add(len(values))
        for i, value in enumerate(values):
            curve.keyframe_points[i].co = (first + i, value)
            curve.keyframe_points[i].interpolation = "LINEAR"
        curve.update()
    action.frame_range = (first, last + extra)
    # the feet where the capture has them, before the hips go down
    armature.animation_data.action = action
    tracks = {foot: [] for _, foot in keyed_moves.LEGS}
    for frame in range(first, last + extra + 1):
        scene.frame_set(frame)
        for foot in tracks:
            tracks[foot].append((armature.matrix_world @ armature.pose.bones[foot].matrix).copy())
    share = hand_pinning.curve(list(keys))
    hand_pinning.add_hips_drop(armature, action, lambda p: drop * share(p))
    right, forward, up = keyed_moves.body_axes(armature)
    axis = tuple((armature.matrix_world.to_3x3().inverted() @ right).normalized())
    for bone, part in (("Spine02", 0.4), ("Spine", 0.35), ("Chest", 0.25)):
        hand_pinning.add_turn(armature, action, bone, axis, lambda p, part=part: -bend * part * share(p))
    hand_pinning.add_turn(armature, action, "UpperArm_R", axis, lambda p: arm * share(p))
    # (the capture's blow came down at his left front, 50 degrees off: the trunk turned 'twist' to his right through
    # it - about up, + turns to the left - so it lands before him)
    upward = tuple((armature.matrix_world.to_3x3().inverted() @ up).normalized())
    for bone, part in (("Spine02", 0.5), ("Spine", 0.3), ("Chest", 0.2)):
        hand_pinning.add_turn(armature, action, bone, upward, lambda p, part=part: twist * part * share(p))
    keyed_moves.keep_feet(armature, action,
                          lambda foot, p: tracks[foot][int(round(p * (len(tracks[foot]) - 1)))])
    # the blade left in the ground before him a beat: the trunk and the right arm held as the capture has them where the blow lands
    # ('keys'[2]: the hook ahead of him, the hips and the trunk taking it the rest of the way down) for 'rest' seconds,
    # then eased back into the capture's recovery (it swung on through to his left, the hook rising past his hip)
    span = last + extra - first
    landing = first + int(round(keys[2][0] * span))
    arm_bones = ("Spine02", "Spine", "Chest", "Neck", "Shoulder_R", "UpperArm_R", "LowerArm_R", "Hand_R")
    bones = armature.pose.bones
    scene.frame_set(landing)
    pose = {name: bones[name].rotation_quaternion.copy() for name in arm_bones}
    hold_end = landing + rest * scene.render.fps
    out_end = hold_end + 0.14 * span
    for frame in range(landing + 1, min(int(math.ceil(out_end)), last + extra) + 1):
        scene.frame_set(frame)
        share_held = 1.0 - _god_smooth01(frame, hold_end, out_end)
        for name in arm_bones:
            now, goal = bones[name].rotation_quaternion.copy(), pose[name]
            if now.dot(goal) < 0.0:
                goal = -goal
            bones[name].rotation_quaternion = now.slerp(goal, share_held)
        for name in arm_bones:
            bones[name].keyframe_insert("rotation_quaternion", frame=frame)
    return {"hold_frames": extra, "top_frame": round(middle, 1), "blade_down_frame": landing}

def weighted_backstep(armature, action, travel=0.51, dip=0.1, back_step=(0.08, 0.48), front_step=(0.55, 0.85),
                      lift=(0.1, 0.07), body=(0.06, 0.7), dip_span=(0.25, 0.8), reference="Idle"):
    """A heavy step back keyed by hand over the stance ('reference', its first frame): the reviews of the enemies'
    round 5 - a walk played backwards stood the giant 0.26 m taller than its stance and glided flat. Every bone but the
    legs as the stance has it; the back foot (the right) lifts and lands 'travel' behind during 'back_step', the body
    following over it ('body': its travel eased, the root's curve) and sinking 'dip' meters as the weight lands on it
    ('dip_span', deepest in its middle), then the front foot joins it during 'front_step' - both feet ending where
    the stance has them, the knees bending (the legs by IK)"""
    import bpy
    import math
    import clip_finish
    import root_motion
    import keyed_moves
    from mathutils import Matrix, Vector
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    _, forward, up = keyed_moves.body_axes(armature)
    source = bpy.data.actions[reference]
    source_first = source.frame_range[0]
    armature.animation_data.action = source
    scene.frame_set(int(source_first))
    stance = {foot: (world @ bones[foot].matrix).copy() for _, foot in keyed_moves.LEGS}
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)

    def eased(progress, start, end):
        t = min(max((progress - start) / max(end - start, 1e-4), 0.0), 1.0)
        return t * t * (3.0 - 2.0 * t)

    def arc(progress, start, end):
        t = min(max((progress - start) / max(end - start, 1e-4), 0.0), 1.0)
        return math.sin(math.pi * t)

    # 1. every bone but the legs as the stance has it, the hips sunk by the dip
    by_path = {(curve.data_path, curve.array_index): curve for curve in clip_finish.channel_curves(source)}
    legs = {b.name for b in armature.data.bones if b.name.startswith(("Thigh", "Shin", "Foot", "Toe"))}
    for curve in clip_finish.channel_curves(action):
        if not curve.data_path.startswith('pose.bones["'):
            continue
        bone = curve.data_path.split('"')[1]
        reference_curve = by_path.get((curve.data_path, curve.array_index))
        if bone in legs or reference_curve is None:
            continue
        value = reference_curve.evaluate(source_first)
        curve.keyframe_points.clear()
        for frame in range(first, last + 1):
            curve.keyframe_points.insert(frame, value, options={"FAST"})
        curve.update()
    sunk = []
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        drop = dip * arc(progress, *dip_span) ** 2
        sunk.append(drop)
        scene.frame_set(frame)
        hips = bones["Hips"].matrix.copy()
        hips.translation += world.to_3x3().inverted() @ (up * -drop)
        keyed_moves.key_pose_bones(armature, {"Hips": hips}, frame)

    # 2. the body's travel back (the root), the feet planted on the ground or stepping
    travels = [travel * eased((frame - first) / span, *body) for frame in range(first, last + 1)]
    root_motion.ensure_properties(armature)
    root_motion.key_curve(action, "root_forward", [travel - t for t in travels])
    root_motion.key_curve(action, "root_right", [0.0] * len(travels))
    steps = {"Foot_R": (back_step, lift[0]), "Foot_L": (front_step, lift[1])}

    def foot_at(foot, progress):
        (start, end), height = steps[foot]
        moved = -travel * eased(progress, start, end) + travel * eased(progress, *body)
        offset = forward * moved + up * (height * arc(progress, start, end))
        return Matrix.Translation(offset) @ stance[foot]
    keyed_moves.keep_feet(armature, action, foot_at)
    return {"deepest": round(max(sunk), 3), "frames": span + 1}


# The king's wrist chain hooks a light foe at the chest and drags it to him (~0.5 s from 9 m, the engine moving the
# body - the chain's review, round 1: the knight skated 4.4 m upright on planted feet in his backwards flinch). Keys
# over the clip's progress (eased): hips - degrees the whole body pitches forward from the hips; lean - degrees the
# trunk bends on top of it; ahead / drop - meters the hips go forward / down; front, back - meters each foot is
# behind its stance (trailing), lift_* its height, toes_* degrees it points down (the toes scraping); look - degrees
# the neck and the head turn back up (the head lags at the jerk, then the eyes stay on the king); fling - how far the
# arms are thrown back and out (1: 'arms' below)
YANK_KEYS = {
    "hips":  ((0.0, 0.0), (0.09, 14.0), (0.22, 24.0), (0.55, 24.0), (0.68, 10.0), (0.80, 6.0), (1.0, 0.0)),
    "lean":  ((0.0, 0.0), (0.09, 14.0), (0.22, 16.0), (0.55, 16.0), (0.68, 18.0), (0.80, 10.0), (1.0, 0.0)),
    "ahead": ((0.0, 0.0), (0.09, 0.10), (0.22, 0.16), (0.55, 0.16), (0.68, 0.06), (1.0, 0.0)),
    "drop":  ((0.0, 0.0), (0.09, 0.03), (0.22, 0.10), (0.55, 0.10), (0.68, 0.17), (0.80, 0.12), (1.0, 0.0)),
    "back":  ((0.0, 0.0), (0.09, 0.08), (0.22, 0.30), (0.55, 0.30), (0.68, 0.26), (0.92, 0.0), (1.0, 0.0)),
    "front": ((0.0, 0.0), (0.09, 0.04), (0.22, 0.14), (0.55, 0.14), (0.66, -0.08), (0.80, -0.06), (1.0, 0.0)),
    "lift_back":  ((0.0, 0.0), (0.09, 0.03), (0.22, 0.06), (0.55, 0.06), (0.68, 0.04), (0.80, 0.07), (0.92, 0.0), (1.0, 0.0)),
    "lift_front": ((0.0, 0.0), (0.09, 0.03), (0.22, 0.06), (0.55, 0.06), (0.60, 0.08), (0.66, 0.0), (1.0, 0.0)),
    "toes_back":  ((0.0, 0.0), (0.22, 35.0), (0.55, 35.0), (0.70, 25.0), (0.92, 0.0), (1.0, 0.0)),
    "toes_front": ((0.0, 0.0), (0.22, 25.0), (0.55, 25.0), (0.64, 0.0), (1.0, 0.0)),
    "look":  ((0.0, 0.0), (0.06, 20.0), (0.16, 26.0), (0.55, 24.0), (0.70, 14.0), (1.0, 0.0)),
    "fling": ((0.0, 0.0), (0.18, 1.0), (0.55, 1.0), (0.72, 0.35), (1.0, 0.0)),
}


def yanked_by_chain(armature, action, trunk=("Spine02", "Spine", "Chest"), arms=None, reference="Idle"):
    """Tether_Pulled: hooked at the chest and dragged in, keyed over the stance (the clip is the Idle retargeted over
    ~0.85 s; no root travel - the engine moves the body): the chest yanked forward, the head lagging back, the whole
    body pitched toward the chain (~40 degrees) with the feet trailing behind on their pointed toes and the arms
    thrown back; as the pull ends the front foot comes down ahead and the knees take the stop, then the back foot is
    dragged in and he rises into his stance (the king's window to punish). 'arms': {upper arm bone: (degrees back,
    degrees out)} - the free arm flung far, the weapon arm less (its fist keeps the weapon)"""
    import bpy
    import math
    import keyed_moves
    import hand_pinning
    from mathutils import Matrix, Quaternion, Vector
    arms = arms or {"UpperArm_L": (55.0, 30.0), "UpperArm_R": (25.0, 25.0)}
    scene = bpy.context.scene
    bones = armature.pose.bones
    world = armature.matrix_world
    to_armature = world.inverted()
    right, forward, up = keyed_moves.body_axes(armature)
    curves = {name: hand_pinning.curve(list(keys)) for name, keys in YANK_KEYS.items()}
    source = bpy.data.actions[reference]
    armature.animation_data.action = source
    scene.frame_set(int(source.frame_range[0]))
    stance = {foot: (world @ bones[foot].matrix).copy() for _, foot in keyed_moves.LEGS}
    hips_stance = (world @ bones["Hips"].matrix).translation.copy()
    # the front foot: the one further ahead in the stance
    front_foot = max(stance, key=lambda foot: (stance[foot].translation - hips_stance).dot(forward))
    armature.animation_data.action = action
    first, last = (int(f) for f in action.frame_range)
    span = max(last - first, 1)

    def turned(name, quaternion, frame, offset=None):
        matrix = world @ bones[name].matrix
        head = matrix.translation.copy()
        rotated = Matrix.Translation(head + (offset or Vector())) @ quaternion.to_matrix().to_4x4() @ Matrix.Translation(-head) @ matrix
        keyed_moves.key_pose_bones(armature, {name: to_armature @ rotated}, frame)

    # 1. the whole body pitched from the hips, moved ahead and down; the trunk bent on top of it
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        scene.frame_set(frame)
        offset = forward * curves["ahead"](progress) - up * curves["drop"](progress)
        turned("Hips", Quaternion(right, -math.radians(curves["hips"](progress))), frame, offset)
        lean = math.radians(curves["lean"](progress)) / len(trunk)
        for name in trunk:
            turned(name, Quaternion(right, -lean), frame)

    # 2. the feet trailing behind on their toes, the front one coming down ahead at the stop, the back one dragged in
    def foot_at(foot, progress):
        side = "front" if foot == front_foot else "back"
        ankle = stance[foot].translation
        toes = math.radians(curves["toes_" + side](progress))
        place = ankle - forward * curves[side](progress) + up * curves["lift_" + side](progress)
        return (Matrix.Translation(place) @ Quaternion(right, -toes).to_matrix().to_4x4() @ Matrix.Translation(-ankle)
                @ stance[foot])
    keyed_moves.keep_feet(armature, action, foot_at)

    # 3. the head lagging at the jerk, then turned back up to keep the eyes on the king
    for frame in range(first, last + 1):
        progress = (frame - first) / span
        scene.frame_set(frame)
        look = math.radians(curves["look"](progress)) * 0.5
        for name in ("Neck", "Head"):
            if name in bones:
                turned(name, Quaternion(right, look), frame)

    # 4. the arms thrown back (about the body's right) and out (about its forward: away from the body's side)
    for name, (back, out) in arms.items():
        if name not in bones:
            continue
        side = 1.0 if (world @ bones[name].head).dot(right) > (world @ bones["Hips"].head).dot(right) else -1.0
        in_armature_right = tuple((world.to_3x3().inverted() @ right).normalized())
        in_armature_forward = tuple((world.to_3x3().inverted() @ forward).normalized())
        hand_pinning.add_turn(armature, action, name, in_armature_right,
                              lambda progress, back=back: -back * curves["fling"](progress))
        hand_pinning.add_turn(armature, action, name, in_armature_forward,
                              lambda progress, out=out, side=side: -side * out * curves["fling"](progress))

    # the measures: the hips' height and the chest's lead over the feet
    path = []
    for frame in range(first, last + 1, 3):
        scene.frame_set(frame)
        hips = (world @ bones["Hips"].matrix).translation
        chest = (world @ bones[trunk[-1]].matrix).translation
        feet = [(world @ bones[foot].matrix).translation for _, foot in keyed_moves.LEGS]
        path.append((round((frame - first) / span, 2), round(hips.z, 3), round((chest - hips_stance).dot(forward), 2),
                     [round(f.z, 3) for f in feet]))
    return {"front_foot": front_foot, "frames": span + 1, "progress_hips_chest_ahead_feet_z": path}


def golem_upper_body_from(armature, action, reference="Idle", root="Spine02"):
    """The golem's steps aside and back are a man's (the gods' cultist's: no mutant clips step aside), his staff arm
    raised: the upper body - 'root' and every bone it carries - keyed as the golem's own Idle has it (looped), the legs
    and the hips stepping as taken. Its stance then stays the same from standing into stepping"""
    import bpy
    import clip_finish
    source = bpy.data.actions[reference]
    upper = {root} | {bone.name for bone in armature.data.bones[root].children_recursive}
    by_path = {(curve.data_path, curve.array_index): curve for curve in clip_finish.channel_curves(source)}
    first, last = (int(f) for f in action.frame_range)
    source_first, source_last = source.frame_range
    length = max(source_last - source_first, 1.0)
    changed = 0
    for curve in clip_finish.channel_curves(action):
        if not curve.data_path.startswith('pose.bones["'):
            continue
        bone = curve.data_path.split('"')[1]
        reference_curve = by_path.get((curve.data_path, curve.array_index))
        if bone not in upper or reference_curve is None:
            continue
        values = [reference_curve.evaluate(source_first + (frame - first) % length) for frame in range(first, last + 1)]
        curve.keyframe_points.clear()
        for frame, value in zip(range(first, last + 1), values):
            curve.keyframe_points.insert(frame, value, options={"FAST"})
        curve.update()
        changed += 1
    return {"curves": changed, "bones": len(upper)}


def golem_eased_rise(armature, action, start=0.10, end=0.20, bone="Hips"):
    """The golem's leap left the ground in a blink (its hips 1.0 -> 1.9 m in two frames, 14 m/s - a pop in the game):
    the hips' place between 'start' and 'end' (the clip's fractions) eased from the one to the other (smoothstep), the
    crouch flowing into the rise"""
    import clip_finish
    first, last = (int(f) for f in action.frame_range)
    a = first + round(start * (last - first))
    b = first + round(end * (last - first))
    changed = 0
    for curve in clip_finish.channel_curves(action):
        if curve.data_path != 'pose.bones["{}"].location'.format(bone):
            continue
        values = {frame: curve.evaluate(frame) for frame in range(first, last + 1)}
        for frame in range(a + 1, b):
            t = (frame - a) / (b - a)
            values[frame] = values[a] + (values[b] - values[a]) * t * t * (3.0 - 2.0 * t)
        curve.keyframe_points.clear()
        for frame in range(first, last + 1):
            curve.keyframe_points.insert(frame, values[frame], options={"FAST"})
        curve.update()
        changed += 1
    return {"curves": changed, "frames": (a, b)}


# The enemies' own moves (2026-11-27; before they had the Scrap Souls knight's and cultist's): Mixamo clips exported on
# the king's rig (Tools/Blender/Mixamo/GraveEnemies/), retargeted like his
def grave_enemy(name, first_frame=None, last_frame=None, **settings):
    return MotionClip("Mixamo/GraveEnemies/{}.fbx".format(name), first_frame, last_frame, rig=motion_retarget.MIXAMO_NATIVE, **settings)


# The hollow knight: a dead man still walking in his armor - the zombie's shamble, idle sway and stumbles (Mixamo's
# Scary Zombie Pack), his blows wild swipes of the sword and a one-handed combo; the knight's block and parry stay
def sword_motion(name, first_frame=None, last_frame=None, **settings):
    """A one-handed sword clip of Mesh2Motion's human base set (CC0, made facing ahead for games)"""
    return MotionClip(enemies_generator.QUATERNIUS_BASE, first_frame, last_frame, rig=motion_retarget.QUATERNIUS,
                      action=name, **settings)


HOLLOW = dict(ONE_HANDED)
HOLLOW.update({
    # (it walks, runs and steps aside as the knight does: the zombie pack's limp hunched it over and raised the sword
    # halfway through a step - the user found the first enemies "walk strangely", 2026-12-02; the great sword pack's
    # steps aside face ahead, "strafe" goes left, "strafe (2)" right)
    "Strafe_Left":    MotionClip(GREAT_SWORD + "strafe.fbx"),
    "Strafe_Right":   MotionClip(GREAT_SWORD + "strafe (2).fbx"),
    # Its fighting is Mesh2Motion's one-handed sword set (2026-12-04): the user still found the enemy knights' moves
    # "badly broken" - the third review: the knight pack's stance stood side-on (every blow, hit and stagger turned
    # in from it, the sword held out sideways at the hip), the guard crouched with the sword level over the head, a
    # blow on it showed nothing. These stand facing the foe: the guard stance, two cuts of a combo, a lunging thrust,
    # the block
    "Idle":           sword_motion("Idle_Sword"),
    # (each cut is a clip of 11-13 frames ending with the blade raised, its recovery another: played on after it -
    # the fourth review saw the knight freeze in a lunge with the sword cocked behind its head)
    "Attack_Light_1": sword_motion("Sword_Regular_A"),
    # (the review in a fight: the recovery hopped, knee pulled up, the hips 0.28 m over the stance - kept down)
    "Recover_1":      sword_motion("Sword_Regular_A_Rec", hips_rise_limit=0.0),
    "Attack_Light_2": sword_motion("Sword_Regular_B"),
    "Recover_2":      sword_motion("Sword_Regular_B_Rec", hips_rise_limit=0.0),
    # (the set's third cut spins the body round: the sword-and-shield pack's lunging overhead cut, the review's "OK")
    "Attack_Light_3": MotionClip("Mixamo/ProSwordShield/sword and shield attack (4).fbx"),
    "Attack_Heavy":   sword_motion("Sword_Attack", speed=0.85),
    # (the guard is up over its frames 6-18: the block holds that, slowly; the parry raises it quickly and is eased
    # back into the stance)
    "Block":          sword_motion("Sword_Block", 8, 18, speed=0.5),
    "Block_Impact":   sword_motion("Sword_Block", 8, 18),
    "Parry":          sword_motion("Sword_Block", 0, 14, speed=1.4),
    # (the review in a fight: the zombie pack's hit lasted 2 s, turned the body side-on with the arms flung wide and
    # held it - a short flinch facing the blow; the long stumble stays for a broken guard)
    "Hit":            sword_motion("Hit_Chest"),
    "Parried":        grave_enemy("HK_Stumble", speed=0.8),
    "Death":          grave_enemy("HK_Death"),
    "Taunt":          grave_enemy("HK_Scream"),
})
# (the king's wrist chain drags a hooked foe in: its stance over ~0.85 s, keyed by yanked_by_chain - the engine plays
# the scene's pulled_animation; before, it skated in upright in its flinch)
HOLLOW_PULLED = {"Tether_Pulled": sword_motion("Idle_Sword", 0, 25)}

# The gods' cultist: a sweep of the hand and an upward sweep for its blows, the slam into the ground, a spell thrown
# forward
# Walking, standing, taking a hit and falling for the casters (Mesh2Motion's human base set, CC0): the magic pack's
# walks, runs and idle stand side-on like a fencer (an independent review, 2026-12-02: "side-on to the enemy, the
# staff through the face"; turned, they would step across the way they move), and its death somersaults backwards
def base_motion(name, **settings):
    return MotionClip(enemies_generator.QUATERNIUS_BASE, rig=motion_retarget.QUATERNIUS, action=name, **settings)


CASTER_MOVES = {
    "Idle":           base_motion("Idle_A"),
    "Walk":           base_motion("Walk_Formal"),
    "Run":            base_motion("Jog"),
    # (the third review: the casters backed away and stepped right side-on - the formal walk played backwards, the
    # step left mirrored - and the base set's hits barely move, its knock-back falls and rolls: the magic pack's large
    # flinch, turned to face ahead)
    "Walk_Back":      base_motion("Walk_Formal"),
    "Hit":            MotionClip(enemies_generator.MAGIC + "Standing React Large From Front.fbx"),
    "Death":          base_motion("Death_D"),
    "Attack_Light_3": MotionClip(enemies_generator.MAGIC + "Standing 2H Magic Attack 05.fbx"),
}
COURT_CASTER = dict(enemies_generator.CULTIST)
COURT_CASTER.update(CASTER_MOVES)

# The court knights standing guard along the crypt's hall (the user, 2026-12-04: they "stand strangely" - the sword
# set's guard stance is a wide hunched crouch, for a fight): standing calmly upright, the sword lowered in the hand
COURT_KNIGHT = dict(HOLLOW)
COURT_KNIGHT["Stand_Guard"] = base_motion("Idle_A")
HOLLOW.update(HOLLOW_PULLED)

GODS_CULTIST = dict(enemies_generator.CULTIST)
GODS_CULTIST.update({
    "Idle":           grave_enemy("GC_Idle"),
    "Walk":           grave_enemy("GC_Walk"),
    "Run":            grave_enemy("GC_Run"),
    # (its own steps aside walked side-on: the magic pack's step left, as the lich's, mirrored for the right)
    # (the review in a fight: the sweep took 2.2 s with a deep squat - quicker)
    # (the review of the enemies, 2026-12-13: the sweep stepped back and turned side-on, the empty hand passing
    # 1.5 m short of the king: the magic pack's palm thrust straight at the foe, chest high, a step into it - the palm
    # flame leaves the hand at ~0.36 of it)
    "Attack_Light_1": MotionClip(enemies_generator.MAGIC + "Standing 1H Magic Attack 01.fbx", speed=1.4),
    "Attack_Light_2": grave_enemy("GC_Upward", speed=1.4),
    "Attack_Light_3": grave_enemy("GC_Sweep", speed=1.2),
    # (an independent review, 2026-12-02: its slam folded it onto one knee, head down - "a death, not an attack" - and
    # its spell was a copy of the staff sweep: the magic pack's arms raised and brought down into a lunge, and both
    # hands thrown forward)
    # (the review in a fight: a 1.5 s crouch before it, 3.1 s in all - quicker)
    "Attack_Heavy":   MotionClip(enemies_generator.MAGIC + "Standing 2H Magic Area Attack 02.fbx", speed=1.4),
    "Cast_Spell":     MotionClip(enemies_generator.MAGIC + "Standing 2H Magic Attack 03.fbx"),
    "Parried":        grave_enemy("GC_Hit_Large", speed=0.8),
})
GODS_CULTIST.update(CASTER_MOVES)
GODS_CULTIST["Tether_Pulled"] = grave_enemy("GC_Idle", 0, 25)

# Where the fist holds the great sword's model (a part of its length from the pommel's end; measured on
# weapon_greatsword_upright.glb: the pommel's knob 0-0.057, the grip 0.057-0.24, the guard 0.245-0.3). Before 0.1: the
# right fist low on the grip and the left one on the knob, the sword held by its end. Two hands: the right fist under
# the guard, the left one a fist lower, both on the grip's middle; one hand: the fist on the grip's middle
TWO_HAND_GRIP = 0.18
ONE_HAND_GRIP = 0.15

CHARACTERS = [
    Enemy("player.glb", "GraveKing", "grave_king", 2.05, KING,
          Weapon("weapon_greatsword_upright.glb", "grave_greatsword", 1.75, TWO_HAND_GRIP),
          is_left_fist=True, is_two_handed=True, brightness=0.9, one_hand_actions=RIDING, cape=True, skirt=True, cloth_bones=True,
          mixamo_skin="Mixamo/GraveKing/King_Skin_Idle.fbx"),

    # The hollow knight of the gods: a long sword of the same forge as the king's (the great sword's model, shorter)
    Enemy("enemy_knight_rigged.glb", "HollowKnight", "hollow_knight", 1.95, HOLLOW,
          Weapon("weapon_greatsword_upright.glb", "hollow_knight_sword", 1.15, ONE_HAND_GRIP), brightness=1.5),
    # The masked cultist of the gods: a staff upright in the left hand (Scrap Souls' ash cultist staff), spells from the right
    Enemy("enemy_cultist_b_rigged.glb", "GodsCultist", "gods_cultist", 1.85, GODS_CULTIST,
          Weapon("../Enemies/cultist_staff.glb", "gods_cultist_staff", 1.85, 0.42), is_staff_in_left=True, brightness=1.7),
    # The court in the crypt (they stand by the throne; the lich reads the books found in the world aloud): the magic
    # pack's calm idle; the lich keeps a staff in its left hand, the butler's staff is never shown (its hands rest)
    Enemy("court_lich_rigged.glb", "CourtLich", "court_lich", 1.95, COURT_CASTER,
          Weapon("../Enemies/cultist_staff.glb", "court_lich_staff", 1.9, 0.42), is_staff_in_left=True, brightness=1.6),
    Enemy("court_butler_rigged.glb", "CourtButler", "court_butler", 1.85, COURT_CASTER,
          Weapon("../Enemies/cultist_staff.glb", "court_butler_cane", 1.0, 0.5), is_staff_in_left=True, brightness=1.5),
    Enemy("enemy_rider_rigged.glb", "ChainWarden", "chain_warden", 2.55, WARDEN,
          Weapon("weapon_greatsword_upright.glb", "chain_warden_blade", 2.0, TWO_HAND_GRIP), is_left_fist=True, is_two_handed=True),
    # (no weapon: a sliver in the fist stands for it - the scene hangs only a hitbox on the hand)
    Enemy("enemy_golem_rigged.glb", "ObsidianGolem", "obsidian_golem", 3.3, GOLEM,
          Weapon("weapon_greatsword_upright.glb", "golem_fist", 0.2, 0.5), brightness=1.0),
    # A knight of the dead king's court, violet flame in the helm: fights at his side when called
    Enemy("court_knight_rigged.glb", "CourtKnight", "court_knight", 1.95, COURT_KNIGHT,
          Weapon("weapon_greatsword_upright.glb", "court_knight_sword", 1.2, ONE_HAND_GRIP), brightness=1.5),
    # (made here, it is found before the older Models/Enemies/CourtKnight: the hollow knight's moves - the review
    # found the old one standing turned 90 degrees from its walk, and a parry that never moved)
    Enemy("undead_rider_rigged.glb", "UndeadRider", "undead_rider", 1.95, RIDER,
          Weapon("weapon_rider_glaive.glb", "undead_rider_glaive", GLAIVE_LENGTH, GLAIVE_GRIP),
          is_left_fist=True, is_two_handed=True, one_hand_actions=SADDLE + ("Ride_Death", "Ride_Death_R"), brightness=1.35),
    # The God of Chains. His torn robe is split into panels to the ankles: Meshy's own weights, blurred twice, part the
    # panels round each stepping leg as the drowned abbot's split vestments do (compared on the walk, a step aside,
    # the sweep and the lunge from three sides: skirt_between_legs bared the back leg through the front panels' gap)
    Enemy("god_of_chains_rigged.glb", "GodOfChains", "god_of_chains", 2.6, GOD_OF_CHAINS,
          Weapon("weapon_god_chain.glb", "god_chain_sickle", GOD_CHAIN_LENGTH, GOD_CHAIN_GRIP, shaft=(-0.058, 0.0),
                 turn_degrees=180.0), smooth_weights=2, brightness=1.2),
]


# The undead rider's cuts from the saddle (keyed_moves.saddle_cut with the glaive's keys - ~1 m of shaft behind his fist
# kept out of his body): the trunk's bend shared by this Meshy rig's spine, the measures out to the glaive's point
RIDER_SADDLE_CUT = {"weapon_type": "glaive", "trunk": ("Spine02", "Spine", "Chest"),
                    "blade_reach": round(GLAIVE_LENGTH * (1.0 - GLAIVE_GRIP), 3)}
# How far the seat sinks as the skeleton horse plays its Death (seconds, meters): its spine_3 bone - the seat bone -
# measured from SkeletonHorse/skeleton_horse.gltf at 24 fps (1.43 m standing, 0.26 m lying on its left side by 1.25 s;
# it also slides 0.9 m to its left). The rider sits 0.87 m over the horse's feet (build_scene's seat_offset)
SKELETON_HORSE_SEAT_DROP = ((0.0, 0.0), (0.042, 0.01), (0.083, 0.05), (0.125, 0.10), (0.167, 0.17), (0.208, 0.24),
                            (0.25, 0.30), (0.292, 0.35), (0.333, 0.40), (0.375, 0.46), (0.417, 0.53), (0.458, 0.62),
                            (0.5, 0.73), (0.542, 0.86), (0.583, 0.99), (0.625, 1.10), (0.667, 1.17), (0.708, 1.18),
                            (0.75, 1.16), (0.792, 1.15), (0.833, 1.13), (0.875, 1.13), (0.917, 1.12), (1.0, 1.12),
                            (1.083, 1.13), (1.125, 1.14), (1.167, 1.15), (1.208, 1.16), (1.25, 1.17))

# Every Meshy rig of this game: its head end lies a centimeter from the head (the head tipped forward in every clip),
# and some spines start just above the hips - straightened before the animations go on
# (an independent review, 2026-12-02: the cultist, the lich and the hollow knight stood, walked and took hits side-on -
# Mixamo's fighting stances - facing their foe with a shoulder and snapping round into every blow)
# (not the guard: the block, the blow taken on it and the parry follow one another and must stand alike)
SIDE_ON = ("Idle", "Walk", "Walk_Back", "Run", "Strafe_Left", "Strafe_Right", "Hit", "Parried", "Backstep")
GUARD = ("Block", "Block_Impact", "Parry")
CASTER_BLOWS = ("Attack_Light_1", "Attack_Light_2", "Attack_Light_3", "Attack_Heavy", "Cast_Spell", "Hit")
for _character in CHARACTERS:
    if _character.name in ("gods_cultist", "court_lich", "court_butler"):
        _character.turn_ahead = SIDE_ON
        # (the third review: the magic pack's blows start and end side-on - every spell snapped round from the Idle)
        _character.reverse = ("Walk_Back",)
        _character.mirror = {"Strafe_Right": "Strafe_Left"}
        _character.face_ahead = CASTER_BLOWS
        # (the fourth review: the magic pack's blows start and end in its fencer's stance, the Idle stands square)
        _character.settle = {name: (0.2, 0.25) for name in CASTER_BLOWS + ("Parried",)}
        # (its third blow strikes at once: eased in only briefly, not to damp the strike)
        _character.settle["Attack_Light_3"] = (0.05, 0.25)
    if _character.name == "gods_cultist":
        # (the review of the enemies, 2026-12-13: it charged its volley standing straight - the trunk drawn back while
        # the fire gathers (to 0.42, the volley's release) and thrown forward into the release)
        _character.passes = {"Cast_Spell": ("arm_turn", {"bone": "Spine02", "about": "right", "degrees": 8.0,
                                                         "keys": ((0.0, 0.0), (0.12, 1.0), (0.38, 1.0), (0.45, -0.5),
                                                                  (0.6, 0.0), (1.0, 0.0))})}
    if _character.name in ("hollow_knight", "court_knight"):
        # (the fourth review: the lunging third cut stood side-on throughout)
        _character.turn_ahead = SIDE_ON + ("Attack_Light_3",)
        _character.append = {"Attack_Light_1": "Recover_1", "Attack_Light_2": "Recover_2"}
        # (the fourth review: the flinch and the stagger started with the sword held out sideways, off the stance)
        _character.settle = {"Attack_Light_1": (0.15, 0.2), "Attack_Light_2": (0.15, 0.2), "Attack_Light_3": (0.2, 0.25),
                             "Parry": (0.0, 0.4), "Hit": (0.2, 0.25), "Parried": (0.15, 0.25)}
    if _character.name == "chain_warden":
        _character.across = GUARD
        _character.across_keys = {"Parry": [(0.0, 0.0), (0.3, 1.0), (0.65, 1.0), (1.0, 0.0)]}
for _character in CHARACTERS:
    # (the second review: the warden's cuts and the golem's punch and swipe turned their backs to the player mid-blow;
    # the warden's great spinning blow is meant to spin)
    if _character.name == "chain_warden":
        _character.unspin = ("Attack_Light_1", "Attack_Light_2", "Attack_Light_3", "Attack_Heavy")
        _character.recoil = {"Block_Impact": (-24.0, 0.1, ((0.0, 0.0), (0.15, 1.0), (1.0, 0.0)))}
        # (the fourth review: the great spinning blow ended turned away - it still spins, eased back into his guard;
        # easing its start damped the spin's strike)
        _character.settle = {"Attack_Heavy_2": (0.0, 0.3)}
        _character.mirror = {"Attack_Light_2": "Attack_Light_3"}
        _character.passes = {"Defeat_Kneel": ("defeat_kneel", {"part": "kneel"}),
                             "Defeat_Fall": ("defeat_kneel", {"part": "fall"}),
                             # (the mirrored sweep: the blade where the third cut's is, mirrored)
                             "Attack_Light_2": ("mirror_blade", {"source": "Attack_Light_3"})}
    if _character.name in ("hollow_knight", "court_knight"):
        # (Mesh2Motion's cuts turn the body with the swing and back: each starts and ends facing the foe)
        _character.face_ahead = ("Attack_Light_1", "Attack_Light_2", "Attack_Heavy")
        # (the review of the knights' capes, 2026-12-05: mid-blow the light cut turned the shoulders 160 degrees and the
        # hips 108 from the foe, the heavy cut the shoulders 120 degrees and 85 from the hips - the back to the foe, the
        # cape tenting over the rear leg: their turn softly held (~55 degrees; the heavy ~100, its chest ends ~60 from
        # the foe, ~40 from the hips), the swing of the arms kept)
        _character.unspin = ("Attack_Light_1", "Attack_Heavy")
        # (the review of the unspun blows, 2026-12-12: the heavy's wind-up still showed the whole back, the chest 75-90
        # degrees off: held within 65)
        _character.unspin_most = {"Attack_Heavy": 65.0}
        # (the same review: the light cut's recovery hopped - both feet off the ground, the hips 1.13 m, 0.27 over the
        # stance, the rear leg kicked up - kept on its feet, the hips at most 6 cm over the stance (higher the legs no
        # longer reach the floor); unspun, its rising cut swept out to his right and missed a foe 1.2 m before him
        # by 0.4-0.7 m: the arm brought round in front through the cut. The heavy's chop ended with the blade in the
        # ground by the foe's feet (contact at a fifth to a third of his height): the arm raised 25 degrees through
        # the chop and the lunge, the point passing at the waist)
        _character.passes = {
            "Attack_Light_1": [("arm_turn", {"about": "up", "degrees": 40.0,
                                             "keys": ((0.0, 0.0), (0.05, 0.0), (0.14, 1.0), (0.30, 1.0), (0.45, 0.0), (1.0, 0.0))}),
                               ("stand_on_feet", {"keys": ((0.0, 0.0), (0.2, 0.0), (0.32, 1.0), (1.0, 1.0))}),
                               # (the second review: the blade arrived 0.17-0.33 s in, no wind-up to read - its first
                               # 12% played 0.18 s slower; last, the keys above are in the clip's own progress)
                               ("slow_start", {"until": 0.12, "seconds": 0.18})],
            # (the second review: the backhand cut missed 8 times in 8 - it sweeps across his front in two frames and
            # is held out to his right, ~1 m beside the foe - the arm brought round in front through the cut; its
            # recovery floated, both feet 0.2-0.3 m up, the hips 1.16 m: on the ground, the hips kept down)
            "Attack_Light_2": [("arm_turn", {"about": "up", "degrees": 35.0,
                                             "keys": ((0.0, 0.0), (0.12, 0.0), (0.20, 1.0), (0.42, 1.0), (0.58, 0.0), (1.0, 0.0))}),
                               ("grounded", {"hips_most": 0.06}),
                               # (the third review: put on the ground it sank to a crouching animal - the hips 0.63 m,
                               # the trunk near flat, the head into the foe's waist: a man's lunge)
                               ("lunge_limit", {})],
            "Attack_Heavy": [("arm_turn", {"about": "right", "degrees": 25.0,
                                           "keys": ((0.0, 0.0), (0.25, 0.0), (0.31, 1.0), (0.52, 1.0), (0.60, 0.0), (1.0, 0.0))}),
                             # (the second review: in the wind-up the free arm stood straight out at the shoulder - a
                             # T-pose for a quarter of a second: lowered and bent at the elbow)
                             ("free_arm", {})]}
        _character.recoil = {"Block_Impact": (-32.0, 0.12, ((0.0, 0.0), (0.15, 1.0), (1.0, 0.0)))}
        # (the user, 2026-12-04 evening: the knights have capes of their own, swung with the legs as if part of the
        # body - they hang on bones the engine swings, as the king's: build_scene's spring bones)
        # (not cape_follows_hips: it put the backs of the legs on the hips, torn from the legs' fronts in a stride;
        # knight_cloth_bones keeps the legs on the legs and gives the cape only to the cloth)
        _character.cape = False
        _character.cloth_bones = True
    if _character.name == "court_knight":
        # (the user: the knights of the crypt "stand so unnaturally" - an honour guard: the sword planted point down
        # before him, the fist on its grip, as the king kneels at the grave shrine)
        _character.across = ("Stand_Guard",)
        # (the user again: the honour guard must stand straight, feet together, both hands on the pommel - not
        # Idle_A's hunch: the trunk and the legs as the rest pose stands them, breathing; the left fist over the right)
        _character.passes = dict(_character.passes or {}, Stand_Guard=("stand_upright", {
            "feet_in": 10.0, "slide": 0.16, "shoulders_down": 10.0, "shoulders_forward": 14.0}))
        _character.is_left_fist = True
        _character.both_hands_on = ("Stand_Guard",)
        # (blade (0, 0.2, -1) came out 30 degrees forward, the point off the floor: aimed a little back it stands upright)
        # (stood upright the chest is higher: the fist at the belt, ~1 m up, the point on the floor before his toes)
        # (measured on the upright stance itself, not the fighting Idle: the arms near straight, the fists at the pommel)
        _character.across_settings = {"Stand_Guard": dict(reference="Stand_Guard", ahead=0.28, aside=0.0, rise=-0.45,
                                                          blade=(0.0, 0.2, -1.0))}
    if _character.name == "undead_rider":
        # his cuts from the saddle (as the king's: 1.2 s over Ride_Idle, the hips and legs as the riding clip seat them)
        _character.passes = {"Ride_Attack_L": ("saddle_cut", dict(RIDER_SADDLE_CUT, side="left")),
                             "Ride_Attack_R": ("saddle_cut", dict(RIDER_SADDLE_CUT, side="right")),
                             "Ride_Death": ("saddle_fall", {"seat_drop": SKELETON_HORSE_SEAT_DROP, "seat_height": 0.87,
                                                            "side": "left", "source": "Death"}),
                             "Ride_Death_R": ("saddle_fall", {"seat_drop": SKELETON_HORSE_SEAT_DROP, "seat_height": 0.87,
                                                              "side": "right", "source": "Death", "aside": 2.4,
                                                              "release_aside": 0.8, "heading": 10.0, "haft_floor": 0.14})}
        # (off the right flank he lands where the horse's legs come down as it rolls onto its left side: pushed out
        # 0.8 m by the release, lying 2.4 m out, his body along the horse's (the head back) - not his feet to its hooves)
    if _character.name == "obsidian_golem":
        _character.unspin = ("Attack_Light_1", "Attack_Light_2")
        _character.append = {"Attack_Light_1": "Punch_Strike"}
        # (the review of the enemies, 2026-12-13: the leap's two fists came down 1 m to its right, the punch over the
        # king's head: the whole body turned 12 degrees to its left through the leap's wind-up and back as it rises
        # from the crash, the two arms brought in together through the crash (turned 25 degrees alone, the left fist
        # came down 0.95 m to its left and the right one wide: they straddled the king); the punching arm lowered 18
        # degrees through the strike)
        crash = ((0.0, 0.0), (0.3, 0.0), (0.4, 1.0), (0.55, 1.0), (0.7, 0.0), (1.0, 0.0))
        _character.passes = {
            "Attack_Heavy": [("arm_turn", {"bone": "Hips", "about": "up", "degrees": 12.0,
                                           "keys": ((0.0, 0.0), (0.06, 0.0), (0.3, 1.0), (0.62, 1.0), (0.9, 0.0), (1.0, 0.0))}),
                             ("arm_turn", {"bone": "UpperArm_R", "about": "up", "degrees": 25.0, "keys": crash}),
                             ("arm_turn", {"bone": "UpperArm_L", "about": "up", "degrees": -25.0, "keys": crash}),
                             ("golem_eased_rise", {"start": 0.10, "end": 0.20})],
            "Attack_Light_1": ("arm_turn", {"bone": "UpperArm_R", "about": "right", "degrees": -18.0,
                                            "keys": ((0.0, 0.0), (0.22, 0.0), (0.36, 1.0), (0.58, 1.0), (0.8, 0.0), (1.0, 0.0))})}
        # (the cultist's steps hold its staff arm up and walk side-on: the golem's own hunched upper body over them)
        import keyed_moves
        keyed_moves.PASSES["golem_upper_body_from"] = golem_upper_body_from
        keyed_moves.PASSES["golem_eased_rise"] = golem_eased_rise
        keyed_moves.PASSES["weighted_backstep"] = weighted_backstep
        _character.reverse = ("Walk_Back", "Backstep")
        for _name in ("Strafe_Left", "Strafe_Right"):
            _character.passes[_name] = ("golem_upper_body_from", {})
        # (the review of round 5: the walk played backwards stood it 0.26 m over its stance and glided - a step back
        # keyed over the stance, the back foot planted at its middle with a 0.1 m dip into it)
        _character.passes["Backstep"] = ("weighted_backstep", {})
        # (the fourth review: its flinch and stagger start upright, arms crossed, off its hunched stance)
        _character.settle = {"Hit": (0.2, 0.25), "Parried": (0.2, 0.25), "Backstep": (0.05, 0.08)}
        # (the review of the enemies' round 1, 2026-12-13: its leap carried it 3.1 m and its swipe 1.2 m - from its
        # attack distance both ended with the king inside its chest. They carry it a little now (0.3 and 0.5 m), and the
        # engine's lunge brings it to its reach from wherever the king stands: build_scene's attack_reach)
        # (the review of round 2: the swipe still stepped in 0.36 m and its forearm passed through the king's chest - it
        # steps ~0.15 m, its follow-through ~0.25 m further out)
        _character.root_scale = {"Attack_Heavy": 0.1, "Attack_Light_2": 0.126}
import keyed_moves  # noqa: E402
keyed_moves.PASSES["yanked_by_chain"] = yanked_by_chain
for _character in CHARACTERS:
    if _character.name in ("hollow_knight", "gods_cultist"):
        # (dragged in by the king's chain: turned to face ahead as its Idle is, keyed by yanked_by_chain, its end eased
        # into the Idle the game blends to)
        _character.turn_ahead = tuple(_character.turn_ahead) + ("Tether_Pulled",)
        _character.settle["Tether_Pulled"] = (0.0, 0.15)
        _character.passes = dict(_character.passes or {})
        # (the cultist's free arm is the right one, its left fist keeps the staff upright; the knight's sword arm is
        # thrown less)
        _arms = ({"UpperArm_R": (55.0, 30.0)} if _character.name == "gods_cultist"
                 else {"UpperArm_L": (55.0, 30.0), "UpperArm_R": (25.0, 25.0)})
        _character.passes["Tether_Pulled"] = ("yanked_by_chain", {"arms": _arms})
keyed_moves.PASSES.update(god_robe_weights=god_robe_weights, god_lead_in=god_lead_in, god_ease_span=god_ease_span,
                          god_planted_steps=god_planted_steps, god_cap_wrists=god_cap_wrists, god_slam=god_slam)
for _character in CHARACTERS:
    if _character.name == "god_of_chains":
        # (the review of his clips, 2026-12-16: see the god_ passes above; the wrists capped at 55 degrees)
        _steps = ("god_planted_steps", {})
        _wrists = ("god_cap_wrists", {"most": 55.0})
        _character.passes = {
            "Idle": ("god_robe_weights", {}),
            "Attack_Light_1": [_steps, _wrists],
            "Attack_Light_2": [_steps, _wrists],
            "Attack_Light_3": [("god_lead_in", {"frames": 10}), _steps, _wrists],
            "Attack_Heavy": [("god_slam", {}), _steps, _wrists],
            # (the left arm swung in one frame at 0.59)
            "Attack_Heavy_2": [("god_ease_span", {"span": (0.568, 0.624)}), _steps, _wrists],
            "Death": ("god_planted_steps", {"within": (0.0, 0.5)}),
            # (the battle cry's flick of the left hand: over a quarter of a second)
            "Taunt": [("god_ease_span", {"span": (0.12, 0.23)}), _wrists]}
for _character in CHARACTERS:
    _character.straight_spine = True
    # (brighter textures went pink and pale under the game's violet light and painted grade)
    _character.brightness = min(_character.brightness, 1.2)


# The king made again (2026-12-02): his model generated in parts (Meshy Smart Topology: the body, the cape, the
# tabard and the plates apart) and rigged by rig_parts.py on his Mixamo skeleton (the joints in the limbs' middle,
# the cape on three chains, the plates rigid, the weapon bone fitted into the fist), saved with its Idle as
# Generated/GraveCrown/grave_king_parts_rigged.glb. Every clip is finished by clip_finish.py: attacks retimed like
# Sekiro's (a kept wind-up, a short strike, a quick recovery), the weapon wrist bent at most 72 degrees, the blade kept
# out of the body (in every clip), the spins of the blows taken out, the left fist on the haft (sliding along it, the shoulder coming forward where the arm is short).
# The measures of every clip go into GraveKing/grave_king_clips.json
# (a quicker return to guard: an independent review found the recoveries "a slow, upright return to idle")
# (gentler than anim_polish's defaults: a long hit-stop froze the pose, a compressed strike jerked)
ATTACK_TIMING = {"wind_scale": 0.9, "strike_scale": 0.85, "hold": 1, "recovery_scale": 0.75}
# (the third review: the heavy's wind-up read twice over, its strike "held at mid-height" - a shorter wind-up, a faster
# strike, and the trunk bending into it: lean; the block "a plank held sideways" - now across the front of the chest)
HEAVY_TIMING = {"Attack_Heavy": {"wind_scale": 0.75, "strike_scale": 0.7, "hold": 2}}
# Blows keyed by hand over his guard, and passes over clips made otherwise (Tools/Blender/keyed_moves.py; the audit,
# 2026-12-05): their timing is keyed, not retimed
# the blade of the king's riding pose as the game plays it (x right, y forward, z up: up behind the right shoulder): the
# riding clip's own lies across his back and the finishing turns it out to here - the cuts from the saddle start and end
# on it (measured from the exported Ride_Idle)
RIDE_CARRY = (0.051, -0.748, 0.662)
# the crouch's low guard (keyed_moves.low_guard): the grip by the right hip, the point forward and down ~0.4 m off the
# ground, turned 40 degrees out to the right (clear of the right knee as it steps)
# (the user saw the sword jitter in the crouched walk: turned 30 degrees out, the blade still met the stepping right
# shin in 7 frames, and keep_blade_out turned the hand away frame by frame - 3-10 degrees a frame back and forth)
CROUCH_GUARD = {"grip": (0.43, 0.12, 0.02), "pitch": -110.0, "yaw": 40.0}
KING_KEYED = {"Attack_Light_1": ("diagonal_cut", {}), "Attack_Heavy_2": ("overhead_chop", {}),
              "Riposte": ("thrust", {"step": 0.2}), "Attack_Running": ("running_thrust", {}), "Roll": ("keyed_roll", {}),
              "Backstep": ("grounded", {}), "Knockback": ("thrown_back", {"travel": 0.65}),
              "Ride_Attack_L": ("saddle_cut", {"side": "left", "carry": RIDE_CARRY}),
              "Ride_Attack_R": ("saddle_cut", {"side": "right", "carry": RIDE_CARRY}),
              "Tether_Throw": ("tether_cast", {"part": "throw"}), "Tether_Zip": ("tether_cast", {"part": "zip"}),
              "Skill_Arc_1": ("arc_rising", {}), "Skill_Arc_2": ("arc_cleave", {}), "Skill_Arc_3": ("arc_finisher", {}),
              "Weapon_Transform": ("weapon_whirl", {}), "Skill_GraveWhirl": ("grave_whirl", {}),
              "Skill_Crownfall": ("crownfall", {}), "Chain_Light_1": ("chain_sweep", {}),
              "Chain_Light_2": ("chain_backhand", {}), "Chain_Light_3": ("chain_crack", {}),
              "Chain_Heavy": ("chain_lash", {}),
              # (the review of the stealth clips: the blade carried upright before the face, its tip a metre over his
              # head - a low guard of the crouch's own, the hilt at the right hip, the point forward and down, turned
              # out past the right knee; the walk's creeping 1.1 m steps re-strided to ~0.7 m)
              "Crouch_Idle": ("crouch", {"hips_to": 0.75, "guard": CROUCH_GUARD}),
              "Crouch_Walk": ("crouch", {"hips_to": 0.80, "stride": 0.58, "guard": CROUCH_GUARD}),
              "Attack_Stealth": ("stealth_thrust", {}),
              # climbing, keyed whole on the wall and the rope (keyed_moves.climb)
              "Climb_Hang": ("climb", {"move": "hang", "seconds": 2.0}),
              "Climb_Up": ("climb", {"move": "up", "seconds": 1.3}),
              "Climb_Down": ("climb", {"move": "up", "seconds": 1.3, "reverse": True}),
              "Climb_Shimmy_Left": ("climb", {"move": "shimmy", "seconds": 1.1, "direction": -1.0}),
              "Climb_Shimmy_Right": ("climb", {"move": "shimmy", "seconds": 1.1, "direction": 1.0}),
              "Climb_Over": ("climb", {"move": "over", "seconds": 1.6}),
              "Climb_Hop": ("climb", {"move": "hop", "seconds": 0.8}),
              "Climb_Drop": ("climb", {"move": "drop", "seconds": 0.7}),
              "Climb_Stab": ("climb", {"move": "stab", "seconds": 1.1}),
              "Rope_Climb": ("climb", {"move": "rope_climb", "seconds": 1.4}),
              "Rope_Hang": ("climb", {"move": "rope_hang", "seconds": 2.4})}
# (the coordinator's notes, 2026-12-12: his walk read as a skip - the great sword walk limps, one step 19 frames and
# the other 14, the standing foot up as the other lands, and played 1.4 times as fast to keep up with his 1.9 m/s:
# every walk re-strided, longer and even steps with the standing foot on the ground, played at about its own pace)
# (the steps aside less: their feet already wide apart, the hips sank 14 cm under the Idle's)
KING_KEYED.update({"Walk": ("restride", {"stride": 1.3}), "Walk_Back": ("restride", {"stride": 1.3}),
                   "Strafe_Left": ("restride", {"stride": 1.15}), "Strafe_Right": ("restride", {"stride": 1.15})})

# Attack_Light_1, 30 fps. At frames 4-5 the wrist passes within 7 cm of the
# shoulder, forcing the original two-bone IK through a pole reversal. Pull
# the clavicle back over frames 3-7 so the elbow can keep pointing outward.
# Parent-relative rotations (wxyz) fitted to the original wrist path between
# keys 2 and 8. Keep these in joint space because the rig has nonuniform scale.
CUT_WINDUP = {
    "Shoulder_R": (
        (-0.49271870, -0.60555487, 0.50894936, -0.36263223),
        (-0.38292709, -0.60564496, 0.53993510, -0.44162326),
        (-0.45532493, -0.59573003, 0.53765436, -0.38563290),
        (-0.51222971, -0.64262471, 0.48438366, -0.30004445),
        (-0.56702439, -0.62047314, 0.45536200, -0.29349936),
    ),
    "UpperArm_R": (
        (0.93365229, 0.31469117, 0.15858493, -0.06413806),
        (0.88909388, 0.39964444, -0.17313913, -0.14078080),
        (0.67315873, 0.54957081, -0.35643136, -0.34319954),
        (0.58195260, 0.53563819, -0.49655373, -0.35757138),
        (0.69694566, 0.55392408, -0.39480579, -0.22707541),
    ),
    "LowerArm_R": (
        (0.42598126, 0.61410144, 0.29835717, -0.59363490),
        (0.16742451, 0.20840567, 0.29680410, -0.91675702),
        (-0.07585644, -0.16940198, 0.11911955, -0.97537649),
        (-0.27453587, -0.28577846, -0.12045409, -0.91019313),
        (-0.29628006, -0.03994351, -0.21460119, -0.92982201),
    ),
    "Hand_R": (
        (0.97230261, 0.00634095, -0.21032461, -0.10173978),
        (0.98976738, 0.10138950, -0.08587445, 0.05202185),
        (0.99400139, 0.06201710, 0.04564220, 0.07766532),
        (0.92673515, -0.10355155, -0.20126157, 0.29988802),
        (0.84362017, -0.33728516, -0.32098367, 0.26741955),
    ),
}


KING_FINISHED = finish_character.FinishedCharacter(
    joint_keys={"Attack_Light_1": (3, CUT_WINDUP)},
    model="Tools/Blender/Generated/GraveCrown/grave_king_parts_rigged.glb",
    folder="GraveKing", name="grave_king", clips=KING,
    weapon="Projects/GraveCrown/res/Models/Characters/GraveKing/grave_greatsword.gltf",
    # (not the combo: retiming finds one strike, and the combo has three)
    polished={name: dict(ATTACK_TIMING, **HEAVY_TIMING.get(name, {})) for name in KING
              if (name.startswith("Attack") or name == "Riposte") and name not in KING_KEYED},
    keyed=KING_KEYED,
    # (the review of the hand-keyed roll: straightened, the wrist turned the tucked blade down into the ground)
    free_wrist=("Roll",),
    # (the audit, 2026-12-05: the third light cut stepped on 0.77 m after the second's lunge)
    # (the second review of his clips: the combo's steps still closed to 1.1-1.2 m between the bodies by the third cut,
    # heads clashing - the second cut steps half as far, the third ~0.1 m)
    root_scale={"Attack_Light_2": 0.5, "Attack_Light_3": 0.15},
    # (the chain's clips key the left fist themselves: off the haft and back onto it)
    one_hand=RIDING + ("Drink", "Death", "Tether_Throw", "Tether_Zip", "Climb_Stab"), in_guard=("Backstep",),
    # (climbing: the great sword is on his back, both hands on the wall or the rope)
    empty_hands=CLIMBING,
    # (made apart: they leave no pose behind for the clips finished after them - see FinishedCharacter.isolated)
    isolated=CLIMBING + ("Climb_Stab",),
    brightness=0.9,
    # (bone heat gave the left fist other weights than the right one: it tore at the fingers in every clip)
    mirror_hand="_R",
    # (the fists side by side on the grip: a hand's width apart, as a long sword is held)
    spacing=0.10,
    # (no clip whirls round any more: nothing is unspun; the weapon wrist only kept from its worst bends)
    wrist_most=115.0,
    # (the combo's cuts turn him 75 and 160 degrees: each cut starts and ends facing the enemy, the swing between stays)
    # (the diagonal cut's wind-up turns his back to the enemy: it starts and ends facing ahead)
    # (the audit, 2026-12-05: the dodge back turned the trunk 60 degrees away, the riposte's blade crossed the chest)
    face_ahead=("Attack_Light_3", "Backstep"),
    # (and its turn held within ~75 degrees in the middle: no whole turns to take out, the arms keep their swing)
    # (the fourth review: the dodge back turned him side-on mid-hop - held within ~55 degrees of ahead)
    unspin=("Attack_Light_3", "Backstep"),
    # (the third review: rising from the grave shrine ended with the sword in one fist across his hips - eased into
    # his guard over the last 40%)
    # (the fourth review: the light cuts ended cocked, the blade level behind his shoulder, and snapped into guard -
    # their recoveries eased into it over the last 30%)
    # (the audit, 2026-12-05: clips ended off his stance and the game blended into it in a few frames - the roll and
    # the dodge back end on it too)
    # (climbing over the top ends in his stance: eased into the Idle's own pose, its hands back on the grip)
    settle={"Stand_Up": 0.5, "Attack_Light_2": 0.3, "Attack_Light_3": 0.3, "Backstep": 0.3, "Climb_Over": 0.1,
            },
    lean=("Attack_Heavy",),
    across=("Block", "Block_Impact", "Parry", "Rest", "Stand_Up"),
    # (the fourth review: kneeling at the grave shrine the blade lay across his knees, through the thigh - planted
    # point down before him, both fists on the grip; rising, he pulls it up out of the ground into his own motion)
    # (the user, 2026-12-04 evening: blocking "twists his hand strangely" - the blade across towards the left shoulder
    # turned the wrist round: the blade nearly upright before his face, the grip lower, as the stance already holds it)
    across_settings={"Block": dict(ahead=0.4, aside=0.04, rise=-0.14, blade=(-0.35, 0.3, 0.9)),
                     "Block_Impact": dict(ahead=0.4, aside=0.04, rise=-0.14, blade=(-0.35, 0.3, 0.9)),
                     "Parry": dict(ahead=0.4, aside=0.04, rise=-0.14, blade=(-0.35, 0.3, 0.9)),
                     "Rest": dict(ahead=0.32, aside=0.0, rise=-0.22, blade=(0.0, 0.25, -1.0)),
                     "Stand_Up": dict(ahead=0.32, aside=0.0, rise=-0.22, blade=(0.0, 0.25, -1.0))},
    # (the fourth review: the parry held the block's pose for half the clip - a snap across and back)
    across_keys={"Parry": [(0.0, 0.0), (0.25, 1.0), (0.4, 1.0), (0.75, 0.0), (1.0, 0.0)],
                 # (the user: rising, the sword arm swung oddly - the clip's one-handed sweep of the blade through
                 # the legs: the grip stays planted until he is half up, then eases straight into his guard)
                 # (the user, 2026-12-04 evening: at the end of rising "the sword changes position quickly" - eased
                 # into his guard over 60% of the rise, not the last quarter)
                 "Stand_Up": [(0.0, 1.0), (0.3, 1.0), (0.9, 0.0), (1.0, 0.0)]},
    recoil={"Block_Impact": (-16.0, 0.07, ((0.0, 0.0), (0.15, 1.0), (1.0, 0.0))),
            "Parry": (6.0, 0.04, ((0.0, 0.0), (0.25, 1.0), (0.4, 1.0), (0.75, 0.0), (1.0, 0.0)))})


def main():
    arguments = enemies_generator.parse_arguments()
    for character in CHARACTERS:
        if not arguments.only or arguments.only == character.name:
            if character.name == KING_FINISHED.name:
                # the sword exported again with its grip where the fist holds it (before, only the body was made
                # again, and the sword kept the grip it was first exported with: held just above the pommel)
                enemies_generator.clear_scene()
                enemies_generator.load_weapon(character.right_hand, os.path.join(os.path.abspath(arguments.out), KING_FINISHED.folder),
                                              KING_FINISHED.brightness)
                enemies_generator.clear_scene()
                finish_character.make(KING_FINISHED, os.path.abspath(arguments.out))
                continue
            enemies_generator.make_enemy(character, arguments)
    print("GRAVE_CROWN_CHARACTERS_DONE")


if __name__ == "__main__":
    main()
