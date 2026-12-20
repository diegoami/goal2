"""[designed: T170bd/T170bh/T170bk] Browse and edit players in the committed native squad and pool."""

from PySide6.QtCore import Qt, QTimer

from goal2.core.views import Memory, pool, squad
from goal2.desktop.core_names import resolver_for
from goal2.desktop.native_player_cards import read_player_data
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables, roles
from goal2.game.campaign_pool import fold
from goal2.game.native_assistant_job import NativeAssistantJob
from goal2.game.native_squad_job import NativeSquadJob
from goal2.ui.s08_squad import SquadScreen


_WAIT = {'position': 'Changing position…', 'pool_pick': 'Checking pool selection…',
         'roster_move': 'Moving players…', 'player_name': 'Renaming…'}
_REFUSALS = {'finals': 'Cannot alter squad during finals.', 'tour': 'Cannot alter squad whilst on tour.'}
_ACTIONS = {'position': 'player-position', 'roster_move': 'squad-move', 'player_name': 'player-name'}



class _NativeSquadModel:
    """Detached original records for the existing player-card decoder."""

    def __init__(self, campaign, data_path=None):
        state, _ = campaign.committed_snapshot()
        image = Image.from_state(state, engine_tables.load())
        memory = Memory(image)
        managed, = image.managed_countries()
        if memory.manager_country(0x80 + memory.game(1)) != managed:
            raise ValueError('The current manager differs from the saved country.')
        roster = squad(memory, managed)
        words = tuple(row['player'] for row in roster)
        # [designed: #1144] The existing country profile follows a player into the squad after recruitment.
        self.state, self.goaldat = read_player_data(image, managed, words, display_name=resolver_for(image, data_path, campaign.name_intent))
        self._role_table = roles.tables(self.state)
        self._country_name = memory.country_name(managed)
        self._squad = tuple(roster)
        # [designed: T334] The 22-place overlay beside the engine state, in the shape S08's size control reads.
        self.campaign = campaign
        self.state.campaign = campaign
        self.state.squad_capacity = campaign.squad_capacity
        self._extras = tuple(campaign.extra_squad)
        # [confirmed: F011, Core pool reader] Read the manager's actual A927 list.
        self._pool = tuple(row for row in pool(image)['rows'] if row['player'])
        if any(not 1 <= row['player'] < len(self.state.players) for row in self._pool):
            raise ValueError('The native pool contains an invalid player.')

    def _row(self, source):
        """[designed: #283] Squad and Pool use the same case-sensitive role display as the player card."""
        position = source['position']
        code, line = roles.role(self.state, position, cache=self._role_table)
        return {'id': source['player'], 'role': code, 'line': line, 'position': position}

    def view(self):
        view = {'country_name': self._country_name, 'players': [self._row(row) for row in self._squad]}
        if self.state.squad_capacity != 20:
            # [designed: T336] A selected extra is a pool word: his row is the pool's, shown on the squad pane.
            pool = {row['player']: row for row in self._pool}
            view['players'] += [self._row(pool[word]) for word in self._extras if word is not None and word in pool]
            view['squad_slots'] = [row['player'] for row in self._squad] + list(self._extras)
        return view

    def resize_squad(self, capacity):
        """[designed: T334] Twenty or twenty-two places."""
        self.campaign.resize_squad(capacity)
        self.state.squad_capacity = self.campaign.squad_capacity
        self._extras = tuple(self.campaign.extra_squad)

    def fill_extra(self, slot, word):
        """[designed: T336] A made-pool player into extra place `slot` (or the place emptied for None). Overlay only.
        A selected player is meant to be match-day eligible (docs/extended-squads.md), as on the Python route."""
        if word is not None:
            from goal2.game import eligibility
            if type(word) is int and 0 < word < len(self.state.players) and eligibility.reasons(self.state.players[word]):
                raise ValueError('That player is unavailable: ' + ', '.join(eligibility.reasons(self.state.players[word])))
        self.campaign.fill_extra(slot, word)
        self._extras = tuple(self.campaign.extra_squad)

    def pool_view(self, *, query='', position=None):
        query = fold(query)
        selected = {word for word in self._extras if word is not None}   # [designed: T336] visible_pool hides them
        return {'reserves': [self._row(row) for row in self._pool
                             if (position is None or row['position'] == position) and row['player'] not in selected
                             and query in fold(self.goaldat.player_names[row['player']])]}


class NativeSquadScreen(SquadScreen):
    GRID = True  # [designed: T215] S08 keeps the same grid in the native read view.

    def __init__(self, window, owner):
        self.owner = owner
        self.squad_job = None
        self._vacancy = None      # [designed: T336] an extra place chosen first; the pool pick that follows fills it
        self._promotion = None    # [designed: T336] (place, player) of a squad player exchanged for the extra there
        self._prepared_assistant = None
        self.revision = owner.campaign.revision
        super().__init__(window, _NativeSquadModel(owner.campaign, window.target.goal_dat), back='desk')
        self.squad_timer = QTimer(self)
        self.squad_timer.setInterval(20)
        self.squad_timer.timeout.connect(self._poll_squad)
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

    def new_name(self):
        """[designed: T342; owner, 2026-12-14, #1103] F2 on a squad or pool player: the card's name line, then the original's own
        F2 (T341) in the engine worker. [confirmed: docs/play-guide.md C30] The text is his name, initial and surname."""
        if self._edit_ready():
            super().new_name()

    def edit_name_text(self, word):
        from goal2.ui.squad_card import full_name
        return full_name(self.model, word)

    def give_name(self):
        from goal2.game.native_player_name import validate_text
        word = self.current()
        text = self.card.name_line.edit.text()
        if word is None:
            return self.close_name()
        try:
            validate_text(text)
        except ValueError as exc:   # the line stays open to correct
            self.message = str(exc)
            self.note.setText(self.message)
            return
        self.close_name()
        self._submit('player_name', player=word, text=text)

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
            extras = reply['selection'].get('extra_squad')
            more = ''
            if extras is not None:   # [designed: T338] a 22-place squad: the extra places the assistant filled
                filled = len([word for word in extras if word is not None])
                more = f'\nFilled {filled} of {len(extras)} extra places.'
            if count:
                return self.say(f"Recruited {count} player{'s' if count != 1 else ''}.{more}\n"
                                'Review your twenty before playing.')
            return self.say(f'No stronger players found.{more}\nYour twenty is ready to review.')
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
        if not self._edit_ready():
            return
        row = self.current_row()
        if row is None:
            return
        if row['id'] is None:
            return self._press_vacancy(row['extra_slot'])
        word = row['id']
        here = self.side, word
        if self.picked == here:
            self.picked = None
            self._vacancy = None
            return self.say('')
        extras = [w for w in self.owner.campaign.extra_squad if w is not None]
        if self.picked is None or self.picked[0] == self.side == 'pool':
            if self.side == 'pool':
                return self._submit('pool_pick', player=word)
            self.picked = here
            self._vacancy = None   # a squad pick ends the choice of a place
            return self.say('')
        # [designed: T336] A selected extra is a pool word the overlay holds beside the twenty.
        if word in extras and self.picked[0] == 'pool':
            return self._fill(self._place_of(word), self.picked[1])   # the pool player replaces the extra
        if self.picked[0] == 'squad' and self.picked[1] in extras and word not in extras and self.side == 'squad':
            return self._promote(extra=self.picked[1], outgoing=word)
        if word in extras and self.picked[0] == 'squad' and self.side == 'squad' and self.picked[1] not in extras:
            return self._promote(extra=word, outgoing=self.picked[1])
        self._submit('roster_move', first=self.picked[1], second=word)

    def _place_of(self, word):
        return list(self.owner.campaign.extra_squad).index(word)

    def _press_vacancy(self, slot):
        if self.picked is not None and self.picked[0] == 'pool':
            return self._fill(slot, self.picked[1])
        self.picked = None
        self._vacancy = slot
        self.show_side('pool')
        self.say('Choose a player from the pool for this place.')

    def _fill(self, slot, word):
        try:
            self.model.fill_extra(slot, word)
        except ValueError as exc:
            self.picked = self._vacancy = None
            return self.say(str(exc))
        self.picked = self._vacancy = None
        self.side = 'squad'
        self.reload_committed()
        self.cursor['squad'] = 20 + slot
        self.say('Extra place filled.')

    def _promote(self, *, extra, outgoing):
        """[designed: T336] The original's own exchange of a squad player and a pool player (the extra is a pool word),
        then the outgoing player takes the extra's place; the extra is in the twenty."""
        self._promotion = (self._place_of(extra), outgoing)
        self._submit('roster_move', first=outgoing, second=extra)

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
            self._vacancy = self._promotion = None
            return self.say(_REFUSALS[refusal])
        if kind == 'pool_pick':
            # [confirmed: F031/DEA6] A pool-first Enter may mark only after the native gate.
            if self._vacancy is not None:   # [designed: T336] the place was chosen first: the gated pick fills it
                return self._fill(self._vacancy, reply['player'])
            self.picked = 'pool', reply['player']
            return self.say('')
        promotion, self._promotion = self._promotion, None
        try:
            campaign.publish_management(reply['state'], action=_ACTIONS[kind], revision=reply['revision'],
                                        input_hash=reply['input_hash'], output_hash=reply['output_hash'])
            if kind == 'roster_move' and promotion is not None:
                # [designed: T336] the extra joined the twenty (his place was emptied on install): the player he
                # replaced is now in the pool and takes the place
                campaign.fill_extra(*promotion)
        except (RuntimeError, ValueError) as exc:
            self.picked = None
            self.reload_committed()
            return self.say(str(exc))
        if kind == 'roster_move':
            self.picked = None
        self.reload_committed()
        self.say(f"Renamed to {reply['name']}." if kind == 'player_name' else '')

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
        self.model = _NativeSquadModel(campaign, self.window_.target.goal_dat)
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
        self._vacancy = self._promotion = None
        self.message = ''
