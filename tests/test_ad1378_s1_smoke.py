"""AD-1378 S1 (#1935), H3: the hearing smoke (``scripts/hearing_smoke.py``) and the installer (``scripts/hearing-fetch.ps1``).

No hardware, no librosa, no network. The smoke runs a stand-in worker (``tests/fixtures/hearing_stub_worker.py``) as a real
subprocess through ``--python`` and ``DEFAULT_WORKER``, so what it launches, reads and prints is the real code path. Its self-test
is also fed the real worker's own ``--selftest`` lines, produced here with a perfect analysis in place of librosa's: that
crosses the worker-to-faculty seam (the worker's reply, the faculty's decoder, ``segment``, the verdict). The installer
runs as a real PowerShell process with a stub ``uv`` (Windows only)."""

from __future__ import annotations

import ast
import base64
import importlib.util
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SMOKE_PATH = ROOT / "scripts" / "hearing_smoke.py"
WORKER_PATH = ROOT / "scripts" / "hearing_worker.py"
INSTALLER_PATH = ROOT / "scripts" / "hearing-fetch.ps1"
STUB_PATH = Path(__file__).resolve().parent / "fixtures" / "hearing_stub_worker.py"
SELFTEST_NAMES = [
    "tone-g3", "tone-d4", "tone-a4", "tone-e5", "tone-a4-plus-7-cents", "tone-a4-minus-13-cents", "reattack-four-notes",
    "silence",
    # H3b (D-H3-3): the worker's two cases with the noise 45 dB below the tone, appended after the original eight
    "tone-a4-noise70", "reattack-four-notes-noise70",
]


def load_module(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # a dataclass looks its own module up by name
    spec.loader.exec_module(module)
    return module


smoke = load_module(SMOKE_PATH, "hearing_smoke_under_test")
worker = load_module(WORKER_PATH, "hearing_worker_under_smoke_test")


# ---- the stand-in worker and what the smoke makes of it ---------------------------------------------------------


@dataclass
class Outcome:
    code: int
    out: str
    err: str
    call: dict[str, Any] | None


def tree(root: Path) -> dict[str, bytes | None]:
    return {str(path.relative_to(root)): (path.read_bytes() if path.is_file() else None) for path in sorted(root.rglob("*"))}


def run_smoke(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, plan: dict[str, Any], *argv: str, profile: bool = True,
) -> Outcome:
    """``smoke.main`` in this process, running the stand-in as its worker, in a work folder that holds the profile (when
    ``profile``) and an empty ``clips`` folder. ``DEFAULT_PROFILE`` is that folder's, so no run can reach the real one."""
    work, stub = tmp_path / "work", tmp_path / "stub"
    (work / "clips").mkdir(parents=True, exist_ok=True)
    stub.mkdir(exist_ok=True)
    if profile:
        (work / "hearing.json").write_text("{}", encoding="utf-8")
    (stub / "plan.json").write_text(json.dumps({**plan, "record": str(stub / "call.json")}), encoding="utf-8")
    monkeypatch.chdir(work)
    monkeypatch.setenv("HEARING_STUB_PLAN", str(stub / "plan.json"))
    monkeypatch.setattr(smoke, "DEFAULT_PROFILE", work / "hearing.json")
    monkeypatch.setattr(smoke, "DEFAULT_WORKER", STUB_PATH)
    out, err = io.StringIO(), io.StringIO()
    code = smoke.main(["--python", sys.executable, *argv], out=out, err=err)
    recorded = stub / "call.json"
    return Outcome(code, out.getvalue(), err.getvalue(), json.loads(recorded.read_text("utf-8")) if recorded.exists() else None)


def endpoint(index: int, host_api: str, name: str, channels: int = 2, rate: float = 44100.0, selected: bool = False) -> str:
    return json.dumps({
        "index": index, "host_api": host_api, "name": name, "input_channels": channels, "default_rate": rate, "selected": selected,
    })


DEVICE = "Analog (3+4) (RME Babyface Pro)"
ENDPOINTS = [
    endpoint(0, "MME", "Microphone (BRIO)", 2, 48000.0),
    endpoint(2, "Windows WASAPI", DEVICE, 2, 44100.0, selected=True),
    endpoint(3, "Windows WASAPI", "Microphone (BRIO)", 2, 48000.0),
]


def reply_body(
    *, hz: float = 440.0, seconds: float = 3.0, level: float = -25.0, gate: float = -45.0, onsets: tuple[float, ...] = (0.0,),
) -> dict[str, Any]:
    frames = int(seconds * 44100 / 512)
    return worker.build_reply(
        f"{1:032x}",
        engine_version="test",
        analysis={
            "frame_length": 4096, "hop_length": 512, "sample_rate": 44100, "fmin_hz": 175.0, "fmax_hz": 1760.0,
            "refined_fraction": 1.0,
        },
        window={
            "captured_s": seconds, "ended_by": "max_seconds", "waited_s": 0.0, "noise_floor_dbfs": -70.0, "peak_dbfs": -10.0,
            "clipped": False, "overflows": 0, "gate_dbfs": gate,
        },
        f0_hz=[hz] * frames, voiced_p=[0.95] * frames, rms_dbfs=[level] * frames, onsets_s=list(onsets),
    )


def tone_case(
    name: str, reply: dict[str, Any], *, tone_min: float = -20.0, noise: float = -55.0, midi: int = 69, cents: float = 0.0,
) -> str:
    note = {"midi": midi, "cents": cents, "hz": 440.0, "start_s": 0.0, "dur_s": 3.0}
    truth = {"kind": "tone", "notes": [note], "tone_dbfs": -25.0, "tone_min_dbfs": tone_min, "noise_dbfs": noise}
    return json.dumps({"case": name, "truth": truth, "reply": reply})


CLIP_PLAN = {"--clip": {"stdout": [json.dumps(reply_body())]}}
DEVICES_PLAN = {"--devices": {"stdout": ENDPOINTS}}
LEVEL_LINES = [
    json.dumps({"line": "level", "t_s": 0.5, "block_rms_dbfs": [-30.0, -70.0]}),
    json.dumps({"line": "level", "t_s": 1.0, "block_rms_dbfs": [-61.5, -70.2]}),
    json.dumps({
        "line": "summary", "channel": 1, "channels_open": 2, "sample_rate": 44100, "exclusive": False, "seconds": 1.0,
        "noise_floor_dbfs": -61.5, "loudest_dbfs": -30.0, "suggested_gate_dbfs": -46.5, "overflows": 0,
    }),
]
LEVEL_PLAN = {"--level": {"stdout": LEVEL_LINES}}


class OracleAnalysis:
    """What a perfect tracker would say about each self-test case, read off its ground truth in the worker's own case order.
    ``change(name, result)`` may then spoil one case. H3b: a sequence's notes fade by the worker's own decay and are struck
    again at their onsets, as the real cases are, because an onset splits a repeated note only across a rise in level."""

    def __init__(self, change: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None) -> None:
        self.cases = [(case.name, case.truth) for case in worker.selftest_cases()]
        self.change = change
        self.calls = 0

    def analyse(self, samples: Any, sample_rate: int, fmin_hz: float, fmax_hz: float) -> dict[str, Any]:
        name, truth = self.cases[self.calls]
        self.calls += 1
        _, hop = worker.frame_params(sample_rate)
        count = 1 + len(samples) // hop
        times = np.arange(count) * hop / sample_rate
        f0, voiced = np.full(count, np.nan), np.zeros(count)
        rms = np.full(count, -200.0 if truth["kind"] == "silence" else truth["noise_dbfs"])
        for note in truth["notes"]:
            inside = (times >= note["start_s"]) & (times < note["start_s"] + note["dur_s"])
            f0[inside], voiced[inside], rms[inside] = note["hz"], 0.95, -28.0
            if truth["kind"] == "sequence":
                rms[inside] = -28.0 - worker.SELFTEST_NOTE_DECAY_DB * (times[inside] - note["start_s"]) / note["dur_s"]
        result = {
            "engine_version": "oracle",
            "analysis": {
                "frame_length": 4096, "hop_length": hop, "sample_rate": sample_rate, "fmin_hz": fmin_hz, "fmax_hz": fmax_hz,
                "refined_fraction": 1.0,
            },
            "levels": {"peak_dbfs": -20.0, "noise_floor_dbfs": truth["noise_dbfs"], "clipped": False},
            "f0_hz": f0.tolist(), "voiced_p": voiced.tolist(), "rms_dbfs": rms.tolist(),
            "onsets_s": [note["start_s"] for note in truth["notes"]] if truth["kind"] == "sequence" else [],
        }
        return result if self.change is None else self.change(name, result)


def workers_selftest_lines(analysis: Any, *extra: str) -> list[str]:
    """The real worker's ``--selftest`` output, with ``analysis`` in place of librosa."""
    stdout = io.BytesIO()

    def unexpected(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the self-test opens no device")

    code = worker.main(
        ["--selftest", *extra], stdin=io.BytesIO(b""), stdout=stdout, log=io.StringIO(), analysis_loader=lambda: analysis,
        capture_loader=unexpected, devices_loader=unexpected, meter_loader=unexpected, clip_writer=unexpected,
    )
    assert code == 0
    return [line.decode("ascii") for line in stdout.getvalue().splitlines()]


@pytest.fixture(scope="module")
def perfect_lines() -> list[str]:
    return workers_selftest_lines(OracleAnalysis())


def row(outcome: Outcome, name: str) -> str:
    rows = [line for line in outcome.out.splitlines() if line.startswith(f"{name} ")]
    assert len(rows) == 1, outcome.out
    return rows[0]


def cells(outcome: Outcome, name: str) -> tuple[str, str]:
    """A case's G-H1 and G-H2 results (PASS, FAIL or n/a) from its row of the table."""
    _, pitch, notes, _ = row(outcome, name).split(maxsplit=3)
    return pitch, notes


# ---- --devices --------------------------------------------------------------------------------------------------


def test_devices_prints_each_endpoint_and_the_one_the_profile_selects(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, DEVICES_PLAN, "--devices")
    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.call == {"argv": ["--devices", "--profile", str(tmp_path / "work" / "hearing.json")], "isolated": True}
    lines = outcome.out.splitlines()
    assert sum("<- the profile's input" in line for line in lines) == 1
    assert [line for line in lines if "<- the profile's input" in line][0].split()[:2] == ["2", "Windows"]
    assert f"the profile resolves to endpoint 2: Windows WASAPI, 2 input channels, 44100 Hz: {DEVICE}" in lines


def test_devices_without_a_profile_lists_the_endpoints_and_selects_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    unselected = {"--devices": {"stdout": [endpoint(2, "Windows WASAPI", DEVICE), endpoint(0, "MME", "Microphone (BRIO)")]}}
    outcome = run_smoke(tmp_path, monkeypatch, unselected, "--devices", profile=False)
    assert outcome.code == 0 and "nothing is selected" in outcome.out and "hearing.example.json" in outcome.out
    assert outcome.call is not None and outcome.call["argv"] == ["--devices"], "no profile file: none is passed"


def test_devices_refuses_a_profile_that_selects_no_listed_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = {"--devices": {"stdout": [endpoint(2, "Windows WASAPI", DEVICE)]}}
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--devices")
    assert outcome.code == 1 and DEVICE in outcome.out and "does not select any of these endpoints" in outcome.out


def test_devices_with_no_capture_endpoint_at_all_is_a_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, {"--devices": {"stdout": []}}, "--devices")
    assert outcome.code == 1 and "no capture endpoint was reported" in outcome.out


def test_devices_relays_the_workers_profile_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    line = "hearing.json: input.channel: must be a whole number from 1 to 64"
    outcome = run_smoke(tmp_path, monkeypatch, {"--devices": {"stderr": [line], "exit": 2}}, "--devices")
    assert outcome.code == 2 and outcome.out == ""
    assert outcome.err == f"error: the worker's --devices exited 2: {line}\n"


def test_devices_names_a_profile_the_caller_gave_that_does_not_exist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, DEVICES_PLAN, "--devices", "--profile", str(tmp_path / "nowhere.json"), profile=False)
    assert outcome.code == 2 and "there is no profile at" in outcome.err and "nowhere.json" in outcome.err and outcome.call is None


@pytest.mark.parametrize("garbage", ["not json", "[1, 2]", json.dumps({"index": "2"}), json.dumps({"index": 2, "host_api": "x"})])
def test_devices_refuses_a_line_it_cannot_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, garbage: str) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, {"--devices": {"stdout": [garbage]}}, "--devices")
    assert outcome.code == 2 and outcome.out == "" and "cannot read" in outcome.err


# ---- the refusals every mode shares ----------------------------------------------------------------------------


MODES = [
    ("--devices",), ("--selftest",), ("--clip", "a.wav"), ("--level", "--seconds", "5"),
    ("--capture-clip", "clips/a.wav", "--seconds", "5"),
]


@pytest.mark.parametrize("mode", MODES)
def test_a_missing_python_or_worker_is_refused_before_anything_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: tuple[str, ...]) -> None:
    missing_python = tmp_path / "venv" / "Scripts" / "python.exe"
    # the helper already passed --python once: argparse keeps the last of a repeated option
    outcome = run_smoke(tmp_path, monkeypatch, {}, *mode, "--python", str(missing_python))
    assert outcome.code == 2 and str(missing_python) in outcome.err and outcome.out == "" and outcome.call is None, mode
    missing_worker = tmp_path / "no_worker.py"
    monkeypatch.setattr(smoke, "DEFAULT_WORKER", missing_worker)
    out, err = io.StringIO(), io.StringIO()
    assert smoke.main(["--python", sys.executable, *mode], out=out, err=err) == 2, mode
    assert out.getvalue() == "" and str(missing_worker) in err.getvalue() and "worker script" in err.getvalue()


@pytest.mark.parametrize("mode", [("--clip", "a.wav"), ("--level", "--seconds", "5"), ("--capture-clip", "clips/a.wav", "--seconds", "5")])
def test_a_mode_that_needs_the_profile_refuses_when_there_is_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: tuple[str, ...]) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, {}, *mode, profile=False)
    assert outcome.code == 2 and outcome.call is None
    assert f"there is no profile at {tmp_path / 'work' / 'hearing.json'}; copy" in outcome.err and "hearing.example.json" in outcome.err


def test_the_default_python_and_worker_are_used_when_none_is_given(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(smoke, "DEFAULT_PYTHON", tmp_path / "default" / "python.exe")
    out, err = io.StringIO(), io.StringIO()
    assert smoke.main(["--devices"], out=out, err=err) == 2 and str(tmp_path / "default" / "python.exe") in err.getvalue()
    monkeypatch.setattr(smoke, "DEFAULT_WORKER", tmp_path / "default_worker.py")
    err = io.StringIO()
    assert smoke.main(["--devices", "--python", sys.executable], out=out, err=err) == 2
    assert str(tmp_path / "default_worker.py") in err.getvalue()


def test_a_worker_that_cannot_start_or_never_ends_is_a_smoke_error() -> None:
    with pytest.raises(smoke.SmokeError, match="cannot start"):
        smoke.launch([str(Path("no") / "such" / "python.exe"), "x"], 30.0)
    with pytest.raises(smoke.SmokeError, match="did not finish within 0.5 s"):
        smoke.launch([sys.executable, "-c", "import time; time.sleep(120)"], 0.5)
    run = smoke.launch([sys.executable, "-c", "import sys; print('a'); print('b', file=sys.stderr); sys.exit(7)"], 120.0)
    assert (run.code, run.lines, run.notes) == (7, ["a"], ["b"])


@pytest.mark.parametrize("argv", [[], ["--devices", "--selftest"], ["--level"], ["--level", "--seconds", "0.5"], ["--level", "--seconds", "61"],
                                  ["--capture-clip", "x.wav"], ["--selftest", "--seconds", "5"], ["--seconds", "5"]])
def test_usage_errors_exit_2(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as usage:
        smoke.parse_args(argv)
    assert usage.value.code == 2


# ---- --selftest: the worker's reply, the faculty's decoder, segment, the verdict ---------------------------------


def test_the_workers_own_selftest_lines_pass_through_the_faculty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, perfect_lines: list[str],
) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, {"--selftest": {"stdout": perfect_lines}}, "--selftest")
    assert (outcome.code, outcome.err) == (0, ""), outcome.out
    assert outcome.call == {"argv": ["--selftest"], "isolated": True}, "no --profile unless the caller named one"
    for name in [*SELFTEST_NAMES[:7], *SELFTEST_NAMES[8:]]:  # every case with notes; silence is the eighth
        assert cells(outcome, name) == ("PASS", "PASS"), row(outcome, name)
    assert cells(outcome, "silence") == ("n/a", "PASS"), "no note to name"
    assert "FAIL" not in outcome.out
    assert outcome.out.splitlines()[-3:] == [
        # H3b: ten cases, nine of them with notes (the two -70 dBFS cases are new)
        "G-H1 PASS: 9 of 9 cases with notes have every note named right and within 2 cents (no octave error)",
        "G-H2 PASS: 10 of 10 cases have as many notes as were played, each re-attack within 25 ms",
        "self-test PASS",
    ]
    assert "tone -25.0 dBFS at its quietest, noise -55.0 dBFS, gate -45.0 dBFS" in row(outcome, "tone-a4")
    assert "A4 +7.0 cents (truth +7.0, error +0.0)" in row(outcome, "tone-a4-plus-7-cents")
    sequence = [line for line in outcome.out.splitlines() if line.strip().startswith("note ")]
    assert len(sequence) == 8, "the sequence at -55 dBFS and at -70 dBFS"  # H3b: the second sequence case is new
    for first in (0, 4):
        assert "(truth 0.300" in sequence[first] and "voicing" in sequence[first] and "energy" in sequence[first + 1]
    assert "no note heard" in row(outcome, "silence")


def spoiled(case: str, change: Callable[[dict[str, Any]], None]) -> Callable[[str, dict[str, Any]], dict[str, Any]]:
    def spoil(name: str, result: dict[str, Any]) -> dict[str, Any]:
        if name == case:
            change(result)
        return result

    return spoil


def mute(result: dict[str, Any], first: float, last: float) -> None:
    hop = result["analysis"]["hop_length"] / result["analysis"]["sample_rate"]
    for index in range(len(result["f0_hz"])):
        if first <= index * hop < last:
            result["voiced_p"][index], result["f0_hz"][index] = 0.0, None


def drop_note(result: dict[str, Any]) -> None:
    mute(result, 1.0, 1.7)


def split_note(result: dict[str, Any]) -> None:
    mute(result, 1.9, 1.95)


def late_note(result: dict[str, Any]) -> None:
    mute(result, 1.0, 1.04)
    # H3b: an onset times a note's start, so a tracker that is late must be late with its onset too (a perfect onset at
    # 1.0 s would start the note on time, up to START_REACH_S before the first stable frame)
    result["onsets_s"] = [0.3, 1.04, 1.7, 2.4]


def an_octave_up(result: dict[str, Any]) -> None:
    result["f0_hz"] = [None if hz is None else hz * 2 for hz in result["f0_hz"]]


def ten_cents_sharp(result: dict[str, Any]) -> None:
    result["f0_hz"] = [None if hz is None else hz * 2 ** (10 / 1200) for hz in result["f0_hz"]]


def a_semitone_up(result: dict[str, Any]) -> None:
    result["f0_hz"] = [None if hz is None else hz * 2 ** (1 / 12) for hz in result["f0_hz"]]


def a_phantom_note(result: dict[str, Any]) -> None:
    for index in range(50, 90):
        result["f0_hz"][index], result["voiced_p"][index], result["rms_dbfs"][index] = 440.0, 0.95, -28.0


@pytest.mark.parametrize(
    ("case", "spoil", "complaint", "pitch", "notes"),
    [
        ("tone-a4", an_octave_up, "heard A5 for MIDI 69 (an octave error)", "FAIL", "PASS"),
        ("tone-a4-plus-7-cents", ten_cents_sharp, "pitch is +10.0 cents out; the limit is 2", "FAIL", "PASS"),
        ("tone-d4", a_semitone_up, "heard D#4 for MIDI 62", "FAIL", "PASS"),
        ("reattack-four-notes", drop_note, "heard 3 notes, expected 4", "PASS", "FAIL"),
        ("reattack-four-notes", split_note, "heard 5 notes, expected 4", "PASS", "FAIL"),
        ("reattack-four-notes", late_note, "note 2: onset is +40 ms out; the limit is 25", "PASS", "FAIL"),
        ("silence", a_phantom_note, "heard 1 notes, expected 0", "n/a", "FAIL"),
    ],
)
def test_selftest_fails_what_the_faculty_hears_wrongly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, spoil: Callable[[dict[str, Any]], None], complaint: str,
    pitch: str, notes: str,
) -> None:
    lines = workers_selftest_lines(OracleAnalysis(spoiled(case, spoil)))
    outcome = run_smoke(tmp_path, monkeypatch, {"--selftest": {"stdout": lines}}, "--selftest")
    assert outcome.code == 1, "one wrong case fails the run"
    assert cells(outcome, case) == (pitch, notes) and complaint in row(outcome, case), row(outcome, case)
    assert [name for name in SELFTEST_NAMES if "FAIL" not in cells(outcome, name)] == [name for name in SELFTEST_NAMES if name != case]
    summary = outcome.out.splitlines()[-3:]
    assert summary[-1] == "self-test FAIL"
    assert (summary[0].startswith("G-H1 FAIL: 8 of 9 ") if pitch == "FAIL" else summary[1].startswith("G-H2 FAIL: 9 of 10 ")), summary


def test_selftest_segments_with_the_replys_own_gate_never_a_constant(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    too_quiet = tone_case("tone-a4", reply_body(gate=-30.0, level=-35.0), tone_min=-20.0, noise=-55.0)
    outcome = run_smoke(tmp_path, monkeypatch, {"--selftest": {"stdout": [too_quiet]}}, "--selftest")
    assert outcome.code == 1 and "heard 0 notes, expected 1" in row(outcome, "tone-a4"), "a constant -45 would pass these frames"
    assert cells(outcome, "tone-a4") == ("FAIL", "FAIL") and "gate -30.0 dBFS" in row(outcome, "tone-a4")
    quiet_room = tone_case("tone-a4", reply_body(gate=-60.0, level=-50.0), tone_min=-20.0, noise=-70.0)
    outcome = run_smoke(tmp_path, monkeypatch, {"--selftest": {"stdout": [quiet_room]}}, "--selftest")
    assert outcome.code == 0 and cells(outcome, "tone-a4") == ("PASS", "PASS"), "a constant -45 would find these frames unstable"
    assert "gate -60.0 dBFS" in row(outcome, "tone-a4")


def test_selftest_lists_the_notes_a_failing_case_heard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lines = workers_selftest_lines(OracleAnalysis(spoiled("reattack-four-notes", split_note)))
    outcome = run_smoke(tmp_path, monkeypatch, {"--selftest": {"stdout": lines}}, "--selftest")
    printed = outcome.out.splitlines()
    block = printed[printed.index(row(outcome, "reattack-four-notes")) + 1:]  # H3b: the -70 dBFS sequence prints notes too
    listed = [line.strip() for line in block[:5]]
    assert block[5].startswith("silence "), "five notes, then the next case's row"
    # H3b: the oracle's onset at 0.3 s times the first note, so it starts there and not at its first stable frame (0.302 s)
    assert all(line.startswith("note ") for line in listed) and listed[0].startswith("note 1: A4 +0.0 cents, starts 0.300 s, ")
    assert all("s long" in line for line in listed)


@pytest.mark.parametrize(
    ("tone_min", "noise", "complaint"),
    [(-50.0, -70.0, "the tone (-50.0 dBFS at its quietest) is not above the gate (-45.0)"),
     (-20.0, -40.0, "the noise (-40.0 dBFS) is not below the gate (-45.0)")],
)
def test_selftest_fails_a_case_whose_levels_are_on_the_wrong_side_of_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tone_min: float, noise: float, complaint: str,
) -> None:
    line = tone_case("tone-a4", reply_body(), tone_min=tone_min, noise=noise)
    outcome = run_smoke(tmp_path, monkeypatch, {"--selftest": {"stdout": [line]}}, "--selftest")
    assert outcome.code == 1 and cells(outcome, "tone-a4") == ("FAIL", "FAIL") and complaint in row(outcome, "tone-a4")


def test_selftest_fails_a_reply_the_faculty_refuses_and_a_case_the_worker_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    no_gate = reply_body()
    del no_gate["window"]["gate_dbfs"]
    out_of_range = reply_body(gate=-5.0)
    refused = worker.build_refusal(f"{1:032x}", "analysis_failed", "RuntimeError: boom")
    lines = [tone_case("no-gate", no_gate), tone_case("gate-out-of-range", out_of_range), tone_case("refused", refused)]
    outcome = run_smoke(tmp_path, monkeypatch, {"--selftest": {"stdout": lines}}, "--selftest")
    assert outcome.code == 1
    assert "the faculty's decoder refused the worker's reply" in row(outcome, "no-gate") and "gate_dbfs" in row(outcome, "no-gate")
    assert "the faculty's decoder refused the worker's reply" in row(outcome, "gate-out-of-range")
    assert "the worker refused the case: analysis_failed: RuntimeError: boom" in row(outcome, "refused")
    assert all(cells(outcome, name) == ("FAIL", "FAIL") for name in ("no-gate", "gate-out-of-range", "refused"))


@pytest.mark.parametrize(
    "stdout",
    [[], ["not json"], [json.dumps({"case": "x"})], [json.dumps({"case": 1, "truth": {}, "reply": {}})],
     [json.dumps({"case": "x", "truth": {"kind": "tone"}, "reply": {}})],
     [json.dumps({"case": "x", "truth": {"kind": "tone", "notes": [{"midi": "69"}]}, "reply": {}})]],
)
def test_selftest_output_it_cannot_read_is_exit_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stdout: list[str]) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, {"--selftest": {"stdout": stdout}}, "--selftest")
    assert outcome.code == 2 and outcome.err.startswith("error: the worker's --selftest ") and "PASS" not in outcome.out


def test_selftest_passes_the_profile_only_when_the_caller_names_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, perfect_lines: list[str]) -> None:
    plan = {"--selftest": {"stdout": perfect_lines}}
    named = tmp_path / "work" / "mine.json"
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--selftest", "--profile", str(named), profile=True)
    assert outcome.code == 2 and "there is no profile at" in outcome.err, "a named profile that is missing is refused"
    named.write_text("{}", encoding="utf-8")
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--selftest", "--profile", str(named))
    assert outcome.code == 0 and outcome.call is not None and outcome.call["argv"] == ["--selftest", "--profile", str(named)]
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--selftest")
    assert outcome.call is not None and outcome.call["argv"] == ["--selftest"], "hearing.json exists but was not named"


def test_selftest_relays_a_worker_that_exits_non_zero(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = {"--selftest": {"stderr": ["AD-1378: cannot start; the self-test packages did not load: ModuleNotFoundError: x"], "exit": 2}}
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--selftest")
    assert outcome.code == 2 and "exited 2: AD-1378: cannot start" in outcome.err


# ---- --clip -----------------------------------------------------------------------------------------------------


def test_clip_prints_the_window_and_the_notes_the_worker_measured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, CLIP_PLAN, "--clip", "open-a.wav")
    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.call == {"argv": ["--clip", "open-a.wav", "--profile", str(tmp_path / "work" / "hearing.json")], "isolated": True}
    assert "clip: open-a.wav" in outcome.out
    assert "3.00 s captured" in outcome.out and "gate -45.0 dBFS" in outcome.out and "not clipped" in outcome.out
    assert "phrase 1: 0.00 s to " in outcome.out
    notes = [line for line in outcome.out.splitlines() if line.startswith("  A4 ")]
    assert len(notes) == 1 and "+0.0 cents" in notes[0] and "440.00 Hz" in notes[0] and "level  -25.0 dBFS" in notes[0]


def test_clip_segments_with_the_replys_own_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = {"--clip": {"stdout": [json.dumps(reply_body(gate=-30.0, level=-35.0))]}}
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--clip", "a.wav")
    assert outcome.code == 0 and "no phrase heard." in outcome.out and "gate -30.0 dBFS" in outcome.out


def test_clip_prints_the_workers_refusal_and_exits_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    refusal = worker.build_refusal("a" * 32, "device_unavailable", "the clip 'a.wav' was not found")
    outcome = run_smoke(tmp_path, monkeypatch, {"--clip": {"stdout": [json.dumps(refusal)]}}, "--clip", "a.wav")
    assert outcome.code == 1 and "the worker refused the clip: device_unavailable: the clip 'a.wav' was not found" in outcome.out


@pytest.mark.parametrize(
    "plan",
    [{"--clip": {"stdout": []}}, {"--clip": {"stdout": ["not json"]}}, {"--clip": {"stdout": [json.dumps(reply_body())] * 2}},
     {"--clip": {"stdout": [json.dumps({**reply_body(), "v": 2})]}}],
)
def test_clip_output_it_cannot_read_is_exit_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, plan: dict[str, Any]) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--clip", "a.wav")
    assert outcome.code == 2 and outcome.err.startswith("error: ")


def test_clip_relays_the_workers_profile_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = {"--clip": {"stderr": ["hearing.json: pitch.fmax_hz: must be above fmin_hz"], "exit": 2}}
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--clip", "a.wav")
    assert outcome.code == 2 and outcome.err == "error: the worker's --clip exited 2: hearing.json: pitch.fmax_hz: must be above fmin_hz\n"


# ---- --level and --capture-clip: stubs only, never a device -----------------------------------------------------


def test_level_prints_live_rows_then_the_noise_floor_and_the_suggested_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, LEVEL_PLAN, "--level", "--seconds", "10")
    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.call == {"argv": ["--level", "--seconds", "10", "--profile", str(tmp_path / "work" / "hearing.json")], "isolated": True}
    lines = outcome.out.splitlines()
    rows = [line for line in lines if line.endswith("dBFS") and " s  ch1" in line]
    assert rows == ["   0.5 s  ch1   -30.0  ch2   -70.0 dBFS", "   1.0 s  ch1   -61.5  ch2   -70.2 dBFS"]
    assert "noise floor of channel 1: -61.5 dBFS (its 10th percentile); loudest block -30.0 dBFS" in lines
    assert any(line.startswith("suggested gate.sound_dbfs: -46.5 (the noise floor plus 15 dB") for line in lines)
    assert "channel 1 is the profile's." in outcome.out and "note:" not in outcome.out


def test_level_says_when_the_input_never_fell_quiet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    summary = json.loads(LEVEL_LINES[-1])
    summary.update(noise_floor_dbfs=-32.0, loudest_dbfs=-28.0, suggested_gate_dbfs=-17.0, overflows=3)
    plan = {"--level": {"stdout": [LEVEL_LINES[0], json.dumps(summary)]}}
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--level", "--seconds", "10")
    assert outcome.code == 0 and "the loudest block is only 4.0 dB above the floor" in outcome.out
    assert "3 capture blocks overflowed" in outcome.out


@pytest.mark.parametrize(
    "stdout",
    [LEVEL_LINES[:2], ["not json"], [json.dumps({"line": "level", "t_s": "x", "block_rms_dbfs": []})],
     [json.dumps({"line": "summary", "channel": 1})]],
)
def test_level_output_it_cannot_read_or_that_ends_without_its_summary_is_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stdout: list[str],
) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, {"--level": {"stdout": stdout}}, "--level", "--seconds", "10")
    assert outcome.code == 2 and outcome.err.startswith("error: the worker's --level ")


def test_level_relays_a_refused_device(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = {"--level": {"stderr": ["AD-1378: --level failed: device_busy: the input could not be opened"], "exit": 2}}
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--level", "--seconds", "10")
    assert outcome.code == 2 and "exited 2: AD-1378: --level failed: device_busy" in outcome.err


def test_capture_clip_asks_the_worker_and_the_smoke_writes_nothing_itself(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "work").mkdir()
    before = tree(tmp_path / "work")
    destination = str(Path("clips") / "open-a.wav")
    outcome = run_smoke(tmp_path, monkeypatch, {"--capture-clip": {}}, "--capture-clip", destination, "--seconds", "8")
    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.call is not None and outcome.call["argv"] == [
        "--capture-clip", destination, "--seconds", "8", "--profile", str(tmp_path / "work" / "hearing.json"),
    ]
    assert f"recorded {destination}" in outcome.out
    assert tree(tmp_path / "work") == {**before, "hearing.json": b"{}", "clips": None}, "the stand-in wrote no clip, so nothing appeared"


def test_the_only_file_a_run_adds_is_the_clip_the_worker_writes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    outcome = run_smoke(tmp_path, monkeypatch, {"--capture-clip": {"write": True}}, "--capture-clip", "clips/open-a.wav", "--seconds", "8")
    assert outcome.code == 0
    assert tree(tmp_path / "work") == {"hearing.json": b"{}", "clips": None, str(Path("clips") / "open-a.wav"): b"RIFF"}


def test_a_refused_recording_is_relayed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = {"--capture-clip": {"stderr": ["AD-1378: --capture-clip refused: x.wav is not a file under tools/hearing/clips"], "exit": 2}}
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--capture-clip", "x.wav", "--seconds", "8")
    assert outcome.code == 2 and "--capture-clip refused" in outcome.err


@pytest.mark.parametrize("mode", [("--devices",), ("--clip", "a.wav"), ("--level", "--seconds", "5")])
def test_the_read_only_modes_write_no_file_and_use_no_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: tuple[str, ...], perfect_lines: list[str],
) -> None:
    def no_network(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the smoke makes no network connection")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    plan = {**DEVICES_PLAN, **CLIP_PLAN, **LEVEL_PLAN, "--selftest": {"stdout": perfect_lines}}
    (tmp_path / "work" / "clips").mkdir(parents=True)
    (tmp_path / "work" / "hearing.json").write_text("{}", encoding="utf-8")
    before = tree(tmp_path / "work")
    outcome = run_smoke(tmp_path, monkeypatch, plan, *mode)
    assert outcome.code == 0 and tree(tmp_path / "work") == before
    outcome = run_smoke(tmp_path, monkeypatch, plan, "--selftest")
    assert outcome.code == 0 and tree(tmp_path / "work") == before


def _import_names(node: ast.stmt) -> set[str]:
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}
    return {node.module or ""} if isinstance(node, ast.ImportFrom) else set()


_FUNCTION_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
_FORBIDDEN_ROOTS = {
    "socket", "urllib", "http", "ssl", "asyncio", "sounddevice", "numpy", "librosa", "soundfile", "importlib",
}
_DYNAMIC_IMPORT_NAMES = {"__import__", "exec", "eval"}


def _own_imports(node: ast.AST) -> list[ast.stmt]:
    """The imports that run with ``node`` itself: every child except the bodies of functions and lambdas.

    It names no statement field, so any block, class body, ``match`` case or later statement kind is covered."""
    found: list[ast.stmt] = []
    for child in ast.iter_child_nodes(node):
        if isinstance(child, _FUNCTION_SCOPES):
            continue
        if isinstance(child, (ast.Import, ast.ImportFrom)):
            found.append(child)
        found += _own_imports(child)
    return found


def _check_smoke_imports(source: str) -> None:
    tree = ast.parse(source)
    loaded = _own_imports(tree)
    roots = {name.split(".")[0] for node in loaded for name in _import_names(node)}
    assert {"json", "subprocess", "probos"} <= roots, "the checker must see the module's own imports"
    assert roots <= sys.stdlib_module_names | {"probos"}, f"not stdlib or probos: {sorted(roots - sys.stdlib_module_names)}"
    assert not roots & _FORBIDDEN_ROOTS, f"a forbidden module loads with the script: {sorted(roots & _FORBIDDEN_ROOTS)}"
    faculty = {name for node in loaded for name in _import_names(node) if name.startswith("probos")}
    assert faculty == {"probos.audio.hearing.features", "probos.audio.hearing.protocol"}, "the faculty's pure modules only"
    dynamic = sorted({n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id in _DYNAMIC_IMPORT_NAMES})
    assert not dynamic, f"a dynamic import: {dynamic}"
    # R58: the one exception is the --listen runner, which imports asyncio and the listener inside its own body.
    # A list, one entry per function that imports: a function's name does not identify it.
    functions = [
        (function.name, function.lineno, frozenset(name for node in _own_imports(function) for name in _import_names(node)))
        for function in ast.walk(tree)
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    importing = [entry for entry in functions if entry[2]]
    assert [(name, names) for name, _, names in importing] == [
        ("show_listen", frozenset({"asyncio", "probos.audio.hearing.listener"}))
    ], f"function imports: {importing}"


def test_the_smoke_imports_no_audio_network_or_vessel_package() -> None:
    _check_smoke_imports(SMOKE_PATH.read_text(encoding="utf-8"))


SYNTHETIC_HEAD = """import json
import subprocess
from probos.audio.hearing.features import extract
from probos.audio.hearing.protocol import decode
"""
SYNTHETIC_LISTEN = """

def show_listen():
    import asyncio
    from probos.audio.hearing.listener import run
"""
SYNTHETIC_ASYNCIO = "    import asyncio\n"
IMPORT_ESCAPES = [
    pytest.param(SYNTHETIC_HEAD + "import socket\n" + SYNTHETIC_LISTEN, "forbidden module", id="forbidden-module-level"),
    pytest.param(SYNTHETIC_HEAD + "if json:\n    import asyncio\n" + SYNTHETIC_LISTEN, "forbidden module", id="in-a-block"),
    pytest.param(SYNTHETIC_HEAD + "class C:\n    import asyncio\n" + SYNTHETIC_LISTEN, "forbidden module", id="in-a-class"),
    pytest.param(SYNTHETIC_HEAD + "with open('x'):\n    import asyncio\n" + SYNTHETIC_LISTEN, "forbidden module", id="in-a-with"),
    pytest.param(SYNTHETIC_HEAD + "while 0:\n    import asyncio\n" + SYNTHETIC_LISTEN, "forbidden module", id="in-a-while"),
    pytest.param(
        SYNTHETIC_HEAD + "match json:\n    case _:\n        import asyncio\n" + SYNTHETIC_LISTEN, "forbidden module", id="in-a-match-case",
    ),
    pytest.param(SYNTHETIC_HEAD + "import importlib\n" + SYNTHETIC_LISTEN, "forbidden module", id="importlib"),
    pytest.param(
        SYNTHETIC_HEAD + "from probos.audio.hearing.listener import run\n" + SYNTHETIC_LISTEN, "faculty", id="module-level-listener",
    ),
    pytest.param(SYNTHETIC_HEAD + "def show_listen():\n" + SYNTHETIC_ASYNCIO, "function imports", id="missing-nested-import"),
    pytest.param(
        SYNTHETIC_HEAD + SYNTHETIC_LISTEN + "    import json\n", "function imports", id="extra-nested-import",
    ),
    pytest.param(
        SYNTHETIC_HEAD + SYNTHETIC_LISTEN + "    import socket\n", "function imports", id="forbidden-nested-import",
    ),
    pytest.param(
        SYNTHETIC_HEAD + SYNTHETIC_LISTEN + "\n\ndef show_listen():\n    import json\n", "function imports", id="same-name-hides-an-import",
    ),
    pytest.param(
        SYNTHETIC_HEAD + SYNTHETIC_LISTEN + "    import socket\n" + SYNTHETIC_LISTEN, "function imports", id="same-name-decoy-hides-an-import",
    ),
    pytest.param(
        SYNTHETIC_HEAD + SYNTHETIC_LISTEN + "    def inner():\n        import json\n", "function imports", id="nested-function-imports",
    ),
    pytest.param(
        SYNTHETIC_HEAD + SYNTHETIC_LISTEN + "\n\ndef main():\n    import asyncio\n", "function imports", id="asyncio-in-main",
    ),
    pytest.param(SYNTHETIC_HEAD + SYNTHETIC_LISTEN + '\n__import__("asyncio")\n', "dynamic import", id="dunder-import"),
    pytest.param(SYNTHETIC_HEAD + SYNTHETIC_LISTEN + '\nexec("import asyncio")\n', "dynamic import", id="exec"),
    pytest.param(SYNTHETIC_HEAD + SYNTHETIC_LISTEN + '\nx = eval("1")\n', "dynamic import", id="eval"),
    pytest.param("import json\n" + SYNTHETIC_LISTEN, "must see the module's own imports", id="premise-imports-not-seen"),
]


def test_the_import_checker_accepts_the_shape_the_smoke_has() -> None:
    _check_smoke_imports(SYNTHETIC_HEAD + SYNTHETIC_LISTEN)


@pytest.mark.parametrize(("source", "message"), IMPORT_ESCAPES)
def test_the_import_checker_refuses_every_escape(source: str, message: str) -> None:
    with pytest.raises(AssertionError, match=message):
        _check_smoke_imports(source)


# ---- the installer (a real PowerShell process; uv is a stand-in) ------------------------------------------------

installer_only = pytest.mark.skipif(
    sys.platform != "win32" or shutil.which("powershell") is None, reason="the installer is a Windows PowerShell script",
)

UV_STUB = """@echo off
if "%1"=="venv" (
  echo %* >> "%HEARING_TEST_LOG%"
  "%HEARING_TEST_PYTHON%" -m venv --without-pip "%~4"
  if errorlevel 1 exit /b 1
  if "%HEARING_TEST_LEAK%"=="1" echo %HEARING_TEST_SRC%> "%~4\\Lib\\site-packages\\probos.pth"
  exit /b 0
)
if "%1"=="pip" if "%2"=="install" (
  echo %* >> "%HEARING_TEST_LOG%"
  exit /b 0
)
if "%1"=="pip" if "%2"=="freeze" (
  echo librosa==1.0.1
  echo numpy==2.5.5
  echo sounddevice==0.5.6
  exit /b 0
)
exit /b 9
"""
WORKER_STUB = """import json, sys
assert sys.argv[1:] == ["--selftest"], sys.argv
for number in range(8):
    print(json.dumps({"case": "case-" + str(number), "reply": {"ok": @OK@, "error": "analysis_failed", "detail": "boom"}}))
sys.exit(@EXIT@)
"""


def install(
    tmp_path: Path, *flags: str, dest: Path | None = None, default_dest: bool = False, worker_ok: str = "True", worker_exit: int = 0,
    leak: bool = False, repo_name: str = "repo", utf8: bool = False,
) -> subprocess.CompletedProcess[str]:
    """The installer copied into a scratch checkout with a stand-in worker, run with ``uv`` stood in for: against ``dest``
    (``tmp_path/hearing`` unless given), or with no ``-DestDir`` at all, so that it installs into the scratch checkout's
    own ``tools/hearing``. With ``leak`` the stand-in venv can import probos (a ``.pth`` file to ``src``). With ``utf8``
    the console is set to UTF-8 and the output decoded as UTF-8, the script path and destination travelling in environment
    variables, so that a character outside the OEM code page reaches the test as it was printed."""
    repo = tmp_path / repo_name
    (repo / "scripts").mkdir(parents=True, exist_ok=True)
    (tmp_path / "bin").mkdir(exist_ok=True)
    shutil.copy2(INSTALLER_PATH, repo / "scripts" / "hearing-fetch.ps1")
    shutil.copy2(SMOKE_PATH, repo / "scripts" / "hearing_smoke.py")
    stub = WORKER_STUB.replace("@OK@", worker_ok).replace("@EXIT@", str(worker_exit))
    (repo / "scripts" / "hearing_worker.py").write_text(stub, encoding="utf-8")
    (tmp_path / "bin" / "uv.cmd").write_text(UV_STUB, encoding="ascii")
    env = {
        **os.environ,
        "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
        "HEARING_TEST_PYTHON": sys.executable,
        "HEARING_TEST_LOG": str(tmp_path / "uv.log"),
        "HEARING_TEST_LEAK": "1" if leak else "0",
        "HEARING_TEST_SRC": str(ROOT / "src"),
    }
    destination = tmp_path / "hearing" if dest is None else dest
    target = [] if default_dest else ["-DestDir", str(destination)]
    if utf8:
        env |= {"HEARING_TEST_INSTALLER": str(repo / "scripts" / "hearing-fetch.ps1"), "HEARING_TEST_DEST": str(destination)}
        call = "& $env:HEARING_TEST_INSTALLER" + ("" if default_dest else " -DestDir $env:HEARING_TEST_DEST") + "".join(f" {flag}" for flag in flags)
        return subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + call],
            env=env, capture_output=True, encoding="utf-8-sig", timeout=300,
        )
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(repo / "scripts" / "hearing-fetch.ps1"), *target, *flags],
        env=env, capture_output=True, text=True, timeout=300,
    )


@installer_only
def test_the_installer_pins_the_runtime_writes_the_example_and_never_the_profile(tmp_path: Path) -> None:
    result = install(tmp_path, default_dest=True)
    assert result.returncode == 0, result.stdout + result.stderr
    dest = tmp_path / "repo" / "tools" / "hearing"
    assert (dest / "pins.txt").read_bytes() == b"librosa==1.0.1\nnumpy==2.5.5\nsounddevice==0.5.6\n"
    installs = (tmp_path / "uv.log").read_text(encoding="utf-8")
    assert "librosa==1.0.1 sounddevice==0.5.6 numpy==2.5.5" in installs
    assert (dest / "venv" / "Scripts" / "python.exe").is_file() and (dest / "clips").is_dir()
    assert not (dest / "hearing.json").exists(), "the operator's own file is never written"
    example = worker.load_profile(dest / "hearing.example.json")
    assert example["input"] == {
        "device": DEVICE, "host_api": "wasapi", "channel": 1, "exclusive": False, "sample_rate": None,
    }
    assert example["pitch"] == {"fmin_hz": 175.0, "fmax_hz": 1760.0} and example["gate"]["sound_dbfs"] == -45.0
    assert "the hearing venv cannot import probos" in result.stdout
    assert "the worker's self-test analysed 8 synthetic cases" in result.stdout
    assert "A5, the Captain's own step" in result.stdout
    assert "--python" not in result.stdout, "-DestDir was not given, so the smoke's own defaults are right"
    printed = re.findall(r'^\s+\S*python\.exe\s+(.*hearing_smoke\.py\S*)\s+(--\S+)', result.stdout, re.MULTILINE)
    assert [flag for _, flag in printed] == ["--selftest", "--devices", "--level"]
    smoke_script = tmp_path / "repo" / "scripts" / "hearing_smoke.py"
    for path, _ in printed:
        assert path == f"'{smoke_script}'", "a single-quoted absolute path, so the command runs from any directory"
    assert Path(printed[0][0].strip("'")).is_absolute() and smoke_script.is_file()


PS_QUOTES = "'\u2018\u2019\u201a\u201b"  # the five characters PowerShell reads as a single-quote delimiter
PS_LITERAL = re.compile(f"[{PS_QUOTES}](?:[^{PS_QUOTES}]|[{PS_QUOTES}]{{2}})*[{PS_QUOTES}]")
UNICODE_CHECKOUT = "r'a\u2018b\u2019c\u201ad\u201be $[x]"


def run_in_powershell(script: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """``script`` run by Windows PowerShell as it is (encoded, so no quoting or code page touches it)."""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return subprocess.run(
        ["powershell", "-NoProfile", "-EncodedCommand", encoded], capture_output=True, text=True, timeout=120, cwd=cwd,
    )


def code_points(text: str) -> str:
    return ",".join(str(ord(char)) for char in text)


@installer_only
@pytest.mark.parametrize(
    ("name", "dest_name", "external"),
    [
        pytest.param("repo", "hearing", False, id="plain-default-dest"),
        pytest.param("repo", "hearing", True, id="plain-external-dest"),
        pytest.param("re$po it's", "hea$ring it's", False, id="space-dollar-apostrophe-default-dest"),
        pytest.param("re$po it's", "hea$ring it's", True, id="space-dollar-apostrophe-external-dest"),
        pytest.param("re[x] po", "hearing [x]", False, id="brackets-default-dest"),
        pytest.param("re[x] po", "hearing [x]", True, id="brackets-external-dest"),
        pytest.param(UNICODE_CHECKOUT, "hea$ring it's", True, id="all-five-quote-characters-external-dest"),
    ],
)
def test_every_path_the_installer_prints_in_a_command_is_a_powershell_literal_for_the_real_path(
    tmp_path: Path, name: str, dest_name: str, external: bool,
) -> None:
    destination = tmp_path / dest_name
    result = install(tmp_path, dest=destination, default_dest=not external, repo_name=name, utf8=True)
    assert result.returncode == 0, result.stdout + result.stderr
    dest = destination if external else tmp_path / name / "tools" / "hearing"
    smoke, python, profile, example = (
        str(tmp_path / name / "scripts" / "hearing_smoke.py"), str(dest / "venv" / "Scripts" / "python.exe"),
        str(dest / "hearing.json"), str(dest / "hearing.example.json"),
    )
    given = [python] if external else []
    given_both = [python, profile] if external else []
    expected = {
        "--selftest": [smoke, *given], "Copy-Item": [example, profile], "--devices": [smoke, *given_both], "--level": [smoke, *given_both],
    }
    lines = [line for line in result.stdout.splitlines() if "hearing_smoke.py" in line or "Copy-Item" in line]
    assert len(lines) == len(expected)
    script, wanted = [], []
    for line, (what, paths) in zip(lines, expected.items(), strict=True):
        if name == UNICODE_CHECKOUT and "hearing_smoke.py" in line:
            assert all(char in line for char in "\u2018\u2019\u201a\u201b"), "the characters survived to the test: " + ascii(line)
        tokens = PS_LITERAL.findall(line)
        assert what in line and len(tokens) == len(paths) and '"' not in line, line
        script += [f"([int[]][char[]]({token})) -join ','" for token in tokens]
        wanted += [code_points(path) for path in paths]
    shown = run_in_powershell("; ".join(script))
    assert shown.returncode == 0, shown.stderr
    assert shown.stdout.splitlines() == wanted


@installer_only
def test_the_printed_copy_creates_hearing_json_from_the_example_for_a_destination_with_brackets(tmp_path: Path) -> None:
    dest = tmp_path / "hearing [x]"
    result = install(tmp_path, dest=dest)
    assert result.returncode == 0, result.stdout + result.stderr
    copy = [line.strip() for line in result.stdout.splitlines() if "Copy-Item" in line]
    assert len(copy) == 1 and not (dest / "hearing.json").exists()
    ran = run_in_powershell(copy[0], cwd=tmp_path)
    assert ran.returncode == 0, ran.stderr
    example = (dest / "hearing.example.json").read_bytes()
    assert example and (dest / "hearing.json").is_file(), "the copy ran as printed and wrote nothing"
    assert (dest / "hearing.json").read_bytes() == example


def test_the_installer_stays_ascii_for_windows_powershell_which_reads_a_file_without_a_bom_as_ansi() -> None:
    INSTALLER_PATH.read_bytes().decode("ascii")


@installer_only
@pytest.mark.parametrize("name", ["hearing", "hearing [x]"])
def test_the_installer_leaves_hearing_json_and_an_edited_example_alone_and_force_rebuilds_only_the_venv(tmp_path: Path, name: str) -> None:
    dest = tmp_path / name
    (dest / "clips").mkdir(parents=True)
    (dest / "hearing.json").write_bytes(b'{"mine": true}')
    (dest / "hearing.example.json").write_bytes(b'{"edited": true}')
    (dest / "clips" / "open-a.wav").write_bytes(b"RIFF")
    mine = {name: (dest / name).read_bytes() for name in ("hearing.json", "hearing.example.json", "clips/open-a.wav")}

    def venv_calls() -> int:
        return sum(1 for line in (tmp_path / "uv.log").read_text(encoding="utf-8").splitlines() if line.startswith("venv "))

    def untouched(run: subprocess.CompletedProcess[str]) -> None:
        assert run.returncode == 0, run.stdout + run.stderr
        assert "hearing.json (yours; not touched)" in run.stdout and "hearing.example.json (present)" in run.stdout
        assert "Copy-Item" not in run.stdout, "hearing.json exists: no command that writes it is printed"
        assert "2. hearing.json is present (yours); the installer leaves it as it is." in run.stdout
        assert {name: (dest / name).read_bytes() for name in mine} == mine, "hearing.json, the example and the clips are never touched"

    first = install(tmp_path, dest=dest)
    untouched(first)
    assert f"--python '{dest / 'venv' / 'Scripts' / 'python.exe'}'" in first.stdout, "-DestDir was given: the smoke needs to be told"
    assert f"--profile '{dest / 'hearing.json'}'" in first.stdout
    assert venv_calls() == 1
    marker = dest / "venv" / "stale.txt"
    marker.write_text("from an older install", encoding="utf-8")
    untouched(install(tmp_path, dest=dest))
    assert marker.exists() and venv_calls() == 1, "without -Force an existing venv is kept and uv venv is not called again"
    untouched(install(tmp_path, "-Force", dest=dest))
    assert not marker.exists() and (dest / "venv" / "Scripts" / "python.exe").is_file(), "-Force rebuilds the venv"
    assert venv_calls() == 2
    sibling = tmp_path / "hearing x"
    (sibling / "venv").mkdir(parents=True, exist_ok=True)
    (sibling / "venv" / "marker.txt").write_text("another destination's venv", encoding="utf-8")
    marker.write_text("from an older install", encoding="utf-8")
    untouched(install(tmp_path, "-Force", dest=dest))
    assert not marker.exists() and venv_calls() == 3, "-Force removed this destination's venv"
    assert (sibling / "venv" / "marker.txt").is_file(), "and no other destination's"


@installer_only
@pytest.mark.parametrize(("worker_ok", "worker_exit", "said"), [("False", 0, "case-0: analysis_failed: boom"), ("True", 3, "--selftest exited 3")])
def test_the_installer_stops_when_the_workers_selftest_does_not_run(tmp_path: Path, worker_ok: str, worker_exit: int, said: str) -> None:
    result = install(tmp_path, worker_ok=worker_ok, worker_exit=worker_exit)
    assert result.returncode != 0 and said in result.stdout + result.stderr


@installer_only
def test_the_installer_refuses_a_venv_that_can_import_probos(tmp_path: Path) -> None:
    result = install(tmp_path, leak=True)
    assert result.returncode != 0 and "can import probos; it must not" in result.stdout + result.stderr
    assert not (tmp_path / "hearing" / "hearing.example.json").exists(), "it stopped at the licence boundary"


@installer_only
def test_the_installer_refuses_a_destination_that_is_not_ascii_before_creating_anything(tmp_path: Path) -> None:
    destination = tmp_path / "h\u00e9aring"
    result = install(tmp_path, dest=destination)
    assert result.returncode != 0 and "non-ASCII" in result.stdout + result.stderr
    assert not destination.exists() and not (tmp_path / "uv.log").exists()
