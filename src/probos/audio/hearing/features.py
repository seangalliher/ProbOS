"""AD-1378 S1 — measuring: a frame track becomes notes and phrases (pure, standard library only).

The hearing worker measures, for every analysis frame, a pitch (or null), the probability that the frame is voiced
and its level, and finds the times of the energy onsets. ``segment`` turns those numbers into the notes and phrases
the crew member is told about. Frame ``k`` is at ``k * hop_s`` seconds from the start of capture and stands for the
``hop_s`` that follow it. Every threshold below is a named constant, and ``docs/architecture/hearing.md`` quotes
them by name. Nothing here touches audio.
"""

from __future__ import annotations

import bisect
import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

A4_HZ = 440.0
A4_MIDI = 69
VOICED_P_MIN = 0.5  # a stable frame is voiced: its pitch is not null and its voiced_p is at least this
NOTE_GAP_FRAMES = 3  # this many non-stable frames in a row end a note, and a stable frame after them is a voicing start
PITCH_CHANGE_FRAMES = 3  # this many consecutive stable frames off the note's pitch start a new note
PITCH_CHANGE_CENTS = 50.0  # "off the note's pitch" means more than this from the running median
ONSET_REACH_HOPS = 1.0  # a stable frame is "at an onset" when it lies within this many hops of one
MIN_NOTE_S = 0.06
ATTACK_EXCLUDE_S = 0.05  # the first part of a note, left out of its pitch
RELEASE_EXCLUDE_S = 0.03  # the last part of a note, left out of its pitch
MIN_PITCH_FRAMES = 5  # fewer pitch frames than this after the exclusions, and the note's pitch uses all its frames
PHRASE_GAP_S = 1.5
ONSET_KINDS = ("energy", "pitch", "voicing")

_EPS = 1e-9
_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


@dataclass(frozen=True)
class FrameTrack:
    """The worker's per-frame measurements: equal-length arrays, one entry per frame, ``hop_s`` apart."""

    hop_s: float
    f0_hz: tuple[float | None, ...]
    voiced_p: tuple[float, ...]
    rms_dbfs: tuple[float, ...]

    def __post_init__(self) -> None:
        if not (math.isfinite(self.hop_s) and self.hop_s > 0):
            raise ValueError("a frame track's hop must be a positive finite number of seconds")
        if not len(self.f0_hz) == len(self.voiced_p) == len(self.rms_dbfs):
            raise ValueError("a frame track's three arrays must have the same length")
        if any(hz is not None and not (math.isfinite(hz) and hz > 0) for hz in self.f0_hz):
            raise ValueError("a frame's pitch is null or a positive finite number of hertz")


@dataclass(frozen=True)
class HeardNote:
    """One note: its nearest name, how far from that name it lies (sharp is positive), and when and how loud."""

    note: str
    midi: int
    cents: float
    pitch_hz: float
    pitch_spread_cents: float
    start_s: float
    dur_s: float
    level_dbfs: float
    onset: str


@dataclass(frozen=True)
class HeardPhrase:
    start_s: float
    end_s: float
    notes: tuple[HeardNote, ...]


@dataclass(frozen=True)
class HearingResult:
    """What one listen yields: the capture window's numbers, the phrases, and what measured them.

    ``window`` and ``measured_with`` are read-only mappings of plain values the listener copies from the reply.
    """

    window: Mapping[str, float | int | str | bool]
    phrases: tuple[HeardPhrase, ...]
    measured_with: Mapping[str, float | int | str]
    truncated: bool


def note_name(midi: int) -> str:
    """The equal-tempered name of a MIDI number, sharps only: 60 is ``C4``, 69 is ``A4``, 0 is ``C-1``.

    Within 0 to 127 these are exactly the names S0's ``pitch_number`` reads back to the same number.
    """
    if type(midi) is not int:
        raise ValueError("a MIDI number is a whole number")
    return f"{_NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def cents_from(hz: float) -> tuple[int, float]:
    """The nearest MIDI number to a frequency (A4 = ``A4_HZ``) and the cents from it, sharp positive: -50 <= cents < 50."""
    if type(hz) not in (int, float) or not math.isfinite(hz) or hz <= 0:
        raise ValueError("a frequency is a positive finite number of hertz")
    cents_from_a4 = 1200.0 * math.log2(hz / A4_HZ)
    semitones = math.floor(cents_from_a4 / 100.0 + 0.5)
    return A4_MIDI + semitones, cents_from_a4 - 100.0 * semitones


@dataclass
class _Span:
    onset: str
    frames: list[int]  # the note's stable frames, ascending
    pitches: list[float]  # their pitches, kept sorted for the running median
    end: int = -1  # the last frame the note covers
    joined: bool = False  # closed by the next note's start, with no gap of at least NOTE_GAP_FRAMES between them


def _middle(ordered: Sequence[float]) -> float:
    half = len(ordered) // 2
    return ordered[half] if len(ordered) % 2 else (ordered[half - 1] + ordered[half]) / 2


def _open(frame: int, hz: float, onset: str) -> _Span:
    return _Span(onset=onset, frames=[frame], pitches=[hz])


def _join(span: _Span, frame: int, hz: float) -> None:
    span.frames.append(frame)
    bisect.insort(span.pitches, hz)


def _flush(span: _Span, pending: list[int], pitch: Sequence[float]) -> None:
    for frame in pending:
        _join(span, frame, pitch[frame])
    pending.clear()


def _finish(span: _Span, end: int, *, joined: bool) -> _Span:
    span.end = end
    span.joined = joined
    return span


def _off_pitch(span: _Span, hz: float) -> bool:
    return abs(1200.0 * math.log2(hz / _middle(span.pitches))) > PITCH_CHANGE_CENTS


def _scan(track: FrameTrack, stable: Sequence[bool], onsets: Sequence[float]) -> list[_Span]:
    """Walk the frames once and cut them into spans. Where two rules could start a note on one frame, the first of
    voicing, energy, pitch wins; each onset starts at most one note."""
    hop = track.hop_s
    pitch = [0.0 if hz is None else hz for hz in track.f0_hz]
    reach = ONSET_REACH_HOPS * hop + _EPS
    spent: set[int] = set()
    spans: list[_Span] = []
    current: _Span | None = None
    pending: list[int] = []  # consecutive stable frames off the current note's pitch, not yet in it
    quiet = NOTE_GAP_FRAMES  # the start of the track counts as silence
    for k, is_stable in enumerate(stable):
        if not is_stable:
            quiet += 1
            if current is not None:
                _flush(current, pending, pitch)
                if quiet >= NOTE_GAP_FRAMES:
                    spans.append(_finish(current, current.frames[-1], joined=False))
                    current = None
            continue
        quiet = 0
        near = range(bisect.bisect_left(onsets, k * hop - reach), bisect.bisect_right(onsets, k * hop + reach))
        if current is None:
            current = _open(k, pitch[k], "voicing")
            spent.update(near)
        elif any(index not in spent for index in near):
            _flush(current, pending, pitch)
            spans.append(_finish(current, k - 1, joined=True))
            current = _open(k, pitch[k], "energy")
            spent.update(near)
        elif _off_pitch(current, pitch[k]):
            pending.append(k)
            if len(pending) == PITCH_CHANGE_FRAMES:
                spans.append(_finish(current, pending[0] - 1, joined=True))
                current = _open(pending[0], pitch[pending[0]], "pitch")
                for frame in pending[1:]:
                    _join(current, frame, pitch[frame])
                pending.clear()
        else:
            _flush(current, pending, pitch)
            _join(current, k, pitch[k])
    if current is not None:
        _flush(current, pending, pitch)
        spans.append(_finish(current, current.frames[-1], joined=False))
    return spans


def _merge_short(spans: Sequence[_Span], hop: float) -> list[_Span]:
    """Drop a note shorter than MIN_NOTE_S when nothing precedes it in the same sound; merge it into the one that does."""
    kept: list[_Span] = []
    for span in spans:
        if (span.end - span.frames[0] + 1) * hop >= MIN_NOTE_S - _EPS:
            kept.append(span)
        elif kept and kept[-1].joined:  # kept[-1] was closed by this span's start
            kept[-1].frames.extend(span.frames)
            kept[-1].end = span.end
            kept[-1].joined = span.joined
    return kept


def _spread_cents(hz: Sequence[float], centre: float) -> float:
    if len(hz) < 2:
        return 0.0
    low, _, high = statistics.quantiles([1200.0 * math.log2(value / centre) for value in hz], n=4, method="inclusive")
    return high - low


def _measure(span: _Span, track: FrameTrack) -> HeardNote:
    hop = track.hop_s
    first = span.frames[0]
    head = math.ceil(ATTACK_EXCLUDE_S / hop - _EPS)
    tail = math.ceil(RELEASE_EXCLUDE_S / hop - _EPS)
    core = [k for k in span.frames if first + head <= k <= span.end - tail]
    if len(core) < MIN_PITCH_FRAMES:
        core = span.frames
    pitches = [hz for hz in (track.f0_hz[k] for k in core) if hz is not None]
    pitch_hz = statistics.median(pitches)
    midi, cents = cents_from(pitch_hz)
    return HeardNote(
        note=note_name(midi),
        midi=midi,
        cents=cents,
        pitch_hz=pitch_hz,
        pitch_spread_cents=_spread_cents(pitches, pitch_hz),
        start_s=first * hop,
        dur_s=(span.end - first + 1) * hop,
        level_dbfs=statistics.median(track.rms_dbfs[k] for k in span.frames),
        onset=span.onset,
    )


def _group(
    spans: Sequence[_Span], notes: Sequence[HeardNote], stable: Sequence[bool], hop: float, phrase_gap_s: float
) -> tuple[HeardPhrase, ...]:
    # a gap of at least phrase_gap_s without a stable frame ends a phrase, whether or not the frame before it belonged
    # to a retained note: the boundaries come from the whole stable-frame timeline, and the notes are attached to them
    sounding = [k for k, flag in enumerate(stable) if flag]
    phrase_of: dict[int, int] = {}
    index = -1
    for position, frame in enumerate(sounding):
        if not position or (frame - sounding[position - 1] - 1) * hop >= phrase_gap_s - _EPS:
            index += 1
        phrase_of[frame] = index
    grouped: dict[int, list[HeardNote]] = {}
    for span, note in zip(spans, notes, strict=True):
        grouped.setdefault(phrase_of[span.frames[0]], []).append(note)
    return tuple(
        HeardPhrase(start_s=group[0].start_s, end_s=group[-1].start_s + group[-1].dur_s, notes=tuple(group))
        for _, group in sorted(grouped.items())
    )


def segment(
    track: FrameTrack,
    onsets_s: Sequence[float],
    *,
    gate_dbfs: float,
    phrase_gap_s: float = PHRASE_GAP_S,
) -> tuple[HeardPhrase, ...]:
    """Cut a frame track into phrases of notes. Raises ``ValueError`` for a gate or phrase gap that is not a number.

    A **stable** frame has a pitch, ``voiced_p >= VOICED_P_MIN`` and ``rms_dbfs >= gate_dbfs``. A note starts at a
    stable frame after ``NOTE_GAP_FRAMES`` non-stable ones (``voicing``), at a stable frame within
    ``ONSET_REACH_HOPS`` hops of an onset (``energy``), or at the first of ``PITCH_CHANGE_FRAMES`` consecutive stable
    frames more than ``PITCH_CHANGE_CENTS`` from the running median of the current note (``pitch``). A note ends at
    its last stable frame before ``NOTE_GAP_FRAMES`` non-stable ones, or at the frame before the next note starts.
    A note shorter than ``MIN_NOTE_S`` is dropped if nothing precedes it in the same sound, otherwise merged into the
    note before it. A note's pitch is the median of its stable frames without the first ``ATTACK_EXCLUDE_S`` and the
    last ``RELEASE_EXCLUDE_S`` (all of them if fewer than ``MIN_PITCH_FRAMES`` remain); its level is the median level
    of its stable frames. A gap of at least ``phrase_gap_s`` without a stable frame starts a new phrase.
    """
    if type(gate_dbfs) not in (int, float) or not math.isfinite(gate_dbfs):
        raise ValueError("gate_dbfs must be a finite number")
    if type(phrase_gap_s) not in (int, float) or not math.isfinite(phrase_gap_s) or phrase_gap_s <= 0:
        raise ValueError("phrase_gap_s must be a positive finite number of seconds")
    stable = [
        hz is not None and p >= VOICED_P_MIN and rms >= gate_dbfs
        for hz, p, rms in zip(track.f0_hz, track.voiced_p, track.rms_dbfs, strict=True)
    ]
    spans = _merge_short(_scan(track, stable, sorted(onsets_s)), track.hop_s)
    notes = [_measure(span, track) for span in spans]
    return _group(spans, notes, stable, track.hop_s, phrase_gap_s)
