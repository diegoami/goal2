"""[designed: T404, #1230] The list of the 128 countries on the way to their histories: S07's, with Enter for *team history*.

[confirmed: opengoal2 98663526, src/pascal/manage.pas, `country_list_screen` with `purpose` 3] The same list and card as team info, opened on
your own country; its line reads "Hit Enter for team history".
"""
from goal2.ui.native_history import NativeHistoryScreen
from goal2.ui.native_team_info import NativeTeamInfoScreen


class NativeHistoryCountriesScreen(NativeTeamInfoScreen):
    GRID = True
    title = 'history · countries'
    sheet = 'team history'    # [confirmed: 1771:26B9, purpose 3]
    escape_text = 'history'

    def __init__(self, window, owner):
        super().__init__(window, owner)
        self.set_enter('Team history', self.team_history)

    def _entry_countries(self):
        return self.snapshot.managed_country, None

    def team_history(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        from goal2.desktop.native_history import read
        country, _ = self.chosen()
        try:
            view = read(self.model.campaign, data_path=self.window_.target.goal_dat, country=country)
            screen = NativeHistoryScreen(self.window_, view, back='countries')
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot open this history: {exc}')
        return self.window_.push(screen)
