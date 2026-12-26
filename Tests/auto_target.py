"""Whom the player's moves go at, and the touch controls' one button for jump and dash (UAutoTargetComponent), as in the
user's Aspect of Time. Every enemy is a fresh one of its class, frozen, in the walled start room, which has none of its own.

  nearest       with nothing held the target is the nearest enemy, a ring on the floor under it; one behind a wall never is
  held          a direction held picks the enemy near the point ahead that way over a nearer one
  aim           a punch goes at an enemy beside and behind him; with the auto target off it goes where he looks
  mid_move      a nearer enemy turning up during a move isn't the target until the move is over
  death         when the target dies the next one is it at once; with none left there is none, and no ring
  on_the_floor  with the target on the floor a plain punch goes at the enemy on his feet instead
  button        jump and dash: a dash with no target, where the stick points or he looks; with one, a jump with the stick free or
                toward it, a dash with the stick to the side or away
  leap          that jump lands just before the target, near or far, and the punch down from it hits one on the floor
  ledge         something to jump up onto ahead of the stick, and no enemy: a jump that ends on it
  against_a_box  the same with him right against its side, which stops him until he is over its edge: 1 m and 2 m high, the
                stick free and held
  beside_a_platform  with the target on the floor close to a platform he stands on, or on one he stands before: the jump lands
                beside it, on the same floor
  gap           a pit ahead: a jump that lands past it, or at its edge when it is too wide to clear from there
"""
import json
import math

import mygame
import knockdown as kd
from mygame import floor_z, start_run, tool, wait_game, wait_until

SPOT = (150.0, -300.0)
PUNCHER = kd.PUNCHER[0]
PIT_ROOM = "Tile01-10"  # on seed 101's first floor
HIGH_BOX = ("Tile01-08", 500.0, 600.0)  # on seed 6032's: a box 2 m high, the middle of its left side in the room
at, tap, go = kd.at, kd.tap, kd.go


def spawn(dx, dy, yaw=180.0, health=1000.0):
    return kd.spawn(PUNCHER, SPOT[0] + dx, SPOT[1] + dy, yaw, health)


def clear(*paths):
    for path in paths:
        tool("destroy_actor", actor_path=path)


def ready(x=SPOT[0], y=SPOT[1]):
    kd.setup((x, y))
    wait_game(0.4)
    return tool("auto_target")


def me():
    p = tool("pie_player_state")
    return p["location"], p["yaw"]


def off_by(yaw, to):
    """How far a facing is from the direction to a point relative to him, degrees."""
    return round(abs((yaw - math.degrees(math.atan2(to[1], to[0])) + 180) % 360 - 180))


def targets(check):
    x, y = SPOT
    near, far = spawn(250, 0), spawn(-350, 60)
    seen = ready()
    ring = seen["ring"] or [0, 0, 0]
    # an enemy in another room, nearer than any in his: behind the wall of the start room's second tile, which has its own
    level = tool("level_state")
    sx, sy = level["tile_size"]
    mine = [round(x / sx), round(y / sy)]
    room = next(r for r in level["rooms"] if mine in [list(t) for t in r])
    beyond = next(([t[0] + dx, t[1] + dy] for t in room for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0))
                   if any([t[0] + dx, t[1] + dy] in [list(q) for q in r] for r in level["rooms"] if r is not room)), None)
    walled = None
    if beyond:
        # he at this side of the wall, it at the other
        side = min(room, key=lambda t: abs(t[0] - beyond[0]) + abs(t[1] - beyond[1]))
        way = (beyond[0] - side[0], beyond[1] - side[1])
        edge = ((side[0] + way[0] / 2) * sx, (side[1] + way[1] / 2) * sy)
        here = (edge[0] - way[0] * 150, edge[1] - way[1] * 150)
        for path in (near, far):
            tool("teleport_actor", actor_path=path, x=edge[0] + way[0] * 150, y=edge[1] + way[1] * 150, z=floor_z(edge[0] + way[0] * 150, edge[1] + way[1] * 150) + 100.0)
        walled = ready(*here)
    clear(near, far)
    check("nearest", seen["target"] == near and math.dist(ring[:2], (x + 250, y)) < 5 and abs(ring[2] - floor_z(x, y)) < 6 and walled and walled["target"] not in (near, far),
          dict(target=seen["target"] == near, ring=ring, walled=walled and walled["target"]))

    near, far = spawn(120, 0), spawn(-450, 60)
    ready()
    tool("move_input", forward=-1.0, right=0.0)
    wait_game(0.2)
    held = tool("auto_target")["target"]
    tool("move_input", forward=0.0, right=0.0)
    wait_game(0.6)
    let_go = tool("auto_target")["target"]
    clear(near, far)
    check("held", held == far and let_go == near, dict(held=held == far, let_go=let_go == near))


def aim(check):
    seen = {}
    for on in ("on", "off"):
        beside = spawn(-60, 90)
        tool("auto_target", on=on)
        ready()
        player, e = kd.play(tap("Punch", 0.0), 0.7, beside)
        clear(beside)
        seen[on] = dict(off=off_by(player.row(0.1)[4], (-60, 90)), lost=e.lost())
    tool("auto_target", on="on")
    check("aim", seen["on"]["off"] <= 3 and seen["on"]["lost"] > 0 and seen["off"]["off"] > 90 and seen["off"]["lost"] == 0, seen)

    first, late = spawn(150, 0), spawn(-600, 0)
    ready()
    tool("press_input", button="Kick", pressed=True)
    wait_game(0.1)
    tool("press_input", button="Kick", pressed=False)
    tool("teleport_actor", actor_path=late, x=SPOT[0] - 80, y=SPOT[1], z=kd.stand_z(*SPOT))
    wait_game(0.15)
    during = tool("auto_target")["target"]
    wait_game(1.5)
    after = tool("auto_target")["target"]
    clear(first, late)
    check("mid_move", during == first and after == late, dict(during=during == first, after=after == late))

    first, second = spawn(150, 0), spawn(400, 100)
    ready()
    before = tool("auto_target")["target"]
    tool("kill_character", actor_path=first)
    wait_game(0.05)
    then = tool("auto_target")["target"]
    tool("kill_character", actor_path=second)
    wait_game(0.05)
    last = tool("auto_target")
    clear(first, second)
    check("death", before == first and then == second and last["target"] is None and last["ring"] is None, dict(before=before == first, then=then == second, last=last))

    # the kick lays one 398 cm away; he then stands beside it, another one behind him
    down, up = spawn(95, 0), spawn(-700, 0)
    ready()
    lies = SPOT[0] + 95 + 398
    move = [at(1.2, "teleport_player", x=lies - 90, y=SPOT[1], z=kd.stand_z(*SPOT)), at(1.2, "teleport_actor", actor_path=up, x=lies - 200, y=SPOT[1] + 40, z=kd.stand_z(*SPOT))]
    player, fallen, stands = kd.play(tap("Kick", 0.0) + move + tap("Punch", 1.7), 2.4, down, up)
    clear(down, up)
    check("on_the_floor", off_by(player.row(1.9)[4], (-110, 40)) <= 5 and stands.lost() > 0 and fallen.lost(1.2) == 0,
          dict(off=off_by(player.row(1.9)[4], (-110, 40)), standing_lost=stands.lost(), lying_lost=fallen.lost(1.2)))


def button(check):
    x, y = SPOT
    ready()
    none = {n: tool("jump_or_dash", forward=f, right=r, press=False)["does"] for n, f, r in (("free", 0, 0), ("ahead", 1, 0), ("side", 0, 1))}
    player, = kd.play([at(0.0, "jump_or_dash", forward=0.0, right=1.0)], 0.7)
    dashed = player.moved(0, 0.7)
    enemy = spawn(300, 0)
    ready()
    one = {n: tool("jump_or_dash", forward=f, right=r, press=False)["does"].split()[0] for n, f, r in (("free", 0, 0), ("toward", 1, 0), ("nearly toward", 0.8, 0.6), ("side", 0, 1), ("away", -1, 0))}
    clear(enemy)
    check("button", set(none.values()) == {"dash"} and dashed[1] > 150 and abs(dashed[0]) < 30
          and one == {"free": "jump", "toward": "jump", "nearly toward": "jump", "side": "dash", "away": "dash"}, dict(none=none, dashed=dashed, one=one))

    leaps = {}
    for name, away in (("near", 70), ("far", 420)):
        enemy = spawn(away, 0)
        ready()
        player, _ = kd.play([at(0.0, "jump_or_dash")], 1.3, enemy)
        clear(enemy)
        leaps[name] = [away - player.moved(0, 1.3)[0], round(max(r[3] for r in player.rows) - player.rows[0][3])]
    enemy = spawn(95, 0)
    ready()
    player, e = kd.play(tap("Kick", 0.0) + [at(1.4, "jump_or_dash")] + tap("Punch", 1.9), 3.0, enemy)
    clear(enemy)
    leaps["punch down"] = dict(lost=e.lost(1.3), moved=player.moved(1.3, 3.0))
    check("leap", 60 <= leaps["near"][0] <= 75 and 75 <= leaps["far"][0] <= 105 and min(leaps[n][1] for n in ("near", "far")) > 150 and leaps["punch down"]["lost"] == 15.0, leaps)


def ledges(check):
    """The button with no enemy in the room: the start room's platform (1 m high and 2 m deep), up onto it and
    down from it, then
    the pits of seed 101's Tile01-10 (one from 1.5 to 4.5 m ahead of its center, and 7 m long)."""
    def press(x, y, forward=0.0, right=0.0):
        kd.setup((x, y))
        wait_game(0.3)
        does = tool("jump_or_dash", forward=forward, right=right, press=False)["does"]
        player, = kd.play([at(0.0, "jump_or_dash", forward=forward, right=right)], 1.5)
        return dict(does=does.split()[0], went=player.moved(0, 1.5), rose=round(player.rows[-1][3] - player.rows[0][3]), peak=round(max(r[3] for r in player.rows) - player.rows[0][3]))

    onto, down = press(50.0, -800.0, 1.0), press(300.0, -800.0, -1.0)
    check("ledge", onto["does"] == "jump" and 95 <= onto["rose"] <= 105 and 190 <= onto["went"][0] <= 290 and down["does"] == "dash" and -105 <= down["rose"] <= -95, dict(onto=onto, down=down))

    # an enemy on the other floor, close to the platform's edge: it lands beside him there, not on the edge above or below
    beside = {}
    for name, x, ex, rises in (("down", 330.0, 140.0, -100), ("up", 0.0, 250.0, 100)):
        enemy = kd.spawn(PUNCHER, ex, -800.0, 180.0, 1000.0)
        ready(x, -800.0)
        player, _ = kd.play([at(0.0, "jump_or_dash")], 1.6, enemy)
        clear(enemy)
        end = player.rows[-1]
        beside[name] = dict(rose=round(end[3] - player.rows[0][3]), away=round(math.hypot(end[1] - ex, end[2] + 800.0)))
    check("beside_a_platform", abs(beside["down"]["rose"] + 100) <= 5 and abs(beside["up"]["rose"] - 100) <= 5 and all(75 <= b["away"] <= 110 for b in beside.values()), beside)

    def into(room, x, y):
        """Into the room that is this tile, its enemies gone; where its center is."""
        level = tool("level_state")
        cell = next(t["coord"] for t in level["tiles"] if t["map"] == room)
        cx, cy = cell[0] * level["tile_size"][0], cell[1] * level["tile_size"][1]
        tool("teleport_player", x=cx + x, y=cy + y, z=kd.stand_z(cx + x, cy + y))
        wait_game(1.0)
        for c in tool("list_characters"):
            if c["team"] != 0:
                tool("kill_character", actor_path=c["path"])
        wait_game(0.5)
        return cx, cy

    # walked up against the start room's platform, and against a box 2 m high
    against = {}
    room, x, y = HIGH_BOX
    cx, cy = into(room, x, y - 150.0)
    for name, spot, way in (("2 m", (cx + x, cy + y - 40.0), (0.0, 1.0)), ("1 m", (100.0, -800.0), (1.0, 0.0))):
        for held in (False, True):
            kd.setup(spot)
            tool("move_input", forward=way[0], right=way[1])
            wait_game(0.5)
            tool("move_input", forward=0.0, right=0.0)
            wait_game(0.3)
            stick = dict(forward=way[0], right=way[1]) if held else {}
            player, = kd.play(([at(0.0, "move_input", **stick), at(1.0, "move_input", forward=0.0, right=0.0)] if held else []) + [at(0.0, "jump_or_dash", **stick)], 1.5)
            went = player.moved(0, 1.5)
            against[f"{name}, stick {'held' if held else 'free'}"] = [round(went[0] * way[0] + went[1] * way[1]), round(player.rows[-1][3] - player.rows[0][3])]
    check("against_a_box", all(away >= 60 and abs(rose - (200 if "2 m" in name else 100)) <= 5 for name, (away, rose) in against.items()), against)

    start_run(101)
    kd.PLAYER[0] = next(c["path"] for c in tool("list_characters") if c["team"] == 0)
    cx, cy = into(PIT_ROOM, 0.0, -400.0)
    # across it (3 m); along it, 7 m, too wide: to its edge; and beside it, on the strip between two of them, a dash
    over, before = press(cx + 100.0, cy - 400.0, 1.0), press(cx + 300.0, cy - 900.0, right=1.0)
    beside = press(cx + 100.0, cy - 400.0, right=-1.0)
    check("gap", over["does"] == "jump" and 370 < over["went"][0] < 520 and before["does"] == "jump" and 20 <= before["went"][1] <= 120
          and beside["does"] == "dash" and beside["went"][1] < -250 and all(abs(p["rose"]) < 3 for p in (over, before, beside)), dict(over=over, before=before, beside=beside))



GROUPS = dict(targets=targets, aim=aim, button=button, ledges=ledges)


def suite(ctx, only=None):
    mygame.use(ctx)
    checks, problems, record = 0, [], {}

    def check(name, ok, seen):
        nonlocal checks
        checks += 1
        record[name] = seen
        print(f"  {'PASS' if ok else 'FAIL'} {name}: {seen}", flush=True)
        if not ok:
            problems.append(f"{name}: {seen}")

    start_run(6032)
    kd.PLAYER[0] = next(c["path"] for c in tool("list_characters") if c["team"] == 0)
    for name in only or GROUPS:
        GROUPS[name](check)
    (ctx.out / "auto_target.json").write_text(json.dumps(record, indent=1))
    return {"ok": not problems, "checks": checks, "problems": problems, "files": {}}
