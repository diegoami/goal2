"""T402 (#1225, #1228): the round's results name their competition and round on the native route, and PgUp, PgDn, Home and End
move the long lists as in the original."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from goal2.tests import requires

requires.require(modules=('PySide6',), files=('GOAL.DAT',))

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from goal2.ui.list_keys import PAGE_KEYS, scroll, turn_page

UP, DOWN, HOME, END = PAGE_KEYS


def original_scroll(line, top, page, count, key):
    """[confirmed: opengoal2 98663526, src/pascal/utility.pas, `scroll_list`] Its four branches, one-based as there."""
    if key == UP:
        if top > 1:
            return (line, top - page) if page + 1 <= top else (line, 1)
        return 1, top
    if key == DOWN:
        if top + page - 1 < count:
            return (line, top + page) if page * 2 + top <= count else (line, count - page + 1)
        return min(count, page), top
    if key == HOME:
        return 1, 1
    return min(page, count), max(1, -page + 1 + count)


def original_country_page(line, top, key):
    """[confirmed: manage.pas, `country_list_screen` 1771:25EA ff.] 128 countries, sixteen on a page."""
    if key == UP:
        return line, top - 16 if top > 16 else top
    if key == DOWN:
        return line, top + 16 if top < 113 else top
    return (1, 1) if key == HOME else (16, 113)


class Rules(unittest.TestCase):
    def test_a_sliding_list_moves_as_the_originals(self):
        for count in (1, 7, 16, 17, 31, 32, 33, 48, 107, 768):
            for top in range(1, max(1, count - 15) + 1):
                for line in (1, 2, 9, 16):
                    if top + line - 1 > count:
                        continue
                    for key in PAGE_KEYS:
                        new_line, new_top = original_scroll(line, top, 16, count, key)
                        got = scroll(top + line - 2, top - 1, 16, count, key)
                        self.assertEqual(got, (new_top + new_line - 2, new_top - 1), (count, top, line, key))
        self.assertEqual(scroll(0, 0, 16, 0, END), (0, 0))

    def test_a_paged_list_moves_as_the_originals_countries(self):
        for index in range(128):
            for key in PAGE_KEYS:
                line, top = original_country_page(index % 16 + 1, index // 16 * 16 + 1, key)
                self.assertEqual(turn_page(index, 16, 128, key), top + line - 2, (index, key))
        self.assertEqual(turn_page(35, 20, 47, DOWN), 46)       # a filtered pool: the last page is short
        self.assertEqual(turn_page(46, 20, 47, DOWN), 46)
        self.assertEqual(turn_page(0, 20, 0, END), 0)


class Results(unittest.TestCase):
    def test_the_banner_is_the_desks_for_a_championship_and_a_world_cup(self):
        from goal2.ui.native_desk import NativeDeskScreen
        view = lambda stage, word: SimpleNamespace(stage=stage, year=1994, stage_word=word, team=SimpleNamespace(continent='Asia'))
        self.assertEqual(NativeDeskScreen._competition(view(2, ' QUALIFYING ')), dict(year=1994, name='Asian Championship', phase='QUALIFYING'))
        self.assertEqual(NativeDeskScreen._competition(view(5, 'QUALIFYING')), dict(year=1994, name='World Cup', phase='QUALIFYING'))
        self.assertEqual(NativeDeskScreen._competition(view(8, 'FINALS'))['name'], 'World Cup')


class Career(unittest.TestCase):
    """The pages of a native career, opened from its desk."""
    from goal2.tests.test_ui_native_desk_play_t170bc import Play as _Play
    setUp, close_window, key, until, open_desk = _Play.setUp, _Play.close_window, _Play.key, _Play.until, _Play.open_desk
    del _Play

    def desk(self):
        from goal2.tests.test_native_desk_t170ba import reference_raw
        return self.open_desk(reference_raw())

    def opened(self, open_page):
        before = self.window.current()
        open_page()
        self.assertIsNot(self.window.current(), before)
        return self.window.current()

    def places(self, screen, place):
        found = []
        for key in (END, UP, UP, HOME, DOWN, DOWN, DOWN):
            self.key(key)
            found.append(place(screen))
        return found

    def test_team_info_turns_its_pages_of_sixteen(self):
        screen = self.opened(self.desk().team_info)
        self.assertEqual(self.places(screen, lambda s: s.index), [127, 111, 95, 0, 16, 32, 48])
        self.assertEqual(screen.visible_names()[0], screen.order[48][1])

    def test_the_pool_turns_its_pages_and_the_squad_goes_to_its_ends(self):
        screen = self.opened(self.desk().select_squad)
        last = len(screen.rows()) - 1
        self.assertEqual(self.places(screen, lambda s: s.cursor['squad']), [last, 0, 0, 0, last, last, last])
        self.key(Qt.Key.Key_Right)
        self.assertEqual(self.places(screen, lambda s: s.cursor['pool']), [79, 59, 39, 0, 20, 40, 60])
        self.assertEqual(screen.page(), 3)

    def test_the_fixture_list_slides_by_a_page_and_to_its_ends(self):
        from goal2.ui.s11_fixtures import FixturesScreen
        names = [f'Country {n}' for n in range(60)]
        rows = [dict(fixture_id=n, own=n == 59, watch=False, kind=2, kind_name='qualifying', first=n, second=n + 60, first_name=names[n],
                     second_name='Other') for n in range(60)]
        self.desk()
        screen = self.window.push(FixturesScreen(self.window, SimpleNamespace(
            fixture_list=lambda country=None: dict(round=1, country=None, rows=rows, managed=59))))
        self.assertEqual(self.places(screen, lambda s: (s.index, s.top)), [(59, 44), (43, 28), (27, 12), (0, 0), (16, 16), (32, 32), (44, 44)])
        self.key(DOWN)
        self.assertEqual((screen.index, screen.shown_rows()[-1][1]), (59, 'Country 59'))        # your own match, in five keys and not in 59

    def test_a_native_rounds_results_show_the_banner_and_the_round_before_and_after(self):
        from goal2.desktop.native_desk_fixtures import read
        from goal2.ui.s14_round import RoundScreen
        desk = self.desk()
        expected = desk._competition(desk.model.desk_view())
        number = read(desk.model.campaign)['round']
        desk.highlight(next(i for i, option in enumerate(desk.options) if option.enter == 'Play next game'))
        self.key(Qt.Key.Key_Return)
        day = desk.native_round
        self.until(lambda: day.phase == 'before_results')
        board = self.window.current()
        self.assertIsInstance(board, RoundScreen)

        def shown(screen):
            return screen.banner.isVisible(), screen.banner.text(), screen.round_label.text()
        self.assertEqual(shown(board), (True, desk.banner.text(), f'round {number}'))
        self.assertIn(str(expected['year']), board.banner.text())
        # the board after the match is the same screen with the same two values: `open_boundary_results`
        with patch.object(day.results, 'after', return_value=dict(round=number, match=dict(day.results.before['match'], score=(1, 0)), results=[])):
            self.window.pop()
            day.open_boundary_results(None)
        self.assertEqual(shown(self.window.current()), (True, desk.banner.text(), f'round {number}'))


class NewCareer(unittest.TestCase):
    from goal2.tests.test_ui_native_new_career_t328 import App as _App
    setUp, window, close, key, to_country_screen = _App.setUp, _App.window, _App.close, _App.key, _App.to_country_screen
    setUpClass = classmethod(_App.setUpClass.__func__)
    del _App

    def test_the_country_browser_turns_its_pages_but_not_while_a_name_is_typed(self):
        import shutil
        shutil.copyfile(requires.CACHE / 'GOAL.DAT', self.target.goal_dat)
        window = self.window()
        screen = self.to_country_screen(window)
        found = []
        for key in (HOME, DOWN, END, UP, HOME):
            self.key(window, key)
            found.append(screen.index)
        self.assertEqual(found, [0, 16, 127, 111, 0])
        self.key(window, Qt.Key.Key_Return)
        self.assertTrue(screen.naming)
        self.key(window, END)
        self.assertEqual(screen.index, 0)


if __name__ == '__main__':
    unittest.main()
