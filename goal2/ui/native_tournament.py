"""[designed: T170bw/T170bx/T170by] S12 from the committed native Desk.

[confirmed: m244-world-finals-bracket.png, t156-230-tournament-championship.png; designed: owner, 2026-12-05, #1077; T320]
The Championship display is the original's bracket screen: the World Cup's six-row band with the host, a framed TOP
SCORERS box where the other displays print `RESULTS`, the bracket under the band, the display tabs at the foot on the
right and a continental bracket's continent tabs at the foot on the left. The key line is its one hint line (the hint
rows under the band are hidden). Qualifying and Finals keep their layout, but for the band: [designed: owner, 2026-12-06;
T322] every World Cup display has the six-row band with the host. The bracket's data and keys are T170bx/T170by's.
"""

from html import escape

from PySide6.QtCore import Qt

from goal2.desktop.bracket_page import bracket_lines
from goal2.desktop.model import CHAMPIONSHIPS
from goal2.desktop.player_card import CYAN, GOLD, GREEN, GREY, WHITE, YELLOW
from goal2.ui import theme
from goal2.ui.cell_parts import CellTableRow
from goal2.ui.cells import Cells
from goal2.ui.country_parts import framed
from goal2.ui.s12_tournament import BANNER_COLS, DISPLAYS, TABS, TABS_AT, TournamentScreen


BRACKET_COLS = 88
BRACKET_AT = 6         # [T320] the canvas starts under the six-row band
BRACKET_ROWS = 17      # rows 6-22: the World round labels on row 6, the sixteen teams on rows 7-22
WORLD_OFFSET = 5       # [T320] the World slots' rows lifted onto the canvas: the first team on row 7 (the original's 6)
CONTINENTAL_OFFSET = WORLD_OFFSET   # [T323] the same lift: t156-230's first team on row 7 is the canvas's row 8
FOOT = TABS_AT        # [confirmed: m244-world-finals-bracket.png] the display buttons under the bracket's last rows
SCORERS_AT, SCORERS_COLS = 66, 24   # where the other displays print `RESULTS`
# [confirmed: opengoal2 98663526, manage.pas, `finals_group_count`; the vendored DS:1136] by `world`
FINALS_GROUPS = {False: 2, True: 8}
# [confirmed: opengoal2 98663526, globals.pas, packed_3308 and packed_2EF4; t156-230] Who comes where, by the bracket's slot: the places of its
# first round as the original prints them until the match is drawn up. [T403, #1232]
PLACES = {False: {7: ('winner:group A', 'second:group B'), 8: ('winner:group B', 'second:group A')},
          True: {slot: (f'winner:group {"ABCDEFGH"[slot - 1]}', f'second:group {"HGFEDCBA"[slot - 1]}') for slot in range(1, 9)}}
BRACKET_PALETTE = {CYAN: theme.HEADING, GREEN: theme.GOALKEEPER, GOLD: theme.VALUE, GREY: theme.FRAME_DARK,
                   WHITE: theme.TEXT_BRIGHT, YELLOW: theme.VALUE}


class NativeTournamentScreen(TournamentScreen):
    GRID = True

    def __init__(self, window, model, *, after=None, onward=None):
        """`after` (the two countries of a match) and `onward`: the page the original shows after a competitive match. [T401, #1221;
        confirmed: opengoal2 98663526, `show_updated_group_tables` 0791:E929 and `competition_table_view` 1771:958D with `browsing` 0;
        t156-316] The table of that match's group, the bracket in the knockout rounds, without the selectors; any key goes on."""
        self.current_competition = model
        self.onward = onward
        self.finals_view = model.finals()
        self._bracket = None   # the Championship display's bracket, as the last _show found it
        super().__init__(window, model)
        if after is not None:
            self._show_group_of(after)
        if onward is not None:
            self.bindings = [b for b in self.bindings if b.keys == (Qt.Key.Key_F1,)]
            self.bind((), 'continue', None, captions=('any key',))
            self.set_enter('Continue', onward)
            self._show()

    def _show_group_of(self, countries):
        groups = (self._group_view() or {'groups': ()})['groups'] if self.display != 2 else ()
        for group in groups:
            if {row['country'] for row in group['rows']} >= set(countries):
                self.tab = next(i for i, (number, _) in enumerate(TABS) if number == group['continent'])
                self.group = group['group'] - 1
                break
        self._show()

    def handle_key(self, key):
        from goal2.ui.s20_board import MODIFIERS
        if self.onward is None or key == Qt.Key.Key_F1:
            return super().handle_key(key)
        if key in MODIFIERS:
            return False
        self.onward()
        return True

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
        self.body_area.put(self.bracket_area, 1, BRACKET_AT, BRACKET_COLS, BRACKET_ROWS)
        # [confirmed: m244-world-finals-bracket.png, t156-230; T320] the bracket's TOP SCORERS box, top right
        self.bracket_scorers, inner = framed('top scorers', SCORERS_COLS, 4)
        self.bracket_scorer_rows = [inner.text('', 'value', 1, 1 + index, SCORERS_COLS - 2) for index in range(3)]
        self.body_area.put(self.bracket_scorers, SCORERS_AT, 0, SCORERS_COLS, 5)
        # [confirmed: m244-world-finals-bracket.png; T320] the World Cup's six-row band, host and year on its first row
        from goal2.ui.competition_banner import CompetitionBanner
        from goal2.ui.corner_block import CornerBlock
        self.tall_banner = CompetitionBanner(BANNER_COLS, rows=6)
        self.body_area.put(self.tall_banner, CornerBlock.COLS + 1, 0, BANNER_COLS, 6)

    def _initial_display(self):
        if self.model.bracket(self.model.continent()) is not None:
            return 2
        return 1 if self.model.finals_count else 0

    def _group_view(self):
        """[T403, #1232; confirmed: 1771:9028; t156-229] Before the finals the original shows the group's empty table, for each group there
        will be."""
        if self.display != 1:
            return super()._group_view()
        if self.model.finals_count:
            return self.finals_view
        continents = (1,) if self.model.world else range(1, 5)
        return dict(self.finals_view, groups=[dict(continent=continent, group=number + 1, rows=[], managed=False, matches=[])
                                              for continent in continents for number in range(self._group_count())])

    def _world_finals(self):
        return self.display == 1 and self.model.world

    def _no_continents(self):
        """[designed: owner, 2026-12-06, #1077; T323] World Finals and the World bracket have no continent to choose:
        Space leaves the key line and does nothing there."""
        return self._world_finals() or (self.display == 2 and self.model.world and self._bracket is not None)

    def _group_region(self):
        return 1 if self._world_finals() else super()._group_region()

    def _group_count(self):
        if self.display != 1:
            return super()._group_count()
        return self.model.finals_count or FINALS_GROUPS[self.model.world]

    def _group_phase(self, group):
        if self.display != 1:
            return ('World Cup qualifying' if self.model.world else
                    CHAMPIONSHIPS[group['continent']].split()[0].lower() + ' qualifying')
        return 'World Cup finals' if self.model.world else 'finals'

    def move_group(self, step):
        if self.display != 1:
            return super().move_group(step)
        self.group = (self.group + step) % self._group_count()
        self.message = ""
        self._show()

    def choose_continent(self, i):
        if not self._no_continents():
            super().choose_continent(i)

    def _phase_colour(self):
        """[confirmed: m244-world-finals-bracket.png; T313] The bracket of a World Cup prints its FINALS in the banner's
        light red; the other displays keep it yellow, as m244-world-qualifying-a.png and t156-229 print it."""
        return theme.TITLE_BANNER if self._bracket is not None and self.model.world else None

    def _show(self):
        self._bracket = None
        if self.display == 2:
            self._bracket = self.model.bracket(self.continent()) or self.model.bracket_plan(self.continent())
        super()._show()
        bracket = self._bracket
        self.bracket_area.setVisible(bracket is not None)
        self.table_panel.setVisible(bracket is None)
        self.matches_panel.setVisible(bracket is None)
        if bracket is not None:
            lines = bracket_lines(dict(bracket, named=PLACES[bracket['world']]), (self.model.managed_country,), width=BRACKET_COLS, height=BRACKET_ROWS,
                                  world_offset=WORLD_OFFSET, scorers=False, continental_offset=CONTINENTAL_OFFSET)
            for row, parts in zip(self.bracket_rows, lines):
                # The canvas is fixed-width; right padding must not set the label's minimum width.
                tail, tone = parts[-1]
                parts[-1] = (tail.rstrip(), tone)
                row.setText(''.join(f'<span style="color:{BRACKET_PALETTE[colour]}">'
                                    f'{escape(value).replace(" ", "&nbsp;")}</span>' for value, colour in parts))
        regional = not self._no_continents()
        self.continent_hint.setVisible(regional)
        caption = 'Championship results' if self.model.world else 'World Cup results'
        if self.continent_key.shown != regional or self.ins_key.text != caption:
            self.continent_key.shown, self.ins_key.text = regional, caption
            self._refresh_bar()
        for tab in self.continent_tabs:
            tab.setEnabled(regional)
        self._bracket_layout(bracket)
        if self.onward is not None:
            for widget in (*self.display_tabs, *self.continent_tabs, self.display_hint, self.continent_hint, self.group_hint):
                widget.hide()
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

    def _bracket_layout(self, bracket):
        """[designed: owner, 2026-12-05, #1077; T320] The bracket screen's own places, or the other displays' back."""
        on = bracket is not None
        world_bracket = on and self.model.world
        # [designed: owner, 2026-12-06; T322] the six-row band with the host on every World Cup display: the original's
        # header 1771:5AC4 prints the host on each of them [confirmed: goal2-archaeology named/seg_1771_04.c]
        world_band = self.model.world
        for tab in self.continent_tabs:   # [T321] every display has its tabs at the foot; a World bracket has no continent's
            tab.setVisible(not world_bracket)
        if on:
            self.display_hint.hide()
            self.continent_hint.hide()
        else:
            self.display_hint.show()
        self.stencil.setVisible(not on)
        self.bracket_scorers.setVisible(on)
        self.banner.setVisible(not world_band)
        self.tall_banner.setVisible(world_band)
        if world_band:
            phase = None if self.display == 0 else "FINALS"
            self.tall_banner.show_banner(self.model.competition(self.continent(), phase), "",
                                         phase_colour=self._phase_colour())
        if on:
            scorers = list(bracket.get('top_scorers', ()))[:3]
            for index, row in enumerate(self.bracket_scorer_rows):
                if index < len(scorers):
                    scorer = scorers[index]
                    row.setText(f"{index + 1}) {scorer['name']:<14}{scorer['goals']:>3}".replace(' ', '\xa0'))
                else:
                    row.setText(f"{index + 1})")

    def bracket_scorer_lines(self):
        """The TOP SCORERS box as it reads, one string a line."""
        return [row.text().replace('\xa0', ' ') for row in self.bracket_scorer_rows]

    def _managed_country(self):
        return self.model.managed_country

    def _empty_panel(self):
        display = DISPLAYS[self.display]
        note = 'Qualifying groups are unavailable for this stage.' if self.display == 0 else f'{display} is not reached yet.'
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
