"""[designed: owner, 2026-11-28, #674; T247] The original's stencil screen titles, redrawn as the rebuild's line-art.

[confirmed: fixtures-watch.png, fixtures-auto.png, m244-tournament-group-f.png, m244-history.png, team-tactics.png]
The original draws a screen's name in large monoline outline letters: `Fixtures` at the top left with `and results`
in cyan under it, `RESULTS` at the top right, `History` above the bottom right corner, `Tactics` over the right-hand
column. The letters are made of the original's line characters, which the rebuild does not carry; it draws them
with lines instead, in the one text size's grid, never the body font scaled up [designed: owner, 2026-11-08, #667,
T244 for the corner block].

A glyph is a list of polylines in a unit box: x from 0 at its left stem to 1 at its right, y from 0 at the capitals'
top to 1 at the baseline. `BOX` holds the capitals' height; the small letters sit on the x-height (`X_HEIGHT`)
and keep their stems' tops above it. Titles are drawn at a title's height in whole rows, so a letter's stroke is the
same hairline as the corner block's.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QTransform
from PySide6.QtWidgets import QWidget

from goal2.ui import theme
from goal2.ui.cells import cell_w, row_px

CAPS, X_HEIGHT, GAP = 1.0, 0.52, 0.16   # the x-height of the small letters, and the space between two of them
# [confirmed: team-tactics.png `Tactics` is 114 px wide by 45 tall, fixtures-watch.png `Fixtures` 176 by 52] The
# original's letters are tall and narrow: a letter advances about four tenths of the capitals' height.
CONDENSE = 0.52
SPACE = 0.42

# Each glyph: (how many units wide, its polylines). A polyline is a list of (x, y) points in the unit box.
GLYPHS: dict[str, tuple[float, tuple[tuple[tuple[float, float], ...], ...]]] = {
    "A": (0.78, (((0, 1), (0.39, 0), (0.78, 1)), ((0.16, 0.62), (0.62, 0.62)))),
    "B": (0.74, (((0, 1), (0, 0), (0.56, 0), (0.74, 0.16), (0.74, 0.34), (0.56, 0.5), (0, 0.5)),
                 ((0.56, 0.5), (0.74, 0.66), (0.74, 0.84), (0.56, 1), (0, 1)))),
    "C": (0.74, (((0.74, 0.16), (0.58, 0), (0.16, 0), (0, 0.16), (0, 0.84), (0.16, 1), (0.58, 1), (0.74, 0.84)),)),
    "D": (0.76, (((0, 0), (0, 1), (0.5, 1), (0.76, 0.74), (0.76, 0.26), (0.5, 0)),)),
    "E": (0.66, (((0.66, 0), (0, 0), (0, 1), (0.66, 1)), ((0, 0.51), (0.5, 0.51)))),
    "F": (0.66, (((0, 1), (0, 0), (0.66, 0)), ((0, 0.49), (0.5, 0.49)))),
    "G": (0.78, (((0.78, 0.16), (0.62, 0), (0.16, 0), (0, 0.16), (0, 0.84), (0.16, 1), (0.62, 1), (0.78, 0.84),
                  (0.78, 0.56), (0.46, 0.56)),)),
    "H": (0.78, (((0, 0), (0, 1)), ((0.78, 0), (0.78, 1)), ((0, 0.51), (0.78, 0.51)))),
    "I": (0.3, (((0.15, 0), (0.15, 1)),)),
    "J": (0.62, (((0.62, 0), (0.62, 0.84), (0.46, 1), (0.16, 1), (0, 0.84)),)),
    "K": (0.72, (((0, 0), (0, 1)), ((0.72, 0), (0, 0.55)), ((0.24, 0.42), (0.72, 1)))),
    "L": (0.62, (((0, 0), (0, 1), (0.62, 1)),)),
    "M": (0.94, (((0, 1), (0, 0), (0.47, 0.62), (0.94, 0), (0.94, 1)),)),
    "N": (0.8, (((0, 1), (0, 0), (0.8, 1), (0.8, 0)),)),
    "O": (0.84, (((0.18, 0), (0.66, 0), (0.84, 0.18), (0.84, 0.82), (0.66, 1), (0.18, 1), (0, 0.82), (0, 0.18),
                  (0.18, 0)),)),
    "P": (0.7, (((0, 1), (0, 0), (0.54, 0), (0.7, 0.16), (0.7, 0.36), (0.54, 0.52), (0, 0.52)),)),
    "Q": (0.86, (((0.18, 0), (0.66, 0), (0.84, 0.18), (0.84, 0.82), (0.66, 1), (0.18, 1), (0, 0.82), (0, 0.18),
                  (0.18, 0)), ((0.52, 0.72), (0.86, 1.04)))),
    "R": (0.72, (((0, 1), (0, 0), (0.56, 0), (0.72, 0.16), (0.72, 0.36), (0.56, 0.52), (0, 0.52)),
                 ((0.34, 0.52), (0.72, 1)))),
    "S": (0.72, (((0.72, 0.15), (0.57, 0), (0.15, 0), (0, 0.15), (0, 0.35), (0.15, 0.5), (0.57, 0.5), (0.72, 0.65),
                  (0.72, 0.85), (0.57, 1), (0.15, 1), (0, 0.85)),)),
    "T": (0.72, (((0, 0), (0.72, 0)), ((0.36, 0), (0.36, 1)))),
    "U": (0.78, (((0, 0), (0, 0.84), (0.16, 1), (0.62, 1), (0.78, 0.84), (0.78, 0)),)),
    "V": (0.76, (((0, 0), (0.38, 1), (0.76, 0)),)),
    "W": (1.02, (((0, 0), (0.22, 1), (0.51, 0.42), (0.8, 1), (1.02, 0)),)),
    "X": (0.72, (((0, 0), (0.72, 1)), ((0.72, 0), (0, 1)))),
    "Y": (0.74, (((0, 0), (0.37, 0.52), (0.74, 0)), ((0.37, 0.52), (0.37, 1)))),
    "Z": (0.72, (((0, 0), (0.72, 0), (0, 1), (0.72, 1)),)),
    "a": (0.66, (((0.66, 0.48), (0.66, 1)), ((0.66, 0.62), (0.5, 0.48), (0.16, 0.48), (0, 0.64), (0, 0.84),
                 (0.16, 1), (0.5, 1), (0.66, 0.86)),)),
    "b": (0.66, (((0, 0), (0, 1)), ((0, 0.62), (0.16, 0.48), (0.5, 0.48), (0.66, 0.64), (0.66, 0.84), (0.5, 1),
                 (0.16, 1), (0, 0.86)),)),
    "c": (0.64, (((0.64, 0.62), (0.48, 0.48), (0.16, 0.48), (0, 0.64), (0, 0.84), (0.16, 1), (0.48, 1),
                  (0.64, 0.86)),)),
    "d": (0.66, (((0.66, 0), (0.66, 1)), ((0.66, 0.62), (0.5, 0.48), (0.16, 0.48), (0, 0.64), (0, 0.84),
                 (0.16, 1), (0.5, 1), (0.66, 0.86)),)),
    "e": (0.66, (((0, 0.74), (0.66, 0.74), (0.66, 0.62), (0.5, 0.48), (0.16, 0.48), (0, 0.64), (0, 0.84),
                  (0.16, 1), (0.5, 1), (0.66, 0.86)),)),
    "f": (0.5, (((0.5, 0), (0.34, 0), (0.2, 0.14), (0.2, 1)), ((0, 0.5), (0.44, 0.5)))),
    "g": (0.66, (((0.66, 0.48), (0.66, 1.14), (0.5, 1.3), (0.16, 1.3), (0, 1.16)),
                 ((0.66, 0.62), (0.5, 0.48), (0.16, 0.48), (0, 0.64), (0, 0.84), (0.16, 1), (0.5, 1),
                  (0.66, 0.86)),)),
    "h": (0.66, (((0, 0), (0, 1)), ((0, 0.62), (0.16, 0.48), (0.5, 0.48), (0.66, 0.64), (0.66, 1)))),
    "i": (0.24, (((0.12, 0.48), (0.12, 1)), ((0.12, 0.16), (0.12, 0.3)))),
    "j": (0.3, (((0.16, 0.48), (0.16, 1.14), (0.02, 1.3), (0, 1.3)), ((0.16, 0.16), (0.16, 0.3)))),
    "k": (0.62, (((0, 0), (0, 1)), ((0.62, 0.48), (0, 0.88)), ((0.22, 0.78), (0.62, 1)))),
    "l": (0.26, (((0.08, 0), (0.08, 0.86), (0.26, 1)),)),
    "m": (0.98, (((0, 1), (0, 0.48)), ((0, 0.62), (0.14, 0.48), (0.34, 0.48), (0.48, 0.62), (0.48, 1)),
                 ((0.48, 0.62), (0.62, 0.48), (0.82, 0.48), (0.98, 0.64), (0.98, 1)))),
    "n": (0.66, (((0, 1), (0, 0.48)), ((0, 0.62), (0.16, 0.48), (0.5, 0.48), (0.66, 0.64), (0.66, 1)))),
    "o": (0.66, (((0.16, 0.48), (0.5, 0.48), (0.66, 0.64), (0.66, 0.84), (0.5, 1), (0.16, 1), (0, 0.84),
                  (0, 0.64), (0.16, 0.48)),)),
    "p": (0.66, (((0, 0.48), (0, 1.3)), ((0, 0.62), (0.16, 0.48), (0.5, 0.48), (0.66, 0.64), (0.66, 0.84),
                 (0.5, 1), (0.16, 1), (0, 0.86)),)),
    "q": (0.66, (((0.66, 0.48), (0.66, 1.3)), ((0.66, 0.62), (0.5, 0.48), (0.16, 0.48), (0, 0.64), (0, 0.84),
                 (0.16, 1), (0.5, 1), (0.66, 0.86)),)),
    "r": (0.5, (((0, 1), (0, 0.48)), ((0, 0.62), (0.16, 0.48), (0.5, 0.48)))),
    "s": (0.6, (((0.6, 0.6), (0.48, 0.48), (0.12, 0.48), (0, 0.6), (0, 0.72), (0.12, 0.78), (0.48, 0.78),
                  (0.6, 0.86), (0.6, 0.88), (0.48, 1), (0.12, 1), (0, 0.88)),)),
    "t": (0.5, (((0.24, 0.2), (0.24, 0.86), (0.38, 1), (0.5, 1)), ((0, 0.48), (0.5, 0.48)))),
    "u": (0.66, (((0, 0.48), (0, 0.84), (0.16, 1), (0.5, 1), (0.66, 0.84)), ((0.66, 0.48), (0.66, 1)))),
    "v": (0.64, (((0, 0.48), (0.32, 1), (0.64, 0.48)),)),
    "w": (0.9, (((0, 0.48), (0.19, 1), (0.45, 0.6), (0.71, 1), (0.9, 0.48)),)),
    "x": (0.6, (((0, 0.48), (0.6, 1)), ((0.6, 0.48), (0, 1)))),
    "y": (0.64, (((0, 0.48), (0.32, 0.98)), ((0.64, 0.48), (0.32, 1)), ((0.32, 0.98), (0.16, 1.3), (0, 1.3)))),
    "z": (0.6, (((0, 0.48), (0.6, 0.48), (0, 1), (0.6, 1)),)),
    "0": (0.66, (((0.16, 0), (0.5, 0), (0.66, 0.16), (0.66, 0.84), (0.5, 1), (0.16, 1), (0, 0.84), (0, 0.16),
                  (0.16, 0)),)),
    "1": (0.4, (((0, 0.2), (0.2, 0), (0.2, 1)), ((0, 1), (0.4, 1)))),
    "2": (0.66, (((0, 0.16), (0.16, 0), (0.5, 0), (0.66, 0.16), (0.66, 0.34), (0, 1), (0.66, 1)),)),
    "3": (0.66, (((0, 0.14), (0.14, 0), (0.52, 0), (0.66, 0.14), (0.66, 0.36), (0.52, 0.5), (0.24, 0.5)),
                 ((0.52, 0.5), (0.66, 0.64), (0.66, 0.86), (0.52, 1), (0.14, 1), (0, 0.86)))),
    "4": (0.7, (((0.5, 1), (0.5, 0), (0, 0.72), (0.7, 0.72)),)),
    "5": (0.66, (((0.62, 0), (0.04, 0), (0, 0.44), (0.5, 0.44), (0.66, 0.6), (0.66, 0.84), (0.5, 1), (0.14, 1),
                  (0, 0.86)),)),
    "6": (0.66, (((0.6, 0.1), (0.44, 0), (0.16, 0), (0, 0.16), (0, 0.84), (0.16, 1), (0.5, 1), (0.66, 0.84),
                  (0.66, 0.64), (0.5, 0.48), (0.16, 0.48), (0, 0.6)),)),
    "7": (0.66, (((0.04, 0), (0.66, 0), (0.2, 1)),)),
    "8": (0.66, (((0.16, 0.5), (0, 0.34), (0, 0.16), (0.16, 0), (0.5, 0), (0.66, 0.16), (0.66, 0.34),
                  (0.5, 0.5), (0.16, 0.5), (0, 0.66), (0, 0.84), (0.16, 1), (0.5, 1), (0.66, 0.84), (0.66, 0.66),
                  (0.5, 0.5)),)),
    "9": (0.66, (((0.66, 0.16), (0.5, 0), (0.16, 0), (0, 0.16), (0, 0.36), (0.16, 0.52), (0.5, 0.52), (0.66, 0.4)),
                 ((0.66, 0), (0.66, 0.84), (0.5, 1), (0.16, 1), (0, 0.9)))),
}
GLYPHS["'"] = (0.16, (((0.08, 0), (0.08, 0.24)),))
GLYPHS["-"] = (0.44, (((0, 0.6), (0.44, 0.6)),))
GLYPHS["."] = (0.14, (((0.07, 0.9), (0.07, 1)),))
GLYPHS["/"] = (0.5, (((0, 1), (0.5, 0)),))
GLYPHS["·"] = (0.2, (((0.1, 0.56), (0.1, 0.68)),))
GLYPHS[" "] = (SPACE, ())


TAIL = max(y for _, strokes in GLYPHS.values() for stroke in strokes for _, y in stroke) - 1   # what hangs under the baseline
SHORT_TAIL = TAIL / 2   # [designed: T403] in a title without a row to spare: still a tail, and the letters keep most of their height


def has_tail(text: str) -> bool:
    return any(y > 1.05 for char in text for stroke in GLYPHS.get(char, GLYPHS["-"])[1] for _, y in stroke)


def advance(char: str) -> float:
    """A glyph's width in units of the capitals' height, and the gap after it."""
    width, _ = GLYPHS.get(char, GLYPHS["-"])
    return width + (SPACE if char == " " else GAP)


def width_in_units(text: str) -> float:
    """How wide `text` is in units of the capitals' height (the gap after the last glyph included)."""
    return sum(advance(char) for char in text) * CONDENSE


class StencilTitle(QWidget):
    """A screen's name in the original's outline letters, in whole rows of the cell grid.

    `rows` is the title's height in rows: a capital fills it, a small letter the x-height at its baseline. `columns`
    is the room the title has, and a title too wide for it is drawn shorter rather than clipped. `colour` is the
    line-art's: the usual title colour is the body's near-white. Centered titles align their ink within the
    allotted width.
    [designed: T403, #1227] The tails of `g`, `p` and `y` hang under the rows: a title placed in one row more than `rows` has room for
    them. Without that row the title is drawn a little shorter with short tails, never cut at the baseline.
    """

    def __init__(self, text: str, rows: int = 4, *, columns: int | None = None, colour: str | None = None,
                 centered: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("stencilTitle")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.text, self.rows, self.columns = text, rows, columns
        self.colour = colour or theme.TEXT_BRIGHT
        self.centered = centered
        self._units = width_in_units(text)

    def set_text(self, text: str):
        """Draw `text` instead, in the same rows and room (a banner that follows the competition, T293)."""
        self.text, self._units = text, width_in_units(text)
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:
        box = self.ink_box()
        return QSize(round(box.width()), round(box.height()))

    def ink_box(self) -> QRectF:
        """Where the letters go: the full height of its rows, as wide as the text needs."""
        row = row_px(self)
        height = self.rows * row
        width = height * self._units
        if self.columns is not None:
            room = self.columns * cell_w(self)
            if width > room:   # a title too wide for its room is drawn shorter, never clipped
                height, width = height * room / width, room
        if has_tail(self.text) and height * (1 + TAIL) > self.height() + 1:
            low = min(height, self.height() / (1 + SHORT_TAIL))
            height, width = low, width * low / height
        left = (self.width() - width) / 2 if self.centered else 0
        return QRectF(left, 0, width, height)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        box = self.ink_box()
        # A stroke is as wide as the corner block's hairline: inset by half of it so no stroke is cut by the box's edge.
        pen = max(1, round(cell_w(self) / 9))
        unit = box.height() - pen
        painter.translate(box.left() + pen / 2, pen / 2)
        short = box.height() * (1 + TAIL) > self.height() + 1
        painter.setPen(QPen(QColor(self.colour), pen))
        x = 0.0
        for char in self.text:
            width, strokes = GLYPHS.get(char, GLYPHS["-"])
            for stroke in strokes:
                painter.drawPolyline([QPointF((x + px * CONDENSE) * unit, (1 + (py - 1) * SHORT_TAIL / TAIL if short and py > 1 else py) * unit)
                                      for px, py in stroke])
            x += (width + (SPACE if char == " " else GAP)) * CONDENSE
        painter.end()

