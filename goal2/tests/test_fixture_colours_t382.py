"""[designed: T382] S11's and S12's colour roles as the original's (review of 7d09ae0, finding 11).

[confirmed: t156-224-fixture-list.png; t156-227-tournament-europe.png; t156-228-tournament-americas.png;
m244-tournament-group-f.png; m244-tournament-group-g.png] The managed country is white, the other countries of its continent
yellow, another continent's cyan; on the fixture list a friendly's kind is magenta and a qualifier's grey. Before T382 goal2
drew the managed country's rows yellow and every other row white.
"""
import tempfile
import unittest
from pathlib import Path

from goal2.tests import requires

requires.require(modules=('PySide6',))

from goal2.ui import theme  # noqa: E402


class Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        theme.install(cls.app)

    def screen(self, listing):
        from goal2.desktop import data_setup
        from goal2.ui.s11_fixtures import FixturesScreen
        from goal2.ui.window import Window
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        window = Window(data_setup.paths(Path(folder.name)))
        self.addCleanup(window.close)
        model = type('Model', (), {'fixture_list': lambda self, country=None: listing})()
        return window.push(FixturesScreen(window, model))

    def test_the_managed_country_is_white_the_others_yellow_and_the_kinds_coloured(self):
        rows = [dict(fixture_id=1, own=False, watch=False, kind=1, kind_name='friendly', first=11, second=12,
                     first_name='Russia', second_name='R.C.S'),
                dict(fixture_id=2, own=True, watch=True, kind=2, kind_name='qualifying', first=20, second=13,
                     first_name='Holland', second_name='Cyprus')]
        screen = self.screen(dict(round=2, country=None, rows=rows, managed=20))
        friendly, mine = ([text.attribute for text in (row.first, row.second, row.kind)] for row in screen.rows[:2])
        self.assertEqual(friendly, [14, 14, 5])
        self.assertEqual(mine, [15, 14, 7])

    def test_a_country_of_another_continent_has_its_colour(self):
        """[confirmed: 1771:0E24; F007] The countries are numbered by continent, 32 each. [T416, #1240]"""
        rows = [dict(fixture_id=1, own=False, watch=False, kind=1, kind_name='friendly', first=first, second=second, first_name='A', second_name='B')
                for first, second in ((1, 32), (33, 64), (65, 96), (97, 128))]
        screen = self.screen(dict(round=2, country=None, rows=rows, managed=20))
        self.assertEqual([(row.first.attribute, row.second.attribute) for row in screen.rows[:4]], [(14, 14), (3, 3), (2, 2), (12, 12)])


from goal2.tests.test_ui_desk_t164 import CAREER, holland, tearDownModule  # noqa: F401,E402  (their career cache)


@CAREER
class Tournament(unittest.TestCase):
    def test_the_managed_country_white_its_continent_yellow_another_cyan(self):
        from PySide6.QtWidgets import QApplication
        from goal2.desktop import data_setup
        from goal2.ui.s12_tournament import TournamentScreen
        from goal2.ui.window import Window
        app = QApplication.instance() or QApplication([])
        theme.install(app)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        window = Window(data_setup.paths(Path(folder.name)))
        self.addCleanup(window.close)
        model = holland()
        window.open_career(model)
        screen = window.push(TournamentScreen(window, model))
        own = model.state.managed_country
        group = screen.shown_group()
        inks = {data["country"]: row.name.attribute for row, data in zip(screen.table_rows, group["rows"])}
        self.assertEqual(inks.pop(own), 15)
        self.assertEqual(set(inks.values()), {14})
        for tab, ink in ((1, 2), (2, 3), (3, 12)):                 # Africa green, America cyan, Asia red [confirmed: 1771:0E24; T418]
            screen.choose_continent(tab)
            other = screen.shown_group()
            if other is not None:
                self.assertEqual({row.name.attribute for row, _ in zip(screen.table_rows, other["rows"])}, {ink})


if __name__ == '__main__':
    unittest.main()
