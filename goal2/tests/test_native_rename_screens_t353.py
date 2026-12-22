"""[designed: T353, #1129, #1133] F2 on the in-match team-menu screens: the pause, half-time, substitution and extra-time stops.

[confirmed: goal2-archaeology T145; docs/play-guide.md C30b] F2 opens the name line with the player's name, the first key replaces
it, Enter sends the original's own editor visit through the driver's verified edit, and the screen reads the new name from the
stopped match's memory when the reply arrives (never the static GOAL.DAT, #1133). The stops are the canned ones of the pause
and half-time tests over the reference memory: no engine process (T350's tests and the held pipe of T351 hold the engine).
"""
import unittest

from goal2.game.season import canonical_hash
from goal2.tests import requires
from goal2.tests.test_native_driver_t170ac import event
from goal2.tests.test_prematch_preview_t170s import reference_raw
from goal2.tests.test_stopped_view_t170af import respond

requires.require(modules=('PySide6',), files=('GOAL.DAT',))

from PySide6.QtCore import Qt

from goal2.tests import test_native_pitch_t170ad as _pitch

CONTEXTS = {
    'pause': dict(pause_controls=True, kind='pause'),
    'half_time': dict(half_time_controls=True, kind='half_time'),
    'substitution': dict(substitution_controls=True, kind='substitution'),
    'extra_time': dict(extra_time_controls=True, kind='extra_time', half=1),
}


class Screens(unittest.TestCase):
    def reach(self, context):
        """The stop `context` over the reference memory, on a real NativePitchScreen with its real screen: (case, page, image,
        data, packet builder)."""
        from goal2.data.goaldat import load
        from goal2.engine.original_match.image import Image
        from goal2.engine.original_match.screens import SUBS_ALLOWED, SUBS_LEFT, SUBS_REQUEST
        from goal2.game import engine_tables
        spec = CONTEXTS[context]
        _pitch.WindowControls.setUpClass()
        case = _pitch.WindowControls('test_quick_never_answers_decisions_and_delivers_once')
        for key, value in spec.items():
            if key not in ('kind', 'half'):
                setattr(case, key, value)
        self.addCleanup(case.doCleanups)
        case.setUp()
        case.model.goaldat = load((requires.CACHE / 'GOAL.DAT').read_bytes())
        case.owner.managed_country = 7
        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        ds = image.DS * 16
        image.memory[ds + 0x9B34:ds + 0x9B38] = b'\x07\0\x13\0'
        image.memory[ds + SUBS_ALLOWED] = image.memory[ds + SUBS_REQUEST] = int(context != 'pause')
        image.memory[ds + SUBS_LEFT] = 3
        managed = image.squad(7)
        players = image.players()
        data = dict(context=context, eleven=managed[:11], bench=managed[11:], substitutions_now=context != 'pause',
                    substitutions_left=3, tactics=image.countries()[7][0x2D],
                    positions=[[word, players[word][6]] for word in managed if word],
                    player_records=[[word, players[word].hex()] for word in managed if word],
                    team_context=dict(match_set_up=image.rd(0xC1E, 1), in_match_menu_used=image.rd(0xC1F, 1), sides=[7, 19]))
        if context == 'pause':
            data['request_substitution'] = False
        if 'half' in spec:
            data['half'] = spec['half']

        def packet(decision, edited=False):
            state = image.state(tables)
            shown = dict(data, edited=True) if edited else data
            return dict(action='stopped_preview', state=state, data=shown,
                        preview=dict(schema='goal2/stopped-preview/1', decision=decision, managed_country=7,
                                     state_hash=canonical_hash(state), data_hash=canonical_hash(shown)))

        case.tick()
        stop = event('decision', data)
        stop['score'] = [0, 0]
        case.owner.batch(events=[stop], decision=3, total=4)
        case.tick()
        page = case.win.current()
        self.assertEqual(page.title, {'pause': 'Match paused', 'half_time': 'Half-time', 'substitution': 'Substitutions',
                                      'extra_time': 'Extra time'}[context])
        respond(case.owner, packet(3))
        case.tick()
        from goal2.tests.native_interval import to_bench
        self.assertIs(to_bench(case.win, case.key), page)   # [T379] half time: the board, S15, then the bench
        self.assertEqual(case.failures, [])
        self.assertEqual(page.phase, 'ready')
        return case, page, image, data, packet

    def select(self, case, page, word):
        page.select_player(page.players.index(word))
        self.assertEqual(page.players[page.row], word)

    def test_f2_renames_a_bench_player_at_every_team_menu(self):
        from goal2.tests.test_held_names_t349 import write_name
        for context in CONTEXTS:
            with self.subTest(context=context):
                case, page, image, data, packet = self.reach(context)
                word = data['bench'][0]
                self.select(case, page, word)
                shown = page.player.text()
                self.assertNotEqual(shown, 'Q Zxqwv')
                case.key(Qt.Key.Key_F2)
                self.assertTrue(page.editing)
                self.assertEqual(page.name_line.edit.text(), shown)
                self.assertTrue(page.name_line.isVisibleTo(page))
                self.assertFalse(page.player.isVisibleTo(page))
                page.name_line.edit.setText('q zxqwv')
                sent = len(case.owner.sent)
                case.key(Qt.Key.Key_Return)
                flag = {'pause': 'pause_edit', 'half_time': 'half_time_edit', 'substitution': 'substitution_edit',
                        'extra_time': 'extra_time_edit'}[context]
                self.assertEqual(case.owner.sent[sent], ('answer', {'decision': 3, flag: True,
                                 'answer': {'edit_only': True, 'names': {word: 'q zxqwv'}}}))
                self.assertFalse(page.editing)
                self.assertTrue(page.player.isVisibleTo(page))
                self.assertEqual(page.phase, 'editing')
                case.owner.reply('answer')
                case.tick()
                self.assertEqual(case.owner.sent[-1], ('next', {'count': 32}))
                write_name(image, word, 'Q', 'Zxqwv')
                data['edited'] = True
                edited = event('decision', dict(data))
                edited['score'] = [0, 0]
                case.owner.batch(events=[edited], decision=4, total=5)
                case.tick()
                self.assertEqual(case.owner.sent[-1], ('stopped_preview', {'decision': 4}))
                respond(case.owner, packet(4, edited=True))
                case.tick()
                self.assertEqual(case.failures, [])
                self.assertEqual(page.phase, 'ready')
                # the screen's own name, the strip's row and the file: only the match's memory holds the new one
                self.assertEqual(page.player.text(), 'Q Zxqwv')
                self.assertEqual(page.data.player_names[word], 'Zxqwv')
                self.assertNotEqual(page._file_data.player_names[word], 'Zxqwv')
                data.pop('edited')

    def test_esc_closes_the_line_and_sends_nothing(self):
        case, page, image, data, packet = self.reach('half_time')
        self.select(case, page, data['bench'][0])
        case.key(Qt.Key.Key_F2)
        page.name_line.edit.setText('cancelled')
        sent = len(case.owner.sent)
        case.key(Qt.Key.Key_Escape)
        self.assertFalse(page.editing)
        self.assertEqual(len(case.owner.sent), sent)
        self.assertEqual(page.phase, 'ready')
        self.assertTrue(page.roster.isEnabled())

    def test_text_the_editor_cannot_take_stays_on_the_line_and_sends_nothing(self):
        case, page, image, data, packet = self.reach('half_time')
        self.select(case, page, data['bench'][0])
        case.key(Qt.Key.Key_F2)
        sent = len(case.owner.sent)
        for text in ('caf\u00e9', ' lead'):
            page.name_line.edit.setText(text)
            case.key(Qt.Key.Key_Return)
            self.assertTrue(page.editing, text)
            self.assertTrue(page.status.text(), text)
        # his own name again changes nothing: refused
        page.name_line.edit.setText(page.player.text())
        case.key(Qt.Key.Key_Return)
        self.assertTrue(page.editing)
        self.assertIn('already', page.status.text())
        self.assertEqual(len(case.owner.sent), sent)

    def test_the_other_side_and_the_post_match_review_have_no_f2(self):
        case, page, image, data, packet = self.reach('half_time')
        case.key(Qt.Key.Key_Right)
        self.assertNotEqual(page.snapshot.sides[page.side], page.snapshot.managed_country)
        case.key(Qt.Key.Key_F2)
        self.assertFalse(page.editing)
        self.assertIn('your twenty', page.status.text())
        from goal2.ui.native_review import NativeReviewScreen
        self.assertFalse(NativeReviewScreen.renames)

    def test_f2_is_on_the_key_bar_of_the_team_menus_only(self):
        for context in ('pause', 'half_time'):
            case, page, image, data, packet = self.reach(context)
            self.assertTrue(any(Qt.Key.Key_F2 in binding.keys and binding.text == 'New name' for binding in page.bindings),
                            context)


if __name__ == '__main__':
    unittest.main()
