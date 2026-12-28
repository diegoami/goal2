"""The new window: one main window that holds one screen at a time, on a stack.

[designed: owner, 2026-11-03, #526, #536; docs/design/ui-2026-11 §3, "Navigation"] One screen at a time, as in the
original. `push` opens a screen over the current one, `pop` returns to the one under it (Esc, by default) and
`replace_home` empties the stack and starts again from a screen: S01 until the data is imported, then S02 Start, and
the manager's desk (S06) once a career is open (`open_career`) [designed: T164, #538]. F1 on any screen opens the help (S22) over it, and Esc there
returns to the same screen. [designed: T163, #537; docs/design/ui-2026-11 §1, the journey]
Closing the window never loses unsaved progress silently: it asks S21's save question first (`closeEvent`), and
`leave` closes once the player has answered (F10's questions or the close button's). [designed: T168, #542]

The page is composed for 90 x 28 cells of 16 x 32 (1440x896), presented at 4:3 (a 1.2 vertical stretch, letterboxed), and
scales as a whole with the window [designed: owner, 2026-11-08, #667; T209], as today's fixed pages do
[designed: docs/design/ui-2026-11 §3, "Text size"; T101]: the window's central widget is
`goal2.desktop.fixed_page.FixedPage` with its stretch, and each screen's lengths are recorded and scaled when it
is pushed.
"""
from __future__ import annotations

from PySide6.QtCore import QMargins, QTimer, Qt
from PySide6.QtWidgets import QMainWindow, QStackedWidget

from goal2.desktop import data_setup, fixed_page
from goal2.ui import start_look, theme


class Window(QMainWindow):
    def __init__(self, target: data_setup.Paths | None = None, choose=None):
        super().__init__()
        self.target = target if target is not None else data_setup.paths()
        self.choose = choose   # the folder chooser S01 uses (None: the system's)
        self.setWindowTitle("goal2")
        self.family = theme.load_font()
        self.setFont(self._font())
        # [designed: T163] the start and new-game screens' additions (goal2/ui/start_look.py) follow the theme's sheet
        self.sheet = theme.stylesheet(self.family) + start_look.stylesheet()
        self.page = QStackedWidget()
        self.page.setObjectName("page")
        self.frame = fixed_page.FixedPage(self.page, self.sheet, self, logical=theme.PAGE, stretch=theme.STRETCH,
                                          text=theme.TEXT, aspect=(4, 3))
        self.frame.setStyleSheet(f"#fixedPage {{ background: {theme.GROUND}; }}")
        self.setCentralWidget(self.frame)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.stack = []
        self.career = None   # the open career, a DesktopModel, once S02 or S04 opened one
        self.leaving = False   # the player chose to quit: closing asks nothing more [designed: T168]
        self.resize(*self.default_size())
        self._opened = False   # shown once: the system's frame is known from then on [T437]

    def _font(self):
        return theme.text_font(self.family)

    @staticmethod
    def default_size(available=None):
        """[designed: owner, 2026-11-09, #667] The size a new window opens at: the 4:3 page's own size (`theme.PICTURE`, 1440x1080,
        no side bars), or the screen's available area when that is smaller, the page then letterboxed in it. A desktop
        clamps a top-level window to its work area (a measured Windows runner gave 1440x1061 for 1440x1080), so the
        window asks for what can exist. `available` is a QSize or QRect; the primary screen's by default."""
        if available is None:
            from PySide6.QtGui import QGuiApplication
            screen = QGuiApplication.primaryScreen()
            available = screen.availableGeometry() if screen is not None else None
        if available is None or available.isEmpty():
            return theme.PICTURE
        return min(theme.PICTURE[0], available.width()), min(theme.PICTURE[1], available.height())

    def showEvent(self, event):
        super().showEvent(event)
        if not self._opened:
            self._opened = True
            QTimer.singleShot(0, self.fit_screen)

    def _surroundings(self):
        """(the system's frame round the window as QMargins, the screen's free area)."""
        handle, screen = self.windowHandle(), self.screen()
        return (handle.frameMargins() if handle is not None else QMargins()), (screen.availableGeometry() if screen is not None else None)

    def fit_screen(self):
        """[T437; measured: the owner's playtest of 0.3.0-rc.3, 1920 x 1080 at 125 %] The opening size is the inside's, so the title bar pushed the last
        row, where a match asks its questions, under the taskbar. Once the frame is known the window with its frame goes inside the free area. A size
        above the opening one was chosen and stays, and so does a window without a frame of the system. A smaller one goes inside too: Windows cuts a
        window that is higher than the screen, so the opening size can come back smaller [measured: hosted Windows, 1061 for 1080]."""
        margins, available = self._surroundings()
        if margins.isNull() or available is None or available.isEmpty() or self.isMaximized() or self.isFullScreen():
            return
        opening = self.default_size(available)
        if self.width() > opening[0] or self.height() > opening[1]:
            return
        across, down = margins.left() + margins.right(), margins.top() + margins.bottom()
        width, height = min(self.width(), available.width() - across), min(self.height(), available.height() - down)
        self.resize(width, height)
        frame = self.frameGeometry().topLeft()
        self.move(max(available.left(), min(frame.x(), available.left() + available.width() - width - across)),
                  max(available.top(), min(frame.y(), available.top() + available.height() - height - down)))

    # The stack.
    def current(self):
        return self.stack[-1] if self.stack else None

    @staticmethod
    def _left(screen):
        """[designed: T319] Tell a screen it stops being the current one (S02 stops its tune)."""
        left = getattr(screen, "left", None)
        if left is not None:
            left()

    def push(self, screen):
        if self.stack:
            self._left(self.stack[-1])
        self.stack.append(screen)
        self.page.addWidget(screen)
        fixed_page.record(self.page)
        fixed_page.apply(self.page, self.frame.scale, self.sheet, self.frame.stretch, self.frame.text)
        self.page.setCurrentWidget(screen)
        self.setFocus()
        screen.shown()
        return screen

    def pop(self):
        """Back to the screen under the current one; the bottom screen stays."""
        if len(self.stack) < 2:
            return self.current()
        screen = self.stack.pop()
        self._cancel_squad_edit(screen)
        self.page.removeWidget(screen)
        screen.deleteLater()
        self.page.setCurrentWidget(self.stack[-1])
        self.setFocus()
        self.stack[-1].shown()
        return self.stack[-1]

    def remove(self, screen):
        """[T401] Take a screen from under the current one, which stays shown; the current one itself goes as by `pop`."""
        if screen not in self.stack or len(self.stack) < 2:
            return
        if screen is self.stack[-1]:
            self.pop()
            return
        self.stack.remove(screen)
        self.page.removeWidget(screen)
        screen.deleteLater()

    def replace_home(self, screen):
        """Empty the stack and start from `screen`."""
        if self.stack:
            close_native_round = getattr(self.stack[0], 'close_native_round', None)
            if close_native_round is not None:
                close_native_round()
        while self.stack:
            old = self.stack.pop()
            self._left(old)
            self._cancel_squad_edit(old)
            stop = getattr(old, 'stop_assistant', None)
            if stop is not None:
                stop(close=True)
            self.page.removeWidget(old)
            old.deleteLater()
        return self.push(screen)

    @staticmethod
    def _cancel_squad_edit(screen):
        cancel = getattr(screen, 'cancel_squad_edit', None)
        if cancel is not None:
            cancel()

    def start(self):
        """The first screen: S01 while the data folder lacks GOAL.DAT, else S02 Start.
        [designed: T328, T329, T333] The window is native: its new career is a native new game and S02 opens native
        saves; it reads no template (docs/tasks/T333.md)."""
        from goal2.ui.s01_import import ImportScreen
        from goal2.ui.s02_start import StartScreen
        if data_setup.complete(self.target.data, data_setup.WINDOW_MANIFEST, data_setup.WINDOW_OPTIONAL):
            return self.replace_home(StartScreen(self))
        return self.replace_home(ImportScreen(self, self.target, self.choose))

    def open_career(self, model, pages=()):
        """A career started (S04) or loaded (S02): its bulletin pages first (S05), if it has any, then the manager's
        desk (S06), the career's home. [designed: owner, 2026-11-03, #509] The Python route has no bulletins yet, so
        a new career goes straight to the desk until the news is ported. [designed: T164, #538]"""
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.ui.s06_desk import DeskScreen
        native_desk = None
        if isinstance(model, NativeSaveOwner):
            from goal2.ui.native_desk import NativeDeskScreen
            native_desk = NativeDeskScreen(self, model)
        if self.career is not None and self.career is not model:
            from goal2.game.best_twenty_jobs import close_model
            from goal2.ui.match_day import close_window
            close_model(self.career)
            close_window(self)
        self.career = model
        pages = list(pages)
        if pages:
            from goal2.ui.s05_bulletin import BulletinScreen
            if native_desk is not None:
                return self.replace_home(BulletinScreen(self, pages, lambda: self.replace_home(native_desk)))
            return self.replace_home(BulletinScreen(self, pages, lambda: self.open_career(model)))
        return self.replace_home(native_desk if native_desk is not None else DeskScreen(self, model))

    def open_help(self):
        """F1: the help (S22) over the current screen."""
        from goal2.ui.s22_help import HelpScreen
        return self.push(HelpScreen(self, self.current(), self.target))

    # Keys go to the current screen; a screen with a typed line (S03's year, S04's name) sees the key's text first.
    def keyPressEvent(self, event):
        # [designed: owner #612] A held key must not cross screen boundaries.
        if event.isAutoRepeat() and event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            event.accept()
            return
        # [owner playtest, 2026-12-03, #1055; T301] The key's own modifiers, for a binding that reads Shift (R, P): the
        # application's global modifier state does not follow every key event (a synthesised or remote one).
        self.key_modifiers = event.modifiers()
        screen = self.current()
        typed = getattr(screen, "type_text", None)
        if typed is not None and typed(event.key(), event.text()):
            event.accept()
            return
        if screen is not None and screen.handle_key(event.key()):
            event.accept()
            return
        super().keyPressEvent(event)

    def leave(self):
        """Quit once the player has answered: F10's questions, or the close button's. Nothing more is asked."""
        self.leaving = True
        self.close()

    def closeEvent(self, event):
        """Closing the window: each screen on the stack that holds something running ends it first (S17 cancels its
        match through the bridge, publishing nothing). [designed: T166, #540] Then, when the open career has unsaved
        progress (the model's `unsaved`), the window stays and asks *Do you want to save this game?* (S21): Y the name
        box then close, N close, Esc stay, with the cancelled match's screens gone. Nothing unsaved closes at once.
        [designed: T168, #542; T87's question, docs/desktop-management.md]"""
        # [designed: T183c] Assistant cleanup does not classify S08 as a match
        # screen, so cancelling the save-on-close question keeps its old stack.
        from goal2.game.best_twenty_jobs import close_model
        if self.career is not None:
            close_model(self.career)
        for screen in self.stack:
            self._cancel_squad_edit(screen)
            stop = getattr(screen, 'stop_assistant', None)
            if stop is not None:
                stop(close=True)
        running = [screen for screen in self.stack if getattr(screen, "closing", None) is not None]
        for screen in reversed(running):
            screen.closing()
        if self.leaving or self.career is None or not self.career.unsaved:
            super().closeEvent(event)
            return
        event.ignore()
        from goal2.ui.s21_save import BoxScreen, ask_to_save
        # The cancelled match's screens go down to the stack's base (the desk, which also ends its match day's
        # bridges: its `closing` is no reason to keep what is above it).
        if any(screen is not self.stack[0] for screen in running):
            while len(self.stack) > 1:
                self.pop()
        while isinstance(self.current(), BoxScreen) and len(self.stack) > 1:
            self.pop()
        ask_to_save(self, self.career, self.leave)

    def focusNextPrevChild(self, next_):
        """Tab is a key of the screens (S03's starting year), not a move of Qt's focus. [designed: owner decision 9,
        #526; docs/design/ui-2026-11 §3, "The keyboard"]"""
        return False
