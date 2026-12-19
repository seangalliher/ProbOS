"""AD-1427 S4 (#2075): the support reader. A settlement row that adopts the other claim records, for each counted
source, whether its text holds every figure of that claim. The conditions are stated once, in the module docstring of
``probos.cognitive.retraction_rule`` ("The support reader")."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
import yaml

import probos.cognitive.retraction_rule as retraction_rule
from probos.cognitive.open_conflicts import ConflictState
from probos.cognitive.retraction_rule import (
    MAX_LOGGED_ID_CHARS,
    MAX_READ_CHARS,
    SETTLEMENT_CATEGORY,
    SETTLEMENT_EVENT,
    Judgement,
    Reason,
    RetractionRule,
    SourceKind,
    SourceVerdict,
    Support,
    figures,
    support,
)
from probos.protocols import EventLogQuerySpec
from probos.substrate.event_log import EventLog, bounded_json_payload
from probos.tools.belief_conflicts_tool import TOOL_ID, BeliefConflictsTool, register_belief_conflicts_tool
from probos.tools.registry import ToolRegistry
from probos.types import AnchorFrame, Episode
from tests.test_ad1427_s2b1_settle_and_retraction_rule import (
    BONES,
    BONES_UUID,
    CTX,
    MANUAL,
    PEER,
    _TOKEN_LIKE,
    _WORST,
    _bare,
    _stores,
)
from tests.test_ad1427_s2b2_hold_and_list_actions import _hold

FLOW = "manuals/flow-38.md"
LONG = "manuals/long-log.md"
SECRET = "SECRET-TEXT-1427"
BASE_KEYS = {"conflict_id", "mode", "kept", "outcome", "judgement", "counted", "sources"}
DUTY = {"channel": "duty_report", "trigger_type": "duty_cycle"}
FIGURE_EPISODE = Episode(
    id="ep-figure", timestamp=1_000.0, user_input="flow read at the panel", reflection="38 litres a minute",
    agent_ids=[BONES_UUID], source="direct", anchors=AnchorFrame(**DUTY),
)
TOLD_EPISODE = Episode(
    id="ep-told", timestamp=1_000.0, user_input="told 38 litres a minute", reflection="",
    agent_ids=[BONES_UUID], source="secondhand", anchors=AnchorFrame(**DUTY),
)


def _note(root: Path, path: str, body: str) -> None:
    """A ship record by Scotty that Bones may read (as S2b1's ``_record``), with ``body`` as its content."""
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    front = {"author": "Scotty", "classification": "ship", "status": "draft", "department": "engineering"}
    target.write_text(f"---\n{yaml.dump(front, sort_keys=False)}---\n\n{body}", encoding="utf-8")


def _logged_rule(log: EventLog, mode: str = "shadow") -> RetractionRule:
    return RetractionRule(mode=mode, captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log)


# --- T1, T2: figures and support (rule e) -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", set()),
        ("38 litres a minute", {"38"}),
        ("3.5 hours", {"3.5"}),
        ("3.50 hours", {"3.50"}),
        ("1,234 metres", {"1", "234"}),
        ("flow 112", {"112"}),
        ("v2.0.1", {"2.0", "1"}),
        ("2026-11-28", {"2026", "11", "28"}),
        ("-5 degrees", {"5"}),
        ("3. then .5", {"3", "5"}),
        ("\U00000663\U00000668 and \U0000FF13\U0000FF18", set()),
        ("\ud800 7", {"7"}),
        ("9" * 20_000, {"9" * 20_000}),
    ],
    ids=["empty", "integer", "decimal", "decimal-as-written", "separator", "no-inner-match", "version", "date",
         "sign", "lone-points", "non-ascii-digits", "lone-surrogate", "long-run"],
)
def test_figures_are_runs_of_ascii_digits_read_as_written(text: str, expected: set[str]) -> None:
    assert figures(text) == frozenset(expected)


@pytest.mark.parametrize("value", [None, 38, b"38", ["38"]], ids=["none", "int", "bytes", "list"])
def test_a_value_that_is_not_text_has_no_figure(value: Any) -> None:
    assert figures(value) == frozenset()
    assert support(value, "38") is Support.NO_FIGURE
    assert support("38", value) is Support.LACKS


@pytest.mark.parametrize(
    ("claim", "text", "expected"),
    [
        ("38 litres a minute", "flow 38 litres", Support.CONTAINS),
        ("38 litres a minute", "flow 138 litres", Support.LACKS),
        ("38 litres a minute", "flow 3.8 litres", Support.LACKS),
        ("3.5 hours", "3.50 hours", Support.LACKS),
        ("12 then 7", "7, and later 12", Support.CONTAINS),
        ("12 then 7", "12 alone", Support.LACKS),
        ("38", "", Support.LACKS),
        ("no figure here", "38", Support.NO_FIGURE),
        ("", "38", Support.NO_FIGURE),
        ("38 and 38", "38", Support.CONTAINS),
    ],
    ids=["contains", "inside-a-longer-run", "split-by-a-point", "as-written", "every-figure", "one-of-two",
         "empty-text", "no-figure", "empty-claim", "repeated"],
)
def test_support_needs_every_figure_of_the_claim_in_the_text(claim: str, text: str, expected: Support) -> None:
    assert support(claim, text) is expected


# --- T3: the text each verdict carries, on real stores (rule h) ----------------------------------------------------


async def test_judge_gives_each_counted_source_its_text_and_every_other_source_none(tmp_path: Path) -> None:
    async with _stores(tmp_path, episodes=(FIGURE_EPISODE, TOLD_EPISODE)) as s:
        root = tmp_path / "records"
        _note(root, FLOW, "measured flow: 38 litres a minute")
        _note(root, LONG, "7 " * 40_000)
        row_id = await s.log.log("engineering", "flow_reading", BONES, detail="flow reading", data={"litres_a_minute": 38})
        rule = s.rule("shadow")
        assert await rule.record_hold(agent_id=BONES, conflict_id="c" * 12, outcome="added", own_sources=0, other_sources=0)
        (hold_row,) = await s.rows()
        judgement = await rule.judge(BONES, (BONES, BONES_UUID), [
            f"record:{FLOW}", f"record:{PEER}", "episode:ep-figure", "episode:ep-told", f"event:{row_id}",
            f"event:{hold_row['id']}", "record:missing.md", f"record:{LONG}", "unclassified text",
        ])
    reasons = [verdict.reason for verdict in judgement.verdicts]
    texts = [verdict.text for verdict in judgement.verdicts]
    assert reasons == [  # premise: each source reads as S2b1 judges it
        Reason.COUNTED, Reason.NOTEBOOK, Reason.COUNTED, Reason.SECONDHAND, Reason.COUNTED, Reason.SETTLEMENT_ROW,
        Reason.NOT_FOUND, Reason.COUNTED, Reason.UNCLASSIFIED,
    ]
    assert texts[0].endswith("measured flow: 38 litres a minute")
    assert texts[2] == "flow read at the panel\n38 litres a minute"
    assert texts[4] == 'flow reading\n{"litres_a_minute": 38}'
    assert len(texts[7]) == MAX_READ_CHARS and set(texts[7].split()) == {"7"}  # the cut ends on a space: no run dropped
    assert [texts[n] for n in (1, 3, 5, 6, 8)] == [""] * 5


def test_a_verdict_text_takes_no_part_in_equality_or_repr() -> None:
    with_text = SourceVerdict("record:a.md", SourceKind.RECORD, Reason.COUNTED, SECRET)
    assert with_text == SourceVerdict("record:a.md", SourceKind.RECORD, Reason.COUNTED)
    assert SECRET not in repr(with_text) and SECRET not in repr(Judgement((with_text,)))


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        ({"detail": "flow 38", "data": None}, "flow 38"),
        ({"detail": None, "data": {"b": 2, "a": "\U0001F4A1"}}, '{"a": "\U0001F4A1", "b": 2}'),
        ({"detail": 38, "data": "38 as text"}, '"38 as text"'),
        ({"detail": "x", "data": {1: "a", "b": 2}}, "x"),
        ({}, ""),
        ({"detail": "x" * (MAX_READ_CHARS + 10)}, "x" * MAX_READ_CHARS),
    ],
    ids=["detail-only", "data-sorted", "non-str-detail", "unsortable-data", "empty", "long"],
)
def test_an_event_row_text_is_its_detail_and_data_as_json_within_the_bound(row: dict[Any, Any], expected: str) -> None:
    assert retraction_rule._event_text(row) == expected


@pytest.mark.parametrize(
    ("episode", "expected"),
    [
        (SimpleNamespace(user_input="a", reflection="b"), "a\nb"),
        (SimpleNamespace(user_input="a", reflection=None), "a"),
        (SimpleNamespace(user_input=None, reflection=38), ""),
        (SimpleNamespace(), ""),
        (SimpleNamespace(user_input="\ud800", reflection=""), "\ud800\n"),
        (SimpleNamespace(user_input="y" * (MAX_READ_CHARS + 1), reflection="38"), "y" * MAX_READ_CHARS),
    ],
    ids=["both", "no-reflection", "non-str", "no-fields", "lone-surrogate", "long"],
)
def test_an_episode_text_is_its_input_and_reflection_within_the_bound(episode: Any, expected: str) -> None:
    assert retraction_rule._episode_text(episode) == expected


N = MAX_READ_CHARS


@pytest.mark.parametrize(
    ("parts", "expected"),
    [
        (("",), ""),
        ((None, 38, b"7"), ""),
        (("a" * (N - 2) + "38",), "a" * (N - 2) + "38"),
        (("a" * (N - 2) + "380",), "a" * (N - 2)),
        (("a" * (N - 2) + "3.", "50"), "a" * (N - 2)),
        (("a" * (N - 1) + ".5",), "a" * (N - 1)),
        (("9" * (N + 1),), ""),
        (("a" * (N - 3) + "38 end",), "a" * (N - 3) + "38 "),
        (("x" * N, "38"), "x" * N),
    ],
    ids=["empty", "not-text", "at-the-bound", "cut-in-a-run", "cut-after-a-point", "point-at-the-cut", "all-digits",
         "figure-before-the-cut", "figure-past-the-cut"],
)
def test_a_cut_text_drops_the_run_of_digits_and_points_it_ends_in(parts: tuple[Any, ...], expected: str) -> None:
    assert retraction_rule._joined(*parts) == expected


# (case, the whole text, the claim, the support read). The as-built cut, which kept the run, read "contains" in the
# four cases marked *: it kept 3.5 of 3.50, 3 of 3.50, 123 of a 20-digit run, and 38 that ends exactly at the cut.
CUTS = [
    ("well-inside", "flow 38 " + "a" * N, "38", "contains"),
    ("past-the-cut", "a" * N + " 38 end", "38", "lacks"),  # the stated limit: a figure past the cut is absent
    ("one-short", "a" * (N - 3) + "3.50 end", "3.5", "lacks"),  # * the whole text says 3.50
    ("after-the-point", "a" * (N - 2) + "3.50 end", "3", "lacks"),  # * the whole text says 3.50
    ("inside-a-run", "a" * (N - 3) + "12345678901234567890 end", "123", "lacks"),  # * the whole text has no 123
    ("ends-at-the-cut", "a" * (N - 2) + "38 end", "38", "lacks"),  # * the stated loss: a complete figure in the run
]


@pytest.mark.parametrize("mode", ["shadow", "enforce"])
async def test_a_figure_the_read_bound_reaches_is_not_read_as_a_shorter_figure(tmp_path: Path, mode: str) -> None:
    episodes = tuple(
        Episode(
            id=f"ep-cut-{n}", timestamp=1_000.0, user_input=whole, reflection=None, agent_ids=[BONES_UUID],
            source="direct", anchors=AnchorFrame(**DUTY),
        )
        for n, (_, whole, _, _) in enumerate(CUTS)
    )
    async with _stores(tmp_path, episodes=episodes) as s:
        rule = s.rule(mode)
        for n, (_, whole, claim, _) in enumerate(CUTS):
            _note(tmp_path / "records", f"manuals/cut-{n}.md", whole)
            row_id = await s.log.log("engineering", "flow_reading", BONES, detail=whole)
            judgement = await rule.judge(
                BONES, (BONES, BONES_UUID), [f"episode:ep-cut-{n}", f"record:manuals/cut-{n}.md", f"event:{row_id}"],
            )
            assert [verdict.reason for verdict in judgement.verdicts] == [Reason.COUNTED] * 3  # premise
            for verdict in judgement.verdicts:  # premise: each store hands back the whole text, then the cut applies
                assert type(verdict.text) is str and whole.startswith(verdict.text) and len(verdict.text) > N - 4
            assert await rule.record(
                agent_id=BONES, conflict_id=f"cut-{n}", kept="other", outcome="settled", judgement=judgement,
                claim=claim,
            )
        rows = [item for item in await s.rows() if item["event"] == SETTLEMENT_EVENT]
    assert [row["data"]["conflict_id"] for row in rows] == [f"cut-{n}" for n in range(len(CUTS))]
    assert {case: row["data"]["support"] for (case, *_), row in zip(CUTS, rows, strict=True)} == {
        case: [expected] * 3 for case, _, _, expected in CUTS
    }
    assert [row["data"]["mode"] for row in rows] == [mode] * len(CUTS)


# --- T4, T5: through the registered tool on real stores (rules h, k) ------------------------------------------------


@pytest.mark.parametrize("mode", ["shadow", "enforce"])
async def test_a_settlement_adopting_the_other_claim_records_the_support_of_each_source(tmp_path: Path, mode: str) -> None:
    async with _stores(tmp_path, episodes=(FIGURE_EPISODE,)) as s:
        _note(tmp_path / "records", FLOW, "measured flow: 38 litres a minute")
        row_id = await s.log.log("engineering", "flow_reading", BONES, detail="flow reading", data={"litres_a_minute": 38})
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule(mode))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=[f"record:{FLOW}"]))  # own "42 litres a minute", other "38 litres a minute"
        cid = held.metadata["conflict_id"]
        cited = [f"record:{FLOW}", f"record:{MANUAL}", f"record:{PEER}", f"event:{row_id}", "episode:ep-figure"]
        settled = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": cited})
        (row,) = [item for item in await s.rows() if item["event"] == SETTLEMENT_EVENT]
        entry = s.bones.working_memory.held_conflicts.get(cid)
    assert settled.error is None
    assert settled.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 5."  # as before
    assert [source[2] for source in row["data"]["sources"]] == ["counted", "counted", "notebook", "counted", "counted"]
    assert row["data"]["support"] == ["contains", "lacks", "not_read", "contains", "contains"]
    assert row["detail"] == "settled other counted 4/5" and set(row["data"]) == BASE_KEYS | {"support"}
    assert entry.state is ConflictState.SETTLED


async def test_no_support_is_recorded_when_nothing_counts_or_the_agent_keeps_its_claim(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        _note(tmp_path / "records", FLOW, "measured flow: 38 litres a minute")
        divergence = s.hold()  # S2a's entry; its other claim, "notebook entry of Reyes", holds no figure
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        first = (await call(_hold(topic="coolant flow"))).metadata["conflict_id"]
        second = (await call(_hold(topic="coolant pressure"))).metadata["conflict_id"]
        refused = await call({"action": "settle", "conflict_id": first, "kept": "other", "sources": [f"record:{PEER}"]})
        kept_own = await call({"action": "settle", "conflict_id": first, "kept": "own", "sources": [f"record:{FLOW}"]})
        on_divergence = await call(
            {"action": "settle", "conflict_id": divergence, "kept": "other", "sources": [f"record:{FLOW}"]},
        )
        shadow = BeliefConflictsTool(agents=s.agents, rule=s.rule("shadow"))
        unsourced = await shadow.invoke({"action": "settle", "conflict_id": second, "kept": "other", "sources": []}, CTX)
        rows = [item for item in await s.rows() if item["event"] == SETTLEMENT_EVENT]
    assert refused.error is not None and kept_own.error is None and on_divergence.error is None and unsourced.error is None
    assert [(r["data"]["mode"], r["data"]["outcome"], r["data"]["kept"]) for r in rows] == [
        ("enforce", "refused", "other"), ("enforce", "settled", "own"), ("enforce", "settled", "other"),
        ("shadow", "settled", "other"),
    ]
    assert [set(rows[n]["data"]) for n in (0, 1, 3)] == [BASE_KEYS] * 3
    assert rows[2]["data"]["support"] == ["no_figure"]


# --- T6 to T9: the row (rules e, f, g, o) and failure --------------------------------------------------------------


@pytest.mark.parametrize(
    ("kept", "judged", "claim", "expected"),
    [
        ("other", True, "38 litres", ["contains"]),
        ("other", True, "", ["no_figure"]),
        ("other", True, None, None),
        ("other", True, 38, None),
        ("other", True, b"38", None),
        ("own", True, "38 litres", None),
        ("other", False, "38 litres", None),
    ],
    ids=["text", "empty", "none", "int", "bytes", "own", "not-judged"],
)
async def test_the_row_reads_support_only_for_the_other_claim_given_as_text(
    tmp_path: Path, kept: str, judged: bool, claim: Any, expected: list[str] | None,
) -> None:
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        verdict = SourceVerdict("record:a.md", SourceKind.RECORD, Reason.COUNTED, "flow 38")
        assert await _logged_rule(log).record(
            agent_id=BONES, conflict_id="c" * 12, kept=kept, outcome="settled",
            judgement=Judgement((verdict,), judged=judged), claim=claim,
        )
        (row,) = await log.query(category=SETTLEMENT_CATEGORY)
    finally:
        await log.stop()
    assert row["data"].get("support") == expected


@pytest.mark.parametrize(
    ("text", "shown"), [("x" * 300, 16), (_WORST * 40, 10), (_TOKEN_LIKE, 13)], ids=["ascii", "worst", "token-like"],
)
async def test_a_row_with_support_reaches_the_governed_query_whole_and_carries_no_source_text(
    tmp_path: Path, text: str, shown: int,
) -> None:
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        verdicts = tuple(
            SourceVerdict(f"record:{n:02d}" + text, SourceKind.RECORD, Reason.COUNTED, f"{SECRET} flow 38")
            for n in range(16)
        )
        assert await _logged_rule(log).record(
            agent_id=BONES, conflict_id="a" * 64, kept="other", outcome="settled", judgement=Judgement(verdicts),
            claim="38 litres a minute",
        )
        now = datetime.now(timezone.utc)
        batch = await log.query_governed(EventLogQuerySpec(  # what event_log_query hands an agent
            start_time=now - timedelta(hours=1), end_time=now + timedelta(minutes=1), category=SETTLEMENT_CATEGORY,
            event=SETTLEMENT_EVENT, correlation_id=None, agent_id=None, limit=10, order="oldest_first", aggregate="none"))
    finally:
        await log.stop()
    (row,) = batch.rows
    data = json.loads(json.dumps(row.data))
    assert batch.truncated is False and "_truncated" not in data
    assert set(data) == BASE_KEYS | {"support"} and data["support"] == ["contains"] * 16
    assert [source[1:] for source in data["sources"]] == [["record", "counted"]] * 16
    assert SECRET not in json.dumps(data) and SECRET not in row.detail
    given = [verdict.source_id[:MAX_LOGGED_ID_CHARS] for verdict in verdicts]
    texts = [source[0] for source in data["sources"]]
    kept = sum(1 for item in texts if item)
    assert texts == [bounded_json_payload(item)[0] for item in given][:kept] + [""] * (16 - kept)
    assert kept == shown  # measured (section 18, R4): the key costs token-like one shown text, 14 without it


async def test_sixteen_counted_sources_at_the_read_bound_each_get_their_support(tmp_path: Path) -> None:
    claim = " ".join(str(n) for n in range(80))
    every = ((claim + " ") * 400)[:MAX_READ_CHARS]
    short_of_one = ((" ".join(str(n) for n in range(79)) + " ") * 400)[:MAX_READ_CHARS]
    texts = [every] * 15 + [short_of_one]
    assert all(len(item) == MAX_READ_CHARS for item in texts)  # premise
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        verdicts = tuple(
            SourceVerdict(f"record:{n:02d}.md", SourceKind.RECORD, Reason.COUNTED, item) for n, item in enumerate(texts)
        )
        assert await _logged_rule(log, "enforce").record(
            agent_id=BONES, conflict_id="b" * 12, kept="other", outcome="settled", judgement=Judgement(verdicts),
            claim=claim,
        )
        (row,) = await log.query(category=SETTLEMENT_CATEGORY)
    finally:
        await log.stop()
    assert row["data"]["support"] == ["contains"] * 15 + ["lacks"]


async def test_a_support_reader_that_raises_leaves_the_row_written_without_support(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    def broken(claim: Any, text: Any) -> Support:
        raise RuntimeError(f"{SECRET} {text}")  # an exception that carries source text

    monkeypatch.setattr(retraction_rule, "support", broken)
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        verdict = SourceVerdict("record:a.md", SourceKind.RECORD, Reason.COUNTED, "flow 38")
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.retraction_rule"):
            written = await _logged_rule(log).record(
                agent_id=BONES, conflict_id="d" * 12, kept="other", outcome="settled",
                judgement=Judgement((verdict,)), claim="38",
            )
        (row,) = await log.query(category=SETTLEMENT_CATEGORY)
    finally:
        await log.stop()
    assert written is True and set(row["data"]) == BASE_KEYS and row["data"]["judgement"] == "counted"
    (warned,) = [record for record in caplog.records if "support" in record.getMessage()]
    shown = logging.Formatter().format(warned)  # the message with any traceback the record carries
    assert warned.exc_info is None and warned.stack_info is None and "RuntimeError" in shown
    assert SECRET not in shown and "flow 38" not in shown


@pytest.mark.parametrize("mode", ["shadow", "enforce"])
@pytest.mark.parametrize(
    ("broken", "kind", "at"),
    [("_record_text", "record", 0), ("_event_text", "event", 1), ("_episode_text", "episode", 2)],
    ids=["record", "event", "episode"],
)
async def test_a_text_that_cannot_be_prepared_reads_not_read_and_changes_nothing_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, broken: str, kind: str, at: int, mode: str,
) -> None:
    def raising(value: Any) -> str:
        raise RuntimeError(f"{SECRET} 38")  # an exception that carries source text

    async with _stores(tmp_path, episodes=(FIGURE_EPISODE,)) as s:
        _note(tmp_path / "records", FLOW, "measured flow: 38 litres a minute")
        row_id = await s.log.log("engineering", "flow_reading", BONES, detail="flow reading", data={"litres_a_minute": 38})
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule(mode))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        cid = (await call(_hold(other_sources=[f"record:{FLOW}"]))).metadata["conflict_id"]
        monkeypatch.setattr(retraction_rule, broken, raising)
        cited = [f"record:{FLOW}", f"event:{row_id}", "episode:ep-figure"]
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.retraction_rule"):
            settled = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": cited})
        (row,) = [item for item in await s.rows() if item["event"] == SETTLEMENT_EVENT]
        entry = s.bones.working_memory.held_conflicts.get(cid)
    expected = ["contains"] * 3
    expected[at] = "not_read"
    assert settled.error is None  # as the base: its judge prepared no text
    assert settled.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 3."
    assert {key: settled.metadata[key] for key in ("conflict_id", "kept", "sources")} == {
        "conflict_id": cid, "kept": "other", "sources": 3,
    }
    assert entry.state is ConflictState.SETTLED
    assert row["detail"] == "settled other counted 3/3" and row["data"]["judgement"] == "counted"
    assert [source[2] for source in row["data"]["sources"]] == ["counted"] * 3
    assert row["data"]["support"] == expected  # the other sources keep their reading
    (warned,) = [record for record in caplog.records if record.name == "probos.cognitive.retraction_rule"]
    shown = logging.Formatter().format(warned)
    assert f"counted {kind} source (RuntimeError)" in shown and warned.exc_info is None and warned.stack_info is None
    assert SECRET not in shown


# --- T10: the surface an LLM agent reads ---------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["off", "shadow", "enforce"])
@pytest.mark.parametrize("captain", [False, True])
def test_the_description_says_support_is_not_judged_within_its_pin(mode: str, captain: bool) -> None:
    text = BeliefConflictsTool(agents=MagicMock(), rule=_bare(mode, captain=captain)).description
    assert "whether a source supports the claim is not judged." in text and "is not checked" not in text
    assert len(text) / 4 <= 280
