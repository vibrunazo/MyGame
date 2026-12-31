"""Knockdowns (MyGame#52): certain moves and too many stuns in a row put a character on the floor, where most attacks
miss, and the player gets up with a rising attack, a roll, or plainly.

Every enemy is a fresh one of its class, frozen; the scenario starts its moves. A phase is what its body plays:
Fall, Land (it lies in its last pose), then GetUp, Attack or Roll.

  enemy_knocked     the player's kick knocks an enemy down: it falls, lies there and stands up, its Poise full again
  loose             from the fall until it gets up its arms and legs hang loose, moved by the physics, and nothing else of it,
                    and no foot goes into the floor; back on its feet nothing is; one that dies meanwhile goes limp all over; a move to get up with
                    starts with no loose limb, or its hits would come later in the frame than any other move's
  meter             an enemy's plain punches knock the player down on the fourth stun in a row, not before; back on his
                    feet he can be stunned again at once (no immunity)
  meter_empties     three, a rest and three more never do
  floor             on the floor and getting up, a punch misses the player; a slam and the punch from a jump reach an enemy
                    there, do damage and nothing else: it gets up when it would have
  down_punch        the punch down from a jump meets that enemy down there, the player all but on the floor, whenever in the jump it
                    is pressed and up to 75 cm beside it; the enemy's capsule is as low as its body while it lies there, and
                    a whole one again on its feet, which never moved
  rise_plain        with no button he stands up on his own after a second
  rise_attack       an attack button gets him up with an uppercut that knocks down the enemies all around him, each thrown away from him
  rise_roll         dash or jump gets him up rolling: along the held direction, or away from the attacker with none
  held_button       a button held since before he was hit chooses nothing
  juggle            the player can't be hit in the air once he is knocked down (an enemy can: the abilities suite's juggles)
  not_down          a boss isn't knocked down, and neither is an enemy in a move no stun stops
  ai_on             an enemy with its AI on lies still, and attacks the player once it is up
  not_forever       two enemies that never stop: he is back in control again and again
"""
import json
import math

import mygame
from mygame import floor_z, start_run, tool, wait_game, wait_until

CHARS = "/Game/Blueprints/Chars"
PUNCHER, KICKER = (f"{CHARS}/EMelee1/BP_Enemy1", f"{CHARS}/EMelee1/AT_EMelee1_DamageEnemy1"), (f"{CHARS}/EKicker/BP_EnemyKicker", f"{CHARS}/EKicker/AT_EKicker_KickerKick")
# the start room: walled, with no enemies, and no items in this row
SPOT = (150.0, -300.0)
ABILITIES = "/Game/Abilities/AT_Abilities_"
PLAYER = [None]
# the kicker's kick on him, the same every time: the health it takes, how far he flies and when he lands
KICK = {}


def at(t, hook, **kwargs):
    return [t, "call", hook, kwargs]


def tap(button, t, length=0.06):
    return [at(t, "press_input", button=button, pressed=True), at(t + length, "press_input", button=button, pressed=False)]


def go(t, forward=0.0, right=0.0):
    return [at(t, "move_input", forward=forward, right=right)]


def use(t, enemy, template):
    return [at(t, "activate_ability_template", actor_path=enemy, template_path=template)]


def stand_z(x, y):
    return floor_z(x, y) + 100.0


def spawn(cls, x, y, yaw, health=1000.0):
    path = tool("spawn_enemy", class_path=f"{cls}.{cls.rsplit('/', 1)[1]}_C", x=x, y=y, z=stand_z(x, y), yaw=yaw)["path"]
    for a in ("MaxHealth", "Health"):
        tool("set_character_attribute", actor_path=path, attribute=a, value=health)
    return path


def setup(player=SPOT, yaw=0.0):
    """The player alone in the start room, on his feet, with health to spare."""
    for b in ("Punch", "Kick", "Cast", "Jump", "Super", "Ultra"):
        tool("press_input", button=b, pressed=False)
    tool("move_input", forward=0.0, right=0.0)
    wait_until(lambda: tool("character_state", actor_path=PLAYER[0])["knockdown"] == "NONE", timeout=20, what="the player on his feet")
    for a, v in (("MaxHealth", 1000.0), ("Health", 1000.0), ("Defense", 1.0), ("MaxMana", 100.0), ("Mana", 100.0)):
        tool("set_player_attribute", attribute=a, value=v)
    tool("reset_stun_count", actor_path=PLAYER[0])
    tool("teleport_player", x=player[0], y=player[1], z=stand_z(*player))
    tool("set_player_facing", yaw=yaw)
    wait_game(0.5)


def play(inputs, duration, *enemies):
    """Plays the inputs and returns what the player and the enemies did, frame by frame, each as a Watched."""
    paths = [PLAYER[0], *enemies]
    tool("run_timeline", spec=json.dumps({"dummy": enemies[0] if enemies else None, "duration": duration, "settle": 0.0, "inputs": inputs, "watch": paths}))
    result = wait_until(lambda: (t := tool("timeline_result"))["done"] and t, timeout=120, every=0.05, what="the scenario")["result"]
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    seen = [Watched(result["watch"][p]) for p in paths]
    seen[0].tags = result["player_tags"]
    return seen


class Watched:
    """A character's frames: [t, x, y, z, yaw, montage:section, health, bones the physics moves, the lower toe joint's height,
    where the pelvis is]."""

    def __init__(self, rows):
        self.rows = rows
        self.phases = []  # [name, from, to] of each knockdown phase
        for r in rows:
            name = r[5].split(":")[0].removeprefix("AM_Knockdown_") if r[5].startswith("AM_Knockdown_") else ""
            if self.phases and self.phases[-1][0] == name:
                self.phases[-1][2] = r[0]
            else:
                self.phases.append([name, r[0], r[0]])
        self.phases = [[n, round(a, 3), round(b, 3)] for n, a, b in self.phases if n]

    def names(self):
        return [p[0] for p in self.phases]

    def span(self, name):
        return next(([a, b] for n, a, b in self.phases if n == name), None)

    def row(self, t):
        return next((r for r in self.rows if r[0] >= t), self.rows[-1])

    def lost(self, a=0.0, b=1e9):
        """Health lost between two times."""
        return round(self.row(a)[6] - self.row(b)[6], 1)

    def reacted(self):
        """The animations its body played besides the knockdown's, from the first fall until it was up."""
        a, b = self.phases[0][1], self.phases[-1][2]
        return sorted({r[5].split(":")[0] for r in self.rows if a <= r[0] <= b and r[5] and not r[5].startswith("AM_Knockdown_")})

    def loose(self, a, b):
        """The different sets of its body parts the physics moved between two times."""
        return sorted({tuple(r[7]) for r in self.rows if a <= r[0] <= b})

    def toes(self, a, b):
        """How far above the floor its lower toe joint stayed between two times (the lowest)."""
        return round(min(r[8] for r in self.rows if a <= r[0] <= b) - floor_z(*SPOT), 1)

    def moved(self, a, b):
        p, q = self.row(a), self.row(b)
        return [round(q[1] - p[1]), round(q[2] - p[2])]


def knocked(check):
    """Who is knocked down, and by what."""
    x, y = SPOT
    enemy = spawn(PUNCHER[0], x + 95, y, 180.0)
    setup()
    player, e = play(tap("Kick", 0.0), 6.0, enemy)
    after = tool("character_state", actor_path=enemy)
    flew = e.moved(0, 6)[0]
    check("enemy_knocked", e.names() == PLAIN and e.lost() > 0 and after["knockdown"] == "NONE" and after["poise"] == 5.0,
          dict(phases=e.phases, flew=flew, lost=e.lost(), after=[after["knockdown"], after["poise"]]))

    fall, up = e.span("Fall")[0], e.span("GetUp")[0]
    seen = dict(before=e.loose(0, fall), down=e.loose(fall + 0.1, up - 0.02), after=e.loose(up + 0.2, 6.0), toes=e.toes(fall + 0.1, up - 0.02))
    tool("destroy_actor", actor_path=enemy)
    enemy = spawn(PUNCHER[0], x + 95, y, 180.0)
    setup()
    items = set(tool("actors_of_class", class_path=PICKUP))
    _, e = play(tap("Kick", 0.0) + [at(fall + 0.3, "kill_character", actor_path=enemy)], 2.0, enemy)
    for path in set(tool("actors_of_class", class_path=PICKUP)) - items:  # its loot, which would heal the player later
        tool("destroy_actor", actor_path=path)
    seen["dead"] = e.loose(fall + 0.4, 2.0)
    check("loose", seen["before"] == seen["after"] == [()] and seen["down"] == [LIMBS] and seen["toes"] >= 0 and len(seen["dead"]) == 1 and {"pelvis", "head", *LIMBS} <= set(seen["dead"][0]), seen)

    def punches(times, end):
        """The puncher hits him at each time, put back in reach before every punch."""
        out = []
        for t in times:
            out += [at(t - 0.1, "teleport_player", x=x, y=y, z=stand_z(x, y))] + use(t, enemy, PUNCHER[1])
        return play(out, end, enemy)[0]

    tool("destroy_actor", actor_path=enemy)
    enemy = spawn(PUNCHER[0], x + 95, y, 180.0)
    setup()
    player = punches([0.2 + 1.2 * i for i in range(4)] + [6.8], 8.0)
    hits = [round(b[0], 2) for a, b in zip(player.rows, player.rows[1:]) if b[6] < a[6]]
    stunned = any("GetHit" in r[5] for r in player.rows if r[0] > hits[-1])
    check("meter", len(hits) == 5 and player.names() == PLAIN and player.phases[0][1] >= hits[3] - 0.05 and stunned, dict(hits=hits, phases=player.phases, stunned_again=stunned))
    setup()
    player = punches([0.2, 1.4, 2.6, 5.4, 6.6, 7.8], 9.5)
    hits = [round(b[0], 2) for a, b in zip(player.rows, player.rows[1:]) if b[6] < a[6]]
    check("meter_empties", len(hits) == 6 and not player.phases, dict(hits=hits, phases=player.phases))
    tool("destroy_actor", actor_path=enemy)


def felled(more, duration, *others, start=SPOT):
    """The kicker knocks him down at the start (he falls away from it, along -X); more(t) are the inputs, from the time he
    lands, and others are the other enemies, gone afterwards like the kicker."""
    kicker = spawn(KICKER[0], start[0] + 95, start[1], 180.0)
    setup(start)
    try:
        return play(use(0.0, kicker, KICKER[1]) + more(KICK.get("lands", 0.0)), duration, kicker, *others)
    finally:
        for path in (kicker, *others):
            tool("destroy_actor", actor_path=path)


def floor(check):
    """On the floor."""
    x, y = SPOT
    puncher = spawn(PUNCHER[0], x + KICK["flew"] + 95, y, 180.0)
    # punched as he lies there and as he stands up
    player, _, _ = felled(lambda t: use(t - 0.2, puncher, PUNCHER[1]) + use(t + 0.65, puncher, PUNCHER[1]), 3.0, puncher)
    check("floor: a punch misses him", player.names() == PLAIN and player.lost() == KICK["lost"], dict(phases=player.phases, lost=player.lost()))

    other = spawn(KICKER[0], x - 50, y, 180.0)
    player, _, _ = felled(lambda t: use(0.2, other, KICKER[1]), 3.0, other)
    check("juggle: a kick misses him in the air", player.names() == PLAIN and player.lost() == KICK["lost"], dict(phases=player.phases, lost=player.lost()))

    # an enemy the player knocked down, met where it lies. The slam winds up for 1.5 s, so it follows the uppercut, which
    # sends an enemy high; the others follow the kick
    tool("learn_ability", template_path=f"{ABILITIES}Upper", input="Cast")
    tool("learn_item_abilities", item_asset_path="/Game/Blueprints/Items/DA_LearnSmash")
    slam = [at(1.2, "press_input", button="Super", pressed=True), *tap("Punch", 1.3, 0.8), at(2.2, "press_input", button="Super", pressed=False)]
    for move, first, inputs, reaches in (("a slam", "Cast", slam, True), ("a jump punch", "Kick", tap("Jump", 1.0, 0.2) + tap("Punch", 1.25), True), ("a punch", "Kick", tap("Punch", 1.2), False)):
        flew = 0.0
        for go_there in (False, True):  # first where it falls, then what the move does there
            enemy = spawn(PUNCHER[0], x + 95, y, 180.0)
            setup()
            there = [at(0.9, "teleport_player", x=x + 95 + flew - 85, y=y, z=stand_z(x, y))] + inputs if go_there else []
            e = play(tap(first, 0.0) + there, 7.0 if go_there else 2.5, enemy)[1]
            tool("destroy_actor", actor_path=enemy)
            flew = flew or e.moved(0, 2.5)[0]
        (down, _), up = e.span("Land"), e.span("GetUp")
        lost = e.lost(down - 0.02, up[1])
        check(f"floor: {move} at an enemy there", e.names() == PLAIN and not e.reacted() and (lost > 0) == reaches and 2.9 < up[0] - down < 3.1 and max(map(abs, e.moved(down, up[1]))) < 10,
              dict(lost=lost, phases=e.phases, moved=e.moved(down, up[1]), reacted=e.reacted()))


def down_punch(check):
    """Where the punch down from a jump meets an enemy on the floor. The kick lays it 398 cm away."""
    x, y = SPOT
    lies, stands = x + 95 + 398, floor_z(x, y) + 98
    for name, gap, side, punch in (("early", 85, 0, 0.12), ("late", 85, 0, 0.7), ("beside it", 65, 75, 0.35), ("past it", 230, 0, 0.35)):
        enemy = spawn(PUNCHER[0], x + 95, y, 180.0)
        setup()
        there = [at(1.2, "teleport_player", x=lies - gap, y=y + side, z=stand_z(x, y)), *tap("Jump", 1.25, 0.2), *tap("Punch", 1.25 + punch)]
        player, e = play(tap("Kick", 0.0) + there, 5.5 if name == "early" else 2.8, enemy)
        tool("destroy_actor", actor_path=enemy)
        hit = next((b[0] for a, b in zip(e.rows, e.rows[1:]) if a[0] > 1.2 and b[6] < a[6]), None)
        height = None if hit is None else round(player.row(hit)[3] - stands)
        lying = round(e.row(2.0)[3] - stands)
        ok = (hit is None) if name == "past it" else hit is not None and height <= 45
        if name == "early":  # and it gets up whole
            ok = ok and e.names() == PLAIN and abs(e.rows[-1][3] - e.rows[0][3]) < 3
        check(f"down_punch: {name}", ok and -62 <= lying <= -56, dict(hit=hit, height=height, lying=lying, after=round(e.rows[-1][3] - stands)))


def rise(check):
    """The ways up."""
    x, y = SPOT
    fallen = x + KICK["flew"]
    around = [spawn(PUNCHER[0], fallen + dx, y + dy, 0.0) for dx, dy in ((95, 0), (-95, 0), (0, 95))]
    player, _, *rest = felled(lambda t: tap("Kick", t + 0.1), 6.5, *around)
    up = player.span("Attack") or [0, 0]
    flew = [e.moved(0, 6.5) for e in rest]  # away from the player: one ahead, one behind, one beside
    away = flew[0][0] > 150 and flew[1][0] < -150 and flew[2][1] > 150
    check("rise_attack", away and player.loose(*up) == [()] and player.names() == ["Fall", "Land", "Attack"] and 0.25 < up[0] - KICK["lands"] < 0.4 and player.lost() == KICK["lost"] and all(e.names() == PLAIN and e.lost() > 0 for e in rest),
          dict(phases=player.phases, lost=player.lost(), around=[e.names() for e in rest], flew=flew))

    for name, inputs, way in (("held", lambda t: go(t, right=1.0) + tap("Jump", t + 0.1) + go(t + 0.6), (0, 1)), ("a dash", lambda t: [at(t + 0.1, "dash_player", forward=0.0, right=-1.0)], (0, -1)),
                              ("none", lambda t: tap("Jump", t + 0.1), (-1, 0))):
        start = (x + 250.0, y)
        puncher = spawn(PUNCHER[0], start[0] + KICK["flew"] + 95, y, 180.0)
        player, _, _ = felled(lambda t: inputs(t) + use(t + 0.1, puncher, PUNCHER[1]), 3.0, puncher, start=start)
        roll = player.span("Roll") or [0, 0]
        went = player.moved(roll[0] - 0.02, roll[1])
        along, aside = went[0] * way[0] + went[1] * way[1], abs(went[0] * way[1]) + abs(went[1] * way[0])
        yaw = math.radians(player.row(roll[1])[4])  # it goes backwards: his back is to its way
        back = -(math.cos(yaw) * way[0] + math.sin(yaw) * way[1])
        check(f"rise_roll: direction {name}", player.loose(*roll) == [()] and player.names() == ["Fall", "Land", "Roll"] and 280 < along < 400 and aside < 40 and back > 0.99 and player.lost() == KICK["lost"],
              dict(phases=player.phases, went=went, back=round(back, 3), lost=player.lost()))

    player, _ = felled(lambda t: [at(0.0, "press_input", button="Punch", pressed=True), at(2.9, "press_input", button="Punch", pressed=False)], 3.0)
    check("held_button", player.names()[:3] == PLAIN, dict(phases=player.phases))


def limits(check):
    """Who isn't knocked down, and nobody for good."""
    x, y = SPOT
    enemy = spawn(f"{CHARS}/Boss1/BP_Boss1", x + 95, y, 180.0)
    setup()
    _, e = play(tap("Kick", 0.0), 1.5, enemy)
    check("not_down: a boss", e.lost() > 0 and not e.phases, dict(lost=e.lost(), phases=e.phases))
    tool("destroy_actor", actor_path=enemy)
    enemy = spawn(PUNCHER[0], x + 95, y, 180.0)
    setup()
    tool("apply_effect", actor_path=enemy, effect_class_path="/Game/Abilities/GE_StunImmune.GE_StunImmune_C", set_by_caller=json.dumps({"Ass.Data.StunImmune": 5.0}))
    _, e = play(tap("Kick", 0.0), 1.5, enemy)
    poise = tool("character_state", actor_path=enemy)["poise"]
    check("not_down: one no stun stops", e.lost() > 0 and not e.phases and poise == 5.0, dict(lost=e.lost(), phases=e.phases, poise=poise))
    tool("destroy_actor", actor_path=enemy)

    # an enemy with its AI on: it lies still and comes back for the player once it is up
    enemy = spawn(PUNCHER[0], x + 95, y, 180.0)
    setup()
    player, e = play(tap("Kick", 0.0) + [at(0.6, "set_ai_enabled", actor_path=enemy, enabled=True)], 11.0, enemy)
    down, up = e.span("Land") or [0, 0], e.span("GetUp") or [0, 0]
    check("ai_on", e.names() == PLAIN and not e.reacted() and max(map(abs, e.moved(down[0], up[1]))) < 10 and player.lost(0, up[1]) == 0 and player.lost(up[1]) > 0,
          dict(phases=e.phases, moved=e.moved(down[0], up[1]), lost=[player.lost(0, up[1]), player.lost(up[1])], reacted=e.reacted()))
    tool("destroy_actor", actor_path=enemy)

    # a kick that kills knocks nobody down: the dead don't get up
    enemy = spawn(PUNCHER[0], x + 95, y, 180.0)
    setup()
    tool("set_character_attribute", actor_path=enemy, attribute="Health", value=5.0)
    _, e = play(tap("Kick", 0.0), 3.5, enemy)
    check("not_down: one the hit kills", not {"Land", "GetUp"} & set(e.names()), dict(phases=e.phases))

    kicker, puncher = spawn(KICKER[0], x + 95, y, 180.0), spawn(PUNCHER[0], x - 95, y, 0.0)
    setup()
    end, inputs = 10.0, []
    for i in range(int(end / 0.6)):
        inputs += use(0.6 * i, puncher, PUNCHER[1]) + use(0.6 * i + 0.02, kicker, KICKER[1])
        # back between them: the hits send him away, and the kicker's lunge carries it past him
        inputs += [at(0.6 * i + 0.3, "teleport_player", x=x, y=y, z=stand_z(x, y)), at(0.6 * i + 0.55, "teleport_actor", actor_path=kicker, x=x + 95, y=y, z=stand_z(x, y), yaw=180.0)]
    player, _, _ = play(inputs, end, kicker, puncher)
    falls = [p[1] for p in player.phases if p[0] == "Fall"]
    ups = [p[2] for p in player.phases if p[0] == "GetUp"]
    longest = max(b - a for a, b in zip(falls, ups))
    check("not_forever", len(ups) >= 3 and longest < 2.5, dict(times=len(ups), longest=round(longest, 2), lost=player.lost()))
    for path in (kicker, puncher):
        tool("destroy_actor", actor_path=path)


PLAIN = ["Fall", "Land", "GetUp"]
PICKUP = "/Script/MyGame.Pickup"
LIMBS = ("thigh_l", "thigh_r", "upperarm_l", "upperarm_r", "calf_l", "calf_r")
GROUPS = dict(knocked=knocked, floor=floor, down_punch=down_punch, rise=rise, limits=limits)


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
    PLAYER[0] = next(c["path"] for c in tool("list_characters") if c["actor"] == name)
    player, _ = felled(lambda t: [], 3.0)
    up = player.span("GetUp")
    KICK.update(lost=player.lost(), flew=player.moved(0, 3)[0], lands=player.span("Land")[0])
    check("rise_plain", player.names() == PLAIN and KICK["flew"] < -300 and 0.9 < up[0] - KICK["lands"] < 1.1, dict(phases=player.phases, **KICK))
    for name in only or GROUPS:
        GROUPS[name](check)
    (ctx.out / "knockdown.json").write_text(json.dumps(record, indent=1))
    return {"ok": not problems, "checks": checks, "problems": problems, "files": {}}
