"""[designed: T170br] Team info reads over one detached, committed native snapshot."""

from dataclasses import dataclass, field

from goal2.core import views
from goal2.desktop.core_names import resolver_for
from goal2.desktop.core_roles import role_code
from goal2.desktop.native_desk_view import DeskCountry
from goal2.desktop.native_player_cards import read_player_data
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.player_card import card as player_card
from goal2.game.season import canonical_hash


def read_card(image, country):
    card = views.country_card(image, country)
    memory = views.Memory(image)
    # [confirmed: T200/F008] The TEAM header displays the stored rank peaks
    # and the strip attributes, or neutral glyphs in monochrome.
    card['top_world'] = memory.country(country, 0x29)
    card['top_continental'] = memory.country(country, 0x28)
    card['strips'] = None if memory.ds_byte(0xA964) else tuple(memory.read_ds(0x9D80 + 3 * country, 3))
    # [designed: owner #283, kept 2026-12-22; T381] the left back, left midfielder and left winger in lower case, as the
    # desk, S15, S16 and S19 print them (`roles.LEFT`); the original prints their right-hand letter
    card['eleven'] = [role_code(row) for row in views.squad(memory, country)[:11]]
    return card


@dataclass(frozen=True, slots=True)
class NativeTeamInfoView:
    revision: int
    state_hash: str
    managed_country: int
    opponent: DeskCountry | None
    _world: tuple[DeskCountry, ...] = field(repr=False)
    _continental: tuple[DeskCountry, ...] = field(repr=False)
    _image: Image = field(repr=False, compare=False)
    _display_name: object = field(default=None, repr=False, compare=False)
    _extras: tuple[int, ...] = field(default=(), repr=False)

    def roster(self, country):
        """The country's stored twenty, and for the manager's own the filled extra places: rows as `views.squad`, with the names that fit the country and the code of
        the left side in lower case. [designed: owner #283, #433, #777; T414, #1235]"""
        with views.display_player_names(self._display_name):
            rows = views.squad(views.Memory(self._image), country)
            if country == self.managed_country and self._extras:
                pool = {row['player']: row for row in views.pool(self._image)['rows'] if row['player'] in self._extras}
                rows += [pool[word] for word in self._extras]
        return [dict(row, code=role_code(row)) for row in rows]

    def rankings(self, *, continental=False):
        return self._continental if continental else self._world

    def card(self, country):
        return read_card(self._image, country)

    def tactics(self, country):
        rows = views.team_tactics(self._image, country)['rows']
        if {row['element'] for row in rows} != set(range(1, 9)):
            raise ValueError('The native team tactic row map is invalid.')
        return [(row['name'], row['word']) for row in rows]

    def players(self, country):
        if type(country) is not int or not 1 <= country <= 128:
            raise ValueError('Country must be 1 through 128.')
        # [confirmed: F008/F024, 1771:50F1] This viewer uses the selected
        # country's stored twenty in order, with the XI in the first eleven.
        roster = self.roster(country)
        words = tuple(row['player'] for row in roster)
        state, names = read_player_data(self._image, country, words, display_name=self._display_name)
        # [confirmed: 1771:2F37, T170bt] Use the glyphs printed on this viewer's roster.
        return [dict(player_card(state, row['player'], names), role=row['code'], line=row['line'])
                for row in roster]

    def fixture_list(self, country):
        rows = []
        for fixture in views.country_fixtures(self._image, country):
            own = self.managed_country in (fixture['first'], fixture['second'])
            # [designed: owner #526, #570] The managed side is watched
            # and the other fixtures are automatic on this route.
            rows.append(dict(fixture, fixture_id=fixture['number'], own=own, watch=own))
        return {'round': None, 'country': country, 'rows': rows}


def read(campaign, *, data_path=None):
    state, ledger = campaign.committed_snapshot()
    image = Image.from_state(state, engine_tables.load())
    managed, = image.managed_countries()
    desk = views.desk(image)
    if desk['team']['country'] != managed:
        raise ValueError('The current manager differs from the saved country.')
    opponent = DeskCountry(**desk['opponent']) if desk['opponent'] is not None else None
    world = tuple(DeskCountry(**row) for row in views.ranked_countries(image))
    continental = tuple(DeskCountry(**row) for row in views.ranked_countries(image, continental=True))
    names = resolver_for(image, data_path, campaign.name_intent)
    return NativeTeamInfoView(len(ledger), canonical_hash(state), managed, opponent, world, continental, image, names,
                              tuple(word for word in campaign.extra_squad if word is not None))
