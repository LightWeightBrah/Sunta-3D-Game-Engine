"""The documentation's clips of the editor, recorded by record_editor.py (each function is one clip, its name is the
picture's name in docs/media/editor/). Positions are pixels of the 1600 x 900 editor window."""

# Where things are in the editor's window (1600 x 900)
MENU = {"File": (25, 15), "Project": (81, 15), "Entity": (146, 15), "View": (204, 15)}
TOOLBAR = [(20 + 36 * i, 47) for i in range(12)]
PLAY = (782, 47)
STOP = (818, 47)


# The Inspector's Transform of the selected entity: the first field of each row
POSITION = (1320, 253)
ROTATION = (1320, 287)
SCALE = (1320, 321)


def hierarchy_row(index):
    """The Hierarchy's row of the entity number index (0 the first)"""
    return (60, 116 + 28 * index)


def play_and_stop(c, seconds, caption="Play: the game runs in the view; Stop: back to the editor"):
    c.caption(caption)
    c.click(*PLAY, pause=seconds)
    c.click(*STOP, pause=0.8)


ADD_COMPONENT_CUBE = (1438, 733)    # Add Component of a cube with a Box Collider (the start scene's Floor and Cube)


def ground(c):
    c.project_folders["Skyboxes/BurningDusk"] = "Projects/Showcase/res/Skyboxes/BurningDusk"
    c.look_at((9, 8, 17), (0, 0, 0))
    c.record()
    c.caption("A new project starts with a floor, a cube, a sun and a camera").wait(1.5)
    c.caption("Select the Floor: its Transform is in the Inspector")
    c.click(*hierarchy_row(1), pause=0.6)
    c.caption("Scale 40, 1, 40: a courtyard to fight in")
    c.vector(*SCALE, (40, 1, 40))
    c.wait(0.6)
    c.caption("Add Component > Environment: a sky, fog and the light of the sky")
    c.click(*ADD_COMPONENT_CUBE, pause=0.5)
    c.search("Environment")
    c.shot("env")
    c.caption("Its skyboxFolder: a folder of six pictures of the sky in the project")
    c.click(1390, 525, pause=0.3)  # (the Environment comes before the Box Collider)
    c.type("@game/Skyboxes/BurningDusk")
    c.key("Enter", pause=1.2)
    c.caption("The Sun is a Directional Light: turn it to light the scene at an angle")
    c.click(*hierarchy_row(0), pause=0.6)
    c.vector(*ROTATION, (-45, 35, 0))
    c.wait(0.8)
    play_and_stop(c, 2.0)
    c.caption("Ctrl+S saves the scene")
    c.save()
    c.expect("Floor", "transform.scale", [40, 1, 40])
    c.expect("Floor", "transform.rotation", [0, 0, 0])
    c.expect("Floor", "environment.skybox_folder", "@game/Skyboxes/BurningDusk")
    c.expect("Sun", "transform.rotation", [-45, 35, 0])


VIEW = ((10, 8, 22), (0, 0, 3))    # the editor's camera of the tutorial's clips: above and behind the courtyard


def play_game(c, steps):
    """Play, Tab (the game takes the keys), each step with its caption, Tab, Stop"""
    c.click(*PLAY, pause=1.0)
    c.key("Tab", pause=0.4)
    c.zoom()
    for caption, act in steps:
        c.caption(caption)
        act()
    c.zoom(None)
    c.key("Tab", pause=0.3)
    c.caption("Tab gives the mouse back to the editor, Stop ends the game")
    c.click(*STOP, pause=1.0)


def entity_menu(c, item):
    """Entity > item (Create Camera From View, Create Souls Player, Create Bonfire, Create Rusted Knight)"""
    rows = {"Create Camera From View": 50, "Create Souls Player": 110, "Create Bonfire": 138,
            "Create Rusted Knight": 166}
    c.click(*MENU["Entity"], pause=0.45)
    c.click(220, rows[item], pause=0.6)


def scroll_inspector_to_bottom(c):
    c.move(1440, 600)
    for k in range(120):     # one step a frame, to the bottom: a place that is always the same
        c.wheel(-1, pause=0.04)
    c.wait(0.3)


def add_component(c, name):
    """Add Component > name, on the selected entity (its Add Component button at the bottom of a long Inspector)"""
    scroll_inspector_to_bottom(c)
    c.click(1432, 877, pause=0.5)
    c.search(name)


def player(c):
    c.base = "ground"
    c.look_at(*VIEW)
    c.record()
    c.caption("Entity > Create Souls Player: a knight with everything a souls-like player needs")
    entity_menu(c, "Create Souls Player")
    c.shot("p_created")
    c.caption("Put him at 0, 0, 10")
    c.vector(*POSITION, (0, 0, 10))
    c.wait(0.5)
    c.caption("The scene's Camera got a Follow Camera: it will follow him")
    c.click(*hierarchy_row(3), pause=1.6)
    c.caption("On the player: Add Component > Healing Flask (R drinks) and Currency (souls)")
    c.click(*hierarchy_row(4), pause=0.5)
    add_component(c, "Healing Flask")
    c.shot("p_flask")
    add_component(c, "Currency")
    c.shot("p_currency")
    c.wait(0.8)
    c.save()
    play_game(c, [
        ("Play, then Tab: the keys and the mouse belong to the game", lambda: c.wait(1.0)),
        ("W A S D walk, Shift held runs", lambda: (c.hold("W", 1.2), c.wait(1.3), c.hold("A", 0.6), c.wait(0.4),
                                                   c.add("down Shift"), c.wait(0.3), c.wait(0.9),
                                                   c.add("up Shift"), c.wait(0.5))),
        ("Shift tapped: a roll", lambda: (c.hold("W", 0.9), c.wait(0.2), c.key("Shift", pause=1.3))),
        ("Left mouse: attacks, again during one: the next blow of the combo",
         lambda: [c.click(pause=0.45) for _ in range(3)] and c.wait(0.8)),
        ("Ctrl + left mouse: a heavy attack", lambda: (c.add("down Ctrl"), c.wait(0.05), c.click(pause=0.1),
                                                       c.add("up Ctrl"), c.wait(1.6))),
        ("Right mouse held: block", lambda: (c.hold("Mouse2", 1.2), c.wait(1.5))),
        ("Space: a jump", lambda: (c.key("Space", pause=1.4))),
        ("R: a drink from the healing flask", lambda: (c.key("R", pause=2.2))),
    ])
    c.expect("Player", "healing_flask")
    c.expect("Player", "currency")
    c.expect("Player", "transform.position", [0, 0, 10])


def enemy(c):
    c.base = "player"
    c.look_at(*VIEW)
    c.record()
    c.caption("Entity > Create Rusted Knight: an enemy that chases, attacks, circles and dodges")
    entity_menu(c, "Create Rusted Knight")
    c.caption("Put it at 0, 0, 5, in front of the player")
    c.vector(*POSITION, (0, 0, 5))
    c.wait(0.6)
    c.shot("e_created")
    c.caption("Add Component > Currency Reward: the souls it gives")
    add_component(c, "Currency Reward")
    c.wait(1.0)
    c.save()
    play_game(c, [
        ("Q locks on to it: the camera keeps both in view", lambda: (c.key("Q", pause=1.0))),
        ("Fight: attacks, rolls, blocks", lambda: (c.hold("W", 0.9), c.wait(1.0),
                                                   [c.click(pause=0.5) for _ in range(3)], c.wait(0.4),
                                                   c.key("Shift", pause=1.0), c.hold("Mouse2", 1.0), c.wait(1.2),
                                                   [c.click(pause=0.5) for _ in range(3)], c.wait(1.0),
                                                   c.hold("A", 1.0), c.wait(1.2),
                                                   [c.click(pause=0.5) for _ in range(2)], c.wait(1.5))),
    ])
    c.expect("Rusted Knight", "transform.position", [0, 0, 5])
    c.expect("Rusted Knight", "currency_reward")


def bonfire(c):
    c.base = "enemy"
    c.look_at(*VIEW)
    c.record()
    c.caption("Entity > Create Bonfire")
    entity_menu(c, "Create Bonfire")
    c.caption("Near the start: 3, 0, 9")
    c.vector(*POSITION, (3, 0, 9))
    c.wait(1.0)
    c.shot("b_created")
    c.save()
    play_game(c, [
        ("Walk to it", lambda: (c.hold("D", 0.7), c.wait(0.9))),
        ("E: rest - health, stamina and the flask come back, so do the enemies",
         lambda: (c.key("E", pause=3.0), c.shot("b_rest"))),
        ("This is where the player wakes up after dying", lambda: c.wait(1.0)),
    ])
    c.expect("Bonfire", "transform.position", [3, 0, 9])


NAME = (1390, 185)                  # the Tag's name field
MODEL_NAME = (1380, 423)            # the Model's modelName list of an entity made with Create Model


def fog_gate(c):
    c.base = "bonfire"
    c.look_at((12, 9, 8), (0, 0, -6))
    c.record()
    c.caption("The toolbar's Create Model, then select the new Model")
    c.click(*TOOLBAR[8], pause=0.8)
    c.click(*hierarchy_row(12), pause=0.6)
    c.caption("Name it Fog Gate")
    c.text(*NAME, "Fog Gate")
    c.caption("Its model: fog_gate (a semi-transparent wall of fog)")
    c.click(*MODEL_NAME, pause=0.6)
    c.click(1310, 570, pause=0.8)
    c.caption("In the doorway of the arena: 0, 0, -4")
    c.vector(*POSITION, (0, 0, -4))
    c.wait(0.6)
    c.caption("Add Component > Box Collider: it blocks the way")
    c.click(1438, 733, pause=0.5)
    c.search("Box Collider")
    c.move(1440, 600).wheel(-10)
    c.caption("The collider fills the doorway: half extents 2, 2.5, 0.3, offset 2.5 up")
    c.vector(1320, 737, (2, 2.5, 0.3))
    c.field(1390, 703, 2.5)
    c.caption("Add Component > Fog Gate")
    c.click(1432, 877, pause=0.5)
    c.search("Fog Gate")
    c.move(1440, 600).wheel(-15)
    c.caption("Arena Center 0, 0, -12 and Half Extents 8, 5, 8: the fight happens there")
    c.vector(1320, 329, (0, 0, -12))
    c.vector(1320, 363, (8, 5, 8))
    c.caption("Is Crossed With Key: E walks through it, as in Dark Souls")
    c.move(1302, 431).wait(1.2)
    c.save()
    c.expect("Fog Gate", "fog_gate")
    c.expect("Fog Gate", "box_collider.half_extents", [2, 2.5, 0.3])
    c.expect("Fog Gate", "model.model_name", "fog_gate")
    c.expect("Fog Gate", "transform.position", [0, 0, -4])
    c.expect("Fog Gate", "box_collider")


def boss_fight(c):
    c.base = "boss"
    c.look_at((12, 9, 8), (0, 0, -8))
    # (not recorded: the first Rusted Knight goes, so the walk to the fog is free)
    c.key("Tab", pause=0.3)
    c.is_flying = False
    c.click(*hierarchy_row(7), seconds=0.1, pause=0.3)
    c.key("Delete", pause=0.5)
    c.click(*hierarchy_row(2), seconds=0.1, pause=0.3)    # and the start scene's cube, which stands in the way
    c.key("Delete", pause=0.5)
    c.record()
    play_game(c, [
        ("Run to the fog gate", lambda: (c.add("down Shift"), c.wait(0.4), c.hold("W", 3.0), c.wait(3.1),
                                         c.add("up Shift"), c.wait(0.4))),
        ("E: through the fog - it closes behind, the boss's name and bar appear",
         lambda: (c.key("E", pause=3.5))),
        ("The fight", lambda: (c.key("Q", pause=0.5), c.hold("W", 1.2), c.wait(1.3),
                               [c.click(pause=0.5) for _ in range(3)], c.key("Shift", pause=1.0),
                               [c.click(pause=0.5) for _ in range(3)], c.hold("Mouse2", 1.0), c.wait(1.2),
                               [c.click(pause=0.5) for _ in range(3)], c.wait(1.5))),
    ])


def boss(c):
    c.base = "fog_gate"
    c.look_at((12, 9, 8), (0, 0, -8))
    c.record()
    c.caption("The boss: another Rusted Knight, behind the fog")
    entity_menu(c, "Create Rusted Knight")
    c.shot("bo_created")
    c.text(*NAME, "Rusted Champion")
    c.caption("In the arena, bigger: position 0, 0, -14, scale 1.4")
    c.vector(*POSITION, (0, 0, -14))
    c.vector(*SCALE, (1.4, 1.4, 1.4))
    c.caption("Add Component > Boss")
    c.move(1440, 600).wheel(-60)
    c.click(1432, 877, pause=0.5)
    c.search("Boss")
    c.click(*hierarchy_row(0), pause=0.3)
    c.click(*hierarchy_row(13), pause=0.4)
    c.move(1440, 600)
    for k in range(120):     # one step a frame, to the bottom: a place that is always the same
        c.wheel(-1, pause=0.04)
    for k in range(11):      # and back up to the Enemy Health Bar and the Boss (they come before the physics)
        c.wheel(1, pause=0.1)
    c.caption("Enemy Health Bar: Is Boss and a Display Name - its bar at the bottom of the screen")
    c.click(1302, 289, pause=0.4)
    c.text(1390, 323, "Rusted Champion")
    c.caption("Boss: below half its health (Phase Two Health Fraction) it hits harder, attacks faster")
    c.move(1390, 459, 0.5).wait(0.8).move(1390, 493, 0.3).wait(0.6).move(1390, 527, 0.3).wait(1.0)
    c.save()
    c.expect("Rusted Champion", "boss")
    c.expect("Rusted Champion", "enemy_health_bar.is_boss", True)
    c.expect("Rusted Champion", "enemy_health_bar.display_name", "Rusted Champion")
    c.expect("Rusted Champion", "transform.scale", [1.4, 1.4, 1.4])


def script(c):
    c.base = "boss"
    c.look_at((12, 9, 8), (0, 0, -8))
    c.record()
    c.caption("File Browser: the project's files ([GAME] is the game's res folder)")
    c.click(475, 690, pause=0.5)
    c.double_click(461, 782, pause=0.8)
    c.caption("Open Scripts, right click > Create New Lua Script")
    c.double_click(929, 790, pause=0.8)
    c.move(800, 840).click(button="Mouse2", pause=0.8)
    c.click(890, 817, pause=0.8)
    c.caption("Name it boss: Scripts/boss.lua")
    c.type("boss").key("Enter", pause=1.0)
    c.caption("Select the boss, Add Component > Script")
    c.click(*hierarchy_row(13), pause=0.5)
    c.move(1440, 600)
    for k in range(120):
        c.wheel(-1, pause=0.04)
    c.wait(0.3)
    c.click(1432, 877, pause=0.5)
    c.search("Script")
    for k in range(120):
        c.wheel(-1, pause=0.04)
    c.caption("Drag boss.lua onto + Add Empty Slot: the boss runs it")
    c.wait(0.4)
    c.drag(366, 790, 1365, 839, seconds=1.4)
    c.wait(1.5)
    c.save()
    c.expect("Rusted Champion", "script")


def build(c):
    c.base = "script"
    c.look_at((12, 9, 8), (0, 0, -8))
    c.record()
    c.caption("Project > Project Settings: the game's name, start scene, window and icon")
    c.click(*MENU["Project"], pause=0.6)
    c.click(140, 50, pause=0.6)
    c.zoom((180, 120, 1060, 890))
    c.wait(2.5)
    c.caption("Save and Build Game: Build/MyFirstSouls_Release, with the game's exe and its files")
    c.click(434, 839, pause=0.2)
    c.move(600, 700).wheel(-10, pause=0.1)
    c.move(160, 840, 0.6)
    c.wait(3.0)


def launcher(c):
    c.launcher = True
    c.is_flying = False
    c.recent_projects = ["Projects/GraveCrown", "Projects/StrongestInHistoryVsToday", "Projects/ScrapSouls",
                         "Projects/Showcase"]
    c.record()
    c.caption("The launcher: recent projects (Open), a new one, or the sample project")
    c.move(917, 258, 0.6).wait(1.5)
    c.caption("New Project...: its name and the folder it goes in")
    c.click(63, 555, pause=0.8)
    c.text(437, 307, "MyFirstSouls")
    c.wait(0.5)
    c.caption("Create: the editor opens it, with a first scene ready to play")
    c.move(273, 403, 0.6).wait(2.0)


def tour(c):
    c.add("record on")
    c.is_recording = True
    c.caption("The editor starts flying: W A S D and the mouse move the camera")
    c.hold("W", 1.2)
    c.wait(1.3)
    c.add("look 160 0 1.0")
    c.wait(1.1)
    c.add("look -160 0 1.0")
    c.wait(1.1)
    c.hold("S", 1.2)
    c.wait(1.3)
    c.caption("Tab: the pointer is free for the panels (Tab again: fly)")
    c.key("Tab", pause=1.0)
    c.is_flying = False
    c.caption("Hierarchy: the entities of the scene - click one to select it")
    c.click(*hierarchy_row(2), pause=1.0)
    c.caption("Inspector: its components - drag a number, or double click to type it")
    c.drag(POSITION[0], POSITION[1], POSITION[0] + 25, POSITION[1], seconds=1.2)
    c.wait(0.8)
    c.caption("Toolbar: shapes, lights, ready characters; Play and Stop in the middle")
    for i in range(12):
        c.move(*TOOLBAR[i], 0.15).wait(0.25)
    c.click(*TOOLBAR[3], pause=1.0)
    c.caption("Console: the log of the engine and print() of the scripts")
    c.click(380, 690, pause=1.5)
    c.caption("File Browser: the engine's and the game's files")
    c.click(475, 690, pause=0.6)
    c.double_click(461, 782, pause=1.5)
    c.caption("Entity, Project and View menus: characters, settings and the build, gizmos")
    c.click(*MENU["Entity"], pause=1.5)
    c.click(*MENU["Project"], pause=1.5)
    c.click(*MENU["View"], pause=1.5)
    c.key("Escape", pause=0.4)
    c.caption("Play: the game runs in the view, Stop: back to the editor")
    c.click(*PLAY, pause=2.5)
    c.click(*STOP, pause=1.0)


# In the order of the docs: a clip with a base starts from the project its base saved, so record that one first
CLIPS = {
    "launcher": launcher,
    "tour": tour,
    "ground": ground,
    "player": player,
    "enemy": enemy,
    "bonfire": bonfire,
    "fog_gate": fog_gate,
    "boss": boss,
    "boss_fight": boss_fight,
    "script": script,
    "build": build,
}
