"""[designed: T170bn] Publish standalone personal tactic cycles from native S09."""

from PySide6.QtCore import QTimer

from goal2.game.native_squad_job import NativeSquadJob
from goal2.ui.s09_player_tactics import EXPLAIN, PlayerTacticsScreen


class NativeSquadTacticsScreen(PlayerTacticsScreen):
    GRID = True

    def __init__(self, window, squad, word):
        self.squad = squad
        self.squad_job = None
        self.message = ''
        super().__init__(window, squad.model, word)
        self.timer = QTimer(self)
        self.timer.setInterval(20)
        self.timer.timeout.connect(self._poll_tactic)

    def shown(self):
        self.refresh()

    def choose(self, index):
        # [confirmed: M244-G1A-04 steps 7–12] Arrow selection wraps in the original editor.
        super().choose(index % len(self.rows))

    def enter_hint_text(self):
        return 'Please wait' if self.squad_job is not None else super().enter_hint_text()

    def refresh(self):
        super().refresh()
        self.navigation_hint.setVisible(self.squad_job is None)
        self.explain.setText(self.message or EXPLAIN)
        self._refresh_hint()

    def _say(self, message):
        self.message = message
        self.refresh()

    def alter(self):
        if self.squad_job is not None or self.window_.current() is not self:
            return
        owner = self.squad.owner
        if self.window_.career is not owner:
            return
        campaign = owner.campaign
        if self.squad.revision != campaign.revision:
            return self._stale()
        try:
            self.squad_job = NativeSquadJob(owner, campaign.state, campaign.revision, 'own_tactic',
                                            player=self.word, element=self.line + 1)
        except (OSError, RuntimeError, ValueError) as exc:
            return self._say(str(exc))
        self.timer.start()
        self._say('Changing personal tactic…')

    def _poll_tactic(self):
        # [designed: T170bn] Help may cover the page. It cannot publish on a hidden editor.
        if self.window_.current() is not self or self.squad_job is None:
            return
        owner = self.squad.owner
        if self.window_.career is not owner:
            self.cancel_squad_edit()
            return
        result = self.squad_job.poll()
        if result is None:
            return
        self.timer.stop()
        self.squad_job = None
        kind, reply = result
        if kind != 'own_tactic':
            error = reply.get('error') if reply is not None else None
            return self._say(error or 'The personal tactic was not changed.')
        campaign = owner.campaign
        if reply['revision'] != campaign.revision or reply['input_hash'] != campaign.canonical_hash:
            return self._stale()
        try:
            campaign.publish_management(reply['state'], action='player-tactic', revision=reply['revision'],
                                        input_hash=reply['input_hash'], output_hash=reply['output_hash'])
        except (RuntimeError, ValueError) as exc:
            return self._say(str(exc))
        self._reload()
        self._say('')

    def _reload(self):
        self.squad.reload_committed()
        self.model = self.squad.model

    def _stale(self):
        self.squad.picked = None
        self._reload()
        self._say('The personal tactic edit is stale. Check the current card and try again.')

    def cancel_squad_edit(self):
        if self.squad_job is not None:
            self.squad_job.cancel()
            self.squad_job = None
            self.timer.stop()
            self.message = ''
