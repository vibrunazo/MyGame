"""Rules of the fight that aren't one move's: what a jump can cut, what dies with a character, what an effect leaves behind.

  jump_waits    a jump pressed in an attack that hasn't hit doesn't cut it (MyGame#39): tapped it is dropped, held it goes as the
                attack hits, or as it ends when it hits nobody; the touch controls' button for jump and dash the same; and
                an uppercut isn't cut either
  dead_attack   an enemy killed in the middle of his punch, by a burn or at once, no longer hits (MyGame#8)
  thrown_body   death throws a body that lies or stands, not one a kick has already sent flying: killed in the air it goes
                about as far and as high as one that lives (MyGame#23), and the throw is the same at 30 and 60 frames a second
  fire_hands    the fire fists' trail and sound go with the effect (MyGame#9), and one of two that go leaves the other's
  duration_bar  an effect's bar is up as long as the effect, on the screen or off it (MyGame#34); one taken away early too
  crowd         every enemy of floor 26 walks (MyGame#32: the crowd had fewer places than the floor had enemies)
"""
import json

from unreal_agent_tools.testing import PLAY

import mygame
from mygame import objects, start_run, tool, wait_game, wait_loaded, wait_until
import knockdown as kd
from knockdown import at, play, setup, spawn, tap, use

HERE, FAR = kd.SPOT, (-560.0, -300.0)  # the far side of the start room: 1250 cm of floor before the wall
STUN_IMMUNE, FIRE, BURN = (f"/Game/Abilities/{n}.{n}_C" for n in ("GE_StunImmune", "GE_FirePunch", "GE_FireDot"))
UPPERCUT = [at(0.0, "press_input", button="Super", pressed=True), *tap("Punch", 0.05), at(0.2, "press_input", button="Super", pressed=False)]
FLOOR, STILL = 26, 30.0


def drops(rows):
    """When a character lost health."""
    return [round(b[0], 3) for a, b in zip(rows, rows[1:]) if b[6] < a[6]]


def moved(p, q):
    return ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5


def jump_waits(check):
    tool("learn_item_abilities", item_asset_path="/Game/Blueprints/Items/DA_LearnUppercut")

    def jump(start, press, seconds=1.6, gap=90.0):
        """[when the player rises, when the enemy is hit]"""
        setup(HERE, 0.0)
        e = spawn(kd.PUNCHER[0], HERE[0] + gap, HERE[1], 180.0)
        setup(HERE, 0.0)
        p, w = play(start + press, seconds, e)
        tool("destroy_actor", actor_path=e)
        # the hit freezes both for a moment, so the first centimeter of the jump takes a while: any rise is its start
        up = next((round(b[0], 3) for a, b in zip(p.rows, p.rows[1:]) if b[3] > a[3] + 0.05 and b[0] > press[0][0]), None)
        return [up, next(iter(drops(w.rows)), None)]
    touch = lambda t: [at(t, "jump_or_dash", forward=0.0, right=0.0), at(t + 1.2, "press_input", button="Jump", pressed=False)]
    seen = {}
    punch = tap("Punch", 0.0)
    for t in (0.1, 0.2, 0.3):
        seen[f"tap {t}"] = up, hit = jump(punch, tap("Jump", t))
        check(f"jump_tap_{t}", up is None and hit is not None, dict(rises=up, hits=hit))
    for name, press in (("held 0.1", tap("Jump", 0.1, 1.2)), ("held 0.3", tap("Jump", 0.3, 1.2)), ("touch 0.2", touch(0.2))):
        seen[name] = up, hit = jump(punch, press)
        check(f"jump_{name.replace(' ', '_')}", hit is not None and up is not None and 0.0 <= up - hit <= 0.05, dict(rises=up, hits=hit))
    up, hit = jump(punch, tap("Jump", 0.1, 1.4), gap=400.0)
    check("jump_held_miss", hit is None and up is not None and up > 0.4, dict(rises=up, hits=hit))
    up, hit = jump(UPPERCUT, tap("Jump", 0.2))
    check("uppercut_not_cut", up is None and hit is not None, dict(rises=up, hits=hit))


def dead_attack(check):
    def punched(extra, health):
        setup(HERE, 0.0)
        e = spawn(kd.PUNCHER[0], HERE[0] + 85.0, HERE[1], 180.0, health=health)
        setup(HERE, 0.0)
        p, w = play(use(0.0, e, kd.PUNCHER[1]) + extra(e), 1.4, e)
        tool("destroy_actor", actor_path=e)
        return next((round(r[0], 3) for r in w.rows if r[6] <= 0), None), drops(p.rows)
    _, alive = punched(lambda e: [], 1000.0)
    check("punch_hits", len(alive) == 1, dict(hurt=alive))
    for before in (0.2, 0.05, 0.02):
        died, hurt = punched(lambda e: [at(alive[0] - before, "kill_character", actor_path=e)], 1000.0)
        check(f"killed_{before}_before", died is not None and died < alive[0] and not hurt, dict(died=died, hurt=hurt))
    died, hurt = punched(lambda e: [at(0.0, "apply_effect", actor_path=e, effect_class_path=BURN)], 1.0)
    check("burnt_before", died is not None and died < alive[0] and not hurt, dict(died=died, hurt=hurt))


def thrown_body(check):
    def body(inputs, health=1000.0, seconds=2.0):
        """[how far along the floor its hips went, how high above where they were], at most"""
        setup(FAR, 0.0)
        e = spawn(kd.PUNCHER[0], FAR[0] + 90.0, FAR[1], 180.0, health=health)
        setup(FAR, 0.0)
        _, w = play(inputs(e), seconds, e)
        tool("destroy_actor", actor_path=e)
        return [round(max(moved(w.rows[0][9], r[9]) for r in w.rows)), round(max(r[9][2] for r in w.rows) - w.rows[0][9][2])]
    kick, kill = tap("Kick", 0.0), lambda t: (lambda e: [at(t, "kill_character", actor_path=e)])
    ue, stands = mygame._ctx.ue, {}
    for fps in (60, 30):
        ue.call_tool(PLAY, "PushFixedStep", {"fps": float(fps)})
        try:
            lives = body(lambda e: kick)
            air = [body(lambda e, t=t: kick + kill(t)(e)) for t in ((0.47, 0.5, 0.53) if fps == 60 else ()) + (0.57, 0.65, 0.8)]  # the kick pushes him until 0.55
            kicked, stands[fps] = body(lambda e: kick, health=1.0), [body(kill(0.2)) for _ in range(6)]
        finally:
            ue.call_tool(PLAY, "PopFixedStep", {})
        check(f"thrown_in_the_air_{fps}", all(far <= lives[0] * 1.15 and up <= lives[1] + 40 for far, up in air), dict(lives=lives, killed_in_the_air=air, killed_by_the_kick=kicked))
    up = {fps: sum(u for _, u in s) / len(s) for fps, s in stands.items()}
    # 170 cm on average, as before the throw was a speed (20 bodies at 60 frames a second; 434 at 30 then)
    check("thrown_standing", all(130 <= u <= 210 for u in up.values()), dict(stands=stands, up=up))


def fire_hands(check):
    def look():
        o = next(o["properties"] for o in objects(kd.PLAYER[0], ["GetPunchSlash", "GetPunchWeakWoosh"]))
        return [str(o[n]).rsplit(".", 1)[-1].strip("'") for n in ("GetPunchSlash", "GetPunchWeakWoosh")]
    player = kd.PLAYER[0]
    apply = lambda: (tool("apply_effect", actor_path=player, effect_class_path=FIRE), wait_game(0.3))
    remove = lambda: (tool("remove_effect", actor_path=player, effect_class_path=FIRE), wait_game(0.3))
    before = look()
    apply()
    burning = look()
    remove()
    after = look()
    apply()
    again = look()
    remove()
    check("fire_hands", burning == again == ["FX_TrailFire", "FireWhoosh_Cue"] and before == after and before[0] != burning[0] and before[1] != burning[1],
          dict(before=before, burning=burning, after=after, again=again))


def duration_bar(check):
    boss = "/Game/Blueprints/Chars/Boss1/BP_Boss1"
    away = lambda e: tool("teleport_actor", actor_path=e, x=HERE[0], y=HERE[1], z=5000.0)  # far above, and falling back for 3 s
    for where in ("on_screen", "off_screen", "taken_away"):
        setup(HERE, 0.0)
        e = spawn(boss, HERE[0] + 150.0, HERE[1], 180.0)
        if where == "off_screen":
            away(e)
        wait_game(0.2)
        tool("apply_effect", actor_path=e, effect_class_path=STUN_IMMUNE, set_by_caller=json.dumps({"Ass.Data.StunImmune": 2.0}))
        t0, up, down = mygame.game_time(), None, None
        while down is None and (t := round(mygame.game_time() - t0, 2)) < 3.5:
            bars = [b["in_panel"] for b in tool("health_bar_durations", actor_path=e)]
            up = t if up is None and bars == [True] else up
            down = t if up is not None and not bars else None
            if where == "taken_away" and up is not None and t > 0.5:
                tool("remove_effect", actor_path=e, effect_class_path=STUN_IMMUNE)
            wait_game(0.05)
        tool("destroy_actor", actor_path=e)
        lasts = (0.4, 1.0) if where == "taken_away" else (1.8, 2.3)
        check(f"bar_{where}", up is not None and up < 0.2 and down is not None and lasts[0] <= down <= lasts[1], dict(up=up, down=down))


def crowd(check):
    tool("run_action", action="go_to_floor", floor=FLOOR)
    wait_until(lambda: (s := tool("run_state"))["floor"] == FLOOR and s["player"], timeout=60, every=0.5, what=f"floor {FLOOR}")
    wait_loaded(60)
    tool("set_player_attribute", attribute="Defense", value=1000.0)
    enemies = [c for c in tool("list_characters") if c["team"] == 1 and c["health"] > 0]
    for c in enemies:
        tool("ai_target", actor_path=c["path"], set_player=True)
    wait_game(3.0)
    now = {c["path"]: c for c in tool("list_characters")}
    still = [c["class"] for c in enemies if c["path"] in now and moved(c["location"], now[c["path"]]["location"]) < STILL]
    check("crowd", len(enemies) > 150 and not still, dict(enemies=len(enemies), still=still[:10], count=len(still)))


GROUPS = {f.__name__: f for f in (jump_waits, dead_attack, thrown_body, fire_hands, duration_bar, crowd)}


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
    name = tool("pie_player_state")["actor"]
    kd.PLAYER[0] = next(c["path"] for c in tool("list_characters") if c["actor"] == name)
    for group in only or GROUPS:
        GROUPS[group](check)
    (ctx.out / "combat.json").write_text(json.dumps(record, indent=1))
    return {"ok": not problems, "checks": checks, "problems": problems, "files": {}}
