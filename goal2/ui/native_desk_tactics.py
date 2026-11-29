"""[designed: T170bq] S10 over the committed native Desk, with one cancellable edit."""

from PySide6.QtCore import Qt, QTimer

from goal2.core import views
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.native_squad_job import NativeSquadJob
from goal2.game.native_squad_menu import active_manager
from goal2.game.season_publication import PublishedCall
from goal2.ui.s10_team_tactics import TeamTacticsScreen


class NativeDeskTacticsScreen(TeamTacticsScreen):
    GRID = True
    waiting_message = 'Applying team tactics…'

    def __init__(self, window, owner):
        self.owner = owner
        self.job = None
        self._read_committed()
        super().__init__(window, owner)
        self.timer = QTimer(self)
        self.timer.setInterval(20)
        self.timer.timeout.connect(self._poll)

    def _read_committed(self):
        state, ledger = self.owner.campaign.committed_snapshot()
        image = Image.from_state(state, engine_tables.load())
        memory = views.Memory(image)
        country, _, _, _ = active_manager(image)
        rows = views.team_tactics(image, country)['rows']
        if {row['element'] for row in rows} != set(range(1, 9)):
            raise ValueError('The native team tactic row map is invalid.')
        card = views.country_card(image, country)
        # [confirmed: T200/F008] S10's TEAM header uses the stored top ranks and strip attributes.
        card['top_world'] = memory.country(country, 0x29)
        card['top_continental'] = memory.country(country, 0x28)
        card['strips'] = None if memory.ds_byte(0xA964) else tuple(memory.read_ds(0x9D80 + 3 * country, 3))
        opponent = views.desk(image)['opponent']
        last_round = next((record for record in reversed(ledger) if isinstance(record, PublishedCall)), None)
        self.refusal = ''
        if memory.ds_byte(0xC20):
            self.refusal = 'These team tactics are for viewing only.'
        elif last_round is not None and last_round.status == 'deferred-rollover':
            self.refusal = 'The season is complete. Team tactics are for viewing only.'
        self.card = card
        self.rows_read = rows
        self.revision = len(ledger)
        self.opponent_name = opponent['name'] if opponent is not None else None

    def refresh(self):
        roster = [(row['code'], row['line'], row['name']) for row in self.card['squad']]
        values = [(row['name'], row['word'], row['words'][not row['on']]) for row in self.rows_read]
        self._render(self.card, roster, 11, values, self.opponent_name)

    def _say(self, message):
        self.message = message
        self.refresh()

    def escape(self):
        self.window_.pop()

    def handle_key(self, key):
        if key == Qt.Key.Key_Escape:
            self.escape()
            return True
        return super().handle_key(key)

    def change(self):
        if self.pending or self.window_.current() is not self or self.window_.career is not self.owner:
            return
        campaign = self.owner.campaign
        if self.revision != campaign.revision:
            return self._stale()
        if self.refusal:
            return self._say(self.refusal)
        row = self.rows_read[self.line]
        try:
            self.job = NativeSquadJob(self.owner, campaign.state, self.revision, 'team_tactic',
                                      country=self.card['country'], element=row['element'])
        except (OSError, RuntimeError, ValueError) as exc:
            return self._say(str(exc))
        self.pending = True
        self.changed = None
        self.timer.start()
        self._say('')

    def _poll(self):
        # [designed: T170bq] Help may cover the editor. Only the visible owner can publish.
        if self.window_.current() is not self or not self.isVisible() or self.job is None:
            return
        if self.window_.career is not self.owner:
            self.cancel_squad_edit()
            return
        result = self.job.poll()
        if result is None:
            return
        self.job = None
        self.pending = False
        self.timer.stop()
        kind, reply = result
        if kind != 'team_tactic':
            error = reply.get('error') if reply is not None else None
            return self._say(error or 'The team tactic was not changed.')
        campaign = self.owner.campaign
        if reply['revision'] != campaign.revision or reply['input_hash'] != campaign.canonical_hash:
            return self._stale()
        name, before, _ = self.lines()[self.line]
        try:
            campaign.publish_management(reply['state'], action='team-tactic', revision=reply['revision'],
                                        input_hash=reply['input_hash'], output_hash=reply['output_hash'])
        except (RuntimeError, ValueError) as exc:
            return self._say(str(exc))
        self._read_committed()
        self.changed = (name, before, self.rows_read[self.line]['word'])
        self._say('')

    def _stale(self):
        self.changed = None
        try:
            self._read_committed()
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self._say(f'Cannot read the current team tactics: {exc}')
        self._say('The team tactic edit is stale. Check the current values and try again.')

    def cancel_squad_edit(self):
        if self.job is not None:
            self.job.cancel()
            self.job = None
            self.pending = False
            self.timer.stop()
