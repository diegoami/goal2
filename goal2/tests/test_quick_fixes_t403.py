"""T403: the level of difficulty (#1224), the bench's key line (#1226), whole letters and the arrow sign (#1227, points 1 and 2), F2 and Space on the
desk (#1231), and the tournament's Finals and Championship before they are reached (#1232)."""
import re
from types import SimpleNamespace
import unittest

from goal2.tests import requires

requires.require(modules=('PySide6',), files=('GOAL.DAT',))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

from goal2.game import difficulty


class Difficulty(unittest.TestCase):
    def test_the_words_are_those_recorded_from_the_original(self):
        """[confirmed: E031 C13-C13d; t156-005-country-holland.png, 14th in the world and 3rd in Europe]"""
        self.assertEqual(difficulty.rating(14, 3, 1), 117)
        self.assertEqual(difficulty.level(14, 3, 1), 'SIMPLE')
        self.assertEqual((difficulty.level(1, 1, 1), difficulty.level(128, 32, 4)), ('TOO EASY', 'IMPOSSIBLE'))


class Browser(unittest.TestCase):
    from goal2.tests.test_ui_native_new_career_t328 import App as _App
    setUp, window, close, key = _App.setUp, _App.window, _App.close, _App.key
    to_country_screen, highlight = _App.to_country_screen, _App.highlight
    setUpClass = classmethod(_App.setUpClass.__func__)
    del _App

    def test_the_country_browser_shows_the_level_of_the_highlighted_country(self):
        import shutil
        shutil.copyfile(requires.CACHE / 'GOAL.DAT', self.target.goal_dat)
        window = self.window()
        screen = self.to_country_screen(window)
        found = {}
        for name in ('Germany', 'Holland', 'Denmark', 'Italy', 'Costa Rica'):
            self.highlight(screen, name)
            found[name] = screen.level.text()
        self.assertEqual(found, {'Germany': 'TOO EASY', 'Holland': 'SIMPLE', 'Denmark': 'SIMPLE', 'Italy': 'EASY TASK',
                                 'Costa Rica': 'QUITE EASY'})
        self.assertTrue(screen.level.isVisible())
        self.assertTrue(any(label.text() == 'level of difficulty :' and label.isVisible() for label in screen.findChildren(QLabel)))


class KeyLines(unittest.TestCase):
    """Every screen of a stopped match at 1440 x 1080: no key is joined to its word."""
    from goal2.tests.test_native_rename_screens_t353 import Screens as _Screens
    reach = _Screens.reach
    del _Screens

    def spaced(self, case, what):
        screen = case.win.current()
        layout = screen.key_layout
        case.app.processEvents()
        gap, breaks, joined = layout.plan(screen.key_bar.width())
        self.assertFalse(joined, (what, type(screen).__name__, screen.key_texts()))
        self.assertTrue(breaks, (what, type(screen).__name__, screen.key_texts()))

    def test_the_benches_the_menu_and_the_board_keep_their_spaces(self):
        from goal2.tests.native_interval import to_bench
        for context in ('pause', 'half_time', 'substitution', 'extra_time'):
            case, page, image, data, packet = self.reach(context)
            case.win.resize(1440, 1080)
            self.spaced(case, context)
            to_bench(case.win, case.key)
            self.assertIs(case.win.current(), page)
            self.spaced(case, context)
            for keys in ((Qt.Key.Key_Return,), (Qt.Key.Key_Down,) * 12, (Qt.Key.Key_Right,), (Qt.Key.Key_Left,)):
                for key in keys:                        # a player marked, a reserve, the other side
                    case.key(key)
                self.spaced(case, (context, keys[0]))
            case.key(Qt.Key.Key_Escape)
            self.spaced(case, (context, 'menu'))
            case.key(Qt.Key.Key_Escape)


class Letters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def lowest(self, title):
        """The lowest row of the title's picture with ink in it, and the baseline."""
        from PySide6.QtGui import QImage
        title.setStyleSheet('background: #000000;')
        picture = title.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
        ink = [y for y in range(picture.height()) if any(picture.pixel(x, y) & 0xFFFFFF for x in range(picture.width()))]
        return max(ink), picture.height()

    def test_a_tail_hangs_under_the_letters_with_and_without_a_row_for_it(self):
        from goal2.ui import theme
        from goal2.ui.stencil import StencilTitle
        cell = theme.CELL_H
        for text, rows, given in (('History', 3, 4), ('Players', 3, 4), ('Championship', 2, 2), ('European', 2, 2), ('World cup', 3, 3)):
            with self.subTest(text=text):
                tailed, plain = StencilTitle(text, rows), StencilTitle(re.sub('[gpy]', 'n', text), rows)
                for title in (tailed, plain):
                    title.resize(900, given * cell)
                low, height = self.lowest(tailed)
                base = round(tailed.ink_box().height())
                self.assertLess(low, height)
                self.assertGreater(low, base + 2, 'the letters end at the baseline')
                self.assertLessEqual(self.lowest(plain)[0], round(plain.ink_box().height()))
                if given > rows:
                    self.assertEqual(tailed.ink_box().height(), plain.ink_box().height())    # no smaller with a row to spare

    def test_no_screen_draws_the_double_arrow_the_font_has_no_picture_for(self):
        from pathlib import Path
        import goal2.ui
        for path in Path(goal2.ui.__path__[0]).glob('*.py'):
            for number, line in enumerate(path.read_text(encoding='utf8').split('\n'), 1):
                self.assertNotRegex(line, r'captions=\([^)]*↔', f'{path.name}:{number}')


class Desk(unittest.TestCase):
    from goal2.tests.test_ui_native_desk_play_t170bc import Play as _Play
    setUp, close_window, key, open_desk = _Play.setUp, _Play.close_window, _Play.key, _Play.open_desk
    del _Play

    def test_f2_opens_the_name_and_space_leaves_the_cursor(self):
        from goal2.tests.test_native_desk_t170ba import reference_raw
        desk = self.open_desk(reference_raw())
        play = next(i for i, option in enumerate(desk.options) if option.enter == 'Play next game')
        desk.highlight(play)
        self.key(Qt.Key.Key_Space)
        self.assertIsNot(self.window.current(), desk)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.assertEqual((desk.cursor, desk.enter_hint_text()), (play, 'Play next game'))
        self.key(Qt.Key.Key_F2)
        self.assertTrue(desk.naming)
        self.key(Qt.Key.Key_F2)
        self.assertTrue(desk.naming)
        self.key(Qt.Key.Key_Escape)
        self.assertFalse(desk.naming)
        self.assertEqual(desk.cursor, play)


class Tournament(unittest.TestCase):
    """[confirmed: t156-229-tournament-finals.png, t156-230-tournament-championship.png] A career whose finals have not come."""
    from goal2.tests.test_ui_native_desk_play_t170bc import Play as _Play
    setUp, close_window, key, open_desk = _Play.setUp, _Play.close_window, _Play.key, _Play.open_desk
    del _Play

    def test_finals_and_championship_are_an_empty_table_and_a_bracket_of_places(self):
        from goal2.tests.test_native_desk_t170ba import reference_raw
        self.open_desk(reference_raw()).tournament()
        screen = self.window.current()
        self.assertFalse(screen.model.world)
        self.assertEqual((screen.display, screen.model.finals_count), (0, 0))
        words = lambda: ' '.join(label.text() for label in screen.findChildren(QLabel) if label.isVisible())
        self.key(Qt.Key.Key_Right)
        self.assertEqual(screen.table_heading.text().lower().strip('-'), 'group a · finals')
        self.assertTrue(screen.header.isVisible())
        self.assertEqual(screen.table(), [])
        self.assertEqual(screen.matches(), [])
        self.key(Qt.Key.Key_Down)
        self.assertEqual(screen.table_heading.text().lower().strip('-'), 'group b · finals')
        self.key(Qt.Key.Key_Down)
        self.assertEqual(screen.table_heading.text().lower().strip('-'), 'group a · finals')       # two groups, round and round
        self.assertNotIn('native', words().lower())
        self.key(Qt.Key.Key_Right)
        shown = re.sub('<[^>]+>', '', ' '.join(row.text() for row in screen.bracket_rows)).replace('&nbsp;', ' ')
        self.assertEqual(re.findall(r'(?:winner|second):group [A-H]', shown),
                         ['winner:group A', 'second:group B', 'winner:group B', 'second:group A'])
        self.assertIn('third', shown)
        self.assertEqual(screen.bracket_scorer_lines(), ['1)', '2)', '3)'])
        self.assertNotIn('native', words().lower())
        self.key(Qt.Key.Key_Left)
        self.key(Qt.Key.Key_Left)
        self.assertEqual(len(screen.table()), 4)                # the qualifying table again

    def test_the_world_cups_places_stand_in_the_order_of_the_original(self):
        """[confirmed: opengoal2 98663526, globals.pas, packed_2EF4] From the top: A-H, B-G, C-F, D-E, E-D, F-C, G-B, H-A."""
        from goal2.ui.native_tournament import PLACES
        self.assertEqual([tuple(name[-1] for name in PLACES[True][slot]) for slot in range(1, 9)],
                         [tuple(pair) for pair in ('AH', 'BG', 'CF', 'DE', 'ED', 'FC', 'GB', 'HA')])

    def test_no_text_of_a_screen_says_native(self):
        """The player's words, not the program's: string literals shown by the tournament."""
        from pathlib import Path
        from goal2.ui import native_tournament
        for line in Path(native_tournament.__file__).read_text(encoding='utf8').split('\n'):
            self.assertNotRegex(line, r"""f?'[^']*[Tt]he native [^']*'""")


if __name__ == '__main__':
    unittest.main()
