"""[designed: proposal, not used by the game] Draw one of the original's panels from goal2's vendored data segment.

    python3 docs/design/ui-2026-11/proposal-original-panels/panels.py 649A 26F2 1296 1230 15A4

[confirmed: opengoal2 src/pascal utility.pas `unpack_screen`, globals.pas `packed_*`] A panel is a word (its first cell, from 1), its rows, its
columns, then codes: 255 and a colour; 0 and a count, which repeats the last character; or a character. The numbers are DS offsets.
It prints the characters with ANSI colours on the original's 80 x 25 page.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from goal2.game import engine_tables  # noqa: E402

LOW = " ☺☻♥♦♣♠•◘○◙♂♀♪♫☼►◄↕‼¶§▬↨↑↓→←∟↔▲▼"
ANSI = [30, 34, 32, 36, 31, 35, 33, 37, 90, 94, 92, 96, 91, 95, 93, 97]


def unpack(data, at, page):
    """Unpack the panel at `at` over `page`, a list of 25 rows of 80 (character, colour)."""
    start = int.from_bytes(data[at:at + 2], "little") - 1
    rows, cols, i = data[at + 2], data[at + 3], at + 4
    colour, last = 7, (32, 7)
    for row in range(start // 80, start // 80 + rows):
        col = start % 80
        while col < start % 80 + cols:
            code, i = data[i], i + 1
            if code == 255:
                colour, i = data[i], i + 1
                continue
            count = 1
            if code == 0:
                count, i = data[i], i + 1
            else:
                last = (code, colour)
            for _ in range(count):
                page[row][col] = last
                col += 1


if __name__ == "__main__":
    page = [[(32, 7)] * 80 for _ in range(25)]
    for offset in sys.argv[1:]:
        unpack(engine_tables.load().ds, int(offset, 16), page)
    for line in page:
        print("".join(f"\x1b[{ANSI[colour & 15]}m{LOW[code] if code < 32 else bytes([code]).decode('cp437')}" for code, colour in line) + "\x1b[0m")
