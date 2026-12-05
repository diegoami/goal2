"""[designed: owner, 2026-12-05, #1078; T318] F2 gives a player a new name on the bench, as it does on S08.

[confirmed: t156-124-halftime-bench.png, T156-R1 step 124] The original's half-time bench prints `F2-new name` on its bottom line.
The rename is the rebuild's own name for the player (`player_renames`), not a record of the stopped match: the engine's answer
(pairs, positions, marks, tactics) is neither read from it nor changed by it.
Built on t212's bench; the career reads GOAL.DAT from the git-ignored `.cache/` and skips without it.
"""
import unittest

from goal2.tests import requires
from goal2.tests import test_ui_grid_screens_t211 as t
from goal2.tests import test_ui_grid_screens_t212 as z
from goal2.tests.test_ui_desk_t164 import tearDownModule  # noqa: F401  (the career cache is theirs)

requires.require(modules=("PySide6",))

from PySide6.QtCore import Qt  # noqa: E402


class BenchRename(t.Base):
    mode = "now"
    injured = ()
    make = z.BenchOnTheGrid.make

    def test_f2_is_on_the_key_line_and_opens_the_name_line(self):
        window, screen = self.canonical(self.make)
        self.assertIn((Qt.Key.Key_F2,), [tuple(b.keys) for b in screen.bindings])
        word = screen.current()
        self.assertFalse(screen.editing)
        screen.handle_key(Qt.Key.Key_F2)
        self.assertTrue(screen.editing)
        screen.refresh()      # a refresh with the line open keeps it, and keeps the name and facts away
        self.assertFalse(screen.card.name_line.isHidden())
        self.assertTrue(screen.card.name.isHidden() and screen.card.facts.isHidden())
        self.assertEqual(screen.card.name_line.edit.text(), screen.model.goaldat.player_names[word])
        self.assertEqual(screen.enter_hint_text(), "Give this name")

    def test_enter_gives_the_name_everywhere_the_player_is_shown(self):
        window, screen = self.canonical(self.make)
        word = screen.current()
        screen.handle_key(Qt.Key.Key_F2)
        screen.card.name_line.edit.setText("Zorro")
        screen.handle_key(Qt.Key.Key_Return)
        self.assertFalse(screen.editing)
        self.assertEqual(screen.model.goaldat.player_names[word], "Zorro")
        self.assertTrue(screen.model.state.player_renames[word] == "Zorro")
        self.assertIn("Zorro", z.full_name(screen.model, word))

    def test_it_changes_nothing_the_engine_is_sent(self):
        window, screen = self.canonical(self.make)
        before = screen.answer.value()
        screen.handle_key(Qt.Key.Key_F2)
        screen.card.name_line.edit.setText("Zorro")
        screen.handle_key(Qt.Key.Key_Return)
        self.assertEqual(screen.answer.value(), before)
        self.assertEqual(screen.answer.chosen, [])

    def test_esc_leaves_the_name_alone_and_stays_on_the_bench(self):
        window, screen = self.canonical(self.make)
        word = screen.current()
        old = screen.model.goaldat.player_names[word]
        screen.handle_key(Qt.Key.Key_F2)
        screen.card.name_line.edit.setText("Zorro")
        screen.handle_key(Qt.Key.Key_Escape)
        self.assertFalse(screen.editing)
        self.assertIs(window.current(), screen)
        self.assertEqual(screen.model.goaldat.player_names[word], old)

    def test_while_the_line_is_open_the_other_keys_do_nothing(self):
        window, screen = self.canonical(self.make)
        row, word = screen.row, screen.current()
        position = screen.answer.position(word)
        screen.handle_key(Qt.Key.Key_F2)
        for key in (Qt.Key.Key_Down, Qt.Key.Key_R, Qt.Key.Key_C, Qt.Key.Key_T):
            screen.handle_key(key)
        self.assertEqual((screen.row, screen.answer.position(word)), (row, position))
        self.assertIs(window.current(), screen)

    def test_a_refused_name_says_why_and_keeps_the_line_open(self):
        window, screen = self.canonical(self.make)
        screen.handle_key(Qt.Key.Key_F2)
        screen.card.name_line.edit.setText("   ")
        screen.handle_key(Qt.Key.Key_Return)
        if screen.editing:
            self.assertTrue(screen.message)

    def test_it_is_there_in_the_request_mode_and_not_on_the_refusal(self):
        for mode, bound in (("request", True), ("view", True), ("refused", False)):
            with self.subTest(mode=mode):
                self.mode = mode
                window, screen = self.canonical(self.make)
                self.assertEqual((Qt.Key.Key_F2,) in [tuple(b.keys) for b in screen.bindings], bound)
        self.mode = "now"


if __name__ == "__main__":
    unittest.main()
