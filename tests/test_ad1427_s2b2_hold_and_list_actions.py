"""AD-1427 S2b2 (#2075): the hold and list actions of the crew tool belief_conflicts.

Acceptance line 1 of #2075 through the agentic executor; the store's outcomes; the inputs, a text that does not encode
as UTF-8 among them; the permission of each action; the operation counts; the whole list answer within its bound at
mixed sizes, at four times the store's size and with every character escaped, every source id shown whole and every
omission counted; the list answer read back by a reference reader, every text and source id recovered whatever
punctuation or control character it holds; the hold row and its failure, each failure logged once; a hold, list and
settle chain across the retraction rule on real stores, citing sources as the list shows them; and an accepted hold
through render_context() and the list answer to the request body the model client sends.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from probos.cognitive.action_accounting import CATEGORY as INTENDED_ACTIONS_CATEGORY
from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.cognitive.open_conflicts import (
    MAX_ENTRIES,
    MAX_SOURCE_ID_CHARS,
    MAX_SOURCE_IDS,
    ConflictClaim,
    ConflictState,
    OpenConflict,
    conflict_id,
)
from probos.cognitive.retraction_rule import HOLD_EVENT, SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, RetractionRule
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.protocols import EventLogQuerySpec
from probos.substrate.event_log import EventLog
from probos.tools.belief_conflicts_tool import (
    HOLD_FAILED,
    HOLD_LOG_NOT_WRITTEN,
    INVALID_ACTION,
    INVALID_CLAIM,
    INVALID_HOLD_SOURCES,
    INVALID_ID,
    INVALID_TOPIC,
    LIST_HEADER,
    MAX_LIST_CHARS,
    NO_AGENT,
    NO_HOLD_WRITE,
    NO_MEMORY,
    NO_READ,
    NONE_HELD,
    NOT_HELD,
    REFUSAL_NOT_LOGGED,
    STORE_FULL,
    TOOL_ID,
    UNKNOWN_PARAMETER,
    BeliefConflictsTool,
    list_text,
    register_belief_conflicts_tool,
)
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import is_caller_input_error
from probos.tools.registry import ToolRegistry
from probos.types import LLMRequest, LLMResponse
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_ad1427_s2b1_settle_and_retraction_rule import BONES, CTX, MANUAL, PEER, _bare, _record, _stores, _turn

READ_CTX = {"agent_id": BONES, "permission": "read"}
HOLD_TAKES = "action, topic, own_claim, other_claim, own_sources, other_sources"


def _hold(topic: Any = "coolant flow", own: Any = "42 litres a minute", other: Any = "38 litres a minute", **sources: Any) -> dict[str, Any]:
    """A hold call; ``own_sources`` and ``other_sources`` pass as given."""
    return {"action": "hold", "topic": topic, "own_claim": own, "other_claim": other, **sources}


def _tool(rule: RetractionRule) -> tuple[BeliefConflictsTool, AgentWorkingMemory, MagicMock]:
    """A tool over one agent (BONES) with an empty working memory that shows held conflicts."""
    memory = AgentWorkingMemory(show_held_conflicts=True)
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(id=BONES, sovereign_id="", working_memory=memory)
    return BeliefConflictsTool(agents=agents, rule=rule), memory, agents


@asynccontextmanager
async def _logged(tmp_path: Path) -> AsyncIterator[tuple[EventLog, RetractionRule]]:
    """A real EventLog and a rule (mode off) that writes to it."""
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        yield log, RetractionRule(
            mode="off", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
    finally:
        await log.stop()


# --- the reference reader of a list answer -------------------------------------------------------------------------

_DECODER = json.JSONDecoder()
_CUT_AT = {"topic": 64, "own": 120, "other": 120, "settles_by": 64}  # list_text's cut lengths


def _more(rest: int) -> str:
    return f"+{rest} more held, not shown: this list stops at {MAX_LIST_CHARS} characters."


def _literal(line: str, at: int, text: str) -> int:
    assert line.startswith(text, at), (line, at, text)
    return at + len(text)


def _text_at(line: str, at: int) -> tuple[tuple[str, bool], int]:
    """The quoted text at ``at`` and whether ``...`` after its last quote marks it cut; the index after both."""
    assert line.startswith('"', at), (line, at)
    text, at = _DECODER.raw_decode(line, at)
    cut = line.startswith("...", at)
    return (text, cut), at + 3 * cut


def _ids_at(line: str, label: str) -> tuple[list[str], int]:
    """A claim's line: the source ids of its JSON list and the number counted as not shown."""
    at = _literal(line, 0, label)
    assert line.startswith("[", at), line
    ids, at = _DECODER.raw_decode(line, at)
    assert type(ids) is list and all(type(source) is str for source in ids)
    tail = line[at:]
    if not tail:
        return ids, 0
    assert tail.startswith(" +") and tail.endswith(" not shown"), line
    left = int(tail[2:-len(" not shown")])
    assert tail == f" +{left} not shown" and left > 0
    return ids, left


def _parsed(text: str) -> tuple[list[dict[str, Any]], int]:
    """A list answer read back: per block the id, the four texts (each with whether it was cut) and each claim's shown
    ids with the count not shown; and the count on the last line. Structure is read only outside the quoted texts, which
    ``json`` reads to their end quote, so no text a store holds can be read as structure."""
    lines = text.split("\n")
    assert lines == text.splitlines() and all(line.isprintable() for line in lines)  # no text breaks or bends a line
    assert lines[0] == LIST_HEADER
    rest = 0
    if lines[-1].startswith("+"):
        rest = int(lines[-1][1:lines[-1].index(" ")])
        last = lines.pop()
        assert last == _more(rest) and rest > 0
    assert len(lines) % 3 == 1
    blocks: list[dict[str, Any]] = []
    for at in range(1, len(lines), 3):
        head = lines[at]
        assert head.startswith("["), head
        end = head.index("] ")
        block: dict[str, Any] = {"id": head[1:end]}
        block["topic"], pos = _text_at(head, end + 2)
        block["own"], pos = _text_at(head, _literal(head, pos, ": yours "))
        block["other"], pos = _text_at(head, _literal(head, pos, " vs other "))
        pos = _literal(head, pos, "; settles by: ")
        if head.startswith('"', pos):
            block["settles_by"], pos = _text_at(head, pos)
        else:
            block["settles_by"], pos = ("", False), _literal(head, pos, "not named")
        assert pos == len(head), head
        block["own_ids"] = _ids_at(lines[at + 1], "  your sources: ")
        block["other_ids"] = _ids_at(lines[at + 2], "  other sources: ")
        blocks.append(block)
    return blocks, rest


def _shown_whole(entries: list[OpenConflict]) -> tuple[list[dict[str, Any]], int]:
    """``list_text(entries)`` read back by ``_parsed`` and checked: the whole answer within ``MAX_LIST_CHARS``; the
    entries shown first, oldest first, and the rest counted on the last line; each text whole, or past its cut length
    its first characters marked cut; on each claim's line every source shown a whole id of that claim, in order, and
    the rest counted."""
    text = list_text(entries)
    blocks, rest = _parsed(text)
    assert len(text) <= MAX_LIST_CHARS and len(blocks) + rest == len(entries)
    for entry, block in zip(entries, blocks):
        assert block["id"] == entry.conflict_id
        texts = {"topic": entry.topic, "own": entry.own.value, "other": entry.other.value, "settles_by": entry.settles_by}
        for name, value in texts.items():
            limit = _CUT_AT[name]
            assert block[name] == ((value[:limit - 3], True) if len(value) > limit else (value, False)), name
        for name, claim in (("own_ids", entry.own), ("other_ids", entry.other)):
            ids, left = block[name]
            assert tuple(ids) == claim.source_ids[:len(ids)] and len(ids) + left == len(claim.source_ids)
    return blocks, rest


# --- acceptance line 1 of #2075, through the agentic executor -----------------------------------------------------


class _HoldLLM:
    """One hold call (a contradicting figure with its source, the 2026-11-28 scenario), then a final answer."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments=_hold(other_sources=[f"record:{MANUAL}"]), id="hold-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="held", tokens_used=1, content_blocks=[TextBlock(text="held")])


async def test_an_agent_holds_a_contradicting_figure_with_its_source_and_is_shown_it_next_cycle(tmp_path: Path) -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _stores(tmp_path) as s:
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)
            assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("off"))
            llm = _HoldLLM()
            outcome = await _turn(llm, runtime, BONES, "medical")
            memory = s.bones.working_memory
            (entry,) = memory.held_conflicts.held()
            shown = memory.render_context()
            restored = AgentWorkingMemory.from_dict(memory.to_dict()).held_conflicts.get(entry.conflict_id)
            rows = await s.log.query(category=SETTLEMENT_CATEGORY)
    finally:
        await permissions.stop()
    cid = entry.conflict_id
    offered = {tool["function"]["name"]: tool["function"]["description"] for tool in llm.requests[0].tools}
    assert offered[TOOL_ID].startswith("Hold, list or settle")
    assert offered[TOOL_ID].endswith("Settling is not available at present.")  # holding is not gated by the mode
    assert f"Holding [{cid}]" in llm.requests[1].prompt
    assert outcome.denied_tools == [] and outcome.stopped_reason == "complete"
    assert (entry.topic, entry.own.value, entry.other.value) == ("coolant flow", "42 litres a minute", "38 litres a minute")
    assert (entry.own.source_ids, entry.other.source_ids) == ((), (f"record:{MANUAL}",))
    assert (entry.own.source_label, entry.other.source_label, entry.divergence_key) == ("unknown", "unknown", None)
    assert "Held belief conflicts" in shown and f"[{cid}] coolant flow" in shown  # what the next cycle's context shows
    assert restored is not None and restored.state is ConflictState.HELD
    assert restored.other.source_ids == (f"record:{MANUAL}",)  # through the AD-573 freeze and restore
    (row,) = rows
    assert (row["event"], row["agent_id"], row["detail"]) == (HOLD_EVENT, BONES, "hold added 0/1")
    assert row["data"] == {"conflict_id": cid, "outcome": "added", "own_sources": 0, "other_sources": 1}


# --- list, and the store's outcomes ---------------------------------------------------------------------------------


async def test_list_shows_each_held_entry_with_its_sources_past_the_three_the_context_shows() -> None:
    tool, memory, _agents = _tool(_bare("off"))
    for n in range(5):
        result = await tool.invoke(_hold(topic=f"coolant loop {n}", other_sources=[f"record:manuals/loop-{n}.md"]), CTX)
        assert result.output.splitlines()[1] == HOLD_LOG_NOT_WRITTEN  # premise: this rule has no event log
    listed = await tool.invoke({"action": "list"}, READ_CTX)
    held = memory.held_conflicts.held()
    lines = listed.output.splitlines()
    assert lines[0] == LIST_HEADER and len(lines) == 1 + 3 * 5 and listed.metadata == {"held": 5}
    assert lines[1:4] == [
        f'[{held[0].conflict_id}] "coolant loop 0": yours "42 litres a minute" vs other "38 litres a minute"; settles by: not named',
        "  your sources: []",
        '  other sources: ["record:manuals/loop-0.md"]',
    ]
    assert [line[1:13] for line in lines[1::3]] == [entry.conflict_id for entry in held]  # every one, oldest first
    assert "+ 2 more held" in memory.render_context()  # S1's render stops at three


async def test_list_with_a_conflict_id_shows_that_held_entry_alone_with_the_sources_the_full_list_leaves_out() -> None:
    tool, memory, _agents = _tool(_bare("shadow"))
    for n in range(MAX_ENTRIES):
        ids = [f"record:manuals/{n:02d}-{k}-".ljust(143, "x") for k in range(3)]
        assert (await tool.invoke(_hold(topic=f"loop {n}", own_sources=ids, other_sources=ids[::-1]), CTX)).error is None
    held = memory.held_conflicts.held()
    first, last = held[0], held[-1]
    full = await tool.invoke({"action": "list"}, READ_CTX)
    alone = await tool.invoke({"action": "list", "conflict_id": last.conflict_id}, READ_CTX)
    await tool.invoke({"action": "settle", "conflict_id": first.conflict_id, "kept": "own", "sources": []}, CTX)
    settled = await tool.invoke({"action": "list", "conflict_id": first.conflict_id}, READ_CTX)
    unknown = await tool.invoke({"action": "list", "conflict_id": "0" * 12}, READ_CTX)
    shown = full.output.splitlines()
    at = [line[1:13] for line in shown].index(last.conflict_id)
    assert shown[at + 1:at + 3] == ["  your sources: [] +3 not shown", "  other sources: [] +3 not shown"]  # premise: crowded out
    lines = alone.output.splitlines()
    assert lines[0] == LIST_HEADER and lines[1] == shown[at] and alone.metadata == {"held": 1}
    assert lines[2:] == [
        f"  your sources: {json.dumps(list(last.own.source_ids))}", f"  other sources: {json.dumps(list(last.other.source_ids))}",
    ]
    assert (settled.error, unknown.error) == (NOT_HELD, NOT_HELD)


async def test_holding_again_reports_what_the_store_did_and_list_shows_no_settled_entry() -> None:
    tool, memory, _agents = _tool(_bare("shadow"))
    first = await tool.invoke(_hold(), CTX)
    (entry,) = memory.held_conflicts.held()
    cid = entry.conflict_id
    again = await tool.invoke(_hold(own=" 42  litres a minute "), CTX)
    changed = await tool.invoke(_hold(other="40 litres a minute"), CTX)
    updated = memory.held_conflicts.get(cid)
    settled = await tool.invoke({"action": "settle", "conflict_id": cid, "kept": "own", "sources": []}, CTX)
    listed_after_settle = await tool.invoke({"action": "list"}, CTX)
    renewed = await tool.invoke(_hold(), CTX)
    calls = (first, again, changed, renewed)
    assert [call.output.splitlines()[0] for call in calls] == [
        f"Holding [{cid}]: both claims are kept in your working memory as a held belief conflict.",
        f"[{cid}] is already held with these two claims; nothing changed.",
        f"[{cid}] was already held for this topic and these sources; its two claims are now the ones given.",
        f"[{cid}] had been settled; it is held again with the claims given.",
    ]
    assert [call.metadata["outcome"] for call in calls] == ["added", "unchanged", "updated", "renewed"]
    assert (updated.other.value, updated.opened_at) == ("40 litres a minute", entry.opened_at)
    assert settled.output.startswith(f"Settled [{cid}] in favour of your claim")
    assert listed_after_settle.output == NONE_HELD
    assert memory.held_conflicts.get(cid).state is ConflictState.HELD and len(memory.held_conflicts) == 1


async def test_a_full_store_refuses_the_hold_changes_nothing_and_logs_the_refusal(tmp_path: Path) -> None:
    async with _logged(tmp_path) as (log, rule):
        tool, memory, _agents = _tool(rule)
        for n in range(MAX_ENTRIES):
            assert (await tool.invoke(_hold(topic=f"loop {n}"), CTX)).metadata["outcome"] == "added"
        before = memory.held_conflicts.to_records()
        refused = await tool.invoke(_hold(topic="one more", other_sources=["record:a.md"]), CTX)
        rows = await log.query(category=SETTLEMENT_CATEGORY)
    assert refused.error == STORE_FULL and is_caller_input_error(TOOL_ID, refused.error)
    assert memory.held_conflicts.to_records() == before
    assert len(rows) == MAX_ENTRIES + 1 and rows[0]["detail"] == "hold full 0/1"
    assert rows[0]["data"]["conflict_id"] == conflict_id(BONES, "one more", (), ("record:a.md",))


# --- inputs (rule e), refused before any working memory is read ----------------------------------------------------

_INPUTS = [
    pytest.param({**_hold(), "colour": 1}, UNKNOWN_PARAMETER, id="undeclared"),
    pytest.param({"action": "Hold"}, INVALID_ACTION, id="action-case"),
    pytest.param({"action": "delete"}, INVALID_ACTION, id="action-unknown"),
    pytest.param({"action": ""}, INVALID_ACTION, id="action-empty"),
    pytest.param({"action": None}, INVALID_ACTION, id="action-none"),
    pytest.param({"action": ["hold"]}, INVALID_ACTION, id="action-list"),
    pytest.param({**_hold(), "sources": ["record:x"]}, f"{TOOL_ID}_invalid: action hold takes {HOLD_TAKES}; remove sources.", id="hold-with-sources"),
    pytest.param({**_hold(), "kept": "own", "conflict_id": "abc"}, f"{TOOL_ID}_invalid: action hold takes {HOLD_TAKES}; remove conflict_id, kept.", id="hold-with-settle-params"),
    pytest.param({"action": "list", "topic": "t"}, f"{TOOL_ID}_invalid: action list takes action, conflict_id; remove topic.", id="list-with-topic"),
    pytest.param({"action": "list", "conflict_id": " "}, INVALID_ID, id="list-id-blank"),
    pytest.param({"action": "list", "conflict_id": None}, INVALID_ID, id="list-id-none"),
    pytest.param({"action": "list", "conflict_id": "c" * 65}, INVALID_ID, id="list-id-65"),
    pytest.param(
        {"action": "settle", "conflict_id": "abc", "kept": "own", "own_claim": "a"},
        f"{TOOL_ID}_invalid: action settle takes action, conflict_id, kept, sources; remove own_claim.", id="settle-with-claim",
    ),
    pytest.param({key: value for key, value in _hold().items() if key != "topic"}, INVALID_TOPIC, id="topic-missing"),
    pytest.param(_hold(topic=None), INVALID_TOPIC, id="topic-none"),
    pytest.param(_hold(topic=7), INVALID_TOPIC, id="topic-int"),
    pytest.param(_hold(topic=" \n\t "), INVALID_TOPIC, id="topic-blank"),
    pytest.param(_hold(topic="t" * 201), INVALID_TOPIC, id="topic-201"),
    pytest.param(_hold(own=None), INVALID_CLAIM, id="own-none"),
    pytest.param(_hold(own="   "), INVALID_CLAIM, id="own-blank"),
    pytest.param(_hold(other=42), INVALID_CLAIM, id="other-int"),
    pytest.param(_hold(other="x" * 301), INVALID_CLAIM, id="other-301"),
    pytest.param(_hold(own="Forty litres", other="forty  LITRES"), INVALID_CLAIM, id="claims-same-case"),
    pytest.param(_hold(own_sources="record:x"), INVALID_HOLD_SOURCES, id="own-sources-str"),
    pytest.param(_hold(other_sources=None), INVALID_HOLD_SOURCES, id="other-sources-none"),
    pytest.param(_hold(other_sources=[1]), INVALID_HOLD_SOURCES, id="source-int"),
    pytest.param(_hold(own_sources=["x" * 257]), INVALID_HOLD_SOURCES, id="source-257"),
    pytest.param(_hold(other_sources=[f"event:{n}" for n in range(17)]), INVALID_HOLD_SOURCES, id="17-sources"),
    pytest.param(_hold(other_sources=["record:a\nb"]), INVALID_HOLD_SOURCES, id="source-newline"),
    # review round 3: a text that does not encode as UTF-8 (strict) is refused; a source that is not printable already was
    pytest.param(_hold(topic="port \U0000d800 coolant"), INVALID_TOPIC, id="topic-lone-surrogate"),
    pytest.param(_hold(own="42 \U0000dfff litres"), INVALID_CLAIM, id="own-lone-surrogate"),
    pytest.param(_hold(other="38 \U0000d83d\U0000de00 litres"), INVALID_CLAIM, id="other-surrogate-pair"),
    pytest.param(_hold(own_sources=["record:\U0000d800.md"]), INVALID_HOLD_SOURCES, id="source-lone-surrogate"),
    pytest.param(_hold(other_sources=["record:a\x00b"]), INVALID_HOLD_SOURCES, id="source-nul"),
    pytest.param(_hold(other_sources=["record:a\U00002028b"]), INVALID_HOLD_SOURCES, id="source-line-separator"),
    pytest.param(_hold(own_sources=["record:a\U0000200bb"]), INVALID_HOLD_SOURCES, id="source-zero-width"),
]


@pytest.mark.parametrize(("params", "error"), _INPUTS)
async def test_a_bad_hold_or_list_input_is_refused_before_any_working_memory_is_read(params: dict[str, Any], error: str) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(params, CTX)
    assert result.error == error and is_caller_input_error(TOOL_ID, error) and agents.get.call_count == 0


_STORED = [  # (what the agent gives, what hold stores): text that encodes as UTF-8, its whitespace runs collapsed
    pytest.param("port \x00 coolant", "port \x00 coolant", id="nul"),
    pytest.param("a\x07\x1b[31m\x7f\x9fb", "a\x07\x1b[31m\x7f\x9fb", id="control-characters"),
    pytest.param("port\U00002028coolant\x85flow\x1fnow", "port coolant flow now", id="line-separators-collapse"),
    pytest.param("a\U0000200bb\U0000202ec\U00002066d", "a\U0000200bb\U0000202ec\U00002066d", id="zero-width-and-bidi"),
    pytest.param(json.loads(json.dumps("a\U0001f600b")), "a\U0001f600b", id="escaped-surrogate-pair"),  # one character
    pytest.param("\U0000202e" + "t" * 198 + "\U0000200b", "\U0000202e" + "t" * 198 + "\U0000200b", id="at-the-topic-limit"),
]


@pytest.mark.parametrize(("given", "stored"), _STORED)
async def test_hold_stores_text_that_encodes_as_utf8_and_list_shows_it_escaped_on_printable_lines(given: str, stored: str) -> None:
    tool, memory, _agents = _tool(_bare("off"))
    result = await tool.invoke(_hold(topic=given, own=f"o {given}", other=f"p {given}"), CTX)
    listed = await tool.invoke({"action": "list"}, READ_CTX)
    (entry,) = memory.held_conflicts.held()
    texts = (entry.topic, entry.own.value, entry.other.value)
    assert result.error is None and texts == (stored, f"o {stored}", f"p {stored}")
    assert all(text.encode("utf-8") for text in texts)  # every text hold stores encodes as UTF-8 (strict)
    assert listed.output == list_text([entry]) and listed.output.encode("utf-8")
    _shown_whole([entry])  # every line printable; each text a JSON string that reads back as stored, whole or cut


@pytest.mark.parametrize(
    ("params", "context", "error"),
    [
        pytest.param(_hold(), READ_CTX, NO_HOLD_WRITE, id="hold-read"),
        pytest.param(_hold(), {"agent_id": BONES}, NO_HOLD_WRITE, id="hold-no-permission"),
        pytest.param(_hold(), None, NO_AGENT, id="hold-no-context"),
        pytest.param(_hold(), {"agent_id": "", "permission": "write"}, NO_AGENT, id="hold-blank-agent"),
        pytest.param({"action": "list"}, {"agent_id": BONES, "permission": "observe"}, NO_READ, id="list-observe"),
        pytest.param({"action": "list"}, {"agent_id": BONES, "permission": "none"}, NO_READ, id="list-none"),
        pytest.param({"action": "list"}, {"agent_id": BONES}, NO_READ, id="list-no-permission"),
        pytest.param({"action": "list"}, {"agent_id": 7, "permission": "read"}, NO_AGENT, id="list-int-agent"),
    ],
)
async def test_hold_needs_write_and_list_needs_read_before_any_working_memory_is_read(
    params: dict[str, Any], context: Any, error: str,
) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(params, context)
    assert result.error == error and agents.get.call_count == 0
    assert is_caller_input_error(TOOL_ID, error) is (error in (NO_HOLD_WRITE, NO_READ))


@pytest.mark.parametrize("permission", ["read", "write", "full"])
async def test_list_answers_at_read_write_and_full(permission: str) -> None:
    tool, _memory, agents = _tool(_bare("off"))
    await tool.invoke(_hold(), CTX)
    listed = await tool.invoke({"action": "list"}, {"agent_id": BONES, "permission": permission})
    assert listed.output.splitlines()[0] == LIST_HEADER and agents.get.call_count == 2


@pytest.mark.parametrize("params", [_hold(), {"action": "list"}], ids=["hold", "list"])
async def test_an_agent_without_a_working_memory_that_holds_conflicts_changes_nothing(params: dict[str, Any]) -> None:
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(working_memory=None)
    result = await BeliefConflictsTool(agents=agents, rule=_bare("off")).invoke(params, CTX)
    assert result.error == NO_MEMORY and agents.get.call_count == 1


# --- bounds and counts (rules f, g) -------------------------------------------------------------------------------


async def test_a_hold_judges_nothing_reads_one_agent_and_writes_one_row_and_a_list_writes_none(tmp_path: Path) -> None:
    async with _logged(tmp_path) as (log, rule):
        tool, _memory, agents = _tool(rule)
        with patch.object(rule, "judge", AsyncMock()) as judge, patch.object(log, "log", wraps=log.log) as writes:
            held = await tool.invoke(_hold(own_sources=["record:a.md"], other_sources=["record:b.md", "record:c.md"]), CTX)
            hold_counts = (judge.await_count, agents.get.call_count, writes.await_count)
            listed = await tool.invoke({"action": "list"}, READ_CTX)
            list_counts = (agents.get.call_count - hold_counts[1], writes.await_count - hold_counts[2])
        rows = await log.query(category=SETTLEMENT_CATEGORY)
    assert held.error is None and listed.error is None
    assert hold_counts == (0, 1, 1) and list_counts == (1, 0)
    assert [row["detail"] for row in rows] == ["hold added 1/2"]


@pytest.mark.parametrize(
    ("requested", "error", "reads"),
    [
        ("x\x00y", INVALID_ID, (1, 0, 0)),  # BF-1100 (#2200): an unprintable id is refused before the registry is read
        ("a\nb", INVALID_ID, (1, 0, 0)),
        ("\x1b[31m", INVALID_ID, (1, 0, 0)),
        ("0" * 12, NOT_HELD, (2, 1, 0)),  # an unknown printable id is looked up once
    ],
    ids=["nul", "newline", "escape", "unknown"],
)
async def test_list_by_an_unknown_conflict_id_reads_the_store_once_and_by_an_unprintable_one_not_at_all(
    requested: str, error: str, reads: tuple[int, int, int],
) -> None:
    tool, memory, agents = _tool(_bare("off"))
    await tool.invoke(_hold(), CTX)
    store = memory.held_conflicts
    with patch.object(store, "get", wraps=store.get) as get, patch.object(store, "held", wraps=store.held) as held:
        result = await tool.invoke({"action": "list", "conflict_id": requested}, READ_CTX)
    assert result.error == error and is_caller_input_error(TOOL_ID, error)
    assert (agents.get.call_count, get.call_count, held.call_count) == reads  # the hold's registry read, then the list's


def _worst(n: int) -> OpenConflict:
    """An entry at every S1 bound: topic 200, values 300, settles_by 200, 16 distinct sources of 256 per claim."""
    sources = tuple(f"record:{n:03d}{i:02d}" + "x" * (MAX_SOURCE_ID_CHARS - 12) for i in range(MAX_SOURCE_IDS))
    return OpenConflict(
        conflict_id=f"{n:012x}", topic="t" * 200,
        own=ConflictClaim("o" * 300, "unknown", sources), other=ConflictClaim("p" * 300, "unknown", sources[::-1]),
        settles_by="s" * 200, opened_at=float(n),
    )


def _escaped(n: int) -> OpenConflict:
    """An entry at every S1 bound whose every character the list escapes to 12 (outside the BMP and not printable):
    topic, two differing claims, settles_by and 16 distinct source ids a claim (review round 3)."""
    tag, cancel = "\U000e0001", "\U000e007f"
    sources = tuple(chr(0xE0020 + i) * MAX_SOURCE_ID_CHARS for i in range(MAX_SOURCE_IDS))
    return OpenConflict(
        conflict_id=f"{n:012x}", topic=tag * 200, own=ConflictClaim(tag * 300, "unknown", sources),
        other=ConflictClaim(cancel * 300, "unknown", sources[::-1]), settles_by=tag * 200, opened_at=float(n),
    )


_TOPICS, _VALUES, _COUNTS, _LENGTHS = (1, 23, 64, 65, 200), (1, 117, 120, 121, 300), (0, 1, 3, 16), (13, 60, 143, 256)


def _ids(n: int, side: str, count: int, length: int) -> tuple[str, ...]:
    return tuple(f"record:{side}{n:03d}{k:02d}".ljust(length, "x") for k in range(count))


def _mixed(n: int, turn: int) -> OpenConflict:
    """Entry ``n`` of a list of mixed sizes: topic, values, settles_by and the number and length of the sources cycle
    at different periods, shifted by ``turn``."""
    i = n + turn
    length = _LENGTHS[(i // 3) % 4]
    return OpenConflict(
        conflict_id=f"{n:012x}", topic="t" * _TOPICS[i % 5],
        own=ConflictClaim("o" * _VALUES[(i // 2) % 5], "unknown", _ids(n, "o", _COUNTS[i % 4], length)),
        other=ConflictClaim("p" * _VALUES[(i // 5) % 5], "unknown", _ids(n, "p", _COUNTS[(i + 1) % 4], length)),
        settles_by="s" * _TOPICS[(i + 2) % 5], opened_at=float(n),
    )


def _reviewed(n: int) -> OpenConflict:
    """Review round 1's case: topic 25, values 121 or 122, one 67-character source a claim (6,060 characters before O10)."""
    return OpenConflict(
        conflict_id=f"{n:012x}", topic="t" * 23 + f"{n:02d}",
        own=ConflictClaim("o" * 120 + str(n), "unknown", ("record:" + "a" * 60,)),
        other=ConflictClaim("p" * 120 + str(n), "unknown", ("record:" + "b" * 60,)),
        settles_by="", opened_at=float(n),
    )


_ADVERSE = (
    '"', "\\", '" vs other "', "; settles by: ", "] ", "[000000000000] ", ", ", '": yours "', "...", '"...', "[]",
    '["x"]', "not named", "+1 not shown", " +3 not shown", _more(2), "a\nb", "\r", "\t", "\U00002028", "\x85", "\x00",
    "\x1b[31m", "\x7f", "\U0000200b", "\ud800", "\U000000b0C", "\U0001f680",
)
_SIZES = (1, 61, 64, 65, 117, 120, 121, 200)


def _adverse_ids(n: int, i: int, side: str, count: int) -> tuple[str, ...]:
    """``count`` source ids: the first one text of ``_ADVERSE`` alone (stripped, as S1 stores an id), each other one
    of them after a distinct tag, at the lengths of ``_LENGTHS``."""
    if not count:
        return ()
    first = _ADVERSE[i % len(_ADVERSE)].strip() or "blank"
    tagged = [(f"{side}{n}.{k} " + _ADVERSE[(i + k) % len(_ADVERSE)] * 64)[:_LENGTHS[(i + k) % 4]] for k in range(1, count)]
    return (first, *tagged)


def _adverse(n: int, turn: int) -> OpenConflict:
    """Entry ``n`` whose topic, claims, settles_by and source ids hold the texts of ``_ADVERSE`` at lengths on both
    sides of each cut, shifted by ``turn``."""
    i = n + turn

    def text(k: int) -> str:
        return ("v" + _ADVERSE[(i + k) % len(_ADVERSE)] * 200)[:_SIZES[(i + k) % len(_SIZES)]]

    return OpenConflict(
        conflict_id=f"{n:012x}", topic=text(0),
        own=ConflictClaim(text(1), "unknown", _adverse_ids(n, i, "o", _COUNTS[i % 4])),
        other=ConflictClaim(text(2), "unknown", _adverse_ids(n, i + 1, "p", _COUNTS[(i + 1) % 4])),
        settles_by=text(3) if i % 3 else "", opened_at=float(n),
    )


def test_the_whole_list_answer_stays_within_its_bound_at_every_s1_bound_and_shows_ids_before_sources() -> None:
    (one,), _ = _shown_whole([_worst(0)])
    store, store_rest = _shown_whole([_worst(n) for n in range(MAX_ENTRIES)])
    four, four_rest = _shown_whole([_worst(n) for n in range(4 * MAX_ENTRIES)])
    assert (len(one["own_ids"][0]), len(one["other_ids"][0]), one["other_ids"][1]) == (MAX_SOURCE_IDS, 4, 12)  # 20 of 32
    assert (len(store), store_rest, len(four), four_rest) == (11, 9, 11, 69)
    assert [len(block["own_ids"][0]) + len(block["other_ids"][0]) for block in four] == [1] + [0] * 10  # ids first
    escaped = [_escaped(n) for n in range(4 * MAX_ENTRIES)]  # every character escaped (review round 3)
    for count in (1, MAX_ENTRIES, 4 * MAX_ENTRIES):
        (block,), rest = _shown_whole(escaped[:count])
        assert rest == count - 1 and (block["own_ids"], block["other_ids"]) == (([], MAX_SOURCE_IDS), ([], MAX_SOURCE_IDS))
    sizes = [len(list_text(escaped[:count])) for count in (1, MAX_ENTRIES, 4 * MAX_ENTRIES)]
    assert (sizes, len(list_text(escaped[:1]).splitlines()[1])) == ([4_528, 4_590, 4_590], 4_339)
    assert list_text([]) == NONE_HELD


def test_the_whole_list_answer_stays_within_its_bound_at_mixed_sizes_and_counts_what_it_leaves_out() -> None:
    reviewed, rest = _shown_whole([_reviewed(n) for n in range(MAX_ENTRIES)])
    assert (len(reviewed), rest) == (14, 6)
    tight = [OpenConflict(f"{n:012x}", "t" * 15, ConflictClaim("o"), ConflictClaim("p"), "", float(n)) for n in range(51)]
    assert len(LIST_HEADER) + 49 * (1 + 118) == 5_952  # premise: 49 of these 118-character blocks fit, the last line does not
    assert _shown_whole(tight)[1] == 3
    for count in range(1, 4 * MAX_ENTRIES + 1):
        for turn in range(5):
            _shown_whole([_mixed(n, turn) for n in range(count)])


def test_every_text_and_source_id_reads_back_whole_or_cut_whatever_it_holds() -> None:
    for count in (1, 2, 3, 7, MAX_ENTRIES, 4 * MAX_ENTRIES):
        for turn in range(len(_ADVERSE)):
            _shown_whole([_adverse(n, turn) for n in range(count)])
    ids = ("record:manuals/port; starboard.md", "1 more not shown", '";', "+1 not shown")  # review round 2's cases
    entry = OpenConflict(
        "0" * 12, '"] t', ConflictClaim('a" vs other "b; settles by: c', "unknown", ids), ConflictClaim("...", "unknown", ids[:1]),
        "not named", 0.0,
    )
    (block,), rest = _shown_whole([entry])
    assert (block["own_ids"], block["other_ids"], rest) == ((list(ids), 0), ([ids[0]], 0), 0)
    assert (block["own"], block["settles_by"]) == (('a" vs other "b; settles by: c', False), ("not named", False))


async def test_the_largest_hold_is_accepted_whole() -> None:
    tool, memory, _agents = _tool(_bare("off"))
    sources = [f"record:{i:02d}" + "x" * (MAX_SOURCE_ID_CHARS - 9) for i in range(MAX_SOURCE_IDS)]
    result = await tool.invoke(
        _hold(topic="t" * 200, own="o" * 300, other="p" * 300, own_sources=sources, other_sources=sources[::-1]), CTX,
    )
    (entry,) = memory.held_conflicts.held()
    assert result.metadata["outcome"] == "added"
    assert (len(entry.topic), len(entry.own.value), entry.other.source_ids) == (200, 300, tuple(sources[::-1]))


# --- failure ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("full", [False, True], ids=["added", "full"])
async def test_a_hold_row_that_cannot_be_written_leaves_the_hold_and_says_only_what_holds(tmp_path: Path, full: bool) -> None:
    async with _logged(tmp_path) as (log, rule):
        tool, memory, _agents = _tool(rule)
        if full:
            for n in range(MAX_ENTRIES):
                await tool.invoke(_hold(topic=f"loop {n}"), CTX)
        with patch.object(log, "log", AsyncMock(side_effect=TimeoutError("busy"))):
            result = await tool.invoke(_hold(topic="the last"), CTX)
    if full:
        assert result.error.splitlines() == [STORE_FULL, REFUSAL_NOT_LOGGED] and len(memory.held_conflicts) == MAX_ENTRIES
    else:
        assert result.output.splitlines()[1] == HOLD_LOG_NOT_WRITTEN and len(memory.held_conflicts) == 1


@pytest.mark.parametrize("failure", ["raises", "no-row-id"])
async def test_a_hold_row_the_event_log_does_not_write_is_logged_once_at_warning(
    tmp_path: Path, caplog: Any, failure: str,
) -> None:
    write = AsyncMock(side_effect=TimeoutError("busy")) if failure == "raises" else AsyncMock(return_value=None)
    async with _logged(tmp_path) as (log, rule):
        tool, memory, _agents = _tool(rule)
        caplog.set_level(logging.WARNING, logger="probos.cognitive.retraction_rule")
        with patch.object(log, "log", write):
            result = await tool.invoke(_hold(), CTX)
    warned = [r for r in caplog.records if r.name == "probos.cognitive.retraction_rule" and r.levelno == logging.WARNING]
    assert result.output.splitlines()[1] == HOLD_LOG_NOT_WRITTEN and len(memory.held_conflicts) == 1
    assert len(warned) == 1 and "the hold row for" in warned[0].getMessage() and "(outcome added)" in warned[0].getMessage()
    assert (warned[0].exc_info is not None) is (failure == "raises")  # a traceback only when the write raised


async def test_a_hold_the_store_refuses_as_input_changes_nothing() -> None:
    memory = AgentWorkingMemory()
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(working_memory=memory)
    long_id = "a" * 300  # past S1's agent-id bound (open_conflicts.MAX_AGENT_ID_CHARS, 256)
    result = await BeliefConflictsTool(agents=agents, rule=_bare("off")).invoke(_hold(), {"agent_id": long_id, "permission": "write"})
    assert result.error == HOLD_FAILED and len(memory.held_conflicts) == 0


# --- the chain across the seam: hold, list, settle under the rule, on real stores (rule h) -------------------------


async def test_a_held_figure_is_listed_and_settled_on_a_counted_source_and_its_hold_row_is_no_source(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        divergence = s.hold()  # S2a's entry for the same agent
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=[f"record:{MANUAL}"]))
        cid = held.metadata["conflict_id"]
        listed = await call({"action": "list"})
        (hold_row,) = [row for row in await s.rows() if row["event"] == HOLD_EVENT]
        on_row = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [f"event:{hold_row['id']}"]})
        on_manual = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [f"record:{MANUAL}"]})
        events = [row["event"] for row in await s.rows()]
        mine = s.bones.working_memory.held_conflicts.get(cid)
        theirs = s.bones.working_memory.held_conflicts.get(divergence)
    assert cid != divergence
    assert f'[{divergence}] "warp-core' in listed.output and f'  other sources: ["{PEER}"]' in listed.output  # S2a's path as stored
    assert f'[{cid}] "coolant flow"' in listed.output and f'  other sources: ["record:{MANUAL}"]' in listed.output
    # BF-1100 (#2200): the refusal shows each source as a JSON string
    assert on_row.error.splitlines()[1] == f"Sources: \"event:{hold_row['id']}\" -> settlement_row."
    assert on_manual.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."
    assert (mine.state, theirs.state) == (ConflictState.SETTLED, ConflictState.HELD)
    assert events == [HOLD_EVENT, SETTLEMENT_EVENT, SETTLEMENT_EVENT]


async def test_a_hold_row_reads_back_through_the_governed_query_and_a_shadow_settlement_on_it_counts_nothing(
    tmp_path: Path,
) -> None:
    async with _stores(tmp_path) as s:
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("shadow"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=[f"record:{MANUAL}"]))
        cid = held.metadata["conflict_id"]
        now = datetime.now(timezone.utc)
        batch = await s.log.query_governed(EventLogQuerySpec(  # what event_log_query hands an agent
            start_time=now - timedelta(hours=1), end_time=now + timedelta(minutes=1), category=SETTLEMENT_CATEGORY,
            event=HOLD_EVENT, correlation_id=None, agent_id=None, limit=10, order="oldest_first", aggregate="none"))
        # AD-541's recall cross-check reads the agent's newest row outside intended_actions (cognitive_agent.py:12527-12541)
        (newest,) = await s.log.query(agent_id=BONES, limit=1, exclude_category=INTENDED_ACTIONS_CATEGORY)
        settled = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [f"event:{newest['id']}"]})
        (settlement,) = [row for row in await s.rows() if row["event"] == SETTLEMENT_EVENT]
    (row,) = batch.rows
    assert (row.event, row.agent_id, row.detail, batch.truncated) == (HOLD_EVENT, BONES, "hold added 0/1", False)
    assert json.loads(json.dumps(row.data)) == {"conflict_id": cid, "outcome": "added", "own_sources": 0, "other_sources": 1}
    assert newest["event"] == HOLD_EVENT  # a hold row is read like any row of the agent (the rule's docstring)
    assert abs(datetime.fromisoformat(newest["timestamp"]).timestamp() - time.time()) < 120
    assert settled.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."  # shadow applies
    assert (settlement["data"]["judgement"], settlement["data"]["counted"]) == ("no_counted_source", 0)
    assert settlement["data"]["sources"] == [[f"event:{newest['id']}", "event", "settlement_row"]]


async def test_long_and_punctuated_source_ids_are_listed_whole_and_settle_the_entry_when_cited_as_the_list_shows_them(
    tmp_path: Path,
) -> None:
    long_path = "manuals/" + "c" * 125 + ".md"  # record:<path> is 143 characters (round 1's case; the bound is 256)
    punctuated = "manuals/port; starboard.md"  # review round 2's case: the old list separator inside one id
    ids = [f"record:{long_path}", "record:" + "d" * (MAX_SOURCE_ID_CHARS - 7), f"record:{punctuated}", "1 more not shown", 'event:"7"]']
    async with _stores(tmp_path) as s:
        _record(tmp_path / "records", long_path, "Scotty", "ship")
        _record(tmp_path / "records", punctuated, "Scotty", "ship")
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=ids))
        cid = held.metadata["conflict_id"]
        listed = await call({"action": "list"})
        (block,), rest = _parsed(listed.output)
        shown, left = block["other_ids"]
        settled = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [shown[0], shown[2]]})
        (row,) = [row for row in await s.rows() if row["event"] == SETTLEMENT_EVENT]
    assert (shown, left, rest) == (ids, 0, 0) and [len(source) for source in shown[:2]] == [143, MAX_SOURCE_ID_CHARS]
    assert settled.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 2."
    assert row["data"]["counted"] == 2  # each id cited as shown is an id held


# --- the whole chain to the model: an accepted hold, render_context() and the list answer, the request body ---------


async def test_a_hold_reaches_the_model_request_through_render_context_and_the_list_and_a_surrogate_never_does() -> None:
    tool, memory, _agents = _tool(_bare("off"))
    refused = [
        await tool.invoke(_hold(topic="port \U0000d800 coolant"), CTX),
        await tool.invoke(_hold(own="42 \U0000dfff litres"), CTX),
        await tool.invoke(_hold(other="38 \U0000d83d\U0000de00 litres"), CTX),
    ]
    topic = "\x00\x07\x7f\x9f\U0000200b\U0000202e" + json.loads(json.dumps("\U0001f600")) + " coolant"
    held = await tool.invoke(
        _hold(topic=topic, own="42\U00002028litres\x85a minute", other="38 \U00002066litres\U00002069 a minute",
              other_sources=[f"record:{MANUAL}"]), CTX,
    )
    listed = await tool.invoke({"action": "list"}, READ_CTX)
    prompts = [memory.render_context(), listed.output]
    bodies: list[bytes] = []

    def model(request: httpx.Request) -> httpx.Response:  # the model's side of the real HTTPX client
        bodies.append(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = OpenAICompatibleClient()
    async with httpx.AsyncClient(transport=httpx.MockTransport(model), base_url="http://llm.test/v1/") as http:
        answers = [
            (await client._call_openai(LLMRequest(prompt=text), "m", http, timeout=1.0)).content for text in prompts
        ]
        with pytest.raises(UnicodeEncodeError):  # premise: what the refusals keep out of every request body
            await client._call_openai(LLMRequest(prompt="port \U0000d800 coolant"), "m", http, timeout=1.0)
    assert [result.error for result in refused] == [INVALID_TOPIC, INVALID_CLAIM, INVALID_CLAIM]
    assert held.error is None and len(memory.held_conflicts) == 1 and f"[{held.metadata['conflict_id']}]" in prompts[0]
    assert answers == ["ok", "ok"] and len(bodies) == 2
    assert [json.loads(body)["messages"][-1]["content"] for body in bodies] == prompts  # each prompt sent as built


async def test_a_restored_id_that_is_not_printable_is_skipped_and_the_list_reaches_the_model_request(caplog: Any) -> None:
    """U1, N6 (BF-1113, #2200): restore, list, request body, with a surrogate id and a line-break id beside a good one."""
    tool, memory, agents = _tool(_bare("off"))
    held = await tool.invoke(_hold(other_sources=[f"record:{MANUAL}"]), CTX)
    good = held.metadata["conflict_id"]
    surrogate, line_break = "a" + chr(0xD800) + "b", "a" + chr(10) + "b"
    state = memory.to_dict()
    record = state["held_conflicts"][0]  # premise: the hold is in the frozen state
    state["held_conflicts"] = [{**record, "conflict_id": surrogate}, {**record, "conflict_id": line_break}, record]
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.open_conflicts"):
        restored = AgentWorkingMemory.from_dict(state)
    agents.get.return_value = SimpleNamespace(id=BONES, sovereign_id="", working_memory=restored)
    listed = await tool.invoke({"action": "list"}, READ_CTX)
    bodies: list[bytes] = []

    def model(request: httpx.Request) -> httpx.Response:  # the model's side of the real HTTPX client
        bodies.append(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = OpenAICompatibleClient()
    async with httpx.AsyncClient(transport=httpx.MockTransport(model), base_url="http://llm.test/v1/") as http:
        with pytest.raises(UnicodeEncodeError):  # premise: a surrogate id in a list line would never be sent
            await client._call_openai(LLMRequest(prompt=f"[{surrogate}]"), "m", http, timeout=1.0)
        answer = (await client._call_openai(LLMRequest(prompt=listed.output), "m", http, timeout=1.0)).content
    assert held.error is None and len(good) == 12  # premise: the hold ran and made the store's own id
    assert [entry.conflict_id for entry in restored.held_conflicts.held()] == [good]  # the control id is restored
    assert restored.held_conflicts.get(surrogate) is None and restored.held_conflicts.get(line_break) is None
    assert "2 unreadable, 0 repeated and 0 over-limit" in caplog.text
    assert listed.error is None and listed.metadata["held"] == 1
    assert [block["id"] for block in _parsed(listed.output)[0]] == [good]
    assert answer == "ok" and len(bodies) == 1 and json.loads(bodies[0])["messages"][-1]["content"] == listed.output


# --- the surface an LLM agent reads --------------------------------------------------------------------------------


def test_the_schema_declares_each_action_s_parameters_and_stays_small() -> None:
    tool = BeliefConflictsTool(agents=MagicMock(), rule=_bare("enforce"))
    schema = tool.input_schema
    assert schema["required"] == ["action"] and schema["properties"]["action"]["enum"] == ["hold", "list", "settle"]
    assert set(schema["properties"]) == {
        "action", "topic", "own_claim", "other_claim", "own_sources", "other_sources", "conflict_id", "kept", "sources",
    }
    assert len(json.dumps(schema)) <= 1_000  # sent on each offered turn; 925 measured (the oracle, 2026-12-18)
    assert "Holding judges no source." in tool.description
