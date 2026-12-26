"""[designed: owner, 2026-12-26, #1241; T410] What a screen of the window drawn on the original's sheet is made of (goal2/ui/panels.py has the sheets).

`PanelPage` paints a sheet; the live words are labels placed on it by cell, at the original's rows and columns. `PanelStrip` is the squad in the sheet's
frame, `PanelOption` an option whose box the sheet draws, `PanelBanner` the competition's banner in the original's letters.
"""
from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QWidget

from goal2.ui import panels, theme
from goal2.ui.cell_parts import LINE_COLOUR
from goal2.ui.cells import CellLabel, Cells, cell_h, cell_w, row_px
from goal2.ui.screen import Clickable, Option
from goal2.ui.squad_card import colour

# The sixteen colours of an attribute [confirmed: docs/design/ui-2026-11 §3; the VGA text palette].
INK = ("#000000", "#0000aa", "#00aa00", "#00aaaa", "#aa0000", "#aa00aa", "#aa5500", "#aaaaaa",
       "#555555", "#5555ff", "#55ff55", "#55ffff", "#ff5555", "#ff55ff", "#ffff55", "#ffffff")


class PanelPage(Cells):
    """A sheet's picture, with the live words of the screen placed over it as in `Cells`. The line characters are drawn as lines from edge to edge of
    their cells, so frames join at every size of the page."""

    def __init__(self, sheet, name="panelPage"):
        super().__init__(sheet.cols, sheet.rows, name)
        self.sheet, self.leaders, self._picture = sheet, {}, None

    def show_sheet(self, sheet):
        if sheet is not self.sheet:
            self.sheet, self._picture = sheet, None
            self.update()

    def lead(self, row, col, cols, words):
        """The original's dashes after a name, up to `cols` cells. [confirmed: 1771:0F58 `draw_country_name`]"""
        self.leaders[row, col] = (len(words), cols)
        self._picture = None
        self.update()

    def _cells(self):
        for row, cells in enumerate(self.sheet.cells):
            for col, (code, attribute) in enumerate(cells):
                if code != 32:
                    yield row, col, code, attribute
        for (row, col), (start, end) in self.leaders.items():
            for at in range(start, end):
                yield row, col + at, 45, panels.LEADER

    def paintEvent(self, event):
        ratio = self.devicePixelRatioF()
        size = (self.width(), self.height(), ratio)
        if self._picture is None or self._picture[0] != size:
            picture = QPixmap(round(self.width() * ratio), round(self.height() * ratio))
            picture.setDevicePixelRatio(ratio)
            picture.fill(Qt.GlobalColor.transparent)
            self._draw(picture)
            self._picture = size, picture
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._picture[1])
        painter.end()

    def _draw(self, picture):
        painter = QPainter(picture)
        painter.setFont(self.font())
        across, down = cell_w(self), row_px(self)
        pen = max(1, round(across / 9))
        for row, col, code, attribute in self._cells():
            left, right, top = round(col * across), round((col + 1) * across), row * down
            ink = QColor(INK[attribute & 15])
            arms = panels.ARMS.get(code)
            if arms:
                self._lines(painter, QRect(left, top, right - left, down), arms, pen, ink)
            elif code in (219, 220, 223):
                half = down // 2
                painter.fillRect(left, top + (half if code == 220 else 0), right - left, down if code == 219 else down - half if code == 220 else half, ink)
            else:
                painter.setPen(ink)
                painter.drawText(QRectF(left, top, right - left, down), int(Qt.AlignmentFlag.AlignCenter), panels.glyph(code))
        painter.end()

    @staticmethod
    def _lines(painter, cell, arms, pen, ink):
        """The arms of a line character: from the cell's middle to its edges, one line or two."""
        up, low, left, right = (int(arm) for arm in arms)
        x, y = cell.x() + (cell.width() - pen) // 2, cell.y() + (cell.height() - pen) // 2
        wide_x, wide_y = pen * (max(up, low) == 2), pen * (max(left, right) == 2)
        for lines, reach in ((up, (cell.y(), y + pen + wide_y)), (low, (y - wide_y, cell.y() + cell.height()))):
            for shift in {1: (0,), 2: (-pen, pen)}.get(lines, ()):
                painter.fillRect(x + shift, reach[0], pen, reach[1] - reach[0], ink)
        for lines, reach in ((left, (cell.x(), x + pen + wide_x)), (right, (x - wide_x, cell.x() + cell.width()))):
            for shift in {1: (0,), 2: (-pen, pen)}.get(lines, ()):
                painter.fillRect(reach[0], y + shift, reach[1] - reach[0], pen, ink)

    def shown_text(self):
        """The sheet's words, a line a row: what a test reads."""
        return "\n".join("".join(words for words, _ in row) for row in self.sheet.runs())


class PanelStripRow(Clickable):
    """A player in the strip: the name in his line's colour, and his position's letter beyond the frame's rule. Lit, the name alone is, as the original's."""
    chosen = Signal(int)
    CODE = panels.STRIP_CODE - panels.STRIP_NAME

    def __init__(self, index):
        super().__init__("panelStripRow")
        self.index, self.lit = index, False
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.area = Cells(self.CODE + 1, 1, "panelRow")
        layout.addWidget(self.area)
        self.name = self.area.text("", "bright", 0, 0, self.CODE)      # a cell more than the longest name: a rounded edge never squeezes it
        self.code = self.area.text("", "bright", self.CODE, 0, 1)
        for label in (self.name, self.code):
            label.setTextFormat(Qt.TextFormat.PlainText)
        self.cells = [self.code, self.name]          # as cell_parts.CellRow's: the code, then the name
        self.clicked.connect(lambda: self.chosen.emit(self.index))

    def texts(self):
        return [self.code.text(), self.name.text()]

    def set(self, texts, colours=(None, None)):
        self.tone = colours[1]
        for label, words in zip(self.cells, texts):
            label.setText(words)
            colour(label, colours[0])

    def set_on(self, on):
        self.lit = bool(on)
        self.name.setProperty("lit", self.lit)
        colour(self.name, theme.ON_HIGHLIGHT if on else self.tone)
        self.update()

    def paintEvent(self, event):
        if self.lit:
            painter = QPainter(self)
            painter.fillRect(0, 0, round((self.CODE - 1) * cell_w(self)), self.height(), QColor(theme.HIGHLIGHT))
            painter.end()


class PanelStrip(QWidget):
    """The country and its squad in the sheet's frame: twenty places or twenty-two, the eleven above the rule. As `GridStrip`, it shows `(code, line, name)`."""
    chosen = Signal(int)

    def __init__(self, page, count=20):
        super().__init__(page)
        self.hide()                                    # no picture of its own: it keeps the rows that stand on the page
        self.page, self.count, self.heading, self.rows = page, count, "", []
        self.country = page.text("", "bright", panels.STRIP_NAME, 0, 15)
        self.country.setTextFormat(Qt.TextFormat.PlainText)
        for index in range(count):
            row = PanelStripRow(index)
            row.chosen.connect(self.chosen.emit)
            page.put(row, panels.STRIP_NAME, panels.strip_row(index), PanelStripRow.CODE + 1)
            self.rows.append(row)

    def show_rows(self, heading, rows, current=-1, gap=True, injured=()):
        self.heading = heading
        self.country.setText(heading)
        self.page.lead(0, panels.STRIP_NAME, 15, heading)
        for index, row in enumerate(self.rows):
            code, line, name = rows[index] if index < len(rows) else ("", None, "")
            tone = LINE_COLOUR.get(line, theme.TEXT_NORMAL)
            row.set((code, name), (tone, tone))
            row.setProperty("injured", index in injured)
            row.setVisible(index < len(rows))
            row.set_on(index == current)

    def shown_texts(self):
        return [row.texts() for row in self.rows if not row.isHidden()]

    def remove(self):
        for widget in (self.country, *self.rows):
            self.page.layout().removeWidget(widget)
            widget.hide()
            widget.deleteLater()
        self.deleteLater()


class PanelOption(Option):
    """An option in a box that the sheet draws: the widget is the box's cells, so a click anywhere in it counts, and only the words are lit, as the original's.
    With `boxed=False` it is a line of words alone."""

    def __init__(self, screen, text, handler, key=None, enter=None, *, boxed=True):
        Clickable.__init__(self, "panelOption")
        self.screen, self.handler, self.key, self.boxed = screen, handler, key, boxed
        self.enter = enter if enter is not None else text
        layout = QHBoxLayout(self)
        layout.setContentsMargins(theme.CELL_W if boxed else 0, 0, theme.CELL_W if boxed else 0, 0)
        layout.setSpacing(0)
        self.text_label = CellLabel(text, "optionText")
        layout.addWidget(self.text_label)
        layout.addStretch(1)
        self.setProperty("on", False)
        self.clicked.connect(lambda: screen.activate(self))

    def paintEvent(self, event):
        if self.property("on"):
            edge = cell_w(self) if self.boxed else 0
            words = len(self.text_label.text()) * cell_w(self)
            top = row_px(self) if self.boxed else 0
            painter = QPainter(self)
            painter.fillRect(round(edge), top, round(words), row_px(self), QColor(theme.HIGHLIGHT))
            painter.end()


class PanelBanner(Cells):
    """The competition's banner in the original's letters, with the year and the phase in their places. [confirmed: 1771:5AC4; t156-013-hub.png,
    m244-world-qualifying-a.png] Where there is no competition the name alone stands there."""

    def __init__(self):
        super().__init__(panels.BANNER_COLS, panels.BANNER_ROWS, "panelBanner")
        self.page = PanelPage(panels.banner(1), "bannerPage")
        self.put(self.page, 0, 0, self.cols, self.rows)
        self.year = self.text("", "bright", 0, 0, 4)
        self.phase = self.text("", "sub", 0, 0, 10)
        colour(self.phase, theme.VALUE)
        self.host = self.text("", "sub", 0, 0, 15)
        colour(self.host, theme.VALUE)
        self.plain = self.text("", "sub", 0, 1, self.cols)
        colour(self.plain, theme.TITLE_BANNER)
        self.kind, self._text = None, ""

    def show_banner(self, competition, fallback, *, phase_colour=None):
        """As `CompetitionBanner.show_banner`: the model's {'year', 'name', 'phase'}, or None (`fallback` names it)."""
        from goal2.desktop.model import CHAMPIONSHIPS, WORLD_CUP
        name = competition["name"] if competition else fallback
        self.kind = "world" if competition and name == WORLD_CUP else next((number for number, title in CHAMPIONSHIPS.items() if competition and title == name), None)
        year, phase = (str(competition["year"]), competition["phase"]) if competition else ("", "")
        self._text = f"{year} {name}".strip() + (f" · {phase}" if phase else "")
        drawn = self.kind is not None
        self.page.setVisible(drawn)
        self.plain.setText("" if drawn else self._text)
        host = competition.get("host", "") if drawn else ""
        for label, words, place in zip((self.year, self.phase, self.host), (year, phase, host), panels.banner_places(self.kind) if drawn else ((0, 0),) * 3):
            label.setText(words if drawn else "")
            self.move(label, place[1], place[0], label.cols())
        self.page.lead(0, panels.banner_places("world")[2][1], 15 if host else 0, host)
        colour(self.phase, phase_colour or theme.VALUE)

    def text(self, *args, **kwargs):
        """With no arguments, the banner as one line; with arguments, `Cells.text`."""
        return super().text(*args, **kwargs) if args or kwargs else self._text


__all__ = ["INK", "PanelBanner", "PanelOption", "PanelPage", "PanelStrip", "PanelStripRow", "cell_h"]
