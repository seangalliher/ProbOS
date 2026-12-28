"""AD-1329 (#1531): the reducer is pure. Rows have the shape ``tools/executor.py`` writes; traces come from its writer."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from typing import Any

import pytest

from probos.cognitive.run_reducer import (
    EDGE_TYPES,
    GAP_MEANINGS,
    NODE_TYPES,
    RunEvidence,
    RunGraph,
    StoredTrace,
    ToolRow,
    WorkItem,
    reduce_run,
)
from probos.cognitive.swe_harness.agentic_loop import build_tool_trace_payload
from probos.cognitive.swe_harness.tool_call import ToolCallRequest, ToolCallResult

PARENT, CHILD_A, CHILD_B = "a" * 32, "b" * 32, "c" * 32
TASK = {"task": "count the lines", "to": "Child"}
#: These hold for every run: nothing records them.
ALWAYS = {"model_input_unrecorded", "final_inference_unrecorded", "compaction_unrecorded"}


def pair(
    first_row: int, run: str, call_id: str, tool: str, iteration: int, *,
    failed: bool = False, parent: tuple[str, str] | None = None, item: str | None = None,
) -> tuple[ToolRow, ToolRow]:
    """One call's start and end row, as ``make_start_hook`` and ``make_audit_hook`` write them."""
    data: dict[str, Any] = {
        "invocation_id": f"inv-{call_id}", "agent_id": "agent", "tool_id": tool, "thread_id": "thread",
        "work_item_id": item, "run_id": run, "iteration": iteration, "tool_call_id": call_id,
    }
    if parent is not None:
        data["parent_run_id"], data["parent_tool_call_id"] = parent
    return (
        ToolRow(first_row, "tool_started", {**data, "params": {}, "timestamp": 1.0}),
        ToolRow(first_row + 1, "tool_invoked", {
            **data, "duration_ms": 1.5, "timestamp": 2.0, "is_error": failed,
            "error_category": "other" if failed else None,
        }),
    )


def trace_blob(*calls: tuple[str, str, dict[str, Any], str]) -> bytes:
    """A stored trace: ``(call id, tool, arguments, output the model received)`` through the product's writer."""
    requests = [ToolCallRequest(name=tool, arguments=args, id=call_id, timestamp=1.0) for call_id, tool, args, _ in calls]
    results = [ToolCallResult(id=call_id, output=output) for call_id, _, _, output in calls]
    return build_tool_trace_payload(requests, results, output_max_chars=4000, blob_max_bytes=0)[1]


def stored(blob: bytes) -> StoredTrace:
    return StoredTrace(hashlib.sha256(blob).hexdigest(), json.loads(blob))


def delegated(result: str, stopped_reason: str) -> str:
    return str({"delegated": True, "to": "Child", "result": result, "stopped_reason": stopped_reason})


def fixture_blobs() -> tuple[bytes, bytes, bytes]:
    return (
        trace_blob(
            ("c1", "search", {"query": "lines"}, "two hits"), ("c2", "read_file", {"path": "a.txt"}, "one\ntwo"),
            ("d1", "delegate_task", TASK, delegated("", "error")),
            ("d2", "delegate_task", TASK, delegated("2 lines", "complete")),
        ),
        trace_blob(("x1", "read_file", {"path": "a.txt"}, "one")),
        trace_blob(("x2", "read_file", {"path": "a.txt"}, "one\ntwo")),
    )


def fixture_evidence() -> RunEvidence:
    """A parent turn with two tool calls, one child that fails, and the same delegation again."""
    return RunEvidence(
        identity=PARENT,
        rows=(
            *pair(1, PARENT, "c1", "search", 0), *pair(3, PARENT, "c2", "read_file", 0),
            *pair(5, PARENT, "d1", "delegate_task", 1),
            *pair(7, CHILD_A, "x1", "read_file", 0, parent=(PARENT, "d1")),
            *pair(9, PARENT, "d2", "delegate_task", 2),
            *pair(11, CHILD_B, "x2", "read_file", 0, parent=(PARENT, "d2")),
        ),
        traces=tuple(stored(blob) for blob in fixture_blobs()),
    )


def refs() -> list[str]:
    return [hashlib.sha256(blob).hexdigest() for blob in fixture_blobs()]


def gaps(graph: RunGraph) -> set[tuple[str, str]]:
    return {(gap["code"], gap["subject"]) for gap in graph.gaps if gap["code"] not in ALWAYS}


def kinds(graph: RunGraph, kind: str) -> list[dict[str, Any]]:
    return [node for node in graph.nodes if node["type"] == kind]


def edges(graph: RunGraph, kind: str) -> list[tuple[str, str]]:
    return [(edge["source"], edge["target"]) for edge in graph.edges if edge["type"] == kind]


def one_run(entries: list[Any], *rows: ToolRow) -> RunGraph:
    return reduce_run(RunEvidence(identity=PARENT, rows=rows, traces=(StoredTrace("f" * 64, entries),)))


# -- the sample run -----------------------------------------------------------------------------------------------


def test_the_fixture_run_has_exactly_its_nodes() -> None:
    parent_ref, first_ref, second_ref = refs()
    tools = {f"tool:{PARENT}:inv-{call}" for call in ("c1", "c2", "d1", "d2")}
    tools |= {f"tool:{CHILD_A}:inv-x1", f"tool:{CHILD_B}:inv-x2"}
    items = {f"item:{parent_ref}:{index}:{side}" for index in range(4) for side in ("call", "output")}
    items |= {f"item:{ref}:0:{side}" for ref in (first_ref, second_ref) for side in ("call", "output")}
    requests = {f"inference:{PARENT}:{index}" for index in range(3)}
    requests |= {f"inference:{CHILD_A}:0", f"inference:{CHILD_B}:0"}
    delegations = {f"delegation:tool:{PARENT}:inv-d1", f"delegation:tool:{PARENT}:inv-d2"}

    graph = reduce_run(fixture_evidence())

    by_type = {kind: {node["id"] for node in kinds(graph, kind)} for kind in NODE_TYPES}
    assert by_type == {
        "ToolCall": tools, "ConversationItem": items, "InferenceCall": requests, "Delegation": delegations,
        "Compaction": set(),
    }
    assert [node["status"] for node in kinds(graph, "Delegation")] == ["error", "complete"]


def test_the_fixture_run_has_exactly_its_edges() -> None:
    parent_ref = refs()[0]
    first, second = (f"tool:{PARENT}:inv-{call}" for call in ("d1", "d2"))

    graph = reduce_run(fixture_evidence())

    assert {(edge["type"], edge["source"], edge["target"]) for edge in graph.edges} == {
        ("spawn", first, f"delegation:{first}"), ("spawn", second, f"delegation:{second}"),
        ("task", f"delegation:{first}", f"inference:{CHILD_A}:0"),
        ("task", f"delegation:{second}", f"inference:{CHILD_B}:0"),
        ("result", f"delegation:{first}", f"item:{parent_ref}:2:output"),
        ("result", f"delegation:{second}", f"item:{parent_ref}:3:output"),
        ("close", f"delegation:{first}", first), ("close", f"delegation:{second}", second),
        ("retry", f"delegation:{first}", f"delegation:{second}"),
    }
    assert {edge["type"] for edge in graph.edges} == set(EDGE_TYPES)
    assert gaps(graph) == set()


def test_every_node_has_a_raw_reference_to_a_record_that_exists() -> None:
    evidence = fixture_evidence()
    known = {f"events.db/events/{row.row_id}" for row in evidence.rows}
    known |= {f"crew_trace/{trace.ref}/{index}" for trace in evidence.traces for index in range(len(trace.entries))}

    graph = reduce_run(evidence)

    assert all(node["raw"] and set(node["raw"]) <= known for node in graph.nodes)
    call = next(node for node in graph.nodes if node["id"] == f"tool:{PARENT}:inv-c1")
    assert call["raw"] == ["events.db/events/1", "events.db/events/2", f"crew_trace/{refs()[0]}/0"]
    assert call["inference"] == f"inference:{PARENT}:0"


def test_the_same_evidence_gives_the_same_bytes_in_any_order() -> None:
    evidence = fixture_evidence()
    turned = dataclasses.replace(evidence, rows=evidence.rows[::-1], traces=evidence.traces[::-1])

    body = reduce_run(evidence).to_bytes()

    assert reduce_run(evidence).to_bytes() == body
    assert reduce_run(turned).to_bytes() == body
    decoded = json.loads(body)
    assert decoded["schema_version"] == 1 and decoded["run"] == PARENT
    assert [node["id"] for node in decoded["nodes"]] == sorted(node["id"] for node in decoded["nodes"])
    assert set(decoded["gap_meanings"]) == ALWAYS


# -- what the model saw, and what it did not ----------------------------------------------------------------------


@pytest.mark.parametrize("case", ["delivered", "rows-only"])
def test_a_runtime_only_output_never_becomes_an_item(case: str) -> None:
    rows = pair(1, PARENT, "c1", "search", 0)
    if case == "rows-only":
        graph = reduce_run(RunEvidence(identity=PARENT, rows=rows))
        assert kinds(graph, "ConversationItem") == []
        assert gaps(graph) == {("run_without_trace", PARENT)}
        return
    entry = {
        "name": "search", "arguments": {}, "id": "c1", "timestamp": 1.0, "output": "", "is_error": False,
        "output_chars": 90, "output_truncated": True, "source_chars": 12345, "delivery": {"status": "offloaded"},
    }
    graph = one_run([entry], *rows)
    assert [node["role"] for node in kinds(graph, "ConversationItem")] == ["tool_call"]
    assert gaps(graph) == {("output_elided", f"crew_trace/{'f' * 64}/0")}
    [call] = kinds(graph, "ToolCall")
    assert call["status"] == "completed" and call["runtime_output_chars"] == 12345


def test_an_item_is_the_text_the_model_received() -> None:
    graph = one_run(json.loads(trace_blob(("c1", "search", {"q": 1}, "two hits"))), *pair(1, PARENT, "c1", "search", 0))

    output = next(node for node in kinds(graph, "ConversationItem") if node["role"] == "tool_result")

    assert output["sha256"] == hashlib.sha256(b"two hits").hexdigest()
    assert (output["chars"], output["complete"]) == (8, True)


def test_a_crew_summary_is_an_edge_and_not_an_item() -> None:
    execution = {
        "status": "done", "output_summary": "RUNTIME SUMMARY", "finished_at": 3.0, "tool_trace_ref": None,
    }
    graph = reduce_run(RunEvidence(
        identity="session",
        rows=pair(1, CHILD_A, "x1", "read_file", 0, item="kid"),
        items=(WorkItem("session", None, "crew_session"), WorkItem("kid", "session", "task", execution)),
    ))

    session, kid = "delegation:item:session", "delegation:item:kid"
    assert edges(graph, "spawn") == [(session, kid)]
    assert edges(graph, "task") == [(kid, f"inference:{CHILD_A}:0")]
    assert edges(graph, "result") == edges(graph, "close") == [(kid, session)]
    assert kinds(graph, "ConversationItem") == []
    assert b"RUNTIME SUMMARY" not in graph.to_bytes()


@pytest.mark.parametrize(("summary", "expected"), [("", 1), (None, 0), (7, 0)], ids=["empty", "absent", "malformed"])
def test_an_empty_crew_summary_is_a_recorded_result(summary: Any, expected: int) -> None:
    execution = {"status": "done", "output_summary": summary, "finished_at": 3.0}
    graph = reduce_run(RunEvidence(
        identity="session", items=(WorkItem("session"), WorkItem("kid", "session", "task", execution)),
    ))

    assert len(edges(graph, "result")) == expected
    assert edges(graph, "close") == [("delegation:item:kid", "delegation:item:session")]
    assert kinds(graph, "ConversationItem") == []


def test_two_runs_of_one_crew_child_are_not_called_a_retry() -> None:
    graph = reduce_run(RunEvidence(
        identity="session",
        rows=(*pair(1, CHILD_A, "x1", "t", 0, item="kid"), *pair(3, CHILD_B, "x2", "t", 0, item="kid")),
        items=(WorkItem("session"), WorkItem("kid", "session", "task", {"status": "done"})),
    ))

    assert ("run_role_unrecorded", "delegation:item:kid") in gaps(graph)
    assert edges(graph, "retry") == []


# -- retry --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("failed", "second_iteration", "second_args", "expected"), [
    (True, 1, {"q": 1}, 1),
    (False, 1, {"q": 1}, 0),
    (True, 0, {"q": 1}, 0),
    (True, 1, {"q": 2}, 0),
], ids=["failed-then-same", "worked-then-same", "same-iteration", "other-arguments"])
def test_retry_is_a_failed_call_made_again_later(
    failed: bool, second_iteration: int, second_args: dict[str, Any], expected: int,
) -> None:
    entries = json.loads(trace_blob(("c1", "search", {"q": 1}, "no"), ("c2", "search", second_args, "yes")))
    graph = one_run(
        entries, *pair(1, PARENT, "c1", "search", 0, failed=failed), *pair(3, PARENT, "c2", "search", second_iteration),
    )

    assert len(edges(graph, "retry")) == expected


# -- partial evidence ---------------------------------------------------------------------------------------------


def _gap_case(name: str) -> tuple[RunGraph, tuple[str, str]]:
    start, end = pair(1, PARENT, "c1", "search", 0)
    [entry] = json.loads(trace_blob(("c1", "search", {}, "text")))
    raw, node = f"crew_trace/{'f' * 64}/0", f"tool:{PARENT}:inv-c1"
    if name == "no-end":
        return one_run([entry], start), ("completion_missing", node)
    if name == "no-start":
        return one_run([entry], end), ("start_missing", node)
    if name == "no-iteration":
        bare = ToolRow(1, start.event, {**start.data, "iteration": None})
        return one_run([entry], bare, end), ("iteration_unrecorded", node)
    if name == "no-result":
        return one_run([{key: entry[key] for key in ("name", "arguments", "id")}], start, end), ("result_not_recorded", raw)
    if name == "truncated":
        return one_run([{**entry, "output_truncated": True}], start, end), ("output_truncated", raw)
    if name == "ambiguous":
        return one_run([entry, entry], start, end), ("ambiguous_call_id", raw)
    if name == "partial-trace":
        return one_run([entry], start, end, *pair(3, PARENT, "c2", "search", 1)), ("run_without_trace", PARENT)
    if name == "budget":
        spent = ToolRow(3, "tool_record_budget_exhausted", {"run_id": PARENT})
        return one_run([entry], start, end, spent), ("record_budget_exhausted", PARENT)
    if name == "parent-item":
        child = WorkItem("kid", "gone", "task")
        return reduce_run(RunEvidence(identity="kid", items=(child,))), ("parent_item_outside_graph", "delegation:item:kid")
    assert name == "lost-parent"
    rows = pair(1, PARENT, "c1", "search", 0, parent=(CHILD_A, "gone"))
    return one_run([entry], *rows), ("parent_outside_graph", PARENT)


@pytest.mark.parametrize("name", [
    "no-end", "no-start", "no-iteration", "no-result", "truncated", "ambiguous", "partial-trace", "budget", "lost-parent",
    "parent-item",
])
def test_each_gap_is_named_and_the_graph_still_stands(name: str) -> None:
    graph, expected = _gap_case(name)

    assert expected in gaps(graph)
    assert graph.found and all(gap["code"] in GAP_MEANINGS for gap in graph.gaps)
    assert {edge["type"] for edge in graph.edges} == set(), "no edge is guessed from partial evidence"


@pytest.mark.parametrize(("other_calls", "owners_known", "code"), [
    ({"c1"}, True, "trace_ambiguous"),
    ({"c1", "c9"}, True, None),
    (set(), False, "trace_owner_unproven"),
], ids=["whole", "partial", "cut"])
def test_a_trace_claimed_outside_the_graph_is_linked_to_no_run(
    other_calls: set[str], owners_known: bool, code: str | None,
) -> None:
    trace = stored(trace_blob(("c1", "search", {"q": 1}, "two hits")))
    graph = reduce_run(RunEvidence(
        identity=PARENT, rows=pair(1, PARENT, "c1", "search", 0), traces=(trace,),
        claims={PARENT: frozenset({"c1"}), CHILD_A: frozenset(other_calls)}, owners_known=owners_known,
    ))

    owner = PARENT if code is None else None
    assert [node["run"] for node in kinds(graph, "ConversationItem")] == [owner, owner]
    unlinked = {("run_without_trace", PARENT), (str(code), f"crew_trace/{trace.ref}")}
    assert gaps(graph) == (set() if code is None else unlinked)


@pytest.mark.parametrize(("owners_known", "code"), [
    (True, "trace_without_run"), (False, "trace_owner_unproven"),
], ids=["searched", "not-searched"])
def test_a_trace_without_a_claimant_says_whether_all_were_asked(owners_known: bool, code: str) -> None:
    trace = stored(trace_blob(("c1", "search", {"q": 1}, "two hits")))

    graph = reduce_run(RunEvidence(identity=trace.ref, traces=(trace,), owners_known=owners_known))

    assert gaps(graph) == {(code, f"crew_trace/{trace.ref}")}


@pytest.mark.parametrize("entries", [
    [None, 7, "text", []],
    [{}],
    [{"id": ["c1"], "name": 3, "arguments": "x", "output": 5}],
    [{"id": "c1", "name": "search", "arguments": {"n": float("nan")}, "output": "\ud800"}],
    [{"id": "c1", "name": "delegate_task", "arguments": {}, "output": "{'stopped_reason': "}],
    [{"tool_digest": "d", "operation_id": "o", "attempt_id": "a", "is_error": True}],
], ids=["not-objects", "empty", "wrong-types", "odd-values", "cut-outcome", "strict"])
def test_malformed_entries_reduce_to_gaps(entries: list[Any]) -> None:
    rows = (ToolRow(1, "tool_started", {}), ToolRow(2, "tool_invoked", {"run_id": 5}), *pair(3, PARENT, "c1", "search", 0))

    graph = one_run(entries, *rows)

    assert ("record_unreadable", "events.db/events/1") in gaps(graph)
    assert ("record_unreadable", "events.db/events/2") in gaps(graph)
    assert json.loads(graph.to_bytes())["run"] == PARENT


def test_no_evidence_is_a_graph_with_one_gap() -> None:
    graph = reduce_run(RunEvidence(identity="nothing"))

    assert not graph.found
    assert [dict(gap) for gap in graph.gaps] == [{"code": "no_evidence", "subject": "nothing"}]


def test_a_run_of_thousands_of_rows_is_reduced_whole() -> None:
    count = 2500
    rows = [row for index in range(count) for row in pair(2 * index + 1, PARENT, f"c{index}", "search", index)]
    entries = json.loads(trace_blob(*((f"c{index}", "search", {"n": index}, "ok") for index in range(count))))

    graph = one_run(entries, *rows)

    assert len(graph.nodes) == 4 * count
    assert gaps(graph) == set()
