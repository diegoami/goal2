"""[#1057 T317] The title tune reader: LZEXE unpack, the registered-build refusals, the play list.

The structure tests run everywhere from a synthetic table; the artifact test needs the player's
GOAL.EXE in .cache (skipped otherwise, and only the registered build's sha is accepted). No tune
bytes are asserted — the tests check counts, transpositions, tempos and frequencies (rule 14).
"""
import hashlib
import struct
import unittest
from pathlib import Path

from goal2.data import lzexe, title_tune
from goal2.data.title_tune import TitleTuneError

CACHE = Path(__file__).resolve().parents[2] / '.cache'
GOAL_EXE = CACHE / 'GOAL.EXE'


def frequency(pitch_class: int) -> float:
    return 440.0 * 2 ** ((pitch_class - 9) / 12)          # [designed: class 9 anchors at A440]


def synthetic_records() -> bytes:
    records = bytearray(72)
    for k in range(1, 25):                                # record k-1: arg 0, note k % 12, duration k
        records[3 * (k - 1):3 * (k - 1) + 3] = bytes((0, k % 12, k))
    return bytes(records)


class Lzexe(unittest.TestCase):
    def test_not_an_mz_refuses(self):
        with self.assertRaisesRegex(lzexe.LzexeError, 'not an MZ executable'):
            lzexe.unpack(b'nope')


class PlayList(unittest.TestCase):
    def test_nine_passes_with_rising_transposition_and_falling_tempo(self):
        tune = title_tune.records_to_tune(synthetic_records())
        self.assertEqual(tune.passes, tuple((t, 125 - 2 * t, 24 + 13) for t in range(4, 13)))
        self.assertEqual(len(tune.notes), 9 * (24 + 13))
        # part 1, note k of pass t: pitch class (k % 12 + t) % 12, duration k * (125 - 2*t)
        first = tune.notes[0]
        self.assertAlmostEqual(first.frequency_hz, frequency((1 + 4) % 12), places=9)
        self.assertEqual(first.duration_ms, 1 * (125 - 8))
        ninth = tune.notes[8]
        self.assertAlmostEqual(ninth.frequency_hz, frequency((9 % 12 + 4) % 12), places=9)
        self.assertEqual(ninth.duration_ms, 9 * (125 - 8))
        # the last pass (transposition 12, tempo 101) repeats the same pitch classes
        last_pass_start = 8 * (24 + 13)
        self.assertAlmostEqual(tune.notes[last_pass_start].frequency_hz,
                               frequency((1 + 12) % 12), places=9)
        self.assertEqual(tune.notes[last_pass_start].duration_ms, 1 * 101)

    def test_part_two_is_the_rising_scale_at_tempo_25(self):
        tune = title_tune.records_to_tune(synthetic_records())
        scale = tune.notes[24:24 + 13]                    # pass 4's part 2
        self.assertEqual([round(n.frequency_hz, 9) for n in scale],
                         [round(frequency((k + 4) % 12), 9) for k in range(2, 15)])
        self.assertEqual([n.duration_ms for n in scale], [25] * 13)
        later_scale = tune.notes[8 * (24 + 13) + 24:8 * (24 + 13) + 24 + 13]
        self.assertEqual([round(n.frequency_hz, 9) for n in later_scale],
                         [round(frequency((k + 12) % 12), 9) for k in range(2, 15)])

    def test_the_table_length_is_checked(self):
        with self.assertRaisesRegex(ValueError, '72 bytes'):
            title_tune.records_to_tune(bytes(71))


class Pcm(unittest.TestCase):
    def test_a_square_wave_alternates_and_fills_the_duration(self):
        pcm = title_tune.square_wave_pcm(440, 100, sample_rate=22050)
        self.assertEqual(len(pcm), 2 * round(22050 * 0.1))
        self.assertEqual(struct.unpack_from('<h', pcm, 0)[0], title_tune.AMPLITUDE)
        half = round(22050 / 440 / 2)
        self.assertEqual(struct.unpack_from('<h', pcm, 2 * half)[0], -title_tune.AMPLITUDE)

    def test_zero_and_negative_are_refused(self):
        with self.assertRaises(ValueError):
            title_tune.square_wave_pcm(0, 100)
        with self.assertRaises(ValueError):
            title_tune.square_wave_pcm(440, 0)


class Refusal(unittest.TestCase):
    def test_a_foreign_build_is_refused_by_name(self):
        data = bytearray(0x1000)
        data[:2] = b'MZ'
        data[0x1C:0x20] = b'LZ91'
        with self.assertRaisesRegex(TitleTuneError, 'a6928b0b'):
            title_tune.title_tune(bytes(data))


@unittest.skipUnless(GOAL_EXE.is_file(), "the player's GOAL.EXE is not in .cache")
class Actual(unittest.TestCase):
    def test_the_registered_build_yields_the_decoded_tune(self):
        data = GOAL_EXE.read_bytes()
        if hashlib.sha256(data).hexdigest() != title_tune.PACKED_SHA256:
            self.skipTest('the cached GOAL.EXE is not the registered build')
        tune = title_tune.title_tune(data)
        self.assertEqual(len(tune.notes), 9 * 37)
        self.assertEqual(tune.passes[0], (4, 117, 37))
        self.assertEqual(tune.passes[-1], (12, 101, 37))
        # the committed table's first record: note 2, duration 2, pass transposition 4
        first = tune.notes[0]
        self.assertAlmostEqual(first.frequency_hz, frequency((2 + 4) % 12), places=9)
        self.assertEqual(first.duration_ms, 2 * 117)


if __name__ == '__main__':
    unittest.main()
