"""The auto target's ring (UAutoTargetComponent), on the floor under the enemy the player's moves go at. Run `build()` in
the editor to write the assets again; they are committed, this script is how they were made."""
import unreal

FOLDER, NAME = "/Game/UI", "M_TargetRing"
CONTROLLER = "/Game/Blueprints/Chars/BP_MyController"
COLOR = unreal.LinearColor(1.0, 0.45, 0.08, 1.0)
# four arcs of a thin ring, by how far from the middle (0 to 1) and which way
OPACITY = """float2 p = UV * 2 - 1;
float r = length(p);
float ring = smoothstep(0.78, 0.82, r) * (1 - smoothstep(0.92, 0.96, r));
float arcs = smoothstep(0.1, 0.25, abs(sin(2 * atan2(p.y, p.x))));
return ring * arcs * 0.9;"""


def build_material():
    lib, eal = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
    path = f"{FOLDER}/{NAME}"
    if eal.does_asset_exist(path):
        material = unreal.load_asset(path)
        lib.delete_all_material_expressions(material)
    else:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    color = lib.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -300, 0)
    color.set_editor_property("constant", COLOR)
    uv = lib.create_material_expression(material, unreal.MaterialExpressionTextureCoordinate, -600, 200)
    ring = lib.create_material_expression(material, unreal.MaterialExpressionCustom, -300, 200)
    ring.set_editor_property("code", OPACITY)
    ring.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    entry = unreal.CustomInput()
    entry.set_editor_property("input_name", "UV")
    ring.set_editor_property("inputs", [entry])
    if not (lib.connect_material_expressions(uv, "", ring, "UV") and lib.connect_material_property(color, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
            and lib.connect_material_property(ring, "", unreal.MaterialProperty.MP_OPACITY)):
        raise RuntimeError("the ring's material wasn't connected")
    lib.recompile_material(material)
    if not eal.save_loaded_asset(material, False):
        raise RuntimeError(f"{path} wasn't saved")
    return material


def build():
    material = build_material()
    blueprint = unreal.load_asset(CONTROLLER)
    target = unreal.get_default_object(blueprint.generated_class()).get_editor_property("auto_target")
    target.set_editor_property("ring_mesh", unreal.load_asset("/Engine/BasicShapes/Plane"))
    target.set_editor_property("ring_material", material)
    unreal.BlueprintEditorLibrary.compile_blueprint(blueprint)
    if not unreal.EditorAssetLibrary.save_loaded_asset(blueprint, False):
        raise RuntimeError(f"{CONTROLLER} wasn't saved")
    return dict(ring=material.get_path_name(), mesh=target.get_editor_property("ring_mesh").get_path_name())
