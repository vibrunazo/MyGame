# MyGame → Unreal Engine 5.8 migration plan

## Status (2026-10-08)

**Phase 1 is done on branch `ue58`.** The project compiles in 5.8. 145 of 148 Blueprints compile; the other three are `ThirdPersonCharacter` (a dead template) and `IconFire`/`IconDefense` (see below). Play-tested headless through the Unreal MCP:
- the level generates
- all rooms stream in
- punches hit, enemies hit back, and knockback works
- clearing rooms kills enemies
- the doored miniboss room drops its reward (`DA_LearnFireball`)
- the boss room's goal is present

Found and fixed along the way, beyond the original plan:
- Native constructors loaded Blueprints through `ConstructorHelpers`, which deadlocks UE5's loader on the `EnemyCharBase` CDO. They now use soft class refs resolved at runtime.
- Character bones didn't refresh when not rendered. Hitboxes are bone-attached, so off-screen enemies, and every character in a headless test, attacked with frozen bones. Characters now use `AlwaysTickPoseAndRefreshBones`.
- UE 5.8 flagged uninitialized struct fields (`FMagnitudePair::Magnitude`, `FLootDrop`, `FAbilityStruct::Input`, `FBuffUI::Color`).

**Play-testing toolset.** `Content/Python/mygame_tools` adds the `MyGameTools` MCP toolset: player state, press ability inputs, teleport, list characters/actors, spawn FX, and set test attributes. It has no arbitrary code or console execution, on purpose.

**Open items from Phase 1:**
- **Cascade → Niagara (done):** `NS_Impact_Player_Weak_small` replaces `P_Impact_Player_Weak_small` in `GetHit_Montage`. The converter output had an unbound sub-UV flipbook playing per DeltaTime; it now uses Direct Index with the original's ease-out frame curve, and side-by-side captures match. Nothing references the Cascade asset anymore. Deleting it, and then disabling the `Cascade` and `CascadeToNiagaraConverter` plugins, is your call.
- **Fire sounds (done):** the three fire cues, which had been silent, now play new Stable Audio sounds. `Fire01Loop_Cue` is an EQ'd seamless loop, `Fire01Once_Cue` picks one of 2 ignites at random, and `FireWhoosh_Cue` picks one of 3 whooshes at random. Sources, processing steps and manifests are in `SourceArt/sfx/fire`. License: Stability AI Community, free under $1M annual revenue (register with Stability before shipping). The cues are rebuilt by `UMyGameAudioEditorLibrary::RebuildSoundCueFromWaves` in the editor-only `MyGameEditor` module.
- **`IconFire`/`IconDefense`:** GE UI data can no longer be a Blueprint class (it's a GE component now). The data survived inside `GE_FireDot`/`GE_StunImmune`. Swap those for native `MyGameplayEffectUIData` components; deleting the two Blueprints afterwards is your call.
- **No mass resave.** Assets that load with problems would lose data: `LevelTest01` (placed enemies fail to load; deleted 2026-11-18), 4 AdvancedLocomotion animations (bone bindings) and `ThirdPersonCharacter`. Assets get saved as they're edited instead.
- **Fire sounds already silent:** `Fire01Loop_Cue`, `Fire01Once_Cue` and `FireWhoosh_Cue` reference StarterContent audio, which `.gitignore` excludes.
- **Rendering:** room maps bring several directional lights that compete for forward shading. There's no baked lighting (`*_BuiltData` is git-ignored), and the navmesh is generated at runtime (`RuntimeGeneration=Dynamic`).
- **Darker, greyer scene than the 2020 video (fixed):** `SkyLight_1` is now intensity 13 with tint (0.75, 0.83, 1.0), picked against the video. `LightSource2` (the main light) has `ForwardShadingPriority` 1, and `LightSource3` (fill) is no longer an atmosphere sun light, which clears the "multiple directional lights competing" warning. Baked lighting stays out of git: each machine rebakes, and the look doesn't depend on it.
  The cause: baked lighting isn't it. Both directional lights are Movable, and a 2026-10-09 rebuild of all room maps changed nothing visible. The blue look came from the height fog's volumetric fog, which is lit by the Stationary sky light (captured scene, intensity 5). In 4.25 the `AtmosphericFog` actor hazed the sky sphere bright blue, and the sky light captured that. UE5 loads `AtmosphericFog` as a physically based SkyAtmosphere that doesn't touch the sky sphere, so the capture is the sphere's own dark navy (`colors determined by sun position` off, zenith ≈ 0.004/0.013/0.036). The result is a dim, grey volumetric fog. PIE tests of the floor band at RGB mean: now (63,61,70); sky light 15 (≈ video); sky light 13 with tint (0.6,0.72,1.0) is closest; video (45,61,146). Volumetric fog off gives a washed-out cyan.
- **Data quirks:** 3 ability entries use `Input = 200`, which isn't an `EInput` value and now loads as `EInput_MAX`. Enemy montages lack the `ComboStart` section the combo code jumps to. Both predate the migration.
- **Uppercut (fixed 2026-10-09):** since Sep 2020 it's no longer a starting ability, and by Nov 2020 its start-room book was gone. Its only source was `MinibossReward` (Uppercut 1, the other 5 books 0). But `FLootDrop::DropRate` had been ignored since the May 2020 loot refactor, so the pick was random. Now `GetRandomItem` keeps its tiers (items for an empty button first) and picks within a tier by `DropRate`; a tier whose weights are all 0 stays uniform, so tables left at the default behave as before. Test: a fresh player gets Uppercut 300/300 from the miniboss table; with Super+Punch already filled (Smash or Charge Punch), the drop is one of Tat, Kkk or Fireball. **Testing aid, kept on purpose:** a 6th start-room book, `BP_Pickup_Uppercut` at (400, 300), teaches Uppercut. The start-room books stay as a way to debug abilities; decide on them before shipping.
- **Run Punch book titled "None" (fixed 2026-10-09):** book covers take the title and picture from the ability's `AbilityUIdata`, not from the item. `GA_PunchRun` (added Oct 30, 2020) never got its UI data. It now has the name "Run Punch" and the description "Runs and punches", matching `DA_LearnRunPunch`. It still has **no icon**: `Content/tex` has none for it, so its cover and HUD slot show no picture.
- **Unexplained death:** the player died in the boss fight despite a 100k-HP test cheat (the cheat bypasses GAS). Look at this together with the collision bug in Phase 2.

## Phase 2 status (2026-10-09): done

- **Pawn collision stuck off:** fixed.
  - **Cause:** `Tat_Montage` applied `GE_NoPawnBlock` (plus speed and projectile immunity) with a duration of −1, which means forever. Only a broadcast "remove" event ended it.
  - **Fix:** `ANS_ApplyEffect` now owns its effects per character and caps them at the notify's length + 2 s. `AMyCharacter::RefreshPawnCollision` is the only code that sets pawn collision. It waits up to 0.3 s for overlapping characters to separate, then steps out sideways.
  - **Verified:** 36 stress trials (plain, cancel, jump, retrigger) with no stuck collision and no falls through the floor.
- **"Unexplained boss death":** not a game bug. My test cheat zeroed attributes (`GameplayAttributeData(value)` ignores the value); fixed.
- **Conditional effects (Fire Hands → `GE_FireDot`):** this already worked in the original. It matched active effects against the ability's own tags, so `GE_FirePunch` (`activate.punch`) set punches on fire but not kicks. The flaw was narrower: an ability with no tags matched any effect, and `ConditionTag` was unused. A conditional effect now needs an active effect with the condition tag **and** one of the ability's tags. Verified: punch without Fire Hands doesn't burn, punch with Fire Hands burns, kick with Fire Hands doesn't burn. (An intermediate commit, 9054d20, briefly made kicks burn too.)
- **Boss abilities:** they used input `200`, which 5.8 loaded as `EInput_MAX`. It's now `EInput::None = 200`.
- **Abilities:**
  - Combo-cancel detection moved to `PreActivate` (no tag side effects in `CanActivateAbility`).
  - `ComboStart` is only used when the montage has that section.
  - The ability ends once, not once per montage delegate.
  - Ability-system actor info is initialized once.
  - Replaced abilities are cleared from the ability system.
- **Attributes:** Health and Mana are clamped in `PreAttributeChange`; lowering max health or mana lowers the current value.
- **Level walk:** never overwrites a room when both vertical neighbors are taken.
- **GE UI data:** `GE_FireDot` and `GE_StunImmune` use native UI data components. The UI data (icon, name, color) shows correctly in game: the FireDot bar gets the flame icon and StunImmune the shield. `IconFire` and `IconDefense` are kept: nothing gets deleted before full parity with the 4.25 game is proven.
- **Deferred to Phase 4:** `RoomStateRef` (a raw pointer into the grid map; the grid isn't modified after rooms spawn, so it's safe today).
- **Kept:** `ServerTravel` for next-level travel (it works in standalone).

## Phase 3 status (started 2026-10-10)

Parity: you can't recall anything from the 4.25 game that's still missing, so the feature set counts as complete. Deleting anything still needs your explicit OK.

**Regression test:** `Tests/ability_regression.py` (via `Tests/mcp_client.py`). In PIE it freezes every enemy, uses one as a still dummy, and presses the player's buttons through the same path the controller uses. It covers taps and holds of punch and kick, jump + kick and jump + punch, dash, every learned super move, Fireball, a punch after learning, the health-threshold check and an enemy attacking. `diff` compares outcomes: montages, abilities, hit, launch, mana, jump. Three fresh PIE runs gave identical outcomes. The reference was a recording made before Phase 3 (deleted 2026-11-14 with your OK; `abilities_phase3.json`, below, replaced it); every step below had to reproduce it.

**Steps, each tested against the baseline and committed on its own:**
1. **Done:** native gameplay tags (`MyGameplayTags`, `UE_DEFINE_GAMEPLAY_TAG`) instead of ~55 `RequestGameplayTag` string lookups.
2. **Done:** Enhanced Input. `/Game/Input`: `IMC_Default` plus `IA_Move` (2D), `IA_Punch`, `IA_Kick`, `IA_Cast`, `IA_Jump`, `IA_SuperMod`, `IA_UltraMod`, `IA_Pause` (works while paused) and `IA_ShowFPS`, all with the old keys and gamepad buttons; `Tools/create_input_assets.py` recreates them. `BP_MyController` maps each button to a slot (`AbilityInputs`); its legacy InputAction nodes and every legacy mapping in `DefaultInput.ini` are gone. The F1/V (kill room) and F5/F6 (30/60 FPS) debug keys stay. The regression presses buttons by injecting the real input actions, and now also covers walking and the double-tap dash. Reference: `Tests/baselines/abilities_phase3.json`; three fresh runs gave identical outcomes. Original plan for this step: Keep the slot model (`EInput`): books, loot slot rules, the HUD and the AI's `BTTask_Attack` all use it, so it is the data-driven core, not plumbing. An IMC plus InputActions replace the legacy mappings and the BP controller's input nodes, and the controller maps each InputAction to a slot. Held-button processing stays per frame (as in Lyra's `ProcessAbilityInput`), but moves out of `Character::Tick`. That keeps hold-to-repeat and input buffering.
3. **Done:** dash. `IA_Dash` has the same keys and stick as `IA_Move` plus a `Directional Double Tap` trigger (`UInputTriggerDirectionalDoubleTap`: 0.6 depth and 20°, the values `BP_Char` used; its 0.6 s window is 0.3 s on keys and 0.45 s on a stick since 2026-12-24, on the world's clock: summed from the frames the engine called it in, it stood still with every key up, so two taps dashed however far apart, #40). `AMyCharacter::Dash` sends `event.dash`, and `GA_Dash` triggers on it; dash is ground-only, as before. `FAbilityStruct::EventName` and `ActivateAbilityByEvent` are gone (dash was the only user; the `health*` calls matched nothing). Running stays in the character (`UpdateRun`). Same outcomes in three fresh runs.
4. **Done:** air/ground. The survey showed every ability's own tags (`activate.groundattack` / `activate.flyingattack`, which the character already blocks while airborne or grounded) matched its grant flags, so `FAbilityStruct::CanUseOnGround`/`CanUseOnAir` were a duplicate and are gone. Slot selection keeps "the highest modifier wins, otherwise fall back to plain", among moves that pass `DoesAbilitySatisfyTagRequirements`. Learning replaces a learned move on the same slot when both are air moves or both are ground moves. A new `status.airborne` loose tag covers the one untagged ground-only move, the wizard's `GA_Cast1`, through `ActivationBlockedTags`; `GA_Dash`'s ground check stays in `Dash`. The struct-using Blueprints (book, HUD, action button) only read `AbilityClass` and `Input` and compile clean.
   - **Regression harness fixes:** it now reads tags through the GAS inspector (the Python hook had silently returned none) and compares the player's and the dummy's tags too. It also runs everything in the start room: next to a random enemy, the player could land outside the room grid, which reloads the level. Three fresh runs gave identical outcomes, tags included. Reference: `Tests/baselines/abilities_phase3.json`.
5. **Done:** buff UI data assets. `UBuffUIDataAsset` (primary data asset: `DisplayName` and `Description` as `FText`, `Color`, `Icon`) is the single source; `DA_BuffUI_Fire` and `DA_BuffUI_StunImmune` (`/Game/Abilities/BuffUI`) hold the exact old values. They were checked field by field against `IconFire`/`IconDefense` and the effects' copies. `GE_FireDot`/`GE_StunImmune` reference them through `UMyGameplayEffectUIData::BuffUIAsset`; the copied struct is gone, and `WBP_DurationBar` reads `GetBuffUI()`. Verified in PIE: a Fire Hands punch puts the flame bar (asset icon and color) under the enemy's health bar; both effects resolve to their asset. The Phase 2 one-off `ReplaceBlueprintUIDataWithNative` helper is removed (its field is gone). `IconFire`/`IconDefense` are deleted (your OK, 2026-10-10; no referencers).
6. **Done:** damage through an `IncomingDamage` meta attribute. `DamageExec` writes damage (scaled by Attack / Defense) to `IncomingDamage` and heals straight to Health; `UMyAttributeSet::PostGameplayEffectExecute` is the one place a hit lowers Health and calls `OnDamaged`/`OnDie`. `GE_FireDot`'s burn (−5 Health per 0.5 s, which skipped that path) is now +5 `IncomingDamage`. Damage numbers are unchanged: 15 per punch, 7.5 against Defense 2, Fire Hands 50, 90 taken from an enemy. **Starting stats stay as they are:** each character's MaxHealth/Attack/Defense are already per-Blueprint data, set as base values through the ASC (`SetNumericAttributeBase`); a DataTable or init effect would only move the same numbers.
   - **Tests:** test attribute cheats now go through the ASC (`SetAttributeBaseForTest`, editor-only). Direct writes were invisible to the damage capture, so Defense cheats did nothing. New scenarios: exact single-hit damage, a punch against Defense 2, Fire Hands' burn. `-Seed=N` on the command line fixes the run's random seed; the regression uses 6032, because start rooms differ and some have obstacles in the test spot.
7. **Done:** hit reactions as a gameplay effect component. `UHitReactionEffectComponent` (UE 5.3+'s extension point for effect behavior) runs `IGetHit::OnHitReaction` when its effect is applied: HitStun (get-hit montage and stun count), Knockback, Launch or CameraShake, with strengths from the spec's SetByCaller magnitudes. `GE_HitStun`, `GE_Knockback`, `GE_Launch` and `GE_CamShake` carry one each. The last three are now ordinary instant effects: their fake attribute-less modifiers and `data.noapply` are gone, and so is the tag switch in `OnGetHitByEffect`, which now just applies the effect. Abilities list the same effects and magnitudes as before. The attacker for reactions is the spec's effect causer; the hitbox sets it to its owner, as before. Since `GE_HitStun` can't apply while stun immune, the reaction keeps the old "not while immune" rule. Fixed on the way: `ApplyLaunchBack` dereferenced the attacker before its null check. Verified: same outcomes, damage, launch heights and push distances (a punch's 300 knockback slides 27 units). Sounds and sparks stay in the hitbox for now; they move to gameplay cues with the hitbox task.
8. **Done:** enemy sight is AI Perception. `AMyAIController` (the C++ parent of all four AI controller Blueprints) has one sight sense with the old values: 700 units, 90° to each side, players only. Seeing the player calls the character's `OnPawnSeen`, so the blackboard target and room aggro work as before. `UPawnSensingComponent` is gone from the characters; its hearing was on, but nothing listened for noises. The regression gained sight checks on a woken enemy: facing away at 500, no; facing the player at 900, no; facing it at 500, yes. They match the old sensing.
9. **Done:** combo window. Since Phase 2 it is already the GAS shape the plan asked for: a `combo.cancancel` window opened when a hit connects (or when the hitbox ends, for moves that allow it), cancels through the abilities' cancel tags, and `ComboStart` chosen at activation. The custom `CanActivateAbility` stays, because "cancel only what I'm allowed to cancel, and only after a hit" depends on the running attack's tags, which static activation tags can't express. Fixed (also in 4.25): the window was a counted loose tag, added on every connecting hit and removed twice, so after a multi-hit move (Tatsumaki's 4 hits) it stayed open and any attack could cancel any other without landing a hit. It's now on/off (`SetLooseGameplayTagCount` 1/0). The regression checks that no `combo.*` tag outlives an attack.
11. **Done:** hitbox task and hit cue. `UAbilityTask_HitboxWindows` owns an attack's hitbox: it waits for the montage's `ANS_Hitbox` windows, spawns and shapes the hitbox, reports start, end and connect to the ability, and destroys it when the window closes or the ability ends. That replaces three event waits plus `HitBoxRef`/`ResetHitBoxes`. `ANS_Hitbox` sends itself as the event payload, instead of allocating a `UHitboxesContainer` per window (removed). Hit sounds and sparks are the `GameplayCue.hit.impact` cue (`UGCN_HitImpact`, asset `/Game/FX/Cues/GC_Hit_Impact`), executed on the target with the impact point and normal. It reads the hitbox's sounds and particles, so projectiles still work, and plays the block versions on stun-immune targets. Verified: same outcomes, no leftover hitboxes, one cue per landed hit (26 = 25 melee + 1 fireball; 3 blocked). "Real target data" (`FGameplayAbilityTargetData`) was left out: it serves network prediction, which a single-player game doesn't need.

**Phase 3 is done** (2026-10-10). Every step reproduced the regression reference.
10. **Done:** boss phase moves from its AI. `AMyAIController::EventResponses` maps a gameplay event on its pawn to abilities the AI uses, in order. `BP_AIContBoss` answers `status.health.75`/`50`/`25` with Summon, Self-debuff, Smash; `GA_BossSummon1`, `GA_BossSelfDebuff` and `GA_BossSmash1` no longer trigger themselves. The character still announces the thresholds. Behavior-tree assets can't be edited through the tools here, so the decision lives in the controller for now; it moves into data patterns with the Ability Strategy System (`../Ass/Docs/Plan.md`, Step 7). Boss regression (AI frozen, the player as target, health dropped below each threshold): each phase summons one enemy, plays the smash and applies the self-buffs (attack speed, speed, stun immunity). Same before and after.

**Smash firing on its own (fixed 2026-10-10):** the player's `GA_Smash` carried the boss's triggers (`status.health.75/50/25`), so with Smash learned, dropping below 75% health made the player smash on its own. Your call: abilities must not trigger themselves; the boss should smash because its AI decides to. The triggers are removed from `GA_Smash`; `health_75_with_smash` now checks that nothing fires.

## Phase 4 status (started 2026-10-10)

**Regression:** `Tests/level_regression.py` records a seeded level as the world shows it, from actors and streaming levels, so it works whatever builds the level:
- room maps per grid cell, walls (position, doorway), doors
- room masters with their enemy counts, enemies per room
- that streaming unfroze the game
- the doored-room flow: walking in locks the doors; killing the room's enemies opens them and drops rewards

Baselines for seeds 6032, 101 and 2024 are in `Tests/baselines/level_seed_*.json`; two fresh captures matched. The persistent level's builder uses 1400 × 2000 rooms.

**Found while reading the code:**
- A room's map comes from its data asset's name (`DA_Room01-10` → `Room01-10`), not from `LevelAddress`, which is wrong on several assets and only feeds the logs.
- Rooms are instances of sublevels registered in LevelPersistent, created by `BP_LevelBuilder::OnBPCreateLevelByName`.
- The room catalogue came from an asset-registry scan whose order isn't guaranteed, and the random room picks index into it. So a seed might not have given the same level on another machine (fixed in step 4).
- A walled room gets a door on each edge facing another room; outer edges keep a solid wall.

**Steps:**
1. **Done:** the level regression above.
2. **Done:** `FLevelLayoutGenerator` (`Level/LevelLayout.*`) plans the run with no world: params, catalogue and seed in, `FLevelLayout` out (cells, room assets, miniboss reward). It's a faithful port of the walk, the room picks and the treasure placement, drawing from the stream in the same order. `ALevelBuilder::BuildGrid` just fills its grid from it, and about 150 lines of picking code left the builder. The three seeded levels are unchanged. Automation tests (`MyGameEditor`, `MyGame.Layout.*`): determinism over 500 seeds; the rules over 10,000 layouts of 4 to 13 rooms (unique cells, a connected walk that never goes left, start/boss/fight rooms, doored rooms placed and spaced right, the treasure room touching the walk and not the boss); and an empty catalogue doesn't crash. All pass, 0 rule breaks. The walk can't overlap (it never goes left), so the planned backtracking isn't needed.
3. **Done:** C++ streaming.
   - `URoomDataAsset::Level` (`TSoftObjectPtr<UWorld>`) replaces `LevelAddress` and the name-derived map. It's filled on all 33 `DA_Room*` assets.
   - `ALevelBuilder::SpawnRoom` streams each room with `ULevelStreamingDynamic::LoadLevelInstanceBySoftObjectPtr`. The BP function `OnBPCreateLevelByName` and its `Iterator` variable are gone from `BP_LevelBuilder`.
   - The game still freezes (time dilation 0) until every room is in. A 15 s real-time timeout (a core ticker: world timers run on the frozen clock) unfreezes it if a room stalls.
   - The three seeded levels and the ability regression are unchanged. `level_state` reads a room's map from its loaded world, because an instance's package is uniquely named.
   - A loading widget waits for Phase 5's game loop.
4. **Done:** the room catalogue comes from the Asset Manager.
   - `RoomDataAsset` is a primary asset type, and `ALevelBuilder::LoadRoomCatalogue` loads it sorted by asset name, so a seed gives the same level on any machine. The local asset-registry order was already alphabetical, so the seeded levels didn't change.
   - The room data assets are `CookRule=AlwaysCook`, and their soft map references cook with them.
5. **Done:** `URunSubsystem` (a world subsystem) and rooms found by their level.
   - The subsystem holds a weak pointer to this world's level builder; `URunSubsystem::GetLevelBuilder` (BlueprintPure) replaces `UMyGameInstance::GetLevelBuilder`. The game instance outlives worlds, so its pointer dangled across `ServerTravel`.
   - Callers moved: the character (aggro, walls), the camera (its "DON'T DO THIS" actor search is gone too), room masters, and the three `MyFuncLib` BP functions.
   - A room master registers with the room whose streamed map holds it (`GetRoomStateOfLevel`), not by its world position. It looks its room up when needed instead of keeping a raw `FRoomState*` into the grid.
   - A spawner's room master is the one in its own map, so the order the actors begin play in doesn't matter.
   - Levels, the doored flow and the ability regression are unchanged, and the camera still follows. The grid itself stays in `ALevelBuilder`; the Phase 5 game loop decides what run state moves into the subsystem.
6. **Done: PCG room dressing (your call, 2026-10-10: props, not walls).** Walls stay in C++: one scaled cube per edge, already covered by the regression, so a PCG rebuild would change nothing in play. PCG goes where it pays off: varying the 33 hand-made rooms from run to run.
   - **Props:** crate, barrel, rock pile and broken pillar. Graybox, built by `SourceArt/props/room_prop.py` (`gen 3d build ... --set kind=crate`), imported by `Tools/import_props.py` into `/Game/Props`. 190 to 750 triangles each, with collision.
   - **The graph, `/Game/PCG/PCG_RoomDressing`:** splines on the actor → `Spline Sampler` every 160 cm (unbounded) → seeded density noise → keep about 45% → footprint bounds → `Self Pruning` → `Projection` onto a `World Ray Hit Query` (onto floors and ledges; points over a pit drop out) → random yaw and scale 0.85 to 1.15 → weighted `Static Mesh Spawner` (crate 4, barrel 3, rocks 3, pillar 1), blocking collision.
   - **`ARoomDressing`:** a room-sized box (the PCG bounds) plus one spline per line. `ALevelBuilder::DressRoom` lays lines 110 cm inside each solid wall (top, left and right), never along the bottom wall (the camera's side) or an open edge into the next room. It leaves ±260 cm clear around doorways. The PCG seed comes from the run seed plus the room, and the props generate once every room is shown (the builder now counts `OnLevelShown`, so floors collide before props drop).
   - **Checks:** seeds 6032, 101 and 2024 give 63, 50 and 59 props, identical across runs. The level baselines now record props per room. Screenshots from the game camera show props on floors and ledges along the walls, clear of doorways and stairs.
   - **5.8 quirks:**
     - `World Raycast` couldn't read `$Position` from the sampled points, so the graph uses Projection plus World Ray Hit Query instead.
     - The Spline Sampler clips points to the component's own shape unless `bUnbounded` is set.
     - `AssetTools.save_assets` claims an asset doesn't exist while PIE runs.
   - **Moved:** the wall cutaway (a camera-facing fade instead of rebuilding wall heights) goes to Phase 6 with the camera.
   - **On hold (2026-10-11, your call):** you didn't like the props. Theme decisions come first, since everything is placeholder art. The dressing is off (`BP_LevelBuilder.DressingGraph` is empty) and the code and graph are kept. The level baselines record no props. To turn it back on, set `DressingGraph` to `/Game/PCG/PCG_RoomDressing` and re-record the baselines.

**Phase 4 is done** (2026-10-11).

## Phase 5 status (started 2026-10-11)

1. **Done: the game loop.**
   - The game instance owns the run's flow: `StartNewRun` (resets the run and opens `RunMap`), `NextFloor` (the flag; one floor harder, same run) and `QuitToMainMenu`. It also owns the maps, as soft references set on `BP_MyGI`.
   - The main menu, game over and pause menu buttons call these. That replaces three Blueprints' hard-coded `OpenLevel` strings and the goal's `NextMapUrl`, which was empty and just reloaded the map.
   - Death no longer resets the run on the spot; the next `StartNewRun` does.
   - The packaged game now starts in `MainMenu` (`GameDefaultMap`). The editor still opens `LevelPersistent`.
   - **Bug fixed:** learned moves (books) were lost on the next floor, while health, mana and items carried over. The game instance now stores the player's moves when the floor is cleared, and the next floor's character starts with them. The HUD refreshes its buttons from the character's moves (skipping dash and air moves, which share a button).
   - **Test:** `Tests/loop_regression.py` checks each step:
     - no control after the flag;
     - floor 2 one room bigger;
     - health 70, items and a book's move carried over;
     - the game over screen;
     - a new run back to floor 1 with starting moves only;
     - main menu and back.
   - All pass. The ability and level regressions are unchanged.
2. **Keyboard and gamepad:** needs your play-test with real devices. Input injection covers the bindings, not the devices. Also play-test the no-control-after-the-flag fix there.
   - **Fixed 2026-10-11:** no keyboard or gamepad input in the packaged game (PIE was fine). The input mode lives on the viewport and survives a level change. The main menu's controller and the game over screen set UI Only. The 2020 buttons set Game Only after `OpenLevel`, and step 1 dropped those nodes. PIE starts directly in the level, so it never went through the menu. Now `AMyPlayerController::BeginPlay` takes Game Only input itself, and unpausing restores it.
   - The loop test missed it because injected input skips Slate focus. It now reads the controller's input mode (`GetInputModeForTest`, editor-only) and requires Game Only on every level a run plays.
   - **PS4/PS5 pads:** UE on Windows reads XInput (Xbox) pads natively. A DualShock 4 isn't XInput, hence DS4Windows. Through Steam, Steam Input translates PlayStation pads to XInput for games without native support; that's the user-side default "Enabled in Games w/o Support". Native support (PlayStation button prompts, lightbar) needs either UE's GameInput plugins (5.4+; DS4 support unverified) or a third-party plugin. Decide with the theme and UI work: keyboard icons are already a TODO, and the button prompts would come with them.
3. **Done: Win64 package.**
   - **Settings:** the packaging settings were still 4.25's: a staging path into the old 4.25 folder, and loose files without pak or IoStore. Now: pak + IoStore, compressed, and `MapsToCook` lists MainMenu and LevelPersistent. The room maps come in through the always-cooked room data assets.
   - **Command (then; today it's `unreal-agent package`):** `RunUAT BuildCookRun -platform=Win64 -clientconfig=Development -build -cook -stage -pak -iostore -archive -archivedirectory=Saved/Packaged` takes about 7.5 minutes and produces about 960 MB.
   - **Fixed while packaging:**
     - The MCP plugin and its toolsets have Runtime modules, so they shipped inside the game. They're now `TargetAllowList: Editor` in the .uproject.
     - That exposed a Phase 1 config line: a `GameFeatureData` asset scan, added to quiet GameFeatures in the editor. It hit an ensure in the game, which has no GameFeatures. Now it's editor-only.
     - `BP_AIContWizard` and `BP_AIContKicker` still carried the removed `PawnActionsComponent` (UE4's AAIController default subobject). Resaved.
   - **Smoke test:** the packaged game boots to the main menu. `MyGame.exe /Game/Maps/LevelPersistent -Seed=6032` builds the same level as the editor baseline: same rooms, 7 room masters. No errors or ensures.
   - **Shipping** (`-clientconfig=Shipping`, into `Saved/PackagedShipping`, 613 MB) also builds. A seeded run was still running after 25 s with the level loaded (about 1.2 GB), and no crash report. Shipping writes no log, so the Development build is the one to debug.
   - **Still to do:** your hands-on run through menu → floors → death.
   - **Fixed 2026-10-11: enemies idle in the packaged game (fine in PIE).**
     - **Cause:** Phase 1 had swapped constructor asset loads (UE5 deadlocks on them) for soft paths set in native code: `DefaultAIControllerClass` and `DefaultAnimClass`. A path in native code isn't a reference the cooker sees, so `BP_AIController` never shipped, and Enemy1/2/3 got a plain AIController with no behavior tree. PIE loads anything from disk, so it never showed.
     - **Fix:** the controller and anim class are now set on the character Blueprints (`BP_EnemyBase` and every enemy, `BP_Char`), and the native fallbacks are deleted.
     - **Same pattern elsewhere:** `HitBoxClass` and `APickup::WidgetActorClass` also had hard-coded asset paths. Their assets shipped by luck through other references.
       - The hitbox is now `AMyCharacter::HitBoxClass`, set on `BP_Char` and `BP_EnemyBase`; the enemies inherit it. Abilities take it from the character performing them.
       - The pickup's floating text is a class property set on `BP_Pickup`.
       - A Primary Asset Label briefly papered over this; it's removed.
     - **Rule (your call, 2026-10-11): C++ never hard-codes an asset path.** It declares a `TSubclassOf` / `TObjectPtr` / soft property, and an asset sets it. No `/Game/` path is left in `Source`. What remains are name contracts (the blackboard key `TargetChar`, the material parameters `BodyColor` and `GlowAlpha`), which don't affect packaging.
     - **Guard:** `AMyCharacter::PossessedBy` logs an error when an enemy gets anything but the game's AI controller.
     - **Smoke test:** `Tests/package_smoke.py` boots the packaged Development build (menu, then a seeded run) and checks the game's log: map loaded, every room in, no missing packages, no errors or ensures, no enemy without AI. All pass.
     - **Gotcha:** a game process left running from `Saved/Packaged` locks the exe, and BuildCookRun's archive step then silently keeps the old one. The smoke test now kills leftovers first.
   - **Known flake:** `super_kick_tat` once landed an extra hit (60 damage instead of 48) and travelled 95 cm instead of about 150, under the 100 cm `moved` threshold. The rerun matched the baseline. It's frame timing against the dummy, not a regression.

## Phase 6 status (started 2026-10-12): done 2026-11-12

Your play-test of the height-filling framing (2026-11-12): "it's good now".

1. **Done: measured the 2020 camera.**
   - **Tools:** `Tests/camera_regression.py` scripts seven situations (walk left/right, walk in depth, turning in a fight, punch lunges, jumps, dashes, a room change). The `camera_record` hook samples the player camera manager every frame. Out come travel, vertical bob, travel while the player stands still, rotation/FoV range and direction reversals.
   - **Findings:** the camera never rotates and the FoV is fixed. It moves too much for three reasons:
     - The facing look-ahead (`FollowPlayer2`: ±300 units after facing a way for 0.3 s) swings it during fights. It moved 12 m in 10 s of turning in place.
     - It follows every lunge (3.7 direction reversals/s while punching in place).
     - It bobs with jumps (5.6 m of vertical travel for three jumps).
     - Walking moves it 1.3 to 1.7 times as far as the player.
   - **Old numbers vary run to run:** the look-ahead depends on timing and frame rate.
   - **References:** two recorded runs of the 2020 camera (deleted 2026-11-14 with your OK; the room camera replaced it, and `Tests/baselines/camera_room.json` holds today's numbers).
2. **Tried, then replaced: a framed follow** (dead zone, critically damped smoothing, then a travel-based look-ahead). It was calmer than 2020's camera but still moved at walking speed. Your call (2026-10-12): it still moved too fast. You described the intent as The Binding of Isaac + Streets of Rage, with the camera confined to the room.
3. **Done: the room camera** (`ARoomCameraPawn`, rewritten from scratch).
   - **Framing:** each room gets one fixed framing. It's solved at runtime so the whole cell (1400 × 2000, platforms up to 600 high, a character's height along the near edge) fits the screen at the current aspect ratio, at a fixed pitch (40°) and horizontal FoV (60°). Characters are about 9% of the screen's height, your pick, "whole room".
   - **Motion:** inside a room the camera doesn't move. Entering another room starts a 0.35 s smoothstep to its framing, once the player is 40 past the wall's line (and 40 the other way going back: no flip-flop in a doorway). It was 0.5 s and 150 until 2026-12-24 (#49).
   - **Measured** (then; `camera_room.json` now holds the current camera's numbers): 0 movement in every in-room scenario (walking, depth, turns, lunges, jumps, dashes); exactly one room's width on a room change.
   - **Removed:** the look-ahead, dead zone, spring arm, wall clamps, FoV lerp, the homing movement component, both 2020 follow functions and the A/B switch.
   - **Rooms measured:** all 15 rooms reachable over five seeds fill their cell exactly. They vary in layout and height, not footprint, so the framing uses the cell. A room's real bounds would only matter for future multi-cell rooms.
4. **Done: other rooms dark** (your pick: dark + camera).
   - `/Game/FX/PostProcess/PP_RoomDarkness`, made by `Tools/create_room_darkness_material.py`, is a post-process material that darkens pixels whose world position is outside the current room's rectangle, with a soft 200 edge, leaving 8% brightness.
   - The camera adds it as a blendable and feeds it the room's rectangle, eased with the transition.
   - Open floor still joins rooms, so the darkness is what keeps the next room secret; the camera alone can't.
5. **Video:** `Tests/camera_video.py` (enemies frozen, waits on the game clock: capturing every frame slows the game unevenly). A/B page, room camera vs 2020: https://claude.ai/artifact/Au6ZRCPXHLxyk7fAqPTcRs
6. **Fixed: rooms are what the walls enclose** (your correction, 2026-10-12). Steps 3 and 4 treated every tile as a room, so the camera stopped and darkened at tile edges with no wall between them. A room is tiles joined with no wall between them; you enter one through a door. Over the reference seeds, 7 tiles make 4 or 5 rooms, and seed 2024 has an L-shaped room of 4 tiles.
   - **Naming pass** (the glossary is in `CLAUDE.md`): tile, tile template, room, wall/door, closed room, floor, run, level.
     - C++: `UTileTemplate`, `AFloorBuilder`, `ATileMaster`, `ATileDressing`, `ARoomCamera`, `FTileState`, `FTileCoord`, `ETileType`, `ETileSide`, `FFloorLayout…`, `NumTiles`, `TileSize*`, `FloorNumber`, …
     - Assets: `/Game/Maps/Tiles/TileXX-YY` and `DA_TileXX-YY`, `BP_FloorBuilder`, `BP_TileMaster`, `BP_RoomCamera`, `PCG_TileDressing`.
     - Tools: `Tools/rename_tiles.py` and `Tools/fixup_tile_redirectors.py`.
     - The core redirects were baked in by resaving the three Blueprints that used old names, then removed.
     - The redirectors already in the project from 2020 (`MI_coindecal`, `mana`, `SM_Wall2m2`, `SM_WallTall2m2`, `Room00-05`, `Room01`/`02`/`03`, `Room09-01`) are kept, plus `RoomBoss01`, which `Room09-01` points through. Deleting them needs your OK.
     - The fixup resaved `FX_Coins`, `FX_RedEye` and `FX_RibbonsUp` to point past those redirectors; no content change.
   - **Rooms in code:** `AFloorBuilder::FindRooms` flood-fills tiles through sides without walls once the walls are built. Queries: `GetRoomOfTile`, `GetRoomTiles`, `AreJoined`. `level_state` and the level regression record the rooms.
   - **The camera** (`ARoomCamera`):
     - One-tile framing as before.
     - The focus is the point of the room's spine nearest the player. The spine is the tile centers, the lines between joined neighbors and the squares of 2 × 2 blocks.
     - A one-tile room doesn't move. A bigger one slides along its spine (critically damped, 0.45 s), never past its walls.
     - Entering another room starts a 0.35 s ease, once 40 inside its tile (0.5 s and 150 until 2026-12-24).
     - Measured in the two-tile start room: walking sideways moves the camera 0.68 times the player; walking in depth, turning, punching and jumping move it 0.
   - **The darkness** is now per room: the camera paints a small mask texture (8 texels per tile; bilinear filtering gives the soft edge) lit for the current room's tiles, and `PP_RoomDarkness` samples it by world position.
7. **Next:**
   - Your play-test. Done 2026-11-11: the moves made frame-rate independent (punches, Tatsumaki, Run Punch) play as expected.
   - **Done 2026-11-10: the wall cutaway is per room.** When the camera moves to a room it calls `AFloorBuilder::SetCutawayRoom`: the walls between that room and the camera (each of its tiles' bottom walls) drop to `CutawayHeight` (50 cm) and the last room's go back to their own height. A two-row or L-shaped room is fully open to the camera; other rooms' walls stay up. It replaced the 2020 `HideWall`, which lowered the current tile's and its side neighbors' walls whatever room they belonged to. The camera suite visits every room and checks that exactly its camera-side walls are down.
8. **Done 2026-11-11: your play-test notes** ("a huge improvement to the camera following"):
   - **Framing** (your marked screenshot): a tile fills the screen's height. The screen's top edge is just above the far wall (`FrameHeight` 390 along the far side: 25 px of 720 above the wall's top). Its bottom edge is the bottom of the floor's front, `NearFrameDepth` 66 below the near edge. The HUD sits over the near floor again. That makes the tile wider than the screen, so the camera slides sideways toward the player: 0 at the tile's center, and the side wall reaches the screen's edge as the player reaches it. It moves about a fifth as much as the player, up to 2.2 m (`SideSlack`, solved with the framing). A first try put the room at the top with the spare height below for the HUD; it left too much black.
   - **Angle:** pitch 40° → 35°.
   - **Darkness:** `PP_RoomDarkness` moved from after tonemapping to after DOF, which is before TSR. After TSR, its world position came from the jittered depth while the colour was already anti-aliased. So pixels on a room's edge (the top of the far wall, against the floor beyond) flipped between darkened and lit from frame to frame. That was the flicker in your clip: one-frame bright lines along the wall's top edge. `OutsideBrightness` is now linear light: 0.012, about a third of the old look, a faint floor with nothing recognizable. The headless captures can't show TSR's flicker either way, so this needs your eyes.
   - **Settle:** the follow smoothing snaps the last half centimetre, so the camera comes to rest instead of creeping by fractions of a pixel.
   - **Screen shake:** `Shake_Hit1` is a pitch wobble, now 0.8° at 20 Hz for 0.25 s (was 2° at 13 Hz for 0.4 s). The new camera's narrower view made 2° a bigger share of the screen.
   - **Replaying a bug:** dev builds show seed, floor, room, tile (and its map) and build date in the top-left corner. `-Seed=N -Floor=N -Room=N` start there (`Play.bat -Seed=6032 -Room=3`), and the console command `GoToRoom N` moves the player in game. Floors 2 and up used to come from the run's random stream after floor 1's loot and spawns, so a seed only replayed floor 1. Now each floor is seeded from the run seed and its number (`UMyGameInstance::SeedFloor`). Floor 1 is unchanged, so the baselines hold.

## Where the montages' animations come from (Ass Plan.md, Step 0c item 7; read 2026-11-17)

All 24 montages play 11 animation sequences, all in `/Game/Anims`, all on the UE4 mannequin's skeleton
(`/Game/Mannequin/.../UE4_Mannequin_Skeleton`). None comes from the AdvancedLocomotionV4, ParagonMinions or
InfinityBladeEffects packs (the only pack asset in any montage is one InfinityBladeEffects impact effect in a notify,
`NS_Impact_Player_Weak_small`). Read from each sequence's import data (its source file), in the editor:

| Sequence | Montages | Source file at import | Where it likely came from |
|---|---|---|---|
| CastForward | CastForward_Montage, CastForward_Montage1 | `Downloads/Fireball.fbx` | Mixamo ("Fireball") |
| FlyingKick | FlyingKick_Montage | `Downloads/Flying Kick.fbx` | Mixamo ("Flying Kick") |
| GetHit | GetHit_Montage | `Downloads/Standing React Small From Headshot (1).fbx` | Mixamo |
| Kick1 | Kick1_Montage, KickerKick_Montage | `Downloads/Standing Melee Kick.fbx` | Mixamo |
| LeftHook | PunchL_Montage, PunchL_MontageEnemy1, PunchL_MontageEnemy2, PunchL_Montage_Boss | `Downloads/Punching (3).fbx` | Mixamo ("Punching") |
| Punching | PunchR_Montage, PunchR_MontageEnemy1, PunchR_MontageEnemy2, PunchR_Montage_Boss, PunchRunR_Montage | `Downloads/Punching (1).fbx` | Mixamo ("Punching") |
| Upper2 | Upper2_Montage | `Downloads/Surprise Uppercut (1).fbx` | Mixamo |
| Smash | AirPunch_Montage, SmashBoss_Montage, SmashPlayer_Montage, Smash_Montage | `C:/dev/blender/fbx/mrmann/UE4_Mannequin_Skeleton_smash.FBX` | made in Blender on the mannequin's rig (the user's own, presumably) |
| Tat | Tat_Montage | `.../mrmann/UE4_Mannequin_Skeleton_Tat.FBX` | the same |
| kkk | kkk_Montage | `.../mrmann/UE4_Mannequin_Skeleton_kkk.FBX` | the same |
| PunchRActive_PoseSeq | PunchRunR_Montage | none (made in the editor from a pose) | made in the editor, from Punching |

"Mixamo" is inferred from the file names, which are Mixamo's own animation names, downloaded to a Downloads folder
in 2020; nothing in the assets names Mixamo. Mixamo's terms (Adobe) allow its animations royalty free in commercial
games, but not redistributing the animation files on their own; to read again before anything ships. The three
Blender ones and the pose sequence: the user's own work. The user confirmed both readings on 2026-11-17.

### Mixamo animations added for the second boss (2026-12-05, from Ass 0.32 on 2026-12-06)

Eight sequences in `/Game/Abilities/Imported/Ass_Mixamo`, imported from Ass 0.32's library (`AssImport.json` there
records it): `python <pinned plugin>/Tools/ass_import.py --animations Ass_Mixamo --mesh
/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple`, from PowerShell. Ass retargets them once for every game
(its `Docs/Mixamo.md`) from the FBX files downloaded here from mixamo.com on the character Y Bot (FBX Binary, 30 fps,
no keyframe reduction; the roar "With Skin", the rest "Without Skin"), which are outside git in
`D:/docs/assets/mixamo/ybot`. Ass 0.33's seven abilities on them are imported beside them (`/Game/Abilities/Imported/
Ass_<Name>`, the same command with the ability's name in place of `--animations Ass_Mixamo`), and the second boss's
moves are made from those (`mygame_tools/boss2.py`, 2026-12-06): his own montages cut from the sequences, the game's
payloads and sounds, and Ass_BeastRun in his own blend space.

Imported again from Ass 0.52 on 2026-12-25: the first eight stood 12 cm over the floor and moved 14% too far. The distances
below are the first import's; on the new ones the root travels 1.59 m (Pounce), 1.77 m (DodgeRight) and 1.72 m (DodgeLeft).
Names, lengths, poses and times are the same, so of his assets only the height his shots start at changed (his hand's, 14 cm
lower). The seven abilities weren't imported again: only their own dashes' distances differ in 0.52, and every move here sets its own.

| Sequence | Mixamo's name (its description) | Frames | Worst limb error | Notes |
|---|---|---|---|---|
| Ass_Roar | Mutant Roaring | 162 | 2.2° | sways up to 38 cm, ends where it starts |
| Ass_ClawSwipe | Mutant Swiping (attacking with left hand) | 80 | 2.2° | lunges 77 cm forward and comes back |
| Ass_Pounce | Mutant Jump Attack (to idle) | 111 | 3.5° | leaps 1.7 m up; its 1.8 m forward is on the root, locked |
| Ass_BeastRun | Mutant Run, "In Place" ticked | 26 | 2.5° | a loop |
| Ass_SpinSwing | Standing Melee Attack 360 High (left to right spin attack with axe) | 95 | 2.1° | steps 44 cm forward and comes back |
| Ass_GunShot | Gunplay: the third of that search's results, a standing one-handed shot (by the list's order, "male standing fantasy gunplay with hand cannon") | 76 | 1.5° | right arm |
| Ass_DodgeRight | Standing Dodge Right (with bow) | 29 | 1.8° | its 2.0 m to the right is on the root, locked |
| Ass_DodgeLeft | Standing Dodge Left (with bow) | 29 | 2.3° | its 2.0 m to the left is on the root, locked |

"Worst limb error" is the largest angle between an arm or leg segment's direction on Y Bot and on Manny, over every
frame, measured here on the imported sequences against the Y Bot sources (2026-12-06). The spine is 5 to 11° off
(Manny's has two more bones). Hands (wrist to middle knuckle) and feet (ankle to ball) are 0.0° off in every frame.
Lengths and frame counts are unchanged. The same licence note as above applies.

MyGame's own first retarget of the same eight (hands 23.6° and 17.7° off, feet 10.5° and 11.9°), with its Y Bot
sources, rig, retargeter and script, was never committed and was deleted on 2026-12-06 (the user's OK).

## The move to the UE5 mannequin (Ass Plan.md 3.13, Step 0c; 2026-11-17)

MyGame's characters are on Epic's UE5 mannequin (`/Game/Characters/Mannequins`, `SKM_Manny_Simple` on `SK_Mannequin`,
copied from the engine's Third Person template without its animations), so abilities can later be imported from a
shared library on that skeleton with no retarget.

- **In place.** Every asset that played on the UE4 skeleton keeps its path, its notifies and everything referring to
  it: 29 sequences, 24 montages, 2 blend spaces and both anim Blueprints moved skeleton where they are
  (`UMyGameEditorLibrary::MoveAnimationToSkeleton`, `MoveAnimBlueprintToSkeleton`). Each sequence took its tracks from
  a copy the IK retargeter made (`/Game/Characters/Mannequins/Retarget`: `IK_UE4Mannequin`, `IK_Manny`,
  `RTG_UE4Mannequin_to_Manny`: default ops, chains fuzzy-mapped, then Manny's eight metacarpal chains unmapped (fuzzy
  mapping gave them the UE4 fingers, which curled every finger twice into a claw) and the retarget poses aligned chain
  to chain (without it the shoulders, elbows and wrists bent off; the user saw both)). Measured over every sequence,
  each limb segment's direction is within 2 to 4 degrees of the UE4 one on average (arms), under 1 (legs), the hand
  about 10 and the collarbone 23 (both also in the two skeletons' reference poses: how they're built, not the motion).
  Lengths, frame counts, root motion, additive types and curves are unchanged.
- **Sockets.** The UE4 mesh's nine sockets are on Manny's skeleton, each re-expressed in its Manny bone's frame so it
  keeps its direction from the bone (`SetSkeletonSocket`).
- **Characters and their colours.** `BP_Char` and `BP_EnemyBase` use `SKM_Manny_Simple`; every enemy inherits it.
  Body colour and glow (`AMyCharacter::SetBodyColor`, `SetGlow`: each class's colour, the stun-immune red glow of
  `GC_StunImmune`) were set on a dynamic instance of material slot 0 only, which was the UE4 mesh's whole body; Manny's
  body is two slots, and its materials have none of MyGame's parameters. Now `AMyCharacter` keeps one dynamic instance
  per slot (`BodyMaterials`), and both slots use `/Game/mats/MI_MannyBody_01` and `_02` (Manny's textures and
  settings) of `M_MannyBody`: Epic's `M_Mannequin` with its paint tint renamed `BodyColor` and MyGame's glow layer
  (`ML_MannGlow`'s maths and parameters: `GlowAlpha`, `GlowColor`, `SpeedX`, `SpeedY`, `TexAmmount`, `TexPower`,
  `GlowOpacityPower`) over the painted regions. The 58 characters placed in 24 tile maps had their old slot-0 dynamic
  instance saved in the map by construction; they're set to the two new instances.
- **Left on the UE4 skeleton, unreferenced:** the UE4 mesh, its skeleton and physics asset, `PunchRActive_Pose` (the
  pose asset `PunchRActive_PoseSeq` was made from), `BS_LocoStrafe` (already broken: four of its samples are on
  `ALS_Mannequin_Skeleton`, which the project lacks) and the template leftover `ThirdPersonCharacter` (a Blueprint with
  no class). `MI_UE4Man_Body1` and the UE4 mannequin's materials are unreferenced too. **Deleted 2026-11-18 with the
  user's OK**, after an asset-registry check found no referencer outside the set: `BS_LocoStrafe`, `PunchRActive_Pose`,
  `ThirdPersonCharacter`, `MI_UE4Man_Body1` and its parent `M_UE4Man_Body1`. Then, the same day, also with the user's
  OK: the retargeting assets `IK_UE4Mannequin` and `RTG_UE4Mannequin_to_Manny`, the UE4 mesh `SK_Mannequin` with its
  skeleton, physics asset, materials and textures (all of `/Game/Mannequin/Character`), and `LevelTest01`, the UE4 test
  map that still named some of those materials (nothing referenced it). **Kept, still referenced:**
  `/Game/Mannequin/Animations` and `BS_LocoStrafe1`, which are on Manny now and used by `ABP_CharAnim`.
- **Hit windows re-tuned** (1.1's rule: a window outside the tolerance, or whose hit lands a sample early or late, is
  re-tuned). A window's sphere is placed from the montage's animation data (`AHitBox::MontageBoneInComponent`); on
  Manny the punches' spheres sat 8.6 to 12.6 cm from the UE4 ones, the kicks' within 5.2. Twelve windows got an offset
  in their bone's frame, fitted to every sample the UE4 reference recorded (a window naming two bones became one
  setting per bone, same order, so its shapes keep their numbers): `AirPunch_Montage`, `PunchL_Montage`,
  `PunchR_Montage`, `PunchRunR_Montage`, `Upper2_Montage`, `Tat_Montage`, the boss's `PunchL_Montage_Boss` and
  `PunchR_Montage_Boss`, and `PunchL_MontageEnemy1` and `PunchR_MontageEnemy1` in both `EMelee1` and `EMelee2` (the
  latter shared by Enemy2 and Enemy3). Eleven had a shape over 10 cm; Tat (3.7 cm) was re-tuned because a hit moved a
  frame (its mesh spins during it, which the fit takes out). Upper2's contact frame is decided by a 1.9 cm margin, so
  its lower arm was chosen among offsets inside the tolerance by playing its two scenarios in the engine. A window was
  re-tuned whole, so some shapes already inside were fitted with it: the hands of PunchL (9.2 cm), PunchR (10.0),
  PunchRunR (8.9), EMelee1's PunchL (8.6) and PunchR (8.9), EMelee2's PunchL (9.4; 7.8 for Enemy3) and PunchR (9.6; 8.3),
  and EMelee2's lower arms for Enemy3 (9.9, 9.7). The kicks, `kkk` and the smash boxes (on no bone) are unchanged.
- **A hit's contact is on the target's capsule** (`c683c42`): the trace from the shape to the target now skips the
  target's mesh, whose bodies follow bones a world that isn't rendered doesn't always refresh (a Tat cue moved 22 cm
  between two runs on Manny). On the UE4 mannequin the trace never met a mesh body before the capsule.
- **Against the UE4 reference** (`Saved/AssReference`): strict equals it under the tolerance and repeats exactly
  (frames' positions exactly equal; worst sphere centre 9.3 cm, hit point 5.7, cue 5.8), the cancel matrix is
  identical.

## Starting point

- UE 4.25 C++ project: one module `MyGame`, about 8.4k lines. 502 assets (186 MB), 39 room maps, each with a `DA_Room*` data asset. Last commit was November 2020.
- UE 5.8 and Visual Studio 2022/2026 are installed. UE 4.25 is not, so the conversion goes straight from 4.25 to 5.8; UE5 still loads 4.x packages.
- What's in C++: the GAS core (ability, attribute set, damage exec), hitboxes, the level builder, the character, the room master and loot.
- What's in Blueprints: input wiring (`BP_MyController` calls `SetAbilityKeyDown`), room spawning (`BP_LevelBuilder` implements `OnBPCreateLevelByName`), AI (BT/EQS), UMG, and all the data: `GA_*`, `GE_*`, `DA_Item*`, `DA_Learn*`.

## How we test

Moved to `AGENTS.md` (2026-11-13): MyGame's own suites, seeds, hooks, build and package lines are in its "MyGame's tests
and dev tools" section, and the shared workflow every game follows is the section at its end. `unreal-agent guide`
prints the commands. This section described an `unreal-mcp` connection on port 18765 and a `MyGameTests` module that
never existed, so it was out of date before it moved.

## Phase 1: open, compile and run as-is in 5.8

Goal: the old game is playable in 5.8 with the smallest possible changes. This is a commit point.

1. Branch `ue58`. Move `Content/**` (`.uasset`, `.umap`) to Git LFS before any resave; this is decided. Delete `defines.txt` and `editorDebugGame.bat`, which hard-code 4.25 paths. Update `.gitignore`.
2. `.uproject`:
   - Set `EngineAssociation` to `5.8`.
   - Remove `NiagaraExtras` (gone from the engine), `ST_ExportPNG` (a 4.25 marketplace plugin) and `Linter`.
   - Remove the module `AdditionalDependencies`.
   - Enable `EnhancedInput`, `PCG` and `Cascade` (Cascade only until the old FX are converted).
   - `ModelContextProtocol` and `AllToolsets` are already added.
3. Targets: `BuildSettingsVersion.Latest` and `IncludeOrderVersion.Latest`. `Build.cs`: add `EnhancedInput`, `PCG` and `PhysicsCore`.
4. Compile fixes, each confirmed against the 5.8 headers:
   - Anim notify `NotifyBegin`/`NotifyEnd`/`Notify` now take `const FAnimNotifyEventReference&`. This affects every `ANS_*` and `AN_*` class.
   - `UCameraShake` no longer exists; use `UCameraShakeBase` (`MyCharacter.h`, `MyGameInstance.h`).
   - `ASC->AvatarActor` is private; use `GetAvatarActor()` (`DamageExec.cpp`).
   - `UGameplayAbility::AbilityTags` is deprecated; use `GetAssetTags()`.
   - The `NonInstanced` instancing policy is deprecated.
   - `UGameplayEffect::UIData` is deprecated; UI data is now a GE component, read with `FindComponent<UGameplayEffectUIData>()`.
   - `GetAssetsByClass(FName)` became `GetAssetsByClass(FTopLevelAssetPath)` and the include path changed. Phase 4 replaces this call anyway.
   - `IGetHit::IsValidLowLevel()` is a pure virtual that shadows UObject's non-virtual function. Delete it and use `IsValid()`.
   - Clear the warnings from large world coordinates (`FVector` is now double) and the int16 grid math.
5. Content:
   - Open in 5.8 and run the `CompileAllBlueprints` commandlet. Fix broken BP nodes, especially in `BP_MyController`, `BP_LevelBuilder`, the HUD and AI.
   - GE assets upgrade to GE components on load. Resave them.
   - Cascade → Niagara (decided): only one Cascade system exists, `InfinityBladeEffects/.../P_Impact_Player_Weak_small`, played from `GetHit_Montage`. The other 27 effects are already Niagara. Convert it with `CascadeToNiagaraConverter`, then render both versions with the same seed and frames and compare them. Swap the reference only when the Niagara version matches; otherwise fix the emitter by hand. Then drop the Cascade plugin.
6. **Exit check:** PIE on `LevelPersistent` generates rooms, enemies can be punched, a room can be cleared and an item picked up.

## Phase 2: bugs found in the code review

Fix the crashers in Phase 1. Many of the others go away in the Phase 3 and 4 rewrites.

| Where | Bug |
|---|---|
| `MyBlueprintFunctionLibrary.h:58-61` | `FAbilityStruct::operator==` uses `==` statements that do nothing, so it compares only `AbilityClass`. `GetTypeHash` hashes `ID`, which is always 0. As a result, `FindAndRemoveOverlappingAbilities` removes the wrong entries. |
| `MyCharacter.cpp:697,702` | `OnGetHitByEffect` returns `new FActiveGameplayEffectHandle`, leaking memory on every hit. |
| `LevelBuilder.cpp:335,371` | `Settings = &NewSettings` keeps a pointer to a block-scoped local (dangling pointer, undefined behavior). |
| `LevelBuilder.cpp:462` | `FreeCoords[0]` is read without an empty check, so it crashes when the picked tile has no free neighbor. |
| `LevelBuilder.cpp` `BuildGrid` | When both vertical neighbors are taken, the walk steps into an occupied tile and `Grid.Add` overwrites that room. |
| `LevelBuilder.cpp:64` | Time dilation is set to 0 until every room loads. If a room has no data asset, the game stays frozen forever. |
| `LevelBuilder.cpp:742`, `RoomMaster.cpp:55,110` | Null derefs of `Room`, `RoomStateRef` and `RoomType`. There's also a BeginPlay ordering race between the RoomMaster and the LevelBuilder (the "fails on coord 0,0" TODO). |
| `MyGameplayAbility.cpp:53` | The const `CanActivateAbility` adds the `combo.iscancelling` tag. That side effect leaks the tag whenever activation later fails, including on UI and AI checks. |
| `MyGameplayAbility.cpp:427` | Conditional effects ignore `ConditionTag` and query the ability's own tags instead. |
| `MyGameplayAbility.cpp:404` | `break` on a missing effect class drops every effect after it; it should `continue`. |
| `MyGameplayAbility.cpp:275` | A C-style cast to `AMyCharacter` is dereferenced inside `EndAbility`. |
| `MyGameplayAbility.cpp:209` | A C-style cast of `Payload.OptionalObject`. |
| `MyGameplayAbility` | Combo, hitbox and timer state assumes per-actor instancing, but the instancing policy is never set. |
| `MyGameplayAbility.cpp` `OnMontageComplete` | It's bound to Completed, Interrupted, Cancelled and BlendOut, so `EndAbility` runs twice and hitboxes reset on blend-out. |
| `MyCharacter.cpp:400,450` | `InitAbilityActorInfo` runs on every `GiveAbility`. `LearnAbility` removes the old ability from the array but never clears it on the ASC, so replaced abilities stay granted. |
| `ANS_Hitbox.cpp:16` | At runtime, `NewObject` uses the notify (an asset) as its outer. |
| `LootComponent.cpp:167` | It always returns `nullptr`, and a loot entry with a null `Item` crashes. |
| `MyGameInstance.cpp:108` | `ServerTravel` is used in single player; use `OpenLevel`. |
| `MyAttributeSet.cpp` | It clamps only in `PostGameplayEffectExecute` and has no `PreAttributeChange`, so MaxHealth changes don't clamp Health. Stats are set directly in `BeginPlay`. |
| `LevelBuilder::GetGridFromLoc` | `DivideAndRoundNearest` on floats truncated into int16 only works by accident. |
| UObject pointers missing `UPROPERTY` | `LevelBuilder.h:134-135` (`RoomList`, `DoorList`), `HitBox.h:89,100` (`ActorsHit` keys, `OwningAbility`), `MyCharacter.h:263,270`, `MyPlayerController.h:53-68` (widget refs), `BaseController.h:23`. GC can free what these point to. Use `UPROPERTY` + `TObjectPtr`, or `TWeakObjectPtr` for non-owning refs. |
| `RoomMaster.h` `RoomStateRef` | A raw `FRoomState*` into the `Grid` TMap. Any later `Grid.Add` can reallocate the map and leave it dangling. Key rooms by coordinate instead. |

### The "pawn collision stays off" bug (old ability that briefly disables collision)

It's `GA_Tat` (via `Tat_Montage`), plus the Kicker enemy's `KickerKick_Montage`. The chain:
- `ANS_ApplyEffect` NotifyBegin broadcasts `notify.effect.apply`.
- Whichever abilities are listening at that moment apply `GE_NoPawnBlock`, and each stores the handle.
- The GE grants `status.nopawnblock`, and `AMyCharacter::PawnBlockTagChanged` sets the capsule's Pawn channel to Ignore or Block.
- NotifyEnd broadcasts `notify.effect.remove`, and each listening ability removes all of its stored effects.

Why it's fragile:
1. The pairing of begin and end runs through broadcast events to "whatever ability is listening". Combo-cancels and montage blend-outs can deliver the begin and the end to different abilities, or deliver one when nobody is listening.
2. Three writers fight over the same capsule setting: the constructor (`MyCharacter.cpp:115`, defaults to Ignore), `OnMovementModeChanged` (`:982/:991`, which sets Block on landing and Ignore when falling, regardless of the tag) and the tag callback (`:631`). The final state is whichever writer ran last.
3. Turning Pawn blocking back on while two capsules overlap makes character movement push them apart, which can shove a capsule into or under geometry.

**Fix:**
- A single `RefreshPawnCollision()` derives the setting from (tag count, movement mode).
- `ANS_ApplyEffect` applies and removes its own GE, keyed per notify instance (`FAnimNotifyEventReference`), with the notify's duration as a safety cap.
- Re-enabling waits until the capsule no longer overlaps another pawn.
- **First step:** reproduce it in 5.8 while watching tag counts and active GEs through the MCP `AbilitySystemInspector`.

## Phase 3: the data-driven ability system on modern GAS

Keep the design: an ability is a montage list plus effect containers plus anim-notify hitboxes, and items grant effects and abilities. That maps cleanly onto GAS. Replace the plumbing:

| Today | Modern |
|---|---|
| Legacy action mappings, the BP controller, `Tick` polling 8 keys, and the `EInput` enum with +10/+20 modifier math | Enhanced Input: an IMC plus InputActions. An input-config data asset maps InputAction → InputTag, and each granted spec carries its input tag (`GetDynamicSpecSourceTags`). The Super and Ultra modifiers become tags, and the variants select through Required/Blocked activation tags. |
| Double-tap dash computed in `Tick` | A custom `UInputTrigger` for a directional double tap |
| `CanUseOnAir`/`CanUseOnGround` plus Block/Unblock in `OnMovementModeChanged` | A `status.airborne` tag with ActivationRequired/Blocked tags |
| `EventName` abilities (`dash`, `health75`...) | `AbilityTriggers` (GameplayEvent); health thresholds come from the attribute-change delegate |
| Combo tags juggled inside `CanActivateAbility` | A `combo.cancancel` window granted on hit connect or by an `ANS_ComboWindow`, plus `CancelAbilitiesWithTag`. The `ComboStart` section is chosen in `ActivateAbility`. |
| `OnGetHitByEffect` reads asset tags (`data.hitstun`/`knockback`/`launch`/`camshake`/`noapply`) and does the side effects by hand | Sound, particles and camera shake become GameplayCues that carry the hit result. Hitstun, knockback and launch become a passive HitReact ability triggered by `event.hit` with SetByCaller magnitudes. The `data.noapply` hack goes away. |
| Hitbox: `ANS_Hitbox` → event → ability spawns `AHitBox` | Keep the flow, but make it an AbilityTask that owns the overlap shapes. Settings travel as an `FInstancedStruct` payload, not a `NewObject`. Effects are applied with `ApplyGameplayEffectSpecToTarget` and real target data. |
| Stats set in `BeginPlay`, ~40 `RequestGameplayTag(TEXT("..."))` calls | Init from a GE/DataTable, an `IncomingDamage` meta attribute, `PreAttributeChange` clamps, and native tags via `UE_DEFINE_GAMEPLAY_TAG` |
| `UPawnSensingComponent` | AIPerception (sight). Keep the BT/EQS assets until the enemies move to data patterns (`../Ass/Docs/Plan.md`, Step 7). |
| Buff UI metadata (name, description, color, icon) lived in Blueprint subclasses of the GE UI data (`IconFire`, `IconDefense`); since 5.3 that's a GE component, so Phase 2 copied the values into each effect | A `UBuffUIDataAsset` (primary data asset) per buff as the single source of truth: `DA_BuffUI_Fire`, `DA_BuffUI_StunImmune` with the exact current values. Description becomes `FText`, ready for a future mouse-over tooltip. Each GE's UI component references its data asset instead of holding a copy, and `WBP_DurationBar` reads through it. Verify the flame and shield bars in game. Keep `IconFire`/`IconDefense` until parity is confirmed. |

## Phase 4: the level generator and PCG

**What PCG is for here.** The layout is graph logic: a right-biased random walk, a doored miniboss room roughly every 5 rooms, a treasure branch and a boss at the end. PCG works on spatial points and splines, and C++ needs the room graph anyway for doors, RoomMasters and loot. So the layout stays in C++, rewritten. PCG takes the spatial dressing:
- walls and doors, built with PCG shape grammar (`Subdivide Segment` ships in 5.8) along each room edge, as `[Wall]*` or `[Wall]* Door [Wall]*`
- prop scatter, seeded from the run seed
- optionally, enemy spawn points by difficulty

The steps:

1. A `ULevelLayoutGenerator`, with no world dependency: params plus seed in, an `FLevelLayout` out (`TMap<FIntPoint, FRoomPlan>` plus connections). It picks among free neighbors and backtracks, which fixes the overlap bug. It's covered by automation tests.
2. A room catalogue:
   - Register `URoomDataAsset` as a primary asset type in the Asset Manager, so the assets cook without hard references.
   - Change `LevelAddress` to `TSoftObjectPtr<UWorld>`.
3. C++ streaming with `ULevelStreamingDynamic::LoadLevelInstanceBySoftObjectPtr`, which replaces the BP `OnBPCreateLevelByName`. A loading gate (pause plus a loading widget, with a timeout) replaces time dilation 0.
4. Run state moves into a `URunSubsystem` (UWorldSubsystem). RoomMasters register through their streaming level instead of their world position, which removes the ordering race.
5. ~~A PCG graph builds walls and doors at runtime.~~ Changed (your call): walls stay in C++, and PCG scatters seeded props along the walls instead (Phase 4 status, step 6). The wall cutaway moves to Phase 6.
6. Keep the 39 hand-made room maps. The persistent level stays non-World-Partition.

## Phase 5: make the game loop work

1. The loop: main menu → run → rooms → doored miniboss → treasure (since 2026-12-24 it holds the key to the boss's door, #37) → boss → next floor (difficulty +1), and death → game over → new run.
2. Keyboard and gamepad both work.
   - **TODO, play-test:** no control after the level-clear flag. You fixed this in 2020 (`OnLevelWin` disables the character's input). Phase 3 broke it by moving input to the controller's Enhanced Input bindings, which the character's `DisableInput` doesn't reach. **Fixed 2026-10-10:** the controller ignores move, dash and ability presses once `bHasControl` is off (after the flag, or after death). An MCP check moved the player 0 units after the flag, and the ability regression is unchanged. Confirm in a real play-test.
3. Package a Win64 build and smoke-test it.

## Phase 6: the camera

After the migration and the code fixes (Phases 3 to 5). Every tester called the camera the worst part of the game: it moves too much. Your 2020 attempts (May to June: lerped position from the player's place in the room, rotation targets, ease-in-out, wall clamps, offset acceleration) made it worse, not better.

- `ARoomCameraPawn` (`Source/MyGame/Level/RoomCameraPawn.*`, `BP_RoomCameraPawn`) is about 290 lines with ~20 tuning knobs (lerp speed, rotation speed and offset, X/Y ratios, a FoV range, 4 wall clamps, offset acceleration) and two follow functions (`FollowPlayer`, `FollowPlayer2`).
- Plan: first measure what the camera does. Record its position, rotation and FoV per frame during scripted test runs (walking across a room, combat back and forth, dashes, room transitions), and plot how far and how often it moves relative to the player. Then rebuild it from beat 'em up conventions:
  - mostly fixed per room, with a dead zone so small moves and attack lunges don't move it;
  - critically damped smoothing (no overshoot);
  - no rotation during play, or very little;
  - framing that keeps the player and the enemies in view instead of chasing the player.
  Candidates are UE's camera modifiers or a slimmed-down pawn; pick whichever is simpler.
- Compare old and new with the same recorded runs (numbers first, then short clips) and let you pick by feel; play testing decides, not the metrics.
- **Wall cutaway (moved from Phase 4):** `ALevelBuilder::HideWall` rebuilds the wall between the camera and the player 50 cm tall whenever the player changes room. Replace it with a camera-facing material fade (dithered opacity near the camera-to-player line), designed together with the new camera.

## Phase 7: optional

- **Lighting overhaul (after parity is confirmed):** the current lights are prototypes. Any change moves the look away from the 2020 video, which is still the reference for parity checks, so it waits until parity is done.
  1. **Fully dynamic lighting.** Rooms are assembled at runtime and the main lights are already Movable, so baking adds work (per-machine bakes, re-saved maps) for almost no gain. Set `r.AllowStaticLighting=False` and make the room lights Movable. That removes `*_BuiltData`, Lightmass and the importance volume.
  2. **An explicit mood.** Drive the blue with the height fog color and post-process grading directly. Give the sky light a fixed sky cubemap, or use real-time capture, instead of capturing a sky sphere the camera never sees. Use one sun plus the sky light, and fold the fill light (`LightSource3`) into the sky light. Remove the deprecated `AtmosphericFog`, with your OK.
  3. **Lumen as a high-settings option.** It adds bounce light, light from emissive effects (Fire Hands, pickups) and sky occlusion. It needs a DX12/SM6 GPU and costs several ms per frame. The look must still hold with GI off (`r.DynamicGlobalIlluminationMethod=0`) for low-end PCs and handhelds. Compare captures of the same room both ways, plus GPU frame times, and pick by eye.
- **Keyboard button icons (done 2026-10-21):** the HUD's ability buttons show the keyboard keys while you play on keyboard and the gamepad pictures while you play on a pad, switching on the last key, button or stick you used (a plugged-in pad wins at the start). The keys come from `IMC_Default`, so rebinding shows: ← punch, ↑ kick, → cast, Space, WASD, "WASD ×2" for the dash, "Shift + ↑" for supers.
  - `WBP_ActionButton` now has a C++ parent, `UActionButtonWidget`; its hotkey switcher is named `HotkeySwitcher`, and its text slot (unused since 2020) shows the keys. The button's slot stays the Blueprint's `ButtonInput` (moving it to C++ would have deleted the nodes that use it); the C++ reads it by name.
  - `AMyPlayerController::InputKey` tracks the device; `GetKeyboardText(Slot)` builds the labels. The loop suite checks both devices (`hud_hotkeys`).
- **Generated ability icons (long-term TODO):** render each ability's icon automatically instead of drawing it by hand: a test map plays the ability's montage on the character, a scripted capture writes a render target, and the result becomes the icon texture the book cover and HUD slot use. You planned this in 2020 but never built it. `GA_PunchRun` is the first one that needs it.
- **Frame-rate dependent moves (done 2026-10-14):** the `framerate` suite found them; the multi-hit moves now land the same hits at 17, 50 and 150 ms frames. Five causes, each fixed where it lived:
  - **Hit windows** (`AHitBox::BeginWindow`): an attack's hand or foot sphere only counted at frame boundaries, and punch windows last 48–62 ms, so at low frame rates a window could pass between two frames. A window from a montage's `ANS_Hitbox` is now tested every 1/60 s of animation time: the bone is posed from the montage's animation data at that exact time (the mesh's own pose is a frame behind its montage), placed where the character was at that moment, and each target is tested where it was then too. Projectiles keep their overlap events.
  - **Hit pause** (`AMyCharacter::OnHitPause`): the attacker's freeze started at the end of the frame and ended on a timer, so each hit added up to a frame. It now runs from the hit's own time for exactly its duration; each frame's time dilation is the pause's share of that frame.
  - **Spin** (`ANS_RotateChar`): the Tatsumaki's spin added `speed × frame` per tick, so its angle drifted. It now follows the notify's elapsed animation time.
  - **Curve movement** (`AMyCharacter::ApplyRootSpeedCurve`, replacing `ABP_CharAnim`'s `ApplyCurves`): moves with a `RootSpeedX` curve (Tatsumaki, Run Punch) set the velocity once per frame, and the movement braked it until the next frame, so they went shorter at low frame rates. The curve now drives a root motion source each frame, averaged over the animation time that frame plays. It keeps the speeds the curves were tuned with at 60 fps (the velocity after one frame of braking), so Run Punch still travels its 50 cm.
  - **The test itself:** a scenario now reads its outcome once the move has ended, not at a fixed time (input reaches the game on frame boundaries, so a move starts up to two frames later at long frames).
  - The old Blueprint notify `ANS_HitboxBP` still sends a payload-less `notify.hit.end`; the hitbox task ignores it (the C++ notify sends the real one).
- **Floor progression design (TODO, your call):** after the boss, the same map regenerates with `LevelDifficulty` + 1. Each floor's walk is one room longer, so later floors reach tier 2 (floor 2) and tier 3 (floor 4) rooms and get more doored miniboss rooms. Nothing else changes: the boss is always `RoomBoss01`, enemy stats and loot tables don't scale, and there's no final floor or ending. To decide: enemy scaling per floor, more bosses or floor themes, an end condition, and whether walks should keep growing without limit.
- **Enemy AI as data (dropped: AI on StateTree):** the user dropped the StateTree move on 2026-11-15. The enemies move from Behavior Trees to data patterns like Terra Arcana's, in Step 7 of the Ability Strategy System plan (`../Ass/Docs/Plan.md`, decision 3), when the user starts it.
- Asset audit, with **no deletions without your OK**. For each test-named asset, list its referencers from the asset registry and say whether a live path reaches it (a map, a character's `Abilities`, a `DA_Learn*`, a loot table). Candidates: ThirdPersonCPP, BSPtest, `GA_Test*` (it may be the real punch; the Ass plan records the user's OK to remove `GA_Test`, `GA_Test2` and `GA_VoadoraOld` when it starts, and to keep both `GA_DamageEnemy1`), `RT_*`, `ChildActorTest`/`ParentActorTest`, AdvancedLocomotionV4.

## Decisions

1. Git LFS before the resave: **yes**.
2. Cascade → Niagara: **yes**, with visual parity checked (see Phase 1).
3. Deleting assets: **not yet**; do the audit first, then decide one by one.
