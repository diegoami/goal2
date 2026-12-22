"""S11a Opponent: the country picker of a rearranged friendly.

[confirmed: goal2-archaeology T146, docs/handover/T146.md B; `1771:26B9` country_list_screen(4)] The original's picker lists the countries in the
order `[game + 0x40]` selects (by continent, or by world rank), sixteen to a page; Home goes to the first, Down to the next, Enter takes the
highlighted one, Esc leaves the friendly cancelled. [designed: T357, #571] The same list on the rebuild's grid, as S11's rows are laid out.
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from goal2.ui import theme
from goal2.ui.cell_parts import CellTableRow
from goal2.ui.cells import CellPara, Cells
from goal2.ui.country_parts import framed
from goal2.ui.screen import Screen

VISIBLE = 16        # [confirmed: 26B9] the picker's page
WIDTHS = (36,)      # [T381] the names alone: the internal country number means nothing to a player
ALIGNS = (None,)
COLS, ROWS = theme.COLS, theme.ROWS - 2


class OpponentScreen(Screen):
    GRID = True
    title = "opponent"
    shows_title_bar = False   # [designed: T357] as the corner screens: the frame's own rule carries the heading

    def __init__(self, window, countries, chosen, *, heading="rearrange the friendly: pick the opponent"):
        """`countries`: [(number, name)] in the picker's order; `chosen(number)` is called on Enter, after the screen has left."""
        self.escape_text = "fixture list"
        super().__init__(window)
        self.countries = list(countries)
        self.chosen_callback = chosen
        self.index = 0
        self.top = 0
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        self.bind((Qt.Key.Key_PageUp,), "", lambda: self.move(-VISIBLE), shown=False, captions=("PageUp",))
        self.bind((Qt.Key.Key_PageDown,), "", lambda: self.move(VISIBLE), shown=False, captions=("PageDown",))
        self.bind((Qt.Key.Key_Home,), "", lambda: self.move(-len(self.countries)), shown=False, captions=("Home",))
        self.bind((Qt.Key.Key_End,), "", lambda: self.move(len(self.countries)), shown=False, captions=("End",))
        self.bind((), "scroll", None, captions=("↑", "↓"))
        body = Cells(COLS, ROWS, "opponentBody")
        self.body_layout.addWidget(body, 1)
        frame, inner = framed(heading, COLS, VISIBLE)
        self.rows = []
        for i in range(VISIBLE):
            row = CellTableRow(i, WIDTHS, ALIGNS)
            row.chosen.connect(self.click_row)
            inner.put(row, 0, i, COLS)
            self.rows.append(row)
        body.put(frame, 0, 2, COLS, VISIBLE + 2)
        self.count = CellPara("", "sub", fit_width=True)
        body.put(self.count, 0, VISIBLE + 5, COLS)
        self.set_enter("Pick: Enter", self.enter)
        self._show()

    def _show(self):
        self.top = max(0, min(self.top, self.index, len(self.countries) - VISIBLE))
        if self.index >= self.top + VISIBLE:
            self.top = self.index - VISIBLE + 1
        for i, row in enumerate(self.rows):
            n = self.top + i
            if n >= len(self.countries):
                row.hide()
                continue
            number, name = self.countries[n]
            row.set((name,), (theme.TEXT_BRIGHT,))
            row.set_on(n == self.index)
            row.show()
        self.count.setText(f"{self.index + 1} of {len(self.countries)}" if self.countries else "No countries.")

    def shown_rows(self):
        return [tuple(row.texts()) for row in self.rows if not row.isHidden()]

    def move(self, step):
        if self.countries:
            self.index = max(0, min(self.index + step, len(self.countries) - 1))
            self._show()

    def click_row(self, i):
        n = self.top + i
        if n == self.index:
            return self.enter()
        if n < len(self.countries):
            self.index = n
            self._show()
        return None

    def enter(self):
        if not self.countries:
            return
        number = self.countries[self.index][0]
        self.window_.pop()
        self.chosen_callback(number)
