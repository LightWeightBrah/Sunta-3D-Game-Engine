"""
The shallow flood water of the sunken monastery (build_scene.water_surface): one flat 4 x 4 m tile, laid 8 cm over its
floor tiles. Black-green, its ripples a little lighter; a strong specular map so the moon, the censers and the candles
glint on it; a faint emissive ripple so it reads as water in the dark. Seamless (the ripples are sums of waves whose
periods divide the tile). No outside assets: drawn here.

    python Projects/GraveCrown/Tools/monastery_water.py
Writes res/Models/Props/monastery/mon_water.gltf (+ .bin, _diffuse.png, _specular.png, _emissive.png)
"""

import json
import math
import os
import struct

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "res", "Models", "Props", "monastery"))
NAME = "mon_water"
HALF = 2.0
PIXELS = 256


def ripples(x, y):
    """0..1: a few crossing waves, whole numbers of them across the tile (seamless)"""
    t = 2.0 * math.pi / PIXELS
    value = (math.sin(3 * x * t + 2 * y * t) + math.sin(-2 * x * t + 5 * y * t + 1.3)
             + 0.6 * math.sin(7 * x * t - 4 * y * t + 0.4) + 0.4 * math.sin(11 * x * t + 9 * y * t + 2.1))
    return (value / 3.0 + 1.0) * 0.5


def write_textures():
    diffuse = Image.new("RGB", (PIXELS, PIXELS))
    specular = Image.new("RGB", (PIXELS, PIXELS))
    emissive = Image.new("RGB", (PIXELS, PIXELS))
    for y in range(PIXELS):
        for x in range(PIXELS):
            r = ripples(x, y)
            crest = max(0.0, (r - 0.72) / 0.28)
            # (near black-green with a breath of ripple: lighter, the pixel art's colour steps cut it into bright camouflage)
            diffuse.putpixel((x, y), (int(6 + 4 * r), int(12 + 7 * r), int(13 + 7 * r)))
            s = int(150 + 60 * r)
            specular.putpixel((x, y), (s, s, s))
            emissive.putpixel((x, y), (int(1 + 4 * crest), int(4 + 12 * crest), int(5 + 12 * crest)))
    diffuse.save(os.path.join(OUT, NAME + "_diffuse.png"))
    specular.save(os.path.join(OUT, NAME + "_specular.png"))
    emissive.save(os.path.join(OUT, NAME + "_emissive.png"))


def write_mesh():
    positions = [(-HALF, 0.0, -HALF), (HALF, 0.0, -HALF), (HALF, 0.0, HALF), (-HALF, 0.0, HALF)]
    normals = [(0.0, 1.0, 0.0)] * 4
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    indices = [0, 2, 1, 0, 3, 2]
    data = b"".join(struct.pack("<3f", *p) for p in positions)
    data += b"".join(struct.pack("<3f", *n) for n in normals)
    data += b"".join(struct.pack("<2f", *u) for u in uvs)
    data += b"".join(struct.pack("<H", i) for i in indices)
    with open(os.path.join(OUT, NAME + ".bin"), "wb") as file:
        file.write(data)
    gltf = {
        "asset": {"generator": "monastery_water.py", "version": "2.0"},
        "scene": 0, "scenes": [{"name": "Scene", "nodes": [0]}],
        "nodes": [{"mesh": 0, "name": NAME}],
        "materials": [{"name": NAME, "doubleSided": False,
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.1}}],
        "meshes": [{"name": NAME, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                                                   "indices": 3, "material": 0}]}],
        "textures": [{"sampler": 0, "source": 0}],
        "images": [{"mimeType": "image/png", "name": NAME + "_diffuse", "uri": NAME + "_diffuse.png"}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "buffers": [{"byteLength": len(data), "uri": NAME + ".bin"}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 48, "target": 34962},
                        {"buffer": 0, "byteOffset": 48, "byteLength": 48, "target": 34962},
                        {"buffer": 0, "byteOffset": 96, "byteLength": 32, "target": 34962},
                        {"buffer": 0, "byteOffset": 128, "byteLength": 12, "target": 34963}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3",
                       "min": [-HALF, 0.0, -HALF], "max": [HALF, 0.0, HALF]},
                      {"bufferView": 1, "componentType": 5126, "count": 4, "type": "VEC3"},
                      {"bufferView": 2, "componentType": 5126, "count": 4, "type": "VEC2"},
                      {"bufferView": 3, "componentType": 5123, "count": 6, "type": "SCALAR"}],
    }
    with open(os.path.join(OUT, NAME + ".gltf"), "w", encoding="utf-8") as file:
        json.dump(gltf, file, indent=1)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    write_textures()
    write_mesh()
    print("WATER", os.path.join(OUT, NAME + ".gltf"))
