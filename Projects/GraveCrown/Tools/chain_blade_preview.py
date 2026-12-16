"""Previews of the Chain Blade as exported (straight, bent through its joints, beside the greatsword and in the king's
hand on Weapon_R as the engine hangs it):
    blender --background --factory-startup --python Projects/GraveCrown/Tools/chain_blade_preview.py -- \
        <grave_chain_blade.gltf> <out folder> [<grave_king.gltf> <grave_greatsword.gltf>]"""
import bpy, math, os, sys
from mathutils import Matrix, Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
CHAIN, OUT = os.path.abspath(argv[0]), os.path.abspath(argv[1])
KING = os.path.abspath(argv[2]) if len(argv) > 2 else None
GREAT = os.path.abspath(argv[3]) if len(argv) > 3 else None
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.film_transparent = False
world = bpy.data.worlds.new("W"); world.use_nodes = True; scene.world = world
world.node_tree.nodes["Background"].inputs[0].default_value = (0.16, 0.16, 0.19, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
scene.view_settings.view_transform = "Standard"


def light(name, kind, energy, location, rotation, color=(1, 1, 1), size=2.0):
    data = bpy.data.lights.new(name, kind); data.energy = energy; data.color = color
    if kind == "AREA": data.size = size
    obj = bpy.data.objects.new(name, data); obj.location = location; obj.rotation_euler = rotation
    scene.collection.objects.link(obj)


light("key", "SUN", 3.0, (0, 0, 0), (math.radians(50), 0, math.radians(-35)), (1.0, 0.93, 0.85))
light("fill", "SUN", 1.2, (0, 0, 0), (math.radians(70), 0, math.radians(60)), (0.9, 0.9, 1.0))
light("rim", "SUN", 2.0, (0, 0, 0), (math.radians(-60), 0, math.radians(150)), (0.65, 0.6, 1.0))


def import_gltf(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def add_glow(objects, emissive_path):
    for obj in objects:
        if obj.type != "MESH":
            continue
        for material in obj.data.materials:
            nodes, links = material.node_tree.nodes, material.node_tree.links
            bsdf = [n for n in nodes if n.type == "BSDF_PRINCIPLED"][0]
            tex = nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(emissive_path)
            uv = [n for n in nodes if n.type == "TEX_IMAGE" and n != tex][0]
            if uv.inputs["Vector"].is_linked:
                links.new(uv.inputs["Vector"].links[0].from_socket, tex.inputs["Vector"])
            links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1.5


chain_objects = import_gltf(CHAIN)
add_glow(chain_objects, CHAIN.replace(".gltf", "_emissive.png"))
rig = [o for o in chain_objects if o.type == "ARMATURE"][0]
mesh = [o for o in chain_objects if o.type == "MESH"][0]
print("bones", [b.name for b in rig.data.bones])
camera = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); scene.collection.objects.link(camera); scene.camera = camera


def shoot(name, target, direction, distance, width, height, lens=50, up="Z", ortho=None):
    scene.render.resolution_x, scene.render.resolution_y = width, height
    camera.data.type = "ORTHO" if ortho else "PERSP"
    if ortho: camera.data.ortho_scale = ortho
    camera.data.lens = lens
    camera.location = Vector(target) + Vector(direction).normalized() * distance
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", up).to_euler()
    scene.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)


rest_center = (0, 0, 1.7)
# the whole whip laid out straight (rest pose), along the picture's width (camera 'up' = -X makes +Z run right)
shoot("rest_front", rest_center, (0, -1, 0), 10, 420, 1800, ortho=4.3)
shoot("rest_side", rest_center, (1, 0, 0), 10, 420, 1800, ortho=4.3)
shoot("rest_three_quarter_hilt", (0, 0, 0.75), (0.7, -1, 0.35), 2.2, 1000, 1000, lens=50)
shoot("rest_closeup_joint", (0, 0, 1.15), (0.9, -1, 0.25), 0.85, 1000, 1000, lens=50)
shoot("rest_closeup_tip", (0, 0, 3.45), (-0.6, -1, 0.2), 0.8, 1000, 1000, lens=50)

# the range of motion: each joint bent - a lazy curl, then a hard zig-zag and a twist (weights must stay rigid)
def pose(fn):
    for i in range(1, 8):
        pb = rig.pose.bones["Whip_%d" % i]
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = fn(i)
    bpy.context.view_layer.update()

pose(lambda i: Euler((math.radians(28), 0, math.radians(8)), "XYZ"))
shoot("pose_curl", (0, 1.0, 1.3), (1, -0.15, 0.1), 7, 1200, 1000, lens=50)
shoot("pose_curl_closeup", (0, 0.25, 0.95), (1, -0.6, 0.3), 1.1, 1000, 1000, lens=50)
pose(lambda i: Euler((math.radians(55 if i % 2 else -55), math.radians(40), 0), "XYZ"))
shoot("pose_zigzag_twist", (0, 0, 1.4), (1, -0.4, 0.15), 5.5, 1200, 1000, lens=50)
shoot("pose_zigzag_closeup", (0, 0, 0.75), (1, -0.5, 0.2), 1.1, 1000, 1000, lens=50)
pose(lambda i: Euler((0, 0, 0), "XYZ"))

if GREAT:
    # the greatsword beside the chain blade's hilt: the same grip and guard at the same origin
    great = import_gltf(GREAT)
    for o in great:
        if o.parent is None: o.location.x += 0.45
    shoot("compare_greatsword_hilt", (0.22, 0, 0.2), (0, -1, 0.1), 1.6, 1000, 1000, lens=50)
    for o in great: bpy.data.objects.remove(o)

if KING:
    king = import_gltf(KING)
    karm = [o for o in king if o.type == "ARMATURE"][0]
    if karm.animation_data is None: karm.animation_data_create()
    karm.animation_data.action = bpy.data.actions.get("Idle") or bpy.data.actions[0]
    scene.frame_set(int(karm.animation_data.action.frame_range[0]))
    bone = karm.pose.bones["Weapon_R"]
    rig.parent = karm; rig.parent_type = "BONE"; rig.parent_bone = "Weapon_R"
    rig.matrix_parent_inverse = Matrix.Identity(4)
    blender_to_gltf = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    rig.matrix_basis = Matrix.Translation((0.0, -bone.bone.length, 0.0)) @ blender_to_gltf
    bpy.context.view_layer.update()
    hand = karm.matrix_world @ karm.pose.bones["Hand_R"].head
    print("hand", hand, "grip origin", rig.matrix_world.translation)
    # (the whip hangs from the guard in the idle: each joint bent down a little - what the springs will do)
    shoot("king_idle_full", (hand.x, hand.y, 1.5), (0.8, -1, 0.15), 7.0, 1000, 1000, lens=50)
    shoot("king_grip_closeup_front", hand, (0.3, -1, 0.15), 1.0, 1000, 1000, lens=50)
    shoot("king_grip_closeup_outside", hand, (1, 0.2, 0.15), 1.0, 1000, 1000, lens=50)
    shoot("king_grip_closeup_back", hand, (-0.4, 1, 0.3), 1.0, 1000, 1000, lens=50)
    # the whip dropped from the guard and hanging (roughly what gravity on the springs gives): the silhouette by him
    pose(lambda i: Euler((math.radians(125 if i == 1 else 6), 0, 0), "XYZ"))
    shoot("king_idle_hanging", (hand.x, hand.y, 0.9), (0.8, -1, 0.1), 5.0, 1000, 1000, lens=50)
    pose(lambda i: Euler((math.radians(-125 if i == 1 else -6), 0, 0), "XYZ"))
    shoot("king_idle_hanging_b", (hand.x, hand.y, 0.9), (0.8, -1, 0.1), 5.0, 1000, 1000, lens=50)
print("RENDERED")
