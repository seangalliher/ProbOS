# BF-1044 (#2081): three test fakes of os.scandir hand a file descriptor to the real function

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1044a), saved by the orchestrator
**Status:** Ready to build from main `f1ddf1d1`. Re-verify the anchors in "Check again at build time".
**Number:** BF-1044 (#2081), already allocated. This item allocates none.
**Dependencies:** none.
**Estimated tests:** 4 new test functions: 2 in `tests/test_bf918_tts_retention.py` (T1 on every host; T2 on every host, telling pass from fail only on Linux) and 2 in `tests/test_ad1391_map_capture.py` (T3, T4, every host). 2 existing ad1391 tests build their fake through the new module-level functions; their assertions are unchanged.

---

## 1. Problem

PR #2063 (docs only) failed `python-tests-shard (1)` in CI run 47565326188 with a teardown error in `tests/test_bf918_tts_retention.py::test_a_directory_that_cannot_be_listed_keeps_every_candidate`: `TypeError: expected str, bytes or os.PathLike object, not int`. CI on main passed the same day, including the PR's base.

- `_refusing_scandir` (`tests/test_bf918_tts_retention.py:498-509`) returns `scandir(path)`. That function calls `os.path.normcase(os.fspath(path))` before it calls `real_scandir(path)` (:505-507). `os.fspath(7)` raises exactly the TypeError above.
- The fake is installed on the global `os` through the test's function-scoped `monkeypatch` (:528, :576) and stays in place until that `monkeypatch` is undone.
- On Linux, `shutil.rmtree` lists each directory with `os.scandir(topfd)`, an int (CPython 3.12 `Lib/shutil.py`, `_rmtree_safe_fd`). It is guarded by `except OSError` only, so a TypeError passes through even with `ignore_errors=True`.
- The autouse functions `_ad1337_r23_credential_cli` (`tests/conftest.py:200`) and `_bf932_quiet_loop_stall_sampler` (:227) request `monkeypatch`. So `monkeypatch` is set up before `_bf326_no_magicmock_pollution` (:305) and undone after it.
- That janitor calls `shutil.rmtree(mm_dir, ignore_errors=True)` (:335) when a `MagicMock/` folder in the repository root appeared during the test. Under xdist, every worker shares that root, so another worker's test can create it at any time. The rmtree then meets the fake and raises the TypeError at teardown. This is the cause hypothesis; the CI log was not read.

Two more fakes share the defect, have the same exposure, and live in `tests/test_ad1391_map_capture.py`:
- `scandir` in `test_a_directory_whose_listing_fails_is_skipped_as_os_walk_skips_it` (:2775-2779) calls `original(path)`, then `os.fspath(path)`. It is installed by `monkeypatch.setattr` at :2781.
- `scandir` in `test_a_wide_directory_is_judged_before_os_walk_resumes` (:2825-2828) calls `os.fspath(path)` first. It is installed at :2836.

On Windows, `os.scandir` takes no file descriptor and `rmtree` lists by path, so none of this can happen on the Captain's host.

## 2. Solution

In each of the three fakes, the first statement hands an int to the real function untouched. A str, bytes or path-like argument takes the same route as on the base source.

The two ad1391 fakes move out of their test bodies into module-level functions that take the original `os.scandir`. A test can then build them with a recorder in place of the original. The two tests call these functions and keep their assertions.

The proof does not need Linux:
- T1, T3 and T4 build each fake around a recorder, call it with `7`, and assert the recorder received `7`. On the unchanged body this raises the issue's TypeError on every OS.
- T2 runs `shutil.rmtree` while the BF-918 fake is installed. This crosses the seam between rmtree and the fake. It only tells pass from fail on Linux CI.

Heavier designs rejected:
- Changing all 10 fakes that reject an int: no int can reach the other 7 (enumeration table), and two of them are trace tripwires that should fail loudly.
- A shared helper module: the three bodies share one line.
- Narrowing the scope with `monkeypatch.context()` alone: it leaves the fake wrong for an fd caller inside the block.

## 3. Decisions

- **D1. Scope.** The three fakes that are installed on the global `os` through the test's function-scoped `monkeypatch` and fail on an int. The enumeration table (section 6) judges every other `os.scandir` fake in `tests/`, with a reason.
- **D2. The int branch comes first and does nothing but delegate.** An int is never refused, recorded or wrapped. It names no path, so no path rule applies to it.
- **D3. The two ad1391 fakes become module-level functions.** `_scandir_failing_in_sub(original)` and `_scandir_recording_below(original, inside, listings)` each take the function to delegate to. Each test captures `os.scandir` at the same point as before, before its `monkeypatch.setattr`.
- **D4. The new tests never leave a recorder on the global `os`.** T1 installs its recorder inside `monkeypatch.context()`, only while `_refusing_scandir` binds it. T2 installs the fake inside `monkeypatch.context()` around the `rmtree` call. T3 and T4 install nothing.
- **D5. Context-scoped and module-attribute fakes are unchanged.** Only the code under test reaches them, and every `src/` `os.scandir` call passes a path (Absence Verified, A1). An int reaching the tracer at `test_ad1341_s4_lessons.py:320` or `test_bf958_records_link_containment.py:142` raises, which is what a tripwire is for.
- **D6. BF-1044 stays open on #2081 until Linux CI has run the change.** The PR text says so. A green Windows gate does not cover Done-when (b).

## Section 1: `tests/test_bf918_tts_retention.py`

### 1a. Imports

SEARCH:
```python
import os
import sqlite3
import struct
import sys
import time
from pathlib import Path
```
REPLACE:
```python
import os
import shutil
import sqlite3
import struct
import sys
import time
from collections.abc import Callable
from pathlib import Path
```

### 1b. The fake hands an int to the real os.scandir

SEARCH:
```python
def _refusing_scandir(refused: Path) -> object:
    """``os.scandir`` refusing to list ``refused`` as the OS refuses a directory the user may
    not read. Portable: no permission is changed, and every other directory lists."""
    real_scandir = os.scandir
    target = os.path.normcase(str(refused))

    def scandir(path: str | os.PathLike[str] = ".") -> object:
        if os.path.normcase(os.fspath(path)) == target:
            raise PermissionError(13, "Access is denied", os.fspath(path))
        return real_scandir(path)

    return scandir
```
REPLACE:
```python
def _refusing_scandir(refused: Path) -> Callable[[int | str | os.PathLike[str]], object]:
    """``os.scandir`` refusing to list ``refused`` as the OS refuses a directory the user may
    not read. Portable: no permission is changed, and every other directory lists. A file
    descriptor (an ``int``: ``shutil.rmtree`` lists through one on Linux, also in a teardown
    that runs while this fake is installed) names no path and goes to the real ``os.scandir``
    untouched (BF-1044)."""
    real_scandir = os.scandir
    target = os.path.normcase(str(refused))

    def scandir(path: int | str | os.PathLike[str] = ".") -> object:
        if isinstance(path, int):
            return real_scandir(path)
        if os.path.normcase(os.fspath(path)) == target:
            raise PermissionError(13, "Access is denied", os.fspath(path))
        return real_scandir(path)

    return scandir
```

### 1c. T1 and T2, after the store-directory test

SEARCH:
```python
    monkeypatch.setattr(os, "scandir", _refusing_scandir((data_dir / "attachments").resolve()))
    with pytest.raises(PermissionError):
        tool.main(["--data-dir", str(data_dir)])
    assert capsys.readouterr().out == ""


def _link_directory(link: Path, target: Path) -> None:
```
REPLACE:
```python
    monkeypatch.setattr(os, "scandir", _refusing_scandir((data_dir / "attachments").resolve()))
    with pytest.raises(PermissionError):
        tool.main(["--data-dir", str(data_dir)])
    assert capsys.readouterr().out == ""


def test_the_refusing_scandir_hands_a_file_descriptor_to_the_real_scandir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-1044 (#2081), every host: ``_refusing_scandir`` binds ``os.scandir`` when it is built.
    Here that is a recorder, installed only while the fake is built, so no descriptor is opened
    and nothing else meets the recorder. An int reaches it untouched; the refused directory
    still raises, and another path still lists."""
    received: list[object] = []
    listing = object()

    def recorder(path: object = ".") -> object:
        received.append(path)
        return listing

    refused = tmp_path.resolve()
    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", recorder)
        fake = _refusing_scandir(refused)

    assert fake(7) is listing
    other = str(refused / "other")
    assert fake(other) is listing
    with pytest.raises(PermissionError):
        fake(str(refused))
    assert received == [7, other]


def test_rmtree_runs_while_the_refusing_scandir_is_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-1044 (#2081): ``shutil.rmtree`` removes a tree while the fake is installed, as the
    BF-326 janitor's teardown does. On Linux rmtree lists through ``os.scandir(fd)``, so this
    test tells the two apart there; on Windows rmtree lists by path and it passes either way."""
    doomed = tmp_path / "doomed"
    (doomed / "inner").mkdir(parents=True)
    (doomed / "inner" / "note.txt").write_bytes(b"x")
    refused = tmp_path / "refused"
    refused.mkdir()

    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", _refusing_scandir(refused.resolve()))
        shutil.rmtree(doomed)

    assert not doomed.exists()
    assert refused.is_dir()


def _link_directory(link: Path, target: Path) -> None:
```

## Section 2: `tests/test_ad1391_map_capture.py`

`Callable` and `Any` are already imported (:20, :24). No import changes.

### 2a. The failing-listing fake becomes a module-level function

SEARCH:
```python
def test_a_directory_whose_listing_fails_is_skipped_as_os_walk_skips_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scratch = _scratch_tree(tmp_path / "scratch")
    original = os.scandir

    def scandir(path: Any = ".") -> Any:
        listing = original(path)
        if os.path.basename(os.fspath(path)) == "sub":
            return _ListingThatFails(listing, fail_at=2)
        return listing

    monkeypatch.setattr(os, "scandir", scandir)
```
REPLACE:
```python
def _scandir_failing_in_sub(original: Callable[..., Any]) -> Callable[..., Any]:
    """``os.scandir`` through ``original``, whose listing of a directory named ``sub`` fails at its
    second ``next``. A file descriptor (an ``int``: ``shutil.rmtree`` lists through one on Linux,
    also in a teardown that runs while this fake is installed) names no directory and goes to
    ``original`` untouched (BF-1044)."""

    def scandir(path: Any = ".") -> Any:
        if isinstance(path, int):
            return original(path)
        listing = original(path)
        if os.path.basename(os.fspath(path)) == "sub":
            return _ListingThatFails(listing, fail_at=2)
        return listing

    return scandir


def test_a_directory_whose_listing_fails_is_skipped_as_os_walk_skips_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scratch = _scratch_tree(tmp_path / "scratch")
    monkeypatch.setattr(os, "scandir", _scandir_failing_in_sub(os.scandir))
```

### 2b. The recording fake, its new function, T3 and T4

SEARCH:
```python
    finally:
        os.rmdir(link)
    assert (outside / "big").exists()


@pytest.mark.parametrize("stops", [pytest.param(True, id="stopped"), pytest.param(False, id="continued")])
def test_a_wide_directory_is_judged_before_os_walk_resumes(
```
REPLACE:
```python
    finally:
        os.rmdir(link)
    assert (outside / "big").exists()


def _scandir_recording_below(original: Callable[..., Any], inside: str, listings: list[str]) -> Callable[..., Any]:
    """``os.scandir`` through ``original`` that appends to ``listings`` each path whose normcased
    form starts with ``inside``. A file descriptor (an ``int``: ``shutil.rmtree`` lists through
    one on Linux, also in a teardown that runs while this fake is installed) is not recorded
    and goes to ``original`` untouched (BF-1044)."""

    def scandir(path: Any = ".") -> Any:
        if not isinstance(path, int) and os.path.normcase(os.fspath(path)).startswith(inside):
            listings.append(os.fspath(path))
        return original(path)

    return scandir


def test_the_failing_listing_fake_hands_a_file_descriptor_to_the_original() -> None:
    """BF-1044 (#2081), every host: the original is a recorder, so no descriptor is opened."""
    received: list[Any] = []
    listing = object()

    def original(path: Any = ".") -> Any:
        received.append(path)
        return listing

    scandir = _scandir_failing_in_sub(original)
    assert scandir(7) is listing
    sub, other = os.path.join("scratch", "sub"), os.path.join("scratch", "a")
    assert isinstance(scandir(sub), _ListingThatFails)
    assert scandir(other) is listing
    assert received == [7, sub, other]


def test_the_recording_fake_hands_a_file_descriptor_to_the_original_unrecorded(tmp_path: Path) -> None:
    """BF-1044 (#2081), every host: the original is a recorder, so no descriptor is opened."""
    received: list[Any] = []
    listing = object()

    def original(path: Any = ".") -> Any:
        received.append(path)
        return listing

    listings: list[str] = []
    below, elsewhere = str(tmp_path / "wide" / "d0000"), str(tmp_path / "elsewhere")
    scandir = _scandir_recording_below(original, os.path.normcase(str(tmp_path / "wide")), listings)
    assert scandir(7) is listing
    assert listings == []
    assert scandir(below) is listing
    assert scandir(elsewhere) is listing
    assert listings == [below]
    assert received == [7, below, elsewhere]


@pytest.mark.parametrize("stops", [pytest.param(True, id="stopped"), pytest.param(False, id="continued")])
def test_a_wide_directory_is_judged_before_os_walk_resumes(
```

### 2c. The wide-directory test builds its fake through the new function

SEARCH:
```python
    inside = os.path.normcase(str(wide))
    listings: list[str] = []
    link_tests: list[str] = []
    original_scandir, original_islink = os.scandir, os.path.islink

    def scandir(path: Any = ".") -> Any:
        if os.path.normcase(os.fspath(path)).startswith(inside):
            listings.append(os.fspath(path))
        return original_scandir(path)

    def islink(path: Any) -> bool:
```
REPLACE:
```python
    inside = os.path.normcase(str(wide))
    listings: list[str] = []
    link_tests: list[str] = []
    original_islink = os.path.islink
    scandir = _scandir_recording_below(os.scandir, inside, listings)

    def islink(path: Any) -> bool:
```

The line `monkeypatch.setattr(os, "scandir", scandir)` that follows the `islink` definition (:2836 on the base) is unchanged.

## 4. Tests

| # | Test | File | Host | Result on the base source (B1) |
|---|---|---|---|---|
| T1 | `test_the_refusing_scandir_hands_a_file_descriptor_to_the_real_scandir` | bf918 | every | FAILS at `fake(7)`: `TypeError: expected str, bytes or os.PathLike object, not int` (from `os.fspath`, :505) |
| T2 | `test_rmtree_runs_while_the_refusing_scandir_is_installed` | bf918 | every | Linux: FAILS with the same TypeError, raised from `shutil._rmtree_safe_fd` -> fake. Windows: passes (rmtree lists by path) |
| T3 | `test_the_failing_listing_fake_hands_a_file_descriptor_to_the_original` | ad1391 | every | Base: NameError (`_scandir_failing_in_sub` does not exist). With 2a applied minus its int branch (the base body moved verbatim): FAILS at `scandir(7)` with the same TypeError |
| T4 | `test_the_recording_fake_hands_a_file_descriptor_to_the_original_unrecorded` | ad1391 | every | Base: NameError. With 2b applied minus `not isinstance(path, int) and`: FAILS at `scandir(7)` with the same TypeError |
| E1 | `test_a_directory_that_cannot_be_listed_keeps_every_candidate` (existing) | bf918 | every | passes; must still pass |
| E2 | `test_a_store_directory_that_cannot_be_listed_stops_the_inventory` (existing) | bf918 | every | passes; must still pass |
| E3 | `test_a_directory_whose_listing_fails_is_skipped_as_os_walk_skips_it` (existing, re-pointed) | ad1391 | every | passes; must still pass |
| E4 | `test_a_wide_directory_is_judged_before_os_walk_resumes[stopped/continued]` (existing, re-pointed) | ad1391 | every | passes; must still pass |

**Focused check:** `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf918_tts_retention.py tests/test_ad1391_map_capture.py -q -n 0`. No other file imports from either file (Absence Verified, A2).

## 5. Mutation table

Each mutant is applied to the post-build source alone, and the focused check is run.

| # | Mutant (the edit that removes the change) | Killed by |
|---|---|---|
| M1 | bf918: delete `if isinstance(path, int): return real_scandir(path)` | T1 (every host, TypeError); T2 (Linux) |
| M2 | bf918: the int branch returns `real_scandir(".")` | T1 (`received == [7, other]`) |
| M3 | bf918: the int branch raises `PermissionError` | T1; T2 (Linux) |
| M4 | bf918: the target comparison deleted (every path delegates) | T1 (`pytest.raises(PermissionError)`); E1, E2 |
| M5 | ad1391 2a: delete the int branch | T3 (TypeError) |
| M6 | ad1391 2a: the int branch returns `_ListingThatFails(original(path), fail_at=2)` | T3 (`is listing`) |
| M7 | ad1391 2b: delete `not isinstance(path, int) and` | T4 (TypeError) |
| M8 | ad1391 2b: an int is appended to `listings` before delegating | T4 (`listings == []`) |
| M9 | ad1391 2b: `startswith(inside)` replaced by `== inside` | T4 (`listings == [below]`); E4 |
| M10 | ad1391 2a: `== "sub"` replaced by `!= "sub"` | T3 (`isinstance(..., _ListingThatFails)`); E3 |

## 6. Enumeration of os.scandir fakes in tests/

Command (the orchestrator's, at `f1ddf1d1`): `git grep -n -E "os\.scandir|\"scandir\"|'scandir'" -- tests`. It gives 57 lines in 11 files. The same pattern through ripgrep gives the same 57 lines. `scandir` occurs 95 times in those 11 files and in no other test file. Fake definitions were enumerated with `def (scandir|spy|refusing|wrapper|refused)\(` over those files.

"Reach" means what can call the fake: a fake installed on `workspace_module.os` or inside a `with` block is met only by the code called there, never by a teardown.

| # | file:line | Installed how, until when | First argument | Ruling | Pinned by |
|---|---|---|---|---|---|
| 1 | test_ad1240_workspace_results.py:853, 1121, 1129, 1189, 1264, 1277, 1287, 1636 | `patch.object(os, "scandir", wraps=os.scandir)` in `with` | untouched (MagicMock `wraps`) | safe | -- |
| 2 | test_ad1240_workspace_results.py:1221 `_HookedOs.scandir` | `workspace_module.os` (:1246), not the global `os` | `os.fspath` first | safe by reach: workspace.py:223 passes a Path | -- |
| 3 | test_ad1240_workspace_results.py:1501 `_SubstitutingOs.scandir` | `workspace_module.os` in `monkeypatch.context()` (:1483-1484) | `Path(path)` first | safe by reach (as 2) | -- |
| 4 | test_ad1240_workspace_results.py:1701 `_FreshObservationOs.scandir` | `patch.object(workspace_module, "os", view)` in `with` (:1791) | real first, then `Path(path)` | safe by reach (as 2) | -- |
| 5 | test_ad1240_workspace_results.py:2005 `_FaultyOs.scandir` | `workspace_module.os` (:2025) | `os.fspath` first | safe by reach (as 2) | -- |
| 6 | test_ad1240_workspace_results.py:2053 `_VanishingOs.scandir` | `workspace_module.os` (:2068) | `os.fspath` first | safe by reach (as 2) | -- |
| 7 | test_ad1270f_codebase_index_memo.py:166 | not a fake (a set assertion) | -- | n/a | -- |
| 8 | test_ad1341_s4_lessons.py:186 `_deny_listing` | global `os`, function monkeypatch (:191) | `isinstance(path, (str, os.PathLike))` guard, else delegates | safe | -- |
| 9 | test_ad1341_s4_lessons.py:233 `_deny_entry_type` | global `os`, function monkeypatch (:236) | untouched (wraps the listing) | safe | -- |
| 10 | test_ad1341_s4_lessons.py:320 `_traced_walk` | `pytest.MonkeyPatch.context()` (:328-332) | `os.fspath` first | safe by reach: records_store.py:665-669 passes Paths; kept as a tripwire (D5) | -- |
| 11 | test_ad1358_s1_head_to_head.py:731 `spy` | global `os`, function monkeypatch (:739) | explicit `not isinstance(path, int)` (:735) | safe | -- |
| 12 | test_ad1391_map_capture.py:2775 | global `os`, function monkeypatch (:2781) | real, then `os.fspath` | **changed** (2a) | T3, M5, M6 |
| 13 | test_ad1391_map_capture.py:2825 | global `os`, function monkeypatch (:2836) | `os.fspath` first | **changed** (2b, 2c) | T4, M7, M8 |
| 14 | test_bf880_codebase_index_test_discovery.py:209 `refusing` | global `os`, function monkeypatch (:215) | `isinstance` guard | safe | -- |
| 15 | test_bf880_codebase_index_test_discovery.py:512 | `_index_module.os` (the `os` module), function monkeypatch (:520) | `isinstance` guard | safe | -- |
| 16 | test_bf904a_git_hardening.py:627 `wrapper` | global `os`, function monkeypatch (:643) | `isinstance` guard for scandir; `real(*args, **kwargs)` | safe | -- |
| 17 | test_bf918_tts_retention.py:504 | global `os`, function monkeypatch (:528, :576) | `os.fspath` first | **changed** (1b) | T1, T2, M1-M4 |
| 18 | test_bf943_captain_document_write_refusal.py:626 | `monkeypatch.context()` (:631-634) | `Path(path)` first | safe by reach: builder_paths.py:365 and :418 pass paths (:415 `os.fspath(location)`) | -- |
| 19 | test_bf953_read_floor_spellings.py:1175 `refused` | `monkeypatch.context()` (:1178-1182) | raises AssertionError on any call, by design | safe by reach and intent | -- |
| 20 | test_bf958_records_link_containment.py:121 `_count_listings` | global `os`, function monkeypatch (:127) | untouched | safe | -- |
| 21 | test_bf958_records_link_containment.py:142 `_traced_default_walk` | `pytest.MonkeyPatch.context()` (:150-154) | `os.fspath` first | safe by reach (as 10); tripwire (D5) | -- |
| 22 | test_bf958_records_link_containment.py:316 | global `os`, function monkeypatch (:321) | `isinstance` guard | safe | -- |

## 7. Tracker templates

PROGRESS.md (top of the file):
```
**BF-1044 (2026-12-DD), #2081 -- open: three test fakes of os.scandir hand a file descriptor to the real function.**
- **The change.** `_refusing_scandir` (tests/test_bf918_tts_retention.py) and the two ad1391 fakes, now `_scandir_failing_in_sub` and `_scandir_recording_below` (tests/test_ad1391_map_capture.py), pass an int straight to the real os.scandir before any path rule.
- **Why.** On Linux shutil.rmtree lists through os.scandir(fd); the BF-326 janitor's teardown rmtree likely ran while the BF-918 fake was installed and raised TypeError (PR #2063, CI run 47565326188).
- **Unchanged.** No src/ file; the other 19 os.scandir fakes in tests/ (each judged in the contract's table); every existing assertion.
- **Tests.** Four new: three on every host with a recorder, one rmtree test that tells pass from fail on Linux.
- **Next.** Stays open on #2081 until Linux CI has run the change. Contract `prompts/bf-1044-scandir-fake-fd.md`.
```

DECISIONS.md (top of Era V):
```
### #2081 -- BF-1044: test fakes of os.scandir accept a file descriptor (2026-12-DD, #2081)

- *Scope.* `tests/test_bf918_tts_retention.py` (`_refusing_scandir`, T1, T2) and `tests/test_ad1391_map_capture.py` (`_scandir_failing_in_sub`, `_scandir_recording_below`, T3, T4). Contract `prompts/bf-1044-scandir-fake-fd.md`.
- *D1.* The scope is the fakes on the global os, installed until teardown, that reject an int; the rest are judged safe by reach in the contract's table.
- *D2.* An int goes to the real function first and untouched: never refused, recorded or wrapped.
- *D5.* Fakes scoped to a with-block or a module's os attribute are unchanged; the two tracers keep failing loudly on an unexpected call.
- *Rejected.* Changing all ten int-rejecting fakes; a shared helper module; narrowing scope with monkeypatch.context() alone.
- *Reversal.* Revert the commit.
```

## 8. What This Does NOT Change

- **Test-only.** No file under `src/` changes. The one production-code claim to check: `git diff --stat main...HEAD -- src/` is empty.
- `tests/conftest.py`, including `_bf326_no_magicmock_pollution` and its shared repository-root `MagicMock/` path.
- The other 19 rows of the enumeration table.
- `os.path.islink` fakes (bf918:554, ad1391:2830): the real `os.path.islink` goes through `os.lstat`, which takes no file descriptor, so these fakes are not narrower than the real function.
- CI configuration, `scripts/select_tests.py`, and the gate.

## 9. Acceptance Criteria

1. Sections 1 and 2 are applied as written. Each changed fake's first statement hands an int to the real function.
2. The focused check (section 4) passes on Windows. T1, T3 and T4 pass, and so do E1-E4.
3. M1-M10 are each killed by the test named in section 5.
4. One broad gate with a receipt. `tests/test_ad1391_map_capture.py` matches `SELECTOR_SELF_PATTERNS` (`scripts/select_tests.py:333`), so a selected run's verdict is fail-broad: run the full gate.
5. Linux CI on the PR passes `python-tests-shard` jobs including T2. #2081 stays open until then (D6).
6. `git diff --stat -- src/` is empty.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

Properties for the Diff Reviewer:
- In each of the three fakes, an int reaches the original or real function unchanged, as the only action on that branch.
- For a str or path-like argument, each fake does what the base did: the same comparison, the same exception arguments, the same wrapping.
- E3 and E4's assertions are byte-identical to the base. Each test binds `os.scandir` before its `monkeypatch.setattr`.
- No new test leaves a replacement of `os.scandir` installed past its own `with` block.
- Only the two test files, the trackers and this prompt change.

## 10. Verified Against Codebase (2026-12-06, base `f1ddf1d1`)

Read ranges:
- `tests/test_bf918_tts_retention.py` 1-40, 490-589:
  - imports 11-36: `import os` :16, `import sqlite3` :17, `import time` :20, `from pathlib import Path` :21; no `shutil`, no `Callable`
  - `_refusing_scandir` 498-509; `os.fspath` at :505; installed at :528 and :576
- `tests/test_ad1391_map_capture.py`:
  - 26-45: `Callable` :20, `Any` :24
  - 1400-1424: the "this-test" parameter at :1413
  - 2740-2856: `_ListingThatFails` :2742; fakes at :2775 and :2825; setattr at :2781 and :2836; the wide test's assertions at :2847-2855
- `tests/conftest.py` 290-369: `_ad1337_r23_credential_cli(monkeypatch)` :200; `_bf932_quiet_loop_stall_sampler(request, monkeypatch)` :227; `_bf326_no_magicmock_pollution` :305; `shutil.rmtree(mm_dir, ignore_errors=True)` :335
- `tests/test_ad1240_workspace_results.py` 1212-1231, 1494-1509, 1690-1709, 1788-1795, 1995-2064
- `tests/test_ad1341_s4_lessons.py` 175-334
- `tests/test_ad1358_s1_head_to_head.py` 720-744
- `tests/test_bf880_codebase_index_test_discovery.py` 200-217, 484-521
- `tests/test_bf904a_git_hardening.py` 604-665
- `tests/test_bf943_captain_document_write_refusal.py` 618-639
- `tests/test_bf953_read_floor_spellings.py` 1165-1185
- `tests/test_bf958_records_link_containment.py` 112-155, 308-323
- `src/probos/execution/workspace.py` 215-226
- `src/probos/cognitive/builder_paths.py` 410-419
- `src/probos/knowledge/records_store.py` 660-669
- `scripts/select_tests.py` 318-334
- `pyproject.toml`: `addopts = "-n 16 --dist=loadfile"` :196
- `.github/workflows/ci.yml`: `-n auto` with no `-p no:randomly` :89; `ubuntu-latest` :24; `python-version: '3.12'` :54
- CPython 3.12 `Lib/shutil.py` (fetched): `with os.scandir(topfd) as scandir_it:` in `_rmtree_safe_fd`, guarded by `except OSError as err:`; `_use_fd_functions` requires `os.scandir in os.supports_fd`; `ignore_errors` replaces `onexc` only.

## 11. Absence Verified (2026-12-06)

- **A1. CLAIM:** no `src/` call hands os.scandir an int.
  - RUN: ripgrep `scandir\(` over `src/probos`.
  - FOUND: recordings.py:477 `self._root`; builder.py:1922 `hooks_dir`; builder_paths.py:365 `directory`, :418 `pending.pop()` (strings, :415); workspace.py:223 `directory`; records_store.py:669 `directory` (Paths, :665); records_snapshot.py:224 `directory`; history.py:145 `current`; codebase_index.py:111 `tests_root`; profile_components.py:56 `directory`. (records_store.py:644 is a docstring.)
  - HOLDS: yes. Each argument is a path variable; none is a descriptor.
- **A2. CLAIM:** no file imports from or source-scans the two touched test files.
  - RUN: ripgrep `test_bf918_tts_retention|test_ad1391_map_capture` over `*.py`, and `_refusing_scandir|_ListingThatFails|original_scandir` over the repository.
  - FOUND: scripts/select_tests.py:333 (a path pattern), test_ad1391_map_capture.py:1413 (a parameter string), and the two files themselves; `prompts/ad-1391-s2b-...md` and `prompts/bf-918-...md` (historical contracts, not code).
  - HOLDS: yes.
- **A3. CLAIM:** no os.scandir fake in `tests/` exists outside the 22 rows of section 6.
  - RUN: the section 6 command (57 lines, 11 files); ripgrep count of `scandir` in tests/ (95, the same 11 files); `def (scandir|spy|refusing|wrapper|refused)\(` over those files. The `spy`/`refusing`/`wrapper` hits outside the table (ad1240_tool_result_delivery:4150, ad1240_workspace_result_lifecycle:1310/2267, ad1391:2375/2455, bf880:568, bf918_attachment_io:163, bf943:228, bf953:408) are not os.scandir fakes.
  - HOLDS: yes.

## 12. Check again at build time

- Rerun the section 6 command: the count is 57 lines in 11 files, and 63 after this change (nine lines added, three removed). A new file or fake is judged before building.
- `_refusing_scandir` is still at :498-509 and used only at :528 and :576. The ad1391 fakes are still at :2775 and :2825.
- `tests/conftest.py:200` and `:227` still request `monkeypatch`.
- CI still runs Linux, Python 3.12.
- **Checked at build time (the orchestrator, 2026-12-07, main `c2174fbd`).** The blobs of `tests/test_bf918_tts_retention.py` (`171e569f801d`) and `tests/test_ad1391_map_capture.py` (`30d69345f642`) are the same at `f1ddf1d1`, `f27d46aa` and `c2174fbd`. The section 6 command gives 57 lines in 11 files, and `scandir` occurs 95 times in `tests/`, as at `f1ddf1d1`. `_refusing_scandir` is at :498 and used at :528 and :576 only; the ad1391 fakes are at :2775 and :2825; `tests/conftest.py:200` and `:227` request `monkeypatch`. `git diff --stat f1ddf1d1 c2174fbd` is empty for `tests/conftest.py`, `.github/workflows/ci.yml`, `pyproject.toml` and `scripts/select_tests.py`; ci.yml still has `ubuntu-latest` (:24) and `python-version: '3.12'` (:54).

## 13. Prior Art and Blind Spots

- **pytest's monkeypatch guide** (https://docs.pytest.org/en/stable/how-to/monkeypatch.html) warns that patching stdlib functions can break pytest's internals. It advises `MonkeyPatch.context()` to limit scope, or patching the reference the code uses. Adapted: the new tests use `context()` (D4). Narrowing the scope of existing installs is considered, deferred: once each fake accepts every input the real function does, its scope no longer matters for this defect.
- **CPython shutil** (https://github.com/python/cpython/blob/3.12/Lib/shutil.py): rmtree's fd-based walk is why an `os.scandir` fake must accept an int on POSIX. Absorbed.
- `docs/research/reference-projects.md` has no row for pytest, CPython or xdist (grep), so no overdue-row search was spent. No internal research applies; this is test plumbing.
- **Blind spot, cross-worker janitor (considered, deferred; recommend a separate BF).** `_bf326_no_magicmock_pollution` removes a repository-root `MagicMock/` that another xdist worker may have created. It runs an rmtree in an unrelated test's teardown, and it attributes the warning to the wrong test. This change makes the fakes safe for that rmtree; it does not change the janitor.
- **Blind spot, other fd-taking functions.** Only os.scandir is in scope. `os.stat`, `os.open` and `os.listdir` also accept a descriptor or `dir_fd`. A global fake of those that rejects an int would fail the same way. None was enumerated here; the bf904a `os.open` wrapper (:627) passes `*args, **kwargs` through.
- **Blind spot, pytest-randomly.** CI runs it (no `-p no:randomly`). It reorders tests, not teardown order, so it does not cause or hide this defect.
