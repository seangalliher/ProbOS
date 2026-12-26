"""AD-1377 (#1934): one GitHub issue, its pull requests, and whether the running vessel holds them.

``IssueLookup`` reads one repository, the operator's (``agentic_tools.issue_lookup_repository``). A number names an
issue. An AD or BF id is matched exactly, in titles and then in bodies, because GitHub's search is a word search; when
that does not leave one issue, the candidates are returned and none is chosen.

Pull requests come from the issue's timeline: most pull requests here name their issue without ending it. A merged one
is in the running vessel when its merge commit is an ancestor of ``boot_commit``, the commit read once at the vessel's
start, by GitHub's compare answer; when that gives no yes or no, the fact is None, unknown.

``IssueFacts.text`` holds everything people wrote (title, labels, logins, body, comments). It is untrusted; the caller
frames it (``tools.github_issue_tool``). The other fields are numbers, dates and checked words.

Secret values the ship knows are replaced (AD-1337) before any text is cut, each time an answer is made: the held copy is
the text as GitHub gave it, so a value learned after the read is replaced too. The executor masks every tool's answer, but
after the cut that is too late: a value across it would go out in two halves, and a replacement can be the longer text.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Final, Literal

from probos.cognitive.github_reader import GitHubPage, GitHubReader, GitHubReadFailed, GitHubReads
from probos.fault_issue_filings import valid_repository_url

if TYPE_CHECKING:
    from probos.security.secret_masking import SecretMasker

logger = logging.getLogger(__name__)

DEADLINE_SECONDS: Final = 30.0
HOLD_SECONDS: Final = 300.0
HOLD_MAX: Final = 32
PAGE_SIZE: Final = 100
TIMELINE_PAGES: Final = 3
PULLS_SHOWN: Final = 5
CANDIDATES_SHOWN: Final = 10
MAX_TEXT_CHARS: Final = 200_000
CANDIDATE_TITLE_CHARS: Final = 160
CUT_NOTE: Final = " (cut)"

_NUMBER = re.compile(r"#?([0-9]{1,7})")
_ID = re.compile(r"(AD|BF)-([0-9]{1,5}[a-z]?[0-9a-z]{0,4})", re.IGNORECASE | re.ASCII)
_COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
_TIME = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})T[0-9:.]{8,16}Z")


@dataclass(frozen=True)
class IssueReference:
    """What was asked for: ``text`` in one spelling, and ``number`` when it is a number."""

    text: str
    number: int | None = None


@dataclass(frozen=True)
class PullRequestFacts:
    """``merged`` is None when the pull request was not read; ``running`` is None when ancestry is unknown."""

    number: int
    merged: bool | None = None
    merged_on: str = "unknown"
    state: str = "unknown"
    running: bool | None = None


@dataclass(frozen=True)
class IssueFacts:
    """One issue. ``look_up`` gives ``text`` masked and limited; only the copy it holds has GitHub's own text."""

    number: int
    found_by: str
    state: str
    state_reason: str
    created_on: str
    updated_on: str
    read_at: str
    pulls: tuple[PullRequestFacts, ...]
    pulls_left_out: int
    history_left_out: bool
    text: str


@dataclass(frozen=True)
class NoSingleIssue:
    """No one issue: ``partial`` says GitHub gave only a part of its search."""

    kind: Literal["none", "candidates", "pull_request"]
    candidates: tuple[tuple[int, str], ...] = ()
    left_out: int = 0
    partial: bool = False


def _is_number(value: object) -> bool:
    """Whether ``value`` is a usable issue or pull request number: a whole number of one to seven digits."""
    return type(value) is int and 0 < value < 10**7


def parse_reference(value: object) -> IssueReference | None:
    """``1934``, ``"#1934"`` or an AD or BF id as a reference; None for anything else."""
    if type(value) is int:
        value = str(value) if _is_number(value) else ""
    if type(value) is not str:
        return None
    asked = value.strip()
    if found := _NUMBER.fullmatch(asked):
        number = int(found[1])
        return IssueReference(f"#{number}", number) if number else None
    if found := _ID.fullmatch(asked):
        return IssueReference(f"{found[1].upper()}-{found[2].lower()}")
    return None


def _plain(text: object) -> str:
    """``text`` with each character that is not printable, other than a line end and a tab, as a space."""
    if type(text) is not str:
        return ""
    lines = text.replace("\r\n", "\n").replace("\r", "\n")
    return "".join(ch if ch in "\n\t" or ch.isprintable() else " " for ch in lines)


def _line(text: object) -> str:
    """``text`` on one line, whole: the sections page it, so a cut here would be a loss that no notice shows."""
    return " ".join(_plain(text).split())


def _candidate_title(text: object, mask: Callable[[str], str]) -> str:
    """A title for the list of candidates, on one line, masked. A longer one is then cut and ends with ``CUT_NOTE``."""
    title = mask(_line(text))
    return title if len(title) <= CANDIDATE_TITLE_CHARS else title[:CANDIDATE_TITLE_CHARS] + CUT_NOTE


def _word(value: object) -> str:
    return value if type(value) is str and re.fullmatch(r"[a-z_]{1,24}", value) else "unknown"


def _day(value: object) -> str:
    found = _TIME.fullmatch(value) if type(value) is str else None
    return found[1] if found else "unknown"


def _is_commit(value: object) -> bool:
    return type(value) is str and _COMMIT.fullmatch(value) is not None


def _pull_requests(events: list[dict[str, Any]], repository: str) -> set[int]:
    """The numbers of the repository's pull requests that name the issue."""
    found: set[int] = set()
    for event in events:
        source = event.get("source") if event.get("event") == "cross-referenced" else None
        issue = source.get("issue") if type(source) is dict else None
        if (
            type(issue) is dict and "pull_request" in issue and _is_number(issue.get("number"))
            and valid_repository_url(repository, issue.get("repository_url"))
        ):
            found.add(issue["number"])
    return found


def _issue_text(issue: dict[str, Any], events: list[dict[str, Any]]) -> str:
    """Everything people wrote on the issue, in reading order, not masked. Once the parts pass ``MAX_TEXT_CHARS`` the
    later comments are left out whole, which bounds what is held and cuts through no value."""
    raw_labels = issue.get("labels")
    labels = [_line(label.get("name")) for label in raw_labels if type(label) is dict] if type(raw_labels) is list else []
    parts = [
        f"Title: {_line(issue.get('title'))}", f"Labels: {', '.join(labels) or 'none'}", "",
        "Body:", _plain(issue.get("body")).strip() or "(empty)",
    ]
    comments = [event for event in events if event.get("event") == "commented"]
    for place, comment in enumerate(comments, 1):
        if sum(map(len, parts)) > MAX_TEXT_CHARS:
            parts += ["", "(The later comments are left out.)"]
            break
        actor = comment.get("actor")
        login = _line(actor.get("login")) if type(actor) is dict else ""
        role = _line(comment.get("author_association")).lower()
        parts += [
            "", f"Comment {place} of {len(comments)}, by {login or 'unknown'} ({role or 'role unknown'}), "
            f"{_day(comment.get('created_at'))}:", _plain(comment.get("body")).strip() or "(empty)",
        ]
    return "\n".join(parts)


def _search_items(page: GitHubPage, repository: str) -> tuple[list[dict[str, Any]], bool]:
    """The repository's issues in a search answer, and whether they are only a part of what GitHub found."""
    raw = page.data.get("items") if type(page.data) is dict else None
    if type(raw) is not list:
        raise GitHubReadFailed("unexpected", 200)
    items = [
        item for item in raw
        if type(item) is dict and _is_number(item.get("number"))
        and valid_repository_url(repository, item.get("repository_url"))
    ]
    partial = (
        page.more or page.data.get("incomplete_results") is not False or page.data.get("total_count") != len(items)
    )
    return items, partial


class IssueLookup:
    """Reads issues of one repository, one lookup at a time. A found issue is held for ``HOLD_SECONDS``, so that the
    sections of one read fit together and crew who ask together cost one set of requests. It is held as GitHub gave it,
    in memory only, and masked for each answer."""

    def __init__(
        self, *, repository: str, reader: GitHubReader, boot_commit: str | None,
        secret_masker_fn: Callable[[], SecretMasker | None],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.repository = repository
        self.boot_commit = boot_commit
        self._reader = reader
        self._secret_masker_fn = secret_masker_fn
        self._clock = clock
        self._lock = asyncio.Lock()
        self._held: dict[str, tuple[float, IssueFacts]] = {}

    def masked(self, text: str) -> str:
        """``text`` with each secret value the ship knows now replaced (AD-1337): the one way to the masker.
        ``GitHubReadFailed`` when there is no masker yet, when a pass fails or raises, and when a second pass would
        still change the text, because a replacement can complete another known value."""
        code, reason = "unexpected", "a pass failed, or a replacement completed another known value"
        try:
            masker = self._secret_masker_fn()
            if masker is None:  # early in the vessel's start: a later call can succeed
                code, reason = "unreachable", "the ship has not built its masker yet"
            else:
                outcome = masker.mask_text(text)
                settled = not outcome.names or masker.mask_text(outcome.text).text == outcome.text
                if settled and not outcome.failed:
                    if outcome.names:
                        logger.warning("AD-1377: known secret values were replaced, names=%s", sorted(outcome.names))
                    return outcome.text
        except Exception as error:  # by type name only: its text can hold a value
            reason = type(error).__name__
        logger.warning("AD-1377: text for the crew was not masked and is withheld: %s", reason)
        raise GitHubReadFailed(code)

    async def look_up(self, reference: IssueReference) -> IssueFacts | NoSingleIssue:
        """The issue ``reference`` names, masked with the values known at this call. ``GitHubReadFailed`` when the ship
        cannot mask (then GitHub is not asked), or when GitHub gives no answer in ``DEADLINE_SECONDS``."""
        self.masked("")  # a ship that cannot mask sends nothing and holds nothing
        try:
            async with asyncio.timeout(DEADLINE_SECONDS), self._lock:
                held = self._held.get(reference.text)
                if held is not None and self._clock() - held[0] < HOLD_SECONDS:
                    found: IssueFacts | NoSingleIssue = held[1]
                else:
                    async with self._reader.reads() as reads:
                        found = await self._read(reads, reference)
                    if isinstance(found, IssueFacts):
                        self._hold(reference.text, found)
        except TimeoutError:
            raise GitHubReadFailed("unreachable") from None
        if isinstance(found, NoSingleIssue):
            return found
        text = self.masked(found.text)
        if len(text) > MAX_TEXT_CHARS:
            text = text[:MAX_TEXT_CHARS] + "\n(The rest of the text is left out.)"
        return replace(found, text=text)

    def _hold(self, key: str, facts: IssueFacts) -> None:
        self._held.pop(key, None)
        self._held[key] = (self._clock(), facts)
        if len(self._held) > HOLD_MAX:
            del self._held[next(iter(self._held))]

    async def _read(self, reads: GitHubReads, reference: IssueReference) -> IssueFacts | NoSingleIssue:
        if reference.number is not None:
            number, found_by = reference.number, "its number"
        else:
            named = await self._named(reads, reference.text)
            if isinstance(named, NoSingleIssue):
                return named
            number, found_by = named
        try:
            issue = (await reads.get(f"/repos/{self.repository}/issues/{number}")).data
        except GitHubReadFailed as failure:
            if failure.code == "absent":
                return NoSingleIssue("none")
            raise
        if type(issue) is not dict:
            raise GitHubReadFailed("unexpected", 200)
        if "pull_request" in issue:
            return NoSingleIssue("pull_request")
        events, history_left_out = await self._timeline(reads, number)
        named_by = sorted(_pull_requests(events, self.repository), reverse=True)
        pulls = [await self._pull(reads, pull) for pull in named_by[:PULLS_SHOWN]]
        return IssueFacts(
            number=number, found_by=found_by, state=_word(issue.get("state")),
            state_reason=_word(issue.get("state_reason")) if issue.get("state_reason") else "",
            created_on=_day(issue.get("created_at")), updated_on=_day(issue.get("updated_at")),
            read_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            pulls=tuple(pulls), pulls_left_out=len(named_by) - len(pulls), history_left_out=history_left_out,
            text=_issue_text(issue, events),
        )

    async def _named(self, reads: GitHubReads, ident: str) -> tuple[int, str] | NoSingleIssue:
        """The one issue that holds ``ident`` as a whole id, and where; a title that begins with it comes first. After
        an incomplete search none is chosen: an issue it left out could hold the id too."""
        exact = re.compile(rf"(?<![0-9A-Za-z-]){re.escape(ident)}(?![0-9A-Za-z])", re.IGNORECASE | re.ASCII)
        any_partial = False
        for place in ("title", "body"):
            page = await reads.get("/search/issues", {
                "q": f'repo:{self.repository} is:issue in:{place} "{ident}"', "per_page": PAGE_SIZE, "page": 1,
            })
            items, partial = _search_items(page, self.repository)
            any_partial = any_partial or partial
            hits = [item for item in items if exact.search(_plain(item.get(place)))]
            headed = [item for item in hits if place == "title" and exact.match(_plain(item["title"]).lstrip())]
            hits = headed or hits
            if len(hits) == 1 and not any_partial:
                return hits[0]["number"], f"the id in its {place}"
            if hits:
                shown = tuple(
                    (item["number"], _candidate_title(item.get("title"), self.masked))
                    for item in hits[:CANDIDATES_SHOWN]
                )
                return NoSingleIssue("candidates", shown, len(hits) - len(shown), any_partial)
        return NoSingleIssue("none", partial=any_partial)

    async def _timeline(self, reads: GitHubReads, number: int) -> tuple[list[dict[str, Any]], bool]:
        """The issue's events, oldest first, and whether later ones were left unread."""
        events: list[dict[str, Any]] = []
        for page_number in range(1, TIMELINE_PAGES + 1):
            page = await reads.get(
                f"/repos/{self.repository}/issues/{number}/timeline", {"per_page": PAGE_SIZE, "page": page_number},
            )
            if type(page.data) is not list:
                raise GitHubReadFailed("unexpected", 200)
            events.extend(event for event in page.data if type(event) is dict)
            if not page.more:
                return events, False
        return events, True

    async def _pull(self, reads: GitHubReads, number: int) -> PullRequestFacts:
        try:
            data = (await reads.get(f"/repos/{self.repository}/pulls/{number}")).data
        except GitHubReadFailed as failure:
            logger.warning("AD-1377: pull request #%d was not read: %s (HTTP %s)", number, failure.code, failure.status)
            return PullRequestFacts(number)
        if type(data) is not dict or type(data.get("merged")) is not bool:
            return PullRequestFacts(number)
        if not data["merged"]:
            return PullRequestFacts(number, merged=False, state=_word(data.get("state")))
        return PullRequestFacts(
            number, merged=True, merged_on=_day(data.get("merged_at")),
            running=await self._runs(reads, data.get("merge_commit_sha")),
        )

    async def _runs(self, reads: GitHubReads, merged_as: object) -> bool | None:
        """Whether ``merged_as`` is the boot commit or an ancestor of it; None when that is unknown."""
        if self.boot_commit is None or not _is_commit(merged_as):
            return None
        if merged_as == self.boot_commit:
            return True
        try:
            # Files come on the first page only; the second holds the status without them.
            data = (await reads.get(
                f"/repos/{self.repository}/compare/{merged_as}...{self.boot_commit}", {"per_page": 1, "page": 2},
            )).data
        except GitHubReadFailed as failure:
            logger.warning("AD-1377: the commits were not compared: %s (HTTP %s)", failure.code, failure.status)
            return None
        status = data.get("status") if type(data) is dict else None
        if status in ("ahead", "identical"):
            return True
        return False if status in ("behind", "diverged") else None
