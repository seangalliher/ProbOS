"""AD-1329 (#1531): reduce the evidence one run left behind to one graph.

Pure: no I/O, no clock, no logging. The same evidence gives the same bytes. ``run_evidence`` reads the stores. What the
evidence does not show becomes a gap, never a guessed edge and never an exception.

A ``ConversationItem`` comes only from what the model sent (a call's name and arguments) or received (the output the
trace kept). A length, a delivery record or a lifecycle row is a runtime fact and never one.
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

SCHEMA_VERSION = 1
#: ``Compaction`` is declared and never produced: nothing records one (gap ``compaction_unrecorded``).
NODE_TYPES = ("Compaction", "ConversationItem", "Delegation", "InferenceCall", "ToolCall")
EDGE_TYPES = ("close", "result", "retry", "spawn", "task")

STARTED = "tool_started"
FINISHED = "tool_invoked"
BUDGET_SPENT = "tool_record_budget_exhausted"
DELEGATE_TOOL = "delegate_task"
#: AD-1333: a script's own tool calls are a run whose parent is this tool's call. No model asked for them.
SCRIPT_TOOL = "run_python"
#: The most characters of a delegation's output that are parsed for its outcome.
_OUTCOME_MAX_CHARS = 65_536

GAP_MEANINGS: dict[str, str] = {
    "ambiguous_call_id": "the provider's call id occurs more than once in this run, so entry and row are not joined",
    "child_execution_unrecorded": "the crew child has no execution record",
    "child_run_unrecorded": "no tool row names this delegation: it did not start, called no tool, or is older than AD-1329",
    "compaction_unrecorded": "nothing records whether the conversation was compacted",
    "completion_missing": "the call started and no end was recorded",
    "delegation_outcome_unreadable": "the recorded output does not state how the child stopped",
    "final_inference_unrecorded": "the model request that ended the run called no tool, so no row names it",
    "iteration_unrecorded": "the row does not say which model request made the call",
    "limit_reached": "more evidence exists than one reduction reads",
    "model_input_unrecorded": "system prompt, messages, memories, tool schemas and evidence frames the model saw are not stored",
    "no_evidence": "no record was found for this id",
    "output_elided": "the output the model received is not in the trace",
    "output_truncated": "the trace holds only the start and end of the output",
    "parent_item_outside_graph": "the work item's recorded parent is not in this graph: the store no longer holds it, "
    "or the lookup did not read it",
    "parent_outside_graph": "the run names a parent call that is not in this graph",
    "record_budget_exhausted": "the run spent its budget of tool rows; later calls have none",
    "record_unreadable": "the row has no usable run or invocation id, or is not valid JSON",
    "result_not_recorded": "the trace has the call and no output for it",
    "run_role_unrecorded": "several runs belong to this crew child, and no record says which were work, repair or verification",
    "run_without_trace": "no stored trace is linked to this run",
    "start_missing": "the call's end is recorded and its start is not",
    "store_unavailable": "the store is missing or could not be read",
    "strict_record": "a protected effect keeps digests only",
    "tool_call_unrecorded": "the trace has a call without a tool row: refused before it ran, or not recorded",
    "trace_ambiguous": "more than one run or trace claims the same calls",
    "trace_entry_unreadable": "the trace entry, or a part of it, has no usable shape",
    "trace_owner_unproven": "the search for other claims on this trace was cut or failed, so it is linked to no run",
    "trace_unlisted": "the store does not list this trace among those written after the run, so its list is not proven whole",
    "trace_unreadable": "the stored blob is missing or is no trace, so what it claims is unknown",
    "trace_without_run": "no run in this graph recorded this trace's calls",
    "work_item_unrecorded": "a tool row names this work item and the store does not hold it",
}


@dataclass(frozen=True)
class ToolRow:
    """One ``events`` row of category ``tool``."""

    row_id: int
    event: str
    data: Mapping[str, Any]


@dataclass(frozen=True)
class StoredTrace:
    """One ``crew_trace`` blob, decoded."""

    ref: str
    entries: Sequence[Any]


@dataclass(frozen=True)
class WorkItem:
    """One ``work_items`` row of a CrewSession: the session itself, or a child with its execution record."""

    item_id: str
    parent_id: str | None = None
    work_type: str | None = None
    execution: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class RunEvidence:
    """Everything one reduction may use. ``gaps`` are the reader's own ``(code, subject)`` pairs.

    ``claims`` has every recorded run that names a call of these traces, with all its call ids, also a run outside this
    graph. ``owners_known`` is false when a recorded claim may have been missed: a search was cut or failed, or a trace
    could not be read. ``gaps`` says which.
    """

    identity: str
    rows: tuple[ToolRow, ...] = ()
    traces: tuple[StoredTrace, ...] = ()
    items: tuple[WorkItem, ...] = ()
    gaps: tuple[tuple[str, str], ...] = ()
    claims: Mapping[str, frozenset[str]] = field(default_factory=dict)
    owners_known: bool = True


@dataclass(frozen=True)
class RunGraph:
    """The reduced run. ``to_bytes`` is the one serialisation: the route and the CLI both give it."""

    identity: str
    nodes: tuple[dict[str, Any], ...]
    edges: tuple[dict[str, str], ...]
    gaps: tuple[dict[str, str], ...]

    @property
    def found(self) -> bool:
        return bool(self.nodes)

    def to_bytes(self) -> bytes:
        return _canonical({
            "schema_version": SCHEMA_VERSION, "run": self.identity,
            "nodes": self.nodes, "edges": self.edges, "gaps": self.gaps,
            "gap_meanings": {gap["code"]: GAP_MEANINGS[gap["code"]] for gap in self.gaps},
        }).encode("ascii")


class _Graph:
    """Nodes, edges and gaps while they are collected. Order of arrival never reaches the result."""

    def __init__(self) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: set[tuple[str, str, str]] = set()
        self.gaps: set[tuple[str, str]] = set()

    def node(self, node_id: str, kind: str, raw: Iterable[str], **fields: Any) -> str:
        self.nodes[node_id] = {"id": node_id, "type": kind, "raw": list(raw), **fields}
        return node_id

    def edge(self, kind: str, source: str, target: str) -> None:
        self.edges.add((kind, source, target))

    def finish(self, identity: str) -> RunGraph:
        if not self.nodes:
            self.gaps.add(("no_evidence", identity))
        return RunGraph(
            identity=identity,
            nodes=tuple(self.nodes[node_id] for node_id in sorted(self.nodes)),
            edges=tuple({"type": k, "source": s, "target": t} for k, s, t in sorted(self.edges)),
            gaps=tuple({"code": code, "subject": subject} for code, subject in sorted(self.gaps)),
        )


@dataclass
class _Call:
    """One tool call, from its rows, its trace entry, or both."""

    node_id: str
    run: str | None
    raw: list[str]
    call_id: str | None = None
    agent_id: str | None = None
    tool: str | None = None
    iteration: int | None = None
    status: str = "unknown"
    error_category: str | None = None
    duration_ms: float | None = None
    finished: bool = False
    delegation: bool = False
    runtime_output_chars: int | None = None
    asked: str | None = None
    output_item: str | None = None
    outcome: str | None = None

    @property
    def failed(self) -> bool:
        if self.status == "failed":
            return True
        return self.outcome not in (None, "complete")


@dataclass
class _Rows:
    """What the tool rows say: calls, each run's parent call, each run's work item."""

    calls: list[_Call] = field(default_factory=list)
    runs: list[str] = field(default_factory=list)
    parents: dict[str, tuple[str, str]] = field(default_factory=dict)
    work_items: dict[str, str] = field(default_factory=dict)


def call_ids_by_run(rows: Iterable[ToolRow]) -> dict[str, frozenset[str]]:
    """Each run's recorded provider call ids. A run whose rows name none has an empty set."""
    found: dict[str, set[str]] = {}
    for row in rows:
        run = _text(row.data.get("run_id"))
        if run is None:
            continue
        ids = found.setdefault(run, set())
        call_id = _text(row.data.get("tool_call_id"))
        if call_id is not None:
            ids.add(call_id)
    return {run: frozenset(ids) for run, ids in found.items()}


def trace_call_ids(entries: Sequence[Any]) -> frozenset[str]:
    ids = (_text(entry.get("id")) for entry in entries if isinstance(entry, Mapping))
    return frozenset(call_id for call_id in ids if call_id is not None)


def runs_of_trace(entries: Sequence[Any], calls: Mapping[str, frozenset[str]]) -> list[str]:
    """The runs whose every recorded call is in this trace. A trace keeps all calls of its run."""
    ids = trace_call_ids(entries)
    return sorted(run for run, known in calls.items() if known and known <= ids)


def reduce_run(evidence: RunEvidence) -> RunGraph:
    """Join rows, traces and work items on recorded ids only."""
    graph = _Graph()
    graph.gaps.update(evidence.gaps)
    rows = _read_rows(graph, evidence.rows)
    by_id: dict[tuple[str | None, str | None], list[_Call]] = {}
    for call in rows.calls:
        if call.call_id is not None:
            by_id.setdefault((call.run, call.call_id), []).append(call)
    calls = list(rows.calls)
    for trace, run in _link_traces(graph, evidence, rows.runs):
        ordered = _read_trace(graph, trace, run, by_id)
        known = {id(call) for call in calls}
        calls.extend(call for call in ordered if id(call) not in known)
        _retries(graph, ordered)
    first = _inferences(graph, rows.calls)
    scripts = _script_runs(rows.parents, by_id)
    for run in rows.runs:
        if run in scripts:
            continue
        for code in ("model_input_unrecorded", "final_inference_unrecorded", "compaction_unrecorded"):
            graph.gaps.add((code, run))
    for call in calls:
        graph.node(
            call.node_id, "ToolCall", call.raw, run=call.run, agent_id=call.agent_id, tool=call.tool,
            call_id=call.call_id, status=call.status, error_category=call.error_category,
            duration_ms=call.duration_ms, runtime_output_chars=call.runtime_output_chars,
            inference=None if call.run is None or call.iteration is None else _inference_id(call.run, call.iteration),
        )
        if call.run in scripts:
            graph.edge("spawn", scripts[call.run], call.node_id)
            graph.gaps.discard(("iteration_unrecorded", call.node_id))
    delegated = {run: parent for run, parent in rows.parents.items() if run not in scripts}
    _delegations(graph, calls, _children(graph, delegated, by_id), first)
    _crew(graph, evidence.items, rows, first)
    return graph.finish(evidence.identity)


def _read_rows(graph: _Graph, rows: Iterable[ToolRow]) -> _Rows:
    result = _Rows()
    pairs: dict[tuple[str, str], dict[str, ToolRow]] = {}
    for row in sorted(rows, key=lambda candidate: candidate.row_id):
        run = _text(row.data.get("run_id"))
        invocation = _text(row.data.get("invocation_id"))
        if run is None or (invocation is None and row.event != BUDGET_SPENT):
            graph.gaps.add(("record_unreadable", _row_ref(row)))
            continue
        if run not in result.runs:
            result.runs.append(run)
        parent = (_text(row.data.get("parent_run_id")), _text(row.data.get("parent_tool_call_id")))
        if parent[0] is not None and parent[1] is not None:
            result.parents.setdefault(run, (parent[0], parent[1]))
        item = _text(row.data.get("work_item_id"))
        if item is not None:
            result.work_items.setdefault(run, item)
        if row.event == BUDGET_SPENT:
            graph.gaps.add(("record_budget_exhausted", run))
        elif invocation is not None:
            pairs.setdefault((run, invocation), {}).setdefault(row.event, row)
    for (run, invocation), pair in pairs.items():
        result.calls.append(_call_of(graph, run, invocation, pair))
    return result


def _call_of(graph: _Graph, run: str, invocation: str, pair: Mapping[str, ToolRow]) -> _Call:
    node_id = f"tool:{run}:{invocation}"
    start, end = pair.get(STARTED), pair.get(FINISHED)
    recorded = [row for row in (start, end) if row is not None]
    data: Mapping[str, Any] = recorded[0].data if recorded else {}
    iteration = data.get("iteration")
    if type(iteration) is not int:
        iteration = None
        graph.gaps.add(("iteration_unrecorded", node_id))
    if start is None:
        graph.gaps.add(("start_missing", node_id))
    if end is None:
        graph.gaps.add(("completion_missing", node_id))
    tool = _text(data.get("tool_id"))
    return _Call(
        node_id=node_id, run=run, raw=[_row_ref(row) for row in recorded],
        call_id=_text(data.get("tool_call_id")), agent_id=_text(data.get("agent_id")), tool=tool,
        iteration=iteration, status="unfinished" if end is None else _status(end.data.get("is_error")),
        error_category=None if end is None else _text(end.data.get("error_category")),
        duration_ms=None if end is None else _number(end.data.get("duration_ms")),
        finished=end is not None, delegation=tool == DELEGATE_TOOL,
    )


def _link_traces(
    graph: _Graph, evidence: RunEvidence, runs: Iterable[str],
) -> list[tuple[StoredTrace, str | None]]:
    """Each trace with the one run it belongs to, or ``None``.

    The one place that decides ownership. A run claims a trace that holds all its recorded calls. A shared claim links
    nothing, also when the other run is outside this graph. An incomplete search for claims links nothing and says so of
    every trace, also of one without a claimant.
    """
    inside = {
        run: ids | evidence.claims.get(run, frozenset()) for run, ids in call_ids_by_run(evidence.rows).items()
    }
    known = {**evidence.claims, **inside}
    traces = sorted(evidence.traces, key=lambda trace: trace.ref)
    matches = {trace.ref: runs_of_trace(trace.entries, known) for trace in traces}
    claims = Counter(run for found in matches.values() for run in found)
    linked: list[tuple[StoredTrace, str | None]] = []
    for trace in traces:
        found = matches[trace.ref]
        if not evidence.owners_known:
            code = "trace_owner_unproven"
        elif len(found) > 1 or any(claims[run] > 1 for run in found):
            code = "trace_ambiguous"
        elif not found or found[0] not in inside:
            code = "trace_without_run"
        else:
            linked.append((trace, found[0]))
            continue
        graph.gaps.add((code, f"crew_trace/{trace.ref}"))
        linked.append((trace, None))
    for run in set(runs) - {run for _, run in linked if run is not None}:
        graph.gaps.add(("run_without_trace", run))
    return linked


def _read_trace(
    graph: _Graph, trace: StoredTrace, run: str | None,
    by_id: Mapping[tuple[str | None, str | None], list[_Call]],
) -> list[_Call]:
    """The trace's calls in the order the model made them, joined to their rows where the id is unique."""
    entry_ids = [_text(entry.get("id")) if isinstance(entry, Mapping) else None for entry in trace.entries]
    counts = Counter(entry_ids)
    ordered: list[_Call] = []
    for index, entry in enumerate(trace.entries):
        raw = f"crew_trace/{trace.ref}/{index}"
        if not isinstance(entry, Mapping):
            graph.gaps.add(("trace_entry_unreadable", raw))
            continue
        call_id = entry_ids[index]
        matches = by_id.get((run, call_id), []) if run is not None and call_id is not None else []
        if len(matches) == 1 and counts[call_id] == 1:
            call = matches[0]
            call.raw.append(raw)
        else:
            if run is not None:
                graph.gaps.add(("ambiguous_call_id" if matches else "tool_call_unrecorded", raw))
            call = _Call(
                node_id=f"tool:{trace.ref}:{index}", run=run, raw=[raw], call_id=call_id,
                status=_status(entry.get("is_error")),
            )
        ordered.append(call)
        if "tool_digest" in entry:
            graph.gaps.add(("strict_record", raw))
            continue
        name = _text(entry.get("name"))
        call.tool = name or call.tool  # a row's tool id is opaque when no catalog verified it
        call.delegation = call.delegation or name == DELEGATE_TOOL
        source_chars = entry.get("source_chars")
        call.runtime_output_chars = source_chars if type(source_chars) is int else None
        _items(graph, call, entry, raw, f"item:{trace.ref}:{index}")
    return ordered


def _items(graph: _Graph, call: _Call, entry: Mapping[str, Any], raw: str, base: str) -> None:
    """The model-visible items of one entry: its request, and the output the model received."""
    try:
        if "name" not in entry or "arguments" not in entry:
            raise ValueError("request_missing")
        request = _canonical({"name": entry["name"], "arguments": entry["arguments"]}, allow_nan=True)
    except (TypeError, ValueError, RecursionError):
        graph.gaps.add(("trace_entry_unreadable", raw))
    else:
        call.asked = _sha256(request)
        graph.node(
            f"{base}:call", "ConversationItem", [raw], role="tool_call", run=call.run, tool_call=call.node_id,
            sha256=call.asked, chars=len(request), complete=True,
        )
    if "output" not in entry:
        graph.gaps.add(("result_not_recorded", raw))
        return
    output = entry["output"]
    if type(output) is not str:
        graph.gaps.add(("trace_entry_unreadable", raw))
        return
    if "delivery" in entry or (not output and entry.get("output_truncated") is True):
        graph.gaps.add(("output_elided", raw))
        return
    complete = entry.get("output_truncated") is not True
    if not complete:
        graph.gaps.add(("output_truncated", raw))
    call.output_item = graph.node(
        f"{base}:output", "ConversationItem", [raw], role="tool_result", run=call.run, tool_call=call.node_id,
        sha256=_sha256(output), chars=len(output), complete=complete,
    )
    if call.delegation:
        call.outcome = _stopped_reason(output)


def _retries(graph: _Graph, ordered: Iterable[_Call]) -> None:
    """A failed call, then the next one with the same tool and byte-equal arguments, in a later model request."""
    latest: dict[str, _Call] = {}
    for call in ordered:
        if call.asked is None:
            continue
        earlier = latest.get(call.asked)
        latest[call.asked] = call
        if earlier is None or not earlier.failed:
            continue
        if earlier.iteration is None or call.iteration is None or call.iteration <= earlier.iteration:
            continue
        if call.delegation:
            graph.edge("retry", _delegation_id(earlier), _delegation_id(call))
        else:
            graph.edge("retry", earlier.node_id, call.node_id)


def _inferences(graph: _Graph, calls: Iterable[_Call]) -> dict[str, str]:
    """One node per model request that made a recorded call. Returns each run's first."""
    grouped: dict[tuple[str, int], list[_Call]] = {}
    for call in calls:
        if call.run is not None and call.iteration is not None:
            grouped.setdefault((call.run, call.iteration), []).append(call)
    first: dict[str, str] = {}
    for run, iteration in sorted(grouped):
        made = grouped[(run, iteration)]
        node_id = graph.node(
            _inference_id(run, iteration), "InferenceCall", [call.raw[0] for call in made],
            run=run, iteration=iteration, agent_id=made[0].agent_id,
        )
        first.setdefault(run, node_id)
    return first


def _script_runs(
    parents: Mapping[str, tuple[str, str]], by_id: Mapping[tuple[str | None, str | None], list[_Call]],
) -> dict[str, str]:
    """AD-1333: each script's own run, with the node of the call that ran the script."""
    found: dict[str, str] = {}
    for run, parent in parents.items():
        matches = by_id.get(parent, [])
        if len(matches) == 1 and matches[0].tool == SCRIPT_TOOL:
            found[run] = matches[0].node_id
    return found


def _children(
    graph: _Graph, parents: Mapping[str, tuple[str, str]],
    by_id: Mapping[tuple[str | None, str | None], list[_Call]],
) -> dict[str, list[str]]:
    """Delegated runs by the node of the call that started them."""
    found: dict[str, list[str]] = {}
    for run, parent in parents.items():
        matches = by_id.get(parent, [])
        if len(matches) == 1:
            matches[0].delegation = True  # it started a delegated run, whatever its row calls it
            found.setdefault(matches[0].node_id, []).append(run)
        else:
            graph.gaps.add(("parent_outside_graph", run))
    return found


def _delegations(
    graph: _Graph, calls: Iterable[_Call], children: Mapping[str, list[str]], first: Mapping[str, str],
) -> None:
    for call in calls:
        if not call.delegation:
            continue
        status = "failed" if call.status == "failed" else (call.outcome or "unknown")
        node_id = graph.node(
            _delegation_id(call), "Delegation", call.raw, run=call.run, source=DELEGATE_TOOL,
            tool_call=call.node_id, status=status,
        )
        graph.edge("spawn", call.node_id, node_id)
        runs = children.get(call.node_id, [])
        if not runs:
            graph.gaps.add(("child_run_unrecorded", node_id))
        for run in runs:
            if run in first:
                graph.edge("task", node_id, first[run])
        if call.outcome is not None and call.output_item is not None:
            graph.edge("result", node_id, call.output_item)
        elif call.status != "failed":
            graph.gaps.add(("delegation_outcome_unreadable", node_id))
        if call.finished:
            graph.edge("close", node_id, call.node_id)


def _crew(graph: _Graph, items: Iterable[WorkItem], rows: _Rows, first: Mapping[str, str]) -> None:
    """A CrewSession and its children. A child's summary is a runtime record, so it makes an edge and never an item."""
    known = {item.item_id: item for item in items}
    for item_id, item in known.items():
        execution = item.execution or {}
        node_id = graph.node(
            f"delegation:item:{item_id}", "Delegation", [f"workforce.db/work_items/{item_id}"], run=None,
            source=item.work_type or "work_item", tool_call=None, status=_text(execution.get("status")) or "unknown",
        )
        runs = [run for run in rows.runs if rows.work_items.get(run) == item_id and run not in rows.parents]
        for run in runs:
            if run in first:
                graph.edge("task", node_id, first[run])
        if len(runs) > 1:
            graph.gaps.add(("run_role_unrecorded", node_id))
        if item.parent_id not in known:
            if item.parent_id:
                graph.gaps.add(("parent_item_outside_graph", node_id))
            continue
        parent = f"delegation:item:{item.parent_id}"
        graph.edge("spawn", parent, node_id)
        if not runs:
            graph.gaps.add(("child_run_unrecorded", node_id))
        if item.execution is None:
            graph.gaps.add(("child_execution_unrecorded", node_id))
        if type(execution.get("output_summary")) is str:  # an empty answer is a recorded outcome too
            graph.edge("result", node_id, parent)
        if execution.get("finished_at"):
            graph.edge("close", node_id, parent)


def _stopped_reason(output: str) -> str | None:
    """How a delegated child stopped. The trace keeps the tool's dict as Python literal text."""
    if len(output) > _OUTCOME_MAX_CHARS:
        return None
    try:
        value = ast.literal_eval(output)
    except (ValueError, SyntaxError, TypeError, RecursionError, MemoryError):
        return None
    reason = _text(value.get("stopped_reason")) if isinstance(value, dict) else None
    return None if reason is None else reason[:64]


def _status(is_error: Any) -> str:
    if type(is_error) is not bool:
        return "unknown"
    return "failed" if is_error else "completed"


def _text(value: Any) -> str | None:
    return value if type(value) is str and value else None


def _number(value: Any) -> float | None:
    return float(value) if type(value) in (int, float) and math.isfinite(value) else None


def _row_ref(row: ToolRow) -> str:
    return f"events.db/events/{row.row_id}"


def _inference_id(run: str, iteration: int) -> str:
    return f"inference:{run}:{iteration}"


def _delegation_id(call: _Call) -> str:
    return f"delegation:{call.node_id}"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def _canonical(value: Any, *, allow_nan: bool = False) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=allow_nan)
