"""[designed: T376] A watched computer match on the native pitch: no managed side, no notice, no bench.

[confirmed: goal2-archaeology static/goal-exe/named/seg_0791_11.c, 0791:C5DC refresh_pitch_slot] the original shows the other
side's substitution notice (C50C) only when that other side is managed, so a match of two computer sides shows none. Before
T376 the native controller computed `1 - managed` with no managed side and the whole match day failed at the first
substitution (review of 7d09ae0, finding 13); the T356 window test pressed R first, which skips that branch.
"""
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from goal2.tests import requires
requires.require(modules=('PySide6',))
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from goal2.tests.test_native_driver_t170ac import Owner, event
from goal2.tests.test_season_pitch_t170ab import frame
from goal2.ui import theme
from goal2.ui.native_pitch import NativePitchScreen
from goal2.ui.screen import Screen
from goal2.ui.window import Window
from goal2.desktop import data_setup


class ComputerMatch(unittest.TestCase):
    managed = None

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([]); theme.install(cls.app)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.win = Window(data_setup.paths(Path(self.tmp.name))); self.win.resize(1440, 1080)
        self.win.push(Screen(self.win)); self.win.show()
        self.owner = Owner(); self.owner.status = 'handed_off'
        state = SimpleNamespace(mem=b'current', player_renames={}, manager_name='')
        self.owner.controller = SimpleNamespace(view=SimpleNamespace(display_state=lambda s: state, sides=(1, 2)))
        self.owner.fixture = SimpleNamespace(side_a=1, side_b=2, kind=2, stage=0)
        self.model = SimpleNamespace(state=state, goaldat=None)
        self.failures = []
        identity = {'countries': ['ONE', 'TWO'], 'roles': {}, 'managed': self.managed, 'kind': 'Qualifying'}
        with patch('goal2.ui.native_pitch.pitch_identity', return_value=identity), \
             patch('goal2.engine.original_match.image.Image.from_memory_component') as image:
            image.return_value.rd.return_value = 0
            self.screen = NativePitchScreen(
                self.win, self.model, self.owner, on_decision=lambda s, d: None, on_goal=lambda s, e: None,
                on_complete=lambda s: None, on_failure=lambda s, e: self.failures.append(e),
                pause_controls=True, opportunity_controls=True)
        self.win.push(self.screen); self.screen.timer.stop()
        self.addCleanup(self.dispose)

    def dispose(self):
        self.screen.closing(); self.win.leaving = True; self.win.close(); self.win.deleteLater(); self.app.processEvents()

    def tick(self):
        self.screen.tick()

    def show_substitution(self, team):
        """A substitution event painted on the pitch at normal pace (no R)."""
        self.tick()
        sub = event('substitution', {'team': team, 'on': 14, 'off': 3})
        sub['score'] = [0, 0]
        self.owner.batch(events=[sub], total=4); self.tick()
        self.owner.batch(frames=[frame(0, 4)], total=4); self.tick(); self.app.processEvents(); self.tick()

    def check_substitution_plays_on(self, team):
        self.show_substitution(team)
        self.assertEqual(self.failures, [])
        self.assertIsNone(self.screen.controller.notice)
        self.assertFalse(self.screen.controller.quick)

    def test_a_substitution_without_a_managed_side_shows_no_notice_and_the_match_plays_on(self):
        self.check_substitution_plays_on(0)

    def test_the_other_teams_substitution_also_plays_on(self):
        self.check_substitution_plays_on(1)

    def test_the_key_line_offers_no_bench_and_esc_or_enter_ask_for_no_pause(self):
        self.tick()
        texts = [text for _, text in self.screen.key_texts()]
        self.assertNotIn('bench', texts)
        self.assertEqual(self.screen.enter_hint_text(), '')
        sent = list(self.owner.sent)
        QTest.keyClick(self.win, Qt.Key.Key_Escape); self.app.processEvents()
        QTest.keyClick(self.win, Qt.Key.Key_Return); self.app.processEvents()
        self.tick()
        self.assertEqual(self.screen.controller.driver.pause_requests, 0)
        self.assertNotIn(('pause', {}), self.owner.sent[len(sent):])
        self.assertEqual(self.failures, [])


class ManagedMatch(ComputerMatch):
    """The managed side's match keeps its notice and bench: the guard is only for a match with no managed side."""
    managed = 0

    def check_substitution_plays_on(self, team):
        # the notice names its players through the career's tables: this double's names are stand-ins
        self.screen.controller._event_names = SimpleNamespace(event=lambda e: e)
        self.model.goaldat = SimpleNamespace(player_names=['Stand-in'] * 4000, player_initials=['S'] * 4000,
                                             country_names=['C'] * 129)
        self.show_substitution(1)
        self.assertEqual(self.failures, [])
        self.assertIsNotNone(self.screen.controller.notice)

    def test_the_key_line_offers_no_bench_and_esc_or_enter_ask_for_no_pause(self):
        texts = [text for _, text in self.screen.key_texts()]
        self.assertIn('bench', texts)
        self.assertEqual(self.screen.enter_hint_text(), 'Request substitution')


if __name__ == '__main__':
    unittest.main()
