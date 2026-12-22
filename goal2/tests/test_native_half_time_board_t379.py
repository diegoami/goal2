"""[designed: T379] Half time as the original: the board first, with the counters the match holds, then the match menu.

[confirmed: T156-R1 steps 118-124; t156-119-halftime-board.png; the vendored `Match._board` (DS:7B7E, DS:80F2/80F6) and
0791:0106 draw_match_summary] At half time the original shows its board with every counter and both bars; a key gives the
match menu, whose *players* opens the bench. Before T379 the native window opened the bench at once, and its board (from
S15's *match stats*) said "at full time" for all but bookings and red cards (review of 7d09ae0, findings 4 and 5).
"""
import unittest
from unittest.mock import patch

from goal2.tests import requires

requires.require(modules=('PySide6',), files=('GOAL.DAT',))

from goal2.tests import test_native_rename_screens_t353 as _screens


class Interval(unittest.TestCase):
    reach = _screens.Screens.reach

    def pushed_during(self, context):
        from goal2.ui.window import Window
        pushed = []
        original = Window.push

        def push(window, screen):
            pushed.append(screen)
            return original(window, screen)

        with patch.object(Window, 'push', push):
            case, page, image, data, packet = self.reach(context)
        return pushed[pushed.index(page) + 1:] if page in pushed else pushed, page, image

    def test_half_time_shows_the_board_with_the_match_counters_then_the_menu_then_the_bench(self):
        from goal2.engine.original_match.match import BARS, STATS, STAT_NAMES
        from goal2.ui.s15_match_menu import MenuScreen
        from goal2.ui.s20_board import BoardScreen

        after, page, image = self.pushed_during('half_time')
        self.assertEqual([type(s) for s in after[:2]], [MenuScreen, BoardScreen])
        board = after[1]
        self.assertEqual(board.phase, 'half')
        stats = [image.rd(STATS + k, 1) for k in range(20)]
        from goal2.ui.s20_board import COUNTERS
        held = {name: [stats[k], stats[10 + k]] for k, name in enumerate(STAT_NAMES)}
        self.assertEqual(board.data['counters'], {key: held[key] for key, _ in COUNTERS})
        self.assertEqual(board.data['bars'], [[image.rd(at), image.rd(at + 2)] for at in BARS])
        self.assertIsNone(board.data['man_of_the_match'])
        self.assertNotIn('at full time', [text for row in board.stat_rows for text in row])

    def test_a_pause_opens_its_bench_directly(self):
        from goal2.ui.s20_board import BoardScreen
        after, page, image = self.pushed_during('pause')
        self.assertFalse(any(isinstance(s, BoardScreen) for s in after))


class BoardData(unittest.TestCase):
    def test_a_stop_board_fills_the_counters_and_bars_and_names_no_man_of_the_match(self):
        from goal2.ui.s20_board import COUNTERS, board
        stop = {'statistics': {k: [1, 2] for k, _ in COUNTERS}, 'bars': [[3, 4], [5, 6]]}
        values = board([], 'half', False, stop_board=stop)
        self.assertEqual(values['counters'], {k: [1, 2] for k, _ in COUNTERS})
        self.assertEqual(values['bars'], [[3, 4], [5, 6]])
        self.assertIsNone(values['man_of_the_match'])
        self.assertIsNone(board([], 'half', False)['counters']['shots'], 'without a stop board, as before')


if __name__ == '__main__':
    unittest.main()
