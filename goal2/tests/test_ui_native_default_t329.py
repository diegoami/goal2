"""[designed: T329, #509] `python -m goal2.ui` opens the native window, and asks for GOAL.DAT alone.

The claim it protects: the new window's launch (`goal2.ui.__main__.run_window`) starts the native window
(`Window.start_native`, T170bb), whose first start asks only for GOAL.DAT (`data_setup.WINDOW_MANIFEST`): the E010
half-time template, a DOSBox snapshot no player can make, is an optional file there (`WINDOW_OPTIONAL`), taken and
checked when the offered folder has it, for the standalone friendly that still runs on it (#509's gap 3, open). S02's F
without the template says why on S02's message line and opens nothing. The template mode (`Window.start`) still asks for
the template (`TEMPLATE_MANIFEST`): the control.

Most checks run on stand-in files checked against stand-in digests, as test_ui_foundation_t162 does (CLAUDE.md rule 14).
`--import`, the template mode's control and the friendly that opens use data_setup's own digests, over GOAL.DAT and
the template from the git-ignored `.cache/` (goal2/tests/requires.py).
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
from goal2.ui.friendly import FriendlyScreen  # noqa: E402
from goal2.ui.s01_import import ImportScreen  # noqa: E402
from goal2.ui.s02_start import FRIENDLY_NEEDS_TEMPLATE, StartScreen  # noqa: E402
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

    def window(self, native=True):
        window = Window(self.target, choose=lambda: self.offered)
        window.resize(fixed_page.WIDTH, fixed_page.HEIGHT)
        window.show()
        self.app.processEvents()
        self.addCleanup(self.close, window)
        (window.start_native if native else window.start)()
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
    """data_setup's digests replaced by the stand-ins': the window's (GOAL.DAT; GOAL.HLP and the template optional) and
    the template mode's (GOAL.DAT and the template; GOAL.HLP optional)."""

    def setUp(self):
        super().setUp()
        for name, value in (("WINDOW_MANIFEST", ((DAT, DIGEST[DAT]),)),
                            ("WINDOW_OPTIONAL", ((HLP, DIGEST[HLP]), (TEMPLATE, DIGEST[TEMPLATE]))),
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
        real = Window.start_native

        def start_native(window):
            made.append(window)
            return real(window)
        with mock.patch.object(Window, "start_native", start_native), \
                mock.patch.object(QApplication, "exec", return_value=0):
            self.assertEqual(entry.run_window(self.target.root), 0)
        self.assertEqual(len(made), 1, "run_window starts the native window")
        window = made[0]
        self.addCleanup(self.close, window)
        self.assertIsNotNone(window.open_native_save)
        self.assertIsInstance(window.current(), StartScreen, "GOAL.DAT alone is the native window's whole data")


class FirstStart(StandIns):
    def test_s01_asks_for_goal_dat_alone_and_the_template_is_optional(self):
        window = self.window()
        screen = window.current()
        self.assertIsInstance(screen, ImportScreen)
        self.assertEqual(s01_import.checks(self.target.data, *window.manifests())[DAT], "missing")
        offered = self.folder("offered", {DAT: STAND_IN[DAT]})
        checks = s01_import.checks(offered, *window.manifests())
        self.assertEqual((checks[DAT], checks[TEMPLATE], checks[HLP]), ("verified", "absent", "absent"))
        self.assertEqual(screen.needed_for[TEMPLATE], "standalone friendly, optional")
        self.offered = str(offered)
        self.assertTrue(screen.choose_and_import())
        self.app.processEvents()
        self.assertIsInstance(window.current(), StartScreen)
        self.assertEqual(sorted(p.name for p in self.target.data.iterdir()), [DAT])

    def test_the_template_is_copied_when_offered_and_a_wrong_one_refuses(self):
        window = self.window()
        wrong = self.folder("wrong", {DAT: STAND_IN[DAT], TEMPLATE: b"another file\n"})
        self.offered = str(wrong)
        self.assertFalse(window.current().choose_and_import())
        self.assertIsInstance(window.current(), ImportScreen)
        self.assertEqual(window.current().result[TEMPLATE], "wrong")
        self.assertFalse(self.target.goal_dat.exists(), "nothing is copied from a refused folder")
        self.offered = str(self.folder("right", {DAT: STAND_IN[DAT], TEMPLATE: STAND_IN[TEMPLATE]}))
        self.assertTrue(window.current().choose_and_import())
        self.app.processEvents()
        self.assertIsInstance(window.current(), StartScreen)
        self.assertEqual((self.target.data / TEMPLATE).read_bytes(), STAND_IN[TEMPLATE])


class Friendly(StandIns):
    def test_f_without_the_template_says_why_and_opens_nothing(self):
        self.goal_dat_alone()
        window = self.window()
        screen = window.current()
        self.assertIsInstance(screen, StartScreen)
        self.key(window, Qt.Key.Key_F)
        self.assertEqual(window.stack, [screen])
        self.assertEqual(screen.message.text(), FRIENDLY_NEEDS_TEMPLATE)
        self.assertTrue(screen.message.isVisibleTo(window))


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

    def test_control_the_template_mode_still_needs_the_template(self):
        self.goal_dat_alone(self.target.data)
        window = self.window(native=False)
        screen = window.current()
        self.assertIsInstance(screen, ImportScreen, "the template mode asks for the template")
        self.offered = str(self.goal_dat_alone(self.tmp / "offered"))
        self.assertFalse(screen.choose_and_import())
        self.assertEqual(screen.result[TEMPLATE], "missing")
        self.assertIn(TEMPLATE, screen.message)


@requires.need(**requires.HALFTIME)
class FriendlyWithTemplate(App):
    def test_f_with_the_template_opens_the_friendlys_country_choice(self):
        self.target.data.mkdir(parents=True)
        for name in (DAT, TEMPLATE):
            shutil.copyfile(CACHE / name, self.target.data / name)
        window = self.window()
        self.assertIsNotNone(window.open_native_save)
        self.assertIsInstance(window.current(), StartScreen)
        self.key(window, Qt.Key.Key_F)
        self.assertIsInstance(window.current(), FriendlyScreen)


if __name__ == "__main__":
    unittest.main()
