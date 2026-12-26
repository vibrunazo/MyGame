"""The three enemies the second boss brings to his floors, checked in play: each teaches the move it is there for, and they
stand among the regular enemies of every fight room of floor 2.

The `boss2-enemies` suite of `unreal-agent test` (`suite(ctx)`), on the boss2 suite's scenarios (boss2.fight: a fresh enemy
in the start room of seed 6032, the player in front of it, its AI on). No baseline: asserts.

  patterns_sound    the plugin's checks of each pattern against its Blueprint's grants and phase effects find nothing
  gunner_shoots     the player idle 4 m off: he shoots, stands still for a second and a half, and shoots again
  gunner_answers    the player punches the air while he walks round: within half a second the walk is cut for a shot
  gunner_hunts      the player walks away while he walks round: the walk is cut for a shot
  leaper_leaps      the player idle 4 m off: at least three leaps in 14 s, the beast's effect on him, and he starts nothing
                    for a second and a half after each
  leaper_gets_clear the player right beside him: he runs clear and leaps within 5 s
  leap_goes_on      a stun in the middle of his leap stuns nobody
  breaker_swipes    the player beside him: swipes, two at a time, and never the spin
  breaker_breaks    four stuns in a row: the spin starts in the middle of the fourth, and it hits the player
  breaker_combo     three stuns, a pause and three more: no spin
  no_failed_moves   in all of the above, no command was skipped and no move failed
  first_floor (each seed)  floor 1 has none of the three
  floor (each seed) on floor 2 each fight room has a third of its enemies from the three, rounded up, the rest regular, and all
                    three are on the floor; the boss's room has none
  same_floor        the same seed puts the same ones in the same places
  in_a_group (each) in a room of floor 2 with its regular enemies, it notices the player and uses its move, no move of it
                    fails, and nobody there hurts another enemy. The leaper, hemmed in between a box and a pillar, can't
                    circle: that is no failure as long as he leaps or walks off within 2 s of the first try
  pit               across a pit from the player, the leaper leaps and doesn't fall in
  doors             a closed room stays locked while only one of the three is left, and opens once it's dead
"""
import json
import math

import mygame
from mygame import tool, wait_game, wait_loaded, wait_until
import ability_regression as ar
import boss2
import strict
from boss2 import BEAST_EFFECT, effects, fight, names, punch_at, stuns, walk_away

MOVE = {"Gunner": "Shot", "Leaper": "Lunge", "Breaker": "Escape"}  # by what each is there for
SHARE = 0.33  # boss2_enemies.py
SEEDS = (strict.SEED, 101)
PIT_ROOM = "Tile01-10"  # on the last seed's floor 2: he leapt from its middle strip into the pit beside it
OPEN = 1.4  # each stands still for 1.5 s after its move (patterns.py)


def idle_after(f, move):
    """How long he started nothing new after each of these moves ended (the last one, cut by the scenario's end, left out)."""
    ends = [e[1] for e in f["record"]["events"] if e[2] == "ability" and e[3] == "boss" and e[4] != "activated" and e[5].endswith(move)]
    begins = sorted([c[0] for c in f["log"]["combo"] if not c[2]])
    return [round(min(b for b in begins if b > e) - e, 2) for e in ends if any(b > e for b in begins)]


def alone(base, check):
    """The scenarios of each enemy in the start room."""
    for name in MOVE:
        findings = tool("check_pattern", pattern_path=f"/Game/Blueprints/AI/Patterns/PA_{name}", pawn_blueprint_path=strict.CHARS[name.lower()].split(".")[0])
        check(f"patterns_sound ({name})", not findings, findings)

    combos = lambda f: [c[1] for c in f["log"]["combo"] if not c[2]][:40]
    starts = lambda f, move: [m[0] for m in f["moves"] if m[1] == move]
    walk = lambda f: next((c[0] for c in f["log"]["combo"] if c[1] == "Circle" and not c[2]), None)

    plain = fight("gunner_shoots", 400.0, [], 9.0, base, player={"Defense": 1.0}, kind="gunner")
    idle = idle_after(plain, "Shot")
    check("gunner_shoots", len(starts(plain, "Shot")) >= 2 and set(combos(plain)) <= {"Shoot", "Circle", "Stand"} and idle
          and min(idle) >= OPEN and plain["hits"], dict(shots=starts(plain, "Shot"), idle=idle, hits=plain["hits"][:4], combos=combos(plain)))
    begins = walk(plain)
    for scenario, combo, inputs in (("gunner_answers", "Shoot the attacker", lambda: punch_at(plain["record"], begins + 0.2)),
                                    ("gunner_hunts", "Shoot the runner", lambda: walk_away(plain["record"], begins + 0.1, begins + 1.5))):
        if begins is None:
            check(scenario, False, "he never walks round")
            continue
        f = fight(scenario, 400.0, inputs(), begins + 3.0, base, player={"Defense": 1.0}, kind="gunner")
        answer = next((c[0] for c in f["log"]["combo"] if c[1] == combo and not c[2]), None)
        cut = [c[1] for c in f["log"]["combo"] if c[2] == "Reaction Cut"]
        check(scenario, answer is not None and begins < answer < begins + 1.0 and "Circle" in cut
              and any(abs(s - answer) < 0.1 for s in starts(f, "Shot")), dict(walks=begins, answer=answer, cut=cut, shots=starts(f, "Shot")))

    f = fight("leaper_leaps", 400.0, [], 14.0, base, kind="leaper")
    idle, (on, off) = idle_after(f, "Lunge"), effects(f["record"], "boss", BEAST_EFFECT)
    check("leaper_leaps", len(starts(f, "Lunge")) >= 3 and idle and min(idle) >= OPEN and len(on) == 1 and not off and f["hits"],
          dict(leaps=starts(f, "Lunge"), idle=idle, effect=[on, off], hits=f["hits"][:4], combos=combos(f)))
    leap = starts(f, "Lunge")[0] if starts(f, "Lunge") else None
    close = fight("leaper_gets_clear", 40.0, [], 7.0, base, kind="leaper")
    check("leaper_gets_clear", starts(close, "Lunge") and starts(close, "Lunge")[0] < 5.0 and combos(close)[0] == "Get clear",
          dict(leaps=starts(close, "Lunge"), combos=combos(close)))
    if leap is not None:
        f = fight("leaper_stunned", 400.0, stuns([leap + 0.5]), leap + 2.5, base, kind="leaper")
        stunned = [e[1] for e in f["record"]["events"] if e[2] == "tag" and e[3] == "boss" and e[4] == "Ass.Status.HitStun" and e[5] > 0]
        check("leap_goes_on", not stunned and len(starts(f, "Lunge")) == 1, dict(leap=leap, stunned=stunned, leaps=starts(f, "Lunge")))

    f = fight("breaker_swipes", 60.0, [], 10.0, base, kind="breaker")
    check("breaker_swipes", len(starts(f, "Swipe")) >= 4 and not starts(f, "Escape") and set(combos(f)) <= {"Swipes", "Walk in"},
          dict(swipes=starts(f, "Swipe"), combos=combos(f)))
    times = [0.3 + 0.55 * k for k in range(4)]
    f = fight("breaker_breaks", 40.0, stuns(times), 5.0, base, kind="breaker")
    begins = starts(f, "Escape")
    hurt = [h for h in f["hits"] if begins and begins[0] < h[0] < begins[0] + 0.8]
    check("breaker_breaks", len(begins) == 1 and times[-1] <= begins[0] <= times[-1] + 0.1 and hurt, dict(fourth=times[-1], begins=begins, hurt=hurt))
    times = [0.3 + 0.55 * k for k in range(3)]
    f = fight("breaker_combo", 40.0, stuns(times + [t + times[-1] + 0.05 + 1.4 for t in times]), 7.0, base, kind="breaker")
    check("breaker_combo", not starts(f, "Escape"), dict(moves=f["moves"]))
    check("no_failed_moves", not boss2.FAILED, boss2.FAILED[:8])


def floor(number):
    tool("run_action", action="next_floor")
    wait_until(lambda: (s := tool("run_state"))["floor"] == number and s["player"], timeout=60, every=1.0, what=f"floor {number} with its player")
    return wait_loaded()


def enemies():
    """The living enemies by tile: {(x, y): [character, ...]}; `kind` is Gunner, Leaper or Breaker, or None for a regular one."""
    sx, sy = tool("level_state")["tile_size"]
    out = {}
    for c in tool("list_characters"):
        if c["team"] == 1 and c.get("health", 0) > 0:
            c["kind"] = next((name for name in MOVE if c["class"] == f"BP_Enemy{name}_C"), None)
            out.setdefault((round(c["location"][0] / sx), round(c["location"][1] / sy)), []).append(c)
    return out


def places(rooms):
    return sorted([*at, c["class"], round(c["location"][0]), round(c["location"][1])] for at, chars in rooms.items() for c in chars)


def second_floor(seed):
    """That seed's floors 1 and 2: (1's enemies by tile, 2's, 2's level state)."""
    mygame.start_run(seed)
    first = enemies()
    level = floor(2)
    return first, enemies(), level


def on_floor(check):
    """The run's second floor as the game builds it: who stands where, and each of the three among the others."""
    seen = {}
    for seed in SEEDS:
        first, rooms, level = second_floor(seed)
        ours = lambda chars: [c["kind"] for c in chars if c["kind"]]
        check(f"first_floor (seed {seed})", not any(ours(chars) for chars in first.values()), {str(k): ours(v) for k, v in first.items()})
        maps = {tuple(t["coord"]): t["map"] for t in level["tiles"]}
        fights = {at: chars for at, chars in rooms.items() if "Boss" not in maps[at]}
        boss_room = [c["class"] for at, chars in rooms.items() if "Boss" in maps[at] for c in chars]
        who = {f"{maps[at]} {at}": [c["kind"] or c["class"][8:-2] for c in chars] for at, chars in sorted(fights.items())}
        check(f"floor (seed {seed})", len(fights) >= 5 and boss_room == ["BP_Boss2_C"] and {k for chars in fights.values() for k in ours(chars)} == set(MOVE)
              and all(len(ours(chars)) == math.ceil(len(chars) * SHARE) for chars in fights.values()), who)
        seen[seed] = places(rooms)
    again = places(second_floor(SEEDS[-1])[1])
    check("same_floor", again == seen[SEEDS[-1]], [p for p in again if p not in seen[SEEDS[-1]]])
    tool("set_player_attribute", attribute="Defense", value=1000.0)
    in_a_group(check)
    doors(check)
    pit(check, level)


def beside(foe, at, gap):
    """The player `gap` from this enemy (or a little nearer), facing it: on the side of its tile's middle, or the nearest to
    that with floor all the way between them (some rooms have pits)."""
    sx, sy = tool("level_state")["tile_size"]
    x, y, z = foe["location"]
    dx, dy = at[0] * sx - x, at[1] * sy - y
    middle = math.atan2(dy, dx) if math.hypot(dx, dy) > 50.0 else -math.pi / 2
    height = lambda px, py: (h := tool("floor_height", x=px, y=py, from_z=z)).get("hit") and h["z"]
    here = z - 98.0  # its feet; a trace where it stands may hit the box of the spawner it came from
    for off, turn in ((off, turn) for off in (gap, 0.7 * gap) for turn in (0, 30, -30, 60, -60, 90, -90, 135, -135, 180)):
        ux, uy = math.cos(middle + math.radians(turn)), math.sin(middle + math.radians(turn))
        line = [(x + ux * off * k, y + uy * off * k) for k in (0.25, 0.5, 0.75, 1.0)]
        floors = [height(*spot) for spot in line]
        inside = (round(line[-1][0] / sx), round(line[-1][1] / sy)) == at
        if inside and all(f is not False and f is not None and abs(f - here) < 40.0 for f in floors):
            tool("teleport_player", x=line[-1][0], y=line[-1][1], z=z + 5.0)
            tool("set_player_facing", yaw=math.degrees(math.atan2(-uy, -ux)))
            return
    raise RuntimeError(f"no floor to stand on near {foe['class']} at {foe['location']}")


# what each who goes round the player does next where he finds no way round, hemmed in
ON = {"Gunner": ("Shoot", "Circle", "Find the player", "Shoot the attacker", "Shoot the runner"), "Leaper": ("Pounce", "Get clear", "Close in", "Hunt the runner")}


def in_a_group(check):
    """Each in a room it shares with regular enemies, all of them on the player, who does nothing."""
    for name in MOVE:
        rooms = enemies()
        at, chars = next(((at, chars) for at, chars in sorted(rooms.items(), key=lambda r: (-len(r[1]), r[0]))
                          if any(c["kind"] == name for c in chars) and any(not c["kind"] for c in chars)), (None, []))
        if not at:
            check(f"in_a_group ({name})", False, "no room has him with a regular enemy")
            continue
        foe = next(c for c in chars if c["kind"] == name)
        beside(foe, at, 400.0)
        wait_game(0.2)
        for c in chars:
            tool("ai_target", actor_path=c["path"], set_player=True)
        wait_game(8.0)
        state = tool("pattern_state", actor_path=foe["path"])
        times = lambda kind, ok: [float(line.split(" ", 1)[0]) for line in state["log"] if line.split(" ", 2)[1] == kind and ok(line)]
        hemmed = times("Command", lambda line: "[No Strafe Point]" in line) if name in ON else []
        if hemmed:  # see how it ends, if the 8 s cut it short
            wait_game(2.5)
            state = tool("pattern_state", actor_path=foe["path"])
            hemmed = [t for t in times("Command", lambda line: "[No Strafe Point]" in line) if t <= hemmed[-1]]
        kinds = [line.split(" ", 2)[1:] for line in state["log"]]
        failed = [rest for kind, rest in kinds if kind == "Command" and "[" in rest and "Stun" not in rest and not (hemmed and "No Strafe Point" in rest)]
        off = times("Combo", lambda line: "[" not in line and line.split(" ", 2)[2] in ON.get(name, ()))
        failed += [f"hemmed in at {t}, and still there 2 s later" for t in hemmed if not any(t <= b <= t + 2.0 for b in off)]
        started = [rest for kind, rest in kinds if kind == "Combo" and "[" not in rest]
        health = {c["path"]: c["health"] for c in tool("list_characters")}
        hurt = [[c["class"], c["health"], health.get(c["path"])] for c in chars if health.get(c["path"]) != c["health"]]
        wanted = {"Gunner": "Shoot", "Leaper": "Pounce", "Breaker": "Swipes"}[name]
        check(f"in_a_group ({name})", wanted in started and not failed and not hurt,
              dict(room=at, others=[c["class"] for c in chars if c is not foe], combos=started[:12], failed=failed[:4], hemmed=hemmed, hurt=hurt))


def pit(check, level):
    """The leaper with a pit between him and the player, who stands still: his leap stops at the edge (bMovesStopAtLedges)."""
    sx, sy = level["tile_size"]
    at = next((tuple(t["coord"]) for t in level["tiles"] if t["map"] == PIT_ROOM), None)
    if not at:
        check("pit", False, f"{PIT_ROOM} isn't on this seed's floor: {[t['map'] for t in level['tiles']]}")
        return
    for c in enemies().get(at, []):
        tool("kill_character", actor_path=c["path"])
    spot = lambda x, y: dict(x=at[0] * sx + x, y=at[1] * sy + y, z=100.0)
    tool("teleport_player", **spot(-650.0, -400.0))
    path = tool("spawn_enemy", class_path=strict.CHARS["leaper"], frozen=False, **spot(0.0, 100.0))["path"]
    tool("ai_target", actor_path=path, set_player=True)
    wait_game(4.0)
    him = next((c for c in tool("list_characters") if c["path"] == path), None)
    leapt = him and any(line.split(" ", 2)[1:] == ["Combo", "Pounce"] for line in tool("pattern_state", actor_path=path)["log"])
    check("pit", him and him["health"] > 0 and him["location"][2] > 50.0 and leapt, dict(room=at, him=him and him["location"], leapt=leapt))


def doors(check):
    """A closed room with one of the three: it counts as any other enemy for the doors."""
    level, rooms = tool("level_state"), enemies()
    sx, sy = level["tile_size"]
    edges = {(round(d["at"][0] / sx, 1), round(d["at"][1] / sy, 1)) for d in level["doors"]}
    count = lambda at: sum((at[0] + dx, at[1] + dy) in edges for dx, dy in ((0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5)))
    closed = [at for at in rooms if [list(at)] in level["rooms"] and count(at) and all("Boss" not in c["class"] for c in rooms[at])]
    if not closed:
        check("doors", False, dict(problem="this seed's floor has no closed fight room", rooms=level["rooms"]))
        return
    at = max(closed, key=count)
    last = next(c for c in rooms[at] if c["kind"])
    beside(last, at, 300.0)
    wait_game(1.0)
    opened = lambda: [door["open"] for door in tool("level_state")["doors"] if not door["locked"]]  # the boss's waits for its key
    for c in rooms[at]:
        if c is not last:
            tool("kill_character", actor_path=c["path"])
    wait_game(2.0)
    locked = opened()
    tool("kill_character", actor_path=last["path"])
    wait_game(2.0)
    check("doors", locked and not any(locked) and all(opened()), dict(room=at, last=last["class"], others=len(rooms[at]) - 1, before=locked, after=opened()))


def suite(ctx):
    mygame.use(ctx)
    ctx.reset()
    player = tool("pie_player_state")
    ar.PLAYER_PATH[0] = next(c["path"] for c in tool("list_characters") if c["actor"] == player["actor"])
    boss2.results.clear()
    boss2.FAILED.clear()
    boss2.STEPS.clear()
    checks, problems = {}, []

    def check(name, ok, detail):
        checks[name] = {"pass": bool(ok), "detail": detail}
        print(f"  {'PASS' if ok else 'FAIL'} {name}: {str(detail)[:400]}")
        if not ok:
            problems.append(f"{name}: {str(detail)[:300]}")

    alone(strict.base_attributes(player), check)
    on_floor(check)
    ctx.reset()  # the next suite starts from the known state, not from floor 2
    (ctx.out / "boss2_enemies.json").write_text(json.dumps({"checks": checks, **boss2.results}, indent=1))
    return {"ok": not problems, "checks": len(checks), "problems": problems, "files": {"boss2_enemies.json": None}}
