# AD-1428 S2 (#2076): a census test of every call in src/probos that credits an agent, each with a recorded reason, so a new one fails until it says why it does not reward agreeing or dissenting

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20 (amendment round 1: the first execution's one red row, review findings F5 and F7, section 13's shared files)
**Status:** ready to apply after the executed-oracle call (section 19). Its six tests ran once on the first candidate; S1's part 3 table records the result and the row repaired since. The mutation campaign is not executed. **Owning issue:** #2076 (AD-1428), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2076`; S1, S3, S3b and S4 and the Captain's three decisions remain, so the issue stays in progress after this PR.
**Base:** main `862ea38d3ff45b04cdefdc14083d59ccb76a97f5` (2026-12-19, the merge of PR #2204). Every line anchor below is from that tree.
**Number:** AD-1428, assigned in the title of #2076. No BF. (`scripts/ad_ceiling.py` on this tree: ceiling AD-1433, next AD-1434; nothing is allocated here.)
**Kind:** a guard test only. No production file changes.
**Batch:** built with S1 (`prompts/ad-1428-s1-deliberation-shadow.md`) as one batch on one gate, after #1929. S2 is independent of S1 and of #1929 (section 13).
**Estimated size:** one new test file, about 245 lines; two tracker entries.
**Estimated tests:** 6 collected in one new file; none removed.
**Line endings and text:** all new text is ASCII. No added line holds the reviewers' three banned stems (see section 4).

## 1. Interface

| Item | Value |
|---|---|
| New file | `tests/test_ad1428_s2_credit_census.py` |
| `CREDIT_METHODS` | `record_outcome`, `record_outcome_once`, `record_interaction` |
| `credit_calls(source) -> list[tuple[str, str, int]]` | each call of a credit method in one module: (method, relationship type, line) |
| `CREDIT_CENSUS` | `(path, method, relationship type) -> Row(count, kind, reason)`; the relationship type is `""` for the two `record_outcome` methods |
| `CLASSES` | the seven classes a row may take, each with its meaning |
| Receipt label | `ad-1428-s2` (the batch gate receipt covers S1 and S2: section 10) |

## 2. Problem

| Item | Evidence (main `862ea38d3`) | Consequence |
|---|---|---|
| Acceptance line 3 of #2076 | "No path rewards an agent for agreeing or for dissenting. A test asserts this." | No such test exists (section 17, A1) |
| The study missed a path | `docs/research/crew-belief-consistency.md:322` ("Not found: a path where agreeing with peers raises crew trust") | `routers/thread_fanout.py:1217-1277` (`_record_conversation_trust`, AD-958) credits the contributors of a converged chat, up to `conversation_trust_max_outcomes`; `config/system.yaml:2552` arms it. A test is the only durable guard against the next one |
| Credit is written through three methods | `consensus/trust.py:372` (`record_outcome`), `:680` (`record_outcome_once`); `mesh/routing.py:177` (`record_interaction`, `rel_type` default `REL_INTENT`, `REL_SOCIAL` at `:30`) | A scan of those three call names covers every trust write and every Hebbian link write in `src` (limits in section 3) |

## 3. Solution

A test file that parses every module under `src/probos` with `ast`, collects each call whose function is an attribute or a name equal to one of the three credit methods, reads the `rel_type` of each `record_interaction` call (keyword, fourth positional argument, absent, or dynamic), and compares the counts per `(path, method, relationship type)` with `CREDIT_CENSUS`. Each row carries a class and a reason. A new call, a removed call, a call moved to another file or a changed relationship type fails with a message that names the file and says what the next author must do.

**The AD-958 credit** is the one row of class `pending-captain`: a recorded exception that names the Captain's decision 1 on #2076 (disarm `conversation_trust_enabled`, or keep it as an exception) and decides nothing. **The AD-426 endorsement** is a row of class `peer-judgment`: it credits the post's author for a peer's vote, never the voter; the Architect classed it outside the rule on 2026-12-18 and the row says the Captain may reclassify it. Every other row says why it is not a reward for a position.

**What the scan cannot see (the limits, stated once; the test module docstring repeats them as its own):**
- a call through `getattr` with a computed name, `importlib` or `exec` (two guards narrow this: no attribute named after a credit method is read without being called, and no string equal to one appears outside the one `hasattr` at `routers/thread_fanout.py:1240`);
- a trust or Hebbian write through another method name (`create_with_prior`, `set_weight`, `merge_identity_records`, `decay_all`): those set priors, restore, merge or decay, and are outside the census;
- who calls a wrapper whose own call is a row (`federation/peer.py:92` `PeerRegistry.record_outcome` is a row; its callers are rows only because they call a method of the same name);
- the values a producer puts into an effect that is delivered later (`cognitive/crew_finalizer.py:896-899` builds the crew-session trust effects that `cognitive/crew_trust.py:545` delivers);
- code outside `src/probos` (tests, scripts).

Heavier designs rejected:
- **A runtime trace of trust writes** (wrap `TrustNetwork.record_outcome` in a test run): it sees only the paths a test drives; the census sees every call site.
- **A per-call identity by function name** (`module::Class.method`): keys by file are stable under line moves and need no qualname the drafter cannot verify without running Python; a second call in the same file still changes the count.
- **Asserting "no credit for agreement" semantically**: what a call rewards is a judgment; the census makes each judgment explicit and reviewable, which is what the acceptance line can test.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2076.`. Commit subjects carry no `AD-` or `BF-` token. No added line (code, comment, docstring, tracker, commit or PR text) holds the stems f-i-x, c-l-o-s or r-e-s-o-l-v in any case; tracker and commit text also holds none of the status words `scripts/gen_ad_ledger.py:127-131` matches.

1. **Contract.** Subject: `Build prompt for the credit census (#2076)`. Path: `prompts/ad-1428-s2-credit-census.md`.
2. **Apply** section 6, then run section 8.
3. **One Diff Reviewer round** for the batch (section 11).
4. **Commits** (after S1's, same branch):
   - **Test.** Subject: `A census test names every call in src that credits an agent, each with its reason`. Path: `tests/test_ad1428_s2_credit_census.py`.
   - **Trackers.** Subject: `Trackers: the credit census (#2076)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 10, once for the batch), then the PR (section 12).

## 5. Application: may and may not

- **May:** add the test file; insert the two tracker entries; run the focused command, the mutation campaign and `gen_ad_ledger.py`.
- **May not:** edit any file under `src/`; edit `config/system.yaml` (the AD-958 arming is the Captain's decision 1); change a row's class to make a new call pass without the Architect.
- **Hard stops (to the Architect):**
  - the census test is red on the real tree at the base (a count in section 6 differs from the AST): report the measured `(path, method, relationship type)` counts; do not edit a count to the measured value without the Architect;
  - the guard test finds an attribute read or a string other than the one listed;
  - a mutant marked killed below survives.

## 6. Implementation

### Section 1: the test file (new, full text)

`tests/test_ad1428_s2_credit_census.py`:

```python
"""AD-1428 S2 (#2076): the census of every call in src/probos that credits an agent.

#2076's acceptance: no path rewards an agent for agreeing or for dissenting, and a test asserts this. This file is
that test. It parses every module under src/probos with ``ast`` and collects each call of the three methods that
write an agent's standing: ``record_outcome`` and ``record_outcome_once`` (the trust network and the registries that
wrap it) and ``record_interaction`` (the Hebbian router; the call's ``rel_type`` is read too). Each call is counted
in a row of ``CREDIT_CENSUS``, which gives its class and the reason it does not reward a position. A new call, a
removed call, a call moved to another file or a changed relationship type fails here until a row says why.

What the scan cannot see: a call through ``getattr`` with a computed name, ``importlib`` or ``exec``; a trust or
Hebbian write through another method name (``create_with_prior``, ``set_weight``, ``merge_identity_records``,
``decay_all``); who calls a wrapper whose own call is a row; the values a producer puts into an effect delivered
later (``crew_finalizer`` builds the crew-session effects ``record_outcome_once`` delivers); code outside
src/probos. Two guards narrow the first: no attribute named after a credit method is read without being called,
and no string equal to one appears outside the listed ``hasattr``.
"""

from __future__ import annotations

import ast
import functools
from collections import Counter
from pathlib import Path
from typing import NamedTuple

_REPO = Path(__file__).absolute().parents[1]
_SRC = _REPO / "src" / "probos"

CREDIT_METHODS = frozenset({"record_outcome", "record_outcome_once", "record_interaction"})
_REL_POSITION = 3  # record_interaction(source, target, success, rel_type)
DEFAULT_REL = "<default: REL_INTENT>"
DYNAMIC_REL = "<dynamic>"
_THREAD_FANOUT = "src/probos/routers/thread_fanout.py"

CLASSES: dict[str, str] = {
    "verified-result": "a test, a verifier, an approver or the Captain decided the result the credit follows",
    "own-measure": "a reading of the agent's own activity or output; no peer's position enters it",
    "routing-weight": "a routing, strategy, builder-variant or avatar weight, not an agent's trust or social link",
    "peer-or-device": "the trust record of a federation peer or a device, not a crew agent",
    "social-link": "a REL_SOCIAL link strengthened on contact (a reply, a mention, a DM), whatever the message says",
    "peer-judgment": "a peer's vote on a post credits or debits the post's author, never the voter",
    "pending-captain": "rewards agreement; recorded as the one exception until the Captain decides",
}


class Row(NamedTuple):
    count: int
    kind: str
    reason: str


#: (path under the repository, method, relationship type) -> Row. The relationship type is "" for the two
#: record_outcome methods; for record_interaction it is the name or string the call passes, DEFAULT_REL when it
#: passes none, DYNAMIC_REL when the scan cannot read it.
CREDIT_CENSUS: dict[tuple[str, str, str], Row] = {
    ("src/probos/avatars/divergence_detector.py", "record_outcome", ""): Row(2, "own-measure",
        "AD-727 avatar divergence: the gap between one agent's avatar expression and its own measured state lowers or "
        "raises that agent's trust; no peer's view enters"),
    ("src/probos/avatars/divergence_detector.py", "record_interaction", "REL_AVATAR_INTENT"): Row(1, "routing-weight",
        "links an agent to an avatar emotion intent by the match score"),
    ("src/probos/capability_request.py", "record_outcome", ""): Row(1, "verified-result",
        "AD-853: the approver's decision on the agent's own capability request"),
    ("src/probos/cognitive/builder.py", "record_interaction", "REL_BUILDER_VARIANT"): Row(3, "routing-weight",
        "AD-353: build_code to the native or the visiting builder, by the build's result"),
    ("src/probos/cognitive/cognitive_agent.py", "record_outcome", ""): Row(1, "routing-weight",
        "AD-384: an applied strategy's outcome to the strategy advisor, not to the trust network"),
    ("src/probos/cognitive/crew_synth.py", "record_outcome", ""): Row(2, "verified-result",
        "AD-861: the producers of accepted crew-synthesis results (verifier-only agents excluded), and the durable "
        "replay of the same producer effect"),
    ("src/probos/cognitive/crew_trust.py", "record_outcome_once", ""): Row(1, "verified-result",
        "CrewSessionTrustRecorder.drain_pending delivers once each trust effect of a verified crew session result; "
        "crew_finalizer builds the effects from the result's manifest"),
    ("src/probos/cognitive/dreaming.py", "record_outcome", ""): Row(2, "own-measure",
        "_consolidate_trust: agents named in two or more all-success, or all-failed, episodes; it scores episode "
        "outcomes, not agreement"),
    ("src/probos/cognitive/feedback.py", "record_interaction", "'intent'"): Row(2, "routing-weight",
        "AD-234: the Captain's feedback and correction move an intent-to-agent routing weight"),
    ("src/probos/cognitive/feedback.py", "record_outcome", ""): Row(2, "verified-result",
        "the Captain's feedback on an executed plan (each participating agent) and on a correction's retry (the one "
        "agent of the corrected type)"),
    ("src/probos/cognitive/ground_truth.py", "record_outcome", ""): Row(1, "verified-result",
        "AD-528c: a ground-truth provider's VERIFICATION_PASSED or VERIFICATION_FAILED"),
    ("src/probos/cognitive/strategy_advisor.py", "record_interaction", "REL_STRATEGY"): Row(1, "routing-weight",
        "AD-384: whether an applied strategy helped an agent of a type moves the strategy-to-agent-type weight"),
    ("src/probos/federation/a2a/server.py", "record_outcome", ""): Row(1, "peer-or-device",
        "an A2A peer's call outcome, recorded on the federation peer registry"),
    ("src/probos/federation/bridge.py", "record_outcome", ""): Row(2, "peer-or-device",
        "AD-479b and AD-479c: a federation peer's outcome, to its trust record and to the federation Hebbian map"),
    ("src/probos/federation/mcp_server.py", "record_outcome", ""): Row(1, "peer-or-device",
        "an MCP peer's tool-call outcome, to the federation peer registry"),
    ("src/probos/federation/peer.py", "record_outcome", ""): Row(1, "peer-or-device",
        "the federation peer registry writes a peer's outcome to that peer's trust record"),
    ("src/probos/mesh/routing.py", "record_interaction", "REL_AGENT"): Row(1, "routing-weight",
        "record_verification: a verifier-to-target link weighted by a red-team verification result (REL_AGENT)"),
    ("src/probos/proactive.py", "record_interaction", "REL_SOCIAL"): Row(1, "social-link",
        "AD-453: a crew DM strengthens the sender-to-recipient link, whatever the message says"),
    ("src/probos/proactive.py", "record_outcome", ""): Row(2, "own-measure",
        "AD-414: a proactive think that ran (with its duty bonus), and a cycle that ends in silence while "
        "trust_no_response_weight is above 0; neither reads what a peer said"),
    (_THREAD_FANOUT, "record_outcome", ""): Row(1, "pending-captain",
        "AD-958 _record_conversation_trust: a converged group chat credits its distinct contributors, sorted and "
        "capped at conversation_trust_max_outcomes (default 4), which rewards agreement. config/system.yaml arms it. "
        "The Captain's decision 1 on #2076 (disarm conversation_trust_enabled, or keep it as a recorded exception) "
        "is pending; this row records the exception and decides nothing"),
    ("src/probos/runtime.py", "record_interaction", DEFAULT_REL): Row(2, "routing-weight",
        "an intent name to the agent that served it, by the result's success"),
    ("src/probos/runtime.py", "record_outcome", ""): Row(3, "verified-result",
        "AD-1272: a red-team verdict on a produced result, weighted by its Shapley share; a device actuation after an "
        "approved vote (a device record); AD-155: QA test results"),
    ("src/probos/skill_request.py", "record_outcome", ""): Row(1, "verified-result",
        "the approver's decision on the agent's own skill request"),
    ("src/probos/substrate/device_service.py", "record_outcome", ""): Row(1, "peer-or-device",
        "AD-843c-1: a device's actuation result, to the device's trust record"),
    ("src/probos/ward_room/messages.py", "record_interaction", "REL_SOCIAL"): Row(2, "social-link",
        "AD-453: a Ward Room reply strengthens the author-to-thread-author link and a mention the author-to-mentioned "
        "link, whatever the reply says"),
    ("src/probos/ward_room_router.py", "record_outcome", ""): Row(1, "peer-judgment",
        "AD-426: a crew member's up or down vote on a post credits or debits the post's author, never the voter "
        "(BF-934: a repeated vote earns nothing). The Architect classed it outside the rule on 2026-12-18: it credits "
        "being judged useful by a peer, not taking a side. The Captain may reclassify it"),
}


def _rel_label(call: ast.Call) -> str:
    """The relationship type a ``record_interaction`` call passes, as the scan can read it."""
    if any(isinstance(arg, ast.Starred) for arg in call.args) or any(kw.arg is None for kw in call.keywords):
        return DYNAMIC_REL
    node = next((kw.value for kw in call.keywords if kw.arg == "rel_type"), None)
    if node is None and len(call.args) > _REL_POSITION:
        node = call.args[_REL_POSITION]
    if node is None:
        return DEFAULT_REL
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return repr(node.value)
    return DYNAMIC_REL


def credit_calls(source: str) -> list[tuple[str, str, int]]:
    """Each call of a credit method in ``source``, by line: (method, relationship type, line)."""
    found: list[tuple[str, str, int]] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
        if name in CREDIT_METHODS:
            found.append((name, _rel_label(node) if name == "record_interaction" else "", node.lineno))
    return sorted(found, key=lambda item: item[2])


def uncalled_reads(source: str) -> list[tuple[str, str, int]]:
    """Each attribute named after a credit method that is not called, and each string equal to one."""
    tree = ast.parse(source)
    called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    found: list[tuple[str, str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in CREDIT_METHODS and id(node) not in called:
            found.append(("attribute", node.attr, node.lineno))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in CREDIT_METHODS:
            found.append(("string", node.value, node.lineno))
    return sorted(found, key=lambda item: item[2])


@functools.cache
def _sources() -> dict[str, str]:
    return {
        path.relative_to(_REPO).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(_SRC.rglob("*.py"))
    }


def _measured() -> Counter[tuple[str, str, str]]:
    counts: Counter[tuple[str, str, str]] = Counter()
    for path, source in _sources().items():
        for name, rel, _line in credit_calls(source):
            counts[(path, name, rel)] += 1
    return counts


def _problem(key: tuple[str, str, str], measured: int, recorded: int) -> str:
    path, method, rel = key
    shown = f"{method} (rel_type {rel})" if rel else method
    return (
        f"{path}: {shown} is called {measured} time(s); CREDIT_CENSUS records {recorded}. A call that credits an "
        "agent needs a row in tests/test_ad1428_s2_credit_census.py with a class from CLASSES and a reason that says "
        "why it does not reward agreeing or dissenting (#2076). A call that rewards either is not allowed: ask the "
        "Architect first. A call removed, or moved to another file, changes its row's count."
    )


_SYNTHETIC = '''\
"""tn.record_outcome("a") in a docstring is not a call"""
from probos.mesh.routing import REL_SOCIAL
import probos.mesh.routing as routing

def credit(tn, hebb, kwargs, args):
    tn.record_outcome("a", success=True)
    record_outcome("b", True)
    tn._record_outcome("c", True)
    later = tn.record_outcome_once
    hebb.record_interaction("a", "b", True)
    hebb.record_interaction("a", "b", True, REL_SOCIAL)
    hebb.record_interaction(source="a", target="b", success=True, rel_type=routing.REL_SOCIAL)
    hebb.record_interaction("a", "b", True, rel_type="social")
    hebb.record_interaction("a", "b", True, **kwargs)
    hebb.record_interaction(*args)
    # tn.record_outcome("comment")
    return later
'''


def test_every_credit_call_in_src_is_a_census_row_and_every_row_is_one() -> None:
    """C1 (#2076 acceptance line 3): the AST count of each (path, method, relationship type) equals its row."""
    measured = _measured()
    recorded = Counter({key: row.count for key, row in CREDIT_CENSUS.items()})
    problems = [
        _problem(key, measured[key], recorded[key])
        for key in sorted(measured.keys() | recorded.keys())
        if measured[key] != recorded[key]
    ]
    assert problems == [], "\n".join(problems)
    assert (sum(recorded.values()), len(CREDIT_CENSUS)) == (39, 26)


def test_the_scan_on_a_synthetic_module() -> None:
    """C2: attribute and bare-name calls count; a docstring, a comment, another name and an uncalled read do not;
    each way of passing rel_type is read."""
    assert credit_calls(_SYNTHETIC) == [
        ("record_outcome", "", 6),
        ("record_outcome", "", 7),
        ("record_interaction", DEFAULT_REL, 10),
        ("record_interaction", "REL_SOCIAL", 11),
        ("record_interaction", "REL_SOCIAL", 12),
        ("record_interaction", "'social'", 13),
        ("record_interaction", DYNAMIC_REL, 14),
        ("record_interaction", DYNAMIC_REL, 15),
    ]
    assert uncalled_reads(_SYNTHETIC) == [("attribute", "record_outcome_once", 9)]


def test_no_credit_method_is_read_without_a_call_or_named_by_a_string() -> None:
    """C3: the guard on the scan's first gap. Every reference is listed, a repeat included: the one allowed is the
    string AD-958's ``hasattr`` check passes, once, inside ``_record_conversation_trust``."""
    found = [(path, kind, name) for path, source in _sources().items() for kind, name, _line in uncalled_reads(source)]
    assert found == [(_THREAD_FANOUT, "string", "record_outcome")]
    tree = ast.parse(_sources()[_THREAD_FANOUT])
    (holder,) = [
        fn for fn in tree.body
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name == "_record_conversation_trust"
    ]
    checks = [
        node for node in ast.walk(holder)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "hasattr"
        and any(isinstance(arg, ast.Constant) and arg.value == "record_outcome" for arg in node.args)
    ]
    assert len(checks) == 1  # with the one-entry list above, the module's only such string is this argument


def test_every_row_has_a_known_class_and_a_reason_and_only_social_links_are_social() -> None:
    """C4: a row is a judgment a reviewer can read; REL_SOCIAL rows are exactly the social-link rows."""
    for key, row in CREDIT_CENSUS.items():
        assert row.kind in CLASSES, key
        assert row.count >= 1 and len(row.reason) >= 40, key
        assert key[2] != DYNAMIC_REL, key
        assert (key[2] in {"REL_SOCIAL", "'social'"}) is (row.kind == "social-link"), key


def test_the_conversation_credit_is_the_one_recorded_exception_and_waits_on_the_captain() -> None:
    """C5: AD-958 is recorded, not decided: one pending-captain row, held by _record_conversation_trust."""
    pending = {key: row for key, row in CREDIT_CENSUS.items() if row.kind == "pending-captain"}
    assert list(pending) == [(_THREAD_FANOUT, "record_outcome", "")]
    reason = pending[(_THREAD_FANOUT, "record_outcome", "")].reason
    assert "#2076" in reason and "Captain" in reason and "AD-958" in reason
    tree = ast.parse(_sources()[_THREAD_FANOUT])
    holders = [
        fn.name for fn in tree.body
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and credit_calls(ast.unparse(fn))
    ]
    assert holders == ["_record_conversation_trust"]


def test_the_endorsement_credits_the_post_author_and_never_the_voter() -> None:
    """C6: AD-426 is recorded as a peer judgment of the author; its call names the author as the credited id."""
    row = CREDIT_CENSUS[("src/probos/ward_room_router.py", "record_outcome", "")]
    assert row.kind == "peer-judgment" and "AD-426" in row.reason
    calls = [
        node for node in ast.walk(ast.parse(_sources()["src/probos/ward_room_router.py"]))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "record_outcome"
    ]
    assert len(calls) == 1
    keywords = {kw.arg: kw.value for kw in calls[0].keywords}
    assert isinstance(keywords["agent_id"], ast.Name) and keywords["agent_id"].id == "author_id"
    assert isinstance(keywords["verifier_id"], ast.Name) and keywords["verifier_id"].id == "agent_id"
```

### Section 2: trackers

**P-T1** `PROGRESS.md`: insert after line 2 (the blank line under `# ProbOS Progress`), above whatever entry is first at the real base (S1's entry, when S1 is applied first):

```markdown
**AD-1428 S2 (YYYY-MM-DD), #2076 -- a census test names every call in src that credits an agent, each with the reason it does not reward agreeing or dissenting; the AD-958 credit is recorded as the one exception, pending the Captain.**
- **Cause.** #2076's acceptance asks for a test that no path rewards an agent for agreeing or for dissenting. The belief-consistency study (`docs/research/crew-belief-consistency.md` section 8) found no such path, but AD-958's conversational trust credits the contributors of a converged chat (up to `conversation_trust_max_outcomes`) and `config/system.yaml` arms it.
- **Change.** New `tests/test_ad1428_s2_credit_census.py`: an AST scan of `src/probos` counts each call of `record_outcome`, `record_outcome_once` and `record_interaction` (with its `rel_type`) per file, and 26 rows (39 calls) give each a class and a reason. A new call fails with a message that tells its author what to add. AD-958 is the one row of class `pending-captain`; AD-426's endorsement credit (the author, never the voter) is a `peer-judgment` row. Contract `prompts/ad-1428-s2-credit-census.md`.
- **The Captain sees.** Nothing changes on the vessel. Decision 1 on #2076 (disarm AD-958, or keep it as a recorded exception) is still his.
- Tests `tests/test_ad1428_s2_credit_census.py` (6, new).

```

**P-T2** `DECISIONS.md`: insert after `## Era V` heading line (`:11`) and its blank line, above the first `###` entry at the real base:

```markdown
### AD-1428 S2 -- every call that credits an agent carries a recorded reason, and a new one fails a test until it has one (YYYY-MM-DD, #2076)
- **The rule.** Each call in `src/probos` of `record_outcome`, `record_outcome_once` or `record_interaction` is a row of the credit census with a class and a reason; no row may reward an agent for agreeing or for dissenting, except AD-958's, which is recorded as the exception until the Captain decides.
- **Why.** Watchman rule 5 and #2076's acceptance. The study missed AD-958, so a reading of the code is not a durable guard; a count per file is.
- **Limits.** The scan does not see a computed `getattr`, writes through other method names (priors, restores, merges, decay), callers of a wrapper, the values a producer puts into a delivered effect, or code outside `src/probos`.

```

(P-T2's anchor line carries an em dash; insert by position if the oracle cannot match it.)

## 7. Tests

| Case | Name | Proves |
|---|---|---|
| C1 | `test_every_credit_call_in_src_is_a_census_row_and_every_row_is_one` | acceptance line 3: each credit call is counted in a row with a reason; 39 calls, 26 rows |
| C2 | `test_the_scan_on_a_synthetic_module` | the scanner reads every call shape and every way of passing `rel_type`, and ignores docstrings, comments and other names |
| C3 | `test_no_credit_method_is_read_without_a_call_or_named_by_a_string` | the alias and computed-name gap is guarded on the real tree: the references are a list (a second string fails), and the one allowed is the `hasattr` argument in `_record_conversation_trust` |
| C4 | `test_every_row_has_a_known_class_and_a_reason_and_only_social_links_are_social` | each row is a classified judgment; `REL_SOCIAL` and `social-link` coincide |
| C5 | `test_the_conversation_credit_is_the_one_recorded_exception_and_waits_on_the_captain` | AD-958 is the one exception, held by `_record_conversation_trust`, naming #2076 and the Captain |
| C6 | `test_the_endorsement_credits_the_post_author_and_never_the_voter` | AD-426 credits `author_id`, with the voter as verifier |

Focused command: `d:/ProbOS/.venv/Scripts/pytest.exe -n 0 -q tests/test_ad1428_s2_credit_census.py` (expected 6 passed; the first execution and the row repaired since are recorded once, in S1's part 3 table).

## 8. Checks and mutation table

Checks: the focused command; `git diff --check`; `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` then `--check`.

Mutants (all **not executed**; the executed-oracle call runs them against the oracle tree):

| Label | Mutation | Killed by |
|---|---|---|
| M2-1 | drop `record_outcome_once` from `CREDIT_METHODS` | C1 (the crew_trust row is unmatched) |
| M2-2 | `_rel_label` ignores the fourth positional argument | C2 (line 11 reads DEFAULT_REL) |
| M2-3 | `credit_calls` reads only attribute calls | C2 (line 7 missing) |
| M2-4 | `_rel_label` treats `**kwargs` as absent | C2 (line 14 reads DEFAULT_REL) |
| M2-5 | set the thread_fanout row's count to 0 | C1 |
| M2-6 | in the oracle tree, add `self._trust_network.record_outcome(author_id, success=True)` to `ward_room/messages.py` | C1, message names the file and the action |
| M2-7 | in the oracle tree, pass `rel_type=REL_SOCIAL` at `runtime.py:4654` | C1 (key moves from DEFAULT_REL to REL_SOCIAL) |
| M2-8 | `uncalled_reads` skips string constants | C3 (the thread_fanout string disappears) |
| M2-9 | reclassify the proactive REL_SOCIAL row as `own-measure` | C4 |
| M2-10 | in the oracle tree, swap `agent_id=author_id` and `verifier_id=agent_id` at `ward_room_router.py:1247` and `:1251` | C6 |
| M2-11 | in the oracle tree, add `x = tn.record_outcome` to any module | C3 |
| M2-12 | in the oracle tree, add a second `hasattr(tn, "record_outcome")` in `group_chat_fanout` | C3 (the list holds two entries) |
| M2-13 | C3 collects the references into a set again | M2-12 survives (the set form is the one review round 1 found) |

## 9. Phases

1. Apply section 6; run the focused command. 2. Run the mutation table. 3. Trackers and `gen_ad_ledger.py`. Checkpoint after each.

## 10. Gate (main session only)

One broad gate for the S1 and S2 batch, after both are committed and the base is merged in: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1428-s1-s2 --receipt logs/gates/ad-1428-s1-s2.receipt.json`. The slice receipt labels are `ad-1428-s1` and `ad-1428-s2`; the batch gate's label joins them because one run covers both.

## 11. Review (one round, `git diff --cached`, with S1)

Brief: "Adds a census test of every credit call in src/probos with its reason. Verify: the scan counts what the AST holds (no call missed, none invented); each row's reason matches the call it names; the AD-958 row records an exception and does not decide it; no production file changes." Consumer: the next author who adds a credit call (the failure message must tell them what to do).

## 12. PR body paragraph

> **AD-1428 S2 (#2076): the credit census.** A test parses every module in `src/probos` and counts each call of `record_outcome`, `record_outcome_once` and `record_interaction` per file and relationship type: 39 calls in 26 rows, each with a class and a reason it does not reward agreeing or dissenting. A new call fails with a message that tells its author what to add. AD-958's conversational trust is the one recorded exception: it credits the contributors of a converged chat, up to `conversation_trust_max_outcomes`, `config/system.yaml` arms it, and the Captain's decision 1 on #2076 (disarm it or keep it as an exception) is still pending. AD-426's endorsement credit is recorded as a peer judgment of the post's author, never the voter. No production file changes. Refs #2076.

## 13. What this does not change

- No source file, config or schema. `config/system.yaml` keeps `conversation_trust_enabled: true` (decision 1 is the Captain's).
- No overlap with #1929 (AD-1374 S1, S2a, S2b): its contracts in `D:\ProbOS-worktrees\draft-1929\prompts\` hold no `record_outcome` or `record_interaction` (grep count 0), so its merge moves no census count. Shared files with #1929: `PROGRESS.md` and `DECISIONS.md` (top-of-file insertions; a merge forward keeps both entries, newest first) and `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` (regenerate with `gen_ad_ledger.py` after the merge, never hand-merge).
- No `ui/` change; no HXI lane overlap (section 17, A4).

## 14. Tracking

PROGRESS.md and DECISIONS.md (P-T1, P-T2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row (no BF).

## 15. Acceptance criteria

- [ ] C1 to C6 pass at `-n 0`; the mutants marked killed are killed.
- [ ] No file under `src/` changes.
- [ ] No added line holds the three banned stems; tracker and commit text hold none of `gen_ad_ledger.py`'s status words.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-20, main `862ea38d3`)

```
git log -1 --format=%H HEAD                       862ea38d3ff45b04cdefdc14083d59ccb76a97f5
Grep "record_outcome\(" src  (calls, not defs, not docstrings or comments):
  avatars/divergence_detector.py:645, :653; federation/peer.py:105; federation/mcp_server.py:615;
  proactive.py:1558, :1808; ward_room_router.py:1246; federation/bridge.py:2316, :2328; capability_request.py:1053;
  cognitive/cognitive_agent.py:4140; federation/a2a/server.py:413; cognitive/crew_synth.py:636, :1251;
  cognitive/dreaming.py:2769, :2790; cognitive/feedback.py:122, :227; cognitive/ground_truth.py:518;
  skill_request.py:249; runtime.py:5050, :5547, :7188; substrate/device_service.py:109; routers/thread_fanout.py:1262
  -> 25 calls in 17 files
Grep "record_outcome_once\(" src   cognitive/crew_trust.py:545 (call); consensus/trust.py:680, crew_trust.py:509 (defs)
Grep "record_interaction\(" src -A5 (rel_type read by eye):
  avatars/divergence_detector.py:673 REL_AVATAR_INTENT; cognitive/builder.py:2481, :2492, :3931 REL_BUILDER_VARIANT;
  mesh/routing.py:244 REL_AGENT; proactive.py:5230 REL_SOCIAL; runtime.py:4654, :4876 (none: default);
  cognitive/feedback.py:97, :200 "intent"; ward_room/messages.py:454, :476 REL_SOCIAL; cognitive/strategy_advisor.py:157 REL_STRATEGY
  -> 13 calls in 8 files
Grep "[\"']record_outcome[\"']|[\"']record_interaction[\"']" src   routers/thread_fanout.py:1240 (hasattr) only
Grep "\.record_(outcome|outcome_once|interaction)\b[^(]" src   config_models/operations.py:458, :459 (comments);
  federation/bridge.py:2324, :2334; cognitive/ground_truth.py:529 (log strings) -> no attribute read without a call
mesh/routing.py:28-32       REL_INTENT, REL_AGENT, REL_SOCIAL = "social", REL_BUILDER_VARIANT, REL_STRATEGY
mesh/routing.py:177-183     record_interaction(self, source, target, success, rel_type: str = REL_INTENT)
consensus/trust.py:372      def record_outcome(   ; :680 async def record_outcome_once(
routers/thread_fanout.py:1217-1277  _record_conversation_trust; :1262 tn.record_outcome(... source="conversation")
config/system.yaml:2552     conversation_trust_enabled: true
ward_room_router.py:1217    """AD-426: Execute endorsement decisions and emit trust signals."""
ward_room_router.py:1246-1252  record_outcome(agent_id=author_id, ..., intent_type="ward_room_endorsement", verifier_id=agent_id)
ward_room_router.py:1235    BF-934: a vote already held earns nothing
proactive.py:1553-1563      AD-414 disciplined silence; :1801-1813 AD-414 proactive think
dreaming.py:2743-2748       _consolidate_trust docstring
feedback.py:75-84, :176-183 apply_execution_feedback, apply_correction_feedback (AD-234)
crew_trust.py:512-545       CrewSessionTrustRecorder.drain_pending; crew_finalizer.py:896-899 CrewTrustEffect(**effect) from manifest["trust_effects"]
runtime.py:4991-5057        AD-1272 verdict, Shapley weight; :5541-5547 device actuation after a vote; :7176-7188 AD-155 QA
ward_room/messages.py:443-479  AD-453 reply and mention REL_SOCIAL links
proactive.py:5227-5233      Hebbian social connection on a DM
git ls-files src/probos | grep -c "\.py$"   1168
Re-read in amendment round 1 (2026-12-20, same base):
cognitive/strategy_advisor.py:1, :144-162   AD-384 module; StrategyAdvisor.record_outcome docstring "Record whether a
  strategy helped this agent (updates Hebbian weight)"; record_interaction(source=strategy_id, target=agent_type, ...,
  rel_type=REL_STRATEGY)
routers/thread_fanout.py:1240, :1250        hasattr(tn, "record_outcome"); max_outcomes=getattr(cfg, "conversation_trust_max_outcomes", 4)
cognitive/conversation_trust.py:81-90       distinct contributors, sorted, distinct[:max_outcomes]
config_models/experience.py:488             conversation_trust_max_outcomes: int = 4
```

## 17. Absence Verified (2026-12-20 at `862ea38d3`)

```
A1 CLAIM: no test asserts that no path rewards agreement or dissent
   RUN:   Grep "for agreeing|rewards? (an agent )?for (agreeing|dissent)|CREDIT_CENSUS" tests (files_with_matches)
   FOUND: no files
   HOLDS: yes
A2 CLAIM: no call reaches a credit method through a string or an alias
   RUN:   the two greps of section 16 (string, attribute without "(")
   FOUND: thread_fanout.py:1240 (hasattr); comments and log strings only
   HOLDS: yes (C3 makes it executable)
A3 CLAIM: #1929 adds no credit call
   RUN:   Grep "record_outcome|record_interaction" D:\ProbOS-worktrees\draft-1929\prompts\ad-1374-*.md (count)
   FOUND: 0
   HOLDS: yes
A4 CLAIM: no open PR and no HXI change touches the files S1 and S2 change
   RUN:   gh pr list --state open  -> []
   HOLDS: yes (S2 changes no shared file but the trackers)
```

## 18. Prior Art and Blind Spots (date used: 2026-12-20)

- **Internal.** `docs/research/crew-belief-consistency.md` section 8 (Watchman rule 5; "never reward or penalise dissent"; it missed AD-958, line 322). The census shape is the AD-1346 store census (`tests/test_ad1346_admission_store_census.py`: a scan, a table with a reason per row, pinned counts) and the architecture checker's identity rule (`scripts/check_architecture_principles.py:40-55`: a symbol, never a line). Absorbed: counts per key, a reason per row, a failure that names the action.
- **External.** None needed: this is ProbOS-specific plumbing with no outside analogue; S1's contract records the search for the measurement side. No overdue row of `docs/research/reference-projects.md` is relevant.
- **Blind spots named.** A producer that writes an effect delivered later (crew_finalizer) is outside the scan (section 3); a class is a judgment, so the review checks each reason against its call; the REL_SOCIAL links are not rewards for a position but they do decide who cross-agent recall consults (`cognitive/cross_agent_recall.py`), which S3's independence work reads, not this census.

## 19. Executed-oracle plan (the later call)

In `G:\tmp\arch-oracle-2076` at the base: copy section 6's file; run C1 to C6 at `-n 0` and record the time; if C1 is red, report the measured counts against section 6's and stop for the Architect; run M2-1 to M2-11 one at a time (each restored before the next) and record killed or survived; rerun the A1 grep over `tests/`; record sha256 of the test file as the campaign of record.

## Sweep: every sentence that describes behaviour

| Where | Sentence class | Checked against |
|---|---|---|
| module docstring | what is scanned, what is not | section 3 limits; `credit_calls`, `uncalled_reads` |
| `CLASSES` | seven meanings | each row's call, section 16 |
| 26 row reasons | what each call credits | section 16 reads, row by row |
| `_problem` message | what the next author does | section 5 hard stops |
| C1 to C6 docstrings | what each proves | section 7 |
| P-T1, P-T2, PR paragraph | the change and the pending decision | sections 3 and 13 |
