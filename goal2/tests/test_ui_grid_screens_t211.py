"""[designed: owner, 2026-11-09, #667; T211] The desk (S06) and the squad (S08) on the 16 x 32 grid.

The claim it protects: **these screens fit and sit on the grid.** [designed: owner, 2026-11-08; docs/design/ui-2026-11/
fidelity-review.md §3] Each is laid out in cells (goal2/ui/cells.py) with frames for panels (goal2/ui/frame.py): at 1440x1080,
1440x900 and 2110x1213 `fixed_page.problems` is empty, every widget rectangle is a multiple of the cell (T210's check, at the 4:3
page's own size) and there is no card (`#box`, `#boxHeading`); and the strict layout helpers enforce it everywhere else.

The geometry is measured on a window that is never shown where the grid is concerned (a desktop clamps a top-level window to its
work area: a measured Windows runner gave 1440x1061 for 1440x1080); a shown window is asked for the three sizes and the screen must
fit the size it gets (a clamped window is letterboxed), whatever that is: no test here asserts a size. The careers read GOAL.DAT
and the E010 half-time template from the git-ignored `.cache/` and skip without them (goal2/tests/requires.py).
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from goal2.tests import requires
from goal2.tests import ui_assertions
from goal2.tests.test_ui_desk_t164 import CAREER, holland, tearDownModule  # noqa: F401  (the module's career cache is theirs)

requires.require(modules=("PySide6",))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QLayout  # noqa: E402

from goal2.desktop import data_setup, fixed_page  # noqa: E402
from goal2.ui import cells, grid_check, theme  # noqa: E402
from goal2.ui.frame import Frame  # noqa: E402
from goal2.ui.cell_parts import GridCard, GridStrip  # noqa: E402
from goal2.ui.frame import FrameRule  # noqa: E402
from goal2.ui.corner_block import CornerBlock  # noqa: E402
from goal2.ui.s06_desk import DeskScreen  # noqa: E402
from goal2.ui.s08_squad import ADDITION, ASSISTANT_UNAVAILABLE, SquadScreen, open_squad  # noqa: E402
from goal2.ui.screen import Clickable  # noqa: E402
from goal2.ui.window import Window  # noqa: E402

# The task's three sizes, and 1440x1061: what a measured Windows runner gave a window asked for 1440x1080 (its work area), a scale
# of 0.98 where a cell is 15.7 pixels across and the rounded pixels of a margin are not the cell's.
SIZES = ((1440, 1080), (1440, 900), (2110, 1213), (1440, 1061))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.font_before = cls.app.font()
        theme.install(cls.app)

    @classmethod
    def tearDownClass(cls):
        cls.app.setFont(cls.font_before)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2-t211-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def window(self):
        window = Window(data_setup.Paths(self.tmp / "goal2"))
        self.addCleanup(lambda: (window.close(), window.deleteLater(), self.app.processEvents()))
        return window

    def canonical(self, make):
        """A window that is never shown, at the 4:3 page's own size (1440x1080, scale 1), laid out: (window, screen)."""
        window = self.window()
        window.resize(*theme.PICTURE)
        screen = make(window)
        window.centralWidget().resize(*theme.PICTURE)
        window.centralWidget().fit()
        self.relayout(window)
        self.assertEqual((window.page.width(), window.page.height()), theme.PICTURE)
        return window, screen

    def relayout(self, window):
        """Lay the never-shown window out again (what changed since: a widget shown, a text set)."""
        # A widget shown inside a window that is not shown keeps the layout it had hidden (Qt ignores the layout request of a
        # window that is not visible), so each layout is invalidated and activated again, the page's outermost first.
        self.app.processEvents()
        layouts = window.page.findChildren(QLayout)
        for layout in layouts:
            layout.invalidate()
        window.layout().activate()
        for _ in range(2):   # a layout is sized from its widget, which its parent's layout has just sized: twice settles the tree
            for layout in layouts:
                layout.activate()
                layout.invalidate()
        for layout in layouts:
            layout.activate()

    def fitting(self, make, check=None):
        """The screen at each size of `SIZES`: `fixed_page.problems` is empty. A desktop may open the window smaller than asked (a
        measured Windows runner clamped 1440x1080 to its work area); the screen must fit the size the window has, whatever it is, and
        nothing here asserts a size."""
        window = self.window()
        screen = make(window)
        for width, height in SIZES:
            with self.subTest(size=(width, height)):
                window.resize(width, height)
                window.show()
                for _ in range(3):
                    self.app.processEvents()
                self.assertEqual(fixed_page.problems(window), [], f"at {window.width()}x{window.height()}")
                if check is not None:
                    check(window, screen)
        return window, screen

    def on_the_grid(self, window):
        found = grid_check.violations(window)
        self.assertGreater(len(grid_check.widgets(window)), 100, "the check saw the page's widgets")
        self.assertEqual(found, [], "on the 16 x 32 grid with no card")


@CAREER
class DeskOnTheGrid(Base):
    def make(self, window):
        return window.open_career(holland())

    def test_the_desk_fits_at_every_size(self):
        self.fitting(self.make)

    def test_longest_country_and_maximum_manager_names_fit_without_dropping_text(self):
        """[designed: T215] Real Trinidad/Tobago exercises Americas and the full 14-character manager."""
        model = holland()
        model.new_campaign(61, 2028)
        model.rename_manager("ABCDEFGHIJKLMN")
        self.assertEqual(model.goaldat.country_names[61], "Trinidad/Tobago")
        window, desk = self.fitting(lambda window: window.open_career(model))
        self.assertEqual(desk.manager["name"].text(), "ABCDEFGHIJKLMN")
        self.assertEqual(desk.managers.text(), "1 · ABCDEFGHIJKLMN\n(Trinidad/Tobago)")
        canonical, _ = self.canonical(lambda window: window.open_career(model))
        self.on_the_grid(canonical)

    def test_the_desk_is_on_the_grid_with_no_card(self):
        window, desk = self.canonical(self.make)
        self.assertIsInstance(desk, DeskScreen)
        self.on_the_grid(window)

    def test_the_desk_is_not_on_either_pending_list(self):
        """It was listed (reflow_pending, grid_pending) until T211: the helpers now hold it to fitting and to the grid."""
        ui_assertions.assert_no_exemptions(self)
        self.assertTrue(DeskScreen.GRID)

    def test_its_panels_are_frames_a_rule_with_its_lowercase_label(self):
        window, desk = self.canonical(self.make)
        labels = [frame.label for frame in desk.findChildren(Frame)]
        self.assertEqual(labels, ["manager", "team", "next opponents", "managers", "holland"])
        for frame in desk.findChildren(Frame):
            self.assertEqual(frame.rule.text()[0], "-")
            self.assertEqual(len(frame.rule.text()), frame.rule.cols(), "dashes to the panel's edge")
        self.assertEqual(grid_check.cards(window), [])

    def test_a_key_is_its_caption_and_its_word_joined_in_cells_with_no_box(self):
        """[designed: T211] No key cap box, so the bar is rows of cells on the grid. [designed: owner, 2026-12-03,
        #1060; T307] The screen's own actions come first (the desk's T), then the shared keys."""
        window, desk = self.canonical(self.make)
        self.assertEqual(desk.findChildren(QLabel, "kbd"), [], "no boxed key cap on a grid screen")
        items = desk.key_bar.findChildren(Clickable, "keyItem")
        caps = [item.findChildren(QLabel, "keyCap")[0].text() for item in items]
        self.assertEqual(caps[:4], ["T", "F1", "F3", "F4"])
        words = [item.findChildren(QLabel, "keyLabel")[0].text() for item in items]
        self.assertEqual(words[:4], ["team tactics", "help", "load goal", "load summary"])
        self.assertEqual([label.text() for label in desk.enter_hint.findChildren(QLabel, "keyCap")], ["Enter"])

    def test_the_screens_actions_sit_above_the_shared_keys_each_key_a_cell_from_its_word(self):
        """[designed: owner, 2026-12-03, #1060; T307] The desk's own action (T) on the row above; help, the desk's F-keys,
        the arrows and the Enter plate on the last row; a cell between a key and its word, two between keys."""
        window, desk = self.canonical(self.make)
        items = desk.key_bar.findChildren(Clickable, "keyItem")
        by_caption = {item.findChildren(QLabel, "keyCap")[0].text(): item for item in items}
        action, shared = by_caption["T"], [by_caption[k] for k in ("F1", "F3", "F4", "F7", "F10")]
        self.assertTrue(all(action.y() < item.y() for item in shared), "the action above the shared keys")
        self.assertEqual(len({item.y() for item in shared}), 1, "the shared keys on one row")
        self.assertEqual(desk.enter_hint.y(), shared[0].y(), "the Enter plate on the shared row")
        cell = cells.cell_w(desk)
        for item in items:
            cap = item.findChildren(QLabel, "keyCap")[-1]
            word = item.findChildren(QLabel, "keyLabel")[0]
            if word.text():
                self.assertEqual(round((word.x() - cap.geometry().right() - 1) / cell), 1, word.text())
        self.assertEqual(desk.key_bar.height(), cells.span_px(desk, 2), "still the page's two key rows")

    def test_the_bar_keeps_its_rows_when_the_enter_hint_changes(self):
        """The page does not move: the bar is two rows whatever the highlighted option says Enter does ("New manager's name" is
        the longest), and the body above it keeps its height."""
        window, desk = self.canonical(self.make)
        before = (desk.key_bar.height(), desk.body.height())
        for index in range(len(desk.options)):
            desk.highlight(index)
            self.relayout(window)
            self.assertEqual((desk.key_bar.height(), desk.body.height()), before, desk.enter_hint_text())
        self.assertEqual(before[0], cells.span_px(desk, 2), "two rows, the page's own (77 pixels at scale 1)")

    def test_the_desk_menu_hints_fit_under_the_squad_and_hide_while_naming(self):
        """[confirmed: t156-013-hub.png] the magenta cues sit low, beside the options; [designed: owner, 2026-12-02,
        #1035; T293] under the squad, as the banner takes the corner's band."""
        from PySide6.QtTest import QTest

        def check(window, desk):
            hint = getattr(desk, "menu_hint", None)
            self.assertIsNotNone(hint)
            self.assertTrue(hint.isVisibleTo(desk))
            self.assertEqual(hint.lines(), ["Use ↑↓ to", "find option", "Hit Enter to", "select option"])
            self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
            self.assertGreater(hint.y(), desk.strip.geometry().bottom())
            self.assertGreater(hint.x(), desk.options[0].geometry().right())
            self.assertGreater(hint.y(), desk.options[3].y(), "low on the page, as the original's")

        window, desk = self.fitting(self.make, check)
        hint = getattr(desk, "menu_hint", None)
        self.assertIsNotNone(hint)
        desk.highlight(6)
        QTest.keyClick(window, Qt.Key.Key_Return)
        self.assertTrue(desk.naming)
        self.assertFalse(hint.isVisibleTo(desk))
        self.assertIn("Enter confirms", desk.note.text())
        QTest.keyClick(window, Qt.Key.Key_Escape)
        self.assertFalse(desk.naming)
        check(window, desk)

    def test_the_messages_the_desk_says_fit_the_cells_they_have(self):
        """The hint and the note are paragraphs in cells: each message the desk says takes no more rows than it has."""
        window, desk = self.canonical(self.make)
        note_rows = desk.note.height() // cells.row_px(desk.note)
        for message in ("New manager: 14 characters maximum. Enter confirms; Esc cancels.",
                        "Type the manager's name first: 14 characters at most. Esc keeps the old one.",
                        "There is no match to play: the stage is complete.",
                        "The round cannot start: " + "x" * 40):
            desk.say(message)
            self.assertLessEqual(len(desk.note.lines()), note_rows, message)
        hint_rows = next(w for w in desk.findChildren(cells.CellPara) if w is not desk.note).height() // cells.row_px(desk)
        self.assertLessEqual(len(next(w for w in desk.findChildren(cells.CellPara) if w is not desk.note).lines()), hint_rows)


@CAREER
class SquadOnTheGrid(Base):
    """S08, in each state it has: the twenty, a pick (what it waits for), the pool, its search and position filter, a new name."""

    def make(self, window):
        model = holland()
        window.open_career(model)
        return open_squad(window, model)

    def states(self):
        """(name, how to put the screen in it) for each state the squad shows."""
        def squad(screen):
            pass

        def picked(screen):
            screen.press_move()
            screen.say(ASSISTANT_UNAVAILABLE)   # current assistant boundary, plus the pick's own text

        def pool(screen):
            screen.show_side("pool")

        def search(screen):
            screen.open_search()
            screen.set_query("de jong")
            self.assertIsNotNone(screen.current())

        def position(screen):
            screen.show_side("pool")
            for _ in range(6):
                screen.step_position(1)   # "D . defensive midfield": the longest position name

        def rename(screen):
            screen.new_name()

        def worst_card(screen):
            # the longest card: three cards, a position name of eighteen characters, the foot, the performance
            word = screen.current()
            record = bytearray(screen.model.state.players[word])
            record[0x10] |= 0x38
            record[6] = 5
            screen.model.state.players = list(screen.model.state.players)
            screen.model.state.players[word] = bytes(record)
            screen.refresh()
        return (("squad", squad), ("picked", picked), ("pool", pool), ("search", search), ("position", position),
                ("rename", rename), ("worst card", worst_card))

    def test_the_squad_fits_at_every_size(self):
        self.fitting(self.make)

    def test_the_squad_and_pool_browse_cues_leave_room_for_move_instructions(self):
        window, screen = self.fitting(self.make)
        hint = getattr(screen, "browse_hint", None)
        self.assertIsNotNone(hint)
        self.assertEqual(hint.text(), "←→ switch lists · ↑↓ find a player · Enter to select")
        self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
        self.assertGreater(hint.y(), screen.card.geometry().bottom())
        self.assertLess(hint.geometry().right(), screen.strip.x())
        self.assertTrue(hint.isVisibleTo(screen))
        self.assertTrue(screen.hint.isVisibleTo(screen))

        screen.press_move()
        self.assertFalse(hint.isVisibleTo(screen))
        self.assertTrue(screen.wait_box.isVisibleTo(screen))
        screen.press_move()
        self.assertTrue(hint.isVisibleTo(screen))
        screen.open_search()
        self.assertFalse(hint.isVisibleTo(screen))
        screen.close_search()
        self.assertTrue(hint.isVisibleTo(screen))
        self.assertFalse(screen.hint.isVisibleTo(screen))
        screen.show_side("squad")
        screen.new_name()
        self.assertFalse(hint.isVisibleTo(screen))
        screen.close_name()
        self.assertTrue(hint.isVisibleTo(screen))

    def test_short_squad_fits_complete_key_captions_and_readiness(self):
        """[designed: T270, #679] Keep the existing two-row key strip at the reported Windows size."""
        window = self.window()
        screen = self.make(window)
        window.resize(1507, 698)
        window.show()
        for _ in range(3):
            self.app.processEvents()
        label = next(binding.label for binding in screen.bindings if binding.text == "next position")
        self.assertIsInstance(label, cells.FittedCellLabel)
        self.assertIsInstance(screen.enter_text, cells.FittedCellLabel)
        self.assertTrue(screen.card.readiness.fit_width)
        self.assertEqual(screen.card.readiness.lines(), ["ready to play"])
        self.assertEqual(screen.key_bar.height(), cells.span_px(screen, screen.KEY_ROWS))
        self.assertEqual(fixed_page.problems(window), [])

    def test_every_state_fits_at_every_size_and_is_on_the_grid(self):
        for name, put in self.states():
            with self.subTest(state=name):
                window, screen = self.canonical(self.make)
                put(screen)
                self.relayout(window)
                self.assertTrue(window.current() is screen)
                self.on_the_grid(window)
                shown = self.window()
                shown_screen = self.make(shown)
                put(shown_screen)
                for width, height in SIZES:
                    shown.resize(width, height)
                    shown.show()
                    for _ in range(3):
                        self.app.processEvents()
                    self.assertEqual(fixed_page.problems(shown), [], f"{name} at {shown.width()}x{shown.height()}")

    def test_the_squad_is_not_on_either_pending_list(self):
        ui_assertions.assert_no_exemptions(self)
        self.assertTrue(SquadScreen.GRID)

    def test_its_panels_are_frames_and_its_facts_rules_with_their_labels(self):
        window, screen = self.canonical(self.make)
        self.assertEqual([frame.label for frame in screen.findChildren(Frame)],
                         ["name", "readiness", "skills", "tactics", "characteristics", "holland"])
        self.assertEqual(list(screen.card.facts.labels), ["age", "caps", "goals", "height", "foot", "performance"])
        self.assertEqual(list(screen.card.positions.labels), ["position", "club position", "cards"])
        for rule in (*screen.card.facts.labels.values(), *screen.card.positions.labels.values()):
            self.assertIsInstance(rule, FrameRule)
            self.assertEqual(len(rule.text()), rule.cols(), "dashes to the panel's edge")
        self.assertEqual(grid_check.cards(window), [])
        self.assertEqual(screen.strip.cols, 20)

    def test_the_card_beside_the_strip_fill_the_page_across(self):
        """The card is 69 cells, the strip 20, and a cell between them: the 90 columns of the page."""
        window, screen = self.canonical(self.make)
        cell = cells.cell_w(screen)
        self.assertEqual(round(screen.card.width() / cell), GridCard.COLS)
        self.assertEqual(round(screen.strip.width() / cell), 20)
        gap = screen.strip.x() - (screen.card.x() + screen.card.width())
        self.assertEqual(round(gap / cell), 1, "one empty cell separates")

    def test_the_squad_and_pool_put_the_role_to_the_right_of_the_coloured_name(self):
        window, screen = self.canonical(self.make)
        for side in ("squad", "pool"):
            screen.show_side(side)
            self.relayout(window)
            row = screen.strip.rows[1]
            role, name = row.cells
            self.assertLess(name.geometry().right(), role.x())
            self.assertEqual(row.tones[0], row.tones[1])
            self.assertTrue(name.text())
            self.assertTrue(role.text())
        self.assertTrue(all(bar.segmented for bar, _ in screen.card.skills.rows.values()))
        self.assertTrue(all(bar.segmented for bar, _ in screen.card.characteristics.rows.values()))

    def test_empty_pool_search_clears_the_card_until_a_player_is_visible(self):
        window, screen = self.canonical(self.make)
        screen.show_side("pool")
        self.assertEqual(screen.strip.label, "pool 1–20 of 80")
        self.assertTrue(screen.card.isVisibleTo(screen))
        screen.set_query("zzzzzzzzzzzz")
        self.assertEqual(screen.rows(), [])
        self.assertEqual(screen.strip.label, "pool · 0 players")
        self.assertFalse(screen.card.isVisibleTo(screen))
        self.assertIsNone(screen.card.card)
        self.relayout(window)
        self.assertEqual(grid_check.violations(window), [])
        screen.set_query("")
        self.assertTrue(screen.card.isVisibleTo(screen))
        self.assertEqual(screen.card.name.text(), screen.strip.rows[0].cells[1].text())

    def test_the_tag_and_the_filters_are_cells_not_boxes(self):
        window, screen = self.canonical(self.make)
        tags = [w for w in screen.findChildren(QLabel, "tagNew") if w.isVisibleTo(screen)]
        self.assertEqual([w.text() for w in tags], [ADDITION])
        self.assertEqual(screen.search_button.height(), cells.row_px(screen), "one row")
        self.assertEqual(screen.position_button.height(), cells.row_px(screen), "one row")

    def test_the_corner_shares_the_header_with_controls_and_move_prompts_stay_at_the_foot(self):
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        corner = screen.findChild(CornerBlock)
        self.assertEqual((corner.x(), corner.y()), (0, 0))
        self.assertEqual(screen.card.y(), corner.height())
        for control in (screen.squad_button, screen.pool_button, screen.size_button, screen.search_button,
                        screen.position_button, screen.hint, screen.note):
            self.assertGreaterEqual(control.x(), corner.width())
            self.assertLess(control.geometry().bottom(), screen.card.y())
        screen.press_move()
        screen.say(ASSISTANT_UNAVAILABLE)
        self.relayout(window)
        self.assertTrue(screen.wait_box.isVisibleTo(screen))
        self.assertGreaterEqual(screen.wait_box.y(), screen.card.y() + screen.card.height())
        self.assertFalse(screen.note.geometry().intersects(screen.wait_box.geometry()))

    def test_the_bar_is_three_rows_for_the_twelve_keys_and_every_enter_hint(self):
        """Twelve keys and the Enter hint make three rows [designed: owner, 2026-12-03, #1060; T311], whatever the hint says ("Give
        this name", "Keep search", "Put here")."""
        window, screen = self.canonical(self.make)
        rows = cells.span_px(screen, 3)
        self.assertEqual(screen.key_bar.height(), rows)
        for put in (lambda: screen.new_name(), lambda: screen.close_name(), lambda: screen.open_search(),
                    lambda: screen.close_search(), lambda: screen.press_move()):
            put()
            self.relayout(window)
            self.assertEqual(screen.key_bar.height(), rows, screen.enter_hint_text())
            self.assertEqual(screen.body.height(), window.page.height() - rows)

    def test_a_pick_says_what_it_waits_for_in_the_rows_across_the_foot(self):
        """The headline and its detail take the two rows under the card and the twenty, whichever side the pick is on. [designed: T315]
        The detail is one line (T311 had three rows and two lines, and took the key line's third row from the card)."""
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.wait_box.isVisibleTo(screen))
        screen.press_move()
        self.relayout(window)
        self.assertTrue(screen.wait_box.isVisibleTo(screen))
        self.assertEqual(screen.wait_box.height(), cells.row_px(screen, 2))
        self.assertEqual(len(screen.wait_detail.lines()), 1)
        screen.show_side("pool")
        screen.press_move()
        self.relayout(window)
        self.assertEqual(len(screen.wait_detail.lines()), 1)

    def test_the_longest_message_takes_the_rows_it_has(self):
        window, screen = self.canonical(self.make)
        screen.say(ASSISTANT_UNAVAILABLE)
        self.relayout(window)
        self.assertLessEqual(len(screen.note.lines()), screen.note.height() // cells.row_px(screen))


if __name__ == "__main__":
    unittest.main()
