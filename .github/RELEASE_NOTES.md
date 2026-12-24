<div align="center">
  <img src="https://raw.githubusercontent.com/LightWeightBrah/Sunta-3D-Game-Engine/main/Sunta/res/App/engine_logo.png" width="300" alt="Sunta Engine" />
  <h2>Sunta 1.0</h2>
  <p><i>A 3D game engine for souls-like games, written in C++17 and OpenGL, with its own editor, Lua scripting and one-click game builds - and three sample games made with it.</i></p>
  <img src="https://raw.githubusercontent.com/LightWeightBrah/Sunta-3D-Game-Engine/main/docs/media/gc-titan-climb.webp" width="720" alt="Grave Crown: the king climbs the moving earth titan" />
</div>

## 📦 Downloads

**December 24 update** — Extract the new archive into a fresh folder. All three games include new scenery and customizable controls. In **Esc > Controls**, press **Enter** to edit bindings. Press **R** and confirm to restore the game's defaults. The armored player in Strongest in History Vs Today now has a fourth ability indicator for Tide.

In the editor, **Tag** and **Transform** stay above **Add Component** and the component filter. Use **Project > Input Bindings** to set defaults or **Entity > Enemy Prototypes** to add a Hollow Guard or Court Guard.

Fullscreen games now open directly on the monitor. If you had audio without a window, download the updated archive and extract it into a fresh folder. Linux builds now target Ubuntu 24.04 (x86-64) and support both Wayland and X11. The editor now requests maximization before its first frame on Wayland to prevent a startup crash on small desktops such as 960x540.

Unpack the whole folder and start the executable inside. Press **Esc**, choose **Controls** and use **A/D**, the arrow keys or the mouse wheel to browse your game's controls. Every file below is built for **Windows**, **Linux** and **macOS**.

| | Windows | Linux | macOS |
|---|---|---|---|
| **Sunta Engine** - the editor and the runtime, with a sample project | `Sunta-Engine-Windows.zip` | `Sunta-Engine-Linux.tar.gz` | `Sunta-Engine-macOS.tar.gz` |
| **Grave Crown** - a semi-open dark fantasy souls-like | `GraveCrown-Windows.zip` | `GraveCrown-Linux.tar.gz` | `GraveCrown-macOS.tar.gz` |
| **Scrap Souls** - a classic souls-like with one boss | `ScrapSouls-Windows.zip` | `ScrapSouls-Linux.tar.gz` | `ScrapSouls-macOS.tar.gz` |
| **Strongest in History Vs Today** - a cinematic parody boss fight | `StrongestInHistoryVsToday-Windows.zip` | `StrongestInHistoryVsToday-Linux.tar.gz` | `StrongestInHistoryVsToday-macOS.tar.gz` |

---

## ⚔️ Grave Crown

<div align="center">
  <img src="https://raw.githubusercontent.com/LightWeightBrah/Sunta-3D-Game-Engine/main/docs/media/gc-crypt.webp" width="356" alt="The king's crypt" />
  <img src="https://raw.githubusercontent.com/LightWeightBrah/Sunta-3D-Game-Engine/main/docs/media/gc-plains-horse.webp" width="356" alt="Riding over the ash plains" />
  <img src="https://raw.githubusercontent.com/LightWeightBrah/Sunta-3D-Game-Engine/main/docs/media/gc-stealth.webp" width="356" alt="Sneaking up on a cultist" />
  <img src="https://raw.githubusercontent.com/LightWeightBrah/Sunta-3D-Game-Engine/main/docs/media/gc-god-duel.webp" width="356" alt="The duel with the God of Chains" />
</div>

A betrayed and executed king wakes in his gothic crypt and sets out for revenge on the gods who chain the world. Posture and deflects, stealth with enemies that notice you over time, a horse on the ash plains, the drowned monastery and its abbot, the Chain Warden behind the fog - and a climb up a moving earth titan to the God of Chains in the shrine on its back.

## 🔥 Scrap Souls

<div align="center">
  <img src="https://raw.githubusercontent.com/LightWeightBrah/Sunta-3D-Game-Engine/main/docs/media/scrapsouls-boss.webp" width="720" alt="Scrap Souls: the Warden of the Ashen Gate" />
</div>

The classic formula on the engine's plain defaults: bonfires, souls lost on death, stamina, a fog gate and the two-phase boss *Warden of the Ashen Gate*.

## 👊 Strongest in History Vs Today

<div align="center">
  <img src="https://raw.githubusercontent.com/LightWeightBrah/Sunta-3D-Game-Engine/main/docs/media/sih-fight.webp" width="356" alt="A fist fight with the boss" />
  <img src="https://raw.githubusercontent.com/LightWeightBrah/Sunta-3D-Game-Engine/main/docs/media/sih-armor.webp" width="356" alt="The boss's armor snapping onto him" />
</div>

One boss in four phases, staged like a film: cutscenes timed to the soundtrack, "domains" that change the whole arena, a boss who puts his armor on mid-fight and a summon that adapts to your attacks.

> **The film and the song are not included** (they are somebody else's work). Run **`Get film and music.bat`** (Windows) or **`sh get_film_and_music.sh`** (Linux, macOS) in the game's folder once: it downloads and cuts them for the game. It needs [Python 3.10+](https://www.python.org/downloads/) and takes 10-20 minutes the first time. Without them the game runs, only without its opening, music and voices.

---

## ✨ What's in the engine

- **Editor** - scene hierarchy, inspector, gizmos, asset browser with previews, play mode, project launcher, one-click builds for Windows, Linux and macOS (Release or Development).
- **Rendering** - Phong lighting with directional, point and spot lights, shadows, HDR and bloom, a pixel-art look, water, foliage, particles, crystal materials.
- **Animation** - skeletal animation with blending, morph targets (faces), swinging bones for capes and hair.
- **Physics** - rigid bodies, box colliders (separating axis test), raycasts, moving surfaces you can stand and climb on.
- **Souls-like gameplay as components** - combat actions with hit windows, stamina, poise, block and parry, lock-on, enemy AI extendable in Lua, bosses with phases, fog gates, bonfires, souls, leveling, cutscenes.
- **Rules of other souls-likes, each an option per game** - posture and deflects, rage, summons, stealth, climbing, a wrist chain, mounts, weapon forms, readiness for a boss.
- **Your own content** - Lua scripts, your own shaders next to the engine's, every new project with a ready folder layout (models, scripts, shaders, sounds, textures, UI, videos...).

## 💻 Requirements

- A graphics card with **OpenGL 3.3** (Windows, Linux) or **OpenGL 4.1** (macOS).
- **macOS:** the apps are not signed - the first time, right-click the app and choose *Open*, or run `xattr -dr com.apple.quarantine <folder>`.
- **Linux:** start the game's executable from its folder (`./"Grave Crown"`).

**Documentation:** [README](https://github.com/LightWeightBrah/Sunta-3D-Game-Engine#readme) · [Getting started](https://github.com/LightWeightBrah/Sunta-3D-Game-Engine/blob/main/docs/getting-started.md) · [Tutorial: a small souls-like](https://github.com/LightWeightBrah/Sunta-3D-Game-Engine/blob/main/docs/tutorial-soulslike.md)

**Full list of changes:** [v0.2.0-alpha...v1.0.0](https://github.com/LightWeightBrah/Sunta-3D-Game-Engine/compare/v0.2.0-alpha...v1.0.0)
