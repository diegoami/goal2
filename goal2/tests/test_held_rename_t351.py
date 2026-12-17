"""[designed: T351, #1129] F2 at the held pre-match bench: the worker, the seam, the controller and the held model.

[confirmed: goal2-archaeology T145] `Match.answer(edit_only=True, names={word: text})` types the text into the original's own
name editor at a stopped team menu. goal2 asks for one rename, and checks the reply by the name arrays only
(`goal2.game.held_rename`). The first class needs no pipe; the second holds a real retained PyPy pipe, over the reference
state, as `test_held_prematch_t170z` (its own cases are not run again here).
"""
import time
import unittest
from unittest import mock

from goal2.tests import test_held_prematch_t170z as T
from goal2.tests.test_prematch_preview_t170s import reference_raw


class Check(unittest.TestCase):
    """`held_rename.check_rename` over the real reference memory: no pipe, no engine."""

    def setUp(self):
        from goal2.engine.original_match.image import Image
        from goal2.tests import requires
        requires.require(files=('GOAL.DAT',))
        self.image = Image.from_bytes(reference_raw())
        self.memory = self.image.memory_component()

    def written(self, word, initial, surname):
        from goal2.engine.original_match.image import Image
        from goal2.tests.test_held_names_t349 import write_name
        image = Image.from_memory_component(self.memory)
        write_name(image, word, initial, surname)
        return image.memory_component()

    def word(self):
        from goal2.core.views import Memory, squad
        from goal2.game.native_squad_menu import active_manager
        from goal2.engine.original_match.image import Image
        image = Image.from_memory_component(self.memory)
        return next(row['player'] for row in squad(Memory(image), active_manager(image)[0]) if row['player'])

    def test_the_editor_name_in_the_name_arrays_only_is_accepted(self):
        from goal2.game.held_rename import check_rename
        word = self.word()
        self.assertEqual(check_rename(self.memory, self.written(word, 'Q', 'Zxqwv'), word, 'q zxqwv'), 'Q Zxqwv')

    def test_a_name_the_editor_would_not_leave_is_refused(self):
        from goal2.game.held_rename import check_rename
        word = self.word()
        with self.assertRaisesRegex(ValueError, 'expected name'):
            check_rename(self.memory, self.written(word, 'Q', 'Other'), word, 'q zxqwv')

    def test_another_players_name_changing_is_refused(self):
        from goal2.game.held_rename import check_rename
        word = self.word()
        after = self.written(word, 'Q', 'Zxqwv')
        from goal2.engine.original_match.image import Image
        from goal2.tests.test_held_names_t349 import write_name
        image = Image.from_memory_component(after)
        write_name(image, word + 1, 'Z', 'Intruder')
        with self.assertRaisesRegex(ValueError, "another player's name"):
            check_rename(self.memory, image.memory_component(), word, 'q zxqwv')

    def test_text_the_editor_cannot_take_or_that_changes_nothing_is_refused_before_a_request(self):
        from goal2.game.held_rename import expected_name
        word = self.word()
        for text in ('', ' lead', 'x' * 13, 'caf\u00e9'):
            with self.assertRaises(ValueError, msg=repr(text)):
                expected_name(self.memory, word, text)
        from goal2.core.views import Memory
        from goal2.engine.original_match.image import Image
        same = Memory(Image.from_memory_component(self.memory)).raw_player_name(word)
        with self.assertRaisesRegex(ValueError, 'already that'):
            expected_name(self.memory, word, same)


class HeldRenamePipe(T.WindowPipe):
    """The retained session at the held pre-match decision; the t170z cases are not run again."""

    def names(self, view=None):
        from goal2.game.memory_names import read
        return read((view or self.c.view)._memory)

    def test_a_squad_player_and_a_pool_player_are_renamed_by_the_original_editor(self):
        view = self.c.view
        squad_word = next(w for w in view.bench if w)
        pool_word = next(w for w in view.pool if w)
        before = self.names()
        for word, text, expected in ((squad_word, 'q zxqwv', 'Q Zxqwv'), (pool_word, 'r yxqwu', 'R Yxqwu')):
            sent = len(self.sent)
            self.c.rename_player(word, text)
            self.assertTrue(self.c.pending)
            self.settle()
            self.assertIsNot(self.c.view, view)
            view = self.c.view
            self.assertEqual(self.sent[sent][0], 'answer')
            self.assertEqual(self.sent[sent][1]['answer'], {'edit_only': True, 'names': {word: text}})
            initials, surnames = self.names()
            self.assertEqual(f'{initials[word]} {surnames[word]}', expected)
            self.assertEqual(self.flow.model.goaldat.player_names[word], expected[2:])
        after_initials, after_surnames = self.names()
        changed = [w for w in range(len(after_initials))
                   if (before[0][w], before[1][w]) != (after_initials[w], after_surnames[w])]
        self.assertEqual(changed, sorted({squad_word, pool_word}))
        # the season's route boundary is the owner's, untouched by the held edit
        self.assert_boundary()

    def test_the_model_asks_the_controller_and_the_screen_shows_the_new_name(self):
        view = self.c.view
        word = next(w for w in view.bench if w)
        s = self.squad()
        self.pick(s, word)
        self.flow.timer.stop()
        self.flow.model.rename_player(word, 'q zxqwv')
        self.assertTrue(self.c.pending)
        self.settle()
        self.flow.timer.start()
        self.assertEqual(self.flow.model.card(word)['full_name'], 'Q Zxqwv')

    def test_f2_on_the_held_squad_screen_types_the_name_and_the_strip_shows_it(self):
        """[designed: T351; confirmed: docs/play-guide.md C30b] F2 opens the name line, Enter asks the engine, the reply renames."""
        from PySide6.QtCore import Qt
        word = next(w for w in self.c.view.bench if w)
        s = self.squad()
        self.pick(s, word)
        self.key(Qt.Key.Key_F2)
        self.assertTrue(s.editing)
        s.card.name_line.edit.setText('q zxqwv')
        sent = len(self.sent)
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.sent[sent][1]['answer'], {'edit_only': True, 'names': {word: 'q zxqwv'}})
        self.assertFalse(s.editing)
        self.settle()
        self.assertIn('Q Zxqwv', [texts[1] for texts in s.strip.shown_texts()])
        self.assertEqual(s.card.card['full_name'], 'Q Zxqwv')
        # a name the player already has is refused on the line, and nothing is sent
        self.key(Qt.Key.Key_F2)
        s.card.name_line.edit.setText('q zxqwv')
        sent = len(self.sent)
        self.key(Qt.Key.Key_Return)
        self.assertEqual(len(self.sent), sent)
        self.assertTrue(s.editing)
        self.assertIn('already', s.message)

    def test_a_refused_text_sends_nothing(self):
        word = next(w for w in self.c.view.bench if w)
        sent = len(self.sent)
        for text in ('', ' lead', 'x' * 13):
            with self.assertRaises(ValueError):
                self.flow.model.rename_player(word, text)
        with self.assertRaises(ValueError):
            self.c.rename_player(0, 'q zxqwv')
        outsider = next(w for w in range(1, 3061) if w not in self.c.view.squad and w not in self.c.view.pool)
        with self.assertRaises(ValueError):
            self.c.rename_player(outsider, 'q zxqwv')
        self.assertEqual(len(self.sent), sent)
        self.assertEqual(self.c.status, 'ready')

    def test_the_same_name_again_sends_nothing(self):
        word = next(w for w in self.c.view.bench if w)
        self.c.rename_player(word, 'q zxqwv')
        self.settle()
        sent = len(self.sent)
        with self.assertRaisesRegex(ValueError, 'already that'):
            self.c.rename_player(word, 'q zxqwv')
        self.assertEqual(len(self.sent), sent)

    def test_a_reply_that_changes_another_name_loses_the_session(self):
        """[designed: T351] The host's check is real: a reply whose name arrays differ in another player's entry is refused."""
        from goal2.game.memory_names import read as real
        word = next(w for w in self.c.view.bench if w)
        before = self.c.view._memory

        def reading(component):
            initials, surnames = real(component)
            if component != before:                      # the reply's memory: another player's surname is changed
                surnames = list(surnames)
                surnames[word + 1] = 'Intruder'
            return initials, surnames

        with mock.patch('goal2.game.held_rename.read', side_effect=reading):
            self.c.rename_player(word, 'q zxqwv')
            self.wait()
        self.assertEqual(self.c.status, 'lost')
        self.assertIn("another player", self.c.message)

    def wait(self):
        end = time.monotonic() + 120
        while self.c.pending and time.monotonic() < end:
            self.flow.poll()
            self.app.processEvents()
            time.sleep(0.002)
        self.flow.poll()


# The t170z cases are inherited and are not this module's: keep the harness, drop its tests.
for _name in [n for n in dir(T.WindowPipe) if n.startswith('test_')]:
    setattr(HeldRenamePipe, _name, None)
del _name

if __name__ == '__main__':
    unittest.main()
