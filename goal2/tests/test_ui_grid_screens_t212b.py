"""[designed: owner, #667; T212b] Tactics and team players fit the cell grid without losing their controls or values."""
import unittest
from goal2.tests import requires, ui_assertions
from goal2.tests.test_ui_desk_t164 import CAREER, holland, tearDownModule
from goal2.tests.test_ui_grid_screens_t211b import Base
requires.require(modules=("PySide6",))
from goal2.ui.s07_team_info import CountryTacticsScreen, TeamPlayersScreen
from goal2.ui.s09_player_tactics import PlayerTacticsScreen
from goal2.ui.s10_team_tactics import TeamTacticsScreen
from goal2.ui import cells, panels
from goal2.ui.cells import CellPara

@CAREER
class TacticsOnTheGrid(Base):
    kind = TeamTacticsScreen
    live = False
    complete = False
    SEEN = 60      # [T414] the frames are painted by the page, no widgets of their own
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

    def test_the_tactics_screens_light_whole_blocks_and_have_a_right_hand_role_column(self):
        for kind in (PlayerTacticsScreen, TeamTacticsScreen):
            self.kind = kind
            _, screen = self.canonical(self.make)
            if kind is TeamTacticsScreen:
                cells = screen.card_view.picture_cells()
                for name, (bar, _) in screen.skills.rows.items():
                    inks = [ink for _, ink in cells[bar.written.row][panels.TEAM_BAR_AT:panels.TEAM_BAR_AT + panels.TEAM_BAR_COLS]]
                    self.assertEqual(inks, [0x70] * bar.value[0] + [5] * (25 - bar.value[0]), name)
            code, name = screen.strip.rows[0].cells
            self.assertLess(name.geometry().left(), code.x())

    def test_all_tactic_choices_and_player_cards_keep_their_text(self):
        for kind in (TeamTacticsScreen, CountryTacticsScreen, PlayerTacticsScreen, TeamPlayersScreen):
            self.kind = kind
            window, screen = self.canonical(self.make)
            count = len(screen.cards) if kind is TeamPlayersScreen else 1 if kind is CountryTacticsScreen else len(screen.rows)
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
        self.assertEqual(screen.mark_role.row, screen.rows[4].lit.row + 1, "the role sits on the line below")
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

    def test_country_tactics_is_the_same_page_without_a_cursor(self):
        """[T414; confirmed: m244-team-tactics.png] Another country's eight lines on its card, *Tactics* over it and its twenty beside it."""
        self.kind = CountryTacticsScreen
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        page = screen.area.shown_text()
        self.assertIn("(c) NE'93", page)
        self.assertNotIn("to move", page)
        self.assertEqual(screen.area.sheet.runs(), panels.tactics_to_look_at(20).runs())
        self.assertEqual(screen.card_view.y(), panels.CARD_ROW * cells.row_px(screen))
        self.assertEqual(len(screen.lines()), 8)
        self.assertTrue(all(word for _, word in screen.lines()))
        self.assertEqual({line.attribute for line in screen.card_view.lines.values()}, {screen.card_view.continent.attribute}, "in its continent's colour")
        self.assertEqual(len(screen.strip.shown_texts()), 20)
        self.key_bar_is_two_rows(window, screen)
        self.on_the_grid(window, 20)

    def test_player_tactics_lights_the_lines_of_the_originals_card(self):
        """[designed: owner, 2026-12-26, #1241; T412; confirmed: t156-030-player-tactics.png, squad-substitution-tactic.png]"""
        self.kind = PlayerTacticsScreen
        for live in (False, True):
            self.live = self.complete = live
            with self.subTest(live=live):
                window, screen = self.fitting(self.make)
                page = screen.area.shown_text()
                self.assertIn("tactics and" if live else "SELECT YOUR TEAM", page)
                self.assertEqual(len(screen.lines()), 5 if live else 4)
                for index in range(len(screen.rows)):
                    screen.choose(index)
                    lit = [line.lit.lit for line in screen.rows]
                    self.assertEqual(lit, [24 * (i == index) for i in range(len(screen.rows))])
                self.key_bar_is_two_rows(window, screen)

    def test_the_original_page_names_the_tactics_and_lights_the_line(self):
        """[designed: owner, 2026-12-26, #1241; T414; confirmed: 1771:1981, team-tactics.png] *Tactics* and *use ↑↓ to move* on the sheet; the line is lit on the card."""
        self.kind = TeamTacticsScreen
        window, screen = self.canonical(self.make)
        self.assertEqual(screen.area.sheet.runs(), panels.tactics(20).runs())
        self.assertIn("Use ↑↓ to move", screen.area.shown_text())
        self.assertFalse(screen.name_label.isVisibleTo(screen), "no title bar")
        self.assertEqual(screen.card_view.y(), panels.CARD_ROW * cells.row_px(screen))
        for index in range(8):
            screen.choose(index)
            self.assertEqual([line.lit.lit for line in screen.rows], [26 * (i == index) for i in range(8)])
        self.assertEqual(len(screen.strip.rows), 20, "the twenty, as the strip shows them")

    def test_a_live_edit_says_that_it_waits_under_the_card(self):
        self.live = self.complete = True
        window, screen = self.fitting(self.make)
        self.assertGreater(screen.note.y(), screen.card_view.geometry().bottom())
        self.assertLess(screen.note.geometry().right(), panels.STRIP_AT * cells.cell_w(screen))
        screen.choose(1)
        self.assertEqual(screen.line, 1)
        screen.change()
        self.assertEqual(screen.note.text(), screen.waiting_message)
        screen.applied(screen.answer, None)
        self.assertNotEqual(screen.note.text(), screen.waiting_message)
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
        self.assertEqual(len(screen.strip.rows), 22)
        self.assertEqual(len(screen.strip.shown_texts()), 22)
        self.assertEqual(screen.area.sheet.runs(), panels.tactics(22).runs(), "the frame goes on for the two")
        self.assertLess(screen.strip.rows[-1].geometry().bottom(), screen.area.height())

    def test_the_match_facts_stand_under_the_card_and_its_performance_is_lit(self):
        self.live = self.complete = True
        window, screen = self.canonical(self.make)
        self.assertGreater(screen.facts.y(), screen.card_view.geometry().bottom())
        self.assertTrue(screen.performance.isHidden())
        fixture = screen.model.state.campaign.next_fixture
        screen.answer.team_context = {"match_set_up": 1, "in_match_menu_used": 1,
                                      "sides": (fixture.side_a, fixture.side_b)}
        screen.answer.substitution_requested = True
        screen.refresh()
        self.relayout(window)
        self.assertFalse(screen.performance.isHidden())
        lit = [bar.written.lit for bar, _ in screen.performance.rows.values()]
        self.assertEqual(lit, [bar.value[0] for bar, _ in screen.performance.rows.values()])
        self.assertTrue(any(lit))
        self.assertIn("SUBSTITUTION REQUESTED", screen.facts.text())
        screen.facts.setText("next Trinidad/Tobago · SUBSTITUTION OPPORTUNITY")
        self.text_fits_its_cells(screen)

    def test_other_countries_values_are_read_only_and_the_longest_heading_fits(self):
        import copy
        from goal2.desktop import fixed_page
        self.kind = TeamPlayersScreen
        window, screen = self.canonical(self.make)
        self.assertEqual(screen.strip.label, "Trinidad/Tobago")
        self.assertEqual(fixed_page.problems(window), [])
        self.kind = CountryTacticsScreen
        window, screen = self.canonical(self.make)
        before = copy.deepcopy(window.career.state)
        for row in screen.strip.rows:
            row.chosen.emit(0)
        self.assertFalse(hasattr(screen, "change"))
        self.assertEqual(window.career.state, before)

    def test_read_only_players_are_the_originals_page(self):
        """[T414; confirmed: 1771:50F1, m244-team-info-players-2030.png]"""
        self.kind = TeamPlayersScreen
        _, screen = self.canonical(self.make)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        self.assertEqual(screen.area.sheet.runs(), panels.players(20).runs())
        for words in ("(c) NE'93", "use ↓↑ to find"):
            self.assertIn(words, screen.area.shown_text())
        self.assertEqual(screen.card.y(), panels.CARD_ROW * cells.row_px(screen))
        self.assertEqual(len(screen.strip.shown_texts()), 20)
        for index in (0, 11, 19):
            screen.pick(index)
            self.assertEqual([row.index for row in screen.strip.rows if row.on], [index])


if __name__ == "__main__":
    unittest.main()
