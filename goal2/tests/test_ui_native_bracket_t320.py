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
from goal2.ui import panels  # noqa: E402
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

        # The World Cup's own banner: the host and the year on its first row, the phase on its sixth.
        host = page.model.host(1)
        self.assertEqual((page.banner.kind, page.banner.page.sheet.runs()), ("world", panels.banner("world").runs()))
        self.assertEqual((page.banner.host.text(), page.banner.year.text(), page.banner.phase.text()), (host, str(page.model.year), "FINALS"))

        # TOP SCORERS in its box, and the bracket at the original's coordinates [confirmed: 1771:937C, `knockout_row`]
        bracket = page.model.bracket(page.continent())
        self.assertEqual(page.scorer_lines(), [(scorer["name"], str(scorer["goals"])) for scorer in bracket["top_scorers"][:3]])
        lines = page.area.shown_text().splitlines()
        self.assertIn("TOP SCORERS", lines[0])
        self.assertTrue(bracket["matches"])
        for match in bracket["matches"]:
            for down, side in enumerate(("first", "second")):
                at = match["x"] - 1
                self.assertEqual(lines[match["y"] - 1 + down][at:at + 15], match[f"{side}_name"].rjust(15, "-"))
            self.assertEqual(lines[match["score_y"] - 1][match["score_x"] - 1], "v")
        self.assertTrue(all(tab.isVisible() for tab in page.display_tabs))
        self.assertTrue(all(tab.isHidden() for tab in page.continent_tabs))
        self.assertIn("Hit Ins for Championship results", lines[24])

        # Insert: the European Championship before it, played to its end: scores, `<` beside each winner and the first three.
        self.key(Qt.Key.Key_Insert)
        self.assertFalse(page.model.world)
        self.assertEqual((page.display, page.banner.kind), (2, page.continent()))
        bracket, lines = page.model.bracket(page.continent()), page.area.shown_text().splitlines()
        for match in bracket["matches"]:
            row = match["y"] - 1 + (match["winner"] == match["second"])
            self.assertEqual(lines[row][match["x"] + 14], "<")
            goals = lines[match["score_y"] - 1][match["score_x"] - 3:match["score_x"] + 2]
            self.assertEqual(goals.split(), [f"{match['score'][0]}v{match['score'][1]}"])
        self.assertEqual([lines[row][col:col + 15].rstrip("-") for row, col in panels.WINNERS[False]], [place["name"] for place in bracket["places"]])
        self.assertTrue(all(tab.isVisible() for tab in page.continent_tabs))
        self.assertIn("Hit Ins for World Cup results", lines[24])

        # ←: Finals has its table, whole, and nothing of the bracket.
        self.key(Qt.Key.Key_Left)
        self.assertEqual(page.display, 1)
        lines = page.area.shown_text().splitlines()
        self.assertNotIn("winner", "".join(lines))
        for row, team in zip(page.table_rows, page.shown_group()["rows"]):
            self.assertEqual(lines[row.row][3:18], team["name"].ljust(15, "-"))
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.assertEqual(owner.campaign.committed_snapshot(), before)


if __name__ == "__main__":
    unittest.main()
