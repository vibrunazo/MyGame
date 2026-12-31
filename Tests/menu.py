"""Menu and input regression: the menus work with real keys and a gamepad, and every run they start takes the
player's input. Two suites run the same trips:
  menu         (pie) in a rendering editor, PIE started on the main menu map
  menu-cooked  (packaged) in the cooked game, through its bridge (ctx.start_game)
Keys reach UMG and UI Only menus only through Slate, as a real keyboard's do (ctx.key). State is read only through the
play tools (GetObjects, GetPlayWorld, the play clock), which exist in both; MyGame's editor-Python hooks don't exist in
a cooked game. Once with the keyboard, then with a gamepad, a trip goes:
  menu         the main menu shows, in UI Only input
  options      down to its Options and confirm: they show, on the music's volume; left (or right) changes it and only it, down
               goes to the effects', which change the same; the back key closes them, with the Options button in focus again,
               and up to New Game. The volumes are left as they were
  start        confirm starts a run (keys only, no clicks), and the floor gets ready
  move         the run is in Game Only input and a held W (the stick, on the gamepad trip) moves the player (the cooked
               game's dead keyboard was a level left in the menu's UI Only mode)
  pause        the pause key shows the pause menu and pauses the game; the pause key again resumes it
  pause_options  the pause menu's Options open the same; the pause key goes back to the pause menu, still paused, and again
               to the game, in Game Only input
  back         pause, down to the pause menu's Exit button, confirm: back on the main menu, in UI Only input
The gamepad's trip starts from the menu the keyboard's trip came back to, so its run is a second trip through the menu,
where the bug lived.
"""
import json
import re

MENU_MAP, RUN_MAP = "MainMenu", "LevelPersistent"
MENU_WIDGET, PAUSE_WIDGET, OPTIONS_WIDGET = "WBP_MainMenu_C", "WBP_PauseMenu_C", "WBP_Options_C"
DEVICES = [
    {"name": "keyboard", "confirm": "Enter", "down": "Down", "up": "Up", "left": "Left", "right": "Right", "back": "Escape", "pause": "Escape", "move": "W"},
    {"name": "gamepad", "confirm": "Gamepad_FaceButton_Bottom", "down": "Gamepad_DPad_Down", "up": "Gamepad_DPad_Up", "left": "Gamepad_DPad_Left",
     "right": "Gamepad_DPad_Right", "back": "Gamepad_FaceButton_Right", "pause": "Gamepad_Special_Right", "move": "Gamepad_LeftY=1.0"},
]
MOVE_HOLD, MIN_MOVE = 0.5, 50.0


def props(ctx, cls_or_path, names=()):
    """The `properties` of every object of a class (or the one at a path), read by reflection."""
    try:
        return [o.get("properties") or {} for o in ctx.objects(cls_or_path, list(names)) or []]
    except RuntimeError:
        return []  # between maps


def world_map(ctx):
    """The play world's map: GetPlayWorld answers "<kind> <map>", and PIE prefixes the map with UEDPIE_N_."""
    try:
        return re.sub(r"^UEDPIE_\d+_", "", str(ctx.play("GetPlayWorld")).split()[-1])
    except (RuntimeError, IndexError):
        return ""


def shown(ctx, widget):
    return any(p.get("IsInViewport") for p in props(ctx, widget, ["IsInViewport"]))


def volumes(ctx):
    """[the music's, the effects'], 0 to 1, as the game plays them."""
    p = next(iter(props(ctx, "VolumeOptions", ["Music", "Effects"])), {})
    return [round(p.get(n, -1.0), 3) for n in ("Music", "Effects")]


def controller(ctx):
    return next(iter(props(ctx, "PlayerController", ["InputMode", "Pawn"])), {})


def input_mode(ctx):
    return controller(ctx).get("InputMode")


def player_xy(ctx):
    """The possessed pawn's location: the controller's Pawn comes back as Class'path'."""
    m = re.search(r"'([^']+)'", str(controller(ctx).get("Pawn")))
    loc = next(iter(props(ctx, m.group(1), ["K2_GetActorLocation"])), {}).get("K2_GetActorLocation") if m else None
    return (loc["x"], loc["y"]) if isinstance(loc, dict) else None


def floor_ready(ctx):
    return any(p.get("AreTilesReady") for p in props(ctx, "FloorBuilder", ["AreTilesReady"]))


class Trip:
    def __init__(self, ctx, device):
        self.ctx, self.dev = ctx, device
        self.record = {"device": device["name"], "keys": [], "steps": {}}
        self.checks, self.problems = 0, []

    def press(self, key, hold=0.1):
        r = self.ctx.key(key, hold=hold)
        r = r if isinstance(r, dict) else {"answer": r}
        self.record["keys"].append({"key": key, **r})
        return r

    def check(self, step, ok, seen):
        self.checks += 1
        self.record["steps"][step] = {"pass": bool(ok), **seen}
        if not ok:
            self.problems.append(f"{self.dev['name']} {step}: {json.dumps(seen)}")
        return ok

    def down_to(self, button, menu, tries=4):
        """Down through a menu until its button has focus (PressKey's focus_after names the UMG widget)."""
        return any(f"{button} in {menu}" in str(self.press(self.dev["down"]).get("focus_after", "")) for _ in range(tries))

    def open_options(self, menu):
        """Down to the menu's Options button and confirm: whether they show."""
        found = self.down_to("OptionsButton", menu)
        self.press(self.dev["confirm"])
        return found and self.ctx.wait_until(lambda: shown(self.ctx, OPTIONS_WIDGET), timeout=5, every=0.1, what="the options")

    def options(self):
        """The main menu's Options: each volume a step and back, and out again."""
        ctx, dev = self.ctx, self.dev
        opened = self.open_options(MENU_WIDGET)
        seen, focus = [volumes(ctx)], []
        for i in (0, 1):
            step = ("left", "right") if seen[0][i] >= 0.5 else ("right", "left")
            focus.append(str(self.press(dev[step[0]]).get("focus")))
            seen.append(volumes(ctx))
            self.press(dev[step[1]])
            if i == 0:
                self.press(dev["down"])
        last = volumes(ctx)
        self.press(dev["back"])
        closed = ctx.wait_until(lambda: not shown(ctx, OPTIONS_WIDGET), timeout=5, every=0.1, what="the options closed")
        up = self.press(dev["up"])
        (m, e), (m1, e1), (m2, e2) = seen
        near = lambda a, b: abs(a - b) < 0.002
        self.check("options", opened and near(abs(m1 - m), 0.1) and near(e1, e) and near(m2, m) and near(abs(e2 - e), 0.1) and near(last[0], m) and near(last[1], e)
                   and "MusicSlider" in focus[0] and "EffectsSlider" in focus[1] and closed and "OptionsButton" in str(up.get("focus")) and "NewGameButton" in str(up.get("focus_after")),
                   {"opened": opened, "volumes": [*seen, last], "focus": focus, "closed": closed, "up": [up.get("focus"), up.get("focus_after")]})

    def pause_options(self):
        """The pause menu's Options, from the paused game: the pause key goes back one step at a time."""
        ctx, dev = self.ctx, self.dev
        opened = self.open_options(PAUSE_WIDGET)
        self.press(dev["pause"])
        closed = ctx.wait_until(lambda: not shown(ctx, OPTIONS_WIDGET), timeout=5, every=0.1, what="the options closed")
        still = shown(ctx, PAUSE_WIDGET) and ctx.clock().get("paused")
        self.press(dev["pause"])
        running, mode = not ctx.clock().get("paused"), input_mode(ctx)
        self.check("pause_options", opened and closed and still and running and str(mode).startswith("Game Only"),
                   {"opened": opened, "closed": closed, "still_paused": still, "resumed": running, "input_mode": mode})

    def run(self):
        ctx, dev = self.ctx, self.dev
        on_menu = lambda: world_map(ctx) == MENU_MAP and shown(ctx, MENU_WIDGET)
        ok = ctx.wait_until(on_menu, timeout=40, every=0.25, what="the main menu")
        mode = input_mode(ctx)
        if not self.check("menu", ok and str(mode).startswith("UI Only"), {"map": world_map(ctx), "input_mode": mode}):
            return
        self.options()
        r = self.press(dev["confirm"])
        ok = ctx.wait_until(lambda: world_map(ctx) == RUN_MAP and floor_ready(ctx) and player_xy(ctx) is not None, timeout=60,
                            every=0.25, what="the floor and the player of the run")
        if not self.check("start", ok, {"confirm": r, "map": world_map(ctx)}):
            return
        mode = input_mode(ctx)
        before = player_xy(ctx)
        r = self.press(dev["move"], hold=MOVE_HOLD)
        after = player_xy(ctx)
        moved = round(sum((a - b) ** 2 for a, b in zip(after, before)) ** 0.5, 1) if before and after else 0.0
        self.check("move", str(mode).startswith("Game Only") and moved >= MIN_MOVE, {"input_mode": mode, "moved": moved, "key": r})
        r = self.press(dev["pause"])
        menu_up = ctx.wait_until(lambda: shown(ctx, PAUSE_WIDGET), timeout=10, every=0.25, what="the pause menu")
        paused = ctx.clock().get("paused")
        r2 = self.press(dev["pause"])
        running = not ctx.clock().get("paused")
        self.check("pause", menu_up and paused and running,
                   {"pause_menu": menu_up, "paused": paused, "resumed": running, "pause_key": r, "resume_key": r2})
        for step in (self.pause_options, None):
            self.press(dev["pause"])
            ctx.wait_until(lambda: shown(ctx, PAUSE_WIDGET), timeout=10, every=0.25, what="the pause menu, again")
            if step:
                step()
        on_exit = self.down_to("ExitButton", PAUSE_WIDGET)
        r = self.press(dev["confirm"])
        ok = ctx.wait_until(on_menu, timeout=40, every=0.25, what="the main menu, back")
        mode = input_mode(ctx)
        self.check("back", on_exit and ok and str(mode).startswith("UI Only"),
                   {"moved_to_exit": on_exit, "confirm": r, "map": world_map(ctx), "input_mode": mode})


def trips(ctx):
    """Both devices' trips through the menus, each step checked."""
    done = []
    for device in DEVICES:
        trip = Trip(ctx, device)
        trip.run()
        done.append(trip)
        if trip.problems:
            break  # the next device starts where this one left the menus
    (ctx.out / "menu.json").write_text(json.dumps([t.record for t in done], indent=1))
    problems = [p for t in done for p in t.problems]
    for p in problems:
        print("  " + p[:300])
    return {"ok": not problems and len(done) == len(DEVICES), "checks": sum(t.checks for t in done),
            "problems": problems or ([] if len(done) == len(DEVICES) else ["a trip didn't run"]), "files": {"menu.json": None}}


def suite(ctx):
    """The `menu` pie suite: PIE starts on the main menu map, in a rendering editor."""
    return trips(ctx)


def packaged_suite(ctx):
    """The `menu-cooked` packaged suite: the cooked game, which starts on the main menu, through its bridge."""
    ctx.start_game()
    return trips(ctx)
