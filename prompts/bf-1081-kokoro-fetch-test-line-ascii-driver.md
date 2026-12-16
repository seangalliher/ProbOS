# BF-1081: the Kokoro installer reports a failed install after a good one (#1880)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16 (T12 dropped after review round 4; see the note)

**Status:** ready to build. **Issue:** #1880 (`Refs #1880`; the orchestrator closes it after the acceptance runs of section 8). **Dependencies:** none. **Estimated tests:** 1 new file, `tests/test_bf1081_kokoro_fetch_check.py`, 12 tests (14 nodes: T5 runs three cases); no existing assertion changes. **Base:** origin/main `e931c4ca` (the two files below were last changed in `6a25bc57`).

One line: step 3 of `scripts/kokoro-fetch.ps1` stops piping the test line through PowerShell; a small stdlib Python driver, run by the Kokoro venv's own Python, sends the line to the worker as ASCII bytes, exactly as the vessel does.

## Revision note (T12 dropped, 2026-12-16)

**Decision** (Architect consults 05:07Z and 05:16Z, recorded on #1880, comment 7760181657): T12 (`test_t12_the_installer_pipes_nothing_into_a_native_program`, the static scan of `scripts/kokoro-fetch.ps1`) is dropped, and T1 to T11 land. **Reason:** T12 showed a new edge in each of four review rounds, while T1 to T11, the driver, the installer edit and the eight mutants were clean in each. A regression that brings the PowerShell pipe back shows at once: the unrepaired installer exits 1 with the `0xef` error (section 8, red control). No test pins step 3 of the installer, its call or its pipeline (the item K-INSTALLER-TEST, from #1869, is now on #1662). The parser-based check is recorded on #1662, comment 7761561216.

This note supersedes the text below wherever they differ. Line numbers are those of the staged contract before this note; in this file add 1 for `:5` and 22 for every line from `:9` on.
- `:5` Status, estimated tests: **11 tests (13 nodes: T5 runs three cases)**, not 12 (14).
- `:178` "the installer's step-3 shape by a source scan" and "The source scan (T10) catches..." (the label meant T12): void. No test checks step 3's call or its pipeline; a returning pipe shows in section 8's runs and red control.
- `:215` the T12 row of the test table: deleted. The table ends at T11.
- `:217` red first: the clause "and T12 fails on `:126`" is void. Red first is the missing driver only.
- `:220` the focused command is unchanged (it names files, not tests).
- `:232` mutation row M7 (revert to `$Line | & $Python ...`): its killer was T12; it is now **NOT killed**, accepted because no test pins step 3 of the installer, its call or its pipeline. No other row of the table names T12; M1 to M6 and M8 keep their killers.
- `:245` and `:246` (PROGRESS.md text "pins the installer's call by a source scan" and "(12 new)"): superseded, see Tracking below.
- `:303` the #1869 comment: "This change adds one for the driver" only; drop "and a source scan of the call".
- `:312` acceptance: **11 tests**; red first observed for the missing driver (not T12).
- `:313` acceptance: the mutation report lists M7 as not killed, accepted per this note.
- `:365` (section 12's first absence claim, "no automated test reads scripts/kokoro-fetch.ps1's text (so no ?raw test pins line 126)", checked by a search for the file's name): void as worded. An enumeration found four tests that read this installer as part of a broad scan and assert only that unrelated names are absent: the census tests at `tests/test_ad1344_constitution_write_refusal.py:902-908`, `tests/test_bf911_protected_config_write_refusal.py:1017-1023` and `tests/test_bf943_captain_document_write_refusal.py:254-260`, and the retired-profile scan at `tests/test_standing_orders_layout.py:800-807`. The enumeration ran the 55 test files that scan directories or tracked files under a probe that records reads of the installer; the full suite was not run. What holds: none of the four asserts anything about step 3's call or its pipeline, so no test pins line 126.
- `:409` Diff Reviewer property 1 stays; it is checked by reading the diff, not by a test.
- `:418` Revision 1's T12 bullet (the raw-text redesign, "The test count stays 12 (14 nodes)", "M9 is dropped", M7 and the four hidden-pipe lines "killed by T12"): void. Its `:417` (single-quoted probe) and `:419` (5.1 trailing-backslash limit) bullets stand.

**Tracking:** section 6's PROGRESS.md and DECISIONS.md text is superseded by the BF-1081 entries of PROGRESS.md and DECISIONS.md that land with this contract; those entries are the record.

## 1. Problem

- `scripts/kokoro-fetch.ps1:126` sends the test request with a PowerShell pipe into a native program: `$Answer = $Line | & $Python -I $Worker --model $Model --voices $Voices --threads 4 --default-voice af_heart`.
- Windows PowerShell 5.1 running in a console whose input code page is UTF-8 (which it gets when it is started from a PowerShell 7 terminal, the documented `powershell -ExecutionPolicy Bypass -File scripts\kokoro-fetch.ps1`) writes `EF BB BF` before what it pipes to a native program's stdin. Reproduced in #1880's probe; setting `[Console]::OutputEncoding` (the existing guard, `:123-124`) does not stop it, and `$OutputEncoding` reads `us-ascii`. Prior report of the same PowerShell behaviour: CPython issue 21927.
- The worker's protocol is one ASCII JSON line per request (`scripts/kokoro_worker.py:9`), decoded at `:129` (`json.loads(raw.decode("ascii"))`); a decode error is a `ValueError`, so `serve` logs "unreadable request line" and returns `EXIT_UNREADABLE_LINE` = 3 (`:184-188`, `:46`).
- So `:131` sees exit 3 and `:132` throws: the installer reports failure after steps 1 and 2 succeeded. The `-TimedModel` timing check (`:137-143`) runs after the same call, so it is never reached either.
- The vessel is not affected: `src/probos/audio/tts/resident.py:311` builds the line with `json.dumps(payload, ensure_ascii=True)` and `:317` writes `line.encode("ascii") + b"\n"`.

## 2. Solution

Add `scripts/kokoro_fetch_check.py`, a standard-library driver. The installer runs it with the Kokoro venv's Python under `-I`. It starts the worker with the same command line as today (`<that python> -I <worker> --model M --voices V --threads 4 --default-voice af_heart`). It writes the request bytes the vessel writes, closes stdin, copies the worker's stdout to its own unchanged, and exits with the worker's code. The worker's stderr is inherited, so its messages reach the console as now. The installer's answer comparison, console-encoding guard and `-TimedModel` check stay as they are. Only the pipe is replaced.

**Decisions**

- **D1. A Python driver file, not an inline `-c`, `cmd /c "<"` or `Start-Process`.** It sends bytes that are exact by construction and match the vessel's (one code path, one protocol). pytest can run it against a stub worker and the real worker loop with no PowerShell, venv, models or network, which is what #1869 K-INSTALLER-TEST lacks. Rejected:
  - an inline `-c` driver: Windows PowerShell 5.1 mangles embedded double quotes in native arguments, and an inline string cannot be tested;
  - `cmd /c "... < file"`: a temp file, plus cmd quoting of the paths (`&`, `^`, spaces), and still untestable without PowerShell;
  - `Start-Process -RedirectStandardInput`: a temp file, and stdout must also go through a file to be read. 5.1 does not quote `-ArgumentList` elements that contain spaces, and `-PassThru` exit codes are unreliable without `-Wait`. Untestable without PowerShell;
  - setting `$OutputEncoding` / `[Console]::InputEncoding` before the pipe: it depends on the host's console state, the issue's probe shows the obvious setting fails, and it leaves the pipe in place.
- **D2. The worker's protocol is unchanged.** #1880 rejects stripping a BOM in the worker, because that widens the protocol to fit one caller. Test T6 pins that a BOM-prefixed line still ends the worker with exit 3.
- **D3. Driver exit codes.** The worker's code passes through (0, 2, 3, or Python's own 2 for a missing script). The driver adds two codes of its own, distinct from the worker's: **4** when the worker cannot be started (`OSError`) and **5** when the worker's code is outside 0..255 (a crash code on Windows, a signal on POSIX), each with one stderr line naming the cause. The installer treats any non-zero code as failure (`:131`, unchanged).
- **D4. No timeout.** The pipe had none. A hung worker hangs the install as before; adding one is a behaviour change #1880 does not ask for.

## 3. Builder: may and may not

- **May:** create `scripts/kokoro_fetch_check.py` and `tests/test_bf1081_kokoro_fetch_check.py`; edit the step-3 block of `scripts/kokoro-fetch.ps1` exactly as in Section 2; add the two tracker entries (Section 6).
- **May not:** change `scripts/kokoro_worker.py`, `tests/fixtures/fake_kokoro_worker.py`, `src/probos/**`, any config model or YAML; change steps 1 and 2 of the installer, its ASCII destination guard, its answer comparison or its messages; add a dependency; run the installer or download anything. A needed change outside this list is a hard stop.

## 4. Implementation

### Section 1: new file `scripts/kokoro_fetch_check.py`

```python
"""BF-1081 (#1880): the installer's test line, sent to the Kokoro worker as ASCII bytes.

``scripts/kokoro-fetch.ps1`` (step 3) runs it with the Kokoro venv's Python:
``<venv python> -I scripts/kokoro_fetch_check.py --worker W --model M --voices V --output O``.
It starts the worker as the installer always has (``<the same python> -I W --model M --voices V
--threads 4 --default-voice af_heart``), writes one request line, closes the worker's stdin,
copies the worker's stdout to its own unchanged and exits with the worker's exit code. The
worker's stderr is this process's, so its messages reach the console.

Why a driver: Windows PowerShell 5.1, in a console whose input code page is UTF-8, writes a
UTF-8 BOM before anything it pipes to a native program. The worker's protocol is one ASCII JSON
line (``scripts/kokoro_worker.py``), so a piped line was refused (exit 3) after a good install.
The bytes here are the ones ProbOS writes (``src/probos/audio/tts/resident.py``):
``json.dumps(..., ensure_ascii=True)`` encoded as ASCII, then a line feed.

Standard library only. It runs in the Kokoro venv's interpreter and imports nothing from it;
ProbOS never imports this file.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import IO

TEST_TEXT = "Kokoro is ready, Captain."
TEST_VOICE = "af_heart"
WORKER_THREADS = "4"
#: The worker's own codes are 0, 2 and 3 (``scripts/kokoro_worker.py``); these two are the driver's.
EXIT_CANNOT_START_WORKER = 4
EXIT_WORKER_ABNORMAL = 5


def request_line(output_file: str) -> bytes:
    """The one request: an ASCII JSON object and a line feed, never a BOM."""
    payload = {"text": TEST_TEXT, "output_file": output_file, "voice": TEST_VOICE, "speed": 1.0}
    return json.dumps(payload, ensure_ascii=True).encode("ascii") + b"\n"


def worker_command(python: str, worker: str, model: str, voices: str) -> list[str]:
    """The worker's command line, as the installer ran it before BF-1081."""
    return [
        python, "-I", worker,
        "--model", model, "--voices", voices,
        "--threads", WORKER_THREADS, "--default-voice", TEST_VOICE,
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="BF-1081: speak the installer's test line through the Kokoro worker")
    parser.add_argument("--worker", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--voices", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--python", default=sys.executable, help="the worker's interpreter (default: this one)")
    return parser


def main(argv: list[str] | None = None, *, stdout: IO[bytes] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out = stdout if stdout is not None else sys.stdout.buffer
    try:
        result = subprocess.run(
            worker_command(args.python, args.worker, args.model, args.voices),
            input=request_line(args.output),
            stdout=subprocess.PIPE,
            check=False,
        )
    except OSError as exc:
        print(f"BF-1081: cannot start the Kokoro worker: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return EXIT_CANNOT_START_WORKER
    out.write(result.stdout)
    out.flush()
    if not 0 <= result.returncode <= 255:
        print(f"BF-1081: the Kokoro worker ended abnormally (code {result.returncode})", file=sys.stderr, flush=True)
        return EXIT_WORKER_ABNORMAL
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
```

Where it lives and how it runs: it is a tracked file, run by path (`Join-Path $Root "scripts\kokoro_fetch_check.py"`), never imported by ProbOS or installed. A clean checkout therefore runs it with no setup. Under `-I` it needs nothing on `sys.path` but the standard library. Tests load it by path (`importlib.util.spec_from_file_location`, as `tests/fixtures/fake_kokoro_worker.py:36-42` loads the worker) and also run it as a real `python -I` subprocess.

### Section 2: `scripts/kokoro-fetch.ps1`, step 3

SEARCH:
```powershell
$Worker = Join-Path $Root "scripts\kokoro_worker.py"
$Probe = Join-Path $DestDir "fetch-check.wav"
$Timing = "$Probe.timing.json"  # AD-738g S3a: the worker's phoneme timings beside the WAV
if (Test-Path $Probe) { Remove-Item $Probe -Force }
if ($TimedModel -and (Test-Path $Timing)) { Remove-Item $Timing -Force }
# $Probe lies under $DestDir, which the guard above keeps ASCII, so the piped line needs no
# escaping (PowerShell 5.1 pipes ASCII). The worker answers in UTF-8, and PowerShell decodes
# a native program's output with [Console]::OutputEncoding, which need not be ASCII-compatible
# (a UTF-16 console garbles even an ASCII answer): the console decodes UTF-8 for this one
# call and gets its own encoding back afterwards.
$Line = '{"text": "Kokoro is ready, Captain.", "output_file": ' + (ConvertTo-Json $Probe) + ', "voice": "af_heart", "speed": 1.0}'
$ConsoleEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch { Write-Host "[warn] cannot set the console encoding; the answer comparison may fail" -ForegroundColor Yellow }
try {
    $Answer = $Line | & $Python -I $Worker --model $Model --voices $Voices --threads 4 --default-voice af_heart
    $Exit = $LASTEXITCODE
```

REPLACE:
```powershell
$Worker = Join-Path $Root "scripts\kokoro_worker.py"
$Check = Join-Path $Root "scripts\kokoro_fetch_check.py"
$Probe = Join-Path $DestDir "fetch-check.wav"
$Timing = "$Probe.timing.json"  # AD-738g S3a: the worker's phoneme timings beside the WAV
if (Test-Path $Probe) { Remove-Item $Probe -Force }
if ($TimedModel -and (Test-Path $Timing)) { Remove-Item $Timing -Force }
# BF-1081 (#1880): PowerShell never pipes text into the worker. Windows PowerShell 5.1 in a
# UTF-8 console writes a BOM before anything it pipes to a native program, and the worker's
# ASCII protocol refuses that line (exit 3). The venv's Python runs kokoro_fetch_check.py,
# which writes the request as ASCII bytes, as ProbOS does, and passes the worker's answer and
# exit code through. The worker answers in UTF-8, and PowerShell decodes a native program's
# output with [Console]::OutputEncoding, which need not be ASCII-compatible (a UTF-16 console
# garbles even an ASCII answer): the console decodes UTF-8 for this one call and gets its own
# encoding back afterwards.
$ConsoleEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch { Write-Host "[warn] cannot set the console encoding; the answer comparison may fail" -ForegroundColor Yellow }
try {
    $Answer = & $Python -I $Check --worker $Worker --model $Model --voices $Voices --output $Probe
    $Exit = $LASTEXITCODE
```

Lines `:127-153` (the `finally`, the comparison and throw, the WAV size line, the `-TimedModel` block and the closing messages) are unchanged. Also update the header comment's step 3 (`:17`) to: `#   3. One test sentence spoken through scripts/kokoro_worker.py, the worker ProbOS runs, sent by scripts/kokoro_fetch_check.py as ASCII bytes (BF-1081).`

## 5. Tests: `tests/test_bf1081_kokoro_fetch_check.py`

What pytest can pin without models, the Kokoro venv or a network: the driver's exact bytes, the worker command line, the exit-code mapping, the whole chain driver -> real worker loop (fake engine) -> WAV and answer (and the timing file the `-TimedModel` branch checks), and the installer's step-3 shape by a source scan. What it cannot pin is PowerShell 5.1's BOM itself. That depends on the console's input code page: a pytest subprocess has no console, or inherits whatever console the runner has, so a PowerShell probe would pass or fail by host state, not by code. It would also need `powershell.exe` on every CI runner (Linux CI has none). The source scan (T10) catches the regression that matters (a pipe into a native call coming back), and section 8's hand session covers the shells.

Fixtures and helpers: `_REPO = Path(__file__).resolve().parents[1]`; `DRIVER = _REPO / "scripts" / "kokoro_fetch_check.py"`; `FAKE_WORKER = _REPO / "tests" / "fixtures" / "fake_kokoro_worker.py"`; `load_driver()` by `spec_from_file_location("kokoro_fetch_check", DRIVER)`. Write a **byte-recording stub worker** to `tmp_path` in a fixture:

```python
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
```

Run the driver as the installer does: `subprocess.run([sys.executable, "-I", str(DRIVER), "--worker", W, "--model", M, "--voices", V, "--output", O], capture_output=True, timeout=60)`. The default `--python` is then `sys.executable` under `-I`. The `--voices` file holds the stub's exit code.

| ID | Test | Pins |
|---|---|---|
| T1 | `test_t1_the_request_line_is_one_ascii_json_line_with_no_bom` | `request_line(p)`: no `codecs.BOM_UTF8` prefix, ends `b"\n"`, exactly one `b"\n"`, no `b"\r"`, decodes as ASCII, `json.loads` gives `{"text": TEST_TEXT, "output_file": p, "voice": "af_heart", "speed": 1.0}` |
| T2 | `test_t2_a_non_ascii_output_path_is_escaped_not_sent_raw` | `request_line("C:\\caf\u00e9\\o.wav")` decodes as ASCII and round-trips to the same path |
| T3 | `test_t3_the_worker_receives_exactly_the_vessels_bytes_on_stdin` | subprocess driver -> stub: recorded stdin `== request_line(O)` and `== json.dumps(same payload, ensure_ascii=True).encode("ascii") + b"\n"` (the `resident.py:311,317` recipe, spelled out in the test); driver stdout `== b"ANSWER\n"`; exit 0 |
| T4 | `test_t4_the_worker_runs_isolated_with_the_installers_arguments` | the stub's argv record `== ["--model", M, "--voices", V, "--threads", "4", "--default-voice", "af_heart"]` and `isolated == 1` |
| T5 | `test_t5_the_workers_exit_code_passes_through` (parametrize 0, 2, 3) | driver exit `==` the stub's code; stdout still relayed |
| T6 | `test_t6_the_worker_still_refuses_a_bom_prefixed_line` | the cause and D2: `load_worker().serve(FakeEngine(), io.BytesIO(codecs.BOM_UTF8 + request_line(O)), ...)` returns 3, writes no stdout, calls no engine; the same line without the BOM returns 0 and answers `O` |
| T7 | `test_t7_the_driver_speaks_through_the_real_worker_loop` | cross-seam: subprocess driver -> `FAKE_WORKER` (model `rec.jsonl`, voices any file): exit 0; stdout `== str(O).encode("utf-8") + b"\n"` (what `:131` compares after `Trim()`); `O` exists and starts `b"RIFF"`; the record's one call has text `TEST_TEXT`, voice `af_heart`, speed `1.0`, lang `en-us`; no `O + ".timing.json"` |
| T8 | `test_t8_a_timed_model_leaves_the_timing_file_the_installer_checks` | as T7 with model `rec.timed.jsonl`: exit 0 and `O + ".timing.json"` exists (the `-TimedModel` branch, `:137-143`) |
| T9 | `test_t9_a_worker_that_cannot_start_gives_4` | in-process `main([... "--python", str(tmp_path / "missing.exe")], stdout=io.BytesIO())` returns `EXIT_CANNOT_START_WORKER`; stderr (capsys) names "cannot start"; nothing written to stdout |
| T10 | `test_t10_an_abnormal_worker_code_gives_5` | monkeypatch the module's `subprocess.run` to return `subprocess.CompletedProcess([], -11, b"x\n")`; `main(...)` returns `EXIT_WORKER_ABNORMAL`, the relayed stdout is `b"x\n"`, stderr names the code |
| T11 | `test_t11_the_driver_imports_only_the_standard_library` | AST scan of `DRIVER` (the `imported()` helper of `tests/test_ad738g_kokoro_voice.py:331-338`, copied, not imported): imports `<= {"__future__", "argparse", "json", "subprocess", "sys", "typing"}` |
| T12 | `test_t12_the_installer_pipes_nothing_into_a_native_program` | source scan of `scripts/kokoro-fetch.ps1` (read as text): no non-comment line matches `\|\s*&`, and one non-comment line contains `& $Python -I $Check` and `--output $Probe`, with `$Check` joined from `scripts\kokoro_fetch_check.py`. Comment in the test: *"BF-1081: this scan pins a property (no PowerShell pipe into the worker), not the shipped line; if the call is restructured, keep the property and record why here."* |

Order-independent: every test writes under its own `tmp_path`, with no shared state. Red first: on the base, T1 to T11 fail at collection or load (the driver file is absent), and T12 fails on `:126`. T6 passes on the base, as a control.

**Focused command:**
`d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1081_kokoro_fetch_check.py tests/test_ad738g_kokoro_voice.py tests/test_ad738g_s3a_timing_sidecar.py -q -n 0`

**Mutation table (to execute; record base tree and the driver's sha256 as the campaign of record):**

| M | Mutation | Expected killer |
|---|---|---|
| M1 | `request_line` prepends `b"\xef\xbb\xbf"` | T1, T3, T7 |
| M2 | `b"\n"` becomes `b"\r\n"` | T1, T3 |
| M3 | `ensure_ascii=False` and `.encode("utf-8")` | T2 |
| M4 | `return result.returncode` becomes `return 0` | T5 |
| M5 | drop `out.write(result.stdout)` | T3, T7 |
| M6 | drop `"-I"` from `worker_command` | T4 |
| M7 | revert the installer's call to `$Line \| & $Python ...` | T12 |
| M8 | abnormal-range check removed | T10 |

## 6. Tracking

Precedent checked: BF-1080 and BF-1076 each added one entry at the top of `PROGRESS.md` (`PROGRESS.md:3`, `:10`) and one at the top of Era V in `DECISIONS.md` (`DECISIONS.md:13`, `:18`). Neither added a roadmap row, and `docs/development/roadmap.md` has no `| BF-10xx` row (grep below), so the roadmap is not touched (the same precedent as BF-1038 section 9).

PROGRESS.md entry (top, above BF-1080):
```
**BF-1081 (2026-12-15), #1880 -- the Kokoro installer no longer reports a failed install after a good one under Windows PowerShell 5.1.**
- **Cause.** Step 3 of `scripts/kokoro-fetch.ps1` piped the test request into the worker. Windows PowerShell 5.1 in a console whose input code page is UTF-8 (as when started from a PowerShell 7 terminal) writes a UTF-8 byte-order mark before anything it pipes to a native program, and the worker reads one ASCII JSON line per request, so it refused the line (exit 3) and the installer reported failure; the timed-model check after it was never reached. The vessel was not affected: it writes the request as ASCII bytes.
- **Change.** A standard-library driver, `scripts/kokoro_fetch_check.py`, run by the Kokoro venv's Python, sends the request as the bytes the vessel writes and passes the worker's answer and exit code through (4 when the worker cannot start, 5 for an abnormal code). The worker's protocol is unchanged. Contract `prompts/bf-1081-kokoro-fetch-test-line-ascii-driver.md`.
- **The Captain sees.** The documented install command reports success after a good install, from either shell; with -TimedModel the timing check runs.
- **Recorded, not done.** The PowerShell side of the installer still has no automated test (#1869 K-INSTALLER-TEST; this change tests the driver and pins the installer's call by a source scan).
- Tests `tests/test_bf1081_kokoro_fetch_check.py` (12 new).
```

DECISIONS.md entry (top of Era V, above BF-1080):
```
### BF-1081 -- the Kokoro installer sends its test line through Python, never through a PowerShell pipe (2026-12-15, #1880)
- **The rule.** No installer script pipes text into the Kokoro worker. The test line goes through `scripts/kokoro_fetch_check.py`, run by the Kokoro venv's Python, which writes the bytes the vessel writes (ASCII JSON, one line feed) and passes the worker's answer and exit code through. The worker keeps its one-ASCII-line protocol.
- **Why.** Windows PowerShell 5.1 in a UTF-8 console prefixes piped input with a byte-order mark; the bytes then depend on the host's console, not on the script. A Python driver sends the same bytes on every host and can be tested without PowerShell, models or a network.
- **Rejected.** Stripping a byte-order mark in the worker (widens the protocol for one caller); an inline `-c` driver (Windows PowerShell 5.1 mangles embedded quotes in native arguments, and it cannot be tested); `cmd /c` with a redirected file or `Start-Process -RedirectStandardInput` (temporary files and argument-quoting traps, and neither can be tested without PowerShell); setting the console encodings before the pipe (depends on host state, and the issue's probe shows the obvious setting does not help).
```

Public text check: the two entries and the commit subjects are ASCII, and no commit subject carries an `AD-` or `BF-` token. Suggested subjects: `#1880: the build prompt of the Kokoro installer's test-line repair (Refs #1880)`, `#1880: the Kokoro installer sends its test line through Python, so Windows PowerShell 5.1 no longer reports a failed install (Refs #1880)`, `#1880: the tracker entries of the Kokoro installer's test-line repair (Refs #1880)`.

## 7. License posture

No new dependency. The driver imports only the standard library (pinned by T11) and runs as its own process, in the Kokoro venv's interpreter. ProbOS imports nothing from it, and it imports nothing from the venv. The installer still pins `kokoro-onnx==0.6.1` and the same three model files. `THIRD_PARTY_LICENSES.md` is unchanged.

## 8. Acceptance runs (hand session; the orchestrator runs it on this host after the build)

**Where.** Run in a scratch checkout of the built branch, at an ASCII path, for example `git worktree add C:\scratch\bf1081 <branch>`. Run every command from that checkout's root. Do not use the vessel's checkout. The vessel's `tools/kokoro` is separate and must not be touched.

**Host-side effects (remove afterwards):**
1. `<scratch>\tools\kokoro\` (the venv, the model files, `*.part` on a failed download). It is gitignored (`.gitignore:3`).
2. uv's cache (wheels for kokoro-onnx 0.6.1, onnxruntime, numpy, phonemizer, espeakng-loader and their dependencies; tens of MB, not measured here). Find it with `uv cache dir`. Remove only what this session added: `uv cache clean kokoro-onnx onnxruntime phonemizer espeakng-loader`, or leave it if it is shared.
3. A uv-managed Python 3.12, only if none was already found (`uv python list --only-installed` before and after; location `uv python dir`).
4. The holding folder for model files (below), for example `C:\scratch\kokoro-models`.
5. Nothing under `%LOCALAPPDATA%\ProbOS`, no config file, no registry key. The installer writes and then removes `fetch-check.wav` and `fetch-check.wav.timing.json` inside `tools\kokoro`.

**Downloads.** `kokoro-v1.0.onnx` 325,532,387 bytes, `voices-v1.0.bin` 28,214,398 bytes (`scripts/kokoro-fetch.ps1:53-54`), and with `-TimedModel` also `kokoro-v1.1.onnx` 325,505,369 bytes (`:58`). Each file is downloaded fresh once: about 679 MB in all, plus the wheels. Each run's step 3 takes a few seconds (the issue measured 1.9 s for the worker).

**Clean step (before every run):** `Remove-Item -Recurse -Force tools\kokoro -ErrorAction SilentlyContinue`. In runs 3 to 5 you may then seed the model files that are already verified: `New-Item -ItemType Directory tools\kokoro | Out-Null; Copy-Item C:\scratch\kokoro-models\* tools\kokoro\`. The script re-hashes them and prints `[skip] ... (present, SHA-256 verified)`. The venv is always rebuilt. The record says which runs were seeded. Seeding is allowed because BF-1081 changes only step 3: steps 1 and 2 still run in full on the venv, and on each file's first download.

**Console precondition (Run 1 only, record the output):** in the PowerShell 7 terminal, run `powershell -NoProfile -Command '[Console]::InputEncoding.WebName; $OutputEncoding.WebName'` (single quotes: with double quotes the outer PowerShell expands `$OutputEncoding` itself and the command fails). The expected output is `utf-8` then `us-ascii` (the reproduced configuration). If the first line is not `utf-8`, run `[Console]::InputEncoding = [Text.UTF8Encoding]::new($false)` in the pwsh 7 terminal and probe again. Without that, Run 1 does not exercise the defect.

| Run | Shell (how started) | Command | Fresh downloads |
|---|---|---|---|
| 1 | PowerShell 7 terminal | `powershell -ExecutionPolicy Bypass -File scripts\kokoro-fetch.ps1` | v1.0 onnx, voices; afterwards copy both to the holding folder |
| 2 | Windows PowerShell 5.1 started directly (Win+R `powershell`, or the Start menu), not from pwsh | `powershell -ExecutionPolicy Bypass -File scripts\kokoro-fetch.ps1 -TimedModel` | v1.1 onnx (seed the other two); afterwards copy it to the holding folder |
| 3 | PowerShell 7 terminal | same as 2 (`-TimedModel`) | none (seed all three) |
| 4 | Windows PowerShell 5.1 started directly | same as 1 (no flag) | none (seed two) |
| 5 | PowerShell 7 terminal, the script under pwsh itself | `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\kokoro-fetch.ps1` | none (seed two) |

After each run, record `$LASTEXITCODE` in the calling shell. **Expected:** exit `0`. The last lines without `-TimedModel`:
```
[ ok ] the Kokoro venv cannot import probos
AD-738g: kokoro worker ready (54 voices, default af_heart)
[ ok ] the Kokoro worker spoke the test line (<N> bytes of 24 kHz WAV)

Kokoro is installed at: <scratch>\tools\kokoro
Set tts.backend: kokoro and tts.sentence_pipelining_enabled: true in config/system.yaml, then restart.
```
With `-TimedModel`, also `[ ok ] the model reports phoneme timings (lipsync.backend: synthesizer can use them)` after the WAV line, and the two closing lines that begin `For lip-sync timed by the voice` and `To go back`. `tools\kokoro\fetch-check.wav` must be absent afterwards. **Failure looks like** exit `1` and `The Kokoro worker did not speak the test line (exit <n>, ...)`; exit 3 with "unreadable request line" means the BOM is reaching the worker again.

**Red control (once, after Run 1, while its install is in place):** `git show origin/main:scripts/kokoro-fetch.ps1 > scripts\kokoro-fetch-base.ps1` (in the pwsh 7 terminal), then `powershell -ExecutionPolicy Bypass -File scripts\kokoro-fetch-base.ps1`. Expect exit `1` with `unreadable request line ... 0xef in position 0` (nothing downloads: the files are present and verified). Then run `Remove-Item scripts\kokoro-fetch-base.ps1`. pwsh's `>` writes UTF-8 without a BOM, which 5.1 reads as ANSI. That is safe because the base script is pure ASCII (Grep `[^\x00-\x7F]` in `scripts/kokoro-fetch.ps1`: no match, 2026-12-15).

**Where the results go:**
- **#1880:** one comment with a table of runs 1 to 5 and the red control. Columns: shell and how it was started, console probe (Run 1), flag, seeded or fresh, exit code, last line, wall time. Name the scratch path and the commit.
- **#1869:** one comment headed `K-INSTALLER-TEST record (BF-1081)` with the same table, plus a link to the #1880 comment. Leave K-INSTALLER-TEST unticked: the installer's PowerShell side still has no automated test. This change adds one for the driver and a source scan of the call.

## 9. What this does NOT change

`scripts/kokoro_worker.py` and its protocol (one ASCII JSON line, exit codes 0/2/3); the vessel's use of the worker (`src/probos/audio/tts/resident.py`, `kokoro_backend.py`); any config field or default; steps 1 and 2 of the installer, its ASCII destination guard, the console-encoding guard, the answer comparison and every user-visible message; `tests/fixtures/fake_kokoro_worker.py`; #1869 K-FD1 (a native write to fd 1 still reaches the answer, which the driver relays unchanged); the other two PowerShell pipes into native programs (section 12).

## 10. Acceptance criteria

- [ ] `scripts/kokoro_fetch_check.py` as in Section 1. The installer's step 3 calls it as in Section 2, with no pipe into a native program.
- [ ] 12 tests in `tests/test_bf1081_kokoro_fetch_check.py`. The focused command is green. Red-first was observed (T12 and the missing driver) and reported.
- [ ] The mutation table was executed and each row's killer reported, with the campaign of record (base tree, driver sha256).
- [ ] The two tracker entries are added as in section 6; there is no roadmap edit.
- [ ] Section 8's runs 1 to 5 and the red control pass on this host, with the two comments posted.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 11. Verified Against Codebase (2026-12-15, `e931c4ca`)

```
git rev-parse HEAD
  e931c4caf54f04af2104b9478a42fcaaf14aa354
git log -1 --format=%H -- scripts/kokoro-fetch.ps1 scripts/kokoro_worker.py
  6a25bc575b42b35dce6118f88943523bcd4e6299
Read scripts/kokoro-fetch.ps1 (153 lines)
  17:  #   3. One test sentence spoken through scripts/kokoro_worker.py, the worker ProbOS runs.
  53:  @{ name = "kokoro-v1.0.onnx"; size = 325532387; ...
  54:  @{ name = "voices-v1.0.bin";  size = 28214398;  ...
  58:  $Files += ,@{ name = "kokoro-v1.1.onnx"; ... size = 325505369; ...
  112: $Worker = Join-Path $Root "scripts\kokoro_worker.py"
  122: $Line = '{"text": "Kokoro is ready, Captain.", "output_file": ' + (ConvertTo-Json $Probe) + ...
  123-124: $ConsoleEncoding = [Console]::OutputEncoding / try { [Console]::OutputEncoding = ...UTF8Encoding $false }
  126: $Answer = $Line | & $Python -I $Worker --model $Model --voices $Voices --threads 4 --default-voice af_heart
  131: if ($Exit -ne 0 -or -not (Test-Path $Probe) -or "$Answer".Trim() -ne $Probe) {
  137-143: if ($TimedModel) { if (-not (Test-Path $Timing)) { throw ... } ... "[ ok ] the model reports phoneme timings ..." }
Read scripts/kokoro_worker.py
  9:   Protocol (Piper's ``--json-input``): one ASCII JSON object per stdin line,
  46:  EXIT_UNREADABLE_LINE = 3
  129: request = json.loads(raw.decode("ascii"))
  184-188: except ValueError as exc: ... "unreadable request line; exiting" ... return EXIT_UNREADABLE_LINE
grep -n "ensure_ascii|encode(\"ascii\")" src/probos/audio/tts/resident.py
  311: line = json.dumps(payload, ensure_ascii=True)
  317: proc.stdin.write(line.encode("ascii") + b"\n")
grep -n "kokoro-fetch|kokoro_worker" tests   (Grep tool; git grep is denied under the bridge)
  tests/fixtures/fake_kokoro_worker.py:29,36-42  WORKER_PATH / load_worker() by spec_from_file_location
  tests/test_ad738g_kokoro_voice.py:298  test_w6_an_unreadable_line_ends_the_worker
  tests/test_ad738g_kokoro_voice.py:330-350  stdlib/numpy import scan of the worker (imported() helper 331-338)
  tests/test_ad738g_kokoro_voice.py:497  assert "scripts/kokoro-fetch.ps1" in caplog.text   (a log message; unaffected)
  tests/test_ad738g_s3a_synthesizer_lipsync.py:311  comment naming -TimedModel   (unaffected)
  + the fake-worker users: test_ad738f_per_agent_voices.py, test_ad738g_s3a_timing_sidecar.py,
    test_ad738g_s2_kokoro_prewarm.py, test_bf1012_kokoro_intent_speed.py, test_bf1012_delivery_check.py
grep -n "\.timed\.jsonl" tests/fixtures/fake_kokoro_worker.py
  10, 115: a --model name ending .timed.jsonl makes the fake report timings
grep -n "^/?tools" .gitignore
  3: /tools/
grep -n "| BF-10\d\d" docs/development/roadmap.md
  (no match)
grep -n "BF-1080|BF-1076" PROGRESS.md DECISIONS.md
  PROGRESS.md:3, :10; DECISIONS.md:13, :18
```

## 12. Absence Verified (2026-12-15)

```
CLAIM: no automated test reads scripts/kokoro-fetch.ps1's text (so no ?raw test pins line 126)
RUN:   Grep "kokoro-fetch" in tests/
FOUND: tests/test_ad738g_kokoro_voice.py:497 (a log message), tests/test_ad738g_s3a_synthesizer_lipsync.py:311 (a comment)
HOLDS: yes

CLAIM: scripts/kokoro_fetch_check.py and tests/test_bf1081_* do not exist
RUN:   Glob {scripts/kokoro*,tests/test_bf1081*,tests/test_*kokoro_fetch*}
FOUND: scripts/kokoro-fetch.ps1, scripts/kokoro_worker.py
HOLDS: yes

CLAIM: the other places in scripts/ that pipe text into a native program
RUN:   Grep '\|\s*&|\|\s*(python|py|uv|git|gh|node|npm|cmd|pwsh|powershell)\b|\|\s*\$\w+' in scripts/*.{ps1,psm1,cmd,bat}
       Grep '\|\s*$|Start-Process|RedirectStandardInput|StandardInput' in scripts/*.{ps1,psm1}
FOUND: scripts/kokoro-fetch.ps1:126            (this BF)
       scripts/phantom-api-precheck.ps1:288    $filteredBody | & $pythonExe $helperPath --src-root $srcRoot
       scripts/wave-orchestrator.ps1:387       $raw | & $py -c "import sys, yaml, json; ..."
       scripts/avatar-assets-fetch.ps1:101     ... | Out-File   (a cmdlet, not a native program)
       scripts/wave-orchestrator.ps1:186, :227 Get-Content ... |  (cmdlet pipelines)
HOLDS: two second sites; neither is this defect with this repair:
  - phantom-api-precheck.ps1 refuses any PowerShell below 7 (:31-33). pwsh 7's $OutputEncoding is
    UTF-8 without a BOM, and its helper reads stdin as UTF-8 text (phantom_api_ast_helper.py:1292-1297),
    not as an ASCII protocol. Not affected.
  - wave-orchestrator.ps1:387 has no version guard, so under 5.1 in a UTF-8 console its YAML text may
    gain a BOM. The consumer is yaml.safe_load on a text-mode stdin, a different program, and the repair
    is different (pass $planPath as an argument and open it in Python). Unmeasured; considered, deferred:
    the orchestrator records it in #1880's closing comment as a follow-up candidate.

CLAIM: BF-1081 is free
RUN:   gh issue list --state all --search "\"BF-1081\" in:title"  -> []
       git log --all --format=%s --grep=BF-1081                   -> (none)
       Glob prompts/bf-10[89]*.md                                 -> prompts/bf-1080-...md only
       Grep "| BF-10\d\d" docs/development/roadmap.md             -> (none)
HOLDS: yes (ceiling BF-1080, per the orchestrator's four-source enumeration at 16:58Z, confirmed above)
```

## 13. Prior Art and Blind Spots

This is a bug fix in operator plumbing, so the reference-projects review is skipped. One bounded search was done:
- **PowerShell BOM on native stdin:** CPython issue 21927 ("BOM appears in stdin when using Powershell", https://bugs.python.org/msg223238) reports the same behaviour under code page 65001. Its remedy (set `$OutputEncoding` to BOM-less UTF-8) is **rejected** here (D1): the bytes would still depend on host state, and #1880's probe shows the console setting alone does not help. Microsoft's `about_Character_Encoding` (https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding) documents that only PowerShell 6+ defaults to BOM-less UTF-8. **Absorbed:** send bytes from a program whose encoding we control.
- **Blind spots covered:** a non-ASCII output path (T2; the installer's guard keeps it ASCII anyway); a worker crash code outside 0..255 (D3, T10); the worker's stderr staying on the console (it is inherited, so 5.1 makes no error records of it, as before); `-I` on both processes (T4); the timed branch (T8).
- **Blind spots left:** a hung worker hangs the install (D4, unchanged); #1869 K-FD1 (a native write to fd 1) still fails the strict comparison; there is no POSIX installer (#1869 K-POSIX-INSTALL).

## 14. Diff Reviewer: properties to verify

1. No line of `scripts/kokoro-fetch.ps1` pipes into a native program, and steps 1 and 2 and the messages are byte-identical to the base outside the step-3 block and the header line `:17`.
2. The worker receives exactly `json.dumps(payload, ensure_ascii=True).encode("ascii") + b"\n"` for the installer's payload, and the worker command line equals the base's (`-I`, `--threads 4`, `--default-voice af_heart`).
3. Every exit path of the driver gives a non-zero code when the worker did not answer cleanly, and the installer still fails on any non-zero code.
4. The driver imports only the standard library; nothing in `src/probos` imports it.
5. `scripts/kokoro_worker.py` and `tests/fixtures/fake_kokoro_worker.py` are unchanged.

## Revision 1 (2026-12-15, the orchestrator, after review rounds 1 to 3)

- **Section 8, console precondition:** the probe command is single-quoted. With double quotes the outer PowerShell expands `$OutputEncoding` itself and the command fails (found by running it; round 1, P2).
- **T12 (section 5), redesigned after the round-three brake (decided by the Architect, `Design: suspect`: the choice that T12 must ignore comments):** the first repair of round 1 cut comments with a hand-written helper, `_without_comment`, which re-implements PowerShell's quoting; each of rounds 2 and 3 found another edge of it that hid a real pipe from the scan (a backtick-escaped quote; escaped whitespace) or failed a comment glued to a quoted token. The helper and its inline assertions are removed. T12 now reads the raw installer text: it fails on any `|` in any line, comments included, that is not followed by `Out-Null` (the installer's only pipe, step 1, `| Out-Null`; the Architect's decision named two narrower patterns, `\|\s*&` and a pipe into `$Python`, which this rule contains, and it also finds a pipe whose command is on the next line, which a per-line pattern for `& $Python` cannot see), so a comment that quotes a pipe must be reworded (the assertion message says so) and a new legitimate pipe is a conscious edit of the test; it counts the call line and the `$Check = Join-Path ...` line only among lines that are not whole-line comments and matches the second from the start of the line, so trailing, glued and whole-line comments pass. The test count stays 12 (14 nodes); mutant M9 is dropped, and M7 (a restored pipe) and four inserted hidden-pipe lines (the round 2 and round 3 cases, one without `&`, one with its command on the next line) are killed by T12. Every pipe is covered, whatever the command; a redirect or `Start-Process -RedirectStandardInput` is not a pipe and is not covered, and nothing in the installer does that.
- **Recorded limit (injected-only, not a regression):** Windows PowerShell 5.1 turns a space-containing argument that ends in a backslash into one that ends in a double quote; PowerShell 7 keeps it. The installer's `$Worker`, `$Model`, `$Voices` and `$Probe` always end in a file name, so its call is not affected.
