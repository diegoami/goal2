"""The title tune, read from the player's own GOAL.EXE and synthesised (#1057, T317).

The original's title question screen (1771:080C, "Do you want to load a saved
game?") plays `f_1771_06F3`: speaker on, nine passes with transposition 4 rising
to 12, tempo 125 - 2*transposition ms per unit; part 1 is 24 three-byte records
(a third argument +2 the routine does not use, the chromatic note number, the
duration in units) at image offset 0x2581*16 + 0xD06 = 0x26516 of the
LZEXE-unpacked GOAL.EXE; part 2 is the rising scale play_note(1, k, 2) for
k = 2..14 at tempo 25. A key at any note poll stops the tune; the speaker gates
off after. [confirmed: goal2-archaeology #735 comment 7418240358; the committed
dump data/ds_2581_01.hex rows 0xD06-0xD5F byte-identical to a live image read;
[established, F005] u214b_delay_ms is a calibrated busy-wait, genuinely
milliseconds.]

The player's shipped GOAL.EXE is LZEXE 0.91 packed (92,391 bytes, sha256
a6928b0b...); the note table lives in the unpacked image (185,216 bytes,
sha256 6fd8c5ef...), so the reader unpacks first (goal2.data.lzexe) and refuses
any other build by name: the table's offset is only meaningful for the
registered build. Nothing of the tune is committed (rule 14): the notes come
from the player's own file.

[designed: the original computes the PIT divisor through a 23E4 Real ln/exp
chain whose absolute anchor is not yet pinned (#735); this rebuild anchors pitch
class 9 at A440 — the melody, the key shifts and the timing are exact, the
absolute pitch is this rebuild's choice. Frequencies are equal-tempered:
440 * 2^((class - 9) / 12).]
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass

from . import lzexe

PACKED_SHA256 = "a6928b0bb7cda0303ac8daf8690efc56ef1792dddaccb5c6f3d85af1f68d3664"
UNPACKED_SHA256 = "6fd8c5ef995358ff8e5e47d60de61dccd7bdf8e73f2f584018fcfe4c8c713188"
TUNE_OFFSET = 0x2581 * 16 + 0xD06          # image offset 0x26516: the 24 note records
RECORDS = 24
TRANSPOSITION_START, TRANSPOSITION_END = 4, 13   # the pass loop ends at 13 (exclusive)
TEMPO_BASE_MS = 125                        # tempo = 125 - 2*transposition
SCALE_NOTES = tuple(range(2, 15))          # part 2: play_note(1, k, 2), k = 2..14
SCALE_TEMPO_MS = 25
CONCERT_A_CLASS = 9                        # pitch class 9 anchors at A440 [designed]
CONCERT_A_HZ = 440.0
SAMPLE_RATE = 22050                        # the highest class frequency is ~440 Hz
AMPLITUDE = 8191                           # a quarter of full scale; the mixer owns volume


class TitleTuneError(ValueError):
    """The player's GOAL.EXE is not the registered build: the title stays silent."""


@dataclass(frozen=True)
class Note:
    frequency_hz: float
    duration_ms: int


@dataclass(frozen=True)
class Tune:
    """The tune in play order; the screen walks it and checks its key between notes."""

    notes: tuple[Note, ...]
    passes: tuple[tuple[int, int, int], ...]   # (transposition, tempo, note count) per pass


def _frequency(pitch_class: int) -> float:
    return CONCERT_A_HZ * 2 ** ((pitch_class - CONCERT_A_CLASS) / 12)


def records_to_tune(records: bytes) -> Tune:
    """The nine-pass play list from the 24 three-byte records (#735's decode)."""
    if len(records) != 3 * RECORDS:
        raise ValueError(f"the title tune table holds {3 * RECORDS} bytes, got {len(records)}")
    notes: list[Note] = []
    passes: list[tuple[int, int, int]] = []
    for transposition in range(TRANSPOSITION_START, TRANSPOSITION_END):
        tempo = TEMPO_BASE_MS - 2 * transposition
        count = 0
        for k in range(RECORDS):                    # record k of the table, k = 0..23: the tune's note k+1
            notes.append(Note(_frequency((records[3 * k + 1] + transposition) % 12),
                              records[3 * k + 2] * tempo))
            count += 1
        for k in SCALE_NOTES:
            notes.append(Note(_frequency((k + transposition) % 12), 1 * SCALE_TEMPO_MS))
            count += 1
        passes.append((transposition, tempo, count))
    return Tune(notes=tuple(notes), passes=tuple(passes))


def title_tune(goalex: bytes) -> Tune:
    """Read the tune from the bytes of the player's GOAL.EXE (#1057).

    The packed file must be the registered build (fast sha256 check); the unpacked
    image is checked too, because the table offset is only meaningful for it. Any
    other build raises TitleTuneError naming the registered one — the title stays
    silent rather than playing a foreign build's bytes as notes.
    """
    packed = hashlib.sha256(goalex).hexdigest()
    if packed != PACKED_SHA256:
        raise TitleTuneError(
            f"the GOAL.EXE is not the registered build (packed sha256 {packed} != "
            f"{PACKED_SHA256}): the title tune cannot be read; music stays off")
    image = lzexe.unpack(goalex)
    unpacked = hashlib.sha256(image).hexdigest()
    if unpacked != UNPACKED_SHA256:
        raise TitleTuneError(
            f"the GOAL.EXE is not the registered build (unpacked sha256 {unpacked} != "
            f"{UNPACKED_SHA256}): the title tune cannot be read; music stays off")
    # lzexe.unpack returns a plain MZ file: the load image starts after its header
    # (e_cparhdr paragraphs, word 4), so the table's image offset shifts by it.
    import struct
    image_start = struct.unpack_from("<H", image, 8)[0] * 16
    start = image_start + TUNE_OFFSET
    return records_to_tune(image[start:start + 3 * RECORDS])


def square_wave_pcm(frequency_hz: float, duration_ms: int, sample_rate: int = SAMPLE_RATE) -> bytes:
    """One square-wave note as 16-bit little-endian mono PCM (the PC speaker's shape)."""
    if frequency_hz <= 0:
        raise ValueError(f"the frequency must be positive, got {frequency_hz}")
    if duration_ms <= 0:
        raise ValueError(f"the duration must be positive, got {duration_ms}")
    period = sample_rate / frequency_hz
    half = max(1, round(period / 2))
    frames: bytearray = bytearray()
    remaining = round(sample_rate * duration_ms / 1000)
    sign = AMPLITUDE
    while remaining > 0:
        run = min(half, remaining)
        frames += sign.to_bytes(2, "little", signed=True) * run
        remaining -= run
        sign = -sign
    return bytes(frames)
