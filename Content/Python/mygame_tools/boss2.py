"""MyGame's second boss, the floor 2 boss: a hunter who turns into a beast. Run `build()` in the editor to write its
assets again; the assets are committed, this script is how they were made.

The fight is the first example of Terra Arcana's Docs/BossAIPlan.md ("Example fights"), written for MyGame's bodies,
moves and room: a hunter who mixes strings with quick sidesteps and shoots the player out of their attacks and their
retreats; below 75% health his strings turn into wide sweeps; below 50% (or once the music box has played three times
on his floor) he turns into a beast, with no gun, faster on his feet and in his swings, all claws and lunges. Each
change starts with a charge-up that hits nothing and that a hit can stop. Stunned again and again, he breaks out with a
move of its own (Escape): the player's lesson is one combo, then out. Its pattern is `patterns.boss2()`.

Its ten moves, each made from a template (BASES) with the changes listed in MOVES, so a fix to the borrowed
definition can be carried over by building again. Two stand on the game's own animations; eight on the abilities of
Ass's Mixamo set, imported into /Game/Abilities/Imported (MIGRATION.md):

  slot  move       made from                   what it is
  40    Swipe      Boss1's punches             the string's jab, right then left
  41    Heavy      the player's kick           the string's finisher: it commits, and sends the player flying
  42    Sweep      Ass_SpinSwing               the wide swing of the second phase: a step in, one turn, one hit
  43    Shot       Ass_GunShot                 a quick draw and a spread of five short-lived pellets that stagger
  44/45 Step       Ass_DodgeLeft / Right       a quick step round its target, to its left or right
  46    PowerUp    Ass_Roar                    the charge-up of a phase change: it hits nothing, and a stun stops it
  47    Claw       Ass_ClawSwipe               the beast's swipes
  48    Lunge      Ass_Pounce                  the beast's pounce: a leap of LUNGE_DISTANCE onto its target, one hit;
                                               no stun stops it in the air
  49    Escape     Ass_SpinSwing               the way out of a stun lock: a fast spin that starts in a stun, stun immune

An imported ability brings the library's starting values. What this boss changes:
- Its timing. The Mixamo animations take 2.5 to 5.4 s, so a move plays its own montage of the imported sequence
  (AM_Boss2_<Move>), cut into spans that each play at their own rate (CUTS), as the game's own montages are made. The
  imported montage's hit window and events are copied onto it at the times those spans give. The steps play the
  imported montage as it is, faster (STEP_SPEED).
- Its rules (RULES): the payload, hit sound and particles, identity tags and hit pause of the game's move it replaces,
  so a hit feels and sounds like this game's.
- Not carried over: what the replaced moves' montages played by notify. The claw, pounce and sweep have no swing sound
  and no slash trail, and the shot and the charge-up no sound, until someone picks them.
The beast's run is Ass_BeastRun, in this boss's own animation Blueprint and blend space (build_locomotion).
"""
import json

import unreal

FOLDER = "/Game/Blueprints/Chars/Boss2"
BOSS1 = "/Game/Blueprints/Chars/Boss1"
WIZARD = "/Game/Blueprints/Chars/EWizard"
ABILITIES = "/Game/Abilities"
IMPORTED = "/Game/Abilities/Imported"
# BP_Boss2's body: its mesh's scale (a little leaner than Boss1's 1.1, 1.1, 1.3), which its moves are made on
MESH_SCALE = (1.05, 1.05, 1.2)
BODY_COLOR = (0.06, 0.17, 0.2)
MAX_HEALTH = 500.0
WALK_SPEED = 330.0
# the beast's phase effect: its move speed and its attack speed, times these
BEAST_SPEED, BEAST_ATTACK_SPEED = 1.35, 1.3
# his stuns in a row (Ass.Status.StunsInARow, which his pattern reads: B2's escape) start over once he has been free of
# stun this long. The player's three punches push him out of reach, and the step back in leaves him free for 0.7 to 1.3 s
MAX_STUN_GAP = 1.25
# how long a change of phase's charge-up takes (PowerUp's spans in CUTS add up to it)
CHARGE_SECONDS = 1.6
# the pounce's leap, the step the sweep takes into its swing (the swing alone reaches an arm's length), and the steps'
# dash: how far, and (the steps) at what angle from its facing and how much faster than the imported dodge plays
LUNGE_DISTANCE = 420.0
SWEEP_DISTANCE = 160.0
ESCAPE_DISTANCE = 80.0
STEP_DISTANCE, STEP_ANGLE, STEP_SPEED = 150.0, 50.0, 1.3
# his locomotion: the shared blend space's samples sit at the same speeds (its top, the sprint, at LOCO_SPRINT), and
# the beast's run is the pose from LOCO_TOP up, which only the beast reaches (WALK_SPEED times BEAST_SPEED is 445);
# the blend space's forward grid has a point every LOCO_GRID cm/s
LOCO = ("/Game/Anims/ABP_CharAnim", "/Game/Anims/BS_LocoStrafe1")
LOCO_SPRINT, LOCO_TOP, LOCO_GRID = 400.0, 440.0, 40.0

SLOTS = dict(Swipe=40, Heavy=41, Sweep=42, Shot=43, StepLeft=44, StepRight=45, PowerUp=46, Claw=47, Lunge=48, Escape=49)


def _imported(name):
    return f"{IMPORTED}/Ass_{name}/Ass_{name}"


BASES = dict(Swipe=f"{BOSS1}/AT_Boss1_BossPunches", Heavy=f"{ABILITIES}/AT_Abilities_Kick", Sweep=_imported("SpinSwing"),
             Shot=_imported("GunShot"), StepLeft=_imported("DodgeLeft"), StepRight=_imported("DodgeRight"), PowerUp=_imported("Roar"),
             Claw=_imported("ClawSwipe"), Lunge=_imported("Pounce"), Escape=_imported("SpinSwing"))
# the game's move whose payload, sounds, identity tags and hit pause an imported move keeps
RULES = dict(Sweep=f"{ABILITIES}/AT_Abilities_Tat", Shot=f"{ABILITIES}/AT_Abilities_Cast", Claw=f"{ABILITIES}/AT_Abilities_BasicPunches",
             Lunge=f"{ABILITIES}/AT_Abilities_PunchRun", Escape=f"{ABILITIES}/AT_Abilities_Tat")
# A move's own montage: spans of its imported sequence (from, to, rate), in the sequence's seconds; None is its end. The
# wind-up plays fast, the strike as animated, the recovery fast again. The charge-up is the roar's rearing back, its
# thrust forward and the first of its hold, and stops there.
CUTS = dict(
    Claw=[(0.0, 1.15, 2.2), (1.15, 1.45, 1.0), (1.45, None, 2.0)],      # the swipe lands 0.55 s in (0.43 as the beast)
    Lunge=[(0.0, 0.567, 2.0), (0.567, 1.75, 1.0), (1.75, None, 2.5)],   # take-off at 0.28 s, 0.95 s in the air, the slam
    Sweep=[(0.0, 0.8, 1.8), (0.8, 1.35, 1.0), (1.35, None, 2.5)],       # the swing from 0.49 to 0.86 s
    Shot=[(0.0, 1.1, 4.5), (1.1, 1.5, 1.0), (1.5, None, 2.0)],          # the shot 0.29 s in: it answers a punch
    Escape=[(0.0, 0.8, 3.0), (0.8, 1.35, 1.0), (1.35, None, 2.0)],      # the sweep's swing, sooner: from 0.35 s
    PowerUp=[(0.5, 1.3, 2.0), (1.3, 1.9, 1.0), (1.9, 2.7, 4.0 / 3.0)],
)
# a move no stun stops from this time of its sequence until its hit window is over (_stun_immune's window): the pounce from
# its take-off. The leap is the animation's: his body stays on the floor, in reach of a punch, all the way
IMMUNE_FROM = dict(Lunge=0.567)
IMMUNE_WINDOW = "Ass.Window.Immune"
PELLET = "/Game/Blueprints/Chars/BP_Projectile.BP_Projectile_C"
# the shot: its pellets' yaw from the facing, how fast they fly and for how long (9 m)
PELLET_ANGLES = (-20.0, -10.0, 0.0, 10.0, 20.0)
PELLET_SPEED, PELLET_LIFE = 1500.0, 0.6
# his pellets start where this bone is as the shot fires (his Spawn Arrow is put there), not in front of his middle as a
# cast's do
SHOT_BONE = "hand_r"


def montage_path(move):
    return f"{FOLDER}/AM_Boss2_{move}"


def _sequence(move):
    """The imported sequence a move's montage is cut from: the one its imported montage plays."""
    name = BASES[move].rsplit("/", 1)[1]
    return unreal.load_asset(f"{IMPORTED}/Ass_Mixamo/{name}")


def _spans(move):
    length = unreal.AnimationLibrary.get_sequence_length(_sequence(move))
    return [(a, length if b is None else b, rate) for a, b, rate in CUTS[move]]


def cut_time(move, seconds):
    """Where a time of the imported sequence falls in the move's own montage; a move with no cuts plays it as it is."""
    if move not in CUTS:
        return seconds
    at = 0.0
    for a, b, rate in _spans(move):
        if a - 1e-4 <= seconds <= b + 1e-4:
            return at + (seconds - a) / rate
        at += (b - a) / rate
    raise RuntimeError(f"{move}: {seconds:.3f} s of its sequence is outside its cuts")


# a payload's Poise part that takes all there is: the hit knocks down whoever can be (issue #52, knockdown.py)
KNOCKS_DOWN = dict(bEnabled=True, bHasAmount=True, amount=1000.0)


def _hit(d, damage, stun, push, launch=None):
    """The move's one payload: its damage, stun time, push and launch. One that launches knocks down."""
    p = d["payloads"][0]
    p["damage"]["magnitude"] = damage
    p["stun"].update(bEnabled=True, bHasTime=True, time=stun)
    p["push"].update(bEnabled=True, vector=dict(x=push, y=0.0, z=0.0))
    p["launch"].update(bEnabled=launch is not None, velocity=dict(x=launch[0] if launch else 0.0, y=0.0, z=launch[1] if launch else 0.0))
    p["poise"] = dict(KNOCKS_DOWN) if launch else dict(bEnabled=False, bHasAmount=False, amount=0.0)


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
    _hit(d, 12.0, 0.5, 300.0)  # one hit as it turns (the spin kick it replaces landed up to five of 5)
    # he steps in as he winds up, and arrives as the swing starts: a dash in the form of the imported dodge's
    dash = dict(_definition(_imported("DodgeLeft"))["Definition"]["dashes"][0])
    dash.update(distance=SWEEP_DISTANCE, angle=0.0, duration=cut_time("Sweep", 0.883))
    d["dashes"] = [dash]


def _shot(d):
    _hit(d, 3.0, 0.5, 250.0)  # a pellet: five land point blank, three within 3 m, one beyond
    pellet = d["hits"][0]
    pellet.update(speed=PELLET_SPEED, lifespan=PELLET_LIFE, radius=30.0, projectileClass=PELLET)
    d["hits"] = [dict(pellet, angle=angle) for angle in PELLET_ANGLES]
    # he turns to his target as he draws, and looks for no other: the imported shot's turn lock goes, its move lock stays
    d["facing"].update(bUpdateRotationFromController=True, bResetTarget=False, bAcquireNewTarget=False, bLockRotationToTarget=True,
                       targetLockObjectTypes=[])
    d["selfEffects"] = [e for e in d["selfEffects"] if "TurnLock" not in e["effect"]["effectClass"]]
    d["tags"]["identity"]["gameplayTags"] = [dict(tagName="activate.groundattack")]
    d["presentation"].update(displayName="", description="")


def _step(angle):
    def change(d):
        _speed(d, STEP_SPEED)
        d["dashes"][0].update(distance=STEP_DISTANCE, angle=angle)
        d["cancel"]["tagsICanCancel"]["gameplayTags"] = []  # it cuts no move of his own: only when his pattern says
        # as the game's dash: no step while stepping
        d["tags"]["blocked"]["gameplayTags"] = d["tags"]["blocked"]["gameplayTags"] + [dict(tagName="activate.move")]
        d["tags"]["ownedWhileActive"]["gameplayTags"] = d["tags"]["ownedWhileActive"]["gameplayTags"] + [dict(tagName="activate.move")]
    return change


def _power_up(d):
    pass  # the roar as imported (no hit, in place), on this boss's cut of it


def _claw(d):
    _hit(d, 7.0, 0.25, 200.0)


def _stun_immune(d, seconds=None):
    """GE_StunImmune on him, with its red glow: for this long from the move's start, or, with none, for the move's
    IMMUNE_WINDOW, which keeps the montage's pace when he attacks faster."""
    immune = next(e for e in _definition(f"{BOSS1}/AT_Boss1_BossSelfDebuff")["Definition"]["selfEffects"]
                  if "GE_StunImmune" in e["effect"]["effectClass"])
    immune["effect"]["magnitudes"][0]["magnitude"] = -1.0 if seconds is None else seconds  # -1: until it's taken off
    if seconds is None:
        immune.update(end="Window", startEvent=dict(tagName=IMMUNE_WINDOW))
    d["selfEffects"] = d["selfEffects"] + [immune]


def _lunge(d):
    _hit(d, 14.0, 0.4, 600.0)
    dash = d["dashes"][0]
    # the leap covers LUNGE_DISTANCE straight ahead while the cut plays the animation's time in the air
    took_off = cut_time("Lunge", 0.567)
    dash.update(distance=LUNGE_DISTANCE, angle=0.0, duration=cut_time("Lunge", 0.567 + dash["duration"]) - took_off)
    _stun_immune(d)


def _escape(d):
    """The way out of a stun lock: it starts in a stun, no stun stops it until its swing is over, and it sends the player
    flying. Its recovery is open: a player who got out of its way may hit him then."""
    _hit(d, 20.0, 0.35, 2000.0, launch=(700.0, 300.0))
    dash = dict(_definition(_imported("DodgeLeft"))["Definition"]["dashes"][0])
    dash.update(distance=ESCAPE_DISTANCE, angle=0.0, duration=cut_time("Escape", 0.883))
    d["dashes"] = [dash]
    # not in a launch: he answers once he has landed
    d["tags"]["blocked"]["gameplayTags"] = [dict(tagName="Ass.Status.Airborne")]
    _stun_immune(d, cut_time("Escape", 1.35))


MOVES = dict(Swipe=_swipe, Heavy=_heavy, Sweep=_sweep, Shot=_shot, StepLeft=_step(-STEP_ANGLE), StepRight=_step(STEP_ANGLE),
             PowerUp=_power_up, Claw=_claw, Lunge=_lunge, Escape=_escape)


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


def _definition(path):
    asset = unreal.load_asset(path)
    if not asset:
        raise RuntimeError(f"{path} is missing")
    return json.loads(unreal.AssTemplateJson.export_templates([asset]))[0]


def cut_montage(path, sequence, spans):
    """The montage at path, made or emptied, playing sequence's spans (from, to, rate; in its seconds) one after the
    other in the default slot, with no notifies; a span whose from is after its to plays backwards. Returns it and its
    length."""
    lib, eal, text = unreal.AnimationLibrary, unreal.EditorAssetLibrary, unreal.MyGameEditorLibrary
    if eal.does_asset_exist(path):
        montage = unreal.load_asset(path)
        lib.remove_all_animation_notify_tracks(montage)
        unreal.AssImportLibrary.set_montage_sections(montage, ["Default"], [0.0])
    else:
        factory = unreal.AnimMontageFactory()
        factory.set_editor_property("source_animation", sequence)
        folder, name = path.rsplit("/", 1)
        montage = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.AnimMontage, factory)
    if not montage:
        raise RuntimeError(f"{path} wasn't made")
    # the spans, as the property's text (a segment's start can't be set from Python), then the length they add up to
    segments, at = [], 0.0
    reference = f"/Script/Engine.AnimSequence'{sequence.get_path_name()}'"
    for a, b, rate in spans:
        segments.append(f'(AnimReference="{reference}",StartPos={at:.6f},AnimStartTime={min(a, b):.6f},AnimEndTime={max(a, b):.6f},'
                        f'AnimPlayRate={rate if a < b else -rate:.6f},LoopingCount=1)')
        at += abs(b - a) / rate
    if not (text.set_property_text_for_test(montage, "SlotAnimTracks", f"((AnimTrack=(AnimSegments=({','.join(segments)}))))")
            and text.set_property_text_for_test(montage, "SequenceLength", f"{at:.6f}")):
        raise RuntimeError(f"{path}: its spans didn't import")
    if abs(montage.get_play_length() - at) > 1e-3:
        raise RuntimeError(f"{path} is {montage.get_play_length():.3f} s long, its spans {at:.3f}")
    return montage, at


def build_montages():
    """Each cut move's own montage, AM_Boss2_<Move>: its imported sequence in the spans of CUTS, with the imported
    montage's notifies (its hit window, its events) at the times the spans give, the sections Active and Recovery at the
    window's begin and end, and its blends."""
    lib = unreal.AnimationLibrary
    out = {}
    for move in CUTS:
        source = unreal.load_asset(f"{BASES[move]}_Montage")
        sequence = _sequence(move)
        if not source or not sequence:
            raise RuntimeError(f"{move}: {BASES[move]} isn't imported")
        path = montage_path(move)
        montage, at = cut_montage(path, sequence, _spans(move))
        for prop in ("blend_in", "blend_out", "blend_out_trigger_time"):
            montage.set_editor_property(prop, source.get_editor_property(prop))
        lib.add_animation_notify_track(montage, "Ass")
        placed, window = [], None
        for event in lib.get_animation_notify_events(source):
            t0 = lib.get_anim_notify_event_trigger_time(event)
            t1 = t0 + lib.get_anim_notify_event_duration(event)
            start, end = cut_time(move, t0), cut_time(move, t1)
            state, notify = event.get_editor_property("notify_state_class"), event.get_editor_property("notify")
            if state:
                new = lib.add_animation_notify_state_event(montage, "Ass", start, end - start, state.get_class())
                if isinstance(state, unreal.AssHitboxNotifyState):
                    window = (start, end)
            else:
                new = lib.add_animation_notify_event(montage, "Ass", start, notify.get_class())
            was = state or notify
            for prop in ("hitboxes", "payload", "num_hits", "hit_cooldown", "window", "event"):
                try:
                    new.set_editor_property(prop, was.get_editor_property(prop))
                except Exception:  # noqa: BLE001  (a property of another notify class)
                    pass
            placed.append((was.get_class().get_name(), round(start, 3), round(end, 3)))
        if move in IMMUNE_FROM:
            start, tag = cut_time(move, IMMUNE_FROM[move]), unreal.GameplayTag()
            tag.import_text(f'(TagName="{IMMUNE_WINDOW}")')
            new = lib.add_animation_notify_state_event(montage, "Ass", start, window[1] - start, unreal.AssWindowNotifyState)
            new.set_editor_property("window", tag)
            placed.append((IMMUNE_WINDOW, round(start, 3), round(window[1], 3)))
        if window and not unreal.AssImportLibrary.set_montage_sections(montage, ["Default", "Active", "Recovery"], [0.0, window[0], window[1]]):
            raise RuntimeError(f"{path}: its sections weren't set")
        if move == "PowerUp" and abs(at - CHARGE_SECONDS) > 1e-3:
            raise RuntimeError(f"the charge-up's cuts add up to {at:.3f} s, CHARGE_SECONDS is {CHARGE_SECONDS}")
        _save(montage)
        out[move] = dict(length=round(at, 3), notifies=placed)
    return out


def build_templates():
    """Each move's template: its base's definition, an imported one with this game's rules (RULES) and its own montage
    (CUTS), then the move's changes, made on this boss's body."""
    entries = []
    for move, change in MOVES.items():
        base = _definition(BASES[move])
        d = base["Definition"]
        if move in RULES:
            rules = _definition(RULES[move])["Definition"]
            d["payloads"], d["presentation"] = rules["payloads"], rules["presentation"]
            d["tags"]["identity"] = rules["tags"]["identity"]
            d["feel"]["hitPause"] = rules["feel"]["hitPause"]
        if move in CUTS:
            if len(d["steps"]) != 1:
                raise RuntimeError(f"{move}: {BASES[move]} has {len(d['steps'])} steps, its cut is of one")
            d["steps"][0]["montage"] = unreal.load_asset(montage_path(move)).get_path_name()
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


def build_locomotion():
    """BS_Boss2 and ABP_Boss2: the characters' blend space and animation Blueprint, copied for this boss so that the
    beast runs as a beast and nobody else changes. The Blueprint reads forward speed as a share of its MaxRunSpeed and
    clamps it at 1: here that is LOCO_TOP, the blend space's samples move down to keep their speeds, and Ass_BeastRun
    sits at 1. The hunter tops out at WALK_SPEED, below the sprint's sample, so he never shows it; the beast is at it
    whenever he runs flat out. The forward grid is finer than the shared one (a point every LOCO_GRID cm/s, so that the
    sprint's sample is one), which makes the hunter's mix of walk, run and sprint a little different from the other
    characters' at the same speed."""
    eal, text = unreal.EditorAssetLibrary, unreal.MyGameEditorLibrary
    if WALK_SPEED >= LOCO_SPRINT or WALK_SPEED * BEAST_SPEED < LOCO_TOP or (LOCO_TOP / LOCO_GRID) % 1 or (LOCO_SPRINT / LOCO_GRID) % 1:
        raise RuntimeError("the locomotion's speeds don't fit: the hunter below the sprint, the beast at the top, both on the grid")
    source_class = unreal.load_asset(LOCO[0]).generated_class()
    if abs(float(text.get_property_text_for_test(unreal.get_default_object(source_class), "MaxRunSpeed")) - LOCO_SPRINT) > 0.01:
        raise RuntimeError(f"{LOCO[0]}'s MaxRunSpeed isn't LOCO_SPRINT")
    # the blend space, made from the shared one's samples each time
    space = _duplicate(LOCO[1], f"{FOLDER}/BS_Boss2")
    scale = LOCO_SPRINT / LOCO_TOP
    samples = []
    for sample in unreal.load_asset(LOCO[1]).get_editor_property("sample_data"):
        value = sample.get_editor_property("sample_value")
        new = unreal.BlendSample()
        new.set_editor_property("animation", sample.get_editor_property("animation"))
        new.set_editor_property("sample_value", unreal.Vector(value.x, value.y * scale, value.z))
        samples.append(new)
    # each sideways run again beside the sprint: without them the beast's run would blend in below the top, wherever a
    # fast diagonal falls outside the samples (the blend space takes the nearest edge, and that edge would end at it)
    for sample in list(samples):
        value = sample.get_editor_property("sample_value")
        if abs(abs(value.x) - 1.0) < 1e-4 and abs(value.y) < 1e-4:
            corner = unreal.BlendSample()
            corner.set_editor_property("animation", sample.get_editor_property("animation"))
            corner.set_editor_property("sample_value", unreal.Vector(value.x, scale, 0.0))
            samples.append(corner)
    beast = unreal.BlendSample()
    beast.set_editor_property("animation", unreal.load_asset(f"{IMPORTED}/Ass_Mixamo/Ass_BeastRun"))
    beast.set_editor_property("sample_value", unreal.Vector(0.0, 1.0, 0.0))
    samples.append(beast)
    axes = space.get_editor_property("blend_parameters")
    forward = axes[1]
    if str(forward.get_editor_property("display_name")) != "Forward":
        raise RuntimeError(f"{LOCO[1]}'s second axis is {forward.get_editor_property('display_name')}, not Forward")
    forward.set_editor_property("grid_num", int(round(2.0 * LOCO_TOP / LOCO_GRID)))
    axes[1] = forward
    space.set_editor_property("blend_parameters", axes)
    space.set_editor_property("sample_data", samples)
    # the grid the game reads at run time (an asset from UE4 blends by its grid), made again from the samples
    if not text.resample_blend_space(space):
        raise RuntimeError("BS_Boss2 wasn't resampled")
    points = text.get_property_text_for_test(space, "GridSamples").strip()[1:-1].split("),(")

    def weight(point, index):
        """A grid point's weight of a sample, from its text: Indices[k]=sample, Weights[k]=weight, a zero left out."""
        fields = dict(f.split("=") for f in point.strip("()").split(",") if "=" in f)
        return sum(float(fields.get(f"Weights[{k}]", 0.0)) for k in range(3) if int(fields.get(f"Indices[{k}]", 0)) == index)

    beast_at = [i for i, point in enumerate(points) if weight(point, len(samples) - 1) > 1e-3]
    across, up = axes[0].get_editor_property("grid_num") + 1, forward.get_editor_property("grid_num") + 1
    # the beast's run only in the grid's top row (forward 1), whichever way the grid is ordered
    top_row = [{i for i in range(across * up) if i % up == up - 1}, {i for i in range(across * up) if i // across == up - 1}]
    if len(points) != across * up or not beast_at or not any(set(beast_at) <= row for row in top_row):
        raise RuntimeError(f"BS_Boss2's grid has {len(points)} points, the beast's run at {beast_at}")
    _save(space)
    # the Blueprint: its blend space player re-pointed, its top speed
    path = f"{FOLDER}/ABP_Boss2"
    blueprint = _duplicate(LOCO[0], path)
    players = []

    def walk(graph_path, depth=0):
        graph = unreal.load_object(None, graph_path)
        if not graph or depth > 6:
            return
        for part in text.get_property_text_for_test(graph, "Nodes").strip("()").split(","):
            part = part.strip().strip('"')
            if "'" not in part:
                continue
            node = unreal.load_object(None, part.split("'", 1)[1].rstrip("'"))
            if not node:
                continue
            if "BlendSpacePlayer" in part.split("'", 1)[0]:
                players.append(node)
            for inner in ("EditorStateMachineGraph", "BoundGraph"):
                try:
                    found = text.get_property_text_for_test(node, inner)
                except Exception:  # noqa: BLE001  (a node with no such graph)
                    continue
                if found and "'" in found:
                    walk(found.split("'", 1)[1].rstrip("'"), depth + 1)

    walk(f"{path}.ABP_Boss2:AnimGraph")
    shared, own = f"{LOCO[1]}.{LOCO[1].rsplit('/', 1)[1]}", f"{FOLDER}/BS_Boss2.BS_Boss2"
    for node in players:
        was = text.get_property_text_for_test(node, "Node")
        if shared in was and not text.set_property_text_for_test(node, "Node", was.replace(shared, own)):
            raise RuntimeError(f"{node.get_name()} didn't take {own}")
    now = [text.get_property_text_for_test(node, "Node") for node in players]
    if sum(own in n for n in now) != 1 or any(shared in n for n in now):
        raise RuntimeError(f"{path}: its blend space players are {now}")

    def top():
        cdo = unreal.get_default_object(unreal.load_asset(path).generated_class())
        text.set_property_text_for_test(cdo, "MaxRunSpeed", f"{LOCO_TOP:.6f}")
        return text.get_property_text_for_test(cdo, "MaxRunSpeed")

    top()
    unreal.BlueprintEditorLibrary.compile_blueprint(blueprint)
    speed = top()  # compiling makes a new default object: the same value again, whether or not it kept it
    _save(blueprint)
    return dict(blueprint=path, blend_space=f"{FOLDER}/BS_Boss2", max_run_speed=speed, samples=len(samples),
                grid_points=len(points), beast_run_at=beast_at, forward_grid=forward.get_editor_property("grid_num"))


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


def grants(moves):
    """These moves of his as a character's abilities, on their slots."""
    out = []
    for move in moves:
        grant = unreal.AssAbilityGrant()
        grant.set_editor_property("template", unreal.load_asset(template_path(move)))
        grant.set_editor_property("level", 1)
        grant.set_editor_property("slot_key", SLOTS[move])
        out.append(grant)
    return out


def muzzle(mesh, scale):
    """Where a body's projectiles start (its Spawn Arrow): its gun hand as the shot fires, from the imported sequence's
    pose at that time, for a mesh component of this scale."""
    fires = [unreal.AnimationLibrary.get_anim_notify_event_trigger_time(e)
             for e in unreal.AnimationLibrary.get_animation_notify_events(unreal.load_asset(f"{BASES['Shot']}_Montage"))
             if isinstance(e.get_editor_property("notify"), unreal.AssEventNotify)]
    if len(fires) != 1:
        raise RuntimeError(f"{BASES['Shot']}'s montage has {len(fires)} events, the shot's one is expected")
    sequence = _sequence("Shot")
    frame = int(round(fires[0] * (unreal.AnimationLibrary.get_num_frames(sequence) / unreal.AnimationLibrary.get_sequence_length(sequence))))
    pose = unreal.AnimPoseExtensions.get_anim_pose_at_frame(sequence, frame, unreal.AnimPoseEvaluationOptions())
    hand = unreal.AnimPoseExtensions.get_bone_pose(pose, SHOT_BONE, unreal.AnimPoseSpaces.WORLD).translation
    in_body = unreal.Transform(mesh.get_editor_property("relative_location"), mesh.get_editor_property("relative_rotation"), unreal.Vector(*scale))
    return unreal.MathLibrary.transform_location(in_body, hand)


def build_character():
    """BP_Boss2: Boss1's Blueprint with this boss's body, health, moves and controller."""
    path = f"{FOLDER}/BP_Boss2"
    _duplicate(f"{BOSS1}/BP_Boss1", path)
    cdo = _cdo(path)
    cdo.set_editor_property("abilities", grants(SLOTS))
    cdo.set_editor_property("ai_controller_class", unreal.load_class(None, f"{FOLDER}/BP_AIContBoss2.BP_AIContBoss2_C"))
    cdo.set_editor_property("max_health", MAX_HEALTH)
    cdo.get_editor_property("combat").set_editor_property("max_stun_gap", MAX_STUN_GAP)
    cdo.get_editor_property("spawn_arrow").set_editor_property("relative_location", muzzle(cdo.get_editor_property("mesh"), MESH_SCALE))
    cdo.set_editor_property("body_color", unreal.LinearColor(*BODY_COLOR, 1.0))
    # its slow circling is a walk (Boss1 has none)
    cdo.set_editor_property("walk_buff", unreal.load_class(None, f"{ABILITIES}/GE_Walking.GE_Walking_C"))
    cdo.get_editor_property("mesh").set_editor_property("relative_scale3d", unreal.Vector(*MESH_SCALE))
    cdo.get_editor_property("mesh").set_editor_property("anim_class", unreal.load_class(None, f"{FOLDER}/ABP_Boss2.ABP_Boss2_C"))
    cdo.get_editor_property("character_movement").set_editor_property("max_walk_speed", WALK_SPEED)
    unreal.BlueprintEditorLibrary.compile_blueprint(unreal.load_asset(path))
    _save(unreal.load_asset(path))
    cdo = _cdo(path)
    return dict(path=path, abilities=[(str(g.get_editor_property("template").get_name()), g.get_editor_property("slot_key")) for g in cdo.get_editor_property("abilities")],
                mesh_scale=str(cdo.get_editor_property("mesh").get_editor_property("relative_scale3d")),
                speed=cdo.get_editor_property("character_movement").get_editor_property("max_walk_speed"),
                anim=str(cdo.get_editor_property("mesh").get_editor_property("anim_class").get_name()),
                shoots_from=[round(v) for v in cdo.get_editor_property("spawn_arrow").get_editor_property("relative_location").to_tuple()],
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
    out = dict(montages=build_montages())
    out.update(templates=build_templates(), beast=build_beast_effect(), locomotion=build_locomotion())
    # the pattern before the controller that names it, and the controller before the character that names it
    out["pattern"] = build_pattern()
    out["controller"] = build_controller()
    out["character"] = build_character()
    out["tile"] = build_tile()
    return out
