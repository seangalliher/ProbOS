# BF-1009 (#1895): a stalled Ship's Records history raises one Bridge alert, names itself in the boot summary, and clears itself

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Revised by:** the orchestrator, 2026-11-29, after the base moved (BF-1008 batches B to G merged). Re-verified on main `a787a618`: the independent oracle applies all 28 edits (3 new files) to that tree; of the 51 repo paths the contract names, 42 have no commit since `3e286500`, 4 are the files it creates, and 5 changed (the four tracker files, which P-T1 and P-T2 now anchor on the newest entries, BF-1008 batch G, and `src/probos/runtime.py`, two additions before every anchor of this contract: a `TYPE_CHECKING` import and five lines near line 937, commit `cfa126be`); the `runtime.py` line numbers of section 14 and the one in the Problem table (`runtime.py:2203`, now `runtime.py:2209`) are mapped through that diff and read the same. The two tracker entries carry the build date, 2026-11-29, not the drafting date. The test count is 27 functions (43 cases), counted from the built file; the draft said 26. No behaviour or test of the contract changed.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29: the round-1 repair (R1) of review round 1's findings 1 to 6, each reproduced on the T_review tree `70fee374`. `WardRoomRouter.deliver_bridge_alert` returns whether the Ward Room thread was posted, and logs rather than raises a failed notification or audit row after the post (P-W1); the watch counts a key as raised only on True, signals its first reading before it delivers, and never lets an incomplete reading lower or resolve a raised key; the alert's commit date never aborts it (P-B1, P-B3); two narrow protocols replace the concrete service and the `Any` router; the trackers say the alert and the doctor share thresholds, not every outcome. Finding 7 goes to the BF-1009 wave's follow-up issue.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29: the round-2 repair (R2) of review round 2's finding 1 (P2, injected only, a regression of R1), reproduced on T_review2 `ef8db88d` with the real `WardRoomService`. `ThreadManager.create_thread` commits before its two unguarded event emissions (thread-created and `PEER_REPETITION_DETECTED`), so a raise there made `deliver_bridge_alert` report a stored thread refused, and the watch posted it again. The router now looks the thread up (`list_threads`) when `create_thread` raises, and a stored thread counts as posted (P-W1); one real-store test, one router test with three cases, six mutation rows. The root, the unguarded tail of `create_thread` for its 34 callers in 21 files, goes to the BF-1009 wave's follow-up issue (section 16).
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29: the round-3 repair (R3) of review round 3's findings 1 and 2, text only. The test inventories read 32 tests (53 cases) and 3 router tests (6 cases); the campaign of record fingerprints eight source files and three test files; the root's census is 34 calls of `WardRoomService.create_thread` in 21 files plus its delegation (two `.create_thread(` lines call the synchronous `ChatThreadStore.create_thread`), and its unguarded event emissions after the commit are the two emits; the two checks run there too, and their helper bodies in `ward_room/_helpers.py` catch `Exception` (`asyncio.CancelledError` propagates). No code or test changed.
**Status:** ready to build. **Owning issue:** #1895 (BF-1009). No commit or PR closes it; the orchestrator closes it after the merge.
**Base:** main after #1881 (BF-1008 batch A) merges. Drafted on main `3e286500`; re-verified on main `a787a618` (see Revised by). BF-1008 touches none of this contract's code files; only the tracker anchors P-T1 and P-T2 depend on it. **Number:** BF-1009 (issue title). No AD.
**Dependencies:** none beyond the base.
**Estimated tests:** 32 new tests (53 cases) in 1 new file, `tests/test_bf1009_records_history_alert.py`, and 3 new tests (6 cases) in `tests/test_bridge_alerts.py` (P-W3). Realigned with the move: 2 patch targets in `tests/test_bf957_records_git_signal.py`, 2 rows in `tests/test_bf892_spawn_env_guard.py`, 2 rows in `tests/fixtures/ad1346_effect_census.py`, 2 assertions in `tests/test_ad1346_admission_effect_census.py`, and 1 comment in `tests/test_ad1152_agentic_correlation.py`. 0 removed.
**Line endings:** every touched tracked file is `i/lf w/crlf` (`git ls-files --eol`), and the blocks below are LF, so match after normalising. All new text is ASCII. The one exception is P-T2's SEARCH, which carries the em dash of `## Era V — Civilization`; type it exactly as the file has it.
**Scope:** one candidate, four commits, one review per round (round 2 re-reviews the whole candidate: R1 changes the router's return value, a contract outside the new modules; round 3 re-reviews R2's delta: the router's lookup, its tests and the tracker sentences), one canonical gate run by the main session.

## 1. Problem

| Item | Evidence | Defect |
|---|---|---|
| Detection waits for someone to look | `doctor/checks/records_git_check.py:143-179`: the three readings run only inside `probos doctor`. `records_store.py:2003-2006`: the store logs each git failure once. | The live history stayed stopped from 2026-09-08 to 2026-11-28 with nothing telling anyone (#1760, comment of 2026-11-28). |
| No alert path | `bridge_alerts.py` has no records or git check (Absence Verified). The `check_*` methods run after a dream cycle (`dream_adapter.py:224-253`), by event (`runtime.py:2209`), or from Ward Room helpers. | No producer turns a stopped history into a Bridge alert. |
| The boot names no subsystem | `__main__.py:673-680` prints only "N notice(s) during boot". | The one boot warning about the lock was lost in a count. |
| The doctor holds the only copy of the readings | `records_git_check.py:42-136` | An alert would need a second copy, which the Captain forbade. |

## 2. Solution

- **S1, one reading.** BF-957's readings move unchanged to `src/probos/knowledge/records_git_reading.py`, together with the pre-conditions (`locate_records_repo`).
  - Each part carries `read`. A part that reports something it could not read stays WARN for the doctor, as before.
  - `RecordsGitReading.level` is the doctor's outcome. `alert_level` is the worst part that was read. `complete` says every part was read.
  - The doctor maps `level` to `CheckOutcome` and prints the same text as today.
- **S2, the alert.** `BridgeAlertService` gains two methods and two constants:
  - `check_records_history(reading)`, pure, like every other `check_*`;
  - `is_suppressed(key)`, AD-580's answer without recording a detection;
  - the keys `records_history:attention` (warn, ADVISORY) and `records_history:stopped` (fail, ALERT);
  - `RECORDS_OPERATOR_STEPS_URL` (#1760);
  - `_records_commit_date`, a module helper: a commit date the host cannot show is given as its raw timestamp, so the alert is still built.
- **S3, the watch.** `src/probos/records_history_watch.py` holds `RecordsHistoryWatch`. It reads in a thread, bounded at 40 s, at start and every 600 s. It keeps at most one raised key and delivers through `WardRoomRouter.deliver_bridge_alert` (section 3). It depends on two narrow protocols, `RecordsHistoryAlerts` and `BridgeAlertDelivery`, not on the concrete service. `ProbOSRuntime.start` starts it after finalization, and `shutdown` stops it.
- **S5, delivery is acceptance.** `deliver_bridge_alert` returns True only when the Ward Room thread was created (P-W1). A key counts as raised only then; a refused or raising delivery is logged once and asked again at the next recheck. After the post, a failed Captain notification or audit row is logged and the call still returns True, so a retry never posts twice. A `create_thread` that raises is looked up first (`list_threads`): it commits before its thread-created event and its checks, so a raise there can leave the thread stored, and a thread in the channel by the Captain's id with the posted title, created since the post began, counts as posted. Every other caller ignores the value (section 15).
- **S4, the boot line.** `_boot_runtime` prints `_records_history_boot_lines(runtime, verbose)` after the pool summary. That waits at most 5 s for the watch's first reading and never raises.
- **Nothing is repaired.** No path removes a lock, stages a file or commits (BF-957, decision 4).

Heavier designs rejected (one line each):
- A config field for the interval: a constant serves, and a field touches five config surfaces (§12).
- Starting the watch in `finalize_startup`: 13 tests run it on MagicMock runtimes and configs, and the loop would outlive them.
- Calling `check_records_history` on every recheck: through `_should_emit` that re-sends after each 300 s cooldown, and it keeps a resolved key suppressed while the condition lasts.
- Repairing `_should_emit`'s order of stamp and check in this BF: it changes every producer's behaviour; it is reported for its own BF.
- A recovery notice in the Ward Room, or a repeat reminder: not asked for (§16).
- A second router method that reports acceptance: two delivery paths to keep in step for a value no caller reads today.
- The watch posting to the Ward Room itself: a reach past the router, and the notification and audit row written twice over.
- Re-delivering the first built alert on a retry: the retry would carry the old reading's lines (the ring-log cost of rebuilding is in §16).
- Guarding the tail of `ThreadManager.create_thread` after its commit: the root, but it changes the error behaviour of 34 calls of `WardRoomService.create_thread` in 21 files (35 references in 22 files with its delegation at `ward_room/service.py:429`; the other two `.create_thread(` lines, `threads/agent_group_chat.py:220` and `routers/threads.py:255`, call the synchronous `ChatThreadStore.create_thread`); it goes to the BF-1009 wave's follow-up issue (§16).
- Returning True for every exception of `create_thread`: a failure before the commit would count as posted, and the alert would never reach the Ward Room.

## 3. Behaviour oracle (one recheck)

`R` is the watch's raised key. `K` is `RECORDS_HISTORY_KEYS[alert_level]`. The service is `BridgeAlertService`.

| Reading | Condition | Action | `R` after |
|---|---|---|---|
| skip (disabled, auto_commit off, absent, not a directory, not a repository) | any | none; `last_reading` None, `read_failed` False | unchanged |
| exception or over 40 s | any | WARNING once until a reading succeeds; `last_reading` None, `read_failed` True | unchanged |
| `alert_level == ok`, not `complete` | any | none | unchanged |
| `alert_level == ok`, `complete` | `R` set | `resolve_alert(R)` | None |
| warn or fail | `K == R` | none (stays raised) | `R` |
| warn, not `complete` | `R` is the fail key | none: a part not read is no evidence of recovery, so an incomplete reading never lowers the level | `R` |
| warn or fail | `K != R`, `is_suppressed(K)` | if `R` set, `resolve_alert(R)` first | None |
| warn or fail | `K != R`, not suppressed | if `R` set, `resolve_alert(R)`; then `check_records_history` -> deliver each alert | `K` when the delivery returned True (the thread was posted, or `create_thread` raised after storing it); None when it returned False or raised (WARNING once until a delivery is accepted; asked again at the next recheck), or when nothing was built |

The first reading is signalled to `wait_first_reading` as soon as it is stored (or has failed), before any delivery is awaited, so the boot shows it while its alert is still on its way.

AD-580 consequences:
- A muted key never raises. A dismissed key raises after the dismissal expires.
- A key the Captain resolves while it is raised stays quiet while the level holds.
- A recurrence after an automatic resolution raises again once `resolve_clean_period` (3600 s by default) has passed since its previous raise.

## 4. Operation order and commits

Apply the pairs in this order. After each commit's pairs: `ast.parse` every changed `.py`, run that commit's focused checks (§8), then commit with explicit paths. Never `git add -A`. Every body ends with the line `Refs #1895.`

1. This contract. Subject: `Build prompt for the Ship's Records history alert`. Path: `prompts/bf-1009-records-history-alert.md`.
2. S1: the reading module (CREATE), P-D1 to P-D3, P-K1, P-C1 to P-C7. Subject: `Ship's Records git readings move to one module that probos doctor and the history watch share`. Paths:
   - `src/probos/knowledge/records_git_reading.py`
   - `src/probos/doctor/checks/records_git_check.py`
   - `src/probos/config_models/knowledge.py`
   - `tests/test_bf957_records_git_signal.py`
   - `tests/test_bf892_spawn_env_guard.py`
   - `tests/fixtures/ad1346_effect_census.py`
   - `tests/test_ad1346_admission_effect_census.py`
3. S2 to S5: P-B1 to P-B3, P-W1 to P-W3, the watch module (CREATE), P-R1 to P-R4, P-S1, P-M0 to P-M2, P-C8, the test file (CREATE). Subject: `A stalled Ship's Records history raises one Bridge alert, names itself in the boot summary and clears itself`. Paths:
   - `src/probos/bridge_alerts.py`
   - `src/probos/ward_room_router.py`
   - `src/probos/records_history_watch.py`
   - `src/probos/runtime.py`
   - `src/probos/startup/shutdown.py`
   - `src/probos/__main__.py`
   - `tests/test_ad1152_agentic_correlation.py`
   - `tests/test_bridge_alerts.py`
   - `tests/test_bf1009_records_history_alert.py`
4. Trackers: P-T1, P-T2 and the ledger. Subject: `Trackers: the Ship's Records history alert`. Paths:
   - `PROGRESS.md`
   - `DECISIONS.md`
   - `docs/development/ad-ledger-snapshot.json`
   - `docs/development/open-ads-report.md`

Ledger: run `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py` after P-T1 and P-T2, then the same command with `--check`. After a merge of the base, regenerate rather than resolve by hand. The BF-1009 tracker text must not contain the words open, closed, shipped, staged or landed: the ledger matches them without regard to case (`scripts/gen_ad_ledger.py:130-131`).

## 5. Builder: may and may not

- **May:**
  - apply the pairs and create the three files;
  - run the focused checks of §8 under `d:/ProbOS/.venv`;
  - run `git diff --check`, `git diff --stat` and the ledger generator.
- **May not:**
  - read, list or write anything under `%LOCALAPPDATA%\ProbOS\data` (the live vessel runs there), or run `probos doctor` or `probos` against the default data directory;
  - start a runtime without `data_dir=tmp_path`;
  - add a config field, a dependency or an AD or BF number;
  - change `_should_emit`, `_is_suppressed`, `resolve_alert`, `dismiss_alert` or `mute_alert`;
  - change any assertion of `tests/test_bf957_records_git_signal.py` other than P-C1 and P-C2;
  - run the broad gate, push, or edit GitHub.
- **Hard stop (report to the Architect):**
  - a SEARCH that does not match after normalising;
  - any path, command or test that would touch live data;
  - a doctor result that differs from today's: any test of `tests/test_bf957_records_git_signal.py` or `tests/test_ad801_doctor.py` red;
  - a test that needs the network;
  - census counts other than System 20, OutsideRuntime 5 and 40 launches;
  - `scripts/check_architecture_principles.py --check` or `gen_ad_ledger.py --check` failing.

## 6. Implementation

### Section 1: the reading (commit 2)

CREATE: src/probos/knowledge/records_git_reading.py
```
"""BF-1009: one reading of Ship's Records' git history, for ``probos doctor`` and the Bridge alert.

BF-957 wrote these readings in the doctor's ``records_git`` check. BF-1009 moved them here, unchanged, so that the
check and the records-history watch (``probos.records_history_watch``) read the same repository the same way, and
neither keeps a second copy. Three readings:

- an ``index.lock`` at least ``records.git_lock_stale_minutes`` old (fail: every git add and commit fails while it
  remains);
- more uncommitted paths than ``records.git_uncommitted_warn_paths`` (warn);
- a last commit at least ``records.git_last_commit_warn_hours`` old while uncommitted paths exist (warn).

Each part also says whether it was read. A part that reports something it could not read (the lock's ``stat``, git
missing, a git command that failed or timed out, no last commit) is a warn for the doctor, as before; the watch
neither raises nor resolves an alert on it (``RecordsGitReading.alert_level`` and ``complete``).

The reading writes nothing and takes no lock. The lock is read with ``stat``, and both git commands run with
``GIT_OPTIONAL_LOCKS=0``, so ``git status`` does not refresh the index, and with ``HARDENED_GIT_CONFIG_ARGS``
(BF-904a), so no repository hook or fsmonitor runs: optional locks do not stop a configured fsmonitor, which may
write. It removes nothing either: removing a lock stays the operator's decision once no git process uses the
repository (BF-957, decision 4).

Every function here blocks (``stat`` calls and up to two git commands of at most ``GIT_READ_TIMEOUT_S`` each), so a
caller on the event loop runs it in a thread.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from probos.config import resolve_records_repo_path
from probos.execution.command_env import HARDENED_GIT_CONFIG_ARGS, trusted_command_env

#: Seconds each read-only git command may take. Stopping one holds no lock: optional locks are off.
GIT_READ_TIMEOUT_S = 15.0

#: A part's level. The doctor maps each to the ``CheckOutcome`` of the same value.
LEVEL_OK = "ok"
LEVEL_WARN = "warn"
LEVEL_FAIL = "fail"
_RANK = {LEVEL_OK: 0, LEVEL_WARN: 1, LEVEL_FAIL: 2}
HEADLINE = {
    LEVEL_OK: "Ship's Records git: history is being kept",
    LEVEL_WARN: "Ship's Records git: needs attention",
    LEVEL_FAIL: "Ship's Records git: history has stopped",
}

#: Why a repository is not read (``RecordsRepoLocation.skip``). The doctor reports each in its own words; the watch
#: reads nothing and raises nothing for any of them.
SKIP_DISABLED = "disabled"
SKIP_NO_AUTO_COMMIT = "auto_commit_off"
SKIP_ABSENT = "absent"
SKIP_NOT_A_DIRECTORY = "not_a_directory"
SKIP_NOT_A_REPOSITORY = "not_a_repository"


@dataclass(frozen=True)
class RecordsRepoLocation:
    """Where Ship's Records keeps its history, and why it is not read (``skip`` empty: it is read)."""

    repo: Path
    skip: str = ""


@dataclass(frozen=True)
class RecordsGitPart:
    """One line of a reading: its level, the doctor's line, its remediation (may be empty), and whether it was read."""

    level: str
    line: str
    remediation: str = ""
    read: bool = True


@dataclass(frozen=True)
class RecordsGitReading:
    """The readings of one repository, as raw numbers and as the doctor's parts, in the doctor's order."""

    repo: Path
    parts: tuple[RecordsGitPart, ...]
    lock_age_min: float | None = None  # None: no lock, or its stat failed
    pending: int | None = None  # uncommitted paths; None: git status was not read
    last_commit_at: int | None = None  # the last commit's %ct, in seconds since the epoch; None: not read
    last_commit_age_h: float | None = None

    @property
    def level(self) -> str:
        """The worst part: the doctor's outcome."""
        return max((part.level for part in self.parts), key=_RANK.__getitem__)

    @property
    def alert_level(self) -> str:
        """The worst part that was read: the level the watch alerts on. A part not read raises nothing."""
        return max((part.level for part in self.parts if part.read), key=_RANK.__getitem__, default=LEVEL_OK)

    @property
    def complete(self) -> bool:
        """True when every part was read, which resolving an alert needs."""
        return all(part.read for part in self.parts)

    @property
    def message(self) -> str:
        """The doctor's message."""
        return f"{HEADLINE[self.level]} ({self.repo})"

    @property
    def alert_headline(self) -> str:
        """The headline of the alert level."""
        return HEADLINE[self.alert_level]

    @property
    def alert_message(self) -> str:
        """The headline of the alert level, with the repository."""
        return f"{self.alert_headline} ({self.repo})"

    @property
    def remediation(self) -> str:
        """The doctor's remediation: every part's, in order."""
        return " ".join(part.remediation for part in self.parts if part.remediation)

    @property
    def detail(self) -> str:
        """The doctor's detail: one line per part."""
        return "\n".join(part.line for part in self.parts)


def locate_records_repo(records: Any, data_dir: Path) -> RecordsRepoLocation:
    """Where the history is and whether it can be read, in the doctor's order of pre-conditions.

    Records disabled, auto_commit off, no entry at the path yet, an entry that is not a directory, or a directory
    with no ``.git`` directory: each is a ``skip``. An ``OSError`` other than a missing entry propagates.
    """
    repo = resolve_records_repo_path(records, data_dir)
    if not records.enabled:
        return RecordsRepoLocation(repo, SKIP_DISABLED)
    if not records.auto_commit:
        return RecordsRepoLocation(repo, SKIP_NO_AUTO_COMMIT)
    try:
        repo.lstat()  # BF-957 A4: an entry exists even when it is a link whose target is missing
    except FileNotFoundError:
        return RecordsRepoLocation(repo, SKIP_ABSENT)
    if not repo.is_dir():
        return RecordsRepoLocation(repo, SKIP_NOT_A_DIRECTORY)
    if not (repo / ".git").is_dir():
        return RecordsRepoLocation(repo, SKIP_NOT_A_REPOSITORY)
    return RecordsRepoLocation(repo)


def read_records_git(repo: Path, records: Any) -> RecordsGitReading:
    """The three readings of ``repo``, whose ``.git`` directory ``locate_records_repo`` found."""
    git_dir = repo / ".git"
    lock, lock_age_min = _lock_part(repo, git_dir, records)
    git_parts, pending, committed, age_h = _git_parts(repo, records)
    return RecordsGitReading(
        repo=repo,
        parts=(lock, *git_parts),
        lock_age_min=lock_age_min,
        pending=pending,
        last_commit_at=committed,
        last_commit_age_h=age_h,
    )


def _git_read_sync(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """One read-only git command in ``repo``: optional locks off, and no repository hook or fsmonitor runs."""
    return subprocess.run(
        ["git", *HARDENED_GIT_CONFIG_ARGS, "-C", str(repo), *args],  # BF-957 A3: optional locks do not stop an fsmonitor
        env={**trusted_command_env(), "GIT_OPTIONAL_LOCKS": "0"},
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=GIT_READ_TIMEOUT_S,
    )


def _first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:200]
    return "(no output)"


def _lock_part(repo: Path, git_dir: Path, records: Any) -> tuple[RecordsGitPart, float | None]:
    lock = git_dir / "index.lock"
    try:
        modified = lock.stat().st_mtime
    except FileNotFoundError:
        return RecordsGitPart(LEVEL_OK, "index.lock: none"), None
    except OSError as exc:
        return RecordsGitPart(LEVEL_WARN, f"index.lock: could not be read ({type(exc).__name__})", read=False), None
    age_min = max(0.0, (time.time() - modified) / 60.0)
    if age_min >= records.git_lock_stale_minutes:
        return (
            RecordsGitPart(
                LEVEL_FAIL,
                f"index.lock: present for {age_min:.0f} min (threshold {records.git_lock_stale_minutes:g} min); "
                "every git add and commit of Ship's Records fails while it remains",
                f"A git process that ended without cleaning up leaves {lock}. With the vessel stopped and no git "
                f"process using {repo}, back up {git_dir}; removing the lock file and committing the pending records "
                "are then the operator's decision. ProbOS does not remove it.",
            ),
            age_min,
        )
    return (
        RecordsGitPart(
            LEVEL_OK,
            f"index.lock: present for {age_min:.0f} min, under the {records.git_lock_stale_minutes:g} min threshold "
            "(a git command may be running)",
        ),
        age_min,
    )


def _git_parts(repo: Path, records: Any) -> tuple[list[RecordsGitPart], int | None, int | None, float | None]:
    """The uncommitted and last-commit parts, with the pending count, the last commit's %ct and its age in hours."""
    if shutil.which("git") is None:
        return (
            [RecordsGitPart(LEVEL_WARN, "git: not found on PATH; uncommitted paths and the last commit were not read", read=False)],
            None,
            None,
            None,
        )
    try:
        status = _git_read_sync(repo, "status", "--porcelain", "--untracked-files=all", "--no-renames", "-z")
        last = _git_read_sync(repo, "log", "-1", "--format=%ct")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [RecordsGitPart(LEVEL_WARN, f"git: could not read the repository ({type(exc).__name__})", read=False)], None, None, None
    if status.returncode != 0:
        return (
            [RecordsGitPart(LEVEL_WARN, f"git status failed (exit {status.returncode}): {_first_line(status.stderr)}", read=False)],
            None,
            None,
            None,
        )
    parts: list[RecordsGitPart] = []
    pending = sum(1 for entry in status.stdout.split("\0") if entry)
    if pending > records.git_uncommitted_warn_paths:
        parts.append(RecordsGitPart(
            LEVEL_WARN,
            f"uncommitted: {pending} path(s), over the bound of {records.git_uncommitted_warn_paths}",
            "Uncommitted records are not in the records history. The vessel's log names each git failure "
            "('Ship's Records: git ...').",
        ))
    else:
        parts.append(RecordsGitPart(LEVEL_OK, f"uncommitted: {pending} path(s)"))
    try:
        committed = int(last.stdout.strip()) if last.returncode == 0 else None
    except ValueError:
        committed = None
    if committed is None:
        parts.append(RecordsGitPart(
            LEVEL_WARN, f"last commit: not read (exit {last.returncode}: {_first_line(last.stderr)})", read=False
        ))
        return parts, pending, None, None
    age_h = max(0.0, (time.time() - committed) / 3600.0)
    if pending and age_h >= records.git_last_commit_warn_hours:
        parts.append(RecordsGitPart(
            LEVEL_WARN,
            f"last commit: {age_h:.1f} h ago with {pending} uncommitted path(s) "
            f"(threshold {records.git_last_commit_warn_hours:g} h)",
        ))
    else:
        parts.append(RecordsGitPart(LEVEL_OK, f"last commit: {age_h:.1f} h ago"))
    return parts, pending, committed, age_h
```

**P-D1** (`src/probos/doctor/checks/records_git_check.py`, the docstring's last paragraph)

SEARCH:
```
The check writes nothing and takes no lock. The lock is read with ``stat``, and both git commands run with
``GIT_OPTIONAL_LOCKS=0``, so ``git status`` does not refresh the index, and with ``HARDENED_GIT_CONFIG_ARGS``
(BF-904a), so no repository hook or fsmonitor runs: optional locks do not stop a configured fsmonitor, which may
write. It removes nothing either: removing a lock stays the operator's decision once no git process uses the
repository.
"""
```
REPLACE:
```
BF-1009: the readings, their lines and the repository's pre-conditions live in
``probos.knowledge.records_git_reading``, which the records-history watch (``probos.records_history_watch``) reads
too, so the Bridge alert and this check report one repository the same way. This check keeps its own result for
each pre-condition, and its output is unchanged. Like the reading, it writes nothing, takes no lock and removes
nothing: removing a lock stays the operator's decision once no git process uses the repository.
"""
```

**P-D2** (same file, `:17-136`: the imports, constants and the four reading functions give way to the shared module)

SEARCH:
```
import asyncio
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from probos.config import resolve_records_repo_path
from probos.doctor.protocol import CheckOutcome, CheckResult, DoctorContext
from probos.doctor.registry import register_check
from probos.execution.command_env import HARDENED_GIT_CONFIG_ARGS, trusted_command_env

#: Seconds each read-only git command may take. Stopping one holds no lock: optional locks are off.
_GIT_READ_TIMEOUT_S = 15.0
_RANK = {CheckOutcome.OK: 0, CheckOutcome.WARN: 1, CheckOutcome.FAIL: 2}
_HEADLINE = {
    CheckOutcome.OK: "Ship's Records git: history is being kept",
    CheckOutcome.WARN: "Ship's Records git: needs attention",
    CheckOutcome.FAIL: "Ship's Records git: history has stopped",
}

_Part = tuple[CheckOutcome, str, str]  # (outcome, detail line, remediation)


def _git_read_sync(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """One read-only git command in ``repo``: optional locks off, and no repository hook or fsmonitor runs."""
    return subprocess.run(
        ["git", *HARDENED_GIT_CONFIG_ARGS, "-C", str(repo), *args],  # BF-957 A3: optional locks do not stop an fsmonitor
        env={**trusted_command_env(), "GIT_OPTIONAL_LOCKS": "0"},
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=_GIT_READ_TIMEOUT_S,
    )


def _first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:200]
    return "(no output)"


def _lock_part(repo: Path, git_dir: Path, records: Any) -> _Part:
    lock = git_dir / "index.lock"
    try:
        modified = lock.stat().st_mtime
    except FileNotFoundError:
        return CheckOutcome.OK, "index.lock: none", ""
    except OSError as exc:
        return CheckOutcome.WARN, f"index.lock: could not be read ({type(exc).__name__})", ""
    age_min = max(0.0, (time.time() - modified) / 60.0)
    if age_min >= records.git_lock_stale_minutes:
        return (
            CheckOutcome.FAIL,
            f"index.lock: present for {age_min:.0f} min (threshold {records.git_lock_stale_minutes:g} min); "
            "every git add and commit of Ship's Records fails while it remains",
            f"A git process that ended without cleaning up leaves {lock}. With the vessel stopped and no git "
            f"process using {repo}, back up {git_dir}; removing the lock file and committing the pending records "
            "are then the operator's decision. ProbOS does not remove it.",
        )
    return (
        CheckOutcome.OK,
        f"index.lock: present for {age_min:.0f} min, under the {records.git_lock_stale_minutes:g} min threshold "
        "(a git command may be running)",
        "",
    )


def _git_parts(repo: Path, records: Any) -> list[_Part]:
    if shutil.which("git") is None:
        return [(CheckOutcome.WARN, "git: not found on PATH; uncommitted paths and the last commit were not read", "")]
    try:
        status = _git_read_sync(repo, "status", "--porcelain", "--untracked-files=all", "--no-renames", "-z")
        last = _git_read_sync(repo, "log", "-1", "--format=%ct")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [(CheckOutcome.WARN, f"git: could not read the repository ({type(exc).__name__})", "")]
    if status.returncode != 0:
        return [(CheckOutcome.WARN, f"git status failed (exit {status.returncode}): {_first_line(status.stderr)}", "")]
    parts: list[_Part] = []
    pending = sum(1 for entry in status.stdout.split("\0") if entry)
    if pending > records.git_uncommitted_warn_paths:
        parts.append((
            CheckOutcome.WARN,
            f"uncommitted: {pending} path(s), over the bound of {records.git_uncommitted_warn_paths}",
            "Uncommitted records are not in the records history. The vessel's log names each git failure "
            "('Ship's Records: git ...').",
        ))
    else:
        parts.append((CheckOutcome.OK, f"uncommitted: {pending} path(s)", ""))
    try:
        committed = int(last.stdout.strip()) if last.returncode == 0 else None
    except ValueError:
        committed = None
    if committed is None:
        parts.append((CheckOutcome.WARN, f"last commit: not read (exit {last.returncode}: {_first_line(last.stderr)})", ""))
        return parts
    age_h = max(0.0, (time.time() - committed) / 3600.0)
    if pending and age_h >= records.git_last_commit_warn_hours:
        parts.append((
            CheckOutcome.WARN,
            f"last commit: {age_h:.1f} h ago with {pending} uncommitted path(s) "
            f"(threshold {records.git_last_commit_warn_hours:g} h)",
            "",
        ))
    else:
        parts.append((CheckOutcome.OK, f"last commit: {age_h:.1f} h ago", ""))
    return parts


def _inspect(repo: Path, git_dir: Path, records: Any) -> CheckResult:
    parts = [_lock_part(repo, git_dir, records), *_git_parts(repo, records)]
    worst = max((outcome for outcome, _, _ in parts), key=_RANK.__getitem__)
    return CheckResult(
        outcome=worst,
        message=f"{_HEADLINE[worst]} ({repo})",
        remediation=" ".join(text for _, _, text in parts if text),
        detail="\n".join(line for _, line, _ in parts),
    )
```
REPLACE:
```
import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from probos.doctor.protocol import CheckOutcome, CheckResult, DoctorContext
from probos.doctor.registry import register_check
from probos.knowledge.records_git_reading import (
    SKIP_ABSENT,
    SKIP_DISABLED,
    SKIP_NO_AUTO_COMMIT,
    SKIP_NOT_A_DIRECTORY,
    SKIP_NOT_A_REPOSITORY,
    locate_records_repo,
    read_records_git,
)


def _inspect(repo: Path, records: Any) -> CheckResult:
    reading = read_records_git(repo, records)
    return CheckResult(
        outcome=CheckOutcome(reading.level),
        message=reading.message,
        remediation=reading.remediation,
        detail=reading.detail,
    )
```

**P-D3** (same file, the pre-conditions of `run`)

SEARCH:
```
        if not records.enabled:
            return CheckResult(outcome=CheckOutcome.OK, message="Ship's Records git: records are disabled in config")
        if not records.auto_commit:
            return CheckResult(
                outcome=CheckOutcome.OK,
                message="Ship's Records git: auto_commit is off, so ProbOS keeps no records history to check",
            )
        repo = resolve_records_repo_path(records, ctx.data_dir)
        try:
            repo.lstat()  # BF-957 A4: an entry exists even when it is a link whose target is missing
        except FileNotFoundError:
            return CheckResult(
                outcome=CheckOutcome.OK,
                message=f"Ship's Records git: {repo} does not exist yet; it is created when the vessel starts",
            )
        if not repo.is_dir():
            return CheckResult(
                outcome=CheckOutcome.FAIL,
                message=f"Ship's Records git: {repo} exists and is not a directory, so Ship's Records cannot start",
                remediation="records.repo_path must name a directory, or a path that does not exist yet, which "
                "ProbOS creates when the vessel starts.",
            )
        git_dir = repo / ".git"
        if not git_dir.is_dir():
            return CheckResult(
                outcome=CheckOutcome.WARN,
                message=f"Ship's Records git: {repo} is not a git repository, so records have no history",
                remediation="Ship's Records initialises the repository when the vessel starts.",
            )
        return await asyncio.to_thread(_inspect, repo, git_dir, records)
```
REPLACE:
```
        where = locate_records_repo(records, ctx.data_dir)  # BF-1009: the pre-conditions the watch applies too
        repo = where.repo
        if where.skip == SKIP_DISABLED:
            return CheckResult(outcome=CheckOutcome.OK, message="Ship's Records git: records are disabled in config")
        if where.skip == SKIP_NO_AUTO_COMMIT:
            return CheckResult(
                outcome=CheckOutcome.OK,
                message="Ship's Records git: auto_commit is off, so ProbOS keeps no records history to check",
            )
        if where.skip == SKIP_ABSENT:
            return CheckResult(
                outcome=CheckOutcome.OK,
                message=f"Ship's Records git: {repo} does not exist yet; it is created when the vessel starts",
            )
        if where.skip == SKIP_NOT_A_DIRECTORY:
            return CheckResult(
                outcome=CheckOutcome.FAIL,
                message=f"Ship's Records git: {repo} exists and is not a directory, so Ship's Records cannot start",
                remediation="records.repo_path must name a directory, or a path that does not exist yet, which "
                "ProbOS creates when the vessel starts.",
            )
        if where.skip == SKIP_NOT_A_REPOSITORY:
            return CheckResult(
                outcome=CheckOutcome.WARN,
                message=f"Ship's Records git: {repo} is not a git repository, so records have no history",
                remediation="Ship's Records initialises the repository when the vessel starts.",
            )
        return await asyncio.to_thread(_inspect, repo, records)
```

**P-K1** (`src/probos/config_models/knowledge.py`)

SEARCH:
```
    semantic_index_enabled: bool = False
    # BF-957: probos doctor's records_git check reads these; the store's behaviour does not depend on them.
```
REPLACE:
```
    semantic_index_enabled: bool = False
    # BF-957: probos doctor's records_git check reads these; the store's behaviour does not depend on them.
    # BF-1009: the records-history watch reads them too, through probos.knowledge.records_git_reading.
```

**P-C1** (`tests/test_bf957_records_git_signal.py:657`)

SEARCH:
```
    monkeypatch.setattr("probos.doctor.checks.records_git_check.shutil.which", lambda name: None)
```
REPLACE:
```
    monkeypatch.setattr("probos.knowledge.records_git_reading.shutil.which", lambda name: None)  # BF-1009: the reads moved
```

**P-C2** (same file, `:677`)

SEARCH:
```
    monkeypatch.setattr("probos.doctor.checks.records_git_check.subprocess.run", spy)
```
REPLACE:
```
    monkeypatch.setattr("probos.knowledge.records_git_reading.subprocess.run", spy)  # BF-1009: the reads moved
```

**P-C3** (`tests/test_bf892_spawn_env_guard.py`, the doctor row goes)

SEARCH:
```
    ("src/probos/credential_store.py", "CredentialStore._resolve"): (1, "credential helper (gh auth token)"),
    ("src/probos/doctor/checks/records_git_check.py", "_git_read_sync"): (1, "git status/log on the records repo, GIT_OPTIONAL_LOCKS=0 (BF-957)"),
    ("src/probos/doctor/checks/sandbox_check.py", "_docker_info_sync"): (1, "docker info: DOCKER_HOST"),
```
REPLACE:
```
    ("src/probos/credential_store.py", "CredentialStore._resolve"): (1, "credential helper (gh auth token)"),
    ("src/probos/doctor/checks/sandbox_check.py", "_docker_info_sync"): (1, "docker info: DOCKER_HOST"),
```

**P-C4** (same file, the reading's row comes)

SEARCH:
```
    ("src/probos/integrations/mcp_bridge/transport.py", "StdioTransport.start"): (1, "operator-approved MCP server (follow-up: narrow)"),
    ("src/probos/knowledge/records_store.py", "RecordsStore._git_sync"): (1, "git on the records repo"),
```
REPLACE:
```
    ("src/probos/integrations/mcp_bridge/transport.py", "StdioTransport.start"): (1, "operator-approved MCP server (follow-up: narrow)"),
    ("src/probos/knowledge/records_git_reading.py", "_git_read_sync"): (1, "git status/log on the records repo, GIT_OPTIONAL_LOCKS=0 (BF-957; moved by BF-1009)"),
    ("src/probos/knowledge/records_store.py", "RecordsStore._git_sync"): (1, "git on the records repo"),
```

**P-C5** (`tests/fixtures/ad1346_effect_census.py`, the OutsideRuntime row goes)

SEARCH:
```
    ("src/probos/__main__.py", "_cmd_reset"): (2, OutsideRuntime("git add and commit during probos reset")),
    ("src/probos/doctor/checks/records_git_check.py", "_git_read_sync"): (1, OutsideRuntime("git status/log for probos doctor's records_git check")),
    ("src/probos/doctor/checks/sandbox_check.py", "_docker_info_sync"): (1, OutsideRuntime("docker info for probos doctor")),
```
REPLACE:
```
    ("src/probos/__main__.py", "_cmd_reset"): (2, OutsideRuntime("git add and commit during probos reset")),
    ("src/probos/doctor/checks/sandbox_check.py", "_docker_info_sync"): (1, OutsideRuntime("docker info for probos doctor")),
```

**P-C6** (same file, the System row comes)

SEARCH:
```
    ("src/probos/integrations/mcp_bridge/transport.py", "StdioTransport.start"): (1, System(SHIP, "an operator-approved MCP server")),
    ("src/probos/knowledge/records_store.py", "RecordsStore._git_sync"): (1, System(SHIP, "git on the records repo")),
```
REPLACE:
```
    ("src/probos/integrations/mcp_bridge/transport.py", "StdioTransport.start"): (1, System(SHIP, "an operator-approved MCP server")),
    ("src/probos/knowledge/records_git_reading.py", "_git_read_sync"): (1, System(SHIP, "read-only git status/log on the records repo, for probos doctor and the records-history watch (BF-1009)")),
    ("src/probos/knowledge/records_store.py", "RecordsStore._git_sync"): (1, System(SHIP, "git on the records repo")),
```

**P-C7** (`tests/test_ad1346_admission_effect_census.py:220-223`)

SEARCH:
```
    assert by_kind == {Sink: 12, System: 19, OutsideRuntime: 6, Pending: 0, Unreached: 3}, by_kind  # AD-1346 M3e2b; BF-957: records_git +1
    assert sum(type(cover) is Sink for _count, cover in SUBPROCESS_SITES.values()) == 8
    assert [site for site, (_count, cover) in SUBPROCESS_SITES.items() if type(cover) is Pending] == []  # AD-1346 M3e2b: D160's zero
    assert sum(found.values()) == 40  # BF-957: + doctor records_git_check._git_read_sync
```
REPLACE:
```
    assert by_kind == {Sink: 12, System: 20, OutsideRuntime: 5, Pending: 0, Unreached: 3}, by_kind  # AD-1346 M3e2b; BF-957: records_git +1; BF-1009: it moved into the runtime
    assert sum(type(cover) is Sink for _count, cover in SUBPROCESS_SITES.values()) == 8
    assert [site for site, (_count, cover) in SUBPROCESS_SITES.items() if type(cover) is Pending] == []  # AD-1346 M3e2b: D160's zero
    assert sum(found.values()) == 40  # BF-957: + records_git _git_read_sync (BF-1009: now in knowledge.records_git_reading)
```

### Section 2: the alert (commit 3)

**P-B1** (`src/probos/bridge_alerts.py`, the imports, the constants and the commit-date helper)

SEARCH:
```
from typing import Any, Callable

logger = logging.getLogger(__name__)

# AD-1270 (#1324): what of an event's payload a Night Orders alert may carry.
_NIGHT_ORDERS_SUBJECT_MAX = 64
_NIGHT_ORDERS_DETAIL_MAX = 500
```
REPLACE:
```
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from probos.knowledge.records_git_reading import RecordsGitReading

logger = logging.getLogger(__name__)

# AD-1270 (#1324): what of an event's payload a Night Orders alert may carry.
_NIGHT_ORDERS_SUBJECT_MAX = 64
_NIGHT_ORDERS_DETAIL_MAX = 500

# BF-1009 (#1895): the Ship's Records history alert. One key per level of probos.knowledge.records_git_reading
# ("warn", "fail"), so a worse reading raises again and each level is muted on its own.
RECORDS_HISTORY_KEYS: dict[str, str] = {"warn": "records_history:attention", "fail": "records_history:stopped"}
#: Where the operator's steps for a stopped records history are written (BF-957's issue).
RECORDS_OPERATOR_STEPS_URL = "https://github.com/seangalliher/ProbOS/issues/1760"


def _records_commit_date(timestamp: int | None) -> str:
    """BF-1009: the last commit's date for the records-history alert; never raises.

    A timestamp the host cannot show (win32's ``gmtime`` raises ``OSError`` past the year 3000; other hosts overflow)
    is given as its number, so the alert is still built.
    """
    if timestamp is None:
        return "not read"
    try:
        return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(timestamp))
    except (OverflowError, OSError, ValueError):
        return f"timestamp {timestamp}, not a date this host can show"
```

**P-B2** (same file, `is_suppressed` after `unmute_alert`)

SEARCH:
```
        self._muted.discard(dedup_key)
        logger.info("Alert unmuted: %s", dedup_key)
```
REPLACE:
```
        self._muted.discard(dedup_key)
        logger.info("Alert unmuted: %s", dedup_key)

    def is_suppressed(self, dedup_key: str) -> bool:
        """BF-1009: whether AD-580 suppresses ``dedup_key`` now, without recording a detection.

        Muted, dismissed, or resolved within the clean period. ``_should_emit`` records a detection before it
        checks, so a producer that asks it on every recheck of a lasting condition keeps a resolved key suppressed
        for as long as the condition lasts. A producer that keeps its own state (``RecordsHistoryWatch``) asks this
        first and calls its ``check_*`` only when the key would fire.
        """
        return self._is_suppressed(dedup_key)
```

**P-B3** (same file, `check_records_history` before `get_recent_alerts`)

SEARCH:
```
        self._record(a)
        return [a]

    def get_recent_alerts(self, limit: int = 50) -> list[BridgeAlert]:
```
REPLACE:
```
        self._record(a)
        return [a]

    def check_records_history(self, reading: RecordsGitReading) -> list[BridgeAlert]:
        """BF-1009: a Ship's Records history reading over a threshold, as one alert. No I/O.

        ``reading`` is the one ``probos doctor`` reports (``probos.knowledge.records_git_reading``), so the alert
        carries the doctor's lines. A stale lock (``fail``) is an ALERT and a warn reading an ADVISORY; a part that
        could not be read raises nothing (``alert_level``). ``RecordsHistoryWatch`` asks once per level, after
        ``is_suppressed``, and resolves the key itself (AD-580) when the readings are back under their thresholds.
        """
        level = reading.alert_level
        key = RECORDS_HISTORY_KEYS.get(level)
        if key is None or not self._should_emit(key):
            return []
        committed = _records_commit_date(reading.last_commit_at)
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ALERT if level == "fail" else AlertSeverity.ADVISORY,
            source="records_history_watch",
            alert_type=key.replace(":", "_"),
            title=reading.alert_headline,
            detail="\n".join((
                f"Repository: {reading.repo}",
                reading.detail,
                f"Last commit date: {committed}",
                f"What to do: {reading.remediation or 'run probos doctor for the readings.'}",
                f"Operator steps: {RECORDS_OPERATOR_STEPS_URL}. ProbOS removes no lock and commits no backlog.",
            )),
            department="engineering",
            dedup_key=key,
        )
        self._record(a)
        return [a]

    def get_recent_alerts(self, limit: int = 50) -> list[BridgeAlert]:
```

**P-W1** (`src/probos/ward_room_router.py`, `deliver_bridge_alert` returns whether it posted)

SEARCH:
```
    async def deliver_bridge_alert(self, alert: Any) -> None:
        """Post a Bridge Alert to the Ward Room and optionally notify the Captain."""
        from probos.bridge_alerts import AlertSeverity

        if not self._ward_room:
            return

        # Determine target channel
        if alert.severity == AlertSeverity.INFO and alert.department:
            channel = await self._ward_room.get_channel_by_department(alert.department)
        else:
            channel = await self._ward_room.get_channel_by_type("ship")

        if not channel:
            logger.warning("Bridge alert: no suitable channel for %s", alert.alert_type)
            return

        # Post as Ship's Computer
        try:
            await self._ward_room.create_thread(
                channel_id=channel.id,
                author_id="captain",
                title=f"[{alert.severity.value.upper()}] {alert.title}",
                body=alert.detail,
                author_callsign="Ship's Computer",
                thread_mode="inform",
            )
        except Exception as e:
            logger.warning("Bridge alert WR post failed: %s", e)
            return

        # Captain notification for advisory/alert severity
        if alert.severity in (AlertSeverity.ADVISORY, AlertSeverity.ALERT):
            if self._notify_fn:
                notif_type = "action_required" if alert.severity == AlertSeverity.ALERT else "info"
                self._notify_fn(
                    agent_id=alert.related_agent_id or "system",
                    title=alert.title,
                    detail=alert.detail,
                    notification_type=notif_type,
                )

        await self._event_log.log(
            category="bridge_alert",
            event=alert.alert_type,
            detail=f"severity={alert.severity.value} {alert.title}",
        )
```
REPLACE:
```
    async def deliver_bridge_alert(self, alert: Any) -> bool:
        """Post a Bridge Alert to the Ward Room and optionally notify the Captain.

        BF-1009: returns True when the Ward Room thread was created and False when it was not (no Ward Room, no
        suitable channel, or a failed post, each logged). A failed Captain notification or audit row after the post
        is logged and the call still returns True, so a caller that asks again on False never posts an alert twice.
        A channel lookup that raises propagates; nothing has been posted then. A ``create_thread`` that raises is
        looked up first (``_bridge_alert_thread_stored``): it commits before its thread-created event and its
        checks, so a raise there can leave the thread stored, and a stored thread counts as posted.
        """
        from probos.bridge_alerts import AlertSeverity

        if not self._ward_room:
            return False

        # Determine target channel
        if alert.severity == AlertSeverity.INFO and alert.department:
            channel = await self._ward_room.get_channel_by_department(alert.department)
        else:
            channel = await self._ward_room.get_channel_by_type("ship")

        if not channel:
            logger.warning("Bridge alert: no suitable channel for %s", alert.alert_type)
            return False

        # Post as Ship's Computer
        title = f"[{alert.severity.value.upper()}] {alert.title}"
        started = time.time()  # BF-1009: a thread this post stores is created at or after this instant
        try:
            await self._ward_room.create_thread(
                channel_id=channel.id,
                author_id="captain",
                title=title,
                body=alert.detail,
                author_callsign="Ship's Computer",
                thread_mode="inform",
            )
        except Exception as e:
            if not await self._bridge_alert_thread_stored(channel.id, title, started):
                logger.warning("Bridge alert WR post failed: %s", e)
                return False
            logger.warning(  # BF-1009: its event or checks after the commit failed; the thread is posted
                "Bridge alert %s: the thread is stored, but create_thread raised after its commit: %s",
                alert.alert_type,
                e,
            )

        # Captain notification for advisory/alert severity
        if alert.severity in (AlertSeverity.ADVISORY, AlertSeverity.ALERT):
            if self._notify_fn:
                notif_type = "action_required" if alert.severity == AlertSeverity.ALERT else "info"
                try:
                    self._notify_fn(
                        agent_id=alert.related_agent_id or "system",
                        title=alert.title,
                        detail=alert.detail,
                        notification_type=notif_type,
                    )
                except Exception:  # BF-1009: log and degrade; the thread is posted, and False would post it twice
                    logger.warning(
                        "Bridge alert %s: the Captain notification failed after the post", alert.alert_type, exc_info=True
                    )

        try:
            await self._event_log.log(
                category="bridge_alert",
                event=alert.alert_type,
                detail=f"severity={alert.severity.value} {alert.title}",
            )
        except Exception:  # BF-1009: the thread is posted; raising writes no row either, and a retry would post twice
            logger.error("Bridge alert %s: posted, but its audit row was not written", alert.alert_type, exc_info=True)
        return True

    async def _bridge_alert_thread_stored(self, channel_id: str, title: str, since: float) -> bool:
        """BF-1009: whether a ``create_thread`` that raised had stored the alert's thread first.

        ``ThreadManager.create_thread`` commits, then emits its thread-created event and runs its checks without a
        guard, so a raise there leaves the thread stored; reporting it refused would post the alert twice. A stored
        thread is one in the channel by the Captain's id, with this title, created at or after ``since``. A lookup
        that raises counts as not stored, and the caller asks again, as it did before this check.
        """
        try:
            threads = await self._ward_room.list_threads(channel_id)
        except Exception:  # BF-1009: log and degrade; not stored is the answer a caller can retry
            logger.warning("Bridge alert: the thread of a failed post could not be looked up", exc_info=True)
            return False
        return any(t.author_id == "captain" and t.title == title and t.created_at >= since for t in threads)
```

**P-W2** (`tests/test_bridge_alerts.py`, the import)

SEARCH:
```
"""Tests for Bridge Alert Service (AD-410)."""

import pytest
```
REPLACE:
```
"""Tests for Bridge Alert Service (AD-410)."""

import logging
import time
from types import SimpleNamespace

import pytest
```

**P-W3** (`tests/test_bridge_alerts.py`, the router's BF-1009 tests)

SEARCH:
```
        # No Captain notification for info severity
        notify_fn.assert_not_called()


# ---------------------------------------------------------------------------
# Alert log
```
REPLACE:
```
        # No Captain notification for info severity
        notify_fn.assert_not_called()

    async def test_delivery_reports_whether_the_thread_was_posted(self):
        """BF-1009: True only for a created thread; no Ward Room, no channel or a failed post is False."""
        ward_room, event_log = _bf1009_ward_room(), MagicMock(spec=EventLog)
        event_log.log = AsyncMock()
        alert = _bf1009_alert()

        assert await _bf1009_router(ward_room, event_log, MagicMock()).deliver_bridge_alert(alert) is True
        assert await _bf1009_router(None, event_log, MagicMock()).deliver_bridge_alert(alert) is False
        ward_room.get_channel_by_type = AsyncMock(return_value=None)
        assert await _bf1009_router(ward_room, event_log, MagicMock()).deliver_bridge_alert(alert) is False
        ward_room = _bf1009_ward_room()
        ward_room.create_thread = AsyncMock(side_effect=RuntimeError("database is locked"))
        assert await _bf1009_router(ward_room, event_log, MagicMock()).deliver_bridge_alert(alert) is False
        event_log.log.assert_awaited_once()  # only the posted alert has its audit row

    @pytest.mark.parametrize("failure", ["notification", "audit row"])
    async def test_a_failure_after_the_post_still_reports_it_posted(self, failure, caplog):
        """BF-1009: after the thread is created, a failed notification or audit row is logged; the call is True."""
        ward_room, event_log = _bf1009_ward_room(), MagicMock(spec=EventLog)
        event_log.log = AsyncMock(side_effect=RuntimeError("events.db is locked") if failure == "audit row" else None)
        notify_fn = MagicMock(side_effect=RuntimeError("no Captain session") if failure == "notification" else None)
        caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

        assert await _bf1009_router(ward_room, event_log, notify_fn).deliver_bridge_alert(_bf1009_alert()) is True

        ward_room.create_thread.assert_awaited_once()
        notify_fn.assert_called_once()
        event_log.log.assert_awaited_once()  # a failed notification does not skip the audit row
        assert any(
            r.name == "probos.ward_room_router" and "records_history_stopped" in r.getMessage() for r in caplog.records
        )

    @pytest.mark.parametrize("lookup", ["stored", "not stored", "lookup raises"])
    async def test_a_post_that_raises_is_looked_up_and_counts_only_when_stored(self, lookup, caplog):
        """BF-1009: create_thread can raise after its commit; only a thread the lookup finds counts as posted."""
        title = "[ALERT] Ship's Records git: history has stopped"
        later, earlier = time.time() + 60.0, time.time() - 60.0
        near_misses = [  # each differs from the posted thread in one field
            SimpleNamespace(author_id="captain", title=title, created_at=earlier),
            SimpleNamespace(author_id="captain", title="[ALERT] Another alert", created_at=later),
            SimpleNamespace(author_id="crew-1", title=title, created_at=later),
        ]
        stored = [SimpleNamespace(author_id="captain", title=title, created_at=later)] if lookup == "stored" else []
        ward_room, event_log, notify_fn = _bf1009_ward_room(), MagicMock(spec=EventLog), MagicMock()
        event_log.log = AsyncMock()
        ward_room.create_thread = AsyncMock(side_effect=RuntimeError("the thread-created listener failed"))
        ward_room.list_threads = AsyncMock(
            return_value=near_misses + stored,
            side_effect=RuntimeError("database is locked") if lookup == "lookup raises" else None,
        )
        caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

        posted = await _bf1009_router(ward_room, event_log, notify_fn).deliver_bridge_alert(_bf1009_alert())

        ward_room.list_threads.assert_awaited_once_with("ship-ch")
        assert posted is (lookup == "stored")
        assert (notify_fn.call_count, event_log.log.await_count) == ((1, 1) if lookup == "stored" else (0, 0))
        messages = [r.getMessage() for r in caplog.records if r.name == "probos.ward_room_router"]
        assert any("WR post failed" in m for m in messages) is (lookup != "stored")
        assert any("raised after its commit" in m for m in messages) is (lookup == "stored")


def _bf1009_alert() -> BridgeAlert:
    return BridgeAlert(
        id="bf1009", severity=AlertSeverity.ALERT, source="records_history_watch",
        alert_type="records_history_stopped", title="Ship's Records git: history has stopped",
        detail="index.lock: present for 120 min", department="engineering", dedup_key="records_history:stopped",
    )


def _bf1009_ward_room() -> MagicMock:
    ship_channel = MagicMock()
    ship_channel.id = "ship-ch"
    ward_room = MagicMock(spec=WardRoomService)
    ward_room.get_channel_by_type = AsyncMock(return_value=ship_channel)
    ward_room.get_channel_by_department = AsyncMock(return_value=None)
    ward_room.create_thread = AsyncMock()
    return ward_room


def _bf1009_router(ward_room, event_log, notify_fn) -> WardRoomRouter:
    return WardRoomRouter(
        ward_room=ward_room,
        registry=MagicMock(spec=AgentRegistry),
        intent_bus=MagicMock(spec=IntentBus),
        trust_network=MagicMock(spec=TrustNetwork),
        ontology=None,
        callsign_registry=MagicMock(spec=CallsignRegistry),
        episodic_memory=None,
        event_emitter=MagicMock(),
        event_log=event_log,
        config=SystemConfig(),
        notify_fn=notify_fn,
        proactive_loop=None,
    )


# ---------------------------------------------------------------------------
# Alert log
```

### Section 3: the watch (commit 3)

CREATE: src/probos/records_history_watch.py
```
"""BF-1009: tell the Captain when Ship's Records' git history stops.

BF-957 made a stalled records history detectable (``probos doctor``) and logged it once; the live history then
stayed stopped for eleven weeks, because nothing reached the Captain. This watch reads the doctor's readings
(``probos.knowledge.records_git_reading``) at start and every ``RECHECK_INTERVAL_S`` while the vessel runs, and keeps
at most one Bridge alert (AD-410) for them, deduplicated and suppressible through AD-580:

- **Raised once per level.** A warn reading raises ``records_history:attention`` (ADVISORY) and a stale lock
  ``records_history:stopped`` (ALERT). While the level holds, later rechecks deliver nothing. A change of level
  resolves the old key and raises the new one.
- **Raised means posted.** A key counts as raised only when ``WardRoomRouter.deliver_bridge_alert`` returns True
  (the Ward Room thread was created). A refused or failed delivery is logged once and asked again at the next
  recheck; the router never reports a posted alert as refused, so a retry never posts it twice.
- **Resolved by itself.** A complete reading under every threshold resolves the raised key through AD-580's
  ``resolve_alert``. A recurrence is raised again once AD-580 stops suppressing the key, one
  ``resolve_clean_period`` after the previous raise: AD-580's guard against a flapping alert.
- **The Captain's suppression holds.** A muted or dismissed key is not raised. The watch asks
  ``BridgeAlertService.is_suppressed`` first, which records no detection, so a lasting condition does not keep a
  resolved key suppressed for as long as it lasts.
- **Unavailable is not an alarm.** A reading that raised or timed out raises and resolves nothing, and so does a
  repository that is disabled, has auto_commit off, does not exist yet, or is not a git repository
  (``locate_records_repo``). A reading with a part unread may raise from the parts it read, but never resolves and
  never lowers the raised level: a part not read is no evidence of recovery.
- **It repairs nothing.** It removes no lock and commits no backlog (BF-957, decision 4).
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Protocol

from probos.bridge_alerts import RECORDS_HISTORY_KEYS
from probos.knowledge.records_git_reading import (
    LEVEL_FAIL,
    LEVEL_OK,
    RecordsGitReading,
    locate_records_repo,
    read_records_git,
)

if TYPE_CHECKING:
    from probos.bridge_alerts import BridgeAlert

logger = logging.getLogger(__name__)

#: Seconds between rechecks. A lock is stale after ``records.git_lock_stale_minutes`` (10 by default), so a stale lock
#: is reported within about twenty minutes of the git process that left it.
RECHECK_INTERVAL_S = 600.0
#: Seconds one reading may take: two git commands of at most 15 s each, and the stat calls.
READ_BOUND_S = 40.0


class RecordsHistoryAlerts(Protocol):
    """The three ``BridgeAlertService`` methods the watch calls."""

    def is_suppressed(self, dedup_key: str) -> bool: ...

    def check_records_history(self, reading: RecordsGitReading) -> list[BridgeAlert]: ...

    def resolve_alert(self, dedup_key: str) -> None: ...


class BridgeAlertDelivery(Protocol):
    """``WardRoomRouter.deliver_bridge_alert``: True when the Ward Room thread was created."""

    async def deliver_bridge_alert(self, alert: BridgeAlert) -> bool: ...


class RecordsHistoryWatch:
    """Reads Ship's Records' git history at start and every ``interval_seconds``, and keeps one alert for it.

    Owns its task (``start`` and ``stop``) and one piece of state: the key it raised and has not resolved.
    ``alerts`` and ``deliver`` are given together or not at all; without them it still reads, for the boot summary
    (``last_reading``).
    """

    def __init__(
        self,
        records: Any,
        data_dir: Path,
        *,
        alerts: RecordsHistoryAlerts | None = None,
        deliver: Callable[[BridgeAlert], Awaitable[bool]] | None = None,
        interval_seconds: float = RECHECK_INTERVAL_S,
        read_bound_seconds: float = READ_BOUND_S,
    ) -> None:
        if (alerts is None) != (deliver is None):
            raise ValueError("BF-1009: alerts and deliver are given together or not at all")
        self._records = records
        self._data_dir = Path(data_dir)
        self._alerts = alerts
        self._deliver = deliver
        self._interval = float(interval_seconds)
        self._read_bound = float(read_bound_seconds)
        self._raised: str | None = None
        self._last: RecordsGitReading | None = None
        self._read_failed = False
        self._delivery_failed = False
        self._first_done = asyncio.Event()
        self._stop = asyncio.Event()
        self._recheck_lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None

    @property
    def last_reading(self) -> RecordsGitReading | None:
        """The latest reading; None before the first, after a failed one, or when the repository is not read."""
        return self._last

    @property
    def read_failed(self) -> bool:
        """True when the latest recheck could not read the repository (an exception or the time bound)."""
        return self._read_failed

    @property
    def raised_key(self) -> str | None:
        """The dedup key this watch raised and has not resolved, or None."""
        return self._raised

    @property
    def running(self) -> bool:
        """True while the loop runs."""
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        """Start the loop; its first recheck runs at once. Idempotent."""
        if self.running:
            return
        self._stop.clear()
        self._task = asyncio.create_task(self._loop(), name="bf1009-records-history-watch")

    async def stop(self) -> None:
        """Stop the loop and wait for it. Idempotent. A reading already in its thread finishes there."""
        self._stop.set()
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    async def wait_first_reading(self, timeout: float) -> bool:
        """Wait at most ``timeout`` seconds for the first reading to be stored or to fail; True when it has.

        Its alert may still be on its way: the boot shows the reading without waiting for the Ward Room.
        """
        try:
            await asyncio.wait_for(self._first_done.wait(), timeout)
        except TimeoutError:
            return False
        return True

    async def recheck(self) -> RecordsGitReading | None:
        """Read once, then raise, keep or resolve the alert (module docstring). Never raises an ``Exception``."""
        async with self._recheck_lock:
            try:
                try:
                    reading = await asyncio.wait_for(asyncio.to_thread(self._read), self._read_bound)
                except Exception as exc:  # BF-1009: log and degrade; an unread history raises and resolves nothing
                    self._last = None
                    if not self._read_failed:
                        logger.warning(
                            "BF-1009: Ship's Records history could not be read (%s); no alert is raised or resolved "
                            "until it can be. Logged once until a reading succeeds.",
                            type(exc).__name__,
                            exc_info=True,
                        )
                    self._read_failed = True
                    return None
                self._read_failed = False
                self._last = reading
                self._first_done.set()  # the reading is stored; the boot need not wait for its delivery
                await self._apply(reading)
                return reading
            except Exception:  # BF-1009: log and degrade; the next recheck asks again
                logger.warning("BF-1009: the records-history alert could not be raised or resolved", exc_info=True)
                return self._last
            finally:
                self._first_done.set()

    def _read(self) -> RecordsGitReading | None:
        where = locate_records_repo(self._records, self._data_dir)
        if where.skip:
            return None
        return read_records_git(where.repo, self._records)

    async def _apply(self, reading: RecordsGitReading | None) -> None:
        if reading is None or self._alerts is None or self._deliver is None:
            return  # the repository is not read, or there is nothing to alert through
        level = reading.alert_level
        if level == LEVEL_OK:
            if reading.complete:
                self._resolve("the readings are back under their thresholds")
            return  # a part not read resolves nothing
        key = RECORDS_HISTORY_KEYS[level]
        if key == self._raised:
            return  # raised once; it stays raised while the level holds
        if not reading.complete and self._raised == RECORDS_HISTORY_KEYS[LEVEL_FAIL]:
            return  # a part not read is no evidence of recovery: an incomplete reading never lowers the level
        self._resolve(f"the reading's level is now {level}")
        if self._alerts.is_suppressed(key):
            return  # muted, dismissed, or held by AD-580's clean period; asked again at the next recheck
        for alert in self._alerts.check_records_history(reading):
            error: Exception | None = None
            try:
                accepted = await self._deliver(alert)
            except Exception as exc:  # BF-1009: log and degrade; the router raises only before it posts
                accepted, error = False, exc
            if accepted is not True:  # only a posted thread counts as raised; the next recheck asks again
                if not self._delivery_failed:
                    logger.warning(
                        "BF-1009: Bridge alert %s was not posted to the Ward Room; it is asked again at the next "
                        "recheck. Logged once until a delivery is accepted.",
                        alert.dedup_key,
                        exc_info=error,
                    )
                self._delivery_failed = True
                return
            self._delivery_failed = False
            self._raised = alert.dedup_key
            logger.warning("BF-1009: Bridge alert raised: %s (%s)", alert.title, reading.repo)

    def _resolve(self, why: str) -> None:
        if self._raised is None or self._alerts is None:
            return
        key, self._raised = self._raised, None
        self._alerts.resolve_alert(key)
        logger.info("BF-1009: Bridge alert %s resolved: %s", key, why)

    async def _loop(self) -> None:
        while not self._stop.is_set():
            await self.recheck()
            try:
                await asyncio.wait_for(self._stop.wait(), self._interval)
            except TimeoutError:
                continue


async def start_records_history_watch(
    records: Any,
    data_dir: Path,
    *,
    alerts: RecordsHistoryAlerts | None,
    router: BridgeAlertDelivery | None,
) -> RecordsHistoryWatch | None:
    """BF-1009: start the watch when Ship's Records keeps a history (records enabled, auto_commit on).

    It alerts when Bridge Alerts and the Ward Room router are both wired, and otherwise only reads, for the boot
    summary. Log-and-degrade: a failed start costs the alert and the boot line, never the boot.
    """
    if not (records.enabled and records.auto_commit):
        return None
    wired = alerts is not None and router is not None
    try:
        watch = RecordsHistoryWatch(
            records,
            data_dir,
            alerts=alerts if wired else None,
            deliver=router.deliver_bridge_alert if wired and router is not None else None,
        )
        await watch.start()
    except Exception:
        logger.warning(
            "BF-1009: the Ship's Records history watch did not start; a stalled history raises no alert this run",
            exc_info=True,
        )
        return None
    logger.info(
        "BF-1009: Ship's Records history watch started (every %.0f s; alerts %s)",
        RECHECK_INTERVAL_S,
        "on" if wired else "off",
    )
    return watch
```

**P-R1** (`src/probos/runtime.py`, `TYPE_CHECKING`)

SEARCH:
```
    from probos.bridge_alerts import BridgeAlertService
    from probos.capability_request import CapabilityRequestStore
```
REPLACE:
```
    from probos.bridge_alerts import BridgeAlertService
    from probos.records_history_watch import RecordsHistoryWatch  # BF-1009
    from probos.capability_request import CapabilityRequestStore
```

**P-R2** (same file, the class annotations)

SEARCH:
```
    assignment_service: AssignmentService | None
    bridge_alerts: BridgeAlertService | None
    clearance_grant_store: ClearanceGrantStore | None
```
REPLACE:
```
    assignment_service: AssignmentService | None
    bridge_alerts: BridgeAlertService | None
    records_history_watch: RecordsHistoryWatch | None  # BF-1009
    clearance_grant_store: ClearanceGrantStore | None
```

**P-R3** (same file, `__init__`)

SEARCH:
```
        # --- Bridge Alerts (AD-410) ---
        self.bridge_alerts: BridgeAlertService | None = None
```
REPLACE:
```
        # --- Bridge Alerts (AD-410) ---
        self.bridge_alerts: BridgeAlertService | None = None

        # --- BF-1009: the Ship's Records history watch (started in start(), stopped in shutdown) ---
        self.records_history_watch: RecordsHistoryWatch | None = None
```

**P-R4** (same file, `start()`, after the finalization result is taken)

SEARCH:
```
        self.self_mod_manager = fin.self_mod_manager
        self.dream_adapter = fin.dream_adapter

        # BF-906: every crew member must now hold an ACM lifecycle record and a
```
REPLACE:
```
        self.self_mod_manager = fin.self_mod_manager
        self.dream_adapter = fin.dream_adapter

        # BF-1009 (#1895): the Ship's Records history watch, now that finalization has built the Ward Room router it
        # alerts through. Its first reading runs at once, beside the boot summary; it never fails the start.
        from probos.records_history_watch import start_records_history_watch

        self.records_history_watch = await start_records_history_watch(
            self.config.records,
            self.data_dir,
            alerts=self.bridge_alerts,
            router=self.ward_room_router,
        )

        # BF-906: every crew member must now hold an ACM lifecycle record and a
```

**P-S1** (`src/probos/startup/shutdown.py`)

SEARCH:
```
    # AD-986d: Stop transcript retention reaper.
    if hasattr(runtime, 'transcript_reaper') and runtime.transcript_reaper is not None:
        try:
            await runtime.transcript_reaper.stop()
        except Exception:
            logger.warning("AD-986d: transcript_reaper.stop() failed", exc_info=True)
        runtime.transcript_reaper = None
```
REPLACE:
```
    # AD-986d: Stop transcript retention reaper.
    if hasattr(runtime, 'transcript_reaper') and runtime.transcript_reaper is not None:
        try:
            await runtime.transcript_reaper.stop()
        except Exception:
            logger.warning("AD-986d: transcript_reaper.stop() failed", exc_info=True)
        runtime.transcript_reaper = None

    # BF-1009 (#1895): stop the Ship's Records history watch. A reading already in its thread finishes there.
    # Read with getattr, as its neighbours are: shutdown's hosts include partially built runtimes.
    records_watch = getattr(runtime, "records_history_watch", None)
    if records_watch is not None:
        try:
            await records_watch.stop()
        except Exception:
            logger.warning("BF-1009: records_history_watch.stop() failed", exc_info=True)
        runtime.records_history_watch = None
```

### Section 4: the boot summary (commit 3)

**P-M0** (`src/probos/__main__.py`, `TYPE_CHECKING`)

SEARCH:
```
if TYPE_CHECKING:
    import httpx

    from probos.config import SystemConfig
```
REPLACE:
```
if TYPE_CHECKING:
    import httpx

    from probos.config import SystemConfig
    from probos.knowledge.records_git_reading import RecordsGitReading  # BF-1009
```

**P-M1** (same file, two helpers after `_render_boot_summary`)

SEARCH:
```
            f"{len(pools)} pools"
        )
    return lines


async def _boot_runtime(
```
REPLACE:
```
            f"{len(pools)} pools"
        )
    return lines


#: BF-1009: seconds the boot summary waits for the records-history watch's first reading.
_BOOT_RECORDS_WAIT_S = 5.0


def _render_records_history(reading: RecordsGitReading | None, read_failed: bool, verbose: bool) -> list[str]:
    """BF-1009: the boot summary's Ship's Records history lines (Rich markup).

    A reading over a threshold gets its own lines in both modes: the headline with the repository, the doctor's
    line for each part over its threshold, and where the operator steps are. A healthy reading shows only with
    ``--verbose``. A repository the watch does not read (records disabled, auto_commit off, none yet) shows
    nothing; a reading that failed shows one line in both modes.
    """
    from rich.markup import escape

    from probos.bridge_alerts import RECORDS_OPERATOR_STEPS_URL
    from probos.knowledge.records_git_reading import LEVEL_FAIL, LEVEL_OK

    if reading is None:
        if read_failed:
            return ["  [yellow]![/yellow] Ship's Records git: not read at boot; the log has the error, and probos doctor reads it"]
        return []
    if reading.alert_level == LEVEL_OK:
        if not verbose:
            return []
        mark = "[green]\u2713[/green]" if reading.level == LEVEL_OK else "[yellow]![/yellow]"
        return [f"  {mark} {escape(reading.message)}"]
    mark = "[red]\u2717[/red]" if reading.alert_level == LEVEL_FAIL else "[yellow]![/yellow]"
    lines = [f"  {mark} {escape(reading.alert_message)}"]
    lines.extend(f"      {escape(part.line)}" for part in reading.parts if part.read and part.level != LEVEL_OK)
    lines.append(f"      Run probos doctor for the readings; operator steps: {RECORDS_OPERATOR_STEPS_URL}")
    return lines


async def _records_history_boot_lines(runtime: ProbOSRuntime, verbose: bool) -> list[str]:
    """BF-1009: the boot summary's records-history lines, from the watch's first reading.

    Waits at most ``_BOOT_RECORDS_WAIT_S`` for that reading and never raises, so it can neither fail the boot nor
    hold it longer than that.
    """
    try:
        watch = runtime.records_history_watch
        if watch is None:
            return []
        if not await watch.wait_first_reading(_BOOT_RECORDS_WAIT_S):
            return ["  [dim]Ship's Records git: still being read at boot; the watch keeps reading[/dim]"] if verbose else []
        return _render_records_history(watch.last_reading, watch.read_failed, verbose)
    except Exception:  # BF-1009: log and degrade; the boot summary loses a line, never the boot
        logging.getLogger(__name__).warning("BF-1009: the boot summary's records-history line failed", exc_info=True)
        return []


async def _boot_runtime(
```

**P-M2** (same file, `_boot_runtime`)

SEARCH:
```
    status = runtime.status()
    for _summary_line in _render_boot_summary(status, verbose):
        console.print(_summary_line)
    console.print()
```
REPLACE:
```
    status = runtime.status()
    for _summary_line in _render_boot_summary(status, verbose):
        console.print(_summary_line)
    # BF-1009 (#1895): a stalled Ship's Records history names itself here, not only in the notice count below.
    for _records_line in await _records_history_boot_lines(runtime, verbose):
        console.print(_records_line)
    console.print()
```

**P-C8** (`tests/test_ad1152_agentic_correlation.py`)

SEARCH:
```
    # BF-957's three records-git thresholds were added after this capture too. Only the doctor's records_git check
    # reads them, and the store's behaviour does not depend on them; this observation runs no doctor check.
```
REPLACE:
```
    # BF-957's three records-git thresholds were added after this capture too. The doctor's records_git check and,
    # from BF-1009, the records-history watch that ProbOSRuntime.start launches read them; the store's behaviour does
    # not depend on them, and this observation runs neither.
```

### Section 5: the tests (commit 3)

CREATE: tests/test_bf1009_records_history_alert.py
```
"""BF-1009 (#1895): a stalled Ship's Records history reaches the Captain.

Every repository here is a temporary one, made by ``RecordsStore.initialize`` under ``tmp_path`` (or by ``git init``
for the no-commit case), with git isolated from the host's configuration by BF-957's ``_isolate_git``. No test reads
or writes ``%LOCALAPPDATA%\\ProbOS\\data``: the one runtime is given ``tmp_path``, and the conftest's
``PROBOS_DATA_DIR`` covers the rest. Nothing here needs the network.
"""

from __future__ import annotations

import ast
import asyncio
import logging
import re
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from rich.markup import escape

import probos.__main__ as cli
import probos.knowledge.records_git_reading as reading_mod
from probos.bridge_alerts import (
    RECORDS_HISTORY_KEYS,
    RECORDS_OPERATOR_STEPS_URL,
    AlertSeverity,
    BridgeAlert,
    BridgeAlertService,
)
from probos.config import RecordsConfig, SystemConfig
from probos.doctor import iter_checks
from probos.doctor.protocol import CheckOutcome, DoctorContext
from probos.events import EventType
from probos.knowledge.records_git_reading import (
    LEVEL_FAIL,
    LEVEL_OK,
    LEVEL_WARN,
    SKIP_ABSENT,
    SKIP_DISABLED,
    SKIP_NO_AUTO_COMMIT,
    SKIP_NOT_A_DIRECTORY,
    SKIP_NOT_A_REPOSITORY,
    RecordsGitPart,
    RecordsGitReading,
    locate_records_repo,
    read_records_git,
)
from probos.knowledge.records_store import RecordsStore
from probos.records_history_watch import RecordsHistoryWatch, start_records_history_watch
from probos.ward_room import WardRoomService
from probos.ward_room_router import WardRoomRouter
from tests.test_bf957_records_git_signal import _git, _isolate_git, _plant_lock

STOPPED = RECORDS_HISTORY_KEYS[LEVEL_FAIL]
ATTENTION = RECORDS_HISTORY_KEYS[LEVEL_WARN]
_OLD = "2001-01-01T00:00:00+00:00"
_OLD_EPOCH = 978_307_200
_WATCH_LOGGER = "probos.records_history_watch"


class _Clock:
    """The alert service's clock, advanced exactly (BF-691/BF-712)."""

    def __init__(self, start: float = 1_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _Delivered(list):
    """The watch's ``deliver``, shaped like ``WardRoomRouter.deliver_bridge_alert``.

    Keeps each accepted alert and returns True. ``refuse_next`` returns False once (the router logged a failed post),
    and ``fail_next`` raises once (a failure before the post).
    """

    def __init__(self) -> None:
        super().__init__()
        self.fail_next = False
        self.refuse_next = False

    async def __call__(self, alert: BridgeAlert) -> bool:
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("the Ward Room is unavailable")
        if self.refuse_next:
            self.refuse_next = False
            return False
        self.append(alert)
        return True


@pytest.fixture(autouse=True)
def _hermetic_git(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate_git(monkeypatch, tmp_path_factory.mktemp("bf1009-git-home"))


@pytest.fixture
def frozen_now(monkeypatch: pytest.MonkeyPatch) -> float:
    """One wall-clock instant for every age the reading computes, so two readings render the same lines."""
    now = time.time()
    monkeypatch.setattr(reading_mod, "time", SimpleNamespace(time=lambda: now))
    return now


def _records(tmp_path: Path, **overrides: Any) -> RecordsConfig:
    return RecordsConfig(repo_path=str(tmp_path / "ship-records"), **overrides)


async def _store(tmp_path: Path) -> RecordsStore:
    store = RecordsStore(_records(tmp_path))
    await store.initialize()
    return store


def _loose(repo: Path, count: int) -> None:
    for i in range(count):
        (repo / "reports" / f"loose-{i}.md").write_text("x", encoding="utf-8")


def _old_commit(repo: Path) -> None:
    _git(repo, "commit", "--allow-empty", "-m", "old", GIT_COMMITTER_DATE=_OLD, GIT_AUTHOR_DATE=_OLD)


def _doctor() -> Any:
    return next(c for c in iter_checks() if c.name == "records_git")


def _ctx(tmp_path: Path, records: RecordsConfig) -> DoctorContext:
    config = SystemConfig().model_copy(update={"records": records})
    return DoctorContext(config=config, home_dir=tmp_path, data_dir=tmp_path, config_path=None)


def _watch(
    tmp_path: Path, records: RecordsConfig, clock: _Clock, delivered: _Delivered | None = None, **kwargs: Any
) -> tuple[RecordsHistoryWatch, BridgeAlertService, _Delivered]:
    service = BridgeAlertService(cooldown_seconds=300.0, resolve_clean_period=3600.0, clock=clock)
    delivered = delivered if delivered is not None else _Delivered()
    return RecordsHistoryWatch(records, tmp_path, alerts=service, deliver=delivered, **kwargs), service, delivered


def _snapshot(repo: Path) -> dict[str, tuple[int, int]]:
    return {p.relative_to(repo).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns) for p in repo.rglob("*") if p.is_file()}


def _modes(service: BridgeAlertService) -> dict[str, str]:
    return {entry["dedup_key"]: entry["mode"] for entry in service.list_suppressed()}


class _WardRoom:
    """The Ward Room behind a real ``WardRoomRouter``: ``locked`` makes ``create_thread`` raise, as SQLite does.

    ``list_threads`` answers the router's lookup after a raising post, as ``WardRoomService.list_threads`` does.
    """

    def __init__(self) -> None:
        self.threads: list[dict[str, Any]] = []
        self.locked = False

    async def get_channel_by_type(self, channel_type: str) -> Any:
        return SimpleNamespace(id=f"{channel_type}-channel")

    async def get_channel_by_department(self, department: str) -> Any:
        return SimpleNamespace(id=f"{department}-channel")

    async def create_thread(self, **kwargs: Any) -> Any:
        if self.locked:
            raise RuntimeError("database is locked")
        self.threads.append({**kwargs, "created_at": time.time()})
        return SimpleNamespace(id=f"thread-{len(self.threads)}")

    async def list_threads(self, channel_id: str) -> list[Any]:
        return [SimpleNamespace(**t) for t in self.threads if t["channel_id"] == channel_id]


class _EventLog:
    """The router's audit log: ``broken`` makes ``log`` raise, after the thread is posted."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.broken = False

    async def log(self, **kwargs: Any) -> None:
        if self.broken:
            raise RuntimeError("events.db is locked")
        self.rows.append(kwargs)


def _real_router(
    ward_room: _WardRoom | WardRoomService, event_log: _EventLog, notified: list[dict[str, Any]]
) -> WardRoomRouter:
    return WardRoomRouter(
        ward_room=ward_room,
        registry=MagicMock(),
        intent_bus=MagicMock(),
        trust_network=MagicMock(),
        ontology=None,
        callsign_registry=MagicMock(),
        episodic_memory=None,
        event_emitter=MagicMock(),
        event_log=event_log,
        config=SystemConfig(),
        notify_fn=lambda **kwargs: notified.append(kwargs),
    )


# ---------------------------------------------------------------- the one reading


async def test_the_reading_holds_the_raw_numbers_beside_the_doctor_lines(tmp_path, frozen_now):
    repo = (await _store(tmp_path)).repo_path
    _old_commit(repo)
    _plant_lock(repo, age_minutes=120.0)
    _loose(repo, 3)

    reading = read_records_git(repo, _records(tmp_path))

    assert reading.repo == repo
    assert reading.lock_age_min is not None and 119.0 < reading.lock_age_min < 121.0
    assert reading.pending == 3
    assert reading.last_commit_at == _OLD_EPOCH
    assert reading.last_commit_age_h is not None and reading.last_commit_age_h > 24.0
    assert (reading.level, reading.alert_level, reading.complete) == (LEVEL_FAIL, LEVEL_FAIL, True)
    assert [part.level for part in reading.parts] == [LEVEL_FAIL, LEVEL_OK, LEVEL_WARN]
    assert reading.detail.splitlines()[0].startswith("index.lock: present for 120 min (threshold 10 min)")


_HEADLINES = {
    "clean": "Ship's Records git: history is being kept",
    "stale lock": "Ship's Records git: history has stopped",
    "over the bound": "Ship's Records git: needs attention",
    "old commit with pending": "Ship's Records git: needs attention",
    "no git": "Ship's Records git: needs attention",
    "no commit yet": "Ship's Records git: needs attention",
}


@pytest.mark.parametrize("case", list(_HEADLINES))
async def test_the_doctor_reports_the_reading_unchanged(tmp_path, frozen_now, monkeypatch, case):
    records = _records(tmp_path, git_uncommitted_warn_paths=2)
    if case == "no commit yet":
        repo = tmp_path / "ship-records"
        repo.mkdir()
        _git(repo, "init")
    else:
        repo = (await _store(tmp_path)).repo_path
    if case == "stale lock":
        _plant_lock(repo)
    elif case == "over the bound":
        _loose(repo, 3)
    elif case == "old commit with pending":
        _old_commit(repo)
        _loose(repo, 1)
    elif case == "no git":
        monkeypatch.setattr("probos.knowledge.records_git_reading.shutil.which", lambda name: None)

    reading = read_records_git(repo, records)
    result = await _doctor().run(_ctx(tmp_path, records))

    assert (result.outcome, result.message, result.detail, result.remediation) == (
        CheckOutcome(reading.level), reading.message, reading.detail, reading.remediation,
    )
    assert result.message == f"{_HEADLINES[case]} ({repo})"
    expected = CheckOutcome.OK if case == "clean" else CheckOutcome.FAIL if case == "stale lock" else CheckOutcome.WARN
    assert result.outcome == expected


_SKIPS = {
    "records disabled": SKIP_DISABLED,
    "auto_commit off": SKIP_NO_AUTO_COMMIT,
    "no directory": SKIP_ABSENT,
    "a file": SKIP_NOT_A_DIRECTORY,
    "not a repository": SKIP_NOT_A_REPOSITORY,
}


@pytest.mark.parametrize("case", list(_SKIPS))
async def test_a_repository_that_is_not_read_gives_no_reading_and_no_alert(tmp_path, case):
    repo = tmp_path / "ship-records"
    overrides: dict[str, Any] = {}
    if case in ("records disabled", "auto_commit off"):
        await _store(tmp_path)
        _plant_lock(repo)
        overrides = {"enabled": False} if case == "records disabled" else {"auto_commit": False}
    elif case == "a file":
        repo.write_text("not a directory", encoding="utf-8")
    elif case == "not a repository":
        repo.mkdir()
    records = _records(tmp_path, **overrides)
    watch, service, delivered = _watch(tmp_path, records, _Clock())

    where = locate_records_repo(records, tmp_path)

    assert (where.repo, where.skip) == (repo, _SKIPS[case])
    assert await watch.recheck() is None
    assert (watch.last_reading, watch.read_failed, watch.raised_key, list(delivered)) == (None, False, None, [])
    assert service.get_recent_alerts() == []


# ---------------------------------------------------------------- the alert


async def test_a_stale_lock_raises_one_alert_that_stays_raised_across_rechecks(tmp_path, frozen_now):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    records = _records(tmp_path)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, records, clock)

    for _ in range(3):
        await watch.recheck()
        clock.advance(600.0)  # each recheck is past the 300 s cooldown

    assert len(delivered) == 1
    alert = delivered[0]
    assert (alert.severity, alert.dedup_key, alert.source, alert.department) == (
        AlertSeverity.ALERT, STOPPED, "records_history_watch", "engineering",
    )
    assert alert.title == "Ship's Records git: history has stopped"
    lines = alert.detail.splitlines()
    assert lines[0] == f"Repository: {repo}"
    assert lines[1].startswith("index.lock: present for 120 min (threshold 10 min)")
    assert lines[2] == "uncommitted: 0 path(s)"
    assert lines[3].startswith("last commit: ")
    assert re.fullmatch(r"Last commit date: \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC", lines[4])
    assert "ProbOS does not remove it." in alert.detail and RECORDS_OPERATOR_STEPS_URL in alert.detail
    assert (watch.raised_key, _modes(service), service.get_recent_alerts()) == (STOPPED, {}, [alert])

    result = await _doctor().run(_ctx(tmp_path, records))  # the same repository, read by probos doctor
    assert result.outcome == CheckOutcome.FAIL and result.detail in alert.detail


@pytest.mark.parametrize("case", ["over the bound", "old commit with pending"])
async def test_a_warn_reading_raises_an_advisory(tmp_path, case):
    repo = (await _store(tmp_path)).repo_path
    if case == "over the bound":
        _loose(repo, 3)
    else:
        _old_commit(repo)
        _loose(repo, 1)
    watch, service, delivered = _watch(tmp_path, _records(tmp_path, git_uncommitted_warn_paths=2), _Clock())

    await watch.recheck()

    assert [(a.severity, a.dedup_key, a.title) for a in delivered] == [
        (AlertSeverity.ADVISORY, ATTENTION, "Ship's Records git: needs attention"),
    ]
    if case == "old commit with pending":
        assert "Last commit date: 2001-01-01 00:00 UTC" in delivered[0].detail


async def test_a_worse_reading_resolves_the_old_level_and_raises_the_new_one(tmp_path):
    repo = (await _store(tmp_path)).repo_path
    _loose(repo, 3)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path, git_uncommitted_warn_paths=2), clock)

    await watch.recheck()
    _plant_lock(repo)
    clock.advance(600.0)
    await watch.recheck()

    assert [(a.dedup_key, a.severity) for a in delivered] == [
        (ATTENTION, AlertSeverity.ADVISORY), (STOPPED, AlertSeverity.ALERT),
    ]
    assert (watch.raised_key, _modes(service)) == (STOPPED, {ATTENTION: "resolved"})


async def test_the_alert_resolves_after_the_lock_is_removed_and_a_commit_succeeds(tmp_path):
    store = await _store(tmp_path)
    repo = store.repo_path
    lock = _plant_lock(repo)
    await store.write_entry("bones", "reports/one.md", "First.", "first")  # its git add fails behind the lock
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    await watch.recheck()
    assert [a.dedup_key for a in delivered] == [STOPPED]

    lock.unlink()  # the operator's step; no path of BF-1009 takes it
    head = _git(repo, "rev-parse", "HEAD")
    await store.write_entry("bones", "reports/two.md", "Second.", "second")
    assert _git(repo, "rev-parse", "HEAD") != head, "premise: the store's commit succeeded"
    clock.advance(600.0)
    reading = await watch.recheck()

    assert reading is not None and (reading.alert_level, reading.complete) == (LEVEL_OK, True)
    assert (watch.raised_key, _modes(service), len(delivered)) == (None, {STOPPED: "resolved"}, 1)


async def test_a_recurrence_waits_out_the_clean_period_then_is_raised_again(tmp_path):
    repo = (await _store(tmp_path)).repo_path
    lock = _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)

    await watch.recheck()  # t0: raised
    lock.unlink()
    clock.advance(600.0)
    await watch.recheck()  # t0 + 600: resolved
    _plant_lock(repo)
    clock.advance(600.0)
    await watch.recheck()  # t0 + 1200: AD-580's clean period holds it, and no detection is recorded
    assert ([a.dedup_key for a in delivered], watch.raised_key) == ([STOPPED], None)

    clock.advance(2400.0)
    await watch.recheck()  # t0 + 3600: one clean period after the raise

    assert [a.dedup_key for a in delivered] == [STOPPED, STOPPED]
    assert watch.raised_key == STOPPED


@pytest.mark.parametrize("mode", ["mute", "dismiss"])
async def test_the_captain_s_mute_or_dismissal_holds_and_records_no_detection(tmp_path, mode):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    if mode == "mute":
        service.mute_alert(STOPPED)
    else:
        service.dismiss_alert(STOPPED, 1800.0)

    await watch.recheck()
    clock.advance(600.0)
    await watch.recheck()
    assert (list(delivered), watch.raised_key) == ([], None)
    assert STOPPED not in service._last_detected

    if mode == "mute":
        service.unmute_alert(STOPPED)
    else:
        clock.advance(1200.0)  # the dismissal has expired
    await watch.recheck()

    assert [a.dedup_key for a in delivered] == [STOPPED]


async def test_a_part_that_could_not_be_read_raises_and_resolves_nothing(tmp_path, monkeypatch):
    repo = (await _store(tmp_path)).repo_path
    lock = _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    await watch.recheck()
    assert watch.raised_key == STOPPED

    lock.unlink()
    monkeypatch.setattr("probos.knowledge.records_git_reading.shutil.which", lambda name: None)
    clock.advance(600.0)
    reading = await watch.recheck()

    assert reading is not None
    assert (reading.level, reading.alert_level, reading.complete) == (LEVEL_WARN, LEVEL_OK, False)
    assert (watch.raised_key, _modes(service), len(delivered)) == (STOPPED, {}, 1)

    fresh, fresh_service, fresh_delivered = _watch(tmp_path, _records(tmp_path), _Clock())
    await fresh.recheck()
    assert (list(fresh_delivered), fresh_service.get_recent_alerts()) == ([], [])


async def test_without_git_a_stale_lock_still_raises_the_alert(tmp_path, monkeypatch):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    monkeypatch.setattr("probos.knowledge.records_git_reading.shutil.which", lambda name: None)
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), _Clock())

    await watch.recheck()

    assert [(a.dedup_key, a.severity) for a in delivered] == [(STOPPED, AlertSeverity.ALERT)]
    assert "git: not found on PATH" in delivered[0].detail
    assert "Last commit date: not read" in delivered[0].detail


async def test_an_incomplete_reading_never_lowers_the_raised_level(tmp_path, monkeypatch):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    await watch.recheck()
    assert watch.raised_key == STOPPED

    lock_unread = RecordsGitReading(
        repo=repo,
        parts=(
            RecordsGitPart(LEVEL_WARN, "index.lock: present, but its age could not be read", read=False),
            RecordsGitPart(LEVEL_WARN, "uncommitted: 3 path(s) (threshold 2)"),
            RecordsGitPart(LEVEL_OK, "last commit: 0.0 h ago"),
        ),
    )
    assert (lock_unread.alert_level, lock_unread.complete) == (LEVEL_WARN, False), "premise: review round 1's reading"
    real = read_records_git
    monkeypatch.setattr("probos.records_history_watch.read_records_git", lambda repo, records: lock_unread)
    clock.advance(600.0)
    await watch.recheck()
    assert (watch.raised_key, _modes(service), [a.dedup_key for a in delivered]) == (STOPPED, {}, [STOPPED])

    monkeypatch.setattr("probos.records_history_watch.read_records_git", real)
    clock.advance(600.0)
    await watch.recheck()  # the lock is still stale: still raised, nothing resolved, nothing sent again

    assert (watch.raised_key, _modes(service), [a.dedup_key for a in delivered]) == (STOPPED, {}, [STOPPED])


_UNSHOWABLE = {"overflow": OverflowError, "oserror": OSError, "valueerror": ValueError}


@pytest.mark.parametrize("error", list(_UNSHOWABLE))
async def test_a_commit_date_the_host_cannot_show_still_builds_the_alert(tmp_path, monkeypatch, error):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    reading = read_records_git(repo, _records(tmp_path))
    assert reading.last_commit_at is not None, "premise: the last commit's date was read"

    def unshowable(seconds: float) -> time.struct_time:  # win32's gmtime raises OSError for 3101-01-01 (#1895)
        raise _UNSHOWABLE[error](f"cannot show {seconds}")

    monkeypatch.setattr("probos.bridge_alerts.time", SimpleNamespace(gmtime=unshowable, strftime=time.strftime))
    alerts = BridgeAlertService().check_records_history(reading)

    assert [a.dedup_key for a in alerts] == [STOPPED]
    assert f"Last commit date: timestamp {reading.last_commit_at}, not a date this host can show" in alerts[0].detail


async def test_a_reading_that_raises_is_unavailable_keeps_the_alert_and_is_logged_once(tmp_path, monkeypatch, caplog):
    repo = (await _store(tmp_path)).repo_path
    lock = _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    await watch.recheck()
    assert watch.raised_key == STOPPED
    lock.unlink()

    def broken(repo: Path, records: Any) -> Any:
        raise OSError("the disk went away")

    monkeypatch.setattr("probos.records_history_watch.read_records_git", broken)
    caplog.set_level(logging.WARNING, logger=_WATCH_LOGGER)
    for _ in range(2):
        clock.advance(600.0)
        assert await watch.recheck() is None

    assert (watch.read_failed, watch.last_reading) == (True, None)
    assert (watch.raised_key, _modes(service), len(delivered)) == (STOPPED, {}, 1)
    unread = [r for r in caplog.records if r.name == _WATCH_LOGGER and "could not be read" in r.getMessage()]
    assert len(unread) == 1


async def test_a_reading_over_its_time_bound_is_unavailable(tmp_path, monkeypatch):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)

    def slow(repo: Path, records: Any) -> Any:
        time.sleep(0.5)
        return read_records_git(repo, records)

    monkeypatch.setattr("probos.records_history_watch.read_records_git", slow)
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), _Clock(), read_bound_seconds=0.05)

    assert await watch.recheck() is None
    assert (watch.read_failed, watch.raised_key, list(delivered)) == (True, None, [])


@pytest.mark.parametrize("failure", ["refused", "raised"])
async def test_a_delivery_not_accepted_is_asked_again_and_logged_once(tmp_path, caplog, failure):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)
    caplog.set_level(logging.WARNING, logger=_WATCH_LOGGER)

    for _ in range(2):  # the router logged a failed post and returned False, or raised before posting
        if failure == "refused":
            delivered.refuse_next = True
        else:
            delivered.fail_next = True
        await watch.recheck()
        assert (watch.raised_key, list(delivered)) == (None, [])
        clock.advance(600.0)  # past the 300 s cooldown
    await watch.recheck()

    assert ([a.dedup_key for a in delivered], watch.raised_key) == ([STOPPED], STOPPED)
    unposted = [r for r in caplog.records if r.name == _WATCH_LOGGER and "was not posted" in r.getMessage()]
    assert len(unposted) == 1


@pytest.mark.parametrize("failure", ["post", "audit row"])
async def test_through_the_real_router_the_alert_is_posted_exactly_once(tmp_path, failure):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    ward_room, event_log = _WardRoom(), _EventLog()
    notified: list[dict[str, Any]] = []
    clock = _Clock()
    service = BridgeAlertService(cooldown_seconds=300.0, resolve_clean_period=3600.0, clock=clock)
    router = _real_router(ward_room, event_log, notified)
    watch = RecordsHistoryWatch(_records(tmp_path), tmp_path, alerts=service, deliver=router.deliver_bridge_alert)
    ward_room.locked = failure == "post"
    event_log.broken = failure == "audit row"

    await watch.recheck()
    if failure == "post":  # the router logged the failed post and returned False: nothing is raised yet
        assert (ward_room.threads, notified, watch.raised_key) == ([], [], None)
        ward_room.locked = False
    for _ in range(2):
        clock.advance(600.0)
        await watch.recheck()

    assert [t["title"] for t in ward_room.threads] == ["[ALERT] Ship's Records git: history has stopped"]
    assert [n["notification_type"] for n in notified] == ["action_required"]
    assert (watch.raised_key, len(event_log.rows)) == (STOPPED, 1 if failure == "post" else 0)


async def test_a_post_that_raises_after_its_commit_is_posted_once_through_the_real_ward_room(tmp_path):
    """The real Ward Room stores the thread, then its thread-created event raises: raised at once, posted once."""
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)

    def emit(event_type: Any, data: dict[str, Any]) -> None:
        if event_type == EventType.WARD_ROOM_THREAD_CREATED:
            raise RuntimeError("the thread-created listener failed")

    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"), emit_event=emit)
    await ward_room.start()
    try:
        event_log, clock = _EventLog(), _Clock()
        notified: list[dict[str, Any]] = []
        service = BridgeAlertService(cooldown_seconds=300.0, resolve_clean_period=3600.0, clock=clock)
        router = _real_router(ward_room, event_log, notified)
        watch = RecordsHistoryWatch(_records(tmp_path), tmp_path, alerts=service, deliver=router.deliver_bridge_alert)

        await watch.recheck()
        assert watch.raised_key == STOPPED  # create_thread raised after its commit; the stored thread is posted
        for _ in range(2):
            clock.advance(600.0)  # past the 300 s cooldown
            await watch.recheck()

        ship = await ward_room.get_channel_by_type("ship")
        assert ship is not None
        threads = await ward_room.list_threads(ship.id)
        assert [(t.author_id, t.title) for t in threads] == [("captain", "[ALERT] Ship's Records git: history has stopped")]
        assert ([n["notification_type"] for n in notified], len(event_log.rows)) == (["action_required"], 1)
    finally:
        await ward_room.stop()


async def test_no_path_of_the_change_removes_the_lock_or_commits(tmp_path):
    repo = (await _store(tmp_path)).repo_path
    lock = _plant_lock(repo)
    _loose(repo, 3)
    records = _records(tmp_path, git_uncommitted_warn_paths=2)
    head = _git(repo, "rev-parse", "HEAD")
    before = _snapshot(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, records, clock)

    await watch.recheck()
    await _doctor().run(_ctx(tmp_path, records))
    cli._render_records_history(watch.last_reading, watch.read_failed, True)
    clock.advance(600.0)
    await watch.recheck()

    assert lock.is_file()
    assert _snapshot(repo) == before
    assert _git(repo, "rev-parse", "HEAD") == head
    assert [a.dedup_key for a in delivered] == [STOPPED]


def test_is_suppressed_answers_without_recording_a_detection():
    clock = _Clock()
    service = BridgeAlertService(resolve_clean_period=30.0, clock=clock)
    service.resolve_alert("k")

    assert service.is_suppressed("k") is True
    assert "k" not in service._last_detected
    clock.advance(31.0)
    assert service.is_suppressed("k") is False
    assert service.list_suppressed() == []


async def test_a_healthy_reading_builds_no_alert(tmp_path):
    repo = (await _store(tmp_path)).repo_path
    service = BridgeAlertService()

    assert service.check_records_history(read_records_git(repo, _records(tmp_path))) == []
    assert service.find_matching_keys("records_history") == []


def test_the_alert_keys_follow_the_reading_levels():
    assert RECORDS_HISTORY_KEYS == {LEVEL_WARN: "records_history:attention", LEVEL_FAIL: "records_history:stopped"}


# ---------------------------------------------------------------- the boot summary


@pytest.mark.parametrize("verbose", [False, True])
async def test_the_boot_summary_names_a_stopped_history(tmp_path, verbose):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    reading = read_records_git(repo, _records(tmp_path))

    lines = cli._render_records_history(reading, False, verbose)

    assert lines[0] == f"  [red]\u2717[/red] {escape(reading.alert_message)}"
    assert lines[1].startswith("      index.lock: present for 120 min")
    assert lines[2] == f"      Run probos doctor for the readings; operator steps: {RECORDS_OPERATOR_STEPS_URL}"
    assert len(lines) == 3


@pytest.mark.parametrize("verbose", [False, True])
async def test_a_kept_history_shows_only_with_verbose(tmp_path, verbose):
    repo = (await _store(tmp_path)).repo_path
    reading = read_records_git(repo, _records(tmp_path))

    lines = cli._render_records_history(reading, False, verbose)

    assert lines == ([f"  [green]\u2713[/green] {escape(reading.message)}"] if verbose else [])


def test_an_unread_or_absent_reading_at_boot():
    assert cli._render_records_history(None, False, True) == []
    assert cli._render_records_history(None, True, False) == [
        "  [yellow]![/yellow] Ship's Records git: not read at boot; the log has the error, and probos doctor reads it",
    ]


class _BrokenWatch:
    async def wait_first_reading(self, timeout: float) -> bool:
        raise RuntimeError("the watch is broken")


async def test_the_boot_lines_wait_a_bounded_time_and_never_raise(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(cli, "_BOOT_RECORDS_WAIT_S", 0.05)
    unstarted = SimpleNamespace(records_history_watch=RecordsHistoryWatch(_records(tmp_path), tmp_path))

    assert await cli._records_history_boot_lines(SimpleNamespace(records_history_watch=None), True) == []
    assert await cli._records_history_boot_lines(unstarted, False) == []
    assert await cli._records_history_boot_lines(unstarted, True) == [
        "  [dim]Ship's Records git: still being read at boot; the watch keeps reading[/dim]",
    ]
    caplog.set_level(logging.WARNING, logger="probos.__main__")
    assert await cli._records_history_boot_lines(SimpleNamespace(records_history_watch=_BrokenWatch()), True) == []
    assert any("records-history line failed" in r.getMessage() for r in caplog.records)


async def test_the_boot_lines_come_from_the_watch_s_first_reading(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_BOOT_RECORDS_WAIT_S", 60.0)
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    watch = RecordsHistoryWatch(_records(tmp_path), tmp_path)
    await watch.start()
    try:
        lines = await cli._records_history_boot_lines(SimpleNamespace(records_history_watch=watch), False)
    finally:
        await watch.stop()

    assert lines[0].startswith("  [red]\u2717[/red] Ship's Records git: history has stopped")


@pytest.mark.parametrize("verbose", [False, True])
async def test_the_boot_lines_show_a_reading_whose_alert_is_still_on_its_way(tmp_path, monkeypatch, verbose):
    monkeypatch.setattr(cli, "_BOOT_RECORDS_WAIT_S", 0.5)
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    started, release = asyncio.Event(), asyncio.Event()

    async def slow_post(alert: BridgeAlert) -> bool:  # the Ward Room is slow to take the post
        started.set()
        await release.wait()
        return True

    watch = RecordsHistoryWatch(_records(tmp_path), tmp_path, alerts=BridgeAlertService(), deliver=slow_post)
    await watch.start()
    try:
        await asyncio.wait_for(started.wait(), 60.0)  # the reading is stored and its alert is on its way
        lines = await cli._records_history_boot_lines(SimpleNamespace(records_history_watch=watch), verbose)
        assert watch.raised_key is None, "premise: the delivery has not returned"
    finally:
        release.set()
        await watch.stop()

    assert lines[0].startswith("  [red]\u2717[/red] Ship's Records git: history has stopped")


def test_the_boot_prints_the_records_history_lines_after_the_summary_and_before_ready():
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    boot = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "_boot_runtime")
    order: list[str] = []
    for stmt in boot.body:
        if isinstance(stmt, ast.For) and isinstance(stmt.iter, ast.Call) and getattr(stmt.iter.func, "id", "") == "_render_boot_summary":
            order.append("summary")
        elif (
            isinstance(stmt, ast.For)
            and isinstance(stmt.iter, ast.Await)
            and isinstance(stmt.iter.value, ast.Call)
            and getattr(stmt.iter.value.func, "id", "") == "_records_history_boot_lines"
        ):
            order.append("records")
        elif "ProbOS ready." in ast.unparse(stmt):
            order.append("ready")

    assert order == ["summary", "records", "ready"]


# ---------------------------------------------------------------- the runtime


@pytest.mark.parametrize("case", ["records disabled", "auto_commit off"])
async def test_no_history_starts_no_watch(tmp_path, case):
    records = _records(tmp_path, **({"enabled": False} if case == "records disabled" else {"auto_commit": False}))

    watch = await start_records_history_watch(
        records, tmp_path, alerts=BridgeAlertService(), router=SimpleNamespace(deliver_bridge_alert=_Delivered()),
    )

    assert watch is None


@pytest.mark.parametrize(("alerts_on", "router_on"), [(True, True), (True, False), (False, True)])
async def test_the_watch_alerts_only_with_both_the_service_and_the_router(tmp_path, alerts_on, router_on):
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    delivered = _Delivered()

    watch = await start_records_history_watch(
        _records(tmp_path),
        tmp_path,
        alerts=BridgeAlertService() if alerts_on else None,
        router=SimpleNamespace(deliver_bridge_alert=delivered) if router_on else None,
    )

    assert watch is not None
    try:
        assert watch.running
        assert await watch.wait_first_reading(60.0)
        assert watch.last_reading is not None and watch.last_reading.alert_level == LEVEL_FAIL
    finally:
        await watch.stop()
    assert not watch.running
    assert [a.dedup_key for a in delivered] == ([STOPPED] if alerts_on and router_on else [])


async def test_a_real_runtime_starts_the_watch_at_boot_and_stops_it(tmp_path):
    from probos.runtime import ProbOSRuntime

    rt = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path)
    watch: RecordsHistoryWatch | None = None
    try:
        await rt.start()
        watch = rt.records_history_watch
        assert isinstance(watch, RecordsHistoryWatch) and watch.running
        assert await watch.wait_first_reading(60.0)
        assert watch.last_reading is not None and watch.last_reading.repo == tmp_path / "ship-records"
        assert watch.raised_key is None
    finally:
        await rt.stop()

    assert rt.records_history_watch is None
    assert watch is not None and not watch.running
```

### Section 6: trackers (commit 4)

**P-T1** (`PROGRESS.md`). Insert above the newest entry at build time. On the expected base the newest entry is BF-1008 batch G. If main has moved, use the newest entry's first line as the SEARCH's third line and repeat it in REPLACE.

SEARCH:
```
# ProbOS Progress

**BF-1008 batch G (2026-11-29), #1881 -- desktop/: a CI job for its tests and build, then four lock slices: npm's in-range audit updates, electron-vite 2.3.0 -> 3.1.0, vite 5.4.21 -> 6.4.4 and vitest 1.6.1 -> 4.1.12, each major version alone; #1881 stays open.**
```
REPLACE:
```
# ProbOS Progress

**BF-1009 (2026-11-29), #1895 -- a stalled Ship's Records history now reaches the Captain: one Bridge alert, its own boot-summary line, and an automatic AD-580 resolution once the readings are back under their thresholds.**
- **One reading.** BF-957's three readings (a stale `index.lock`, the uncommitted count, the last commit's age) move unchanged from the doctor's `records_git` check to `probos/knowledge/records_git_reading.py`, with the repository's pre-conditions. `probos doctor` prints the same text as before, and the watch reads the same module with the same thresholds. The doctor also warns on a part it could not read (no git, no commit yet); the alert does not raise on such a part.
- **The alert.** `probos/records_history_watch.py` reads at boot and every 10 minutes, in a thread with a 40 s bound. A stale lock raises `records_history:stopped` (ALERT) and a warn reading `records_history:attention` (ADVISORY). The alert names the repository, the doctor's lines, the last commit's date (a date the host cannot show is given as its timestamp), the doctor's remediation and the operator steps on #1760. Each level is raised once and stays raised; it counts as raised only when `WardRoomRouter.deliver_bridge_alert` reports the Ward Room thread posted, and a refused post is asked again at the next recheck. After the post, a failed Captain notification or audit row is logged, not raised, so a retry never posts twice. A post whose `create_thread` raises after its commit is looked up in the Ward Room, and a thread found there counts as posted. A change of level resolves the old key and raises the new one; a complete reading under every threshold resolves it. A recurrence waits out AD-580's clean period after the previous raise, then is raised again. A failed or slow reading, or a repository that is not read, raises and resolves nothing; a part not read raises nothing, resolves nothing and never lowers the level. Nothing removes a lock or commits a backlog.
- **The boot summary.** A reading over a threshold prints its own lines after the pool summary in both modes; a healthy one prints with `--verbose` only. The boot waits at most 5 s for the watch's first reading and never fails on it.
- **AD-580.** `BridgeAlertService.is_suppressed` answers without recording a detection, and `check_records_history` builds the alert. Found while drafting: `_should_emit` stamps a detection before its suppression check, so a resolved key never fires again through it; that is left for its own BF, and the watch does not depend on it.
- **Tests.** `tests/test_bf1009_records_history_alert.py` (32 tests, 53 cases) and 3 router tests (6 cases) in `tests/test_bridge_alerts.py`. BF-957's two patch targets and the AD-1346 and BF-892 subprocess census rows follow the move (System 20, OutsideRuntime 5, 40 launches). Contract `prompts/bf-1009-records-history-alert.md`.

**BF-1008 batch G (2026-11-29), #1881 -- desktop/: a CI job for its tests and build, then four lock slices: npm's in-range audit updates, electron-vite 2.3.0 -> 3.1.0, vite 5.4.21 -> 6.4.4 and vitest 1.6.1 -> 4.1.12, each major version alone; #1881 stays open.**
```

**P-T2** (`DECISIONS.md`). Insert under the era heading, above the newest entry at build time, with the same rule for the third line.

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### BF-1008 batch G -- desktop/: a CI job, then electron-vite 3.1.0, vite 6.4.4 and vitest 4.1.12, one major version per slice (2026-11-29, #1881)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1009 -- a stalled Ship's Records history raises one Bridge alert and names itself in the boot summary (2026-11-29, #1895)

- *Scope.* New `src/probos/knowledge/records_git_reading.py` and `src/probos/records_history_watch.py`. Changed: the doctor's `records_git` check, `bridge_alerts.py` (`is_suppressed`, `check_records_history`, two keys, the #1760 link), `ward_room_router.py` (`deliver_bridge_alert` reports whether it posted), `runtime.py` (start), `startup/shutdown.py` (stop) and `__main__.py` (the boot lines). Contract `prompts/bf-1009-records-history-alert.md`.
- *D1, one reading.* The doctor and the watch read one module. Each part says whether it was read: the doctor's outcome is the worst part, and the alert's level is the worst part that was read, so a git failure is never an alert about the alert. A part not read raises nothing, resolves nothing and never lowers the raised level; the doctor still warns on it, so the two share thresholds, not every outcome. The pre-conditions are shared (`locate_records_repo`); the doctor keeps its own wording for each.
- *D2, raised once per level.* Two keys, `records_history:attention` (ADVISORY) and `records_history:stopped` (ALERT). The watch remembers the key it raised and asks the service again only when the level changes, so AD-580's cooldown never re-sends a lasting alert, and a worse reading raises again. A key counts as raised only when the router reports the Ward Room thread posted; a refused or failed delivery is logged once and asked again at the next recheck.
- *D3, resolution and recurrence.* A complete reading under every threshold calls AD-580's `resolve_alert`. The watch asks `is_suppressed` before it asks for an alert, which records no detection; a recurrence is therefore raised again one `resolve_clean_period` after the previous raise, instead of being held for as long as it lasts. The Captain's mute and dismissal are kept.
- *D4, nothing repaired.* No path removes a lock, stages a file or commits (BF-957, decision 4).
- *D5, the boot line.* It comes from the watch's first reading, bounded at 5 s, and prints in both modes when a threshold is crossed. The watch starts in `ProbOSRuntime.start` after finalization, because tests run `finalize_startup` on stand-in runtimes.
- *D6, no new configuration.* The interval is a constant (600 s); the thresholds stay BF-957's three fields.
- *D7, delivery is acceptance.* `WardRoomRouter.deliver_bridge_alert` returns True only for a created thread, and False for no Ward Room, no channel or a failed post. After the post, a failed Captain notification (WARNING) or audit row (ERROR) is logged and the call still returns True, so a retry never posts twice; the row is missing in that case just as it was when the failure propagated. Its other callers ignore the value. A `create_thread` that raises is looked up first (`list_threads`): it commits before its thread-created event and its checks, so a thread in the channel by the Captain's id with the posted title, created since the post began, counts as posted; a lookup that finds none, or raises, counts as not posted.
- *Found, not changed.* `_should_emit` stamps a detection before checking suppression, so a resolved key never fires again through it, for every producer. Left for its own BF.
- *Reversal.* Revert the batch's commits; the doctor's output is the same either way.

### BF-1008 batch G -- desktop/: a CI job, then electron-vite 3.1.0, vite 6.4.4 and vitest 4.1.12, one major version per slice (2026-11-29, #1881)
```

## 7. Mutation rows (one edit per row, in a scratch tree; revert after each)

| Row | File | Edit | Killed by |
|---|---|---|---|
| R-M1 | `records_git_reading.py` | `alert_level`: drop `if part.read` | `test_a_part_that_could_not_be_read_raises_and_resolves_nothing` |
| R-M2 | same | `complete` returns `True` | the same test |
| R-M3 | same | `read_records_git` passes `pending=None` | `test_the_reading_holds_the_raw_numbers_beside_the_doctor_lines` |
| R-M4 | same | `message` uses `self.alert_level` | `test_the_doctor_reports_the_reading_unchanged[no git]`, `[no commit yet]` |
| R-M5 | same | `locate_records_repo`: delete the `.git` check (2 lines) | `test_a_repository_that_is_not_read_gives_no_reading_and_no_alert[not a repository]` |
| R-M6 | same | `read_records_git` passes `last_commit_at=None` | `test_a_warn_reading_raises_an_advisory[old commit with pending]`, the raw-numbers test |
| D-M1 | `records_git_check.py` | `CheckOutcome(reading.level)` -> `CheckOutcome(reading.alert_level)` | `test_the_doctor_reports_the_reading_unchanged[no git]`, `[no commit yet]` |
| D-M2 | same | the `SKIP_ABSENT` result's `CheckOutcome.OK` -> `CheckOutcome.WARN` | `test_bf957_records_git_signal.py::test_a_missing_directory_or_repository_or_commit_is_reported[no directory]` |
| B-M1 | `bridge_alerts.py` | severity: always `AlertSeverity.ALERT` | `test_a_warn_reading_raises_an_advisory[*]` |
| B-M2 | same | drop the `Repository:` line from the detail | `test_a_stale_lock_raises_one_alert_that_stays_raised_across_rechecks` |
| B-M3 | same | `is_suppressed` body -> `return not self._should_emit(dedup_key)` | `test_is_suppressed_answers_without_recording_a_detection` |
| B-M4 | same | `"warn": "records_history:attention"` -> `"warn": "records_history:stopped"` | `test_a_worse_reading_resolves_the_old_level_and_raises_the_new_one`, `test_the_alert_keys_follow_the_reading_levels` |
| B-M5 | same | `check_records_history`: call `self._should_emit` before the `key is None` test | `test_a_healthy_reading_builds_no_alert` |
| W-M1 | `records_history_watch.py` | delete `if key == self._raised:` and its `return` | `test_a_stale_lock_raises_one_alert_that_stays_raised_across_rechecks` |
| W-M2 | same | delete `self._resolve("the readings are back under their thresholds")` | `test_the_alert_resolves_after_the_lock_is_removed_and_a_commit_succeeds` |
| W-M3 | same | delete `if self._alerts.is_suppressed(key):` and its `return` | `test_a_recurrence_waits_out_the_clean_period_then_is_raised_again` |
| W-M4 | same | `if accepted is not True:` -> `if error is not None:` (a refused delivery counts as raised) | `test_a_delivery_not_accepted_is_asked_again_and_logged_once[refused]`, `test_through_the_real_router_the_alert_is_posted_exactly_once[post]` |
| W-M5 | same | drop the `if not self._read_failed:` guard (warn every time) | `test_a_reading_that_raises_is_unavailable_keeps_the_alert_and_is_logged_once` |
| W-M6 | same | `_loop`: wait before the first `recheck` | `test_the_boot_lines_come_from_the_watch_s_first_reading` |
| W-M7 | same | delete `self._resolve(f"the reading's level is now {level}")` | `test_a_worse_reading_resolves_the_old_level_and_raises_the_new_one` |
| W-M8 | same | `wired = alerts is not None` (drop the router) | `test_the_watch_alerts_only_with_both_the_service_and_the_router[True-False]` |
| M-M1 | `__main__.py` | `_render_records_history`: `if not verbose: return []` before the alert-level `mark` | `test_the_boot_summary_names_a_stopped_history[False]` |
| M-M2 | same | delete the two `_records_line` lines in `_boot_runtime` | `test_the_boot_prints_the_records_history_lines_after_the_summary_and_before_ready` |
| M-M3 | same | `_records_history_boot_lines`: remove the `try`/`except` (keep the body) | `test_the_boot_lines_wait_a_bounded_time_and_never_raise` |
| S-M1 | `runtime.py` | `self.records_history_watch = await ...` -> `await ...` (no assignment) | `test_a_real_runtime_starts_the_watch_at_boot_and_stops_it` |
| S-M2 | `startup/shutdown.py` | delete the BF-1009 stop block | the same test |
| W-M9 | `records_history_watch.py` | delete `self._delivery_failed = True` | `test_a_delivery_not_accepted_is_asked_again_and_logged_once[refused]`, `[raised]` |
| W-M10 | same | delete `if not reading.complete and self._raised == RECORDS_HISTORY_KEYS[LEVEL_FAIL]:` and its `return` | `test_an_incomplete_reading_never_lowers_the_raised_level` |
| W-M11 | same | `recheck`: delete the `self._first_done.set()` after `self._last = reading` (the `finally` keeps its own) | `test_the_boot_lines_show_a_reading_whose_alert_is_still_on_its_way[False]`, `[True]` |
| B-M6 | `bridge_alerts.py` | `_records_commit_date`: `except (OverflowError, OSError, ValueError):` -> `except (OverflowError, ValueError):` | `test_a_commit_date_the_host_cannot_show_still_builds_the_alert[oserror]` |
| G-M1 | `ward_room_router.py` | the `return False` after `Bridge alert WR post failed` -> `return True` | `test_delivery_reports_whether_the_thread_was_posted`, `test_through_the_real_router_the_alert_is_posted_exactly_once[post]`, `test_a_post_that_raises_is_looked_up_and_counts_only_when_stored[not stored]` |
| G-M2 | same | the audit row's `except Exception:` -> `except ValueError:` | `test_a_failure_after_the_post_still_reports_it_posted[audit row]`, `test_through_the_real_router_the_alert_is_posted_exactly_once[audit row]` |
| G-M3 | same | the notification's `except Exception:` -> `except ValueError:` | `test_a_failure_after_the_post_still_reports_it_posted[notification]` |
| G-M4 | same | `deliver_bridge_alert`'s last line `return True` -> `return None` | `test_delivery_reports_whether_the_thread_was_posted`, `test_through_the_real_router_the_alert_is_posted_exactly_once[post]`, `[audit row]` |
| G-M5 | same | `if not await self._bridge_alert_thread_stored(channel.id, title, started):` -> `if True:` | `test_a_post_that_raises_is_looked_up_and_counts_only_when_stored[stored]`, `test_a_post_that_raises_after_its_commit_is_posted_once_through_the_real_ward_room` |
| G-M6 | same | in `_bridge_alert_thread_stored`, `except Exception:` -> `except AttributeError:` | `test_a_post_that_raises_is_looked_up_and_counts_only_when_stored[lookup raises]` |
| G-M7 | same | the `return any(...)` line: drop `t.author_id == "captain" and ` | `test_a_post_that_raises_is_looked_up_and_counts_only_when_stored[not stored]` |
| G-M8 | same | the `return any(...)` line: drop `t.title == title and ` | the same case |
| G-M9 | same | the `return any(...)` line: drop ` and t.created_at >= since` | the same case |
| G-M10 | same | `started = time.time()` -> `started = time.time() + 3600.0` | `test_a_post_that_raises_is_looked_up_and_counts_only_when_stored[stored]`, `test_a_post_that_raises_after_its_commit_is_posted_once_through_the_real_ward_room` |

Record this as the campaign of record: the base tree, and the sha256 of each of the eight source files and the three test files the campaign's manifest lists. A Builder whose files match does not repeat it. R1 changed the watch, `bridge_alerts.py`, the router and both test files, so the R1 campaign ran all 34 rows on the repaired tree. R2 changes only the router and the two test files: rerun G-M1 to G-M10 and W-M4 (its killer uses the `_WardRoom` double R2 extends). The other 29 rows carry over: their source files are byte-identical and no test they name is edited. Record the new hashes of the router and both test files.

## 8. Focused checks

| Slice | Who and when | Command |
|---|---|---|
| S1 | Builder, before commit 2 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf957_records_git_signal.py tests/test_ad801_doctor.py tests/test_bf892_spawn_env_guard.py tests/test_ad1346_admission_effect_census.py -q -n 0` |
| S5 (router) | Builder, after P-W1 to P-W3 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bridge_alerts.py tests/test_ad1195_eventlog_pair_freeze.py -q -n 0` |
| S2 to S5 | Builder, before commit 3 | `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1009_records_history_alert.py tests/test_bf957_records_git_signal.py tests/test_ad580_alert_feedback.py tests/test_bridge_alerts.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad1026_boot_verbosity.py tests/test_ad1152_agentic_correlation.py tests/test_ad1270a_startup_receipts.py tests/test_bf291_shutdown_field_absence.py tests/test_ad1270_working_memory_cognition.py -q -n 0` |
| Fitness | Builder, before commit 3 | `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_architecture_principles.py --check` |
| Ledger | Builder, commit 4 | `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check` |

## 9. The gate (main session only)

Merge the base into the candidate first, then run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1009 --receipt logs/gates/bf-1009.receipt.json`. The Builder never runs it. A red in `test_bf1009_*`, `test_bf957_*` or the subprocess census is a hard stop for the Architect.

## 10. PR body

- `Refs #1895` (never Closes).
- Base and head SHAs; the gate command, its receipt path and the receipt's totals.
- The mutation campaign of record: rows, the result of each, and the file hashes.
- One line: the doctor's output is unchanged (`tests/test_bf957_records_git_signal.py` passes with only its two patch targets moved).
- The AD-580 finding (`_should_emit` stamps before it checks), for its own BF (BF-1024, #1958).
- `WardRoomRouter.deliver_bridge_alert` now returns whether it posted, and logs rather than raises a failed notification or audit row after the post; every other caller ignores the value (section 15).
- A `create_thread` that raises after its commit counts as posted (the router looks the thread up); the root, `create_thread`'s unguarded tail after its commit, with the number of the BF-1009 wave's follow-up issue that holds it, and the item that carries it.
- Review round 1's finding 7, with the number of the BF-1009 wave's follow-up issue that holds it.
- **Captain action after the merge:** restart the vessel to load the watch. The live repository is clean since `64f2d005b`, so the quiet boot prints no records line, and no alert is expected. The Bridge alert reaches the Ward Room only when `bridge_alerts.enabled` is true in the configuration the vessel loads.

## 11. What this does not change

- AD-580's `_should_emit`, `_is_suppressed`, `dismiss_alert`, `resolve_alert` and `mute_alert`, and every other `check_*`.
- The store's git behaviour (`records_store.py`), BF-957's once-only warning, and the three thresholds and their descriptions.
- `probos doctor`'s text, outcomes and order (`records_git` after `disk`).
- `docs/development/config-reference.md`, the config profiles and the facade counts (no field is added).
- `finalize_startup` and the HXI. The Ward Room router's delivery changes only in its return value and in logging, not raising, a failed notification or audit row after the post (P-W1); the channel choice, the post, the notification and the audit row's category and event are unchanged (`tests/test_ad1195_eventlog_pair_freeze.py:134`). A `create_thread` that raises is looked up through `list_threads`, a read; a stored thread then gets its notification and audit row as any posted one. `ThreadManager.create_thread` itself is unchanged.

## 12. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), and the regenerated ledger pair.
- `docs/development/roadmap.md`: no row. Its Bug Tracker says "OSS bugs are tracked as GitHub issues" (:1133), and its table holds only bugs "filed but deliberately not fixed" (:1139).
- If a config field had been added, these would have changed: `config_models/knowledge.py`, `docs/development/config-reference.md` (`gen_config_reference.py --check`), `docs/development/config-profiles.yaml` (`check_config_profiles.py`, for a boolean flag), the `field_definitions` count in `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1270e2f_knowledge_models.py`, and the capture in `tests/test_ad1152_agentic_correlation.py` (BF-957's P2-10 and P2-12).
- GitHub (orchestrator, after the merge): a #1895 comment with the results, then the issue's closure.

## 13. Acceptance criteria

1. On a temporary repository with a stale `index.lock`:
   - the boot lines name the stopped history;
   - one ALERT is delivered and stays raised across rechecks;
   - after the lock is removed and a commit succeeds, the key is resolved through AD-580.
2. The alert's lines equal `probos doctor`'s for the same repository, and the doctor's output is unchanged.
3. The pre-conditions and a failed or slow reading raise nothing and resolve nothing. A part not read raises nothing, resolves nothing and never lowers the raised level; the parts that were read may raise (a stale lock with git missing raises `stopped`).
4. No path removes a lock or commits; no test touches live data or the network.
5. A key counts as raised only when `deliver_bridge_alert` returns True. A refused or raising delivery is logged once and asked again at the next recheck; a failed notification or audit row after the post never makes the alert post twice (one test through the real router); a `create_thread` that raises after its commit counts as posted, and the alert is posted once (one test through the real Ward Room on a temporary database).
6. The boot lines show the first reading while its alert is still being delivered, in both modes.
7. A commit date the host cannot show still builds the alert, on every platform.
8. Every mutation row of section 7 is killed by the test it names.
9. The census counts are System 20, OutsideRuntime 5 and 40 launches; architecture fitness and `gen_ad_ledger.py --check` pass.
10. One canonical gate is green, with its receipt.
11. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-11-28, main `3e286500`; re-verified 2026-11-29, main `a787a618`: see "Revised by")

```
Read src/probos/doctor/checks/records_git_check.py (whole, 183 lines)
  1-13 docstring   17-28 imports   30-39 _GIT_READ_TIMEOUT_S, _RANK, _HEADLINE, _Part   42-51 _git_read_sync
  54-58 _first_line   61-84 _lock_part   87-125 _git_parts   128-136 _inspect   139-179 _RecordsGitCheck.run   182 register_check
Grep src/probos/doctor/protocol.py  14-19 CheckOutcome(Enum) OK="ok" WARN="warn" FAIL="fail"   23-38 CheckResult(outcome, message, remediation, detail)
Read src/probos/bridge_alerts.py
  19 from typing import Any, Callable   23-25 _NIGHT_ORDERS_*   34-38 AlertSeverity INFO/ADVISORY/ALERT   41-54 BridgeAlert fields
  69-100 __init__ (clock, cooldown, resolve_clean_period, _recent, _dismissed, _resolved, _muted, _last_detected)
  102-117 _should_emit: :106 stamps _last_detected, :108 then _is_suppressed   127-156 _is_suppressed   158-177 dismiss/resolve/mute/unmute
  179-204 list_suppressed   206-223 find_matching_keys   849-878 check_cascade_risk (ends self._record(a); return [a])   880 get_recent_alerts
Grep "    def " bridge_alerts.py -> check_* at 227 320 359 392 432 483 524 554 583 617 651 676 710 795 849
Read src/probos/ward_room_router.py 1203-1249 deliver_bridge_alert: ship channel unless INFO+department; notify action_required (ALERT) / info (ADVISORY)
Read src/probos/dream_adapter.py 224-253: check_vitals and check_llm_health run in on_post_dream
Read src/probos/startup/communication.py 580-590: BridgeAlertService built when config.bridge_alerts.enabled and ward_room
Grep config_models/emergence.py 108-115 BridgeAlertConfig enabled=False cooldown 300 resolve_clean_period 3600; config/system.yaml 934-935 enabled: true
Read src/probos/runtime.py 159 if TYPE_CHECKING   179-180 bridge_alerts / capability_request imports   513-515 annotations   1118-1119
  2256-2259 data_dir property   3449 self.bridge_alerts = comm.bridge_alerts   3734-3745 finalize result, then BF-906
  239-248 _platform_data_dir honours PROBOS_DATA_DIR; tests/conftest.py 17-18 sets it
Read src/probos/startup/finalize.py 4215 ward_room_router = None   5622-5638 WardRoomRouter   6930-6939 FinalizationResult
Read src/probos/startup/shutdown.py 874 async def shutdown   1693-1702 transcript reaper stop, then _stop_working_memory_cognition
Read src/probos/__main__.py 64-68 TYPE_CHECKING   522-564 _render_boot_summary   567 _boot_runtime   658-680 start, summary, ready, notices
  687 _boot_and_run (shell) and 818 serve both call _boot_runtime   330, 760 local "from rich.markup import escape"   61 ProbOSRuntime import
Read src/probos/startup/cognitive_services.py 634-654: RecordsStore when records.enabled, path via resolve_records_repo_path
Read src/probos/config.py 2659-2667 resolve_records_repo_path   config_models/knowledge.py 317-322 RecordsConfig enabled/auto_commit True; 356-379 thresholds
Read src/probos/knowledge/records_store.py 866 write_entry awaits _commit   2003-2006 _warn_git_once
Read tests/test_bf957_records_git_signal.py 35-39 _git  50-55 _plant_lock  93-110 _isolate_git  552-728 doctor tests; 657, 677 patch targets
Read tests/fixtures/ad1346_effect_census.py 56 OUTSIDE_RUNTIME  129-145 System rows  146-152 OutsideRuntime rows
Read tests/test_ad1346_admission_effect_census.py 216-223 counts   275-290 EC5, EC6
Read tests/test_bf892_spawn_env_guard.py 82-105 TRUSTED_ENV_SITES (96 records_git_check, 101 records_store)
Read tests/test_ad1152_agentic_correlation.py 343-347   tests/test_ad580_alert_feedback.py 113-131, 156-167
Read tests/test_ad1270a_startup_receipts.py 402-461 (MagicMock runtime and config run finalize_startup), 561-571 a real boot in tmp_path
Grep finalize_startup( tests -> 13 calls in 5 files
Grep scripts/run_test_gate.py 1113-1138 preflight phases; scripts/check_architecture_principles.py 187-188 SRP limits
Grep docs/development/architecture-baseline.yaml 332-339 BridgeAlertService frozen with triggers lines, methods
Grep scripts/gen_ad_ledger.py 130-131 status words, re.IGNORECASE   docs/development/roadmap.md 1133, 1139
git ls-files --eol: all 15 touched tracked files i/lf w/crlf   tests/__init__.py exists
gh issue view 1760 -> CLOSED (last comment: the 2026-11-28 repair)   gh issue list "BF-1009 in:title" -> #1895 only
R1, re-verified 2026-11-29 on the staged tree 70fee374 (HEAD 94d73b56):
Read src/probos/ward_room_router.py 1203-1249 deliver_bridge_alert -> None: returns at 1208 (no ward room), 1218 (no channel), 1232 (post failed, warning 1231); notify 1238 and event_log.log 1245 unguarded
Read src/probos/records_history_watch.py 123-148 recheck (_first_done set only in finally, 148)   156-173 _apply (171 await deliver, 172 _raised)   191-225 start_records_history_watch (router: Any)
Read src/probos/bridge_alerts.py 33-34 URL constant   111-126 _should_emit   136-165 _is_suppressed   899-932 check_records_history (914 time.gmtime)
Read src/probos/__main__.py 568-569 _BOOT_RECORDS_WAIT_S = 5.0   601-616 _records_history_boot_lines (611 wait_first_reading)
Read src/probos/knowledge/records_git_reading.py 42-45 LEVEL_*, _RANK   69-103 RecordsGitPart(level, line, remediation, read), alert_level, complete
Read src/probos/ward_room_router.py 47-64 __init__ (keyword-only; notify_fn, proactive_loop optional)   35 logger = logging.getLogger(__name__)
Read src/probos/startup/finalize.py 5622 the router is built only when runtime.ward_room is set
Read tests/test_ad1195_eventlog_pair_freeze.py 134 the router's row; 235-301 _Visitor (NodeVisitor: a call inside try is visited)
Read tests/test_bridge_alerts.py 264-417 TestAlertDelivery (real WardRoomRouter, MagicMock(spec=...) collaborators)
Grep docs/development/architecture-baseline.yaml 332, 1012: BridgeAlertService, WardRoomRouter frozen on lines and methods (debt); no growth cap in check_architecture_principles.py
git ls-files --eol src/probos/ward_room_router.py tests/test_bridge_alerts.py -> i/lf w/crlf
R2, re-verified 2026-11-29 on the staged tree ef8db88d (HEAD 2812db24):
Read src/probos/ward_room/threads.py 430-509 create_thread: created_at = time.time() 477, INSERT 484, credibility 495, commit 500, then the unguarded self._emit(WARD_ROOM_THREAD_CREATED) 503; the firewall rewrites only body (466-471), so the title is stored unchanged
Grep threads.py: 552 PEER_REPETITION_DETECTED emit, 571 _check_cascade_risk, 574 _check_echo_trace, unguarded at the call; they delegate to ward_room/_helpers.py check_and_alert_cascade_risk and check_and_trace_echo, whose bodies sit in try/except Exception (69-82 and 105-182), so an Exception there is logged and dropped while asyncio.CancelledError propagates; the unguarded emits are at 503 and 552; 519 and 578 are the guarded mention dispatch and episodic store
Read src/probos/protocols.py 47-49 EventEmitterMixin._emit calls emit_event unguarded; ward_room/service.py 47 WardRoomService(EventEmitterMixin), 137-159 one connection shared by MessageStore, ChannelManager and ThreadManager
Read src/probos/ward_room/threads.py 244-273 list_threads(channel_id, limit=50, ...): pinned first, then last_activity DESC; rows carry author_id, title, created_at; service.py 354-358 the public wrapper
Read src/probos/ward_room_router.py 1203-1264 deliver_bridge_alert: the post 1227-1235, the except returning False 1236-1238; 12 import time
Read src/probos/records_history_watch.py 187-221 _apply: nothing awaited between the delivery's return (206) and self._raised (220)
Grep src "\.create_thread\(" -> 37 in 24 files; R3: two of them (threads/agent_group_chat.py:220, routers/threads.py:255) call the synchronous ChatThreadStore.create_thread (threads/__init__.py:275), so the Ward Room's are 35 in 22 files: 34 calls in 21 files plus the delegation at ward_room/service.py:429
Grep scripts/check_architecture_principles.py 51-58: srp-size compares the trigger set, not counts; architecture-baseline.yaml 1012-1016 WardRoomRouter already [lines, methods]
Probe (orchestrator; real WardRoomService on a temporary database, real router, the watch): a raising thread-created listener gave 1 thread and the key unraised, then 2 threads at the next recheck
```

## 15. Absence Verified (2026-11-28)

```
CLAIM: bridge_alerts.py has no records or git check today
RUN:   Grep -i "records|git" src/probos/bridge_alerts.py
FOUND: no matches
HOLDS: yes

CLAIM: only _should_emit calls _is_suppressed, after stamping the detection
RUN:   Grep "_is_suppressed\(|_last_detected" src
FOUND: bridge_alerts.py:106 (stamp), :108 (the only call), :127, :146, :193, :217
HOLDS: yes -- a resolved key re-checked through _should_emit always sees a gap of 0

CLAIM: resolve_alert is called only from operator surfaces
RUN:   Grep "resolve_alert\(" src tests
FOUND: commands_alert.py:90, :96; routers/system.py:813; tests/test_ad580_alert_feedback.py only
HOLDS: yes

CLAIM: nothing in the runtime reads the three thresholds today
RUN:   Grep "git_lock_stale_minutes|git_uncommitted_warn_paths|git_last_commit_warn_hours" src
FOUND: config_models/knowledge.py:357, 365, 373; doctor/checks/records_git_check.py only
HOLDS: yes

CLAIM: no alert state beyond the AD-580 maps and the log ring
RUN:   Grep "acknowledged|active" src/probos/bridge_alerts.py ; Read BridgeAlert (41-54)
FOUND: comment :151 and two detail strings (:515, :761); BridgeAlert has no state field
HOLDS: yes -- "raised" is a delivered thread and notification; "resolved" is _resolved

CLAIM: the doctor's remediation does not mention #1760
RUN:   Grep "1760" src
FOUND: no matches
HOLDS: yes -- RECORDS_OPERATOR_STEPS_URL is new

CLAIM: no test reads the doctor module's text or private names
RUN:   Grep "records_git_check" tests ; Grep "_HEADLINE|_RANK\b|_Part\b|_GIT_READ_TIMEOUT_S" src tests
FOUND: the census rows, the BF-892 row and test_bf957:657, :677; the private names only inside records_git_check.py
HOLDS: yes

CLAIM: BF-1009 and the new module names are unused
RUN:   git log --all --format=%s --grep=BF-1009 ; Grep "BF-1009|records_history_watch|records_git_reading" (repo, !logs)
FOUND: no commits, no files
HOLDS: yes

CLAIM (R1): no caller reads deliver_bridge_alert's return value, and no router double reaches the watch
RUN:   Grep "deliver_bridge_alert" src ; Grep "deliver_bridge_alert" tests
FOUND: src: dream_adapter.py 206 219 241 251 266 and runtime.py 2217 4969 7053 (create_task arguments); ward_room/_helpers.py:40, counselor.py 2287 2637, proactive.py 4073 4088 4103 5303, threshold_alerts.py:238 (await statements); finalize.py:6277 passes the bound method to DreamAdapter. tests: AsyncMock or SimpleNamespace doubles on MagicMock runtimes that are never started (test_ad576, test_bf923, test_bf920, test_ad695, test_counselor_*); test_bridge_alerts.py 306 358 409 ignore the value
HOLDS: yes -- -> bool is compatible with every caller; the watch takes the router at start_records_history_watch (runtime.py:3752), reached only by real runtimes

CLAIM (R2): nothing in the Ward Room rolls back a pending write
RUN:   Grep "rollback" src/probos/ward_room
FOUND: no matches
HOLDS: yes -- a row whose commit raised stays visible on the shared connection and is stored by its next commit

CLAIM (R2): only the watch's loop runs a recheck, and only the watch builds a records-history alert
RUN:   Grep "\.recheck\(" src ; Grep "check_records_history\(" src
FOUND: records_history_watch.py:232 (identity.py 660, 1332 are _transfer_marks.recheck, unrelated); bridge_alerts.py:913 (def), records_history_watch.py:60 (protocol), :203 (the call)
HOLDS: yes -- a stored thread with the alert's title, created since the post began, is this post's

CLAIM (R2): AD-580's state is not persisted
RUN:   Grep "json|_path|save|load|sqlite" src/probos/bridge_alerts.py
FOUND: :26, a comment
HOLDS: yes -- a restart while the level holds posts it once more (section 16)

CLAIM (R2): no other test makes the real router's create_thread raise
RUN:   Grep "create_thread = AsyncMock\(side_effect|create_thread.side_effect" tests
FOUND: test_ad475_ready_room.py:132 and test_bf921_counselor_event_delivery.py:657, :665 (neither builds a WardRoomRouter); test_bridge_alerts.py:432
HOLDS: yes
```

## 16. Prior Art and Blind Spots

- **Prior art.** Internal sources: AD-410 and AD-580 (`bridge_alerts.py`), BF-957 (#1760), and AD-1026 DD-2 (a degraded pool surfaces in the collapsed summary) and DD-4 (the notice pointer). External sources, bounded to two searches:
  - Prometheus Alertmanager notifies on a change (a new firing or a resolution) at each group interval, and repeats a firing alert after `repeat_interval` (default 4h) ([configuration](https://prometheus.io/docs/alerting/latest/configuration/)). **Absorbed:** notify on a change of level, not on each evaluation. **Deferred:** the repeat, because #1895 asks for a single raise; the boot line repeats the reminder on every boot.
  - Nagios damps flapping with high and low thresholds over recent state changes ([flapping](https://support.nagios.com/kb/article/nagios-core-detection-and-handling-of-state-flapping-378.html)). **Adapted:** AD-580's clean period is the damper, measured from the previous raise.
  - `docs/research/reference-projects.md` was not consulted: this is a BF, not capability work (date used: 2026-11-28).
- **Blind spots covered:**
  - the subprocess census and BF-892 rows that the move changes;
  - AD-580's stamp-before-check, which would have kept a recurrence silent;
  - a git failure turning into an alert about the alert;
  - MagicMock finalization rigs that would keep a loop alive;
  - Rich markup in a repository path (`escape`);
  - the ledger's status words, matched without regard to case;
  - the store's own short-lived lock (under 10 minutes is OK).
- **Considered, deferred:** a recovery notice in the Engineering channel when the alert resolves; a daily repeat while the history stays stopped; repairing AD-580's `_should_emit` (its own BF); naming the alert in the doctor's text. From R1, in the BF-1009 wave's follow-up issue: one ring-log entry per refused delivery (`check_records_history` records before the router answers, as every `check_*` does); no time bound on the delivery (a timed-out post that commits later would be posted twice); review round 1's finding 7 (an unlocked, refresh-needed snapshot case for `GIT_OPTIONAL_LOCKS=0`).
- **R2, the seam between `create_thread` and the raised key:**
  - a stored thread the lookup misses (the lookup raises, the wall clock steps back between the post's start and the insert, or 50 pinned or more recently active threads hide it from `list_threads`' first page) is asked again and posted twice, as before R2; injected or clock-step reach;
  - a post whose INSERT ran but whose commit raised is seen on the Ward Room's shared connection and counts as posted; the next commit there stores it; if the process exits first, the thread is lost while the key counts as raised for that run, and the next boot raises it again; injected reach;
  - a restart while the level holds posts it once more: the watch and AD-580's maps live in memory, so a mute or dismissal does not survive the restart either; ordinary reach, one post per boot, like the boot line;
  - `stop()` during a delivery cancels it (`CancelledError` is no `Exception`): no lookup and no retry in that run;
  - nothing is awaited between the delivery's return and `self._raised`, and only `_loop` runs `recheck`, under `_recheck_lock`: no second post within a run.
- **Root, for the wave's follow-up issue:** `ThreadManager.create_thread` emits its thread-created event and `PEER_REPETITION_DETECTED` after its commit without a guard (`ward_room/threads.py:503`, `:552`, through `EventEmitterMixin._emit`; `_check_cascade_risk` and `_check_echo_trace` also run there, but their `_helpers.py` bodies catch `Exception` and let `asyncio.CancelledError` propagate), so each of its 34 callers in 21 files sees a stored thread as a failure (a Captain's API post can answer 500 for a stored thread). Its reach is injected only: the runtime's emitter logs and swallows a failing listener (`runtime.py:2025-2027`, BF-639), so a failing listener does not reach it. An idempotency key on `create_thread`, the usual remedy for a retried write, belongs there; R2's lookup stays as the router's own check.
- **Unverified here:** which process runs the live vessel (`probos` and `probos serve` both go through `_boot_runtime`), and whether the configuration it loads enables Bridge Alerts.
