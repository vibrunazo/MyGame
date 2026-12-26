"""Walls, shots and hits (MyGame#7, #25): a shot ends at the first wall, box or pillar in its way, no hit reaches through one, and an enemy
who doesn't see the player attacks once he has walked round. On seed 6032, at the wall between the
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
  punches       the player's punch, an enemy's, the kicker's kick and the breaker's swipe hit in the open, and nobody pressed to the
                wall's other side
  walks_round   every kind of enemy, his AI on, 70 cm from the player with the wall between: he starts no move from behind it, comes
                round through the door and hits him with nothing between them
  corner        so do the shooters the other way, where they stop just as they see him past the door's corner
  cover         so does every kind round the corner of a box 2 m high
  no_way        with the boss's shut door between, no way round, he starts no move
  spawners      the box an enemy spawned from is no wall, to a hit or to sight
"""
import json
import math

import mygame
import knockdown as kd
from mygame import game_time, objects, start_run, tool, wait_game

WALL, Y = 700.0, 1500.0
ROUND_Y = 1700.0  # nearer to the door in it, at y = 2000
TOUCHING = 57.0  # from the wall's middle: its 20 cm and the 36 of a body, and one more
FIREBALL = "/Game/Blueprints/Items/DA_LearnFireball"
SHOT = "/Script/MyGame.MyProjectile"
SHOOTERS = {"wizard": (f"{kd.CHARS}/EWizard/BP_EnemyWizard", f"{kd.CHARS}/EWizard/AT_EWizard_Cast1"),
            "gunner": (f"{kd.CHARS}/EGunner/BP_EnemyGunner", f"{kd.CHARS}/Boss2/AT_Boss2_Shot")}
BOX = ("Tile01-08", (500.0, 400.0), (200.0, 800.0))  # a spot in front of the box in its corner and one round its side, from its middle


def facing(at, target):
    """The yaw from one to the other."""
    return math.degrees(math.atan2(target[1] - at[1], target[0] - at[0]))


def shot(who, at, target, seconds=2.4):
    """The shot of `who` (the player or a SHOOTERS key) standing at `at` toward `target`, where the one shot at stands: the
    health it took, and where along the way it was first and last seen (None: it was over within two frames, or never was)."""
    yaw = facing(at, target)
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
        flying = [o["properties"]["K2_GetActorLocation"] for o in objects("MyProjectile", ["K2_GetActorLocation"])]
        # along the line of fire: the gunner's pellets fan out
        way += [((f["x"] - at[0]) * (target[0] - at[0]) + (f["y"] - at[1]) * (target[1] - at[1])) / math.dist(at, target) for f in flying]
    lost = round(before - health(), 1)
    tool("destroy_actor", actor_path=enemy)
    for path in tool("actors_of_class", class_path=SHOT):
        tool("destroy_actor", actor_path=path)
    return dict(lost=lost, seen=[round(min(way)), round(max(way))] if way else None)


# who hits, with what, from how far between the two middles
BLOWS = {"player": None, "enemy": kd.PUNCHER, "kicker": kd.KICKER, "breaker": (f"{kd.CHARS}/EBreaker/BP_EnemyBreaker", f"{kd.CHARS}/Boss2/AT_Boss2_Swipe")}
KINDS = ("EMelee1/BP_Enemy1", "EMelee2/BP_Enemy2", "EMelee3/BP_Enemy3", "EKicker/BP_EnemyKicker", "EWizard/BP_EnemyWizard", "EGunner/BP_EnemyGunner",
         "ELeaper/BP_EnemyLeaper", "EBreaker/BP_EnemyBreaker")


def blow(who, at, target):
    """The health a melee move of `who` takes from the one at `target`."""
    kd.setup()
    yaw = facing(at, target)
    enemy = kd.spawn((BLOWS[who] or kd.PUNCHER)[0], *(target if who == "player" else at), yaw + (180.0 if who == "player" else 0.0))
    kd.setup(at if who == "player" else target, yaw + (0.0 if who == "player" else 180.0))
    player, him = kd.play(kd.tap("Punch", 0.0) if who == "player" else kd.use(0.0, enemy, BLOWS[who][1]), 1.2, enemy)
    tool("destroy_actor", actor_path=enemy)
    return (him if who == "player" else player).lost()


def comes_round(kind, here, there, seconds=8.0):
    """The player at `here`, him at `there`, his AI on: whether he hits the player, after how long, whether anything stood between
    them then, and the moves he made while something did."""
    yaw = facing(here, there)
    kd.setup(here, yaw)
    enemy = kd.spawn(f"{kd.CHARS}/{kind}", *there, yaw + 180.0)
    tool("set_ai_enabled", actor_path=enemy, enabled=True, show_player=False)
    tool("ai_target", actor_path=enemy, set_player=True)
    blind, health, start, hit, wall = set(), 1000.0, game_time(), False, False
    while game_time() < start + seconds and not hit:
        wait_game(0.1)
        move, wall = tool("character_state", actor_path=enemy)["montage"], tool("wall_between", one=enemy, other=kd.PLAYER[0])["wall"]
        if move and wall:
            blind.add(move)
        hit = tool("character_state", actor_path=kd.PLAYER[0])["health"] < health
    tool("destroy_actor", actor_path=enemy)
    return dict(hit=hit, after=round(game_time() - start, 1), wall=wall, blind=sorted(blind))


def through_the_door(level):
    """The boss's door: the spots 2 m outside it and inside, then the two hard against it."""
    sx, sy = level["tile_size"]
    door = next(d["at"] for d in level["doors"] if d["locked"])
    boss = next(t["coord"] for t in level["tiles"] if "Boss" in t["map"])
    axis = 0 if abs(door[0] / sx % 1 - 0.5) < 0.1 else 1  # it stands on the edge between two tiles
    way = 1 if boss[axis] * level["tile_size"][axis] > door[axis] else -1
    spot = lambda off: tuple(v + (off * way if i == axis else 0.0) for i, v in enumerate(door))
    return spot(-200.0), spot(200.0), spot(-TOUCHING), spot(TOUCHING)


def behind_a_box(level):
    """In one room, someone in front of the box and someone round its side: (one, other, the box's height between them)."""
    room, *spots = BOX
    cell = next(t["coord"] for t in level["tiles"] if t["map"] == room)
    near, far = (tuple(c * size + v for c, size, v in zip(cell, level["tile_size"], spot)) for spot in spots)
    floor = lambda x, y: tool("floor_height", x=x, y=y, from_z=600.0).get("z", -1e9)
    assert abs(floor(*near)) < 3 and abs(floor(*far)) < 3, f"no floor at {near} or {far}"
    return near, far, floor((near[0] + far[0]) / 2, (near[1] + far[1]) / 2)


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
    boxes = tool("wall_components", class_path="/Script/MyGame.Spawner")
    check("spawners", boxes["actors"] and not boxes["walls"], boxes)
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
    seen = {w: dict(open=blow(w, here(TOUCHING + 100.0), here(TOUCHING)), wall=blow(w, here(TOUCHING), there(TOUCHING))) for w in BLOWS}
    check("punches", all(s["open"] > 0 and s["wall"] == 0 for s in seen.values()), seen)
    rounds = lambda here, there, kinds=KINDS: {k.split("_")[-1]: comes_round(k, here, there) for k in kinds}
    came = lambda seen: all(s["hit"] and not s["wall"] and not s["blind"] for s in seen.values())
    right, left = (WALL + 70.0, ROUND_Y), (WALL - 70.0, ROUND_Y)
    seen = rounds(right, left)
    check("walks_round", came(seen), seen)
    # from the other side the wizard first sees the player past the door's corner by a hair
    seen = rounds(left, right, [k for k in KINDS if "Wizard" in k or "Gunner" in k])
    check("corner", came(seen), seen)
    near, far, high = behind_a_box(level)
    seen = {w: shot(w, near, far) for w in who}
    check("box", 195 <= high <= 205 and all(s["seen"] and not s["lost"] for s in seen.values()), dict(near=near, far=far, high=high, **seen))
    seen = {w: shot(w, (50.0, -800.0), (250.0, -800.0)) for w in who}
    check("platform", all(s["lost"] > 0 for s in seen.values()), seen)
    # its corner between them: round it they come
    seen = rounds(near, far)
    check("cover", came(seen), seen)
    outside, inside, before, past = through_the_door(level)
    seen = {k.split("_")[-1]: comes_round(k, before, past, 3.0) for k in KINDS}
    check("no_way", all(s["wall"] and not s["hit"] and not s["blind"] for s in seen.values()), seen)
    # the player always outside, the kicker left out: he would send him into the pits there
    both = lambda: ({w: shot(w, *((outside, inside) if w == "player" else (inside, outside))) for w in who},
                    {w: blow(w, *((before, past) if w == "player" else (past, before))) for w in BLOWS if w != "kicker"})
    seen, blows = both()
    check("door_shut", not any(s["lost"] for s in seen.values()) and not any(blows.values()), dict(outside=outside, inside=inside, blows=blows, **seen))
    tool("add_fact", tag="fact.bosskey", count=1)
    wait_game(0.5)
    seen, blows = both()
    check("door_open", all(s["lost"] > 0 for s in seen.values()) and all(blows.values()), dict(blows=blows, doors=[d for d in tool("level_state")["doors"] if not d["open"]], **seen))
    (ctx.out / "walls.json").write_text(json.dumps(record, indent=1))
    return {"ok": not problems, "checks": checks, "problems": problems, "files": {}}
