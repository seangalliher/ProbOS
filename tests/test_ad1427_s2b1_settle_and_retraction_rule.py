"""AD-1427 S2b1 (#2075): the crew tool belief_conflicts settles a held belief conflict under the retraction rule.

Acceptance line 2 of #2075: an unsourced correction does not settle a held conflict, a sourced one does, and the
settlement is logged with its sources. Where a step crosses a store the real one is used: a ChromaDB-backed
EpisodicMemory, a RecordsStore over files and a started EventLog, all under tmp_path. The conflicts are held by
AD-1427 S2a's holder, and the tool is reached through ToolRegistry.check_and_invoke and the agentic executor. The row
is read back through the governed query, as the event_log_query tool reads it (redaction included).
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import yaml
from pydantic import ValidationError

import probos.startup.finalize as finalize_module
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.agentic_dispatch import _GATED_TOOL_IDS, WorkItemAgenticExecutor
from probos.cognitive.divergence_conflicts import DivergenceConflicts
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.open_conflicts import ConflictClaim, ConflictState
from probos.cognitive.retraction_rule import (
    MAX_LOGGED_ID_CHARS,
    SETTLEMENT_CATEGORY,
    SETTLEMENT_EVENT,
    Judgement,
    Reason,
    RetractionRule,
    SourceKind,
    SourceVerdict,
)
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import BeliefRevisionConfig, SystemConfig
from probos.knowledge.records_store import RecordsStore
from probos.protocols import EventLogQuerySpec
from probos.runtime import ProbOSRuntime
from probos.substrate.event_log import EventLog, bounded_json_payload
from probos.substrate.registry import AgentRegistry
from probos.tools.belief_conflicts_tool import (
    INVALID_ACTION,
    INVALID_ID,
    INVALID_KEPT,
    INVALID_SOURCES,
    LOG_NOT_WRITTEN,
    NO_AGENT,
    NO_COUNTED_SOURCE,
    NO_MEMORY,
    NO_WRITE,
    NOT_HELD,
    REFUSAL_NOT_LOGGED,
    SETTLE_OFF,
    TOOL_ID,
    UNAVAILABLE,
    UNKNOWN_PARAMETER,
    BeliefConflictsTool,
    register_belief_conflicts_tool,
)
from probos.tools.effect_tiers import TIER_CRITICAL, tool_tier
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, is_caller_input_error
from probos.tools.registry import ToolRegistry
from probos.types import AnchorFrame, Episode, LLMResponse, MemorySource
from tests.test_ad1139_oracle_query_tool import _NoToolLLM, _agentic_runtime

BONES, BONES_UUID, REYES = "bones-0", "bones-uuid", "reyes-0"
CTX = {"agent_id": BONES, "permission": "write"}  # what check_and_invoke stamps for an ensign (registry.py:495-500)
ANCHOR = "notebooks/Bones/warp-core.md"
PEER = "notebooks/Reyes/warp-core.md"
MANUAL = "manuals/coolant.md"
DIVERGENCE = {
    "divergence_detected": True, "divergence_topic": "warp-core", "divergence_agents": ["Bones", "Reyes"],
    "divergence_matches": [{"path": PEER, "callsign": "Reyes", "similarity": 0.1}],
}
READERS = {BONES: ("Bones", "medical"), REYES: ("Reyes", "engineering")}


def _episode(episode_id: str, owner: str = BONES_UUID, source: str = "direct", **anchor: str) -> Episode:
    return Episode(
        id=episode_id, timestamp=1_000.0, user_input=f"coolant reading {episode_id}", reflection=episode_id,
        agent_ids=[owner], source=source, anchors=AnchorFrame(**anchor),
    )


EPISODES = (
    _episode("ep-direct", channel="duty_report", trigger_type="duty_cycle"),
    _episode("ep-secondhand", source="secondhand"),
    _episode("ep-unsourced", source=""),
    _episode("ep-ward", channel="ward_room", trigger_agent="Reyes"),
    _episode("ep-crew-dm", channel="dm", trigger_type="direct_message", trigger_agent="Reyes"),
    _episode("ep-captain-dm", channel="dm", trigger_type="direct_message", trigger_agent="captain"),
    _episode("ep-captain-feedback", channel="feedback", trigger_type="human_correction", trigger_agent="captain"),
    _episode("ep-action-from-captain", channel="action", trigger_type="direct_message", trigger_agent="captain"),
    _episode("ep-reyes", owner=REYES),
)


def _crew(agent_id: str, callsign: str, sovereign_id: str = "") -> SimpleNamespace:
    return SimpleNamespace(
        id=agent_id, sovereign_id=sovereign_id, callsign=callsign, agent_type="crew", pool="crew", is_alive=True,
        working_memory=AgentWorkingMemory(show_held_conflicts=True),
    )


def _record(root: Path, path: str, author: str, classification: str, department: str | None = "engineering") -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    front = {"author": author, "classification": classification, "status": "draft"}
    if department is not None:
        front["department"] = department
    target.write_text(f"---\n{yaml.dump(front, sort_keys=False)}---\n\ncoolant flow figures", encoding="utf-8")


def _bare(mode: str, *, captain: bool = False) -> RetractionRule:
    return RetractionRule(
        mode=mode, captain_counts=captain, episodic_memory=None, records_store=None, reader=None, event_log=None,
    )


def _settle(conflict_id: Any, kept: Any = "other", sources: Any = (), **changes: Any) -> dict[str, Any]:
    return {"action": "settle", "conflict_id": conflict_id, "kept": kept, "sources": list(sources), **changes}


def _alone(rule: RetractionRule) -> tuple[BeliefConflictsTool, AgentWorkingMemory, str]:
    """A tool over one agent (BONES) whose working memory holds one conflict, and that conflict's id."""
    memory = AgentWorkingMemory()
    entry = memory.held_conflicts.hold(BONES, "warp-core", ConflictClaim("mine"), ConflictClaim("theirs")).entry
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(id=BONES, sovereign_id="", working_memory=memory)
    return BeliefConflictsTool(agents=agents, rule=rule), memory, entry.conflict_id


@asynccontextmanager
async def _stores(tmp_path: Path, *, episodes: tuple[Episode, ...] = ()) -> AsyncIterator[SimpleNamespace]:
    root = tmp_path / "records"
    _record(root, MANUAL, "Scotty", "ship")
    _record(root, PEER, "Reyes", "ship")
    _record(root, "reports/private-log.md", "Reyes", "private")
    _record(root, "reports/dept-note.md", "Reyes", "department", department=None)
    _record(tmp_path, "outside.md", "Scotty", "ship")  # a readable file beside the records tree, not in it
    cfg = MagicMock()
    cfg.repo_path = str(root)
    cfg.auto_commit = False
    records = RecordsStore(cfg)
    memory = EpisodicMemory(db_path=tmp_path / "episodes.db", max_episodes=200, relevance_threshold=0.3)
    log = EventLog(db_path=tmp_path / "events.db")
    await memory.start()
    await log.start()
    try:
        if episodes:
            assert await memory.seed(list(episodes)) == len(episodes)  # premise
        agents = AgentRegistry()
        bones, reyes = _crew(BONES, "Bones", BONES_UUID), _crew(REYES, "Reyes")
        await agents.register(bones)
        await agents.register(reyes)

        def rule(mode: str, *, captain: bool = False, reader: tuple[str, str] | None = None) -> RetractionRule:
            return RetractionRule(
                mode=mode, captain_counts=captain, episodic_memory=memory, records_store=records,
                reader=(lambda _agent: reader) if reader is not None else (lambda agent: READERS.get(agent, ("", ""))),
                event_log=log,
            )

        async def rows() -> list[dict[str, Any]]:
            return list(reversed(await log.query(category=SETTLEMENT_CATEGORY)))

        def hold() -> str:
            report = DivergenceConflicts(registry=agents).hold_from_divergence(
                DIVERGENCE, anchor_path=ANCHOR, anchor_holder="Bones",
            )
            assert len(report.outcomes) == 2  # premise: S2a's holder holds it for both agents
            (entry,) = bones.working_memory.held_conflicts.held()
            return entry.conflict_id

        yield SimpleNamespace(
            records=records, memory=memory, log=log, agents=agents, bones=bones, reyes=reyes, rule=rule, rows=rows,
            hold=hold,
        )
    finally:
        await log.stop()
        await memory.stop()


# --- acceptance line 2 of #2075, through S2a's holder and the registry ---------------------------------------------


async def test_an_unsourced_correction_leaves_the_entry_held_and_a_sourced_one_settles_it_logged_with_the_source(
    tmp_path: Path,
) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))

        async def call(sources: list[str]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, _settle(cid, sources=sources), agent_department="medical")

        unsourced = await call([])
        notebook = await call([f"record:{PEER}"])
        memory = s.bones.working_memory
        held_after_refusals = memory.held_conflicts.get(cid).state
        shown_after_refusals = "Held belief conflicts" in memory.render_context()
        sourced = await call([f"record:{MANUAL}", f"record:{PEER}"])
        rows = await s.rows()
    assert unsourced.error.splitlines() == [NO_COUNTED_SOURCE, "Sources: none given."]
    # BF-1100 (#2200): the refusal shows each source as a JSON string
    assert notebook.error.splitlines() == [NO_COUNTED_SOURCE, f"Sources: \"record:{PEER}\" -> notebook."]
    assert is_caller_input_error(TOOL_ID, unsourced.error)
    assert held_after_refusals is ConflictState.HELD and shown_after_refusals
    assert sourced.error is None and sourced.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 2."
    settled = memory.held_conflicts.get(cid)
    assert (settled.state, settled.kept.value) == (ConflictState.SETTLED, "other")
    assert settled.settled_source_ids == (f"record:{MANUAL}", f"record:{PEER}")
    assert "Held belief conflicts" not in memory.render_context()
    assert [(r["agent_id"], r["data"]["outcome"], r["data"]["judgement"]) for r in rows] == [
        (BONES, "refused", "no_counted_source"), (BONES, "refused", "no_counted_source"), (BONES, "settled", "counted"),
    ]
    assert rows[2]["data"]["sources"] == [[f"record:{MANUAL}", "record", "counted"], [f"record:{PEER}", "record", "notebook"]]
    assert rows[2]["detail"] == "settled other counted 1/2" and rows[2]["event"] == SETTLEMENT_EVENT


# --- the rule, source by source, on real stores (rules e, f) -------------------------------------------------------


async def test_each_source_is_judged_as_the_module_docstring_states(tmp_path: Path) -> None:
    async with _stores(tmp_path, episodes=EPISODES) as s:
        started = await s.log.log("system", "started")
        settlement = await s.log.log(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, BONES)
        root = s.records.repo_path
        manual = Path(os.path.realpath(root / MANUAL)).as_posix()  # absolute: "C:/..." on Windows, "/..." elsewhere
        rooted = "/" + manual.split(":", 1)[-1].lstrip("/")  # absolute without a drive: "/..." on every platform
        # an alias spelling names the notebook entry only where the filesystem folds case or trailing dots (Windows)
        folded = "notebook" if (root / "NOTEBOOKS").exists() else "not_found"
        dotted = "notebook" if (root / "notebooks.").exists() else "not_found"
        table = [
            ("episode:ep-direct", "episode", "counted"),
            ("episode:ep-secondhand", "episode", "secondhand"),
            ("episode:ep-unsourced", "episode", "no_source_recorded"),
            ("episode:ep-ward", "episode", "message"),
            ("episode:ep-crew-dm", "episode", "message"),
            ("episode:ep-captain-dm", "episode", "captain_not_counted"),
            ("episode:ep-captain-feedback", "episode", "captain_not_counted"),
            ("episode:ep-action-from-captain", "episode", "message"),
            ("episode:ep-reyes", "episode", "not_found"),
            ("episode:ep-missing", "episode", "not_found"),
            ("episode:", "episode", "malformed"),
            (f"record:{MANUAL}", "record", "counted"),
            (f"record:{PEER}", "record", "notebook"),
            ("record:./notebooks/Reyes/../Reyes/warp-core.md", "record", "notebook"),
            ("record:manuals/../notebooks/Reyes/warp-core.md", "record", "notebook"),
            ("record:Notebooks/Reyes/warp-core.md", "record", folded),
            ("record:NOTEBOOKS/Reyes/WARP-CORE.md", "record", folded),
            ("record:notebooks./Reyes/warp-core.md", "record", dotted),
            ("record:reports/private-log.md", "record", "not_found"),
            ("record:../outside.md", "record", "not_found"),
            ("record:manuals/none.md", "record", "not_found"),
            ("record:manuals", "record", "not_found"),
            ("record:manuals/a\x00b.md", "record", "not_found"),
            (f"record:{manual}", "record", "not_found"),
            (f"record:{rooted}", "record", "not_found"),
            (f"event:{started}", "event", "counted"),
            (f"event:{settlement}", "event", "settlement_row"),
            ("event:999999", "event", "not_found"),
            ("event:12a", "event", "malformed"),
            ("event:\u00b2", "event", "malformed"),
            ("the Captain said so", "unclassified", "unclassified"),
        ]
        with (
            patch.object(s.memory, "get_by_ids", wraps=s.memory.get_by_ids) as by_ids,
            patch.object(s.records, "read_entry", wraps=s.records.read_entry) as reads,
            patch.object(s.log, "get_event_chain", wraps=s.log.get_event_chain) as chains,
        ):
            judgement = await s.rule("enforce").judge(BONES, (BONES, BONES_UUID), [row[0] for row in table])
        anonymous = await s.rule("enforce", reader=("Nobody", "")).judge(BONES, (BONES,), ["record:reports/dept-note.md"])
    assert [(v.source_id, v.kind.value, v.reason.value) for v in judgement.verdicts] == table
    assert (judgement.counted, judgement.label) == (3, "counted")
    assert by_ids.await_count == 1 and len(by_ids.await_args.args[0]) == 10
    assert by_ids.await_args.kwargs == {"for_evidence": True}
    assert (reads.await_count, chains.await_count) == (2, 3)  # rule f: the path, resolution and digit checks read nothing
    assert {call.args[0] for call in reads.await_args_list} == {MANUAL, "reports/private-log.md"}  # the canonical paths
    assert [v.reason for v in anonymous.verdicts] == [Reason.NOT_FOUND]  # read_entry admits it; record_is_readable does not


@pytest.mark.parametrize("captain", [False, True], ids=["field-false", "field-true"])
async def test_a_captain_message_counts_only_while_its_field_is_true(tmp_path: Path, captain: bool) -> None:
    sources = ["episode:ep-captain-dm", "episode:ep-captain-feedback", "episode:ep-action-from-captain", "episode:ep-crew-dm"]
    async with _stores(tmp_path, episodes=EPISODES) as s:
        judgement = await s.rule("enforce", captain=captain).judge(BONES, (BONES, BONES_UUID), sources)
    captain_reason = Reason.COUNTED if captain else Reason.CAPTAIN_NOT_COUNTED
    assert [v.reason for v in judgement.verdicts] == [captain_reason, captain_reason, Reason.MESSAGE, Reason.MESSAGE]


async def test_an_unrecognised_label_does_not_count_and_a_member_label_does() -> None:
    memory = SimpleNamespace(get_by_ids=AsyncMock(return_value=[
        Episode(id="g", agent_ids=[BONES], source="group_chat_fanout"),
        Episode(id="m", agent_ids=[BONES], source=MemorySource.DIRECT),
        Episode(id="r", agent_ids=[BONES], source=MemorySource.REFLECTION.value),
    ]))
    rule = RetractionRule(
        mode="enforce", captain_counts=False, episodic_memory=memory, records_store=None, reader=None, event_log=None,
    )
    judgement = await rule.judge(BONES, (BONES,), ["episode:g", "episode:m", "episode:r"])
    assert [v.reason for v in judgement.verdicts] == [Reason.UNRECOGNISED_LABEL, Reason.COUNTED, Reason.COUNTED]


async def test_unwired_or_raising_lookups_count_nothing_and_enforce_keeps_the_entry_held(tmp_path: Path) -> None:
    sources = ["episode:e1", f"record:{MANUAL}", "event:1"]
    _record(tmp_path, MANUAL, "Scotty", "ship")  # the path reaches a file, so the read is reached and raises
    events = SimpleNamespace(get_event_chain=AsyncMock(side_effect=RuntimeError("down")), log=AsyncMock(return_value=7))
    raising = RetractionRule(
        mode="enforce", captain_counts=False,
        episodic_memory=SimpleNamespace(get_by_ids=AsyncMock(side_effect=RuntimeError("down"))),
        records_store=SimpleNamespace(repo_path=tmp_path, read_entry=AsyncMock(side_effect=OSError("down"))),
        reader=MagicMock(side_effect=RuntimeError("down")), event_log=events,
    )
    unwired = await _bare("enforce").judge(BONES, (BONES,), sources)
    judged = await raising.judge(BONES, (BONES,), sources)
    tool, memory, cid = _alone(raising)
    result = await tool.invoke(_settle(cid, sources=sources), CTX)
    assert [v.reason for v in unwired.verdicts] == [Reason.LOOKUP_UNAVAILABLE] * 3
    assert [v.reason for v in judged.verdicts] == [Reason.LOOKUP_FAILED] * 3
    assert result.error.splitlines()[0] == NO_COUNTED_SOURCE
    assert memory.held_conflicts.get(cid).state is ConflictState.HELD
    assert events.log.await_count == 1 and events.log.await_args.kwargs["data"]["outcome"] == "refused"


# --- the modes ----------------------------------------------------------------------------------------------------


async def test_shadow_settles_whatever_the_judgement_and_the_row_records_it(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        tool = BeliefConflictsTool(agents=s.agents, rule=s.rule("shadow"))
        result = await tool.invoke(_settle(cid, sources=[f"record:{PEER}"]), CTX)
        rows = await s.rows()
        state = s.bones.working_memory.held_conflicts.get(cid).state
    assert result.error is None and result.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."
    assert state is ConflictState.SETTLED
    assert [(r["data"]["mode"], r["data"]["outcome"], r["data"]["judgement"], r["data"]["sources"]) for r in rows] == [
        ("shadow", "settled", "no_counted_source", [[f"record:{PEER}", "record", "notebook"]]),
    ]


async def test_off_settles_nothing_and_reads_no_working_memory() -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("off")).invoke(_settle("abc", kept="own"), CTX)
    assert result.error == SETTLE_OFF and is_caller_input_error(TOOL_ID, result.error)
    assert agents.get.call_count == 0


async def test_keeping_your_own_claim_is_not_judged_reads_no_store_and_judges_a_repeat_once(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        tool = BeliefConflictsTool(agents=s.agents, rule=s.rule("enforce"))
        with (
            patch.object(s.memory, "get_by_ids", wraps=s.memory.get_by_ids) as by_ids,
            patch.object(s.records, "read_entry", wraps=s.records.read_entry) as reads,
            patch.object(s.log, "get_event_chain", wraps=s.log.get_event_chain) as chains,
        ):
            result = await tool.invoke(_settle(cid, kept="own", sources=["episode:x", " episode:x ", "", "  "]), CTX)
        rows = await s.rows()
        settled = s.bones.working_memory.held_conflicts.get(cid)
    assert result.output == f"Settled [{cid}] in favour of your claim; sources recorded with it: 1."
    assert (by_ids.await_count, reads.await_count, chains.await_count) == (0, 0, 0)
    assert (settled.kept.value, settled.settled_source_ids) == ("own", ("episode:x",))
    assert rows[0]["data"]["sources"] == [["episode:x", "episode", "not_judged"]]
    assert rows[0]["detail"] == "settled own not_judged 0/1"


# --- the calling agent (rule n) -----------------------------------------------------------------------------------


async def test_an_agent_settles_only_in_its_own_working_memory(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        (theirs,) = s.reyes.working_memory.held_conflicts.held()
        tool = BeliefConflictsTool(agents=s.agents, rule=s.rule("shadow"))
        across = await tool.invoke(_settle(theirs.conflict_id, kept="own"), CTX)
        stranger = await tool.invoke(_settle(cid, kept="own"), {"agent_id": "ghost-1", "permission": "write"})
        rows = await s.rows()
        states = (s.bones.working_memory.held_conflicts.get(cid).state, s.reyes.working_memory.held_conflicts.get(theirs.conflict_id).state)
    assert theirs.conflict_id != cid  # premise: the id hashes the agent
    assert across.error == NOT_HELD and stranger.error == NO_MEMORY
    assert states == (ConflictState.HELD, ConflictState.HELD) and rows == []


# --- inputs (rule e), refused before any working memory is read --------------------------------------------------

_REFUSED = [
    (_settle("abc", extra=1), UNKNOWN_PARAMETER),
    ({}, INVALID_ACTION),
    (_settle("abc", action="Settle"), INVALID_ACTION),  # AD-1427 S2b2: "hold" is an action now; a case variant is not
    (_settle("abc", action=["settle"]), INVALID_ACTION),
    ({"action": "settle", "kept": "own"}, INVALID_ID),
    (_settle(None), INVALID_ID),
    (_settle("   "), INVALID_ID),
    (_settle(12), INVALID_ID),
    (_settle("x" * 65), INVALID_ID),
    ({"action": "settle", "conflict_id": "abc"}, INVALID_KEPT),
    (_settle("abc", kept="both"), INVALID_KEPT),
    (_settle("abc", kept="OWN"), INVALID_KEPT),
    ({**_settle("abc"), "sources": "record:x"}, INVALID_SOURCES),
    ({**_settle("abc"), "sources": None}, INVALID_SOURCES),
    (_settle("abc", sources=[1]), INVALID_SOURCES),
    (_settle("abc", sources=["x" * 257]), INVALID_SOURCES),
    (_settle("abc", sources=[f"event:{n}" for n in range(17)]), INVALID_SOURCES),
    (_settle("abc", sources=[f"event:{n}" for n in range(64)]), INVALID_SOURCES),
]


@pytest.mark.parametrize(
    ("params", "error"), _REFUSED,
    ids=[
        "extra", "empty", "action-case", "action-list", "no-id", "id-none", "id-blank", "id-int", "id-65", "no-kept",
        "kept-both", "kept-upper", "sources-str", "sources-none", "source-int", "source-257", "17-sources", "64-sources",
    ],
)
async def test_a_bad_input_is_refused_before_any_working_memory_is_read(params: dict[str, Any], error: str) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(params, CTX)
    assert result.error == error and is_caller_input_error(TOOL_ID, error) and agents.get.call_count == 0


@pytest.mark.parametrize(
    ("context", "found", "error"),
    [
        (None, None, NO_AGENT), ({}, None, NO_AGENT), ({"agent_id": ""}, None, NO_AGENT), ({"agent_id": 7}, None, NO_AGENT),
        ({"agent_id": BONES}, None, NO_WRITE), ({"agent_id": BONES, "permission": "read"}, None, NO_WRITE),
        (CTX, SimpleNamespace(working_memory=None), NO_MEMORY),
    ],
    ids=["no-context", "empty-context", "blank-agent", "int-agent", "no-permission", "read-permission", "no-working-memory"],
)
async def test_a_call_without_an_agent_write_access_or_working_memory_changes_nothing(
    context: Any, found: Any, error: str,
) -> None:
    agents = MagicMock()
    agents.get.return_value = found
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(_settle("abc"), context)
    assert result.error == error and is_caller_input_error(TOOL_ID, error) is (error == NO_WRITE)
    assert agents.get.call_count == (1 if error == NO_MEMORY else 0)  # refused before any working memory is read


async def test_settling_needs_write_access_at_the_call_whatever_was_offered(tmp_path: Path) -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _stores(tmp_path) as s:
            cid = s.hold()
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))
            offered = registry.check_permission(
                BONES, TOOL_ID, ToolPermission.WRITE, agent_department="medical", agent_rank="ensign",
            )
            await permissions.issue_grant(BONES, TOOL_ID, ToolPermission.READ, is_restriction=True, reason="after the offer")
            restricted = await registry.check_and_invoke(BONES, TOOL_ID, _settle(cid, kept="own"), agent_department="medical")
            direct = await registry.get_tool(TOOL_ID).invoke(_settle(cid, kept="own"), {"agent_id": BONES})
            state = s.bones.working_memory.held_conflicts.get(cid).state
            rows = await s.rows()
    finally:
        await permissions.stop()
    assert offered  # premise: the executor's WRITE check would have offered it
    assert restricted.error == NO_WRITE and direct.error == NO_WRITE  # the registry's READ default let both through
    assert state is ConflictState.HELD and rows == []


# --- failure ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("sources", [[f"record:{MANUAL}"], []], ids=["settled", "refused"])
async def test_a_row_that_cannot_be_written_leaves_the_outcome_and_says_only_what_holds(
    tmp_path: Path, sources: list[str],
) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        tool = BeliefConflictsTool(agents=s.agents, rule=s.rule("enforce"))
        with patch.object(s.log, "log", AsyncMock(side_effect=TimeoutError("busy"))):
            result = await tool.invoke(_settle(cid, sources=sources), CTX)
        entry = s.bones.working_memory.held_conflicts.get(cid)
    if sources:
        assert result.output.splitlines() == [f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1.", LOG_NOT_WRITTEN]
        assert entry.state is ConflictState.SETTLED
    else:  # a refusal keeps no sources anywhere, so its notice promises none
        assert result.error.splitlines() == [NO_COUNTED_SOURCE, "Sources: none given.", REFUSAL_NOT_LOGGED]
        assert (entry.state, entry.settled_source_ids) == (ConflictState.HELD, ())


async def test_a_judgement_that_raises_leaves_the_conflict_as_it_was() -> None:
    rule = _bare("enforce")
    tool, memory, cid = _alone(rule)
    with patch.object(rule, "judge", AsyncMock(side_effect=RuntimeError("defect"))):
        result = await tool.invoke(_settle(cid, sources=["event:1"]), CTX)
    assert result.error == UNAVAILABLE and memory.held_conflicts.get(cid).state is ConflictState.HELD


# --- the row (rule n, bounds) and persistence (rule j) -------------------------------------------------------------


_WORST = chr(0x1F4A1) + chr(0xE9) + '"' + chr(0x5C) + chr(0x01)  # 4, 2, 2, 2 and 6 bytes in the governed query's JSON
_TOKEN_LIKE = 'token=""' * 12  # the governed query's redaction writes each as token="[REDACTED]": the shown text grows


@pytest.mark.parametrize(
    ("text", "shown"),
    [("x" * 300, 16), (chr(0xE9) * 64, 16), (_WORST * 40, None), (_TOKEN_LIKE, None)],
    ids=["ascii", "two-byte", "worst", "token-like"],
)
async def test_the_row_reaches_the_governed_query_whole_and_carries_no_claim_value_or_topic(
    tmp_path: Path, text: str, shown: int | None,
) -> None:
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        rule = RetractionRule(
            mode="enforce", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
        verdicts = tuple(SourceVerdict(f"record:{n:02d}" + text, SourceKind.RECORD, Reason.NOT_FOUND) for n in range(16))
        assert await rule.record(agent_id=BONES, conflict_id="a" * 64, kept="other", outcome="refused", judgement=Judgement(verdicts))
        now = datetime.now(timezone.utc)
        batch = await log.query_governed(EventLogQuerySpec(  # what event_log_query hands an agent (event_log_query_tool.py:568)
            start_time=now - timedelta(hours=1), end_time=now + timedelta(minutes=1), category=SETTLEMENT_CATEGORY,
            event=SETTLEMENT_EVENT, correlation_id=None, agent_id=None, limit=10, order="oldest_first", aggregate="none"))
    finally:
        await log.stop()
    (row,) = batch.rows
    data = json.loads(json.dumps(row.data))
    assert batch.truncated is False and "_truncated" not in data  # the row's 4,096-byte cut (event_log.py:36) left it whole
    assert (row.event, row.agent_id, row.detail) == (SETTLEMENT_EVENT, BONES, "refused other no_counted_source 0/16")
    assert set(data) == {"conflict_id", "mode", "kept", "outcome", "judgement", "counted", "sources"}
    assert (data["conflict_id"], data["judgement"], data["counted"]) == ("a" * 64, "no_counted_source", 0)
    assert [source[1:] for source in data["sources"]] == [["record", "not_found"]] * 16  # every verdict, always
    given = [verdict.source_id[:MAX_LOGGED_ID_CHARS] for verdict in verdicts]
    texts = [source[0] for source in data["sources"]]
    kept = sum(1 for item in texts if item)
    shown_as = [bounded_json_payload(item)[0] for item in given]  # as the governed query shows a text (redacted)
    assert texts == shown_as[:kept] + [""] * (16 - kept)  # the last texts give way first; the rest as given, cut
    assert kept == shown if shown is not None else 0 < kept < 16


async def test_a_record_reached_through_a_link_is_judged_as_the_file_it_reaches(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        link = s.records.repo_path / "manuals" / "peer-alias.md"
        try:
            link.symlink_to(s.records.repo_path / PEER)
        except (OSError, NotImplementedError):
            pytest.skip("this host cannot create a symbolic link")
        judgement = await s.rule("enforce").judge(BONES, (BONES,), ["record:manuals/peer-alias.md"])
    assert [v.reason for v in judgement.verdicts] == [Reason.NOTEBOOK]


async def test_a_notebook_entry_whose_directory_is_spelled_otherwise_on_disk_reads_notebook(tmp_path: Path) -> None:
    root = tmp_path / "mixed"
    (root / "NoteBooks").mkdir(parents=True)  # the directory's spelling on disk; the store writes "notebooks/..."
    _record(root, MANUAL, "Scotty", "ship")
    cfg = MagicMock()
    cfg.repo_path = str(root)
    cfg.auto_commit = False
    records = RecordsStore(cfg)
    written = await records.write_notebook("Reyes", "warp-core", "coolant flow figures", department="engineering", classification="ship")
    folds = os.path.samestat(os.stat(root / "NoteBooks"), os.stat(root / "notebooks"))  # True where the filesystem folds case
    on_disk = Path(os.path.realpath(root / written)).relative_to(Path(os.path.realpath(root))).parts[0]
    rule = RetractionRule(
        mode="enforce", captain_counts=False, episodic_memory=None, records_store=records,
        reader=lambda _agent: ("Bones", "medical"), event_log=None,
    )
    judgement = await rule.judge(BONES, (BONES,), [f"record:{written}", "record:NoteBooks/Reyes/warp-core.md", f"record:{MANUAL}"])
    assert written == PEER  # premise: the real writer returns the lower-case spelling
    assert on_disk == ("NoteBooks" if folds else "notebooks")  # premise: realpath keeps the spelling on disk
    assert [v.reason for v in judgement.verdicts] == [
        Reason.NOTEBOOK, Reason.NOTEBOOK if folds else Reason.NOT_FOUND, Reason.COUNTED,
    ]


def _refuse_stat_of(monkeypatch: pytest.MonkeyPatch, blocked: Path) -> None:
    """``os.stat`` raises PermissionError for ``blocked`` alone and reads every other path as the real function does."""
    real = os.stat

    def stat(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
        if isinstance(path, (str, os.PathLike)) and Path(path) == blocked:
            raise PermissionError(13, "denied", str(path))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(os, "stat", stat)


async def test_notebook_identity_lookup_failure_reads_lookup_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    async with _stores(tmp_path) as s:
        written = await s.records.write_notebook(
            "Reyes", "coolant-flow", "coolant flow figures", department="engineering", classification="ship",
        )
        root = Path(os.path.realpath(s.records.repo_path))
        rule = s.rule("enforce")
        tool, memory, cid = _alone(rule)
        caplog.set_level(logging.WARNING, logger="probos.cognitive.retraction_rule")
        _refuse_stat_of(monkeypatch, root / "notebooks")
        judgement = await rule.judge(BONES, (BONES,), [f"record:{written}"])
        result = await tool.invoke(_settle(cid, sources=[f"record:{written}"]), CTX)
        monkeypatch.undo()
        rows = await s.rows()
    assert written.startswith("notebooks/")  # premise: the real writer put it under notebooks/
    assert [v.reason for v in judgement.verdicts] == [Reason.LOOKUP_FAILED] and judgement.counted == 0
    assert result.error.splitlines()[0] == NO_COUNTED_SOURCE
    assert memory.held_conflicts.get(cid).state is ConflictState.HELD
    assert [(r["data"]["outcome"], r["data"]["counted"]) for r in rows] == [("refused", 0)]
    warned = [r for r in caplog.records if r.levelno == logging.WARNING and "is a notebook" in r.getMessage()]
    assert len(warned) == 2 and written in warned[0].getMessage()


@pytest.mark.parametrize("blocked", ["manuals", "notebooks"])  # the record's first directory; the notebooks directory
async def test_an_identity_failure_for_an_ordinary_record_reads_lookup_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blocked: str,
) -> None:
    async with _stores(tmp_path) as s:
        root = Path(os.path.realpath(s.records.repo_path))
        _refuse_stat_of(monkeypatch, root / blocked)
        judgement = await s.rule("enforce").judge(BONES, (BONES,), [f"record:{MANUAL}"])
        monkeypatch.undo()
    assert [v.reason for v in judgement.verdicts] == [Reason.LOOKUP_FAILED] and judgement.counted == 0


async def test_absent_notebooks_directory_lets_record_count(tmp_path: Path) -> None:
    root = tmp_path / "plain"
    _record(root, MANUAL, "Scotty", "ship")
    cfg = MagicMock()
    cfg.repo_path = str(root)
    cfg.auto_commit = False
    rule = RetractionRule(
        mode="enforce", captain_counts=False, episodic_memory=None, records_store=RecordsStore(cfg),
        reader=lambda _agent: ("Bones", "medical"), event_log=None,
    )
    judgement = await rule.judge(BONES, (BONES,), [f"record:{MANUAL}"])
    assert not (root / "notebooks").exists()  # premise: the tree has no notebooks directory
    assert [v.reason for v in judgement.verdicts] == [Reason.COUNTED]


async def test_a_settled_entry_keeps_its_side_and_sources_through_the_freeze_and_restore() -> None:
    tool, memory, cid = _alone(_bare("shadow"))
    result = await tool.invoke(_settle(cid, sources=["event:3"]), CTX)
    restored = AgentWorkingMemory.from_dict(memory.to_dict()).held_conflicts.get(cid)
    assert result.output.splitlines()[1] == LOG_NOT_WRITTEN  # no event log in this rule
    assert (restored.state, restored.kept.value, restored.settled_source_ids) == (ConflictState.SETTLED, "other", ("event:3",))


# --- the consumer: the agentic executor's offer, and wiring (rules d, h, k) ----------------------------------------


class _SettleLLM:
    """One settle call adopting the other claim on the manual, then a final answer."""

    def __init__(self, conflict_id: str) -> None:
        self.conflict_id, self.requests = conflict_id, []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments=_settle(self.conflict_id, sources=[f"record:{MANUAL}"]), id="settle-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="settled", tokens_used=1, content_blocks=[TextBlock(text="settled")])


async def _turn(llm: Any, runtime: Any, agent_id: str, department: str) -> Any:
    return await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id=agent_id, instructions="Work the task.", task_text="Settle the held conflict.",
        runtime=runtime, department=department, rank="ensign", max_iterations=3, tier="standard",
    )


async def test_the_executor_offers_the_tool_once_registered_and_hands_its_answer_on(tmp_path: Path) -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _stores(tmp_path) as s:
            cid = s.hold()
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)
            before = _NoToolLLM()
            await _turn(before, runtime, BONES, "medical")
            missing = await registry.check_and_invoke(BONES, TOOL_ID, _settle(cid), agent_department="medical")
            assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))
            llm = _SettleLLM(cid)
            outcome = await _turn(llm, runtime, BONES, "medical")
            outsider = _NoToolLLM()
            await _turn(outsider, runtime, "guest-1", "hospitality")
            state = s.bones.working_memory.held_conflicts.get(cid).state
    finally:
        await permissions.stop()
    assert before.requests[0].tools == []  # not registered (the flag off): not offered
    assert missing.error == f"Tool '{TOOL_ID}' not found"
    offered = {tool["function"]["name"]: tool["function"]["description"] for tool in llm.requests[0].tools}
    assert offered[TOOL_ID].endswith("keeping your own claim needs none.")
    assert f"Settled [{cid}] in favour of the other claim" in llm.requests[1].prompt
    assert outcome.denied_tools == [] and outcome.stopped_reason == "complete" and state is ConflictState.SETTLED
    assert outsider.requests[0].tools == []
    assert TOOL_ID in _GATED_TOOL_IDS and TOOL_ID not in PLAN_MODE_TOOL_IDS
    assert tool_tier(TOOL_ID, reads_confined=True) == TIER_CRITICAL


@pytest.mark.parametrize("armed", [True, False], ids=["armed", "off"])
async def test_the_runtime_registers_the_tool_before_phase_8_only_when_armed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, armed: bool,
) -> None:
    seen: list[bool] = []
    original = finalize_module.finalize_startup

    async def _recording(*, runtime: Any, config: Any) -> Any:
        seen.append(runtime.tool_registry.get(TOOL_ID) is not None)
        return await original(runtime=runtime, config=config)

    monkeypatch.setattr(finalize_module, "finalize_startup", _recording)
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    memory.get_by_ids = AsyncMock(return_value=[])
    config = SystemConfig(belief_revision=BeliefRevisionConfig(open_conflicts_enabled=armed, retraction_rule="enforce"))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        assert seen == [armed]  # at Phase 8's entry, before the proactive loop starts
        registration = rt.tool_registry.get(TOOL_ID)
        assert (registration is not None) is armed
        if armed:
            agent = next(a for a in rt.registry.all() if isinstance(getattr(a, "working_memory", None), AgentWorkingMemory))
            held = agent.working_memory.held_conflicts.hold(agent.id, "warp-core", ConflictClaim("mine"), ConflictClaim("theirs"))
            reads_before = memory.get_by_ids.await_count
            result = await registration.tool.invoke(
                _settle(held.entry.conflict_id, sources=["episode:e1"]), {"agent_id": agent.id, "permission": "write"},
            )
            assert result.error.splitlines()[0] == NO_COUNTED_SOURCE  # enforce, read from the config
            assert memory.get_by_ids.await_count == reads_before + 1  # the runtime's episodic memory
            (row,) = await rt.event_log.query(category=SETTLEMENT_CATEGORY)  # the runtime's event log
            assert row["agent_id"] == agent.id
    finally:
        await rt.stop()


async def test_the_fields_default_off_refuse_other_values_and_registration_refuses_what_it_should() -> None:
    config = BeliefRevisionConfig()
    assert (config.retraction_rule, config.captain_counts_as_source) == ("off", False)
    for value in ("on", "", "Shadow", None, 1):
        with pytest.raises(ValidationError):
            BeliefRevisionConfig(retraction_rule=value)
    with pytest.raises(ValidationError):
        BeliefRevisionConfig(captain_counts_as_source="maybe")
    with pytest.raises(ValueError):
        _bare("on")
    agents, rule = AgentRegistry(), _bare("enforce")
    registry = ToolRegistry()
    assert register_belief_conflicts_tool(registry, enabled=False, agents=agents, rule=rule) is False
    assert register_belief_conflicts_tool(registry, enabled=MagicMock(), agents=agents, rule=rule) is False
    assert register_belief_conflicts_tool(None, enabled=True, agents=agents, rule=rule) is False
    assert register_belief_conflicts_tool(registry, enabled=True, agents=None, rule=rule) is False
    assert register_belief_conflicts_tool(registry, enabled=True, agents=agents, rule=None) is False
    assert registry.get(TOOL_ID) is None
    assert register_belief_conflicts_tool(registry, enabled=True, agents=agents, rule=rule) is True
    assert register_belief_conflicts_tool(registry, enabled=True, agents=agents, rule=rule) is False


@pytest.mark.parametrize("captain", [False, True], ids=["field-false", "field-true"])
@pytest.mark.parametrize("mode", ["off", "shadow", "enforce"])
def test_the_description_states_the_mode_and_costs_at_most_280_tokens(mode: str, captain: bool) -> None:
    text = BeliefConflictsTool(agents=MagicMock(), rule=_bare(mode, captain=captain)).description
    ending = {
        "off": "Settling is not available at present.",
        "shadow": "how each source was judged is recorded with it.",
        "enforce": "keeping your own claim needs none.",
    }[mode]
    assert text.endswith(ending)
    assert ("a direct message or correction labelled as the Captain's counts" in text) is captain
    assert "from the Captain" not in text  # a label, not an authenticated sender (review round 1, finding 5)
    assert len(text) / 4 <= 280  # agent_working_memory.CHARS_PER_TOKEN; AD-1427 S2b2 adds hold and list (273.25 measured)
