"""[designed: owner, 2026-11-28, #673; T244] The original's corner block, redrawn as the rebuild's own line-art.

[confirmed: title-load-prompt.png, E015-r0001 state 2; t156-013-hub.png, m244-squad.png, country-select.png,
bulletin.png, fixtures-watch.png, m244-history.png] Every original screen carries the same block at the top left:
`(c) NE'93` from the second cell, the lowercase box letters `goal` in cyan, `v.2` from the sixth cell of the last row,
and a dark-grey frame closing it on the right and at the foot. The `g`'s right stem runs down and back to the page's
left edge; the `a`'s and the `l`'s stems end half a row lower than the boxes, and the `l` rises to the top.
[designed: owner, 2026-11-08, #667; T244] It is drawn with lines and the one text size, never the original's bitmap
and never a larger font. [designed: owner, 2026-12-02, #1035; T291] The measured positions are kept in cells; the
frame sits on the block's own last column and row, half a cell inside the original's 12.5 by 5.5 cells.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from goal2.ui import theme
from goal2.ui.cells import cell_w, row_px


# [confirmed: title-load-prompt.png, 8x16 pixels a cell] Stroke centres in cells (x) and rows (y).
BOX_TOP, BOX_BOTTOM = 1.47, 3.47       # the g, o and a boxes
STEM_FOOT = 3.97                       # where the a's and the l's stems end
G_FOOT = 4.47                          # the g's descender, which runs left to the edge
LETTERS = (("g", 1.44, 3.44), ("o", 4.44, 6.44), ("a", 7.44, 9.44))
L_AT = 10.44
TEXT_AT, VERSION_AT = 1, 5             # (c) NE'93 on the first row, v.2 on the last


class CornerBlock(QWidget):
    """The goal corner: `(c) NE'93`, the four lowercase box letters as line-art, `v.2`, a frame; 12 cells by 5 rows."""

    COLS, ROWS = 12, 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("cornerBlock")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def sizeHint(self) -> QSize:
        return QSize(round(self.COLS * cell_w(self)), row_px(self) * self.ROWS)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        cell, row = cell_w(self), row_px(self)
        line = max(1, round(cell / 9))
        left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        painter.setPen(QColor(theme.TEXT_NORMAL))
        painter.drawText(QRectF(TEXT_AT * cell, 0, self.width(), row), int(left), "(c) NE'93")
        painter.drawText(QRectF(VERSION_AT * cell, row * 4, self.width(), row), int(left), "v.2")
        point = lambda x, y: QPointF(x * cell, y * row)
        painter.setPen(QPen(QColor(theme.HEADING), line))
        for letter, x0, x1 in LETTERS:
            painter.drawRect(QRectF(point(x0, BOX_TOP), point(x1, BOX_BOTTOM)))
            if letter == "g":
                painter.drawPolyline([point(x1, BOX_BOTTOM), point(x1, G_FOOT), QPointF(0, G_FOOT * row)])
            elif letter == "a":
                painter.drawLine(point(x1, BOX_BOTTOM), point(x1, STEM_FOOT))
        painter.drawLine(QPointF(L_AT * cell, 0), point(L_AT, STEM_FOOT))
        # [confirmed: title-load-prompt.png, t156-013-hub.png, m244-squad.png] the dark-grey frame, right and foot;
        # [designed: T291] on every screen, where the original's in-match block meets its red scoreboard box instead.
        painter.setPen(QPen(QColor(theme.FRAME_DARK), line))
        inset = line / 2
        right, foot = self.width() - inset, self.height() - inset
        painter.drawPolyline([QPointF(right, 0), QPointF(right, foot), QPointF(0, foot)])
        painter.end()
