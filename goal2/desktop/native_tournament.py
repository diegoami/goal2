"""[designed: T170bw/T170bx/T170by] Tournament views of one committed native competition."""

from __future__ import annotations

from dataclasses import dataclass, replace
from copy import deepcopy

from goal2.core import views
from goal2.desktop.core_names import resolver_for
from goal2.desktop.model import CHAMPIONSHIPS, WORLD_CUP
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables


@dataclass(frozen=True, slots=True)
class TournamentView:
    managed_country: int
    managed_continent: int
    year: int
    stage: int
    world: bool
    _groups: tuple
    _finals: tuple
    _scorers: dict
    finals_count: int
    _brackets: dict
    alternate: TournamentView | None = None
    # [confirmed: goal2-archaeology named/seg_1771_04.c, draw_competition_stage_header 1771:5AC4; F023 §9] the host the
    # original prints above the title: game +0x36 for the World Cup, +0x2C + 2*continent for a continental one; '' when
    # the word is 0 (no host drawn yet). By continent; the World Cup's under 1. [T320, #1077]
    _hosts: tuple = ()
    _plans: dict | None = None   # [T403, #1232] the brackets that are not reached: their slots, without a match

    def bracket_plan(self, continent):
        """The bracket before it is reached: where its matches will stand. None once `bracket` has it."""
        return deepcopy((self._plans or {}).get(1 if self.world else continent))

    def continent(self):
        return self.managed_continent

    def competition(self, continent, phase=None):
        return {'year': self.year, 'name': WORLD_CUP if self.world else CHAMPIONSHIPS[continent],
                'phase': phase if phase is not None else 'QUALIFYING', 'host': self.host(continent)}

    def host(self, continent):
        return dict(self._hosts).get(1 if self.world else continent, '')

    def tournament(self):
        return {'stage': self.stage, 'groups': deepcopy(self._groups)}

    def finals(self):
        return {'stage': self.stage, 'groups': deepcopy(self._finals)}

    def top_scorers(self, continent):
        return deepcopy(self._scorers.get(1 if self.world else continent, ()))

    def bracket(self, continent):
        return deepcopy(self._brackets.get(1 if self.world else continent))


def _groups(source, continent, managed):
    for group in source['groups'] or ():
        rows = [dict(row, goals_for=row['for'], goals_against=row['against']) for row in group['rows']]
        yield {'continent': continent, 'group': group['number'], 'rows': rows,
               'managed': any(row['country'] == managed for row in rows), 'matches': group['fixtures']}


def read(campaign, *, data_path=None):
    state, _ = campaign.committed_snapshot()
    image = Image.from_state(state, engine_tables.load())
    with views.display_player_names(resolver_for(image, data_path, campaign.name_intent)):
        return read_image(image)


def read_image(image):
    """[designed: T331, #509] The tournament in `image`: the committed campaign's (`read`), or a native round's live
    memory at its pre-match stop, where the round's earlier fixtures are already played, as in the original's memory
    when its pre-match menu offers *tournament* [derived: the sealed engine is the original's code over its memory]."""
    memory = views.Memory(image)
    managed, = image.managed_countries()
    desk = views.desk(image)
    if desk['team']['country'] != managed:
        raise ValueError('The current manager differs from the saved country.')

    world = bool(memory.game(0x40))
    current = _competition(image, memory, desk, managed, world, historical=False)
    # [confirmed: 1771:969C–96BD] Insert toggles the class only after year zero.
    if memory.game(0x38, 2):
        return replace(current, alternate=_competition(image, memory, desk, managed, not world, historical=True))
    return current


def _competition(image, memory, desk, managed, world, *, historical):
    # [confirmed: 1771:8A87, 91CE] The country argument selects a regional table.
    representatives = {}
    for country in range(1, 129):
        representatives.setdefault(memory.country(country, 0x2C), country)
    reached_finals = historical or desk['stage'] in views.FINALS_STAGES
    reached_bracket = historical or desk['stage'] in views.KNOCKOUT_STAGES
    groups, finals = [], []
    scorers = {}
    brackets, plans = {}, {}
    for continent in range(1, 5):
        country = representatives[continent]
        source = views.tournament(image, country=country, world=world, display='qualifying')
        groups.extend(_groups(source, continent, managed))
        # [confirmed: 1771:9028] World finals force country 1 and share the
        # same board, even when the manager represents another region.
        if reached_finals and (not world or continent == 1):
            source = views.tournament(image, country=country, world=world, display='finals')
            finals.extend(_groups(source, continent, managed))
            scorers[continent] = tuple(source.get('top_scorers', ()))
        if reached_bracket and (not world or continent == 1):
            bracket = views.bracket(image, country, world=world)
            if bracket['matches']:
                brackets[continent] = bracket
        if continent not in brackets and (not world or continent == 1):
            plans[continent] = dict(views.bracket(image, country, world=world), matches=[], places=[], top_scorers=[])
    finals_count = memory.ds_byte(0x1136 + world) if finals else 0
    hosts = []
    for continent in ((1,) if world else range(1, 5)):
        number = memory.game(0x36 if world else 0x2C + 2 * continent, 2)
        hosts.append((continent, memory.country_name(number) if number else ''))
    return TournamentView(managed, memory.country(managed, 0x2C), desk['year'] - 2 * historical, desk['stage'],
                          world, tuple(groups), tuple(finals), scorers, finals_count, brackets, _hosts=tuple(hosts), _plans=plans)
