"""[designed: T170bd/T170bh/T170bk] Browse and edit players in the committed native squad and pool."""

from PySide6.QtCore import Qt, QTimer

from goal2.core.views import Memory, pool, squad
from goal2.desktop.native_player_cards import read_player_data
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.campaign_pool import fold
from goal2.game.native_assistant_job import NativeAssistantJob
from goal2.game.native_squad_job import NativeSquadJob
from goal2.ui.s08_squad import SquadScreen


_WAIT = {'position': 'Changing position…', 'pool_pick': 'Checking pool selection…',
         'roster_move': 'Moving players…'}
_REFUSALS = {'finals': 'Cannot alter squad during finals.', 'tour': 'Cannot alter squad whilst on tour.'}
_ACTIONS = {'position': 'player-position', 'roster_move': 'squad-move'}


def _row(source):
    return {'id': source['player'], 'role': source['code'], 'line': source['line'],
            'position': source['position']}


class _NativeSquadModel:
    """Detached original records for the existing player-card decoder."""

    def __init__(self, campaign):
        state, _ = campaign.committed_snapshot()
        image = Image.from_state(state, engine_tables.load())
        memory = Memory(image)
        managed, = image.managed_countries()
        if memory.manager_country(0x80 + memory.game(1)) != managed:
            raise ValueError('The current manager differs from the saved country.')
        roster = squad(memory, managed)
        words = tuple(row['player'] for row in roster)
        self.state, self.goaldat = read_player_data(image, managed, words)
        self._country_name = memory.country_name(managed)
        self._squad = tuple(roster)
        # [designed: T334] The 22-place overlay beside the engine state, in the shape S08's size control reads.
        self.campaign = campaign
        self.state.campaign = campaign
        self.state.squad_capacity = campaign.squad_capacity
        # [confirmed: F011, Core pool reader] Read the manager's actual A927 list.
        self._pool = tuple(row for row in pool(image)['rows'] if row['player'])
        if any(not 1 <= row['player'] < len(self.state.players) for row in self._pool):
            raise ValueError('The native pool contains an invalid player.')

    def view(self):
        view = {'country_name': self._country_name, 'players': [_row(row) for row in self._squad]}
        if self.state.squad_capacity != 20:
            view['squad_slots'] = [row['player'] for row in self._squad] + list(self.campaign.extra_squad)
        return view

    def resize_squad(self, capacity):
        """[designed: T334] Twenty or twenty-two places; the places stay empty until a match plays them."""
        self.campaign.resize_squad(capacity)
        self.state.squad_capacity = self.campaign.squad_capacity

    def pool_view(self, *, query='', position=None):
        query = fold(query)
        return {'reserves': [_row(row) for row in self._pool
                             if (position is None or row['position'] == position)
                             and query in fold(self.goaldat.player_names[row['player']])]}


class NativeSquadScreen(SquadScreen):
    GRID = True  # [designed: T215] S08 keeps the same grid in the native read view.

    def __init__(self, window, owner):
        self.owner = owner
        self.squad_job = None
        self._prepared_assistant = None
        self.revision = owner.campaign.revision
        super().__init__(window, _NativeSquadModel(owner.campaign), back='desk')
        self.squad_timer = QTimer(self)
        self.squad_timer.setInterval(20)
        self.squad_timer.timeout.connect(self._poll_squad)
        for binding in self.bindings:
            if Qt.Key.Key_F2 in binding.keys:
                binding.shown = False
        self._refresh_bar()

    def refresh(self):
        super().refresh()
        self.note.setText(_WAIT[self.squad_job.operation] if self.squad_job is not None else self.message)
        if self.squad_job is not None:
            self.hint.hide()
            self.browse_hint.hide()

    def enter_hint_text(self):
        if self.searching:
            return super().enter_hint_text()
        if self.squad_job is not None or self._assistant_token is not None:
            return 'Please wait'
        return super().enter_hint_text() if self.enter_action and self.current() is not None else ''

    def _unavailable(self, *_):
        self.say('This squad action is unavailable.')

    new_name = _unavailable

    def assistant(self):
        # [confirmed: E031 C28–C29i] The recommendation starts on the squad pane.
        if not self._edit_ready() or not self.isVisible():
            return
        if self.side != 'squad':
            return self.say('Left: show your squad, then A for the assistant.')
        prepared = self._prepared_assistant
        prepared_page = (prepared is not None and prepared[0] is self.owner.campaign
                         and prepared[1] == self.revision)
        try:
            self._assistant_token = NativeAssistantJob(self.owner, self.revision, prepared_page=prepared_page)
        except (OSError, RuntimeError, ValueError) as exc:
            return self.say(str(exc))
        self.picked = None
        self.say(self.assistant_wait())
        self._assistant_timer.start()

    def _poll_assistant(self):
        job = self._assistant_token
        if job is None:
            return
        if self.window_.career is not self.owner:
            self.stop_assistant()
            return
        # [designed: T183j] Help can cover an offer or its terminal acknowledgement.
        if self.window_.current() is not self or not self.isVisible():
            return
        outcome = job.poll()
        if outcome is None:
            return
        self._assistant_timer.stop()
        self._assistant_token = None
        kind, reply = outcome
        if kind == 'committed':
            self.reload_committed()
            # [designed: T183l] Only a verified commit can prepare this page.
            self._prepared_assistant = self.owner.campaign, self.revision
            count = len(reply['selection']['recruited'])
            if count:
                return self.say(f"Recruited {count} player{'s' if count != 1 else ''}.\n"
                                'Review your twenty before playing.')
            return self.say('No stronger players found.\nYour twenty is ready to review.')
        if kind == 'refused':
            return self.say(_REFUSALS[reply['refusal']])
        if kind == 'cancelled':
            return self.say('Assistant selection cancelled.')
        self.reload_committed()
        self.say(reply)

    def stop_assistant(self, *, close=False):
        if self._assistant_token is not None:
            self._assistant_token.cancel()
        super().stop_assistant(close=close)

    def his_tactics(self):
        if self._edit_ready() and (word := self.current()) is not None:
            from goal2.ui.native_squad_tactics import NativeSquadTacticsScreen
            return self.window_.push(NativeSquadTacticsScreen(self.window_, self, word))

    def _edit_ready(self):
        if (self.squad_job is not None or self._assistant_token is not None
                or self.searching or self.window_.current() is not self
                or self.window_.career is not self.owner):
            return False
        if self.revision != self.owner.campaign.revision:
            self._stale()
            return False
        return True

    def press_move(self):
        if not self._edit_ready() or (word := self.current()) is None:
            return
        here = self.side, word
        if self.picked == here:
            self.picked = None
            return self.say('')
        if self.picked is None or self.picked[0] == self.side == 'pool':
            if self.side == 'pool':
                return self._submit('pool_pick', player=word)
            self.picked = here
            return self.say('')
        self._submit('roster_move', first=self.picked[1], second=word)

    def reposition(self, step):
        if step == 1:
            return self._edit_position('R')
        self.say('Use R for the next position.')

    def club_position(self):
        return self._edit_position('C')

    def _edit_position(self, key):
        if self._edit_ready() and (word := self.current()) is not None:
            self._submit('position', player=word, key=key)

    def _submit(self, operation, **selection):
        try:
            self.squad_job = NativeSquadJob(self.owner, self.owner.campaign.state, self.revision,
                                            operation, **selection)
        except (OSError, RuntimeError, ValueError) as exc:
            return self.say(str(exc))
        self.message = ''
        self.squad_timer.start()
        self.refresh()

    def _poll_squad(self):
        if self.window_.current() is not self:
            return
        if self.window_.career is not self.owner:
            self.cancel_squad_edit()
            return
        job = self.squad_job
        result = job.poll() if job is not None else None
        if result is None:
            return
        self.squad_timer.stop()
        self.squad_job = None
        kind, reply = result
        if kind != job.operation:
            error = reply.get('error') if reply is not None else None
            return self.say(error or 'The squad action was not completed.')
        campaign = self.owner.campaign
        if reply['revision'] != campaign.revision or reply['input_hash'] != campaign.canonical_hash:
            return self._stale()
        if (refusal := reply.get('refusal')) is not None:
            return self.say(_REFUSALS[refusal])
        if kind == 'pool_pick':
            # [confirmed: F031/DEA6] A pool-first Enter may mark only after the native gate.
            self.picked = 'pool', reply['player']
            return self.say('')
        try:
            campaign.publish_management(reply['state'], action=_ACTIONS[kind], revision=reply['revision'],
                                        input_hash=reply['input_hash'], output_hash=reply['output_hash'])
        except (RuntimeError, ValueError) as exc:
            self.picked = None
            self.reload_committed()
            return self.say(str(exc))
        if kind == 'roster_move':
            self.picked = None
        self.reload_committed()
        self.say('')

    def _stale(self):
        self.picked = None
        self.reload_committed()
        self.say('The squad action is stale. Check the current selection and try again.')

    def escape(self):
        if self.picked is not None:
            self.cancel_squad_edit()
            return self.say('')
        return super().escape()

    def reload_committed(self):
        # [designed: T170bh] Keep the current word on each pane across native reordering.
        selected = {}
        for side, index in self.cursor.items():
            rows = self.rows(side)
            if index < len(rows):
                selected[side] = rows[index]['id']
        campaign = self.owner.campaign
        self.model = _NativeSquadModel(campaign)
        self.revision = campaign.revision
        for side, word in selected.items():
            self.cursor[side] = next((i for i, row in enumerate(self.rows(side)) if row['id'] == word), 0)

    def cancel_squad_edit(self):
        if self._assistant_token is not None:
            self.stop_assistant()
        if self.squad_job is not None:
            self.squad_job.cancel()
            self.squad_job = None
            self.squad_timer.stop()
        self.picked = None
        self.message = ''
