"""[designed: T385] What the review of T376 to T383 found (goal2 #1187): Esc's retry, the reading view's Esc, Ins at half time."""
import json
from types import SimpleNamespace
import tempfile
import unittest
from pathlib import Path

from goal2.tests import requires
requires.require(modules=('PySide6',))
from PySide6.QtCore import Qt
from goal2.tests import test_native_computer_pitch_t376 as _t376
from goal2.tests import test_native_pitch_t170ad as _t170ad


class Retry(unittest.TestCase):
    pause_controls = opportunity_controls = True
    _base = _t170ad.WindowControls
    setUpClass = classmethod(_base.setUpClass.__func__)
    setUp, dispose, key, tick, decision = _base.setUp, _base.dispose, _base.key, _base.tick, _base.decision
    del _base

    def pauses(self):
        return self.owner.sent.count(('pause', {}))

    def test_a_refused_esc_is_said_and_not_asked_again(self):
        """R3: every tick asked again, 40 refusals gave 41 requests."""
        self.tick()
        self.key(Qt.Key.Key_Escape)
        self.owner.batch(total=3); self.tick()
        self.owner.reply('pause', paused=False, reason='shoot-out'); self.tick()
        for _ in range(5):
            self.owner.batch(total=3); self.tick()
        self.assertEqual(self.pauses(), 1)
        self.assertFalse(self.screen.controller.bench_retry)
        self.assertEqual(self.screen.controller.note, 'shoot-out')
        self.assertEqual(self.failures, [])

    def test_an_esc_that_a_stop_came_before_is_still_kept_and_sent_once(self):
        self.tick()
        self.key(Qt.Key.Key_Escape)
        self.decision('set_piece', 7)
        self.assertTrue(self.screen.controller.bench_retry)
        self.screen.answer_native(7, {'taker': None})
        self.owner.reply('answer', events=[], frames=[], decision=None, event_count=4, over=False, exhausted=False)
        self.tick()
        self.assertEqual(self.screen.controller.driver.pause_requests, 2, 'the kept Esc asks once more')
        self.assertFalse(self.screen.controller.bench_retry)

    def test_a_substitution_request_that_a_stop_came_before_asks_again_itself_and_leaves_no_bench_request(self):
        """R2: the dropped pause was Enter's, and armed Esc's retry too, so the bench opened unasked afterwards."""
        self.tick()
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.screen._pitch_request, 'wait_for_pause')
        self.decision('set_piece', 7)
        self.assertFalse(self.screen.controller.bench_retry)
        self.screen.answer_native(7, {'taker': None})
        self.owner.reply('answer', events=[], frames=[], decision=None, event_count=4, over=False, exhausted=False)
        self.tick()
        self.assertEqual(self.screen._pitch_request, 'wait_for_pause', "Enter's own second request")
        self.assertFalse(self.screen.controller.bench_retry)


class ReadingAComputerMatch(unittest.TestCase):
    managed = None
    _base = _t376.ComputerMatch
    setUpClass, setUp, dispose, tick = classmethod(_base.setUpClass.__func__), _base.setUp, _base.dispose, _base.tick
    del _base

    def test_esc_play_is_on_the_key_line_while_reading_and_only_then(self):
        """R4: T376 hid Esc for the whole match, the reading view included, where it plays on."""
        esc = next(b for b in self.screen.bindings if Qt.Key.Key_Escape in b.keys)
        self.assertFalse(esc.shown)
        self.screen.toggle_commentary()
        self.assertEqual((esc.text, esc.shown), ('play', True))
        self.screen.toggle_commentary()
        self.assertFalse(esc.shown)


class StoredReplayFlag(unittest.TestCase):
    def test_ins_at_a_stop_is_stored_as_at_the_pre_match_menu(self):
        """R8: the stop's menu changed the flag for this match only."""
        from goal2.ui.match_day import SETTINGS, action_replay_setting
        from goal2.ui.native_half_time import _SubstitutionMenuDay
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'data' / SETTINGS
            day = _SubstitutionMenuDay.__new__(_SubstitutionMenuDay)
            window = SimpleNamespace(target=SimpleNamespace(root=path.parent))
            day.screen = SimpleNamespace(pitch=SimpleNamespace(replay_auto=True), window_=window)
            day.set_replay_auto(False)
            self.assertFalse(day.replay_auto)
            self.assertFalse(action_replay_setting(json.loads(path.read_text())))
            path.write_text(json.dumps({'action_replay': False, 'other': 1}))
            day.set_replay_auto(True)
            self.assertEqual(json.loads(path.read_text()), {'action_replay': True, 'other': 1})


if __name__ == '__main__':
    unittest.main()
