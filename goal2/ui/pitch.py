"""S17's field, match markers and commentary overlay.

[designed: T261, #573] Paint the selected pitch sample in the main window and acknowledge its sequence
after painting. A fixed field aspect and distinct marker shapes help players follow crowded play.

[confirmed: F013, kit424d599 seg_0791_05.asm:535–598] The field uses the sample grid, with row coordinates
across the width of play and column coordinates along its length. [confirmed: 0791:9372, 0791:05C6]
The outfield markers use the five existing display styles. [confirmed: T96] Version-two recordings
include match officials and the ball holder. Version-one recordings still render their field and players.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygon
from PySide6.QtWidgets import QSizePolicy, QWidget

from goal2.desktop.pygame_viewer import DEFAULT_MARKS, DRAW_ORDER, GRID, MARGIN, glyph
from goal2.ui import theme

WIDTH, HEIGHT = 1000, 560   # [designed: s17-pitch.html, `.pitch` 1000x560]
FIELD_ASPECT = 2.32         # [derived: #573, match-live.png]


# The samples' team that plays at home: the fixture's side B (`DesktopModel.home`) [confirmed: F031 "Venue"; #562].
HOME = 1


KEEPERS = (1, 12)   # the keepers' slots [confirmed: 0791:045D/0691; pygame_viewer.py `glyph`]


def side_colour(team: int, kits, keeper: bool = False) -> str:
    """The colour of a side's marks: its kit (goal2/ui/kits.py), the keeper in the second colour. [#583]"""
    return kits.colour(team, keeper)


def _badge_ink(fill):
    channels = (fill.redF(), fill.greenF(), fill.blueF())
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    luminance = sum(weight * value for weight, value in zip((0.2126, 0.7152, 0.0722), linear))
    return QColor(theme.GROUND if luminance >= 0.179 else theme.TEXT_BRIGHT)


SMILEY = "\u263a"   # [confirmed: match-live.png] the officials' glyph, CP437 1


def _marker_box(point, area, size, placed):
    """Use the sampled centre when clear. Resolve a collision on a nearby badge-sized grid."""
    x = min(max(point.x() - size // 2, area.left()), area.right() - size + 1)
    y = min(max(point.y() - size // 2, area.top()), area.bottom() - size + 1)
    box = QRect(x, y, size, size)
    if not any(box.intersects(other) for other in placed):
        return box
    nearest, best_distance = None, float("inf")
    step = size + 1
    for ay in range(area.top(), area.bottom() - size + 2, step):
        vertical = (ay - y) ** 2
        for ax in range(area.left(), area.right() - size + 2, step):
            distance = vertical + (ax - x) ** 2
            if distance < best_distance:
                candidate = QRect(ax, ay, size, size)
                if not any(candidate.intersects(other) for other in placed):
                    nearest, best_distance = candidate, distance
    return nearest


class PitchWidget(QWidget):
    """Paints `screen.display.frame`; calls `on_drawn(sequence)` once a sample has been painted."""

    def __init__(self, display_source, on_drawn, family):
        super().__init__()
        self.setObjectName("pitch")
        # [designed: T212, #862] S17 assigns the widget and the drawing envelope inside it.
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.page_painted = True          # repainted when the window rescales (fixed_page.apply)
        self.display_source = display_source
        self.on_drawn = on_drawn
        self.family = family
        self.marks = DEFAULT_MARKS
        self.kits = None                  # the match's kits (goal2/ui/kits.py), set by S17 at kick-off
        self.enlarged = False
        self.commentary = []              # the enlarged commentary's lines, oldest first
        self.painted = []                 # what the last paint drew: (slot, team, text, colour, QRect)
        self.painted_officials = []       # the officials the last paint drew: (glyph, QRect) [T302]
        # [confirmed: match-commentary.png; #1058, T306] the commentary view: every line of the match, each in its side's
        # colour, scrolled `commentary_offset` rows back from the newest; `commentary_drawn` is what the last paint showed
        self.commentary_colours = []
        self.commentary_offset = 0
        self.commentary_page = 1
        self.commentary_drawn = []
        # [designed: #862] The share of the widget's height the field's drawing takes (S17: 18 of its 21 rows): the field keeps the
        # proportions it had in 18 rows, centred, and the rows the widget gains are surround.
        self.field_share = 1.0

    def sizeHint(self):
        return QSize(WIDTH, HEIGHT)

    # Geometry, in widget pixels.
    def scale(self) -> float:
        return self.width() / WIDTH

    def drawing(self) -> QRect:
        """Where the field's drawing goes: the widget's width by `field_share` of its height, centred. [designed: #862]"""
        height = round(self.height() * self.field_share)
        return QRect(0, (self.height() - height) // 2, self.width(), height)

    def scale_y(self) -> float:
        """The vertical scale: the page's 1.2 stretch makes the widget taller than its width's scale (T209)."""
        return self.drawing().height() / HEIGHT

    def field(self) -> QRect:
        drawing = self.drawing()
        pad = max(1, round(28 * self.scale()))
        width = max(1, min(drawing.width() - 2 * pad, round((drawing.height() - 2 * pad) * FIELD_ASPECT)))
        height = max(1, round(width / FIELD_ASPECT))
        return QRect(drawing.left() + (drawing.width() - width) // 2,
                     drawing.top() + (drawing.height() - height) // 2, width, height)

    def at(self, gx, gy) -> QPoint:
        """Map a sample position into the field and its immediate margins."""
        field = self.field()
        sx, sy = (field.width() - 1) / (2 * GRID[1]), (field.height() - 1) / (2 * GRID[0])
        gx = max(-GRID[0] - MARGIN[0], min(GRID[0] + MARGIN[0], gx))
        gy = max(-GRID[1] - MARGIN[1], min(GRID[1] + MARGIN[1], gy))
        return QPoint(round(field.left() + (gy + GRID[1]) * sx), round(field.top() + (gx + GRID[0]) * sy))

    def type_at(self, size) -> QFont:
        """The page's text at `size` page pixels: the widget's own font (it carries the page's stretch, so a glyph is
        as wide as the cell) at the vertical scale's pixel size. [designed: T209; the same size and stretch as the page]"""
        font = QFont(self.font())
        font.setFamily(self.family)
        font.setPixelSize(max(1, round(size * self.scale_y())))
        return font

    # Painting.
    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            self._paint(painter)
        finally:
            painter.end()
        frame = getattr(self.display_source(), "frame", None)
        if frame is not None:
            self.on_drawn(frame["sequence"])

    def _paint(self, painter):
        scale = self.scale()
        # [designed: T261] A solid low-contrast surround keeps off-field markers legible.
        painter.fillRect(self.rect(), QColor(theme.PITCH_SURROUND).darker(420))
        painter.fillRect(self.field(), QColor(theme.GROUND))
        self._lines(painter, scale)
        display = self.display_source()
        self.painted = []
        self.painted_officials = []
        frame = getattr(display, "frame", None)
        if frame is not None:
            self._players(painter, display, frame)
        if self.enlarged:
            self._commentary(painter, scale)

    def _lines(self, painter, scale):
        """[designed: T261] Give the penalty area, goal area and goal separate line depths."""
        pen = QPen(QColor(theme.PITCH_LINES))
        pen.setWidth(max(1, round(2 * scale)))
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        field = self.field()
        painter.drawRect(field.x(), field.y(), field.width() - 1, field.height() - 1)
        centre = field.center()
        painter.drawLine(centre.x(), field.top(), centre.x(), field.bottom())
        for side in (-1, 1):
            line = field.left() if side < 0 else field.right()
            for depth, span in ((0.16, 0.67), (0.065, 0.30), (-0.022, 0.15)):
                back = line - side * round(depth * (field.width() - 1))
                half_height = round(span * field.height() / 2)
                top, bottom = centre.y() - half_height, centre.y() + half_height
                painter.drawLine(line, top, back, top)
                painter.drawLine(back, top, back, bottom)
                painter.drawLine(back, bottom, line, bottom)

    def _players(self, painter, display, frame):
        area = self.drawing()
        size = max(1, min(area.width(), area.height(), round(24 * self.scale())))
        font = QFont(self.font())
        font.setFamily(self.family)
        font.setStretch(100)
        font.setPixelSize(max(1, round(size * 0.72)))
        painter.setFont(font)
        officials = frame.get("officials") or {}
        holder = officials.get("holder")
        players = {p[0]: p for p in frame["players"]}
        placed = []
        occupied = set()
        # [designed: T261] Give the previous foreground markers first choice of the sampled location.
        for slot in reversed(DRAW_ORDER):
            _, team, number, word, px, py, _state, hidden = players[slot]
            if hidden:
                continue
            point = self.at(px, py)
            occupied.add((point.x(), point.y()))
            box = _marker_box(point, area, size, placed)
            if box is None:
                continue
            placed.append(box)
            keeper = slot in KEEPERS
            code = display.code(word, number)
            text = code if keeper else glyph(self.marks, slot, code, frame["selector"], holder)
            colour = side_colour(team, self.kits, keeper)
            fill = QColor(colour)
            ink = _badge_ink(fill)
            painter.setBrush(fill)
            painter.setPen(ink if slot == holder else Qt.PenStyle.NoPen)
            badge = box.adjusted(0, 0, -1, -1)
            if keeper:
                painter.drawRect(badge)
            else:
                painter.drawEllipse(badge)
            painter.setPen(ink)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
            self.painted.append((slot, team, text, colour, box))
        if officials:
            self._officials(painter, officials, area, size, placed)
        bx, by, hidden = frame["ball"]
        ball = self.at(bx, by)
        if not hidden and (ball.x(), ball.y()) not in occupied:
            side = max(2, round(6 * self.scale()))
            painter.fillRect(ball.x() - side // 2, ball.y() - side // 2, side, side, QColor(theme.TEXT_BRIGHT))

    def _officials(self, painter, officials, area, size, placed):
        referee_x, referee_y, hidden = officials["referee"]
        coordinates = list(officials["linesmen"])
        if not hidden:
            coordinates.append((referee_x, referee_y))
        # [confirmed: match-live.png, match-commentary.png; owner playtest, 2026-12-03, #1052; T302] the original's
        # officials are magenta smileys, a player's size: a small mark was taken for the ball.
        painter.setPen(QColor(theme.KEY_HINT))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        crisp = QFont(painter.font())
        crisp.setStyleStrategy(QFont.StyleStrategy.NoAntialias)   # the glyph's own pixels, as the original's
        crisp.setPixelSize(max(1, round(size * 1.1)))              # a player's mark across, not a letter's
        painter.setFont(crisp)
        for x, y in coordinates:
            slot = _marker_box(self.at(x, y), area, size, placed)
            if slot is None:
                continue
            placed.append(slot)
            painter.drawText(slot, Qt.AlignmentFlag.AlignCenter, SMILEY)
            self.painted_officials.append((SMILEY, slot))

    def _commentary(self, painter, scale):
        """Space: the match's commentary in a larger panel over the right part of the pitch, scrolled back
        `commentary_offset` rows from the newest. [confirmed: match-commentary.png; designed: owner #597, #1058, T306]"""
        import textwrap
        field = self.field()
        panel = QRect(round(field.left() + field.width() * 0.45), field.top() + round(6 * scale),
                      round(field.width() * 0.55) - round(6 * scale), field.height() - round(12 * scale))
        painter.fillRect(panel, QColor(theme.GROUND))
        pen = QPen(QColor(theme.HEADING))
        pen.setWidth(max(1, round(2 * scale)))
        painter.setPen(pen)
        painter.drawRect(panel)
        painter.setFont(self.type_at(theme.TEXT))
        line = round(theme.TEXT * 1.5 * self.scale_y())
        painter.setPen(QColor(theme.HEADING))
        painter.drawText(panel.left() + line, panel.top() + line, "COMMENTARY")
        content = panel.adjusted(line, 2 * line, -line, -line // 2)
        columns = max(1, content.width() // max(1, painter.fontMetrics().horizontalAdvance("M")))
        rows = []
        for number, text in enumerate(self.commentary):
            tone = self.commentary_colours[number] if number < len(self.commentary_colours) else None
            for part in textwrap.wrap(text, columns, drop_whitespace=True) or [""]:
                rows.append((part, tone or theme.TEXT_BRIGHT))
        page = max(1, content.height() // line)
        self.commentary_page = page
        self.commentary_offset = max(0, min(self.commentary_offset, max(0, len(rows) - page)))
        end = len(rows) - self.commentary_offset
        shown = rows[max(0, end - page):end]
        self.commentary_drawn = shown
        for index, (text, tone) in enumerate(shown):
            painter.setPen(QColor(tone))
            painter.drawText(QRect(content.left(), content.top() + index * line, content.width(), line),
                             int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
