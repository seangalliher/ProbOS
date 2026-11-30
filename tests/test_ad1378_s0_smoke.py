"""AD-1378 S0 (M6c): ``scripts/musichost_smoke.py`` against the M2 double, as a real ``python -I`` subprocess.

No hardware, no plug-in, no network and no sound: every run starts a wrapper script around ``tests/fixtures/fake_musichost_worker.py``
(the worker's real loop with a stand-in engine) and never the real worker. The smoke is imported by path and run in this process
through ``main(argv, worker_script=...)``, which is how it reaches the double; its whole output is read back, and every run is
held to the same four properties (the smoke writes no file, leaves no process, thread or temporary directory behind). Nothing here
asserts an elapsed time: where a test waits, it waits on evidence (an exit code, a recorded play, a log line).

The installer, ``scripts/musichost-fetch.ps1``, is never run. Its tests read its text, and one asks PowerShell only to parse it.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from probos.audio.expressive.protocol import SILENT_DBFS, encode_play
from probos.skills.violin.intent import read_take_request
from probos.skills.violin.performer import perform

REPO = Path(__file__).resolve().parents[1]
SMOKE_PATH = REPO / "scripts" / "musichost_smoke.py"
FETCH_PATH = REPO / "scripts" / "musichost-fetch.ps1"
FAKE_PATH = REPO / "tests" / "fixtures" / "fake_musichost_worker.py"
REAL_WORKER_PATH = REPO / "scripts" / "musichost_worker.py"
THREAD_PREFIX = "probos-music"
NO_LISTING = re.compile(r'^  "')  # a parameter line of --parameters: two spaces, then the JSON name


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # a dataclass in the module looks its own module up by name
    spec.loader.exec_module(module)
    return module


smoke = _load("musichost_smoke_under_test", SMOKE_PATH)
fake = _load("fake_musichost_worker_for_the_smoke", FAKE_PATH)


@dataclass
class Run:
    code: int
    out: str

    def lines(self) -> list[str]:
        return self.out.splitlines()

    def listing(self) -> list[str]:
        return [line for line in self.lines() if NO_LISTING.match(line)]


def _wrapper(options: list[str], extra_hello: dict[str, Any] | None, play_error: tuple[str, str] | None,
             probe_effects: dict[str, tuple[float, float]] | None) -> str:
    """A worker script that runs the double with ``options`` and, where asked, a hello with more fields, a ``play`` that
    fails with a code, or a ``probe`` that reports the given (dB, Hz) effects."""
    if extra_hello is None and play_error is None and probe_effects is None:
        return (
            "import runpy, sys\n"
            f"sys.argv[1:1] = {options!r}\n"
            f"runpy.run_path({str(FAKE_PATH)!r}, run_name='__main__')\n"
        )
    return (
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('fake_double', {str(FAKE_PATH)!r})\n"
        "fake = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(fake)\n"
        f"EXTRA = {extra_hello or {}!r}\n"
        f"PLAY_ERROR = {play_error!r}\n"
        f"PROBE = {probe_effects!r}\n"
        "class Engine(fake.FakeEngine):\n"
        "    def describe(self):\n"
        "        return {**super().describe(), **EXTRA}\n"
        "    def play(self, phrase, cancel):\n"
        "        if PLAY_ERROR is not None:\n"
        "            raise self.worker.EngineError(*PLAY_ERROR)\n"
        "        return super().play(phrase, cancel)\n"
        "    def probe(self, controls):\n"
        "        if PROBE is None:\n"
        "            return super().probe(controls)\n"
        "        return {'effects': {name: {'rms_db_delta': db, 'centroid_hz_delta': hz, 'param_moved': None}\n"
        "                            for name, (db, hz) in PROBE.items()}}\n"
        "def main():\n"
        f"    options, rest = fake.parse_options({options!r} + sys.argv[1:])\n"
        "    worker = fake.load_worker()\n"
        "    return worker.main(rest, engine_factory=lambda config: Engine(config, options, worker))\n"
        "sys.exit(main())\n"
    )


class Bench:
    """A tree with ``config/system.yaml`` and a ``host.json`` for the double, a working directory and a temporary root
    of their own, and a spy on every process the run starts."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, host_overrides: dict[str, Any] | None = None) -> None:
        self.tmp_path = tmp_path
        self.tree = tmp_path / "tree"
        (self.tree / "config").mkdir(parents=True)
        self.cwd = tmp_path / "cwd"
        self.cwd.mkdir()
        self.temp_root = tmp_path / "client-tmp"
        self.temp_root.mkdir()
        self.scripts = tmp_path / "scripts"
        self.scripts.mkdir()
        self.record = tmp_path / "plays.jsonl"
        monkeypatch.chdir(self.cwd)
        monkeypatch.setattr(tempfile, "tempdir", str(self.temp_root))  # the client's private directory lands here
        self.host_json = fake.write_host_config(self.tree, **(host_overrides or {}))
        self.yaml = self.tree / "config" / "system.yaml"
        self.write_yaml()
        self.out = io.StringIO()
        self.spawns: list[list[str]] = []
        self.procs: list[subprocess.Popen[bytes]] = []
        self.at_spawn: list[str] = []  # what had been printed when each process started
        real_popen = subprocess.Popen

        def spy(argv: list[str], **kwargs: Any) -> subprocess.Popen[bytes]:
            self.at_spawn.append(self.out.getvalue())
            proc = real_popen(argv, **kwargs)
            self.spawns.append(list(argv))
            self.procs.append(proc)
            return proc

        monkeypatch.setattr(subprocess, "Popen", spy)

    def write_yaml(self, **music: Any) -> None:
        settings = {"python_path": sys.executable, "host_config_path": str(self.host_json), **music}
        lines = ["music:", *[f"  {key}: {json.dumps(value)}" for key, value in settings.items()]]
        self.yaml.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def worker(self, *options: str, extra_hello: dict[str, Any] | None = None, play_error: tuple[str, str] | None = None,
               probe_effects: dict[str, tuple[float, float]] | None = None) -> str:
        script = self.scripts / f"worker-{len(list(self.scripts.iterdir()))}.py"
        script.write_text(_wrapper(["--record", str(self.record), *options], extra_hello, play_error, probe_effects), encoding="utf-8")
        return str(script)

    def snapshot(self) -> dict[str, bytes | None]:
        watched = (self.tree, self.cwd, self.temp_root)
        return {
            str(path): (path.read_bytes() if path.is_file() else None)
            for root in watched
            for path in [root, *root.rglob("*")]
        }

    def plays(self) -> list[dict[str, Any]]:
        if not self.record.exists():
            return []
        return [json.loads(line) for line in self.record.read_text(encoding="utf-8").splitlines() if line]

    def run(self, *argv: str, worker: str | None = None) -> Run:
        """Run the smoke on the config, and hold the run to the four properties every run has."""
        before = self.snapshot()
        self.out = io.StringIO()
        with contextlib.redirect_stdout(self.out):
            code = smoke.main(["--system-yaml", str(self.yaml), *argv], worker_script=worker or self.worker())
        assert self.snapshot() == before, "the smoke wrote, changed or left a file"
        assert all(proc.poll() is not None for proc in self.procs), "the smoke left a worker process running"
        assert not [t.name for t in threading.enumerate() if t.name.startswith(THREAD_PREFIX)], "a client thread is left"
        return Run(code, self.out.getvalue())


@pytest.fixture
def bench(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    return Bench(tmp_path, monkeypatch)


# -- the settings: --system-yaml and the refusals that need no worker ----------------------------------------------------


def test_the_system_yaml_option_supplies_the_interpreter_and_the_host_config(bench: Bench) -> None:
    run = bench.run("--hello")

    assert run.code == 0
    argv = bench.spawns[0]
    assert Path(argv[0]).resolve() == Path(sys.executable).resolve()
    assert Path(argv[argv.index("--host-config") + 1]) == bench.host_json.resolve()
    assert str(bench.host_json) in run.out and str(bench.yaml) in run.out


def test_a_missing_system_yaml_is_refused_naming_the_option(bench: Bench) -> None:
    run = bench.run("--hello", "--system-yaml", str(bench.tmp_path / "absent.yaml"))

    assert run.code == 2
    assert "--system-yaml" in run.out
    assert bench.spawns == []


def test_an_unreadable_system_yaml_is_refused_with_the_setting_that_is_wrong(bench: Bench) -> None:
    bench.yaml.write_text('music:\n  python_path: ""\n', encoding="utf-8")

    run = bench.run("--hello")

    assert run.code == 2
    assert "Cannot read" in run.out and "python_path" in run.out and "To fix: correct that file" in run.out and "--system-yaml" in run.out
    assert bench.spawns == []


@pytest.mark.parametrize("body", ["- music\n- host\n", "just a sentence\n", "42\n"])
def test_a_system_yaml_that_is_not_a_mapping_is_refused_with_a_correction_not_a_traceback(bench: Bench, body: str) -> None:
    bench.yaml.write_text(body, encoding="utf-8")

    run = bench.run("--hello")

    assert run.code == 2
    assert str(bench.yaml) in run.out and "YAML mapping with a music: section" in run.out and "--system-yaml" in run.out
    assert "Traceback" not in run.out
    assert bench.spawns == []


@pytest.mark.parametrize("body", ["", "# nothing here\n", "[]\n", "0\n"])
def test_a_system_yaml_load_config_reads_as_empty_is_not_refused_for_its_root(tmp_path: Path, body: str) -> None:
    path = tmp_path / "system.yaml"
    path.write_text(body, encoding="utf-8")

    settings = smoke.load_settings(path)

    assert settings.python_path == smoke.load_config(path).music.python_path


def test_a_missing_host_json_is_refused_naming_the_example_and_the_setting(bench: Bench) -> None:
    bench.write_yaml(host_config_path=str(bench.tmp_path / "absent-host.json"))

    run = bench.run("--hello")

    assert run.code == 2
    assert "host.example.json" in run.out and "music.host_config_path" in run.out
    assert bench.spawns == []


def test_a_missing_interpreter_is_refused_naming_the_installer_and_the_setting(bench: Bench) -> None:
    bench.write_yaml(python_path=str(bench.tmp_path / "no-such-python.exe"))

    run = bench.run("--hello")

    assert run.code == 2
    assert "musichost-fetch.ps1" in run.out and "music.python_path" in run.out
    assert bench.spawns == []


def test_a_worker_that_exits_2_with_its_host_json_line_is_refused_naming_the_file_to_edit(bench: Bench) -> None:
    bench.host_json.write_text(json.dumps({**fake.HOST_CONFIG, "pitch_range": "nope"}), encoding="utf-8")

    run = bench.run("--hello")

    assert run.code == 2
    assert "host.json: pitch_range:" in run.out  # the worker's own line, from the client's log
    assert f"To fix: edit {bench.host_json}" in run.out
    assert bench.procs[0].returncode == 2


def test_a_host_with_no_instrument_is_refused_naming_instrument_path(bench: Bench) -> None:
    run = bench.run("--hello", worker=bench.worker("--no-instrument"))

    assert run.code == 2
    assert "no_instrument" in run.out and "instrument_path" in run.out


def test_the_intent_option_without_twinkle_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as stopped:
        smoke.main(["--intent", "{}"])

    assert stopped.value.code == 2


# -- --hello and --contract ---------------------------------------------------------------------------------------------


def test_hello_prints_the_instrument_the_output_and_the_seconds_it_took(bench: Bench) -> None:
    run = bench.run("--hello")

    assert run.code == 0
    assert re.search(r"answered hello in \d+\.\d s", run.out) and "about 21 s" in run.out
    assert "Fake violin" in run.out and "Fake output" in run.out and "exclusive mode" in run.out and "48000 Hz" in run.out
    for name in fake.HOST_CONFIG["controls"]:
        assert name in run.out


def test_hello_is_the_default_action(bench: Bench) -> None:
    assert bench.run().lines()[0] == "Music host smoke: hello"


def test_contract_passes_names_the_device_mode_and_sounds_one_note_after_the_volume_reminder(bench: Bench) -> None:
    run = bench.run("--contract")

    assert run.code == 0
    assert "Contract passed" in run.out and "exclusive mode" in run.out
    assert "volume LOW" in bench.at_spawn[0]  # said before the host started, so before anything could sound
    plays = bench.plays()
    assert len(plays) == 1 and len(plays[0]["phrase"]["notes"]) == 1


def test_contract_that_fails_exits_1_naming_the_failed_check(bench: Bench) -> None:
    run = bench.run("--contract", worker=bench.worker(extra_hello={"legato_overlap_s": 0.5}))

    assert run.code == 1
    assert "Contract FAILED" in run.out and "legato_overlap_s must be 0.0 to 0.05" in run.out


def test_contract_refused_with_device_busy_in_shared_mode_names_what_to_change(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    output = {**fake.HOST_CONFIG["output"], "exclusive": False}
    bench = Bench(tmp_path, monkeypatch, {"output": output})

    run = bench.run("--contract", worker=bench.worker(play_error=("device_busy", "the device is in use")))

    assert run.code == 1
    assert "shared mode" in run.out and "turn off its exclusive control" in run.out


# -- --note --------------------------------------------------------------------------------------------------------------


def test_note_reminds_him_to_start_low_before_the_host_starts_and_before_it_plays(bench: Bench) -> None:
    run = bench.run("--note")

    assert run.code == 0
    assert "volume LOW" in bench.at_spawn[0]
    assert "Playing" not in bench.at_spawn[0]
    assert run.out.index("volume LOW") < run.out.index("Playing")


@pytest.mark.parametrize("argv", [["--contract"], ["--note"], ["--twinkle", "D", "80"], ["--crash-test"]])
def test_every_action_that_can_sound_says_to_start_the_headphones_low_before_the_host_starts(bench: Bench, argv: list[str]) -> None:
    worker = bench.worker("--time-scale", "1") if argv == ["--crash-test"] else None  # the crash test needs a phrase that lasts

    bench.run(*argv, worker=worker)

    assert "volume LOW" in bench.at_spawn[0]


def test_note_plays_one_click_then_one_a4_quarter_note_with_the_default_performance(bench: Bench) -> None:
    run = bench.run("--note")

    assert run.code == 0
    assert "peak -12.0 dBFS" in run.out
    (play,) = bench.plays()
    phrase = play["phrase"]
    assert [(note["pitch"], note["start_s"], note["dur_s"]) for note in phrase["notes"]] == [(69, 0.0, 1.0)]
    assert phrase["click"]["count_in"] == 1 and phrase["click"]["bpm"] == 60
    taken, interpretation = read_take_request(smoke.NOTE_REQUEST, pitch_range=(55, 100), max_seconds=45.0)
    expected = perform(taken, interpretation, controls=tuple(fake.HOST_CONFIG["controls"]))
    assert phrase["curves"] == json.loads(json.dumps(encode_play(taken, expected)["curves"]))
    assert [curve["name"] for curve in phrase["curves"]] == ["bow_pressure", "expression", "vibrato_depth", "vibrato_rate"]


@pytest.mark.parametrize(("peak", "code", "silent"), [(SILENT_DBFS, 0, False), (SILENT_DBFS - 0.5, 1, True), (-90.0, 1, True)])
def test_note_says_silent_only_below_the_silent_threshold(bench: Bench, peak: float, code: int, silent: bool) -> None:
    run = bench.run("--note", worker=bench.worker(f"--peak-dbfs={peak}"))

    assert run.code == code
    assert ("The render was silent" in run.out) is silent
    assert ("--controls" in run.out) is silent  # and then it says where to look


def test_note_that_reports_no_peak_is_played_not_silent(bench: Bench) -> None:
    run = bench.run("--note", worker=bench.worker("--peak-dbfs=none"))

    assert run.code == 0
    assert "reported no peak" in run.out and "silent" not in run.out


@pytest.mark.parametrize(
    ("code", "exclusive", "advice"),
    [
        ("device_busy", False, "turn off its exclusive control"),
        ("device_busy", True, '"exclusive": false'),
        ("device_unavailable", False, "output.sample_rate"),
    ],
)
def test_note_refused_for_the_device_names_what_to_change_in_the_mode_in_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: str, exclusive: bool, advice: str
) -> None:
    bench = Bench(tmp_path, monkeypatch, {"output": {**fake.HOST_CONFIG["output"], "exclusive": exclusive}})

    run = bench.run("--note", worker=bench.worker(play_error=(code, "detail from the worker")))

    assert run.code == 1
    assert f"Not played: host_failed: {code}: detail from the worker" in run.out
    assert f"To fix {code}" in run.out or "To fix: the output device" in run.out
    assert advice in run.out
    assert ("turn off its exclusive control" in run.out) is (code == "device_busy" and not exclusive)
    assert ("browser's voice" in run.out) is (code == "device_busy" and exclusive)


# -- --controls ----------------------------------------------------------------------------------------------------------


def test_controls_lists_every_mapped_control_with_its_effect(bench: Bench) -> None:
    run = bench.run("--controls")

    assert run.code == 0
    assert "All 4 mapped controls" in run.out and "FLAGGED" not in run.out
    assert bench.plays() == []  # the probe is offline: nothing was played


def test_controls_flags_a_control_with_less_than_one_db_and_fifty_hz_of_effect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    names = ["a_quiet", "b_one_db", "c_fifty_hz", "d_minus_db", "e_minus_hz", "f_unreported"]
    controls = {name: {"cc": 20 + position} for position, name in enumerate(names)}
    bench = Bench(tmp_path, monkeypatch, {"controls": controls})
    effects = {
        "a_quiet": (0.99, 49.9), "b_one_db": (1.0, 0.0), "c_fifty_hz": (0.0, 50.0), "d_minus_db": (-1.5, 0.0), "e_minus_hz": (0.0, -60.0),
    }

    run = bench.run("--controls", worker=bench.worker(probe_effects=effects))

    flagged = {name for name in names if any(line.startswith(f"  {name} ") and "FLAGGED" in line for line in run.lines())}
    assert flagged == {"a_quiet", "f_unreported"}
    assert run.code == 1
    assert "not probed" in run.out and "less than 1 dB and 50 Hz" in run.out


def test_controls_with_an_engine_that_cannot_probe_says_so(bench: Bench) -> None:
    run = bench.run("--controls", worker=bench.worker("--no-probe"))

    assert run.code == 1
    assert "unsupported" in run.out and "cannot render" in run.out


# -- --parameters --------------------------------------------------------------------------------------------------------


def test_parameters_prints_each_name_value_and_display_string_the_hello_carries(bench: Bench) -> None:
    available = [
        {"name": "instrument_body", "raw_value": 1.0, "text": "100 %"},
        {"name": "rosin", "raw_value": 0.8, "text": "80 %"},
        {"name": "tune \u00b0", "raw_value": 0.5, "text": "0.5 \u00b0"},
    ]

    run = bench.run("--parameters", worker=bench.worker(extra_hello={"parameters_available": available}))

    assert run.code == 0
    assert run.listing() == [
        '  "instrument_body": 1.0   "100 %"',
        '  "rosin": 0.8   "80 %"',
        '  "tune \\u00b0": 0.5   "0.5 \\u00b0"',  # printed as the JSON to paste into host.json, and safe on any console
    ]


def test_parameters_says_plainly_when_the_engine_does_not_report_them_and_invents_nothing(bench: Bench) -> None:
    run = bench.run("--parameters")

    assert run.code == 1
    assert "does not report parameters_available" in run.out
    assert run.listing() == []


@pytest.mark.parametrize(
    "available",
    ["nope", [{"name": "a", "raw_value": "high", "text": "t"}], [{"name": "a", "raw_value": 0.5}], [{"name": "a", "raw_value": 0.1, "text": "t"}] * 161],
)
def test_parameters_that_are_malformed_are_reported_not_listed(bench: Bench, available: object) -> None:
    run = bench.run("--parameters", worker=bench.worker(extra_hello={"parameters_available": available}))

    assert run.code == 1
    assert "malformed" in run.out
    assert run.listing() == []


# -- --twinkle -----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "names", "pitches"),
    [
        ("D", "D D A A B B A", [62, 62, 69, 69, 71, 71, 69]),
        ("c", "C C G G A A G", [60, 60, 67, 67, 69, 69, 67]),
        ("Bb", "Bb Bb F F G G F", [70, 70, 77, 77, 79, 79, 77]),
        ("F#", "F# F# C# C# D# D# C#", [66, 66, 73, 73, 75, 75, 73]),
    ],
)
def test_the_first_twinkle_phrase_is_the_scale_degrees_one_one_five_five_six_six_five(key: str, names: str, pitches: list[int]) -> None:
    notes = smoke.twinkle_notes(key)

    assert " ".join(name for name, _pitch, _beat, _beats in notes) == names
    assert [pitch for _name, pitch, _beat, _beats in notes] == pitches
    assert [(beat, beats) for _name, _pitch, beat, beats in notes] == [(0.0, 1.0), (1.0, 1.0), (2.0, 1.0), (3.0, 1.0), (4.0, 1.0), (5.0, 1.0), (6.0, 2.0)]


def test_twinkle_plays_the_first_phrase_in_the_key_and_tempo_asked_for_and_says_what_to_listen_for(bench: Bench) -> None:
    run = bench.run("--twinkle", "D", "80")

    assert run.code == 0
    assert "the first Twinkle phrase in D major at 80 bpm" in run.out
    assert "D-D, A-A, B-B" in run.out and "G-B8" in run.out and "legato_overlap_s" in run.out
    (play,) = bench.plays()
    phrase = play["phrase"]
    assert [note["pitch"] for note in phrase["notes"]] == [62, 62, 69, 69, 71, 71, 69]
    assert phrase["notes"][-1]["dur_s"] == pytest.approx(1.5) and phrase["click"]["bpm"] == 80


@pytest.mark.parametrize(
    ("intent", "joins"),
    [
        (None, [False] * 7),
        ('{"articulation": "legato"}', [False, True, False, True, False, True, False]),
        (r'{\"articulation\": \"legato\"}', [False, True, False, True, False, True, False]),  # what PowerShell 7 delivers
    ],
)
def test_twinkle_applies_the_intent_given_as_json_or_as_powershell_7_delivers_the_escaped_form(
    bench: Bench, intent: str | None, joins: list[bool]
) -> None:
    run = bench.run("--twinkle", "D", "80", *([] if intent is None else ["--intent", intent]))

    assert run.code == 0
    (play,) = bench.plays()
    assert [note["join"] for note in play["phrase"]["notes"]] == joins


@pytest.mark.parametrize("stripped", ["{articulation: legato}", "{articulation:legato,shape:crescendo}", "{vibrato_depth: 0.5}"])
def test_twinkle_with_an_intent_whose_quotes_the_shell_removed_is_refused_and_nothing_reaches_the_double(
    bench: Bench, stripped: str
) -> None:
    run = bench.run("--twinkle", "D", "80", "--intent", stripped)

    assert run.code == 2
    assert "removed the double quotes" in run.out and smoke.INTENT_EXAMPLE in run.out
    assert bench.spawns == [] and bench.plays() == []


def test_twinkle_with_the_escaped_intent_plays_and_with_the_stripped_one_exits_2_with_no_play_request(bench: Bench) -> None:
    played = bench.run("--twinkle", "D", "80", "--intent", r'{\"articulation\": \"legato\"}')
    plays_after_the_valid_one = len(bench.plays())
    refused = bench.run("--twinkle", "D", "80", "--intent", "{articulation:legato,shape:crescendo}")

    assert (played.code, plays_after_the_valid_one) == (0, 1)
    assert refused.code == 2
    assert len(bench.plays()) == plays_after_the_valid_one


def test_read_intent_accepts_strict_json_and_keeps_its_types() -> None:
    assert smoke.read_intent('{"vibrato_depth": 0.5, "articulation": "legato"}') == {"vibrato_depth": 0.5, "articulation": "legato"}


def test_read_intent_gives_the_same_object_for_the_backslash_escaped_form_powershell_7_delivers() -> None:
    assert smoke.read_intent(r'{\"a\": 1, \"b\": \"x\"}') == smoke.read_intent('{"a": 1, "b": "x"}') == {"a": 1, "b": "x"}


def test_read_intent_does_not_change_valid_json_with_an_escaped_quote_inside_a_string() -> None:
    assert smoke.read_intent(r'{"note": "say \"hi\""}') == {"note": 'say "hi"'}


@pytest.mark.parametrize(
    "text",
    ["{articulation:legato,shape:crescendo}", "{vibrato_depth: 0.5}", "{a: 1}", "not json", "[1, 2]", '"a"', r'\"a\"', "", "{"],
)
def test_read_intent_refuses_what_is_not_a_json_object_after_the_one_retry(text: str) -> None:
    with pytest.raises(smoke.Refusal) as refused:
        smoke.read_intent(text)

    assert refused.value.code == 2
    assert smoke.INTENT_EXAMPLE in "\n".join(refused.value.lines)
    assert "Windows PowerShell 5.1 and in PowerShell 7" in "\n".join(refused.value.lines)


def test_every_place_that_shows_an_intent_command_shows_the_backslash_escaped_form() -> None:
    shown = smoke.INTENT_EXAMPLE
    value = shown[shown.index("'") + 1 : shown.rindex("'")]
    docs = (REPO / "docs" / "architecture" / "expressive-output.md").read_text(encoding="utf-8")

    assert value == r'{\"articulation\": \"legato\", \"shape\": \"crescendo\"}'
    assert smoke.read_intent(value) == {"articulation": "legato", "shape": "crescendo"}
    for text in (smoke.__doc__ or "", docs):
        assert "--intent '{\\\"" in text and "--intent '{\"" not in text


MIXED_QUOTES = r'{\"articulation\": "legato\", \"shape\": \"crescendo"}'  # PowerShell 7 delivers it unchanged


def test_an_intent_that_mixes_escaped_and_bare_quotes_is_refused_and_nothing_reaches_the_double(bench: Bench) -> None:
    run = bench.run("--twinkle", "D", "80", "--intent", MIXED_QUOTES)

    assert run.code == 2
    assert "all escaped or none" in run.out and smoke.INTENT_EXAMPLE in run.out
    assert bench.spawns == [] and bench.plays() == []


def test_read_intent_refuses_a_mixed_quote_spelling_rather_than_reading_it_as_a_different_object() -> None:
    with pytest.raises(smoke.Refusal) as refused:
        smoke.read_intent(MIXED_QUOTES)

    assert refused.value.code == 2
    assert "all escaped or none" in "\n".join(refused.value.lines)


@pytest.mark.parametrize("text", [r'{\"a\": \"b"}', r'{\"a\": "b\"}', r'{"a\": \"b\"}'])
def test_read_intent_refuses_a_text_with_one_bare_quote_among_escaped_ones(text: str) -> None:
    with pytest.raises(smoke.Refusal) as refused:
        smoke.read_intent(text)

    assert "all escaped or none" in "\n".join(refused.value.lines)


def test_the_all_escaped_form_still_gives_the_same_object_as_its_json() -> None:
    twinkle = r'{\"articulation\": \"legato\", \"shape\": \"crescendo\", \"shape_amount\": \"slight\"}'

    assert smoke.read_intent(r'{\"a\": 1}') == {"a": 1}
    assert smoke.read_intent(twinkle) == {"articulation": "legato", "shape": "crescendo", "shape_amount": "slight"}


def test_an_all_escaped_text_with_a_backslash_that_precedes_no_quote_reads_as_the_json_of_its_healed_form() -> None:
    assert smoke.read_intent(r'{\"a\": \"b\\c\"}') == json.loads(r'{"a": "b\\c"}') == {"a": "b\\c"}


def test_read_intent_says_the_mix_sentence_only_for_a_text_with_both_spellings() -> None:
    for text in ("{a: 1}", r'{\"a\": }', '{"a": }'):
        with pytest.raises(smoke.Refusal) as refused:
            smoke.read_intent(text)
        assert "all escaped or none" not in "\n".join(refused.value.lines)


def test_read_intent_says_the_shell_removed_the_quotes_only_when_the_text_has_none() -> None:
    with pytest.raises(smoke.Refusal) as stripped:
        smoke.read_intent("{a: 1}")
    with pytest.raises(smoke.Refusal) as broken:
        smoke.read_intent('{"a": }')

    assert "removed the double quotes" in "\n".join(stripped.value.lines)
    assert "removed the double quotes" not in "\n".join(broken.value.lines)


@pytest.mark.parametrize(
    ("key", "bpm", "intent", "says"),
    [
        ("H", "80", None, "KEY"),
        ("D", "fast", None, "BPM"),
        ("D", "500", None, "tempo_bpm"),
        ("D", "80", '{"articulation": "loud"}', "articulation"),
        ("D", "80", "not json", "--intent"),
    ],
)
def test_twinkle_refuses_a_bad_key_tempo_or_intent_before_it_starts_the_host(
    bench: Bench, key: str, bpm: str, intent: str | None, says: str
) -> None:
    run = bench.run("--twinkle", key, bpm, *([] if intent is None else ["--intent", intent]))

    assert run.code == 2
    assert says in run.out
    assert bench.spawns == []


# -- --crash-test --------------------------------------------------------------------------------------------------------


def test_crash_test_stops_the_host_in_mid_phrase_then_plays_once_more_after_the_restart(bench: Bench) -> None:
    run = bench.run("--crash-test", worker=bench.worker("--time-scale", "1"))

    assert run.code == 0
    assert "Crash observed" in run.out and "host_failed" in run.out
    assert "exited (code 4)" in run.out  # the client's own crash line, shown
    assert len(bench.spawns) == 2  # the host was started, stopped, and started again
    assert bench.procs[0].returncode == 4 and bench.procs[1].returncode == 0
    assert [len(play["phrase"]["notes"]) for play in bench.plays()] == [7, 1]
    assert "Played" in run.out


# -- no real worker, no hardware, no write -------------------------------------------------------------------------------


def test_a_run_writes_no_file_and_leaves_no_process_thread_or_temporary_directory(bench: Bench) -> None:
    before = bench.snapshot()

    bench.run("--hello")

    assert bench.snapshot() == before
    assert list(bench.cwd.iterdir()) == [] and list(bench.temp_root.iterdir()) == []
    assert all(proc.poll() is not None for proc in bench.procs)
    assert not [t.name for t in threading.enumerate() if t.name.startswith(THREAD_PREFIX)]


def test_the_smoke_starts_only_the_double_never_the_real_worker(bench: Bench) -> None:
    bench.run("--hello")

    assert len(bench.spawns) == 1
    script = Path(bench.spawns[0][2])
    assert script.parent == bench.scripts
    assert script.resolve() != REAL_WORKER_PATH.resolve()


def test_the_smoke_imports_no_audio_or_copyleft_package() -> None:
    tree = ast.parse(SMOKE_PATH.read_text(encoding="utf-8"))
    imported = {
        (node.module or "").split(".")[0] if isinstance(node, ast.ImportFrom) else alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in (node.names if isinstance(node, ast.Import) else [None])
    }

    assert imported.isdisjoint({"pedalboard", "sounddevice", "numpy", "mido"})


# -- the installer, read but never run -----------------------------------------------------------------------------------

EXAMPLE = {
    "v": 1,
    "engine": "pedalboard",
    "instrument_path": "C:/Program Files/Common Files/VST3/SWAM/Strings/SWAM Violin 3.vst3/Contents/x86_64-win/SWAM Violin 3.vst3",
    "instrument_state_path": None,
    "parameters": {},
    "output": {"device": "Analog (3+4) (RME Babyface Pro)", "channels": [1, 2], "exclusive": False, "sample_rate": None},
    "pitch_range": [55, 100],
    "max_peak_dbfs": -6.0,
    "click": {"level_dbfs": -18.0},
    "control_rate_hz": 100,
    "legato_overlap_s": 0.0,
    "probe_hold": {"pitch": 69, "values": {"expression": 0.6}},
    "controls": {
        "expression": {"cc": 11},
        "vibrato_depth": {"cc": 1},
        "vibrato_rate": {"cc": 19},
        "bow_pressure": {"param": "bow_pressure"},
    },
}


def _installer() -> str:
    return FETCH_PATH.read_text(encoding="utf-8")


def test_the_installer_pins_the_versions_of_the_spikes_venv_on_python_3_12() -> None:
    text = _installer()

    assert "uv venv --python 3.12" in text
    assert "pedalboard==0.9.26" in text and "sounddevice==0.5.6" in text and "numpy==2.5.5" in text


def test_the_installer_writes_the_example_in_shared_mode_and_only_when_it_is_absent() -> None:
    text = _installer()

    block = re.search(r"@'\r?\n(.*?)\r?\n'@", text, re.S)
    assert block is not None
    assert json.loads(block.group(1)) == EXAMPLE
    assert re.search(r"if \(-not \(Test-Path \$Example\)\)", text)


def test_the_installer_never_writes_host_json_and_force_removes_only_the_venv() -> None:
    lines = [line.strip() for line in _installer().splitlines() if not line.strip().startswith("#")]

    assert all(line.startswith("Write-Host") for line in lines if "host.json" in line)
    assert all("$Venv" in line for line in lines if "Remove-Item" in line)


def test_the_installer_prints_the_next_steps_naming_every_smoke_action_and_no_other_flag() -> None:
    text = _installer()
    printed = {flag for line in text.splitlines() if "$Smoke" in line for flag in re.findall(r"--[a-z][a-z-]*", line)}

    assert printed == {"--" + action.replace("_", "-") for action in smoke._ACTIONS} | {"--intent"}
    assert "music: {enabled: true, crew_allowlist: [counselor]}" in text and "Restart the vessel" in text


def _printed_smoke_lines() -> list[tuple[str, str]]:
    """Each Write-Host line of the installer that prints a smoke command, with the Write-Host line before it."""
    lines = _installer().splitlines()
    return [(lines[i - 1], line) for i, line in enumerate(lines) if line.startswith("Write-Host") and "$Smoke" in line and i > 0]


def test_every_printed_smoke_command_is_a_command_and_nothing_else_with_its_explanation_on_a_comment_line_before_it() -> None:
    printed = _printed_smoke_lines()
    shape = re.compile(r"""Write-Host "       \$Smoke --[a-z][a-z-]*(?: D 80)?(?: --intent '\{.*\}')?"$""")

    assert len(printed) >= 6
    for before, line in printed:
        assert shape.fullmatch(line.strip()), f"prose or a bracket after the command: {line}"
        if "--parameters" not in line:
            assert re.fullmatch(r'Write-Host "       # [^"`$]+"', before.strip()), f"no comment line before: {line}"


def test_the_installer_prints_hello_as_its_own_command() -> None:
    assert any(line.strip().endswith('$Smoke --hello"') for _before, line in _printed_smoke_lines())


def test_the_installer_prints_the_intent_with_a_backslash_before_each_quote_inside() -> None:
    (intent_line,) = [line for _before, line in _printed_smoke_lines() if "--intent" in line]

    value = intent_line.split("--intent ", 1)[1].rstrip('"')
    escaped_quote = "\\`\""  # a backslash, then PowerShell's escaped double quote
    assert value.startswith("'{" + escaped_quote + "articulation" + escaped_quote + ": " + escaped_quote + "legato")
    assert not re.search(r'(?<!\\)`"', value)


def _powershells() -> list[str]:
    return [shell for shell in ("powershell", "pwsh") if shutil.which(shell) is not None]


@pytest.mark.skipif(not _powershells(), reason="neither Windows PowerShell nor PowerShell 7 is installed")
@pytest.mark.parametrize("shell", _powershells())
def test_each_printed_smoke_command_runs_in_the_shell_and_delivers_arguments_the_smoke_reads(tmp_path: Path, shell: str) -> None:
    section = _installer()
    section = section[section.index("# 5. What to do next"):]
    root = tmp_path / "root"
    root.mkdir()
    prelude = f"$Root = '{root}'; $DestDir = '{root / 'dest'}'; $Example = '{root / 'ex'}'; $Python = '{root / 'py'}'\n"
    scratch = tmp_path / "next-steps.ps1"
    scratch.write_text(prelude + section, encoding="utf-8")
    stub = tmp_path / "argv_stub.py"
    stub.write_text("import json, sys\nprint(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
    flags = ["-NoProfile", "-NonInteractive"]

    shown = subprocess.run([shell, *flags, "-ExecutionPolicy", "Bypass", "-File", str(scratch)], capture_output=True, text=True, timeout=120)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    commands = [line.strip() for line in shown.stdout.splitlines() if line.strip().startswith('& "python"')]
    assert len(commands) == len(_printed_smoke_lines())
    delivered: list[list[str]] = []
    for command in commands:
        runnable = command.replace('"python" scripts\\musichost_smoke.py', f'"{sys.executable}" "{stub}"')
        assert runnable != command
        done = subprocess.run([shell, *flags, "-Command", runnable], capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, f"{command}: {done.stdout}{done.stderr}"
        delivered.append(json.loads(done.stdout))

    assert [argv[0] for argv in delivered] == ["--parameters", "--contract", "--hello", "--note", "--controls", "--twinkle", "--crash-test"]
    twinkle = next(argv for argv in delivered if argv[0] == "--twinkle")
    assert twinkle[1:4] == ["D", "80", "--intent"]
    assert smoke.read_intent(twinkle[4]) == {"articulation": "legato", "shape": "crescendo", "shape_amount": "slight"}
    assert all(len(argv) == 1 for argv in delivered if argv[0] != "--twinkle")


@pytest.mark.skipif(shutil.which("powershell") is None, reason="Windows PowerShell parses the script")
def test_the_installer_parses_without_errors() -> None:
    command = (
        "$errors = $null; $tokens = $null; "
        f"[System.Management.Automation.Language.Parser]::ParseFile('{FETCH_PATH}', [ref]$tokens, [ref]$errors) | Out-Null; "
        "if ($errors.Count -gt 0) { $errors | ForEach-Object { $_.ToString() }; exit 1 }; 'parsed'"
    )

    done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, text=True, timeout=120)

    assert done.returncode == 0, done.stdout + done.stderr
