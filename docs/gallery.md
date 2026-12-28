---
title: Gallery
---

# Gallery

More pictures of the editor and the three sample games. The [README](https://github.com/LightWeightBrah/Sunta-3D-Game-Engine#readme) shows only the highlights.

## Editor

<div align="center">
  <img src="media/editor.webp" width="800" alt="The Sunta editor: hierarchy, inspector, gizmos and docking windows" />
  <p><i>Select an entity and type part of a component name to filter the Inspector. Tag and Transform stay above Add Component and the search field as you scroll.</i></p>
</div>

## Enemy Prototypes

<div align="center">
  <img src="media/editor/guards.png" width="720" alt="The Hollow Guard and Court Guard attacking in the tutorial courtyard" />
  <p><i>Choose Entity &gt; Enemy Prototypes to try a fast Hollow Guard or a tougher Court Guard. Each comes with a sword, animations and combat behavior.</i></p>
</div>

## Project and Player Controls

<div align="center">
  <img src="media/controls.webp" width="800" alt="Opening Project > Input Bindings in the editor" />
  <p><i>Set the defaults in Project &gt; Input Bindings. Players can change them under Esc &gt; Controls or press R in the bindings list and confirm to restore the project's layout.</i></p>
</div>

## Play Mode and Lua Scripting

<div align="center">
  <img src="media/play-mode.webp" width="800" alt="Playing Scrap Souls and returning to the editor" />
  <p><i>Press play to run the scene in the editor. Gameplay is written in Lua, and a script reloads as soon as you save it, so you can change the game while it runs.</i></p>
</div>

## Lighting and Materials

<div align="center">
  <img src="media/lighting.webp" width="800" alt="Filtering Moonlight's components to inspect the directional light" />
  <p><i>Phong lighting with directional, point and spot lights. Specular maps decide how shiny each pixel of a surface is, so metal and matte parts can share one material.</i></p>
</div>

## Physics

<div align="center">
  <img src="media/physics.webp" width="800" alt="A pyramid of crates knocked over by falling boxes and a thrown block" />
  <p><i>Rigid bodies with mass, friction, bounce and spin: oriented boxes collide (SAT) and come to rest stacked; collision layers, triggers that report enter, stay and exit, and raycasts. The scene is <code>Projects/Showcase</code> (made by its own script).</i></p>
</div>

## Skeletal Animation

<div align="center">
  <img src="media/skeletal-animation.webp" width="800" alt="Knights and a boss, each playing another animation of its model" />
  <p><i>Skinned glTF and FBX models with their clips: bones driven on the CPU, smooth cross-fades between clips, an upper-body layer (blocking while walking), held items on bones and procedural aim of the strikes. The scene is <code>Projects/Showcase</code>.</i></p>
</div>

## Game Camera

<div align="center">
  <img src="media/camera.webp" width="800" alt="Creating a game camera from the editor view" />
  <p><i>Place a camera in the scene or create one from the current editor view. The editor shows what it sees, and Play mode uses it.</i></p>
</div>

## Project Launcher and One-Click Build

<div align="center">
  <img src="media/project-launcher.png" width="800" alt="The project launcher with recent projects" />
  <p><i>The launcher lists your recent projects and the sample project. When the game is ready, one click packages it into a folder for players, no compiler needed.</i></p>
</div>

## Sample Game: Grave Crown

<div align="center">
  <img src="media/gc-passage.png" width="356" alt="A glowing gate between stone pillars on the plains" />
  <img src="media/gc-organ.png" width="356" alt="The pipe organ in the sunken monastery" />
  <br />
  <img src="media/gc-crypt.webp" width="720" alt="The king fights hollow knights in a candle-lit crypt, in the game's pixel-art look" />
  <p><i>The third sample game and the biggest one: a dark gothic souls-like in the spirit of Sekiro with a bit of Elden
  Ring, in a pixel-art look made by the engine's post-processing (a low-resolution picture, a palette with color ramps,
  ink from the depth). It wakes in a crypt with an opening cutscene, then opens onto plains, a sunken monastery and a
  valley with a walking giant.</i></p>
  <img src="media/gc-plains-horse.webp" width="356" alt="Riding a horse across the plains and cutting from the saddle" />
  <img src="media/gc-stealth.webp" width="356" alt="Sneaking up on a knight at a vigil and the deathblow prompt" />
  <p><i>A horse to ride and fight from (a skeleton rider charges on his own), and stealth: enemies notice the king over
  time ("?" then "!"), crouching keeps him quiet and a silent deathblow from behind ends a foe at once.</i></p>
  <img src="media/gc-titan-climb.webp" width="720" alt="Climbing the back of a walking titan, a shrine on its spine" />
  <p><i>The final set piece: an earth titan walks the burning valley with a shrine on its back. Break the seal on its
  ankle and it kneels; climb its belt chain, its plates and its ribs while it tries to shake the king off, throw the
  wrist chain to zip up to a hold, then duel the God of Chains in the shrine on its spine. Climbing on moving bones,
  carrying on moving surfaces and the zip are general engine components.</i></p>
  <img src="media/gc-god-duel.webp" width="356" alt="The duel with the God of Chains in the shrine" />
  <img src="media/gc-monastery.webp" width="356" alt="The Drowned Abbot fought in the flooded hall of the sunken monastery" />
  <p><i>Bosses with intros, two phases and defeat scenes; a raven to scout a boss before the fight and a readiness
  page that rewards preparation; weapon forms (a chain blade, a great sword) with skills; a world that reacts: crows fly
  up, grass is cut by a low swing, blood, footprints and hoofprints stay on the ground, water splashes, banners and capes
  move in one shared wind.</i></p>
</div>

## Sample Game: Scrap Souls

<div align="center">
  <img src="media/scrapsouls-smithy.png" width="720" alt="The anvil and furnace in the castle smithy" />
  <br />
  <img src="media/scrapsouls-boss.webp" width="720" alt="A boss fight in a castle in the style of the first Dark Souls" />
  <p><i>The first sample game, in the style of the first Dark Souls: slow, heavy combat, a castle of corridors and a boss
  behind a fog gate. It uses the engine's plain defaults: none of Grave Crown's newer rules (stealth, a camera that
  looks past bodies, a hold to skip cutscenes) are turned on in its scene, so it plays as it always did.</i></p>
</div>

## Sample Game: Strongest in History Vs Today

<div align="center">
  <img src="media/sih-tram.png" width="720" alt="An abandoned tram in the ruined city" />
  <br />
  <img src="media/sih-fight.webp" width="720" alt="A fist fight with a boss: arcs of light on every swing, rings on every hit" />
  <p><i>A parody boss fight made only from the engine's general components, data of the scene and Lua: a fist fight with
  combos, blocks, parries and rolls, effects on every swing and hit, and a boss in four phases.</i></p>
  <img src="media/sih-domain-sign.jpg" width="356" alt="The boss making the sign of his domain" />
  <img src="media/sih-domain.jpg" width="356" alt="Domain Expansion: the temple rises out of the arena" />
  <p><i>The boss's domain opens with a staged sequence of cutscenes timed to the soundtrack: the sky turns, a temple rises
  out of the ground and thousands of stars fly out of its dome.</i></p>
  <img src="media/sih-diddy-domain.webp" width="720" alt="The player's domain: a whirl of baby oil, oil over the arena and two waves crashing on the boss" />
  <p><i>The player's own domain, staged like the film: a close-up of the hand sign, a whirl of liquid made of
  effect shapes, the floor of the arena covered with oil and two waves running in from both sides of the boss.</i></p>
  <img src="media/sih-armor.webp" width="720" alt="The boss's transformation: his armor falls out of a rift and snaps onto him" />
  <p><i>At zero health of his last stand the boss doesn't fall: a rift drops his armor and his sword, the pieces fly
  onto him in two beats and the engine puts his armored model on in their place (a model swapped at runtime, the
  same skeleton and clip names), then he fights with a great sword in two more phases.</i></p>
  <img src="media/sih-smile.jpg" width="356" alt="A close-up of the boss's face as he smiles" />
  <img src="media/sih-summon.jpg" width="356" alt="The summon grows a blade of light, its wheel over its head" />
  <p><i>Faces act in the close shots: the boss's smile is a morph target of his head (the engine's model expression),
  made by the character generator from the corners of his mouth. His summon adapts to what hurts it - the wheel over
  its head turns an eighth each time - rushes through a player who keeps away and grows a blade of light at half health.</i></p>
  <img src="media/sih-crystal-vessel.webp" width="720" alt="The player's answer: a bottle of baby oil, the sign, crystal armor and a crystal sword" />
  <p><i>The player's answer to the armor, shot by shot from a written scenario: a bottle of baby oil gathers beside his
  open hand, bursts as he makes the sign, the oil crystallizes into armor on him and a sword of frozen oil comes out of
  a burst - rendered with the engine's see-through crystal material: what is behind it shows through, bent by its
  surface (the scene is copied after the solid parts and the crystal ones sample it).</i></p>
  <img src="media/sih-tide.png" width="720" alt="The armored player's four ability slots, including Tide" />
  <p><i>This HUD demonstration starts with crystal armor equipped to show Tide. Its fourth slot follows the player's key binding and shows the 14-second cooldown.</i></p>
  <img src="media/sih-armored.jpg" width="356" alt="The armored boss with his burning sword and the seal behind his back" />
  <img src="media/sih-jump-plunge.webp" width="356" alt="A jump and a plunge into the ground with a shockwave" />
  <p><i>A hexagonal seal burns behind the boss from the summoning on. The player can jump, kick from the air or plunge
  both fists into the ground with a shockwave (general Jump and Jump Attack actions of the engine).</i></p>
  <p><i>The game ships without the film and music. Opening the project in the editor offers to download them.
  On Windows you can also run <code>Projects/StrongestInHistoryVsToday/Tools/get_film_media.bat</code> with Python 3.10 or later.</i></p>
</div>
