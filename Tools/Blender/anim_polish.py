"""
Sekiro-like timing for an attack clip: the phases are found from the weapon tip's speed and the clip is retimed.

    wind-up  - from the start until the tip speeds up (kept, slightly shortened: the weight must still be read)
    strike   - while the tip moves at 45%+ of its top speed (compressed: a cut that lands, not a swing that drifts)
    hit-stop - the pose at the end of the strike held for a few frames (the blow connecting)
    recovery - the rest (shortened: back to guard quickly, Sekiro's readiness)

polish(character, action, ...) writes a new action '<name>_polished' (local rotations interpolated by slerp, the
hips' location linearly) and returns it with the phases found. Used by anim_lab.py (--polish)
"""

import bpy

import root_motion
import numpy
from mathutils import Quaternion, Vector

FAST = 0.45


def bone_tip(armature, bone_name):
    pose = armature.pose.bones[bone_name]
    return armature.matrix_world @ pose.tail


def sample(armature, action):
    """Per frame: local rotations of every bone, the hips' location, and the weapon tip's world position"""
    armature.animation_data.action = action
    start, end = (int(round(v)) for v in action.frame_range)
    rotations, locations, tips = [], [], []
    for frame in range(start, end + 1):
        bpy.context.scene.frame_set(frame)
        rotations.append({b.name: b.rotation_quaternion.copy() for b in armature.pose.bones})
        locations.append({b.name: b.location.copy() for b in armature.pose.bones})
        tips.append(bone_tip(armature, "Weapon_R") if "Weapon_R" in armature.pose.bones else Vector())
    return rotations, locations, tips


def phases(tips, fps):
    """Frames where the strike starts and ends (the tip at 45%+ of its top speed, the longest such run)"""
    speeds = numpy.array([0.0] + [(tips[k] - tips[k - 1]).length * fps for k in range(1, len(tips))])
    if len(speeds) > 4:
        speeds = numpy.convolve(speeds, numpy.ones(3) / 3, mode="same")
    fast = speeds >= FAST * speeds.max()
    best, run_start = (0, 0), None
    for k, is_fast in enumerate(list(fast) + [False]):
        if is_fast and run_start is None:
            run_start = k
        elif not is_fast and run_start is not None:
            if k - run_start > best[1] - best[0]:
                best = (run_start, k - 1)
            run_start = None
    return best[0], best[1], float(speeds.max())


def new_timeline(length, strike_start, strike_end, wind_scale=0.85, strike_scale=0.6, hold=3, recovery_scale=0.65):
    """For each frame of the polished clip, the (fractional) frame of the original to show"""
    times = []
    wind = max(strike_start, 1)
    for k in range(int(round(wind * wind_scale))):
        times.append(k / max(wind_scale, 1e-6))
    strike = max(strike_end - strike_start, 1)
    for k in range(max(int(round(strike * strike_scale)), 3)):
        times.append(strike_start + k * strike / max(round(strike * strike_scale), 3))
    times += [float(strike_end)] * (hold + 1)
    rest = max(length - 1 - strike_end, 1)
    for k in range(1, int(round(rest * recovery_scale)) + 1):
        times.append(strike_end + k / recovery_scale)
    return [min(t, length - 1) for t in times]


def polish(armature, action, fps=30, **timing):
    rotations, locations, tips = sample(armature, action)
    start, end, top_speed = phases(tips, fps)
    timeline = new_timeline(len(rotations), start, end, **timing)
    polished = bpy.data.actions.new(action.name + "_polished")
    polished.use_fake_user = True
    armature.animation_data.action = polished
    for frame, t in enumerate(timeline):
        k = min(int(t), len(rotations) - 2)
        f = t - k
        for bone in armature.pose.bones:
            a, b = rotations[k][bone.name], rotations[k + 1][bone.name]
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = a.slerp(b, f)
            bone.keyframe_insert("rotation_quaternion", frame=frame)
            if bone.parent is None:
                bone.location = locations[k][bone.name].lerp(locations[k + 1][bone.name], f)
                bone.keyframe_insert("location", frame=frame)
    root_motion.carry_over(action, polished, timeline)
    info = {"strike": (start, end), "top_speed_m_s": round(top_speed, 1), "frames": (len(rotations), len(timeline))}
    print(f"[anim_polish] {action.name}: strike frames {start}-{end}, tip {top_speed:.1f} m/s, "
          f"{len(rotations)} -> {len(timeline)} frames", flush=True)
    return polished, len(timeline) - 1, info
