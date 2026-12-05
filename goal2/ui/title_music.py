"""The title tune on S02: read from the player's GOAL.EXE, played as a square wave, muted by F9 (#1057, T319).

[confirmed: goal2-archaeology #735 comment 7418240358] The original's title question screen (1771:080C) plays the tune
through 1771:06F3; a key at any note poll stops it; the mute flag DS:A9FC skips the speaker's port writes but keeps the
delay, so a muted tune still keeps its time. goal2.data.title_tune (T317) reads the notes from the player's own
GOAL.EXE and synthesises each one; nothing of the tune is in this repository (rule 14).

[designed: owner, 2026-12-03 and 2026-12-05, #1057] The tune is read from `<data>/GOAL.EXE`, which S01 copies only when
it is the registered build (data_setup.IF_MATCHING); it plays through QtMultimedia's QAudioSink; F9 mutes it, and the
choice is kept in `<root>/preferences.json` across launches. Each way of staying silent has a name (`Silence`): no
GOAL.EXE, another build, no audio output.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from goal2.data import title_tune

PREFERENCES = "preferences.json"
MUTED_KEY = "title_music_muted"


class Silence:
    """Why the title has no tune: each is a named outcome, never silence by accident."""
    NO_FILE = "no GOAL.EXE in the data folder"
    OTHER_BUILD = "GOAL.EXE is another build"
    NO_OUTPUT = "no audio output"


# The mute, kept across launches.
def muted(root) -> bool:
    """The saved mute: False when nothing was saved or the file cannot be read."""
    try:
        return bool(json.loads((Path(root) / PREFERENCES).read_text(encoding="utf-8")).get(MUTED_KEY, False))
    except (OSError, ValueError, AttributeError):
        return False


def set_muted(root, value: bool) -> None:
    """Save the mute beside the other keys of the preferences file, written whole and then moved over it."""
    path = Path(root) / PREFERENCES
    try:
        prefs = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(prefs, dict):
            prefs = {}
    except (OSError, ValueError):
        prefs = {}
    prefs[MUTED_KEY] = bool(value)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(PREFERENCES + ".part")
        part.write_text(json.dumps(prefs, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(part, path)
    except OSError:
        pass   # [designed: T319] a folder that cannot be written keeps the mute for this launch only


# The tune.
def read_tune(path):
    """(Tune, None) from the GOAL.EXE at `path`, or (None, the Silence) when there is none or it is another build."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return None, Silence.NO_FILE
    try:
        return title_tune.title_tune(data), None
    except title_tune.TitleTuneError:
        return None, Silence.OTHER_BUILD


def pcm(tune) -> bytes:
    """The whole tune as one stream of 16-bit mono PCM, note after note as 1771:06F3 plays them."""
    return b"".join(title_tune.square_wave_pcm(n.frequency_hz, n.duration_ms) for n in tune.notes)


class QtOutput:
    """The tune through the system's default audio output (QAudioSink over an in-memory buffer)."""

    def __init__(self, parent):
        from PySide6.QtMultimedia import QAudioFormat, QMediaDevices
        self.parent, self.sink, self.buffer = parent, None, None
        self.device = QMediaDevices.defaultAudioOutput()
        self.format = QAudioFormat()
        self.format.setSampleRate(title_tune.SAMPLE_RATE)
        self.format.setChannelCount(1)
        self.format.setSampleFormat(QAudioFormat.SampleFormat.Int16)

    @property
    def available(self) -> bool:
        return not self.device.isNull()

    def start(self, data: bytes, volume: float) -> None:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        from PySide6.QtMultimedia import QAudioSink
        self.stop()
        self.buffer = QBuffer(self.parent)
        self.buffer.setData(QByteArray(data))
        self.buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.sink = QAudioSink(self.device, self.format, self.parent)
        self.sink.setVolume(volume)
        self.sink.start(self.buffer)

    def set_volume(self, volume: float) -> None:
        if self.sink is not None:
            self.sink.setVolume(volume)

    def stop(self) -> None:
        if self.sink is not None:
            self.sink.stop()
            self.sink.deleteLater()
            self.sink = None
        if self.buffer is not None:
            self.buffer.close()
            self.buffer.deleteLater()
            self.buffer = None


class TitleMusic:
    """The title's tune for one screen: `start` once, `stop` at a key or when the screen goes, `toggle_mute` for F9.

    `output` is QtOutput by default; tests give one that records what it was asked to do."""

    def __init__(self, tune, root, output):
        self.tune, self.root, self.output = tune, root, output
        self.muted = muted(root)
        self.playing = False
        self.silence = None if output.available else Silence.NO_OUTPUT

    def start(self) -> None:
        """Play the tune from its first note; muted, it keeps its time silently, as DS:A9FC does."""
        if self.silence is not None or self.playing:
            return
        self.output.start(pcm(self.tune), 0.0 if self.muted else 1.0)
        self.playing = True

    def stop(self) -> None:
        if self.playing:
            self.output.stop()
            self.playing = False

    def toggle_mute(self) -> bool:
        """F9: mute or unmute, saved for the next launch; the tune, if it plays, goes on. Returns the new mute."""
        self.muted = not self.muted
        set_muted(self.root, self.muted)
        if self.playing:
            self.output.set_volume(0.0 if self.muted else 1.0)
        return self.muted


def for_window(window, output=None):
    """(TitleMusic, None) for `window`'s data folder, or (None, the Silence)."""
    tune, silence = read_tune(window.target.boot)
    if tune is None:
        return None, silence
    music = TitleMusic(tune, window.target.root, output if output is not None else QtOutput(window))
    return (music, None) if music.silence is None else (None, music.silence)
