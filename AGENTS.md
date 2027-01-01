# MyGame

A roguelike beat 'em up, The Binding of Isaac + Streets of Rage in 3D, migrated from UE 4.25 to 5.8 on branch
`ue58`. Plan, status and decisions are in `MIGRATION.md`.

## Glossary (use these words in code, assets and docs)

| Term | Meaning |
|---|---|
| **Tile** | One cell of a floor's grid (1400 × 2000), holding one streamed tile template |
| **Tile template** | A hand-made map plus its data asset (`UTileTemplate`) that the generator picks from |
| **Room** | What the player experiences: tiles joined with no wall between them, bounded by walls. You enter a room through a door or an opening in a wall. Rooms can span several tiles (and be L-shaped) |
| **Wall / Door** | A room's boundary / a passage through it, which can lock |
| **Closed room** | A one-tile room walled on all sides, whose doors lock until it's cleared (the miniboss reward) |
| **Floor** | One generated layout, start to boss; the flag goes to the next floor |
| **Run** | New game until death |
| **Level** | Only Unreal's maps (`LevelPersistent`, streaming levels), never a floor or a difficulty |

The camera and the darkness work per room, never per tile: no spoiling across walls, but no hiding inside a room either.

## Rules

- C++ never hard-codes asset paths: declare a property and set it on a Blueprint or asset. The cooker can't see paths in code.
- No asset deletions without the user's OK.
- Test with `unreal-agent test`. Package plus `unreal-agent test --on packaged` only for changes that can differ in a cooked build (asset references, config, plugins, startup and menu flow, input mode), or when the user wants an exe.
- The user judges feel (camera, audio) by eye and ear: send videos or clips, not just numbers.

## MyGame's tests and dev tools

How to build, run and test is in the shared section at the end of this file and in `unreal-agent guide`. What only
MyGame knows, and what `guide` doesn't list a command for yet:

- **Editor:** `unreal-agent build`, `start [--render]`, `pie`, `status`, `stop`, from this folder, with no port or
  path. MyGame's port is 18765 (`unreal-agent.toml`, and `Config/UserEditorPerProjectUserSettings.ini` for an editor
  opened by hand). `unreal-agent` is the way to reach the editor; the app's `unreal-mcp` connection is only a
  fallback, and it drops on every editor restart.
- **Tests:** `unreal-agent test` runs every suite in `unreal-agent.toml` (`--only <names>`, `--fast` for layout
  alone), about 2 minutes; results, logs and `summary.json` in `Tests/out/<time>/`. The PIE suites run in a test
  editor of their own on a fixed 1/60 step, so runs repeat exactly, and the baselines describe that step (the dash's two
  airborne frames show there, not on coarser frames). `unreal-agent test --accept <suite>` copies a suite's results
  over its baselines: only for a change meant to alter that behaviour, in a commit of its own. Each PIE suite file has
  `suite(ctx)` (the shared pie-suite contract):

  | Suite | File | Checks | Baseline |
  |---|---|---|---|
  | level | `level_regression.py` | seeds 6032, 101 and 2024 build their recorded level; the doored-room flow | `level_seed_<seed>.json` |
  | abilities | `ability_regression.py` | every player move against a frozen dummy, the boss phases, enemy sight, an enemy attack; how far apart two taps may be and still dash, on keys (0.3 s) and on a stick (0.45 s); a run punch that hits an enemy beside its way never moves the player far in one frame | `abilities_phase3.json` |
  | loop | `loop_regression.py` | clear a floor, carry over, die, new run, the menu, Game Only input everywhere; Step 0c item 8: a boss's summon holds a doored room's doors until it dies, a closed room's reward isn't given again while it lies there, every HUD icon the same after the floor change, the carried book's move starts there; the boss's chase, its move stopped from outside, moves again within a second (Ass 0.19); the enraged boss punches non-stop as it chases, from beyond 900 cm too; the boss walks out of his room's far corner, where the navmesh stops 88 cm short of the wall, and off a pillar's top, and chases on, in the middle of his punches with the player right below too, and so does the second boss; floor 1 ends in the first boss's room and floor 2 in the second's, with that boss in it | none (asserts) |
  | boss2 | `boss2.py` | the second boss in play, its AI on, judged by what its pattern announced (the `pattern_state` hook) and the strict record: the plugin's checks of its pattern; the hunter's strings; the shot that answers the player's attack; the shot and chase at range; one charge-up and sweeps at 70% health; straight to the beast from above 75% to 40% (never the long reach), with the beast's effect and no gun; the charge-ups hit nothing; the music box's third play turns him beast at full health; a punch stops his charge-up and he is the beast all the same; a pounce from 5 m, which a stun before its take-off makes him start over and none stops in the air; four stuns in a row make him break out in the middle of the fourth, in each phase, and three, a pause and three more never do; a punch landing in a string (the hunter starts the swipe again, the beast loses one claw); a retreat punished (a shot follows the string, the beast's prowl is cut for a lunge); no move of his fails; on the run's second floor, left to himself in his own room, he notices the player and fights; every step of his goes 1.5 m at 50 degrees to the side its name says. `MYGAME_BOSS2_REACH=1` measures each move's reach instead | none (asserts) |
  | boss2-enemies | `boss2_enemies.py` | the three enemies the second boss brings to his floors, on the boss2 suite's scenarios: the plugin's checks of their patterns; the gunner shoots, stands open, answers an attack and a retreat with a shot; the leaper leaps again and again with the beast's effect, stands open where he lands, runs clear of a player beside him, and no stun stops his leap; the breaker swipes, breaks out on the fourth stun in a row and never after one combo; no move fails; on floor 2 of two seeds a third of every fight room's enemies (rounded up) are of the three, all three are there, the boss's room has none, and a seed repeats; each uses its move in a room with regular enemies, and nobody hurts another enemy (the leaper may find no way to circle, hemmed in between a box and a pillar, if he leaps or walks off within 2 s); the leaper never leaps into a pit; a closed room's doors wait for the last of them; floor 1 has none | none (asserts) |
  | boss-key | `boss_key.py` | the boss's door, locked until the player has the key: on three seeds it is the one locked door and the key is in the treasure room; it keeps him out and tells him where the key is; clearing a closed room doesn't open it; walking over the key does, and he gets in; the next floor's is locked again; a floor with no key isn't locked | none (asserts) |
  | knockdown | `knockdown.py` | certain moves (the kick, the slam, the uppercut, Voadora, the kicker's kick and the bosses' heavy ones) knock down at once, and too many stuns in a row do it too: the player on the fourth, a regular enemy on the fifth, a rest of 2 s starting the count over; nobody is made stun immune by it; a hit that kills knocks nobody down, and neither a boss nor a move no stun stops goes down; the player can't be hit in the air once knocked down; on the floor and getting up a punch misses, the slam and the punch from a jump land and do only damage; that punch lands with the player all but on the floor, whenever it is pressed, and up to 75 cm beside the body; the ways up: nothing pressed (after a second), an attack button (an uppercut that knocks down everyone around), dash or jump (a roll along the held direction, or backwards, his back to the way he goes), and a button held since before chooses none; the arms and legs, and nothing else, are the physics' from the fall until it gets up, and no foot goes into the floor, and one that dies meanwhile goes limp all over; attacked without a pause, the player is back in control again and again | none (asserts) |
  | combat | `combat.py` | rules that aren't one move's: a jump pressed in an attack that hasn't hit doesn't cut it (tapped it is dropped, held it goes as the attack hits, or ends; the touch controls' button too); an enemy killed in the middle of his punch no longer hits; a body killed in the air flies no farther or higher than one that lives, and death throws one the same at 30 and 60 frames a second; the fire fists' trail and sound go with their effect; an effect's bar is up as long as the effect, on the screen or off it; every enemy of floor 26 walks | none (asserts) |
  | camera | `camera_regression.py` | every scenario's camera numbers, played inside the engine; the camera stays still with the player in place; it is on a new room within 0.4 s of the player crossing the wall, and pacing in the doorway doesn't flip it; each room's wall cutaway | `camera_room.json` |
  | framerate | `framerate.py` | multi-hit moves land the same hits at 1× and 3× (a 3× frame step); every abilities scenario's whole outcome is the same at 1/60, 1/30 and on a seeded uneven step, whose pattern restarts as each scenario starts (run_timeline's `step_seed`), and a second pass on it repeats exactly | none (compares) |
  | menu | `menu.py` | from the main menu map, with real keys then a gamepad: the options (each volume a step and back, closed with the back key), start a run, Game Only input and a held W (the stick) moves, pause and resume, the pause menu's options, back to the menu; runs last, in a rendering editor | none (asserts) |
  | touch | `touch.py` | a phone's fingers, sent through Slate: the first touch shows the buttons and hides the keys' action bar, and touching the screen is no jump; the stick walks, turns and stops; a tap does one move, well beside its button too (between two, the nearer edge's), and holding punch goes on; two thumbs at once; jump and dash are one button: a dash with no enemy about, a jump at the one ahead, never a flick of the stick; a super has a button of its own; the pause button, the options' volumes under a thumb, Resume; a gamepad takes over and a touch takes it back. Needs a rendering editor | none (asserts) |
  | auto-target | `auto_target.py` | whom the player's moves go at: the nearest enemy of his room, or the one near the point ahead of the direction held, with a ring under it; a punch turns to it, and with the auto target off doesn't; it stays through a move, and the next one is it when it dies; with it on the floor a plain punch goes at one standing; the touch controls' button for jump and dash: what it does with and without a target and by the stick, a leap that lands just before the target, the punch down from it on one lying there, a target close to a platform's edge, where it lands on the target's floor, up onto a platform, from right against its side too, over a pit, and up to the edge of one too wide | none (asserts) |
  | walls | `walls.py` | the player's fireball, the wizard's and the gunner's shots end at a wall (from 3 m, 1 m and hard against it, nobody on its other side is hit) at a box 2 m high and at a shut door (the boss's; open, they go through); they still hit someone in the open, with his back to a wall, and on a platform 1 m high; no punch, kick or swipe reaches through the wall or the shut door, the player's own neither; every kind of enemy, his AI on, starts no move with the wall, the corner of a 2 m box or a shut door between, and comes round the first two and hits | none (asserts) |
  | menu-to-run (command; also cooked) | `Source/MyGame/Dev/MenuToRunTest.cpp` | the dev command `MyGame.MenuToRunTest quit`: from the main menu, a real Enter starts a run, which is in Game Only input and a held W moves the player | none (asserts) |
  | dumps | `dumps.py` | Step 0c's content dumps, read in the editor (`dump_content`, `Content/Python/mygame_tools/dump.py`): every ability template's definition, every effect's flattened defaults, the character and controller Blueprints, montage timing and notifies, every Blueprint graph as script, referencers, the Blueprint callers of what Step 1 moves, the tag table; about 10 s | `dumps/*.json` |
  | strict | `strict.py` | Step 0c's strict recorder (`UCombatRecorder`, `Source/MyGameEditor/Public/CombatRecorder.h`, which gives the record's format): 43 scenarios on fresh spawned enemies, seeded, each recorded frame by frame and event by event inside the engine (transforms, montage sections, abilities, effects in order, tags, attributes, cues, notifies, spawns, and the observation points of the plugin's test probe (`AssTestProbe.h` in AssCore, editor builds only): hit shapes per sample, hits, effects tried, backslides, shakes, sounds); checks coverage of every granted ability and used montage; about 1 minute | `strict.json`, recorded on the UE5 mannequin after the move (exact); before it, the UE4 reference outside git (`Saved/AssReference/strict.json`) under 1.1's tolerance |
  | cancel | `cancel.py` | Step 0c's cancel matrix: every ability of the player, the enemies and the boss, with a target and without; each frame the recorder asks which granted abilities could start (`CanActivateAbility`, starting nothing), folded by state (running or after, hit confirmed, hit window open or ended, airborne); 40 runs, about 1 minute | `cancel.json`, recorded on the UE5 mannequin after the move; before it, the UE4 reference outside git (`Saved/AssReference/cancel.json`) |
  | ai (manual, `--only ai`) | `ai_behaviour.py` | Step 0c item 4, the AI on the current tree: the boss scenarios (AI on, movement frozen, a real punch across its health marks) compared on the agreed terms (decisions and order exact, an AI-made start within a frame of its cause), and the decision matrix (5 enemy types, 54 situations each: facing, range, token, control; the first decision within a frame, two after a stun, the rest in order); about 3 minutes | the UE4 reference, outside git (`Saved/AssReference/ai.json`); its 135 stunned rows were re-recorded on the tree on 2026-12-02 (the stun had never applied: its README); after a stun the first decision may be 2 frames off, as the pattern AI acts a frame sooner than the tree did (the user's call, 2026-12-03) |
  | ai-measures (manual, `--only ai-measures`) | `ai_measures.py` | Step 0c item 4's measures over seeded runs: each enemy type alone and a mixed group of three, against a player standing, turned away, walking or circling, 20 seeds each (480 runs, about 20 minutes); the tolerance rule Step 7 is held to is in the file's header, with its A/A self-test (seeds 1-10 against 11-20) | the UE4 reference, outside git (`Saved/AssReference/ai_measures.json`, with reference videos); it is from before the knockdowns (#52), which a player who stands and is hit now goes through, and wasn't rerun since |
  | pattern-exact (manual, `--only pattern-exact`) | `pattern_exact.py` | Ass Step 7 item 6: every ai-measures cell on seed 1, each in a fresh world with its spawns seeded, recorded exactly; group.circling runs twice and must give one record; the rule (events exact; solo frames exact but a 0.01° yaw; group frames reported, not gated, for the crowd's slot order) is in the file's header; about 2 minutes | `pattern_exact.json` |
  | strict-breaks (manual, `--only strict-breaks`) | `strict_breaks.py` | each deliberate break of `Content/Python/mygame_tools/breaks.py` (in memory, never saved) changes its strict scenario, and the scenario repeats after the undo | none (compares) |
  | ai-seed (manual, `--only ai-seed`) | `ai_seed.py` | Step 0c's seeding try: a fresh enemy, both randoms seeded (`seed_random`), repeats frame for frame at 1/60 in three scenarios; another seed differs | none (compares) |
  | smoke (`--on packaged`) | `package_smoke.py` | the cooked game: the menu loads; seed 6032's run builds every room, and its second floor (`-Floor=2 -Room=boss`) ends in the second boss's room, the player starting in it, with his three enemies in its fight rooms and none on the first floor; on both floors the boss's door is locked; no missing package; a clean log; every enemy has its AI | none (asserts) |
  | menu-cooked (`--on packaged`) | `menu.py` (`packaged_suite`) | the menu suite's two trips in the cooked game, through its bridge | none (asserts) |

- **Bosses:** the floors take them in turn by their tile template's Boss number (`UTileTemplate::BossNumber`: floor 1
  the first, floor 2 the second, floor 3 the first again), so a boss added to the catalogue leaves the other floors'
  layouts as they were (the layout suite's `MyGame.Layout.BossByFloor`). The second boss
  (`Content/Blueprints/Chars/Boss2`, `TileBoss02`, `PA_Boss2`) is made by `Content/Python/mygame_tools/boss2.py`
  (`build()` in the editor; its header lists its ten moves and what each is made from: eight stand on the abilities
  of Ass's Mixamo set, on his own montages `AM_Boss2_<Move>` cut from the imported sequences at their own rates; the
  beast's run is in his own `ABP_Boss2` and `BS_Boss2`) and its pattern by
  `patterns.boss2()`: a hunter (strings, sidesteps, a shot that answers the player's attacks and retreats), his long
  reach below 75% health, a beast below 50% (no gun, faster: `GE_Boss2Beast`, a phase effect named in `PA_Boss2`'s
  Phase effects). Each change starts with a charge-up that hits nothing. In all three, about 3 s of stun lock makes him
  break out (`Escape`, a spin that starts in a stun and that no stun stops until its swing is over): the player's lesson is
  one combo, then out. It is Ass's stun-lock escape (its `Docs/StunLock.md`): the count is the tag
  `Ass.Status.StunsInARow` (4: `B2["escape"]`), and it starts over after 1.25 s free of stun (`MAX_STUN_GAP`, on
  `BP_Boss2`'s combat component). The beast's pounce is stun immune from its take-off until its hit window is over
  (`IMMUNE_FROM`, a window on its montage): the leap is only the animation's, his body stays on the floor in reach.
  He also turns beast once the music box has
  played three times on his floor: a floor's facts (`URunSubsystem::AddFact`, counted by tag, gone with the floor) are
  what a pattern's World tag conditions read. No item plays the box yet: the dev command `MusicBox` does.
- **Knockdowns** (#52): an enemy lies there for 3 s (`DOWN_TIME`), time for a jump and the punch down from it; the
  player for 1 s, or less with a move. Streets of Rage's knockdown moves with Street Fighter's stagger. The plugin's Poise is the stagger
  meter (`MaxPoise` on the character: the stuns in a row that knock it down; 0 on the bosses, which can't be), a knockdown
  move's payload takes all of it (its Poise part), and `UKnockdownComponent` on every character plays the rest: the fall,
  the floor, the way up. On the floor and getting up a character owns `Ass.Layer.Down`, which a hit reaches only if its
  payload's Layers name it. While it lies there its capsule, which is what a hit measures, is a ball 72 cm high (`LyingHalfHeight`,
  lowered as the engine's crouch does), so a hit has to come down to it: a move meant for the floor has a second hit of its
  own for it, low enough, besides the one for everyone standing (`FLOOR_HITS`: the slams, the punch down from a jump, which lands with his feet
  at most 32 cm up). The numbers, the lists of moves and the assets are in `Content/Python/mygame_tools/knockdown.py` (`build()`, in an editor with no PIE running); a
  new move that throws its target goes in its `KNOCKDOWN_MOVES`, one that should reach the floor in `FLOOR_HITS` (a new
  boss move says it in its own builder, as `boss2.py`'s launching hits do). From the fall until it gets up its arms and
  legs hang loose (`LooseBones` on the component): the physics moves them, the animation the rest. The legs are loose from
  the hip, as knees held by the animation push the feet through the floor; the hips stay the animation's, or the body
  slides away from its capsule. In the air, though, it is the body that
  touches a pickup, so the limbs can shift when one is picked up by a frame or two.
- **The boss's key** (#37): the boss's door has a padlock and stays shut, whatever the rooms do, until the player picks up
  the key in the floor's treasure room; the treasure itself is still the player's choice. The key is an ordinary pickup in
  the treasure room's map (`TileTreasure01`) whose item, `DA_BossKey`, names a fact (`UItemDataAsset::Fact`,
  `fact.bosskey`): any item can add one to its floor. `AFloorBuilder::LockBossRoom` locks the door when the floor holds a
  key and opens it on the fact; with no key on the floor it stays unlocked (a warning in the log), so a new treasure room
  needs a key of its own. The assets are made by `Content/Python/mygame_tools/boss_key.py` (`build()`, in an editor that
  renders), the models by `SourceArt/props/boss_key.py`. `GoToBoss` and `-Room=boss` pass the door by.
- **The enemies a boss brings:** a boss's tile template names enemies (`UTileTemplate::FloorEnemies`) that stand among the
  regular ones on every floor that ends in it, so the player has met its moves before it uses them. Once every tile is in,
  `AFloorBuilder::PlaceFloorEnemies` gives them the places of a share of each fight tile's enemies (`FloorEnemyShare`, a
  third, rounded up: at least one in each), placed or spawned. They are dealt from a bag, so all of them turn up before any
  comes again (`FFloorLayoutGenerator::DealFloorEnemies`, `MyGame.Layout.FloorEnemies`), from a random stream of their own:
  the floor, its spawners' picks and its loot stay as they are. The log names each (`Floor enemy: ... in place of ...`).
  The second boss brings three, made by `Content/Python/mygame_tools/boss2_enemies.py` (its `ENEMIES` table says who has
  which move, color and health) on his own templates, so a change to his move is a change to theirs: the gunner (his shot),
  the leaper (the beast's leap, in the beast's form) and the breaker (his way out of a stun lock). Their patterns are
  `patterns.gunner()`, `leaper()` and `breaker()`. They take no attack token and wait for none, so they attack beside the
  regular enemy that holds it. The boss's room has no pits, ordinary rooms do: the leaper's own moves stop at the edge of
  the floor (`AEnemyCharBase::bMovesStopAtLedges`, off for every other enemy).
- **Walls** (#7, #25): no hit reaches through one (Ass's `bWallsStopHits`, in `Config/DefaultGame.ini`; its `Docs/Walls.md`),
  the player's neither: a wall is any WorldStatic component that answers queries, seen or not, and it must hide the head, the
  middle and the feet, so a platform 1 m high stops no hit. An invisible box that isn't meant as one (a spawner's) must be of another type.
  An enemy attacks only with a clear line from his middle to the target's (`LineOfSight` in `patterns.py`: `CLEAR`, `BLOCKED`;
  2 cm too low to see over a platform 1 m high with both on the floor, so he goes round that too), and comes
  round when he has none. The first boss is the one exception: he chases as he punches, sight or not.
- **Shots and walls** (#7): `AMyProjectile`'s root is a core as thin as a line that its movement sweeps against static geometry
  only, and a shot that meets any ends there (`UAssCombatLibrary::BurstProjectile`). It is thin on purpose: shots fly 108 cm
  up, so from the floor they clear a platform 1 m high and hit who stands on it, as the ball around it (32 cm) wouldn't; and an enemy stops
  at a corner as soon as he sees the player past it, by less than a wider core would need. Someone hard against a wall, or whose
  hand has a corner before it that his middle sees past, shoots from his middle (`GetProjectileSpawn`). A thing that should
  stop shots needs a WorldStatic box that blocks WorldDynamic, as a shut door's does.
- **Loot** (#22): what loot tables have left lying (`APickup::IsLoot`: drops and treasures, not the books placed in the start room)
  counts toward an item's `MaxStacks` with what the player has, so a table doesn't give it twice; consumables have no such limit.
- **Mixamo animations:** Ass converts them, not this game (the user's call, 2026-12-05; Ass's `Docs/Mixamo.md`). For
  a new one, download the FBX on the character Y Bot (FBX Binary, 30 fps, no keyframe reduction, "Without Skin", "In
  Place" ticked where offered) into `X:/assets/mixamo/ybot`, outside git (the second boss's are in
  `D:/docs/assets/mixamo/ybot`), and send its path to the Ass repo's session: it retargets once, releases, and every
  game imports the same result (from PowerShell: `python <pinned plugin>/Tools/ass_import.py --animations <Set> --mesh
  /Game/Characters/Mannequins/Meshes/SKM_Manny_Simple`). The second boss's eight are in `/Game/Abilities/Imported/Ass_Mixamo` (`MIGRATION.md` has their Mixamo names), the knockdown's in `Ass_MixamoKnockdown` (the fall) and `Ass_MixamoRoll` (the roll: Run To Rolling, played backwards).
- **Options:** `UOptionsMenu` (`WBP_Options`), which the Options button of the main menu and of the pause menu opens over it
  (`UMainMenu`): so far the volumes of the music and of the sound effects. `UVolumeOptions` (a game instance subsystem) keeps
  them, in the player's own `GameUserSettings.ini`, and plays them as two sound classes' volumes in the mix that is always on.
  A new sound needs nothing: with no class of its own it is an effect (`DefaultSoundClassName`, `Config/DefaultEngine.ini`). A
  new piece of music needs the class `SC_Music`: add its cue to `MUSIC` in `Content/Python/mygame_tools/options.py`, whose
  `build()` made all of it (in an editor with no PIE running).
- **A jump in an attack** (#39): an attack that hasn't hit isn't cut by a jump (`AMyCharacter::IsHeldByAttack`), as it never was by
  another move; once it has hit, a jump goes at once. A jump button held until then waits for it, a tap is dropped. A dash
  still cuts any attack.
- **What an effect lends the punches** (their trail and sound: the fire fists, `GC_FireHands`) is an `APunchLookCue`, which takes
  it back as the effect ends (#9). Don't set a character's own `PunchSlash` in a cue.
- **Crowded floors** (#32): every enemy of a floor takes a place in the crowd, awake or not, and one past the last never
  moves: `MaxAgents` in `Config/DefaultEngine.ini`, 512, enough up to about floor 65.
- **Touch controls:** `UTouchControlsWidget` (`Source/MyGame/UI/TouchControlsWidget.h`) draws and reads them all: a stick
  that appears under the left thumb, and a round button on the right for each button of the HUD's action bar that shows, so
  a new move's button comes by itself, once its place is in the widget's `Buttons` (in 1080ths of the screen's height).
  A touch counts up to `Reach` past a button's edge, and the nearest edge gets it, as in the user's Aspect of Time.
  They press the same input actions as the keys (`AMyPlayerController::HoldAction`, `HoldMove`, `HoldSlot`). Jump and dash
  share a button (`PressJumpOrDash`), which shows the one it would do. The last device
  used decides what shows (`EPlayerDevice`); on a phone the menus' buttons are taller and the start room's floor explains
  the thumbs (`TouchInstructions`). Android's back button pauses, and so does leaving the app.
- **Auto target** (`UAutoTargetComponent`, on the player's controller; the rules of the user's Aspect of Time): the enemy
  nearest to a point 3 m ahead of the direction held, else the nearest in the room, looked for again every 0.3 s and never in the middle
  of a move. A ring on the floor shows it (`Content/Python/mygame_tools/auto_target.py` makes it), and every move started by a
  button turns to it (`AMyCharacter::ActivateAbilityByInput`), or to another its hits reach when they don't reach it. On
  every device. The one button for jump and dash is the touch controls' alone (`ChooseJumpOrDash`), as keys and gamepad have
  both: up onto something ahead or over a pit first; with a target a leap at it, unless the stick points elsewhere; else a
  dash. The `strict` and `cancel` suites turn the auto target off: they record the moves themselves, at enemies beside their way too.
- **Known state:** `Tests/mygame.py` holds MyGame's own test helpers. `reset(ctx)` (named in `unreal-agent.toml`)
  starts seed 6032; `start_run(seed)` starts a run through `UMyGameInstance::StartNewRun` and fails when the floor
  built isn't the seed's baseline floor.
- **Hooks:** the `MyGameTools` toolset in `Content/Python/mygame_tools/toolset.py`, called with `mygame.tool()` after
  `mygame.use(ctx)`.
  `ability_regression.TRACE[0] = True` records every frame of each scenario. `pattern_state` gives where an enemy's
  pattern is and what it announced (its phases, tactics, combos and commands, with why one was cut or failed);
  `volumes` reads or sets the options' volumes; `auto_target` gives the player's target and turns that on or off, `jump_or_dash` presses the touch controls' button for both;
  `check_pattern` runs the plugin's checks on a pattern asset; `add_fact` adds to one of the floor's facts, or clears them. A scenario that walks the player into a doored room
  places it twice: on entering, the game puts the player just inside the wall it came through and closes the doors.
  A timeline (`run_timeline`) fails its scenario when a hook it calls raises: inside the editor a hook's exception
  becomes a script error in the log and an empty answer, which the timeline reads as the failure it is.
- **Logic tests:** the `layout` suite (`unreal-agent test --only layout`): the `MyGame.Layout.*` automation tests in
  `Source/MyGameEditor/Private/Tests/FloorLayoutTests.cpp`, about 15 s.
- **Video for the user:** `unreal-agent start --render`, `unreal-agent pie`, then `python Tests/camera_video.py
  <out.mp4> [label] [--no-ui]`: a scripted camera demo on seed 6032, recorded by the tools (capture.Recording: a fixed
  1/30 step, every frame taken, real speed; the HUD shows unless --no-ui; no sound, not proof of flicker). For any other
  clip, `unreal-agent video --seconds N`.
- **Packaged build:** `unreal-agent package` (a minute incremental, about 7.5 cold; `[package]` in `unreal-agent.toml`),
  then `unreal-agent test --on packaged` (smoke, menu-to-run and menu-cooked on the cooked game). `Play.bat` runs it.
  `unreal-agent start --packaged` starts it with its bridge (port 18965): `key`, `exec`, `shot`, `status`, then `stop`.
  Development builds carry the bridge (ModelContextProtocol and AgentPlayToolset); Shipping builds don't.
- **Android build:** `unreal-agent package` is Windows only (UnrealAgentTools issue 34); until it does Android, run the
  engine's `RunUAT.bat BuildCookRun -platform=Android -cookflavor=ASTC -clientconfig=Shipping -build -cook -stage -pak
  -iostore -package -archive`, with the two safeguards that `unreal-agent package` adds (the MCP server's auto-start off in
  the cook, `UserEditorPerProjectUserSettings.ini` kept out of the stage), from Python: a shell trips on the space in the
  engine's path. One APK holds everything (`Saved/Packaged/Android_ASTC`), signed with the debug key; a store release would
  need a real key, never in git.
  - What only Android does is in `Config/Android/AndroidEngine.ini`: no fog (the phone's renderer draws it as a bright cyan
    haze over the room) and twice the sky light, which keeps the PC's mood. In a Development build, `adb shell "am broadcast
    -a android.intent.action.RUN -e cmd 'r.Fog 1'"` runs a console command, to try such settings live.
  - What the game saves (the options' volumes) is in the app's own storage (`bUseExternalFilesDir`, `Config/DefaultEngine.ini`):
    an update of the APK keeps it, an uninstall doesn't. Without the setting Android refuses the write and nothing says so, so
    a new thing to save is checked on the emulator: change it, `am force-stop`, start again.
  - No phone at hand: the Android emulator runs the APK. Start it with `-read-only -no-snapshot`, so the virtual phone stays
    as it was, and turn its network off (`svc wifi disable; svc data disable`), or its Play Store fills the disk. It says
    nothing about a real phone's speed.
- **Dev commands, launch arguments and debug keys:**

  | Command | Arguments | What it does | Shipping |
  |---|---|---|---|
  | `MyGame.MenuToRunTest` (console) | `[quit]` | From the main menu, a real Enter starts a run; checks Game Only input and that a held W moves the player. Logs `MenuToRun: PASS\|FAIL`; `quit` exits 0 or 1 | absent (`#if !UE_BUILD_SHIPPING`) |
  | `GoToRoom` (console) | `N` | Moves the player into room N of this floor (the room numbers are in the dev overlay) | compiled in; Shipping has no console |
  | `GoToBoss` (console) | none | Moves the player into this floor's boss room, whatever its number on the seed | compiled in; Shipping has no console |
  | `MusicBox` (console) | none | The music box plays once: this floor's `fact.musicbox` goes up by one (the second boss turns beast at three) | compiled in; Shipping has no console |
  | `GoToFloor` (console) | `N` | This run's floor N from its start, the player as it is now (health, mana and moves carry over, as the flag does it) | compiled in; Shipping has no console |
  | `-Seed=` (launch) | `N` | The run's seed (a new run from the menu takes it too) | works |
  | `-Floor=` (launch) | `N` (1-255) | Starts on floor N | works |
  | `-Room=` (launch) | `N` or `boss` | The first floor starts in room N, or in its boss room (once per session) | works |
  | Dev overlay | none | Seed, floor, room, tile and its template, build date, top left | absent |
  | F1 or V (key) | none | Kills every enemy in the room (`BP_MyController`) | no build check found: likely works in Shipping |
  | F5 / F6 (key) | none | Caps the frame rate at 30 / 60 (`BP_MyController`) | no build check found: likely works in Shipping |
  | F3 (key) | none | `stat fps` (`IA_ShowFPS`) | stat commands are compiled out |
  | Test functions | none | `GetTagsForTest`, `SetAttributeBaseForTest`, `InjectTestInput`, `GetInputModeForTest`, `SetUsingGamepadForTest`, `SeedRandomForTest` (the global random and the AI system's stream), `LiftAIBudgetsForTest` (EQS and sight time budgets), `GetAIRandomSeedForTest`, `ResetHitStunCountForTest`, `DescribePatternForTest` and `GetPatternLogForTest` (where an enemy's pattern is, and what it announced), `SeedEveryTickForTest` (a seeded timeline reseeds at every tick's start from the seed and the tick's number); in MyGameEditor, `StartCombatRecord`/`StopCombatRecord` (the strict recorder), `Get`/`SetPropertyTextForTest` and `SetEffectGrantedTagsForTest` (the deliberate breaks), `CheckPattern` (the plugin's checks of a pattern asset for the character that runs it): the C++ behind the editor-Python hooks (`set_player_attribute` is the tests' cheat) | editor only (`WITH_EDITOR`) |
- **Replaying a bug:** dev builds show seed, floor, room, tile and build date top left; `-Seed=N -Floor=N -Room=N`
  start there (`Play.bat` passes them through), and the console command `GoToRoom N` moves the player in game.
- **Straight to a boss:** `PlayBoss2.bat` (the second boss, past the menu), `Play.bat -Floor=2 -Room=boss` (from the
  menu; `-Floor=1` the first), or in play the
  console's `GoToFloor 2`, then `GoToBoss`. A scripted run's `-Room=` takes the map first: `unreal-agent run "" --until
  <regex> -- /Game/Maps/LevelPersistent -Seed=6032 -Floor=2 -Room=boss` (from PowerShell: Git Bash rewrites the map's path).

<!-- unreal-agent-tools workflow: begin (same in every game; edit Docs/GameNotes.md in UnrealAgentTools, never here) -->
## Build and test: the shared workflow

This game is built and tested with UnrealAgentTools (`../UnrealAgentTools`), the same way as every other Unreal game
on this machine. Run `unreal-agent guide` from this folder for the commands, the kinds of test and this game's suites.

Rules:

- Build, run, test, capture and package with `unreal-agent`, wherever `unreal-agent guide` lists a command for it.
  For anything it doesn't list yet, do as this game's notes say and file the gap. Don't commit a launcher, runner,
  wait or capture script to this game. A one-off analysis in the scratchpad is fine.
- `build`, `test` and `package` can take minutes: run them in the background or with a long timeout.
- The user's open editor is fine to work in while they watch; the tools never close it. With it open, `build` compiles
  inside it with Live Coding, and `test`, `run`, `start` and `package` then wait for a full build (they say so). If a
  command names another editor or a game you didn't start, ask the user to close it.
- If the workflow lacks something or could be better, file it: `unreal-agent feedback add "<what, and where>"` (a
  GitHub issue of the tools; `--type bug` for a bug, `--plugin <name>` for a plugin repo the game pins). A small
  Python addition any game could use may be made in UnrealAgentTools right away: `unreal-agent guide tools` says how.
  A plugin change, a new command, or a change to the client, launcher or runner is filed instead. It reaches this game
  in a release, with `unreal-agent update`. Never build a private version in this game.
- This game uses the release its `unreal-agent.toml` names. Update when you choose, read what changed, and commit the
  update on its own. Each release runs on one engine and later (0.28 is the last for UE 5.8): `update` takes none
  this game's engine can't run, and moving the game to a new engine is its own piece of work.
- Only what knows this game lives here: its hooks, dev commands, suites and baselines.
- A baseline changes only with a change meant to alter that behaviour. If another one moves, stop and ask.
- Ship only Shipping builds: a Development package carries the tools' bridge (off unless started with its switch).
<!-- unreal-agent-tools workflow: end -->
