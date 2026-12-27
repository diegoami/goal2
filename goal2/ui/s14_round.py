"""S14 Round results: the round's other results, arriving one by one, before and after your match.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11 S14 and its mockup s14-round.html; T167, #541]
[confirmed: T156-R1 steps 41, 262-263, t156-041-round1-results.png, t156-262-round2-results-rolling.png]

- **Before your match** the rows are the results the route resolves before it (`DesktopModel.round_before`, the
  publication's own `silent_until_managed`), each with its kind; your match is listed last, still to play.
- **After your match** (*exit* on S15 at full time) your result stands where your match was, and the results the
  route resolved after it until the round ends arrive (`DesktopModel.round_after`).
- Each row names the home side first, as the original's results page [derived: DesktopModel.home, #562;
  t156-041-round1-results.png "Luxembourg 0v1 Cyprus"].
- **Keys**: **Space** pauses the arrival, **←→** change its pace, **Enter** goes to your match (before) or to the
  desk (after). The original's "hit any key" is Enter here, as the design's bar says [designed: s14-round.html].
  The pace is goal2's [designed: T167; the original's own pace is not measured]: `PACES`, slowest first.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer

from goal2.ui import panels, theme
from goal2.ui.panel_parts import MatchRow, PanelBanner, PanelPage
from goal2.ui.screen import Screen
from goal2.ui.squad_card import colour

PACES = (1600, 1000, 600, 300, 120)   # ms between two results [designed: T167]
PACE = 2                              # the pace a round opens at [designed: T167]
ROWS = 16                             # [confirmed: t156-263-round2-results.png] the original's list, your match among them


class RoundScreen(Screen):
    """Show a pending managed fixture, published managed results, or a delta with `match=None`.

    `onward` is what Enter does.
    """
    GRID = True   # [designed: owner, #667; T213]
    escape_text = None
    shows_title_bar = False   # [designed: #673, #674, T255] The top band identifies the page.

    def __init__(self, window, before, onward, after=None, *, onward_text=None, competition=None, managed=None):
        """`competition`: the banner's year, name and phase; without it the career names it, where it can. [T402, #1225] A native owner
        names none, so a native round is told by its desk."""
        super().__init__(window)
        self.onward = onward
        self.after = after
        number = (after or before)["round"]
        self.title = f"round {number} · results" if number is not None else "round results"
        self.name_label.setText(self.title)
        if after is None:
            self.settled = []
            self.arriving = list(before["results"])
            match = before["match"]
            self.mine = dict(match, note="your match is next") if match is not None else None
        else:
            # your result where your match was, the rest of the round arriving after it
            mine = dict(after["match"], note="your match")
            self.settled = (list(before["results"]) if before is not None else []) + [mine]
            self.arriving = list(after["results"])
            self.mine = None
        self.shown_rows = list(self.settled)
        self.paused = False
        self.pace = PACE
        self.pause_key = self.bind((Qt.Key.Key_Space,), "pause", self.toggle_pause)
        self.bind((Qt.Key.Key_Left,), "", lambda: self.step_pace(-1), captions=("←",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.step_pace(1), captions=("→",), shown=False)
        self.speed_key = self.bind((), "speed", lambda: self.step_pace(1), captions=("←", "→"))
        self.set_enter(onward_text or ("To your match" if self.mine is not None else "To the desk"), self.go_on)
        # [designed: owner, 2026-12-26, #1241; T416; confirmed: 000E:6970, t156-041-round1-results.png, round-playing.png] the original's screen, with the round's number
        # beside the competition's banner and goal2's word after a match's kind
        model = getattr(window, "career", None)
        if competition is None and hasattr(model, "competition"):
            competition = model.competition()
        self.drawn = competition is not None
        self.managed = managed if managed is not None else getattr(getattr(model, "state", None), "managed_country", None)
        page = self.area = PanelPage(panels.results(self.drawn, bool(self.arriving)), "roundBody")
        self.body_layout.addWidget(page, 1)
        self.banner = page.put(PanelBanner(), panels.RESULTS_BANNER, 0, PanelBanner.COLS, PanelBanner.ROWS)
        self.banner.show_banner(competition, "")
        self.banner.setVisible(self.drawn)
        self.round_label = None
        if number is not None:
            self.round_label = page.text(f"round {number}", "h1", panels.RESULTS_TITLE_AT - 9, 1)
            self.round_label.setVisible(self.drawn)
        self.speed = page.write(*panels.RESULTS_SPEED, len(PACES), 14)
        self.state_label = page.text("", "sub", panels.MATCH_LIT_AT, 25, 40)
        colour(self.state_label, theme.VALUE)
        self.rows = [MatchRow(page, i) for i in range(ROWS)]
        for row in self.rows:
            row.setCursor(Qt.CursorShape.ArrowCursor)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.arrive)
        self.timer.setInterval(PACES[self.pace])
        self._show()
        if self.arriving:
            self.timer.start()

    def _show(self):
        rows = self.shown_rows[-ROWS:] if self.mine is None else self.shown_rows[1 - ROWS:] + [self.mine]
        for i, widget in enumerate(self.rows):
            if i >= len(rows):
                widget.hide()
                continue
            row = rows[i]
            own = "note" in row
            inks = tuple(panels.country_ink(row[side], row[side] == self.managed) if row.get(side) else 14 for side in ("home", "away"))
            widget.set(row["home_name"], row["away_name"], row["kind_name"], said=row.get("note", ""), score=row["score"],
                       inks=inks, kind_ink=5 if row.get("kind", 1) == 1 else 7, said_ink=15 if own else 7)
            widget.show()
        self._show_status()

    def _show_status(self):
        rolling = bool(self.arriving)
        action = "resume" if self.paused else "pause"
        if self.pause_key.shown != rolling or self.pause_key.text != action:
            self.pause_key.shown = self.speed_key.shown = rolling
            self.pause_key.text = action
            self._refresh_bar()
        self.area.show_sheet(panels.results(self.drawn, rolling))
        self.speed.setText("»" * (self.pace + 1) if rolling else "")
        state = "paused" if self.paused else "results arriving"
        self.state_label.setText(f"{state} · speed {self.pace + 1}/{len(PACES)}" if rolling else "")

    def arrive(self):
        """The next result arrives."""
        if self.paused or not self.arriving:
            return
        self.shown_rows.append(self.arriving.pop(0))
        if not self.arriving:
            self.timer.stop()
        self._show()

    def toggle_pause(self):
        self.paused = not self.paused
        self._show_status()

    def step_pace(self, step):
        self.pace = max(0, min(len(PACES) - 1, self.pace + step))
        self.timer.setInterval(PACES[self.pace])
        self._show_status()

    def visible(self):
        """The rows as they read now, your match last: (home, score, away, kind)."""
        return [(row.texts()[1], row.texts()[2], row.texts()[3], " · ".join(filter(None, row.texts()[4:]))) for row in self.rows if not row.isHidden()]

    def go_on(self):
        self.timer.stop()
        return self.onward()
