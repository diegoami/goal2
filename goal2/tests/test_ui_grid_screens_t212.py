"""[designed: owner, 2026-11-09, #667; T212] The selection screens: captain and taker (S16), the pitch (S17) and the bench (S19) on the 16 x 32 grid.

The claim it protects: **these screens fit and sit on the grid.** [designed: owner, 2026-11-08; docs/design/ui-2026-11/
fidelity-review.md §3] Each is laid out in cells (goal2/ui/cells.py) with frames for panels (goal2/ui/frame.py): at 1440x1080,
1440x900 and 2110x1213 (and 1440x1061, what a measured Windows runner gave a window asked for 1440x1080) `fixed_page.problems` is
empty, every widget rectangle is a multiple of the cell (T210's check, at the 4:3 page's own size) and there is no card (`#box`,
`#boxHeading`); and the strict layout helpers enforce it everywhere else. It is true in every state the screens have, with the longest text each shows.

[designed: T212] The pitch's own look (the drawn field, the players, the ball) is T179/#573's and is not touched: S17 is the screen
that hosts it (the score, the commentary, the stop box over it), laid out on the cells.

The geometry is measured on a window that is never shown where the grid is concerned (a desktop clamps a top-level window to its
work area); a shown window is asked for the sizes and the screen must fit the size it gets, whatever that is: no test here asserts a
size. The careers read GOAL.DAT and the E010 half-time template from the git-ignored `.cache/` and skip without them
(goal2/tests/requires.py).
"""
import math
import os
import subprocess
import sys
import unittest
from itertools import groupby

from goal2.ui.squad_card import full_name
from goal2.tests import requires
from goal2.tests import ui_assertions
from goal2.tests import test_ui_desk_t164
from goal2.tests.test_ui_desk_t164 import CAREER, holland
from goal2.tests.test_ui_grid_screens_t211 import SIZES, Base as GridBase

requires.require(modules=("PySide6",))

from PySide6.QtWidgets import QLabel  # noqa: E402

from goal2.desktop import fixed_page  # noqa: E402
from goal2.ui import cells, grid_check, theme  # noqa: E402
from goal2.ui.cell_parts import GridCard, GridStrip  # noqa: E402
from goal2.ui.cells import CellLabel  # noqa: E402
from goal2.ui.frame import Frame  # noqa: E402
from goal2.ui.s16_choose import ChooseScreen  # noqa: E402
from goal2.ui.corner_block import CornerBlock  # noqa: E402
from goal2.ui.stencil import StencilTitle  # noqa: E402

TRINIDAD = "Trinidad/Tobago"   # fifteen characters: the longest country name


def tearDownModule():
    test_ui_desk_t164.tearDownModule()


class Base(GridBase):
    SEEN = 100   # the widgets the check must have walked (the pitch's page has fewer than the card's)

    def on_the_grid(self, window, at_least=None):
        """No widget off the cell, no card: and the check saw the page."""
        found = grid_check.violations(window)
        self.assertGreater(len(grid_check.widgets(window)), at_least or self.SEEN, "the check saw the page's widgets")
        self.assertEqual(found, [], "on the 16 x 32 grid with no card")

    def states(self):
        """(name, how to put the screen in it) for each state the screen shows."""
        return (("default", lambda screen: None),)

    def settle(self, screen):
        """What the running screen does by itself between two paints (S17's tick refreshes it every 4 ms): nothing by default."""

    def check_state(self, name, put):
        """The state on a never-shown window at the page's own size (on the grid, no card, nothing squeezed) and on a shown window at
        each size of `SIZES` (`fixed_page.problems` is empty)."""
        window, screen = self.canonical(self.make)
        put(screen)
        self.relayout(window)
        self.settle(screen)
        self.relayout(window)
        self.assertIs(window.current(), screen)
        self.assertEqual(fixed_page.problems(window), [], f"{name}, the page's own size")
        self.on_the_grid(window)
        shown = self.window()
        shown_screen = self.make(shown)
        put(shown_screen)
        for width, height in SIZES:
            shown.resize(width, height)
            shown.show()
            for _ in range(3):
                self.app.processEvents()
            self.settle(shown_screen)
            for _ in range(3):
                self.app.processEvents()
            self.assertEqual(fixed_page.problems(shown), [], f"{name} at {shown.width()}x{shown.height()}")

    def every_state_fits(self):
        for name, put in self.states():
            with self.subTest(state=name):
                self.check_state(name, put)

    def text_fits_its_cells(self, root, message=""):
        """Every label of `root` has the cells its text takes (a label is as wide as its characters: none is clipped or squeezed)."""
        cell = cells.cell_w(root)
        for label in root.findChildren(CellLabel):
            if label.isVisibleTo(root):
                self.assertLessEqual(label.cols(), round(label.width() / cell), f"{message} {label.objectName()} {label.text()!r}")

    def not_pending(self, name, kind):
        ui_assertions.assert_no_exemptions(self)
        self.assertTrue(kind.GRID)


@CAREER
class ChooseOnTheGrid(Base):
    """S16 in each mode it has: the captain, a set-piece taker and the penalty order."""

    mode = "captain"
    takers = 11

    def make(self, window):
        model = holland()
        window.open_career(model)
        self.model = model
        words = list(model.state.managed_squad[:11])
        screen = ChooseScreen(window, model, self.mode, words, words[0], lambda value: None, role=2, takers=self.takers,
                              match="Holland v Norway", computer=words[1])
        screen.timer.stop()
        return window.push(screen)

    def longest(self, screen):
        """The longest text S16 shows: the eleven's names at twelve characters, the longest country in the frame."""
        data = screen.model.goaldat
        for word in screen.eleven:
            data.player_names[word] = "Abcdefghij"
            data.player_initials[word] = "X"
        screen.cards = [dict(card, full_name="X Abcdefghij") for card in screen.cards]
        data.country_names[screen.model.state.managed_country] = TRINIDAD
        screen._show()

    def states(self):
        def longest(screen):
            self.longest(screen)

        def last(screen):
            screen.move(-1)   # the highlight wraps to the eleventh

        def picks(screen):
            if screen.mode == "order":
                self.longest(screen)
                for _ in range(10):
                    screen.choose()
                    screen.move(1)

        return (("default", lambda screen: None), ("longest names", longest), ("last", last), ("picks", picks))

    def test_captain_fits_at_every_size_and_is_on_the_grid(self):
        self.mode = "captain"
        self.every_state_fits()

    def test_taker_fits_at_every_size_and_is_on_the_grid(self):
        self.mode = "taker"
        self.every_state_fits()

    def test_penalty_order_fits_at_every_size_and_is_on_the_grid(self):
        self.mode = "order"
        self.every_state_fits()

    def test_it_is_not_on_either_pending_list(self):
        """It was listed (reflow_pending, grid_pending) until T212: the helpers now hold it to fitting and to the grid."""
        self.not_pending("ChooseScreen", ChooseScreen)

    def test_its_panels_are_frames_and_the_card_is_the_squads(self):
        window, screen = self.canonical(self.make)
        self.assertIsInstance(screen.card, GridCard)
        self.assertEqual([frame.label for frame in screen.findChildren(Frame)],
                         ["name", "readiness", "skills", "tactics", "characteristics", "holland"])
        self.assertEqual(grid_check.cards(window), [])
        self.assertEqual(screen.findChildren(QLabel, "kbd"), [], "no boxed key cap on a grid screen")

    def test_the_card_the_strip_and_the_wait_are_where_the_cells_put_them(self):
        """Keep the decision over the card and the eleven at the foot of the card."""
        window, screen = self.canonical(self.make)
        cell, row = cells.cell_w(screen), cells.row_px(screen)
        self.assertEqual(round(screen.card.width() / cell), GridCard.COLS)
        self.assertEqual(round(screen.strip.width() / cell), 20)
        self.assertEqual(round(screen.card.height() / row), GridCard.ROWS)
        self.assertEqual(round(screen.strip.height() / row), 12, "its rule and the eleven, no taller")
        gap = screen.strip.x() - (screen.card.x() + screen.card.width())
        self.assertEqual(round(gap / cell), 1, "one empty cell separates")
        panel = screen.findChild(cells.Cells, "choicePrompt")
        self.assertIsNotNone(panel)
        self.assertIs(screen.wait_box.parentWidget(), panel)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        corner = screen.findChild(CornerBlock)
        self.assertEqual((corner.x(), corner.y()), (0, 0))
        self.assertGreater(panel.x(), corner.width())
        self.assertEqual(panel.height(), row * CornerBlock.ROWS)
        self.assertEqual(panel.x() + panel.width(), screen.card.width())
        self.assertIn("Holland v Norway", [label.text() for label in panel.findChildren(QLabel)])
        self.assertEqual(panel.geometry().bottom() + 1, screen.card.y())
        self.assertEqual(screen.strip.y() + screen.strip.height(), screen.card.y() + screen.card.height(),
                         "the eleven is level with the card's foot (no region of the page is left empty)")
        self.assertEqual(len(screen.strip.shown_texts()), 11)

    def test_each_mode_says_what_the_match_waits_for_in_the_rows_it_has(self):
        for mode in ("captain", "taker", "order"):
            with self.subTest(mode=mode):
                self.mode = mode
                window, screen = self.canonical(self.make)
                self.assertTrue(screen.wait_box.isVisibleTo(screen))
                self.assertLessEqual(len(screen.wait_detail.lines()), 3, screen.wait_detail.text())

    def test_choice_hints_fit_below_the_eleven_or_card(self):
        for mode in ("captain", "taker", "order"):
            with self.subTest(mode=mode):
                self.mode = mode
                window, screen = self.canonical(self.make)
                hint = screen.area.findChild(QLabel, "hint")
                self.assertIsNotNone(hint)
                self.assertTrue(hint.isVisibleTo(screen))
                self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
                self.assertEqual(len(screen.strip.shown_texts()), 11)
                if mode == "order":
                    self.assertIn("↑↓ then Enter", hint.text())
                    self.assertIn("Esc to undo", hint.text())
                    self.assertGreater(hint.y(), screen.card.geometry().bottom())
                    self.assertLess(hint.geometry().right(), screen.order_panel.x())
                    self.assertEqual(len(screen.order_slots), 11)
                else:
                    self.assertEqual(hint.text(), "Use ↑↓ to move")
                    self.assertEqual(hint.x(), screen.strip.x())
                    self.assertGreater(hint.y(), screen.strip.geometry().bottom())
                self.assertLess(hint.geometry().bottom(), screen.area.height())
                screen.computer_select()
                self.assertFalse(hint.isVisibleTo(screen))

    def test_only_the_order_replaces_its_headline_with_the_red_stencil(self):
        for mode in ("captain", "taker", "order"):
            with self.subTest(mode=mode):
                self.mode = mode
                window, screen = self.canonical(self.make)
                panel = screen.findChild(cells.Cells, "choicePrompt")
                title = panel.findChild(StencilTitle)
                if mode != "order":
                    self.assertIsNone(title)
                    self.assertTrue(screen.wait_head.isVisibleTo(screen))
                    self.assertIn("Holland v Norway", [label.text() for label in panel.findChildren(QLabel)])
                    continue
                self.assertIsNotNone(title)
                self.assertEqual((title.text, title.colour), ("Penalty Shoot-out", theme.TITLE_BANNER))
                self.assertGreaterEqual(title.height(), 1.3 * title.ink_box().height())
                self.assertLess(title.geometry().bottom(), screen.wait_box.y())
                self.assertFalse(screen.wait_head.isVisibleTo(screen))
                self.assertEqual(screen.wait_detail.text(), "Pick 11 takers in order.")
                screen.wait_detail.setText("The selected player is unavailable. Choose from the available players at this stop.")
                self.relayout(window)
                self.assertEqual(len(screen.wait_detail.lines()), 2)
                self.assertGreaterEqual(screen.wait_detail.height(), cells.row_px(screen, 2))
                self.assertEqual(len(screen.order_slots), 11)

    def test_the_bar_keeps_its_two_rows(self):
        for mode in ("captain", "taker", "order"):
            with self.subTest(mode=mode):
                self.mode = mode
                window, screen = self.canonical(self.make)
                self.assertEqual(screen.key_bar.height(), cells.span_px(screen, 2), "two rows, the page's own")
                self.assertEqual(screen.body.height(), window.page.height() - screen.key_bar.height())

    def test_the_order_shows_eleven_numbered_slots_and_undo_clears_only_the_last_pick(self):
        self.mode = "order"
        window, screen = self.canonical(self.make)
        self.assertEqual([number.text() for number, _ in screen.order_slots],
                         [str(number) for number in range(1, 12)])
        self.assertEqual([name.text() for _, name in screen.order_slots], [""] * 11)
        for number, name in screen.order_slots:
            self.assertEqual(name.x() - number.x(), round(3 * cells.cell_w(screen)))
        self.assertEqual(screen.order_panel.x(), screen.strip.x())
        self.assertGreater(screen.order_panel.y(), screen.strip.geometry().bottom())
        self.longest(screen)
        for _ in range(10):
            screen.choose()
            screen.move(1)
        self.relayout(window)
        self.assertEqual([name.text() for _, name in screen.order_slots], ["X Abcdefghij"] * 10 + [""])
        self.assertFalse(screen.done)
        screen.undo()
        screen.move(-2)
        screen.choose()  # an already picked player stays in their original slot
        self.assertEqual([name.text() for _, name in screen.order_slots], ["X Abcdefghij"] * 9 + [""] * 2)
        screen.move(1)
        screen.choose()
        screen.move(1)
        screen.choose()
        self.assertTrue(screen.done)
        self.assertEqual(screen.picks, screen.eleven)

    def test_short_penalty_order_only_numbers_the_required_slots(self):
        self.mode, self.takers = "order", 5
        _, screen = self.canonical(self.make)
        self.assertEqual([number.text() for number, _ in screen.order_slots], ["1", "2", "3", "4", "5"])


class FakeBridge:
    """A match day's bridge that never starts an engine: S17's polls find nothing (the shape of test_ui_replay_t181's)."""
    busy = True
    closed = False
    token = "synthetic"
    reports = []

    def __init__(self):
        self.acks = []

    def start(self, *args, **kwargs):
        return self.token

    def poll(self, token):
        return []

    def poll_frames(self, token):
        return []

    def ack_frames(self, token, sequence):
        self.acks.append(sequence)

    def pause(self, token):
        return True

    def frames_drained(self):
        return True

    def cancel_and_reap(self, token):
        self.busy = False

    def close(self):
        self.busy = False
        self.closed = True

    def answer(self, token, pairs, changes=None):
        pass


PITCH = requires.need(modules=("PySide6", "pygame"), **requires.HALFTIME)


@PITCH
class PitchOnTheGrid(Base):
    """S17, the screen that hosts the pitch: the band, the pitch's cells, the commentary and what is said at its foot, the stop on
    the key line (#862). The pitch's own drawing is not tested here (it is T179's)."""

    SEEN = 25
    names = None   # the two countries' names the match is made with (None: the fixture's)
    kind = None

    def make(self, window):
        from goal2.tests.test_ui_match_day_t167 import career
        from goal2.ui.match_day import for_window
        from goal2.ui.s17_pitch import MatchController, PitchScreen
        model = career()
        window.open_career(model)
        self.model = model
        day = for_window(window, model)
        day.fixture = model.state.campaign.next_fixture
        day.watch = True
        self.bridge = FakeBridge()
        controller = MatchController(model, day.fixture, self.bridge)
        controller.start()
        if self.names is not None:
            controller.display.countries = list(self.names)
        if self.kind is not None:
            controller.display.kind = self.kind
        day.controller = controller
        screen = window.push(PitchScreen(window, model, controller, day))
        screen.timer.stop()
        day.pitch = screen
        self.addCleanup(screen.stop_box.cancel)
        return screen

    def settle(self, screen):
        screen.refresh()   # the tick does it: the commentary is fitted to the cells it has, the badge placed

    def lines(self, screen, count=20):
        screen.lines = [f"{minute}′ A player with a long surname scored after an assist from Another Long Name." for minute in range(count)]
        # [designed: T374] The reader indexes each line's side (`show_commentary_page`), and `refresh` appends the two
        # lists together: a full commentary carries its sides, as test_commentary_pause_t185's does.
        screen.line_teams = [minute % 2 for minute in range(count)]
        screen.refresh()

    def opportunity(self, screen, keeper=False, injured=2):
        from types import SimpleNamespace
        words = screen.model.state.managed_squad
        data = dict(context="substitution_opportunity", request_substitution=True, keeper_unavailable=keeper,
                    timeout_polls=1000 if keeper else 400, poll_ms=10, eleven=list(words[:11]), bench=list(words[11:]),
                    substitutions_left=5, substitutions_now=True, injured=list(words[:injured]), requested=[[words[0], words[12]]],
                    refused="two goalkeepers are on the pitch and the other side has none, so the eleven is refused")
        decision = SimpleNamespace(data=data, minute=5, score=[0, 0])
        screen.controller.stop = decision
        screen.held = decision
        screen.show_opportunity(decision)

    def states(self):
        from goal2.ui import s17_pitch
        from goal2.ui.s18_stop import ACTION_REPLAY, NOTICE_OPPONENT, NOTICE_SHOOTOUT, SAVE_GOAL, SHOOTOUT, YES_NO
        from PySide6.QtCore import Qt

        def question(screen):
            screen.show_stop("replay", ACTION_REPLAY, "The goal's last seconds are replayed from the samples painted.", lambda key: None,
                             dict(YES_NO))

        def save_question(screen):
            screen.show_stop("save-goal", SAVE_GOAL, "", lambda key: None, dict(YES_NO))

        def opponent(screen):
            screen.show_stop(NOTICE_OPPONENT, "SUBSTITUTION Xxxxxxxxxxxx on for Yyyyyyyyyyyy " + "x" * 20,
                             f"{TRINIDAD}: {TRINIDAD} 12 - 12 {TRINIDAD}, 120′. Press any key: play on.", lambda key: None)

        def shootout(screen):
            screen.show_stop(NOTICE_SHOOTOUT, SHOOTOUT, "The match ends level: the penalty shoot-out follows.", lambda key: None)

        def requested(screen):
            screen.controller.substitution_requested = True
            screen.refresh()

        def notes(screen):
            for note in (s17_pitch.REQUESTED, s17_pitch.NO_SOUND, s17_pitch.HANG_ON,
                         "Made: " + ", ".join(f"X Xxxxxxxxxx on for Y Yyyyyyyyyy" for _ in range(3)) + "."):
                screen.controller.note = note
                screen.refresh()

        def paused(screen):
            screen.toggle_commentary()

        def result(screen):
            screen._result_text("REPLAY")

        return (("default", lambda screen: None), ("a full commentary", self.lines), ("replay question", question),
                ("save question", save_question), ("the other side's substitution", opponent), ("shoot-out notice", shootout),
                ("opportunity", self.opportunity), ("keeper opportunity", lambda screen: self.opportunity(screen, True, 3)),
                ("badge", requested), ("notes", notes), ("reading pause", paused), ("replay", result))

    def test_the_pitch_screen_fits_at_every_size_and_is_on_the_grid(self):
        self.every_state_fits()

    def test_the_longest_names_and_kind_fit_at_every_size(self):
        self.names = [TRINIDAD, "Neth. Antilles"]
        self.kind = "x" * 40
        self.check_state("the longest names", lambda screen: self.lines(screen))

    def test_it_is_not_on_either_pending_list(self):
        """It was listed (reflow_pending, grid_pending) until T212, with its saved variant: the helpers now hold both to the cells."""
        from goal2.ui.s17_pitch import PitchScreen
        self.not_pending("PitchScreen", PitchScreen)
        ui_assertions.assert_no_exemptions(self)

    def test_the_score_the_pitch_and_the_commentary_are_where_the_cells_put_them(self):
        """The four-row score beside the corner, with the pitch and commentary in their existing cells."""
        from goal2.ui.s17_pitch import COMMENTARY_COLS, HEAD_ROWS, PITCH_COLS, PITCH_ROWS
        window, screen = self.canonical(self.make)
        cell, row = cells.cell_w(screen), cells.row_px(screen)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        corner = screen.findChild(CornerBlock)
        self.assertEqual((corner.x(), corner.y()), (0, 0))
        self.assertGreaterEqual(screen.score_head.x(), corner.width())
        self.assertEqual(screen.pitch.y(), corner.height())
        self.assertEqual((HEAD_ROWS, PITCH_ROWS), (4, 21))
        self.assertEqual(round(screen.pitch.width() / cell), PITCH_COLS)
        self.assertEqual(round(screen.pitch.height() / row), PITCH_ROWS)
        self.assertEqual(round(screen.score_head.height() / row), HEAD_ROWS)
        frame = next(f for f in screen.findChildren(Frame) if f.label == "commentary")
        self.assertEqual(round(frame.width() / cell), COMMENTARY_COLS)
        gap = frame.x() - (screen.pitch.x() + screen.pitch.width())
        self.assertEqual(round(gap / cell), 1, "one empty cell separates")
        self.assertEqual(frame.y() - screen.pitch.y(), row, "a row under the pitch's top")
        self.assertEqual(frame.x() + frame.width(), window.page.width())
        self.assertEqual(grid_check.cards(window), [])

    def test_the_pitch_keeps_its_drawing_size_over_the_mockups_to_the_cell(self):
        """The pitch's drawing is T179's: the field is drawn in 18 of the widget's rows (1024 x 576 logical, as before #862) and
        paints at the scale of that size; the rows the widget gained are surround."""
        from goal2.ui import pitch
        from goal2.ui.s17_pitch import FIELD_ROWS
        window, screen = self.canonical(self.make)
        self.assertEqual((pitch.WIDTH, pitch.HEIGHT), (1000, 560), "the drawing's reference size is untouched")
        self.assertAlmostEqual(screen.pitch.scale(), 1024 / 1000, places=3)
        self.assertEqual(screen.pitch.drawing().height(), cells.row_px(screen, FIELD_ROWS))

    def test_the_commentary_keeps_whole_entries_in_the_rows_it_has(self):
        window, screen = self.canonical(self.make)
        self.lines(screen, 40)
        self.relayout(window)
        self.lines(screen, 40)
        rows = screen.commentary.height() // cells.row_px(screen)
        self.assertGreater(rows, 10)
        self.assertLessEqual(len(screen.commentary.lines()), rows)
        self.assertIn(screen.lines[-1], screen.commentary.text(), "the newest entry is shown whole")

    def test_reading_the_commentary_keeps_the_score_band_and_opens_no_banner(self):
        """[confirmed: match-commentary.png; owner playtest, 2026-12-03, #1058; T306] While reading, the score band stays
        and no PAUSED banner opens (the owner found it useless); the corner stays in view."""
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.wait_box.isVisibleTo(screen))
        screen.toggle_commentary()
        self.relayout(window)
        self.assertFalse(screen.wait_box.isVisibleTo(screen))
        self.assertTrue(screen.score_head.isVisibleTo(screen))
        self.assertTrue(screen.findChild(CornerBlock).isVisibleTo(screen))
        screen.toggle_commentary()
        self.relayout(window)
        self.assertTrue(screen.score_head.isVisibleTo(screen))
        self.assertFalse(screen.wait_box.isVisibleTo(screen))
    def test_the_bar_keeps_its_two_rows_whatever_the_keys_say(self):
        window, screen = self.canonical(self.make)
        rows = cells.span_px(screen, 2)
        self.assertEqual(screen.key_bar.height(), rows)
        for put in (lambda: screen._result_text("HANG ON A TICK"), lambda: screen.toggle_commentary(),
                    lambda: screen.toggle_commentary()):
            put()
            self.relayout(window)
            self.assertEqual(screen.key_bar.height(), rows)
            self.assertEqual(screen.body.height(), window.page.height() - rows)

    def test_the_stop_box_is_cells_a_whole_number_of_columns_and_rows_on_the_key_line(self):
        """[designed: owner, 2026-11-27, #862; confirmed: t156-067, t156-149, t156-175] The stop is on the key line, as the original's:
        across the screen in whole cells, its rows the key line's or its words', at the foot, outside the pitch's field."""
        from PySide6.QtCore import QRect
        window, screen = self.canonical(self.make)
        cell, row = cells.cell_w(screen), cells.row_px(screen)
        for name, put in self.states():
            if name not in ("replay question", "save question", "the other side's substitution", "shoot-out notice", "opportunity",
                            "keeper opportunity"):
                continue
            with self.subTest(state=name):
                screen.stop_box.cancel()
                put(screen)
                self.relayout(window)
                box = screen.stop_box
                self.assertTrue(box.open)
                self.assertTrue(screen.findChild(CornerBlock).isVisibleTo(screen))
                self.assertEqual(box.width(), screen.width())
                self.assertEqual(round(box.width() / cell), box.cols)
                self.assertEqual(box.height(), cells.span_px(screen, box.rows()))
                top = box.mapTo(screen, box.rect().topLeft())
                self.assertEqual((top.x(), top.y() + box.height()), (0, screen.height()), "at the foot")
                self.assertLessEqual(top.y(), screen.key_bar.mapTo(screen, screen.key_bar.rect().topLeft()).y(), "over the key line")
                field = screen.pitch.field()
                field = QRect(screen.pitch.mapTo(screen, field.topLeft()), field.size())
                self.assertFalse(QRect(top, box.size()).intersects(field), "the field stays in view")
                self.text_fits_its_cells(box, name)
                screen.stop_box.cancel()


@PITCH
class SavedPitchOnTheGrid(PitchOnTheGrid):
    """The saved goal's replay (SavedPitchScreen, goal2/ui/replays.py) is S17 over a recorded goal: the same cells."""

    def make(self, window):
        from goal2.tests.test_ui_match_day_t167 import career
        from goal2.tests.test_ui_replay_t181 import frames
        from goal2.ui import replays
        model = career()
        window.open_career(model)
        self.model = model
        goal = {"frames": frames(), "countries": ["Holland", "Romania"], "score": [0, 1], "minute": 3, "scorer": "A Player",
                "kits": {"shirt": [1, 2], "keeper": [3, 4]}, "kind": "FRIENDLY"}
        screen = replays.play_saved(window, model, {"kind": "goal", "data": goal})
        screen.timer.stop()
        self.addCleanup(screen.stop_box.cancel)
        return screen

    def states(self):
        return (("replay", lambda screen: None), ("a full commentary", self.lines))

    def test_it_is_a_saved_pitch_screen_on_the_cells(self):
        window, screen = self.canonical(self.make)
        self.assertEqual(type(screen).__name__, "SavedPitchScreen")
        self.assertEqual(round(screen.pitch.width() / cells.cell_w(screen)), 64)

    # the checks that need a live match (the stop box, the notes, the banner) are PitchOnTheGrid's own
    test_the_pitch_screen_fits_at_every_size_and_is_on_the_grid = PitchOnTheGrid.test_the_pitch_screen_fits_at_every_size_and_is_on_the_grid
    test_the_longest_names_and_kind_fit_at_every_size = None
    test_the_reading_pause_banner_takes_the_score_rows_and_the_score_comes_back = None
    test_the_stop_box_is_cells_a_whole_number_of_columns_and_rows_on_the_key_line = None
    test_the_bar_keeps_its_two_rows_whatever_the_keys_say = None
    test_it_is_not_on_either_pending_list = None
    test_the_pitch_keeps_its_drawing_size_over_the_mockups_to_the_cell = None
    test_the_commentary_keeps_whole_entries_in_the_rows_it_has = None
    test_the_score_the_pitch_and_the_commentary_are_where_the_cells_put_them = None


BENCH = requires.need(modules=("PySide6", "pygame"), **requires.HALFTIME)
LONG_REASON = ("This player has already been substituted and cannot return; choose a different player from the bench before "
               "continuing.")


@BENCH
class BenchOnTheGrid(Base):
    """S19 in each mode it has (make substitutions now, request, view, refused) and each state of its words: the pair chosen, the
    engine's reports, the longest names, injured/marked players with complete names and uniformly aligned one-row roster entries [designed: owner playtest, #754]."""

    mode = "now"
    injured = ()

    def make(self, window):
        from types import SimpleNamespace
        from goal2.tests.test_ui_match_day_t167 import career
        from goal2.ui.s19_bench import BenchAnswer, BenchScreen
        model = career()
        window.open_career(model)
        self.model = model
        words = model.state.managed_squad
        self.off, self.on = words[1], words[12]
        context = {"now": "half_time", "request": "pause", "view": "extra_time", "refused": "half_time"}[self.mode]
        data = dict(context=context, eleven=list(words[:11]), bench=list(words[11:]), substitutions_left=5,
                    injured=[words[w] for w in self.injured])
        if self.mode == "request":
            data.update(substitutions_now=False, request_substitution=False)
        decision = SimpleNamespace(minute=45, score=[0, 0], data=data)
        answer = BenchAnswer(model, decision)
        report = None
        if self.mode == "refused":
            report = dict(asked=[[self.off, self.on]], made=[], requested=[], refused=[[self.off, self.on, LONG_REASON]],
                          substitutions_left=5)
        screen = window.push(BenchScreen(window, model, answer, names=("Italy", "Poland"), report=report,
                                         request=lambda *values: None))
        screen.cue_timer.stop()
        self.addCleanup(screen.cue_timer.stop)
        return screen

    def settle(self, screen):
        screen.refresh()

    def long_names(self, screen):
        data = screen.model.goaldat
        for word in screen.answer.words():
            data.player_names[word] = "Abcdefghij"
            data.player_initials[word] = "X"
        screen.refresh()

    def pair(self, screen):
        screen.answer.enter(self.off)
        screen.answer.enter(self.on)
        screen.refresh()

    def states(self):
        def long_message(screen):
            # the longest the player is told at once: a pair made and one refused with the engine's longest reason (the T188 test's);
            # in the request mode no pair is made (no legal stop), so what is said there is the request's line, the original's
            # refusal of the eleven and the screen's own message
            if self.mode == "request":
                screen.answer.refused = "Y Yyyyyyyyyy has too many goalkeepers"   # the original's own kind of message (214B:1765)
                screen.message = "Substitution request cancelled."
            else:
                screen.feedback_report = dict(made=[[self.off, self.on]], refused=[[self.off, self.on, LONG_REASON]], requested=[])
            screen.refresh()

        def refused_eleven(screen):
            screen.answer.refused = "Y Yyyyyyyyyy has too many goalkeepers"   # the original's own kind of message (214B:1765)
            screen.refresh()

        def pending(screen):
            self.pair(screen)
            screen.pending = True
            screen.refresh()

        def marked(screen):
            screen.answer.first = self.off
            screen.refresh()

        def longest(screen):
            self.long_names(screen)
            self.pair(screen)

        def unlimited(screen):
            screen.answer.friendly = True
            screen.refresh()

        def injured(count):
            def put(screen):
                words = screen.answer.words()
                screen.answer.injured.update(words[1:1 + count])
                screen.row = 1
                screen.refresh()
            return put

        return (("default", lambda screen: None), ("a pair", self.pair), ("a mark", marked), ("long words", long_message),
                ("the original's refused eleven", refused_eleven), ("waiting for the reply", pending), ("longest names", longest),
                ("unlimited", unlimited), ("one injured", injured(1)), ("three injured", injured(3)),
                ("three injured with the longest names", lambda screen: (self.long_names(screen), injured(3)(screen))),
                ("three injured and a pair", lambda screen: (injured(3)(screen), self.pair(screen))))

    def test_make_substitutions_now_fits_at_every_size_and_is_on_the_grid(self):
        self.mode = "now"
        self.every_state_fits()

    def test_the_request_mode_with_its_button_fits_at_every_size_and_is_on_the_grid(self):
        self.mode = "request"
        self.every_state_fits()

    def test_the_view_mode_fits_at_every_size_and_is_on_the_grid(self):
        self.mode = "view"
        self.every_state_fits()

    def test_the_engines_refusal_fits_at_every_size_and_is_on_the_grid(self):
        self.mode = "refused"
        self.every_state_fits()

    def test_it_is_not_on_either_pending_list(self):
        """It was listed (reflow_pending, grid_pending) until T212: the helpers now hold it to fitting and to the grid."""
        from goal2.ui.s19_bench import BenchScreen
        self.not_pending("BenchScreen", BenchScreen)

    def test_its_panels_are_frames_and_the_card_is_the_squads(self):
        window, screen = self.canonical(self.make)
        self.assertIsInstance(screen.card, GridCard)
        self.assertEqual([frame.label for frame in screen.findChildren(Frame) if frame.isVisibleTo(screen)],
                         ["name", "readiness", "skills", "tactics", "characteristics", "holland"])
        self.assertEqual(grid_check.cards(window), [])
        self.assertEqual(screen.findChildren(QLabel, "kbd"), [], "no boxed key cap on a grid screen")

    def test_the_header_the_card_the_feedback_and_the_twenty_are_where_the_cells_put_them(self):
        """The mode and budget have their own closed boxes above the card, as in T156-R1 step 124."""
        from goal2.ui.s19_bench import FEEDBACK_ROWS, HEAD_ROWS
        window, screen = self.canonical(self.make)
        cell, row = cells.cell_w(screen), cells.row_px(screen)
        self.assertEqual(round(screen.card.width() / cell), GridCard.COLS)
        self.assertEqual(round(screen.card.height() / row), GridCard.ROWS)
        self.assertEqual(round(screen.strip.width() / cell), 20)
        self.assertEqual(round(screen.strip.height() / row), 26, "down to the foot of the body")
        self.assertEqual(round((screen.strip.x() - screen.card.x() - screen.card.width()) / cell), 1, "one empty cell separates")
        top = screen.mode_label.mapTo(screen, screen.mode_label.rect().topLeft()).y()
        self.assertEqual(screen.card.mapTo(screen, screen.card.rect().topLeft()).y(), top + HEAD_ROWS * row)
        corner = screen.findChild(CornerBlock)
        title = screen.findChild(StencilTitle)
        self.assertEqual((corner.x(), corner.y()), (0, 0))
        self.assertEqual(title.text, "Players")
        self.assertGreaterEqual(title.x(), corner.width())
        self.assertEqual(screen.note.y(), screen.card.y() + screen.card.height())
        self.assertEqual(round(screen.note.height() / row), FEEDBACK_ROWS)
        mode = screen.mode_label.parentWidget()
        budget = screen.counter.parentWidget()
        self.assertIs(mode.parentWidget(), screen.area)
        self.assertIs(budget.parentWidget(), screen.area)
        self.assertEqual(mode.x(), budget.x())
        self.assertEqual(mode.geometry().bottom() + 1, budget.y())
        for box in (mode, budget):
            image = box.grab().toImage()
            for x, y in ((0, image.height() // 2), (image.width() - 1, image.height() // 2),
                         (image.width() // 2, 0), (image.width() // 2, image.height() - 1)):
                self.assertEqual(image.pixelColor(x, y).name(), theme.FRAME)
        self.assertEqual(screen.counter.text(), "substitutions: unlimited (friendly)" if screen.answer.friendly else "substitutions left 5")

    def test_the_request_button_fits_in_the_header(self):
        self.mode = "request"
        window, screen = self.canonical(self.make)
        self.assertTrue(screen.request_button.isVisibleTo(screen))
        self.assertEqual(screen.request_button.height(), cells.row_px(screen))
        self.assertIs(screen.request_button.parentWidget(), screen.area)
        self.assertLess(screen.request_button.geometry().bottom(), screen.card.y())
        self.assertGreaterEqual(screen.mode_label.width(), 34 * round(cells.cell_w(screen)) - 1)

    def test_the_note_takes_three_rows_the_longest_refusal_included(self):
        self.mode = "refused"
        window, screen = self.canonical(self.make)
        rows = screen.note.height() // cells.row_px(screen)
        self.assertEqual(rows, 3)
        self.assertIn(LONG_REASON, screen.note.text())
        self.assertLessEqual(len(screen.note.lines()), rows)

    def test_the_card_says_a_players_live_injury_in_the_two_rows_it_has(self):
        """"INJURED — live match" is 20 characters, the readiness frame 13: two rows (S08's "ready to play" is one)."""
        window, screen = self.canonical(self.make)
        screen.answer.injured.add(self.off)
        screen.row = screen.answer.words().index(self.off)
        screen.refresh()
        self.relayout(window)
        self.assertIn("INJURED", screen.card.readiness.text())
        self.assertEqual(len(screen.card.readiness.lines()), 2)
        self.assertLessEqual(len(screen.card.readiness.lines()), screen.card.readiness.height() // cells.row_px(screen))

    def test_the_bar_keeps_its_two_rows_whatever_enter_says(self):
        """[designed: owner, 2026-11-27, #862/T241] The bar is two rows for each action Enter offers — take off, put
        on, cancel, unmark — and the wording is on the bar, not in a hint row of its own."""
        window, screen = self.canonical(self.make)
        rows = cells.span_px(screen, 2)
        for put in (lambda: None, lambda: screen.move(11), lambda: self.pair(screen), lambda: screen.move(-11)):
            put()
            self.relayout(window)
            self.assertEqual(screen.key_bar.height(), rows, screen.enter_hint_text())
            self.assertEqual(screen.body.height(), window.page.height() - rows)
            self.assertIn((("Enter",), screen.enter_hint_text()), screen.key_texts())
            self.assertFalse(screen.enter_hint.isVisibleTo(screen), "no hint row under the bar")

    def shown(self, injured):
        """The bench on a shown window at the page's own size, with `injured` (indices in the squad) said injured by the match. A desktop
        may clamp the window (a measured Windows runner gave 1440x1061, a scale of 0.98): what is asked of it is `fixed_page.problems`."""
        self.injured = injured
        window = self.window()
        screen = self.make(window)
        window.resize(*theme.PICTURE)
        window.show()
        for _ in range(3):
            self.app.processEvents()
        self.settle(screen)
        for _ in range(3):
            self.app.processEvents()
        return window, screen

    def test_injuries_and_pair_markers_keep_uniform_rows_and_complete_names(self):
        """[designed: owner playtest, #754] Status belongs in aligned columns, never in wrapped names."""
        self.injured=(1,)
        window,screen=self.canonical(self.make);self.long_names(screen)
        screen.answer.first=screen.answer.words()[1];self.settle(screen);self.relayout(window)
        unit=cells.row_px(screen)
        self.assertEqual([row.height() for row in screen.strip.rows],[unit]*20)
        for index,word in enumerate(screen.answer.words()):
            self.assertEqual(screen.strip.rows[index].cells[0].text(),full_name(screen.model,word))
        self.assertEqual(screen.strip.rows[1].cells[1].text(),"I*")
        screen.answer.first=None;screen.answer.chosen=[(self.off,self.on)];self.settle(screen)
        words=screen.answer.words()
        self.assertEqual(screen.strip.rows[words.index(self.off)].cells[1].text(),"Iv")
        self.assertEqual(screen.strip.rows[words.index(self.on)].cells[1].text()," ^")
        self.assertIn("I injured",screen.strip.legend.text())
        self.assertEqual(screen.strip.rows[2].y(),screen.strip.rows[1].y()+unit)
        self.assertEqual(fixed_page.problems(window),[])
        self.on_the_grid(window)

    def test_all_twenty_injured_players_fit_without_changing_row_heights_or_click_indices(self):
        """[designed: owner playtest, #754] No injury count may push a player off the roster."""
        self.injured=tuple(range(20))
        window,screen=self.canonical(self.make);self.settle(screen);self.relayout(window)
        unit=cells.row_px(screen)
        self.assertEqual(len(screen.strip.shown_texts()),20)
        self.assertEqual([r.height() for r in screen.strip.rows],[unit]*20)
        self.assertTrue(all('I' in r.cells[1].text() for r in screen.strip.rows))
        seen=[];screen.strip.chosen.connect(seen.append);screen.strip.rows[19].clicked.emit()
        self.assertEqual(seen,[19])
        self.assertEqual(fixed_page.problems(window),[])
        self.on_the_grid(window)

    def test_the_compact_xi_rule_is_continuous_at_fractional_scaling(self):
        env = os.environ | {"QT_QPA_PLATFORM": "offscreen", "QT_SCALE_FACTOR": "1.5"}
        result = subprocess.run(
            [sys.executable, "-c", "from goal2.tests.test_ui_grid_screens_t212 import "
             "assert_fractional_bench_rule; assert_fractional_bench_rule()"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_player_card_bars_show_the_exact_number_of_filled_blocks(self):
        _, screen = self.canonical(self.make)
        filled, empty = theme.BAR_FILLED, theme.BAR_EMPTY
        for panel, name, count in ((screen.card.skills, "keeping", 25),
                                   (screen.card.characteristics, "fitness", 14)):
            bar, label = panel.rows[name]
            self.assertEqual(bar.width() % round(cells.cell_w(screen)), 0)
            word = label.text()
            for value in (0, count // 2, count, None):
                with self.subTest(name=name, value=value):
                    panel.set(name, value, count, word)
                    image = bar.grab().toImage()
                    line = (image.pixelColor(x, image.height() // 2).name() for x in range(image.width()))
                    blocks = [colour for colour, _ in groupby(line) if colour in (filled, empty)]
                    expected = [] if value is None else [filled] * value + [empty] * (count - value)
                    self.assertEqual(blocks, expected)
                    self.assertEqual(label.text(), word)


@BENCH
class Bench22OnTheGrid(Base):
    """[designed: owner, 2026-11-27, #862/T241] The 22-place bench: the roster names its two sections in the rows the
    dropped legend frees, and Enter's wording sits on the key line instead of a hint row under it."""

    mode = "now"
    injured = ()

    def make(self, window):
        from types import SimpleNamespace
        from goal2.tests.test_ui_match_day_t167 import career
        from goal2.ui.s19_bench import BenchAnswer, BenchScreen
        model = career()
        window.open_career(model)
        model.resize_squad(22)
        pool = [w for w in model.state.campaign.reserve_ids if w not in model.state.managed_squad]
        for i, word in enumerate(pool[:2]):
            model.fill_extra(i, word)
        self.model = model
        words = list(model.state.managed_squad) + [w for w in model.state.extra_squad if w is not None]
        self.words, self.off, self.on = words, words[1], words[12]
        data = dict(context="half_time", eleven=words[:11], bench=words[11:], substitutions_left=5, injured=[])
        answer = BenchAnswer(model, SimpleNamespace(minute=45, score=[0, 0], data=data))
        screen = window.push(BenchScreen(window, model, answer, names=("Italy", "Poland")))
        screen.cue_timer.stop()
        self.addCleanup(screen.cue_timer.stop)
        return screen

    def states(self):
        def pair(screen):
            screen.answer.enter(self.off)
            screen.answer.enter(self.on)
            screen.refresh()

        def marked(screen):
            screen.answer.first = self.off
            screen.refresh()

        def pending(screen):
            pair(screen)
            screen.pending = True
            screen.refresh()

        def longest(screen):
            data = screen.model.goaldat
            for word in screen.answer.words():
                data.player_names[word] = "Abcdefghij"
                data.player_initials[word] = "X"
            screen.refresh()

        def injured(screen):
            screen.answer.injured.update(self.words[1:3])
            screen.refresh()

        return (("default", lambda screen: None), ("a pair", pair), ("a mark", marked),
                ("waiting for the reply", pending), ("longest names", longest), ("two injured", injured))

    def test_the_two_sections_are_named_and_the_last_reserve_keeps_its_row(self):
        window, screen = self.canonical(self.make)
        strip = screen.strip
        self.assertEqual([h.text() for h in strip.headers], ["starting eleven", "reserves"])
        self.assertTrue(all(h.isVisibleTo(screen) for h in strip.headers))
        self.assertEqual(len(strip.shown_texts()), 22)
        self.assertEqual(strip.headers[1].y(), strip.gap.y(), "the reserves' header sits on the boundary rule")
        self.assertLess(strip.headers[0].y(), strip.rows[0].y())
        self.assertLess(strip.rows[10].y(), strip.headers[1].y())
        self.assertLess(strip.headers[1].y(), strip.rows[11].y())
        self.assertTrue(strip.rows[-1].isVisibleTo(screen))
        self.assertLessEqual(strip.rows[-1].geometry().bottom(), strip.area.height())
        self.assertGreater(strip.legend.y(), strip.rows[-1].geometry().bottom())
        self.assertEqual(strip.legend.accessibleName(), "I injured · * marked · ^ on · v off")
        self.on_the_grid(window)
        self.assertEqual(fixed_page.problems(window), [])

    def test_the_twenty_place_bench_keeps_the_originals_unlabelled_roster(self):
        window, screen = self.canonical(lambda window: BenchOnTheGrid.make(self, window))
        self.assertEqual(screen.strip.headers, ())
        self.assertTrue(screen.strip.legend.isVisibleTo(screen))
        self.assertEqual(len(screen.strip.shown_texts()), 20)

    def test_enter_says_what_it_does_on_the_key_line(self):
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.enter_hint.isVisibleTo(screen), "no hint row under the bar")
        self.assertEqual(screen.enter_text.text(), "")
        self.assertEqual(dict(screen.key_texts())[("Enter",)], "Take off this player")
        screen.row = 12
        screen.refresh()
        self.assertEqual(dict(screen.key_texts())[("Enter",)], "Put on this player")
        screen.row = 1
        screen.answer.first = self.words[1]
        screen.refresh()
        self.assertEqual(dict(screen.key_texts())[("Enter",)], "Unmark this player")
        screen.answer.first = None
        screen.answer.enter(self.off)
        screen.answer.enter(self.on)
        screen.row = screen.answer.words().index(self.on)
        screen.refresh()
        self.assertEqual(dict(screen.key_texts())[("Enter",)], "Cancel this substitution")
        screen.pending = True
        screen.refresh()
        self.assertEqual(dict(screen.key_texts())[("Enter",)], "Applying substitution...")

    def test_the_request_and_refused_modes_carry_their_own_enter_wording(self):
        for mode in ("request", "refused", "view"):
            with self.subTest(mode=mode):
                self.mode = mode
                window, screen = self.canonical(lambda window: BenchOnTheGrid.make(self, window))
                caption = dict(screen.key_texts()).get(("Enter",))
                if mode == "refused":
                    self.assertEqual(caption, "Back to the match")
                elif mode == "view":
                    self.assertEqual(caption, "")
                else:
                    self.assertEqual(caption, "Request substitution" if screen.answer.can_request_substitution
                                     else "Substitutions only at a stoppage")
        self.mode = "now"

    def test_help_opened_on_the_bench_names_the_bench(self):
        """[designed: T243] S22's title names the screen it was opened on, so its labels describe the active screen."""
        window, screen = self.canonical(self.make)
        self.relayout(window)
        window.open_help()
        self.assertIn(screen.title, window.current().title)
        self.assertTrue(window.current().title.endswith(" · help"), window.current().title)

    def test_make_substitutions_now_fits_at_every_size_and_is_on_the_grid(self):
        self.mode = "now"
        self.every_state_fits()


def assert_fractional_bench_rule():
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication, QWidget
    from goal2.ui.cell_parts import BenchStrip

    app = QApplication([])
    theme.install(app)
    window = QWidget()
    window.resize(400, 1000)
    strip = BenchStrip(count=22)
    strip.setParent(window)
    strip.setGeometry(11, 11, 320, 950)
    strip.show_rows("Holland", [("D", "defence", f"Player {i + 1}") for i in range(22)], current=0)
    window.show()
    app.processEvents()
    pixmap = window.grab()
    ratio = pixmap.devicePixelRatio()
    if ratio != 1.5:
        raise AssertionError(f"Expected a 150% display, got {ratio}")
    image = pixmap.toImage()
    origin = strip.gap.mapTo(window, QPoint(0, 0))
    # [designed: owner, 2026-11-27, #862/T241] the reserves' header sits on the rule's row at its left, so the
    # line is checked from the end of the label to the strip's right edge
    left = math.ceil((origin.x() + strip.headers[1].width()) * ratio) + 2
    right = math.floor((origin.x() + strip.gap.width()) * ratio) - 2
    row = origin.y() * ratio
    if not any(all(image.pixelColor(x, y).name() == theme.FRAME for x in range(left, right))
               for y in range(math.floor(row) - 1, math.ceil(row) + 2)):
        raise AssertionError("The line between the starting XI and the bench is incomplete")



if __name__ == "__main__":
    unittest.main()
