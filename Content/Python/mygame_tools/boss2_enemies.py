"""The three enemies the second boss brings to his floors, each with one of his moves. Run `build()` in the editor to write
their assets again; the assets are committed, this script is how they were made.

They stand among the regular enemies of every fight room on the floors that end in him (floor 2 first), so the player has
met each move before he uses it: his tile template names them (UTileTemplate::FloorEnemies), and AFloorBuilder deals them
over the rooms, in the places of a third of each room's enemies.

  enemy    the boss's move   what it teaches
  Gunner   Shot              an attack in his reach, or a straight retreat, is answered with the shot; after a shot he
                             stands still
  Leaper   Lunge             the red leap can't be stopped: out of its way, then hit him where he lands
  Breaker  Escape            one combo, then out: stunned four times in a row, he breaks out

They use the boss's own templates (boss2.py), so a move has the same timing, reach and look on both, and a change to the
boss's reaches them. They hit softer (attack) and have an ordinary enemy's body. The leaper has the beast's effect on him,
as the boss has when he leaps. Their patterns are patterns.gunner(), leaper() and breaker().
"""
import unreal

from mygame_tools import boss2, patterns

CHARS = "/Game/Blueprints/Chars"
BOSS_TILE = "/Game/Maps/Tiles/DA_TileBoss02"
SHARE = 0.33  # of each fight room's enemies, rounded up
MESH_SCALE = (1.0, 1.0, 1.1)
ATTACK = 0.6
ENEMIES = (
    dict(name="Gunner", moves=("Shot",), health=120.0, color=(0.85, 0.5, 0.08)),
    dict(name="Leaper", moves=("Lunge",), health=150.0, color=(0.45, 0.1, 0.55)),
    dict(name="Breaker", moves=("Swipe", "Escape"), health=200.0, color=(0.1, 0.5, 0.5)),
)


def character_path(name):
    return f"{CHARS}/E{name}/BP_Enemy{name}"


def controller_path(name):
    return f"{CHARS}/E{name}/BP_AICont{name}"


def build_pattern(enemy):
    path = patterns.write(f"PA_{enemy['name']}", getattr(patterns, enemy["name"].lower())())
    if enemy["name"] == "Leaper":
        asset = unreal.load_asset(path)
        beast = unreal.load_class(None, f"{boss2.FOLDER}/GE_Boss2Beast.GE_Boss2Beast_C")
        asset.set_editor_property("phase_effects", {patterns.BEAST_EFFECT: beast})
        boss2._save(asset)
    return path


def build_controller(enemy):
    """The boss's controller (no event responses, the pattern switched on), on this enemy's pattern."""
    path = controller_path(enemy["name"])
    boss2._duplicate(f"{boss2.FOLDER}/BP_AIContBoss2", path)
    boss2._cdo(path).set_editor_property("pattern", unreal.load_asset(f"{patterns.FOLDER}/PA_{enemy['name']}"))
    unreal.BlueprintEditorLibrary.compile_blueprint(unreal.load_asset(path))
    boss2._save(unreal.load_asset(path))
    return path


def build_character(enemy):
    """An ordinary enemy's Blueprint (the kicker's), with the boss's moves for this one and what those moves need."""
    path, name = character_path(enemy["name"]), enemy["name"]
    boss2._duplicate(f"{CHARS}/EKicker/BP_EnemyKicker", path)
    cdo = boss2._cdo(path)
    cdo.set_editor_property("abilities", boss2.grants(enemy["moves"]))
    cdo.set_editor_property("ai_controller_class", unreal.load_class(None, f"{controller_path(name)}.BP_AICont{name}_C"))
    cdo.set_editor_property("max_health", enemy["health"])
    cdo.set_editor_property("attack", ATTACK)
    # ordinary rooms have pits, the boss's has none: the leap stops at the edge of the floor
    cdo.set_editor_property("moves_stop_at_ledges", "Lunge" in enemy["moves"])
    cdo.set_editor_property("body_color", unreal.LinearColor(*enemy["color"], 1.0))
    mesh, movement = cdo.get_editor_property("mesh"), cdo.get_editor_property("character_movement")
    mesh.set_editor_property("relative_scale3d", unreal.Vector(*MESH_SCALE))
    # the boss's walk, and the beast's run on all fours at the beast's speed
    mesh.set_editor_property("anim_class", unreal.load_class(None, f"{boss2.FOLDER}/ABP_Boss2.ABP_Boss2_C"))
    movement.set_editor_property("max_walk_speed", boss2.WALK_SPEED)
    movement.set_editor_property("rotation_rate", unreal.get_default_object(unreal.load_class(None, f"{boss2.FOLDER}/BP_Boss2.BP_Boss2_C"))
                                 .get_editor_property("character_movement").get_editor_property("rotation_rate"))
    cdo.get_editor_property("combat").set_editor_property("max_stun_gap", boss2.MAX_STUN_GAP if "Escape" in enemy["moves"] else 0.0)
    cdo.get_editor_property("spawn_arrow").set_editor_property("relative_location", boss2.muzzle(mesh, MESH_SCALE))
    unreal.BlueprintEditorLibrary.compile_blueprint(unreal.load_asset(path))
    boss2._save(unreal.load_asset(path))
    return path


def name_on_floor():
    """The boss's tile template names them: his floors have them."""
    tile = unreal.load_asset(BOSS_TILE)
    tile.set_editor_property("floor_enemies", [unreal.load_class(None, f"{character_path(e['name'])}.BP_Enemy{e['name']}_C") for e in ENEMIES])
    tile.set_editor_property("floor_enemy_share", SHARE)
    boss2._save(tile)
    return [str(kind) for kind in tile.get_editor_property("floor_enemies")]


def build():
    """Everything, in the order the assets need each other; returns what was written."""
    # the pattern before the controller that names it, the controller before the character, the characters before the tile
    out = [[build_pattern(enemy), build_controller(enemy), build_character(enemy)] for enemy in ENEMIES]
    return out + [name_on_floor()]
