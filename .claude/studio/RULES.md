# Studio rules (every Grave Crown team member reads this first)

The game is Grave Crown, the third sample game of the Sunta engine (a souls-like engine for an engineering thesis).
- The concept, i.e. the target: `AIContext/autonomy/THIRD_GAME_CONCEPT.md`.
- The current plan: the newest `AIContext/autonomy/PLAN_*.md`.
- The project's context: `SUNTA_CONTEXT.md`.

## Hard rules
- **Code, file names and engine text are in English.** Generic engine names: the engine serves many souls-likes, so game words live in scene data, not in code.
- **Licenses:** free, permissive licenses only (thesis). Allowed: CC0, MIT, Mixamo, Meshy output, Poly Haven, ambientCG, Freesound CC0.
- **No Chinese AI models:** no Z-Image, Hunyuan, Wan, Qwen and the like.
- **Test games muted and hidden, always:** `SUNTA_MUTE=1 SUNTA_BACKGROUND=1`. Never `play_game.py`.
- **Test copy:**
  - Build it with `SUNTA_BACKGROUND=1 python Tools/Testing/build_test_game.py GraveCrown <Name>`. Use fixed names and delete variants right away (disk space).
  - Run it from `out/test-games/<Name>/Build/<Name>_Development` with `env SUNTA_MUTE=1 SUNTA_BACKGROUND=1 SUNTA_FIXED_DT=0.0333 SUNTA_INPUT_SCRIPT=<script> SUNTA_TEST_OUT=<dir> timeout 200 ./<Name>.exe`.
  - Input-script commands are listed in `Sunta/src/Sunta/Gameplay/InputPlayback.cpp`: teleport, camera side / fixed, state on, place, calm, enemyattack, burst, every, shot, quit.
  - Ready-made scripts: `AIContext/autonomy/tests/` (gc_*.txt). Contact sheets: `AIContext/autonomy/tests/sheet2.py`.
- **Characters:**
  - Generate with `blender --background --factory-startup --python Projects/GraveCrown/Tools/characters_generator.py -- --out Projects/GraveCrown/res/Models/Characters --only <name>`, then run `Projects/GraveCrown/Tools/build_scene.py`.
  - Clip-finishing tools: `Tools/Blender/clip_finish.py`, `hand_pinning.py`, `root_motion.py`, `moveset_lab.py`.
- **Engine build:** use PowerShell with vcvars64 and `cmake --build out/build/x64-Release`.
- **Hands must hold weapons:** check hand close-ups after every animation change.

## How we work (like a studio)
- **The lead (main session)** splits up tasks, merges results, commits and pushes, and talks to the user in Polish. Team members do not commit or push and do not talk to the user.
- **Makers** (animator, cinematics, 3D artist, level designer):
  - change only the files of their task. Two makers never work on the same files at once;
  - return a list of changed files, what they checked, and evidence (screenshot or contact-sheet paths).
- **Reviewers** (animation, cutscenes, whole game):
  - do not edit the project. They may only write their own test scripts and screenshots in their scratch folder;
  - judge like a demanding AAA director: concretely, frame by frame, with severity (blocker / important / polish) and a proposed fix;
  - never praise for the sake of it: "fine" only when it really is fine.
- **Quality bar:** a work counts as done only after a review by a reviewer other than its maker.

## Saving tokens without lowering the bar (from 2026-12-14, the user: "only if quality stays the same")
- **Models:** stay on the strongest model for makers and reviewers; don't trade review quality for price.
- **Polish does not block an OK.**
  - A reviewer gives OK when no blocker or important item is left.
  - Polish items go to `AIContext/autonomy/POLISH_BACKLOG.md` and are fixed in batches.
  - Blockers and important items are never deferred.
- **Re-reviews are targeted.**
  - A re-review checks only the items fixed in that round, plus a short regression pass of what they touch.
  - It does not redo the whole audit.
- **Images are the biggest cost.**
  - Contact sheets are about 12–16 frames, downscaled.
  - Full-size crops go only where a contact or overlap is judged (hands, feet, blade against the body).
  - Read numbers (combat_log, measurements) first, and look at images to confirm.
- **No double verification.**
  - The maker checks that the fix works: one run and one sheet.
  - The reviewer does the thorough frame-by-frame judgement.
- **Reports are short.** List what changed (files, numbers) and the evidence paths. Do not restate the brief.
- **The lead does small, well-understood fixes itself** (a number in `build_scene.py`, a collider, a one-function engine change) and sends them straight to a reviewer. Spawning a maker for a 5-line change costs more than the change.

## Skipping cutscenes in test scripts (from 2026-12-13)
A cutscene is skipped only by HOLDING E for 0.6 s (taps and mashing no longer skip). In input scripts use `hold E 1.0` (e.g. `1.0 hold E 1.0` skips the Awakening); old scripts with `tap E` will sit through the cutscenes.

## Testing a boss's phase two (from 2026-12-13)
The bot's `calm` keeps an enemy at max health ≥2000 and refills it, so a boss never reaches (or drops out of) phase two. To test phase two, in your test copy's scene set the boss's `phase_two_health_fraction` to 0.99 (and e.g. `guard_chance` 0), don't `calm` it, and land one blow with `fight`.
