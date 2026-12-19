"""[designed: #431] Native playback cues follow accepted match presentation."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.tests import requires

requires.require(modules=('PySide6',))

from goal2.ui.match_sound import MatchSounds, samples


class Sounds(unittest.TestCase):
    def test_kick_requires_a_painted_release_and_whistle_resets_possession(self):
        with TemporaryDirectory() as root:
            cues = MatchSounds(None, Path(root))
            with patch.object(cues, '_play') as play:
                cues.frame({'officials': {'holder': 6}, 'ball': [2, 4, False]})
                cues.frame({'officials': {'holder': 0}, 'ball': [5, 6, False]})
                cues.frame({'officials': {'holder': 0}, 'ball': [9, 6, False]})
                play.assert_called_once_with('kick')
                cues.frame({'officials': {'holder': 6}, 'ball': [2, 4, False]})
                cues.whistle()
                cues.frame({'officials': {'holder': 0}, 'ball': [5, 6, False]})
                self.assertEqual([call.args for call in play.call_args_list], [('kick',), ('whistle',)])

    def test_f9_preference_is_shared_and_authored_samples_differ(self):
        with TemporaryDirectory() as root:
            cues = MatchSounds(None, Path(root))
            self.assertFalse(cues.muted)
            self.assertTrue(cues.toggle())
            self.assertTrue(MatchSounds(None, Path(root)).muted)
            self.assertFalse(cues.toggle())
        self.assertNotEqual(samples('kick'), samples('whistle'))
        self.assertTrue(any(samples('kick')) and any(samples('whistle')))
