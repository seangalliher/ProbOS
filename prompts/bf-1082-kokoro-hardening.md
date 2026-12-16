# BF-1082: Kokoro hardening, the eight R boxes of #1869

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Status:** ready to build. **Issue:** #1869 (an umbrella; it is not retitled; this contract takes its eight R boxes only).
**Base for building:** origin/main `da7c100e` plus the staged BF-1081 candidate (`D:\ProbOS-worktrees\b1081`, #1880). Same gate, same pull request.
**Dependencies:** BF-1081 (tracker anchors, and its test file is in the focused command). No source dependency: BF-1081 does not touch any file this contract edits except `PROGRESS.md` and `DECISIONS.md` (one entry each, above BF-1081's).
**Estimated tests:** 9 new, 3 extended (1 parametrize case, 1 existing test re-pointed). Section list with sizes at Section 16.

One line: the Kokoro worker keeps its protocol on a private descriptor; `tts.timeout_seconds` gets Kokoro's bound; a non-ASCII Kokoro venv is named in a warning; a drive-relative `tts.kokoro` path is refused when parsed on Windows; a WAV header `RuntimeError` is a refusal, not a 500; the 128-character id bound is pinned; Testing Standards gains two lines.

---

## 1. Problem (premises re-verified on `da7c100e`, 2026-12-15)

Every premise of the eight boxes holds on this tree; only line numbers moved since the issue's anchors (`cffb4d99`, `6a25bc57`).

| Box | Site now | Premise |
|---|---|---|
| K-FD1 | `scripts/kokoro_worker.py:212-214` (`protocol = sys.stdout.buffer`; `sys.stdout = sys.stderr`) | holds: only the Python object is swapped; fd 1 stays the protocol pipe. The resident reader still skips non-matching lines (`src/probos/audio/tts/resident.py:372-379`, `_await_answer`). |
| K-TIMEOUT-PIPER | `src/probos/config_models/experience.py:1079` (`timeout_seconds: float = 10.0`) | holds: unbounded; it reaches `threading.Timer(timeout, ...)` at `resident.py:313` through `__init__.py:37` and `piper_backend.py:262`. Kokoro's field has the bound (`experience.py:671`). |
| K-ASCII-RUNTIME | `src/probos/audio/tts/kokoro_backend.py:196-235` (`_speak`) | holds: no ASCII check at run time (Absence A3). The installer refuses a non-ASCII destination (`scripts/kokoro-fetch.ps1:19-22`, `:48`). |
| K-DRIVE-REL | `experience.py:692-698` (`_paths_can_name_a_file`) | holds: refuses blank and NUL only. `resolve_executable_path` refuses a drive-relative interpreter at run time (`piper_backend.py:87-89`); `anchor_install_path` -> `_anchor_path` (`piper_backend.py:42-50`, `:62-67`) joins a drive-relative model or voices path to the root: on another drive than the root's it keeps that drive and drops the root; on the root's own drive it stays under the root. |
| K-WAV-RUNTIMEERROR | `src/probos/avatars/phoneme_visemes.py:126-128` | holds, and is now on main (S3a merged): the `except` tuple is `(ValueError, EOFError, wave.Error, struct.error, RecursionError)`. CPython 3.12 `Lib/wave.py:157-158` raises a bare `RuntimeError` from `_Chunk.seek`, reached by `skip()` at `:205` (only `OSError` is caught at `:208`). |
| F-LEN128 | `src/probos/routers/avatars.py:307` (`len(agent_id) <= 128`) | holds: tests pin 129 refused (`tests/test_ad738f_per_agent_voices.py:40`, `:360`), nothing pins 128 accepted (Absence A4). |
| K-GOLDEN-1152 | `docs/development/engineering-principles.md:36-57` (Testing Standards) | holds: no line names the AD-1152 golden. |
| K-POSIX-GATE | same section | holds: no line on platform-dependent path semantics. |

Two facts the issue did not record, found while verifying, change the build:

- **The config facade pins schema digests.** `scripts/check_config_facade.py:1275-1281` reports `facade-schema-digest` when a model's type or constraint changes; the gate runs it as a preflight phase (`scripts/run_test_gate.py:1235-1238`) and `tests/test_ad1270e1_config_facade.py:1828-1838` runs it in the suite. K-TIMEOUT-PIPER's bound changes the JSON schema of `TTSConfig` (baseline `docs/development/config-facade-baseline.yaml:3693`) and of `SystemConfig` (`:3473`, which nests it: `src/probos/config.py:4045`). The baseline must be regenerated in this change.
- **The generated config reference renders bounds.** `scripts/gen_config_reference.py:127-138` renders `gt`/`le`; `docs/development/config-reference.md:2063` (`tts.timeout_seconds ... | — |`) must become `> 0.0, ≤ 600.0` (the format of Kokoro's row, `:2082`). The gate checks it (`run_test_gate.py:1227-1230`), and so does `tests/test_config_reference_current.py`.

## 2. Solution

One section per box, each acceptable or rejectable alone (Sections 1 to 8). The smallest change per box:

- **K-FD1.** In the worker, before the engine loads: `saved = os.dup(1)`; `os.dup2(2, 1)`; the protocol is `os.fdopen(saved, "wb")`. Only when stdout really is fd 1; on a failed duplication, one log line and the old behaviour.
- **K-TIMEOUT-PIPER.** `Field(default=10.0, gt=0.0, le=600.0, allow_inf_nan=False)`, Kokoro's bound.
- **K-ASCII-RUNTIME.** One WARNING in `_speak` on Windows when the interpreter path is not ASCII; the attempt still runs.
- **K-DRIVE-REL.** The existing path validator also refuses a drive-relative value on Windows.
- **K-WAV-RUNTIMEERROR.** Add `RuntimeError` to the tuple.
- **F-LEN128.** One test of a 128-character id.
- **K-GOLDEN-1152, K-POSIX-GATE.** Two Testing Standards bullets.

Rejected heavier designs (one line each):
- K-FD1: move the protocol to a named pipe or socket. A new transport for an injected-only P4 finding.
- K-FD1: a `wurlitzer`-style capture thread. The worker needs redirection, not capture.
- K-ASCII-RUNTIME: refuse (degrade at once) on a non-ASCII path. It rests on one measurement of one espeak-ng build.
- K-ASCII-RUNTIME: copy `espeak-ng-data` to an ASCII temp folder, or use an 8.3 short path. That writes outside the install on every start, and 8.3 names can be disabled per volume.
- K-ASCII-RUNTIME: a once-per-process memo. The backend is built per request (`src/probos/routers/avatars.py:333`), so a memo is shared mutable module state for no gain; the existing "not installed" warning is per sentence too (`kokoro_backend.py:219`).
- K-DRIVE-REL: a run-time refusal in `anchor_install_path`. Config is always validated: `load_config` (`src/probos/config.py:4187-4194`) and the config API (`src/probos/routers/config.py:322-323`).
- K-GOLDEN-1152: a gate preflight phase (option a in #1869). It is a wrapper change; it stays with #1870.

## 3. Builder: may and may not

- **May edit:** `scripts/kokoro_worker.py`; `tests/fixtures/fake_kokoro_worker.py` (additive only); `src/probos/config_models/experience.py` (the two named fields and validators, plus imports); `src/probos/audio/tts/kokoro_backend.py` (`_speak` and one import); `src/probos/avatars/phoneme_visemes.py:128`; the four test files named per section; `docs/development/engineering-principles.md` (two bullets); `docs/development/config-facade-baseline.yaml` and `docs/development/config-reference.md` (regenerated only, by the commands in Section 2a); `PROGRESS.md`, `DECISIONS.md` (Section 9).
- **May not:** touch `scripts/kokoro-fetch.ps1`, `scripts/kokoro_fetch_check.py`, `tests/test_bf1081_kokoro_fetch_check.py` (no box needs them), `src/probos/audio/tts/resident.py`, `piper_backend.py`, `routers/avatars.py`, the UI, `config/system.yaml`, or any golden (`tests/fixtures/ad1152_agentic_off_golden.json`). Hand-edit no generated file. Use `git add -A` at no point; stage by explicit path.
- **Hard stops:**
  - the facade baseline diff touches more than the two `schema_sha256` lines named in Section 2a;
  - `canonical_dump_sha256` changes;
  - `test_default_off_matches_pinned_base` fails;
  - the K-FD1 handle-level case fails on Windows after the fallback in Section 1.4.

---

## Section 1: K-FD1, the worker's protocol on its own descriptor (P4, injected-only)

**1.1 `scripts/kokoro_worker.py`.** Add this function after `load_engine` (`:194-203`), before `main`:

```python
def isolate_protocol_stream(log: IO[str]) -> IO[bytes]:
    """#1869 K-FD1: the protocol pipe on a private descriptor, with file descriptor 1 pointed at stderr.

    ``sys.stdout = sys.stderr`` (in ``main``) moves Python-level prints only; a native library
    (onnxruntime, espeak-ng) writes to file descriptor 1 itself. So the worker keeps a duplicate of
    fd 1 as its protocol stream and points fd 1 at stderr, before the engine loads. On Windows the C
    runtime's ``_dup2`` also re-points the process's standard output handle (a console program), so a
    library that writes through ``GetStdHandle``, or that starts its own C runtime after this call,
    follows it too. When stdout is not fd 1 (an in-process caller that swapped ``sys.stdout``), nothing
    is moved. When the duplication fails, one line is logged and the worker serves on stdout as before.
    """
    stream = sys.stdout.buffer
    try:
        if stream.fileno() != 1:
            return stream
    except (OSError, ValueError):  # io.UnsupportedOperation is both: an in-memory stream has no descriptor
        return stream
    stream.flush()
    saved: int | None = None
    try:
        saved = os.dup(1)
        os.dup2(2, 1)
    except OSError as exc:
        if saved is not None:
            os.close(saved)
        _log(log, f"AD-738g: cannot move native output off the protocol pipe ({type(exc).__name__}: {exc}); serving on stdout")
        return stream
    return os.fdopen(saved, "wb")
```

**1.2 `main` (`:206-220`).** SEARCH:

```python
    args = build_parser().parse_args(argv)
    protocol = sys.stdout.buffer
    log = sys.stderr
    sys.stdout = sys.stderr  # a library print can never reach the protocol pipe
```

REPLACE:

```python
    args = build_parser().parse_args(argv)
    log = sys.stderr
    protocol = isolate_protocol_stream(log)  # #1869 K-FD1: before the engine loads
    sys.stdout = sys.stderr  # a library print can never reach the protocol pipe
```

Add one sentence to the module docstring's protocol paragraph (`:9-15`), after "library prints go there too.": `Native writes to file descriptor 1 go there as well: the protocol answers on a private duplicate of it (#1869 K-FD1).`

**1.3 Windows and `-I`: why `dup`/`dup2` is safe here.**
- `-I` changes `sys.path` and environment handling only, not descriptors.
- On Windows, `os.dup`/`os.dup2` are the UCRT's `_dup`/`_dup2`. CPython sets fds 0 to 2 to binary mode at start-up, and `_dup` copies the mode, so no newline is translated. `os.dup` returns a non-inheritable descriptor (PEP 446), so no child of the worker inherits the protocol pipe.
- `_dup2` closes the target if it is open, then calls `__acrt_lowio_set_os_handle(target, handle)`, which calls `SetStdHandle(STD_OUTPUT_HANDLE, ...)` for fd 1 in a console program. Source: the UCRT `dup2.cpp` and `osfinfo.cpp`, read from the ReactOS mirror. That mirror is not Microsoft's source, so the test proves it (1.5).
- The venv's `Scripts\python.exe` is a launcher that starts the base `python.exe`, a console program. The worker code runs there.
- **In-repo precedent:** `tests/fixtures/consulted_evidence_bridge.py:532-533` uses the same `os.fdopen(os.dup(1), ...)`, `os.dup2(2, 1)` pair, and it runs on Windows in the suite.

**1.4 If the dup fails.** The worker logs one line to stderr and serves on `sys.stdout.buffer`, as today. At run time that is harmless, because the resident reader skips foreign lines. If `dup` succeeded and `dup2` failed, fd 1 is unchanged and the duplicate is closed.

**Fallback, only if the Windows handle-level case of 1.5 fails:** after `os.dup2(2, 1)`, add, inside the function and imported locally (`test_w8` pins the module-level imports, `tests/test_ad738g_kokoro_voice.py:350`):

```python
if sys.platform == "win32":
    import ctypes, msvcrt
    ctypes.windll.kernel32.SetStdHandle(-11, msvcrt.get_osfhandle(1))
```

Record which branch was needed in the report.

**1.5 `tests/fixtures/fake_kokoro_worker.py` (additive).**
- `FakeEngine.__init__` gains `native: bool = False`. When it is true, the constructor runs `os.write(1, b"native load chatter\n")`.
- In `_speak`, after the `CHATTER` branch (`:99-100`), add:
  ```python
  if text == "NATIVE":
      os.write(1, b"native chatter\n")
      _write_standard_output_handle(b"native handle chatter\n")
  ```
- Add `_write_standard_output_handle(data: bytes) -> None`. On any platform but `win32` it returns. On Windows it writes `data` through `kernel32.GetStdHandle(STD_OUTPUT_HANDLE)` and `WriteFile`, using `ctypes` imported inside the function, with `argtypes`/`restype` declared (`wintypes.HANDLE`, `DWORD`).
- `__main__` (`:112-116`) passes `native=Path(args.model).name.endswith(".native.jsonl")`.
- Update the module docstring with one sentence naming `NATIVE` and `.native.jsonl`.
- BF-1081's tests use neither (`tests/test_bf1081_kokoro_fetch_check.py:117`, `:234`, `:248` use `rec.jsonl` and `rec.timed.jsonl`).

**1.6 Tests, in `tests/test_ad738g_kokoro_voice.py` after `test_w7` (`:310-327`).**

- `test_w11_native_writes_to_fd_1_never_reach_the_protocol_pipe(tmp_path)` runs a real subprocess.
  - **Arrange:** `record = tmp_path / "engine-calls.native.jsonl"` (empty); `voices.bin` (empty); `out = tmp_path / "out.wav"`.
  - **Act:** `subprocess.run([sys.executable, "-I", str(FAKE_WORKER), "--model", str(record), "--voices", str(voices), "--threads", "1", "--default-voice", "af_heart"], input=_line({"text": "NATIVE", "output_file": str(out), "voice": "af_heart"}), capture_output=True, timeout=60)`.
  - **Assert:**
    - `returncode == 0`;
    - `proc.stdout == str(out).encode("utf-8") + b"\n"` (byte-exact: no chatter, no CR);
    - `b"native load chatter"` and `b"native chatter"` are in `proc.stderr`;
    - on `win32`, `b"native handle chatter"` is in `proc.stderr`;
    - `out.is_file()`.
  - The 60 s timeout is a safety margin far from the property, so no `process_timing` mark is needed (Testing Standards, BF-1030).
- `test_w12_isolation_moves_nothing_when_stdout_is_not_descriptor_1(monkeypatch)` runs in-process.
  - `monkeypatch.setattr(sys, "stdout", <object whose .buffer.fileno() returns 5>)`.
  - `monkeypatch.setattr(worker, "os", SimpleNamespace(dup=<records>, dup2=<records>, close=<records>, fdopen=<records>))`. This patches the module's global name only.
  - Assert: the returned stream is that buffer; no stub was called. Repeat with a `.buffer` whose `fileno()` raises `io.UnsupportedOperation`.
- `test_w13_a_failed_duplication_logs_one_line_and_serves_on_stdout(monkeypatch)` runs in-process. `.buffer.fileno()` returns 1; `log = io.StringIO()`. Two cases:
  - (a) `dup` raises `OSError(24, "Too many open files")`. Returns the buffer; `dup2` and `close` not called; exactly one line containing `cannot move native output off the protocol pipe (OSError`.
  - (b) `dup` returns 99 and `dup2` raises `OSError`. Returns the buffer; `close` called once with 99; one line.
- `test_w7` stays unchanged and still passes. Its `TextIOWrapper(BytesIO)` has no descriptor, so the guard returns it.

## Section 2: K-TIMEOUT-PIPER, the Piper timeout gets Kokoro's bound (P3, ordinary reach)

**2.1 `src/probos/config_models/experience.py:1079-1083`.** SEARCH:

```python
    timeout_seconds: float = 10.0
    """Subprocess timeout. Piper on a sentence-length input typically
    takes 0.3-1.5s on CPU; default leaves ample headroom for cold
    model load on first call. Tier-2 log-and-degrade on TimeoutExpired —
    endpoint returns honest-degrade, browser falls back."""
```

REPLACE:

```python
    timeout_seconds: float = Field(default=10.0, gt=0.0, le=600.0, allow_inf_nan=False)
    """Subprocess timeout. Piper on a sentence-length input typically
    takes 0.3-1.5s on CPU; default leaves ample headroom for cold
    model load on first call. Tier-2 log-and-degrade on TimeoutExpired —
    endpoint returns honest-degrade, browser falls back. #1869: at most
    600 s and finite, as ``tts.kokoro.timeout_seconds``: the resident
    service's ``threading.Timer`` takes no more than ``threading.TIMEOUT_MAX``
    (4294967 s on Windows), an infinite deadline never fires, and zero,
    a negative value or NaN fires at once."""
```

**2a. Regenerate the two generated files** (this section only; the other boxes change no schema):
- `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline`. The diff of `docs/development/config-facade-baseline.yaml` must be exactly two lines: `schema_sha256` under `TTSConfig` (`:3693`) and under `SystemConfig` (`:3473`). `canonical_dump_sha256` and every `fields` default must be unchanged. Anything else is a hard stop.
- `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py`. The diff must be exactly line `:2063`, which becomes ``| `timeout_seconds` | `float` | `10.0` | > 0.0, ≤ 600.0 |  |``.
- Then run both again with `--check`; each must pass.

**2.2 Test, in `tests/test_ad738_piper_tts.py`** (the Piper sibling tests): `test_tts_timeout_seconds_refuses_a_deadline_the_timer_cannot_keep`.
- `assert 600.0 <= threading.TIMEOUT_MAX`.
- For `value in (float("inf"), float("nan"), 0.0, -1.0, 600.01, 4294968.0, 1e30)`: `pytest.raises(ValueError)` on `TTSConfig(timeout_seconds=value)`.
- `TTSConfig(timeout_seconds=600.0).timeout_seconds == 600.0`, and `TTSConfig().timeout_seconds == 10.0`.

## Section 3: K-ASCII-RUNTIME, a non-ASCII Kokoro interpreter path is named in a warning (P3)

**3.1 `src/probos/audio/tts/kokoro_backend.py`.** Add `import sys` to the imports (`:20-25`). In `_speak`, SEARCH (`:218-225`):

```python
        if python is None or missing:
            logger.warning(
                "AD-738g: kokoro is not installed (missing: %s); run scripts/kokoro-fetch.ps1 or set "
                "tts.kokoro.* (relative paths anchor to the ProbOS root); degrading to browser",
                ", ".join(missing),
            )
            return None
        key = KokoroWorkerKey(
```

REPLACE:

```python
        if python is None or missing:
            logger.warning(
                "AD-738g: kokoro is not installed (missing: %s); run scripts/kokoro-fetch.ps1 or set "
                "tts.kokoro.* (relative paths anchor to the ProbOS root); degrading to browser",
                ", ".join(missing),
            )
            return None
        if sys.platform == "win32" and not str(python).isascii():
            # #1869 K-ASCII-RUNTIME: measured 2026-11-27, espeak-ng inside the venv cannot open its data under a
            # non-ASCII path and the worker exits at the first sentence. A warning, not a refusal: the limit is a
            # measurement of one espeak-ng build, so the attempt below still runs.
            logger.warning(
                "AD-738g: the Kokoro interpreter path is not ASCII (%s); on Windows espeak-ng inside its venv cannot "
                "open its data under such a path, so speech will likely degrade to the browser; install Kokoro in an "
                "ASCII-only folder (scripts/kokoro-fetch.ps1 -DestDir) and set tts.kokoro.*",
                python,
            )
        key = KokoroWorkerKey(
```

The check reads the interpreter path, not the config string, so the default relative path under a non-ASCII checkout is caught. `resolve_executable_path` does not follow links (`piper_backend.py:75-91`), so the path is the venv's own.

**3.2 Test, in `tests/test_ad738g_kokoro_voice.py` after `test_b11` (`:619-634`):** `test_b12_a_non_ascii_interpreter_path_warns_on_windows_and_still_speaks(tmp_path, monkeypatch, caplog)`, async.
- If `not str(tmp_path).isascii()`, skip: the ASCII control needs an ASCII temp folder.
- `monkeypatch.setattr(kokoro_backend.sys, "platform", "win32")`.
- **(a) Absolute path.** `python = tmp_path / "v\u00e9nv" / "python.exe"` (an empty file); `cfg = _installed(tmp_path, monkeypatch, python_path=str(python))`; `svc = _RecordingService()`. Assert:
  - `synthesize("Hi.")` is not None;
  - `len(svc.calls) == 1`, so there is no refusal;
  - exactly one WARNING containing `is not ASCII`.
- **(b) The default relative path under a non-ASCII root.** `monkeypatch.setattr(piper_backend, "_probos_root", lambda: tmp_path / "r\u00f6\u00f6t")`; create `r\u00f6\u00f6t/tools/kokoro/venv/Scripts/python.exe`; `cfg = _installed(tmp_path, monkeypatch, python_path="tools/kokoro/venv/Scripts/python")`. The interpreter path is relative, and model and voices stay absolute. Assert one warning.
- **(c) ASCII control.** `python_path=sys.executable`; no such warning.
- **(d) Platform control.** Set the platform to `"linux"` and repeat (a): no warning.
- Import `piper_backend` from `probos.audio.tts` if it is not already imported.

## Section 4: K-DRIVE-REL, drive-relative Kokoro paths refused when parsed on Windows (P4)

**4.1 `src/probos/config_models/experience.py`.** Add `import sys` and `from pathlib import PureWindowsPath` to the imports (`:10-15`). SEARCH (`:692-698`):

```python
    @field_validator("python_path", "model_path", "voices_path")
    @classmethod
    def _paths_can_name_a_file(cls, value: str) -> str:
        """A path is non-blank and holds no NUL character, which no file system accepts."""
        if not value.strip() or "\x00" in value:
            raise ValueError("tts.kokoro: a path must be non-blank and must not contain a NUL character")
        return value
```

REPLACE:

```python
    @field_validator("python_path", "model_path", "voices_path")
    @classmethod
    def _paths_can_name_a_file(cls, value: str) -> str:
        """A path is non-blank and holds no NUL character, which no file system accepts. #1869: on Windows it is
        not drive-relative (``C:model.onnx``, ``C:``). Such a path is not absolute. Joined to an install root on
        another drive it keeps its own drive and drops the root, so the file would be looked up in that drive's
        current directory; joined to a root on the same drive it stays under the root, so what it names depends on
        where ProbOS is installed (``resolve_executable_path`` also refuses it for the interpreter at run time)."""
        if not value.strip() or "\x00" in value:
            raise ValueError("tts.kokoro: a path must be non-blank and must not contain a NUL character")
        if sys.platform == "win32":
            windows = PureWindowsPath(value)
            if windows.drive and not windows.is_absolute():
                raise ValueError(
                    f"tts.kokoro: {value!r} is drive-relative, so it depends on that drive's current directory; "
                    "write a full path (C:\\kokoro\\kokoro-v1.0.onnx) or a path relative to the ProbOS root"
                )
        return value
```

The check is gated on Windows, as #1869 asks and as `resolve_executable_path` behaves. On POSIX `C:x` is a legal relative name.

**4.2 Tests, in `tests/test_ad738g_kokoro_voice.py`.**
- **New `test_c5_a_drive_relative_kokoro_path_is_refused_when_parsed_on_windows(monkeypatch)`**, after `test_c4` (`:678-694`). Import `probos.config_models.experience as experience` and `monkeypatch.setattr(experience.sys, "platform", "win32")`. For each of `python_path`, `model_path`, `voices_path`:
  - `"C:model.onnx"`, `"c:tools\\x.bin"` and `"C:"` raise `ValueError` matching `drive-relative`;
  - `"C:\\tools\\kokoro\\x"`, `"C:/tools/x"`, `"\\\\server\\share\\x"`, `"tools/kokoro/x"` and `"/opt/x"` are accepted unchanged.
  - Then set the platform to `"linux"`: `"C:model.onnx"` is accepted for each field.
- **Required edit to `test_b11` (`:631`).** It builds `_installed(tmp_path, monkeypatch, python_path="C:python.exe")`, which this section now refuses at parse time on Windows (b11 is Windows-only, so Linux CI would not show it). Replace with `cfg = _installed(tmp_path, monkeypatch).model_copy(update={"python_path": "C:python.exe"})`, with the comment `# #1869: the config now refuses this when parsed (test_c5); model_copy skips validation, as a config built in code can, so the run-time refusal stays pinned.` This is the pattern of `test_b8` (`:568-570`).

## Section 5: K-WAV-RUNTIMEERROR, a WAV header `RuntimeError` is a refusal (P2, injected-only)

**5.1 `src/probos/avatars/phoneme_visemes.py:128`.** SEARCH:

```python
    except (ValueError, EOFError, wave.Error, struct.error, RecursionError) as exc:  # RecursionError: nested too deep
```

REPLACE:

```python
    except (ValueError, EOFError, wave.Error, struct.error, RecursionError, RuntimeError) as exc:  # RecursionError: nested too deep; RuntimeError: wave's chunk seek past the RIFF size (#1869)
```

**5.2 Tests, in `tests/test_ad738g_s3a_synthesizer_lipsync.py`.**
- After `_HUGE` (`:98`) add:
  ```python
  # #1869 K-WAV-RUNTIMEERROR: a LIST chunk declaring 1000 bytes inside a 16-byte RIFF body; wave.open's chunk skip
  # seeks past the RIFF chunk and raises RuntimeError (CPython 3.12 Lib/wave.py _Chunk.seek), not wave.Error.
  _CHUNK_PAST_RIFF = b"RIFF" + (16).to_bytes(4, "little") + b"WAVE" + b"LIST" + (1000).to_bytes(4, "little") + b"abcd"
  ```
- Append `(_timing(_GOOD, 12000), _CHUNK_PAST_RIFF)` to `test_x1`'s parameter list (`:243-270`) and `"chunk-past-the-riff-size"` to its `ids` (`:271-276`).
- New `test_x3_the_chunk_case_raises_runtime_error_inside_wave()`: `with pytest.raises(RuntimeError): wave.open(io.BytesIO(_CHUNK_PAST_RIFF), "rb")`. This self-check keeps the x1 case from passing vacuously if a later Python raises something else.

## Section 6: F-LEN128, the 128-character id bound is pinned (P4, test strength)

**6.1 Test only, in `tests/test_ad738f_per_agent_voices.py`.**
- After `LONG_COUNSELOR_ID` (`:40`) add `EDGE_COUNSELOR_ID = "counselor_" + "x" * 118  # 128 characters: the route's bound, accepted`.
- After `test_t3` (`:352-371`) add `test_t3b_an_agent_id_of_exactly_128_characters_speaks_the_roles_voice(crew_client, monkeypatch)`, async:
  - assert `len(EDGE_COUNSELOR_ID) == 128 and len(LONG_COUNSELOR_ID) == 129`;
  - `await rt.registry.register(SimpleNamespace(id=EDGE_COUNSELOR_ID, agent_type="counselor", pool="counselor"))`, inside the test, so the shared fixture is unchanged;
  - `record = _kokoro_on(rt, tmp_path, monkeypatch)`;
  - post `{"text": "Edge.", "agent_id": EDGE_COUNSELOR_ID, "defer_visemes": True}`;
  - assert status 200, `duration_ms == 100` (af_bella), and `[c["voice"] for c in _calls(record)] == ["af_bella"]`.

## Section 7: K-GOLDEN-1152, Testing Standards line (P3, process)

**7.1 `docs/development/engineering-principles.md`.** Insert after line 48 (`- **Run focused tests with**: ...`):

```markdown
- **A config field added, removed or renamed, or a config default changed (#1869)**: add `tests/test_ad1152_agentic_correlation.py` to the focused command. It pins a digest of the whole default `SystemConfig` dump and names no subsystem, so a focused set chosen by subject misses it and the canonical gate is the first run to fail; AD-738g lost a gate run of about 80 minutes to it. Its `_DEFAULT_CONFIG_RULE` says what to change. A changed type or bound also moves `docs/development/config-facade-baseline.yaml` (`scripts/check_config_facade.py --update-baseline`) and `docs/development/config-reference.md` (`scripts/gen_config_reference.py`), which the gate checks before its test run.
```

**Tests that pin this file** (grep, Section 12):
- `tests/test_standing_orders_layout.py`: `ENGINEERING` is in `GOVERNED` (`:46`, `:50`); "Testing Standards" is owned by it (`:79`); `### Testing Standards` must be present (`:370`); and `test_each_section_has_exactly_one_owner` (`:376`) refuses a sentence of at least `_MIN_SENTENCE_CHARS` that appears in two governed files.
- `tests/test_ad1391_s5_standing_orders.py:73`: `"the AD-1391 nightly passes it"` must occur exactly once. These bullets do not contain it.
- `:88`: the `**Gate, Batch and Push**` and `**Nightly merge freeze**` pointers are untouched.
- The pointer-path check (`test_standing_orders_layout.py:785-797`) scans only the constitution and the orchestrator profile.
- Both files are in the focused command.

## Section 8: K-POSIX-GATE, Testing Standards line (P3, process)

**8.1** Insert directly after the Section 7 bullet:

```markdown
- **Platform-dependent path semantics (#1869)**: when a change launches an interpreter or depends on how the OS reads a path (a symlink, `Path.resolve()`, `os.path.realpath`, a drive-relative or UNC path), its tests simulate the platform they are not running on, by monkeypatching `os.path.realpath` or `sys.platform`, and add a real link where the OS allows one. The canonical gate runs on Windows only, so otherwise Linux CI is the first run of the POSIX case; in AD-738g a venv interpreter followed through its link lost the venv's packages (four failures on PR #1872).
```

This contract follows that rule itself: `test_c5` and `test_b12` monkeypatch `sys.platform`.

## Section 9: Tracking (exact text)

**`PROGRESS.md`:** insert above line 3 of the BF-1081 base (`**BF-1081 (2026-12-15), #1880 -- ...`), with one blank line after it:

```markdown
**BF-1082 (2026-12-15), #1869 -- eight hardening items of the Kokoro speech follow-up: the worker's protocol descriptor, the Piper timeout bound, two path checks, a WAV header error, a length pin and two testing standards.**
- **Cause.** Recorded in #1869 after the AD-738g and AD-738f speech wave: a native write to file descriptor 1 reached the Kokoro worker's protocol pipe (only `sys.stdout` was swapped); `tts.timeout_seconds` (Piper) took infinity, NaN, zero or a value past `threading.TIMEOUT_MAX`, so the sentence deadline fired at once or never; a non-ASCII Kokoro interpreter path failed only at the first sentence; a drive-relative `tts.kokoro.model_path` or `voices_path` (`C:model.onnx`) was looked up in that drive's current directory; a WAV whose ancillary chunk runs past the RIFF size raised `RuntimeError` out of the timing check (HTTP 500); no test pinned the 128-character agent id bound; and two gate runs were lost to the AD-1152 config digest and to POSIX path semantics.
- **Change.** The worker answers on a private duplicate of fd 1 and points fd 1 at stderr before the engine loads; `tts.timeout_seconds` takes a finite value above 0 and at most 600, as Kokoro's does; on Windows the Kokoro backend logs one WARNING per sentence for a non-ASCII interpreter path and still tries; on Windows the three `tts.kokoro` path fields refuse a drive-relative value when the config is parsed; the timing check refuses such a WAV with one WARNING; a test pins the 128 bound; Testing Standards gains two lines. The config facade baseline and the config reference were regenerated for the new bound. Contract `prompts/bf-1082-kokoro-hardening.md`.
- **The Captain sees.** A config whose `tts.timeout_seconds` is zero, negative, infinite, NaN or over 600 no longer loads; on Windows a drive-relative `tts.kokoro.python_path`, `model_path` or `voices_path` no longer loads; a Kokoro venv under a non-ASCII path is named in the log. Nothing changes for the default configuration or for a value already inside the bounds.
- **Recorded, not done.** On Windows, a library linked to a separate C runtime that bound its standard output before the worker started is not redirected; the gate preflight for the AD-1152 digest stays with #1870.
- Tests: 9 new, 3 extended (`tests/test_ad738g_kokoro_voice.py`, `tests/test_ad738_piper_tts.py`, `tests/test_ad738g_s3a_synthesizer_lipsync.py`, `tests/test_ad738f_per_agent_voices.py`).
```

**`DECISIONS.md`, Era V:** insert above `### BF-1081 -- the Kokoro installer sends its test line through Python, never through a PowerShell pipe (2026-12-15, #1880)`, with one blank line after it:

```markdown
### BF-1082 -- a worker's protocol owns its descriptor; speech config refuses values the runtime cannot honour (2026-12-15, #1869)
- **The rule.** A worker that answers on stdout keeps a private duplicate of fd 1 for its protocol and points fd 1 at stderr before anything native loads. A config value that a timer, a path join or the OS cannot honour is refused when the config is parsed (`tts.timeout_seconds` is bounded as `tts.kokoro.timeout_seconds` is; on Windows a drive-relative `tts.kokoro` path is refused); a limit known only by one measurement (espeak-ng under a non-ASCII path on Windows) is a WARNING, not a refusal.
- **Why.** Swapping `sys.stdout` moves only Python-level writes. A refusal at parse time names the line to change before anything runs; a warning keeps a setup working where the measured limit does not hold.
- **Rejected.** A named pipe or socket for the worker protocol (a new transport for an injected-only finding); refusing a non-ASCII venv at run time (one measurement on one host); copying espeak-ng's data to an ASCII folder on each start (writes outside the install); a run-time refusal of drive-relative model paths (the config is always validated, by `load_config` and by the config API).
```

The banned-word check (no "fix", "clos"+"e", "resolv"+"e") holds for both entries as written. The Builder must keep it if they edit the counts.

**Suggested commit subject** (no AD or BF token): `#1869: Kokoro hardening: the worker's protocol descriptor, the Piper timeout bound, two path checks, a WAV header error, a length pin and two testing standards (Refs #1869)`

## Section 10: Tests, the focused command and the mutation table

**Red-first (required, cheap).** For each box with code (Sections 1 to 6), run its new test against the unchanged source first; it must fail. This is the "delete the change" mutant. Report each.

**Focused command** (one consolidated run on the frozen candidate; base = main + BF-1081):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1081_kokoro_fetch_check.py tests/test_ad738g_kokoro_voice.py tests/test_ad738g_s2_kokoro_prewarm.py tests/test_ad738g_s3a_timing_sidecar.py tests/test_ad738g_s3a_synthesizer_lipsync.py tests/test_ad738f_per_agent_voices.py tests/test_ad738_piper_tts.py tests/test_bf1012_kokoro_intent_speed.py tests/test_ad1152_agentic_correlation.py tests/test_ad1270e2c_experience_models.py tests/test_config_reference_current.py "tests/test_ad1270e1_config_facade.py::test_check_is_green_on_the_committed_baseline" tests/test_standing_orders_layout.py tests/test_ad1391_s5_standing_orders.py -q -n 0 -p no:randomly
```

Plus `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --check` and `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py --check`.

**Subprocess tests:**
- `test_w11` (new; one `python -I` start, about 1 s);
- the existing real-worker tests of `test_ad738g_kokoro_voice.py` (`r5` to `r7`, `t1`), `test_ad738f_per_agent_voices.py` (`t1` to `t4`, and the new `t3b`), and `test_bf1081_kokoro_fetch_check.py`;
- the facade node, which the test itself calls "the one expensive test" (five child processes).

**Time:** not measured (this draft runs no tests). Estimate 2 to 5 minutes at `-n 0`. #1869 measured `-k default_off` of the AD-1152 file at about 6 s.

| # | Box | Mutant | Killed by |
|---|---|---|---|
| M1 | K-FD1 | delete `os.dup2(2, 1)` | `test_w11` (chatter on stdout) |
| M2 | K-FD1 | after `dup2`, `return stream` instead of `os.fdopen(saved, "wb")` | `test_w11` (stdout empty) |
| M3 | K-FD1 | call `isolate_protocol_stream` after `engine_factory` | `test_w11` (load chatter on stdout) |
| M4 | K-FD1 | drop the `fileno() != 1` guard | `test_w12` (stubs called); `test_w7` |
| M5 | K-FD1 | drop `os.close(saved)` in the fallback | `test_w13` (b) |
| M6 | K-FD1 | re-raise in the fallback | `test_w13` (a), (b) |
| M7 | K-TIMEOUT-PIPER | drop `le=600.0` | `4294968.0` case |
| M8 | K-TIMEOUT-PIPER | `gt=0.0` -> `ge=0.0` | `0.0` case |
| M9 | K-TIMEOUT-PIPER | `le` -> `lt` | the `600.0` accepted line |
| M10 | K-TIMEOUT-PIPER | drop `allow_inf_nan=False` | **equivalent**: pydantic's `le` already refuses inf and NaN; kept for parity with Kokoro's field and stated intent |
| M11 | K-ASCII | drop the check | `test_b12` (a) |
| M12 | K-ASCII | `return None` after the warning | `test_b12` (a) (`svc.calls`) |
| M13 | K-ASCII | check `cfg.python_path` instead of `python` | `test_b12` (b) |
| M14 | K-ASCII | drop the platform gate | `test_b12` (d) |
| M15 | K-DRIVE-REL | drop the check | `test_c5` |
| M16 | K-DRIVE-REL | `windows.drive and not ...` -> `not windows.is_absolute()` | `test_c5` (`tools/kokoro/x` accepted) |
| M17 | K-DRIVE-REL | drop the platform gate | `test_c5` (linux accepts) |
| M18 | K-WAV | remove `RuntimeError` | `test_x1[chunk-past-the-riff-size]` |
| M19 | F-LEN128 | `<= 128` -> `< 128` at `avatars.py:307` | `test_t3b` |
| M20 | F-LEN128 | `<= 128` -> `<= 129` | existing `test_t3` (`:360`) |

Execute M1 to M6 and M15 to M17 by the Testing Standards mutation rules: in place with `.mutbak`, single-line anchors, baseline first. Red-first covers the others. No full campaign.

## Section 11: Behaviour that changes for the Captain

- **K-TIMEOUT-PIPER.** A `config/system.yaml` (or a config API patch) whose `tts.timeout_seconds` is 0, negative, `.inf`, `.nan` or above 600 is refused. `load_config` raises at boot, and the API answers its validation error. Before, it was accepted and the Piper deadline fired at once (0, negative, NaN) or never (inf, past `TIMEOUT_MAX`). The Captain's checkout has `tts.timeout_seconds: 10.0` (`D:\ProbOS\config\system.yaml:1736`), which is inside the bound. The live vessel's config was not read.
- **K-DRIVE-REL.** On Windows, a `tts.kokoro.python_path`, `model_path` or `voices_path` such as `C:model.onnx` or `C:` is refused at load with a message naming the value. Before, the interpreter degraded at run time and the model and voices were looked up in the drive's current directory. The Captain's checkout sets none of the three (same grep), so the defaults apply.
- **K-ASCII-RUNTIME.** With Kokoro selected on Windows and its interpreter under a non-ASCII path, each sentence logs one WARNING naming the path and the remedy. Speech behaves as before; it likely degrades.
- **K-WAV-RUNTIMEERROR.** Such a WAV now gives one WARNING and the rhubarb path, not HTTP 500. It is reached only by a corrupt file.
- **K-FD1, F-LEN128, the docs lines:** nothing visible.

**Nothing changes for the default configuration.** The AD-1152 golden digests `model_dump()` of the default `SystemConfig` (`tests/test_ad1152_agentic_correlation.py:228`, `:601`). This contract adds, removes and renames no field and changes no default. Field constraints and validators do not enter `model_dump()`. The defaults pass the new checks: 10.0 is in `(0, 600]`, and the default Kokoro paths have no drive.

Two checks confirm this before the gate:
- in Section 2a the facade's `canonical_dump_sha256` (a digest of the same default dump) must stay unchanged;
- the focused command runs `test_default_off_matches_pinned_base`.

## Section 12: License posture

No new dependency. `ctypes` and `msvcrt` (standard library) are used only in the test fixture and, conditionally, inside the worker function. The worker's license note (`scripts/kokoro_worker.py:24-29`) is unchanged.

## Section 13: What this does NOT change

- The BF-1081 files: `scripts/kokoro-fetch.ps1`, `scripts/kokoro_fetch_check.py`, `tests/test_bf1081_kokoro_fetch_check.py`.
- The worker line protocol.
- `resident.py`.
- `LipSyncConfig.timeout_seconds` (`experience.py:749`, also unbounded; not in #1869).
- The 128 bound on `voice_name` (`avatars.py:292`).
- The UI.
- The out-of-scope #1869 boxes (K-SECRET-DICT, K-INSTALLER-TEST, K-POSIX-INSTALL, S-R3, S-LAST, F-FAKEAUDIO).
- The gate wrapper (#1870).

## Section 14: Acceptance criteria

- [ ] Sections 1 to 8 as written; any deviation is reported with its reason.
- [ ] Red-first observed for Sections 1 to 6. M1 to M6 and M15 to M17 are killed, M10 is reported as equivalent, and on Windows the branch of 1.4 that was needed is named.
- [ ] The facade baseline diff is two `schema_sha256` lines; the config reference diff is one line; both `--check` runs pass.
- [ ] The focused command passes; `test_default_off_matches_pinned_base` passes with the golden untouched.
- [ ] The tracker entries are inserted at the stated anchors, with no banned word.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Section 15: Diff Reviewer, properties to verify

1. A native write to fd 1 never reaches the protocol stream, and an in-process caller's fd 1 is never touched.
2. The default `SystemConfig` dump is byte-identical; only the two named schema digests move.
3. Every value the old Piper field accepted inside `(0, 600]` is still accepted.
4. The drive check refuses nothing on POSIX and nothing absolute or root-relative on Windows.
5. `frames_from_timing` never raises for any `bytes` WAV.
6. The `PROGRESS.md` and `DECISIONS.md` entries sit above BF-1081's.

## Section 16: Section list and sizes

| Section | Box | Files | Est. lines (src / test / doc) |
|---|---|---|---|
| 1 | K-FD1 | worker, fake worker, `test_ad738g_kokoro_voice.py` | 30 / 95 / 0 |
| 2 (+2a) | K-TIMEOUT-PIPER | `experience.py`, `test_ad738_piper_tts.py`, 2 generated docs | 6 / 14 / 3 |
| 3 | K-ASCII-RUNTIME | `kokoro_backend.py`, `test_ad738g_kokoro_voice.py` | 12 / 45 / 0 |
| 4 | K-DRIVE-REL | `experience.py`, `test_ad738g_kokoro_voice.py` (c5 + b11 edit) | 14 / 25 / 0 |
| 5 | K-WAV-RUNTIMEERROR | `phoneme_visemes.py`, `test_ad738g_s3a_synthesizer_lipsync.py` | 1 / 10 / 0 |
| 6 | F-LEN128 | `test_ad738f_per_agent_voices.py` | 0 / 20 / 0 |
| 7 | K-GOLDEN-1152 | `engineering-principles.md` | 0 / 0 / 1 |
| 8 | K-POSIX-GATE | `engineering-principles.md` | 0 / 0 / 1 |
| 9 | trackers | `PROGRESS.md`, `DECISIONS.md` | 0 / 0 / 11 |

Total about 63 source, 209 test, 16 doc lines. One Builder delegation.

---

## Verified Against Codebase (2026-12-15, `da7c100e6d3ab11fdffa81e5d666373aa51f499f`)

```
git rev-parse HEAD -> da7c100e6d3ab11fdffa81e5d666373aa51f499f
Grep "sys\.stdout|os\.dup|def main" scripts/kokoro_worker.py
  4: -I invocation; 206: def main(; 212: protocol = sys.stdout.buffer; 214: sys.stdout = sys.stderr
Read scripts/kokoro_worker.py 1-229: serve 171-191 (stdout.write + flush 190-191); load_engine 194-203; _log 223-224; module imports 34-42
Read src/probos/audio/tts/resident.py 280-389: Timer 313; _await_answer 372-379 (skips lines whose name differs)
Grep "timeout_seconds" src/probos/audio/tts -> __init__.py:37, piper_backend.py:147,159,262, kokoro_backend.py:234
Read experience.py 636-760, 1031-1110: KokoroTTSConfig 639; timeout 671 (gt/le/allow_inf_nan); validator 692-698; TTSConfig 1031; timeout 1079 plain float; LipSyncConfig.timeout 749
Grep imports experience.py -> 8 __future__, 10 re, 11 typing.Literal, 13 pydantic, 15 is_secret_field_id (no sys, no pathlib)
Read piper_backend.py 28-101: _anchor_path 42-50; anchor_install_path 62-67; resolve_executable_path 70-98 (drive refusal 87-89)
Read kokoro_backend.py 1-236: imports 20-31 (no sys); _speak 196-235; not-installed warning 218-224
Read src/probos/audio/tts/__init__.py: select_backend builds KokoroBackend per call (46); routers/avatars.py:333 calls it per request
Grep "128" routers/avatars.py -> 292 voice_name, 307 agent_id <= 128
Read phoneme_visemes.py 74-143: _checked_spans 122; wave.open 126; except tuple 128; _refused 171-172
Read C:\...\uv\python\cpython-3.12-windows-x86_64-none\Lib\wave.py 143-277: seek raises RuntimeError 157-158; skip 190-214 (catches OSError only, 208); initfp chunk loop 258-275
D:\ProbOS\.venv\pyvenv.cfg: version_info = 3.12.13; pyproject.toml:9 requires-python >=3.12
Read tests/fixtures/fake_kokoro_worker.py 1-117: CHATTER 99-100; __main__ 112-116; load_worker 36-42
Read tests/test_ad738g_kokoro_voice.py: worker = load_worker() 45; _installed 111-119; w7 310-327; w8 330-366 (module-level import set 350); b8 560-582; b9 585-607; b10 610-616; b11 619-634 (631 python_path="C:python.exe"); c4 678-694
Read tests/test_ad738f_per_agent_voices.py: LONG_COUNSELOR_ID 40; crew_client 263-284; _kokoro_on 287-300; t3 352-371
Read tests/test_ad738g_s3a_synthesizer_lipsync.py: imports 12-37 (no struct); _wav 75-82; _HALF 96; _HUGE 98; x1 243-287
Read tests/test_ad738_piper_tts.py imports 3-30; 166-167 PiperBackend(timeout_seconds=0.2) (constructor, not TTSConfig)
Read tests/test_ad1152_agentic_correlation.py 40-80: _DEFAULT_CONFIG_RULE 54-62; grep: model_dump 228, digest 601, test 607, round-trip 1141
Read scripts/check_config_facade.py 238-253 (regenerate command), 1260-1284 (schema digest compare), 1708-1757 (--check/--update-baseline)
Read docs/development/config-facade-baseline.yaml 2250-2265 (KokoroTTSConfig), 3688-3706 (TTSConfig schema_sha256 630f4c4f...); grep SystemConfig 3473
Read scripts/run_test_gate.py 1225-1250: config-reference, config-profiles, config-facade preflight phases
Read scripts/gen_config_reference.py 125-138 (_constraints renders gt/le)
Read docs/development/config-reference.md 2052-2085: tts.timeout_seconds 2063 "—"; tts.kokoro.timeout_seconds 2082 "> 0.0, ≤ 600.0"
Read tests/test_ad1270e1_config_facade.py 1828-1838 (test_check_is_green_on_the_committed_baseline)
Grep ":\s*TTSConfig\b" src/probos -> config.py:4045 (SystemConfig.tts), voice/proposal.py:152 (a function annotation)
Read docs/development/engineering-principles.md 36-58 (Testing Standards; focused command 48)
Grep tests/test_standing_orders_layout.py -> ENGINEERING 46, GOVERNED 50, "Testing Standards" owner 79, 366-370, test_each_section_has_exactly_one_owner 376; pointer check 785-797 (constitution + orchestrator only)
Grep tests/test_ad1391_s5_standing_orders.py -> 73 ("the AD-1391 nightly passes it", 1), 88 (pointers)
Read tests/fixtures/consulted_evidence_bridge.py 530-538: os.fdopen(os.dup(1), ...) + os.dup2(2, 1)
Grep D:\ProbOS\config\system.yaml "^tts:|^  timeout_seconds|python_path: |model_path: |voices_path: " -> 1731 tts:, 1736 timeout_seconds: 10.0; no kokoro path keys
Read D:\ProbOS-worktrees\b1081\PROGRESS.md 1-12 (BF-1081 entry at line 3); DECISIONS.md 9-18 (Era V 11, BF-1081 heading 13)
Grep D:\ProbOS-worktrees\b1081\prompts\bf-1081-*.md: may-not list 35 (kokoro_worker.py, fake worker untouched); focused command 220
Grep b1081 tests/test_bf1081_kokoro_fetch_check.py "NATIVE|native|FAKE_WORKER|\.jsonl" -> 38, 117, 234 rec.jsonl, 248 rec.timed.jsonl
```

## Absence Verified (2026-12-15)

```
A1 CLAIM: nothing in the worker, src or tests moves fd 1 for the Kokoro protocol
   RUN:   Grep "\.native\.jsonl|\"NATIVE\"|K-FD1|os\.dup" over tests/**/*.py, scripts/*.py, src/**/*.py
   FOUND: src/probos/security/file_access.py:1005,1034 (unrelated reads); tests/fixtures/consulted_evidence_bridge.py:532-533 (the precedent)
   HOLDS: yes
A2 CLAIM: no test constructs TTSConfig with a timeout (so the bound breaks none)
   RUN:   Grep "TTSConfig\([^)]*timeout_seconds|tts.*timeout_seconds" tests; Grep "timeout_seconds=(0|1e|float|-)" tests/*{tts,piper,738,918,930,avatar}*
   FOUND: test_ad738g_kokoro_voice.py:688-689 (KokoroTTSConfig); test_ad738_piper_tts.py:167 (PiperBackend constructor)
   HOLDS: yes
A3 CLAIM: the runtime has no ASCII check on Kokoro paths
   RUN:   Grep "isascii\(\)|non-ASCII" src/probos/audio
   FOUND: audio/expressive/protocol.py:198, audio/hearing/protocol.py:206 (text checks, other workers)
   HOLDS: yes
A4 CLAIM: no test pins the 128-character agent id as accepted
   RUN:   Grep "def test_|overlong|\"x\" \*|129|128|registry" tests/test_ad738f_per_agent_voices.py
   FOUND: 40 (129 chars), 153/161 (role keys, 64/65), 360 (129 refused)
   HOLDS: yes
A5 CLAIM: only test_b11 builds a Kokoro config with a drive-relative path
   RUN:   Grep "python_path=\"C:|_path=\"[A-Za-z]:[^\\/]" tests
   FOUND: tests/test_ad738g_kokoro_voice.py:631
   HOLDS: yes
A6 CLAIM: no model but SystemConfig embeds TTSConfig (so two schema digests move)
   RUN:   Grep ":\s*TTSConfig\b|\[TTSConfig\]" src/probos
   FOUND: config.py:4045; voice/proposal.py:152 (function parameter, not a model)
   HOLDS: yes
A7 CLAIM: BF-1082 is unallocated
   RUN:   gh issue list --state all --search "BF-1081 OR BF-1082 OR BF-1083 OR BF-1080"; git log --all --oneline --grep "BF-1082";
          Glob prompts/bf-10[7-9]*.md; Grep "BF-108[1-9]" docs/development/roadmap.md and {PROGRESS.md,DECISIONS.md,prompts/*.md}
   FOUND: #1880 "BF-1081: ..." (highest BF in a title); no BF-1082 in titles, commits, prompts, roadmap or trackers on this tree
          (BF-1081's prompt and entries exist only in the b1081 worktree and commit ed48b82e9)
   HOLDS: yes
A8 CLAIM: no test pins the TTSConfig schema digest other than the facade check
   RUN:   Grep "schema_sha256|model_json_schema|config-facade-baseline" tests/test_ad1270e2c_experience_models.py;
          Grep "facade\.check\(|_DEFAULT_BASELINE|\"--check\"" tests/test_ad1270*.py
   FOUND: e2c reads the baseline for qualname, bases and field order only (279-287); e1:1828-1838 runs --check
   HOLDS: yes
```

## Prior Art and Blind Spots

Date used for overdue checks: 2026-12-15. `docs/research/reference-projects.md:83` (Kokoro and related) was last reviewed 2026-12-04 with a 180-day interval, so it is not overdue and needs no row update. This is plumbing, so the external search was limited to the descriptor question (two searches, one fetch).

**Prior art:**
- **The fd-1 swap: adopted.** The in-repo precedent is `tests/fixtures/consulted_evidence_bridge.py:532-533`. The same technique is the basis of [wurlitzer](https://github.com/minrk/wurlitzer), which captures C-level output via `os.dup2`. We redirect, not capture, so the library is not needed.
- **UCRT `_dup2` re-points the std handle: adopted, then proven by test.** `_dup2` closes the target, then calls `__acrt_lowio_set_os_handle`, which calls `SetStdHandle` for fds 0 to 2 in a console program. Sources: [UCRT osfinfo.cpp, ReactOS mirror](https://tangled.org/huwcampbell.com/reactos/raw/master/sdk/lib/ucrt/lowio/osfinfo.cpp) and the `dup2.cpp` in the same mirror. It is a mirror, not Microsoft's source, so `test_w11`'s handle-level case proves it, with the 1.4 fallback if not. See also [Microsoft `_dup2` docs](https://learn.microsoft.com/cpp/c-runtime-library/reference/dup-dup2) and [SetStdHandle](https://learn.microsoft.com/windows/console/setstdhandle).

**Blind spots:**
- **(1) A second C runtime, Windows only.** A DLL linked to the legacy `msvcrt.dll` that was initialised before the worker's `dup2` keeps the old handle value in its own fd table, and `_dup2` has closed that handle. A write through it then fails, or reaches whatever object later reuses the handle value. Reach needs such a library writing to stdout. None is known in the Kokoro stack, but the build of the onnxruntime and espeakng-loader wheels was not checked. Recorded in PROGRESS as "Recorded, not done"; not addressed (P4, injected-only).
- **(2) `LipSyncConfig.timeout_seconds` is also unbounded** (`experience.py:749`, a subprocess timeout). It is not in #1869. Considered, deferred.
- **(3) A root-relative Windows path (`\x`, no drive)** joins to the install root's drive. That is deterministic, not dependent on the working directory, so it is not refused.
- **(4) A non-ASCII path on POSIX** was not measured, so the warning is Windows-only.
- **(5) The config facade baseline and the config reference** (Section 1, two facts) were not in #1869. A config-bound change must regenerate both; Section 7's doc line now says so.

## Revision 1 (2026-12-15, the orchestrator, after review round 1)

- **BF-1081 is not in this batch.** Its change (#1880) is parked at its round-four stop for a decision of the Captain's, so this change lands without it: the stack's base is main, `tests/test_bf1081_kokoro_fetch_check.py` does not exist there, and the focused command of Section 10 runs without that file. None of the eight boxes touches `scripts/kokoro-fetch.ps1` or `scripts/kokoro_fetch_check.py`.
- **Tracker anchors.** The two entries sit at the top of `PROGRESS.md` and in `DECISIONS.md` Era V above whatever entry is first when the stack is laid (BF-1077's, on main `ba545c3f`); Section 9's anchors that name BF-1081's entries do not apply.
- **Review round 1 was READY** (the reviewer had the BF-1081 candidate underneath, unchanged by this slice). One P4, injected-only and not a regression, is recorded for the wave's follow-up: with file descriptor 2 closed, `os.dup(1)` returns 2 (`scripts/kokoro_worker.py:227-234`), so after `os.dup2(2, 1)` the diagnostics and the answers share the protocol pipe; the resident service passes a file for stderr and the installer's driver inherits it. Section 10's blanket "each new test fails first" does not apply to `test_t3b` and `test_x3`, which pass on the base by design (Sections 5.2 and 6).
