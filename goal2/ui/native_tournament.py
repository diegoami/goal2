"""[designed: T170bw] S12 qualifying from the committed native Desk."""

from goal2.ui.s12_tournament import DISPLAYS, TournamentScreen


class NativeTournamentScreen(TournamentScreen):
    GRID = True

    def _managed_country(self):
        return self.model.managed_country

    def _empty_panel(self):
        display = DISPLAYS[self.display]
        note = ('Qualifying groups are unavailable for this stage.' if self.display == 0 else
                f'The native {display} view is unavailable.')
        return f'{display} · unavailable', note

    def _shows_championship_results(self):
        return False

    def championship_results(self):
        return None
