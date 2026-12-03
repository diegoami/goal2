"""[confirmed: goal2-archaeology docs/engine-study/tactics.md, 1771:3EF8 and 49B8; designed: owner playtest, 2026-12-03;
T309] A live decision carries the marks the match holds (the automatic man-to-man picks included), by squad word, with
the marked opponent's played position; the schema refuses rows that do not match the decision's squad."""
import unittest
from types import SimpleNamespace

from goal2.game.watched_match import decision_marks
from goal2.game.watched_schema import validate_marks, validate_player_records
from goal2.engine.original_match import screens as S
from goal2.engine.original_match.match import PLAYERS_PTR, PLAYER_SIZE, PLAYER_POSITION


class FakeMemory:
    """Only what decision_marks reads: the marking words, the players' far pointer and their position bytes."""
    BASE = 0x40000

    def __init__(self, words):
        self.words, self.bytes = dict(words), {}

    def rd(self, address, size):
        assert size == 2
        return self.words.get(address, 0)

    def far(self, pointer):
        assert pointer == PLAYERS_PTR
        return self.BASE

    def read(self, address, size):
        return bytes(self.bytes.get(address + i, 0) for i in range(size))


def marking(side, slot):
    return S.MARKING - 2 + 40 * side + 2 * slot


class DecisionMarks(unittest.TestCase):
    def test_each_squad_word_gets_its_slots_mark_and_the_opponents_position(self):
        for side in (0, 1):
            with self.subTest(side=side):
                m = FakeMemory({marking(side, 2): 700, marking(side, 4): 0, marking(side, 12): 812})
                m.bytes[FakeMemory.BASE + PLAYER_SIZE * 700 + PLAYER_POSITION] = 13
                m.bytes[FakeMemory.BASE + PLAYER_SIZE * 812 + PLAYER_POSITION] = 1
                # the other side's words must not leak into this side's marks
                m.words[marking(1 - side, 2)] = 999
                eleven = [10, 11, 0, 13, 14, 15, 16, 17, 18, 19, 20]
                data = dict(eleven=eleven, bench=[21, 22, 23, 24, 25, 26, 27, 28, 29])
                rows = decision_marks(SimpleNamespace(m=m, side=side), data)
                self.assertEqual(rows[:3], [[10, 0, None], [11, 700, 13], [13, 0, None]],
                                 "slot 3 is empty and skipped, but the slots keep their places")
                self.assertEqual(rows[10], [21, 812, 1], "the bench's first word is slot 12")
                self.assertEqual(len(rows), 19)
                validate_marks(dict(data, marks=rows))


class MarksSchema(unittest.TestCase):
    def data(self, **changes):
        data = dict(eleven=[5, 6, 0], bench=[7], marks=[[5, 700, 13], [6, 0, None], [7, 3060, 0]])
        data.update(changes)
        return data

    def test_matching_rows_pass_and_legacy_data_without_marks_passes(self):
        validate_marks(self.data())
        validate_marks(dict(eleven=[5], bench=[]))
        validate_player_records(self.data())

    def test_rows_that_do_not_match_the_squad_or_their_domains_are_refused(self):
        bad = {
            'missing word': [[5, 700, 13], [6, 0, None]],
            'reordered': [[6, 0, None], [5, 700, 13], [7, 3060, 0]],
            'mark out of range': [[5, 3061, 13], [6, 0, None], [7, 1, 0]],
            'role without a mark': [[5, 0, 3], [6, 0, None], [7, 1, 0]],
            'mark without a role': [[5, 700, None], [6, 0, None], [7, 1, 0]],
            'role out of range': [[5, 700, 14], [6, 0, None], [7, 1, 0]],
            'short row': [[5, 700], [6, 0, None], [7, 1, 0]],
            'not a list': 'marks',
        }
        for name, rows in bad.items():
            with self.subTest(name), self.assertRaises(ValueError):
                validate_marks(self.data(marks=rows))
        with self.assertRaises(ValueError):
            validate_player_records(self.data(marks=bad['reordered']))


if __name__ == '__main__':
    unittest.main()
