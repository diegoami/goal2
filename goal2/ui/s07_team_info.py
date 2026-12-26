"""S07 Team info: check out all the competitors.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S07 and its mockup s07-team-info.html; T164, #538] S04's
card (`goal2.ui.s04_country.CountryCard`) for any country of the open career, beside the country list, the next
opponent marked [confirmed: M244-G4C-05 steps 2–6, docs/original-game/images/m244-team-info-2030.png, "Check out all
the competitors"]:

- **↑↓** the country, **←→** the next or previous group of 16, as S04's list; **Ins** world or continental ranking,
  the list in that ranking's order (`s04_country.ordered`, #559). It opens on the world ranking, as the capture and
  the mockup show it, with the cursor on the next opponent, as the mockup draws it.
- **Space** the country's twenty, read only (T165's card: `s04_country.PlayersScreen`).
- **T** its tactics: for your own country S10 Team tactics, the screen the desk's T opens; for any other country its
  eight lines read only (`CountryTacticsScreen`) [designed: T164: only your own tactics are yours to change].
- **Enter** its fixtures: S11 with that country's coming fixtures (T178, #560); Esc there returns here.
- **Esc** back to the desk. A click on a country highlights it, as ↑↓ do [designed: owner, 2026-11-03, #526].

Everything is read from the career (`DesktopModel.countries`, `goal2.game.country_card.card`); this screen changes
nothing [designed: owner, 2026-11-03, #527 D2].
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer

from goal2.game.country_card import card as country_card
from goal2.ui import theme
from goal2.ui.cell_parts import CellTableRow
from goal2.ui.cells import CellPara, Cells, FittedCellLabel
from goal2.ui.corner_block import CornerBlock
from goal2.ui.country_parts import framed
from goal2.ui.frame import DASH
from goal2.ui.list_keys import bind_page_keys, turn_page
from goal2.ui.s04_country import (BODY_COLS, GROUP, LIST_AT, LIST_COLS, PREVIEW_MS, CountryCard, PlayersScreen,
                                  RuledCountryCard, averages, ordered)
from goal2.ui.s06_desk import next_match
from goal2.ui.screen import Screen
from goal2.ui.squad_card import colour

MARK = "next opponent"   # [designed: s07-team-info.html]
MARK_COLS = len(MARK)
NAME_COLS = LIST_COLS - MARK_COLS - 1


class TeamInfoScreen(Screen):
    GRID = True   # [designed: T211b] laid out on the 16 x 32 grid, no card
    title = "team info"
    escape_text = "desk"
    shows_title_bar = False  # [designed: #673, T253] The screen name sits in the corner block's band.

    def __init__(self, window, model):
        super().__init__(window)
        self.model = model
        self.continental = False
        self.order = self._ranked()
        managed, self.opponent = self._entry_countries()
        start = self.opponent if self.opponent is not None else managed
        self.index = next(i for i, c in enumerate(self.order) if c[0] == start)
        self.previewed = None
        self.card = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(PREVIEW_MS)
        self.timer.timeout.connect(self.preview)
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        bind_page_keys(self, self.jump)
        self.bind((Qt.Key.Key_Left,), "", lambda: self.group(-1), captions=("←",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.group(1), captions=("→",), shown=False)
        self.bind((), "country", None, captions=("↑", "↓", "←", "→"))
        self.bind((Qt.Key.Key_Insert,), "world / continental rank", self.toggle_rank)
        self.bind((Qt.Key.Key_Space,), "players", self.players)
        self.bind((Qt.Key.Key_T,), "tactics", self.tactics)
        esc = next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)
        self.bindings.remove(esc)
        self.bindings.append(esc)
        self._refresh_bar()
        self._build()
        # [designed: #862; M244-G4C-05 step 3] The selection already names the country.
        self.enter_text.reserve = len("Fixtures") + 1
        self.set_enter("Fixtures", self.fixtures)
        self.preview()
        self._show()

    def _build(self):
        """[designed: #673, T253] Keep the complete card and country list below the identity band."""
        card_at = CornerBlock.ROWS
        body = Cells(BODY_COLS, theme.ROWS - self.KEY_ROWS, "teamBody")
        self.body_layout.addWidget(body, 1)
        self.area = body
        body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        title_at, hints_at = CornerBlock.COLS + 1, 36
        body.text(self.title, "h1", title_at, 2, hints_at - title_at - 1)
        # [designed: #679, T277] Use the top band for the cues and keep all rows in the card and rankings.
        self.navigation_hint = CellPara("Use ←→↑↓ to select\n\nEnter for fixtures\n\nEsc to exit", "hint", fit_width=True)
        colour(self.navigation_hint, theme.KEY_HINT)
        body.put(self.navigation_hint, hints_at, 0, LIST_AT - hints_at - 1, card_at)
        self.rank_hint = FittedCellLabel("Ins swaps world/continental", "hint")
        self.rank_hint.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        colour(self.rank_hint, theme.KEY_HINT)
        body.put(self.rank_hint, LIST_AT, 2, LIST_COLS)
        # [confirmed: m244-team-info-2030.png; designed: owner, 2026-12-02, #862; T295] the original's ruled card
        self.card_view = RuledCountryCard(family=self.window_.family)
        body.put(self.card_view, 0, card_at, CountryCard.COLS, CountryCard.ROWS)
        self.countries_frame, inner = framed("world ranking", LIST_COLS, GROUP + 1)
        self.rows = []
        for i in range(GROUP):
            row = CellTableRow(i, (NAME_COLS, MARK_COLS), gaps=(0, 1), plain=True, label_type=FittedCellLabel)
            row.chosen.connect(self.click_row)
            inner.put(row, 0, i, LIST_COLS)
            self.rows.append(row)
        self.group_note = inner.text("", "sub", 1, GROUP, LIST_COLS - 2)
        body.put(self.countries_frame, LIST_AT, card_at, LIST_COLS, GROUP + 2)
        self.note = CellPara("", "sub")
        colour(self.note, theme.VALUE)
        body.put(self.note, LIST_AT, card_at + GROUP + 3, LIST_COLS, 2)

    # What is shown.
    def _show(self):
        start = self.index // GROUP * GROUP
        for i, row in enumerate(self.rows):
            n, country_name = self.order[start + i][:2]
            self._show_country(row, country_name, n == self.opponent)
            row.set_on(start + i == self.index)
        ranking = "continental" if self.continental else "world"
        self.countries_frame.set_label(f"{ranking} ranking")
        self.group_note.setText(f"{start + 1}–{start + GROUP} of {len(self.order)}")
        self._show_card()

    @staticmethod
    def _show_country(row, name, next_opponent):
        """[designed: #862; m244-team-info-2030.png] Fill the row after the name, leaving the opponent cue readable."""
        if next_opponent:
            name_width, detail_width = NAME_COLS, MARK_COLS
            detail, tone = MARK, theme.VALUE
        else:
            name_width = len(name)
            detail_width = LIST_COLS - name_width - 3
            detail, tone = DASH * detail_width, theme.FRAME_DARK
        row.area.move(row.cells[0], 0, 0, name_width)
        row.area.move(row.cells[1], name_width + 1, 0, detail_width)
        row.set_cells((name, detail), (theme.TEXT_BRIGHT, tone))

    def _show_card(self):
        if self.card is not None:
            self.card_view.set_card(self.card, self.average)

    def _ranked(self):
        return ordered(self.model.countries(), self.continental)

    def _entry_countries(self):
        opponent, _ = next_match(self.model)
        return self.model.state.managed_country, opponent

    def _card_data(self, number):
        state = self.model.state
        card = country_card(state, number, self.model.goaldat)
        words = state.managed_squad if number == state.managed_country else card["players"]
        return card, averages(state, words)

    def preview(self):
        """The highlighted country's card from the career's state."""
        self.timer.stop()
        number = self.order[self.index][0]
        if self.previewed == number:
            return
        self.card, self.average = self._card_data(number)
        self.previewed = number
        self._show_card()

    def settle(self):
        """The card for the highlighted country now (the preview's pause skipped)."""
        self.preview()

    def chosen(self):
        """(number, name) of the highlighted country."""
        return self.order[self.index][:2]

    def visible_names(self):
        return [row.cells[0].text() for row in self.rows]

    def marks(self):
        return [MARK if row.cells[1].text() == MARK else "" for row in self.rows]

    def say(self, text):
        self.note.setText(text)

    # The keys.
    def move(self, step):
        self.index = max(0, min(self.index + step, len(self.order) - 1))
        self.say("")
        self.timer.start()
        self._show()

    def group(self, step):
        groups = len(self.order) // GROUP
        group = max(0, min(self.index // GROUP + step, groups - 1))
        self.index = group * GROUP + self.index % GROUP
        self.say("")
        self.timer.start()
        self._show()

    def jump(self, key):
        """PgUp, PgDn, Home and End. [T402, #1228]"""
        self.index = turn_page(self.index, GROUP, len(self.order), key)
        self.say("")
        self.timer.start()
        self._show()

    def click_row(self, i):
        self.index = self.index // GROUP * GROUP + i
        self.say("")
        self.timer.start()
        self._show()

    def toggle_rank(self):
        """Ins: the other ranking; the highlight stays on the same country."""
        number = self.order[self.index][0]
        self.continental = not self.continental
        self.order = self._ranked()
        self.index = next(i for i, c in enumerate(self.order) if c[0] == number)
        self._show()

    def players(self):
        self.settle()
        number, name = self.chosen()
        return self.window_.push(TeamPlayersScreen(self.window_, self.model, name, country=number))

    def tactics(self):
        self.settle()
        number, _ = self.chosen()
        if number == self.model.state.managed_country:
            from goal2.ui.s10_team_tactics import open_team_tactics
            return open_team_tactics(self.window_, self.model, back="team info")
        return self.window_.push(CountryTacticsScreen(self.window_, self.model, number))

    def fixtures(self):
        """Enter: S11 with the highlighted country's coming fixtures (T178, #560)."""
        from goal2.ui.s11_fixtures import FixturesScreen
        self.settle()
        return self.window_.push(FixturesScreen(self.window_, self.model, country=self.chosen()[0], back="team info"))

    def shown(self):
        """Back from S10 or the players: the card again (your own tactics may have changed)."""
        self.previewed = None
        self.preview()


class TeamPlayersScreen(PlayersScreen):
    """S07's Space: the country's twenty, read only, on T165's card."""
    GRID = True   # [designed: owner, #667; T212b]
    title = "team info · players"
    pre_game = False



class CountryTacticsScreen(Screen):
    """S07's T: another country's eight lines, read only, beside its twenty."""
    GRID = True   # [designed: owner, #667; T212b]
    # [confirmed: F010, the team tactics screen's order DS:6BBF; the words of goal2.game.country_card, F008]
    title = "team info · tactics"
    # [derived: team-tactics.png, m244-team-tactics.png; S10, T250/T254] The original's tactics page carries the corner
    # at the top left and `Tactics` over the right-hand column. [designed: #673, #674, T289] This read-only page takes
    # the same identity as the team's own (S10), so the player recognizes the page in either role.
    shows_title_bar = False

    def __init__(self, window, model, country):
        super().__init__(window)
        c, values, roster = self._read_data(model, country)
        from goal2.ui.cell_parts import CellTableRow, GridStrip
        from goal2.ui.s10_team_tactics import STRIP_AT, STRIP_COLS, TITLE_ROWS
        from goal2.ui.stencil import StencilTitle
        body = Cells(90, theme.ROWS - self.KEY_ROWS, "countryTacticsBody")
        self.body_layout.addWidget(body, 1)
        body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        team_at = CornerBlock.COLS + 1
        head, inner = framed("team", 69 - team_at, 2)
        inner.text(c["name"], "h1", 0, 0, 22)
        note = CellPara(f"formation {c['formation']} · read only", "sub")
        inner.put(note, 23, 0, 69 - team_at - 23, 2)
        body.put(head, team_at, 0, 69 - team_at, 3)
        self.rows = []
        for heading, first, count, at in (("team tactics", 0, 3, 5), ("player defaults", 3, 5, 12)):
            frame, inner = framed(heading, 69, count * 2)
            for index in range(first, first + count):
                line = CellTableRow(-1, (17, 34), aligns=(None, Qt.AlignmentFlag.AlignHCenter), gaps=(17, 1))
                line.set(values[index], (theme.TEXT_BRIGHT, theme.TEXT_BRIGHT))
                line.setCursor(Qt.CursorShape.ArrowCursor)
                inner.put(line, 0, 2 * (index - first), 69)
                self.rows.append(line)
            body.put(frame, 0, at, 69, count * 2 + 1)
        footer = body.text("only your own tactics are yours to change", "sub", 0, 24, 69)
        footer.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.stencil = StencilTitle("Tactics", TITLE_ROWS, columns=STRIP_COLS)
        body.put(self.stencil, STRIP_AT + 1, 0, STRIP_COLS - 2, TITLE_ROWS)   # a cell clear of the column's edges
        self.strip = GridStrip(cols=STRIP_COLS)
        self.strip.show_rows(c["name"], roster, -1, True)
        for row in self.strip.rows:
            row.setCursor(Qt.CursorShape.ArrowCursor)
        body.put(self.strip, STRIP_AT, TITLE_ROWS, STRIP_COLS, 22)

    @staticmethod
    def _read_data(model, country):
        from goal2.game.player_card import card as player_card
        from goal2.ui.s10_team_tactics import LINES, words
        state = model.state
        card = country_card(state, country, model.goaldat)
        tactics = state.countries[country][0x2D]   # [confirmed: F010] the country's tactics +0x2D
        values = [(name, words(state, element)[tactics >> (element - 1) & 1]) for name, element in LINES]
        cards = [player_card(state, word, model.goaldat) for word in card["players"]]
        roster = [(p["role"], p["line"], p["full_name"]) for p in cards]
        return card, values, roster

    def lines(self):
        return [tuple(row.texts()) for row in self.rows]
