"""MyGame's enemy patterns (Ass Plan.md Step 7): BT_AIBase written in the plugin's pattern vocabulary, as data assets
(UMyPatternAsset) under /Game/Blueprints/AI/Patterns. Run `build()` in the editor to write them again; the assets are
committed, this script is how they were made.

One builder, melee(), with each controller's ranges: PA_Melee (enemy1-3), PA_Kicker, PA_Wizard. What each piece stands
for in the tree (Ass Docs/Step6.md section 2, Briefs/mygame-step7.md and its decisions):
- Distances are centre to centre (bCentreDistances), as BTDecorator_IsInRange measures. TooFar is 900 for every enemy.
- Start is the tree's first frame (SetRange): every other tactic's conditions wait it out.
- Passive is the tree's passive branch: its decorators (not in the aggressive range, within 900, and not behind the
  player or the token another's) are its conditions, and it takes over at once (the decorators abort Both). Its pass:
  two frames, the query (shown three frames), a walk to a spot behind the player (EQS_FindAttackSpot as Move To Spot's
  fields, each pick fresh: draws carry on), 1 s, then the root's wait, which no condition breaks (shielded). It asks for
  the token while control is lost (the tree falls into its attack branch).
- Engage, Attack and Approach are the aggressive branch, split by the attack range because the hold is the tactic's:
  Attack holds slot 0 down (BTTask_Attack's key) four frames into the pass, Approach doesn't (BTTask_StopAttack). All
  take the token (TagTarget). Their pass: three frames, then beyond the chase range a chase that presses on (the
  parallel's Move To; it stops as the target comes within the chase range) and within it the attack subtree's Wait
  1.5 (ended as the range is left). After a chase, the attack wait's beat; then the root's wait with the key still down
  and the next pass's first frames, which only Passive may cut. The chase goes on as they take over from each other
  (Keeps combo on takeover), as the tree's runs beside its attack task.
- A pause restarts every tactic: the tree aborts its branch when control is lost and runs it again after.
- What the tree had not (MyGame#25): attacks need a clear line to the target. In range but with a wall or a box
  between, the enemy approaches, on the chase's path round it. The boss doesn't look: it chases as it punches anyway, and
  letting go of its attack because of the pillar it was thrown onto would keep it up there until its swing is over (#50).
- Root waits are 0.5 s and two frames: the next pass's SetRange and its branch's first frame.
"""
import unreal

FOLDER = "/Game/Blueprints/AI/Patterns"
TOO_FAR = 900.0
# EQS_FindAttackSpot (Ass Docs/Step6.md 4.4)
SPOT = dict(SpotBehind=300.0, SpotHalfExtent=500.0, SpotSpacing=100.0, SpotDistanceWeight=1.5, SpotSightScore=1.0,
            SpotScoreRatio=0.75)
CLEAR, BLOCKED = dict(LineOfSight="Clear"), dict(LineOfSight="Blocked")
LONG = 1.0e4  # a move's time limit: the tree's moves have none
FRAME = 1.0 / 60.0
PASSIVE = 1  # the Passive tactic's index (melee asserts it)
START = FRAME  # the tree's first frame (SetRange): the branches' first tasks (TagTarget asks for the token) come after
LEAD = 3.0 * FRAME  # the attack branch's tasks before its move (TagTarget, ResetFocus, NoWalk)
LEAD_PASSIVE = 2.0 * FRAME  # the passive branch's tasks before its query (ClearTagTarget, StopAttack)
ROOT = 0.5 + 2.0 * FRAME  # the root's Wait 0.5, then the next pass's SetRange and the frame its branch starts in
HOLD_AFTER = 4.0 * FRAME  # the attack task after the attack branch's first tasks and its move

# The tree tasks the AI suite's matrix compares (Q6), by what a command does
QUERY = "Run EQS Query[17]"
SPOT_MOVE = "Move To[21]"
CHASE = "Move To[34]"

# Controller ranges (the controllers' defaults: attack, chase, aggressive), by pattern
KINDS = {
    "PA_Melee": (140.0, 40.0, 200.0),  # BP_AIController (enemy1, enemy2, enemy3)
    "PA_Kicker": (230.0, 220.0, 300.0),  # BP_AIContKicker
    "PA_Wizard": (550.0, 500.0, 550.0),  # BP_AIContWizard
}
# BP_AIContBoss: attack, chase, aggressive, and its attack range while buffed (status.buffedrange). The controller's
# buffed range was 900; enraged (the 14 s after each mark), the boss punches non-stop wherever the player is while it
# slowly chases (the user's design, 2026-11-24): no limit
BOSS_RANGES = (220.0, 10.0, 2000.0, 100000.0)
BUFFED = "status.buffedrange"
# its moves at each mark, in the order its EventResponses tried them, and the slots give_boss_slots puts them on
BOSS_MOVES = ("AT_Boss1_BossSummon1", "AT_Boss1_BossSelfDebuff", "AT_Boss1_BossSmash1")
BOSS_MOVE_SLOTS = (30, 31, 32)


def _text(value):
    """A value as the editor's text (what copy and paste use): structs as (Field=...), arrays as (a,b)."""
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, float):
        return f"{value:.6f}"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, _Name):
        return f'"{value}"'
    if isinstance(value, str):
        return value  # an enum value's name
    if isinstance(value, list):
        return "(" + ",".join(_text(v) for v in value) + ")"
    if isinstance(value, dict):
        return "(" + ",".join(f"{k}={_text(v)}" for k, v in value.items()) + ")"
    raise TypeError(value)


class _Name(str):
    """A name or label, quoted in the text."""


def _trigger(**values):
    return dict(values)


class _Builder:
    """The pattern as the plugin's struct fields, by their C++ names."""
    def __init__(self):
        self.commands, self.combos, self.tactics, self.phases, self.names = [], [], [], [], {}

    def command(self, kind, task=None, **values):
        self.commands.append(dict(CommandType=kind, **values))
        if task:
            self.names[len(self.commands) - 1] = task
        return len(self.commands) - 1

    def combo(self, label, commands, **values):
        self.combos.append(dict(Label=_Name(label), CommandIndices=commands, **values))
        return len(self.combos) - 1

    def tactic(self, label, combos, **values):
        self.tactics.append(dict(Label=_Name(label), ComboIndices=combos, **values))
        return len(self.tactics) - 1

    def phase(self, label, tactics, **values):
        self.phases.append(dict(Label=_Name(label), TacticIndices=tactics, **values))
        return len(self.phases) - 1

    # the tree's enemies: distances centre to centre, timed follow-ups round and round, each pick fresh
    settings = dict(Seed=0, bCentreDistances=True, bCapZeroTimeFollowUpsOnly=True, bDrawsCarryOn=True)

    def definition(self):
        """FAssAIDefinition as text."""
        return _text(dict(Phases=self.phases, Tactics=self.tactics, ComboSequences=self.combos, Commands=self.commands,
                          **self.settings))


def melee(attack, chase, aggressive, buffed=None, b=None):
    """BT_AIBase with one controller's ranges (attack, chase, aggressive: the base enemies', the kicker's, the wizard's,
    the boss's). buffed: the attack range while the pawn has status.buffedrange (the boss's self effect; its controller
    sets AttackRange so), attack being the range without it."""
    b = b or _Builder()
    # the attack range: one condition, or one with the buff and one without
    ranges = [(attack, None)] if buffed is None else [(attack, False), (buffed, True)]
    sees, hidden = (CLEAR, lambda **values: [_trigger(**BLOCKED, **values)]) if buffed is None else ({}, lambda **values: [])

    def in_attack(**more):
        return [_trigger(MaxRange=r, **_buff(on), **sees, **more) for r, on in ranges]

    def out_of_attack(**more):
        return [_trigger(MinRange=r, **_buff(on), **more) for r, on in ranges]
    walk = b.command("MoveToSpot", SPOT_MOVE, Duration=LONG, Speed=0.5, bFocusTarget=True, **SPOT)
    # the query, then the Walk and FocusPlayer tasks: three frames before the move
    query = b.command("Wait", QUERY, Duration=3.0 * FRAME, bFocusTarget=True)
    wait_spot = b.command("Wait", Duration=1.0, bFocusTarget=True)
    root_passive = b.command("Wait", Duration=ROOT, bFocusTarget=True)
    root_attack = b.command("Wait", Duration=ROOT, bFocusTarget=False)
    # after an attack pass the key stays down through the root's wait (no condition breaks it) and the next pass's first
    # tasks (only the passive branch's decorators abort them), until the move starts and Approach lets go beside it
    root_held = b.command("Wait", Duration=ROOT, bFocusTarget=False, Shield="FromAll")
    lead_held = b.command("Wait", Duration=LEAD, bFocusTarget=False, Shield="WithExceptions")
    # BT_AttackOrStop's Wait 1.5 after its Attack task: the parallel waits out the running one (a beat from when the
    # attack range was entered, Attack's entry) once its move has ended; it ends as the target leaves the range (its
    # decorators abort it), and the root's wait follows with the key still down
    attack_beat = b.command("Wait", Duration=1.5, bWaitToBeat=True, bEndsWhenConditionsFail=True, bFocusTarget=False)
    # within the chase range the tree doesn't move: its pass runs BT_AttackOrStop once (the key down, then its Wait 1.5);
    # leaving the range aborts it (the in-chase branch's decorator), and the next pass chases with no root wait
    reach_wait = b.command("Wait", Duration=1.5, bEndsWhenConditionsFail=True, bFocusTarget=False)
    lead_passive = b.command("Wait", Duration=LEAD_PASSIVE, bFocusTarget=True)
    # the chase stops as the target comes within the chase range (the parallel's decorator aborts it), and the in-chase
    # branch runs in the same pass
    press = b.command("Chase", CHASE, Duration=LONG, Speed=1.0, bEndsWhenConditionsFail=True, bFocusTarget=False)
    lead = b.command("Wait", Duration=LEAD, bFocusTarget=False)
    start = b.command("Wait", Duration=START, bFocusTarget=False)

    in_reach, out_of_reach = [_trigger(MaxRange=chase, **sees)], [_trigger(MinRange=chase)] + hidden(MaxRange=chase)
    # Each pass of a branch: the tree's tasks before its move, a frame each, then the move
    closed = dict(bReactionsMayCut=False)
    root = b.combo("Root wait", [root_passive], bShielded=True, **closed)
    root_after_chase = b.combo("Root wait after a chase", [root_attack], bShielded=True, **closed)
    # the attack wait is in the aggressive branch, which only the passive branch's decorators abort (the tactic Passive,
    # index 1); the root's wait after it, outside the selector, nothing aborts
    beat_after_chase = b.combo("Attack beat after a chase", [attack_beat], bShielded=True, ShieldExceptions=[PASSIVE],
                               Conditions=in_attack(), **closed)
    spot = b.combo("To a spot", [lead_passive, query, walk, wait_spot], FollowUps=[root], **closed)
    # the chase ends when the path following says it reached the player (the tree's Move To succeeding), then the root's
    # wait, or the attack wait's beat first in the attack range
    chase_on = b.combo("Chase", [lead, press], Conditions=out_of_reach, **closed)
    reach = b.combo("Reach", [lead_held, reach_wait], Conditions=in_reach, ShieldExceptions=[PASSIVE], **closed)
    # a chase that came within the chase range: the in-chase branch in the same pass, its first task the attack
    enter_reach = b.combo("Within reach", [reach_wait], Conditions=in_reach, ShieldExceptions=[PASSIVE], **closed)
    root_held_combo = b.combo("Root wait, key still down", [root_held], bShielded=True, **closed)
    pass_after_root = b.combo("Next pass, key still down", [lead_held, press], Conditions=out_of_reach,
                              ShieldExceptions=[PASSIVE], **closed)
    after_chase = [enter_reach, beat_after_chase, root_after_chase]
    for each in (chase_on, pass_after_root):
        b.combos[each]["FollowUps"] = after_chase
    b.combos[root_held_combo]["FollowUps"] = [reach, pass_after_root]
    b.combos[beat_after_chase]["FollowUps"] = [root_held_combo]
    # out of reach (its wait cut short), the next pass chases at once; within it, the root's wait
    for each in (reach, enter_reach):
        b.combos[each]["FollowUps"] = [pass_after_root, root_held_combo]
    entry = b.combo("Start", [start], **closed)

    # Every condition waits out the tree's first frame (SetRange): until then the pawn is in Start
    after = dict(MinSecondsInPhase=START)
    front = _trigger(MinRange=aggressive, MaxRange=TOO_FAR, MinAngleRelativeToTargetFacing=0.0,
                     MaxAngleRelativeToTargetFacing=60.0, bEitherSide=True, **after)
    taken = _trigger(MinRange=aggressive, MaxRange=TOO_FAR, Token="HeldByAnother", **after)
    starting = b.tactic("Start", [entry])
    passive = b.tactic("Passive", [spot], Conditions=[front, taken], bTakesOverAtOnce=True, bPauseRestarts=True,
                       bAsksTokenWhenPaused=True)
    # the aggressive branch's combos, shared so that its tactics keep them as they take over from each other
    aggressive_combos = [chase_on, reach, enter_reach, pass_after_root]
    # Inside the attack range, coming from Start or Passive: the attack branch's pass chases first, and its attack
    # task (the hold) comes a frame after its move, as Attack takes over (BT_AttackOrStop runs beside the move)
    engage = b.tactic("Engage", aggressive_combos, Conditions=in_attack(**after), FromTactics=[0, 1],
                      bTakesToken=True, bTakesOverAtOnce=True, bKeepsComboOnTakeOver=True, bPauseRestarts=True)
    attack_t = b.tactic("Attack", aggressive_combos,
                        Conditions=in_attack(MinSecondsInTactic=HOLD_AFTER, **after),
                        bHoldSlot=True, HoldSlot=0, bTakesToken=True, bTakesOverAtOnce=True, bKeepsComboOnTakeOver=True,
                        bPauseRestarts=True)
    # the aggressive branch outside the attack range: inside the aggressive range, beyond 900, or behind the player
    # with the token free or its own; and inside the attack range with a wall between
    # The boss enraged (buffed) is never in these two: within its attack range everywhere, it attacks as it chases
    calm = _buff(False) if buffed is not None else {}
    behind = _trigger(MinRange=aggressive, MaxRange=TOO_FAR, MinAngleRelativeToTargetFacing=60.0,
                      MaxAngleRelativeToTargetFacing=180.0, bEitherSide=True, Token="HeldOrFree", **calm, **after)
    approach = b.tactic("Approach", aggressive_combos,
                        Conditions=out_of_attack(MaxRange=aggressive, **after) + [_trigger(MinRange=TOO_FAR, **calm, **after), behind]
                        + hidden(MaxRange=attack, **after),
                        bTakesToken=True, bTakesOverAtOnce=True, bKeepsComboOnTakeOver=True, bPauseRestarts=True)
    # their order is the takeover's priority: Engage before Attack, so only Approach hands over to Attack at once
    b.tactics_in_order = [starting, passive, engage, attack_t, approach]
    b.phase("Fight", b.tactics_in_order)
    assert (starting, passive) == (0, 1)
    return b


def _buff(on):
    """A condition's part on the pawn's status.buffedrange: none, held, or not held."""
    if on is None:
        return {}
    tag = dict(Owner="Self", Tag=dict(TagName=_Name(BUFFED)), MinCount=1 if on else 0, MaxCount=-1 if on else 0)
    return dict(Tags=[tag])


def boss():
    """BT_AIBase with BP_AIContBoss's ranges, and its moves at 75, 50 and 25% health (its EventResponses): each mark a
    phase whose entry starts the summon, the self effect and the smash together, in the hit that crossed it (settled on
    the trigger), each tried once, the running combo going on (Ass Docs/Step6.md fact 8)."""
    b = melee(*BOSS_RANGES[:3], buffed=BOSS_RANGES[3])
    once = dict(OnBlocked="Skip", OnInterrupted="Skip", **{"bReactionsMayCut": False})
    moves = b.combo("Mark", [b.command("UseAbility", Index=slot, bFocusTarget=False) for slot in BOSS_MOVE_SLOTS], **once)
    previous = 0
    for mark in (0.75, 0.5, 0.25):
        previous = b.phase(f"Below{round(mark * 100)}", b.tactics_in_order, Conditions=[_trigger(MaxHealthPercent=mark)],
                           FromPhases=[previous], EntryCombo=moves, bInterruptAbility=False, bEntryStartsTogether=True,
                           bSettleOnTrigger=True, bEntryKeepsCombo=True)
    return b


# The second boss (mygame_tools/boss2.py: its moves and their slots). Its pattern is the first example fight of Terra
# Arcana's Docs/BossAIPlan.md, with MyGame's distances: between the capsules' edges, in a 14 m by 20 m room
BOSS2_SEED = 7
BEAST_EFFECT = "Beast"  # the beast's phase effect, by its name in PA_Boss2's Phase effects
# the music box: the floor's fact that counts its plays, and how many turn him into the beast
MUSIC_BOX, MUSIC_BOX_TURNS = "fact.musicbox", 3
# measured with `MYGAME_BOSS2_REACH=1 unreal-agent test --only boss2`: a swipe lands within 80, a heavy within 120, a
# claw within 155, a sweep within 250 (it steps 1.6 m in), a shot's five pellets within 80, four within 200, two within 400, one
# within 800; a lunge leaps 4.2 m and lands on a player up to 500 off
B2 = dict(
    string=90.0,       # a swipe or a heavy lands from here
    sweep=230.0,       # the sweep travels as it spins
    step=140.0,        # a step round the player ends within a swipe's reach from here
    close=420.0,       # the Close tactic's reach; Ranged takes over beyond `ranged`
    ranged=600.0,
    parry=450.0,       # the shot that answers an attack
    runner=(220.0, 600.0),  # the shot that answers a retreat
    circle=260.0,      # the slow circle's radius
    claw=140.0,
    escape=4,          # stuns in a row (boss2.py's MAX_STUN_GAP) that make him break out: one combo of three, and one more
    lunge=(220.0, 520.0),
    prowl=300.0,
)


class _Boss2Moves(_Builder):
    """A pattern on the second boss's moves (their slots): his own, and those of the enemies he brings to his floors, who
    answer the player as he does."""
    settings = dict(Seed=BOSS2_SEED, bCentreDistances=False, bCapZeroTimeFollowUpsOnly=False, bDrawsCarryOn=True)

    def use(self, move, focus=True):
        from mygame_tools import boss2 as body
        return self.command("UseAbility", Index=body.SLOTS[move], bFocusTarget=focus)

    def wait(self, seconds, focus=True):
        return self.command("Wait", Duration=seconds, bFocusTarget=focus)

    def chase(self, seconds):
        return self.command("Chase", Duration=seconds, Speed=1.0, bEndsWhenConditionsFail=True, bFocusTarget=True)

    @staticmethod
    def within(reach, **more):
        return [_trigger(MaxRange=reach, **more)]

    @staticmethod
    def beyond(reach, **more):
        return [_trigger(MinRange=reach, **more)]

    @staticmethod
    def attacked():
        """The player starts an attack within the parry's reach."""
        attacking = dict(Owner="Target", Tag=dict(TagName=_Name("Ass.State.Attacking")), MinCount=1, MaxCount=-1)
        return [_trigger(MaxRange=B2["parry"], Tags=[attacking], **CLEAR)]

    def circle(self, speed, side, conditions=()):
        """Round the player for a second at the distance he's at, and a short stand between two rounds: also what he does
        where he can't go round (a wall both ways), instead of trying again every frame."""
        conditions = dict(Conditions=conditions) if conditions else {}
        return (self.combo("Circle", [self.command("Strafe", Magnitude=0.0, Duration=1.0, Speed=speed, Side=side, bFocusTarget=True)], Cooldown=0.2,
                           **conditions),
                self.combo("Stand", [self.wait(0.3)], **conditions))

    def break_out(self, *after):
        """The way out of a stun lock: B2's escape stuns in a row, then the spin (and what follows it)."""
        locked = dict(Owner="Self", Tag=dict(TagName=_Name("Ass.Status.StunsInARow")), MinCount=B2["escape"], MaxCount=-1)
        return self.combo("Break out", [self.use("Escape"), *after], Conditions=[_trigger(Tags=[locked])], bReaction=True,
                          bStartsInHitStun=True, bReactionsMayCut=False, Cooldown=3.0)


def boss2():
    """The second boss's pattern: a hunter (Close and Ranged), his long reach below 75% health, the beast below 50%.

    - Hunter, Close (Random): a string (swipe, swipe, heavy: the heavy commits, and a shot follows if the player backs
      off), a sidestep and a swipe from either side, a slow circle, a walk in; and a shot, as a reaction, whenever the
      player starts an attack in its reach (it cuts the circle and the walk, never a move of his own).
    - Hunter, Ranged (In order): a shot and a chase, then the chase alone.
    - Long reach (health 75% and below): he finishes his move, charges up (Extend: it hits nothing), and his string
      becomes two sweeps.
    - Beast (health 50% and below, or the music box played three times on this floor, whatever his health; from
      either): his move is cut, he charges up (Transform: it hits nothing), and the beast's effect makes him faster on
      his feet and in his swings. No gun: claws, a pounce (also as a reaction when the player runs), a heavy with a long
      recovery that nothing cuts short (the opening), a prowl round the player, a rush over the last steps.
    - In all three, stunned again and again (B2's escape: about 3 s of it), he breaks out in the middle of a stun: a spin that no
      stun stops and that sends the player flying. Whatever the stun broke is dropped. A player who hits him with one
      combo and gets out never sees it; one who sees it coming and gets away may hit his recovery.
    One hit from above 75% to below 50% goes straight to the beast: its phase comes first in the list."""
    b = _Boss2Moves()
    use, wait, chase, beyond = b.use, b.wait, b.chase, b.beyond
    within = lambda reach: b.within(reach, **CLEAR)  # with a pillar between, he goes round the player

    # the hunter
    runner = b.combo("Shoot the runner", [use("Shot")],
                     Conditions=[_trigger(MinRange=B2["runner"][0], MaxRange=B2["runner"][1], TargetMotion="Retreating", **CLEAR)])
    string = b.combo("String", [use("Swipe"), use("Swipe"), use("Heavy", focus=False)], Conditions=within(B2["string"]), Weight=3.0,
                     FollowUps=[runner])
    steps = [b.combo(f"Step {side} and cut", [use(f"Step{side.capitalize()}"), use("Swipe")], Conditions=within(B2["step"]), Weight=2.0)
             for side in ("left", "right")]
    circle = b.combo("Circle", [b.command("Strafe", Magnitude=B2["circle"], Duration=1.5, Speed=0.5, Side="Alternate", bFocusTarget=True),
                                wait(0.3)], Weight=1.5)
    walk_in = b.combo("Walk in", [b.command("MoveToRange", Magnitude=B2["string"] - 40.0, Duration=1.5, Speed=1.0, bFocusTarget=True)],
                      Conditions=beyond(B2["string"]), Weight=3.0)
    parry = b.combo("Shoot the attacker", [use("Shot")], Conditions=b.attacked(), bReaction=True, Cooldown=6.0)
    shoot_and_close = b.combo("Shoot and close", [use("Shot"), chase(2.0)], Conditions=beyond(B2["string"], **CLEAR), Cooldown=8.0)
    pressure = b.combo("Pressure", [chase(3.0)], Conditions=beyond(B2["string"]))
    ranged = b.tactic("Ranged", [shoot_and_close, pressure], Conditions=beyond(B2["ranged"]), Selection="InOrder")
    close = b.tactic("Close", [string] + steps + [circle, walk_in, parry], Conditions=b.within(B2["close"]), FromTactics=[ranged],
                     Selection="Random")
    # his long reach: the same stance, its string two sweeps
    long_string = b.combo("Long string", [use("Sweep"), use("Sweep")], Conditions=within(B2["sweep"]), Weight=3.0, FollowUps=[runner])
    close_long = b.tactic("Close (long)", [long_string] + steps + [circle, walk_in, parry], Conditions=b.within(B2["close"]),
                          FromTactics=[ranged], Selection="Random")
    # the beast
    claws = b.combo("Claws", [use("Claw"), use("Claw"), use("Claw"), wait(0.3)], Conditions=within(B2["claw"]), Weight=3.0,
                    OnInterrupted="Skip")
    pounce = b.combo("Pounce", [use("Lunge")], Conditions=[_trigger(MinRange=B2["lunge"][0], MaxRange=B2["lunge"][1], **CLEAR)], Weight=2.0)
    hunt = b.combo("Hunt the runner", [use("Lunge")],
                   Conditions=[_trigger(MinRange=B2["lunge"][0], MaxRange=B2["lunge"][1], TargetMotion="Retreating", **CLEAR)], bReaction=True,
                   Cooldown=5.0)
    opening = b.combo("Heavy and recover", [use("Heavy", focus=False), wait(1.2, focus=False)], Conditions=within(B2["string"]),
                      Weight=1.0, bReactionsMayCut=False, OnInterrupted="Abandon")  # stunned out of it, he chooses again
    prowl = b.combo("Prowl", [b.command("Strafe", Magnitude=B2["prowl"], Duration=1.5, Speed=1.0, Side="Random", bFocusTarget=True)],
                    Weight=1.0)
    # the last stretch on foot; from farther off it pounces (or prowls)
    rush = b.combo("Rush", [chase(1.5)], Conditions=[_trigger(MinRange=B2["claw"], MaxRange=B2["lunge"][0])], Weight=2.0)
    frenzy = b.tactic("Frenzy", [claws, pounce, hunt, opening, prowl, rush], Selection="Random")

    # each change of phase: a charge-up that hits nothing, which no reaction of his cuts
    extend = b.combo("Extend", [use("PowerUp")], bReactionsMayCut=False)
    transform = b.combo("Transform", [use("PowerUp")], bReactionsMayCut=False)
    # the way out of a stun lock, first in every tactic; made after the other combos, whose random picks are drawn by their index
    escape = b.break_out()
    for tactic in b.tactics:
        tactic["ComboIndices"].insert(0, escape)
    # the music box: this floor's fact (URunSubsystem), a second way into the beast
    music_box = dict(Owner="World", Tag=dict(TagName=_Name(MUSIC_BOX)), MinCount=MUSIC_BOX_TURNS, MaxCount=-1)
    hunter = b.phase("Hunter", [close, ranged])
    beast = b.phase("Beast", [frenzy], Conditions=[_trigger(MaxHealthPercent=0.5), _trigger(Tags=[music_box])],
                    FromPhases=[hunter, hunter + 2], EntryCombo=transform, bInterruptAbility=True, Effects=[_Name(BEAST_EFFECT)])
    long_reach = b.phase("Long reach", [close_long, ranged], Conditions=[_trigger(MaxHealthPercent=0.75)], FromPhases=[hunter],
                         EntryCombo=extend, bInterruptAbility=False)
    assert (hunter, beast, long_reach) == (0, 1, 2)
    return b


# The three enemies he brings to his floors (boss2_enemies.py), one lesson each: one tactic, its first combo whose conditions hold.
# After its move each stands open for a while, longer than he ever does

def gunner():
    """His shot: an attack within the parry's reach and a straight retreat are answered with it, as he answers them, and a
    player who only waits is shot at too. After a shot of his own choosing he stands still; then he walks round, slowly."""
    b = _Boss2Moves()
    sees = CLEAR
    parry = b.combo("Shoot the attacker", [b.use("Shot")], Conditions=b.attacked(), bReaction=True, Cooldown=4.0)
    runner = b.combo("Shoot the runner", [b.use("Shot")], bReaction=True, Cooldown=4.0,
                     Conditions=[_trigger(MinRange=B2["runner"][0], MaxRange=B2["runner"][1], TargetMotion="Retreating", **sees)])
    shoot = b.combo("Shoot", [b.use("Shot"), b.wait(1.5)], Conditions=b.within(B2["ranged"], **sees), Cooldown=2.0)
    circle, stand = b.circle(0.5, "Alternate", b.within(B2["ranged"], **sees))
    find = b.combo("Find the player", [b.chase(0.5)])
    b.phase("Gunner", [b.tactic("Gunner", [parry, runner, shoot, circle, stand, find], Selection="InOrder")])
    return b


def leaper():
    """The beast's leap, in the beast's form: he prowls at leaping distance and leaps, again and again, and stands open
    where he lands. From a player who stays on him he runs clear first; one who runs is leapt at."""
    b = _Boss2Moves()
    near, far = B2["lunge"]
    hunt = b.combo("Hunt the runner", [b.use("Lunge"), b.wait(1.5)], bReaction=True, Cooldown=4.0,
                   Conditions=[_trigger(MinRange=near, MaxRange=far, TargetMotion="Retreating", **CLEAR)])
    pounce = b.combo("Pounce", [b.use("Lunge"), b.wait(1.5)], Conditions=[_trigger(MinRange=near, MaxRange=far, **CLEAR)], Cooldown=1.5)
    rush = b.combo("Close in", [b.chase(1.0)], Conditions=b.beyond(far) + b.within(far, **BLOCKED))
    # a spot about a leap away, in sight, somewhere on the floor round the player: a circle that wide often runs into a wall
    clear = b.combo("Get clear", [b.command("MoveToSpot", Duration=2.0, Speed=1.0, bFocusTarget=False, SpotBehind=0.0, SpotHalfExtent=400.0,
                                            SpotSpacing=100.0, SpotDistanceWeight=1.0, SpotSightScore=1.0, SpotScoreRatio=0.8)],
                    Conditions=b.within(near))
    prowl, stand = b.circle(1.0, "Random")
    b.phase("Beast", [b.tactic("Leaper", [hunt, pounce, rush, clear, prowl, stand], Selection="InOrder")], Effects=[_Name(BEAST_EFFECT)])
    return b


def breaker():
    """His way out of a stun lock, on a slow swordsman who begs to be stun locked: he walks in, swipes twice and stands
    open. One combo and away is safe; the fourth stun in a row brings the spin."""
    b = _Boss2Moves()
    escape = b.break_out(b.wait(1.0, focus=False))
    string = b.combo("Swipes", [b.use("Swipe"), b.use("Swipe"), b.wait(1.2)], Conditions=b.within(B2["string"], **CLEAR))
    walk_in = b.combo("Walk in", [b.chase(1.5)], Conditions=b.beyond(B2["string"]) + b.within(B2["string"], **BLOCKED))
    b.phase("Breaker", [b.tactic("Breaker", [escape, string, walk_in], Selection="InOrder")])
    return b


# Each AI controller Blueprint and the pattern it runs (Ass Step 7 item 4: the switch on for every enemy)
CONTROLLERS = {
    "/Game/Blueprints/AI/BP_AIController": "PA_Melee",
    "/Game/Blueprints/Chars/EKicker/BP_AIContKicker": "PA_Kicker",
    "/Game/Blueprints/Chars/EWizard/BP_AIContWizard": "PA_Wizard",
    "/Game/Blueprints/Chars/Boss1/BP_AIContBoss": "PA_Boss",
}


def switch_on(on=True):
    """Puts every enemy on its pattern (Use pattern and Pattern on each controller Blueprint's defaults; the tree no
    longer starts), or back on the tree. Saves the Blueprints."""
    out = {}
    for path, name in CONTROLLERS.items():
        asset_name = path.rsplit("/", 1)[1]
        cdo = unreal.get_default_object(unreal.load_class(None, f"{path}.{asset_name}_C"))
        cdo.set_editor_property("bUsePattern", on)
        cdo.set_editor_property("pattern", unreal.load_asset(f"{FOLDER}/{name}") if on else None)
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        out[path] = cdo.uses_pattern()
    return out


def give_boss_slots():
    """BP_Boss1's three moves on slots of their own (BOSS_MOVE_SLOTS, past the input keys), so a pattern can start them:
    its controller tried them by template, and they had none (-1). Saves BP_Boss1."""
    cls = unreal.load_class(None, "/Game/Blueprints/Chars/Boss1/BP_Boss1.BP_Boss1_C")
    cdo = unreal.get_default_object(cls)
    # the array's structs come as copies: changed ones go into a new list, which replaces it
    changed = []
    for grant in cdo.get_editor_property("abilities"):
        name = str(grant.get_editor_property("template"))  # a soft reference: its path
        for move, slot in zip(BOSS_MOVES, BOSS_MOVE_SLOTS):
            if move in name:
                grant.set_editor_property("slot_key", slot)
        changed.append(grant)
    cdo.set_editor_property("abilities", changed)
    unreal.EditorAssetLibrary.save_asset("/Game/Blueprints/Chars/Boss1/BP_Boss1", only_if_is_dirty=False)
    return [(str(g.get_editor_property("template")), g.get_editor_property("slot_key")) for g in cdo.get_editor_property("abilities")]


def write(name, b):
    """Writes one pattern asset from its builder; returns its path."""
    path = f"{FOLDER}/{name}"
    asset = (unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path)
             else unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, FOLDER, unreal.MyPatternAsset, None))
    # the plugin's fields are edit-defaults-only, which Python can't set on a struct: imported as the editor's text
    if not unreal.MyGameEditorLibrary.set_property_text_for_test(asset, "Definition", b.definition()):
        raise RuntimeError(f"{name}: the definition didn't import")
    asset.set_editor_property("tree_task_names", b.names)
    unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False)
    return path


def build():
    """Writes the tree's pattern assets (the second boss's is boss2.build_pattern's, his floors' enemies'
    boss2_enemies.build_pattern's); returns their paths."""
    return [write(name, make()) for name, make in [(n, (lambda r=r: melee(*r))) for n, r in KINDS.items()] + [("PA_Boss", boss)]]
