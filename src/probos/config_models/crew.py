"""Crew, governance and holodeck configuration models (AD-1270e2).

Batch 7 of the ``config.py`` extraction. Every model here is self-contained:
it references no other config model and no module-level helper in
``config.py``. Import these from ``probos.config``, which re-exports them.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from datetime import datetime
from typing import Literal, get_args

from pydantic import BaseModel, Field, field_validator


class BootCampConfig(BaseModel):
    """AD-638: Cold-start boot camp configuration."""

    # AD-1270 (#1324) slice 4c (4b register R12): each description is the field's generated reference row.
    enabled: bool = Field(
        default=True,
        description=(
            "AD-638: build the boot-camp coordinator (it also needs the Ward Room, trust and episodic "
            "memory) and enrol a new crew at finalization. False: no coordinator and no enrolment."
        ),
    )
    min_episodes: int = Field(default=5, description="Graduation: the agent's episode count must reach this.")
    min_ward_room_posts: int = Field(
        default=3, description="Graduation: Ward Room posts counted while the agent is enrolled.",
    )
    min_dm_conversations: int = Field(
        default=1,
        description=(
            "Graduation: DMs sent to crew while enrolled. A DM to the Captain or an unsent DM "
            "does not count."
        ),
    )
    min_trust_score: float = Field(
        default=0.55,
        description="Activation skips an agent whose trust is at or above this; graduation needs at least this.",
    )
    min_time_minutes: int = Field(
        default=60, description="Graduation: minutes enrolled, on the coordinator's clock.",
    )
    timeout_minutes: int = Field(
        default=120,
        description=(
            "Minutes after activation at which enrolment ends: every agent still enrolled is marked "
            "graduated and one BOOT_CAMP_TIMEOUT is emitted. Nothing is deleted. Enforced by the "
            "coordinator's reads, with no task."
        ),
    )
    # AD-1270 (#1324): nudge_cooldown_seconds was removed with phases 2 and 3; a config that sets it loads.
    relax_quality_gates: bool = Field(
        default=False,
        description=(
            "AD-1270 (#1324): while on, AD-638 auto-approves Evaluate and Reflect for enrolled crew "
            "until they graduate or time out. On weakens the anti-confabulation gate: the Captain's "
            "switch. Off (the default), enrolment relaxes nothing."
        ),
    )


class ShipStateSnapshotConfig(BaseModel):
    """AD-683: Ship State Snapshot for Cold-Start Onboarding."""

    enabled: bool = True


class TieredTrustConfig(BaseModel):
    """AD-640: Role-based trust initialization tiers."""

    enabled: bool = True

    # Bridge tier (Captain, First Officer, Counselor)
    bridge_alpha: float = 4.5
    bridge_beta: float = 1.0

    # Department Chief tier
    chief_alpha: float = 3.0
    chief_beta: float = 1.0

    # Crew tier uses existing consensus priors — no separate config needed.

    # Callsigns in each tier.
    bridge_pools: list[str] = ["counselor", "yeoman"]
    bridge_callsigns: list[str] = ["Meridian", "Yeo"]
    chief_callsigns: list[str] = ["Bones", "LaForge", "Number One", "Worf", "O'Brien"]


class OrdersConfig(BaseModel):
    """Chain-of-command order configuration (AD-440)."""

    enabled: bool = True
    max_active_per_post: int = Field(default=8, ge=1, le=64)
    default_ttl_seconds: float = Field(default=3600.0, ge=60.0, le=86400.0)


class ReadyRoomConfig(BaseModel):
    """Captain's Ready Room configuration (AD-475)."""

    enabled: bool = True
    idea_store_filename: str = "ready_room/ideas.json"
    wardroom_channel_id: str = "ready_room"


class DepartmentCognitiveProfile(BaseModel):
    """AD-656: per-department cognitive profile overlay.

    Modulates retrieval depth, similarity threshold, and context budget
    for the cognitive chain on a per-department basis.
    """

    recall_depth: int = Field(default=5, ge=1, le=20)
    recall_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    context_token_budget: int = Field(default=4000, ge=500)


class EPSDepartmentConfig(BaseModel):
    """One department's EPS allocation entry (AD-469)."""

    name: str
    percent: float = Field(default=0.0, ge=0.0, le=1.0)
    priority: int = Field(default=5, ge=1, le=10)


class WardRoomHebbianConfig(BaseModel):
    """AD-641b: Ward Room Hebbian Router configuration."""

    enabled: bool = True
    learning_rate: float = 0.10
    decay_factor: float = 0.99


class DeliberationConfig(BaseModel):
    """AD-641d: Crew Deliberation Protocol configuration."""

    enabled: bool = True
    captain_callsign: str = "Captain"


class PermissionsConfig(BaseModel):
    """AD-711: declarative permission lists (enforcement deferred to AD-711-1)."""

    allow: list[str] = Field(default_factory=list)
    deny: list[str] = Field(default_factory=list)


class MemorySecurityConfig(BaseModel):
    """AD-607: Memory security framework configuration.

    All ``enforce_*`` flags default-False per the AD-695 + W82 + W88 + W91
    default-False precedent — v1 ships observational by default.
    """

    enforce_recall: bool = False        # AD-607a opt-in: drop anomalous episodes from recall
    enforce_provenance: bool = False    # AD-607b opt-in: reject provenance-gap episodes from recall
    # BF-926 (#1656): enforce_leak_guard (AD-607d) is deleted. Nothing read it and the leak guard
    # never redacts (it only emits MEMORY_LEAK_SUSPECTED); a config that still sets it loads.
    enforce_store: bool = False         # AD-607h opt-in: reject prompt-injection at store time
    anchor_mismatch_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    dp_min_cohort_size: int = Field(default=3, ge=1)
    # AD-1360 (#1828): 0.0 ships the correlation rule off; AD-1360 S3 sets it in the supported profile after the replay.
    correlation_cutoff: float = Field(
        default=0.0,
        ge=0.0,
        description=(
            "AD-1360: AD-607b judges a direct episode's AD-492 correlation id only when the episode was stored "
            "strictly after this instant (epoch seconds, or an ISO-8601 time with a UTC offset). 0.0: never judged."
        ),
    )

    @field_validator("correlation_cutoff", mode="before")
    @classmethod
    def _correlation_cutoff_instant(cls, value: object) -> object:
        """AD-1360: epoch seconds or an ISO-8601 time with an offset; never a bool, a naive time or a non-finite value."""
        if isinstance(value, bool):
            raise ValueError("correlation_cutoff is epoch seconds or an ISO-8601 time, not a bool")
        if isinstance(value, str):
            text = value.strip()
            try:
                value = float(text)
            except ValueError:
                try:
                    value = datetime.fromisoformat(text)
                except ValueError as exc:
                    raise ValueError(f"correlation_cutoff is neither epoch seconds nor an ISO-8601 time: {text!r}") from exc
        if isinstance(value, datetime):
            if value.tzinfo is None:
                raise ValueError("correlation_cutoff needs a UTC offset, for example 2026-12-01T00:00:00+00:00")
            return value.timestamp()
        if isinstance(value, (int, float)) and not math.isfinite(value):
            raise ValueError("correlation_cutoff must be finite")
        return value


class HolodeckScenarioConfig(BaseModel):
    """AD-539b: Holodeck scenario generation from skill gaps.

    Default-False per AD-695 transitional-flag precedent: enabling the
    bridge causes ``HolodeckGapBridge.bridge_gap_to_holodeck`` to
    register a runnable ``HolodeckGapDrill`` with the AD-477
    ``QualificationHarness`` for every classified knowledge gap that
    has a ``mapped_skill_id``. v1 ships dormant — operators flip
    ``enabled=True`` once an AD-486 cohort produces real ``GapReport``
    instances with non-empty ``mapped_skill_id`` to bridge against.
    """

    enabled: bool = False
    auto_register_with_harness: bool = True
    default_threshold: float = Field(default=0.6, ge=0.0, le=1.0)
    default_tier: int = Field(default=2, ge=1, le=3)
    category_fallback: str = "construction"
    persist_to_sqlite: bool = False
    data_subdir: str = "holodeck_scenarios"


class HolodeckTeamSimulationConfig(BaseModel):
    """AD-510: Holodeck team simulations — group discovery & collaboration.

    Default-False per AD-695 transitional-flag precedent: enabling the
    orchestrator causes ``TeamSimulationOrchestrator.start_simulation``
    to register a runnable ``TeamSimulationDrill`` with the AD-477
    ``QualificationHarness`` for every started simulation. v1 ships
    dormant — operators flip ``enabled=True`` once an AD-486 cohort
    reaches Phase α with crew-tier agents available across >=2
    departments to populate team rosters.
    """

    enabled: bool = False
    auto_register_with_harness: bool = True
    default_threshold: float = Field(default=0.6, ge=0.0, le=1.0)
    default_tier: int = Field(default=2, ge=1, le=3)
    enforce_required_departments: bool = True
    persist_to_sqlite: bool = False
    data_subdir: str = "team_simulations"


class SkillRequestConfig(BaseModel):
    """AD-906: Crew skill-acquisition request queue.

    Default-False per the AD-695 transitional-flag precedent: enabling this
    constructs a ``SkillRequestStore`` during startup, wires the AD-907
    TEAM_SIMULATION_COMPLETED subscriber, and exposes the
    ``/api/skill-requests`` decision surface. v1 ships dormant — with
    ``enabled=False`` no store is built, no listener is registered, the router
    returns 503, and runtime behavior is byte-identical to pre-AD-906.
    """

    enabled: bool = False
    data_subdir: str = "skill_requests"


class NamingConfig(BaseModel):
    """Ship & crew naming conventions (AD-499)."""

    enabled: bool = True
    captain_ship_override: str = ""  # If non-empty, overrides seed selection
    extra_banned_words: list[str] = Field(default_factory=list)


class UtilityAgentsConfig(BaseModel):
    """Utility agent suite configuration (AD-252)."""

    enabled: bool = True  # Create utility CognitiveAgent pools at boot


class SoftwareEngineerSpecialistsConfig(BaseModel):
    """AD-476 v1 — opt-in pool registration for the five SWE specialists.

    Default ``enabled=False`` per AD-695 transitional-flag precedent: pool
    creation is a real cognitive-budget side-effect (five new agents at
    boot), so v1 ships dormant. Operators flip ``enabled=True`` after
    AD-546 wires the production chunk-routing call site.
    """

    enabled: bool = False
    pool_size_per_specialty: int = 1
    model_tier_overrides: dict[str, str] = Field(
        default_factory=lambda: {
            "backend": "deep",
            "frontend": "standard",
            "test": "fast",
            "infrastructure": "standard",
            "data": "deep",
        }
    )

    @field_validator("pool_size_per_specialty")
    @classmethod
    def _pool_size_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("pool_size_per_specialty must be >= 1")
        return v

    @field_validator("model_tier_overrides")
    @classmethod
    def _tier_values_valid(cls, v: dict[str, str]) -> dict[str, str]:
        valid_tiers = {"fast", "standard", "deep"}
        for specialty, tier in v.items():
            if tier not in valid_tiers:
                raise ValueError(
                    f"AD-476 model_tier_overrides[{specialty!r}]={tier!r} "
                    f"not in {sorted(valid_tiers)}"
                )
        return v


# AD-1442 (#2336): the kinds of Ward Room thread that the Captain's must-know list may name, declared once. They are
# declared in this module, which imports nothing from ``probos``, as BF-903's capabilities below are;
# ``probos.ward_room.must_know`` classes a thread by them. ``departure`` and ``major_decision`` have no record that code
# can tell yet, so no thread is classed as either.
MustKnowKind = Literal["alert", "all_hands", "captain_announcement", "arrival", "departure", "major_decision"]
MUST_KNOW_KINDS: tuple[MustKnowKind, ...] = get_args(MustKnowKind)


class WardRoomConfig(BaseModel):
    """Ward Room communication fabric configuration (AD-407)."""

    enabled: bool = False  # Disabled by default — enable after HXI surface is ready
    max_agent_rounds: int = 5           # AD-407d / BF-201: max consecutive agent-only rounds per thread
    agent_cooldown_seconds: float = 45  # AD-407d: cooldown for agent-triggered responses
    max_thread_posts: int = 50          # BF-201: total posts per thread (all authors)
    default_discuss_responder_cap: int = 3  # AD-424: Default max_responders for DISCUSS threads
    # AD-416: Retention & archival
    retention_days: int = 7                    # Regular posts older than this many days the ship ran are pruned (BF-1180)
    retention_days_endorsed: int = 30          # Posts with net_score > 0 retained longer
    retention_days_captain: int = 0            # 0 = indefinite retention for Captain posts
    archive_enabled: bool = True               # Write pruned posts to JSONL archive before deletion
    prune_interval_seconds: float = 86400.0    # How often to run pruning (default: daily)
    dm_exchange_limit: int = 15          # BF-257: lowered from 40 (BF-200's value) — 15 still allows substantive DM conversations
    dm_similarity_threshold: float = 0.6  # AD-614: Jaccard threshold for DM self-similarity suppression
    router_concurrency_limit: int = 10     # AD-616: max concurrent route_event() tasks
    event_coalesce_ms: int = 200           # AD-616: coalesce window for rapid-fire post events (0 = disabled)
    dm_response_budget: int = 6             # BF-257: max DM responses per agent per window
    dm_response_window_seconds: float = 600.0  # BF-257: sliding window (10 minutes)
    dm_pair_exchange_budget: int = 8        # BF-257: max exchanges per A<->B pair per window
    message_receipts_enabled: bool = False  # AD-1229: offer agents the read-only message_receipts tool (their own DMs: delivered, replied)
    room_listing_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "AD-1440: when on, the analysis step of a crew member's think may name an open Ward Room channel in place "
            "of a record id, and the one lookup of that think then lists the channel's newest threads. The look itself "
            "makes no model call; the thread and situation analysis prompts gain about 420 characters. Off: neither "
            "prompt offers it, and a channel name is answered as a malformed id."
        ),
    )
    reply_source_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "AD-1443: when on, a crew member whose proactive think decided to reply in the Ward Room is told how to name "
            "the post, record or event its claim comes from. It adds one paragraph to that one prompt and no model "
            "call. Off: that prompt is unchanged. The lookup of a reply shows its source, or that none was given, "
            "either way."
        ),
    )
    reply_check: Literal["off", "count"] = Field(
        default="off",
        description=(
            "AD-1458: with count, two kinds of Ward Room reply are checked just before the attempt to post them, a crew "
            "member's answer to a notice and a reply block: how many posts of others the thread got since the reply's "
            "context was read, and how long that was. Other posts are not checked, an answer on the Captain's direct "
            "message page among them. A check writes one row to the cognitive journal's ward_room_reads table, unless it "
            "fails, which is logged; /api/journal/reply-checks sums the rows. They share the table's row cap with the "
            "read counts and the receipts. A reply that the Ward Room then refuses is counted. The replies and the "
            "prompts stay as they are. Off: nothing is checked. It takes effect at the next start."
        ),
    )
    must_know_kinds: tuple[MustKnowKind, ...] = Field(
        default=MUST_KNOW_KINDS,
        description=(
            "AD-1442: the Captain's must-know list: the kinds of Ward Room thread that everyone aboard must know. Set in "
            "the config file only; the settings API refuses it. An unknown or repeated kind is refused when the file "
            "loads. The default is the recommended start, which the Captain has not approved. No code acts on the list "
            "yet; the audit log notes a changed list at the next start."
        ),
    )

    @field_validator("must_know_kinds")
    @classmethod
    def _each_kind_once(cls, value: tuple[MustKnowKind, ...]) -> tuple[MustKnowKind, ...]:
        """AD-1442 (#2336): a kind named twice is a slip in the file, so it is refused when the file loads."""
        if len(set(value)) != len(value):
            raise ValueError(f"must_know_kinds names a kind more than once: {list(value)!r}")
        return value


class AssignmentConfig(BaseModel):
    """Dynamic assignment groups configuration (AD-408)."""

    enabled: bool = False  # Disabled by default — enable after HXI surface is ready


# BF-903 (#1581): the visiting-officer capability vocabulary, its one owner (Amendment A2). It is
# defined in this module, which imports nothing from ``probos``, so the default and the validator
# below read it without an import; ``probos.visiting_officers`` re-exports it, and the registry, the
# pairing defaults and every checking path import it from there. AD-701 declared the two Ward Room
# capabilities and AD-802 the two DM ones; nothing else is a capability.
CAP_WARD_ROOM_POST: str = "ward_room.post"
CAP_WARD_ROOM_READ: str = "ward_room.read"
CAP_DM_SEND: str = "dm.send"
CAP_DM_RECEIVE: str = "dm.receive"
VISITOR_CAPABILITIES: frozenset[str] = frozenset({CAP_WARD_ROOM_POST, CAP_WARD_ROOM_READ, CAP_DM_SEND, CAP_DM_RECEIVE})


def undeclared_capabilities(capabilities: Iterable[str]) -> list[str]:
    """BF-903: the names in ``capabilities`` that ``VISITOR_CAPABILITIES`` lacks, once each, in order.

    The one membership test: the validator below and ``probos.visiting_officers``'s
    ``require_known_capabilities`` both call it. Iterating a bare string yields its characters,
    each of which is undeclared.
    """
    return [c for c in dict.fromkeys(capabilities) if c not in VISITOR_CAPABILITIES]


def _default_visitor_capabilities() -> list[str]:
    """BF-903 (#1581): the default is two declared names, a new list per instance."""
    return [CAP_WARD_ROOM_POST, CAP_WARD_ROOM_READ]


class VisitingOfficersConfig(BaseModel):
    """AD-701: Visiting officer registry tunables.

    Default-False per Wave 10 standing convention #14: this is a transitional
    feature that must be explicitly enabled by the operator. The registry
    issues sovereign DIDs under ``agent_type='visiting'`` and runs an async
    sweep loop, so silently enabling it would change the substrate's
    process-tree shape on first commit.
    """

    enabled: bool = False
    session_ttl_seconds: float = Field(default=3600.0, gt=0.0)
    sweep_interval_seconds: float = Field(default=60.0, gt=0.0)
    default_capabilities: list[str] = Field(default_factory=_default_visitor_capabilities)

    @field_validator("default_capabilities")
    @classmethod
    def _declared_capabilities_only(cls, value: list[str]) -> list[str]:
        """BF-903: an undeclared capability is refused when the configuration is parsed.

        The text matches ``UnknownCapabilityError``'s; pydantic wraps either as a validation error.
        """
        unknown = undeclared_capabilities(value)
        if unknown:
            raise ValueError(
                f"undeclared visiting-officer capabilities {unknown!r}; "
                f"declared: {sorted(VISITOR_CAPABILITIES)!r} (BF-903)"
            )
        return value


class FirewallConfig(BaseModel):
    """AD-529: Communication Contagion Firewall configuration."""

    enabled: bool = True
    scan_trust_threshold: float = 0.65      # Scan posts from agents below this
    low_trust_threshold: float = 0.45       # Extra checks for very low trust
    hex_id_min_length: int = 6              # Min hex string length to flag
    hex_id_threshold: int = 2               # Flag if N+ ungrounded hex IDs
    fabricated_metrics_threshold: int = 3   # Flag if N+ precise claims with no source
    flag_window_seconds: float = 3600.0     # Window for counting flags
    quarantine_threshold: int = 3           # Flags in window before quarantine escalation


class RiskTierConfig(BaseModel):
    """Action Risk Tier configuration (AD-676). The ActionRiskRegistry is built, not invoked: nothing calls check_authorization (BF-927, #1657)."""

    enabled: bool = True
    elevated_min_trust: float = 0.0
    critical_min_trust: float = 0.70


class DutyDefinition(BaseModel):
    """A single recurring duty for a crew agent type."""
    duty_id: str                # e.g., "scout_report"
    description: str            # Human-readable task description
    cron: str = ""              # Cron expression (croniter format). Empty = interval-based.
    interval_seconds: float = 0 # Alternative to cron: simple interval. 0 = use cron.
    priority: int = 2           # 1-5, higher = more important when multiple due
    required_skills: list[str] = []  # AD-423c: skill_ids needed for this duty (informational)


class PolicyWindowConfig(BaseModel):
    """Time window policy definition used for proactive scheduling."""

    start_time: str = Field(default="08:00")
    end_time: str = Field(default="18:00")
    days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])
