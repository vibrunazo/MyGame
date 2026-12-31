"""MyGame play-testing hooks exposed through the Unreal MCP (ToolsetRegistry).

The shipped toolsets can inspect but not drive the game; these let agents press
the player's ability inputs and read back the result during PIE. Deliberately
narrow: no arbitrary code or console execution.
"""
import contextlib
import json
import re

import unreal

import toolset_registry
from toolset_registry.registration import Registration

# the plugin's set's attributes MyGame uses (Ass Step 11); Rot Speed is in MyGame's own set
_ATTRIBUTES = ("Health", "MaxHealth", "Mana", "MaxMana", "PhysicalDamage", "Defense", "MoveSpeed", "AttackSpeed", "Poise",
               "MaxPoise")

# set_game_speed: the time dilation tests want, re-applied whenever the game resets it to 1 (after a floor loads)
_speed = {"value": 1.0, "handle": None}


def _speed_tick(delta_seconds):
    world = _pie_world()
    if world and _speed["value"] != 1.0 and unreal.GameplayStatics.get_global_time_dilation(world) == 1.0:
        unreal.GameplayStatics.set_global_time_dilation(world, _speed["value"])


# run_timeline: scripted inputs fired on the game clock and per-frame recording, all inside the editor's tick, so
# scenarios behave the same at any game speed (no MCP round trips between an input and the next frame)
_tl = {"handle": None, "spec": None, "t0": 0.0, "pending": [], "rec": None, "phase": "idle", "result": None}


def _char(path):
    return unreal.find_object(None, path)


def _loose(char):
    """Which of a character's body parts the physics moves: some limbs in a knockdown, all of them once it is dead."""
    mesh = char.get_editor_property("mesh") if char else None
    parts = ("pelvis", "spine_03", "head", "thigh_l", "thigh_r", "upperarm_l", "upperarm_r", "calf_l", "calf_r")
    return [part for part in parts if mesh and mesh.is_simulating_physics(part)]


def _toes(char):
    """The height of a character's lower toe joint in the world: under the floor's, a foot is in the floor."""
    mesh = char.get_editor_property("mesh") if char else None
    return round(min(mesh.get_socket_location(toe).z for toe in ("ball_l", "ball_r")), 1) if mesh else 0.0


def _body(char):
    """Where a character's body is, by its pelvis: once it is dead the physics takes it away from its capsule."""
    at = char.get_editor_property("mesh").get_socket_location("pelvis") if char else unreal.Vector()
    return [round(at.x, 1), round(at.y, 1), round(at.z, 1)]


def _tl_start(world):
    """Starts an armed timeline: the seeds, the recorder and the clock, between two world ticks."""
    sp = _tl["spec"]
    player = _player()
    dummy = _char(sp["dummy"]) if sp.get("dummy") else None
    # the clock counts from the start of the tick just ended, as when the timeline started before it; under a restarted
    # uneven step from its end, where the pattern starts (that tick's own length came from the pattern's earlier phase)
    t0 = unreal.GameplayStatics.get_time_seconds(world)
    if sp.get("step_seed") is None:
        t0 -= unreal.GameplayStatics.get_world_delta_seconds(world)
    _tl.update(spec=sp, t0=t0, phase="run", result=None,
               pending=sorted([list(i) for i in sp["inputs"]], key=lambda i: i[0]),
               rec={"timeline": [], "abilities": set(), "player_tags": set(), "dummy_tags": set(),
                    "player_z": player.get_actor_location().z,
                    "dummy_z": dummy.get_actor_location().z if dummy else 0.0})
    if sp.get("step_seed") is not None:
        # the uneven step in force starts its pattern again here, so the timeline's k-th frame lasts the same every run
        restarted = unreal.AgentPlayToolset.restart_fixed_step_pattern(int(sp["step_seed"]))
        if "error" in restarted:
            raise RuntimeError(restarted)
    if sp.get("seed") is not None:
        MyGameTools.seed_random(int(sp["seed"]))
        _tl["rec"]["seeded"] = True
        # and again at the start of every tick, from the seed and the tick's number (until the timeline ends)
        unreal.MyBlueprintFunctionLibrary.seed_every_tick_for_test(world, int(sp["seed"]))
        # the run's shared stream too (loot draws from it): its current state, not the run's seed
        gi = unreal.GameplayStatics.get_game_instance(world)
        stream = unreal.MyGameEditorLibrary.get_property_text_for_test(gi, "RandomStream")
        unreal.MyGameEditorLibrary.set_property_text_for_test(gi, "RandomStream", re.sub(r"(?<!Initial)Seed=-?\d+", f"Seed={int(sp['seed'])}", stream))
    if sp.get("record"):
        roles = sorted(sp["record"].items(), key=lambda r: (r[0] != "player", r[0]))  # the player ticks first
        actors = [_char(path) for _, path in roles]
        missing = [name for (name, _), a in zip(roles, actors) if not a]
        if missing:
            raise RuntimeError(f"no actor for roles {missing}")
        unreal.MyGameEditorLibrary.start_combat_record(world, [n for n, _ in roles], actors)
        if sp.get("query"):
            unreal.MyGameEditorLibrary.query_combat_record_roles(sp["query"])


def _tl_tick(delta_seconds):
    world = _pie_world()
    if not world or _tl["phase"] in ("idle", "done"):
        return
    if _tl["phase"] == "arm":
        _tl_start(world)
    spec, rec = _tl["spec"], _tl["rec"]
    now = unreal.GameplayStatics.get_time_seconds(world) - _tl["t0"]
    try:
        player = _player()
    except RuntimeError as e:  # the player is gone (a level reload): the timeline ends with the error
        rec.setdefault("errors", []).append(f"{now:.3f} {e}")
        if spec.get("record"):
            rec["record"] = json.loads(unreal.MyGameEditorLibrary.stop_combat_record() or "null")
        _tl["phase"] = "done"
        _tl["result"] = {k: sorted(v) if isinstance(v, set) else v for k, v in rec.items()}
        return
    dummy = _char(spec["dummy"]) if spec.get("dummy") else None
    if _tl["phase"] == "run":
        if spec.get("canary") and rec.get("seeded"):
            # where the global random is drawn between frames: draw once and reseed with the draw, so two runs part at
            # the first frame whose draws differed
            ai = unreal.MyBlueprintFunctionLibrary.get_ai_random_seed_for_test()
            v = unreal.MathLibrary.random_integer(1 << 30)
            unreal.MyBlueprintFunctionLibrary.seed_random_for_test(v)  # both streams
            rec.setdefault("canary", []).append([now, v, ai])
        if spec.get("bounds"):
            # a box the player is kept inside, like a wall (enemies' knockbacks can carry it out of a room)
            x0, x1, y0, y1 = spec["bounds"]
            loc = player.get_actor_location()
            cx, cy = min(max(loc.x, x0), x1), min(max(loc.y, y0), y1)
            if (cx, cy) != (loc.x, loc.y):
                player.set_actor_location(unreal.Vector(cx, cy, loc.z), False, True)
        # at most one input per frame, so two inputs never land as one simultaneous press
        if _tl["pending"] and _tl["pending"][0][0] <= now:
            _, kind, hook, kwargs = (_tl["pending"].pop(0) + [None, None])[:4]
            if kind == "call":
                try:
                    answer = getattr(MyGameTools, hook)(**(kwargs or {}))
                except Exception as e:  # the scenario didn't do what it says: the result carries it
                    rec.setdefault("errors", []).append(f"{now:.3f} {hook}: {e}")
                else:
                    # a hook's own exception doesn't reach here: the tool wrapper turns it into a script error (in the
                    # log) and the call answers an empty string, where every hook answers JSON
                    if not answer:
                        rec.setdefault("errors", []).append(f"{now:.3f} {hook}: it raised (the log has its script error)")
        anim = player.get_editor_property("mesh").get_anim_instance()
        montage = anim.get_current_active_montage() if anim else None
        if montage:
            key = f"{montage.get_name()}:{anim.montage_get_current_section(montage)}"
            if not rec["timeline"] or rec["timeline"][-1] != key:
                rec["timeline"].append(key)
        rec["abilities"].update(player.get_active_abilities_for_test())
        rec["player_tags"].update(t for t in player.get_tags_for_test() if t.startswith(("state.", "status.", "Ass.State.", "Ass.Status.")) and t != "state.combat")
        rec["player_z"] = max(rec["player_z"], player.get_actor_location().z)
        if dummy:
            rec["dummy_tags"].update(t for t in dummy.get_tags_for_test() if t.startswith(("status.", "state.", "Ass.Status.", "Ass.State.")))
            rec["dummy_z"] = max(rec["dummy_z"], dummy.get_actor_location().z)
        if spec.get("trace"):
            # one row per frame: game time, montage section, dummy health, player-dummy distance, the player's time
            # dilation, montage position, x, y, z, and whether its movement is falling
            hp = json.loads(MyGameTools.character_state(spec["dummy"]))["health"] if dummy else 0.0
            gap = (dummy.get_actor_location() - player.get_actor_location()).length() if dummy else 0.0
            pos = anim.montage_get_position(montage) if montage else -1.0
            loc = player.get_actor_location()
            rec.setdefault("trace", []).append([round(now, 4), rec["timeline"][-1] if rec["timeline"] else "", round(hp, 1), round(gap, 1),
                                                round(player.get_editor_property("custom_time_dilation"), 3), round(pos, 3),
                                                round(loc.x, 1), round(loc.y, 1), round(loc.z, 2),
                                                bool(player.get_movement_component().is_falling())])
        for path in spec.get("watch", []):
            # one row per frame per watched character, unrounded: [t, x, y, z, yaw, montage:section, health, loose limbs, lower toe joint, body]
            c = _char(path)
            ca = c.get_editor_property("mesh").get_anim_instance() if c else None
            cm = ca.get_current_active_montage() if ca else None
            l = c.get_actor_location() if c else unreal.Vector()
            rec.setdefault("watch", {}).setdefault(path, []).append(
                [now, l.x, l.y, l.z, c.get_actor_rotation().yaw if c else 0.0,
                 f"{cm.get_name()}:{ca.montage_get_current_section(cm)}" if cm else "",
                 json.loads(MyGameTools.character_state(path))["health"] if c else 0.0, _loose(c), _toes(c), _body(c)])
        if now >= spec["duration"]:
            _tl["phase"], _tl["settle_from"] = "settle", now
    elif _tl["phase"] == "settle":
        # the outcome is read once the player's abilities have ended (the move is over, however long the frames
        # delayed it), and a combo window must close with the attack; a fixed settle waits its full length
        settled = not spec.get("settle_fixed") and not player.get_active_abilities_for_test()
        if settled or now - _tl["settle_from"] >= spec.get("settle", 3.0):
            rec["end_player"] = json.loads(MyGameTools.pie_player_state())
            rec["end_dummy"] = json.loads(MyGameTools.character_state(spec["dummy"])) if dummy else None
            rec["lingering"] = sorted(t for t in player.get_tags_for_test() if t.startswith(("combo.", "Ass.Combo.")))
            if spec.get("seed") is not None:
                unreal.MyBlueprintFunctionLibrary.seed_every_tick_for_test(world, -1)
            if spec.get("record"):
                rec["record"] = json.loads(unreal.MyGameEditorLibrary.stop_combat_record() or "null")
            _tl["phase"] = "done"
            _tl["result"] = {k: sorted(v) if isinstance(v, set) else v for k, v in rec.items()}


# camera_record: samples taken every editor tick while recording (one per PIE frame)
_cam_rec = {"handle": None, "samples": [], "t0": 0.0}


def _cam_sample(delta_seconds):
    world = _pie_world()
    if not world:
        return
    pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
    cams = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.load_class(None, "/Script/MyGame.RoomCamera"))
    pcm = unreal.GameplayStatics.get_player_camera_manager(world, 0)
    if not pawn or not pcm:
        return
    loc, rot = pcm.get_camera_location(), pcm.get_camera_rotation()
    _cam_rec["samples"].append([round(unreal.GameplayStatics.get_time_seconds(world) - _cam_rec["t0"], 4),
                                *[round(c, 1) for c in (loc.x, loc.y, loc.z)], round(rot.pitch, 2), round(rot.yaw, 2),
                                round(pcm.get_fov_angle(), 2), *[round(c, 1) for c in _vec(pawn.get_actor_location())],
                                round(pawn.get_actor_rotation().yaw, 1), 1 if cams else 0])


def _pie_world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()


def _template_name(grant):
    """A grant's template's asset name (AT_Abilities_Kick), or None."""
    template = grant.get_editor_property("template")
    return template.get_name() if template else None


def _player():
    world = _pie_world()
    if not world:
        raise RuntimeError("PIE is not running")
    char = unreal.GameplayStatics.get_player_character(world, 0)
    if not char:
        raise RuntimeError("PIE has no player character yet")
    return char


def _vec(v: unreal.Vector):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def _inject(action_name, value_type, value):
    """Holds (value = (x, y)) or releases (value = None) /Game/Input/IA_<action_name> through the controller's test hook."""
    action = unreal.load_asset(f"/Game/Input/IA_{action_name}")
    x, y = value or (0.0, 0.0)
    _player().get_controller().inject_test_input(action, unreal.Vector2D(x, y), value is not None)


def _tag(name):
    """A GameplayTag by name."""
    tag = unreal.GameplayTag()
    tag.import_text(f'(TagName="{name}")')
    return tag


def _set_attribute(char, attribute, value):
    """Sets an attribute's base value through the ability system (effects and damage see it): the plugin's set's
    (Ass Step 11), or Rot Speed, MyGame's own."""
    owner = "/Script/MyGame.MyAttributeSet" if attribute == "RotSpeed" else "/Script/AssAttributes.AssAttributeSet"
    attr = unreal.GameplayAttribute()
    attr.import_text(f'(AttributeName="{attribute}",Attribute={owner}:{attribute},AttributeOwner=None)')
    char.set_attribute_base_for_test(attr, value)


def _set_senses(char, controller, enabled):
    """Switches an AI's sight (AI Perception on its controller) on or off."""
    perception = controller.get_ai_perception_component() if controller else None
    if perception:
        perception.set_sense_enabled(unreal.AISense_Sight, enabled)


def _pawn_response(char):
    """The capsule's collision response to the Pawn channel (Block / Overlap / Ignore)."""
    capsule = char.get_editor_property("capsule_component")
    return str(capsule.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN)).split(".")[-1].rstrip(">").split(":")[0]


# the touch buttons by name: a slot of the action bar, or the pause button (which has none)
_TOUCH_SLOTS = {"Punch": unreal.Input.PUNCH, "Kick": unreal.Input.KICK, "Cast": unreal.Input.CAST, "Jump": unreal.Input.JUMP,
                "Dash": unreal.Input.DASH, "SuperPunch": unreal.Input.SUPER_PUNCH, "SuperKick": unreal.Input.SUPER_KICK,
                "SuperCast": unreal.Input.SUPER_CAST, "SuperJump": unreal.Input.SUPER_JUMP, "Pause": unreal.Input.NONE}


@unreal.uclass()
class MyGameTools(unreal.ToolsetDefinition):
    """MyGame play-testing hooks: press the PIE player's ability inputs and read its state."""

    @toolset_registry.tool_call
    @staticmethod
    def touch(finger: int, phase: str, on: str = "", x: float = 0.0, y: float = 0.0) -> str:
        """Puts a finger on the game's screen, moves it or lifts it, through Slate, as a phone's screen does.

        Args:
            finger: 0-9.
            phase: start, move or end.
            on: A touch button by its slot (Punch, SuperKick, Dash, Pause...) or a shown menu's widget by its name
                (ResumeButton); empty for the point x, y.
            x: The point across the screen, 0 (left) to 1; on a touch button, how far right of its center, in 1080ths of
                the screen's height; on a menu's widget, how far right of its center, in widths of it.
            y: The point down the screen, 0 (top) to 1; on a touch button or a widget, how far below its center.

        Returns:
            JSON {"at": [x, y] in the desktop's pixels}.
        """
        world = _pie_world()
        pc = unreal.GameplayStatics.get_player_controller(world, 0)
        if on in _TOUCH_SLOTS:
            point = pc.get_touch_button_for_test(_TOUCH_SLOTS[on])
            if point.x or point.y:
                top, bottom = (pc.get_screen_point_for_test("", unreal.Vector2D(0.0, part)) for part in (0.0, 1.0))
                unit = (bottom.y - top.y) / 1080.0
                point = unreal.Vector2D(point.x + x * unit, point.y + y * unit)
        else:
            point = pc.get_screen_point_for_test(on, unreal.Vector2D(0.5 + x, 0.5 + y) if on else unreal.Vector2D(x, y))
        if on and not (point.x or point.y):
            raise RuntimeError(f"no {on} on the screen")
        pc.touch_for_test(finger, point, phase)
        return json.dumps({"at": [round(point.x, 1), round(point.y, 1)]})

    @toolset_registry.tool_call
    @staticmethod
    def volumes(music: float = -1.0, effects: float = -1.0) -> str:
        """The options' volumes, 0 to 1, as the game plays them (what the options saved stays). Optionally sets them.

        Args:
            music: The music's; below 0 it stays.
            effects: The other sounds'; below 0 it stays.

        Returns:
            JSON {"music": volume, "effects": volume}.
        """
        game = unreal.GameplayStatics.get_game_instance(_pie_world())
        options = next(o for o in unreal.ObjectIterator(unreal.VolumeOptions) if o.get_outer() == game)
        kinds = {"music": unreal.VolumeKind.MUSIC, "effects": unreal.VolumeKind.EFFECTS}
        for name, value in (("music", music), ("effects", effects)):
            if value >= 0.0:
                options.set_volume(kinds[name], value)
        return json.dumps({name: round(options.get_volume(kind), 3) for name, kind in kinds.items()})

    @toolset_registry.tool_call
    @staticmethod
    def touch_state() -> str:
        """What the screen offers a player: the device in use, the touch buttons and the action bar.

        Returns:
            JSON {"device": KEYBOARD|GAMEPAD|TOUCH, "buttons": [slots whose touch button shows], "action_bar": bool,
            "paused": bool}.
        """
        world = _pie_world()
        pc = unreal.GameplayStatics.get_player_controller(world, 0)
        points = {name: pc.get_touch_button_for_test(slot) for name, slot in _TOUCH_SLOTS.items()}
        bar = next(w for w in unreal.ObjectIterator(unreal.UserWidget) if w.get_name() == "WBP_ActionBar" and w.get_world() == world)
        return json.dumps({"device": pc.get_device().name, "buttons": [n for n, p in points.items() if p.x or p.y],
                           "action_bar": bar.is_visible(), "paused": unreal.GameplayStatics.is_game_paused(world)})

    @toolset_registry.tool_call
    @staticmethod
    def auto_target(on: str = "") -> str:
        """Whom the player's moves go at (UAutoTargetComponent), and turns that on or off.

        Args:
            on: "on" or "off"; empty changes nothing. Off, a move goes where the player looks.

        Returns:
            JSON {"on": bool, "target": the enemy's path or null, "ring": [x, y, z] of the ring on the floor or null}.
        """
        auto = unreal.GameplayStatics.get_player_controller(_pie_world(), 0).get_editor_property("auto_target")
        if on:
            auto.set_auto_target(on == "on")
        target, ring = auto.get_target(), auto.get_ring_for_test()
        return json.dumps({"on": auto.is_on(), "target": target.get_path_name() if target else None, "ring": _vec(ring) if ring.length() else None})

    @toolset_registry.tool_call
    @staticmethod
    def jump_or_dash(forward: float = 0.0, right: float = 0.0, press: bool = True) -> str:
        """The touch controls' one button for jump and dash: presses it, or only says what it would do.

        Args:
            forward: The stick, away from the camera.
            right: The stick, to the right.
            press: Press it.

        Returns:
            JSON {"does": "dash", "jump", or "jump x y" with the point it is to land at}.
        """
        auto = unreal.GameplayStatics.get_player_controller(_pie_world(), 0).get_editor_property("auto_target")
        held = unreal.Vector2D(forward, right)
        does = auto.describe_jump_or_dash_for_test(held)
        if press:
            auto.press_jump_or_dash_for_test(held)
        return json.dumps({"does": does})

    @toolset_registry.tool_call
    @staticmethod
    def pie_player_state() -> str:
        """Returns the PIE player's location, facing, movement and jump state, and attributes (owned tags: GASToolsets GetActiveTags).

        Returns:
            JSON snapshot of the player character.
        """
        char = _player()
        state = {"actor": char.get_name(), "location": _vec(char.get_actor_location()),
                 "yaw": round(char.get_actor_rotation().yaw, 1),
                 "control_yaw": round(char.get_controller().get_control_rotation().yaw, 1) if char.get_controller() else None,
                 "pawn_collision": _pawn_response(char)}
        movement = char.get_editor_property("character_movement")
        if movement:
            state["can_jump"] = char.can_jump()
            state["jump_count"] = char.get_editor_property("jump_current_count")
            state["movement_mode"] = str(movement.get_editor_property("movement_mode"))
            state["velocity"] = _vec(movement.get_editor_property("velocity"))
        asc = char.get_editor_property("ability_system")
        attributes = char.get_editor_property("attributes") if asc else None
        if attributes:
            state["attributes"] = {
                name: attributes.get_editor_property(name.lower()).get_editor_property("current_value")
                for name in _ATTRIBUTES}
            own = char.get_editor_property("attribute_set_base")
            if own:
                state["attributes"]["RotSpeed"] = own.get_editor_property("rot_speed").get_editor_property("current_value")
        return json.dumps(state)

    @toolset_registry.tool_call
    @staticmethod
    def activate_ability_input(input_index: int) -> str:
        """Activates the player's ability bound to an input slot once, as a key press would.

        Args:
            input_index: EInput value: 0 Punch, 1 Kick, 2 Cast, 3 Jump (+10 Super, +20 Ultra).

        Returns:
            The player's owned tags right after activation, as JSON.
        """
        char = _player()
        char.activate_ability_by_input(input_index)
        return MyGameTools.pie_player_state()

    @toolset_registry.tool_call
    @staticmethod
    def dash_player(forward: float = 0.0, right: float = 0.0) -> str:
        """Makes the PIE player dash, as a double tap would (zero direction keeps the current facing).

        Args:
            forward: Direction along world +X.
            right: Direction along world +Y.

        Returns:
            The player's state right after, as JSON.
        """
        _player().dash(unreal.Vector2D(forward, right))
        return MyGameTools.pie_player_state()

    @toolset_registry.tool_call
    @staticmethod
    def learn_item_abilities(item_asset_path: str) -> str:
        """Gives the PIE player the abilities of a learn item (e.g. "/Game/Blueprints/Items/DA_LearnTat"), as picking it up would.

        Args:
            item_asset_path: A LearnItemDataAsset.

        Returns:
            JSON list of the abilities learned (template and slot key).
        """
        char = _player()
        item = unreal.load_asset(item_asset_path)
        abilities = list(item.get_editor_property("abilities_to_learn"))
        char.learn_abilities(abilities)
        return json.dumps([{"ability": _template_name(a), "slot": a.get_editor_property("slot_key")} for a in abilities])

    @toolset_registry.tool_call
    @staticmethod
    def give_item(item_asset_path: str) -> str:
        """Gives the PIE player an item as picking it up would (e.g. "/Game/Blueprints/Items/DA_ItemFireHands").

        Args:
            item_asset_path: An ItemDataAsset.

        Returns:
            The player's state afterwards, as JSON.
        """
        char = _player()
        char.add_item_to_inventory(unreal.load_asset(item_asset_path))
        return MyGameTools.pie_player_state()

    @toolset_registry.tool_call
    @staticmethod
    def set_input_mods(super_mod: bool, ultra_mod: bool) -> str:
        """Holds or releases the Super (Shift/R1) and Ultra (Ctrl/R2) modifiers on the player controller.

        Args:
            super_mod: Hold the Super modifier.
            ultra_mod: Hold the Ultra modifier.

        Returns:
            The controller's modifier state as JSON.
        """
        controller = _player().get_controller()
        controller.set_super_mod(super_mod)
        controller.set_ultra_mod(ultra_mod)
        return json.dumps({"super": controller.get_super_mod(), "ultra": controller.get_ultra_mod()})

    @toolset_registry.tool_call
    @staticmethod
    def press_input(button: str, pressed: bool) -> str:
        """Presses or releases a player button by injecting its Enhanced Input action, as a real key would.

        Args:
            button: Punch, Kick, Cast, Jump, Super or Ultra.
            pressed: True to press (held until released), False to release.

        Returns:
            The player's state afterwards, as JSON.
        """
        name = {"Super": "SuperMod", "Ultra": "UltraMod"}.get(button, button)
        _inject(name, unreal.InputActionValueType.BOOLEAN, (1.0, 0.0) if pressed else None)
        return MyGameTools.pie_player_state()

    @toolset_registry.tool_call
    @staticmethod
    def move_input(forward: float, right: float) -> str:
        """Holds the move stick (IA_Move and IA_Dash) at a direction until called again; 0, 0 lets go.

        Args:
            forward: -1..1 along world +X.
            right: -1..1 along world +Y.

        Returns:
            The player's state afterwards, as JSON.
        """
        held = (forward, right) if forward or right else None
        # a real key or stick feeds both actions; IA_Dash fires on a double tap
        _inject("Move", unreal.InputActionValueType.AXIS2D, held)
        _inject("Dash", unreal.InputActionValueType.AXIS2D, held)
        return MyGameTools.pie_player_state()

    @toolset_registry.tool_call
    @staticmethod
    def player_anim() -> str:
        """The PIE player's current montage and section, plus its active abilities.

        Returns:
            JSON {"montage", "section", "active"}.
        """
        char = _player()
        anim = char.get_editor_property("mesh").get_anim_instance()
        montage = anim.get_current_active_montage() if anim else None
        state = {"montage": montage.get_name() if montage else None,
                 "section": str(anim.montage_get_current_section(montage)) if montage else None}
        return json.dumps(state)

    @toolset_registry.tool_call
    @staticmethod
    def set_ai_enabled(actor_path: str, enabled: bool, show_player: bool = True) -> str:
        """Freezes or wakes a character's AI (its pattern, AMyAIController::SetPatternRunning), e.g. to use an enemy as a
        still test dummy.

        Args:
            actor_path: Full path of a PIE character.
            enabled: False freezes its pattern and senses; True wakes them.
            show_player: When enabling, also hand it the player as its target right away (skip seeing).

        Returns:
            JSON {"actor", "ai_running"}.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        controller = char.get_controller()
        if not (controller and isinstance(controller, unreal.MyAIController) and controller.uses_pattern()):
            raise RuntimeError(f"{actor_path} runs no pattern")
        # senses too: seeing the player aggroes the whole room, which wakes frozen enemies
        _set_senses(char, controller, enabled)
        controller.set_pattern_running(enabled)
        if enabled and show_player:  # with senses off while frozen it may never have seen the player
            with contextlib.suppress(Exception):
                char.on_pawn_seen(_player())
        return json.dumps({"actor": char.get_name(), "ai_running": controller.is_pattern_running()})

    @toolset_registry.tool_call
    @staticmethod
    def wake_ai(actor_paths: str) -> str:
        """Restarts several characters' AI in one call, so they wake on the same tick (set_ai_enabled for each, with
        the player handed to each as its target).

        Args:
            actor_paths: JSON list of full PIE character paths, woken in that order.

        Returns:
            JSON list of set_ai_enabled's results.
        """
        paths = json.loads(actor_paths) if isinstance(actor_paths, str) else actor_paths  # a list from a timeline
        return json.dumps([json.loads(MyGameTools.set_ai_enabled(p, True)) for p in paths])

    @toolset_registry.tool_call
    @staticmethod
    def ai_target(actor_path: str, clear: bool = False, set_player: bool = False) -> str:
        """An AI character's target (its pattern's): who it is after. Optionally forgets it first.

        Args:
            actor_path: Full path of a PIE AI character.
            clear: Clear the target (and the character's TargetEnemy) instead of reading it.
            set_player: Make the PIE player its target (the pattern's and TargetEnemy) without waking its AI.

        Returns:
            JSON {"target": actor name or null}.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        controller = char.get_controller()
        if not (controller and isinstance(controller, unreal.MyAIController) and controller.uses_pattern()):
            raise RuntimeError(f"{actor_path} runs no pattern")
        if clear:
            controller.set_pattern_target(None)
            char.set_target_enemy(None)
        if set_player:
            controller.set_pattern_target(_player())
            char.set_target_enemy(_player())
        target = controller.get_pattern_target()
        return json.dumps({"target": target.get_name() if target else None})

    @toolset_registry.tool_call
    @staticmethod
    def check_pattern(pattern_path: str, pawn_blueprint_path: str = "") -> str:
        """The plugin's checks of a pattern asset (MyGameEditorLibrary.CheckPattern): its errors and warnings. Reads assets
        only; PIE need not run.

        Args:
            pattern_path: The pattern asset's package path (/Game/Blueprints/AI/Patterns/PA_Boss2).
            pawn_blueprint_path: The character Blueprint that runs it, whose grants fill its slots; none: slots unchecked.

        Returns:
            JSON ["error: ...", "warning: ...", ...], empty when the pattern is sound.
        """
        pattern = unreal.load_asset(pattern_path)
        if not pattern:
            raise RuntimeError(f"no pattern at {pattern_path}")
        pawn = None
        if pawn_blueprint_path:
            name = pawn_blueprint_path.rsplit("/", 1)[1]
            pawn = unreal.load_class(None, f"{pawn_blueprint_path}.{name}_C")
        return json.dumps([str(f) for f in unreal.MyGameEditorLibrary.check_pattern(pattern, pawn)])

    @toolset_registry.tool_call
    @staticmethod
    def pattern_state(actor_path: str, log_from: int = 0) -> str:
        """Where an AI character's pattern is, and what it announced since it started (UMyPatternDriver::GetLog).

        Args:
            actor_path: Full path of a PIE AI character.
            log_from: The log's lines from this one on (the log keeps its last 512).

        Returns:
            JSON {"phase": its index or -1, "where": the driver's description, "log": ["<seconds> <Phase|Tactic|Combo|Command>
            <name> [<why>]", ...], "lines": how many lines the log holds}.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        controller = char.get_controller()
        if not (controller and isinstance(controller, unreal.MyAIController) and controller.uses_pattern()):
            raise RuntimeError(f"{actor_path} runs no pattern")
        log = [str(line) for line in controller.get_pattern_log_for_test()]
        return json.dumps({"phase": controller.get_pattern_phase(), "where": str(controller.describe_pattern_for_test()),
                           "log": log[int(log_from):], "lines": len(log)})

    @toolset_registry.tool_call
    @staticmethod
    def ai_move(actor_path: str, stop: bool = False) -> str:
        """An AI character's path following: its status, and optionally a stop from outside its pattern's mover (as an
        abort the mover didn't ask for: the case that left a chase standing before AbilityStrategySystem 0.19).

        Args:
            actor_path: Full path of a PIE AI character.
            stop: Stop its path following first (AIController.StopMovement).

        Returns:
            JSON {"status": "Idle" | "Waiting" | "Paused" | "Moving", "speed": its velocity's length}.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        controller = char.get_controller()
        if not isinstance(controller, unreal.AIController):
            raise RuntimeError(f"{actor_path} has no AI controller")
        if stop:
            controller.stop_movement()
        status = str(controller.get_move_status()).split(".")[-1].split(":")[0].rstrip(">").strip().capitalize()
        return json.dumps({"status": status, "speed": round(char.get_velocity().length(), 1)})

    @toolset_registry.tool_call
    @staticmethod
    def character_state(actor_path: str) -> str:
        """Location, current montage, health, mana, Poise and knockdown state of any PIE character (owned tags: GASToolsets GetActiveTags).

        Args:
            actor_path: Full path of a PIE character (see list_characters).

        Returns:
            JSON snapshot.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        state = {"actor": char.get_name(), "location": _vec(char.get_actor_location()), "yaw": round(char.get_actor_rotation().yaw, 1)}
        anim = char.get_editor_property("mesh").get_anim_instance()
        montage = anim.get_current_active_montage() if anim else None
        state["montage"] = montage.get_name() if montage else None
        attributes = char.get_editor_property("attributes")
        if attributes:
            state["health"] = attributes.get_editor_property("health").get_editor_property("current_value")
            state["mana"] = attributes.get_editor_property("mana").get_editor_property("current_value")
            state["defense"] = attributes.get_editor_property("defense").get_editor_property("current_value")
            state["poise"] = attributes.get_editor_property("poise").get_editor_property("current_value")
        state["knockdown"] = char.get_editor_property("knockdown").get_state().name  # NONE, FALLING, DOWN, GETTING_UP
        asc = char.get_editor_property("ability_system")
        return json.dumps(state)

    @toolset_registry.tool_call
    @staticmethod
    def set_character_attribute(actor_path: str, attribute: str, value: float) -> str:
        """Test cheat: sets any PIE character's attribute base value through the ability system.

        Args:
            actor_path: Full path of a PIE character.
            attribute: Attribute name on the plugin's set (e.g. "Health"), or "RotSpeed".
            value: New value.

        Returns:
            The character's state afterwards, as JSON.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        _set_attribute(char, attribute, value)
        return MyGameTools.character_state(actor_path)

    @toolset_registry.tool_call
    @staticmethod
    def refresh_health(actor_path: str) -> str:
        """Runs a character's health-changed handling (health bar, HUD, health-threshold events), e.g. after set_character_attribute.

        Args:
            actor_path: Full path of a PIE character.

        Returns:
            The character's state afterwards, as JSON.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        char.update_health_bar()
        return MyGameTools.character_state(actor_path)

    @toolset_registry.tool_call
    @staticmethod
    def add_fact(tag: str, count: int = 1, clear: bool = False) -> str:
        """Adds to one of this floor's facts (URunSubsystem: what a pattern's World tag conditions count), as the dev
        command MusicBox does for fact.musicbox; or forgets every fact first.

        Args:
            tag: The fact's gameplay tag, e.g. fact.musicbox.
            count: How many to add (0 to only read).
            clear: Forget every fact of the floor first.

        Returns:
            JSON {"tag": tag, "count": the fact's count now}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        if clear:
            unreal.RunSubsystem.clear_facts(world)
        now = unreal.RunSubsystem.add_fact(world, _tag(tag), int(count)) if count else unreal.RunSubsystem.count_fact(world, _tag(tag))
        return json.dumps({"tag": tag, "count": now})

    @toolset_registry.tool_call
    @staticmethod
    def set_player_facing(yaw: float) -> str:
        """Turns the PIE player and its control rotation to a world yaw (0 = +X), as stick input would.

        Args:
            yaw: World yaw in degrees.

        Returns:
            The player's state afterwards, as JSON.
        """
        char = _player()
        rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw)
        char.set_actor_rotation(rot, False)
        char.get_controller().set_control_rotation(rot)
        return MyGameTools.pie_player_state()

    @toolset_registry.tool_call
    @staticmethod
    def effect_buff_ui(effect_class_path: str) -> str:
        """What a gameplay effect's buff bar shows: its UI data component's GetBuffUI() (name, color, icon).

        Args:
            effect_class_path: A GameplayEffect Blueprint class, e.g. "/Game/Abilities/GE_FireDot.GE_FireDot_C".

        Returns:
            JSON {"asset", "name", "description", "color", "icon"}.
        """
        cls = unreal.load_class(None, effect_class_path)
        cdo = unreal.get_default_object(cls)
        comp = next((c for c in cdo.get_editor_property("ge_components") if isinstance(c, unreal.MyGameplayEffectUIData)), None)
        if not comp:
            return json.dumps({"error": "no MyGameplayEffectUIData component"})
        ui = comp.get_buff_ui()
        icon = ui.get_editor_property("icon").get_editor_property("resource_object")
        asset = comp.get_editor_property("buff_ui_asset")
        return json.dumps({"asset": asset.get_path_name() if asset else None, "name": str(ui.get_editor_property("name")),
                           "description": str(ui.get_editor_property("description")), "color": str(ui.get_editor_property("color")),
                           "icon": icon.get_path_name() if icon else None})

    @toolset_registry.tool_call
    @staticmethod
    def activate_ability_template(actor_path: str, template_path: str) -> str:
        """Tries to start a character's grant of a template (as an AI or a trigger would).

        Args:
            actor_path: Full path of a PIE character.
            template_path: e.g. "/Game/Blueprints/Chars/Boss1/AT_Boss1_BossSummon1".

        Returns:
            JSON {"activated": bool}.
        """
        char = unreal.find_object(None, actor_path)
        template = unreal.load_asset(template_path)
        if not char or not template:
            raise RuntimeError("actor or template not found")
        return json.dumps({"activated": char.activate_template_for_test(template)})

    @toolset_registry.tool_call
    @staticmethod
    def level_state() -> str:
        """The generated level as the world sees it: streamed tiles (map, grid coordinate, loaded), walls, doors,
        room masters, enemies per room and the time dilation. Read from actors and streaming levels only, so it
        works whatever builds the level.

        Returns:
            JSON {"tiles", "rooms", "walls", "doors", "tile_masters", "enemies", "props", "time_dilation"}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        builders = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.load_class(None, "/Script/MyGame.FloorBuilder"))
        sx = builders[0].get_editor_property("tile_size_x") if builders else 2000.0
        sy = builders[0].get_editor_property("tile_size_y") if builders else 2000.0
        coord = lambda v: [round(v.x / sx), round(v.y / sy)]
        tiles = []
        for ls in unreal.ObjectIterator(unreal.LevelStreaming):
            if ls.get_world() != world or not ls.get_loaded_level():
                continue  # LevelPersistent also lists every room map as an unloaded sublevel
            # a level instance lives in a unique package (…_LevelInstance_N) but its world keeps the map's name
            tiles.append({"map": ls.get_loaded_level().get_outer().get_name(), "coord": coord(ls.get_editor_property("level_transform").translation),
                          "visible": ls.is_level_visible()})
        actors = lambda path: unreal.GameplayStatics.get_all_actors_of_class(world, unreal.load_class(None, path))
        walls = [{"at": [round(w.get_actor_location().x), round(w.get_actor_location().y)], "doored": w.get_editor_property("is_doored"),
                  "height": w.get_editor_property("height")} for w in actors("/Script/MyGame.Wall")]
        doors = [{"at": [round(d.get_actor_location().x), round(d.get_actor_location().y)],
                  "open": d.get_editor_property("box_collision").get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION,
                  "locked": d.get_editor_property("is_locked")}
                 for d in actors("/Script/MyGame.Door")]
        masters = [{"coord": coord(m.get_actor_location()), "chars": len(m.get_editor_property("chars_to_kill"))}
                   for m in actors("/Script/MyGame.TileMaster")]
        # props per room: mesh name -> instance count, from each room dressing's PCG-spawned instance components
        props = {}
        for d in actors("/Script/MyGame.TileDressing"):
            room = props.setdefault(",".join(map(str, coord(d.get_actor_location()))), {})
            for ism in d.get_components_by_class(unreal.InstancedStaticMeshComponent):
                if ism.static_mesh and ism.get_instance_count():
                    name = ism.static_mesh.get_name()
                    room[name] = room.get(name, 0) + ism.get_instance_count()
        enemies = {}
        for c in actors("/Script/MyGame.MyCharacter"):
            if c.get_editor_property("team") == 1:
                k = ",".join(map(str, coord(c.get_actor_location())))
                enemies[k] = enemies.get(k, 0) + 1
        # rooms: tiles joined with no wall between them, as the floor builder grouped them
        rooms = {}
        if builders:
            for t in tiles:
                r = builders[0].get_room_of_tile(unreal.IntPoint(t["coord"][0], t["coord"][1]))
                rooms.setdefault(r, []).append(t["coord"])
        return json.dumps({"tile_size": [sx, sy], "tiles": tiles, "rooms": sorted(sorted(v) for v in rooms.values()), "walls": walls, "doors": doors, "tile_masters": masters, "enemies": enemies, "props": props,
                           "time_dilation": unreal.GameplayStatics.get_global_time_dilation(world)})

    @toolset_registry.tool_call
    @staticmethod
    def run_state() -> str:
        """The run as the game instance and the PIE world see it: map, floor difficulty, seed, carried health and
        mana, items, and the player's learned abilities and current attributes.

        Returns:
            JSON {"map", "floor", "seed", "gi_health", "gi_mana", "items", "abilities", "player", "input_mode",
            "widgets"}; "player" is null when no player character is possessed (between levels, after death);
            "input_mode" is the controller's last SetInputMode ("Game Only" is the only one real keys and pads reach).
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        gi = unreal.GameplayStatics.get_game_instance(world)
        def prop(name):
            try:
                return gi.get_editor_property(name)
            except Exception:
                return None
        stream = prop("random_stream")
        state = {"map": unreal.GameplayStatics.get_current_level_name(world), "floor": prop("floor_number"),
                 "seed": stream.get_editor_property("initial_seed") if stream else None,
                 "gi_health": prop("health"), "gi_mana": prop("mana"),
                 "items": sorted(i.get_name() for i in prop("inventory") or [] if i), "abilities": None, "player": None}
        pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
        if pawn and hasattr(pawn, "learn_abilities"):  # a MyCharacter, not the spectator pawn shown after the level ends
            state["abilities"] = sorted(f'{_template_name(a)}@{a.get_editor_property("slot_key")}'
                                        for a in pawn.get_editor_property("abilities") if _template_name(a))
            attrs = pawn.get_editor_property("attributes")
            state["player"] = {n: attrs.get_editor_property(n.lower()).get_editor_property("current_value") for n in ("Health", "MaxHealth", "Mana")}
        pc = unreal.GameplayStatics.get_player_controller(world, 0)
        state["input_mode"] = pc.get_input_mode_for_test() if pc and hasattr(pc, "get_input_mode_for_test") else None
        state["widgets"] = sorted({w.get_class().get_name() for w in unreal.ObjectIterator(unreal.UserWidget)
                                   if w.get_world() == world and w.is_in_viewport()})
        return json.dumps(state)

    @toolset_registry.tool_call
    @staticmethod
    def hud_ability_icons(slots: str = "") -> str:
        """The icon texture each HUD ability button shows (WBP_HUD's buttons, set up from the abilities' UI data).

        Args:
            slots: Comma-separated EInput values (default: 0-3 and their Super +10 and Ultra +20 versions).

        Returns:
            JSON {slot: icon texture name or null}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        hud = next((w for w in unreal.ObjectIterator(unreal.UserWidget)
                    if w.get_world() == world and w.get_class().get_name() == "WBP_HUD_C"), None)
        if not hud:
            raise RuntimeError("no HUD")
        out = {}
        for slot in [int(x) for x in slots.split(",") if x.strip()] or [0, 1, 2, 3, 10, 11, 12, 20, 21, 22]:
            button = hud.call_method("GetButtonReffromIndex", (slot,))
            icon = button.get_editor_property("Icon") if button else None
            res = icon.get_editor_property("brush").get_editor_property("resource_object") if icon else None
            out[str(slot)] = res.get_name() if res else None
        return json.dumps(out)

    @toolset_registry.tool_call
    @staticmethod
    def hud_hotkeys(device: str = "") -> str:
        """What each HUD ability button shows under its icon: the gamepad pictures or the keyboard keys.

        Args:
            device: "gamepad" or "keyboard" switches the HUD first (as pressing a pad button or a key would); empty
                leaves it as it is.

        Returns:
            JSON {"gamepad": bool, "buttons": {widget name: {"slot", "shows": "gamepad"|"keys", "keys", "visible"}}}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        pc = unreal.GameplayStatics.get_player_controller(world, 0)
        if device:
            pc.set_using_gamepad_for_test(device == "gamepad")
        out = {}
        for w in unreal.ObjectIterator(unreal.ActionButtonWidget):
            if w.get_world() != world or not w.get_owning_player():
                continue
            switcher = w.get_editor_property("hotkey_switcher")
            text = w.get_editor_property("command_text_widget")
            index = switcher.get_active_widget_index() if switcher else -1
            out[w.get_name()] = {"slot": str(w.get_editor_property("ButtonInput")).split(".")[-1].split(":")[0],
                                 "shows": "keys" if index == 1 else "gamepad" if index == 0 else None,
                                 "keys": str(text.get_text()) if text else None,
                                 "visible": str(w.get_visibility()).split(".")[-1].split(":")[0]}
        return json.dumps({"gamepad": pc.is_using_gamepad(), "buttons": out})

    @toolset_registry.tool_call
    @staticmethod
    def run_action(action: str, floor: int = 0) -> str:
        """Calls the game instance's run flow, as the menu buttons do.

        Args:
            action: start_new_run, next_floor, go_to_floor (the dev command GoToFloor) or quit_to_main_menu.
            floor: go_to_floor's number.

        Returns:
            JSON {"called": action}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        if action not in ("start_new_run", "next_floor", "go_to_floor", "quit_to_main_menu"):
            raise ValueError(f"unknown action {action}")
        getattr(unreal.GameplayStatics.get_game_instance(world), action)(*([floor] if action == "go_to_floor" else []))
        return json.dumps({"called": action})

    @toolset_registry.tool_call
    @staticmethod
    def set_game_speed(speed: float) -> str:
        """Runs PIE `speed` times faster than real time (global time dilation), kept across floor loads, for tests.
        The game should behave the same at any speed.

        Args:
            speed: 1 for real time.

        Returns:
            JSON {"speed": speed}.
        """
        _speed["value"] = float(speed)
        if not _speed["handle"]:
            _speed["handle"] = unreal.register_slate_post_tick_callback(_speed_tick)
        world = _pie_world()
        if world and unreal.GameplayStatics.get_global_time_dilation(world) > 0.0:
            unreal.GameplayStatics.set_global_time_dilation(world, _speed["value"])
        return json.dumps({"speed": speed})

    @toolset_registry.tool_call
    @staticmethod
    def set_max_fps(fps: float) -> str:
        """Caps the frame rate (t.MaxFPS; 0 = uncapped), to test that gameplay doesn't depend on it.

        Args:
            fps: Frames per second, 0 for no cap.

        Returns:
            JSON {"max_fps": fps}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        unreal.SystemLibrary.execute_console_command(world, f"t.MaxFPS {float(fps)}")
        return json.dumps({"max_fps": fps})

    @toolset_registry.tool_call
    @staticmethod
    def start_run(seed: int) -> str:
        """Starts a new run with this seed, as the main menu's New Game does (the floor reloads).

        Args:
            seed: The run's random seed.

        Returns:
            JSON {"seed": seed}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        gi = unreal.GameplayStatics.get_game_instance(world)
        gi.set_editor_property("random_seed", int(seed))
        gi.start_new_run()
        return json.dumps({"seed": seed})

    @toolset_registry.tool_call
    @staticmethod
    def run_timeline(spec: str) -> str:
        """Plays scripted inputs on the game clock and records what happens, frame by frame, inside the editor.
        Poll timeline_result until it's done.

        Args:
            spec: JSON {"dummy": actor path or null, "duration": game seconds, "trace": true for a per-frame trace
                [t, montage section, dummy health, player-dummy distance,
                player time dilation, montage position], "watch": [actor paths] recorded every frame unrounded
                ([t, x, y, z, yaw, montage:section, health, bones the physics moves, lower toe joint, pelvis]), "seed": seed_random's seed, set as the
                timeline starts and again at the start of every tick from the seed and the tick's number
                (SeedEveryTickForTest), and the current state of the run's shared stream, which loot draws from,
                "step_seed": the uneven fixed step in force (PushFixedStep with longFrameEvery) restarts its pattern
                from this seed as the timeline starts, so its frames repeat run to run, "record": {role: actor path} for the strict recorder
                (MyGameEditor's UCombatRecorder: every frame and event of those characters and what they spawn, from
                now until the settle ends; its JSON comes back as "record"), "query": [roles] whose frames also list the
                abilities they could start (the cancel matrix), "settle": max game seconds to wait
                for the player's abilities to end afterwards ("settle_fixed": true waits all of it), "bounds": [x0, x1, y0, y1] a box the player is
                kept inside each tick, like a wall, "inputs": [[t, "call", hook, {kwargs}], ...]}: at game time
                t, calls one of these MyGameTools hooks (press_input, move_input, dash_player, learn_item_abilities,
                give_item, set_character_attribute, set_player_attribute, refresh_health...).

        Returns:
            JSON {"started": true}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        sp = json.loads(spec)
        if sp.get("record"):
            missing = [name for name, path in sp["record"].items() if not _char(path)]
            if missing:
                raise RuntimeError(f"no actor for roles {missing}")
        # armed now, started by the next post-tick: always between two world ticks (this call can come at any point of
        # a frame)
        _tl.update(spec=sp, phase="arm", result=None)
        if not _tl["handle"]:
            _tl["handle"] = unreal.register_slate_post_tick_callback(_tl_tick)
        return json.dumps({"started": True})

    @toolset_registry.tool_call
    @staticmethod
    def timeline_result() -> str:
        """The recording of the last run_timeline.

        Returns:
            JSON {"done": bool, "result": {timeline, abilities, player_tags, dummy_tags, player_z, dummy_z,
            end_player, end_dummy, lingering} once done}.
        """
        return json.dumps({"done": _tl["phase"] == "done", "phase": _tl["phase"], "result": _tl["result"]})

    @toolset_registry.tool_call
    @staticmethod
    def camera_record(action: str) -> str:
        """Records what the game camera does, one sample per frame (the player camera manager's view, so whatever
        drives the camera), with the player's position and facing.

        Args:
            action: "start" (clears earlier samples) or "stop".

        Returns:
            "start": JSON {"recording": true}. "stop": JSON {"columns", "samples"}; each sample is
            [t, cam x, y, z, pitch, yaw, fov, player x, y, z, player yaw, room camera present].
        """
        if action == "start":
            if _cam_rec["handle"]:
                unreal.unregister_slate_post_tick_callback(_cam_rec["handle"])
            world = _pie_world()
            _cam_rec.update(samples=[], t0=unreal.GameplayStatics.get_time_seconds(world) if world else 0.0)
            _cam_rec["handle"] = unreal.register_slate_post_tick_callback(_cam_sample)
            return json.dumps({"recording": True})
        if _cam_rec["handle"]:
            unreal.unregister_slate_post_tick_callback(_cam_rec["handle"])
            _cam_rec["handle"] = None
        return json.dumps({"columns": ["t", "cx", "cy", "cz", "pitch", "yaw", "fov", "px", "py", "pz", "pyaw", "roomcam"],
                           "samples": _cam_rec["samples"]})

    @toolset_registry.tool_call
    @staticmethod
    def regenerate_dressings() -> str:
        """Runs every room dressing's PCG graph again (after editing PCG_RoomDressing during PIE).

        Returns:
            JSON {"dressings": count}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        dressings = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.load_class(None, "/Script/MyGame.TileDressing"))
        for d in dressings:
            d.get_component_by_class(unreal.PCGComponent).generate_local(True)
        return json.dumps({"dressings": len(dressings)})

    @toolset_registry.tool_call
    @staticmethod
    def room_bounds() -> str:
        """The geometry of each streamed room, relative to its grid cell's center: the box around everything that blocks
        (floors, platforms, stairs, props), and the box around the walkable tops (surfaces facing up).

        Returns:
            JSON [{"map", "cell", "solid": [min xyz, max xyz], "floor_z": [lowest, highest top], "actors"}].
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        builders = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.load_class(None, "/Script/MyGame.FloorBuilder"))
        sx = builders[0].get_editor_property("tile_size_x") if builders else 2000.0
        sy = builders[0].get_editor_property("tile_size_y") if builders else 2000.0
        levels = {}
        for ls in unreal.ObjectIterator(unreal.LevelStreaming):
            if ls.get_world() == world and ls.get_loaded_level():
                t = ls.get_editor_property("level_transform").translation
                levels[ls.get_loaded_level().get_path_name()] = (ls.get_loaded_level().get_outer().get_name(), t)
        out = {}
        for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
            lvl = a.get_level().get_path_name() if a.get_level() else None
            if lvl not in levels:
                continue
            comp = a.static_mesh_component
            if not comp or comp.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION:
                continue
            name, t = levels[lvl]
            origin, extent = a.get_actor_bounds(True)
            lo = [origin.x - extent.x - t.x, origin.y - extent.y - t.y, origin.z - extent.z - t.z]
            hi = [origin.x + extent.x - t.x, origin.y + extent.y - t.y, origin.z + extent.z - t.z]
            r = out.setdefault(lvl, {"map": name, "cell": [round(t.x / sx), round(t.y / sy)], "lo": lo, "hi": hi, "tops": [], "actors": 0})
            r["lo"] = [min(x, y) for x, y in zip(r["lo"], lo)]
            r["hi"] = [max(x, y) for x, y in zip(r["hi"], hi)]
            r["tops"].append(hi[2])
            r["actors"] += 1
        return json.dumps([{"map": r["map"], "cell": r["cell"], "solid": [[round(v) for v in r["lo"]], [round(v) for v in r["hi"]]],
                            "floor_z": [round(min(r["tops"])), round(max(r["tops"]))], "actors": r["actors"]} for r in out.values()])

    @toolset_registry.tool_call
    @staticmethod
    def kill_character(actor_path: str) -> str:
        """Kills a PIE character through its normal death (OnDie: room masters, loot and doors react).

        Args:
            actor_path: Full path of a PIE character.

        Returns:
            JSON {"actor", "alive"}.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        char.on_die()
        return json.dumps({"actor": char.get_name(), "alive": char.is_alive()})

    @toolset_registry.tool_call
    @staticmethod
    def jump_player() -> str:
        """Makes the PIE player jump, as the jump button would.

        Returns:
            The player's state right after the jump, as JSON.
        """
        _player().jump()
        return MyGameTools.pie_player_state()

    @toolset_registry.tool_call
    @staticmethod
    def teleport_player(x: float, y: float, z: float) -> str:
        """Moves the PIE player to a world location (e.g. into another room).

        Args:
            x: World X.
            y: World Y.
            z: World Z.

        Returns:
            The player's state after the move, as JSON.
        """
        char = _player()
        char.set_actor_location(unreal.Vector(x, y, z), False, True)
        return MyGameTools.pie_player_state()

    @toolset_registry.tool_call
    @staticmethod
    def set_camera(prop: str, value: float) -> str:
        """Sets a number on the PIE room camera, for tuning live (OutsideBrightness applies at once; the framing
        properties apply on the next floor).

        Args:
            prop: The property's Python name, e.g. outside_brightness.
            value: Its new value.

        Returns:
            JSON {prop: value as read back}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        cams = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.load_class(None, "/Script/MyGame.RoomCamera"))
        if not cams:
            raise RuntimeError("no room camera")
        cams[0].set_editor_property(prop, value)
        return json.dumps({prop: cams[0].get_editor_property(prop)})

    @toolset_registry.tool_call
    @staticmethod
    def teleport_actor(actor_path: str, x: float, y: float, z: float, yaw: float = -999.0) -> str:
        """Moves any PIE actor (e.g. a frozen enemy used as a dummy) to a world location.

        Args:
            actor_path: Full path of a PIE actor.
            x: World X.
            y: World Y.
            z: World Z.
            yaw: World yaw to face (0 = +X); -999 keeps the current facing.

        Returns:
            The actor's new location as JSON.
        """
        actor = unreal.find_object(None, actor_path)
        if not actor:
            raise RuntimeError(f"no actor at {actor_path}")
        actor.set_actor_location(unreal.Vector(x, y, z), False, True)
        if yaw != -999.0:
            rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw)
            actor.set_actor_rotation(rot, True)
            controller = actor.get_controller() if hasattr(actor, "get_controller") else None
            if controller:  # enemies turn with their controller (bUseControllerRotationYaw)
                controller.set_control_rotation(rot)
        return json.dumps(_vec(actor.get_actor_location()))

    @toolset_registry.tool_call
    @staticmethod
    def list_characters() -> str:
        """Lists every MyCharacter in the PIE world with location, team and health.

        Returns:
            JSON list of characters.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        cls = unreal.load_class(None, "/Script/MyGame.MyCharacter")
        chars = []
        for char in unreal.GameplayStatics.get_all_actors_of_class(world, cls):
            entry = {"actor": char.get_name(), "path": char.get_path_name(), "class": char.get_class().get_name(),
                     "location": _vec(char.get_actor_location()), "team": char.get_editor_property("team")}
            attributes = char.get_editor_property("attributes")
            entry["pawn_collision"] = _pawn_response(char)
            if attributes:
                entry["health"] = attributes.get_editor_property("health").get_editor_property("current_value")
            chars.append(entry)
        return json.dumps(chars)


    @toolset_registry.tool_call
    @staticmethod
    def set_player_attribute(attribute: str, value: float) -> str:
        """Test cheat: sets a player attribute's base value (e.g. "Health", "MaxHealth") through the ability system.

        Args:
            attribute: Attribute name on the plugin's set, or "RotSpeed".
            value: New value.

        Returns:
            The player's state afterwards, as JSON.
        """
        _set_attribute(_player(), attribute, value)
        return MyGameTools.pie_player_state()

    @toolset_registry.tool_call
    @staticmethod
    def dump_content(part: str) -> str:
        """One part of Step 0c's content dump (mygame_tools.dump): abilities, effects, actors, montages, graphs or
        references. Reads assets only; PIE need not run.

        Args:
            part: The part's name.

        Returns:
            The part as JSON.
        """
        from mygame_tools import dump
        return json.dumps(dump.dump(part), sort_keys=True)

    @toolset_registry.tool_call
    @staticmethod
    def spawners() -> str:
        """Every enemy spawner in the PIE world and the character class it picked.

        Returns:
            JSON list of [x, y, z, class name], sorted.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        out = []
        for sp in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.load_class(None, "/Script/MyGame.Spawner")):
            chars = sp.get_editor_property("chars_to_spawn")
            i = sp.get_editor_property("index_to_spawn")
            out.append(_vec(sp.get_actor_location()) + [chars[i].get_name() if i < len(chars) and chars[i] else None])
        return json.dumps(sorted(out))

    @toolset_registry.tool_call
    @staticmethod
    def pickups() -> str:
        """Every pickup lying in the PIE world and the item it gives.

        Returns:
            JSON list of {"item": item asset name or null, "at": [x, y, z]}, sorted by place.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        out = []
        for p in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.load_class(None, "/Script/MyGame.Pickup")):
            item = p.get_editor_property("item_data")
            out.append({"item": item.get_name() if item else None, "at": _vec(p.get_actor_location())})
        return json.dumps(sorted(out, key=lambda p: p["at"]))

    @toolset_registry.tool_call
    @staticmethod
    def world_texts() -> str:
        """The short texts over the PIE world now (an item just picked up, a locked door).

        Returns:
            JSON list of [title, text].
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        out = []
        for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.WidgetActor):
            w = a.get_editor_property("widget_comp").get_user_widget_object()
            if isinstance(w, unreal.PickupTextWidget):
                out.append([str(w.get_editor_property(n).get_text()) for n in ("item_name_text", "description_text")])
        return json.dumps(out)

    @toolset_registry.tool_call
    @staticmethod
    def set_item_fact(item_asset_path: str, tag: str) -> str:
        """Sets the floor fact an item adds when it's picked up, in memory only (never saved): without its fact, the
        boss's key is no key. Put it back afterwards.

        Args:
            item_asset_path: An ItemDataAsset.
            tag: The fact's gameplay tag, or "" for none.

        Returns:
            JSON {"was": the tag before}.
        """
        item = unreal.load_asset(item_asset_path)
        was = unreal.GameplayTagLibrary.get_tag_name(item.get_editor_property("fact"))
        item.set_editor_property("fact", _tag(tag) if tag else unreal.GameplayTag())
        return json.dumps({"was": "" if str(was) == "None" else str(was)})

    @toolset_registry.tool_call
    @staticmethod
    def reset_pattern_places(seed: int) -> str:
        """The pattern stepper as in a new world of a run with this seed: the per-tile places start again and the salts
        mix the seed, so the enemies spawned next get a fresh room's salts, a seeded scenario repeats and another seed
        draws differently (Ass Step 7). Editor only (ResetPatternPlacesForTest).

        Args:
            seed: The run's seed the salts mix.

        Returns:
            JSON {"seed"}.
        """
        unreal.MyBlueprintFunctionLibrary.reset_pattern_places_for_test(_pie_world(), int(seed))
        return json.dumps({"seed": int(seed)})

    @toolset_registry.tool_call
    @staticmethod
    def seed_random(seed: int) -> str:
        """Seeds the engine's global random (FMath::Rand, FRand and SRand) on the game thread and the AI system's stream
        (EQS random picks), so the AI's draws (stock tree nodes, EQS, Blueprint random nodes) repeat, and lifts the AI's
        wall-clock budgets (EQS testing time, sight's time slice) so no result lands a frame late. Editor only
        (SeedRandomForTest, LiftAIBudgetsForTest).

        Args:
            seed: The seed.

        Returns:
            JSON {"seed"}.
        """
        unreal.MyBlueprintFunctionLibrary.seed_random_for_test(int(seed))
        lifted = unreal.MyBlueprintFunctionLibrary.lift_ai_budgets_for_test(_pie_world())
        if _tl["rec"] is not None and _tl["phase"] == "run":
            _tl["rec"]["seeded"] = True
        return json.dumps({"seed": int(seed), "lifted": lifted})

    @toolset_registry.tool_call
    @staticmethod
    def spawn_enemy(class_path: str, x: float, y: float, z: float, yaw: float = 0.0, seed: int = -1, frozen: bool = True) -> str:
        """Spawns an enemy of a class in the PIE world with its AI controller (in no room), for AI scenarios that must
        start from a fresh enemy.

        Args:
            class_path: The character Blueprint's class path (e.g. /Game/Blueprints/Chars/EMelee1/BP_Enemy1.BP_Enemy1_C).
            x: World X.
            y: World Y.
            z: World Z (the capsule's centre).
            yaw: Facing.
            seed: When 0 or more, seed_random(seed) first, so the enemy's own draws at spawn repeat.
            frozen: Stop its tree and sight right away (wake it with set_ai_enabled).

        Returns:
            JSON {"path"}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        if seed >= 0:
            MyGameTools.seed_random(seed)
        cls = unreal.load_class(None, class_path)
        if not cls:
            raise RuntimeError(f"no class at {class_path}")
        char = unreal.AIHelperLibrary.spawn_ai_from_class(world, cls, None, unreal.Vector(x, y, z),
                                                                   unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), True)
        if not char:
            raise RuntimeError(f"couldn't spawn {class_path} at ({x}, {y}, {z})")
        if frozen:
            MyGameTools.set_ai_enabled(char.get_path_name(), False)
        return json.dumps({"path": char.get_path_name()})

    @toolset_registry.tool_call
    @staticmethod
    def apply_effect(actor_path: str, effect_class_path: str, set_by_caller: str = "{}") -> str:
        """Applies a gameplay effect to a PIE character from itself, as a test setup (e.g. GE_ImmuneToProjectile).

        Args:
            actor_path: Full path of a PIE character.
            effect_class_path: e.g. "/Game/Abilities/GE_ImmuneToProjectile.GE_ImmuneToProjectile_C".
            set_by_caller: JSON {tag: magnitude} (e.g. {"Ass.Data.HitStun": 0.6} for the stun's duration).

        Returns:
            JSON {"applied": bool}.
        """
        char = unreal.find_object(None, actor_path)
        cls = unreal.load_class(None, effect_class_path)
        if not char or not cls:
            raise RuntimeError("actor or effect class not found")
        asc = char.get_editor_property("ability_system")
        spec = asc.make_outgoing_spec(cls, 1.0, asc.make_effect_context())
        for tag, value in (json.loads(set_by_caller) if set_by_caller else {}).items():
            spec = unreal.AbilitySystemLibrary.assign_tag_set_by_caller_magnitude(spec, _tag(tag), float(value))
        asc.apply_gameplay_effect_spec_to_self(spec)
        return json.dumps({"applied": True})

    @toolset_registry.tool_call
    @staticmethod
    def give_token(actor_path: str, target_path: str) -> str:
        """Test setup: an enemy takes a character's attack token (its token arbiter, MyGameEditorLibrary.RequestTokenForTest).

        Args:
            actor_path: Full path of the character whose token it is (the player).
            target_path: Full path of the enemy.

        Returns:
            JSON {"added": whether the arbiter granted it}.
        """
        char, enemy = unreal.find_object(None, actor_path), unreal.find_object(None, target_path)
        if not char or not enemy:
            raise RuntimeError("actor not found")
        return json.dumps({"added": unreal.MyGameEditorLibrary.request_token_for_test(char, enemy)})

    @toolset_registry.tool_call
    @staticmethod
    def learn_ability(template_path: str, input: str) -> str:
        """Teaches the PIE player one ability on a button slot, as an item would (LearnAbility: what shares the slot and
        is also an air move, or also a ground move, is replaced).

        Args:
            template_path: e.g. "/Game/Abilities/AT_Abilities_Voadora".
            input: The slot's EInput name, e.g. "Punch" or "SuperKick" (its number is the grant's slot key).

        Returns:
            JSON {"learned", "input"}.
        """
        template = unreal.load_asset(template_path)
        if not template:
            raise RuntimeError(f"no template at {template_path}")
        ability = unreal.AssAbilityGrant()
        ability.set_editor_property("template", template)
        ability.set_editor_property("slot_key", int(getattr(unreal.Input, re.sub(r"(?<!^)(?=[A-Z])", "_", input).upper()).value))
        _player().learn_ability(ability)
        return json.dumps({"learned": template.get_name(), "input": input})

    @toolset_registry.tool_call
    @staticmethod
    def strict_break(which: str, apply: bool, list_only: bool = False) -> str:
        """The strict recorder's deliberate breaks (mygame_tools.breaks): apply one, in memory, or undo every one applied.

        Args:
            which: The break's name (ignored when undoing).
            apply: True to apply it, False to undo all.
            list_only: Change nothing; list the breaks.

        Returns:
            JSON {"break", "change"}, {"undone": true}, or {name: [scenario, change]} when listing.
        """
        from mygame_tools import breaks
        if list_only:
            return json.dumps({n: [b[0], b[1]] for n, b in breaks.BREAKS.items()})
        if apply:
            return json.dumps({"break": which, "change": breaks.apply(which)})
        breaks.undo()
        return json.dumps({"undone": True})

    @toolset_registry.tool_call
    @staticmethod
    def remove_effect(actor_path: str, effect_class_path: str) -> str:
        """Test setup: removes every active instance of a gameplay effect from a PIE character (e.g. a combat buff
        an earlier scenario left running).

        Args:
            actor_path: Full path of a PIE character.
            effect_class_path: e.g. "/Game/Abilities/GE_IsInCombat.GE_IsInCombat_C".

        Returns:
            JSON {"removed": true}.
        """
        char = unreal.find_object(None, actor_path)
        cls = unreal.load_class(None, effect_class_path)
        if not char or not cls:
            raise RuntimeError("actor or effect class not found")
        char.get_editor_property("ability_system").remove_active_gameplay_effect_by_source_effect(cls, None, -1)
        return json.dumps({"removed": True})

    @toolset_registry.tool_call
    @staticmethod
    def clear_tokens(actor_path: str) -> str:
        """Test setup: no enemy holds a character's attack token (its arbiter: every character lets go, as a stopped
        pattern does; MyGameEditorLibrary.ClearTokensForTest).

        Args:
            actor_path: Full path of a PIE character (the player).

        Returns:
            JSON {"cleared": whether it has an arbiter}.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        return json.dumps({"cleared": unreal.MyGameEditorLibrary.clear_tokens_for_test(char)})

    @toolset_registry.tool_call
    @staticmethod
    def reset_stun_count(actor_path: str) -> str:
        """Test setup: a character's landed stuns go back to none: the combat component's count (it never decays), and
        its Poise, the stuns left before it is knocked down, refilled to Max Poise.

        Args:
            actor_path: Full path of a PIE character.

        Returns:
            JSON {"was": the count before}.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        return json.dumps({"was": unreal.MyBlueprintFunctionLibrary.reset_hit_stun_count_for_test(char)})

    @toolset_registry.tool_call
    @staticmethod
    def actors_of_class(class_path: str) -> str:
        """The paths of every PIE actor of a class (e.g. /Script/MyGame.Pickup), sorted.

        Args:
            class_path: A class path.

        Returns:
            JSON list of actor paths.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        cls = unreal.load_class(None, class_path)
        return json.dumps(sorted(a.get_path_name() for a in unreal.GameplayStatics.get_all_actors_of_class(world, cls)))

    @toolset_registry.tool_call
    @staticmethod
    def destroy_actor(actor_path: str) -> str:
        """Removes a PIE actor at once (no death, no drops): a scenario's own spawned enemy when it's done.

        Args:
            actor_path: Full path of a PIE actor.

        Returns:
            JSON {"destroyed": bool}.
        """
        actor = unreal.find_object(None, actor_path)
        if not actor:
            return json.dumps({"destroyed": False})
        controller = actor.get_controller() if hasattr(actor, "get_controller") else None
        ok = actor.destroy_actor()
        if controller and controller != unreal.GameplayStatics.get_player_controller(_pie_world(), 0):
            controller.destroy_actor()
        return json.dumps({"destroyed": bool(ok)})

    @toolset_registry.tool_call
    @staticmethod
    def spawn_fx(asset_path: str, x: float, y: float, z: float, scale: float = 1.0) -> str:
        """Spawns a Niagara or Cascade particle system at a PIE world location (e.g. to compare effects).

        Args:
            asset_path: The NiagaraSystem or ParticleSystem asset path.
            x: World X.
            y: World Y.
            z: World Z.
            scale: Uniform scale.

        Returns:
            The spawned component's path.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        asset = unreal.load_asset(asset_path)
        loc = unreal.Vector(x, y, z)
        size = unreal.Vector(scale, scale, scale)
        if isinstance(asset, unreal.NiagaraSystem):
            comp = unreal.NiagaraFunctionLibrary.spawn_system_at_location(world, asset, loc, unreal.Rotator(), size)
        elif isinstance(asset, unreal.ParticleSystem):
            comp = unreal.GameplayStatics.spawn_emitter_at_location(world, asset, loc, unreal.Rotator(), size)
        else:
            raise RuntimeError(f"not a particle system: {asset_path}")
        return comp.get_path_name() if comp else ""

    @toolset_registry.tool_call
    @staticmethod
    def floor_height(x: float, y: float, from_z: float = 1000.0) -> str:
        """Traces straight down at (x, y) in the PIE world against world geometry to find the floor.

        Args:
            x: World X.
            y: World Y.
            from_z: Height to trace down from; start just above the spot so roofs and ceilings aren't hit.

        Returns:
            JSON {"hit": bool, "z": floor height, "actor": what was hit}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        start, end = unreal.Vector(x, y, from_z), unreal.Vector(x, y, -5000)
        # world geometry only (WorldStatic, WorldDynamic), so characters standing there don't count as floor
        hit = unreal.SystemLibrary.line_trace_single_for_objects(
            world, start, end, [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2],
            False, [], unreal.DrawDebugTrace.NONE, True)
        if not hit:
            return json.dumps({"hit": False})
        t = hit.to_tuple()
        # HitResult tuple: (blocking_hit, initial_overlap, time, distance, location, impact_point, normal, impact_normal, phys_mat, hit_actor, ...)
        return json.dumps({"hit": bool(t[0]), "z": round(t[4].z, 1), "actor": t[9].get_name() if t[9] else None})

    @toolset_registry.tool_call
    @staticmethod
    def wall_between(one: str, other: str) -> str:
        """Whether a wall stands between two PIE characters, by the line between their middles that a pattern's sight uses.

        Args:
            one: Full path of a character in the PIE world.
            other: Full path of the other.

        Returns:
            JSON {"wall": bool, "actor": what stands there, or None}.
        """
        a, b = _char(one), _char(other)
        hit = unreal.SystemLibrary.line_trace_single_for_objects(
            _pie_world(), b.get_actor_location(), a.get_actor_location(), [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1], False, [a, b],
            unreal.DrawDebugTrace.NONE, True)
        met = hit.to_tuple() if hit else None
        return json.dumps({"wall": bool(met and met[0]), "actor": met[9].get_name() if met and met[9] else None})

    @toolset_registry.tool_call
    @staticmethod
    def wall_components(class_path: str) -> str:
        """The components of a class's PIE actors that hits and sight take for a wall: WorldStatic ones that answer queries,
        whatever they block (Ass Docs/Walls.md).

        Args:
            class_path: A native class path, e.g. /Script/MyGame.Spawner.

        Returns:
            JSON {"actors": how many there are, "walls": ["actor.component", ...]}.
        """
        world = _pie_world()
        if not world:
            raise RuntimeError("PIE is not running")
        actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.load_class(None, class_path))
        answers = (unreal.CollisionEnabled.QUERY_ONLY, unreal.CollisionEnabled.QUERY_AND_PHYSICS)
        walls = [f"{a.get_name()}.{c.get_name()}" for a in actors for c in a.get_components_by_class(unreal.PrimitiveComponent)
                 if c.get_collision_object_type() == unreal.CollisionChannel.ECC_WORLD_STATIC and c.get_collision_enabled() in answers]
        return json.dumps({"actors": len(actors), "walls": walls})

    @toolset_registry.tool_call
    @staticmethod
    def health_bar_durations(actor_path: str) -> str:
        """Lists the duration bars (buff/debuff timers) on a character's health bar widget and the icon each one shows.

        Args:
            actor_path: Full path of a MyCharacter in the PIE world (see list_characters).

        Returns:
            JSON list of bars: widget class, whether it is up, how full it is drawn (only a rendering editor draws it), icon
            texture and color.
        """
        char = unreal.find_object(None, actor_path)
        if not char:
            raise RuntimeError(f"no actor at {actor_path}")
        widget = char.get_editor_property("health_bar_comp").get_user_widget_object()
        if not widget:
            return json.dumps({"error": "health bar widget not created"})
        bars = []
        for bar in widget.get_editor_property("durations").values():
            icon = bar.get_editor_property("buff_icon")
            res = icon.get_editor_property("brush").get_editor_property("resource_object")
            bars.append({"bar": bar.get_class().get_name(), "in_panel": bool(bar.get_parent()),
                         "full": round(bar.get_editor_property("Bar").get_editor_property("percent"), 3),
                         "icon": res.get_path_name() if res else None,
                         "color": str(icon.get_editor_property("color_and_opacity"))})
        return json.dumps(bars)

    @toolset_registry.tool_call
    @staticmethod
    def roll_loot(actor_path: str, rolls: int) -> str:
        """Rolls an actor's LootComponent (e.g. a room's RoomMaster) without spawning anything, filtered by what the player knows.

        Args:
            actor_path: Full path of a PIE actor that has a LootComponent.
            rolls: How many times to roll.

        Returns:
            JSON: the loot table (item, drop rate) and how often each item came up.
        """
        actor = unreal.find_object(None, actor_path)
        if not actor:
            raise RuntimeError(f"no actor at {actor_path}")
        loot = actor.get_component_by_class(unreal.LootComponent)
        if not loot:
            raise RuntimeError(f"{actor_path} has no LootComponent")
        counts = {}
        for _ in range(max(1, rolls)):
            item = loot.get_random_item()
            name = item.get_name() if item else "None"
            counts[name] = counts.get(name, 0) + 1
        table = [{"item": d.get_editor_property("item").get_name() if d.get_editor_property("item") else None,
                  "drop_rate": d.get_editor_property("drop_rate")} for d in loot.get_editor_property("loot_table")]
        return json.dumps({"table": table, "counts": counts})


registration = Registration([MyGameTools])
