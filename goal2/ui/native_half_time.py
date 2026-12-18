"""[designed: T170aj/T170an] Immediate guarded edits at a retained bench stop."""

from PySide6.QtCore import Qt

from goal2.game.country_card import PLAYER_DEFAULTS, TEAM_TACTICS, card
from goal2.game.player_card import card as player_card, readiness
from goal2.ui import theme
from goal2.ui.cell_parts import BenchStrip, GridCard
from goal2.ui.cells import CellPara, Cells, FittedCellLabel
from goal2.ui.corner_block import CornerBlock
from goal2.ui.native_pause import NativePauseTacticsScreen
from goal2.ui.native_review import NativeReviewScreen, ReviewButton


class NativeEditableStopScreen(NativeReviewScreen):
    GRID = True
    uses_substitutions = False
    renames = True   # [designed: T353] F2: the half-time, substitution and extra-time team menus take a new name (T145)

    def __init__(self, pitch, waiting):
        self.controls = []
        self.outgoing = None
        self._edited_player = None
        self.own_editor = None
        self._own_refusal = ''
        self._score = tuple(waiting['event']['score'])
        self._edit_cursor = pitch.controller.driver.shown_count
        # [designed: T337] the selected extras of a 22-place squad give the roster strip its extra rows
        from goal2.game import selected_bench
        self._extra_count = len(selected_bench.split(waiting['event']['data'])[2])
        super().__init__(pitch, waiting['decision'])
        self.build_controls()
        self.set_navigation(False)

    def build_controls(self):
        self.body.move(self.details, 0, 8, 54, 5)
        if self.uses_substitutions:
            self.budget = self.body.text('', 'sub', 0, 4, 54)
            self.substitute = self.add_action('Substitute', 0, 15, 23, Qt.Key.Key_X, self.substitution)
            self.body.move(self.status, 0, 21, 54, 3)
            self.next_position = self.add_action('Next position', 0, 19, 17, Qt.Key.Key_R,
                                                 lambda: self.change_position(club=False))
            self.club_position = self.add_action('Club position', 18, 19, 17, Qt.Key.Key_C,
                                                 lambda: self.change_position(club=True))
            self.own_tactics = self.add_action('Own tactics', 36, 19, 17, Qt.Key.Key_T, self.open_own_tactics)

    def add_action(self, label, col, row, width, key, action, *, accent=None):
        button = ReviewButton(label, accent=accent)
        button.clicked.connect(action)
        self.body.put(button, col, row, width, 2)
        self.bind((key,), label, action)
        self.controls.append(button)
        return button

    def score_pair(self, view):
        return self._score

    def set_navigation(self, enabled):
        super().set_navigation(enabled)
        for button in self.controls:
            button.setEnabled(False)

    def show_team(self):
        if self._edited_player in self.snapshot.squad:
            self.row = self.snapshot.squad.index(self._edited_player)
        super().show_team()
        self.refresh_controls()

    def player_details(self, player):
        details = super().player_details(player)
        if self.uses_substitutions:
            details.append(f"Club position: {player['club_position']}")
        return details

    def select_player(self, row):
        super().select_player(row)
        if self.uses_substitutions and self.available():
            self.refresh_controls()

    def refresh_controls(self):
        if not self.uses_substitutions:
            return
        data = self.snapshot.snapshot.data
        remaining = data['substitutions_left']
        self.budget.setText(f'Substitutions left: {remaining}')
        legal = self.snapshot.sides[self.side] == self.snapshot.managed_country and data['substitutions_now'] is True
        self.substitute.setEnabled(legal and remaining > 0)
        self.substitute.setText('Choose outgoing' if self.outgoing is None else 'Make substitution')
        word = self.players[self.row]
        record = self.snapshot.record(word)
        # [designed: T337] a selected extra has no squad slot (marking, personal tactics) until he is in the twenty
        legal = legal and word in self.snapshot.squad
        self.next_position.setEnabled(legal and word != 0 and record[6] < 14)
        self.club_position.setEnabled(legal and word != 0 and record[7] < 14)
        self.own_tactics.setEnabled(legal and word != 0)

    def open_own_tactics(self):
        if self.available() and self.own_tactics.isEnabled():
            from goal2.ui.native_player_tactics import NativePlayerTacticsScreen
            self.own_editor = NativePlayerTacticsScreen(self, self.players[self.row])
            self.window_.push(self.own_editor)

    def change_position(self, *, club):
        control = self.club_position if club else self.next_position
        if not self.available() or not control.isEnabled():
            return
        word = self.players[self.row]
        record = self.snapshot.record(word)
        target = record[7] if club else (record[6] + 1) % 14
        if self.apply_edit({'positions': {word: target}}):
            self._edited_player = word

    def rename_submit(self, word, text):
        """[designed: T353] F2's text goes to the engine through the driver's verified edit; the line stays open on a refusal."""
        if self.apply_edit({'names': {word: text}}):
            self._edited_player = word
            return True
        return False

    def switch_team(self):
        if self.available():
            self.outgoing = None
        super().switch_team()

    def substitution(self):
        if not self.available() or not self.substitute.isEnabled():
            return
        word = self.players[self.row]
        if 0 <= self.row < 11 and word:
            self.outgoing = word
            self.status.setText('Select an available bench player and make the substitution.')
            self.refresh_controls()
        elif self.outgoing is not None and word:
            self.apply_edit({'substitutions': [[self.outgoing, word]]})

    def apply_edit(self, edit):
        self._edit_cursor += len(self.driver.events_since(self._edit_cursor))
        try:
            self.submit({'edit_only': True, **edit})
        except ValueError as exc:
            self.status.setText(str(exc))
            return False
        self.phase = 'editing'
        self.set_navigation(False)
        self.set_enter('', lambda: None)
        self.status.setText(self.edit_message)
        return True

    def update_review(self):
        if self.own_editor not in self.window_.stack:
            self.own_editor = None
        if self.phase == 'editing' and not self.driver.pending:
            waiting = self.driver.waiting
            if waiting is not None and waiting['decision'] != self.decision:
                self.decision = waiting['decision']
                self.outgoing = None
                self.request_read()
            elif self.own_editor is not None and self.own_editor.pending:
                self._own_refusal = self.driver.message or 'The player tactic was refused.'
                self.request_read()
            else:
                self.retry(self.driver.message)
        return super().update_review()

    def show_view(self, view):
        super().show_view(view)
        self._edited_player = None
        events = self.driver.events_since(self._edit_cursor)
        refusal = next((event['data']['reason'] for event in reversed(events) if event['kind'] == 'refused'), None)
        refusal = refusal or view.snapshot.data.get('refused')
        if refusal:
            self.status.setText(refusal)
        if self.own_editor is not None and self.own_editor.pending:
            self.own_editor.acknowledge(self._own_refusal or refusal)
            self._own_refusal = ''

    def retry(self, message):
        super().retry(message)
        if self.own_editor is not None:
            self.own_editor.rejected(self.status.text())
            self._own_refusal = ''

    def failed(self, message):
        super().failed(message)
        if self.own_editor is not None and self.own_editor in self.window_.stack:
            self.own_editor.rejected(message)

    def exit_review(self):
        if self.available():
            self.submit({})
            self.phase = 'exiting'
            self.set_navigation(False)
            self.set_enter('', lambda: None)
            self.status.setText(self.play_message)


class NativeTacticStopScreen(NativeEditableStopScreen):
    GRID = True
    next_tactic_key = Qt.Key.Key_T

    def __init__(self, pitch, waiting):
        self.element = 1
        super().__init__(pitch, waiting)
        self.tactic = self.body.text('', 'sub', 0, 13, 54)
        self.next_button = self.add_action('Next tactic', 25, 15, 13, self.next_tactic_key, self.next_tactic)
        self.toggle_button = self.add_action('Toggle tactic', 39, 15, 15, Qt.Key.Key_G, self.toggle_tactic)
        self.set_navigation(False)

    def refresh_controls(self):
        super().refresh_controls()
        data = self.snapshot.snapshot.data
        legal = (self.snapshot.sides[self.side] == self.snapshot.managed_country
                 and self.tactics_available(data))
        self.next_button.setEnabled(legal)
        self.toggle_button.setEnabled(legal)
        team = card(self.state, self.snapshot.managed_country, self.data)
        names = {element: name for name, element in PLAYER_DEFAULTS + TEAM_TACTICS}
        name = names[self.element]
        values = dict(team['player_defaults'] + team['team_tactics'])
        self.tactic.setText(f'{name.capitalize()}: {values[name]}')

    def next_tactic(self):
        if self.available() and self.next_button.isEnabled():
            self.element = self.element % 8 + 1
            self.refresh_controls()

    def toggle_tactic(self):
        if self.available() and self.toggle_button.isEnabled():
            mask = 1 << (self.element - 1)
            self.apply_edit({'tactics': {self.element: not bool(self.snapshot.snapshot.data['tactics'] & mask)}})


class NativeHalfTimeScreen(NativeTacticStopScreen):
    GRID = True
    uses_substitutions = True
    next_tactic_key = Qt.Key.Key_Y
    title = 'Half-time'
    primary_label = 'Play second half'
    statistics_phase = 'half'
    edit_message = 'Applying half-time change…'
    play_message = 'Starting the second half…'

    def tactics_available(self, data):
        return data['substitutions_now'] is True

    def submit(self, answer):
        self.driver.answer_half_time(answer)


class NativeSubstitutionScreen(NativeEditableStopScreen):
    """[designed: #1139] Keep the live player card, roster and swap controls in one view."""

    GRID = True
    shows_title_bar = False
    uses_substitutions = True
    title = 'Substitutions'
    primary_label = 'Play'
    statistics_phase = 'stop'
    edit_message = 'Confirming the substitution…'
    play_message = 'Continuing the match…'

    def __init__(self, pitch, waiting):
        self.minute = waiting['event']['minute']
        self.tactics_editor = None
        self._show_managed_first = True
        super().__init__(pitch, waiting)

    def build_review(self):
        body = self.body = Cells(90, theme.ROWS - self.KEY_ROWS, 'substitutionBench')
        body.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        body.setStyleSheet('#substitutionBench { background: #0b111c; }')
        self.body_layout.addWidget(body, 1)
        body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        heading = CornerBlock.COLS + 1
        body.text(f'Substitutions · {self.minute}′', 'h1', heading, 0, 28)
        self.budget = body.text('', 'value', heading + 28, 0, 28)
        self.score = body.text('', 'h1', heading, 1, 42)
        self.team = body.text('', 'sub', heading, 2, 42)
        self.status = CellPara('', 'value')
        body.put(self.status, heading, 3, 55 - heading, 2)
        self.team_button = ReviewButton('Switch team')
        self.team_button.clicked.connect(self.switch_team)
        body.put(self.team_button, 55, 1, 14, 2)
        self.stats_button = ReviewButton('Statistics')
        self.stats_button.clicked.connect(self.show_statistics)
        body.put(self.stats_button, 55, 3, 14, 2)

        self.card = GridCard(segmented_bars=True, bar_colours=("#66c4cb", "#263245"))
        body.put(self.card, 0, CornerBlock.ROWS, self.card.COLS, self.card.ROWS)
        self.card.hide()
        self.player = self.card.name
        self.name_line = self.card.name_line
        self.empty_player = FittedCellLabel('Vacant place', 'sub')
        body.put(self.empty_player, 0, CornerBlock.ROWS, 35)
        self.empty_player.hide()

        self.roster = BenchStrip(20, count=20 + self._extra_count, section_headers=True)
        self.roster.legend.setText('I injured · * marked')
        self.roster.legend.setToolTip('I injured · * selected to come off')
        self.roster.legend.setAccessibleName(self.roster.legend.toolTip())
        self.roster.chosen.connect(self.select_player)
        body.put(self.roster, 70, 0, 20, body.rows)
        self.roster.hide()

    def build_controls(self):
        row = CornerBlock.ROWS + self.card.ROWS
        self.substitute = self.add_action('Substitute', 0, row, 12, Qt.Key.Key_X, self.substitution,
                                          accent=theme.HEADING)
        self.tactics_button = self.add_action('Team tactics', 13, row, 13, Qt.Key.Key_G, self.open_tactics)
        self.own_tactics = self.add_action('Own tactics', 27, row, 12, Qt.Key.Key_T, self.open_own_tactics)
        self.next_position = self.add_action('Position', 40, row, 9, Qt.Key.Key_R,
                                             lambda: self.change_position(club=False))
        self.club_position = self.add_action('Club pos.', 50, row, 10, Qt.Key.Key_C,
                                             lambda: self.change_position(club=True))
        self.play_button = self.add_action('Play', 61, row, 8, Qt.Key.Key_Space, self.exit_review,
                                           accent=theme.VALUE)
        self.key_bar.setStyleSheet(f'#keyLabel {{ color: {theme.TEXT_NORMAL}; }}')
        self.enter_text.reserve = len('Substitute')
        for binding in self.bindings:
            if binding.keys in ((Qt.Key.Key_X,), (Qt.Key.Key_G,)):
                binding.shown = False
        self._refresh_bar()

    def refresh_controls(self):
        super().refresh_controls()
        player = self.players[self.row]
        data = self.snapshot.snapshot.data
        managed = self.snapshot.sides[self.side] == self.snapshot.managed_country
        self.tactics_button.setEnabled(managed and data['substitutions_now'] is True)
        self.play_button.setEnabled(True)
        starter = self.row < 11
        can_substitute = self.substitute.isEnabled() and bool(player) and (starter or self.outgoing is not None)
        self.substitute.setEnabled(can_substitute)
        label = 'Take off' if starter else 'Bring on'
        self.substitute.setText(label)
        self.set_enter(label if can_substitute else '', self.substitution)

    def show_player(self):
        word = self.players[self.row]
        self.card.setVisible(bool(word))
        self.empty_player.setVisible(not word)
        if word:
            self.card.set_card(player_card(self.state, word, self.data))

    def show_roster(self, heading):
        managed = self.snapshot.sides[self.side] == self.snapshot.managed_country
        injured_words = self.snapshot.snapshot.data.get('injured', ()) if managed else ()
        injured = tuple(i for i, word in enumerate(self.players)
                        if word and (word in injured_words or readiness(self.state.players[word]) == 'injured'))
        marked = {self.players.index(self.outgoing): '*'} if self.outgoing in self.players else {}
        self.roster.show_rows(heading, self.roster_rows(), self.row, injured=injured, marks=marked)
        self.roster.show()

    def substitution(self):
        previous = self.outgoing
        super().substitution()
        if self.outgoing != previous and self.phase == 'ready':
            self.show_roster(self.names[self.side])

    def new_name(self):
        super().new_name()
        if self.editing:
            self.card.facts.hide()

    def close_name(self, *, restore=False):
        super().close_name(restore=restore)
        self.card.facts.show()
        if restore and self.phase == 'ready':
            self.refresh_controls()

    def open_tactics(self):
        if self.available() and self.tactics_button.isEnabled():
            self.tactics_editor = NativePauseTacticsScreen(self, back='substitutions')
            return self.window_.push(self.tactics_editor)

    def apply_tactic(self, editor, element, desired):
        if editor is self.tactics_editor and self.apply_edit({'tactics': {element: desired}}):
            return
        editor.reject(self.status.text() or 'The current bench can no longer edit team tactics.')

    def show_view(self, view):
        if self._show_managed_first:
            self.side = view.sides.index(view.managed_country)
            self._show_managed_first = False
        super().show_view(view)
        if self.tactics_editor is not None and self.tactics_editor.pending:
            self.tactics_editor.accept_view(self.status.text())
        if not self.status.text():
            swap = next((event['data'] for event in reversed(self.driver.events_since(self._edit_cursor))
                         if event['kind'] == 'substitution' and event['data']['team'] == self.side), None)
            if swap is None:
                self.status.setText('Choose a starter to take off, then select a reserve.')
            else:
                incoming = self.data.player_names[swap['on']]
                outgoing = self.data.player_names[swap['off']]
                self.status.setText(f'On: {incoming}     Off: {outgoing}')

    def retry(self, message):
        super().retry(message)
        if self.tactics_editor is not None and self.tactics_editor.pending:
            self.tactics_editor.reject(self.status.text())

    def failed(self, message):
        super().failed(message)
        if self.tactics_editor is not None and self.tactics_editor.pending:
            self.tactics_editor.reject(message)

    def submit(self, answer):
        self.driver.answer_substitution(self.decision, answer)


class NativeExtraTimeScreen(NativeTacticStopScreen):
    GRID = True
    statistics_phase = 'extra'
    edit_message = 'Confirming the extra-time tactic…'
    play_message = 'Continuing to the next period…'

    def __init__(self, pitch, waiting):
        from goal2.game.half_time_edit import extra_time_half
        half = extra_time_half(waiting['event']['data'])
        self.title, self.primary_label = (
            ('Extra time', 'Play extra time') if half == 1
            else ('Extra-time half-time', 'Play second half of extra time')
        )
        super().__init__(pitch, waiting)

    def tactics_available(self, data):
        return True  # [confirmed: #679/#680] Neither half needs a legal substitution.

    def submit(self, answer):
        self.driver.answer_extra_time(self.decision, answer)
