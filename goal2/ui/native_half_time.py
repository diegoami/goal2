"""[designed: T170aj/T170an] Immediate guarded edits at a retained bench stop."""

from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction

from goal2.game.country_card import PLAYER_DEFAULTS, TEAM_TACTICS, card
from goal2.game.player_card import card as player_card, readiness
from goal2.ui import theme
from goal2.ui.native_review import NativeReviewScreen, ReviewButton
from goal2.ui.pitch import HOME
from goal2.ui.s15_match_menu import MenuScreen
from goal2.ui.s19_bench import (MAKE_NOW, MAKE_NOW_GREEN, NO_MORE, UNLIMITED, VIEW,
                               BenchAnswer, build_bench_layout)
from goal2.ui.squad_card import colour, last_on_the_bar


def stopped_card(state, data, view, word):
    """[confirmed: goal2-archaeology static/goal-exe/named/seg_1771_03.c, 1771:42BC; mark-named-opponent.png] A player's card at a
    verified stop, with the man he marks by name: one routine draws it on every page of the original. [T388] It was the bench's alone;
    the taker's page said *Protect zone P* for a named man."""
    player = player_card(state, word, data, in_match=True)   # [T380]
    if word in view.squad and view.record(word)[6] >= 2:
        target = view.marking_word(word)
        if 0 < target < len(data.player_names):
            protected = ' P' if view.record(word)[16] & 0x40 else ''
            # [designed: owner playtest, 2026-12-20] the marked opponent's role code in brackets, as the squad
            # strip prints it (roles.role), with the name the card already showed.
            from goal2.game import roles
            code = roles.role(state, view.record(target)[6])[0]
            role = f' ({code})' if code != '?' else ''
            player['mark'] = f'{data.player_initials[target]} {data.player_names[target]}{role}{protected}'
    return player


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

    def add_action(self, label, col, row, width, key, action):
        button = ReviewButton(label)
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
        from goal2.ui.s08_squad import shift_held

        step = -1 if shift_held(self.window_) else 1
        target = record[7] if club else (record[6] + step) % 14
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


class NativeBenchStopScreen(NativeEditableStopScreen):
    """[designed: #1139] The approved S19 layout for a verified native stop."""

    GRID = True
    shows_title_bar = False
    escape_text = 'match menu'
    uses_substitutions = True
    title = 'Substitutions'
    primary_label = 'Play'
    statistics_phase = 'stop'
    menu_phase = 'stop'
    time_label = 'match stopped'
    opportunity_label = 'SUBSTITUTION OPPORTUNITY'
    team_tactics_key = Qt.Key.Key_G
    edit_message = 'Confirming the substitution…'
    play_message = 'Continuing the match…'

    def __init__(self, pitch, waiting):
        self.minute = waiting['event']['minute']
        self.tactics_editor = None
        self._tactic_refusal = ''
        self._show_managed_first = True
        self._last_swap = None
        self.incoming = None
        super().__init__(pitch, waiting)

    def build_review(self):
        self.build_bench()

    def build_bench(self, request=None):
        build_bench_layout(self, 20 + self._extra_count, self.select_player, request)
        self.body, self.roster, self.status = self.area, self.strip, self.note
        self.player, self.name_line = self.card.name, self.card.name_line
        self.budget = self.counter
        self.card.hide()
        self.roster.hide()

    def build_controls(self):
        if self.uses_substitutions:
            self.substitute = self.bench_action('Substitute', Qt.Key.Key_X, self.substitution, shown=False)
            self.own_tactics = self.bench_action('his tactics', None, self.open_own_tactics)
            self.bind((Qt.Key.Key_T,), 'his tactics', self.open_bench_player_tactics)
            self.next_position = self.bench_action('next position', Qt.Key.Key_R,
                                                   lambda: self.change_position(club=False))
            self.club_position = self.bench_action('club position', Qt.Key.Key_C,
                                                   lambda: self.change_position(club=True))
        self.tactics_button = self.bench_action('Team tactics', self.team_tactics_key, self.open_tactics, shown=False)
        self.bench_action('Play', Qt.Key.Key_Space, self.exit_review)
        if self.uses_substitutions:
            self.bind((), 'previous position', None, captions=('Shift+R',))
        for binding in self.bindings:
            if binding.keys in ((Qt.Key.Key_Left, Qt.Key.Key_Right), (Qt.Key.Key_Up,),
                                (Qt.Key.Key_Down,), (Qt.Key.Key_S,)):
                binding.shown = False
        self.bind((), 'player', None, captions=('↑', '↓'))
        self.enter_bar = self.bind((), '', self.press_enter, captions=('Enter',))
        self.enter_bar.new_row = True
        last_on_the_bar(self, self.escape_text)

    def bench_action(self, label, key, handler, *, shown=True):
        action = QAction(label, self)
        action.triggered.connect(lambda _checked: handler())
        self.controls.append(action)
        if key is not None:
            self.bind((key,), label, action.trigger, shown=shown)
        return action

    def set_navigation(self, enabled):
        self.roster.setEnabled(enabled)
        for action in self.controls:
            action.setEnabled(enabled)

    def _refresh_hint(self):
        # [designed: #862/T241] The Enter prompt lives on the key line, using the same binding as S19.
        self.enter_hint.hide()
        bar = getattr(self, 'enter_bar', None)
        if bar is not None:
            bar.label.reserve = len('Take off this player')
            caption = self.enter_hint_text()
            if bar.text != caption:
                bar.text = caption
                bar.label.setText(caption)
                bar.label.updateGeometry()
                bar.label.parentWidget().layout().invalidate()
                self.key_layout.invalidate()
                self.key_layout.activate()

    def show_score(self, view):
        other = 1 - HOME
        left, right = self._score[HOME], self._score[other]
        self.context.setText(f'{self.time_label} · {self.names[HOME]} {left}-{right} {self.names[other]} · {self.minute}′')

    def show_team_heading(self, team):
        self.context.setToolTip(f"{team['name']} · formation {team['formation']}")

    def refresh_controls(self):
        super().refresh_controls()
        player = self.players[self.row]
        data = self.snapshot.snapshot.data
        managed = self.snapshot.sides[self.side] == self.snapshot.managed_country
        self.tactics_button.setEnabled(managed and self.tactics_available(data))
        left = data['substitutions_left']
        legal = self.uses_substitutions and data['substitutions_now'] is True
        mode = 'SUBSTITUTION CONFIRMED' if self._last_swap else self.opportunity_label if legal else VIEW
        self.mode_label.setText(mode)
        colour(self.mode_label, MAKE_NOW_GREEN if managed and legal and left and not self._last_swap else theme.VALUE)
        friendly = self.pitch.controller.pending.kind == 1 and getattr(self.driver.owner, 'owner_substitutions', False)
        self.budget.setText(NO_MORE if not left else UNLIMITED if friendly or left == 255 else f'substitutions left {left}')
        if not self.uses_substitutions:
            self.set_enter('', self.exit_review)
            return
        starter = self.row < 11
        can_substitute = self.substitute.isEnabled() and bool(player)
        self.substitute.setEnabled(can_substitute)
        label = 'Take off this player' if starter else 'Put on this player'
        if player in (self.outgoing, self.incoming):
            label = 'Unmark this player'
        self.set_enter(label if can_substitute else '', self.substitution)

    def tactics_available(self, data):
        return data['substitutions_now'] is True

    def open_bench_player_tactics(self):
        if self.available():
            if self.own_tactics.isEnabled():
                return self.own_tactics.trigger()
            self.status.setText('Choose a player in your current twenty to change individual tactics.')

    def show_player(self):
        word = self.players[self.row]
        self.card.setVisible(bool(word))
        if word:
            self.card.set_card(stopped_card(self.state, self.data, self.snapshot, word))

    def show_roster(self, heading):
        managed = self.snapshot.sides[self.side] == self.snapshot.managed_country
        injured_words = self.snapshot.snapshot.data.get('injured', ()) if managed else ()
        injured = tuple(i for i, word in enumerate(self.players)
                        if word and (word in injured_words or readiness(self.state.players[word]) == 'injured'))
        marks = {}
        if managed:
            if self._last_swap:
                marks = {i: '^' if word == self._last_swap['on'] else 'v'
                         for i, word in enumerate(self.players)
                         if word in (self._last_swap['on'], self._last_swap['off'])}
            selected = self.outgoing or self.incoming
            if selected in self.players:
                marks[self.players.index(selected)] = '*'
        rows = [(code, line, f'{self.data.player_initials[word]} {label}' if word else label)
                for word, (code, line, label) in zip(self.players, self.roster_rows())]
        self.roster.show_rows(heading, rows, self.row, injured=injured, marks=marks)
        self.roster.show()

    def switch_team(self):
        if self.available():
            self.incoming = None
        super().switch_team()

    def substitution(self):
        if not self.uses_substitutions or not self.available() or not self.substitute.isEnabled():
            return
        word = self.players[self.row]
        if word in (self.outgoing, self.incoming):
            self.outgoing = self.incoming = None
            self.status.setText('Select both players to make the substitution here, before Play.')
        elif self.row < 11:
            if self.incoming is not None:
                return self.apply_edit({'substitutions': [[word, self.incoming]]})
            self.outgoing = word
            self.status.setText('Select an available bench player and make the substitution.')
        else:
            if self.outgoing is not None:
                return self.apply_edit({'substitutions': [[self.outgoing, word]]})
            self.incoming = word
            self.status.setText('Select a starter to take off.')
        self.refresh_controls()
        self.show_roster(self.names[self.side])

    def new_name(self):
        super().new_name()
        if self.editing:
            self.card.facts.hide()
            self.enter_bar.text = 'Give this name'
            self.enter_bar.label.setText(self.enter_bar.text)

    def close_name(self, *, restore=False):
        super().close_name(restore=restore)
        self.card.facts.show()
        if restore and self.phase == 'ready':
            self.refresh_controls()

    def escape(self):
        if self.available():
            if self.snapshot.sides[self.side] != self.snapshot.managed_country:
                self.switch_team()
            menu = MenuScreen(self.window_, _SubstitutionMenuDay(self), self.menu_phase, score=self._score)
            return self.window_.push(menu)

    def open_tactics(self, back='substitutions'):
        from goal2.ui.native_pause import NativePauseTacticsScreen

        if self.tactics_button.isEnabled() and (self.available() or back == 'match menu'):
            self.tactics_editor = NativePauseTacticsScreen(self, back=back)
            return self.window_.push(self.tactics_editor)

    def apply_tactic(self, editor, element, desired):
        if editor is self.tactics_editor and self.apply_edit({'tactics': {element: desired}}):
            return
        editor.reject(self.status.text() or 'The current bench can no longer edit team tactics.')

    def show_view(self, view):
        self.incoming = None
        managed_side = view.sides.index(view.managed_country)
        if self._show_managed_first:
            self.side = managed_side
            self._show_managed_first = False
        swap = next((event['data'] for event in reversed(self.driver.events_since(self._edit_cursor))
                     if event['kind'] == 'substitution' and event['data']['team'] == managed_side), None)
        if swap:
            self._last_swap = swap
        super().show_view(view)
        if self.tactics_editor is not None and self.tactics_editor.pending:
            self.tactics_editor.accept_view(self._tactic_refusal or self.status.text())
            self._tactic_refusal = ''
        if not self.status.text():
            if self._last_swap is None:
                if self.uses_substitutions and view.snapshot.data['substitutions_now']:
                    self.status.setText('Select both players to make the substitution here, before Play.')
                else:
                    self.status.setText('Esc: team tactics or Play from the match menu.')
            else:
                incoming = self.data.player_names[self._last_swap['on']]
                outgoing = self.data.player_names[self._last_swap['off']]
                self.status.setText(f'{incoming} on for {outgoing} off.')

    def update_review(self):
        if self.tactics_editor not in self.window_.stack:
            self.tactics_editor = None
        if (self.phase == 'editing' and not self.driver.pending and self.waiting_here()
                and self.tactics_editor is not None and self.tactics_editor.pending):
            self._tactic_refusal = self.driver.message
            self.request_read()
        return super().update_review()

    def retry(self, message):
        super().retry(message)
        if self.tactics_editor is not None and self.tactics_editor.pending:
            self.tactics_editor.reject(self.status.text())

    def failed(self, message):
        super().failed(message)
        if self.tactics_editor is not None and self.tactics_editor.pending:
            self.tactics_editor.reject(message)

class NativeSubstitutionScreen(NativeBenchStopScreen):
    GRID = True
    def submit(self, answer):
        self.driver.answer_substitution(self.decision, answer)


class _SubstitutionMenuDay:
    """[designed: #1139] Let S15 open over the same stopped decision held by S19."""

    def __init__(self, screen):
        self.screen = screen
        controller = screen.pitch.controller
        side_a, side_b = screen.snapshot.sides
        self.fixture = SimpleNamespace(side_a=side_a, side_b=side_b)
        self.kind_name = controller.display.kind
        self.model = SimpleNamespace(state=screen.state, goaldat=screen.data, held_prematch=True,
                                     home=lambda fixture: fixture.side_b, prematch_kits=lambda _: controller.kits)

    @property
    def bench(self):
        screen = self.screen
        view = screen.snapshot
        if view is None:
            return None
        self.model.state, self.model.goaldat = screen.state, screen.data
        return BenchAnswer.from_stopped_view(self.model, view, minute=screen.minute, score=screen._score)

    @property
    def replay_auto(self):
        return self.screen.pitch.replay_auto

    def set_replay_auto(self, enabled):
        from goal2.ui.match_day import SETTINGS, store_action_replay
        self.screen.pitch.replay_auto = bool(enabled)
        store_action_replay(self.screen.window_.target.root / SETTINGS, bool(enabled))   # [T385] as the pre-match menu does

    def open_bench(self):
        return self.screen.window_.pop()

    def open_team_tactics(self):
        return self.screen.open_tactics(back='match menu')

    def open_tournament(self):
        from goal2.core.views import display_player_names
        from goal2.desktop.core_names import resolver_for
        from goal2.desktop.native_tournament import read_image
        from goal2.engine.original_match.image import Image
        from goal2.ui.native_tournament import NativeTournamentScreen

        screen = self.screen
        image = Image.from_memory_component(screen.state.mem)
        names = resolver_for(image, screen.window_.target.goal_dat, screen.driver.name_intent)
        with display_player_names(names):
            tournament = read_image(image)
        return screen.window_.push(NativeTournamentScreen(screen.window_, tournament))

    def show_stats(self, _menu):
        return self.screen._open_board()

    def play(self, _menu):
        self.open_bench()
        return self.screen.exit_review()


class NativeTacticStopScreen(NativeBenchStopScreen):
    """[designed: S19, T170aj/T170ao] Use the approved bench at intervals, with Team tactics in S15."""

    GRID = True
    team_tactics_key = None
    next_tactic_key = Qt.Key.Key_Y

    def __init__(self, pitch, waiting):
        self.element = 1
        super().__init__(pitch, waiting)

    def build_controls(self):
        super().build_controls()
        self.next_button = self.bench_action('Next tactic', self.next_tactic_key, self.next_tactic, shown=False)
        self.toggle_button = self.bench_action('Toggle tactic', Qt.Key.Key_G, self.toggle_tactic, shown=False)

    def refresh_controls(self):
        super().refresh_controls()
        legal = self.tactics_button.isEnabled()
        self.next_button.setEnabled(legal)
        self.toggle_button.setEnabled(legal)

    def next_tactic(self):
        if self.available() and self.next_button.isEnabled():
            self.element = self.element % 8 + 1
            team = card(self.state, self.snapshot.managed_country, self.data)
            names = {element: name for name, element in PLAYER_DEFAULTS + TEAM_TACTICS}
            name = names[self.element]
            self.status.setText(f"{name.capitalize()}: {dict(team['player_defaults'] + team['team_tactics'])[name]}")

    def toggle_tactic(self):
        if self.available() and self.toggle_button.isEnabled():
            mask = 1 << (self.element - 1)
            self.apply_edit({'tactics': {self.element: not bool(self.snapshot.snapshot.data['tactics'] & mask)}})


class NativeHalfTimeScreen(NativeTacticStopScreen):
    GRID = True
    _interval_shown = False
    title = 'Half-time'
    primary_label = 'Play second half'
    statistics_phase = 'half'
    menu_phase = 'half'
    time_label = 'half time'
    opportunity_label = MAKE_NOW
    edit_message = 'Applying half-time change…'
    play_message = 'Starting the second half…'

    def _offer_summary(self):
        """[T379; confirmed: T156-R1 steps 118-124] At half time the original shows the board first; a key gives the match
        menu, whose *players* opens this bench: the menu opens with the board over it. [T386, #1193] Once, at the first moment
        this screen is the one shown with its view read: help or another window over the first view only delays it."""
        super()._offer_summary()
        if not self._interval_shown and self.available():
            self._interval_shown = True
            self.escape()
            self._open_board()

    def submit(self, answer):
        self.driver.answer_half_time(answer)


class NativeExtraTimeScreen(NativeTacticStopScreen):
    uses_substitutions = False
    next_tactic_key = Qt.Key.Key_T
    menu_phase = 'extra'
    time_label = 'extra time'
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
