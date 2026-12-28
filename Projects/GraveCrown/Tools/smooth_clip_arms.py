"""Takes the jumps out of a finished clip's arms: the joints' turns are smoothed over time, the first and the last pose
stay as they were, and nothing else of the model changes.

    python Projects/GraveCrown/Tools/smooth_clip_arms.py                 the king's Stand_Up (his left hand jumped)

Run it after characters_generator.py has written the king again (the finish pass moves each frame's arms on its own, so
the left hand can jump between two frames).
"""
import json
import struct
from pathlib import Path

import numpy as np

KING = Path(__file__).resolve().parents[1] / "res/Models/Characters/GraveKing/grave_king.gltf"
# joint -> how wide its turns are averaged (the sigma of a gaussian, seconds)
STAND_UP = {"UpperArm_L": 0.10, "LowerArm_L": 0.10, "Hand_L": 0.10,
            "UpperArm_R": 0.05, "LowerArm_R": 0.05, "Hand_R": 0.05}


def smoothed(times, turns, sigma):
    """Quaternions averaged over time; past the ends the clip is mirrored around its first and last pose"""
    turns = turns.copy()
    for i in range(1, len(turns)):
        if turns[i] @ turns[i - 1] < 0:
            turns[i] = -turns[i]
    first, last = times[0], times[-1]
    t = np.concatenate([2 * first - times[:0:-1], times, 2 * last - times[-2::-1]])
    q = np.concatenate([2 * turns[0] - turns[:0:-1], turns, 2 * turns[-1] - turns[-2::-1]])
    weights = np.exp(-0.5 * ((times[:, None] - t[None, :]) / sigma) ** 2)
    result = weights @ q / weights.sum(axis=1, keepdims=True)
    return result / np.linalg.norm(result, axis=1, keepdims=True)


def smooth(path, clip, joints):
    model = json.loads(path.read_text(encoding="utf-8"))
    binary = path.parent / model["buffers"][0]["uri"]
    data = bytearray(binary.read_bytes())

    def place(index, width):
        accessor = model["accessors"][index]
        view = model["bufferViews"][accessor["bufferView"]]
        assert accessor["componentType"] == 5126 and view.get("byteStride", 4 * width) == 4 * width
        return view.get("byteOffset", 0) + accessor.get("byteOffset", 0), accessor["count"] * width

    animation = next(a for a in model["animations"] if a["name"] == clip)
    for channel in animation["channels"]:
        name = model["nodes"][channel["target"]["node"]].get("name")
        if name not in joints or channel["target"]["path"] != "rotation":
            continue
        sampler = animation["samplers"][channel["sampler"]]
        at, count = place(sampler["input"], 1)
        times = np.array(struct.unpack_from(f"<{count}f", data, at))
        at, count = place(sampler["output"], 4)
        turns = np.array(struct.unpack_from(f"<{count}f", data, at)).reshape(-1, 4)
        struct.pack_into(f"<{count}f", data, at, *smoothed(times, turns, joints[name]).ravel())
        print(clip, name, len(times), "keys")
    binary.write_bytes(data)


if __name__ == "__main__":
    smooth(KING, "Stand_Up", STAND_UP)
