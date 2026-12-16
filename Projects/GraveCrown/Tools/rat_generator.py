"""A rat for the engine's Flock as a creature of the ground (is_ground; plan 24d, VISUAL_ALIVE_STUDY #17): a low poly
hunched body, a pointed head with ears, four stubby legs and a long thin tail.

    python Projects/GraveCrown/Tools/rat_generator.py

Writes res/Models/Fauna/rat/rat.gltf (+ .bin, rat_diffuse.png). Forward is +Z, up +Y, the feet at y = 0, about 0.42 m
from nose to tail tip. No wings: the Flock's 'wing_root' is set above its width so nothing bends. At 640x360 a rat is
a few dark pixels darting across a floor: the silhouette (hunch, tail) matters, not detail.
"""
import json
import math
import os
import struct

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "res", "Models", "Fauna", "rat")

positions, normals, uvs, indices = [], [], [], []


def tri(a, b, c, u=0.25):
    """One flat shaded triangle (its own vertices: hard facets read best in pixel art)"""
    ax, ay, az = a
    bx, by, bz = b
    cx, cy, cz = c
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    n = (nx / length, ny / length, nz / length)
    base = len(positions)
    for p in (a, b, c):
        positions.append(p)
        normals.append(n)
        uvs.append((u, 0.5))
    indices.extend((base, base + 1, base + 2))


def two_sided(a, b, c, u=0.25):
    tri(a, b, c, u)
    tri(a, c, b, u)


def ring(z, y, rx, ry, sides=6):
    return [(rx * math.cos(2 * math.pi * k / sides), y + ry * math.sin(2 * math.pi * k / sides), z) for k in range(sides)]


def tube(rings, u=0.25):
    for r0, r1 in zip(rings, rings[1:]):
        n = len(r0)
        for k in range(n):
            a, b = r0[k], r0[(k + 1) % n]
            c, d = r1[k], r1[(k + 1) % n]
            tri(a, c, b, u)
            tri(b, c, d, u)


def cap(r, tip, u=0.25, outward=True):
    n = len(r)
    for k in range(n):
        if outward:
            tri(r[k], tip, r[(k + 1) % n], u)
        else:
            tri(r[k], r[(k + 1) % n], tip, u)


def build():
    # The body: a hunched oval from the rump (z -0.09) to the neck (z 0.06)
    body = [ring(-0.09, 0.04, 0.02, 0.018), ring(-0.06, 0.055, 0.038, 0.038), ring(-0.01, 0.06, 0.042, 0.042),
            ring(0.04, 0.05, 0.032, 0.032), ring(0.07, 0.045, 0.022, 0.022)]
    tube(body)
    cap(body[0], (0.0, 0.035, -0.1), outward=False)
    # The head: a cone to the nose, two round ears
    cap(body[-1], (0.0, 0.035, 0.13))
    for side in (-1, 1):
        two_sided((side * 0.012, 0.062, 0.07), (side * 0.03, 0.085, 0.065), (side * 0.025, 0.06, 0.058), u=0.75)
    # The legs: four short wedges
    for x, z in ((-0.025, 0.04), (0.025, 0.04), (-0.028, -0.05), (0.028, -0.05)):
        two_sided((x, 0.035, z + 0.012), (x, 0.0, z + 0.01), (x, 0.0, z - 0.012))
    # The tail: a thin strip curling a little to one side, tapering
    points = [(0.0, 0.035, -0.1), (0.01, 0.02, -0.16), (0.025, 0.012, -0.22), (0.03, 0.008, -0.29)]
    widths = [0.008, 0.006, 0.004, 0.001]
    for (a, wa), (b, wb) in zip(zip(points, widths), zip(points[1:], widths[1:])):
        two_sided((a[0] - wa, a[1], a[2]), (a[0] + wa, a[1], a[2]), (b[0] + wb, b[1], b[2]), u=0.75)
        two_sided((a[0] - wa, a[1], a[2]), (b[0] + wb, b[1], b[2]), (b[0] - wb, b[1], b[2]), u=0.75)


def write():
    os.makedirs(OUT, exist_ok=True)
    data = b"".join(struct.pack("<3f", *p) for p in positions)
    data += b"".join(struct.pack("<3f", *n) for n in normals)
    data += b"".join(struct.pack("<2f", *t) for t in uvs)
    data += b"".join(struct.pack("<I", i) for i in indices)
    count = len(positions)
    sizes = [count * 12, count * 12, count * 8, len(indices) * 4]
    offsets = [0, sizes[0], sizes[0] + sizes[1], sizes[0] + sizes[1] + sizes[2]]
    mins = [min(p[i] for p in positions) for i in range(3)]
    maxs = [max(p[i] for p in positions) for i in range(3)]
    gltf = {
        "asset": {"version": "2.0", "generator": "rat_generator.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "rat", "mesh": 0}],
        "meshes": [{"name": "rat", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                                                     "indices": 3, "material": 0}]}],
        "materials": [{"name": "rat", "doubleSided": True,
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0,
                                                "roughnessFactor": 0.8}}],
        "textures": [{"source": 0}], "images": [{"uri": "rat_diffuse.png"}],
        "buffers": [{"uri": "rat.bin", "byteLength": len(data)}],
        "bufferViews": [{"buffer": 0, "byteOffset": offsets[k], "byteLength": sizes[k],
                         "target": 34963 if k == 3 else 34962} for k in range(4)],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3", "min": mins, "max": maxs},
            {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": count, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": len(indices), "type": "SCALAR"}],
    }
    open(os.path.join(OUT, "rat.bin"), "wb").write(data)
    json.dump(gltf, open(os.path.join(OUT, "rat.gltf"), "w"), indent=1)
    # Left half: the fur (dark grey-brown), right half: the ears, feet and tail (pale dirty pink-grey)
    image = Image.new("RGBA", (4, 4))
    for y in range(4):
        for x in range(4):
            image.putpixel((x, y), (52, 44, 40, 255) if x < 2 else (96, 78, 76, 255))
    image.save(os.path.join(OUT, "rat_diffuse.png"))
    print(f"rat: {count} vertices, {len(indices) // 3} triangles -> {OUT}")


if __name__ == "__main__":
    build()
    write()
