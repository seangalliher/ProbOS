"""AD-1378 S1, H1 — the hearing faculty's measuring: names, cents and segmentation of frame tracks (pure, no audio).

The tracks in ``fixtures/ad1378_hearing_tracks.json`` and the ones built here with ``_track`` are hand-made, and every
expected value was derived by hand from section 9 of the contract (see each track's derivation lines).
"""

from __future__ import annotations

import ast
import dataclasses
import json
import math
import random
import re
import sys
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import probos.audio.hearing as hearing_package
import probos.audio.hearing.compare as compare_module
import probos.audio.hearing.features as features_module
import probos.audio.hearing.protocol as protocol_module
from probos.audio.hearing.features import (
    ONSET_KINDS,
    FrameTrack,
    HeardNote,
    HeardPhrase,
    HearingResult,
    cents_from,
    note_name,
    segment,
)

_FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "ad1378_hearing_tracks.json").read_text(encoding="utf-8"))
_GATE = _FIXTURE["gate_dbfs"]
_HOP = _FIXTURE["hop_s"]


def _track(runs: list[list[Any]], hop_s: float = _HOP) -> FrameTrack:
    """Expand ``[frames, f0_hz or None, voiced_p, rms_dbfs]`` runs into a frame track."""
    f0: list[float | None] = []
    voiced: list[float] = []
    level: list[float] = []
    for count, hz, p, rms in runs:
        f0 += [hz] * count
        voiced += [p] * count
        level += [rms] * count
    return FrameTrack(hop_s, tuple(f0), tuple(voiced), tuple(level))


def _quiet(count: int) -> list[Any]:
    return [count, None, 0.0, -90.0]


def _dip(count: int) -> list[Any]:
    return [count, None, 0.1, -70.0]


def _tone(count: int, hz: float = 440.0, rms: float = -20.0, p: float = 0.95) -> list[Any]:
    return [count, hz, p, rms]


def _above_a4(cents: float) -> float:
    return 440.0 * 2 ** (cents / 1200)


def _notes(runs: list[list[Any]], onsets: tuple[float, ...] = (), **options: Any) -> list[HeardNote]:
    options.setdefault("gate_dbfs", _GATE)
    hop_s = options.pop("hop_s", _HOP)
    return [note for phrase in segment(_track(runs, hop_s), onsets, **options) for note in phrase.notes]


def _assert_note(note: HeardNote, want: dict[str, Any]) -> None:
    assert (note.note, note.midi, note.onset) == (want["note"], want["midi"], want["onset"])
    assert note.cents == pytest.approx(want["cents"], abs=1e-3)
    assert note.pitch_hz == pytest.approx(want["pitch_hz"], abs=1e-4)
    assert note.pitch_spread_cents == pytest.approx(want["pitch_spread_cents"], abs=1e-6)
    assert note.start_s == pytest.approx(want["start_s"], abs=1e-9)
    assert note.dur_s == pytest.approx(want["dur_s"], abs=1e-9)
    assert note.level_dbfs == pytest.approx(want["level_dbfs"], abs=1e-9)


def _heard_from_fixture(name: str) -> tuple[HeardPhrase, ...]:
    track = _FIXTURE["tracks"][name]
    phrases = segment(_track(track["runs"]), track["onsets_s"], gate_dbfs=_GATE)
    assert len(phrases) == len(track["phrases"]), name
    for got, want in zip(phrases, track["phrases"], strict=True):
        assert got.start_s == pytest.approx(want["start_s"], abs=1e-9) and got.end_s == pytest.approx(want["end_s"], abs=1e-9)
        assert len(got.notes) == len(want["notes"]), name
        for note, expected in zip(got.notes, want["notes"], strict=True):
            _assert_note(note, expected)
            assert note.onset in ONSET_KINDS
    assert [note.timed_by for phrase in phrases for note in phrase.notes] == _FIXTURE_TIMED_BY[name], name
    return phrases


# H3b (revision 2f): what times each fixture note's start. Derived by hand from the start rule: every onset of these
# fixtures lies exactly on the first stable frame of the note it belongs to (so the onset times it: "onset"); the slurred
# pair's pitch change has none, so its second note is timed by its first stable frame: "frame".
_FIXTURE_TIMED_BY = {
    "open_a": ["onset"],
    "rebowed": ["onset", "onset", "onset", "onset"],
    "slurred": ["onset", "frame"],
    "blip": ["frame"],
    "two_phrases": ["onset", "onset"],
    "silence": [],
}


# --------------------------------------------------------------------------- #
# names and cents
# --------------------------------------------------------------------------- #

_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}  # an independent copy of S0's reading
_NAME = re.compile(r"([A-G])(#|b)?(-1|[0-9])")


def _pitch_number(name: str) -> int:
    letter, accidental, octave = _NAME.fullmatch(name).groups()  # type: ignore[union-attr]
    return (int(octave) + 1) * 12 + _SEMITONE[letter] + {"#": 1, "b": -1, None: 0}[accidental]


def test_note_names_match_pitch_number() -> None:
    known = {0: "C-1", 21: "A0", 58: "A#3", 59: "B3", 60: "C4", 61: "C#4", 69: "A4", 71: "B4", 72: "C5", 108: "C8", 127: "G9"}
    for midi, name in known.items():
        assert note_name(midi) == name
    assert [note_name(60 + step) for step in range(12)] == [
        "C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4", "G#4", "A4", "A#4", "B4",
    ]
    for midi in range(128):  # every name reads back, by S0's rule, to the number it names
        assert _pitch_number(note_name(midi)) == midi
    for bad in (60.0, True, "C4", None, [60]):
        with pytest.raises(ValueError):
            note_name(bad)  # type: ignore[arg-type]


def test_cents_sign_sharp_is_positive() -> None:
    assert cents_from(440.0) == (69, 0.0)
    midi, sharp = cents_from(_above_a4(10))
    assert midi == 69 and sharp == pytest.approx(10.0, abs=1e-6)
    midi, flat = cents_from(_above_a4(-10))
    assert midi == 69 and flat == pytest.approx(-10.0, abs=1e-6)
    midi, past_the_half = cents_from(_above_a4(80))  # 80 cents above A4 is 20 below A#4
    assert midi == 70 and past_the_half == pytest.approx(-20.0, abs=1e-6)
    midi, below = cents_from(_above_a4(-80))  # and 80 below is 20 above G#4
    assert midi == 68 and below == pytest.approx(20.0, abs=1e-6)
    assert cents_from(_above_a4(49.9))[0] == 69 and cents_from(_above_a4(50.1))[0] == 70
    assert cents_from(_above_a4(-49.9))[0] == 69 and cents_from(_above_a4(-50.1))[0] == 68
    middle_c = cents_from(261.6255653005986)
    assert middle_c[0] == 60 and middle_c[1] == pytest.approx(0.0, abs=1e-6)
    for bad in (0, -440.0, float("nan"), float("inf"), True, "440", None):
        with pytest.raises(ValueError):
            cents_from(bad)  # type: ignore[arg-type]

    # the sign reaches the note a listener is told about
    flat_note = _notes([_quiet(10), _tone(30, _above_a4(-12)), _quiet(10)])[0]
    sharp_note = _notes([_quiet(10), _tone(30, _above_a4(12)), _quiet(10)])[0]
    assert (flat_note.midi, sharp_note.midi) == (69, 69)
    assert flat_note.cents == pytest.approx(-12.0, abs=1e-6) and sharp_note.cents == pytest.approx(12.0, abs=1e-6)


# --------------------------------------------------------------------------- #
# the hand-made tracks
# --------------------------------------------------------------------------- #


def test_open_string_is_one_note_with_its_cents() -> None:
    (phrase,) = _heard_from_fixture("open_a")
    (note,) = phrase.notes
    assert note.note == "A4" and note.midi == 69 and note.cents == pytest.approx(3.0, abs=1e-3) and note.cents > 0
    assert note.onset == "voicing" and note.dur_s == pytest.approx(3.0) and note.pitch_spread_cents == 0.0


def test_rebowed_notes_split_on_energy_onsets() -> None:
    # H3b: an onset splits a note only when the level rises across it. Here each re-bow's dip is the trough (-70 dBFS
    # against -22, -20, -18 and -21 for the bows), so every onset is confirmed and the notes are the ones H1 found.
    (phrase,) = _heard_from_fixture("rebowed")
    assert [note.onset for note in phrase.notes] == ["voicing", "energy", "energy", "energy"]
    # without the onsets nothing splits: the dips are two frames at most and the pitch never moves
    track = _FIXTURE["tracks"]["rebowed"]
    (joined,) = segment(_track(track["runs"]), [], gate_dbfs=_GATE)
    assert len(joined.notes) == 1 and joined.notes[0].dur_s == pytest.approx((213 - 10 + 1) * _HOP)


def test_slurred_change_splits_on_pitch() -> None:
    (phrase,) = _heard_from_fixture("slurred")
    assert [note.note for note in phrase.notes] == ["A4", "B4"] and phrase.notes[1].onset == "pitch"


def test_short_blips_are_not_notes() -> None:
    (phrase,) = _heard_from_fixture("blip")
    assert len(phrase.notes) == 1 and phrase.notes[0].start_s == pytest.approx(0.64)
    # MIN_NOTE_S is 0.06 s: five frames (0.05 s) are a blip, six (0.06 s) are a note
    assert _notes([_quiet(10), _tone(5), _quiet(10)]) == []
    (six,) = _notes([_quiet(10), _tone(6), _quiet(10)])
    assert six.dur_s == pytest.approx(0.06)
    assert _notes([_quiet(10), _tone(1), _quiet(10)]) == []


def test_gap_starts_a_new_phrase() -> None:
    first, second = _heard_from_fixture("two_phrases")
    assert (len(first.notes), len(second.notes)) == (1, 1)

    def phrases(silent_frames: int, **options: Any) -> int:
        track = _track([_quiet(10), _tone(50), _quiet(silent_frames), _tone(50), _quiet(10)])
        return len(segment(track, [], gate_dbfs=_GATE, **options))

    assert (phrases(149), phrases(150), phrases(151)) == (1, 2, 2)  # 1.49 s, 1.50 s ("at least"), 1.51 s
    assert (phrases(40, phrase_gap_s=0.5), phrases(50, phrase_gap_s=0.5), phrases(200, phrase_gap_s=2.5)) == (1, 2, 1)


def test_a_dropped_blip_still_counts_as_sound_for_the_gap() -> None:
    # the contract's words: a gap "without a stable frame". A 40 ms blip is no note, but it is a stable frame.
    with_blip = [_quiet(10), _tone(50), _quiet(100), _tone(4), _quiet(100), _tone(50), _quiet(10)]
    (phrase,) = segment(_track(with_blip), [], gate_dbfs=_GATE)
    assert len(phrase.notes) == 2
    without = [_quiet(10), _tone(50), _quiet(204), _tone(50), _quiet(10)]
    assert len(segment(_track(without), [], gate_dbfs=_GATE)) == 2


def test_a_dropped_blip_does_not_hide_the_gap_before_it() -> None:
    # K1 r1 finding 3; the contract: "a gap of at least phrase_gap_s without a stable frame starts a new phrase"
    hop = 512 / 44100  # the 44.1 kHz grid: 200 frames are 2.322 s and four are 46.44 ms
    runs = [_quiet(10), _tone(50), _quiet(200), _tone(4), _quiet(20), _tone(50), _quiet(10)]
    first, second = segment(_track(runs, hop), [], gate_dbfs=_GATE)
    assert (len(first.notes), len(second.notes)) == (1, 1)
    assert second.notes[0].start_s == pytest.approx(284 * hop)
    # a phrase that was only a blip yields no phrase, before or after the notes
    (only,) = segment(_track([_quiet(10), _tone(4), _quiet(200), _tone(50), _quiet(10)], hop), [], gate_dbfs=_GATE)
    assert len(only.notes) == 1 and only.notes[0].start_s == pytest.approx(214 * hop)
    (alone,) = segment(_track([_quiet(10), _tone(50), _quiet(200), _tone(4), _quiet(10)], hop), [], gate_dbfs=_GATE)
    assert len(alone.notes) == 1 and alone.notes[0].start_s == pytest.approx(10 * hop)
    # a blip inside a phrase, with less than the gap on either side, still leaves one phrase
    (inside,) = segment(_track([_quiet(10), _tone(50), _quiet(100), _tone(4), _quiet(100), _tone(50)], hop), [], gate_dbfs=_GATE)
    assert len(inside.notes) == 2


def test_silence_gives_no_phrase() -> None:
    assert _heard_from_fixture("silence") == ()
    assert segment(FrameTrack(_HOP, (), (), ()), [0.1, 0.2], gate_dbfs=_GATE) == ()
    # voiced but too quiet, loud but unvoiced, and a pitch the tracker did not trust: none is a stable frame
    assert _notes([_tone(50, rms=-60.0)]) == []
    assert _notes([[50, None, 0.9, -20.0]]) == []
    assert _notes([_tone(50, p=0.1)]) == []


# --------------------------------------------------------------------------- #
# the rules, one threshold at a time
# --------------------------------------------------------------------------- #


def test_stable_frame_needs_voicing_and_level() -> None:
    assert len(_notes([[20, 440.0, 0.5, -50.0]])) == 1  # exactly on both thresholds
    assert _notes([[20, 440.0, 0.49, -50.0]]) == []
    assert _notes([[20, 440.0, 0.5, -50.1]]) == []
    assert len(_notes([_tone(20, rms=-20.0)], gate_dbfs=-30.0)) == 1
    assert _notes([_tone(20, rms=-20.0)], gate_dbfs=-19.9) == []


def test_note_ends_after_three_quiet_frames_not_two() -> None:
    (joined,) = _notes([_quiet(10), _tone(30), _dip(2), _tone(30), _quiet(10)])
    assert joined.start_s == pytest.approx(0.10) and joined.dur_s == pytest.approx((71 - 10 + 1) * _HOP)  # one note, 0.62 s
    first, second = _notes([_quiet(10), _tone(30), _dip(3), _tone(30), _quiet(10)])
    assert (first.start_s, first.dur_s, first.onset) == (pytest.approx(0.10), pytest.approx(0.30), "voicing")
    assert (second.start_s, second.dur_s, second.onset) == (pytest.approx(0.43), pytest.approx(0.30), "voicing")
    # the same silence at the very start of the track starts a note without waiting for three frames
    (early,) = _notes([_tone(30), _quiet(10)])
    assert early.start_s == 0.0 and early.onset == "voicing"


def test_pitch_change_needs_three_frames_beyond_fifty_cents() -> None:
    off = _above_a4(200)
    (two_frames,) = _notes([_quiet(10), _tone(30), _tone(2, off), _tone(30), _quiet(10)])  # a glitch, not a note
    assert two_frames.dur_s == pytest.approx(0.62)
    first, second = _notes([_quiet(10), _tone(30), _tone(3, off), _tone(30), _quiet(10)])  # three start a note, too short to keep
    assert first.dur_s == pytest.approx(0.33) and (second.start_s, second.onset) == (pytest.approx(0.43), "pitch")
    split = _notes([_quiet(10), _tone(30), _tone(10, _above_a4(55)), _tone(30), _quiet(10)])
    assert [(note.onset, round(note.start_s, 2), round(note.dur_s, 2)) for note in split] == [
        ("voicing", 0.10, 0.30), ("pitch", 0.40, 0.10), ("pitch", 0.50, 0.30),
    ]
    (within,) = _notes([_quiet(10), _tone(30), _tone(10, _above_a4(45)), _tone(30), _quiet(10)])
    assert within.dur_s == pytest.approx(0.70) and within.onset == "voicing"
    # a descending change counts as well, and the frames need to be consecutive
    down = _notes([_quiet(10), _tone(30), _tone(10, _above_a4(-55)), _quiet(10)])
    assert [note.onset for note in down] == ["voicing", "pitch"]
    gapped = [_quiet(10), _tone(30), _tone(2, off), _dip(1), _tone(1, off), _tone(30), _quiet(10)]
    assert len(_notes(gapped)) == 1


def test_short_note_inside_a_sound_is_merged_into_the_preceding_note() -> None:
    stub = _above_a4(200)
    first, second = _notes([_quiet(10), _tone(30), _tone(4, stub), _tone(30), _quiet(10)])
    # frames 10-39 A4, 40-43 a four-frame stub (0.04 s), 44-73 A4: the stub joins the first note, which now ends at 43
    assert first.start_s == pytest.approx(0.10) and first.dur_s == pytest.approx((43 - 10 + 1) * _HOP)
    assert first.pitch_hz == pytest.approx(440.0)
    assert (second.start_s, second.onset) == (pytest.approx(0.44), "pitch") and second.dur_s == pytest.approx(0.30)
    # a stub that follows a gap has nothing to join and is dropped, not added to the note before it
    (only,) = _notes([_quiet(10), _tone(30), _quiet(5), _tone(4, stub), _quiet(10)])
    assert only.dur_s == pytest.approx(0.30)


def test_a_chain_of_short_notes_merges_into_the_note_before_it() -> None:
    # A4 for 30 frames, 3 frames 200 cents up, 3 frames 400 up, then a long note 600 up
    runs = [_quiet(10), _tone(30), _tone(3, _above_a4(200)), _tone(3, _above_a4(400)), _tone(30, _above_a4(600)), _quiet(10)]
    first, last = _notes(runs)
    assert first.dur_s == pytest.approx((45 - 10 + 1) * _HOP)  # frames 10-45: both stubs joined it
    assert (last.start_s, last.onset, last.note) == (pytest.approx(0.46), "pitch", "D#5")


def test_onset_within_one_hop_starts_the_note() -> None:
    # H3b: an onset splits a note only when the level rises across it, so the sound here is a staircase of levels, -28,
    # -24, -20 and -16 dBFS from frames 10, 50, 60 and 80, and the onsets are on the steps; the flat tone of H1 would split
    # nothing (see test_held_tone_with_ripple_and_onsets_is_one_note). The starts and durations are H1's.
    sound = [_quiet(10), _tone(40, rms=-28.0), _tone(10, rms=-24.0), _tone(20, rms=-20.0), _tone(30, rms=-16.0), _quiet(10)]
    # revision 2g: the split is at the first stable frame within one hop of the onset, and the onset's own time starts the
    # note (the contract's start rule: every onset-timed start is at the onset); H1 started it at the frame
    first, second = _notes(sound, onsets=(0.6,))  # frames 59, 60 and 61 lie within one hop: the split is at 59
    assert (first.start_s, first.dur_s) == (pytest.approx(0.10), pytest.approx(0.50))
    assert (second.start_s, second.dur_s, second.onset) == (pytest.approx(0.60), pytest.approx(0.50), "energy")
    assert second.timed_by == "onset", "the onset is a hop after the frame the split is at, and times the note"
    first, second = _notes(sound, onsets=(0.605,))  # now frame 59 is 0.015 s away: the split is at frame 60
    assert (first.dur_s, second.start_s) == (pytest.approx(0.505), pytest.approx(0.605))
    assert len(_notes(sound, onsets=(0.6, 0.6))) == 2  # one onset, however often it is listed, starts one note
    assert len(_notes(sound, onsets=(0.5, 0.605, 0.8))) == 4
    assert len(_notes(sound, onsets=(5.0, 6.0))) == 1  # onsets far from any stable frame do nothing
    # an onset 0.1 s before the first stable frame is within START_REACH_S: it times that note, and splits nothing
    (timed,) = _notes(sound, onsets=(0.0, 5.0))
    assert (timed.start_s, timed.timed_by, timed.onset) == (0.0, "onset", "voicing")


def test_onset_reach_tolerates_float_noise() -> None:
    # frame 9 lies exactly one hop (0.01 s) before the onset at 0.1 s, but 9 * 0.01 + 0.01 is 0.09999999999999999 in floats.
    # H3b: the level steps up at the onset, because an onset splits a note only across a rise. Revision 2g: the note the
    # split opens must last MIN_NOTE_S, and frame 9 is the only frame within reach whose note does (frame 10 is a dip, and
    # frame 11 would open a note of four stable frames), so a reach without the tolerance would not split at all.
    first, second = _notes([_tone(10, rms=-24.0), _dip(1), _tone(4, rms=-20.0), _quiet(10)], onsets=(0.1,))
    assert (first.start_s, first.dur_s) == (0.0, pytest.approx(0.10))
    assert (second.start_s, second.onset, second.dur_s) == (pytest.approx(0.10), "energy", pytest.approx(0.05))
    assert (first.timed_by, second.timed_by) == ("frame", "onset")


def test_energy_wins_over_pitch_on_the_same_frame() -> None:
    # H3b: the energy start needs a rise across the onset, so the second tone here is 3 dB louder, as a bow change is
    sound = [_quiet(10), _tone(30), _tone(30, _above_a4(200), rms=-17.0), _quiet(10)]  # the second note would start at frame 40
    assert [note.onset for note in _notes(sound)] == ["voicing", "pitch"]
    with_onset = _notes(sound, onsets=(0.405,))  # frames 40 and 41 lie within one hop; frame 39 does not
    assert [(note.onset, note.timed_by) for note in with_onset] == [("voicing", "frame"), ("energy", "onset")]
    assert [note.start_s for note in with_onset] == [pytest.approx(0.10), pytest.approx(0.405)]  # revision 2g: the onset's time
    # without the rise the same onset splits nothing, and the pitch rule starts the note (the onset is left unused, so it
    # times that start: it reaches the gate and lies within one hop after the frame)
    flat = [_quiet(10), _tone(30), _tone(30, _above_a4(200)), _quiet(10)]
    pitched = _notes(flat, onsets=(0.405,))
    assert [(note.onset, note.timed_by) for note in pitched] == [("voicing", "frame"), ("pitch", "onset")]
    assert [note.start_s for note in pitched] == [pytest.approx(0.10), pytest.approx(0.405)]


def test_note_pitch_ignores_attack_and_release() -> None:
    # 5 attack frames, 5 core frames, 3 release frames; the attack and release sit 39 cents above the core's median
    (note,) = _notes([_quiet(10), _tone(5, 450.0), _tone(3, 440.0), _tone(5, 450.0), _quiet(10)])
    assert note.dur_s == pytest.approx(0.13) and note.pitch_hz == 440.0 and (note.midi, note.cents) == (69, 0.0)
    # with fewer than five frames left after the exclusions, every frame of the note counts
    (short,) = _notes([_quiet(10), _tone(5, 450.0), _tone(4, 440.0), _tone(3, 450.0), _quiet(10)])
    assert short.pitch_hz == 450.0
    # the exclusions are 50 ms and 30 ms, in frames of whatever hop the track has: 3 and 2 frames at 20 ms
    (slow,) = _notes([_quiet(5), _tone(3, 450.0), _tone(3, 440.0), _tone(2, 450.0), _tone(2, 450.0), _quiet(5)], hop_s=0.02)
    assert slow.pitch_hz == 440.0


def test_frame_times_follow_the_hop() -> None:
    hop = 512 / 44100
    (note,) = _notes([_quiet(20), _tone(100), _quiet(20)], hop_s=hop)
    assert note.start_s == pytest.approx(20 * hop) and note.start_s == pytest.approx(0.2322, abs=1e-4)
    assert note.dur_s == pytest.approx(100 * hop) and note.dur_s == pytest.approx(1.161, abs=1e-3)


def test_level_is_median_rms() -> None:
    levels = (-40.0, -30.0, -25.0, -24.0, -20.0, -19.0, -18.0, -12.0, -10.0)  # the mean is -22.0, the median -20.0
    runs = [_quiet(10), *[_tone(1, rms=level) for level in levels], _quiet(10)]
    (note,) = _notes(runs)
    assert note.level_dbfs == -20.0 and note.pitch_hz == 440.0


def test_pitch_spread_is_the_interquartile_range() -> None:
    offsets = (-40, -30, -20, -10, 0, 10, 20, 30, 40)  # nine core frames: the quartiles are the 3rd and 7th, -20 and +20
    runs = [_quiet(10), _tone(5), *[_tone(1, _above_a4(c)) for c in offsets], _tone(3), _quiet(10)]
    (note,) = _notes(runs)
    assert note.pitch_hz == pytest.approx(440.0) and note.pitch_spread_cents == pytest.approx(40.0, abs=1e-6)
    assert _notes([_quiet(10), _tone(30), _quiet(10)])[0].pitch_spread_cents == 0.0
    (single,) = _notes([_quiet(4), _tone(2), _quiet(4)], hop_s=0.03)  # two frames of 0.03 s, the shortest note a hop under MIN_NOTE_S keeps
    assert single.pitch_spread_cents == 0.0 and single.dur_s == pytest.approx(0.06)


# --------------------------------------------------------------------------- #
# onset-timed starts and the level-confirmed split (H3b, revision 2f)
# --------------------------------------------------------------------------- #

_H = 0.0116  # the hop of the real analysis (512 samples at 44.1 kHz, rounded): a window of seconds is a few frames of it


def _step(before: float, after: float) -> list[list[Any]]:
    """A steady tone (same pitch, no gap) whose level changes at frame 40, where the test puts its onset."""
    return [_quiet(10), _tone(30, rms=before), _tone(30, rms=after), _quiet(10)]


@pytest.mark.parametrize("every", [10, 5, 2, 1])
def test_held_tone_with_ripple_and_onsets_is_one_note(every: int) -> None:
    ripple = [_tone(1, rms=-20.0 + 0.3 * (-1) ** index) for index in range(200)]  # +-0.3 dB, frame by frame (revision 2g: 0.6 dB peak to peak, under REATTACK_RISE_DB)
    onsets = tuple((10 + index) * _H for index in range(0, 200, every))  # one at the first stable frame, then every N frames
    (note,) = _notes([_quiet(10), *ripple, _quiet(10)], onsets=onsets, hop_s=_H)
    assert (note.onset, note.timed_by) == ("voicing", "onset")
    assert note.start_s == pytest.approx(10 * _H) and note.dur_s == pytest.approx(200 * _H)


def test_same_pitch_reattack_with_a_rise_splits_at_the_onset() -> None:
    # -20 dBFS, a dip 1.6 dB lower that is still a stable frame, then a re-attack 3.7 dB above the dip (SWAM's re-bowed A)
    runs = [_quiet(10), _tone(50), _tone(5, rms=-21.6), _tone(50, rms=-17.9), _quiet(10)]
    onset = 65 * _H  # the first louder frame
    first, second = _notes(runs, onsets=(onset,), hop_s=_H)
    assert (first.onset, second.onset) == ("voicing", "energy")
    # revision 2g: the split is made at frame 64, one hop before the onset, and the onset times the note
    assert second.start_s == pytest.approx(onset) and second.timed_by == "onset"
    assert first.dur_s == pytest.approx(second.start_s - first.start_s) and second.dur_s == pytest.approx(115 * _H - second.start_s)
    # the same onset where the level falls instead of rising: a decay is not a re-attack
    assert len(_notes(_step(-17.9, -21.6), onsets=(40 * _H,), hop_s=_H)) == 1
    # and with no onset a rise alone splits nothing: the level is not what finds a note, the onset detector is
    assert len(_notes(runs, hop_s=_H)) == 1


@pytest.mark.parametrize(
    ("before", "after", "splits"),
    [
        (-0.8, 0.0, True),  # exactly 0.8 dB in floats (no step of 0.1 dB elsewhere lands on it): inclusive
        (-22.0, -21.2, True),  # 0.8 dB that the floats make 0.8000000000000007
        (-22.0, -21.3, False),  # 0.7 dB
        (-22.0, -21.1, True),
        (-17.9, -17.1, True),  # 0.8 dB that the floats make 0.7999999999999972: float noise does not decide the threshold
        (-32.3, -31.5, True),  # and the same again in another binade
        (-22.0, -21.21, False),  # 0.79 dB
    ],
)
def test_reattack_rise_threshold_is_inclusive_at_0_8_db(before: float, after: float, splits: bool) -> None:
    notes = _notes(_step(before, after), onsets=(40 * _H,), hop_s=_H)
    assert len(notes) == (2 if splits else 1), (before, after)


def test_reattack_windows_reach_five_frames_back_and_nine_forward() -> None:
    onset = 40 * _H

    def with_dip(frames_before: int) -> int:  # one frame 2.5 dB under the tone, this many frames before the onset
        runs = [_quiet(10), _tone(30 - frames_before), _tone(1, rms=-22.5), _tone(30 + frames_before), _quiet(10)]
        return len(_notes(runs, onsets=(onset,), hop_s=_H))

    def with_peak(frames_after: int) -> int:  # one frame 2.5 dB over the tone, this many frames after the onset
        runs = [_quiet(10), _tone(30 + frames_after, rms=-22.0), _tone(1, rms=-19.5), _tone(30 - frames_after, rms=-22.0), _quiet(10)]
        return len(_notes(runs, onsets=(onset,), hop_s=_H))

    assert (with_dip(5), with_dip(6)) == (2, 1), "the trough is the quietest of the 0.05 s (5 frames) up to the onset"
    assert (with_peak(9), with_peak(10)) == (2, 1), "the peak is the loudest of the 0.10 s (9 frames) after the onset"


def test_reattack_windows_are_cut_to_the_track() -> None:
    # defence in depth: an onset at the very start or end of a track sees only the frames that exist. The start rule's
    # window already keeps such an onset from splitting a note, so this is the helper's own contract, tested directly
    track = FrameTrack(_H, (440.0,) * 12, (0.95,) * 12, (-30.0, -28.0, -26.0, -24.0, -22.0, -20.0) + (-20.0,) * 6)
    assert features_module._Onsets([0.0], track, _GATE)._rise_db(0) == pytest.approx(10.0)  # trough rms[0], peak max(rms[1:10])
    assert features_module._Onsets([11 * _H], track, _GATE)._rise_db(0) == -math.inf  # no frame after the last one to compare
    assert not features_module._Onsets([11 * _H], track, _GATE)._reaches_gate(0)  # and none that could reach the gate


def test_onset_on_the_first_stable_frame_up_to_float_noise_times_it() -> None:
    # frame 20 is at 20 * 0.0116 = 0.23199999999999998 s and the wire's onset, rounded to 0.0001 s, is 0.232: the onset is
    # on the frame, and float noise must not make it "after" it
    runs = [_quiet(20), _tone(50), _quiet(10)]
    (note,) = _notes(runs, onsets=(0.232,), hop_s=_H)
    assert (note.start_s, note.timed_by) == (pytest.approx(0.232), "onset")


def test_onset_before_the_first_stable_frame_times_the_note() -> None:
    runs = [_quiet(20), _tone(50), _quiet(10)]  # stable from frame 20
    (timed,) = _notes(runs, onsets=(11 * _H,), hop_s=_H)
    (plain,) = _notes(runs, hop_s=_H)
    assert (timed.start_s, timed.timed_by, timed.onset) == (pytest.approx(11 * _H), "onset", "voicing")
    assert (plain.start_s, plain.timed_by) == (pytest.approx(20 * _H), "frame")
    assert timed.dur_s == pytest.approx(plain.dur_s + 9 * _H)
    assert (timed.note, timed.cents, timed.pitch_hz, timed.pitch_spread_cents, timed.level_dbfs) == (
        plain.note, plain.cents, plain.pitch_hz, plain.pitch_spread_cents, plain.level_dbfs,
    ), "pitch and level come from the stable frames: the attack the onset adds is not in them"
    # the earliest of two onsets in reach times it, and both are used up
    (two,) = _notes(runs, onsets=(14 * _H, 11 * _H), hop_s=_H)
    assert two.start_s == pytest.approx(11 * _H)
    # revision 2g: an onset after the frame, within one hop of it, times the note at its own time
    (after,) = _notes(runs, onsets=(20.5 * _H,), hop_s=_H)
    assert (after.start_s, after.timed_by) == (pytest.approx(20.5 * _H), "onset")


def test_onset_beyond_start_reach_is_ignored() -> None:
    # stable from frame 30; 12 hops are 0.1392 s, 13 hops 0.1508 s (reach 0.15 s). Revision 2g: an onset times a start only
    # if the level reaches the gate within REATTACK_AFTER_S after it, so the attack's frames before the first stable one
    # are loud and not yet voiced, as a bowed attack's are (-40 dBFS against a gate of -50)
    runs = [_quiet(18), [12, None, 0.1, -40.0], _tone(50), _quiet(10)]

    def timed_by(frames_early: int) -> str:
        (note,) = _notes(runs, onsets=((30 - frames_early) * _H,), hop_s=_H)
        return note.timed_by

    assert (timed_by(12), timed_by(12.5), timed_by(13)) == ("onset", "onset", "frame")  # 12.5 hops are 0.145 s, under 0.15
    (ignored,) = _notes(runs, onsets=(17 * _H, 3 * _H), hop_s=_H)
    assert (ignored.start_s, ignored.timed_by, ignored.onset) == (pytest.approx(30 * _H), "frame", "voicing")


def test_onset_more_than_one_hop_after_the_first_stable_frame_does_not_time_the_note() -> None:
    # the window's high edge is one hop (ONSET_REACH_HOPS) after the first stable frame, inclusive: 1.05 hops is outside
    runs = [_quiet(20), _tone(50), _quiet(10)]
    (inside,) = _notes(runs, onsets=(21.0 * _H,), hop_s=_H)
    (outside,) = _notes(runs, onsets=(21.05 * _H,), hop_s=_H)
    assert (inside.timed_by, outside.timed_by) == ("onset", "frame")


def test_pitch_of_a_note_closed_by_a_pitch_change_leaves_out_its_last_30_ms() -> None:
    # the note's last stable frame is the one before the pitch change's first frame, and the last three frames (ceil of 30 ms)
    # are left out of its pitch: frames 13-15 here, so the +30 cent frame 13 does not move the median of the 8 core frames
    cents = [0.0] * 9 + [20.0] * 4 + [30.0, 20.0, 20.0]  # frames 0-15; the first five are the attack
    first, _ = _notes([_quiet(10), *[_tone(1, _above_a4(c)) for c in cents], _tone(30, _above_a4(200)), _quiet(10)])
    assert first.pitch_hz == pytest.approx((_above_a4(0) + _above_a4(20)) / 2, rel=1e-12)


def test_onset_inside_the_previous_note_never_starts_the_next() -> None:
    # A is stable on frames 10-58, three silent frames close it, and B is stable from frame 62
    runs = [_quiet(10), _tone(49), _quiet(3), _tone(40), _quiet(10)]
    a, b = _notes(runs, onsets=(52 * _H,), hop_s=_H)  # six hops inside A's stable frames: it is A's, never B's start
    assert (b.start_s, b.timed_by, b.onset) == (pytest.approx(62 * _H), "frame", "voicing")
    assert a.start_s + a.dur_s == pytest.approx(59 * _H)
    # within one hop of A's last stable frame it may time B; A then ends where B starts, never after it
    a, b = _notes(runs, onsets=(58.5 * _H,), hop_s=_H)
    assert (b.start_s, b.timed_by) == (pytest.approx(58.5 * _H), "onset")
    assert a.start_s + a.dur_s == pytest.approx(b.start_s) and a.dur_s > 0


def test_an_onset_inside_the_note_before_never_starts_the_next_after_several_notes() -> None:
    # four notes, 0.35 s each, three silent frames apart: A 10-39, B 43-72, C 76-105, D 109-138. C's last four frames are
    # louder, so the onset at frame 102 (three hops before C's last stable frame, 105) is unused, passes the rise test and
    # lies 7 hops, inside START_REACH_S, before D's first stable frame. Only C's last frame bounds D's window (it opens at
    # frame 104): the first, second or third-last kept note's would let the onset time D. D has no onset of its own
    runs = [
        _quiet(10), _tone(30), _quiet(3), _tone(30, _above_a4(300)), _quiet(3),
        _tone(26, _above_a4(700)), _tone(4, _above_a4(700), rms=-14.0), _quiet(3), _tone(30, _above_a4(1000)), _quiet(10),
    ]
    notes = _notes(runs, onsets=(102 * _H,), hop_s=_H)
    assert [note.start_s for note in notes[:3]] == [pytest.approx(frame * _H) for frame in (10, 43, 76)]
    assert len(notes) == 4
    assert (notes[3].start_s, notes[3].timed_by, notes[3].onset) == (pytest.approx(109 * _H), "frame", "voicing")
    assert notes[2].start_s + notes[2].dur_s == pytest.approx(106 * _H)


def test_an_onset_soon_after_the_note_before_started_never_starts_the_next() -> None:
    # A is stable on frames 20-25 (0.0696 s, kept), three silent frames close it, B is stable from frame 29. The onset at
    # 0.285 s is unused, rises 4.0 dB across it (REATTACK_RISE_DB is 0.8), reaches the gate (-50 dBFS) and lies in B's
    # START_REACH_S window, past one hop before A's last stable frame (24 * _H = 0.2784 s) but 0.007 s short of A's start
    # plus MIN_NOTE_S (0.232 + 0.06 = 0.292 s): inside A's first MIN_NOTE_S, so it is A's and never B's. B starts at its first
    # stable frame, 29 * _H = 0.3364 s; an onset-timed start would be 0.285 s
    runs = [_quiet(20), _tone(4, rms=-24.0), _tone(2), _quiet(3), _tone(40), _quiet(10)]
    a, b = _notes(runs, onsets=(0.285,), hop_s=_H)
    assert a.start_s == pytest.approx(20 * _H)
    assert (b.start_s, b.timed_by, b.onset) == (pytest.approx(29 * _H), "frame", "voicing")
    # the same onset past A's start plus MIN_NOTE_S is B's to use: the bound is that, and nothing wider
    a, b = _notes(runs, onsets=(0.293,), hop_s=_H)
    assert (b.start_s, b.timed_by) == (pytest.approx(0.293), "onset")


def test_an_onset_in_the_note_before_never_starts_a_note_beyond_start_reach() -> None:
    # A is stable on frames 10-39 and B from frame 60, a gap of 20 non-stable frames (0.232 s), the first four of them a loud
    # unvoiced breath (-30 dBFS, over the -50 gate). The onset at frame 39 is unused and reaches the gate (the breath follows
    # it), and it lies past one hop before A's last stable frame and past A's start plus MIN_NOTE_S, but 21 hops (0.2436 s)
    # before B's first stable frame: outside START_REACH_S, so it never times B
    runs = [_quiet(10), _tone(30), [4, None, 0.0, -30.0], _quiet(16), _tone(40), _quiet(10)]
    a, b = _notes(runs, onsets=(39 * _H,), hop_s=_H)
    assert (b.start_s, b.timed_by, b.onset) == (pytest.approx(60 * _H), "frame", "voicing")
    assert a.start_s + a.dur_s == pytest.approx(40 * _H)


def test_slur_with_an_onset_starts_at_the_onset_without_overlap() -> None:
    # B4 begins at frame 60 with no gap and no change of level, and the onset is found 0.6 of a hop earlier, inside the
    # last hop of A4: the pitch rule starts B (three frames later), and the onset times it
    runs = [_quiet(10), _tone(50), _tone(50, _above_a4(200)), _quiet(10)]
    onset = 59.4 * _H
    a, b = _notes(runs, onsets=(onset,), hop_s=_H)
    assert (a.note, b.note, b.onset, b.timed_by) == ("A4", "B4", "pitch", "onset")
    assert b.start_s == pytest.approx(onset) and onset < 60 * _H
    assert a.start_s + a.dur_s == pytest.approx(b.start_s), "A ends where B starts"
    assert a.dur_s + b.dur_s == pytest.approx(110 * _H - a.start_s), "and the two durations cover the sound exactly once"
    # with no onset in reach the second note is timed by its first stable frame: the lag the contract states
    a, b = _notes(runs, hop_s=_H)
    assert (b.start_s, b.timed_by) == (pytest.approx(60 * _H), "frame")
    a, b = _notes(runs, onsets=(30 * _H,), hop_s=_H)  # an onset inside A, with no rise: nothing splits and nothing times B
    assert (b.start_s, b.timed_by) == (pytest.approx(60 * _H), "frame")


def test_each_onset_is_used_at_most_once() -> None:
    # one onset, listed three times, with three stable frames within one hop of it: one split, at the first of them
    first, second = _notes(_step(-24.0, -20.0), onsets=(40 * _H,) * 3, hop_s=_H)
    # revision 2g: the split is at frame 39, a hop before the onset, and the onset times the note
    assert second.start_s == pytest.approx(40 * _H) and first.dur_s == pytest.approx(second.start_s - first.start_s)
    # two onsets three frames apart, each on a rise: two splits, three notes, each onset starting one
    steps = [_quiet(10), _tone(30, rms=-24.0), _tone(30, rms=-20.0), _tone(30, rms=-16.0), _quiet(10)]
    assert [note.start_s for note in _notes(steps, onsets=(40 * _H, 70 * _H), hop_s=_H)] == [
        pytest.approx(10 * _H), pytest.approx(40 * _H), pytest.approx(70 * _H),
    ]


def test_voicing_starts_own_onset_never_splits_it_again() -> None:
    # SWAM's attack: voicing is confirmed about 100 ms after the sound begins, and the level climbs 25 dB meanwhile. Two
    # onsets fall in that start window (the second right at the first stable frame, 20): the rise across the second would
    # confirm a re-attack one frame later, but the start used it up.
    runs = [_quiet(20), _tone(5, rms=-45.0), _tone(80, rms=-20.0), _quiet(10)]
    (note,) = _notes(runs, onsets=(12 * _H, 20 * _H + 0.004), hop_s=_H)
    assert (note.onset, note.timed_by) == ("voicing", "onset")
    assert note.start_s == pytest.approx(12 * _H) and note.dur_s == pytest.approx(93 * _H)
    # a lone onset at the first stable frame is the same attack, and never splits its own note either
    (single,) = _notes(runs, onsets=(20 * _H,), hop_s=_H)
    assert single.onset == "voicing" and single.dur_s == pytest.approx(85 * _H)


def test_an_onset_close_after_the_previous_start_cannot_start_a_note() -> None:
    # frames 10-12 are quieter, 13 on louder, and an onset sits at frame 13: 0.035 s after the note starts, less than
    # MIN_NOTE_S. A split there would leave a note too short to keep, so the onset is not a candidate: one note
    runs = [_quiet(10), _tone(3, rms=-24.0), _tone(40, rms=-20.0), _quiet(10)]
    (note,) = _notes(runs, onsets=(13 * _H,), hop_s=_H)
    assert (note.start_s, note.onset) == (pytest.approx(10 * _H), "voicing")


def test_onset_at_a_dying_tail_does_not_split_or_rob_the_next_note() -> None:
    # A is stable on frames 10-49 and dies into a gap; B is stable from frame 55. The onset at 49.6 hops lies within one hop
    # of A's last stable frame and the level rises across it, but a note opened at frame 49 would be one frame long: it
    # splits nothing, stays unused, and times B (revision 2g, D-H3b-1)
    runs = [_quiet(10), _tone(40), _quiet(5), _tone(40), _quiet(10)]
    onset = 49.6 * _H
    a, b = _notes(runs, onsets=(onset,), hop_s=_H)
    assert (a.onset, a.start_s, a.timed_by) == ("voicing", pytest.approx(10 * _H), "frame")
    assert (b.onset, b.start_s, b.timed_by) == ("voicing", pytest.approx(onset), "onset")
    assert a.start_s + a.dur_s == pytest.approx(onset), "A ends where B starts, and no stub of A's last frame remains"


@pytest.mark.parametrize("dropout", [1, 2])
def test_reattack_split_survives_a_one_frame_dropout(dropout: int) -> None:
    # a real re-bow at frame 50, then the tracker loses the pitch for one or two frames (under NOTE_GAP_FRAMES, so the note
    # goes on): the note the split opens still lasts, so it is made. "The next six frames are all stable" would refuse it.
    runs = [_quiet(10), _tone(40, rms=-23.0), _tone(2), _dip(dropout), _tone(40), _quiet(10)]
    onset = 50 * _H
    first, second = _notes(runs, onsets=(onset,), hop_s=_H)
    assert (first.onset, second.onset, second.timed_by) == ("voicing", "energy", "onset")
    assert second.start_s == pytest.approx(onset)


def test_reattack_split_stops_counting_at_a_gap() -> None:
    # three non-stable frames are a gap (NOTE_GAP_FRAMES): the note a split at frame 50 would open lasts only until it, so
    # nothing splits, and the onset, which lies in the start window of the sound after the gap, times that sound
    runs = [_quiet(10), _tone(40, rms=-23.0), _tone(2), _dip(3), _tone(40), _quiet(10)]
    onset = 51 * _H
    first, second = _notes(runs, onsets=(onset,), hop_s=_H)
    assert (first.onset, second.onset, second.timed_by) == ("voicing", "voicing", "onset")
    assert second.start_s == pytest.approx(onset)


def test_lead_in_noise_onset_below_the_gate_does_not_time_the_start() -> None:
    # the note is stable from frame 20, after 15 frames of unvoiced noise under the gate (-60 dBFS against -50). An onset in
    # the noise, at frame 8, lies in the start window (12 hops are under START_REACH_S), but nothing after it reaches the
    # gate within REATTACK_AFTER_S: it does not qualify. The attack's own onset at frame 12 does (the frames after it
    # include the first stable ones), and with no attack onset the frame times the note (revision 2g, D-H3b-2)
    runs = [_quiet(5), [15, None, 0.1, -60.0], _tone(50), _quiet(10)]
    noise, attack = 8 * _H, 12 * _H
    (both,) = _notes(runs, onsets=(noise, attack), hop_s=_H)
    assert (both.start_s, both.timed_by) == (pytest.approx(attack), "onset")
    (alone,) = _notes(runs, onsets=(noise,), hop_s=_H)
    assert (alone.start_s, alone.timed_by) == (pytest.approx(20 * _H), "frame")
    # "at or above the gate": noise at -50.0 reaches it, noise at -50.1 does not
    for level, timed_by in ((-50.0, "onset"), (-50.1, "frame")):
        (note,) = _notes([_quiet(5), [15, None, 0.1, level], _tone(50), _quiet(10)], onsets=(noise,), hop_s=_H)
        assert note.timed_by == timed_by, level


def test_legato_onset_above_the_gate_times_a_voicing_start_without_a_rise() -> None:
    # a change of note with no change of level: the tracker drops out for five frames at -22 dBFS, and B starts a voicing
    # note. There is no rise across the onset, which times B all the same: it reaches the gate (revision 2g, D-H3b-2)
    runs = [_quiet(10), _tone(40, rms=-22.0), [5, None, 0.1, -22.0], _tone(40, _above_a4(200), rms=-22.0), _quiet(10)]
    onset = 51 * _H
    a, b = _notes(runs, onsets=(onset,), hop_s=_H)
    assert (b.onset, b.timed_by) == ("voicing", "onset") and b.start_s == pytest.approx(onset)
    assert a.start_s + a.dur_s == pytest.approx(50 * _H), "A ends one hop after its last stable frame, and B starts after it"


def test_energy_start_is_at_its_confirming_onset() -> None:
    # the split is made at frame 39, the first stable frame within one hop of the onset at frame 40, and the note starts at
    # the onset, a hop after that frame (revision 2g, D-H3b-2)
    first, second = _notes(_step(-23.0, -20.0), onsets=(40 * _H,), hop_s=_H)
    assert (second.onset, second.timed_by) == ("energy", "onset")
    assert second.start_s == pytest.approx(40 * _H) and second.start_s > 39 * _H
    assert first.dur_s == pytest.approx(second.start_s - first.start_s)
    # two confirming onsets within reach of the same frame: the earliest times the note, and both are used up
    notes = _notes(_step(-23.0, -20.0), onsets=(39.8 * _H, 39.3 * _H), hop_s=_H)
    assert len(notes) == 2 and notes[1].start_s == pytest.approx(39.3 * _H)


def test_energy_start_is_timed_by_its_confirming_onset_not_an_earlier_qualifying_one() -> None:
    # contract section 9, the start rule: t* is the earliest confirming onset for an energy start, and the earliest
    # qualifying onset for voicing and pitch starts. The level steps up at frame 48; the onset at 40 hops has the step in its
    # 100 ms after-window and confirms the split at frame 39. An unused onset at 37 hops lies in the same start window (one hop
    # before the last stable frame, 38, and on) and reaches the gate, but its after-window ends at frame 46, before the step:
    # no rise, so it qualifies without confirming. The note starts at the confirming onset. Kills the mutant that times an
    # energy start by the earliest qualifying onset
    runs = [_quiet(10), _tone(38, rms=-23.0), _tone(32, rms=-20.0), _quiet(10)]
    first, second = _notes(runs, onsets=(37 * _H, 40 * _H), hop_s=_H)
    assert (second.onset, second.timed_by) == ("energy", "onset")
    assert second.start_s == pytest.approx(40 * _H)
    assert first.dur_s == pytest.approx(second.start_s - first.start_s)


def test_dropped_blip_releases_its_onset() -> None:
    # a four-frame blip (46 ms, under MIN_NOTE_S) at frames 20-23 has an onset just before it, then six quiet frames and a
    # note from frame 30. The blip's start uses the onset up and the blip is dropped, which gives the onset back: it lies in
    # the note's start window and reaches the gate (the blip's frames follow it), so it times the note (revision 2g, D-H3b-1)
    runs = [_quiet(20), _tone(4), _quiet(6), _tone(50), _quiet(10)]
    onset = 19.5 * _H
    (note,) = _notes(runs, onsets=(onset,), hop_s=_H)
    assert (note.onset, note.timed_by, note.start_s) == ("voicing", "onset", pytest.approx(onset))


def test_prev_is_the_merged_note() -> None:
    # A is frames 10-49; a four-frame stub 200 cents up (50-53, started by the pitch rule) is too short and closes into A;
    # C starts 400 cents up at frame 54. The kept note before C is A with the stub's frames: its last stable frame is 53,
    # and its start, not the stub's, bounds the window by MIN_NOTE_S (revision 2g, D-H3b-1)
    runs = [_quiet(10), _tone(40), _tone(4, _above_a4(200)), _tone(40, _above_a4(400)), _quiet(10)]

    def c_start(onset_frame: float) -> tuple[float, str]:
        a, c = _notes(runs, onsets=(onset_frame * _H,), hop_s=_H)
        assert (a.onset, c.onset) == ("voicing", "pitch")
        return c.start_s / _H, c.timed_by

    assert c_start(53.5) == (pytest.approx(53.5), "onset"), "after A's start plus MIN_NOTE_S, though not after the stub's"
    # revision 2h, D-H3b-2: the window's low edge, one hop before the merged note's last stable frame (53), is inclusive, so
    # an onset at 52 hops is inside it (it was outside under the exclusive edge); one hop earlier, at 51, it is not
    assert c_start(52.0) == (pytest.approx(52.0), "onset")
    assert c_start(51.0) == (pytest.approx(54.0), "frame"), "not on or after one hop before the merged note's last stable frame"


def test_a_merged_notes_onsets_stay_used() -> None:
    # contract section 9 (the short-note rule) and R42: a dropped note gives back the onsets its start used up, a merged
    # note's onsets stay used. A is frames 10-49; the stub 200 cents up (50-52, three frames: the pitch rule's pending frames
    # join it) merges into A, and C starts 400 cents up at frame 53. The stub's window ends at 51 hops and C's, one hop before
    # the merged note's last frame (52), begins there, so an onset at 51 hops is in both: the stub's start uses it up, and it
    # stays used, so it does not time C. Kills the mutant that releases a merged note's onsets
    runs = [_quiet(10), _tone(40), _tone(3, _above_a4(200)), _tone(40, _above_a4(400)), _quiet(10)]

    def c_start(onset_frame: float) -> tuple[float, str]:
        a, c = _notes(runs, onsets=(onset_frame * _H,), hop_s=_H)
        assert (a.onset, c.onset) == ("voicing", "pitch")
        assert a.start_s + a.dur_s == pytest.approx(c.start_s), "A (with the merged stub) ends where C starts"
        return c.start_s / _H, c.timed_by

    assert c_start(51.5) == (pytest.approx(51.5), "onset"), "an onset past the stub's window times C: the window admits it"
    assert c_start(51.0) == (pytest.approx(53.0), "frame"), "in the stub's window too, so the stub used it up and it stays used"


def test_a_merged_notes_frames_count_toward_the_last_stable_frame() -> None:
    # R42: a merged note's frames count toward its last stable frame, so the next note's window low edge is one hop before the
    # merged note's last frame. A is frames 10-49, the stub 200 cents up is 50-53 (four frames, under MIN_NOTE_S) and merges
    # into A, and C starts at frame 54: the low edge is at 52 hops (it would be at 48 without the stub's frames). An onset at
    # 51.5 hops lies past the stub's window (which ends at 51) and before that edge, so it is outside C's window and C is
    # timed by its frame. Kills the mutant that does not add the merged note's frames to the kept note
    runs = [_quiet(10), _tone(40), _tone(4, _above_a4(200)), _tone(40, _above_a4(400)), _quiet(10)]
    a, c = _notes(runs, onsets=(51.5 * _H,), hop_s=_H)
    assert (a.onset, c.onset, c.timed_by) == ("voicing", "pitch", "frame")
    assert c.start_s == pytest.approx(54 * _H)
    assert a.start_s + a.dur_s == pytest.approx(54 * _H), "A takes over the stub's frames"


@pytest.mark.parametrize(("run", "want"), [(5, ("voicing", 10.0)), (6, ("energy", 15.2))])
def test_reattack_split_needs_min_note_s_of_stable_frames(run: int, want: tuple[str, float]) -> None:
    # a note of five stable frames (10-14, 0.058 s: short) is re-struck by an onset at 15.2 hops (just past its start plus
    # MIN_NOTE_S), and the new level holds for `run` frames. The note a split at frame 15 would open lasts MIN_NOTE_S with six
    # frames (0.0696 s here) and not with five. With six the split is made, and the five frames before it are dropped as too
    # short; with five nothing splits, and the two runs are one note, where a split would have dropped both
    runs = [_quiet(10), _tone(5, rms=-23.0), _tone(run, rms=-20.0), _quiet(10)]
    (note,) = _notes(runs, onsets=(15.2 * _H,), hop_s=_H)
    assert (note.onset, note.start_s) == (want[0], pytest.approx(want[1] * _H))


def test_short_note_is_judged_on_its_stable_frames() -> None:
    # the stub 200 cents up has five stable frames (50-54, 58 ms) and a dip before C starts at frame 56: its stable span is
    # under MIN_NOTE_S ("first to last stable frame", revision 2g), though the frames it covers up to C's start are six,
    # so it joins A and C starts after A
    runs = [_quiet(10), _tone(40), _tone(5, _above_a4(200)), _dip(1), _tone(40, _above_a4(400)), _quiet(10)]
    a, c = _notes(runs, hop_s=_H)
    assert (a.note, c.onset, c.start_s) == ("A4", "pitch", pytest.approx(56 * _H))
    assert a.start_s + a.dur_s == pytest.approx(56 * _H)


def test_a_merged_note_ends_where_the_short_note_ended() -> None:
    # the stub 200 cents up (frames 50-53) is closed by a gap and joins A, so A ends one hop after the stub's last stable
    # frame, not where the note after the gap starts: the merged note takes over whether it was closed by a start
    runs = [_quiet(10), _tone(40), _tone(4, _above_a4(200)), _quiet(5), _tone(40), _quiet(10)]
    a, b = _notes(runs, hop_s=_H)
    assert a.start_s + a.dur_s == pytest.approx(54 * _H)
    assert (b.onset, b.start_s) == ("voicing", pytest.approx(59 * _H))


_HOP_44K = 512 / 44100  # the hop of the real analysis, exact: the rounding of an onset time to 1e-4 s is what these tests move
_CONVENTIONS = ("exact", "round", "floor", "ceil")
_OUTWARD = {"hi": "ceil", "lo": "floor", "reach": "floor", "reach-high": "ceil"}  # the rendering that moves an onset off the edge it sits on


def _rendered(seconds: float, convention: str) -> float:
    """``seconds`` as the worker would report it (4 decimals) under one rounding direction, or exact."""
    return {
        "exact": seconds,
        "round": round(seconds, 4),
        "floor": math.floor(seconds * 1e4) / 1e4,
        "ceil": math.ceil(seconds * 1e4) / 1e4,
    }[convention]


def _legato_after_a_dropout(lead: int = 10) -> tuple[list[list[Any]], int]:
    """The SWAM Twinkle's note-7 geometry: a B4 stable through frame ``m + 1`` whose level falls into a two-frame dropout
    (``m + 2``, ``m + 3``), then an A4 stable from ``m + 4`` whose level rises. Returns the runs and ``m``."""
    b4 = _above_a4(200)
    runs = [_quiet(lead), _tone(25, b4, -20.0)]
    runs += [_tone(1, b4, level) for level in (-22.0, -23.0, -24.0, -25.6, -25.0)]  # frames m - 3 .. m + 1
    runs += [[2, None, 0.2, -25.5]]
    runs += [_tone(1, 440.0, level) for level in (-24.5, -23.5, -22.5, -21.5, -20.5)]
    runs += [_tone(27, 440.0, -20.0), _quiet(10)]
    return runs, lead + 28


def test_legato_change_after_a_dropout_starts_at_its_onset() -> None:
    # revision 2h, D-H3b-1: the split at the B4's frame m would open a note that the pitch rule closes two frames later
    # (the A4 is off its pitch), a stub that merges back; the survival test follows that, so nothing splits and the
    # onset, 0.4 hop inside the A4's window, times the pitch start
    runs, m = _legato_after_a_dropout()
    onset = (m + 0.4) * _HOP_44K
    b4, a4 = _notes(runs, onsets=(10 * _HOP_44K, onset), hop_s=_HOP_44K)
    assert [note.onset for note in (b4, a4)] == ["voicing", "pitch"]
    assert (b4.note, a4.note) == ("B4", "A4")
    assert (a4.timed_by, a4.start_s) == ("onset", pytest.approx(onset, abs=1e-9))
    assert b4.start_s + b4.dur_s == pytest.approx(a4.start_s, abs=1e-9)


def _scan_survives(cents: list[float | None], hop: float) -> list[tuple[bool, bool]]:
    """For every stable frame ``k`` of a track (``None``: a non-stable frame), what ``_survives`` says and whether the scan,
    run on the track from ``k`` on, keeps a note that starts at its first frame."""
    base = 440.0
    hz = [None if c is None else base * 2 ** (c / 1200) for c in cents]
    track = FrameTrack(hop, tuple(hz), tuple(0.2 if c is None else 0.95 for c in cents), tuple(-90.0 if c is None else -20.0 for c in cents))
    stable = [c is not None for c in cents]
    pitch = [0.0 if h is None else h for h in hz]
    out = []
    for k in range(len(cents)):
        if not stable[k]:
            continue
        sliced = FrameTrack(hop, track.f0_hz[k:], track.voiced_p[k:], track.rms_dbfs[k:])
        spans = features_module._scan(sliced, stable[k:], [], _GATE)
        out.append((features_module._survives(stable, pitch, k, hop), bool(spans) and spans[0].frames[0] == 0))
    return out


def test_survival_test_agrees_with_the_scan() -> None:
    # revision 2h, D-H3b-1: the survival test follows a note as the scan would (the gap rule, the pitch rule with its running
    # median and its pending frames, the end of the track), so a note it says survives is a note the scan keeps
    rng = random.Random(1378)
    offsets = [0, 30, -30, 45, -45, 55, -55, 70, -70, 200, -200]
    survives = refuses = 0
    for case in range(2000):
        cents: list[float | None] = []
        while len(cents) < 40:
            if rng.random() < 0.1:
                cents += [None] * rng.randint(1, 3)
            else:
                cents += [rng.choice(offsets)] * rng.randint(1, 4)
        for frame, (said, kept) in enumerate(_scan_survives(cents[:40], _HOP_44K)):
            assert said == kept, (case, frame, cents[:40])
            survives += said
            refuses += not said
    assert survives > 5000 and refuses > 5000, "the generator makes both answers often"
    # the running median moved to 50 cents with the frames that joined, so the later 60-cent frames are on the pitch
    (first, *rest) = _scan_survives([0, 40, 60, 60, 60, 60, 60], _HOP_44K)
    assert first == (True, True)


@pytest.mark.parametrize(
    ("edge", "convention"),
    [pytest.param(edge, convention, id=f"{edge}-{convention}") for edge in ("hi", "lo", "reach", "reach-high") for convention in _CONVENTIONS],
)
def test_onset_on_a_window_edge_is_inside_under_any_rounding(edge: str, convention: str) -> None:
    # revision 2h, D-H3b-2: the worker rounds an onset, a frame time, to 1e-4 s, and each edge below is a whole number of
    # hops from a frame, so the onset sits on it. The frame is chosen so that the rounding that moves the onset off the edge
    # (the outward one) moves it by more than 5e-5, and every rendering must give the same notes
    onset_frame = {"hi": 22, "lo": 38, "reach": 38, "reach-high": 22}[edge]
    exact = onset_frame * _HOP_44K
    outward = abs(_rendered(exact, _OUTWARD[edge]) - exact)
    assert 5e-5 < outward < 1e-4 and abs(_rendered(exact, "round") - exact) > 1e-6, "the rendering exercises the slack"
    onset = _rendered(exact, convention)
    if edge == "hi":  # a tone stable from frame 21, an onset one hop after it
        runs = [_quiet(21), _tone(60), _quiet(10)]
        want = [("voicing", "onset")]
    elif edge == "lo":  # A4 stable through frame 39, then B4: the pitch start's window opens one hop before frame 39
        runs = [_quiet(10), _tone(30), _tone(40, _above_a4(200)), _quiet(10)]
        want = [("voicing", "frame"), ("pitch", "onset")]
    elif edge == "reach":  # a re-attack after a two-frame dropout (37, 38): the split at frame 39 has the onset one hop before it
        runs = [_quiet(10), _tone(27, rms=-23.0), _dip(2), _tone(40), _quiet(10)]
        want = [("voicing", "frame"), ("energy", "onset")]
    else:  # the same with the dropout (22, 23) after the split's frame 21: the onset is one hop after it, and no later frame is near
        runs = [_quiet(10), _tone(12, rms=-23.0), _dip(2), _tone(40), _quiet(10)]
        want = [("voicing", "frame"), ("energy", "onset")]
    notes = _notes(runs, onsets=(onset,), hop_s=_HOP_44K)
    assert [(note.onset, note.timed_by) for note in notes] == want
    assert notes[-1].start_s == pytest.approx(onset, abs=1e-9)
    if len(notes) == 2:
        assert notes[0].start_s + notes[0].dur_s == pytest.approx(notes[1].start_s, abs=1e-9)


@pytest.mark.parametrize("convention", _CONVENTIONS)
def test_an_onset_one_hop_beyond_the_low_edge_is_outside_the_window(convention: str) -> None:
    # contract section 9, the start window: its low edge is one hop before the note before's last stable frame (39), and the
    # edge test above pins it from the inside (an onset at frame 38). An onset at frame 37, one hop beyond it, is outside
    # under every rendering of the worker's rounding, so the pitch start is timed by its frame. Kills the mutant that
    # widens the edge to ONSET_REACH_HOPS + 1
    exact = 37 * _HOP_44K
    onset = _rendered(exact, convention)
    assert exact - onset < _HOP_44K / 2 and onset - exact < _HOP_44K / 2, "the rendering moves it by far less than a hop"
    runs = [_quiet(10), _tone(30), _tone(40, _above_a4(200)), _quiet(10)]
    notes = _notes(runs, onsets=(onset,), hop_s=_HOP_44K)
    assert [(note.onset, note.timed_by) for note in notes] == [("voicing", "frame"), ("pitch", "frame")]
    assert notes[1].start_s == pytest.approx(40 * _HOP_44K, abs=1e-9)


@pytest.mark.parametrize("convention", _CONVENTIONS)
def test_legato_onset_one_hop_before_the_old_notes_last_frame_times_the_new_note(convention: str) -> None:
    # revision 2h, D-H3b-2: the Twinkle note-7 geometry. The onset is at frame m, one hop before the B4's last stable frame
    # (m + 1): exactly on the start window's low edge, which the floor rendering puts 7.9e-5 s before
    runs, m = _legato_after_a_dropout()
    exact = m * _HOP_44K
    assert 5e-5 < exact - _rendered(exact, "floor") < 1e-4
    onset = _rendered(exact, convention)
    b4, a4 = _notes(runs, onsets=(_rendered(10 * _HOP_44K, convention), onset), hop_s=_HOP_44K)
    assert (b4.note, a4.note, a4.onset, a4.timed_by) == ("B4", "A4", "pitch", "onset")
    assert a4.start_s == pytest.approx(onset, abs=1e-9)


def test_no_onsets_reproduces_every_h1_fixture() -> None:
    # with no onsets the new rules change nothing: every note starts at its first stable frame and is timed by it
    for name, track in _FIXTURE["tracks"].items():
        phrases = segment(_track(track["runs"]), [], gate_dbfs=_GATE)
        notes = [note for phrase in phrases for note in phrase.notes]
        assert all(note.timed_by == "frame" for note in notes), name
        if name == "rebowed":  # the dips are two frames at most and the pitch never moves: without onsets, one long note
            (note,) = notes
            assert (note.onset, note.start_s, note.dur_s) == ("voicing", pytest.approx(0.10), pytest.approx(204 * _HOP))
            assert (note.note, note.level_dbfs) == ("A4", -20.5)
            continue
        wanted = [expected for phrase in track["phrases"] for expected in phrase["notes"]]
        assert len(notes) == len(wanted), name
        for note, expected in zip(notes, wanted, strict=True):
            _assert_note(note, {**expected, "timed_by": "frame"})


def _random_track(rng: random.Random, hop: float = _H) -> tuple[FrameTrack, list[float]]:
    f0: list[float | None] = []
    voiced: list[float] = []
    level: list[float] = []
    pitch, rms = 440.0, -20.0
    while len(f0) < 160:
        run = rng.randint(1, 14)
        kind = rng.random()
        if kind < 0.25:  # silence or a dip
            f0 += [None] * run
            voiced += [0.1] * run
            level += [-70.0] * run
        else:
            if kind < 0.45:
                pitch = 440.0 * 2 ** (rng.choice([-700, -200, -60, 60, 200, 700]) / 1200)
            rms = max(-48.0, min(-6.0, rms + rng.choice([-6.0, -2.0, 0.0, 0.0, 2.0, 3.7, 8.0])))
            f0 += [pitch] * run
            voiced += [0.95] * run
            level += [rms] * run
    track = FrameTrack(hop, tuple(f0), tuple(voiced), tuple(level))
    onsets = [rng.uniform(-0.05, 1.05) * len(f0) * hop for _ in range(rng.randint(0, 25))]
    return track, onsets


def test_no_note_has_zero_or_negative_duration() -> None:
    rng = random.Random(1378)
    heard = 0
    for case in range(400):
        track, onsets = _random_track(rng)
        notes = [note for phrase in segment(track, onsets, gate_dbfs=_GATE) for note in phrase.notes]
        heard += len(notes)
        for note in notes:
            assert note.dur_s > 0 and note.timed_by in ("onset", "frame"), (case, note)
        for earlier, later in pairwise(notes):
            assert earlier.start_s < later.start_s and earlier.start_s + earlier.dur_s <= later.start_s + 1e-9, (case, earlier, later)
    assert heard > 400, "the generator makes notes"


def test_every_accepted_track_has_positive_durations_and_compares() -> None:
    rng = random.Random(1378)
    heard = 0
    for case in range(300):
        hop = features_module.MIN_NOTE_S - 2e-9 if case % 10 == 0 else rng.uniform(0.03, 0.0599)
        track, onsets = _random_track(rng, hop)
        onsets += [rng.randint(0, len(track.f0_hz)) * hop for _ in range(rng.randint(0, 25))]  # on the frame lattice
        for phrase in segment(track, onsets, gate_dbfs=_GATE):
            heard += len(phrase.notes)
            assert all(note.dur_s > 0 for note in phrase.notes), (case, hop, phrase.notes)
            attempt = [SimpleNamespace(pitch=n.midi, beat=0.0, beats=0.0, velocity=64, marks=(), start_s=n.start_s, dur_s=n.dur_s) for n in phrase.notes]
            compare_module.compare_attempt(phrase, attempt)
    assert heard > 300, "the generator makes notes"


# --------------------------------------------------------------------------- #
# refusals and the module's shape
# --------------------------------------------------------------------------- #


def test_a_frame_track_hop_must_be_under_min_note_s() -> None:
    for hop in (features_module.MIN_NOTE_S, features_module.MIN_NOTE_S - features_module._EPS, features_module.MIN_NOTE_S - 5e-10, features_module.MIN_NOTE_S - 1e-10, 0.0625, 0.064, 1.0):
        with pytest.raises(ValueError, match="MIN_NOTE_S"):
            FrameTrack(hop, (440.0,), (0.9,), (-20.0,))
    for hop in (0.0599, features_module.MIN_NOTE_S - 2e-9):
        assert FrameTrack(hop, (440.0,), (0.9,), (-20.0,)).hop_s == hop


def test_a_long_hop_reply_is_a_failed_decode() -> None:
    def reply(sample_rate: int, hop_length: int) -> bytes:
        body = {
            "v": 1, "id": "a" * 32, "ok": True, "engine": "librosa", "engine_version": "1.0.1",
            "analysis": {
                "method": "pyin+yin", "frame_length": 4096, "hop_length": hop_length, "sample_rate": sample_rate,
                "fmin_hz": 175.0, "fmax_hz": 1760.0, "refined_fraction": 0.75,
            },
            "window": {
                "captured_s": 1.5, "ended_by": "phrase_end", "waited_s": 0.2, "noise_floor_dbfs": -80.5,
                "peak_dbfs": -12.3, "clipped": False, "overflows": 0, "gate_dbfs": -45.0,
            },
            "frames": {
                "hop_s": round(hop_length / sample_rate, 4), "f0_hz": [None, 440.0, 440.0, 440.0],
                "voiced_p": [0.1, 0.9, 0.9, 0.9], "rms_dbfs": [-80.0, -20.0, -20.0, -20.0],
            },
            "onsets_s": [0.0],
        }
        return json.dumps(body, separators=(",", ":")).encode("ascii") + b"\n"

    assert protocol_module.decode_line(reply(44100, 512), "a" * 32).frames.hop_s == 512 / 44100  # type: ignore[union-attr]
    for sample_rate in (8000, 8193):
        with pytest.raises(ValueError, match="MIN_NOTE_S"):
            protocol_module.decode_line(reply(sample_rate, 512), "a" * 32)


def test_frame_track_and_segment_refuse_bad_input() -> None:
    for hop in (0, -0.01, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="hop"):
            FrameTrack(hop, (), (), ())
    with pytest.raises(ValueError, match="same length"):
        FrameTrack(0.01, (440.0, 440.0), (0.9,), (-20.0, -20.0))
    with pytest.raises(ValueError, match="same length"):
        FrameTrack(0.01, (440.0,), (0.9,), ())
    for hz in (0.0, -440.0, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="pitch"):
            FrameTrack(0.01, (hz,), (0.9,), (-20.0,))
    track = _track([_quiet(5)])
    for gate in (float("nan"), float("inf"), True, "-50", None):
        with pytest.raises(ValueError, match="gate_dbfs"):
            segment(track, [], gate_dbfs=gate)  # type: ignore[arg-type]
    for gap in (0, -1.5, float("nan"), float("inf"), True, None):
        with pytest.raises(ValueError, match="phrase_gap_s"):
            segment(track, [], gate_dbfs=-50.0, phrase_gap_s=gap)  # type: ignore[arg-type]


def test_hearing_types_are_frozen() -> None:
    note = HeardNote("A4", 69, 0.0, 440.0, 0.0, 0.0, 1.0, -20.0, "voicing", "frame")
    phrase = HeardPhrase(0.0, 1.0, (note,))
    result = HearingResult({"captured_s": 1.0}, (phrase,), {"engine": "librosa"}, False)
    for sample in (FrameTrack(0.01, (), (), ()), note, phrase, result):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(sample, dataclasses.fields(sample)[0].name, None)


def _foreign_imports(source: str) -> list[str]:
    """Every import in ``source`` (nested ones too) that is neither the standard library nor this package."""
    foreign: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports are not used here"
            names = [node.module or ""]
        else:
            continue
        foreign += [
            name for name in names
            if name.split(".")[0] not in sys.stdlib_module_names and not name.startswith("probos.audio.hearing")
        ]
    return foreign


def test_module_imports_stdlib_only() -> None:
    # the premise first: the checker sees an import added on purpose, at module level or inside a function
    assert _foreign_imports("import os\nimport numpy as np\n") == ["numpy"]
    assert _foreign_imports("from librosa import pyin\nfrom __future__ import annotations\n") == ["librosa"]
    assert _foreign_imports("def f():\n    import sounddevice\n    from probos.voice import tts\n") == [
        "sounddevice", "probos.voice",
    ]
    assert _foreign_imports("from probos.audio.hearing.features import segment\nimport json.decoder\n") == []

    for module in (hearing_package, features_module, protocol_module, compare_module):
        source = Path(module.__file__).read_text(encoding="utf-8")  # type: ignore[arg-type]
        assert _foreign_imports(source) == [], module.__name__
        assert module is hearing_package or "import" in source, module.__name__
