"""[designed: owner, 2026-11-28, #674; T247] The stencil title: the original's outline screen names, drawn as line-art.

The claims it protects:
- every letter, digit and mark a title needs has strokes, and no stroke is a single point;
- a title is as tall as the rows it is given and as wide as its letters are, in the original's tall-and-narrow
  proportion [confirmed: fixtures-watch.png, team-tactics.png];
- a title too wide for the room it has is drawn shorter, never clipped;
- it paints lines, not text: every bit of its ink is inside its box and each letter keeps its own band, so two
  letters never overprint.

Nothing here needs the original's files: the letters are the rebuild's own drawing.
"""
import unittest

from goal2.tests import requires

requires.require(modules=("PySide6",))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QRegion  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from goal2.ui import theme  # noqa: E402
from goal2.ui.cells import cell_w, row_px  # noqa: E402
from goal2.ui.stencil import CONDENSE, GLYPHS, StencilTitle, advance, width_in_units  # noqa: E402

NEEDED = ("ABCDEFGHIJKLMNOPQRSTUVWXYZ" "abcdefghijklmnopqrstuvwxyz" "0123456789" " -./'·")


class Letters(unittest.TestCase):
    def test_every_letter_a_title_needs_has_its_strokes(self):
        for char in NEEDED:
            with self.subTest(char=char):
                width, strokes = GLYPHS[char]
                if char != " ":
                    self.assertGreater(len(strokes), 0, char)
                for stroke in strokes:
                    self.assertGreaterEqual(len(stroke), 2, f"{char} has a stroke shorter than a line")
                    for x, y in stroke:
                        self.assertTrue(-0.01 <= x <= width + 0.01 and -0.01 <= y <= 1.31,
                                        f"{char} inside its box: {(x, y)}")

    def test_the_letters_are_tall_and_narrow_as_the_originals(self):
        """[confirmed: team-tactics.png `Tactics` is 114 px wide by 45 tall] a letter advances about four tenths of
        the capitals' height; the rebuild's glyphs are wider than that before the condensing."""
        self.assertLess(CONDENSE, 0.7)
        wide = {char: advance(char) for char in "MmWw"}
        narrow = {char: advance(char) for char in "iIl'"}
        self.assertGreater(min(wide.values()), max(narrow.values()), "M is wider than i")

    def test_a_longer_word_is_wider(self):
        self.assertGreater(width_in_units("Results"), width_in_units("Result"))
        self.assertEqual(width_in_units(""), 0)


class Title(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        theme.install(cls.app)

    def title(self, text, rows=3, **options):
        widget = StencilTitle(text, rows, **options)
        widget.resize(widget.sizeHint())
        return widget

    def ink(self, widget):
        """(the image, its ink's left, right, top and bottom) for the drawn title."""
        image = QImage(widget.width(), widget.height(), QImage.Format.Format_RGB32)
        image.fill(QColor(theme.GROUND))
        painter = QPainter(image)
        # Only the widget's own painting: its background is the page's, which the title must leave alone.
        widget.render(painter, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
        painter.end()
        ground = QColor(theme.GROUND).rgb()
        columns, rows = [], []
        for y in range(image.height()):
            for x in range(image.width()):
                if image.pixel(x, y) != ground:
                    columns.append(x)
                    rows.append(y)
        self.assertTrue(columns, "the title drew nothing")
        return image, min(columns), max(columns), min(rows), max(rows)

    def test_it_is_as_tall_as_its_rows_and_as_wide_as_its_letters(self):
        widget = self.title("Fixtures", 3)
        self.assertEqual(widget.height(), 3 * row_px(widget), "three rows tall")
        self.assertAlmostEqual(widget.width() / widget.height(), width_in_units("Fixtures"), 1)
        self.assertGreater(widget.width(), widget.height(), "the word is wider than it is tall")

    def test_its_ink_stays_inside_its_box_and_no_letter_overprints_another(self):
        widget = self.title("Fixtures", 3)
        _, left, right, top, bottom = self.ink(widget)
        self.assertGreaterEqual(left, 0)
        self.assertLessEqual(right, widget.width() - 1)
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual(bottom, widget.height() - 1)
        self.assertGreater(right - left, widget.width() * 0.8, "the letters fill the title's width")
        # Each letter keeps its own band: the gaps between letters are columns with no ink at all.
        pen = max(1, round(cell_w(widget) / 9))   # the hairline, inset by half of it at the box's edge
        unit, origin = widget.ink_box().height() - pen, pen / 2
        bands = []
        x = 0.0
        for char in widget.text:
            width, _ = GLYPHS[char]
            bands.append((origin + x * unit, origin + (x + width * CONDENSE) * unit))
            x += advance(char) * CONDENSE
        gaps = []
        for (_, before), (after, _) in zip(bands, bands[1:]):
            gaps.append((round(before), round(after)))
        image, _, _, _, _ = self.ink(widget)
        seen = 0
        for start, end in gaps:
            if end - start <= 2 * pen:
                continue
            middle = image.height() // 2
            ground = QColor(theme.GROUND).rgb()
            blank = all(image.pixel(x, middle) == ground for x in range(start + pen, end - pen + 1))
            self.assertTrue(blank, f"letters overlap between {start} and {end}")
            seen += 1
        self.assertGreaterEqual(seen, 3, "the word has gaps between its letters to check")

    def test_a_title_too_wide_for_its_room_is_drawn_shorter_not_clipped(self):
        room = 8
        widget = self.title("Fixtures", 3, columns=room)
        self.assertEqual(widget.width(), round(room * cell_w(widget)), "as wide as its room")
        self.assertLess(widget.ink_box().height(), 3 * row_px(widget), "shorter than its rows")
        _, left, right, _, _ = self.ink(widget)
        self.assertLessEqual(right, widget.width() - 1, "nothing is drawn past the room")

    def test_it_is_line_art_in_the_body_colour_until_told_otherwise(self):
        widget = self.title("Fixtures", 3)
        self.assertEqual(widget.colour, theme.TEXT_BRIGHT)
        self.assertEqual(self.title("Fixtures", 3, colour=theme.HEADING).colour, theme.HEADING)
        self.assertTrue(widget.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents),
                        "a title is not a control")


if __name__ == "__main__":
    unittest.main()
