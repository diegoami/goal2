"""[designed: owner, 2026-12-06; T322] The World Cup's six-row band, with its host, on Qualifying and Finals too.

The claims it protects, on the T113 World Cup knockout fixture through the native Desk: on every World Cup display the
band is the six-row one with the host and the year on its first row and the phase on its sixth (QUALIFYING, FINALS in
yellow; the bracket's FINALS stays light red, T313); the two-line banner is hidden. The original's stage header prints
the host on each display [confirmed: goal2-archaeology named/seg_1771_04.c, draw_competition_stage_header 1771:5AC4,
called for every display; F023 §9]. Insert's continental competition keeps its two-line banner. No career is changed
and no worker starts.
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

from goal2.desktop import data_setup  # noqa: E402
from goal2.tests.test_core_world_t113 import ARTIFACTS  # noqa: E402
from goal2.tests.test_ui_native_bracket_t320 import knockout_owner  # noqa: E402
from goal2.ui import cells, theme  # noqa: E402
from goal2.ui.cells import plain  # noqa: E402
from goal2.ui.window import Window  # noqa: E402

NEEDS = dict(modules=("unicorn",), files=(ARTIFACTS[1]["name"], "GOAL.DAT"))


def ink(label):
    return label.palette().color(label.foregroundRole()).name().lower()


@requires.need(**NEEDS)
class Band(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2-t322-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.window = Window(data_setup.Paths(self.tmp / "goal2"))
        self.window.resize(1440, 1080)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(lambda: (self.window.close(), self.window.deleteLater(), self.app.processEvents()))
        worker = patch("goal2.game.engine_process.EngineProcess.__init__",
                       side_effect=AssertionError("viewing the tournament cannot launch a worker"))
        worker.start()
        self.addCleanup(worker.stop)

    def key(self, key):
        QTest.keyClick(self.window, key)
        self.app.processEvents()

    def row(self, page, widget):
        return round(widget.mapTo(page.body_area, widget.rect().topLeft()).y() / cells.cell_h(page.body_area))

    def test_every_world_cup_display_has_the_host_band(self):
        owner = knockout_owner()
        before = owner.campaign.committed_snapshot()
        desk = self.window.open_career(owner)
        desk.options[2].clicked.emit()
        self.app.processEvents()
        page = self.window.current()
        self.assertTrue(page.model.world)
        host = page.model.host(1)
        self.assertTrue(host)
        self.key(Qt.Key.Key_Left)
        self.key(Qt.Key.Key_Left)
        for display, phase, colour in ((0, "QUALIFYING", theme.VALUE), (1, "FINALS", theme.VALUE),
                                       (2, "FINALS", theme.TITLE_BANNER)):
            self.assertEqual(page.display, display)
            band = page.tall_banner
            self.assertTrue(band.isVisible(), f"display {display}")
            self.assertFalse(page.banner.isVisible(), f"display {display}")
            self.assertTrue(plain(band.host.text()).startswith(host), f"display {display}")
            self.assertEqual(band.year.text(), str(page.model.year))
            self.assertEqual(self.row(page, band.host), 0)
            self.assertEqual(self.row(page, band.phase), 5)
            self.assertEqual((band.phase.text(), ink(band.phase)), (phase, colour.lower()), f"display {display}")
            if display < 2:
                self.key(Qt.Key.Key_Right)

        # Insert: the continental competition keeps its two-line banner, on every display.
        self.key(Qt.Key.Key_Insert)
        self.assertFalse(page.model.world)
        for _ in range(3):
            self.assertFalse(page.tall_banner.isVisible(), f"display {page.display}")
            self.assertTrue(page.banner.isVisible(), f"display {page.display}")
            self.key(Qt.Key.Key_Left)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.assertEqual(owner.campaign.committed_snapshot(), before)


if __name__ == "__main__":
    unittest.main()
