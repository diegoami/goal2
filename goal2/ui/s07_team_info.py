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
from goal2.ui import panels
from goal2.ui.list_keys import bind_page_keys, turn_page
from goal2.ui.panel_parts import FootNote, PanelCountries, PanelPage, PanelStrip, PanelTeamCard, country_ink
from goal2.ui.s04_country import GROUP, PREVIEW_MS, PlayersScreen, averages, ordered
from goal2.ui.s06_desk import next_match
from goal2.ui.screen import Screen

MARK = "opponent"        # [designed: s07-team-info.html; T414] the next one, beside the list
NOTE_COLS = panels.STRIP_AT - 1


class TeamInfoScreen(Screen):
    GRID = True   # [designed: T211b] laid out on the 16 x 32 grid, no card
    title = "team info"
    escape_text = "desk"
    sheet = "competitors"
    shows_title_bar = False  # [designed: #673, T253] The original's words name the screen.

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
        """[designed: owner, 2026-12-26, #1241; T414; confirmed: 1771:26B9, m244-team-info-2030.png] The original's screen: *Check out all the competitors*, the team's
        card and the ranking's sixteen. The line-up and the place in the ranking stand under the card, where the original has nothing."""
        page = self.area = PanelPage(panels.countries(self.sheet), "teamBody")
        self.body_layout.addWidget(page, 1)
        self.card_view = page.put(PanelTeamCard(), 0, panels.CARD_ROW, PanelTeamCard.COLS, PanelTeamCard.ROWS)
        self.countries = PanelCountries(page, self.click_row)
        self.rows = self.countries.rows
        self.role_codes = page.text("", "sub", 0, 24, NOTE_COLS)
        self.role_codes.setTextFormat(Qt.TextFormat.RichText)
        self.group_note = page.text("", "sub", panels.STRIP_AT + 1, 24, panels.LIST_COLS)
        self.note = FootNote(page, 25, NOTE_COLS)

    # What is shown.
    def _show(self):
        start = self.index // GROUP * GROUP
        managed = self._entry_countries()[0]
        for i, row in enumerate(self.rows):
            number, country_name, _, continent = self.order[start + i][:4]
            row.set(country_name, country_ink(continent, number == managed), MARK if number == self.opponent else "")
            row.set_on(start + i == self.index)
        self.countries.show_order(self.continental)
        self.group_note.setText(f"{start + 1}–{start + GROUP} of {len(self.order)}")
        self._show_card()

    def _show_card(self):
        if self.card is not None:
            from goal2.ui.s04_country import CODE_LINE, coloured_codes
            self.card_view.set_card(self.card, managed=self.previewed == self._entry_countries()[0])
            self.role_codes.setText("line-up " + coloured_codes((code, CODE_LINE.get(code, "unknown")) for code in self.card["eleven"]))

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
        return [row.name.text() for row in self.rows]

    def marks(self):
        return [row.mark.text() for row in self.rows]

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
        card, roster, managed = self._read_data(model, country)
        self.area = page = PanelPage(panels.tactics_to_look_at(22 if len(roster) > 20 else 20), "countryTacticsBody")
        self.body_layout.addWidget(page, 1)
        self.card_view = page.put(PanelTeamCard(), 0, panels.CARD_ROW, PanelTeamCard.COLS, PanelTeamCard.ROWS)
        self.card_view.set_card(card, managed=managed)
        page.text("read only: only your own tactics are yours to change", "sub", 0, 25, NOTE_COLS)
        self.strip = PanelStrip(page, 22 if len(roster) > 20 else 20)
        self.strip.show_rows(card["name"], roster, -1, True)
        for row in self.strip.rows:
            row.setCursor(Qt.CursorShape.ArrowCursor)

    @staticmethod
    def _read_data(model, country):
        from goal2.game.player_card import card as player_card
        from goal2.ui.s10_team_tactics import LINES, words
        from goal2.game.player_card import card as player_card
        state = model.state
        card = country_card(state, country, model.goaldat)
        cards = [player_card(state, word, model.goaldat) for word in card["players"]]
        return card, [(p["role"], p["line"], p["full_name"]) for p in cards], country == state.managed_country

    def lines(self):
        """The eight lines as they read: (line, now)."""
        return [(name, value.text()) for name, value in self.card_view.lines.items()]
