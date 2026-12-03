"""[designed: #573, T261] Exercise the S17 renderer with crowded and older recorded samples."""

from itertools import combinations
from types import SimpleNamespace
import unittest

from goal2.tests import requires

requires.require(modules=("PySide6",))
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from goal2.ui import theme  # noqa: E402
from goal2.ui.kits import Kits  # noqa: E402
from goal2.ui.pitch import PitchWidget  # noqa: E402


class PitchDrawing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.drawn = []
        self.display = SimpleNamespace(frame=None, code=lambda word, number: "G" if number == 1 else "D")
        self.pitch = PitchWidget(lambda: self.display, self.drawn.append, theme.load_font())
        self.addCleanup(self.pitch.close)
        self.pitch.kits = Kits((12, 15), (10, 14))
        self.pitch.resize(640, 360)

    def frame(self):
        return dict(sequence=7, selector=0, ball=[4, 12, False], players=[
            (slot, int(slot <= 11), (slot - 1) % 11 + 1, slot, 0, 0, 0, False)
            for slot in range(1, 23)
        ])

    def test_pitch_proportions_and_inner_goal_area(self):
        image = self.pitch.grab().toImage()
        area = self.pitch.field()
        self.assertAlmostEqual(area.width() / area.height(), 2.32, places=2)
        goal_area_edge = area.left() + round((area.width() - 1) * 0.065)
        self.assertEqual(image.pixelColor(goal_area_edge, area.center().y()), QColor(theme.PITCH_LINES))
        self.assertNotEqual(image.pixelColor(area.center().x() + round(area.width() * 0.063), area.center().y()),
                            QColor(theme.PITCH_LINES))

    def test_all_crowded_players_get_separate_markers(self):
        self.display.frame = self.frame()
        for width, height in ((384, 197), (640, 360), (1024, 672)):
            with self.subTest(size=(width, height)):
                self.pitch.resize(width, height)
                self.pitch.grab()
                marks = self.pitch.painted
                self.assertEqual({slot for slot, *_ in marks}, set(range(1, 23)))
                for a, b in combinations(marks, 2):
                    self.assertFalse(a[-1].intersects(b[-1]), (a, b))
                self.assertTrue(all(self.pitch.rect().contains(box) for *_, box in marks))
                self.assertEqual({text for slot, _, text, *_ in marks if slot in (1, 12)}, {"G"})
        self.assertTrue(self.drawn)
        self.assertEqual(set(self.drawn), {7})

    def test_officials_are_optional_and_the_hidden_referee_is_respected(self):
        frame = self.display.frame = self.frame()
        base = self.pitch.grab().toImage()
        frame["officials"] = dict(referee=[3, -16, False], linesmen=[[-9, -29], [9, 29]], holder=0)
        visible = self.pitch.grab().toImage()
        frame["officials"]["referee"][-1] = True
        hidden = self.pitch.grab().toImage()
        def inked(image, box):
            return any(image.pixelColor(x, y) != base.pixelColor(x, y)
                       for x in range(box.left(), box.right() + 1) for y in range(box.top(), box.bottom() + 1))
        self.display.frame = frame
        frame["officials"]["referee"][-1] = False
        self.pitch.grab()
        boxes = [box for _, box in self.pitch.painted_officials]
        self.assertEqual(len(boxes), 3)
        referee_box = boxes[-1]
        self.assertTrue(inked(visible, referee_box))
        self.assertFalse(inked(hidden, referee_box))
        for box in boxes[:2]:
            self.assertTrue(inked(hidden, box))

    def test_officials_are_the_originals_magenta_smileys_not_ball_sized_marks(self):
        """[confirmed: match-live.png, match-commentary.png; owner playtest, 2026-12-03, #1052; T302] The referee and
        linesmen are magenta smileys the size of a player's mark, never a small shape like the ball."""
        frame = self.display.frame = self.frame()
        frame["officials"] = dict(referee=[3, -16, False], linesmen=[[-9, -29], [9, 29]], holder=0)
        image = self.pitch.grab().toImage()
        self.assertEqual(len(self.pitch.painted_officials), 3)
        players = [box for *_, box in self.pitch.painted]
        for glyph, box in self.pitch.painted_officials:
            self.assertEqual(glyph, "\u263a")
            self.assertEqual(box.size(), players[0].size(), "an official's mark is a player's size")
            colours = {image.pixelColor(x, y).name() for x in range(box.left(), box.right() + 1)
                       for y in range(box.top(), box.bottom() + 1)}
            self.assertIn(QColor(theme.KEY_HINT).name(), colours)
