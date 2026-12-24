<div align="center">
  <h1>Sunta Engine 3D</h1>
  <img src="Sunta/res/App/engine_logo.png" width="400" alt="Sunta Engine Logo" />
  <p align="center">
    <a href="https://github.com/LightWeightBrah/Sunta-3D-Game-Engine/actions/workflows/build.yml"><img src="https://github.com/LightWeightBrah/Sunta-3D-Game-Engine/actions/workflows/build.yml/badge.svg" alt="CI Status" valign="middle"></a>
    <a href="https://github.com/LightWeightBrah/Sunta-3D-Game-Engine/releases"><img src="https://img.shields.io/github/v/tag/LightWeightBrah/Sunta-3D-Game-Engine?label=version&color=orange" alt="Version" valign="middle"></a>
    <a href="LICENSE"><img src="https://img.shields.io/github/license/LightWeightBrah/Sunta-3D-Game-Engine?color=blue" alt="License" valign="middle"></a>
  </p>

  <p><i>A custom 3D game engine in C++ and OpenGL with a built-in editor, Lua scripting and one-click game builds.</i></p>
</div>

---

## Quick Start
1. Download the engine for your system from [Releases](https://github.com/LightWeightBrah/Sunta-3D-Game-Engine/releases) (a `.zip` for Windows, a `.tar.gz` for Linux and macOS) and unpack the whole folder.
2. Start `SuntaEditor`.
3. In the launcher click **Open Sample Project**, or create a project of your own.
4. Press the play button in the toolbar to run the scene, or choose `Project > Project Settings > Save and Build Game` to make a game you can send to players.

**Just want to play?** [Version 1.0.0](https://github.com/LightWeightBrah/Sunta-3D-Game-Engine/releases/tag/v1.0.0)
includes Scrap Souls, Grave Crown and Strongest in History Vs Today for Windows, Linux and macOS.
Unpack the whole archive and start the game's executable.

**What's newer in main?** [Build from source](#building-the-engine) for the searchable Inspector, enemy
prototypes, remappable controls and the new scenery shown below. The v1.0.0 downloads predate these changes.

**Documentation** (in [`docs/`](docs/index.md), ready for GitHub Pages): [Getting started](docs/getting-started.md),
a step-by-step [tutorial for a small souls-like](docs/tutorial-soulslike.md) with every step recorded in the editor,
[Scripting](docs/scripting.md),
the [Components](docs/components.md) and [Scripting reference](docs/scripting-reference.md) (both generated from the
engine's code by `Tools/Docs/`), and [Testing a game automatically](docs/testing.md).

---

## Showcase

<div align="center">
  <h3>Editor</h3>
  <img src="docs/media/editor.webp" width="800" alt="The Sunta editor: hierarchy, inspector, gizmos and docking windows" />
  <p><i>Select an entity and type part of a component name to filter the Inspector. Tag and Transform stay above Add Component and the search field as you scroll.</i></p>
</div>

<div align="center">
  <h3>Enemy Prototypes</h3>
  <img src="docs/media/editor/guards.png" width="720" alt="The Hollow Guard and Court Guard attacking in the tutorial courtyard" />
  <p><i>Choose Entity &gt; Enemy Prototypes to try a fast Hollow Guard or a tougher Court Guard. Each comes with a sword, animations and combat behavior.</i></p>
</div>

<div align="center">
  <h3>Project and Player Controls</h3>
  <img src="docs/media/controls.webp" width="800" alt="Opening Project > Input Bindings in the editor" />
  <p><i>Set the defaults in Project &gt; Input Bindings. Players can change them under Esc &gt; Controls or press R in the bindings list and confirm to restore the project's layout.</i></p>
</div>

<br />

<div align="center">
  <h3>Play Mode and Lua Scripting</h3>
  <img src="docs/media/play-mode.webp" width="800" alt="Playing Scrap Souls and returning to the editor" />
  <p><i>Press play to run the scene in the editor. Gameplay is written in Lua, and a script reloads as soon as you save it, so you can change the game while it runs.</i></p>
</div>

<br />

<div align="center">
  <h3>Lighting and Materials</h3>
  <img src="docs/media/lighting.webp" width="800" alt="Filtering Moonlight's components to inspect the directional light" />
  <p><i>Phong lighting with directional, point and spot lights. Specular maps decide how shiny each pixel of a surface is, so metal and matte parts can share one material.</i></p>
</div>

<br />

<div align="center">
  <h3>Physics</h3>
  <img src="docs/media/physics.webp" width="800" alt="A pyramid of crates knocked over by falling boxes and a thrown block" />
  <p><i>Rigid bodies with mass, friction, bounce and spin: oriented boxes collide (SAT) and come to rest stacked; collision layers, triggers that report enter, stay and exit, and raycasts. The scene is <code>Projects/Showcase</code> (made by its own script).</i></p>
</div>

<br />

<div align="center">
  <h3>Skeletal Animation</h3>
  <img src="docs/media/skeletal-animation.webp" width="800" alt="Knights and a boss, each playing another animation of its model" />
  <p><i>Skinned glTF and FBX models with their clips: bones driven on the CPU, smooth cross-fades between clips, an upper-body layer (blocking while walking), held items on bones and procedural aim of the strikes. The scene is <code>Projects/Showcase</code>.</i></p>
</div>

<br />

<div align="center">
  <h3>Game Camera</h3>
  <img src="docs/media/camera.webp" width="800" alt="Creating a game camera from the editor view" />
  <p><i>Place a camera in the scene or create one from the current editor view. The editor shows what it sees, and Play mode uses it.</i></p>
</div>

<br />

<div align="center">
  <h3>Project Launcher and One-Click Build</h3>
  <img src="docs/media/project-launcher.png" width="800" alt="The project launcher with recent projects" />
  <p><i>The launcher lists your recent projects and the sample project. When the game is ready, one click packages it into a folder for players, no compiler needed.</i></p>
</div>

<br />

<div align="center">
  <h3>Sample Game: Grave Crown</h3>
  <img src="docs/media/gc-passage.png" width="356" alt="A glowing gate between stone pillars on the plains" />
  <img src="docs/media/gc-organ.png" width="356" alt="The pipe organ in the sunken monastery" />
  <br />
  <img src="docs/media/gc-crypt.webp" width="720" alt="The king fights hollow knights in a candle-lit crypt, in the game's pixel-art look" />
  <p><i>The third sample game and the biggest one: a dark gothic souls-like in the spirit of Sekiro with a bit of Elden
  Ring, in a pixel-art look made by the engine's post-processing (a low-resolution picture, a palette with color ramps,
  ink from the depth). It wakes in a crypt with an opening cutscene, then opens onto plains, a sunken monastery and a
  valley with a walking giant.</i></p>
  <img src="docs/media/gc-plains-horse.webp" width="356" alt="Riding a horse across the plains and cutting from the saddle" />
  <img src="docs/media/gc-stealth.webp" width="356" alt="Sneaking up on a knight at a vigil and the deathblow prompt" />
  <p><i>A horse to ride and fight from (a skeleton rider charges on his own), and stealth: enemies notice the king over
  time ("?" then "!"), crouching keeps him quiet and a silent deathblow from behind ends a foe at once.</i></p>
  <img src="docs/media/gc-titan-climb.webp" width="720" alt="Climbing the back of a walking titan, a shrine on its spine" />
  <p><i>The final set piece: an earth titan walks the burning valley with a shrine on its back. Break the seal on its
  ankle and it kneels; climb its belt chain, its plates and its ribs while it tries to shake the king off, throw the
  wrist chain to zip up to a hold, then duel the God of Chains in the shrine on its spine. Climbing on moving bones,
  carrying on moving surfaces and the zip are general engine components.</i></p>
  <img src="docs/media/gc-god-duel.webp" width="356" alt="The duel with the God of Chains in the shrine" />
  <img src="docs/media/gc-monastery.webp" width="356" alt="The Drowned Abbot fought in the flooded hall of the sunken monastery" />
  <p><i>Bosses with intros, two phases and defeat scenes; a raven to scout a boss before the fight and a readiness
  page that rewards preparation; weapon forms (a chain blade, a great sword) with skills; a world that reacts: crows fly
  up, grass is cut by a low swing, blood, footprints and hoofprints stay on the ground, water splashes, banners and capes
  move in one shared wind.</i></p>
</div>

<br />

<div align="center">
  <h3>Sample Game: Scrap Souls</h3>
  <img src="docs/media/scrapsouls-smithy.png" width="720" alt="The anvil and furnace in the castle smithy" />
  <br />
  <img src="docs/media/scrapsouls-boss.webp" width="720" alt="A boss fight in a castle in the style of the first Dark Souls" />
  <p><i>The first sample game, in the style of the first Dark Souls: slow, heavy combat, a castle of corridors and a boss
  behind a fog gate. It uses the engine's plain defaults: none of Grave Crown's newer rules (stealth, a camera that
  looks past bodies, a hold to skip cutscenes) are turned on in its scene, so it plays as it always did.</i></p>
</div>

<br />

<div align="center">
  <h3>Sample Game: Strongest in History Vs Today</h3>
  <img src="docs/media/sih-tram.png" width="720" alt="An abandoned tram in the ruined city" />
  <br />
  <img src="docs/media/sih-fight.webp" width="720" alt="A fist fight with a boss: arcs of light on every swing, rings on every hit" />
  <p><i>A parody boss fight made only from the engine's general components, data of the scene and Lua: a fist fight with
  combos, blocks, parries and rolls, effects on every swing and hit, and a boss in four phases.</i></p>
  <img src="docs/media/sih-domain-sign.jpg" width="356" alt="The boss making the sign of his domain" />
  <img src="docs/media/sih-domain.jpg" width="356" alt="Domain Expansion: the temple rises out of the arena" />
  <p><i>The boss's domain opens with a staged sequence of cutscenes timed to the soundtrack: the sky turns, a temple rises
  out of the ground and thousands of stars fly out of its dome.</i></p>
  <img src="docs/media/sih-diddy-domain.webp" width="720" alt="The player's domain: a whirl of baby oil, oil over the arena and two waves crashing on the boss" />
  <p><i>The player's own domain, staged like the film: a close-up of the hand sign, a whirl of liquid made of
  effect shapes, the floor of the arena covered with oil and two waves running in from both sides of the boss.</i></p>
  <img src="docs/media/sih-armor.webp" width="720" alt="The boss's transformation: his armor falls out of a rift and snaps onto him" />
  <p><i>At zero health of his last stand the boss doesn't fall: a rift drops his armor and his sword, the pieces fly
  onto him in two beats and the engine puts his armored model on in their place (a model swapped at runtime, the
  same skeleton and clip names), then he fights with a great sword in two more phases.</i></p>
  <img src="docs/media/sih-smile.jpg" width="356" alt="A close-up of the boss's face as he smiles" />
  <img src="docs/media/sih-summon.jpg" width="356" alt="The summon grows a blade of light, its wheel over its head" />
  <p><i>Faces act in the close shots: the boss's smile is a morph target of his head (the engine's model expression),
  made by the character generator from the corners of his mouth. His summon adapts to what hurts it - the wheel over
  its head turns an eighth each time - rushes through a player who keeps away and grows a blade of light at half health.</i></p>
  <img src="docs/media/sih-crystal-vessel.webp" width="720" alt="The player's answer: a bottle of baby oil, the sign, crystal armor and a crystal sword" />
  <p><i>The player's answer to the armor, shot by shot from the user's scenario: a bottle of baby oil gathers beside his
  open hand, bursts as he makes the sign, the oil crystallizes into armor on him and a sword of frozen oil comes out of
  a burst - rendered with the engine's see-through crystal material: what is behind it shows through, bent by its
  surface (the scene is copied after the solid parts and the crystal ones sample it).</i></p>
  <img src="docs/media/sih-tide.png" width="720" alt="The armored player's four ability slots, including Tide" />
  <p><i>This HUD demonstration starts with crystal armor equipped to show Tide. Its fourth slot follows the player's key binding and shows the 14-second cooldown.</i></p>
  <img src="docs/media/sih-armored.jpg" width="356" alt="The armored boss with his burning sword and the seal behind his back" />
  <img src="docs/media/sih-jump-plunge.webp" width="356" alt="A jump and a plunge into the ground with a shockwave" />
  <p><i>A hexagonal seal burns behind the boss from the summoning on. The player can jump, kick from the air or plunge
  both fists into the ground with a shockwave (general Jump and Jump Attack actions of the engine).</i></p>
  <p><i>The game ships without the film and music. Opening the project in the editor offers to download them.
  On Windows you can also run <code>Projects/StrongestInHistoryVsToday/Tools/get_film_media.bat</code> with Python 3.10 or later.</i></p>
</div>

---

## Features

**Editor**
* Dockable windows: hierarchy, inspector, file browser, project settings.
* Transform gizmos, a free-fly editor camera and a game camera that can be created from the current view.
* Play mode with Lua hot-reload.
* Project launcher with recent projects and a sample project.
* Project settings: game name, start scene, window size, fullscreen, vsync and game icon.
* Tracking of unsaved changes with the usual shortcuts (`Ctrl+N`, `Ctrl+O`, `Ctrl+S`, `Ctrl+Shift+S`).
* **Build Game:** packages a project into a folder for players. The game icon is made from one PNG for the system you build on. The build also works without a window: `SuntaEditor --build-game <project folder>`.

**Souls-like gameplay** (general components, a game's names and numbers are data of its scene)
* **Character Actions:** light combos, heavy attacks, running, leaping and riposte attacks, each attack with its own hit
  window, damage and cancel point; rolls and backsteps with invulnerability; jumps with attacks from the air and a
  plunge with its own shockwave; blocking, parrying, poise, hyper armor and stamina; staggers that can be rolled out of
  and a short immunity to a volley of projectiles.
* **Strike Aim:** while a character attacks, its spine bends and turns towards the enemy's face or chest (an aim
  offset), so animations made for an opponent of another height still land where they look like they land.
* **Enemies and bosses:** a state machine of enemies extended from Lua, lock-on with switching, a fog gate into the
  arena, boss phases with health floors, a summon, spells and projectiles.
* **Healing flask, currency, bonfires and level up**, all with display names of the game's own choosing.
* **Effects:** instanced particles (glow, flame, smoke, sparks, rings) with drag and three-colour lifetimes, effect
  shapes (rings, slash arcs, flashes) composed into named effects, swarms of thousands of meshes, weapon trails, bloom,
  hit stop, camera shake and an impact frame.
* **Cutscenes:** sequences of camera shots and character moves, skippable, chained into staged moments; a shot started
  during another cuts in on it, and the HUD stays away between the shots of one scene. Faces can act in them: a
  model's first morph target is its expression (`model.expression`, e.g. a smile), and a character can be outlined in
  light (`model.rimGlow`) for the moment a technique is called. *View > Show Cutscene Camera Paths* draws every shot's
  camera points and the curve its camera flies along in the editor; a quick-time event (pressing a key quickly, a
  button on the screen popping with each press) is a cutscene setting.
* **Knockback:** a blow can throw the one it staggers back along the ground - sliding back on the feet, slowing
  down in a trail of dust, standing up clean (`hitbox.knockback`, `characterActions:knockBack()`).
* **Transformations at runtime:** a script can put another model on a character (same skeleton, same clip names), switch
  its weapons' hitboxes, change the timing of its attacks and the effects of its swings - a boss that takes up armor and
  a sword in the middle of the fight.
* **Follow camera** that rises over low obstacles behind the player instead of coming up to their head, and goes
  through unseen walls.
* **Stealth and perception:** enemies notice the player over time by sight and sound, call their neighbours, patrol
  and sleep; crouching and a silent deathblow from behind (all off unless an enemy has a notice time).
* **Climbing:** walls, ledges and ropes to grab, climb, shimmy, hop between and climb over, also on the bones of a
  moving giant (Climbable, Climber, Moving Surface); a giant can shake the climbers off.
* **Wrist chain (Tether):** pulls a foe in, or the thrower to a heavy one; thrown at a climbable anchor it zips the
  thrower up to hang on it.
* **Mounts:** riding a horse, fighting from the saddle, enemy riders.
* **Weapon forms and skills, items, books, readiness before a boss** and a raven to scout it.
* **One game's rules are another game's options:** the newer camera (looking past bodies, keeping off walls), a hold
  to skip cutscenes, a gap before a blow's step and a slow turn back after a roll are component settings that default
  to the older games' feel, so each souls-like made with the engine picks its own.

**Automated testing**
* `SUNTA_INPUT_SCRIPT=<file>` plays keyboard and mouse input from a text file (taps, holds, mouse looks, saved frames)
  and a test bot locks on, approaches and fights an enemy, so a test really plays the game.
* `SUNTA_COMBAT_LOG=1` writes every swing to a CSV: whether it landed and at which height of the target's body;
  `SUNTA_COMBAT_TRACE=1` adds where each fist, foot or weapon is in every frame of an attack.
* `SUNTA_FIXED_DT=0.033` advances the game by fixed steps for smooth recordings; `SUNTA_MUTE=1` silences test runs.

**Engine**
* **Shaders of your own:** every `.shader` file in a game's `res` folder is loaded by its file name and can be chosen
  by its materials; an Environment's `screen_shader` draws the finished picture with the game's own shader. The
  general ones (lit, pixel art, liquid, foliage, particles, water marks, sky) come with the engine for every project.
* **Rendering:** wrappers for OpenGL objects (VAO, VBO, EBO, textures, shaders), Phong lighting with directional, point and spot lights, shadows, fog, specular and emissive maps, materials (a *Crystal* setting renders clear crystal or ice: Fresnel edges, light caught inside, glints; set by a material named `*crystal*`) and a debug renderer for colliders.
* **ECS:** a data-oriented entity component system. Components: Tag, Transform, Script, Mesh, Model, Animator, Directional / Point / Spot Light, Box Collider, Physics Body and Camera.
* **Physics:** collisions (Separating Axis Theorem), collision layers, triggers (enter, stay, exit) and raycasts.
* **Audio:** spatial sounds heard from the game camera, looping Audio Sources, character sounds played by the fight (swings, hits, blocks, parries, footsteps), battle music with fades; `.wav`, `.ogg`, `.flac` and `.mp3`.
* **Scripting:** gameplay in Lua ([sol2](https://github.com/ThePhD/sol2)) with access to transforms, physics bodies and input.
* **Assets:** OBJ, FBX, glTF and Collada models through Assimp. Scenes are JSON files, and resource paths are virtual (`@engine/...`, `@game/...`), so projects can be moved between computers.
* **Platforms:** Windows, Linux and macOS, built by CI on every commit.
* Also: a resource manager, an input manager, an event bus, dirty-flag transform updates and a logger that writes to a file.

---

## Tech Stack
* [**GLFW**](https://www.glfw.org/) - window and context management.
* [**GLAD**](https://glad.dav1d.de/) - OpenGL function loading.
* [**GLM**](https://github.com/g-truc/glm) - linear algebra and mathematics.
* [**ImGui**](https://github.com/ocornut/imgui) - editor interface (docking and viewports).
* [**ImGuizmo**](https://github.com/CedricGuillemet/ImGuizmo) - transform gizmos in the editor.
* [**Assimp**](https://www.assimp.org/) - 3D model and animation loading.
* [**stb_image**](https://github.com/nothings/stb) - texture and image loading.
* [**miniaudio**](https://github.com/mackron/miniaudio) and [**stb_vorbis**](https://github.com/nothings/stb) - sound playback and `.ogg` decoding.
* [**pl_mpeg**](https://github.com/phoboslab/pl_mpeg) - MPEG-1 video for cutscenes.
* [**Lua**](https://www.lua.org/) and [**sol2**](https://github.com/ThePhD/sol2) - gameplay scripting.
* [**nlohmann/json**](https://github.com/nlohmann/json) - scene and config files.
* [**nativefiledialog-extended**](https://github.com/btzy/nativefiledialog-extended) - native file and folder dialogs.

---

## Lines of Code
How big the engine and each game made with it are, counted automatically:

<!-- LINES-OF-CODE:START -->

| Part | Lines of code | Files | Languages |
|---|---:|---:|---|
| Engine core (`Sunta/src`, without the editor) | 50,466 | 371 | C++ 50,466 |
| Editor (`Sunta/src/Sunta/Editor`, `Apps/Editor`) | 7,154 | 67 | C++ 7,154 |
| Game runtime (`Apps/Runtime`) | 35 | 1 | C++ 35 |
| Shaders and engine scripts (`Sunta/res`) | 2,545 | 23 | GLSL 2,501, Lua 44 |
| Build (CMake, `cmake/`) | 252 | 5 | CMake 252 |
| Tools (`Tools/`: asset generators, tests, docs) | 15,275 | 68 | Python 15,080, Shell 164, JavaScript 31 |
| **Engine in all** | **75,727** | **535** | |
| Game: [`GraveCrown`](Projects/GraveCrown) | 14,655 | 59 | Python 12,915, Lua 1,740 |
| Game: [`StrongestInHistoryVsToday`](Projects/StrongestInHistoryVsToday) | 8,599 | 16 | Lua 4,520, Python 4,063, Shell 16 |
| Game: [`Showcase`](Projects/Showcase) | 98 | 2 | Python 88, Lua 10 |
| Game: [`ScrapSouls`](Projects/ScrapSouls) | 60 | 3 | Lua 45, GLSL 15 |
| **Games in all** | **23,412** | **80** | |
| **Everything** | **99,139** | **615** | |

Non-empty lines of the files tracked by git, without third-party code (`Dependencies/`) and generated files (scenes, models). Counted by [`Tools/count_lines.py`](Tools/count_lines.py) on every push to main.

<!-- LINES-OF-CODE:END -->

---

## Building the Engine

You choose only the system and the build type: **Release** (fast, use it for playing and testing) or **Debug** (slow, for debugging). Every block below is meant to be copied as it is.

**Requirements:** CMake 3.21+, Ninja and a C++17 compiler. Third-party libraries are in `Dependencies/`.

```bash
git clone https://github.com/LightWeightBrah/Sunta-3D-Game-Engine.git
cd Sunta-3D-Game-Engine
```

### Windows
Install Visual Studio 2022 with the "Desktop development with C++" workload. Then open **Developer PowerShell for VS 2022** (or "x64 Native Tools Command Prompt for VS 2022"), go to the repository folder and run:

Release:
```bat
cmake --preset x64-Release
cmake --build --preset x64-Release
bin\Release-Windows-AMD64\SuntaEditor.exe
```
Debug:
```bat
cmake --preset x64-Debug
cmake --build --preset x64-Debug
bin\Debug-Windows-AMD64\SuntaEditor.exe
```
In Visual Studio itself: `File > Open > Folder`, choose the repository folder, select the `x64-Debug` or `x64-Release` preset in the toolbar, select `SuntaEditor.exe` as the startup item and press F5.

### Linux
Install the packages (the example is for Ubuntu / Debian, use the equivalents on other distributions):
```bash
sudo apt install build-essential cmake ninja-build pkg-config \
    libgl1-mesa-dev libx11-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev \
    libgtk-3-dev libwayland-dev libxkbcommon-dev wayland-protocols
```
`libgtk-3-dev` is needed for the native file and folder dialogs.

Release:
```bash
cmake --preset linux-release
cmake --build --preset linux-release
./bin/Release-Linux-*/SuntaEditor
```
Debug:
```bash
cmake --preset linux-debug
cmake --build --preset linux-debug
./bin/Debug-Linux-*/SuntaEditor
```

### macOS
Install the compiler tools and the build tools once:
```bash
xcode-select --install
brew install cmake ninja
```
Release:
```bash
cmake --preset macos-release
cmake --build --preset macos-release
./bin/Release-Darwin-*/SuntaEditor
```
Debug:
```bash
cmake --preset macos-debug
cmake --build --preset macos-debug
./bin/Debug-Darwin-*/SuntaEditor
```

The results go to `bin/<Configuration>-<System>-<Processor>/` and contain `SuntaEditor` and `SuntaRuntime`.

> Linux and macOS are built by CI on every commit, but they have not been tested much at runtime yet.

---

## Projects and Game Builds

### Projects
A project is a folder with a `res` folder inside. A new project gets all these folders at once. Create one in the launcher or open an existing one (the sample project is `Projects/ScrapSouls`):
```text
ScrapSouls/
  res/
    game.config      game settings (edited in Project Settings)
    Scenes/          scenes (.scene)
    Scripts/         Lua scripts
    Materials/       materials
    Models/          3D models
    Textures/        textures and images
    Shaders/         the game's own shaders (loaded by file name)
    Sounds/          music, combat, movement, ambience and voice
    Skyboxes/ Terrain/ UI/ Videos/
    Fonts/           fonts
    App/             game icon (window_icon.png)
  Tools/             the project's own scripts (model generators, scene builders), not part of the game
  Build/             where the built game goes
```
`game.config` holds the name of the game, the start scene, the window size, fullscreen, vsync and the icon.

### Building a Game
Open `Project > Project Settings` and click **Save and Build Game**. The editor needs no CMake and no compiler, it assembles a folder that you can zip and send to players:
```text
Build/<GameName>_Release/
  <GameName>.exe    the game (a <GameName>.app on macOS, no extension on Linux)
  res/              engine and project resources
```
* **Development build:** a checkbox in Project Settings. The game opens a console window with its log and reloads Lua scripts when you save them. A game for players has no console, it writes its log to `<GameName>.log` next to it.
* **Game icon:** choose one PNG in Project Settings and the editor makes the icon for the system it runs on (an `.exe` icon on Windows, an `.icns` inside the `.app` on macOS, the PNG itself and a `.desktop` file on Linux). Build the game on the system you want to run it on.
* **From the command line:** the same build runs without a window, for scripts and CI:
  ```bash
  SuntaEditor --build-game Projects/ScrapSouls
  SuntaEditor --build-game Projects/ScrapSouls --development
  ```
* The game is a copy of the Release `SuntaRuntime` program, so the Release configuration has to be compiled. A Release editor already has it.

---

## Project Structure
```text
Sunta/                    the engine (static library) and engine resources (Sunta/res)
  src/Sunta/
    Core/                 application, layers, virtual file system, resource loading
    Scene/                scenes and cameras
    ECS/                  entities and components
    Renderer/             rendering and OpenGL wrappers
    Physics/              collisions, triggers, raycasts
    Animation/            skeletal animation
    Scripting/            Lua scripting
    Serialization/        saving and loading scenes (JSON)
    Events/               event bus
    Utilities/            helpers
    Editor/               editor code (separate library, SuntaEditorModule)
    Runtime/              layer that runs a game
    Platform/             Windows, Linux, Mac, GLFW, OpenGL
Apps/
  Editor/                 SuntaEditor, the editor program
  Runtime/                SuntaRuntime, the game template
Projects/
  ScrapSouls/              the sample souls-like (what the launcher opens as the sample project)
  StrongestInHistoryVsToday/  the second sample: one boss fight in phases, built by its own Tools/ scripts
  Showcase/               small scenes recorded for this README (physics, animation)
Tools/
  Blender/                asset generators (characters, enemies, the arena kit) run in Blender
  Testing/                test builds of a game driven by an input script (see docs/testing.md)
  Docs/                   generators of docs/components.md and docs/scripting-reference.md
  count_lines.py          the table of Lines of Code above
cmake/                    CMake helpers (program icons)
Dependencies/             third-party libraries
docs/                     documentation (GitHub Pages)
  media/                  images and GIFs of this README
```
CMake targets: `Sunta` (engine core), `SuntaEditorModule` (editor code), `SuntaEditor` and `SuntaRuntime`.

---

## Learning Resources & Credits
The following resources were used to study and implement the core systems of Sunta Engine:

* [**TheCherno**](https://www.youtube.com/@TheCherno) - modern C++ practices and engine architecture.
* [**LearnOpenGL**](https://learnopengl.com/) - the graphics pipeline, lighting models and Assimp model loading.
* [**OGLDev**](https://www.youtube.com/@OGLDEV) - skeletal animation mathematics and advanced OpenGL techniques.
* [**Udemy (CMake Mastery)**](https://www.udemy.com/course/cmake-tests-and-tooling-for-cc-projects/) - CMake architecture, C++ tooling and CI workflows.
* [**Official CMake Guide**](https://cmake.org/cmake/help/latest/guide/tutorial/index.html) - CMake documentation and best practices.

**Physics and collision detection**
* [**Two-Bit Coding**](https://www.youtube.com/playlist?list=PLSlpr6o9vURwq3oxVZSimY8iC-cdd3kIs) - a playlist about physics and collisions.
* [**GamesWithGabe**](https://www.youtube.com/watch?v=Nm1Cgmbg5SQ) - Separating Axis Theorem explained.
* [**tutorials123**](https://www.youtube.com/watch?v=Euuw72Ymu0M) - Sutherland-Hodgman polygon clipping.
* [**DLBmaths**](https://www.youtube.com/watch?v=HC5YikQxwZA) - shortest distance between two skew lines in 3D space (closest points of two segments).

**Sounds and music of the sample game**
* Sound effects from [**Freesound**](https://freesound.org), all CC0 (authors listed in `Projects/ScrapSouls/res/Sounds/CREDITS.md`).
* Boss music: *Colossal Boss Battle* and *Heroic Demise* by [**Matthew Pablo**](http://www.matthewpablo.com), CC-BY 3.0, from [OpenGameArt](https://opengameart.org/users/matthew-pablo).
