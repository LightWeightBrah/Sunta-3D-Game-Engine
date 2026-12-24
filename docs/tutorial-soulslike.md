---
title: "Tutorial: a small souls-like"
---

# Tutorial: a small souls-like, step by step

By the end you have a game you can send to someone: a courtyard with an enemy, a bonfire, a fog gate and a boss
behind it, a player who rolls, blocks, drinks from a flask and collects souls. No C++ - the engine's components do the
work; one short Lua script at the end gives the boss a trick of its own.

The recordings show the pointer, clicks and typing for each step.
Every component named here is described in [Components](components.md); the editor itself in
[Getting started](getting-started.md).

## 1. A project

![The launcher: New Project](media/editor/launcher.webp)

1. Start `SuntaEditor`. In the launcher choose **New Project...**, give it a name (e.g. `MyFirstSouls`), **Create**.
2. The editor opens the new project with a first scene: a floor, a cube, a sun and a camera. It is already saved as
   `Scenes/Main.scene` and is the game's start scene (**Project > Project Settings...** shows it).
3. The editor starts *flying*: W A S D and the mouse move its camera. Press **Tab** to free the pointer for the panels.

## 2. Ground, sky and light

![Floor, sky and sun](media/editor/ground.webp)

1. Select the **Floor** in the Hierarchy. In the Inspector set its Transform *scale* to `40, 1, 40`: a courtyard to
   fight in. It has a **Box Collider**, so the player will stand on it. (A cube made later from the toolbar has none:
   **Add Component > Box Collider**.)
2. A sky: on the Floor, **Add Component > Environment** (type a part of the name, Enter). Its *skyboxFolder* is a
   folder of six pictures in the project, e.g. `@game/Skyboxes/BurningDusk`; the Environment also gives fog and the
   light of the sky.
3. Select the **Sun** (a Directional Light) and turn it to light the scene at an angle: *rotation* `-45, 35, 0`.
4. **Play** shows the scene through the Camera, **Stop** returns. **Ctrl+S** saves the scene.

## 3. The player

![The player: create, place, flask and souls, then play](media/editor/player.webp)

1. **Entity > Create Souls Player**: a knight with a sword and a shield and what a souls-like player needs -
   Character Controller, Character Actions, Character Animation, Health, Stamina, Poise, Lock On, Player HUD, Respawn.
2. Put it at `0, 0, 10`.
3. The scene's **Camera** got a **Follow Camera**: it follows the player by itself.
4. Select the player again and add **Healing Flask** (R drinks from it) and **Currency** (the souls it carries; lost
   where it dies, picked up again on the way back): **Add Component** below **Tag** and **Transform**.

Press **Play**, then **Tab** to give the mouse and keys to the game: walk (W A S D), run (hold Shift), roll (tap
Shift), attack (left mouse, again during a blow for the next of the combo; Ctrl + left mouse for a heavy one), block
(right mouse), jump (Space), drink (R). The bars in the top left corner are the Player HUD. Tab again gives the mouse
back to the editor; Stop ends the game.

> Tune the feel in the Inspector while you test: walk and run speed (Character Controller), roll distance and the
> windows of every attack (Character Actions), stamina costs (Stamina). Each field explains itself in
> [Components](components.md).

## 4. An enemy

![An enemy: create, place, fight](media/editor/enemy.webp)

1. **Entity > Create Rusted Knight (enemy)**, put it at `0, 0, 5`, in front of the player.
2. It is a **Melee Enemy**: it waits, chases the player it sees, attacks, circles, dodges, gives up when the player
   runs far away. Its numbers (attack distance, combo length, dodge chance) are in the Inspector.
3. **Add Component > Currency Reward**: how many souls it gives.

Play: lock on with **Q** (the camera keeps both in view), fight it. When the player dies: "YOU DIED", the souls stay on
the ground where he fell, the player comes back at the start.

### Try a different opponent

![Hollow Guard and Court Guard attacking the player in a test build](media/editor/guards.png)

Use **Entity > Enemy Prototypes** to add a **Hollow Guard** (80 health, 4.8 m/s) or a
**Court Guard** (180 health, 3.6 m/s). Each faces the editor camera when placed. Both come
with a sword, a melee AI, a health bar and a lock-on target. Place one on clear ground in
front of the player and press **Play**. Filter the Inspector by `Health` to adjust its health
or `Character Controller` to change its run speed.

The editor copies the selected model and textures to `res/Models/Enemies` in your project.
Adding another guard reuses that copy. Unused samples stay out of the game build.
The two models come from Grave Crown and use the engine's standard sword.

## 5. A bonfire

![A bonfire: create, rest](media/editor/bonfire.webp)

1. **Entity > Create Bonfire**, put it near the start, e.g. `3, 0, 9`.
2. Play: standing next to it, **E** rests - health, stamina and the flask are refilled, the enemies come back, and
   this is where the player wakes up after dying.

## 6. A fog gate

![The fog gate: model, collider, Fog Gate component](media/editor/fog_gate.webp)

1. The toolbar's **Create Model** (the ninth icon, after the lights) makes an entity with a Model. Name it `Fog Gate` (the Tag's name
   field) and pick the engine's `fog_gate` model in *modelName*. Put it at `0, 0, -4`.
2. **Add Component > Box Collider**: *halfExtents* `2, 2.5, 0.3`, *localOffset* `0, 2.5, 0` - it fills the doorway
   and blocks the way.
3. **Add Component > Fog Gate**: *arenaCenter* `0, 0, -12`, *arenaHalfExtents* `8, 5, 8` - the fight happens in that
   box. *isCrossedWithKey* is on: **E** walks through the fog, and it closes behind the player.
4. Optional: walls around the arena (cubes with a Box Collider), leaving the doorway open; a **Cutscene** entity with
   a few child points the camera flies through, named in the Fog Gate's *cutscene*: it plays the first time the
   player enters.

## 7. The boss

![The boss: a bigger Rusted Knight with Boss and a health bar](media/editor/boss.webp)

1. **Entity > Create Rusted Knight (enemy)** again. Name it `Rusted Champion`, put it in the arena at `0, 0, -14`, and
   make it bigger: *scale* `1.4, 1.4, 1.4`.
2. **Add Component > Boss**: it waits until the fog closes behind the player, and below half its health
   (*phaseTwoHealthFraction* `0.5`) it hits harder and attacks faster. A roar (*phaseTwoAnimation*), a glow
   (*phaseTwoGlow*, e.g. `2`) and growing (*phaseTwoGrowth*, e.g. `1.15`) can show the second phase starting.
3. Its **Enemy Health Bar**: turn on *isBoss* and give it a *displayName* - its name and bar appear at the bottom of
   the screen.

Play: run to the fog, **E**, and the fight begins.

![The boss fight: through the fog, the bar, the fight](media/editor/boss_fight.webp)

## 8. A boss that thinks: a Lua script

![A Lua script: create it, put it on the boss](media/editor/script.webp)

1. In the **File Browser** open `[GAME]` and `Scripts`, right click > **Create New Lua Script**, name it `boss`.
2. Select the boss, **Add Component > Script**, and drag `boss.lua` from the File Browser onto **+ Add Empty Slot**.
3. Open `Scripts/boss.lua` in any text editor and write:

```lua
-- Below a third of its health the boss throws fire at a player who keeps away
local FireEverySeconds = 4
local fireIn = FireEverySeconds

function OnUpdate(deltaTime)
    if this.health.fraction > 0.33 then return end
    fireIn = fireIn - deltaTime
    if fireIn > 0 or this.enemy.distanceToTarget < 5 then return end

    fireIn = FireEverySeconds
    this.world:notify("THE KNIGHT BURNS")
    this.world:launch("Cultist Fireball", this, this.transform.position + vec3(0, 1.5, 0), this.transform.forward)
end

function OnDamaged(amount, kind, attacker)
    if kind == "weapon" then this.world:shakeCamera(0.2) end
end
```

`"Cultist Fireball"` is the name of an entity with a **Projectile** component - copy one from the sample project
`Scrap Souls` or make your own (Add Component > Projectile: speed, damage, homing, hit effect). Everything a script can
use is in the [Scripting reference](scripting-reference.md); how scripts are written in [Scripting](scripting.md).

## 9. Sounds and effects

- **Character Sounds** on the player and the enemies: a swing, a hit, steps; and voices (pain, effort, death, a
  shout when an enemy sees the player). A field can be a folder: one of its sounds at random each time.
- **Particle Emitter** and **Effect Shape** entities are effects played by name: put their name in a Hitbox's
  *Hit Effect* or a Projectile's *Hit Effect*, or play them from a script (`this.world:effect("Heavy Impact", ...)`).
- **Weapon Trail** on a sword draws its trail while it strikes.

## 10. Build the game

![Project Settings: Save and Build Game](media/editor/build.webp)

**Project > Project Settings... > Save and Build Game.** The folder `Build/<Name>_Release` is the whole game: zip it
and send it. Players get a loading screen, the game, and **Escape** for the pause menu.

---

Next: open `Projects/ScrapSouls` and `Projects/StrongestInHistoryVsToday` - every system above, used at full size.
