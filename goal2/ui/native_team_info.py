"""[designed: T170bs] The accepted Team info screen over a committed native career."""

from goal2.desktop.native_team_info import read
from goal2.ui.native_desk_tactics import NativeDeskTacticsScreen
from goal2.ui.s07_team_info import CountryTacticsScreen, TeamInfoScreen, TeamPlayersScreen
from goal2.ui.s11_fixtures import FixturesScreen


class NativeTeamInfoScreen(TeamInfoScreen):
    GRID = True

    def __init__(self, window, owner):
        self.snapshot = read(owner.campaign, data_path=window.target.goal_dat)
        super().__init__(window, owner)

    def _ranked(self):
        return [(row.country, row.name, row.world_rank, row.continent, row.continent_rank) for row in self.snapshot.rankings(continental=self.continental)]

    def _entry_countries(self):
        opponent = self.snapshot.opponent
        return self.snapshot.managed_country, opponent.country if opponent is not None else None

    def _card_data(self, number):
        return self.snapshot.card(number), None

    def shown(self):
        if self.window_.career is self.model and self.snapshot.revision != self.model.campaign.revision:
            selected, _ = self.chosen()
            try:
                self.snapshot = read(self.model.campaign, data_path=self.window_.target.goal_dat)
            except (IndexError, KeyError, TypeError, ValueError) as exc:
                return self.say(f'Cannot refresh native Team info: {exc}')
            _, self.opponent = self._entry_countries()
            self.order = self._ranked()
            self.index = next(i for i, row in enumerate(self.order) if row[0] == selected)
            super().shown()
            self._show()
        else:
            super().shown()

    def tactics(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        self.settle()
        country, _ = self.chosen()
        try:
            if country == self.snapshot.managed_country:
                screen = NativeDeskTacticsScreen(self.window_, self.model, back='team info')
            else:
                screen = NativeCountryTacticsScreen(self.window_, self.snapshot, country)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot open native Team tactics: {exc}')
        return self.window_.push(screen)

    def players(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        self.settle()
        country, name = self.chosen()
        try:
            screen = NativeTeamPlayersScreen(self.window_, self.snapshot, name, country=country)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot open native player cards: {exc}')
        return self.window_.push(screen)

    def fixtures(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        self.settle()
        country, name = self.chosen()
        try:
            screen = FixturesScreen(self.window_, self.snapshot, country=country, back='team info', country_name=name)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot open native country fixtures: {exc}')
        return self.window_.push(screen)


class NativeCountryTacticsScreen(CountryTacticsScreen):
    GRID = True

    @staticmethod
    def _read_data(snapshot, country):
        roster = [(row['code'], row['line'], row['name']) for row in snapshot.roster(country)]
        return snapshot.card(country), roster, country == snapshot.managed_country


class NativeTeamPlayersScreen(TeamPlayersScreen):
    GRID = True
    escape_text = 'team info'

    @staticmethod
    def _read_cards(snapshot, country):
        return snapshot.players(country), 11
