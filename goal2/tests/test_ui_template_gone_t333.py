"""[designed: T333, #509] The template career has left the new window.

The claim it protects: **no way into the new window reads the E010 half-time template**. `goal2.ui` has one mode, the
native one (T329, T328, T332): the window asks for GOAL.DAT alone, S01 lists no template row, an offered template is
neither checked, copied nor refused, and the modules that used to carry the template mode no longer have it. The
native careers' own behaviour is test_ui_native_new_career_t328's and test_ui_native_default_t329's; this module is the
absence, so each check fails on a window that still has the template mode.

Stand-in files and digests, as test_ui_native_default_t329 does (CLAUDE.md rule 14): nothing of the original is used.
"""
import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from goal2.tests import requires

requires.require(modules=("PySide6",))

from PySide6.QtWidgets import QApplication  # noqa: E402

from goal2.desktop import data_setup, fixed_page  # noqa: E402
from goal2.ui import s01_import, s04_country  # noqa: E402
from goal2.ui.s01_import import ImportScreen  # noqa: E402
from goal2.ui.s02_start import StartScreen  # noqa: E402
from goal2.ui.window import Window  # noqa: E402

DAT, TEMPLATE, HLP = data_setup.DATA_NAME, data_setup.TEMPLATE_NAME, data_setup.HELP_NAME
STAND_IN = {DAT: b"stand-in data file\n", TEMPLATE: b"stand-in template\n", HLP: b"stand-in help file\n"}
DIGEST = {name: hashlib.sha256(raw).hexdigest() for name, raw in STAND_IN.items()}


class Surface(unittest.TestCase):
    """What the window's modules no longer have."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_the_window_has_no_template_mode(self):
        window = Window(data_setup.Paths(Path(tempfile.gettempdir()) / "goal2-t333-never-written"))
        self.addCleanup(window.deleteLater)
        for name in ("start_native", "manifests", "open_native_save"):
            self.assertFalse(hasattr(window, name), f"Window.{name} was the template mode's seam")

    def test_s04_starts_no_template_career(self):
        for name in ("new_career", "paths"):
            self.assertFalse(hasattr(s04_country, name), f"s04_country.{name} opened the template")

    def test_the_windows_optional_files_are_the_help_alone(self):
        self.assertEqual(data_setup.WINDOW_OPTIONAL, data_setup.OPTIONAL)
        self.assertNotIn(TEMPLATE, [name for name, _ in data_setup.WINDOW_MANIFEST + data_setup.WINDOW_OPTIONAL])
        self.assertIn(TEMPLATE, [name for name, _ in data_setup.TEMPLATE_MANIFEST], "today's window keeps its manifest")

    def test_s01_lists_no_template_row(self):
        self.assertNotIn(TEMPLATE, s01_import.ROWS)
        self.assertNotIn(TEMPLATE, s01_import.NEEDED_FOR)
        self.assertFalse(hasattr(s01_import, "NATIVE_NEEDED_FOR"))


class Import(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2-t333-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.target = data_setup.Paths(self.tmp / "goal2")
        for name, value in (("WINDOW_MANIFEST", ((DAT, DIGEST[DAT]),)), ("WINDOW_OPTIONAL", ((HLP, DIGEST[HLP]),)),
                            ("TEMPLATE_MANIFEST", ((DAT, DIGEST[DAT]), (TEMPLATE, DIGEST[TEMPLATE]))),
                            ("OPTIONAL", ((HLP, DIGEST[HLP]),))):
            patcher = mock.patch.object(data_setup, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_an_offered_template_is_neither_checked_nor_copied_and_a_wrong_one_does_not_refuse(self):
        for name, raw in (("right", STAND_IN[TEMPLATE]), ("wrong", b"another file\n")):
            with self.subTest(template=name):
                folder = self.tmp / f"offered-{name}"
                folder.mkdir()
                (folder / DAT).write_bytes(STAND_IN[DAT])
                (folder / TEMPLATE).write_bytes(raw)
                target = data_setup.Paths(self.tmp / f"goal2-{name}")
                window = Window(target, choose=lambda folder=folder: str(folder))
                window.resize(fixed_page.WIDTH, fixed_page.HEIGHT)
                window.show()
                self.addCleanup(lambda window=window: (window.close(), window.deleteLater()))
                self.assertIsInstance(window.start(), ImportScreen)
                self.assertTrue(window.current().choose_and_import())
                self.app.processEvents()
                self.assertIsInstance(window.current(), StartScreen)
                self.assertEqual(sorted(p.name for p in target.data.iterdir()), [DAT])


if __name__ == "__main__":
    unittest.main()
