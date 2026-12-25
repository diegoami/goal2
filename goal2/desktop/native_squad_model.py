"""[designed: T170bd/T170bh/T170bk; moved here by T395] A native career's squad and pool for the squad screen, without the window: the
desktop's S08 (goal2/ui/native_squad.py) and the web app's (goal2/webapp/host.py) read this one."""

from goal2.core.views import Memory, pool, squad
from goal2.desktop.core_names import resolver_for
from goal2.desktop.native_player_cards import read_player_data
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables, roles
from goal2.game.campaign_pool import fold


REFUSALS = {'finals': 'Cannot alter squad during finals.', 'tour': 'Cannot alter squad whilst on tour.'}


def assistant_said(selection):
    """The words for an accepted recommendation."""
    count = len(selection['recruited'])
    extras = selection.get('extra_squad')
    more = ''
    if extras is not None:   # [designed: T338] a 22-place squad: the extra places the assistant filled
        filled = len([word for word in extras if word is not None])
        more = f'\nFilled {filled} of {len(extras)} extra places.'
    if count:
        return f"Recruited {count} player{'s' if count != 1 else ''}.{more}\nReview your twenty before playing."
    return f'No stronger players found.{more}\nYour twenty is ready to review.'


class NativeSquadModel:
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
