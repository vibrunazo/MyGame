# The boss's key (a pickup in the treasure room) and the padlock on his door. One script, one model per run:
#   gen 3d build SourceArt/props/boss_key.py --set kind=key --name SM_BossKey --formats fbx blend --out SourceArt/props/out
# kind: key, lock. Both stand in the YZ plane, centred on the origin (a pickup's mesh and the door's lock hang from their
# centre), in meters. The lock is thicker than the door (20 cm), so it shows on both sides of it.
import math

# bkit, bpy, bmesh come from gen 3d build
TURN = (0, math.pi / 2, 0)  # a cylinder's or ring's axis along X, through the plane


def ring(name, radius, thickness, location, material, squash=1.0):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=thickness, major_segments=28, minor_segments=10,
                                     location=location, rotation=TURN)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(material)
    obj.scale = (1.0, 1.0, squash)
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj


def skull(z, size, bone, dark, depth):
    """A flat skull that reads from both sides: a round top, a jaw, and eyes and nose through it."""
    s = size
    parts = [bkit.cylinder("cranium", radius=s, depth=depth, location=(0, 0, z), rotation=TURN, vertices=24, material=bone, bevel=0.012),
             bkit.box("jaw", size=(depth * 0.9, s * 1.15, s * 0.75), location=(0, 0, z - s * 0.95), material=bone, bevel=0.012)]
    for side in (-1, 1):
        parts.append(bkit.cylinder("eye", radius=s * 0.3, depth=depth + 0.012, location=(0, side * s * 0.42, z - s * 0.1),
                                   rotation=TURN, vertices=14, material=dark))
        parts.append(bkit.box("tooth gap", size=(depth, s * 0.09, s * 0.4), location=(0, side * s * 0.24, z - s * 1.15), material=dark))
    parts.append(bkit.box("nose", size=(depth + 0.01, s * 0.18, s * 0.24), location=(0, 0, z - s * 0.5), material=dark))
    return parts


def key(gold, dark):
    parts = [ring("bow", 0.17, 0.035, (0, 0, 0.27), gold)]
    parts += skull(0.29, 0.1, gold, dark, 0.09)
    parts.append(bkit.cylinder("collar", radius=0.06, depth=0.05, location=(0, 0, 0.06), vertices=16, material=gold, bevel=0.008))
    parts.append(bkit.cylinder("shaft", radius=0.036, depth=0.52, location=(0, 0, -0.2), vertices=16, material=gold))
    for z, length in ((-0.4, 0.17), (-0.29, 0.12)):
        parts.append(bkit.box("tooth", size=(0.05, length, 0.065), location=(0, length / 2, z), material=gold, bevel=0.008))
    return bkit.join(parts, "SM_BossKey")


def lock(gold, dark, metal):
    parts = [bkit.box("body", size=(0.42, 0.5, 0.42), location=(0, 0, -0.1), material=gold, bevel=0.03),
             bkit.box("band", size=(0.44, 0.52, 0.06), location=(0, 0, 0.07), material=metal, bevel=0.01),
             bkit.box("band", size=(0.44, 0.52, 0.06), location=(0, 0, -0.27), material=metal, bevel=0.01),
             ring("shackle", 0.16, 0.045, (0, 0, 0.13), metal, 1.25)]
    # the keyhole, on both faces
    parts.append(bkit.cylinder("hole", radius=0.055, depth=0.445, location=(0, 0, -0.06), rotation=TURN, vertices=16, material=dark))
    parts.append(bkit.box("slot", size=(0.445, 0.05, 0.14), location=(0, 0, -0.14), material=dark))
    return bkit.join(parts, "SM_BossLock")


def build(params):
    gold = bkit.material("M_KeyGold", (0.9, 0.55, 0.12), metallic=0.6, roughness=0.35)
    dark = bkit.material("M_KeyDark", (0.03, 0.02, 0.02), roughness=0.9)
    metal = bkit.material("M_PropMetal", (0.3, 0.3, 0.32), metallic=0.8, roughness=0.45)
    if params.get("kind", "key") == "key":
        key(gold, dark)
    else:
        lock(gold, dark, metal)
