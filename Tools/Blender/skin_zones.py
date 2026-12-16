"""
Splits a generated character's single mesh into zones that must be skinned differently:
    body  - follows the skeleton's body bones (weights from bone heat on a closed copy of the body alone)
    cape  - cloth hanging behind the back: only the cape's bone chains and the chest
    loin  - cloth hanging in front of the hips: only the loin chain and the hips

Generated meshes (Meshy, TRELLIS) come as one fused shell: the cape grows out of the shoulders, the hem touches the
calves. Automatic weights then spread by distance across the parts (a calf weighted to the hips, a sleeve to the
cape). Here every vertex is first given a zone and only then weighted, inside its zone (the idea behind garment-aware
riggers: choose the chain first, weight inside it).

How a vertex is placed: the shell is welded at its UV seams; for every vertex two measures -
    thickness - how far a ray goes inward (against the normal) before leaving the shell: cloth is a thin sheet
    reach     - how far the vertex is from the nearest body bone (spine, legs, arms)
and where it is (behind the back, below the shoulder blades / in front of the hips, between the thighs). Thin,
far from the bones and in the cloth's region = cloth; the zones are cleaned (small islands swallowed by their
neighbours) so a zone is one piece.
"""

import bmesh
import bpy
import numpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

BODY_BONES_SKIP = ("Cape", "Loin", "Weapon", "Finger", "Head_End", "Toe_End")


def welded_copy(mesh, distance=0.0008):
    """A bmesh of the mesh in world space, welded at its seams, and for every original vertex its welded index"""
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bm.transform(mesh.matrix_world)
    originals = [v.co.copy() for v in bm.verts]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=distance)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    tree = KDTree(len(bm.verts))
    for v in bm.verts:
        tree.insert(v.co, v.index)
    tree.balance()
    mapping = numpy.array([tree.find(co)[1] for co in originals], dtype=numpy.int64)
    return bm, mapping


def thickness(bm, most=0.5):
    """Inward ray length per welded vertex (meters, capped at 'most')"""
    tree = BVHTree.FromBMesh(bm)
    result = numpy.full(len(bm.verts), most)
    for v in bm.verts:
        normal = v.normal
        if normal.length < 0.5:
            continue
        hit = tree.ray_cast(v.co - normal * 0.002, -normal, most)
        if hit[0] is not None:
            result[v.index] = (hit[0] - v.co).length
    return result


def body_segments(armature):
    matrix = armature.matrix_world
    names = [b.name for b in armature.data.bones if not b.name.startswith(BODY_BONES_SKIP)]
    heads = numpy.array([tuple(matrix @ armature.data.bones[n].head_local) for n in names])
    tails = numpy.array([tuple(matrix @ armature.data.bones[n].tail_local) for n in names])
    return names, heads, tails


def reach(points, heads, tails):
    """Distance of every point to the nearest of the segments, and which segment that is"""
    best = numpy.full(len(points), numpy.inf)
    nearest = numpy.zeros(len(points), dtype=numpy.int64)
    for k, (head, tail) in enumerate(zip(heads, tails)):
        along = tail - head
        length = max(float(along @ along), 1e-12)
        t = numpy.clip(((points - head) @ along) / length, 0.0, 1.0)
        distance = numpy.linalg.norm(points - (head + numpy.outer(t, along)), axis=1)
        closer = distance < best
        best[closer] = distance[closer]
        nearest[closer] = k
    return best, nearest


def smooth_labels(bm, labels, rounds=3):
    """Each round a vertex takes the most common label among itself and its neighbours (removes speckles)"""
    neighbours = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    for _ in range(rounds):
        new = labels.copy()
        for i, near in enumerate(neighbours):
            if not near:
                continue
            votes = numpy.bincount(numpy.append(labels[near], labels[i]), minlength=3)
            new[i] = int(numpy.argmax(votes))
        labels = new
    return labels


def swallow_small_islands(bm, labels, smallest=60):
    """A connected patch of one zone smaller than 'smallest' vertices takes its surroundings' zone"""
    seen = numpy.zeros(len(labels), dtype=bool)
    for start in range(len(labels)):
        if seen[start]:
            continue
        label = labels[start]
        patch, stack, border = [], [start], []
        seen[start] = True
        while stack:
            i = stack.pop()
            patch.append(i)
            for e in bm.verts[i].link_edges:
                j = e.other_vert(bm.verts[i]).index
                if labels[j] != label:
                    border.append(labels[j])
                elif not seen[j]:
                    seen[j] = True
                    stack.append(j)
        if len(patch) < smallest and border:
            labels[patch] = numpy.bincount(border, minlength=3).argmax()
    return labels


BODY, CAPE, LOIN = 0, 1, 2


def grow_from_seeds(bm, seeds):
    """Every vertex takes the label of the seed nearest along the surface (multi-source Dijkstra over the edges).
    'seeds' is a label per vertex, -1 = not a seed. The surface knows what distance alone cannot: a cape's edge
    hanging beside the arm is a step away from the rest of the cape, but far from the arm along the surface"""
    import heapq
    best = numpy.full(len(bm.verts), numpy.inf)
    labels = numpy.full(len(bm.verts), -1)
    queue = []
    for i in numpy.nonzero(seeds >= 0)[0].tolist():
        best[i] = 0.0
        labels[i] = seeds[i]
        queue.append((0.0, i))
    heapq.heapify(queue)
    while queue:
        distance, i = heapq.heappop(queue)
        if distance > best[i]:
            continue
        v = bm.verts[i]
        for e in v.link_edges:
            j = e.other_vert(v).index
            step = distance + e.calc_length()
            if step < best[j]:
                best[j] = step
                labels[j] = labels[i]
                heapq.heappush(queue, (step, j))
    labels[labels < 0] = BODY
    return labels


LIMB_BONES = ("Thigh", "Shin", "Foot", "Toe", "UpperArm", "LowerArm", "Hand", "Shoulder")
ARM_BONES = ("UpperArm", "LowerArm", "Hand", "Shoulder")


def find_zones(mesh, armature, thin=0.05, far=0.14, clear=0.1, limb_clear=0.2, arm_clear=0.11,
               sure_arm=0.07, sure_upper_arm=0.16, far_torso=0.3, sure_cloth=0.16, sure_loin=0.08):
    """Zone per original vertex (BODY, CAPE or LOIN) and the welded measures for pictures.
    'thin', 'far', 'clear' and 'limb_clear' are parts of twice the hips-to-chest distance (about a torso)"""
    bm, mapping = welded_copy(mesh)
    points = numpy.array([tuple(v.co) for v in bm.verts])
    bones = armature.data.bones
    matrix = armature.matrix_world
    hips = numpy.array(tuple(matrix @ bones["Hips"].head_local))
    chest = numpy.array(tuple(matrix @ bones["Chest"].head_local))
    scale = float(chest[2] - hips[2]) * 2.0
    names, heads, tails = body_segments(armature)
    depth = thickness(bm)
    distance, nearest = reach(points, heads, tails)
    limb = numpy.array([name.startswith(LIMB_BONES) for name in names])[nearest]
    arm = numpy.array([name.startswith(ARM_BONES) for name in names])[nearest]
    thigh_x = [float((matrix @ bones[n].head_local).x) for n in ("Thigh_L", "Thigh_R") if n in bones]
    half = (max(thigh_x) - min(thigh_x)) * 0.5 if len(thigh_x) == 2 else 0.1

    # cloth: a thin sheet or far from every bone, but never the armor around a limb (close to an arm or leg bone)
    torso = ~limb
    is_cloth = ((depth < thin * scale) & (distance > clear * scale)) | (distance > numpy.where(torso, far_torso, far) * scale)
    # (a cape hangs close beside the arms: only the armor hugging an arm stays with it)
    is_cloth &= ~(limb & ~arm & (distance < limb_clear * scale))
    is_cloth &= ~(arm & (distance < arm_clear * scale))
    # the character faces +Y: behind the spine's line, below the shoulder blades
    behind = (points[:, 1] < chest[1] - 0.06 * scale) & (points[:, 2] < chest[2] + 0.05 * scale)
    front = ((points[:, 1] > hips[1] + 0.04 * scale) & (points[:, 2] < hips[2])
             & (numpy.abs(points[:, 0] - hips[0]) < half * 0.9))
    # the feet and ankles are always body (the hem reaches them from behind)
    ankles = [float((matrix @ bones[n].head_local).z) for n in ("Foot_L", "Foot_R") if n in bones]
    if ankles:
        is_cloth &= points[:, 2] > max(ankles) + 0.02 * scale
    labels = numpy.full(len(points), BODY)
    labels[is_cloth & behind] = CAPE
    labels[is_cloth & front & ~behind] = LOIN
    # Only the sure vertices keep their zone (armor hugging a bone, cloth far from all); the rest grow from them
    seeds = numpy.full(len(points), -1)
    # body: all of it but the band around the arms where a cape's edge may hang
    # (cloth found at the sides - neither behind nor in front - is no seed: it grows into the zone it hangs from)
    upper = numpy.array([name.startswith(("UpperArm", "Shoulder")) for name in names])[nearest]
    unsure_arm = arm & (distance >= numpy.where(upper, sure_upper_arm, sure_arm) * scale)
    seeds[(labels == BODY) & ~is_cloth & ~unsure_arm] = BODY
    if ankles:
        seeds[points[:, 2] < max(ankles) + 0.02 * scale] = BODY
    seeds[(labels == CAPE) & (distance > sure_cloth * scale)] = CAPE
    seeds[(labels == LOIN) & (distance > sure_loin * scale)] = LOIN
    labels = grow_from_seeds(bm, seeds)
    labels = smooth_labels(bm, labels)
    labels = swallow_small_islands(bm, labels)
    bm.free()
    return labels[mapping], {"thickness": depth[mapping], "reach": distance[mapping], "scale": scale}
