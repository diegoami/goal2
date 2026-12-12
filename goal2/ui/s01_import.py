"""S01 Import your data: the first start's screen over `goal2.desktop.data_setup`'s check and copy.

[designed: owner, 2026-11-02, T153; owner, 2026-11-03, #526, #536; docs/design/ui-2026-11, S01 and its mockup
s01-import.html] On the first start only, the player chooses the folder that holds the data files. The screen shows
each file, what it is for and the result of its check (found and verified, missing, not the right file); GOAL.HLP,
the original's help that F1 shows, is optional. What is wrong is said in plain words, `data_setup`'s own. Enter
chooses the folder, Esc quits. The rules (names, digests, what is optional, what is copied where) are
`data_setup`'s, unchanged: this screen only shows them.

[designed: owner, 2026-11-03, #527, D2; T163, #537] The new window's careers run on the Python route, so its files are
`data_setup.TEMPLATE_MANIFEST` (`WINDOW_MANIFEST` until T329): GOAL.DAT and the E010 half-time template that a new career starts from. The Core's boot
state, which the mockup's third row names, is not asked for; the template takes its row.

[designed: T329, #509] In the native window, which `python -m goal2.ui` opens, the files are
`data_setup.WINDOW_MANIFEST`: GOAL.DAT alone. The template's row is optional there (`WINDOW_OPTIONAL`), taken for the
template mode's careers when the folder has it; the standalone friendly plays on a native new game (T332). The template
mode (`Window.start`) still asks for `TEMPLATE_MANIFEST`.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QFrame

from goal2.desktop import data_setup
from goal2.ui import theme
from goal2.ui.cells import CellPara, Cells, FittedCellLabel
from goal2.ui.corner_block import CornerBlock
from goal2.ui.country_parts import framed
from goal2.ui.screen import Screen, set_para

# What each file is needed for, as the S01 mockup says it; GOAL.HLP is marked optional, as data_setup.OPTIONAL has
# it. [designed: docs/design/ui-2026-11/mockups/s01-import.html; T153]
NEEDED_FOR = {
    data_setup.DATA_NAME: "countries, players, fixtures",
    data_setup.HELP_NAME: "original help (F1), optional",
    data_setup.TEMPLATE_NAME: "a new career's start",   # [designed: T163] in the place of the boot state's row
    data_setup.BOOT_NAME: "title music, optional",   # [designed: owner, 2026-12-05, #1057; T319] data_setup.IF_MATCHING
}
# [designed: T329] the native window's words for the template's row: an optional file, for the standalone friendly
NATIVE_NEEDED_FOR = dict(NEEDED_FOR, **{data_setup.TEMPLATE_NAME: "template careers, optional"})
ROWS = (data_setup.DATA_NAME, data_setup.HELP_NAME, data_setup.TEMPLATE_NAME,   # the mockup's order
        data_setup.BOOT_NAME)                                                  # [T319] after them

# The check column's words, by result. [designed: s01-import.html for the first two; T162 for the others]
CHECK = {
    "verified": ("✓ found, verified", "good"),
    "missing": ("✗ missing in this folder", "bad"),
    "wrong": ("✗ not the right file", "bad"),
    "absent": ("not in this folder (optional)", "none"),
    "unchecked": ("not checked yet", "none"),
    # [designed: owner, 2026-12-05, #1057; T319] another build of GOAL.EXE refuses nothing: the title is silent.
    "other": ("another build: no title music", "none"),
}
INTRO = ("goal2 plays the original's game from your own data files. Choose the folder that holds them; goal2 checks "
         "each file and copies it into its data folder. Your saved careers are never touched.")


def checks(folder, manifest=None, optional=None) -> dict:
    """Each file's check in `folder`, by `data_setup`'s own rules: 'verified', 'missing', 'wrong' or, for an
    optional file the folder does not have, 'absent'; for GOAL.EXE (IF_MATCHING) 'other' when it is another build.
    `manifest` and `optional` are the window's (`Window.manifests`; T329), by default the template mode's."""
    manifest = data_setup.TEMPLATE_MANIFEST if manifest is None else manifest
    optional = data_setup.OPTIONAL if optional is None else optional
    found = dict(data_setup.problems(folder, manifest, optional))
    optional = {name for name, _ in optional if (name, _) not in manifest}
    taken = {name for name, _ in data_setup.matching(folder)}
    out = {}
    for name in ROWS:
        if name in {n for n, _ in data_setup.IF_MATCHING}:   # [T319] never a refusal
            out[name] = ("verified" if name in taken else
                         "absent" if data_setup.find(folder, name) is None else "other")
        elif name in found:
            out[name] = found[name]
        elif name in optional and data_setup.find(folder, name) is None:
            out[name] = "absent"
        else:
            out[name] = "verified"
    return out


class FixedWidthBox(QFrame):
    """[designed: T186] Measure wrapped content at this box's actual fixed width."""
    def minimumSizeHint(self):
        hint=super().minimumSizeHint()
        if self.layout() is not None:
            needed=self.layout().totalHeightForWidth(self.width())
            if needed>=0:
                hint.setHeight(needed)
        return hint


class ImportScreen(Screen):
    GRID = True   # [designed: owner, #667; T214]
    title = "first start"
    pre_game = True
    shows_title_bar = False
    escape_text = "quit"

    def __init__(self, window, target: data_setup.Paths, choose=None):
        super().__init__(window)
        self.target = target
        self.choose = choose or (lambda: QFileDialog.getExistingDirectory(self, "The folder with your data files")
                                 or None)
        self.folder = None
        self.manifests = window.manifests()    # [designed: T329] the native window's or the template mode's files
        self.needed_for = NATIVE_NEEDED_FOR if self.manifests[0] == data_setup.WINDOW_MANIFEST else NEEDED_FOR
        self.result = {name: "unchecked" for name in ROWS}
        self._build()
        self.set_enter("Choose folder…", self.choose_and_import)

    def _build(self):
        """[designed: T268] Keep the corner and instructions above the full-width checks and refusal text."""
        cols = theme.COLS
        body = Cells(cols, theme.ROWS - self.KEY_ROWS, "importBody")
        self.body_layout.addWidget(body, 1)
        body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        text_col = CornerBlock.COLS + 1
        addition = "GOAL2 ADDITION"
        addition_col = cols - len(addition) - 3
        body.text(self.title, "h2", text_col, 0, addition_col - text_col)
        body.text(addition, "tagNew", addition_col, 0, len(addition) + 2)
        body.put(CellPara(INTRO, "sub", fit_width=True), text_col, 1, cols - text_col - 2, 4)

        frame, inner = framed("import your game data", cols, 13)
        for col, head, width in ((1, "file", 24), (26, "needed for", 33), (60, "check", 30)):
            inner.text(head, "cardLabel", col, 0, width)
        self.cells = {}
        for row, name in enumerate(ROWS, 1):
            inner.text(name, "value", 1, row, 24)
            inner.text(self.needed_for[name], "sub", 26, row, 33)
            status = FittedCellLabel("", "value")
            inner.put(status, 60, row, 29)
            self.cells[name] = status
        self.error = CellPara("", "error", fit_width=True)
        inner.put(self.error, 1, 5, cols - 2, 8)  # [designed: T215] room for complete Windows refusal paths
        body.put(frame, 0, CornerBlock.ROWS, cols, 14)

        folder, inner = framed("folder", cols, 4)
        self.folder_label = CellPara("", "fieldValue", fit_width=True)
        self.folder_label.setTextFormat(Qt.TextFormat.PlainText)
        inner.put(self.folder_label, 1, 0, cols - 2, 4)
        body.put(folder, 0, 21, cols, 5)
        self._show()

    def _show(self, message=""):
        for name, cell in self.cells.items():
            text, kind = CHECK[self.result[name]]
            cell.setText(text)
            cell.setProperty("check", kind)
            from goal2.ui.squad_card import colour
            colour(cell,{"good":theme.GOOD,"bad":theme.BAD}.get(kind,theme.TEXT_NORMAL))
            cell.style().unpolish(cell)
            cell.style().polish(cell)
        self.message = message
        set_para(self.error, message)
        self.error.setVisible(bool(message))
        self.folder_label.setText(str(self.folder) if self.folder is not None else "—")

    def check_text(self, name) -> str:
        return self.cells[name].text()

    def choose_and_import(self):
        """Enter: choose a folder, check each file, and import it; True once imported (the window goes on to S02
        Start). A refused folder stays on screen with each file's check and the plain words of the refusal."""
        folder = self.choose()
        if not folder:
            return False
        return self.offer(folder)

    def offer(self, folder) -> bool:
        self.folder = folder
        self.result = checks(folder, *self.manifests)
        try:
            data_setup.import_folder(folder, self.target, *self.manifests)
        except data_setup.ImportRefused as exc:
            self._show(f"{exc}\nChoose the folder that holds all the files.")
            return False
        except data_setup.SetupError as exc:
            self._show(str(exc))
            return False
        self._show()
        from goal2.ui.s02_start import StartScreen
        self.window_.replace_home(StartScreen(self.window_))
        return True

    def escape(self):
        """Esc quits: S01 is the first screen. [designed: docs/design/ui-2026-11, S01: "Quit (Esc)"]"""
        self.window_.close()
