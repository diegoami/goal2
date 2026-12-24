"""[designed: T381] Match-day wording as the original's or in plain words (review of 7d09ae0, findings 7, 8, 10, 12, 14, 15).

- S16's header and the post-match review name the home side (side B) first [confirmed: t156-043-captain.png; F031 Venue].
- A stop's commentary line is in words, never a context identifier, and an answered stop is one line.
- The board's possession and territory are drawn as 0791:006C draws them: 24 cells, LOW16(second x 24) // the wrapped sum in
  team 1's colour [confirmed: goal2-archaeology static/goal-exe/named/seg_0791_01.c, T123's port], with no number shown.
- The rearranged friendly's picker lists names, not internal country numbers.
- S04's line-up prints the left-side codes in lower case, as the rest of goal2 [designed: owner #283, kept 2026-12-22].
- Esc on the pitch, when the engine already holds a stop the display has not reached, is kept and sent after it.
"""
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from goal2.tests import requires

requires.require(modules=('PySide6',))


class Words(unittest.TestCase):
    def test_a_stops_line_is_in_words_and_never_an_identifier(self):
        from goal2.ui.s17_pitch import commentary_line
        line = lambda context: commentary_line({'kind': 'decision', 'minute': 36, 'data': {'context': context}})
        self.assertEqual(line('set_piece'), '36′ ── SET PIECE TAKER: your answer')
        self.assertEqual(line('post_match'), '36′ ── MATCH REVIEW: your answer')
        self.assertNotIn('_', line('some_future_stop'))

    def test_the_bar_cells_follow_0791_006c(self):
        from goal2.ui.s20_board import summary_bar
        self.assertEqual(summary_bar(699, 555), 555 * 24 // 1254)
        self.assertEqual(summary_bar(10, 0), 0)
        self.assertEqual(summary_bar(0, 10), 24)
        self.assertIsNone(summary_bar(0, 0))
        self.assertIsNone(summary_bar(0xFFFF, 1), 'the sum wraps to 0: the original writes nothing')
        self.assertEqual(summary_bar(1000, 3000), ((3000 * 24) & 0xFFFF) // 4000, 'the product keeps its low word')

    def test_the_review_names_the_home_side_first(self):
        from goal2.ui.native_review import NativeReviewScreen
        label = MagicMock()
        stub = SimpleNamespace(names=('Poland', 'Holland'), score=label, score_pair=lambda view: [1, 2])
        NativeReviewScreen.show_score(stub, None)
        label.setText.assert_called_once_with('Holland 2–1 Poland')

    def test_s16_names_the_home_side_first(self):
        from goal2.ui.held_prematch import HeldPrematchFlow
        names = [''] * 129
        names[4], names[20] = 'Poland', 'Holland'
        view = SimpleNamespace(eleven=[1, 2], captain_choices=[1, 2])
        stub = SimpleNamespace(model=SimpleNamespace(held_block_reason='', snapshot=view, state=None, card=None,
                                                     goaldat=SimpleNamespace(country_names=names)),
                               fixture=SimpleNamespace(side_a=20, side_b=4), window=MagicMock(), kick_off=None)
        with patch('goal2.ui.s16_choose.ChooseScreen') as choose, patch('goal2.ui.s17_pitch.suggested_captain',
                                                                       return_value=1):
            HeldPrematchFlow.play(stub, None)
        self.assertEqual(choose.call_args.kwargs['match'], 'Poland v Holland')


class Screens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from goal2.ui import theme
        cls.app = QApplication.instance() or QApplication([])
        theme.install(cls.app)

    def window(self):
        import tempfile
        from pathlib import Path
        from goal2.desktop import data_setup
        from goal2.ui.window import Window
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        window = Window(data_setup.paths(Path(folder.name)))
        self.addCleanup(window.close)
        return window

    def test_the_picker_lists_names_only(self):
        from goal2.ui.s11_opponent import OpponentScreen
        screen = OpponentScreen(self.window(), [(12, 'Belgium'), (27, 'Wales')], lambda number: None)
        self.assertEqual(screen.shown_rows(), [('Belgium',), ('Wales',)])

    def board(self, goals=0, bars=((699, 555), (0, 0)), phase='full'):
        from goal2.ui.s20_board import COUNTERS, BoardScreen, board
        full = {'final_score': [1, 0], 'statistics': {k: [1, 2] for k, _ in COUNTERS}, 'bars': [list(b) for b in bars],
                'man_of_the_match': None}
        events = [dict(kind='goal', minute=m, score=[0, m], data=dict(team=1, player=1)) for m in range(1, goals + 1)]
        kits = SimpleNamespace(colour=lambda team: ('#ff5555', '#ffffff')[team])
        model = SimpleNamespace(goaldat=SimpleNamespace(player_names=[''] * 10, player_initials=[''] * 10), state=None)
        window = self.window()
        window.resize(1440, 1080)
        screen = window.push(BoardScreen(window, model, ['One', 'Two'], 'FRIENDLY', phase, board(events, phase, False, final_board=full),
                                         lambda note: None, kits))
        window.show()
        self.app.processEvents()
        return screen

    def test_the_board_draws_its_bars_and_prints_no_count(self):
        screen = self.board()
        self.assertEqual(screen.bar_cells, [10, None])
        possession = screen.bar_labels[0].text()
        self.assertEqual(possession.count('█'), 24)
        self.assertNotIn('699', possession)
        self.assertNotIn('decoded', possession)

    def test_the_bars_stand_under_the_originals_scale(self):
        """[T390, #1189; confirmed: t156-119-halftime-board.png] 50 over the middle of both bars, which stand one above the other;
        with long scorer lists they stand side by side, each under its own scale."""
        from goal2.ui.cells import cell_w
        from goal2.ui.s20_board import BAR_CELLS, BAR_SCALE
        self.assertEqual((len(BAR_SCALE), BAR_SCALE.index('50')), (BAR_CELLS + 2, BAR_CELLS // 2))
        for goals, scales in ((0, 1), (9, 2)):
            with self.subTest(goals=goals):
                screen = self.board(goals, bars=((699, 555), (420, 700)))
                self.assertEqual([scale.text() for scale in screen.bar_scales], [BAR_SCALE] * scales)
                boxes = [label.geometry() for label in screen.bar_labels]
                for number, box in enumerate(boxes):
                    scale = screen.bar_scales[number if scales == 2 else 0]
                    cell = cell_w(scale)
                    self.assertAlmostEqual(box.right() - BAR_CELLS * cell, scale.geometry().left() + cell, delta=2)   # the bar's first cell
                    self.assertAlmostEqual(box.right() + cell, scale.geometry().right(), delta=2)
                    self.assertGreaterEqual(box.top(), scale.geometry().bottom())
                self.assertEqual(boxes[0].top() == boxes[1].top(), scales == 2)

    def test_a_board_without_bars_has_no_scale(self):
        screen = self.board(phase='half')
        self.assertEqual((screen.bar_scales, screen.bar_cells), ([], [None, None]))


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class LineUp(unittest.TestCase):
    def test_s04s_line_up_prints_left_side_codes_in_lower_case(self):
        from goal2.core import views
        from goal2.desktop.native_team_info import read_card
        from goal2.engine.original_match.image import Image
        from goal2.game.roles import LEFT
        from goal2.tests.test_prematch_preview_t170s import reference_raw
        image = Image.from_bytes(reference_raw())
        memory = views.Memory(image)
        checked = 0
        for country in range(1, 129):
            rows = views.squad(memory, country)[:11]
            codes = read_card(image, country)['eleven']
            for row, code in zip(rows, codes):
                self.assertEqual(code, row['code'].lower() if row['position'] in LEFT else row['code'])
                checked += row['position'] in LEFT
        self.assertGreater(checked, 0, 'some eleven has a left-side player')


class KeptEscape(unittest.TestCase):
    """Esc while the engine holds a stop the display has not reached: kept, said, and sent after that stop."""
    from goal2.tests import test_native_pitch_t170ad as _t170ad
    _base = _t170ad.WindowControls
    setUpClass = classmethod(_base.setUpClass.__func__)
    setUp, dispose, key, tick, decision = _base.setUp, _base.dispose, _base.key, _base.tick, _base.decision
    del _base, _t170ad

    def test_esc_before_a_held_set_piece_is_sent_after_it(self):
        from PySide6.QtCore import Qt
        from goal2.ui.native_pitch import BENCH_LATER
        self.tick()
        self.decision('set_piece', 7)              # the engine stops for a taker the display has delivered
        self.key(Qt.Key.Key_Escape)
        driver = self.screen.controller.driver
        self.assertEqual(driver.pause_requests, 0)
        self.assertTrue(self.screen.controller.bench_retry)
        self.assertEqual(self.screen.controller.note, BENCH_LATER)
        self.screen.answer_native(7, {'taker': None})
        self.owner.reply('answer', events=[], frames=[], decision=None, event_count=4, over=False, exhausted=False)
        self.tick()
        self.assertEqual(driver.pause_requests, 1, 'the kept Esc asks for its pause once the stop is answered')
        self.assertFalse(self.screen.controller.bench_retry)


if __name__ == '__main__':
    unittest.main()
