"""Game loop regression for Phase 5: clear a floor, carry the run over, die, start again, go through the menu.

The `loop` suite of `unreal-agent test` (`suite(ctx)`).

Checks (each prints PASS/FAIL, the JSON keeps the states seen):
  floor_clear   killing the boss room and touching the flag travels to floor 2, one room bigger
  carry_over    health, items and learned moves (a book's move included) survive the travel
  boss_by_floor the first floor ends in the first boss's room, the second in the second boss's, with that boss in it
  no_control    after the flag the player can't move
  game_over     dying shows the game over screen
  new_run       a new run is floor 1 again: full health, no items, starting moves only
  menu          quitting goes to the main menu, and a new run from there loads the level
  input_mode    every level a run plays starts in Game Only input (injected input skips Slate focus, so a level
                left in the menu's UI Only mode would pass every other check while real keys and pads do nothing)
  Ass Plan.md, Step 0c item 8 (what Step 4 moves):
  summon_doored a boss's summon inside a doored room: the summoned enemies join the room, so its doors stay locked
                when the room's own enemies die and open when the summons die too
  reward_once   while a closed room's reward lies there, its table doesn't give the same book again; once it is gone, it
                does (MyGame#22)
  hud_icons_all every HUD button's icon, the learned book's move included, the same on floor 2 as on floor 1
  carried_works the book's move, carried to floor 2, starts from its button there
  boss_chase_resumes  the boss's chase, its move stopped from outside its mover, moves again within a second
                (AbilityStrategySystem 0.19; before it, the boss stood punching the air until hit)
  boss_enraged_punches  the boss enraged (its self effect after a mark) punches non-stop as it slowly chases, from
                beyond 900 cm too (the user's design; before it, it only chased out there)
  boss_leaves_wall    the boss pressed to its room's far wall, where the navmesh stops 88 cm short, walks out of it
                (the project's nav search reaches 100 cm; at the engine's 50 it never walked again)
  boss_leaves_pillar  the boss on top of a pillar, as an uppercut can throw it, walks off and chases on the floor (#50)
  boss_leaves_pillar_swinging  put up there in the middle of its punches, the player right below: down within 2 s (in
                reach as the pattern measures it, along the ground, it stayed 4 s punching the air when only a chase
                looked for the way down)
  boss2_leaves_pillar  the second boss up there, the player 4 m away: its circle and its walk in find no point to go to
"""
import json

import mygame
from mygame import floor_z, objects, tool, wait_game, wait_loaded, wait_until

BOSS = "/Game/Blueprints/Chars/Boss1/BP_Boss1.BP_Boss1_C"
PICKUP, TILE_MASTER = "/Script/MyGame.Pickup", "/Script/MyGame.TileMaster"
SUMMON = "/Game/Blueprints/Chars/Boss1/AT_Boss1_BossSummon1"
BOSS2 = "/Game/Blueprints/Chars/Boss2/BP_Boss2.BP_Boss2_C"
SELF_BUFF = "/Game/Blueprints/Chars/Boss1/AT_Boss1_BossSelfDebuff"
ALL_SLOTS = "0,1,2,3,10,11,12,20,21,22"  # EInput: the buttons and their Super and Ultra versions

BOOK, ITEM = "/Game/Blueprints/Items/DA_LearnTat", "/Game/Blueprints/Items/DA_ItemFireHands"
results = {}


def check(name, ok, detail=""):
    results[name] = {"pass": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + name, detail)


def state_when(cond):
    """A condition for wait_until: the run state, once cond(state) holds."""
    def check():
        s = tool("run_state")
        return s if cond(s) else None
    return check


def room_of(at, size):
    return [round(at[0] / size[0]), round(at[1] / size[1])]


def clear_floor(level):
    """Kill the boss room's enemies, stand on the flag; returns the player's location just after."""
    size = level["tile_size"]
    loc = objects("Goal", ["K2_GetActorLocation"])[0]["properties"]["K2_GetActorLocation"]
    goal = [loc["x"], loc["y"], loc["z"]]
    room = room_of(goal, size)
    tool("set_player_attribute", attribute="Defense", value=1000.0)
    tool("teleport_player", x=room[0] * size[0], y=room[1] * size[1], z=goal[2] + 150)
    wait_game(1.5)
    for c in tool("list_characters"):
        if c["team"] == 1 and c.get("health", 0) > 0 and room_of(c["location"], size) == room:
            tool("kill_character", actor_path=c["path"])
    wait_game(2)
    tool("teleport_player", x=goal[0], y=goal[1], z=goal[2] + 100)
    wait_game(1.0)


def summon_doored(state):
    """A boss summons inside an uncleared doored room (the level suite's doored-room pick): the summons hold its doors."""
    size = state["tile_size"]
    door_edges = {(round(d["at"][0] / size[0], 1), round(d["at"][1] / size[1], 1)) for d in state["doors"]}

    def door_count(c):
        cx, cy = c
        return sum(e in door_edges for e in ((cx + 0.5, cy), (cx - 0.5, cy), (cx, cy + 0.5), (cx, cy - 0.5)))
    rooms = sorted((m for m in state["tile_masters"]
                    if door_count(m["coord"]) and state["enemies"].get(",".join(map(str, m["coord"])), 0) > 0),
                   key=lambda m: (-door_count(m["coord"]), m["coord"]))
    if not rooms:
        return {"room": None}
    room = rooms[0]["coord"]
    cx, cy = room[0] * size[0], room[1] * size[1]
    z = floor_z(cx, cy) + 100.0
    for a, v in (("MaxHealth", 1000.0), ("Health", 1000.0), ("Defense", 1000.0)):
        tool("set_player_attribute", attribute=a, value=v)
    tool("teleport_player", x=cx, y=cy, z=z)
    wait_game(1.0)
    lying = lambda: sorted(p["item"] for p in tool("pickups"))
    placed, lay_before = set(tool("actors_of_class", class_path=PICKUP)), lying()
    in_room = lambda: [c for c in tool("list_characters") if c["team"] == 1 and c.get("health", 0) > 0 and room_of(c["location"], size) == room]
    own = [c["path"] for c in in_room()]
    locked = all(not d["open"] for d in tool("level_state")["doors"])
    for c in own:  # frozen, so the room's fight doesn't run while the summons are counted
        tool("set_ai_enabled", actor_path=c, enabled=False, show_player=False)
    boss = tool("spawn_enemy", class_path=BOSS, x=cx + 200.0, y=cy, z=z + 50.0, yaw=180.0)["path"]
    tool("ai_target", actor_path=boss, set_player=True)
    tool("activate_ability_template", actor_path=boss, template_path=SUMMON)
    wait_game(1.0)
    summons = [c["path"] for c in in_room() if c["path"] not in own and c["path"] != boss]
    for c in summons:
        tool("set_ai_enabled", actor_path=c, enabled=False, show_player=False)
    for c in own:
        tool("kill_character", actor_path=c)
    wait_game(2.0)
    held = all(not d["open"] for d in tool("level_state")["doors"])
    for c in summons:
        tool("kill_character", actor_path=c)
    wait_game(2.0)
    opened = all(d["open"] or d["locked"] for d in tool("level_state")["doors"])  # the boss's waits for its key
    tool("destroy_actor", actor_path=boss)  # a boss spawned in no room
    # the room's reward lies there now
    reward = [i for i in set(lying()) if i.startswith("DA_Learn") and lying().count(i) > lay_before.count(i)]
    table = next(m for m in tool("actors_of_class", class_path=TILE_MASTER) if tool("roll_loot", actor_path=m, rolls=1)["table"])
    given = lambda: tool("roll_loot", actor_path=table, rolls=40)["counts"]
    while_there = given()
    for path in set(tool("actors_of_class", class_path=PICKUP)) - placed:
        tool("destroy_actor", actor_path=path)
    results["reward"] = {"reward": reward, "while_there": while_there, "once_gone": given()}
    return {"room": room, "own": len(own), "summoned": len(summons), "locked_on_entry": locked,
            "held_by_summons": held, "open_after_summons": opened}


def boss_chase_resumes(level):
    """The floor's boss chases the player across its room; its move is stopped from outside its mover (what an invalid
    path or another system's StopMovement does); within a second it moves again and closes in. Before
    AbilityStrategySystem 0.19 the chase's command went on running with its path following idle: the boss stood,
    punching the air, until a hit cut it (seed 1401's boss in its last phase)."""
    size = level["tile_size"]
    boss = next(c for c in tool("list_characters") if c["class"] == "BP_Boss1_C")
    path, (bx, by, bz) = boss["path"], boss["location"]
    # boss_stranded left it frozen at home: woken only now, or it walks off before its home is read, and dies elsewhere
    tool("set_ai_enabled", actor_path=path, enabled=True)
    cx, cy = room_of([bx, by], size)[0] * size[0], room_of([bx, by], size)[1] * size[1]
    for a, v in (("MaxHealth", 1000.0), ("Health", 1000.0), ("Defense", 1000.0)):
        tool("set_player_attribute", attribute=a, value=v)
    # the tile's corner farthest from the boss, inside its walls
    px, py = max(((cx + sx * (size[0] / 2 - 250.0), cy + sy * (size[1] / 2 - 250.0)) for sx in (-1, 1) for sy in (-1, 1)),
                 key=lambda p: (p[0] - bx) ** 2 + (p[1] - by) ** 2)
    tool("teleport_player", x=px, y=py, z=floor_z(px, py) + 100.0)
    tool("ai_target", actor_path=path, set_player=True)
    dist = lambda: ((lambda b, p: ((b[0] - p[0]) ** 2 + (b[1] - p[1]) ** 2) ** 0.5)(
        next(c for c in tool("list_characters") if c["path"] == path)["location"], player_pos()))
    try:
        chasing = wait_until(lambda: tool("ai_move", actor_path=path)["status"] == "Moving" or None, timeout=5.0)
    except Exception:
        chasing = None
    wait_game(0.5)
    before = dist()
    stopped = tool("ai_move", actor_path=path, stop=True)["status"]
    wait_game(1.0)
    after = tool("ai_move", actor_path=path)
    closer = before - dist()
    # enraged (its self effect: status.buffedrange, the 14 s after a mark), it punches non-stop as it slowly chases,
    # wherever the player is (the user's design, 2026-11-24; before it, nothing beyond 900 cm)
    # the boss in one corner of its room, the player in the opposite one: about 17 m apart
    corner = lambda sx, sy: (cx + sx * (size[0] / 2 - 250.0), cy + sy * (size[1] / 2 - 250.0))
    (qx, qy), (px, py) = corner(-1, -1), corner(1, 1)
    tool("teleport_actor", actor_path=path, x=qx, y=qy, z=floor_z(qx, qy) + 100.0)
    tool("teleport_player", x=px, y=py, z=floor_z(px, py) + 100.0)
    tool("activate_ability_template", actor_path=path, template_path=SELF_BUFF)
    wait_game(1.0)
    enraged, seen = [], []
    for _ in range(8):
        wait_game(0.5)
        seen.append((round(dist()), tool("ai_move", actor_path=path)["speed"]))
        if dist() > 900:
            enraged.append((tool("character_state", actor_path=path)["montage"] or "", tool("ai_move", actor_path=path)["speed"]))
    # left to the floor clear's kill as before, from where it stood (its loot drops there, not by the flag)
    tool("ai_target", actor_path=path, clear=True)
    tool("set_ai_enabled", actor_path=path, enabled=False, show_player=False)
    tool("teleport_actor", actor_path=path, x=bx, y=by, z=bz)
    return {"chasing": bool(chasing), "stopped": stopped, "after": after, "closed_cm": round(closer), "start_cm": round(before),
            "enraged_far": len(enraged), "enraged_punching": sum("Punch" in m for m, _ in enraged),
            "enraged_moving": sum(v > 0 for _, v in enraged), "enraged_seen": seen}


def boss_stranded(level):
    """The first boss where a hit can leave it with no path to the player: pressed into its room's corner at the far
    wall, then on top of the 4 m pillar beside it. Each time, every half second for 4 s: how much closer to the player
    it is, its height, and its path following's status and speed. Then on the pillar in the middle of its punches, and
    the second boss there: the seconds each takes to come down."""
    size = level["tile_size"]
    boss = next(c for c in tool("list_characters") if c["class"] == "BP_Boss1_C")
    path, (bx, by, bz) = boss["path"], boss["location"]
    cx, cy = room_of([bx, by], size)[0] * size[0], room_of([bx, by], size)[1] * size[1]
    at = lambda: next(c for c in tool("list_characters") if c["path"] == path)["location"]
    for a, v in (("MaxHealth", 1000.0), ("Health", 1000.0), ("Defense", 1000.0)):
        tool("set_player_attribute", attribute=a, value=v)
    px, py = cx - size[0] / 2 + 250.0, cy - size[1] / 2 + 250.0  # the near corner across the room
    pillar = floor_z(cx + 400.0, cy + 700.0, from_z=700.0)
    out = {"pillar": round(pillar)}
    # the walls' faces are 20 cm inside the tile's edge, and the boss's capsule 36 cm wide
    for name, x, y, z in (("wall", cx + size[0] / 2 - 56.3, cy + size[1] / 2 - 56.4, floor_z(cx + size[0] / 2 - 56.3, cy + size[1] / 2 - 56.4)),
                          ("pillar_top", cx + 400.0, cy + 700.0, pillar)):
        tool("teleport_player", x=px, y=py, z=floor_z(px, py) + 100.0)
        tool("teleport_actor", actor_path=path, x=x, y=y, z=z + 100.0)
        tool("ai_target", actor_path=path, set_player=True)
        before = ((x - px) ** 2 + (y - py) ** 2) ** 0.5
        seen = []
        for _ in range(8):
            wait_game(0.5)
            move, a = tool("ai_move", actor_path=path), at()
            seen.append((round(before - ((a[0] - px) ** 2 + (a[1] - py) ** 2) ** 0.5), round(a[2]), move["status"], round(move["speed"])))
        out[name] = {"closed_cm": seen[-1][0], "z": seen[-1][1], "seen": seen}
    def lands(who, seconds=5.0):
        """The seconds it takes to come down from the pillar, None if it doesn't."""
        for i in range(int(seconds / 0.25)):
            wait_game(0.25)
            if next(c for c in tool("list_characters") if c["path"] == who)["location"][2] < pillar:
                return (i + 1) * 0.25
        return None

    # in the middle of its punches: beside the player first, then up there with the player right below
    x, y = cx + 400.0, cy + 700.0
    tool("teleport_player", x=x - 200.0, y=y, z=floor_z(x - 200.0, y) + 100.0)
    tool("teleport_actor", actor_path=path, x=x - 300.0, y=y, z=floor_z(x - 300.0, y) + 100.0)
    try:
        swing = wait_until(lambda: tool("character_state", actor_path=path)["montage"], timeout=6.0)
    except Exception:
        swing = None
    tool("teleport_actor", actor_path=path, x=x, y=y, z=pillar + 100.0)
    out["swinging"] = {"montage": swing, "down_s": lands(path)}
    tool("ai_target", actor_path=path, clear=True)
    tool("set_ai_enabled", actor_path=path, enabled=False, show_player=False)
    # at a standstill first: put home on the run it slides on up to 20 cm, and its loot falls within reach of the flag
    wait_game(0.5)
    tool("teleport_actor", actor_path=path, x=bx, y=by, z=bz)

    # the second boss, a fresh one
    tool("teleport_player", x=x - 300.0, y=y - 300.0, z=floor_z(x - 300.0, y - 300.0) + 100.0)
    second = tool("spawn_enemy", class_path=BOSS2, x=x, y=y, z=pillar + 100.0, seed=1)["path"]
    wait_game(0.3)
    tool("set_ai_enabled", actor_path=second, enabled=True)
    tool("ai_target", actor_path=second, set_player=True)
    down = lands(second)
    lines = tool("pattern_state", actor_path=second)["lines"]
    wait_game(1.0)
    out["boss2"] = {"down_s": down, "goes_on": tool("pattern_state", actor_path=second, log_from=lines)["log"][:4]}
    tool("destroy_actor", actor_path=second)
    return out


def player_pos():
    return next(c["location"] for c in tool("list_characters") if c["team"] == 0)


def suite(ctx):
    """Each step of the loop checked in turn."""
    mygame.use(ctx)
    ctx.reset()
    run_all()
    (ctx.out / "loop.json").write_text(json.dumps(results, indent=1))
    checked = {k: v for k, v in results.items() if isinstance(v, dict) and "pass" in v}
    problems = [f"{k}: {v['detail']}" for k, v in checked.items() if not v["pass"]]
    return {"ok": not problems, "checks": len(checked), "problems": problems, "files": {"loop.json": None}}


def run_all():
    results.clear()
    floor1 = wait_loaded()
    summon = summon_doored(floor1)
    results["summon"] = summon
    check("summon_doored", summon["room"] and summon["summoned"] > 0 and summon["locked_on_entry"] and summon["held_by_summons"]
          and summon["open_after_summons"], summon)
    once = results["reward"]
    check("reward_once", len(once["reward"]) == 1 and once["reward"][0] not in once["while_there"] and once["reward"][0] in once["once_gone"], once)
    # before the enraged check below: enraged, the punches' own steps carry it out of both places with no path at all
    stranded = boss_stranded(floor1)
    results["stranded"] = stranded
    for place in ("wall", "pillar_top"):  # at its chase's own speed (300), not the enraged 60
        stranded[place]["walked"] = stranded[place]["closed_cm"] > 200 and max(v for *_, v in stranded[place]["seen"]) > 200
    check("boss_leaves_wall", stranded["wall"]["walked"], stranded["wall"])
    check("boss_leaves_pillar", stranded["pillar"] > 300 and stranded["pillar_top"]["z"] < stranded["pillar"]
          and stranded["pillar_top"]["walked"], stranded["pillar_top"])
    check("boss_leaves_pillar_swinging", stranded["swinging"]["montage"] and (stranded["swinging"]["down_s"] or 99) <= 2.0, stranded["swinging"])
    check("boss2_leaves_pillar", stranded["boss2"]["down_s"] and stranded["boss2"]["goes_on"], stranded["boss2"])
    chase = boss_chase_resumes(floor1)
    results["chase"] = chase
    check("boss_chase_resumes", chase["chasing"] and chase["stopped"] == "Idle" and chase["after"]["status"] == "Moving"
          and chase["closed_cm"] > 100, chase)
    check("boss_enraged_punches", chase["enraged_far"] >= 4 and chase["enraged_punching"] >= chase["enraged_far"] - 1
          and chase["enraged_moving"] >= chase["enraged_far"] - 1, chase)
    start = tool("run_state")
    results["start"] = start
    starting_moves = start["abilities"]

    # a run in progress: a book learned, an item picked up, some damage taken
    tool("learn_item_abilities", item_asset_path=BOOK)
    tool("give_item", item_asset_path=ITEM)
    tool("set_player_attribute", attribute="Health", value=70.0)
    before = tool("run_state")

    # each starting move's button shows that move's icon (the HUD sets them from the abilities' UI data)
    icons = tool("hud_ability_icons", slots="0,1,3")
    check("hud_icons", icons == {"0": "punch", "1": "kick", "3": "jump"}, icons)
    icons_floor1 = tool("hud_ability_icons", slots=ALL_SLOTS)  # every button, the book's move (Super Kick) included

    # the HUD's buttons follow the device: keys on keyboard (from the mapping context), pictures on a gamepad
    shown = {dev: tool("hud_hotkeys", device=dev)["buttons"] for dev in ("keyboard", "gamepad")}
    visible = [n for n, b in shown["keyboard"].items() if b["visible"] != "HIDDEN"]
    keys_ok = all(shown["keyboard"][n]["shows"] == "keys" and shown["keyboard"][n]["keys"] for n in visible)
    pads_ok = all(b["shows"] == "gamepad" for b in shown["gamepad"].values())
    check("hud_hotkeys", visible and keys_ok and pads_ok,
          {shown["keyboard"][n]["slot"]: shown["keyboard"][n]["keys"] for n in visible})

    clear_floor(floor1)
    p0 = player_pos()
    tool("move_input", forward=1.0, right=1.0)
    wait_game(1.5)
    tool("move_input", forward=0.0, right=0.0)
    p1 = player_pos()
    moved = ((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2) ** 0.5
    check("no_control", moved < 1.0, f"moved {moved:.0f} after the flag")

    floor2_state = wait_until(state_when(lambda s: s["floor"] == 2 and s["player"]), timeout=40, every=1.0, what="floor 2 with its player")
    floor2 = wait_loaded()
    results["floor2"] = floor2_state
    check("floor_clear", floor2_state and floor2_state["floor"] == 2 and len(floor2["tiles"]) == len(floor1["tiles"]) + 1,
          f'floor {floor2_state and floor2_state["floor"]}, tiles {len(floor1["tiles"])} -> {len(floor2["tiles"])}')
    check("carry_over", floor2_state["items"] == before["items"] and floor2_state["abilities"] == before["abilities"]
          and abs(floor2_state["player"]["Health"] - 70.0) < 0.5,
          f'items {floor2_state["items"]}, health {floor2_state["player"]["Health"]}, '
          f'moves kept {floor2_state["abilities"] == before["abilities"]}')
    # the bosses take the floors in turn: the first floor ends in the first boss's room, the second in the second's,
    # with the second boss in it
    boss_rooms = {n: sorted(t["map"] for t in level["tiles"] if "Boss" in t["map"]) for n, level in (("floor1", floor1), ("floor2", floor2))}
    boss_rooms["in_play"] = sorted(c["class"] for c in tool("list_characters") if "Boss" in c["class"])
    results["bosses"] = boss_rooms
    check("boss_by_floor", boss_rooms == {"floor1": ["TileBoss01"], "floor2": ["TileBoss02"], "in_play": ["BP_Boss2_C"]}, boss_rooms)
    icons_floor2 = tool("hud_ability_icons", slots=ALL_SLOTS)
    results["icons"] = {"floor1": icons_floor1, "floor2": icons_floor2}
    check("hud_icons_all", icons_floor1 == icons_floor2 and icons_floor1.get("11"), {"floor1": icons_floor1, "floor2": icons_floor2})
    # the carried book's move starts from its button on floor 2 (Super + Kick)
    tool("run_timeline", spec=json.dumps({"dummy": None, "duration": 1.0, "settle": 0.0, "settle_fixed": True,
                                          "inputs": [[0.0, "call", "press_input", {"button": "Super", "pressed": True}],
                                                     [0.1, "call", "press_input", {"button": "Kick", "pressed": True}],
                                                     [0.16, "call", "press_input", {"button": "Kick", "pressed": False}],
                                                     [0.4, "call", "press_input", {"button": "Super", "pressed": False}]]}))
    started = wait_until(lambda: (r := tool("timeline_result"))["done"] and r, timeout=60, every=0.1, what="the carried move")["result"]["abilities"]
    check("carried_works", "AT_Abilities_Tat" in started, started)

    # death
    player = next(c["path"] for c in tool("list_characters") if c["team"] == 0)
    tool("kill_character", actor_path=player)
    over = wait_until(state_when(lambda s: "WBP_GameOver_C" in s["widgets"]), timeout=15, every=1.0, what="the game over screen")
    results["game_over"] = over
    check("game_over", over and "WBP_GameOver_C" in over["widgets"], f'widgets {over and over["widgets"]}')

    # new run from the game over screen
    tool("run_action", action="start_new_run")
    # the floor reloads: the new level has no game over screen (the old one kept it, and its player, until it went)
    fresh = wait_until(state_when(lambda s: s["player"] and s["map"] == "LevelPersistent" and "WBP_GameOver_C" not in s["widgets"]),
                       timeout=40, every=1.0, what="a new run after game over")
    wait_loaded()
    fresh = tool("run_state")
    results["new_run"] = fresh
    check("new_run", fresh["floor"] == 1 and fresh["items"] == [] and fresh["abilities"] == starting_moves
          and fresh["player"]["Health"] == fresh["player"]["MaxHealth"],
          f'floor {fresh["floor"]}, items {fresh["items"]}, health {fresh["player"]["Health"]}, '
          f'starting moves {fresh["abilities"] == starting_moves}')

    # menu and back
    tool("run_action", action="quit_to_main_menu")
    menu = wait_until(state_when(lambda s: s["map"] == "MainMenu"), timeout=40, every=1.0, what="the main menu")
    results["menu"] = menu
    tool("run_action", action="start_new_run")
    back = wait_until(state_when(lambda s: s["map"] == "LevelPersistent" and s["player"]), timeout=40, every=1.0, what="a run from the menu")
    check("menu", menu and menu["map"] == "MainMenu" and back and back["map"] == "LevelPersistent",
          f'{menu and menu["map"]} -> {back and back["map"]}, widgets in menu {menu and menu["widgets"]}')
    modes = {"floor 2": floor2_state["input_mode"], "game over": over and over["input_mode"],
             "new run": fresh["input_mode"], "main menu": menu and menu["input_mode"], "run from menu": back and back["input_mode"]}
    check("input_mode", all((modes[k] or "").startswith("Game Only") for k in ("floor 2", "new run", "run from menu")),
          str({k: v and v.split(" (")[0] for k, v in modes.items()}))

    return results

