"""The three enemies that introduce the second boss, each with one of his moves, and the closed rooms they wait in. Run
`build()` in the editor to write their assets again; the assets are committed, this script is how they were made.

Each stands alone in a closed room right before the boss's, on the first floor that ends in him (floor 2), so the player
learns one move at a time (UTileTemplate::IntroducesBoss and IntroOrder place the rooms, in the order of ENEMIES):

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
TILES = "/Game/Maps/Tiles"
BOSS_NUMBER = 2
MESH_SCALE = (1.0, 1.0, 1.1)
ATTACK = 0.6
# a room is a copy of `room` without what's in `cleared` (and without its spawners and enemies)
OPEN_ROOM = dict(room="Tile01-01", cleared=("SM_Floor2", "SM_Floor3", "SM_Floor4"))  # a flat floor, nothing on it
ENEMIES = (
    dict(name="Gunner", moves=("Shot",), health=120.0, color=(0.85, 0.5, 0.08), tile="TileIntroShot", place=(0.0, 450.0),
         room="Tile02-03", cleared=()),  # four pillars to hide behind
    dict(name="Leaper", moves=("Lunge",), health=150.0, color=(0.45, 0.1, 0.55), tile="TileIntroLeap", place=(0.0, 450.0), **OPEN_ROOM),
    dict(name="Breaker", moves=("Swipe", "Escape"), health=200.0, color=(0.1, 0.5, 0.5), tile="TileIntroEscape", place=(0.0, 450.0), **OPEN_ROOM),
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


def build_tile(order, enemy):
    """The enemy's closed room and its data asset."""
    tile, library = enemy["tile"], unreal.EditorLoadingAndSavingUtils
    if not unreal.EditorAssetLibrary.does_asset_exist(f"{TILES}/{tile}"):
        # saved under the new name: a copied world asset can't be opened in the session that copied it
        library.load_map(f"{TILES}/{enemy['room']}")
        if not library.save_map(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), f"{TILES}/{tile}"):
            raise RuntimeError(f"{tile} didn't save")
    library.load_map(f"{TILES}/{tile}")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world.get_name() != tile:
        raise RuntimeError(f"{tile} isn't the open map, {world.get_name()} is")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        if isinstance(actor, (unreal.Spawner, unreal.EnemyCharBase)) or actor.get_actor_label() in enemy["cleared"]:
            actors.destroy_actor(actor)
    name = f"BP_Enemy{enemy['name']}"
    # facing the side the walk mostly comes from (-Y)
    new = actors.spawn_actor_from_class(unreal.load_class(None, f"{character_path(enemy['name'])}.{name}_C"),
                                        unreal.Vector(*enemy["place"], 96.0), unreal.Rotator(yaw=-90.0))
    new.set_actor_label(name)
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():
        raise RuntimeError(f"{tile} didn't save with its enemy")
    data = boss2._duplicate(f"{TILES}/DA_{enemy['room']}", f"{TILES}/DA_{tile}")
    for prop, value in (("level", unreal.load_asset(f"{TILES}/{tile}")), ("introduces_boss", BOSS_NUMBER), ("intro_order", order)):
        data.set_editor_property(prop, value)
    boss2._save(data)
    return [tile, sorted(a.get_actor_label() for a in actors.get_all_level_actors())]


def build():
    """Everything, in the order the assets need each other; returns what was written."""
    out = []
    for order, enemy in enumerate(ENEMIES, 1):
        # the pattern before the controller that names it, the controller before the character, the character before its room
        out.append([build_pattern(enemy), build_controller(enemy), build_character(enemy), build_tile(order, enemy)])
    return out
