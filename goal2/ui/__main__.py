"""`python -m goal2.ui`: the new window (docs/ui.md).

[designed: T162, #536; T163, #537] It opens S01 while the data folder lacks a file the new window needs, otherwise S02
Start. The portable build's launcher and default stay today's window (goal2/desktop) until T169 switches over.
[designed: T329, #509; T333] It opens the native window (`Window.start`): its files are GOAL.DAT alone
(data_setup.WINDOW_MANIFEST), its new career is the native new game (T328) and S02 opens native saves.

    python -m goal2.ui [--data-root DIR] [--import FOLDER]
    QT_QPA_PLATFORM=offscreen python -m goal2.ui --screenshot DIR

`--data-root` is the per-user goal2 folder (default: data_setup.user_root(); the data is in its `data`).
`--import FOLDER` imports the data files in FOLDER as S01 does (GOAL.HLP too, when the folder has it), then starts.
`--screenshot DIR` writes PNGs at 1440x1080 (the 4:3 page at its own size, `theme.PICTURE`) into DIR and exits: S01, the placeholder
home and S22 always; S02 with two saves, T177's standalone friendly's country choice, S03, S04 on Holland with its twenty
and the name line, S05 with stand-in pages, S06 the manager's desk, T177's extras (S08's pool search, the desk's manager's
name line), S07 team info, S11 fixtures, S12 tournament and S13 history with the new career, and S21's save box, quit
question and save question over the desk (T168), when it finds GOAL.DAT (data_setup.WINDOW_MANIFEST) in the
--data-root's data folder or, in a checkout, in `.cache/`. The careers are native new games (T328), made in a PyPy worker.
It works in a temporary data folder of its own; the help is a stand-in text it writes there and the bulletin pages are
stand-ins labelled so (CLAUDE.md rule 14).
[designed: T333] The match day (S14 to S20) is not on this journey any more: it was played on a copy of the template
career, which the window no longer has, and a native match is a PyPy match of minutes; those screens have their own tests.
"""
from __future__ import annotations

import argparse
import datetime
import shutil
import sys
import tempfile
from pathlib import Path

# A stand-in help text for the pictures: goal2's own words, as code page 437 bytes with CR LF line ends and the DOS
# end-of-file mark, the shape of a help file. [designed: T162]
STAND_IN_HELP = (
    "──── goal2 stand-in help text ────\r\n\r\n"
    "This picture shows the help viewer with a text written by goal2's screenshot\r\n"
    "tool, not the original's help. With your own GOAL.HLP imported, F1 shows the\r\n"
    "original's help here, decoded as code page 437, in the window's VGA font.\r\n\r\n"
    "■ Up and Down scroll a line, PgUp and PgDn a page; the mouse wheel scrolls too.\r\n"
    "■ Esc closes the help and returns to the screen F1 was pressed on.\r\n\r\n"
    + "".join(f"Line {n} of the stand-in text.\r\n" for n in range(1, 31))
).encode("cp437") + b"\x1a"


# Stand-in bulletin pages for the S05 picture, labelled as such: goal2's own words, no news of a career.
# [designed: owner, 2026-11-03, #509]
STAND_IN_PAGES = [
    {"tag": "STAND-IN", "left": {"masthead": "STAND-IN STORY", "lines": ["goal2's screenshot tool wrote this page."]},
     "middle": {"masthead": f"STAND-IN PAGE {n}", "lines": ["NO NEWS OF A CAREER", "The Python route has no bulletins yet."]},
     "right": {"masthead": "STAND-IN STORY", "lines": ["The news arrives with its port (#509)."]}}
    for n in (1, 2)
]


def data_source(data_root=None):
    """A folder holding the window's files (data_setup.WINDOW_MANIFEST: GOAL.DAT), or None: the data root's data, else
    `.cache/`. [designed: T333; it was `career_source`, the template route's files]"""
    from goal2.desktop import data_setup
    candidates = [data_setup.paths(data_root).data]
    candidates.append(Path(__file__).resolve().parents[2] / ".cache")
    for folder in candidates:
        if data_setup.complete(folder, data_setup.WINDOW_MANIFEST):
            return folder
    return None


def screenshots(out: Path, data_root=None) -> list[Path]:
    """PNGs of the new window's screens at 1440x1080, in a temporary data folder of their own."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from goal2.desktop import data_setup
    from goal2.ui import saves, theme
    from goal2.ui.home import HomeScreen
    from goal2.ui.s05_bulletin import BulletinScreen
    from goal2.ui.window import Window

    app = QApplication.instance() or QApplication(sys.argv[:1])
    theme.install(app)
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="goal2-ui-shots-"))
    written = []
    source = data_source(data_root)
    try:
        target = data_setup.paths(tmp / "goal2")
        offered = tmp / "offered"
        offered.mkdir()
        (offered / data_setup.HELP_NAME).write_bytes(STAND_IN_HELP)   # not the released file: refused as wrong
        window = Window(target, choose=lambda: str(offered))
        window.resize(*theme.PICTURE)
        window.show()

        def shot(name):
            for _ in range(3):
                app.processEvents()
            path = out / name
            window.grab().save(str(path))
            written.append(path)

        def key(k, text=""):
            from PySide6.QtGui import QKeyEvent
            from PySide6.QtCore import QEvent
            window.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier, text))
            app.processEvents()

        window.start()
        shot("s01-import-first.png")
        window.current().choose_and_import()
        shot("s01-import.png")
        window.replace_home(HomeScreen(window))
        shot("home.png")
        window.open_help()
        shot("s22-help-missing.png")
        window.pop()
        target.data.mkdir(parents=True, exist_ok=True)
        target.help.write_bytes(STAND_IN_HELP)
        window.open_help()
        shot("s22-help.png")
        window.pop()
        if source is None:
            print("no GOAL.DAT found (data root or .cache/): S02-S13 are not pictured", file=sys.stderr)
        else:
            target.help.unlink()   # the stand-in is not the released GOAL.HLP: the data check would refuse it
            for name, _ in data_setup.WINDOW_MANIFEST:
                shutil.copyfile(source / name, target.data / name)
            now = saves.now()
            for model, name, ago in native_careers(target, ((20, 1992, "K Ees", "Holland after the draw", 0),
                                                            (4, 1990, "D Penev", "Bulgaria, World Cup run", 2))):
                saves.write(model, target.saves, name, saved=now - datetime.timedelta(hours=ago))
            window.start()
            shot("s02-start.png")
            friendly_shot(window, key, shot)
            key(Qt.Key.Key_N, "n")
            shot("s03-new-game.png")
            key(Qt.Key.Key_Return)
            window.current().wait()
            screen = window.current()
            for _ in range(2):   # Denmark, Germany, Holland: the capture t156-005 [T164, #559]
                key(Qt.Key.Key_Down)
            screen.settle()
            key(Qt.Key.Key_Space)
            shot("s04-players.png")
            key(Qt.Key.Key_Escape)
            key(Qt.Key.Key_Return)
            for character in "Kees":
                key(Qt.Key.Key_A, character)
            shot("s04-country.png")
            key(Qt.Key.Key_Return)
            screen.wait()   # [designed: T328] the native new game is made off the UI thread
            app.processEvents()
            career = window.career
            window.replace_home(BulletinScreen(window, STAND_IN_PAGES, lambda: window.open_career(career)))
            shot("s05-bulletin-stand-in.png")
            key(Qt.Key.Key_Return)
            key(Qt.Key.Key_Return)
            shot("s06-desk.png")
            extras_shots(window, key, shot)
            key(Qt.Key.Key_Return)   # the cursor starts on team info [T164]
            window.current().settle()
            shot("s07-team-info.png")
            key(Qt.Key.Key_Escape)
            for name in ("s11-fixtures.png", "s12-tournament.png", "s13-history.png"):
                key(Qt.Key.Key_Down)
                key(Qt.Key.Key_Return)
                shot(name)
                key(Qt.Key.Key_Escape)
            save_quit_shots(window, key, shot)
        window.leave()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return written


def native_careers(target, rows):
    """The native new games of `rows` ((country, start year, manager, save name, hours ago)), made in one PyPy worker as
    S04 makes them, each as a NativeSaveOwner with its save name and age. [designed: T333]"""
    from goal2.desktop.native_save_owner import NativeSaveOwner
    from goal2.game import native_new_game
    from goal2.game.season_publication import SeasonCampaign
    from goal2.ui import s03_new_game
    states = {}
    for country, year, manager, _, _ in rows:
        clock = native_new_game.clock(s03_new_game.start_year(year))
        states[(country, year)] = native_new_game.new_game(target.goal_dat, clock, country, manager)
    return [(NativeSaveOwner(SeasonCampaign.new_career(states[(country, year)])), name, ago)
            for country, year, _, name, ago in rows]


def friendly_shot(window, key, shot):
    """S02's standalone friendly (F): Holland chosen, the opponent highlighted, then Esc twice back to S02; nothing is
    played. [designed: owner, §6 item 18; T177]"""
    from PySide6.QtCore import Qt
    key(Qt.Key.Key_F, "f")
    chooser = window.current()
    while chooser.highlighted_country() != 20:   # Holland, 14th in the world
        key(Qt.Key.Key_Down)
    key(Qt.Key.Key_Return)
    key(Qt.Key.Key_Up)
    shot("s02-friendly.png")
    key(Qt.Key.Key_Escape)
    key(Qt.Key.Key_Escape)


def extras_shots(window, key, shot):
    """The desk's extras: S08's pool search ("van" typed after /) and the manager's name line on the desk, each left
    with Esc, so the career is unchanged and the cursor is back on team info. [designed: owner, §6 item 18; T177]"""
    from PySide6.QtCore import Qt
    desk = window.current()
    key(Qt.Key.Key_Space)
    key(Qt.Key.Key_Slash, "/")
    for character in "van":
        key(Qt.Key.Key_A, character)
    shot("s08-pool-search.png")
    key(Qt.Key.Key_Escape)   # clears the search
    key(Qt.Key.Key_Escape)   # the desk
    desk.highlight(next(i for i, o in enumerate(desk.options) if o.text_label.text() == "manager's name"))
    key(Qt.Key.Key_Return)
    for character in "Rinus Michels":
        key(Qt.Key.Key_A, character)
    shot("s06-rename.png")
    key(Qt.Key.Key_Escape)
    desk.highlight(0)


def save_quit_shots(window, key, shot):
    """S21 over the desk: F7's name box with a name typed (the mockup's), F10's question and the save question that
    follows it with the career unsaved; each cancelled after its picture, so nothing is written. [designed: T168]"""
    from PySide6.QtCore import Qt
    key(Qt.Key.Key_F7)
    for character in "Holland after round 1":
        key(Qt.Key.Key_A, character)
    shot("s21-save.png")
    key(Qt.Key.Key_Escape)
    key(Qt.Key.Key_F10)
    shot("s21-quit.png")
    key(Qt.Key.Key_Y, "y")
    shot("s21-save-question.png")
    key(Qt.Key.Key_Escape)


def import_data(folder, data_root=None) -> int:
    """`--import FOLDER`: the new window's own import (S01's, data_setup.WINDOW_MANIFEST, GOAL.HLP and the template when
    the folder has them, data_setup.WINDOW_OPTIONAL); 0 once imported, else 1 with data_setup's plain words.
    [designed: T163 6a; T329]"""
    from goal2.desktop import data_setup
    target = data_setup.paths(data_root)
    try:
        copied = data_setup.import_folder(folder, target, data_setup.WINDOW_MANIFEST, data_setup.WINDOW_OPTIONAL)
    except data_setup.SetupError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Imported {', '.join(copied) or 'nothing new'} into {target.data}.")
    return 0


def run_window(data_root=None) -> int:
    from PySide6.QtWidgets import QApplication
    from goal2.desktop import data_setup
    from goal2.ui import theme
    from goal2.ui.window import Window
    app = QApplication.instance() or QApplication(sys.argv[:1])
    theme.install(app)
    window = Window(data_setup.paths(data_root))
    window.start()   # [designed: T329, #509] the native window by default
    window.show()
    return app.exec()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m goal2.ui", description="goal2's new window (docs/ui.md)")
    parser.add_argument("--data-root", type=Path, help="the per-user goal2 folder (default: the user's)")
    parser.add_argument("--screenshot", type=Path, metavar="DIR", help="write PNGs of the screens and exit")
    parser.add_argument("--import", dest="folder", type=Path, metavar="FOLDER",
                        help="import the data files in FOLDER (GOAL.HLP too, when it is there), then start")
    args = parser.parse_args(argv)
    if args.screenshot is not None:
        for path in screenshots(args.screenshot, args.data_root):
            print(path)
        return 0
    if args.folder is not None and import_data(args.folder, args.data_root):
        return 1
    return run_window(args.data_root)


if __name__ == "__main__":
    raise SystemExit(main())
