"""[designed: owner, 2026-11-09, #667; T211b] The country (S04), team info (S07) and fixtures (S11) screens on the 16 x 32 grid.

The claim it protects: **these screens fit and sit on the grid.** [designed: owner, 2026-11-08; docs/design/ui-2026-11/
fidelity-review.md §3] Each is laid out in cells (goal2/ui/cells.py) with frames for panels (goal2/ui/frame.py): at 1440x1080,
1440x900 and 2110x1213 (and 1440x1061, what a measured Windows runner gave a window asked for 1440x1080) `fixed_page.problems` is
empty, every widget rectangle is a multiple of the cell (T210's check, at the 4:3 page's own size) and there is no card (`#box`,
`#boxHeading`); and the strict layout helpers enforce it everywhere else. It is true in every state the screens have, with the longest text each shows: the country card of each of the 128
countries fits the cells it is given, S04's name line open and its messages, S07's mark on a name of fifteen characters and the
performance panel, S11's longest kind and each message it says.

The geometry is measured on a window that is never shown where the grid is concerned (a desktop clamps a top-level window to its
work area); a shown window is asked for the sizes and the screen must fit the size it gets, whatever that is: no test here asserts a
size. The careers read GOAL.DAT and the E010 half-time template from the git-ignored `.cache/` and skip without them
(goal2/tests/requires.py).
"""
import shutil
import unittest

from goal2.tests import requires
from goal2.tests import ui_assertions
from goal2.tests import test_ui_boards_t178, test_ui_desk_t164
from goal2.tests.test_ui_boards_t178 import career, played_round
from goal2.tests.test_ui_desk_t164 import CAREER, holland
from goal2.tests.test_ui_grid_screens_t211 import SIZES, Base as GridBase

requires.require(modules=("PySide6",))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from goal2.desktop import data_setup, fixed_page  # noqa: E402
from goal2.game.country_card import card as country_card  # noqa: E402
from goal2.ui import cells, grid_check, s11_fixtures, theme  # noqa: E402
from goal2.ui.corner_block import CornerBlock  # noqa: E402
from goal2.ui.stencil import StencilTitle  # noqa: E402
from goal2.ui.cells import CellLabel, CellPara  # noqa: E402
from goal2.ui.frame import Frame  # noqa: E402
from goal2.ui.s04_country import GROUP, LIST_COLS, NAME_NOTE, CountryCard, CountryScreen  # noqa: E402
from goal2.ui.s07_team_info import MARK, TeamInfoScreen  # noqa: E402
from goal2.ui.s11_fixtures import (LATER_FRIENDLY, LATER_WATCH, OWN_WATCHED, VISIBLE, FixturesScreen)  # noqa: E402
from goal2.ui.s12_tournament import TournamentScreen  # noqa: E402
from goal2.ui.s13_history import HistoryScreen  # noqa: E402
from goal2.ui.screen import Clickable  # noqa: E402

SCREENS = ("CountryScreen", "TeamInfoScreen", "FixturesScreen")
LONGEST_KIND = "continental semi-finals and final"   # [confirmed: goal2.desktop.model.STAGES, the longest word `kind_word` gives]
TRINIDAD = "Trinidad/Tobago"                          # fifteen characters: the longest country name


def tearDownModule():
    test_ui_desk_t164.tearDownModule()
    test_ui_boards_t178.tearDownModule()


class Base(GridBase):
    EMPTY = ()   # the states with no row in the list: fewer widgets

    def data(self):
        """The new window's two files, copied from .cache/ into the window's data folder (S04 opens private careers from them)."""
        target = data_setup.Paths(self.tmp / "goal2")
        target.data.mkdir(parents=True, exist_ok=True)
        for name, _ in data_setup.TEMPLATE_MANIFEST:
            shutil.copyfile(requires.CACHE / name, target.data / name)

    def on_the_grid(self, window, at_least=100):
        """No widget off the cell, no card: and the check saw the page (a list with no rows has fewer widgets: `at_least`)."""
        found = grid_check.violations(window)
        self.assertGreater(len(grid_check.widgets(window)), at_least, "the check saw the page's widgets")
        self.assertEqual(found, [], "on the 16 x 32 grid with no card")

    def states(self):
        """(name, how to put the screen in it) for each state the screen shows."""
        return (("default", lambda screen: None),)

    def check_state(self, name, put):
        """The state on a never-shown window at the page's own size (on the grid, no card, nothing squeezed) and on a shown
        window at each size of `SIZES` (`fixed_page.problems` is empty)."""
        window, screen = self.canonical(self.make)
        put(screen)
        self.relayout(window)
        self.assertIs(window.current(), screen)
        self.assertEqual(fixed_page.problems(window), [], f"{name}, the page's own size")
        self.on_the_grid(window, 100 if name not in self.EMPTY else 20)
        shown = self.window()
        shown_screen = self.make(shown)
        put(shown_screen)
        for width, height in SIZES:
            shown.resize(width, height)
            shown.show()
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

    def rows_of(self, para):
        return para.height() // cells.row_px(para)

    def key_bar_is_two_rows(self, window, screen):
        self.assertEqual(screen.key_bar.height(), cells.span_px(screen, 2), "two rows, the page's own")
        # [designed: owner, 2026-11-28, #673] A screen whose title bar the corner block replaces gives the bar's row to the body.
        title = cells.row_px(screen) if screen.shows_title_bar else 0
        self.assertEqual(screen.body.height(),
                         window.page.height() - title - screen.key_bar.height())

    def not_pending(self, name, kind):
        ui_assertions.assert_no_exemptions(self)
        self.assertTrue(kind.GRID)


@CAREER
class CountryOnTheGrid(Base):
    """S04 with its card, its list of sixteen and its name line."""

    def make(self, window):
        self.data()
        screen = window.push(CountryScreen(window, 2028))
        screen.settle()
        return screen

    def states(self):
        def go_to(name):
            def put(screen):
                screen.index = next(i for i, c in enumerate(screen.order) if c[1] == name)
                screen.settle()
                screen._show()
            return put

        def naming(screen):
            screen.press_enter_key()
            screen.field.set_text("Trinidad Tobago")   # fourteen characters: the line is full

        def empty_name(screen):
            screen.press_enter_key()
            screen.press_enter_key()   # "Type the manager's name first"

        def world(screen):
            screen.toggle_rank()

        def second_group(screen):
            screen.group(1)

        def unknown(screen):
            # a country the route has not decoded: no strips, the words of `NOT_DECODED` for the rest
            data = dict(screen.card)
            data.pop("strips", None)
            data.pop("top_world", None)
            data.pop("top_continental", None)
            screen.card = data
            screen._show_card()
        return (("denmark, the first", lambda screen: None), ("the longest name", go_to(TRINIDAD)), ("naming", naming),
                ("an empty name", empty_name), ("world rank", world), ("the second group", second_group),
                ("undecoded fields", unknown))

    def test_the_originals_corner_block_names_the_country_screen(self):
        """[designed: owner, 2026-11-28, #673; T251; confirmed: country-select.png] the corner block at the top left,
        the prompt and the level beside it, the card under the block and the country list down the right-hand side."""
        window, screen = self.canonical(self.make)
        corner = screen.findChild(CornerBlock)
        self.assertIs(screen.corner, corner)
        self.assertEqual((corner.x(), corner.y()), (0, 0), "the corner block at the page's top left")
        self.assertFalse(screen.name_label.isVisibleTo(screen), "no title bar")
        self.assertGreaterEqual(screen.prompt.x(), corner.x() + corner.width(), "the prompt beside the block")
        card_top = screen.card_view.mapTo(screen, QPoint(0, 0)).y()
        self.assertGreaterEqual(card_top, corner.mapTo(screen, QPoint(0, 0)).y() + corner.height(), "the card under it")
        self.assertGreaterEqual(screen.countries_frame.mapTo(screen, QPoint(0, 0)).x(),
                                screen.card_view.x() + screen.card_view.width(), "the list right of the card")
        self.assertLessEqual(card_top + screen.card_view.height(), window.page.height() - screen.key_bar.height(),
                             "the card inside the page")

    def test_the_country_list_shows_the_primary_shirt_in_both_ranking_modes(self):
        window, screen = self.canonical(self.make)
        for _ in range(2):
            screen.index = next(i for i, country in enumerate(screen.order) if country[1] == 'Italy')
            screen._show()
            row = screen.visible_names().index('Italy')
            self.assertIn(screen.shirt_swatches[row].colour.name(), ('#0000aa', '#5555ff'))
            self.assertFalse(any(label.text() == 'level of difficulty' for label in screen.findChildren(QLabel)))
            ui_assertions.assert_fits(self, window)
            screen.toggle_rank()

    def test_the_browse_hint_stays_above_the_card_and_follows_name_entry(self):
        from PySide6.QtTest import QTest

        window, screen = self.fitting(self.make)
        hint = getattr(screen, "browse_hint", None)
        self.assertIsNotNone(hint)
        self.assertTrue(hint.isVisibleTo(screen))
        self.assertEqual(hint.text(), "Use ←→↑↓ to browse, then Enter to select")
        self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
        self.assertGreaterEqual(hint.x(), screen.corner.geometry().right() + 1)
        self.assertLess(hint.geometry().bottom(), screen.card_view.y())
        self.assertLess(hint.geometry().right(), screen.countries_frame.x())
        QTest.keyClick(window, Qt.Key.Key_Return)
        self.assertTrue(screen.naming)
        self.assertFalse(hint.isVisibleTo(screen))
        QTest.keyClick(window, Qt.Key.Key_Escape)
        self.assertFalse(screen.naming)
        self.assertTrue(hint.isVisibleTo(screen))

    def test_the_rank_hint_sits_above_both_full_lists_and_clears_while_naming(self):
        from PySide6.QtTest import QTest

        window, screen = self.fitting(self.make)
        hint = getattr(screen, "rank_hint", None)
        self.assertIsNotNone(hint)
        self.assertTrue(hint.isVisibleTo(screen))
        self.assertEqual(hint.text(), "Ins swaps world/continental")
        self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
        self.assertEqual(hint.x(), screen.countries_frame.x())
        self.assertLess(hint.geometry().bottom(), screen.countries_frame.y())
        self.assertLess(screen.countries_frame.geometry().bottom(), screen.name_frame.y())
        self.assertLess(screen.name_frame.geometry().bottom(), screen.body.height())

        for ranking in ("world rank", "continental rank"):
            QTest.keyClick(window, Qt.Key.Key_Insert)
            self.assertEqual(screen.countries_frame.label, ranking)
            self.assertEqual(sum(row.isVisibleTo(screen) for row in screen.rows), GROUP)
            self.assertTrue(hint.isVisibleTo(screen))
        QTest.keyClick(window, Qt.Key.Key_Return)
        self.assertTrue(screen.naming)
        self.assertFalse(hint.isVisibleTo(screen))
        QTest.keyClick(window, Qt.Key.Key_Escape)
        self.assertFalse(screen.naming)
        self.assertTrue(hint.isVisibleTo(screen))

    def test_the_country_screen_fits_in_every_state_at_every_size_and_is_on_the_grid(self):
        self.every_state_fits()

    def test_it_is_not_on_either_pending_list(self):
        """It was listed (reflow_pending: 1688x1176 needed, grid_pending: 174 widgets off the cell and 11 cards) until T211b."""
        self.not_pending("CountryScreen", CountryScreen)

    def test_an_undecoded_rank_reads_a_question_mark_in_the_ruled_card(self):
        """[designed: T296] The ruled card's ranking columns are three cells: a top rank the route has not decoded reads
        `?`, decoded ones their number."""
        window, screen = self.canonical(self.make)
        data = dict(screen.card)
        data.pop("top_world", None)
        data.pop("top_continental", None)
        screen.card = data
        screen._show_card()
        self.assertEqual((screen.card_view.ranks["top_world"].text(), screen.card_view.ranks["top_continental"].text()),
                         ("?", "?"))
        self.assertTrue(screen.card_view.ranks["world"].text().isdigit())

    def test_its_panels_are_frames_a_rule_with_its_lowercase_label_and_none_is_a_card(self):
        window, screen = self.canonical(self.make)
        labels = [frame.label for frame in screen.findChildren(Frame)]
        # [confirmed: country-select.png; T296] the card is the original's ruled panel; the list and name are frames
        self.assertEqual(sorted(labels), ["continental rank", "manager's name"])
        self.assertEqual(sorted(screen.card_view.headings), sorted(["team", "manager", "ranking", "line-up", "skills",
                                                                     "tactics", "team tactics", "player defaults",
                                                                     "characteristics"]))
        for frame in screen.findChildren(Frame):
            self.assertEqual(frame.rule.text()[0], "-")
            self.assertEqual(len(frame.rule.text()), frame.rule.cols(), "dashes to the panel's edge")
        self.assertEqual(grid_check.cards(window), [])
        self.assertEqual(screen.findChildren(QLabel, "boxHeading"), [])

    def test_the_card_and_the_list_fill_the_page_across_a_cell_apart(self):
        """The card is 60 cells, the list 29 and a cell between them: the 90 columns of the page, as S07's."""
        window, screen = self.canonical(self.make)
        cell = cells.cell_w(screen)
        self.assertEqual(round(screen.card_view.width() / cell), CountryCard.COLS)
        self.assertEqual(round(screen.countries_frame.width() / cell), LIST_COLS)
        gap = screen.countries_frame.x() - (screen.card_view.x() + screen.card_view.width())
        self.assertEqual(round(gap / cell), 1, "one empty cell separates")
        self.assertEqual(CountryCard.COLS + 1 + LIST_COLS, theme.COLS)
        self.assertEqual(len(screen.rows), GROUP)

    def test_every_country_of_the_game_fits_the_cells_its_card_gives_it(self):
        """The 128 countries' cards: no value is longer than its cells (the longest name, manager, status, tactic word, ...)."""
        window, screen = self.canonical(self.make)
        from goal2.desktop.native_team_info import read_card
        for number in range(1, 129):   # [designed: T333] each card as S04 reads it, from the native new game's world
            data = read_card(screen.native_world(number), number)
            screen.card_view.set_card(data)
            self.text_fits_its_cells(screen.card_view, f"country {number}")
        self.assertEqual(screen.card_view.name.text(), {c[0]: c[1] for c in screen.countries}[128])

    def test_the_first_match_and_the_level_of_difficulty_are_rows_across_the_page(self):
        window, screen = self.canonical(self.make)
        self.assertEqual(screen.first.height(), cells.row_px(screen), "one row")
        longest = "first: 2028 Continental qualifying: " + TRINIDAD + " / Qualifier"   # the longest first match of a 2028 or 1993 start
        screen.first.setText(longest)
        self.text_fits_its_cells(screen.area)
        self.assertLessEqual(len(longest), theme.COLS)

    def test_the_card_still_takes_the_first_match_as_it_did_and_writes_it_to_the_line_over_the_page(self):
        """`CountryCard.set_card(card, average, first)`, as T201's test calls it: the first match is the screen's own row."""
        window, screen = self.canonical(self.make)
        screen.card_view.set_card(screen.card, screen.average, "2028 Qualifier: Austria / Friendly")
        self.assertEqual(screen.first.text(), "first: 2028 Qualifier: Austria / Friendly")
        self.assertIs(screen.card_view.first, screen.first)
        self.assertEqual(screen.card_view.findChildren(QLabel, "first"), [])

    def test_the_name_line_and_what_it_says_fit_the_rows_they_have(self):
        window, screen = self.canonical(self.make)
        for message in (NAME_NOTE, "Type the manager's name first: 14 characters at most.", "x" * 60):
            screen._note(message)
            self.assertLessEqual(len(screen.name_note.lines()), self.rows_of(screen.name_note), message)
        self.assertEqual(self.rows_of(screen.name_note), 3)

    def test_the_bar_keeps_its_two_rows_for_each_enter_hint(self):
        window, screen = self.canonical(self.make)
        self.key_bar_is_two_rows(window, screen)
        for put in (lambda: screen.press_enter_key(), lambda: screen.escape()):
            put()
            self.relayout(window)
            self.key_bar_is_two_rows(window, screen)

    def test_the_list_highlights_one_row_and_a_click_chooses_it(self):
        window, screen = self.canonical(self.make)
        self.assertEqual([row.on for row in screen.rows].count(True), 1)
        self.assertEqual(screen.visible_ranks()[0], "1")
        screen.rows[3].clicked.emit()
        self.assertEqual(screen.index, 3)


@CAREER
class TeamInfoOnTheGrid(Base):
    """S07 with the card, the heading and the sixteen countries, the next opponent marked."""

    def make(self, window):
        model = holland()
        window.open_career(model)
        screen = window.push(TeamInfoScreen(window, model))
        screen.settle()
        return screen

    def states(self):
        def opponent(name):
            def put(screen):
                number = next(c[0] for c in screen.order if c[1] == name)
                screen.opponent = number
                screen.index = next(i for i, c in enumerate(screen.order) if c[0] == number)
                screen.settle()
                screen._show()
            return put

        def performance(screen):
            screen.card_view.match_context = True   # the original's active match: the performance bars (T198)
            screen.previewed = None
            screen.preview()

        def continental(screen):
            screen.toggle_rank()

        def message(screen):
            screen.say("x" * 58)
        return (("the next opponent", lambda screen: None), ("the longest name, marked", opponent(TRINIDAD)),
                ("continental rank", continental), ("the performance shown", performance), ("a message", message))

    def test_the_team_info_screen_fits_in_every_state_at_every_size_and_is_on_the_grid(self):
        self.every_state_fits()

    def test_the_corner_and_title_sit_above_the_complete_match_card_and_country_list(self):
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.shows_title_bar)
        corner = screen.findChild(CornerBlock)
        self.assertEqual(corner.pos(), QPoint(0, 0))
        row_height = cells.row_px(screen)
        self.assertEqual(screen.card_view.y(), CornerBlock.ROWS * row_height)
        self.assertEqual(screen.countries_frame.y(), screen.card_view.y())
        self.assertEqual(screen.card_view.y() + screen.card_view.height(), screen.area.rows * row_height)
        title = screen.area.findChild(QLabel, "h1")
        self.assertEqual(title.text(), screen.title)
        self.assertGreaterEqual(title.x(), corner.width())
        card = screen.card_view
        data = dict(screen.card, performance=screen.card["team_skills"])
        card.match_context = True
        card.set_card(data)
        self.relayout(window)
        self.assertFalse(card.performance_heading.isHidden())
        # [confirmed: m244-team-info-2030.png; T295] the ruled card: performance under the skills on the left half,
        # inside the card; the tactics stay on the right half whether or not it shows
        self.assertIsNone(card.tactics_frame)
        self.assertGreater(card.performance_heading.y(), card.skills.y())
        self.assertLessEqual(card.performance_heading.geometry().bottom(), card.height())
        self.assertLess(card.performance_heading.geometry().right(), card.headings["tactics"].x())
        card.match_context = False
        card.set_card(data)
        self.relayout(window)
        self.assertTrue(card.performance_heading.isHidden())

    def test_team_info_hints_keep_the_card_and_list_and_describe_their_keys(self):
        from PySide6.QtTest import QTest

        window, screen = self.fitting(self.make)
        navigation = getattr(screen, "navigation_hint", None)
        self.assertIsNotNone(navigation)
        self.assertEqual(navigation.lines(), ["Use ←→↑↓ to select", "", "Enter for fixtures", "", "Esc to exit"])
        self.assertEqual(screen.rank_hint.text(), "Ins swaps world/continental")
        for hint in (navigation, screen.rank_hint):
            self.assertTrue(hint.isVisibleTo(screen))
            self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
            self.assertLess(hint.geometry().bottom(), screen.card_view.y())
        self.assertLess(navigation.geometry().right(), screen.countries_frame.x())
        self.assertEqual(screen.rank_hint.x(), screen.countries_frame.x())
        self.assertEqual(sum(row.isVisibleTo(screen) for row in screen.rows), GROUP)

        chosen = screen.chosen()
        QTest.keyClick(window, Qt.Key.Key_Insert)
        self.assertEqual(screen.countries_frame.label, "continental ranking")
        self.assertEqual(screen.chosen(), chosen)
        QTest.keyClick(window, Qt.Key.Key_Return)
        self.assertIsInstance(window.current(), FixturesScreen)
        self.assertEqual(window.current().country, chosen[0])
        QTest.keyClick(window, Qt.Key.Key_Escape)
        self.assertIs(window.current(), screen)

    def test_it_is_not_on_either_pending_list(self):
        self.not_pending("TeamInfoScreen", TeamInfoScreen)

    def test_its_country_list_frame_names_the_ranking_in_use(self):
        window, screen = self.canonical(self.make)
        labels = [frame.label for frame in screen.findChildren(Frame)]
        self.assertEqual(labels, ["world ranking"], "the card is one ruled panel, the list its own frame")
        self.assertEqual(sorted(screen.card_view.headings), sorted(["team", "manager", "ranking", "line-up", "skills",
                                                                     "tactics", "team tactics", "player defaults",
                                                                     "characteristics"]))
        self.assertEqual(grid_check.cards(window), [])
        self.assertEqual(screen.countries_frame.y(), screen.card_view.y())
        chosen = screen.chosen()
        screen.toggle_rank()
        self.assertEqual(screen.countries_frame.label, "continental ranking")
        self.assertEqual(screen.chosen(), chosen)
        start = screen.index // 16 * 16
        self.assertEqual(screen.group_note.text(), f"{start + 1}–{start + 16} of 128")

    def test_the_card_is_the_original_ruled_panel(self):
        """[confirmed: m244-team-info-2030.png; designed: owner, 2026-12-02, #862; T295] One ruled panel: the left half's
        headings start at the left, the right half's end at the right, a line's value ends at the card's edge with a rule
        from its label, a bar's label is joined to its bar, and nothing inside the card is a framed box."""
        from goal2.ui.country_parts import CardLine, CardRule
        window, screen = self.canonical(self.make)
        card = screen.card_view
        cell = cells.cell_w(card)
        self.assertEqual(card.findChildren(Frame), [])
        left = [card.headings[key] for key in ("team", "manager", "ranking", "line-up", "skills")]
        right = [card.headings[key] for key in ("tactics", "team tactics", "player defaults", "characteristics")]
        for heading in left:
            self.assertEqual(heading.x(), 0)
            self.assertTrue(heading.text().startswith(heading.label.replace(" ", "-")), heading.text())
            self.assertLess(heading.geometry().right(), card.RIGHT_AT * cell)
        for heading in right:
            self.assertEqual(round(heading.x() / cell), card.RIGHT_AT)
            self.assertTrue(heading.text().endswith(heading.label.replace(" ", "-")), heading.text())
            self.assertTrue(heading.text().startswith("-"), heading.text())
        self.assertEqual(card.headings["ranking"].text()[:15], "ranking-now-top")
        for values in (card.tactics, card.defaults):
            for value in values.values():
                line = value.parentWidget()
                self.assertIsInstance(line, CardLine)
                self.assertTrue(value.alignment() & Qt.AlignmentFlag.AlignRight)
                self.assertEqual(round((line.mapTo(card, QPoint(0, 0)).x() + line.width()) / cell), card.COLS)
                self.assertTrue(value.text(), "every line has its value")
        self.assertEqual(len(card.skills.findChildren(CardRule)), 3, "keeper, defence and attack are joined to their bars")
        self.assertEqual(card.skills.cols, 33)
        self.on_the_grid(window, 20)

    def test_the_card_is_the_same_60_cells_as_s04s_and_the_list_the_same_29(self):
        window, screen = self.canonical(self.make)
        cell = cells.cell_w(screen)
        self.assertEqual(round(screen.card_view.width() / cell), CountryCard.COLS)
        self.assertEqual(round(screen.countries_frame.width() / cell), LIST_COLS)
        self.assertEqual(round((screen.countries_frame.x() - screen.card_view.x() - screen.card_view.width()) / cell), 1)

    def test_the_mark_is_in_the_second_cell_of_the_next_opponents_row_alone(self):
        window, screen = self.canonical(self.make)
        marks = screen.marks()
        self.assertEqual(sum(1 for mark in marks if mark), 1)
        self.assertIn(MARK, marks)
        row = screen.rows[marks.index(MARK)]
        self.assertEqual(row.cells[0].width() + cells.cell_w(screen) + row.cells[1].width(),
                         row.width(), "the name, a cell, the mark: the list's 29")
        for country, other in zip(screen.visible_names(), screen.rows):
            if other is not row:
                self.assertEqual(other.cells[1].text(), "-" * (LIST_COLS - len(country) - 3))

    def test_every_country_of_the_game_fits_the_cells_its_card_gives_it(self):
        window, screen = self.canonical(self.make)
        for number in range(1, 129):
            data = country_card(screen.model.state, number, screen.model.goaldat)
            screen.card_view.set_card(data)
            self.text_fits_its_cells(screen.card_view, f"country {number}")

    def test_a_wide_font_keeps_the_last_glyph_inside_the_country_cell(self):
        _, screen = self.canonical(self.make)
        label = screen.rows[0].cells[0]
        length = len(label.text())
        font = label.font()
        font.setStretch(200)
        label.setFont(font)
        prefix = " " * (length - 1)
        self.assertGreater(label.fontMetrics().horizontalAdvance(prefix), label.width())
        label.setText(" " * length)
        blank = label.grab().toImage()
        label.setText(prefix + "X")
        self.assertNotEqual(label.grab().toImage(), blank)

    def test_the_bar_keeps_its_two_rows_for_each_enter_hint(self):
        window, screen = self.canonical(self.make)
        self.key_bar_is_two_rows(window, screen)
        screen.index = next(i for i, c in enumerate(screen.order) if c[1] == TRINIDAD)
        screen._show()
        self.relayout(window)
        self.assertEqual(screen.enter_text.text(), "Fixtures")
        self.key_bar_is_two_rows(window, screen)

    def test_a_message_fits_its_two_rows(self):
        window, screen = self.canonical(self.make)
        screen.say("Nothing to say about this country: " + "x" * 20)
        self.assertLessEqual(len(screen.note.lines()), self.rows_of(screen.note))


@CAREER
class FixturesOnTheGrid(Base):
    """S11: the round (longer than the screen), a country's coming fixtures, each message it says and the states without a list."""
    EMPTY = ("no schedule", "stage complete")

    def make(self, window, country=None, back="desk"):
        model = played_round(career())   # round 2 is longer than the screen
        window.open_career(model)
        return window.push(FixturesScreen(window, model, country=country, back=back))

    def states(self):
        def last(screen):
            for _ in screen.items:
                screen.move(1)

        def longest_row(screen):
            # the longest names and kind a row has: fifteen characters before and after the v, the longest stage's word
            screen.items = [dict(row, first_name=TRINIDAD, second_name=TRINIDAD, kind_name=LONGEST_KIND) for row in screen.items]
            screen._show()

        def message(text):
            def put(screen):
                screen.message = text
                screen._show()
            return put

        def no_schedule(screen):
            screen.listing, screen.items = None, []
            screen._show()

        def stage_complete(screen):
            screen.items = []
            screen._show()
        return (("the round", lambda screen: None), ("the last row", last), ("the longest names and kind", longest_row),
                ("watch later", message(LATER_WATCH)), ("friendly later", message(LATER_FRIENDLY)), ("always watched", message(OWN_WATCHED)),
                ("no schedule", no_schedule), ("stage complete", stage_complete))

    def test_the_fixtures_screen_fits_in_every_state_at_every_size_and_is_on_the_grid(self):
        self.every_state_fits()

    def test_a_countrys_coming_fixtures_fit_too(self):
        for country, name in ((20, "Holland"), (next(c[0] for c in holland_countries() if c[1] == TRINIDAD), TRINIDAD)):
            with self.subTest(country=name):
                window = self.window()
                self.make(window, country=country, back="team info")
                for width, height in SIZES:
                    window.resize(width, height)
                    window.show()
                    for _ in range(3):
                        self.app.processEvents()
                    self.assertEqual(fixed_page.problems(window), [], f"{name} at {window.width()}x{window.height()}")
                canonical, screen = self.canonical(lambda w: self.make(w, country=country, back="team info"))
                self.assertIn(name, screen.heading())
                self.on_the_grid(canonical)

    def test_it_is_not_on_either_pending_list(self):
        self.not_pending("FixturesScreen", FixturesScreen)

    def test_its_panel_is_a_frame_with_the_heading_on_its_rule_and_the_columns_are_labels(self):
        window, screen = self.canonical(self.make)
        frames = screen.findChildren(Frame)
        self.assertEqual([frame.label for frame in frames], [screen.heading().lower()])
        # [designed: T247] the stencil title above the list says `Fixtures`: the rule names the round instead
        self.assertEqual(frames[0].rule.text()[:6], "-round")
        self.assertEqual(grid_check.cards(window), [])
        header = [w for w in screen.findChildren(Clickable, "listRow") if w.index == -1][0]
        self.assertEqual(header.texts(), ["watch", "", "", "", "match", "at kick-off"])

    def test_it_shows_sixteen_rows_the_originals(self):
        """[confirmed: docs/original-game/images/fixtures-watch.png] the original's list is sixteen rows; S11 held fourteen at 24 px."""
        window, screen = self.canonical(self.make)
        self.assertEqual(VISIBLE, 16)
        self.assertEqual(len(screen.shown_rows()), 16)
        self.assertEqual(s11_fixtures.WIDTHS, (6, 16, 3, 16, 34, 15))
        self.assertEqual(sum(s11_fixtures.WIDTHS), theme.COLS, "across the 90 columns of the page")

    def test_a_row_is_a_row_of_cells_and_the_columns_stand_in_the_same_cells_on_each_row(self):
        window, screen = self.canonical(self.make)
        cell = cells.cell_w(screen)
        xs = {tuple(cell_.x() for cell_ in row.cells) for row in screen.rows}
        self.assertEqual(len(xs), 1, "every row's cells are at the same columns")
        for row in screen.rows:
            self.assertEqual([round(widget.width() / cell) for widget in row.cells], list(s11_fixtures.WIDTHS))
        self.assertEqual(round(screen.rows[0].width() / cell), theme.COLS)

    def test_the_count_the_note_and_what_enter_said_take_the_rows_they_have(self):
        window, screen = self.canonical(self.make)
        for message in (LATER_WATCH, LATER_FRIENDLY, OWN_WATCHED, "x" * 150):
            screen.message = message
            screen._show()
            self.assertLessEqual(len(screen.note.lines()), self.rows_of(screen.note), message)
        self.assertEqual(self.rows_of(screen.empty), 1)
        self.assertLessEqual(len("No coming fixtures: the stage is complete, and the next one is not reached yet (T170)."), theme.COLS)
        note = [w for w in screen.findChildren(CellPara) if w.text().startswith(s11_fixtures.NOTE[:10])][0]
        self.assertLessEqual(len(note.lines()), self.rows_of(note))

    def test_the_originals_corner_stencil_title_and_hints_carry_the_top(self):
        """[designed: owner, 2026-11-28, #673/#674; T247; confirmed: fixtures-watch.png] the corner block at the top left,
        `Fixtures` in outline beside it with `and results` in cyan under it, and the Enter note in the hints' magenta at
        the top right, where the original puts `Use ↑↓ to scroll`."""
        window, screen = self.canonical(self.make)
        corner = screen.findChild(CornerBlock)
        self.assertIs(screen.corner, corner)
        self.assertEqual((corner.x(), corner.y()), (0, 0), "the corner block at the page's top left")
        self.assertFalse(screen.name_label.isVisibleTo(screen), "no title bar")
        self.assertIsInstance(screen.stencil, StencilTitle)
        self.assertEqual(screen.stencil.text, "Fixtures")
        self.assertEqual(screen.subtitle.text(), "and results")
        self.assertGreaterEqual(screen.stencil.x(), corner.x() + corner.width(), "the title beside the corner")
        self.assertGreaterEqual(screen.subtitle.y(), screen.stencil.y() + screen.stencil.height(), "the subtitle under it")
        first_row = screen.rows[0].mapTo(screen, QPoint(0, 0)).y()
        self.assertGreaterEqual(first_row, corner.mapTo(screen, QPoint(0, 0)).y() + corner.height(), "the list below both")
        self.assertGreaterEqual(first_row, screen.subtitle.mapTo(screen, QPoint(0, 0)).y() + screen.subtitle.height())
        self.assertEqual(screen.note.palette().color(QPalette.ColorRole.WindowText).name(), theme.KEY_HINT,
                         "the Enter note in the hints' magenta")
        self.assertGreaterEqual(screen.note.x(), screen.subtitle.x() + screen.subtitle.width() * 2,
                                "the note at the top right, clear of the title")
        window_country, country_screen = self.canonical(lambda w: self.make(w, country=20, back="team info"))
        self.assertIn("Holland", country_screen.subtitle.text(), "a country's fixtures name it under the title")

    def test_the_scroll_hint_shares_the_band_with_enter_feedback(self):
        window, screen = self.fitting(self.make)
        hint = getattr(screen, "scroll_hint", None)
        self.assertIsNotNone(hint)
        self.assertTrue(hint.isVisibleTo(screen))
        self.assertEqual(hint.text(), "Use ↑↓ to scroll")
        self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
        self.assertEqual(hint.x(), screen.note.x())
        self.assertLess(hint.geometry().bottom(), screen.note.y())

        screen.enter()
        self.assertTrue(screen.note.text())
        self.assertTrue(hint.isVisibleTo(screen))
        self.assertEqual(len(screen.shown_rows()), VISIBLE)
        for count in (1, 0):
            screen.items = screen.items[:count]
            screen._show()
            self.assertFalse(hint.isVisibleTo(screen))
            self.assertEqual(len(screen.shown_rows()), count)

    def test_the_enter_cue_matches_the_selected_fixture_until_feedback(self):
        from PySide6.QtTest import QTest

        window, screen = self.fitting(self.make)
        row = screen.items[0]
        screen.items = [dict(row, own=True, kind=2), dict(row, own=False), dict(row, own=True, kind=1)]
        screen._show()
        for index, (caption, explanation) in enumerate((
                ("Play next game on the desk", OWN_WATCHED),
                ("Watch match: later", LATER_WATCH),
                ("Cancel or rearrange: later", LATER_FRIENDLY))):
            self.assertEqual(screen.index, index)
            self.assertEqual(screen.note.lines(), ["Enter for details", caption])
            self.assertEqual(screen.enter_hint_text(), caption)
            QTest.keyClick(window, Qt.Key.Key_Return)
            self.assertEqual(screen.note.text(), explanation)
            self.assertLessEqual(len(screen.note.lines()), self.rows_of(screen.note))
            if index < len(screen.items) - 1:
                screen.click_row(index + 1)
        screen.items = []
        screen._show()
        self.assertEqual(screen.note.text(), "")

    def test_the_bar_keeps_its_two_rows_for_each_enter_hint(self):
        window, screen = self.canonical(self.make)
        self.key_bar_is_two_rows(window, screen)
        for step in range(3):
            screen.move(1)
            self.relayout(window)
            self.key_bar_is_two_rows(window, screen)


@CAREER
class TournamentOnTheGrid(Base):
    """S12: the groups and their matches, on the continents and the displays, and the top band the original has."""

    EMPTY = ("finals", "championship")

    def make(self, window):
        model = played_round(career())
        window.open_career(model)
        return window.push(TournamentScreen(window, model))

    def states(self):
        def display(index):
            return lambda screen: (screen.choose_display(index), screen.championship_results())

        def continent(tab):
            return lambda screen: screen.choose_continent(tab)

        def group(index):
            def put(screen):
                screen.group = index
                screen._show()
            return put
        return (("qualifying", lambda screen: None), ("finals", display(1)), ("championship", display(2)),
                ("africa", continent(1)), ("americas", continent(2)), ("asia", continent(3)),
                ("last group", group(7)))

    def test_the_tournament_fits_in_every_state_at_every_size_and_is_on_the_grid(self):
        self.every_state_fits()

    def test_the_originals_corner_banner_and_results_carry_the_top(self):
        """[designed: owner, 2026-11-28, #673/#674; T248; confirmed: m244-tournament-group-f.png] the corner block at
        the top left, the competition's banner beside it and `RESULTS` in outline at the top right, with the tabs under
        them and the two frames below the tabs."""
        window, screen = self.canonical(self.make)
        corner = screen.findChild(CornerBlock)
        self.assertIs(screen.corner, corner)
        self.assertEqual((corner.x(), corner.y()), (0, 0), "the corner block at the page's top left")
        self.assertFalse(screen.name_label.isVisibleTo(screen), "no title bar")
        self.assertIsInstance(screen.stencil, StencilTitle)
        self.assertEqual(screen.stencil.text, "RESULTS")
        self.assertIn("European Championship", screen.banner.text())
        self.assertGreaterEqual(screen.banner.x(), corner.x() + corner.width(), "the banner beside the corner")
        self.assertGreater(screen.stencil.x(), screen.banner.x() + screen.banner.width() - 1, "RESULTS to the right")
        self.assertLessEqual(screen.stencil.x() + screen.stencil.width(), window.page.width(), "inside the page")
        tab_y = screen.display_tabs[0].mapTo(screen, QPoint(0, 0)).y()
        self.assertGreaterEqual(tab_y, corner.mapTo(screen, QPoint(0, 0)).y() + corner.height(), "the tabs under the corner")
        # [designed: owner, 2026-12-05, #1077; T321] the tabs at the foot, as the original's buttons: the frames above them
        self.assertLess(screen.table_rows[0].mapTo(screen, QPoint(0, 0)).y(), tab_y, "the frames above the tabs")

    def test_the_tournament_hints_follow_the_group_and_tabs(self):
        from PySide6.QtTest import QTest

        window, screen = self.fitting(self.make)
        group_hint = getattr(screen, "group_hint", None)
        self.assertIsNotNone(group_hint)
        self.assertEqual(group_hint.text(), "Use ↑↓ to select group")
        self.assertEqual(screen.display_hint.text(), "Use ←→ to select display")
        self.assertEqual(screen.continent_hint.text(), "Space selects continent")
        for hint in (group_hint, screen.display_hint, screen.continent_hint):
            self.assertTrue(hint.isVisibleTo(screen))
            self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
        table_bottom = screen.table_rows[-1].geometry().bottom()
        self.assertGreater(group_hint.y(), table_bottom)
        self.assertLess(screen.display_hint.geometry().bottom(), screen.display_tabs[0].y())
        self.assertLess(screen.continent_hint.geometry().bottom(), screen.continent_tabs[0].y())

        group = screen.group
        QTest.keyClick(window, Qt.Key.Key_Up if group else Qt.Key.Key_Down)
        self.assertNotEqual(screen.group, group)
        region = screen.continent()
        QTest.keyClick(window, Qt.Key.Key_Space)
        self.assertNotEqual(screen.continent(), region)
        QTest.keyClick(window, Qt.Key.Key_Right)
        self.assertEqual(screen.display, 1)
        self.assertFalse(group_hint.isVisibleTo(screen))
        self.assertTrue(screen.display_hint.isVisibleTo(screen))
        QTest.keyClick(window, Qt.Key.Key_Left)
        self.assertTrue(group_hint.isVisibleTo(screen))

    def test_the_table_and_the_matches_are_consecutive_rows(self):
        """[confirmed: m244-tournament-group-f.png] the original's four teams and its twelve matches are one row each,
        under their headings, not spread across the frame."""
        window, screen = self.canonical(self.make)
        row = cells.row_px(screen)
        for name, rows in (("table", screen.table_rows), ("matches", screen.match_rows)):
            ys = [w.mapTo(screen, QPoint(0, 0)).y() for w in rows if not w.isHidden()]
            self.assertEqual(len(ys), len(rows), f"{name}: {len(rows)} rows")
            self.assertEqual([round(y / row) for y in ys],
                             list(range(round(ys[0] / row), round(ys[0] / row) + len(ys))), f"{name} in consecutive rows")


@CAREER
class HistoryOnTheGrid(Base):
    """S13: the country's results by season, the panels the route cannot fill, and the original's bottom-right title."""

    EMPTY = ("a fresh career",)

    def make(self, window):
        model = played_round(career())
        window.open_career(model)
        return window.push(HistoryScreen(window, model))

    def states(self):
        def fresh(screen):
            screen.seasons = []
            screen._show()
        return (("default", lambda screen: None), ("a fresh career", fresh))

    def on_the_grid(self, window, at_least=60):
        """The history page is mostly paragraphs: fewer widgets than the lists' pages have."""
        super().on_the_grid(window, min(at_least, 60))

    def test_the_history_fits_in_every_state_at_every_size_and_is_on_the_grid(self):
        self.every_state_fits()

    def test_the_originals_corner_and_bottom_right_history_carry_the_page(self):
        """[designed: owner, 2026-11-28, #673/#674; T249; confirmed: m244-history.png] the corner block at the top left,
        the stat panels beside it, the results across the page, and `History` in outline at the bottom right above the
        Esc line, with the records box narrowed to make room for it."""
        window, screen = self.canonical(self.make)
        corner = screen.findChild(CornerBlock)
        self.assertIs(screen.corner, corner)
        self.assertEqual((corner.x(), corner.y()), (0, 0), "the corner block at the page's top left")
        self.assertFalse(screen.name_label.isVisibleTo(screen), "no title bar")
        self.assertIsInstance(screen.stencil, StencilTitle)
        self.assertEqual(screen.stencil.text, "History")
        statistics = screen.later_frames["statistics"][0]
        self.assertGreaterEqual(statistics.x(), corner.x() + corner.width(), "the panels beside the corner")
        self.assertGreaterEqual(screen.result_frame.y(),
                                statistics.mapTo(screen, QPoint(0, 0)).y() + statistics.height(), "the results under them")
        records = screen.later_frames["records"][0]
        records_right = records.mapTo(screen, QPoint(0, 0)).x() + records.width()
        self.assertLessEqual(records_right, screen.stencil.mapTo(screen, QPoint(0, 0)).x(),
                             "the records box ends left of the title")
        self.assertGreaterEqual(screen.stencil.mapTo(screen, QPoint(0, 0)).y(), screen.result_frame.y() + screen.result_frame.height(),
                                "the title below the results")
        self.assertLessEqual(screen.stencil.x() + screen.stencil.width(), window.page.width(), "inside the page")
        self.assertIn("holland", screen.result_frame.rule.text().lower(), "the results' rule names the country")


def holland_countries():
    return holland().countries()


if __name__ == "__main__":
    unittest.main()
