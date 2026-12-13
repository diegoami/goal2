"""[designed: owner, 2026-12-03 and 2026-12-05, #1057; T319] The title tune on S02, its F9 mute, and S01's GOAL.EXE.

The claims it protects: S01 takes GOAL.EXE only when it is the registered build and never refuses an import over it;
S02 plays the tune read from the data folder's GOAL.EXE once a window, any key but F9 stops it, and so does leaving
S02; F9 mutes and unmutes it without stopping it (the original's DS:A9FC keeps the delay [confirmed: goal2-archaeology
#735 comment 7418240358]) and the mute is kept across launches; with no tune, S02's bar has no F9.

No tune bytes are in this file (rule 14): the S02 tests play a synthetic table through an output that records what it
was asked; the one artifact test reads the player's GOAL.EXE from .cache and counts its notes, and skips without it.
"""
import hashlib
import json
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

from goal2.data import title_tune  # noqa: E402
from goal2.desktop import data_setup, fixed_page  # noqa: E402
from goal2.ui import s01_import, title_music  # noqa: E402
from goal2.ui.s01_import import ImportScreen  # noqa: E402
from goal2.ui.s02_start import StartScreen  # noqa: E402
from goal2.ui.s03_new_game import NewGameScreen  # noqa: E402
from goal2.ui.window import Window  # noqa: E402

CACHE = Path(__file__).resolve().parents[2] / ".cache"

STAND_IN = {"GOAL.DAT": b"stand-in data file\n", "e010-r0008-halftime.sav": b"stand-in template\n"}
STAND_IN_MANIFEST = tuple((name, hashlib.sha256(raw).hexdigest()) for name, raw in STAND_IN.items())
EXE = b"stand-in registered GOAL.EXE\n"
STAND_IN_IF_MATCHING = (("GOAL.EXE", hashlib.sha256(EXE).hexdigest()),)


def synthetic_tune():
    """A tune from a made-up table (not the original's notes): note k % 12, duration k."""
    records = bytearray(72)
    for k in range(1, 25):
        records[3 * (k - 1):3 * k] = bytes((0, k % 12, k))
    return title_tune.records_to_tune(bytes(records))


class FakeOutput:
    """An audio output that records what it is asked to do."""
    instances = []

    def __init__(self, parent=None, available=True):
        self.available = available
        self.calls = []
        FakeOutput.instances.append(self)

    def start(self, data, volume):
        self.calls.append(("start", len(data), volume))

    def set_volume(self, volume):
        self.calls.append(("volume", volume))

    def stop(self):
        self.calls.append(("stop",))


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2-t319-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.target = data_setup.Paths(self.tmp / "goal2")
        FakeOutput.instances = []

    def folder(self, name, files):
        folder = self.tmp / name
        folder.mkdir()
        for file, raw in files.items():
            (folder / file).write_bytes(raw)
        return folder

    def window(self):
        window = Window(self.target)
        window.resize(fixed_page.WIDTH, fixed_page.HEIGHT)
        window.show()
        self.app.processEvents()
        self.addCleanup(lambda: (window.close(), window.deleteLater(), self.app.processEvents()))
        return window

    def key(self, window, key):
        QTest.keyClick(window, key)
        self.app.processEvents()


class StandIns(App):
    """data_setup's digests replaced by the stand-ins', as test_ui_foundation_t162 does."""

    def setUp(self):
        super().setUp()
        # [designed: T333] the window's manifest is GOAL.DAT alone (WINDOW_MANIFEST); the template manifest stays for the
        # data_setup checks below, which are the manifest-independent rules
        for name, value in (("TEMPLATE_MANIFEST", STAND_IN_MANIFEST), ("OPTIONAL", ()),
                            ("WINDOW_MANIFEST", STAND_IN_MANIFEST[:1]), ("WINDOW_OPTIONAL", ()),
                            ("IF_MATCHING", STAND_IN_IF_MATCHING)):
            patcher = mock.patch.object(data_setup, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)


class Import(StandIns):
    def test_a_registered_goal_exe_is_copied(self):
        copied = data_setup.import_folder(self.folder("with", dict(STAND_IN, **{"GOAL.EXE": EXE})), self.target,
                                          data_setup.TEMPLATE_MANIFEST)
        self.assertIn("GOAL.EXE", copied)
        self.assertEqual(self.target.boot.read_bytes(), EXE)

    def test_another_build_refuses_nothing_and_is_not_copied(self):
        folder = self.folder("other", dict(STAND_IN, **{"GOAL.EXE": b"another build\n"}))
        self.assertEqual(data_setup.problems(folder, data_setup.TEMPLATE_MANIFEST), [])
        copied = data_setup.import_folder(folder, self.target, data_setup.TEMPLATE_MANIFEST)
        self.assertNotIn("GOAL.EXE", copied)
        self.assertFalse(self.target.boot.exists())
        self.assertTrue(data_setup.complete(self.target.data, data_setup.TEMPLATE_MANIFEST))

    def test_no_goal_exe_imports_as_before(self):
        copied = data_setup.import_folder(self.folder("without", STAND_IN), self.target, data_setup.TEMPLATE_MANIFEST)
        self.assertEqual(sorted(copied), sorted(STAND_IN))

    def test_s01_names_each_case_and_continues_with_another_build(self):
        self.assertEqual(s01_import.checks(self.folder("a", dict(STAND_IN, **{"GOAL.EXE": EXE})))["GOAL.EXE"],
                         "verified")
        self.assertEqual(s01_import.checks(self.folder("b", STAND_IN))["GOAL.EXE"], "absent")
        window = self.window()
        window.start()
        screen = window.current()
        self.assertIsInstance(screen, ImportScreen)
        self.assertEqual(screen.check_text("GOAL.EXE"), "not checked yet")
        texts = [w.text() for w in screen.findChildren(type(screen.name_label)) if w.isVisible()]
        self.assertIn("title music, optional", texts)
        with mock.patch.object(title_music, "QtOutput", FakeOutput):
            self.assertTrue(screen.offer(self.folder("c", dict(STAND_IN, **{"GOAL.EXE": b"another build\n"}))))
        self.assertEqual(screen.check_text("GOAL.EXE"), "another build: no title music")
        self.assertIsInstance(window.current(), StartScreen)


class Preferences(App):
    def test_the_mute_is_kept_beside_other_keys_and_a_bad_file_reads_unmuted(self):
        root = self.target.root
        self.assertFalse(title_music.muted(root))
        root.mkdir(parents=True)
        (root / title_music.PREFERENCES).write_text('{"other": 3}', encoding="utf-8")
        title_music.set_muted(root, True)
        self.assertTrue(title_music.muted(root))
        self.assertEqual(json.loads((root / title_music.PREFERENCES).read_text())["other"], 3)
        (root / title_music.PREFERENCES).write_text("not json", encoding="utf-8")
        self.assertFalse(title_music.muted(root))

    def test_each_silence_has_its_name(self):
        self.assertEqual(title_music.read_tune(self.tmp / "GOAL.EXE"), (None, title_music.Silence.NO_FILE))
        (self.tmp / "GOAL.EXE").write_bytes(b"another build")
        self.assertEqual(title_music.read_tune(self.tmp / "GOAL.EXE"), (None, title_music.Silence.OTHER_BUILD))
        window = mock.Mock(target=self.target)
        with mock.patch.object(title_music, "read_tune", return_value=(synthetic_tune(), None)):
            self.assertEqual(title_music.for_window(window, FakeOutput(available=False)),
                             (None, title_music.Silence.NO_OUTPUT))

    def test_the_stream_is_every_note_in_order(self):
        tune = synthetic_tune()
        samples = sum(round(title_tune.SAMPLE_RATE * n.duration_ms / 1000) for n in tune.notes)
        self.assertEqual(len(title_music.pcm(tune)), 2 * samples)

    @unittest.skipUnless((CACHE / "GOAL.EXE").is_file(), "the player's GOAL.EXE is not in .cache")
    def test_the_players_goal_exe_gives_the_whole_tune(self):
        tune, silence = title_music.read_tune(CACHE / "GOAL.EXE")
        self.assertIsNone(silence)
        self.assertEqual(len(tune.notes), 9 * (24 + 13))


class Start(App):
    def setUp(self):
        super().setUp()
        for target, name, value in ((title_music, "read_tune", lambda path: (synthetic_tune(), None)),
                                    (title_music, "QtOutput", FakeOutput)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def start(self):
        window = self.window()
        window.replace_home(StartScreen(window))
        self.app.processEvents()
        return window, window.current(), FakeOutput.instances[-1]

    @staticmethod
    def f9(screen):
        return next((text for captions, text in screen.key_texts() if captions == ("F9",)), None)

    def test_the_tune_plays_once_and_a_key_stops_it(self):
        window, screen, out = self.start()
        samples = sum(round(title_tune.SAMPLE_RATE * n.duration_ms / 1000) for n in synthetic_tune().notes)
        self.assertEqual(out.calls, [("start", 2 * samples, 1.0)])
        self.assertEqual(self.f9(screen), "music off")
        self.key(window, Qt.Key.Key_Down)
        self.assertEqual(out.calls[-1], ("stop",))
        self.assertFalse(screen.music.playing)

    def test_f9_mutes_without_stopping_and_the_next_launch_starts_muted(self):
        window, screen, out = self.start()
        self.key(window, Qt.Key.Key_F9)
        self.assertEqual(out.calls[-1], ("volume", 0.0))
        self.assertTrue(screen.music.playing, "the muted tune keeps its time, as DS:A9FC does")
        self.assertEqual(self.f9(screen), "music on")
        self.assertTrue(title_music.muted(self.target.root))
        self.key(window, Qt.Key.Key_F9)
        self.assertEqual(out.calls[-1], ("volume", 1.0))
        self.key(window, Qt.Key.Key_F9)
        _, again, out2 = self.start()
        self.assertEqual(out2.calls[0][2], 0.0, "a new window starts muted")
        self.assertEqual(self.f9(again), "music on")

    def test_leaving_s02_stops_the_tune_and_coming_back_does_not_restart_it(self):
        window, screen, out = self.start()
        screen.press_n()   # a click's way to S03: no key reached S02
        self.assertIsInstance(window.current(), NewGameScreen)
        self.assertEqual(out.calls[-1], ("stop",))
        window.pop()
        self.assertIs(window.current(), screen)
        self.assertEqual([c for c in out.calls if c[0] == "start"], [("start", out.calls[0][1], 1.0)])

    def test_no_tune_no_f9(self):
        with mock.patch.object(title_music, "read_tune", lambda path: (None, title_music.Silence.NO_FILE)):
            window = self.window()
            window.replace_home(StartScreen(window))
            screen = window.current()
        self.assertIsNone(screen.music)
        self.assertEqual(screen.silence, title_music.Silence.NO_FILE)
        self.assertIsNone(self.f9(screen))
        self.assertEqual(FakeOutput.instances, [])


if __name__ == "__main__":
    unittest.main()
