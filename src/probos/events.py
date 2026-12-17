"""Typed event system (AD-527).

Provides a formal registry of all ProbOS event types and typed dataclasses
for high-traffic event domains.  Backward-compatible — existing dict consumers
still work via the ``str, Enum`` identity (``EventType.X == "x"`` is True).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any

from probos.event_persistence import assert_complete as _assert_persistence_complete
from probos.event_registry.channels_memory import ChannelMemoryNames
from probos.event_registry.cognition_training import CognitionTrainingNames
from probos.event_registry.collective import CollectiveNames
from probos.event_registry.crew import CrewNames
from probos.event_registry.perception_security import PerceptionSecurityNames
from probos.event_registry.pipelines import PipelineNames
from probos.event_registry.tool_use import ToolUseNames


# ---------------------------------------------------------------------------
# Event type registry
# ---------------------------------------------------------------------------

#: AD-1433 (#1991): the member declarations, in registry order. Each class holds one
#: contiguous run of the class body this module had before AD-1433, so the order of
#: ``EventType.__members__`` is the order it had then.
_DECLARATIONS: tuple[type, ...] = (
    PipelineNames,
    CrewNames,
    CollectiveNames,
    ToolUseNames,
    PerceptionSecurityNames,
    ChannelMemoryNames,
    CognitionTrainingNames,
)


def _member_pairs(declarations: tuple[type, ...]) -> list[tuple[str, str]]:
    """The (name, value) pairs of ``declarations``, class by class, in definition order.

    Names that begin with an underscore are skipped. Any other attribute must be an
    upper-case name bound to a ``str``; anything else raises ``TypeError`` when this
    module imports, so a helper placed in a declaration class does not become a member.
    """
    pairs: list[tuple[str, str]] = []
    for declaration in declarations:
        for name, value in vars(declaration).items():
            if name.startswith("_"):
                continue
            if not (name.isupper() and isinstance(value, str)):
                raise TypeError(
                    f"AD-1433: {declaration.__qualname__}.{name} is not an event member "
                    "declaration (an upper-case name bound to a str)"
                )
            pairs.append((name, value))
    return pairs


# The functional API with ``type=str`` gives the bases ``(str, Enum)``, as the class
# statement did; ``module`` and ``qualname`` keep members and the class picklable by name.
EventType = Enum(
    "EventType",
    _member_pairs(_DECLARATIONS),
    module=__name__,
    qualname="EventType",
    type=str,
)
EventType.__doc__ = """Registry of all ProbOS event types.

    Grouped by domain.  The string value matches the existing event type
    strings for backward compatibility with HXI WebSocket consumers.
    The members are declared in ``probos.event_registry`` (AD-1433).
    """


# AD-1195: the import fails while a member is neither declared nor grandfathered.
_assert_persistence_complete(EventType.__members__)


# ---------------------------------------------------------------------------
# Base event
# ---------------------------------------------------------------------------

@dataclass
class BaseEvent:
    """Base class for all typed events.

    Subclasses define domain-specific fields.  Serializes to the same
    ``{"type": str, "data": dict, "timestamp": float}`` format the HXI
    WebSocket expects.
    """

    event_type: EventType
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to the wire format HXI expects."""
        data = {k: v for k, v in asdict(self).items()
                if k not in ("event_type", "timestamp")}
        return {
            "type": self.event_type.value,
            "data": data,
            "timestamp": self.timestamp,
        }


# ---------------------------------------------------------------------------
# Priority A: Build pipeline events
# ---------------------------------------------------------------------------

@dataclass
class BuildStartedEvent(BaseEvent):
    """Build pipeline started."""
    event_type: EventType = field(default=EventType.BUILD_STARTED, init=False)
    build_id: str = ""
    title: str = ""
    message: str = ""


@dataclass
class BuildProgressEvent(BaseEvent):
    """Build pipeline progress update."""
    event_type: EventType = field(default=EventType.BUILD_PROGRESS, init=False)
    build_id: str = ""
    step: str = ""
    step_label: str = ""
    current: int = 0
    total: int = 0
    message: str = ""


@dataclass
class BuildGeneratedEvent(BaseEvent):
    """Build code generation completed — ready for review."""
    event_type: EventType = field(default=EventType.BUILD_GENERATED, init=False)
    build_id: str = ""
    title: str = ""
    description: str = ""
    ad_number: str = ""
    file_changes: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class BuildResolvedEvent(BaseEvent):
    """Build resolved (abort, commit_override, etc.)."""
    event_type: EventType = field(default=EventType.BUILD_RESOLVED, init=False)
    build_id: str = ""
    resolution: str = ""
    message: str = ""
    commit: str = ""


@dataclass
class BuildSuccessEvent(BaseEvent):
    """Build completed successfully."""
    event_type: EventType = field(default=EventType.BUILD_SUCCESS, init=False)
    build_id: str = ""
    branch: str = ""
    commit: str = ""
    files_written: int = 0
    tests_passed: bool = False


@dataclass
class BuildFailureEvent(BaseEvent):
    """Build failed."""
    event_type: EventType = field(default=EventType.BUILD_FAILURE, init=False)
    build_id: str = ""
    message: str = ""
    error: str = ""
    report: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Priority A: Self-modification events
# ---------------------------------------------------------------------------

@dataclass
class SelfModStartedEvent(BaseEvent):
    """Self-modification pipeline started."""
    event_type: EventType = field(default=EventType.SELF_MOD_STARTED, init=False)
    intent: str = ""
    description: str = ""
    message: str = ""


@dataclass
class SelfModImportApprovedEvent(BaseEvent):
    """Self-mod imports approved."""
    event_type: EventType = field(default=EventType.SELF_MOD_IMPORT_APPROVED, init=False)
    intent: str = ""
    imports: list[str] = field(default_factory=list)
    message: str = ""


@dataclass
class SelfModProgressEvent(BaseEvent):
    """Self-modification progress update."""
    event_type: EventType = field(default=EventType.SELF_MOD_PROGRESS, init=False)
    intent: str = ""
    step: str = ""
    step_label: str = ""
    current: int = 0
    total: int = 0
    message: str = ""


@dataclass
class SelfModSuccessEvent(BaseEvent):
    """Self-modification succeeded."""
    event_type: EventType = field(default=EventType.SELF_MOD_SUCCESS, init=False)
    intent: str = ""
    agent_type: str = ""
    agent_id: str = ""
    message: str = ""
    warnings: list[str] = field(default_factory=list)


@dataclass
class SelfModRetryCompleteEvent(BaseEvent):
    """Self-mod retry completed (success or failure)."""
    event_type: EventType = field(default=EventType.SELF_MOD_RETRY_COMPLETE, init=False)
    intent: str = ""
    response: str = ""
    message: str = ""


@dataclass
class SelfModFailureEvent(BaseEvent):
    """Self-modification failed."""
    event_type: EventType = field(default=EventType.SELF_MOD_FAILURE, init=False)
    intent: str = ""
    message: str = ""
    error: str = ""


# ---------------------------------------------------------------------------
# Priority A: Trust & routing events
# ---------------------------------------------------------------------------

@dataclass
class TrustUpdateEvent(BaseEvent):
    """Trust score change."""
    event_type: EventType = field(default=EventType.TRUST_UPDATE, init=False)
    agent_id: str = ""
    new_score: float = 0.0
    success: bool = False


@dataclass
class TrustCascadeEvent(BaseEvent):
    """Emitted when the trust cascade circuit breaker trips (AD-558)."""
    event_type: EventType = field(default=EventType.TRUST_CASCADE_WARNING, init=False)
    anomalous_agents: list[str] = field(default_factory=list)
    departments_affected: list[str] = field(default_factory=list)
    global_dampening_factor: float = 0.5
    cooldown_seconds: float = 600.0


@dataclass
class EmergenceMetricsEvent(BaseEvent):
    """Emitted after emergence metrics computation during dream Step 9 (AD-557)."""
    event_type: EventType = field(default=EventType.EMERGENCE_METRICS_UPDATED, init=False)
    emergence_capacity: float = 0.0
    coordination_balance: float = 0.0
    threads_analyzed: int = 0
    pairs_analyzed: int = 0
    significant_pairs: int = 0
    groupthink_risk: bool = False
    fragmentation_risk: bool = False


@dataclass
class HebbianUpdateEvent(BaseEvent):
    """Hebbian routing weight update."""
    event_type: EventType = field(default=EventType.HEBBIAN_UPDATE, init=False)
    source: str = ""
    target: str = ""
    weight: float = 0.0
    rel_type: str = ""


@dataclass
class ConsensusEvent(BaseEvent):
    """Consensus round completed."""
    event_type: EventType = field(default=EventType.CONSENSUS, init=False)
    intent: str = ""
    outcome: str = ""
    approval_ratio: float = 0.0
    votes: int = 0
    shapley: dict[str, float] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Priority B: Design pipeline events
# ---------------------------------------------------------------------------

@dataclass
class DesignStartedEvent(BaseEvent):
    """Design pipeline started."""
    event_type: EventType = field(default=EventType.DESIGN_STARTED, init=False)
    design_id: str = ""
    feature: str = ""
    message: str = ""


@dataclass
class DesignProgressEvent(BaseEvent):
    """Design pipeline progress update."""
    event_type: EventType = field(default=EventType.DESIGN_PROGRESS, init=False)
    design_id: str = ""
    step: str = ""
    step_label: str = ""
    current: int = 0
    total: int = 0


@dataclass
class DesignGeneratedEvent(BaseEvent):
    """Design generation completed."""
    event_type: EventType = field(default=EventType.DESIGN_GENERATED, init=False)
    design_id: str = ""
    title: str = ""
    summary: str = ""
    rationale: str = ""
    roadmap_ref: str = ""


@dataclass
class DesignFailureEvent(BaseEvent):
    """Design pipeline failed."""
    event_type: EventType = field(default=EventType.DESIGN_FAILURE, init=False)
    design_id: str = ""
    message: str = ""
    error: str = ""


# ---------------------------------------------------------------------------
# Priority B: Ward Room events
# ---------------------------------------------------------------------------

@dataclass
class WardRoomThreadCreatedEvent(BaseEvent):
    """Ward Room thread created."""
    event_type: EventType = field(default=EventType.WARD_ROOM_THREAD_CREATED, init=False)
    thread_id: str = ""
    channel_id: str = ""
    author_id: str = ""
    title: str = ""
    author_callsign: str = ""
    thread_mode: str = ""
    mentions: list[str] = field(default_factory=list)


@dataclass
class WardRoomThreadUpdatedEvent(BaseEvent):
    """Ward Room thread updated."""
    event_type: EventType = field(default=EventType.WARD_ROOM_THREAD_UPDATED, init=False)
    thread_id: str = ""
    updates: dict[str, Any] = field(default_factory=dict)


@dataclass
class WardRoomPostCreatedEvent(BaseEvent):
    """Ward Room post created."""
    event_type: EventType = field(default=EventType.WARD_ROOM_POST_CREATED, init=False)
    post_id: str = ""
    thread_id: str = ""
    author_id: str = ""
    parent_id: str = ""
    author_callsign: str = ""
    mentions: list[str] = field(default_factory=list)


@dataclass
class WardRoomEndorsementEvent(BaseEvent):
    """Ward Room endorsement vote."""
    event_type: EventType = field(default=EventType.WARD_ROOM_ENDORSEMENT, init=False)
    target_id: str = ""
    target_type: str = ""
    voter_id: str = ""
    direction: str = ""
    net_score: int = 0


# ---------------------------------------------------------------------------
# Priority B: Counselor / Cognitive Health events (AD-503)
# ---------------------------------------------------------------------------

@dataclass
class CircuitBreakerTripEvent(BaseEvent):
    """Emitted when a cognitive circuit breaker trips for an agent."""
    event_type: EventType = field(default=EventType.CIRCUIT_BREAKER_TRIP, init=False)
    agent_id: str = ""
    agent_callsign: str = ""
    trip_count: int = 0
    cooldown_seconds: float = 0.0


@dataclass
class DreamCompleteEvent(BaseEvent):
    """Emitted when a dream cycle (full or micro) completes."""
    event_type: EventType = field(default=EventType.DREAM_COMPLETE, init=False)
    dream_type: str = ""  # "full" or "micro"
    duration_ms: float = 0.0
    episodes_replayed: int = 0


@dataclass
class CounselorAssessmentEvent(BaseEvent):
    """Emitted when the Counselor completes an agent assessment."""
    event_type: EventType = field(default=EventType.COUNSELOR_ASSESSMENT, init=False)
    agent_id: str = ""
    wellness_score: float = 0.0
    alert_level: str = "green"
    fit_for_duty: bool = True
    concerns_count: int = 0


@dataclass
class SelfMonitoringConcernEvent(BaseEvent):
    """Emitted when an agent enters the amber zone (pre-trip warning)."""
    event_type: EventType = field(default=EventType.SELF_MONITORING_CONCERN, init=False)
    agent_id: str = ""
    agent_callsign: str = ""
    zone: str = "amber"  # Current zone
    similarity_ratio: float = 0.0
    velocity_ratio: float = 0.0


@dataclass
class ZoneRecoveryEvent(BaseEvent):
    """Emitted when an agent's cognitive zone improves (e.g., amber -> green)."""
    event_type: EventType = field(default=EventType.ZONE_RECOVERY, init=False)
    agent_id: str = ""
    agent_callsign: str = ""
    old_zone: str = ""
    new_zone: str = ""


@dataclass
class PeerRepetitionDetectedEvent(BaseEvent):
    """Emitted when a Ward Room post is similar to another agent's recent post."""
    event_type: EventType = field(default=EventType.PEER_REPETITION_DETECTED, init=False)
    channel_id: str = ""
    author_id: str = ""
    author_callsign: str = ""
    match_count: int = 0
    top_similarity: float = 0.0
    post_type: str = ""  # "thread" or "reply"


@dataclass
class LlmHealthChangedEvent(BaseEvent):
    """AD-576: Emitted on LLM backend status transitions."""
    event_type: EventType = field(default=EventType.LLM_HEALTH_CHANGED, init=False)
    old_status: str = ""       # "operational", "degraded", "offline", "recovering"
    new_status: str = ""       # "operational", "degraded", "offline", "recovering"
    consecutive_failures: int = 0
    consecutive_successes: int = 0  # BF-240: Dwell count at transition time
    downtime_seconds: float = 0.0  # Time since first failure (0 on recovery)


@dataclass
class KnowledgeTierLoadedEvent(BaseEvent):
    """AD-585: Emitted after a successful tiered knowledge load."""
    event_type: EventType = field(default=EventType.KNOWLEDGE_TIER_LOADED, init=False)
    tier: str = ""           # "ambient", "contextual", "on_demand"
    snippet_count: int = 0
    intent_type: str = ""    # Contextual tier only
    query: str = ""          # On-demand tier only


@dataclass
class SensoriumBudgetExceededEvent(BaseEvent):
    """AD-666/AD-1122: Merged chain sensorium exceeded its character threshold."""
    event_type: EventType = field(default=EventType.SENSORIUM_BUDGET_EXCEEDED, init=False)
    agent_id: str = ""
    callsign: str = ""
    total_chars: int = 0
    threshold: int = 0
    cognitive_state_chars: int = 0
    situation_chars: int = 0
    estimated_tokens: int = 0
    character_threshold: int = 0
    reason: str = ""
    suppressed_count: int = 0
    peak_chars: int = 0
    top_contributors: list[dict[str, str | int | None]] = field(default_factory=list)


@dataclass
class AgentCapacityApproachingEvent(BaseEvent):
    """AD-672: Agent nearing concurrency ceiling."""
    event_type: EventType = field(default=EventType.AGENT_CAPACITY_APPROACHING, init=False)
    agent_id: str = ""
    active_count: int = 0
    max_concurrent: int = 0
    queue_depth: int = 0


@dataclass
class NotebookSelfRepetitionEvent(BaseEvent):
    """AD-552: Emitted when an agent writes about the same topic repeatedly."""
    event_type: EventType = field(default=EventType.NOTEBOOK_SELF_REPETITION, init=False)
    agent_id: str = ""
    agent_callsign: str = ""
    topic_slug: str = ""
    revision: int = 0
    hours_active: float = 0.0
    novelty: float = 0.0
    suppressed: bool = False  # True if write was suppressed


@dataclass
class ConvergenceDetectedEvent(BaseEvent):
    """AD-554: Emitted when cross-agent convergence is detected.

    #1523 F-457: ``agents`` holds callsigns. Both producers take each member's notebook directory name,
    ``notebooks/<callsign>/``: dream Step 7g (AD-551, ``cognitive/dreaming.py``) and the real-time check (AD-554,
    ``RecordsStore.check_cross_agent_convergence``). One writer names its directory by agent id instead (the avatar
    telemetry notes, ``avatars/records_writer.py``), so a consumer that needs an agent id resolves each value as a
    callsign or an id, as ``CounselorAgent._resolve_agent_id_from_callsign`` does.
    """
    event_type: EventType = field(default=EventType.CONVERGENCE_DETECTED, init=False)
    agents: list[str] = field(default_factory=list)  # callsigns (#1523 F-457; see the docstring)
    departments: list[str] = field(default_factory=list)
    topic: str = ""
    coherence: float = 0.0
    source: str = ""  # "realtime" or "dream_consolidation"
    report_path: str = ""


@dataclass
class WrongConvergenceDetectedEvent(BaseEvent):
    """AD-583: Convergence with insufficient independent evidence.

    #1523 F-457: ``agents`` holds callsigns, as ``ConvergenceDetectedEvent.agents`` does, from the same two producers.
    """
    event_type: EventType = field(default=EventType.WRONG_CONVERGENCE_DETECTED, init=False)
    agents: list[str] = field(default_factory=list)  # callsigns (#1523 F-457)
    departments: list[str] = field(default_factory=list)
    topic: str = ""
    coherence: float = 0.0
    independence_score: float = 0.0
    source: str = ""  # "realtime" or "dream_consolidation"


@dataclass
class WardRoomEchoDetectedEvent:
    """AD-583g: Echo amplification chain detected in Ward Room thread."""
    thread_id: str = ""
    channel_id: str = ""
    source_callsign: str = ""
    chain_length: int = 0
    independence_score: float = 1.0
    affected_callsigns: list[str] = field(default_factory=list)
    source: str = "ward_room_echo"

    def to_dict(self) -> dict[str, Any]:
        return {
            "thread_id": self.thread_id,
            "channel_id": self.channel_id,
            "source_callsign": self.source_callsign,
            "chain_length": self.chain_length,
            "independence_score": self.independence_score,
            "affected_callsigns": self.affected_callsigns,
            "source": self.source,
        }


@dataclass
class ObservableStateMismatchEvent:
    """AD-583f: Agent claims contradicted by observable system state."""
    thread_id: str = ""
    claims_checked: int = 0
    claims_failed: int = 0
    ground_truth_summary: str = ""
    agents_involved: list[str] = field(default_factory=list)
    source: str = "observable_state"

    def to_dict(self) -> dict[str, Any]:
        return {
            "thread_id": self.thread_id,
            "claims_checked": self.claims_checked,
            "claims_failed": self.claims_failed,
            "ground_truth_summary": self.ground_truth_summary,
            "agents_involved": self.agents_involved,
            "source": self.source,
        }


@dataclass
class DivergenceDetectedEvent(BaseEvent):
    """AD-554: Emitted when cross-agent divergence is detected."""
    event_type: EventType = field(default=EventType.DIVERGENCE_DETECTED, init=False)
    agents: list[str] = field(default_factory=list)
    departments: list[str] = field(default_factory=list)
    topic: str = ""
    similarity: float = 0.0


@dataclass
class TaskExecutionCompleteEvent(BaseEvent):
    """Emitted after a cognitive agent completes a task via LLM path (AD-532e)."""
    event_type: EventType = field(default=EventType.TASK_EXECUTION_COMPLETE, init=False)
    agent_id: str = ""
    agent_type: str = ""
    intent_type: str = ""
    success: bool = False
    used_procedure: bool = False  # True if procedural replay was used (no reactive needed)


@dataclass
class ProcedureFallbackLearningEvent(BaseEvent):
    """Emitted when a procedure was relevant but skipped/failed, and the LLM succeeded (AD-534b)."""
    event_type: EventType = field(default=EventType.PROCEDURE_FALLBACK_LEARNING, init=False)
    agent_id: str = ""
    intent_type: str = ""
    fallback_type: str = ""        # "execution_failure" | "quality_gate" | "score_threshold" | "negative_veto" | "format_exception"
    procedure_id: str = ""
    procedure_name: str = ""
    near_miss_score: float = 0.0   # Cosine similarity score (0 for execution failures)
    rejection_reason: str = ""     # Human-readable reason for rejection/failure
    llm_response: str = ""         # What the LLM did (truncated to MAX_FALLBACK_RESPONSE_CHARS)
    timestamp: float = 0.0


@dataclass
class CascadeConfabulationEvent(BaseEvent):
    """AD-567f: Emitted when cascade confabulation risk is detected."""
    event_type: EventType = field(default=EventType.CASCADE_CONFABULATION_DETECTED, init=False)
    risk_level: str = ""                    # "low", "medium", "high"
    source_agent: str = ""                  # Earliest poster (callsign)
    affected_agents: list[str] = field(default_factory=list)
    affected_departments: list[str] = field(default_factory=list)
    propagation_count: int = 0
    anchor_independence_score: float = 0.0
    channel_id: str = ""
    detail: str = ""


@dataclass
class CorroborationVerifiedEvent(BaseEvent):
    """AD-567f: Emitted when a claim is independently corroborated."""
    event_type: EventType = field(default=EventType.CORROBORATION_VERIFIED, init=False)
    requesting_agent: str = ""              # Callsign of verifying agent
    claim_preview: str = ""                 # First 100 chars of the claim
    corroborating_agents: list[str] = field(default_factory=list)
    corroboration_score: float = 0.0
    anchor_independence_score: float = 0.0


@dataclass
class CorroborationProvenanceValidatedEvent(BaseEvent):
    """AD-665: Emitted when provenance validation detects shared ancestry."""
    event_type: EventType = field(default=EventType.CORROBORATION_PROVENANCE_VALIDATED, init=False)
    requesting_agent: str = ""
    shared_ancestry_pairs: int = 0
    discounted_pairs: int = 0
    total_pairs_checked: int = 0


@dataclass
class SubTaskChainCompletedEvent(BaseEvent):
    """AD-632a: Emitted when a sub-task chain finishes execution."""
    event_type: EventType = field(
        default=EventType.SUB_TASK_CHAIN_COMPLETED, init=False
    )
    agent_id: str = ""
    agent_type: str = ""
    intent: str = ""
    chain_steps: int = 0
    total_tokens: int = 0
    total_duration_ms: float = 0.0
    success: bool = True
    fallback_used: bool = False
    source: str = ""          # What triggered the chain


@dataclass
class ConsultationRequestedEvent(BaseEvent):
    """AD-594: Consultation request submitted."""

    event_type: EventType = field(
        default=EventType.CONSULTATION_REQUESTED, init=False
    )
    request_id: str = ""
    requester_id: str = ""
    requester_callsign: str = ""
    target_agent_id: str = ""
    topic: str = ""
    urgency: str = ""


@dataclass
class ConsultationCompletedEvent(BaseEvent):
    """AD-594: Consultation completed successfully."""

    event_type: EventType = field(
        default=EventType.CONSULTATION_COMPLETED, init=False
    )
    request_id: str = ""
    requester_id: str = ""
    responder_id: str = ""
    responder_callsign: str = ""
    topic: str = ""
    confidence: float = 0.0
    duration_seconds: float = 0.0


@dataclass
class ConsultationTimeoutEvent(BaseEvent):
    """AD-594: Consultation timed out."""

    event_type: EventType = field(
        default=EventType.CONSULTATION_TIMEOUT, init=False
    )
    request_id: str = ""
    requester_id: str = ""
    target_agent_id: str = ""
    topic: str = ""
    timeout_seconds: float = 0.0


@dataclass
class ConsultationFailedEvent(BaseEvent):
    """AD-594: Consultation handler failed."""

    event_type: EventType = field(
        default=EventType.CONSULTATION_FAILED, init=False
    )
    request_id: str = ""
    requester_id: str = ""
    target_agent_id: str = ""
    topic: str = ""
    error: str = ""


# ---------------------------------------------------------------------------
# OS-activity sensor (AD-1054)
# ---------------------------------------------------------------------------

@dataclass
class OSActivityEvent(BaseEvent):
    """AD-1054: a desktop OS foreground-window activity sample (pure sensor).

    Active-window METADATA ONLY -- app name + window title + optional app
    executable path / browser url. NO keystrokes, screen content, or clipboard.
    ``ts`` is the client (watcher) capture time; ``BaseEvent.timestamp`` is the
    server emit time. Emitted in-process; not persisted/exported by this AD.
    """

    event_type: EventType = field(default=EventType.OS_ACTIVITY, init=False)
    active_app: str = ""
    window_title: str = ""
    app_path: str = ""
    url: str = ""
    ts: float = 0.0
