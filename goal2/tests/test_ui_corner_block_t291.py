"""[confirmed: title-load-prompt.png (0,0)-(110,95); t156-013-hub.png, m244-squad.png] The corner block draws the
original's lowercase box-letter `goal`, its text in place and its dark-grey frame. [designed: owner, 2026-12-02, #1035; T291]"""
import unittest

from goal2.tests import requires

requires.require(modules=("PySide6",))

from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from goal2.ui import theme  # noqa: E402
from goal2.ui.cells import cell_w, row_px  # noqa: E402
from goal2.ui.corner_block import CornerBlock  # noqa: E402


class CornerLetters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        theme.install(cls.app)

    def drawn(self, scale=1.0):
        block = CornerBlock()   # its own window: the page's scale and 4:3 stretch are set on it as a window has them
        block.setProperty("pageScale", scale)
        block.setProperty("pageStretch", theme.STRETCH)
        font = block.font()
        font.setPixelSize(round(theme.TEXT * scale))
        block.setFont(font)
        block.resize(block.sizeHint())
        image = block.grab().toImage()
        return block, image, cell_w(block), row_px(block)

    def colour_near(self, image, x, y, colour, reach=2):
        """Whether `colour` is within `reach` pixels of (x, y): the stroke's width depends on the scale."""
        want = QColor(colour).rgb() & 0xFFFFFF
        x, y = round(x), round(y)
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                px, py = x + dx, y + dy
                if 0 <= px < image.width() and 0 <= py < image.height():
                    if image.pixel(px, py) & 0xFFFFFF == want:
                        return True
        return False

    def test_the_letters_are_the_original_lowercase_goal(self):
        for scale in (1.0, 1.5, 2.0):
            with self.subTest(scale=scale):
                block, image, cell, row = self.drawn(scale)
                at = lambda c, r: (c * cell, r * row)
                for name, (c, r) in {"l reaches the top": (10.44, 0.15), "l foot": (10.44, 3.9),
                                     "g descender at the left edge": (0.1, 4.47),
                                     "g descender stem": (3.44, 4.1), "a stem below its box": (9.44, 3.8),
                                     "o box left": (4.44, 2.5), "g box left": (1.44, 2.5)}.items():
                    self.assertTrue(self.colour_near(image, *at(c, r), theme.HEADING), name)
                # no triangle: the old A's apex sat at the top middle of the third letter, and its legs crossed its middle
                self.assertFalse(self.colour_near(image, *at(8.44, 2.4), theme.HEADING, 1), "the a is a box, not an A")
                self.assertFalse(self.colour_near(image, *at(0.3, 2.5), theme.HEADING, 1), "the g starts a cell in")

    def test_the_text_sits_where_the_original_prints_it(self):
        block, image, cell, row = self.drawn()
        text = theme.TEXT_NORMAL
        self.assertFalse(any(self.colour_near(image, x, row * 0.5, text, 0) for x in range(0, int(cell * 0.9))),
                         "(c) NE'93 starts at cell 1")
        self.assertTrue(any(self.colour_near(image, x, row * 0.5, text, 0) for x in range(int(cell), int(cell * 3))))
        self.assertFalse(any(self.colour_near(image, x, row * 4.5, text, 0) for x in range(0, int(cell * 4.9))),
                         "v.2 starts at cell 5")
        self.assertTrue(any(self.colour_near(image, x, row * 4.5, text, 0) for x in range(int(cell * 5), int(cell * 8))))

    def test_a_dark_grey_frame_closes_the_block_on_its_right_and_bottom(self):
        for scale in (1.0, 2.0):
            with self.subTest(scale=scale):
                block, image, cell, row = self.drawn(scale)
                w, h = image.width(), image.height()
                for y in (h * 0.1, h * 0.5, h * 0.9):
                    self.assertTrue(self.colour_near(image, w - 1, y, theme.FRAME_DARK, 1), f"right edge at {y}")
                for x in (w * 0.05, w * 0.5, w * 0.95):
                    self.assertTrue(self.colour_near(image, x, h - 1, theme.FRAME_DARK, 1), f"bottom edge at {x}")


if __name__ == "__main__":
    unittest.main()
