"""[designed: T170am/#848] Present the verified retained substitution notice."""

from types import SimpleNamespace

from PySide6.QtCore import Qt

from goal2.game.memory_names import overlay
from goal2.ui.s18_stop import substitution_text


class NativeOpportunityFlow:
    def __init__(self, pitch, decision):
        self.pitch = pitch
        self.driver = pitch.controller.driver
        self.decision = decision
        self.enter_before = pitch.enter_action
        self.request_read()

    def request_read(self):
        controller = self.pitch.controller
        if controller.note == self.driver.message:
            controller.note = ''
        self.driver.request_view()
        self.phase = 'reading'
        self.pitch.set_enter('', lambda: None)

    def update(self):
        if self.driver.pending:
            return False
        if self.phase == 'answering':
            if self.driver.waiting is None:
                self.pitch.controller.offer_answered()
                self.pitch.set_enter(*self.enter_before)
                return True
            self.retry()
        elif self.phase == 'reading':
            view = self.driver.stopped_view
            if view is None:
                self.retry()
            elif view.snapshot.decision != self.decision:
                raise ValueError('The substitution prompt lost its verified decision.')
            elif self.pitch.window_.current() is self.pitch and not self.pitch.controller.commentary_paused:
                if self.pitch.controller.passes_offer(view.snapshot.data):
                    self.respond(None)   # [T388] R came while the offer was being read
                else:
                    self.show(view)
        return False

    def show(self, view):
        model = self.pitch.model
        data = view.snapshot.data
        state = view.display_state(model.state)
        facade = SimpleNamespace(state=state, goaldat=overlay(model.goaldat, state.mem, explicit=self.driver.name_intent))   # [designed: T352, #1133] names of the match
        detail = substitution_text(facade, SimpleNamespace(data=data))
        self.pitch.stop_box.show_opportunity(data, self.respond, detail=detail)
        self.phase = 'open'
        self.pitch.set_enter('Open the bench', lambda: self.pitch.answer_stop_box(Qt.Key.Key_Return))
        self.pitch.refresh()

    def respond(self, key):
        # [designed: #636] Esc is an accepting UI key. The deadline sends no key.
        answer = {'opportunity': 'timeout' if key is None else 'accept'}
        self.driver.answer_choice(self.decision, answer)
        self.phase = 'answering'
        self.pitch.set_enter('', lambda: None)

    def quick(self):
        """[designed: #1202; T388] R at the offer: it is passed. A missing goalkeeper's stays open: R waits for the bench it opens."""
        if self.phase not in ('open', 'retry'):
            return   # being read or answered: `update` passes it, or shows the player's own request once
        self.pitch.controller.offer_answered()   # the player has seen this one
        if self.phase == 'retry':
            self.request_read()
        elif self.pitch.controller.passes_offer(self.driver.stopped_view.snapshot.data):
            self.pitch.stop_box.answer(None)

    def retry(self):
        self.phase = 'retry'
        self.pitch.set_enter('Retry substitution prompt', self.request_read)
