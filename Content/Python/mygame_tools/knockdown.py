"""Knockdowns (issue #52): the falls, the ways up and the data that decides who is knocked down and by what. Run `build()`
in the editor to write the assets again; they are committed, this script is how they were made.

A character is knocked down when a hit empties its Poise (UKnockdownComponent): a stun takes one point, so MAX_POISE of
them in a row do it, and a knockdown move (KNOCKDOWN_MOVES) takes all of it. On the floor only a hit made for
it (FLOOR_HITS) reaches it. The player then gets up with one of two moves, made here:

  AT_Rise_Attack  the uppercut, faster, with a hop and a hit all around: whoever it touches is knocked down
  AT_Rise_Roll    a roll of ROLL_DISTANCE along the direction held

The bosses have no Poise, so they can't be knocked down: the second boss has a way out of a stun lock of his own.
"""
import json

import unreal

from mygame_tools import boss2

FOLDER = "/Game/Abilities/Knockdown"
CHARS = "/Game/Blueprints/Chars"
RULES = "/Game/Abilities/DA_CombatRules"
# the stuns in a row that knock down (each less than the component's Recover Time, 2 s, after the last); none for the bosses
MAX_POISE = {f"{CHARS}/BP_Char": 4.0, f"{CHARS}/BP_EnemyBase": 5.0, f"{CHARS}/Boss1/BP_Boss1": 0.0, f"{CHARS}/Boss2/BP_Boss2": 0.0}
# seconds attacks still reach a body in the air after the hit that knocked it down: an enemy can be juggled, the player can't
AIR_HIT_TIME = {f"{CHARS}/BP_Char": 0.0, f"{CHARS}/BP_EnemyBase": 2.5}
# seconds it lies there before it stands up on its own: an enemy long enough for a jump and the punch down from it. The
# player's is the component's own, 1 s: he can get up sooner with a move
DOWN_TIME = {f"{CHARS}/BP_EnemyBase": 3.0}
# the moves that always knock down: the ones that throw their target (the second boss's two are marked in boss2.py)
KNOCKDOWN_MOVES = ["/Game/Abilities/AT_Abilities_Kick", "/Game/Abilities/AT_Abilities_Smash", "/Game/Abilities/AT_Abilities_Upper",
                   "/Game/Abilities/AT_Abilities_Voadora", f"{CHARS}/Boss1/AT_Boss1_BossSmash1", f"{CHARS}/EKicker/AT_EKicker_KickerKick",
                   f"{CHARS}/Boss2/AT_Boss2_Heavy", f"{CHARS}/Boss2/AT_Boss2_Escape"]
# the moves that reach a body on the floor, each with a hit of its own for it, open as long as the one its montage's window
# has for everyone else. The slams' is as wide as their window's, a thin sheet at the height of the waist, and on the floor.
# The punch down from a jump's window is 60 cm around the fist, which would meet a lying body with the fist still a meter
# over it: its floor hit is around the player's middle and as low as his feet, so he is all but on the floor when it lands
SLAM = dict(radius=220.0, offset=dict(x=0.0, y=0.0, z=-60.0), lifespan=0.06)
FLOOR_HITS = {"/Game/Abilities/AT_Abilities_AirPunch": dict(radius=100.0, offset=dict(x=65.0, y=0.0, z=40.0), lifespan=0.67),
              "/Game/Abilities/AT_Abilities_Smash": SLAM, f"{CHARS}/Boss1/AT_Boss1_BossSmash1": SLAM}
ON_THE_FLOOR = dict(gameplayTags=[dict(tagName="Ass.Layer.Down")])  # what the ways up need to start, and a floor hit reaches
# the falls and ways up: the sequence, its spans (from, to, rate; None is its end), blend in and out, and whether its last
# pose holds until something else plays
# The fall is Mixamo's (Ass's set Ass_MixamoKnockdown), from the kick's push to lying flat in the air: after it the clip bounces
# and turns onto its side. KD_Land takes over there and ends lying as KD_GetUp starts. KD_GetUp is posed. The
# roll is Mixamo's Run To Rolling (Ass's set Ass_MixamoRoll) played backwards: from his back over the shoulders, onto the hands
# and a foot, and up, facing where he came from; it moves for its first 0.5 s (ROLL_TIME), then rises on the spot
ANIMS = "/Game/Anims/Knockdown"
MIXAMO = "/Game/Abilities/Imported/Ass_MixamoKnockdown"
MIXAMO_ROLL = "/Game/Abilities/Imported/Ass_MixamoRoll"
MONTAGES = dict(
    Fall=(f"{MIXAMO}/Ass_FlyingBackFall", [(2 / 30, 20 / 30, 18 / 14)], 0.05, 0.1, True),
    Land=(f"{ANIMS}/KD_Land", [(0.0, None, 1.0)], 0.05, 0.1, True),
    GetUp=(f"{ANIMS}/KD_GetUp", [(0.0, None, 1.0)], 0.1, 0.15, False),
    Roll=(f"{MIXAMO_ROLL}/Ass_RunToRoll", [(27 / 30, 12 / 30, 1.0), (12 / 30, 9 / 30, 0.5)], 0.08, 0.12, False),
    # the uppercut from its crouch: the fist goes up at once, and it comes down slower
    Attack=(f"{ANIMS}/KD_Uppercut", [(0.2, 0.4, 2.0), (0.4, 0.75, 2.5), (0.75, 1.4, 1.5)], 0.06, 0.15, False),
)
# the rising attack's hit: from the fist's way up to its top, and how far around the body it reaches
ATTACK_HITS = (0.08, 0.28)
ATTACK_RADIUS, ATTACK_DAMAGE, ATTACK_HOP = 130.0, 10.0, 260.0
ROLL_DISTANCE, ROLL_TIME = 340.0, 0.5
LAND_SOUND = "/Game/Audio/punch01verylowpitch_Cue1"


def montage_path(name):
    return f"{FOLDER}/AM_Knockdown_{name}"


def build_uppercut():
    """The uppercut played by the whole body: its animation stands 1.2 m in front of the character, which the uppercut on
    the feet hides by moving the upper body only. A copy with the hips over the character."""
    source, pose = unreal.load_asset("/Game/Anims/Upper2"), unreal.AnimPoseExtensions
    copy = boss2._duplicate("/Game/Anims/Upper2", MONTAGES["Attack"][0])
    frames = unreal.AnimationLibrary.get_num_frames(source)
    step = source.get_play_length() / frames
    hips = [pose.get_bone_pose(pose.get_anim_pose_at_time(source, i * step, unreal.AnimPoseEvaluationOptions()), "pelvis", unreal.AnimPoseSpaces.LOCAL)
            for i in range(frames + 1)]
    copy.controller.set_bone_track_keys("pelvis", [unreal.Vector(0.0, 0.0, h.translation.z) for h in hips], [h.rotation for h in hips], [h.scale3d for h in hips])
    boss2._save(copy)


def build_montages():
    lib, out = unreal.AnimationLibrary, {}
    for name, (source, spans, blend_in, blend_out, holds) in MONTAGES.items():
        sequence = unreal.load_asset(source)
        length = lib.get_sequence_length(sequence)
        montage, at = boss2.cut_montage(montage_path(name), sequence, [(a, length if b is None else b, rate) for a, b, rate in spans])
        for prop, seconds in (("blend_in", blend_in), ("blend_out", blend_out)):
            blend = montage.get_editor_property(prop)
            blend.set_editor_property("blend_time", seconds)
            montage.set_editor_property(prop, blend)
        montage.set_editor_property("enable_auto_blend_out", not holds)
        if name == "Attack":
            _strike(montage)
        boss2._save(montage)
        out[name] = round(at, 3)
    return out


def _strike(montage):
    """The rising attack's notifies: the uppercut's hit window with a sphere around the body, its sound and its trail."""
    lib = unreal.AnimationLibrary
    lib.add_animation_notify_track(montage, "Ass")
    start, end = ATTACK_HITS
    for event in lib.get_animation_notify_events(unreal.load_asset("/Game/Anims/Upper2_Montage")):
        state, notify = event.get_editor_property("notify_state_class"), event.get_editor_property("notify")
        if isinstance(state, unreal.AssHitboxNotifyState):
            new = lib.add_animation_notify_state_event(montage, "Ass", start, end - start, state.get_class())
            boxes = [box.copy() for box in state.get_editor_property("hitboxes")]
            around = boxes[0].copy()
            around.set_editor_property("bone_names", [])  # the character itself
            around.set_editor_property("hitbox_transform", unreal.Transform())
            around.set_editor_property("sphere_radius", ATTACK_RADIUS)
            new.set_editor_property("hitboxes", boxes + [around])
            new.set_editor_property("num_hits", state.get_editor_property("num_hits"))
            # one hit each: the window is shorter than the time between two
            new.set_editor_property("hit_cooldown", 1.0)
        elif isinstance(state, unreal.AssSlashNotifyState):
            new = lib.add_animation_notify_state_event(montage, "Ass", start, end - start, state.get_class())
            for prop in ("slash_location", "socket_name", "scale"):
                new.set_editor_property(prop, state.get_editor_property(prop))
        elif isinstance(notify, unreal.AssCharacterSoundNotify):
            new = lib.add_animation_notify_event(montage, "Ass", start, notify.get_class())
            new.set_editor_property("woosh_type", notify.get_editor_property("woosh_type"))
    if not unreal.AssImportLibrary.set_montage_sections(montage, ["Default", "Active", "Recovery"], [0.0, start, end]):
        raise RuntimeError("the rising attack's sections weren't set")


def _write(folder, entries):
    written, errors = unreal.AssTemplateJson.import_templates(json.dumps(entries), folder, True)
    if errors or len(written) != len(entries):
        raise RuntimeError(f"templates: {list(errors)}")
    for template in written:
        boss2._save(template)
    return [t.get_path_name() for t in written]


def _dash(angle=0.0, **changes):
    return dict(boss2._definition(boss2._imported("DodgeLeft"))["Definition"]["dashes"][0], angle=angle, **changes)


def build_rising_moves():
    """The two ways up. They start only on the floor; the component starts them, keeps the character out of reach while they
    run and holds back every other move, so they need no immunity, no blocked tags and no cooldown of their own."""
    attack = boss2._definition("/Game/Abilities/AT_Abilities_Upper")
    d = attack["Definition"]
    d.update(selfEffects=[], conditionalEffects=[], cancel=dict(), dashes=[_dash(movement="Launch", launchVelocity=dict(x=0.0, y=0.0, z=ATTACK_HOP), bZOverride=True)])
    d["steps"][0]["montage"] = unreal.load_asset(montage_path("Attack")).get_path_name()
    d["tags"].update(identity=dict(gameplayTags=[]), blocked=dict(gameplayTags=[]), required=ON_THE_FLOOR)
    d["feel"]["hitPause"] = 0.12
    payload = d["payloads"][0]
    payload["damage"]["magnitude"] = ATTACK_DAMAGE
    payload["launch"]["bEnabled"] = False  # the knockdown's own throw, which sends each one away from the attacker
    payload["poise"] = dict(boss2.KNOCKS_DOWN)
    d["presentation"].update(displayName="Rising Uppercut", description="Gets up from the floor and knocks down everyone around", icon="None")

    roll = boss2._definition(boss2._imported("DodgeLeft"))
    d = roll["Definition"]
    d["dashes"] = [_dash(angle=180.0, distance=ROLL_DISTANCE, duration=ROLL_TIME)]  # backwards: the component turns his back to its way
    d["selfEffects"] = [e for e in d["selfEffects"] if "startEvent" not in e or e["end"] != "Window"]
    d["steps"][0]["montage"] = unreal.load_asset(montage_path("Roll")).get_path_name()
    d["tags"].update(identity=dict(gameplayTags=[]), blocked=dict(gameplayTags=[]), required=ON_THE_FLOOR)
    d["presentation"].update(displayName="Rising Roll", description="Gets up from the floor rolling away", icon="None")
    return _write(FOLDER, [dict(Name=name, SchemaVersion=e["SchemaVersion"], Definition=e["Definition"])
                           for name, e in (("AT_Rise_Attack", attack), ("AT_Rise_Roll", roll))])


def mark_moves():
    """The game's moves that knock down and that reach the floor, by their payloads."""
    out = []
    for path in sorted({*KNOCKDOWN_MOVES, *FLOOR_HITS}):
        entry = boss2._definition(path)
        d = entry["Definition"]
        for payload in d["payloads"]:
            if path in KNOCKDOWN_MOVES:
                payload["poise"] = dict(boss2.KNOCKS_DOWN)
        if path in FLOOR_HITS:
            standing = dict(d["payloads"][0], layers=dict(gameplayTags=[]))
            d["payloads"] = [standing, dict(standing, name="Floor", layers=ON_THE_FLOOR)]
            # from the window's start, on its user
            d["hits"] = [dict(step=0, event=dict(tagName="Ass.Notify.Hit.Start"), origin="Actor", bAttachedToUser=True, payload="Floor", **FLOOR_HITS[path])]
        folder, name = path.rsplit("/", 1)
        out += _write(folder, [dict(Name=name, SchemaVersion=entry["SchemaVersion"], Definition=entry["Definition"])])
    return out


def build_rules():
    """Poise at 0 is a stagger, which the component ends when the character is up again: Stagger Time is only a cap."""
    rules = unreal.load_asset(RULES)
    rules.set_editor_property("poise_break", unreal.AssPoiseBreak.STAGGER)
    rules.set_editor_property("stagger_time", 30.0)
    rules.set_editor_property("stun_immunity_effect", None)
    boss2._save(rules)


def build_characters():
    """Poise and the falls on the player and the enemies' base; the bosses' Poise is set again after it, as they inherit it."""
    for path, poise in MAX_POISE.items():
        cdo = boss2._cdo(path)
        if path in AIR_HIT_TIME:
            knockdown = cdo.get_editor_property("knockdown")
            for prop, name in (("fall_montage", "Fall"), ("land_montage", "Land"), ("get_up_montage", "GetUp")):
                knockdown.set_editor_property(prop, unreal.load_asset(montage_path(name)))
            knockdown.set_editor_property("land_sound", unreal.load_asset(LAND_SOUND))
            knockdown.set_editor_property("air_hit_time", AIR_HIT_TIME[path])
            if path in DOWN_TIME:
                knockdown.set_editor_property("max_down_time", DOWN_TIME[path])
            if path.endswith("BP_Char"):
                for prop, name in (("rising_attack", "AT_Rise_Attack"), ("rising_roll", "AT_Rise_Roll")):
                    knockdown.set_editor_property(prop, unreal.load_asset(f"{FOLDER}/{name}"))
        cdo.set_editor_property("max_poise", poise)
        unreal.BlueprintEditorLibrary.compile_blueprint(unreal.load_asset(path))
        boss2._save(unreal.load_asset(path))


def characters():
    """Every character's Poise and falls, as the assets have them now."""
    out = {}
    for data in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path(CHARS, recursive=True):
        if str(data.asset_class_path.asset_name) != "Blueprint" or not str(data.asset_name).startswith("BP_"):
            continue
        cdo = boss2._cdo(str(data.package_name))
        if isinstance(cdo, unreal.MyCharacter):
            k = cdo.get_editor_property("knockdown")
            named = [k.get_editor_property(p) for p in ("fall_montage", "land_montage", "get_up_montage", "rising_attack", "rising_roll")]
            out[str(data.asset_name)] = dict(poise=cdo.get_editor_property("max_poise"), air=k.get_editor_property("air_hit_time"), down=k.get_editor_property("max_down_time"),
                                             has=[a.get_name() if a else None for a in named])
    return out


def build():
    build_uppercut()
    out = dict(montages=build_montages(), rising=build_rising_moves(), marked=mark_moves())
    build_rules()
    build_characters()
    out["characters"] = characters()
    return out
