"""[designed: owner, #667; T212b] Tactics and team players fit the cell grid without losing their controls or values."""
import unittest
from goal2.tests import requires, ui_assertions
from goal2.tests.test_ui_desk_t164 import CAREER, holland, tearDownModule
from goal2.tests.test_ui_grid_screens_t211b import Base
requires.require(modules=("PySide6",))
from goal2.ui.s07_team_info import CountryTacticsScreen, TeamPlayersScreen
from goal2.ui.s09_player_tactics import PlayerTacticsScreen
from goal2.ui.s10_team_tactics import TeamTacticsScreen
from goal2.ui import theme
from goal2.ui.cells import CellPara
from goal2.ui.corner_block import CornerBlock
from goal2.ui.frame import Frame
from goal2.ui.stencil import StencilTitle
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QLabel

@CAREER
class TacticsOnTheGrid(Base):
    kind = TeamTacticsScreen
    live = False
    complete = False
    marks = None   # [T309] a decision's `marks` rows, as watched_match.decision_marks attaches them

    def make(self, window):
        model = holland()
        window.open_career(model)
        answer = None
        if self.live:
            from types import SimpleNamespace
            from goal2.ui.s19_bench import BenchAnswer
            words = model.state.managed_squad
            data = dict(context="half_time", eleven=list(words[:11]), bench=list(words[11:]),
                        injured=[words[1]], tactics=model.state.country_tactics, substitutions_left=5)
            if self.complete:
                data["player_records"] = [[word, model.state.players[word].hex()] for word in words]
                data["positions"] = [[word, model.state.players[word][6]] for word in words]
            if self.marks is not None:
                data["marks"] = self.marks(model, words)
            answer = BenchAnswer(model, SimpleNamespace(data=data, minute=45, score=[0, 0]))
        if self.kind is CountryTacticsScreen:
            screen = self.kind(window, model, 21)
        elif self.kind is TeamPlayersScreen:
            screen = self.kind(window, model, "Trinidad/Tobago", country=21)
        elif self.kind is PlayerTacticsScreen:
            word = next(w for w in model.state.managed_squad[:11] if model.state.players[w][6] >= 2)
            screen = self.kind(window, model, word, bench=answer)
        else:
            screen = self.kind(window, model, answer=answer, apply=lambda *args: None)
        return window.push(screen)

    def test_every_tactics_screen_fits_at_every_size_and_sits_on_the_grid(self):
        for kind in (TeamTacticsScreen, CountryTacticsScreen, PlayerTacticsScreen, TeamPlayersScreen):
            with self.subTest(screen=kind.__name__):
                self.kind = kind
                self.every_state_fits()

    def test_these_screens_are_no_longer_pending(self):
        for kind in (TeamTacticsScreen, CountryTacticsScreen, PlayerTacticsScreen, TeamPlayersScreen):
            self.not_pending(kind.__name__, kind)

    def test_the_tactics_screens_use_segmented_skills_and_a_right_hand_role_column(self):
        for kind in (PlayerTacticsScreen, TeamTacticsScreen):
            self.kind = kind
            _, screen = self.canonical(self.make)
            self.assertTrue(all(bar.segmented for bar, _ in screen.skills.rows.values()))
            code, name = screen.strip.rows[0].cells
            self.assertLess(name.geometry().right(), code.x())
            if kind is PlayerTacticsScreen:
                self.assertLess(screen.skills.mapTo(screen, screen.skills.rect().topLeft()).x(),
                                screen.rows[0].mapTo(screen, screen.rows[0].rect().topLeft()).x())

    def test_all_tactic_choices_and_player_cards_keep_their_text(self):
        for kind in (TeamTacticsScreen, CountryTacticsScreen, PlayerTacticsScreen, TeamPlayersScreen):
            self.kind = kind
            window, screen = self.canonical(self.make)
            count = len(screen.cards) if kind is TeamPlayersScreen else len(screen.rows)
            for index in range(count):
                if kind is TeamPlayersScreen:
                    screen.pick(index)
                elif kind is not CountryTacticsScreen:
                    screen.choose(index)
                    if kind is PlayerTacticsScreen:
                        screen.alter()
                    else:
                        screen.change()
                self.relayout(window)
                self.text_fits_its_cells(screen, kind.__name__)
                for text in screen.findChildren(CellPara):
                    if text.isVisibleTo(screen):
                        self.assertLessEqual(len(text.lines()), self.rows_of(text), text.text())
                self.key_bar_is_two_rows(window, screen)
                self.on_the_grid(window, 20)

    def test_live_tactics_pending_and_acknowledged_and_unavailable_traits_fit(self):
        self.live = True
        for complete in (False, True):
            self.complete = complete
            for kind in (TeamTacticsScreen, PlayerTacticsScreen):
                self.kind = kind
                with self.subTest(complete=complete, kind=kind.__name__):
                    self.every_state_fits()
                    window, screen = self.canonical(self.make)
                    if kind is TeamTacticsScreen:
                        screen.change()
                        self.assertTrue(screen.pending)
                        self.relayout(window)
                        self.assertLessEqual(len(screen.note.lines()), self.rows_of(screen.note))
                        screen.applied(screen.answer, None)
                    else:
                        self.assertEqual(len(screen.rows), 5)
                        screen.choose(4)
                        screen.alter()
                        self.assertEqual(screen.rows[4].texts()[1], "Protect zone P")
                    self.relayout(window)
                    self.text_fits_its_cells(screen)
                    self.on_the_grid(window, 20)
                    for text in screen.findChildren(CellPara):
                        if text.isVisibleTo(screen):
                            self.assertLessEqual(len(text.lines()), self.rows_of(text), text.text())

    def test_the_matchs_own_man_to_man_mark_shows_its_name_and_role_and_fits(self):
        """[confirmed: 1771:3EF8, 49B8; owner playtest, 2026-12-03; T309] The first state of the mark line is the
        opponent the match marks with, by name and role, at every size; the cycle then goes to Protect zone P."""
        from goal2.game import roles
        from goal2.ui.squad_card import full_name
        model = holland()
        own = set(model.state.managed_squad)
        others = [w for w in range(1, len(model.goaldat.player_names)) if w not in own and model.goaldat.player_names[w]]
        target = max(others, key=lambda w: len(full_name(model, w)))
        names = roles.names(model.state)
        role = max(range(14), key=lambda r: len(names[r]))
        self.marks = lambda model, words: [[w, target, role] for w in words if w]
        self.live, self.complete, self.kind = True, True, PlayerTacticsScreen
        self.every_state_fits()
        window, screen = self.canonical(self.make)
        self.assertEqual(len(screen.rows), 5)
        self.assertEqual(screen.rows[4].texts()[1], full_name(model, target))
        self.assertEqual(screen.mark_role.text(), names[role])
        mark_row, role_line = (w.mapTo(screen, w.rect().topLeft()) for w in (screen.rows[4], screen.mark_role))
        self.assertEqual(role_line.y() - mark_row.y(), screen.rows[4].height(), "the role sits on the line below")
        self.text_fits_its_cells(screen)
        screen.choose(4)
        screen.alter()
        self.assertEqual(screen.rows[4].texts()[1], "Protect zone P")
        self.assertEqual(screen.mark_role.text(), "")

    def test_a_zero_own_mark_shows_the_cards_team_word_not_a_name(self):
        """[confirmed: F008 tactics panel, player_card; T309] With no automatic pick the line keeps the card's word."""
        from goal2.game.player_card import card
        self.marks = lambda model, words: [[w, 0, None] for w in words if w]
        self.live, self.complete, self.kind = True, True, PlayerTacticsScreen
        window, screen = self.canonical(self.make)
        bench = screen.bench
        expected = card(bench.state(screen.word), screen.word, screen.model.goaldat,
                        team_tactics=bench.team_tactics)["mark"] or "—"
        self.assertEqual(screen.rows[4].texts()[1], expected)
        self.assertEqual(screen.mark_role.text(), "")

    def test_country_tactics_has_the_corner_and_tactics_over_the_roster(self):
        """[derived: team-tactics.png, m244-team-tactics.png; S10] The read-only tactics page carries the corner at the
        top left and `Tactics` line art over the roster column, as the team's own tactics page does. [designed: #673,
        #674, T289] The country, its formation and `read only` sit beside the corner; all eight lines and twenty
        players keep their rows."""
        self.kind = CountryTacticsScreen
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.shows_title_bar)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        corner = screen.findChild(CornerBlock)
        self.assertEqual(corner.pos(), QPoint(0, 0))
        team = next(frame for frame in screen.findChildren(Frame) if frame.label == "team")
        self.assertGreaterEqual(team.x(), corner.geometry().right())
        self.assertLessEqual(team.geometry().bottom(), corner.geometry().bottom())
        [title] = screen.findChildren(StencilTitle)
        self.assertEqual(title.text, "Tactics")
        self.assertEqual(title.colour, theme.TEXT_BRIGHT)
        self.assertGreaterEqual(title.height(), title.ink_box().height())
        self.assertGreater(title.x(), team.geometry().right())
        self.assertLess(title.geometry().bottom(), screen.strip.y())
        self.assertGreaterEqual(title.x(), screen.strip.x())
        self.assertLessEqual(title.geometry().right(), screen.strip.geometry().right())
        self.assertEqual(len(screen.lines()), 8)
        self.assertEqual(len(screen.strip.shown_texts()), 20)
        for frame in screen.findChildren(Frame):
            if frame.label in ("team tactics", "player defaults"):
                self.assertGreaterEqual(frame.y(), corner.geometry().bottom())
        self.key_bar_is_two_rows(window, screen)
        self.on_the_grid(window, 20)

    def test_player_tactics_places_identity_and_facts_beside_the_corner(self):
        self.kind = PlayerTacticsScreen
        for live in (False, True):
            self.live = self.complete = live
            with self.subTest(live=live):
                window, screen = self.canonical(self.make)
                self.assertFalse(screen.name_label.isVisibleTo(screen))
                corner = screen.findChild(CornerBlock)
                self.assertEqual(corner.pos(), QPoint(0, 0))
                header = next(frame for frame in screen.findChildren(Frame) if frame.label == "player tactics")
                self.assertGreaterEqual(header.x(), corner.width())
                self.assertTrue(header.isAncestorOf(screen.name))
                self.assertTrue(header.isAncestorOf(screen.facts))
                self.assertGreater(screen.facts.y(), screen.name.y())
                self.assertLessEqual(len(screen.facts.lines()), self.rows_of(screen.facts))
                self.assertGreaterEqual(screen.skills.mapTo(header.parentWidget(), QPoint(0, 0)).y(), corner.height())
                self.assertEqual(len(screen.lines()), 5 if live else 4)
                self.key_bar_is_two_rows(window, screen)

    def test_player_tactics_hint_fits_between_editor_and_traits(self):
        self.kind = PlayerTacticsScreen
        for live in (False, True):
            with self.subTest(live=live):
                self.live = self.complete = live
                _, screen = self.fitting(self.make)
                hint = getattr(screen, "navigation_hint", None)
                self.assertIsNotNone(hint)
                self.assertTrue(hint.isVisibleTo(screen))
                self.assertEqual(hint.text(), "↑↓←→ select · Enter to alter")
                self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
                area = hint.parentWidget()
                last = screen.rows[-1].mapTo(area, QPoint(0, screen.rows[-1].height())).y()
                traits = next(frame for frame in screen.findChildren(Frame) if frame.label == "characteristics")
                self.assertGreaterEqual(hint.y(), last)
                self.assertLess(hint.geometry().bottom(), traits.y())
                self.assertLess(hint.geometry().right(), screen.strip.x())

    def test_players_stencil_names_the_bench_editor(self):
        self.kind = PlayerTacticsScreen
        _, editor = self.canonical(self.make)
        self.assertIsNone(editor.findChild(StencilTitle))
        self.live = self.complete = True
        window, editor = self.canonical(self.make)
        title = editor.findChild(StencilTitle)
        self.assertIsNotNone(title)
        self.assertEqual(title.text, "Players")
        self.assertGreaterEqual(title.height(), 1.3 * title.ink_box().height())
        name_at = editor.name.mapTo(title.parentWidget(), QPoint(0, 0)).x()
        self.assertLess(title.geometry().right(), name_at)
        self.assertEqual(len(editor.lines()), 5)
        self.assertEqual(len(editor.strip.shown_texts()), 20)
        editor.facts.setText("defensive midfield · club position defensive midfield · not quite fit")
        self.relayout(window)
        self.assertLessEqual(len(editor.facts.lines()), self.rows_of(editor.facts))

    def test_the_originals_tactics_title_names_the_right_column(self):
        """[designed: owner, 2026-11-28, #674; T250; confirmed: team-tactics.png] `Tactics` in outline over the column
        the original titles, with the squad under it and the country on the strip's own rule."""
        self.kind = TeamTacticsScreen
        window, screen = self.canonical(self.make)
        self.assertIsInstance(screen.stencil, StencilTitle)
        self.assertEqual(screen.stencil.text, "Tactics")
        self.assertFalse(screen.name_label.isVisibleTo(screen), "no title bar")
        strip_top = screen.strip.mapTo(screen, QPoint(0, 0)).y()
        self.assertGreaterEqual(strip_top, screen.stencil.mapTo(screen, QPoint(0, 0)).y() + screen.stencil.height(),
                                "the strip under the title")
        self.assertGreaterEqual(screen.stencil.x(), screen.strip.x(), "the title over the strip's column")
        self.assertLessEqual(screen.stencil.x() + screen.stencil.width(), window.page.width(), "inside the page")
        self.assertEqual(len(screen.strip.rows), 20, "the twenty, as the strip shows them")

    def test_the_tactics_movement_hint_follows_the_live_edit_state(self):
        self.live = self.complete = True
        window, screen = self.fitting(self.make)
        hint = getattr(screen, "move_hint", None)
        self.assertIsNotNone(hint)
        self.assertEqual(hint.text(), "Use ↑↓ to move")
        self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
        self.assertTrue(hint.isVisibleTo(screen))
        area = hint.parentWidget()
        last_tactic = screen.rows[-1].mapTo(area, QPoint(0, screen.rows[-1].height())).y()
        traits = next(frame for frame in screen.findChildren(Frame) if frame.label == "characteristics")
        self.assertGreaterEqual(hint.y(), last_tactic)
        self.assertLess(hint.geometry().bottom(), traits.y())
        self.assertLess(hint.geometry().right(), screen.strip.x())
        screen.choose(1)
        self.assertEqual(screen.line, 1)
        screen.change()
        self.assertFalse(hint.isVisibleTo(screen))
        screen.applied(screen.answer, None)
        self.assertTrue(hint.isVisibleTo(screen))
        self.key_bar_is_two_rows(window, screen)

    def test_an_expanded_squad_still_leaves_the_title_its_rows(self):
        """[T240] A career holds twenty-two at most: the compact strip is 23 rows, so the title keeps its three."""
        self.kind = TeamTacticsScreen

        def expanded(window):
            from goal2.game.campaign_pool import validate as pool_words
            model = holland()
            state = model.state
            spare = [word for word in pool_words(state) if word not in state.managed_squad][:2]
            state.squad_capacity = 22
            state.extra_squad = spare   # two of the made pool, in the bench's last places (T240's cap is twenty-two)
            window.open_career(model)
            return window.push(TeamTacticsScreen(window, model))

        window, screen = self.canonical(expanded)
        self.assertTrue(screen.strip.compact, "the expanded strip")
        self.assertEqual(len(screen.strip.rows), 22)
        self.assertLess(screen.move_hint.geometry().right(), screen.strip.x())
        self.assertGreaterEqual(screen.strip.mapTo(screen, QPoint(0, 0)).y(),
                                screen.stencil.mapTo(screen, QPoint(0, 0)).y() + screen.stencil.height())
        self.assertLessEqual(screen.strip.mapTo(screen, QPoint(0, 0)).y() + screen.strip.height(),
                             window.page.height() - screen.key_bar.height())

    def test_the_corner_and_match_facts_fit_above_the_team_and_performance(self):
        self.live = self.complete = True
        window, screen = self.canonical(self.make)
        corner = screen.findChild(CornerBlock)
        self.assertIsNotNone(corner)
        self.assertEqual(corner.pos(), QPoint(0, 0))
        self.assertGreaterEqual(screen.facts.x(), corner.width())
        self.assertEqual(screen.facts.y(), corner.y())
        self.assertEqual(screen.team_header.y(), corner.height())
        fixture = screen.model.state.campaign.next_fixture
        screen.answer.team_context = {"match_set_up": 1, "in_match_menu_used": 1,
                                      "sides": (fixture.side_a, fixture.side_b)}
        screen.refresh()
        self.relayout(window)
        self.assertFalse(screen.performance_heading.isHidden())
        self.assertLessEqual(screen.performance_heading.mapTo(screen, QPoint(0, 0)).y() + screen.performance_heading.height(),
                             screen.key_bar.mapTo(screen, QPoint(0, 0)).y())
        screen.facts.setText("formation 4-4-2 · next Trinidad/Tobago · SUBSTITUTION OPPORTUNITY · * injured")
        self.assertLessEqual(len(screen.facts.lines()), self.rows_of(screen.facts))

    def test_other_countries_values_are_read_only_and_the_longest_heading_fits(self):
        import copy
        from goal2.desktop import fixed_page
        self.kind = TeamPlayersScreen
        window, screen = self.canonical(self.make)
        self.assertEqual(screen.strip.label, "trinidad/tobago")
        self.assertEqual(fixed_page.problems(window), [])
        self.kind = CountryTacticsScreen
        window, screen = self.canonical(self.make)
        before = copy.deepcopy(window.career.state)
        for row in screen.rows:
            row.chosen.emit(0)
        self.assertEqual(window.career.state, before)

    def test_read_only_players_identity_fits_above_the_card_beside_the_roster(self):
        self.kind = TeamPlayersScreen
        _, screen = self.canonical(self.make)
        corner = screen.findChild(CornerBlock)
        title = screen.findChild(StencilTitle)
        hint = screen.findChild(QLabel, "hint")
        self.assertIsNotNone(corner)
        self.assertIsNotNone(title)
        self.assertIsNotNone(hint)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        self.assertEqual((corner.x(), corner.y()), (0, 0))
        self.assertEqual(title.text, "Players")
        self.assertGreaterEqual(title.height(), 1.3 * title.ink_box().height())
        self.assertIn("↑↓", hint.text())
        self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
        self.assertLess(hint.geometry().bottom(), title.y())
        self.assertLess(title.geometry().bottom(), screen.card.y())
        self.assertLess(screen.card.geometry().right(), screen.strip.x())
        self.assertEqual(len(screen.strip.shown_texts()), 20)


if __name__ == "__main__":
    unittest.main()
