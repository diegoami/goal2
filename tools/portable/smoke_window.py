"""[designed: owner, 2026-11-03, T169] The new window (goal2.ui) offscreen, for the packaged smoke (tools/portable/smoke.py):
its first start on an empty per-user folder shows S01, imports a stand-in for the player's data folder through S01 and
shows S02 Start; then a new career (Holland, 1992; the native new game, T328) plays its first round from the desk's *play next game*
(the engine's worker under GOAL2_ENGINE_PYTHON, the results, then back to the desk with the round published; T170bc,
T333). It writes what it saw.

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

def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--at", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expect-root", type=Path)
    parser.add_argument("--limit", type=float, default=1800, help="seconds the match may take")
    args = parser.parse_args(argv)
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
    imported = window.current().choose_and_import() if isinstance(window.current(), ImportScreen) else False
    app.processEvents()
    steps["s01_import_then_s02"] = {"pass": first == "ImportScreen" and imported
                                    and isinstance(window.current(), StartScreen)
                                    and data_setup.complete(target.data, data_setup.WINDOW_MANIFEST, data_setup.WINDOW_OPTIONAL),
                                    "first": first, "imported": imported, "then": type(window.current()).__name__,
                                    "data": sorted(p.name for p in target.data.iterdir()) if target.data.is_dir() else []}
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
    from goal2.ui.s14_round import RoundScreen
    from goal2.ui.s15_match_menu import MenuScreen
    from goal2.ui.s16_choose import ChooseScreen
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
    started = time.monotonic()
    option = next(o for o in desk.options if o.enter == "Play next game")
    desk.highlight(desk.options.index(option))
    key(Qt.Key.Key_Return)
    if not isinstance(window.current(), NativeMatchOpening):
        steps["match"] = {"pass": False, "not_started": type(window.current()).__name__}
        return done(1)
    day = desk.native_round
    revision = desk.model.campaign.revision
    # Holland's first game is a friendly the manager watches: the round's results (Enter), the match menu (Enter), the
    # captain (C, the computer's), the pitch (the quick result), the stops (Enter), "Resume round" (Enter), then the boards back to the desk.
    quick = None
    while window.current() is not desk and time.monotonic() - started < args.limit:
        app.processEvents()
        current = window.current()
        if day.phase == "failed":
            break
        if isinstance(current, NativePitchScreen):
            if answer_live_stop(window, current, key):
                pass
            elif quick is not current and day.phase == "playing":
                quick = current
                current.quick_result()
            elif day.phase == "complete":
                key(Qt.Key.Key_Return)
        elif isinstance(current, ChooseScreen):
            key(Qt.Key.Key_C, "c")
        elif isinstance(current, NativeBenchStopScreen):
            if current.phase == "ready":
                key(Qt.Key.Key_Space)
        elif isinstance(current, NativeReviewScreen):   # half-time, extra time, the post-match review
            if current.phase == "ready":
                key(Qt.Key.Key_Return)
        elif isinstance(current, (RoundScreen, MenuScreen, BulletinScreen)) and not getattr(current, "arriving", False):
            key(Qt.Key.Key_Return)
        elif type(current).__name__ == "BenchScreen":
            answer_live_stop(window, current, key)
        time.sleep(.005)
    wall = round(time.monotonic() - started, 1)
    worker = engine_python()
    steps["match"] = {"pass": window.current() is desk and day.phase != "failed" and desk.model.campaign.revision == revision + 1
                      and (args.expect_root is None
                           or Path(worker).resolve() == args.expect_root.resolve() / "pypy" / "pypyw.exe"),
                      "worker": worker, "match_wall_s": wall, "revision": desk.model.campaign.revision,
                      "phase": day.phase, "then": type(window.current()).__name__}
    window.leave()
    app.processEvents()
    return done(0 if steps["match"]["pass"] else 1)

if __name__ == "__main__":
    sys.exit(main())
