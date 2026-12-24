"""The boss's key (MyGame#37): his door stays locked until the player has the key from the floor's treasure room.

  locked        on each seed's first floor, one door is locked and shut: the boss's; every other is open, and the floor holds
                one key, on the floor of the treasure room
  door_blocks   the player walks at the locked door: it keeps him out, and he is told where the key is
  room_cleared  a closed room locks and opens the other doors as always; the boss's stays locked
  key_opens     he walks over the key: it is gone, the floor knows it, and the boss's door opens
  boss_room     he walks through that door into the boss's room, which shuts it behind him, unlocked
  next_floor    the next floor's boss door is locked again, and the key isn't carried over
  no_key        a floor that holds no key (its item isn't one, in memory only) doesn't lock the boss's door
"""
import json
import mygame
from mygame import floor_z, start_run, tool, wait_game, wait_loaded, wait_until

SEEDS = (6032, 101, 2024)
KEY = "fact.bosskey"
ITEM = "/Game/Blueprints/Items/DA_BossKey"
LOCKED, TAKEN = ["Locked", "The key is in the treasure room"], ["Boss Key", "The boss's door is open"]


def tile_of(at, size):
    return [round(at[0] / size[0]), round(at[1] / size[1])]


def tile_named(state, part):
    return next((t["coord"] for t in state["tiles"] if part in t["map"]), None)


def boss_door(state):
    """The door on the boss tile's edge."""
    (sx, sy), (cx, cy) = state["tile_size"], tile_named(state, "TileBoss")
    edges = {(round(cx * sx + dx * sx / 2), round(cy * sy + dy * sy / 2)) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}
    return [d for d in state["doors"] if tuple(d["at"]) in edges]


def keys():
    return [p for p in tool("pickups") if p["item"] == "DA_BossKey"]


def walk(forward, right, seconds):
    tool("run_timeline", spec=json.dumps({"dummy": None, "duration": seconds + 0.1, "settle": 0.0, "inputs": [
        [0.05, "call", "move_input", {"forward": forward, "right": right}],
        [seconds, "call", "move_input", {"forward": 0.0, "right": 0.0}]]}))
    wait_until(lambda: tool("timeline_result")["done"], timeout=60, every=0.05, what="the walk")
    return tool("pie_player_state")["location"]


def clear_tile(tile, size):
    for c in tool("list_characters"):
        if c["team"] == 1 and c.get("health", 0) > 0 and tile_of(c["location"], size) == list(tile):
            tool("kill_character", actor_path=c["path"])


def look(state):
    """What is locked on this floor, and where its key is."""
    size, boss = state["tile_size"], boss_door(state)
    found = keys()
    out = {"locked": [d["at"] for d in state["doors"] if d["locked"]], "boss_door": [d["at"] for d in boss],
           "shut": [d["at"] for d in state["doors"] if not d["open"]], "keys": [tile_of(k["at"], size) for k in found],
           "treasure": tile_named(state, "Treasure")}
    out["ok"] = len(boss) == 1 and out["locked"] == out["shut"] == out["boss_door"] and out["keys"] == [out["treasure"]]
    if found:
        x, y, z = found[0]["at"]
        out["above_floor"] = round(z - floor_z(x - 80.0, y))  # beside it: the trace would stop at the pickup itself
        out["ok"] = out["ok"] and 0 <= out["above_floor"] <= 60
    return out


def suite(ctx):
    mygame.use(ctx)
    checks, problems, record = 0, [], {}

    def check(name, ok, seen):
        nonlocal checks
        checks += 1
        record[name] = seen
        print(f"  {'PASS' if ok else 'FAIL'} {name}: {seen}")
        if not ok:
            problems.append(f"{name}: {seen}")

    for seed in reversed(SEEDS):  # the rest plays on the last one, 6032
        state = start_run(seed)
        seen = look(state)
        check(f"locked (seed {seed})", seen["ok"], seen)
    size = state["tile_size"]
    for attribute, value in (("MaxHealth", 1000.0), ("Health", 1000.0), ("Defense", 1000.0)):
        tool("set_player_attribute", attribute=attribute, value=value)
    dx, dy = boss_door(state)[0]["at"]
    # this seed's boss room lies to the right (+Y) of the room before it
    before, boss = tile_of((dx, dy - 200.0), size), tile_of((dx, dy + 200.0), size)
    is_open = lambda: next(d for d in tool("level_state")["doors"] if d["at"] == [dx, dy])

    clear_tile(before, size)
    clear_tile([before[0], before[1] - 1], size)
    z = floor_z(dx, dy - 300.0) + 100.0
    tool("teleport_player", x=dx, y=dy - 300.0, z=z)
    wait_game(0.5)
    at = walk(0.0, 1.0, 1.2)
    texts = tool("world_texts")
    check("door_blocks", tile_of(at, size) == before and dy - 120.0 < at[1] < dy and texts == [LOCKED], dict(stopped=[round(v) for v in at], texts=texts))

    room = next(m["coord"] for m in state["tile_masters"] if m["coord"] == [1, 1])  # the seed's closed fight room
    x, y = room[0] * size[0], room[1] * size[1]
    tool("teleport_player", x=x, y=y, z=floor_z(x, y) + 100.0)
    wait_game(1.0)
    fight = [d["open"] for d in tool("level_state")["doors"]]
    clear_tile(room, size)
    wait_game(2.0)
    after = {tuple(d["at"]): d["open"] for d in tool("level_state")["doors"]}
    others = [v for k, v in after.items() if k != (dx, dy)]
    check("room_cleared", not any(fight) and all(others) and not after[(dx, dy)], dict(in_the_fight=fight, others_after=others, boss_door_after=after[(dx, dy)]))

    kx, ky, _ = keys()[0]["at"]
    tool("teleport_player", x=kx - 250.0, y=ky, z=floor_z(kx - 250.0, ky) + 100.0)
    wait_game(0.5)
    count = tool("add_fact", tag=KEY, count=0)["count"]
    walk(1.0, 0.0, 0.7)
    texts = tool("world_texts")
    door = is_open()
    check("key_opens", count == 0 and not keys() and tool("add_fact", tag=KEY, count=0)["count"] == 1 and door["open"] and not door["locked"] and TAKEN in texts,
          dict(before=count, left=len(keys()), door=door, texts=texts))

    tool("teleport_player", x=dx, y=dy - 300.0, z=z)
    wait_game(0.5)
    at = walk(0.0, 1.0, 1.2)
    door = is_open()
    check("boss_room", tile_of(at, size) == boss and not door["open"] and not door["locked"], dict(at=[round(v) for v in at], tile=tile_of(at, size), door=door))

    tool("run_action", action="next_floor")
    wait_until(lambda: (s := tool("run_state"))["floor"] == 2 and s["player"], timeout=60, every=0.5, what="floor 2 with its player")
    seen = look(wait_loaded())
    seen["carried"] = tool("add_fact", tag=KEY, count=0)["count"]
    check("next_floor", seen["ok"] and seen["carried"] == 0, seen)

    was = tool("set_item_fact", item_asset_path=ITEM, tag="")["was"]
    try:
        state = start_run(6032)
        seen = dict(locked=[d["at"] for d in state["doors"] if d["locked"]], shut=[d["at"] for d in state["doors"] if not d["open"]])
        check("no_key", was == KEY and not seen["locked"] and not seen["shut"], dict(was=was, **seen))
    finally:
        tool("set_item_fact", item_asset_path=ITEM, tag=KEY)
    (ctx.out / "boss_key.json").write_text(json.dumps(record, indent=1))
    return {"ok": not problems, "checks": checks, "problems": problems, "files": {}}
