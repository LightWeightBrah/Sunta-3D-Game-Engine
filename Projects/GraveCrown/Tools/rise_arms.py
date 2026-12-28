"""Keys the king's arms again in his Stand_Up clip: the sword turns from planted point down into his guard in one even
sweep, and the left fist stays on the haft all the way.

    python Projects/GraveCrown/Tools/rise_arms.py

The finish pass of characters_generator.py moved each frame's arms on its own: the sword turned half round within
0.15 s, the left hand jumped off the haft, and the left elbow snapped into the guard right after the clip. Run this after
the generator has written the king again. Only the first pose, the guard and the body's motion are read, so running it
twice changes next to nothing.
"""
import json
import struct
from pathlib import Path

import numpy as np

KING = Path(__file__).resolve().parents[1] / "res/Models/Characters/GraveKing/grave_king.gltf"
CLIP = "Stand_Up"
GUARD = "Idle"  # the clip the game goes on with: the arms end in its first pose
SWEEP = (0.08, 1.0)  # the part of the clip in which the sword turns
OUT = np.array([-0.05, 0.1, 0.12])  # how far the fists go aside, up and forward of the chest mid-sweep, metres


def matrix(q):
    x, y, z, w = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def quaternion(m):
    k = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0],
                  [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0],
                  [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0],
                  [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]])
    return np.linalg.eigh(k)[1][:, -1]


def slerp(a, b, share):
    if a @ b < 0:
        b = -b
    angle = np.arccos(np.clip(a @ b, -1, 1))
    return a if angle < 1e-6 else (np.sin((1 - share) * angle) * a + np.sin(share * angle) * b) / np.sin(angle)


def between(a, b, share):
    """A pose (4x4, no scale) on the way from a to b"""
    pose = np.eye(4)
    pose[:3, :3] = matrix(slerp(quaternion(a[:3, :3]), quaternion(b[:3, :3]), share))
    pose[:3, 3] = a[:3, 3] * (1 - share) + b[:3, 3] * share
    return pose


def turn_onto(a, b):
    """The shortest turn that brings direction a onto direction b"""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    return matrix(np.append(np.cross(a, b), 1 + a @ b))


class Clip:
    def __init__(self, path, name):
        self.model = json.loads(path.read_text(encoding="utf-8"))
        self.binary = path.parent / self.model["buffers"][0]["uri"]
        self.data = bytearray(self.binary.read_bytes())
        self.nodes = self.model["nodes"]
        self.index = {n.get("name"): i for i, n in enumerate(self.nodes)}
        self.parent = {c: i for i, n in enumerate(self.nodes) for c in n.get("children", [])}
        self.tracks = {}
        animation = next(a for a in self.model["animations"] if a["name"] == name)
        for channel in animation["channels"]:
            sampler = animation["samplers"][channel["sampler"]]
            times = self.read(sampler["input"], 1)[1][:, 0]
            at, values = self.read(sampler["output"], 3 if channel["target"]["path"] != "rotation" else 4)
            self.tracks[channel["target"]["node"], channel["target"]["path"]] = [times, values, at]

    def read(self, index, width):
        accessor = self.model["accessors"][index]
        view = self.model["bufferViews"][accessor["bufferView"]]
        assert accessor["componentType"] == 5126 and view.get("byteStride", 4 * width) == 4 * width
        at, count = view.get("byteOffset", 0) + accessor.get("byteOffset", 0), accessor["count"] * width
        return at, np.array(struct.unpack_from(f"<{count}f", self.data, at)).reshape(-1, width)

    def value(self, node, path, t, default):
        if (node, path) not in self.tracks:
            return np.array(self.nodes[node].get(path, default), float)
        times, values, _ = self.tracks[node, path]
        i = int(np.clip(np.searchsorted(times, t, "right") - 1, 0, len(times) - 1))
        j = min(i + 1, len(times) - 1)
        share = 0.0 if i == j else (t - times[i]) / (times[j] - times[i])
        if path == "rotation":
            return slerp(values[i], values[j], share)
        return values[i] * (1 - share) + values[j] * share

    def local(self, name, t):
        node, pose = self.index[name], np.eye(4)
        pose[:3, :3] = matrix(self.value(node, "rotation", t, [0, 0, 0, 1]))
        pose[:3, 3] = self.value(node, "translation", t, [0, 0, 0])
        return pose

    def world(self, name, t):
        """Without scale: the king's bones carry none that matters (checked below)"""
        pose, node = self.local(name, t), self.index[name]
        while node in self.parent:
            node = self.parent[node]
            pose = self.local(self.nodes[node]["name"], t) @ pose
        return pose


def bend(shoulder, goal, upper, fore, elbow_way):
    """Where the elbow and the wrist stand when the hand reaches for goal, the elbow towards elbow_way"""
    way = goal - shoulder
    reach = min(np.linalg.norm(way), (upper + fore) * 0.995)
    way /= np.linalg.norm(way)
    aside = elbow_way - way * (elbow_way @ way)
    aside /= np.linalg.norm(aside)
    along = (upper * upper - fore * fore + reach * reach) / (2 * reach)
    return shoulder + way * along + aside * np.sqrt(max(upper * upper - along * along, 0.0)), shoulder + way * reach


class Clip:
    def __init__(self, path, name):
        self.model = json.loads(path.read_text(encoding="utf-8"))
        self.binary = path.parent / self.model["buffers"][0]["uri"]
        self.data = bytearray(self.binary.read_bytes())
        self.nodes = self.model["nodes"]
        self.index = {n.get("name"): i for i, n in enumerate(self.nodes)}
        self.parent = {c: i for i, n in enumerate(self.nodes) for c in n.get("children", [])}
        self.tracks = {}
        animation = next(a for a in self.model["animations"] if a["name"] == name)
        for channel in animation["channels"]:
            sampler = animation["samplers"][channel["sampler"]]
            times = self.read(sampler["input"], 1)[1][:, 0]
            at, values = self.read(sampler["output"], 3 if channel["target"]["path"] != "rotation" else 4)
            self.tracks[channel["target"]["node"], channel["target"]["path"]] = [times, values, at]

    def read(self, index, width):
        accessor = self.model["accessors"][index]
        view = self.model["bufferViews"][accessor["bufferView"]]
        assert accessor["componentType"] == 5126 and view.get("byteStride", 4 * width) == 4 * width
        at, count = view.get("byteOffset", 0) + accessor.get("byteOffset", 0), accessor["count"] * width
        return at, np.array(struct.unpack_from(f"<{count}f", self.data, at)).reshape(-1, width)

    def value(self, node, path, t, default):
        if (node, path) not in self.tracks:
            return np.array(self.nodes[node].get(path, default), float)
        times, values, _ = self.tracks[node, path]
        i = int(np.clip(np.searchsorted(times, t, "right") - 1, 0, len(times) - 1))
        j = min(i + 1, len(times) - 1)
        share = 0.0 if i == j else (t - times[i]) / (times[j] - times[i])
        if path == "rotation":
            return slerp(values[i], values[j], share)
        return values[i] * (1 - share) + values[j] * share

    def local(self, name, t):
        node, pose = self.index[name], np.eye(4)
        pose[:3, :3] = matrix(self.value(node, "rotation", t, [0, 0, 0, 1]))
        pose[:3, 3] = self.value(node, "translation", t, [0, 0, 0])
        return pose

    def world(self, name, t):
        """Without scale: the king's bones carry none that matters (checked below)"""
        pose, node = self.local(name, t), self.index[name]
        while node in self.parent:
            node = self.parent[node]
            pose = self.local(self.nodes[node]["name"], t) @ pose
        return pose


def key_arm(clip, side, t, target, elbow_way):
    """Upper arm, forearm and hand so that the hand stands at target, the elbow towards elbow_way (all in the world)"""
    upper, lower, hand = (f"{bone}_{side}" for bone in ("UpperArm", "LowerArm", "Hand"))
    start = clip.world(upper, t)
    lower_local, hand_local = clip.local(lower, t), clip.local(hand, t)
    shoulder, goal = start[:3, 3], target[:3, 3]
    a, b = np.linalg.norm(lower_local[:3, 3]), np.linalg.norm(hand_local[:3, 3])
    way = goal - shoulder
    reach = min(np.linalg.norm(way), (a + b) * 0.999)
    way /= np.linalg.norm(way)
    side_way = elbow_way - way * (elbow_way @ way)
    side_way /= np.linalg.norm(side_way)
    along = (a * a - b * b + reach * reach) / (2 * reach)
    elbow = shoulder + way * along + side_way * np.sqrt(max(a * a - along * along, 0.0))
    wrist = shoulder + way * reach
    return shoulder, elbow, wrist


def pose_at(clip, t):
    """The arms at t: the right hand seen from the chest, the left from the right, the elbows' sides, the joints"""
    chest = np.linalg.inv(clip.world("Chest", t))
    pose = {"R": chest @ clip.world("Hand_R", t),
            "L": np.linalg.inv(clip.world("Hand_R", t)) @ clip.world("Hand_L", t)}
    for side in "LR":
        for bone in ("Shoulder", "UpperArm", "LowerArm", "Hand"):
            pose[f"{bone}_{side}"] = clip.local(f"{bone}_{side}", t)
        root, elbow, wrist = ((chest @ clip.world(f"{bone}_{side}", t))[:3, 3] for bone in ("UpperArm", "LowerArm", "Hand"))
        way = (wrist - root) / np.linalg.norm(wrist - root)
        aside = elbow - root - way * ((elbow - root) @ way)
        pose["Elbow_" + side] = aside / np.linalg.norm(aside)
    return pose


def main():
    clip = Clip(KING, CLIP)
    for (node, path), (_, values, _) in clip.tracks.items():
        if path == "scale":
            assert np.allclose(values, 1, atol=0.01), clip.nodes[node]["name"]
    times = clip.tracks[clip.index["Hand_R"], "rotation"][0]
    first, last = pose_at(clip, times[0]), pose_at(Clip(KING, GUARD), 0.0)
    result = {}
    for t in times:
        share = np.clip((t / times[-1] - SWEEP[0]) / (SWEEP[1] - SWEEP[0]), 0, 1)
        share = share * share * (3 - 2 * share)
        chest = clip.world("Chest", t)
        right = between(first["R"], last["R"], share)
        right[:3, 3] += OUT * np.sin(np.pi * share) ** 2
        right = chest @ right
        for side, target in (("R", right), ("L", right @ between(first["L"], last["L"], share))):
            names = [f"{bone}_{side}" for bone in ("Shoulder", "UpperArm", "LowerArm", "Hand")]
            shoulder, upper, lower, hand = (between(first[bone], last[bone], share) for bone in names)
            above = clip.world(clip.nodes[clip.parent[clip.index[names[0]]]]["name"], t) @ shoulder
            root = (above @ upper)[:3, 3]
            elbow, wrist = bend(root, target[:3, 3], np.linalg.norm(lower[:3, 3]), np.linalg.norm(hand[:3, 3]),
                                chest[:3, :3] @ (first["Elbow_" + side] * (1 - share) + last["Elbow_" + side] * share))
            # the roll comes down from the hand: the wrist turns against the forearm only as far as between the two poses
            fore = target[:3, :3] @ hand[:3, :3].T
            fore = turn_onto(fore @ hand[:3, 3], wrist - elbow) @ fore
            up = above[:3, :3] @ upper[:3, :3]
            up = turn_onto(up @ lower[:3, 3], elbow - root) @ up
            turns = (shoulder[:3, :3], above[:3, :3].T @ up, up.T @ fore, fore.T @ target[:3, :3])
            for bone, turn in zip(names, turns):
                result.setdefault(bone, []).append(quaternion(turn))
    for bone, turns in result.items():
        for i in range(1, len(turns)):
            if turns[i] @ turns[i - 1] < 0:
                turns[i] = -turns[i]
        assert len(clip.tracks[clip.index[bone], "rotation"][0]) == len(turns), bone
        at = clip.tracks[clip.index[bone], "rotation"][2]
        struct.pack_into(f"<{4 * len(turns)}f", clip.data, at, *np.array(turns).ravel())
    clip.binary.write_bytes(clip.data)
    print(CLIP, len(times), "keys,", ", ".join(result))


if __name__ == "__main__":
    main()
