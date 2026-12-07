# BF-1045 (#2087): the nightly's test map capture runs its passes under the console interpreter

**Drafted by:** claude-architect (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1045a), saved by the orchestrator
**Status:** Ready to build from main after the Bridge alert wave merges; re-verify the anchors in "Check again at build time".
**Number:** BF-1045 (#2087), already allocated.
**Dependencies:** AD-1391 S2b (the capture, D15 spawn naming), S4b/S4c (the nightly run stage and launcher). None is changed in design.
**Estimated tests:** 10 new test functions (17 cases with the changed ones), 2 changed, in `tests/test_ad1391_map_capture.py` and `tests/test_ad1391_nightly_gate.py`.

---

## 1. Problem

The task starts `scripts/nightly_gate.py` under `D:\ProbOS\.venv\Scripts\pythonw.exe` (`docs/development/nightly-gate.md:61-62`), and `SystemRunner.reexec` starts the run stage under `sys.executable` (`nightly_gate.py:275`). The run stage calls `default_map_hook()` (:1480). That builds `testmap_store.CaptureHook` without an interpreter (:204-216), and `CaptureHook.capture` calls `select_tests.capture_map` (`testmap_store.py:237`, :270-275). `capture_command` puts `sys.executable` first in each pass's argv (`select_tests.py:2519`). `run_capture_pass` starts the supervisor under `getattr(sys, "_base_executable", "") or sys.executable` with `CREATE_NEW_PROCESS_GROUP` only (:2639-2644).

Under the task, pytest in each pass therefore runs under the venv's `pythonw.exe`. A test that spawns `sys.executable` spawns `pythonw.exe`, and the audit hook records the program `pythonw` (`_capture_audit.program_name`, :91-123). `test_an_installed_hook_records_its_start_opens_and_spawns` expects `python` (:599-603) and fails in pass 2 (night 2026-12-06, `testmap-census-pass-2.log:63`). The wrapper runs under `default_python(sys.executable)`, the sibling `python.exe` (:323-330, :1468).

## 2. Solution

- Add `select_tests.console_interpreter(executable)`, which returns `python.exe` beside a `pythonw.exe` (any case), else `executable`. This is the rule of `nightly_gate.default_python`.
- `capture_command` takes `python`, used as given; when it is `None` the command uses `console_interpreter(sys.executable)`.
- `capture_map` takes `python` and hands it to both passes through `shared`. `_capture_pass` hands it to `capture_command`.
- `run_capture_pass` starts the supervisor under `console_interpreter` of the base interpreter, with `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` on Windows.
- `CaptureHook` takes `python` and hands it to its capture. `default_map_hook(python)` passes it to `CaptureHook`. `main` calls `default_map_hook(options.python)`.
- Two texts state the interpreter.

Rejected:
- Accepting `pythonw` in the test: the Captain ruled for the capture, and the capture can change (D3).
- Computing the interpreter only inside `select_tests`: a nightly `--python` would not reach the capture.
- `nightly_gate.default_python` calling into `select_tests`: the launcher would load the selector.
- Setting `CREATE_NO_WINDOW` only when the caller has no console: a second branch, and no consumer reads the difference (D2).

## 3. Decisions

- **D1, the interpreter is handed down, with a default.** `python` is `Path | str | None` on `capture_command`, `capture_map`, `CaptureHook` and `default_map_hook`, and is a required keyword on the private `_capture_pass`. `None` means `console_interpreter(sys.executable)` in `capture_command`. A given value is used as given. Under `python.exe`, `str(console_interpreter(sys.executable)) == sys.executable`, so a caller that gives no `python` keeps the argv it had; a `python` that is given, such as the nightly's `--python` (D4), is the interpreter the pass uses. `select_tests` does not load `nightly_gate`; T3 pins `console_interpreter` to `nightly_gate.default_python`.
- **D2, the supervisor.**
  - Its interpreter is `console_interpreter(getattr(sys, "_base_executable", "") or sys.executable)`, with `-I` as before.
  - On Windows its flags are `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`, the pair `SystemRunner.run_pytest` uses (`nightly_gate.py:303`).
  - With `CREATE_NO_WINDOW` a console interpreter gets a hidden console and no window. The supervisor's `Popen` passes no creation flags (`_gate_process_supervisor.py:197-204`), so the pass and the supervisor's `taskkill` (:16-23) attach to that hidden console.
  - Unchanged: the Job object, assigned to the handle after creation (`run_test_gate.py:425-429`); the release order (:2649-2662); `end_pass_tree` (:2543-2562), reached from `finally` (:2673-2674); `_parent_is_alive` (`_gate_process_supervisor.py:48`); the POSIX branch (`start_new_session`).
  - For a caller that runs under `python.exe` and gives no `python`, both argv lists are unchanged, and on Windows the supervisor gets its own hidden console where it shared the caller's before. Output already goes to the pass log. Nothing in `scripts/` sends a console control event (Absence Verified).
- **D3, the capture changes, the test does not.** D15 names a spawn by its program's base name. `NON_PYTHON_PROGRAMS` (:461) excludes neither `python` nor `pythonw` (:2744). `capture_environment` (:2464-2510) chooses no interpreter. The test keeps `python`.
- **D4, explicit `python` from the nightly.** `NightOptions.python` is `args.python or default_python(sys.executable)` (:1468): the wrapper's interpreter. The capture's passes run pytest under the same file the wrapper runs.
- **D5, night 1 (2026-12-05).**
  - Not from the interpreter: night 2's pass 1 ran the same node under the same `pythonw.exe`, task and capture environment, and passed (`2026-12-06\testmap-census-pass-1.log:1482`).
  - Not from the hook: the hook's open handling calls `os.path.abspath` and `os.path.normcase` (`_capture_audit.py:158-167`) and opens no target path.
  - The flake record takes canonical full-gate pairs only (`gate_flake_record.py:3-21`, `schema_notes[0]`). The capture writes no gate manifest, so the record cannot take the night.
  - Measured 2026-12-06 (Section 7.7): the TEMP volume, not the interpreter (C: 57-101 failed opens per 32,000, G: 0-3). The release-file barrier's one-shot open is a test defect, filed and repaired as BF-1046 (#2088) in the same batch.

## Section 1: `scripts/select_tests.py`

The index holds LF; the working tree checks out CRLF. Blocks are LF.

### 1a. `console_interpreter` and `capture_command` (approximately :2513-2519)

SEARCH:
```python
def capture_command(
    *, targets: Sequence[str], rc_file: Path, workers: int | None, marker: str
) -> list[str]:
    """One capture pass. ``workers`` ``None`` runs it in one process (pass 2).
    ``-o addopts=`` is mandatory: ``pyproject.toml`` sets ``-n 16``."""
    command = [
        sys.executable,
        "-m",
        "pytest",
```
REPLACE:
```python
def console_interpreter(executable: str | Path) -> Path:
    """``python.exe`` beside ``executable`` when its name is ``pythonw.exe`` (any
    case), else ``executable``. BF-1045: a process started under ``pythonw.exe``
    may have no console, and a pass run under it spawns ``pythonw.exe`` wherever
    a test spawns ``sys.executable``. ``nightly_gate.default_python`` applies the
    same rule (a test pins the two together); this module does not load
    ``nightly_gate``."""
    path = Path(executable)
    return path.with_name("python.exe") if path.name.lower() == "pythonw.exe" else path


def capture_command(
    *,
    targets: Sequence[str],
    rc_file: Path,
    workers: int | None,
    marker: str,
    python: Path | str | None = None,
) -> list[str]:
    """One capture pass. ``workers`` ``None`` runs it in one process (pass 2).
    ``-o addopts=`` is mandatory: ``pyproject.toml`` sets ``-n 16``.

    BF-1045: pytest runs under ``python`` as given; ``None`` gives
    :func:`console_interpreter` of ``sys.executable``."""
    interpreter = console_interpreter(sys.executable) if python is None else python
    command = [
        str(interpreter),
        "-m",
        "pytest",
```

### 1b. The supervisor's interpreter and flags (approximately :2631-2644)

SEARCH:
```python
    contained from its start. The supervisor runs on the base interpreter
    (``sys._base_executable``, as ``multiprocessing`` does on Windows), so no
    venv launcher starts a process before the containment, and with ``-I``, so
    the capture's hook does not load in it and it writes no record (its child
    inherits the capture's environment unchanged). Every return, a green one
    included, ends the pass's whole tree (:func:`end_pass_tree`)."""
    gate = _load_sibling("_select_tests_run_test_gate", "run_test_gate.py")
    supervisor = Path(__file__).resolve().with_name("_gate_process_supervisor.py")
    interpreter = getattr(sys, "_base_executable", "") or sys.executable
    extra: dict[str, Any] = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if os.name == "nt"
        else {"start_new_session": True}
    )
```
REPLACE:
```python
    contained from its start. The supervisor runs on the base interpreter
    (``sys._base_executable``, as ``multiprocessing`` does on Windows), so no
    venv launcher starts a process before the containment, and with ``-I``, so
    the capture's hook does not load in it and it writes no record (its child
    inherits the capture's environment unchanged). Every return, a green one
    included, ends the pass's whole tree (:func:`end_pass_tree`).

    BF-1045: the supervisor runs on :func:`console_interpreter` of the base
    interpreter. On Windows it starts with ``CREATE_NO_WINDOW`` as well as
    ``CREATE_NEW_PROCESS_GROUP``, so it gets a console without a window, and
    the command it starts without creation flags attaches to that console."""
    gate = _load_sibling("_select_tests_run_test_gate", "run_test_gate.py")
    supervisor = Path(__file__).resolve().with_name("_gate_process_supervisor.py")
    interpreter = str(console_interpreter(getattr(sys, "_base_executable", "") or sys.executable))
    extra: dict[str, Any] = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
        if os.name == "nt"
        else {"start_new_session": True}
    )
```

### 1c. `_capture_pass` (approximately :2870-2873 and :2885)

SEARCH:
```python
    repo_root: Path,
    watch: _Watch,
) -> dict[str, Any]:
    """Run one pass; its figures, with its coverage data file under ``data_file``."""
```
REPLACE:
```python
    repo_root: Path,
    watch: _Watch,
    python: Path | str | None,
) -> dict[str, Any]:
    """Run one pass; its figures, with its coverage data file under ``data_file``.
    BF-1045: ``python`` goes to :func:`capture_command`."""
```

SEARCH:
```python
        capture_command(targets=targets, rc_file=rc_file, workers=workers, marker=marker),
```
REPLACE:
```python
        capture_command(
            targets=targets, rc_file=rc_file, workers=workers, marker=marker, python=python
        ),
```

### 1d. `capture_map` (approximately :2979-2999 and :3069-3075)

SEARCH:
```python
    limits: CaptureLimits | None = None,
    charge: Callable[[], float | None] = commit_charge_percent,
) -> tuple[Path | None, list[str]]:
```
REPLACE:
```python
    limits: CaptureLimits | None = None,
    charge: Callable[[], float | None] = commit_charge_percent,
    python: Path | str | None = None,
) -> tuple[Path | None, list[str]]:
```

SEARCH:
```python
    :func:`keep_pass_log` (S2b P-16): a red or stopped pass names its nodes.
    """
    limits = limits or CaptureLimits()
```
REPLACE:
```python
    :func:`keep_pass_log` (S2b P-16): a red or stopped pass names its nodes.
    BF-1045: both passes run pytest under ``python`` (:func:`capture_command`).
    """
    limits = limits or CaptureLimits()
```

SEARCH:
```python
            "repo_root": repo_root,
            "watch": watch,
        }
```
REPLACE:
```python
            "repo_root": repo_root,
            "watch": watch,
            "python": python,
        }
```

## Section 2: `scripts/testmap_store.py`

### 2a. `CaptureHook.__init__` (approximately :230-238)

SEARCH:
```python
        capture: Callable[..., tuple[Path | None, list[str]]] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.repo_root = repo_root
        self.store = store
        self.outcome = outcome
        self._lock_factory = lock_factory
        self._capture = capture or selector.capture_map
        self._clock = clock or (lambda: datetime.now(timezone.utc))
```
REPLACE:
```python
        capture: Callable[..., tuple[Path | None, list[str]]] | None = None,
        clock: Callable[[], datetime] | None = None,
        python: Path | str | None = None,
    ) -> None:
        self.repo_root = repo_root
        self.store = store
        self.outcome = outcome
        self._lock_factory = lock_factory
        self._capture = capture or selector.capture_map
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        # BF-1045: the interpreter the capture's passes run pytest under; None
        # leaves the capture's default (select_tests.capture_command).
        self.python = python
```

### 2b. The capture call (approximately :270-275)

SEARCH:
```python
                targets=["tests"],
                output=scratch / "testmap.json",
                census=archive_dir / CENSUS_NAME,
            )
```
REPLACE:
```python
                targets=["tests"],
                output=scratch / "testmap.json",
                census=archive_dir / CENSUS_NAME,
                python=self.python,
            )
```

## Section 3: `scripts/nightly_gate.py`

### 3a. Module docstring (approximately :38-39)

SEARCH:
```
Nothing here pushes or writes to GitHub. The task runs it under ``pythonw.exe``, which has no
console, so it never prints: it logs to ``<state root>/nightly-gate.log``.
```
REPLACE:
```
Nothing here pushes or writes to GitHub. The task runs it under ``pythonw.exe``, which may have
no console, so it never prints: it logs to ``<state root>/nightly-gate.log``. The wrapper, and
pytest in each pass of the test map capture, run under ``--python``, by default ``python.exe``
beside it (``default_python``; BF-1045).
```

### 3b. `default_map_hook` (approximately :204-216)

SEARCH:
```python
def default_map_hook() -> MapHook:
    """The hook the nightly calls: AD-1391 S2b's capture (``scripts/testmap_store.py``).

    It captures in this script's own checkout, which the launcher put on the night's commit,
    and refuses any other commit. Its outcomes are this module's ``MapOutcome`` class.
    """
    store = _load("_nightly_gate_map_store", _SCRIPTS / "testmap_store.py")
    return store.CaptureHook(
        repo_root=_SCRIPTS.parent,
        store=store.default_store(os.environ),
        outcome=ns.MapOutcome,
        lock_factory=_gate_module().GateLock,
    )
```
REPLACE:
```python
def default_map_hook(python: Path | str | None = None) -> MapHook:
    """The hook the nightly calls: AD-1391 S2b's capture (``scripts/testmap_store.py``).

    It captures in this script's own checkout, which the launcher put on the night's commit,
    and refuses any other commit. Its outcomes are this module's ``MapOutcome`` class.
    BF-1045: ``python`` is the interpreter the capture's passes run pytest under; the run stage
    passes ``NightOptions.python``, the wrapper's. ``None`` leaves the capture's default.
    """
    store = _load("_nightly_gate_map_store", _SCRIPTS / "testmap_store.py")
    return store.CaptureHook(
        repo_root=_SCRIPTS.parent,
        store=store.default_store(os.environ),
        outcome=ns.MapOutcome,
        lock_factory=_gate_module().GateLock,
        python=python,
    )
```

### 3c. `main` (approximately :1480)

SEARCH:
```python
            return _run_stage(options, active, hook or default_map_hook())
```
REPLACE:
```python
            return _run_stage(options, active, hook or default_map_hook(options.python))
```

### 3d. `default_python`'s docstring (approximately :331)

SEARCH:
```python
    ``pythonw.exe`` has no console, and the wrapper writes to its console, so the nightly runs
    the sibling ``python.exe`` with its output sent to a log file.
```
REPLACE:
```python
    ``pythonw.exe`` may have no console, and the wrapper writes to its console, so the nightly runs
    the sibling ``python.exe`` with its output sent to a log file.
```

## Section 4: `docs/development/nightly-gate.md` (approximately :54)

SEARCH:
```
All three `Test-Path` lines must print `True`. The task runs `pythonw.exe`; the gate itself runs under `python.exe` beside it.
```
REPLACE:
```
All three `Test-Path` lines must print `True`. The task runs `pythonw.exe`; the gate itself, and pytest in each pass of the test map capture, run under `python.exe` beside it, started without a console window (BF-1045).
```

## Section 5: `tests/test_ad1391_map_capture.py`

### 5a. New tests after `test_the_two_pass_commands` (approximately :948-950)

SEARCH:
```python
    assert _has_pair(second, "-m", "process_timing")
    assert _has_pair(second, "-n", "0")
    assert not any(item.startswith("--dist") for item in second)
```
REPLACE:
```python
    assert _has_pair(second, "-m", "process_timing")
    assert _has_pair(second, "-n", "0")
    assert not any(item.startswith("--dist") for item in second)


# BF-1045 (#2087): the interpreter each pass's pytest and its supervisor run under.


def test_the_pass_command_runs_under_the_given_python(tmp_path: Path) -> None:
    rc_file = tmp_path / "pass.coveragerc"
    for given in (tmp_path / "venv" / "Scripts" / "python.exe", tmp_path / "other" / "pythonw.exe"):
        for form in (given, str(given)):
            command = select_tests.capture_command(
                targets=["tests"], rc_file=rc_file, workers=None, marker="process_timing", python=form
            )
            assert command[:3] == [str(given), "-m", "pytest"]


@pytest.mark.parametrize(
    ("name", "expected"),
    [pytest.param("pythonw.exe", "python.exe", id="pythonw"), pytest.param("python.exe", "python.exe", id="python")],
)
def test_the_pass_command_defaults_to_the_console_interpreter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, expected: str
) -> None:
    scripts = tmp_path / "Scripts"
    monkeypatch.setattr(sys, "executable", str(scripts / name))
    command = select_tests.capture_command(
        targets=["tests"], rc_file=tmp_path / "pass.coveragerc", workers=None, marker="process_timing"
    )
    assert command[0] == str(scripts / expected)


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("pythonw.exe", id="pythonw"),
        pytest.param("PythonW.EXE", id="pythonw-capitals"),
        pytest.param("python.exe", id="python"),
        pytest.param("python3", id="no-exe"),
    ],
)
def test_the_console_interpreter_is_the_nightly_s_rule(tmp_path: Path, name: str) -> None:
    executable = tmp_path / "Scripts" / name
    expected = nightly_gate.default_python(str(executable))
    assert select_tests.console_interpreter(executable) == expected
    assert select_tests.console_interpreter(str(executable)) == expected


class _Launched(Exception):
    """Raised by the recording ``Popen`` once it has the supervisor's launch; no process starts."""


def _supervisor_launch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, base: Path
) -> tuple[list[str], dict[str, Any], list[str]]:
    """The argv and keyword arguments ``run_capture_pass`` hands to ``Popen`` when ``base`` is
    ``sys._base_executable``, and the pass's command."""
    monkeypatch.setattr(sys, "_base_executable", str(base), raising=False)
    seen: list[tuple[list[str], dict[str, Any]]] = []

    def record(argv: Sequence[str], **kwargs: Any) -> Any:
        seen.append((list(argv), kwargs))
        raise _Launched

    monkeypatch.setattr(select_tests.subprocess, "Popen", record)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    watch = select_tests._Watch(
        deadline=time.monotonic() + 600,
        limits=select_tests.CaptureLimits(),
        scratch=scratch,
        charge=lambda: None,
    )
    command = [str(tmp_path / "venv" / "Scripts" / "python.exe"), "-c", "pass"]
    with pytest.raises(_Launched):
        select_tests.run_capture_pass(
            command, cwd=tmp_path, environment={}, log=tmp_path / "pass.log", watch=watch
        )
    (launch,) = seen
    return launch[0], launch[1], command


@pytest.mark.parametrize("name", [pytest.param("pythonw.exe", id="pythonw"), pytest.param("python.exe", id="python")])
def test_the_supervisor_runs_on_the_console_base_interpreter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    base = tmp_path / "base"
    argv, _kwargs, command = _supervisor_launch(tmp_path, monkeypatch, base / name)
    assert argv[:2] == [str(base / "python.exe"), "-I"]
    assert argv[argv.index("--") + 1 :] == command


def test_the_supervisor_starts_without_a_window_in_its_own_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _argv, kwargs, _command = _supervisor_launch(tmp_path, monkeypatch, tmp_path / "base" / "python.exe")
    if ON_WINDOWS:
        assert kwargs["creationflags"] == subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        assert "start_new_session" not in kwargs
    else:
        assert kwargs["start_new_session"] is True and "creationflags" not in kwargs


def test_each_pass_runs_under_the_capture_s_python(
    planted_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    python = tmp_path / "venv" / "Scripts" / "python.exe"
    seen: list[tuple[str, Any]] = []

    def fake_pass(name: str, **arguments: Any) -> dict[str, Any]:
        seen.append((name, arguments["python"]))
        return {
            "name": name,
            "workers": arguments["workers"],
            "targets": len(arguments["targets"]),
            "exit_code": 0 if len(seen) == 1 else 1,
            "stopped": "",
            "seconds": 0.0,
            "data_file": "unused",
        }

    monkeypatch.setattr(select_tests, "_capture_pass", fake_pass)
    monkeypatch.setattr(select_tests, "collected_nodes", lambda records: ((), ("tests/test_t.py::test_x",)))
    destination, errors = select_tests.capture_map(
        repo_root=planted_repo,
        targets=["tests"],
        output=tmp_path / "map.json",
        census=None,
        workers=1,
        charge=lambda: CALM,
        python=python,
    )
    assert destination is None and len(errors) == 1
    assert seen == [(select_tests.CAPTURE_PASSES[0], python), (select_tests.CAPTURE_PASSES[1], python)]


def test_a_pass_command_names_the_capture_s_python(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    commands: list[list[str]] = []

    def fake_run(command: Sequence[str], **kwargs: Any) -> tuple[int | None, str]:
        commands.append(list(command))
        return 0, ""

    monkeypatch.setattr(select_tests, "run_capture_pass", fake_run)
    python = tmp_path / "venv" / "Scripts" / "python.exe"
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    watch = select_tests._Watch(
        deadline=time.monotonic() + 600, limits=select_tests.CaptureLimits(), scratch=scratch, charge=lambda: None
    )
    select_tests._capture_pass(
        select_tests.CAPTURE_PASSES[1],
        targets=["tests/test_t.py"],
        workers=None,
        marker="process_timing",
        scratch=scratch,
        hook_dir=tmp_path / "hook",
        records=tmp_path / "rec",
        repo_root=tmp_path,
        watch=watch,
        python=python,
    )
    assert [command[:3] for command in commands] == [[str(python), "-m", "pytest"]]
```

### 5b. The chain test's capture accepts the hook's `python` (approximately :1561-1564)

SEARCH:
```python
    def capture(
        *, repo_root: Path, targets: list[str], output: Path, census: Path
    ) -> tuple[Path | None, list[str]]:
        events.append("capture")
```
REPLACE:
```python
    def capture(
        *, repo_root: Path, targets: list[str], output: Path, census: Path, python: Path | str | None = None
    ) -> tuple[Path | None, list[str]]:
        # BF-1045: the hook hands its python to the capture; this hook was built without one.
        assert python is None
        events.append("capture")
```

### 5c. `default_map_hook` and `CaptureHook` hand the interpreter on (approximately :1626-1627)

SEARCH:
```python
    assert hook.repo_root == SCRIPTS.parent
    assert hook.store == tmp_path / "local" / "ProbOS-gate" / "maps"
```
REPLACE:
```python
    assert hook.repo_root == SCRIPTS.parent
    assert hook.store == tmp_path / "local" / "ProbOS-gate" / "maps"
    assert hook.python is None


def test_default_map_hook_hands_on_the_nightly_s_python(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    python = tmp_path / "venv" / "Scripts" / "python.exe"
    assert nightly_gate.default_map_hook(python).python == python


def test_the_capture_hook_hands_its_python_to_the_capture(hermetic_git: None, tmp_path: Path) -> None:
    repo, commit, tree = _init_repo(tmp_path, BASE_FILES)
    receipt = _write_receipt(tmp_path / "receipt.json", commit=commit, tree=tree)
    python = tmp_path / "venv" / "Scripts" / "python.exe"
    calls: list[dict[str, Any]] = []

    def capture(**arguments: Any) -> tuple[Path | None, list[str]]:
        calls.append(arguments)
        return None, ["planted: no map"]

    hook = _testmap_store_under_test.CaptureHook(
        repo_root=repo,
        store=tmp_path / "store",
        outcome=nightly_gate.ns.MapOutcome,
        lock_factory=lambda path: _RecordingLock([]),
        capture=capture,
        python=python,
    )

    outcome = hook.capture(commit=commit, tree=tree, receipt=receipt, archive_dir=tmp_path / "archive")

    assert outcome.status == "error"
    assert [call["python"] for call in calls] == [python]
```

## Section 6: `tests/test_ad1391_nightly_gate.py` (approximately :821-822)

SEARCH:
```python
    assert ng.default_python(str(scripts / "PythonW.EXE")) == scripts / "python.exe"
    assert ng.default_python(str(scripts / "python.exe")) == scripts / "python.exe"
```
REPLACE:
```python
    assert ng.default_python(str(scripts / "PythonW.EXE")) == scripts / "python.exe"
    assert ng.default_python(str(scripts / "python.exe")) == scripts / "python.exe"


def test_the_run_stage_hands_its_python_to_the_map_hook(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BF-1045: without a hook, the run stage builds the map hook with the wrapper's interpreter."""
    given: list[Any] = []

    def hook_for(python: Any) -> RecordingHook:
        given.append(python)
        return RecordingHook()

    monkeypatch.setattr(ng, "default_map_hook", hook_for)

    code = ng.main(_main_args(tmp_path), runner=FakeRunner(gate, tmp_path, outcomes=["green"]), environ={})

    assert code == ng.EXIT_RECORDED and given == [tmp_path / "python.exe"]
```

SEARCH:
```python
    assert printed == [], "pythonw.exe has no console: the nightly logs, it never prints"
```
REPLACE:
```python
    assert printed == [], "pythonw.exe may have no console: the nightly logs, it never prints"
```

## Section 7: Tests, proof and measurement

### 7.1 Test ids and their result on the base source (B1)

B1 = Sections 5 and 6 applied, Sections 1 to 3 not applied, on Windows. File parts: `M` = `tests/test_ad1391_map_capture.py::`, `N` = `tests/test_ad1391_nightly_gate.py::`.

| Id | Test | On the base source |
|---|---|---|
| T1 | `M test_the_pass_command_runs_under_the_given_python` | TypeError: unexpected keyword argument 'python' |
| T2a | `M test_the_pass_command_defaults_to_the_console_interpreter[pythonw]` | AssertionError: argv[0] names pythonw.exe |
| T2b | `M ...defaults_to_the_console_interpreter[python]` | pass (control) |
| T3a-d | `M test_the_console_interpreter_is_the_nightly_s_rule[pythonw, pythonw-capitals, python, no-exe]` | AttributeError: no `console_interpreter` (4 failed) |
| T4a | `M test_the_supervisor_runs_on_the_console_base_interpreter[pythonw]` | AssertionError: argv[0] names base pythonw.exe |
| T4b | `M ...console_base_interpreter[python]` | pass (control) |
| T5 | `M test_the_supervisor_starts_without_a_window_in_its_own_group` | AssertionError: creationflags lacks CREATE_NO_WINDOW (on POSIX: pass) |
| T6 | `M test_each_pass_runs_under_the_capture_s_python` | TypeError: capture_map() unexpected keyword argument 'python' |
| T7 | `M test_a_pass_command_names_the_capture_s_python` | TypeError: _capture_pass() unexpected keyword argument 'python' |
| T8 | `M test_the_capture_hook_hands_its_python_to_the_capture` | TypeError: CaptureHook() unexpected keyword argument 'python' |
| T9 | `M test_default_map_hook_hands_on_the_nightly_s_python` | TypeError: default_map_hook() takes 0 positional arguments |
| C1 | `M test_a_captured_map_is_what_the_selector_selects_from` (changed) | pass (control) |
| C2 | `M test_default_map_hook_is_the_capture_hook` (changed) | AttributeError: no attribute 'python' |
| T10 | `N test_the_run_stage_hands_its_python_to_the_map_hook` | TypeError: hook_for() missing 1 required positional argument |

Expected B1 result on Windows: 14 failed, 3 passed.

### 7.2 Pinned unchanged and green after the edit

`test_the_two_pass_commands`, `test_a_pass_stops_at_each_limit`, `test_an_installed_hook_records_its_start_opens_and_spawns`, `test_a_multiprocessing_child_is_named_by_its_application`, the planted captures in `tests/test_ad1391_map_capture.py`; `test_the_wrapper_runs_under_the_console_interpreter`, `test_the_nightly_imports_no_network_module_and_never_prints` in `tests/test_ad1391_nightly_gate.py` (the second only gains "may have" in its assertion message, the second pair of Section 6).

### 7.3 Builder commands (PowerShell, from the worktree root)

B1 (after Sections 5 and 6, before Sections 1 to 3):
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest "tests/test_ad1391_map_capture.py::test_the_pass_command_runs_under_the_given_python" "tests/test_ad1391_map_capture.py::test_the_pass_command_defaults_to_the_console_interpreter" "tests/test_ad1391_map_capture.py::test_the_console_interpreter_is_the_nightly_s_rule" "tests/test_ad1391_map_capture.py::test_the_supervisor_runs_on_the_console_base_interpreter" "tests/test_ad1391_map_capture.py::test_the_supervisor_starts_without_a_window_in_its_own_group" "tests/test_ad1391_map_capture.py::test_each_pass_runs_under_the_capture_s_python" "tests/test_ad1391_map_capture.py::test_a_pass_command_names_the_capture_s_python" "tests/test_ad1391_map_capture.py::test_a_captured_map_is_what_the_selector_selects_from" "tests/test_ad1391_map_capture.py::test_default_map_hook_is_the_capture_hook" "tests/test_ad1391_map_capture.py::test_default_map_hook_hands_on_the_nightly_s_python" "tests/test_ad1391_map_capture.py::test_the_capture_hook_hands_its_python_to_the_capture" "tests/test_ad1391_nightly_gate.py::test_the_run_stage_hands_its_python_to_the_map_hook" -n 0 -q -p no:randomly
```
Focused (after Sections 1 to 6):
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1391_map_capture.py tests/test_ad1391_nightly_gate.py tests/test_ad1391_nightly_launcher.py tests/test_ad1391_nightly_bisect.py tests/test_ad1391_nightly_bisect_scratch.py tests/test_ad1391_s5_standing_orders.py tests/test_ad1391_s6_bf_corpus.py tests/test_ad1270f_impact_selector.py -n 0 -q -p no:randomly
```

### 7.4 Tests changed knowingly (for the PR)

- `test_a_captured_map_is_what_the_selector_selects_from`: its stand-in capture accepts the `python` that `CaptureHook` now hands on, and asserts it is None for a hook built without one.
- `test_default_map_hook_is_the_capture_hook`: asserts the hook's `python` is None when `default_map_hook` is called without one.

### 7.5 Proof of pass 2 (orchestrator, before the merge, at a quiet moment announced on #1968)

1. Hold no other work. Make a detached proof worktree at the build head: `git worktree add --detach D:\ProbOS-worktrees\bf1045-proof <build head>`. Make a control worktree at the base: `git worktree add --detach D:\ProbOS-worktrees\bf1045-control <base main>`. Do not use `D:\ProbOS-worktrees\nightly`.
2. Write the harness `%LOCALAPPDATA%\ProbOS-gate\bf1045-proof\prove_pass2.py`, outside every worktree, from 7.6.
3. Control first: `Start-Process -FilePath D:\ProbOS\.venv\Scripts\pythonw.exe -ArgumentList '"<harness>"','"D:\ProbOS-worktrees\bf1045-control"','"<state>\control"' -WorkingDirectory D:\ProbOS-worktrees\bf1045-control -Wait`.
4. Then the build head: the same command with `bf1045-proof` and `<state>\proof`. While pass 2 runs, record `Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*_gate_process_supervisor.py*' } | Select-Object ProcessId, ExecutablePath, CommandLine`.
5. Read `facts.json`, `testmap-census.json` and `testmap-census-pass-2.log` in each output directory.

Expected for the control: `facts.json` `python_passed` false; census `passes[1].exit_code` 1; the pass-2 log names `test_an_installed_hook_records_its_start_opens_and_spawns` as FAILED.

Expected for the proof:
- `facts.json` `python` is `D:\ProbOS\.venv\Scripts\python.exe` and `python_passed` is true.
- Census `passes[0].exit_code` 0.
- `passes[1]`: `workers` null, `targets` equal to `len(marked_files)`, `exit_code` 0, and its log's summary line has no `failed`. `errors` is `[]` and `map` names the output's `testmap.json`.
- The process query shows the supervisor's `ExecutablePath` as the base `python.exe` (the `home` of `D:\ProbOS\.venv\pyvenv.cfg`) and the supervisor's command line containing `-I`.

The night 2 figure is 20 marked files; a different count at the build head is reported, not refused. Pass 1 of the full suite is proven by the next scheduled night.

### 7.6 The harness (outside the repository, ASCII)

Corrected by the orchestrator on 2026-12-06 (see 7.9): the listing of the marked files runs with the checkout's `src` on PYTHONPATH, as the capture's passes do; `facts.json` also records `marked_nodes` and `listing_exit`.

```python
"""BF-1045 proof: the capture's passes started from pythonw.exe, as the nightly's run stage starts them."""
import importlib.util
import inspect
import json
import os
import subprocess
import sys
from pathlib import Path

worktree, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ng = load("proof_nightly_gate", worktree / "scripts" / "nightly_gate.py")
st = load("proof_select_tests", worktree / "scripts" / "select_tests.py")
gate = load("proof_run_test_gate", worktree / "scripts" / "run_test_gate.py")
python = ng.default_python(sys.executable)
facts = {"executable": sys.executable, "base_executable": getattr(sys, "_base_executable", None), "python": str(python)}
listed = subprocess.run(
    [str(python), "-m", "pytest", "tests", "--collect-only", "-q", "-m", "process_timing", "-n", "0",
     "-p", "no:randomly", "-p", "no:cacheprovider"],
    cwd=worktree, capture_output=True, text=True, encoding="utf-8", errors="replace",
    # the orchestrator's correction of the contract's harness: the listing imports the checkout it lists, as the capture's
    # passes do (capture_environment puts <repo_root>/src on PYTHONPATH); without it 42 modules fail to import and 9 of the 20 files are listed
    env={**os.environ, "PYTHONPATH": os.pathsep.join([str(worktree / "src")] + ([os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else []))},
    creationflags=subprocess.CREATE_NO_WINDOW,
)
files = sorted({line.split("::", 1)[0] for line in listed.stdout.splitlines() if "::" in line})
facts["marked_files"] = files
facts["marked_nodes"] = sum(1 for line in listed.stdout.splitlines() if "::" in line)
facts["listing_exit"] = listed.returncode
extra = {"python": python} if "python" in inspect.signature(st.capture_map).parameters else {}
facts["python_passed"] = bool(extra)
try:
    with gate.GateLock(st.gate_lock_path(worktree)):
        destination, errors = st.capture_map(
            repo_root=worktree, targets=files, output=out / "testmap.json",
            census=out / "testmap-census.json", workers=8, **extra,
        )
    facts.update(map=None if destination is None else str(destination), errors=errors)
except Exception as exc:  # recorded, not raised: pythonw.exe keeps no traceback
    facts["exception"] = repr(exc)
(out / "facts.json").write_text(json.dumps(facts, indent=2), encoding="ascii")
```

### 7.7 Night 1's measurement (orchestrator, at the same quiet moment, gate lock held)

**Answered before the build (2026-12-06; the Architect's decision, recorded on #2087).** The same publish, poll and open shape as the probe child (8 children x 4000 rounds = 32,000 opens per setting) gave these failed opens: `python.exe` 0 with TEMP on `G:` and 75 on `C:`; `pythonw.exe` 3 and 57; `python.exe` with 12 busy-loop processes 2 and 98; `pythonw.exe` with 12 busy-loop processes 0 and 101. The full node in the capture's environment (`pythonw.exe`, `capture_environment`, TEMP on `C:`) reproduced night 1's assertion in 1 of 4 single runs. A PermissionError occurs in `python.exe` settings, so night 1 is filed on its own as BF-1046 (#2088), built in the same batch, and the grid below is not run.

Node: `tests/test_ad1328_s1_shell_oracle.py::test_probes_started_at_once_each_leave_their_record`, in the proof worktree. Each cell runs 8 concurrent streams of 10 sequential pytest runs.

| Cell | Interpreter of pytest | Environment and command |
|---|---|---|
| A | `python.exe` | `-m pytest <node> -q -n 0 -p no:randomly -p no:cacheprovider` |
| B | `pythonw.exe`, stdout and stderr to a file | as A |
| C | `python.exe` | per run: `write_capture_hook`, `capture_environment(..., pass_name="pass-1")` and `capture_command(targets=[node], workers=None, marker="not process_timing", python=<python.exe>)` with its own records and rc file |
| D | `pythonw.exe`, output to a file | as C with `python=<pythonw.exe>` |

A run counts as the night 1 failure when it exits nonzero and its output holds `PermissionError` and `barrier`. The table of counts goes on #2087. Then:
- A PermissionError in A or C: file its own issue, citing this BF.
- A PermissionError only in B or D: record on #2087 that the capture's interpreter produced it and that this BF removes it from the capture.
- None in any cell: file its own issue with the counts and night 1's log lines.

### 7.8 Mutation table (orchestrator's campaign; the B1 ids; one mutant at a time on a scratch copy; Windows)

| M | Mutation | Kill set |
|---|---|---|
| M1 | `capture_command` ignores `python` | T1 |
| M2 | the `None` default uses `sys.executable` unmapped | T2a |
| M3 | `console_interpreter` compares without `.lower()` | T3b |
| M4 | `console_interpreter` returns `path` | T2a, T3a, T3b, T4a |
| M5 | the supervisor's interpreter is unmapped (the base line) | T4a |
| M6 | the supervisor's interpreter is `console_interpreter(command[0])` | T4a, T4b |
| M7 | `CREATE_NO_WINDOW` dropped | T5 (Windows) |
| M8 | `CREATE_NEW_PROCESS_GROUP` dropped | T5 (Windows) |
| M9 | `_capture_pass` omits `python=python` | T7 |
| M10 | `"python"` removed from `shared` | T6 |
| M11 | `CaptureHook` passes `python=None` | T8 |
| M12 | `default_map_hook` omits `python=python` | T9 |
| M13 | `main` calls `default_map_hook()` | T10 |
| M14 | `main` passes `default_python(sys.executable)` | T10 |

### 7.9 Results (orchestrator, 2026-12-06)

- **Before the build, on a scratch copy of the base:** B1 (7.1): 14 failed and 3 passed, each failure with its recorded reason. Control (the contract's blocks applied): all 17 cases pass. Each of M1 to M14 is killed by a test of its kill set.
- **On the committed code (105b0d1b):** the same three results; the focused command of 7.3 over 14 test files, 1228 passed and 2 skipped (the selector's two tests that need the shipped gate's collection artifact); the ledger check and the gate preflight pass.
- **Proof of pass 2 (7.5), from pythonw.exe, on detached worktrees.** The control at base main (a4c1a012), with the harness as first written (9 of the 20 files listed): pass 1 exit 0, pass 2 exit 1 with `test_an_installed_hook_records_its_start_opens_and_spawns` failed on `('_winapi.CreateProcess', 'pythonw') != ('_winapi.CreateProcess', 'python')`, `python_passed` false, no map. The build head (105b0d1b) with the corrected harness (20 files, 97 marked tests): `python` is the nightly's python.exe, pass 1 exit 0 (2112 passed, 2 skipped), pass 2 exit 0 (95 passed, 2 skipped; night 2 had 1 failed, 94 passed, 2 skipped), `errors` empty, a map of 896,458 bytes. The process sampler saw each pass's supervisor on the base python.exe with `-I` and the pass command on the nightly's python.exe.
- **The harness of 7.6 as first drafted** listed the marked files without the checkout's `src` on PYTHONPATH, so 42 modules failed to import and 9 of the 20 files were listed. It is corrected in 7.6.
- **Review round 1 (2026-12-06, `gpt-6.1-sol` on the committed head d4079649; NOT READY, five findings, all P3; the orchestrator confirmed each against the code).** F1 (ordinary reach): the claim that both argv lists are unchanged was unconditional; an explicit `python` (the nightly's `--python`, D4) can change the pass's interpreter, and what keeps both argv lists is the interpreter, not a console. D1, D2, the PR text, Acceptance 2 and both tracker entries now say "under python.exe, with no `python` given". F2 (ordinary reach): the `console_interpreter` docstring said that `pythonw.exe` has no console; the reviewer's probe, a real venv `pythonw.exe` started with DETACHED_PROCESS, reported one (the orchestrator did not rerun it: the repair only hedges a claim that nothing in the change depends on), so the docstring (block 1a) now says that a process started under it may have none. F3 (ordinary reach): `capture_command` builds pytest's argv and starts nothing; the PROGRESS entry and its template now say that it puts the interpreter first in pytest's argv. F4 (ordinary reach, size): the comment sentence "Fake paths only: nothing starts." is deleted from block 5a and the test file, because the tests that use `planted_repo` initialise a Git repository. F5 (injected-only reach): the `Path` conversions of `console_interpreter` (`select_tests.py` at the three argv sites) write a forward-slash string such as `G:/fake/base/python.exe` as `G:\fake\base\python.exe`; an actual Windows `sys.executable` is already in that spelling, and the reviewer's launches with slash and dot spellings returned canonical interpreter paths with their bytes preserved. F5 is recorded on #2087 and not repaired here. The repair changes two docstring and comment texts and prose only: the AST of `scripts/select_tests.py` and of `tests/test_ad1391_map_capture.py`, docstrings removed, equals the committed one, and each file equals the emit of the contract's blocks.
- **Review round 2 (2026-12-07, `gpt-6.1-sol` on the committed head 7f84d30a; NOT READY, three P3 findings and the retained F5; the orchestrator confirmed or answered each).** G1 (ordinary reach, a regression of the round-1 note above): the note said that an explicit `python` changes the pass's interpreter; it can, and it does not when the given interpreter is the current one (the reviewer's probe gave `sys.executable` explicitly), so the note says "can change". G2 (ordinary reach, pre-existing): the clause "pythonw.exe has no console" stood in three more places, the module docstring and `default_python`'s docstring in `scripts/nightly_gate.py` and the assertion message of `test_the_nightly_imports_no_network_module_and_never_prints`; the reviewer's probes of a real venv `pythonw.exe` reported a console under CREATE_NO_WINDOW and under DETACHED_PROCESS and none for the base `pythonw.exe` (the orchestrator did not rerun them), so each now says "may have no console" (block 3a's REPLACE, the new block 3d, the second pair of Section 6), as the docstring of `console_interpreter` does since round 1. G3 (the reviewer's reading: prose lines over 120 characters) is not a defect: the bound is for Python lines (the brief's wording did not say so), and the tracker and contract files are written as unwrapped paragraphs (at the base PROGRESS.md has 1239 of 2208 lines over 120 characters, the longest 8139, and DECISIONS.md 6581 of 14407; the entries this change edits were as long before), and wrapping a tracker entry would break its match with the template; no change. F5 stays recorded on #2087 (comment 7467540310). The reviewer's real-consumer probe: the newly marked briefly-unreadable-release test ran under the actual capture environment and supervisor, 1 passed in 3.22 s, with eight Python spawns recorded and no problem.

## Section 8: Trackers

- **PROGRESS.md**: a new head above the current line 3. Its first 120 characters must not contain shipped, closed, landed or staged.
  ```
  **BF-1045 (<date>), #2087 -- open: the test map capture runs its passes under the wrapper's interpreter, python.exe by default, without a window.**
  - **The change.** `select_tests.capture_command` puts the `python` it is given, else `console_interpreter(sys.executable)` (python.exe beside a pythonw.exe), first in pytest's argv. `run_capture_pass` starts the supervisor under `console_interpreter` of the base interpreter, with CREATE_NO_WINDOW and CREATE_NEW_PROCESS_GROUP on Windows. `nightly_gate.main` hands `NightOptions.python` to `default_map_hook`, `CaptureHook` and `capture_map`.
  - **Why.** Under the task, the passes ran under pythonw.exe, so pass 2's `test_an_installed_hook_records_its_start_opens_and_spawns` recorded the spawn `pythonw` and failed (night 2026-12-06).
  - **Unchanged.** Under python.exe, with no `python` given, both argv lists are as before. The audit hook, the spawn rule (S2b D15), the Job object, the POSIX branch, the CLI `--capture-map`.
  - **Tests.** `tests/test_ad1391_map_capture.py` (nine new, two changed knowingly) and `tests/test_ad1391_nightly_gate.py` (one new).
  - **Next.** The next scheduled night's map outcome, recorded on #1968. Night 1's PermissionError: a test-side race on the TEMP volume, repaired as BF-1046 (#2088) in the same batch. Contract `prompts/bf-1045-nightly-capture-console-python.md`.
  ```
- **DECISIONS.md**: above the first `### ` heading (`:13` at `3c9766dd`):
  ```
  ### #2087 -- BF-1045: the test map capture runs its passes under the console interpreter (<date>, #2087)

  - *Scope.* `scripts/select_tests.py` (console_interpreter; `python` on capture_command, _capture_pass and capture_map; the supervisor's interpreter and flags), `scripts/testmap_store.py` (CaptureHook `python`), `scripts/nightly_gate.py` (default_map_hook(python); main passes NightOptions.python), `docs/development/nightly-gate.md`. Contract `prompts/bf-1045-nightly-capture-console-python.md`.
  - *D1.* The nightly hands down the wrapper's interpreter; a caller that passes none gets console_interpreter(sys.executable). select_tests does not load nightly_gate; a test pins console_interpreter to nightly_gate.default_python.
  - *D2.* The supervisor runs on console_interpreter of sys._base_executable (else sys.executable) with -I, and on Windows with CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP. Job object, end_pass_tree, the supervisor's taskkill and its parent watch are unchanged; POSIX is unchanged. Under python.exe, with no `python` given, both argv lists are as before; on Windows the supervisor now has its own hidden console.
  - *D3.* The capture changes and the test keeps "python" (the Captain's ruling of 2026-12-06).
  - *D5, night 1.* Measured 2026-12-06: the TEMP volume, not the interpreter (C: 57-101 failed opens per 32,000, G: 0-3); the release-file barrier's one-shot open is a test defect, filed and repaired as BF-1046 (#2088) in the same batch.
  - *Rejected.* Accepting pythonw in the test; computing the interpreter only inside select_tests; nightly_gate.default_python calling into select_tests.
  - *Reversal.* Revert the commit.
  ```
- **roadmap.md**: no row (no BF-104x rows exist). The issue is the tracker.
- **Ledger pair.** Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`) after the tracker edits; commit `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`. BF-1045 reads open until a night records a map. If it shows shipped, change the tracker text, not the generator.
- **Commit subject** (the orchestrator commits): `#2087: the test map capture runs its passes under the console interpreter`. It has no AD- or BF- token. ASCII.
- **PR text:**
  - The 7.4 paragraph, then the 7.5 figures (control and proof) and the stress table of 7.7.
  - Then: "A caller that runs under python.exe and gives no `python` keeps both argv lists; on Windows its supervisor now starts with CREATE_NO_WINDOW and has its own hidden console."
  - The PR body cites #2087, #2088 and #1968 with `Refs`.
  - #2087 is marked done by the orchestrator after the first scheduled green night after the merge whose census shows both passes with `exit_code` 0 and whose `status.json` records a captured map, recorded on #1968 and #2087.

## What This Does NOT Change

- `_capture_audit.py`, the spawn rule (S2b D15), `NON_PYTHON_PROGRAMS`, `capture_environment` (it does not set `PROBOS_PYTHON`), `end_pass_tree`, `_gate_process_supervisor.py`, `run_test_gate.py`.
- The test `test_an_installed_hook_records_its_start_opens_and_spawns`, and `test_ad1328_s1_shell_oracle.py`.
- The launcher and `reexec` (the run stage stays under `pythonw.exe`), the wrapper's command, the bisect, `bf_corpus.py`, the CLI `--capture-map`'s argv under `python.exe`.
- `capture_map`'s own git calls (`_git`, :523), which start without creation flags.
- `docs/development/gate-flake-record.json`.

## Acceptance Criteria

1. Under the task, each pass's pytest runs under `NightOptions.python` and the supervisor under `console_interpreter` of the base interpreter, started with CREATE_NO_WINDOW (T1, T4a, T5, T6 to T10).
2. Under `python.exe`, with no `python` given, both argv lists equal the base source's (T2b, T4b).
3. B1 holds (14 failed, 3 passed); mutants M1 to M14 are killed; the 7.3 focused command passes.
4. The 7.5 proof shows the control's pass 2 with the node failed and the build head's pass 2 with `exit_code` 0, before the merge.
5. Night 1 is classified by the measurement of 2026-12-06 (7.7) and filed as BF-1046 (#2088), as D5 says.
6. The next scheduled night's map outcome is recorded on #1968.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, HEAD `3c9766dd`, tree `5c1dc92d`, clean)

```
Read scripts/select_tests.py:2455-2675, 2861-2912, 2972-3121; Grep :461, :523, :2744
  2513 def capture_command(   2519 sys.executable,
  2614 def run_capture_pass(  2639 interpreter = getattr(sys, "_base_executable", "") or sys.executable
  2641 {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}   2650 [interpreter, "-I", ...]
  2673-2674 finally: end_pass_tree(process, guard)
  2861 def _capture_pass(   2885 capture_command(targets=targets, ...)
  2972 def capture_map(   2980 charge: ... = commit_charge_percent,   3073 "repo_root": repo_root,
Read scripts/_capture_audit.py:55-143; Grep :158-167, :212-214
  120 name = ntpath.basename(text.strip()).lower()   121-122 drop ".exe"
Read scripts/nightly_gate.py:30-49, 100-330, 1300-1329, 1404-1411, 1440-1492
  204 def default_map_hook() -> MapHook:   275 [sys.executable, str(script), *args]
  303 CREATE_NEW_PROCESS_GROUP | _NO_WINDOW   323-330 default_python   1468 python=args.python or default_python(sys.executable)
  1480 return _run_stage(options, active, hook or default_map_hook())
Read scripts/testmap_store.py:205-284   223-238 CaptureHook.__init__   270-275 self._capture(...)
Read scripts/_gate_process_supervisor.py:14-43, 185-224   200-204 Popen(command, stdin=DEVNULL, **process_kwargs)
Read scripts/run_test_gate.py:380-468, 655-674, 902-913
Read tests/test_ad1391_map_capture.py:1-75, 205-234, 325-344, 370-383, 500-610, 925-1055, 1500-1633, 1800-1859, 1940-1969, 2100-2134
Read tests/test_ad1391_nightly_gate.py:268-322, 676-735, 812-870
Read docs/development/nightly-gate.md:5-16, 50-62   Grep :54 "All three `Test-Path` lines" (1 match)
git ls-files --eol: the six edited files are i/lf w/crlf
Live: %LOCALAPPDATA%\ProbOS-gate\nightly\2026-12-05 and 2026-12-06 census and pass logs (lines cited in section 3)
```

## Absence Verified (2026-12-06)

```
CLAIM: no code passes an interpreter to capture_map/capture_command/run_capture_pass/_capture_pass today
RUN:   Grep "capture_command\(|run_capture_pass|_capture_pass\(|capture_map\(" in scripts/ and tests/
FOUND: select_tests.py:2884-2885, :3092, :3110, :4202; testmap_store.py:237; tests listed in the consult
HOLDS: yes; none of these signatures has a python parameter

CLAIM: nothing in scripts/ sends a console control event
RUN:   Grep "CTRL_BREAK|CTRL_C_EVENT|send_signal|GenerateConsoleCtrlEvent" scripts/
FOUND: no match
HOLDS: yes

CLAIM: no test pins the edited docs line or nightly_gate's module docstring
RUN:   Grep "gate itself runs|runs under|python\.exe" in test_ad1391_{nightly_launcher,nightly_bisect,s5_standing_orders}.py; Grep "__doc__" in tests/test_ad1391_*.py
FOUND: only "--python" arguments and PROBOS_PYTHON assertions; no __doc__
HOLDS: yes

CLAIM: no text states the capture passes' interpreter
RUN:   Grep "pythonw" in docs/, scripts/, tests/
FOUND: nightly_gate.py:38, :324-330, :1482; nightly-gate.md:7, :50, :54, :61; tests pinning default_python and the $py line
HOLDS: yes

CLAIM: the night 1 node is not on the flake record
RUN:   Grep "ad1328" docs/development/gate-flake-record.json
FOUND: no match
HOLDS: yes
```

## Check again at build time

- Each SEARCH occurs once at the build base: the `def capture_command(` block; the `run_capture_pass` docstring tail; `repo_root: Path,\n    watch: _Watch,\n) -> dict[str, Any]:`; `capture_command(targets=targets, rc_file=rc_file, workers=workers, marker=marker),`; the `capture_map` `charge` line; the `keep_pass_log` docstring line; `"repo_root": repo_root,\n            "watch": watch,`; the two `testmap_store.py` blocks; the three `nightly_gate.py` blocks; `nightly-gate.md` "All three `Test-Path` lines"; the three test anchors and the `nightly_gate` test anchor.
- `planted_repo`, `hermetic_git`, `_init_repo`, `_write_receipt`, `_RecordingLock`, `RecordingHook`, `FakeRunner`, `_main_args` keep their signatures.
- The Bridge alert wave's merge touches none of the six files.

**Rechecked by the orchestrator before the build (2026-12-06, HEAD `3c9766dd`).** The 17 SEARCH blocks of Sections 1 to 6 each match exactly once, and the six files take the replacements (checked by script; the Python files parse). On a scratch tree of the base scripts with the Section 5 and 6 tests laid over it, the 12 test functions give 14 failed and 3 passed, each failure with the reason of table 7.1. With the replacements applied, all 17 cases pass, and each of the 14 mutants of the mutation table is killed by the tests named for it.

## Prior Art and Blind Spots

- Microsoft process creation flags: CREATE_NO_WINDOW starts a console process with a console that has no window. Secondary sources (the CPython tracker, the Terminal console allocation spec) record that its children inherit that console. Adopted for the supervisor, as `nightly_gate.py:303` already does. https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags
- CPython venv redirector: it starts the base interpreter and sets `__PYVENV_LAUNCHER__`, and `sys._base_executable` names the base interpreter. Adapted: the name is mapped, so either base name gives the console sibling. https://discuss.python.org/t/find-python-executable-used-for-venv-creation/16857
- `docs/research/reference-projects.md`: no row for this plumbing (date used 2026-12-06); no outside project reviewed.
- Considered, deferred: `capture_environment` not setting `PROBOS_PYTHON` as the gate does (`run_test_gate.py:910`); `capture_map`'s git calls without creation flags under `pythonw.exe` (`_git`, :523).
- Blind spot: if `sys._base_executable` under the task is already the base `python.exe`, the supervisor started under it without CREATE_NO_WINDOW. 7.5 records the actual value. Checked on 2026-12-06: under the venv's `pythonw.exe` it is the base interpreter's `python.exe`, so under the task the supervisor's interpreter is unchanged and its change is the flag.
