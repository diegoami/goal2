"""[designed: T170bw/T170bx] Group views of one committed native competition."""

from dataclasses import dataclass
from copy import deepcopy

from goal2.core import views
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

    def continent(self):
        return self.managed_continent

    def competition(self, continent, phase=None):
        return {'year': self.year, 'name': WORLD_CUP if self.world else CHAMPIONSHIPS[continent],
                'phase': phase if phase is not None else 'QUALIFYING'}

    def tournament(self):
        return {'stage': self.stage, 'groups': deepcopy(self._groups)}

    def finals(self):
        return {'stage': self.stage, 'groups': deepcopy(self._finals)}

    def top_scorers(self, continent):
        return deepcopy(self._scorers.get(1 if self.world else continent, ()))


def _groups(source, continent, managed):
    for group in source['groups'] or ():
        rows = [dict(row, goals_for=row['for'], goals_against=row['against']) for row in group['rows']]
        yield {'continent': continent, 'group': group['number'], 'rows': rows,
               'managed': any(row['country'] == managed for row in rows), 'matches': group['fixtures']}


def read(campaign):
    state, _ = campaign.committed_snapshot()
    image = Image.from_state(state, engine_tables.load())
    memory = views.Memory(image)
    managed, = image.managed_countries()
    desk = views.desk(image)
    if desk['team']['country'] != managed:
        raise ValueError('The current manager differs from the saved country.')

    # [confirmed: 1771:8A87] The country argument selects a regional table.
    representatives = {}
    for country in range(1, 129):
        representatives.setdefault(memory.country(country, 0x2C), country)
    world = bool(memory.game(0x40))
    reached_finals = desk['stage'] in views.FINALS_STAGES
    groups, finals = [], []
    scorers = {}
    for continent in range(1, 5):
        country = representatives[continent]
        source = views.tournament(image, country=country, display='qualifying')
        groups.extend(_groups(source, continent, managed))
        # [confirmed: 1771:9028] World finals force country 1 and share the
        # same board, even when the manager represents another region.
        if reached_finals and (not world or continent == 1):
            source = views.tournament(image, country=country, display='finals')
            finals.extend(_groups(source, continent, managed))
            scorers[continent] = tuple(source['top_scorers'])
    finals_count = memory.ds_byte(0x1136 + world) if finals else 0
    return TournamentView(managed, memory.country(managed, 0x2C), desk['year'], desk['stage'],
                          world, tuple(groups), tuple(finals), scorers, finals_count)
