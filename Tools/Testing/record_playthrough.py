"""Records a playthrough of a built game as a video with its sound, for watching.

    python Tools/Testing/record_playthrough.py <game.exe> <input_script.txt> <out.mp4> [--timeout SECONDS] [--step 0.0333]

The game runs hidden (SUNTA_BACKGROUND), driven by the input script (the test bot's commands, see
Sunta/src/Sunta/Core/InputPlayback.cpp). Each frame is one fixed step of game time (SUNTA_FIXED_DT), drawn at full HD
and piped to ffmpeg (SUNTA_RECORD_VIDEO); the sound goes to no device, only into a .wav step by step with the frames,
so nothing is heard while it records. At the end the picture and the sound are joined into <out.mp4>.
ffmpeg: the one bundled with the Python package imageio-ffmpeg (pip install imageio-ffmpeg), or 'ffmpeg' on the PATH.
"""
import argparse
import os
import subprocess
import sys


def find_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exe")
    parser.add_argument("script")
    parser.add_argument("out")
    parser.add_argument("--timeout", type=float, default=3600.0)
    parser.add_argument("--keep", action="store_true", help="keep the separate picture and sound files")
    parser.add_argument("--step", default="0.0333")
    args = parser.parse_args()

    exe = os.path.abspath(args.exe)
    out = os.path.abspath(args.out)
    base = os.path.splitext(out)[0]
    video, sound = base + ".video.mp4", base + ".wav"
    test_out = base + "_frames"
    os.makedirs(test_out, exist_ok=True)
    ffmpeg = find_ffmpeg()

    env = dict(os.environ, SUNTA_BACKGROUND="1", SUNTA_MUTE="1", SUNTA_FIXED_DT=args.step,
               SUNTA_INPUT_SCRIPT=os.path.abspath(args.script), SUNTA_TEST_OUT=test_out,
               SUNTA_RECORD_VIDEO=out, SUNTA_FFMPEG=ffmpeg)
    try:
        subprocess.run([exe], cwd=os.path.dirname(exe), env=env, timeout=args.timeout,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        print("the game ran past the timeout; what was recorded is kept", file=sys.stderr)

    if not os.path.exists(video) or os.path.getsize(video) == 0:
        sys.exit("no video was recorded: see %s.log and the game's log" % video)
    joined = [ffmpeg, "-y", "-loglevel", "error", "-i", video]
    # (the picture decides the length: a sound cut short is padded with silence, never the picture cut to it)
    joined += ["-i", sound, "-af", "apad", "-c:a", "aac", "-b:a", "192k", "-shortest"] if os.path.exists(sound) else []
    subprocess.run(joined + ["-c:v", "copy", "-movflags", "+faststart", out], check=True)
    for leftover in ((video, video + ".log", sound) if not args.keep else ()):
        if os.path.exists(leftover):
            os.remove(leftover)
    print(out)


if __name__ == "__main__":
    main()
