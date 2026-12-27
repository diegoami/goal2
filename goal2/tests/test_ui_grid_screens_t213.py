"""[designed: owner, #667; T213] Match-day screens fit their cells at each supported size; existing game-flow tests guard behavior."""
import unittest
from types import SimpleNamespace
from goal2.tests import requires
from goal2.tests.test_ui_grid_screens_t211b import Base
from goal2.tests.test_ui_grid_screens_t211 import SIZES
from goal2.tests.test_ui_match_day_t167 import CAREER, career, key, tearDownModule
requires.require(modules=("PySide6",))
from PySide6.QtCore import Qt
from goal2.ui.s12_tournament import TournamentScreen
from goal2.ui.s13_history import HistoryScreen
from goal2.ui.s14_round import RoundScreen
from goal2.ui.s15_match_menu import MenuScreen, SavedGoalMenu
from goal2.ui.s20_board import BoardScreen, COUNTERS
from goal2.ui.kits import for_fixture
from goal2.ui.cells import CellLabel, CellPara, Cells
from goal2.ui.corner_block import CornerBlock
from goal2.ui import cells, panels, theme
from goal2.ui.frame import FrameRule
from goal2.ui.pitch import HOME
from goal2.ui.stencil import StencilTitle

@CAREER
class MatchDayOnTheGrid(Base):
    EMPTY = ("default",)  # These read-only families have fewer widgets than the squad; geometry checks still visit every widget.
    kind = MenuScreen
    phase = "before"
    quick = False
    watch = True
    score = (0, 0)

    def make(self, window):
        model = career()
        window.open_career(model)
        fixture = model.state.campaign.next_fixture
        day = SimpleNamespace(model=model, fixture=fixture, kind_name="friendly", replay_auto=False,
                              watch=self.watch, bench=None, asks_watch=lambda *a: True, exit=lambda: None,
                              set_replay_auto=lambda *a: None, refresh_menu=lambda *a: None)
        if self.kind is MenuScreen:
            screen = self.kind(window, day, self.phase, self.score)
        elif self.kind is RoundScreen:
            row = dict(home_name="Trinidad/Tobago", away_name="Trinidad/Tobago", score=[12, 12], kind_name="continental semi-finals and final")
            screen = self.kind(window, dict(round=2,results=[row]*16,match=dict(row,score=None)),lambda:None)
            screen.timer.stop()
            while screen.arriving: screen.arrive()
        elif self.kind is BoardScreen:
            data = dict(score=[2,1],half_time=[0,0],scorers=[[(model.state.managed_squad[1],12)],[]],
                        counters={key:[2,1] for key,_ in COUNTERS},bars=[[123,456],[123,456]],
                        # [derived: s20_board.board] only the full-time board carries a man of the match
                        man_of_the_match=model.state.managed_squad[1] if self.phase == "full" else None,
                        quick=self.quick)
            screen = self.kind(window,model,["Trinidad/Tobago"]*2,"continental semi-finals and final",self.phase,
                               data,lambda *a:None,for_fixture(model,fixture),save_summary=self.phase=="full")
        elif self.kind is SavedGoalMenu:
            data = dict(countries=["Trinidad/Tobago"]*2,score=[12,12],kind="continental semi-finals and final",
                        scorer="X Abcdefghij",minute=120,kits=dict(shirt=[1,2],keeper=[3,4]),
                        menu={str(i):["4-4-2",[("D","X Abcdefghij")]*11] for i in (0,1)})
            screen = self.kind(window,model,dict(data=data))
        else:
            screen = self.kind(window,model)
        return window.push(screen)

    def test_every_match_day_screen_fits_and_sits_on_the_grid(self):
        for kind in (MenuScreen,RoundScreen,TournamentScreen,HistoryScreen,BoardScreen,SavedGoalMenu):
            self.kind = kind
            self.phase = "full" if kind is BoardScreen else "before"
            with self.subTest(screen=kind.__name__):
                self.every_state_fits()
                self.not_pending(kind.__name__,kind)

    def test_the_board_s_longest_lines_are_whole(self):
        """[designed: T243, T419] The kind of match, the names and the clock end inside the page."""
        self.kind = BoardScreen
        for phase in ("half", "full"):
            self.phase = phase
            window, screen = self.canonical(self.make)
            lines = screen.area.shown_text().splitlines()
            self.assertIn("CONTINENTAL SEMI-FINALS AND FINAL", lines[0])
            self.assertIn("TRINIDAD/TOBAGO", lines[1])
            self.assertIn("│ Trinidad/Tobago │", lines[6])
            self.assertEqual(max(len(line) for line in lines), theme.COLS)

    def test_round_frames_the_results_and_updates_the_controls_as_they_arrive(self):
        completed = dict(home_name="Trinidad/Tobago", away_name="Luxembourg", score=[12, 1],
                         kind_name="semi-final", kind=7)
        pending = dict(completed, score=None)
        before = dict(round=2, results=[completed], match=pending)
        after = dict(round=2, results=[completed], match=completed)
        for publication, destination in ((None, "To your match"), (after, "To the desk")):
            continued = []
            with self.subTest(destination=destination):
                window, screen = self.canonical(lambda w: w.push(
                    RoundScreen(w, before, lambda: continued.append(destination), after=publication)))
                screen.timer.stop()
                self.assertEqual(screen.area.sheet.runs(), panels.results(screen.drawn, True).runs())
                self.assertIn("spacebar", screen.area.shown_text())
                self.assertEqual(screen.speed.text(), "»»»")
                self.assertIn("speed 3/5", screen.state_label.text())
                key(window, Qt.Key.Key_Space)
                initial_rows = screen.visible()
                screen.arrive()
                self.assertEqual(screen.visible(), initial_rows)
                self.assertIn((("Space",), "resume"), screen.key_texts())
                key(window, Qt.Key.Key_Right)
                screen.timer.stop()
                self.assertIn("speed 4/5", screen.state_label.text())
                key(window, Qt.Key.Key_Space)
                screen.arrive()
                self.relayout(window)
                self.assertEqual(screen.state_label.text(), "")
                self.assertFalse(any(label in ("pause", "resume", "speed") for _, label in screen.key_texts()))
                self.assertEqual(screen.enter_hint_text(), destination)
                self.assertEqual(len(screen.visible()), 2 if publication is None else 3)
                self.assertNotIn("spacebar", screen.area.shown_text(), "the keys go when the last result is there")
                lines = screen.area.shown_text().splitlines()
                self.assertIn("Trinidad/Tobago 12v1  Luxembourg-----   semi-final", lines[panels.LIST_FIRST])
                key(window, Qt.Key.Key_Return)
                self.assertEqual(continued, [destination])

    def test_round_identity_keeps_the_complete_results_below_the_top_band(self):
        self.kind = RoundScreen
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        # [designed: owner, 2026-12-26, #1241; T416; confirmed: t156-041-round1-results.png] the competition's banner and *Results* on the original's cells
        self.assertEqual(screen.area.sheet.runs(), panels.results(True, False).runs())
        cell = cells.cell_w(screen)
        self.assertTrue(screen.banner.isVisibleTo(screen))
        self.assertEqual((round(screen.banner.x() / cell), screen.banner.y()), (panels.RESULTS_BANNER, 0))
        self.assertEqual(screen.banner.kind, 1)
        self.assertEqual(screen.round_label.text(), "round 2")
        self.assertGreaterEqual(screen.round_label.x(), screen.banner.geometry().right())
        self.assertLessEqual(screen.round_label.geometry().right(), panels.RESULTS_TITLE_AT * cell)
        # the longest pace line, while results arrive, keeps every letter in its cells
        from goal2.ui.s14_round import PACES
        screen.arriving = [dict(screen.shown_rows[0])]
        screen.pace = len(PACES) - 1
        screen._show_status()
        self.relayout(window)
        self.assertIn("results arriving", screen.state_label.text())
        self.text_fits_its_cells(screen, "the pace line")
        self.assertEqual(len(screen.visible()), 16, "the original's sixteen, your match the last")
        self.assertIn("your match is next", screen.visible()[-1][-1])
        self.key_bar_is_two_rows(window, screen)

    def test_menu_breaks_watch_question_and_board_modes_keep_all_text(self):
        for kind,phases in ((MenuScreen,("before","half","extra","full","pause","stop")),
                            (BoardScreen,("half","extra","full"))):
            self.kind = kind
            for phase in phases:
                self.phase = phase
                self.watch = None if phase=="before" else True
                with self.subTest(screen=kind.__name__,phase=phase):
                    self.every_state_fits()
                    window,screen = self.canonical(self.make)
                    self.text_fits_its_cells(screen)
                    for label in screen.findChildren(CellPara):
                        if label.isVisibleTo(screen):
                            self.assertLessEqual(len(label.lines()),self.rows_of(label),label.text())

    def test_match_menu_and_saved_goal_keep_the_corner_and_bench_title(self):
        self.watch = None
        for kind in (MenuScreen, SavedGoalMenu):
            self.kind = kind
            with self.subTest(screen=kind.__name__):
                window, screen = self.canonical(self.make)
                self.assertFalse(screen.name_label.isVisibleTo(screen))
                corner = screen.findChild(CornerBlock)
                title = screen.findChild(StencilTitle)
                self.assertEqual((corner.x(), corner.y()), (0, 0))
                self.assertEqual(title.text, "bench")
                if kind is MenuScreen:
                    self.assertTrue(screen.wait_box.isVisibleTo(screen))
                    self.assertFalse(title.isVisibleTo(screen))
                    self.assertLessEqual(len(screen.wait_detail.lines()), self.rows_of(screen.wait_detail))
                    screen.wait_for(None)
                    screen.situation.setText("CONTINENTAL SEMI-FINALS AND FINAL · location: Trinidad/Tobago"
                                             " · SUBSTITUTION OPPORTUNITY")
                    self.assertLessEqual(len(screen.situation.lines()), self.rows_of(screen.situation))
                    self.relayout(window)
                self.assertTrue(title.isVisibleTo(screen))
                self.assertLessEqual(abs(2 * title.x() + title.width() - title.parentWidget().width()),
                                     round(cells.cell_w(screen)))
                self.key_bar_is_two_rows(window, screen)

    def test_match_menu_hints_follow_watch_question_and_replay_state(self):
        self.watch = None
        window, screen = self.fitting(self.make)
        hint = getattr(screen, "navigation_hint", None)
        self.assertIsNotNone(hint)
        self.assertFalse(hint.isVisibleTo(screen))
        self.assertFalse(screen.replay_label.isVisibleTo(screen))
        key(window, Qt.Key.Key_Y)
        for label in (hint, screen.replay_label):
            self.assertTrue(label.isVisibleTo(screen))
            self.assertEqual(label.palette().color(label.foregroundRole()).name(), theme.KEY_HINT)
        self.assertEqual(hint.lines(), ["Use ↑↓←→ to select", "Enter to open option"])
        self.assertLess(hint.geometry().bottom(), screen.shared_options[0].y())
        # [T377] the line names what Ins would do next, as the original's (E031 C37)
        on = screen.day.replay_auto
        self.assertTrue(screen.replay_label.text().endswith("OFF" if on else "ON"))
        screen.day.set_replay_auto = lambda on: setattr(screen.day, "replay_auto", on)
        key(window, Qt.Key.Key_Insert)
        self.assertTrue(screen.replay_label.text().endswith("ON" if on else "OFF"))
        key(window, Qt.Key.Key_Up)
        self.assertIs(screen.highlighted(), screen.shared_options[1])
        self.assertTrue(all(len(rows) == 11 for rows in screen.lineup_rows.values()))

        self.kind = SavedGoalMenu
        _, recording = self.canonical(self.make)
        self.assertEqual(recording.navigation_hint.text(), "Use ↑↓ to select · Enter to open")
        self.assertLess(recording.navigation_hint.geometry().bottom(), recording.play.y())

    def test_half_time_menu_has_even_lineups_and_boxed_actions(self):
        self.phase = "half"
        _, screen = self.canonical(self.make)
        for rows in screen.lineup_rows.values():
            self.assertEqual(len(rows), 11)
            self.assertEqual([row.y() - rows[0].y() for row in rows],
                             [index * rows[0].height() for index in range(11)])
        for option in screen.options:
            if option is screen.highlighted():
                continue
            image = option.grab().toImage()
            for x, y in ((0, image.height() // 2), (image.width() // 2, 0),
                         (image.width() - 1, image.height() // 2), (image.width() // 2, image.height() - 1)):
                self.assertEqual(image.pixelColor(x, y).name(), theme.FRAME, option.text_label.text())

    def test_match_menu_groups_each_side_with_its_own_actions(self):
        self.phase = "half"
        _, screen = self.canonical(self.make)
        left = screen.lineup_headings[screen.home_country].parentWidget()
        right = screen.lineup_headings[screen.away_country].parentWidget()
        for country, panel in ((screen.home_country, left), (screen.away_country, right)):
            for option in screen.country_options[country]:
                self.assertTrue(panel.isAncestorOf(option))
            labels = [rule.label for rule in panel.findChildren(FrameRule)]
            self.assertEqual("view only" in labels, country != screen.model.state.managed_country)
        for option in screen.shared_options:
            self.assertLess(left.geometry().right(), option.x())
            self.assertLess(option.geometry().right(), right.x())
        self.assertIs(screen.highlighted(), screen.play)
        self.assertGreater(screen.replay_label.y(), left.geometry().bottom())

        self.phase = "full"
        _, full = self.canonical(self.make)
        for heading in full.lineup_headings.values():
            self.assertIn("view only", [rule.label for rule in heading.parentWidget().findChildren(FrameRule)])
        self.assertEqual(full.highlighted().enter, "Exit")

    def test_match_menu_boxes_two_scores_and_keeps_each_formation_with_its_eleven(self):
        self.phase = "half"
        self.score = (12, 3)
        _, screen = self.canonical(self.make)
        for country in (screen.home_country, screen.away_country):
            heading = screen.lineup_headings[country]
            self.assertEqual(heading.label, screen.model.goaldat.country_names[country].lower())
            label = screen.formation_labels[country]
            self.assertEqual(label.text(), f"formation {screen.lineups[country][0]}")
            self.assertIs(label.parentWidget().parentWidget(), screen.lineup_rows[country][0].parentWidget())
            self.assertLess(label.parentWidget().geometry().bottom(), screen.lineup_rows[country][0].y())
        # [designed: owner, 2026-12-06, #862; T324] The original's band (match-menu.png): each name run out with dashes, its
        # goals boxed on its row, `versus` between them.
        rows = list(zip(screen.score_names, screen.score_goals))
        names = screen.model.goaldat.country_names
        self.assertEqual([(name.text().rstrip("-"), score.text()) for name, score in rows],
                         [(names[screen.home_country], str(self.score[HOME])),
                          (names[screen.away_country], str(self.score[1 - HOME]))])
        self.assertTrue(all(name.text().endswith("-") for name, _ in rows), "names run out with dashes")
        self.assertEqual(screen.versus.text(), "versus")
        self.assertEqual(rows[0][1].mapTo(screen, rows[0][1].rect().topLeft()).x(),
                         rows[1][1].mapTo(screen, rows[1][1].rect().topLeft()).x())
        self.assertLess(rows[0][1].mapTo(screen, rows[0][1].rect().topLeft()).y(),
                        rows[1][1].mapTo(screen, rows[1][1].rect().topLeft()).y())

    def test_the_tournament_shows_the_banner_of_the_continent(self):
        """[confirmed: m244-tournament-group-f.png, t156-228-tournament-americas.png; T418] The original's banner; it follows the continent."""
        self.kind = TournamentScreen
        window, screen = self.canonical(self.make)
        for tab, number in enumerate((1, 3, 2, 4)):
            screen.choose_continent(tab)
            self.assertEqual((screen.banner.kind, screen.banner.page.sheet.runs()), (number, panels.banner(number).runs()))
            self.assertEqual(screen.banner.phase.text(), "QUALIFYING")
        self.on_the_grid(window, 10)

    def test_tournament_tabs_missing_stages_and_results_message_fit(self):
        self.kind = TournamentScreen
        window,screen = self.canonical(self.make)
        for continent in range(4):
            screen.choose_continent(continent)
            for group in range(8):
                screen.group=group
                screen._show()
                self.relayout(window)
                self.text_fits_its_cells(screen)
        for display in (1,2):
            screen.choose_display(display)
            screen.championship_results()
            self.relayout(window)
            self.on_the_grid(window,10)
            for text in (screen.note,screen.message_label):
                self.assertLessEqual(len(text.lines()),self.rows_of(text))

    def test_quick_boards_keep_scorers_and_every_menu_message_fits(self):
        self.kind = BoardScreen
        self.quick = True
        self.phase = "full"
        self.every_state_fits()
        self.kind = MenuScreen
        self.phase = "before"
        self.watch = None
        window,screen = self.canonical(self.make)
        for text in ("Answer the question first: Y to watch, N for a quick result.",
                     "Choose Play or press Enter to continue. The match stays stopped until you choose Play.",
                     "A quick result: the pitch shows HANG ON A TICK."):
            screen.say(text)
            self.relayout(window)
            self.assertLessEqual(len(screen.note.lines()),self.rows_of(screen.note))
            self.on_the_grid(window,20)

    def test_the_board_is_the_originals_for_each_phase(self):
        """[designed: owner, 2026-12-26, #1241; T419; confirmed: 0791:0106, t156-119-halftime-board.png, t156-192-fulltime-board.png, t156-270-quick-halftime.png]"""
        self.kind = BoardScreen
        for phase, quick, clock in (("half", False, "45"), ("extra", False, "30"), ("full", False, "0"), ("half", True, "45"), ("full", True, "0")):
            self.phase, self.quick = phase, quick
            with self.subTest(phase=phase, quick=quick):
                window, screen = self.canonical(self.make)
                motm = phase == "full"
                self.assertEqual(screen.area.sheet.runs(), panels.statistics(quick, motm, True, False).runs())
                self.assertEqual(screen.band.clock.digits(), clock)
                self.assertIn({"half": "HALF TIME", "extra": "EXTRA TIME", "full": "FULL TIME"}[phase], screen.area.shown_text().splitlines()[1])
                self.assertEqual(len(screen.stat_rows), 0 if quick else len(COUNTERS))
                self.assertEqual(bool(screen.motm.text()), motm)
                self.on_the_grid(window, 10)
                self.key_bar_is_two_rows(window, screen)
        self.quick = False

    def test_more_goals_than_the_original_keeps_are_counted(self):
        from goal2.desktop import fixed_page
        self.kind = BoardScreen
        self.phase = "half"
        window, screen = self.canonical(self.make)
        model = window.career
        fixture = model.state.campaign.next_fixture
        twelve = [(model.state.managed_squad[1], i) for i in range(12)]
        data = dict(screen.data, scorers=[twelve, twelve], man_of_the_match=None)
        window.pop()
        made = window.push(BoardScreen(window, model, ["Trinidad/Tobago"]*2, "FRIENDLY", "half", data,
                                       lambda *a: None, for_fixture(model, fixture), bench=lambda: None))
        self.relayout(window)
        self.assertEqual(fixed_page.problems(window), [])
        lines = made.area.shown_text().splitlines()
        self.assertEqual(lines[21].count("and 2 more"), 2)
        self.assertEqual([len(goals) for goals in made.scorer_texts], [12, 12])
        self.key_bar_is_two_rows(window, made)


if __name__=="__main__": unittest.main()
