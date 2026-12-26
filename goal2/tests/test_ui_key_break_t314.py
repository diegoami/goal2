"""[designed: owner, 2026-12-03, #1060; T314] The key line keeps the owner's layout where it used to lose it.

[designed: owner, #1060] The owner chose a screen's own actions above and the keys every screen shares on the last row,
and left each screen's fit to the task: "or its rarer actions move to a second row shared with the global keys".
[measured: 2026-12-04] Two screens lost that layout because a row was a few cells too wide: S19's five action keys
(99 cells with the break's gaps; T318 adds F2 to the row above), where the Enter action wrapped beside the shared keys by its width alone, and the
desk while a name is typed (92 cells), where T shared a row with the shared keys.

`Ladder` reads `KeyFlow.plan` on declared widths. `Bench` and `Desk` read the real screens on the grid harnesses of
t212 and t211. The careers read GOAL.DAT from the git-ignored `.cache/` and skip without it (goal2/tests/requires.py).
"""
import unittest

from goal2.tests import requires
from goal2.tests import test_ui_grid_screens_t211 as t
from goal2.tests import test_ui_grid_screens_t212 as z
from goal2.tests.test_ui_desk_t164 import CAREER, holland, tearDownModule  # noqa: F401  (the career cache is theirs)

requires.require(modules=("PySide6",))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from goal2.ui import cells  # noqa: E402
from goal2.ui.key_flow import KeyFlow  # noqa: E402

PAGE = 1440   # the page's own width at scale 1: 90 cells
CELL = 16
PLAYER_KEYS = (("F2", "new name"), ("R", "next position"), ("Shift+R", "previous position"), ("C", "club position"), ("T", "his tactics"))


def drawn(screen):
    """The bar's drawn items, each row top to bottom and left to right."""
    widgets = [item.widget() for item in screen.key_layout.items
               if item.widget() is not None and not item.widget().isHidden()
               and not getattr(item.widget(), "is_break", False)]
    rows = []
    for widget in sorted(widgets, key=lambda widget: (widget.y(), widget.x())):
        if not rows or widget.y() != rows[-1][0].y():
            rows.append([])
        rows[-1].append(widget)
    return rows


def read(screen):
    """The bar as it reads: each row's (key, word); the Enter plate is the key "Enter"."""
    out = []
    for row in drawn(screen):
        entries = []
        for widget in row:
            if widget is screen.enter_hint:
                entries.append(("Enter", screen.enter_hint_text()))
            else:
                caps = "".join(cap.text() for cap in widget.findChildren(QLabel, "keyCap"))
                entries.append((caps, widget.findChild(QLabel, "keyLabel").text()))
        out.append(tuple(entries))
    return out


def spacing(screen, row_index):
    """([cells between consecutive items], [cells between a key and its word]) on one row."""
    cell = cells.cell_w(screen)
    row = drawn(screen)[row_index]
    between = [round((after.x() - before.geometry().right() - 1) / cell) for before, after in zip(row, row[1:])]
    word = []
    for widget in row:
        caps = widget.findChildren(QLabel, "keyCap")
        label = widget.findChild(QLabel, "keyLabel")
        if caps and label is not None and label.text():
            word.append(round((label.x() - caps[-1].geometry().right() - 1) / cell))
    return between, word


def first_plan(screen):
    return round(2 * cells.cell_w(screen)), True, False


class Ladder(unittest.TestCase):
    """`KeyFlow.plan` on declared widths, in cells: the break outlives the spacing."""

    def plan(self, groups, rows=2):
        """The plan for items of the given widths, a break mark after each group but the last."""
        layout = KeyFlow()
        layout.rows = rows
        widths = [CELL * width for width in groups[0]]
        for group in groups[1:]:
            widths += [None] + [CELL * width for width in group]
        layout._widths = lambda joined, widths=widths: widths
        gap, breaks, joined = layout.plan(PAGE)
        return round(gap / CELL), breaks, joined

    def test_a_line_that_fits_keeps_two_cells_and_its_break(self):
        self.assertEqual(self.plan(((40, 40), (40, 40))), (2, True, False))

    def test_before_the_break_is_dropped_the_gaps_narrow(self):
        """The desk while a name is typed: 92 cells on the shared row at two, 86 at one."""
        self.assertEqual(self.plan(((45, 44), (10, 10))), (1, True, False))

    def test_the_break_is_dropped_only_after_the_gaps_narrow(self):
        """Three groups cannot share two rows with their breaks at any gap; without them, two rows fit."""
        self.assertEqual(self.plan(((30,), (30,), (60,))), (2, False, False))
        self.assertEqual(self.plan(((44,), (45,), (44,))), (1, False, False))

    def test_a_bar_that_cannot_fit_gets_the_last_rung(self):
        self.assertEqual(self.plan(((50,), (50,)), rows=1), (1, False, True))


class Bench(t.Base):
    """S19 on t212's construction, in each mode it has."""

    mode = "now"
    injured = ()
    make = z.BenchOnTheGrid.make

    def check(self, screen, wording):
        """The first plan, the player's keys above (where they are bound), the Enter action with the shared keys."""
        self.assertEqual(screen.key_layout.plan(screen.key_bar.width()), first_plan(screen))
        rows = read(screen)
        self.assertEqual(len(rows), 1 if self.mode == "refused" else 2, rows)
        if self.mode == "refused":
            # No player key is bound there: the Enter action is the only action, and it shares the one row with the others.
            self.assertEqual(rows[-1][0], ("Enter", wording), rows)
            self.assertFalse({key for row in rows for key, _ in row} & {"F2", "R", "Shift+R", "C", "T"})
        else:
            self.assertEqual(rows[0], PLAYER_KEYS, "the player's five keys on the row above (F2 from T318)")
            self.assertEqual(rows[1][0], ("Enter", wording), "the Enter action first on the last row")
        keys = [key for key, _ in rows[-1]]
        self.assertEqual(keys[keys.index("Enter") + 1:], [key for key in keys if key in ("F1", "↑↓", "Esc")],
                         "then the shared keys, and nothing else")
        self.assertEqual(keys[-1], "Esc")
        for index, row in enumerate(rows):
            between, word = spacing(screen, index)
            self.assertEqual(between, [2] * (len(row) - 1), f"two cells between the keys of row {index + 1}")
            self.assertEqual(word, [1] * len(word), f"a cell between a key and its word, row {index + 1}")

    def test_in_every_mode_the_enter_action_shares_the_last_row(self):
        for mode, wording in (("now", None), ("request", None), ("view", ""), ("refused", "Back to the match")):
            with self.subTest(mode=mode):
                self.mode = mode
                window, screen = self.canonical(lambda window: z.BenchOnTheGrid.make(self, window))
                self.relayout(window)
                self.check(screen, dict(screen.key_texts())[("Enter",)] if wording is None else wording)
        self.mode = "now"

    def test_whatever_the_enter_action_says_its_row_stays(self):
        """Each state on a fresh bench; the cursor is put where the wording depends on it."""
        said = {}
        for state in ("default", "a mark", "waiting for the reply", "unmark", "cancel"):
            with self.subTest(state=state):
                window, screen = self.canonical(lambda window: z.BenchOnTheGrid.make(self, window))
                if state != "default":
                    screen.answer.enter(self.off)            # the first of a pair is chosen
                if state == "waiting for the reply":
                    screen.answer.enter(self.on)
                    screen.pending = True
                if state == "unmark":
                    screen.row = screen.answer.words().index(self.off)
                if state == "cancel":
                    screen.answer.enter(self.on)
                    screen.row = screen.answer.words().index(self.on)
                screen.refresh()
                self.relayout(window)
                said[state] = dict(screen.key_texts())[("Enter",)]
                self.check(screen, said[state])
        self.assertEqual(said["waiting for the reply"], "Applying substitution...")
        self.assertEqual(said["unmark"], "Unmark this player")
        self.assertEqual(said["cancel"], "Cancel this substitution")
        self.assertIn(said["default"], ("Take off this player", "Put on this player"))


class Desk(t.Base):
    """The manager's desk, idle and while a name is typed."""

    def make(self, window):
        return window.open_career(holland())

    def open_name_line(self, window, desk):
        desk.highlight(next(i for i, option in enumerate(desk.options) if option.text_label.text() == "manager's name"))
        QTest.keyClick(window, Qt.Key.Key_Return)
        self.relayout(window)
        self.assertTrue(desk.naming)

    def test_idle_two_cells_and_while_a_name_is_typed_one_with_the_break_kept(self):
        window, desk = self.canonical(self.make)
        self.relayout(window)
        self.assertEqual(desk.key_layout.plan(desk.key_bar.width()), first_plan(desk))
        idle = read(desk)
        own = (("T", "team tactics"), ("Space", "squad"), ("F2", "your name"))     # [T410] the options' own keys stand on the bar
        self.assertEqual(idle[0], own)
        self.assertEqual([key for key, _ in idle[1]], ["F1", "F3", "F4", "F7", "F10", "↑↓", "Enter"])
        self.open_name_line(window, desk)
        self.assertEqual(desk.enter_hint_text(), "Give this name")
        self.assertEqual(desk.key_layout.plan(desk.key_bar.width()), (round(cells.cell_w(desk)), True, False),
                         "the break is kept; the shared row narrows to one cell between keys")
        naming = read(desk)
        self.assertEqual(naming[0], own, "the desk's own keys stay on the row above")
        self.assertEqual([key for key, _ in naming[1]], ["F1", "F3", "F4", "F7", "F10", "↑↓", "Enter"],
                         "the shared keys and the plate on the last row")
        between, word = spacing(desk, 1)
        self.assertEqual(between[:6], [1] * 6, "one cell between the keys while the name is typed")
        self.assertEqual(word, [1] * len(word), "a cell between a key and its word still")
        self.assertIn(desk.enter_hint, drawn(desk)[1], "the plate on the last row")
        self.assertEqual(desk.key_bar.height(), cells.span_px(desk, 2), "the page does not move")
        QTest.keyClick(window, Qt.Key.Key_Escape)
        self.relayout(window)
        self.assertFalse(desk.naming)
        self.assertEqual(read(desk)[0], own, "and are there again")


if __name__ == "__main__":
    unittest.main()
