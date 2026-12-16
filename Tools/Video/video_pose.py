"""
3D body landmarks from a video of a person (motion capture without a suit), with Google's MediaPipe Pose Landmarker
(Apache-2.0; the "heavy" model, Tools/Video/models/pose_landmarker_heavy.task).

Runs in its own Python environment (Tools/Video/.mocap_venv: mediapipe, opencv-python, numpy):
    Tools/Video/.mocap_venv/Scripts/python Tools/Video/video_pose.py my_slash.mp4 --out out/mocap/my_slash.npz

Writes, per frame: 'world' - 33 landmarks in meters around the hips (MediaPipe's world landmarks: x to the image's
right, y down, z away from the camera), 'image' - the same landmarks in the picture (0..1, z relative), 'visible' -
how sure the model is of each one, 'found' - whether a person was found, and 'fps'. Turned into a skeleton's motion by
Tools/Blender/mocap_retarget.py
"""

import argparse
import os

import cv2
import mediapipe
import numpy

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "models", "pose_landmarker_heavy.task")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video")
    parser.add_argument("--out", required=True)
    parser.add_argument("--start", type=float, default=0.0, help="seconds to skip at the start")
    parser.add_argument("--end", type=float, default=0.0, help="seconds to stop at (0: the end)")
    parser.add_argument("--rotate", type=int, default=0, help="turn the picture 90/180/270 degrees first")
    options = parser.parse_args()

    vision = mediapipe.tasks.vision
    detector = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=mediapipe.tasks.BaseOptions(model_asset_path=MODEL),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.5,
        min_tracking_confidence=0.5))

    video = cv2.VideoCapture(options.video)
    fps = video.get(cv2.CAP_PROP_FPS) or 30.0
    turn = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}.get(options.rotate)
    world, image, visible, found = [], [], [], []
    index = 0
    while True:
        ok, frame = video.read()
        if not ok:
            break
        seconds = index / fps
        index += 1
        if seconds < options.start or (options.end and seconds > options.end):
            continue
        if turn is not None:
            frame = cv2.rotate(frame, turn)
        picture = mediapipe.Image(image_format=mediapipe.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        result = detector.detect_for_video(picture, int(seconds * 1000))
        if result.pose_world_landmarks:
            w = result.pose_world_landmarks[0]
            i = result.pose_landmarks[0]
            world.append([(p.x, p.y, p.z) for p in w])
            image.append([(p.x, p.y, p.z) for p in i])
            visible.append([p.visibility for p in i])
            found.append(True)
        else:
            world.append(world[-1] if world else [(0.0, 0.0, 0.0)] * 33)
            image.append(image[-1] if image else [(0.0, 0.0, 0.0)] * 33)
            visible.append([0.0] * 33)
            found.append(False)
    os.makedirs(os.path.dirname(os.path.abspath(options.out)), exist_ok=True)
    numpy.savez(options.out, world=numpy.array(world), image=numpy.array(image), visible=numpy.array(visible),
                found=numpy.array(found), fps=fps)
    print(f"[video_pose] {len(found)} frames at {fps:.1f} fps, person found in {sum(found)}", flush=True)


if __name__ == "__main__":
    main()
