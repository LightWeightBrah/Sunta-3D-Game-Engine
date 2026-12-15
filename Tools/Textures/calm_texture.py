"""Brightens a texture and flattens its grain around its local average, for the pixel-art look.

A very dark texture (a crypt floor of about 30/255) lit dimly lands right on the border between the palette's two
darkest steps (PixelArt.shader): its grain flips between near black and the next step at every move of the camera - a
floor of black speckle that blinks (visual review 2026-12-15 #2). Brighter, with less grain, it sits inside one step.

    python Tools/Textures/calm_texture.py <texture.png> --gain 1.6 --grain 0.6 [--radius 6]   (rewrites it in place)
    python Tools/Textures/calm_texture.py <sky>/*.jpg --contrast 0.5   (the faces of a skybox together)

'gain' multiplies the colors; 'grain' keeps that much of each pixel's difference from its local average (a blur of
'radius' pixels). Run Tools/Textures/pad_uv_islands.py first on a baked atlas (its black background would darken the
average along the seams).
'contrast' keeps that much of each pixel's difference from the average color of all the textures given (one average
for the six faces of a skybox, so their edges still meet): a posterised sky of hard-edged blobs, calmer.
"""
import argparse

import numpy as np
from PIL import Image, ImageFilter


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("textures", nargs="+")
    parser.add_argument("--gain", type=float, default=1.0)
    parser.add_argument("--grain", type=float, default=1.0)
    parser.add_argument("--radius", type=float, default=6.0)
    parser.add_argument("--contrast", type=float, default=1.0)
    arguments = parser.parse_args()

    images = [Image.open(path) for path in arguments.textures]
    average = np.mean([np.asarray(image.convert("RGB")).astype(np.float32).reshape(-1, 3).mean(axis=0)
                       for image in images], axis=0)
    for path, image in zip(arguments.textures, images):
        mode = image.mode
        rgba = image.convert("RGBA")
        color = np.asarray(rgba).astype(np.float32)
        calm = color[..., :3]
        if arguments.grain != 1.0:
            local = np.asarray(rgba.filter(ImageFilter.GaussianBlur(arguments.radius))).astype(np.float32)
            calm = local[..., :3] + (calm - local[..., :3]) * arguments.grain
        calm = (average + (calm - average) * arguments.contrast) * arguments.gain
        color[..., :3] = np.clip(calm, 0.0, 255.0)
        saved = Image.fromarray(color.astype(np.uint8), "RGBA").convert(mode)
        saved.save(path, quality=95) if path.lower().endswith((".jpg", ".jpeg")) else saved.save(path)
        print("calmed", path)


if __name__ == "__main__":
    main()
