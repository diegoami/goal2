"""[confirmed: m244-world-qualifying-a.png, t156-230-tournament-championship.png; designed: owner, 2026-12-05, #1077; T321]
S12's tabs at the foot on every display: the display tabs on the right and the continent tabs on the left, as the
original's buttons are, each with its cue on the row above it (T278, #679: a cue stays with its control), and the table
and the matches between the band and the cues.

Visited on the Python route's S12 (the T211b harness: a played round of a career from .cache, skipped without it), on
Qualifying and on Finals. The native route's displays share this layout (goal2/ui/native_tournament.py); its bracket is
test_ui_native_bracket_t320's.
"""
import unittest

from goal2.tests import requires
from goal2.tests.test_ui_grid_screens_t211b import Base

requires.require(modules=("PySide6",))

from PySide6.QtCore import QPoint  # noqa: E402

from goal2.tests.test_ui_boards_t178 import career, played_round  # noqa: E402
from goal2.ui import cells, panels, s12_tournament  # noqa: E402
from goal2.ui.s12_tournament import TournamentScreen  # noqa: E402


class Foot(Base):
    def make(self, window):
        model = played_round(career())
        window.open_career(model)
        return window.push(TournamentScreen(window, model))

    def test_the_choices_are_the_originals_boxes_and_a_click_takes_them(self):
        """[confirmed: 1771:958D, `view_column`, `continent_row`; t156-227-tournament-europe.png; T418] The displays at the foot on the right, the continents on the left."""
        window, screen = self.canonical(self.make)
        cell, row = cells.cell_w(screen), cells.row_px(screen)
        for display in (0, 1):
            screen.choose_display(display)
            lines = screen.area.shown_text().splitlines()
            for tabs, places in ((screen.display_tabs, panels.DISPLAY_TABS), (screen.continent_tabs, [panels.CONTINENT_TABS[number] for number, _ in s12_tournament.TABS])):
                for tab, (at, col, cols) in zip(tabs, places):
                    self.assertEqual((round(tab.y() / row), round(tab.x() / cell), round(tab.width() / cell)), (at, col, cols))
                    self.assertEqual(lines[at][col:col + cols].strip(), tab.words, "the box's words are the choice's")
                    self.assertEqual((lines[at][col - 1], lines[at][col + cols]), ("│", "│"))
            self.assertEqual([tab.on for tab in screen.display_tabs], [i == display for i in range(3)])
        for i, tab in enumerate(screen.continent_tabs):
            tab.clicked.emit()
            self.assertEqual(screen.tab, i)
            self.assertEqual([one.lit.lit > 0 for one in screen.continent_tabs], [j == i for j in range(4)])
        screen.display_tabs[2].clicked.emit()
        self.assertEqual(screen.display, 2)


if __name__ == "__main__":
    unittest.main()
