"""[designed: owner, 2026-12-05, #1077; T320] The native Championship display drawn as the original's bracket screen.

The claims it protects, on the T113 World Cup knockout fixture and its historical European Championship (Insert):
- the model's host is the one the original prints on its own Championship page [confirmed: goal2-archaeology
  named/seg_1771_04.c, draw_competition_stage_header 1771:5AC4: game +0x36, or +0x2C + 2*continent];
- the World Cup's band is six rows with the host and the year on its first row, and `RESULTS` gives way to a TOP SCORERS
  box with the bracket's scorers, which the canvas no longer draws [confirmed: m244-world-finals-bracket.png];
- the display tabs sit at the foot under the bracket's last row, a continental bracket's continent tabs at the foot on
  their left, and the hint rows under the band are hidden [confirmed: t156-230-tournament-championship.png];
- Finals, reached by ←, gets its own layout back (its tabs at the foot too since T321). No career is changed and no
  worker starts.
"""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goal2.tests import requires

requires.require(modules=("PySide6", "unicorn"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from goal2.core import views  # noqa: E402
from goal2.core.screens import INSERT  # noqa: E402
from goal2.desktop import data_setup  # noqa: E402
from goal2.desktop.native_save_owner import NativeSaveOwner  # noqa: E402
from goal2.desktop.native_tournament import read  # noqa: E402
from goal2.engine.original_match.image import Image  # noqa: E402
from goal2.game import engine_tables  # noqa: E402
from goal2.game.season_publication import SeasonCampaign  # noqa: E402
from goal2.tests.test_core_world_t113 import ARTIFACTS, loaded  # noqa: E402
from goal2.ui import cells, native_tournament  # noqa: E402
from goal2.ui.cells import plain  # noqa: E402
from goal2.ui.native_tournament import NativeTournamentScreen  # noqa: E402
from goal2.ui.window import Window  # noqa: E402

NEEDS = dict(modules=("unicorn",), files=(ARTIFACTS[1]["name"], "GOAL.DAT"))


def knockout_owner():
    image = Image.from_memory_component(loaded(1).wait.state.memory_component())
    return NativeSaveOwner(SeasonCampaign(image.state(engine_tables.load())))


@requires.need(**NEEDS)
class Host(unittest.TestCase):
    def test_the_host_is_the_one_the_original_prints_on_its_championship_page(self):
        driver = loaded(1)
        image = Image.from_memory_component(driver.wait.state.memory_component())
        saved = read(NativeSaveOwner(SeasonCampaign(image.state(engine_tables.load()))).campaign)
        driver.goto("tournament")
        checked = 0
        for candidate in (saved, saved.alternate):
            wait = driver.wait
            self.assertEqual(wait.view["display"], "championship")
            self.assertEqual(wait.view["world"], candidate.world)
            region = views.Memory(wait.state).country(wait.view["country"], 0x2C)
            host = candidate.host(region)
            self.assertEqual(candidate.competition(region, "FINALS")["host"], host)
            if host:
                self.assertIn(host, wait.text, "the original prints this host over its title")
                checked += 1
            driver.core.press(INSERT)
        self.assertTrue(saved.host(1), "the World Cup knockout has its host drawn")
        self.assertGreaterEqual(checked, 1)


@requires.need(**NEEDS)
class Screen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2-t320-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.window = Window(data_setup.Paths(self.tmp / "goal2"))
        self.window.resize(1440, 1080)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(lambda: (self.window.close(), self.window.deleteLater(), self.app.processEvents()))
        worker = patch("goal2.game.engine_process.EngineProcess.__init__",
                       side_effect=AssertionError("viewing the bracket cannot launch a worker"))
        worker.start()
        self.addCleanup(worker.stop)

    def key(self, key):
        QTest.keyClick(self.window, key)
        self.app.processEvents()

    def row(self, page, widget):
        """The body row a widget of the page's body starts on."""
        return round(widget.mapTo(page.body_area, widget.rect().topLeft()).y() / cells.cell_h(page.body_area))

    def canvas(self, page):
        return [plain(row.text()).replace("\xa0", " ") for row in page.bracket_rows]

    def test_the_world_and_the_continental_bracket_are_the_originals_screen(self):
        owner = knockout_owner()
        before = owner.campaign.committed_snapshot()
        desk = self.window.open_career(owner)
        desk.options[2].clicked.emit()
        self.app.processEvents()
        page = self.window.current()
        self.assertIsInstance(page, NativeTournamentScreen)
        self.assertEqual(page.display, 2)
        self.assertTrue(page.model.world)

        # The six-row band: the host and the year on its first row, the phase on its sixth.
        host = page.model.host(1)
        self.assertTrue(page.tall_banner.isVisible())
        self.assertFalse(page.banner.isVisible())
        self.assertTrue(plain(page.tall_banner.host.text()).startswith(host))
        self.assertEqual(page.tall_banner.year.text(), str(page.model.year))
        self.assertEqual(self.row(page, page.tall_banner.host), 0)
        self.assertEqual(self.row(page, page.tall_banner.phase), 5)
        self.assertEqual(page.tall_banner.phase.text(), "FINALS")

        # TOP SCORERS in its box where RESULTS was; the canvas leaves them to it.
        bracket = page.model.bracket(page.continent())
        self.assertFalse(page.stencil.isVisible())
        self.assertTrue(page.bracket_scorers.isVisible())
        lines = page.bracket_scorer_lines()
        for index, scorer in enumerate(bracket["top_scorers"][:3]):
            self.assertTrue(lines[index].startswith(f"{index + 1}) {scorer['name']}"), lines)
            self.assertTrue(lines[index].endswith(str(scorer["goals"])), lines)
        canvas = self.canvas(page)
        self.assertFalse(any("TOP SCORERS" in line for line in canvas))
        self.assertIn("LAST 16", canvas[0])
        first = min(bracket["slots"], key=lambda slot: slot["y"])
        match = next(m for m in bracket["matches"] if m["slot"] == first["slot"])
        self.assertIn(match["first_name"], canvas[1], "the first team on the row under the round labels")

        # The display tabs at the foot, under the bracket's last row; no continent tabs, no hints under the band.
        last = self.row(page, page.bracket_area) + len(page.bracket_rows)
        for tab in page.display_tabs:
            self.assertEqual(self.row(page, tab), native_tournament.FOOT)
            self.assertGreaterEqual(self.row(page, tab), last)
        self.assertTrue(all(tab.isHidden() for tab in page.continent_tabs))
        self.assertFalse(page.display_hint.isVisible())
        self.assertFalse(page.continent_hint.isVisible())

        # Insert: the historical European Championship keeps its two-line banner, with the continent tabs at the foot, left.
        self.key(Qt.Key.Key_Insert)
        self.assertFalse(page.model.world)
        self.assertEqual(page.display, 2)
        self.assertFalse(page.tall_banner.isVisible())
        self.assertTrue(page.banner.isVisible())
        self.assertTrue(page.bracket_scorers.isVisible())
        self.assertFalse(any("TOP SCORERS" in line for line in self.canvas(page)))
        rightmost = max(tab.mapTo(page, tab.rect().topRight()).x() for tab in page.continent_tabs)
        for tab in page.continent_tabs:
            self.assertTrue(tab.isVisible())
            self.assertEqual(self.row(page, tab), native_tournament.FOOT)
        self.assertLess(rightmost, min(tab.mapTo(page, tab.rect().topLeft()).x() for tab in page.display_tabs))
        self.assertFalse(page.continent_hint.isVisible())

        # ←: Finals has its own layout back.
        self.key(Qt.Key.Key_Left)
        self.assertEqual(page.display, 1)
        self.assertTrue(page.stencil.isVisible())
        self.assertFalse(page.bracket_scorers.isVisible())
        self.assertTrue(page.display_hint.isVisible())
        for tab in page.display_tabs + page.continent_tabs:   # [T321] the foot on every display
            self.assertEqual(self.row(page, tab), native_tournament.FOOT)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.assertEqual(owner.campaign.committed_snapshot(), before)


if __name__ == "__main__":
    unittest.main()
