"""The three enemies that introduce the second boss, checked in play: each teaches the move it is there for, and they wait
in their own rooms before his.

The `boss2-intro` suite of `unreal-agent test` (`suite(ctx)`), on the boss2 suite's scenarios (boss2.fight: a fresh enemy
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
  rooms (each seed) on floor 2 the three rooms are the last before the boss's, in order, each closed, with its one enemy in it
  own_room (each)   in its room on floor 2, with its own health, it notices the player and uses its move, and no move of it
                    fails; the breaker with the player punching him: he lives long enough to break out
  doors (each)      the doors are locked while it lives and open once it's dead
"""
import json

import mygame
from mygame import tool, wait_game, wait_loaded, wait_until
import ability_regression as ar
import boss2
import strict
from boss2 import BEAST_EFFECT, effects, fight, names, punch_at, stuns, walk_away
from strict import tap

MOVE = {"Gunner": "Shot", "Leaper": "Lunge", "Breaker": "Escape"}  # in the order the player meets them
ROOMS = ("TileIntroShot", "TileIntroLeap", "TileIntroEscape")
SEEDS = (strict.SEED, 101)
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


def fighters():
    return {name: c for c in tool("list_characters") for name in MOVE if c["class"] == f"BP_Enemy{name}_C"}


def in_rooms(check):
    """The run's second floor as the game builds it: where the three rooms are, and each enemy in its own, left to itself."""
    for seed in SEEDS:
        first = sorted(t["map"] for t in mygame.start_run(seed)["tiles"] if "Intro" in t["map"])
        check(f"first_floor (seed {seed})", not first, first)
        level = floor(2)
        at = {t["map"]: tuple(t["coord"]) for t in level["tiles"] if t["map"] in ROOMS or "Boss" in t["map"]}
        path = [at.get(room) for room in (*ROOMS, "TileBoss02")]
        steps = [abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(path, path[1:])] if None not in path else None
        closed = all(any(list(c) in room and len(room) == 1 for room in level["rooms"]) for c in path if c)
        sx, sy = level["tile_size"]
        homes = {name: (round(c["location"][0] / sx), round(c["location"][1] / sy)) for name, c in fighters().items()}
        others = {str(c): level["enemies"].get(f"{c[0]},{c[1]}") for c in path[:3] if c}
        check(f"rooms (seed {seed})", steps == [1, 1, 1] and closed and list(homes.get(n) for n in MOVE) == path[:3] and set(others.values()) == {1},
              dict(path=path, steps=steps, closed=closed, homes=homes, enemies=others))
    # on the last seed's floor, each in its room (its health and the player's as they are, but for the player's defense)
    for name, move in MOVE.items():
        tool("set_player_attribute", attribute="Defense", value=1000.0)
        foe = fighters()[name]
        x, y, z = foe["location"]
        ride = lambda gap: (tool("teleport_player", x=x, y=y - gap, z=z + 5.0), tool("set_player_facing", yaw=90.0))
        # entering a closed room, the game puts the player just inside the wall it came through and closes the doors
        ride(500.0)
        wait_game(0.2)
        ride(400.0)
        wait_game(1.0)
        if name == "Breaker":  # he spins only when held in a stun lock: punches, the player put back beside him each time
            for _ in range(14):
                now = fighters().get(name)
                if not now or any(line.split(" ", 2)[1] == "Combo" and "Break out" in line for line in tool("pattern_state", actor_path=now["path"])["log"]):
                    break
                x, y, z = now["location"]
                ride(85.0)
                for _, _, hook, args in tap("Punch", 0.0)[:1]:
                    tool(hook, **args)
                wait_game(0.1)
                for _, _, hook, args in tap("Punch", 0.0)[1:]:
                    tool(hook, **args)
                wait_game(0.4)
        else:
            wait_game(7.0)
        now = fighters().get(name)
        if not now:
            check(f"own_room ({name})", False, "he is gone (dead, or out of the world)")
            continue
        state = tool("pattern_state", actor_path=now["path"])
        kinds = [line.split(" ", 2)[1:] for line in state["log"]]
        failed = [rest for kind, rest in kinds if kind == "Command" and "[" in rest and "Stun" not in rest]
        started = [rest for kind, rest in kinds if kind == "Combo" and "[" not in rest]
        wanted = {"Gunner": "Shoot", "Leaper": "Pounce", "Breaker": "Break out"}[name]
        check(f"own_room ({name})", wanted in started and not failed, dict(combos=started[:12], failed=failed[:4], health=now.get("health"), where=state["where"][:80]))
        locked = [not door["open"] for door in tool("level_state")["doors"]]
        tool("kill_character", actor_path=now["path"])
        wait_game(2.0)
        opened = [door["open"] for door in tool("level_state")["doors"]]
        check(f"doors ({name})", locked and all(locked) and all(opened), dict(locked=locked, opened=opened))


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
    in_rooms(check)
    ctx.reset()  # the next suite starts from the known state, not from floor 2
    (ctx.out / "boss2_intro.json").write_text(json.dumps({"checks": checks, **boss2.results}, indent=1))
    return {"ok": not problems, "checks": len(checks), "problems": problems, "files": {"boss2_intro.json": None}}
