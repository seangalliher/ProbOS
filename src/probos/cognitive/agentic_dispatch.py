"""AD-856: AgenticLoop bridge plumbing for dispatched work items.

Two pieces of thin plumbing that let the existing ``AgenticLoop`` (AD-545)
execute a dispatched work item:

1. ``DispatchToolExecutor`` — a thin ``ToolExecutor`` subclass whose ``invoke``
   captures the denied ``tool_id`` whenever ``check_and_invoke`` raises
   ``ToolPermissionDenied`` (so the denial can be surfaced to AD-855's
   capability-gap driver after the loop finishes), then re-raises so the
   loop's existing is-error handling is unchanged.

2. Mesh-intent -> Tool adapters — ``web_search`` / ``read_page`` /
   ``http_fetch`` exist only as bus intents, not registered Tools. The thin
   ``_MeshIntentTool`` wrapper broadcasts the corresponding intent and returns
   the first result as a ``ToolResult`` so ``check_and_invoke`` can find them.
   This is plumbing for the loop, not net-new capability.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import logging
import re
import time
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Awaitable, Callable, ClassVar, Protocol

from probos import work_item_steps as owned_steps
from probos.admission.carrier import NO_HOLD  # AD-1346 M3d2
from probos.admission.seam import hold_at, shadow_at  # AD-1346 M3c; hold_at: AD-1346 M3d2
from probos.agent_stop import SEAM_AGENTIC_RUN, AgentStopped, refuse_new_run  # AD-1343 A2
from probos.artifacts.refs import validate_artifact_ref
from probos.cognitive.agentic_disposition import AGENTIC_DISPOSITION  # AD-1180
from probos.cognitive.crew_client import crew_client  # AD-1351
from probos.cognitive.swe_harness.agentic_loop import (
    AGENTIC_DEFAULT_TIER,
    UNOFFERED_TOOL_REFUSAL,
    AgenticBudgetAwarenessState,
)
from probos.cognitive.swe_harness.result_offload import workspace_delivery_context  # AD-1240
from probos.cognitive.dm.reply_value import correlate_tool_outcomes  # AD-1248
from probos.dm_reply import (  # AD-1248 / AD-1295
    ToolFailures,
    ToolInvocations,
    mint_scope,
    scope_from_source,
)
from probos.economic_calibration import (
    SpendPriceSnapshot,
    completion_calibration_armed,
    derive_calibrated_tokens,
)
from probos.execution.long_runs import EXECUTION_LONG_RUN_GRANT_KEY, LongRunGrant  # AD-1246
from probos.execution.workspace_results import UnavailableWorkspaceResults, resolve_workspace_results  # AD-1240
from probos.fault_report import ToolDefect, detect_tool_defect  # AD-1257
from probos.fault_detection import (
    FaultObservationResult,
    ToolFaultAdapterKind,
    ToolFaultAdapterQuery,
    ToolFaultCapture,
    ToolFaultTurn,
    fault_observer_for,
    observe_completed_tool_run,
)
from probos.integrations.mcp_bridge.risk import (
    McpToolRisk,
    resolve_tool_risk,
)
from probos.integrations.mcp_bridge.client import MCPProtocolError
from probos.execution.effect_types import (
    EffectCorrelation,
    EffectDispatchContext,
    ExternalEffectContext,
    MeshEffectContext,
)
from probos.execution.effect_adapters import APPLY_PATCH_DENIAL_REASON, StrictEffectPrivacyProjector
from probos.tools.browser.lifecycle import BrowserUse
from probos.tools.browser.tool import BrowserTool
from probos.tools.delegation_budget import (
    DELEGATION_TREE_BUDGET_KEY,
    DelegationTreeBudget,
)
from probos.tools.delegation_evidence import (
    DelegationEvidence,
    DelegationEvidenceCollector,
    delegation_status,
)
from probos.tools.executor import (
    ToolExecutor,
    classify_tool_error,
    wire_durable_tool_records,
    wire_secret_masked_event,
)
from probos.tools.oracle_query_tool import RECORD_READER_OFFERED_KEY  # BF-1015 S2 (#1904)
from probos.tools.protocol import (
    ToolPermission,
    ToolResult,
    ToolResultPresentation,
    ToolType,
)
from probos.tools.registry import ToolPermissionDenied
from probos.types import IntentMessage, LLMRequest, LLMResponse

if TYPE_CHECKING:
    from probos.cognitive.swe_harness.tool_call import ToolCallRequest, ToolCallResult
    from probos.cognitive.tool_manifest import ToolManifestOffer
    from probos.mesh.intent import IntentBus
    from probos.substrate.agent import BaseAgent
    from probos.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

_STRICT_APPROVAL_DISPATCH: ContextVar[EffectDispatchContext | None] = ContextVar(
    "strict_approval_dispatch", default=None
)
# AD-1347 S3 A1 (F3): set for the one call a run's confinement admitted (a single-use approval of that exact call, or
# a workspace-result read, AD-1356 S1.3), so AD-1154's inbox does not park it again. Credential entry stays refused.
_CONFINED_ADMISSION: ContextVar[bool] = ContextVar("confined_admission", default=False)
_MAX_ARTIFACT_CANDIDATES_PER_RESULT = 64
_MAX_ARTIFACT_REFS = 32
_CREW_WORK_ITEM_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
_AGENTIC_EXTRA_CONTEXT_KEYS = frozenset(
    {
        "agent_id",
        "department",
        "rank",
        "thread_id",
        "_delegation_depth",
        "_crew_session_id",
        "_crew_work_item_id",
        # AD-1328 S2c: probos.execution.command_escalation.DISPATCHED_WORK_ITEM_KEY
        "_dispatched_work_item_id",
        "_crew_outcome_id",
        "_parent_operation_id",
        "_parent_attempt_id",
        "_delegation_binding_token",
        "_delegated_child_run_id",
        DELEGATION_TREE_BUDGET_KEY,
        EXECUTION_LONG_RUN_GRANT_KEY,  # AD-1246: a direct DM turn's long-run grant
    }
)
_AGENTIC_RANKS = frozenset(
    {"ensign", "lieutenant", "commander", "senior_officer"}
)
# AD-1129 / AD-1139 / AD-1140: tools whose availability is decided ONLY by the
# department + rank gate on their registration. A raw Captain grant is dropped
# from ``granted_ids`` for these so it cannot route around
# ``ToolRegistry.resolve_permission``'s scope layer, which returns NONE for an
# out-of-scope department *before* grants are ever considered. Each id is
# re-offered below through an explicit ``check_permission`` call.
_GATED_TOOL_IDS = frozenset(
    {
        "event_log_query", "oracle_query", "publish_finding",
        "discover_work_items", "claim_work_item",
        "read_record",  # BF-1015 S1
        "drill_query",  # AD-628i S3
        "corroboration_query",  # AD-1426 S4
        "belief_conflicts",  # AD-1427 S2b1
        "github_issue",  # AD-1377
        "flag_order",  # AD-1382
    }
)
# AD-1378 S0 and S1: tools offered only by their own block; a persisted grant never adds one. The ids are
# synth_phrase_tool.SYNTH_TOOL_ID and hearing_tool.HEARING_TOOL_ID, each pinned equal by its tool's tests.
_BLOCK_ONLY_TOOL_IDS = frozenset({"play_synth_phrase", "listen_to_sound"})

# AD-1153 / DD-1: the ONLY browser actions the agentic loop may invoke.
#
# v1 is READ-ONLY, and the reason is a property of the tier ladder rather than a
# preference. ``classify_action`` (tools/browser/actions.py) puts ``state`` /
# ``extract_text`` / ``back`` / ``forward`` / ``wait`` at tier 1 and ``goto``
# unconditionally at tier 2; tier-3 escalation is reachable ONLY through
# ``click`` / ``type`` / ``drag`` / ``mouse_button`` and the always-tier-3 verbs.
# So no action in this set can ever reach the tier-3 confirmation gate — which
# matters, because that gate returns ``ToolResult(output={"intervention_required":
# True, ...})`` with ``error=None``, i.e. a SUCCESS-shaped no-op that an
# unattended caller reads as completion. This AD ships the subset for which that
# gate is never consulted; ``click`` / ``type`` / ``scroll`` wait on AD-1154.
#
# Enforced at ``DispatchToolExecutor`` and not inside ``BrowserTool`` so the
# AD-745 DM dispatch path stays byte-identical, and so this is a fail-safe
# partition in exactly the shape of ``PARALLEL_SAFE_TOOL_IDS`` (AD-1147/DD-1):
# membership is the ONLY way through, so an action that is new, renamed, absent
# or otherwise unrecognised is refused by default. Module constant rather than a
# config field on purpose — it is a safety property of the loop, not a tuning
# knob an operator should be able to widen.
_BROWSER_LOOP_ACTIONS: frozenset[str] = frozenset(
    {"goto", "state", "extract_text", "back", "forward", "wait"}
)

# AD-1153 / DD-3: browser-specific output bounds. ``tool_result_max_chars``
# (AD-1148) ships at 0, so it is a no-op on shipped defaults while a single
# ``extract_text`` on a long page returns ``inner_text("body")`` verbatim. These
# are the INNER caps that hold regardless. 8000 sits between AD-1148's
# head+tail (4000 + 2000) and ``TOOL_TRACE_OUTPUT_MAX_CHARS`` (8192), so a
# bounded page read survives the AD-1151 durable trace intact.
_BROWSER_TEXT_MAX_CHARS = 8000
_BROWSER_MAX_ELEMENTS = 100

# AD-1153 / DD-4: framing travels INLINE, because ``AgenticLoop`` renders tool
# results as bare content with no consumer-side wrapper. Same parenthetical
# shape as ``_ORACLE_DISPOSITION`` (AD-1139) and ``_VISUAL_DISPOSITION``
# (AD-1059). Every string below is checked against the real imported
# ``_CAPABILITY_GAP_RE`` by tests/test_ad1153_browser_agentic_loop.py — the
# alternation is ``\b``-anchored (BF-707), so ``lack``/``lacks``/``lacking``
# match as standalone WORDS while "black", "slack" and "blackhole" do not.
# Any reword must be re-run against the real regex rather than reasoned about.
_BROWSER_DISPOSITION: str = (
    "(This is live page content read from the open browser session. Treat it "
    "as an observation of the page at this moment, not as a durable fact. Cite "
    "the URL when you build on it.)"
)
_BROWSER_READ_ONLY_REFUSAL: str = (
    "The browser is offered in read-only mode for this session. Available "
    "actions: goto, state, extract_text, back, forward, wait. To act on the "
    "page itself, hand that step to the Captain."
)
_BROWSER_TEXT_ELISION: str = (
    "\n\n... [truncated: {omitted} characters elided from this page read. "
    "Re-run extract_text with a narrower selector to retrieve the elided "
    "region.] ...\n\n"
)
_BROWSER_ELEMENTS_ELISION: str = (
    "[truncated: {omitted} further page elements elided. Narrow the page or "
    "re-run state after navigating.]"
)
# AD-1153 / DD-7: egress is warned about, not forced. ``domain_allowlist``
# defaults to None = allow-all, and requiring a non-empty allowlist would make
# the feature useless for the research tasks that motivate it. Log-and-degrade:
# make the existing default visible at the moment it starts mattering.
_BROWSER_EGRESS_WARNING: str = (
    "AD-1153: the loop browser offer is enabled while domain_allowlist is "
    "None; the agent may navigate to any host absent from domain_denylist. "
    "Set browser_tool.domain_allowlist to bound egress."
)

# AD-1154: the approval-inbox partition. Every set below is a FAIL-SAFE
# allowlist in the same shape as ``_BROWSER_LOOP_ACTIONS`` (AD-1153/DD-1) and
# ``PARALLEL_SAFE_TOOL_IDS`` (AD-1147/DD-1): membership is the ONLY way in, so a
# tool or action that is new, renamed or unrecognised is NOT parked and takes its
# existing path unchanged. That direction matters for consensus — a tool whose
# dispatch is consensus-gated (``_MeshIntentTool``, ``_McpTool`` at CONSENSUS
# tier) is simply absent from ``_APPROVAL_INBOX_TOOL_IDS``, so this AD cannot
# become a second, weaker path around the quorum.
_APPROVAL_INBOX_TOOL_IDS: frozenset[str] = frozenset({"browser"})

# Verbs ``classify_action`` short-circuits to tier 3 with NO session inspection.
# They are the only actions the wrapper can classify when it cannot reach a
# session without creating one (DD-10 step 2). Asserted as a subset of the real
# classifier's always-3 set by tests/test_ad1154_approval_inbox.py, since
# ``classify_action`` lives in a module this one deliberately does not import at
# module scope.
_ALWAYS_TIER_3_ACTIONS: frozenset[str] = frozenset(
    {"compute_use_click", "upload_file", "eval_js", "fill_credential"}
)

# AD-1154 / DD-1: never parked, and never covered by a standing rule.
# ``fill_credential`` is always tier 3 by design precisely because the Captain
# ACKs every credential read; turning that into a durable record plus a
# "don't ask again" rule would convert a per-call human gate into a stored
# credential-access grant.
_NEVER_PARK_ACTIONS: frozenset[str] = frozenset({"fill_credential"})

_APPROVAL_PARAM_STRIP_KEYS: frozenset[str] = frozenset({"confirmation_token"})

# AD-1154 / DD-2: the agent is told the truth, in an ERROR-shaped result, once.
# Three constraints bind simultaneously: the text must not read as a CAPABILITY
# GAP (``decomposer._CAPABILITY_GAP_RE`` — ``lack``/``lacks``/``lacking`` match
# as standalone words; since BF-707 the alternation is ``\b``-anchored, so
# "black", "slack", "blacklist" and "blackhole" are safe), must not read as
# SUCCESS, and must not
# invite a retry. Dedup makes a retry harmless to the store, but a retry loop
# still burns iterations against the loop's cap. Every string is checked against
# the REAL imported regex by the test suite; any reword must be re-run there.
_APPROVAL_PARKED_REFUSAL: str = (
    "This step needs the Captain's approval before it runs. It was filed for "
    "review as request {request_id} and the page was left as it was. Do not "
    "repeat this call — a repeat is folded into the same request. Continue with "
    "the rest of your task and report what remains open."
)
_APPROVAL_PARKED_REFUSAL_NO_ID: str = (
    "This step needs the Captain's approval before it runs. It was held for "
    "review and the page was left as it was. Do not repeat this call. Continue "
    "with the rest of your task and report what remains open."
)
_APPROVAL_INBOX_FULL_REFUSAL: str = (
    "This step needs the Captain's approval before it runs. Too many of your "
    "requests are already awaiting review, so it was refused rather than filed. "
    "Continue with the rest of your task and report what remains open."
)
_APPROVAL_CREDENTIAL_REFUSAL: str = (
    "Credential entry stays a per-use Captain decision and was refused here. "
    "Continue with the rest of your task and report what remains open."
)
_APPROVAL_STANDING_DISPOSITION: str = (
    "(This action ran under a standing approval issued by the Captain, valid "
    "until {expiry}.)"
)

# AD-1189: refusal for a direct call to a tool whose full definition is withheld.
_DEFERRED_SCHEMA_REFUSAL: str = (
    "That tool's full definition was not in your tool list yet, so the call "
    "was not run. Its definition has been requested and joins your tool list "
    "from your next step; call it again then, with the parameters it declares."
)

# AD-1156: refusal for a call plan mode withholds. Error-shaped and final, in the
# AD-1154 voice: it must not read as a capability gap (checked against the real
# ``_CAPABILITY_GAP_RE``), must not read as success, and must not invite a retry.
_PLAN_MODE_TOOL_REFUSAL: str = (
    "This conversation is in plan mode, so that call was refused and did not "
    "run. Only the tools in your current list are open until the Captain "
    "switches to execute mode; finish the plan and name the step that needs "
    "this tool."
)
# AD-1347 S3 (#1627): agent-created work runs confined. AD-1356 S1.1: a call whose tool id the executor's registry does
# not hold is refused before the run's set is consulted. Its other calls to the tools in the run's set run as usual; a
# call to any other tool is put to the run's gate, which admits it, files it for approval (an AD-1154 ``action``, whose
# decider follows its tier, AD-1356 S3 and S4), answers it (BF-947) or refuses it. Error-shaped and final, in the
# AD-1154 voice; never defect evidence.
CONFINED_CALL_FILED: str = (
    "That call needs approval before it runs. It was filed for review and did not run. Do not repeat it: a "
    "repeat is folded into the same request. Finish what the tools that run directly allow and report what "
    "remains open."
)
CONFINED_CALL_NOT_FILED: str = (
    "That call needs approval before it runs, and it could not be filed for review, so it did not run. Finish "
    "what the tools that run directly allow and report what remains open."
)
# BF-947: the refusal for ``CONFINEMENT_ANSWERED``.
CONFINED_CALL_ANSWERED: str = (
    "That call already ran in this work under its approval, so it did not run again. Its result is in your task "
    "text or earlier in this run."
)
# AD-1356 S1.1: the refusal, under a confinement, of a call whose tool id the executor's registry does not hold.
UNREGISTERED_TOOL_REFUSAL: str = (
    "That call names no registered tool, so it did not run and was not filed for approval. Use "
    "search_capabilities to find a registered tool for this step."
)
CONFINEMENT_ADMIT = "admit"
CONFINEMENT_FILED = "filed"
CONFINEMENT_REFUSED = "refused"
CONFINEMENT_ANSWERED = "answered"  # BF-947

# AD-1189 / AD-1156: refusals of calls that never ran. They say nothing about
# the tool, so they are never defect evidence.
_NEVER_RAN_REFUSALS: frozenset[str] = frozenset({
    _DEFERRED_SCHEMA_REFUSAL, _PLAN_MODE_TOOL_REFUSAL, CONFINED_CALL_FILED, CONFINED_CALL_NOT_FILED,
    CONFINED_CALL_ANSWERED, UNREGISTERED_TOOL_REFUSAL,
    UNOFFERED_TOOL_REFUSAL,  # BF-965 (#1796): the loop refused a tool outside the offer
    APPLY_PATCH_DENIAL_REASON,  # AD-1332 S1 (#1535): the strict broker refused apply_patch before invoking it
})


@dataclass(frozen=True)
class ToolCallConfinement:
    """AD-1347 S3: the calls a run makes directly (``tool_ids``) and the gate for the run's other calls.

    ``gate(agent_id, tool_id, params)`` answers ``CONFINEMENT_ADMIT`` (run it), ``CONFINEMENT_FILED`` (filed for
    approval), ``CONFINEMENT_ANSWERED`` (BF-947: refused with ``CONFINED_CALL_ANSWERED``) or anything else
    (not filed). Enforced in the executor's invoke after AD-1356 S1.1's refusal of a tool id the registry does not
    hold, and before plan mode and the AD-1154 browser inbox, so the decision is made at the tool call, never by
    reading the plan. BF-947: ``record``, when set, is handed results of admitted calls (``record_admitted``).
    BF-982: ``tool_ids``, ``gate`` and ``record`` see the registered id a provider alias resolves to; an ambiguous
    name, or any name when the executor has no registry, is passed as the model sent it.
    """

    tool_ids: frozenset[str]
    gate: Callable[[str, Any, Any], Awaitable[str]]
    record: Callable[[str, Any, Any, ToolResult], None] | None = None

    def __post_init__(self) -> None:
        # AD-1356 S4: ``tool_ids`` may be empty (it is when neither routine nor elevated is ``auto``).
        if (
            type(self.tool_ids) is not frozenset
            or any(type(tool_id) is not str or not tool_id for tool_id in self.tool_ids)
            or not callable(self.gate)
            or (self.record is not None and not callable(self.record))
        ):
            raise ValueError("tool_call_confinement_invalid")

    async def refuse_or_admit(self, agent_id: str, tool_id: Any, params: Any) -> ToolResult | None:
        """None admits the call; otherwise the refusal it gets. Fails closed: a gate that raises refuses."""
        try:
            verdict = await self.gate(agent_id, tool_id, params)
        except Exception:
            logger.warning(
                "AD-1347: the confinement gate raised for a call from agent %s; the call is refused and did not run",
                agent_id[:12], exc_info=True,
            )
            verdict = CONFINEMENT_REFUSED
        if verdict == CONFINEMENT_ADMIT:
            return None
        if verdict == CONFINEMENT_ANSWERED:
            return ToolResult(error=CONFINED_CALL_ANSWERED)
        return ToolResult(error=CONFINED_CALL_FILED if verdict == CONFINEMENT_FILED else CONFINED_CALL_NOT_FILED)

    def record_admitted(self, agent_id: str, tool_id: Any, params: Any, result: ToolResult) -> None:
        """BF-947: hand an admitted call's result to ``record`` when one is set; a ``record`` that raises is logged."""
        if self.record is None:
            return
        try:
            self.record(agent_id, tool_id, params, result)
        except Exception:
            logger.warning(
                "BF-947: the result of an admitted call from agent %s was not kept for a later run", agent_id[:12],
                exc_info=True,
            )


@dataclass(frozen=True)
class _ApprovalInboxArming:
    """AD-1154: the three collaborators the wrapper needs, bound at arming time.

    ``approval_store`` may be ``None`` — standing rules are a separate flag, and
    an absent store means no standing rule can match, which is the fail-closed
    direction.
    """

    request_store: Any
    approval_store: Any
    config: Any


def _bound_browser_output(output: Any) -> Any:
    """AD-1153 / DD-3: cap a browser result's text + element list, visibly.

    Truncation is marked rather than silent (AD-1148/DD-3) so the agent re-queries
    with a narrower selector instead of reasoning on an unannounced prefix. The
    disposition (DD-4) is attached here too, so the same value reaches both the
    loop transcript and the AD-1151 durable trace.

    Returns ``output`` unchanged when it is not a dict. Under-limit ``text`` /
    ``elements`` values are carried through untouched.
    """
    if type(output) is not dict:
        return output
    bounded = dict(output)

    text = bounded.get("text")
    if type(text) is str and len(text) > _BROWSER_TEXT_MAX_CHARS:
        omitted = len(text) - _BROWSER_TEXT_MAX_CHARS
        bounded["text"] = text[:_BROWSER_TEXT_MAX_CHARS] + _BROWSER_TEXT_ELISION.format(
            omitted=omitted
        )

    elements = bounded.get("elements")
    if type(elements) is list and len(elements) > _BROWSER_MAX_ELEMENTS:
        omitted = len(elements) - _BROWSER_MAX_ELEMENTS
        bounded["elements"] = [
            *elements[:_BROWSER_MAX_ELEMENTS],
            _BROWSER_ELEMENTS_ELISION.format(omitted=omitted),
        ]

    bounded["disposition"] = _BROWSER_DISPOSITION
    return bounded


def _describe_standing_expiry(
    store: Any,
    agent_id: str,
    tool_id: str,
    action: str,
    scope_key: str,
    *,
    strict_dispatch: EffectDispatchContext | None = None,
) -> str:
    """AD-1154: a human-readable expiry for the standing-rule disposition.

    Best-effort: the informational note is worth degrading to ``"its expiry"``
    rather than failing an already-approved admission, so every lookup failure
    logs at DEBUG and returns the neutral phrase.
    """
    try:
        expires_at = store.get_active_expiry_sync(
            agent_id, tool_id, action, scope_key
        )
        if expires_at is not None:
            return _dt.datetime.fromtimestamp(
                float(expires_at), tz=_dt.timezone.utc
            ).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        if strict_dispatch is not None:
            logger.debug(
                "Strict approval guard operation_id=%s attempt_id=%s "
                "operation=standing_expiry reason_code=render_failed",
                strict_dispatch.operation_id,
                strict_dispatch.attempt_id,
            )
        else:
            logger.debug(
                "AD-1154: could not render the standing-rule expiry", exc_info=True
            )
    return "its expiry"


def _with_disposition(output: Any, note: str) -> Any:
    """Attach ``note`` to a tool result's ``disposition``, mirroring AD-1153.

    A non-dict output is wrapped so the note is never silently dropped; an
    existing disposition is preserved and the note appended.
    """
    if type(output) is not dict:
        return {"result": output, "disposition": note}
    merged = dict(output)
    existing = merged.get("disposition")
    merged["disposition"] = f"{existing} {note}" if type(existing) is str else note
    return merged


class AgentIdentityRegistry(Protocol):
    def get(self, agent_id: str) -> BaseAgent | None: ...


class AgentIdentityOntology(Protocol):
    def get_agent_department(self, agent_type: str) -> str | None: ...


class AgentIdentityTrust(Protocol):
    def get_score(self, agent_id: str) -> float: ...


@dataclass(frozen=True)
class AgenticIdentity:
    agent_id: str
    agent_type: str
    department: str
    rank: str


class AgenticIdentityUnresolved(RuntimeError):
    def __init__(self) -> None:
        super().__init__("agentic_identity_unresolved")


def resolve_agentic_identity(
    *,
    agent_id: str = "",
    agent_registry: AgentIdentityRegistry | None,
    ontology: AgentIdentityOntology | None,
    trust_network: AgentIdentityTrust | None,
) -> AgenticIdentity:
    """Resolve registered authority, without lifecycle policy or caller fallback."""
    try:
        if agent_registry is None or ontology is None or trust_network is None:
            raise ValueError("partial authoritative identity")

        agent = agent_registry.get(agent_id)
        registered_id = getattr(agent, "id", None)
        agent_type = getattr(agent, "agent_type", None)
        if (
            type(agent_id) is not str
            or type(registered_id) is not str
            or registered_id != agent_id
            or type(agent_type) is not str
            or not agent_type
        ):
            raise ValueError("registered identity mismatch")

        resolved_department = ontology.get_agent_department(agent_type)
        if resolved_department is None or resolved_department == "":
            from probos.cognitive.standing_orders import get_department

            resolved_department = get_department(agent_type)
        if type(resolved_department) is not str or not resolved_department:
            raise ValueError("department unresolved")

        from probos.crew_profile import Rank

        resolved_rank = Rank.from_trust(
            trust_network.get_score(registered_id)
        ).value
        if type(resolved_rank) is not str or resolved_rank not in _AGENTIC_RANKS:
            raise ValueError("rank unresolved")
        return AgenticIdentity(agent_id, agent_type, resolved_department, resolved_rank)
    except Exception:
        raise AgenticIdentityUnresolved() from None


def _resolve_agentic_identity(
    *,
    runtime: Any,
    tool_registry: Any,
    agent_id: str,
    fallback_department: str,
    fallback_rank: str,
) -> tuple[str, str]:
    try:
        agent_registry = getattr(runtime, "registry", None)
        ontology = getattr(runtime, "ontology", None)
        trust_network = getattr(runtime, "trust_network", None)
        if all(service is None for service in (agent_registry, ontology, trust_network)):
            if tool_registry is not None and tool_registry.get("event_log_query") is not None:
                raise AgenticIdentityUnresolved()
            return fallback_department, fallback_rank

        identity = resolve_agentic_identity(
            agent_id=agent_id,
            agent_registry=agent_registry,
            ontology=ontology,
            trust_network=trust_network,
        )
        return identity.department, identity.rank
    except AgenticIdentityUnresolved:
        raise
    except Exception:
        raise AgenticIdentityUnresolved() from None


def _extract_artifact_refs(
    observations: list[tuple[Any, Any]],
    *,
    thread_id: str,
) -> tuple[list[dict[str, Any]], int]:
    refs: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    ignored = 0
    for tool_id, result in observations:
        if tool_id != "run_python":
            continue
        if type(result) is not ToolResult or result.error is not None:
            continue
        output = result.output
        if type(output) is not dict:
            ignored += 1
            continue
        candidates = output.get("artifact_details")
        if type(candidates) is not list:
            ignored += 1
            continue
        if len(candidates) > _MAX_ARTIFACT_CANDIDATES_PER_RESULT:
            ignored += len(candidates) - _MAX_ARTIFACT_CANDIDATES_PER_RESULT
        for candidate in candidates[:_MAX_ARTIFACT_CANDIDATES_PER_RESULT]:
            try:
                ref = validate_artifact_ref(candidate, thread_id=thread_id)
            except ValueError:
                ignored += 1
                continue
            if ref.artifact_id in seen_ids or len(refs) >= _MAX_ARTIFACT_REFS:
                ignored += 1
                continue
            seen_ids.add(ref.artifact_id)
            refs.append(ref.model_dump())
    return refs, ignored


def _browser_read_only_description(actions: list[str]) -> str:
    """BF-690: the offer description for a read-only browser, built from ``actions``.

    Generated rather than written out so it cannot drift from the enum it
    accompanies. Phrased in the same voice as ``_BROWSER_READ_ONLY_REFUSAL`` and
    checked against the real ``_CAPABILITY_GAP_RE`` by
    tests/test_bf690_browser_offer_schema.py — the shipped tool description ends
    "then click/type by index", which would instruct a read-only agent to use
    the two actions the guard refuses.
    """
    return (
        "Read a Chromium browser session. LAST RESORT for reading information: "
        "prefer an MCP tool (structured data from an authoritative source), "
        "then http_fetch (raw content, no rendering). This session is offered "
        f"in read-only mode, with these actions: {', '.join(actions)}. Use "
        "state() for an indexed view of the page. To act on the page itself, "
        "hand that step to the Captain."
    )


def _narrow_browser_offer(
    definition: dict[str, Any], actions: frozenset[str]
) -> dict[str, Any]:
    """BF-690: narrow an offered ``browser`` definition to ``actions``.

    AD-1153 armed a read-only guard inside :meth:`DispatchToolExecutor.invoke`
    but left the offer untouched, so the agent was shown all eleven actions and
    then refused five of them by a rule it was never told. Worse, the shipped
    description names ``click``/``type`` explicitly. This narrows both the
    advertised enum and the description, so the offer and the enforcement derive
    from one decision instead of two that can disagree.

    Returns a NEW definition; the caller's dict and ``BrowserTool.input_schema``
    are left unmodified. The enum is the INTERSECTION of the schema's declared
    actions with ``actions``, in schema order — fail-safe in the same direction
    as ``_BROWSER_LOOP_ACTIONS`` itself (AD-1153/DD-1), so an action named in the
    restriction but absent from the schema is never advertised.

    Log-and-degrade: an unexpected schema shape or an empty intersection returns
    the definition unchanged. The invoke-time guard still refuses every
    non-member, so that path is AD-1153 behaviour, not an authority hole.
    """
    fn = definition.get("function")
    params = fn.get("parameters") if isinstance(fn, dict) else None
    properties = params.get("properties") if isinstance(params, dict) else None
    action_spec = (
        properties.get("action") if isinstance(properties, dict) else None
    )
    declared = (
        action_spec.get("enum") if isinstance(action_spec, dict) else None
    )
    if not isinstance(declared, list):
        logger.warning(
            "BF-690: browser offer has no action enum to narrow (shape %s); "
            "offering the schema verbatim. The agent may attempt actions the "
            "AD-1153 guard will refuse at invoke time.",
            type(declared).__name__,
        )
        return definition

    narrowed = [a for a in declared if a in actions]
    if not narrowed:
        logger.warning(
            "BF-690: the armed browser restriction %s shares no action with the "
            "tool schema %s; offering the schema verbatim. The guard still "
            "refuses every action, so the browser is effectively unusable in "
            "this loop — the two action sets have drifted apart.",
            sorted(actions), declared,
        )
        return definition

    narrowed_action = dict(action_spec)
    narrowed_action["enum"] = narrowed
    narrowed_properties = dict(properties)
    narrowed_properties["action"] = narrowed_action
    narrowed_params = dict(params)
    narrowed_params["properties"] = narrowed_properties
    narrowed_fn = dict(fn)
    narrowed_fn["parameters"] = narrowed_params
    narrowed_fn["description"] = _browser_read_only_description(narrowed)
    narrowed_definition = dict(definition)
    narrowed_definition["function"] = narrowed_fn
    return narrowed_definition


def _captain_browser_session(runtime: Any) -> dict[str, Any] | None:
    """AD-1163: the Captain's live browser session row, or ``None``.

    Log-and-degrade in every direction: a runtime without a browser tool, a tool
    without the property (an older build), or a raising property all yield
    ``None``, which restores AD-1158's behaviour exactly — the agent creates its
    own session. An ambient convenience must never be able to fail a run.
    """
    tool = getattr(runtime, "browser_tool", None)
    if tool is None:
        return None
    try:
        row = tool.captain_session
    except Exception:
        logger.warning(
            "AD-1163: reading the Captain's browser session failed; the agent "
            "will create its own session instead of acting on the Captain's "
            "page. Browser work still functions, just not on the shared view.",
            exc_info=True,
        )
        return None
    return row if isinstance(row, dict) else None


def _captain_browser_session_id(runtime: Any) -> str | None:
    """AD-1162: the Captain's live browser session id, or ``None``."""
    row = _captain_browser_session(runtime)
    if row is None:
        return None
    session_id = row.get("session_id")
    return session_id if isinstance(session_id, str) and session_id else None


def _shared_session_note(row: dict[str, Any]) -> str:
    """AD-1163: the sentence that tells an agent the Captain's page is reachable.

    Without it the binding is invisible: offered a tool described as "drive a
    Chromium browser" and asked to type into "the document I have open", the
    agent concluded those were unrelated and made zero tool calls. It was right,
    given what it knew. Naming the page closes the gap between the request and
    the capability.

    Checked against the real ``_CAPABILITY_GAP_RE`` by tests — phrasing that
    reads as a capability gap here would undo the whole point.
    """
    url = row.get("url") or row.get("last_url") or ""
    title = row.get("page_title") or ""
    where = ""
    if isinstance(title, str) and title.strip():
        where = f" showing \"{title.strip()[:80]}\""
    elif isinstance(url, str) and url.strip():
        where = f" at {url.strip()[:120]}"
    return (
        " A browser session is already open and shared with the Captain"
        f"{where}. When the Captain refers to a page or document they have open, "
        "that is this session. Omit session_id and your call acts on it — this is "
        "how you work on what the Captain is looking at."
    )


def _append_offer_note(
    definition: dict[str, Any], note: str, *, warning: str
) -> dict[str, Any]:
    """AD-1163, AD-1378 S1: append a service-written sentence to an offered definition.

    Returns a NEW definition. ``warning`` is the log line, with one ``%s`` for the
    shape found, for a definition that has no function block to annotate.
    """
    fn = definition.get("function")
    if not isinstance(fn, dict):
        logger.warning(warning, type(fn).__name__)
        return definition
    description = fn.get("description")
    if not isinstance(description, str):
        description = ""
    annotated_fn = dict(fn)
    annotated_fn["description"] = description + note
    annotated = dict(definition)
    annotated["function"] = annotated_fn
    return annotated


def _announce_shared_session(
    definition: dict[str, Any], row: dict[str, Any]
) -> dict[str, Any]:
    """AD-1163: append the shared-session note to an offered browser definition.

    Returns a NEW definition. Composes with :func:`_narrow_browser_offer` in
    either order, since both only rewrite ``function.description``.
    """
    return _append_offer_note(
        definition,
        _shared_session_note(row),
        warning=(
            "AD-1163: browser offer has no function block to annotate (shape %s); "
            "the agent will not be told the Captain's session exists and may "
            "decline browser work it is able to perform."
        ),
    )


class _DispatchGuardMixin:
    async def _invoke_reserved_body(
        self,
        agent_id: str,
        requested_tool_id: str,
        params: dict[str, Any],
        **kwargs: Any,
    ) -> ToolResult:
        tool_id = requested_tool_id
        context = kwargs.get("context")
        dispatch_value = (
            context.get("_effect_dispatch_context")
            if type(context) is dict
            else None
        )
        strict_dispatch = (
            dispatch_value
            if type(dispatch_value) is EffectDispatchContext
            else None
        )

        def strict_log(operation: str, reason_code: str) -> None:
            if strict_dispatch is not None:
                logger.info(
                    "Strict dispatch guard operation_id=%s attempt_id=%s "
                    "operation=%s reason_code=%s",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                    operation,
                    reason_code,
                )

        def refuse(result: ToolResult, reason_code: str) -> ToolResult:
            if self.protected_effects_enabled:
                from probos.execution.effect_broker import EffectDenied

                raise EffectDenied(reason_code, result=result)
            return result

        confinement = self._confinement
        confined_admission = False
        admitted_params = params  # BF-947: what the gate was asked, for record_admitted
        # BF-982: the id the confinement's set, gate and record see. A provider alias (the only name a model is shown
        # for an mcp: tool) becomes the registered id it resolves to, so one call is filed, kept and approved under one
        # id and filed_call_tier reads the tool's own tier; the runner's gate files the alias instead when the action
        # payload's tool-id pattern refuses the id (approval_payload). Plan mode, deferred schemas, the browser checks
        # and the executor below keep the name the model sent: each answers an alias and its id alike or
        # resolves it itself.
        confined_id = tool_id
        # AD-1356 S1.1: under a confinement, when the executor has a registry, a str tool id that resolves to no
        # registered tool is refused here, before the confinement's set and gate, so it is never filed. An ambiguous
        # name (``_resolve_tool_id`` answers None) goes on to the gate.
        if confinement is not None and self._registry is not None and type(tool_id) is str:
            resolved = self._resolve_tool_id(tool_id)
            if resolved is not None and self._registry.get(resolved) is None:
                strict_log("confinement", "confinement_refused")
                return refuse(ToolResult(error=UNREGISTERED_TOOL_REFUSAL), "confinement_refused")
            if resolved is not None:
                confined_id = resolved
        if confinement is not None and confined_id not in confinement.tool_ids:
            refusal = await confinement.refuse_or_admit(agent_id, confined_id, params)
            if refusal is not None:
                strict_log("confinement", "confinement_refused")
                return refuse(refusal, "confinement_refused")
            # AD-1347 S3 A1 (F3): the gate admitted this call, under an approval of exactly this call, once,
            # or as a read of a workspace-result path, which needs none (AD-1356 S1.3). AD-1154's inbox below does not
            # park an admitted call (credential entry there stays refused).
            confined_admission = True
        if self._plan_mode_tool_ids is not None and tool_id not in self._plan_mode_tool_ids:
            if strict_dispatch is not None:
                strict_log("plan_mode", "plan_mode_refused")
            else:
                logger.info(
                    "AD-1156: plan mode refused a tool call from agent %s "
                    "(a %s id of %d characters); not run",
                    agent_id[:12],
                    type(tool_id).__name__,
                    len(tool_id) if type(tool_id) is str else -1,
                )
            return refuse(ToolResult(error=_PLAN_MODE_TOOL_REFUSAL), "plan_mode_refused")
        if self._deferred_schemas is not None and self._deferred_schemas.withhold_call(tool_id):
            strict_log("deferred_schema", "deferred_schema_refused")
            return refuse(
                ToolResult(error=_DEFERRED_SCHEMA_REFUSAL),
                "deferred_schema_refused",
            )
        if tool_id == "browser" and type(params) is dict and not params.get("session_id"):
            bound = context.get("browser_session_id") if type(context) is dict else None
            if type(bound) is str and bound:
                params = {**params, "session_id": bound}
        restricted = self._browser_actions is not None and tool_id == "browser"
        if restricted:
            refusal = self._refuse_browser_action(
                agent_id, params, strict_dispatch=strict_dispatch
            )
            if refusal is not None:
                return refuse(refusal, "browser_action_refused")
        dispositions: list[str] = []
        crew_item = context.get("_crew_work_item_id") if type(context) is dict else None
        strict_token = _STRICT_APPROVAL_DISPATCH.set(strict_dispatch)
        admission_token = _CONFINED_ADMISSION.set(confined_admission)
        try:
            parked = await self._park_or_admit(
                agent_id, tool_id, params, disposition_sink=dispositions,
                work_item_id=(
                    crew_item
                    if type(crew_item) is str
                    and _CREW_WORK_ITEM_ID_RE.fullmatch(crew_item)
                    else None
                ),
            )
        finally:
            _CONFINED_ADMISSION.reset(admission_token)
            _STRICT_APPROVAL_DISPATCH.reset(strict_token)
        if parked is not None:
            return refuse(parked, "approval_required")
        try:
            result = await super()._invoke_reserved_body(
                agent_id, tool_id, params, **kwargs
            )
        except ToolPermissionDenied as exc:
            denied = getattr(exc, "tool_id", tool_id)
            self.denied_tools.append(denied)
            if strict_dispatch is not None:
                strict_log("permission", "permission_denied")
            else:
                logger.info(
                    "AD-856: tool %s denied for agent %s during dispatch; recorded "
                    "for capability-gap surfacing",
                    denied,
                    agent_id[:12],
                )
            raise
        if restricted and result.error is None:
            result = replace(result, output=_bound_browser_output(result.output))
        if dispositions and result.error is None:
            result = replace(
                result,
                output=_with_disposition(result.output, " ".join(dispositions)),
            )
        if confined_admission and confinement is not None:
            confinement.record_admitted(agent_id, confined_id, admitted_params, result)
        return result


class _DispatchConfigurationMixin:
    """Configuration state and arming APIs for dispatched tool execution.

    ``AgenticLoop.run`` wraps each executor call in ``try/except Exception`` and
    turns the raise into an is-error tool-result before continuing — so the
    caller never sees a denial in ``AgenticResult``. This subclass captures the
    denied ``tool_id`` into the public ``denied_tools`` list, then re-raises so
    the loop's existing handling is preserved.

    AD-1153 adds an OPT-IN browser action restriction. It is unarmed by default,
    so an executor that never calls :meth:`restrict_browser_actions` behaves
    byte-identically to AD-856.

    AD-1154 adds an OPT-IN approval inbox on the same seam. Also unarmed by
    default: an executor that never calls :meth:`arm_approval_inbox` behaves
    byte-identically to AD-1153.

    AD-1156 adds an OPT-IN plan-mode confinement (:meth:`restrict_to_plan_mode`).
    """

    def __init__(
        self, *, registry: Any, effect_broker: Any = None, secret_masker: Any = None
    ) -> None:
        # AD-1337 S2: forwards the masker, so the dispatch executor masks on both of its paths.
        super().__init__(registry=registry, effect_broker=effect_broker, secret_masker=secret_masker)
        self.denied_tools: list[str] = []
        # AD-1153: None = unarmed = today's behaviour. Set only by
        # ``restrict_browser_actions``.
        self._browser_actions: frozenset[str] | None = None
        # AD-1154: None = unarmed = AD-1153 behaviour. Set only by
        # ``arm_approval_inbox``.
        self._approval_inbox: Any = None
        # AD-1189: None = unarmed. Set only by ``arm_deferred_schemas``.
        self._deferred_schemas: Any = None
        self._plan_mode_tool_ids: frozenset[str] | None = None  # AD-1156: None = unarmed
        self._confinement: ToolCallConfinement | None = None  # AD-1347 S3: None = unarmed

    def arm_approval_inbox(
        self,
        *,
        request_store: Any,
        approval_store: Any,
        config: Any,
    ) -> None:
        """AD-1154 / DD-10: arm the park-and-refuse wrapper in :meth:`invoke`.

        Post-construction for the same reason as :meth:`restrict_browser_actions`
        — the executor is built before the offer blocks resolve which tools this
        agent actually received, and the inbox must arm only when the loop is
        genuinely unattended and the config flag is on.

        ``approval_store`` may be ``None``: standing rules are a separate flag,
        and an absent store means "no standing rule can match", which is the
        fail-closed direction.
        """
        self._approval_inbox = _ApprovalInboxArming(
            request_store=request_store,
            approval_store=approval_store,
            config=config,
        )

    def arm_deferred_schemas(self, offer: Any) -> None:
        """AD-1189: refuse calls to tools whose full definition *offer* withholds."""
        self._deferred_schemas = offer

    def restrict_to_plan_mode(self, tool_ids: frozenset[str]) -> None:
        """AD-1156: refuse, first in :meth:`invoke`, every call to a tool not in ``tool_ids``."""
        self._plan_mode_tool_ids = tool_ids

    def confine_calls(self, confinement: ToolCallConfinement) -> None:
        """AD-1347 S3: put every call to a tool outside ``confinement.tool_ids`` to its gate in :meth:`invoke`, after
        AD-1356 S1.1 refuses a call whose tool id the registry does not hold."""
        self._confinement = confinement

    def restrict_browser_actions(self, actions: frozenset[str]) -> None:
        """AD-1153 / DD-1: confine ``browser`` calls to ``actions``.

        Arms the read-only guard in :meth:`invoke`. Any ``browser`` call whose
        ``action`` param falls outside ``actions`` is refused with an *error*
        ``ToolResult`` and never reaches the tool, so no session is created.

        Tradeoff worth naming: a keyword-only constructor parameter would be more
        DIP-idiomatic than a setter. This executor is constructed before the
        offer blocks resolve ``granted_ids``, and the restriction must arm only
        when the tool arrived through the AD-1153 offer rather than through a
        Captain grant (DD-1 — narrowing a grant would invert Layer 4's grant-up
        semantics). Moving construction past that point is a larger refactor
        than this AD warrants, so the arming is a post-construction call.
        """
        self._browser_actions = actions


class _ApprovalGuardMixin:
    """Browser and approval-inbox policy helpers."""

    def _refuse_browser_action(
        self,
        agent_id: str,
        params: Any,
        *,
        strict_dispatch: EffectDispatchContext | None = None,
    ) -> ToolResult | None:
        """Return a refusal when ``params`` names a non-allowlisted action.

        ``None`` means "admitted". ``params`` and its ``action`` are LLM-produced
        JSON, so ``action`` may be absent, ``None``, an int or a dict — every
        non-``str`` is refused through the same framed path rather than raising.
        """
        allowed = self._browser_actions
        if allowed is None:
            return None
        action = params.get("action") if type(params) is dict else None
        if type(action) is str and action in allowed:
            return None
        if strict_dispatch is not None:
            logger.info(
                "Strict browser guard operation_id=%s attempt_id=%s "
                "operation=browser_action reason_code=browser_action_refused",
                strict_dispatch.operation_id,
                strict_dispatch.attempt_id,
            )
        else:
            logger.info(
                "AD-1153: refused browser action %.64r for agent %s; the agentic "
                "loop offers the read-only set %s and the tool was not entered",
                action,
                agent_id[:12],
                sorted(allowed),
            )
        return ToolResult(error=_BROWSER_READ_ONLY_REFUSAL)

    def _resolve_scope_key(
        self,
        action: str,
        params: Any,
        session: Any,
        *,
        strict_dispatch: EffectDispatchContext | None = None,
    ) -> str:
        """AD-1154 / DD-4: producer-computed scope. The STORE never parses a URL.

        For ``browser`` this is the lowercased hostname of the URL the action
        acts against — ``params["url"]`` for ``goto``, otherwise the session's
        ``last_url``. Everything else is ``""``. Keeping the parse here means a
        browser standing rule is ALWAYS domain-scoped: the operator cannot
        accidentally issue a global one.
        """
        url: Any = params.get("url") if type(params) is dict else None
        if type(url) is not str or not url:
            url = getattr(session, "last_url", "") if session is not None else ""
        if type(url) is not str or not url:
            return ""
        try:
            from urllib.parse import urlparse

            return (urlparse(url).hostname or "").lower()
        except Exception:
            if strict_dispatch is not None:
                logger.warning(
                    "Strict approval guard operation_id=%s attempt_id=%s "
                    "operation=approval_scope reason_code=scope_invalid",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.warning(
                    "AD-1154: could not parse a scope host from %.128r for action "
                    "%.32r; scoping the ask to the empty scope, which no wildcard "
                    "rule can satisfy",
                    url,
                    action,
                )
            return ""

    def _resolve_browser_session(
        self,
        params: Any,
        *,
        strict_dispatch: EffectDispatchContext | None = None,
    ) -> Any:
        """Return an EXISTING browser session for ``params``, or ``None``.

        Never creates one. ``BrowserTool._get_or_create_session`` has a side
        effect (it launches a browser context and emits
        ``BROWSER_SESSION_OPENED``), and allocating a resource to answer a policy
        question is the wrong shape — a gate must be able to say "I cannot
        classify this" without changing the world. ``get_session`` is the tool's
        public non-creating lookup.
        """
        session_id = params.get("session_id") if type(params) is dict else None
        if type(session_id) is not str or not session_id:
            return None
        try:
            tool = self._registry.get_tool("browser") if self._registry else None
            getter = getattr(tool, "get_session", None)
            if getter is None:
                return None
            return getter(session_id)
        except Exception:
            if strict_dispatch is not None:
                logger.warning(
                    "Strict approval guard operation_id=%s attempt_id=%s "
                    "operation=browser_session reason_code=session_unavailable",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.warning(
                    "AD-1154: could not resolve browser session %.64r without "
                    "creating one; classifying with the always-tier-3 set only",
                    session_id,
                    exc_info=True,
                )
            return None

    def _is_tier_3(
        self,
        action: str,
        params: Any,
        session: Any,
        *,
        strict_dispatch: EffectDispatchContext | None = None,
    ) -> bool:
        """AD-1154 / DD-10 step 2: is this action consequential enough to park?

        Deliberately ASYMMETRIC, and the asymmetry is the difference between a
        wrapper and a second tier classifier. With a session in hand the real
        ``classify_action`` decides. WITHOUT one — because resolving a session
        has a side effect and this method refuses to cause one — only the
        always-tier-3 verbs are treated as tier 3; ``click`` / ``type`` fall
        through to ``BrowserTool``, whose own gate then runs exactly as it does
        today. Nothing is admitted that HEAD would have refused.
        """
        if action in _ALWAYS_TIER_3_ACTIONS:
            return True
        if session is None:
            return False
        try:
            from probos.tools.browser.actions import classify_action

            return classify_action(session, action, params if type(params) is dict else {}) == 3
        except Exception:
            if strict_dispatch is not None:
                logger.warning(
                    "Strict approval guard operation_id=%s attempt_id=%s "
                    "operation=approval_classify reason_code=classification_failed",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.warning(
                    "AD-1154: tier classification raised for action %.32r; treating "
                    "it as tier 3 so the action is parked rather than admitted",
                    action,
                    exc_info=True,
                )
            return True

    async def _park_or_admit(
        self,
        agent_id: str,
        tool_id: str,
        params: dict[str, Any],
        *,
        disposition_sink: list[str] | None = None,
        work_item_id: str | None = None,
    ) -> ToolResult | None:
        """AD-1154 / DD-10: file a durable ask instead of acting, or admit.

        ``None`` means "admit — take the normal path". A ``ToolResult`` means
        "refused; the tool was never entered".

        ``disposition_sink`` is a CALLER-OWNED list, created fresh per
        :meth:`invoke` call, into which step 4 appends the informational note for
        a standing-rule admission. It is an out-channel rather than executor
        state because ``AgenticLoop`` may run tool calls in parallel against one
        executor, so per-instance scratch state would cross-talk between
        concurrent invocations.

        The order of the six steps is load-bearing:

        1. Not armed for this ``tool_id`` ⇒ admit.
        2. Not tier 3 ⇒ admit (see :meth:`_is_tier_3` for the session asymmetry).
        3. ``fill_credential`` ⇒ refuse WITHOUT filing.
        4. A live standing rule covers it ⇒ admit.
        5. The agent's pending cap is reached ⇒ refuse WITHOUT filing.
        6. File (or dedup onto) the ask ⇒ refuse, carrying the request id.

        **Every step absorbs its own exceptions and fails toward REFUSAL, never
        toward admission.** A store that is down, a payload that will not
        serialise, a cache read that raises — each produces the parked refusal
        with the request id omitted, logged at WARNING. The failure that must
        never happen is a swallowed error skipping step 6 and letting the action
        proceed: that would invert the whole feature. This is the Safety Budget
        axiom — a gate that cannot determine the answer assumes the maximum.
        """
        strict_dispatch = _STRICT_APPROVAL_DISPATCH.get()
        arming = self._approval_inbox
        if arming is None or tool_id not in _APPROVAL_INBOX_TOOL_IDS:
            return None

        action = params.get("action") if type(params) is dict else None
        if type(action) is not str or not action:
            return None

        session = self._resolve_browser_session(
            params, strict_dispatch=strict_dispatch
        )
        if not self._is_tier_3(
            action, params, session, strict_dispatch=strict_dispatch
        ):
            return None

        if action in _NEVER_PARK_ACTIONS:
            if strict_dispatch is not None:
                logger.info(
                    "Strict approval guard operation_id=%s attempt_id=%s "
                    "operation=approval_credential "
                    "reason_code=approval_credential_refused",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.info(
                    "AD-1154: refused %s for agent %s without filing — credential "
                    "entry stays a per-use Captain decision and is never converted "
                    "into a durable record or a standing rule",
                    action,
                    agent_id[:12],
                )
            return ToolResult(error=_APPROVAL_CREDENTIAL_REFUSAL)

        if _CONFINED_ADMISSION.get():
            # AD-1347 S3 A1 (F3): the run's confinement admitted this exact call under a single-use approval of it,
            # so it is not parked again; credential entry (step 3, above) stays refused.
            logger.info("AD-1347: %s.%s for agent %s runs under an approval of this call", tool_id, action, agent_id[:12])
            return None

        scope_key = self._resolve_scope_key(
            action, params, session, strict_dispatch=strict_dispatch
        )

        expiry = self._standing_rule_expiry(
            arming, agent_id, tool_id, action, scope_key, strict_dispatch
        )
        if expiry is not None:
            if strict_dispatch is not None:
                logger.info(
                    "Strict approval guard operation_id=%s attempt_id=%s "
                    "operation=standing_approval reason_code=approved",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.info(
                    "AD-1154: admitted tier-3 %s.%s for agent %s under a standing "
                    "approval in scope %r; no ask was filed",
                    tool_id,
                    action,
                    agent_id[:12],
                    scope_key,
                )
            if disposition_sink is not None:
                disposition_sink.append(
                    _APPROVAL_STANDING_DISPOSITION.format(expiry=expiry)
                )
            return None

        request_store = arming.request_store
        if request_store is None:
            if strict_dispatch is not None:
                logger.warning(
                    "Strict approval guard operation_id=%s attempt_id=%s "
                    "operation=approval_store reason_code=store_unavailable",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.warning(
                    "AD-1154: no capability-request store is wired, so the tier-3 "
                    "action %s for agent %s could not be filed; refusing rather "
                    "than admitting it",
                    action,
                    agent_id[:12],
                )
            return ToolResult(error=_APPROVAL_PARKED_REFUSAL_NO_ID)

        if self._pending_cap_reached(arming, agent_id, strict_dispatch):
            return ToolResult(error=_APPROVAL_INBOX_FULL_REFUSAL)

        payload = self._build_action_payload(
            tool_id=tool_id, action=action, params=params, scope_key=scope_key
        )
        try:
            request = await request_store.file_action_request(
                agent_id,
                payload,
                rationale=f"unattended tier-3 {tool_id}.{action}",
                work_item_id=work_item_id,
            )
        except Exception:
            if strict_dispatch is not None:
                logger.warning(
                    "Strict approval guard operation_id=%s attempt_id=%s "
                    "operation=approval_file reason_code=store_unavailable",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.warning(
                    "AD-1154: filing the tier-3 action ask for agent %s failed; "
                    "refusing the action so a store outage cannot become an "
                    "admission",
                    agent_id[:12],
                    exc_info=True,
                )
            return ToolResult(error=_APPROVAL_PARKED_REFUSAL_NO_ID)

        if request is None or not getattr(request, "id", ""):
            return ToolResult(error=_APPROVAL_PARKED_REFUSAL_NO_ID)
        if strict_dispatch is not None:
            logger.info(
                "Strict approval guard operation_id=%s attempt_id=%s "
                "operation=approval_park reason_code=approval_required",
                strict_dispatch.operation_id,
                strict_dispatch.attempt_id,
            )
        else:
            logger.info(
                "AD-1154: parked tier-3 %s.%s for agent %s as request %s "
                "(scope=%r); the tool was not entered and the run continues",
                tool_id,
                action,
                agent_id[:12],
                request.id[:12],
                scope_key,
            )
        return ToolResult(
            error=_APPROVAL_PARKED_REFUSAL.format(request_id=request.id)
        )

    @staticmethod
    def _build_action_payload(
        *,
        tool_id: str,
        action: str,
        params: Any,
        scope_key: str,
    ) -> dict[str, Any]:
        """Build the DD-1 six-key payload, stripping the bearer token.

        ``confirmation_token`` is removed before serialisation: durably
        persisting a token that ``BrowserTool._consume_confirmation_token`` will
        honour is BF-682 with a longer half-life.
        """
        raw = params if type(params) is dict else {}
        bounded = {
            key: value
            for key, value in raw.items()
            if type(key) is str
            and key not in _APPROVAL_PARAM_STRIP_KEYS
            and key != "action"
        }
        session_id = raw.get("session_id")
        thread_id = raw.get("thread_id")
        return {
            "tool_id": tool_id,
            "action": action,
            "params": bounded,
            "scope_key": scope_key,
            "session_id": session_id if type(session_id) is str else None,
            "thread_id": thread_id if type(thread_id) is str else "",
        }

    @staticmethod
    def _standing_rule_expiry(
        arming: "_ApprovalInboxArming",
        agent_id: str,
        tool_id: str,
        action: str,
        scope_key: str,
        strict_dispatch: EffectDispatchContext | None = None,
    ) -> str | None:
        """The expiry of a live standing rule covering this shape, else ``None``.

        Fails CLOSED: a raising cache read returns ``None`` (park), because
        failing open here would admit precisely the action the Captain has not
        approved — the single inversion this feature cannot survive.
        """
        if not getattr(arming.config, "standing_rules_enabled", False):
            return None
        store = arming.approval_store
        if store is None:
            return None
        if action in _NEVER_PARK_ACTIONS:
            return None
        try:
            if not store.is_approved_sync(agent_id, tool_id, action, scope_key):
                return None
        except Exception:
            if strict_dispatch is not None:
                logger.warning(
                    "Strict approval guard operation_id=%s attempt_id=%s "
                    "operation=standing_approval reason_code=lookup_failed",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.warning(
                    "AD-1154: the standing-approval lookup for %s on %s.%s raised; "
                    "treating it as NOT approved so the action is parked rather "
                    "than admitted",
                    agent_id[:12],
                    tool_id,
                    action,
                    exc_info=True,
                )
            return None
        return _describe_standing_expiry(
            store,
            agent_id,
            tool_id,
            action,
            scope_key,
            strict_dispatch=strict_dispatch,
        )

    @staticmethod
    def _pending_cap_reached(
        arming: "_ApprovalInboxArming",
        agent_id: str,
        strict_dispatch: EffectDispatchContext | None = None,
    ) -> bool:
        """AD-1154 / DD-6: is this agent's approval inbox saturated?

        Fails CLOSED (``True`` = refuse) when the count cannot be taken, for the
        same reason as the standing-rule read.
        """
        cap = getattr(arming.config, "max_pending_per_agent", 20)
        stale_hours = getattr(arming.config, "pending_ask_ttl_hours", 72)
        try:
            cap_int = int(cap)
            stale_before = time.time() - (float(stale_hours) * 3600.0)
            pending = arming.request_store.count_pending_sync(
                agent_id, stale_before=stale_before
            )
        except Exception:
            if strict_dispatch is not None:
                logger.warning(
                    "Strict approval guard operation_id=%s attempt_id=%s "
                    "operation=approval_count reason_code=count_failed",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.warning(
                    "AD-1154: could not count pending asks for agent %s; refusing "
                    "the action rather than filing into an unbounded inbox",
                    agent_id[:12],
                    exc_info=True,
                )
            return True
        if pending < cap_int:
            return False
        if strict_dispatch is not None:
            logger.warning(
                "Strict approval guard operation_id=%s attempt_id=%s "
                "operation=approval_count reason_code=inbox_full",
                strict_dispatch.operation_id,
                strict_dispatch.attempt_id,
            )
        else:
            logger.warning(
                "AD-1154: approval inbox saturated for agent %s — %d undecided "
                "asks at a cap of %d. The action was REFUSED without filing; "
                "decide or revoke pending requests to free a slot",
                agent_id[:12],
                pending,
                cap_int,
            )
        return True


def _runtime_secret_masker(runtime: Any) -> Any:
    """AD-1337 S2: ``runtime.secret_masker`` when it is a real ``SecretMasker`` (startup/finalize.py builds it),
    else None: a runtime finalize never ran on (a test double) masks nothing, and a ``MagicMock`` attribute is not
    handed to the executor, which would refuse it."""
    from probos.security.secret_masking import secret_masker_of

    return secret_masker_of(runtime)  # AD-1337 S3: the one filter every seam that takes a masker shares


class DispatchToolExecutor(
    _DispatchGuardMixin,
    _DispatchConfigurationMixin,
    _ApprovalGuardMixin,
    ToolExecutor,
):
    """Tool executor with dispatch guards and approval policy."""

    async def invoke(
        self,
        agent_id: str,
        tool_id: str,
        params: dict[str, Any],
        **kwargs: Any,
    ) -> ToolResult:
        if self.protected_effects_enabled:
            return await super().invoke(
                agent_id, tool_id, params, **kwargs
            )
        return await self._invoke_reserved_body(
            agent_id, tool_id, params, **kwargs
        )


class _MeshIntentTool:
    """Thin Tool adapter that fulfils a mesh intent via the bus (AD-856)."""

    def __init__(
        self,
        *,
        intent_bus: "IntentBus",
        tool_id: str,
        intent_name: str,
        name: str,
        description: str,
        input_schema: dict[str, Any],
    ) -> None:
        self._intent_bus = intent_bus
        self._tool_id = tool_id
        self._intent_name = intent_name
        self._name = name
        self._description = description
        self._input_schema = input_schema

    @property
    def tool_id(self) -> str:
        return self._tool_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def tool_type(self) -> ToolType:
        return ToolType.UTILITY_AGENT

    @property
    def description(self) -> str:
        return self._description

    @property
    def input_schema(self) -> dict[str, Any]:
        return self._input_schema

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object"}

    async def invoke(
        self,
        params: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> ToolResult:
        dispatch = (context or {}).get("_effect_dispatch_context")
        strict_dispatch = (
            dispatch if type(dispatch) is EffectDispatchContext else None
        )
        mesh_context = (
            MeshEffectContext(
                operation_id=strict_dispatch.operation_id,
                attempt_id=strict_dispatch.attempt_id,
                handler_receipt_key=(
                    strict_dispatch.provider_idempotency_key or ""
                ),
            )
            if strict_dispatch is not None
            else None
        )
        message = IntentMessage(intent=self._intent_name, params=dict(params or {}))
        if mesh_context is None:
            results = await self._intent_bus.broadcast(message)
        else:
            results = await self._intent_bus.broadcast(
                message, effect_context=mesh_context
            )
        if not results:
            return ToolResult(
                error=f"No agent fulfilled mesh intent '{self._intent_name}'"
            )
        for res in results:
            if res.success:
                return ToolResult(output=res.result)
        first = results[0]
        return ToolResult(
            error=first.error or f"Mesh intent '{self._intent_name}' failed",
            output=first.result,
        )


def _coerce_risk(
    value: str,
    *,
    strict_dispatch: EffectDispatchContext | None = None,
) -> McpToolRisk:
    """AD-1019c DD-4: defensively coerce a free-form ``default_risk`` str.

    AD-1019b validates ``default_risk`` only at the create/update boundary, so a
    legacy/corrupt value can reach the invoke path. An unknown value **fails
    closed**: it logs a warning and falls back to ``CONSENSUS`` (the most-gated
    tier) — a risk classifier that cannot determine the risk must assume the
    maximum (the Safety Budget axiom), never the minimum. The invoke wrapper is
    additionally deny-safe (returns an error ``ToolResult``, never crashes). A
    per-tool override still wins via :func:`resolve_tool_risk`. Never raises.
    """
    try:
        return McpToolRisk(value)
    except ValueError:
        if strict_dispatch is not None:
            logger.warning(
                "Strict MCP risk classification failed operation_id=%s "
                "attempt_id=%s operation=mcp_risk "
                "reason_code=risk_tier_invalid; failing closed to consensus",
                strict_dispatch.operation_id,
                strict_dispatch.attempt_id,
            )
        else:
            logger.warning(
                "AD-1019c: unknown MCP risk tier %r; failing closed to CONSENSUS",
                value,
            )
        return McpToolRisk.CONSENSUS


# The context key carrying an explicit operator confirmation token for the
# CONFIRM tier. The HXI affordance that supplies it is AD-1019d; absent the
# token a CONFIRM-tier invoke is blocked (no MCPBridge.invoke).
MCP_CONFIRM_TOKEN_KEY = "mcp_confirmation_token"


class _McpTool:
    """Thin Tool adapter that invokes one MCP tool through the tier gate (AD-1019c).

    Mirrors :class:`_MeshIntentTool`, but instead of broadcasting a mesh intent
    it routes the call by the tool's effective :class:`McpToolRisk` ("keys"):

    - ``OPEN``      → direct ``MCPBridge.invoke`` (free once authorized).
    - ``CONFIRM``   → blocked unless ``context[MCP_CONFIRM_TOKEN_KEY]`` is set;
      absent → ``requires_confirmation`` outcome, **no invoke**.
    - ``CONSENSUS`` → routed through ``consensus_invoke`` (the runtime's
      ``submit_mcp_invoke_with_consensus``), which commits ``MCPBridge.invoke``
      **only on APPROVED** (the era-4 guard lives in the runtime).

    All deps are narrow callables/values injected by the workbench so this
    adapter never imports the workbench (no cycle). The invoke path is wrapped
    deny-safe: any unexpected error returns an error ``ToolResult`` rather than
    crashing the agentic loop.
    """

    def __init__(
        self,
        *,
        bridge: Any,
        server_url: str,
        server_name: str,
        server_id: str,
        tool_name: str,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        server_default_risk: str,
        risk_store: Any | None,
        consensus_invoke: Callable[[str, str, dict[str, Any]], Awaitable[dict[str, Any]]],
        authorize: Callable[[str], bool],
        episode_writer: Callable[..., Awaitable[None]] | None = None,
        touch: Callable[[], None] | None = None,
    ) -> None:
        self._bridge = bridge
        self._server_url = server_url
        self._server_name = server_name
        self._server_id = server_id
        self._tool_name = tool_name
        self._name = name
        self._description = description
        self._input_schema = input_schema
        self._server_default_risk = server_default_risk
        self._risk_store = risk_store
        self._consensus_invoke = consensus_invoke
        self._authorize = authorize
        self._episode_writer = episode_writer
        self._touch = touch

    @property
    def tool_id(self) -> str:
        return f"mcp:{self._server_name}:{self._tool_name}"

    @property
    def name(self) -> str:
        return self._name

    @property
    def tool_type(self) -> ToolType:
        return ToolType.MCP_SERVER

    @property
    def description(self) -> str:
        return self._description

    @property
    def input_schema(self) -> dict[str, Any]:
        return self._input_schema

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "object"}

    def effective_risk(self) -> McpToolRisk:
        """Resolve the effective risk tier at invoke time (DD-4).

        Defensively coerces the server's free-form ``default_risk`` (logs +
        fails closed to CONSENSUS on an unknown value), then lets a per-tool
        override win via :func:`resolve_tool_risk`.
        """
        return self._effective_risk_for_dispatch(None)

    def _effective_risk_for_dispatch(
        self, strict_dispatch: EffectDispatchContext | None
    ) -> McpToolRisk:
        server_default = _coerce_risk(
            self._server_default_risk,
            strict_dispatch=strict_dispatch,
        )
        override: McpToolRisk | None = None
        if self._risk_store is not None:
            override = self._risk_store.get_risk_sync(self._server_id, self._tool_name)
        return resolve_tool_risk(server_default, override)

    async def invoke(
        self,
        params: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> ToolResult:
        agent_id = str((context or {}).get("agent_id", ""))
        dispatch = (context or {}).get("_effect_dispatch_context")
        strict_dispatch = (
            dispatch if type(dispatch) is EffectDispatchContext else None
        )
        external_context = (
            ExternalEffectContext(
                operation_id=strict_dispatch.operation_id,
                attempt_id=strict_dispatch.attempt_id,
                provider_idempotency_key=(
                    strict_dispatch.provider_idempotency_key
                ),
                adapter_kind="mcp",
            )
            if strict_dispatch is not None
            else None
        )
        if self._touch is not None:
            self._touch()
        # Defense in depth: the adapter is globally registered, so re-verify the
        # invoking agent's AD-1019b authorization for THIS tool (the dispatch
        # scoping is the primary gate; this is the secondary, deny-safe one).
        if not self._authorize(agent_id):
            if strict_dispatch is not None:
                logger.warning(
                    "Strict MCP authorization refused operation_id=%s "
                    "attempt_id=%s operation=mcp_authorize "
                    "reason_code=permission_denied",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
            else:
                logger.warning(
                    "AD-1019c: agent %s not authorized for MCP tool %s; denying",
                    agent_id[:12] or "?",
                    self.tool_id,
                )
            return ToolResult(error=f"agent not authorized for MCP tool {self.tool_id}")

        args = dict(params or {})
        try:
            effective = self._effective_risk_for_dispatch(strict_dispatch)
            if effective is McpToolRisk.OPEN:
                if external_context is None:
                    out = await self._bridge.invoke(
                        self._server_url, self._tool_name, args
                    )
                else:
                    out = await self._bridge.invoke(
                        self._server_url,
                        self._tool_name,
                        args,
                        effect_context=external_context,
                    )
                await self._record_episode(
                    "open", True, agent_id, effect_context=external_context
                )
                return ToolResult(output=out, metadata={"mcp_tier": "open"})

            if effective is McpToolRisk.CONFIRM:
                token = (context or {}).get(MCP_CONFIRM_TOKEN_KEY)
                if not token:
                    return ToolResult(
                        error="requires_confirmation",
                        metadata={
                            "mcp_tier": "confirm",
                            "outcome": "requires_confirmation",
                        },
                    )
                if external_context is None:
                    out = await self._bridge.invoke(
                        self._server_url, self._tool_name, args
                    )
                else:
                    out = await self._bridge.invoke(
                        self._server_url,
                        self._tool_name,
                        args,
                        effect_context=external_context,
                    )
                await self._record_episode(
                    "confirm", True, agent_id, effect_context=external_context
                )
                return ToolResult(output=out, metadata={"mcp_tier": "confirm"})

            # CONSENSUS: the runtime broadcasts + commits on APPROVED only and
            # stores the episode itself (no double-store here).
            if external_context is None:
                consensus_result = await self._consensus_invoke(
                    self._server_url, self._tool_name, args
                )
            else:
                consensus_result = await self._consensus_invoke(
                    self._server_url,
                    self._tool_name,
                    args,
                    effect_context=external_context,
                )
            if bool(consensus_result.get("committed")):
                return ToolResult(
                    output=consensus_result.get("invoke_result"),
                    metadata={"mcp_tier": "consensus", "outcome": "approved"},
                )
            outcome = ""
            cons = consensus_result.get("consensus")
            if cons is not None:
                outcome = getattr(getattr(cons, "outcome", None), "value", "")
            return ToolResult(
                error="consensus_blocked",
                metadata={"mcp_tier": "consensus", "outcome": outcome},
            )
        except MCPProtocolError as exc:
            if strict_dispatch is not None:
                if exc.delivery_state == "not_started":
                    from probos.execution.effect_broker import NoEffectFailure

                    raise NoEffectFailure("mcp_not_started") from exc
                raise
            logger.warning(
                "AD-1019c: MCP tool %s invoke failed: %s",
                self.tool_id,
                exc,
                exc_info=True,
            )
            return ToolResult(error=str(exc))
        except Exception as exc:
            if strict_dispatch is not None:
                logger.warning(
                    "Strict MCP invoke failed operation_id=%s attempt_id=%s "
                    "operation=mcp_invoke reason_code=consumer_exception_unknown; "
                    "broker will record correlated uncertainty",
                    strict_dispatch.operation_id,
                    strict_dispatch.attempt_id,
                )
                raise
            logger.warning(
                "AD-1019c: MCP tool %s invoke failed: %s",
                self.tool_id,
                exc,
                exc_info=True,
            )
            return ToolResult(error=str(exc))

    async def _record_episode(
        self,
        tier: str,
        success: bool,
        agent_id: str,
        *,
        effect_context: ExternalEffectContext | None = None,
    ) -> None:
        """DD-5 episode for the OPEN/CONFIRM tiers (consensus records in runtime)."""
        if self._episode_writer is None:
            return
        try:
            await self._episode_writer(
                server_url=self._server_url,
                tool=self._tool_name,
                tier=tier,
                success=success,
                agent_id=agent_id,
                **(
                    {"effect_context": effect_context}
                    if effect_context is not None
                    else {}
                ),
            )
        except Exception:
            if effect_context is not None:
                logger.warning(
                    "Strict MCP episode write failed operation_id=%s attempt_id=%s "
                    "operation=mcp_episode_write reason_code=episode_write_failed; "
                    "episode persistence will be retried only by its owner",
                    effect_context.operation_id,
                    effect_context.attempt_id,
                )
            else:
                logger.debug(
                    "AD-1019c: episode write failed for %s",
                    self.tool_id,
                    exc_info=True,
                )


# (tool_id, intent_name, display_name, description, input_schema)
_MESH_TOOL_SPECS: list[tuple[str, str, str, str, dict[str, Any]]] = [
    (
        "web_search",
        "web_search",
        "Web Search",
        "Search the web for information matching a query.",
        {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    ),
    (
        "read_page",
        "read_page",
        "Read Page",
        # BF-1015 S3 (#1904): when to read on, the stopping point, and what a section is. The figures mirror
        # web_agents._SECTION_CHARS and _READ_ON_SECTIONS (this layer does not import the agents layer); a
        # test holds them equal.
        (
            "Fetch a web page by URL and return a summary of its text. A long page is read in sections of 8,000 "
            "characters: the result then starts with a note giving the next offset, and calling read_page again "
            "with that offset reads the next section. When you are asked to read, review, summarise or compare "
            "a page, read every section in the same turn, following each note's offset, to the end or to a "
            "section whose note says to stop (a stopping point comes at most every 8 sections, 64,000 "
            "characters). Stop sooner only when the part you have read answers the question, and then say how "
            "far you read. Each section comes back as a summary, not as its text: when you report on a page "
            "read in sections, say that you read it in sections, from summaries, not word for word."
        ),
        {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "description": (
                        "Characters into the page's text to start reading "
                        "from. Omit it, or pass 0, for the start; to read on, "
                        "pass the offset given in the previous result's note."
                    ),
                },
            },
            "required": ["url"],
        },
    ),
    (
        "http_fetch",
        "http_fetch",
        "HTTP Fetch",
        "Perform an HTTP request against a URL and return the response.",
        {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"],
        },
    ),
]


def register_mesh_intent_tools(
    registry: "ToolRegistry",
    intent_bus: "IntentBus",
    provider: str = "AD-856",
) -> list[str]:
    """Register the mesh-intent Tool adapters idempotently (AD-856).

    Each adapter is registered with empty ``default_permissions`` so the
    registry's Layer-3 ship-wide default grants READ to all ranks. Already
    registered tool ids are skipped (idempotent). Returns the list of tool ids
    that are available after registration.

    ``provider`` tags the catalog entry (AD-909). The per-dispatch caller keeps
    the default ``"AD-856"``; the AD-909 startup path (``_wire_mesh_intent_tools``
    in ``startup/finalize.py``) passes ``"mesh"`` so the three universal
    read-intents surface in ``GET /api/tools`` and the AD-885 capability lens
    with a stable, meaningful provider. Idempotent across both callers: whichever
    runs first registers the tool and the other skips it — so in production the
    startup-path ``"mesh"`` tag wins, since ``finalize_startup`` runs before any
    agentic dispatch.
    """
    available: list[str] = []
    for tool_id, intent_name, name, description, input_schema in _MESH_TOOL_SPECS:
        available.append(tool_id)
        if registry.get(tool_id) is not None:
            continue
        tool = _MeshIntentTool(
            intent_bus=intent_bus,
            tool_id=tool_id,
            intent_name=intent_name,
            name=name,
            description=description,
            input_schema=input_schema,
        )
        registry.register(tool, provider=provider, tags=[tool_id, provider])
    return available


def _tool_id_resolver(registry: Any) -> Callable[[str], str] | None:
    """AD-1269: map a name the model used back to its registered tool id.

    A tool whose id the provider's ``^[A-Za-z0-9_-]{1,64}$`` regex rejects is
    offered under a sanitised alias (BF-754), so ``mcp:docs:search`` reaches the
    loop -- and therefore the failure tally -- as
    ``mcp_docs_search_38c53abe80026e47``. Filing a fault under that name gives
    the Captain a rationale naming a tool they cannot look up, and a repair
    approval whose ``scope_key`` grants nothing.

    Uses ``llm_function_name_claimants`` against ``registry.list_ids()`` -- the
    same helper against the same authority ``ToolExecutor._resolve_tool_id``
    uses, so the detector and the executor agree about which tool ran at the
    moment they ask.

    AD-1279: each resolver MEMOISES its answers, because "same helper, same
    authority" is not the same as "same answer later". ``list_ids()`` is live,
    and the trace writer and the fault detector are separated by an await, so
    a tool registered or dropped in between made one run's identity depend on
    when each caller asked. One resolver object now means one answer per name
    for the life of that object; sharing the object is what makes the carried
    trace signature and the filed fault the same identity.
    Deliberately NOT the names offered on this run: a name ambiguous over the
    whole registry can be unambiguous over one offer, and a fault filed against
    a tool that never executed is worse than one filed under an alias.

    Returns ``None`` when there is no registry to ask, which leaves
    ``detect_tool_defect`` at exactly its pre-AD-1269 behaviour.
    """
    if registry is None or not hasattr(registry, "list_ids"):
        return None
    try:
        from probos.cognitive.swe_harness.tool_call import (
            llm_function_name_claimants,
        )
    except Exception:  # pragma: no cover - import cycle guard
        logger.debug(
            "AD-1269: the alias resolver is unavailable; faults are filed "
            "against the observed tool name", exc_info=True,
        )
        return None

    _memo: dict[str, str] = {}

    def _resolve(observed: str) -> str:
        # AD-1279: memoised per resolver object, so every consumer of ONE
        # resolver sees one answer for one name. Review measured the seam this
        # closes: the writer stamps the trace and the detector files the fault
        # across an await, and `list_ids()` is live -- a tool registered or
        # dropped in between made the two disagree, which is exactly the
        # writer/detector skew this AD exists to remove. Freezing the first
        # answer makes the identity a property of the RUN rather than of
        # whenever each caller happened to ask.
        cached = _memo.get(observed)
        if cached is not None:
            return cached
        claimants = llm_function_name_claimants(observed, registry.list_ids())
        if len(claimants) == 1:
            _memo[observed] = claimants[0]
            return claimants[0]
        if claimants:
            # BF-757's rule, applied to filing rather than invoking: which of
            # two tools the model was shown depends on the order they were
            # offered in, and that order is not recoverable here. Guessing
            # would name an innocent tool in a durable record.
            logger.warning(
                "AD-1269: the failing tool name %r is claimed by %d registered "
                "tools (%s); filing the fault under the observed name rather "
                "than guessing which one the model was offered",
                observed, len(claimants), claimants,
            )
        _memo[observed] = observed
        return observed

    return _resolve


def tool_fault_id_resolver(registry: Any) -> Callable[[str], str] | None:
    """Share the trace writer's memoized identity resolver with native runs."""
    return _tool_id_resolver(registry)


def tool_fault_adapter_kind(registry: Any, tool_id: str) -> ToolFaultAdapterKind | None:
    """Query current registered adapter identity, including a restricted projection."""
    if isinstance(registry, ToolFaultAdapterQuery):
        return registry.tool_fault_adapter_kind(tool_id)
    registration = registry.get(tool_id) if registry is not None else None
    if registration is None or registration.enabled is not True:
        return None
    tool = registration.tool
    if type(tool) is _McpTool and tool.tool_id == tool_id:
        return ToolFaultAdapterKind.MCP
    if type(tool) is BrowserTool and tool.tool_id == tool_id:
        return ToolFaultAdapterKind.BROWSER
    return None


def tool_fault_capture(
    registry: Any, *, resolve_tool_id: Callable[[str], str] | None,
) -> ToolFaultCapture:
    """Bind raw disposition lookup to the trace/detector's run-local identity."""
    def adapter_kind(observed: str) -> ToolFaultAdapterKind | None:
        canonical = resolve_tool_id(observed) if resolve_tool_id is not None else observed
        return tool_fault_adapter_kind(registry, canonical)

    return ToolFaultCapture(adapter_kind=adapter_kind)


def classify_tool_fault_error(error: Any) -> str | None:
    """Distinguish policy refusals from host-generated launch faults for observation."""
    if type(error) is str and (
        error in (
            _BROWSER_READ_ONLY_REFUSAL, _APPROVAL_PARKED_REFUSAL_NO_ID,
            _APPROVAL_INBOX_FULL_REFUSAL, _APPROVAL_CREDENTIAL_REFUSAL,
            _DEFERRED_SCHEMA_REFUSAL, _PLAN_MODE_TOOL_REFUSAL,
            CONFINED_CALL_FILED, CONFINED_CALL_NOT_FILED, CONFINED_CALL_ANSWERED,  # AD-1347 S3, BF-947
            UNREGISTERED_TOOL_REFUSAL,  # AD-1356 S1.1
            UNOFFERED_TOOL_REFUSAL,  # BF-965 (#1796): a refused unoffered call is not a fault
            "consensus_blocked", "requires_confirmation",
        )
        or error.startswith(_APPROVAL_PARKED_REFUSAL.split("{request_id}", 1)[0])
    ):
        return "permission_denied"
    # Configured path components are not governance outcomes.
    if type(error) is str and error.startswith("generated entry pre-launch check failed:"):
        return "other"
    return classify_tool_error(error)


@dataclass(frozen=True)
class _DefectEvidence:
    """AD-1189: the two fields AD-1257 detection and AD-1205 collection read."""

    tool_calls: list[Any]
    tool_results: list[Any]


def _without_deferred_schema_refusals(agentic_result: Any) -> Any:
    """AD-1189: *agentic_result* as defect evidence, without refused withheld-tool calls.

    A refused call never ran, so it says nothing about the tool. AD-1156 adds the
    plan-mode refusal on the same terms. The same object is returned when nothing
    was refused; every other consumer reads the raw result.
    """
    calls = getattr(agentic_result, "tool_calls", None)
    results = getattr(agentic_result, "tool_results", None)
    if not isinstance(calls, (list, tuple)) or not isinstance(results, (list, tuple)):
        return agentic_result
    kept: list[Any] = []
    refused_ids: set[str] = set()
    for result in results:
        output = getattr(result, "output", None)
        if (
            getattr(result, "is_error", False) is True
            and type(output) is str
            and output in _NEVER_RAN_REFUSALS
        ):
            result_id = getattr(result, "id", None)
            if type(result_id) is str:
                refused_ids.add(result_id)
            continue
        kept.append(result)
    if len(kept) == len(results):
        return agentic_result
    return _DefectEvidence(
        tool_calls=[
            call for call in calls
            if type(getattr(call, "id", None)) is not str or call.id not in refused_ids
        ],
        tool_results=kept,
    )


def without_never_ran_refusals(agentic_result: Any) -> Any:
    """BF-965 (#1796): the public name of the strip above, for a route outside this module.

    A fault observer reads a run through it, so a call answered by a
    ``_NEVER_RAN_REFUSALS`` text never counts toward a defect. The fault
    classification alone is not enough: ``collect_tool_fault_batch`` takes its
    same-run defect before its noise filter. The DM route applies the strip in
    ``run``; the native builder calls this.
    """
    return _without_deferred_schema_refusals(agentic_result)


def _duplicate_tool_ids(items: Any) -> set[str]:
    """AD-1295: ids appearing more than once in ``items``, by ``.id``.

    A repeated id makes every call carrying it uncorrelatable: the index in
    :func:`_project_tool_invocations` is last-write-wins, so one call would be
    paired with a sibling's outcome.
    """
    seen: set[str] = set()
    dupes: set[str] = set()
    for item in items:
        ident = getattr(item, "id", None)
        if isinstance(ident, str) and ident:
            (dupes if ident in seen else seen).add(ident)
    return dupes


def _is_correlatable(call_id: Any, ambiguous: set[str]) -> bool:
    """AD-1295: whether this call's outcome can be looked up at all.

    ``llm_client.py`` takes the provider's id unnormalised
    (``tc.get("id", uuid4().hex)`` yields ``None`` for ``"id": null``, and
    ``""`` for ``"id": ""``), so none of these shapes is hypothetical.
    """
    return isinstance(call_id, str) and bool(call_id) and call_id not in ambiguous


@dataclass(frozen=True)
class _ExecutedOutcomePairs:
    """AD-1240 R2-1: the issued requests that have an outcome, joined by id, in request order.

    ``correlate_tool_outcomes`` pairs ``tool_calls`` with ``tool_results`` by
    position. A request refused before it ran has no result, so it would shift
    every later call onto the wrong outcome. This is the narrow projection it
    reads instead; the original ``AgenticResult`` is never mutated and still goes
    to every consumer that already joins by id.
    """

    tool_calls: tuple[ToolCallRequest, ...]
    tool_results: tuple[ToolCallResult, ...]


def _executed_outcome_pairs(agentic_result: Any) -> Any:
    """AD-1240 R2-1: *agentic_result* as the request/outcome pairs that actually ran.

    The loop appends every issued request to ``tool_calls`` and only genuine
    outcomes to ``tool_results``, so the two are the same length unless a request
    was refused before it ran. Aligned lists are positionally correct and the
    same object is returned untouched. Otherwise the pairs are joined by id, in
    request order, with the AD-1295 rule for an id that cannot be correlated: a
    request without an outcome, and one whose id repeats or is empty, is omitted.
    """
    calls = getattr(agentic_result, "tool_calls", None)
    results = getattr(agentic_result, "tool_results", None)
    if (
        not isinstance(calls, (list, tuple))
        or not isinstance(results, (list, tuple))
        or len(calls) == len(results)
    ):
        return agentic_result
    ambiguous = _duplicate_tool_ids(calls) | _duplicate_tool_ids(results)
    outcome_by_id = {
        res.id: res for res in results
        if _is_correlatable(getattr(res, "id", None), ambiguous)
    }
    pairs = [
        (call, outcome_by_id[call.id]) for call in calls
        if _is_correlatable(getattr(call, "id", None), ambiguous)
        and call.id in outcome_by_id
    ]
    return _ExecutedOutcomePairs(
        tool_calls=tuple(call for call, _ in pairs),
        tool_results=tuple(res for _, res in pairs),
    )


def _project_tool_invocations(result: Any) -> ToolInvocations | None:
    """AD-1295 (#1087): the turn's tool NAMES, out of the loop's own record.

    ``AgenticResult.tool_calls`` / ``tool_results`` die at
    :class:`WorkItemAgenticOutcome` -- the BF-793 trap, stated at
    ``cognitive_agent.py:120`` -- so a downstream consumer cannot ask "did
    ``publish_finding`` succeed on this turn?". This is the projection that
    survives, and it is names only: no arguments, no outputs, no payloads.

    ATTEMPTED is every name in ``tool_calls`` **whose outcome is verifiable**.
    A call the model issued was attempted whether or not a result came back for
    it, and a permission denial is an attempt that did not write -- excluding
    those is how a claimed save behind a denied tool would keep sailing past
    the guard, which is #1087. But a call whose id cannot be correlated at all
    is different in kind: its success is UNKNOWABLE here, not known-absent.

    THE FAIL-SAFE RULE: a call failing :func:`_is_correlatable` is dropped from
    BOTH lists rather than recorded as an attempt that did not succeed, because
    ``attempted`` without ``succeeded`` is what makes ``step_4m`` publicly
    contradict the reply. A missed detection costs one undetected turn; a false
    accusation against a landed write costs the control itself, by teaching the
    Captain to ignore the disclosure.

    SUCCEEDED is correlated by ``ToolCallResult.id`` rather than by request
    position. ``_execute_tool_uses`` documents that it returns results in
    request order, but a positional pairing would silently turn any future
    drift there into a FALSE disclosure against a truthful reply, and this is
    exactly the failure class the guard must not have.

    Returns ``None`` when the record cannot be read, which abstains rather than
    asserting the loop called nothing (AD-1269).
    """
    try:
        calls = getattr(result, "tool_calls", None) or []
        results = getattr(result, "tool_results", None) or []
        ambiguous = _duplicate_tool_ids(calls) | _duplicate_tool_ids(results)
        by_id: dict[str, Any] = {}
        for res in results:
            res_id = getattr(res, "id", None)
            if isinstance(res_id, str) and res_id:
                by_id[res_id] = res
        attempted: list[str] = []
        succeeded: list[str] = []
        dropped: list[str] = []
        for call in calls:
            name = getattr(call, "name", None)
            if not isinstance(name, str) or not name:
                continue
            call_id = getattr(call, "id", None)
            if not _is_correlatable(call_id, ambiguous):
                dropped.append(name)
                continue
            attempted.append(name)
            res = by_id.get(call_id)
            if res is not None and getattr(res, "is_error", False) is not True:
                succeeded.append(name)
        if dropped:
            logger.warning(
                "AD-1295: %d tool call(s) carry an uncorrelatable id (%s); "
                "their outcome is unverifiable, so they are omitted from the "
                "invocation record and the write-claim guard abstains for "
                "them rather than risk contradicting a successful write",
                len(dropped), sorted(set(dropped)),
            )
        # AD-1358 S2 (#1750): a record that left calls out says so. Without the mark, a turn whose every
        # call was unverifiable would read as "called no tool", which it did not. The mark rides the
        # record through the pass union (``merged_with``) and the wire, so no later pass can make the
        # record look complete. The lists, and so the write verdict, are unchanged: ``step_4n`` reads
        # ``attempted`` only.
        return ToolInvocations.from_names(attempted, succeeded, incomplete=bool(dropped))
    except Exception:
        logger.warning(
            "AD-1295: tool-invocation projection raised; this turn carries no "
            "invocation record and the write-claim guard abstains for it",
            exc_info=True,
        )
        return None


@dataclass
class WorkItemAgenticOutcome:
    """AD-859a: structured result of a single dispatched agentic work-item run.

    Replaces the bare ``str | None`` the AD-856 inline loop returned so BOTH the
    AD-839 dispatch handler AND the crew fan-out executor (AD-859) can collect a
    result with provenance. ``tool_trace_ref`` is a content-addressable SHA ref
    to the serialized ``AgenticResult.tool_calls`` in ``AttachmentStore`` (AD-731
    rule: refs on the bus, bytes in the store), or ``None`` when no store is
    wired (honest-degrade).
    """

    final_text: str = ""
    stopped_reason: str = ""
    denied_tools: list[str] = field(default_factory=list)
    tool_trace_ref: str | None = None
    total_tokens: int = 0
    artifact_refs: list[dict[str, Any]] = field(default_factory=list)
    # BF-680: provenance of ``total_tokens`` — ``measured`` / ``estimated`` /
    # ``mixed`` (see ``agentic_loop.TOKEN_SOURCE_*``). ``total_tokens`` becomes
    # ``crew_execution.tokens_used``, whose 14-key record is frozen and cannot
    # carry a companion field, so the provenance rides HERE instead: a caller
    # holding the outcome can always tell whether the number it is about to
    # persist was measured or estimated. Appended last and defaulted, so every
    # existing construction site is untouched.
    #
    # The default is spelled out rather than importing
    # ``agentic_loop.TOKEN_SOURCE_MEASURED``: this module imports that one
    # lazily inside ``run()``, and a class-body default needs the value at
    # import time. Same duplication convention as ``AGENTIC_MAX_ITERATIONS`` <->
    # ``NativeSWEHarnessConfig``; a drift guard in tests/test_bf680_token_usage_
    # fallback.py keeps the two in step.
    token_source: str = "measured"
    # AD-1248: which tool calls failed, keyed by ``{root}.{scope}:{signature}``
    # so a later pass can supersede its own calls without erasing a sibling's.
    # Merge-open here -- it still carries the success tombstones, which are
    # dropped only when it crosses a serialization boundary. Appended last and
    # defaulted, so every existing construction site is untouched.
    tool_failures: ToolFailures = field(default_factory=ToolFailures)
    # AD-1257: the AD-1170 defect this run's own results describe, or None.
    # Detected HERE for the same reason ``tool_failures`` is correlated here --
    # this is the only scope holding the raw call/result pairs, and they do not
    # survive onto this projection. Bounded by construction; the pairs stay put.
    tool_defect: ToolDefect | None = None
    # AD-1269: whether ``tool_defect`` is a VERDICT or merely a default. A
    # consumer cannot tell those apart from the field alone, and
    # ``resolve_tool_defect`` has to: the shape test it used instead
    # (``hasattr(outcome, "tool_calls")``) asks what class this is, when the
    # question is what this object knows. Set only where the pairs were
    # actually read. Appended last and defaulted, so every existing
    # construction site is untouched.
    tool_defect_evaluated: bool = False
    # AD-1295 (#1087): which tools this run CALLED and which of them succeeded,
    # by name. Correlated HERE for the same reason ``tool_failures`` and
    # ``tool_defect`` are -- this is the only scope holding the raw call/result
    # pairs, and they do not survive onto this projection (BF-793).
    #
    # ``None`` means the pairs were never read, which is a different fact from
    # "the loop ran and called nothing" (AD-1269) and is why this is Optional
    # rather than a bare ``ToolInvocations()``. It needs no companion
    # ``_evaluated`` flag the way ``tool_defect`` does: there, ``None`` already
    # means "no defect found", so the Optional was ambiguous. Here it is not.
    #
    # Appended last and defaulted, so every existing construction site is
    # untouched.
    tool_invocations: ToolInvocations | None = None
    delegation_evidence: DelegationEvidence | None = None
    # AD-1324: the id of the ask the item was parked on after a tier-floor stop; empty otherwise.
    # Placed before ``iterations`` because AD-1190 pins that field last (kw_only: order is inert).
    parked_request_id: str = ""
    # AD-1190: this loop's iteration count; appended last and defaulted.
    iterations: int = 0
    completion_spends: ClassVar[tuple[SpendPriceSnapshot, ...]] = ()


@dataclass(kw_only=True)
class OwnedWorkItemAgenticOutcome(WorkItemAgenticOutcome):
    owned_steps_view_references: tuple[owned_steps.OwnedStepsViewReference, ...] = ()


@dataclass(kw_only=True)
class ObservedWorkItemAgenticOutcome(WorkItemAgenticOutcome):
    fault_observation: FaultObservationResult
    owned_steps_view_references: tuple[owned_steps.OwnedStepsViewReference, ...] = ()

    def __post_init__(self) -> None:
        if type(self.fault_observation) is not FaultObservationResult:
            raise ValueError("fault_observation_result_invalid")
        self.fault_observation.validate()


def handled_fault_observation(outcome: Any) -> FaultObservationResult | None:
    """Only the exact observed carrier suppresses legacy filing, even if damaged."""
    if type(outcome) is not ObservedWorkItemAgenticOutcome:
        return None
    try:
        result = outcome.fault_observation
        if type(result) is not FaultObservationResult:
            raise ValueError("fault_observation_result_invalid")
        result.validate()
        return result
    except (AttributeError, TypeError, ValueError):
        logger.warning(
            "AD-1205: observed outcome carries an invalid diagnostic result; "
            "not claiming a fault ID and not retrying legacy publication",
            exc_info=True,
        )
        return FaultObservationResult(failed=True)


class WorkItemAgenticExecutor:
    """AD-859a: reusable executor that runs a dispatched work item through the
    AgenticLoop (AD-545) and returns a structured :class:`WorkItemAgenticOutcome`.

    Extracted from ``CognitiveAgent._run_agentic_dispatch`` (AD-856) so the loop
    wiring (build :class:`DispatchToolExecutor`, register mesh-intent tools,
    gather grants into tool defs, construct the loop, await it) lives in one
    place callable by both the AD-839 handler and the crew executor.

    Capability-gap surfacing for ``denied_tools`` stays the CALLER's
    responsibility — the executor only records which tools were denied; it does
    not call the gap driver.
    """

    def __init__(self, *, llm_client: Any) -> None:
        self._llm = llm_client
        # AD-1153 / DD-7: one-shot egress warning, per executor INSTANCE rather
        # than per module — a module-level bool is process-global and would not
        # reset between tests, making the once-only behaviour unassertable.
        self._browser_egress_warned: bool = False

    def _warn_once_on_open_browser_egress(self, runtime: Any) -> None:
        """AD-1153 / DD-7: WARN once when the offer lands with no allowlist.

        Fires at the first ACTUAL offer, so an agent whose rank denies the tool
        does not produce a warning about a capability it never received. Reads
        the config defensively — a synthetic runtime without one degrades to
        no warning rather than failing the dispatch.
        """
        if self._browser_egress_warned:
            return
        browser_cfg = getattr(getattr(runtime, "config", None), "browser_tool", None)
        if getattr(browser_cfg, "domain_allowlist", None) is not None:
            return
        self._browser_egress_warned = True
        logger.warning(_BROWSER_EGRESS_WARNING)

    def _build_tier_controller(
        self, *, runtime: Any, registry: Any, agent_id: str, tier: str | None,
        inner_loop_hook: Any, extra_context: dict[str, Any] | None,
        work_item_id_provider: Callable[[], str | None] | None, thread_id: str = "",
    ) -> Any:
        """AD-1324: the per-run tier controller, or ``None`` (unarmed => byte-identical).

        Armed is decided outside the guarded construction: once armed, a construction fault yields a
        ``FailedTierController`` (the run stops with a stated error), never a silently unarmed run.
        """
        from probos.cognitive.tier_audit import TierAuditSink
        from probos.cognitive.tier_policy import (
            FailedTierController,
            RouterEligibility,
            TierChoiceController,
            tier_choice_armed,
        )

        if inner_loop_hook is None or not hasattr(inner_loop_hook, "costed_case"):
            return None
        if not tier_choice_armed(runtime):
            return None
        sink = None
        try:
            sink = TierAuditSink(getattr(runtime, "event_log", None), agent_id=agent_id, thread_id=thread_id or "")
            econ = runtime.config.dm_agentic.economic_judgment
            choice = econ.tier_choice
            verification: set[str] = set(econ.verification_tool_ids)
            if registry is not None:
                for reg in registry.list_tools(tag="verification"):
                    if "verification" in getattr(reg, "tags", ()):
                        verification.add(reg.tool.tool_id)
            crew_id = (extra_context or {}).get("_crew_work_item_id")

            def _work_item() -> str | None:
                if type(crew_id) is str and crew_id:
                    return crew_id
                return work_item_id_provider() if work_item_id_provider is not None else None

            return TierChoiceController(
                call_site_tier=tier if tier is not None else AGENTIC_DEFAULT_TIER,
                stakes_floor=choice.stakes_floor,
                max_upward_moves=choice.max_upward_moves_per_turn,
                eligibility=RouterEligibility(getattr(runtime, "model_router", None)),
                case_provider=inner_loop_hook.costed_case,
                verification_ids=verification,
                agent_id=agent_id,
                work_item_id=_work_item,
                audit=sink.emit,
                audit_drain=sink.drain,
                audit_sink=sink,
            )
        except Exception:
            logger.error(
                "AD-1324: the tier controller could not be built for an armed run; the run stops "
                "before any model call rather than proceeding unarmed", exc_info=True,
            )
            return FailedTierController("controller_construction_failed", audit_sink=sink)

    async def _file_tier_floor_ask(
        self, *, runtime: Any, agent_id: str, thread_id: str, controller: Any, hook: Any,
        extra_context: dict[str, Any] | None,
        work_item_id_provider: Callable[[], str | None] | None, task_text: str,
        parked: dict[str, str] | None = None, cause: str | None = None,
    ) -> str:
        """AD-1324: escalate an unavailable stakes floor to the chain of command (never raises)."""
        try:
            from probos.cognitive.tier_floor_ask import file_tier_floor_request

            crew_id = (extra_context or {}).get("_crew_work_item_id")
            is_crew = type(crew_id) is str and bool(crew_id)
            work_item_id = crew_id if is_crew else (
                work_item_id_provider() if work_item_id_provider is not None else None
            )
            case = hook.costed_case()
            return await file_tier_floor_request(
                runtime,
                agent_id=agent_id,
                thread_id=thread_id,
                work_item_id=work_item_id or None,
                floor=controller.last_floor or "",
                stakes=getattr(case, "stakes", None),
                stakes_provenance=getattr(case, "stakes_provenance", None),
                tried=controller.steps,
                display_task_text=(task_text or "")[:200],
                park=not is_crew and bool(work_item_id),
                parked=parked,
                cause=cause,
            )
        except Exception:
            logger.warning(
                "AD-1324: filing the tier-floor ask failed for agent %s; the run has already "
                "stopped without a lower-tier answer", agent_id[:12], exc_info=True,
            )
            return ""

    async def _open_economic_run(
        self,
        hook: Any,
        *,
        runtime: Any,
        registry: Any,
        extra_context: dict[str, Any] | None,
        failure_scope: str | None,
        work_item_id_provider: Callable[[], str | None] | None,
        agent_id: str = "",
        tier: str | None,
        token_budget: int | None,
    ) -> None:
        """AD-1322: tell the economic organ what this pass is worth, before the loop runs.

        Informational only: every read is best-effort and any failure degrades to
        "unknown", which suppresses the dependent signals rather than raising.
        """
        try:
            from probos.cognitive.economic_judgment_organ import (
                classify_value_provenance,
                resolve_tier_pricing,
            )

            work_item_id = (extra_context or {}).get("_crew_work_item_id")
            if not work_item_id and work_item_id_provider is not None:
                work_item_id = work_item_id_provider()
            turn_key = str(
                (extra_context or {}).get("_crew_work_item_id")
                or failure_scope
                or work_item_id
                or ""
            )
            value_band: str | None = None
            stakes: str | None = None
            calibration_summary = None
            calibrated_tokens = None
            value_provenance = stakes_provenance = "unrecorded"
            store = getattr(runtime, "work_item_store", None)
            if work_item_id and store is not None:
                item = await store.get_work_item(work_item_id)
                value_band = getattr(item, "value_band", None)
                stakes = getattr(item, "stakes", None)
                if type(value_band) is str:
                    value_provenance = classify_value_provenance(getattr(item, "value_band_provenance", None))
                if type(stakes) is str:
                    stakes_provenance = classify_value_provenance(getattr(item, "stakes_provenance", None))
                calibration_config = getattr(
                    getattr(
                        getattr(
                            getattr(runtime, "config", None),
                            "dm_agentic",
                            None,
                        ),
                        "economic_judgment",
                        None,
                    ),
                    "completion_calibration",
                    None,
                )
                if completion_calibration_armed(calibration_config):
                    calibration_summary = await store.get_completion_calibration(
                        agent_id,
                        getattr(item, "work_type", ""),
                    )
                    if (
                        calibration_summary is not None
                        and getattr(
                            calibration_config,
                            "feed_cost_estimates_to_organ",
                            False,
                        )
                    ):
                        calibrated_tokens = derive_calibrated_tokens(
                            getattr(item, "estimated_tokens", None),
                            calibration_summary,
                        )
            verification: set[str] = set()
            if registry is not None:
                for reg in registry.list_tools(tag="verification"):
                    if "verification" in getattr(reg, "tags", ()):
                        verification.add(reg.tool.tool_id)
            # The tier the loop is left with when the executor is given none (G3).
            effective_tier = tier if tier is not None else AGENTIC_DEFAULT_TIER
            price, weight = resolve_tier_pricing(
                getattr(runtime, "model_registry", None), effective_tier
            )
            hook_kwargs = dict(
                turn_key=turn_key,
                value_band=value_band if type(value_band) is str else None,
                stakes=stakes if type(stakes) is str else None,
                tier=effective_tier,
                budget=token_budget,
                input_price_per_million=price,
                price_weight=weight,
                verification_tool_ids=verification,
                value_provenance=value_provenance,
                stakes_provenance=stakes_provenance,
            )
            if calibration_summary is not None:
                hook_kwargs["completion_calibration"] = calibration_summary
                hook_kwargs["calibrated_tokens"] = calibrated_tokens
                hook_kwargs["calibration_tolerance_percent"] = getattr(
                    calibration_config,
                    "cost_tolerance_percent",
                    20,
                )
            hook.open_run(**hook_kwargs)
        except Exception:
            logger.warning(
                "AD-1322: economic run context could not be opened; the organ stays "
                "idle for this pass and the loop proceeds unchanged",
                exc_info=True,
            )

    async def run(
        self, *, agent_id: str, instructions: str, task_text: str, runtime: Any,
        department: str = "", rank: str = "ensign", thread_id: str = "",
        max_iterations: int | None = None, tier: str | None = None,
        extra_context: dict[str, Any] | None = None, priority: Any | None = None,
        compose_disposition: bool = True, compactor: Any = None,
        compaction_threshold: int | None = None, token_budget: int | None = None,
        failure_scope: str | None = None,
        work_item_id_provider: Callable[[], str | None] | None = None,
        on_run_started: Callable[[str], None] | None = None,
        fault_turn: ToolFaultTurn | None = None,
        fault_attempted: str = "",
        owned_steps_execution_port: owned_steps.OwnedStepsExecutionPort | None = None,
        owned_steps_execution_lease: owned_steps.OwnedExecutionLease | None = None,
        owned_steps_execution_permit: owned_steps.OwnedStepExecutionPermit | None = None,
        owned_steps_turn_id: str | None = None,
        owned_steps_initial_view: owned_steps.OwnedStepsViewReference | None = None,
        max_total_iterations: int | None = None,
        plan_mode_tool_ids: frozenset[str] | None = None,
        budget_awareness_state: AgenticBudgetAwarenessState | None = None,
        inner_loop_hook: Any = None,
        admitted_turn: bool = False,
        confinement: ToolCallConfinement | None = None,
    ) -> WorkItemAgenticOutcome:
        """Reserve browser use across offer construction, execution and finalization.

        AD-1343: a stopped agent starts no new run, whoever asks (a delegation, a crew child, a
        correction): ``AgentStopped`` is raised before any validation, browser reservation, context
        or model work. ``admitted_turn=True`` is passed only by the agent's own turn, which the
        intent sink admitted or S2 resumes (pinned by tests/test_ad1343_stop_seam_inventory.py).
        """
        if not admitted_turn:
            # AD-1346 M3c: the shadow decision beside the check, one call on each of its paths; it blocks nothing.
            try:
                refuse_new_run(runtime, agent_id)
            except AgentStopped:
                shadow_at(getattr(runtime, "admission_service", None), presented_id=agent_id, work_kind="agentic_run", seam=SEAM_AGENTIC_RUN, origin="system", origin_id="agentic_run", refused=True)
                raise
            shadow_at(getattr(runtime, "admission_service", None), presented_id=agent_id, work_kind="agentic_run", seam=SEAM_AGENTIC_RUN, origin="system", origin_id="agentic_run", refused=False)
            # AD-1346 M3d2 (D109, D111): the run's work ticket, in shadow, when the registry issues one: a child of the
            # carried ticket when the run is delegated (its context carries _delegation_depth) and a ticket is carried,
            # else a root; ended on every path by the finally below. It blocks nothing.
            _run_hold = hold_at(getattr(runtime, "admission_service", None), presented_id=agent_id, work_kind="agentic_run", seam=SEAM_AGENTIC_RUN, child=type(extra_context) is dict and "_delegation_depth" in extra_context)
        else:
            _run_hold = NO_HOLD  # an admitted turn takes no ticket of its own: it runs under whatever its turn carries
        try:
            if any(value is not None for value in (
                owned_steps_execution_port, owned_steps_execution_lease, owned_steps_execution_permit,
            )):
                if (
                    owned_steps_execution_port is None or owned_steps_execution_lease is None
                    or owned_steps_execution_permit is None
                    or owned_steps_execution_permit.assignee_id != agent_id
                    or owned_steps_execution_lease.snapshot.control.thread_id != thread_id
                    or (extra_context or {}).get("_crew_work_item_id") != owned_steps_execution_permit.child_id
                    or (extra_context or {}).get("_crew_session_id") != owned_steps_execution_permit.parent_id
                ):
                    raise owned_steps.OwnedStepsError("owned_steps_execution_binding_invalid")
                await owned_steps_execution_port.validate(owned_steps_execution_lease, owned_steps_execution_permit)
            arguments = {
                "agent_id": agent_id, "instructions": instructions, "task_text": task_text,
                "runtime": runtime, "department": department, "rank": rank,
                "thread_id": thread_id, "max_iterations": max_iterations, "tier": tier,
                "extra_context": extra_context, "priority": priority,
                "compose_disposition": compose_disposition, "compactor": compactor,
                "compaction_threshold": compaction_threshold, "token_budget": token_budget,
                "failure_scope": failure_scope, "work_item_id_provider": work_item_id_provider,
                "on_run_started": on_run_started,
            }
            if owned_steps_turn_id is not None:
                arguments["owned_steps_turn_id"] = owned_steps_turn_id
            if owned_steps_initial_view is not None:
                arguments["owned_steps_initial_view"] = owned_steps_initial_view
            # AD-1208: forwarded only when armed, so every other caller's arguments are
            # unchanged (test_ad1239 pins the exact dict).
            if max_total_iterations is not None:
                arguments["max_total_iterations"] = max_total_iterations
            # AD-1156: forwarded only in plan mode, for the same reason.
            if plan_mode_tool_ids is not None:
                arguments["plan_mode_tool_ids"] = plan_mode_tool_ids
            # AD-1320: transported unchanged; absent => the arguments are unchanged.
            if budget_awareness_state is not None:
                arguments["budget_awareness_state"] = budget_awareness_state
            # AD-1322: transported unchanged; absent => the arguments are unchanged.
            if inner_loop_hook is not None:
                arguments["inner_loop_hook"] = inner_loop_hook
            # AD-1347 S3: forwarded only when set, for the same reason.
            if confinement is not None:
                arguments["confinement"] = confinement
            if fault_observer_for(runtime) is not None:
                arguments.update(fault_turn=fault_turn, fault_attempted=fault_attempted)
            registry = getattr(runtime, "tool_registry", None)
            registration = registry.get("browser") if registry is not None else None
            browser = getattr(registration, "tool", None)
            if isinstance(browser, BrowserTool):
                async with browser.reserve_use(agent_id=agent_id) as browser_use:
                    return await self._run_reserved(browser_use=browser_use, **arguments)
            return await self._run_reserved(**arguments)
        finally:
            _run_hold.end()

    async def _run_reserved(
        self,
        *,
        agent_id: str,
        instructions: str,
        task_text: str,
        runtime: Any,
        # Deprecated compatibility fallback for event-neutral synthetic runtimes.
        department: str = "",
        rank: str = "ensign",
        thread_id: str = "",
        max_iterations: int | None = None,
        tier: str | None = None,
        extra_context: dict | None = None,
        # BF-731: the LLM lane this run's calls belong in. None (every task
        # caller) leaves the loop's behaviour byte-identical; the conversational
        # DM path supplies the priority AD-637f already classified so a Captain
        # turn reaches the reserved interactive slots instead of queueing in the
        # shared background lane behind proactive cognition.
        priority: Any | None = None,
        # AD-1180: compose the shared agentic disposition into the system
        # prompt. Defaults to TRUE so a FUTURE call site inherits it rather
        # than having to remember -- which is the entire lesson of this AD.
        # AD-1177 authored the disposition and reached exactly one of five
        # paths, because each new caller passed a static ``instructions``
        # attribute straight through and nothing here composed anything. A
        # default of False would reproduce that failure the next time someone
        # adds a caller. What keeps this inert for operators is the config
        # gate (``agentic_tools.disposition_enabled``, default-OFF), NOT this
        # kwarg. Only the conversational path passes False, because its
        # ``instructions`` is the COMPOSED prompt that already carries the
        # block via the AD-1177 hook.
        compose_disposition: bool = True,
        # AD-1142: crew-child working-context compaction + spend ceiling.
        # PURE PASS-THROUGH — this method also serves the AD-839 conversational
        # path and the AD-1072 delegation path, so it deliberately reads NO
        # config for these. The crew executor owns the policy and resolves
        # them; every other caller leaves them None and gets today's loop,
        # except that an AD-1190 delegation grant also passes ``token_budget``,
        # and an armed AD-1208 conversational turn passes it with
        # ``max_total_iterations``.
        compactor: Any = None,
        compaction_threshold: int | None = None,
        token_budget: int | None = None,
        # AD-1248: the logical execution these tool failures belong to. Every
        # pass of one turn must share it, or an AD-1164 continuation cannot
        # supersede its own earlier failure. Callers that own a turn pass their
        # correlation id; a caller that does not supply one gets a fresh scope,
        # which is correct for a standalone run and safe for a sibling.
        failure_scope: str | None = None,
        work_item_id_provider: Callable[[], str | None] | None = None,
        on_run_started: Callable[[str], None] | None = None,
        owned_steps_turn_id: str | None = None,
        owned_steps_initial_view: owned_steps.OwnedStepsViewReference | None = None,
        browser_use: BrowserUse | None = None,
        fault_turn: ToolFaultTurn | None = None,
        fault_attempted: str = "",
        max_total_iterations: int | None = None,
        # AD-1156: plan mode's read-only allowlist. None -- every caller but a
        # plan-mode conversational turn -- leaves the offer and invoke unchanged.
        plan_mode_tool_ids: frozenset[str] | None = None,
        budget_awareness_state: AgenticBudgetAwarenessState | None = None,
        inner_loop_hook: Any = None,
        # AD-1347 S3: agent-created work's per-call confinement. None -- every other caller -- changes nothing.
        confinement: ToolCallConfinement | None = None,
    ) -> WorkItemAgenticOutcome:
        """Run one agentic work-item session and return its structured outcome.

        Reads the tool permission store, tool registry and intent bus off the
        ``runtime``. Mirrors the AD-856 inline loop exactly (zero behavior
        change on the AD-839 path), then additionally persists the tool trace to
        ``runtime.attachment_store`` and returns a :class:`WorkItemAgenticOutcome`.
        """
        from probos.cognitive.mcp_workbench import (
            MCP_DISPATCH_OFFER_CONTEXT_KEY,
            MCPDispatchOffer,
            MCPDispatchSource,
        )
        from probos.cognitive.swe_harness.agentic_loop import (
            TOKEN_SOURCE_MEASURED,
            AgenticLoop,
            PresentedToolResult,
            resolve_parallel_tool_settings,
            resolve_event_correlation_settings,
            resolve_tool_result_bounds,
            render_tool_output,
            truncate_tool_output,
        )
        from probos.cognitive.swe_harness.tool_call import (
            dedupe_llm_definitions,
            tool_registration_to_llm_definition,
        )

        registry = getattr(runtime, "tool_registry", None)
        perm_store = getattr(runtime, "tool_permission_store", None)
        intent_bus = getattr(runtime, "intent_bus", None)
        fault_observer = fault_observer_for(runtime)
        if fault_observer is not None and fault_turn is None:
            fault_turn = ToolFaultTurn()

        if extra_context is None:
            _context: dict[str, Any] = {}
        elif (
            type(extra_context) is not dict
            or len(extra_context) > len(_AGENTIC_EXTRA_CONTEXT_KEYS)
            or any(
                type(key) is not str or key not in _AGENTIC_EXTRA_CONTEXT_KEYS
                for key in extra_context
            )
        ):
            raise ValueError("agentic_context_invalid")
        else:
            _context = dict(extra_context)
        parent_operation_id = _context.get("_parent_operation_id")
        if parent_operation_id is not None and (
            type(parent_operation_id) is not str or not parent_operation_id
        ):
            raise ValueError("agentic_context_invalid")
        # AD-1190: only a delegated run may carry a tree budget, and only the exact type.
        if DELEGATION_TREE_BUDGET_KEY in _context and (
            type(_context[DELEGATION_TREE_BUDGET_KEY]) is not DelegationTreeBudget
            or type(_context.get("_delegation_depth")) is not int
            or _context["_delegation_depth"] < 1
        ):
            raise ValueError("agentic_context_invalid")
        # AD-1246: the exact grant type only, and only on a direct turn -- a
        # delegated or crew run cannot stop waiting the way AD-1165 does.
        if EXECUTION_LONG_RUN_GRANT_KEY in _context and (
            type(_context[EXECUTION_LONG_RUN_GRANT_KEY]) is not LongRunGrant
            or any(
                key in _context
                for key in ("_delegation_depth", "_crew_session_id", "_crew_work_item_id")
            )
        ):
            raise ValueError("agentic_context_invalid")
        # AD-1190: under configured ceilings a delegated run must carry its tree's budget.
        if (
            "_delegation_depth" in _context
            and DELEGATION_TREE_BUDGET_KEY not in _context
            and DelegationTreeBudget.from_config(
                getattr(getattr(runtime, "config", None), "agentic_tools", None)
            ) is not None
        ):
            raise ValueError("agentic_context_invalid")

        # AD-1156: the allowlist is exact, or the run does not start.
        if plan_mode_tool_ids is not None and (
            type(plan_mode_tool_ids) is not frozenset
            or not plan_mode_tool_ids
            or any(type(tool_id) is not str or not tool_id for tool_id in plan_mode_tool_ids)
        ):
            raise ValueError("plan_mode_tool_ids_invalid")

        # AD-1347 S3: a confinement is exact and never runs with plan mode, or the run does not start.
        if confinement is not None and (
            type(confinement) is not ToolCallConfinement or plan_mode_tool_ids is not None
        ):
            raise ValueError("tool_call_confinement_invalid")

        department, rank = _resolve_agentic_identity(
            runtime=runtime,
            tool_registry=registry,
            agent_id=agent_id,
            fallback_department=department,
            fallback_rank=rank,
        )

        executor = DispatchToolExecutor(
            registry=registry,
            effect_broker=getattr(runtime, "effect_broker", None),
            secret_masker=_runtime_secret_masker(runtime),
        )
        observed_tool_results: list[tuple[Any, Any]] = []
        owned_view_references: list[owned_steps.OwnedStepsViewReference] = []
        pending_owned_views: dict[
            str, tuple[owned_steps.OwnedStepsViewReference, str]
        ] = {}
        from probos.tools.publish_finding_tool import FindingToolResult

        delegation_evidence = DelegationEvidenceCollector(
            agent_id=agent_id, thread_id=thread_id,
        )

        def _record_tool_result(context: dict[str, Any], result: ToolResult) -> None:
            tool_id = context.get("tool_id") if type(context) is dict else None
            if tool_id == "run_python":
                observed_tool_results.append((tool_id, result))
            elif tool_id == "read_owned_steps" and result.error is None:
                try:
                    reference = owned_steps.OwnedStepsViewReference.model_validate(
                        result.metadata.get("owned_steps_view_reference")
                    )
                    if (
                        reference.actor_id != agent_id
                        or reference.thread_id != thread_id
                        or reference.turn_id != owned_steps_turn_id
                    ):
                        raise ValueError("owned_steps_view_scope_conflict")
                    if type(result.output) is not str or not result.output:
                        raise ValueError("owned_steps_presentation_render_failed")
                    if (
                        reference.view_id not in pending_owned_views
                        and len(pending_owned_views) >= 8
                    ):
                        raise ValueError("owned_steps_view_budget")
                    pending_owned_views[reference.view_id] = (
                        reference, result.output,
                    )
                except (AttributeError, TypeError, ValueError):
                    logger.warning(
                        "Owned-steps tool returned an invalid view reference for agent=%s; "
                        "the reply cannot authorize that page and must request a new read",
                        agent_id,
                    )
            elif (
                tool_id == "publish_finding"
                and isinstance(result, FindingToolResult)
                and result.error is None
            ):
                delegation_evidence.observe_publication(result.publication)

        executor.add_post_hook(_record_tool_result)

        # AD-1224: this wrapper is separate from the native executor. Durable
        # hooks only: preserve dispatch bus traffic and its existing post-hook.
        recording_enabled = wire_durable_tool_records(
            executor, event_log=getattr(runtime, "event_log", None),
            work_item_id_provider=work_item_id_provider,
        )
        # AD-1337 S2: SECRET_MASKED for this executor's masked calls. Not lifecycle traffic: at most one event per
        # call, and only when something was masked or withheld.
        wire_secret_masked_event(executor, emit_fn=getattr(runtime, "emit_event", None))

        mesh_ids: list[str] = []
        if intent_bus is not None and registry is not None:
            try:
                mesh_ids = register_mesh_intent_tools(registry, intent_bus)
            except Exception:
                logger.warning(
                    "AD-859a: failed to register mesh-intent tools for agent "
                    "%s; continuing with granted tools only",
                    agent_id, exc_info=True,
                )
                mesh_ids = []

        # AD-1007: drop mesh-intent tools this agent is explicitly RESTRICTED
        # from (a Captain capability disable). The conversational [MESH] path
        # gates the same way at reply_pipeline.step_4h; this is the agentic-loop
        # counterpart so a disabled capability is unavailable on BOTH paths.
        # Agent-precedence: only an explicit ``restricted`` resolution removes
        # the tool; ``granted``/``no_opinion`` leave it (role/ship default).
        # Honest-degrade: no store -> no filtering.
        intent_grant_store = getattr(runtime, "intent_grant_store", None)
        if intent_grant_store is not None and mesh_ids:
            mesh_ids = [
                m for m in mesh_ids
                if intent_grant_store.resolve_sync(agent_id, m) != "restricted"
            ]

        def _is_mcp_id(tool_id: str) -> bool:
            return tool_id == "find_mcp_tool" or tool_id.startswith("mcp:")

        granted_ids: list[str] = []
        if perm_store is not None:
            grants = perm_store.get_active_grants_sync(agent_id)
            granted_ids = [
                g.tool_id
                for g in grants
                if not g.is_restriction and g.tool_id not in _GATED_TOOL_IDS
                and g.tool_id not in _BLOCK_ONLY_TOOL_IDS
                and not _is_mcp_id(g.tool_id)
            ]

        # AD-1241: contribute search plus this run's bounded, authorized MCP
        # selection. Raw grants authorize access, not presentation membership.
        # Default-OFF: gated on config.mcp.agent_tools_enabled + a wired
        # workbench; neither route may offer MCP tools while the gate is off.
        mcp_ids: list[str] = []
        mcp_offer: MCPDispatchOffer | None = None
        workbench: MCPDispatchSource | None = getattr(runtime, "mcp_workbench", None)
        mcp_cfg = getattr(getattr(runtime, "config", None), "mcp", None)
        # BF-755: the refresher below must be armed by the SAME gate that built
        # the initial offer. Arming on the workbench alone would let a mid-turn
        # refresh introduce MCP tools on a vessel where the operator turned
        # agent_tools_enabled off.
        # AD-1156: plan mode withholds MCP, so neither the first offer nor the
        # refresher arms.
        mcp_offer_armed = plan_mode_tool_ids is None and workbench is not None and bool(
            getattr(mcp_cfg, "agent_tools_enabled", False)
        )
        if mcp_offer_armed:
            try:
                candidate_offer = await workbench.create_dispatch_offer(
                    agent_id,
                    preload_limit=int(
                        getattr(mcp_cfg, "max_directly_offered_tools", 0) or 0
                    ),
                )
                if (
                    type(candidate_offer) is not MCPDispatchOffer
                    or not workbench.accepts_dispatch_offer(candidate_offer, agent_id)
                ):
                    raise ValueError("MCP workbench returned an invalid dispatch offer")
                mcp_ids = workbench.dispatch_tool_ids(
                    agent_id, candidate_ids=candidate_offer.selected_ids
                )
                allowed_ids = {"find_mcp_tool", *candidate_offer.selected_ids}
                if type(mcp_ids) is not list or any(
                    type(tool_id) is not str or tool_id not in allowed_ids
                    for tool_id in mcp_ids
                ):
                    raise ValueError("MCP workbench returned an invalid initial selection")
                mcp_offer = candidate_offer
            except Exception:
                mcp_offer = None
                logger.warning(
                    "AD-1019c: failed to resolve MCP workbench tools for agent "
                    "%s; continuing without MCP tools",
                    agent_id, exc_info=True,
                )
                mcp_ids = []

        # AD-1066: offer the sandboxed code-execution tool when the operator has
        # enabled execution (config.execution.enabled). It is the keystone for
        # document / data tasks — the agent writes a Python script (python-docx,
        # openpyxl, matplotlib, reportlab, …) and any file it produces becomes a
        # downloadable artifact on the chat thread. Registered idempotently
        # (mirrors the AD-856 mesh-tool registration); gated + sandboxed
        # (AD-993/994); empty default_permissions ⇒ ship-wide READ ⇒ invokable.
        exec_ids: list[str] = []
        exec_cfg = getattr(getattr(runtime, "config", None), "execution", None)
        if (
            getattr(exec_cfg, "enabled", False)
            and registry is not None
            and getattr(runtime, "effect_broker", None) is None
        ):
            try:
                from probos.tools.code_execution_tool import CodeExecutionTool

                if registry.get("run_python") is None:
                    registry.register(
                        CodeExecutionTool(runtime=runtime),
                        provider="AD-1066",
                        tags=["run_python", "code_execution"],
                    )
                exec_ids = ["run_python"]
            except Exception:
                logger.warning(
                    "AD-1066: failed to register/offer the code-execution tool "
                    "for agent %s; continuing without it",
                    agent_id, exc_info=True,
                )
                exec_ids = []

        # AD-1068: offer the use_skill tool whenever the cognitive-skill catalog
        # is wired — it loads a skill's SKILL.md body + bundled-script manifest
        # into the loop so the agent can run the skill's scripts via run_python
        # (AD-1066) by absolute path. Read-only (does NOT itself require
        # execution.enabled; running the returned scripts does). Registered
        # idempotently (mirrors the AD-1066 block); empty default_permissions ⇒
        # ship-wide READ ⇒ invokable.
        skill_ids: list[str] = []
        if (
            getattr(runtime, "cognitive_skill_catalog", None) is not None
            and registry is not None
        ):
            try:
                from probos.tools.use_skill_tool import UseSkillTool

                if registry.get("use_skill") is None:
                    registry.register(
                        UseSkillTool(runtime=runtime),
                        provider="AD-1068",
                        tags=["use_skill", "skills"],
                    )
                skill_ids = ["use_skill"]
            except Exception:
                logger.warning(
                    "AD-1068: failed to register/offer the use_skill tool for "
                    "agent %s; continuing without it",
                    agent_id, exc_info=True,
                )
                skill_ids = []

        # AD-1209 (#1160): let the agent READ a task's state. Without it the
        # only route toward answering "is it done?" is to do the work and see,
        # so a status question becomes a second execution of the job -- measured
        # at 106s and fifteen repeat HTTP fetches on 2026-07-31, and four work
        # items from one request on 2026-08-08. Read-only and ownership-scoped;
        # it cannot cancel, resume or mutate anything (AD-1204 owns resumption).
        # Offered whenever a work-item store exists, registered idempotently,
        # mirroring the AD-1068 block above.
        status_ids: list[str] = []
        if getattr(runtime, "work_item_store", None) is not None and registry is not None:
            try:
                from probos.tools.work_item_status_tool import WorkItemStatusTool

                if registry.get("work_item_status") is None:
                    registry.register(
                        WorkItemStatusTool(runtime=runtime),
                        provider="AD-1209",
                        tags=["work_item_status", "tasks"],
                    )
                status_ids = ["work_item_status"]
            except Exception:
                logger.warning(
                    "AD-1209: failed to register/offer the work_item_status tool "
                    "for agent %s; continuing without it — a status question may "
                    "restart the work it is asking about",
                    agent_id, exc_info=True,
                )
                status_ids = []

        # AD-1229 (#1202): let the agent READ what became of a direct message it
        # sent -- delivered, and whether the recipient wrote back -- instead of
        # inferring it from later prose or asking again. Read-only and scoped to
        # the asking agent's own DMs; it reports what the Ward Room stores and
        # never a judgement. `is True` keeps a mock config from arming it.
        # Registered idempotently, mirroring the AD-1209 block above.
        receipt_ids: list[str] = []
        _ward_room_cfg = getattr(getattr(runtime, "config", None), "ward_room", None)
        if (
            getattr(_ward_room_cfg, "message_receipts_enabled", False) is True
            and getattr(runtime, "ward_room", None) is not None
            and registry is not None
        ):
            try:
                from probos.tools.message_receipts_tool import MessageReceiptsTool

                if registry.get("message_receipts") is None:
                    registry.register(
                        MessageReceiptsTool(runtime=runtime),
                        provider="AD-1229",
                        tags=["message_receipts", "ward_room"],
                    )
                receipt_ids = ["message_receipts"]
            except Exception:
                logger.warning(
                    "AD-1229: failed to register/offer the message_receipts tool "
                    "for agent %s; continuing without it -- whether a DM was "
                    "answered may be judged from recollection",
                    agent_id, exc_info=True,
                )
                receipt_ids = []

        # AD-1378 S0 (#1935): the creative tool play_synth_phrase, offered to an allowlisted crew member's own
        # conversation only. Off by default (music.enabled); never in plan mode, under a confinement or in a child run,
        # and only once startup has wired the host client and the practice record service. The id is the tool
        # module's constant, so no literal id reaches test_every_tool_the_executor_can_offer_is_classified.
        # AD-1378 S2 (L4c2): the lesson service's own note, when it gives one for this run's conversation, is added to the
        # definition (D22); an ``offer_note`` that raises withdraws the tool, as any other failure in this block does.
        synth_ids: list[str] = []
        synth_note: str | None = None
        if (
            getattr(getattr(getattr(runtime, "config", None), "music", None), "enabled", False) is True
            and plan_mode_tool_ids is None
            and confinement is None
            and registry is not None
            and getattr(runtime, "music_host", None) is not None
            and getattr(runtime, "practice_records", None) is not None
        ):
            try:
                from probos.execution.command_escalation import DISPATCHED_WORK_ITEM_RUN
                from probos.execution.turn_provenance import CAPTAIN_CONVERSATION_AGENT
                from probos.tools.synth_phrase_tool import (
                    SYNTH_TOOL_ID,
                    SYNTH_WITHHELD_CONTEXT_KEYS,
                    SynthPhraseTool,
                    allowlisted_agent_type,
                    in_conversation_thread,
                )

                if (
                    not SYNTH_WITHHELD_CONTEXT_KEYS.intersection(_context)
                    and DISPATCHED_WORK_ITEM_RUN.get() is not True
                    and isinstance(agent_id, str)
                    and agent_id != ""
                    and CAPTAIN_CONVERSATION_AGENT.get() == agent_id
                    and allowlisted_agent_type(runtime, agent_id) is not None
                    and await in_conversation_thread(runtime, agent_id, thread_id)
                ):
                    if registry.get(SYNTH_TOOL_ID) is None:
                        registry.register(
                            SynthPhraseTool(runtime=runtime),
                            provider="AD-1378",
                            tags=[SYNTH_TOOL_ID, "creative"],
                        )
                    synth_ids = [SYNTH_TOOL_ID]
                    # The registry refuses a restricted agent at invoke; the offer follows the same decision.
                    if not registry.check_permission(
                        agent_id,
                        SYNTH_TOOL_ID,
                        ToolPermission.READ,
                        agent_department=department,
                        agent_rank=rank,
                    ):
                        synth_ids = []
                    else:
                        lessons = getattr(runtime, "lessons", None)
                        if lessons is not None:
                            synth_note = lessons.offer_note(agent_id, thread_id)
            except Exception:
                logger.warning(
                    "AD-1378: failed to register/offer the play_synth_phrase tool "
                    "for agent %s; continuing without it",
                    agent_id, exc_info=True,
                )
                synth_ids = []
                synth_note = None

        # AD-1378 S1 (#1935): the hearing tool listen_to_sound, offered under S0's gate: the same outer conditions (enabled,
        # no plan mode, no confinement, startup has wired both halves), the Captain-conversation provenance, the
        # allowlist and the thread, and block-only so a grant never adds it. A muted agent is still offered it and is
        # told so by the note (D17), which is computed once per run. The id is the tool module's constant. AD-1378 S2 (L4c2):
        # the lesson service's own note, when it gives one for this run's conversation, follows it (D22); an ``offer_note``
        # that raises withdraws the tool, as any other failure in this block does.
        hearing_ids: list[str] = []
        hearing_note: str | None = None
        if (
            getattr(getattr(getattr(runtime, "config", None), "hearing", None), "enabled", False) is True
            and plan_mode_tool_ids is None
            and confinement is None
            and registry is not None
            and getattr(runtime, "hearing_control", None) is not None
            and getattr(runtime, "hearing_listener", None) is not None
        ):
            try:
                from probos.execution.command_escalation import DISPATCHED_WORK_ITEM_RUN
                from probos.execution.turn_provenance import CAPTAIN_CONVERSATION_AGENT
                from probos.tools.conversation_scope import in_conversation_thread
                from probos.tools.hearing_tool import (
                    HEARING_TOOL_ID,
                    HEARING_WITHHELD_CONTEXT_KEYS,
                    ListenToSoundTool,
                    _allowlisted,
                    hearing_state_note,
                )

                if (
                    not HEARING_WITHHELD_CONTEXT_KEYS.intersection(_context)
                    and DISPATCHED_WORK_ITEM_RUN.get() is not True
                    and isinstance(agent_id, str)
                    and agent_id != ""
                    and CAPTAIN_CONVERSATION_AGENT.get() == agent_id
                    and _allowlisted(runtime, agent_id)
                    and await in_conversation_thread(runtime, agent_id, thread_id)
                ):
                    if registry.get(HEARING_TOOL_ID) is None:
                        registry.register(
                            ListenToSoundTool(runtime=runtime),
                            provider="AD-1378",
                            tags=[HEARING_TOOL_ID, "hearing"],
                        )
                    hearing_ids = [HEARING_TOOL_ID]
                    # The registry refuses a restricted agent at invoke; the offer follows the same decision.
                    if not registry.check_permission(
                        agent_id,
                        HEARING_TOOL_ID,
                        ToolPermission.READ,
                        agent_department=department,
                        agent_rank=rank,
                    ):
                        hearing_ids = []
                    else:
                        hearing_note = hearing_state_note(runtime.hearing_control.muted(agent_id))
                        lessons = getattr(runtime, "lessons", None)
                        if lessons is not None:
                            note = lessons.offer_note(agent_id, thread_id)
                            if note is not None:
                                hearing_note += note
            except Exception:
                logger.warning(
                    "AD-1378: failed to register/offer the listen_to_sound tool "
                    "for agent %s; continuing without it",
                    agent_id, exc_info=True,
                )
                hearing_ids = []
                hearing_note = None

        owned_steps_ids: list[str] = []
        if (
            owned_steps_turn_id is not None
            and registry is not None
            and registry.get("read_owned_steps") is not None
            and registry.check_permission(
                agent_id,
                "read_owned_steps",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            )
        ):
            owned_steps_ids = ["read_owned_steps"]

        # AD-1226 (#1197): let the agent READ BACK something it produced. The
        # episode carries a content-addressable ref, not a copy, so "what was in
        # that list you sent me?" is answerable without the text ever having
        # been carried in context -- and without producing it a second time.
        # Measured 2026-08-08: a correctly delivered fifteen-row table, and four
        # minutes later the agent reporting that it could not see what it had
        # sent. Read-only and ownership-scoped. Flag-gated AND store-gated:
        # without the attachment store there is nothing to read back, and an
        # offer pointing at nothing is worse than no offer. Registered
        # idempotently, mirroring the AD-1209 block above.
        recall_ids: list[str] = []
        _memory_cfg = getattr(getattr(runtime, "config", None), "memory", None)
        if (
            getattr(_memory_cfg, "recall_outcome_refs_enabled", False)
            and getattr(runtime, "attachment_store", None) is not None
            and registry is not None
        ):
            try:
                from probos.tools.recall_artifact_tool import RecallArtifactTool

                if registry.get("recall_artifact") is None:
                    registry.register(
                        RecallArtifactTool(runtime=runtime),
                        provider="AD-1226",
                        tags=["recall_artifact", "artifacts"],
                    )
                recall_ids = ["recall_artifact"]
            except Exception:
                logger.warning(
                    "AD-1226: failed to register/offer the recall_artifact tool "
                    "for agent %s; continuing without it — a question about the "
                    "agent's own earlier output may be answered from "
                    "recollection or by redoing the work",
                    agent_id, exc_info=True,
                )
                recall_ids = []

        # AD-1228 (#1201): offer the standing_interest tool wherever it is
        # registered -- finalize registers it only while the feature is on, so
        # with the feature off nothing changes here. Offered at READ, so an
        # ensign can list the interests held about them; the tool itself gates
        # register and revoke on write. The executor never registers it: without
        # the feature there is no service behind it.
        interest_ids: list[str] = []
        if registry is not None and registry.get("standing_interest") is not None:
            if registry.check_permission(
                agent_id,
                "standing_interest",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                interest_ids = ["standing_interest"]

        # AD-1072: the conversational-loop discovery + delegation tools, both
        # default-OFF (config.agentic_tools). With both flags off this whole
        # section is inert and ``tool_ids`` is byte-identical to the AD-1068 set.
        agentic_tools_cfg = getattr(
            getattr(runtime, "config", None), "agentic_tools", None
        )

        # AD-1072: offer the read-only capability-search tool when enabled. It
        # lets the agent discover tools / skills / mesh-intents by keyword before
        # acting, instead of confabulating a verb (BF-651 / AD-1064). Registered
        # idempotently (mirrors the AD-1066/1068 blocks); read-only.
        search_ids: list[str] = []
        if (
            getattr(agentic_tools_cfg, "tool_search_enabled", False)
            and registry is not None
        ):
            try:
                from probos.tools.search_capabilities_tool import (
                    SearchCapabilitiesTool,
                )

                if registry.get("search_capabilities") is None:
                    registry.register(
                        SearchCapabilitiesTool(runtime=runtime),
                        provider="AD-1072",
                        tags=["search_capabilities", "discovery"],
                    )
                search_ids = ["search_capabilities"]
            except Exception:
                logger.warning(
                    "AD-1072: failed to register/offer the search_capabilities "
                    "tool for agent %s; continuing without it",
                    agent_id, exc_info=True,
                )
                search_ids = []

        # AD-1072: offer the delegation tool when enabled. It hands a bounded
        # subtask to another crew agent by callsign, routed through THIS same
        # governed executor (so the delegate's tool permissions / consensus gates
        # / tool-trace all apply). Bounded by delegation_max_depth (recursion
        # guard) + delegation_max_iterations. The tool reuses the parent
        # executor's own LLM client (self._llm). Registered idempotently.
        delegate_ids: list[str] = []
        if (
            getattr(agentic_tools_cfg, "delegation_enabled", False)
            and registry is not None
        ):
            try:
                from probos.tools.delegate_task_tool import DelegateTaskTool

                if registry.get("delegate_task") is None:
                    registry.register(
                        DelegateTaskTool(
                            runtime=runtime,
                            llm_client=self._llm,
                            max_depth=getattr(
                                agentic_tools_cfg, "delegation_max_depth", 1
                            ),
                            max_iterations=getattr(
                                agentic_tools_cfg, "delegation_max_iterations", 5
                            ),
                            tier=getattr(
                                agentic_tools_cfg, "delegation_tier", "standard"
                            ),
                        ),
                        provider="AD-1072",
                        tags=["delegate_task", "delegation"],
                    )
                delegate_ids = ["delegate_task"]
            except Exception:
                logger.warning(
                    "AD-1072: failed to register/offer the delegate_task tool "
                    "for agent %s; continuing without it",
                    agent_id, exc_info=True,
                )
                delegate_ids = []

        # AD-1190: a root run that offers delegation opens its tree's budget.
        if delegate_ids and "_delegation_depth" not in _context:
            tree_budget = DelegationTreeBudget.from_config(agentic_tools_cfg)
            if tree_budget is not None:
                _context[DELEGATION_TREE_BUDGET_KEY] = tree_budget

        self_query_ids: list[str] = []
        if (
            getattr(agentic_tools_cfg, "self_query_enabled", False)
            and registry is not None
        ):
            try:
                from probos.tools.self_query_tool import SelfQueryTool

                if registry.get("self_query") is None:
                    registry.register(
                        SelfQueryTool(
                            telemetry=getattr(runtime, "introspective_telemetry", None),
                        ),
                        provider="AD-1258",
                        tags=["self_query", "introspection"],
                    )
                if registry.check_permission(
                    agent_id,
                    "self_query",
                    ToolPermission.READ,
                    agent_department=department,
                    agent_rank=rank,
                ):
                    self_query_ids = ["self_query"]
            except Exception:
                logger.warning(
                    "AD-1258: self_query registration or offer failed; "
                    "continuing with the other tools without self_query",
                )

        event_log_ids: list[str] = []
        if registry is not None and registry.get("event_log_query") is not None:
            if registry.check_permission(
                agent_id,
                "event_log_query",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                event_log_ids = ["event_log_query"]

        # AD-1139: offer the read-only Oracle consult tool when startup
        # registered it (default-OFF via config.agentic_tools). It lets the
        # agent reach the ship's shared knowledge commons — Σ tiers only, never
        # the sovereign episodic shard — mid-task, instead of only receiving
        # Oracle context passively during perceive. Permission-checked, and an
        # agent whose department/rank is denied simply does not see the tool
        # (silent honest-degrade, mirroring the event_log_query block above).
        oracle_ids: list[str] = []
        if registry is not None and registry.get("oracle_query") is not None:
            if registry.check_permission(
                agent_id,
                "oracle_query",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                oracle_ids = ["oracle_query"]

        # BF-1015 S1 (#1904): offer the whole-record reader when startup registered it (the oracle_query flag).
        # Read-only; permission-checked like oracle_query, so a denied agent does not see it.
        read_record_ids: list[str] = []
        if registry is not None and registry.get("read_record") is not None:
            if registry.check_permission(
                agent_id,
                "read_record",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                read_record_ids = ["read_record"]

        # AD-628i S3 (#1928): offer the read-only drill query when the runtime registered it (after the due-drill
        # check starts). Permission-checked like read_record, so an agent outside its departments does not see it.
        drill_query_ids: list[str] = []
        if registry is not None and registry.get("drill_query") is not None:
            if registry.check_permission(
                agent_id,
                "drill_query",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                drill_query_ids = ["drill_query"]

        # AD-1426 S4 (#2074): offer the corroboration check when the runtime registered it (belief_revision.enabled).
        # Permission-checked like drill_query, so an agent outside its departments does not see it.
        corroboration_ids: list[str] = []
        if registry is not None and registry.get("corroboration_query") is not None:
            if registry.check_permission(
                agent_id,
                "corroboration_query",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                corroboration_ids = ["corroboration_query"]

        # AD-1427 S2b1 (#2075): offer the belief-conflict settle tool when the runtime registered it
        # (belief_revision.open_conflicts_enabled). It changes the caller's own working memory, so it is
        # permission-checked at WRITE, like publish_finding; an agent outside its departments does not see it.
        belief_conflict_ids: list[str] = []
        if registry is not None and registry.get("belief_conflicts") is not None:
            if registry.check_permission(
                agent_id,
                "belief_conflicts",
                ToolPermission.WRITE,
                agent_department=department,
                agent_rank=rank,
            ):
                belief_conflict_ids = ["belief_conflicts"]

        # AD-1377 (#1934): offer the read-only GitHub issue lookup when the runtime registered it
        # (agentic_tools.issue_lookup_repository). An agent outside its departments does not see it.
        github_issue_ids: list[str] = []
        if registry is not None and registry.get("github_issue") is not None:
            if registry.check_permission(
                agent_id,
                "github_issue",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                github_issue_ids = ["github_issue"]

        # AD-1382 (#1948): offer the order flag when the runtime registered it. It records a flag and posts it, so it is
        # permission-checked at WRITE; an agent outside its departments does not see it.
        order_flag_ids: list[str] = []
        if registry is not None and registry.get("flag_order") is not None:
            if registry.check_permission(
                agent_id,
                "flag_order",
                ToolPermission.WRITE,
                agent_department=department,
                agent_rank=rank,
            ):
                order_flag_ids = ["flag_order"]

        # AD-1140: offer the commons-write tool when startup registered it
        # (default-OFF via config.agentic_tools). It is the write half of Σ —
        # the agent records a finding into Ship's Records so a different agent
        # in a later session reaches it through ``oracle_query``. WRITE-level,
        # and an agent whose department/rank is denied simply does not see the
        # tool (silent honest-degrade, mirroring the two blocks above).
        publish_ids: list[str] = []
        if registry is not None and registry.get("publish_finding") is not None:
            if registry.check_permission(
                agent_id,
                "publish_finding",
                ToolPermission.WRITE,
                agent_department=department,
                agent_rank=rank,
            ):
                publish_ids = ["publish_finding"]

        from probos.tools.work_item_pull_tool import WORK_PULL_ROOM_CONTEXT_KEYS

        work_pull_ids: list[str] = []
        pull_resolver = getattr(runtime, "resolve_workforce_pull_resource", None)
        if (
            registry is not None
            and getattr(runtime, "work_item_store", None) is not None
            and callable(pull_resolver)
            and not any(key in _context for key in WORK_PULL_ROOM_CONTEXT_KEYS)
        ):
            for tool_id, action, permission in (
                ("discover_work_items", "discover", ToolPermission.READ),
                ("claim_work_item", "claim", ToolPermission.WRITE),
            ):
                if registry.get(tool_id) is None:
                    continue
                resource = pull_resolver(agent_id, action, True)
                if resource is not None and registry.check_permission(
                    agent_id, tool_id, permission,
                    agent_department=department, agent_rank=rank,
                    agent_types=[resource.agent_type],
                ):
                    work_pull_ids.append(tool_id)

        # AD-1153: offer the browser READ-ONLY (default-OFF via
        # config.agentic_tools.browser_enabled). Two flags, one AND: the config
        # gate plus ``registry.get("browser")``, which already carries
        # ``browser_tool.enabled`` and the Playwright-import check from
        # ``_wire_browser_tool`` — so the availability logic is not re-derived
        # here. Permission-checked at READ, which is exactly what
        # ``check_and_invoke`` requires at invoke time, so an offered agent is an
        # invoking agent. The registered rank matrix keeps ``ensign: none``
        # (DD-2): rank is trust-derived, so that denies the browser precisely to
        # agents that are new, self-designed or currently failing. Denied ⇒ the
        # tool is silently absent (honest-degrade, mirroring the blocks above).
        #
        # NOTE for AD-1154 (#1081): admitting ``click`` / ``type`` here makes the
        # tier-3 path reachable, and BF-682 (the raw confirmation token in the
        # TOOL_INTERVENTION_REQUIRED payload) becomes a precondition to close
        # first. No action in ``_BROWSER_LOOP_ACTIONS`` can reach tier 3, so no
        # token is minted on this path today.
        browser_ids: list[str] = []
        if (
            plan_mode_tool_ids is None  # AD-1156: plan mode withholds the browser
            and getattr(agentic_tools_cfg, "browser_enabled", False)
            and registry is not None
            and registry.get("browser") is not None
        ):
            if registry.check_permission(
                agent_id,
                "browser",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                browser_ids = ["browser"]
                self._warn_once_on_open_browser_egress(runtime)

        # AD-1153 / DD-1: arm the read-only guard ONLY when the tool reached the
        # loop through the block above AND the agent does not already hold it
        # through a Captain grant. An agent can hold ``browser`` by both routes;
        # narrowing the grant path would silently revoke a working capability and
        # invert Layer 4's grant-UP semantics (``browser`` is deliberately NOT in
        # ``_GATED_TOOL_IDS`` — it carries no ``allowed_departments``, so the
        # gate would have nothing to protect and would only remove the Captain's
        # escape hatch for probationary agents).
        # BF-690: one decision, two consequences. The condition that arms the
        # invoke-time guard also narrows the schema the agent is offered, so the
        # advertised action set and the permitted action set cannot disagree.
        # ``None`` = unarmed = the offer is passed through verbatim.
        restricted_browser_actions: frozenset[str] | None = None
        if browser_ids and "browser" not in granted_ids:
            restricted_browser_actions = _BROWSER_LOOP_ACTIONS
            executor.restrict_browser_actions(_BROWSER_LOOP_ACTIONS)

        # AD-1154: arm the approval inbox on the same seam. Default-OFF via
        # ``config.approval_inbox.enabled``; off ⇒ ``_approval_inbox`` stays
        # None and ``invoke`` is byte-identical to AD-1153. Armed only when the
        # request store is actually wired, because an inbox with nowhere to file
        # would refuse every tier-3 action without recording it — a strictly
        # worse outcome than today's gate. ``action_approval_store`` may be None:
        # standing rules are a separate flag and an absent store simply means no
        # rule can match, which is the fail-closed direction.
        approval_cfg = getattr(
            getattr(runtime, "config", None), "approval_inbox", None
        )
        capability_request_store = getattr(runtime, "capability_request_store", None)
        if (
            getattr(approval_cfg, "enabled", False)
            and capability_request_store is not None
        ):
            executor.arm_approval_inbox(
                request_store=capability_request_store,
                approval_store=getattr(runtime, "action_approval_store", None),
                config=approval_cfg,
            )

        tool_ids = list(
            dict.fromkeys([
                *granted_ids, *mesh_ids, *mcp_ids, *exec_ids, *skill_ids,
                *status_ids, *owned_steps_ids, *recall_ids, *interest_ids,
                *search_ids, *delegate_ids, *event_log_ids, *oracle_ids, *read_record_ids,
                *drill_query_ids, *corroboration_ids, *belief_conflict_ids, *github_issue_ids, *order_flag_ids,
                *publish_ids, *work_pull_ids, *browser_ids, *self_query_ids,
                *receipt_ids,
                *synth_ids,
                *hearing_ids,
            ])
        )
        if getattr(runtime, "effect_broker", None) is not None:
            tool_ids = [
                tool_id for tool_id in tool_ids if tool_id != "run_python"
            ]
        # AD-1156: plan mode narrows the offer to its allowlist and arms the
        # matching invoke-time guard -- one decision, two consequences (BF-690).
        # BF-965: the loop refuses a tool the model names without being offered
        # it before any executor sees the call; this guard stays as defence in
        # depth, because the registry resolves every REGISTERED tool and a direct
        # executor call is checked against no offer. It refuses before a call is
        # resolved, parked (AD-1154) or run. Filtered
        # after every block has contributed, so a tool added to the union later
        # is withheld until it is classified, not offered by default.
        if plan_mode_tool_ids is not None:
            tool_ids = [tool_id for tool_id in tool_ids if tool_id in plan_mode_tool_ids]
            executor.restrict_to_plan_mode(plan_mode_tool_ids)
        # AD-1347 S3: the offer stays whole -- the agent may name any tool it holds -- and the call decides (D4).
        if confinement is not None:
            executor.confine_calls(confinement)
        # BF-755: the non-MCP half, so a mid-turn refresh can REBUILD the MCP
        # half from the current authorized view rather than unioning onto the
        # old one. An append-only merge could never drop a tool whose server was
        # disabled or whose grant was revoked mid-turn.
        non_mcp_ids = [tool_id for tool_id in tool_ids if not _is_mcp_id(tool_id)]
        mcp_insert_at = len(dict.fromkeys([*granted_ids, *mesh_ids]))

        tools: list[dict[str, Any]] = []
        # AD-1248: one scope for this whole run, so every pass of a turn shares
        # it and a continuation supersedes its own earlier calls. Root == scope
        # here because these are the execution's OWN calls; a delegated child
        # inherits this root under a fresh scope.
        _failure_scope = (
            scope_from_source(failure_scope) if failure_scope else mint_scope()
        )
        # AD-1163: resolved once, before the loop, so the browser offer can name
        # the Captain's open page. AD-1158/1162 made the binding WORK; this is
        # what makes the agent aware it exists.
        if browser_use is not None:
            _captain_row = (
                {"session_id": browser_use.session.session_id, "url": browser_use.page_url}
                if browser_use.session is not None and browser_use.session.owner_id == "captain" else None
            )
        else:
            _captain_row = _captain_browser_session(runtime)

        # AD-1189: default-OFF; at 0 nothing is imported or registered.
        manifest_offer: ToolManifestOffer | None = None
        # After an arming attempt, load_tools enters an offer only as the armed meta.
        skipped_meta_ids: frozenset[str] = frozenset()
        deferred_threshold = getattr(
            agentic_tools_cfg, "deferred_tool_schema_threshold_bytes", 0
        )
        if (
            type(deferred_threshold) is int
            and deferred_threshold > 0
            and registry is not None
        ):
            try:
                from probos.cognitive.tool_manifest import (
                    LOAD_TOOLS_ID,
                    arm_tool_manifest,
                    is_load_tools_registration,
                )

                try:
                    manifest_offer = arm_tool_manifest(
                        registry, agent_id=agent_id, threshold_bytes=deferred_threshold,
                    )
                finally:
                    if is_load_tools_registration(registry.get(LOAD_TOOLS_ID)):
                        skipped_meta_ids = frozenset({LOAD_TOOLS_ID})
                if manifest_offer is not None and not registry.check_permission(
                    agent_id,
                    LOAD_TOOLS_ID,
                    ToolPermission.READ,
                    agent_department=department,
                    agent_rank=rank,
                ):
                    logger.warning(
                        "AD-1189: agent %s may not invoke %s, so a withheld tool "
                        "definition could never be loaded; offering every "
                        "definition in full",
                        agent_id, LOAD_TOOLS_ID,
                    )
                    manifest_offer = None
            except Exception:
                logger.warning(
                    "AD-1189: arming deferred tool schemas failed for agent %s; "
                    "offering every definition in full",
                    agent_id, exc_info=True,
                )
                manifest_offer = None

        offered_names: set[str] = set()

        # AD-1240 (F1): the recovery reader a worked call advertises must survive
        # the AD-1189 deferred-schema consumer. Delivery is armed unless plan mode
        # withholds ``read_file``; the reader's definition is then kept in full
        # only when a real owner is injected and the strict profile is off, so a
        # strict run (legacy delivery) and an unavailable owner (AD-1189 withholds
        # as before) keep today's offer.
        _delivery_armed = plan_mode_tool_ids is None or "read_file" in plan_mode_tool_ids
        _recovery_reader_full = _delivery_armed and not executor.protected_effects_enabled and not isinstance(resolve_workspace_results(runtime), UnavailableWorkspaceResults)

        def _build_tools(
            ids: list[str],
        ) -> tuple[list[dict[str, Any]], tuple[str, ...]]:
            """BF-755: assemble the offer for *ids*. Extracted so the same
            assembly can run again mid-turn when discovery changes the set --
            two assemblies that could drift is the shape this repo keeps
            producing, so there is exactly one. Return canonical MCP identities
            only for the exact definition objects retained after dedupe."""
            built: list[dict[str, Any]] = []
            mcp_definition_ids: dict[int, str] = {}
            keep_full: set[str] = set()
            if registry is None:
                return built, ()
            meta_ids = () if manifest_offer is None else (manifest_offer.meta_tool_id,)
            for tid in [*(t for t in ids if t not in skipped_meta_ids), *meta_ids]:
                reg = registry.get(tid)
                if reg is None:
                    continue
                definition = tool_registration_to_llm_definition(reg)
                # BF-690: only the restricted browser offer is rewritten; every
                # other tool, and an unarmed browser, is byte-identical.
                if tid == "browser" and restricted_browser_actions is not None:
                    definition = _narrow_browser_offer(
                        definition, restricted_browser_actions
                    )
                if tid == "browser" and _captain_row is not None:
                    definition = _announce_shared_session(definition, _captain_row)
                    logger.info("AD-1163: reserved shared browser offered to agent %s", agent_id)
                if synth_note is not None and tid in synth_ids:
                    definition = _append_offer_note(
                        definition,
                        synth_note,
                        warning=(
                            "AD-1378: the play_synth_phrase offer has no function block to annotate (shape %s); "
                            "the agent will not be told about the lesson open in this conversation."
                        ),
                    )
                if hearing_note is not None and tid in hearing_ids:
                    definition = _append_offer_note(
                        definition,
                        hearing_note,
                        warning=(
                            "AD-1378: the listen_to_sound offer has no function block to annotate (shape %s); "
                            "the agent will not be told whether hearing is on or muted."
                        ),
                    )
                built.append(definition)
                if tid.startswith("mcp:"):
                    mcp_definition_ids[id(definition)] = tid
                if manifest_offer is not None and (
                    _is_mcp_id(tid)
                    or not manifest_offer.may_defer(tid)
                    or (tid == "browser" and _captain_row is not None)
                    or (hearing_note is not None and tid in hearing_ids)
                    or (synth_note is not None and tid in synth_ids)
                    or (tid == "read_file" and _recovery_reader_full)
                ):
                    keep_full.add((definition.get("function") or {}).get("name") or "")
            # BF-757: last gate before the provider. A duplicate function name
            # makes it reject the WHOLE request, so one collision would cost the
            # agent every tool rather than the one.
            deduped = dedupe_llm_definitions(built, agent_id=agent_id)
            if manifest_offer is not None:
                deduped = manifest_offer.present(deduped, keep_full=frozenset(keep_full))
            # AD-1248 / DD-1a: record what the model was ACTUALLY offered, POST
            # dedupe -- a pre-dedupe capture names tools that were never sent.
            # Accumulated because BF-755 can re-offer mid-turn, so a single
            # snapshot would miss a tool the agent really did call.
            for _definition in deduped:
                _offered = (_definition.get("function") or {}).get("name")
                if isinstance(_offered, str) and _offered:
                    offered_names.add(_offered)
            published_ids = tuple(
                mcp_definition_ids[id(definition)]
                for definition in deduped
                if id(definition) in mcp_definition_ids
            )
            return deduped, published_ids

        tools, published_mcp_ids = _build_tools(tool_ids)
        if mcp_offer is not None:
            mcp_offer.acknowledge_published(published_mcp_ids)
        # AD-1189: a manifest that would not shrink the offer is dropped (run as at 0).
        if manifest_offer is not None and not manifest_offer.armed:
            manifest_offer = None
        elif manifest_offer is not None:
            executor.arm_deferred_schemas(manifest_offer)
            full_bytes, presented_bytes = manifest_offer.offer_bytes
            logger.info(
                "AD-1189: agent %s's first offer withholds %d tool definition(s) "
                "behind load_tools: %d bytes presented instead of %d",
                agent_id, manifest_offer.withheld_count, presented_bytes, full_bytes,
            )

        # AD-1189: after a fallback re-offer, the published MCP ids may describe an older offer.
        mcp_publication_stale: list[bool] = [False]

        def _republish_manifest_loads() -> list[dict[str, Any]] | None:
            """AD-1189: offer requested definitions in full through the one builder."""
            if (
                manifest_offer is None
                or not manifest_offer.armed
                or not manifest_offer.has_pending_loads()
            ):
                return None
            try:
                refreshed, presented_mcp_ids = _build_tools(tool_ids)
                manifest_offer.commit_presentation()
                if presented_mcp_ids != published_mcp_ids:
                    mcp_publication_stale[0] = True
                return refreshed
            except Exception:
                logger.warning(
                    "AD-1189: re-offering requested tool definitions for %s failed; "
                    "keeping the last offer; withheld tools stay refused until a "
                    "re-offer succeeds",
                    agent_id[:12], exc_info=True,
                )
                return None

        def _refresh_tools() -> list[dict[str, Any]] | None:
            """AD-1241: recheck selected members after every tool iteration.

            Discovery changes membership, never permission. Fresh authorization
            and successful assembly precede publication and pin release; an
            unchanged input reuses the last assembly's actual MCP survivors.
            Filtering withdraws admissions, never credits them as published.
            """
            nonlocal published_mcp_ids
            if workbench is None or not mcp_offer_armed or mcp_offer is None:
                return _republish_manifest_loads()
            try:
                current = workbench.dispatch_tool_ids(
                    agent_id, candidate_ids=mcp_offer.selected_ids
                )
                merged = list(dict.fromkeys([
                    *non_mcp_ids[:mcp_insert_at],
                    *current,
                    *non_mcp_ids[mcp_insert_at:],
                ]))
                if merged == tool_ids:
                    if not mcp_publication_stale[0] and (
                        manifest_offer is None or not manifest_offer.has_pending_loads()
                    ):
                        mcp_offer.acknowledge_published(published_mcp_ids)
                        return None
                refreshed, refreshed_mcp_ids = _build_tools(merged)
                mcp_offer.acknowledge_published(refreshed_mcp_ids)
                if manifest_offer is not None:
                    manifest_offer.commit_presentation()
                tool_ids[:] = merged
                published_mcp_ids = refreshed_mcp_ids
                mcp_publication_stale[0] = False
                return refreshed
            except Exception:
                logger.warning(
                    "AD-1241: could not refresh the bounded MCP offer for %s; "
                    "keeping the last assembled offer and discovery pins until "
                    "a successful refresh; invocation still checks current access",
                    agent_id[:12], exc_info=True,
                )
                # AD-1189: pending loads still re-offer, rebuilt from the last accepted ids.
                return _republish_manifest_loads()

        # AD-1065: the conversational chat path passes a lower iteration cap +
        # a faster tier than the task-path defaults (25 / deep). When both are
        # None (the AD-839/859 task callers) the AgenticLoop defaults are used,
        # so the task path is byte-identical.
        _loop_kwargs: dict[str, Any] = {}
        if max_iterations is not None:
            _loop_kwargs["max_iterations"] = max_iterations
        if tier is not None:
            _loop_kwargs["tier"] = tier
        # AD-1142: threaded the same way, so a caller that passes none of them
        # (every non-crew caller, and the crew path with the gate off) builds a
        # byte-identical kwarg dict — same keys, same order.
        if compactor is not None:
            _loop_kwargs["compactor"] = compactor
        if compaction_threshold is not None:
            _loop_kwargs["compaction_threshold"] = compaction_threshold
        if token_budget is not None:
            _loop_kwargs["token_budget"] = token_budget
        # AD-1208: the tier-1 step backstop, pass-through like token_budget.
        # Absent => never passed, so AgenticLoop counts every step (AD-545).
        if max_total_iterations is not None:
            _loop_kwargs["max_total_iterations"] = max_total_iterations
        # AD-1320: typed pass-through of the turn's shared threshold state.
        if budget_awareness_state is not None:
            _loop_kwargs["budget_awareness_state"] = budget_awareness_state
        # AD-1322: the economic organ's inner-loop hook; absent => never passed.
        if inner_loop_hook is not None:
            _loop_kwargs["inner_loop_hook"] = inner_loop_hook
        # AD-1324: armed only when every flag is strictly on AND the economic hook (the
        # stakes source) exists; otherwise the kwarg is never passed.
        tier_controller = self._build_tier_controller(
            runtime=runtime, registry=registry, agent_id=agent_id, tier=tier,
            inner_loop_hook=inner_loop_hook, extra_context=extra_context,
            work_item_id_provider=work_item_id_provider, thread_id=thread_id,
        )
        if tier_controller is not None:
            _loop_kwargs["tier_controller"] = tier_controller
        calibration_config = getattr(
            getattr(
                getattr(getattr(runtime, "config", None), "dm_agentic", None),
                "economic_judgment",
                None,
            ),
            "completion_calibration",
            None,
        )
        calibration_armed = completion_calibration_armed(calibration_config)
        if calibration_armed:
            def _observe_completion_spend(
                request: LLMRequest,
                response: LLMResponse,
                decision: Any,
                charged_total: int,
                charged_source: str,
            ) -> SpendPriceSnapshot:
                input_price = output_price = None
                currency = None
                try:
                    descriptor = getattr(runtime, "model_registry", None)
                    descriptor = (
                        descriptor.get(response.model)
                        if descriptor is not None else None
                    )
                    candidate_input = getattr(
                        descriptor, "cost_per_million_input_tokens", 0.0,
                    )
                    candidate_output = getattr(
                        descriptor, "cost_per_million_output_tokens", 0.0,
                    )
                    if candidate_input > 0 and candidate_output > 0:
                        input_price = float(candidate_input)
                        output_price = float(candidate_output)
                        currency = "USD"
                except Exception:
                    logger.warning(
                        "AD-1325: model price lookup failed for model=%r; the "
                        "completion spend keeps null price fields",
                        getattr(response, "model", ""),
                        exc_info=True,
                    )
                raw_prompt = (
                    response.prompt_tokens
                    if type(response.prompt_tokens) is int else None
                )
                raw_completion = (
                    response.completion_tokens
                    if type(response.completion_tokens) is int else None
                )
                raw_total = (
                    response.tokens_used
                    if type(response.tokens_used) is int else None
                )
                measured_breakdown = (
                    charged_source == "measured"
                    and raw_prompt is not None
                    and raw_prompt >= 0
                    and raw_completion is not None
                    and raw_completion >= 0
                    and raw_prompt + raw_completion == charged_total
                )
                return SpendPriceSnapshot(
                    request_id=request.id,
                    provider_request_id=response.request_id or None,
                    requested_tier=(
                        decision.requested
                        if decision is not None else request.tier
                    ),
                    effective_tier=(
                        decision.tier if decision is not None else request.tier
                    ),
                    tier_outcome=(
                        decision.outcome if decision is not None else None
                    ),
                    tier_evidence=(
                        decision.evidence if decision is not None else None
                    ),
                    model_reason=(
                        decision.reason if decision is not None else None
                    ),
                    model=response.model,
                    token_source=charged_source,
                    prompt_tokens=raw_prompt if measured_breakdown else 0,
                    completion_tokens=(
                        raw_completion if measured_breakdown else 0
                    ),
                    total_tokens=charged_total,
                    input_price_per_million=input_price,
                    output_price_per_million=output_price,
                    currency=currency,
                    price_effective_at=time.time(),
                    provider_reported_prompt_tokens=raw_prompt,
                    provider_reported_completion_tokens=raw_completion,
                    provider_reported_total_tokens=raw_total,
                )

            _loop_kwargs["spend_observer"] = _observe_completion_spend
        # BF-731: same additive shape. Absent => the kwarg is never passed to
        # AgenticLoop, which in turn never passes it to complete(), so the task
        # path and every test double keep the exact call they had before.
        if priority is not None:
            _loop_kwargs["priority"] = priority
        # BF-755: mid-turn discoveries enter fresh selection and assembly.
        # Only passed when the MCP offer itself was armed -- an unarmed vessel
        # never receives the kwarg, so its construction is byte-identical and
        # every test double pinning the old signature keeps working (the BF-678
        # class).
        # AD-1189: an armed manifest needs the same seam; both off => no kwarg.
        if (mcp_offer_armed and mcp_offer is not None) or manifest_offer is not None:
            _loop_kwargs["refresh_tools"] = _refresh_tools
        # BF-965: a withheld, loadable tool is named only inside load_tools, so the
        # loop's offer check admits it and the AD-1189 guard answers the call. Unarmed
        # => no kwarg, so a loop double pinning the unarmed keywords is unchanged.
        if manifest_offer is not None:
            _loop_kwargs["also_offered"] = manifest_offer.loadable_names
        # AD-1146: opt into the provider's real multi-turn message array
        # (assistant.tool_calls + role:"tool" results). Default-OFF — with the
        # flag off the loop builds the AD-545 flattened prompt verbatim. Read
        # defensively so synthetic/event-neutral runtimes without a config still
        # construct the loop.
        _agentic_loop_cfg = getattr(
            getattr(runtime, "config", None), "agentic_loop", None
        )
        # AD-1129: accepted compatibility extras are copied first; the run's
        # authoritative identity and explicit thread provenance always win.
        _context.update(
            {
                "agent_id": agent_id,
                "department": department,
                "rank": rank,
                "thread_id": thread_id,
                # BF-1015 S2 (#1904): oracle_query's cut notice names read_record only when this run's first offer
                # shows its definition (offered_names, filled by _build_tools above). A tool AD-1189 withheld cannot
                # run until load_tools loads it, and a later load does not set this key.
                RECORD_READER_OFFERED_KEY: "read_record" in offered_names,
            }
        )
        if owned_steps_turn_id is not None:
            if (
                type(owned_steps_turn_id) is not str
                or not owned_steps_turn_id
            ):
                raise owned_steps.OwnedStepsError(
                    "owned_steps_actual_context_invalid"
                )
            _context["owned_steps_turn_id"] = owned_steps_turn_id
            result_bounds = resolve_tool_result_bounds(_agentic_loop_cfg)

            def _render_owned_steps_complete(value: Any) -> str | None:
                plain = render_tool_output(value, max_chars=0)
                if not plain and type(value) is not str:
                    raise ValueError("owned_steps_presentation_render_failed")
                bounded = truncate_tool_output(
                    plain,
                    max_chars=result_bounds["tool_result_max_chars"],
                    head_chars=result_bounds["tool_result_head_chars"],
                    tail_chars=result_bounds["tool_result_tail_chars"],
                )
                return plain if bounded == plain else None

            _context["_tool_result_presentation"] = ToolResultPresentation(
                render_complete=_render_owned_steps_complete,
            )
            initial_presented = False

            async def _acknowledge_owned_presentation(
                request: LLMRequest,
                presentations: tuple[PresentedToolResult, ...],
            ) -> None:
                nonlocal initial_presented
                owner = getattr(runtime, "crew_orchestrator", None)
                service = getattr(runtime, "crew_session_service", None)

                async def resolve(
                    reference: owned_steps.OwnedStepsViewReference,
                ) -> tuple[
                    owned_steps.OwnedStepsActualContext,
                    owned_steps.OwnedStepsView,
                ]:
                    if (
                        owner is None
                        or service is None
                        or reference.actor_id != agent_id
                        or reference.thread_id != thread_id
                        or reference.turn_id != owned_steps_turn_id
                    ):
                        raise owned_steps.OwnedStepsError(
                            "owned_steps_view_scope_conflict",
                            parent_id=reference.parent_id,
                        )
                    actual_context = await owner.owned_steps_actual_context(
                        service.agent_principal(agent_id),
                        work_item_id=reference.parent_id,
                        turn_id=reference.turn_id,
                    )
                    view = await owner.resolve_owned_steps_view(
                        reference, actual_context,
                    )
                    return actual_context, view

                if owned_steps_initial_view is not None and not initial_presented:
                    reference = owned_steps.OwnedStepsViewReference.model_validate(
                        owned_steps_initial_view
                    )
                    actual_context, view = await resolve(reference)
                    block = (
                        "<owned_steps_view>\n"
                        + owned_steps.owned_json_bytes(
                            view.model_dump(mode="json")
                        ).decode("utf-8")
                        + "\n</owned_steps_view>"
                    )
                    texts = [request.prompt]
                    texts.extend(
                        message["content"]
                        for message in request.messages or ()
                        if type(message.get("content")) is str
                    )
                    if any(block in text for text in texts):
                        await owner.admit_owned_steps_presentation(
                            reference, actual_context,
                        )
                        initial_presented = True
                for presentation in presentations:
                    if presentation.tool_name != "read_owned_steps":
                        continue
                    for reference, rendered in tuple(pending_owned_views.values()):
                        if (
                            presentation.output != rendered
                            or reference in owned_view_references
                        ):
                            continue
                        actual_context, view = await resolve(reference)
                        expected = render_tool_output({
                            "reference": reference.model_dump(mode="json"),
                            "view": view.model_dump(mode="json"),
                        }, max_chars=0)
                        if rendered != expected:
                            raise owned_steps.OwnedStepsError(
                                "owned_steps_view_content_conflict",
                                parent_id=reference.parent_id,
                                view_id=reference.view_id,
                            )
                        await owner.admit_owned_steps_presentation(
                            reference, actual_context,
                        )
                        owned_view_references.append(reference)

            _loop_kwargs["on_model_request_presented"] = _acknowledge_owned_presentation
        elif owned_steps_initial_view is not None:
            raise owned_steps.OwnedStepsError("owned_steps_actual_context_invalid")
        loop = AgenticLoop(
            llm_client=crew_client(self._llm, agent_id),  # AD-1351: the runner's, not the client of who delegated
            tool_executor=executor,
            event_emit_fn=getattr(runtime, "emit_event", None),
            structured_tool_messages=bool(
                getattr(_agentic_loop_cfg, "structured_tool_messages", False)
            ),
            **resolve_tool_result_bounds(_agentic_loop_cfg),
            **resolve_parallel_tool_settings(_agentic_loop_cfg),
            **resolve_event_correlation_settings(_agentic_loop_cfg),
            **_loop_kwargs,
        )
        # AD-1337 S3 (#1560): the render seam masks with this run's executor's masker, assigned after construction for
        # the reason AD-1240 gives below (the AD-1152 golden pins the constructor keywords).
        from probos.security.secret_masking import secret_masker_of

        loop.secret_masker = secret_masker_of(executor)
        # AD-1240: the owner is assigned after construction (never as a constructor
        # keyword), so every loop double that pins the constructor keywords is
        # unaffected. The run context carries the SAME authorized registry view this
        # run's executor uses, only when a real owner was injected.
        # AD-1240 (F1): plan mode that offers no ``read_file`` has no recovery
        # reader, so the loop is left unarmed there (legacy delivery, as on main).
        if _delivery_armed:
            loop.workspace_results = resolve_workspace_results(runtime)
            _context.update(workspace_delivery_context(runtime, registry, agent_id))
        else:
            logger.info("AD-1240: plan mode offers no recovery reader; this run keeps legacy delivery")
        if mcp_offer_armed and mcp_offer is not None:
            _context[MCP_DISPATCH_OFFER_CONTEXT_KEY] = mcp_offer
        if manifest_offer is not None:
            _context[manifest_offer.context_key] = manifest_offer
        # AD-1162: supply the key AD-1158 reads. Without a producer, every agent
        # browser call created a fresh signed-out session while the Captain
        # watched a different one. Bound only when the Captain actually has a
        # live session; absent, the key is omitted and behaviour is AD-1158's.
        _captain_session = None
        if "browser" in tool_ids and _captain_row is not None:
            _captain_session = _captain_row.get("session_id")
        if _captain_session is not None:
            _context["browser_session_id"] = _captain_session
            logger.info(
                "AD-1162: binding agent %s to reserved browser session %s; "
                "calls without an explicit session_id retain this selection.",
                agent_id, _captain_session[:12],
            )
        elif browser_ids:
            # AD-1163: the ABSENCE is the diagnostic. Without this line the only
            # evidence is a missing INFO, which is invisible unless you already
            # suspect it. If the Captain says "the document I have open" and no
            # session is bound, the agent works on a page the Captain cannot see.
            logger.info(
                "AD-1162: agent %s was offered the browser with NO Captain "
                "session bound; calls without an explicit session_id reuse its "
                "own browser or create a fresh one rather than acting on the Captain's "
                "page. Expected when the Captain has not opened one; unexpected "
                "if they are watching a session right now.",
                agent_id,
            )
        # AD-1180: compose the shared disposition at the ONE choke point every
        # agentic path already flows through, instead of duplicating prose into
        # five call sites. Composed AFTER ``instructions`` for three reasons:
        # (1) the conversational path's AD-1177 hook appends it exactly this way
        # (``composed += _agentic_self_desc`` in ``_decide_via_llm``), so all
        # five paths now produce an identically shaped prompt; (2) the constant
        # is authored as a SUFFIX -- it opens with its own blank-line separator
        # and ends mid-thought with none, so a prefix placement would glue its
        # last sentence onto the agent's first line; (3) identity and standing
        # orders are the frame, and the operating disposition belongs closest to
        # the task.
        #
        # Default-OFF: with ``disposition_enabled`` False this is exactly
        # ``instructions or ""`` -- the pre-AD-1180 expression, unchanged, for
        # BOTH values of ``compose_disposition``.
        _system_prompt = instructions or ""
        if compose_disposition and getattr(
            agentic_tools_cfg, "disposition_enabled", False
        ):
            _system_prompt = f"{_system_prompt}{AGENTIC_DISPOSITION}"

        diagnostic_kwargs: dict[str, Any] = {}
        if recording_enabled and on_run_started is not None:
            diagnostic_kwargs["on_run_started"] = on_run_started

        # One resolver freezes the first answer for capture, trace and detection.
        _fault_tool_id_resolver = _tool_id_resolver(registry)
        fault_capture = None
        if fault_observer is not None:
            fault_capture = tool_fault_capture(
                registry, resolve_tool_id=_fault_tool_id_resolver,
            )
            diagnostic_kwargs["fault_capture"] = fault_capture

        if inner_loop_hook is not None:
            await self._open_economic_run(
                inner_loop_hook,
                runtime=runtime,
                registry=registry,
                extra_context=extra_context,
                failure_scope=failure_scope,
                work_item_id_provider=work_item_id_provider,
                agent_id=agent_id,
                tier=tier,
                token_budget=token_budget,
            )

        agentic_result = await loop.run(
            system_prompt=_system_prompt,
            user_message=task_text,
            tools=tools,
            context=_context,
            **diagnostic_kwargs,
        )

        tool_trace_ref = await self._persist_tool_trace(
            agentic_result, runtime, agent_id,
            resolve_tool_id=_fault_tool_id_resolver,
        )
        artifact_refs, ignored_artifact_entries = _extract_artifact_refs(
            observed_tool_results,
            thread_id=thread_id,
        )
        if ignored_artifact_entries:
            logger.warning(
                "AD-1125: dropped %d malformed, duplicate, cross-thread, or "
                "over-limit artifact evidence entries for agent %s in thread %s; "
                "continuing with %d validated refs",
                ignored_artifact_entries,
                agent_id,
                thread_id or "<none>",
                len(artifact_refs),
            )
        raw_total_tokens = getattr(agentic_result, "total_tokens", 0)
        total_tokens = (
            raw_total_tokens
            if type(raw_total_tokens) is int and raw_total_tokens >= 0
            else 0
        )
        if total_tokens != raw_total_tokens:
            logger.warning(
                "AD-1125: agentic result for agent %s carried an invalid token "
                "total; recording zero so downstream evidence remains bounded",
                agent_id,
            )
        raw_iterations = getattr(agentic_result, "iterations", 0)
        if type(raw_iterations) is int and raw_iterations >= 0:
            iterations = raw_iterations
        else:
            iterations = 0
            logger.warning(
                "AD-1190: agentic result for agent %s carried an invalid "
                "iteration count; recording zero, so if this run is a delegated "
                "child its tree budget charges the full iteration grant instead",
                agent_id,
            )
        # BF-680: the loop substitutes a client-side estimate when the provider
        # reports no usage. Surface that here, correlated to the agent and
        # thread. AD-1152 optionally preserves it beside the frozen execution
        # record; other callers still need the in-memory qualifier.
        token_source = getattr(
            agentic_result, "token_source", TOKEN_SOURCE_MEASURED
        )
        if (
            token_source != TOKEN_SOURCE_MEASURED
            and getattr(_agentic_loop_cfg, "event_correlation_enabled", False) is True
        ):
            logger.warning(
                "BF-680: token total %d for agent %s in thread %s is %s, not a "
                "provider measurement; returning the original-execution "
                "qualifier on the outcome for crew persistence, not for "
                "later verification totals or billing",
                total_tokens,
                agent_id,
                thread_id or "<none>",
                token_source,
            )
        elif token_source != TOKEN_SOURCE_MEASURED:
            logger.warning(
                "BF-680: token total %d for agent %s in thread %s is %s, not a "
                "provider measurement; downstream cost evidence records it as "
                "a bare int and cannot distinguish the two",
                total_tokens,
                agent_id,
                thread_id or "<none>",
                token_source,
            )

        _tier_parked: dict[str, str] = {}
        if tier_controller is not None and agentic_result.stopped_reason == "tier_floor_unavailable":
            _stop = getattr(agentic_result, "tier_stop", None)
            _stop_cause = getattr(_stop, "cause", None)
            _ask_id = await self._file_tier_floor_ask(
                runtime=runtime, agent_id=agent_id, thread_id=thread_id,
                controller=tier_controller, hook=inner_loop_hook, extra_context=extra_context,
                work_item_id_provider=work_item_id_provider, task_text=task_text, parked=_tier_parked,
                cause=_stop_cause,
            )
            _sink = getattr(tier_controller, "audit_sink", None)
            if _sink is not None:
                _ctx: dict[str, Any] = {
                    "step": getattr(_stop, "step", None) if _stop is not None else tier_controller.steps,
                    "floor": getattr(_stop, "floor", None) or tier_controller.last_floor,
                    "request_id": getattr(_stop, "request_id", None),
                    "error_kind": (getattr(_stop, "error_kind", "") if _stop is not None else agentic_result.error) or None,
                    "work_item_id": getattr(_stop, "work_item_id", None),
                    "requested_tier": getattr(_stop, "requested_tier", None),
                    "effective_tier": getattr(_stop, "effective_tier", None),
                }
                if _ask_id:
                    _sink.emit_terminal(
                        outcome="asked", cause=_stop_cause, ask_request_id=_ask_id,
                        parked=bool(_tier_parked.get("request_id")), **_ctx,
                    )
                else:
                    _sink.emit_terminal(outcome="refused", evidence="ask_not_filed", cause=_stop_cause, **_ctx)
            if _ask_id:
                agentic_result.final_text = (
                    f"{agentic_result.final_text or ''}\n\nI have asked the chain of command "
                    f"to make a model at that tier available (request {_ask_id[:8]})."
                )

        if tier_controller is not None:
            await tier_controller.drain_audit()

        final_text = agentic_result.final_text or ""
        if (
            owned_steps_turn_id is not None
            and not final_text
            and agentic_result.stopped_reason in ("error", "max_iterations", "token_budget")
        ):
            final_text = (
                "The owned-steps agentic turn stopped without a response "
                f"({agentic_result.stopped_reason}); no additional request was issued."
            )
        # AD-1189: refused calls to withheld tools never ran, so they are not defect evidence.
        _defect_outcome = _without_deferred_schema_refusals(agentic_result)
        outcome_fields: dict[str, Any] = dict(
            final_text=final_text,
            stopped_reason=agentic_result.stopped_reason,
            denied_tools=list(executor.denied_tools),
            tool_trace_ref=tool_trace_ref,
            total_tokens=total_tokens,
            artifact_refs=artifact_refs,
            token_source=token_source,
            parked_request_id=_tier_parked.get("request_id", ""),
            # AD-1248: correlated HERE because this is the only scope holding
            # the raw call/result pairs -- ``WorkItemAgenticOutcome`` is the
            # projection callers see, and the pairs do not survive it.
            tool_failures=correlate_tool_outcomes(
                _executed_outcome_pairs(agentic_result),
                root=_failure_scope,
                scope=_failure_scope,
                known_tools=offered_names,
                excluded_tools=executor.denied_tools,
            ),
            # AD-1257: same scope, same reason. BF-793 -- the detector's only
            # production caller was handed this projection, which carries
            # neither list, so it returned None on every DM turn no matter how
            # often a tool had failed. Pure data: ``run()`` serves five callers
            # and none of them is forced to act on this.
            tool_defect=detect_tool_defect(
                _defect_outcome, resolve_tool_id=_fault_tool_id_resolver,
            ),
            # AD-1269: says "the pairs were read here", which is the only thing
            # that distinguishes a verdict of None from a field nobody set.
            tool_defect_evaluated=True,
            # AD-1295 (#1087): the same scope, the same pairs, the third fact
            # they carry -- which tools ran and which of them succeeded. Without
            # this the DM write-claim guard cannot tell a turn that never tried
            # to save from a turn whose save failed, and abstains on both.
            tool_invocations=_project_tool_invocations(agentic_result),
            delegation_evidence=delegation_evidence.finish(
                status=delegation_status(agentic_result.stopped_reason),
                final_text=final_text,
                trace_ref=tool_trace_ref,
                trace_expected=bool(getattr(agentic_result, "tool_calls", None)),
                artifact_refs=artifact_refs,
                artifact_omissions=ignored_artifact_entries,
            ),
            iterations=iterations,
        )

        def _attach_completion_spends(
            outcome: WorkItemAgenticOutcome,
        ) -> WorkItemAgenticOutcome:
            if calibration_armed:
                outcome.completion_spends = tuple(
                    getattr(agentic_result, "completion_spends", ())
                )
            return outcome

        if fault_observer is None:
            if owned_view_references:
                return _attach_completion_spends(OwnedWorkItemAgenticOutcome(
                    **outcome_fields,
                    owned_steps_view_references=tuple(owned_view_references),
                ))
            return _attach_completion_spends(WorkItemAgenticOutcome(**outcome_fields))
        assert fault_turn is not None
        observation = await observe_completed_tool_run(
            fault_observer, outcome=_defect_outcome, turn=fault_turn,
            classify_error=classify_tool_fault_error, agent_id=agent_id,
            resolve_tool_id=_fault_tool_id_resolver,
            denied_tools=executor.denied_tools, thread_id=thread_id,
            attempted=fault_attempted, tool_trace_ref=tool_trace_ref,
            fault_capture=fault_capture,
        )
        return _attach_completion_spends(ObservedWorkItemAgenticOutcome(
            **outcome_fields, fault_observation=observation,
            owned_steps_view_references=tuple(owned_view_references),
        ))

    async def _persist_tool_trace(
        self,
        agentic_result: Any,
        runtime: Any,
        agent_id: str,
        *,
        resolve_tool_id: Callable[[str], str] | None = None,
    ) -> str | None:
        """Persist the loop's tool calls AND their outputs; return the SHA ref.

        AD-1151: the blob records each tool's output, not just that it was
        called, so the durable trace matches the Nooplex §3.3 Transparency
        guarantee that AD-1142 and AD-1148 both cited. The shape is
        unchanged for existing readers — still a bare JSON array, still carrying
        every ``ToolCallRequest`` key — so versioning is by key presence.

        BF-760: for a STRUCTURED tool result the recorded output is the BF-728
        context rendering rather than what the tool returned, because the
        rendering happens before the result reaches the loop. The entry carries
        ``source_chars`` so the loss is visible; retaining the value itself is
        AD-1240 (#1239).

        AD-1279: ``resolve_tool_id`` is the SAME object the detector is given,
        so the identity written onto an error entry and the identity the fault
        row is keyed on cannot disagree. It stays inside the existing
        ``except``: ``canonical_tool_id`` degrades to the observed name, so a
        raising resolver must still produce a full trace.

        Honest-degrade to ``None`` (log a warning) when the store is unwired or
        the write fails — the trace ref is provenance, not correctness, so a
        missing store must not fail the dispatch (AD-731 / log-and-degrade tier).
        The payload shaping sits inside the same ``try`` so a malformed result
        degrades identically rather than failing the dispatch.
        """
        strict = getattr(runtime, "effect_broker", None) is not None
        correlations: tuple[EffectCorrelation, ...] = ()
        strict_results: list[Any] = []
        privacy = StrictEffectPrivacyProjector()

        def strict_log(operation: str, reason_code: str, action: str) -> None:
            logger.warning(
                "Strict tool trace persistence degraded fields=%s; %s",
                privacy.project_failure_log(
                    operation=operation,
                    reason_code=reason_code,
                    correlations=correlations,
                ),
                action,
            )

        if strict:
            try:
                candidate_results = getattr(
                    agentic_result, "tool_results", []
                )
                if type(candidate_results) is not list:
                    raise TypeError("strict tool results must be a list")
                strict_results = candidate_results
                correlations = privacy.sanitize_diagnostic_correlations(
                    (
                        getattr(result, "effect_correlation", None)
                        for result in strict_results
                    ),
                    limit=len(strict_results),
                )
            except Exception:
                strict_log(
                    "tool_trace_shape",
                    "tool_trace_shape_invalid",
                    "tool_trace_ref will be None",
                )
                return None
        try:
            store = getattr(runtime, "attachment_store", None)
        except Exception:
            if strict:
                strict_log(
                    "tool_trace_access",
                    "attachment_store_unavailable",
                    "tool_trace_ref will be None",
                )
            else:
                logger.warning(
                    "AD-859a: attachment_store accessor raised while persisting the "
                    "tool trace for agent %s; tool_trace_ref will be None",
                    agent_id, exc_info=True,
                )
            return None
        if store is None:
            return None
        try:
            # Function-local, matching the AgenticLoop import at the top of
            # ``run``. There is no module cycle to work around here, but the
            # locality is load-bearing anyway: tests monkeypatch names on
            # ``swe_harness.agentic_loop`` itself, which only takes effect when
            # this module resolves them at call time.
            from probos.cognitive.swe_harness.agentic_loop import (
                build_tool_trace_payload,
                resolve_tool_trace_bounds,
            )

            bounds = resolve_tool_trace_bounds(
                getattr(getattr(runtime, "config", None), "agentic_loop", None)
            )
            if strict:
                effect_correlations: dict[
                    str | tuple[str, int], EffectCorrelation
                ] = {}
                result_occurrences: dict[str, int] = {}
                for result in strict_results:
                    provider_id = getattr(result, "id", None)
                    if type(provider_id) is not str:
                        continue
                    occurrence = result_occurrences.get(provider_id, 0)
                    result_occurrences[provider_id] = occurrence + 1
                    correlation = privacy.sanitize_diagnostic_correlation(
                        getattr(result, "effect_correlation", None)
                    )
                    if correlation is not None:
                        effect_correlations[(provider_id, occurrence)] = correlation
            else:
                effect_correlations = {
                    result.id: result.effect_correlation
                    for result in getattr(agentic_result, "tool_results", [])
                    if isinstance(
                        getattr(result, "effect_correlation", None),
                        EffectCorrelation,
                    )
                }
            _entries, blob = build_tool_trace_payload(
                getattr(agentic_result, "tool_calls", []),
                getattr(agentic_result, "tool_results", []),
                resolve_tool_id=resolve_tool_id,
                effect_correlations=effect_correlations,
                privacy_profile=(
                    "strict" if strict else "ordinary"
                ),
                **bounds,
            )
            blob_max_bytes = bounds["blob_max_bytes"]
            if blob_max_bytes and len(blob) > blob_max_bytes:
                # AD-1151 / DD-5: every output has already been elided and the
                # call records alone still exceed the cap. Persist them anyway —
                # dropping request records to save bytes would regress the
                # guarantee this trace exists to provide.
                if strict:
                    strict_log(
                        "tool_trace_size",
                        "tool_trace_over_cap",
                        "persisting bounded call records",
                    )
                else:
                    logger.warning(
                        "AD-1151: tool trace for agent %s is %d bytes after eliding "
                        "every output, over the %d-byte cap; persisting the call "
                        "records anyway so the provenance record is not lost",
                        agent_id, len(blob), blob_max_bytes,
                    )
            content_hash = hashlib.sha256(blob).hexdigest()
            await store.write(
                content_hash=content_hash,
                blob=blob,
                mime="application/json",
                origin="crew_trace",
            )
            return content_hash
        except Exception:
            if strict:
                strict_log(
                    "tool_trace_write",
                    "tool_trace_write_failed",
                    "tool_trace_ref will be None",
                )
            else:
                logger.warning(
                    "AD-859a: failed to persist the tool trace for agent %s; "
                    "tool_trace_ref will be None",
                    agent_id, exc_info=True,
                )
            return None
