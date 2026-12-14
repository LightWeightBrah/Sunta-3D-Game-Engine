"""The king's wrist chain as it flies (the engine's Tether 'chainEntity'): a spectral chain of violet fire, 1 m long
along +Y from its origin, stretched by the engine from the hand to the hooked enemy. Thin twisted strands (they stay
readable when stretched, where solid links would turn into long ovals).

Run: blender --background --factory-startup --python Projects/GraveCrown/Tools/wrist_chain_generator.py
"""
import math
import os

import bpy

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "res", "Models", "Props", "wrist_chain")
STRANDS = 3
STRAND_RADIUS = 0.012
TWIST_RADIUS = 0.016
SEGMENTS = 24
SIDES = 6


def strand_mesh():
    verts, faces = [], []
    for strand in range(STRANDS):
        base = len(verts)
        for i in range(SEGMENTS + 1):
            y = i / SEGMENTS
            # (the strands wind round each other: two turns a meter, so a stretched chain still looks twisted)
            angle = 2.0 * math.pi * (strand / STRANDS + 2.0 * y)
            cx, cz = TWIST_RADIUS * math.cos(angle), TWIST_RADIUS * math.sin(angle)
            for s in range(SIDES):
                a = 2.0 * math.pi * s / SIDES
                verts.append((cx + STRAND_RADIUS * math.cos(a), y, cz + STRAND_RADIUS * math.sin(a)))
        for i in range(SEGMENTS):
            for s in range(SIDES):
                a = base + i * SIDES + s
                b = base + i * SIDES + (s + 1) % SIDES
                faces.append((a, b, b + SIDES, a + SIDES))
    mesh = bpy.data.meshes.new("wrist_chain")
    mesh.from_pydata(verts, [], faces)
    # (a UV map, even a flat one: without it the textures are exported with texCoord -1 and the engine's loader
    # refuses the model)
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        uv.data[loop.index].uv = (0.5, verts[loop.vertex_index][1])
    mesh.update()
    return mesh


def texture(name, color):
    image = bpy.data.images.new(name, 4, 4)
    image.pixels = list(color) * 16
    image.filepath_raw = os.path.join(OUT_DIR, name + ".png")
    image.file_format = "PNG"
    image.save()
    return image


def material():
    mat = bpy.data.materials.new("wrist_chain")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes["Principled BSDF"]
    diffuse = nodes.new("ShaderNodeTexImage")
    diffuse.image = texture("wrist_chain_diffuse", (0.10, 0.06, 0.14, 1.0))
    glow = nodes.new("ShaderNodeTexImage")
    glow.image = texture("wrist_chain_emissive", (0.75, 0.35, 1.0, 1.0))
    mat.node_tree.links.new(diffuse.outputs["Color"], bsdf.inputs["Base Color"])
    mat.node_tree.links.new(glow.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    return mat


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    obj = bpy.data.objects.new("wrist_chain", strand_mesh())
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material())
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # (Blender's Y is the glTF's -Z: the strands are made along Blender's Z so they run along the engine's +Y)
    obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.ops.object.transform_apply(rotation=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT_DIR, "wrist_chain.gltf"), export_format="GLTF_SEPARATE",
                              use_selection=True, export_yup=True)
    print("wrist chain ->", OUT_DIR)


main()
