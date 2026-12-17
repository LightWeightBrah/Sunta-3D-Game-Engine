"""Handholds on the Earth Titan's climbing faces: rows of jutting stones, one row per rung of the climb (plan item 28).

    python Projects/GraveCrown/Tools/handholds_generator.py

Writes res/Models/Titan/<name>/<name>.gltf (+ .bin, _diffuse.png), each in its climbable's own frame (x right, y up,
z out of the face, the hold's plane at z 0; meters, the climbable's middle at the origin):
  titan_holds_plate  - the two back plates (TitanBackPlateLow / High), on titan_plate_a's face
  titan_holds_shrine - the front of the shrine's slab (TitanShrineClimb)

A flat vertical face can't be climbed: the king's hands need something to close on (the user, 2026-12-17). The
climbables are rungs (ClimbableComponent.holdSpacing, 0.26 m): stopped, the king settles with his hands on a rung, and
his climbing loop (Climb_Up: a 0.52 m stride, one hand after the other) closes a hand every 0.26 m - 0.073 m over a
rung. So a row of stones on every rung, its top between the two (0.036 m over the rung), with no gap a fist could
close on air in: the stones of a row overlap. They follow the face they stand on (titan_plate_a's recessed panel, its
iron band at the top, its broken lower edge: read off its mesh), run back into it and stand 3 cm out past the hold's
plane, where the fists are. Rows over the band's raised top are left out (the band's edge is the hold there), and so
are stones over a hole in the plate. Low poly, flat shaded, in a stone texture of the plate's own greys and browns.
"""
import json
import math
import os
import random
import struct

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TITAN = os.path.join(ROOT, "res", "Models", "Titan")

# Shared with titan_layout.py: the rungs' spacing, where a row's top stands over its rung, the plates' hold plane (the
# climbable's z, meters out from the plate's back)
HOLD_SPACING = 0.26
ROW_OVER_RUNG = 0.036
PLATE_HOLD_FACE = 0.78
NOSE_PAST_PLANE = 0.03     # a stone's front edge past the hold's plane (the fists' knuckles on the plane)
MOST_DEPTH = 0.26          # no shelf deeper than this from the hold's plane back to the face: over a hole, no stone


def plate_face():
    """The front of titan_plate_a as seen from its climbable: f(x, y) -> its z in the hold's frame (None: no plate
    there). The plate is placed turned 180 degrees about up, its outside at the mesh's -z"""
    folder = os.path.join(TITAN, "titan_plate_a")
    gltf = json.load(open(os.path.join(folder, "titan_plate_a.gltf")))
    data = open(os.path.join(folder, "titan_plate_a.bin"), "rb").read()
    accessors, views = gltf["accessors"], gltf["bufferViews"]
    points = np.frombuffer(data, "<f4", accessors[0]["count"] * 3, views[0]["byteOffset"]).reshape(-1, 3)
    kind = "<u2" if accessors[3]["componentType"] == 5123 else "<u4"
    tris = np.frombuffer(data, kind, accessors[3]["count"], views[3]["byteOffset"]).reshape(-1, 3)
    a, b, c = points[tris[:, 0]], points[tris[:, 1]], points[tris[:, 2]]
    e0, e1 = c[:, :2] - a[:, :2], b[:, :2] - a[:, :2]
    d00, d01, d11 = (e0 * e0).sum(1), (e0 * e1).sum(1), (e1 * e1).sum(1)
    den = d00 * d11 - d01 * d01
    den[den == 0] = 1e-12
    cache = {}

    def face(x, y):
        key = (round(x, 2), round(y, 2))
        if key not in cache:
            p = np.array([-key[0], key[1]])
            e2 = p - a[:, :2]
            d20, d21 = (e2 * e0).sum(1), (e2 * e1).sum(1)
            u = (d11 * d20 - d01 * d21) / den
            v = (d00 * d21 - d01 * d20) / den
            inside = (u >= 0) & (v >= 0) & (u + v <= 1)
            if not inside.any():
                cache[key] = None
            else:
                z = a[inside, 2] + u[inside] * (c[inside, 2] - a[inside, 2]) + v[inside] * (b[inside, 2] - a[inside, 2])
                cache[key] = float(-z.min()) - PLATE_HOLD_FACE
        return cache[key]
    return face


def rungs(low, high):
    """The rungs' heights (multiples of the spacing) from 'low' to 'high' (meters from the middle)"""
    first = math.ceil(low / HOLD_SPACING - 1e-6)
    last = math.floor(high / HOLD_SPACING + 1e-6)
    return [k * HOLD_SPACING for k in range(first, last + 1)]


class Mesh:
    def __init__(self):
        self.positions, self.normals, self.uvs, self.indices = [], [], [], []

    def tri(self, a, b, c):
        ux, uy, uz = (b[i] - a[i] for i in range(3))
        vx, vy, vz = (c[i] - a[i] for i in range(3))
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        length = math.sqrt(sum(x * x for x in n)) or 1.0
        n = tuple(x / length for x in n)
        base = len(self.positions)
        for p in (a, b, c):
            self.positions.append(p)
            self.normals.append(n)
            # (the stone texture laid on from the front and from above: 0.7 m a tile)
            self.uvs.append((p[0] / 0.7, (p[1] - p[2]) / 0.7))
        self.indices.extend((base, base + 1, base + 2))

    def quad(self, a, b, c, d):
        self.tri(a, b, c)
        self.tri(a, c, d)


def section(rng, top, nose, back, tall):
    """A stone's cross-section (y, z), from its buried top round its front to its buried underside: a top 1-2 cm
    higher at the face than at the front edge, a blunt nose, an underside slanting back into the face"""
    j = lambda s: rng.uniform(-s, s)
    depth = nose - back
    return [(top + 0.015 + j(0.006), back),
            (top + j(0.005), back + depth * 0.6),
            (top - 0.012 + j(0.004), nose),
            (top - tall * 0.45 + j(0.008), nose - 0.006 + j(0.005)),
            (top - tall * 0.8 + j(0.01), back + depth * 0.45),
            (top - tall + j(0.01), back)]


def stone(mesh, rng, face, x0, x1, top, tall):
    """One stone of a row from x0 to x1 (False: no stone fits - over a hole, or the face stands out past the hold)"""
    samples = [face(x0 + (x1 - x0) * k / 4.0, top - tall * f) for k in range(5) for f in (0.0, 0.5, 1.0)]
    if any(s is None for s in samples):
        return False
    # (a rivet's head or two may stand through a stone)
    deepest, front = min(samples), sorted(samples)[-3]
    if front > NOSE_PAST_PLANE or deepest < -MOST_DEPTH:
        return False
    back = deepest - 0.05
    # (on the iron band, a hair proud of the plane, they stand 4 cm off it)
    nose = max(NOSE_PAST_PLANE, front + 0.04) + rng.uniform(-0.008, 0.012)
    slices = max(2, int((x1 - x0) / 0.2) + 1)
    # (each stone tipped a little: the rows' lines break up)
    tilt = rng.uniform(-0.022, 0.022)
    rings = []
    for k in range(slices + 1):
        x = x0 + (x1 - x0) * k / slices + (rng.uniform(-0.025, 0.025) if 0 < k < slices else 0.0)
        # (the ends narrow and sink back: a broken stone, not a sawn beam)
        inner = 0 < k < slices
        lean = tilt * (2.0 * k / slices - 1.0)
        ring = section(rng, top + lean - (0.0 if inner else 0.015), nose if inner else back + (nose - back) * 0.5, back,
                       tall if inner else tall * 0.8)
        rings.append([(x, y, z) for y, z in ring])
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a) - 1):
            mesh.quad(a[i], a[i + 1], b[i + 1], b[i])
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        for i in range(1, len(ring) - 1):
            a, b, c = ring[0], ring[i], ring[i + 1]
            mesh.tri(*((a, c, b) if flip else (a, b, c)))
    return True


def row(mesh, rng, face, half_width, top, ragged=0.0):
    """The stones of one rung across the face, each overlapping the next by 4-7 cm (no gap for a fist), the joints at
    random places; now and then a big block standing down toward the next rung (the rows don't read as a grille).
    'ragged': each row runs on past the hands' reach by up to this much at either end (no clean-cut rectangle)"""
    x = -half_width - rng.uniform(0.0, 0.25) - rng.uniform(0.0, ragged)
    half_width = half_width + rng.uniform(0.0, ragged)
    while x < half_width - 0.05:
        big = rng.random() < 0.22
        length = rng.uniform(0.28, 0.5) if big else rng.uniform(0.34, 0.66)
        end = min(x + length, half_width)
        if half_width - end < 0.16:
            end = half_width
        tall = rng.uniform(0.16, 0.23) if big else rng.uniform(0.07, 0.13)
        stone(mesh, rng, face, max(x, -half_width), end, top + rng.uniform(-0.015, 0.015), tall)
        x = end - rng.uniform(0.04, 0.07)


def build(face, half_width, heights, seed, ragged=0.0):
    rng = random.Random(seed)
    mesh = Mesh()
    for rung in heights:
        row(mesh, rng, face, half_width, rung + ROW_OVER_RUNG, ragged)
    return mesh


# The stones' tones: titan_plate_a's greys and warm browns, titan_shrine's cool greys (their textures, quantized)
PLATE_TONES = [(35, 33, 32), (43, 40, 38), (58, 48, 43), (66, 54, 48), (80, 65, 57)]
SHRINE_TONES = [(45, 45, 49), (59, 58, 63), (67, 65, 72), (73, 71, 78), (83, 81, 88)]


def stone_texture(path, seed, tones):
    """64 x 64, tiling: the tones in patches (value noise), a few dark seams"""
    rng = random.Random(seed)
    size, cells = 64, 8
    grid = [[rng.random() for _ in range(cells)] for _ in range(cells)]
    seam = tuple(max(0, c - 16) for c in tones[0]) + (255,)
    image = Image.new("RGBA", (size, size))
    for py in range(size):
        for px in range(size):
            gx, gy = px * cells / size, py * cells / size
            x0, y0 = int(gx), int(gy)
            fx, fy = gx - x0, gy - y0
            fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
            v = lambda i, j: grid[(y0 + j) % cells][(x0 + i) % cells]
            value = (v(0, 0) * (1 - fx) + v(1, 0) * fx) * (1 - fy) + (v(0, 1) * (1 - fx) + v(1, 1) * fx) * fy
            value = min(0.999, max(0.0, value + rng.uniform(-0.12, 0.12)))
            image.putpixel((px, py), tones[int(value * len(tones))] + (255,))
    for _ in range(5):
        x, y = rng.randrange(size), rng.randrange(size)
        for _ in range(rng.randint(8, 18)):
            image.putpixel((x % size, y % size), seam)
            x += rng.choice((-1, 0, 1, 1))
            y += rng.choice((0, 1))
    image.save(path)


def write(name, mesh, tones):
    out = os.path.join(TITAN, name)
    os.makedirs(out, exist_ok=True)
    data = b"".join(struct.pack("<3f", *p) for p in mesh.positions)
    data += b"".join(struct.pack("<3f", *n) for n in mesh.normals)
    data += b"".join(struct.pack("<2f", *t) for t in mesh.uvs)
    data += b"".join(struct.pack("<I", i) for i in mesh.indices)
    count = len(mesh.positions)
    sizes = [count * 12, count * 12, count * 8, len(mesh.indices) * 4]
    offsets = [sum(sizes[:k]) for k in range(4)]
    gltf = {
        "asset": {"version": "2.0", "generator": "handholds_generator.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                                                   "indices": 3, "material": 0}]}],
        "materials": [{"name": name, "doubleSided": True,
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0,
                                                "roughnessFactor": 0.9}}],
        "samplers": [{"magFilter": 9728, "minFilter": 9728, "wrapS": 10497, "wrapT": 10497}],
        "textures": [{"source": 0, "sampler": 0}], "images": [{"uri": name + "_diffuse.png"}],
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
    with open(os.path.join(out, name + ".bin"), "wb") as file:
        file.write(data)
    with open(os.path.join(out, name + ".gltf"), "w") as file:
        json.dump(gltf, file, indent=1)
    stone_texture(os.path.join(out, name + "_diffuse.png"), len(name), tones)
    print(f"{name}: {len(mesh.indices) // 3} triangles -> {out}")


if __name__ == "__main__":
    # the plates: hands at u +-0.27 round a hold of half width 2.15
    write("titan_holds_plate", build(plate_face(), 2.45, rungs(-1.6, 1.6), 11), PLATE_TONES)
    # the shrine's slab: its front a flat face 5 cm behind the hold's plane, from 0.87 m under the climbable's middle
    # up to its top edge at 1.2 (the edge itself is the last hold)
    slab = lambda x, y: -0.05 if -0.87 <= y <= 1.2 else None
    write("titan_holds_shrine", build(slab, 2.8, rungs(-0.7, 1.1), 23, ragged=0.7), SHRINE_TONES)
