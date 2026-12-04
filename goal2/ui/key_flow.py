"""[designed: owner #598] Wrap complete keyboard actions without shrinking their text."""
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtWidgets import QFrame, QLayout, QWidgetItem

class KeyFlow(QLayout):
    # [designed: T211] On the grid the rows touch (`line_spacing` 0 where the keys are a cell apart) and the keys sit on the
    # bar's bottom rows (`bottom`), so a bar of fewer rows than it was given leaves its empty rows above.
    line_spacing=None
    bottom=False
    rows=0   # the rows the bar always has, on the grid
    spread=False   # [T311] every row of the bar with more than one key shares its spare room, in cells, between them (S08)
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
        cells between keys and one between a key and its word; then one cell between keys; then each key joined to its
        word, the original's line; and only then the same three without the break, so every screen keeps its keys and
        its body rows.
        [designed: T314] The break outlives the spacing. The break is the layout the owner chose (the actions above,
        the shared keys on the last row); the gaps are its dress. So the ladder narrows and joins with the break kept
        first, and drops it last: the desk while a name is typed keeps T above the shared keys at one cell between
        them, where it used to lose the break and put them on one row."""
        cell=self._cell()
        spacings=((round(2*cell),False),(round(cell),False),(round(cell),True))   # (gap, each key joined to its word)
        options=tuple((gap,breaks,join) for breaks in (True,False) for gap,join in spacings)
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
    def _wrap(self,width,spacing,breaks,joined,measure):
        """The drawn items in the rows the plan wraps them into, each row a list of (item, width, height). Outside `measure`
        each key-word gap is opened or closed as the plan says, as its item is reached."""
        rows,x=[[]],0
        for item,w in zip(self.items,self._widths(joined)):
            if w is None:
                if breaks and x>0:
                    rows.append([]);x=0
                continue
            if item.isEmpty(): continue
            widget=item.widget()
            spacer=getattr(widget,'word_gap',None)
            if not measure and spacer is not None:
                want=0 if joined else round(self._cell())
                if spacer.sizeHint().width()!=want:
                    spacer.changeSize(want,0,spacer.sizePolicy().horizontalPolicy(),spacer.sizePolicy().verticalPolicy())
                    widget.layout().invalidate()
            entry=(item,w,item.sizeHint().height())
            if x>0 and x+w>width:
                rows.append([entry]);x=0   # a new row, from its left edge
            else:
                rows[-1].append(entry)
            x+=w+spacing
        if len(rows)>1 and not rows[-1]:
            rows.pop()
        return rows
    def arrange(self,rect,measure):
        """Place the items in rows by `plan`: a break item (`is_break`) starts a new row when the plan keeps breaks, and
        each item's key-word gap is open or closed as the plan says.
        [designed: T311] A bar as tall as the rows it uses puts each row on the cells, counted from its foot: the exact cell is
        38.4 pixels at scale 1 and a laid-out row 38, so stacked rows drift and the bar's rounded pixel, put above them, left the
        top row of three 1.2 pixels off the cell (`grid_check` allows one). From the foot the rows of a bar are 965, 1003 and 1042
        at scale 1, against the cells' 964.8, 1003.2 and 1041.6. A bar with fewer rows than it was given keeps its empty rows above.
        [T311] With `spread`, every row with more than one key shares the room it has left, in whole cells, evenly between its
        keys (never less than the plan's gap between them), so the row spans the bar. An item with `at_right` goes to its row's
        right edge when the items before it leave room."""
        margins=self.contentsMargins()
        area=rect.adjusted(margins.left(),margins.top(),-margins.right(),-margins.bottom())
        gap=self.spacing() if self.line_spacing is None else self.line_spacing
        spacing,breaks,joined=self.plan(rect.width())
        rows=self._wrap(area.width(),spacing,breaks,joined,measure)
        count=len(rows)

        def tall(row):
            return max((height for _,_,height in row),default=0)

        on_cells=None
        if self.bottom and not measure:
            if gap==0 and self.parentWidget() is not None:
                from goal2.ui import cells
                cell_h=cells.cell_h(self.parentWidget())
                if round(count*cell_h)==area.height():
                    on_cells=lambda row: area.bottom()+1-round((count-row)*cell_h)
            if on_cells is None:
                area.moveTop(area.y()+max(0,area.height()-(sum(map(tall,rows))+gap*(count-1))))
        top,y,across=area.y(),area.y(),self._cell()
        for number_row,row in enumerate(rows):
            y=on_cells(number_row) if on_cells else top
            share=0
            if self.spread and len(row)>1:
                free=int((area.width()-sum(w for _,w,_ in row)-spacing*(len(row)-1))//across)   # whole cells
                share=free//(len(row)-1)
            x=area.x()
            for number,(item,w,height) in enumerate(row):
                left=x+round(number*share*across)
                if getattr(item.widget(),'at_right',False) and number:
                    left=max(left,area.right()+1-w)
                if not measure: item.setGeometry(QRect(left,y,min(w,area.width()),height))
                x+=w+spacing
            top+=tall(row)+gap
        return y+tall(rows[-1])-rect.y()+margins.bottom()


class KeyBar(QFrame):
    def minimumSizeHint(self):
        return QSize(0,self.layout().heightForWidth(self.width())) if self.layout() else QSize(0,0)
    def sizeHint(self): return self.minimumSizeHint()
