"""S12 Tournament: the groups, their tables and matches.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S12 and its mockup s12-tournament.html; T178, #560] The
display (Qualifying, Finals, Championship) and the continent as tabs; the group's table, P W D L F A T, beside the
group's matches, one row a line; the competition's banner over them, with the corner block and `RESULTS` in outline
[designed: owner, 2026-11-28, #673/#674; T248; confirmed: T156-R1 steps 227–231, 316;
docs/original-game/images/t156-227-tournament-europe.png, t156-228-tournament-americas.png (the banner names the
continent shown: "American Championship"), t156-229-tournament-finals.png and t156-230-tournament-championship.png
(the Finals and Championship displays print FINALS), t156-316-group-table.png; M244-G1A-03 step 8]:

- **↑↓** another group of the continent, **Space** the next continent, **←→** the display, **Esc** the desk; a click
  on a tab chooses it, as its key does. Read only.
- **Ins** the Championship results, on the Finals display only: the original prints *Hit Ins for Championship
  results* from a World Cup bracket (M244-G4C-05 step 9) and prints no such line on the opening stage's displays
  (t156-229, t156-230) [confirmed: docs/original-game/coverage.md, T156-R1 step 231]. This route does not reach that
  bracket, so Ins says so [designed: T178, T242].
- It opens on the managed country's continent and group, on Qualifying.

Every number is the route's (`DesktopModel.tournament`: the world state's groups, `standings.group_table`); the
managed group's table is `competition_table`'s. The route plays only the opening stage until T170, so *Finals* and
*Championship* read *not reached yet*, as does a stage whose groups the route does not keep. The continents' order
on the tabs and under Space is the mockup's (Europe, Africa, Americas, Asia), the original's two rows read left to
right [designed: s12-tournament.html; t156-227: Europe, Africa / Americas, Asia].
"""
from __future__ import annotations


from PySide6.QtCore import Qt

from goal2.desktop.model import CHAMPIONSHIPS
from goal2.ui import panels, theme
from goal2.ui.panel_parts import FootNote, MatchText, PageTab, PanelBanner, PanelPage
from goal2.ui.screen import Screen
from goal2.ui.squad_card import last_on_the_bar

DISPLAYS = ("Qualifying", "Finals", "Championship")   # [confirmed: t156-227, the display buttons]
# (continent number, tab) in the tabs' order. [confirmed: t156-227's continent buttons; F007 numbers 1..4 Europe,
# America, Africa, Asia]
TABS = ((1, "Europe"), (3, "Africa"), (2, "Americas"), (4, "Asia"))
GROUPS = 8   # [confirmed: F023 §3, eight groups per continent]
LETTERS = "ABCDEFGH"   # [confirmed: t156-227 "Group C"]
MATCH_ROWS = 12   # [confirmed: F023 §3, a double round robin of four: twelve matches; t156-227 lists twelve]
NOTE_ROW = 25     # goal2's words: under the original's row of keys
NOT_REACHED = "not reached yet"
LATER = ("The {display} display is not reached yet: this route plays only the opening stage until T170, and keeps "
         "no finals.")
NO_GROUPS = "This route keeps no groups for this stage yet: not reached yet (T170)."
INS = "The Championship results come with a World Cup bracket, which this route does not reach yet (T170)."


class TableRow:
    """A team of the group's table: its name with the original's dashes, and its seven counts."""

    def __init__(self, page, row):
        self.page, self.row = page, row
        self.name = page.write(row, 3, 15)
        self.counts = [page.write(row, end - cols + 1, cols, right=True) for end, cols in panels.GROUP_COUNTS]

    def set(self, texts, ink=14):
        self.page.lead(self.row, 3, 15 if texts[0] else 0, texts[0])
        for text, words in zip((self.name, *self.counts), texts):
            text.setText(words, ink)

    def texts(self):
        return [self.name.text(), *(count.text() for count in self.counts)]


class TournamentScreen(Screen):
    GRID = True   # [designed: owner, #667; T213]
    title = "tournament"
    escape_text = "desk"
    shows_title_bar = False   # [designed: owner, 2026-11-28, #673/#674; T248] the corner block and `RESULTS`

    def __init__(self, window, model):
        super().__init__(window)
        self.model = model
        self.view = model.tournament()
        self.display = self._initial_display()
        view = self._group_view()
        own = next((g for g in view["groups"] if g["managed"]), None) if view else None
        continent = own["continent"] if own else model.continent()
        self.tab = next(i for i, (number, _) in enumerate(TABS) if number == continent)
        self.group = own["group"] - 1 if own else 0
        self.message = ""
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move_group(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move_group(1), shown=False)
        self.bind((), "group", None, captions=("↑", "↓"))
        self.bind((Qt.Key.Key_Space,), "continent", self.next_continent)
        self.continent_key = self.bindings[-1]
        self.bind((Qt.Key.Key_Left,), "", lambda: self.move_display(-1), captions=("←",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.move_display(1), captions=("→",), shown=False)
        self.bind((), "display", None, captions=("←", "→"))
        self.bind((Qt.Key.Key_Insert,), "Championship results", self.championship_results)
        # [confirmed: t156-229-tournament-finals.png, t156-230-tournament-championship.png; M244-G4C-05 step 9,
        # m244-world-finals-bracket.png] The opening stage's Qualifying and Championship displays print no "Hit Ins
        # for Championship results" line; the World Cup bracket's Finals display does. The key is shown there only.
        self.ins_key = self.bindings[-1]
        self.ins_key.shown = self._shows_championship_results()
        last_on_the_bar(self, self.escape_text)
        self._build()
        self._show()

    def _build(self):
        """[designed: owner, 2026-12-26, #1241; T418; confirmed: 1771:958D, t156-227-tournament-europe.png] The original's page: the competition's banner, the group's table and
        its matches or the bracket, and the page's choices in their boxes, which a click takes too."""
        page = self.area = PanelPage(self._sheet(), "tournamentBody")
        self.body_layout.addWidget(page, 1)
        self.banner = page.put(PanelBanner(), panels.RESULTS_BANNER, 0, PanelBanner.COLS, PanelBanner.ROWS)
        self.letter = page.write(*panels.GROUP_LETTER, 1)
        self.table_rows = [TableRow(page, panels.GROUP_ROWS + i) for i in range(4)]
        match = lambda row: MatchText(page, row, panels.GROUP_HOME, panels.GROUP_V, panels.GROUP_AWAY)
        (first, step), (final, wide) = panels.GROUP_MATCHES, panels.FINALS_MATCHES
        self.match_rows = [match(first + i * step) for i in range(MATCH_ROWS)]
        self.final_rows = [match(final + i * wide) for i in range(6)]
        self.display_tabs = [PageTab(page, place, words, lambda i=i: self.choose_display(i)) for i, (place, words) in enumerate(zip(panels.DISPLAY_TABS, DISPLAYS))]
        self.continent_tabs = [PageTab(page, panels.CONTINENT_TABS[number], words, lambda i=i: self.choose_continent(i)) for i, (number, words) in enumerate(TABS)]
        self.group_name = ""
        self.note = FootNote(page, NOTE_ROW, 90)
        self.message_label = self.note

    def _sheet(self):
        return panels.tournament(self.display, other="championship" if self._shows_championship_results() else None)

    # What is shown.
    def continent(self):
        return TABS[self.tab][0]

    def _initial_display(self):
        return 0

    def _group_view(self):
        return self.view if self.display == 0 else None

    def _group_region(self):
        return self.continent()

    def shown_group(self):
        """The group on screen, from the model's view, or None (not reached yet)."""
        view = self._group_view()
        if view is None:
            return None
        return next((g for g in view["groups"]
                     if g["continent"] == self._group_region() and g["group"] == self.group + 1), None)

    def _managed_country(self):
        return self.model.state.managed_country

    def _empty_panel(self):
        display = DISPLAYS[self.display]
        return f"{display} · {NOT_REACHED}", NO_GROUPS if self.display == 0 else LATER.format(display=display)

    def _group_phase(self, group):
        return ("World Cup qualifying" if self.view["stage"] >= 5
                else CHAMPIONSHIPS[group["continent"]].split()[0].lower() + " qualifying")

    def _group_count(self):
        return GROUPS

    def _phase_colour(self):
        """The banner's phase in another colour than yellow, where a display prints it so (T313); None for yellow."""
        return None

    def _ink(self, country):
        """[confirmed: 1771:0E24] White for the manager's own country, its continent's colour for another."""
        return panels.country_ink(country, country == self._managed_country()) if country else 14

    def _show(self):
        self.area.show_sheet(self._sheet())
        for i, tab in enumerate(self.display_tabs):
            tab.set_on(i == self.display and tab.isEnabled())
        for i, tab in enumerate(self.continent_tabs):
            tab.set_on(i == self.tab and tab.isEnabled())
        self.banner.show_banner(self.model.competition(self.continent(), None if self.display == 0 else "FINALS"), "",
                                phase_colour=self._phase_colour())
        group = self.shown_group()
        self.group_name, note = "", ""
        if group is None:
            heading, note = self._empty_panel()
            self.group_name = heading.lower()
        else:
            self.group_name = f"group {LETTERS[group['group'] - 1]} · {self._group_phase(group)}".lower()
        self.letter.setText(LETTERS[self.group] if self.display < 2 else "")
        teams = group["rows"] if group else ()
        for i, row in enumerate(self.table_rows):
            data = teams[i] if i < len(teams) else None
            row.set(("",) * 8 if data is None else tuple(str(data[key]) for key in ("name", "played", "won", "drawn", "lost", "goals_for", "goals_against", "points")),
                    self._ink(data["country"]) if data else 14)
        played = group["matches"] if group else ()
        short = self.display == 1
        for rows, matches in ((self.match_rows, () if short else played), (self.final_rows, played if short else ())):
            for i, row in enumerate(rows):
                if i < len(matches):
                    match = matches[i]
                    row.set(match["first_name"], match["second_name"], match["score"], (self._ink(match["first"]), self._ink(match["second"])))
                elif row.first.text():
                    row.set()
        self.note.setText(self.message or note)

    def table(self):
        """The table as it reads: (team, P, W, D, L, F, A, T) per row; [] when not reached, an empty table included [T403]."""
        return [tuple(row.texts()) for row in self.table_rows if any(row.texts())]

    def matches(self):
        return [tuple(row.texts()) for row in self.match_rows + self.final_rows if not row.isHidden()]

    # The keys.
    def move_group(self, step):
        self.group = max(0, min(self.group + step, self._group_count() - 1))
        self.message = ""
        self._show()

    def next_continent(self):
        self.choose_continent((self.tab + 1) % len(TABS))

    def choose_continent(self, i):
        self.tab = i
        self.message = ""
        self._show()

    def move_display(self, step):
        self.choose_display(max(0, min(self.display + step, len(DISPLAYS) - 1)))

    def choose_display(self, i):
        self.display = i
        if self.group >= self._group_count():
            self.group = 0
        self.ins_key.shown = self._shows_championship_results()
        self._refresh_bar()
        self.message = ""
        self._show()

    def _shows_championship_results(self):
        return self.display == DISPLAYS.index("Finals")

    def championship_results(self):
        self.message = INS
        self._show()
