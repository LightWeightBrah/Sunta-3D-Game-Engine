"""Joins the frames clip_strip.py rendered (_<clip>_<view>_<k>.png) into one strip per clip and view, then
deletes them.   python Tools/Blender/stitch_strips.py <folder>"""
import glob
import os
import re
import sys
from PIL import Image

folder = sys.argv[1]
groups = {}
for path in glob.glob(os.path.join(folder, "_*_*_*.png")):
    match = re.match(r"_(.+)_(side|front)_(\d+)\.png$", os.path.basename(path))
    if match:
        groups.setdefault((match[1], match[2]), []).append((int(match[3]), path))
for (clip, view), frames in groups.items():
    images = [Image.open(p).convert("RGB") for _, p in sorted(frames)]
    strip = Image.new("RGB", (images[0].width * len(images), images[0].height))
    for i, image in enumerate(images):
        strip.paste(image, (i * image.width, 0))
    strip.save(os.path.join(folder, f"{clip}_{view}.png"))
    for _, p in frames:
        os.remove(p)
print("stitched", len(groups))
