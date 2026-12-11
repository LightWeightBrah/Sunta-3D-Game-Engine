"""
Clips for a character with a two-handed weapon, finished (clip_finish: the blade out of the body, the left fist on the
haft) and measured before and after, each rendered as a video, a strip of six stills and close-ups of both hands.

    blender --background --factory-startup --python Tools/Blender/moveset_lab.py -- \
        --character out/rig_parts/S2/model.gltf \
        --weapon Projects/GraveCrown/res/Models/Characters/GraveKing/grave_greatsword.gltf \
        --sources "Attack_Light_1:action,Mixamo/GreatSword/great sword slash (4).fbx:mixamo@0.95" \
        --out out/moveset/try1 [--polish Attack] [--zones out/rig_parts/S2/zones.npy]

A source is '<clip of the character>:action', '<blow of keyed_moves>:keyed#0-<last frame>' or '<file from Tools/Blender>:<rig>[@speed][#first-last][^hips rise limit]' (rig: mixamo,
mixamo_native, soma, smpl). --polish <prefix>: clips whose name starts with it also get Sekiro timing (anim_polish)
before finishing. Writes <out>/report.json, <out>/index.html and <out>/finished.gltf (the finished clips only)
"""

import argparse
import json
import os
import sys

import bpy
import numpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_lab  # noqa: E402
import anim_polish  # noqa: E402
import clip_finish  # noqa: E402
import hand_pinning  # noqa: E402
import keyed_moves  # noqa: E402
import motion_retarget  # noqa: E402
from motion_retarget import MotionClip  # noqa: E402

FPS = 30


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--character", required=True)
    parser.add_argument("--weapon", required=True)
    parser.add_argument("--sources", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--zones", default="")
    parser.add_argument("--polish", default="", help="clips whose name starts with one of these (separated by ;) get Sekiro timing")
    parser.add_argument("--spacing", type=float, default=0.13, help="left fist this far from the right on the haft (m)")
    parser.add_argument("--size", type=int, default=420)
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--unspin", default="", help="clips (name prefixes, ;) whose spins are taken out")
    parser.add_argument("--in-guard", default="", help="clips (names, ;) whose weapon is carried as the Idle holds it")
    parser.add_argument("--across", default="", help="clips (names, ;) held as a block across the chest")
    parser.add_argument("--lean", default="", help="clips (name prefixes, ;) whose strike chops down (lean_into_strike)")
    parser.add_argument("--unspin-most", type=float, default=55.0, help="0: only whole turns taken out")
    parser.add_argument("--wrist-most", type=float, default=90.0, help="0: the weapon wrist left as the clip bends it")
    parser.add_argument("--passes", default="", help="'<clip>=<pass of keyed_moves>;...': applied after retargeting")
    parser.add_argument("--as-is", action="store_true", help="the clips already finished (a game's model): only measured and rendered")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def parse_source(item):
    path, _, rest = item.rpartition(":")
    rig, frames = rest, None
    speed = 1.0
    limit = None
    if "^" in rig:
        rig, _, limit = rig.partition("^")
        limit = float(limit)
    if "#" in rig:
        rig, _, frames = rig.partition("#")
    if "@" in rig:
        rig, _, speed = rig.partition("@")
        speed = float(speed)
    first, last = (int(v) for v in frames.split("-")) if frames else (None, None)
    return path, rig, speed, first, last, limit


def fist_pose(armature, clip="Idle"):
    action = bpy.data.actions[clip]
    armature.animation_data.action = action
    bpy.context.scene.frame_set(0)
    return {b.name: b.rotation_quaternion.copy() for b in armature.pose.bones if b.name.startswith("Finger")}


def key_fists(armature, action, pose):
    first, last = (int(f) for f in action.frame_range)
    armature.animation_data.action = action
    for frame in range(first, last + 1):
        for name, rotation in pose.items():
            bone = armature.pose.bones[name]
            bone.rotation_quaternion = rotation
            bone.keyframe_insert("rotation_quaternion", frame=frame)


def copy_action(action, name):
    copy = action.copy()
    copy.name = name
    copy.use_fake_user = True
    return copy


def main():
    options = arguments()
    out = os.path.abspath(options.out)
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    anim_lab.set_up_scene(options.size)
    bpy.context.scene.render.fps = FPS
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(options.character))
    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == armature]
    mesh = max(meshes, key=lambda m: len(m.data.vertices))
    if armature.animation_data is None:
        armature.animation_data_create()
    for pose in armature.pose.bones:
        pose.rotation_mode = "QUATERNION"
    armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    bpy.context.view_layer.update()
    zones = numpy.load(options.zones) if options.zones else None
    capsules = clip_finish.body_capsules(armature, mesh, zones)
    print("[moveset] capsules", {name: round(radius, 3) for name, _, _, radius in capsules}, flush=True)
    weapon = anim_lab.attach_weapon(options.weapon, armature, clip_finish.WEAPON_BONE)
    geometry = clip_finish.weapon_geometry(weapon, armature)
    print("[moveset] weapon", vars(geometry), flush=True)
    fists = fist_pose(armature)
    left_grip, _, _ = clip_finish.left_grip_by_mirror(armature)

    report = {}
    finished = []
    sources = [s.strip() for s in options.sources.split(",") if s.strip()]
    for item in sources:
        path, rig, speed, first, last_frame, limit = parse_source(item)
        if rig == "action":
            name = path
            raw = copy_action(bpy.data.actions[path], name + "_raw")
        elif rig == "keyed":
            # a blow keyed by hand over the character's Idle (keyed_moves.py), as long as '#0-<last>' says
            name = path
            raw = copy_action(bpy.data.actions["Idle"], name + "_raw")
            raw.frame_range = (0, last_frame or 54)
            keyed_moves.apply(armature, raw, path)
        else:
            name = anim_lab.candidate_name(path)
            raw = bpy.data.actions.new(name + "_raw")
            raw.use_fake_user = True
            clip = MotionClip(path, first, last_frame, speed=speed, rig=anim_lab.RIGS[rig], hips_rise_limit=limit)
            last = motion_retarget.retarget(armature, clip, raw)
            raw.frame_range = (0, last)
            key_fists(armature, raw, fists)
        for item in [p for p in options.passes.split(";") if "=" in p]:
            clip_name, _, pass_name = item.partition("=")
            if clip_name == name:
                print("[moveset] pass", name, pass_name, keyed_moves.apply(armature, raw, pass_name), flush=True)
        work = raw
        if options.polish and name.startswith(tuple(p for p in options.polish.split(";") if p)):
            work, _, info = anim_polish.polish(armature, raw, FPS)
        result = copy_action(work, name + "_finished")
        if options.unspin and name.startswith(tuple(p for p in options.unspin.split(";") if p)):
            print("[moveset] unspin", name, clip_finish.unspin(armature, result, options.unspin_most or None), flush=True)
        if options.lean and name.startswith(tuple(p for p in options.lean.split(";") if p)):
            print("[moveset] lean", name, clip_finish.lean_into_strike(armature, result), flush=True)
        before = clip_finish.measure(armature, result, capsules, geometry, left_grip)
        stuck = []
        if not options.as_is:
            if name in options.in_guard.split(";"):
                clip_finish.carry_in_guard(armature, result)
            if name in options.across.split(";"):
                clip_finish.guard_across(armature, result)
            if options.wrist_most:
                clip_finish.straighten_weapon_wrist(armature, result, most=options.wrist_most)
            stuck = clip_finish.keep_blade_out(armature, result, capsules, geometry)
            clip_finish.hold_left_on_haft(armature, [result], options.spacing, geometry)
            hand_pinning.spread_twist(armature, [result])
        after = clip_finish.measure(armature, result, capsules, geometry, left_grip)
        report[name] = {"source": item, "before": before, "after": after, "stuck_frames": stuck}
        print(f"[moveset] {name}: before {before}\n          after {after}", flush=True)
        finished.append(result)
        if not options.no_render:
            last = int(result.frame_range[1])
            for action, suffix in ((raw, "_raw"), (result, "")):
                armature.animation_data.action = action
                video = os.path.join(out, name + suffix + ".mp4")
                anim_lab.render_video(video, meshes + [weapon], int(action.frame_range[1]), options.size)
            armature.animation_data.action = result
            video = os.path.join(out, name + ".mp4")
            # the other side (the left hand, the blade behind the back) and from above
            anim_lab.render_video(video, meshes + [weapon], last, options.size, (-0.8, 0.7, 0.3), False, "_left")
            anim_lab.render_video(video, meshes + [weapon], last, options.size, (0.0, -1.0, 0.25), False, "_back")
            anim_lab.hand_strip(video, armature, last, bone="Hand_R")
            os.replace(video[:-4] + "_hand.png", video[:-4] + "_handR.png")
            anim_lab.hand_strip(video, armature, last, bone="Hand_L")
            os.replace(video[:-4] + "_hand.png", video[:-4] + "_handL.png")
        with open(os.path.join(out, "report.json"), "w", encoding="utf-8") as file:
            json.dump(report, file, indent=2)

    write_page(out, report)
    # only the finished clips, under their plain names, for weight_check and the game
    for action in list(bpy.data.actions):
        if action not in finished:
            bpy.data.actions.remove(action)
    for action in finished:
        action.name = action.name[:-len("_finished")]
    armature.animation_data.action = None
    for pose in armature.pose.bones:
        pose.matrix_basis.identity()
    bpy.data.objects.remove(weapon)
    for obj in bpy.context.view_layer.objects:
        obj.select_set(obj == armature or obj in meshes)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, "finished.gltf"), export_format="GLTF_SEPARATE",
                              use_selection=True, export_skins=True, export_animations=True,
                              export_animation_mode="ACTIONS")
    print("[moveset] done", flush=True)


def write_page(out, report):
    rows = []
    for name, entry in report.items():
        a, b = entry["after"], entry["before"]
        rows.append(f"""<section><h2>{name}</h2><p class=src>{entry['source']}</p>
<table><tr><th></th><th>blade in body (frames)</th><th>deepest cm</th><th>left fist off haft cm</th><th>wrist L/R deg</th></tr>
<tr><td>before</td><td>{b['blade_in_body_frames']}/{b['frames']}</td><td>{b['blade_deepest_cm']}</td><td>{b['left_fist_off_haft_cm']}</td><td>{b['wrist_bend_left_deg']}/{b['wrist_bend_right_deg']}</td></tr>
<tr><td>after</td><td>{a['blade_in_body_frames']}/{a['frames']}</td><td>{a['blade_deepest_cm']}</td><td>{a['left_fist_off_haft_cm']}</td><td>{a['wrist_bend_left_deg']}/{a['wrist_bend_right_deg']}</td></tr></table>
<div class=v><video src="{name}_raw.mp4" controls loop muted></video><video src="{name}.mp4" controls loop muted autoplay></video></div>
<img src="{name}_strip.png"><img src="{name}_left.png"><img src="{name}_back.png"><img src="{name}_handR.png"><img src="{name}_handL.png"></section>""")
    html = ("<!doctype html><meta charset=utf-8><title>moveset</title><style>body{background:#16161a;color:#ddd;"
            "font:14px sans-serif;margin:20px}img{width:100%;margin:4px 0}video{width:49%}td,th{padding:2px 10px}"
            ".src{color:#888}</style>" + "".join(rows))
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as file:
        file.write(html)


if __name__ == "__main__":
    main()
