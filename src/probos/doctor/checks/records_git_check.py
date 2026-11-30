"""BF-957: is Ship's Records' git history still growing?

Three readings of the records repository: an ``index.lock`` at least ``records.git_lock_stale_minutes`` old
(FAIL: every git add and commit fails while it remains), more uncommitted paths than
``records.git_uncommitted_warn_paths`` (WARN), and a last commit at least ``records.git_last_commit_warn_hours``
old while uncommitted paths exist (WARN).

BF-1009: the readings, their lines and the repository's pre-conditions live in
``probos.knowledge.records_git_reading``, which the records-history watch (``probos.records_history_watch``) reads
too, so the Bridge alert and this check report one repository the same way. This check keeps its own result for
each pre-condition, and its output is unchanged. Like the reading, it writes nothing, takes no lock and removes
nothing: removing a lock stays the operator's decision once no git process uses the repository.
"""

from __future__ import annotations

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


@dataclass(frozen=True)
class _RecordsGitCheck:
    name: str = "records_git"

    async def run(self, ctx: DoctorContext) -> CheckResult:
        records = getattr(ctx.config, "records", None) if ctx.config is not None else None
        if records is None:
            return CheckResult(
                outcome=CheckOutcome.WARN,
                message="Ship's Records git: not checked, because the configuration did not load",
            )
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


register_check(_RecordsGitCheck())
