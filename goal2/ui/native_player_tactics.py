"""[designed: T170ar/T170as] S09 backed by one verified retained bench."""

from types import SimpleNamespace

from PySide6.QtCore import Qt

from goal2.game import roles
from goal2.ui.s09_player_tactics import LINES, MARK, PlayerTacticsScreen
from goal2.ui.s19_bench import BenchAnswer
from goal2.ui.squad_card import full_name


class NativePlayerTacticsScreen(PlayerTacticsScreen):
    GRID = True
    in_match = True   # [T380] a stopped match's player: selected or on the bench

    def __init__(self, parent, word):
        self.parent_bench = parent
        self.pending = False
        self.message = ''
        self.goal = None
        self.current_mark = parent.snapshot.marking_word(word)
        self.paused = parent.snapshot.snapshot.data['context'] == 'pause'
        country_name = parent.data.country_names[parent.snapshot.managed_country]
        model = SimpleNamespace(state=parent.state, goaldat=parent.data,
                                view=lambda: {'country_name': country_name})
        super().__init__(parent.window_, model, word, self.bench_answer(model),
                         allow_marking=bool(parent.snapshot.marking_targets(word)))

    def bench_answer(self, model):
        parent = self.parent_bench
        return BenchAnswer.from_stopped_view(model, parent.snapshot, minute=parent.minute, score=parent._score)

    def refresh(self):
        super().refresh()
        self.navigation_hint.setVisible(not self.pending)
        if self.marks:
            role = ''
            if 0 < self.current_mark < len(self.model.state.players):
                current = full_name(self.model, self.current_mark)
                position = self.model.state.players[self.current_mark][6]
                names = roles.names(self.model.state)
                if position < len(names):
                    role = names[position]
                if self.paused and self.bench.record(self.word)[16] & 0x40:
                    current += ' P'
            else:
                # S09's mark line keeps the name alone; the card beside it carries the role code (BenchAnswer.card).
                current = self.bench.card(self.word, with_code=False)['mark']
            self.rows[len(LINES)].set((MARK, current or 'Team default'))
            self.mark_role.setText(role)
        self.explain.setText(self.message or 'One tactic is confirmed at a time. Play stays on the bench.')

    def alter(self):
        parent = self.parent_bench
        if (self.pending or parent.phase != 'ready' or parent.driver.stopped_view is not parent.snapshot
                or self.window_.current() is not self):
            return
        element = self.line + 1
        if element > len(LINES):
            targets = parent.snapshot.marking_targets(self.word)
            if not targets:
                return
            inherited = self.paused and not parent.snapshot.record(self.word)[16] & 0x40
            index = targets.index(self.current_mark) if not inherited and self.current_mark in targets else -1
            value = targets[(index + 1) % len(targets)]
            if inherited or self.current_mark != value:
                self.submit(element, value, {'marking': {self.word: value}})
            return
        byte = parent.snapshot.record(self.word)[15]
        personal = bool(byte & (1 << (element + 3)))
        value = (None if byte & (1 << (element - 1)) else True) if personal else False
        self.submit(element, value, {'own_tactics': {self.word: {element: value}}})

    def submit(self, element, value, edit):
        parent = self.parent_bench
        if parent.apply_edit(edit):
            parent._edited_player = self.word
            self.pending = True
            self.goal = (element, value)
            self.message = 'Confirming the player tactic…'
        else:
            self.message = parent.status.text()
        self.refresh()

    def acknowledge(self, message):
        self.model.state = self.parent_bench.state
        self.current_mark = self.parent_bench.snapshot.marking_word(self.word)
        self.bench = self.bench_answer(self.model)
        element, wanted = self.goal
        if element > len(LINES):
            protected = self.parent_bench.snapshot.record(self.word)[16] & 0x40
            actual = self.current_mark if protected or not self.paused else None
        else:
            byte = self.bench.record(self.word)[15]
            actual = bool(byte & (1 << (element - 1))) if byte & (1 << (element + 3)) else None
        if not message and actual != wanted:
            message = 'The game kept the current tactic.'
        self.rejected(message or 'Tactic confirmed. The match is still stopped.')

    def rejected(self, message):
        self.pending = False
        self.goal = None
        self.message = message
        self.refresh()

    def choose(self, index):
        if not self.pending:
            return super().choose(index)

    def escape(self):
        if not self.pending:
            return super().escape()

    def handle_key(self, key):
        if self.pending and key != Qt.Key.Key_F1:
            return True
        return super().handle_key(key)
