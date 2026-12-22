"""[designed: T378] R on the native pitch gives the engine the original's quick result, and the boards are its boards.

[confirmed: the vendored `goal2/engine/original_match/match.py` `Match.answer` (`quick`: "the rest as a quick result (the
original's R key in play)") and `_extras` (R pressed at the next polls, 0791:92FC, the quick engine 0791:D733)] The engine takes
R only as a Play answer at a stop, so the pitch asks for an ordinary pause and answers it with `quick`. Before T378 the native
R only stopped painting frames: the watched engine played on to the end and the boards showed its statistics and man of the
match (review of 7d09ae0, finding 1).
"""
import unittest

from goal2.tests import requires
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

    def test_r_asks_for_a_pause_and_answers_it_with_the_quick_result(self):
        self.tick()
        self.key(Qt.Key.Key_R)
        self.assertTrue(self.screen.controller.quick)
        self.tick()
        self.owner.batch(total=3); self.tick()   # the next that was in flight returns: the pause goes out
        self.assertIn(('pause', {}), self.owner.sent)
        self.owner.reply('pause', paused=True); self.tick()
        self.decision('pause', 7)
        self.assertEqual(self.answers(), [{'quick': True}])
        self.assertEqual(self.decisions, [], 'the pause R asked for is not a stop the player sees')

    def test_a_stop_that_comes_first_is_the_players_then_the_pause_is_asked_again(self):
        self.tick()
        self.key(Qt.Key.Key_R)
        self.tick()
        self.owner.batch(total=3); self.tick()
        self.assertEqual(self.owner.sent.count(('pause', {})), 1)
        self.owner.reply('pause', paused=True); self.tick()
        self.decision('set_piece', 7)          # the engine's set piece came before the pause
        self.assertEqual(len(self.decisions), 1)
        self.assertEqual(self.answers(), [])
        self.screen.answer_native(7, {'taker': None})
        self.owner.reply('answer', events=[], frames=[], decision=None, event_count=4, over=False, exhausted=False)
        self.tick()
        self.owner.batch(total=4); self.tick()   # the next in flight returns: the second pause goes out
        self.assertEqual(self.owner.sent.count(('pause', {})), 2, 'R is not lost to the set piece')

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

    def test_r_in_a_real_match_answers_a_pause_with_the_quick_result_and_the_board_is_quick(self):
        from goal2.ui.native_half_time import NativeBenchStopScreen, NativeHalfTimeScreen
        from goal2.ui.native_review import NativeReviewScreen
        from goal2.ui.s16_choose import ChooseScreen
        from goal2.ui.s20_board import BoardScreen

        self.kickoff()
        pitch = self.day.pitch
        driver = pitch.controller.driver
        self.until(lambda: driver.frames)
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
            elif type(current).__name__ == 'MenuScreen':
                self.key(Qt.Key.Key_Space)   # [T379] half time: S15's players, the bench
            elif isinstance(current, NativeReviewScreen) and current.phase == 'ready':
                if current.title == 'Post-match review' and not boards:
                    current.show_statistics()
                else:
                    self.key(Qt.Key.Key_Return)

        self.until(lambda: self.day.phase == 'complete', step=step, limit=900)
        self.assertIn(('pause', {'quick': True}), driver.choices)
        self.assertTrue(boards)
        self.assertTrue(all(board['quick'] for board in boards))
        self.assertIsNone(boards[-1]['man_of_the_match'])


if __name__ == '__main__':
    unittest.main()
