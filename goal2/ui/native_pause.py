"""[designed: T170al/T170ap, T368] Requests and tactics at a verified native pause."""

from types import SimpleNamespace

from PySide6.QtCore import Qt

from goal2.ui.native_half_time import NativeBenchStopScreen
from goal2.ui.s10_team_tactics import TeamTacticsScreen
from goal2.ui.s19_bench import REQUEST, REQUESTED, BenchAnswer


class NativePauseTacticsScreen(TeamTacticsScreen):
    GRID = True

    def __init__(self, pause, *, back='pause'):
        self.pause = pause
        model = SimpleNamespace(state=pause.state, goaldat=pause.data)
        answer = BenchAnswer.from_stopped_view(model, pause.snapshot, minute=pause.minute, score=pause._score)
        super().__init__(pause.window_, model, answer=answer,
                         apply=pause.apply_tactic, back=back)

    def change(self):
        pause = self.pause
        if (pause.phase == 'ready' and pause.driver.stopped_view is pause.snapshot
                and self.window_.current() is self):
            return super().change()

    def accept_view(self, message):
        pause = self.pause
        self.model.state = pause.state
        answer = BenchAnswer.from_stopped_view(self.model, pause.snapshot, minute=pause.minute, score=pause._score)
        if message:
            self.answer = answer
            self.reject(message)
        else:
            self.applied(answer, {})

    def reject(self, message):
        self.pending = False
        self.changed = None
        self._requested = None
        self.message = message
        self.refresh()


class NativePauseScreen(NativeBenchStopScreen):
    """[designed: S19, #599] Request a substitution on the approved bench at a verified pause."""

    GRID = True
    title = 'Match paused'
    statistics_phase = 'pause'
    menu_phase = 'pause'
    time_label = 'during play'
    uses_substitutions = False
    team_tactics_key = None
    edit_message = 'Applying the bench change…'

    def __init__(self, pitch, waiting):
        self._desired = None
        super().__init__(pitch, waiting)

    def build_review(self):
        self.build_bench(self.toggle_request)
        self.request_button.hide()

    def build_controls(self):
        super().build_controls()
        self.bind((Qt.Key.Key_X,), 'Request or cancel substitution', self.toggle_request, shown=False)
        self.own_tactics = self.bench_action('his tactics', None, self.open_own_tactics)
        self.bind((Qt.Key.Key_T,), 'his tactics', self.open_bench_player_tactics)
        # [T405, #1223; confirmed: opengoal2 98663526, `select_team_screen` 0791:E44F, `'R', 'C': if tactics_locked = 0`] A position changes at any
        # pause, with or without a substitution due.
        self.next_position = self.bench_action('next position', Qt.Key.Key_R, lambda: self.change_position(club=False))
        self.bind((), 'previous position', None, captions=('Shift+R',))
        self.club_position = self.bench_action('club position', Qt.Key.Key_C, lambda: self.change_position(club=True))
        self.arrange_keys()

    def select_player(self, row):
        super().select_player(row)
        if self.available():
            self.refresh_controls()

    def set_navigation(self, enabled):
        super().set_navigation(enabled)
        self.request_button.setEnabled(False)

    def tactics_available(self, data):
        return True   # [confirmed: #679/#680] Team tactics are legal at an ordinary pause.

    def refresh_controls(self):
        super().refresh_controls()
        data = self.snapshot.snapshot.data
        requested = data.get('request_substitution')
        can_request = type(requested) is bool and data.get('substitutions_now') is False
        managed = self.snapshot.sides[self.side] == self.snapshot.managed_country
        word = self.players[self.row]
        self.own_tactics.setEnabled(managed and data['substitutions_now'] is False
                                    and bool(word) and word in self.snapshot.squad)
        own = self.own_tactics.isEnabled()
        record = self.snapshot.record(word)
        self.next_position.setEnabled(own and record[6] < 14)
        self.club_position.setEnabled(own and record[7] < 14)
        self.request_button.setVisible(can_request and managed)
        self.request_button.setEnabled(can_request and managed)
        label = 'Cancel request' if requested else 'Request substitution'
        self.request_button.setText(label)
        if can_request and managed:
            self.mode_label.setText(REQUESTED if requested else REQUEST)
            self.set_enter(label, self.toggle_request)
        else:
            self.mode_label.setText('SUBSTITUTIONS ONLY AT STOPPAGES')

    def show_view(self, view):
        super().show_view(view)
        requested = view.snapshot.data.get('request_substitution')
        if self._desired is not None and requested is not self._desired:
            self.status.setText('The substitution request state did not change.')
        elif requested is True:
            self.status.setText('Substitution requested. Choose Play to wait for the next legal opportunity.')
        elif self._desired is False:
            self.status.setText('Substitution request cancelled. Space resumes play.')
        self._desired = None

    def toggle_request(self):
        if self.available() and self.request_button.isEnabled():
            desired = not self.snapshot.snapshot.data['request_substitution']
            if self.apply_edit({'request_substitution': desired}):
                self._desired = desired
                self.status.setText('Confirming substitution request…')

    def retry(self, message):
        self._desired = None
        super().retry(message)

    def submit(self, answer):
        self.driver.answer_pause(self.decision, answer)
