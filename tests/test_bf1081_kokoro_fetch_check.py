"""BF-1081 (#1880): the Kokoro installer's test line reaches the worker as ASCII bytes, sent by a Python driver.

Windows PowerShell 5.1 puts a UTF-8 byte-order mark before what it pipes to a native program, and the worker's
protocol is one ASCII JSON line, so the installer's piped line was refused (exit 3) after a good install.
``scripts/kokoro_fetch_check.py`` now sends the line. These tests run it the way the installer does, as a real
``python -I`` subprocess, against a byte-recording stub worker (the exact bytes, arguments and exit codes) and
against the real worker loop with the AD-738g stand-in engine (``tests/fixtures/fake_kokoro_worker.py``): the whole
chain driver -> worker -> WAV, answer and timing file. Nothing here needs PowerShell, the Kokoro venv, a model or a
network.

What pytest does not pin is PowerShell 5.1's byte-order mark itself, or step 3 of the installer (its call and its
pipeline): the mark depends on the console's input code page, so a PowerShell probe would pass or fail by host state,
not by code, and Linux CI has no ``powershell.exe``. No test pins step 3 (the item K-INSTALLER-TEST, from #1869, is now
on #1662); the hand session of ``prompts/bf-1081-kokoro-fetch-test-line-ascii-driver.md`` (section 8) covers the shells.
"""

from __future__ import annotations

import ast
import codecs
import importlib.util
import io
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from tests.fixtures.fake_kokoro_worker import FakeEngine, load_worker

_REPO = Path(__file__).resolve().parents[1]
DRIVER = _REPO / "scripts" / "kokoro_fetch_check.py"
FAKE_WORKER = _REPO / "tests" / "fixtures" / "fake_kokoro_worker.py"
#: The sentence the installer has always spoken. The driver's constant is checked against this one, not the reverse.
TEST_TEXT = "Kokoro is ready, Captain."

#: A worker that records what it was given, so a test sees the exact bytes and arguments the driver sent. It writes
#: its stdin to the ``--model`` path and its argv beside it, ends with the number held in the ``--voices`` file, and
#: answers ``ANSWER``.
_STUB = r'''
import json, sys
args = sys.argv[1:]
opts = dict(zip(args[::2], args[1::2]))
data = sys.stdin.buffer.read()
with open(opts["--model"], "wb") as h:
    h.write(data)
with open(opts["--model"] + ".argv.json", "w", encoding="ascii") as h:
    json.dump({"argv": args, "isolated": sys.flags.isolated}, h)
with open(opts["--voices"], encoding="ascii") as h:
    code = int(h.read().strip() or "0")
sys.stdout.buffer.write(b"ANSWER\n")
sys.stdout.flush()
sys.exit(code)
'''


@dataclass(frozen=True)
class _StubWorker:
    """The stub worker's script and the paths one driver run needs (see ``_STUB``)."""

    script: Path
    record: Path
    voices: Path
    output: Path

    @property
    def argv_record(self) -> Path:
        return self.record.with_name(self.record.name + ".argv.json")

    def exit_with(self, code: int) -> None:
        self.voices.write_text(str(code), encoding="ascii")


@pytest.fixture
def stub(tmp_path: Path) -> _StubWorker:
    script = tmp_path / "stub_worker.py"
    script.write_text(_STUB, encoding="ascii")
    voices = tmp_path / "exit-code.txt"
    voices.write_text("0", encoding="ascii")
    return _StubWorker(script=script, record=tmp_path / "stdin.bin", voices=voices, output=tmp_path / "probe.wav")


def load_driver() -> ModuleType:
    """``scripts/kokoro_fetch_check.py`` as a module, loaded by path (it is run as a script, never imported by ProbOS)."""
    spec = importlib.util.spec_from_file_location("kokoro_fetch_check", DRIVER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_driver(worker: Path, model: Path, voices: Path, output: Path) -> subprocess.CompletedProcess[bytes]:
    """The installer's call: ``<python> -I kokoro_fetch_check.py --worker W --model M --voices V --output O``."""
    return subprocess.run(
        [
            sys.executable, "-I", str(DRIVER),
            "--worker", str(worker), "--model", str(model), "--voices", str(voices), "--output", str(output),
        ],
        capture_output=True,
        timeout=60,
    )


def _run_against_fake_worker(
    tmp_path: Path, record_name: str,
) -> tuple[subprocess.CompletedProcess[bytes], Path, Path]:
    """The driver against the real worker loop: the fake engine's ``--model`` is the file where it records its calls."""
    record = tmp_path / record_name
    voices = tmp_path / "voices.bin"
    voices.write_bytes(b"the fake engine does not read this")
    output = tmp_path / "probe.wav"
    return run_driver(FAKE_WORKER, record, voices, output), record, output


def _vessel_line(output_file: str) -> bytes:
    """What ProbOS writes to the worker (``src/probos/audio/tts/resident.py:311,317``), spelled out here, not taken from the driver."""
    payload = {"text": TEST_TEXT, "output_file": output_file, "voice": "af_heart", "speed": 1.0}
    return json.dumps(payload, ensure_ascii=True).encode("ascii") + b"\n"


def _argv(tmp_path: Path, *extra: str) -> list[str]:
    """Driver arguments for an in-process ``main`` call that never starts a real worker."""
    return [
        "--worker", str(tmp_path / "worker.py"), "--model", str(tmp_path / "model.onnx"),
        "--voices", str(tmp_path / "voices.bin"), "--output", str(tmp_path / "probe.wav"),
        *extra,
    ]


def _imported(node: ast.AST) -> list[str]:
    """The top-level module of every absolute import under ``node`` (``imported()`` of ``test_ad738g_kokoro_voice.py``, copied)."""
    names: list[str] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Import):
            names.extend(alias.name.split(".")[0] for alias in child.names)
        elif isinstance(child, ast.ImportFrom) and child.level == 0 and child.module:
            names.append(child.module.split(".")[0])
    return names


# --- the bytes the driver writes ---------------------------------------------------------------


def test_t1_the_request_line_is_one_ascii_json_line_with_no_bom() -> None:
    driver = load_driver()
    path = "C:\\ProbOS\\tools\\kokoro\\fetch-check.wav"

    line = driver.request_line(path)

    assert not line.startswith(codecs.BOM_UTF8)
    assert line.endswith(b"\n")
    assert line.count(b"\n") == 1
    assert b"\r" not in line
    assert json.loads(line.decode("ascii")) == {"text": TEST_TEXT, "output_file": path, "voice": "af_heart", "speed": 1.0}


def test_t2_a_non_ascii_output_path_is_escaped_not_sent_raw() -> None:
    driver = load_driver()
    path = "C:\\caf\u00e9\\o.wav"

    line = driver.request_line(path)

    assert b"\\u00e9" in line
    assert json.loads(line.decode("ascii"))["output_file"] == path


def test_t3_the_worker_receives_exactly_the_vessels_bytes_on_stdin(stub: _StubWorker) -> None:
    driver = load_driver()

    proc = run_driver(stub.script, stub.record, stub.voices, stub.output)

    assert proc.returncode == 0, proc.stderr
    received = stub.record.read_bytes()
    assert received == driver.request_line(str(stub.output))
    assert received == _vessel_line(str(stub.output))
    assert proc.stdout == b"ANSWER\n"


def test_t4_the_worker_runs_isolated_with_the_installers_arguments(stub: _StubWorker) -> None:
    proc = run_driver(stub.script, stub.record, stub.voices, stub.output)

    assert proc.returncode == 0, proc.stderr
    record = json.loads(stub.argv_record.read_text(encoding="ascii"))
    assert record["argv"] == [
        "--model", str(stub.record), "--voices", str(stub.voices), "--threads", "4", "--default-voice", "af_heart",
    ]
    assert record["isolated"] == 1


@pytest.mark.parametrize("code", [0, 2, 3])
def test_t5_the_workers_exit_code_passes_through(stub: _StubWorker, code: int) -> None:
    stub.exit_with(code)

    proc = run_driver(stub.script, stub.record, stub.voices, stub.output)

    assert proc.returncode == code, proc.stderr
    assert proc.stdout == b"ANSWER\n"


# --- the worker's protocol is unchanged (D2) ---------------------------------------------------


def test_t6_the_worker_still_refuses_a_bom_prefixed_line(tmp_path: Path) -> None:
    # The cause of #1880, pinned on the worker alone: the line is built by the vessel's recipe, not by the driver,
    # so this test stands on the base tree too and shows the worker is the same before and after BF-1081.
    worker = load_worker()
    output = str(tmp_path / "probe.wav")
    line = _vessel_line(output)
    refused_engine, refused_stdout = FakeEngine(), io.BytesIO()
    answered_engine, answered_stdout = FakeEngine(), io.BytesIO()

    refused = worker.serve(
        refused_engine, io.BytesIO(codecs.BOM_UTF8 + line), refused_stdout, default_voice="af_heart", log=io.StringIO(),
    )
    answered = worker.serve(answered_engine, io.BytesIO(line), answered_stdout, default_voice="af_heart", log=io.StringIO())

    assert refused == 3
    assert refused_stdout.getvalue() == b""
    assert refused_engine.calls == []
    assert answered == 0
    assert answered_stdout.getvalue() == output.encode("utf-8") + b"\n"
    assert len(answered_engine.calls) == 1


# --- the whole chain: driver -> real worker loop -> WAV, answer, timing file ---------------------


def test_t7_the_driver_speaks_through_the_real_worker_loop(tmp_path: Path) -> None:
    proc, record, output = _run_against_fake_worker(tmp_path, "rec.jsonl")

    assert proc.returncode == 0, proc.stderr
    # What the installer compares after Trim() (kokoro-fetch.ps1, step 3).
    assert proc.stdout == str(output).encode("utf-8") + b"\n"
    assert output.read_bytes().startswith(b"RIFF")
    calls = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]
    assert len(calls) == 1
    assert (calls[0]["text"], calls[0]["voice"], calls[0]["speed"], calls[0]["lang"]) == (TEST_TEXT, "af_heart", 1.0, "en-us")
    assert not Path(str(output) + ".timing.json").exists()


def test_t8_a_timed_model_leaves_the_timing_file_the_installer_checks(tmp_path: Path) -> None:
    # The -TimedModel branch of the installer (kokoro-fetch.ps1) checks for this file after the answer matches.
    proc, _record, output = _run_against_fake_worker(tmp_path, "rec.timed.jsonl")

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == str(output).encode("utf-8") + b"\n"
    assert Path(str(output) + ".timing.json").is_file()


# --- the driver's own exit codes (D3) ----------------------------------------------------------


def test_t9_a_worker_that_cannot_start_gives_4(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    driver = load_driver()
    stdout = io.BytesIO()

    code = driver.main(_argv(tmp_path, "--python", str(tmp_path / "missing.exe")), stdout=stdout)

    assert code == driver.EXIT_CANNOT_START_WORKER == 4
    assert "cannot start" in capsys.readouterr().err
    assert stdout.getvalue() == b""


def test_t10_an_abnormal_worker_code_gives_5(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    driver = load_driver()
    # A signal on POSIX, as subprocess.run reports it. The driver's own reference to subprocess is replaced, so
    # nothing starts and the real module is left alone.
    crashed = subprocess.CompletedProcess([], -11, b"x\n")
    monkeypatch.setattr(driver, "subprocess", SimpleNamespace(run=lambda *args, **kwargs: crashed, PIPE=subprocess.PIPE))
    stdout = io.BytesIO()

    code = driver.main(_argv(tmp_path), stdout=stdout)

    assert code == driver.EXIT_WORKER_ABNORMAL == 5
    assert stdout.getvalue() == b"x\n"
    assert "-11" in capsys.readouterr().err


# --- licence boundary ----------------------------------------------------------------------------


def test_t11_the_driver_imports_only_the_standard_library() -> None:
    modules = set(_imported(ast.parse(DRIVER.read_bytes())))

    assert modules
    assert modules <= {"__future__", "argparse", "json", "subprocess", "sys", "typing"}
