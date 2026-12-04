"""[designed: owner #598] Wrap complete keyboard actions without shrinking their text."""
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtWidgets import QFrame, QLayout, QWidgetItem

class KeyFlow(QLayout):
    # [designed: T211] On the grid the rows touch (`line_spacing` 0 where the keys are a cell apart) and the keys sit on the
    # bar's bottom rows (`bottom`), so a bar of fewer rows than it was given leaves its empty rows above.
    line_spacing=None
    bottom=False
    rows=0   # the rows the bar always has, on the grid
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items=[]
    def addItem(self,item): self.items.append(item)
    def count(self): return len(self.items)
    def itemAt(self,index): return self.items[index] if 0<=index<len(self.items) else None
    def takeAt(self,index): return self.items.pop(index) if 0<=index<len(self.items) else None
    def insertWidget(self,index,widget):
        self.addChildWidget(widget)
        self.items.insert(max(0,index),QWidgetItem(widget))
        self.invalidate()
    def expandingDirections(self): return Qt.Orientation(0)
    def hasHeightForWidth(self): return True
    def heightForWidth(self,width):
        height=self.arrange(QRect(0,0,width,0),True)
        if self.rows and self.parentWidget() is not None:
            from goal2.ui import cells
            height=max(height,cells.span_px(self.parentWidget(),self.rows))
        return height
    def setGeometry(self,rect):
        super().setGeometry(rect)
        self.arrange(rect,False)
    def minimumSize(self):
        size=QSize()
        for item in self.items: size=size.expandedTo(item.minimumSize())
        margins=self.contentsMargins()
        return size+QSize(margins.left()+margins.right(),margins.top()+margins.bottom())
    def sizeHint(self): return self.minimumSize()
    def _cell(self):
        from goal2.ui import cells
        parent=self.parentWidget()
        return cells.cell_w(parent) if parent is not None else 16
    def _widths(self,joined):
        """Each item's width (None for a break, 0 for a hidden item): its own width, its key-word gap closed when
        `joined` (an item's `word_gap`, a spacer of a cell)."""
        out=[]
        for item in self.items:
            widget=item.widget()
            if getattr(widget,'is_break',False):
                out.append(None);continue
            if item.isEmpty():
                out.append(0);continue
            width=item.sizeHint().width()
            spacer=getattr(widget,'word_gap',None)
            if spacer is not None:
                width-=spacer.sizeHint().width()
                if not joined: width+=round(self._cell())
            out.append(width)
        return out
    def plan(self,width):
        """(gap between keys, breaks, joined): the most spacious key line that keeps the bar's `rows`, from the items'
        widths now. [designed: owner, 2026-12-03, #1060; T307] First the screen's actions, a break, the shared keys, two
        cells between keys and one between a key and its word; then without the break; then one cell between keys; then
        each key joined to its word, the original's line, so every screen keeps its keys and its body rows."""
        cell=self._cell()
        options=((round(2*cell),True,False),(round(2*cell),False,False),(round(cell),False,False),(round(cell),False,True))
        if not self.rows:
            return options[0]
        for gap,breaks,joined in options:
            if self._rows(width,gap,breaks,self._widths(joined))<=self.rows:
                return gap,breaks,joined
        return options[-1]
    def _rows(self,width,gap,breaks,widths):
        margins=self.contentsMargins()
        width=width-margins.left()-margins.right()
        x,rows=0,1
        for w in widths:
            if w is None:
                if breaks and x>0: x,rows=0,rows+1
                continue
            if not w: continue
            if x>0 and x+w>width: x,rows=0,rows+1
            x+=w+gap
        return rows
    def arrange(self,rect,measure):
        """Place the items in rows by `plan`: a break item (`is_break`) starts a new row when the plan keeps breaks, and
        each item's key-word gap is open or closed as the plan says.
        [designed: T311] A bar as tall as the rows it uses puts each row on the cells, counted from its foot: the exact cell is
        38.4 pixels at scale 1 and a laid-out row 38, so stacked rows drift and the bar's rounded pixel, put above them, left the
        top row of three 1.2 pixels off the cell (`grid_check` allows one). From the foot the rows of a bar are 965, 1003 and 1042
        at scale 1, against the cells' 964.8, 1003.2 and 1041.6. A bar with fewer rows than it was given keeps its empty rows above."""
        margins=self.contentsMargins()
        area=rect.adjusted(margins.left(),margins.top(),-margins.right(),-margins.bottom())
        gap=self.spacing() if self.line_spacing is None else self.line_spacing
        spacing,breaks,joined=self.plan(rect.width())
        widths=self._widths(joined)
        on_cells=None
        if self.bottom and not measure:
            count=self._rows(rect.width(),spacing,breaks,widths)
            if gap==0 and self.parentWidget() is not None:
                from goal2.ui import cells
                cell=cells.cell_h(self.parentWidget())
                if round(count*cell)==area.height():
                    on_cells=lambda row: area.bottom()+1-round((count-row)*cell)
            if on_cells is None:
                used=self.arrange(rect,True)-margins.top()-margins.bottom()
                area.moveTop(area.y()+max(0,area.height()-used))
        x,y,height,row=area.x(),area.y(),0,0
        def next_row():
            nonlocal y,height,row
            row+=1
            y=on_cells(row) if on_cells else y+height+gap
            height=0
        for item,w in zip(self.items,widths):
            if w is None:
                if breaks and x>area.x():
                    x=area.x();next_row()
                continue
            if item.isEmpty(): continue
            widget=item.widget()
            spacer=getattr(widget,'word_gap',None)
            if not measure and spacer is not None:
                want=0 if joined else round(self._cell())
                if spacer.sizeHint().width()!=want:
                    spacer.changeSize(want,0,spacer.sizePolicy().horizontalPolicy(),spacer.sizePolicy().verticalPolicy())
                    widget.layout().invalidate()
            height_=item.sizeHint().height()
            if x>area.x() and x+w>area.right()+1:
                x=area.x();next_row()
            if not measure: item.setGeometry(QRect(x,y,min(w,area.width()),height_))
            x+=w+spacing;height=max(height,height_)
        return y+height-rect.y()+margins.bottom()


class KeyBar(QFrame):
    def minimumSizeHint(self):
        return QSize(0,self.layout().heightForWidth(self.width())) if self.layout() else QSize(0,0)
    def sizeHint(self): return self.minimumSizeHint()
