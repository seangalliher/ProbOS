# AD-1373 (#1906), slices 1 and 2: a lane claims a GitHub issue before building it; with BF-1039 (#2043) slice 1, the main lane trims for another lane

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 (read-only consult, saved by the orchestrator)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-10 -- amendment for AD-1373 review round 1: R1 to R6, S-1 (a lane racing itself) and the sibling sweep (read-only consult, saved by the orchestrator)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-10 -- amendment for AD-1373 review round 2: F1 to F6 (D10 one check per answer, no token posted, every worktree read, the staged takeover, the exit-3 wording) (read-only consult, saved by the orchestrator)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-10 -- amendment for AD-1373 review round 3: R3.1 to R3.6 (worktrees read before the ref, so an unborn checkout is read; the scratch fixture pins `XDG_CONFIG_HOME`; bare-with-HEAD and empty-branch worktree records refused; the double answers a bad issue path as gh does; the worktree prose; exit 2 in the profile) (read-only consult, saved by the orchestrator)
**Status:** Ready to build from main `d9ef9caf`. All line cites are at that commit.
**Number:** AD-1373, allocated by #1906's title; BF-1039, allocated by #2043's title. This contract allocates none. `scripts/ad_ceiling.py` ran here: CEILING AD-1431, NEXT AD-1432.
**Dependencies:** none. BF-1048 (#2119) is in flight and shares only `PROGRESS.md` and `DECISIONS.md` (see section 16).
**Estimated tests:** 1 new file, `tests/test_ad1373_issue_claim.py`: 48 functions, 95 cases (47 and 94 after commit 1). `tests/test_standing_orders_layout.py` gains 1 owner, 3 procedure needles, 2 trim rules and 2 planted cases.

---

## 1. Problem

Two Copilot lanes (main and HXI) work one GitHub queue. Nothing on GitHub records which lane holds an issue (section 15 A1 to A3). The profile's selection rules (`.github/agents/orchestrator.agent.md:93-94`, `:127`, `:131-138`) never skip another lane's issue; only the Captain's direction notes keep the lanes apart. A crashed lane leaves no trace on its issue, and the Captain cannot see from GitHub who holds what.

BF-1039: **Session Log Trim** (`:194-202`) reads only this session's `trim_due`. The status file's `extra[]` holds the HXI lane's log size. The HXI lane may not request a trim (its handoff, `d:/ProbOS/logs/orchestrator-speech-handoff.md:39-40`), and the watcher trims an extra session only inside main's trim (`trim-watch.ps1:1136-1139`). So a due HXI log waits for the Captain (2026-12-04).

## 2. Solution

- **The script.** `scripts/issue_claim.py` (standard library only) records a claim as an issue comment whose first line is a `probos-claim v1` marker. Commands: `claim`, `check`, `heartbeat`, `release`, `list`, each with `--json`.
- **Who holds an issue** is the fold of its trusted markers in creation order.
- **Standing orders.** The profile gains **Claims** (the lane table, when to claim, selection, heartbeat, release, takeover, exit codes). Three existing places point to it. CLAUDE.md points a Claude Code queue session to it.
- **BF-1039 S1.** Session Log Trim counts a due `extra` entry as this session's own and keeps this session's `session_id` in the request. The addendum names the other lane and the restart risk.

Rejected:
- `claimed:<lane>` labels: a repository change per lane, and a second record of the same state.
- Assignees: one account for every lane.
- Project #2 Status: a second record, part of the queue only, and it needs the `project` scope.
- "The latest claim comment wins": two lanes claiming at once would both believe they hold it.
- A session id in the marker: a restart would look like a new holder.
- Keeping a claim through a park: it would go stale after 6 hours anyway.

## 3. Decisions

- **D1. The marker.**
  - Held: `probos-claim v1 lane=<lane> state=held branch=<branch> since=<UTC Z> heartbeat=<UTC Z>`, plus ` took_over=<lane>` on a takeover.
  - Released: `probos-claim v1 lane=<lane> state=released branch=<branch> since=<Z> released=<Z> reason=<closed|parked|abandoned|moved|lost>`.
  - A record must have exactly these fields, no duplicates, a known lane, a branch matching `[A-Za-z0-9._/-]+` with nothing token-shaped (`_is_branch`), and valid times. The line's format is unchanged.
- **D2. Trust.** A comment counts only when its `author_association` is `OWNER`, `MEMBER` or `COLLABORATOR` (the repository is public) and the marker is its whole first line. A quote, fence, indent or mention is not a claim. A trusted hand-written marker is a claim: the Captain's manual override.
- **D3. The fold.** Markers are sorted by `(created_at, id)`. A held marker claims a free issue. A held marker with `took_over` equal to the holder replaces it. The holder's released marker frees the issue, unless its reason is `lost`: a `lost` marker frees nothing, since it carries the holder's own lane when two sessions of one lane claim at once. Every other marker is ignored.
  - `claim` posts, re-reads and, if it does not hold the issue, edits its comment to `reason=lost` and exits 3.
  - If the re-read shows the issue unclaimed, `claim` exits 1.
- **D4. Stale.** A claim is stale when `now - heartbeat > 6 h` (`STALE_AFTER`). `heartbeat` replaces the marker line of the holder's comment in place, keeping `since` and `took_over`; `--branch` moves the claim to another branch.
- **D5. Takeover.** Only a stale claim, and only with `--takeover`. The branch check runs on this host:
  - any worktree holding the branch has changes, untracked files included whatever its `status.showUntrackedFiles`: refused, exit 5. The worktrees are read first, whether or not the branch has a ref (a branch checked out with no commit yet has none), and a takeover is allowed only after every worktree holding the branch has been read; the first with changes refuses at once. Two worktrees can hold one branch (`git worktree add --force`, `git switch --ignore-other-worktrees`);
  - no local branch (`rev-parse --verify --quiet` exit 1, empty stderr) and no changed worktree: allowed, recorded; the commit count is skipped;
  - a commit on no remote branch: refused, exit 5;
  - a git failure, or a git answer not of the shape git documents (`rev-parse` exit 1 with a diagnostic, such as a broken ref, or exit 0 without a 40- or 64-hex object id; a count that is not ASCII digits; a worktree record `_worktree_record` refuses; status lines not of the form `XY <path>`): exit 1. A missing branch is `rev-parse --verify --quiet` exit 1 with an empty stderr.

  The takeover comment records the old lane, branch, heartbeat and the check. The check does not look for stashes, ignored files, or commits reachable only from a detached HEAD; the profile has the taking lane read the old lane's handoff first.
- **D6. Exit codes.** 0 done, free or held by this lane; 1 GitHub or git unreadable (never "free"); 2 usage; 3 another lane holds it, or the claim lost its race to an earlier claim (another session of this lane included); 4 another lane's claim is stale; 5 takeover refused by the branch check; 6 this lane does not hold it.
- **D7. `list`.** Finds candidates with `gh issue list --state open --search '"probos-claim" in:comments'` (limit 1000; a full page is refused as truncated), then folds each candidate's comments. Search can lag a fresh claim; `check` reads the issue itself.
- **D8. No token printed or posted.** The script never runs `gh auth` and reads no token variable. All output goes through `_say`, which redacts `gh[pousr]_...` and `github_pat_...` strings. Usage errors, which echo the bad argument, pass the same redaction (`_Parser.error`); an unexpected exception is exit 1 through `_say`; a `--note` is redacted before it is posted. A token-shaped `--branch` is exit 2 and a marker whose branch is token-shaped is not a claim, so no marker field carries one. A heartbeat redacts the text it copies from the holder's comment (GitHub keeps the earlier body in the edit history). `GitHub.post` and `GitHub.edit` refuse a body that still holds a token-shaped string (`_outbound`, exit 1, nothing written); the only text not checked before that is a worktree path in a takeover comment.
- **D9. BF-1039 S1.**
  - A due `extra` entry counts as this session's `trim_due`.
  - The request's `session_id` is the file's top-level one.
  - The addendum names the entry's `folder` and `size_mib`, and says the restart ends any turn that lane has running. The reason: the watcher checks only that this session is idle (`trim-watch.ps1:193-207`, `:1881-1887`) until #2043 S2.
- **D10. One check per answer (review round 2).** Each `gh` and `git` answer passes one named check before it is used: `_is_comment` (all four keys; an `_is_id` id; `created_at` as `YYYY-MM-DDTHH:MM:SSZ`; a string or null body), `_is_search_row`, `_comment_id`, `_OID`, `_DIGITS`, `_worktree_record`, `_is_status`. `_is_id` is a positive JSON integer and excludes `true`. Any other shape exits 1 and never reads as free or clean; a git label or status line git does not document refuses a takeover rather than being skipped.

## 4. What reads the change

| Reader | What it reads |
|---|---|
| Both Copilot lanes (the profile) | **Claims**; the scope, ordering and progress pointers; Session Log Trim |
| A Claude Code queue session | the CLAUDE.md paragraph |
| `tests/test_standing_orders_layout.py` | owners (`:65-85`), procedure needles (`:101-132`), the duplicate-sentence check over GOVERNED (`:50`, `:384-396`), pointer paths (`:774-786`), trim rules and planted cases (`:654-768`) |
| `tests/test_ad1391_s5_standing_orders.py` | the profile and CLAUDE.md (`:24-25`, `:86-90`) |
| `tests/test_run_test_gate.py::test_the_default_worker_count_is_the_measured_twelve` | the profile (`:272-273`) |
| The gate's test census | picks up the new test file automatically (`run_test_gate.py:1370-1396`) |
| CI shards | weigh an unknown file by its node count (`scripts/ci_shards.py:219`) |

## 5. Builder

None. Section 6 is complete. Apply the blocks in order; each SEARCH occurs exactly once in its file at base `d9ef9caf` after the earlier blocks of this contract. Index line endings are LF.

## 6. Implementation

### Section 1 (commit 1, AD-1373 S1): `scripts/issue_claim.py`

CREATE: `scripts/issue_claim.py`
```python
"""AD-1373 (#1906): a lane claims a GitHub issue before building it.

Several orchestrator lanes work one GitHub issue queue. A lane claims an issue before its
first build step, skips an issue another lane holds, keeps its claim alive with a heartbeat,
and releases it on closure, park, abandon or a move. The record is a comment on the issue
whose first line is a claim marker:

    probos-claim v1 lane=main state=held branch=fix/x since=2026-12-10T00:20:00Z heartbeat=2026-12-10T00:20:00Z
    probos-claim v1 lane=main state=released branch=fix/x since=2026-12-10T00:20:00Z released=2026-12-10T03:00:00Z reason=closed

A takeover's marker adds ``took_over=<lane>``. Who holds an issue is the fold of its markers
in creation order (``holder_of``): a held marker claims a free issue; a held marker naming the
holder in ``took_over`` replaces it; the holder's released marker frees the issue unless its
reason is ``lost``; every other marker is ignored. Of two claims made at once, the earlier
comment wins, and the later claimant marks its own comment released (``lost``). A ``lost``
marker frees nothing, so a lane that races itself (two sessions under one lane name) keeps its
earlier claim. A heartbeat edits the holder's marker line in place.

Only a comment by the repository's owner, a member or a collaborator counts (the repository is
public), and only when the marker is its whole first line, so a quote or a mention is not a
claim. A source that could not be read is never taken for a free issue or a clean branch, as in
``ad_ceiling.py``: a failed ``gh`` or ``git`` call, or an answer of a shape the script does not
read, exits 1. Each answer has one check: ``_is_comment`` and ``_is_search_row`` (an id or issue
number is a positive JSON integer, never ``true``; ``created_at`` is ``YYYY-MM-DDTHH:MM:SSZ``),
``_comment_id`` (an edit answered for another comment fails too), ``_OID`` and ``_DIGITS`` for
``rev-parse`` and ``rev-list``, and ``_worktree_record`` and ``_is_status`` for the shapes git
documents. The script runs ``gh`` on the lane's existing login, never asks ``gh`` for a
credential, and redacts anything token-shaped from what it prints, usage errors included. A
token-shaped ``--branch`` is a usage error and a marker carrying one is not a claim; a note and
the text a heartbeat copies are redacted; ``GitHub.post`` and ``GitHub.edit`` refuse any body
that still holds a token-shaped string (exit 1), so none is posted.

Exit codes: 0 done, held by this lane or free; 1 GitHub or git could not be read or written;
2 usage; 3 held by another lane, or this claim lost its race to an earlier claim (another
session of this lane included); 4 another lane's claim is stale; 5 takeover refused by the
branch check; 6 this lane does not hold the issue.

Usage, from the lane's worktree:
    python scripts/issue_claim.py claim 1906 --lane main --branch fix/ad-1373-claims
    python scripts/issue_claim.py check 1906 --lane hxi
    python scripts/issue_claim.py heartbeat 1906 --lane main
    python scripts/issue_claim.py release 1906 --lane main --reason closed
    python scripts/issue_claim.py list --json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, NoReturn

LANES: tuple[str, ...] = ("main", "hxi")
STALE_AFTER = timedelta(hours=6)
RELEASE_REASONS: tuple[str, ...] = ("closed", "parked", "abandoned", "moved")
LOST = "lost"
TRUSTED_ASSOCIATIONS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})
SEARCH_LIMIT = 1000

EXIT_OK = 0
EXIT_UNREADABLE = 1
EXIT_HELD = 3
EXIT_STALE = 4
EXIT_BRANCH_WORK = 5
EXIT_NOT_HOLDER = 6

_PREFIX = "probos-claim v1"
_MARKER_LINE = re.compile(r"probos-claim v1((?: [a-z_]+=[^\s=]+)+)[ \t]*(?:\r?\n|\Z)")
_FIELD = re.compile(r" ([a-z_]+)=([^\s=]+)")
_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
_BRANCH = re.compile(r"[A-Za-z0-9._/-]+")
_TOKEN = re.compile(r"(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]+")
_OID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
_DIGITS = re.compile(r"[0-9]+")
_STATUS_LINE = re.compile(r"[ MTADRCU?!]{2} .+")
_WORKTREE_KEYS = frozenset({"HEAD", "branch", "detached", "bare", "locked", "prunable"})
_COMMENT_KEYS = frozenset({"id", "body", "created_at", "author_association"})
_HELD_FIELDS = frozenset({"lane", "state", "branch", "since", "heartbeat"})
_RELEASED_FIELDS = frozenset({"lane", "state", "branch", "since", "released", "reason"})

Runner = Callable[[Sequence[str], str | None], tuple[int, str, str]]


class ClaimError(Exception):
    """GitHub or git could not be read or written. It never means an issue is free."""


@dataclass(frozen=True)
class Marker:
    """One claim record: the parsed first line of a trusted comment."""

    comment_id: int
    created_at: str
    lane: str
    state: str
    branch: str
    since: str
    heartbeat: str | None = None
    took_over: str | None = None
    released: str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class Holding:
    """The lane holding an issue and the comment whose marker gave it the claim."""

    lane: str
    branch: str
    since: str
    heartbeat: str
    comment_id: int


@dataclass(frozen=True)
class Outcome:
    """What one command did, as printed: its exit code, a result word, a message, the holder it saw."""

    command: str
    issue: int | None
    lane: str | None
    exit_code: int
    result: str
    message: str
    holder: dict[str, Any] | None = None
    holdings: list[dict[str, Any]] | None = None


def _stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime(_TIME_FORMAT)


def _parse_time(value: str) -> datetime | None:
    if not _TIME.fullmatch(value):
        return None
    try:
        return datetime.strptime(value, _TIME_FORMAT).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def redact(text: str) -> str:
    """``text`` with every token-shaped string replaced by ``[redacted]``."""
    return _TOKEN.sub("[redacted]", text)


def _is_branch(value: str) -> bool:
    """True for a branch a marker may carry: ``_BRANCH`` characters and nothing token-shaped, since it is posted."""
    return _BRANCH.fullmatch(value) is not None and _TOKEN.search(value) is None


def _outbound(body: str) -> str:
    """``body`` as it may be written to GitHub; a body still holding a token-shaped string raises."""
    if _TOKEN.search(body):
        raise ClaimError("refused to write a comment holding a token-shaped string")
    return body


def _one_line(text: str) -> str:
    return " ".join(text.split())


def held_line(lane: str, branch: str, since: str, heartbeat: str, took_over: str | None = None) -> str:
    """The marker line of a held claim."""
    line = f"{_PREFIX} lane={lane} state=held branch={branch} since={since} heartbeat={heartbeat}"
    return line if took_over is None else f"{line} took_over={took_over}"


def released_line(lane: str, branch: str, since: str, released: str, reason: str) -> str:
    """The marker line of a released claim."""
    return f"{_PREFIX} lane={lane} state=released branch={branch} since={since} released={released} reason={reason}"


def parse_marker(comment: Mapping[str, Any]) -> Marker | None:
    """The claim record in ``comment``, or None when the comment is not one.

    A record is a comment by the repository's owner, a member or a collaborator whose whole
    first line is a valid marker. A quoted, fenced, indented or mid-text marker never starts
    the body, so it is not a record.
    """
    if comment.get("author_association") not in TRUSTED_ASSOCIATIONS:
        return None
    body, comment_id, created_at = comment.get("body"), comment.get("id"), comment.get("created_at")
    if not isinstance(body, str) or not isinstance(comment_id, int) or not isinstance(created_at, str):
        return None
    match = _MARKER_LINE.match(body)
    if match is None:
        return None
    pairs = _FIELD.findall(match.group(1))
    fields = dict(pairs)
    if len(fields) != len(pairs):
        return None
    state = fields.get("state")
    if state == "held":
        required, allowed = _HELD_FIELDS, _HELD_FIELDS | {"took_over"}
    elif state == "released":
        required, allowed = _RELEASED_FIELDS, _RELEASED_FIELDS
    else:
        return None
    if not required <= set(fields) or not set(fields) <= allowed:
        return None
    lane, branch, took_over, reason = fields["lane"], fields["branch"], fields.get("took_over"), fields.get("reason")
    if lane not in LANES or not _is_branch(branch):
        return None
    second = fields["heartbeat"] if state == "held" else fields["released"]
    if _parse_time(fields["since"]) is None or _parse_time(second) is None:
        return None
    if took_over is not None and (took_over not in LANES or took_over == lane):
        return None
    if state == "released" and reason not in (*RELEASE_REASONS, LOST):
        return None
    return Marker(
        comment_id=comment_id,
        created_at=created_at,
        lane=lane,
        state=state,
        branch=branch,
        since=fields["since"],
        heartbeat=fields.get("heartbeat"),
        took_over=took_over,
        released=fields.get("released"),
        reason=reason,
    )


def markers_of(comments: Sequence[Mapping[str, Any]]) -> list[Marker]:
    """The claim records among ``comments``."""
    return [marker for comment in comments if (marker := parse_marker(comment)) is not None]


def holder_of(markers: Sequence[Marker]) -> Holding | None:
    """Who holds the issue: ``markers`` folded in creation order.

    A held marker claims a free issue, and a held marker whose ``took_over`` names the holder
    replaces it. The holder's released marker frees the issue, unless its reason is ``lost``: a
    ``lost`` marker is a claim that lost its race, and it carries the holder's own lane when one
    lane races itself. Every other marker is ignored, so of two claims made at once the earlier
    comment holds.
    """
    holding: Holding | None = None
    for marker in sorted(markers, key=lambda item: (item.created_at, item.comment_id)):
        if marker.state == "held":
            if holding is None or marker.took_over == holding.lane:
                holding = Holding(marker.lane, marker.branch, marker.since, marker.heartbeat or "", marker.comment_id)
        elif holding is not None and marker.lane == holding.lane and marker.reason != LOST:
            holding = None
    return holding


def is_stale(holding: Holding, now: datetime) -> bool:
    """True when the claim's heartbeat is more than ``STALE_AFTER`` before ``now``."""
    beat = _parse_time(holding.heartbeat)
    return beat is None or now - beat > STALE_AFTER


def _view(holding: Holding | None, now: datetime) -> dict[str, Any] | None:
    return None if holding is None else {**asdict(holding), "stale": is_stale(holding, now)}


def _system_run(argv: Sequence[str], stdin: str | None) -> tuple[int, str, str]:
    """Run ``argv`` and return its exit code, stdout and stderr, read as UTF-8.

    Not ``text=True``: on Windows that decodes with the locale's code page (as ``ad_ceiling.py``
    notes). A program that cannot start, or that times out, returns 127.
    """
    feed: dict[str, Any] = {"stdin": subprocess.DEVNULL} if stdin is None else {"input": stdin}
    try:
        proc = subprocess.run(
            list(argv), capture_output=True, timeout=180, encoding="utf-8", errors="replace", **feed
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", f"{type(exc).__name__}: {exc}"
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def _json_values(text: str) -> list[Any]:
    """Every JSON value in ``text``: one array, or one array per page.

    ``gh api --paginate`` 2.88.1 wrote the 313 comments of #1968 (4 pages) as one array
    (2026-12-10); a sequence of page arrays is read the same way. An empty ``text`` gives no value.
    """
    decoder = json.JSONDecoder()
    values: list[Any] = []
    index = 0
    while True:
        while index < len(text) and text[index].isspace():
            index += 1
        if index == len(text):
            return values
        value, index = decoder.raw_decode(text, index)
        values.append(value)


def _is_id(value: Any) -> bool:
    """True for a GitHub id or issue number: a positive JSON integer. JSON ``true`` reads as a bool, so it is not one."""
    return type(value) is int and value > 0


def _comment_id(out: str) -> int:
    try:
        payload = json.loads(out)
    except json.JSONDecodeError as exc:
        raise ClaimError(f"unparseable reply to a comment write: {exc}") from exc
    comment_id = payload.get("id") if isinstance(payload, dict) else None
    if not _is_id(comment_id):
        raise ClaimError("a comment write returned no comment id")
    return comment_id


def _is_comment(item: Any) -> bool:
    """True for a comment carrying what the fold reads.

    All four keys present: an ``_is_id`` id, a ``created_at`` of the form ``YYYY-MM-DDTHH:MM:SSZ``
    (the fold sorts on it), an ``author_association`` string, and a string or null ``body``. A
    comment without them would drop out of the fold unseen, so it is refused instead.
    """
    if not isinstance(item, dict) or not _COMMENT_KEYS.issubset(item):
        return False
    created, body = item.get("created_at"), item.get("body")
    return (
        _is_id(item.get("id"))
        and isinstance(created, str)
        and _parse_time(created) is not None
        and isinstance(item.get("author_association"), str)
        and (body is None or isinstance(body, str))
    )


def _is_search_row(row: Any) -> bool:
    """True for an issue search row: an ``_is_id`` ``number`` and a string ``title``."""
    return isinstance(row, dict) and _is_id(row.get("number")) and isinstance(row.get("title"), str)


def _worktree_record(block: str) -> dict[str, str] | None:
    """One record of ``git worktree list --porcelain`` in a shape git documents, or None.

    ``worktree <path>`` first; then ``bare``, or ``HEAD <object id>`` with exactly one of
    ``branch refs/heads/<name>`` and ``detached``; then ``locked`` or ``prunable``, each with or
    without a reason. A label git does not document, or a repeated one, gives None.
    """
    first, *lines = block.split("\n")
    if not first.startswith("worktree ") or first == "worktree ":
        return None
    record = {"worktree": first[len("worktree "):]}
    for line in lines:
        key, _, value = line.partition(" ")
        if key not in _WORKTREE_KEYS or key in record:
            return None
        record[key] = value
    if "bare" in record:
        return record if record["bare"] == "" and not set(record) & {"HEAD", "branch", "detached"} else None
    if not _OID.fullmatch(record.get("HEAD", "")):
        return None
    if ("branch" in record) == ("detached" in record):
        return None
    if "detached" in record:
        return record if record["detached"] == "" else None
    return record if record["branch"].startswith("refs/heads/") and record["branch"] != "refs/heads/" else None


def _is_status(out: str) -> bool:
    """True for ``git status --porcelain`` output: nothing for a clean worktree, else lines ``XY <path>``."""
    if out == "":
        return True
    return all(_STATUS_LINE.fullmatch(line) for line in out.replace("\r\n", "\n").removesuffix("\n").split("\n"))


class GitHub:
    """The ``gh`` and ``git`` calls the commands make, through one runner."""

    def __init__(self, runner: Runner) -> None:
        self._run = runner

    def _call(self, argv: Sequence[str], stdin: str | None = None) -> str:
        code, out, err = self._run(argv, stdin)
        if code != 0:
            raise ClaimError(f"{' '.join(argv[:3])} exited {code}: {(err or out).strip()[:400]}")
        return out

    def comments(self, issue: int) -> list[dict[str, Any]]:
        """Every comment of ``issue``, all pages. No page, or a malformed comment, raises."""
        out = self._call(["gh", "api", "--paginate", f"repos/{{owner}}/{{repo}}/issues/{issue}/comments?per_page=100"])
        try:
            pages = _json_values(out)
        except json.JSONDecodeError as exc:
            raise ClaimError(f"unparseable comments of #{issue}: {exc}") from exc
        if not pages or not all(isinstance(page, list) for page in pages):
            raise ClaimError(f"the comments of #{issue} are not a list of pages")
        items = [item for page in pages for item in page]
        if not all(_is_comment(item) for item in items):
            raise ClaimError(f"a comment of #{issue} lacks an id, a creation time or an author association")
        return items

    def post(self, issue: int, body: str) -> int:
        """Post ``body`` on ``issue`` (through ``_outbound``) and return the new comment's id."""
        out = self._call(
            ["gh", "api", "-X", "POST", f"repos/{{owner}}/{{repo}}/issues/{issue}/comments", "--input", "-"],
            json.dumps({"body": _outbound(body)}),
        )
        return _comment_id(out)

    def edit(self, comment_id: int, body: str) -> None:
        """Replace the body of comment ``comment_id`` (through ``_outbound``); GitHub's reply must be that comment."""
        out = self._call(
            ["gh", "api", "-X", "PATCH", f"repos/{{owner}}/{{repo}}/issues/comments/{comment_id}", "--input", "-"],
            json.dumps({"body": _outbound(body)}),
        )
        if _comment_id(out) != comment_id:
            raise ClaimError(f"the edit of comment {comment_id} was answered for another comment")

    def claimed_issues(self) -> list[tuple[int, str]]:
        """Open issues whose comments GitHub's search finds a marker in: candidates, read one by one."""
        out = self._call([
            "gh", "issue", "list", "--state", "open", "--search", '"probos-claim" in:comments',
            "--json", "number,title", "--limit", str(SEARCH_LIMIT),
        ])
        try:
            rows = json.loads(out)
        except json.JSONDecodeError as exc:
            raise ClaimError(f"unparseable issue search: {exc}") from exc
        if not isinstance(rows, list) or not all(_is_search_row(row) for row in rows):
            raise ClaimError("the issue search returned no list of issues with a number and a title")
        if len(rows) >= SEARCH_LIMIT:
            raise ClaimError(f"the issue search returned {len(rows)} issues, its limit; the list would be truncated")
        return [(row["number"], row["title"]) for row in rows]

    def branch_check(self, branch: str) -> tuple[bool, str]:
        """Whether taking over ``branch`` discards no work on this host, and what was found.

        It looks for two kinds of work: changes in a worktree holding the branch, untracked files
        included whatever the status configuration, and commits of the branch on no remote branch.
        The worktrees are read first, whether or not the branch has a ref: a branch checked out
        with no commit yet has none and can still hold changes. No approval is returned before
        every worktree holding the branch has been read; the first with changes refuses. With no
        ref (``rev-parse --verify --quiet`` exits 1 with nothing on stderr) the commit count is
        skipped. Not looked for: stashes, ignored files, and commits reachable only from a detached
        HEAD. A git failure, or an answer not of the shape git documents (a worktree record
        ``_worktree_record`` refuses; status lines that are not ``XY <path>``; ``rev-parse`` exit 1
        with a diagnostic, such as a broken ref, or an object id that is not 40 or 64 hex digits; a
        count that is not ASCII digits), raises: it is never read as clean.
        """
        listing = self._call(["git", "worktree", "list", "--porcelain"]).replace("\r\n", "\n")
        blocks = [block.strip("\n") for block in listing.split("\n\n") if block.strip("\n")]
        if not blocks:
            raise ClaimError("git worktree list --porcelain gave no worktree record")
        paths: list[str] = []
        for block in blocks:
            record = _worktree_record(block)
            if record is None:
                raise ClaimError(f"git worktree list --porcelain gave a record git does not document: {block[:80]!r}")
            if record.get("branch") == f"refs/heads/{branch}":
                paths.append(record["worktree"])
        for path in paths:
            status = self._call(["git", "-C", path, "status", "--porcelain", "--untracked-files=all"])
            if not _is_status(status):
                raise ClaimError(f"git status --porcelain in {path} gave {status[:80]!r}")
            if status:
                return False, f"the worktree {path} holding {branch} has uncommitted changes"
        held = "; ".join(f"its worktree {path} is clean" for path in paths) or "no worktree holds it"
        code, out, err = self._run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], None)
        if code == 1 and not err.strip():
            return True, f"no branch {branch} on this host and {held}, so nothing here to discard"
        if code != 0:
            raise ClaimError(f"git rev-parse exited {code}: {err.strip()[:400]}")
        if not _OID.fullmatch(out.strip()):
            raise ClaimError(f"git rev-parse gave {out.strip()[:80]!r}, not an object id")
        count = self._call(["git", "rev-list", "--count", f"refs/heads/{branch}", "--not", "--remotes"]).strip()
        if not _DIGITS.fullmatch(count):
            raise ClaimError(f"git rev-list --count gave {count[:80]!r}")
        if int(count):
            return False, f"{count} commit(s) on {branch} are on no remote branch"
        return True, f"{branch}: every commit is on a remote branch and {held}"


def _hours() -> int:
    return int(STALE_AFTER.total_seconds() // 3600)


def _held_note(lane: str) -> str:
    return (
        f"**Claimed** by the `{lane}` lane for building (`scripts/issue_claim.py`, AD-1373). The first "
        f"line is the claim record; the claim goes stale {_hours()} hours after its heartbeat."
    )


def _holding_text(holding: Holding) -> str:
    return f"{holding.lane} on {holding.branch} since {holding.since}, heartbeat {holding.heartbeat}"


def _state(gh: GitHub, issue: int) -> Holding | None:
    return holder_of(markers_of(gh.comments(issue)))


def cmd_check(gh: GitHub, issue: int, lane: str, now: datetime) -> Outcome:
    """Exit 0 when ``issue`` is free or held by ``lane``; 3 or 4 when another lane holds it."""
    holding = _state(gh, issue)
    view = _view(holding, now)
    if holding is None:
        return Outcome("check", issue, lane, EXIT_OK, "free", f"#{issue}: not claimed")
    if holding.lane == lane:
        return Outcome("check", issue, lane, EXIT_OK, "held_by_you", f"#{issue}: held by {_holding_text(holding)}", view)
    if is_stale(holding, now):
        return Outcome(
            "check", issue, lane, EXIT_STALE, "stale",
            f"#{issue}: held by {_holding_text(holding)}; stale (no heartbeat for over {_hours()} hours)", view,
        )
    return Outcome(
        "check", issue, lane, EXIT_HELD, "held_by_other", f"#{issue}: held by {_holding_text(holding)}; skip it", view
    )


def cmd_claim(
    gh: GitHub, issue: int, lane: str, branch: str, *, takeover: bool, note: str, now: datetime
) -> Outcome:
    """Claim ``issue`` for ``lane``; take over another lane's stale claim only with ``takeover``."""
    holding = _state(gh, issue)
    view = _view(holding, now)
    if holding is not None and holding.lane == lane:
        return Outcome(
            "claim", issue, lane, EXIT_OK, "already_held",
            f"#{issue}: already held by {_holding_text(holding)} (heartbeat --branch moves it)", view,
        )
    parts: list[str] = []
    took_over: str | None = None
    if holding is not None:
        if not is_stale(holding, now):
            return Outcome(
                "claim", issue, lane, EXIT_HELD, "held_by_other", f"#{issue}: held by {_holding_text(holding)}; skip it", view
            )
        if not takeover:
            return Outcome(
                "claim", issue, lane, EXIT_STALE, "stale",
                f"#{issue}: the claim of {_holding_text(holding)} is stale; a takeover needs --takeover (Claims)", view,
            )
        clean, detail = gh.branch_check(holding.branch)
        if not clean:
            return Outcome("claim", issue, lane, EXIT_BRANCH_WORK, "branch_work", f"#{issue}: takeover refused: {detail}", view)
        took_over = holding.lane
        parts.append(
            f"**Took over** the stale claim of the `{holding.lane}` lane (branch `{holding.branch}`, last heartbeat "
            f"{holding.heartbeat}). Branch check on this host: {detail}."
        )
    stamp = _stamp(now)
    if note.strip():
        parts.append(_one_line(redact(note)))
    comment_id = gh.post(issue, "\n".join([held_line(lane, branch, stamp, stamp, took_over), _held_note(lane), *parts]))
    after = _state(gh, issue)
    if after is None:
        raise ClaimError(f"claim comment {comment_id} was posted but #{issue} reads as unclaimed; check it by hand")
    if after.comment_id == comment_id:
        result = "took_over" if took_over else "claimed"
        return Outcome("claim", issue, lane, EXIT_OK, result, f"#{issue}: {result} by {_holding_text(after)}", _view(after, now))
    gh.edit(
        comment_id,
        f"{released_line(lane, branch, stamp, stamp, LOST)}\n**Lost**: an earlier claim on #{issue} came first.",
    )
    return Outcome(
        "claim", issue, lane, EXIT_HELD, "lost_race",
        f"#{issue}: another claim came first; held by {_holding_text(after)}", _view(after, now),
    )


def cmd_release(gh: GitHub, issue: int, lane: str, reason: str, *, note: str, now: datetime) -> Outcome:
    """Release ``lane``'s claim on ``issue`` with ``reason``; refused when ``lane`` does not hold it."""
    holding = _state(gh, issue)
    if holding is None or holding.lane != lane:
        return Outcome(
            "release", issue, lane, EXIT_NOT_HOLDER, "not_holder", f"#{issue}: not held by {lane}", _view(holding, now)
        )
    text = f"**Released** by the `{lane}` lane ({reason})."
    if note.strip():
        text = f"{text} {_one_line(redact(note))}"
    gh.post(issue, f"{released_line(lane, holding.branch, holding.since, _stamp(now), reason)}\n{text}")
    return Outcome("release", issue, lane, EXIT_OK, "released", f"#{issue}: released by {lane} ({reason})")


def cmd_heartbeat(gh: GitHub, issue: int, lane: str, branch: str | None, now: datetime) -> Outcome:
    """Renew ``lane``'s claim on ``issue`` by editing its marker line in place."""
    comments = gh.comments(issue)
    holding = holder_of(markers_of(comments))
    if holding is None or holding.lane != lane:
        return Outcome(
            "heartbeat", issue, lane, EXIT_NOT_HOLDER, "not_holder", f"#{issue}: not held by {lane}", _view(holding, now)
        )
    record = next(item for item in comments if item.get("id") == holding.comment_id)
    marker = parse_marker(record)
    body = str(record["body"])
    rest = redact(body.split("\n", 1)[1]) if "\n" in body else ""
    renewed = Holding(lane, branch or holding.branch, holding.since, _stamp(now), holding.comment_id)
    first = held_line(lane, renewed.branch, renewed.since, renewed.heartbeat, marker.took_over if marker else None)
    gh.edit(holding.comment_id, f"{first}\n{rest}" if rest else first)
    return Outcome(
        "heartbeat", issue, lane, EXIT_OK, "heartbeat", f"#{issue}: heartbeat by {_holding_text(renewed)}",
        _view(renewed, now),
    )


def cmd_list(gh: GitHub, now: datetime) -> Outcome:
    """Every open issue a lane holds, found through GitHub's search and read one by one."""
    holdings: list[dict[str, Any]] = []
    for number, title in gh.claimed_issues():
        view = _view(_state(gh, number), now)
        if view is not None:
            holdings.append({"issue": number, "title": title, **view})
    holdings.sort(key=lambda row: row["issue"])
    lines = [
        f"#{row['issue']} {row['lane']} branch={row['branch']} since={row['since']} heartbeat={row['heartbeat']}"
        f"{' STALE' if row['stale'] else ''}  {row['title']}"
        for row in holdings
    ]
    message = "\n".join(lines) if lines else "no claimed open issue found"
    return Outcome("list", None, None, EXIT_OK, "listed", message, holdings=holdings)


def _say(text: str) -> None:
    """Print ``text`` with every token-shaped string redacted, escaping what the console cannot show."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(redact(text).encode(encoding, "backslashreplace").decode(encoding))


def _issue(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("an issue number is a positive integer")
    return number


def _branch(value: str) -> str:
    if not _is_branch(value):
        raise argparse.ArgumentTypeError("a branch name is letters, digits, '.', '_', '/' or '-', and nothing token-shaped")
    return value


class _Parser(argparse.ArgumentParser):
    """An argument parser whose usage errors are redacted, since they echo the bad argument.

    ``add_subparsers`` builds each command's parser with this class too (its ``parser_class``
    defaults to the parent's class), so every usage error passes here. Help and usage text echo
    no argument and print as before.
    """

    def error(self, message: str) -> NoReturn:
        self.exit(2, redact(f"{self.format_usage()}{self.prog}: error: {message}\n"))


def _parser() -> argparse.ArgumentParser:
    common = _Parser(add_help=False)
    common.add_argument("--json", action="store_true", help="print one JSON object")
    parser = _Parser(
        description="AD-1373: claim a GitHub issue for one lane (exit codes: see the module docstring)"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("claim", "check", "release", "heartbeat"):
        command = commands.add_parser(name, parents=[common])
        command.add_argument("issue", type=_issue)
        command.add_argument("--lane", required=True, choices=LANES)
        if name == "claim":
            command.add_argument("--branch", required=True, type=_branch)
            command.add_argument("--takeover", action="store_true", help="take over another lane's stale claim")
            command.add_argument("--note", default="", help="one line added to the claim comment")
        elif name == "release":
            command.add_argument("--reason", required=True, choices=RELEASE_REASONS)
            command.add_argument("--note", default="", help="one line added to the release comment")
        elif name == "heartbeat":
            command.add_argument("--branch", type=_branch, default=None, help="move the claim to this branch")
    commands.add_parser("list", parents=[common])
    return parser


def _dispatch(args: argparse.Namespace, gh: GitHub, now: datetime) -> Outcome:
    if args.command == "list":
        return cmd_list(gh, now)
    if args.command == "check":
        return cmd_check(gh, args.issue, args.lane, now)
    if args.command == "claim":
        return cmd_claim(gh, args.issue, args.lane, args.branch, takeover=args.takeover, note=args.note, now=now)
    if args.command == "release":
        return cmd_release(gh, args.issue, args.lane, args.reason, note=args.note, now=now)
    return cmd_heartbeat(gh, args.issue, args.lane, args.branch, now)


def _failed(args: argparse.Namespace, cause: str) -> Outcome:
    return Outcome(
        command=args.command,
        issue=getattr(args, "issue", None),
        lane=getattr(args, "lane", None),
        exit_code=EXIT_UNREADABLE,
        result="error",
        message=f"{cause}. This never means the issue is free.",
    )


def main(
    arguments: Sequence[str] | None = None,
    *,
    runner: Runner | None = None,
    now: datetime | None = None,
) -> int:
    args = _parser().parse_args(arguments)
    gh = GitHub(runner or _system_run)
    moment = now or datetime.now(timezone.utc)
    try:
        outcome = _dispatch(args, gh, moment)
    except ClaimError as exc:
        outcome = _failed(args, f"COULD NOT READ OR WRITE GITHUB OR GIT: {exc}")
    except Exception as exc:  # an unforeseen failure: exit 1 too, printed through the redaction
        outcome = _failed(args, f"UNEXPECTED {type(exc).__name__}: {exc}")
    _say(json.dumps(asdict(outcome), sort_keys=True) if args.json else outcome.message)
    return outcome.exit_code


if __name__ == "__main__":
    sys.exit(main())
```

### Section 2 (commit 1, AD-1373 S1): `tests/test_ad1373_issue_claim.py`

CREATE: `tests/test_ad1373_issue_claim.py`
```python
"""AD-1373 (#1906): the issue claim protocol, ``scripts/issue_claim.py``.

The command tests drive the script through ``main``, with ``FakeRunner`` standing in for ``gh``
and ``git``; no test reaches GitHub or the network. Tests also call parts directly: ``holder_of``
and ``markers_of`` to read the claim state, ``parse_marker`` in the marker tests, ``GitHub`` in the write test and
``_system_run`` in the system runner test. The scratch repository tests run real ``git`` on a
repository and a bare remote under ``tmp_path``, with no host configuration file.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "issue_claim.py"


def _load() -> ModuleType:
    name = "ad1373_issue_claim"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ic = _load()

NOW = datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)
ISSUE = 1906
BRANCH = "fix/ad-1373-claims"
OTHER = "feat/hxi-work"
WORKTREE = "D:/ProbOS-worktrees/speech-hxi"
FENCE = "`" * 3


def at(hours_ago: float = 0.0, seconds_ago: int = 0) -> str:
    moment = NOW - timedelta(hours=hours_ago, seconds=seconds_ago)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def comment(comment_id: int, body: str, created: str, association: str = "OWNER") -> dict[str, Any]:
    return {"id": comment_id, "body": body, "created_at": created, "author_association": association}


def held(lane: str, branch: str, since: str, heartbeat: str, took_over: str | None = None) -> str:
    line = f"probos-claim v1 lane={lane} state=held branch={branch} since={since} heartbeat={heartbeat}"
    if took_over is not None:
        line += f" took_over={took_over}"
    return line + "\nA note a person reads."


def released(lane: str, branch: str, since: str, when: str, reason: str) -> str:
    return f"probos-claim v1 lane={lane} state=released branch={branch} since={since} released={when} reason={reason}"


def first_line(body: str) -> str:
    return body.split("\n", 1)[0]


def _issue_of(path: str) -> int | None:
    """The issue number in a ``gh api`` path; None when it is not digits, a path gh answers with HTTP 404."""
    number = path.split("/issues/", 1)[1].split("/", 1)[0]
    return int(number) if number.isdigit() else None


class FakeRunner:
    """Answers the ``gh`` and ``git`` calls of ``scripts/issue_claim.py`` from memory."""

    def __init__(
        self,
        comments: dict[int, list[dict[str, Any]]] | None = None,
        *,
        git: dict[tuple[str, ...], tuple[int, str, str]] | None = None,
    ) -> None:
        self.comments = {number: list(items) for number, items in (comments or {}).items()}
        self.git = dict(git or {})
        self.calls: list[tuple[str, ...]] = []
        self.failures: dict[str, tuple[int, str, str]] = {}
        self.search: list[dict[str, Any]] | None = None
        self.on_post: Callable[[int], None] | None = None
        self.next_id = 9000

    def writes(self) -> list[tuple[str, ...]]:
        return [call for call in self.calls if call[:3] == ("gh", "api", "-X")]

    def __call__(self, argv: Sequence[str], stdin: str | None) -> tuple[int, str, str]:
        call = tuple(argv)
        self.calls.append(call)
        joined = " ".join(call)
        for prefix, reply in self.failures.items():
            if joined.startswith(prefix):
                return reply
        if call[0] == "git":
            return self.git.get(call[1:], (99, "", f"unexpected git call {call}"))
        if call[:3] == ("gh", "api", "--paginate"):
            number = _issue_of(call[3])
            if number is None:
                return 1, "", "gh: Not Found (HTTP 404)"
            items = self.comments.get(number, [])
            pages = [items[start:start + 2] for start in range(0, len(items), 2)] or [[]]
            return 0, "".join(json.dumps(page) for page in pages), ""
        if call[:4] == ("gh", "api", "-X", "POST"):
            number = _issue_of(call[4])
            if number is None:
                return 1, "", "gh: Not Found (HTTP 404)"
            if self.on_post is not None:
                self.on_post(number)
            self.next_id += 1
            assert stdin is not None
            body = json.loads(stdin)["body"]
            self.comments.setdefault(number, []).append(comment(self.next_id, body, at()))
            return 0, json.dumps({"id": self.next_id}), ""
        if call[:4] == ("gh", "api", "-X", "PATCH"):
            comment_id = int(call[4].rsplit("/", 1)[1])
            assert stdin is not None
            for items in self.comments.values():
                for item in items:
                    if item["id"] == comment_id:
                        item["body"] = json.loads(stdin)["body"]
                        return 0, json.dumps(item), ""
            return 1, "", "HTTP 404"
        if call[:3] == ("gh", "issue", "list"):
            rows = self.search
            if rows is None:
                rows = [{"number": number, "title": f"issue {number}"} for number in sorted(self.comments)]
            return 0, json.dumps(rows), ""
        return 99, "", f"unexpected call {call}"


def run(fake: FakeRunner, *arguments: str, now: datetime = NOW) -> int:
    return ic.main(list(arguments), runner=fake, now=now)


def holder(fake: FakeRunner, issue: int = ISSUE) -> Any:
    return ic.holder_of(ic.markers_of(fake.comments.get(issue, [])))


def hxi_holds(hours_ago: float = 1.0, seconds_ago: int = 0) -> FakeRunner:
    return FakeRunner({ISSUE: [comment(1, held("hxi", OTHER, at(8), at(hours_ago, seconds_ago)), at(8))]})


SHA = "0123456789abcdef" * 2 + "01234567"
REV_PARSE = ("rev-parse", "--verify", "--quiet", f"refs/heads/{OTHER}")
REV_LIST = ("rev-list", "--count", f"refs/heads/{OTHER}", "--not", "--remotes")
WORKTREES = ("worktree", "list", "--porcelain")
STATUS = ("-C", WORKTREE, "status", "--porcelain", "--untracked-files=all")
CLEAN_GIT: dict[tuple[str, ...], tuple[int, str, str]] = {
    REV_PARSE: (0, f"{SHA}\n", ""),
    REV_LIST: (0, "0\n", ""),
    WORKTREES: (0, f"worktree {WORKTREE}\nHEAD {SHA}\nbranch refs/heads/{OTHER}\n\n", ""),
    STATUS: (0, "", ""),
}
ABSENT_GIT: dict[tuple[str, ...], tuple[int, str, str]] = {
    REV_PARSE: (1, "", ""),
    WORKTREES: (0, f"worktree {WORKTREE}\nHEAD {SHA}\nbranch refs/heads/{BRANCH}\n\n", ""),
}


def test_claim_posts_a_held_marker_on_a_free_issue() -> None:
    fake = FakeRunner({ISSUE: [comment(1, "An ordinary comment.", at(9))]})

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH) == ic.EXIT_OK

    assert [call[3] for call in fake.writes()] == ["POST"]
    posted = fake.comments[ISSUE][-1]["body"]
    assert first_line(posted) == f"probos-claim v1 lane=main state=held branch={BRANCH} since={at()} heartbeat={at()}"
    found = holder(fake)
    assert (found.lane, found.branch) == ("main", BRANCH)


def test_enumeration_skips_an_issue_the_other_lane_holds() -> None:
    """The Done-when collision: the main lane's check and claim both refuse an issue the HXI lane holds."""
    fake = hxi_holds()

    assert run(fake, "check", str(ISSUE), "--lane", "main") == ic.EXIT_HELD
    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH) == ic.EXIT_HELD

    assert fake.writes() == []
    assert holder(fake).lane == "hxi"


def test_check_is_free_for_an_unclaimed_issue_and_for_the_holder(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(FakeRunner({ISSUE: []}), "check", str(ISSUE), "--lane", "main", "--json") == ic.EXIT_OK
    assert json.loads(capsys.readouterr().out)["result"] == "free"
    assert run(hxi_holds(), "check", str(ISSUE), "--lane", "hxi", "--json") == ic.EXIT_OK
    assert json.loads(capsys.readouterr().out)["result"] == "held_by_you"


def test_a_claim_by_the_holder_is_idempotent(capsys: pytest.CaptureFixture[str]) -> None:
    fake = hxi_holds()

    assert run(fake, "claim", str(ISSUE), "--lane", "hxi", "--branch", OTHER, "--json") == ic.EXIT_OK

    assert json.loads(capsys.readouterr().out)["result"] == "already_held"
    assert fake.writes() == []


def test_a_stale_claim_is_refused_without_takeover() -> None:
    fake = hxi_holds(hours_ago=7)

    assert run(fake, "check", str(ISSUE), "--lane", "main") == ic.EXIT_STALE
    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH) == ic.EXIT_STALE

    assert fake.writes() == []
    assert not any(call[0] == "git" for call in fake.calls)


@pytest.mark.parametrize(
    ("seconds_ago", "expected"),
    [(6 * 3600, ic.EXIT_HELD), (6 * 3600 + 1, ic.EXIT_STALE)],
    ids=["six-hours", "six-hours-and-a-second"],
)
def test_the_stale_limit_is_six_hours_after_the_heartbeat(seconds_ago: int, expected: int) -> None:
    fake = hxi_holds(hours_ago=0, seconds_ago=seconds_ago)

    assert run(fake, "check", str(ISSUE), "--lane", "main") == expected


@pytest.mark.parametrize(
    ("git", "detail"),
    [(CLEAN_GIT, f"its worktree {WORKTREE} is clean"), (ABSENT_GIT, f"no branch {OTHER} on this host")],
    ids=["branch-clean", "branch-absent"],
)
def test_takeover_records_the_old_holder_and_the_branch_check(
    git: dict[tuple[str, ...], tuple[int, str, str]], detail: str
) -> None:
    fake = hxi_holds(hours_ago=7)
    fake.git = dict(git)

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover") == ic.EXIT_OK

    posted = fake.comments[ISSUE][-1]["body"]
    assert first_line(posted).endswith(" took_over=hxi")
    assert f"`{OTHER}`" in posted and at(7) in posted and detail in posted
    assert holder(fake).lane == "main"


def test_takeover_is_refused_when_the_old_branch_has_unpushed_commits() -> None:
    fake = hxi_holds(hours_ago=7)
    fake.git = {**CLEAN_GIT, ("rev-list", "--count", f"refs/heads/{OTHER}", "--not", "--remotes"): (0, "2\n", "")}

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover") == ic.EXIT_BRANCH_WORK

    assert fake.writes() == []
    assert holder(fake).lane == "hxi"


def test_takeover_is_refused_when_the_old_worktree_has_uncommitted_changes() -> None:
    fake = hxi_holds(hours_ago=7)
    fake.git = {**CLEAN_GIT, STATUS: (0, " M ui/src/a.ts\n", "")}

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover") == ic.EXIT_BRANCH_WORK

    assert fake.writes() == []


def test_takeover_is_refused_when_git_cannot_be_read() -> None:
    fake = hxi_holds(hours_ago=7)
    fake.git = {**CLEAN_GIT, REV_PARSE: (128, "", "fatal: bad revision")}

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover") == ic.EXIT_UNREADABLE

    assert fake.writes() == []


def test_takeover_of_a_fresh_claim_is_refused() -> None:
    fake = hxi_holds(hours_ago=1)
    fake.git = dict(CLEAN_GIT)

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover") == ic.EXIT_HELD

    assert fake.writes() == []
    assert not any(call[0] == "git" for call in fake.calls)


@pytest.mark.parametrize("reason", ["closed", "parked"])
def test_release_on_closure_and_on_park_frees_the_issue(reason: str) -> None:
    fake = FakeRunner({ISSUE: [comment(1, held("main", BRANCH, at(3), at(1)), at(3))]})

    assert run(fake, "release", str(ISSUE), "--lane", "main", "--reason", reason) == ic.EXIT_OK

    assert first_line(fake.comments[ISSUE][-1]["body"]) == released("main", BRANCH, at(3), at(), reason)
    assert holder(fake) is None
    assert run(fake, "check", str(ISSUE), "--lane", "hxi") == ic.EXIT_OK


def test_release_by_a_lane_that_does_not_hold_it_is_refused_and_ignored() -> None:
    fake = FakeRunner({ISSUE: [comment(1, held("main", BRANCH, at(3), at(1)), at(3))]})

    assert run(fake, "release", str(ISSUE), "--lane", "hxi", "--reason", "closed") == ic.EXIT_NOT_HOLDER
    assert fake.writes() == []

    fake.comments[ISSUE].append(comment(2, released("hxi", OTHER, at(2), at(2), "closed"), at(2)))
    assert run(fake, "check", str(ISSUE), "--lane", "hxi") == ic.EXIT_HELD


def test_heartbeat_edits_the_holders_marker_in_place() -> None:
    fake = FakeRunner({ISSUE: [comment(1, held("main", BRANCH, at(5), at(5)), at(5))]})

    assert run(fake, "heartbeat", str(ISSUE), "--lane", "main") == ic.EXIT_OK

    assert [call[3] for call in fake.writes()] == ["PATCH"]
    assert fake.comments[ISSUE][0]["body"] == held("main", BRANCH, at(5), at())
    assert run(fake, "check", str(ISSUE), "--lane", "hxi", now=NOW + timedelta(hours=5)) == ic.EXIT_HELD


def test_heartbeat_moves_the_branch() -> None:
    fake = FakeRunner({ISSUE: [comment(1, held("main", BRANCH, at(5), at(5), took_over="hxi"), at(5))]})

    assert run(fake, "heartbeat", str(ISSUE), "--lane", "main", "--branch", "fix/ad-1373-s2") == ic.EXIT_OK

    assert fake.comments[ISSUE][0]["body"] == held("main", "fix/ad-1373-s2", at(5), at(), took_over="hxi")


def test_heartbeat_by_a_lane_that_does_not_hold_it_is_refused() -> None:
    fake = FakeRunner({ISSUE: [comment(1, held("main", BRANCH, at(5), at(5)), at(5))]})

    assert run(fake, "heartbeat", str(ISSUE), "--lane", "hxi") == ic.EXIT_NOT_HOLDER

    assert fake.writes() == []


def test_the_claim_state_is_the_fold_of_the_markers_in_creation_order() -> None:
    history = [
        comment(11, held("hxi", OTHER, at(6), at(6)), at(6)),
        comment(12, released("hxi", OTHER, at(6), at(5), "parked"), at(5)),
        comment(13, held("main", BRANCH, at(4), at(1)), at(4)),
        comment(14, held("hxi", OTHER, at(3), at(0.5)), at(3)),
    ]
    fake = FakeRunner({ISSUE: list(reversed(history))})

    found = holder(fake)

    assert (found.lane, found.comment_id) == ("main", 13)
    assert run(fake, "check", str(ISSUE), "--lane", "hxi") == ic.EXIT_HELD


EMBEDDINGS = {
    "quote": "> {marker}",
    "fence": FENCE + "\n{marker}\n" + FENCE,
    "mention": "As the HXI lane wrote: {marker}",
    "indented": " {marker}",
}


@pytest.mark.parametrize("shape", sorted(EMBEDDINGS))
def test_a_quoted_or_embedded_marker_is_not_a_claim(shape: str) -> None:
    marker = first_line(held("hxi", OTHER, at(1), at(1)))
    assert ic.parse_marker(comment(1, marker, at(1))) is not None, "premise: the bare marker is a claim"
    fake = FakeRunner({ISSUE: [comment(1, EMBEDDINGS[shape].format(marker=marker), at(1))]})

    assert ic.parse_marker(fake.comments[ISSUE][0]) is None
    assert run(fake, "check", str(ISSUE), "--lane", "main") == ic.EXIT_OK


@pytest.mark.parametrize("association", ["NONE", "CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR"])
def test_a_marker_from_outside_the_repository_is_not_a_claim(association: str) -> None:
    body = held("hxi", OTHER, at(1), at(1))
    assert ic.parse_marker(comment(1, body, at(1), "OWNER")) is not None, "premise: the owner's marker is a claim"
    fake = FakeRunner({ISSUE: [comment(1, body, at(1), association)]})

    assert run(fake, "check", str(ISSUE), "--lane", "main") == ic.EXIT_OK


GOOD = f"probos-claim v1 lane=hxi state=held branch={OTHER} since=2026-12-10T05:00:00Z heartbeat=2026-12-10T05:00:00Z"
MALFORMED = {
    "unknown-lane": GOOD.replace("lane=hxi", "lane=speech"),
    "unknown-field": GOOD + " colour=blue",
    "no-heartbeat": GOOD.replace(" heartbeat=2026-12-10T05:00:00Z", ""),
    "bad-time": GOOD.replace("since=2026-12-10T05:00:00Z", "since=yesterday"),
    "duplicate-field": GOOD + " lane=main",
    "released-without-reason": (
        "probos-claim v1 lane=hxi state=released branch=x since=2026-12-10T05:00:00Z released=2026-12-10T05:30:00Z"
    ),
    "other-version": GOOD.replace("v1", "v2"),
}


@pytest.mark.parametrize("case", sorted(MALFORMED))
def test_a_malformed_marker_is_not_a_claim(case: str) -> None:
    assert ic.parse_marker(comment(1, GOOD, "2026-12-10T05:00:00Z")) is not None, "premise: GOOD is a claim"

    assert ic.parse_marker(comment(1, MALFORMED[case], "2026-12-10T05:00:00Z")) is None


def test_a_lost_race_marks_the_losing_claim_released() -> None:
    fake = FakeRunner({ISSUE: []})

    def hxi_claims_first(number: int) -> None:
        earlier = at(seconds_ago=3)
        fake.comments[number].append(comment(500, held("hxi", OTHER, earlier, earlier), earlier))

    fake.on_post = hxi_claims_first

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH) == ic.EXIT_HELD

    assert [call[3] for call in fake.writes()] == ["POST", "PATCH"]
    assert first_line(fake.comments[ISSUE][-1]["body"]) == released("main", BRANCH, at(), at(), "lost")
    assert holder(fake).lane == "hxi"


def test_list_shows_who_holds_what(capsys: pytest.CaptureFixture[str]) -> None:
    fake = FakeRunner({
        10: [comment(1, held("main", BRANCH, at(2), at(1)), at(2))],
        11: [comment(2, held("hxi", OTHER, at(9), at(7)), at(9))],
        12: [
            comment(3, held("main", "fix/old", at(5), at(5)), at(5)),
            comment(4, released("main", "fix/old", at(5), at(4), "closed"), at(4)),
        ],
    })

    assert run(fake, "list", "--json") == ic.EXIT_OK
    holdings = json.loads(capsys.readouterr().out)["holdings"]
    assert [(row["issue"], row["lane"], row["stale"]) for row in holdings] == [(10, "main", False), (11, "hxi", True)]

    assert run(fake, "list") == ic.EXIT_OK
    text = capsys.readouterr().out
    assert "#10 main" in text and "#11 hxi" in text and "STALE" in text and "#12" not in text


def test_list_refuses_a_truncated_search() -> None:
    fake = FakeRunner()
    fake.search = [{"number": number, "title": "t"} for number in range(1, ic.SEARCH_LIMIT + 1)]

    assert run(fake, "list") == ic.EXIT_UNREADABLE

    assert not any(call[:3] == ("gh", "api", "--paginate") for call in fake.calls)


def test_a_failed_gh_call_is_not_an_unclaimed_issue(capsys: pytest.CaptureFixture[str]) -> None:
    fake = FakeRunner({ISSUE: []})
    fake.failures["gh api --paginate"] = (1, "", "HTTP 502: Bad Gateway")

    assert run(fake, "check", str(ISSUE), "--lane", "main", "--json") == ic.EXIT_UNREADABLE
    payload = json.loads(capsys.readouterr().out)
    assert payload["result"] == "error" and "never means the issue is free" in payload["message"]
    assert "HTTP 502" in payload["message"], "the gh diagnostic is reported: the failure is the call's"

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH) == ic.EXIT_UNREADABLE
    assert fake.writes() == []


def test_no_token_is_printed(capsys: pytest.CaptureFixture[str]) -> None:
    secrets = ("ghp_" + "A" * 36, "github_pat_" + "B" * 40, "gho_" + "C" * 36)
    fake = FakeRunner({ISSUE: []})
    fake.failures["gh api --paginate"] = (1, "", "HTTP 401: Bad credentials " + " ".join(secrets))

    assert run(fake, "check", str(ISSUE), "--lane", "main") == ic.EXIT_UNREADABLE
    assert run(fake, "check", str(ISSUE), "--lane", "main", "--json") == ic.EXIT_UNREADABLE

    printed = capsys.readouterr()
    assert "[redacted]" in printed.out
    assert not any(secret[:12] in printed.out + printed.err for secret in secrets)
    source = SCRIPT.read_text(encoding="utf-8")
    assert '"auth"' not in source and "GH_TOKEN" not in source and "GITHUB_TOKEN" not in source


def test_the_json_output_carries_the_holder(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(hxi_holds(), "check", str(ISSUE), "--lane", "main", "--json") == ic.EXIT_HELD

    payload = json.loads(capsys.readouterr().out)
    assert payload["exit_code"] == ic.EXIT_HELD and payload["result"] == "held_by_other"
    assert payload["holder"] == {
        "lane": "hxi", "branch": OTHER, "since": at(8), "heartbeat": at(1), "comment_id": 1, "stale": False,
    }


def test_the_system_runner_reads_utf8_and_reports_a_missing_program() -> None:
    write = "import sys; sys.stdout.buffer.write('\\u2014'.encode('utf-8'))"
    assert ic._system_run([sys.executable, "-c", write], None)[:2] == (0, "\u2014")
    echo = "import sys; print(sys.stdin.read().upper(), end='')"
    assert ic._system_run([sys.executable, "-c", echo], "abc")[:2] == (0, "ABC")
    code, out, err = ic._system_run(["probos-ad1373-no-such-program"], None)
    assert code == 127 and out == "" and "FileNotFoundError" in err


def test_an_unknown_lane_is_refused() -> None:
    with pytest.raises(SystemExit) as raised:
        run(FakeRunner(), "check", str(ISSUE), "--lane", "speech")
    assert raised.value.code == 2


UNREADABLE = "COULD NOT READ OR WRITE GITHUB OR GIT"
COMMENT_READS = {
    "empty-output": "",
    "item-not-object": "[null, 17]",
    "item-without-id": json.dumps(
        [{"body": "x", "created_at": "2026-12-10T05:00:00Z", "author_association": "OWNER"}]
    ),
    "page-not-list": json.dumps({"id": 1}),
}


@pytest.mark.parametrize("case", sorted(COMMENT_READS))
def test_a_malformed_comment_read_is_not_an_unclaimed_issue(case: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(FakeRunner({ISSUE: []}), "check", str(ISSUE), "--lane", "main") == ic.EXIT_OK, "premise: [] is free"
    capsys.readouterr()
    fake = FakeRunner({ISSUE: []})
    fake.failures["gh api --paginate"] = (0, COMMENT_READS[case], "")

    assert run(fake, "check", str(ISSUE), "--lane", "main", "--json") == ic.EXIT_UNREADABLE
    assert json.loads(capsys.readouterr().out)["message"].startswith(UNREADABLE)
    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH) == ic.EXIT_UNREADABLE
    assert fake.writes() == []


SEARCH_READS = {"empty-output": "", "row-not-object": "[17]", "row-without-number": json.dumps([{"title": "t"}])}


@pytest.mark.parametrize("case", sorted(SEARCH_READS))
def test_a_malformed_issue_search_is_refused(case: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(FakeRunner(), "list") == ic.EXIT_OK, "premise: an empty search result lists nothing"
    capsys.readouterr()
    fake = FakeRunner()
    fake.failures["gh issue list"] = (0, SEARCH_READS[case], "")

    assert run(fake, "list", "--json") == ic.EXIT_UNREADABLE

    assert json.loads(capsys.readouterr().out)["message"].startswith(UNREADABLE)
    assert not any(call[:3] == ("gh", "api", "--paginate") for call in fake.calls)


EDIT_REPLIES = {"empty-output": "", "not-json": "this is not json", "other-comment": json.dumps({"id": 2})}


@pytest.mark.parametrize("case", sorted(EDIT_REPLIES))
def test_a_heartbeat_whose_edit_is_not_confirmed_is_refused(case: str, capsys: pytest.CaptureFixture[str]) -> None:
    fake = FakeRunner({ISSUE: [comment(1, held("main", BRANCH, at(5), at(5)), at(5))]})
    fake.failures["gh api -X PATCH"] = (0, EDIT_REPLIES[case], "")

    assert run(fake, "heartbeat", str(ISSUE), "--lane", "main", "--json") == ic.EXIT_UNREADABLE

    assert json.loads(capsys.readouterr().out)["message"].startswith(UNREADABLE)


WORKTREE_LISTS = {"empty-output": "", "not-porcelain": f"{WORKTREE}  abc [{OTHER}]\n"}


@pytest.mark.parametrize("case", sorted(WORKTREE_LISTS))
def test_takeover_is_refused_when_the_worktree_list_cannot_be_read(
    case: str, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = hxi_holds(hours_ago=7)
    fake.git = {**CLEAN_GIT, ("worktree", "list", "--porcelain"): (0, WORKTREE_LISTS[case], "")}

    code = run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover", "--json")

    assert code == ic.EXIT_UNREADABLE
    assert json.loads(capsys.readouterr().out)["message"].startswith(UNREADABLE)
    assert fake.writes() == []


def test_a_lane_racing_itself_keeps_the_earlier_claim() -> None:
    """Two sessions of one lane claim at once: the later one's ``lost`` marker does not free the earlier claim."""
    fake = FakeRunner({ISSUE: []})

    def main_claims_first(number: int) -> None:
        earlier = at(seconds_ago=3)
        fake.comments[number].append(comment(500, held("main", "fix/first-session", earlier, earlier), earlier))

    fake.on_post = main_claims_first

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH) == ic.EXIT_HELD

    assert [call[3] for call in fake.writes()] == ["POST", "PATCH"]
    assert first_line(fake.comments[ISSUE][-1]["body"]) == released("main", BRANCH, at(), at(), "lost")
    found = holder(fake)
    assert (found.lane, found.comment_id) == ("main", 500)
    assert run(fake, "check", str(ISSUE), "--lane", "hxi") == ic.EXIT_HELD


TOKEN = "ghp_" + "D" * 36
USAGE_ERRORS = {
    "issue": ("claim", TOKEN, "--lane", "main", "--branch", BRANCH),
    "lane": ("claim", str(ISSUE), "--lane", TOKEN, "--branch", BRANCH),
    "unrecognized": ("check", str(ISSUE), "--lane", "main", TOKEN),
}


@pytest.mark.parametrize("case", sorted(USAGE_ERRORS))
def test_a_usage_error_prints_no_token(case: str, capsys: pytest.CaptureFixture[str]) -> None:
    fake = FakeRunner()
    with pytest.raises(SystemExit) as raised:
        run(fake, *USAGE_ERRORS[case])

    printed = capsys.readouterr()
    assert raised.value.code == 2 and "error:" in printed.err
    assert "[redacted]" in printed.err and TOKEN[:12] not in printed.out + printed.err
    assert fake.calls == []


def test_help_still_prints(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        run(FakeRunner(), "claim", "--help")
    assert raised.value.code == 0 and "--takeover" in capsys.readouterr().out


def test_an_unexpected_failure_is_exit_1_and_redacted(capsys: pytest.CaptureFixture[str]) -> None:
    def runner(argv: Sequence[str], stdin: str | None) -> tuple[int, str, str]:
        raise RuntimeError("boom " + TOKEN)

    assert ic.main(["check", str(ISSUE), "--lane", "main", "--json"], runner=runner, now=NOW) == ic.EXIT_UNREADABLE

    printed = capsys.readouterr()
    payload = json.loads(printed.out)
    assert payload["result"] == "error" and payload["message"].startswith("UNEXPECTED RuntimeError")
    assert "[redacted]" in payload["message"] and TOKEN[:12] not in printed.out + printed.err


def test_a_token_in_a_note_is_not_posted() -> None:
    fake = FakeRunner({ISSUE: []})
    note = "see " + TOKEN

    assert run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--note", note) == ic.EXIT_OK
    assert run(fake, "release", str(ISSUE), "--lane", "main", "--reason", "closed", "--note", note) == ic.EXIT_OK

    posted = [item["body"] for item in fake.comments[ISSUE]]
    assert len(posted) == 2
    assert all("see [redacted]" in body and TOKEN[:12] not in body for body in posted)


GONE = "feat/hxi-gone"


def git(*arguments: str) -> str:
    code, out, err = ic._system_run(["git", *arguments], None)
    assert code == 0, (arguments, err)
    return out


def with_real_git(fake: FakeRunner) -> Callable[[Sequence[str], str | None], tuple[int, str, str]]:
    """``fake`` answers ``gh``; real ``git`` answers in the current directory."""

    def runner(argv: Sequence[str], stdin: str | None) -> tuple[int, str, str]:
        if argv[0] != "git":
            return fake(argv, stdin)
        fake.calls.append(tuple(argv))
        return ic._system_run(argv, stdin)

    return runner


@pytest.fixture
def scratch_repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository whose worktree holds ``OTHER``, pushed to a bare remote, all under ``tmp_path``.

    Git reads no host configuration file, no inherited ``GIT_*`` variable and nothing under the
    host's ``XDG_CONFIG_HOME`` (where git looks for its default global excludes and attributes
    files), so the only configuration in play is what a test sets.
    """
    if shutil.which("git") is None:
        pytest.skip("git is not installed on this host")
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    empty = tmp_path / "gitconfig-empty"
    empty.write_bytes(b"")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    xdg = tmp_path / "xdg-config-empty"
    xdg.mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    remote, work = tmp_path / "remote.git", tmp_path / "work"
    git("init", "-q", "--bare", str(remote))
    git("init", "-q", str(work))
    repo = ("-C", str(work))
    git(*repo, "symbolic-ref", "HEAD", f"refs/heads/{OTHER}")
    git(*repo, "config", "user.email", "ad1373@example.invalid")
    git(*repo, "config", "user.name", "AD-1373 test")
    (work / "a.txt").write_text("a\n", encoding="utf-8")
    git(*repo, "add", "a.txt")
    git(*repo, "commit", "-q", "-m", "first")
    git(*repo, "remote", "add", "origin", str(remote))
    git(*repo, "push", "-q", "origin", OTHER)
    counted = git(*repo, "rev-list", "--count", f"refs/heads/{OTHER}", "--not", "--remotes").strip()
    assert counted == "0", "premise: every commit is on a remote branch"
    monkeypatch.chdir(work)
    return work


@pytest.mark.parametrize(
    ("untracked", "hidden", "expected"),
    [(False, True, ic.EXIT_OK), (True, False, ic.EXIT_BRANCH_WORK), (True, True, ic.EXIT_BRANCH_WORK)],
    ids=["clean-control", "untracked", "untracked-hidden-by-config"],
)
def test_takeover_sees_untracked_work_whatever_the_status_configuration(
    scratch_repository: Path, untracked: bool, hidden: bool, expected: int
) -> None:
    if untracked:
        (scratch_repository / "unfinished.txt").write_text("work in progress\n", encoding="utf-8")
    if hidden:
        git("config", "status.showUntrackedFiles", "no")
        assert git("status", "--porcelain") == "", "premise: the configuration hides untracked files"
    fake = hxi_holds(hours_ago=7)

    code = ic.main(
        ["claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover"], runner=with_real_git(fake), now=NOW
    )

    assert code == expected
    assert len(fake.writes()) == (1 if expected == ic.EXIT_OK else 0)
    assert any(call[1:2] == ("-C",) and "status" in call for call in fake.calls), "premise: the worktree was read"


@pytest.mark.parametrize("broken", [False, True], ids=["missing-ref", "broken-ref"])
def test_an_unreadable_branch_ref_is_not_an_absent_branch(scratch_repository: Path, broken: bool) -> None:
    if broken:
        folder = scratch_repository / ".git" / "refs" / "heads" / "feat"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "hxi-gone").write_text("this is not a sha\n", encoding="utf-8")
    code, _out, err = ic._system_run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{GONE}"], None)
    assert code == 1 and bool(err.strip()) == broken, "premise: exit 1, with a diagnostic only for the broken ref"
    fake = FakeRunner({ISSUE: [comment(1, held("hxi", GONE, at(8), at(7)), at(8))]})

    code = ic.main(
        ["claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover"], runner=with_real_git(fake), now=NOW
    )

    assert code == (ic.EXIT_UNREADABLE if broken else ic.EXIT_OK)
    assert len(fake.writes()) == (0 if broken else 1)


@pytest.mark.parametrize("command", ["claim", "heartbeat"])
def test_a_token_shaped_branch_is_refused_before_anything_is_read(
    command: str, capsys: pytest.CaptureFixture[str]
) -> None:
    branch = "fix/" + TOKEN
    assert ic._BRANCH.fullmatch(branch) is not None, "premise: the branch characters alone admit it"
    fake = FakeRunner({ISSUE: [comment(1, held("main", BRANCH, at(5), at(5)), at(5))]})

    with pytest.raises(SystemExit) as raised:
        run(fake, command, str(ISSUE), "--lane", "main", "--branch", branch)

    printed = capsys.readouterr()
    assert raised.value.code == 2 and TOKEN[:12] not in printed.out + printed.err
    assert fake.calls == []


def test_a_marker_whose_branch_is_token_shaped_is_not_a_claim() -> None:
    assert ic.parse_marker(comment(1, held("hxi", OTHER, at(1), at(1)), at(1))) is not None, "premise: a plain branch"
    fake = FakeRunner({ISSUE: [comment(1, held("hxi", "fix/" + TOKEN, at(1), at(1)), at(1))]})

    assert ic.parse_marker(fake.comments[ISSUE][0]) is None
    assert run(fake, "check", str(ISSUE), "--lane", "main") == ic.EXIT_OK


@pytest.mark.parametrize("write", ["post", "edit"])
def test_no_comment_write_carries_a_token(write: str) -> None:
    fake = FakeRunner({ISSUE: [comment(1, "An ordinary comment.", at(1))]})
    github = ic.GitHub(fake)

    with pytest.raises(ic.ClaimError) as raised:
        if write == "post":
            github.post(ISSUE, "see " + TOKEN)
        else:
            github.edit(1, "see " + TOKEN)

    assert "token-shaped" in str(raised.value) and TOKEN[:12] not in str(raised.value)
    assert fake.calls == []


def test_a_heartbeat_redacts_a_token_in_the_text_it_copies() -> None:
    fake = FakeRunner({ISSUE: [comment(1, held("main", BRANCH, at(5), at(5)) + "\nsee " + TOKEN, at(5))]})

    assert run(fake, "heartbeat", str(ISSUE), "--lane", "main") == ic.EXIT_OK

    assert fake.comments[ISSUE][0]["body"] == held("main", BRANCH, at(5), at()) + "\nsee [redacted]"


@pytest.mark.parametrize("dirty", [False, True], ids=["second-clean", "second-dirty"])
def test_takeover_reads_every_worktree_holding_the_branch(scratch_repository: Path, dirty: bool) -> None:
    second = scratch_repository.parent / "second"
    git("worktree", "add", "--force", str(second), OTHER)
    listing = git("worktree", "list", "--porcelain")
    assert listing.count(f"branch refs/heads/{OTHER}\n") == 2, "premise: two worktrees hold the branch"
    if dirty:
        (second / "unfinished.txt").write_text("work in progress\n", encoding="utf-8")
    fake = hxi_holds(hours_ago=7)

    code = ic.main(
        ["claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover"], runner=with_real_git(fake), now=NOW
    )

    assert code == (ic.EXIT_BRANCH_WORK if dirty else ic.EXIT_OK)
    assert len(fake.writes()) == (0 if dirty else 1)
    assert sum(1 for call in fake.calls if "status" in call) == 2, "both worktrees were read"


@pytest.mark.parametrize("dirty", [False, True], ids=["unborn-clean", "unborn-dirty"])
def test_takeover_reads_the_worktree_of_a_branch_with_no_commit(
    scratch_repository: Path, monkeypatch: pytest.MonkeyPatch, dirty: bool
) -> None:
    unborn = scratch_repository.parent / "unborn"
    git("init", "-q", str(unborn))
    git("-C", str(unborn), "symbolic-ref", "HEAD", f"refs/heads/{GONE}")
    monkeypatch.chdir(unborn)
    code, _out, err = ic._system_run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{GONE}"], None)
    assert code == 1 and not err.strip(), "premise: the branch has no ref"
    assert f"branch refs/heads/{GONE}\n" in git("worktree", "list", "--porcelain"), "premise: a worktree holds it"
    if dirty:
        (unborn / "unfinished.txt").write_text("work in progress\n", encoding="utf-8")
    fake = FakeRunner({ISSUE: [comment(1, held("hxi", GONE, at(8), at(7)), at(8))]})

    code = ic.main(
        ["claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover"], runner=with_real_git(fake), now=NOW
    )

    assert code == (ic.EXIT_BRANCH_WORK if dirty else ic.EXIT_OK)
    assert len(fake.writes()) == (0 if dirty else 1)
    assert sum(1 for call in fake.calls if "status" in call) == 1, "the worktree holding the branch was read"


GIT_ANSWERS: dict[str, tuple[tuple[str, ...], tuple[int, str, str]]] = {
    "rev-parse-empty": (REV_PARSE, (0, "", "")),
    "rev-parse-not-an-id": (REV_PARSE, (0, "abc\n", "")),
    "count-not-ascii": (REV_LIST, (0, "\u0660\n", "")),
    "worktree-header-only": (WORKTREES, (0, f"worktree {WORKTREE}\n\n", "")),
    "worktree-head-only": (WORKTREES, (0, f"worktree {WORKTREE}\nHEAD {SHA}\n\n", "")),
    "worktree-head-not-an-id": (WORKTREES, (0, f"worktree {WORKTREE}\nHEAD abc\nbranch refs/heads/{OTHER}\n\n", "")),
    "worktree-tab-header": (WORKTREES, (0, f"worktree\t{WORKTREE}\nHEAD {SHA}\nbranch refs/heads/{OTHER}\n\n", "")),
    "worktree-unknown-label": (
        WORKTREES, (0, f"worktree {WORKTREE}\nHEAD {SHA}\nbranch refs/heads/{OTHER}\ncolour blue\n\n", "")
    ),
    "status-newline": (STATUS, (0, "\n", "")),
    "status-not-porcelain": (STATUS, (0, "On branch x\nnothing to commit, working tree clean\n", "")),
    "worktree-bare-with-branch": (
        WORKTREES, (0, f"worktree {WORKTREE}\nbare\nHEAD {SHA}\nbranch refs/heads/{OTHER}\n\n", "")
    ),
    "worktree-branch-empty": (WORKTREES, (0, f"worktree {WORKTREE}\nHEAD {SHA}\nbranch refs/heads/\n\n", "")),
}


@pytest.mark.parametrize("case", sorted(GIT_ANSWERS))
def test_a_git_answer_of_an_undocumented_shape_is_not_a_clean_branch(
    case: str, capsys: pytest.CaptureFixture[str]
) -> None:
    clean = hxi_holds(hours_ago=7)
    clean.git = dict(CLEAN_GIT)
    assert run(clean, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover") == ic.EXIT_OK, (
        "premise: CLEAN_GIT takes over"
    )
    capsys.readouterr()
    key, answer = GIT_ANSWERS[case]
    fake = hxi_holds(hours_ago=7)
    fake.git = {**CLEAN_GIT, key: answer}

    code = run(fake, "claim", str(ISSUE), "--lane", "main", "--branch", BRANCH, "--takeover", "--json")

    assert code == ic.EXIT_UNREADABLE
    assert json.loads(capsys.readouterr().out)["message"].startswith(UNREADABLE)
    assert fake.writes() == []


def main_holds() -> FakeRunner:
    return FakeRunner({ISSUE: [comment(1, held("main", BRANCH, at(5), at(5)), at(5))]})


HXI_CHECK = ("check", str(ISSUE), "--lane", "hxi")
WRONG_TYPES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "comment-body-missing": (
        "gh api --paginate", json.dumps([{"id": 1, "created_at": at(1), "author_association": "OWNER"}]), HXI_CHECK
    ),
    "comment-id-boolean": (
        "gh api --paginate",
        json.dumps([{"id": True, "body": None, "created_at": at(1), "author_association": "OWNER"}]),
        HXI_CHECK,
    ),
    "comment-time-not-utc": (
        "gh api --paginate", json.dumps([comment(1, "x", "2026-12-10T05:00:00+00:00")]), HXI_CHECK
    ),
    "patch-id-boolean": ("gh api -X PATCH", json.dumps({"id": True}), ("heartbeat", str(ISSUE), "--lane", "main")),
    "post-id-boolean": (
        "gh api -X POST", json.dumps({"id": True}), ("release", str(ISSUE), "--lane", "main", "--reason", "closed")
    ),
    "search-number-boolean": ("gh issue list", json.dumps([{"number": True, "title": "t"}]), ("list",)),
}


@pytest.mark.parametrize("case", sorted(WRONG_TYPES))
def test_a_json_answer_of_the_wrong_type_is_refused(case: str, capsys: pytest.CaptureFixture[str]) -> None:
    prefix, answer, command = WRONG_TYPES[case]
    assert run(main_holds(), *command) != ic.EXIT_UNREADABLE, "premise: the well-typed answer is read"
    capsys.readouterr()
    fake = main_holds()
    fake.failures[prefix] = (0, answer, "")

    assert run(fake, *command, "--json") == ic.EXIT_UNREADABLE

    assert json.loads(capsys.readouterr().out)["message"].startswith(UNREADABLE)
    assert " ".join(fake.calls[-1]).startswith(prefix), "the wrong-typed answer is the last call: nothing used it"
```

### Section 3 (commit 2, AD-1373 S2): `.github/agents/orchestrator.agent.md`

**P-OR-1** (the progress paragraph; `:77`).

SEARCH:
```
or posts at once. At most five lines, no findings detail:
```
REPLACE:
```
or posts at once. The claim heartbeat runs on this clock too, posted or skipped (**Claims**). At most five lines, no findings detail:
```

**P-OR-2** (the new section, before Backlog Burn-Down; `:87`).

SEARCH:
```
## Backlog Burn-Down Mode (Standing Order)
```
REPLACE:
```
## Claims (Standing Order)

**Claims (AD-1373, #1906).** Every lane works the same GitHub queue, so a lane claims an issue on GitHub before building it and leaves alone an issue another lane holds. `scripts/issue_claim.py` holds the mechanics: run it with `d:/ProbOS/.venv/Scripts/python.exe` from the lane's worktree, on the lane's own `gh` login. Its record is a comment whose first line is a claim marker, and it never prints a token.

| Lane | Who | Handoff |
|---|---|---|
| `main` | the main orchestrator, `D:\ProbOS` | `d:/ProbOS/logs/orchestrator-handoff.md` |
| `hxi` | the HXI lane, `D:\ProbOS-speech` | `d:/ProbOS/logs/orchestrator-speech-handoff.md` |

The script refuses any other lane name; a new lane is added to it and to this table by a reviewed change.
- **Claim** before an item's first build step, its first Architect bridge call or Builder delegation (where the clock of **Progress comments** starts): `scripts/issue_claim.py claim <issue> --lane <lane> --branch <branch>`, once for each issue of a batch. Read-only preparation needs no claim.
- **Selection** skips an issue for which `check <issue> --lane <lane>` exits 3 (another lane holds it) or 4 (another lane's claim is stale; see takeover). A `claim` that exits 3 or 4 is skipped the same way.
- **Heartbeat.** Each time a progress comment falls due, run `heartbeat <issue> --lane <lane>` for every issue the lane holds, whether the comment is posted or skipped. Add `--branch <branch>` when the work moves to another branch. A claim with no heartbeat for 6 hours is stale.
- **Release** with `release <issue> --lane <lane> --reason <reason>`: `closed` after verified closure; `parked` when the issue is parked (its park record stays, and resuming claims it again); `abandoned` when the lane drops it; `moved` when a Captain direction moves it to another lane, with `--note` naming the direction. A claim moves only this way: the holder releases, then the other lane claims.
- **Takeover.** Another lane's stale claim may be taken over only with `claim ... --takeover`, after reading that lane's handoff for the issue. The script first checks the old claim's branch on this host and refuses (exit 5) when the branch has a commit that is on no remote branch, or any worktree holding it, one on a branch with no commit yet included, has uncommitted changes; it allows a takeover only after reading each such worktree. Its takeover comment records the old lane, branch and heartbeat and the check. Report each takeover to the Captain.
- **Who holds what:** `scripts/issue_claim.py list`. It reads the open issues GitHub's search finds, which can miss a recent claim (the search index lags, by a time not characterised); `check` reads the issue itself.
- **Exit codes:** 0 done, held by this lane or free; 1 GitHub or git could not be read or written, which never means free: retry once, then treat the issue as held and say so in the report; 2 usage, before anything is read; 3 held by another lane, or a `claim` that lost its race to an earlier claim (another session of this lane included); 4 another lane's claim is stale; 5 takeover refused by the branch check; 6 this lane does not hold the issue (`release`, `heartbeat`). `--json` prints one JSON object.

## Backlog Burn-Down Mode (Standing Order)
```

**P-OR-3** (Scope of work; `:94`).

SEARCH:
```
Prefer bounded fixes and dependency blockers that unlock other open issues. Do not select AD work
```
REPLACE:
```
Prefer bounded fixes and dependency blockers that unlock other open issues. Skip an issue another lane holds (**Claims**). Do not select AD work
```

**P-OR-4** (Delegated authority item 1; `:133`).

SEARCH:
```
1. order work by dependencies, risk, and ability to unlock other issues;
```
REPLACE:
```
1. order work by dependencies, risk, and ability to unlock other issues, leaving out any issue another lane holds (**Claims**);
```

### Section 4 (commit 2, AD-1373 S2): `CLAUDE.md`

**P-CL-1** (`:50` to `:52`).

SEARCH:
```
Brief either reviewer with properties to verify, not attack scenarios.

## Environment
```
REPLACE:
```
Brief either reviewer with properties to verify, not attack scenarios.

**Claims** (**Claims** in `.github/agents/orchestrator.agent.md`): a Claude Code session that runs the queue claims, heartbeats and releases issues with `scripts/issue_claim.py`, under the lane name its Captain's direction gives it (`main` when it takes the main lane's queue).

## Environment
```

### Section 5 (commit 2, AD-1373 S2): tests

**P-TL-1** (`tests/test_standing_orders_layout.py`, OWNERS; `:75-76`).

SEARCH:
```
    "Review Rounds and Progress (Standing Order)": ORCHESTRATOR,
    "Session Log Trim (Standing Order)": ORCHESTRATOR,
```
REPLACE:
```
    "Review Rounds and Progress (Standing Order)": ORCHESTRATOR,
    "Claims (Standing Order)": ORCHESTRATOR,
    "Session Log Trim (Standing Order)": ORCHESTRATOR,
```

**P-TL-2** (`tests/test_standing_orders_layout.py`, end of PROCEDURE; `:131-132`).

SEARCH:
```
    "While `trim_due` is `true`, start no new background consult or overlapped preparation",
)
```
REPLACE:
```
    "While `trim_due` is `true`, start no new background consult or overlapped preparation",
    "scripts/issue_claim.py claim <issue> --lane <lane> --branch <branch>",
)
```

**P-T1373-1** (`tests/test_ad1373_issue_claim.py`, imports).

SEARCH:
```
import os
import shutil
```
REPLACE:
```
import os
import re
import shutil
```

**P-T1373-2** (`tests/test_ad1373_issue_claim.py`, constants).

SEARCH:
```
SCRIPT = REPO_ROOT / "scripts" / "issue_claim.py"
```
REPLACE:
```
SCRIPT = REPO_ROOT / "scripts" / "issue_claim.py"
PROFILE = REPO_ROOT / ".github" / "agents" / "orchestrator.agent.md"
```

**P-T1373-3** (`tests/test_ad1373_issue_claim.py`, appends T29).

SEARCH:
```
        run(FakeRunner(), "check", str(ISSUE), "--lane", "speech")
    assert raised.value.code == 2
```
REPLACE:
```
        run(FakeRunner(), "check", str(ISSUE), "--lane", "speech")
    assert raised.value.code == 2


def test_the_profile_lane_table_names_the_scripts_lanes() -> None:
    text = PROFILE.read_text(encoding="utf-8")
    heading = "\n## Claims (Standing Order)\n"
    assert text.count(heading) == 1, "the Claims section is missing or duplicated"
    start = text.index(heading) + len(heading)
    end = text.find("\n## ", start)
    section = text[start:] if end == -1 else text[start:end]

    assert tuple(re.findall(r"^\| `([a-z0-9-]+)` \|", section, re.MULTILINE)) == ic.LANES
    assert "scripts/issue_claim.py" in section
```

**P-T1373-4** (`tests/test_ad1373_issue_claim.py`, the module docstring names the profile test).

SEARCH:
```
``_system_run`` in the system runner test. The scratch repository tests run real ``git`` on a
```
REPLACE:
```
``_system_run`` in the system runner test, and the lane table test reads the profile. The
scratch repository tests run real ``git`` on a
```

### Section 6 (commit 3, BF-1039 S1): `.github/agents/orchestrator.agent.md` and the trim pins

**P-BF-1** (`:196`).

SEARCH:
```
goes on to its merge or park. If `trim_due` is `true` after a merge or a park:
```
REPLACE:
```
goes on to its merge or park. **Other lanes' logs (BF-1039, #2043).** The file's `extra` array lists the other lanes' sessions on this host (`folder`, `session_id`, `size_mib`, `trim_due`). Those lanes cannot request a trim, and the watcher trims one only while it trims this session, so an `extra` entry whose `trim_due` is `true` counts in this rule as this session's own `trim_due` being `true`. If `trim_due` is `true` after a merge or a park:
```

**P-BF-2** (`:198`).

SEARCH:
```
2. Write the handoff addendum to `d:/ProbOS/logs/orchestrator-handoff.md`, as for a session handoff.
```
REPLACE:
```
2. Write the handoff addendum to `d:/ProbOS/logs/orchestrator-handoff.md`, as for a session handoff. When an `extra` entry is due, the addendum names its `folder` and `size_mib` and says the trim is requested for it. It also says that the restart ends any turn that lane has running: until #2043's second slice is installed, the watcher checks only that this session is idle before it stops the host (`Test-Idle` in its `trim-watch.ps1`).
```

**P-BF-3** (`:199`).

SEARCH:
```
`session_id` (taken from the status file) and the addendum's first words.
```
REPLACE:
```
`session_id` (the file's top-level `session_id`, this session's, never an `extra` entry's) and the addendum's first words.
```

**P-TL-3** (`tests/test_standing_orders_layout.py`, PROCEDURE, after P-TL-2).

SEARCH:
```
    "scripts/issue_claim.py claim <issue> --lane <lane> --branch <branch>",
)
```
REPLACE:
```
    "scripts/issue_claim.py claim <issue> --lane <lane> --branch <branch>",
    "an `extra` entry whose `trim_due` is `true` counts in this rule as this session's own `trim_due`",
    "`session_id` (the file's top-level `session_id`, this session's, never an `extra` entry's)",
)
```

**P-TL-4** (`tests/test_standing_orders_layout.py`; `:659-664`).

SEARCH:
```
TRIM_NO_CONSULT_RULE = "While `trim_due` is `true`, start no new background consult or overlapped preparation"
TRIM_RULES = (
    ("post-merge-read", TRIM_READ_RULE),
    ("progress-log-rule", TRIM_PROGRESS_RULE),
    ("no-new-consult", TRIM_NO_CONSULT_RULE),
)
```
REPLACE:
```
TRIM_NO_CONSULT_RULE = "While `trim_due` is `true`, start no new background consult or overlapped preparation"
# BF-1039 (#2043): another lane's due log counts as this session's, and the request keeps this session's id.
TRIM_EXTRA_RULE = "an `extra` entry whose `trim_due` is `true` counts in this rule as this session's own `trim_due`"
TRIM_SESSION_RULE = "`session_id` (the file's top-level `session_id`, this session's, never an `extra` entry's)"
TRIM_RULES = (
    ("post-merge-read", TRIM_READ_RULE),
    ("progress-log-rule", TRIM_PROGRESS_RULE),
    ("no-new-consult", TRIM_NO_CONSULT_RULE),
    ("extra-entries", TRIM_EXTRA_RULE),
    ("main-session-id", TRIM_SESSION_RULE),
)
```

**P-TL-5** (`tests/test_standing_orders_layout.py`; `:685`).

SEARCH:
```
    Session Log Trim owns three rules:
```
REPLACE:
```
    Session Log Trim owns five rules:
```

**P-TL-6** (`tests/test_standing_orders_layout.py`; `:745-746`).

SEARCH:
```
    ("overlap-pointer-dropped", ((" " + OVERLAP_POINTER, ""),), "overlap-pointer"),
)
```
REPLACE:
```
    ("overlap-pointer-dropped", ((" " + OVERLAP_POINTER, ""),), "overlap-pointer"),
    ("extra-rule-dropped", ((TRIM_EXTRA_RULE, "an `extra` entry is left alone"),), "extra-entries"),
    ("session-rule-reverted", ((TRIM_SESSION_RULE, "`session_id` (taken from the status file)"),), "main-session-id"),
)
```

### Section 7 (commit 4): trackers

**P-TR-1** (`PROGRESS.md`, under the title line `# ProbOS Progress`, which occurs once).

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**AD-1373 (2026-12-10), #1906, slices 1 and 2 -- a lane claims a GitHub issue before building it; with BF-1039 (#2043) slice 1, the main lane requests a trim for another lane's due log.**
- **Claims.** `scripts/issue_claim.py` (claim, check, heartbeat, release, list; `--json`) records a claim as an issue comment whose first line is a `probos-claim v1` marker (lane, state, branch, since, heartbeat). Who holds an issue is the fold of its markers in creation order, so of two claims made at once the earlier holds and the later marks itself `lost`. Only the owner's, a member's or a collaborator's comment counts, and only as its whole first line. A claim is stale 6 hours after its heartbeat. A takeover needs `--takeover` and a branch check on this host (no commit on no remote branch, no uncommitted change in any worktree holding it, one on a branch with no commit yet included), and records both. A `lost` marker frees nothing, so a lane racing itself keeps its earlier claim. A failed `gh` or `git` call, or an answer of a shape the script does not read (one check per answer: ids are JSON integers, never `true`; git answers have the shapes git documents), exits 1 and never reads as a free issue or a clean branch. The takeover check reads every worktree holding the branch before it allows a takeover. Token-shaped text is redacted from output, usage errors, posted notes and the text a heartbeat copies; a token-shaped `--branch` is refused, and no comment holding a token-shaped string is written. Lanes: `main`, `hxi`.
- **Standing orders.** `.github/agents/orchestrator.agent.md` gains **Claims**: the lane table with handoffs; claim at the first build step; selection skips exits 3 and 4; heartbeat each time a progress comment falls due, posted or skipped; release on closure, park, abandon or a Captain move. Backlog Burn-Down's scope, Delegated AD Execution's ordering and Progress comments point to it. `CLAUDE.md` points a Claude Code queue session to the script.
- **BF-1039 S1.** **Session Log Trim** reads the status file's `extra` array: another lane's due log counts as this session's, the request keeps this session's top-level `session_id`, and the addendum names the other lane's folder and states that the restart ends its running turn (the watcher checks only this session until #2043 S2).
- **Guard.** `tests/test_ad1373_issue_claim.py` (48 tests, 95 cases); `tests/test_standing_orders_layout.py` pins the **Claims** owner, the claim command and the two trim rules. Live check: section 17 of `prompts/ad-1373-issue-claim-protocol.md`.
```

**P-TR-2** (`DECISIONS.md`, under the Era V heading; the SEARCH is its ASCII part, which occurs once).

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### AD-1373 slices 1 and 2 -- issue claims are comment markers folded in creation order; BF-1039 slice 1, the main lane trims for another lane (2026-12-10, #1906, #2043)

- **Record: a comment marker.** It is the one source of truth, holding branch, start and heartbeat. Rejected: `claimed:<lane>` labels (a repository label per lane, duplicating the comment's state); assignees (every lane uses the Captain's account); Project #2 Status (a second record, covering part of the queue).
- **Fold, not latest.** GitHub comments have no compare-and-swap, so `claim` posts, re-reads and keeps the earliest held marker since the last release; a later claim marks itself `lost`, and a `lost` marker frees nothing, so a lane racing itself keeps its earlier claim. A takeover marker names the lane it replaces.
- **Trust.** Only `OWNER`, `MEMBER` or `COLLABORATOR` comments count (public repository), and only when the marker is the whole first line, so a quote is not a claim. A trusted hand-written marker is a claim: the Captain's override.
- **Stale after 6 hours** without a heartbeat. The heartbeat edits the marker line in place each time a progress comment falls due. A takeover is allowed only for a stale claim, with `--takeover`, after a branch check on this host; it is recorded on the issue and reported. Limit: a branch on another host is invisible to the check.
- **A park releases** (a kept claim would go stale anyway). A Captain move is a `moved` release followed by a new claim.
- **`list`** reads the candidates GitHub's issue search finds; search can lag a fresh claim by a time not characterised; `check` reads the issue's comments.
- **One check per answer.** Every `gh` and `git` answer passes one named check before it is used, because review round 2 found the same fault at call sites that had each been checked on their own; an answer of another shape exits 1. No comment holding a token-shaped string is written.
- **BF-1039 S1.** The main lane requests a trim when an `extra` entry is due, with its own `session_id`. Until #2043 S2's watcher change, the restart can end the other lane's running turn, and the addendum says so.
- **Reversal.** Revert the commits; existing claim comments become inert text.
```

After P-TR-1 and P-TR-2, regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`; `--check` must pass.

## 7. Tests

| # | Test | Asserts |
|---|---|---|
| T1 | `test_claim_posts_a_held_marker_on_a_free_issue` | one POST; the exact marker line; main holds |
| T2 | `test_enumeration_skips_an_issue_the_other_lane_holds` | the Done-when collision: check and claim exit 3, no write |
| T3 | `test_check_is_free_for_an_unclaimed_issue_and_for_the_holder` | `free` / `held_by_you`, exit 0 |
| T4 | `test_a_claim_by_the_holder_is_idempotent` | `already_held`, no write |
| T5 | `test_a_stale_claim_is_refused_without_takeover` | exit 4, no write, no git call |
| T6 | `test_the_stale_limit_is_six_hours_after_the_heartbeat` [2] | exactly 6 h gives 3; 6 h and 1 s gives 4 |
| T7 | `test_takeover_records_the_old_holder_and_the_branch_check` [2] | `took_over=hxi`; old branch, heartbeat and check text in the comment; main holds |
| T8 | `test_takeover_is_refused_when_the_old_branch_has_unpushed_commits` | exit 5, no write |
| T9 | `test_takeover_is_refused_when_the_old_worktree_has_uncommitted_changes` | exit 5, no write |
| T10 | `test_takeover_is_refused_when_git_cannot_be_read` | `CLEAN_GIT` with `rev-parse` exit 128: exit 1, no write |
| T11 | `test_takeover_of_a_fresh_claim_is_refused` | exit 3, no write, no git call |
| T12 | `test_release_on_closure_and_on_park_frees_the_issue` [closed, parked] | the released line; the issue is free |
| T13 | `test_release_by_a_lane_that_does_not_hold_it_is_refused_and_ignored` | exit 6; a non-holder's release marker is ignored |
| T14 | `test_heartbeat_edits_the_holders_marker_in_place` | one PATCH; rest of the body unchanged; fresh 5 h later |
| T15 | `test_heartbeat_moves_the_branch` | branch changed, `took_over` kept |
| T16 | `test_heartbeat_by_a_lane_that_does_not_hold_it_is_refused` | exit 6, no write |
| T17 | `test_the_claim_state_is_the_fold_of_the_markers_in_creation_order` | reversed input; holder is main (13) |
| T18 | `test_a_quoted_or_embedded_marker_is_not_a_claim` [4] | fence, indented, mention, quote are not claims; positive control |
| T19 | `test_a_marker_from_outside_the_repository_is_not_a_claim` [3] | NONE, CONTRIBUTOR, FIRST_TIME_CONTRIBUTOR ignored; OWNER control |
| T20 | `test_a_malformed_marker_is_not_a_claim` [7] | each malformation gives None; GOOD control |
| T21 | `test_a_lost_race_marks_the_losing_claim_released` | POST then PATCH to `lost`; hxi holds; exit 3 |
| T22 | `test_list_shows_who_holds_what` | JSON and text: 10 main, 11 hxi STALE, 12 absent |
| T23 | `test_list_refuses_a_truncated_search` | exit 1; no comment read |
| T24 | `test_a_failed_gh_call_is_not_an_unclaimed_issue` | exit 1, `error`, "never means the issue is free", the gh diagnostic (`HTTP 502`) in the message; claim writes nothing |
| T25 | `test_no_token_is_printed` | three token shapes redacted in text and JSON; no `"auth"` or token variable in the source |
| T26 | `test_the_json_output_carries_the_holder` | the exact holder object |
| T27 | `test_the_system_runner_reads_utf8_and_reports_a_missing_program` | UTF-8 stdout, stdin fed, 127 with FileNotFoundError |
| T28 | `test_an_unknown_lane_is_refused` | SystemExit 2 |
| T29 | `test_the_profile_lane_table_names_the_scripts_lanes` (commit 2) | the profile table equals `LANES`; the section names the script |
| T30 | `test_a_malformed_comment_read_is_not_an_unclaimed_issue` [empty-output, item-not-object, item-without-id, page-not-list] | premise `[]` is free; check exits 1 with the unreadable message; claim exits 1, no write |
| T31 | `test_a_malformed_issue_search_is_refused` [empty-output, row-not-object, row-without-number] | premise: an empty list exits 0; list exits 1 with the unreadable message; no comment read |
| T32 | `test_a_heartbeat_whose_edit_is_not_confirmed_is_refused` [empty-output, not-json, other-comment] | exit 1 with the unreadable message |
| T33 | `test_takeover_is_refused_when_the_worktree_list_cannot_be_read` [empty-output, not-porcelain] | exit 1 with the unreadable message, no write |
| T34 | `test_a_lane_racing_itself_keeps_the_earlier_claim` | POST then PATCH to `lost`; main still holds comment 500; hxi's check exits 3 |
| T35 | `test_a_usage_error_prints_no_token` [issue, lane, unrecognized] | SystemExit 2; `[redacted]` on stderr and no token; no runner call |
| T36 | `test_help_still_prints` | `claim --help` exits 0 and prints `--takeover` |
| T37 | `test_an_unexpected_failure_is_exit_1_and_redacted` | a runner raising `RuntimeError` with a token: exit 1, `error`, `UNEXPECTED RuntimeError`, redacted |
| T38 | `test_a_token_in_a_note_is_not_posted` | the claim and release notes are posted with `[redacted]` |
| T39 | `test_takeover_sees_untracked_work_whatever_the_status_configuration` [clean-control, untracked, untracked-hidden-by-config] (real git) | premise: the configuration empties plain `status --porcelain`; clean takes over with one write; untracked work exits 5 with no write in both configurations |
| T40 | `test_an_unreadable_branch_ref_is_not_an_absent_branch` [missing-ref, broken-ref] (real git) | premise: `rev-parse` exit 1, with stderr only for the broken ref; missing takes over, broken exits 1 with no write |
| T41 | `test_a_token_shaped_branch_is_refused_before_anything_is_read` [claim, heartbeat] | premise: `_BRANCH` alone admits `fix/ghp_...`; SystemExit 2, no token printed, no runner call |
| T42 | `test_a_marker_whose_branch_is_token_shaped_is_not_a_claim` | plain-branch control; `parse_marker` gives None; check exits 0 |
| T43 | `test_no_comment_write_carries_a_token` [post, edit] | `GitHub.post` / `GitHub.edit` raise `ClaimError` naming no token; no runner call |
| T44 | `test_a_heartbeat_redacts_a_token_in_the_text_it_copies` | exit 0; the body is the renewed marker, the note and `see [redacted]` |
| T45 | `test_takeover_reads_every_worktree_holding_the_branch` [second-clean, second-dirty] (real git) | premise: `git worktree add --force` gives two records holding the branch; two status calls; clean takes over with one write; a dirty second exits 5 with no write |
| T46 | `test_a_git_answer_of_an_undocumented_shape_is_not_a_clean_branch` [count-not-ascii, rev-parse-empty, rev-parse-not-an-id, status-newline, status-not-porcelain, worktree-bare-with-branch, worktree-branch-empty, worktree-head-not-an-id, worktree-head-only, worktree-header-only, worktree-tab-header, worktree-unknown-label] | premise: `CLEAN_GIT` takes over; each answer exits 1 with the unreadable message, no write |
| T47 | `test_a_json_answer_of_the_wrong_type_is_refused` [comment-body-missing, comment-id-boolean, comment-time-not-utc, patch-id-boolean, post-id-boolean, search-number-boolean] | premise: the well-typed answer does not exit 1; each exits 1 with the unreadable message; the wrong-typed answer is the last runner call (the double answers a non-digit issue path with exit 1 and HTTP 404, as `gh` does) |
| T48 | `test_takeover_reads_the_worktree_of_a_branch_with_no_commit` [unborn-clean, unborn-dirty] (real git) | premise: a separate repository whose HEAD names `GONE`, `rev-parse` exit 1 with empty stderr, the worktree list names the branch; one status call; clean takes over with one write; an untracked file exits 5 with no write |

On the base, T1 to T28 and T30 to T48 fail on collection: the script is missing. T39, T40, T45 and T48 build a repository and a bare remote under `tmp_path` (T45 adds a second worktree of the branch with `git worktree add --force`; T48 adds a separate repository whose HEAD names a branch with no commit) and run real `git` with no host configuration file (`GIT_CONFIG_GLOBAL` an empty file, `GIT_CONFIG_NOSYSTEM=1`, `XDG_CONFIG_HOME` an empty directory, no inherited `GIT_*`); on a host without `git` they skip.

## 8. Mutation table

Each mutant is applied to the post-build files alone, and the focused check (section 9) is run. Since review round 3, `branch_check` reads the worktrees before the ref: the lines of M11, M32, M39, M48 and M53 now come before those of M10, M12, M33, M49 and M50, with their text unchanged.

| # | Mutant | Killed by |
|---|---|---|
| M1 | `parse_marker`: the `author_association` check is deleted | T19 |
| M2 | `_MARKER_LINE.match(body)` becomes `_MARKER_LINE.search(body)` | T18[fence], T18[mention], T18[quote] |
| M3 | `holder_of`: `if holding is None or marker.took_over == holding.lane:` becomes `if True:` | T17, T21 |
| M4 | `holder_of`: `sorted(markers, key=...)` becomes `markers` | T17 |
| M5 | `holder_of`: `elif holding is not None and marker.lane == holding.lane and marker.reason != LOST:` becomes `elif holding is not None and marker.reason != LOST:` | T13 |
| M6 | `is_stale`: `>` becomes `>=` | T6[six-hours] |
| M7 | `STALE_AFTER = timedelta(hours=6)` becomes `timedelta(hours=60)` | T5, T6[six-hours-and-a-second], T7 |
| M8 | `cmd_claim`: the `if not is_stale(holding, now): return ...EXIT_HELD...` block is deleted | T2, T11 |
| M9 | `cmd_claim`: `clean, detail = gh.branch_check(holding.branch)` becomes `clean, detail = True, "skipped"` | T8, T9, T10 |
| M10 | `branch_check`: `raise ClaimError(f"git rev-parse exited ...")` becomes `return True, "unread"` | T10, T40[broken-ref] |
| M11 | `branch_check`: the `if status: return False, ...` lines are deleted | T9, T39[untracked], T45[second-dirty], T48[unborn-dirty] |
| M12 | `branch_check`: `if int(count):` becomes `if False:` | T8 |
| M13 | `_say`: `redact(text)` becomes `text` | T25 |
| M14 | `cmd_heartbeat`: `gh.edit(holding.comment_id, ...)` becomes `gh.post(issue, ...)` | T14 |
| M15 | `cmd_heartbeat`: `f"{first}\n{rest}" if rest else first` becomes `first` | T14 |
| M16 | `cmd_release`: `if holding is None or holding.lane != lane:` becomes `if holding is None:` | T13 |
| M17 | `cmd_claim`: `if after.comment_id == comment_id:` becomes `if True:` | T21 |
| M18 | `claimed_issues`: the `if len(rows) >= SEARCH_LIMIT:` refusal is deleted | T23 |
| M19 | `GitHub._call`: `raise ClaimError(...)` becomes `return out` | T24, T25 |
| M20 | `TRUSTED_ASSOCIATIONS` adds `"CONTRIBUTOR"` | T19[CONTRIBUTOR] |
| M21 | `parse_marker`: `if len(fields) != len(pairs): return None` is deleted | T20[duplicate-field] |
| M22 | `parse_marker`: `lane not in LANES or ` is deleted | T20[unknown-lane] |
| M23 | `cmd_heartbeat`: `marker.took_over if marker else None` becomes `None` | T15 |
| M24 | `cmd_claim`: `took_over = holding.lane` becomes `took_over = None` | T7 |
| M25 | `_system_run`: `encoding="utf-8", errors="replace"` becomes `text=True` | T27 (Windows only: cp1252) |
| M26 | `cmd_check`: the stale branch returns `EXIT_HELD` | T5, T6[six-hours-and-a-second] |
| M27 | profile: the `hxi` table row is deleted | T29 |
| M28 | profile: `## Claims (Standing Order)` is renamed | `test_each_section_has_exactly_one_owner`, T29 |
| M29 | profile: P-BF-1's extra sentence is reverted | `test_log_trim_rules_hold_in_the_profile` |
| M30 | profile: P-BF-3 is reverted | `test_log_trim_rules_hold_in_the_profile` |
| M31 | profile: the claim command text is changed | `test_orchestrator_profile_carries_the_procedure` |
| M32 | `branch_check`: `"status", "--porcelain", "--untracked-files=all"` becomes `"status", "--porcelain"` | T7[branch-clean], T9 (the fakes' key), T39[untracked-hidden-by-config] |
| M33 | `branch_check`: `if code == 1 and not err.strip():` becomes `if code == 1:` | T40[broken-ref] |
| M34 | `comments`: `if not pages or not all(...)` becomes `if not all(...)` | T30[empty-output] |
| M35 | `comments`: `if not all(_is_comment(item) for item in items):` becomes `if False:` | T30[item-not-object], T30[item-without-id] |
| M36 | `claimed_issues`: `rows = json.loads(out)` becomes `rows = json.loads(out or "[]")` | T31[empty-output] |
| M37 | `claimed_issues`: `if not isinstance(rows, list) or not all(_is_search_row(row) for row in rows):` becomes `if not isinstance(rows, list):` | T31[row-not-object], T31[row-without-number] |
| M38 | `edit`: `if _comment_id(out) != comment_id:` becomes `if False:` | T32[empty-output], T32[not-json], T32[other-comment] |
| M39 | `branch_check`: the `if not blocks: raise ClaimError(...)` lines are deleted | T33[empty-output] (T33[not-porcelain] is now refused by `_worktree_record`) |
| M40 | `holder_of`: ` and marker.reason != LOST` is deleted | T34 |
| M41 | `_Parser.error`: the message is passed without `redact(...)` | T35[issue], T35[lane], T35[unrecognized] |
| M42 | `main`: the `except Exception` clause is deleted | T37 |
| M43 | `cmd_claim`: `_one_line(redact(note))` becomes `_one_line(note)` | T38 |
| M44 | `cmd_release`: `_one_line(redact(note))` becomes `_one_line(note)` | T38 |
| M45 | `_outbound`: `if _TOKEN.search(body):` becomes `if False:` | T43[post], T43[edit] |
| M46 | `_is_branch`: ` and _TOKEN.search(value) is None` is deleted | T41[claim], T41[heartbeat], T42 |
| M47 | `cmd_heartbeat`: `redact(body.split("\n", 1)[1])` becomes `body.split("\n", 1)[1]` | T44 |
| M48 | `branch_check`: `for path in paths:` becomes `for path in paths[:1]:` | T45[second-clean], T45[second-dirty] |
| M49 | `branch_check`: the `if not _OID.fullmatch(out.strip()):` refusal is deleted | T46[rev-parse-empty], T46[rev-parse-not-an-id] |
| M50 | `branch_check`: `if not _DIGITS.fullmatch(count):` becomes `if not count.isdigit():` | T46[count-not-ascii] |
| M51 | `_worktree_record`: the `if not _OID.fullmatch(record.get("HEAD", "")):` refusal is deleted | T46[worktree-head-not-an-id] |
| M52 | `_worktree_record`: `if key not in _WORKTREE_KEYS or key in record:` becomes `if key in record:` | T46[worktree-unknown-label] |
| M53 | `branch_check`: the `if not _is_status(status):` refusal is deleted | T46[status-newline], T46[status-not-porcelain] |
| M54 | `_is_id`: `type(value) is int` becomes `isinstance(value, int)` | T47[comment-id-boolean], T47[patch-id-boolean], T47[post-id-boolean], T47[search-number-boolean] (by its last-call assertion: the reverted guard reads `issues/True/comments`, which the double answers with HTTP 404, as `gh` does) |
| M55 | `_is_comment`: ` or not _COMMENT_KEYS.issubset(item)` is deleted | T47[comment-body-missing] |
| M56 | `_is_comment`: `and _parse_time(created) is not None` is deleted | T47[comment-time-not-utc] |
| M57 | `_worktree_record`: `if not first.startswith("worktree ") or first == "worktree ":` becomes `if False:` | T46[worktree-tab-header] |
| M58 | `_worktree_record`: the `if ("branch" in record) == ("detached" in record):` refusal is deleted | T46[worktree-head-only] (a `KeyError`: exit 1 as `UNEXPECTED`, which fails the unreadable-message assertion) |
| M59 | `branch_check`: before `listing = self._call(["git", "worktree", "list", "--porcelain"]).replace("\r\n", "\n")` the round-2 early return is inserted: `code, out, err = self._run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], None)`, `if code == 1 and not err.strip():`, `return True, f"no branch {branch} on this host and no worktree holds it, so nothing here to discard"` | T48[unborn-clean] (no status call), T48[unborn-dirty] |
| M60 | `_worktree_record`: `return record if record["bare"] == "" and not set(record) & {"HEAD", "branch", "detached"} else None` becomes `return record if record["bare"] == "" else None` | T46[worktree-bare-with-branch] |
| M61 | `_worktree_record`: `return record if record["branch"].startswith("refs/heads/") and record["branch"] != "refs/heads/" else None` becomes `return record if record["branch"].startswith("refs/heads/") else None` | T46[worktree-branch-empty] |

## 9. Focused check and process facts

**Focused check** (5 targets):
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1373_issue_claim.py tests/test_standing_orders_layout.py tests/test_ad1391_s5_standing_orders.py tests/test_bf943_captain_document_write_refusal.py "tests/test_run_test_gate.py::test_the_default_worker_count_is_the_measured_twelve" -q -n 0`

T39, T40, T45 and T48 run real `git` under `tmp_path`; the focused check still makes no GitHub call.

**How the set was built:** Grep over `tests/` for `orchestrator\.agent\.md|"CLAUDE\.md"|\.agent\.md"` gave 4 files (section 14). `test_run_test_gate.py` reads the profile in one test only (`:272-273`). `test_bf943...` names `CLAUDE.md` as a protected path (`:36`, `:43`) and is included because it is cheap.

**Not added:** `tests/test_ad1270b_architecture_fitness.py`. Its checker scans `src/` only (`scripts/check_architecture_principles.py:155`, `:361`), and nothing under `src/` changes.

**Census:** automatic (`run_test_gate.py:1370-1396`). No fast-teardown list (the new file uses no runtime fixture). CI shards weigh an unknown file by node count (`ci_shards.py:219`).

**Ledger pair:** regenerated after P-TR-1 and P-TR-2. No configuration setting.

## 10. Review properties (for the Diff Reviewer)

1. The script never treats a failed `gh` or `git` call, or an answer of a shape it does not read, as a free issue, a clean branch or a confirmed write: each answer passes one named check (D10), and anything else ends in exit 1 with no write after it. Refused: a non-zero exit; an unparseable or empty payload where one is due; a comment missing any of `id`, `body`, `created_at`, `author_association`, or with an id that is not a positive JSON integer (`true` included), or a `created_at` not of the form `YYYY-MM-DDTHH:MM:SSZ`; a search row without an integer `number` or a string `title`; a write reply whose id is not an integer or names another comment; `rev-parse` exit 1 with a diagnostic, or exit 0 without an object id; a count that is not ASCII digits; a worktree record git does not document; a status line not of the form `XY <path>`; a full search page. A valid `[]` is still free and an empty status is still clean. No takeover is allowed before every worktree holding the branch is read, whether or not the branch has a ref; the first with changes refuses. A worktree record with `bare` beside `HEAD`, `branch` or `detached`, or with an empty branch name, is a record git does not document. Untracked files count as changes whatever `status.showUntrackedFiles` says.
2. No output path prints or posts a token. Every printed string passes `_say` or, for usage errors, `_Parser.error`, both of which redact; an unexpected exception is exit 1 through `_say`; a `--note` is redacted before it is posted; a token-shaped `--branch` is exit 2 before any call; a marker whose branch is token-shaped is not a claim; a heartbeat redacts the text it copies; `GitHub.post` and `GitHub.edit` refuse a body still holding a token-shaped string; `--help` still prints. The script never calls `gh auth` and never reads a token variable.
3. `parse_marker` accepts only a trusted association and a whole first-line marker with exactly the allowed fields, a known lane, a valid branch and valid times.
4. `holder_of` is the D3 fold and nothing else, in `(created_at, id)` order; a `lost` marker frees nothing, so a lane racing itself keeps its earlier claim.
5. `claim` writes nothing when another lane holds a fresh claim, or a stale one without `--takeover`, or when the branch check refuses or fails. After posting, it keeps the claim only if the re-read fold names its own comment; otherwise it edits that comment to `lost`.
6. `heartbeat` and `release` write only for the holding lane. `heartbeat` edits the holder's comment (never posts), changes only its first line apart from redacting token-shaped text in the rest, and keeps `since` and `took_over`.
7. The profile's **Claims** lane table equals `LANES`. **Claims** occurs once, and each pointer `(**Claims**)` resolves to it.
8. Session Log Trim: a due `extra` entry triggers the same steps as this session's own; the request's `session_id` stays the top-level one; no HXI-lane exemption changes.
9. No sentence of 60 or more characters is duplicated across the governed files (`test_no_sentence_is_duplicated_across_instruction_files`).
10. Only these files change: `scripts/issue_claim.py`, `tests/test_ad1373_issue_claim.py`, `tests/test_standing_orders_layout.py`, `.github/agents/orchestrator.agent.md`, `CLAUDE.md`, `PROGRESS.md`, `DECISIONS.md`, the ledger pair, and this contract.

## 11. What This Does NOT Change

- S3, the runtime claim through `GitHubIssueClient` (`cognitive/repair_issue.py`). It moves with AD-1336 child 1 (#1558).
- The gate lock, the handoff files, the direction notes, Project #2.
- The HXI lane's exemptions and handoff. Its adoption is the Captain's paste (section 17).
- `trim-watch.ps1` (#2043 S2 and S3, installed by the Captain).
- Branches on another host, which are invisible to the takeover check (one host today).

## 12. Tracking

- `PROGRESS.md` (P-TR-1) and `DECISIONS.md` (P-TR-2); then regenerate the ledger pair. No roadmap row.
- **On #1906:** record the decisions (D1 to D9) and the Design line. Record S3's move on #1558. Close #1906 after the live check (section 17), not at merge.
- **On #2043:** record S1 as merged (its first Done-when item). The issue stays open for S2 and S3.

## 13. Acceptance Criteria

1. Section 6 is applied as written, and the oracle's files match it byte for byte.
2. The focused check passes. T1 to T28 and T30 to T48 fail on the base (the script is missing); T29 fails after commit 1 alone.
3. M1 to M61 are each killed by the tests named in section 8; M25 only on Windows.
4. One broad gate with a receipt (the orchestrator's). `scripts/gen_ad_ledger.py --check` passes.
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-12-09, main `d9ef9caf`, the checkout's HEAD by `git rev-parse HEAD`)

**`.github/agents/orchestrator.agent.md`:**
- `:77` Progress comments: "An item's clock starts at its first Architect bridge call or Builder delegation", "...or posts at once. At most five lines, no findings detail:".
- `:87` `## Backlog Burn-Down Mode (Standing Order)`, once.
- `:93-94` scope and selection.
- `:127` Activation.
- `:131-138` Delegated authority; `:133` item 1, the exact line.
- `:140` envelope; `:144-151` Captain conditions.
- `:182-192` Stopping; `:188` "a log trim".
- `:194-202` Session Log Trim; `:196` "...goes on to its merge or park. If `trim_due` is `true` after a merge or a park:"; `:198` step 2; `:199` step 3 "`session_id` (taken from the status file)".

**`CLAUDE.md`:** `:50` ends "Brief either reviewer with properties to verify, not attack scenarios."; `:52` `## Environment`.

**Scripts:**
- `scripts/run_test_gate.py:293` `class GateLock`; `:1370-1396` `_tracked_test_census`.
- `scripts/ad_ceiling.py:44-56` `_run` (UTF-8, not `text=True`); `:92-96` the limit guard.
- `scripts/nightly_status.py:770-777` `_say`; `:780-785` `main(arguments, *, environ, now)`.

**Tests:**
- `tests/test_ad1391_nightly_status.py:27-35` the `_load` pattern.
- `tests/test_standing_orders_layout.py`:
  - `:50` GOVERNED includes CLAUDE.md; `:65-85` OWNERS (`:75-76` the two lines in P-TL-1); `:101-132` PROCEDURE (`:131-132` the closing lines).
  - `:150` `_POINTER`; `:372-381` owners test; `:384-396` duplicate-sentence test (which counts duplicates within one file too, `:240-246`).
  - `:654-664` trim constants; `:682-711` `_log_trim_problems` (`:685` "owns three rules"); `:717-746` planted cases (`:745-746` the last row and `)`); `:749-768` trim tests; `:774-786` pointer paths.
- `tests/test_run_test_gate.py:254`, `:272-273`.
- `tests/test_ad1391_s5_standing_orders.py:24-25`, `:86-90`.
- `tests/test_bf943_captain_document_write_refusal.py:36`, `:43`.

**Trackers:** `PROGRESS.md:1` `# ProbOS Progress` (`grep -c` gives 1); `DECISIONS.md:11` `## Era V -- Civilization (Phases 31-36)` (`grep -c "Civilization (Phases 31-36)"` gives 1).

**Other:**
- `pyproject.toml:9` `requires-python = ">=3.12"`.
- `scripts/ci_shards.py:43`, `:219`; `scripts/check_architecture_principles.py:155`, `:361`.
- Line endings: `git ls-files --eol` reports `i/lf w/crlf` for the profile, `CLAUDE.md`, `PROGRESS.md`, `DECISIONS.md` and `tests/test_standing_orders_layout.py`.

**Outside the repository (read 2026-12-10 ~00:30Z):**
- `d:/ProbOS/logs/session-log-status.json`: top-level `session_id` c0314129...; `extra[0]` = {`folder` `D:\ProbOS-speech`, `session_id` d5af8105..., `size_mib` 57.3, `trim_due` false}.
- `C:\Users\seang\.vscode-agent-host\trim-watch.ps1`:
  - `:185`: a request whose `session_id` differs is not acted on, in the clean-shutdown path.
  - `:193-207` `Test-Idle`: the host listing via `Test-MainDirs` (`:93`), this session's log age, its last turn.
  - `:1136-1139` `Invoke-ExtraTrims`; `:1881-1887` the trim run's idle check.
- `d:/ProbOS/logs/orchestrator-speech-handoff.md`: `:5-6` (home folder; follows the profile), `:39-41` (no status file, no trim request, own stop marker, own handoff), `:45` (shared gate lock), `:47` (recovers after a host restart).
- Handoff files exist (Glob over `d:/ProbOS/logs`): `orchestrator-handoff.md`, `orchestrator-speech-handoff.md`.
- `git branch --list "*speech*" "*hxi*" "*ad-1378*"` shows `+ feat/ad-1378-s0-music-host-20261129` and others: all lanes share this ref store.

**External:**
- `gh search issues` has `--match {title|body|comments}` and `--state` (cli.github.com/manual/gh_search_issues).
- `gh api` has `--paginate`, `-X`, `--input -`, and `{owner}`/`{repo}` placeholders (cli.github.com/manual/gh_api).

**Round-1 repair (2026-12-10), the evidence the amendment rests on:**
- The orchestrator's probes (`logs/architect/inputs/probe_findings.py`, `probe_samelane.py`, 01:48Z), each with its premise asserted:
  - R1: `status.showUntrackedFiles=no` empties `status --porcelain`, and `--untracked-files=all` shows the file.
  - R3: a broken ref gives `rev-parse` exit 1 with `warning: ignoring broken ref ...`; a missing ref gives exit 1 with an empty stderr.
  - R4: empty and `[null,17]` comment reads, empty search output, a non-JSON PATCH reply and an empty worktree list are all accepted.
  - R2: exit 2 with the token on stderr.
  - S-1: a same-lane `lost` marker frees the holder; the two-lane control keeps it.
- The orchestrator's read-only `gh` 2.88.1 run (01:35Z):
  - `GitHub.comments(1968)` read 313 comments over 4 pages, GitHub's own count.
  - 313 of 313 carry `author_association` `OWNER`.
  - `claimed_issues()` returned `[1906]` for a comment posted at 01:17Z and searched at 01:35Z.
- The orchestrator's real-git `branch_check` run: an absent branch clean, 5 unpushed commits refused, a merged clean branch clean, a dirty checkout refused.
- `pyproject.toml:9` `requires-python = ">=3.12"`; `.github/workflows/ci.yml:54` `python-version: '3.12'`. `_Parser` overrides only the public `ArgumentParser.error` and calls the public `exit`.
- `.gitmodules` is absent (Glob), so no submodule status setting applies to the worktree check.
- `tests/test_ad1391_map_capture.py:144-153`: the hermetic git pattern that T39 and T40's fixture follows. `tests/test_ad1359_followup_review_suggestions.py:35`: skip without git.

**Round-2 repair (2026-12-10), the evidence the amendment rests on:**
- The orchestrator's probes (`logs/architect/inputs/probe_r2findings.py`, 02:48Z, Windows git 2.53), each with its premise asserted:
  - F1: a `ghp_` branch was posted unredacted in the claim marker and kept in the `lost` marker.
  - F2: `git worktree add` of a held branch exits 128; with `--force` a second worktree holds it, and `branch_check` never read it.
  - F4: `rev-parse` exit 0 with empty stdout, and a header-only worktree record, each let a takeover write.
  - F5: `{"id": true}` was accepted as a POST and a PATCH reply, and a comment without `body` was accepted.
- git-scm.com/docs/git-worktree, Porcelain Format (read 2026-12-10): a record starts with `worktree` and ends with an empty line; the labels shown are `HEAD`, `branch`, `detached`, `bare`, `locked`, `prunable`, and `locked` and `prunable` may carry a reason. The page lists no other label, so `_worktree_record` refuses any other.
- In Python `isinstance(True, int)` is true, hence `type(value) is int`; `"\u0660".isdigit()` is true and `int("\u0660")` is 0, hence ASCII `[0-9]+`.

## 15. Absence Verified (2026-12-09)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | No claim mechanism exists | Grep `probos-claim\|issue_claim`, repository excluding `logs/` | none | yes |
| A2 | No label, assignee or project write marks work | Grep `assignee\|claimed:\|--add-label\|--label\|item-edit\|In Progress` over `.github/**`, `scripts/**`, `CLAUDE.md`, `.claude/agents/*.md` | only gate `--label` (`run_test_gate.py:2882`, `nightly_gate.py:352`, `wave-close-precheck.ps1:234`, `wave-orchestrator.ps1:1134`) and profile/CLAUDE.md gate lines; workflows: Grep `labels\|assign\|issues: write\|projects` over `.github` gives `copilot-instructions.md:90` (AD numbering) and `ci.yml:121` (shards) only | yes |
| A3 | No open issue carries a claim-like label | Grep the `labels` values in `logs/architect/inputs/open-issues.json` | 191 issues, 90 labelled, 0 matching `claim\|lane\|progress\|wip\|assigned` | yes, as of that snapshot. Assignees, Project #2 and the full label list were **not checked** (gh refused) |
| A4 | No **Claims** section or pointer exists | Grep `\bClaims\b\|issue_claim` over the governed files and agent profiles | `copilot-instructions.md:28` (a sentence, not a heading) and `diff-reviewer.agent.md:58` (bold text, outside GOVERNED) | yes |
| A5 | No `scripts/issue_claim*` or `tests/test_ad1373*` exists | Glob | none | yes |
| A6 | Session Log Trim never mentions `extra` | Grep `extra\|other lane\|HXI lane` in the profile | `:48` (size findings), `:167` and `:169` (nightly) | yes |
| A7 | No selection rule skips another lane | the same Grep; Read of `:87-153` | no hit in `:87-153` | yes |

## 16. Check again at build time

- **BF-1048 (#2119)** changes `PROGRESS.md` and `DECISIONS.md` at the same anchors. If it merges first, P-TR-1 and P-TR-2 still match once (the anchors are unchanged). Apply both on the merged base and regenerate the ledger.
- **`gh issue list --search '"probos-claim" in:comments'`** matched #1906 on 2026-12-10 (the orchestrator's read-only run); section 17 step 3 checks it again.
- **Empty answers (round-1 repair).** Before the candidate is frozen, run these two read-only commands; each must print `[]`:
  - `gh api --paginate "repos/{owner}/{repo}/issues/<an open issue with no comments>/comments?per_page=100"`
  - `gh issue list --state open --search '"zq-ad1373-no-such-phrase" in:comments' --json number,title --limit 1000`

  If either prints nothing, the empty-output refusal (T30, T31) would refuse a normal path: stop and report.
- **Real answers through the round-2 checks.** Before the candidate is frozen, run these read-only commands with its script: `check 1906 --lane hxi --json` must exit 3 with `holder.lane` `main` (this lane holds #1906 since the round-2 write run), and `list --json` must exit 0. An exit 1 naming a comment or a search row means `_is_comment` or `_is_search_row` refuses GitHub's real answer (for example its `created_at` form): stop and report.
- Re-run the P-OR, P-BF and P-TL SEARCH counts if `.github/agents/orchestrator.agent.md` or `tests/test_standing_orders_layout.py` moved after `d9ef9caf`.

## 17. Live check (after merge)

1. **Main lane.** Re-read **Claims**. Claim the next item at its first build step, and post its heartbeat at the next progress point.
2. **HXI lane.** The Captain pastes this direction; nothing in `D:\ProbOS-speech` is changed by this contract:
   > Captain's direction (2026-12-xx UTC), for the HXI lane: AD-1373 merged. **Claims** in `.github/agents/orchestrator.agent.md` (read it from a worktree on current `origin/main`) now applies to you as lane `hxi`. At your next safe point: run `d:/ProbOS/.venv/Scripts/python.exe scripts/issue_claim.py claim <issue> --lane hxi --branch <branch>` for each issue you have in hand; heartbeat at each progress point; release on closure or park; skip an issue for which `check` exits 3 or 4. Record this in your handoff.
3. **List.** `d:/ProbOS/.venv/Scripts/python.exe scripts/issue_claim.py list` shows a `main` row and an `hxi` row. A missing row is inconclusive, not a query fault: GitHub's search index lags by a time not characterised (on 2026-12-10 a comment posted at 01:17Z was matched by 01:35Z). For a missing row, run `check <issue> --lane main` (exit 3 confirms the claim exists), and run `list` again after 30 minutes, a budget for this check rather than a GitHub guarantee. If the row is still missing, record it on #1906 as an indexing observation.
4. **Collision.** `check <hxi's issue> --lane main` exits 3 and writes nothing.
5. **Takeover (staged on #1906, before closing it).** The `main` lane holds #1906 from the round-2 write-path run (comment 7572696489), and D3 ignores a held marker that neither claims a free issue nor names the holder in `took_over`. So the staged marker carries `took_over=main`, which makes it the holder whether `main` holds #1906 or the issue is free.
   - **Stage.** The orchestrator posts by hand a comment whose first line is `probos-claim v1 lane=hxi state=held branch=live-check/ad-1373-none since=<now-7h> heartbeat=<now-7h> took_over=main`, and whose second line is "Live check of AD-1373: a staged stale claim for the takeover test."
   - **Precondition.** `check 1906 --lane main --json` exits 4 with `result` `stale`, `holder.lane` `hxi` and `holder.comment_id` the staged comment's id. On any other answer, stop: run no takeover, and record the answer on #1906.
   - **Takeover.** `claim 1906 --lane main --branch <merged branch> --takeover --json`: exit 0 and `result` `took_over`; the new comment's first line ends ` took_over=hxi`, and its text records "no branch live-check/ad-1373-none on this host".
   - **Release.** `release 1906 --lane main --reason closed --json`: exit 0, `result` `released`; then `check 1906 --lane hxi --json` gives `result` `free`.
6. **Record** steps 3 to 5 on #1906 with their comment ids, then close #1906 with the comment proposed in the consult answer.

## 18. Prior Art and Blind Spots

- **rust-lang triagebot** (`@rustbot claim`, [forge.rust-lang.org/triagebot/issue-assignment](https://forge.rust-lang.org/triagebot/issue-assignment.html)). It claims by assignment, and when it cannot assign the user it records the claim by editing a top-level comment. **Adapted:** the comment record, since assignment cannot tell our lanes apart. Its docs describe no stale release, so ours is our own.
- **Kubernetes Lease** ([kubernetes.io/docs/concepts/architecture/leases](https://kubernetes.io/docs/concepts/architecture/leases/)): `holderIdentity`, `renewTime`, `leaseDurationSeconds`; takeover after expiry. **Adopted:** a heartbeat plus a duration. **Adapted:** Kubernetes acquires a lease by a conditional update; GitHub comments have none, so we post, re-read and fold, first comment wins.
- **Internal:** `docs/research/reference-projects.md` checked; no listed project covers issue claiming, so none was examined and no row is updated. Date used: 2026-12-09. Overdue rows (for example AG-UI, "never") were considered and deferred as unrelated.
- **Blind spots and how they are handled:**

  | Blind spot | Handling |
  |---|---|
  | Public repository comments by outsiders | Association filter (D2) |
  | Simultaneous claims | Fold and `lost` (D3) |
  | A heartbeat skipped along with a progress comment | Decoupled (D4) |
  | Search lag | `check` is authoritative (D7) |
  | Branches on another host | Recorded limit (section 11) |
  | Token leakage | Single redacting output path (D8) |
  | A trim killing the other lane's turn | Stated in the addendum until #2043 S2 |

  Considered and deferred: a `list` filter by lane, and the Project #2 Status mirror.
- **License posture:** standard library only. `gh` is the operator's existing tool, already called by `scripts/ad_ceiling.py`. No new dependency and no `THIRD_PARTY_LICENSES` entry.

Sources:
- [triagebot issue assignment (forge.rust-lang.org)](https://forge.rust-lang.org/triagebot/issue-assignment.html)
- [rustbot guide (rustc-dev-guide)](https://rustc-dev-guide.rust-lang.org/rustbot.html)
- [Kubernetes Leases](https://kubernetes.io/docs/concepts/architecture/leases/)
- [gh search issues manual](https://cli.github.com/manual/gh_search_issues)
- [gh api manual](https://cli.github.com/manual/gh_api)
