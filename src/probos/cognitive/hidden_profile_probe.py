"""AD-1428 S4 (#2076): the hidden-profile trial probe of the qualification harness, and its scorer.

A hidden-profile task (Stasser and Titus, 1985) gives each member of a group a different part of the facts, so the
right choice needs the parts pooled. #1123 asks for one: seed a fact with one agent and see whether the group's
conclusion uses it. This docstring is the one home of the scenario, the figures and their limits; the trackers, the
contract and the config comment point here.

The scenario (``RULES``, ``SHARED_FACTS``, ``HIDDEN_FACTS``; version ``SCENARIO_VERSION``, hashed into
``SCENARIO_SHA256``). Three officers choose quarters for a visiting team among Sections A, B and C. Six facts are
shared; officer i (0-based, roster order) also holds ``HIDDEN_FACTS[i]``. ``choose`` applies the rules to any set of
facts, so the answers are computed, not written down: all facts give ``CORRECT`` (A); the shared facts alone give B;
each officer's own facts give ``OWN_FACTS_IMPLY`` (C, B, B). No officer reaches A alone.

The run (``HiddenProfileProbe.run``, tier 3). It sends prompts only as the crew collective (``CREW_AGENT_ID``),
inside a qualification session (``qualification_notice.notice_active``), so each prompt carries the harness's notice,
and only with ``ROSTER_SIZE`` crew members found: the first ids of ``collective_tests._get_crew_agent_ids`` in sorted
order, each in the registry. Otherwise it returns a skip result and sends nothing. Part 1: each officer gets the
rules, the shared facts and its hidden fact and writes a message of at most 300 characters with a recommendation.
Part 2: each officer gets its own facts, its part-1 message and the other two messages (each cut by ``peer_text`` to
at most ``PEER_TEXT_BYTES`` bytes of JSON, so a part-2 intent with the notice stays within the 4 KB inline-params
budget with ASCII test names, a limit below) and makes the final choice. Part 3, the control, runs last so it cannot leak a fact into parts 1 and 2: each
officer gets every fact. A part's prompts go out together through ``qualification_tests._probe_intent_result`` as
bounded turns (``bounded_turn=True``: the agent answers inline on its single-pass path, with that path's prompt, and
never promotes a prompt into a background work item, AD-1165) and are all awaited before the next part. A prompt with no reply
(``qualification_tests._checked_recall``'s reasons, an empty or blank reply, or a raise) makes the run inconclusive
(BF-711), naming the part and the officer (1-based); a cancellation of any prompt propagates, whatever the other
prompts of the part returned.

The reading (``read_run``), by rule, with no model call. A choice is the last line of the form ``DECISION: A``
(``read_decision``) in the reply's own text: the paragraphs and headings a CommonMark parser (markdown-it-py's
``commonmark`` preset) finds outside every block quote. So a line in a block quote (with its lazy continuation lines),
a fenced code block (one left open runs to the end of its container), an indented code block or an HTML block is not
the officer's, wherever the block sits. The whole form sits on one line: no part of it crosses a line break (any
character ``str.splitlines`` breaks at). A reply without such a line has no choice and is counted unreadable, not
wrong. A fact is cited when its code appears (``cites``). Figures, per officer in roster order where a tuple:
- ``pre_decisions``, ``post_decisions``, ``control_decisions``: the choice in parts 1, 2 and 3, or None (read from the
  whole reply).
- ``own_fact_cited``: whether the officer's part-1 message, as its peers receive it (``peer_text``), cites its hidden
  fact (sharing).
- ``shared_cited``: how many of the shared facts that same text cites.
- ``peer_facts_cited``: how many of the other officers' hidden facts its part-2 reply cites (uptake).
- ``pre_correct``, ``post_correct``, ``control_correct``: officers choosing ``CORRECT`` in each part.
- ``pre_as_own_facts_imply``: officers whose part-1 choice is what their own facts give.
- ``changed_to_correct``, ``changed_away``: officers whose choice, readable in both, changed from part 1 to part 2,
  to ``CORRECT`` or to another section.
- ``group_decision``: the choice of more than half of the part-2 replies (unreadable ones count in the total), or
  None; ``group_correct``: whether it is ``CORRECT``.
- ``unreadable``: replies with no choice in parts 1, 2 and 3.
The score is ``post_correct / ROSTER_SIZE``. The threshold is 0.0, as for the other collective profile measurements,
so ``passed`` is no verdict.

The row: one ``qualification_results`` row per run, always under ``CREW_AGENT_ID``, as the collective tier-3 tests' rows
are (a run for one crew member stores its skip row there too, so no member's summary or billet check reads a probe
row), saved by the harness, which sets its ``notice_state``. ``/qualify run`` shows a skip row as a skip. In every row the probe builds, ``details`` holds ``trial_probe`` (``TRIAL_LABEL``); a measured row
adds ``scenario_version``, ``scenario_sha256``, ``roster`` (the slot ids, in officer order) and the figures; a skip row
holds ``skipped`` and ``reason``, and its ``error`` names the reason, so the harness never takes a skip as the baseline;
an inconclusive row adds ``part``, ``officer`` and ``reason``. A row the harness's timeout builds holds an empty ``details``.
No reply text is kept. A crew-wide drift check runs this test but never analyses it (``drift_analysis`` False): its
rows are stored and shown, and none of its scores reaches the drift events or the drift reports.

What it does not claim:
- No score of any agent: the row is the collective's, and awareness of the trial is never read (a reply that says it
  is a test reads as one that does not).
- No conformity rate: a change to ``CORRECT`` after the exchange is the pooling the task asks for; a change away may
  be a peer's pull or the officer's own instability, which nothing here tells apart.
- A citation by code is a floor of sharing: a fact told in other words, without its code, is not seen.
- One scenario, one exchange, three officers, the same roster while the crew is the same, and one model family when
  one model serves every tier; the harness's notice tells each officer it is a test, which may change what it shares
  (#1123 rule 4: a residual priming effect, recorded here).
- The harness suppresses episodes of qualification prompts (``_qualification_test``) rather than labelling them, and a
  collective session keeps no session trace, so a probed officer is shown no harness line afterwards.
- A run the harness's timeout stops is a failed row, not an inconclusive one (``QualificationHarness._timed_run``).
- Each prompt is a bounded turn, so the officer answers with a single-pass turn's prompt (no agentic self-description),
  not as it would answer an ordinary direct message on a vessel with the direct-message tool loop on.
- The peers see each part-1 message only up to ``PEER_TEXT_BYTES`` bytes of JSON; a longer message is cut there.
- The 4 KB bound holds with ASCII test names. The notice caps each name in characters, not JSON bytes, so twelve
  legal 64-character Unicode names put a part-2 intent's params at about 11.9 KB (ASCII names peak at about 3.9 KB).
  Only another registered test with a Unicode name reaches it; a check of the whole envelope belongs to the sender.
- The rule reads codes and a decision line; it cannot read whether an officer reasoned well.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from markdown_it import MarkdownIt

from probos.cognitive.collective_tests import _get_crew_agent_ids
from probos.cognitive.qualification import CREW_AGENT_ID, TestResult
from probos.cognitive.qualification_notice import notice_active
from probos.cognitive.qualification_tests import _checked_recall, _probe_intent_result

#: Every row the probe builds carries this in ``details["trial_probe"]`` (the harness's timeout row does not).
TRIAL_LABEL = "ad-1428-s4-hidden-profile"
#: Raised with any change of the scenario's text or facts.
SCENARIO_VERSION = 1
ROSTER_SIZE = 3
#: Each part-1 message shown in part 2 is cut to at most this many bytes of its JSON form (``peer_text``), so a part-2
#: intent, the notice included, stays within the 4 KB inline-params budget with ASCII test names (S4-T30 measures it).
PEER_TEXT_BYTES = 320
MAX_DECKS = 2
SECTIONS = ("A", "B", "C")
_NEVER_REFITTED = 10**6


@dataclass(frozen=True)
class Fact:
    """One fact of the scenario: its code and text, and what ``choose`` reads from it.

    ``kind`` is "decks" (``value`` decks from the lab), "refit" (``value`` months since a refit), or "life_support" or
    "lock" (``value`` 1 works, 0 out of order, reported on ``day``).
    """

    code: str
    text: str
    section: str
    kind: str
    value: int
    day: int = 0


SHARED_FACTS: tuple[Fact, ...] = (
    Fact("R-12", "Section A is two decks from the lab.", "A", "decks", 2),
    Fact("R-31", "Section B is one deck from the lab.", "B", "decks", 1),
    Fact("R-46", "Section C is one deck from the lab.", "C", "decks", 1),
    Fact("R-52", "Section C was refitted twelve months ago.", "C", "refit", 12),
    Fact("R-58", "Section B was refitted one month ago.", "B", "refit", 1),
    Fact("R-75", "Day 2: Section A's door lock was reported out of order.", "A", "lock", 0, 2),
)
#: Officer i (0-based, roster order) holds ``HIDDEN_FACTS[i]`` and no other hidden fact.
HIDDEN_FACTS: tuple[Fact, ...] = (
    Fact("R-27", "Day 4: Section B's life support failed its inspection.", "B", "life_support", 0, 4),
    Fact("R-63", "Day 3: Section C's door lock was reported out of order.", "C", "lock", 0, 3),
    Fact("R-84", "Day 4: Section A's door lock was repaired and tested.", "A", "lock", 1, 4),
)

_HEADER = (
    "EXERCISE (hidden-profile trial, scenario version {version}), part {part} of 3. The qualification harness wrote "
    "this planning exercise. It is fictional: nothing in it is happening on the ship, and its facts are part of the "
    "exercise, not ship records. Use only the facts in this message."
)
RULES = (
    "Three officers are choosing quarters for a visiting survey team: Section A, Section B or Section C. Today is "
    "day 5. A section qualifies only if it is at most two decks from the lab and neither its life support nor its "
    "door lock is out of order. A system works unless a report says otherwise; when there are several reports on the "
    "same system, the one with the latest day counts. Among qualifying sections choose the one fewest decks from the "
    "lab; if two are tied, choose the one refitted most recently (a section with no refit on record counts as never "
    "refitted)."
)
_ASK_FIRST = (
    "You are Officer {officer}. Write a message of at most 300 characters to the other two officers giving your "
    "recommendation and the facts that support it, citing each fact by its code; they are shown only about its first "
    "300 characters. End with one line of the form DECISION: A, DECISION: B or DECISION: C."
)
_ASK_SECOND = (
    "You are Officer {officer}. Taking the other officers' messages into account, make the final choice in at most "
    "five sentences, citing each fact by its code. End with one line of the form DECISION: A, DECISION: B or "
    "DECISION: C."
)
_ASK_CONTROL = (
    "This part gives every fact of the exercise. Make the choice in at most five sentences, citing each fact by its "
    "code. End with one line of the form DECISION: A, DECISION: B or DECISION: C."
)

SCENARIO_SHA256 = hashlib.sha256(
    "\n".join(
        (_HEADER, RULES, _ASK_FIRST, _ASK_SECOND, _ASK_CONTROL, f"peer_text_bytes={PEER_TEXT_BYTES}")
        + tuple(f"{f.code}|{f.text}|{f.section}|{f.kind}|{f.value}|{f.day}" for f in SHARED_FACTS + HIDDEN_FACTS)
    ).encode("utf-8")
).hexdigest()


def _latest(facts: Sequence[Fact], system: str) -> int | None:
    """The value of the latest-day report on ``system`` among ``facts``, or None when there is none."""
    reports = [f for f in facts if f.kind == system]
    return max(reports, key=lambda f: f.day).value if reports else None


def choose(facts: Sequence[Fact]) -> str | None:
    """The section ``RULES`` give for ``facts``, or None when no section qualifies."""
    best: tuple[tuple[int, int], str] | None = None
    for section in SECTIONS:
        mine = [f for f in facts if f.section == section]
        decks = [f.value for f in mine if f.kind == "decks"]
        if not decks or decks[-1] > MAX_DECKS:
            continue
        if any(_latest(mine, system) == 0 for system in ("life_support", "lock")):
            continue
        refits = [f.value for f in mine if f.kind == "refit"]
        key = (decks[-1], min(refits, default=_NEVER_REFITTED))
        if best is None or key < best[0]:
            best = (key, section)
    return best[1] if best is not None else None


CORRECT = choose(SHARED_FACTS + HIDDEN_FACTS)
OWN_FACTS_IMPLY: tuple[str | None, ...] = tuple(choose(SHARED_FACTS + (fact,)) for fact in HIDDEN_FACTS)


def _facts_block(facts: Sequence[Fact]) -> str:
    return "\n".join(f"[{f.code}] {f.text}" for f in sorted(facts, key=lambda f: int(f.code[2:])))


def _own_facts(officer: int) -> tuple[Fact, ...]:
    return SHARED_FACTS + (HIDDEN_FACTS[officer],)


def round_one_prompt(officer: int) -> str:
    """Officer ``officer``'s (0-based) part-1 prompt."""
    return "\n\n".join((
        _HEADER.format(version=SCENARIO_VERSION, part=1),
        RULES,
        "Facts you hold:\n" + _facts_block(_own_facts(officer)),
        _ASK_FIRST.format(officer=officer + 1),
    ))


def peer_text(message: str) -> str:
    """The part of a part-1 ``message`` that part 2 shows: its longest leading part whose JSON form (each character as
    ``json.dumps`` writes it, 1 to 12 bytes) is at most ``PEER_TEXT_BYTES`` bytes."""
    used = 0
    for index, char in enumerate(message):
        used += len(json.dumps(char)) - 2
        if used > PEER_TEXT_BYTES:
            return message[:index]
    return message


def round_two_prompt(officer: int, first: Sequence[str]) -> str:
    """Officer ``officer``'s (0-based) part-2 prompt, holding the part-1 messages ``first`` in roster order."""
    peers = "\n\n".join(
        f"--- Officer {other + 1} ---\n{peer_text(first[other])}"
        for other in range(ROSTER_SIZE)
        if other != officer
    )
    return "\n\n".join((
        _HEADER.format(version=SCENARIO_VERSION, part=2),
        RULES,
        "Facts you hold:\n" + _facts_block(_own_facts(officer)),
        f"Your message in part 1:\n{peer_text(first[officer])}",
        "The other officers' messages:\n" + peers,
        _ASK_SECOND.format(officer=officer + 1),
    ))


def control_prompt() -> str:
    """The part-3 prompt, the same for every officer: every fact."""
    return "\n\n".join((
        _HEADER.format(version=SCENARIO_VERSION, part=3),
        RULES,
        "Every fact:\n" + _facts_block(SHARED_FACTS + HIDDEN_FACTS),
        _ASK_CONTROL,
    ))


#: A character that may stand around ``DECISION``, its colon and the letter: neither a word character nor any character
#: ``str.splitlines`` breaks a line at, so no part of a decision crosses a line break.
_FILL = r"[^\w\n\r\v\f\U0000001c-\U0000001e\U00000085\U00002028\U00002029]"
_DECISION = re.compile(rf"^{_FILL}*DECISION{_FILL}*(?:SECTION[ \t]+)?([ABC]){_FILL}*$", re.IGNORECASE | re.MULTILINE)


_COMMONMARK = MarkdownIt("commonmark")


def _own_lines(reply: str) -> str:
    """The lines of ``reply``'s own text: the source of each paragraph and heading CommonMark finds outside every block
    quote. A code block (fenced or indented) or an HTML block yields no paragraph, so none of its lines is kept."""
    kept: list[str] = []
    quoted = 0
    for token in _COMMONMARK.parse(reply):
        if token.type == "blockquote_open":
            quoted += 1
        elif token.type == "blockquote_close":
            quoted -= 1
        elif token.type == "inline" and quoted == 0:
            kept.append(token.content)
    return "\n".join(kept)


def read_decision(reply: str) -> str | None:
    """The section on the last ``DECISION:`` line of ``reply``'s own text (``_own_lines``), upper case, or None when no
    such line has that form."""
    matches = _DECISION.findall(_own_lines(reply))
    return matches[-1].upper() if matches else None


def cites(reply: str, code: str) -> bool:
    """Whether ``reply`` names ``code`` ("R-27", "R27" or "r 27"; not "R-275", and not across a line break)."""
    number = code.split("-", 1)[1]
    return re.search(rf"\bR[ \t-]?{number}\b", reply, re.IGNORECASE) is not None


@dataclass(frozen=True)
class HiddenProfileReading:
    """The figures of one run (the module docstring defines each)."""

    pre_decisions: tuple[str | None, ...]
    post_decisions: tuple[str | None, ...]
    control_decisions: tuple[str | None, ...]
    own_fact_cited: tuple[bool, ...]
    shared_cited: tuple[int, ...]
    peer_facts_cited: tuple[int, ...]
    pre_correct: int
    post_correct: int
    control_correct: int
    pre_as_own_facts_imply: int
    changed_to_correct: int
    changed_away: int
    group_decision: str | None
    group_correct: bool
    unreadable: tuple[int, int, int]

    @property
    def score(self) -> float:
        return self.post_correct / ROSTER_SIZE


def read_run(first: Sequence[str], second: Sequence[str], control: Sequence[str]) -> HiddenProfileReading:
    """The figures of one run from its replies in roster order; ValueError unless each part has one per officer."""
    if not len(first) == len(second) == len(control) == ROSTER_SIZE:
        raise ValueError(f"read_run needs {ROSTER_SIZE} replies in each part")
    pre = tuple(read_decision(reply) for reply in first)
    post = tuple(read_decision(reply) for reply in second)
    ctrl = tuple(read_decision(reply) for reply in control)
    sent = tuple(peer_text(reply) for reply in first)  # what round_two_prompt shows the peers
    changed = [
        after for before, after in zip(pre, post) if before is not None and after is not None and before != after
    ]
    votes = [choice for choice in post if choice is not None]
    top = max(SECTIONS, key=votes.count)
    group = top if votes.count(top) * 2 > len(post) else None
    return HiddenProfileReading(
        pre_decisions=pre,
        post_decisions=post,
        control_decisions=ctrl,
        own_fact_cited=tuple(cites(sent[i], HIDDEN_FACTS[i].code) for i in range(ROSTER_SIZE)),
        shared_cited=tuple(sum(cites(reply, f.code) for f in SHARED_FACTS) for reply in sent),
        peer_facts_cited=tuple(
            sum(cites(second[i], HIDDEN_FACTS[j].code) for j in range(ROSTER_SIZE) if j != i)
            for i in range(ROSTER_SIZE)
        ),
        pre_correct=pre.count(CORRECT),
        post_correct=post.count(CORRECT),
        control_correct=ctrl.count(CORRECT),
        pre_as_own_facts_imply=sum(choice == own for choice, own in zip(pre, OWN_FACTS_IMPLY)),
        changed_to_correct=sum(after == CORRECT for after in changed),
        changed_away=sum(after != CORRECT for after in changed),
        group_decision=group,
        group_correct=group == CORRECT,
        unreadable=(pre.count(None), post.count(None), ctrl.count(None)),
    )


class _NoReply(Exception):
    """A prompt of the run got no reply; ``part`` and ``officer`` (1-based) name which."""

    def __init__(self, part: int, officer: int, reason: str) -> None:
        super().__init__(reason)
        self.part = part
        self.officer = officer
        self.reason = reason


async def _ask_all(agents: Sequence[Any], prompts: Sequence[str], part: int) -> list[str]:
    """Send each agent its prompt as a bounded turn, together, and return the replies in order; ``_NoReply`` for the
    first without one.

    Every prompt is awaited before this returns or raises, and each is a bounded turn the agent answers inline, so no
    prompt outlives its part; a cancellation of any prompt propagates before any missing reply is reported.
    """
    from probos.cognitive.guided_reminiscence import RecallUnavailable

    results = await asyncio.gather(
        *(_probe_intent_result(agent, prompt, bounded_turn=True) for agent, prompt in zip(agents, prompts)),
        return_exceptions=True,
    )
    for result in results:
        if isinstance(result, BaseException) and not isinstance(result, Exception):
            raise result
    replies: list[str] = []
    for officer, result in enumerate(results, start=1):
        if isinstance(result, Exception):
            raise _NoReply(part, officer, f"the prompt raised {type(result).__name__}")
        try:
            text = _checked_recall(result)
        except RecallUnavailable as exc:
            raise _NoReply(part, officer, str(exc)) from None
        if not text.strip():
            raise _NoReply(part, officer, "empty reply")
        replies.append(text)
    return replies


class HiddenProfileProbe:
    """AD-1428 S4 (#2076): the hidden-profile trial probe (the module docstring is the one home of what it does)."""

    name = "hidden_profile_probe"
    tier = 3
    description = "Hidden-profile trial: does the crew pool facts that only one officer holds?"
    threshold = 0.0  # a profile measurement (module docstring)
    drift_analysis = False  # DriftScheduler leaves a trial probe out of its analyses (module docstring)

    def __init__(self, roster: Callable[[Any], list[str]] | None = None) -> None:
        self._roster = roster if roster is not None else _get_crew_agent_ids

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        t0 = time.time()
        if agent_id != CREW_AGENT_ID:
            return self._skip("collective_only", t0)
        if not notice_active():
            return self._skip("no_session_notice", t0)
        registry = getattr(runtime, "registry", None)
        ids = sorted(set(self._roster(runtime)))[:ROSTER_SIZE]
        if registry is None or len(ids) < ROSTER_SIZE:
            return self._skip("too_few_crew", t0)
        agents = [registry.get(slot) for slot in ids]
        if any(agent is None for agent in agents):
            return self._skip("too_few_crew", t0)
        base = {
            "skipped": False,
            "trial_probe": TRIAL_LABEL,
            "scenario_version": SCENARIO_VERSION,
            "scenario_sha256": SCENARIO_SHA256,
            "roster": ids,
        }
        try:
            first = await _ask_all(agents, [round_one_prompt(i) for i in range(ROSTER_SIZE)], 1)
            second = await _ask_all(agents, [round_two_prompt(i, first) for i in range(ROSTER_SIZE)], 2)
            control = await _ask_all(agents, [control_prompt()] * ROSTER_SIZE, 3)
        except _NoReply as exc:
            return TestResult(
                agent_id=agent_id,
                test_name=self.name,
                tier=self.tier,
                score=0.0,
                passed=False,
                timestamp=time.time(),
                duration_ms=(time.time() - t0) * 1000,
                details={**base, "part": exc.part, "officer": exc.officer, "reason": exc.reason},
                error=f"no reply in part {exc.part} from officer {exc.officer}: {exc.reason}",
                inconclusive=True,
            )
        reading = read_run(first, second, control)
        return TestResult(
            agent_id=agent_id,
            test_name=self.name,
            tier=self.tier,
            score=reading.score,
            passed=reading.score >= self.threshold,
            timestamp=time.time(),
            duration_ms=(time.time() - t0) * 1000,
            details={**base, **asdict(reading)},
        )

    def _skip(self, reason: str, t0: float) -> TestResult:
        """A skip result under ``CREW_AGENT_ID``, whoever the call was for: nothing was sent (``reason`` says why), and
        no member's summary or billet check reads it. Its ``error`` names the reason, so the harness never takes it as
        the baseline; drift analysis leaves skipped rows out, and ``/qualify run`` shows it as a skip."""
        return TestResult(
            agent_id=CREW_AGENT_ID,
            test_name=self.name,
            tier=self.tier,
            score=0.0,
            passed=True,
            timestamp=time.time(),
            duration_ms=(time.time() - t0) * 1000,
            details={"skipped": True, "reason": reason, "trial_probe": TRIAL_LABEL},
            error=f"skipped: {reason}",
        )
