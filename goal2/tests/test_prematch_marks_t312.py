"""[designed: owner playtest, 2026-12-03, under #862; T309, T312] The pre-match S09 shows the match's own mark.

[measured: 2026-12-04, the sealed engine under PyPy; the E010 reference fixture] At the `pre_match` stop `S.MARKING`
already holds 3EF8's automatic picks, and they are the game's own: the team editor's element-8 row clears them and
rebuilds the same words, and the match holds them at half time. `Stops` measures that again, in a PyPy child.

`Editor` reads S09 over the real held pre-match flow, on T170z's harness: one PyPy season pipe, the reference fixture
and a real window. The private reference is loaded locally and never embedded.
"""
import unittest

from goal2.tests import pypy_engine, requires
from goal2.tests import test_held_prematch_t170z as z
from goal2.tests.test_prematch_preview_t170s import reference_raw

requires.require(modules=("PySide6",))

from PySide6.QtCore import Qt  # noqa: E402

from goal2.game import roles  # noqa: E402
from goal2.ui.s09_player_tactics import LINES, MARK  # noqa: E402
from goal2.ui.squad_card import full_name  # noqa: E402


class Stops(unittest.TestCase):
    def test_the_pre_match_stop_holds_the_picks_the_game_itself_rebuilds(self):
        """[confirmed: goal2-archaeology docs/engine-study/marking.md, 1771:3EF8 and the final writer] The words at the
        stop are what the team editor's element-8 row rebuilds; with element 8 off the writer clears them; the keeper
        and the sweeper mark nobody; each opponent is marked once."""
        result = pypy_engine.call("goal2.tests.prematch_marks_words_t312:words_at_the_stops", reference_raw())
        found, off, rebuilt = result["found"], result["off"], result["rebuilt"]
        self.assertEqual(result["context"], "half_time", "the match played on to its next stop")
        self.assertEqual(result["tactics"] & 0x80, 0x80, "the fixture's managed team marks man to man")
        self.assertFalse(any(result["protected"].values()))
        self.assertTrue(any(found.values()), "the stop holds picks")
        self.assertEqual(found, rebuilt, "the game's own rebuild gives the same words")
        self.assertEqual(off, {slot: 0 for slot in found}, "element 8 off: no unprotected word survives")
        self.assertEqual(result["later"], found, "the same words at half time")
        for slot, role in result["roles"].items():
            if role < 2:
                self.assertEqual(found[slot], 0, f"slot {slot} (role {role}) marks nobody")
        marked = [mark for mark in found.values() if mark]
        self.assertEqual(len(marked), len(set(marked)), "each opponent marked once")


class Editor(z.WindowPipe):
    """S09 over the real held pre-match flow."""

    def test_pre_match_squad_shows_the_vacant_extra_places(self):
        self.flow.squad_capacity = 22
        squad = self.squad()
        self.assertEqual(squad.capacity(), 22)
        self.assertEqual([row['id'] for row in squad.rows()][20:], [None, None])
        self.assertEqual([row[1] for row in squad.strip.shown_texts()][20:], ['Empty place', 'Empty place'])
        self.key(Qt.Key.Key_Escape)
        self.assert_boundary()

    def starter_with_a_pick(self):
        view = self.c.view
        return next(w for w in view.eleven if view.record(w)[6] >= 2 and view.available(w)
                    and not view.record(w)[16] & 0x40 and view.marking_word(w))

    def open(self, word, side="squad"):
        squad = self.squad()
        self.pick(squad, word, side)
        self.key(Qt.Key.Key_T)
        screen = self.win.current()
        self.assertIsInstance(screen, z.PlayerTacticsScreen)
        return screen

    def test_a_starter_s_mark_line_shows_the_match_s_own_pick_by_name_and_his_role_below(self):
        word = self.starter_with_a_pick()
        target = self.c.view.marking_word(word)
        screen = self.open(word)
        self.assertEqual(len(screen.rows), 5)
        self.assertEqual(list(screen.rows[len(LINES)].texts()), [MARK, full_name(self.owner, target)])
        self.assertEqual(screen.mark_role.text(), roles.names(self.owner.state)[self.c.view.record(target)[6]])
        self.assertIsNone(self.c.view.marking_goal(word), "nobody chose it: the engine's own pick")
        self.key(Qt.Key.Key_Escape)
        self.assert_boundary()

    def test_enter_from_the_pick_goes_to_protect_zone_then_the_opponents_then_the_pick_again(self):
        """The cycle is the engine's, unchanged: [confirmed: 1771:49B8; T137] inherit, the protected zero, then the
        available opposing slots; at inherit again the engine restores its own pick."""
        word = self.starter_with_a_pick()
        pick = self.c.view.marking_word(word)
        screen = self.open(word)
        for _ in range(len(LINES)):
            self.key(Qt.Key.Key_Down)
        self.assertEqual(screen.line, len(LINES), "the cursor on the mark line")
        self.key(Qt.Key.Key_Return)
        self.settle()
        self.assertEqual(self.c.view.marking_goal(word), 0)
        self.assertEqual(list(screen.rows[len(LINES)].texts()), [MARK, "Protect zone P"])
        self.assertEqual(screen.mark_role.text(), "")
        for target in self.c.view.marking_targets:
            self.key(Qt.Key.Key_Return)
            self.settle()
            self.assertEqual(self.c.view.marking_goal(word), target)
            self.assertEqual(list(screen.rows[len(LINES)].texts()), [MARK, full_name(self.owner, target) + " P"])
            self.assertEqual(screen.mark_role.text(), roles.names(self.owner.state)[self.c.view.record(target)[6]])
        self.key(Qt.Key.Key_Return)
        self.settle()
        self.assertIsNone(self.c.view.marking_goal(word), "inherit again: the choice is the engine's")
        self.assertEqual(self.c.view.marking_word(word), pick, "and its own pick is restored")
        self.assertEqual(self.c.view.record(word)[16] & 0x40, 0)
        self.assertEqual(list(screen.rows[len(LINES)].texts()), [MARK, full_name(self.owner, pick)])
        self.key(Qt.Key.Key_Escape)
        self.assert_boundary()

    def test_a_bench_player_a_keeper_and_a_protected_player_read_as_before(self):
        """No pick, the card's word: the bench holds none; a keeper has no mark line; a chosen state keeps its words."""
        view = self.c.view
        self.assertEqual(view.marking_word(next(w for w in view.bench if view.can_mark(w))), 0, "the bench holds no pick")
        bench = next(w for w in view.bench if view.can_mark(w))
        keeper = next(w for w in view.squad if view.record(w)[6] < 2)
        screen = self.open(bench)
        self.assertEqual(list(screen.rows[len(LINES)].texts()), [MARK, "man to man"], "the card's word: the team's label")
        self.assertEqual(screen.mark_role.text(), "")
        self.key(Qt.Key.Key_Escape)
        screen = self.open(keeper)
        self.assertEqual(len(screen.rows), len(LINES), "a keeper has no mark line")
        self.key(Qt.Key.Key_Escape)
        word = self.starter_with_a_pick()
        target = self.c.view.marking_targets[0]
        for goal, text, role in ((0, "Protect zone P", ""),
                                 (target, full_name(self.owner, target) + " P",
                                  roles.names(self.owner.state)[self.c.view.record(target)[6]])):
            self.c.set_marking(word, goal)
            self.settle()
            self.assertEqual(self.c.view.record(word)[16] & 0x40, 0x40, "a chosen state is protected")
            screen = self.open(word)
            self.assertEqual(list(screen.rows[len(LINES)].texts()), [MARK, text])
            self.assertEqual(screen.mark_role.text(), role)
            self.key(Qt.Key.Key_Escape)
        self.assert_boundary()

    def test_the_captain_page_shows_the_mark_the_bench_shows(self):
        """[T388; owner playtest 2026-12-23] The bench named the man; the captain page said *Protect zone P*, the card's word for any mark
        of the player's own. [confirmed: 1771:42BC, one card for every page; t156-043-captain.png]"""
        from goal2.ui.s16_choose import ChooseScreen
        word = self.starter_with_a_pick()
        target = self.c.view.marking_targets[0]
        for goal, expected in ((target, full_name(self.owner, target)), (0, "Protect zone")):
            self.c.set_marking(word, goal)
            self.settle()
            self.flow.play(self.win.current())
            page = self.win.current()
            self.assertIsInstance(page, ChooseScreen)
            page.timer.stop()
            mark = page.cards[page.eleven.index(word)]["mark"]
            self.assertTrue(mark.startswith(expected) and mark.endswith(" P"), mark)
            self.assertEqual([card["mark"] for card in page.cards], [self.flow.model.card(w)["mark"] for w in page.eleven],
                             "the engine's own picks too")
            self.win.pop()
        self.assert_boundary()

if __name__ == "__main__":
    unittest.main()
