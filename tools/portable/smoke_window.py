"""[designed: owner, 2026-11-03, T169] The new window (goal2.ui) offscreen, for the packaged smoke (tools/portable/smoke.py):
its first start on an empty per-user folder shows S01, imports a stand-in for the player's data folder through S01 and
shows S02 Start; then a new career (Holland, 1992; the native new game, T328) plays its first round from the desk's *play next game*
(the engine's worker under GOAL2_ENGINE_PYTHON, the results, then back to the desk with the round published; T170bc,
T333). The assistant fills the two extra squad places. The smoke checks a named pre-match mark and team and individual
tactics from the paused bench before switching to quick playback (T368, T374, T375).

    python smoke_window.py --cache DIR --at DIR --out FILE [--expect-root DIR]

The stand-in data folder is made in --at from the new window's file (data_setup.WINDOW_MANIFEST: GOAL.DAT) found in
--cache, outside the build; the per-user folder is a fresh one in --at too, so the
player's own is never touched. With --expect-root, goal2 must be imported from DIR's `python/` and the worker must be
DIR's PyPy: the packaged run may not reach the source tree. The exit status is 1 when a step fails.
"""
import argparse
import json
import os
import platform
import shutil
import sys
import time
from pathlib import Path


def answer_live_stop(window, pitch, key):
    """[designed: #636] Smoke the real offered UI, with no queued player pair."""
    from PySide6.QtCore import Qt
    from goal2.game.eligibility import info
    current = window.current()
    if current is pitch:
        box = pitch.stop_box
        if not box.open:
            return False
        key(Qt.Key.Key_Escape if box.timed else Qt.Key.Key_N if box.answers else Qt.Key.Key_Return)
        return True
    if type(current).__name__ != "BenchScreen":
        return False
    if current.pending:
        return True
    answer = current.answer
    available = lambda w: info(answer.record(w))["available"]
    if any(answer.position(w) == 0 and available(w) for w in answer.eleven):
        key(Qt.Key.Key_Escape)
        return True
    # A keeper's forced menu cannot be ignored. Use actual UI selections/R,
    # retaining the incoming played role and the original availability checks.
    keepers = [w for w in answer.bench if answer.position(w) == 0 and available(w)]
    if answer.takes_substitutions and answer.left and keepers:
        outgoing = next((w for w in answer.eleven if answer.position(w) == 0
                         and not answer.record(w)[16] & 0x20), None)
        outgoing = outgoing if outgoing is not None else next(w for w in answer.eleven if available(w))
        target = keepers[0] if answer.first is not None else outgoing
        action = Qt.Key.Key_Return
    else:
        target = next(w for w in answer.eleven if available(w))
        action = Qt.Key.Key_R
    words = answer.words()
    for _ in range(len(words) + 1):
        if window.current() is not current:
            raise RuntimeError("smoke bench changed during cursor movement")
        if current.current() == target:
            break
        key(Qt.Key.Key_Down if words.index(target) > current.row else Qt.Key.Key_Up)
    else:
        raise RuntimeError("smoke bench cursor did not reach its player")
    if action == Qt.Key.Key_R:
        for _ in range(14):
            if answer.position(target) == 0:
                break
            key(action)
        else:
            raise RuntimeError("smoke could not select an emergency keeper")
        key(Qt.Key.Key_Escape)
    else:
        key(action)
    return True

def check_prematch_marking(window, app, flow, key):
    """[designed: T375] Verify the full squad and marking from the held Squad screen."""
    from PySide6.QtCore import Qt
    from goal2.game import roles
    from goal2.ui.s08_squad import SquadScreen
    from goal2.ui.s09_player_tactics import LINES, PlayerTacticsScreen
    from goal2.ui.s10_team_tactics import LINES as TEAM_LINES, TeamTacticsScreen
    from goal2.ui.s15_match_menu import MenuScreen
    from goal2.ui.squad_card import full_name

    def marked(opponent, protected=False):
        """[designed: owner playtest, 2026-12-20] The card's mark row: the opponent's name and role code, ` P` when chosen."""
        codes, _ = roles.tables(flow.model.state)
        return f"{full_name(flow.model, opponent)} ({codes[flow.model.snapshot.record(opponent)[6]]})" + (" P" if protected else "")

    def settle():
        deadline = time.monotonic() + 120
        while flow.controller.pending and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.005)
        return flow.controller.status == "ready"

    key(Qt.Key.Key_T, "t")
    editor = window.current()
    if not isinstance(editor, TeamTacticsScreen):
        return {"pass": False, "screen": type(editor).__name__}
    if not flow.model.team_tactics & 0x80:
        editor.choose(next(i for i, (_, element) in enumerate(TEAM_LINES) if element == 8))
        key(Qt.Key.Key_Return)
        if not settle() or not flow.model.team_tactics & 0x80:
            return {"pass": False, "team_marking": flow.controller.status}
    key(Qt.Key.Key_Escape)
    key(Qt.Key.Key_Space)
    squad = window.current()
    view = flow.model.snapshot
    if (not isinstance(squad, SquadScreen) or len(view.extras) != 2 or squad.capacity() != 22
            or tuple(row["id"] for row in squad.rows()[20:]) != view.extras):
        return {"pass": False, "screen": type(squad).__name__, "selected_extras": len(view.extras)}
    for index, word in enumerate(view.eleven):
        if view.can_mark(word) and view.marking_word(word):
            break
    else:
        return {"pass": False, "reason": "no automatic marking assignment"}
    for _ in range(index):
        key(Qt.Key.Key_Down)
    if squad.card.card["mark"] != marked(view.marking_word(word)):
        return {"pass": False, "reason": "the squad card did not show the current opponent"}
    key(Qt.Key.Key_M, "m")
    editor = window.current()
    if not isinstance(editor, PlayerTacticsScreen) or editor.line != len(LINES):
        return {"pass": False, "screen": type(editor).__name__}
    key(Qt.Key.Key_Return)
    if not settle() or flow.model.snapshot.marking_goal(word) != 0:
        return {"pass": False, "reason": "zone marking was not confirmed"}
    target = flow.model.snapshot.marking_targets[0]
    key(Qt.Key.Key_Return)
    if not settle() or flow.model.snapshot.marking_goal(word) != target:
        return {"pass": False, "reason": "the named mark was not confirmed"}
    key(Qt.Key.Key_Escape)
    passed = window.current() is squad and squad.card.card["mark"] == marked(target, True)
    key(Qt.Key.Key_Escape)
    # Space on the menu highlights Players, as any option chosen by its key does (Screen.activate), and the highlight
    # stays there when the squad closes. The journey goes on with play, the way a player reaches it: down to it.
    menu = window.current()
    if isinstance(menu, MenuScreen):
        for _ in range(len(menu.options)):
            if menu.highlighted() is menu.play:
                break
            key(Qt.Key.Key_Down)
    reached = isinstance(menu, MenuScreen) and menu.highlighted() is menu.play
    return {"pass": passed and reached, "squad_count": 22, "marked_player": target,
            **({} if reached else {"then": type(menu).__name__})}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--at", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expect-root", type=Path)
    parser.add_argument("--limit", type=float, default=1800, help="seconds the match may take")
    args = parser.parse_args(argv)
    window_started = time.monotonic()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import goal2
    from goal2.desktop import data_setup
    from goal2.game.engine_python import engine_python
    where = Path(goal2.__file__).resolve()
    result = {"ui_python": f"{platform.python_implementation()} {platform.python_version()}",
              "ui_executable": sys.executable, "goal2": str(where), "steps": {}}
    steps = result["steps"]

    def done(code):
        result["pass"] = code == 0
        args.out.write_text(json.dumps(result, indent=1) + "\n")
        return code

    if args.expect_root is not None:
        root = args.expect_root.resolve()
        steps["from_the_build"] = {"pass": root / "python" in where.parents
                                   and Path(engine_python()).resolve() == root / "pypy" / "pypyw.exe",
                                   "engine_python": engine_python()}
        if not steps["from_the_build"]["pass"]:
            return done(1)

    at = args.at.resolve()
    offered, user = at / "offered data ä", at / "user root ä"
    offered.mkdir(parents=True)
    for name, _ in data_setup.WINDOW_MANIFEST:
        shutil.copyfile(args.cache / name, offered / name)

    from PySide6.QtWidgets import QApplication
    from goal2.ui import theme
    from goal2.ui.s01_import import ImportScreen
    from goal2.ui.s02_start import StartScreen
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from goal2.ui.window import Window
    app = QApplication.instance() or QApplication(sys.argv[:1])
    theme.install(app)
    target = data_setup.paths(user)
    window = Window(target, choose=lambda: str(offered))
    window.show()
    app.processEvents()

    # S01 on the first start, its import, then S02
    window.start()
    app.processEvents()
    first = type(window.current()).__name__
    startup_s = round(time.monotonic() - window_started, 2)
    imported = window.current().choose_and_import() if isinstance(window.current(), ImportScreen) else False
    app.processEvents()
    steps["s01_import_then_s02"] = {"pass": first == "ImportScreen" and imported
                                    and isinstance(window.current(), StartScreen)
                                    and data_setup.complete(target.data, data_setup.WINDOW_MANIFEST, data_setup.WINDOW_OPTIONAL),
                                    "first": first, "imported": imported, "then": type(window.current()).__name__,
                                    "data": sorted(p.name for p in target.data.iterdir()) if target.data.is_dir() else []}
    result["window_startup_s"] = startup_s
    if not steps["s01_import_then_s02"]["pass"]:
        return done(1)

    def key(k, text=""):
        window.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier, text))
        app.processEvents()

    # [designed: #1145] Start Holland's career through the packaged window, including the country preparation.
    from goal2.ui.s03_new_game import NewGameScreen
    from goal2.ui.s04_country import CountryScreen
    from goal2.ui.native_desk import NativeDeskScreen
    from goal2.ui.native_match_day import NativeMatchOpening
    from goal2.ui.s05_bulletin import BulletinScreen
    from goal2.ui.native_pitch import NativePitchScreen
    from goal2.ui.native_review import NativeReviewScreen
    from goal2.ui.native_half_time import NativeBenchStopScreen
    from goal2.ui.native_pause import NativePauseScreen, NativePauseTacticsScreen
    from goal2.ui.native_player_tactics import NativePlayerTacticsScreen
    from goal2.ui.native_squad import NativeSquadScreen
    from goal2.ui.s14_round import RoundScreen
    from goal2.ui.s15_match_menu import MenuScreen
    from goal2.ui.s16_choose import ChooseScreen
    from goal2.ui.s20_board import BoardScreen
    key(Qt.Key.Key_N, "n")
    setup = window.current()
    if not isinstance(setup, NewGameScreen):
        steps["new_career"] = {"pass": False, "screen": type(setup).__name__}
        return done(1)
    key(Qt.Key.Key_Tab)
    for digit in "1992":
        key(ord(digit), digit)
    key(Qt.Key.Key_Tab)
    key(Qt.Key.Key_Return)
    showing_progress = setup.progress.isVisible()
    setup.wait()
    country = window.current()
    if not isinstance(country, CountryScreen):
        steps["new_career"] = {"pass": False, "screen": type(country).__name__, "progress": showing_progress}
        return done(1)
    key(Qt.Key.Key_Down)
    key(Qt.Key.Key_Down)
    if country.chosen() != (20, "Holland"):
        steps["new_career"] = {"pass": False, "country": country.chosen(), "progress": showing_progress}
        return done(1)
    key(Qt.Key.Key_Return)
    for letter in "K Ees":
        key(ord(letter.upper()), letter)
    key(Qt.Key.Key_Return)
    country.wait()
    bulletin = window.current()
    page_count = len(bulletin.pages) if isinstance(bulletin, BulletinScreen) else 0
    for _ in range(page_count):
        key(Qt.Key.Key_Return)
    desk = window.current()
    capacity = desk.model.campaign.squad_capacity if isinstance(desk, NativeDeskScreen) else None
    steps["new_career"] = {"pass": showing_progress and capacity == 22 and page_count > 0,
                           "progress": showing_progress, "squad_capacity": capacity, "welcome_pages": page_count}
    if not steps["new_career"]["pass"]:
        return done(1)
    if not isinstance(desk, NativeDeskScreen):
        steps["match"] = {"pass": False, "not_started": type(desk).__name__}
        return done(1)
    key(Qt.Key.Key_Space)
    squad = window.current()
    if not isinstance(squad, NativeSquadScreen):
        steps["assistant"] = {"pass": False, "screen": type(squad).__name__}
        return done(1)
    key(Qt.Key.Key_A, "a")
    deadline = time.monotonic() + 180
    while squad._assistant_token is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.005)
    extras = desk.model.campaign.extra_squad
    steps["assistant"] = {"pass": len(extras) == 2 and all(extras) and squad._assistant_token is None,
                         "filled_places": sum(word is not None for word in extras)}
    if not steps["assistant"]["pass"]:
        window.leave()
        return done(1)
    key(Qt.Key.Key_Escape)
    started = time.monotonic()
    option = next(o for o in desk.options if o.enter == "Play next game")
    desk.highlight(desk.options.index(option))
    key(Qt.Key.Key_Return)
    if not isinstance(window.current(), NativeMatchOpening):
        steps["match"] = {"pass": False, "not_started": type(window.current()).__name__}
        return done(1)
    day = desk.native_round
    expected_engine = "rust" if os.environ.get("GOAL2_RUST_LIBRARY") else "pypy"
    match_engine = None
    revision = desk.model.campaign.revision
    # Holland's first game is a friendly the manager watches: the round's results (Enter), the match menu (Enter), the
    # captain (C, the computer's), a live pause and tactic edit, then quick play and the boards back to the desk.
    quick = None
    paused = None
    goal = None
    while window.current() is not desk and time.monotonic() - started < args.limit:
        app.processEvents()
        current = window.current()
        if day.phase == "failed":
            break
        if isinstance(current, NativePitchScreen):
            match_engine = (day.native.shared.engine.ready or {}).get("season_match_engine", "pypy")
            if answer_live_stop(window, current, key):
                pass
            elif quick is not current and day.phase == "playing":
                if steps.get("paused_player_tactic", {}).get("pass"):
                    quick = current
                    current.quick_result()
                elif current.controller.display.frame is not None and current.pitch.painted:
                    result.setdefault("play_next_to_first_frame_s", round(time.monotonic() - started, 2))
                    if not current.controller.driver.pause_requests:
                        key(Qt.Key.Key_Escape)
        elif isinstance(current, ChooseScreen):
            key(Qt.Key.Key_C, "c")
        elif isinstance(current, NativePauseScreen) and paused is None and current.phase == "ready":
            paused = current.driver.waiting
            key(Qt.Key.Key_Escape)
            if not isinstance(window.current(), MenuScreen):
                steps["paused_team_tactic"] = {"pass": False, "screen": type(window.current()).__name__}
                break
            key(Qt.Key.Key_T, "t")
            team_editor = window.current()
            if not isinstance(team_editor, NativePauseTacticsScreen):
                steps["paused_team_tactic"] = {"pass": False, "screen": type(team_editor).__name__}
                break
            key(Qt.Key.Key_Return)
        elif isinstance(current, NativePauseTacticsScreen) and not current.pending:
            bench = current.pause
            edited = bench.driver.waiting
            before, after = paused["event"], edited["event"]
            passed = (len(current.answer.words()) == 22 and edited["decision"] > paused["decision"]
                      and after["data"].get("edited") is True
                      and after["data"]["tactics"] != before["data"]["tactics"])
            steps["paused_team_tactic"] = {"pass": passed, "decision": edited["decision"]}
            if not passed:
                break
            key(Qt.Key.Key_Escape)
            key(Qt.Key.Key_Space)
            paused = edited
            if window.current() is not bench:
                break
            key(Qt.Key.Key_T, "t")
            editor = window.current()
            if not isinstance(editor, NativePlayerTacticsScreen):
                steps["paused_player_tactic"] = {"pass": False, "screen": type(editor).__name__}
                break
            key(Qt.Key.Key_Return)
            goal = editor.goal
            if goal is None:
                steps["paused_player_tactic"] = {"pass": False, "message": editor.message}
                break
        elif isinstance(current, NativePlayerTacticsScreen) and not current.pending:
            bench = current.parent_bench
            edited = bench.driver.waiting
            before, after = paused["event"], edited["event"]
            element, desired = goal
            byte = bench.snapshot.record(current.word)[15]
            actual = bool(byte & (1 << (element - 1))) if byte & (1 << (element + 3)) else None
            same_pause = (after["minute"], after["score"]) == (before["minute"], before["score"])
            same_latch = after["data"]["request_substitution"] is before["data"]["request_substitution"]
            passed = (edited["decision"] > paused["decision"] and after["data"].get("edited") is True
                      and after["data"]["context"] == "pause" and same_pause and same_latch and actual is desired)
            steps["paused_player_tactic"] = {"pass": passed, "minute": after["minute"],
                                             "decision": edited["decision"], "desired": desired, "actual": actual}
            if not passed:
                break
            key(Qt.Key.Key_Escape)
        elif isinstance(current, NativeBenchStopScreen):
            if current.phase == "ready":
                key(Qt.Key.Key_Space)
        elif isinstance(current, BoardScreen):
            # [T379, T384] the half-time board opens over the match menu: a key passes it, and a summary question gets N;
            # [T401] after the final whistle the board, then the menu's exit
            key(Qt.Key.Key_N, "n") if current.save_summary else key(Qt.Key.Key_Return)
        elif type(current).__name__ == "NativeTournamentScreen":   # [T401] the group's table after a competitive match
            key(Qt.Key.Key_Return)
        elif isinstance(current, NativeReviewScreen):   # a stop of the match
            if current.phase == "ready":
                key(Qt.Key.Key_Return)
        elif isinstance(current, MenuScreen) and current.phase == "before" and "prematch_marking" not in steps:
            steps["prematch_marking"] = check_prematch_marking(window, app, day.prematch, key)
            if not steps["prematch_marking"]["pass"]:
                break
        elif type(current).__name__ == "SquadScreen" and day.phase == "prematch":
            # The journey never stays on the held pre-match squad: fail here with the reason instead of waiting out the limit.
            steps["prematch_marking"] = {"pass": False, "reason": "left on the held pre-match squad"}
            break
        elif isinstance(current, (RoundScreen, MenuScreen, BulletinScreen)) and not getattr(current, "arriving", False):
            key(Qt.Key.Key_Return)
        elif type(current).__name__ == "BenchScreen":
            answer_live_stop(window, current, key)
        time.sleep(.005)
    wall = round(time.monotonic() - started, 1)
    worker = engine_python()
    steps["match"] = {"pass": window.current() is desk and day.phase != "failed" and desk.model.campaign.revision == revision + 1
                      and match_engine == expected_engine
                      and bool(steps.get("prematch_marking", {}).get("pass"))
                      and bool(steps.get("paused_player_tactic", {}).get("pass"))
                      and (args.expect_root is None
                           or Path(worker).resolve() == args.expect_root.resolve() / "pypy" / "pypyw.exe"),
                      "worker": worker, "match_engine": match_engine, "match_wall_s": wall, "revision": desk.model.campaign.revision,
                      "phase": day.phase, "then": type(window.current()).__name__}
    window.leave()
    app.processEvents()
    return done(0 if steps["match"]["pass"] else 1)

if __name__ == "__main__":
    sys.exit(main())
