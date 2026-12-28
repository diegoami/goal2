"""[designed: #431] Native playback cues follow accepted match presentation."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.tests import requires

requires.require(modules=('PySide6',))

from goal2.ui.match_sound import MatchSounds, samples


class Sounds(unittest.TestCase):
    @staticmethod
    def sample(holder, x, y, hidden=False, **places):
        """A sample as the engine gives it: the holder in play is always a player. `places`: where the players of these slots stand."""
        return {'officials': {'holder': holder}, 'ball': [x, y, hidden],
                'players': [[slot, 0, slot, slot, *places.get(f'p{slot}', (90, 90)), 0, False] for slot in range(1, 23)]}

    def heard(self, *steps):
        with TemporaryDirectory() as root:
            cues = MatchSounds(None, Path(root))
            with patch.object(cues, '_play') as play:
                for step in steps:
                    cues.whistle() if step == 'whistle' else cues.frame(step)
            return [call.args[0] for call in play.call_args_list]

    def test_a_kick_is_the_ball_two_cells_from_the_feet_it_was_at(self):
        """[T434, #1215] The engine's samples pass the holder from player to player and never to nobody."""
        at, off = self.sample(6, 2, 4, p6=(2, 5)), self.sample(9, 5, 6, p6=(2, 5), p9=(12, 6))
        self.assertEqual(self.heard(at, off, self.sample(9, 9, 6, p6=(2, 5), p9=(12, 6))), ['kick'])                 # once, not at every sample of its way
        self.assertEqual(self.heard(at, off, self.sample(9, 12, 6, p9=(12, 6)), self.sample(9, 15, 6, p9=(12, 6))), ['kick', 'kick'])
        self.assertEqual(self.heard(at, self.sample(6, 3, 5, p6=(2, 5)), self.sample(6, 4, 5, p6=(3, 5))), [])       # a run with the ball
        self.assertEqual(self.heard(at, self.sample(6, 5, 6, True, p6=(2, 5)), off), [])                             # the ball is not on the pitch
        self.assertEqual(self.heard(at, 'whistle', off), ['whistle'])

    @requires.need(slow=True)
    def test_a_real_match_has_a_kick_for_most_of_its_passes(self):
        from goal2.tests.pypy_engine import call
        samples = call('goal2.tests.pitch_samples:real_samples', 1500)
        self.assertGreater(len(samples), 1000)
        self.assertGreater(self.heard(*samples).count('kick'), len(samples) // 30)                                   # 157 of 1,500 [measured: 2026-12-28]

    def test_f9_preference_is_shared_and_authored_samples_differ(self):
        with TemporaryDirectory() as root:
            cues = MatchSounds(None, Path(root))
            self.assertFalse(cues.muted)
            self.assertTrue(cues.toggle())
            self.assertTrue(MatchSounds(None, Path(root)).muted)
            self.assertFalse(cues.toggle())
        self.assertNotEqual(samples('kick'), samples('whistle'))
        self.assertTrue(any(samples('kick')) and any(samples('whistle')))
