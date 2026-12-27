"""S04 Country and manager's name, and the country's twenty (read only).

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S04 and its mockup s04-country.html; T163, #537]
- [designed: owner, 2026-12-26, #1241; T415] The original's sheet (`panels.select`): the team's card (`panel_parts.PanelTeamCard`), the ranking's sixteen, the level of
  difficulty; each country's rank and shirt beside the list, the line-up and the first match under the card.
- The country list in groups of 16: **↑↓** country, **←→** group of 16, **Ins** world or continental ranking,
  **Space** the country's twenty (`PlayersScreen`, read only). [confirmed: T156-R1 steps 3–5; E031 C13–C15b]
- The list is in the order of the ranking Ins selects (`ordered`): under *continental* each continent's 32 by their
  rank within it, Europe first (Denmark, Germany, Holland, Sweden…), under *world* the world ranks. It opens on
  *continental*, at Denmark. [confirmed: T156-R1 step 3 opens on Denmark, and step 5, two Downs later, shows Holland
  third with *continental* selected: docs/original-game/images/t156-005-country-holland.png; m244-team-info-2030
  shows *world* selected and the world order, Germany, Argentina, Italy…; #559]
- **Enter** chooses the country and opens the name line on the card, in the manager's place (14 characters at most, the original's
  name entry, 1771:09A0); **Enter** again starts the career, **Esc** aborts the name, then goes back to S03.
  [confirmed: T156-R1 steps 6–11]

The career is the game's own: [designed: T328, #509; T333] S04 reads no template: the list, the ranks and
every card come from the vendored native new game (`goal2/game/native_new_game.py`, in an engine worker): two worlds
made as S04 opens, the second for the card of the first's chosen country; on the name's Enter the career is the new
game with the player's country and name at the same date and time, off the UI thread, as a `NativeSaveOwner`. The
screen copies no career rule. [designed: owner, 2026-11-03, #527, D2]
"""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from goal2.desktop.native_countries import GROUP, native_countries, native_first_match, ordered
from goal2.game.country_card import card as country_card
from goal2.game import difficulty
from goal2.game.identities import MANAGER_MAX
from goal2.ui import panels, theme
from goal2.ui.cell_parts import CellLineField
from goal2.ui.kits import DOS, TABLE
from goal2.ui.list_keys import bind_page_keys, turn_page
from goal2.ui.panel_parts import FootNote, PanelCountries, PanelPage, PanelTeamCard, country_ink
from goal2.ui.screen import Screen
from goal2.ui.squad_card import colour
from goal2.ui.start_look import coloured_codes

PREVIEW_MS = 120     # [designed: T86, Launch's preview delay] the card follows the highlight after a pause
NOTE_COLS = panels.STRIP_AT - 1
# [confirmed: country-select-name-entry.png, "Type in characters (maximum 14)."; designed: owner playtest, #754]
NAME_ACTIVE = "Type your name (maximum 14). Enter: start career · Esc: choose country"
# [confirmed: F008 DS:699A] a role code's line, by the code itself (goal2/desktop/country_card.py's table)
from goal2.desktop.country_card import CODE_LINE  # noqa: E402


class Job:
    """[designed: T328] One piece of work on a thread of its own; `done(job)` runs on the UI thread once it ends."""
    POLL_MS = 50

    def __init__(self, parent, work, done):
        self.result = self.error = None
        self.finished = self.delivered = False
        self.done = done
        self.thread = threading.Thread(target=self._run, args=(work,), daemon=True)
        self.timer = QTimer(parent)
        self.timer.setInterval(self.POLL_MS)
        self.timer.timeout.connect(self._poll)
        self.timer.start()
        self.thread.start()

    def _run(self, work):
        try:
            self.result = work()
        except BaseException as exc:   # handed to `done` on the UI thread
            self.error = exc
        finally:
            self.finished = True

    def _poll(self):
        if self.finished and not self.delivered:
            self.delivered = True
            self.timer.stop()
            self.done(self)

    def wait(self):
        """End the work now (the UI waits) and deliver it."""
        self.thread.join()
        self._poll()
        return self


def native_snapshot(image):
    """A read-only Team info view over a browser world, for the players screen (Space)."""
    from goal2.desktop.native_team_info import NativeTeamInfoView
    managed, = image.managed_countries()
    return NativeTeamInfoView(0, "", managed, None, (), (), image)


def averages(state, words=None):
    """[designed: T163] Legacy twenty-player mean retained for existing callers.

    [confirmed: F038; T198] The TEAM view consumes the delivered XI aggregate,
    including its original seed/divisor and availability rules. Holland's28
    happens to agree with this helper; Denmark's original29 differs from28 here.
    This helper is not an original TEAM-panel oracle and supplies no displayed value.
    """
    words = list(state.managed_squad) if words is None else list(words)
    records = [state.players[word] for word in words]
    values = {"age": [r[1] for r in records], "caps": [r[8] | r[9] << 8 for r in records]}
    return {key: sum(v) // len(v) for key, v in values.items()}


def prepare_country_browser(goal_dat, start_year):
    """[designed: #1145] Prepare the two preview worlds without creating any widgets."""
    from goal2.game import engine_tables, native_new_game

    tables = engine_tables.load()
    clock = native_new_game.clock(start_year)
    try:
        worlds = native_new_game.worlds(goal_dat, clock, tables)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Cannot prepare the countries: {exc}") from exc
    return tables, clock, worlds


class ShirtSwatch(QWidget):
    """[designed: #1140] The country's primary shirt colour beside the list name."""

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.colour = QColor()

    def set_colour(self, palette_index):
        self.colour = QColor(DOS[palette_index]) if 0 <= palette_index < len(DOS) else QColor()
        self.update()

    def paintEvent(self, event):
        if self.colour.isValid():
            painter = QPainter(self)
            size = max(3, min(self.width(), self.height()) // 2)
            x, y = (self.width() - size) // 2, (self.height() - size) // 2
            painter.fillRect(x, y, size, size, QColor(theme.TEXT_NORMAL))
            painter.fillRect(x + 1, y + 1, size - 2, size - 2, self.colour)
            painter.end()


class CountryScreen(Screen):
    GRID = True   # [designed: T211b] laid out on the 16 x 32 grid, no card
    title = "new game · step 2 of 3 · country and name"
    pre_game = True
    shows_title_bar = False   # [designed: owner, 2026-11-28, #673; T251] the corner block names the screen

    def __init__(self, window, start_year, *, prepared=None):
        super().__init__(window)
        self.start_year = start_year
        self.target = window.target
        self.career_job = None
        if prepared is None:
            prepared = prepare_country_browser(self.target.goal_dat, start_year)
        self.tables, self.clock, self.worlds = prepared
        self.countries = native_countries(self.worlds[0])
        self.primary_shirts = {number: self.worlds[0].rd(TABLE + 3 * number, 1)
                               for number, *_ in self.countries}
        self.continental = True   # [confirmed: T156-R1 steps 3-5] the browser opens on continental, at Denmark
        self.order = ordered(self.countries, self.continental)
        self.index = 0
        self.naming = False
        self.previewed = None
        self.card = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(PREVIEW_MS)
        self.timer.timeout.connect(self.preview)
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        bind_page_keys(self, self.jump)
        self.bind((), "country", None, captions=("↑", "↓"))
        self.bind((Qt.Key.Key_Left,), "", lambda: self.group(-1), captions=("←",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.group(1), captions=("→",), shown=False)
        self.bind((), "group of 16", None, captions=("←", "→"))
        self.bind((Qt.Key.Key_Insert,), "world / continental rank", self.toggle_rank)
        self.bind((Qt.Key.Key_Space,), "players", self.players)
        self.country_keys=[b for b in self.bindings if b.text in ("country","group of 16","world / continental rank","players")]
        self.erase_key=self.bind((Qt.Key.Key_Backspace,),"erase",self.erase_name,captions=("Backspace",),shown=False)
        esc = next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)
        self.bindings.remove(esc)
        self.bindings.append(esc)
        self._refresh_bar()
        self._build()
        self.set_enter("", self.press_enter_key)
        self.preview()
        self._show()

    def native_world(self, number):
        """The world whose card of `number` is its card before the choice."""
        from goal2.game import native_new_game
        return native_new_game.browser_world(self.worlds, number)

    # The screen.
    def _build(self):
        """[designed: owner, 2026-12-26, #1241; T415; confirmed: 1771:26B9, t156-005-country-holland.png, country-select-name-entry.png] The original's screen. The name is
        typed on the card, in the manager's place. goal2's own: a country's rank and shirt beside the list (#1140), and under the card the line-up, the first match
        and what the name waits for."""
        page = self.area = PanelPage(panels.select(), "countryBody")
        self.body_layout.addWidget(page, 1)
        row, col, cols = panels.SELECT_PLAYER
        player = page.write(row, col, cols)
        player.setText("1")
        player.light(cols)
        row, col, cols = panels.SELECT_LEVEL
        self.level = page.write(row, col, cols)
        self.card_view = page.put(PanelTeamCard(), 0, panels.CARD_ROW, PanelTeamCard.COLS, PanelTeamCard.ROWS)
        for name in ("name", "team", "ranks", "shape", "skills", "performance", "tactics", "defaults", "averages",
                     "characteristics"):
            setattr(self, name, getattr(self.card_view, name))
        self.list = PanelCountries(page, self.click_row)
        self.rows = self.list.rows
        at, cols = panels.SELECT_RANK
        self.ranks_shown = [page.write(panels.LIST_ROW + i, at, cols, 7, right=True) for i in range(GROUP)]
        self.shirt_swatches = [page.put(ShirtSwatch(), panels.SELECT_SHIRT, panels.LIST_ROW + i, 2) for i in range(GROUP)]
        self.role_codes = page.text("", "sub", 0, 24, NOTE_COLS)
        self.role_codes.setTextFormat(Qt.TextFormat.RichText)
        self.group_note = page.text("", "sub", panels.LIST_AT, 24, panels.LIST_COLS)
        self.first = page.text("", "sub", 0, 25, NOTE_COLS)
        self.name_note = FootNote(page, 25, NOTE_COLS, over=(self.role_codes,))
        self.name_note.hide()
        self.field = CellLineField(MANAGER_MAX, on_click=self.focus_name)
        page.put(self.field, *panels.SELECT_NAME[1::-1], panels.SELECT_NAME[2])
        self.field.hide()

    def _show(self):
        number, name, world, continent, within = self.order[self.index]
        start = self.index // GROUP * GROUP
        for i, row in enumerate(self.rows):
            n, country_name, w, group, inside = self.order[start + i]
            row.set(country_name, country_ink(group, False))
            self.ranks_shown[i].setText(inside if self.continental else w)
            self.shirt_swatches[i].set_colour(self.primary_shirts[n])
            row.set_on(start + i == self.index)
        self.list.show_order(self.continental)
        word = difficulty.level(world, within, continent)
        self.level.setText(word)
        self.level.light(len(word))
        self.group_note.setText(f"{start + 1}–{start + GROUP} of {len(self.order)}")
        self._show_card()
        self.field.setVisible(self.naming)
        for binding in self.country_keys:binding.shown=not self.naming
        self.erase_key.shown=self.naming
        next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys).text="cancel name" if self.naming else "back"
        self._refresh_bar()
        if self.naming:
            self.set_enter("Start the career", self.press_enter_key)
        else:
            self.set_enter(f"Choose {name}", self.press_enter_key)

    def _show_card(self):
        if self.card is not None:
            self.card_view.set_card(self.card, managed=False)
            self.role_codes.setText("line-up " + coloured_codes((code, CODE_LINE.get(code, "unknown")) for code in self.card["eleven"]))
            self.first.setText("first: " + self.first_match)

    def preview(self):
        """The highlighted country's card, from a private new campaign of the model, as today's Launch."""
        self.timer.stop()
        number = self.order[self.index][0]
        if self.previewed == number:
            return
        from goal2.desktop.native_team_info import read_card
        image = self.native_world(number)
        self.card = read_card(image, number)
        self.first_match = native_first_match(image, number)
        self.average = None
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

    def visible_ranks(self):
        return [rank.text() for rank in self.ranks_shown]

    # The keys.
    def move(self, step):
        if not self.naming:
            self.index = max(0, min(self.index + step, len(self.order) - 1))
            self.timer.start()
            self._show()

    def group(self, step):
        if not self.naming:
            groups = len(self.order) // GROUP
            group = max(0, min(self.index // GROUP + step, groups - 1))
            self.index = group * GROUP + self.index % GROUP
            self.timer.start()
            self._show()

    def jump(self, key):
        """PgUp, PgDn, Home and End. [T402, #1228]"""
        if not self.naming:
            self.index = turn_page(self.index, GROUP, len(self.order), key)
            self.timer.start()
            self._show()

    def click_row(self, i):
        """A click on a country highlights it, as ↑↓ do."""
        if not self.naming:
            self.index = self.index // GROUP * GROUP + i
            self.timer.start()
            self._show()

    def toggle_rank(self):
        """Ins: the other ranking; the list takes its order and the highlight stays on the same country."""
        if not self.naming:
            number = self.order[self.index][0]
            self.continental = not self.continental
            self.order = ordered(self.countries, self.continental)
            self.index = next(i for i, c in enumerate(self.order) if c[0] == number)
            self._show()

    def players(self):
        if self.naming:
            return None
        self.settle()
        number, name = self.order[self.index][:2]
        snapshot = native_snapshot(self.native_world(number))
        return self.window_.push(NativePlayersScreen(self.window_, snapshot, name, country=number))

    def type_text(self, key, text) -> bool:
        """On the name line, printable characters and Backspace edit the name; nothing else moves."""
        if self.career_job is not None:
            return True
        if not self.naming:
            return False
        if key == Qt.Key.Key_Backspace:
            self.erase_name()
            return True
        if text and len(text) == 1 and text.isprintable():
            self.field.type(text)
            self._note(NAME_ACTIVE)
            return True
        return False

    def press_enter_key(self):
        """Enter: choose the country and open the name line; on the name line, start the career."""
        if self.career_job is not None:
            return None
        self.settle()
        if not self.naming:
            self.naming = True
            self.field.set_active(True)
            self._note(NAME_ACTIVE)
            self.window_.setFocus()
            self._show()
            return None
        return self.start()

    def erase_name(self):
        """[designed: owner playtest, #754] Keyboard and clickable key hint erase through one action."""
        if self.naming:
            self.field.backspace()
            self._note(NAME_ACTIVE)

    def focus_name(self):
        """[designed: owner playtest, #754] A field click activates/focuses typing, never submits an active name."""
        if not self.naming:return self.press_enter_key()
        self.window_.setFocus()

    def start(self):
        name = self.field.text.strip()
        if not name:
            self._note("Type the manager's name first (maximum 14). Enter: start · Esc: cancel", error=True)
            return None
        number = self.order[self.index][0]
        return self._start_native(number, name)

    def _start_native(self, number, name):
        """[designed: T328] The native new game with the player's country and name at S04's clock, off the UI thread;
        the desk opens when it is ready."""
        from goal2.game import native_new_game
        self._note("Hang on a tick: starting the career…")
        self.career_job = Job(self, lambda: native_new_game.new_game_with_bulletins(
            self.target.goal_dat, self.clock, number, name),
                              self._career_ready)
        return None

    def _career_ready(self, job):
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.game.season_publication import SeasonCampaign
        self.career_job = None
        if job.error is not None:
            if not isinstance(job.error, (ValueError, OSError, RuntimeError)):
                raise job.error
            self._note(str(job.error), error=True)
            return None
        if self.window_.current() is not self:
            return None
        state, pages = job.result
        career = NativeSaveOwner(SeasonCampaign.new_career(state))
        if pages:
            from goal2.ui.s05_bulletin import BulletinScreen

            return self.window_.replace_home(BulletinScreen(self.window_, pages, lambda: self.window_.open_career(career)))
        return self.window_.open_career(career)

    def wait(self):
        """[designed: T328] Wait for a native career being started (tests and a closing window)."""
        if self.career_job is not None:
            self.career_job.wait()

    def _note(self, text, error=False):
        """What the name waits for, in the place of the first match; no words give that back."""
        self.name_note.setText(text)
        self.name_note.setVisible(bool(text))
        self.first.setVisible(not text)
        self.role_codes.setVisible(len(self.name_note.lines()) < 2)
        colour(self.name_note, theme.BAD if error else theme.VALUE)

    def escape(self):
        """Esc aborts the name and keeps the country list; Esc again goes back to S03."""
        if self.career_job is not None:
            return
        if self.naming:
            self.naming = False
            self.field.set_text("")
            self.field.set_active(False)
            self._note("")
            self._show()
            return
        self.window_.pop()


class PlayersScreen(Screen):
    """The country's twenty, read only: S08's cell card (goal2/ui/cell_parts.py `GridCard`, bars without numbers
    [designed: owner, 2026-10-21, T99], with performance and cards) beside its strip of the twenty.
    [confirmed: T156-R1 step 4, Space in the country browser; designed: S04 "the S08 card, read only"; T163 6a]"""
    GRID = True   # [designed: owner, #667; T214]
    shows_title_bar = False   # [designed: #673, T284] The corner and stencil identify the page.
    title = "new game · step 2 of 3 · players"
    pre_game = True

    def __init__(self, window, browser, country_name, country=None):
        super().__init__(window)
        self.cards, self.eleven = self._read_cards(browser, country)
        self.index = 0
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        self.bind((), "player", None, captions=("↑", "↓"))
        esc = next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)
        self.bindings.remove(esc)
        self.bindings.append(esc)
        self._refresh_bar()
        self.heading = country_name
        self._build_players()
        self._show()

    @staticmethod
    def _read_cards(browser, country):
        from goal2.game.player_card import card
        from goal2.ui.squad_card import squad_rows
        if country is None or country == browser.state.managed_country:
            rows, eleven = squad_rows(browser)
            words = [row["id"] for row in rows]
        else:
            # [confirmed: F008 squad list, F024] another country's twenty from its record, slots 1..11 its eleven
            # [designed: T164, S07's Space]
            words, eleven = country_card(browser.state, country, browser.goaldat)["players"], 11
        return [card(browser.state, word, browser.goaldat) for word in words], eleven

    def _build_players(self):
        """[designed: owner, 2026-12-26, #1241; T414; confirmed: 1771:50F1, m244-team-info-players-2030.png] The original's *Players*, the card and the list."""
        from goal2.ui import panels
        from goal2.ui.panel_parts import PanelCard, PanelPage, PanelStrip
        places = 22 if len(self.cards) > 20 else 20
        page = self.area = PanelPage(panels.players(places), "playersBody")
        self.body_layout.addWidget(page, 1)
        self.card = page.put(PanelCard(), 0, panels.CARD_ROW, PanelCard.COLS, PanelCard.ROWS)
        self.strip = PanelStrip(page, places)
        self.strip.chosen.connect(self.pick)

    def _show(self):
        c = self.cards[self.index]
        self.card.set_card(c)
        self.strip.show_rows(self.heading, [(c["role"], c["line"], c["full_name"]) for c in self.cards],
                             self.index, gap=self.eleven == 11)

    @property
    def player_name(self):
        return self.card.name

    def move(self, step):
        self.index = max(0, min(self.index + step, len(self.cards) - 1))
        self._show()

    def pick(self, i):
        self.index = i
        self._show()


class NativePlayersScreen(PlayersScreen):
    """[designed: T328] Space in the native S04: the country's stored twenty from the browser's world, read only."""
    GRID = True   # [designed: owner, #667; T214] as PlayersScreen

    @staticmethod
    def _read_cards(snapshot, country):
        return snapshot.players(country), 11
