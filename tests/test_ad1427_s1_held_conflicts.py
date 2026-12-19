"""AD-1427 S1 (#2075): held belief conflicts in an agent's working memory.

An agent shown a contradicting claim with a source holds both and sees the entry in its next
render. A held entry is restored at any age and a settled one ages out in vessel-active time.
With ``show_held_conflicts`` false (the default), the restore, render and freeze of an old blob
equal the base's output (59093b6a), pinned below as literals measured there.
"""

from __future__ import annotations

import copy
import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import open_conflicts as oc
from probos.cognitive.agent_working_memory import CHARS_PER_TOKEN, AgentWorkingMemory
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.open_conflicts import (
    ClaimSide,
    ConflictClaim,
    ConflictState,
    HeldConflicts,
    HoldOutcome,
    conflict_id,
)
from probos.cognitive.working_memory_store import WorkingMemoryStore
from probos.storage.sqlite_factory import SQLiteConnectionFactory
from probos.substrate.vessel_clock import VesselClock
from probos.types import MemorySource

B0 = 1_800_000_000.0  # a set wall epoch, so every expected value is exact
HOUR = 3600.0
DAY = 86400.0
_LOGGER = "probos.cognitive.open_conflicts"
_DROP = object()

# A blob as the base's AD-573 freeze wrote it: no held_conflicts key.
OLD_BLOB: dict[str, Any] = {
    "recent_actions": [
        {"content": "Posted the duty report", "category": "action", "source_pathway": "proactive",
         "timestamp": B0 - 120.0, "metadata": {}, "knowledge_source": "episodic"},
    ],
    "recent_observations": [
        {"content": "Stale reading", "category": "observation", "source_pathway": "ward_room",
         "timestamp": B0 - 172800.0, "metadata": {}, "knowledge_source": "unknown"},
        {"content": "Warp core output at 97 percent", "category": "observation", "source_pathway": "ward_room",
         "timestamp": B0 - 600.0, "metadata": {}, "knowledge_source": "unknown"},
    ],
    "recent_conversations": [
        {"content": "Asked about the duration figure", "category": "conversation", "source_pathway": "dm",
         "timestamp": B0 - 30.0, "metadata": {"partner": "Ezri"}, "knowledge_source": "unknown"},
    ],
    "recent_events": [],
    "recent_reasoning": [
        {"content": "Two figures disagree", "category": "reasoning", "source_pathway": "proactive",
         "timestamp": B0 - 7200.0, "metadata": {}, "knowledge_source": "unknown"},
    ],
    "active_engagements": {},
    "cognitive_state": {"zone": "green"},
    "conclusions": [
        {"thread_id": "t-1", "conclusion_type": "observation", "summary": "Duration figures differ",
         "timestamp": B0 - 60.0, "relevance_tags": ["duration"], "correlation_id": None},
    ],
    "background_stream_count": 0,
    "named_buffers": {
        "duty": {"name": "duty", "token_budget": 600, "entries": [
            {"content": "Duty: baseline check", "category": "duty", "source_pathway": "proactive",
             "timestamp": B0 - 300.0, "metadata": {}, "knowledge_source": "unknown"},
        ]},
    },
}

# Measured at the base (probe P1 of the contract): render_context() of OLD_BLOB restored at B0.
BASE_RENDER = (
    "--- Working Memory ---\nRecent actions:\n  - (2m ago, proactive) Posted the duty report [episodic]\n\n"
    "Recent reasoning:\n  - (2.0h ago) Two figures disagree\n\n"
    "Recent conversations:\n  - (30s ago) with Ezri: Asked about the duration figure\n\n"
    "Recent observations:\n  - (10m ago) Warp core output at 97 percent\n\n"
    "--- Sibling Thread Conclusions ---\n  - [observation] (1m ago) Duration figures differ [duration]\n"
    "--- End Sibling Conclusions ---\n\nCognitive state: Cognitive zone: green\n\n"
    "Recent events:\n  - Restored from stasis \u2014 working memory reloaded\n--- End Working Memory ---"
)
# Measured at the base: to_dict() of the same memory, sort_keys, the stasis marker's timestamp masked.
BASE_DICT_JSON = (
    '{"active_engagements": {}, "background_stream_count": 0, "cognitive_state": {"zone": "green"}, '
    '"conclusions": [{"conclusion_type": "observation", "correlation_id": null, "relevance_tags": ["duration"], '
    '"summary": "Duration figures differ", "thread_id": "t-1", "timestamp": 1799999940.0}], '
    '"named_buffers": {"duty": {"entries": [{"category": "duty", "content": "Duty: baseline check", '
    '"knowledge_source": "unknown", "metadata": {}, "source_pathway": "proactive", "timestamp": 1799999700.0}], '
    '"name": "duty", "token_budget": 600}, "engagement": {"entries": [], "name": "engagement", "token_budget": 800}, '
    '"ship": {"entries": [], "name": "ship", "token_budget": 800}, '
    '"social": {"entries": [], "name": "social", "token_budget": 800}}, '
    '"recent_actions": [{"category": "action", "content": "Posted the duty report", "knowledge_source": "episodic", '
    '"metadata": {}, "source_pathway": "proactive", "timestamp": 1799999880.0}], '
    '"recent_conversations": [{"category": "conversation", "content": "Asked about the duration figure", '
    '"knowledge_source": "unknown", "metadata": {"partner": "Ezri"}, "source_pathway": "dm", "timestamp": 1799999970.0}], '
    '"recent_events": [{"category": "event", "content": "Restored from stasis \\u2014 working memory reloaded", '
    '"knowledge_source": "unknown", "metadata": {}, "source_pathway": "system", "timestamp": "MARKER"}], '
    '"recent_observations": [{"category": "observation", "content": "Warp core output at 97 percent", '
    '"knowledge_source": "unknown", "metadata": {}, "source_pathway": "ward_room", "timestamp": 1799999400.0}], '
    '"recent_reasoning": [{"category": "reasoning", "content": "Two figures disagree", "knowledge_source": "unknown", '
    '"metadata": {}, "source_pathway": "proactive", "timestamp": 1799992800.0}]}'
)
BASE_KEYS = [
    "recent_actions", "recent_observations", "recent_conversations", "recent_events", "recent_reasoning",
    "active_engagements", "cognitive_state", "conclusions", "background_stream_count", "named_buffers",
]
BASE_FRESH_JSON = (
    '{"active_engagements": {}, "background_stream_count": 0, "cognitive_state": {}, "conclusions": [], '
    '"named_buffers": {"duty": {"entries": [], "name": "duty", "token_budget": 600}, '
    '"engagement": {"entries": [], "name": "engagement", "token_budget": 800}, '
    '"ship": {"entries": [], "name": "ship", "token_budget": 800}, '
    '"social": {"entries": [], "name": "social", "token_budget": 800}}, '
    '"recent_actions": [], "recent_conversations": [], "recent_events": [], "recent_observations": [], '
    '"recent_reasoning": []}'
)


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _pin_time(monkeypatch: pytest.MonkeyPatch, wall: _Wall) -> None:
    stub = SimpleNamespace(time=lambda: wall.t)
    monkeypatch.setattr("probos.cognitive.agent_working_memory.time", stub)
    monkeypatch.setattr("probos.cognitive.open_conflicts.time", stub)


def _own(value: str = "Duration 14 days") -> ConflictClaim:
    return ConflictClaim(value, MemorySource.DIRECT, ("ep-1",))


def _other(value: str = "Duration 9 days") -> ConflictClaim:
    return ConflictClaim(value, MemorySource.SHIP_RECORDS, ("records/ops/log.md",))


def _frozen(wm: AgentWorkingMemory) -> str:
    out = wm.to_dict()
    out["recent_events"][-1]["timestamp"] = "MARKER"
    return json.dumps(out, sort_keys=True)


def _record(cid: str, state: str, *, opened_at: float, settled_at: float | None = None) -> dict[str, Any]:
    return {
        "conflict_id": cid, "topic": "Duration",
        "own": {"value": "14 days", "source_label": "direct", "source_ids": ["ep-1"]},
        "other": {"value": "9 days", "source_label": "secondhand", "source_ids": []},
        "settles_by": "", "opened_at": opened_at, "divergence_key": None, "state": state,
        "settled_at": settled_at, "kept": None if settled_at is None else "other", "settled_source_ids": [],
    }


def _broken(**changes: Any) -> dict[str, Any]:
    raw = _record("bad", "held", opened_at=B0)
    for key, value in changes.items():
        if value is _DROP:
            raw.pop(key)
        else:
            raw[key] = value
    return raw


# --- acceptance line 1 of #2075, through the cognitive cycle's working-memory render -------------------------------

def test_an_agent_shown_a_sourced_contradiction_holds_both_and_sees_the_entry_next_cycle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    wm = AgentWorkingMemory(show_held_conflicts=True)
    result = wm.held_conflicts.hold("agent-1", "Duration", _own(), _other(), settles_by="the stasis log's interval")
    assert result.outcome is HoldOutcome.ADDED and result.entry is not None
    assert result.entry.conflict_id == "38657ca4a176"  # the documented derivation, computed at the base (P1)
    assert wm.held_conflicts.held() == [result.entry]
    assert (result.entry.own.value, result.entry.other.value) == ("Duration 14 days", "Duration 9 days")
    wall.t = B0 + 90.0  # the next cycle
    agent = SimpleNamespace(_working_memory=wm)
    expected = (
        "--- Working Memory ---\n" + oc.HEADER + "\n"
        '  - [38657ca4a176] Duration: yours "Duration 14 days" (direct, 1 src) vs "Duration 9 days" '
        "(ship_records, 1 src); settles by: the stasis log's interval (held 1m)\n--- End Working Memory ---"
    )
    assert CognitiveAgent._sensorium_working_memory(agent, {}) == expected
    assert wm.render_context() == expected
    wall.t = B0 - 30.0  # a wall clock set back shows no negative age
    assert "(held 0s)" in wm.render_context()


# --- the default: every existing caller's output as at the base -----------------------------------------------------

def test_with_the_switch_off_an_old_blob_restores_renders_and_freezes_as_at_the_base(
    monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    _pin_time(monkeypatch, _Wall(B0))
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        wm = AgentWorkingMemory.from_dict(copy.deepcopy(OLD_BLOB), stale_threshold_seconds=DAY)
    assert caplog.text == ""  # no key: nothing to restore and nothing to report
    assert wm.show_held_conflicts is False and len(wm.held_conflicts) == 0
    assert wm.render_context() == BASE_RENDER
    assert wm.render_context(budget=1500) == BASE_RENDER
    assert _frozen(wm) == BASE_DICT_JSON
    held = wm.held_conflicts.hold("agent-1", "Duration", _own(), _other())
    assert held.outcome is HoldOutcome.ADDED and held.entry is not None
    assert wm.render_context() == BASE_RENDER  # off: the entry is kept and not shown
    frozen = json.loads(_frozen(wm))
    assert frozen.pop("held_conflicts") == [held.entry.to_record()]
    assert json.dumps(frozen, sort_keys=True) == BASE_DICT_JSON
    wm.show_held_conflicts = True
    assert oc.HEADER in wm.render_context()


def test_a_fresh_memory_renders_and_freezes_as_at_the_base() -> None:
    wm = AgentWorkingMemory()
    assert wm.show_held_conflicts is False
    assert wm.render_context() == ""
    assert list(wm.to_dict()) == BASE_KEYS
    assert json.dumps(wm.to_dict(), sort_keys=True) == BASE_FRESH_JSON


def test_held_entries_are_not_salience_or_metabolism_entries() -> None:
    wm = AgentWorkingMemory()
    wm.held_conflicts.hold("agent-1", "Duration", _own(), _other())
    assert wm.iter_salience_entries() == []
    assert all(len(buffer) == 0 for buffer in wm.get_buffers().values())


# --- persistence: the freeze, the store and the stasis restore ------------------------------------------------------

async def test_a_held_entry_survives_the_freeze_the_store_and_the_restore_and_a_settled_one_ages_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    wm = AgentWorkingMemory()
    kept = wm.held_conflicts.hold(
        "agent-1", "Duration", _own(), _other(), settles_by="the stasis log", divergence_key="divergence:a,b:duration",
    ).entry
    gone = wm.held_conflicts.hold("agent-1", "Crew count", ConflictClaim("12", "direct", ("ep-7",)), ConflictClaim("11")).entry
    assert kept is not None and gone is not None
    wall.t = B0 + 10.0
    assert wm.held_conflicts.settle(gone.conflict_id, kept=ClaimSide.OWN, source_ids=["ep-7"]) is not None
    store = WorkingMemoryStore(connection_factory=SQLiteConnectionFactory(), db_path=str(tmp_path / "wm.db"))
    await store.start()
    try:
        await store.save_all({"agent-1": wm.to_dict()})
        loaded = await store.load_all()
    finally:
        await store.stop()
    young = AgentWorkingMemory.from_dict(copy.deepcopy(loaded["agent-1"]), stale_threshold_seconds=DAY)
    assert young.held_conflicts.held() == [kept]
    assert young.held_conflicts.get(gone.conflict_id) == wm.held_conflicts.get(gone.conflict_id)
    wall.t = B0 + 3 * DAY  # no clock: wall age
    old = AgentWorkingMemory.from_dict(copy.deepcopy(loaded["agent-1"]), stale_threshold_seconds=DAY)
    assert old.held_conflicts.held() == [kept]
    assert old.held_conflicts.get(gone.conflict_id) is None


async def test_the_restore_keeps_held_entries_at_any_age_and_ages_settled_ones_in_vessel_active_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    stop = B0 - 3 * DAY
    clock = VesselClock(wall_fn=wall)
    interval = await clock.start(previous_shutdown_wall=stop)
    assert interval is not None and (interval.start_wall, interval.end_wall) == (stop, B0)  # premise: one stasis
    try:
        blob = {
            "held_conflicts": [
                _record("h-old", "held", opened_at=B0 - 30 * DAY),
                _record("s-old", "settled", opened_at=B0 - 30 * DAY, settled_at=stop - 2 * DAY),
                _record("s-stasis", "settled", opened_at=stop - HOUR, settled_at=stop - 300.0),
            ],
            "recent_observations": [{"content": "as old as h-old", "timestamp": B0 - 30 * DAY}],
        }
        wm = AgentWorkingMemory.from_dict(blob, stale_threshold_seconds=DAY, clock=clock)
    finally:
        await clock.stop()
    assert [entry.conflict_id for entry in wm.held_conflicts.held()] == ["h-old"]
    assert wm.held_conflicts.get("s-stasis") is not None  # 300 active seconds, though 3 days of wall time
    assert wm.held_conflicts.get("s-old") is None  # two active days
    assert len(wm.get_buffers()["observations"]) == 0  # an entry of h-old's age is pruned


@pytest.mark.parametrize("raw", [
    "not a mapping",
    _broken(state="pending"),
    _broken(state=["held"]),
    _broken(own=_DROP),
    _broken(own={"value": "", "source_label": "direct", "source_ids": []}),
    _broken(own={"value": "14 days", "source_ids": ["ep-1"]}),
    _broken(own={"value": "14 days", "source_label": "direct"}),
    _broken(own={"value": "14 days", "source_label": "direct", "source_ids": {"ep-1": 1}}),
    _broken(topic=None),
    _broken(settles_by=_DROP),
    _broken(divergence_key=_DROP),
    _broken(opened_at="yesterday"),
    _broken(opened_at=True),
    _broken(opened_at=float("nan")),
    _broken(opened_at=10**400),
    _broken(conflict_id=""),
    _broken(conflict_id=7),
    _broken(conflict_id="x" * 65),
    _broken(kept="other"),
    _broken(kept=_DROP),
    _broken(settled_at=_DROP),
    _broken(settled_source_ids=_DROP),
    _broken(settled_source_ids=["ep-9"]),
    _broken(state="settled"),
    _broken(state="settled", settled_at=B0, kept="neither"),
    _broken(state="settled", settled_at=B0, kept="other", settled_source_ids={"ep-9": 1}),
], ids=[
    "not-a-mapping", "unknown-state", "unhashable-state", "no-own", "empty-value", "claim-no-label", "claim-no-ids",
    "claim-ids-mapping", "topic-none", "no-settles-by", "no-divergence-key", "opened-text", "opened-bool", "opened-nan",
    "opened-huge-int", "id-empty", "id-int", "id-long", "held-with-kept", "no-kept", "no-settled-at", "no-settled-ids",
    "held-with-settled-ids", "settled-bare", "kept-unknown", "settled-ids-mapping",
])
def test_the_restore_skips_a_record_it_cannot_read_whole_and_keeps_the_rest(raw: Any, caplog: Any) -> None:
    good = _record("good", "held", opened_at=B0 - 40 * DAY)
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        store = HeldConflicts.from_records([raw, good], settled_max_age_seconds=DAY, age=lambda ts: B0 - ts)
    assert [entry.conflict_id for entry in store.held()] == ["good"]
    assert "1 unreadable, 0 repeated and 0 over-limit" in caplog.text


def test_the_restore_reads_a_non_list_as_nothing_keeps_the_first_of_a_repeated_id_and_stops_at_the_limit(
    caplog: Any,
) -> None:
    def restore(records: object) -> HeldConflicts:
        return HeldConflicts.from_records(records, settled_max_age_seconds=DAY, age=lambda ts: 0.0)

    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        assert len(restore({"a": 1})) == 0
        assert "are a dict, not a list" in caplog.text
        store = restore([_record("a", "held", opened_at=B0), _record("a", "held", opened_at=B0 + 1)])
        entry = store.get("a")
        assert len(store) == 1 and entry is not None and entry.opened_at == B0
        assert "0 unreadable, 1 repeated and 0 over-limit" in caplog.text
        store = restore([_record(f"c{i}", "held", opened_at=B0 + i) for i in range(oc.MAX_ENTRIES + 5)])
        assert len(store) == oc.MAX_ENTRIES == 20
        assert "0 unreadable, 0 repeated and 5 over-limit" in caplog.text


# --- inputs (rule e) ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("change", "message"), [
    ({"agent_id": ""}, "agent_id is empty"),
    ({"agent_id": "   "}, "agent_id is empty"),
    ({"agent_id": None}, "agent_id must be a str"),
    ({"agent_id": 7}, "agent_id must be a str"),
    ({"agent_id": "a" * 257}, "agent_id is longer"),
    ({"topic": ""}, "topic is empty"),
    ({"topic": b"duration"}, "topic must be a str"),
    ({"own": {"value": "14 days"}}, "own and other must be ConflictClaim"),
    ({"settles_by": None}, "settles_by must be a str"),
    ({"divergence_key": 5}, "divergence_key must be a str"),
    ({"divergence_key": "k" * 513}, "divergence_key is longer"),
])
def test_hold_refuses_a_bad_input_and_stores_nothing(change: dict[str, Any], message: str) -> None:
    args: dict[str, Any] = {"agent_id": "agent-1", "topic": "Duration", "own": _own(), "other": _other(),
                            "settles_by": "", "divergence_key": None}
    args.update(change)
    store = HeldConflicts()
    with pytest.raises(ValueError, match=message):
        store.hold(args["agent_id"], args["topic"], args["own"], args["other"],
                   settles_by=args["settles_by"], divergence_key=args["divergence_key"])
    assert len(store) == 0


@pytest.mark.parametrize(("kwargs", "message"), [
    ({"value": ""}, "value is empty"),
    ({"value": "  \n "}, "value is empty"),
    ({"value": None}, "value must be a str"),
    ({"value": "x", "source_label": 3}, "source_label must be a str"),
    ({"value": "x", "source_label": "l" * 33}, "source_label is longer"),
    ({"value": "x", "source_ids": "ep-1"}, "source_ids must be an iterable of str"),
    ({"value": "x", "source_ids": 5}, "source_ids must be an iterable of str"),
    ({"value": "x", "source_ids": ["ep-1", 2]}, "holds a int"),
    ({"value": "x", "source_ids": ["e" * 257]}, "longer than 256"),
    ({"value": "x", "source_ids": [f"ep-{i}" for i in range(17)]}, "more than 16 distinct"),
    ({"value": "x", "source_ids": ["ep-1"] * 1000}, "more than 64 items"),
])
def test_a_claim_refuses_a_bad_value_label_or_source_ids(kwargs: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        ConflictClaim(**kwargs)


def test_text_is_collapsed_and_cut_labels_are_lowered_and_an_empty_label_reads_unknown() -> None:
    claim = ConflictClaim("  14\n\tdays " + "x" * 1000, "  Direct ", [" ep-1 ", "ep-1", "", "ep-2"])
    assert claim.value.startswith("14 days x") and len(claim.value) == oc.MAX_VALUE_CHARS
    assert claim.source_label == "direct"
    assert claim.source_ids == ("ep-1", "ep-2")
    assert ConflictClaim("x", "").source_label == "unknown"
    assert ConflictClaim("x", "rumour").source_label == "rumour"  # kept as given: S1 judges no label
    label = ConflictClaim("x", MemorySource.SECONDHAND).source_label
    assert label == "secondhand" and type(label) is str


# --- identity, outcomes, the limit and settling ---------------------------------------------------------------------

def test_the_id_is_the_documented_hash_and_ignores_claim_order_topic_case_and_repeats() -> None:
    base = conflict_id("agent-1", "Duration", ["ep-1"], ["records/ops/log.md"])
    assert base == "38657ca4a176"
    assert conflict_id("agent-1", "  duration ", ["records/ops/log.md", "ep-1"], ["ep-1"]) == base
    assert conflict_id("agent-2", "Duration", ["ep-1"], ["records/ops/log.md"]) != base
    assert conflict_id("agent-1", "Duration", ["ep-1", "ep-9"], ["records/ops/log.md"]) != base
    assert conflict_id("agent-1", "Duration!", ["ep-1"], ["records/ops/log.md"]) != base


def test_hold_reports_added_unchanged_updated_and_renewed(monkeypatch: pytest.MonkeyPatch) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    store = HeldConflicts()
    first = store.hold("agent-1", "Duration", _own(), _other(), settles_by="the log")
    assert first.outcome is HoldOutcome.ADDED and first.entry is not None
    wall.t = B0 + 5.0
    again = store.hold("agent-1", "duration", _own(), _other(), settles_by="another text")
    assert again.outcome is HoldOutcome.UNCHANGED and again.entry is first.entry
    changed = store.hold("agent-1", "Duration", _own(), _other("Duration 10 days"))
    assert changed.outcome is HoldOutcome.UPDATED and changed.entry is not None
    assert (changed.entry.other.value, changed.entry.opened_at, changed.entry.settles_by) == (
        "Duration 10 days", B0, "the log",
    )
    assert len(store) == 1
    assert store.settle(first.entry.conflict_id, kept="own") is not None
    wall.t = B0 + 50.0
    renewed = store.hold("agent-1", "Duration", _own(), _other())
    assert renewed.outcome is HoldOutcome.RENEWED and renewed.entry is not None
    assert (renewed.entry.state, renewed.entry.opened_at, renewed.entry.kept) == (ConflictState.HELD, B0 + 50.0, None)


def test_at_the_limit_the_entry_settled_longest_ago_makes_room_and_all_held_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    for bad in (0, -1, True, 2.5):
        with pytest.raises(ValueError, match="max_entries"):
            HeldConflicts(max_entries=bad)
    store = HeldConflicts(max_entries=3)
    ids = []
    for i in range(3):
        entry = store.hold("agent-1", f"topic {i}", _own(), _other()).entry
        assert entry is not None
        ids.append(entry.conflict_id)
    full = store.hold("agent-1", "topic 3", _own(), _other())
    assert full.outcome is HoldOutcome.FULL and full.entry is None and len(store) == 3
    wall.t = B0 + 10.0
    store.settle(ids[2], kept="other")
    wall.t = B0 + 20.0
    store.settle(ids[0], kept="own")
    added = store.hold("agent-1", "topic 3", _own(), _other())
    assert added.outcome is HoldOutcome.ADDED and len(store) == 3
    assert store.get(ids[2]) is None and store.get(ids[0]) is not None  # ids[2] was settled first


def test_settle_records_the_side_and_its_sources_and_refuses_an_unknown_side(monkeypatch: pytest.MonkeyPatch) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    wm = AgentWorkingMemory(show_held_conflicts=True)
    entry = wm.held_conflicts.hold("agent-1", "Duration", _own(), _other()).entry
    assert entry is not None
    for bad in ("neither", None, 3, " own"):
        with pytest.raises(ValueError, match="kept must be"):
            wm.held_conflicts.settle(entry.conflict_id, kept=bad)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="source_ids"):
        wm.held_conflicts.settle(entry.conflict_id, kept="other", source_ids="records/ops/log.md")
    assert wm.held_conflicts.held() == [entry]  # nothing changed
    assert wm.held_conflicts.settle("no-such-id", kept="own") is None
    assert wm.held_conflicts.settle(None, kept="own") is None  # type: ignore[arg-type]
    wall.t = B0 + 30.0
    settled = wm.held_conflicts.settle(entry.conflict_id, kept=ClaimSide.OTHER, source_ids=["records/ops/log.md"])
    assert settled is not None
    assert (settled.state, settled.kept, settled.settled_at, settled.settled_source_ids) == (
        ConflictState.SETTLED, ClaimSide.OTHER, B0 + 30.0, ("records/ops/log.md",),
    )
    assert wm.held_conflicts.settle(entry.conflict_id, kept="own") is None  # settled already
    assert wm.held_conflicts.held() == []
    assert oc.HEADER not in wm.render_context()


# --- the render's bound (rules f and g) -----------------------------------------------------------------------------

@pytest.mark.parametrize(("count", "lines"), [(0, 0), (3, 3), (100, 3)])
def test_render_cost_at_zero_three_and_a_hundred_held_entries_stays_within_two_hundred_tokens(
    monkeypatch: pytest.MonkeyPatch, count: int, lines: int,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    calls: list[int] = []
    real = oc._render_line
    monkeypatch.setattr(oc, "_render_line", lambda *args: calls.append(1) or real(*args))
    store = HeldConflicts(max_entries=100)
    long = "W" * 1000
    for i in range(count):
        wall.t = B0 + i
        own = ConflictClaim(f"{i} {long}", "l" * 32, [f"o{i}-{n}" for n in range(16)])
        other = ConflictClaim(long, "m" * 32, [f"t{i}-{n}" for n in range(16)])
        result = store.hold("a" * 256, f"{i} {long}", own, other, settles_by=long, divergence_key="k" * 512)
        assert result.outcome is HoldOutcome.ADDED
    text = store.render(clock=None, now=B0 + 3650 * DAY, format_age=AgentWorkingMemory._format_age)
    assert len(calls) == lines  # one line formatted per shown entry
    if count == 0:
        assert text == ""
        return
    rows = text.split("\n")
    assert rows[0] == oc.HEADER
    assert ["] 0 W" in rows[1], "] 1 W" in rows[2], "] 2 W" in rows[3]] == [True, True, True]  # oldest first
    assert all(len(row) <= oc.MAX_LINE_CHARS for row in rows)
    assert len(text) // CHARS_PER_TOKEN <= 200
    assert (rows[-1] == "  + 97 more held") is (count == 100)


def test_a_restored_long_id_is_cut_with_its_line() -> None:
    records = [_record(f"{i}" + "c" * 63, "held", opened_at=B0 + i) for i in range(4)]
    for raw in records:
        raw["topic"] = raw["settles_by"] = "T" * 200
        raw["own"]["value"] = raw["other"]["value"] = "V" * 300
        raw["own"]["source_label"] = raw["other"]["source_label"] = "L" * 32
    store = HeldConflicts.from_records(records, settled_max_age_seconds=DAY, age=lambda ts: 0.0)
    text = store.render(clock=None, now=B0 + 3650 * DAY, format_age=AgentWorkingMemory._format_age)
    rows = text.split("\n")
    assert len(rows) == 5 and rows[-1] == "  + 1 more held"
    assert all(len(row) <= oc.MAX_LINE_CHARS for row in rows)
    assert len(text) // CHARS_PER_TOKEN <= 200
