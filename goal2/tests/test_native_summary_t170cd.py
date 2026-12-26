"""[designed: T170cd] Record a verified full-time board without releasing the native decision."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from goal2.core.views import Memory
from goal2.desktop import data_setup
from goal2.engine.original_match.assets import REFERENCE
from goal2.engine.original_match.image import Image
from goal2.tests import requires
from goal2.tests.test_native_desk_t170ba import fixture_owner, reference_raw
from goal2.ui import replays

requires.require(modules=('PySide6',), files=(REFERENCE['asset'],))

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from goal2.ui.kits import Kits
from goal2.ui.native_full_time import HangOn, NativeFullTimeScreen
from goal2.ui.s20_board import BoardScreen, COUNTERS
from goal2.ui.s22_help import HelpScreen
from goal2.ui.window import Window


def real_goaldat():
    from dataclasses import replace
    from goal2.data.goaldat import load
    data = load((requires.CACHE / 'GOAL.DAT').read_bytes())
    return replace(data, country_names=['Old name'] * 129)


class Summary(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = data_setup.paths(Path(folder.name))
        self.window = Window(self.target)
        self.window.show()
        self.addCleanup(self.window.leave)
        raw = reference_raw()
        self.owner = fixture_owner(raw)
        self.desk = self.window.open_career(self.owner)
        self.campaign_before = self.owner.campaign.committed_snapshot()
        self.memory = Memory(Image.from_bytes(raw))
        self.folder = self.target.root / 'recordings'
        self.kits = Kits((1, 2), (3, 4))
        self.final = {'final_score': [1, 0],
                      'statistics': {key: [i, i + 1] for i, (key, _) in enumerate(COUNTERS)},
                      'bars': [[3, 4], [5, 6]], 'man_of_the_match': 121}
        self.events = [
            {'kind': 'half_time', 'minute': 45, 'score': [0, 0], 'data': {}},
            {'kind': 'goal', 'minute': 82, 'score': [1, 0], 'data': {'team': 0, 'player': 121}},
            {'kind': 'full_time', 'minute': 90, 'score': [1, 0], 'data': self.final},
        ]

    def key(self, key):
        QTest.keyClick(self.window, key)
        self.app.processEvents()

    def open_review(self, *, quick=False, covered=False):
        state = SimpleNamespace(mem=self.memory.image.memory_component())
        snapshot = SimpleNamespace(decision=7, data={'board': self.final})
        waiting = {'decision': 7, 'event': {'minute': 90, 'score': [1, 0], 'data': {'board': self.final}}}
        view = SimpleNamespace(snapshot=snapshot, sides=(7, 27), managed_country=7, display_state=Mock(return_value=state))
        self.driver = SimpleNamespace(request_view=Mock(), waiting=waiting, shown_count=0, events_since=lambda start: [],
                                      pending=False, stopped_view=view, name_intent={})
        controller = SimpleNamespace(driver=self.driver, quick=quick, display=SimpleNamespace(kind='FRIENDLY'),
                                     shown=lambda: self.events, kits=self.kits)
        pitch = SimpleNamespace(window_=self.window, controller=controller, answer_native=Mock(),
                                model=SimpleNamespace(goaldat=real_goaldat(),
                                                      state=object()))
        review = NativeFullTimeScreen(pitch, waiting)
        review.pitch = pitch
        self.window.push(review)
        if covered:
            self.key(Qt.Key.Key_F1)
            self.assertIsInstance(self.window.current(), HelpScreen)
        with patch.object(review, 'show_team'):
            review.update_review()
        self.assertEqual(review.phase, 'ready')
        return review

    def test_watched_summary_waits_until_visible_and_reloads_frozen_data_from_f4(self):
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('summary saving must not start a worker')):
            self.events.pop()  # Exercise the verified board independently of the shown event list.
            review = self.open_review(covered=True)
            self.assertIsInstance(self.window.current(), HelpScreen)
            self.assertEqual(replays.entries(self.folder, 'summary'), [])
            self.key(Qt.Key.Key_Escape)
            board = self.window.current()
            self.assertIsInstance(board, BoardScreen)
            self.assertFalse(board.save_summary)            # [T401, #1220] the board comes first, the question after it (and the menu)
            self.key(Qt.Key.Key_Shift)
            self.assertIs(self.window.current(), board)     # a modifier is no key of its own
            self.key(Qt.Key.Key_Space)
            board = self.window.current()
            self.assertIsInstance(board, BoardScreen)
            self.assertTrue(board.save_summary)
            self.key(Qt.Key.Key_Space)
            self.assertIs(self.window.current(), board)     # the question takes Y, N and Esc
            self.key(Qt.Key.Key_Y)
            name = self.window.current()
            QTest.keyClicks(self.window, 'Native full time')
            with patch.object(replays, 'write', side_effect=replays.RecordError('disk unavailable')):
                self.key(Qt.Key.Key_Return)
            self.assertIs(self.window.current(), name)
            self.assertEqual(replays.entries(self.folder, 'summary'), [])
            review.pitch.answer_native.assert_not_called()
            self.key(Qt.Key.Key_Return)
            self.assertIsInstance(self.window.current(), HangOn)
            review.pitch.answer_native.assert_called_once_with(7, {'post_match_exit': True})
            self.assertEqual(self.owner.campaign.committed_snapshot(), self.campaign_before)

            entry, = replays.entries(self.folder, 'summary')
            saved = replays.read(entry['path'])['data']
            self.assertEqual(saved['countries'], [self.memory.country_name(n) for n in (7, 27)])
            self.assertEqual(saved['kits'], {'shirt': [1, 2], 'keeper': [3, 4]})
            expected = dict(score=[1, 0], half_time=[0, 0], scorers=[[[121, 82]], []],
                            counters=self.final['statistics'], bars=self.final['bars'], man_of_the_match=121,
                            quick=False, scorer_names=[[self.memory.raw_player_name(121)], []],
                            motm_name=self.memory.raw_player_name(121))
            self.assertEqual(saved['board'], expected)
            self.driver.waiting = None
            review.update_review()
            self.assertIs(self.window.current(), self.desk)
            self.key(Qt.Key.Key_F4)
            self.key(Qt.Key.Key_Return)
            loaded = self.window.current()
            self.assertIsInstance(loaded, BoardScreen)
            self.assertEqual(loaded.data, expected)
            self.assertEqual(loaded.countries, saved['countries'])
            self.assertEqual(self.owner.campaign.committed_snapshot(), self.campaign_before)

    def test_a_declined_or_quick_match_saves_nothing_and_is_left_once(self):
        for choice in ('decline', 'escape', 'cancel name', 'quick'):
            with self.subTest(choice=choice):
                review = self.open_review(quick=choice == 'quick')
                self.key(Qt.Key.Key_Space)
                if choice != 'quick':                       # [T401; confirmed: F1F6, `quick = 0`] no question after R
                    self.assertTrue(self.window.current().save_summary)
                    review.pitch.answer_native.assert_not_called()
                if choice == 'decline':
                    self.key(Qt.Key.Key_N)
                elif choice == 'escape':
                    self.key(Qt.Key.Key_Escape)
                elif choice == 'cancel name':
                    self.key(Qt.Key.Key_Y)
                    QTest.keyClicks(self.window, 'Never saved')
                    self.key(Qt.Key.Key_Escape)
                self.assertIsInstance(self.window.current(), HangOn)
                self.assertEqual(replays.entries(self.folder, 'summary'), [])
                review.pitch.answer_native.assert_called_once_with(7, {'post_match_exit': True})
                self.driver.waiting = None
                self.assertTrue(review.update_review())
                self.assertIs(self.window.current(), self.desk)
        self.assertEqual(self.owner.campaign.committed_snapshot(), self.campaign_before)
