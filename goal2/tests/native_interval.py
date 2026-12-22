"""[T379] Test helper: at half time the native window shows the board, then S15, as the original (T156-R1 steps 118-124).

`to_bench` takes the player's path from there to the bench: a key on the board (Enter) gives the match menu, whose *players*
(Space) opens the bench. Elsewhere it presses nothing.
"""


def to_bench(window, key):
    from PySide6.QtCore import Qt
    from goal2.ui.s15_match_menu import MenuScreen
    from goal2.ui.s20_board import BoardScreen

    board = window.current()
    if isinstance(board, BoardScreen):
        key(Qt.Key.Key_N if board.save_summary else Qt.Key.Key_Return)   # a full-time board's summary question: N
    if isinstance(window.current(), MenuScreen):
        key(Qt.Key.Key_Space)
    return window.current()
