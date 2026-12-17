"""[designed: T352, #1129, #1133] F2 at the in-match team menus: the guards, the driver's checked reply and the names the screens read.

[confirmed: goal2-archaeology T145] `Match.answer(edit_only=True, names={word: text})` is legal at the half-time, substitution, pause
and extra-time team menus. goal2 sends it through the driver's verified-stop edits (validators in `half_time_edit` and `pause_edit`),
checks the reply by the name arrays only (`held_rename.check_rename`) and reads the names of the stopped match's memory, never the
static GOAL.DAT, after a rename (#1133). A canned pause stop over the reference memory: no engine process.
"""
import unittest

from goal2.game.half_time_edit import validate_edit, validate_extra_time, validate_substitution
from goal2.game.native_driver import NativeMatchDriver
from goal2.game.pause_edit import validate_pause_edit
from goal2.game.season import canonical_hash
from goal2.tests import requires
from goal2.tests.test_native_driver_t170ac import Owner, event
from goal2.tests.test_prematch_preview_t170s import reference_raw
from goal2.tests.test_stopped_view_t170af import respond


def stop(context, **more):
    return {'context': context, 'eleven': list(range(121, 132)), 'bench': list(range(132, 141)),
            'substitutions_now': context != 'pause', 'substitutions_left': 3, 'player_records': [], **more}


class Guards(unittest.TestCase):
    NAME = {'edit_only': True, 'names': {125: 'q zxqwv'}}

    def test_a_new_name_is_legal_at_each_team_menu_and_only_there(self):
        validate_edit(stop('half_time'), self.NAME)
        validate_substitution(stop('substitution'), self.NAME)
        validate_pause_edit(stop('pause', request_substitution=False), self.NAME)
        validate_extra_time(stop('extra_time', half=1), self.NAME)
        for check, data in ((validate_edit, stop('pause')), (validate_substitution, stop('half_time')),
                            (validate_pause_edit, stop('half_time')), (validate_extra_time, stop('half_time', half=1))):
            with self.subTest(check=check.__name__), self.assertRaises(ValueError):
                check(data, self.NAME)

    def test_one_current_managed_player_and_text_the_editor_can_take(self):
        data = stop('half_time')
        for answer in ({'names': {125: 'x'}}, {'edit_only': False, 'names': {125: 'x'}},
                       {'edit_only': True, 'names': {}}, {'edit_only': True, 'names': {125: 'a', 126: 'b'}},
                       {'edit_only': True, 'names': {1: 'x'}}, {'edit_only': True, 'names': {0: 'x'}},
                       {'edit_only': True, 'names': {125: ''}}, {'edit_only': True, 'names': {125: ' x'}},
                       {'edit_only': True, 'names': {125: 'x' * 13}}, {'edit_only': True, 'names': {125: 'caf\u00e9'}},
                       {'edit_only': True, 'names': {125: 5}}, {'edit_only': True, 'names': {125: 'x'}, 'quick': True},
                       {'edit_only': True, 'names': {125: 'x'}, 'tactics': {1: True}}):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                validate_edit(data, answer)
        validate_edit(data, {'edit_only': True, 'names': {'125': 'x'}})      # JSON keys are text

    def test_the_half_time_and_substitution_stops_keep_their_gate_of_a_legal_substitution(self):
        # [designed: T352] a half-time or substitution stop without a legal substitution is not a bench stop: no edit is taken
        for check, context in ((validate_edit, 'half_time'), (validate_substitution, 'substitution')):
            with self.subTest(context=context):
                check(stop(context, substitutions_now=True), self.NAME)
                with self.assertRaises(ValueError):
                    check(stop(context, substitutions_now=False), self.NAME)


def pause_stop():
    """The window test's canned pause: (owner, driver, packet builder, data, the reference image) over the reference memory."""
    from goal2.engine.original_match.image import Image
    from goal2.engine.original_match.screens import SUBS_ALLOWED, SUBS_LEFT, SUBS_REQUEST
    from goal2.game import engine_tables
    tables = engine_tables.load()
    image = Image.from_bytes(reference_raw())
    ds = image.DS * 16
    image.memory[ds + 0x9B34:ds + 0x9B38] = b'\x07\0\x13\0'
    image.memory[ds + SUBS_ALLOWED] = image.memory[ds + SUBS_REQUEST] = 0
    image.memory[ds + SUBS_LEFT] = 3
    managed = image.squad(7)
    players = image.players()
    data = dict(context='pause', eleven=managed[:11], bench=managed[11:], substitutions_now=False, substitutions_left=3,
                request_substitution=False, tactics=image.countries()[7][0x2D],
                positions=[[word, players[word][6]] for word in managed if word],
                player_records=[[word, players[word].hex()] for word in managed if word],
                team_context=dict(match_set_up=image.rd(0xC1E, 1), in_match_menu_used=image.rd(0xC1F, 1), sides=[7, 19]))

    def packet(decision, edited=False):
        state = image.state(tables)
        shown = dict(data, edited=True) if edited else data
        return dict(action='stopped_preview', state=state, data=shown,
                    preview=dict(schema='goal2/stopped-preview/1', decision=decision, managed_country=7,
                                 state_hash=canonical_hash(state), data_hash=canonical_hash(shown)))

    owner = Owner()
    owner.managed_country = 7
    driver = NativeMatchDriver(owner)
    driver.tick(0)
    owner.batch(events=[event('decision', data)], decision=3, total=4)
    driver.tick(0)
    driver.request_view()
    respond(owner, packet(3))
    driver.tick(0)
    return owner, driver, packet, data, image


@requires.need(files=('GOAL.DAT',))
class Driver(unittest.TestCase):
    def setUp(self):
        self.owner, self.driver, self.packet, self.data, self.image = pause_stop()
        self.word = self.data['bench'][0]
        self.assertIsNotNone(self.driver.stopped_view)

    def write(self, word, initial, surname):
        from goal2.tests.test_held_names_t349 import write_name
        write_name(self.image, word, initial, surname)

    def name(self, view):
        from goal2.core.views import Memory
        from goal2.engine.original_match.image import Image
        return Memory(Image.from_memory_component(view._memory)).raw_player_name(self.word)

    def edit(self):
        self.driver.answer_pause(3, {'edit_only': True, 'names': {self.word: 'q zxqwv'}})
        self.assertEqual(self.owner.sent[-1], ('answer', {'decision': 3, 'pause_edit': True,
                         'answer': {'edit_only': True, 'names': {self.word: 'q zxqwv'}}}))
        self.owner.reply('answer')
        self.driver.tick(0)
        self.assertEqual(self.owner.sent[-1], ('next', {'count': 32}))
        self.owner.batch(events=[event('decision', dict(self.data, edited=True))], decision=4, total=5)
        self.driver.tick(0)
        self.driver.request_view()

    def test_the_names_arrays_alone_changing_is_the_checked_reply(self):
        before = self.name(self.driver.stopped_view)
        self.edit()
        self.write(self.word, 'Q', 'Zxqwv')
        respond(self.owner, self.packet(4, edited=True))
        self.driver.tick(0)
        self.assertEqual(self.driver.status, 'decision')
        view = self.driver.stopped_view
        self.assertIsNotNone(view)
        self.assertNotEqual(before, 'Q Zxqwv')
        self.assertEqual(self.name(view), 'Q Zxqwv')
        self.assertIs(self.driver.names_memory, view._memory)
        # the next read is not checked as a rename again
        self.assertIsNone(self.driver._rename)

    def test_a_reply_that_changes_another_players_name_loses_the_match(self):
        self.edit()
        self.write(self.word, 'Q', 'Zxqwv')
        self.write(self.word + 1, 'Z', 'Intruder')
        respond(self.owner, self.packet(4, edited=True))
        self.driver.tick(0)
        self.assertEqual(self.driver.status, 'lost')

    def test_a_reply_that_leaves_another_name_than_the_editor_does_loses_the_match(self):
        self.edit()
        self.write(self.word, 'Q', 'Other')
        respond(self.owner, self.packet(4, edited=True))
        self.driver.tick(0)
        self.assertEqual(self.driver.status, 'lost')

    def test_an_unchanged_name_an_outsider_and_a_bare_answer_send_nothing(self):
        sent = len(self.owner.sent)
        from goal2.game.held_rename import current_name
        from goal2.game.memory_names import read
        initials, surnames = read(self.driver.stopped_view._memory)
        same = current_name(initials, surnames, self.word)
        for answer in ({'edit_only': True, 'names': {self.word: same}},
                       {'edit_only': True, 'names': {1: 'q zxqwv'}}):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                self.driver.answer_pause(3, answer)
        with self.assertRaises(ValueError):          # names are never a bare answer: the driver wants a verified edit
            self.driver.answer({'edit_only': True, 'names': {self.word: 'q zxqwv'}})
        self.assertEqual(len(self.owner.sent), sent)
        self.assertEqual(self.driver.status, 'decision')

    def test_a_refusal_of_the_engine_drops_the_pending_rename(self):
        self.driver.answer_pause(3, {'edit_only': True, 'names': {self.word: 'q zxqwv'}})
        self.assertIsNotNone(self.driver._rename)
        self.owner.number += 1
        self.owner.queue.put(('season_error', dict(request=self.owner.number, error='refused', lost=False)))
        self.driver.tick(0)
        self.assertIsNone(self.driver._rename)
        self.assertEqual(self.driver.message, 'refused')

    def test_goal_scorers_read_the_latest_stopped_view(self):
        from types import SimpleNamespace
        from goal2.core.views import Memory
        from goal2.engine.original_match.image import Image
        from goal2.ui.native_pitch import NativePitchController
        kickoff = Image.from_bytes(reference_raw())
        pitch = SimpleNamespace(driver=self.driver, _kickoff_image=kickoff)
        old = Memory(kickoff).raw_player_name(self.word)
        self.assertEqual(NativePitchController.goal_scorer(pitch, self.word), Memory(Image.from_memory_component(
            self.driver.names_memory)).raw_player_name(self.word))
        self.edit()
        self.write(self.word, 'Q', 'Zxqwv')
        respond(self.owner, self.packet(4, edited=True))
        self.driver.tick(0)
        self.assertNotEqual(old, 'Q Zxqwv')
        self.assertEqual(NativePitchController.goal_scorer(pitch, self.word), 'Q Zxqwv')


if __name__ == '__main__':
    unittest.main()
