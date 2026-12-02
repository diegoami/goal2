"""[designed: T170cj/#566, #1020] The finals-news press from the original's own saved menu, against the sealed press.

The retained original menu is the 1992/stage-2 Denmark career just before the Play at cursor 1105 that shows the
finals-squad page and returns to the manager menu with no round (goal2#1020). The original (the Core under Unicorn,
`core_rounds(..., nonround=True)`) and the sealed route (`SeasonSession.press()` in the PyPy worker) press once from
that menu: the seven record fields and the boundaries must be equal, and both must call the press `finals_news`.
Slow and fixture-bound: it needs Unicorn, the player's own GOAL files in .cache and the retained menu (a private file
of the owner's keep folder, GOAL2_KEEP); without any of them it does not run."""
import os
import unittest
from pathlib import Path

from goal2.tests import pypy_engine, requires, season_oracle as so, test_season_1992_t170e as proof

KEEP = Path(os.environ.get("GOAL2_KEEP", "/home/diego/projects/goal2-keep"))
BEFORE = KEEP / "T170e-milestone" / "round-20-before.g2core"


@requires.need(**proof.NEEDS, slow=True)
class FinalsPress(unittest.TestCase):
    def test_the_finals_news_press_equals_the_original(self):
        if not BEFORE.is_file():
            self.skipTest(f"the retained menu {BEFORE} is not here")
        blob = BEFORE.read_bytes()
        core = so.core_rounds(blob, proof.GOAL_DAT, 1, nonround=True)[0]
        self.assertEqual(core.kind, "finals_news")
        self.assertEqual((core.before["stage"], core.before["cursor"], core.before["count"]), (3, 1105, 1345))
        self.assertEqual(core.after["cursor"], 1105, "no fixture was routed")
        component = so.component_of(blob, proof.GOAL_DAT)
        sealed = pypy_engine.call("goal2.tests.season_oracle:sealed_rounds", component, 1, True)[0]
        self.assertEqual(sealed.kind, "finals_news")
        so.check("finals-news press", core.fields, sealed.fields)
        self.assertEqual((core.before, core.after), (sealed.before, sealed.after))
        changed = [n for n in so.FIELDS if core.start[n] != core.fields[n]]
        self.assertIn("game", changed)
        self.assertIn("7B62", changed)


if __name__ == "__main__":
    unittest.main()
