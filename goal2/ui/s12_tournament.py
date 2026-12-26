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

import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout

from goal2.desktop.model import CHAMPIONSHIPS
from goal2.ui import theme
from goal2.ui.screen import Clickable, Screen, label, set_para
from goal2.ui.squad_card import colour, last_on_the_bar

BANNER_COLS = 50     # [designed: T297] the cells between the corner and `RESULTS`
DISPLAYS = ("Qualifying", "Finals", "Championship")   # [confirmed: t156-227, the display buttons]
# (continent number, tab) in the tabs' order. [confirmed: t156-227's continent buttons; F007 numbers 1..4 Europe,
# America, Africa, Asia]
TABS = ((1, "Europe"), (3, "Africa"), (2, "Americas"), (4, "Asia"))
GROUPS = 8   # [confirmed: F023 §3, eight groups per continent]
LETTERS = "ABCDEFGH"   # [confirmed: t156-227 "Group C"]
TABLE = (17, 4, 4, 4, 4, 4, 4, 4)   # team, P W D L F A T [designed: s12-tournament.html]
MATCH = (17, 10, 17)   # first side, score or v, second side
MATCH_ROWS = 12   # [confirmed: F023 §3, a double round robin of four: twelve matches; t156-227 lists twelve]
BODY_ROWS = theme.ROWS - 2   # [designed: owner, 2026-11-28, #673; T248] no title bar: the corner block takes its row
# [confirmed: m244-world-qualifying-a.png, t156-230-tournament-championship.png; designed: owner, 2026-12-05, #1077; T321]
# The display tabs at the foot on the right and the continent tabs at the foot on the left, as the original's buttons
# are; their cues on the row above them (T278: a cue stays with its control); the frames between the band and the cues.
TABS_AT = BODY_ROWS - 2      # the tabs' row, 24: a row under them before the key line
HINTS_AT = TABS_AT - 1       # the cues' row, 23
LIST_AT = 6                  # the two frames' first row, under the top band: the corner block is five rows and a cell
LIST_ROWS = HINTS_AT - LIST_AT - 1   # the frames' inner rows: 16, a rule row each above them
DISPLAY_TABS_AT, CONTINENT_TABS_AT = 45, 0   # the display tabs on the right, the continent tabs on the left
NOT_REACHED = "not reached yet"
LATER = ("The {display} display is not reached yet: this route plays only the opening stage until T170, and keeps "
         "no finals.")
NO_GROUPS = "This route keeps no groups for this stage yet: not reached yet (T170)."
INS = "The Championship results come with a World Cup bracket, which this route does not reach yet (T170)."


class Tab(Clickable):
    """A tab, as the mockup's `.btn`, highlighted as the original's selected button."""

    def __init__(self, text, handler):
        super().__init__("option")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 14, 6)
        self.text_label = label(text, "optionText")
        layout.addWidget(self.text_label)
        self.setProperty("on", False)
        self.clicked.connect(handler)

    def set_on(self, on):
        self.setProperty("on", bool(on))
        from goal2.ui.start_look import refresh
        refresh(self)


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
        self.home_continent = continent   # [T382] the managed country's continent: its countries are drawn in yellow
        self.tab = next(i for i, (number, _) in enumerate(TABS) if number == continent)
        self.group = own["group"] - 1 if own else 0
        self.message = ""
        # [confirmed: m244-tournament-group-f.png; designed: owner, 2026-12-02, #1035; T297] the hub's line-art banner
        from goal2.ui.competition_banner import CompetitionBanner
        self.banner = CompetitionBanner(BANNER_COLS)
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
        """[designed: owner, #667; T213; T248] The original's top band (the corner block, the competition's banner and
        `RESULTS` in outline), the table and the twelve matches in two framed cell columns under it, then the tabs at the
        foot with their cues above them [T321]."""
        from goal2.ui.cells import Cells, CellPara, CellLabel, FittedCellLabel
        from goal2.ui.cell_parts import CellTableRow
        from goal2.ui.corner_block import CornerBlock
        from goal2.ui.country_parts import framed
        from goal2.ui.stencil import StencilTitle
        body = Cells(90, BODY_ROWS, "tournamentBody")
        self.body_area = body
        self.body_layout.addWidget(body, 1)
        # [confirmed: m244-tournament-group-f.png, m244-world-qualifying-a.png] the corner block at the top left, the
        # competition's banner beside it, `RESULTS` in outline at the top right.
        self.corner = CornerBlock()
        body.put(self.corner, 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        body.put(self.banner, CornerBlock.COLS + 1, 0, BANNER_COLS, CornerBlock.ROWS)
        self.stencil = StencilTitle("RESULTS", 3, columns=22)
        body.put(self.stencil, 66, 1, 22, 3)
        # [designed: #679, T278] Keep the navigation cues together with their controls.
        self.display_hint = FittedCellLabel("Use ←→ to select display", "hint")
        self.continent_hint = FittedCellLabel("Space selects continent", "hint")
        for hint, column in ((self.display_hint, DISPLAY_TABS_AT), (self.continent_hint, CONTINENT_TABS_AT)):
            colour(hint, theme.KEY_HINT)
            body.put(hint, column, HINTS_AT, 30)
        self.display_tabs = []
        self.continent_tabs = []
        for labels, store, start, step, width, choose in (
                (DISPLAYS,self.display_tabs,DISPLAY_TABS_AT,15,15,self.choose_display),
                ([name for _,name in TABS],self.continent_tabs,CONTINENT_TABS_AT,11,11,self.choose_continent)):
            for i, text in enumerate(labels):
                tab = Tab(text, lambda i=i, choose=choose: choose(i))
                tab.setObjectName("gridLine")
                tab.layout().setContentsMargins(0,0,0,0)
                old = tab.text_label
                tab.layout().removeWidget(old)
                old.setParent(None)
                old.deleteLater()
                tab.text_label = CellLabel(text,"optionText")
                tab.layout().addWidget(tab.text_label)
                body.put(tab,start+i*step,TABS_AT,width)
                store.append(tab)
        table, inner = framed("", 45, LIST_ROWS)
        self.table_panel = table
        self.table_area = inner
        self.table_heading = table.rule
        self.header = CellTableRow(-1,TABLE)
        self.header.set(("team","P","W","D","L","F","A","T"),(theme.HEADING,)*8)
        self.header.setCursor(Qt.CursorShape.ArrowCursor)
        self._centre(self.header)
        inner.put(self.header,0,0,45)
        self.table_rows = []
        for i in range(4):
            row = CellTableRow(i,TABLE)
            row.setCursor(Qt.CursorShape.ArrowCursor)
            self._centre(row)
            inner.put(row,0,i+1,45)   # [designed: T248] four teams in four consecutive rows, as the original's table
            self.table_rows.append(row)
        self.group_hint = FittedCellLabel("Use ↑↓ to select group", "hint")
        colour(self.group_hint, theme.KEY_HINT)
        inner.put(self.group_hint, 1, 6, 43)
        self.note = CellPara("", "sub")
        inner.put(self.note,0,13,45,3)
        self.message_label = CellPara("","sub")
        colour(self.message_label,theme.VALUE)
        inner.put(self.message_label,0,10,45,3)
        body.put(table,0,LIST_AT,45,LIST_ROWS+1)
        matches, inner = framed("",44,LIST_ROWS)
        self.matches_panel = matches
        self.matches_area = inner
        self.matches_heading = matches.rule
        self.match_rows = []
        for i in range(MATCH_ROWS):
            row = CellTableRow(i,MATCH,aligns=(Qt.AlignmentFlag.AlignRight,Qt.AlignmentFlag.AlignHCenter,None))
            row.setCursor(Qt.CursorShape.ArrowCursor)
            inner.put(row,0,i+1,44)   # [designed: T248] the group's matches in consecutive rows
            self.match_rows.append(row)
        body.put(matches,46,LIST_AT,44,LIST_ROWS+1)

    @staticmethod
    def _centre(row):
        for cell in row.cells[1:]:
            cell.setAlignment(Qt.AlignmentFlag.AlignCenter)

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

    def _group_note(self, group):
        return f"Group {group['group']} of {self._group_count()}"

    def _phase_colour(self):
        """The banner's phase in another colour than yellow, where a display prints it so (T313); None for yellow."""
        return None

    def _show(self):
        for i, tab in enumerate(self.display_tabs):
            tab.set_on(i == self.display)
        for i, tab in enumerate(self.continent_tabs):
            tab.set_on(i == self.tab)
        banner = self.model.competition(self.continent(), None if self.display == 0 else "FINALS")
        self.banner.show_banner(banner, "", phase_colour=self._phase_colour())
        group = self.shown_group()
        self.group_hint.setVisible(group is not None and self._group_count() > 1)
        own = self._managed_country()
        if group is None:
            self.table_area.move(self.note,0,3,45,5)
            self.table_area.move(self.message_label,0,10,45,6)
            heading, note = self._empty_panel()
            self.table_heading.setText(heading.upper())
            self.matches_heading.setText("MATCHES")
            self.header.hide()
            for row in self.table_rows + self.match_rows:
                row.hide()
            set_para(self.note, note)
        else:
            self.table_area.move(self.note,0,13,45,3)
            self.table_area.move(self.message_label,0,10,45,3)
            letter = LETTERS[group["group"] - 1]
            what = self._group_phase(group)
            self.table_heading.setText(f"GROUP {letter} · {what}".upper())
            self.matches_heading.setText(f"GROUP {letter} MATCHES")
            self.header.show()
            # [confirmed: t156-227-tournament-europe.png, t156-228-tournament-americas.png, m244-tournament-group-f.png,
            # m244-tournament-group-g.png] the managed country in white, the other countries of its continent in yellow,
            # another continent's in cyan [T382]
            others = theme.VALUE if self.continent() == getattr(self, "home_continent", None) else theme.HEADING
            name_tone = lambda country: theme.TEXT_BRIGHT if country == own else others
            for row, data in zip(self.table_rows, group["rows"]):
                tone = name_tone(data["country"])
                row.set((data["name"], str(data["played"]), str(data["won"]), str(data["drawn"]), str(data["lost"]),
                         str(data["goals_for"]), str(data["goals_against"]), str(data["points"])),
                        (tone,) * len(TABLE))
                row.show()
            for row in self.table_rows[len(group["rows"]):]:   # [T403] a group whose places are not decided: an empty table
                row.set(("",) * len(TABLE))
            for i, row in enumerate(self.match_rows):
                if i >= len(group["matches"]):
                    row.hide()
                    continue
                match = group["matches"][i]
                score = "v" if match["score"] is None else f"{match['score'][0]}–{match['score'][1]}"
                row.set((match["first_name"], score, match["second_name"]),
                        (name_tone(match["first"]), theme.TEXT_BRIGHT if match["score"] else theme.TEXT_NORMAL,
                         name_tone(match["second"])))
                row.show()
            set_para(self.note, self._group_note(group))
        set_para(self.message_label, self.message)

    def table(self):
        """The table as it reads: (team, P, W, D, L, F, A, T) per row; [] when not reached, an empty table included [T403]."""
        return [tuple(row.texts()) for row in self.table_rows if not row.isHidden() and any(row.texts())]

    def matches(self):
        return [tuple(row.texts()) for row in self.match_rows if not row.isHidden()]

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
        set_para(self.message_label, INS)


def banner_text(banner):
    """The banner as rich text: the year in yellow, the name in the banner's light red, the phase in yellow, as the
    mockup draws it [designed: s12-tournament.html, s06-hub.html]."""
    if banner is None:
        return ""
    year = f'<span style="color:{theme.VALUE}">{banner["year"]}</span> '
    name = f'<span style="color:{theme.TITLE_BANNER}">{html.escape(banner["name"])}</span>'
    phase = (f' <span style="color:{theme.TEXT_NORMAL}">·</span> <span style="color:{theme.VALUE}">'
             f'{html.escape(banner["phase"])}</span>' if banner["phase"] else "")
    return year + name + phase
