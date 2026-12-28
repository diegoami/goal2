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
from goal2.ui import cells, panels, theme
from goal2.ui.pitch import HOME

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

    def test_the_menu_is_the_originals_page_and_so_is_a_saved_goals(self):
        """[designed: owner, 2026-12-26, #1241; T420; confirmed: 0791:A75D, 0791:ED8A, 0791:E80D; t156-042-match-menu.png]"""
        self.watch = None
        window, screen = self.canonical(self.make)
        self.assertEqual(screen.area.sheet.runs(), panels.match_menu("watch").runs())
        self.assertFalse(any(option.isVisibleTo(screen) for option in screen.options))
        self.assertEqual(screen.note.text(), "Y: watch on the pitch · N: quick result (same as R during play)")
        key(window, Qt.Key.Key_Y)
        self.assertEqual(screen.area.sheet.runs(), panels.match_menu().runs())
        self.assertTrue(all(option.isVisibleTo(screen) for option in screen.options))
        self.relayout(window)
        self.on_the_grid(window, 15)
        self.key_bar_is_two_rows(window, screen)
        self.kind = SavedGoalMenu
        window, screen = self.canonical(self.make)
        self.assertEqual(screen.area.sheet.runs(), panels.match_menu("saved").runs())
        self.assertIn("X Abcdefghij 120′", screen.area.shown_text().splitlines()[2])
        self.assertEqual([screen.elevens.texts(side) for side in (0, 1)], [[("D", "X Abcdefghij")] * 11] * 2)
        self.key_bar_is_two_rows(window, screen)

    def test_the_question_takes_a_click(self):
        for number, watch in enumerate((True, False)):
            self.watch = None
            _, screen = self.canonical(self.make)
            screen.answers[number].clicked.emit()
            self.assertIs(screen.day.watch, watch)
            self.assertFalse(any(box.isVisibleTo(screen) for box in screen.answers))

    def test_ins_and_the_word_that_names_what_it_does(self):
        """[T377; confirmed: E031 C37] The line names what Ins would do next."""
        window, screen = self.fitting(self.make)
        on = screen.day.replay_auto
        line = lambda: screen.area.shown_text().splitlines()[24]
        self.assertIn("Hit INS to turn automatic action replay " + ("OFF" if on else "ON"), line())
        screen.day.set_replay_auto = lambda on: setattr(screen.day, "replay_auto", on)
        key(window, Qt.Key.Key_Insert)
        self.assertIn("Hit INS to turn automatic action replay " + ("ON" if on else "OFF"), line())
        key(window, Qt.Key.Key_Up)
        self.assertIs(screen.highlighted(), screen.shared_options[1])

    def test_each_choice_stands_in_the_originals_box_beside_its_side(self):
        self.phase = "half"
        _, screen = self.canonical(self.make)
        lines, cell, row = screen.area.shown_text().splitlines(), cells.cell_w(screen), cells.row_px(screen)
        own = screen.model.state.managed_country
        for i, country in enumerate((screen.home_country, screen.away_country)):
            for option, places, words in zip(screen.country_options[country], (panels.MENU_TACTICS, panels.MENU_PLAYERS), ("team tactics", "players")):
                self.assertEqual((round(option.y() / row), round(option.x() / cell), round(option.width() / cell)), places[i])
                top, col, cols = places[i]
                self.assertIn(lines[top][col] + lines[top][col + cols - 1], ("┌┐", "┬┬"))
                self.assertEqual(option.text_label.text(), words)
                self.assertEqual("(view only)" in option.enter, country != own)
        self.assertIs(screen.highlighted(), screen.play)
        self.phase = "full"
        _, full = self.canonical(self.make)
        self.assertTrue(all("(view only)" in option.enter for pair in full.country_options.values() for option in pair))
        self.assertEqual((full.play.text_label.text(), full.highlighted().enter), ("exit", "Exit"))

    def test_the_band_and_the_elevens_say_what_the_match_holds(self):
        self.phase = "half"
        self.score = (12, 3)
        _, screen = self.canonical(self.make)
        names, lines = screen.model.goaldat.country_names, screen.area.shown_text().splitlines()
        sides = screen.home_country, screen.away_country
        for side, country in enumerate(sides):
            row = lines[panels.BAND_NAMES[side]]
            self.assertEqual(row[panels.BAND_NAME_AT:panels.BAND_NAME_AT + 15], names[country].upper().ljust(15, "-"))
            self.assertEqual(row[29:31].strip(), str(self.score[HOME if side == 0 else 1 - HOME]))
            formation, eleven = screen.lineups[country]
            self.assertEqual(screen.elevens.sides[side].formation.text(), formation)
            self.assertEqual([name for _, name in screen.elevens.texts(side)], [name for _, name in eleven])
            self.assertEqual(lines[7][panels.MENU_NAMES[1][side]:][:15], names[country].ljust(15, "-"))
        self.assertIn("---- HALF TIME ----", lines[1])
        self.assertIn("location:" + names[screen.model.home(screen.day.fixture)], lines[6])
        self.assertEqual(screen.band.clock.digits(), "45")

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
        # [T435; confirmed: m244-extra-time-menu.png] before extra time the clock stands at 0; T419 had 30 here without a capture
        for phase, quick, clock in (("half", False, "45"), ("extra", False, "0"), ("full", False, "0"), ("half", True, "45"), ("full", True, "0")):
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

    def test_the_half_time_score_and_the_man_of_the_match_have_the_originals_cells(self):
        """[#1267, #1268; confirmed: 0791:0000, 0791:0106] Ten goals of the away side stand behind the colon, and a surname of twelve letters is whole."""
        self.kind, self.phase = BoardScreen, "full"
        window, screen = self.canonical(self.make)
        model = window.career
        for score, words in (((1, 2), " 2:1 )"), ((10, 2), " 2:10)"), ((10, 12), "12:10)")):
            data = dict(screen.data, half_time=list(score), man_of_the_match=model.state.managed_squad[1], motm_name="J Abcdefghijkl")
            window.pop()
            made = window.push(BoardScreen(window, model, ["ONE", "TWO"], "FRIENDLY", "full", data, lambda *a: None, for_fixture(model, model.state.campaign.next_fixture)))
            lines = made.area.shown_text().splitlines()
            self.assertEqual(lines[5][12:18], words)
            self.assertIn("J Abcdefghijkl", lines[21])


if __name__=="__main__": unittest.main()
