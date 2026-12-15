"""The Chain Blade's atlas: the Grave Greatsword's own textures with two patches painted on texels no UV island uses -
dark iron (the chain's rings) and violet fire (the cut faces of the shards). Writes grave_chain_blade_diffuse.png,
_specular.png and grave_chain_blade_patches.json (the patches' glTF UV rects) next to the greatsword. From the repository
root (then run chain_blade_generator.py):
    python Projects/GraveCrown/Tools/chain_blade_texture.py [<greatsword path without extension> <out folder>]"""
import json, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

here = os.path.dirname(os.path.abspath(__file__))
king = os.path.normpath(os.path.join(here, "..", "res", "Models", "Characters", "GraveKing"))
src = sys.argv[1] if len(sys.argv) > 2 else os.path.join(king, "grave_greatsword")
out = sys.argv[2] if len(sys.argv) > 2 else king
g = json.load(open(src + ".gltf"))
blob = open(os.path.join(os.path.dirname(src), g["buffers"][0]["uri"]), "rb").read()
def acc(i, comps, fmt):
    a = g["accessors"][i]; bv = g["bufferViews"][a["bufferView"]]
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    n = a["count"] * comps
    return np.frombuffer(blob, dtype=fmt, count=n, offset=off).reshape(a["count"], comps)
prim = g["meshes"][0]["primitives"][0]
uv = acc(prim["attributes"]["TEXCOORD_0"], 2, np.float32)
ia = g["accessors"][prim["indices"]]
idx = acc(prim["indices"], 1, np.uint32 if ia["componentType"] == 5125 else np.uint16).reshape(-1, 3)
diffuse = Image.open(src + "_diffuse.png").convert("RGB"); W, H = diffuse.size
spec = Image.open(src + "_specular.png").convert("RGB")
cover = Image.new("L", (W, H), 0); d = ImageDraw.Draw(cover)
for t in idx:
    d.polygon([(float(uv[k][0] * W), float(uv[k][1] * H)) for k in t], fill=255)
cover = cover.filter(ImageFilter.MaxFilter(9))   # keep a margin from used islands (mip bleed)
c = np.asarray(cover) > 0
print("coverage %.1f%%" % (100 * c.mean()))
S = 64
integral = np.pad(c.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
free = []
for y in range(8, H - S - 8, 8):
    for x in range(8, W - S - 8, 8):
        if integral[y + S, x + S] - integral[y, x + S] - integral[y + S, x] + integral[y, x] == 0:
            if all(abs(x - fx) >= S + 8 or abs(y - fy) >= S + 8 for fx, fy in free):
                free.append((x, y))
print("free blocks", len(free), free[:4])
assert len(free) >= 2
rng = np.random.default_rng(7)
dp, sp = np.array(diffuse), np.array(spec)
# iron: the blade's own dark steel tones with a fine grain
(ix, iy), (vx, vy) = free[0], free[1]
grain = rng.normal(0, 1, (S, S)); grain = np.asarray(Image.fromarray(((grain * 20) + 128).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) - 128
iron = np.stack([38 + grain, 37 + grain, 40 + grain], -1)
yy, xx = np.mgrid[0:S, 0:S] / (S - 1)
iron += (60 * np.exp(-((xx - 0.5) ** 2) / 0.02))[..., None] * 0.5   # a worn bright ridge along the middle of the wire
dp[iy:iy + S, ix:ix + S] = iron.clip(0, 255).astype(np.uint8)
sp[iy:iy + S, ix:ix + S] = (np.full((S, S, 3), 110) + grain[..., None]).clip(0, 255).astype(np.uint8)
# violet fire: bright in the middle of the cut, darker violet to the rim
r = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2) / 0.5
hot = np.clip(1.0 - r, 0, 1) ** 0.7
fire = np.stack([50 + 80 * hot, 22 + 50 * hot, 85 + 125 * hot], -1)
fire += grain[..., None] * 0.6
dp[vy:vy + S, vx:vx + S] = fire.clip(0, 255).astype(np.uint8)
sp[vy:vy + S, vx:vx + S] = 30
Image.fromarray(dp).save(os.path.join(out, "grave_chain_blade_diffuse.png"))
Image.fromarray(sp).save(os.path.join(out, "grave_chain_blade_specular.png"))
m = 6  # texels kept inside each patch
json.dump({"iron": [(ix + m) / W, (iy + m) / H, (ix + S - m) / W, (iy + S - m) / H],
           "fire": [(vx + m) / W, (vy + m) / H, (vx + S - m) / W, (vy + S - m) / H]},
          open(os.path.join(out, "grave_chain_blade_patches.json"), "w"))
print("patches", free[0], free[1])
