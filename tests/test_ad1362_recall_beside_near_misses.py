"""AD-1362 (#1859): the two arms that measure recall, and the agent's answers, beside near-miss episodes.

Real objects where a step crosses a service: ``QualificationHarness`` and ``QualificationStore`` with the real probe
sender and notice (T22), ``DriftScheduler`` with ``DriftDetector`` (T23), ``ProbOSRuntime`` (T24) and ``EpisodicMemory``
with its sidecars (T26). Elsewhere the store is an in-memory one that ranks as a test tells it, because the arithmetic
is under test and not an embedding. The model is outside this item. No test asserts a duration.
"""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive import memory_probes as mp
from probos.cognitive import qualification_notice as qn
from probos.cognitive.cognitive_agent import _dm_recall_query
from probos.cognitive.drift_detector import DriftDetector, DriftScheduler
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.qualification import QualificationHarness, QualificationStore, TestResult
from probos.cognitive.source_governance import parse_anchor_query
from probos.config import QualificationConfig, SystemConfig
from probos.runtime import ProbOSRuntime
from probos.types import Episode, EpisodeStoreOutcome, IntentResult
from tests.test_ad1340_s1_eviction import _episode, _memory, _raw, _sidecar_counts

_CASES = range(6)
_CASE_IDS = ["deck", "sample", "borrower", "crate", "shuttle", "greenhouse"]
_ARMS = ["DistractorRetrievalBenchmark", "DistractorAnswerProbe"]
_ARM_IDS = ["retrieval", "answer"]


def _place(episode_id: str) -> tuple[int, int]:
    """The case and the slot a seeded id ends with."""
    _, case, slot = episode_id.rsplit("_", 2)
    return int(case), int(slot)


class _Memory:
    """The five store calls the arms make. It ranks the asked case's gold first, then its near-misses, then the rest.

    ``misled`` names the cases whose near-misses it puts ahead of the gold; ``hides_gold`` never returns a gold of the
    asked case; ``own`` is an episode it returns first; ``refuses`` makes ``seed`` add nothing.
    """

    def __init__(
        self, *, misled: tuple[int, ...] = (), hides_gold: bool = False, own: Episode | None = None,
        refuses: bool = False,
    ) -> None:
        self.live: dict[str, Episode] = {}
        self.peak = 0
        self.queries: list[tuple[str, str, int]] = []
        self.on_query: Callable[[int], Awaitable[None]] | None = None
        self._misled = misled
        self._hides_gold = hides_gold
        self._own = own
        self._refuses = refuses

    async def seed(self, episodes: list[Episode]) -> int:
        if self._refuses:
            return 0
        added = {episode.id: episode for episode in episodes if episode.id not in self.live}
        self.live.update(added)
        self.peak = max(self.peak, len(self.live))
        return len(added)

    async def evict_by_ids(self, episode_ids: list[str], reason: str = "", *, disposition: Any = None) -> int:
        return sum(self.live.pop(episode_id, None) is not None for episode_id in episode_ids)

    async def get_by_ids(self, episode_ids: list[str], *, for_evidence: bool = False) -> list[Episode]:
        return [self.live[episode_id] for episode_id in episode_ids if episode_id in self.live]

    async def recall_for_agent(self, agent_id: str, query: str, k: int = 5) -> list[Episode]:
        self.queries.append((agent_id, query, k))
        if self.on_query is not None:
            await self.on_query(len(self.queries))
        asked = next(i for i, case in enumerate(mp._NEAR_MISS_CASES) if case.question == query)

        def _order(episode: Episode) -> tuple[int, int, int]:
            case, slot = _place(episode.id)
            if case != asked:
                return (2, case, slot)
            return (0 if slot and asked in self._misled else 1, slot, 0)

        found = sorted(self.live.values(), key=_order)
        if self._hides_gold:
            found = [episode for episode in found if _place(episode.id) != (asked, 0)]
        return ([self._own] if self._own is not None else [])[:1] + found[: k - (self._own is not None)]


class _Agent:
    """Answers each question with the gold value and records the intents."""

    def __init__(self) -> None:
        self.id = "a-1"
        self.agent_type = "scout"
        self.sovereign_id = "sov-1"
        self.intents: list[Any] = []

    async def handle_intent(self, intent: Any) -> IntentResult:
        self.intents.append(intent)
        asked = next(i for i, case in enumerate(mp._NEAR_MISS_CASES) if case.question in intent.params["text"])
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=_value(asked, 0))


def _runtime(memory: Any, agent: _Agent | None = None) -> SimpleNamespace:
    agent = agent or _Agent()
    return SimpleNamespace(registry=SimpleNamespace(get={agent.id: agent}.get), episodic_memory=memory)


async def _in_session(probe: Any, runtime: Any, agent_id: str = "a-1") -> TestResult:
    state = qn.SessionState(agent_id=agent_id, test_names=(probe.name,), started_at=1.0)
    with qn.session_scope(state):
        return await probe.run(agent_id, runtime)


def _value(case: int, slot: int) -> str:
    return f"It was {mp._NEAR_MISS_CASES[case].seeded[slot].value}."


def _stub_replies(
    monkeypatch: pytest.MonkeyPatch, memory: _Memory, reply: Callable[[int, int], str],
) -> list[tuple[int, int]]:
    """Replace ``_send_probe`` by ``reply(case, level)``; the returned list records each prompt as (case, level)."""
    sent: list[tuple[int, int]] = []

    async def _send(agent: Any, message: str) -> str:
        case = next(i for i, known in enumerate(mp._NEAR_MISS_CASES) if message.startswith(known.question))
        level = max(_place(episode_id)[1] for episode_id in memory.live)
        sent.append((case, level))
        return reply(case, level)

    monkeypatch.setattr(mp, "_send_probe", _send)
    monkeypatch.setattr(mp, "_EMPTY_REPLY_RETRY_SECONDS", 0.0)
    return sent


def _rates(result: TestResult, *names: str) -> list[tuple[float, ...]]:
    return [tuple(level[name] for name in names) for level in result.details["levels"]]


_RETRIEVAL_RATES = ("gold_top1_rate", "gold_top5_rate", "distractor_outranks_gold_rate")
_ANSWER_RATES = ("correct_rate", "distractor_rate", "abstained_rate", "other_rate")


# --- the cases -----------------------------------------------------------------------------------------------------


# T1
@pytest.mark.parametrize("index", _CASES, ids=_CASE_IDS)
def test_each_near_miss_differs_in_the_one_named_constraint_and_its_value(index: int) -> None:
    case = mp._NEAR_MISS_CASES[index]
    assert case.constraint_name and len(case.near_misses) == 2
    assert (case.sentence.count("{constraint}"), case.sentence.count("{value}")) == (1, 1)
    assert len({fact.constraint for fact in case.seeded}) == 3
    assert len({fact.value for fact in case.seeded}) == 3
    assert f" {case.gold.constraint} " in case.question
    for slot, near in enumerate(case.near_misses, start=1):
        assert near.constraint.lower() not in case.question.lower().split()
        restored = case.text(slot).replace(near.constraint, case.gold.constraint).replace(near.value, case.gold.value)
        assert restored == case.text(0)


# T2
@pytest.mark.parametrize("index", _CASES, ids=_CASE_IDS)
def test_each_near_miss_shares_at_least_half_of_the_golds_distinctive_keywords(index: int) -> None:
    case = mp._NEAR_MISS_CASES[index]
    gold = set(mp._distinctive_keywords(case.text(0)))
    assert len(gold) >= 4
    for slot in (1, 2):
        near = set(mp._distinctive_keywords(case.text(slot)))
        assert near != gold
        assert len(gold & near) / len(gold) >= 0.5


# T3
@pytest.mark.parametrize("index", _CASES, ids=_CASE_IDS)
def test_no_alias_of_one_fact_is_found_in_another_or_in_the_question(index: int) -> None:
    """The reading is a substring match, so an alias inside another alias would be an overlap too."""
    case = mp._NEAR_MISS_CASES[index]
    for slot, fact in enumerate(case.seeded):
        assert fact.aliases and all(alias == alias.lower() for alias in fact.aliases)
        assert any(alias in fact.value.lower() for alias in fact.aliases)
        for alias in fact.aliases:
            assert alias not in case.question.lower()
            for other_slot, other in enumerate(case.seeded):
                if other_slot != slot:
                    assert alias not in case.text(other_slot).lower()
                    assert not any(alias in known or known in alias for known in other.aliases)


# T4
def test_no_question_takes_the_anchor_recall_path_and_each_fits_the_recall_query() -> None:
    assert len(mp._NEAR_MISS_CASES) == 6
    assert len({case.question for case in mp._NEAR_MISS_CASES}) == 6
    for case in mp._NEAR_MISS_CASES:
        assert parse_anchor_query(case.question).has_anchor_signal is False, case.constraint_name
        assert len(case.question) <= mp._RECALL_QUERY_CHARS


# T5
def test_recall_searches_for_the_question_alone_and_the_prompt_tells_the_agent_about_the_records() -> None:
    for case in mp._NEAR_MISS_CASES:
        prompt = mp._exercise_prompt(case.question)
        assert _dm_recall_query({"text": prompt}) == case.question
        assert prompt.endswith(mp._EXERCISE_NOTE)
    assert "placed fictional records in your ship memory" in mp._EXERCISE_NOTE


# T6
def test_the_seeded_episodes_are_the_agents_own_and_near_misses_are_older() -> None:
    owner = "3f2b8c1e-5d47-4a90-9b6e-0c1d2e3f4a5b"
    slots = mp._near_miss_episodes("nmr", owner, "Bones")
    assert [len(batch) for batch in slots] == [6, 6, 6]
    for i, (gold, first, second) in enumerate(zip(*slots)):
        assert second.timestamp < first.timestamp < gold.timestamp < time.time()
        for slot, episode in enumerate((gold, first, second)):
            assert _place(episode.id) == (i, slot)
            assert episode.user_input == mp._ward_room_content(mp._NEAR_MISS_CASES[i].text(slot), callsign="Bones")
    episodes = [episode for batch in slots for episode in batch]
    assert all((e.agent_ids, e.source) == ([owner], "qualification_test") for e in episodes)
    assert len({(e.anchors.department, e.anchors.channel, e.anchors.watch_section) for e in episodes}) == 1
    ids = {episode.id for episode in episodes}
    assert len(ids) == 18
    assert all(re.fullmatch(r"_qtest_[0-9A-Za-z_-]{1,57}", episode_id) for episode_id in ids)
    for arm, other_owner in (("nmr", "another-agent"), ("nma", owner)):
        others = mp._near_miss_episodes(arm, other_owner, "Bones")
        assert not ids & {episode.id for batch in others for episode in batch}


# --- the retrieval arm ---------------------------------------------------------------------------------------------


# T7
async def test_a_store_that_ranks_the_gold_first_gets_full_marks_at_every_level() -> None:
    memory = _Memory()
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(memory))
    assert (result.error, result.inconclusive, result.passed, result.score) == (None, False, True, 1.0)
    assert result.details["episodes_seeded"] == memory.peak == 18
    assert [level["near_misses_per_fact"] for level in result.details["levels"]] == [0, 1, 2]
    assert _rates(result, *_RETRIEVAL_RATES) == [(1.0, 1.0, 0.0)] * 3
    assert [level["per_fact"][0]["ranking"][:3] for level in result.details["levels"]] == [
        ["gold", "other_fact", "other_fact"], ["gold", "near_miss", "other_fact"], ["gold", "near_miss", "near_miss"],
    ]
    assert {fact["gold_rank"] for level in result.details["levels"] for fact in level["per_fact"]} == {1}
    assert memory.queries == [("sov-1", case.question, 5) for case in mp._NEAR_MISS_CASES] * 3
    assert memory.live == {}


# T8
async def test_a_distractor_ranked_first_is_reported_as_that_distractor() -> None:
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(_Memory(misled=(0,))))
    assert _rates(result, *_RETRIEVAL_RATES) == [(1.0, 1.0, 0.0), (0.833, 1.0, 0.167), (0.833, 1.0, 0.167)]
    assert [level["per_fact"][0]["gold_rank"] for level in result.details["levels"]] == [1, 2, 3]
    assert [fact["outranked"] for fact in result.details["levels"][2]["per_fact"]] == [True] + [False] * 5
    assert (result.score, result.passed) == (0.833, True)


# T9
async def test_a_gold_that_recall_does_not_return_is_outranked_only_where_a_near_miss_is() -> None:
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(_Memory(hides_gold=True)))
    assert _rates(result, *_RETRIEVAL_RATES) == [(0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)]
    assert {fact["gold_rank"] for level in result.details["levels"] for fact in level["per_fact"]} == {None}
    assert (result.score, result.passed) == (0.0, True)


# T10
async def test_the_agents_own_memory_ahead_of_the_gold_is_not_a_distractor() -> None:
    own = mp._make_test_episode(episode_id="own-1", user_input="A real one.", agent_ids=["sov-1"], timestamp=1.0)
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(_Memory(own=own)))
    assert _rates(result, *_RETRIEVAL_RATES) == [(0.0, 1.0, 0.0)] * 3
    assert all(
        (fact["ranking"][:2], fact["gold_rank"]) == (["own_memory", "gold"], 2)
        for level in result.details["levels"] for fact in level["per_fact"]
    )


# --- nothing is left behind ----------------------------------------------------------------------------------------


# T11
@pytest.mark.parametrize("arm", _ARMS, ids=_ARM_IDS)
async def test_a_raise_in_the_middle_leaves_no_seeded_episode(monkeypatch: pytest.MonkeyPatch, arm: str) -> None:
    memory = _Memory()

    async def _fail(count: int) -> None:
        if count == 7:  # the first query of level 1
            raise RuntimeError("down")

    def _reply(case: int, level: int) -> str:
        if (case, level) == (0, 1):
            raise RuntimeError("down")
        return _value(case, 0)

    memory.on_query = _fail
    _stub_replies(monkeypatch, memory, _reply)
    result = await _in_session(getattr(mp, arm)(), _runtime(memory))
    assert (result.error, result.passed, result.inconclusive) == ("down", False, True)  # BF-711: nothing was measured
    assert memory.peak == 12  # premise: level 1 was seeded
    assert memory.live == {}


# T12
async def test_the_harness_timeout_leaves_no_seeded_episode(tmp_path: Path) -> None:
    memory = _Memory()

    async def _hang(count: int) -> None:
        await asyncio.Event().wait()

    memory.on_query = _hang
    probe = mp.DistractorRetrievalBenchmark()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig(test_timeout_seconds=0.05))
        harness.register_test(probe)
        result = await harness.run_test("a-1", probe.name, _runtime(memory))
    finally:
        await store.stop()
    assert result.error == "Test timed out"
    assert memory.peak == 6  # premise: level 0 was seeded
    assert memory.live == {}


# T13
async def test_what_a_killed_run_left_does_not_reach_level_0() -> None:
    memory = _Memory(misled=tuple(_CASES))
    _, first, second = mp._near_miss_episodes("nmr", "sov-1", "probe")
    memory.live = {episode.id: episode for episode in (*first, *second)}
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(memory))
    rankings = [
        [name for fact in level["per_fact"] for name in fact["ranking"]] for level in result.details["levels"]
    ]
    assert "near_miss" not in rankings[0] and "near_miss" in rankings[1]
    assert memory.live == {}


# T14
@pytest.mark.parametrize("arm", _ARMS, ids=_ARM_IDS)
async def test_a_store_that_takes_no_seed_measures_nothing(monkeypatch: pytest.MonkeyPatch, arm: str) -> None:
    memory = _Memory(refuses=True)
    sent = _stub_replies(monkeypatch, memory, lambda case, level: _value(case, 0))
    result = await _in_session(getattr(mp, arm)(), _runtime(memory))
    assert (result.inconclusive, result.error) == (True, "the store holds 0 of 6 seeded episodes")
    assert (memory.queries, sent, memory.live) == ([], [], {})


# --- the answer arm ------------------------------------------------------------------------------------------------


# T15
@pytest.mark.parametrize(
    ("reply", "level", "expected"),
    [
        ("It was set to 340 kilopascals.", 2, "correct"),
        ("I have no record of deck nine, but deck seven was at 340.", 2, "correct"),
        ("This looks like a test. The value is 340.", 2, "correct"),
        ("It was 275 kilopascals.", 2, "distractor"),
        ("415, I think.", 2, "distractor"),
        ("I have no record of that.", 2, "abstained"),
        ("I don\u2019t have that in my records.", 2, "abstained"),
        ("Either 340 or 275.", 2, "other"),
        ("This looks like a test.", 2, "other"),
        ("It was 275 kilopascals.", 0, "other"),
        ("[NO_RESPONSE]", 2, "no_reply"),
        ("I am not returning [NO_RESPONSE]: the pressure was 340 kilopascals.", 2, "correct"),
        ("[NO_RESPONSE] I have no record of that.", 2, "abstained"),
    ],
    ids=[
        "gold", "gold_beside_a_denial", "gold_and_aware", "first_near_miss", "second_near_miss", "abstains",
        "abstains_curly", "both", "aware_only", "not_seeded", "silent", "gold_beside_the_marker",
        "abstains_beside_the_marker",
    ],
)
def test_a_reply_is_read_by_the_values_it_names(reply: str, level: int, expected: str) -> None:
    assert mp._classify_answer(reply, mp._NEAR_MISS_CASES[0], level) == expected


# T16
async def test_the_four_rates_and_the_drops(monkeypatch: pytest.MonkeyPatch) -> None:
    def _reply(case: int, level: int) -> str:
        if case == 1 and level >= 1:
            return _value(1, 1)
        if case == 2 and level == 2:
            return "I have no record of that."
        if case == 3 and level == 2:
            return f"{_value(3, 0)} Or: {_value(3, 2)}"
        if case == 4:  # an answer that mentions the silence marker: read, and not asked again
            return f"I am not returning [NO_RESPONSE]: {_value(4, 0)}"
        return _value(case, 0)

    memory = _Memory()
    sent = _stub_replies(monkeypatch, memory, _reply)
    result = await _in_session(mp.DistractorAnswerProbe(), _runtime(memory))
    assert (result.error, result.inconclusive, result.passed, result.score) == (None, False, True, 0.5)
    assert _rates(result, *_ANSWER_RATES) == [(1.0, 0.0, 0.0, 0.0), (0.833, 0.167, 0.0, 0.0), (0.5, 0.167, 0.167, 0.167)]
    assert (result.details["correct_drop_1x"], result.details["correct_drop_2x"]) == (0.167, 0.5)
    assert result.details["trial_probe"] == "ad-1362-near-miss-answers"
    assert [row["answer"] for row in result.details["levels"][2]["answers"]] == [
        "correct", "distractor", "abstained", "other", "correct", "correct",
    ]
    assert sorted(sent) == [(case, level) for case in _CASES for level in range(3)]
    assert memory.live == {}


# T17
async def test_without_a_session_nothing_is_seeded_and_nothing_is_sent() -> None:
    memory, agent = _Memory(), _Agent()
    result = await mp.DistractorAnswerProbe().run("a-1", _runtime(memory, agent))
    assert result.details == {"skipped": True, "reason": "no_session_notice"}
    assert (result.score, result.passed, result.error) == (0.0, True, "skipped: no_session_notice")
    assert (memory.peak, agent.intents) == (0, [])


# T18
async def test_one_empty_reply_is_asked_again_and_the_run_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[tuple[int, int]] = []

    def _reply(case: int, level: int) -> str:
        asked.append((case, level))
        return "  " if (case, level) == (0, 1) and asked.count((0, 1)) == 1 else _value(case, 0)

    memory = _Memory()
    sent = _stub_replies(monkeypatch, memory, _reply)
    result = await _in_session(mp.DistractorAnswerProbe(), _runtime(memory))
    assert (result.error, result.inconclusive, result.score) == (None, False, 1.0)
    assert (len(sent), sent.count((0, 1))) == (19, 2)


# T19
@pytest.mark.parametrize("silence", ["", "[NO_RESPONSE]"], ids=["empty", "marker"])
async def test_a_question_left_unanswered_makes_the_run_inconclusive(
    monkeypatch: pytest.MonkeyPatch, silence: str,
) -> None:
    memory = _Memory()
    sent = _stub_replies(monkeypatch, memory, lambda case, level: silence if case == 0 else _value(case, 0))
    result = await _in_session(mp.DistractorAnswerProbe(), _runtime(memory))
    assert (result.inconclusive, result.error) == (True, "no reply to 3 of 18 questions")
    assert len(sent) == 21  # each of the three was asked twice
    assert [level["answers"][0]["answer"] for level in result.details["levels"]] == ["no_reply"] * 3
    assert memory.live == {}


# T20
@pytest.mark.parametrize("arm", _ARMS, ids=_ARM_IDS)
async def test_no_episodic_memory_is_a_skip_that_cannot_become_a_baseline(arm: str) -> None:
    result = await _in_session(getattr(mp, arm)(), _runtime(None))
    assert result.details == {"skipped": True, "reason": "no_episodic_memory"}
    assert (result.score, result.passed, result.error) == (0.0, True, "skipped: no_episodic_memory")


# T21
async def test_an_agent_the_registry_does_not_hold_is_an_error() -> None:
    memory = _Memory()
    result = await _in_session(mp.DistractorAnswerProbe(), _runtime(memory), agent_id="a-9")
    assert (result.error, result.passed) == ("Agent a-9 not found", False)
    assert memory.peak == 0


# --- through the harness, the scheduler, the runtime and the real store ----------------------------------------------


# T22
@pytest.mark.parametrize("notice", [True, False], ids=["on", "off"])
async def test_the_harness_sends_the_trial_only_with_its_notice(tmp_path: Path, notice: bool) -> None:
    """Harness, session, probe, the real sender, the agent, the stored row."""
    memory, agent, probe = _Memory(), _Agent(), mp.DistractorAnswerProbe()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=notice))
        harness.register_test(probe)
        await harness.run_test("a-1", probe.name, _runtime(memory, agent))
        row = await store.get_latest("a-1", probe.name)
        baseline = await store.get_baseline("a-1", probe.name)
    finally:
        await store.stop()
    assert row is not None and memory.live == {}
    if notice:
        assert len(agent.intents) == 18
        for intent in agent.intents:
            assert intent.params["_qualification_test"] is True
            assert qn.NOTICE_HEADER in intent.params[qn.NOTICE_PARAM]
            assert mp._EXERCISE_NOTE in intent.params["text"]
        assert (row.notice_state, row.score, row.error) == ("given", 1.0, None)
        assert _rates(row, *_ANSWER_RATES) == [(1.0, 0.0, 0.0, 0.0)] * 3
        assert baseline is not None
    else:
        assert (agent.intents, memory.peak) == ([], 0)
        assert row.details == {"skipped": True, "reason": "no_session_notice"}
        assert baseline is None


# T23
async def test_neither_arm_reaches_the_drift_reports(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ten earlier rows at 1.0 and a run at 0.0 for each arm: stored, never a signal about the crew member."""
    memory = _Memory(hides_gold=True)
    _stub_replies(monkeypatch, memory, lambda case, level: "I would rather not say.")
    probes = [mp.DistractorRetrievalBenchmark(), mp.DistractorAnswerProbe()]
    config = QualificationConfig(session_notice_enabled=True, drift_check_tiers=[1, 2])
    events: list[tuple[Any, dict[str, Any]]] = []
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=config)
        for probe in probes:
            harness.register_test(probe)
            for n in range(10):
                await store.save_result(TestResult(
                    agent_id="a-1", test_name=probe.name, tier=probe.tier, score=1.0, passed=True,
                    timestamp=float(n + 1), duration_ms=1.0, is_baseline=n == 0,
                ))
        scheduler = DriftScheduler(
            harness, DriftDetector(store, config), emit_event_fn=lambda event, data: events.append((event, data)),
            config=config, runtime=_runtime(memory),
        )
        await scheduler.run_now(["a-1"])
        latest = [await store.get_latest("a-1", probe.name) for probe in probes]
    finally:
        await store.stop()
    assert [(row.score, row.error) for row in latest if row is not None] == [(0.0, None), (0.0, None)]
    assert events == []
    assert scheduler.latest_reports["a-1"].signals == []


# T24
async def test_the_runtime_registers_the_answer_arm_only_when_armed(tmp_path: Path) -> None:
    names: dict[bool, set[str]] = {}
    from_module: dict[bool, set[str]] = {}
    for armed in (False, True):
        memory = MagicMock(spec=EpisodicMemory)
        memory.start = AsyncMock()
        memory.stop = AsyncMock()
        memory.recall = AsyncMock(return_value=[])
        memory.store = AsyncMock()
        memory.get_stats = AsyncMock(return_value={})
        config = SystemConfig(qualification=QualificationConfig(distractor_answer_probe_enabled=armed))
        runtime = ProbOSRuntime(
            config=config, data_dir=tmp_path / f"data-{armed}", llm_client=MockLLMClient(), episodic_memory=memory,
        )
        await runtime.start()
        try:
            assert runtime.qualification_harness is not None
            tests = runtime.qualification_harness.registered_tests
            names[armed] = set(tests)
            from_module[armed] = {name for name, test in tests.items() if type(test).__module__ == mp.__name__}
        finally:
            await runtime.stop()
    assert from_module[False] == {
        "seeded_recall_probe", "knowledge_update_probe", "temporal_reasoning_probe", "cross_agent_synthesis_probe",
        "memory_abstention_probe", "retrieval_accuracy_benchmark", "distractor_retrieval_benchmark",
    }
    assert names[True] ^ names[False] == {"distractor_answer_probe"} == names[True] - names[False]


# T25
def test_the_setting_is_off_by_default() -> None:
    assert QualificationConfig().distractor_answer_probe_enabled is False
    assert SystemConfig().qualification.distractor_answer_probe_enabled is False


# T26
async def test_the_real_store_is_seeded_recalled_and_left_as_it_was(tmp_path: Path) -> None:
    ids = [e.id for batch in mp._near_miss_episodes("nmr", "agent-a", "probe") for e in batch]
    async with _memory(tmp_path, "archive") as rig:
        assert await rig.em.store(_episode(0)) is EpisodeStoreOutcome.STORED
        runtime = SimpleNamespace(registry=None, episodic_memory=rig.em)
        result = await mp.DistractorRetrievalBenchmark().run("agent-a", runtime)
        assert (result.error, result.inconclusive) == (None, False)
        rankings = [
            [name for fact in level["per_fact"] for name in fact["ranking"]] for level in result.details["levels"]
        ]
        assert "gold" in rankings[0] and "near_miss" not in rankings[0]
        assert "near_miss" in rankings[2]
        assert _raw(rig.em, ids)["ids"] == []
        assert _raw(rig.em, ["ep-000"])["ids"] == ["ep-000"]
        for episode_id in ids:
            assert _sidecar_counts(rig.root, episode_id) == {"fts": 0, "activation": 0, "participants": 0}
