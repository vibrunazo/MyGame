"""The second boss: its pattern's decisions, checked in play.

The `boss2` suite of `unreal-agent test` (`suite(ctx)`). A fresh BP_Boss2 in the start room of seed 6032 (two tiles
joined: 40 m along Y), the player in front of it, each scenario recorded by the strict recorder (strict.run) and judged
by what the boss's pattern announced (the `pattern_state` hook: its phases, tactics, combos and commands) and by the
record's events. No baseline: asserts.

  pattern_sound     the plugin's checks of PA_Boss2 against BP_Boss2's grants and its phase effects find nothing but
                    the note that it has an arena-fact condition (the music box)
  hunter_close      the player in his reach, idle: he stays the hunter in his Close tactic and plays strings (a swipe, a
                    swipe, a heavy); no sweep, claw, lunge or charge-up
  shoots_attacker   the player punches while he circles or walks in: within half a second his walk is cut for a shot,
                    and its pellets hit
  hunter_ranged     the player far off: the Ranged tactic, a shot first and then the chase, which closes the distance
  long_reach        at 70% health: one charge-up, the Long reach phase, and his strings are sweeps; no claw, no lunge
  beast             from full health to 40% in one go: straight to the Beast phase (never Long reach), one charge-up,
                    the beast's effect on him (faster on his feet and in his swings), then claws, lunges and the heavy
                    only: no shot, swipe, sweep or step
  beast_from_long   70% and then 40%: Hunter, Long reach, Beast, a charge-up each, and the beast's effect
  charge_hits_nothing  in those three, the player beside him loses no health while he charges up
  music_box         at full health the music box plays at 1 s, 2 s and 5 s (this floor's fact.musicbox): he is still the
                    hunter after the second, and turns beast on the third, with its charge-up and its effect
  charge_stopped    the player's punch lands a quarter second into his charge-up to the beast: the charge-up ends there
                    (well before it would have), he is the beast all the same (its effect on him), and he is acting
                    again within 3 s
  extend_stopped    the same for the charge-up to his long reach
  beast_pounces     the beast with the player 5 m off: it lunges
  leap_goes_on      a stun 0.1 s into that leap, before the take-off, breaks it and he starts it over; one in the air
                    stuns nobody, and the leap goes on to its hit window and ends when it would have; he is stun immune from the take-off until
                    that window is over
  hunter_staggered  the player's punch lands as his first swipe starts: he starts that swipe again once he recovers,
                    and the string goes on to its heavy (three swipes started, one heavy)
  beast_staggered   the player's punch lands as its first claw starts: that claw is lost and the other two follow
                    (three claws started, never a fourth)
  breaks_out        four stuns in a row, 0.55 s apart, in each of his three phases: he starts his escape in the middle of the
                    fourth stun, it ends that stun, a fifth hit during its swing stuns nobody, and it hits the player
  one_combo_is_safe three stuns in a row, a pause longer than his gap, three more: he never uses his escape
  shoots_runner     the player backs off as the string's heavy starts and is still walking as the string ends: a shot
                    follows the string at once
  hunts_runner      the player walks away while the beast prowls: the prowl is cut for a lunge
  steps_sideways    every step of his in all of the above, his AI moving him: about 1.5 m, 50 degrees off his facing, to
                    the side its name says (a dash follows movement input when there is any: this one must not)
  no_failed_moves   in all of the above, no command of his was skipped and no move of his failed (no path, pinned, no
                    point to circle to)
  own_room          the run's second floor ends in his room, and there, left to himself, he notices the player 4 m in
                    front of him and fights: combos start, he comes down to the player, no move fails; and the first
                    floor's two plays of the music box didn't come along

`MYGAME_BOSS2_REACH=1 unreal-agent test --only boss2` measures instead: every move started at a row of distances, and
whether it hit, which is where the pattern's ranges (mygame_tools/patterns.py, B2) come from.
"""
import json
import math
import os

import mygame
from mygame import tool, wait_game, wait_loaded, wait_until
import ability_regression as ar
import strict
from strict import activate, at, enemy, scenario, tap, target_player

PATTERN = "/Game/Blueprints/AI/Patterns/PA_Boss2"
BLUEPRINT = "/Game/Blueprints/Chars/Boss2/BP_Boss2"
BEAST_EFFECT = "/Game/Blueprints/Chars/Boss2/GE_Boss2Beast"
# The boss stands here facing +Y, the player in front of it at a distance between their capsules' edges
BOSS = (0.0, -600.0)
RADII = 36.0 + 36.0
# the start room's inside, where the player is kept (the heavy sends it flying): x0, x1, y0, y1
ROOM = (-600.0, 600.0, -900.0, 2900.0)
MOVES = ("Swipe", "Heavy", "Sweep", "Shot", "Claw", "Lunge", "Escape")  # the moves that hit (the charge-up, PowerUp, hits nothing)
MUSIC_BOX = "fact.musicbox"
CHARGE = 0.9  # a charge-up lasts at least this long: 1.6 s of animation (mygame_tools/boss2.py, CHARGE_SECONDS) less
              # its blend out, and the beast's faster swings shorten its own to about a second
REACH_ROWS = (40.0, 80.0, 120.0, 160.0, 200.0, 250.0, 300.0, 400.0, 500.0, 650.0, 800.0, 1000.0)
HEALTH = 1000.0  # every scenario's boss: strict.run's
PUNCH_LANDS = 0.4  # the player's punch lands this long after its press
results = {}
FAILED = []  # every fight's commands that were skipped or failed: [scenario, seconds, command, why]
STEPS = []  # every step he took in a fight: [scenario, seconds, move, cm travelled, degrees from his facing (right is +)]
STEP = (150.0, 50.0)  # a step's dash (mygame_tools/boss2.py: STEP_DISTANCE, STEP_ANGLE)


def facing(gap, kind="boss2", **more):
    """The scenario's places: the boss (or another enemy, `kind`) at BOSS facing the player, who stands `gap` cm from it
    (edge to edge), facing it."""
    return dict(enemies=[enemy("boss", kind, x=BOSS[0], y=BOSS[1], yaw=90.0, **more)], player_x=BOSS[0], player_y=BOSS[1] + gap + RADII,
                player_yaw=-90.0)


def hits(record):
    """The player's losses of health in a record: [[time, amount], ...]."""
    return [[round(e[1], 3), round(e[5] - e[6], 2)] for e in record["events"]
            if e[2] == "attribute" and e[3] == "player" and e[4] == "Health" and e[6] < e[5]]


def started(record, role="boss"):
    """The moves a role started, in order: [[time, the move's name], ...] (AT_Boss2_Swipe is Swipe)."""
    return [[round(e[1], 3), e[5].rsplit("/", 1)[-1].replace("AT_Boss2_", "")] for e in record["events"]
            if e[2] == "ability" and e[3] == role and e[4] == "activated"]


def reach(base):
    """Each damaging move at each distance: the damage it dealt, and how far the boss travelled."""
    out = {}
    for move in MOVES:
        row = {}
        for gap in REACH_ROWS:
            record = strict.run(scenario(f"reach_{move}_{gap:.0f}", activate(0.0, "boss", f"boss2_{move.lower()}"), 3.5,
                                         player={"Defense": 1.0}, setup=[target_player("boss")], **facing(gap)), base)
            frames = record["frames"]["boss"]
            row[f"{gap:.0f}"] = dict(damage=round(sum(h[1] for h in hits(record)), 1), first=(hits(record) or [[None]])[0][0],
                                     travelled=round(max(f[3] for f in frames) - frames[0][3], 1))
        out[move] = row
        print(f"  {move}: " + ", ".join(f"{gap} {'%.0f' % r['damage'] if r['damage'] else '-'}" for gap, r in row.items())
              + f" | travels {max(r['travelled'] for r in row.values()):.0f} cm, first hit at {min((r['first'] for r in row.values() if r['first'] is not None), default=None)} s")
    return out


def wake(t=0.0):
    return [at(t, "set_ai_enabled", actor_path="@boss", enabled=True)]


def health(t, percent):
    """The boss's health set to a share of its maximum, as a hit would leave it."""
    return [at(t, "set_character_attribute", actor_path="@boss", attribute="Health", value=HEALTH * percent / 100.0),
            at(t + 0.02, "refresh_health", actor_path="@boss")]


def punch_at(record, t):
    """The player turned to where the boss stands at t in a record of the same scenario, then its punch pressed at t."""
    row = lambda role: min(record["frames"][role], key=lambda f: abs(f[1] - t))
    boss, player = row("boss"), row("player")
    yaw = math.degrees(math.atan2(boss[3] - player[3], boss[2] - player[2]))
    return [at(max(0.0, t - 0.03), "set_player_facing", yaw=yaw)] + tap("Punch", t)


def walk_away(record, t, until):
    """The player walking straight away from where the boss stands at t in a record of the same scenario, from t until
    `until` (the stick's forward is the world's +X, its right +Y)."""
    row = lambda role: min(record["frames"][role], key=lambda f: abs(f[1] - t))
    boss, player = row("boss"), row("player")
    dx, dy = player[2] - boss[2], player[3] - boss[3]
    d = math.hypot(dx, dy) or 1.0
    return [at(t, "move_input", forward=dx / d, right=dy / d), at(until, "move_input", forward=0.0, right=0.0)]


def stuns(times):
    """Hits on the boss at these times, whatever his distance: a punch's stun (0.35 s) and one point of damage, with no push. The
    damage matters: a character flinches, which breaks its move, only once it has been damaged."""
    hit = lambda t, effect, **values: at(t, "apply_effect", actor_path="@boss", effect_class_path=effect, set_by_caller=json.dumps(values))
    return [h for t in times for h in (hit(t, "/Script/AssAttributes.AssHitDamageEffect", **{"Ass.Data.Damage": 1.0}),
                                       hit(t, "/Script/AssCombat.AssHitStunEffect", **{"Ass.Data.HitStun": 0.35}))]


def fight(name, gap, inputs, duration, base, player=None, kind="boss2"):
    """One scenario with the boss's AI on (or that of another enemy, `kind`): its record, the moves it started and what its pattern announced, by kind
    ({"phase": [[seconds, name, why], ...], "tactic": ..., "combo": ..., "command": ...}; why is "" for an entry or a start)."""
    # the floor's facts start empty: an earlier scenario's music box isn't this one's
    setup = [["add_fact", {"tag": MUSIC_BOX, "count": 0, "clear": True}], target_player("boss")]
    sc = scenario(name, wake() + inputs, duration, player=player, setup=setup, bounds=ROOM, **facing(gap, kind))
    record, state = strict.run(sc, base, after=lambda paths: tool("pattern_state", actor_path=paths["boss"]))
    log = {"phase": [], "tactic": [], "combo": [], "command": []}
    for line in state["log"]:
        seconds, kind, rest = line.split(" ", 2)
        name_, _, why = rest.partition(" [")
        log[kind.lower()].append([float(seconds), name_, why.rstrip("]")])
    moves = started(record)
    frames = record["frames"]
    gaps = [((b[2] - p[2]) ** 2 + (b[3] - p[3]) ** 2) ** 0.5 - RADII for b, p in zip(frames["boss"], frames["player"])]
    out = dict(record=record, moves=moves, log=log, phase=state["phase"], where=state["where"], hits=hits(record), gaps=gaps)
    for seconds, move in moves:
        if move.startswith("Step"):
            # from where he stood as it started to where he is 0.6 s on (the dash takes 0.67 s of the step's 0.74)
            rows = [r for r in frames["boss"] if seconds <= r[1] <= seconds + 0.6]
            if rows and rows[-1][1] - rows[0][1] > 0.55:  # a step the scenario's end cut short isn't judged
                dx, dy = rows[-1][2] - rows[0][2], rows[-1][3] - rows[0][3]
                off = (math.degrees(math.atan2(dy, dx)) - rows[0][6] + 180.0) % 360.0 - 180.0
                STEPS.append([name, seconds, move, round(math.hypot(dx, dy)), round(off)])
    results[name] = {k: out[k] for k in ("moves", "log", "phase", "where", "hits")}
    # a command that was skipped or whose move failed (no path, pinned, no point to strafe to): none is expected
    FAILED.extend([name] + c for c in log["command"] if c[2])
    print(f"  {name}: phases {[p[1] for p in log['phase']]}, tactics {[t[1] for t in log['tactic']]}")
    print(f"    combos {[(c[0], c[1] + (' [' + c[2] + ']' if c[2] else '')) for c in log['combo']]}")
    print(f"    moves {moves}; the player lost {sum(h[1] for h in out['hits']):.0f}")
    return out


def names(rows, cut=False):
    """The names of a log's starts (or, cut, of what was cut, skipped or failed)."""
    return [r[1] for r in rows if bool(r[2]) == cut]


def effects(record, role, effect):
    """When an effect went on a role and came off it: ([times on], [times off])."""
    on = [e[1] for e in record["events"] if e[2] == "effect" and e[3] == role and e[4] == effect]
    off = [e[1] for e in record["events"] if e[2] == "removed" and e[3] == role and e[4] == effect]
    return on, off


def run_all(base):
    problems = []

    def check(name, ok, detail):
        results.setdefault("checks", {})[name] = {"pass": bool(ok), "detail": detail}
        print(f"  {'PASS' if ok else 'FAIL'} {name}: {str(detail)[:300]}")
        if not ok:
            problems.append(f"{name}: {str(detail)[:300]}")

    findings = tool("check_pattern", pattern_path=PATTERN, pawn_blueprint_path=BLUEPRINT)
    check("pattern_sound", len(findings) == 1 and findings[0].startswith("warning: it has minion or arena-fact conditions"), findings)
    charging = {}  # scenario: [each charge-up's seconds, the health the player lost during them]

    def charge_losses(name, f):
        ends = [e[1] for e in f["record"]["events"] if e[2] == "ability" and e[3] == "boss" and e[4] != "activated" and e[5].endswith("PowerUp")]
        spans = [(start, min((t for t in ends if t > start), default=start)) for start in (m[0] for m in f["moves"] if m[1] == "PowerUp")]
        charging[name] = [[round(b - a, 2) for a, b in spans], sum(h[1] for h in f["hits"] if any(a < h[0] <= b for a, b in spans))]

    # the hunter, the player within his reach and idle (its Defense keeps it alive; pushes still move it)
    f = fight("hunter_close", 60.0, [], 14.0, base)
    used = {m[1] for m in f["moves"]}
    strings = names(f["log"]["combo"]).count("String")
    check("hunter_close", names(f["log"]["phase"]) == ["Hunter"] and strings >= 1 and {"Swipe", "Heavy"} <= used
          and not used & {"Sweep", "Claw", "Lunge", "PowerUp"},
          dict(phases=names(f["log"]["phase"]), strings=strings, moves=sorted(used)))

    # the shot that answers an attack: he is circling or walking in from 3 m off (no move of his own yet), the player
    # punches the air
    punched = 0.3
    f = fight("shoots_attacker", 300.0, tap("Punch", punched), 4.0, base, player={"Defense": 1.0})
    answer = next((c[0] for c in f["log"]["combo"] if c[1] == "Shoot the attacker" and not c[2]), None)
    cut = [c[1] for c in f["log"]["combo"] if c[2] == "Reaction Cut"]
    shots = [m[0] for m in f["moves"] if m[1] == "Shot"]
    check("shoots_attacker", answer is not None and punched <= answer <= punched + 0.5 and cut and shots and f["hits"],
          dict(punched=punched, answered=answer, cut=cut, shots=shots, hits=f["hits"][:5]))

    # the hunter at range: a shot, then the chase
    f = fight("hunter_ranged", 900.0, [], 6.0, base)
    first = f["moves"][0] if f["moves"] else None
    check("hunter_ranged", "Ranged" in names(f["log"]["tactic"]) and names(f["log"]["combo"])[:1] == ["Shoot and close"]
          and first and first[1] == "Shot" and f["gaps"][-1] < f["gaps"][0] - 300.0,
          dict(tactics=names(f["log"]["tactic"]), combos=names(f["log"]["combo"])[:4], first=first,
               gap=[round(f["gaps"][0]), round(f["gaps"][-1])]))

    # his long reach, at 70% health
    f = fight("long_reach", 60.0, health(0.5, 70), 14.0, base)
    used = [m[1] for m in f["moves"]]
    after = used[used.index("PowerUp") + 1:] if "PowerUp" in used else []
    check("long_reach", names(f["log"]["phase"]) == ["Hunter", "Long reach"] and used.count("PowerUp") == 1 and "Sweep" in after
          and "Long string" in names(f["log"]["combo"]) and not set(after) & {"Claw", "Lunge"},
          dict(phases=names(f["log"]["phase"]), charges=used.count("PowerUp"), after=sorted(set(after))))
    charge_losses("long_reach", f)

    # the beast, from full health to 40% in one go
    f = fight("beast", 60.0, health(0.5, 40), 16.0, base)
    used = [m[1] for m in f["moves"]]
    after = used[used.index("PowerUp") + 1:] if "PowerUp" in used else []
    on, off = effects(f["record"], "boss", BEAST_EFFECT)
    speeds = [e[6] for e in f["record"]["events"] if e[2] == "attribute" and e[3] == "boss" and e[4] == "MoveSpeed"]
    check("beast", names(f["log"]["phase"]) == ["Hunter", "Beast"] and used.count("PowerUp") == 1 and len(on) == 1 and not off
          and "Claw" in after and set(after) <= {"Claw", "Lunge", "Heavy"} and f["phase"] == 1,
          dict(phases=names(f["log"]["phase"]), charges=used.count("PowerUp"), effect=[on, off], after=sorted(set(after)),
               speeds=sorted(set(round(s) for s in speeds))))
    charge_losses("beast", f)

    # the beast by way of his long reach
    f = fight("beast_from_long", 60.0, health(0.5, 70) + health(6.0, 40), 14.0, base)
    used = [m[1] for m in f["moves"]]
    on, off = effects(f["record"], "boss", BEAST_EFFECT)
    check("beast_from_long", names(f["log"]["phase"]) == ["Hunter", "Long reach", "Beast"] and used.count("PowerUp") == 2
          and len(on) == 1 and not off,
          dict(phases=names(f["log"]["phase"]), charges=used.count("PowerUp"), effect=[on, off]))
    charge_losses("beast_from_long", f)
    check("charge_hits_nothing", len(charging) == 3 and all(spans and min(spans) >= CHARGE and not lost for spans, lost in charging.values()),
          charging)

    # the music box, at full health: twice leaves him the hunter, the third time turns him
    plays = (1.0, 2.0, 5.0)
    f = fight("music_box", 60.0, [at(t, "add_fact", tag=MUSIC_BOX, count=1) for t in plays], 9.0, base)
    turned = next((p[0] for p in f["log"]["phase"] if p[1] == "Beast"), None)
    charges = [m[0] for m in f["moves"] if m[1] == "PowerUp"]
    on, off = effects(f["record"], "boss", BEAST_EFFECT)
    lost = [e for e in f["record"]["events"] if e[2] == "attribute" and e[3] == "boss" and e[4] == "Health" and e[6] < e[5]]
    check("music_box", names(f["log"]["phase"]) == ["Hunter", "Beast"] and turned is not None and plays[2] <= turned <= plays[2] + 0.1
          and len(charges) == 1 and charges[0] >= plays[2] and len(on) == 1 and not off and not lost,
          dict(phases=names(f["log"]["phase"]), turned=turned, charges=charges, effect=[on, off], lost=len(lost)))

    # a punch landing as he charges up, for each change. Twice, as it repeats: once to find when the charge-up starts,
    # then with the punch pressed so that it lands a quarter second into it
    for name, percent, phase, entry in (("charge_stopped", 40, 1, "Transform"), ("extend_stopped", 70, 2, "Extend")):
        plain = fight(name + "_plain", 20.0, health(0.5, percent), 7.0, base)
        begins = next((m[0] for m in plain["moves"] if m[1] == "PowerUp"), None)
        if begins is None:
            check(name, False, "no charge-up to stop")
            continue
        press = begins + 0.25 - PUNCH_LANDS
        f = fight(name, 20.0, health(0.5, percent) + punch_at(plain["record"], press), 9.0, base)
        events = f["record"]["events"]
        stunned = [round(e[1], 3) for e in events if e[2] == "tag" and e[3] == "boss" and e[4] == "Ass.Status.HitStun" and e[5] > 0 and e[1] >= begins]
        ends = [[round(e[1], 3), e[4]] for e in events if e[2] == "ability" and e[3] == "boss" and e[4] != "activated" and e[5].endswith("PowerUp")]
        plain_ends = [[round(e[1], 3), e[4]] for e in plain["record"]["events"]
                      if e[2] == "ability" and e[3] == "boss" and e[4] != "activated" and e[5].endswith("PowerUp")]
        on, off = effects(f["record"], "boss", BEAST_EFFECT)
        charges = [m[0] for m in f["moves"] if m[1] == "PowerUp"]
        later = [m for m in f["moves"] if stunned and m[0] > stunned[0]]
        print(f"    {entry} begins {begins}, punched {press:.3f}, stunned {stunned[:3]}, its ends {ends} (unpunched {plain_ends}), charges {charges}, "
              f"then {later[:4]}, combos {[c for c in f['log']['combo'] if c[0] >= begins][:4]}")
        cut = bool(stunned and ends and plain_ends and abs(ends[0][0] - stunned[0]) < 0.05 and ends[0][0] < plain_ends[0][0] - 0.3)
        check(name, cut and f["phase"] == phase and (len(on) == 1 and not off if phase == 1 else not on)
              and later and later[0][0] < stunned[0] + 3.0,
              dict(begins=begins, stunned=stunned[:2], ends=ends, unpunched=plain_ends, charges=charges, effect=[on, off], then=later[:3]))
    # the beast, the player 5 m off: it pounces
    f = fight("beast_pounces", 500.0, health(0.2, 40), 12.0, base)
    used = [m[1] for m in f["moves"]]
    after = used[used.index("PowerUp") + 1:] if "PowerUp" in used else []
    check("beast_pounces", "Lunge" in after and "Shot" not in after and {"Pounce", "Hunt the runner"} & set(names(f["log"]["combo"])),
          dict(after=after, combos=names(f["log"]["combo"])))
    # the same leap with a stun just as it starts, and with one in the air
    begins = next((m[0] for m in f["moves"] if m[1] == "Lunge"), None)
    if begins is None:
        check("leap_goes_on", False, "no leap to stun")
    else:
        leap = {}
        for when, inputs in (("alone", []), ("ground", stuns([begins + 0.1])), ("air", stuns([begins + 0.5]))):
            events = (fight(f"leap_{when}", 500.0, health(0.2, 40) + inputs, begins + 3.0, base) if inputs else f)["record"]["events"]
            mine = [e for e in events if e[3] == "boss" and begins - 0.005 <= e[1] <= begins + 2.5]
            first = lambda kind, what, *rest: next((round(e[1] - begins, 3) for e in mine if e[2] == kind and what in e and all(r in e for r in rest)), None)
            leap[when] = dict(stunned=first("tag", "Ass.Status.HitStun", 1), immune=first("tag", "Ass.Status.StunImmune", 1),
                              open=first("tag", "Ass.Status.StunImmune", 0), hits=first("anim", "AssHitboxNotifyState", "begin"),
                              hits_end=first("anim", "AssHitboxNotifyState", "end"), ends=first("ability", "ended"))
        alone, ground, air = leap["alone"], leap["ground"], leap["air"]
        same = lambda k: alone[k] is not None and air[k] is not None and abs(alone[k] - air[k]) < 0.02
        check("leap_goes_on", ground["stunned"] is not None and ground["ends"] is not None and ground["ends"] < 0.15
              and ground["immune"] is not None and ground["immune"] > alone["immune"] + 0.3
              and air["stunned"] is None and all(same(k) for k in ("immune", "open", "hits", "ends"))
              and 0.1 < alone["immune"] < 0.5 and abs(alone["open"] - alone["hits_end"]) < 0.05, leap)
    # a punch that lands in the middle of a string: the hunter starts the cut swipe again (his string is whole), the
    # beast loses the cut claw and goes on (a stagger costs it one swipe, not the string). Each scenario runs twice, as
    # it repeats: once to find when the string starts and where the two stand, then with the player turned to the boss
    # and punching so that the punch lands just after the string's first move starts
    for name, combo, move, start, gap in (("hunter_staggered", "String", "Swipe", [], 20.0), ("beast_staggered", "Claws", "Claw", health(0.5, 40), 60.0)):
        plain = fight(name + "_plain", gap, start, 12.0, base)
        begins = next((c[0] for c in plain["log"]["combo"] if c[1] == combo and not c[2]), None)
        if begins is None:
            check(name, False, f"no {combo} to stagger")
            continue
        press = max(0.0, begins - PUNCH_LANDS + 0.1)
        f = fight(name, gap, start + punch_at(plain["record"], press), 12.0, base)
        struck = [round(e[1], 3) for e in f["record"]["events"] if e[2] == "attribute" and e[3] == "boss" and e[4] == "Health" and e[6] < e[5]
                  and e[1] >= begins]
        stunned = [round(e[1], 3) for e in f["record"]["events"] if e[2] == "tag" and e[3] == "boss" and e[4] == "Ass.Status.HitStun" and e[5] > 0]
        ends = next((c[0] for c in f["log"]["combo"] if c[0] > begins + 0.01), 1.e9)
        in_combo = [m for m in f["moves"] if begins - 0.02 <= m[0] < ends]
        cuts = [c for c in f["log"]["combo"] if c[1] == combo and c[2]]
        print(f"    {combo} begins {begins}, punched {press:.3f}, struck {struck[:3]}, stunned {stunned[:3]}, its moves {in_combo}, cut {cuts}")
        whole = [m[1] for m in in_combo] == ([move, move, move, "Heavy"] if combo == "String" else [move, move, move])
        check(name, struck and stunned and not cuts and whole, dict(begins=begins, struck=struck[:2], stunned=stunned[:2], moves=in_combo, cuts=cuts))
    # the way out of a stun lock, in each phase; and one combo, a pause and another, which never set it off
    # (the hunter's stuns start before his first swipe lands, which would push the player away; the others' after the charge-up)
    for phase, start, first in (("Hunter", [], 0.3), ("Long reach", health(0.5, 70), 4.0), ("Beast", health(0.5, 40), 4.0)):
        times = [first + 0.55 * k for k in range(4)]
        f = fight(f"breaks_out_{phase.split()[0].lower()}", 40.0, start + stuns(times + [times[-1] + 0.4]), times[-1] + 2.0, base)
        events = f["record"]["events"]
        begins = [m[0] for m in f["moves"] if m[1] == "Escape"]
        tags = lambda tag, on: [round(e[1], 3) for e in events if e[2] == "tag" and e[3] == "boss" and e[4] == tag and (e[5] > 0) == on]
        landed = [t for t in tags("Ass.Status.HitStun", True) if t >= first - 0.02]
        lifted = [t for t in tags("Ass.Status.HitStun", False) if t >= times[-1]]
        immune = [tags("Ass.Status.StunImmune", True), tags("Ass.Status.StunImmune", False)]
        hurt = [h for h in f["hits"] if begins and begins[0] < h[0] < begins[0] + 0.8]
        check(f"breaks_out ({phase})", names(f["log"]["phase"])[-1] == phase and len(begins) == 1 and times[-1] <= begins[0] <= times[-1] + 0.1
              and len(landed) == 4 and lifted and lifted[0] < times[-1] + 0.2 and len(immune[0]) == 1 and len(immune[1]) == 1 and hurt,
              dict(stunned=landed, begins=begins, lifted=lifted, immune=immune, hurt=hurt))
    first = 1.0
    times = [first + 0.55 * k for k in range(3)]
    f = fight("one_combo_is_safe", 40.0, stuns(times + [t + times[-1] - first + 0.35 + 1.4 for t in times]), 8.0, base)
    landed = [e[1] for e in f["record"]["events"] if e[2] == "tag" and e[3] == "boss" and e[4] == "Ass.Status.HitStun" and e[5] > 0]
    check("one_combo_is_safe", len(landed) == 6 and not [m for m in f["moves"] if m[1] == "Escape"], dict(stunned=landed, moves=f["moves"]))
    # the retreats he punishes. Each runs twice, as it repeats: once to find the moment, then with the player walking
    # away from it. The hunter: the player backs off as the string's heavy starts (it commits, and misses), still
    # walking as the string ends: a shot follows it. The beast: the player walks off while it prowls: the prowl is cut
    # for a lunge
    plain = fight("shoots_runner_plain", 60.0, [], 6.0, base)
    heavy = next((m[0] for m in plain["moves"] if m[1] == "Heavy"), None)
    if heavy is None:
        check("shoots_runner", False, "no heavy to back away from")
    else:
        f = fight("shoots_runner", 60.0, walk_away(plain["record"], heavy + 0.12, heavy + 2.6), 6.0, base)
        string_ends = next((c[0] for c in f["log"]["combo"] if c[0] > heavy and not c[2]), None)
        follows = next((c for c in f["log"]["combo"] if c[0] > heavy and not c[2]), [None, None])[1]
        shots = [m[0] for m in f["moves"] if m[1] == "Shot"]
        check("shoots_runner", follows == "Shoot the runner" and shots and abs(shots[0] - string_ends) < 0.1,
              dict(heavy=heavy, string_ends=string_ends, follows=follows, shots=shots,
                   gap=round(f["gaps"][min(len(f["gaps"]) - 1, int((string_ends or 0) * 60))])))
    plain = fight("hunts_runner_plain", 60.0, health(0.5, 40), 9.0, base)
    prowl = next((c[0] for c in plain["log"]["combo"] if c[1] == "Prowl" and not c[2]), None)
    if prowl is None:
        check("hunts_runner", False, "no prowl to walk away from")
    else:
        f = fight("hunts_runner", 60.0, health(0.5, 40) + walk_away(plain["record"], prowl + 0.1, prowl + 2.5), 9.0, base)
        hunt = next((c[0] for c in f["log"]["combo"] if c[1] == "Hunt the runner" and not c[2]), None)
        cut = [c[1] for c in f["log"]["combo"] if c[2] == "Reaction Cut"]
        lunges = [m[0] for m in f["moves"] if m[1] == "Lunge" and hunt is not None and abs(m[0] - hunt) < 0.1]
        check("hunts_runner", hunt is not None and prowl < hunt < prowl + 1.5 and "Prowl" in cut and lunges,
              dict(prowl=prowl, hunt=hunt, cut=cut, lunges=lunges))
    wrong = [s for s in STEPS if not (0.6 * STEP[0] <= s[3] <= 1.2 * STEP[0])
             or abs(s[4] - (STEP[1] if s[2] == "StepRight" else -STEP[1])) > 20.0]
    check("steps_sideways", STEPS and not wrong, dict(steps=len(STEPS), wrong=wrong[:6], first=STEPS[:4]))
    check("no_failed_moves", not FAILED, FAILED[:8])
    return problems


def own_room(check):
    """The second floor of the run, as the game builds it: its boss room is the second boss's, and the boss in it,
    left to itself, notices the player 4 m in front of it and fights: combos start, it closes in, no move fails."""
    # a floor's facts go with the floor: two plays of the music box here, none on the next floor
    played = tool("add_fact", tag=MUSIC_BOX, count=2, clear=True)["count"]
    tool("run_action", action="next_floor")
    wait_until(lambda: (s := tool("run_state"))["floor"] == 2 and s["player"], timeout=60, every=1.0, what="floor 2 with its player")
    level = wait_loaded()
    carried = tool("add_fact", tag=MUSIC_BOX, count=0)["count"]
    rooms = sorted(t["map"] for t in level["tiles"] if "Boss" in t["map"])
    bosses = [c for c in tool("list_characters") if "Boss" in c["class"]]
    if rooms != ["TileBoss02"] or [c["class"] for c in bosses] != ["BP_Boss2_C"]:
        check("own_room", False, dict(rooms=rooms, bosses=[c["class"] for c in bosses]))
        return
    boss = bosses[0]
    bx, by, bz = boss["location"]
    tool("set_player_attribute", attribute="Defense", value=1000.0)
    # in front of it (it faces -Y in its room), 3 m off and 2.5 m to its side (the room's flag stands right before it),
    # on the room's floor below its step
    spot = (bx + 250.0, by - 300.0)
    # entering a doored room, the game puts the player just inside the wall it came through and closes the doors: into
    # the room first, then to the spot
    tool("teleport_player", x=spot[0], y=spot[1] - 400.0, z=bz + 10.0)
    wait_game(0.2)
    tool("teleport_player", x=spot[0], y=spot[1], z=bz + 10.0)
    tool("set_player_facing", yaw=90.0)
    wait_game(1.0)
    px, py, _ = tool("pie_player_state")["location"]
    if abs(px - spot[0]) > 50.0 or abs(py - spot[1]) > 50.0:
        check("own_room", False, f"the player was put at {spot} and stands at {(px, py)}")
        return
    wait_game(7.0)
    state = tool("pattern_state", actor_path=boss["path"])
    now = next(c for c in tool("list_characters") if c["path"] == boss["path"])
    combos = [line.split(" ", 2)[2] for line in state["log"] if line.split(" ", 2)[1] == "Combo" and "[" not in line]
    failed = [line for line in state["log"] if line.split(" ", 2)[1] == "Command" and "[" in line]
    moved = ((now["location"][0] - bx) ** 2 + (now["location"][1] - by) ** 2) ** 0.5
    results["own_room"] = dict(log=state["log"], where=state["where"])
    check("own_room", len(combos) >= 2 and not failed and moved > 150.0 and played == 2 and carried == 0,
          dict(combos=combos[:8], failed=failed[:4], moved=round(moved), music_box=[played, carried], where=state["where"][:80]))


def suite(ctx):
    mygame.use(ctx)
    ctx.reset()
    player = tool("pie_player_state")
    ar.PLAYER_PATH[0] = next(c["path"] for c in tool("list_characters") if c["actor"] == player["actor"])
    base = strict.base_attributes(player)
    if os.environ.get("MYGAME_BOSS2_REACH"):
        (ctx.out / "boss2_reach.json").write_text(json.dumps(reach(base), indent=1))
        return {"ok": True, "checks": 0, "problems": [], "files": {}}
    results.clear()
    FAILED.clear()
    STEPS.clear()
    problems = run_all(base)
    own_room(lambda name, ok, detail: (results["checks"].update({name: {"pass": bool(ok), "detail": detail}}),
                                       print(f"  {'PASS' if ok else 'FAIL'} {name}: {str(detail)[:400]}"),
                                       ok or problems.append(f"{name}: {str(detail)[:300]}")))
    ctx.reset()  # the next suite starts from the known state, not from floor 2
    (ctx.out / "boss2.json").write_text(json.dumps(results, indent=1))
    return {"ok": not problems, "checks": len(results["checks"]), "problems": problems, "files": {"boss2.json": None}}
