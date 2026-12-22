"""[designed: T170ai/T170cd] Live review and summary saving for the retained native pitch."""

from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton

from goal2.core.views import Memory
from goal2.engine.original_match.image import Image
from goal2.game.country_card import card as country_card
from goal2.game.memory_names import overlay
from goal2.game.player_card import card as player_card
from goal2.game import selected_bench
from goal2.game.roles import role
from goal2.ui import theme
from goal2.ui.cell_parts import CellNameLine, GridStrip
from goal2.ui.cells import CellPara, Cells
from goal2.ui.s20_board import BoardScreen, board
from goal2.ui.screen import Screen


class ReviewButton(QPushButton):
    """[designed: #1139] Legible stopped-match actions on both light and dark Qt themes."""

    def __init__(self, label):
        super().__init__(label)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setStyleSheet(
            f"QPushButton {{ color: {theme.TEXT_BRIGHT}; background: {theme.FRAME_DARK}; "
            f"border: 1px solid {theme.FRAME}; padding: 0; }} "
            f"QPushButton:disabled {{ color: {theme.TEXT_NORMAL}; background: {theme.GROUND}; "
            f"border-color: {theme.FRAME_DARK}; }} "
            f"QPushButton:hover:enabled {{ color: {theme.GROUND}; background: {theme.HIGHLIGHT}; }}")


def stopped_board(mem):
    """[T379; confirmed: the vendored `Match._board` (STATS DS:7B7E, ten bytes a side in STAT_NAMES order; BARS DS:80F2,
    DS:80F6), 0791:0106 draw_match_summary, t156-119-halftime-board.png] The board's counters and bars as a stopped match's
    memory holds them: what the original's half-time board draws."""
    from goal2.engine.original_match.match import BARS, STATS, STAT_NAMES

    image = Image.from_memory_component(mem)
    stats = [image.rd(STATS + k, 1) for k in range(20)]
    return {"statistics": {name: [stats[k], stats[10 + k]] for k, name in enumerate(STAT_NAMES)},
            "bars": [[image.rd(at), image.rd(at + 2)] for at in BARS]}


class NativeReviewScreen(Screen):
    GRID = True
    title = 'Post-match review'
    escape_text = None
    primary_label = 'Exit review'
    statistics_phase = 'full'
    renames = False   # [designed: T353] True at a team-menu stop: F2 types a new name for a player of the squad (T145)
    editing = False   # the name line is open

    def __init__(self, pitch, decision):
        super().__init__(pitch.window_)
        self.pitch = pitch
        self.driver = pitch.controller.driver
        self.decision = decision
        self.phase = 'loading'
        self.snapshot = None
        self.side = self.row = 0
        self.state = None
        self.players = ()
        self.names = ()
        self._summary_offered = False
        self._file_data = self.data = pitch.model.goaldat

        self.build_review()
        self.set_navigation(False)
        self.bind((Qt.Key.Key_Left, Qt.Key.Key_Right), 'Switch team', self.switch_team,
                  captions=('←', '→'))
        self.bind((Qt.Key.Key_Up,), 'Previous player', lambda: self.step_player(-1))
        self.bind((Qt.Key.Key_Down,), 'Next player', lambda: self.step_player(1))
        self.bind((Qt.Key.Key_S,), 'Statistics', self.show_statistics)
        if self.renames:
            self.bind((Qt.Key.Key_F2,), 'New name', self.new_name)
        self.request_read()

    def build_review(self):
        body = self.body = Cells(90, 25, 'nativeReviewBody')
        self.body_layout.addWidget(body, 1)
        self.score = body.text('', 'h1', 0, 0, 90)
        self.team = body.text('', 'sub', 0, 3, 54)
        self.player = body.text('', 'h1', 0, 6, 54)
        self.details = CellPara('', 'value')
        body.put(self.details, 0, 8, 54, 10)
        self.status = CellPara('', 'sub')
        body.put(self.status, 0, 20, 54, 3)
        self.team_button = ReviewButton('Switch team')
        self.stats_button = ReviewButton('Statistics')
        for button, action, column in ((self.team_button, self.switch_team, 0),
                                       (self.stats_button, self.show_statistics, 25)):
            button.clicked.connect(action)
            body.put(button, column, 17, 23, 2)
        # [designed: T337] A 22-place squad's selected extras follow the twenty on the managed side: the strip has their
        # rows, and its frame their height (the body has the 25 rows it needs). Without extras it is what it was.
        extras = getattr(self, '_extra_count', 0)
        self.roster = GridStrip(cols=33, count=20 + extras)
        self.roster.chosen.connect(self.select_player)
        body.put(self.roster, 57, 1, 33, 22 + extras)
        self.roster.hide()
        # [designed: T353, #1129] F2's name line takes the player's row (the original's editor: 12 characters, the first key
        # replaces the name); a post-match review has no team menu and no F2
        self.name_line = CellNameLine()
        self.name_line.hide()
        body.put(self.name_line, 0, 6, 34)

    def can_rename(self, word):
        """The engine renames a player of the managed squad at a team menu (`Match.answer(names=)`, T145): the twenty, not a
        selected extra (the pool's) and not the other side."""
        view = self.snapshot
        return bool(self.renames and word and view is not None and view.sides[self.side] == view.managed_country
                    and word in view.squad)

    def new_name(self):
        if self.editing or not self.available():
            return
        word = self.players[self.row]
        if not self.can_rename(word):
            self.status.setText('A player of your twenty can have a new name.')
            return
        self.editing = True
        self.set_navigation(False)
        self.player.hide()
        self.name_line.show()
        self.name_line.edit.setText(player_card(self.state, word, self.data)['full_name'])
        self.name_line.edit.selectAll()
        self.name_line.edit.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.status.clear()

    def give_name(self):
        word = self.players[self.row]
        try:
            if self.rename_submit(word, self.name_line.edit.text()) is False:
                return
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.close_name()

    def rename_submit(self, word, text):
        raise NotImplementedError

    def close_name(self, *, restore=False):
        self.editing = False
        self.name_line.hide()
        self.player.show()
        self.window_.setFocus()
        if restore and self.phase == 'ready':
            self.set_navigation(True)
        if restore:
            self.status.clear()

    def handle_key(self, key):
        if self.editing:
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.give_name()
                return True
            if key == Qt.Key.Key_Escape:
                self.close_name(restore=True)
                return True
            if key == Qt.Key.Key_F1:
                return super().handle_key(key)
            return True
        return super().handle_key(key)

    def press_enter(self):
        if self.editing:
            return self.give_name()
        return super().press_enter()

    def set_navigation(self, enabled):
        self.team_button.setEnabled(enabled)
        self.stats_button.setEnabled(enabled)
        self.roster.setEnabled(enabled)

    def request_read(self):
        if not self.waiting_here():
            return
        self.driver.request_view()
        self.phase = 'loading'
        self.status.setText('Reading the current match records…')
        self.set_enter('', lambda: None)

    def waiting_here(self):
        waiting = self.driver.waiting
        return waiting is not None and waiting['decision'] == self.decision

    def update_review(self):
        if self.phase == 'exiting' and not self.driver.pending:
            if self.waiting_here():
                self.retry(self.driver.message)
            else:
                self.phase = 'finished'
        if self.phase == 'finished':
            if self.window_.current() is self:
                self.window_.pop()
                return True
            return False
        if self.phase == 'loading' and not self.driver.pending:
            view = self.driver.stopped_view
            if view is not None and self.waiting_here() and view.snapshot.decision == self.decision:
                self.show_view(view)
            elif self.waiting_here():
                self.retry(self.driver.message)
        self._offer_summary()
        return False

    def shown(self):
        self._offer_summary()

    def retry(self, message):
        self.phase = 'retry'
        self.snapshot = None
        self.set_navigation(False)
        self.status.setText(message or 'The current review could not be read.')
        self.set_enter('Retry review', self.request_read)

    def failed(self, message):
        self.phase = 'failed'
        self.snapshot = None
        self.set_navigation(False)
        self.status.setText(message)
        self.set_enter('Back to pitch', self.window_.pop)

    def show_view(self, view):
        self.snapshot = view
        self.state = view.display_state(self.pitch.model.state)
        # [designed: T352, #1133] the players' names are the stopped match's memory (a rename at an earlier stop is there),
        # the rest the file's: every name this screen and its card print goes through `self.data`
        self.data = overlay(self._file_data, self.state.mem, explicit=self.driver.name_intent)
        self.names = tuple(self.data.country_names[country] for country in view.sides)
        self.show_score(view)
        self.phase = 'ready'
        self.set_navigation(True)
        self.status.clear()
        self.set_enter(self.primary_label, self.exit_review)
        self.show_team()

    def show_score(self, view):
        left, right = self.score_pair(view)
        # [T381; F031 Venue, #562] the home side (side B, the match's second team) first, as S14, S15, S17 and S20 name it
        self.score.setText(f'{self.names[1]} {right}–{left} {self.names[0]}')

    def score_pair(self, view):
        return view.snapshot.data['board']['final_score']

    def available(self):
        return (self.phase == 'ready' and self.waiting_here()
                and self.driver.stopped_view is self.snapshot and self.window_.current() is self)

    def escape(self):
        # Exit uses the labelled control, including when the player presses Esc twice.
        pass

    def show_team(self):
        country = self.snapshot.sides[self.side]
        team = country_card(self.state, country, self.data, performance_context=self.snapshot.team_context)
        self.players = tuple(team['players']) + self.extra_players(country)
        self.show_team_heading(team)
        self.show_roster(team['name'])
        self.show_player()

    def show_team_heading(self, team):
        self.team.setText(f"{team['name']}   Formation {team['formation']}")

    def roster_rows(self):
        return [
            (*role(self.state, self.state.players[word][6]), self.data.player_names[word])
            if word else ('', None, 'Vacant')
            for word in self.players
        ]

    def show_roster(self, heading):
        self.roster.show_rows(heading, self.roster_rows(), self.row)
        self.roster.show()

    def extra_players(self, country):
        """[designed: T337] The managed side's selected extras, after the twenty (the engine lists them after the
        nine on its bench), as many as the strip has rows for."""
        data = getattr(self.snapshot.snapshot, 'data', None)
        if country != self.snapshot.managed_country or not isinstance(data, dict):
            return ()
        return tuple(selected_bench.split(data)[2])[:self.roster.count - 20]

    def show_player(self):
        word = self.players[self.row]
        if not word:
            self.player.setText('Vacant')
            self.details.clear()
            return
        player = player_card(self.state, word, self.data, in_match=True)   # [T380]
        self.player.setText(player['full_name'])
        self.details.setText('\n'.join(self.player_details(player)))

    def player_details(self, player):
        performance = str(player['performance_bar']) + '/9' if player['performance'] is not None else 'Unavailable'
        return [player['position'], player['readiness'].capitalize(), f'Performance {performance}']

    def select_player(self, row):
        if self.available() and 0 <= row < len(self.players):
            self.row = row
            for i, item in enumerate(self.roster.rows):
                item.set_on(i == row)
            self.show_player()

    def step_player(self, amount):
        self.select_player(self.row + amount)

    def switch_team(self):
        if self.available():
            self.side = 1 - self.side
            self.row = 0
            self.show_team()

    def show_statistics(self):
        if self.available():
            return self._open_board()

    def _offer_summary(self):
        # [designed: T170cd] Only the first visible watched full-time review
        # offers to record. Its native match remains held through the prompt.
        if (self.statistics_phase == 'full' and not self._summary_offered
                and self.available() and not self.pitch.controller.quick):
            self._summary_offered = True
            self._open_board(save_summary=True)

    def _open_board(self, *, save_summary=False):
        controller = self.pitch.controller
        phase = self.statistics_phase
        final_board = self.snapshot.snapshot.data['board'] if phase == 'full' else None
        # [T378; confirmed: t156-270, t156-310, t156-313] after R the boards are the original's quick-result boards
        stop_board = None if phase == 'full' else stopped_board(self.state.mem)   # [T379]
        values = board(controller.shown(), phase, bool(controller.quick), final_board=final_board, stop_board=stop_board)
        names = self.names
        if final_board is not None:
            memory = Memory(Image.from_memory_component(self.state.mem))
            names = tuple(memory.country_name(country) for country in self.snapshot.sides)
            from goal2.desktop.core_names import NamesPolicy

            resolve = NamesPolicy(self._file_data).resolver(memory, self.driver.name_intent)
            values['scorer_names'] = [[resolve(word, memory.raw_player_name(word)) for word, _ in side]
                                      for side in values['scorers']]
            word = values['man_of_the_match']
            values['motm_name'] = resolve(word, memory.raw_player_name(word)) if word else ''
        model = SimpleNamespace(goaldat=self.data, state=self.state)

        def return_to_review(_):
            if self.window_.current() is stats:
                self.window_.pop()

        stats = BoardScreen(self.window_, model, names, controller.display.kind,
                            phase, values, return_to_review, controller.kits, save_summary=save_summary)
        return self.window_.push(stats)

    def exit_review(self):
        if self.available():
            self.pitch.answer_native(self.decision, {'post_match_exit': True})
            self.phase = 'exiting'
            self.set_navigation(False)
            self.status.setText('Continuing the match…')
            self.set_enter('', lambda: None)
