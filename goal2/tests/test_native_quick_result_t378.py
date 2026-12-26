"""[designed: T378] R on the native pitch gives the engine the original's quick result, and the boards are its boards.

[confirmed: goal2-archaeology T148, `static/goal-exe/named/seg_0791_08.c`] the original's key poll 0791:9372 passes R to
0791:92FC (the quick engine 0791:D733), and `Match.quick()` queues that key. Before T378 the native R only stopped painting
frames: the watched engine played on to the end and the boards showed its statistics and man of the match (review of 7d09ae0,
finding 1). T378 asked for a pause and answered it with `quick`; since T385 the engine takes R in play, as T383 did for a
match with no managed side, so R leaves no PAUSE line and no stop in between.
"""
import unittest

from goal2.tests import pypy_engine, requires
requires.require(modules=('PySide6',))
from PySide6.QtCore import Qt
from goal2.tests import test_native_pitch_t170ad as _t170ad



class QuickResult(unittest.TestCase):
    _base = _t170ad.WindowControls
    setUpClass = classmethod(_base.setUpClass.__func__)
    setUp, dispose, key, tick, decision = _base.setUp, _base.dispose, _base.key, _base.tick, _base.decision
    del _base

    def answers(self):
        return [values['answer'] for action, values in self.owner.sent if action == 'answer']

    def lines(self):
        return [line for line in self.screen.lines]

    def test_r_reaches_the_engine_once_and_asks_no_pause(self):
        self.tick()
        self.key(Qt.Key.Key_R)
        self.key(Qt.Key.Key_R)
        self.assertTrue(self.screen.controller.quick)
        self.tick()
        self.owner.batch(total=3); self.tick()   # the next that was in flight returns: R goes out
        self.owner.reply('quick', quick=True); self.tick()
        self.owner.batch(total=3); self.tick()
        self.assertEqual([action for action, _ in self.owner.sent if action != 'next'], ['quick'])
        self.assertEqual((self.answers(), self.decisions), ([], []))
        self.assertFalse(any('PAUSE' in line for line in self.lines()), self.lines())

    def test_a_stop_that_comes_first_is_the_players_and_r_goes_out_after_it(self):
        self.tick()
        self.key(Qt.Key.Key_R)
        self.decision('set_piece', 7)          # the batch in flight brings a set piece before R could go out
        self.assertNotIn(('quick', {}), self.owner.sent)
        self.assertEqual(len(self.decisions), 1)
        self.screen.answer_native(7, {'taker': None})
        self.owner.reply('answer', events=[], frames=[], decision=None, event_count=4, over=False, exhausted=False)
        self.tick()
        self.assertEqual(self.owner.sent.count(('quick', {})), 1, 'R is not lost to the set piece')

    def test_a_refused_r_is_said_once_and_not_asked_again(self):
        self.tick()
        self.key(Qt.Key.Key_R)
        self.owner.batch(total=3); self.tick()
        self.owner.reply('quick', quick=False, reason='shoot-out'); self.tick()
        for _ in range(5):
            self.owner.batch(total=3); self.tick()
        self.assertEqual([action for action, _ in self.owner.sent if action != 'next'], ['quick'])
        self.assertEqual(self.failures, [])

    def test_the_quick_boards_have_the_banner_and_no_man_of_the_match(self):
        from goal2.ui.s20_board import COUNTERS, board
        full = {'final_score': [1, 0], 'statistics': {k: [1, 2] for k, _ in COUNTERS}, 'bars': [[3, 4], [5, 6]],
                'man_of_the_match': 9}
        quick = board([], 'full', True, final_board=full)
        self.assertTrue(quick['quick'])
        self.assertIsNone(quick['man_of_the_match'])
        self.assertEqual(board([], 'full', False, final_board=full)['man_of_the_match'], 9)


@requires.need(slow=True, modules=('PySide6',), files=('GOAL.DAT',))
class RealMatch(unittest.TestCase):
    """The real native match day under PyPy: R reaches the engine as the quick result and the boards are quick."""

    from goal2.tests.test_native_match_day_t170at import Window as _Window
    setUp, close_window, dispose, until, key, kickoff, open_match_day = (
        _Window.setUp, _Window.close_window, _Window.dispose, _Window.until, _Window.key, _Window.kickoff,
        _Window.open_match_day)
    del _Window

    def test_r_in_a_real_match_is_the_engines_own_quick_result_and_the_board_is_quick(self):
        from goal2.ui.native_half_time import NativeBenchStopScreen, NativeHalfTimeScreen
        from goal2.ui.native_review import NativeReviewScreen
        from goal2.ui.s16_choose import ChooseScreen
        from goal2.ui.s20_board import BoardScreen

        self.kickoff()
        pitch = self.day.pitch
        driver = pitch.controller.driver
        self.until(lambda: driver.frames)
        sent_at, send = [], driver._send

        def recording(action, **values):
            if action == 'quick':
                sent_at.append((len(driver.frames), len(driver.events)))
            send(action, **values)
        driver._send = recording
        self.key(Qt.Key.Key_R)
        self.assertTrue(driver.quick)
        boards = []

        def step():
            current = self.window.current()
            if current is pitch and pitch.stop_box.open:
                self.key(Qt.Key.Key_Return)
            elif isinstance(current, ChooseScreen):
                self.key(Qt.Key.Key_C)
            elif isinstance(current, (NativeHalfTimeScreen, NativeBenchStopScreen)) and current.phase == 'ready':
                self.key(Qt.Key.Key_Space)
            elif isinstance(current, BoardScreen):
                boards.append(current.data)
                self.key(Qt.Key.Key_N if current.save_summary else Qt.Key.Key_Return)
            elif type(current).__name__ == 'NativeTournamentScreen' or getattr(current, 'phase', None) == 'full':
                self.key(Qt.Key.Key_Return)   # [T401] S15's exit, the group's table
            elif type(current).__name__ == 'MenuScreen':
                self.key(Qt.Key.Key_Space)   # [T379] half time: S15's players, the bench
            elif isinstance(current, NativeReviewScreen) and current.phase == 'ready':
                self.key(Qt.Key.Key_Return)

        from goal2.tests.native_interval import ended
        self.until(lambda: ended(self.day), step=step, limit=900)
        self.assertIs(driver.quick_taken, True)
        self.assertNotIn('pause', [context for context, _ in driver.choices])
        self.assertFalse(any('PAUSE' in line for line in pitch.lines), pitch.lines)
        # [T385] the match is the one the engine plays when R is pressed at the same point and each stop gets the same answer
        reference = pypy_engine.call('goal2.tests.native_quick_reference:direct_quick_match', self.raw, sent_at[0], driver.choices)
        self.assertEqual([(e['kind'], e['minute'], list(e['score'])) for e in driver.events],
                         [(kind, minute, list(score)) for kind, minute, score in reference['events']])
        self.assertEqual(len(driver.frames), reference['frames'])
        self.assertEqual((reference['pressed'], reference['unused']), (True, []))
        self.assertTrue(boards)
        self.assertTrue(all(board['quick'] for board in boards))
        self.assertIsNone(boards[-1]['man_of_the_match'])


if __name__ == '__main__':
    unittest.main()
