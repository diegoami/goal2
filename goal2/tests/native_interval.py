"""[T379] Test helper: at half time the native window shows the board, then S15, as the original (T156-R1 steps 118-124).

`to_bench` takes the player's path from there to the bench: a key on the board (Enter) gives the match menu, whose *players*
(Space) opens the bench. Elsewhere it presses nothing.

[T401, #1220] After the final whistle the same call takes the shortest way out: the board, S15's *exit*, N to the summary question and
a key on the group's table. `ended` says that the match's own screens are over.
"""
ENDED = ('resuming', 'after_results', 'bulletin', 'publishing', 'finished')


def ended(day):
    return day.phase in ENDED


def to_bench(window, key):
    from PySide6.QtCore import Qt
    from goal2.ui.s15_match_menu import MenuScreen
    from goal2.ui.s20_board import BoardScreen

    board = window.current()
    if isinstance(board, BoardScreen):
        key(Qt.Key.Key_N if board.save_summary else Qt.Key.Key_Return)   # a full-time board's summary question: N
    elif getattr(board, 'onward', None) is not None and type(board).__name__ == 'NativeTournamentScreen':
        key(Qt.Key.Key_Return)
    menu = window.current()
    if isinstance(menu, MenuScreen):
        key(Qt.Key.Key_Return if menu.phase == 'full' else Qt.Key.Key_Space)
    return window.current()
