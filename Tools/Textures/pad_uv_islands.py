"""Fills the empty background of baked texture atlases with the color of the nearest UV island ("edge padding").

A texture baked from a model (Blender's bake, Tools/Blender/sunta_blender.py) is a set of UV islands on pure black.
Read a few mip levels softer (Environment 'texture_blur' and 'texture_detail' read the texture up to 3 levels coarser,
where one texel covers 8 x 8 or more), the black between the islands bleeds into them: dark rims and blotches along every
seam, a crypt floor of black speckle that blinks as the camera moves (visual review 2026-12-15 #2). Filling the whole
background with the nearest island's color keeps every mip level the island's own color.

    python Tools/Textures/pad_uv_islands.py <texture.png> [more.png ...]   (rewrites them in place)

Only pure black pixels (all channels <= 1) of an opaque texture are background; a texture with real transparency
(foliage cards) is left alone, as its cut-out edges are its alpha's job.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

BACKGROUND_LEVEL = 1


def pad(path):
    image = Image.open(path)
    mode = image.mode
    rgba = np.asarray(image.convert("RGBA"))
    if (rgba[..., 3] < 250).mean() > 0.01:
        return "skipped (transparent)"
    background = rgba[..., :3].max(axis=2) <= BACKGROUND_LEVEL
    share = background.mean()
    if share == 0.0 or share == 1.0:
        return "nothing to fill"
    # for every pixel, where the nearest island pixel is
    _, (rows, columns) = ndimage.distance_transform_edt(background, return_indices=True)
    filled = rgba[rows, columns]
    filled[..., 3] = rgba[..., 3]
    Image.fromarray(filled, "RGBA").convert(mode).save(path)
    return "filled {:.0%}".format(share)


def main():
    for path in sys.argv[1:]:
        print(pad(path), path)


if __name__ == "__main__":
    main()
