"""[designed: #431] Short authored playback cues for ball releases and match stoppages."""

from array import array
from functools import lru_cache
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import wave

from goal2.ui.title_music import muted, set_muted

SAMPLE_RATE = 22050
WHISTLE_STOPS = {'half_time', 'extra_time', 'post_match', 'set_piece', 'substitution_opportunity'}


@lru_cache(maxsize=2)
def samples(cue):
    duration, first, second = (0.045, 95, 173) if cue == 'kick' else (0.16, 1360, 1705)
    frames = round(SAMPLE_RATE * duration)
    pcm = array('h')
    for i in range(frames):
        t = i / SAMPLE_RATE
        envelope = min(1.0, i / 90) * (1 - i / frames) ** (4 if cue == 'kick' else 1)
        pcm.append(round(7300 * envelope * (math.sin(math.tau * first * t) + 0.27 * math.sin(math.tau * second * t))))
    if sys.byteorder == 'big':
        pcm.byteswap()
    return pcm.tobytes()


class MatchSounds:
    def __init__(self, parent, root):
        self.parent = parent
        self.root = root
        self.muted = muted(root)
        from PySide6.QtGui import QGuiApplication

        app = QGuiApplication.instance()
        self._use_device = app is not None and app.platformName() not in ('offscreen', 'minimal')
        self._folder = None
        self._effects = {}
        self._pending_cue = None
        self._feet = 0                          # the pitch slot of the player whose feet the ball was last at

    def toggle(self):
        self.muted = not self.muted
        set_muted(self.root, self.muted)
        if self.muted:
            self.stop()
        return self.muted

    def frame(self, frame):
        """Use accepted paint only. [T434, #1215; measured: T398, a first match of Chile, 2,501 samples] In play the sample's holder is never nobody, so
        the kick is the visible ball two cells or more away from the player who had it at his feet; goal2/webapp/static/sound.js has the same rule."""
        x, y, hidden = frame['ball']
        holder = frame.get('officials', {}).get('holder', 0)

        def away(slot):
            return max(abs(frame['players'][slot - 1][4] - x), abs(frame['players'][slot - 1][5] - y))
        if self._feet and not hidden and away(self._feet) > 1:
            self._feet = 0
            self._play('kick')
        if hidden:
            self._feet = 0
        elif 1 <= holder <= 22 and away(holder) <= 1:
            self._feet = holder

    def whistle(self):
        self._feet = 0
        self._play('whistle')

    def _play(self, cue):
        if self.muted or not self._use_device:
            return
        if self._folder is None:
            self._prepare()
        effect = self._effects.get(cue)
        if effect is not None:
            if effect.status() == effect.Status.Ready:
                effect.play()
            elif effect.status() == effect.Status.Loading:
                self._pending_cue = cue

    def _prepare(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtMultimedia import QMediaDevices, QSoundEffect

        if QMediaDevices.defaultAudioOutput().isNull():
            self._use_device = False
            return
        try:
            self._folder = TemporaryDirectory(prefix='goal2-match-sound-', ignore_cleanup_errors=True)
            for cue in ('kick', 'whistle'):
                path = Path(self._folder.name) / f'{cue}.wav'
                with wave.open(str(path), 'wb') as sound:
                    sound.setparams((1, 2, SAMPLE_RATE, 0, 'NONE', 'not compressed'))
                    sound.writeframes(samples(cue))
                effect = QSoundEffect(self.parent)
                effect.setVolume(0.5)
                self._effects[cue] = effect
                effect.statusChanged.connect(lambda cue=cue: self._cue_loaded(cue))
                effect.setSource(QUrl.fromLocalFile(str(path)))
        except OSError:
            self.close()

    def _cue_loaded(self, cue):
        effect = self._effects.get(cue)
        if self._pending_cue == cue and effect is not None and effect.status() == effect.Status.Ready:
            self._pending_cue = None
            self._play(cue)

    def stop(self):
        self._pending_cue = None
        self._feet = 0
        for effect in self._effects.values():
            effect.stop()

    def close(self):
        self.stop()
        for effect in self._effects.values():
            effect.deleteLater()
        self._effects.clear()
        if self._folder is not None:
            self._folder.cleanup()
            self._folder = None
