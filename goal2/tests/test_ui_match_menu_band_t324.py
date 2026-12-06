"""[designed: owner, 2026-12-06, #862; T324] S15's score band redrawn as the original's, as S17 draws it.

The claims it protects [confirmed: match-menu.png, match-menu-halftime.png]: S15's top band is S17's: the score frame beside
the corner at S17's column, each side's name run out with dashes and in its kit colour, `versus` between them, each side's
goals boxed on its row; the frame of the kind of match touches it with the kind on its rule, and holds the location and the
time (the original prints `location:` under the band). The time follows the phase, `MATCH STOPPED` included.
"""
import unittest
from types import SimpleNamespace

from goal2.tests import requires
from goal2.tests.test_ui_grid_screens_t211b import Base
from goal2.tests.test_ui_match_day_t167 import CAREER, career, tearDownModule  # noqa: F401

requires.require(modules=("PySide6",))

from goal2.ui import s17_pitch  # noqa: E402
from goal2.ui.cells import Cells  # noqa: E402
from goal2.ui.kits import for_fixture  # noqa: E402
from goal2.ui.pitch import HOME  # noqa: E402
from goal2.ui.s15_match_menu import TIMES, MenuScreen  # noqa: E402


def ink(widget):
    return widget.palette().color(widget.foregroundRole()).name().lower()


@CAREER
class Band(Base):
    phase, score = "half", (2, 1)

    def make(self, window):
        model = career()
        window.open_career(model)
        fixture = model.state.campaign.next_fixture
        day = SimpleNamespace(model=model, fixture=fixture, kind_name="Friendly", replay_auto=False, watch=True, bench=None,
                              asks_watch=lambda *a: False, exit=lambda: None, set_replay_auto=lambda *a: None,
                              refresh_menu=lambda *a: None)
        return window.push(MenuScreen(window, day, self.phase, self.score))

    def column(self, screen, widget):
        body = screen.findChild(Cells, "matchBody")
        return round(widget.mapTo(body, widget.rect().topLeft()).x() / (body.width() / body.cols))

    def test_the_band_is_the_originals_score_frame_and_kind_frame(self):
        _, screen = self.canonical(self.make)
        names = screen.model.goaldat.country_names
        kits = for_fixture(screen.model, screen.day.fixture)
        for row, side, country in ((0, HOME, screen.home_country), (1, 1 - HOME, screen.away_country)):
            name, goals = screen.score_names[row], screen.score_goals[row]
            self.assertEqual(name.text(), s17_pitch._leader(names[country]))
            self.assertEqual(ink(name), kits.colour(side).lower())
            self.assertEqual(goals.text(), str(self.score[side]))
        self.assertEqual(screen.versus.text(), "versus")
        self.assertEqual(self.column(screen, screen.score_frame), s17_pitch.SCORE_AT, "S17's column")
        self.assertEqual(screen.kind_frame.label, "friendly")
        self.assertTrue(screen.kind_frame.isAncestorOf(screen.situation))
        location = names[screen.model.home(screen.day.fixture)]
        self.assertEqual(screen.situation.text(), f"location: {location}\n{TIMES['half']}")
        self.assertEqual(screen.kind_frame.mapTo(screen, screen.kind_frame.rect().topLeft()).x(),
                         screen.score_frame.mapTo(screen, screen.score_frame.rect().topRight()).x() + 1,
                         "the kind frame touches the score frame")


if __name__ == "__main__":
    unittest.main()
