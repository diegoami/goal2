"""S06 The manager's desk: the landing page and home of an open career.

[designed: owner, 2026-11-03, #526 decision 1; docs/design/ui-2026-11, S06 and its mockup s06-hub.html; T164, #538]
After a new career (S04) or a load (S02) the player lands here, and every management screen returns here with Esc.
Everything the original's hub offers is on this page, nothing behind another screen [confirmed: T156-R1 step 13,
docs/original-game/images/t156-013-hub.png]:

- the manager (name; *rating unknown*, as the original shows a new manager's and as the mockup draws it: the Python
  route keeps no rating), the team with its world and continental rankings, the next opponents with theirs and the
  match's kind, the managers, and the twenty with their role codes, the eleven above the bench;
- the six options, in the original's order: *team info* (S07), *fixture list* (S11), *tournament* (S12), *history*
  (S13), *select squad* (Space, S08) and *play next game*. The cursor starts on *team info*, ↑↓ move it, Enter opens
  the option, a click on an option does the same [confirmed: T156-R1 steps 13, 36–41];
- **T** team tactics (S10), **Space** select squad (S08), **F1** help (S22); **F3** load a saved goal, **F4** load a
  saved summary, **F7** save, **F10** quit [confirmed: t156-013-hub.png, its bottom line].

[designed: T181, #575] F3 lists saved goals, F4 saved summaries. **F7** saves and **F10** quits through S21 (goal2/ui/s21_save.py), with
the save question when anything is unsaved. [designed: T168, #542]

*play next game* [designed: T167, #541]: the match day (goal2/ui/match_day.py), the original's screens in its order:
S14 the round, S15 the match menu, S16 the captain, S17 the pitch, S20 the boards, then the round's remaining results
and this desk again, with the result in the status line. A friendly and a qualifier alike (T176). The desk closes the
match day's bridges when the window closes (`closing`), and with them the engine process.

The banner names the competition as the original's hub does, *European Championship · QUALIFYING* and the year for a
European country (`DesktopModel.competition`, #563) [confirmed: t156-013-hub.png], in the original's own letters
(goal2/ui/panel_parts.py `PanelBanner`; T410).

[designed: owner decision 14, #526] *re-import data*, a goal2 addition, opens S01 over the data folder (to add
GOAL.HLP later); Esc there returns to the desk. It is the last option, after the original's six and set apart under
a "goal2 addition" tag, so ↑↓ reach it and no key is added.

The next match says home or away after its kind, as the original's hub (*friendly away*): the home side is the
fixture's side B (`DesktopModel.home`, `venue`) [confirmed: F031 "Venue", 000E:724A; #562].

Two more goal2 additions, today's extras the original lacks, sit beside it under the same tag [designed: owner, §6
item 18 (docs/design/ui-2026-11, 2026-11-03); T177, #557], options reached by ↑↓ and Enter or a click, so no key of the
original's hub changes meaning:
- *manager's name* opens a name line in the manager's box, 14 characters at most, as S04's (`MANAGER_MAX`): typing and
  Backspace edit it, **Enter** gives the name through `DesktopModel.rename_manager`, as today's desk's *Manager name*
  does (docs/desktop-management.md, T92), **Esc** keeps the old one. The career is then unsaved (the model's
  `unsaved`).
- *new career* goes to S03 New game over the desk, as today's Game menu's *New campaign*; with anything unsaved it
  asks S21's *Do you want to save this game?* first (`s21_save.ask_to_save`, T87's question): **Y** the name box, then
  S03; **N** S03 without saving; **Esc** stays on the desk. Esc on S03 returns to the desk and its career; a career
  started on S04 replaces it.

Everything shown is the model's (`DesktopModel.summary`, `view`, `countries`; `goal2.game.country_card.card` for the
rankings), route (b) [designed: owner, 2026-11-03, #527 D2]. The desk never saves through the model: F7 saves through
`goal2.ui.saves.write` only (S21).
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from goal2.desktop import data_setup
from goal2.desktop.model import CONTINENTS
from goal2.game.country_card import card as country_card
from goal2.game.identities import MANAGER_MAX
from goal2.ui import panels, theme
from goal2.ui.cell_parts import CellLineField
from goal2.ui.cells import CellPara, cell_w
from goal2.ui.panel_parts import INK, PanelBanner, PanelOption, PanelPage, PanelStrip
from goal2.ui.s01_import import ImportScreen, checks
from goal2.ui.screen import Screen
from goal2.ui.squad_card import colour, full_name, squad_rows

# [designed: owner, 2026-12-26, #1241; T410] The desk stands on the original's own sheet (goal2/ui/panels.py `desk`): every word at the original's row and
# column, counted from 0, the squad's strip ten columns to the right, and goal2's additions on the row under the original's last. [confirmed: opengoal2
# 98663526, news.pas `draw_manager` and `main_menu_loop`, 000E:7439]
NAME_AT, RATING_AT, TEAM_AT, OPPONENT_AT, KIND_AT, MANAGERS_AT = (7, 3), (7, 18), (10, 2), (16, 2), (21, 2), (10, 25)
KIND_COLS, RANK_AT, LEADERS = 15, 10, 15
NOTE_ROW, ADDITIONS_ROW, NOTE_COLS = 24, 25, panels.STRIP_AT - 1


_CONTINENT_INK = {name.casefold(): panels.CONTINENT_COLOUR[number] for number, name in CONTINENTS.items()}


class Ranks(dict):
    """A country's world and continental rank at the original's places, under each other, with the continent's name before the second."""

    def __init__(self, page, row):
        super().__init__()
        for i, key in enumerate(("world", "continent")):
            value = self[key] = page.text("", "value", RANK_AT, row + i, 3)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self["continent"].caption = page.text("", "sub", TEAM_AT[1], row + 1, 7)


def next_match(model):
    """(opponent's number or None, the match's kind in words) of the career's next fixture, from the model's own
    labels (`DesktopModel.fixture_label`: Friendly, Qualifier or the stage)."""
    state = model.state
    campaign = state.campaign
    if campaign is None:
        return None, "quick friendly"
    fixture = campaign.next_fixture
    if fixture is None:
        return None, "stage complete"
    opponent = fixture.side_b if fixture.side_a == state.managed_country else fixture.side_a
    # [designed: #862] The banner already names the continental competition.
    kind = model.fixture_label(fixture).split(" / ", 1)[1].lower().removeprefix("continental ")
    # [confirmed: F031 "Venue", 000E:724A; t156-013-hub.png "friendly away"] the hub's home or away (#562)
    return opponent, f"{kind} {model.venue(fixture)}"


def _tone(card):
    """The colour of a card's continent. [confirmed: 1771:0E24, `continent_colour`]"""
    return INK[_CONTINENT_INK.get(str(card["continent"]).casefold(), 7)] if card else theme.TEXT_NORMAL


class DeskScreen(Screen):
    GRID = True   # [designed: T211] laid out on the 16 x 32 grid, no card
    title = "manager's desk"
    escape_text = None   # the home: nothing under it [designed: §3 "Navigation"]
    naming = False       # the manager's name line is open [designed: T177]
    shows_title_bar = False   # [designed: owner, 2026-11-28, #673; T245] the corner block and the banner carry it
    KEY_WORDS = "cyan"   # [confirmed: t156-013-hub.png; T299] the hub's key words are cyan, its keys grey

    def __init__(self, window, model):
        super().__init__(window)
        self.model = model
        self.message = ""
        self.bind((Qt.Key.Key_F3,), 'load goal', lambda: self.recordings('goal'))
        self.bind((Qt.Key.Key_F4,), 'load summary', lambda: self.recordings('summary'))
        self.bind((Qt.Key.Key_F7,), "save", self.save)
        self.bind((Qt.Key.Key_F10,), "quit", self.quit)
        self.bind((Qt.Key.Key_T,), "team tactics", self.team_tactics)
        self._build()
        self.refresh()

    # Building.
    def _build(self):
        """[designed: owner, 2026-12-26, #1241; T410; confirmed: t156-013-hub.png] The sheet, and on it the live words."""
        page = self.area = PanelPage(panels.desk(), "deskBody")
        self.body_layout.addWidget(page, 1)
        self.banner = page.put(PanelBanner(), panels.BANNER_AT, 0, panels.BANNER_COLS, panels.BANNER_ROWS)
        self.manager = {"name": page.text("", "value", NAME_AT[1], NAME_AT[0], MANAGER_MAX), "rating": page.text("", "value", RATING_AT[1], RATING_AT[0], 15)}
        # [designed: owner, §6 item 18; T177] the name line of *manager's name*, as S04's, hidden until it opens
        self.name_field = page.put(CellLineField(MANAGER_MAX), NAME_AT[1], NAME_AT[0], MANAGER_MAX + 1)
        self.name_field.hide()
        self.team_name = page.text("", "h1", TEAM_AT[1], TEAM_AT[0], 15)
        self.team_ranks = Ranks(page, 12)
        self.opponent_name = page.text("", "h1", OPPONENT_AT[1], OPPONENT_AT[0], 15)
        self.opponent_ranks = Ranks(page, 18)
        self.opponent_kind = page.text("", "sub", KIND_AT[1], KIND_AT[0], KIND_COLS)
        self.managers = page.text("", "value", MANAGERS_AT[1], MANAGERS_AT[0], MANAGER_MAX)
        self.managers.setTextFormat(Qt.TextFormat.PlainText)
        for text, handler, enter, key, (row, cells) in zip(
                ("team info", "fixture list", "tournament", "history", "select squad", "play next game"),
                (self.team_info, self.fixture_list, self.tournament, self.history, self.select_squad, self.play_next_game),
                ("Team info", "Fixture list", "Tournament", "History", "Select squad", "Play next game"),
                (None,) * 4 + (Qt.Key.Key_Space, None), panels.DESK_OPTIONS):
            page.put(self.add_option(text, handler, key=key, enter=enter, make=PanelOption), panels.DESK_OPTION_AT - 1, row - 1, cells + 2, 3)
        self.select_squad_option = self.options[4]
        self.note = CellPara("", "sub")
        colour(self.note, theme.VALUE)
        page.put(self.note, 0, NOTE_ROW, NOTE_COLS)
        self.additions = [page.text("GOAL2 ADDITION", "tagNew", 0, ADDITIONS_ROW)]
        col = 16
        for text, handler, enter, key in (("manager's name", self.rename, "New manager's name", Qt.Key.Key_F2),
                                          ("new career", self.new_career, "New career", None), ("re-import data", self.reimport, "Re-import data", None)):
            option = self.add_option(text, handler, key=key, enter=enter, make=PanelOption, boxed=False)
            self.additions.append(page.put(option, col, ADDITIONS_ROW, len(text)))
            col += len(text) + 2
        # [T403, #1231; confirmed: opengoal2 98663526, news.pas, `main_menu_loop` 000E:7439; GOAL.HLP: "Hit F2 on the main screen"] Space opens
        # the squad and F2 the manager's name, and both leave the cursor where it is, so that Enter after them is still the option the
        # player was on.
        for binding in self.bindings:
            if binding.keys in ((Qt.Key.Key_Space,), (Qt.Key.Key_F2,)):
                binding.handler = lambda run=self.select_squad if binding.keys[0] == Qt.Key.Key_Space else self.rename: (
                    None if self.naming else run())
                binding.text = "squad" if binding.keys[0] == Qt.Key.Key_Space else "your name"
        self._refresh_bar()
        self.strip = None
        self.size_roster(panels.PLACES[0])

    def size_roster(self, count):
        """The strip's places: the original's twenty, or goal2's twenty-two."""
        count = next((places for places in panels.PLACES if places >= count), panels.PLACES[-1])
        if self.strip is not None:
            if self.strip.count == count:
                return
            self.strip.remove()
        self.area.show_sheet(panels.desk(count))
        self.strip = PanelStrip(self.area, count)
        for row in self.strip.rows:
            row.setCursor(Qt.CursorShape.ArrowCursor)   # the desk's strip is read only, as the original's

    def _show_team(self, label, row, name, tone):
        label.setText(name)
        colour(label, tone)
        self.area.lead(row, TEAM_AT[1], LEADERS, name)

    def _show_kind(self, words):
        """The next match's kind; longer words than the original's box has go on over its frame."""
        cols = max(KIND_COLS, len(words))
        self.opponent_kind.setText(words)
        self.opponent_kind.setStyleSheet(f"background: {theme.GROUND if cols > KIND_COLS else 'transparent'};")
        self.area.move(self.opponent_kind, KIND_AT[1], KIND_AT[0], cols)

    # What is shown.
    def refresh(self):
        model, state = self.model, self.model.state
        names = model.goaldat.country_names
        self.banner.show_banner(model.competition(), model.summary()["campaign"])
        self.manager["name"].setText(model.manager)
        self.manager["rating"].setText("unknown")
        own = country_card(state, state.managed_country, model.goaldat)
        self._show_team(self.team_name, TEAM_AT[0], names[state.managed_country], theme.TEXT_BRIGHT)
        self._ranks(self.team_ranks, own, managed=True)
        opponent, kind = next_match(model)
        self._show_opponent(names[opponent] if opponent is not None else "", None if opponent is None else country_card(state, opponent, model.goaldat), kind)
        self.managers.setText(model.manager)
        rows, eleven = squad_rows(model)
        self.strip.show_rows(names[state.managed_country],
                             [(r["role"], r["line"], full_name(model, r["id"])) for r in rows], -1, eleven == 11)
        self.say(self.message)

    def _show_opponent(self, name, card, kind):
        self._show_team(self.opponent_name, OPPONENT_AT[0], name, _tone(card))
        self._ranks(self.opponent_ranks, card or {"world": "", "continent": "", "continental": ""})
        self._show_kind(kind)

    @staticmethod
    def _ranks(values, card, managed=False):
        """World and continental rank, the continent's name as the caption (Europe, America…), as the original. [confirmed: 000E `draw_ranks`] The
        numbers are white for a managed country and in the continent's colour for another; the continent's name is in its colour."""
        tone = _tone(card)
        for value, words in ((values["world"], card["world"]), (values["continent"], card["continental"])):
            value.setText(str(words))
            colour(value, theme.TEXT_BRIGHT if managed else tone)
        values["continent"].caption.setText(card["continent"])
        colour(values["continent"].caption, tone)

    def say(self, text):
        """The desk's message, on the row under the sheet; a long one takes the additions' row too."""
        self.message = text
        self.note.setText(text)
        rows = 2 if len(self.note.lines(round(NOTE_COLS * cell_w(self.note)))) > 1 else 1
        self.area.move(self.note, 0, NOTE_ROW, NOTE_COLS, rows)
        for widget in self.additions:
            widget.setVisible(rows == 1)

    def shown(self):
        """Back from a screen the desk opened: read the model again (a swap, a new name, the tactics)."""
        self.message = ""
        self.refresh()

    # The name line. [designed: owner, §6 item 18; T177]
    def enter_hint_text(self):
        return "Give this name" if self.naming else super().enter_hint_text()

    def type_text(self, key, text) -> bool:
        """On the name line, printable characters and Backspace edit the name; nothing else moves."""
        if not self.naming:
            return False
        if key == Qt.Key.Key_Backspace:
            self.name_field.backspace()
            return True
        if text and len(text) == 1 and text.isprintable():
            self.name_field.type(text)
            return True
        return False

    def handle_key(self, key):
        if self.naming:
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.give_name()
            elif key == Qt.Key.Key_Escape:
                self.close_name()
            elif key == Qt.Key.Key_F1:
                return super().handle_key(key)
            return True
        return super().handle_key(key)

    def press_enter(self):
        if self.naming:
            return self.give_name()
        return super().press_enter()

    def _name_placeholder(self):
        return self.model.manager

    def _commit_name(self, text):
        return self.model.rename_manager(text)

    def rename(self):
        """*manager's name*: the name line, empty, the current name shown in it until a key is typed."""
        self.naming = True
        self.name_field.placeholder = self._name_placeholder()
        self.name_field.set_text("")
        self.name_field.set_active(True)
        self.name_field.show()
        self.manager["name"].hide()
        self.say("New manager: 14 characters maximum. Enter confirms; Esc cancels.")
        self._refresh_hint()

    def give_name(self):
        """Enter on the name line: the model's `rename_manager`, as today's desk; the career is then unsaved."""
        text = self.name_field.text.strip()
        if not text:
            return self.say("Type the manager's name first: 14 characters at most. Esc keeps the old one.")
        try:
            name = self._commit_name(text)
        except ValueError as exc:
            return self.say(str(exc))
        self.close_name()
        self.say(f"The manager is now {name}.")
        return name

    def close_name(self):
        self.naming = False
        self.name_field.set_active(False)
        self.name_field.hide()
        self.manager["name"].show()
        self.message = ""
        self.refresh()
        self._refresh_hint()

    def new_career(self):
        """*new career*: S03 over the desk, after S21's save question when anything is unsaved (T87, T168)."""
        def to_s03():
            from goal2.ui.s03_new_game import NewGameScreen
            return self.window_.push(NewGameScreen(self.window_, back="desk"))
        if self.model.unsaved:
            from goal2.ui.s21_save import ask_to_save
            return ask_to_save(self.window_, self.model, to_s03, title="new career")
        return to_s03()

    # The actions.
    def recordings(self, kind):
        from goal2.ui.replays import open_list
        return open_list(self.window_, self.model, kind)

    def play_next_game(self):
        """The match day (goal2/ui/match_day.py): S14, S15, S16, S17, S20; what stops it is said here."""
        from goal2.ui.match_day import play_next_game
        opened = play_next_game(self.window_, self.model)
        if isinstance(opened, str):
            self.say(opened)
        return opened

    def team_info(self):
        from goal2.ui.s07_team_info import TeamInfoScreen
        return self.window_.push(TeamInfoScreen(self.window_, self.model))

    def fixture_list(self):
        from goal2.ui.s11_fixtures import FixturesScreen
        return self.window_.push(FixturesScreen(self.window_, self.model))

    def tournament(self):
        from goal2.ui.s12_tournament import TournamentScreen
        return self.window_.push(TournamentScreen(self.window_, self.model))

    def history(self):
        from goal2.ui.s13_history import HistoryScreen
        return self.window_.push(HistoryScreen(self.window_, self.model))

    def select_squad(self):
        from goal2.ui.s08_squad import open_squad
        return open_squad(self.window_, self.model)

    def team_tactics(self):
        from goal2.ui.s10_team_tactics import open_team_tactics
        return open_team_tactics(self.window_, self.model)

    def closing(self):
        """The window closes: the match day's bridges close, and with them the engine process (D3, #417)."""
        from goal2.ui.match_day import close_window
        from goal2.game.best_twenty_jobs import close_model
        close_model(self.model)
        close_window(self.window_)

    def reimport(self):
        return self.window_.push(ReimportScreen(self.window_, self.window_.target, self.window_.choose))

    def save(self):
        """F7: S21's name box over the desk; once saved, the desk says the name."""
        from goal2.ui.s21_save import save
        return save(self.window_, self.model)

    def quit(self):
        """F10: S21's quit question, then the save question when anything is unsaved."""
        from goal2.ui.s21_save import quit_game
        return quit_game(self.window_, self.model)


def _escape(text):
    import html
    return html.escape(text)


class ReimportScreen(ImportScreen):
    """S01 over the desk, to import the data folder again (to add GOAL.HLP). It opens on the data folder's own
    checks; Enter chooses a folder and imports it, by `data_setup`'s rules unchanged, and an import returns to the
    desk; Esc returns to the desk. [designed: owner decision 14, #526; T164]"""
    GRID = True   # [designed: owner, #667; T214]
    title = "re-import data"
    pre_game = False
    escape_text = "desk"

    def __init__(self, window, target: data_setup.Paths, choose=None):
        super().__init__(window, target, choose)
        self.folder = target.data
        self.result = checks(target.data, *self.manifests)
        self._show()

    def offer(self, folder) -> bool:
        """The folder's checks and its import, as S01's; once imported, back to the desk."""
        self.folder = folder
        self.result = checks(folder, *self.manifests)
        try:
            data_setup.import_folder(folder, self.target, *self.manifests)
        except data_setup.ImportRefused as exc:
            self._show(f"{exc}\nChoose the folder that holds all the files.")
            return False
        except data_setup.SetupError as exc:
            self._show(str(exc))
            return False
        self._show()
        self.window_.pop()
        return True

    def escape(self):
        self.window_.pop()
