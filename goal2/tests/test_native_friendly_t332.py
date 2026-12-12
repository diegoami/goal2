"""[designed: owner, 2026-12-11, #509 gap 3; T332] The standalone friendly plays on a native new game, with no template.

The claim it protects: S02's **F** in the native window, whose data folder holds GOAL.DAT alone, opens the friendly's
country choice; its list is a native new game's countries in world-rank order (`s04_country.native_countries`); the
kick-off plays the friendly on S17 through the native friendly's bridge, on a private native new game with your country
chosen (`native_new_game.new_game`), at that game's fixture cursor; R takes it to full time, back on S02 with the
result's line, nothing saved and no career. The engine process opens the native friendly's document through its `open`
and refuses a fixture that is not a friendly of the managed country at the new game's cursor (`native_friendly`).

GOAL.DAT comes from the git-ignored `.cache/` (goal2/tests/requires.py) and the engine runs under PyPy 3.11; the checks
that need them skip without them. Nothing of the original is in this file (CLAUDE.md rule 14).
"""
import json
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from goal2.tests import requires

requires.require(modules=("PySide6",))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from goal2.desktop import data_setup, fixed_page  # noqa: E402
from goal2.desktop.model import DesktopModel  # noqa: E402
from goal2.engine.original_match import Fixture  # noqa: E402
from goal2.game import native_friendly  # noqa: E402
from goal2.ui import s03_new_game, saves  # noqa: E402
from goal2.ui.s02_start import StartScreen  # noqa: E402
from goal2.ui.window import Window  # noqa: E402

CACHE = requires.CACHE
HOLLAND, GERMANY = 20, 12
WAIT = 900   # seconds for a whole match under PyPy on a loaded runner


class Document(unittest.TestCase):
    """The engine's native friendly: its document, and the fixture it plays."""

    def test_the_document_round_trips_and_is_told_from_a_session_save(self):
        raw = native_friendly.document({"schema": "x"}, HOLLAND, 7)
        self.assertTrue(native_friendly.is_document(raw))
        self.assertFalse(native_friendly.is_document(b'{"format":"goal2-session","version":4}'))
        game = native_friendly.NativeFriendly(raw)
        self.assertEqual((game.state, game.managed, game.captain), ({"schema": "x"}, HOLLAND, 7))
        player = game.player()
        self.assertEqual((player.managed_country, player.captain, player.squad_capacity), (HOLLAND, 7, 20))

    def test_a_bad_document_is_refused(self):
        for managed, captain in ((0, 0), (129, 0), (HOLLAND, -1), (HOLLAND, 3061), ("20", 0)):
            with self.assertRaises(ValueError):
                native_friendly.document({}, managed, captain)
        raw = json.loads(native_friendly.document({}, HOLLAND, 0))
        raw["extra"] = 1
        with self.assertRaises(ValueError):
            native_friendly.NativeFriendly(json.dumps(raw, separators=(",", ":")).encode())

    def test_only_a_friendly_of_the_managed_country_at_the_cursor_plays(self):
        check = native_friendly.check_fixture
        check(Fixture(HOLLAND, GERMANY, 1361, 1), HOLLAND, 1361)
        check(Fixture(GERMANY, HOLLAND, 1361, 1), HOLLAND, 1361)
        for fixture in (Fixture(HOLLAND, GERMANY, 1362, 1), Fixture(HOLLAND, GERMANY, None, 1),
                        Fixture(HOLLAND, GERMANY, 1361, 2), Fixture(HOLLAND, HOLLAND, 1361, 1),
                        Fixture(GERMANY, 3, 1361, 1), Fixture(HOLLAND, 129, 1361, 1)):
            with self.subTest(fixture=fixture), self.assertRaises(ValueError):
                check(fixture, HOLLAND, 1361)


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from goal2.tests.test_pypy_worker_t152 import pypy
        pypy()
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2-t332-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.target = data_setup.Paths(self.tmp / "goal2")
        self.target.data.mkdir(parents=True)
        shutil.copyfile(CACHE / data_setup.DATA_NAME, self.target.goal_dat)   # GOAL.DAT alone
        clock = mock.patch.object(s03_new_game, "clock_year", return_value=2026)
        clock.start()
        self.addCleanup(clock.stop)

    def window(self):
        window = Window(self.target)
        window.resize(fixed_page.WIDTH, fixed_page.HEIGHT)
        window.show()
        self.app.processEvents()
        self.addCleanup(lambda: (window.leave(), window.deleteLater(), self.app.processEvents()))
        window.start_native()
        self.app.processEvents()
        return window

    def key(self, window, key):
        QTest.keyClick(window, key)
        self.app.processEvents()

    def chooser(self):
        from goal2.ui.friendly import FriendlyScreen
        window = self.window()
        start = window.current()
        self.assertIsInstance(start, StartScreen, "GOAL.DAT alone is the native window's whole data")
        self.key(window, Qt.Key.Key_F)
        chooser = window.current()
        self.assertIsInstance(chooser, FriendlyScreen, start.message.text())
        return window, start, chooser

    def pick(self, window, chooser, number):
        while chooser.highlighted_country() != number:
            position = next(i for i, c in enumerate(chooser.order) if c[0] == number)
            self.key(window, Qt.Key.Key_Down if position > chooser.index else Qt.Key.Key_Up)
        self.key(window, Qt.Key.Key_Return)


@requires.need(files=("GOAL.DAT",))
class Choice(App):
    def test_f_with_goal_dat_alone_lists_a_native_new_games_countries(self):
        from goal2.engine.original_match import Image
        from goal2.game import engine_tables, native_new_game
        from goal2.ui.s04_country import native_countries, ordered
        window, start, chooser = self.chooser()
        self.assertFalse((self.target.data / data_setup.TEMPLATE_NAME).exists())
        self.assertEqual(len(chooser.order), 128)
        self.assertEqual(chooser.clock.date.year, native_new_game.dos_year(s03_new_game.start_year(2026)))
        world = native_new_game.new_games(self.target.goal_dat, chooser.clock, [(native_new_game.BROWSE[0], "")])[0]
        expected = ordered(native_countries(Image.from_state(world, engine_tables.load())), False)
        self.assertEqual(chooser.order, expected, "the list is the native world's, in world-rank order")
        self.assertEqual([c[2] for c in chooser.order], sorted(c[2] for c in chooser.order))
        self.assertEqual(chooser.visible_names()[0], chooser.order[0][1])


@requires.need(files=("GOAL.DAT",), slow=True)  # [designed: #643] Complete-match checks run at milestones.
class FullTime(App):
    def test_from_s02_to_full_time_on_a_native_new_game_and_back_with_nothing_saved(self):
        from goal2.engine.original_match import Image
        from goal2.game.native_friendly_jobs import NativeFriendlyJobs
        from goal2.ui.s17_pitch import PitchScreen
        window, start, chooser = self.chooser()
        names = chooser.goaldat.country_names
        self.pick(window, chooser, HOLLAND)
        self.assertEqual(chooser.chosen, [HOLLAND])
        written = []
        with mock.patch.object(saves, "write", side_effect=lambda *a, **k: written.append(a)), \
                mock.patch.object(DesktopModel, "save", side_effect=lambda *a, **k: written.append(a)):
            self.pick(window, chooser, GERMANY)
            pitch = window.current()
            self.assertIsInstance(pitch, PitchScreen, chooser.note.text())
            model = pitch.model
            self.assertIsInstance(pitch.bridge, NativeFriendlyJobs)
            self.assertIsNone(window.career, "the friendly is no career")
            self.assertIsNone(model.state.campaign)
            self.assertEqual(model.state.managed_country, HOLLAND)
            game = native_friendly.NativeFriendly(model.template_bytes)
            self.assertEqual(game.managed, HOLLAND)
            image = Image.from_memory_component(model.state.mem)
            cursor = image.fixture_index()
            self.assertEqual(pitch.controller.pending.fixture_id, f"original:{cursor}", "the new game's cursor")
            self.assertEqual((pitch.controller.pending.side_a, pitch.controller.pending.side_b), (HOLLAND, GERMANY))
            self.assertEqual(pitch.controller.display.countries, [names[HOLLAND], names[GERMANY]])
            self.key(window, Qt.Key.Key_R)
            deadline = time.monotonic() + WAIT
            while window.current() is pitch:
                self.assertLess(time.monotonic(), deadline, "the friendly did not reach full time")
                self.app.processEvents()
                time.sleep(.001)
        self.assertIsNone(pitch.controller.error)
        outcome = pitch.controller.outcome
        self.assertIsNotNone(outcome, "full time")
        result = outcome.result
        self.assertEqual((result["first"], result["second"], result["managed"], result["index"]),
                         (HOLLAND, GERMANY, HOLLAND, cursor))
        self.assertGreater(result["ticks"], 0)
        self.assertIs(window.current(), start, "back on S02")
        line = f"{names[HOLLAND]} {result['score'][0]} — {result['score'][1]} {names[GERMANY]}"
        self.assertEqual(start.message.text(), f"Full time: {line}.")
        self.assertEqual(written, [], "nothing saved")
        self.assertFalse(self.target.saves.is_dir() and any(self.target.saves.iterdir()))
        self.assertIsNone(window.career)
        self.assertFalse((self.target.data / data_setup.TEMPLATE_NAME).exists())


if __name__ == "__main__":
    unittest.main()
