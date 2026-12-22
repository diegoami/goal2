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
from goal2.ui import cells
from goal2.ui.cells import CellLabel, CellPara, Cells
from goal2.ui.corner_block import CornerBlock
from goal2.ui import theme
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

    def test_the_board_s_right_hand_lines_keep_their_last_letter_on_the_page(self):
        """[designed: T243] A right-aligned label ends before the page's last pixel at every size: the original's
        time and kind sit inside the board, and a glyph on the last column loses its right side at every scale."""
        self.kind = BoardScreen
        for phase in ("half", "full"):
            self.phase = phase
            with self.subTest(phase=phase):
                window, screen = self.canonical(self.make)
                self.relayout(window)
                self.board_lines_end_inside_the_page(window, screen)
                shown = self.window()
                shown_screen = self.make(shown)
                for width, height in SIZES:
                    shown.resize(width, height)
                    shown.show()
                    for _ in range(3):
                        self.app.processEvents()
                    self.board_lines_end_inside_the_page(shown, shown_screen)

    def board_lines_end_inside_the_page(self, window, screen):
        """Each right-aligned line stops a cell short of its area's last column, where a glyph's right bearing
        would be clipped; the line's own box is measured, as the rule behind it shares the label's colour."""
        cell = round(cells.cell_w(screen))
        checked = 0
        for label in (screen.time_label, screen.detail_label, *screen.bar_labels):
            if not label.isVisibleTo(screen) or not label.alignment() & Qt.AlignmentFlag.AlignRight:
                continue
            parent = label.parentWidget()
            checked += 1
            self.assertLessEqual(label.x() + label.width(), parent.width() - cell + 1,
                                 f"{label.text()!r} reaches its area's last column at "
                                 f"{window.width()}x{window.height()}")
        self.assertGreaterEqual(checked, 2, "the time, the kind and at least one bar line were checked")

    def test_round_frames_the_results_and_updates_the_controls_as_they_arrive(self):
        completed = dict(home_name="Trinidad/Tobago", away_name="Luxembourg", score=[12, 1],
                         kind_name="continental semi-finals and final")
        pending = dict(completed, score=None)
        before = dict(round=2, results=[completed], match=pending)
        after = dict(round=2, results=[completed], match=completed)
        for publication, destination in ((None, "To your match"), (after, "To the desk")):
            continued = []
            with self.subTest(destination=destination):
                window, screen = self.canonical(lambda w: w.push(
                    RoundScreen(w, before, lambda: continued.append(destination), after=publication)))
                screen.timer.stop()
                panel = screen.findChild(Cells, "roundResults")
                self.assertIsNotNone(panel)
                self.assertGreater(panel.x(), 0)
                self.assertLessEqual(abs(2 * panel.x() + panel.width() - panel.parentWidget().width()), 1)
                image = panel.grab().toImage()
                for x, y in ((0, image.height() // 2), (image.width() - 1, image.height() // 2),
                             (image.width() // 2, 0), (image.width() // 2, image.height() - 1)):
                    self.assertEqual(image.pixelColor(x, y).name(), theme.HEADING)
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
                for row in screen.rows[:len(screen.visible())]:
                    label = row.cells[3]
                    self.assertLessEqual(len(label.lines()), self.rows_of(label), label.text())
                key(window, Qt.Key.Key_Return)
                self.assertEqual(continued, [destination])

    def test_round_identity_keeps_the_complete_results_below_the_top_band(self):
        self.kind = RoundScreen
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        corner = screen.findChild(CornerBlock)
        title = next(t for t in screen.findChildren(StencilTitle) if t.text == "RESULTS")
        self.assertEqual((corner.x(), corner.y()), (0, 0))
        # [confirmed: round-results.png; designed: T298] the line-art banner between the corner and `RESULTS`; the pace
        # above `RESULTS` and the round's number under it
        banner = screen.banner
        self.assertEqual([line.text for line in banner.lines], ["European", "Championship"])
        self.assertTrue(banner.isVisibleTo(screen))
        self.assertGreater(banner.x(), corner.geometry().right())
        self.assertLess(banner.geometry().right(), title.x())
        self.assertLessEqual(screen.state_label.geometry().bottom(), title.y())
        self.assertEqual(screen.round_label.text(), "round 2")
        self.assertGreaterEqual(screen.round_label.y(), title.geometry().bottom())
        # the longest pace line, while results arrive, keeps every letter in its cells
        from goal2.ui.s14_round import PACES
        screen.arriving = [dict(screen.shown_rows[0])]
        screen.pace = len(PACES) - 1
        screen._show_status()
        self.relayout(window)
        self.assertIn("results arriving", screen.state_label.text())
        self.text_fits_its_cells(screen, "the pace line")
        panel = screen.results_area
        self.assertEqual(panel.y(), corner.height())
        self.assertLessEqual(title.y() + title.height(), panel.y())
        self.assertEqual(len(screen.visible()), 17)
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

    def test_the_tournament_names_its_competition_in_the_line_art_banner(self):
        """[confirmed: m244-tournament-group-f.png; designed: owner, 2026-12-02, #1035; T297] The hub's banner beside the
        corner, light-red lines over the yellow year and phase, left of `RESULTS`; it follows the continent's tab."""
        self.kind = TournamentScreen
        window, screen = self.canonical(self.make)
        corner = screen.findChild(CornerBlock)
        banner = screen.banner
        self.assertEqual([line.text for line in banner.lines], ["European", "Championship"])
        self.assertTrue(all(line.colour == theme.TITLE_BANNER for line in banner.lines))
        self.assertTrue(banner.phase.text().endswith("QUALIFYING"))
        self.assertGreater(banner.x(), corner.geometry().right())
        self.assertLess(banner.geometry().right(), screen.stencil.x())
        self.assertEqual(banner.height(), corner.height())
        screen.choose_continent(1)
        self.assertEqual(banner.lines[0].text, "African")
        self.assertIn("African Championship", banner.text())
        self.on_the_grid(window, 20)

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
            self.on_the_grid(window,20)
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

    def test_quick_result_uses_two_centered_magenta_stencil_lines(self):
        self.kind = BoardScreen
        self.phase = "half"
        _, watched = self.canonical(self.make)
        self.assertIsNone(watched.banner)
        self.assertEqual(len(watched.stat_rows), len(COUNTERS))
        self.quick = True
        for phase in ("half", "full"):
            self.phase = phase
            with self.subTest(phase=phase):
                _, screen = self.canonical(self.make)
                titles = screen.banner.findChildren(StencilTitle)
                self.assertEqual([title.text for title in titles], ["QUICK", "RESULT"])
                self.assertLess(titles[0].geometry().bottom(), titles[1].y())
                for title in titles:
                    self.assertEqual(title.colour, theme.KEY_HINT)
                    self.assertAlmostEqual(title.ink_box().center().x(), title.width() / 2)
                    self.assertGreaterEqual(title.height(), title.ink_box().height())
                self.assertGreaterEqual(titles[0].height(), 1.04 * titles[0].ink_box().height())
                self.assertEqual(screen.stat_rows, [])
                self.assertEqual(screen.scorer_texts, watched.scorer_texts)

    def statistics_titles(self, screen):
        return [title for title in screen.findChildren(StencilTitle) if title.text == "STATISTICS"]

    def test_the_watched_board_names_itself_beside_the_corner_until_full_time(self):
        """[confirmed: t156-119-halftime-board.png] MATCH and STATISTICS in card-label brown on the watched board;
        [designed: T288] beside the corner, where full time shows the man of the match (t156-192-fulltime-board.png)."""
        self.kind = BoardScreen
        for phase in ("half", "extra", "stop", "pause"):
            self.phase = phase
            with self.subTest(phase=phase):
                window, screen = self.canonical(self.make)
                self.relayout(window)
                corner = screen.findChild(CornerBlock)
                [title] = self.statistics_titles(screen)
                self.assertEqual(title.colour, theme.CARD_LABEL)
                self.assertEqual(screen.match_word.text(), "MATCH")
                self.assertEqual(screen.match_word.palette().color(screen.match_word.foregroundRole()).name(),
                                 theme.CARD_LABEL)
                # both sit right of the corner, within its rows, below the kind line and in reading order
                for part in (screen.match_word, title):
                    self.assertGreaterEqual(part.x(), corner.geometry().right())
                    self.assertGreater(part.y(), screen.detail_label.geometry().bottom())
                    self.assertLessEqual(part.geometry().bottom(), corner.geometry().bottom())
                self.assertLess(screen.match_word.geometry().right(), title.x())
                self.assertGreaterEqual(title.height(), title.ink_box().height())
                self.assertEqual(screen.motm.text(), "")
                self.assertEqual(len(screen.stat_rows), len(COUNTERS))
                self.assertEqual(len(screen.bar_labels), 2)
                self.on_the_grid(window, 20)
        for phase, quick in (("full", False), ("half", True), ("full", True)):
            self.phase, self.quick = phase, quick
            with self.subTest(phase=phase, quick=quick):
                _, screen = self.canonical(self.make)
                self.assertEqual(self.statistics_titles(screen), [])
                self.assertIsNone(screen.match_word)
        self.quick = False

    def test_the_dense_half_time_board_keeps_its_stencil_counters_and_bars(self):
        from goal2.desktop import fixed_page
        from goal2.ui.frame import Frame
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
        self.assertEqual(len(self.statistics_titles(made)), 1)
        self.assertEqual(len(made.stat_rows), len(COUNTERS))
        self.assertEqual(len(made.bar_labels), 2)
        self.assertEqual([len(lines) for lines in made.scorer_texts], [12, 12])
        frames = {frame.label: frame for frame in made.findChildren(Frame)}
        self.assertLess(frames["match statistics"].geometry().bottom(), made.note.y())
        self.on_the_grid(window, 20)
        self.key_bar_is_two_rows(window, made)
        shown = self.window()
        shown.open_career(model)
        shown.push(BoardScreen(shown, model, ["Trinidad/Tobago"]*2, "FRIENDLY", "half", data,
                               lambda *a: None, for_fixture(model, fixture), bench=lambda: None))
        for width, height in SIZES:
            shown.resize(width, height)
            shown.show()
            for _ in range(3):
                self.app.processEvents()
            self.assertEqual(fixed_page.problems(shown), [], f"{shown.width()}x{shown.height()}")

    def test_many_scorers_reflow_into_pairs_without_dropping_a_name_or_minute(self):
        from goal2.ui.frame import Frame
        self.kind = BoardScreen
        self.phase = "full"
        window,screen = self.canonical(self.make)
        # The board's renderer, not a claim about the result of an original match.
        model=window.career
        fixture=model.state.campaign.next_fixture
        data=dict(screen.data,scorers=[[(model.state.managed_squad[1],i) for i in range(12)],[]])
        window.pop()
        made=window.push(BoardScreen(window,model,["Trinidad/Tobago"]*2,"FRIENDLY","full",data,
                                     lambda *a:None,for_fixture(model,fixture),save_summary=True))
        self.relayout(window)
        from goal2.desktop import fixed_page
        self.assertEqual(fixed_page.problems(window),[])
        self.assertEqual(len(made.scorer_texts[1]),12)
        for i in range(12):self.assertTrue(any(line.endswith(f" {i}′") for line in made.scorer_texts[1]))
        self.assertFalse(made.name_label.isVisibleTo(made))
        corner = made.findChild(CornerBlock)
        self.assertEqual((corner.x(), corner.y()), (0, 0))
        self.assertGreaterEqual(made.score_label.x(), corner.width())
        frames = {frame.label: frame for frame in made.findChildren(Frame)}
        self.assertEqual(frames["trinidad/tobago scorers"].y(), corner.height())
        self.assertLess(frames["match statistics"].geometry().bottom(), made.note.y())
        self.assertLessEqual(len(made.note.lines()), self.rows_of(made.note))
        self.key_bar_is_two_rows(window, made)


if __name__=="__main__": unittest.main()
