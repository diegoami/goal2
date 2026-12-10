"""S02 Start: continue the newest save, load another, or start a new game.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S02 and its mockup s02-start.html; T163, #537] The
title's question, *load a saved game?*, with the obvious answer first:
- *Continue* (Enter) opens the newest save [owner decision 4];
- the saved games, by the free names they were saved under [owner decision 8], each with its country, year and stage,
  next match and the time it was saved, read through the model's validating loader (goal2/ui/saves.py);
- **Y** loads the highlighted save, **N** starts a new game (S03), ↑↓ choose a save, Esc quits;
- a save that cannot be opened says why on this screen, with **Y** try again and **N** back, as the original's
  "file not found · try again? (Y/N)" [confirmed: T156-R1 steps 242–244; E031 C11–C12; E015-r0008 state 10];
- with no save, only *New game*.
The saves live in the data root's `saves` folder (`data_setup.Paths.saves`).

[confirmed: title-load-prompt.png, title-player-count.png, t156-243-load-name.png] The original's title page: the
corner, a framed copyright at the top right, an empty gap, full-width dark-grey rules banding the tagline, an empty
band and three credit bands, and a cyan dotted prompt at the foot that asks Y/N and then, on Y, for the save's name.
[designed: owner, 2026-12-02, #1035; T292] goal2 draws that page. *Continue* (Enter) sits in the gap; Y opens the
named list in place of the gap, the tagline and the empty band (the credits stay), where Y or Enter loads and Esc
returns to the title.

**F**, a standalone friendly between any two countries, outside a career, is a GOAL2 ADDITION the original lacks
[designed: owner, §6 item 18 (docs/design/ui-2026-11, 2026-11-03); T177, #557]: today's *New standalone friendly*
(goal2/ui/friendly.py). The original's title takes only Y and N [confirmed: T156-R1 steps 0, 242–244; E031 C11–C12],
so F changes no key's meaning. It remains a secondary action; the friendly returns here with
its result on this screen, and nothing is saved.

[confirmed: goal2-archaeology #735 comment 7418240358] The original's title question plays the title tune, and a key
stops it. [designed: owner, 2026-12-03 and 2026-12-05, #1057; T319] goal2 plays it from the player's own GOAL.EXE
(goal2/ui/title_music.py) the first time S02 shows in a window; any key but F9 stops it, and so does leaving S02.
**F9** mutes or unmutes it, as the original's `F9-♫` [confirmed: t156-045-kick-off.png], kept across launches; it is
on the bar only when there is a tune to play.
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from goal2.desktop import data_setup
from goal2.desktop.model import STAGES, campaign_year
from goal2.ui import saves, theme, title_music
from goal2.ui.screen import Screen, set_para
from goal2.ui.start_look import refresh

COLUMNS = (("Name", 18), ("Country", 16), ("Year · stage", 24), ("Next", 16), ("Saved", 16))
# [designed: T329] S02's F in a window whose data folder lacks the E010 template (the native window's import does not
# ask for it): the standalone friendly is still the template route's (goal2/ui/friendly.py; #509's gap 3)
FRIENDLY_NEEDS_TEMPLATE = (f"The standalone friendly is not available: it needs {data_setup.TEMPLATE_NAME} in the "
                           "data folder.")
VISIBLE = 5   # [designed: T163] rows of the list shown at once; the window of rows follows the highlight


def year_stage(model, summary=None) -> str:
    """'2028 · Continental qualifying', from the model's own year and stage words."""
    if isinstance(model, saves.NativeSaveOwner):
        return (model.summary() if summary is None else summary)["year_stage"]
    campaign = model.state.campaign
    if campaign is None:
        return "friendly"
    return f"{campaign_year(campaign)} · {STAGES[campaign.stage]}"


class StartScreen(Screen):
    GRID = True   # [designed: owner, #667; T214]
    escape_text = "quit"

    def __init__(self, window):
        super().__init__(window)
        self.target = window.target
        self.open_native_save = window.open_native_save
        self.entries = []
        self.cursor_row = 0
        self.top = 0
        self.listing = False   # Y opened the named list [designed: owner, 2026-12-02, #1035]
        self.failed = None   # the entry whose opening failed: the screen asks Y try again / N back
        self.y = self.bind((Qt.Key.Key_Y,), "load a saved game", self.press_y)
        self.n = self.bind((Qt.Key.Key_N,), "new game", self.press_n)
        self.f = self.bind((Qt.Key.Key_F,), "friendly", self.press_f)   # [designed: owner, §6 item 18; T177]
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        self.choose_binding = self.bind((), "choose save", None, captions=("↑", "↓"))
        # [designed: owner, 2026-12-05, #1057; T319] the title tune, and F9 only when there is one to play.
        self.music, self.silence = title_music.for_window(window)
        self.f9 = None
        if self.music is not None:
            self.f9 = self.bind((Qt.Key.Key_F9,), self.music_text(), self.toggle_music)
        # Esc last on the bar, as the mockup lists it.
        self.esc = next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)
        self.bindings.remove(self.esc)
        self.bindings.append(self.esc)
        self._refresh_bar()
        self._build()
        self.read()

    # [designed: owner, 2026-11-28, #673; T244] The original has no title bar: the corner block replaces it.
    shows_title_bar = False

    LIST_AT = 5

    def _build(self):
        """[confirmed: title-load-prompt.png; designed: owner, 2026-12-02, #1035; T292] The original's title page on the
        90 by 26 cells: the corner and the framed copyright, the gap (Continue, or the named list after Y), the ruled
        bands of the tagline, an empty band and the three credits, two rows of messages and the dotted prompt."""
        from goal2.ui.cells import Cells, CellLabel, CellPara
        from goal2.ui.cell_parts import CellKeyItem, CellTableRow
        from goal2.ui.country_parts import framed
        from goal2.ui.title_page import TitlePage
        body = self.area = Cells(90, 26, "startBody")
        self.body_layout.addWidget(body, 1)
        page = self.page = TitlePage(body, covered=lambda: self.listing or self.failed is not None)
        self.corner, self.copyright, self.bands = page.corner, page.copyright, page.bands
        self.banner, self.credits, self.prompt, self.band_rules = page.banner, page.credits, page.prompt, page.band_rules
        subtitle = CellLabel("THE international soccer management game", "titleBrand")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.banner.put(subtitle, 0, 0, 90, 2)
        # The gap: Continue on the title.
        self.continue_box, inner = framed("continue", 78, 5)
        self.continue_item = CellKeyItem("", "Enter", self.press_enter, 78, rows=2, primary=True)
        self.continue_text = self.continue_item.text_label
        inner.put(self.continue_item, 0, 0, 78, 2)
        self.facts = {}
        for name, row in (("manager", 2), ("next", 3), ("saved", 4)):
            inner.text(name, "cardLabel", 0, row, 7)
            value = CellPara("", "value")
            value.setTextFormat(Qt.TextFormat.PlainText)
            inner.put(value, 8, row, 70)
            self.facts[name] = value
        body.put(self.continue_box, 6, 5, 78, 6)
        # [designed: owner, §6 item 18; T177] the friendly, a GOAL2 ADDITION, under the gap on the title only.
        self.friendly_item = CellKeyItem("Standalone friendly", "F", self.press_f, 24)
        body.put(self.friendly_item, 6, 11, 24)
        self.friendly_tag = body.text("GOAL2 ADDITION", "tagNew", 32, 11, 14)
        # The named list, after Y, over the gap and the first two bands.
        self.list_box, inner = framed("saved games", 90, 11)
        widths = tuple(width for _, width in COLUMNS)
        heads = CellTableRow(-1, widths)
        heads.set_cells([h.lower() for h, _ in COLUMNS], [theme.CARD_LABEL] * 5)
        heads.setCursor(Qt.CursorShape.ArrowCursor)
        inner.put(heads, 0, 0, 90)
        self.rows = []
        for i in range(VISIBLE):
            row = CellTableRow(i, widths, wrap_rows=2, plain=True)
            row.chosen.connect(self.click_row)
            inner.put(row, 0, 1 + 2 * i, 90, 2)
            self.rows.append(row)
        body.put(self.list_box, 0, self.LIST_AT, 90, 12)
        self.problem = CellPara("", "error")
        body.put(self.problem, 0, self.LIST_AT, 90, 12)
        self.message = CellPara("", "sub")
        self.message.hide()
        body.put(self.message, 0, 23, 90, 2)

    def question(self) -> str:
        """The prompt's question: the title's Y/N, the list's choice, or the original's try again."""
        if self.failed is not None:
            return "Cannot open it. Try again? (Y/N)"
        if self.listing:
            return "Which saved game? ↑↓ choose, Y or ◄┘ load, Esc back"
        if self.entries:
            return "Do you want to load a saved game? (Y/N)"
        return "No saved game yet: N starts a new game"

    def set_prompt(self, text):
        """The question centred in a row of the original's small squares."""
        self.page.dotted(text)

    def read(self):
        """Read every save again, newest first, and show them."""
        self.entries = saves.entries(self.target.saves, self.target.goal_dat,
                                     native=self.open_native_save is not None)
        self.cursor_row = min(self.cursor_row, max(0, len(self.entries) - 1))
        self.failed = None
        self._show()

    def newest(self):
        """The newest save that opens: what Continue opens."""
        return next((e for e in self.entries if e.model is not None), None)

    def _show(self):
        has = bool(self.entries)
        newest = self.newest()
        failed = self.failed is not None
        listing = self.listing and has and not failed
        title = not listing and not failed
        self.continue_box.setVisible(title and newest is not None)
        self.friendly_item.setVisible(title)
        self.friendly_tag.setVisible(title)
        self.banner.setVisible(title)
        self.list_box.setVisible(listing)
        self.y.shown = has or failed
        self.f.shown = title
        self.esc.text = "quit" if title else "back"
        self.choose_binding.shown = listing and len(self.entries) > 1
        if newest is not None:
            summary = newest.model.summary()
            set_para(self.continue_text, f"Continue {summary['country']}, {year_stage(newest.model, summary)}")
            self.facts["manager"].setText(summary["manager"])
            self.facts["next"].setText(summary["next"])
            self.facts["saved"].setText(f"“{newest.name}” · {saves.when(newest.saved)}")
        if failed:
            self.y.text, self.n.text = "try again", "back"
            set_para(self.problem, f"“{self.failed.name}” cannot be opened: {self.failed.error}\n"
                                   "Y: try again · N: back to the list")
            self.enter_action = None
        else:
            self.y.text, self.n.text = ("load" if listing else "load a saved game"), "new game"
            set_para(self.problem, "")
            if listing:
                self.set_enter("Load", self.load_highlighted)
            elif newest is not None:
                self.set_enter("Continue", self.do_continue)
            else:
                self.set_enter("New game", self.press_n)
        self.problem.setVisible(failed)
        self.message.setVisible(not failed and bool(self.message.text()))
        self.set_prompt(self.question())
        self.band_rules.update()
        self._show_rows()
        self._refresh_bar()

    def _show_rows(self):
        if self.cursor_row < self.top:
            self.top = self.cursor_row
        elif self.cursor_row >= self.top + VISIBLE:
            self.top = self.cursor_row - VISIBLE + 1
        for i, row in enumerate(self.rows):
            index = self.top + i
            if index >= len(self.entries):
                row.hide()
                continue
            entry = self.entries[index]
            if entry.model is not None:
                summary = entry.model.summary()
                row.set_cells([entry.name, summary["country"], year_stage(entry.model, summary), summary["next"],
                               saves.when(entry.saved)])
            else:
                row.set_cells([entry.name, "cannot be opened", "", "", saves.when(entry.saved)],
                              [theme.TEXT_BRIGHT, theme.BAD, theme.TEXT_BRIGHT, theme.TEXT_BRIGHT, theme.TEXT_BRIGHT])
            row.set_on(index == self.cursor_row)
            row.show()

    # The keys.
    def move(self, step):
        if self.failed is None and self.listing and self.entries:
            self.cursor_row = max(0, min(self.cursor_row + step, len(self.entries) - 1))
            self._show_rows()

    def click_row(self, i):
        """A click on a save highlights it, as ↑↓ do."""
        if self.failed is None and self.listing and self.top + i < len(self.entries):
            self.cursor_row = self.top + i
            self._show_rows()

    def highlighted_entry(self):
        return self.entries[self.cursor_row] if self.entries else None

    def press_y(self):
        """Y: on the title, the named list [designed: owner, 2026-12-02, #1035]; on the list, load the highlighted
        save; after a refusal, try again. [confirmed: T156-R1 steps 242-244: Y, then the save's name]"""
        if self.failed is not None:
            return self.open_entry(self.failed)   # try again
        if not self.entries:
            return None
        if not self.listing:
            self.listing = True
            self._show()
            return None
        return self.load_highlighted()

    def load_highlighted(self):
        entry = self.highlighted_entry()
        return self.open_entry(entry) if entry is not None else None

    def press_f(self):
        """F: the standalone friendly's country choice (goal2/ui/friendly.py). [designed: owner, §6 item 18; T177]"""
        if self.failed is not None or self.listing:
            return None
        if not data_setup.complete(self.target.data, data_setup.TEMPLATE_MANIFEST):
            # [designed: T329, interim until the owner settles #509's gap 3] the friendly is the template route's
            self.say(FRIENDLY_NEEDS_TEMPLATE)
            return None
        from goal2.ui.friendly import open_friendly
        return open_friendly(self.window_)

    def say(self, text):
        """A line under the title's boxes: what a standalone friendly ended with (S17's result line)."""
        set_para(self.message, text)
        self.message.setVisible(bool(text) and self.failed is None)

    def press_n(self):
        if self.failed is not None:
            self.read()                           # back to the list, read again
            return None
        from goal2.ui.s03_new_game import NewGameScreen
        return self.window_.push(NewGameScreen(self.window_))

    def do_continue(self):
        newest = self.newest()
        return self.open_entry(newest) if newest is not None else None

    def open_entry(self, entry):
        """Open `entry`'s career, read again at the moment of opening; a save that fails says why here."""
        try:
            model = saves.load(entry.path, self.target.goal_dat, native=self.open_native_save is not None)
        except saves.SaveError as exc:
            entry.error, entry.model = str(exc), None
            self.failed = entry
            self._show()
            return None
        self.failed = None
        if isinstance(model, saves.NativeSaveOwner):
            return self.open_native_save(model)
        return self.window_.open_career(model)

    def escape(self):
        """Esc quits: S02 is the title. [designed: docs/design/ui-2026-11, S02: "Esc quit"] On the list it returns to
        the title, after a refusal to the list."""
        if self.failed is not None:
            self.press_n()
            return
        if self.listing:
            self.listing = False
            self._show()
            return
        self.window_.close()

    def shown(self):
        refresh(self)
        # [designed: T319] The tune plays once a window: coming back from S03 or the help does not start it again.
        if self.music is not None and not getattr(self.window_, "title_music_played", False):
            self.window_.title_music_played = True
            self.music.start()

    # The title tune. [designed: owner, 2026-12-05, #1057; T319]
    def music_text(self) -> str:
        return "music on" if self.music.muted else "music off"

    def toggle_music(self):
        """F9: mute or unmute the title tune; it keeps time while muted, as the original's DS:A9FC does."""
        self.music.toggle_mute()
        self.f9.text = self.music_text()
        self._refresh_bar()

    def handle_key(self, key) -> bool:
        """[confirmed: #735, 1771:06F3 polls the keyboard at each note] Any key but F9 stops the tune, then does its work."""
        if self.music is not None and key != Qt.Key.Key_F9:
            self.music.stop()
        return super().handle_key(key)

    def left(self):
        """The window covers or replaces S02: the tune stops with it."""
        if self.music is not None:
            self.music.stop()
