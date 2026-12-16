"""Turns one hue of a texture into another, keeping its shading - a cloth's color changed without repainting it.

The hollow knights wore the same red as the dead king's cape, and in a dark fight the eye could not tell the two
apart (visual review 2026-12-15 R2 #5): their cloth is turned to the gods' tarnished ochre.

    python Tools/Textures/recolor_hue.py <texture.png> [more.png ...] --from 0.0 --width 0.07 --to 0.11
        [--saturation 0.75] [--value 1.0] [--min-saturation 0.3]   (rewrites them in place)

Hues are 0..1 (0 red, 0.11 ochre, 0.33 green, 0.5 teal, 0.66 blue, 0.8 violet). Pixels within 'width' of 'from'
(around the circle) and at least 'min-saturation' saturated take the hue 'to', their saturation and value scaled;
the change fades out over the outer third of the range, so there is no hard edge.
"""
import argparse

import numpy as np
from PIL import Image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("textures", nargs="+")
    parser.add_argument("--from", dest="source", type=float, required=True)
    parser.add_argument("--width", type=float, default=0.07)
    parser.add_argument("--to", type=float, required=True)
    parser.add_argument("--saturation", type=float, default=1.0)
    parser.add_argument("--value", type=float, default=1.0)
    parser.add_argument("--min-saturation", type=float, default=0.3)
    arguments = parser.parse_args()

    for path in arguments.textures:
        image = Image.open(path)
        mode = image.mode
        alpha = image.getchannel("A") if "A" in mode else None
        hsv = np.asarray(image.convert("RGB").convert("HSV")).astype(np.float32) / 255.0
        hue, saturation, value = hsv[..., 0], hsv[..., 1], hsv[..., 2]

        distance = np.abs(((hue - arguments.source) + 0.5) % 1.0 - 0.5)
        inside = np.clip((arguments.width - distance) / (arguments.width / 3.0), 0.0, 1.0)
        inside *= np.clip((saturation - arguments.min_saturation) / 0.1, 0.0, 1.0)

        # (along the short way round the circle from the old hue to the new one)
        turn = ((arguments.to - hue) + 0.5) % 1.0 - 0.5
        hsv[..., 0] = (hue + turn * inside) % 1.0
        hsv[..., 1] = np.clip(saturation * (1.0 + (arguments.saturation - 1.0) * inside), 0.0, 1.0)
        hsv[..., 2] = np.clip(value * (1.0 + (arguments.value - 1.0) * inside), 0.0, 1.0)

        result = Image.fromarray((hsv * 255.0 + 0.5).astype(np.uint8), "HSV").convert("RGB")
        if alpha is not None:
            result.putalpha(alpha)
        result.convert(mode).save(path)
        print("recolored", path, "({:.1%} of it)".format(float((inside > 0.5).mean())))


if __name__ == "__main__":
    main()
