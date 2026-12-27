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
from goal2.ui import cells, panels, theme  # noqa: E402
from goal2.ui.panel_parts import PanelBanner  # noqa: E402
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
    """The banner that S06, S12 and S14 show since T410: the original's own, for each competition."""

    def banner(self, competition=None, fallback="", **options):
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        banner = PanelBanner()
        layout.addWidget(banner)
        host.show()
        self.addCleanup(lambda: (host.close(), host.deleteLater()))
        self.show(banner, competition, fallback, **options)
        return banner

    def show(self, banner, competition, fallback="", **options):
        banner.show_banner(competition, fallback, **options)
        for _ in range(3):
            self.app.processEvents()   # the grid places a moved label on its next pass

    def place(self, widget, banner):
        return round(widget.y() / cells.row_px(banner)), round(widget.x() / cells.cell_w(banner))

    def test_a_world_cup_has_its_own_letters_the_year_above_and_the_phase_below(self):
        banner = self.banner(dict(WORLD, host="Yugoslavia"))
        self.assertEqual(banner.page.sheet.runs(), panels.banner("world").runs())
        self.assertEqual((banner.year.text(), banner.phase.text(), banner.host.text()), ("2030", "FINALS", "Yugoslavia"))
        self.assertEqual([self.place(label, banner) for label in (banner.year, banner.phase, banner.host)], list(panels.banner_places("world")))
        self.assertEqual(ink(banner.phase), theme.VALUE)
        self.assertEqual(banner.text(), "2030 World Cup · FINALS")

    def test_a_competition_without_a_name_of_the_original_is_said_in_words(self):
        banner = self.banner(None, "European Championship")
        self.assertFalse(banner.page.isVisibleTo(banner))
        self.assertEqual((banner.plain.text(), banner.text(), banner.phase.text()), ("European Championship", "European Championship", ""))

    def test_the_phase_takes_the_colour_asked_and_returns_to_yellow(self):
        banner = self.banner(WORLD, phase_colour=theme.TITLE_BANNER)
        self.assertEqual(ink(banner.phase), theme.TITLE_BANNER)
        self.show(banner, WORLD)
        self.assertEqual(ink(banner.phase), theme.VALUE)

    def test_going_from_one_competition_to_the_other_changes_letters_and_places(self):
        """[T418] Until T416 the window drew Europe's letters for every competition."""
        banner = self.banner(EUROPE)
        for competition, kind in ((WORLD, "world"), (EUROPE, 1), (WORLD_QUALIFYING, "world"), (dict(EUROPE, name="American Championship"), 2),
                                  (dict(EUROPE, name="African Championship"), 3), (dict(EUROPE, name="Asian Championship"), 4), (EUROPE, 1)):
            self.show(banner, competition)
            self.assertEqual((banner.kind, banner.page.sheet.runs()), (kind, panels.banner(kind).runs()), competition["name"])
            self.assertEqual([self.place(label, banner) for label in (banner.year, banner.phase)], list(panels.banner_places(kind))[:2])
            self.assertEqual((banner.year.text(), banner.phase.text()), (str(competition["year"]), competition["phase"]))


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
            banner = page.banner
            self.assertEqual((banner.kind, banner.year.text(), banner.phase.text()), ("world", "2030", "FINALS"))
            self.assertEqual(ink(banner.year), theme.TEXT_BRIGHT, "the year in white")
            self.assertEqual(ink(banner.phase), theme.TITLE_BANNER, "the bracket's FINALS, in the banner's light red")
            self.key(Qt.Key.Key_Left)
            self.assertEqual(page.display, 1)
            self.assertEqual((banner.phase.text(), ink(banner.phase)), ("FINALS", theme.VALUE))
            self.key(Qt.Key.Key_Left)
            self.assertEqual(page.display, 0)
            self.assertEqual((banner.phase.text(), ink(banner.phase)), ("QUALIFYING", theme.VALUE))
            self.key(Qt.Key.Key_Right)
            self.key(Qt.Key.Key_Right)
            self.assertEqual(page.display, 2)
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
