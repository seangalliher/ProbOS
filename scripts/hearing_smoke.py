"""AD-1378 S1 (#1935): the hearing smoke test, run in the ProbOS venv by the Captain or a Builder.

It runs ``scripts/hearing_worker.py`` in the hearing venv (``tools/hearing/venv``, installed by
``scripts/hearing-fetch.ps1``) and shows what the worker measured, so each link of the chain can be seen before the vessel
uses it. The ProbOS venv has no audio package: everything that touches audio is the worker's. This script reads the
worker's numbers with the faculty's own decoder and ``segment`` (``probos.audio.hearing``), as the listener will.

  --devices                     the capture endpoints and the one the profile selects (the worker opens nothing)
  --selftest                    the worker's synthetic cases, graded against their ground truth: G-H1 (pitch, +-2 cents,
                                no octave error) and G-H2 (every re-attack +-25 ms, no extra note). ``segment`` gets each
                                reply's own ``window.gate_dbfs``, never a gate of this script's. The worker runs under the
                                profile's gate only when ``--profile`` is given on the command line
  --clip WAV                    the worker's analysis of a file, then ``segment``, printed
  --level --seconds N           each input channel's loudest block twice a second, then the profile channel's noise floor
                                and a suggested ``gate.sound_dbfs`` (the floor plus 15 dB). It reads the device: it runs
                                after A5
  --capture-clip OUT --seconds N  the worker records the profile's channel to a WAV under ``tools/hearing/clips/``. It
                                runs after Q2
  --listen [--max S]            one listen through the vessel's own ``HearingListener``, as the tool would run it (1 to
                                60 s, default 15): the worker is started, the request written, the callbacks printed, and
                                the reply read as ``--clip`` reads one. It reads the profile's input, so with a device
                                profile it opens the device; it bypasses the mute (the Captain's own operator command)
                                and says so. It holds the worker's stdin open, as the vessel does

Nothing here plays a sound, uses the network or runs the vessel, and this script writes nothing: ``--capture-clip``'s file is
written by the worker. Exit 0: it ran and everything passed. Exit 1: it ran and a check failed (a self-test case, an
endpoint the profile does not select, a refusal from the worker, a listen that measured nothing). Exit 2: it could not run (a
missing Python, worker or profile, a worker that exited non-zero or would not start, an unreadable line).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

from probos.audio.hearing.features import HeardNote, segment  # noqa: E402
from probos.audio.hearing.protocol import (  # noqa: E402
    CapturedEvent,
    ListenRefusal,
    ListenReply,
    ListeningEvent,
    decode_line,
)

DEFAULT_PYTHON = _REPO_ROOT / "tools" / "hearing" / "venv" / "Scripts" / "python.exe"
DEFAULT_PROFILE = _REPO_ROOT / "tools" / "hearing" / "hearing.json"
DEFAULT_WORKER = _REPO_ROOT / "scripts" / "hearing_worker.py"
EXAMPLE_PROFILE_NAME = "hearing.example.json"

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_CANNOT_RUN = 2
SECONDS_RANGE = (1.0, 60.0)  # the worker's own --seconds range, and --listen's --max range
DEFAULT_LISTEN_S = 15.0  # --listen's default, the tool's own default max_seconds
PITCH_TOLERANCE_CENTS = 2.0  # G-H1
ONSET_TOLERANCE_S = 0.025  # G-H2
QUIET_SPREAD_DB = 20.0  # a --level run whose loudest block is less than this above its floor never fell quiet, or never moved
DEVICES_TIMEOUT_S = 120.0
ANALYSIS_TIMEOUT_S = 900.0  # a first run after an install compiles numba's cache
DEVICE_SLACK_S = 60.0  # on top of --seconds, for the worker to start and close the device
MAX_NOTES_SHOWN = 12  # a failing self-test case lists at most this many of the notes it heard

_TRUTH_KINDS = ("tone", "sequence", "silence")


class SmokeError(Exception):
    """The smoke cannot run what was asked (exit 2). The message is for the operator."""


@dataclass(frozen=True)
class Worker:
    """The hearing venv's Python, the worker script and the profile (``DEFAULT_PROFILE`` when the caller named none)."""

    python: Path
    script: Path
    profile: Path

    def command(self, *args: str) -> list[str]:
        return [str(self.python), "-I", str(self.script), *args]

    def profile_args(self) -> list[str]:
        return ["--profile", str(self.profile)]


@dataclass(frozen=True)
class Run:
    """What a worker process did: its exit code, its stdout lines and its stderr lines."""

    code: int
    lines: list[str]
    notes: list[str]


@dataclass(frozen=True)
class Expected:
    """One note of a self-test case's ground truth."""

    midi: int
    cents: float
    start_s: float


@dataclass(frozen=True)
class Case:
    """One line of the worker's ``--selftest``: its name, ground truth and reply."""

    name: str
    kind: str
    notes: tuple[Expected, ...]
    tone_min_dbfs: float | None
    noise_dbfs: float | None
    reply: dict[str, Any]


@dataclass(frozen=True)
class Verdict:
    """One case's two checks. ``pitch`` is G-H1 (every note heard is named right and within tolerance; None for a case with no
    note to hear), ``notes`` is G-H2 (as many notes as were played, and for the sequence each re-attack on time)."""

    name: str
    pitch: bool | None
    notes: bool
    detail: str
    lines: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        return self.pitch is not False and self.notes


def _text(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace").rstrip("\r\n")


def launch(command: Sequence[str], timeout_s: float, on_line: Callable[[str], None] | None = None) -> Run:
    """Runs one worker command with no stdin, passing each stdout line to ``on_line`` as it arrives. A worker that is still
    running after ``timeout_s`` is killed. Raises ``SmokeError`` if it cannot start or has to be killed."""
    try:
        process = subprocess.Popen(
            list(command), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    except OSError as exc:
        raise SmokeError(f"cannot start {command[0]}: {exc.strerror or type(exc).__name__}") from None
    assert process.stdout is not None and process.stderr is not None
    notes: list[str] = []
    expired = threading.Event()

    def stop() -> None:
        expired.set()
        process.kill()

    reader = threading.Thread(target=lambda: notes.extend(_text(raw) for raw in process.stderr), daemon=True)
    reader.start()
    timer = threading.Timer(timeout_s, stop)
    timer.start()
    lines: list[str] = []
    try:
        for raw in process.stdout:
            line = _text(raw)
            lines.append(line)
            if on_line is not None:
                on_line(line)
        process.wait()
    finally:
        timer.cancel()
        if process.poll() is None:
            process.kill()
            process.wait()
        reader.join(timeout=10.0)
        if not reader.is_alive():
            process.stdout.close()
            process.stderr.close()
    if expired.is_set():
        raise SmokeError(f"the worker did not finish within {timeout_s:g} s and was stopped")
    return Run(process.returncode, lines, notes)


def require_files(worker: Worker, *, profile: bool) -> None:
    if not worker.python.is_file():
        raise SmokeError(
            f"the hearing venv's Python is not at {worker.python}; run scripts\\hearing-fetch.ps1, or pass --python"
        )
    if not worker.script.is_file():
        raise SmokeError(f"the worker script is not at {worker.script}")
    if profile and not worker.profile.is_file():
        raise SmokeError(
            f"there is no profile at {worker.profile}; copy {worker.profile.with_name(EXAMPLE_PROFILE_NAME)} to it, "
            "or pass --profile"
        )


def failed(run: Run, what: str) -> SmokeError:
    """The worker exited non-zero: its own stderr lines (a ``hearing.json: <key>: <problem>`` line, a usage error) are the
    explanation."""
    said = [line for line in run.notes if line.strip()][-5:]
    return SmokeError(f"the worker's {what} exited {run.code}: " + (" | ".join(said) if said else "it said nothing"))


def read_object(line: str, what: str) -> dict[str, Any]:
    try:
        value = json.loads(line)
    except ValueError:
        raise SmokeError(f"the worker's {what} printed a line this smoke cannot read: {line[:80]!r}") from None
    if type(value) is not dict:
        raise SmokeError(f"the worker's {what} printed a line this smoke cannot read (it is not a JSON object): {line[:80]!r}")
    return value


def _number(value: object) -> float | None:
    return float(value) if type(value) in (int, float) else None  # type: ignore[arg-type]


def _signed(value: float, digits: int = 1) -> str:
    return f"{round(value, digits) + 0.0:+.{digits}f}"  # adding 0.0 turns a rounded -0.0 into 0.0


# ---- --devices ---------------------------------------------------------------------------------------------------


def show_devices(worker: Worker, out: TextIO, *, profile_named: bool) -> int:
    require_files(worker, profile=profile_named)
    use_profile = worker.profile.is_file()
    run = launch(worker.command("--devices", *(worker.profile_args() if use_profile else [])), DEVICES_TIMEOUT_S)
    if run.code != 0:
        raise failed(run, "--devices")
    endpoints = [read_object(line, "--devices") for line in run.lines]
    for endpoint in endpoints:
        if not (
            type(endpoint.get("index")) is int
            and type(endpoint.get("host_api")) is str
            and type(endpoint.get("name")) is str
            and type(endpoint.get("input_channels")) is int
            and _number(endpoint.get("default_rate")) is not None
            and type(endpoint.get("selected")) is bool
        ):
            raise SmokeError(f"the worker's --devices printed an endpoint this smoke cannot read: {endpoint}")
    print("index  host API              input ch  default rate  name", file=out)
    for endpoint in endpoints:
        mark = "   <- the profile's input" if endpoint["selected"] else ""
        print(
            f"{endpoint['index']:5d}  {endpoint['host_api']:<20}  {endpoint['input_channels']:8d}  "
            f"{endpoint['default_rate']:9.0f} Hz  {endpoint['name']}{mark}",
            file=out,
        )
    if not endpoints:
        print("no capture endpoint was reported.", file=out)
        return EXIT_FAILED
    selected = [endpoint for endpoint in endpoints if endpoint["selected"]]
    if not use_profile:
        print(
            f"no profile at {worker.profile}: nothing is selected. Copy "
            f"{worker.profile.with_name(EXAMPLE_PROFILE_NAME)} to it.",
            file=out,
        )
        return EXIT_OK
    if not selected:
        print(
            f"the profile {worker.profile} does not select any of these endpoints: check input.device and "
            "input.host_api (the name must match exactly), or the profile reads a clip.",
            file=out,
        )
        return EXIT_FAILED
    chosen = selected[0]
    print(
        f"the profile resolves to endpoint {chosen['index']}: {chosen['host_api']}, {chosen['input_channels']} input "
        f"channels, {chosen['default_rate']:.0f} Hz: {chosen['name']}",
        file=out,
    )
    return EXIT_OK


# ---- --selftest --------------------------------------------------------------------------------------------------


def parse_case(line: str) -> Case:
    """One ``{"case", "truth", "reply"}`` line of the worker's self-test."""
    body = read_object(line, "--selftest")
    truth = body.get("truth")
    if set(body) != {"case", "truth", "reply"} or type(body["case"]) is not str or type(truth) is not dict:
        raise SmokeError(f"the worker's --selftest printed a line that is not a case: {line[:80]!r}")
    if type(body["reply"]) is not dict or truth.get("kind") not in _TRUTH_KINDS or type(truth.get("notes")) is not list:
        raise SmokeError(f"the worker's --selftest case {body['case']!r} has no usable truth or reply")
    notes = []
    for note in truth["notes"]:
        cents, start = _number(note.get("cents")), _number(note.get("start_s"))
        if type(note.get("midi")) is not int or cents is None or start is None:
            raise SmokeError(f"the worker's --selftest case {body['case']!r} has a note this smoke cannot read: {note}")
        notes.append(Expected(note["midi"], cents, start))
    return Case(
        name=body["case"],
        kind=truth["kind"],
        notes=tuple(notes),
        tone_min_dbfs=_number(truth.get("tone_min_dbfs")),
        noise_dbfs=_number(truth.get("noise_dbfs")),
        reply=body["reply"],
    )


def level_problems(case: Case, gate_dbfs: float) -> list[str]:
    """The self-test's premise: the tone above the gate, the noise (and the silence) below it."""
    problems = []
    if case.tone_min_dbfs is not None and not case.tone_min_dbfs > gate_dbfs:
        problems.append(f"the tone ({case.tone_min_dbfs:.1f} dBFS at its quietest) is not above the gate ({gate_dbfs:.1f})")
    if case.noise_dbfs is not None and not case.noise_dbfs < gate_dbfs:
        problems.append(f"the noise ({case.noise_dbfs:.1f} dBFS) is not below the gate ({gate_dbfs:.1f})")
    return problems


def pitch_error_cents(heard: HeardNote, expected: Expected) -> float:
    """How far the heard note lies from the expected one, in cents, across octaves (heard minus expected)."""
    return 100.0 * (heard.midi - expected.midi) + (heard.cents - expected.cents)


def pitch_problem(heard: HeardNote, expected: Expected) -> str | None:
    error = pitch_error_cents(heard, expected)
    if heard.midi != expected.midi:
        octave = " (an octave error)" if (heard.midi - expected.midi) % 12 == 0 else ""
        return f"heard {heard.note} for MIDI {expected.midi}{octave}"
    if abs(error) > PITCH_TOLERANCE_CENTS:
        return f"pitch is {_signed(error)} cents out; the limit is {PITCH_TOLERANCE_CENTS:g}"
    return None


def onset_problem(heard: HeardNote, expected: Expected) -> str | None:
    if abs(heard.start_s - expected.start_s) > ONSET_TOLERANCE_S:
        late = 1000.0 * (heard.start_s - expected.start_s)
        return f"onset is {_signed(late, 0)} ms out; the limit is {1000.0 * ONSET_TOLERANCE_S:g}"
    return None


def describe(heard: HeardNote, expected: Expected) -> str:
    return (
        f"{heard.note} {_signed(heard.cents)} cents (truth {_signed(expected.cents)}, error "
        f"{_signed(pitch_error_cents(heard, expected))}), starts {heard.start_s:.3f} s (truth {expected.start_s:.3f}, "
        f"{_signed(1000.0 * (heard.start_s - expected.start_s), 0)} ms), {heard.onset}"
    )


def grade(case: Case) -> Verdict:
    """Decodes the reply with the faculty's decoder, segments it with the reply's own gate and compares it with the truth:
    G-H1 is the pitch of every note heard (nearest in time to the truth's), G-H2 the notes themselves (as many as the truth
    has, and for the sequence each re-attack on time)."""
    reply_id = case.reply.get("id")
    try:
        decoded = decode_line(json.dumps(case.reply), reply_id if type(reply_id) is str else "")
    except ValueError as exc:
        return Verdict(case.name, False, False, f"the faculty's decoder refused the worker's reply: {exc}")
    if isinstance(decoded, ListenRefusal):
        return Verdict(case.name, False, False, f"the worker refused the case: {decoded.error}: {decoded.detail}")
    if not isinstance(decoded, ListenReply):
        return Verdict(case.name, False, False, "the worker's line is not a reply")
    gate = decoded.window.gate_dbfs
    heard = [note for phrase in segment(decoded.frames, decoded.onsets_s, gate_dbfs=gate) for note in phrase.notes]
    premise = level_problems(case, gate)
    pitch: list[str] = []
    if case.notes and not heard:
        pitch.append("no note heard")
    for index, note in enumerate(heard, start=1):
        if case.notes:
            nearest = min(case.notes, key=lambda candidate: abs(candidate.start_s - note.start_s))
            problem = pitch_problem(note, nearest)
            if problem:
                pitch.append(f"note {index}: {problem}")
    timing: list[str] = []
    if len(heard) != len(case.notes):
        timing.append(f"heard {len(heard)} notes, expected {len(case.notes)}")
    elif case.kind == "sequence":
        for index, (note, expected) in enumerate(zip(heard, case.notes, strict=True), start=1):
            problem = onset_problem(note, expected)
            if problem:
                timing.append(f"note {index}: {problem}")
    levels = ", ".join([
        *([f"tone {case.tone_min_dbfs:.1f} dBFS at its quietest"] if case.tone_min_dbfs is not None else []),
        *([f"noise {case.noise_dbfs:.1f} dBFS"] if case.noise_dbfs is not None else []),
        f"gate {gate:.1f} dBFS",
    ])
    pitch_ok = None if not case.notes else not (pitch or premise)
    notes_ok = not (timing or premise)
    if not (pitch_ok is not False and notes_ok):
        shown = tuple(
            f"note {index}: {note.note} {_signed(note.cents)} cents, starts {note.start_s:.3f} s, {note.dur_s:.3f} s long, {note.onset}"
            for index, note in enumerate(heard[:MAX_NOTES_SHOWN], start=1)
        )
        return Verdict(case.name, pitch_ok, notes_ok, "; ".join([*premise, *pitch, *timing]) + f" ({levels})", shown)
    if not case.notes:
        return Verdict(case.name, None, True, f"no note heard ({levels})")
    described = [describe(note, expected) for note, expected in zip(heard, case.notes, strict=True)]
    if case.kind == "tone":
        return Verdict(case.name, True, True, f"{described[0]} ({levels})")
    notes = tuple(f"note {index}: {text}" for index, text in enumerate(described, start=1))
    return Verdict(case.name, True, True, f"{len(heard)} notes, each named right ({levels})", notes)


def _cell(result: bool | None) -> str:
    return "n/a" if result is None else "PASS" if result else "FAIL"


def run_selftest(worker: Worker, out: TextIO, *, profile_named: bool) -> int:
    require_files(worker, profile=profile_named)
    print("running the worker's self-test (the first run after an install compiles numba and takes a while) ...", file=out)
    out.flush()
    run = launch(
        worker.command("--selftest", *(worker.profile_args() if profile_named else [])), ANALYSIS_TIMEOUT_S,
    )
    if run.code != 0:
        raise failed(run, "--selftest")
    cases = [parse_case(line) for line in run.lines]
    if not cases:
        raise SmokeError("the worker's --selftest printed no case")
    verdicts = [grade(case) for case in cases]
    print(f"{'case':<26}  {'G-H1':<4}  {'G-H2':<4}  measured against the ground truth", file=out)
    for verdict in verdicts:
        print(f"{verdict.name:<26}  {_cell(verdict.pitch):<4}  {_cell(verdict.notes):<4}  {verdict.detail}", file=out)
        for line in verdict.lines:
            print(f"{'':<40}{line}", file=out)
    pitched = [verdict for verdict in verdicts if verdict.pitch is not None]
    pitch_passed = sum(1 for verdict in pitched if verdict.pitch)
    notes_passed = sum(1 for verdict in verdicts if verdict.notes)
    print(
        f"G-H1 {'PASS' if pitch_passed == len(pitched) else 'FAIL'}: {pitch_passed} of {len(pitched)} cases with notes have "
        f"every note named right and within {PITCH_TOLERANCE_CENTS:g} cents (no octave error)",
        file=out,
    )
    print(
        f"G-H2 {'PASS' if notes_passed == len(verdicts) else 'FAIL'}: {notes_passed} of {len(verdicts)} cases have as many "
        f"notes as were played, each re-attack within {1000.0 * ONSET_TOLERANCE_S:g} ms",
        file=out,
    )
    ok = pitch_passed == len(pitched) and notes_passed == len(verdicts)
    print(f"self-test {'PASS' if ok else 'FAIL'}", file=out)
    return EXIT_OK if ok else EXIT_FAILED


# ---- --clip ------------------------------------------------------------------------------------------------------


def show_clip(worker: Worker, clip: Path, out: TextIO) -> int:
    require_files(worker, profile=True)
    run = launch(worker.command("--clip", str(clip), *worker.profile_args()), ANALYSIS_TIMEOUT_S)
    if run.code != 0:
        raise failed(run, "--clip")
    if len(run.lines) != 1:
        raise SmokeError(f"the worker's --clip printed {len(run.lines)} lines; it should print one reply")
    body = read_object(run.lines[0], "--clip")
    reply_id = body.get("id")
    try:
        decoded = decode_line(run.lines[0], reply_id if type(reply_id) is str else "")
    except ValueError as exc:
        raise SmokeError(f"the faculty's decoder refused the worker's reply: {exc}") from None
    print(f"clip: {clip}", file=out)
    if isinstance(decoded, ListenRefusal):
        print(f"the worker refused the clip: {decoded.error}: {decoded.detail}", file=out)
        return EXIT_FAILED
    if not isinstance(decoded, ListenReply):
        raise SmokeError("the worker's --clip line is not a reply")
    _show_reply(decoded, out)
    return EXIT_OK


def _show_reply(decoded: ListenReply, out: TextIO) -> None:
    """What the worker measured, and what the faculty's own ``segment`` makes of it: the window, the analysis, each phrase."""
    window, analysis = decoded.window, decoded.analysis
    print(
        f"window: {window.captured_s:.2f} s captured, sound from {window.waited_s:.2f} s, noise floor "
        f"{window.noise_floor_dbfs:.1f} dBFS, peak {window.peak_dbfs:.1f} dBFS, gate {window.gate_dbfs:.1f} dBFS, "
        f"{'CLIPPED' if window.clipped else 'not clipped'}, {window.overflows} overflows",
        file=out,
    )
    print(
        f"analysis: {decoded.engine} {decoded.engine_version}, {analysis.method}, {analysis.sample_rate} Hz, frame "
        f"{analysis.frame_length}, hop {analysis.hop_length}, {analysis.fmin_hz:g} to {analysis.fmax_hz:g} Hz, "
        f"{analysis.refined_fraction:.0%} of voiced frames refined",
        file=out,
    )
    phrases = segment(decoded.frames, decoded.onsets_s, gate_dbfs=window.gate_dbfs)
    if not phrases:
        print("no phrase heard.", file=out)
    for number, phrase in enumerate(phrases, start=1):
        print(f"phrase {number}: {phrase.start_s:.2f} s to {phrase.end_s:.2f} s, {len(phrase.notes)} notes", file=out)
        for note in phrase.notes:
            print(
                f"  {note.note:<4} {note.cents:+6.1f} cents  {note.pitch_hz:8.2f} Hz  start {note.start_s:6.2f} s  "
                f"dur {note.dur_s:5.2f} s  level {note.level_dbfs:6.1f} dBFS  spread {note.pitch_spread_cents:4.1f} cents  "
                f"onset {note.onset}",
                file=out,
            )


# ---- --listen ----------------------------------------------------------------------------------------------------


def show_listen(worker: Worker, max_s: float, out: TextIO) -> int:
    # The one place in this script that imports more than the pure faculty (``features``, ``protocol``): only --listen runs
    # the vessel's own listener, so every other mode stays free of asyncio and of the listener (pinned in
    # tests/test_ad1378_s1_listener.py).
    import asyncio

    from probos.audio.hearing.listener import HearingListener, ListenOutcome

    require_files(worker, profile=True)
    print(
        "One listen through HearingListener, as the tool would. This is the Captain's own operator command: it bypasses the "
        "mute, which governs the vessel's agents and not this command.",
        file=out,
    )
    out.flush()

    def on_listening(event: ListeningEvent) -> None:
        print(
            f"listening: {event.input_label}, channel {event.channel} of {event.channels_open} at {event.sample_rate} Hz "
            f"({event.source}); play now.",
            file=out,
        )
        out.flush()

    def on_captured(event: CapturedEvent) -> None:
        print(f"captured {event.captured_s:.2f} s (ended by {event.ended_by}); the input is closed. Analysing ...", file=out)
        out.flush()

    async def listen_once() -> ListenOutcome:
        listener = HearingListener(python_path=str(worker.python), profile_path=str(worker.profile), worker_script=str(worker.script))
        try:
            return await listener.listen(max_s=max_s, until="phrase_end", on_listening=on_listening, on_captured=on_captured)
        finally:
            listener.close()

    outcome = asyncio.run(listen_once())
    if outcome.status == "host_unavailable":
        raise SmokeError(f"the hearing worker could not be started ({outcome.detail}); its stderr is in the log above")
    if outcome.status != "ok" or outcome.reply is None:
        print(f"nothing was measured: {outcome.status}" + (f" ({outcome.detail})" if outcome.detail else ""), file=out)
        return EXIT_FAILED
    _show_reply(outcome.reply, out)
    return EXIT_OK


# ---- --level and --capture-clip ----------------------------------------------------------------------------------


def _show_level_line(line: str, out: TextIO, summary: list[dict[str, Any]]) -> None:
    body = read_object(line, "--level")
    kind = body.get("line")
    if kind == "summary":
        summary.append(body)
        return
    levels = body.get("block_rms_dbfs")
    t_s = _number(body.get("t_s"))
    if kind != "level" or t_s is None or type(levels) is not list or any(_number(level) is None for level in levels):
        raise SmokeError(f"the worker's --level printed a line this smoke cannot read: {line[:80]!r}")
    cells = "  ".join(f"ch{number} {level:7.1f}" for number, level in enumerate(levels, start=1))
    print(f"{t_s:6.1f} s  {cells} dBFS", file=out)
    out.flush()


def show_levels(worker: Worker, seconds: float, out: TextIO) -> int:
    require_files(worker, profile=True)
    print(
        f"reading the input for {seconds:g} s (each channel's loudest 1024-sample block, twice a second; nothing is "
        "recorded). Play, then stop for a few seconds.",
        file=out,
    )
    out.flush()
    summary: list[dict[str, Any]] = []
    run = launch(
        worker.command("--level", "--seconds", f"{seconds:g}", *worker.profile_args()),
        seconds + DEVICE_SLACK_S,
        lambda line: _show_level_line(line, out, summary),
    )
    if run.code != 0:
        raise failed(run, "--level")
    if len(summary) != 1:
        raise SmokeError("the worker's --level ended without its summary line")
    final = summary[0]
    floor, loudest, gate = (_number(final.get(key)) for key in ("noise_floor_dbfs", "loudest_dbfs", "suggested_gate_dbfs"))
    channel = final.get("channel")
    if floor is None or loudest is None or gate is None or type(channel) is not int:
        raise SmokeError(f"the worker's --level summary is not one this smoke can read: {final}")
    print(
        f"read {final.get('seconds')} s of {final.get('channels_open')} channels at {final.get('sample_rate')} Hz; "
        f"channel {channel} is the profile's.",
        file=out,
    )
    print(f"noise floor of channel {channel}: {floor:.1f} dBFS (its 10th percentile); loudest block {loudest:.1f} dBFS", file=out)
    print(
        f"suggested gate.sound_dbfs: {gate:.1f} (the noise floor plus 15 dB, kept within -90 to -10). Put it in the "
        "profile yourself; this smoke writes nothing.",
        file=out,
    )
    if loudest - floor < QUIET_SPREAD_DB:
        print(
            f"note: the loudest block is only {loudest - floor:.1f} dB above the floor: the input never moved, or it "
            "never fell quiet (then the floor is a playing level, not a noise floor). Run it again and stop playing for "
            "a few seconds.",
            file=out,
        )
    if final.get("overflows"):
        print(f"note: {final['overflows']} capture blocks overflowed during the read.", file=out)
    return EXIT_OK


def capture_clip(worker: Worker, destination: Path, seconds: float, out: TextIO) -> int:
    require_files(worker, profile=True)
    print(f"recording {seconds:g} s of the profile's channel to {destination} ...", file=out)
    out.flush()
    run = launch(
        worker.command("--capture-clip", str(destination), "--seconds", f"{seconds:g}", *worker.profile_args()),
        seconds + DEVICE_SLACK_S,
    )
    if run.code != 0:
        raise failed(run, "--capture-clip")
    print(f"recorded {destination}", file=out)
    return EXIT_OK


# ---- the command line --------------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hearing_smoke.py",
        description="Run the hearing worker and show what it measured (see this file's docstring).",
        allow_abbrev=False,
    )
    parser.add_argument("--python", type=Path, default=DEFAULT_PYTHON, help=f"the hearing venv's Python (default {DEFAULT_PYTHON})")
    parser.add_argument(
        "--profile", type=Path, default=None, help=f"hearing.json (default {DEFAULT_PROFILE}); --selftest uses it only when given",
    )
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--devices", action="store_true", help="list the capture endpoints; opens nothing")
    modes.add_argument("--selftest", action="store_true", help="the worker's synthetic cases against their ground truth")
    modes.add_argument("--clip", type=Path, metavar="WAV", help="analyse a WAV file")
    modes.add_argument("--level", action="store_true", help="per-channel levels and a suggested gate (after A5)")
    modes.add_argument("--capture-clip", type=Path, metavar="OUT", help="record a clip under tools/hearing/clips/ (after Q2)")
    modes.add_argument("--listen", action="store_true", help="one listen through the vessel's HearingListener; bypasses the mute")
    parser.add_argument("--seconds", type=float, help="the length of a --level read or a --capture-clip recording, 1 to 60")
    parser.add_argument("--max", type=float, help=f"the longest --listen, 1 to 60 seconds (default {DEFAULT_LISTEN_S:g})")
    return parser


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.level or args.capture_clip is not None:
        low, high = SECONDS_RANGE
        if args.seconds is None or not low <= args.seconds <= high:
            parser.error(f"--level and --capture-clip need --seconds from {low:g} to {high:g}")
    elif args.seconds is not None:
        parser.error("--seconds goes with --level or --capture-clip")
    if args.max is not None and not args.listen:
        parser.error("--max goes with --listen")
    if args.listen:
        low, high = SECONDS_RANGE
        args.max = DEFAULT_LISTEN_S if args.max is None else args.max
        if not low <= args.max <= high:
            parser.error(f"--max must be from {low:g} to {high:g} seconds")
    return args


def main(argv: Sequence[str] | None = None, *, out: TextIO | None = None, err: TextIO | None = None) -> int:
    args = parse_args(argv)
    out = sys.stdout if out is None else out
    err = sys.stderr if err is None else err
    profile_named = args.profile is not None
    worker = Worker(args.python, DEFAULT_WORKER, args.profile if profile_named else DEFAULT_PROFILE)
    try:
        if args.devices:
            return show_devices(worker, out, profile_named=profile_named)
        if args.selftest:
            return run_selftest(worker, out, profile_named=profile_named)
        if args.clip is not None:
            return show_clip(worker, args.clip, out)
        if args.level:
            return show_levels(worker, args.seconds, out)
        if args.listen:
            return show_listen(worker, args.max, out)
        return capture_clip(worker, args.capture_clip, args.seconds, out)
    except SmokeError as exc:
        print(f"error: {exc}", file=err)
        return EXIT_CANNOT_RUN


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")  # type: ignore[union-attr]  # a device name need not fit the console's code page
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
