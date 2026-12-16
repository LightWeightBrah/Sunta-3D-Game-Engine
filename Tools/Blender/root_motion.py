"""
Root motion: how far a clip carries the character along the ground, kept apart from the hips.

A blow, a roll or a dodge steps the body forward or back. Left in the hips (motion_retarget's sway), the body walked
away from the character's capsule while the engine pushed the capsule on its own (a fixed speed over a fixed share of
the clip): the body first lagged behind, then leapt ahead and slid back at the clip's end - the user, 2026-12-04: "the
position changes strangely, it goes forward or back too much".

So for such clips (TRAVEL_PREFIXES) the hips' slow travel along the ground (a smoothed curve of where they are) is
taken out of them - the hips keep only their quick sway around the capsule - and is keyed as two curves of the action,
'root_forward' and 'root_right' (meters from the clip's first frame, along the character's own forward and right).
They live on the armature's custom properties, so every later step that keeps the action's curves keeps them (the
retiming of anim_polish carries them over: carry_over). Before the export, write_root_file gathers them into
<character>_root.json next to the model and takes them out of the actions; the engine moves the capsule by them
(CharacterActionsSystem), and the body stays on the capsule.
"""

import json
import math
import os

import bpy
from mathutils import Vector

# The clips that carry the character: blows, the finisher, rolls and dodges, and the recoveries played on after a cut
TRAVEL_PREFIXES = ("Attack", "Riposte", "Roll", "Backstep", "Dodge", "Recover")
CURVES = ("root_forward", "root_right")
# The clips whose travel only goes forward (blows: see split)
FORWARD_ONLY = ("Attack", "Riposte", "Recover")
# Off unless a game's generator turns it on (its export must then write the root file: write_root_file)
ENABLED = False
# How smooth the travel is (seconds: a Gaussian's sigma) - quicker shifts of the hips stay in them as sway
SMOOTH_SECONDS = 0.12


def is_travel_clip(name):
    return name.startswith(TRAVEL_PREFIXES)


def character_frame(armature):
    """The character's forward and right along the ground (Blender's world), from its thighs at rest"""
    left = armature.matrix_world @ armature.data.bones["Thigh_L"].head_local
    right = armature.matrix_world @ armature.data.bones["Thigh_R"].head_local
    side = Vector((right.x - left.x, right.y - left.y, 0.0))
    if side.length < 1e-6:
        return Vector((0.0, -1.0, 0.0)), Vector((-1.0, 0.0, 0.0))
    side.normalize()
    forward = Vector((0.0, 0.0, 1.0)).cross(side)
    return forward, side


def smoothed(values, sigma_frames):
    """A Gaussian-smoothed copy of a list of numbers (its ends held: the travel starts and ends where it is)"""
    if sigma_frames <= 0.0 or len(values) < 3:
        return list(values)
    reach = int(math.ceil(sigma_frames * 3.0))
    weights = [math.exp(-0.5 * (k / sigma_frames) ** 2) for k in range(-reach, reach + 1)]
    last = len(values) - 1
    result = []
    for i in range(len(values)):
        total = 0.0
        for k, weight in zip(range(-reach, reach + 1), weights):
            total += weight * values[min(max(i + k, 0), last)]
        result.append(total / sum(weights))
    return result


def ensure_properties(armature):
    for name in CURVES:
        if name not in armature.keys():
            armature[name] = 0.0


def curves_of(action):
    found = {}
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for name in CURVES:
                        if curve.data_path == '["{}"]'.format(name):
                            found[name] = curve
    return found


def new_curve(action, name):
    """An F-curve of the action for one of CURVES (Blender 5: in the action's first layer's channel bag)"""
    if not action.layers:
        layer = action.layers.new("Layer")
        layer.strips.new(type="KEYFRAME")
    strip = action.layers[0].strips[0]
    bag = strip.channelbags[0] if strip.channelbags else None
    if bag is None:
        raise RuntimeError("root_motion: action {} has no channel bag".format(action.name))
    return bag.fcurves.new('["{}"]'.format(name))


def key_curve(action, name, values):
    curve = curves_of(action).get(name) or new_curve(action, name)
    curve.keyframe_points.clear()
    curve.keyframe_points.add(len(values))
    for frame, value in enumerate(values):
        point = curve.keyframe_points[frame]
        point.co = (frame, value)
        point.interpolation = "LINEAR"
    curve.update()


def split(armature, action, sways, fps):
    """The hips' travel along the ground (sways: world offsets per frame, from motion_retarget.hips_sway_now) split
    into the slow travel - keyed as the root curves - and the quick sway left for the hips. Returns the sway (around the
    capsule, not from the first frame: motion_retarget.add_hips_sway keys it as it is)"""
    ensure_properties(armature)
    sigma = SMOOTH_SECONDS * fps
    xs = smoothed([s.x for s in sways], sigma)
    ys = smoothed([s.y for s in sways], sigma)
    travel = [Vector((x - xs[0], y - ys[0], 0.0)) for x, y in zip(xs, ys)]
    forward, right = character_frame(armature)
    ahead = [t.dot(forward) for t in travel]
    aside = [t.dot(right) for t in travel]
    # A blow only ever carries the character forward, and never aside: a cut that steps in and back again slid the
    # king back over its recovery (the reviews of the moves in a fight, 2026-12-04: "it goes forward, then slides back
    # to where it started"), the warden's cut swerved 0.3 m aside and back. The step back stays a step in place
    if action.name.startswith(FORWARD_ONLY):
        most = 0.0
        for i, value in enumerate(ahead):
            most = max(most, value)
            ahead[i] = most
        aside = [0.0] * len(aside)
    key_curve(action, "root_forward", ahead)
    key_curve(action, "root_right", aside)
    print("[root_motion] {}: travels forward {:.2f} m, right {:.2f} m".format(
        action.name, ahead[-1] if ahead else 0.0, aside[-1] if aside else 0.0), flush=True)
    return [Vector((s.x - x, s.y - y, 0.0)) for s, x, y in zip(sways, xs, ys)]


def carry_over(source, target, timeline):
    """A retimed copy of an action (anim_polish: its frame k shows the source's moment timeline[k]) gets the source's
    root curves, read at those moments"""
    curves = curves_of(source)
    for name, curve in curves.items():
        key_curve(target, name, [curve.evaluate(t) for t in timeline])


def append(action, extra, last=None):
    """'extra' played on after 'action' (clip_finish.append_clip): its root curves go on from where the action's end
    ('last': the action's own last frame, when its range already holds the extra)"""
    ours, theirs = curves_of(action), curves_of(extra)
    if not ours and not theirs:
        return
    first, own_last = (int(f) for f in action.frame_range)
    last = own_last if last is None else last
    extra_first, extra_last = (int(f) for f in extra.frame_range)
    for name in CURVES:
        mine = ours.get(name)
        values = [mine.evaluate(f) if mine else 0.0 for f in range(first, last + 1)]
        end = values[-1]
        other = theirs.get(name)
        values += [end + (other.evaluate(f) - other.evaluate(extra_first) if other else 0.0)
                   for f in range(extra_first, extra_last + 1)]
        key_curve(action, name, values)


def reverse(action):
    """A clip played backwards (clip_finish.reverse already flips every curve): the travel starts at 0 again"""
    for name, curve in curves_of(action).items():
        first, last = (int(f) for f in action.frame_range)
        values = [curve.evaluate(f) for f in range(first, last + 1)]
        key_curve(action, name, [v - values[0] for v in values])


def write_root_file(armature, actions, path, fps):
    """Every action's root curves (one value per frame) into a JSON file the engine reads next to the model, and the
    curves out of the actions (the export sees only bones)"""
    clips = {}
    for action in actions:
        curves = curves_of(action)
        if not curves:
            continue
        first, last = (int(f) for f in action.frame_range)
        forward = curves.get("root_forward")
        right = curves.get("root_right")
        clips[action.name] = {
            "forward": [round(forward.evaluate(f), 4) if forward else 0.0 for f in range(first, last + 1)],
            "right": [round(right.evaluate(f), 4) if right else 0.0 for f in range(first, last + 1)],
        }
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in [c for c in bag.fcurves if c in curves.values()]:
                        bag.fcurves.remove(curve)
    for name in CURVES:
        if name in armature.keys():
            del armature[name]
    with open(path, "w", encoding="utf-8") as file:
        json.dump({"fps": fps, "clips": clips}, file, indent=1)
    print("[root_motion] {} clips that travel -> {}".format(len(clips), path), flush=True)
    return clips
