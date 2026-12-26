"""[designed: owner, 2026-12-03, #1060; T311] S08's key line in three rows, and the row its card gives up. [designed: T315] The row now
comes from the pick's instructions, not the card: where this text says the card is seventeen rows, it is eighteen again.

[designed: owner, #1060] The owner chose, from mock-ups, a screen's own actions first and the keys every screen shares on the
last row, and asked that a screen with more keys than two rows hold gets a third, its body giving a row up, "without losing any
key". For S08 the mock-up shows the highlighted player's keys (R, Shift+R, C, T) on the first row, the rarer ones (A, /, P, F2) on
the second, the shared keys and the Enter plate on the last. [confirmed: m244-squad.png] The original's card is seventeen rows,
its position frame two; S08's card gives the row up and the pick's instructions keep their three.

[designed: T311] The three rows are shorter than the page, so each spreads its keys evenly across it and the Enter plate ends the
last row at its right edge (the owner's preview; fidelity-review §6), as the original's own line runs to `Esc-exit`. [measured:
T208's density check] Compact at the left, the rows left a quarter of the idle page at 0.4–1.3 %; spread, the emptiest is 1.38 %,
which is under the squad screen's 1.5 % floor (fidelity-review §2.2, T211) and above the 1 % the floor was set to catch.

The careers read GOAL.DAT and the E010 half-time template from the git-ignored `.cache/` and skip without them
(goal2/tests/requires.py).
"""
import importlib
import inspect
import pkgutil
import textwrap
import unittest

from goal2.tests import requires
from goal2.tests.test_ui_grid_screens_t211 import CAREER, SIZES, Base, holland, tearDownModule  # noqa: F401

requires.require(modules=("PySide6",))

from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QWidget  # noqa: E402

import goal2.ui  # noqa: E402
from goal2.desktop import fixed_page  # noqa: E402
from goal2.game import eligibility, player_card, roles  # noqa: E402
from goal2.ui import cells, grid_check, theme  # noqa: E402
from goal2.ui.cell_parts import GridCard  # noqa: E402
from goal2.ui.key_flow import KeyBar, KeyFlow  # noqa: E402
from goal2.ui.s08_squad import open_squad  # noqa: E402
from goal2.ui.screen import Screen  # noqa: E402

# The owner's mock-up (#1060, 2026-12-03) in the screen's own words: S08's twelve keys, the Enter plate on the last row.
# [designed: owner, 2026-12-26, #1241; T412] Two rows, as every screen: the original's instructions over the card name the arrows and Enter.
ROWS = (
    (("F2", "new name"), ("R", "next position"), ("Shift+R", "previous position"), ("C", "club position"), ("T", "his tactics")),
    (("A", "assistant"), ("/", "search"), ("P", "position"), ("F1", "help"), ("Esc", "desk"), ("Enter", "Move player")),
)   # each row read left to right
KEYS = {key for row in ROWS for key, _ in row} - {"Enter"}
SQUADS = ("goal2.ui.native_squad.NativeSquadScreen", "goal2.ui.s08_squad.SquadScreen")


def screen_classes():
    """Every screen class of `goal2.ui`, as T290's sweep finds them."""
    found = {}
    for info in pkgutil.iter_modules(goal2.ui.__path__):
        if info.name == "__main__":
            continue
        module = importlib.import_module(f"goal2.ui.{info.name}")
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if issubclass(cls, Screen) and cls is not Screen and cls.__module__ == module.__name__:
                found[f"{cls.__module__}.{cls.__qualname__}"] = cls
    return found


class KeyFlowRows(unittest.TestCase):
    """`KeyFlow` places the rows its plan counts. [T311] The bench's eight keys fit two rows only without their break, so its
    rows are made by wrapping: a wrap that did not restart from the row's left edge put each key after the first one on a row of
    its own, and the bar claimed five (S19 squeezed, 38 failures in t212). S08's own rows end at breaks and could not show it."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        theme.install(cls.app)

    def bar(self, widths, mark_after=()):
        """A two-row bar of keys `mark_after` cells wide, a break mark after each of the given keys."""
        bar = KeyBar()
        layout = KeyFlow(bar)
        layout.rows, layout.bottom, layout.line_spacing = 2, True, 0
        layout.setContentsMargins(0, 0, 0, 0)   # as `Screen` sets its bar
        layout.setSpacing(theme.CELL_W)
        for number, width in enumerate(widths):
            widget = QWidget()
            widget.setFixedSize(width, cells.row_px(bar))
            layout.addWidget(widget)
            if number in mark_after:
                mark = QWidget()
                mark.is_break = True
                mark.setFixedSize(0, 0)
                layout.addWidget(mark)
                mark.hide()
        return bar, layout

    def test_the_rows_placed_are_the_rows_the_plan_counts(self):
        """For every plan, at widths that wrap the keys or not, with and without break marks."""
        widths = (132, 222, 132, 114, 230, 61, 78, 123)   # the bench's keys
        for marks in ((), (4,)):   # none; one between the fifth key and the rest, as the bench has
            bar, layout = self.bar(widths, marks)
            cell = layout._cell()
            for gap, breaks, joined in ((round(2 * cell), True, False), (round(2 * cell), False, False),
                                        (round(cell), False, False), (round(cell), False, True)):
                for width in (380, 800, 1440):
                    counted = layout._rows(width, gap, breaks, layout._widths(joined))
                    wrapped = layout._wrap(width, gap, breaks, joined, True)
                    self.assertEqual(len(wrapped), counted, (marks, gap, breaks, joined, width))
        bar, layout = self.bar(widths, (4,))
        spacing, breaks, joined = layout.plan(800)
        self.assertEqual(layout.heightForWidth(800), cells.span_px(bar, 2), "the bar is two rows tall")
        layout.setGeometry(QRect(0, 0, 800, cells.span_px(bar, 2)))   # a bar never shown lays out only when asked
        keys = [widget for widget in bar.findChildren(QWidget, options=Qt.FindDirectChildrenOnly) if not widget.isHidden()]
        self.assertEqual(len({widget.y() for widget in keys}), 2, "the keys on two rows")
        per_row = sorted(sum(widget.y() == y for widget in keys) for y in {widget.y() for widget in keys})
        self.assertEqual(per_row, [len(row) for row in layout._wrap(800, spacing, breaks, joined, True)])


@CAREER
class SquadKeyRows(Base):
    """S08 over the Holland career, at the page's own size and at every size it can be shown at."""

    def make(self, window):
        model = holland()
        window.open_career(model)
        return open_squad(window, model)

    # Reading the bar.
    def items(self, screen):
        """The bar's visible items, the top row first and each row left to right: (row, key, word); the Enter plate's key is
        "Enter"."""
        found = []
        for item in screen.key_layout.items:
            widget = item.widget()
            if widget is None or widget.isHidden() or getattr(widget, "is_break", False):
                continue
            if widget is screen.enter_hint:
                found.append((widget.y(), widget.x(), "Enter", screen.enter_hint_text()))
            else:
                caps = "".join(cap.text() for cap in widget.findChildren(QLabel, "keyCap"))
                found.append((widget.y(), widget.x(), caps, widget.findChild(QLabel, "keyLabel").text()))
        return sorted(found, key=lambda entry: entry[:2])

    def rows(self, screen):
        """The bar as it reads: each row's (key, word), left to right."""
        rows = []
        for y, _, key, word in self.items(screen):
            if not rows or y != rows[-1][0]:
                rows.append((y, []))
            rows[-1][1].append((key, word))
        return tuple(tuple(entries) for _, entries in rows)

    def states(self):
        """(name, how to put the screen in it): each state of S08 that changes its bar or its foot."""
        def squad_pick(screen):
            screen.press_move()

        def pool_pick(screen):
            screen.show_side("pool")
            screen.press_move()

        def search(screen):
            screen.open_search()
            screen.set_query("de")

        def position(screen):
            screen.show_side("pool")
            for _ in range(6):
                screen.step_position(1)   # "D . defensive midfield": the longest position name

        def rename(screen):
            screen.new_name()

        def longest_values(screen):
            """T212's declared fixture (no natural game state is claimed): three card flags and the longest position name."""
            word = screen.current()
            record = bytearray(screen.model.state.players[word])
            record[0x10] |= 0x38
            record[6] = 5
            screen.model.state.players = list(screen.model.state.players)
            screen.model.state.players[word] = bytes(record)
            screen.refresh()
        return (("idle", lambda screen: None), ("squad pick", squad_pick), ("pool pick", pool_pick), ("search", search),
                ("position filter", position), ("rename", rename), ("longest values", longest_values))

    # The bar.
    def test_the_bar_reads_the_players_keys_then_the_rarer_and_the_shared_ones(self):
        window, screen = self.canonical(self.make)
        self.assertEqual(self.rows(screen), ROWS)
        gap, breaks, joined = screen.key_layout.plan(screen.key_bar.width())
        self.assertEqual((round(gap / cells.cell_w(screen)), breaks, joined), (2, True, False),
                         "the most spacious plan: its breaks kept, each key a cell from its word")

    def test_no_key_is_lost(self):
        """Each key once; the bar shows every key the screen binds and shows."""
        window, screen = self.canonical(self.make)
        shown = sorted("".join(caps) for caps, _ in screen.key_texts() if "".join(caps))
        self.assertEqual(shown, sorted(KEYS))
        on_bar = sorted(key for row in self.rows(screen) for key, _ in row)
        self.assertEqual(on_bar, sorted(KEYS | {"Enter"}))

    def key_rows(self, screen):
        """The bar's keys by row, the top row first and each left to right: (key, x, right edge, word label, last cap label). The
        Enter plate is the key "Enter", without labels."""
        found = []
        for item in screen.key_layout.items:
            widget = item.widget()
            if widget is None or widget.isHidden() or getattr(widget, "is_break", False):
                continue
            if widget is screen.enter_hint:
                found.append((widget.y(), ("Enter", widget.x(), widget.geometry().right(), None, None)))
            else:
                caps = widget.findChildren(QLabel, "keyCap")
                found.append((widget.y(), ("".join(cap.text() for cap in caps), widget.x(), widget.geometry().right(),
                                           widget.findChild(QLabel, "keyLabel"), caps[-1])))
        rows = []
        for y, entry in sorted(found, key=lambda entry: (entry[0], entry[1][1])):
            if not rows or y != rows[-1][0]:
                rows.append((y, []))
            rows[-1][1].append(entry)
        return [entries for _, entries in rows]

    def test_each_key_is_a_cell_from_its_word_and_two_from_the_next(self):
        window, screen = self.canonical(self.make)
        cell = cells.cell_w(screen)
        for row in self.key_rows(screen):
            for key, _, _, word, cap in row:
                if word is not None and word.text():
                    self.assertEqual(round((word.x() - cap.geometry().right() - 1) / cell), 1, key)
            gaps = [entry[1] - right - 1 for (_, _, right, _, _), entry in zip(row, row[1:])]
            self.assertGreaterEqual(min(gaps), 2 * cell - 1, [key for key, *_ in row])

    def test_the_bar_keeps_two_rows_in_every_state_and_for_every_enter_text(self):
        """The page does not move: two rows whatever the Enter plate says ("Give this name" is the longest), the plate on the
        last row, and the body above the bar is the rest of the page."""
        window, screen = self.canonical(self.make)
        rows = cells.span_px(screen, 2)
        seen = set()
        for name, put in self.states():
            with self.subTest(state=name):
                window, screen = self.canonical(self.make)
                put(screen)
                self.relayout(window)
                seen.add(screen.enter_hint_text())
                self.assertEqual(screen.key_bar.height(), rows, screen.enter_hint_text())
                self.assertEqual(screen.body.height(), window.page.height() - rows, screen.enter_hint_text())
                last = max(y for y, _, _, _ in self.items(screen))
                self.assertEqual(screen.enter_hint.y(), last, "the Enter plate on the last row")
                self.assertEqual(len(self.rows(screen)), 2)
        self.assertIn("Give this name", seen)

    def test_every_state_fits_every_size_and_stays_on_the_grid(self):
        for name, put in self.states():
            with self.subTest(state=name):
                window, screen = self.canonical(self.make)
                put(screen)
                self.relayout(window)
                self.on_the_grid(window)
                shown_window = self.window()
                shown_screen = self.make(shown_window)
                put(shown_screen)
                for width, height in SIZES:
                    shown_window.resize(width, height)
                    shown_window.show()
                    for _ in range(3):
                        self.app.processEvents()
                    self.assertEqual(fixed_page.problems(shown_window), [],
                                     f"{name} at {shown_window.width()}x{shown_window.height()}")

    # The body.
    def test_a_picks_instruction_takes_the_two_rows_under_the_card(self):
        for pick in ("squad", "pool"):
            with self.subTest(pick=pick):
                window, screen = self.canonical(self.make)
                row = cells.row_px(screen)
                screen.show_side(pick)
                screen.press_move()
                self.relayout(window)
                self.assertTrue(screen.wait_box.isVisibleTo(screen))
                self.assertEqual(screen.wait_box.y(), screen.card.y() + screen.card.height(), "the pick's rows start under the card")
                self.assertEqual(screen.wait_box.height(), row * 2)
                self.assertEqual(" ".join(screen.wait_detail.lines()), screen.wait_detail.text(), "one line, whole")
                self.assertLess(screen.wait_box.geometry().bottom(), screen.key_bar.y())

    def test_a_22_place_squad_shows_a_picks_instruction_whole(self):
        """Found while measuring: at 22 places the instruction has 69 columns, and a squad pick's lost its last line."""
        for side in ("squad", "pool"):
            with self.subTest(side=side):
                window, screen = self.canonical(self.make)
                screen.resize_selection(22)
                screen.show_side(side)
                screen.press_move()
                self.relayout(window)
                self.assertTrue(screen.wait_box.isVisibleTo(screen))
                self.assertLess(screen.wait_box.geometry().right(), screen.strip.rows[0].x())
                lines = screen.wait_detail.lines()
                self.assertEqual(" ".join(lines), screen.wait_detail.text(), "no word is cut")
                self.assertLessEqual(len(lines), screen.wait_box.height() // cells.row_px(screen) - 1)
                self.assertLessEqual(screen.wait_box.geometry().bottom(), screen.area.geometry().bottom())

    def test_no_quarter_of_the_idle_squad_goes_empty(self):
        """T208's density check on the screen as it is shown, at one percent. [measured: 2026-12-04] The squad screen's floor is
        1.5 % (fidelity-review §2.2, T211). [designed: T315] Under T311 the card gave the row and the idle screen's emptiest
        quarter was 1.38 %; with the row taken from the pick's instructions the squad screen's floor holds."""
        import contextlib
        import importlib.util
        import io
        from pathlib import Path
        checker = Path(__file__).resolve().parents[2] / "docs" / "design" / "ui-2026-11" / "check_density.py"
        spec = importlib.util.spec_from_file_location("check_density", checker)
        check_density = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check_density)
        for side in ("squad", "pool"):
            with self.subTest(side=side):
                window, screen = self.canonical(self.make)
                screen.show_side(side)
                self.relayout(window)
                window.resize(*theme.PICTURE)
                window.show()
                for _ in range(3):
                    self.app.processEvents()
                path = Path(self.tmp) / f"s08-{side}.png"
                window.grab().save(str(path))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = check_density.main([str(path), "--floor", "1.5"])
                self.assertEqual(code, 0, out.getvalue())

    def test_no_screen_has_a_third_row(self):
        """[designed: owner, 2026-12-26, #1241; T412] The Squad had one; the original's instructions took its place."""
        classes = screen_classes()
        self.assertGreater(len(classes), 40, "the sweep saw the screens")
        self.assertTrue(set(SQUADS) <= set(classes))
        self.assertEqual(sorted(name for name, cls in classes.items() if cls.KEY_ROWS != 2), [])

    def test_key_rows_sit_on_the_cells_counted_from_the_page_s_foot(self):
        """A bar's rows are whole cells from the foot of the page: S08's two and the desk's. (A laid-out row is 38 pixels
        and the cell 38.4, so rows stacked from a bar's top drift; with three rows the top one was 1.2 pixels off the cell.)"""
        for name, make, count in (("squad", self.make, 2), ("desk", lambda window: window.open_career(holland()), 2)):
            with self.subTest(screen=name):
                window, screen = self.canonical(make)
                foot, cell = window.page.height(), cells.cell_h(screen)
                tops = sorted({screen.key_bar.y() + y for y, _, _, _ in self.items(screen)})
                self.assertEqual(tops, [foot - round((count - k) * cell) for k in range(count)])


if __name__ == "__main__":
    unittest.main()
