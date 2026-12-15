"""Pieces of broken things for the engine's Breakable (plan 24d, VISUAL_ALIVE_STUDY #3).

    python Projects/GraveCrown/Tools/debris_generator.py

Writes res/Models/Debris/<name>/<name>.gltf (+ .bin, _diffuse.png):
  debris_wood    - a splintered stave or plank (barrels, crates, chests, stools): 0.32 x 0.025 x 0.08 m, a jagged end
  debris_pottery - a curved shard of an urn or jug: about 0.14 m, a bent plate of clay
Low poly, flat shaded and two colored (a face and an edge color in the texture), as a few pixels read at 640x360.
"""
import json
import math
import os
import struct

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Mesh:
    def __init__(self):
        self.positions, self.normals, self.uvs, self.indices = [], [], [], []

    def tri(self, a, b, c, u):
        ux, uy, uz = (b[i] - a[i] for i in range(3))
        vx, vy, vz = (c[i] - a[i] for i in range(3))
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        length = math.sqrt(sum(x * x for x in n)) or 1.0
        n = tuple(x / length for x in n)
        base = len(self.positions)
        for p in (a, b, c):
            self.positions.append(p)
            self.normals.append(n)
            self.uvs.append((u, 0.5))
        self.indices.extend((base, base + 1, base + 2))

    def quad(self, a, b, c, d, u):
        self.tri(a, b, c, u)
        self.tri(a, c, d, u)

    def slab(self, outline, thickness, u_face=0.25, u_edge=0.75):
        """A flat plate of the 'outline' (x, z points, counter clockwise from above) 'thickness' thick, centered"""
        h = thickness / 2.0
        top = [(x, h, z) for x, z in outline]
        bottom = [(x, -h, z) for x, z in outline]
        for k in range(1, len(outline) - 1):
            self.tri(top[0], top[k + 1], top[k], u_face)
            self.tri(bottom[0], bottom[k], bottom[k + 1], u_face)
        n = len(outline)
        for k in range(n):
            self.quad(bottom[k], bottom[(k + 1) % n], top[(k + 1) % n], top[k], u_edge)


def wood():
    m = Mesh()
    # a stave: long, with a splintered point at one end and a broken step at the other
    m.slab([(-0.04, -0.16), (0.04, -0.16), (0.04, 0.1), (0.015, 0.16), (-0.005, 0.12), (-0.04, 0.14)], 0.025)
    return m, (74, 52, 36), (120, 92, 62)


def pottery():
    m = Mesh()
    # a curved shard: a bent plate (two slabs at an angle along a crease)
    left = [(-0.07, -0.05), (0.0, -0.06), (0.0, 0.06), (-0.06, 0.04)]
    m_left = Mesh()
    m_left.slab(left, 0.012)
    right = [(0.0, -0.06), (0.07, -0.03), (0.05, 0.05), (0.0, 0.06)]
    m_right = Mesh()
    m_right.slab(right, 0.012)
    bend = math.radians(25)
    for part, sign in ((m_left, -1), (m_right, 1)):
        for k in range(0, len(part.indices), 3):
            pts = []
            for i in part.indices[k:k + 3]:
                x, y, z = part.positions[i]
                # turn each half up around the crease (the z axis)
                c, s = math.cos(sign * bend), math.sin(sign * bend)
                pts.append((c * x - s * y, s * x + c * y, z))
            m.tri(*pts, part.uvs[part.indices[k]][0])
    return m, (96, 62, 48), (150, 112, 86)


def write(name, mesh, face, edge):
    out = os.path.join(ROOT, "res", "Models", "Debris", name)
    os.makedirs(out, exist_ok=True)
    data = b"".join(struct.pack("<3f", *p) for p in mesh.positions)
    data += b"".join(struct.pack("<3f", *n) for n in mesh.normals)
    data += b"".join(struct.pack("<2f", *t) for t in mesh.uvs)
    data += b"".join(struct.pack("<I", i) for i in mesh.indices)
    count = len(mesh.positions)
    sizes = [count * 12, count * 12, count * 8, len(mesh.indices) * 4]
    offsets = [sum(sizes[:k]) for k in range(4)]
    gltf = {
        "asset": {"version": "2.0", "generator": "debris_generator.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                                                   "indices": 3, "material": 0}]}],
        "materials": [{"name": name, "doubleSided": True,
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0,
                                                "roughnessFactor": 0.9}}],
        "textures": [{"source": 0}], "images": [{"uri": name + "_diffuse.png"}],
        "buffers": [{"uri": name + ".bin", "byteLength": len(data)}],
        "bufferViews": [{"buffer": 0, "byteOffset": offsets[k], "byteLength": sizes[k],
                         "target": 34963 if k == 3 else 34962} for k in range(4)],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3",
             "min": [min(p[i] for p in mesh.positions) for i in range(3)],
             "max": [max(p[i] for p in mesh.positions) for i in range(3)]},
            {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": count, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": len(mesh.indices), "type": "SCALAR"}],
    }
    open(os.path.join(out, name + ".bin"), "wb").write(data)
    json.dump(gltf, open(os.path.join(out, name + ".gltf"), "w"), indent=1)
    image = Image.new("RGBA", (4, 4))
    for y in range(4):
        for x in range(4):
            image.putpixel((x, y), face + (255,) if x < 2 else edge + (255,))
    image.save(os.path.join(out, name + "_diffuse.png"))
    print(f"{name}: {len(mesh.indices) // 3} triangles -> {out}")


if __name__ == "__main__":
    write("debris_wood", *wood())
    write("debris_pottery", *pottery())
