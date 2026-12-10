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
