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

from goal2.ui import theme
from goal2.ui.cell_parts import CellTableRow
from goal2.ui.cells import CellPara, Cells, FittedCellLabel
from goal2.ui.corner_block import CornerBlock
from goal2.ui.country_parts import framed
from goal2.ui.screen import Screen
from goal2.ui.stencil import StencilTitle
from goal2.ui.squad_card import colour, last_on_the_bar

# [confirmed: docs/original-game/images/fixtures-watch.png, t156-224-fixture-list.png: the original's list shows sixteen rows]
# [designed: T211b] The list shows sixteen rows, the original's own (it held fourteen at the 24 px text of #598: s11-fixtures.html).
VISIBLE = 16
# Watch, the first side, v, the second side, the match's kind, what happens at kick-off. [designed: s11-fixtures.html] In cells
# [designed: T211b]: the 90 columns of the page, a name of up to 15 characters right-aligned before the v and left-aligned after it,
# a kind of up to 33 (the longest stage's word, `model.kind_word`) and what happens at kick-off, 11 at most.
WIDTHS = (6, 16, 3, 16, 34, 15)
ALIGNS = (Qt.AlignmentFlag.AlignHCenter, Qt.AlignmentFlag.AlignRight, Qt.AlignmentFlag.AlignHCenter, None, None, None)
CHECK = "✓"   # [confirmed: t156-224-fixture-list.png, the mark on the watched row]
LATER_WATCH = ("Watching another country's match comes later (#570): this route's engine plays only "
               "your own match watched.")
LATER_FRIENDLY = ("Cancelling or rearranging your own friendly comes later (#571): this route has no "
                  "call for it yet.")
# [confirmed: goal2-archaeology F023; static/goal-exe/named/seg_1771_05.c, 1771:6617 `mark_group_fixtures_managed`] The original itself
# marks every match of the managed country's group 0xFE, to be watched, when it builds the stage. [designed: #1201; T388] The list says
# so: the ✓ on a rival's match was taken for a tick that had moved.
TOGGLE_NOTE = ("✓ marks a match you will watch: your own, always, and the others you tick with Enter.\n"
               "The matches of your own group start ticked.")
EDIT_NOTE = ("✓ Watch match. Your group's matches start ticked; Enter changes any tick but your own.\n"
             "Enter cancels your friendly or picks a new opponent for a cancelled one.")
FRIENDLY_SAID = {"cancelled": "Your friendly is cancelled. Enter on it picks a new opponent.",
                 "rearranged": "Your friendly is arranged against the country you picked.",
                 "refused": "That country cannot take a friendly yet: its oldest match is still to be played. The friendly stays cancelled."}
OWN_WATCHED = "Your own matches are always watched: play next game on the desk kicks this one off."
NOTE = ("✓ marks a match you will watch: your own, always. The right column says what happens at kick-off; the rest "
        "comes later.")


def action(row, toggles=False, edits=False):
    """(what happens at kick-off, the Enter hint, Enter's answer) for one fixture row of the model.

    [confirmed: t156-224-fixture-list.png; M244-G1A-03 steps 4–5] The original prints what Enter will do for the
    highlighted row, and the wording follows the row. On this route your own match is started from the desk, so its
    caption says that rather than promising a watch this screen cannot perform."""
    if toggles and not row["own"]:
        # [designed: T356, #570; confirmed: T146, F030 section 3] the original's ✓ toggle: a ticked fixture is asked about and shown
        return ("watch match", "Auto result: Enter", "") if row["watch"] else ("auto result", "Watch match: Enter", "")
    if row["own"] and edits and row["kind"] == 1:
        # [designed: T357, #571; confirmed: T146] Enter on your own pending friendly cancels it, as the original's list does
        return "your match", "Cancel the friendly: Enter", ""
    if row["own"] and edits and row["kind"] == 0:
        return "cancelled", "Rearrange: Enter", ""
    if row["own"]:
        if row["kind"] == 1:
            return "your match", "Cancel or rearrange: later", LATER_FRIENDLY
        return "your match", "Play next game on the desk", OWN_WATCHED
    return "auto result", "Watch match: later", LATER_WATCH


BODY_COLS, BODY_ROWS = theme.COLS, theme.ROWS - 2   # no title bar: #673's corner block and stencil title take its row
# [designed: owner, 2026-11-28, #673/#674; T247; confirmed: fixtures-watch.png] The corner block at the top left, the
# stencil title beside it with the cyan subtitle under it, the scroll cue and magenta Enter feedback at the top right,
# and the list under them all.
TITLE_AT, TITLE_COLS, TITLE_ROWS = 14, 20, 3
HINT_AT, HINT_COLS = 52, BODY_COLS - 52
LIST_AT = TITLE_ROWS + 2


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
        self.listing = model.fixture_list(country)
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
        self.bind((), "scroll", None, captions=("↑", "↓"))
        last_on_the_bar(self, self.escape_text)
        self._build()
        self.set_enter("", self.enter)
        self._show()

    def _build(self):
        """[designed: owner, 2026-11-08, #667; T211b; docs/design/ui-2026-11/proposal/README.md, s11-fixtures] The list in a frame (a rule
        with its lowercase label, the round) across the 90 columns of the page: the column names in brown over the rows,
        the sixteen rows, then the count and what the ✓ means, in rows of cells under it. [designed: T247; confirmed:
        fixtures-watch.png] The corner block, the stencil title with its cyan subtitle and the Enter note in the hints'
        magenta take the top five rows, as the original's corner, title and hints do."""
        body = Cells(BODY_COLS, BODY_ROWS, "fixturesBody")
        self.body_layout.addWidget(body, 1)
        self.area = body
        # [confirmed: fixtures-watch.png] the corner block, the title and the hints across the top.
        self.corner = CornerBlock()
        body.put(self.corner, 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        self.stencil = StencilTitle("Fixtures", TITLE_ROWS, columns=TITLE_COLS)
        body.put(self.stencil, TITLE_AT, 0, TITLE_COLS, TITLE_ROWS)
        subtitle = "and results" if self.country is None else f"and results · {self.country_name}"
        self.subtitle = body.text(subtitle, "heading", TITLE_AT, TITLE_ROWS)
        # [designed: #679, T272] The first row leaves all four rows of Enter feedback available below it.
        self.scroll_hint = FittedCellLabel("Use ↑↓ to scroll", "hint")
        colour(self.scroll_hint, theme.KEY_HINT)
        body.put(self.scroll_hint, HINT_AT, 0, HINT_COLS)
        self.note = CellPara("", "hint", fit_width=True)
        colour(self.note, theme.KEY_HINT)
        self.note.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        body.put(self.note, HINT_AT, 1, HINT_COLS, TITLE_ROWS + 1)
        frame, inner = framed(self.heading(), BODY_COLS, VISIBLE + 1)
        header = CellTableRow(-1, WIDTHS, ALIGNS)
        header.set(("watch", "", "", "", "match", "at kick-off"), (theme.CARD_LABEL,) * len(WIDTHS))
        header.setCursor(Qt.CursorShape.ArrowCursor)
        inner.put(header, 0, 0, BODY_COLS)
        self.rows = []
        for i in range(VISIBLE):
            row = CellTableRow(i, WIDTHS, ALIGNS)
            row.chosen.connect(self.click_row)
            inner.put(row, 0, i + 1, BODY_COLS)
            self.rows.append(row)
        body.put(frame, 0, LIST_AT, BODY_COLS, VISIBLE + 2)
        self.empty = CellPara("", "sub", fit_width=True)   # the count, or why there is no list: 86 characters at most, a row
        body.put(self.empty, 0, LIST_AT + VISIBLE + 2, BODY_COLS)
        body.put(CellPara(EDIT_NOTE if self.edits else TOGGLE_NOTE if self.toggles else NOTE, "sub", fit_width=True), 0, LIST_AT + VISIBLE + 3, BODY_COLS, 2)

    def heading(self):
        """The rule's lowercase label: the round, or whose fixtures these are. [designed: T247] The stencil title above
        says `Fixtures`, so the rule does not say it again."""
        if self.listing is None:
            return "the coming matches"
        if self.country is not None:
            return f"{self.country_name} · the coming matches"
        number = self.listing["round"]
        return "the coming matches" if number is None else f"round {number}"

    # What is shown.
    def _show(self):
        self.top = max(0, min(self.top, self.index, len(self.items) - VISIBLE))
        if self.index >= self.top + VISIBLE:
            self.top = self.index - VISIBLE + 1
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
            side = lambda country: (theme.TEXT_BRIGHT if item["own"] and (managed is None or country == managed)
                                    else theme.VALUE)
            kind = theme.KEY_HINT if item.get("kind") == 1 else theme.TEXT_NORMAL
            row.set((CHECK if item["watch"] else "", item["first_name"], "v", item["second_name"], item["kind_name"],
                     happens), (theme.VALUE, side(item.get("first")), theme.TEXT_NORMAL, side(item.get("second")), kind,
                                theme.TEXT_BRIGHT if item["own"] else theme.TEXT_NORMAL))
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
            empty = f"{self.index + 1} of {len(self.items)}"
        self.empty.setText(empty)
        self.scroll_hint.setVisible(len(self.items) > 1)
        caption = action(self.items[self.index], self.toggles, self.edits)[1] if self.items else ""
        # [designed: #679, T276] This route explains the selected action when Enter is pressed.
        note = (self.message or f"Enter for details\n{caption}") if caption else ""
        self.note.setText(note)
        self.set_enter(caption, self.enter)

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
        self.note.setText(self.message)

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
        self.note.setText(self.message)

    def rearrange(self, row):
        from goal2.ui.s11_opponent import OpponentScreen
        if self.job is not None:
            return
        try:
            countries = self.model.friendly_opponents()
        except (RuntimeError, ValueError) as exc:
            self.message = str(exc)
            return self.note.setText(self.message)
        self.window_.push(OpponentScreen(self.window_, countries, lambda number: self.edit(row, number)))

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
        self.note.setText(self.message)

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
                self.listing = self.model.fixture_list(self.country)
                self.items = self.listing["rows"] if self.listing else []
                self.index = next((i for i, item in enumerate(self.items) if item["fixture_id"] == number), 0)
        self._show()

    def escape(self):
        if self.job is not None:
            self.job.cancel()
            self.timer.stop()
            self.job = None
        return super().escape()
