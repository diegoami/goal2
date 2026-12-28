"""[T435, #1273] The big clock at a stop is the original's: also after R, when no sample is drawn any more, and in extra time."""

import json
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import PropertyMock, patch

from goal2.game.match_board import clock, minutes_left
from goal2.tests import requires

# (phase, minute, minutes left) [confirmed: t156-119-halftime-board.png, t156-270-quick-halftime.png, m244-extra-time-halftime.png, m244-extra-time-menu.png,
# t156-192-fulltime-board.png; opengoal2 98663526, 0791:998C, 0791:9B0C]
STOPS = (("half", 45, 45), ("half", 46, 45), ("half", 105, 15), ("extra", 90, 0), ("full", 90, 0), ("full", 120, 0), ("pause", 1, 90), ("stop", 60, 31), ("pause", 93, 28), ("pause", 91, 30))


class Rule(unittest.TestCase):
    def test_the_minutes_left_at_every_stop(self):
        for phase, minute, left in STOPS:
            self.assertEqual(minutes_left(phase, minute), left, (phase, minute))
        self.assertEqual([minutes_left(phase) for phase in ("half", "extra", "full", "pause", "before")], [45, 0, 0, None, None])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_web_app_has_the_same(self):
        module = (Path(__file__).parents[1] / "webapp" / "static" / "clock.js").as_uri()
        code = f"import({json.dumps(module)}).then(m => console.log(JSON.stringify({json.dumps(STOPS)}.map(([phase, minute]) => m.minutesLeft(phase, minute)))))"
        run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(run.stdout or "null"), [left for _, _, left in STOPS], run.stderr)

    def test_a_sample_counts_until_r(self):
        def controller(quick):
            return SimpleNamespace(quick=quick, display=SimpleNamespace(frame={"remaining": 90}), shown=lambda: [{"kind": "minute", "minute": 45}])
        self.assertEqual((clock(controller(False), "half"), clock(controller(True), "half")), (90, 45))


@requires.need(modules=("PySide6",), files=("GOAL.DAT",))
class Screens(unittest.TestCase):
    def test_after_r_the_board_and_the_menu_at_half_time_and_at_the_end(self):
        from goal2.tests.test_native_rename_screens_t353 import Screens as Reached
        from goal2.ui.native_pitch import NativePitchController
        from goal2.ui.s15_match_menu import MenuScreen
        case, page, *_ = Reached.reach(self, "half_time")
        controller = page.pitch.controller
        controller.display.frame = {"remaining": 90, "minute": 1, "score": [0, 0]}          # R in the first minute: the last sample that was drawn
        with patch.object(NativePitchController, "quick", new_callable=PropertyMock, return_value=True):
            board = page._open_board()
            self.assertEqual(board.band.clock.digits(), "45")
            page.window_.pop()
            page.escape()
            menu = page.window_.current()
            self.assertIsInstance(menu, MenuScreen)
            self.assertEqual(menu.band.clock.digits(), "45")
            for phase, left in (("half", 45), ("full", 0)):
                menu.phase = phase
                menu._show_band("HALF TIME")
                self.assertEqual(menu.band.clock.digits(), str(left), phase)


if __name__ == "__main__":
    unittest.main()
