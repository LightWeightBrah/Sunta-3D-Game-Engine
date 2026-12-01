"""
New skin weights for a rigged generated character, zone by zone (skin_zones): the skeleton and its clips stay.

    blender --background --factory-startup --python Tools/Blender/rerig.py -- \
        --model Projects/GraveCrown/res/Models/Characters/GraveKing/grave_king.gltf --out out/rerig/GraveKing

    body - bone heat solved on a closed (voxel) copy of the body zone alone, with only the body's bones: the cape and
           the loincloth are not in the copy, so they cannot pull the arms and legs (and the other way round)
    cape - a grid of bone chains (columns around the back x bones down), each vertex weighted by its place on the
           cape: between the two nearest columns and the two nearest joints; the top fades into the chest
    loin - one chain from the hips down, the top fading into the hips

The chains are named Cape_<column>_<n> and Loin_<n>: the engine swings them as spring bones (prefixes Cape_, Loin_).
Writes the rigged model (glTF, clips kept) and pictures of the zones into --out
"""

import argparse
import math
import os
import sys

import bmesh
import bpy
import numpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skin_zones  # noqa: E402
from skin_zones import BODY, CAPE, LOIN  # noqa: E402

CLOTH_PREFIXES = ("Cape", "Loin")
NOT_SKINNED = ("Weapon", "Head_End", "Toe_End")


def select_only(objects, active=None):
    bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = active or objects[0]


# ---------- body ----------

def body_proxy(mesh, zones, voxel_size):
    """A closed copy of the body zone (world space)"""
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bm.transform(mesh.matrix_world)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if zones[v.index] != BODY], context="VERTS")
    data = bpy.data.meshes.new("BodyProxy")
    bm.to_mesh(data)
    bm.free()
    proxy = bpy.data.objects.new("BodyProxy", data)
    bpy.context.scene.collection.objects.link(proxy)
    select_only([proxy])
    remesh = proxy.modifiers.new("Closed", "REMESH")
    remesh.mode = "VOXEL"
    remesh.voxel_size = voxel_size
    bpy.ops.object.modifier_apply(modifier=remesh.name)
    return proxy


def body_rig_copy(armature):
    """A copy of the armature with only the bones the body is skinned to"""
    rig = armature.copy()
    rig.data = armature.data.copy()
    bpy.context.scene.collection.objects.link(rig)
    rig.animation_data_clear()
    select_only([rig])
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in list(rig.data.edit_bones):
        if bone.name.startswith(CLOTH_PREFIXES + NOT_SKINNED):
            rig.data.edit_bones.remove(bone)
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def heat_on_proxy(proxy, rig, upscale=10.0):
    """Blender's automatic weights on the proxy (solved ten times bigger: the heat solver fails at a human's size)"""
    for target in (proxy, rig):
        target.scale = target.scale * upscale
        target.location = target.location * upscale
        select_only([target])
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    select_only([proxy, rig], active=rig)
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for modifier in list(proxy.modifiers):
        proxy.modifiers.remove(modifier)
    proxy.parent = None
    proxy.scale = (1.0 / upscale,) * 3
    select_only([proxy])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    covered = sum(1 for v in proxy.data.vertices if any(s.weight > 0.0 for s in v.groups))
    return covered / max(len(proxy.data.vertices), 1)


def transfer_weights(mesh, proxy):
    """Every vertex of the mesh takes the weights of the nearest point of the proxy"""
    for group in proxy.vertex_groups:
        if group.name not in mesh.vertex_groups:
            mesh.vertex_groups.new(name=group.name)
    select_only([mesh])
    transfer = mesh.modifiers.new("Weights", "DATA_TRANSFER")
    transfer.object = proxy
    transfer.use_vert_data = True
    transfer.data_types_verts = {"VGROUP_WEIGHTS"}
    transfer.vert_mapping = "POLYINTERP_NEAREST"
    transfer.layers_vgroup_select_src = "ALL"
    transfer.layers_vgroup_select_dst = "NAME"
    while mesh.modifiers.find(transfer.name) > 0:
        bpy.ops.object.modifier_move_up(modifier=transfer.name)
    bpy.ops.object.modifier_apply(modifier=transfer.name)


# ---------- cloth chains ----------

def add_chain(armature, names, joints, parent):
    select_only([armature])
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    inverse = armature.matrix_world.inverted()
    previous = bones[parent]
    for k, name in enumerate(names):
        bone = bones.new(name)
        bone.head = inverse @ Vector(joints[k])
        bone.tail = inverse @ Vector(joints[k + 1])
        bone.roll = 0.0
        bone.parent = previous
        bone.use_connect = k > 0
        previous = bone
    bpy.ops.object.mode_set(mode="OBJECT")


def remove_cloth_bones(armature):
    select_only([armature])
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in list(armature.data.edit_bones):
        if bone.name.startswith(CLOTH_PREFIXES):
            armature.data.edit_bones.remove(bone)
    bpy.ops.object.mode_set(mode="OBJECT")


def chain_joints(points, top, bottom, count, band):
    """Joints down a column of cloth: the middle of its points at each height (straight line where it has none)"""
    joints = []
    for j in range(count + 1):
        z = top - (top - bottom) * j / count
        near = points[numpy.abs(points[:, 2] - z) < band]
        if len(near) >= 5:
            joints.append((float(near[:, 0].mean()), float(near[:, 1].mean()), z))
        else:
            joints.append(None)
    known = [j for j in joints if j is not None]
    for j in range(len(joints)):
        if joints[j] is None:
            joints[j] = known[min(j, len(known) - 1)][:2] + (top - (top - bottom) * j / count,)
    return joints


def along_chain(z, top, bottom, count):
    """Joint-centred blend along a chain: [(bone index or -1 for the parent, weight)]"""
    t = (top - z) / max(top - bottom, 1e-6) * count
    if t <= 0.0:
        return [(-1, 1.0)]
    t = min(t, count - 1e-3)
    bone = int(t)
    fraction = t - bone
    # at a joint (fraction 0 or 1) the two bones meeting there share the vertex half and half
    if fraction < 0.5:
        return [(bone, 0.5 + fraction), (bone - 1, 0.5 - fraction)]
    if bone + 1 >= count:
        return [(bone, 1.0)]
    return [(bone, 1.5 - fraction), (bone + 1, fraction - 0.5)]


def weight_cloth(mesh, points, members, columns, top, bottom, count, parents, column_of):
    """Weights of cloth vertices to a grid of chains: 'column_of' gives each vertex its columns and their shares"""
    for index in members.tolist():
        z = points[index, 2]
        result = {}
        for column, column_share in column_of(index):
            for bone, share in along_chain(z, top[column], bottom[column], count):
                name = parents[column] if bone < 0 else columns[column][bone]
                result[name] = result.get(name, 0.0) + column_share * share
        vertex = mesh.data.vertices[index]
        for slot in list(vertex.groups):
            mesh.vertex_groups[slot.group].remove([index])
        for name, weight in result.items():
            group = mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)
            group.add([index], weight, "REPLACE")


def rig_cape(armature, mesh, points, zones, scale, columns_count=3, bones_count=4):
    members = numpy.nonzero(zones == CAPE)[0]
    if not len(members):
        return []
    matrix = armature.matrix_world
    chest = numpy.array(tuple(matrix @ armature.data.bones["Chest"].head_local))
    cape = points[members]
    # angle around the spine, 0 straight behind (the character faces +Y)
    angle = numpy.arctan2(cape[:, 0] - chest[0], -(cape[:, 1] - chest[1]))
    centers = [float(numpy.quantile(angle, (k + 0.5) / columns_count)) for k in range(columns_count)]
    nearest = numpy.argmin(numpy.abs(angle[:, None] - numpy.array(centers)[None, :]), axis=1)
    letters = "LMR" if columns_count == 3 else [str(k + 1) for k in range(columns_count)]
    columns, tops, bottoms, parents = [], [], [], []
    for k in range(columns_count):
        own = cape[nearest == k]
        top = float(numpy.quantile(own[:, 2], 0.97))
        bottom = float(numpy.quantile(own[:, 2], 0.03))
        joints = chain_joints(own, top, bottom, bones_count, band=0.06 * scale)
        names = [f"Cape_{letters[k]}_{n + 1}" for n in range(bones_count)]
        # all columns hang from the chest (tried: the side ones from the collarbones - the columns then part at the
        # hem whenever the shoulders move)
        parent = "Chest"
        add_chain(armature, names, joints, parent)
        parents.append(parent)
        columns.append(names)
        tops.append(top)
        bottoms.append(bottom)
    angle_of = dict(zip(members.tolist(), angle.tolist()))

    def column_of(index):
        a = angle_of[index]
        if a <= centers[0]:
            return [(0, 1.0)]
        if a >= centers[-1]:
            return [(columns_count - 1, 1.0)]
        for k in range(columns_count - 1):
            if centers[k] <= a <= centers[k + 1]:
                t = (a - centers[k]) / max(centers[k + 1] - centers[k], 1e-6)
                return [(k, 1.0 - t), (k + 1, t)]
        return [(0, 1.0)]

    weight_cloth(mesh, points, members, columns, tops, bottoms, bones_count, parents, column_of)
    return [name for names in columns for name in names]


def rig_loin(armature, mesh, points, zones, scale, bones_count=3):
    members = numpy.nonzero(zones == LOIN)[0]
    if not len(members):
        return []
    loin = points[members]
    top = float(numpy.quantile(loin[:, 2], 0.97))
    bottom = float(numpy.quantile(loin[:, 2], 0.03))
    joints = chain_joints(loin, top, bottom, bones_count, band=0.06 * scale)
    names = [f"Loin_{n + 1}" for n in range(bones_count)]
    add_chain(armature, names, joints, "Hips")
    weight_cloth(mesh, points, members, [names], [top], [bottom], bones_count, ["Hips"], lambda index: [(0, 1.0)])
    return names


def smooth_seams(mesh, zones, lowest, rings=4, rounds=12):
    """Weights averaged with the neighbours' near the borders between zones, where the cloth is fastened (above
    'lowest'): a cape grown out of the shoulders, cut
    from them by a hard change of bones, tears into long triangles along that line; spread over a few rings of
    vertices the change bends instead"""
    bm, mapping = skin_zones.welded_copy(mesh)
    count = len(bm.verts)
    first = numpy.full(count, -1)
    for original, welded in enumerate(mapping.tolist()):
        if first[welded] < 0:
            first[welded] = original
    names = [g.name for g in mesh.vertex_groups]
    weights = numpy.zeros((count, len(names)))
    for welded in range(count):
        for slot in mesh.data.vertices[int(first[welded])].groups:
            weights[welded, slot.group] = slot.weight
    zone = zones[first]
    edges = numpy.array([(e.verts[0].index, e.verts[1].index) for e in bm.edges])
    bm.free()
    seam = numpy.zeros(count, dtype=bool)
    across = zone[edges[:, 0]] != zone[edges[:, 1]]
    seam[edges[across].ravel()] = True
    # only where the cloth is fastened (above 'lowest'): lower down a cape only touches the legs and must not mix
    # with them
    heights = numpy.array([mesh.matrix_world @ mesh.data.vertices[int(i)].co for i in first])[:, 2]
    seam &= heights > lowest
    band = seam.copy()
    for _ in range(rings):
        grown = band.copy()
        grown[edges[band[edges[:, 0]], 1]] = True
        grown[edges[band[edges[:, 1]], 0]] = True
        band = grown & (heights > lowest - 0.05)
    degree = numpy.bincount(edges.ravel(), minlength=count).astype(float) + 1.0
    for _ in range(rounds):
        total = weights.copy()
        numpy.add.at(total, edges[:, 0], weights[edges[:, 1]])
        numpy.add.at(total, edges[:, 1], weights[edges[:, 0]])
        weights[band] = (total / degree[:, None])[band]
    changed = numpy.nonzero(band[mapping])[0]
    for original in changed.tolist():
        row = weights[mapping[original]]
        for slot in list(mesh.data.vertices[original].groups):
            mesh.vertex_groups[slot.group].remove([original])
        for g in numpy.nonzero(row > 0.005)[0].tolist():
            mesh.vertex_groups[g].add([original], float(row[g]), "REPLACE")
    return int(band.sum())


def finish(mesh, most_bones=4):
    select_only([mesh])
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=0.01)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=most_bones)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def keep_body_weights(mesh, zones, previous, below, least=0.5):
    """Body vertices go back to their earlier weights without the cloth bones (Mixamo's auto-rigger weights a fused
    armor shell hard and stiff - plates stay plates - where the heat spreads and crumples them). The heat weights stay
    where the earlier ones were mostly cloth (less than 'least' left for the body) and on the legs (below 'below':
    the earlier weights there had the calves on the hips, moved off the legs for the old single cape)"""
    kept = 0
    for index, slots in enumerate(previous):
        if zones[index] != BODY or (mesh.matrix_world @ mesh.data.vertices[index].co).z < below:
            continue
        body = [(name, weight) for name, weight in slots if not name.startswith(CLOTH_PREFIXES + NOT_SKINNED)]
        total = sum(weight for _, weight in body)
        if total < least:
            continue
        vertex = mesh.data.vertices[index]
        for slot in list(vertex.groups):
            mesh.vertex_groups[slot.group].remove([index])
        for name, weight in body:
            group = mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)
            group.add([index], weight / total, "REPLACE")
        kept += 1
    return kept


def rerig(mesh, armature, voxel_size=0.02, keep_old_body=True):
    """The whole step on a loaded character in its rest pose. Returns the zones and a short summary"""
    zones, measures = skin_zones.find_zones(mesh, armature)
    scale = measures["scale"]
    proxy = body_proxy(mesh, zones, voxel_size)
    rig = body_rig_copy(armature)
    covered = heat_on_proxy(proxy, rig)
    bpy.data.objects.remove(rig)
    print(f"[rerig] body heat covers {covered:.1%} of the proxy ({len(proxy.data.vertices)} vertices)", flush=True)
    names = {group.index: group.name for group in mesh.vertex_groups}
    previous = [[(names[slot.group], slot.weight) for slot in vertex.groups] for vertex in mesh.data.vertices]
    mesh.vertex_groups.clear()
    transfer_weights(mesh, proxy)
    bpy.data.objects.remove(proxy)
    hips_z = (armature.matrix_world @ armature.data.bones["Hips"].head_local).z
    kept = keep_body_weights(mesh, zones, previous, below=hips_z) if keep_old_body else 0
    remove_cloth_bones(armature)
    count = len(mesh.data.vertices)
    co = numpy.empty(count * 3)
    mesh.data.vertices.foreach_get("co", co)
    matrix = numpy.array(mesh.matrix_world)
    points = co.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
    cape = rig_cape(armature, mesh, points, zones, scale)
    loin = rig_loin(armature, mesh, points, zones, scale)
    chest_z = (armature.matrix_world @ armature.data.bones["Chest"].head_local).z
    seam = smooth_seams(mesh, zones, lowest=chest_z - 0.1 * scale)
    finish(mesh)
    unweighted = sum(1 for v in mesh.data.vertices if not any(s.weight > 0 for s in v.groups))
    summary = {"zones": numpy.bincount(zones, minlength=3).tolist(), "body_heat_cover": round(covered, 4),
               "cape_bones": cape, "loin_bones": loin, "seam_vertices": seam, "body_kept_old": kept, "unweighted": unweighted}
    print("[rerig]", summary, flush=True)
    return zones, summary


def export(armature, meshes, path):
    select_only([armature] + meshes, active=armature)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLTF_SEPARATE", use_selection=True, export_yup=True,
                              export_apply=False, export_texcoords=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_skins=True,
                              export_animations=True, export_animation_mode="ACTIONS")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", required=True)
    options = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    os.makedirs(options.out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(options.model))
    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == armature]
    if armature.animation_data:
        armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    bpy.context.scene.frame_set(0)
    for mesh in meshes:
        zones, _ = rerig(mesh, armature)
        numpy.save(os.path.join(options.out, f"zones_{mesh.name}.npy"), zones)
    export(armature, meshes, os.path.join(os.path.abspath(options.out), os.path.basename(options.model)))
    print("[rerig] done", flush=True)


if __name__ == "__main__":
    main()
