---
title: Getting started
---

# Getting started

## Building the engine

On Windows: Visual Studio 2022 with "Desktop development with C++", then in **Developer PowerShell for VS 2022**:

```bat
git clone https://github.com/LightWeightBrah/Sunta-3D-Game-Engine.git
cd Sunta-3D-Game-Engine
cmake --preset x64-Release
cmake --build --preset x64-Release
bin\Release-Windows-AMD64\SuntaEditor.exe
```

Linux and macOS have their own presets (`linux-release`, `macos-release`), see the README's
[Building the Engine](https://github.com/LightWeightBrah/Sunta-3D-Game-Engine#building-the-engine).

## The project launcher

`SuntaEditor` starts with the launcher: the recent projects, **New Project...** (a folder with `res/` inside: Scenes,
Scripts, Models, ...), **Open Project...** or the sample project. `SuntaEditor <project folder>` opens a project at
once.

![The launcher: New Project](media/editor/launcher.webp)

A new project opens with a first scene ready to play - a floor, a cube, a sun and a camera - already saved as
`Scenes/Main.scene` and set as the game's start scene. While the engine, a project or a game loads, the window shows a
loading screen with the progress.

## The editor

![A tour of the editor](media/editor/tour.webp)

- **The scene view** (middle): the editor starts *flying* - **W A S D** and the mouse move its camera, **Space** /
  **Shift** up and down. **Tab** frees the pointer for the panels; Tab again flies.
- **Hierarchy** (left): the entities of the scene; click one to select it. Drag one onto another to make it its child
  (a sword on the hand bone of a character: see [Parent](components.md#parent)). **Delete** removes the selected one.
- **Inspector** (right): the components of the selected entity. Drag a number left or right to change it, or double
  click it and type. Use **Add Component** below **Transform**, type part of a name and press Enter.
- **File Browser** (bottom): the engine's and the game's files (`[ENGINE]`, `[GAME]`); right click for a new folder,
  scene, material or Lua script; drag a model into the scene, a script onto an entity's Script component.
- **Console** (a tab next to the File Browser): the log of the engine and of the scripts' `print()`, by level,
  with a filter.
- **The toolbar**: shapes (cube, pyramid, cone, sphere, capsule), lights (directional, point, spot), *Create Model*,
  and ready characters (Souls Player, Bonfire, Rusted Knight); **Play** / **Stop** in the middle.
- **Entity** menu: *Create Camera From View*, *Align Selected With View*, *Create Souls Player*, *Create Bonfire*,
  *Create Rusted Knight (enemy)* and *Enemy Prototypes*.
- **Project** menu: *Project Settings...* (the game's name, start scene, window, icon, **Save and Build Game**),
  *Input Bindings...*, *Collision Layers & Matrix...*, *Build Game*, *Switch Project...* (back to the launcher).
- **View** menu: camera speed, gizmos of colliders and weapon hitboxes, lock-on sight rays.
- **Ctrl+S** saves the scene.

While playing, **Tab** switches between the editor (pointer, panels) and the game (its camera and controls);
**Escape** opens the game's pause menu (its *Quit* stops Play mode).

Select an entity and use **Add Component** below **Tag** and **Transform**. The search field filters
the remaining components while Tag and Transform stay visible. Clear it to see them all again.

## Configure controls

![Choosing a default button in the editor](media/controls.webp)

In **Project > Input Bindings**, choose the actions for your game and their default keys or mouse buttons.
The logical key is the input your scripts read. For example, keep W as the logical key and assign P
to move forward with P. Save the layout before building. It ships in `res/InputBindings.json`.

Players open **Esc > Controls** and press **Enter** to edit bindings if a guide appears.
Select a row, press Enter and press the new button. Choosing an occupied button swaps the two actions.
Changes persist per game. Press **R** and confirm with **Enter** to restore the project's defaults.
Escape cancels capture or confirmation.

![The player bindings and reset button in Grave Crown](media/editor/player-controls.png)

## Default player controls

![The player's moves: walk, run, roll, combo, heavy attack, block, jump, flask](media/editor/player.webp)

| Key | What it does |
|---|---|
| W A S D | walk (relative to the camera) |
| Shift | hold: run; tap: roll (backstep standing still) |
| Left mouse | light attack (pressed again during the attack: the next blow of the combo) |
| Ctrl + left mouse | heavy attack |
| Right mouse | block |
| F | parry |
| Space | jump (left mouse in the air: a jump attack; Ctrl + left mouse: a plunge into the ground) |
| Q | lock on to the nearest enemy in sight (again: let go) |
| R | drink from the healing flask |
| E | rest at a bonfire, go through a fog gate, skip a cutscene |
| A spell's key | cast it (each Spell Caster of the player has its own key, e.g. 1, 2, 3) |
| Escape | pause menu (Resume / Quit) |

## Building a game

![Project Settings: Save and Build Game](media/editor/build.webp)

**Project > Project Settings > Save and Build Game** puts a folder in the project's `Build/`: the game program and its
`res/`. Zip it and send it. A *Development build* (a checkbox there) shows a console with the log, reloads Lua
scripts when they are saved and lets **F1** make the player immortal while testing.

From a command line (no window): `SuntaEditor --build-game <project folder> [--development]`.

Next: [the tutorial](tutorial-soulslike.md) - a small souls-like, step by step.
