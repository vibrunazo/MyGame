"""Smoke test for the packaged Development build: the `smoke` suite of `unreal-agent test --on packaged`.

`unreal-agent package` builds the game into Saved/Packaged/Windows; this suite (`suite(ctx)`) runs the cooked game
three times through ctx.run_game (its own executable, offscreen, a saved folder of its own) and reads its log:
  menu       the main menu map loads
  run        a seeded run straight into LevelPersistent: the level builds (the Tiles line), every room streams in
             (Tiles ready) and every room's room master registers
  floor2     the same run's second floor (-Floor=2 -Room=boss): it builds, ends in the second boss's room, the three
             enemies he brings stand in its fight rooms (none on the first floor), and the player starts in his room
  key        on both floors the boss's door is locked, its key in the treasure room (AFloorBuilder::LockBossRoom logs it)
  assets     no package missing from the build (a path the cooker couldn't see: SkipPackage / Failed to find)
  clean      no Error / Fatal / Ensure lines (minus known engine noise)
  ai         every enemy is possessed by the game's AI controller (AMyCharacter::PossessedBy logs "has no game AI"
             when a Blueprint's controller is missing, and the enemy just stands there)
The editor's PIE can't catch the "assets" and "ai" cases: it loads anything from disk on demand. The menu-to-run dev
command (the `menu-to-run` suite, also run cooked) checks the menu, the input mode and the keyboard.
"""
import json
import re

NOISE = re.compile(r"Wintab|aqProf|PixGpu|Vtune|UnifiedError|Error test|Error with|FError")


FLOOR_ENEMIES = {"BP_EnemyGunner_C", "BP_EnemyLeaper_C", "BP_EnemyBreaker_C"}  # the second boss's, on his floors (AFloorBuilder::PlaceFloorEnemies logs each)


def suite(ctx):
    """Both runs' logs, each check."""
    menu = ctx.run_game([], until=r"Took .* seconds to LoadMap\(/Game/Maps/MainMenu\)", timeout=120)
    run = ctx.run_game([], args=["/Game/Maps/LevelPersistent", "-Seed=6032"], until=r"Tiles ready: ", timeout=180)
    floor2 = ctx.run_game([], args=["/Game/Maps/LevelPersistent", "-Seed=6032", "-Floor=2", "-Room=boss"],
                          until=r"Moved the player to room|no such room", timeout=180)
    menu_log, run_log, floor2_log = (r.log.read_text(errors="replace") for r in (menu, run, floor2))
    rooms2, grid2 = re.findall(r"Room Level: (\w[\w-]*)", floor2_log), re.search(r"Warning: Tiles: (.*)", floor2_log)
    planned2 = grid2.group(1).count("Coord:") if grid2 else 0
    brought, brought2 = (re.findall(r"Floor enemy: (\w+) in place of", log) for log in (run_log, floor2_log))
    started = re.search(r"Moved the player to room \d+, tile [-\d]+,[-\d]+", floor2_log)  # -Room=boss
    rooms = len(re.findall(r"Room Level:", run_log))
    grid = re.search(r"Warning: Tiles: (.*)", run_log)
    planned = grid.group(1).count("Coord:") if grid else 0
    locks = [re.findall(r"Boss room locked: (\d+) door\(s\), the key is on tile", log) for log in (run_log, floor2_log)]
    missing = sorted({a or b for a, b in re.findall(r"SkipPackage: (\S+)|Failed to find object '([^']+)'", run_log + menu_log + floor2_log)})
    bad = [l for l in (run_log + menu_log + floor2_log).splitlines() if re.search(r"Error:|Fatal|Ensure", l) and not NOISE.search(l)]
    no_ai = sorted(set(re.findall(r"(\S+) has no game AI", run_log + floor2_log)))
    checks = {
        "menu": ("LoadMap(/Game/Maps/MainMenu)" in menu_log, f"menu run: {menu.outcome}"),
        "run": (bool(grid) and "Tiles ready: " in run_log and rooms == planned, f"rooms {rooms}/{planned}, run: {run.outcome}"),
        "floor2": ("Tiles ready: " in floor2_log and len(rooms2) == planned2 and "TileBoss02" in rooms2 and "TileBoss01" not in rooms2
                   and set(brought2) == FLOOR_ENEMIES and not brought and bool(started),
                   f"rooms {len(rooms2)}/{planned2}, boss rooms {[r for r in rooms2 if 'Boss' in r]}, his enemies {brought2} (floor 1: {brought}), "
                   f"started in {started.group(0) if started else 'no room'}, run: {floor2.outcome}"),
        "key": (locks == [["1"], ["1"]], f"doors locked, floor 1 and 2: {locks}"),
        "assets": (not missing, f"missing {missing[:10]}"),
        "clean": (not bad, f"{len(bad)} error lines: {[l[:160] for l in bad[:5]]}"),
        "ai": (not no_ai, f"enemies without AI {no_ai}"),
    }
    for name, (ok, detail) in checks.items():
        print(("  PASS " if ok else "  FAIL ") + name, detail)
    record = {name: {"pass": ok, "detail": detail} for name, (ok, detail) in checks.items()}
    record["logs"] = {"menu": str(menu.log), "run": str(run.log), "floor2": str(floor2.log)}
    (ctx.out / "smoke.json").write_text(json.dumps(record, indent=1))
    problems = [f"{name}: {detail}" for name, (ok, detail) in checks.items() if not ok]
    return {"ok": not problems, "checks": len(checks), "problems": problems, "files": {"smoke.json": None}}
