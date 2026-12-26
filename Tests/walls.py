"""Shots and walls (MyGame#7): a shot ends at the first wall, box or pillar in its way. On seed 6032, at the wall between the
start room and the closed room beside it (40 cm thick, its middle at x = 700). Every enemy is a fresh one, frozen; each shot
is started by hand.

  open          with nothing between, each shot hits: the player's fireball, the wizard's, the gunner's
  back_to_wall  so it does an enemy with his back to the wall: its last stretch counts too
  wall          from 3 m, from 1 m and from hard against the wall, nothing reaches someone pressed to its other side, or 3 m
                behind it
  gone          and the shot never gets past the wall's near side
  box           nor does it reach someone behind a box 2 m high
  platform      but it clears the edge of one 1 m high, and hits who stands on it
  door_shut     nothing gets through the boss's locked door either way (the player outside)
  door_open     and once it is open, the same shots hit
"""
import json

import mygame
import knockdown as kd
from mygame import game_time, objects, start_run, tool, wait_game

WALL, Y = 700.0, 1500.0
TOUCHING = 57.0  # from the wall's middle: its 20 cm and the 36 of a body, and one more
FIREBALL = "/Game/Blueprints/Items/DA_LearnFireball"
SHOT = "/Script/MyGame.MyProjectile"
SHOOTERS = {"wizard": (f"{kd.CHARS}/EWizard/BP_EnemyWizard", f"{kd.CHARS}/EWizard/AT_EWizard_Cast1"),
            "gunner": (f"{kd.CHARS}/EGunner/BP_EnemyGunner", f"{kd.CHARS}/Boss2/AT_Boss2_Shot")}
BOX = ("Tile01-08", 500.0, 600.0)  # the middle of its left side in the room, 2 m high


def shot(who, at, target, seconds=2.4):
    """The shot of `who` (the player or a SHOOTERS key) standing at `at` toward `target`, where the one shot at stands: the
    health it took, and where along the way it was first and last seen (None: it was over within two frames, or never was)."""
    axis = 0 if abs(target[0] - at[0]) > abs(target[1] - at[1]) else 1
    yaw = (0.0 if axis == 0 else 90.0) + (0.0 if target[axis] > at[axis] else 180.0)
    # far off first: nobody is spawned where he still stands
    kd.setup()
    enemy = kd.spawn(kd.PUNCHER[0], *target, yaw + 180.0) if who == "player" else kd.spawn(SHOOTERS[who][0], *at, yaw)
    kd.setup(at if who == "player" else target, yaw if who == "player" else yaw + 180.0)
    hit = enemy if who == "player" else kd.PLAYER[0]
    health = lambda: tool("character_state", actor_path=hit)["health"]
    before, way = health(), []
    if who == "player":
        tool("press_input", button="Cast", pressed=True)
    else:
        tool("activate_ability_template", actor_path=enemy, template_path=SHOOTERS[who][1])
    end = game_time() + seconds
    # until it is over, or he never shot
    while game_time() < end and (not way or flying):
        wait_game(1 / 60)
        tool("press_input", button="Cast", pressed=False)
        flying = [o["properties"]["K2_GetActorLocation"]["xy"[axis]] for o in objects("MyProjectile", ["K2_GetActorLocation"])]
        way += [abs(f - at[axis]) for f in flying]
    lost = round(before - health(), 1)
    tool("destroy_actor", actor_path=enemy)
    for path in tool("actors_of_class", class_path=SHOT):
        tool("destroy_actor", actor_path=path)
    return dict(lost=lost, seen=[round(min(way)), round(max(way))] if way else None)


def through_the_door(level):
    """The boss's door, from 2 m outside it to 2 m inside: (outside, inside)."""
    sx, sy = level["tile_size"]
    door = next(d["at"] for d in level["doors"] if d["locked"])
    boss = next(t["coord"] for t in level["tiles"] if "Boss" in t["map"])
    axis = 0 if abs(door[0] / sx % 1 - 0.5) < 0.1 else 1  # it stands on the edge between two tiles
    way = 1 if boss[axis] * level["tile_size"][axis] > door[axis] else -1
    spot = lambda off: tuple(v + (off * way if i == axis else 0.0) for i, v in enumerate(door))
    return spot(-200.0), spot(200.0)


def behind_a_box(level):
    """Someone on each side of the box, along y: where the floor is its own height again past it."""
    room, x, y = BOX
    cell = next(t["coord"] for t in level["tiles"] if t["map"] == room)
    x, y = cell[0] * level["tile_size"][0] + x, cell[1] * level["tile_size"][1] + y
    floor = lambda d: tool("floor_height", x=x, y=y + d, from_z=600.0).get("z", -1e9)
    free = lambda d: all(abs(floor(d + e)) < 3 for e in (-40, 0, 40))
    near, far = (next((d for d in range(0, 700 * way, 25 * way) if free(d)), None) for way in (-1, 1))
    return (x, y + near), (x, y + far), floor(100)


def suite(ctx):
    mygame.use(ctx)
    checks, problems, record = 0, [], {}

    def check(name, ok, seen):
        nonlocal checks
        checks += 1
        record[name] = seen
        print(f"  {'PASS' if ok else 'FAIL'} {name}: {seen}", flush=True)
        if not ok:
            problems.append(f"{name}: {seen}")

    level = start_run(6032)
    kd.PLAYER[0] = next(c["path"] for c in tool("list_characters") if c["team"] == 0)
    # killed, not taken away: a room sets all of its enemies on the player at the first hit in it, and would look for them
    for c in tool("list_characters"):
        if c["team"] != 0:
            tool("kill_character", actor_path=c["path"])
    tool("learn_item_abilities", item_asset_path=FIREBALL)
    who = ["player", *SHOOTERS]
    here = lambda away: (WALL - away, Y)
    there = lambda away: (WALL + away, Y)
    seen = {w: shot(w, here(400.0), here(200.0)) for w in who}
    check("open", all(s["lost"] > 0 for s in seen.values()), seen)
    seen = {w: shot(w, here(TOUCHING + 200.0), here(TOUCHING)) for w in who}
    check("back_to_wall", all(s["lost"] > 0 for s in seen.values()), seen)
    seen = {f"{w} from {round(a)} at {round(b)}": shot(w, here(a), there(b)) for w in who for a, b in ((300.0, TOUCHING), (100.0, TOUCHING), (TOUCHING, TOUCHING), (TOUCHING, 300.0))}
    check("wall", not any(s["lost"] for s in seen.values()), {k: s["lost"] for k, s in seen.items()})
    # as far as the wall's near side from where he stands, for those in the air long enough to be seen
    past = {k: s["seen"] for k, s in seen.items() if s["seen"] and s["seen"][1] > float(k.split()[2]) - 20.0}
    check("gone", not past and all(seen[f"{w} from 300 at 57"]["seen"] for w in who), dict(past=past, seen={k: s["seen"] for k, s in seen.items()}))
    near, far, high = behind_a_box(level)
    seen = {w: shot(w, near, far) for w in who}
    check("box", 195 <= high <= 205 and all(s["seen"] and not s["lost"] for s in seen.values()), dict(near=near, far=far, high=high, **seen))
    seen = {w: shot(w, (50.0, -800.0), (250.0, -800.0)) for w in who}
    check("platform", all(s["lost"] > 0 for s in seen.values()), seen)
    outside, inside = through_the_door(level)
    both = lambda: {w: shot(w, *((outside, inside) if w == "player" else (inside, outside))) for w in who}
    seen = both()
    check("door_shut", not any(s["lost"] for s in seen.values()), dict(outside=outside, inside=inside, **seen))
    tool("add_fact", tag="fact.bosskey", count=1)
    wait_game(0.5)
    seen = both()
    check("door_open", all(s["lost"] > 0 for s in seen.values()), dict(doors=[d for d in tool("level_state")["doors"] if not d["open"]], **seen))
    (ctx.out / "walls.json").write_text(json.dumps(record, indent=1))
    return {"ok": not problems, "checks": checks, "problems": problems, "files": {}}
