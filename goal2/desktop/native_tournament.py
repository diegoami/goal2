"""[designed: T170bw] Qualifying views of one committed native competition."""

from dataclasses import dataclass
from copy import deepcopy

from goal2.core import views
from goal2.desktop.model import CHAMPIONSHIPS, WORLD_CUP
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables


@dataclass(frozen=True, slots=True)
class QualifyingView:
    managed_country: int
    managed_continent: int
    year: int
    stage: int
    world: bool
    _groups: tuple

    def continent(self):
        return self.managed_continent

    def competition(self, continent, phase=None):
        return {'year': self.year, 'name': WORLD_CUP if self.world else CHAMPIONSHIPS[continent],
                'phase': phase if phase is not None else 'QUALIFYING'}

    def tournament(self):
        return {'stage': self.stage, 'groups': deepcopy(self._groups)}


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
    groups = []
    for continent in range(1, 5):
        country = representatives[continent]
        source = views.tournament(image, country=country, display='qualifying')
        for group in source['groups'] or ():
            rows = [dict(row, goals_for=row['for'], goals_against=row['against']) for row in group['rows']]
            groups.append({'continent': continent, 'group': group['number'], 'rows': rows,
                           'managed': any(row['country'] == managed for row in rows),
                           'matches': group['fixtures']})
    return QualifyingView(managed, memory.country(managed, 0x2C), desk['year'], desk['stage'],
                          bool(memory.game(0x40)), tuple(groups))
