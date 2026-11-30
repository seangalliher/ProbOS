"""AD-1378 S1, H1 — the hearing faculty's measuring: names, cents and segmentation of frame tracks (pure, no audio).

The tracks in ``fixtures/ad1378_hearing_tracks.json`` and the ones built here with ``_track`` are hand-made, and every
expected value was derived by hand from section 9 of the contract (see each track's derivation lines).
"""

from __future__ import annotations

import ast
import dataclasses
import json
import re
import sys
from pathlib import Path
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
    return phrases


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
    sound = [_quiet(10), _tone(100), _quiet(10)]  # stable frames 10-109
    first, second = _notes(sound, onsets=(0.6,))  # frames 59, 60 and 61 lie within one hop: the first of them starts it
    assert (first.start_s, first.dur_s) == (pytest.approx(0.10), pytest.approx(0.49))
    assert (second.start_s, second.dur_s, second.onset) == (pytest.approx(0.59), pytest.approx(0.51), "energy")
    first, second = _notes(sound, onsets=(0.605,))  # now frame 59 is 0.015 s away, and frame 60 is the first
    assert (first.dur_s, second.start_s) == (pytest.approx(0.50), pytest.approx(0.60))
    assert len(_notes(sound, onsets=(0.6, 0.6))) == 2  # one onset, however often it is listed, starts one note
    assert len(_notes(sound, onsets=(0.5, 0.605, 0.8))) == 4
    assert len(_notes(sound, onsets=(0.0, 5.0))) == 1  # onsets far from any stable frame do nothing


def test_onset_reach_tolerates_float_noise() -> None:
    # frame 9 lies exactly one hop (0.01 s) before the onset at 0.1 s, but 9 * 0.01 + 0.01 is 0.09999999999999999 in floats
    first, second = _notes([_tone(50), _quiet(10)], onsets=(0.1,))
    assert (first.start_s, first.dur_s) == (0.0, pytest.approx(0.09))
    assert (second.start_s, second.onset, second.dur_s) == (pytest.approx(0.09), "energy", pytest.approx(0.41))


def test_energy_wins_over_pitch_on_the_same_frame() -> None:
    sound = [_quiet(10), _tone(30), _tone(30, _above_a4(200)), _quiet(10)]  # the second note would start at frame 40
    assert [note.onset for note in _notes(sound)] == ["voicing", "pitch"]
    with_onset = _notes(sound, onsets=(0.405,))  # frames 40 and 41 lie within one hop; frame 39 does not
    assert [(note.onset, round(note.start_s, 2)) for note in with_onset] == [("voicing", 0.10), ("energy", 0.40)]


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
    (single,) = _notes([_quiet(4), _tone(1), _quiet(4)], hop_s=0.06)  # one frame of 0.06 s is a note with one pitch
    assert single.pitch_spread_cents == 0.0 and single.dur_s == pytest.approx(0.06)


# --------------------------------------------------------------------------- #
# refusals and the module's shape
# --------------------------------------------------------------------------- #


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
    note = HeardNote("A4", 69, 0.0, 440.0, 0.0, 0.0, 1.0, -20.0, "voicing")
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
