r"""AD-1378 S0 (#1935), M6c: check the music host by hand, from the ProbOS venv.

Run it from the checkout with the ProbOS Python (never the host's own venv), one action per run:

    d:\ProbOS\.venv\Scripts\python.exe scripts\musichost_smoke.py --contract

    --hello         (the default) start the host and print its hello and how long it took (about 21 s the first time)
    --contract      the protocol checks every worker must pass (they play one 0.2 s note), and the device mode in force
    --note          one click, then one A4 quarter note with the default performance; says "silent" if nothing sounded
    --controls      probe each mapped control offline and flag one with less than 1 dB and 50 Hz of effect
    --parameters    the plug-in's parameter names, values and display strings, to fill host.json "parameters"
    --twinkle KEY BPM [--intent JSON]   the first Twinkle phrase in KEY major (for example D 80); you judge G-B8 by ear.
                    Type the JSON with a backslash before each double quote, which works in Windows PowerShell 5.1 and
                    in PowerShell 7: --twinkle D 80 --intent '{\"articulation\": \"legato\", \"shape\": \"crescendo\"}'
    --crash-test    stop the host this run started in mid-phrase, then play once more after the client restarts it

It reads ``music.python_path``, ``music.host_config_path`` and ``music.max_phrase_seconds`` from ``config/system.yaml``
(``--system-yaml PATH`` names another file), drives the worker through ``MusicHostClient``, writes nothing and never runs
the vessel. Everything that can sound starts with a reminder to set the headphones low.

Exit codes: 0 ok, 1 a check failed, 2 cannot start (a missing file or setting, a worker that did not start, a usage error).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import re
import sys
import time
import uuid
from collections.abc import Awaitable, Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

from probos.audio.expressive.host_client import HostDescription, HostRefusal, MusicHostClient, PlayOutcome  # noqa: E402
from probos.audio.expressive.phrase import Phrase, PhraseProblem  # noqa: E402
from probos.audio.expressive.protocol import SILENT_DBFS, decode_reply, encode_request, run_contract  # noqa: E402
from probos.audio.tts.piper_backend import anchor_install_path, resolve_executable_path  # noqa: E402
from probos.config import load_config  # noqa: E402
from probos.skills.violin.intent import read_take_request  # noqa: E402
from probos.skills.violin.performer import Performance, perform  # noqa: E402

EXIT_OK = 0
EXIT_CHECK_FAILED = 1
EXIT_CANNOT_START = 2

DEFAULT_WORKER_SCRIPT = "scripts/musichost_worker.py"
DEFAULT_SYSTEM_YAML = _REPO_ROOT / "config" / "system.yaml"
EXPECTED_HELLO_S = 21  # the plug-in loads in about 10.6 s and the warm-up render takes about 10.2 s (contract section 6)
EFFECT_MIN_DB = 1.0  # a mapped control must move the loudness by this much, or the brightness by EFFECT_MIN_HZ
EFFECT_MIN_HZ = 50.0
MAX_PARAMETERS = 160  # the most entries the hello's optional parameters_available carries
PLAYING_WAIT_S = 30.0  # how long the crash test waits for the worker to say it is playing
PLAYING_POLL_S = 0.05
BAD_VERSION = 2  # a request line with this "v" makes the worker exit with code 4
LOG_NAME = "probos.audio.expressive.host_client"
LOG_LINES_SHOWN = 6
LOG_LINE_CHARS = 300

VOLUME_REMINDER = (
    "BEFORE ANYTHING PLAYS: put your headphones on and start with the volume LOW. The host caps each render's peak at "
    "its max_peak_dbfs (-6 dBFS by default), but that cap is not your headphone level."
)

NOTE_REQUEST: dict[str, Any] = {
    "tempo_bpm": 60,
    "key": "A",
    "count_in_beats": 1,
    "click": True,
    "title": "Smoke test: one click, one A4",
    "notes": [{"pitch": "A4", "beat": 0, "beats": 1}],
}

_LETTERS = "CDEFGAB"
_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_ACCIDENTAL = {"": 0, "#": 1, "b": -1}
_ACCIDENTAL_NAME = {-2: "bb", -1: "b", 0: "", 1: "#", 2: "##"}
_KEY = re.compile(r"([A-Ga-g])([#b]?)")
_TONIC_C = 60  # the tonic lies in the fourth octave (C4 is MIDI 60), on and above the violin's open strings
# "Twinkle, twinkle, little star": scale degrees 1 1 5 5 6 6 5, as (semitones above the tonic, letters above its
# letter, beats): six quarter notes and a half note.
_TWINKLE = ((0, 0, 1.0), (0, 0, 1.0), (7, 4, 1.0), (7, 4, 1.0), (9, 5, 1.0), (9, 5, 1.0), (7, 4, 2.0))
INTENT_EXAMPLE = r"""--intent '{\"articulation\": \"legato\", \"shape\": \"crescendo\"}'"""
_UNPRINTABLE = re.compile(r"[^\x20-\x7e]")


class Refusal(Exception):
    """A run that cannot go on: ``lines`` say why and what to change, ``code`` is the exit code."""

    def __init__(self, *lines: str, code: int = EXIT_CANNOT_START) -> None:
        super().__init__(lines[0] if lines else "")
        self.lines = lines
        self.code = code


@dataclass(frozen=True)
class Settings:
    """What the run needs from the system config."""

    system_yaml: Path
    python_path: str
    host_config_path: str
    max_phrase_seconds: float


@dataclass(frozen=True)
class Hello:
    """The worker's hello: ``reply`` as ``decode_reply`` types it, ``wire`` as sent (for fields it ignores)."""

    reply: dict[str, Any]
    wire: dict[str, Any]
    seconds: float


@dataclass(frozen=True)
class Take:
    """A take request for the host, and how to describe it."""

    request: dict[str, Any]
    label: str
    pairs: str = ""


class _ClientLog(logging.Handler):
    """The host client's own words about a failure: what it logged, kept for the refusal that explains it."""

    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self.records: list[tuple[int, str]] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append((record.levelno, record.getMessage()))

    def messages(self, minimum: int = logging.WARNING) -> list[str]:
        return [text for level, text in self.records if level >= minimum]

    def shown(self, minimum: int = logging.WARNING) -> list[str]:
        return [f"  the client logged: {_safe(text)[:LOG_LINE_CHARS]}" for text in self.messages(minimum)[-LOG_LINES_SHOWN:]]


@dataclass
class _Context:
    client: MusicHostClient
    settings: Settings
    log: _ClientLog
    take: Take | None


def _say(text: str = "") -> None:
    print(text)  # CLI output


def _safe(text: str) -> str:
    """Text from the host, printable on any console: a non-ASCII or control character becomes its escape."""
    return _UNPRINTABLE.sub(lambda match: match.group().encode("unicode_escape").decode("ascii"), text)


@contextmanager
def _capture_client_log() -> Iterator[_ClientLog]:
    logger = logging.getLogger(LOG_NAME)
    handler = _ClientLog()
    previous = logger.level
    logger.addHandler(handler)
    logger.setLevel(previous if 0 < previous <= logging.INFO else logging.INFO)
    try:
        yield handler
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous)


def load_settings(system_yaml: Path) -> Settings:
    """``music.python_path``, ``music.host_config_path`` and ``music.max_phrase_seconds`` from ``system_yaml``."""
    if not system_yaml.is_file():
        raise Refusal(
            f"There is no system config at {system_yaml}.",
            "To fix: pass --system-yaml PATH, the config file whose music: section names the host "
            "(the default is config/system.yaml).",
        )
    try:
        with open(system_yaml, encoding="utf-8") as stream:
            root = yaml.safe_load(stream)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        first = (str(exc).splitlines() or [""])[:3]
        raise Refusal(
            f"Cannot read {system_yaml}: {type(exc).__name__}: {' | '.join(first)}",
            "To fix: correct that file, or pass --system-yaml PATH for another one.",
        ) from None
    if root and not isinstance(root, dict):  # load_config reads an empty root (None, [], 0, "") as no settings
        raise Refusal(
            f"{system_yaml} is a YAML {type(root).__name__}, not a mapping.",
            "To fix: the system config must be a YAML mapping with a music: section (for example music: {enabled: true}); "
            "correct that file, or pass --system-yaml PATH for another one.",
        )
    try:
        config = load_config(system_yaml)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        first = (str(exc).splitlines() or [""])[:3]
        raise Refusal(
            f"Cannot read {system_yaml}: {type(exc).__name__}: {' | '.join(first)}",
            "To fix: correct that file, or pass --system-yaml PATH for another one.",
        ) from None
    music = config.music
    return Settings(system_yaml, music.python_path, music.host_config_path, music.max_phrase_seconds)


def _preflight(settings: Settings) -> None:
    """Refuse, naming what to change, before a worker is started for a file the host cannot work without."""
    try:
        python = resolve_executable_path(settings.python_path)
        host_json = anchor_install_path(settings.host_config_path)
    except (OSError, ValueError) as exc:
        raise Refusal(
            f"A music path cannot be used: {_safe(str(exc))}",
            f"To fix: correct music.python_path and music.host_config_path in {settings.system_yaml}.",
        ) from None
    if python is None:
        raise Refusal(
            f"The music host's Python was not found at {settings.python_path} (a relative path is anchored to the install root).",
            "To fix: run `powershell -ExecutionPolicy Bypass -File scripts\\musichost-fetch.ps1` to make "
            f"tools\\musichost\\venv, or set music.python_path in {settings.system_yaml} to that venv's python.exe.",
        )
    if not host_json.is_file():
        raise Refusal(
            f"There is no host.json at {host_json}.",
            "To fix: copy tools\\musichost\\host.example.json (the installer writes it) to host.json and edit it, "
            f"or set music.host_config_path in {settings.system_yaml}.",
        )


def _busy_advice(host_json: str, exclusive: bool | None) -> str:
    shared = (
        "shared mode: another program holds the output device exclusively. Close it, or turn off its exclusive control "
        "(Windows Sound settings, the device's Properties, Advanced: 'Allow applications to take exclusive control of "
        "this device')"
    )
    exclusive_text = (
        "exclusive mode: another program, the browser's voice included, is using the device. Stop it, or set "
        f'"exclusive": false under output in {host_json} (shared mode)'
    )
    if exclusive is True:
        return f"To fix device_busy ({exclusive_text})."
    if exclusive is False:
        return f"To fix device_busy ({shared})."
    return f"To fix device_busy, in {shared}; in {exclusive_text}."


def _advice(text: str, settings: Settings, *, exclusive: bool | None = None) -> list[str]:
    """What to change, from the words a host, a client or a check used for a failure."""
    host_json = settings.host_config_path
    lines: list[str] = []
    if "host.json:" in text:
        lines.append(
            f"To fix: edit {host_json}; the worker names the key and the problem in its 'host.json: <key>: <problem>' line."
        )
    if "no_instrument" in text:
        lines.append(
            f"To fix: the plug-in did not load. In {host_json}, set instrument_path to the inner file "
            "<bundle>.vst3\\Contents\\x86_64-win\\<name>.vst3, and check that the instrument is installed."
        )
    if "device_busy" in text:
        lines.append(_busy_advice(host_json, exclusive))
    if "device_unavailable" in text:
        lines.append(
            f"To fix: the output device could not be opened. In {host_json}, make output.device name an output device "
            "exactly as Windows lists it; if the detail names two sample rates, set output.sample_rate to null so the "
            "device's own rate is used."
        )
    if not lines:
        lines.append(
            "To fix: run the worker by hand to read its own messages: "
            f"{settings.python_path} -I scripts\\musichost_worker.py --host-config {host_json}"
        )
    return lines


def _start_refusal(ctx: _Context, text: str, *, code: int = EXIT_CANNOT_START) -> Refusal:
    said = " ".join([text, *ctx.log.messages()])
    return Refusal(f"The music host did not start: {_safe(text)}", *ctx.log.shown(), *_advice(said, ctx.settings), code=code)


def _report_refusal(refusal: Refusal) -> int:
    for line in refusal.lines:
        _say(line)
    return refusal.code


def read_intent(text: str) -> dict[str, Any]:
    r"""The ``--intent`` object: JSON, or the JSON PowerShell 7 delivers when each quote was typed escaped as ``\"``."""
    try:
        loaded: Any = json.loads(text)
    except ValueError:
        healed = text.replace('\\"', '"')
        try:
            loaded = json.loads(healed) if healed.replace('"', '\\"') == text else None  # only a uniformly escaped text
        except ValueError:
            loaded = None
    if type(loaded) is not dict:
        lines = [f"--intent must be a JSON object, not {_safe(text)[:60]!r}."]
        if text.lstrip().startswith("{") and '"' not in text:
            lines.append("The shell removed the double quotes (Windows PowerShell 5.1 does this to arguments).")
        if '\\"' in text and '"' in text.replace('\\"', ""):
            lines.append("The double quotes must be all escaped or none: a mix of \\\" and \" is refused.")
        lines.append(
            f"To fix: type it as {INTENT_EXAMPLE}, a backslash before each double quote; "
            "that works in Windows PowerShell 5.1 and in PowerShell 7."
        )
        raise Refusal(*lines)
    return loaded


def twinkle_notes(key: str) -> tuple[tuple[str, int, float, float], ...]:
    """The first Twinkle phrase in the major key whose tonic is ``key`` (a letter, then # or b): (name, MIDI pitch, beat, beats)."""
    match = _KEY.fullmatch(key.strip())
    if match is None:
        raise Refusal(
            f"KEY must be a major key's tonic: a letter A to G, then # or b, not {_safe(key)[:30]!r}.",
            "To fix: for example --twinkle D 80, or --twinkle Bb 72.",
        )
    letter = match.group(1).upper()
    tonic = _SEMITONE[letter] + _ACCIDENTAL[match.group(2)]
    notes: list[tuple[str, int, float, float]] = []
    beat = 0.0
    for semitones, steps, beats in _TWINKLE:
        target = _LETTERS[(_LETTERS.index(letter) + steps) % len(_LETTERS)]
        drift = (tonic + semitones - _SEMITONE[target] + 6) % 12 - 6
        notes.append((target + _ACCIDENTAL_NAME[drift], _TONIC_C + tonic + semitones, beat, beats))
        beat += beats
    return tuple(notes)


def twinkle_take(key: str, bpm: str, intent: dict[str, Any] | None) -> Take:
    """The take request for ``--twinkle KEY BPM``; the faculty's and the skill's own checks run later, on the whole."""
    try:
        tempo = float(bpm)
    except ValueError:
        tempo = math.nan
    if not math.isfinite(tempo):
        raise Refusal(f"BPM must be a number, not {_safe(bpm)[:30]!r}.", "To fix: for example --twinkle D 80.")
    notes = twinkle_notes(key)
    tonic = notes[0][0]
    request: dict[str, Any] = {
        "tempo_bpm": tempo,
        "key": f"{tonic} major",
        "title": "Twinkle, twinkle (first phrase)",
        "notes": [{"pitch": pitch, "beat": beat, "beats": beats} for _, pitch, beat, beats in notes],
    }
    if intent is not None:
        request["intent"] = intent
    shown = "the default intent" if intent is None else f"intent {json.dumps(intent)}"
    pairs = ", ".join(f"{notes[index][0]}-{notes[index + 1][0]}" for index in (0, 2, 4))
    return Take(request, f"the first Twinkle phrase in {tonic} major at {tempo:g} bpm, with {shown}", pairs)


def _taken(request: dict[str, Any], pitch_range: Sequence[int], settings: Settings, code: int) -> tuple[Phrase, Any]:
    taken = read_take_request(request, pitch_range=pitch_range, max_seconds=settings.max_phrase_seconds)
    if isinstance(taken, PhraseProblem):
        raise Refusal(
            f"The phrase is refused: {taken.message}",
            f"To fix: change what you asked for, or the host's pitch_range in {settings.host_config_path}.",
            code=code,
        )
    return taken


def _performed(ctx: _Context, host: HostDescription, request: dict[str, Any]) -> tuple[Phrase, Performance]:
    phrase, interpretation = _taken(request, host.pitch_range, ctx.settings, EXIT_CHECK_FAILED)
    try:
        return phrase, perform(phrase, interpretation, controls=host.controls)
    except ValueError as exc:
        raise Refusal(f"The performer could not shape the phrase: {exc}", code=EXIT_CHECK_FAILED) from None


async def _describe(ctx: _Context) -> HostDescription:
    host = await ctx.client.describe()
    if isinstance(host, HostRefusal):
        raise _start_refusal(ctx, f"{host.code}: {host.detail}")
    return host


async def _hello_of(ctx: _Context) -> Hello:
    request_id, line = encode_request("hello")
    started = time.monotonic()
    try:
        raw = await asyncio.to_thread(ctx.client.exchange, line)
    except OSError as exc:  # also TimeoutError: the client could not start the host or got no hello
        raise _start_refusal(ctx, str(exc)) from None
    seconds = time.monotonic() - started
    try:
        reply = decode_reply(raw, request_id)
    except ValueError as exc:
        raise Refusal(
            f"The host's hello breaks the protocol: {_safe(str(exc))}",
            "To fix: this is a worker defect, not a setting; report it with the worker's version.",
            code=EXIT_CHECK_FAILED,
        ) from None
    if not reply["ok"]:
        raise _start_refusal(ctx, f"{reply['error']}: {reply['detail']}")
    return Hello(reply, json.loads(raw), seconds)


def _print_hello(hello: Hello) -> None:
    reply = hello.reply
    low, high = reply["pitch_range"]
    mode = "exclusive" if reply["exclusive"] else "shared"
    _say(
        f"The host answered hello in {hello.seconds:.1f} s. Expect about {EXPECTED_HELLO_S} s on the first call after a "
        "start: the plug-in loads in about 10 s, then one warm-up render takes about 10 s more."
    )
    _say(f"  engine       {_safe(reply['engine'])} {_safe(reply['engine_version'])}")
    _say(f"  instrument   {_safe(reply['instrument'])}")
    _say(f"  output       {_safe(reply['output'])}, {mode} mode (the mode each phrase opens the device in), {reply['sample_rate']} Hz")
    _say(f"  pitch range  MIDI {low} to {high}; peak cap {reply['max_peak_dbfs']:g} dBFS; legato overlap {reply['legato_overlap_s']:g} s")
    _say(f"  setup hash   {reply['state_sha256'] or 'none (no state file and no parameters set)'}")
    _say(f"  controls     {len(reply['controls'])}:")
    for name in reply["controls"]:
        _say(f"    {_safe(name):<18}{_safe(reply['control_map'].get(name, '?'))}")


def _outcome(ctx: _Context, host: HostDescription, outcome: PlayOutcome) -> int:
    if outcome.status == "played":
        peak = outcome.peak_dbfs
        if peak is None:
            _say(f"Played {outcome.played_s:.1f} s. The engine reported no peak (an engine that does not render reports none).")
            return EXIT_OK
        if peak < SILENT_DBFS:
            _say(
                f"The render was silent: its peak was {peak:.1f} dBFS, below the silent threshold of {SILENT_DBFS:g} dBFS, so nothing audible was played."
            )
            _say(
                "To fix: run --controls to see whether the controller map does anything, and check instrument_path "
                f"and the parameters in {ctx.settings.host_config_path}."
            )
            return EXIT_CHECK_FAILED
        scaled = f"; scaled down to the cap of {host.max_peak_dbfs:g} dBFS" if outcome.peak_scaled else ""
        _say(f"Played {outcome.played_s:.1f} s; peak {peak:.1f} dBFS{scaled}; {outcome.control_events} control events.")
        return EXIT_OK
    said = f"{outcome.status}: {outcome.detail}"
    _say(f"Not played: {_safe(said)}")
    for line in ctx.log.shown():
        _say(line)
    for line in _advice(said, ctx.settings, exclusive=host.exclusive):
        _say(line)
    return EXIT_CHECK_FAILED


async def _play(ctx: _Context, host: HostDescription, phrase: Phrase, performance: Performance, what: str) -> int:
    names = ", ".join(curve.name for curve in performance.curves) or "none"
    dropped = f"; dropped, the host maps no such control: {', '.join(performance.dropped_controls)}" if performance.dropped_controls else ""
    _say(f"Playing {what}. Curves sent: {names}{dropped}.")
    return _outcome(ctx, host, await ctx.client.play(phrase, performance))


async def _do_hello(ctx: _Context) -> int:
    _print_hello(await _hello_of(ctx))
    return EXIT_OK


async def _do_contract(ctx: _Context) -> int:
    _say(VOLUME_REMINDER)
    _say("The contract's play check sounds one 0.2 s note; the other checks play nothing.")
    hello = await _hello_of(ctx)
    _print_hello(hello)
    failures = await asyncio.to_thread(run_contract, ctx.client)
    if failures:
        _say(f"Contract FAILED ({len(failures)}):")
        for failure in failures:
            _say(f"  {_safe(failure)}")
        for line in _advice(" ".join(failures), ctx.settings, exclusive=hello.reply["exclusive"]):
            _say(line)
        return EXIT_CHECK_FAILED
    _say("Contract passed: hello fields and bounds, health, unknown op, unknown request field, play (an unmapped curve, a pitch outside the range, one note), probe.")
    return EXIT_OK


async def _do_note(ctx: _Context) -> int:
    _say(VOLUME_REMINDER)
    host = await _describe(ctx)
    phrase, performance = _performed(ctx, host, NOTE_REQUEST)
    return await _play(ctx, host, phrase, performance, "one click, then one A4 quarter note at 60 bpm, with the default performance")


async def _do_twinkle(ctx: _Context) -> int:
    assert ctx.take is not None  # main builds it for this action
    _say(VOLUME_REMINDER)
    host = await _describe(ctx)
    phrase, performance = _performed(ctx, host, ctx.take.request)
    code = await _play(ctx, host, phrase, performance, ctx.take.label)
    if code == EXIT_OK:
        _say(
            f"Listen for G-B8: with legato, do the joined notes slur, and do the repeated notes ({ctx.take.pairs}) all sound? "
            f"If you want more slur, set legato_overlap_s to 0.02 and then 0.05 in {ctx.settings.host_config_path}, play it "
            "again, and report which you keep."
        )
    return code


def _has_effect(effect: dict[str, Any]) -> bool:
    return abs(effect["rms_db_delta"]) >= EFFECT_MIN_DB or abs(effect["centroid_hz_delta"]) >= EFFECT_MIN_HZ


async def _do_controls(ctx: _Context) -> int:
    host = await _describe(ctx)
    if not host.controls:
        _say("The host maps no controls, so there is nothing to probe (the performer's curves are all dropped).")
        return EXIT_OK
    _say("Probing each mapped control offline: nothing is played, and the real engine renders each control twice, so this can take a while.")
    effects = await ctx.client.probe()
    if isinstance(effects, HostRefusal):
        _say(f"The probe was refused: {effects.code}: {_safe(effects.detail)}")
        if effects.code == "unsupported":
            _say("This engine cannot render, so it cannot probe; only an engine that renders (the pedalboard engine) can.")
        return EXIT_CHECK_FAILED
    flagged: list[str] = []
    for name in host.controls:
        effect = effects.get(name)
        target = _safe(host.control_map.get(name, "?"))
        if effect is None:
            flagged.append(name)
            _say(f"  {_safe(name):<18}{target:<12}not probed: the host reported no effect for it  FLAGGED")
            continue
        verdict = "ok" if _has_effect(effect) else "NO EFFECT  FLAGGED"
        moved = f"  moves {_safe(effect['param_moved'])}" if effect["param_moved"] else ""
        _say(
            f"  {_safe(name):<18}{target:<12}{effect['rms_db_delta']:+8.2f} dB{effect['centroid_hz_delta']:+9.1f} Hz  {verdict}{moved}"
        )
        if verdict != "ok":
            flagged.append(name)
    if flagged:
        _say(
            f"FLAGGED: {', '.join(_safe(name) for name in flagged)} changed the sound by less than {EFFECT_MIN_DB:g} dB and "
            f"{EFFECT_MIN_HZ:g} Hz, or was not probed. To fix: check each one's cc or param in controls in {ctx.settings.host_config_path}."
        )
        return EXIT_CHECK_FAILED
    _say(f"All {len(host.controls)} mapped controls change the sound by at least {EFFECT_MIN_DB:g} dB or {EFFECT_MIN_HZ:g} Hz.")
    return EXIT_OK


def _parameters_problem(available: object) -> str | None:
    if type(available) is not list or len(available) > MAX_PARAMETERS:
        return f"it must be a list of at most {MAX_PARAMETERS} entries"
    for number, entry in enumerate(available, start=1):
        if type(entry) is not dict or type(entry.get("name")) is not str or type(entry.get("text")) is not str:
            return f"entry {number} must be an object with a text name and a text display string"
        value = entry.get("raw_value")
        if type(value) not in (int, float) or not math.isfinite(value):
            return f"entry {number} has no finite raw_value"
    return None


async def _do_parameters(ctx: _Context) -> int:
    hello = await _hello_of(ctx)
    available = hello.wire.get("parameters_available")
    if available is None:
        _say(
            f"This engine ({_safe(hello.reply['engine'])}) does not report parameters_available, so there is no list to show. "
            "Only the pedalboard engine reports the plug-in's parameters; for another engine, read them in the plug-in's own window."
        )
        return EXIT_CHECK_FAILED
    problem = _parameters_problem(available)
    if problem is not None:
        _say(f"The host's parameters_available is malformed: {problem}.")
        return EXIT_CHECK_FAILED
    _say(f"The plug-in's {len(available)} parameters (name, raw_value 0.0 to 1.0, display string), as the host read them at start-up:")
    for entry in available:
        _say(f"  {json.dumps(entry['name'])}: {entry['raw_value']!r}   {json.dumps(entry['text'])}")
    _say(f'To set one, add it to "parameters" in {ctx.settings.host_config_path}, for example {{"name": 0.8}} (at most 64 entries).')
    return EXIT_OK


async def _wait_until_playing(ctx: _Context, play: asyncio.Task[PlayOutcome]) -> bool:
    deadline = time.monotonic() + PLAYING_WAIT_S
    while not play.done() and time.monotonic() < deadline:
        request_id, line = encode_request("health")
        try:
            raw = await asyncio.to_thread(ctx.client.exchange, line)
            state = decode_reply(raw, request_id).get("state")
        except (OSError, ValueError):
            return False
        if state == "playing":
            return True
        await asyncio.sleep(PLAYING_POLL_S)
    return False


async def _stop_host(ctx: _Context) -> bool:
    """Send the line that makes the worker exit with code 4. True when the host stopped, as the line asks of it."""
    line = json.dumps({"v": BAD_VERSION, "id": uuid.uuid4().hex, "op": "health"}).encode("ascii") + b"\n"
    try:
        await asyncio.to_thread(ctx.client.exchange, line)
    except OSError:
        return True
    return False


async def _do_crash_test(ctx: _Context) -> int:
    _say(VOLUME_REMINDER)
    _say(
        "This starts the host, begins a phrase, and stops the host process this run started in mid-phrase (a request "
        f"line with protocol version {BAD_VERSION}, which makes the worker exit with code 4); never the vessel's host. Then "
        f"it plays one more phrase after the client restarts the host (about {EXPECTED_HELLO_S} s on the real host)."
    )
    host = await _describe(ctx)
    phrase, performance = _performed(ctx, host, twinkle_take("C", "60", None).request)
    play: asyncio.Task[PlayOutcome] = asyncio.create_task(ctx.client.play(phrase, performance))
    try:
        stopped = await _wait_until_playing(ctx, play) and await _stop_host(ctx)
        outcome = await play
    finally:
        if not play.done():
            play.cancel()
            await asyncio.gather(play, return_exceptions=True)
    if not stopped or outcome.status != "host_failed":
        _say(f"The crash was not observed (the phrase ended {outcome.status} before the host was stopped, or the host did not stop).")
        for line in ctx.log.shown(logging.INFO):
            _say(line)
        return EXIT_CHECK_FAILED
    _say(f"Crash observed: the client reported host_failed ({_safe(outcome.detail)}). Restarting the host and playing once more...")
    try:
        host = await _describe(ctx)
    except Refusal as refusal:
        return _report_refusal(Refusal(*refusal.lines, code=EXIT_CHECK_FAILED))
    phrase, performance = _performed(ctx, host, NOTE_REQUEST)
    code = _outcome(ctx, host, await ctx.client.play(phrase, performance))
    _say("What the client logged, the crash and the restart:")
    for line in ctx.log.shown(logging.INFO):
        _say(line)
    return code


_ACTIONS: dict[str, Callable[[_Context], Awaitable[int]]] = {
    "hello": _do_hello,
    "contract": _do_contract,
    "note": _do_note,
    "controls": _do_controls,
    "parameters": _do_parameters,
    "twinkle": _do_twinkle,
    "crash_test": _do_crash_test,
}


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    for flag, action in (
        ("--hello", "hello"), ("--contract", "contract"), ("--note", "note"), ("--controls", "controls"),
        ("--parameters", "parameters"), ("--crash-test", "crash_test"),
    ):
        group.add_argument(flag, dest="action", action="store_const", const=action, help=argparse.SUPPRESS)
    group.add_argument("--twinkle", nargs=2, metavar=("KEY", "BPM"), help=argparse.SUPPRESS)
    parser.add_argument("--intent", metavar="JSON", help=argparse.SUPPRESS)
    parser.add_argument("--system-yaml", type=Path, default=DEFAULT_SYSTEM_YAML, metavar="PATH", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.intent is not None and args.twinkle is None:
        parser.error("--intent goes with --twinkle KEY BPM")
    args.action = "twinkle" if args.twinkle is not None else args.action or "hello"
    return args


async def _run(action: str, settings: Settings, worker_script: str, log: _ClientLog, take: Take | None) -> int:
    client = MusicHostClient(
        python_path=settings.python_path, host_config_path=settings.host_config_path, worker_script=worker_script,
    )
    try:
        return await _ACTIONS[action](_Context(client, settings, log, take))
    except Refusal as refusal:
        return _report_refusal(refusal)
    finally:
        client.close()


def main(argv: Sequence[str] | None = None, *, worker_script: str = DEFAULT_WORKER_SCRIPT) -> int:
    """Run one action and return its exit code. ``worker_script`` is the worker the client starts: tests pass the double."""
    args = parse_args(argv)
    try:
        settings = load_settings(args.system_yaml)
        _preflight(settings)
        take = None
        if args.action == "twinkle":
            intent = read_intent(args.intent) if args.intent is not None else None
            take = twinkle_take(args.twinkle[0], args.twinkle[1], intent)
            _taken(take.request, (0, 127), settings, EXIT_CANNOT_START)  # a typo is refused before a 21 s start
    except Refusal as refusal:
        return _report_refusal(refusal)
    _say(f"Music host smoke: {args.action.replace('_', '-')}")
    _say(f"  system config {settings.system_yaml}")
    _say(f"  python        {settings.python_path}")
    _say(f"  host.json     {settings.host_config_path}")
    with _capture_client_log() as log:
        return asyncio.run(_run(args.action, settings, worker_script, log, take))


if __name__ == "__main__":
    sys.exit(main())
