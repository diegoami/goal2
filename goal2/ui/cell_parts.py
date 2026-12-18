"""[designed: owner, 2026-11-08, #667; T211] The shared parts of S06 and S08 on the 16 x 32 grid: the strip, key-value lines and a typed line.

[designed: docs/design/ui-2026-11/proposal/README.md] The same parts as `squad_card` and `start_look` draw as bordered cards,
drawn with the original's grammar: a panel is a `Frame` (a rule with its lowercase label, goal2/ui/frame.py), its body is placed
by cell (goal2/ui/cells.py), nothing is padded and nothing is a card. Each keeps the interface of the part it replaces (`Strip.rows`,
`Strip.gap`, `show_rows`, `key_value`'s values with their `caption`, `LineField`'s text and cursor), so a screen and its tests read
the same names; only the geometry is the grid's.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QWidget

from goal2.ui import theme
from goal2.ui.cells import CellEdit, CellLabel, CellPara, Cells, FittedCellLabel, cell_w, row_px
from goal2.ui.frame import Frame, FrameRule, PanelOutline
from goal2.ui.screen import Clickable
from goal2.ui.squad_card import CHARACTERISTIC_CELLS, LINE_COLOUR, NAME_MAX, SKILL_CELLS, Row, colour
from goal2.ui.start_look import LineField


def key_values(rows, cols, label_cols, label_name="cardLabel"):
    """The `.kv` lines as cells: brown labels at the left, their values `label_cols + 1` cells in. Returns (widget, {key: value
    label}) as `start_look.key_value` does, each value with its `caption` label. A value is one line: it is as long as its cells."""
    area = Cells(cols, len(rows), "keyValues")
    values = {}
    for r, (key, caption) in enumerate(rows):
        caption_label = area.text(caption, label_name, 0, r, label_cols)
        value = CellLabel("", "value")
        area.put(value, label_cols + 1, r, cols - label_cols - 1)
        value.caption = caption_label
        values[key] = value
    return area, values


class CellRow(Row):
    """A row of the strip: one row of cells, one cell in from each edge, the highlight bar behind it when it is the cursor's."""

    def __init__(self, index, reserve=(2, 0)):
        Clickable.__init__(self, "listRow")
        self.index = index
        self.underline = False
        layout = QHBoxLayout(self)
        layout.setContentsMargins(theme.CELL_W, 0, theme.CELL_W, 0)
        layout.setSpacing(0)
        self.cells = []
        self.tones = []
        for cols in reserve:
            cell = CellLabel("", "rowCell", reserve=cols)
            layout.addWidget(cell, 0 if cols else 1)
            self.cells.append(cell)
            self.tones.append(theme.TEXT_BRIGHT)
        self.on = False
        self.clicked.connect(lambda: self.chosen.emit(self.index))
        self._paint()

    def _paint(self):
        # [designed: owner playtest, #754] Preserve the panel's edge underneath each roster/table row.
        Row._paint(self)
        self.setStyleSheet(self.styleSheet()+"\n#listRow { background: transparent; }")
        self.update()

    def paintEvent(self,event):
        super().paintEvent(event)
        if self.on:
            painter=QPainter(self)
            painter.fillRect(self.rect().adjusted(1,0,-1,0),QColor(theme.HIGHLIGHT))
            painter.end()


class CellWrapRow(CellRow):
    """A row of the twenty whose name may take two rows: its code in a cell of two, its name a paragraph in the cells left (wrapped at
    the characters its width holds). The same `cells`, `set`, `set_on`, `texts`, `chosen` and highlight bar as `CellRow`. [designed: T212]"""
    NAME_INSET = 4   # the two margin cells and the code's two

    def __init__(self, index):
        Clickable.__init__(self, "listRow")
        self.index = index
        self.underline = False
        layout = QHBoxLayout(self)
        layout.setContentsMargins(theme.CELL_W, 0, theme.CELL_W, 0)
        layout.setSpacing(0)
        code = CellLabel("", "rowCell", reserve=2)
        code.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        name = CellPara("", "rowCell")
        layout.addWidget(code, 0)
        layout.addWidget(name, 1)
        self.cells = [code, name]
        self.tones = [theme.TEXT_BRIGHT, theme.TEXT_BRIGHT]
        self.on = False
        self.clicked.connect(lambda: self.chosen.emit(self.index))
        self._paint()


class CellTableRow(CellRow):
    """A row of a list or a table in cells, as `squad_card.Row` (`cells`, `set`, `set_on`, `texts`, `chosen`): its cells at
    columns, `widths` cells each, `gaps` empty cells before each (none by default), the highlight bar behind them when it is the
    cursor's. `aligns` is a `Qt.AlignmentFlag` per cell (left by default). `wrap_rows` uses that many cell rows per field; `plain` retains literal names. A cell's text longer than its width is squeezed below
    the cells it needs, which `fixed_page.problems` reports: a column is never clipped. [designed: T211b]"""

    def __init__(self, index, widths, aligns=None, gaps=None, *, wrap_rows=1, plain=False, label_type=CellLabel):
        Clickable.__init__(self, "listRow")
        self.index = index
        self.underline = False
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        gaps = gaps if gaps is not None else (0,) * len(widths)
        self.area = Cells(sum(widths) + sum(gaps), wrap_rows, "rowCells")
        layout.addWidget(self.area)
        self.cells = []
        self.tones = []
        column = 0
        for number, width in enumerate(widths):
            cell = CellPara("", "rowCell") if wrap_rows > 1 else label_type("", "rowCell")
            if plain:
                cell.setTextFormat(Qt.TextFormat.PlainText)
            if aligns is not None and aligns[number] is not None:
                cell.setAlignment(aligns[number] | Qt.AlignmentFlag.AlignVCenter)
            column += gaps[number]
            self.area.put(cell, column, 0, width, wrap_rows)
            self.cells.append(cell)
            self.tones.append(theme.TEXT_BRIGHT)
            column += width
        self.on = False
        self.clicked.connect(lambda: self.chosen.emit(self.index))
        self._paint()

    def set_cells(self, texts, tones=None):
        """The texts of the cells (as `start_look.Row.set_cells`), in the colours given or the bright text's."""
        self.set(texts, tones)


class CellKeyItem(Clickable):
    """[designed: T214, #667] A direct menu action with its key caption; unlike an option list it keeps no cursor."""
    def __init__(self, text, caption, handler, cols, rows=1, primary=False):
        super().__init__("gridLine" if primary else "cellKeyItem")
        self.cols,self.rows=cols,rows
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        area = Cells(cols,rows,"keyCells")
        layout.addWidget(area)
        self.text_label = CellPara(text,"primaryText" if primary else "optionText") if rows > 1 else CellLabel(text,"optionText")
        area.put(self.text_label,0,0,cols-len(caption)-1,rows)
        area.put(CellLabel(caption,"keyCap"),cols-len(caption),0,len(caption))
        if primary:
            self.setProperty("on",True)
        self.clicked.connect(handler)


class SquadRule(QWidget):
    """A divider on the first bench row's edge, outside the player's click area."""
    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        painter = QPainter(self)
        # Keep the rule inside its clip when its top lands on a fractional device pixel.
        painter.fillRect(0, 0, self.width(), 1, QColor(theme.FRAME))
        painter.end()


class GridStrip(Frame):
    """The list on the right as the original draws it: the twenty (the eleven, a gap, the bench) or a page of twenty of the
    pool, in a frame whose rule carries the country (`-holland---`). Rows are clicked through `chosen(index on the page)`."""
    chosen = Signal(int)
    PAGE = 20
    COLS = 24   # [designed: T211] one cell in, a code and its gap, a name of up to 14 characters, a cell out, and room for a name

    def __init__(self, cols=COLS, count=PAGE, spare=0, *, compact=False):
        """`count` rows: the twenty by default (the eleven, a gap, the bench); a strip of the eleven alone (S16) takes 11, so its
        frame is as tall as its rows and no taller. `spare` rows more than the players and the gap need (S19's, for a name that takes
        two). [designed: T212]"""
        super().__init__("", "red")
        self.setObjectName("strip")
        self.cols = cols
        self.count = count
        self.compact = compact
        self.area = Cells(cols, count + (1 if count > 11 and not compact else 0) + spare, "stripRows")
        self.add(self.area, 1)
        self.rows = []
        self.gap = SquadRule() if compact else QWidget()
        if count > 11:
            self.area.put(self.gap, 0, 11, self.cols)
        else:
            self.gap.setParent(self.area)
            self.gap.hide()
        for i in range(count):
            row = self.make_row(i)
            row.chosen.connect(self.chosen.emit)
            self.area.put(row, 0, i + (1 if i > 10 and not compact else 0), self.cols)
            self.rows.append(row)
        self.gap.raise_()

    def make_row(self, index):
        return CellRow(index)

    def show_rows(self, heading, rows, current=-1, gap=True, injured=()):
        """`rows`: (code, line, name) for up to twenty rows; `current` the highlighted row (-1: none)."""
        self.set_label(heading)
        self.gap.setVisible(gap and self.count > 11)
        for i, row in enumerate(self.rows):
            self.area.move(row, 0, i + (1 if i > 10 and gap and not self.compact else 0), self.cols)
            if i < len(rows):
                code, line, name = rows[i]
                row.setProperty("injured", i in injured)
                tone = LINE_COLOUR.get(line, theme.TEXT_NORMAL)
                row.set((code, name), (tone, tone))
                row.show()
            else:
                row.set(("", ""))
                row.hide()
            row.set_on(i == current)

    def shown_texts(self):
        return [row.texts() for row in self.rows if not row.isHidden()]


class WrapStrip(GridStrip):
    """The twenty in a frame with rows to spare, as S19's: a name that does not fit one line of its cell (a live injury said after it)
    wraps onto a second row and the rows under it move down one. The same `show_rows`, `rows`, `chosen` and `shown_texts` as `GridStrip`.
    A row that needs more rows than the frame has left is squeezed, which `fixed_page.problems` reports. [designed: T212]"""

    def __init__(self, cols, spare):
        super().__init__(cols, GridStrip.PAGE, spare)

    def make_row(self, index):
        return CellWrapRow(index)

    def show_rows(self, heading, rows, current=-1, gap=True, injured=()):
        super().show_rows(heading, rows, current, gap, injured)
        import textwrap
        wide = max(1, self.cols - CellWrapRow.NAME_INSET)
        at = 0
        for i, row in enumerate(self.rows):
            height = max(1, len(textwrap.wrap(rows[i][2], wide, drop_whitespace=True))) if i < len(rows) else 1
            self.area.move(row, 0, at, self.cols, height)
            at += height
            if i == 10:
                self.area.move(self.gap, 0, at, self.cols)
                at += 1 if gap else 0


class BenchRosterRow(CellTableRow):
    """[designed: owner playtest, #754] Name, two status cells, then the original's right-hand role column."""
    def __init__(self,index):
        super().__init__(index,(14,2,2),(None,None,Qt.AlignmentFlag.AlignRight),plain=True)

    def paintEvent(self,event):
        super().paintEvent(event)
        painter=QPainter(self);painter.setPen(QColor(theme.FRAME))
        x=round(16*cell_w(self));painter.drawLine(x,0,x,self.height()-1);painter.end()


class RosterDivider(QWidget):
    def paintEvent(self,event):
        painter=QPainter(self);painter.setPen(QColor(theme.FRAME))
        painter.drawLine(0,self.height()//2,self.width()-1,self.height()//2)
        x=round(17*cell_w(self));painter.drawLine(x,0,x,self.height()-1);painter.end()


class BenchStrip(Frame):
    """[designed: owner playtest, #754] All twenty players keep a one-row baseline, including injured/marked players."""
    chosen=Signal(int)
    def __init__(self,cols=20, *, count=20, section_headers=False):
        super().__init__("","red");self.setObjectName("strip");self.cols=cols;self.count=count
        self.compact = section_headers or count > 20
        self.area=Cells(cols,25 if self.compact else 24,"benchRosterRows");self.add(self.area,1)
        self.gap=SquadRule() if self.compact else RosterDivider()
        # [designed: owner, 2026-11-27, #862/T241] At 22 places the two sections are named in the rows the
        # dropped legend frees: a header above the XI and one over the boundary rule, so the last reserve keeps
        # its row and the eleven and reserves are told apart without counting. Twenty places keeps the
        # original's unlabelled roster.
        self.headers = ()
        if self.compact:
            self.area.put(self.gap,0,12,cols)
            self.headers = (self.area.text("starting eleven","sub",0,0,cols),
                            self.area.text("reserves","sub",0,12,cols))
            for header in self.headers:
                colour(header, theme.CARD_LABEL)   # the roster's own labels, as the card's are
        else:
            self.area.put(self.gap,0,11,cols)
        self.rows=[]
        for i in range(count):
            row=BenchRosterRow(i);row.chosen.connect(self.chosen.emit)
            top = 1+i+(1 if i>10 else 0) if self.compact else i+(i>10)
            self.area.put(row,1,top,cols-2);self.rows.append(row)
        if self.compact:
            self.legend = self.area.text("I injured * ^on voff", "sub", 0, 24, cols)
            marker_words = "I injured · * marked · ^ on · v off"
            self.legend.setToolTip(marker_words)
            self.legend.setAccessibleName(marker_words)
            self.gap.raise_()
            for header in self.headers:
                header.raise_()
        else:
            self.legend=self.area.text("I injured  * marked","sub",0,22,cols)
            self.area.text("^ on  v off","sub",0,23,cols)

    def show_rows(self,heading,rows,current=-1,gap=True,injured=(),marks=None):
        self.set_label(heading);self.gap.setVisible(gap);marks=marks or {}
        if len(self.headers) > 1:
            self.headers[1].setVisible(gap)   # the boundary the reserves' header names
        for i,row in enumerate(self.rows):
            if self.compact:
                self.area.move(row,1,1+i+(1 if i>10 else 0),self.cols-2)
            else:
                self.area.move(row,1,i+(1 if i>10 and gap else 0),self.cols-2)
            if i<len(rows):
                code,line,name=rows[i];tone=LINE_COLOUR.get(line,theme.TEXT_NORMAL)
                status=("I" if i in injured else " ")+(marks.get(i,"") or " ")
                row.setProperty("injured",i in injured)
                row.set((name,status,code),(tone,theme.VALUE,tone))
                row.setAccessibleName(name+"; position "+code+("; INJURED" if i in injured else "")+("; "+{"*":"marked","^":"put on","v":"taken off"}.get(marks.get(i,""),"") if marks.get(i,"") else ""))
                row.show()
            else:row.set(("","",""));row.hide()
            row.set_on(i==current)

    def shown_texts(self):
        return [row.texts() for row in self.rows if not row.isHidden()]


class CellLineField(LineField):
    """A typed line on the grid (the desk's manager name): its text, then a block cursor one cell wide while it is active, and
    the count. [designed: owner playtest, #754] The active line is highlighted, with a contrasting block cursor."""

    def __init__(self, maximum, count=False, on_click=None):
        Clickable.__init__(self, "cellField")
        self.maximum, self.text, self.placeholder = maximum, "", ""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.shown = CellLabel("", "value")
        self.shown.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.shown)
        self.cursor = QFrame()
        self.cursor.setObjectName("cursor")
        self.cursor.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
        self.cursor.setFixedWidth(theme.CELL_W)   # a cell wide and as high as the row it is in (a fixed height rounds to a pixel more than a row at some scales)
        layout.addWidget(self.cursor)
        layout.addStretch(1)
        self.count = CellLabel("", "muted") if count else None
        if self.count is not None:
            layout.addWidget(self.count)
        self.setProperty("active", False)
        if on_click is not None:
            self.clicked.connect(on_click)
        self._show()


class CellBar(QWidget):
    """A bar of the original's two colours, filled part light grey and the rest magenta [confirmed: §3 palette, "bar, filled" and
    "bar, empty"], one row of cells across and drawn inside it: the widget is whole cells, the bar a little less than the row's
    height (the cell's top and bottom are left black, so bars of rows that touch are rows). [designed: T211]"""
    INSET = 0.2   # of the row, above and below the bar

    def __init__(self, *, segmented=False, colours=(theme.BAR_FILLED, theme.BAR_EMPTY)):
        super().__init__()
        self.setObjectName("bar")
        self.segmented = segmented
        self.filled_colour, self.empty_colour = map(QColor, colours)
        self.value = None

    def set(self, filled, cells):
        """`filled` of `cells`; None shows no bar (the value is unavailable)."""
        self.value = (filled, cells)
        self.update()

    def paintEvent(self, event) -> None:
        if self.value is None or self.value[0] is None:
            return
        filled, cells = self.value
        filled = max(0, min(cells, filled))
        inset = round(self.height() * self.INSET)
        height = self.height() - 2 * inset
        full, empty = self.filled_colour, self.empty_colour
        painter = QPainter(self)
        if self.segmented and cells:
            # [confirmed: T156-R1 step 124] One visible block per value unit.
            for index in range(cells):
                left = round(self.width() * index / cells)
                right = round(self.width() * (index + 1) / cells)
                gap = int(index + 1 < cells and right - left > 1)
                painter.fillRect(left, inset, right - left - gap, height, full if index < filled else empty)
        else:
            split = round(self.width() * filled / cells) if cells else 0
            painter.fillRect(0, inset, split, height, full)
            painter.fillRect(split, inset, self.width() - split, height, empty)
        painter.end()


class CellBars(Cells):
    """Rows of a label, a bar and a word, as `squad_card.Bars`, in cells: the label `label_cols` wide, the bar `bar_cols`, then the
    word. The same `rows`, `labels` and `set` as `Bars`."""

    def __init__(self, names, label_cols, bar_cols, word_cols, *, segmented=False, label_type=CellLabel,
                 bar_colours=(theme.BAR_FILLED, theme.BAR_EMPTY)):
        super().__init__(label_cols + bar_cols + word_cols + 2, len(names), "bars")
        self.rows, self.labels = {}, {}
        for r, name in enumerate(names):
            name_label = self.put(label_type(name, "barLabel"), 0, r, label_cols)
            colour(name_label, theme.CARD_LABEL)   # [designed: owner611; T193] brown labels, as the original's
            bar = CellBar(segmented=segmented, colours=bar_colours)
            self.put(bar, label_cols + 1, r, bar_cols)
            word = label_type("", "barWord")
            self.put(word, label_cols + bar_cols + 2, r, word_cols)
            self.labels[name], self.rows[name] = name_label, (bar, word)

    def set(self, name, filled, cells, word="", tone=theme.TEXT_BRIGHT):
        bar, word_label = self.rows[name]
        bar.set(filled, cells)
        word_label.setText(word)
        colour(word_label, tone)


class CellValues(Cells):
    """Lines of a brown label and its value, as `squad_card.KeyValues`, in cells. The same `values` and `set`."""

    def __init__(self, names, cols, label_cols):
        super().__init__(cols, len(names), "keyValues")
        self.values = {}
        for r, name in enumerate(names):
            colour(self.text(name, "kvKey", 0, r, label_cols), theme.CARD_LABEL)
            value = CellLabel("", "kvValue")
            self.put(value, label_cols + 1, r, cols - label_cols - 1)
            self.values[name] = value

    def set(self, name, text):
        self.values[name].setText(text)


class CellFacts(Cells):
    """Aligned rules of a label and values under them, as `squad_card.FactsTable`: each fact a rule with its lowercase label (red,
    as the facts' labels are: owner611) and its value under it, side by side, `widths` cells each; the value is a cell short of the
    rule's edge, the separation from the next. `rows` is the value's rows (a value that can be long wraps in them). `fitted`: a value
    of one row that is longer than its column is squeezed into it (`FittedCellLabel`), never cut [designed: T311]. The same `labels`,
    `values`, `set`, `text` and `setWordWrap`; `labels` are the rules."""

    def __init__(self, widths, rows=1, fitted=False):
        super().__init__(sum(widths.values()), 1 + rows, "facts")
        self.edges=[]
        self.labels, self.values = {}, {}
        column = 0
        for name, width in widths.items():
            rule = FrameRule(name, "red")
            value = (CellPara("", "factValue") if rows > 1 else
                     FittedCellLabel("", "factValue", limit=width - 1) if fitted else CellLabel("", "factValue"))
            self.put(rule, column, 0, width)
            self.put(value, column, 1, width - 1, rows)
            self.labels[name], self.values[name] = rule, value
            self.edges.append(column+width)
            column += width
        self.outline=PanelOutline(self,self._outline_segments)
        self.grid.addWidget(self.outline)

    def _outline_segments(self):
        # [designed: owner playtest #778] Draw above visible fact values.
        top=row_px(self)//2
        lines=[]
        for edge in [0,*self.edges]:
            x=min(self.width()-1,round(edge*cell_w(self)))
            lines.append((x,top,x,self.height()-1))
        lines.append((0,self.height()-1,self.width()-1,self.height()-1))
        return lines

    def set(self, values, tone):
        for name, value in values.items():
            self.values[name].setText(str(value))
            colour(self.values[name], tone)

    def text(self):
        return " · ".join(f"{name} {value.text()}" for name, value in self.values.items())

    def setWordWrap(self, on):
        return None   # a value is as many rows of cells as it needs, never a wrap of the font's


class CellNameLine(QFrame):
    """F2's new name on the grid: `New name`, a line of up to twelve characters, then the count. No border: the typed line is open.
    [designed: main session, 2026-11-03, T165, from s04-country.html; T211]"""

    def __init__(self):
        super().__init__()
        self.setObjectName("nameLine")
        self.area = Cells(34, 1, "nameLineCells", self)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.area)
        self.area.text("New name", "muted", 0, 0)
        self.edit = CellEdit()
        self.edit.setObjectName("nameEdit")
        self.edit.setMaxLength(NAME_MAX)
        self.edit.setFrame(False)
        self.edit.setTextMargins(0, 0, 0, 0)
        self.edit.setStyleSheet(f"background: {theme.GROUND}; color: {theme.TEXT_BRIGHT}; border: none; padding: 0px;")
        self.area.put(self.edit, 9, 0, 14)
        self.count = self.area.text("", "muted", 24, 0, 7)
        self.edit.textChanged.connect(self._count)
        self._count()

    def _count(self, *unused):
        self.count.setText(f"{len(self.edit.text())} / {NAME_MAX}")


class GridCard(Cells):
    """The S08 card on the grid, in the proposal's order [designed: T211; docs/design/ui-2026-11/proposal/README.md, s08-squad]: the name
    frame, then the facts in frames of one rule, the positions and the card's status under them, the skills at the left and the
    tactics over the characteristics at the right. The same attributes and methods as `squad_card.PlayerCard` (`code`, `name`, `facts`,
    `positions`, `readiness`, `name_line`, `skills`, `tactics`, `characteristics`, `set_card`, `edit_name`): a card is 69 x 18 cells."""
    COLS, ROWS = 69, 18
    # [designed: T212] The position frame is its heading and two value rows: a readiness of two lines (the bench's *INJURED — live
    # match*) and several card flags. [designed: owner, 2026-12-03, #1060; T311, T315] A subclass may have one value row; S08's card
    # had one under T311 and gave the other to the key line, and T315 gave it back (the pick's instructions give the row instead).
    POSITION_ROWS = 3
    FITTED_VALUES = False   # a value of one row longer than its column is fitted into it, never cut (where `POSITION_ROWS` is 2)
    FACTS = {"age": 5, "caps": 6, "goals": 7, "height": 8, "foot": 12, "performance": 15}
    POSITIONS = {"position": 19, "club position": 19, "cards": 17}
    NAME_COLS = 16
    HALF = 33   # the skills' frame; the tactics and characteristics take the rest, a cell apart

    def __init__(self, *, segmented_bars=False, bar_colours=(theme.BAR_FILLED, theme.BAR_EMPTY)):
        super().__init__(self.COLS, self.ROWS, "card")
        from goal2.game.player_card import SKILLS, TACTICS
        head = Frame("name")
        inner = Cells(self.NAME_COLS, 1, "nameRows")
        head.add(inner, 1)
        self.code = CellLabel("", "roleCode")
        inner.put(self.code, 0, 0, 1)
        self.name = CellLabel("", "h1")
        inner.put(self.name, 2, 0, self.NAME_COLS - 2)
        self.put(head, 0, 0, self.NAME_COLS, 2)
        self.facts = CellFacts(self.FACTS, rows=1)
        self.put(self.facts, self.NAME_COLS, 0, self.COLS - self.NAME_COLS, 2)
        value_rows = self.POSITION_ROWS - 1
        self.positions = CellFacts(self.POSITIONS, rows=value_rows, fitted=self.FITTED_VALUES)
        self.put(self.positions, 0, 2, sum(self.POSITIONS.values()), self.POSITION_ROWS)
        status = Frame("readiness")
        status_body = Cells(14, value_rows, "readinessRows")
        status.add(status_body, 1)
        # [designed: T212] a paragraph of the positions' value rows: "ready to play" is one, the bench's "INJURED — live match" (20
        # characters) two
        self.readiness = CellPara("", "readiness", fit_width=True)
        status_body.put(self.readiness, 0, 0, 13, value_rows)
        self.put(status, sum(self.POSITIONS.values()), 2, self.COLS - sum(self.POSITIONS.values()), self.POSITION_ROWS)
        self.name_line = CellNameLine()
        self.name_line.hide()
        self.put(self.name_line, 0, 1, 34)
        right_cols = self.COLS - self.HALF - 1
        under = 2 + self.POSITION_ROWS   # the skills' first row: under the name frame and the positions frame
        skills = Frame("skills", "red")
        self.skills = CellBars(SKILLS, 10, 20, 1, segmented=segmented_bars, bar_colours=bar_colours)
        skills.add(self.skills, 1)
        self.put(skills, 0, under, self.HALF, 1 + len(SKILLS))
        tactics = Frame("tactics", "red")
        self.tactics = CellValues(TACTICS + ("mark",), right_cols, 10)
        tactics.add(self.tactics, 1)
        self.put(tactics, self.HALF + 1, under, right_cols, 1 + len(TACTICS) + 1)
        characteristics = Frame("characteristics", "red")
        self.characteristics = CellBars(("hardness", "fitness", "energy", "morale", "leadership"),
                                        10, 9, 14, segmented=segmented_bars, bar_colours=bar_colours)
        characteristics.add(self.characteristics, 1)
        self.put(characteristics, self.HALF + 1, under + 1 + len(TACTICS) + 1, right_cols, 6)
        self.card = None

    def set_card(self, card):
        self.card = card
        self.code.setText(card["role"])
        colour(self.code, LINE_COLOUR.get(card["line"], theme.TEXT_NORMAL))
        self.name.setText(card["full_name"])
        # [designed: T193] Display-only compatibility with the existing raw card and T192's stars.
        stars = card.get("performance_bar")
        performance = ("*" * stars if stars is not None else "" if card["performance"] is None
                       else f"raw {card['performance']}")
        tone = LINE_COLOUR.get(card["line"], theme.TEXT_BRIGHT)
        self.facts.set({**{name: card[name] for name in ("age", "caps", "goals", "height", "foot")},
                        "performance": performance}, tone)
        self.readiness.setText(card["readiness"])
        self.positions.set({"position": card["position"], "club position": card["club_position"],
                            "cards": ", ".join(card["cards"]) or "none"}, tone)
        for name, value in card["skills"]:
            # [designed: owner, 2026-10-21, T99 "no numbers when you can have bars"] the bar alone.
            self.skills.set(name, value, SKILL_CELLS, "" if value is not None else "—")
        for name, word, personal in card["tactics"]:
            self.tactics.set(name, word + (" P" if personal else ""))
        self.tactics.set("mark", card["mark"] or "—")
        for name, word, bar, _raw in card["characteristics"]:
            self.characteristics.set(name, bar, CHARACTERISTIC_CELLS, word, tone=tone)

    def edit_name(self, on, text=""):
        """Show the name line in place of the name and its facts (F2), or the name again."""
        for widget in (self.name, self.facts):
            widget.setVisible(not on)
        self.name_line.setVisible(on)
        if on:
            self.name_line.edit.setText(text)
            self.name_line.edit.selectAll()
            self.name_line.edit.setFocus(Qt.FocusReason.ShortcutFocusReason)


__all__ = ["CellKeyItem", "CellBar", "CellBars", "CellFacts", "CellLineField", "CellNameLine", "CellRow", "CellTableRow", "CellValues", "CellWrapRow",
           "GridCard", "GridStrip", "WrapStrip", "BenchStrip", "key_values", "row_px"]
