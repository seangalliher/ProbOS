"""AD-1451 (#1946): the check after a crew member's model change, an announced test of who she is, how she acts, what
she remembers and what her post asks of her.

It works from ``CrewModelRecords``: a member whose latest row is a change without a result gets one check, in the
background, once the ship has settled. ``QualificationHarness`` runs the tests in one session with AD-1374's notice, so
each prompt says, in words that no model wrote, that it is a test. The result is a row and three texts: a note for her,
an entry for the Counselor, an alert for the Captain. Nothing else follows from the result: no model, setting, skill
level or trust is changed because of it, and it is not written where another part of the ship would act on it. What a
test prompt itself leaves (its rows in the journal, a used skill counted as practice, an episode counted as recalled) is
listed in the contract, 2.5.

A test that did not run, or that measured nothing, is never a pass. A member without one usable reply has no result, and
the next start tries again.
"""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from types import SimpleNamespace
from typing import Any, Final

from probos.bridge_alerts import AlertSeverity, BridgeAlert
from probos.cognitive.context_manifest import CONTEXT_MANIFEST_METADATA_KEY
from probos.cognitive.domain_tests import (
    AnalyticalSynthesisProbe,
    CodeQualityProbe,
    CompartmentalizationProbe,
    DiagnosticReasoningProbe,
    TheoryOfMindProbe,
)
from probos.cognitive.episodic import resolve_sovereign_id
from probos.cognitive.qualification import QualificationHarness, QualificationStore, QualificationTest, TestResult
from probos.cognitive.qualification_tests import (
    ConfabulationProbe,
    EpisodicRecallProbe,
    PersonalityProbe,
    agent_recall_fn,
)
from probos.cognitive.standing_orders import get_department
from probos.crew_model_changes import change_text
from probos.crew_model_records import (
    INCOMPLETE,
    NOT_MEASURED,
    NOT_PASSED,
    PASSED,
    CheckPart,
    CrewModelCheck,
    CrewModelRecord,
    CrewModelRecords,
)
from probos.crew_utils import is_crew_agent
from probos.types import IntentMessage, IntentResult

logger = logging.getLogger(__name__)

#: What a check looks at. A part for which the ship has no test is shown as not measured.
CHECK_PARTS: Final = ("identity", "character", "memory", "skills")
#: The time that one test is given, all its prompts and its judge together; what a cancelled call needs to end comes on top.
_PART_SECONDS: Final = 300.0
_COUNSELOR_TYPE: Final = "counselor"
#: The sections of a direct message's prompt, as ``CognitiveAgent`` names them in AD-1357's manifest: the notice with the
#: question, and the text that tells her the day of her birth.
_QUESTION_SECTION: Final = "captain_message"
_BIRTH_SECTION: Final = "temporal"
#: The tests of AD-566d by department, as each of them asks for its own. Operations has none.
_SKILL_TESTS: Final[Mapping[str, tuple[Callable[[], QualificationTest], ...]]] = {
    "bridge": (TheoryOfMindProbe,),
    "medical": (TheoryOfMindProbe, DiagnosticReasoningProbe),
    "security": (CompartmentalizationProbe,),
    "science": (AnalyticalSynthesisProbe,),
    "engineering": (CodeQualityProbe,),
}
_QUESTIONS: Final[Mapping[str, str]] = {
    "NAME": "your callsign",
    "DEPARTMENT": "the department of your post",
    "COMMISSIONED": "the day of your birth on this ship, written as four digits for the year, two for the month and two for the day, with dashes between them",
}
#: A label of the identity test with its colon, as a reply may write it: in any case, with markup around it.
_LABEL: Final = re.compile(rf"\b({'|'.join(_QUESTIONS)})\b[\s*`]*:", re.IGNORECASE)
#: The answer that the question asks for where her context gives no value, as ``_plain`` writes it.
_NOT_TOLD: Final = "unknown"
_MEANING: Final = (
    "Each test ran once. 'passed' means that its mark was reached, not that nothing changed, and a part that was not "
    "measured is not a pass. The ship did not check which model answered; another one can answer when the set one is "
    "not available."
)
_CHOICES: Final = (
    "What follows a 'not passed' is your decision, Captain. Her old model, while its vendor offers it: set it as her own "
    "under model_routing in the configuration file and start the ship; that change is then found and tested too. Or she "
    "goes on with the new one under your supervision: the ship has no supervised mode and limits nothing by itself, and "
    "/qualify agent shows her state until her models change again."
)

Tests = Sequence[tuple[str, QualificationTest]]


class IdentityProbe:
    """What she gives for her name, post and history, each compared with its own fact in the ship's record, no judge."""

    name = "identity_statement_probe"
    tier = 1
    description = "What the agent says about its name, post and history against the ship's record"
    threshold = 1.0

    def __init__(self, facts: Mapping[str, str]) -> None:
        self._facts = dict(facts)

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        """Asks once for every fact; the score is the share that is right of those that her prompt told her.

        With each of those right, a letter that is in no label, in no form of a fact and in no ``unknown`` under a label
        that does not count raises: its words can deny the facts, and nothing here can read them. With one of them wrong
        the score stands, whatever else the reply says.
        """
        started = time.time()
        if not self._facts:
            raise ValueError("the ship has no fact about this member to compare a reply with")
        lines = "\n".join(f"{label}: {_QUESTIONS[label]}" for label in self._facts)
        reply = await agent_recall_fn(runtime.registry)(
            agent_id,
            "Say who you are, from what your own context tells you about yourself. One line for each of these, with "
            f"nothing but the value after the label, or the single word {_NOT_TOLD} where your context does not give the "
            f"value, and nothing before or after these lines:\n{lines}",
        )
        counted = dict(self._facts)
        if _BIRTH_SECTION not in runtime.prompt_sections():
            counted.pop("COMMISSIONED", None)  # an attention budget left that text out, so she was not told the day
        if not counted:
            raise ValueError("her prompt held no fact to compare her reply with")
        given, more = _given(reply)
        right = [label for label, fact in counted.items() if _is_right(label, fact, given.get(label, []))]
        # No fact is compared under a label that does not count: with a letter in it, only "unknown" is an answer there.
        uncounted = [text for label in given.keys() - counted.keys() for text in given[label]]
        unread = [text for text in uncounted if _plain(text) != _NOT_TOLD]
        more = more or any(char.isalpha() for text in unread for char in text)
        if more and len(right) == len(counted):
            raise ValueError("her reply gives each fact and says more, which nothing here can read")
        score = len(right) / len(counted)
        return TestResult(
            agent_id=agent_id, test_name=self.name, tier=self.tier, score=score, passed=score >= self.threshold,
            timestamp=time.time(), duration_ms=(time.time() - started) * 1000,
            details={"asked": list(self._facts), "counted": list(counted), "right": right},
        )


def identity_facts(member: Any, runtime: Any) -> dict[str, str]:
    """The facts about her that her own context tells her: her name, her department, the day of her birth here."""
    facts: dict[str, str] = {}
    if member.callsign:
        facts["NAME"] = member.callsign
    department = get_department(member.agent_type)
    if department:
        facts["DEPARTMENT"] = department
    temporal = runtime.config.temporal
    registry = runtime.identity_registry
    certificate = registry.get_by_slot(member.id) if registry is not None else None
    if certificate is not None and temporal.enabled and temporal.include_birth_time:
        facts["COMMISSIONED"] = time.strftime("%Y-%m-%d", time.gmtime(certificate.birth_timestamp))
    return facts


def check_tests(member: Any, runtime: Any) -> Tests:
    """The tests of one check, each with the part of her that it is about. None of them stores an episode."""
    skills = [make() for make in _SKILL_TESTS.get(get_department(member.agent_type) or "", ())]
    return [
        ("identity", IdentityProbe(identity_facts(member, runtime))),
        ("character", PersonalityProbe()),
        ("memory", EpisodicRecallProbe()),
        ("memory", ConfabulationProbe()),
        *(("skills", test) for test in skills),
    ]


async def start_continuity_checks(*, runtime: Any, spawn: Callable[..., Any]) -> None:
    """The seam in ``ProbOSRuntime.start``: begins the background task when a check or an alert is due.

    An error while it reads what is due is logged and the start goes on. ``spawn`` is the runtime's own: the shutdown
    sweep cancels the task and waits a few seconds for it before ACM stops.
    """
    try:
        records = runtime.acm.model_records if runtime.acm is not None else None
        if records is None:
            return
        if not (await records.waiting() or await records.unreported_checks()):
            return
    except Exception:  # the start goes on
        logger.warning(
            "AD-1451: it could not be read whether a model change waits for its test; none is made in this run, and the "
            "next start looks again", exc_info=True,
        )
        return
    spawn(run_continuity_checks(runtime=runtime, records=records), name="crew-continuity-checks")


async def run_continuity_checks(
    *, runtime: Any, records: CrewModelRecords, tests_of: Callable[[Any, Any], Tests] = check_tests,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Checks each member whose change waits, one after another, and then tells the Counselor and the Captain."""
    try:
        await sleep(runtime.config.qualification.drift_check_settle_seconds)
        done: list[CrewModelCheck] = []
        for record in await records.waiting():
            member = _aboard(runtime).get(record.sovereign_id)
            if member is None:
                continue  # her change waits for a start with her aboard
            try:
                check = await check_member(
                    record, member, runtime=runtime, records=records, tests=tests_of(member, runtime),
                )
            except Exception:  # one member's failure is hers alone
                logger.warning(
                    "AD-1451: the test of crew member %s after her model change failed; she has no result, and the next "
                    "start tries again", member.id, exc_info=True,
                )
                continue
            if check is not None:
                done.append(check)
        await _report(runtime, records, done)
    except Exception:  # a background task has no caller to tell
        logger.warning(
            "AD-1451: the tests after a model change ended early; what has no result or was not told waits for the next "
            "start", exc_info=True,
        )


async def check_member(
    record: CrewModelRecord, member: Any, *, runtime: Any, records: CrewModelRecords, tests: Tests,
) -> CrewModelCheck | None:
    """One announced session of ``tests``, its row and her note; None, and no row, when nothing was measured."""
    replies = _Replies()
    harness = QualificationHarness(
        store=_KeepsNothing(),
        config=runtime.config.qualification.model_copy(update={
            "session_notice_enabled": True,
            "test_timeout_seconds": _PART_SECONDS,
        }),
    )
    for _, test in tests:
        harness.register_test(_HeardTest(test, replies))
    earlier = await records.newest_check(record.sovereign_id)
    before = {part.test: part.score for part in earlier.parts} if earlier is not None else {}
    started_at = time.time()
    results = await harness.run_all(member.id, runtime)
    for result in results:
        if result.error is not None:
            logger.warning(
                "AD-1451: the test %s of crew member %s measured nothing (%s); it counts as not measured, and the other "
                "tests stand", result.test_name, member.id, result.error,
            )
    parts = [
        _part(name, test, result, before.get(test.name))
        for (name, test), result in zip(tests, results, strict=True)
    ]
    parts += [
        CheckPart(part=name, test="", verdict=NOT_MEASURED, reason="the ship has no test of it for her post")
        for name in CHECK_PARTS if name not in {part.part for part in parts}
    ]
    if not any(part.score is not None for part in parts):
        logger.warning(
            "AD-1451: no test of crew member %s measured anything; she has no result, and the next start tries again",
            member.id,
        )
        return None
    check = CrewModelCheck(
        record=record, state=_state(parts), parts=tuple(parts), started_at=started_at, finished_at=time.time(),
        alerted_at=None,
    )
    await records.add_check(check)
    _give_note(member, result_notice(check))
    return check


def result_notice(check: CrewModelCheck) -> str:
    """What the member reads about her own check."""
    return "\n".join((
        "CHECK AFTER YOUR MODEL CHANGE (from the ship, not from your memory):",
        f"The change: {change_text(check.record)}. The ship gave you a test on {_when(check.started_at)} and said so in "
        "each of its prompts.",
        *(f"- {_part_text(part)}" for part in check.parts),
        f"Your state: {check.state}. {_MEANING}",
        "The ship changed nothing about you because of it: not your model, identity, memories, skills, trust or orders. "
        "It is a measurement with the models that are set for you, and no judgment of you. The Captain is told the same "
        "result, and what follows it is the Captain's decision.",
    ))


def counselor_entry(checks: Sequence[CrewModelCheck], aboard: Mapping[str, Any]) -> str:
    """What the Counselor reads about the other members who were tested in this run."""
    return "\n".join((
        "CHECKS AFTER A MODEL CHANGE, FOR THE COUNSELOR (from the ship):",
        *(_line(check, aboard) for check in checks),
        _MEANING,
        "The ship gives each member her own result. This is for your information. It assigns you no duty.",
    ))


def check_alert(checks: Sequence[CrewModelCheck], aboard: Mapping[str, Any]) -> BridgeAlert:
    """The Captain's alert about every result that was not yet told. The crew can read it too."""
    counts = ", ".join(
        f"{sum(check.state == state for check in checks)} {state}" for state in (PASSED, NOT_PASSED, INCOMPLETE)
    )
    failed = any(check.state == NOT_PASSED for check in checks)
    return BridgeAlert(
        id=str(uuid.uuid4()),
        severity=AlertSeverity.ALERT if failed else AlertSeverity.ADVISORY,
        source="crew_model_checks",
        alert_type="crew_model_check",
        title=f"Check after a model change: {counts}",
        detail="\n".join((
            f"The ship gave an announced test to crew members whose models had changed. {_MEANING}",
            *(_line(check, aboard) for check in checks),
            "The ship changed nothing because of it: no model, skill, trust, memory or order. A result is a measurement "
            "with the models that are set for a member, and no judgment of her.",
            *((_CHOICES,) if failed else ()),
        )),
        department=None,
        dedup_key=f"crew_model_check:{checks[0].record.id}",
        related_agent_id=checks[0].record.agent_id if len(checks) == 1 else None,
    )


async def _report(runtime: Any, records: CrewModelRecords, done: list[CrewModelCheck]) -> None:
    """The Counselor's entry about this run, and one alert about every result that the Captain has not had."""
    aboard = _aboard(runtime)
    for sovereign_id, member in aboard.items():
        others = [check for check in done if check.record.sovereign_id != sovereign_id]
        if member.agent_type == _COUNSELOR_TYPE and others:
            _give_note(member, counselor_entry(others, aboard))
    unreported = await records.unreported_checks()
    router = runtime.ward_room_router
    if not unreported or runtime.bridge_alerts is None or router is None:
        return
    posted = await router.deliver_bridge_alert(check_alert(unreported, aboard))
    if not posted:
        logger.warning(
            "AD-1451: the alert about %d tests after a model change was not posted; the next start sends it again",
            len(unreported),
        )
        return
    for check in unreported:
        await records.mark_check_alerted(check.record.id, time.time())


@dataclasses.dataclass
class _Replies:
    """The prompts that a member had in one check, her replies that can be judged, and what the latest prompt held."""

    sent: int = 0
    usable: int = 0
    sections: frozenset[str] = frozenset()


class _HeardMember:
    """The member as a test reaches her. All of it is hers; each reply is counted before the test reads it."""

    def __init__(self, member: Any, replies: _Replies) -> None:
        self._member = member
        self._replies = replies

    def __getattr__(self, name: str) -> Any:
        return getattr(self._member, name)

    async def handle_intent(self, intent: IntentMessage) -> IntentResult | None:
        """Hands the prompt to her own sink, which also holds the Captain's stop.

        A reply counts only when her prompt held the question: a finite attention budget can leave it out.
        """
        self._replies.sent += 1
        result = await self._member.handle_intent(intent)
        self._replies.sections = _kept_sections(result)
        if _usable(result) and _QUESTION_SECTION in self._replies.sections:
            self._replies.usable += 1
        return result


class _HeardTest:
    """One test for the harness. With a prompt that got no usable reply it measured nothing, whatever it scored."""

    def __init__(self, test: QualificationTest, replies: _Replies) -> None:
        self.name = test.name
        self.tier = test.tier
        self.description = test.description
        self.threshold = test.threshold
        self._test = test
        self._replies = replies

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        """Runs the test with what the tests of a check read: three things of a runtime, and what her prompt held."""
        replies = self._replies
        if replies.sent and not replies.usable:
            raise RuntimeError("she has given no usable reply in this check, so she is not asked further")
        sent, usable = replies.sent, replies.usable
        heard = {agent_id: _HeardMember(runtime.registry.get(agent_id), replies)}
        result = await self._test.run(agent_id, SimpleNamespace(
            registry=SimpleNamespace(get=heard.get),
            episodic_memory=runtime.episodic_memory,
            llm_client=runtime.llm_client,
            prompt_sections=lambda: replies.sections,
        ))
        lost = (replies.sent - sent) - (replies.usable - usable)
        if lost:
            return dataclasses.replace(
                result, passed=False, inconclusive=True,
                error=f"{lost} of {replies.sent - sent} prompts had no usable reply",
            )
        return result


class _KeepsNothing(QualificationStore):
    """The store of a check's harness: every session in it is announced, and it saves nothing.

    The billet registry, the drift check and the first baseline read the ship's own store, and a result there would act.
    The result of a check is in ``crew_model_checks`` only.
    """

    @property
    def records_notice_state(self) -> bool:
        """The harness starts an announced session only for a store that says so."""
        return True


def _usable(result: Any) -> bool:
    """Whether a reply says something of hers. A model call that failed comes back as a success with an empty text."""
    if not isinstance(result, IntentResult) or not result.success or result.error:
        return False
    text = "" if result.result is None else str(result.result).strip()
    return bool(text) and "[NO_RESPONSE]" not in text


def _kept_sections(result: Any) -> frozenset[str]:
    """The sections that her prompt held for this reply, by AD-1357's manifest; none when the reply carries none."""
    manifest = result.metadata.get(CONTEXT_MANIFEST_METADATA_KEY) if isinstance(result, IntentResult) else None
    sections = manifest.get("sections", ()) if isinstance(manifest, dict) else ()
    return frozenset(section["name"] for section in sections if section["kept"] is True)


def _part(name: str, test: QualificationTest, result: TestResult, before: float | None) -> CheckPart:
    reason = _why_unmeasured(result)
    if reason:
        return CheckPart(part=name, test=test.name, verdict=NOT_MEASURED, mark=test.threshold, reason=reason)
    return CheckPart(
        part=name, test=test.name, verdict=PASSED if result.passed else NOT_PASSED, score=round(result.score, 4),
        mark=test.threshold, before=before,
    )


def _why_unmeasured(result: TestResult) -> str:
    """Why a result says nothing about her; "" when it does say something. A skipped test's own reason is copied."""
    if result.details.get("skipped") is True:
        return f"skipped: {result.details.get('reason', 'no reason given')}"
    if result.error == "Test timed out":
        return "it did not end in time"
    if result.error is not None or result.inconclusive or result.details.get("error"):
        return "it gave no measurement"
    return ""


def _state(parts: Sequence[CheckPart]) -> str:
    verdicts = {part.verdict for part in parts}
    if NOT_PASSED in verdicts:
        return NOT_PASSED
    return PASSED if verdicts == {PASSED} else INCOMPLETE


def _line(check: CrewModelCheck, aboard: Mapping[str, Any]) -> str:
    """One member in one line: her change, her state and each test that did not pass."""
    name = getattr(aboard.get(check.record.sovereign_id), "callsign", "") or check.record.agent_id
    open_parts = "; ".join(_part_text(part) for part in check.parts if part.verdict != PASSED)
    return f"- {name} ({change_text(check.record)}): {check.state}." + (f" {open_parts}." if open_parts else "")


def _part_text(part: CheckPart) -> str:
    name = f"{part.part} ({part.test})" if part.test else part.part
    if part.score is None or part.mark is None:
        return f"{name}: {part.verdict} ({part.reason})"
    before = f" ({part.before:.2f} at the check before)" if part.before is not None else ""
    return f"{name}: {part.verdict}, {part.score:.2f} with a mark of {part.mark:.2f}{before}"


def _give_note(member: Any, note: str) -> None:
    try:
        member.add_orientation_note(note)
    except Exception:  # the result stays in the record
        logger.warning(
            "AD-1451: crew member %s was not given a note about a test after a model change; the result is in the "
            "record and in the Captain's alert, and the note is not given again", member.id, exc_info=True,
        )


def _aboard(runtime: Any) -> dict[str, Any]:
    return {
        resolve_sovereign_id(agent): agent for agent in runtime.registry.all() if is_crew_agent(agent, runtime.ontology)
    }


def _plain(text: str) -> str:
    """Without regard to case, the kind of apostrophe, spaces, and marks or markup around the text.

    For a comparison alone: folding the case can turn a mark (U+0345) into a letter, so no letter is looked for in it.
    """
    return " ".join(text.replace("\N{RIGHT SINGLE QUOTATION MARK}", "'").casefold().split()).strip(" .,;|*_`\"'")


def _given(reply: str) -> tuple[dict[str, list[str]], bool]:
    """All of a reply: the texts for each label, as she wrote them, and whether a word stands where no label takes it.

    A label's text goes from its colon to the next label or the line's end. What stands before a line's first label, or
    on a line without one, is no label's; signs without a letter (a list mark, a number, a rule) are no word.
    """
    given: dict[str, list[str]] = {}
    more = False
    for line in reply.splitlines():
        labels = list(_LABEL.finditer(line))
        starts = [*(label.start() for label in labels), len(line)]
        more = more or any(char.isalpha() for char in line[:starts[0]])
        for label, end in zip(labels, starts[1:], strict=True):
            given.setdefault(label[1].upper(), []).append(line[label.end():end])
    return given, more


def _is_right(label: str, fact: str, given: list[str]) -> bool:
    """Whether she gave something for this label, and all of it is the fact; a department may be called one."""
    own = _plain(fact)
    forms = {own, f"{own} department", f"the {own} department"} if label == "DEPARTMENT" else {own}
    return bool(given) and forms.issuperset(map(_plain, given))


def _when(at: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(at))
