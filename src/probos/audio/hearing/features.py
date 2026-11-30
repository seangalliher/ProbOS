"""AD-1378 S1 — measuring: a frame track becomes notes and phrases (pure, standard library only).

The hearing worker measures, for every analysis frame, a pitch (or null), the probability that the frame is voiced
and its level, and finds the times of the energy onsets. ``segment`` turns those numbers into the notes and phrases
the crew member is told about. An onset that reaches the gate times a note's start (a bowed attack is voiced about
100 ms after it) and splits a note only when the level rises across it and the note it opens would last; it never
splits one on its own. Frame ``k`` is at ``k * hop_s``
seconds from the start of capture and stands for the ``hop_s`` that follow it. Every threshold below is a named
constant, and ``docs/architecture/hearing.md`` quotes them by name. Nothing here touches audio.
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
START_REACH_S = 0.15  # an onset up to this long before a note's first stable frame times the note (SWAM confirms voicing ~100 ms after an attack)
REATTACK_RISE_DB = 0.8  # the level rise across an onset that confirms a re-attack inside a note (the weakest SWAM re-bow rises 0.9 dB, the steepest spurious rise is 0.4)
REATTACK_BEFORE_S = 0.05  # the rise's trough is the quietest frame in this long, at and before the onset
REATTACK_AFTER_S = 0.10  # its peak is the loudest frame in this long after the onset (about one 4096-sample RMS frame)
MIN_NOTE_S = 0.06
ONSET_TIME_SLACK_S = 2e-4  # the worker reports times to 1e-4 s and an onset is a frame time so rounded: a reported time within this of a window edge is on it, and on it is inside (over the worst 4-decimal rounding error, under a tenth of the smallest hop, 2.67 ms at 192 kHz)
ATTACK_EXCLUDE_S = 0.05  # the first part of a note, left out of its pitch
RELEASE_EXCLUDE_S = 0.03  # the last part of a note, left out of its pitch
MIN_PITCH_FRAMES = 5  # fewer pitch frames than this after the exclusions, and the note's pitch uses all its frames
PHRASE_GAP_S = 1.5
ONSET_KINDS = ("energy", "pitch", "voicing")

_EPS = 1e-9
_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


@dataclass(frozen=True)
class FrameTrack:
    """The worker's per-frame measurements: equal-length arrays, one entry per frame, ``hop_s`` apart. The hop is under
    ``MIN_NOTE_S`` less ``_EPS`` (the short-note rule's own test), so a kept note spans at least two frames and an
    onset-timed start cannot sit a hop past its only frame."""

    hop_s: float
    f0_hz: tuple[float | None, ...]
    voiced_p: tuple[float, ...]
    rms_dbfs: tuple[float, ...]

    def __post_init__(self) -> None:
        if not (math.isfinite(self.hop_s) and self.hop_s > 0):
            raise ValueError("a frame track's hop must be a positive finite number of seconds")
        if self.hop_s >= MIN_NOTE_S - _EPS:
            raise ValueError("a frame track's hop must be under MIN_NOTE_S less _EPS: a kept note spans at least two frames")
        if not len(self.f0_hz) == len(self.voiced_p) == len(self.rms_dbfs):
            raise ValueError("a frame track's three arrays must have the same length")
        if any(hz is not None and not (math.isfinite(hz) and hz > 0) for hz in self.f0_hz):
            raise ValueError("a frame's pitch is null or a positive finite number of hertz")


@dataclass(frozen=True)
class HeardNote:
    """One note: its nearest name, how far from that name it lies (sharp is positive), and when and how loud.

    ``onset`` is what started the note (``voicing``, ``energy`` or ``pitch``); ``timed_by`` is what its ``start_s`` comes
    from: ``onset`` (a detected onset in the note's start window, which is its ``start_s``) or ``frame`` (the first stable
    frame itself, which may lag a bowed attack by about 100 ms)."""

    note: str
    midi: int
    cents: float
    pitch_hz: float
    pitch_spread_cents: float
    start_s: float
    dur_s: float
    level_dbfs: float
    onset: str
    timed_by: str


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
    start_s: float  # an onset's time in the note's start window, or its first stable frame's (timed_by says which)
    timed_by: str
    frames: list[int]  # the note's stable frames, ascending
    pitches: list[float]  # their pitches, kept sorted for the running median
    marked: list[int]  # the onsets its start used up, released again if the note is dropped
    end: int = -1  # the last frame the note covers
    joined: bool = False  # closed by the next note's start, with no gap of at least NOTE_GAP_FRAMES between them


def _middle(ordered: Sequence[float]) -> float:
    half = len(ordered) // 2
    return ordered[half] if len(ordered) % 2 else (ordered[half - 1] + ordered[half]) / 2


def _open(frame: int, hz: float, onset: str, timing: tuple[float, str, list[int]]) -> _Span:
    return _Span(onset=onset, start_s=timing[0], timed_by=timing[1], frames=[frame], pitches=[hz], marked=timing[2])


def _join(span: _Span, frame: int, hz: float) -> None:
    span.frames.append(frame)
    bisect.insort(span.pitches, hz)


def _flush(span: _Span, pending: list[int], pitch: Sequence[float]) -> None:
    for frame in pending:
        _join(span, frame, pitch[frame])
    pending.clear()


def _off_pitch(span: _Span, hz: float) -> bool:
    return abs(1200.0 * math.log2(hz / _middle(span.pitches))) > PITCH_CHANGE_CENTS


def _extend(span: _Span, pending: list[int], frame: int, pitch: Sequence[float]) -> bool:
    """The pitch rule at stable ``frame`` inside ``span``: a frame off the note's pitch waits in ``pending``, and True means
    it is the PITCH_CHANGE_FRAMES-th in a row, which closes the note (the next opens at ``pending[0]``; the caller clears
    ``pending``); a frame on the pitch joins the note after the frames waiting before it."""
    if _off_pitch(span, pitch[frame]):
        pending.append(frame)
        return len(pending) == PITCH_CHANGE_FRAMES
    _flush(span, pending, pitch)
    _join(span, frame, pitch[frame])
    return False


class _Onsets:
    """The detected onsets in time order, the level track that confirms and qualifies them, and which of them a note has
    used: an onset times at most one note's start, and starts at most one note."""

    def __init__(self, times: Sequence[float], track: FrameTrack, gate_dbfs: float) -> None:
        self._times = sorted(times)
        self._rms = track.rms_dbfs
        self._hop = track.hop_s
        self._gate = gate_dbfs
        self._used: set[int] = set()

    def _window(self, first: int, before: tuple[int, float] | None) -> range:
        """The start window of a note whose first stable frame is ``first`` (``before``: the last stable frame and the
        start of the kept note before it, if any): the onsets no earlier than START_REACH_S before the frame, one hop before
        the note before's last stable frame and MIN_NOTE_S after its start, and no later than one hop after the frame, each
        within ONSET_TIME_SLACK_S (an onset is a frame time the worker rounded, so it sits on these edges)."""
        hop = self._hop
        low = first * hop - START_REACH_S
        if before is not None:
            last, start_s = before
            low = max(low, (last - ONSET_REACH_HOPS) * hop, start_s + MIN_NOTE_S)
        high = first * hop + ONSET_REACH_HOPS * hop
        return range(
            bisect.bisect_left(self._times, low - ONSET_TIME_SLACK_S),
            bisect.bisect_right(self._times, high + ONSET_TIME_SLACK_S),
        )

    def start(
        self, first: int, before: tuple[int, float] | None, confirmed: int | None = None
    ) -> tuple[float, str, list[int]]:
        """The start rule: when a note whose first stable frame is ``first`` starts, what times it, and the onsets it
        used up. The earliest onset that qualifies times it (an energy start is timed by ``confirmed``, the onset that
        confirmed its split): it starts there and ``onset`` times it; with none it starts at the frame, which times it
        (``frame``). Every onset in the start window is used up either way."""
        window = self._window(first, before)
        if confirmed is None:
            confirmed = next((index for index in window if index not in self._used and self._reaches_gate(index)), None)
        marked = [index for index in window if index not in self._used]
        self._used.update(marked)
        if confirmed is None:
            return first * self._hop, "frame", marked
        return self._times[confirmed], "onset", marked

    def release(self, marked: Sequence[int]) -> None:
        """Give back the onsets a dropped note's start used up."""
        self._used.difference_update(marked)

    def _frames(self, first: int, last: int) -> Sequence[float]:
        """The levels of frames ``first`` to ``last`` inclusive, cut to the track (an onset outside it sees nothing)."""
        return self._rms[max(0, first):max(0, last + 1)]

    def _after(self, index: int) -> Sequence[float]:
        """The levels of the REATTACK_AFTER_S after onset ``index``, cut to the track."""
        centre = round(self._times[index] / self._hop)
        return self._frames(centre + 1, centre + math.ceil(REATTACK_AFTER_S / self._hop - _EPS))

    def _rise_db(self, index: int) -> float:
        """The level rise across onset ``index``: the loudest frame in the REATTACK_AFTER_S after it less the quietest in
        the REATTACK_BEFORE_S at and before it, each window cut to the track (-inf when either is empty)."""
        centre = round(self._times[index] / self._hop)
        before = self._frames(centre - math.ceil(REATTACK_BEFORE_S / self._hop - _EPS), centre)
        after = self._after(index)
        return max(after) - min(before) if before and after else -math.inf

    def _reaches_gate(self, index: int) -> bool:
        """Whether the loudest frame in the REATTACK_AFTER_S after onset ``index`` is at or above the gate: an onset in
        noise before the sound does not."""
        after = self._after(index)
        return bool(after) and max(after) >= self._gate

    def confirming(self, frame: int, before: tuple[int, float]) -> int | None:
        """The split rule's onset at stable ``frame``: the earliest one that is unused, within ONSET_REACH_HOPS of the
        frame, inside the window a note starting there would have (``before`` as in ``start``) and across which the level
        rises by at least REATTACK_RISE_DB; ``None`` when there is none. Nothing is used up here."""
        hop = self._hop
        reach = ONSET_REACH_HOPS * hop + ONSET_TIME_SLACK_S
        near = range(bisect.bisect_left(self._times, frame * hop - reach), bisect.bisect_right(self._times, frame * hop + reach))
        window = self._window(frame, before)
        return next(
            (
                index
                for index in near
                if index in window and index not in self._used and self._rise_db(index) >= REATTACK_RISE_DB - _EPS
            ),
            None,
        )


def _survives(stable: Sequence[bool], pitch: Sequence[float], frame: int, hop: float) -> bool:
    """Whether a note opened at stable ``frame`` would last MIN_NOTE_S. It follows the note as the scan would under the two
    rules that end a note without an onset: NOTE_GAP_FRAMES non-stable frames in a row (pending frames flushed in at each),
    the pitch rule (``_extend``, the same running median), or the end of the track. The note survives when its last frame
    is at least ``ceil(MIN_NOTE_S / hop)`` frames on, ``frame`` included. A later energy split is not followed (section 9).
    An onset at a note's dying end, or just before a legato pitch change, belongs to the next sound."""
    need = math.ceil(MIN_NOTE_S / hop - _EPS)
    span = _Span(onset="energy", start_s=frame * hop, timed_by="onset", frames=[frame], pitches=[pitch[frame]], marked=[])
    pending: list[int] = []
    quiet = 0
    for index in range(frame + 1, len(stable)):
        if span.frames[-1] - frame + 1 >= need:
            return True
        if not stable[index]:
            quiet += 1
            _flush(span, pending, pitch)
            if quiet >= NOTE_GAP_FRAMES:
                break
            continue
        quiet = 0
        if _extend(span, pending, index, pitch):
            break
    else:
        _flush(span, pending, pitch)
    return span.frames[-1] - frame + 1 >= need


def _scan(track: FrameTrack, stable: Sequence[bool], onset_times: Sequence[float], gate_dbfs: float) -> list[_Span]:
    """Walk the frames once and cut them into the notes that are kept. Where two rules could start a note on one frame,
    the first of voicing, energy, pitch wins; each onset starts at most one note, and times at most one."""
    hop = track.hop_s
    pitch = [0.0 if hz is None else hz for hz in track.f0_hz]
    onsets = _Onsets(onset_times, track, gate_dbfs)
    kept: list[_Span] = []
    current: _Span | None = None
    pending: list[int] = []  # consecutive stable frames off the current note's pitch, not yet in it
    quiet = NOTE_GAP_FRAMES  # the start of the track counts as silence

    def close(span: _Span, end: int, *, joined: bool) -> None:
        """The short-note rule, as ``span`` closes: a note whose stable span is under MIN_NOTE_S is merged into the kept
        note before it when that note was closed by its start, and dropped otherwise, giving back the onsets its start
        used up. Every note that is kept is final, so the note before the next one is always a kept note."""
        span.end = end
        span.joined = joined
        if (span.frames[-1] - span.frames[0] + 1) * hop >= MIN_NOTE_S - _EPS:
            kept.append(span)
        elif kept and kept[-1].joined:  # kept[-1] was closed by this span's start
            kept[-1].frames.extend(span.frames)
            kept[-1].end = span.end
            kept[-1].joined = span.joined
        else:
            onsets.release(span.marked)

    def before() -> tuple[int, float] | None:
        return (kept[-1].frames[-1], kept[-1].start_s) if kept else None

    for k, is_stable in enumerate(stable):
        if not is_stable:
            quiet += 1
            if current is not None:
                _flush(current, pending, pitch)
                if quiet >= NOTE_GAP_FRAMES:
                    close(current, current.frames[-1], joined=False)
                    current = None
            continue
        quiet = 0
        if current is None:
            current = _open(k, pitch[k], "voicing", onsets.start(k, before()))
            continue
        confirmed = onsets.confirming(k, (pending[-1] if pending else current.frames[-1], current.start_s))
        if confirmed is not None and _survives(stable, pitch, k, hop):
            _flush(current, pending, pitch)
            close(current, k - 1, joined=True)
            current = _open(k, pitch[k], "energy", onsets.start(k, before(), confirmed))
        elif _extend(current, pending, k, pitch):
            close(current, pending[0] - 1, joined=True)
            current = _open(pending[0], pitch[pending[0]], "pitch", onsets.start(pending[0], before()))
            for frame in pending[1:]:
                _join(current, frame, pitch[frame])
            pending.clear()
    if current is not None:
        _flush(current, pending, pitch)
        close(current, current.frames[-1], joined=False)
    return kept


def _spread_cents(hz: Sequence[float], centre: float) -> float:
    if len(hz) < 2:
        return 0.0
    low, _, high = statistics.quantiles([1200.0 * math.log2(value / centre) for value in hz], n=4, method="inclusive")
    return high - low


def _end_s(spans: Sequence[_Span], index: int, hop: float) -> float:
    """Where note ``index`` ends: where the note that closed it starts; otherwise one hop after its last stable frame, and
    never later than the start of the note after it (an onset can time that note's start inside this one's last frames)."""
    span = spans[index]
    following = spans[index + 1] if index + 1 < len(spans) else None
    if span.joined and following is not None:
        return following.start_s
    end_s = (span.end + 1) * hop
    return end_s if following is None else min(end_s, following.start_s)


def _measure(span: _Span, track: FrameTrack, end_s: float) -> HeardNote:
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
        start_s=span.start_s,
        dur_s=end_s - span.start_s,
        level_dbfs=statistics.median(track.rms_dbfs[k] for k in span.frames),
        onset=span.onset,
        timed_by=span.timed_by,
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
    stable frame after ``NOTE_GAP_FRAMES`` non-stable ones (``voicing``); at a stable frame ``k`` where an onset
    **confirms a re-attack** (``energy``): the onset is unused, within ``ONSET_REACH_HOPS`` hops of ``k``, inside the start
    window a note starting at ``k`` would have, and the level rises by at least ``REATTACK_RISE_DB`` across it (the
    loudest of the ``REATTACK_AFTER_S`` after the onset over the quietest of the ``REATTACK_BEFORE_S`` up to it), and the
    note opened at ``k`` would last ``MIN_NOTE_S``: followed as the scan would follow it (``_extend`` is the pitch rule's
    own step), it ends at the ``NOTE_GAP_FRAMES``-th consecutive non-stable frame, at the ``PITCH_CHANGE_FRAMES``-th
    consecutive stable frame off its running median (its last frame is the one before them) or at the end of the track,
    and its last frame is at least ``ceil(MIN_NOTE_S / hop_s)`` frames on, ``k`` included; a later energy split inside it
    is not followed, and a stub it leaves merges into the note before. So an onset at a note's dying end, or within a hop
    of a legato pitch change, belongs to the next sound;
    an onset that splits nothing stays unused, so it never splits a note on its own; or at the first of
    ``PITCH_CHANGE_FRAMES`` consecutive stable frames more than ``PITCH_CHANGE_CENTS`` from the running median of the
    current note (``pitch``, independent of the energy rule). Where two could start a note on one frame, the first of
    voicing, energy, pitch wins.

    A note's **start window** is the onsets ``t`` with ``lo <= t <= hi``, each edge compared at the worker's time
    resolution (within ``ONSET_TIME_SLACK_S``, and on an edge is inside): ``hi`` one ``ONSET_REACH_HOPS`` after its first
    stable frame and ``lo`` the latest of ``START_REACH_S`` before that frame, one ``ONSET_REACH_HOPS`` before the last
    stable frame of the kept note before it and ``MIN_NOTE_S`` after that note's start. An onset in the window
    **qualifies** when it is unused and the loudest frame in the ``REATTACK_AFTER_S`` after it is at or above
    ``gate_dbfs`` (an onset in noise before the sound is not). The earliest confirming onset (``energy``) or qualifying
    onset (``voicing``, ``pitch``) times the note: it starts at the onset, and ``HeardNote.timed_by`` is ``onset``;
    without one it starts at its first stable frame and ``timed_by`` is ``frame``. Every onset in the window is used up
    either way, so an energy start is always timed by an onset. A note ends where the next note starts when that note
    closed it (no gap of ``NOTE_GAP_FRAMES`` non-stable frames between them), otherwise one hop after its last stable
    frame and never after the next note's start: notes never overlap. A note whose stable span (first to last stable
    frame) is shorter than ``MIN_NOTE_S`` is judged as it closes: it is merged into the kept note before it when that
    note was closed by its start, and otherwise dropped, which releases the onsets its start used up. A note's pitch is
    the median of its stable frames without the first ``ATTACK_EXCLUDE_S`` and the last ``RELEASE_EXCLUDE_S`` (all of
    them if fewer than ``MIN_PITCH_FRAMES`` remain), counted from its first stable frame; its level is the median level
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
    spans = _scan(track, stable, onsets_s, gate_dbfs)
    notes = [_measure(span, track, _end_s(spans, index, track.hop_s)) for index, span in enumerate(spans)]
    return _group(spans, notes, stable, track.hop_s, phrase_gap_s)
