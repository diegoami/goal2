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
from goal2.ui import cells, s12_tournament  # noqa: E402
from goal2.ui.s12_tournament import TournamentScreen  # noqa: E402


class Foot(Base):
    def make(self, window):
        model = played_round(career())
        window.open_career(model)
        return window.push(TournamentScreen(window, model))

    @staticmethod
    def top(screen, widget):
        return widget.mapTo(screen, QPoint(0, 0)).y()

    def row(self, screen, widget):
        return round(widget.mapTo(screen.body_area, QPoint(0, 0)).y() / cells.cell_h(screen.body_area))

    def test_the_tabs_and_their_cues_sit_at_the_foot_on_qualifying_and_finals(self):
        window, screen = self.canonical(self.make)
        for display in (0, 1):
            with self.subTest(display=s12_tournament.DISPLAYS[display]):
                screen.choose_display(display)
                window.repaint()
                self.app.processEvents()
                for tab in screen.display_tabs + screen.continent_tabs:
                    self.assertEqual(self.row(screen, tab), s12_tournament.TABS_AT, "every tab on the foot row")
                right = max(tab.mapTo(screen, QPoint(tab.width(), 0)).x() for tab in screen.continent_tabs)
                left = min(tab.mapTo(screen, QPoint(0, 0)).x() for tab in screen.display_tabs)
                self.assertLess(right, left, "the continent tabs on the left, the display tabs on the right")
                for hint, tabs in ((screen.display_hint, screen.display_tabs),
                                   (screen.continent_hint, screen.continent_tabs)):
                    self.assertEqual(self.row(screen, hint), s12_tournament.TABS_AT - 1, "the cue on the row above")
                    self.assertEqual(hint.mapTo(screen, QPoint(0, 0)).x(), tabs[0].mapTo(screen, QPoint(0, 0)).x(),
                                     "the cue starts over its first tab")
                for panel in (screen.table_panel, screen.matches_panel):
                    bottom = panel.mapTo(screen, QPoint(0, panel.height())).y()
                    self.assertLessEqual(bottom, self.top(screen, screen.display_hint), "the frames end above the cues")
                    self.assertLess(self.top(screen, screen.corner) + screen.corner.height(), self.top(screen, panel) + 1,
                                    "the frames start under the band")


if __name__ == "__main__":
    unittest.main()
