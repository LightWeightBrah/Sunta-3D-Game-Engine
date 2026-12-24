"""Records the documentation's clips of the editor: the editor runs hidden and muted, an input script moves its
pointer, clicks and types, and the recording becomes an animated WebP (with a caption under each step) in docs/media.

    python Tools/Docs/record_editor.py                 every clip of Tools/Docs/editor_clips.py
    python Tools/Docs/record_editor.py ground player   only these clips
    python Tools/Docs/record_editor.py --list          the clips' names
    python Tools/Docs/record_editor.py --shots ground  no video: a picture at every step (to find the pointer's
                                                        positions while writing a clip)

A clip is a function of editor_clips.py that gets a Clip and calls its steps (click, type, field, caption ...).
Positions are pixels of the editor's window, which is always 1600 x 900 in a scripted run (the launcher's:
1100 x 680). Each clip starts in a fresh
copy of a new project (out/docs-capture/work/<clip>), or of the project another clip left (c.base = "<clip>": that
clip saved its scene with Ctrl+S at its end), so the tutorial's clips build one game step by step.

Needs: the Release editor (bin/Release-Windows-AMD64/SuntaEditor.exe), Pillow, imageio-ffmpeg.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EDITOR = ROOT / "bin" / "Release-Windows-AMD64" / ("SuntaEditor.exe" if os.name == "nt" else "SuntaEditor")
WORK = ROOT / "out" / "docs-capture" / "work"
MEDIA = ROOT / "docs" / "media" / "editor"
FONT = ROOT / "Sunta" / "res" / "Fonts" / "Crimson_Text" / "CrimsonText-SemiBold.ttf"

FPS = 30                 # the recording (SUNTA_FIXED_DT = 1 / FPS: every frame is one step of the script's time)
GIF_FPS = 12             # the WebP keeps every second frame
GIF_WIDTH = 1040
LETTER_SECONDS = 0.04    # "type": the engine types a letter every 0.04 s
START_SECONDS = 3.0      # the editor has loaded and drawn its first frames by then


class Clip:
    """The steps of one recording. Every step moves the clip's time on, so steps are written one after another"""

    def __init__(self, name):
        self.name = name
        self.time = START_SECONDS
        self.lines = ["0 record off"]
        self.captions = []          # (from, to, text)
        self.crop = None            # (left, top, right, bottom) of the window, None = all of it
        self.project_files = {}     # extra files of the project: path inside res/ -> text
        self.project_folders = {}   # extra folders copied into the project: path inside res/ -> folder of the repo
        self.base = None            # a clip whose project (as it saved it) this one starts from
        self.expectations = []      # (entity, "component.field" or "component", value): checked in the saved scene
        self.zooms = []             # (from, region of the window or None): the recording shows only that part
        self.launcher = False       # True: the editor starts without a project, in its launcher (1100 x 680)
        self.recent_projects = []   # the launcher's list: folders of the repo, e.g. "Projects/ScrapSouls"
        self.is_recording = False
        self.pointer = (800, 450)
        self.at(*self.pointer)
        # The editor starts flying its camera (mouse and W A S D): a clip may frame its view first
        # (c.fly(...) before c.record()), then c.record() presses Tab, which frees the pointer for the panels
        self.is_flying = True

    # --- the script -------------------------------------------------------------------------------------------
    def add(self, command):
        self.lines.append("{:.3f} {}".format(self.time, command))

    def wait(self, seconds):
        self.time += seconds
        return self

    def at(self, x, y):
        """The pointer jumps there (before the recording starts, or to hide a jump)"""
        self.add("cursor {} {}".format(x, y))
        self.pointer = (x, y)
        return self

    def move(self, x, y, seconds=0.45):
        self.add("cursor {} {} {}".format(x, y, seconds))
        self.pointer = (x, y)
        return self.wait(seconds + 0.05)

    def press(self, button="Mouse1"):
        self.add("down " + button)
        return self.wait(0.12)

    def release(self, button="Mouse1"):
        self.add("up " + button)
        return self.wait(0.05)

    def click(self, x=None, y=None, seconds=0.45, pause=0.35, button="Mouse1"):
        if x is not None:
            self.move(x, y, seconds)
            self.wait(0.1)          # (the GUI sees the pointer over the button before it is pressed)
        self.press(button)
        self.release(button)
        return self.wait(pause)

    def double_click(self, x=None, y=None, seconds=0.45, pause=0.35):
        if x is not None:
            self.move(x, y, seconds)
        for _ in range(2):
            self.add("down Mouse1")
            self.wait(0.05)
            self.add("up Mouse1")
            self.wait(0.05)
        return self.wait(pause)

    def drag(self, x, y, to_x, to_y, seconds=0.8):
        self.move(x, y)
        self.press()
        self.move(to_x, to_y, seconds)
        self.release()
        return self.wait(0.3)

    def wheel(self, steps, pause=0.4):
        """The mouse wheel over the panel under the pointer (negative: scrolls down)"""
        self.add("wheel {}".format(steps))
        return self.wait(pause)

    def key(self, name, pause=0.15):
        self.add("tap " + name)
        return self.wait(pause)

    def hold(self, name, seconds):
        self.add("hold {} {}".format(name, seconds))
        return self

    def combo(self, modifier, name):
        self.add("down " + modifier)
        self.wait(0.05)
        self.add("tap " + name)
        self.wait(0.05)
        self.add("up " + modifier)
        return self.wait(0.1)

    def type(self, text, pause=0.25):
        self.add("type " + text)
        return self.wait(len(text) * LETTER_SECONDS + pause)

    def text(self, x, y, value):
        """A text field: click, select all, type, Enter"""
        self.click(x, y, pause=0.15)
        self.combo("Ctrl", "A")
        self.type(str(value), pause=0.1)
        return self.key("Enter", pause=0.4)

    def field(self, x, y, value, seconds=0.45):
        """A number or text field of the Inspector: double click, select all, type, Enter"""
        self.double_click(x, y, seconds, pause=0.15)
        self.combo("Ctrl", "A")
        self.type(str(value), pause=0.1)
        self.key("Enter", pause=0.3)
        return self

    def vector(self, x, y, values, step=70, seconds=0.45):
        """Three fields of a vector (position, rotation, scale), from the first one at x, y"""
        for i, value in enumerate(values):
            self.field(x + i * step, y, value, seconds if i == 0 else 0.25)
        return self

    def search(self, text):
        """In an open Add Component popup: type the name, the first match is taken with Enter"""
        self.type(text, pause=0.4)
        return self.key("Enter", pause=0.5)

    # --- the recording ----------------------------------------------------------------------------------------
    def view(self, x, y, z, pitch, yaw=-90.0):
        """The editor's camera jumps there, turned pitch degrees up and yaw around (-90: looking along -Z)"""
        self.add("view {} {} {} {} {}".format(x, y, z, pitch, yaw))
        return self.wait(0.1)

    def look_at(self, eye, target):
        """The editor's camera at eye, looking at target"""
        import math
        dx, dy, dz = (target[i] - eye[i] for i in range(3))
        yaw = math.degrees(math.atan2(dz, dx))
        pitch = math.degrees(math.atan2(dy, math.hypot(dx, dz)))
        return self.view(eye[0], eye[1], eye[2], round(pitch, 2), round(yaw, 2))

    def fly(self, look_x=0, look_y=0, back=0.0, up=0.0, right=0.0):
        """Frames the editor's view before the recording: turns the camera (mouse pixels), then flies it back, up
        and right for that many seconds (negative: the other way)"""
        if look_x or look_y:
            self.add("look {} {} 0.3".format(look_x, look_y))
            self.wait(0.4)
        for key, other, seconds in (("S", "W", back), ("Space", "Shift", up), ("D", "A", right)):
            if seconds:
                self.hold(key if seconds > 0 else other, abs(seconds))
                self.wait(abs(seconds) + 0.1)
        return self

    def record(self, is_on=True):
        if is_on and self.is_flying:
            self.key("Tab", pause=0.3)
            self.is_flying = False
        self.add("record on" if is_on else "record off")
        self.is_recording = is_on
        return self

    def zoom(self, region=(321, 66, 1278, 672)):
        """From now the recording shows only this part of the window (default: the scene's view, where the game
        plays), bigger; zoom(None) shows the whole editor again"""
        self.zooms.append((self.time, region))
        return self

    def caption(self, text, seconds=None):
        """A caption under the picture from now: until the next caption (or for SECONDS)"""
        if self.captions and self.captions[-1][1] is None:
            self.captions[-1] = (self.captions[-1][0], self.time, self.captions[-1][2])
        self.captions.append((self.time, None if seconds is None else self.time + seconds, text))
        return self

    def save(self):
        """Ctrl+S: the scene is saved (a clip that is the base of another one ends with it)"""
        return self.combo("Ctrl", "S").wait(0.3)

    def menu(self, name, item_y, item_x=None):
        """A menu of the menu bar, then its item at the height item_y"""
        import editor_clips
        x, y = editor_clips.MENU[name]
        self.click(x, y, pause=0.4)
        return self.click(item_x if item_x is not None else x + 60, item_y, pause=0.5)

    def expect(self, entity, path, value=None):
        """After the clip, its saved scene must have it: expect("Sun", "transform.rotation", [-45, 35, 0]), or
        expect("Floor", "environment") for a component (a click that missed shows up here, not in the docs)"""
        self.expectations.append((entity, path, value))
        return self

    def shot(self, name):
        self.add("shot " + name)
        return self

    def end(self, linger=1.2):
        self.wait(linger)
        if self.captions and self.captions[-1][1] is None:
            self.captions[-1] = (self.captions[-1][0], self.time, self.captions[-1][2])
        self.add("quit")
        return self


# --- running it ---------------------------------------------------------------------------------------------------
def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def fresh_project(clip):
    folder = WORK / clip.name
    if folder.exists():
        shutil.rmtree(folder)
    if clip.base:
        base = WORK / clip.base
        if not base.exists():
            raise SystemExit("{}: record its base clip '{}' first".format(clip.name, clip.base))
        shutil.copytree(base, folder)
        for path, text in clip.project_files.items():
            target = folder / "res" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        return folder
    (folder / "res" / "Scenes").mkdir(parents=True)
    (folder / "res" / "game.config").write_text(
        '{\n "name": "MyFirstSouls",\n "start_scene": "",\n "window_width": 1280,\n "window_height": 720,\n'
        ' "fullscreen": false,\n "vsync": true\n}\n', encoding="utf-8")
    for path, text in clip.project_files.items():
        target = folder / "res" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    for path, source in clip.project_folders.items():
        shutil.copytree(ROOT / source, folder / "res" / path)
    return folder


def run(clip, shots_only=False):
    project = None if clip.launcher else fresh_project(clip)
    out = WORK / (clip.name + "_out")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    script = out / "script.txt"
    lines = list(clip.lines)
    if shots_only:
        # a picture after every step instead of a video
        lines = [l for l in lines if " record " not in l]
        times = sorted({float(l.split()[0]) for l in lines})
        lines += ["{:.3f} shot step_{:03d}".format(t + 0.2, i) for i, t in enumerate(times)]
    script.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Play mode writes a temporary scene backup. Keep it separate from other editor sessions.
    temp = out / "temp"
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp),
               SUNTA_MUTE="1", SUNTA_BACKGROUND="1", SUNTA_INPUT_SCRIPT=str(script),
               SUNTA_TEST_OUT=str(out), SUNTA_FIXED_DT=str(1.0 / FPS), SUNTA_FFMPEG=ffmpeg(),
               # the editor's own settings (recent projects, camera speed) of a recording are its own, not the user's
               APPDATA=str(WORK / "settings"), XDG_CONFIG_HOME=str(WORK / "settings"))
    if not shots_only:
        env["SUNTA_RECORD_VIDEO"] = str(out / "clip.mp4")
    arguments = [str(EDITOR)]
    if project is not None:
        arguments.append(str(project))
    else:
        write_launcher_settings(clip)
    with open(out / "editor.log", "w", encoding="utf-8", errors="replace") as log:
        subprocess.run(arguments, cwd=EDITOR.parent, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=600)
    return out


def write_launcher_settings(clip):
    """The recording's own editor settings: the launcher lists the clip's recent projects and stays open"""
    import json
    folder = WORK / "settings" / "SuntaEngine"
    folder.mkdir(parents=True, exist_ok=True)
    settings = {"recent_projects": [(ROOT / p).as_posix() for p in clip.recent_projects],
                "open_last_project_on_startup": False, "development_build": False, "camera_speed": 3.5}
    (folder / "editor_settings.json").write_text(json.dumps(settings, indent="\t") + "\n", encoding="utf-8")


def check_scene(clip):
    """The clip's expectations against the scene it saved: False (and what differs) when a click missed"""
    import json
    if not clip.expectations:
        return True
    scene = json.loads((WORK / clip.name / "res" / "Scenes" / "Main.scene").read_text(encoding="utf-8"))
    entities = {e.get("tag", {}).get("name"): e for e in scene["entities"]}
    is_ok = True
    for entity, path, value in clip.expectations:
        data = entities.get(entity)
        for key in path.split("."):
            if isinstance(data, list) and key.isdigit() and int(key) < len(data):
                data = data[int(key)]
            else:
                data = data.get(key) if isinstance(data, dict) else None
        found = data is not None if value is None else (
            isinstance(data, list) and len(data) == len(value) and all(abs(a - b) < 1e-3 for a, b in zip(data, value))
            if isinstance(value, list) else data == value)
        if not found:
            print("  {}: {} {} is {}, expected {}".format(clip.name, entity, path, data, value))
            is_ok = False
    return is_ok


def zoom_at(clip, seconds):
    box = None
    for start, region in clip.zooms:
        if start <= seconds:
            box = region
    return box


def caption_at(clip, seconds):
    for start, stop, text in clip.captions:
        if start <= seconds < (stop if stop is not None else 1e9):
            return text
    return None


def to_webp(clip, out):
    from PIL import Image, ImageDraw, ImageFont
    video = out / "clip.video.mp4"
    if not video.exists():
        raise SystemExit("{}: no video was recorded (see {})".format(clip.name, out / "editor.log"))
    frames = out / "frames"
    frames.mkdir(exist_ok=True)
    subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", str(video), "-vf", "fps={}".format(GIF_FPS),
                    str(frames / "f_%05d.png")], check=True)

    # The recording starts at the first "record on": the time of frame i is that moment + i / GIF_FPS
    first = min(float(l.split()[0]) for l in clip.lines if l.endswith("record on"))
    font = ImageFont.truetype(str(FONT), 30)
    pictures = []
    paths = sorted(frames.glob("f_*.png"))
    # The loading screen draws itself into the recording before the script starts: those frames go (its Hierarchy
    # panel, textured, is dark-red stone, the loading screen is black there)
    while not clip.launcher and paths and sum(Image.open(paths[0]).convert("L").crop((20, 300, 300, 600)).resize((8, 8)).get_flattened_data()) < 64 * 12:
        paths.pop(0)
    # Every frame of the clip has one size: the whole window (or the clip's crop) at GIF_WIDTH; a zoomed part
    # (c.zoom: the game's view while it plays) is fitted into it
    full = clip.crop or ((0, 0, 1100, 680) if clip.launcher else (0, 0, 1600, 900))
    width = GIF_WIDTH
    height = round((full[3] - full[1]) * width / (full[2] - full[0]))
    bar = 52
    for i, path in enumerate(paths):
        seconds = first + i / GIF_FPS
        image = Image.open(path).convert("RGB")
        box = zoom_at(clip, seconds) or full
        image = image.crop(box)
        scale = min(width / image.width, height / image.height)
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
        framed = Image.new("RGB", (width, height + bar), (22, 16, 14))
        framed.paste(image, ((width - image.width) // 2, (height - image.height) // 2))
        text = caption_at(clip, seconds)
        if text:
            draw = ImageDraw.Draw(framed)
            draw.text((width // 2, height + bar // 2), text, font=font, fill=(236, 222, 196), anchor="mm")
        pictures.append(framed)

    MEDIA.mkdir(parents=True, exist_ok=True)
    target = MEDIA / (clip.name + ".webp")
    pictures[0].save(target, save_all=True, append_images=pictures[1:], duration=round(1000 / GIF_FPS), loop=0,
                     quality=62, method=6)
    # The last frame as a still (for a page that wants a picture, not an animation)
    print("{}: {} frames, {} KB".format(target.relative_to(ROOT), len(pictures), target.stat().st_size // 1024))
    return target


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import editor_clips
    clips = editor_clips.CLIPS
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--list" in sys.argv:
        print("\n".join(clips))
        return
    for name in args or list(clips):
        clip = Clip(name)
        clips[name](clip)
        if not clip.lines[-1].endswith("quit"):
            clip.end()
        out = run(clip, shots_only="--shots" in sys.argv)
        if not check_scene(clip):
            print("{}: the saved scene is not what the clip meant (a click missed?): see the pictures with --shots"
                  .format(name))
            if "--shots" not in sys.argv:
                sys.exit(1)
        if "--shots" in sys.argv:
            print("{}: pictures in {}".format(name, out))
        else:
            to_webp(clip, out)


if __name__ == "__main__":
    main()
