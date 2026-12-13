"""[designed: T329, #509] `python -m goal2.ui` opens the native window, and asks for GOAL.DAT alone.

The claim it protects: the new window's launch (`goal2.ui.__main__.run_window`) starts the native window
(`Window.start`), whose first start asks only for GOAL.DAT (`data_setup.WINDOW_MANIFEST`): the E010 half-time template,
a DOSBox snapshot no player can make, is no part of the window's data (T333: it is neither asked for, listed, checked,
copied nor refused when a folder holds it; `WINDOW_OPTIONAL` is GOAL.HLP). (T329 also had S02's F say the friendly needed
the template; T332 ported the friendly to a native new game, owner 2026-12-11, and its test is
goal2/tests/test_native_friendly_t332.py; T333 removed the template mode.)

Most checks run on stand-in files checked against stand-in digests, as test_ui_foundation_t162 does (CLAUDE.md rule 14).
`--import` uses data_setup's own digests, over GOAL.DAT from the git-ignored `.cache/`
(goal2/tests/requires.py).
"""
import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from goal2.tests import requires

requires.require(modules=("PySide6",))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from goal2.desktop import data_setup, fixed_page  # noqa: E402
from goal2.ui import __main__ as entry  # noqa: E402
from goal2.ui import s01_import  # noqa: E402
from goal2.ui.s01_import import ImportScreen  # noqa: E402
from goal2.ui.s02_start import StartScreen  # noqa: E402
from goal2.ui.window import Window  # noqa: E402

CACHE = requires.CACHE
DAT, TEMPLATE, HLP = data_setup.DATA_NAME, data_setup.TEMPLATE_NAME, data_setup.HELP_NAME
STAND_IN = {DAT: b"stand-in data file\n", TEMPLATE: b"stand-in template\n", HLP: b"stand-in help file\n"}
DIGEST = {name: hashlib.sha256(raw).hexdigest() for name, raw in STAND_IN.items()}


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2-t329-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.target = data_setup.Paths(self.tmp / "goal2")
        self.offered = None

    def window(self):
        window = Window(self.target, choose=lambda: self.offered)
        window.resize(fixed_page.WIDTH, fixed_page.HEIGHT)
        window.show()
        self.app.processEvents()
        self.addCleanup(self.close, window)
        window.start()
        self.app.processEvents()
        return window

    def close(self, window):
        window.leave()
        window.deleteLater()
        self.app.processEvents()

    def key(self, window, key):
        QTest.keyClick(window, key)
        self.app.processEvents()

    def folder(self, name, files):
        folder = self.tmp / name
        folder.mkdir(parents=True)
        for file, raw in files.items():
            (folder / file).write_bytes(raw)
        return folder


class StandIns(App):
    """data_setup's digests replaced by the stand-ins': the window's (GOAL.DAT; GOAL.HLP optional)."""

    def setUp(self):
        super().setUp()
        for name, value in (("WINDOW_MANIFEST", ((DAT, DIGEST[DAT]),)),
                            ("WINDOW_OPTIONAL", ((HLP, DIGEST[HLP]),)),
                            ("TEMPLATE_MANIFEST", ((DAT, DIGEST[DAT]), (TEMPLATE, DIGEST[TEMPLATE]))),
                            ("OPTIONAL", ((HLP, DIGEST[HLP]),))):
            patcher = mock.patch.object(data_setup, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def goal_dat_alone(self):
        self.target.data.mkdir(parents=True)
        self.target.goal_dat.write_bytes(STAND_IN[DAT])


class Launch(StandIns):
    def test_python_m_goal2_ui_opens_the_native_window_on_goal_dat_alone(self):
        self.goal_dat_alone()
        made = []
        real = Window.start

        def start(window):
            made.append(window)
            return real(window)
        with mock.patch.object(Window, "start", start), \
                mock.patch.object(QApplication, "exec", return_value=0):
            self.assertEqual(entry.run_window(self.target.root), 0)
        self.assertEqual(len(made), 1, "run_window starts the native window")
        window = made[0]
        self.addCleanup(self.close, window)
        self.assertIsInstance(window.current(), StartScreen, "GOAL.DAT alone is the native window's whole data")


class FirstStart(StandIns):
    def test_s01_asks_for_goal_dat_alone_and_lists_no_template(self):
        window = self.window()
        screen = window.current()
        self.assertIsInstance(screen, ImportScreen)
        self.assertEqual(sorted(screen.result), sorted((DAT, HLP, data_setup.BOOT_NAME)), "no template row")
        self.assertNotIn(TEMPLATE, screen.needed_for)
        self.assertEqual(s01_import.checks(self.target.data)[DAT], "missing")
        offered = self.folder("offered", {DAT: STAND_IN[DAT]})
        checks = s01_import.checks(offered)
        self.assertEqual((checks[DAT], checks[HLP]), ("verified", "absent"))
        self.offered = str(offered)
        self.assertTrue(screen.choose_and_import())
        self.app.processEvents()
        self.assertIsInstance(window.current(), StartScreen)
        self.assertEqual(sorted(p.name for p in self.target.data.iterdir()), [DAT])

    def test_a_template_in_the_offered_folder_is_neither_checked_nor_copied(self):
        """[designed: T333] The template was an optional file of the window until T333: a wrong one refused the
        import, a right one was copied. Neither happens now."""
        window = self.window()
        self.offered = str(self.folder("wrong", {DAT: STAND_IN[DAT], TEMPLATE: b"another file\n"}))
        self.assertTrue(window.current().choose_and_import())
        self.app.processEvents()
        self.assertIsInstance(window.current(), StartScreen)
        self.assertEqual(sorted(p.name for p in self.target.data.iterdir()), [DAT])


@requires.need(files=("GOAL.DAT",))
class RealDigests(App):
    """data_setup's own digests, unpatched, over the player's GOAL.DAT from `.cache/`."""

    def goal_dat_alone(self, folder):
        folder.mkdir(parents=True)
        shutil.copyfile(CACHE / DAT, folder / DAT)
        return folder

    def test_import_flag_takes_goal_dat_alone(self):
        folder = self.goal_dat_alone(self.tmp / "offered")
        with mock.patch.object(entry, "run_window", return_value=0) as run:
            self.assertEqual(entry.main(["--data-root", str(self.target.root), "--import", str(folder)]), 0)
        run.assert_called_once_with(self.target.root)
        self.assertEqual(sorted(p.name for p in self.target.data.iterdir()), [DAT])


if __name__ == "__main__":
    unittest.main()
