"""A crow for the engine's Flock (plan 24d, VISUAL_ALIVE_STUDY #2): a low poly body, head, beak, tail and two wings.

    python Projects/GraveCrown/Tools/crow_generator.py

Writes res/Models/Fauna/crow/crow.gltf (+ .bin, crow_diffuse.png). Forward is +Z, up +Y, the feet at y = 0, about
0.42 m from beak to tail. The wings are the vertices with |x| > WING_ROOT: the Flock shader folds them on the ground
and beats them in the air (their x scaled and turned around the body's long axis). Seen through the pixel filter at
640x360 a crow is a handful of pixels: its silhouette (wedge tail, beak, wings) matters, not detail.
"""
import json
import math
import os
import struct

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "res", "Models", "Fauna", "crow")
WING_ROOT = 0.045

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
    # The body: from the tail root (z -0.1) to the neck (z 0.12), a little hunched
    body = [ring(-0.10, 0.13, 0.035, 0.03), ring(-0.03, 0.13, 0.055, 0.05), ring(0.05, 0.14, 0.05, 0.05),
            ring(0.11, 0.17, 0.035, 0.035)]
    tube(body)
    # The head
    head = [ring(0.11, 0.17, 0.035, 0.035), ring(0.15, 0.2, 0.04, 0.038), ring(0.19, 0.2, 0.028, 0.026)]
    tube(head)
    # The beak: a cone out of the face (pale grey, its own color)
    cap(ring(0.19, 0.2, 0.028, 0.026), (0.0, 0.192, 0.255), u=0.75)
    cap(body[0], (0.0, 0.13, -0.12), outward=False)
    # The tail: a wedge fanning back
    two_sided((-0.012, 0.135, -0.09), (0.012, 0.135, -0.09), (0.05, 0.12, -0.2))
    two_sided((-0.012, 0.135, -0.09), (0.05, 0.12, -0.2), (-0.05, 0.12, -0.2))
    # The legs: thin wedges down to the feet
    for side in (-1, 1):
        x = side * 0.018
        two_sided((x, 0.1, 0.0), (x, 0.0, 0.02), (x, 0.0, -0.01), u=0.75)
    # The wings: from the shoulder out to a fingered tip (each a strip of triangles; |x| > WING_ROOT bends)
    for side in (-1, 1):
        s = side
        root_f, root_b = (s * 0.04, 0.165, 0.06), (s * 0.04, 0.16, -0.06)
        mid_f, mid_b = (s * 0.2, 0.17, 0.05), (s * 0.2, 0.165, -0.08)
        tip_f, tip_b = (s * 0.36, 0.165, 0.0), (s * 0.33, 0.16, -0.09)
        two_sided(root_f, root_b, mid_f)
        two_sided(root_b, mid_b, mid_f)
        two_sided(mid_f, mid_b, tip_f)
        two_sided(mid_b, tip_b, tip_f)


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
        "asset": {"version": "2.0", "generator": "crow_generator.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "crow", "mesh": 0}],
        "meshes": [{"name": "crow", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                                                     "indices": 3, "material": 0}]}],
        "materials": [{"name": "crow", "doubleSided": True,
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0,
                                                "roughnessFactor": 0.8}}],
        "textures": [{"source": 0}], "images": [{"uri": "crow_diffuse.png"}],
        "buffers": [{"uri": "crow.bin", "byteLength": len(data)}],
        "bufferViews": [{"buffer": 0, "byteOffset": offsets[k], "byteLength": sizes[k],
                         "target": 34963 if k == 3 else 34962} for k in range(4)],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3", "min": mins, "max": maxs},
            {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": count, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": len(indices), "type": "SCALAR"}],
    }
    open(os.path.join(OUT, "crow.bin"), "wb").write(data)
    json.dump(gltf, open(os.path.join(OUT, "crow.gltf"), "w"), indent=1)
    # Left half: the feathers (blue-black with a cold sheen), right half: the beak and legs (dark horn grey)
    image = Image.new("RGBA", (4, 4))
    for y in range(4):
        for x in range(4):
            image.putpixel((x, y), (28, 26, 38, 255) if x < 2 else (70, 66, 62, 255))
    image.save(os.path.join(OUT, "crow_diffuse.png"))
    print(f"crow: {count} vertices, {len(indices) // 3} triangles -> {OUT}")


if __name__ == "__main__":
    build()
    write()
