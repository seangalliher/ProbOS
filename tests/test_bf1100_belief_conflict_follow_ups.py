"""BF-1100 (#2200, slice S1): follow-ups of AD-1427's belief-conflict tools.

F1: a held line whose stored text holds a surrogate (S2a, from a records name written outside ProbOS) reaches the
model's request body shown as "?". F2: list and settle refuse a conflict_id that is not printable before the registry
is read. F3: settle refuses a source that is not printable. F4: a settlement row the event log does not write is
logged once at WARNING. F6: the settle refusal shows each source as a JSON string.
"""

from __future__ import annotations

import json
import logging
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from probos.cognitive.divergence_conflicts import DivergenceConflicts
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.cognitive.open_conflicts import ConflictState, HoldOutcome
from probos.cognitive.retraction_rule import RetractionRule
from probos.substrate.registry import AgentRegistry
from probos.tools.belief_conflicts_tool import (
    INVALID_ID,
    INVALID_SOURCES,
    LOG_NOT_WRITTEN,
    NO_COUNTED_SOURCE,
    NOT_HELD,
    REFUSAL_NOT_LOGGED,
    BeliefConflictsTool,
)
from probos.types import LLMRequest
from tests.test_ad1427_s2b1_settle_and_retraction_rule import (
    ANCHOR,
    BONES,
    BONES_UUID,
    CTX,
    _alone,
    _bare,
    _crew,
    _settle,
)
from tests.test_ad1427_s2b2_hold_and_list_actions import _tool

# A records directory name holding an undecodable byte, as iterdir() gives it on POSIX (a surrogate escape).
PEER_NAME = "Re" + chr(0xDC80) + "yes"


# --- T1, F1: the held line reaches the request body ------------------------------------------------------------------


async def test_a_divergence_peer_whose_name_does_not_encode_reaches_the_request_body_shown_as_a_question_mark() -> None:
    agents = AgentRegistry()
    bones = _crew(BONES, "Bones", BONES_UUID)
    await agents.register(bones)
    report = DivergenceConflicts(registry=agents).hold_from_divergence(
        {
            "divergence_detected": True, "divergence_topic": "warp-core",
            "divergence_matches": [{"path": f"notebooks/{PEER_NAME}/warp-core.md", "callsign": PEER_NAME}],
        },
        anchor_path=ANCHOR, anchor_holder="Bones",
    )
    text = bones.working_memory.render_context()
    bodies: list[bytes] = []

    def model(request: httpx.Request) -> httpx.Response:  # the model's side of the real HTTPX client
        bodies.append(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = OpenAICompatibleClient()
    async with httpx.AsyncClient(transport=httpx.MockTransport(model), base_url="http://llm.test/v1/") as http:
        answer = (await client._call_openai(LLMRequest(prompt=text), "m", http, timeout=1.0)).content
    (entry,) = bones.working_memory.held_conflicts.held()
    assert [outcome for _, outcome in report.outcomes] == [HoldOutcome.ADDED] and report.unmatched == 1  # premise
    assert entry.other.value == f"notebook entry of {PEER_NAME}"  # premise: the store keeps the value as given
    assert 'vs "notebook entry of Re?yes"' in text and chr(0xDC80) not in text
    assert answer == "ok" and json.loads(bodies[0])["messages"][-1]["content"] == text


# --- T2 and T3, F2: the conflict_id of list and settle ---------------------------------------------------------------

_UNPRINTABLE_IDS = [
    pytest.param("0123" + chr(0) + "abcd", id="nul"),
    pytest.param("0123" + chr(10) + "abcd", id="newline"),
    pytest.param(chr(0x1B) + "[31m0123", id="escape"),
    pytest.param("0123" + chr(0x2028) + "abcd", id="line-separator"),
    pytest.param("0123" + chr(0xD800) + "abcd", id="surrogate"),
]


def _call(action: str, requested: Any) -> dict[str, Any]:
    return {"action": "list", "conflict_id": requested} if action == "list" else _settle(requested, kept="own")


@pytest.mark.parametrize("action", ["list", "settle"])
@pytest.mark.parametrize("requested", _UNPRINTABLE_IDS)
async def test_a_conflict_id_that_is_not_printable_is_refused_by_list_and_settle_before_the_registry_is_read(
    action: str, requested: str,
) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("shadow")).invoke(_call(action, requested), CTX)
    assert result.error == INVALID_ID and agents.get.call_count == 0


@pytest.mark.parametrize("action", ["list", "settle"])
async def test_a_printable_conflict_id_with_a_space_still_reaches_the_working_memory(action: str) -> None:
    tool, _memory, agents = _tool(_bare("shadow"))
    result = await tool.invoke(_call(action, "abc def"), CTX)
    assert result.error == NOT_HELD and agents.get.call_count == 1


# --- T4 and T5, F3: settle's sources ---------------------------------------------------------------------------------

_UNPRINTABLE_SOURCES = [
    pytest.param(["record:a" + chr(10) + "b.md"], id="newline"),
    pytest.param(["record:a" + chr(0) + "b.md"], id="nul"),
    pytest.param(["record:" + chr(0xD800) + ".md"], id="surrogate"),
    pytest.param(["event:1", "record:a" + chr(0x200B) + "b.md"], id="zero-width-second"),
]


@pytest.mark.parametrize("sources", _UNPRINTABLE_SOURCES)
async def test_settle_refuses_a_source_that_is_not_printable_before_the_registry_is_read(sources: list[str]) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("shadow")).invoke(
        _settle("abc", kept="own", sources=sources), CTX,
    )
    assert result.error == INVALID_SOURCES and agents.get.call_count == 0


async def test_settle_stores_a_printable_non_ascii_source_as_given() -> None:
    tool, memory, cid = _alone(_bare("shadow"))
    source = "record:caf" + chr(0xE9) + ".md"
    result = await tool.invoke(_settle(cid, kept="own", sources=[source]), CTX)
    entry = memory.held_conflicts.get(cid)
    assert result.output.startswith(f"Settled [{cid}] in favour of your claim")
    assert (entry.state, entry.settled_source_ids) == (ConflictState.SETTLED, (source,))


# --- T6, F4: a settlement row the event log does not write ------------------------------------------------------------


@pytest.mark.parametrize("failure", ["raises", "no-row-id"])
async def test_a_settlement_row_the_event_log_does_not_write_is_logged_once_at_warning(caplog: Any, failure: str) -> None:
    log = MagicMock()
    log.log = AsyncMock(side_effect=TimeoutError("busy")) if failure == "raises" else AsyncMock(return_value=None)
    rule = RetractionRule(
        mode="shadow", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
    )
    tool, memory, cid = _alone(rule)
    caplog.set_level(logging.WARNING, logger="probos.cognitive.retraction_rule")
    result = await tool.invoke(_settle(cid, kept="own"), CTX)
    warned = [r for r in caplog.records if r.name == "probos.cognitive.retraction_rule" and r.levelno == logging.WARNING]
    assert result.output.splitlines() == [
        f"Settled [{cid}] in favour of your claim; sources recorded with it: 0.", LOG_NOT_WRITTEN,
    ]
    assert memory.held_conflicts.get(cid).state is ConflictState.SETTLED and log.log.await_count == 1
    assert len(warned) == 1 and warned[0].getMessage() == f"AD-1427: the settlement row for {cid} was not written"
    assert (warned[0].exc_info is not None) is (failure == "raises")  # a traceback only when the write raised


# --- T7, F6: the refusal's sources -----------------------------------------------------------------------------------


async def test_the_settle_refusal_shows_each_source_as_a_json_string_cut_after_its_last_quote() -> None:
    tool, memory, cid = _alone(_bare("enforce"))
    long_source = "record:" + "x" * 93  # 100 characters: past the 64 a refusal shows
    result = await tool.invoke(_settle(cid, sources=["a; b -> counted", 'event:"7"', long_source]), CTX)
    assert result.error.splitlines() == [
        NO_COUNTED_SOURCE,
        'Sources: "a; b -> counted" -> unclassified; "event:\\"7\\"" -> lookup_unavailable; '
        '"record:' + "x" * 54 + '"... -> lookup_unavailable.',
        REFUSAL_NOT_LOGGED,  # this rule has no event log
    ]
    assert memory.held_conflicts.get(cid).state is ConflictState.HELD
