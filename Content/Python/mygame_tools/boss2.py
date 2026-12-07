"""MyGame's second boss, the floor 2 boss: a hunter who turns into a beast. Run `build()` in the editor to write its
assets again; the assets are committed, this script is how they were made.

The fight is the first example of Terra Arcana's Docs/BossAIPlan.md ("Example fights"), written for MyGame's bodies,
moves and room: a hunter who mixes strings with quick sidesteps and shoots the player out of their attacks and their
retreats; below 75% health his strings turn into wide sweeps; below 50% (or once the music box has played three times
on his floor) he turns into a beast, with no gun, faster on his feet and in his swings, all claws and lunges. Each
change starts with a charge-up that hits nothing and that a hit can stop. Its pattern is `patterns.boss2()`.

Its nine moves stand on the game's own animations, each made from the template of the move it borrows (BASES) with the
changes listed in MOVES, so a fix to the borrowed move's definition can be carried over by building again:

  slot  move       borrowed from               what it is
  40    Swipe      Boss1's punches             the string's jab, right then left
  41    Heavy      the player's kick           the string's finisher: it commits, and sends the player flying
  42    Sweep      the player's spin kick      the wide swing of the second phase, travelling as it spins
  43    Shot       the player's cast           a spread of five short-lived pellets that stagger
  44/45 Step       the player's dash           a quick step round its target: 1.5 m, half sideways, to its left or right
  46    PowerUp    the wizard's long cast      the charge-up of a phase change: it hits nothing, and a stun stops it
  47    Claw       the player's punches        the beast's fast swipes
  48    Lunge      the player's running punch  the beast's pounce: it runs its target down, one hit
"""
import json

import unreal

FOLDER = "/Game/Blueprints/Chars/Boss2"
BOSS1 = "/Game/Blueprints/Chars/Boss1"
WIZARD = "/Game/Blueprints/Chars/EWizard"
ABILITIES = "/Game/Abilities"
# BP_Boss2's body: its mesh's scale (a little leaner than Boss1's 1.1, 1.1, 1.3), which its moves are made on
MESH_SCALE = (1.05, 1.05, 1.2)
BODY_COLOR = (0.06, 0.17, 0.2)
MAX_HEALTH = 500.0
WALK_SPEED = 330.0
# the beast's phase effect: its move speed and its attack speed, times these
BEAST_SPEED, BEAST_ATTACK_SPEED = 1.35, 1.3
# how long a change of phase's charge-up takes
CHARGE_SECONDS = 1.6

SLOTS = dict(Swipe=40, Heavy=41, Sweep=42, Shot=43, StepLeft=44, StepRight=45, PowerUp=46, Claw=47, Lunge=48)
BASES = dict(Swipe=f"{BOSS1}/AT_Boss1_BossPunches", Heavy=f"{ABILITIES}/AT_Abilities_Kick", Sweep=f"{ABILITIES}/AT_Abilities_Tat",
             Shot=f"{ABILITIES}/AT_Abilities_Cast", StepLeft=f"{ABILITIES}/AT_Abilities_Dash", StepRight=f"{ABILITIES}/AT_Abilities_Dash",
             PowerUp=f"{WIZARD}/AT_EWizard_Cast1", Claw=f"{ABILITIES}/AT_Abilities_BasicPunches", Lunge=f"{ABILITIES}/AT_Abilities_PunchRun")
PELLET = "/Game/Blueprints/Chars/BP_Projectile.BP_Projectile_C"
# the shot: its pellets' yaw from the facing, how fast they fly and for how long (9 m)
PELLET_ANGLES = (-20.0, -10.0, 0.0, 10.0, 20.0)
PELLET_SPEED, PELLET_LIFE = 1500.0, 0.6


def _hit(d, damage, stun, push, launch=None):
    """The move's one payload: its damage, stun time, push and launch."""
    p = d["payloads"][0]
    p["damage"]["magnitude"] = damage
    p["stun"].update(bEnabled=True, bHasTime=True, time=stun)
    p["push"].update(bEnabled=True, vector=dict(x=push, y=0.0, z=0.0))
    p["launch"].update(bEnabled=launch is not None, velocity=dict(x=launch[0] if launch else 0.0, y=0.0, z=launch[1] if launch else 0.0))


def _speed(d, speed):
    for step in d["steps"]:
        step["speed"] = speed


def _swipe(d):
    _speed(d, 0.75)
    _hit(d, 8.0, 0.4, 500.0)
    d["feel"]["hitPause"] = 0.15


def _heavy(d):
    _speed(d, 0.8)
    _hit(d, 14.0, 0.35, 2000.0, launch=(700.0, 300.0))


def _sweep(d):
    _speed(d, 0.85)
    _hit(d, 5.0, 0.5, 50.0)  # up to five hits as it spins through


def _shot(d):
    _speed(d, 0.8)
    _hit(d, 3.0, 0.5, 250.0)  # a pellet: five land point blank, three within 3 m, one beyond
    pellet = d["hits"][0]
    pellet.update(speed=PELLET_SPEED, lifespan=PELLET_LIFE, radius=30.0, projectileClass=PELLET)
    d["hits"] = [dict(pellet, angle=angle) for angle in PELLET_ANGLES]
    # the wizard's facing: it turns to its target as it casts, and looks for no other
    d["facing"].update(bUpdateRotationFromController=True, bResetTarget=False, bAcquireNewTarget=False, bLockRotationToTarget=True,
                       targetLockObjectTypes=[])
    # no mana, and free to turn and to be pushed as it fires (the player's cast locks both)
    d["cost"] = dict(amount=0.0, effectOverride="None")
    d["selfEffects"] = []
    d["tags"]["identity"]["gameplayTags"] = [dict(tagName="activate.groundattack")]
    d["presentation"].update(displayName="", description="")


def _step(angle):
    def change(d):
        d["steps"][0]["castTime"] = 0.3
        dash = d["dashes"][0]
        dash.update(kind="Distance", distance=150.0, duration=0.18, angle=angle, launchVelocity=dict(x=0.0, y=0.0, z=0.0), noControlTime=0.0,
                    bAlongControl=False, bXYOverride=False)
        d["triggers"] = []  # the player's dash starts on event.dash: this one only when its pattern says
        d["cancel"]["tagsICanCancel"]["gameplayTags"] = []
    return change


def _power_up(d):
    # the wizard's long cast with nothing to cast: 2.85 s of it, played in CHARGE_SECONDS, facing his target
    _speed(d, 2.85 / CHARGE_SECONDS)
    d["hits"] = []
    d["payloads"] = []
    d["chain"]["bCanCombo"] = False


def _claw(d):
    _hit(d, 7.0, 0.25, 200.0)


def _lunge(d):
    _hit(d, 14.0, 0.4, 600.0)


MOVES = dict(Swipe=_swipe, Heavy=_heavy, Sweep=_sweep, Shot=_shot, StepLeft=_step(-50.0), StepRight=_step(50.0), PowerUp=_power_up,
             Claw=_claw, Lunge=_lunge)


def template_path(move):
    return f"{FOLDER}/AT_Boss2_{move}"


def _save(asset):
    unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False)


def _text(obj, prop, text=None):
    """A property as the editor's text, read or (with text) set: what Python can't set on a struct."""
    if text is None:
        return unreal.MyGameEditorLibrary.get_property_text_for_test(obj, prop)
    if not unreal.MyGameEditorLibrary.set_property_text_for_test(obj, prop, text):
        raise RuntimeError(f"{obj.get_name()}.{prop} didn't import")


def build_templates():
    """Each move's template: its base's definition with the move's changes, made on this boss's body."""
    entries = []
    for move, change in MOVES.items():
        base = json.loads(unreal.AssTemplateJson.export_templates([unreal.load_asset(BASES[move])]))[0]
        d = base["Definition"]
        change(d)
        d["madeOn"] = dict(radius=36.0, meshScale=dict(x=MESH_SCALE[0], y=MESH_SCALE[1], z=MESH_SCALE[2]))
        d["presentation"]["icon"] = "None"
        entries.append(dict(Name=f"AT_Boss2_{move}", SchemaVersion=base["SchemaVersion"], Definition=d))
    written, errors = unreal.AssTemplateJson.import_templates(json.dumps(entries), FOLDER, True)
    if errors or len(written) != len(entries):
        raise RuntimeError(f"templates: {list(errors)}")
    for template in written:
        _save(template)
    return [t.get_path_name() for t in written]


def _duplicate(source, path):
    """source copied to path, or the copy already there."""
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    asset = unreal.EditorAssetLibrary.duplicate_asset(source, path)
    if not asset:
        raise RuntimeError(f"{path}: no copy of {source}")
    return asset


def _cdo(blueprint_path):
    name = blueprint_path.rsplit("/", 1)[1]
    return unreal.get_default_object(unreal.load_class(None, f"{blueprint_path}.{name}_C"))


def build_beast_effect():
    """GE_Boss2Beast, on the boss while its pattern is in the beast's phase: it lasts until removed and multiplies the
    move speed and the attack speed, and nothing else (no tag, no cue, no stacking). Its modifiers are written in the
    form of GE_Walking's one (a share of the move speed), which is where their text comes from."""
    path = f"{FOLDER}/GE_Boss2Beast"
    if not unreal.EditorAssetLibrary.does_asset_exist(path):
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", unreal.GameplayEffect)
        if not unreal.AssetToolsHelpers.get_asset_tools().create_asset("GE_Boss2Beast", FOLDER, unreal.Blueprint, factory):
            raise RuntimeError(f"{path} wasn't made")
    walk = _text(_cdo(f"{ABILITIES}/GE_Walking"), "Modifiers")
    one = walk.strip()[1:-1]  # the array's one element
    if one.count("MoveSpeed") != 2 or "Value=0.500000" not in one:
        raise RuntimeError(f"GE_Walking's modifier isn't what this was written for: {walk}")
    speed = one.replace("Value=0.500000", f"Value={BEAST_SPEED:.6f}")
    attack = one.replace("MoveSpeed", "AttackSpeed").replace("Value=0.500000", f"Value={BEAST_ATTACK_SPEED:.6f}")
    values = dict(DurationPolicy="Infinite", Modifiers=f"({speed},{attack})", GEComponents="()", StackingType="None", StackLimitCount="0")

    def write():
        for prop, text in values.items():
            _text(_cdo(path), prop, text)

    write()
    unreal.BlueprintEditorLibrary.compile_blueprint(unreal.load_asset(path))
    write()  # compiling makes a new default object: the same values again, whether or not it kept them
    _save(unreal.load_asset(path))
    return {prop: _text(_cdo(path), prop) for prop in values}


def build_controller():
    """BP_AIContBoss2: Boss1's controller on PA_Boss2, with no event responses (its phases are its pattern's, read every
    step from its health)."""
    path = f"{FOLDER}/BP_AIContBoss2"
    _duplicate(f"{BOSS1}/BP_AIContBoss", path)
    cdo = _cdo(path)
    cdo.set_editor_property("event_responses", [])
    cdo.set_editor_property("bUsePattern", True)
    cdo.set_editor_property("pattern", unreal.load_asset("/Game/Blueprints/AI/Patterns/PA_Boss2"))
    unreal.BlueprintEditorLibrary.compile_blueprint(unreal.load_asset(path))
    _save(unreal.load_asset(path))
    return path


def build_character():
    """BP_Boss2: Boss1's Blueprint with this boss's body, health, moves and controller."""
    path = f"{FOLDER}/BP_Boss2"
    _duplicate(f"{BOSS1}/BP_Boss1", path)
    cdo = _cdo(path)
    grants = []
    for move, slot in SLOTS.items():
        grant = unreal.AssAbilityGrant()
        grant.set_editor_property("template", unreal.load_asset(template_path(move)))
        grant.set_editor_property("level", 1)
        grant.set_editor_property("slot_key", slot)
        grants.append(grant)
    cdo.set_editor_property("abilities", grants)
    cdo.set_editor_property("ai_controller_class", unreal.load_class(None, f"{FOLDER}/BP_AIContBoss2.BP_AIContBoss2_C"))
    cdo.set_editor_property("max_health", MAX_HEALTH)
    cdo.set_editor_property("body_color", unreal.LinearColor(*BODY_COLOR, 1.0))
    # its slow circling is a walk (Boss1 has none)
    cdo.set_editor_property("walk_buff", unreal.load_class(None, f"{ABILITIES}/GE_Walking.GE_Walking_C"))
    cdo.get_editor_property("mesh").set_editor_property("relative_scale3d", unreal.Vector(*MESH_SCALE))
    cdo.get_editor_property("character_movement").set_editor_property("max_walk_speed", WALK_SPEED)
    unreal.BlueprintEditorLibrary.compile_blueprint(unreal.load_asset(path))
    _save(unreal.load_asset(path))
    cdo = _cdo(path)
    return dict(path=path, abilities=[(str(g.get_editor_property("template").get_name()), g.get_editor_property("slot_key")) for g in cdo.get_editor_property("abilities")],
                mesh_scale=str(cdo.get_editor_property("mesh").get_editor_property("relative_scale3d")),
                speed=cdo.get_editor_property("character_movement").get_editor_property("max_walk_speed"),
                controller=str(cdo.get_editor_property("ai_controller_class").get_name()))


def build_pattern():
    """PA_Boss2: patterns.boss2(), with the beast's phase effect."""
    from mygame_tools import patterns
    path = patterns.write("PA_Boss2", patterns.boss2())
    asset = unreal.load_asset(path)
    asset.set_editor_property("phase_effects", {patterns.BEAST_EFFECT: unreal.load_class(None, f"{FOLDER}/GE_Boss2Beast.GE_Boss2Beast_C")})
    _save(asset)
    return path


def build_tile():
    """TileBoss02 and DA_TileBoss02: the first boss's room and its data asset, with this boss standing where that one
    stood, as the run's second boss (Boss number 2: the floors take the bosses in turn)."""
    tiles = "/Game/Maps/Tiles"
    made = not unreal.EditorAssetLibrary.does_asset_exist(f"{tiles}/TileBoss02")
    if made:
        # the first boss's room, saved under the new name (a copied world asset can't be opened in the session that
        # copied it)
        unreal.EditorLoadingAndSavingUtils.load_map(f"{tiles}/TileBoss01")
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if not unreal.EditorLoadingAndSavingUtils.save_map(world, f"{tiles}/TileBoss02"):
            raise RuntimeError("TileBoss02 didn't save")
    else:
        unreal.EditorLoadingAndSavingUtils.load_map(f"{tiles}/TileBoss02")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    boss2 = unreal.load_class(None, f"{FOLDER}/BP_Boss2.BP_Boss2_C")
    swapped = []
    for actor in actors.get_all_level_actors():
        if actor.get_class().get_name() != "BP_Boss1_C":
            continue
        new = actors.spawn_actor_from_class(boss2, actor.get_actor_location(), actor.get_actor_rotation())
        new.set_actor_label("BP_Boss2")
        swapped.append(str(actor.get_actor_location()))
        actors.destroy_actor(actor)
    if swapped and not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():
        raise RuntimeError("TileBoss02 didn't save with its boss")
    data = _duplicate(f"{tiles}/DA_TileBoss01", f"{tiles}/DA_TileBoss02")
    data.set_editor_property("level", unreal.load_asset(f"{tiles}/TileBoss02"))
    data.set_editor_property("boss_number", 2)
    _save(data)
    return dict(made=made, swapped=swapped, bosses=[a.get_class().get_name() for a in actors.get_all_level_actors() if "Boss" in a.get_class().get_name()])


def build():
    """Everything, in the order the assets need each other; returns what was written."""
    out = dict(templates=build_templates(), beast=build_beast_effect())
    # the pattern before the controller that names it, and the controller before the character that names it
    out["pattern"] = build_pattern()
    out["controller"] = build_controller()
    out["character"] = build_character()
    out["tile"] = build_tile()
    return out
