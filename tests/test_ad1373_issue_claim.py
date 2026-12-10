"""AD-1373 (#1906): the issue claim protocol, ``scripts/issue_claim.py``.

The command tests drive the script through ``main``, with ``FakeRunner`` standing in for ``gh``
and ``git``; no test reaches GitHub or the network. Tests also call parts directly: ``holder_of``
and ``markers_of`` to read the claim state, ``parse_marker`` in the marker tests, ``GitHub`` in the write test and
``_system_run`` in the system runner test, and the lane table test reads the profile. The
scratch repository tests run real ``git`` on a
repository and a bare remote under ``tmp_path``, with no host configuration file.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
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
PROFILE = REPO_ROOT / ".github" / "agents" / "orchestrator.agent.md"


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


def test_the_profile_lane_table_names_the_scripts_lanes() -> None:
    text = PROFILE.read_text(encoding="utf-8")
    heading = "\n## Claims (Standing Order)\n"
    assert text.count(heading) == 1, "the Claims section is missing or duplicated"
    start = text.index(heading) + len(heading)
    end = text.find("\n## ", start)
    section = text[start:] if end == -1 else text[start:end]

    assert tuple(re.findall(r"^\| `([a-z0-9-]+)` \|", section, re.MULTILINE)) == ic.LANES
    assert "scripts/issue_claim.py" in section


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
