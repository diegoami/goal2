"""T405 (#1223): R, Shift+R and C change a player's position at an ordinary pause, with no substitution due or left.

[confirmed: opengoal2 98663526, matchday.pas, `select_team_screen` 0791:E44F; goal2-archaeology #763, T152, which compares the change and the play
after it with the original]
"""
import unittest

from goal2.tests import pypy_engine, requires


class Rule(unittest.TestCase):
    def test_one_player_of_the_twenty_and_a_code_at_an_ordinary_pause_only(self):
        from goal2.game.pause_edit import validate_pause_edit
        data = dict(context='pause', substitutions_now=False, substitutions_left=0, request_substitution=False, eleven=[11], bench=[12, 0])
        for word in (11, '12'):
            validate_pause_edit(data, {'edit_only': True, 'positions': {word: 13}})
        for bad in ({11: 14}, {11: True}, {11: 'club'}, {13: 5}, {0: 5}, {}, {11: 5, 12: 5}, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_pause_edit(data, {'edit_only': True, 'positions': bad})
        for fields in ({'context': 'half_time'}, {'substitutions_now': True}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                validate_pause_edit(dict(data, **fields), {'edit_only': True, 'positions': {11: 5}})
        for extra in ({'edit_only': False}, {'tactics': {1: True}}, {'substitutions': [[11, 12]]}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                validate_pause_edit(data, {'edit_only': True, 'positions': {11: 5}} | extra)


def actual(raw):
    """Under PyPy, the season worker itself: a pause of a real match, two positions, a refusal, and play."""
    from goal2.engine.original_match import Image
    from goal2.game import engine_tables
    from goal2.game.season_worker import SeasonRequestError, SeasonWorker
    worker, request = SeasonWorker(), [0]

    def ask(action, **fields):
        request[0] += 1
        return worker.dispatch(dict(op='season', action=action, request=request[0], **fields))

    def until_decision():
        while True:
            batch = ask('next', count=1)
            if batch['decision'] is not None:
                return batch['decision'], batch['events'][-1]
            if not paused and batch['frames']:
                assert ask('pause')['paused']
                paused.append(True)

    paused = []
    ask('open', state=Image.from_bytes(raw).state(engine_tables.load()))
    ask('advance')
    ask('configure', frames=True, substitutions=0)
    while True:
        number, event = until_decision()
        if event['data']['context'] == 'pause':
            break
        ask('answer', decision=number, answer={})
    data = event['data']
    records = lambda shown: {word: bytes.fromhex(record) for word, record in shown['player_records']}
    word = next(w for w in data['eleven'] if records(data)[w][6] >= 2)
    first, seen = records(data)[word][6], [(event['minute'], tuple(event['score']), data['substitutions_left'], data['substitutions_now'])]
    for code in ((first + 1) % 14, first):
        ask('answer', decision=number, answer={'edit_only': True, 'positions': {str(word): code}}, pause_edit=True)
        number, event = until_decision()
        assert event['data']['context'] == 'pause' and event['data']['edited'] is True
        assert records(event['data'])[word][6] == code
        seen.append((event['minute'], tuple(event['score']), event['data']['substitutions_left'], event['data']['substitutions_now']))
    refused = []
    for positions in ({str(word): 14}, {'1': 5} if 1 not in data['eleven'] + data['bench'] else {'3060': 5}):
        try:
            ask('answer', decision=number, answer={'edit_only': True, 'positions': positions}, pause_edit=True)
        except SeasonRequestError:
            refused.append(worker.decision == number)
    ask('answer', decision=number, answer={})
    frames = sum(len(ask('next', count=8)['frames']) for _ in range(4))
    return dict(seen=seen, refused=refused, frames=frames)


@requires.need(files=('GOAL.DAT',))
class Worker(unittest.TestCase):
    def test_a_real_pause_takes_positions_with_no_substitution_left_and_plays_on(self):
        from goal2.tests.test_prematch_preview_t170s import reference_raw
        result = pypy_engine.call(__name__ + ':actual', reference_raw())
        self.assertEqual(len(result['seen']), 3)
        self.assertEqual(len(set(result['seen'])), 1, 'the clock, the score and the substitutions stand still')
        self.assertEqual(result['seen'][0][2:], (0, False))
        self.assertEqual(result['refused'], [True, True])
        self.assertGreater(result['frames'], 10)


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class Bench(unittest.TestCase):
    def reach(self, context):   # imported here: the engine's child, which loads this module for `actual`, has no window library
        from goal2.tests.test_native_rename_screens_t353 import Screens
        return Screens.reach(self, context)

    def select(self, case, page, word):
        from goal2.tests.test_native_rename_screens_t353 import Screens
        return Screens.select(self, case, page, word)

    def test_r_shift_r_and_c_send_the_position_and_the_bench_shows_it(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from goal2.engine.original_match.image import PLAYER_SIZE, PLAYERS_PTR
        from goal2.tests.test_native_driver_t170ac import event
        from goal2.tests.test_stopped_view_t170af import respond
        case, page, image, data, packet = self.reach('pause')
        word = data['bench'][1]
        at = image.far(PLAYERS_PTR) + PLAYER_SIZE * word
        image.memory[at + 7] = 9
        self.select(case, page, word)
        keys = [captions for captions, _ in page.key_texts()]
        for caption in (('R',), ('Shift+R',), ('C',), ('T',), ('Space',)):
            self.assertIn(caption, keys)
        number, position = 3, image.memory[at + 6]
        for press, target in ((lambda: case.key(Qt.Key.Key_R), (position + 1) % 14),
                              (lambda: QTest.keyClick(case.win, Qt.Key.Key_R, Qt.KeyboardModifier.ShiftModifier), position),
                              (lambda: case.key(Qt.Key.Key_C), None)):
            target = image.memory[at + 7] if target is None else target
            press()
            self.assertEqual(case.owner.sent[-1], ('answer', {'decision': number, 'pause_edit': True,
                                                              'answer': {'edit_only': True, 'positions': {word: target}}}))
            case.key(Qt.Key.Key_R)                                   # nothing more while the change is on its way
            self.assertEqual(sum(name == 'answer' for name, _ in case.owner.sent), number - 2)
            case.owner.reply('answer')
            case.tick()
            image.memory[at + 6] = target
            players = image.players()
            data.update(edited=True, positions=[[w, players[w][6]] for w in data['eleven'] + data['bench'] if w],
                        player_records=[[w, players[w].hex()] for w in data['eleven'] + data['bench'] if w])
            number += 1
            again = event('decision', dict(data))
            again['score'] = [0, 0]
            case.owner.batch(events=[again], decision=number, total=number + 1)
            case.tick()
            respond(case.owner, packet(number))
            case.tick()
            self.assertEqual((case.failures, page.phase), ([], 'ready'))
            self.assertEqual((page.players[page.row], page.state.players[word][6]), (word, target))
            self.assertFalse(page.snapshot.snapshot.data['substitutions_now'])
        case.key(Qt.Key.Key_Right)                                   # the other side is to look at only
        sent = len(case.owner.sent)
        case.key(Qt.Key.Key_R)
        case.key(Qt.Key.Key_C)
        self.assertEqual(len(case.owner.sent), sent)


if __name__ == '__main__':
    unittest.main()
