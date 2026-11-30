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
