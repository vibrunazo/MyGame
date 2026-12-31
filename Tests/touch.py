"""The touch controls (a phone's): fingers sent through Slate to the game's screen, as Android sends them.

  first_touch   a touch anywhere switches the HUD from the keyboard: the touch buttons show for the moves the player has,
                Pause included, jump and dash on one, and no super move he hasn't learned; the action bar goes
  no_jump       that touch, on nothing, does nothing
  stick         a thumb pushed up from anywhere on the left walks the player away from the camera; pushed right after that, to the
                right; lifted, he stops
  tap           the shortest tap (down and up in one frame) on Punch, Kick and Jump is still a punch, a kick and, with no enemy
                about, a dash
  beside        a tap well beside a button still presses it, and between two buttons the one with the nearer edge
  hold          Punch held goes on punching
  two_thumbs    a kick with the right thumb while the left one walks: both happen
  dash          with no enemy about, Jump with the stick pushed dashes where it points; with it free, where the player looks. Two
                quick flicks of the stick never dash
  jump          with an enemy ahead it jumps at him, and lands just before him; with the stick pushed to the side it dashes
  super         a move learned from a book on Super + Kick gets a button of its own, which starts it, and Kick still kicks
  pause         Pause stops the game and hides the controls; the menu's Resume, touched, goes on and brings them back; a thumb that was on
                the stick meanwhile doesn't leave him walking
  options       the pause menu's Options, touched: a thumb on a volume and drawn left lowers it and leaves the other, a thumb's width off
                the bar counts too, and Back goes back to the pause menu
  gamepad       a gamepad's button hides the controls and brings the action bar back, and a touch the other way round
"""
import json

import mygame
from mygame import floor_z, start_run, tool, wait_game, wait_until

SPOT = (150.0, -300.0)  # the start room, away from its items
BOOK = "/Game/Blueprints/Items/DA_LearnTat"
MOVES = "AT_Abilities_"


def at(t, hook, **kwargs):
    return [t, "call", hook, kwargs]


def finger(t, number, phase, on="", x=0.0, y=0.0):
    return at(t, "touch", finger=number, phase=phase, on=on, x=x, y=y)


def tap(t, on, length=0.0, number=1, x=0.0, y=0.0):
    return [finger(t, number, "start", on, x, y), finger(t + length, number, "end")]


def play(inputs, duration, settle=1.5):
    """Plays the fingers from a fresh start: what he did, where he ended (from where he began) and his way there."""
    tool("teleport_player", x=SPOT[0], y=SPOT[1], z=floor_z(*SPOT) + 100.0)
    tool("set_player_facing", yaw=0.0)
    wait_game(0.3)
    me = next(c["path"] for c in tool("list_characters") if c["team"] == 0)
    tool("run_timeline", spec=json.dumps({"dummy": None, "duration": duration, "settle": settle, "settle_fixed": False, "inputs": inputs, "watch": [me]}))
    r = wait_until(lambda: (t := tool("timeline_result"))["done"] and t, timeout=60, every=0.05, what="the fingers")["result"]
    if r.get("errors"):
        raise RuntimeError(r["errors"])
    rows = r["watch"][me]
    return {"moves": sorted(a.removeprefix(MOVES) for a in r["abilities"]), "x": round(rows[-1][1] - rows[0][1]), "y": round(rows[-1][2] - rows[0][2]),
            "up": round(max(q[3] for q in rows) - rows[0][3]), "montages": len({q[5] for q in rows if q[5]}), "rows": rows}


def suite(ctx):
    mygame.use(ctx)
    checks, problems, record = 0, [], {}

    def check(name, ok, seen):
        nonlocal checks
        checks += 1
        seen = {k: v for k, v in seen.items() if k != "rows"}
        record[name] = seen
        print(f"  {'PASS' if ok else 'FAIL'} {name}: {seen}", flush=True)
        if not ok:
            problems.append(f"{name}: {seen}")

    start_run(6032)
    tool("hud_hotkeys", device="keyboard")
    before = tool("touch_state")
    r = play([finger(0.0, 0, "start", x=0.6, y=0.3), finger(0.1, 0, "end")], 0.5)
    after = tool("touch_state")
    check("first_touch", before["device"] == "KEYBOARD" and before["action_bar"] and not before["buttons"] and after["device"] == "TOUCH"
          and not after["action_bar"] and {"Punch", "Kick", "Jump", "Pause"} <= set(after["buttons"]) and not {"SuperKick", "Dash"} & set(after["buttons"]),
          {"before": before, "after": after})
    check("no_jump", not r["moves"] and r["up"] < 2 and abs(r["x"]) + abs(r["y"]) < 2, r)

    r = play([finger(0.0, 0, "start", x=0.15, y=0.7), finger(0.05, 0, "move", x=0.15, y=0.5), finger(0.55, 0, "move", x=0.3, y=0.62), finger(1.05, 0, "end")], 1.8)
    # (pushed past its reach the stick has followed the thumb, so its center is now 130 / 1080 of the height below y = 0.5)
    at_half, end, later = (next(q for q in r["rows"] if q[0] >= t) for t in (0.55, 1.4, 1.75))
    first, then = (at_half[1] - r["rows"][0][1], at_half[2] - r["rows"][0][2]), (end[1] - at_half[1], end[2] - at_half[2])
    check("stick", first[0] > 60 and abs(first[1]) < 10 and then[1] > 60 and then[1] > then[0] * 2 and abs(later[1] - end[1]) + abs(later[2] - end[2]) < 5,
          {"up": [round(v) for v in first], "right": [round(v) for v in then], "after": round(later[2] - end[2], 1)})

    seen = {on: play(tap(0.0, on), 0.6) for on in ("Punch", "Kick", "Jump")}
    check("tap", all(seen[on]["montages"] >= 1 for on in ("Punch", "Kick")) and not {"Kick"} & set(seen["Punch"]["moves"]) and "Kick" in seen["Kick"]["moves"]
          and seen["Jump"]["moves"] == ["Dash"], {on: [r["moves"], r["up"]] for on, r in seen.items()})
    # (from the button's center, right and down, in 1080ths of the screen's height: Punch's radius is 100, Jump's 85, Kick's 75)
    beside = {n: play(tap(0.0, on, x=x, y=y), 0.6) for n, on, x, y in (("right of Punch", "Punch", 200, 0), ("up left of Kick", "Kick", -120, -120),
                                                                      ("between Jump and Punch", "Jump", 105, -25), ("too far from Kick", "Kick", -200, -200))}
    did = {n: [r["moves"], r["montages"], r["up"]] for n, r in beside.items()}
    check("beside", did["right of Punch"][0] == seen["Punch"]["moves"] and did["up left of Kick"][0] == ["Kick"] and did["between Jump and Punch"][0] == ["Dash"] and did["too far from Kick"][:2] == [[], 0] and did["too far from Kick"][2] < 2, did)
    r = play(tap(0.0, "Punch", length=2.0), 2.0)
    check("hold", r["montages"] > 1 or len(r["moves"]) > 1, {"moves": r["moves"], "montages": r["montages"]})
    r = play([finger(0.0, 0, "start", x=0.15, y=0.7), finger(0.05, 0, "move", x=0.35, y=0.7), *tap(0.3, "Kick", 0.05), finger(1.2, 0, "end")], 1.4)
    check("two_thumbs", "Kick" in r["moves"] and r["y"] > 60, r)

    pushed = play([finger(0.0, 0, "start", x=0.15, y=0.7), finger(0.02, 0, "move", x=0.3, y=0.7), *tap(0.05, "Jump", 0.05), finger(0.1, 0, "end")], 0.8)
    free = play(tap(0.0, "Jump", 0.05), 0.8)
    flicks = play([finger(t, 0, *p) for t, p in ((0.0, ("start", "", 0.15, 0.7)), (0.02, ("move", "", 0.3, 0.7)), (0.08, ("end",)), (0.14, ("start", "", 0.15, 0.7)),
                                                 (0.16, ("move", "", 0.3, 0.7)), (0.22, ("end",)))], 0.8)
    check("dash", "Dash" in pushed["moves"] and pushed["y"] > 150 and abs(pushed["x"]) < 30 and "Dash" in free["moves"] and free["x"] > 150 and abs(free["y"]) < 30
          and "Dash" not in flicks["moves"], {n: [r["moves"], r["x"], r["y"]] for n, r in (("pushed", pushed), ("free", free), ("flicks", flicks))})

    enemy = tool("spawn_enemy", class_path="/Game/Blueprints/Chars/EMelee1/BP_Enemy1.BP_Enemy1_C", x=SPOT[0] + 350.0, y=SPOT[1], z=floor_z(*SPOT) + 100.0, yaw=180.0)["path"]
    at_him = play(tap(0.0, "Jump", 0.05), 1.3)
    aside = play([finger(0.0, 0, "start", x=0.15, y=0.7), finger(0.02, 0, "move", x=0.3, y=0.7), *tap(0.05, "Jump", 0.05), finger(0.1, 0, "end")], 0.8)
    tool("destroy_actor", actor_path=enemy)
    check("jump", not at_him["moves"] and at_him["up"] > 150 and 235 <= at_him["x"] <= 275 and abs(at_him["y"]) < 10 and "Dash" in aside["moves"] and aside["y"] > 150,
          {n: [r["moves"], r["up"], r["x"], r["y"]] for n, r in (("at_him", at_him), ("aside", aside))})

    tool("learn_item_abilities", item_asset_path=BOOK)
    buttons = tool("touch_state")["buttons"]
    tool("set_player_attribute", attribute="Mana", value=40.0)
    learned = play(tap(0.0, "SuperKick", 0.05), 0.6) if "SuperKick" in buttons else {"moves": []}
    plain = play(tap(0.0, "Kick", 0.05), 0.6)
    check("super", "Tat" in learned["moves"] and "Kick" in plain["moves"] and "Tat" not in plain["moves"], {"buttons": buttons, "super": learned["moves"], "plain": plain["moves"]})

    tool("touch", finger=0, phase="start", x=0.15, y=0.7)
    tool("touch", finger=0, phase="move", x=0.3, y=0.7)
    wait_game(0.2)
    tool("touch", finger=1, phase="start", on="Pause")
    tool("touch", finger=1, phase="end")
    paused = wait_until(lambda: (s := tool("touch_state"))["paused"] and s, timeout=5, what="the pause")
    ctx.wait_until(lambda: any(o.get("properties", {}).get("IsInViewport") for o in ctx.objects("WBP_PauseMenu_C", ["IsInViewport"]) or []), timeout=5, every=0.2, what="the menu")
    tool("touch", finger=0, phase="end")
    import time
    time.sleep(1.0)  # the menu's intro plays in real time

    def press(on, **spot):
        tool("touch", finger=2, phase="start", on=on, **spot)
        time.sleep(0.2)
        tool("touch", finger=2, phase="end", on=on, **spot)
        time.sleep(0.4)

    were = tool("volumes")
    tool("volumes", music=1.0, effects=1.0)
    press("OptionsButton")
    heard = []
    for slider, off in (("MusicSlider", 0.0), ("EffectsSlider", 0.4)):
        for phase, x in (("start", 0.45), ("move", 0.2), ("move", 0.0), ("end", 0.0)):
            tool("touch", finger=2, phase=phase, on=slider, x=x, y=off)
            time.sleep(0.1)
        heard.append(tool("volumes"))
    tool("volumes", **were)  # before Back, which saves them
    press("BackButton")
    menu = tool("touch_state")
    first, then = heard
    check("options", 0.4 < first["music"] < 0.6 and first["effects"] == 1.0 and then["music"] == first["music"] and 0.4 < then["effects"] < 0.6 and menu["paused"],
          {"music": first, "effects": then, "menu": menu})
    press("ResumeButton")
    resumed = wait_until(lambda: not (s := tool("touch_state"))["paused"] and s, timeout=5, what="the game going on")
    wait_game(0.5)
    here = tool("pie_player_state")
    check("pause", paused and not paused["buttons"] and resumed and "Punch" in resumed["buttons"] and max(abs(v) for v in here["velocity"]) < 1,
          {"paused": paused, "resumed": resumed, "velocity": here["velocity"]})

    ctx.key("Gamepad_FaceButton_Right", hold=0.05)
    pad = tool("touch_state")
    tool("touch", finger=0, phase="start", x=0.6, y=0.3)
    tool("touch", finger=0, phase="end", x=0.6, y=0.3)
    back = tool("touch_state")
    check("gamepad", pad["device"] == "GAMEPAD" and pad["action_bar"] and not pad["buttons"] and back["device"] == "TOUCH" and "Punch" in back["buttons"], {"pad": pad, "back": back})
    tool("hud_hotkeys", device="keyboard")
    (ctx.out / "touch.json").write_text(json.dumps(record, indent=1))
    return {"ok": not problems, "checks": checks, "problems": problems, "files": {}}
