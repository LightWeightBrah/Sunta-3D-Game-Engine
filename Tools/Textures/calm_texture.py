"""Brightens a texture and flattens its grain around its local average, for the pixel-art look.

A very dark texture (a crypt floor of about 30/255) lit dimly lands right on the border between the palette's two
darkest steps (PixelArt.shader): its grain flips between near black and the next step at every move of the camera - a
floor of black speckle that blinks (visual review 2026-12-15 #2). Brighter, with less grain, it sits inside one step.

    python Tools/Textures/calm_texture.py <texture.png> --gain 1.6 --grain 0.6 [--radius 6]   (rewrites it in place)

'gain' multiplies the colors; 'grain' keeps that much of each pixel's difference from its local average (a blur of
'radius' pixels). Run Tools/Textures/pad_uv_islands.py first on a baked atlas (its black background would darken the
average along the seams).
"""
import argparse

import numpy as np
from PIL import Image, ImageFilter


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("texture")
    parser.add_argument("--gain", type=float, default=1.0)
    parser.add_argument("--grain", type=float, default=1.0)
    parser.add_argument("--radius", type=float, default=6.0)
    arguments = parser.parse_args()

    image = Image.open(arguments.texture)
    mode = image.mode
    rgba = image.convert("RGBA")
    color = np.asarray(rgba).astype(np.float32)
    local = np.asarray(rgba.filter(ImageFilter.GaussianBlur(arguments.radius))).astype(np.float32)
    calm = (local[..., :3] + (color[..., :3] - local[..., :3]) * arguments.grain) * arguments.gain
    color[..., :3] = np.clip(calm, 0.0, 255.0)
    Image.fromarray(color.astype(np.uint8), "RGBA").convert(mode).save(arguments.texture)
    print("calmed", arguments.texture)


if __name__ == "__main__":
    main()
