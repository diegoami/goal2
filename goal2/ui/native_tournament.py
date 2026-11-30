"""[designed: T170bw/T170bx] S12 groups from the committed native Desk."""

from PySide6.QtCore import Qt

from goal2.ui import theme
from goal2.ui.cell_parts import CellTableRow
from goal2.ui.country_parts import framed
from goal2.ui.s12_tournament import DISPLAYS, TournamentScreen


class NativeTournamentScreen(TournamentScreen):
    GRID = True

    def __init__(self, window, model):
        self.finals_view = model.finals()
        super().__init__(window, model)

    def _build(self):
        super()._build()
        # [designed: T170bx] Six group fixtures leave room for the original's
        # three competition scorers within the match column.
        self.scorers, inner = framed('top scorers', 44, 3)
        self.scorer_rows = []
        for index in range(3):
            row = CellTableRow(-1, (32, 10), aligns=(None, Qt.AlignmentFlag.AlignRight))
            row.setCursor(Qt.CursorShape.ArrowCursor)
            inner.put(row, 0, index, 44)
            self.scorer_rows.append(row)
        self.no_scorers = inner.text('No scorers recorded.', 'sub', 1, 0, 40)
        self.matches_area.put(self.scorers, 0, 8, 44, 4)

    def _initial_display(self):
        return 1 if self.model.finals_count else 0

    def _group_view(self):
        return self.finals_view if self.display == 1 else super()._group_view()

    def _world_finals(self):
        return self.display == 1 and self.model.world and bool(self.model.finals_count)

    def _group_region(self):
        return 1 if self._world_finals() else super()._group_region()

    def _group_count(self):
        return self.model.finals_count if self.display == 1 and self.model.finals_count else super()._group_count()

    def _group_phase(self, group):
        if self.display != 1:
            return super()._group_phase(group)
        return 'World Cup finals' if self.model.world else 'finals'

    def _group_note(self, group):
        if self._world_finals():
            return f"Group {group['group']} of {self._group_count()} · ↑↓ another group."
        return super()._group_note(group)

    def move_group(self, step):
        if self.display != 1 or not self.model.finals_count:
            return super().move_group(step)
        self.group = (self.group + step) % self._group_count()
        self.message = ""
        self._show()

    def choose_continent(self, i):
        if not self._world_finals():
            super().choose_continent(i)

    def _show(self):
        super()._show()
        regional = not self._world_finals()
        if self.continent_key.shown != regional:
            self.continent_key.shown = regional
            self._refresh_bar()
        for tab in self.continent_tabs:
            tab.setEnabled(regional)
        finals = self.display == 1 and self.shown_group() is not None
        self.scorers.setVisible(finals)
        if not finals:
            return
        scorers = self.model.top_scorers(self.continent())
        self.no_scorers.setVisible(not scorers)
        for index, row in enumerate(self.scorer_rows):
            row.setVisible(index < len(scorers))
            if index < len(scorers):
                scorer = scorers[index]
                row.set((scorer['name'], str(scorer['goals'])), (theme.TEXT_BRIGHT, theme.VALUE))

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
