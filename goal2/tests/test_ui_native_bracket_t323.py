"""[designed: owner, 2026-12-06, #1077; T323] The World bracket has no Space; the continental bracket at the original's rows.

The claims it protects, on the T113 World Cup knockout fixture and its historical European Championship (Insert):
- on the World Cup bracket Space is not on the key line and pressing it chooses no continent, as on World Finals;
- the continental bracket is lifted as the World one is: its first team on body row 8 and `winner` on row 10, one row
  under the original's 7 and 9 [confirmed: t156-230-tournament-championship.png], with nothing on the canvas under the
  last stored match beyond the bracket;
- the old window's canvas (`bracket_lines` without `continental_offset`) is unchanged.
No career is changed and no worker starts.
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
from goal2.desktop.bracket_page import bracket_lines  # noqa: E402
from goal2.desktop.native_tournament import read  # noqa: E402
from goal2.tests.test_core_world_t113 import ARTIFACTS  # noqa: E402
from goal2.tests.test_ui_native_bracket_t320 import knockout_owner  # noqa: E402
from goal2.ui import native_tournament  # noqa: E402
from goal2.ui.cells import plain  # noqa: E402
from goal2.ui.window import Window  # noqa: E402

NEEDS = dict(modules=("unicorn",), files=(ARTIFACTS[1]["name"], "GOAL.DAT"))


def text(lines):
    return ["".join(value for value, _ in parts) for parts in lines]


@requires.need(**NEEDS)
class Bracket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2-t323-"))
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

    def body_row(self, page, needle):
        """The body row of the first canvas row holding `needle`."""
        rows = [plain(row.text()).replace("\xa0", " ") for row in page.bracket_rows]
        index = next(i for i, row in enumerate(rows) if needle in row)
        return native_tournament.BRACKET_AT + index

    def test_no_space_on_the_world_bracket_and_the_continental_one_at_the_originals_rows(self):
        owner = knockout_owner()
        before = owner.campaign.committed_snapshot()
        desk = self.window.open_career(owner)
        desk.options[2].clicked.emit()
        self.app.processEvents()
        page = self.window.current()
        self.assertEqual(page.display, 2)
        self.assertTrue(page.model.world)

        # The World bracket: no Space on the key line, and Space chooses nothing.
        self.assertFalse(page.continent_key.shown)
        tab = page.tab
        self.key(Qt.Key.Key_Space)
        self.assertEqual(page.tab, tab)

        # Insert: the continental bracket keeps Space and sits at the original's rows, one lower.
        self.key(Qt.Key.Key_Insert)
        self.assertFalse(page.model.world)
        self.assertEqual(page.display, 2)
        self.assertTrue(page.continent_key.shown)
        bracket = page.model.bracket(page.continent())
        first = min(bracket["slots"], key=lambda slot: slot["y"])
        match = next(m for m in bracket["matches"] if m["slot"] == first["slot"])
        self.assertEqual(self.body_row(page, match["first_name"]), 8, "t156-230's first team on row 7")
        self.assertEqual(self.body_row(page, "winner"), 10, "t156-230's winner on row 9")
        self.assertEqual(self.body_row(page, "SEMI-FINALS"), native_tournament.BRACKET_AT)

        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.assertEqual(owner.campaign.committed_snapshot(), before)

    def test_the_old_windows_canvas_is_unchanged(self):
        model = read(knockout_owner().campaign)
        for view in (model, model.alternate):
            bracket = view.bracket(view.continent())
            self.assertEqual(text(bracket_lines(bracket, (view.managed_country,))),
                             text(bracket_lines(bracket, (view.managed_country,), continental_offset=0)))
        continental = model.alternate.bracket(model.alternate.continent())
        plain_rows = text(bracket_lines(continental))
        self.assertTrue(any("winner" in row for row in plain_rows[9:10]), "the old window's winner on its row 10")


if __name__ == "__main__":
    unittest.main()
