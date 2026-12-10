"""[designed: T313, #674] The World Cup's banner on one line, as the original prints it.

[confirmed: m244-world-qualifying-a.png, m244-world-finals-bracket.png] The original prints the World Cup's title on
one line of light-red line art, `World cup`, the year in yellow above and the phase below: `QUALIFYING` in yellow on
the qualifying display, `FINALS` in light red on the bracket. A continental championship stacks two lines (T293, T297).

`Banner` reads the widget alone. `Bracket` opens the stored World Cup bracket through the native Desk, on the path of
`test_ui_native_desk_t170bb` (it needs the unicorn module and that private artifact, and skips without them).
"""
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from goal2.tests import requires

requires.require(modules=("PySide6",))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget  # noqa: E402

from goal2.desktop import data_setup, fixed_page  # noqa: E402
from goal2.ui import cells, theme  # noqa: E402
from goal2.ui.competition_banner import CompetitionBanner  # noqa: E402
from goal2.ui.corner_block import CornerBlock  # noqa: E402
from goal2.ui.window import Window  # noqa: E402

WORLD = {"year": 2030, "name": "World Cup", "phase": "FINALS"}
WORLD_QUALIFYING = {"year": 2030, "name": "World Cup", "phase": "QUALIFYING"}
EUROPE = {"year": 2028, "name": "European Championship", "phase": "QUALIFYING"}
SIZES = ((900, 640), (1440, 900), (1920, 1080), (2110, 1213))


def ink(widget):
    return widget.palette().color(widget.foregroundRole()).name()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        theme.install(cls.app)


class Banner(Base):
    def banner(self, competition=None, fallback="", **options):
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        banner = CompetitionBanner(50)
        layout.addWidget(banner)
        host.show()
        self.addCleanup(lambda: (host.close(), host.deleteLater()))
        banner.show_banner(competition, fallback, **options)
        for _ in range(3):
            self.app.processEvents()
        return banner

    def row(self, widget, banner):
        return round(widget.y() / cells.row_px(banner))

    def test_a_world_cup_is_one_line_with_the_year_above_and_the_phase_below(self):
        banner = self.banner(WORLD)
        row, cell = cells.row_px(banner), cells.cell_w(banner)
        self.assertEqual(banner.one_line.text, "World cup", "the original's line-art spelling")
        self.assertTrue(banner.one_line.isVisibleTo(banner))
        self.assertTrue(all(not line.isVisibleTo(banner) for line in banner.lines), "no stacked lines")
        self.assertEqual((banner.year.text(), banner.phase.text()), ("2030", "FINALS"))
        self.assertEqual((self.row(banner.year, banner), self.row(banner.one_line, banner), self.row(banner.phase, banner)),
                         (0, 1, CornerBlock.ROWS - 1))
        self.assertEqual(round(banner.one_line.height() / row), 3)
        self.assertLessEqual(abs(banner.height() - cells.span_px(banner, CornerBlock.ROWS)), 1,
                             "the corner's rows, no taller (a Cells widget is a pixel under them)")
        title_right = banner.one_line.x() + banner.one_line.ink_box().right()
        self.assertLessEqual(banner.year.geometry().right(), title_right, "the year ends inside the title's right end")
        self.assertGreater(banner.year.geometry().right(), title_right - 2 * cell, "a cell or two inside it")
        self.assertEqual((banner.one_line.colour, ink(banner.phase), ink(banner.year)),
                         (theme.TITLE_BANNER, theme.VALUE, theme.VALUE))
        self.assertEqual(banner.text(), "2030 World Cup · FINALS")

    def test_the_hubs_arrangement_is_unchanged_for_a_continental_name(self):
        banner = self.banner(EUROPE)
        self.assertEqual([line.text for line in banner.lines], ["European", "Championship"])
        self.assertTrue(all(line.isVisibleTo(banner) for line in banner.lines))
        self.assertFalse(banner.one_line.isVisibleTo(banner))
        self.assertFalse(banner.year.isVisibleTo(banner))
        self.assertEqual(banner.phase.text(), "2028 QUALIFYING")
        self.assertEqual(self.row(banner.phase, banner), 2)
        self.assertEqual(ink(banner.phase), theme.VALUE)
        self.assertLessEqual(abs(banner.height() - cells.span_px(banner, CornerBlock.ROWS)), 1)
        self.assertEqual(banner.text(), "2028 European Championship · QUALIFYING")

    def test_a_fallback_keeps_the_hubs_arrangement(self):
        banner = self.banner(None, "European Championship")
        self.assertEqual([line.text for line in banner.lines], ["European", "Championship"])
        self.assertEqual(banner.phase.text(), "")
        self.assertFalse(banner.one_line.isVisibleTo(banner))
        self.assertEqual(banner.text(), "European Championship")

    def test_the_phase_takes_the_colour_asked_and_returns_to_yellow(self):
        banner = self.banner(WORLD, phase_colour=theme.TITLE_BANNER)
        self.assertEqual(ink(banner.phase), theme.TITLE_BANNER)
        self.assertEqual(ink(banner.year), theme.VALUE, "the year stays yellow")
        banner.show_banner(WORLD, "")
        self.assertEqual(ink(banner.phase), theme.VALUE)
        banner.show_banner(WORLD_QUALIFYING, "", phase_colour=theme.TITLE_BANNER)
        self.assertEqual(banner.phase.text(), "QUALIFYING")
        self.assertEqual(ink(banner.phase), theme.TITLE_BANNER)
        banner.show_banner(EUROPE, "", phase_colour=theme.TITLE_BANNER)
        self.assertEqual(ink(banner.phase), theme.TITLE_BANNER, "a caller's colour reaches the stacked banner too")

    def test_going_from_one_arrangement_to_the_other_keeps_every_label_in_its_row(self):
        banner = self.banner(EUROPE)
        height = banner.height()
        for competition in (WORLD, EUROPE, WORLD_QUALIFYING, EUROPE, WORLD):
            banner.show_banner(competition, "")
            for _ in range(3):
                self.app.processEvents()   # the grid places the moved label on its next pass
            self.assertLessEqual(abs(banner.height() - height), 1)
            if competition["name"] == "World Cup":
                self.assertTrue(banner.one_line.isVisibleTo(banner) and banner.year.isVisibleTo(banner))
                self.assertTrue(all(not line.isVisibleTo(banner) for line in banner.lines))
                self.assertEqual(self.row(banner.phase, banner), CornerBlock.ROWS - 1)
            else:
                self.assertTrue(all(line.isVisibleTo(banner) for line in banner.lines))
                self.assertFalse(banner.one_line.isVisibleTo(banner) or banner.year.isVisibleTo(banner))
                self.assertEqual(self.row(banner.phase, banner), 2)


class Bracket(Base):
    """The stored World Cup bracket, through the native Desk (the path of test_ui_native_desk_t170bb)."""

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = data_setup.paths(Path(folder.name))
        self.target.data.mkdir()
        for name, _ in data_setup.TEMPLATE_MANIFEST:
            shutil.copyfile(requires.CACHE / name, self.target.data / name)
        self.window = Window(self.target)
        self.window.show()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.leave()
        self.window.deleteLater()
        self.app.processEvents()

    def key(self, key):
        QTest.keyClick(self.window, key)
        self.app.processEvents()

    def click(self, widget):
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_the_bracket_shows_one_line_and_finals_in_red_and_the_other_displays_yellow(self):
        from goal2.engine.original_match.image import Image
        from goal2.game import engine_tables
        from goal2.game.season_publication import SeasonCampaign
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.tests.test_core_world_t113 import ARTIFACTS, loaded
        from goal2.ui.s12_tournament import TournamentScreen
        requires.require(modules=("unicorn",), files=(ARTIFACTS[1]["name"],))
        image = Image.from_memory_component(loaded(1).wait.state.memory_component())
        owner = NativeSaveOwner(SeasonCampaign(image.state(engine_tables.load())))
        before = owner.campaign.committed_snapshot()
        desk = self.window.open_career(owner)
        with patch("goal2.game.engine_process.EngineProcess.__init__",
                   side_effect=AssertionError("bracket viewing cannot launch a worker")):
            self.click(desk.options[2])
            page = self.window.current()
            self.assertIsInstance(page, TournamentScreen)
            self.assertEqual(page.display, 2)
            self.assertTrue(page.bracket_area.isVisible())
            # [designed: owner, 2026-12-05, #1077; T320] the bracket's band is the original's six rows (`tall_banner`); the
            # other displays kept the corner's five (`banner`) until T322 [designed: owner, 2026-12-06]: every World Cup display
            # has the six-row band with its host.
            banner = page.tall_banner
            self.assertEqual((banner.one_line.text, banner.year.text(), banner.phase.text()), ("World cup", "2030", "FINALS"))
            self.assertTrue(banner.one_line.isVisibleTo(page))
            self.assertTrue(all(not line.isVisibleTo(page) for line in banner.lines))
            self.assertEqual(ink(banner.phase), theme.TITLE_BANNER, "the bracket's FINALS, in the banner's light red")
            self.assertGreater(banner.height(), page.corner.height(), "the bracket's band is a row taller than the corner")
            self.key(Qt.Key.Key_Left)
            self.assertEqual(page.display, 1)
            self.assertEqual((banner.phase.text(), ink(banner.phase)), ("FINALS", theme.VALUE))
            self.key(Qt.Key.Key_Left)
            self.assertEqual(page.display, 0)
            self.assertEqual((banner.phase.text(), ink(banner.phase)), ("QUALIFYING", theme.VALUE))
            self.key(Qt.Key.Key_Right)
            self.key(Qt.Key.Key_Right)
            self.assertEqual(page.display, 2)
            banner = page.tall_banner
            self.assertEqual((banner.phase.text(), ink(banner.phase)), ("FINALS", theme.TITLE_BANNER))
            for width, height in SIZES:
                self.window.resize(width, height)
                self.app.processEvents()
                self.assertEqual(fixed_page.problems(self.window), [], f"at {width}x{height}")
            self.assertEqual(owner.campaign.committed_snapshot(), before)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)


if __name__ == "__main__":
    unittest.main()
