"""S22 Help: the original's help text, from the imported GOAL.HLP, over the screen F1 was pressed on.

[designed: owner, 2026-11-03, #526, #536; docs/design/ui-2026-11, S22 and its mockup s22-help.html] F1 on any screen
opens it; Esc closes it and returns to the same screen. The text is the player's own GOAL.HLP from the data folder
(imported by S01), decoded as code page 437, in the window's VGA font, and it scrolls with ↑↓, PgUp/PgDn and the
mouse wheel. The mockup's viewer is illustrative (no capture of the original's help viewer exists yet), so the text
is shown whole, as the file holds it. With no GOAL.HLP imported, the box says so in plain words and how to add it.

GOAL.HLP is CR LF text [confirmed: goal2-archaeology sources/goal-hlp.md, "CR LF line ends"]; a DOS text file ends
at its first Ctrl-Z (0x1A), the end-of-file mark, which is not text [derived: the MS-DOS text-file convention].
No byte of GOAL.HLP is in the repository (CLAUDE.md rule 14): the tests write a stand-in of their own.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QTextBlockFormat, QTextCursor
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QStackedLayout, QTextEdit, QWidget

from goal2.desktop import data_setup
from goal2.ui import theme
from goal2.ui.cell_parts import CellKeyItem
from goal2.ui.cells import Cells
from goal2.ui.corner_block import CornerBlock
from goal2.ui.country_parts import framed
from goal2.ui.screen import LINE_HEIGHT, Screen

DOS_EOF = b"\x1a"
# [designed: T163 6a] The way to add GOAL.HLP without a career open is to start the new window with the folder that
# holds it: its own import (`python -m goal2.ui --import FOLDER`, data_setup.WINDOW_MANIFEST), not the old window's
# (`goal2.desktop.data_setup`, whose manifest asks for the Core's boot state). [designed: owner decision 14, #526;
# T164] With a career open, the desk's *re-import data* does it (goal2/ui/s06_desk.py).
IMPORT_COMMAND = "python -m goal2.ui --import FOLDER"
NO_HELP = ("goal2 has no help text: {name} was not imported with your data files.\n\n"
           "To add it, put {name} in the folder that holds your data files and import that folder again: start "
           "goal2 with " + IMPORT_COMMAND + ", FOLDER being that folder. The other files stay as they are. With a "
           "career open, re-import data on the manager's desk does the same.")


def decode(raw: bytes) -> str:
    """GOAL.HLP's bytes as text: up to the DOS end-of-file mark, code page 437, CR LF read as one line end."""
    return raw.split(DOS_EOF, 1)[0].decode("cp437").replace("\r\n", "\n")


def help_text(path: Path):
    """The help text at `path`, or None when there is no file there."""
    try:
        return decode(Path(path).read_bytes())
    except FileNotFoundError:
        return None


class Scrim(QWidget):
    """The screen under a box, dimmed. [derived: docs/design/ui-2026-11/mockups/style.css, `.scrim`]"""

    def __init__(self,parent=None,alpha=None):
        super().__init__(parent)
        self.alpha=theme.SCRIM_ALPHA if alpha is None else alpha

    def paintEvent(self, event):
        painter = QPainter(self)
        colour = QColor(theme.GROUND)
        colour.setAlpha(self.alpha)
        painter.fillRect(self.rect(), colour)


class HelpScreen(Screen):
    GRID = True   # [designed: owner, #667; T216]
    title = "help"
    shows_title_bar = False
    escape_text = "close"
    offers_help = False

    def __init__(self, window, under, target: data_setup.Paths):
        # [designed: T243] The help names the screen F1 was pressed on, as S21's boxes name the screen they open
        # over, so its labels describe the active screen.
        under_title = getattr(under, "title", "") if under is not None else ""
        self.title = f"{under_title} · help" if under_title else "help"
        super().__init__(window)
        self.under = under
        self.text = help_text(target.help)
        self.bind((Qt.Key.Key_Up,), "", lambda: self.scroll(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.scroll(1), shown=False)
        self.bind((), "scroll", None, captions=("↑", "↓"))
        self.bind((Qt.Key.Key_PageUp,), "", lambda: self.scroll(-1, page=True), shown=False)
        self.bind((Qt.Key.Key_PageDown,), "", lambda: self.scroll(1, page=True), shown=False)
        self.bind((), "page", None, captions=("PgUp", "PgDn"))
        # The screen F1 was pressed on, as it was, under the scrim.
        backdrop = QLabel()
        backdrop.setObjectName("backdrop")
        if under is not None:
            backdrop.setPixmap(under.grab(under.body.parentWidget().geometry()))
        backdrop.setScaledContents(True)
        backdrop.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        host = QWidget()
        host.setObjectName("overlayHost")
        stack = QStackedLayout(host)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setStackingMode(QStackedLayout.StackingMode.StackAll)
        self.scrim = Scrim(host)
        self.scrim.setObjectName("scrim")
        stack.addWidget(backdrop)
        stack.addWidget(self.scrim)
        stack.setCurrentWidget(self.scrim)
        self.body_layout.addWidget(host, 1)
        self._dialog()

    def _dialog(self):
        """[designed: #673, T267] Keep the full line width by putting the context and Close above the viewer."""
        body_rows = theme.ROWS - self.KEY_ROWS
        header_rows = CornerBlock.ROWS
        layout = QHBoxLayout(self.scrim)
        layout.setContentsMargins(0, 0, 0, 0)
        area = Cells(theme.COLS, body_rows, "helpBody")
        layout.addWidget(area)

        header = Cells(theme.COLS, header_rows, "helpHeader")
        header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        header.setStyleSheet("#helpHeader { background: " + theme.GROUND + "; }")
        area.put(header, 0, 0, theme.COLS, header_rows)
        header.put(CornerBlock(), 0, 0, CornerBlock.COLS, header_rows)
        header.text(self.title, "h2", 13, 2, 63)
        self.close_button = CellKeyItem("Close", "Esc", self.escape, 12, primary=True)
        header.put(self.close_button, 76, 2, 12)

        cols = theme.COLS - 2
        viewer_rows = body_rows - header_rows - 1
        dialog, inner = framed("the original's help", cols, viewer_rows)
        dialog.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        dialog.setStyleSheet("#frame { background: " + theme.GROUND + "; }")
        self.viewer = QTextEdit()
        self.viewer.setObjectName("helpText")
        self.viewer.setReadOnly(True)
        self.viewer.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.viewer.setStyleSheet("border: none; padding: 0px;")
        self.viewer.document().setDocumentMargin(0)
        self.viewer.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewer.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewer.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.viewer.setPlainText(self.text if self.text is not None else NO_HELP.format(name=data_setup.HELP_NAME))
        spaced = QTextCursor(self.viewer.document())
        spaced.select(QTextCursor.SelectionType.Document)
        block = QTextBlockFormat()
        block.setLineHeight(LINE_HEIGHT, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        spaced.mergeBlockFormat(block)
        inner.put(self.viewer, 1, 0, cols - 2, viewer_rows)
        area.put(dialog, 1, header_rows, cols, viewer_rows + 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.scrim.raise_()

    def shown(self):
        self.scrim.raise_()

    def line_step(self) -> int:
        """One line of the help text, in the viewer's scroll units (pixels)."""
        return max(1, round(self.viewer.fontMetrics().lineSpacing() * LINE_HEIGHT / 100))

    def scroll(self, direction, page=False):
        """↑↓ scroll a line, PgUp/PgDn a page (the viewer's height)."""
        bar = self.viewer.verticalScrollBar()
        bar.setValue(bar.value() + direction * (bar.pageStep() if page else self.line_step()))

    def shown_text(self) -> str:
        return self.viewer.toPlainText()
