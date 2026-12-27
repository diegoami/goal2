"""S11 Fixtures: the coming round, and which matches are watched.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S11 and its mockup s11-fixtures.html; T178, #560] The
round's fixtures in the order they are played, each with its kind and what happens at kick-off, **✓** on the matches
that will be watched [confirmed: T156-R1 step 224, docs/original-game/images/t156-224-fixture-list.png: the fixture
list, its kinds "friendly" and "qualifying", ↑↓ to scroll, ✓ on the watched match; E031 C17–C18]:

- **↑↓** move the highlight and scroll the list; **Esc** back to the screen it was opened from (the desk, or S07).
- **Enter** does what the highlighted row's action names, on the Enter hint:
  - your own match: *watch match*, always on: your own matches are watched [designed: owner decision 1, #526];
  - another country's match: the original's ✓ toggle (*watch match* / *auto result*) [designed: T356, #570]. On a native career
    Enter ticks or unticks the fixture (one byte, `fixture-watch`), and the route plays a ticked one watched; the legacy model's
    Python route cannot, so there Enter says watching comes later;
  - your own friendly: Enter cancels it, Enter on the cancelled row opens the opponent picker (`s11_opponent`) and rearranges
    it [designed: T357, #571; confirmed: T146, the original's list `1771:7BA2`]; the legacy model says it comes later.
- A click on a row moves the highlight to it; a click on the highlighted row is Enter [designed: owner, 2026-11-03,
  #526, "the mouse does what the keys do"; as T165's rows].

The list is the model's (`DesktopModel.fixture_list`): a round is what one *play next game* plays on this route.
With a country (S07's Enter), the list is that country's coming fixtures instead. The route keeps no venue
(T41a, #562), so the two sides have no *home* and *away* headings. This screen changes nothing.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer

from goal2.game.fixture_words import (CHECK, EDIT_NOTE, FRIENDLY_SAID, LATER_FRIENDLY, LATER_WATCH, NOTE, OWN_WATCHED, STAGE_NOTE,  # noqa: F401
                                      TOGGLE_NOTE, action)
from goal2.ui import panels, theme
from goal2.ui.cells import CellPara
from goal2.ui.frame import PanelOutline
from goal2.ui.list_keys import bind_page_keys, scroll
from goal2.ui.panel_parts import MatchRow, PanelPage
from goal2.ui.screen import Screen
from goal2.ui.squad_card import colour, last_on_the_bar

# [confirmed: docs/original-game/images/fixtures-watch.png, t156-224-fixture-list.png: the original's list shows sixteen rows]
# [designed: T211b] The list shows sixteen rows, the original's own (it held fourteen at the 24 px text of #598: s11-fixtures.html).
VISIBLE = 16
NOTE_ROW = 24        # [designed: owner, 2026-12-26, #1241; T416] what the ✓ means, or what Enter said: under the list, where the original has only *Esc-exit*


class FixturesScreen(Screen):
    GRID = True   # [designed: T211b] laid out on the 16 x 32 grid, no card
    title = "fixture list"
    shows_title_bar = False   # [designed: owner, 2026-11-28, #673; T247] the corner block and the stencil title

    def __init__(self, window, model, country=None, back="desk", *, country_name=None):
        self.escape_text = back
        super().__init__(window)
        self.model = model
        self.country = country
        if country is not None and country_name is None:
            country_name = model.goaldat.country_names[country]
        self.country_name = country_name
        # [designed: T356, #570] A model that can tick a computer fixture (the native career) makes Enter the original's ✓ toggle.
        self.toggles = country is None and callable(getattr(model, "start_fixture_watch", None))
        self.edits = country is None and callable(getattr(model, "start_friendly_edit", None))
        self.job = None
        self.listing = self._read()
        self.items = self.listing["rows"] if self.listing else []
        self.index = 0
        self.top = 0
        self.message = ""
        if country is not None:
            self.name_label.setText(f"fixture list · {self.country_name}")
        self.timer = QTimer(self)
        self.timer.setInterval(20)
        self.timer.timeout.connect(self.poll_job)
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        bind_page_keys(self, self.jump)
        self.bind((), "scroll", None, captions=("↑", "↓"))
        last_on_the_bar(self, self.escape_text)
        self._build()
        self.set_enter("", self.enter)
        self._show()

    def _read(self):
        """[designed: owner, 2026-12-26, #1229; T406] The desk's list is the whole stage, as the original's, where the model has it."""
        stage = getattr(self.model, "stage_fixtures", None)
        return stage() if self.country is None and callable(stage) else self.model.fixture_list(self.country)

    def _build(self):
        """[designed: owner, 2026-12-26, #1241; T416; confirmed: 1771:7BA2, t156-224-fixture-list.png] The original's *Fixtures and results*: its list with the mark's
        column, and at the top what Enter does for the lit match. goal2's own: the round and the count on the subtitle's rule, what happens at kick-off after the
        kind, and the line under your next match (#1229)."""
        page = self.area = PanelPage(panels.fixtures(), "fixturesBody")
        self.body_layout.addWidget(page, 1)
        row, col = panels.FIXTURES_HINT
        self.hint = [page.write(row + i, col, 34, 5) for i in range(2)]
        row, col = panels.FIXTURES_HEAD
        self.subtitle = page.write(row, col + 12, 60, 7)
        self.count = page.write(row, 77, 12, 7, right=True)
        self.rows = []
        for i in range(VISIBLE):
            line = MatchRow(page, i, tick=True)
            line.chosen.connect(self.click_row)
            self.rows.append(line)
        self.edge = PanelOutline(page, self._round_edge, colour=theme.KEY_HINT)
        page.grid.addWidget(self.edge)
        self.note = CellPara("", "sub", fit_width=True)
        page.put(self.note, 0, NOTE_ROW, page.sheet.cols, 2)
        self.empty = CellPara("", "sub", fit_width=True)   # why there is no list
        page.put(self.empty, panels.MATCH_LIT_AT, panels.LIST_FIRST, panels.MATCH_LIT_COLS, 3)
        stage = any(not item.get("coming", True) for item in self.items)
        self.meaning = STAGE_NOTE if stage else EDIT_NOTE if self.edits else TOGGLE_NOTE if self.toggles else NOTE

    def round_end(self):
        """The row on screen that ends the coming round, your own match, when matches of a later round follow it; None when there is none."""
        last = max((n for n, item in enumerate(self.items) if item.get("coming")), default=None)
        if last is None or last + 1 == len(self.items) or not self.top <= last < self.top + VISIBLE:
            return None
        return last - self.top

    def _round_edge(self):
        """[designed: owner, 2026-12-26, #1229; T406] A ruled line under your next match: above it is what *play next game* plays."""
        row = self.round_end()
        if row is None:
            return ()
        y = self.rows[row].geometry().bottom()
        return ((self.rows[row].x(), y, self.rows[row].geometry().right(), y),)

    def heading(self):
        """The rule's lowercase label: the round, or whose fixtures these are. [designed: T247] The stencil title above
        says `Fixtures`, so the rule does not say it again."""
        if self.listing is None:
            return "the coming matches"
        if self.country is not None:
            return f"{self.country_name} · the coming matches"
        number = self.listing["round"]
        if number is None:
            return "the coming matches"
        later = any(not item.get("coming", True) for item in self.listing["rows"])
        return f"round {number}, then the rest of the stage" if later else f"round {number}"

    # What is shown.
    def _show(self):
        self.top = max(0, min(self.top, self.index, len(self.items) - VISIBLE))
        if self.index >= self.top + VISIBLE:
            self.top = self.index - VISIBLE + 1
        self.edge.update()   # the line under your next match moves with the list
        for i, row in enumerate(self.rows):
            n = self.top + i
            if n >= len(self.items):
                row.hide()
                continue
            item = self.items[n]
            happens = action(item, self.toggles, self.edits)[0]
            # [confirmed: t156-224-fixture-list.png] the managed country in white, the other countries in yellow; the kind
            # in magenta for a friendly, grey for the rest [T382]. Without the listing's managed country, an own row's sides
            # are both white.
            managed = (self.listing or {}).get("managed")
            ink = lambda side: (15 if item["own"] and (managed is None or item.get(side) == managed)
                                else panels.country_ink(item[side]) if item.get(side) else 14)
            row.set(item["first_name"], item["second_name"], item["kind_name"], said=happens, tick=CHECK if item["watch"] else "",
                    inks=(ink("first"), ink("second")), kind_ink=5 if item.get("kind") == 1 else 6 if item.get("kind") == 0 else 7,
                    said_ink=15 if item["own"] else 7)
            row.set_on(n == self.index)
            row.show()
        if self.listing is None:
            empty = "This career has no fixture schedule (a standalone friendly or an older save)."
        elif not self.items and self.country is not None:
            empty = f"No coming fixtures for {self.country_name}."
        elif not self.items:
            empty = self.listing.get(
                "empty_text", "No coming fixtures: the stage is complete, and the next one is not reached yet (T170)."
            )
        else:
            empty = ""
        self.empty.setText(empty)
        self.empty.setVisible(bool(empty))
        self.subtitle.setText(f" · {self.heading()} ")
        self.count.setText(f" {self.index + 1} of {len(self.items)} " if self.items else "")
        caption = action(self.items[self.index], self.toggles, self.edits)[1] if self.items else ""
        # [confirmed: t156-224-fixture-list.png] the original says there what Enter does for the lit match
        for text, words in zip(self.hint, (f" Hit ◄┘ {'for' if caption == 'Auto result' else 'to'} " if caption else "", f" {caption[0].lower()}{caption[1:]} " if caption else "")):
            text.setText(words)
        self.say(self.message)
        self.set_enter(caption, self.enter)

    def say(self, words):
        """What Enter answered, or what the marks mean."""
        self.note.setText(words or (self.meaning if self.items else ""))
        colour(self.note, theme.VALUE if words else theme.TEXT_NORMAL)

    def shown_rows(self):
        """The rows as they read: (watch, first, v, second, kind, at kick-off)."""
        return [tuple(row.texts()) for row in self.rows if not row.isHidden()]

    # The keys.
    def move(self, step):
        if not self.items:
            return
        self.index = max(0, min(self.index + step, len(self.items) - 1))
        self.message = ""
        self._show()

    def jump(self, key):
        """PgUp, PgDn, Home and End. [T402, #1228]"""
        if self.items:
            self.index, self.top = scroll(self.index, self.top, VISIBLE, len(self.items), key)
            self.message = ""
            self._show()

    def click_row(self, i):
        n = self.top + i
        if n == self.index:
            return self.enter()
        if n < len(self.items):
            self.index = n
            self.message = ""
            self._show()
        return None

    def enter(self):
        """What the highlighted row's action names; on this route each says what it does or when it comes."""
        if not self.items:
            return
        row = self.items[self.index]
        if self.toggles and not row["own"]:
            return self.toggle(row)
        if self.edits and row["own"] and row["kind"] == 1:
            return self.edit(row)
        if self.edits and row["own"] and row["kind"] == 0:
            return self.rearrange(row)
        self.message = action(row)[2]
        self.say(self.message)

    def edit(self, row, opponent=None):
        """[designed: T357, #571] The own friendly's cancel or rearrange on the shared pipe; the list is read again from the published career."""
        if self.job is not None:
            return
        try:
            self.job = self.model.start_friendly_edit(row["fixture_id"], opponent)
        except (OSError, RuntimeError, ValueError) as exc:
            self.message = str(exc)
        else:
            self.message = "…"
            self.timer.start()
        self.say(self.message)

    def rearrange(self, row):
        from goal2.ui.s11_opponent import OpponentScreen
        if self.job is not None:
            return
        try:
            screen = OpponentScreen(self.window_, self.model, lambda number: self.edit(row, number))
        except (IndexError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self.message = str(exc)
            return self.say(self.message)
        self.window_.push(screen)

    def toggle(self, row):
        """[designed: T356, #570] One tick or untick on the shared pipe; the list is read again from the published career."""
        if self.job is not None:
            return
        try:
            self.job = self.model.start_fixture_watch(row["fixture_id"])
        except (OSError, RuntimeError, ValueError) as exc:
            self.message = str(exc)
        else:
            self.message = "…"
            self.timer.start()
        self.say(self.message)

    def poll_job(self):
        result = self.job.poll() if self.job is not None else None
        if result is None:
            return
        self.timer.stop()
        job, self.job = self.job, None
        kind, reply = result
        if kind != job.operation:
            error = reply.get("error") if reply is not None else None
            self.message = error or "The action was not completed."
        else:
            try:
                if job.operation == "friendly_edit":
                    outcome = self.model.finish_friendly_edit(reply)
                    self.message = FRIENDLY_SAID[outcome]
                else:
                    watched = self.model.finish_fixture_watch(reply)
                    self.message = "You will watch this match." if watched else "This match gets an automatic result."
            except (RuntimeError, ValueError) as exc:
                self.message = str(exc)
            else:
                number = reply["fixture"]
                self.listing = self._read()
                self.items = self.listing["rows"] if self.listing else []
                self.index = next((i for i, item in enumerate(self.items) if item["fixture_id"] == number), 0)
        self._show()

    def escape(self):
        if self.job is not None:
            self.job.cancel()
            self.timer.stop()
            self.job = None
        return super().escape()
