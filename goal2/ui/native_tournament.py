"""[designed: T170bw/T170bx/T170by] S12 from the committed native Desk."""

from html import escape

from PySide6.QtCore import Qt

from goal2.desktop.bracket_page import bracket_lines
from goal2.desktop.model import CHAMPIONSHIPS
from goal2.desktop.player_card import CYAN, GOLD, GREY, WHITE, YELLOW
from goal2.ui import theme
from goal2.ui.cell_parts import CellTableRow
from goal2.ui.cells import Cells
from goal2.ui.country_parts import framed
from goal2.ui.s12_tournament import BODY_ROWS, DISPLAYS, LIST_AT, TournamentScreen


BRACKET_COLS = 88
BRACKET_ROWS = BODY_ROWS - LIST_AT
BRACKET_PALETTE = {CYAN: theme.HEADING, GOLD: theme.VALUE, GREY: theme.FRAME_DARK,
                   WHITE: theme.TEXT_BRIGHT, YELLOW: theme.VALUE}


class NativeTournamentScreen(TournamentScreen):
    GRID = True

    def __init__(self, window, model):
        self.current_competition = model
        self.finals_view = model.finals()
        self._bracket = None   # the Championship display's bracket, as the last _show found it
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
        self.bracket_area = Cells(BRACKET_COLS, BRACKET_ROWS, 'nativeChampionshipBracket')
        self.bracket_rows = [self.bracket_area.text('', '', 0, row, BRACKET_COLS) for row in range(BRACKET_ROWS)]
        self.body_area.put(self.bracket_area, 1, LIST_AT, BRACKET_COLS, BRACKET_ROWS)

    def _initial_display(self):
        if self.model.bracket(self.model.continent()) is not None:
            return 2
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
            return ('World Cup qualifying' if self.model.world else
                    CHAMPIONSHIPS[group['continent']].split()[0].lower() + ' qualifying')
        return 'World Cup finals' if self.model.world else 'finals'

    def move_group(self, step):
        if self.display != 1 or not self.model.finals_count:
            return super().move_group(step)
        self.group = (self.group + step) % self._group_count()
        self.message = ""
        self._show()

    def choose_continent(self, i):
        if not self._world_finals():
            super().choose_continent(i)

    def _phase_colour(self):
        """[confirmed: m244-world-finals-bracket.png; T313] The bracket of a World Cup prints its FINALS in the banner's
        light red; the other displays keep it yellow, as m244-world-qualifying-a.png and t156-229 print it."""
        return theme.TITLE_BANNER if self._bracket is not None and self.model.world else None

    def _show(self):
        self._bracket = self.model.bracket(self.continent()) if self.display == 2 else None
        super()._show()
        bracket = self._bracket
        self.bracket_area.setVisible(bracket is not None)
        self.table_panel.setVisible(bracket is None)
        self.matches_panel.setVisible(bracket is None)
        if bracket is not None:
            lines = bracket_lines(bracket, (self.model.managed_country,),
                                  width=BRACKET_COLS, height=BRACKET_ROWS, world_offset=3)
            for row, parts in zip(self.bracket_rows, lines):
                # The canvas is fixed-width; right padding must not set the label's minimum width.
                tail, tone = parts[-1]
                parts[-1] = (tail.rstrip(), tone)
                row.setText(''.join(f'<span style="color:{BRACKET_PALETTE[colour]}">'
                                    f'{escape(value).replace(" ", "&nbsp;")}</span>' for value, colour in parts))
        regional = not self._world_finals()
        self.continent_hint.setVisible(regional)
        caption = 'Championship results' if self.model.world else 'World Cup results'
        if self.continent_key.shown != regional or self.ins_key.text != caption:
            self.continent_key.shown, self.ins_key.text = regional, caption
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
        return self.current_competition.alternate is not None

    def championship_results(self):
        other = self.current_competition.alternate
        if other is None:
            return None
        self.model = other if self.model is self.current_competition else self.current_competition
        self.view = self.model.tournament()
        self.finals_view = self.model.finals()
        self.choose_display(self.display)
