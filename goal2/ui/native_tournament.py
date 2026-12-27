"""[designed: T170bw/T170bx/T170by; T418] S12 from the committed native Desk, on the original's sheets.

[confirmed: 1771:958D `competition_table_view`, 9028, 91CE, 937C; m244-world-finals-bracket.png, t156-230-tournament-championship.png] The bracket's matches stand at the
original's coordinates, which `goal2.core.views.bracket` reads from its tables. A match that is not drawn up yet leaves the sheet's own words: *winner:group A*, or dots.
"""

from PySide6.QtCore import Qt

from goal2.desktop.model import CHAMPIONSHIPS
from goal2.ui import panels, theme
from goal2.ui.panel_parts import goals_ink
from goal2.ui.s12_tournament import DISPLAYS, TABS, TournamentScreen


# [confirmed: opengoal2 98663526, manage.pas, `finals_group_count`; the vendored DS:1136] by `world`
FINALS_GROUPS = {False: 2, True: 8}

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
        page = self.area
        first, name, goals = panels.SCORERS
        self.scorer_rows = [(page.write(first + i, name, 13), page.write(first + i, goals - 2, 3, right=True)) for i in range(3)]
        self.bracket_texts, self.bracket_leaders = [], []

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

    def _sheet(self):
        """[confirmed: 1771:958D] What the original has on each display; without the choices after a match (`browsing` 0)."""
        world, bracket = self.model.world, getattr(self, "_bracket", None)
        tabs = self.onward is None
        other = None if self.current_competition.alternate is None else "championship" if world else "world cup"
        return panels.tournament(self.display, world=world, places=self.display == 2 and world and bool(bracket and bracket["places"]), tabs=tabs,
                                 continents=not self._no_continents(), other=other)

    def _show(self):
        self._clear_bracket()
        self._bracket = None
        if self.display == 2:
            self._bracket = self.model.bracket(self.continent()) or self.model.bracket_plan(self.continent())
        regional, tabs = not self._no_continents(), self.onward is None
        for tab in self.display_tabs:
            tab.setEnabled(tabs)
            tab.setVisible(tabs)
        for tab in self.continent_tabs:
            tab.setEnabled(regional and tabs)
            tab.setVisible(regional and tabs)
        super()._show()
        caption = 'Championship results' if self.model.world else 'World Cup results'
        if self.continent_key.shown != regional or self.ins_key.text != caption:
            self.continent_key.shown, self.ins_key.text = regional, caption
            self._refresh_bar()
        places = self.display == 2 and self.model.world and bool(self._bracket and self._bracket["places"])
        scorers = [] if self.display == 0 or places else list(self._bracket.get('top_scorers', ()) if self._bracket else self.model.top_scorers(self.continent()))[:3]
        for i, (name, goals) in enumerate(self.scorer_rows):
            name.setText(scorers[i]['name'] if i < len(scorers) else '')
            goals.setText(scorers[i]['goals'] if i < len(scorers) else '')
        self._show_bracket()

    def _clear_bracket(self):
        """What the last bracket wrote, before the page is written again."""
        for text in self.bracket_texts:
            self.area.texts.remove(text)
        for place in self.bracket_leaders:
            self.area.leaders.pop(place, None)
        self.bracket_texts, self.bracket_leaders = [], []

    def _show_bracket(self):
        """[confirmed: 1771:8CCF, 91CE, 937C] Each match drawn up: its two sides one under the other, the goals, and `<` beside the winner; then the first three."""
        page = self.area

        def write(row, col, words, cols, ink, right=False):
            text = page.write(row, col, cols, ink, right)
            text.setText(words)
            self.bracket_texts.append(text)
            return text

        for match in (self._bracket or {'matches': ()})['matches']:
            col = match['x'] - 1
            for down, side in enumerate(('first', 'second')):
                row, name = match['y'] - 1 + down, match[f'{side}_name']
                page.leaders[row, col] = (0, 15 - len(name))
                self.bracket_leaders.append((row, col))
                write(row, col, name, 15, self._ink(match[side]), right=True)
                if match['winner'] == match[side]:
                    write(row, col + 15, self._bracket['winner_mark'], 1, 6)
            row, col, score = match['score_y'] - 1, match['score_x'] - 1, match['score']
            write(row, col, 'v', 1, 5)
            if score is not None:
                write(row, col - 2, score[0], 2, goals_ink(score), right=True)
                write(row, col + 1, score[1], 2, goals_ink(score))
        if self._bracket:
            for (row, col), place in zip(panels.WINNERS[self.model.world], self._bracket['places']):
                page.leaders[row, col] = (len(place['name']), 15)
                self.bracket_leaders.append((row, col))
                write(row, col, place['name'], 15, self._ink(place['country']))
        page.changed()

    def bracket_lines(self):
        """The bracket as it reads, a line a row."""
        return self.area.shown_text().splitlines()[6:23] if self._bracket is not None else []

    def scorer_lines(self):
        """The TOP SCORERS box as it reads: (name, goals)."""
        return [(name.text(), goals.text()) for name, goals in self.scorer_rows if name.text()]

    def _managed_country(self):
        return self.model.managed_country

    def _empty_panel(self):
        display = DISPLAYS[self.display]
        if self.display == 2 and self._bracket is not None and self._bracket['matches']:
            return display, ''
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
