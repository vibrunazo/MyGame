"""The boss's key and the lock on his door. Run `build()` in the editor to write their assets again; the assets are
committed, this script is how they were made.

  SM_BossKey, SM_BossLock   the models, built by SourceArt/props/boss_key.py, with their two materials
  DA_BossKey                the item: picked up, it adds fact.bosskey to the floor's facts, and AFloorBuilder opens the
                            boss's door on it. Consumable, so it is never carried to the next floor
  TileTreasure01            holds the key, in front of the steps to the treasure. AFloorBuilder locks the boss's door only
                            on a floor that holds a key, so another treasure room's map needs one of its own
  BP_Door                   the padlock, and the text a player sees at a locked door
"""
import unreal

from mygame_tools import boss2

PROPS = "/Game/Props"
ITEMS = "/Game/Blueprints/Items"
ITEM = f"{ITEMS}/DA_BossKey"
MESH_ACTOR = f"{ITEMS}/BP_PickupMeshActor_BossKey"
DOOR = "/Game/Blueprints/Level/BP_Door"
TREASURE_ROOM = "/Game/Maps/Tiles/TileTreasure01"
KEY_AT = (-200.0, 0.0, 50.0)  # on the floor in front of the steps: on the way to the treasure from every door
SOURCE = "SourceArt/props/out"
# color, metallic, roughness, and how much of its color it gives off, as the rooms are dark
MATERIALS = {"M_KeyGold": ((1.0, 0.6, 0.05), 0.5, 0.35, 0.7), "M_KeyDark": ((0.02, 0.015, 0.015), 0.0, 0.9, 0.0)}


def build_material(name):
    path = f"{PROPS}/{name}"
    color, metallic, roughness, glow = MATERIALS[name]
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        material = unreal.load_asset(path)
        unreal.MaterialEditingLibrary.delete_all_material_expressions(material)
    else:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, PROPS, unreal.Material, unreal.MaterialFactoryNew())
    lib = unreal.MaterialEditingLibrary

    def constant(value, prop, y):
        kind = unreal.MaterialExpressionConstant3Vector if isinstance(value, tuple) else unreal.MaterialExpressionConstant
        node = lib.create_material_expression(material, kind, -400, y)
        if isinstance(value, tuple):
            node.set_editor_property("constant", unreal.LinearColor(*value, 1.0))
        else:
            node.set_editor_property("r", value)
        lib.connect_material_property(node, "", prop)
    constant(color, unreal.MaterialProperty.MP_BASE_COLOR, 0)
    constant(metallic, unreal.MaterialProperty.MP_METALLIC, 200)
    constant(roughness, unreal.MaterialProperty.MP_ROUGHNESS, 300)
    if glow:
        constant(tuple(c * glow for c in color), unreal.MaterialProperty.MP_EMISSIVE_COLOR, 400)
    lib.recompile_material(material)
    boss2._save(material)
    return material


def import_mesh(name):
    options = unreal.FbxImportUI()
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_materials", False)
    options.set_editor_property("import_textures", False)
    options.set_editor_property("import_as_skeletal", False)
    options.static_mesh_import_data.set_editor_property("combine_meshes", True)
    options.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", f"{unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())}{SOURCE}/{name}.fbx")
    task.set_editor_property("destination_path", PROPS)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("options", options)
    for flag in ("replace_existing", "automated"):
        task.set_editor_property(flag, True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset(f"{PROPS}/{name}")
    for i, slot in enumerate(mesh.static_materials):
        mesh.set_material(i, unreal.load_asset(f"{PROPS}/{slot.material_slot_name}"))
    boss2._save(mesh)
    return mesh


def build_item(mesh):
    boss2._duplicate(f"{ITEMS}/BP_PickupMeshActor", MESH_ACTOR)
    boss2._cdo(MESH_ACTOR).get_editor_property("mesh").set_editor_property("static_mesh", mesh)
    unreal.BlueprintEditorLibrary.compile_blueprint(unreal.load_asset(MESH_ACTOR))
    boss2._save(unreal.load_asset(MESH_ACTOR))
    boss2._duplicate(f"{ITEMS}/DA_ItemHeart", ITEM)
    item = unreal.load_asset(ITEM)
    item.set_editor_property("item_name", "Boss Key")
    item.set_editor_property("description", "The boss's door is open")
    item.set_editor_property("effects_to_apply", [])
    item.set_editor_property("is_consumable", True)
    item.set_editor_property("max_hp_can_pickup", True)  # the heart it's copied from can't be taken at full health
    item.set_editor_property("fact", _tag("fact.bosskey"))
    item.set_editor_property("pickup_mesh_actor_class", unreal.load_class(None, f"{MESH_ACTOR}.BP_PickupMeshActor_BossKey_C"))
    item.set_editor_property("pickup_sound", unreal.load_asset("/Game/Audio/treasure_Cue"))
    boss2._save(item)
    return item


def _tag(name):
    tag = unreal.GameplayTag()
    tag.import_text(f'(TagName="{name}")')
    return tag


def place_key(item):
    levels, actors = (unreal.get_editor_subsystem(s) for s in (unreal.LevelEditorSubsystem, unreal.EditorActorSubsystem))
    levels.load_level(TREASURE_ROOM)
    pickups = [a for a in actors.get_all_level_actors() if isinstance(a, unreal.Pickup)]
    key = next((a for a in pickups if a.get_editor_property("item_data") == item), None)
    if not key:
        key = actors.spawn_actor_from_class(unreal.load_class(None, f"{ITEMS}/BP_Pickup.BP_Pickup_C"), unreal.Vector(*KEY_AT))
        key.set_actor_label("BossKey")
    key.set_actor_location(unreal.Vector(*KEY_AT), False, True)
    key.set_editor_property("item_data", item)
    levels.save_current_level()


def build_door(lock):
    cdo = boss2._cdo(DOOR)
    cdo.get_editor_property("lock_mesh").set_editor_property("static_mesh", lock)
    cdo.set_editor_property("locked_text_actor", boss2._cdo(f"{ITEMS}/BP_Pickup").get_editor_property("widget_actor_class"))
    unreal.BlueprintEditorLibrary.compile_blueprint(unreal.load_asset(DOOR))
    boss2._save(unreal.load_asset(DOOR))


def build():
    for name in MATERIALS:
        build_material(name)
    key, lock = import_mesh("SM_BossKey"), import_mesh("SM_BossLock")
    build_door(lock)
    place_key(build_item(key))
