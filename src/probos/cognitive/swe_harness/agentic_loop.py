"""AD-545: Multi-turn LLM <-> tool-call orchestrator.

Replaces the single-shot LLM call pattern. Receives a task, iterates
LLM -> tool_use -> execute -> result -> LLM until task complete or limits hit.
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import logging
import math
import time
import uuid
from dataclasses import asdict, dataclass, field, replace
from decimal import Decimal
from types import CoroutineType
from typing import Any, Awaitable, Callable, ClassVar, Literal, Mapping, TYPE_CHECKING

from probos.cognitive.swe_harness.tool_call import (
    DelegatedToolCallResult,
    InstructionToolCallResult,
    TextBlock,
    ToolCallRequest,
    ToolCallResult,
    ToolResultBlock,
    ToolUseBlock,
    capture_tool_result,
    render_tool_output,
    result_delivery,
)
from probos.cognitive.swe_harness.result_offload import (
    DeliveryAccess,
    DeliveryContext,
    DeliveryRun,
    DeliverySettings,
    InvocationRefusal,
    WorkspaceResultsSlot,
    delivery_trace,
    prepare_result,
    retry_delivery_error,
    safe_delivery_error,
    seal_workspace_results,
)
from probos.cognitive.swe_harness.render_masking import RenderMask, SecretMaskerSlot, masked_evidence_frame
from probos.cognitive.swe_harness.tools import InstructionToolResult
from probos.cognitive.swe_harness.turn_diff import TurnDiffSlot
from probos.cognitive.swe_harness.web_result_frame import WebResultFrames
from probos.crew_execution_usage import (
    TOKEN_SOURCE_ESTIMATED,
    TOKEN_SOURCE_MEASURED,
    TOKEN_SOURCE_MIXED,
    merge_token_sources as _token_source_label,
)
# BF-901 (#1575): the estimator's one owner. Imported BY NAME at module scope and called unqualified below,
# so ``monkeypatch.setattr(agentic_loop, "_estimate_call_tokens", ...)`` still replaces what the loop calls.
from probos.cognitive.token_accounting import (
    _completion_is_non_empty,
    _estimate_call_tokens,
    _estimate_context_tokens,
)
from probos.cognitive.swe_harness.loop_tier_steps import (
    GuardVerdict,
    LoopTierSteps,
    Refusal,
    TierStop,
    response_refusal,
)
from probos.fault_detection import ToolFaultCapture
from probos.fault_report import canonical_tool_id, error_signature
from probos.knowledge.archive_store import ARCHIVE_ORIGIN_NOTICE, holds_archive_label  # AD-1341 S2 (A2)
from probos.repository_instructions import (
    InstructionObservation,
    append_repository_instructions,
    merge_instruction_observations,
)
from probos.security.secret_masking import KeptRouteText, SecretMasker
from probos.tools.delegation_evidence import MESSAGE_OMISSION_MARKER
from probos.tools.executor import recording_identity, tool_call_scope, tool_record_identity, tool_recording_scope
from probos.tools.protocol import ToolResult, ToolResultPresentation
from probos.tools.self_query_tool import SELF_QUERY_OPTIONAL_DOMAINS
from probos.tools.ship_call import SCRIPT_TOOL_ID, SHIP_CALLS_KEY, ShipCalls
from probos.types import LLMRequest
from probos.execution.effect_types import (
    EffectCorrelation,
    EffectOperationHandle,
)
from probos.execution.effect_adapters import StrictEffectPrivacyProjector
from probos.execution.workspace_results import WorkspaceResultError, WorkspaceResults

if TYPE_CHECKING:
    from probos.cognitive.economic_judgment_organ import InnerLoopHook
    from probos.cognitive.llm_client import BaseLLMClient
    from probos.tools.executor import ToolExecutor

logger = logging.getLogger(__name__)

_STRICT_TRACE_PARAMETER_NAMES = frozenset(
    {
        "arguments",
        "body",
        "code",
        "command",
        "content",
        "headers",
        "intent",
        "method",
        "new_text",
        "old_text",
        "params",
        "path",
        "replace_all",
        "task",
        "timeout",
        "tool_name",
        "url",
        "working_directory",
    }
)

# Defaults — AD-549 NativeSWEHarnessConfig overrides at runtime.
AGENTIC_MAX_ITERATIONS = 25
AGENTIC_DEFAULT_TIER = "deep"

# AD-1148: head/tail split consulted once bounding is switched on. Mirrored by
# ``AgenticLoopConfig`` in ``probos.config`` (same duplication convention as
# AGENTIC_MAX_ITERATIONS <-> NativeSWEHarnessConfig.max_iterations); a drift
# guard in tests/test_ad1148_tool_result_bounds.py keeps the two in step.
TOOL_RESULT_HEAD_CHARS = 4000
TOOL_RESULT_TAIL_CHARS = 2000

# AD-1151: bounds on the DURABLE tool trace, which is a different concern from
# the AD-1148 working-context bounds above. Mirrored by ``AgenticLoopConfig``
# in ``probos.config`` (same duplication convention as TOOL_RESULT_HEAD_CHARS);
# a drift guard in tests/test_ad1151_durable_tool_outputs.py keeps them in step.
#
# DD-4 — this cap is larger than the AD-1148 context default (4000 + 2000), and
# ``resolve_tool_trace_bounds`` additionally clamps it UP to a larger non-zero
# ``tool_result_max_chars``, so the trace is never bounded tighter than the
# transcript the model saw. That is the only comparison the clamp guarantees:
# ``tool_result_max_chars`` ships at 0 (UNBOUNDED context), and no finite
# durable cap beats an unbounded transcript — on the shipped defaults the trace
# records LESS than the model saw. What it does guarantee is that the output
# survives the conversation at all, which it did not before this AD.
TOOL_TRACE_OUTPUT_MAX_CHARS = 8192
TOOL_TRACE_MAX_BYTES = 262_144

# AD-1147 / DD-1: the ONLY tool ids allowed to run concurrently.
#
# Tools are not uniformly side-effect-free — ``run_python`` (AD-1066),
# ``write_file`` and ``edit_file`` mutate state, and parallelising two writes to
# the same path invents a race that does not exist today. So v1 fans out a
# read-only allowlist and holds everything else sequential.
#
# This is a fail-safe partition, not a fail-open one: membership is the ONLY
# way into the concurrent path, so a tool that is new, renamed, absent or
# otherwise unrecognised runs sequentially by default. It lives here as a module
# constant rather than in ``AgenticLoopConfig`` on purpose — it is a safety
# property of the loop, not a tuning knob an operator should be able to widen.
PARALLEL_SAFE_TOOL_IDS: frozenset[str] = frozenset(
    {
        "web_search",
        "read_page",
        "http_fetch",
        "search_capabilities",
        "event_log_query",
    }
)

# AD-1147 / DD-3: concurrency is a Safety Budget concern, so the fan-out is
# bounded. The default mirrors ``AgenticDispatchConfig.max_parallel_subtasks``.
# Mirrored by ``AgenticLoopConfig.max_parallel_tool_calls`` in ``probos.config``
# (same duplication convention as TOOL_RESULT_HEAD_CHARS above); a drift guard
# in tests/test_ad1147_parallel_tools.py keeps the two in step.
PARALLEL_TOOL_CALLS_DEFAULT = 3
PARALLEL_TOOL_CALLS_MAX = 16

# BF-965 (#1796): the model-facing refusal of a call that names a tool outside the
# request's offer. Error-shaped and final, in the AD-1154 voice; it names no tool,
# must not match ``_CAPABILITY_GAP_RE`` (``probos.cognitive.decomposer``) and is
# never defect evidence (``agentic_dispatch._NEVER_RAN_REFUSALS``).
UNOFFERED_TOOL_REFUSAL: str = (
    "That call names a tool that is not in your current tool list, so it was "
    "refused and did not run. Call only the tools in your list, by the names it "
    "gives. If this step needs another tool, finish what your tools allow and "
    "name the step and the tool it needs."
)

# AD-1148 / DD-3: truncation is visible to the model. The marker states that
# content was elided and how much, so the agent can re-query more narrowly
# instead of silently reasoning on partial data.
#
# The phrasing is deliberately plain-declarative: it must NOT match
# ``_CAPABILITY_GAP_RE`` (``probos.cognitive.decomposer``), which would make the
# runtime mistake a bounded tool result for the LLM reporting a capability gap.
# That rules out "can't" / "cannot" / "unable to" / "not available" / "lack"
# / "no <tool|way|support>" wording. Asserted against the real regex in tests.
_ELISION_MARKER = (
    "\n\n... [truncated: {omitted} characters elided from the middle of this "
    "tool result. Re-run the tool with a narrower query to retrieve the elided "
    "region.] ...\n\n"
)


def _archive_origin_notice(text: str) -> str:
    """AD-1341 S2 (A2, A3): the origin notice ``truncate_tool_output`` adds after its marker for ``text``, or ``""``.

    The one expression for it in this module: the bound adds it, and the AD-1151 durable split
    (``_durable_head_tail``) reserves its length, so both are sized from the same budget.
    """
    return f"{ARCHIVE_ORIGIN_NOTICE}\n" if holds_archive_label(text) else ""


def truncate_tool_output(
    text: str,
    *,
    max_chars: int,
    head_chars: int = TOOL_RESULT_HEAD_CHARS,
    tail_chars: int = TOOL_RESULT_TAIL_CHARS,
) -> str:
    """AD-1148: bound one tool result before it enters the message history.

    Returns ``text`` unchanged (identity, not a copy) when bounding is off
    (``max_chars <= 0``) or the text already fits, so the default-OFF path stays
    byte-identical to AD-545/AD-1146.

    DD-1 — a head slice *and* a tail slice are preserved: many tools print their
    header first and their summary line last, so truncating either end alone
    destroys the useful part. DD-3 — an explicit marker between the two slices
    reports how many characters were elided.

    The returned string never exceeds ``max_chars``; ``head_chars`` and
    ``tail_chars`` are shrunk proportionally when the cap cannot hold both plus
    the marker. When the cap is smaller than the marker itself, as much of the
    marker as fits is returned, so the elision is still visible rather than
    silent.
    """
    if max_chars <= 0 or len(text) <= max_chars:
        return text

    # AD-1341 S2 (A2): a Ship's Archive label in the text means the tail slice may begin inside an archived entry
    # whose label was elided. The tail always follows the marker, so the origin notice placed after the marker
    # introduces every such fragment. It is part of the marker and sized with it, so the cap still holds.
    notice = _archive_origin_notice(text)

    # Size the marker against the largest omission this call can report, so the
    # marker rendered with the real (smaller or equal) count is always within
    # the budget reserved for it here.
    sizing_marker = _ELISION_MARKER.format(omitted=len(text)) + notice
    content_budget = max_chars - len(sizing_marker)
    if content_budget <= 0:
        return sizing_marker[:max_chars]

    head = max(0, head_chars)
    tail = max(0, tail_chars)
    if head + tail > content_budget:
        # Only reachable when head + tail >= 2, so the division is safe.
        total = head + tail
        head = content_budget * head // total
        tail = content_budget - head

    omitted = len(text) - head - tail
    return (
        text[:head]
        + _ELISION_MARKER.format(omitted=omitted)
        + notice
        + text[len(text) - tail :]
    )


def resolve_tool_result_bounds(cfg: Any) -> dict[str, int]:
    """AD-1148: read the tool-result bounds off an ``AgenticLoopConfig``.

    Returns exactly the ``tool_result_max_chars`` / ``tool_result_head_chars`` /
    ``tool_result_tail_chars`` keyword triple accepted by :class:`AgenticLoop`
    and ``NativeBuilderHarness``, so the two construction sites cannot drift
    apart.

    Synthetic and event-neutral runtimes build those objects without a real
    ``SystemConfig``, so a missing, non-integer or negative value degrades to
    the module default rather than failing construction (log-and-degrade tier).
    ``type(...) is int`` also rejects ``bool``, which Pydantic would never
    produce here but a stub config might.
    """
    defaults = {
        "tool_result_max_chars": 0,
        "tool_result_head_chars": TOOL_RESULT_HEAD_CHARS,
        "tool_result_tail_chars": TOOL_RESULT_TAIL_CHARS,
    }
    bounds: dict[str, int] = {}
    for name, default in defaults.items():
        value = getattr(cfg, name, default)
        bounds[name] = value if type(value) is int and value >= 0 else default
    return bounds


# AD-1151 / DD-5: (builder kwarg, ``AgenticLoopConfig`` field, module default).
#
# Head/tail are deliberately ABSENT. The durable head/tail split is derived
# inside :func:`build_tool_trace_payload` from the durable cap itself. An
# earlier revision reused the AD-1148 ``tool_result_head_chars`` /
# ``tool_result_tail_chars`` fields here, which pinned durable retention at
# head + tail (~6155 chars) no matter how large the durable cap was — raising
# the cap bought literally nothing, and at a 20 000-char context cap the
# context and durable renderings came out byte-identical.
_TOOL_TRACE_BOUND_FIELDS: tuple[tuple[str, str, int], ...] = (
    ("output_max_chars", "tool_trace_output_max_chars", TOOL_TRACE_OUTPUT_MAX_CHARS),
    ("blob_max_bytes", "tool_trace_max_bytes", TOOL_TRACE_MAX_BYTES),
)


def resolve_tool_trace_bounds(cfg: Any) -> dict[str, int]:
    """AD-1151: read the DURABLE tool-trace bounds off an ``AgenticLoopConfig``.

    Returns exactly the keyword set accepted by :func:`build_tool_trace_payload`,
    so the config field names and the builder's parameter names cannot drift
    apart. Mirrors :func:`resolve_tool_result_bounds`, including the
    ``type(...) is int`` guard that also rejects ``bool``.

    DD-6 — this feature is default-**ON**, so a missing, non-integer or negative
    value degrades to the MODULE DEFAULT rather than to zero. Synthetic and
    event-neutral runtimes build no real ``SystemConfig``, and silently dropping
    the outputs for them would reintroduce the transparency gap this AD closes.

    DD-4 — "the durable trace is never bounded tighter than the transcript" is
    enforced HERE, by clamping the effective durable cap UP to a larger non-zero
    ``tool_result_max_chars``. It is deliberately not a config validator:
    ``routers/config.py`` writes config by ``model_dump()`` -> ``_deep_merge``
    -> ``SystemConfig(**merged)``, which marks every field explicitly set, so a
    validator raise turns an unrelated ``POST /config`` into a 422 and can then
    persist a combination that refuses to boot; ``model_copy(update=...)`` skips
    validators entirely, so the guarantee would not even hold. A clamp is
    monotone, survives a dump/revalidate round trip and cannot brick a config.

    The clamp is skipped when the durable cap is ``0``. That value is an
    explicit "do not persist outputs" opt-out, not an inversion, and silently
    re-enabling persistence against it would be the exact silent-override the
    OFF-path byte-identity guarantee forbids.
    """
    bounds: dict[str, int] = {}
    for kwarg, field_name, default in _TOOL_TRACE_BOUND_FIELDS:
        value = getattr(cfg, field_name, default)
        bounds[kwarg] = value if type(value) is int and value >= 0 else default

    if bounds["output_max_chars"] > 0:
        context_cap = getattr(cfg, "tool_result_max_chars", 0)
        if type(context_cap) is not int or context_cap < 0:
            context_cap = 0
        bounds["output_max_chars"] = max(bounds["output_max_chars"], context_cap)
    return bounds


def _durable_head_tail(
    output_max_chars: int, original_chars: int, *, notice_chars: int = 0,
) -> tuple[int, int]:
    """AD-1151 / DD-5: split the DURABLE cap into head and tail slices.

    ``truncate_tool_output`` treats ``max_chars`` as a keep-whole *trigger*, not
    a ceiling on retention: it only shrinks ``head_chars``/``tail_chars`` when
    they do not fit, so passing the AD-1148 context slices pinned durable
    retention at head + tail forever. Deriving the slices from the durable cap
    instead makes retention monotone in that cap, which is the whole point of
    having one.

    The 2:1 head:tail ratio is the AD-1148 default (4000 / 2000) carried
    forward, so the durable rendering keeps the same shape as the context one —
    just wider. Returns ``(0, 0)`` when the cap cannot even hold the elision
    marker; ``truncate_tool_output`` renders as much of the marker as fits and
    never consults the slices in that case.

    AD-1341 S2 (A3): ``notice_chars`` is the length of the archive origin notice
    ``truncate_tool_output`` adds after its marker for the same text
    (``len(_archive_origin_notice(text))``). Reserving it here makes head + tail
    equal that function's content budget, so it never rescales these slices a
    second time. When the context head is exactly twice the context tail (the
    default 4000 / 2000), these slices therefore contain the model's: the same
    slices when the model's were scaled to an equal cap, at least as wide
    otherwise. Any other configured split can leave the durable head or tail
    tighter than the model's, with or without a notice, because the ratio here
    is fixed and never reads the context split (a pre-existing AD-1151 gap).
    """
    budget = output_max_chars - len(_ELISION_MARKER.format(omitted=original_chars)) - notice_chars
    if budget <= 0:
        return 0, 0
    head = budget * 2 // 3
    return head, budget - head


def _join_strict_trace_results(
    tool_calls: list[ToolCallRequest],
    tool_results: list[ToolCallResult],
) -> list[tuple[ToolCallRequest, int, ToolCallResult | None]]:
    result_queues: dict[str, list[ToolCallResult]] = {}
    for result in tool_results:
        if type(result.id) is str:
            result_queues.setdefault(result.id, []).append(result)
    occurrences: dict[str, int] = {}
    joined: list[tuple[ToolCallRequest, int, ToolCallResult | None]] = []
    for call in tool_calls:
        if type(call.id) is not str:
            joined.append((call, 0, None))
            continue
        occurrence = occurrences.get(call.id, 0)
        occurrences[call.id] = occurrence + 1
        matches = result_queues.get(call.id, [])
        result = matches[occurrence] if occurrence < len(matches) else None
        joined.append((call, occurrence, result))
    return joined


def build_tool_trace_payload(
    tool_calls: list[ToolCallRequest],
    tool_results: list[ToolCallResult],
    *,
    output_max_chars: int,
    blob_max_bytes: int,
    resolve_tool_id: Callable[[str], str] | None = None,
    privacy_profile: Literal["ordinary", "strict"] = "ordinary",
    effect_correlations: Mapping[
        str | tuple[str, int], EffectCorrelation
    ] | None = None,
) -> tuple[list[dict[str, Any]], bytes]:
    """AD-1151: render the durable tool trace — call requests AND their outputs.

    Returns ``(entries, blob)``; the blob is the encoded JSON the caller hashes
    and writes, returned here so the caller does not re-serialize. Pure: no I/O,
    no logging, no clock.

    **Shape (DD-2).** The blob stays a bare JSON *array*. Each element carries
    the four ``ToolCallRequest`` keys exactly as ``dataclasses.asdict`` renders
    them — this AD never removes information that exists today — and gains
    ``output`` / ``is_error`` / ``output_chars`` / ``output_truncated`` when a
    matching result exists. There is no envelope and no version field: readers
    version by **key presence** (feature detection), which is what a bare array
    admits.

    Entries are joined on ``ToolCallResult.id == ToolCallRequest.id``, never by
    list index. A request with no matching result emits the legacy keys only.

    **DD-3 — ``duration_ms`` is deliberately absent.** It is wall-clock, so
    persisting it would make two otherwise-identical runs produce different
    blobs. The timing is already observable on the ``AGENTIC_TOOL_CALL_COMPLETED``
    event, so recording it a second time would buy nothing and cost determinism.

    **Bounds (DD-5).** Each output is head+tail truncated by
    :func:`truncate_tool_output` (reused unchanged — the AD-1148 boundary holds)
    at ``output_max_chars``, with the slices derived from that cap by
    :func:`_durable_head_tail` so retention is monotone in it.

    The whole blob is then shrunk from the tail: the LAST entries that still
    have a non-empty output have those outputs elided whole and marked. The
    elision *set* is chosen by arithmetic — each output's encoded size is
    measured once and subtracted from the overage — so the blob is re-serialized
    twice rather than once per elision. An exact one-at-a-time residual loop
    follows as a belt-and-braces backstop; it normally runs zero iterations.
    Both phases always take the last entry with a truthy output first, so the
    outcome is byte-identical to eliding one at a time, and earlier calls keep
    their outputs so a reader can see exactly where the budget ran out.

    ``output_chars`` is the length of the output AS RECEIVED and
    ``output_truncated`` is a bool, so all three cases are machine-
    distinguishable: a tool that returned nothing (``""`` / ``0`` / ``False``),
    a truncated output (marker / ``N`` / ``True``) and an elided output (``""``
    / ``N`` / ``True``). BF-760 (#1218): for a STRUCTURED tool result "as
    received" is already the BF-728 rendering, not what the tool returned, so
    this cannot be read as the original length for those.

    **BF-760 — ``source_chars``.** When the tool's own output was longer than
    what reached here, the entry carries ``source_chars`` with the tool's
    length, so "the tool returned this much" and "this is what the model saw"
    are separable. Absent when they are the same, which keeps every
    string-output blob byte-identical; readers version by key presence.

    **AD-1279 — ``error_signature``.** An error entry carries the fault's own
    identity, computed over the output BEFORE the truncation above. AD-1269
    keys a durable fault row on the untruncated error, so a reader that
    recomputed the digest from the persisted output got a different answer
    whenever the collapse rules in ``normalise_error`` shortened the retained
    head below its own bound -- and the fault could then never be matched back
    to the trace that would let it be retried (BF-855). Written only when
    ``is_error`` is True, so every non-error blob stays byte-identical, and
    readers version by key presence exactly as they do for ``source_chars``.
    The entry gains no second NAME: ``name`` remains what the model used, and
    the fault row still owns the canonical id.

    ``resolve_tool_id`` maps that observed name to its registered id, with the
    same shape and the same degradation contract as ``detect_tool_defect``'s.
    ``None`` signs against the observed name, which is what the detector does
    when there is no registry to ask.

    **AD-1240 — ``delivery``.** A result that was offloaded, promised by source
    path, recovered or refused delivery carries a content-free ``delivery``
    record (status, reference, retention) and its ``output`` is elided like any
    other elision, so the trace references the payload and never becomes a
    second copy of it. Absent for every other entry, so every legacy blob stays
    byte-identical; readers version by key presence, and strict traces never
    carry it.

    What this does NOT fix: a ``tool_trace_output_max_chars`` larger than
    ``tool_result_max_chars`` still cannot retain more than the context render,
    because only the LENGTH survives to here and not the value. Keeping the
    value is AD-1240's question (#1239, open) — the trace should reference an
    offloaded result rather than become a second copy of it, so a field holding
    the full text was deliberately not added.

    **Requests are never dropped.** If a fully-elided blob still exceeds
    ``blob_max_bytes`` it is returned anyway; losing call records to save bytes
    would regress the guarantee this AD is protecting. The caller inspects the
    returned length and logs.

    ``output_max_chars == 0`` disables output persistence entirely and yields a
    blob byte-identical to the pre-AD-1151 trace. ``blob_max_bytes == 0``
    disables the total cap.
    """
    if privacy_profile == "strict":
        strict_entries: list[dict[str, Any]] = []
        privacy = StrictEffectPrivacyProjector()
        call_counts: dict[str, int] = {}
        result_counts: dict[str, int] = {}
        for call in tool_calls:
            if type(call.id) is str:
                call_counts[call.id] = call_counts.get(call.id, 0) + 1
        for result in tool_results:
            if type(result.id) is str:
                result_counts[result.id] = result_counts.get(result.id, 0) + 1
        for call, occurrence, result in _join_strict_trace_results(
            tool_calls, tool_results
        ):
            correlation = None
            if result is not None:
                correlation = privacy.sanitize_diagnostic_correlation(
                    getattr(result, "effect_correlation", None)
                )
                if correlation is None and type(call.id) is str:
                    fallback = effect_correlations or {}
                    correlation = privacy.sanitize_diagnostic_correlation(
                        fallback.get((call.id, occurrence))
                    )
                    if (
                        correlation is None
                        and call_counts.get(call.id) == 1
                        and result_counts.get(call.id) == 1
                    ):
                        correlation = privacy.sanitize_diagnostic_correlation(
                            fallback.get(call.id)
                        )
            strict_entries.append(
                {
                    "tool_digest": privacy.tool_digest(str(call.name)),
                    "operation_id": correlation.operation_id if correlation else "",
                    "attempt_id": correlation.attempt_id if correlation else "",
                    "outcome": correlation.outcome if correlation else "failed",
                    "reason_code": (
                        correlation.reason_code
                        if correlation else "correlation_unavailable"
                    ),
                    "output_type": (
                        type(result.output).__name__ if result is not None else "none"
                    ),
                    "output_size": (
                        len(result.output)
                        if result is not None and isinstance(result.output, str)
                        else 0
                    ),
                    "is_error": result.is_error if result is not None else True,
                }
            )
        strict_blob = _encode_tool_trace(strict_entries)
        return strict_entries, strict_blob

    results_by_id: dict[str, ToolCallResult] = {}
    if output_max_chars > 0:
        for tcr in tool_results:
            # First result wins, so a (non-reachable) duplicate id resolves
            # deterministically to the earlier request's outcome.
            results_by_id.setdefault(tcr.id, tcr)

    entries: list[dict[str, Any]] = []
    canonical_by_observed: dict[str, str] = {}
    for call in tool_calls:
        entry: dict[str, Any] = asdict(call)
        tcr = results_by_id.get(call.id)
        if tcr is not None:
            # Coerce exactly as ``ToolCallResult.from_tool_result`` does. A
            # hand-built or adapter-bypassing result carrying ``None`` would
            # otherwise raise inside ``len()``, and the caller's outer
            # ``except`` would degrade the WHOLE trace to ``None`` — losing
            # every call record, which is precisely what "requests are never
            # dropped" forbids.
            raw = tcr.output
            original = raw if isinstance(raw, str) else str(raw) if raw is not None else ""
            # AD-1341 S2 (A3): reserve the origin notice truncate_tool_output adds for this text, so the durable
            # slices fill its content budget exactly and are not rounded down a second time.
            head_chars, tail_chars = _durable_head_tail(
                output_max_chars,
                len(original),
                notice_chars=len(_archive_origin_notice(original)),
            )
            bounded = truncate_tool_output(
                original,
                max_chars=output_max_chars,
                head_chars=head_chars,
                tail_chars=tail_chars,
            )
            delivery = delivery_trace(tcr)
            if delivery is not None:
                # AD-1240: a delivered result keeps the producer qualification and
                # signature below, but not a second copy of its payload: the
                # versioned reference states where the payload lives and for how
                # long, and the output field is elided like any other elision.
                bounded = ""
                entry["delivery"] = delivery
            entry["output"] = bounded
            entry["is_error"] = tcr.is_error
            entry["output_chars"] = len(original)
            entry["output_truncated"] = bounded != original
            # BF-760: what the TOOL returned, when that differs from what the
            # trace received. ``output_chars`` is the length as received, and
            # for a structured result "as received" is already the BF-728
            # context rendering -- so without this the trace asserts the tool
            # returned the rendered length and that nothing was lost. Emitted
            # only when it adds information, which keeps every string-output
            # blob byte-identical; readers version by key presence.
            source_chars = getattr(tcr, "source_chars", None)
            # ``type(...) is int`` rather than ``isinstance``: a hand-built
            # result or a double can carry a bool, which isinstance accepts and
            # the encoder then writes as ``true``. Negatives are rejected for
            # the same reason -- this key is a count or it is absent.
            if type(source_chars) is int and source_chars >= 0 and source_chars != len(original):
                entry["source_chars"] = source_chars
            if tcr.is_error is True:
                # AD-1279: the DETECTOR's coercion, deliberately not
                # ``original``. ``detect_tool_defect`` renders a non-string
                # output as ``str(raw)`` unconditionally, so a ``None`` output
                # signs as "None" there and would sign as "" here -- the two
                # would then disagree on exactly the malformed-result case the
                # comment above says is reachable. ``original`` is left alone:
                # it feeds ``output_chars`` and the persisted output.
                signed_text = raw if type(raw) is str else str(raw)
                # Coerced for the same reason ``original`` is: a hand-built
                # request can carry an unhashable name, and the cache lookup
                # below would raise where the pre-AD-1279 writer did not --
                # which "requests are never dropped" forbids.
                observed = call.name if type(call.name) is str else str(call.name)
                canonical = canonical_by_observed.get(observed)
                if canonical is None:
                    # Once per distinct name, so a 200-step trace does not
                    # resolve the same alias 200 times.
                    canonical = canonical_tool_id(observed, resolve_tool_id)
                    canonical_by_observed[observed] = canonical
                entry["error_signature"] = error_signature(
                    tool_id=canonical, error_text=signed_text,
                )
        entries.append(entry)

    blob = _encode_tool_trace(entries)
    if blob_max_bytes <= 0 or len(blob) <= blob_max_bytes:
        return entries, blob

    # DD-5: pick the elision set arithmetically. Eliding an entry replaces its
    # encoded ``output`` value with ``""`` (saving its encoded length minus the
    # two surviving quotes) and, when ``output_truncated`` was ``false``, flips
    # it to ``true`` (``false`` is one byte longer than ``true``). The encoder
    # is ASCII-only, so encoded character counts are byte counts and the
    # accounting is exact rather than approximate.
    #
    # Sizing each output once is O(total output chars); the previous
    # re-serialise-per-elision loop was O(calls x total chars) and blocked the
    # event loop for seconds at call counts reachable within the documented
    # ``max_iterations`` (<= 200) x ``PARALLEL_TOOL_CALLS_MAX`` (16) bounds.
    excess = len(blob) - blob_max_bytes
    victims: list[dict[str, Any]] = []
    saved = 0
    for entry in reversed(entries):
        if saved >= excess:
            break
        if not entry.get("output"):
            continue
        victims.append(entry)
        saved += len(json.dumps(entry["output"], default=str)) - 2
        if entry.get("output_truncated") is False:
            saved += 1

    if victims:
        for entry in victims:
            entry["output"] = ""
            entry["output_truncated"] = True
        blob = _encode_tool_trace(entries)

    # Residual backstop: exact, one at a time, same tail-first order. Normally
    # zero iterations — the accounting above is exact — but it keeps the byte
    # guarantee independent of that arithmetic staying exact.
    while len(blob) > blob_max_bytes:
        victim = next(
            (e for e in reversed(entries) if e.get("output")),
            None,
        )
        if victim is None:
            break
        victim["output"] = ""
        victim["output_truncated"] = True
        blob = _encode_tool_trace(entries)
    return entries, blob


def _encode_tool_trace(entries: list[dict[str, Any]]) -> bytes:
    """AD-1151: the one serialisation expression, shared by build + shrink.

    Byte-identical to the pre-AD-1151 expression in ``_persist_tool_trace`` so
    the ``output_max_chars == 0`` path stays a no-op on the wire.
    """
    return json.dumps(entries, sort_keys=True, default=str).encode("utf-8")


def partition_tool_uses(
    tool_uses: list[ToolUseBlock],
) -> tuple[list[int], list[int]]:
    """AD-1147 / DD-1: split one response's tool calls into parallel + sequential.

    Returns ``(parallel_indices, sequential_indices)`` — two ascending index
    lists into ``tool_uses`` that together cover every index exactly once, so
    the caller can reassemble results in request order (DD-2).

    A call joins the parallel set only when its tool id is a ``str`` present in
    :data:`PARALLEL_SAFE_TOOL_IDS`. Everything else — mutating tools, tools with
    an empty/absent id, and any id this build does not recognise — lands in the
    sequential set. The predicate is deliberately allowlist-shaped so that
    *unknown implies sequential*, never the reverse.
    """
    parallel: list[int] = []
    sequential: list[int] = []
    for index, use in enumerate(tool_uses):
        name = getattr(getattr(use, "tool_call", None), "name", None)
        if type(name) is str and name in PARALLEL_SAFE_TOOL_IDS:
            parallel.append(index)
        else:
            sequential.append(index)
    return parallel, sequential


def is_tier_1_tool_call(name: object, arguments: object) -> bool:
    """AD-1208: is this call tier 1 -- observation only -- on the AD-706c-2 ladder?

    One answer built from the two classifiers that already exist, re-deriving
    neither: a ``browser`` call is tier 1 exactly when the real
    ``classify_action`` says so, and any other tool exactly when its id is in
    :data:`PARALLEL_SAFE_TOOL_IDS`. Everything else is not. Only tier 1 is
    decided here; no gate consults this function.
    """
    if type(name) is not str:
        return False
    if name in PARALLEL_SAFE_TOOL_IDS:
        return True
    if name != "browser" or type(arguments) is not dict:
        return False
    action = arguments.get("action")
    if type(action) is not str:
        return False
    from probos.tools.browser.actions import classify_action

    try:
        return classify_action(None, action, arguments) == 1  # type: ignore[arg-type]
    except Exception:
        # Only the click family reads the session, and it is never tier 1; the
        # loop holds no session and must not create one (AD-1154 DD-10).
        logger.debug(
            "AD-1208: browser action %.32r needs a session to classify; the step "
            "counts toward max_iterations", action, exc_info=True,
        )
        return False


def _counts_toward_max_iterations(tool_uses: list[ToolUseBlock]) -> bool:
    """AD-1208: an armed step counts unless every call in it is tier 1."""
    if not tool_uses:
        return True
    for use in tool_uses:
        call = getattr(use, "tool_call", None)
        if not is_tier_1_tool_call(getattr(call, "name", None), getattr(call, "arguments", None)):
            return True
    return False


def _resolve_max_total_iterations(
    value: int | None, *, max_iterations: int, token_budget: int | None,
) -> int | None:
    """AD-1208: validate the tier-1 step backstop against its companions.

    None -- every caller but an armed conversational turn -- disables the
    exemption. A set value must be an int no smaller than an int
    ``max_iterations >= 1`` and must sit beside an int ``token_budget >= 1``,
    because the budget is what bounds the steps it stops counting.
    """
    if value is None:
        return None
    if (
        type(value) is not int
        or type(max_iterations) is not int
        or not 1 <= max_iterations <= value
    ):
        raise ValueError("agentic_loop_max_total_iterations_invalid")
    if type(token_budget) is not int or token_budget < 1:
        raise ValueError("agentic_loop_max_total_iterations_requires_token_budget")
    return value


def resolve_parallel_tool_settings(cfg: Any) -> dict[str, Any]:
    """AD-1147: read the parallel-tool settings off an ``AgenticLoopConfig``.

    Returns exactly the ``parallel_tool_calls_enabled`` /
    ``max_parallel_tool_calls`` keyword pair accepted by :class:`AgenticLoop`
    and ``NativeBuilderHarness``, so the construction sites cannot drift apart.
    Mirrors :func:`resolve_tool_result_bounds`.

    Synthetic and event-neutral runtimes build those objects without a real
    ``SystemConfig``, so a missing or ill-typed value degrades to the module
    default rather than failing construction (log-and-degrade tier). The
    degradation is fail-safe in both directions: a non-``bool`` enable flag
    resolves to OFF, and an out-of-range ceiling resolves to the default rather
    than to an unbounded fan-out.
    """
    enabled = getattr(cfg, "parallel_tool_calls_enabled", False)
    ceiling = getattr(cfg, "max_parallel_tool_calls", PARALLEL_TOOL_CALLS_DEFAULT)
    return {
        "parallel_tool_calls_enabled": enabled if type(enabled) is bool else False,
        "max_parallel_tool_calls": (
            ceiling
            if type(ceiling) is int and 1 <= ceiling <= PARALLEL_TOOL_CALLS_MAX
            else PARALLEL_TOOL_CALLS_DEFAULT
        ),
    }


def build_assistant_tool_call_message(
    content: str,
    tool_uses: list[ToolUseBlock],
) -> dict[str, Any]:
    """AD-1146: render an assistant turn that made tool calls in OpenAI wire shape.

    ``ToolCallRequest.arguments`` is a parsed ``dict`` (``llm_client`` runs
    ``json.loads`` on the way in), but the wire format expects ``arguments`` as
    a JSON **string** — re-serialise it here.

    Tier-2 log-and-degrade: a non-serialisable ``arguments`` mapping sends
    ``"{}"`` rather than aborting the iteration, so the assistant/tool
    correlation the provider validates stays intact.
    """
    tool_calls: list[dict[str, Any]] = []
    for use in tool_uses:
        call = use.tool_call
        try:
            arguments = json.dumps(call.arguments)
        except (TypeError, ValueError):
            logger.warning(
                "AD-1146: tool_call arguments for tool=%s id=%s are not "
                "JSON-serialisable; sending '{}' so the turn still round-trips",
                call.name,
                call.id,
            )
            arguments = "{}"
        tool_calls.append(
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": arguments},
            }
        )
    return {"role": "assistant", "content": content, "tool_calls": tool_calls}


def format_tool_result_content(
    result: ToolCallResult,
    *,
    max_chars: int = 0,
    head_chars: int = TOOL_RESULT_HEAD_CHARS,
    tail_chars: int = TOOL_RESULT_TAIL_CHARS,
    masker: SecretMasker | None = None,
) -> str:
    """Render the typed extension only at the message boundary, never in trace output.

    AD-1337 S6 (#1820): ``masker`` masks a delegation's evidence frame. The output was masked by the render seam.
    """
    delivery = result_delivery(result)
    if delivery is not None and delivery.status == "failed":
        # BF-946: in the loop a failed delivery reaches the message boundary only when
        # the run went on past it (``_delivery_stop``). The model is shown the bounded
        # code and, when the text fits ``max_chars``, a request to ask for less.
        return retry_delivery_error(delivery.code, max_chars)
    if delivery is not None:
        # AD-1240: a delivery is a complete, already-admitted frame; it is never
        # truncated, so one that no longer fits is refused rather than clipped.
        if max_chars > 0 and len(delivery.presentation) > max_chars:
            raise WorkspaceResultError("delivery_frame_too_large")
        return delivery.presentation
    if not isinstance(result, DelegatedToolCallResult):
        return truncate_tool_output(
            result.output, max_chars=max_chars, head_chars=head_chars, tail_chars=tail_chars,
        )
    if 0 < max_chars < len(MESSAGE_OMISSION_MARKER):
        return "!"
    if 0 < max_chars < 2 * (len(MESSAGE_OMISSION_MARKER) + 1):
        return MESSAGE_OMISSION_MARKER
    frame = masked_evidence_frame(
        masker, result.evidence, max_chars=max_chars // 2 if max_chars > 0 else 0,
    )
    if frame is None:
        frame = MESSAGE_OMISSION_MARKER + "\n"
    if max_chars <= 0:
        return frame + result.output
    remaining = max_chars - len(frame)
    # Zero means UNBOUNDED to the legacy truncator, not an empty allowance.
    legacy = truncate_tool_output(
        result.output, max_chars=remaining, head_chars=head_chars, tail_chars=tail_chars,
    ) if remaining > 0 else ""
    return frame + legacy


def build_tool_result_messages(
    result_blocks: list[ToolResultBlock],
    *,
    max_chars: int = 0,
    head_chars: int = TOOL_RESULT_HEAD_CHARS,
    tail_chars: int = TOOL_RESULT_TAIL_CHARS,
    masker: SecretMasker | None = None,
) -> list[dict[str, Any]]:
    """AD-1146: render tool results as ``role:"tool"`` entries.

    One entry per result, keyed by ``tool_call_id`` so the provider correlates
    each output back to the ``tool_calls`` id the assistant emitted. Order
    mirrors the assistant's ``tool_calls`` array.

    AD-1148: each result is bounded independently via
    :func:`truncate_tool_output`. ``max_chars=0`` (the default) is unbounded and
    leaves the content byte-identical to AD-1146.
    """
    return [
        {
            "role": "tool",
            "tool_call_id": trb.result.id,
            "content": format_tool_result_content(
                trb.result,
                masker=masker,
                max_chars=max_chars,
                head_chars=head_chars,
                tail_chars=tail_chars,
            ),
        }
        for trb in result_blocks
    ]


def _execution_response_charge(
    response: Any,
    *,
    messages: list[Any],
    budgeted: bool,
) -> tuple[int, str]:
    reported = int(getattr(response, "tokens_used", 0) or 0)
    if reported < 0 and budgeted:
        reported = 0
    if reported == 0 and _completion_is_non_empty(response):
        return _estimate_call_tokens(messages, response), TOKEN_SOURCE_ESTIMATED
    return reported, TOKEN_SOURCE_MEASURED


def _calibration_response_charge(
    response: Any,
    *,
    execution_charge: int,
    execution_source: str,
    budgeted: bool,
) -> tuple[int, str]:
    reported = int(getattr(response, "tokens_used", 0) or 0)
    if reported < 0 and not budgeted:
        return 0, "unavailable"
    return execution_charge, execution_source


def _charge_discarded_response(
    response: Any, *, messages: list[Any], result: "AgenticResult", token_sources: set[str],
) -> tuple[int, str]:
    """AD-1324: charge a response discarded by a floor re-issue; spend is spend."""
    charged = max(int(getattr(response, "tokens_used", 0) or 0), 0)
    if charged == 0 and _completion_is_non_empty(response):
        charged = _estimate_call_tokens(messages, response)
        source = TOKEN_SOURCE_ESTIMATED
    else:
        source = TOKEN_SOURCE_MEASURED
    token_sources.add(source)
    result.total_tokens += charged
    result.token_source = _token_source_label(token_sources)
    return charged, source


def _largest_group_tokens(messages: list[dict]) -> int:
    """AD-1142 / DD-4: estimated size of the largest single tool-call group.

    ``session_compactor.align_to_group_start`` preserves an AD-1146 group
    WHOLE, so the largest group is the floor below which compaction cannot
    shrink the tail. Reported in the still-over-threshold warning so an
    operator can tell whether the configured threshold is reachable at all or
    whether one turn's fan-out (up to ``PARALLEL_TOOL_CALLS_MAX`` results, each
    unbounded while ``tool_result_max_chars`` is 0) has made it unreachable.
    """
    largest = 0
    current = 0
    for message in messages:
        if type(message) is not dict:
            continue
        size = _estimate_context_tokens([message])
        if message.get("role") == "tool":
            current += size
        else:
            largest = max(largest, current)
            current = size
    return max(largest, current)


def resolve_event_correlation_settings(cfg: Any) -> dict[str, bool]:
    """Forward the shared setting only when armed, preserving legacy call shapes."""
    if getattr(cfg, "event_correlation_enabled", False) is True:
        return {"event_correlation_enabled": True}
    return {}


@dataclass
class AgenticResult:
    """AD-545: Outcome of an agentic loop run."""

    final_text: str = ""
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    iterations: int = 0
    total_tokens: int = 0
    stopped_reason: str = "complete"  # complete|max_iterations|token_budget|error
    error: str = ""
    # AD-1151 / DD-1: the tool outputs, in REQUEST order, correlated to
    # ``tool_calls`` by ``ToolCallResult.id``. Captured at the loop so both
    # construction sites (agentic_dispatch and native_builder) can reach them;
    # AD-1148 bounding is applied strictly later and only to message content.
    #
    # BF-728/BF-760: these are NOT the tool's untruncated outputs for a
    # STRUCTURED result. ``ToolCallResult.from_tool_result`` renders those
    # shape-first at ``tool_result_max_chars`` before they reach here, so what
    # lands is the context rendering; ``ToolCallResult.source_chars`` carries
    # how long the tool's own output was. A string result IS untouched.
    # Appended last and defaulted so the two zero-argument construction sites
    # keep working.
    tool_results: list[ToolCallResult] = field(default_factory=list)
    # BF-680: provenance of ``total_tokens`` — ``measured`` when every
    # accumulation came from provider-reported usage, ``estimated`` when every
    # one was a client-side substitute for an absent report, ``mixed`` when both
    # occurred in the same run. An estimate must never be read as a
    # measurement, and ``total_tokens`` is a single int with no room to say so.
    # Appended last and defaulted, under the same rule AD-1151 used, so existing
    # field ordering and both zero-argument construction sites are untouched.
    token_source: str = TOKEN_SOURCE_MEASURED
    # AD-1324 amendment 4: why an armed run stopped on a tier decision or call failure; None unarmed.
    # Class-level default so dataclass fields()/asdict() (and the unarmed golden) are unchanged;
    # the armed terminal sets it per instance.
    tier_stop: ClassVar[TierStop | None] = None
    completion_spends: ClassVar[tuple[Any, ...]] = ()


_BUDGET_SOURCE_WORDING: dict[str, str] = {
    TOKEN_SOURCE_MEASURED: "provider-measured usage",
    TOKEN_SOURCE_ESTIMATED: "estimated, not measured",
    TOKEN_SOURCE_MIXED: "a mix of provider measurements and estimates",
}
# From this fraction up the note says the budget is nearly spent.
_BUDGET_SEVERE_FRACTION = 0.8
_BUDGET_NOTE_OPTIONS = (
    "Choose one of two options: finish now within the remaining budget, or "
    "stop and report the partial work done so far."
)
_BUDGET_NOTE_STANDARD = (
    "Budget notice: this turn has used {spent:,} of its {budget:,}-token budget "
    "({percent} crossed; {source}), leaving {remaining:,} tokens. "
)
_BUDGET_NOTE_SEVERE = (
    "Budget notice: the turn budget is nearly spent. This turn has used "
    "{spent:,} of its {budget:,}-token budget ({percent} crossed; {source}), "
    "leaving {remaining:,} tokens. "
)


def _budget_threshold_crossed(spent: int, budget: int, fraction: float) -> bool:
    numerator, denominator = Decimal(str(fraction)).as_integer_ratio()
    return spent * denominator >= budget * numerator


class AgenticBudgetAwarenessState:
    """AD-1320 (#1475): transient threshold awareness for one conversational turn.

    Presentation state only: it never counts, charges or enforces tokens.
    ``TurnCostBudget`` owns it for the turn's lifetime and shares the one
    object by reference across every AD-1164 pass; the loop supplies the
    authoritative cumulative spend after each charged response.
    """

    def __init__(self, total_turn_budget: int, thresholds: tuple[float, ...]) -> None:
        if type(total_turn_budget) is not int or total_turn_budget < 1:
            raise ValueError("total_turn_budget must be an int >= 1")
        if type(thresholds) is not tuple or not thresholds:
            raise ValueError("thresholds must be a non-empty tuple")
        previous = 0.0
        for fraction in thresholds:
            if (
                type(fraction) is not float
                or not math.isfinite(fraction)
                or not 0.0 < fraction < 1.0
                or fraction <= previous
            ):
                raise ValueError(
                    "thresholds must be strictly ascending floats inside (0, 1)"
                )
            previous = fraction
        self._total = total_turn_budget
        self._thresholds = thresholds
        self._used: set[float] = set()
        self._current_threshold: float | None = None
        self._current_note: str | None = None
        self._current_spent: int | None = None
        self._sources: set[str] = set()
        self._transitions = 0

    @property
    def total_turn_budget(self) -> int:
        return self._total

    @property
    def thresholds(self) -> tuple[float, ...]:
        return self._thresholds

    @property
    def used_thresholds(self) -> frozenset[float]:
        return frozenset(self._used)

    @property
    def current_threshold(self) -> float | None:
        return self._current_threshold

    @property
    def current_note(self) -> str | None:
        return self._current_note

    @property
    def current_spent(self) -> int | None:
        return self._current_spent

    @property
    def current_remaining(self) -> int | None:
        if self._current_spent is None:
            return None
        return max(self._total - self._current_spent, 0)

    @property
    def transition_count(self) -> int:
        return self._transitions

    def extend_total(self, tokens: int) -> None:
        """AD-1323: the turn's one extension raised the total; re-arm the thresholds.

        Presentation state only. Used thresholds and the current note are
        cleared because they described the old ceiling; the transition count
        and token sources are history and stay.
        """
        if type(tokens) is not int or tokens < 1:
            return
        self._total += tokens
        self._used.clear()
        self._current_threshold = None
        self._current_note = None
        self._current_spent = None

    def observe_response(self, cumulative_spent: int, token_source: str) -> bool:
        """Fold one charged response in; True when the current note changed.

        Every newly crossed threshold becomes used, but only the most severe
        one is presented, so one response makes at most one transition.
        """
        if token_source in _BUDGET_SOURCE_WORDING:
            self._sources.add(token_source)
        if type(cumulative_spent) is not int or cumulative_spent < 0:
            return False
        crossed = [
            fraction for fraction in self._thresholds
            if fraction not in self._used
            and _budget_threshold_crossed(cumulative_spent, self._total, fraction)
        ]
        if not crossed:
            return False
        self._used.update(crossed)
        severe = crossed[-1]
        label = _token_source_label(self._sources) if self._sources else TOKEN_SOURCE_ESTIMATED
        template = (
            _BUDGET_NOTE_SEVERE if severe >= _BUDGET_SEVERE_FRACTION
            else _BUDGET_NOTE_STANDARD
        )
        self._current_threshold = severe
        self._current_spent = cumulative_spent
        self._current_note = template.format(
            spent=cumulative_spent,
            budget=self._total,
            percent=f"{severe * 100:g}%",
            source=_BUDGET_SOURCE_WORDING[label],
            remaining=max(self._total - cumulative_spent, 0),
        ) + _BUDGET_NOTE_OPTIONS
        self._transitions += 1
        return True


@dataclass(frozen=True)
class PresentedToolResult:
    tool_call_id: str
    tool_name: str
    output: str


def _open_delivery_run(
    owner: WorkspaceResults | None,
    context: Mapping[str, Any],
    settings: DeliverySettings,
    *,
    strict: bool,
) -> DeliveryRun | None:
    """AD-1240: one run's delivery state, or ``None`` for legacy delivery.

    ``None`` is every loop that was never given an owner, and every strict-profile
    run: the strict profile keeps legacy delivery (no capture, no offload, no
    source promise), so its trace and event bytes are those of the loop before
    AD-1240. A loop that was given an owner says so once, at INFO and without
    content, so the deferral is visible.
    """
    if owner is None:
        return None
    if strict:
        logger.info(
            "AD-1240: workspace result delivery is not offered under the strict "
            "effect profile; this run keeps legacy tool-result delivery",
        )
        return None
    access = context.get("_workspace_delivery")
    return DeliveryRun(
        owner,
        access if type(access) is DeliveryAccess else None,
        str(context.get("agent_id") or "<unknown>"),
        context.get("department", "engineering"),
        context.get("rank", "ensign"),
        settings,
    )


def _executed_outcomes(
    tool_uses: list[ToolUseBlock],
    results: list[ToolCallResult | InvocationRefusal],
) -> tuple[list[ToolUseBlock], list[ToolCallResult]]:
    """AD-1240 R2-1: the issued requests that produced an outcome, and those outcomes.

    ``results`` stays positionally aligned with ``tool_uses``: a refused request
    keeps its slot. This is where outcomes are consumed, so a refusal (a control
    record, never an outcome) is filtered out here, and the two returned lists
    stay aligned with each other.
    """
    pairs = [
        (use, item)
        for use, item in zip(tool_uses, results, strict=True)
        if isinstance(item, ToolCallResult)
    ]
    return [use for use, _ in pairs], [item for _, item in pairs]


def _continues_after_failed_delivery(use: ToolUseBlock, code: str) -> bool:
    """BF-946: whether the run goes on past a failed delivery of ``use``'s result.

    A read-only (tier-1) call does, as ``is_tier_1_tool_call`` judges it: its result
    promised nothing, and asking again cannot repeat an effect. So does a recovery read over the per-read bound
    (``recovery_slice_too_large``): its promise, reader and artifact are unchanged,
    and the same path read over a smaller range is served. The native readers are
    not tier 1, so every other failed recovery or source read still ends the run.
    """
    return code == "recovery_slice_too_large" or is_tier_1_tool_call(use.tool_call.name, use.tool_call.arguments)


def _delivery_stop(
    tool_uses: list[ToolUseBlock], results: list[ToolCallResult | InvocationRefusal], max_chars: int,
) -> tuple[str, str] | None:
    """AD-1240: the ``(code, text)`` that ends the run, or ``None`` to continue.

    A refused request (R2-1) ends the run: no further model request can honestly
    follow it. So does a result whose delivery failed, unless
    ``_continues_after_failed_delivery`` lets the run go on (BF-946); the model is
    then shown the failure and may ask again for less. ``results`` is aligned with
    ``tool_uses`` and in request order.
    """
    for use, item in zip(tool_uses, results, strict=True):
        if isinstance(item, InvocationRefusal):
            return item.code, safe_delivery_error(item.code, max_chars)
        delivery = result_delivery(item)
        if (
            delivery is not None and delivery.status == "failed"
            and not _continues_after_failed_delivery(use, delivery.code)
        ):
            # ``ResultDelivery`` validates that a failed delivery carries its code.
            return delivery.code, delivery.presentation
    return None


def _offered_tool_names(
    tools: list[dict[str, Any]] | None,
    also_offered: Callable[[], frozenset[str]] | None,
    agent_id: str,
) -> frozenset[str]:
    """BF-965 (#1796): the names one step may call, matched later by exact string.

    The ``function.name`` of each definition in the request that produced the
    response, plus the AD-1189 loadable names when ``also_offered`` is set. A
    failing ``also_offered`` costs the loadable names, never the offer.
    """
    names: set[str] = set()
    for definition in tools or ():
        function = definition.get("function") if isinstance(definition, dict) else None
        name = function.get("name") if isinstance(function, dict) else None
        if isinstance(name, str) and name:
            names.add(name)
    if also_offered is None:
        return frozenset(names)
    try:
        loadable = frozenset(name for name in also_offered() if type(name) is str)
    except Exception:
        logger.warning(
            "BF-965: the loadable tool names for agent %s could not be read; this "
            "step admits only the tools its request offered", agent_id[:12], exc_info=True,
        )
        loadable = frozenset()
    return frozenset(names) | loadable


def _observe_completion_spend(
    observer: Any,
    result: AgenticResult,
    spends: list[Any],
    request: LLMRequest,
    response: LLMResponse,
    decision: Any,
    charged_total: int,
    charged_source: str,
) -> None:
    if observer is None:
        return
    try:
        snapshot = observer(
            request,
            response,
            decision,
            charged_total,
            charged_source,
        )
        if snapshot is not None:
            spends.append(snapshot)
            result.completion_spends = tuple(spends)
    except Exception:
        logger.warning(
            "AD-1325: completion spend observation failed; the model response "
            "continues with no snapshot for this call",
            exc_info=True,
        )


class AgenticLoop:
    """Multi-turn agentic tool-calling loop."""

    # AD-1240: the workspace-results owner, a data descriptor rather than a binder
    # method, so wiring an owner after construction adds no method here (the AD-1324
    # ceiling stands). It reads ``None`` until one is assigned and refuses every
    # assignment once ``run()`` has begun.
    workspace_results = WorkspaceResultsSlot()
    # AD-1337 S3 (#1560): the render seam's masker, the one this loop's executor masks with. A data descriptor like
    # ``workspace_results`` and for the same reason: assigned after construction, so the constructor keywords the
    # AD-1152 golden pins are unchanged. None (the default) masks nothing.
    secret_masker = SecretMaskerSlot()
    # AD-1332 S2 (#1535): the per-turn net diff's tracker (turn_diff.py), a data descriptor for the same reason. None
    # (the default, every caller but the native build) records nothing.
    turn_diff = TurnDiffSlot()

    def __init__(
        self,
        *,
        llm_client: "BaseLLMClient",
        tool_executor: "ToolExecutor",
        max_iterations: int = AGENTIC_MAX_ITERATIONS,
        token_budget: int | None = None,
        event_emit_fn: Callable | None = None,
        tier: str = AGENTIC_DEFAULT_TIER,
        compactor: Any | None = None,
        compaction_threshold: int | None = None,
        structured_tool_messages: bool = False,
        tool_result_max_chars: int = 0,
        tool_result_head_chars: int = TOOL_RESULT_HEAD_CHARS,
        tool_result_tail_chars: int = TOOL_RESULT_TAIL_CHARS,
        parallel_tool_calls_enabled: bool = False,
        max_parallel_tool_calls: int = PARALLEL_TOOL_CALLS_DEFAULT,
        priority: Any | None = None,
        refresh_tools: Callable[[], list[dict] | None] | None = None,
        event_correlation_enabled: bool = False,
        on_model_request_presented: Callable[
            [LLMRequest, tuple[PresentedToolResult, ...]], Awaitable[None]
        ] | None = None,
        max_total_iterations: int | None = None,
        budget_awareness_state: AgenticBudgetAwarenessState | None = None,
        inner_loop_hook: "InnerLoopHook | None" = None,
        tier_controller: Any | None = None,
        spend_observer: Callable[
            [LLMRequest, LLMResponse, Any, int, str], Any
        ] | None = None,
        workspace_results: WorkspaceResults | None = None,
        also_offered: Callable[[], frozenset[str]] | None = None,
    ) -> None:
        self._llm = llm_client
        self._executor = tool_executor
        self._max_iter = max_iterations
        self._budget = token_budget
        # AD-1208: armed (not None), an iteration whose every call is tier 1
        # (is_tier_1_tool_call) is not counted toward ``max_iterations`` and this
        # bounds all iterations instead. Only meaningful beside a token budget, which
        # is what bounds that work, so the pair is checked here (Fail Fast). None --
        # every caller but the armed DM turn -- is the AD-545 count verbatim.
        self._max_total_iter = _resolve_max_total_iterations(
            max_total_iterations, max_iterations=max_iterations, token_budget=token_budget,
        )
        self._emit = event_emit_fn
        self._tier = tier
        self._compactor = compactor
        self._compaction_threshold = compaction_threshold
        # BF-731: the LLM lane this loop's calls belong in. AD-637f classifies a
        # Captain message as Priority.CRITICAL so it gets the reserved
        # interactive slots, but that classification was only applied on the
        # non-agentic path (cognitive_agent.py). Every call from here defaulted
        # to NORMAL, so turning on dm_agentic silently moved the Captain into
        # the shared background lane behind all proactive cognition. Measured
        # 2026-08-08: an 11s wait for the first slot against ~1s on a direct
        # probe of the same proxy, which left too little of the promotion
        # budget for a second iteration.
        #
        # None means "say nothing", NOT "say NORMAL": the kwarg is then never
        # passed, so every existing caller and every test double whose
        # ``complete`` does not accept ``priority`` is byte-identical.
        self._priority = priority
        # AD-1146: when True, emit the provider's real multi-turn message array
        # (assistant.tool_calls + role:"tool" results) instead of flattening the
        # transcript into one prompt string. Default-OFF — the flattened path is
        # byte-identical to AD-545.
        self._structured_tool_messages = structured_tool_messages
        # AD-1148: per-result bound applied where a tool result becomes message
        # content. 0 = unbounded (default-OFF), so message content is
        # byte-identical until an operator opts in.
        self._tool_result_max_chars = tool_result_max_chars
        self._tool_result_head_chars = tool_result_head_chars
        self._tool_result_tail_chars = tool_result_tail_chars
        # AD-1147: fan the read-only allowlist out concurrently within a single
        # LLM response. Default-OFF — with the flag off the AD-545 sequential
        # loop runs verbatim.
        self._parallel_tool_calls_enabled = parallel_tool_calls_enabled
        # A non-positive ceiling would make ``asyncio.Semaphore`` block forever,
        # so it is clamped once here rather than at the await.
        self._max_parallel_tool_calls = max(1, max_parallel_tool_calls)
        # BF-755: rebuilds the tool offer after an iteration that ran tools, so
        # a tool discovered mid-turn becomes callable in that turn. None (every
        # existing caller) means the offer is assembled once and never touched,
        # which is the AD-545 behaviour verbatim.
        self._refresh_tools = refresh_tools
        self._event_correlation_enabled = event_correlation_enabled
        self._on_model_request_presented = on_model_request_presented
        # AD-1320: inert without a token budget, which is what the thresholds
        # are fractions of and what supplies the spent-before-pass offset.
        self._awareness = budget_awareness_state if token_budget is not None else None
        self._awareness_offset = (
            max(budget_awareness_state.total_turn_budget - token_budget, 0)
            if self._awareness is not None and token_budget is not None else 0
        )
        self._tasks: set[asyncio.Task] = set()
        self._effect_handles: dict[str, EffectOperationHandle] = {}
        # AD-1322: the economic organ's inner-loop hook. None => every hook call
        # below is skipped and the loop is the AD-545 loop verbatim.
        self._inner_hook = inner_loop_hook
        self._spend_observer = spend_observer
        # AD-1324: the agent-chosen-tier controller. None => every tier branch below
        # is an ``is None`` check and the loop is unchanged.
        self._tier_ctl = (
            LoopTierSteps(tier_controller, estimate_context=_estimate_context_tokens, is_tier1=is_tier_1_tool_call)
            if tier_controller is not None else None
        )
        # BF-965: the AD-1189 names of withheld tools, shown only inside the load_tools
        # definition and admitted beside each request's offer. None (every caller
        # without an armed manifest) admits the request's offer alone.
        self._also_offered = also_offered
        # AD-1240: None (every caller that injects no owner) keeps legacy delivery.
        # The assignment goes through the slot, so an invalid owner is refused here.
        if workspace_results is not None:
            self.workspace_results = workspace_results

    def _hook_before_model_call(
        self, *, iteration: int, messages: list[Any], cumulative_tokens: int,
    ) -> str | None:
        """AD-1322: the economic block for the next request, or ``None``. Informs only."""
        hook = self._inner_hook
        if hook is None:
            return None
        try:
            block = hook.before_model_call(
                iteration=iteration,
                prompt_tokens_estimate=_estimate_context_tokens(messages),
                tier=self._tier,
                cumulative_tokens=cumulative_tokens,
            )
        except Exception:
            logger.warning(
                "AD-1322: inner-loop hook failed before a model call; the request "
                "goes out without an economic block", exc_info=True,
            )
            return None
        return block if type(block) is str and block else None

    def _hook_after_tools(
        self, *, iteration: int, tool_uses: list[Any], results: list[Any],
        cumulative_tokens: int,
    ) -> None:
        hook = self._inner_hook
        if hook is None:
            return
        try:
            hook.after_tools(
                iteration=iteration,
                tool_names=[u.tool_call.name for u in tool_uses],
                results_is_error=[bool(getattr(r, "is_error", False)) for r in results],
                cumulative_tokens=cumulative_tokens,
                arguments=[u.tool_call.arguments for u in tool_uses],
            )
        except Exception:
            logger.warning(
                "AD-1322: inner-loop hook failed after tool results; the loop "
                "continues unchanged", exc_info=True,
            )

    def _hook_signal(self, method: str, stopped_reason: str) -> None:
        hook = self._inner_hook
        if hook is None:
            return
        try:
            getattr(hook, method)(stopped_reason)
        except Exception:
            logger.warning(
                "AD-1322: inner-loop hook %s failed; the loop result is unchanged",
                method, exc_info=True,
            )

    def _hook_note_charge(self, cumulative_tokens: int) -> None:
        """AD-1322: tell the hook the cumulative charge synchronously, before any await."""
        hook = self._inner_hook
        if hook is None:
            return
        notify = getattr(hook, "note_charge", None)
        if not callable(notify):
            return
        try:
            notify(cumulative_tokens)
        except Exception:
            logger.warning(
                "AD-1322: inner-loop hook note_charge failed; the loop result is unchanged",
                exc_info=True,
            )

    def _hook_close(self, close_reason: str, final_tokens: int | None) -> None:
        """AD-1322: close the hook's pass with the loop's authoritative total charge."""
        hook = self._inner_hook
        if hook is None:
            return
        try:
            hook.close_run(close_reason, final_tokens)
        except Exception:
            logger.warning(
                "AD-1322: inner-loop hook close_run failed; the loop result is unchanged",
                exc_info=True,
            )

    async def run(
        self,
        *,
        system_prompt: str,
        user_message: str,
        tools: list[dict[str, Any]],
        context: dict[str, Any],
        on_run_started: Callable[[str], None] | None = None,
        repository_instructions: InstructionObservation | None = None,
        fault_capture: ToolFaultCapture | None = None,
    ) -> AgenticResult:
        """Run with one recording budget, restoring the parent scope on every exit."""
        # AD-1240: before any callback or await, so the owner can no longer be
        # assigned however this run ends.
        seal_workspace_results(self)
        if repository_instructions is not None and type(repository_instructions) is not InstructionObservation:
            raise TypeError("agentic repository guidance requires a typed observation")
        delegated_run_id = context.get("_delegated_child_run_id")
        run_id = (
            delegated_run_id
            if (
                getattr(self._executor, "protected_effects_enabled", False)
                and isinstance(delegated_run_id, str)
                and delegated_run_id
            )
            else uuid.uuid4().hex
            if self._event_correlation_enabled
            or getattr(self._executor, "protected_effects_enabled", False)
            else None
        )
        self._effect_handles.clear()
        run_context = {
            **context,
            "_agentic_run_id": (
                run_id if run_id is not None
                else context.get("_agentic_run_id") or uuid.uuid4().hex
            ),
        }
        if on_run_started is not None:
            observer_run_id = recording_identity(run_context["_agentic_run_id"])
            if observer_run_id is not None:
                try:
                    observed = on_run_started(observer_run_id)
                    if observed is not None:
                        if type(observed) is CoroutineType:
                            observed.close()
                        logger.warning(
                            "AD-1224: run-start observer returned an invalid result; "
                            "diagnostic association may be unavailable while execution continues",
                        )
                except Exception:
                    logger.warning(
                        "AD-1224: run-start observer failed; diagnostic association "
                        "may be unavailable while execution continues",
                    )
        with tool_recording_scope():
            hook_close_reason = "error"
            hook_final_tokens: int | None = None
            delivery_run: DeliveryRun | None = None
            try:
                # AD-1240: this run's delivery state, closed on every exit below.
                delivery_run = _open_delivery_run(
                    self.workspace_results, run_context,
                    DeliverySettings(
                        self._tool_result_max_chars, self._tool_result_head_chars,
                        self._tool_result_tail_chars, self._max_iter,
                    ),
                    strict=bool(getattr(self._executor, "protected_effects_enabled", False)),
                )
                result = await self._run_scoped(
                    system_prompt=system_prompt, user_message=user_message,
                    tools=tools, context=run_context,
                    **({"run_id": run_id} if run_id is not None else {}),
                    **(
                        {"repository_instructions": repository_instructions}
                        if repository_instructions is not None else {}
                    ),
                    **({"fault_capture": fault_capture} if fault_capture is not None else {}),
                    **({"delivery_run": delivery_run} if delivery_run is not None else {}),
                )
                hook_close_reason = str(getattr(result, "stopped_reason", "") or "")
                hook_final_tokens = getattr(result, "total_tokens", None)
                return result
            finally:
                if delivery_run is not None:
                    delivery_run.close()
                self._hook_close(hook_close_reason, hook_final_tokens)

    async def _run_scoped(
        self,
        *,
        system_prompt: str,
        user_message: str,
        tools: list[dict[str, Any]],
        context: dict[str, Any],
        run_id: str | None = None,
        repository_instructions: InstructionObservation | None = None,
        fault_capture: ToolFaultCapture | None = None,
        delivery_run: DeliveryRun | None = None,
    ) -> AgenticResult:
        """Run the agentic loop until completion or limit reached.

        AD-545 mechanics:
        1. Send system_prompt + user_message + tool definitions to LLM.
        2. Parse response into ContentBlock list.
        3. For each ToolUseBlock: execute via ToolExecutor, collect result.
        4. If response is TextBlock-only with no tool calls -> done.
        5. Else append assistant + tool results, send back to LLM.
        6. Repeat from step 2.

        Exit on max_iterations / token_budget / unrecoverable error.
    Ordinary execution failures become AgenticResult errors; cancellation
    and other lifecycle exceptions propagate to the run owner.
        """
        result = AgenticResult()
        completion_spends: list[Any] = []
        if self._spend_observer is not None:
            result.completion_spends = ()
        instruction_state = repository_instructions or InstructionObservation()
        # AD-1337 S6 (#1820): the prompt is built on each turn; guidance whose observation and known values did not
        # change is not masked again.
        guidance_mask = KeptRouteText(self.secret_masker, route="repository_instructions")
        messages: list[dict] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]
        agent_id = str(context.get("agent_id", "<unknown>"))
        tool_id_history: list[str] = []
        # BF-680: every accumulation records where its number came from, so the
        # run can report one honest label instead of silently blending a
        # provider measurement with a client-side estimate.
        token_sources: set[str] = set()
        estimated_iterations = 0
        # BF-697: the newest assistant turn that actually said something. The
        # ``max_iterations`` exit below is the only one that can be reached
        # after real work, and it has no ``response`` in scope to recover text
        # from, so it is carried here. Initialised before the loop because
        # ``self._max_iter`` may be 0, in which case the exit is reached without
        # a single pass.
        last_assistant_text = ""
        web_frames = WebResultFrames()  # BF-1136: web text enters the history inside an untrusted-data frame.
        presentation_frames: list[
            tuple[dict[str, Any], tuple[PresentedToolResult, ...]]
        ] = []

        # AD-1208: the steps counted toward ``max_iterations`` while armed; unarmed
        # the ceiling IS max_iterations and nothing below reads this.
        counted_iterations = 0
        iteration_ceiling = (
            self._max_iter if self._max_total_iter is None else self._max_total_iter
        )
        # AD-1324 amendment 2: floor re-issues are outbound requests; they count against the same ceiling.
        redo_calls = 0
        for iteration in range(1, iteration_ceiling + 1):
            if iteration + redo_calls > iteration_ceiling:
                break
            result.iterations = iteration + redo_calls
            strict_events = getattr(
                self._executor, "protected_effects_enabled", False
            )
            self._fire_event(
                "AGENTIC_LOOP_ITERATION",
                (
                    StrictEffectPrivacyProjector().project_iteration(
                        agent_id=agent_id,
                        run_id=run_id,
                        iteration=iteration,
                        tool_ids=tuple(tool_id_history),
                        total_tokens=result.total_tokens,
                        token_source=result.token_source,
                    )
                    if strict_events
                    else {
                        "agent_id": agent_id,
                        "iteration": iteration,
                        "tools_used_so_far": list(tool_id_history),
                        "total_tokens": result.total_tokens,
                        **(
                            {"run_id": run_id, "token_source": result.token_source}
                            if run_id is not None else {}
                        ),
                    }
                ),
                strict=strict_events,
            )

            effective_system_prompt = append_repository_instructions(
                system_prompt, instruction_state, guidance_mask
            )
            messages[0] = {"role": "system", "content": effective_system_prompt}
            if delivery_run is not None and delivery_run.promised:
                # AD-1240: a promised source can only be recovered through the reader
                # the worked call names, so the offer carries exactly that reader.
                try:
                    tools = delivery_run.offer(tools)
                except Exception as exc:
                    code = exc.code if isinstance(exc, WorkspaceResultError) else "reader_unavailable"
                    logger.warning(
                        "AD-1240: the recovery reader is no longer offerable (%s) at "
                        "iteration=%d agent=%s; stopping with stopped_reason=error "
                        "rather than send a pointer the model cannot follow",
                        code, iteration, agent_id[:12],
                    )
                    result.stopped_reason = "error"
                    result.error = code
                    result.final_text = safe_delivery_error(code, delivery_run.settings.max_chars)
                    return result

            # Optional compaction (AD-547) before LLM call.
            #
            # AD-1142 / DD-3 — the trigger measures the WORKING-CONTEXT
            # OCCUPANCY of ``messages``, not ``result.total_tokens``. Cumulative
            # spend is never reset (it only ever accumulates, below), so
            # comparing it against the threshold LATCHED the trigger on
            # permanently: past the first crossing, every remaining iteration
            # paid an extra fast-tier call to re-summarise an already-summarised
            # list. Occupancy falls after a successful compaction, so the next
            # iteration does not re-fire. It is also the quantity the threshold
            # always meant — ``NativeSWEHarnessConfig.compaction_threshold_pct``
            # is wired as ``int(0.8 * 100_000)``, i.e. "80% of a 100K window".
            if (
                self._compactor is not None
                and self._compaction_threshold is not None
                and _estimate_context_tokens(messages)
                >= self._compaction_threshold
            ):
                # AD-1240: a delivered result's pointer is only usable while its group
                # is whole, so a compaction that would change one is not applied.
                protected = delivery_run is not None and bool(delivery_run.protected_groups)
                compacted = await self._compact_messages(
                    copy.deepcopy(messages) if protected else messages,
                    iteration=iteration, agent_id=agent_id,
                    **(
                        {"repository_system_prompt": effective_system_prompt}
                        if effective_system_prompt != system_prompt else {}
                    ),
                )
                if protected and not delivery_run.preserves_groups(compacted):
                    logger.warning(
                        "AD-1240: compaction would change an unconsumed workspace "
                        "recovery group at iteration=%d agent=%s; keeping the complete "
                        "uncompacted history so the pointer stays readable",
                        iteration, agent_id[:12],
                    )
                else:
                    messages = compacted
                # Guidance belongs to this run, not to a compactor summary.
                if messages and messages[0].get("role") == "system":
                    messages[0] = {"role": "system", "content": effective_system_prompt}
                else:
                    messages.insert(0, {"role": "system", "content": effective_system_prompt})

            # AD-1320: the current note is rebuilt from shared state each request and
            # only ever lives on the outbound system prompt -- never in ``messages``
            # (so compaction and token estimates are untouched), never from a
            # previous request's annotated prompt.
            request_system_prompt = effective_system_prompt
            if self._awareness is not None and self._awareness.current_note is not None:
                request_system_prompt = (
                    f"{effective_system_prompt}\n\n{self._awareness.current_note}"
                )
            # AD-1322: informs only; appended to the outbound prompt, never to ``messages``.
            if self._inner_hook is not None:
                economic_block = self._hook_before_model_call(
                    iteration=iteration, messages=messages,
                    cumulative_tokens=result.total_tokens,
                )
                if economic_block is not None:
                    request_system_prompt = f"{request_system_prompt}\n\n{economic_block}"

            # AD-1324: armed, the controller names this step's tier (and floor); its
            # block rides the outbound prompt only. Unarmed, ``_tier_extra`` is empty
            # and ``tier`` stays ``self._tier``.
            _tier_extra: dict[str, Any] = {}
            _guard_refusal = None
            _req_tier = self._tier
            tier_decision = None
            if self._tier_ctl is not None:
                _plan = self._tier_ctl.plan(messages, context, agent_id)
                if _plan.refusal is not None:
                    return self._tier_ctl.finish(result, _plan.refusal, None, None)
                tier_decision, _req_tier, _tier_extra = _plan.decision, _plan.tier, _plan.extra
                if _plan.block is not None:
                    request_system_prompt = f"{request_system_prompt}\n\n{_plan.block}"

            # AD-1146: when structured tool messages are enabled, hand the real
            # multi-turn array to the client (which posts it verbatim). The
            # system entry is EXCLUDED — ``_call_openai`` inserts
            # ``system_prompt`` at index 0 when absent, so including ours would
            # duplicate it. Otherwise fall back to the AD-545 flattened prompt.
            if self._structured_tool_messages:
                outbound = (
                    messages[1:]
                    if messages and messages[0].get("role") == "system"
                    else list(messages)
                )
                req = LLMRequest(
                    prompt="",
                    messages=outbound,
                    system_prompt=request_system_prompt,
                    tier=_req_tier,
                    tools=tools,
                    tool_choice="auto",
                    max_tokens=4096,
                    **_tier_extra,
                )
            else:
                # Assemble single-turn LLMRequest by packing the multi-turn
                # history into the prompt (AD-545 legacy shape).
                assembled_user_prompt = "\n\n".join(
                    f"[{m['role']}] {m['content']}" for m in messages[1:]
                )
                req = LLMRequest(
                    prompt=assembled_user_prompt,
                    system_prompt=request_system_prompt,
                    tier=_req_tier,
                    tools=tools,
                    tool_choice="auto",
                    max_tokens=4096,
                    **_tier_extra,
                )
            if self._tier_ctl is not None:
                _admit = self._tier_ctl.admit(req, tier_decision)
                if _admit is not None:
                    return self._tier_ctl.finish(result, _admit, tier_decision, req.id)
            try:
                request_snapshot = None
                presented_results: tuple[PresentedToolResult, ...] = ()
                if self._on_model_request_presented is not None:
                    request_snapshot = copy.deepcopy(req)
                    presented_results = tuple(
                        presented
                        for frame, presentations in presentation_frames
                        if frame in messages[1:]
                        for presented in presentations
                    )
                if self._priority is None:
                    response = await self._llm.complete(req)
                else:
                    response = await self._llm.complete(req, priority=self._priority)
            except Exception as exc:
                logger.warning(
                    "AD-545: LLM complete() failed at iteration=%d agent=%s; "
                    "stopping with stopped_reason=error",
                    iteration,
                    agent_id[:12],
                    exc_info=True,
                )
                if self._tier_ctl is not None:
                    return self._tier_ctl.call_failed(result, exc, tier_decision, req.id, redo=False)
                result.stopped_reason = "error"
                result.error = str(exc)
                return result
            if self._tier_ctl is not None:
                # AD-1324: strip the directive FIRST -- before token accounting, the
                # presentation ack, the budget-stop text, blocks and history -- so it
                # reaches none of them.
                from probos.cognitive.tier_policy import split_directive

                response, tier_parse = split_directive(response)
                verdict, redo, _guard_refusal = self._tier_ctl.guard(tier_decision, response)
                if verdict is GuardVerdict.REDO:
                    discarded_charge, discarded_source = _charge_discarded_response(
                        response, messages=messages, result=result, token_sources=token_sources,
                    )
                    _observe_completion_spend(
                        self._spend_observer,
                        result,
                        completion_spends,
                        req,
                        response,
                        tier_decision,
                        discarded_charge,
                        discarded_source,
                    )
                    self._hook_note_charge(result.total_tokens)
                    if self._budget is not None and result.total_tokens >= self._budget:
                        # The discarded answer is never offered, and no re-issue is dispatched.
                        return self._tier_ctl.finish(
                            result,
                            Refusal("token_budget", "", last_assistant_text, evidence="redo_blocked_token_budget"),
                            redo, req.id,
                        )
                    if iteration + redo_calls + 1 > iteration_ceiling:
                        # The re-issue would be one more outbound request than the run may make.
                        return self._tier_ctl.finish(
                            result,
                            Refusal("max_iterations", "", last_assistant_text, evidence="redo_blocked_iteration_limit"),
                            redo, req.id,
                        )
                    req = replace(
                        req,
                        id=uuid.uuid4().hex,
                        tier=redo.tier,
                        min_tier=redo.floor,
                        tier_choice_reason="floor_redo",
                    )
                    _admit = self._tier_ctl.admit(req, redo)
                    if _admit is not None:
                        return self._tier_ctl.finish(result, _admit, redo, req.id)
                    redo_calls += 1
                    result.iterations = iteration + redo_calls
                    try:
                        if self._on_model_request_presented is not None:
                            request_snapshot = copy.deepcopy(req)
                        if self._priority is None:
                            response = await self._llm.complete(req)
                        else:
                            response = await self._llm.complete(req, priority=self._priority)
                    except Exception as exc:
                        logger.warning(
                            "AD-1324: LLM complete() failed on the floor re-issue at iteration=%d "
                            "agent=%s; stopping with stopped_reason=error", iteration, agent_id[:12],
                            exc_info=True,
                        )
                        return self._tier_ctl.call_failed(result, exc, redo, req.id, redo=True)
                    response, tier_parse = split_directive(response)
                    tier_decision = redo
                    verdict, _none, _guard_refusal = self._tier_ctl.guard(redo, response, redo_pass=True)

            # BF-680: a provider-reported usage figure is TRUSTED verbatim; an
            # ABSENT one is substituted with a client-side estimate. AD-1190:
            # while a token_budget is active a negative figure, which would
            # subtract spend from it, is treated as absent. See
            # ``_completion_is_non_empty`` for why "absent" reaches this line
            # indistinguishable from "zero", and why the rule is written out
            # rather than inferred. Otherwise, when the provider does report
            # usage this branch is byte-identical to the AD-545 accumulation it
            # replaced.
            raw_reported = int(response.tokens_used or 0)
            if raw_reported < 0 and self._budget is not None:
                logger.warning(
                    "AD-1190: provider model=%r on tier=%s reported negative token "
                    "usage (%d) at iteration=%d agent=%s; treating it as absent, so "
                    "a non-empty completion is charged the BF-680 estimate (an "
                    "empty one 0) and token_budget stays enforceable instead of "
                    "being refunded.",
                    getattr(response, "model", ""),
                    self._tier,
                    raw_reported,
                    iteration,
                    agent_id[:12],
                )
            charged, charged_source = _execution_response_charge(
                response,
                messages=messages,
                budgeted=self._budget is not None,
            )
            if charged_source == TOKEN_SOURCE_ESTIMATED:
                token_sources.add(TOKEN_SOURCE_ESTIMATED)
                if estimated_iterations == 0:
                    # Once per run, not once per iteration: the provider either
                    # populates ``usage`` or it does not, so repeating this
                    # would be noise rather than signal.
                    logger.warning(
                        "BF-680: provider on tier=%s reported no token usage "
                        "for a non-empty completion at iteration=%d agent=%s; "
                        "charging a client-side estimate of %d tokens so "
                        "token_budget stays enforceable. This run's "
                        "total_tokens is an ESTIMATE (token_source=%s), not a "
                        "measurement, and must not be read as billing.",
                        self._tier,
                        iteration,
                        agent_id[:12],
                        charged,
                        TOKEN_SOURCE_ESTIMATED,
                    )
                estimated_iterations += 1
            elif charged_source == TOKEN_SOURCE_MEASURED:
                token_sources.add(TOKEN_SOURCE_MEASURED)
            result.total_tokens += charged
            if token_sources:
                result.token_source = _token_source_label(token_sources)
            calibration_charge, calibration_source = _calibration_response_charge(
                response,
                execution_charge=charged,
                execution_source=charged_source,
                budgeted=self._budget is not None,
            )
            _observe_completion_spend(
                self._spend_observer,
                result,
                completion_spends,
                req,
                response,
                tier_decision,
                calibration_charge,
                calibration_source,
            )
            self._hook_note_charge(result.total_tokens)
            if self._awareness is not None:
                self._awareness.observe_response(
                    self._awareness_offset + result.total_tokens, result.token_source,
                )

            if self._tier_ctl is not None:
                # AD-1324: the response was charged above. A guard fault or a missing exact
                # tier ends the run; nothing is retried lower and the response is not applied.
                _refusal = _guard_refusal or response_refusal(response, tier_decision)
                if _refusal is not None:
                    return self._tier_ctl.finish(
                        result, _refusal, tier_decision, getattr(response, "request_id", None) or req.id,
                    )

            if self._on_model_request_presented is not None:
                if getattr(response, "error", None) is not None:
                    logger.warning(
                        "Model request failed at iteration=%d agent=%s; "
                        "presentation remains unacknowledged and response processing stops",
                        iteration, agent_id[:12],
                    )
                    result.stopped_reason = "error"
                    result.error = "model_request_failed"
                    result.final_text = (
                        "The model request failed; this response was not applied."
                    )
                    return result
                try:
                    assert request_snapshot is not None
                    acknowledged = await self._on_model_request_presented(
                        request_snapshot, presented_results,
                    )
                    if acknowledged is not None:
                        if type(acknowledged) is CoroutineType:
                            acknowledged.close()
                        raise TypeError("model-request presentation callback must return None")
                except Exception as exc:
                    logger.error(
                        "Model-request presentation acknowledgement failed (%s) "
                        "at iteration=%d agent=%s; stopping before applying this response",
                        type(exc).__name__, iteration, agent_id[:12],
                        exc_info=True,
                    )
                    result.stopped_reason = "error"
                    result.error = "model_request_presentation_failed"
                    result.final_text = (
                        "Model context presentation failed; stopping before "
                        "this response is applied."
                    )
                    return result

            # AD-1208: armed (max_total_iterations set), a response with no tool call and
            # non-whitespace answer text (the joined text blocks, else response.content: what
            # the completion path returns) is complete even past the budget. An empty or
            # whitespace-only one, like one with calls pending, keeps the "token_budget" stop,
            # so the DM turn gives its no-work statement and makes no further model call. No
            # other caller sets the keyword (native_builder, crew children, AD-1190 trees), so
            # theirs is unchanged.
            if self._budget is not None and result.total_tokens >= self._budget and not (
                self._max_total_iter is not None
                and not any(isinstance(b, ToolUseBlock) for b in response.content_blocks)
                and _completion_is_non_empty(response)
            ):
                result.stopped_reason = "token_budget"
                for block in response.content_blocks:
                    if isinstance(block, TextBlock):
                        result.final_text = block.text
                        break
                else:
                    result.final_text = response.content or ""
                return result

            blocks = list(response.content_blocks) or [
                TextBlock(text=response.content or "")
            ]
            tool_uses = [b for b in blocks if isinstance(b, ToolUseBlock)]

            group_start = len(messages)
            assistant_text = "\n".join(
                b.text for b in blocks if isinstance(b, TextBlock)
            )
            assistant_content = assistant_text or response.content or ""
            # BF-697: retain the last turn that produced text. A tool-calling
            # turn often carries none, and overwriting with "" there would erase
            # the reasoning the agent last stated — the very thing the exit
            # needs to report. Never substituted: a run in which the model never
            # spoke reports nothing rather than inventing a closing line.
            if assistant_content:
                last_assistant_text = assistant_content
            # AD-1146: an assistant turn that made tool calls must carry them so
            # the provider can correlate the role:"tool" results that follow.
            if self._structured_tool_messages and tool_uses:
                messages.append(
                    build_assistant_tool_call_message(assistant_content, tool_uses)
                )
            else:
                messages.append(
                    {"role": "assistant", "content": assistant_content}
                )

            if not tool_uses:
                result.final_text = assistant_text or response.content or ""
                result.stopped_reason = "complete"
                self._hook_signal("finished", "complete")
                return result

            # AD-1240 D2: the model requests this run may still make after this step. Delivery
            # needs two (read the stored result back, then answer), so the figure must follow
            # BOTH AD-1208 ceilings and net out AD-1324 floor re-issues: tier-1 steps inflate
            # ``iteration`` without counting toward ``max_iterations``, and armed, the recovery
            # read is not tier 1 and does count.
            delivery_remaining = iteration_ceiling - iteration - redo_calls
            if self._max_total_iter is not None:
                delivery_remaining = min(
                    delivery_remaining,
                    self._max_iter - counted_iterations - (1 if _counts_toward_max_iterations(tool_uses) else 0),
                )
            # BF-965 (#1796): the names this step may call are the offer of the request that
            # produced the response (an AD-1324 floor re-issue keeps its tools), with the
            # AD-1189 loadable names; read once per step, matched exactly.
            offered = _offered_tool_names(req.tools, self._also_offered, agent_id)
            tool_results = await self._execute_tool_uses(
                tool_uses,
                offered=offered,
                agent_id=agent_id,
                iteration=iteration,
                context=context,
                **({"run_id": run_id} if run_id is not None else {}),
                **({"fault_capture": fault_capture} if fault_capture is not None else {}),
                **(
                    {"delivery_run": delivery_run, "delivery_remaining": delivery_remaining}
                    if delivery_run is not None else {}
                ),
            )
            for tool_result in tool_results:
                if isinstance(tool_result, InstructionToolCallResult) and not tool_result.is_error:
                    instruction_state = merge_instruction_observations(
                        instruction_state, tool_result.repository_instructions,
                    )
            # AD-1240 R2-1: a request refused before it was invoked keeps its slot in
            # ``tool_results`` so the lists stay positionally aligned with
            # ``tool_uses``; it is a control record, not an outcome, so it is
            # filtered out wherever outcomes are consumed below.
            executed_uses, outcomes = _executed_outcomes(tool_uses, tool_results)
            # DD-2: ``_execute_tool_uses`` returns results in REQUEST order
            # regardless of completion order, so these three lists stay aligned
            # with the assistant turn's ``tool_calls`` array (AD-1146).
            tool_result_blocks = [
                ToolResultBlock(result=tcr) for tcr in outcomes
            ]
            for use in tool_uses:
                result.tool_calls.append(use.tool_call)
                tool_id_history.append(use.tool_call.name)
            if outcomes:
                self._hook_after_tools(
                    iteration=iteration, tool_uses=executed_uses, results=outcomes,
                    cumulative_tokens=result.total_tokens,
                )
            if self._tier_ctl is not None and outcomes:
                self._tier_ctl.observe(tier_decision, tier_parse, executed_uses, outcomes, messages)
            # AD-1151 / DD-1: capture the outputs alongside the requests,
            # before AD-1148 bounding is applied to message content below.
            # BF-760 (#1218): these are NOT the tool's full outputs for a STRUCTURED
            # result. BF-728 renders at ``from_tool_result``, upstream of here,
            # so the trace records the rendered value and its ``output_chars``
            # measures that rather than what the tool returned. A string output
            # is untouched by that path and does arrive whole.
            result.tool_results.extend(outcomes)
            # AD-1240: a refused request (R2-1) or a result whose delivery failed ends
            # the run, selected by request order, except a failed delivery that
            # ``_continues_after_failed_delivery`` lets the run go on past (BF-946); the
            # model is shown it. The issued request stays in ``tool_calls``;
            # ``tool_results`` holds genuine outcomes only. When the run ends, no further
            # model request is made and the reply is only the bounded code.
            if delivery_run is not None:
                stop = _delivery_stop(tool_uses, tool_results, delivery_run.settings.max_chars)
                if stop is not None:
                    result.stopped_reason = "error"
                    result.error, result.final_text = stop
                    return result

            # AD-1146: structured results are individually correlated by
            # ``tool_call_id``; the legacy path folds them into one user turn.
            # AD-1148 bounds each result identically on both paths — DD-5 puts
            # the cap at the point of entry so every tool is covered uniformly,
            # and DD-4 makes no exception for ``is_error`` results.
            if self._structured_tool_messages:
                result_messages = build_tool_result_messages(
                    tool_result_blocks, masker=self.secret_masker,
                    max_chars=self._tool_result_max_chars,
                    head_chars=self._tool_result_head_chars,
                    tail_chars=self._tool_result_tail_chars,
                )
                # BF-1136: framed after the AD-1148 bound, so no cut can take a part of the frame.
                # AD-1333 (#1537): the ship's line about a script's granted calls comes after the bound as well.
                shown_messages = [
                    {
                        **message,
                        "content": web_frames.frame(use, tool_result, message["content"]) + tool_result.ship_line,
                    }
                    for use, tool_result, message in zip(
                        executed_uses, outcomes, result_messages, strict=True,
                    )
                ]
                messages.extend(shown_messages)
                if self._on_model_request_presented is not None:
                    for use, tool_result, bare, shown in zip(
                        executed_uses, outcomes, result_messages, shown_messages, strict=True,
                    ):
                        if (
                            not tool_result.is_error
                            # BF-1136: the bare text is compared; the framed message is what the history holds.
                            and bare.get("content") == tool_result.output
                            # AD-1240: an offloaded, source or recovered presentation is a
                            # pointer or a slice, never what an acknowledgement compares.
                            and result_delivery(tool_result) is None
                        ):
                            presentation_frames.append((
                                dict(shown),
                                (PresentedToolResult(
                                    tool_result.id,
                                    use.tool_call.name,
                                    tool_result.output,
                                ),),
                            ))
            else:
                tool_result_text = "\n\n".join(
                    f"[tool_result:{trb.result.id} error={trb.result.is_error}]\n"
                    + web_frames.frame(use, trb.result, (
                        format_tool_result_content(
                            trb.result, masker=self.secret_masker,
                            max_chars=self._tool_result_max_chars,
                            head_chars=self._tool_result_head_chars,
                            tail_chars=self._tool_result_tail_chars,
                        )
                        if isinstance(trb.result, DelegatedToolCallResult)
                        or result_delivery(trb.result) is not None
                        else self._bound_tool_output(trb.result.output)
                    ))
                    + trb.result.ship_line
                    for use, trb in zip(executed_uses, tool_result_blocks, strict=True)
                )
                result_message = {"role": "user", "content": tool_result_text}
                messages.append(result_message)
                if self._on_model_request_presented is not None:
                    presentations = tuple(
                        PresentedToolResult(
                            tool_result.id,
                            use.tool_call.name,
                            tool_result.output,
                        )
                        for use, tool_result in zip(executed_uses, outcomes, strict=True)
                        if (
                            not tool_result.is_error
                            and not isinstance(tool_result, DelegatedToolCallResult)
                            and self._bound_tool_output(tool_result.output)
                            == tool_result.output
                            # AD-1240: delivered presentations are never acknowledged.
                            and result_delivery(tool_result) is None
                        )
                    )
                    presentation_frames.append((dict(result_message), presentations))
            # AD-1240: this group carries a delivery: a pointer or slice, or (BF-946) a
            # failed delivery's bounded text. It is kept whole for the rest of the run, so
            # compaction cannot summarise away a path and offsets the model still has to
            # read; a group whose only delivery failed holds none and is kept all the same.
            if delivery_run is not None and any(result_delivery(item) is not None for item in outcomes):
                delivery_run.protected_groups.append(copy.deepcopy(messages[group_start:]))

            # BF-755: a tool discovered THIS iteration is registered, warm and
            # authorized -- and absent from the definitions the model can call,
            # because the list was assembled once before the loop. Search was
            # designed as the route to CONFIRM/CONSENSUS-risk tools and to
            # anything past ``max_directly_offered_tools``; without this, search
            # could find them and nothing could call them until a later turn.
            # Default-inert: no refresher supplied => the list is never rebuilt
            # and the run is byte-identical.
            if self._refresh_tools is not None:
                # ``run`` promises it never raises -- every failure becomes
                # AgenticResult.error. An unguarded callback here broke that,
                # and would discard a COMPLETED tool iteration before its trace
                # was persisted. A refresh failure costs the newly found tool,
                # never the work already done.
                try:
                    refreshed = self._refresh_tools()
                except Exception:
                    logger.warning(
                        "BF-755: refreshing the tool offer for %s failed at "
                        "iteration=%d; keeping the offer as assembled, so a "
                        "tool discovered this turn stays uncallable until the "
                        "next one", agent_id[:12], iteration, exc_info=True,
                    )
                    refreshed = None
                if refreshed is not None and refreshed != tools:
                    logger.info(
                        "BF-755: tool offer for %s changed mid-turn at "
                        "iteration=%d (%d -> %d definitions); the model can now "
                        "call what it just found",
                        agent_id[:12], iteration, len(tools), len(refreshed),
                    )
                    tools = refreshed

            # AD-1208: count this step unless every call in it was tier 1, by the
            # shared predicate (classify_action for the browser, the AD-1147 read-only
            # allowlist for the rest). Anything else makes the step count. Armed only.
            if self._max_total_iter is not None and _counts_toward_max_iterations(tool_uses):
                counted_iterations += 1
                if counted_iterations >= self._max_iter:
                    break

        if self._max_total_iter is not None:
            logger.info(
                "AD-1208: agent %s stopped at a step limit after %d iteration(s): %d "
                "counted toward max_iterations=%d, max_total_iterations=%d, %d of "
                "token_budget=%d spent",
                agent_id[:12], result.iterations, counted_iterations, self._max_iter,
                self._max_total_iter, result.total_tokens, self._budget,
            )

        # BF-697: report the work. This exit is reached ONLY after the loop has
        # executed tool calls (a turn without them exits ``complete`` above), so
        # leaving ``final_text`` empty described a productive run as a silent
        # one. Every caller reads emptiness as "the loop did not run":
        # ``CognitiveAgent._maybe_run_conversational_agentic`` returns ``None``
        # and drops the turn through to the single-pass, tool-less reply path.
        # On the reference vessel (2026-07-28 23:03) that path told the Captain
        # "Still can't reach your screen from here" in the same second the
        # AD-1151 trace recorded five successful ``browser`` calls against the
        # document he was watching. Matches the ``token_budget`` exit, which has
        # always reported its text.
        result.stopped_reason = "max_iterations"
        result.final_text = last_assistant_text
        return result

    async def _compact_messages(
        self,
        messages: list[dict],
        *,
        iteration: int,
        agent_id: str,
        repository_system_prompt: str | None = None,
    ) -> list[dict]:
        """AD-547 / AD-1142 (DD-4): compact the history — best-effort.

        Returns the compacted history, or ``messages`` unchanged. **Compaction
        is best-effort, not a guarantee**, and this method never raises and
        never retries. Every failure mode degrades to a contextual warning and a
        usable history:

        * the compactor raising,
        * the compactor returning something that is not a non-empty ``list``
          (it is injected as ``Any``, so its return value is a module boundary
          and Defense in Depth applies), or
        * the compactor returning a list whose occupancy is still at or above
          the threshold.

        The last case is legitimate rather than a bug: ``align_to_group_start``
        preserves an AD-1146 tool-call group WHOLE, so one turn carrying up to
        ``PARALLEL_TOOL_CALLS_MAX`` results — each unbounded while
        ``tool_result_max_chars`` is 0 — can exceed any threshold on its own. No
        amount of re-compaction converges on that, which is exactly why there is
        no retry loop here. The run continues and may still hit the provider's
        limit; that is honest degradation rather than silent degradation.
        """
        threshold = self._compaction_threshold
        try:
            compacted = await self._compactor.compact(
                messages,
                budget_tokens=threshold,
                fast_llm=self._llm,
            )
        except Exception:
            logger.warning(
                "AD-547: SessionCompactor.compact failed at iteration=%d "
                "agent=%s; keeping the uncompacted history and continuing, so "
                "the run may still reach the provider's context limit",
                iteration,
                agent_id[:12],
                exc_info=True,
            )
            return messages

        if type(compacted) is not list or not compacted:
            logger.warning(
                "AD-1142: compactor returned %s rather than a non-empty list "
                "at iteration=%d agent=%s; keeping the uncompacted history and "
                "continuing without compaction",
                type(compacted).__name__,
                iteration,
                agent_id[:12],
            )
            return messages

        if repository_system_prompt is not None:
            system_entry = {"role": "system", "content": repository_system_prompt}
            if compacted[0].get("role") == "system":
                compacted[0] = system_entry
            else:
                compacted.insert(0, system_entry)
        occupancy = _estimate_context_tokens(compacted)
        logger.info(
            "AD-547: Compacted message list at iteration=%d messages=%d->%d "
            "estimated_tokens=%d threshold=%d",
            iteration,
            len(messages),
            len(compacted),
            occupancy,
            threshold if threshold is not None else -1,
        )
        if threshold is not None and occupancy >= threshold:
            logger.warning(
                "AD-1142: compaction could not bring the working context under "
                "the threshold at iteration=%d agent=%s (estimated=%d "
                "threshold=%d largest_tool_call_group=%d); a single tool-call "
                "group is preserved whole, so the run continues with an "
                "over-threshold context and may still hit the provider limit",
                iteration,
                agent_id[:12],
                occupancy,
                threshold,
                _largest_group_tokens(compacted),
            )
        return compacted

    async def _execute_tool_uses(
        self,
        tool_uses: list[ToolUseBlock],
        *,
        offered: frozenset[str],
        agent_id: str,
        iteration: int,
        context: dict[str, Any],
        run_id: str | None = None,
        fault_capture: ToolFaultCapture | None = None,
        delivery_run: DeliveryRun | None = None,
        delivery_remaining: int = 0,
    ) -> list[ToolCallResult | InvocationRefusal]:
        """Execute one response's tool calls, returning results in REQUEST order.

        AD-1240 R2-1: a request refused before it was invoked is an
        :class:`InvocationRefusal` in its own slot, so the list stays positionally
        aligned with ``tool_uses``; the other calls in the group still run and
        their outcomes are kept. ``delivery_remaining`` is the number of model
        requests the run may still make after this step (the default 0 proves no
        iteration, so delivery would refuse rather than offload).

        Default-OFF (AD-1147 DD-7) runs the AD-545 sequential path verbatim: one
        call at a time, in the order the LLM emitted them.

        With ``parallel_tool_calls_enabled`` the calls are partitioned by
        :func:`partition_tool_uses` (DD-1). The read-only allowlisted subset runs
        concurrently under a semaphore (DD-3), then the sequential remainder runs
        one at a time — the two phases never interleave, so a mutating tool can
        never be in flight alongside anything else. Results are reassembled by
        request index (DD-2), never by completion order.

        Raises only ``asyncio.CancelledError`` (DD-5) — every ordinary tool
        failure becomes an error :class:`ToolCallResult` (DD-4).
        """
        if not self._parallel_tool_calls_enabled:
            return [
                await self._execute_one_tool(
                    use, offered=offered, agent_id=agent_id, iteration=iteration, context=context,
                    **({"fault_capture": fault_capture} if fault_capture is not None else {}),
                    **(
                        {"delivery_run": delivery_run, "delivery_remaining": delivery_remaining}
                        if delivery_run is not None else {}
                    ),
                    **(
                        {"run_id": run_id, "tool_call_index": index}
                        if run_id is not None else {}
                    ),
                )
                for index, use in enumerate(tool_uses)
            ]

        parallel_indices, sequential_indices = partition_tool_uses(tool_uses)
        by_index: dict[int, ToolCallResult | InvocationRefusal] = {}

        if parallel_indices:
            semaphore = asyncio.Semaphore(self._max_parallel_tool_calls)

            async def _bounded(index: int) -> ToolCallResult | InvocationRefusal:
                async with semaphore:
                    return await self._execute_one_tool(
                        tool_uses[index],
                        offered=offered,
                        agent_id=agent_id,
                        iteration=iteration,
                        context=context,
                        **({"fault_capture": fault_capture} if fault_capture is not None else {}),
                        **(
                            {"delivery_run": delivery_run, "delivery_remaining": delivery_remaining}
                            if delivery_run is not None else {}
                        ),
                        **(
                            {"run_id": run_id, "tool_call_index": index}
                            if run_id is not None else {}
                        ),
                    )

            # DD-4: ``return_exceptions=True`` so one failing call cannot cancel
            # its siblings. DD-5: if THIS task is cancelled, ``gather`` cancels
            # every child and only completes once all of them are done, so no
            # tool task is orphaned; the ``CancelledError`` then propagates out
            # of this await untouched.
            outcomes = await asyncio.gather(
                *(_bounded(index) for index in parallel_indices),
                return_exceptions=True,
            )
            for index, outcome in zip(parallel_indices, outcomes):
                if isinstance(outcome, BaseException):
                    if not isinstance(outcome, Exception):
                        # DD-5: cancellation (and any other BaseException) is a
                        # lifecycle signal, not a tool failure — never fold it
                        # into a result. Siblings are already done at this
                        # point, so re-raising strands nothing.
                        raise outcome
                    if getattr(
                        self._executor, "protected_effects_enabled", False
                    ):
                        raise outcome
                    # Defence in depth: ``_execute_one_tool`` already converts
                    # every Exception itself, so reaching here means the failure
                    # came from outside its instrumented window (scheduler or
                    # semaphore). Convert to the same error shape anyway rather
                    # than losing the call's slot.
                    call = tool_uses[index].tool_call
                    logger.warning(
                        "AD-1147: parallel tool execution raised outside the "
                        "instrumented window for tool=%s agent=%s; feeding an "
                        "error result back to the LLM",
                        call.name,
                        agent_id[:12],
                        exc_info=outcome,
                    )
                    # AD-1337 S3 (#1560): this text never passed a ToolResult, so the render seam masks it here.
                    by_index[index] = await RenderMask(self.secret_masker).final(
                        ToolCallResult(
                            id=call.id,
                            output=f"Tool {call.name} failed: {outcome}",
                            is_error=True,
                        ),
                        emit_fn=self._emit, tool_name=call.name, strict=False, correlation=None,
                    )
                else:
                    by_index[index] = outcome

        for index in sequential_indices:
            by_index[index] = await self._execute_one_tool(
                tool_uses[index],
                offered=offered,
                agent_id=agent_id,
                iteration=iteration,
                context=context,
                **({"fault_capture": fault_capture} if fault_capture is not None else {}),
                **(
                    {"delivery_run": delivery_run, "delivery_remaining": delivery_remaining}
                    if delivery_run is not None else {}
                ),
                **(
                    {"run_id": run_id, "tool_call_index": index}
                    if run_id is not None else {}
                ),
            )

        # DD-2: reassemble by request index. ``partition_tool_uses`` covers every
        # index exactly once, so every slot is populated.
        return [by_index[index] for index in range(len(tool_uses))]

    async def _execute_one_tool(
        self,
        use: ToolUseBlock,
        *,
        offered: frozenset[str],
        agent_id: str,
        iteration: int,
        context: dict[str, Any],
        run_id: str | None = None,
        tool_call_index: int | None = None,
        fault_capture: ToolFaultCapture | None = None,
        delivery_run: DeliveryRun | None = None,
        delivery_remaining: int = 0,
    ) -> ToolCallResult | InvocationRefusal:
        """AD-545: run one tool call, translating any failure into an error result.

        Extracted verbatim from the AD-545 inline loop body so the sequential and
        the AD-1147 concurrent paths instrument, time and degrade each call
        identically. ``asyncio.CancelledError`` is a ``BaseException`` and so is
        deliberately not caught here (DD-5).

        AD-1240 R2-1: a worked call that promised a source and has lost the
        authority to recover it is refused BEFORE it starts, as an
        :class:`InvocationRefusal` (a control record, not a producer outcome):
        no executor call, no event, no hook and no observer ever sees it.

        BF-965 (#1796): a call whose name is not in ``offered`` is refused first, as
        an error result the model sees, before the AD-1240 invocation context, the
        STARTED event, fault capture and the executor. Exact match: an offered
        provider alias passes, the canonical id it stands for does not. R1: a name
        that is not text is refused before it is hashed (the provider's JSON value
        is unchecked; a list or a dict would raise outside the error handling).
        """
        if type(use.tool_call.name) is not str or use.tool_call.name not in offered:
            logger.info(
                "BF-965: refused a call to a tool outside the offer agent=%s tool=%s "
                "iteration=%d; it did not run",
                agent_id[:12], tool_record_identity(use.tool_call.name), iteration,
            )
            return ToolCallResult(id=use.tool_call.id, output=UNOFFERED_TOOL_REFUSAL, is_error=True)
        correlation = (
            {
                "run_id": run_id,
                "tool_call_id": use.tool_call.id,
                "tool_call_index": tool_call_index,
            }
            if run_id is not None else {}
        )
        effect_correlation: dict[str, str] = {}
        trace_correlation: EffectCorrelation | None = None
        if run_id is not None:
            thread_id = context.get("thread_id")
            if type(thread_id) is str and thread_id.strip() and len(thread_id) <= 128:
                try:
                    thread_bytes = thread_id.encode("utf-8", errors="strict")
                except UnicodeError:
                    thread_bytes = b""
                if 1 <= len(thread_bytes) <= 128:
                    correlation["thread_id"] = thread_id
        strict = getattr(self._executor, "protected_effects_enabled", False)
        privacy = StrictEffectPrivacyProjector()
        # AD-1337 S3 (#1560): this call's render-seam passes; inert without a masker.
        render = RenderMask(self.secret_masker)
        read_context = None
        if delivery_run is not None:
            # AD-1240 R2-1: decided BEFORE STARTED and outside the producer window.
            # A promised source whose authority was lost is refused here, so nothing
            # downstream (executor, hooks, events, the replacement reader) runs.
            try:
                read_context = await delivery_run.invocation_context(
                    use.tool_call.name, use.tool_call.arguments,
                )
            except WorkspaceResultError as exc:
                logger.warning(
                    "AD-1240: refusing tool=%s agent=%s before it starts (%s); the "
                    "promised recovery cannot be served safely, so the run stops "
                    "with stopped_reason=error and the tool is never called",
                    use.tool_call.name, agent_id[:12], exc.code,
                )
                return InvocationRefusal(use.tool_call.id, exc.code)
        self._fire_event(
            "AGENTIC_TOOL_CALL_STARTED",
            (
                privacy.project_event(
                    phase="started",
                    tool_id=use.tool_call.name,
                    iteration=iteration,
                    correlation=None,
                    is_error=None,
                    duration_ms=None,
                )
                if strict
                else {
                    "agent_id": agent_id,
                    "tool_id": use.tool_call.name,
                    "iteration": iteration,
                    **correlation,
                }
            ),
            strict=strict,
        )
        start = time.perf_counter()
        # AD-1240: the producer outcome that delivery will capture, set by whichever
        # ``from_tool_result`` site the armed loop replaces. Unarmed: always ``None``.
        delivery_source: ToolResult | None = None
        diff_call: tuple[str, ...] | None = None  # AD-1332 S2 (#1535): a tracked call's keys, until its outcome
        script_calls: ShipCalls | None = None  # AD-1333 (#1537): what a run_python call's script may call
        try:
            invocation_context = {**context, "iteration": iteration}
            if read_context is not None:
                invocation_context["_workspace_read"] = read_context
            retained_presentation: tuple[Any, str] | None = None
            requested_domains = (
                use.tool_call.arguments.get("domains")
                if type(use.tool_call.arguments) is dict else None
            )
            optional_self_query = (
                use.tool_call.name == "self_query"
                and type(requested_domains) is list
                and any(
                    type(domain) is str and domain in SELF_QUERY_OPTIONAL_DOMAINS
                    for domain in requested_domains
                )
            )
            if use.tool_call.name in ("discover_work_items", "claim_work_item", "self_query", "review_requests"):
                max_chars = self._tool_result_max_chars
                head_chars = self._tool_result_head_chars
                tail_chars = self._tool_result_tail_chars

                def render_complete(value: Any) -> str | None:
                    nonlocal retained_presentation
                    retained_presentation = None
                    if any(
                        type(bound) is not int or bound < 0
                        for bound in (max_chars, head_chars, tail_chars)
                    ):
                        raise ValueError("work_pull_presentation_invalid")
                    plain = render_tool_output(value, max_chars=0)
                    if not plain and type(value) is not str:
                        raise ValueError("work_pull_presentation_render_failed")
                    bounded = truncate_tool_output(
                        plain, max_chars=max_chars,
                        head_chars=head_chars, tail_chars=tail_chars,
                    )
                    if bounded != plain:
                        return None
                    retained_presentation = (value, plain)
                    return plain

                invocation_context["_tool_result_presentation"] = ToolResultPresentation(
                    render_complete=render_complete,
                )
            # AD-1332 S2 (#1535): before a write tool runs, the tracker records the files it names, in a worker thread
            # because it reads them (it never raises). Only the native build arms a tracker, and only a call of a tool
            # it tracks goes to the worker: the set test runs here, so every other call costs no thread.
            tracked = self.turn_diff is not None and self.turn_diff.tracks(use.tool_call.name)
            diff_call = await asyncio.to_thread(self.turn_diff.note_call, use.tool_call.name, use.tool_call.arguments) if tracked else None
            # AD-1333 (#1537): what a script may call is what this agent may: this executor, this offer, this identity.
            # Inert unless the operator armed ``execution.ship_call_enabled``.
            if use.tool_call.name == SCRIPT_TOOL_ID and not strict:
                script_calls = invocation_context[SHIP_CALLS_KEY] = ShipCalls(
                    self._executor, offered, agent_id=str(context.get("agent_id", "")),
                    department=context.get("department", "engineering"), rank=context.get("rank", "ensign"),
                    context=invocation_context,
                )
            # AD-1329 (#1531): the durable rows of this call name it, and a run delegated inside it names it as parent.
            with tool_call_scope(
                context.get("_agentic_run_id"), use.tool_call.id,
                delegated=bool(context.get("_delegation_depth")),
            ):
                raw_result = await self._executor.invoke(
                    agent_id=str(context.get("agent_id", "")),
                    tool_id=use.tool_call.name,
                    params=use.tool_call.arguments,
                    **(
                        {
                            "protected_logical_key": uuid.uuid4().hex,
                            "protected_provider_call_id": use.tool_call.id,
                            "protected_operation_handle": (
                                await self._executor.match_operation_handle(
                                    agent_id=str(context.get("agent_id", "")),
                                    tool_id=use.tool_call.name,
                                    params=use.tool_call.arguments,
                                    context=invocation_context,
                                    handles=tuple(self._effect_handles.values()),
                                )
                            ),
                        }
                        if getattr(
                            self._executor, "protected_effects_enabled", False
                        )
                        else {}
                    ),
                    agent_department=context.get("department", "engineering"),
                    agent_rank=context.get("rank", "ensign"),
                    context=invocation_context,
                )
            # AD-1333 (#1537): the guidance of the files a script read goes with its result, as with a direct read's.
            if script_calls is not None and script_calls.instructions is not None and type(raw_result) is ToolResult:
                raw_result = InstructionToolResult(
                    output=raw_result.output, error=raw_result.error, duration_ms=raw_result.duration_ms,
                    metadata=raw_result.metadata, repository_instructions=script_calls.instructions,
                )
            if diff_call is not None:  # AD-1332 S2 (#1535): the tracker records whether the call succeeded
                self.turn_diff.note_outcome(diff_call, raw_result)
            if getattr(self._executor, "protected_effects_enabled", False):
                operation_id = raw_result.metadata.get("operation_id")
                attempt_id = raw_result.metadata.get("attempt_id")
                if isinstance(operation_id, str) and isinstance(attempt_id, str):
                    effect_correlation = {
                        "effect_operation_id": operation_id,
                        "effect_attempt_id": attempt_id,
                    }
                    continuation = raw_result.metadata.get("continuation_token")
                    adapter_kind = raw_result.metadata.get("adapter_kind")
                    outcome = raw_result.metadata.get("effect_outcome")
                    reason_code = raw_result.metadata.get("reason_code")
                    disposition = raw_result.metadata.get("retry_disposition")
                    if (
                        outcome in {
                            "result", "denied", "failed", "cancelled", "unknown"
                        }
                        and isinstance(reason_code, str)
                        and reason_code
                    ):
                        trace_correlation = EffectCorrelation(
                            operation_id=operation_id,
                            attempt_id=attempt_id,
                            outcome=outcome,
                            reason_code=reason_code,
                        )
                    if (
                        isinstance(continuation, str)
                        and continuation
                        and adapter_kind in {
                            "native_file", "code_backend", "mcp", "mesh",
                            "browser", "delegation", "opaque",
                        }
                        and outcome in {
                            "result", "denied", "failed", "cancelled", "unknown"
                        }
                        and disposition in {
                            "terminal", "reconcile",
                            "retry_same_operation", "blocked",
                        }
                    ):
                        handle = EffectOperationHandle(
                            operation_id=operation_id,
                            attempt_id=attempt_id,
                            adapter_kind=adapter_kind,
                            continuation_token=continuation,
                            outcome=outcome,
                            retry_disposition=disposition,
                        )
                        if disposition == "terminal":
                            self._effect_handles.pop(operation_id, None)
                        else:
                            self._effect_handles[operation_id] = handle
            duration_ms = (time.perf_counter() - start) * 1000.0
            if fault_capture is not None:
                try:
                    fault_capture.record(use.tool_call.id, use.tool_call.name, raw_result)
                except Exception:
                    fault_capture.fail()
            # BF-728: hand the bound down so a big structured result is
            # flattened shape-first. This is the last point where the value is
            # still a structure; `truncate_tool_output` below only sees text.
            if optional_self_query and raw_result.error is None:
                try:
                    from probos.cognitive.decomposer import is_capability_gap

                    if (
                        retained_presentation is None
                        or raw_result.output is not retained_presentation[0]
                        or type(retained_presentation[1]) is not str
                        or not retained_presentation[1]
                        or len(retained_presentation[1]) > 6000
                        or is_capability_gap(retained_presentation[1])
                    ):
                        raise ValueError("Invalid retained telemetry presentation")
                    if delivery_run is None:
                        tcr = ToolCallResult.from_tool_result(
                            use.tool_call.id,
                            replace(raw_result, output=retained_presentation[1]),
                            duration_ms,
                            max_chars=self._tool_result_max_chars,
                        )
                    else:
                        # AD-1240: delivery captures the retained presentation
                        # (the text the model would have seen), after the producer
                        # window closes below.
                        delivery_source = replace(raw_result, output=retained_presentation[1])
                except Exception:
                    logger.warning(
                        "self_query presentation delivery failed; complete model delivery "
                        "is unverified, returning an error without telemetry payloads"
                    )
                    tcr = ToolCallResult(
                        id=use.tool_call.id,
                        output="self_query: presentation check failed.",
                        is_error=True,
                        duration_ms=duration_ms,
                    )
            else:
                if delivery_run is None:
                    tcr = ToolCallResult.from_tool_result(
                        use.tool_call.id,
                        raw_result,
                        duration_ms,
                        max_chars=self._tool_result_max_chars,
                    )
                else:
                    delivery_source = raw_result
        except Exception as exc:
            if diff_call is not None:  # AD-1332 S2 (#1535): a call that raised failed for the files it names
                self.turn_diff.note_raised(diff_call)
            failure = getattr(exc, "failure", None)
            unresolved_handle = getattr(exc, "operation_handle", None)
            if isinstance(unresolved_handle, EffectOperationHandle):
                self._effect_handles[
                    unresolved_handle.operation_id
                ] = unresolved_handle
            trusted_correlation = getattr(
                exc,
                "effect_correlation",
                getattr(failure, "correlation", None),
            )
            if strict and not isinstance(trusted_correlation, EffectCorrelation):
                raise
            operation_id = (
                trusted_correlation.operation_id
                if isinstance(trusted_correlation, EffectCorrelation)
                else getattr(exc, "effect_operation_id", None)
            )
            attempt_id = (
                trusted_correlation.attempt_id
                if isinstance(trusted_correlation, EffectCorrelation)
                else getattr(exc, "effect_attempt_id", None)
            )
            if isinstance(operation_id, str) and isinstance(attempt_id, str):
                effect_correlation = {
                    "effect_operation_id": operation_id,
                    "effect_attempt_id": attempt_id,
                }
                if isinstance(trusted_correlation, EffectCorrelation):
                    trace_correlation = trusted_correlation
            duration_ms = (time.perf_counter() - start) * 1000.0
            if strict:
                logger.warning(
                    "Strict tool execution failed operation_id=%s attempt_id=%s "
                    "outcome=%s operation=agentic_tool reason_code=%s; "
                    "returning the correlated bounded error",
                    trusted_correlation.operation_id,
                    trusted_correlation.attempt_id,
                    trusted_correlation.outcome,
                    trusted_correlation.reason_code,
                )
            else:
                logger.warning(
                    "AD-545: Tool execution raised for tool=%s agent=%s; "
                    "feeding error result back to LLM",
                    use.tool_call.name,
                    agent_id[:12],
                    # AD-1240: armed, the raised text is the producer outcome that
                    # delivery may offload; its traceback would copy it into the log.
                    exc_info=delivery_run is None,
                )
            tcr = ToolCallResult(
                id=use.tool_call.id,
                output=(
                    getattr(failure, "error_code", "tool_execution_failed")
                    if strict
                    else f"Tool {use.tool_call.name} failed: {exc}"
                ),
                is_error=True,
                duration_ms=duration_ms,
            )
            if delivery_run is not None:
                # AD-1240: the converted error text IS the producer's outcome here,
                # so delivery captures exactly that text, after the window closes.
                delivery_source = ToolResult(error=tcr.output)
        if delivery_run is not None and delivery_source is not None:
            # AD-1240: delivery is deliberately outside the producer exception window.
            # Every observer has already seen the original outcome, and a delivery
            # failure is never reported as a producer error: ``prepare_result`` turns
            # one into a typed refusal on the result. The run stops on it unless
            # ``_continues_after_failed_delivery`` lets it go on (BF-946).
            # AD-1337 S3 (#1560): masked before prepare_result offloads, frames or returns any of it.
            captured = render.capture(capture_tool_result(
                use.tool_call.id, delivery_source, duration_ms,
                max_chars=delivery_run.settings.max_chars,
            ))
            tcr = await prepare_result(
                captured, DeliveryContext(delivery_run, delivery_remaining, use.tool_call.name),
            )
        # AD-1337 S3 (#1560): the render seam's final mask on the result this call hands the model, before the effect
        # correlation is attached below (replace() would drop it) and before the message bound truncates the text, so
        # whole forms still match. At most one SECRET_MASKED for this call, with the capture pass above.
        tcr = await render.final(
            tcr, emit_fn=self._emit, tool_name=use.tool_call.name, strict=strict, correlation=trace_correlation,
        )
        # AD-1333 (#1537): the model is told which granted calls a script made, whatever it printed and however it ended.
        if script_calls is not None:
            object.__setattr__(tcr, "ship_line", script_calls.told())
        if trace_correlation is not None:
            if strict and tcr.is_error:
                tcr = replace(
                    tcr,
                    output=privacy.project_refusal(correlation=trace_correlation),
                )
            object.__setattr__(tcr, "effect_correlation", trace_correlation)
        if not strict or trace_correlation is not None:
            self._fire_event(
                "AGENTIC_TOOL_CALL_COMPLETED",
                (
                    privacy.project_event(
                        phase="completed",
                        tool_id=use.tool_call.name,
                        iteration=iteration,
                        correlation=trace_correlation,
                        is_error=tcr.is_error,
                        duration_ms=tcr.duration_ms,
                    )
                    if strict
                    else {
                        "agent_id": agent_id,
                        "tool_id": use.tool_call.name,
                        "iteration": iteration,
                        "is_error": tcr.is_error,
                        "duration_ms": tcr.duration_ms,
                        **correlation,
                        **effect_correlation,
                    }
                ),
                strict=strict,
                strict_correlation=trace_correlation,
            )
        return tcr

    def _bound_tool_output(self, output: str) -> str:
        """AD-1148: apply this loop's configured bound to one tool result."""
        return truncate_tool_output(
            output,
            max_chars=self._tool_result_max_chars,
            head_chars=self._tool_result_head_chars,
            tail_chars=self._tool_result_tail_chars,
        )

    def _fire_event(
        self,
        event_name: str,
        payload: dict[str, Any],
        *,
        strict: bool = False,
        strict_correlation: EffectCorrelation | None = None,
    ) -> None:
        """AD-545: Fire-and-forget event emission. Mirrors TRANSPORTER_DECOMPOSED pattern."""
        if self._emit is None:
            return
        try:
            from probos.events import EventType

            event_type = getattr(EventType, event_name, None)
            if event_type is None:
                return
            maybe_coro = self._emit(event_type, payload)
            if asyncio.iscoroutine(maybe_coro):
                if strict:
                    async def guarded_emit() -> None:
                        try:
                            await maybe_coro
                        except Exception:
                            if strict_correlation is not None:
                                logger.debug(
                                    "Strict event emission failed operation_id=%s "
                                    "attempt_id=%s outcome=%s "
                                    "operation=agentic_event "
                                    "reason_code=event_emit_failed; "
                                    "continuing without the event",
                                    strict_correlation.operation_id,
                                    strict_correlation.attempt_id,
                                    strict_correlation.outcome,
                                )
                            else:
                                logger.debug(
                                    "Strict event emission failed "
                                    "operation=agentic_event "
                                    "reason_code=event_emit_failed; "
                                    "continuing without the event"
                                )

                    task = asyncio.create_task(guarded_emit())
                else:
                    task = asyncio.create_task(maybe_coro)
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)
        except Exception:
            if strict and strict_correlation is not None:
                logger.debug(
                    "Strict event emission failed operation_id=%s attempt_id=%s "
                    "outcome=%s operation=agentic_event "
                    "reason_code=event_emit_failed; continuing without the event",
                    strict_correlation.operation_id,
                    strict_correlation.attempt_id,
                    strict_correlation.outcome,
                )
            elif strict:
                logger.debug(
                    "Strict event emission failed operation=agentic_event "
                    "reason_code=event_emit_failed; continuing without the event"
                )
            else:
                logger.debug(
                    "AD-545: Event emission failed for %s; degrading silently",
                    event_name,
                    exc_info=True,
                )
