"""[designed: owner, 2026-12-06, #862; T324; T420] S15's band is the original's: the sides run out with dashes, each in its shirt's colour with its goals, the kind of match
on the frame, and in it why the match waits; the location under it."""
import unittest
from types import SimpleNamespace

from goal2.tests import requires
from goal2.tests.test_ui_grid_screens_t211b import Base
from goal2.tests.test_ui_match_day_t167 import CAREER, career, tearDownModule  # noqa: F401

requires.require(modules=("PySide6",))

from goal2.ui.kits import for_fixture  # noqa: E402
from goal2.ui.pitch import HOME  # noqa: E402
from goal2.ui.s15_match_menu import TIMES, MenuScreen  # noqa: E402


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

    def test_the_band_is_the_originals(self):
        """[T420; confirmed: 0791:A841] The sheet's band: each side in its shirt's colour with its goals, the kind of match, and why it waits."""
        _, screen = self.canonical(self.make)
        names, page = screen.model.goaldat.country_names, screen.area
        kits = for_fixture(screen.model, screen.day.fixture)
        cells, lines = page.picture_cells(), page.shown_text().splitlines()
        for row, side, country in ((1, HOME, screen.home_country), (3, 1 - HOME, screen.away_country)):
            self.assertEqual(lines[row][13:28], names[country].upper().ljust(15, "-"))
            self.assertEqual(cells[row][13][1], kits.shirt[side])
            self.assertEqual((lines[row][30], cells[row][30][1]), (str(self.score[side]), 0x70))
        self.assertIn("versus", lines[2])
        self.assertIn("FRIENDLY", lines[0])
        self.assertIn(TIMES["half"], lines[1])
        self.assertIn(f"location:{names[screen.model.home(screen.day.fixture)]}", lines[6])


if __name__ == "__main__":
    unittest.main()
