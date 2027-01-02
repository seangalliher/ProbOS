"""Configuration loader for ProbOS."""

from __future__ import annotations

import math
import os
import urllib.parse
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import AliasChoices, BaseModel, Field, field_validator, model_validator

# AD-1270e2: these live in config_models/ now; config.py stays the public facade.
from probos.config_models.core import (
    CircuitBreakerConfig,
    ConcurrencyConfig,
    ConsensusConfig,
    EventLogConfig,
    MeshConfig,
    PoolConfig,
    ScalingConfig,
    SystemInfo,
)
from probos.config_models.cognition import (
    AttentionConfig,
    DistillationConfig,
    DreamWMConfig,
    DreamingConfig,
    MemoryBudgetConfig,
    MetabolismConfig,
    PinnedKnowledgeConfig,
    ReconsolidationConfig,
    RetroactiveConfig,
    SelfModConfig,
    SpreadingActivationConfig,
    StorageGateConfig,
    TemporalValidityConfig,
    ThoughtStoreConfig,
    WorkingMemoryConfig,
)
from probos.config_models.experience import (
    ApprovalInboxConfig,
    BaselineVRMManifest,
    CameraStreamConfig,
    DesktopConfig,
    DiscordConfig,
    GroupChatConfig,
    HearingConfig,
    KnowledgeBrowserConfig,
    KokoroTTSConfig,
    LessonsConfig,
    LipSyncConfig,
    MusicConfig,
    OnboardingConfig,
    ScreenStreamConfig,
    SlackConfig,
    SpatialExplorerConfig,
    TTSConfig,
    WakeWordConfig,
    WebhookConfig,
    WorkstationsConfig,
)
from probos.config_models.integrations import (
    A2APeerConfig,
    AttachmentsConfig,
    BillConfig,
    CloudPickerProviderConfig,
    CommunicationBenchmarksConfig,
    CommunicationsConfig,
    CredentialVaultConfig,
    FederationArdConfig,
    FederationClusterMonitorConfig,
    FederationDiscoveryConfig,
    FederationMCPServerConfig,
    FederationPeerTrustConfig,
    FederationTLSConfig,
    HooksConfig,
    MCPAppHostConfig,
    MCPServerConfig,
    ObservabilityBridgeConfig,
    PacksConfig,
)
from probos.config_models.operations import (
    AnomalyWindowConfig,
    CommandPolicyConfig,
    CommandPolicyRule,
    ConfidenceConfig,
    DegradationConfig,
    EngineeringConfig,
    EngineeringSensorsConfig,
    ExecutionConfig,
    InfrastructureConfig,
    LintConfig,
    ModelRoutingConfig,
    OperationalStatusConfig,
    OperationsConfig,
    PostBudgetTelemetryConfig,
    PreFlightConfig,
    QAConfig,
    QualityRouterConfig,
    QualityTriggerConfig,
    SPCConfig,
    TelemetryConfig,
    ThresholdAlertConfig,
    ValidationFrameworkConfig,
)
from probos.config_models.knowledge import (
    ArchiveConfig,
    BeliefRevisionConfig,
    CausalReasoningConfig,
    ChainOptimizerConfig,
    ChainOptimizerCounselorConfig,
    ChainTuningConfig,
    ConsultationConfig,
    DiagnosticContextConfig,
    ExpertiseConfig,
    KnowledgeConfig,
    KnowledgeLoadingConfig,
    LLMRateConfig,
    ObservableStateConfig,
    OrientationConfig,
    PredictiveBranchingConfig,
    QuestionAdaptiveConfig,
    RecordsConfig,
    SalienceConfig,
    SelfImprovementConfig,
    SocialVerificationConfig,
    SourceTracingConfig,
    StepInstructionConfig,
    SubTaskConfig,
    TaskContextConfig,
)
from probos.config_models.crew import (
    AssignmentConfig,
    BootCampConfig,
    DeliberationConfig,
    DepartmentCognitiveProfile,
    DutyDefinition,
    EPSDepartmentConfig,
    FirewallConfig,
    HolodeckScenarioConfig,
    HolodeckTeamSimulationConfig,
    MemorySecurityConfig,
    NamingConfig,
    OrdersConfig,
    PermissionsConfig,
    PolicyWindowConfig,
    ReadyRoomConfig,
    RiskTierConfig,
    ShipStateSnapshotConfig,
    SkillRequestConfig,
    SoftwareEngineerSpecialistsConfig,
    TieredTrustConfig,
    UtilityAgentsConfig,
    VisitingOfficersConfig,
    WardRoomConfig,
    WardRoomHebbianConfig,
)
from probos.config_models.emergence import (
    AgentTierConfig,
    BehavioralMetricsConfig,
    BridgeAlertConfig,
    BridgeConfig,
    ClinicalTelemetryConfig,
    CognitiveJournalConfig,
    CounselorConfig,
    EarnedAgencyConfig,
    EmergenceCollectorConfig,
    EmergenceMetricsConfig,
    EmergentDetectorConfig,
    EmergentLeadershipConfig,
    GroundTruthConfig,
    InfodynamicConfig,
    LearnedShortcutsConfig,
    MedicalConfig,
    NoveltyGateConfig,
    PersistentTasksConfig,
    ProactiveScanCalendarConfig,
    ProactiveScanInboxConfig,
    ProcessChainRegistryConfig,
    QueryPlannerConfig,
    RuntimeOverridesConfig,
    ThreadPriorityConfig,
    TraitAdaptiveConfig,
    TrustDampeningConfig,
    WorkflowCronTriggerConfig,
)
from probos.config_models.agentic import (
    AgenticDispatchConfig,
    AgenticToolsConfig,
    AutonomyBoundariesConfig,
    CapabilityTriageConfig,
    ClassificationGateConfig,
    CreativeExpressionConfig,
    CrewDevelopmentConfig,
    DiscoveryConfig,
    DiscoveryLearningConfig,
    DmAgenticConfig,
    DmDeliberateConfig,
    DmSanityGateConfig,
    DmTargetedLookupConfig,
    ExtensionsConfig,
    GapPipelineExtensionsConfig,
    GroundingConfig,
    OSActivityConfig,
    RepairConfig,
    ScopedCognitionConfig,
    TemporalConfig,
    WorkspaceOntologyConfig,
    WriteClaimGuardConfig,
)


# ─── Trust Threshold Constants ─────────────────────────────────────
# Canonical trust boundaries used across the system.
# Rank thresholds define promotion gates in crew_profile.py.
# Other thresholds reference these for consistency.

TRUST_SENIOR = 0.85        # Senior rank promotion threshold
TRUST_COMMANDER = 0.7      # Commander rank promotion threshold
TRUST_LIEUTENANT = 0.5     # Lieutenant rank promotion threshold
TRUST_DEFAULT = 0.5        # Default trust for new/unknown agents
TRUST_FLOOR_CONN = 0.6     # Minimum trust for Conn eligibility
TRUST_FLOOR_CREDIBILITY = 0.3  # Minimum credibility for channel creation
TRUST_DEGRADED = 0.2       # Agent degraded state threshold
TRUST_HARD_FLOOR = 0.05    # AD-558: Protective minimum — below this, negative updates silently absorbed
TRUST_OUTLIER_LOW = 0.3    # Trust outlier detection — low flag
TRUST_OUTLIER_HIGH = 0.9   # Trust outlier detection — high flag

# Display
TRUST_DISPLAY_PRECISION = 4  # Decimal places for trust/score display
TRUST_COLOR_GREEN = 0.6      # HXI trust color: green above this
TRUST_COLOR_YELLOW = 0.4     # HXI trust color: yellow above this

# Counselor assessment
COUNSELOR_TRUST_PROMOTION = 0.7    # Min trust for promotion fitness
COUNSELOR_WELLNESS_PROMOTION = 0.8  # Min wellness for promotion fitness
COUNSELOR_WELLNESS_YELLOW = 0.5    # Yellow alert wellness threshold
COUNSELOR_WELLNESS_FIT = 0.3       # Minimum wellness for fit-for-duty
COUNSELOR_CONFIDENCE_LOW = 0.3     # Low confidence concern threshold
COUNSELOR_TRUST_DRIFT_CONCERN = -0.2  # Significant trust drop

# ─── Cognitive JIT (AD-534) ───────────────────────────────────────
# Replay-first dispatch thresholds for procedural memory.

PROCEDURE_MATCH_THRESHOLD = 0.6     # Minimum semantic similarity for replay
PROCEDURE_MIN_COMPILATION_LEVEL = 2  # AD-535: Minimum Level 2 (Guided) for replay dispatch
PROCEDURE_MIN_SELECTIONS = 5        # Minimum selections before health diagnosis
PROCEDURE_HEALTH_FALLBACK_RATE = 0.4    # FIX diagnosis threshold
PROCEDURE_HEALTH_COMPLETION_RATE = 0.35  # FIX diagnosis (with applied > 0.4)
PROCEDURE_HEALTH_APPLIED_RATE = 0.4      # FIX diagnosis trigger
PROCEDURE_HEALTH_EFFECTIVE_RATE = 0.55   # DERIVED diagnosis threshold
PROCEDURE_HEALTH_DERIVED_APPLIED = 0.25  # DERIVED minimum applied_rate
EVOLUTION_COOLDOWN_SECONDS = 259200  # 72 hours — don't re-evolve same procedure within this window

# AD-532e: Reactive & proactive triggers
REACTIVE_COOLDOWN_SECONDS: int = 60       # Per-agent cooldown for reactive checks
PROACTIVE_SCAN_INTERVAL_SECONDS: int = 300  # 5 minutes between proactive scans
EVOLUTION_MAX_RETRIES: int = 3              # Max retry attempts for evolution

# AD-534b: Fallback learning
MAX_FALLBACK_RESPONSE_CHARS: int = 4000   # Truncation limit for LLM response in fallback events
MAX_FALLBACK_QUEUE_SIZE: int = 50         # Cap on in-memory fallback queue per dream cycle

# AD-534c: Multi-agent replay dispatch
COMPOUND_STEP_TIMEOUT_SECONDS: float = 10.0  # Per-step dispatch timeout

# AD-535: Graduated compilation
COMPILATION_PROMOTION_THRESHOLD: int = 3        # Consecutive successes to promote
COMPILATION_DEMOTION_LEVEL: int = 2              # Level to demote to on failure (Guided)
COMPILATION_MAX_LEVEL: int = 5                   # Maximum level (AD-537: Level 5 Expert unlocked)
COMPILATION_VALIDATION_TIMEOUT_SECONDS: float = 15.0  # LLM validation call timeout at Level 3
COMPILATION_TRUST_LEVEL_2_MIN: float = 0.0       # Ensign+ (any trust)
COMPILATION_TRUST_LEVEL_3_MIN: float = 0.5       # Lieutenant+ (TRUST_LIEUTENANT)
COMPILATION_TRUST_LEVEL_4_MIN: float = 0.5       # Lieutenant+ (TRUST_LIEUTENANT)

# AD-536: Procedure Promotion
PROMOTION_MIN_COMPILATION_LEVEL: int = 4          # Must be Level 4+ to request promotion
PROMOTION_MIN_TOTAL_COMPLETIONS: int = 10          # Minimum successful completions
PROMOTION_MIN_EFFECTIVE_RATE: float = 0.7           # Minimum effective_rate
PROMOTION_REJECTION_COOLDOWN_HOURS: int = 72        # Anti-loop: no re-submit within 72h
PROMOTION_CRITICALITY_CAPTAIN_THRESHOLD: str = "high"  # "high"/"critical" -> Captain
PROMOTION_DESTRUCTIVE_KEYWORDS: frozenset[str] = frozenset({
    "delete", "remove", "destroy", "reset", "drop", "purge", "force", "override",
})

# AD-537: Observational Learning
OBSERVATION_MIN_TRUST: float = 0.5               # Only observe agents with trust >= this
OBSERVATION_MAX_THREADS_PER_DREAM: int = 20       # Cap threads scanned per dream cycle
OBSERVATION_MIN_DETAIL_SCORE: float = 0.6         # LLM-assessed actionability threshold
OBSERVATION_WARD_ROOM_LOOKBACK_HOURS: float = 24  # Scan threads from last N hours
TEACHING_MIN_COMPILATION_LEVEL: int = 5           # Must be Level 5 to teach
TEACHING_MIN_TRUST: float = 0.85                  # Must be Commander+ trust to teach

# AD-538: Procedure Lifecycle
LIFECYCLE_DECAY_DAYS: int = 30                  # Unused for this many days → lose 1 compilation level
LIFECYCLE_ARCHIVE_DAYS: int = 90                # Unused at Level 1 for this many days → archived
LIFECYCLE_DEDUP_SIMILARITY_THRESHOLD: float = 0.85  # ChromaDB cosine similarity → flag as duplicate
LIFECYCLE_DEDUP_MAX_CANDIDATES: int = 50        # Max procedures to scan for dedup per dream
LIFECYCLE_REVALIDATION_LEVEL: int = 2           # Decayed procedures drop to this level (Guided)
LIFECYCLE_MIN_SELECTIONS_FOR_DECAY: int = 3     # Don't decay procedures that haven't had a fair chance

# AD-539: Gap → Qualification Pipeline
GAP_MIN_FAILURE_RATE: float = 0.30         # Cluster failure rate threshold for gap detection
GAP_MIN_EPISODES: int = 5                  # Minimum episodes in cluster to qualify as gap evidence
GAP_MIN_PROCEDURE_FAILURES: int = 3        # Minimum procedure failures to constitute a gap
GAP_PROFICIENCY_TARGET: int = 3            # Target ProficiencyLevel (APPLY) for gap closure
GAP_REPORT_MAX_PER_DREAM: int = 10         # Cap gap reports per dream cycle


def format_trust(value: float, precision: int = TRUST_DISPLAY_PRECISION) -> float:
    """Round a trust/score value for display. Centralizes precision."""
    return round(value, precision)


class CognitiveConfig(BaseModel):
    """Cognitive layer configuration."""

    # Shared endpoint (backward compat — used when per-tier not specified)
    llm_base_url: str = "http://127.0.0.1:8080/v1"  # OpenAI-compatible endpoint
    llm_api_key: str = ""
    llm_timeout_seconds: float = 30.0

    # Per-tier model names (existing)
    llm_model_fast: str = "claude-sonnet-4-6"
    llm_model_standard: str = "claude-sonnet-4-6"
    llm_model_deep: str = "claude-sonnet-5.5"

    # BF-240: Dwell-time criterion for LLM health recovery
    llm_health_min_consecutive_healthy: int = 3  # Consecutive successes before tier transitions to operational

    @field_validator("llm_health_min_consecutive_healthy")
    @classmethod
    def _validate_min_consecutive_healthy(cls, v: int) -> int:
        if v < 1:
            raise ValueError("llm_health_min_consecutive_healthy must be >= 1")
        return v

    @model_validator(mode="after")
    def _apply_env_overrides(self) -> "CognitiveConfig":
        """Docker-friendly: allow PROBOS_LLM_URL to override default LLM endpoint."""
        url = os.environ.get("PROBOS_LLM_URL")
        if url:
            self.llm_base_url = url
        return self

    # Per-tier endpoint overrides (None = fall back to shared)
    llm_base_url_fast: str | None = None
    llm_api_key_fast: str | None = None
    llm_timeout_fast: float | None = None
    llm_api_format_fast: str | None = None  # "openai" or "ollama"

    llm_base_url_standard: str | None = None
    llm_api_key_standard: str | None = None
    llm_timeout_standard: float | None = None
    llm_api_format_standard: str | None = None

    llm_base_url_deep: str | None = None
    llm_api_key_deep: str | None = None
    llm_timeout_deep: float | None = None
    llm_api_format_deep: str | None = None

    # AD-732: vision tier — fourth peer of fast/standard/deep. Default
    # unconfigured. Operators uncomment the config/system.yaml block
    # (or set values here) to enable image-aware DMs. When unconfigured
    # OR unhealthy, image attachments degrade to the honest-degrade
    # message (see vision_dispatch.VISION_UNCONFIGURED_MESSAGE /
    # VISION_UNHEALTHY_MESSAGE). Vision does NOT participate in the
    # fast→standard→deep fallback chain (standard/deep can't see images).
    llm_base_url_vision: str | None = None
    llm_api_key_vision: str | None = None
    llm_model_vision: str | None = None
    llm_timeout_vision: float | None = None
    llm_api_format_vision: str | None = None  # "openai" or "ollama"

    # AD-706c-2: compute_use tier — fifth peer of fast/standard/deep/vision.
    # Coordinate-aware image LLM for DOM-less surfaces (canvas, embedded VNC,
    # screenshot-only PDFs). Default unconfigured; opt-in via system.yaml.
    # When unconfigured OR unhealthy, BrowserTool ``compute_use_click``
    # honest-degrades with the shared VISION_UNCONFIGURED_MESSAGE.
    # Does NOT participate in the fast→standard→deep fallback chain.
    llm_base_url_compute_use: str | None = None
    llm_api_key_compute_use: str | None = None
    llm_model_compute_use: str | None = None
    llm_timeout_compute_use: float | None = None
    llm_api_format_compute_use: str | None = None  # "openai" or "ollama"
    llm_temperature_compute_use: float | None = None
    llm_top_p_compute_use: float | None = None
    llm_max_tokens_compute_use: int | None = None

    # AD-742a (Wave 174): vision_fast tier — small-VLM peer of AD-732 vision.
    # Per-frame supervisor-flagged describe calls (~400-800ms target) instead
    # of the 27B narrative-tier model. Default unconfigured; opt-in via
    # system.yaml. When unconfigured OR unhealthy, VisionConsumer._describe
    # falls back to the AD-732 vision tier (NOT to text tiers).
    # ModelRouter bypassed (BF-273 lesson). Does NOT participate in the
    # fast→standard→deep fallback chain (BF-269 lesson).
    # Suggested default: moondream (Apache 2.0, 1.8B, Ollama-pullable).
    llm_base_url_vision_fast: str | None = None
    llm_api_key_vision_fast: str | None = None
    llm_model_vision_fast: str | None = None
    llm_timeout_vision_fast: float | None = None
    llm_api_format_vision_fast: str | None = None  # "openai" or "ollama"

    # AD-721b-3 (Wave 179): operator-pulled Whisper tiny.en GGML model
    # path. Relative paths resolve against ``runtime.data_dir``; absolute
    # paths are used as-is. The default points at the location
    # ``scripts/whisper-tiny-en-fetch.ps1`` writes to. AD-705a consumes
    # this via the browser-side whisperLoader; AD-705c reserves a future
    # negative-sample augmentation hook. Restart-required (the loader
    # caches the path at boot).
    # BF-301: DEPRECATED. The whisper.cpp WASM artifact pipeline this
    # path was created for is abandoned upstream. Retained for one
    # release cycle; air-gapped operators may use it in a future AD to
    # pre-warm the transformers.js Cache API. New deployments should
    # ignore this field and rely on transformers.js's HF CDN fetch.
    whisper_model_path: str = "whisper/ggml-tiny.en.bin"

    # AD-705a (Wave 179): offline STT toggle. Default OFF (convention
    # #14 — opt-in until operators pull the whisper.cpp WASM artifacts
    # via ``scripts/whisper-tiny-en-fetch.ps1``). When True AND the
    # browser whisperLoader successfully loads the operator-pulled
    # artifacts, the AD-733c-7-5 VAD-bounded utterance is transcribed
    # locally and dispatched through the existing IntentSurface keyboard
    # path. When False (default) OR artifacts absent, the browser-native
    # ``SpeechRecognition`` path remains primary (AD-705 v1 fallback —
    # cloud-routed on Chrome; privacy-conscious operators set this to
    # True AND disable the wake-word loop to go fully offline).
    # Hot-reload via the BF-308 settings watcher.
    offline_stt_enabled: bool = False

    # AD-826 — Primary STT engine. ``whisper`` (default) routes PTT and
    # conversation-mode utterances through the AD-705a browser-side
    # whisper.cpp WASM path first; browser ``SpeechRecognition`` is the
    # fallback (mirror image of AD-760's empty-counter logic). Set to
    # ``browser`` to preserve pre-AD-826 behavior (browser SR primary,
    # whisper after 2 empty transcripts). Hot-reload.
    primary_stt: Literal["transformers", "whisper", "browser"] = Field(
        default="transformers",
        description=(
            "BF-301 (was AD-826): which STT engine the UI PTT handler "
            "arms first. transformers = local @huggingface/transformers "
            "Whisper running in a Web Worker (cross-browser, no operator "
            "setup, default since BF-301). whisper = DEPRECATED alias "
            "for transformers — retained for back-compat with saved "
            "operator configs; resolves to engine='transformers' in "
            "the health endpoint. browser = Web Speech API (Chrome-only "
            "reliable; flaky on Edge/Firefox/Safari). When transformers "
            "is selected AND offline_stt_enabled is False, the UI "
            "honest-degrades to the browser engine. Hot-reload."
        ),
    )
    # BF-301 (#775): transformers.js Whisper model id. The browser-side
    # @huggingface/transformers pipeline fetches the ONNX shards from HF
    # CDN on first use and caches them in the browser's Cache API.
    # Defaults to ``Xenova/whisper-tiny.en`` (~40 MB, English-only,
    # lowest-latency tier with usable PTT accuracy). Operators on
    # high-bandwidth machines can swap to ``Xenova/whisper-base.en`` for
    # better accuracy at ~150 MB. The runtime does NOT validate the model
    # id against the HF hub — typos surface as a model-load failure in
    # the browser (the UI honest-degrades to browser SR). Hot-reload.
    transformers_model: str = Field(
        default="Xenova/whisper-tiny.en",
        description=(
            "BF-301: HuggingFace model id for the browser-side "
            "transformers.js ASR pipeline. Browser fetches and caches; "
            "the runtime never holds the weights. Hot-reload."
        ),
    )
    # AD-826: enable the cross-engine fallback (whisper→browser when
    # primary=whisper, browser→whisper when primary=browser). Defaults
    # to True; set False to lock the primary engine with no cross-over.
    fallback_stt_enabled: bool = Field(
        default=True,
        description=(
            "AD-826: when True, two consecutive empty transcripts from "
            "the primary STT engine fall through to the other engine "
            "for the next press. When False, the primary engine is the "
            "only path and empty transcripts are surfaced as-is. "
            "Hot-reload."
        ),
    )

    # AD-747 — Always-on conversation mode (LiveKit VoicePipelineAgent
    # pattern absorbed Apache 2.0). When ON and a DM thread is active,
    # the ConversationController acquires PRIORITY_CONVERSATION on the
    # BF-318 arbiter, gates STT by VAD, auto-submits transcripts to the
    # open DM agent, and supports barge-in (VAD speech_start during TTS
    # interrupts the agent's playback). Default-OFF (Wave 10 convention
    # #14 transitional gate); press-to-talk continues to work either
    # way. Hot-reload.
    conversation_mode_enabled: bool = Field(default=False,
        description=(
            "AD-747: when ON, opening a DM thread arms an always-on "
            "conversation. Default OFF; press-to-talk preserved. "
            "Hot-reload."
        ),
    )
    conversation_silence_timeout_ms: int = Field(default=30000, ge=1000, le=300000,
        description=(
            "AD-747: silence-timeout in ms after the agent's TTS reply "
            "finishes; expiry disarms the conversation and returns to "
            "wake-word. 30000 matches ChatGPT advanced voice mode. "
            "Hot-reload."
        ),
    )
    conversation_barge_in_enabled: bool = Field(default=True,
        description=(
            "AD-747: when ON, VAD speech_start during agent_speaking "
            "stops the TTS mid-utterance and re-arms STT. Operators in "
            "noisy environments can disable; AD-747-1 forward marker "
            "for prosody-gated barge-in. Hot-reload."
        ),
    )

    # AD-730-3: image_gen tier — sixth peer of fast/standard/deep/vision/
    # compute_use. Image generation via OpenAI-compatible
    # POST /v1/images/generations (DALL-E 3 / gpt-image-1 / local SD via
    # ComfyUI/A1111 OpenAI-shape adapter). Default unconfigured; opt-in
    # via system.yaml. When unconfigured OR unhealthy, agent
    # [GEN_IMAGE ...] markers honest-degrade to silent strip.
    # Does NOT participate in the fast→standard→deep fallback chain
    # (text tiers can't generate images, per BF-269 lesson).
    # ModelRouter bypassed at call site (BF-273 lesson).
    # LLMResponseCache bypassed (BF-272 lesson).
    llm_base_url_image_gen: str | None = None
    llm_api_key_image_gen: str | None = None
    llm_model_image_gen: str | None = None
    llm_timeout_image_gen: float | None = None
    llm_api_format_image_gen: str | None = None  # "openai" (only supported shape)

    # AD-1327: verifier tier -- the model the crew verifier judges crew work with.
    llm_base_url_verifier: str | None = Field(
        default=None,
        description=(
            "AD-1327: base URL of the crew verifier's judge model. None uses the shared "
            "llm_base_url, as the text tiers do."
        ),
    )
    llm_api_key_verifier: str | None = Field(
        default=None,
        description="AD-1327: API key for the verifier tier. None uses the shared llm_api_key.",
    )
    llm_model_verifier: str | None = Field(
        default=None,
        description=(
            "AD-1327: model the crew verifier judges crew work with. Unset or blank: the "
            "verifier requests the standard tier, as before AD-1327. Set: it requests the "
            "verifier tier, which falls back to standard, fast and deep, and each verdict "
            "records its judge model and whether that is a crew tier's model or family."
        ),
    )
    llm_timeout_verifier: float | None = Field(
        default=None,
        description="AD-1327: verifier tier timeout in seconds. None uses llm_timeout_seconds.",
    )
    llm_api_format_verifier: str | None = Field(
        default=None,
        description='AD-1327: "openai" or "ollama" for the verifier tier. None uses "openai".',
    )

    @field_validator("llm_model_verifier", mode="before")
    @classmethod
    def _blank_verifier_model_is_unset(cls, value: object) -> object:
        # AD-1327: a blank model name leaves the verifier tier unset, never a model named "".
        return None if isinstance(value, str) and not value.strip() else value

    # Per-tier sampling overrides (None = use request-level value)
    llm_temperature_fast: float | None = None
    llm_temperature_standard: float | None = None
    llm_temperature_deep: float | None = None
    llm_temperature_vision: float | None = None

    llm_top_p_fast: float | None = None
    llm_top_p_standard: float | None = None
    llm_top_p_deep: float | None = None
    llm_top_p_vision: float | None = None

    # Per-tier max_tokens overrides (None = use request-level value).
    # Useful for thinking models (qwen3.6, gpt-5.x-thinking, claude-extended-
    # thinking) where the reasoning trace eats the token budget before the
    # final answer is produced. Bumping vision to 8192+ on a 32K-context model
    # gives the model room to think AND produce a complete reply.
    llm_max_tokens_fast: int | None = None
    llm_max_tokens_standard: int | None = None
    llm_max_tokens_deep: int | None = None
    llm_max_tokens_vision: int | None = None

    # AD-835 (Wave 202): per-tier system-prompt suffix. None = no-op (the
    # composed system message is byte-identical to pre-AD-835 behaviour).
    # When set, the LLM client appends this text to the system message of
    # any call routed to that tier — the seam by which a tier can carry a
    # terse harness adaptation (e.g. a deep-tier reasoning preamble, or a
    # vision-tier "describe only what is visible" guard) without the caller
    # knowing which tier it landed on. Follows the ATTEMPT tier during
    # fallback (the suffix that ships is the one for the tier that actually
    # served the request). Never applied to user or tool messages.
    llm_system_prompt_suffix_fast: str | None = None
    llm_system_prompt_suffix_standard: str | None = None
    llm_system_prompt_suffix_deep: str | None = None
    llm_system_prompt_suffix_vision: str | None = None

    # Default tier for LLM requests ("fast", "standard", or "deep")
    default_llm_tier: str = "fast"

    # Ollama keep_alive: how long the model stays loaded after the last request.
    # Prevents cold-start delays when Ollama unloads idle models.
    # Examples: "5m", "30m", "1h", "-1" (forever). Default "30m".
    ollama_keep_alive: str = "30m"

    working_memory_token_budget: int = 4000
    decomposition_timeout_seconds: float = 30.0
    dag_execution_timeout_seconds: float = 60.0
    use_consensus_for_writes: bool = Field(default=True, description="Inert: no production code reads this field to act on it (BF-926, #1656). Whether a write needs consensus is decided per intent (IntentDescriptor.requires_consensus); a candidate for #1659.")
    max_concurrent_tasks: int = 8
    # AD-983d: deferred-tool threshold. When the decomposer's registered intent
    # catalog EXCEEDS this many descriptors, build_system_prompt renders a
    # compact MANIFEST (name + one-line) for the domain tier instead of the full
    # param table — core/utility intents stay fully loaded ("tiering") — so the
    # prompt stays bounded as the catalog grows to hundreds. 0 disables (full
    # render always), so the default is byte-identical to today's ~30 intents.
    deferred_capability_threshold: int = 0
    attention_decay_rate: float = 0.95  # Per-second decay for stale tasks
    focus_history_size: int = 10
    background_demotion_factor: float = 0.25

    def tier_config(self, tier: str) -> dict:
        """Return resolved endpoint config for a tier.

        Returns {"base_url": str, "api_key": str, "model": str, "timeout": float}
        with per-tier overrides applied, falling back to shared values.
        """
        model_map = {
            "fast": self.llm_model_fast,
            "standard": self.llm_model_standard,
            "deep": self.llm_model_deep,
            "vision": self.llm_model_vision,
            "vision_fast": self.llm_model_vision_fast,
            "compute_use": self.llm_model_compute_use,
            "image_gen": self.llm_model_image_gen,
            "verifier": self.llm_model_verifier,
        }
        url_map = {
            "fast": self.llm_base_url_fast,
            "standard": self.llm_base_url_standard,
            "deep": self.llm_base_url_deep,
            "vision": self.llm_base_url_vision,
            "vision_fast": self.llm_base_url_vision_fast,
            "compute_use": self.llm_base_url_compute_use,
            "image_gen": self.llm_base_url_image_gen,
            "verifier": self.llm_base_url_verifier,
        }
        key_map = {
            "fast": self.llm_api_key_fast,
            "standard": self.llm_api_key_standard,
            "deep": self.llm_api_key_deep,
            "vision": self.llm_api_key_vision,
            "vision_fast": self.llm_api_key_vision_fast,
            "compute_use": self.llm_api_key_compute_use,
            "image_gen": self.llm_api_key_image_gen,
            "verifier": self.llm_api_key_verifier,
        }
        timeout_map = {
            "fast": self.llm_timeout_fast,
            "standard": self.llm_timeout_standard,
            "deep": self.llm_timeout_deep,
            "vision": self.llm_timeout_vision,
            "vision_fast": self.llm_timeout_vision_fast,
            "compute_use": self.llm_timeout_compute_use,
            "image_gen": self.llm_timeout_image_gen,
            "verifier": self.llm_timeout_verifier,
        }
        format_map = {
            "fast": self.llm_api_format_fast,
            "standard": self.llm_api_format_standard,
            "deep": self.llm_api_format_deep,
            "vision": self.llm_api_format_vision,
            "vision_fast": self.llm_api_format_vision_fast,
            "compute_use": self.llm_api_format_compute_use,
            "image_gen": self.llm_api_format_image_gen,
            "verifier": self.llm_api_format_verifier,
        }
        temp_map = {
            "fast": self.llm_temperature_fast,
            "standard": self.llm_temperature_standard,
            "deep": self.llm_temperature_deep,
            "vision": self.llm_temperature_vision,
            "vision_fast": None,
            "compute_use": self.llm_temperature_compute_use,
            "image_gen": None,
        }
        top_p_map = {
            "fast": self.llm_top_p_fast,
            "standard": self.llm_top_p_standard,
            "deep": self.llm_top_p_deep,
            "vision": self.llm_top_p_vision,
            "vision_fast": None,
            "compute_use": self.llm_top_p_compute_use,
            "image_gen": None,
        }
        max_tokens_map = {
            "fast": self.llm_max_tokens_fast,
            "standard": self.llm_max_tokens_standard,
            "deep": self.llm_max_tokens_deep,
            "vision": self.llm_max_tokens_vision,
            "vision_fast": None,
            "compute_use": self.llm_max_tokens_compute_use,
            "image_gen": None,
        }
        # AD-835: per-tier system-prompt suffix (None = no per-tier suffix).
        suffix_map = {
            "fast": self.llm_system_prompt_suffix_fast,
            "standard": self.llm_system_prompt_suffix_standard,
            "deep": self.llm_system_prompt_suffix_deep,
            "vision": self.llm_system_prompt_suffix_vision,
        }
        return {
            "base_url": url_map.get(tier) or self.llm_base_url,
            "api_key": key_map.get(tier) if key_map.get(tier) is not None else self.llm_api_key,
            "model": model_map.get(tier, self.llm_model_standard),
            "timeout": timeout_map.get(tier) if timeout_map.get(tier) is not None else self.llm_timeout_seconds,
            "api_format": format_map.get(tier) or "openai",
            "temperature": temp_map.get(tier),   # None = use request default
            "top_p": top_p_map.get(tier),        # None = don't send
            "max_tokens": max_tokens_map.get(tier),  # None = use request default
            "system_prompt_suffix": suffix_map.get(tier),  # AD-835: None = no-op
        }

    # AD-739: Captain Card — operator self-card always-in-context.
    captain_card_enabled: bool = Field(
        default=True,
        description=(
            "AD-739: inject the Captain Card into CognitiveAgent system "
            "prompts. Default ON — the Card is a benign context anchor."
        ),
    )
    captain_card_path: str = Field(
        default="captain_card.json",
        description=(
            "AD-739: relative path under runtime.data_dir for the "
            "Captain Card JSON sidecar."
        ),
    )
    captain_card_max_tokens: int = Field(
        default=500,
        ge=100,
        le=1500,
        description=(
            "AD-739: token budget for the rendered Card text injected "
            "into system prompts. Approximated as max chars / 4. "
            "AD-1234: actually enforced now -- it was unread until then."
        ),
    )

    # AD-797 (Wave 197): minimum line count for a fenced code block to be
    # extracted as an artifact. Below this threshold, fenced blocks stay
    # inline in the chat scrollback. Default 40 — short snippets read
    # better inline; long files belong in the drawer.
    artifact_fenced_threshold_lines: int = Field(
        default=40,
        ge=10,
        description=(
            "AD-797: fenced code block line-count threshold for artifact "
            "extraction. Blocks shorter than this stay inline."
        ),
    )

    # BF-864 (#1273): master switch for the AD-272 decision cache.
    decision_cache_enabled: bool = Field(
        default=False,
        description=(
            "BF-864: whether CognitiveAgent.decide() may consult and populate "
            "the AD-272 in-memory decision cache. Default OFF, deliberately, "
            "and this is NOT the AD-1157 default-OFF-safety-control mistake: "
            "that rule governs controls which defend nothing while disabled. "
            "This is an optimisation, and its observable effect on the vessel "
            "today is exactly zero — _compute_cache_key hashed the whole "
            "observation dict, including a fresh uuid4 per cycle, so it scored "
            "0 hits across 21,243 cognitive-journal rows. BF-864 repairs the "
            "key; this flag stops that repair from arming the cache as a side "
            "effect, so OFF reproduces current production behaviour exactly. "
            "It stays off for a STRUCTURAL reason, not merely a temporal one: "
            "the prompt is not a function of the observation. Temporal "
            "awareness (_build_temporal_context stamps a live UTC clock), "
            "working memory, episodic recall and Oracle context are all read "
            "from agent and runtime state at prompt-assembly time and none "
            "appears in the observation, so no observation-derived key can "
            "capture what determined the answer. A hit would therefore serve a "
            "decision computed from different memory and different recall, not "
            "just a clock up to an hour stale (the AD-984d confabulation "
            "class). Enabling it requires either putting the prompt-affecting "
            "state into the key or accepting that risk — a decision to be "
            "taken deliberately, not one that should arrive silently inside a "
            "bugfix."
        ),
    )
    # Mid band is implicitly [low_trust_ceiling, high_trust_floor)


class NLGraphQueryConfig(BaseModel):
    """AD-691 v1: NL-to-Graph Query Service.

    Default-enabled (deviation from Wave-10 transitional-flag convention)
    because the service is a callable read-only aggregator with no automatic
    invocation; it is invisible at runtime until a caller invokes
    `runtime.nl_graph_query.query()`. Same precedent as
    `DiagnosticContextConfig` and `KnowledgeEdgesConfig`.
    """

    enabled: bool = True
    default_max_hops: int = 2
    default_limit: int = 10
    llm_tier: str = "standard"
    extraction_max_tokens: int = 600
    synthesis_max_tokens: int = 800

    @field_validator("default_max_hops")
    @classmethod
    def _hops_in_range(cls, v: int) -> int:
        if not 1 <= v <= 3:
            raise ValueError("default_max_hops must be in [1, 3]")
        return v

    @field_validator("default_limit")
    @classmethod
    def _limit_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("default_limit must be >= 1")
        return v


class MemoryConfig(BaseModel):
    """Episodic memory configuration."""

    collection_name: str = "probos_episodes"
    max_episodes: int = 100000
    # AD-1028: ContextAssembler seam + global token budget (default-OFF).
    attention: AttentionConfig = Field(default_factory=AttentionConfig)
    # AD-607e: Cross-shard recall access policy. PERMISSIVE preserves the
    # AD-462c cross-shard recall behavior verbatim. Opt-in tightening via
    # OWN_SHARD_ONLY or OWN_SHARD_PLUS_PUBLIC.
    access_policy: str = "permissive"
    relevance_threshold: float = 0.7
    # BF-134 / AD-593: Agent-scoped recall threshold.
    # MiniLM QA-trained model cosine similarity for question-vs-statement is typically 0.20-0.45.
    # 0.25 eliminates near-random associations while remaining generous for cross-topic recall.
    # Anchor confidence gate and composite score floor (AD-590) provide additional quality filtering.
    agent_recall_threshold: float = 0.25
    # BF-134: Minimum semantic similarity floor for FTS5 keyword-only hits.
    # Episodes found by keyword search but not semantic search get this
    # floor instead of 0.0, preventing keyword-relevant episodes from
    # being buried by the composite score formula.
    fts_keyword_semantic_floor: float = 0.2
    # AD-584: Embedding model and query reformulation
    embedding_model: str = "multi-qa-MiniLM-L6-cos-v1"
    query_reformulation_enabled: bool = True
    similarity_threshold: float = 0.6  # Semantic similarity threshold for recall/fuzzy lookup
    verify_content_hash: bool = True    # AD-541e: Verify episode hashes on recall
    eviction_audit_enabled: bool = True  # AD-541f: Append-only eviction audit trail
    # AD-1340: what dream pruning and capacity eviction do with an evicted
    # episode. "archive" moves it to episode_archive.db, out of recall;
    # "delete" restores the pre-AD-1340 hard delete. Erasure (AD-754) always
    # erases every copy, whatever this says.
    eviction_disposition: Literal["archive", "delete"] = "archive"
    # AD-820: shutdown consolidation budget. Old default was a hardcoded 2s
    # which is too tight when the dream cycle has real work to do; a partial
    # consolidation tears ChromaDB's HNSW index. Default raised to 30s so
    # normal shutdowns complete; operator can lower for fast-restart workflows.
    shutdown_consolidation_timeout_s: float = 30.0
    # BF-295 (#748): per-migration timeout for episodic-memory startup
    # migrations (BF-103, AD-570, AD-570b, AD-584, AD-605). Stuck or
    # CPU-bound migrations honest-degrade to a warning after this
    # ceiling and boot continues. Default 300s (5 min) — generous
    # enough for AD-605 enriched re-embed on a 10k-episode store on
    # CPU; operator can raise for very large stores or lower for
    # fast-restart workflows. Replaces the hardcoded 120.0 in
    # cognitive_services.py shipped with commit 44c80c70.
    migration_timeout_s: float = Field(
        default=300.0, ge=10.0, le=3600.0,
        description=(
            "BF-295 (#748): per-migration timeout in seconds for episodic-memory "
            "startup migrations. Stuck migrations honest-degrade after this "
            "ceiling. Default 300s; range 10s–3600s."
        ),
    )
    # AD-818 (#751): skip a migration's full-collection scan when its recorded
    # schema version matches. Default False (opt-in) for one release of bake
    # time; a grandchild AD flips it True.
    schema_version_tracking: bool = False
    # AD-988 (#932): surface *why* an episodic fragment was retrieved — the
    # dominant recall signal — on OracleResult.match_reason and in
    # query_formatted. Default False (opt-in): when off the Oracle is
    # byte-identical to pre-AD-988 (no match_reason set, no "why:" rendered).
    oracle_match_reason_enabled: bool = False
    # AD-825: max seconds to wait for write-holding background tasks
    # (dream monitor loop, episodic backup) to finish their current
    # operation before the AD-824 cancel sweep force-cancels them. Drain
    # is best-effort; cancel is the fallback. Default 30s mirrors
    # shutdown_consolidation_timeout_s. Operator can lower for
    # fast-restart workflows or raise for write-heavy snapshots.
    shutdown_drain_timeout_s: float = Field(
        default=30.0, ge=1.0, le=300.0,
        description=(
            "AD-825: max seconds to wait for write-holding tasks (dreaming, "
            "consolidation, episodic backup) to finish current operation "
            "before falling through to AD-824 cancel sweep."
        ),
    )
    # AD-1270f (P1.2): the two fixed shutdown waits, as bounded fields. Each
    # default is today's wait AND its maximum, so production timing is
    # unchanged and a config can only shorten a wait, never extend it. They stay
    # fixed waits rather than drains because the writers they cover expose no
    # in-flight signal to poll. Only the test runtime factory lowers them, for
    # its own teardown stop (tests/fixtures/runtime_factory.py). A before-
    # validator at the end of this class admits only a plain int or float:
    # pydantic's lax float coercion would turn a YAML or facade ``false`` into
    # 0.0 and silently skip the wait.
    shutdown_write_grace_s: float = Field(
        default=1.0, ge=0.0, le=1.0, allow_inf_nan=False,
        description=(
            "AD-435: seconds shutdown waits for in-flight database writes to "
            "finish. It runs after crew scheduling, confab probe scheduling "
            "and long-run admission have closed, and before the periodic "
            "flush is cancelled and the remaining write-holding services are "
            "quiesced. The default of 1.0 is the behaviour before this field "
            "existed and is also the maximum. The wait is fixed, not "
            "adaptive, because the writers it covers share no in-flight "
            "signal. Lowering it lets in-flight writes race teardown; 0.0 "
            "skips the wait but still yields once. Only an int or float is "
            "accepted, not a boolean or a string."
        ),
    )
    shutdown_dispatch_grace_s: float = Field(
        default=2.0, ge=0.0, le=2.0, allow_inf_nan=False,
        description=(
            "BF-296 Phase A: seconds shutdown waits, after it closes the "
            "intent bus to new dispatches and before consolidation starts, for "
            "already-admitted handlers and queue items to finish their writes. "
            "The default of 2.0 is the behaviour before this field existed and "
            "is also the maximum. The wait is fixed, not adaptive, because the "
            "writers it covers share no in-flight signal. Lowering it lets "
            "in-flight writes race teardown: that is the #771 concurrent-write "
            "hazard, which can tear the ChromaDB index and end in AD-820 "
            "consolidation_result=failed. Only an int or float is accepted, "
            "not a boolean or a string."
        ),
    )
    # AD-821: ChromaDB HNSW per-collection sync threshold.
    # Chroma's default is 1000 records before the HNSW index flushes to disk;
    # if the process dies before that window flushes, the unsynced batch is
    # lost and the on-disk index can drift from SQLite metadata. Lowering to
    # 64 caps the worst-case loss window at the cost of more frequent (but
    # smaller) flushes during heavy writes (dream consolidation). 64/32 is a
    # conservative midpoint; operators can raise for write-heavy workloads or
    # lower for fast-restart workflows. Cross-field cap (batch_size <= threshold/2)
    # is enforced at the use site in EpisodicMemory.start(), not via validator.
    hnsw_sync_threshold: int = Field(default=64, ge=4, le=10000)
    hnsw_batch_size: int = Field(default=32, ge=1, le=10000)
    # AD-823: daily uncompressed-tar snapshot of chroma's on-disk footprint.
    # Pairs with AD-822 (boot probe) + AD-819 (rebuild from ward room) as the
    # third-line recovery primitive when both chroma and ward room are gone.
    # Default-on because the storage cost is small (current chroma footprint
    # is ~10-50 MB) and the recovery upside is large. Retain 7 days by default;
    # operators on tight disks can lower to 1, paranoid operators can raise.
    backup_enabled: bool = True
    backup_retain_days: int = Field(default=7, ge=1, le=365)
    # AD-567b/AD-584c: Salience-weighted recall (rebalanced for QA-trained embeddings)
    recall_weights: dict[str, float] = {
        "semantic": 0.35,
        "keyword": 0.20,
        "trust": 0.10,
        "hebbian": 0.05,
        "recency": 0.15,
        "anchor": 0.15,
    }
    recall_convergence_bonus: float = 0.10  # AD-584c: bonus for multi-channel hits
    # AD-873: Composite recall reranking (Ebbinghaus strength × similarity ×
    # recency × importance). Off + neutral by default: with the flag False the
    # recall() path is byte-identical to semantic-only, and even when enabled,
    # all-zero weights reproduce semantic-only ordering (x**0 == 1). Defaults
    # are sensible non-zero weights so flipping the flag produces useful
    # behavior; operators tune per workload.
    recall_rerank_enabled: bool = False
    recall_rerank_weights: dict[str, float] = Field(
        default_factory=lambda: {
            "strength": 1.0,
            "recency": 0.5,
            "importance": 0.5,
            "affect": 0.0,  # AD-979f: affect axis; 0.0 -> term skipped (byte-identical)
        }
    )
    # AD-1037 (#986): capture affective-salience [0,1] onto Episode.affect_salience
    # at encoding via a deterministic store-time lexicon scorer (no LLM/network).
    # Default False -> store() never scores -> affect_salience stays 0.0 -> the
    # AD-979f rerank term (weight 0.0) is already skipped -> byte-identical. To use
    # it, ALSO set recall_rerank_weights["affect"] > 0 (both default-OFF).
    affect_capture_enabled: bool = False
    recall_temporal_match_weight: float = 0.25       # BF-147→BF-155: bonus for temporal cue match in score_recall()
    recall_temporal_mismatch_penalty: float = 0.15   # BF-155: penalty when query watch differs from episode watch
    # AD-979a: lower bound of the "weak" Feeling-of-Knowing band. A best recall
    # similarity in [weak_floor, relevance_threshold) is the invisible miss
    # (relevant-ish but below the confident-recall bar); below it is "none".
    recall_confidence_weak_floor: float = 0.45
    # AD-979c: hybrid dense+sparse retrieval. When enabled, recall fuses the
    # cosine ranking with the FTS5 keyword ranking via Reciprocal Rank Fusion so
    # a vocabulary-mismatched episode (below the cosine threshold but
    # keyword-present) is still surfaced. Default OFF -> byte-identical recall.
    hybrid_recall_enabled: bool = False
    hybrid_rrf_k: int = 60
    # AD-981a: emit the AD-979a Feeling-of-Knowing band (strong/weak/none) per
    # sovereign agent recall (recall_for_agent) as a structured log line, so a
    # live multi-agent session becomes a recall-calibration tool (the invisible
    # miss the crew flagged becomes observable). Default OFF -> zero overhead and
    # zero new log noise; the recalled episodes are byte-identical either way.
    recall_fok_logging_enabled: bool = False
    # AD-979f: classify each recall's RecallConfidence into a Tulving
    # remember/know/none type (recall_type). Default OFF -> recall_type stays ""
    # and the recalled episodes + confidence are byte-identical. Pairs with the
    # recall_rerank_weights["affect"] axis (also 0.0/off) as the AD-979f bundle.
    remember_know_typing_enabled: bool = False
    # AD-979d: distributed cross-agent associative recall. When enabled AND the
    # agent's own sovereign recall returns a WEAK Feeling-of-Knowing band (a
    # slow-gap / vocabulary-mismatch miss, never strong recall or genuine absence),
    # escalate to the single most-associated peer (Hebbian REL_SOCIAL) and surface
    # that peer's CONFIDENT recall with SECONDHAND provenance. Bounded to one peer,
    # in-process (single shared collection), refused under OWN_SHARD_ONLY. Default
    # OFF -> escalate_recall() returns [] -> byte-identical.
    cross_agent_recall_enabled: bool = False
    # AD-981b: surface the AD-981a Feeling-of-Knowing band for THIS query into
    # the agent's own response. When ON and the band for the live query is
    # weak/none, inject an honest-absence cue so a name-cued recall with nothing
    # recorded (the "Heidi"/misinformation case) is answered with "nothing
    # recorded" instead of an affirmation + invented provenance. Reuses the
    # AD-981a band (no recompute), at the cost of one extra sovereign probe per
    # recall when ON. Default OFF -> no probe, no cue -> byte-identical.
    recall_confidence_gating_enabled: bool = False
    # AD-979e: self-healing reconsolidation. Slice 1 = capture/persist ONLY — when
    # an old episode is reached via a query its original encoding did not surface,
    # record that successful access path as ADDITIVE episode metadata
    # (reconsol_access_paths_json), never content (AD-541b write-once intact),
    # never from a SECONDHAND/peer fragment (DIRECT-only). No recall READ of the
    # paths this slice (they stay inert). Default OFF + no live caller ->
    # byte-identical.
    reconsolidation_enabled: bool = False
    # AD-986b: transcript-grounded recall. Let a crew agent consult the canonical
    # chat transcript (the recording) for rooms it participated in, to ground a
    # recollection in what was actually said rather than guess. Sovereign-scoped
    # (only the agent's own rooms), bounded, rendered distinct from subjective
    # memory. Default OFF -> byte-identical recall (no transcript injected).
    transcript_grounded_recall_enabled: bool = False
    transcript_grounding_max_threads: int = 8
    transcript_grounding_max_chars: int = 1200
    # AD-986d: transcript lifecycle / retention purge. The canonical recording is
    # ground truth (and the contagion firewall for cross-agent recall), so it must
    # NOT persist forever. When > 0, rooms whose last activity is older than this
    # many days are purged (messages + thread row hard-deleted), leaving a small
    # tombstone so a participant who still HOLDS a subjective memory of the room is
    # honestly told "the recording was purged" rather than silently falling back to
    # its lossy recollection. Default 0 -> never auto-purge (opt-in); the reaper is
    # not even started. Pinned rooms are always exempt.
    transcript_retention_days: int = 0
    transcript_reaper_interval_seconds: int = 3600
    # AD-986a: group-episode enrichment — speaker attribution + reflection fidelity.
    # The AD-933a group-episode write stored the round-0 Captain trigger UNLABELED
    # ("[group chat] <text>") and capped the agent's own reflection at 240 chars, so
    # "who said what" was weak on recall and a substantive multi-paragraph reply's
    # payload was never indexed (the Counselor's 2026-06-13 feedback). When enabled:
    # prefix the trigger with its speaker, set AnchorFrame.trigger_agent, and index up
    # to ``group_reflection_max_chars`` of the agent's own reply. Default OFF ->
    # byte-identical group episodes.
    group_episode_enrichment_enabled: bool = False
    group_reflection_max_chars: int = 600
    # AD-987: visual<->conversational binding at capture. The conversation episode and
    # the frame the agent SAW are otherwise two disconnected streams (the Episode has
    # no visual field; the frame lives in a TTL-reaped VisionWorkingMemory ring). When
    # enabled, bind the replying agent's current VisionObservation.attachment_ref +
    # description into the episode's AnchorFrame at store time (content-addressable, so
    # the frame survives ring reaping) and index the description for integrated recall.
    # Default OFF -> AnchorFrame.visual_* stay "", episodes byte-identical.
    episode_visual_binding_enabled: bool = False
    # AD-1226: carry a content-addressable ref to a produced artifact in the
    # episode's outcome, render a one-line "what I produced" cue at recall, and
    # offer the read-only ``recall_artifact`` tool so the full text can be
    # re-read on demand instead of being carried in memory. Default-OFF: when
    # False every prompt this touches is byte-identical to today.
    recall_outcome_refs_enabled: bool = False
    # AD-601: TCM Temporal Context Model
    tcm_enabled: bool = True
    tcm_dimension: int = 16
    tcm_drift_rate: float = 0.95
    tcm_weight: float = 0.15
    tcm_fallback_watch_weight: float = 0.05
    recall_context_budget_chars: int = 4000  # ~4K char memory budget
    # AD-567c: Anchor confidence scoring
    anchor_dimension_weights: dict[str, float] = {
        "temporal": 0.25,
        "spatial": 0.25,
        "social": 0.25,
        "causal": 0.15,
        "evidential": 0.10,
    }
    anchor_confidence_gate: float = 0.3  # RPMS: suppress below this from default recall
    # AD-590: Composite score floor — filter marginal episodes from recall results.
    # Episodes with composite_score below this threshold are excluded regardless
    # of remaining budget. 0.0 = disabled (backward compatible).
    composite_score_floor: float = 0.35
    # AD-591: Quality-aware budget enforcement.
    # max_recall_episodes: hard cap on episodes returned per recall. 0 = use k*2 default.
    max_recall_episodes: int = 0
    # recall_quality_floor: stop adding episodes if mean composite would drop below this.
    # 0.0 = disabled (character budget only).
    recall_quality_floor: float = 0.40
    # AD-462c: Variable Recall Tiers
    recall_tiers: dict[str, dict[str, Any]] = {
        "basic": {
            "k": 3,
            "context_budget": 1500,
            "anchor_confidence_gate": 0.0,
            "composite_score_floor": 0.0,
            "max_recall_episodes": 0,
            "recall_quality_floor": 0.0,
            "use_salience_weights": False,
            "cross_department_anchors": False,
        },
        "enhanced": {
            "k": 5,
            "context_budget": 4000,
            "anchor_confidence_gate": 0.3,
            "composite_score_floor": 0.35,
            "max_recall_episodes": 0,
            "recall_quality_floor": 0.40,
            "use_salience_weights": True,
            "cross_department_anchors": False,
        },
        "full": {
            "k": 8,
            "context_budget": 6000,
            "anchor_confidence_gate": 0.3,
            "composite_score_floor": 0.35,
            "max_recall_episodes": 0,
            "recall_quality_floor": 0.40,
            "use_salience_weights": True,
            "cross_department_anchors": True,
        },
        "oracle": {
            "k": 10,
            "context_budget": 8000,
            "anchor_confidence_gate": 0.2,
            "composite_score_floor": 0.0,
            "max_recall_episodes": 0,
            "recall_quality_floor": 0.0,
            "use_salience_weights": True,
            "cross_department_anchors": True,
        },
    }

    @field_validator("access_policy")
    @classmethod
    def _validate_access_policy(cls, v: str) -> str:
        """AD-607e: Validate cross-shard access policy values."""
        valid = {"permissive", "own_shard_only", "own_shard_plus_public"}
        if v not in valid:
            raise ValueError(
                f"access_policy must be one of {sorted(valid)}; got {v!r}"
            )
        return v

    @field_validator(
        "shutdown_write_grace_s", "shutdown_dispatch_grace_s", mode="before",
    )
    @classmethod
    def _validate_shutdown_grace_type(cls, value: Any) -> Any:
        """AD-1270f: refuse pydantic's lax coercion of the two shutdown graces.

        Without this, a YAML or facade ``false`` becomes 0.0 (the wait is
        skipped), ``true`` becomes 1.0, and ``"0.5"`` or ``Decimal("0.5")``
        becomes 0.5, and each is then persisted. Only a plain ``int`` or
        ``float`` is accepted; the field's ge/le/allow_inf_nan bounds apply to
        it. ``startup.shutdown._grace_seconds`` re-checks at the read site.
        """
        if type(value) not in (int, float):
            raise ValueError(
                "must be a plain number (int or float), not "
                f"{type(value).__name__}"
            )
        return value


class PeerConfig(BaseModel):
    """Configuration for a single peer node."""

    node_id: str
    address: str  # e.g. "tcp://127.0.0.1:5556"
    avatar_telemetry_agent_ids: list[str] = Field(
        default_factory=list,
        max_length=32,
    )
    # AD-1198: the peer's ship signing PUBLIC key (base64 raw Ed25519, as the peer's
    # GET /api/identity/keys lists it under keys[].public_key), or empty. Inert unless
    # federation.peer_admission_enabled; then the peer must sign every envelope and its
    # key history must introduce this key with no re-inception after it.
    pinned_public_key: str = ""
    # AD-1198 slice 3a: the peer's main API base URL (http or https, with a host and no credentials,
    # query or fragment), or empty. Inert unless federation.peer_admission_enabled; then this ship
    # fetches the peer's attachments there with signed peer requests, never a bearer token.
    api_url: str = ""

    @field_validator("api_url")
    @classmethod
    def _validate_api_url(cls, value: str) -> str:
        """AD-1198: empty, or a plain http(s) base URL."""
        if not value:
            return value
        parts = urllib.parse.urlsplit(value)
        if parts.scheme not in ("http", "https") or not parts.hostname or "@" in parts.netloc or parts.query or parts.fragment:  # AD-1198 a plain http(s) base URL
            raise ValueError("api_url must be an http(s) URL with a host and no credentials, query or fragment")
        _ = parts.port  # ValueError for a port outside 0-65535, refused at parse time
        return value

    @field_validator("pinned_public_key")
    @classmethod
    def _validate_pinned_public_key(cls, value: str) -> str:
        """AD-1198: empty, or a base64 raw 32-byte Ed25519 public key."""
        if not value:
            return value
        from probos.substrate.device_pairing import decode_public_key

        decode_public_key(value)  # AD-1198 a pin is an Ed25519 public key
        return value

    @field_validator("avatar_telemetry_agent_ids", mode="before")
    @classmethod
    def _validate_avatar_telemetry_agent_ids(cls, value: Any) -> list[str]:
        if type(value) is not list:
            raise ValueError("avatar_telemetry_agent_ids must be a list")
        if list.__len__(value) > 32:
            raise ValueError(
                "avatar_telemetry_agent_ids must contain at most 32 agent IDs"
            )

        from probos.avatars.telemetry_frames import is_safe_avatar_agent_id

        seen: set[str] = set()
        for index in range(list.__len__(value)):
            agent_id = list.__getitem__(value, index)
            if not is_safe_avatar_agent_id(agent_id) or agent_id in seen:
                raise ValueError(
                    "avatar_telemetry_agent_ids must contain unique safe agent IDs"
                )
            seen.add(agent_id)
        return value


class BrowserToolConfig(BaseModel):
    """AD-706: BrowserTool (Computer Use via Playwright).

    Safety guidelines (verbatim from anthropics/claude-quickstarts/computer-use-demo, MIT):

    1. Use a dedicated virtual machine or container with minimal privileges to
       prevent direct system attacks or accidents.
    2. Avoid giving the model access to sensitive data, such as account login
       information, to prevent information theft.
    3. Limit internet access to an allowlist of domains to reduce exposure to
       malicious content.
    4. Ask a human to confirm decisions that may result in meaningful real-world
       consequences as well as any tasks requiring affirmative consent, such as
       accepting cookies, executing financial transactions, or agreeing to terms
       of service.

    Source: anthropics/claude-quickstarts/computer-use-demo, MIT-licensed.
    """

    enabled: bool = False  # Wave 10 convention #14: default-False on transitional flags
    headless: bool = True
    default_timeout_ms: int = 30000
    session_max_duration_seconds: int = 1800
    session_reaper_interval_seconds: int = 60

    # Network egress policy
    domain_allowlist: list[str] | None = None  # None = all allowed (subject to denylist)
    domain_denylist: list[str] = Field(default_factory=list)

    @staticmethod
    def trusted_agentic_domains() -> list[str]:
        """AD-1235: a starting allowlist for agentic coding and reference work.

        Not the shipped default -- ``domain_allowlist`` stays ``None`` so an
        existing deployment is not silently narrowed. This is the curated list
        an operator can adopt, and the reference vessel does.

        Chosen on one rule: a site an agent needs in order to do the work the
        Captain asks for, weighted toward sources whose content is authored
        rather than user-submitted. Prompt injection travels through page text,
        so a page an agent reads is a page that can address it. That argues for
        vendor documentation over forums, and it is why this list is short.

        BF-743's address floor applies underneath regardless: no entry here can
        reach loopback, a private range, or a non-HTTP scheme.
        """
        return [
            # Source hosting and package registries -- an agent that cannot
            # read a library's source or its published version is guessing.
            "github.com",
            "githubusercontent.com",     # raw.* and gist content
            "gitlab.com",
            "pypi.org",
            "pythonhosted.org",          # sdist/wheel downloads
            "npmjs.com",
            "crates.io",
            "nuget.org",
            "rubygems.org",
            "packagist.org",

            # First-party language and platform documentation.
            "python.org",
            "docs.rs",
            "readthedocs.io",
            "readthedocs.org",
            "developer.mozilla.org",
            # learn.microsoft.com, not microsoft.com: the rule above says
            # authored documentation, and the parent domain is mostly marketing
            # and sign-in pages.
            "learn.microsoft.com",
            "go.dev",  # already covers pkg.go.dev by suffix
            "rust-lang.org",
            "nodejs.org",
            "typescriptlang.org",
            "kubernetes.io",
            "docker.com",
            "postgresql.org",
            "sqlite.org",
            "nginx.org",
            "w3.org",
            "json-schema.org",
            "iana.org",

            # Agent and model ecosystem -- the protocols this ship speaks.
            "modelcontextprotocol.io",
            "docs.anthropic.com",
            "platform.openai.com",
            "huggingface.co",

            # Reference. Wikipedia and arXiv are user/author-submitted, so they
            # carry more injection surface than the rest; kept because refusing
            # them costs the Captain real answers, and the agent's own
            # confabulation guards apply to what it reads.
            "wikipedia.org",
            "arxiv.org",
            "stackoverflow.com",
            "stackexchange.com",
        ]

    # XGA screenshot scaling (Anthropic computer-use-demo discipline, MIT)
    screenshot_max_width: int = 1024
    screenshot_max_height: int = 768

    # Tier-3 confirmation policy
    require_confirmation_for_tier_3: bool = True
    confirmation_timeout_seconds: int = 300  # auto-deny if Captain doesn't ACK

    # Per-domain rate limiting (mirrors HttpFetchAgent)
    default_min_interval_seconds: float = 1.0

    # Per-action overrides
    per_action_timeout_ms: dict[str, int] = Field(default_factory=dict)

    # Tier-3 classification — host-suffix glob patterns that force Captain ACK.
    # Matched case-insensitively against the URL host via fnmatch.
    tier_3_domain_patterns: list[str] = Field(
        default_factory=lambda: [
            "*bank*",
            "*paypal*",
            "*stripe*",
            "*chase*",
            "*coinbase*",
            "*checkout*",
        ]
    )

    # AD-706d: LLM-driven tier classifier (default-OFF augmentation of the
    # rule-based classifier). When enabled, layered ON TOP of `classify_action`
    # via the companion function `classify_action_with_llm`. The LLM can only
    # UPGRADE risk, never DOWNGRADE — preserves the rule-based safety floor.
    llm_classifier_enabled: bool = Field(
        default=False,
        description=(
            "AD-706d: LLM-driven tier classifier for Browser Tool actions. "
            "Augments the rule-based classifier; default OFF."
        ),
    )
    llm_classifier_tier: str = Field(
        default="fast",
        description=(
            "AD-706d: LLM tier for classification calls. Fast is cheapest "
            "and adequate for tier classification."
        ),
    )
    llm_classifier_max_per_hour: int = Field(
        default=60,
        ge=0,
        description=(
            "AD-706d: per-runtime hourly cap on LLM classifier calls. "
            "0 disables. Reuses the AD-722a-1 VisionLLMRateLimit primitive "
            "under scope 'browser_action_classifier'."
        ),
    )
    llm_classifier_cache_ttl_seconds: int = Field(
        default=300,
        ge=0,
        description=(
            "AD-706d: in-memory cache TTL for identical (action, url-prefix, "
            "element-text, page-title) tuples. 0 disables caching."
        ),
    )

    # AD-706c-2: coordinate-aware compute_use trust budget (Guard #10).
    compute_use_max_consecutive_autonomous_actions: int = Field(
        default=5,
        ge=0,
        le=20,
        description=(
            "AD-706c-2: per-session cap on consecutive ``compute_use_click`` "
            "actions without a Captain ACK. Resets on any tier-3 ACK signal. "
            "0 disables compute_use entirely."
        ),
    )
    compute_use_max_per_session: int = Field(
        default=50,
        ge=0,
        le=500,
        description=(
            "AD-706c-2: per-session hard cap on total ``compute_use_click`` "
            "calls. Independent of the consecutive-autonomous cap. 0 disables."
        ),
    )

    # AD-706a: Captain-watch MJPEG streaming bridge.
    streaming_enabled: bool = Field(
        default=False,
        description="AD-706a: enable MJPEG-over-HTTP Captain-watch streaming. Default-OFF (Wave 10 convention #14).",
    )
    streaming_fps: int = Field(
        default=4,
        ge=1,
        le=15,
        description="AD-706a: frames-per-second for MJPEG streaming. Higher fps quickly overwhelms localhost.",
    )
    streaming_jpeg_quality: int = Field(
        default=60,
        ge=20,
        le=95,
        description="AD-706a: JPEG quality (Playwright page.screenshot quality param).",
    )
    streaming_max_concurrent_viewers: int = Field(
        default=4,
        ge=1,
        le=16,
        description="AD-706a: per-runtime cap on concurrent Captain-watch viewer slots.",
    )

    # AD-706b: Browser session video recording (Playwright record_video_dir).
    recording_enabled: bool = Field(
        default=False,
        description="AD-706b: enable Playwright record_video_dir on each BrowserSession. Default-OFF.",
    )
    recording_dir: str = Field(
        default="data/browser-sessions",
        description="AD-706b: directory tree where session subdirs (and .webm files) are written.",
    )
    recording_retention_days: int = Field(
        default=7,
        ge=1,
        le=365,
        description="AD-706b: delete recordings older than this many days.",
    )
    recording_reaper_interval_seconds: int = Field(
        default=3600,
        ge=60,
        le=86400,
        description="AD-706b: sleep interval between recording-reaper sweeps.",
    )
    recording_max_size_mb_per_session: int = Field(
        default=500,
        ge=10,
        le=5000,
        description="AD-706b: per-session size cap (MB); oldest webm files deleted when exceeded.",
    )

    # AD-1052b: BRIDGE mode — connect to an EXTERNAL user-launched browser over
    # CDP. SEPARATE, higher-risk gate from `enabled` (driving the user's real
    # logged-in browser). Default-OFF (Wave 10 convention #14). Bridge requires
    # BOTH enabled=True (the tool is wired at all) AND bridge_enabled=True.
    bridge_enabled: bool = Field(
        default=False,
        description=(
            "AD-1052b: enable BRIDGE mode (connect_over_cdp to an external "
            "user-launched Chrome). Higher-risk than headless; default OFF."
        ),
    )
    bridge_allowed_hosts: list[str] = Field(
        default_factory=lambda: ["127.0.0.1", "localhost", "[::1]"],
        description=(
            "AD-1052b: SSRF allowlist — the CDP endpoint host must match one of "
            "these (case-insensitive exact match). Refuses arbitrary remote CDP "
            "endpoints (exfil/SSRF guard). Localhost-only by default."
        ),
    )

    # AD-1052c: INPUT-FORWARDING — the human DRIVES the shared browser (clicks +
    # types on the AD-706a watch canvas, forwarded to the live page). SEPARATE,
    # higher-risk gate from `enabled`/`streaming_enabled`. Default-OFF.
    input_forwarding_enabled: bool = Field(
        default=False,
        description=(
            "AD-1052c: enable forwarding human pointer/keyboard input from the "
            "HXI watch canvas to the live browser page. Higher-risk (the human "
            "drives the shared/real browser); default OFF."
        ),
    )
    # AD-1052c: viewport-mapping FALLBACK ONLY. Consulted by forward_input when
    # page.viewport_size is None (e.g. a connect_over_cdp bridge page). NOT wired
    # into new_context() — launched/watch/bridge behavior stays byte-identical.
    viewport_width: int = Field(
        default=1280, ge=1, le=16384,
        description="AD-1052c: viewport width (CSS px) fallback for normalized-coord mapping when page.viewport_size is None.",
    )
    viewport_height: int = Field(
        default=720, ge=1, le=16384,
        description="AD-1052c: viewport height (CSS px) fallback for normalized-coord mapping when page.viewport_size is None.",
    )

    # AD-706f: credential vault (encrypted-at-rest). Default-OFF gate.
    credential_vault: CredentialVaultConfig = Field(
        default_factory=CredentialVaultConfig,
        description="AD-706f: nested credential vault config; default-OFF.",
    )

    # AD-745: action dispatch from DM replies. Default-OFF (Wave 10 convention #14).
    action_dispatch_enabled: bool = Field(
        default=False,
        description=(
            "AD-745: master switch for parsing [ACTION: ...] markers in DM "
            "replies and dispatching them to BrowserTool. Default OFF."
        ),
    )
    action_dispatch_max_consecutive_autonomous: int = Field(
        default=5, ge=0, le=20,
        description=(
            "AD-745: consecutive tier-1/2 dispatched actions before forcing "
            "tier-3 Captain confirm. Reuses AD-706c-2 Guard #10 trust-budget "
            "pattern across all action verbs (not just compute_use_click)."
        ),
    )
    action_dispatch_max_per_dm_turn: int = Field(
        default=1, ge=1, le=10,
        description=(
            "AD-745 v1: single action per DM reply. >1 reserved for "
            "AD-745-6 multi-step plans (forward marker)."
        ),
    )
    action_dispatch_ack_timeout_seconds: int = Field(
        default=60, ge=5, le=600,
        description=(
            "AD-745: tier-2 ACK timeout. Honest-degrade to TIMED_OUT after "
            "this many seconds without Captain ack. Tier-3 confirms NEVER "
            "time out (Captain decision required)."
        ),
    )
    destructive_url_patterns: list[str] = Field(
        default_factory=lambda: [
            "*/checkout*", "*/payment*", "*/billing*",
            "*/auth/*", "*/login*", "*/oauth*",
            "*/admin/*", "*/settings/account*",
            "*/delete*", "*/destroy*",
        ],
        description=(
            "AD-745: fnmatch patterns. URLs matching any pattern force ALL "
            "action verbs to tier-3 (Captain ACK every call)."
        ),
    )


class AvatarsConfig(BaseModel):
    """AD-721: 3D crew avatars (VRM popout)."""

    enabled: bool = True                                   # BF #536: default-on per Captain confirmation; parametric fallback is license-safe
    avatars_dir: str = "data/avatars"
    max_vrm_size_bytes: int = 25 * 1024 * 1024             # 25 MB hard cap
    fallback_to_parametric_on_error: bool = True
    # AD-721i: headless Blender renderer (operator brings the binary).
    blender_path: str = ""                                 # "" = search PATH via shutil.which("blender")
    blender_render_timeout_s: int = 180
    dsl_drafts_dir: str = "data/avatars/.drafts"
    # Wave 10 convention #14: transitional flag default-False; flip in a
    # follow-up AD once the renderer is exercised end-to-end.
    renderer_enabled: bool = False
    # Captain ruling 2026-05-09: capsule fallback default-on so v1 is end-to-end
    # without requiring operator-supplied base meshes.
    procedural_base_mesh_fallback: bool = True
    # AD-721d-1: how many revision iterations before the Captain MUST approve
    # or reject. Iteration 1 = initial proposal; iterations 2..N are
    # revisions. Bounded 1..10 to keep LLM cost predictable.
    max_proposal_iterations: int = 3

    # AD-721g: per-rank baseline VRM filenames resolved under
    # ``<avatars_dir>/_baselines/``. Empty string per rank → no tier baseline;
    # resolver falls back to seed profile then parametric. License-clean:
    # no avatar bytes ship in the repo.
    baseline_vrms: BaselineVRMManifest = Field(
        default_factory=BaselineVRMManifest,
        description=(
            "AD-721g: per-rank baseline VRM filenames. Each entry is a bare "
            "filename resolved under ``<avatars_dir>/_baselines/<filename>``. "
            "Empty string disables the tier baseline."
        ),
    )

    # AD-721d-4: optional disk-sidecar path for the per-agent proposal
    # history. When None, defaults to ``<data_dir>/proposal_history.json``.
    proposal_history_path: str | None = Field(
        default=None,
        description=(
            "AD-721d-4: filesystem path for the per-agent DSL proposal "
            "history JSON sidecar. When None, defaults to "
            "``<runtime.data_dir>/proposal_history.json``."
        ),
    )

    # AD-720d-2.1: optional disk-sidecar path for vision-capability proposal
    # history. When None, defaults to ``<data_dir>/vision_proposal_history.json``.
    vision_proposal_history_path: str | None = Field(
        default=None,
        description=(
            "AD-720d-2.1: filesystem path for the vision-capability "
            "proposal-history JSON sidecar."
        ),
    )

    # AD-722a-1: vision-LLM intent-divergence gating (default-OFF transitional).
    vision_intent_divergence_enabled: bool = Field(
        default=False,
        description=(
            "AD-722a-1: enable vision-LLM intent-vs-render divergence "
            "detection. Default-OFF until AD-721i backend renderer ref "
            "lookup is stable."
        ),
    )
    vision_intent_divergence_max_per_hour_per_agent: int = Field(
        default=3,
        description=(
            "AD-722a-1: per-agent hourly call cap for vision-LLM intent "
            "divergence (aligns with AD-728 cost ceiling)."
        ),
    )

    # AD-722e-2: vision-LLM self-render verification (default-OFF transitional).
    self_render_verify_enabled: bool = Field(
        default=False,
        description=(
            "AD-722e-2: enable vision-LLM digital-vs-render coherence "
            "verification. Default-OFF until AD-721i backend renderer "
            "ref lookup is stable."
        ),
    )
    self_render_verify_max_per_hour_per_agent: int = Field(
        default=3,
        description=(
            "AD-722e-2: per-agent hourly call cap for vision-LLM "
            "self-render verification (aligns with AD-728 cost ceiling)."
        ),
    )

    # AD-728: vision-LLM render-coherence mirror (default-OFF transitional).
    render_verification_enabled: bool = Field(
        default=False,
        description=(
            "AD-728: vision-LLM render-coherence mirror. Default OFF "
            "until AD-721i backend renderer is stable."
        ),
    )
    render_verification_max_per_hour_per_agent: int = Field(
        default=3,
        ge=0,
        description=(
            "AD-728: per-agent hourly cap for render-verification vision "
            "calls. 0 disables. Shares the AD-722a-1 VisionLLMRateLimit "
            "primitive under scope 'render_verification'."
        ),
    )
    render_verification_followup_enabled: bool = Field(
        default=False,
        description=(
            "AD-728: when True, an AD-722a-1 intent-divergence observation "
            "triggers a render-coherence mirror call with "
            "trigger='divergence_followup'. Default OFF; flip after AD-728 "
            "RENDER_DIVERGENCE_OBSERVED telemetry is stable."
        ),
    )

    # AD-728c: agent-initiated render self-check (default-OFF transitional).
    render_self_check_enabled: bool = Field(
        default=False,
        description=(
            "AD-728c: flip agent_initiated_stub trigger from hard-reject to "
            "a gated, rate-limited self-check. Default OFF; flip after "
            "AD-728 telemetry confirms vision-tier cost is bounded."
        ),
    )
    render_self_check_max_per_hour_per_agent: int = Field(
        default=3,
        ge=0,
        description=(
            "AD-728c: per-agent hourly cap for agent-initiated render "
            "self-checks. Applies when the agent is NOT in an active "
            "conversation. 0 disables. Uses the AD-722a-1 "
            "VisionLLMRateLimit primitive under scope "
            "'render_self_check_hour'."
        ),
    )
    render_self_check_max_per_active_conversation: int = Field(
        default=2,
        ge=0,
        description=(
            "AD-728c: per-agent budget within a single active conversation "
            "window. Pattern: 'before reply + 1 mid-conversation'. Applies "
            "INSTEAD OF the hourly budget while the agent is in an active "
            "conversation. 0 disables self-check during active conversations."
        ),
    )
    render_self_check_active_window_seconds: int = Field(
        default=600,
        ge=0,
        description=(
            "AD-728c: seconds since the agent's last reply emission to "
            "consider it 'in an active conversation' for self-check budget "
            "selection. Default 600s = 10 minutes. Uses CognitiveAgent."
            "last_reply_emitted_at (AD-722)."
        ),
    )

    # AD-740: affect-vs-intent drift trend over recent divergence history.
    # Summarises the existing AD-722a-5 ring buffer; pure read-only.
    affect_drift_default_window: int = Field(
        default=8,
        ge=2,
        le=128,
        description=(
            "AD-740: default window size (most recent N divergence entries) "
            "for affect-vs-intent drift trend summary. Operators may pass "
            "an explicit ``window`` to ``get_affect_drift`` to override."
        ),
    )
    affect_drift_threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description=(
            "AD-740: match-score threshold below which an entry counts as "
            "a 'divergent' turn in the drift summary. Default 0.7 mirrors "
            "the conservative end of the AD-722a divergence band."
        ),
    )

    # AD-730-3: agent image generation in DM replies.
    image_gen_enabled: bool = Field(
        default=False,
        description=(
            "AD-730-3: master switch for agent image generation via "
            "[GEN_IMAGE ...] bracket marker. Default OFF (transitional). "
            "Requires CognitiveConfig.llm_base_url_image_gen to be set."
        ),
    )
    image_gen_max_prompt_chars: int = Field(
        default=512,
        ge=8,
        le=4000,
        description=(
            "AD-730-3: hard cap on the [GEN_IMAGE ...] prompt length. "
            "Markers exceeding this are silently stripped and a single "
            "WARNING is logged."
        ),
    )
    image_gen_wellness_review_required: bool = Field(
        default=True,
        description=(
            "AD-730-3: when True, the FIRST image_gen invocation per "
            "agent per process triggers a Counselor wellness review log "
            "entry (AD-727 governance pattern). Subsequent invocations "
            "by the same agent skip the review until process restart."
        ),
    )
    image_gen_max_image_bytes: int = Field(
        default=4 * 1024 * 1024,
        ge=64 * 1024,
        le=25 * 1024 * 1024,
        description=(
            "AD-730-3: per-image size cap on bytes written to "
            "AttachmentStore. Defense in depth alongside the upstream "
            "API's own limits."
        ),
    )
    image_gen_mime: str = Field(
        default="image/png",
        description=(
            "AD-730-3: declared MIME for stored images. PNG is OpenAI's "
            "default. Operator may set to image/jpeg if their endpoint "
            "returns JPEG."
        ),
    )

    # AD-729: peer avatar perception governance contract (default-OFF
    # transitional). Capability stays OFF until AD-729a Standing Orders ship
    # and AD-729b certification grades at least one officer.
    peer_perception_enabled: bool = Field(
        default=False,
        description=(
            "AD-729: peer avatar perception capability. Default OFF until "
            "AD-729a Standing Orders ship and AD-729b certification grades "
            "at least one officer."
        ),
    )
    peer_observation_decay_seconds: int = Field(
        default=86400 * 7,
        ge=3600,
        description=(
            "AD-729: impression decay window in seconds. Observations older "
            "than this are filtered from composite impressions."
        ),
    )
    peer_observation_max_per_pair_per_thread: int = Field(
        default=1,
        ge=0,
        description=(
            "AD-729: mechanical floor — max observations per (observer, "
            "observed) pair per WR thread. 0 disables capability entirely."
        ),
    )

    # AD-722a-6: peer perception of intent-vs-presentation divergence
    # (default-OFF transitional; consumer of AD-722a-1 + AD-729).
    cross_agent_divergence_observation_enabled: bool = Field(
        default=False,
        description=(
            "AD-722a-6: peer perception of intent-vs-presentation. Default "
            "OFF; requires peer_perception_enabled True AND AD-729a "
            "Standing Orders shipped before being flipped."
        ),
    )

    # AD-721f: Cognitive Canvas VRM avatar rendering (default-OFF
    # transitional). When enabled, agents within ``canvas_vrm_lod_distance``
    # render as VRMs (capped at ``canvas_max_concurrent_vrms`` simultaneous);
    # remaining agents stay on the orb instanced-mesh path.
    canvas_render_vrm_avatars: bool = Field(
        default=False,
        description=(
            "AD-721f: render registered VRMs in the Cognitive Canvas at "
            "canvas scale for agents within the LOD distance threshold. "
            "Default OFF -- operators with low-end GPUs keep the orb-only "
            "path."
        ),
    )
    canvas_max_concurrent_vrms: int = Field(
        default=12,
        ge=0,
        le=64,
        description=(
            "AD-721f: max VRMs rendered simultaneously in the canvas. "
            "Agents beyond this count fall back to orb instances."
        ),
    )
    canvas_vrm_lod_distance: float = Field(
        default=15.0,
        gt=0.0,
        description=(
            "AD-721f: camera-distance threshold (world units) under which "
            "agents render as VRMs. Beyond this distance, the orb path is "
            "used."
        ),
    )

    # AD-721e: skeletal animation library (Quaternius CC0 default; Mixamo
    # REJECTED per AD-721i-1). Operator runs scripts/animations-fetch.ps1 to
    # populate ``animations_dir``; clips are SHA-256 integrity-checked at
    # manifest registration time.
    animations_dir: str = Field(
        default="data/avatars/animations",
        description=(
            "AD-721e: directory of operator-installed CC0/MIT animation "
            "clips. Gitignored; operator-fetched via "
            "scripts/animations-fetch.ps1."
        ),
    )
    animations_enabled: bool = Field(
        default=False,
        description=(
            "AD-721e: enable AnimationMixer playback in CrewVRM. Default "
            "OFF -- operators without animations installed keep the "
            "procedural idle fallback."
        ),
    )

    # AD-743: adaptive conversational pacing for active 1:1 DMs.
    pacing_enabled: bool = Field(
        default=False,
        description=(
            "AD-743: enable [FOLLOW_UP delay reason] marker parsing and "
            "the ConversationPacingScheduler runtime service. Default "
            "OFF transitional flag (convention #14) — existing turn-"
            "taking DM behavior is bit-for-bit preserved when disabled."
        ),
    )
    pacing_max_followups_per_active_conversation: int = Field(
        default=2,
        ge=0,
        le=10,
        description=(
            "AD-743: per-conversation cap on synthesized follow-ups "
            "before the active window resets."
        ),
    )
    pacing_max_followups_per_hour_per_agent: int = Field(
        default=6,
        ge=0,
        le=60,
        description=(
            "AD-743: rolling 1h ceiling on follow-ups per agent across "
            "all conversations (safety cap)."
        ),
    )
    pacing_active_window_seconds: int = Field(
        default=600,
        ge=60,
        le=3600,
        description=(
            "AD-743: silence threshold beyond which a conversation is "
            "considered inactive and the per-conversation budget resets."
        ),
    )
    pacing_min_delay_seconds: int = Field(
        default=1,
        ge=1,
        le=60,
        description=(
            "AD-743: minimum allowed delay for a [FOLLOW_UP] marker. "
            "Markers below this floor are stripped and discarded."
        ),
    )
    pacing_max_delay_seconds: int = Field(
        default=300,
        ge=1,
        le=900,
        description=(
            "AD-743: maximum allowed delay for a [FOLLOW_UP] marker. "
            "Markers above this ceiling are stripped and discarded."
        ),
    )

    @field_validator("max_proposal_iterations")
    @classmethod
    def _bound_max_proposal_iterations(cls, v: int) -> int:
        if not 1 <= v <= 10:
            raise ValueError(
                f"max_proposal_iterations must be 1 ≤ v ≤ 10, got {v}"
            )
        return v


class SamplingRatesConfig(BaseModel):
    """AD-722f: per-agent avatar-telemetry sampling rates (3 tiers).

    Driven by ``runtime.avatar_sampling_state`` state machine. All three
    fields default — ``SamplingRatesConfig()`` MUST succeed. Operator
    overrides via system.yaml. Validators clamp to a safety floor (250 ms)
    to prevent UI/backend hammering — same floor as ``polling_interval_ms``.
    """

    high_ms: int = 250      # DM in flight, popout open (forward marker — Wave 142)
    normal_ms: int = 2000   # Chain reasoning active
    low_ms: int = 10000     # Idle / WR posting / default

    @field_validator("high_ms", "normal_ms", "low_ms")
    @classmethod
    def _bound_rate(cls, v: int) -> int:
        if v < 250:
            raise ValueError(
                f"sampling-rate field must be >= 250 to prevent UI hammering, got {v}"
            )
        from probos.avatars.telemetry_frames import MAX_AVATAR_SAMPLING_RATE_MS

        if v > MAX_AVATAR_SAMPLING_RATE_MS:
            raise ValueError(
                "sampling-rate field must be <= "
                f"{MAX_AVATAR_SAMPLING_RATE_MS} for federation wire "
                f"representation, got {v}"
            )
        return v

    @model_validator(mode="after")
    def _check_ordering(self) -> "SamplingRatesConfig":
        if not (self.high_ms <= self.normal_ms <= self.low_ms):
            raise ValueError(
                f"sampling rates must satisfy high_ms <= normal_ms <= low_ms; "
                f"got high={self.high_ms}, normal={self.normal_ms}, low={self.low_ms}"
            )
        return self


class AvatarTelemetryConfig(BaseModel):
    """AD-722: agent-observable avatar telemetry channel.

    Read-only telemetry — exposes the agent's own avatar state via a
    snapshot dataclass. v1 is poll-only (HTTP + in-process method on
    ``CognitiveAgent``); push (WebSocket) is forward marker AD-722b.

    AD-722f added per-agent adaptive sampling (``sampling_rates`` field
    + ``runtime.avatar_sampling_state`` state machine). The legacy
    ``polling_interval_ms`` field is retained as a UI hint (consumed
    directly by ``SelfImageTab.tsx``); Wave 142's WS push channel will
    collapse the two surfaces.

    All fields default — ``AvatarTelemetryConfig()`` MUST succeed.
    """

    enabled: bool = True
    inject_into_agent_context: bool = False  # Feature-gated; default OFF.
    mouth_active_window_seconds: float = 3.0
    polling_interval_ms: int = 2000          # AD-722 — UI hint, not backend-driven.
    sampling_rates: SamplingRatesConfig = Field(default_factory=SamplingRatesConfig)  # AD-722f
    max_connections_per_agent: int = 4       # AD-722b — WS popout connections per agent
    # AD-722a: intent-vs-presentation divergence detector.
    # Default OFF — operator opt-in for token cost (~10 prompt + ~5 reply
    # tokens per DM cycle). When True, the LLM is instructed to append
    # ``<intent emotion=...>`` to every DM reply, the server parses + strips
    # it, and divergence drives trust + Hebbian updates.
    divergence_detection: bool = False
    divergence_negative_threshold: float = 0.3   # |magnitude| > this fires NEGATIVE trust delta (output diverged AWAY)
    divergence_positive_threshold: float = 0.5   # |magnitude| > this fires POSITIVE trust delta (output exceeded SAME direction; higher bar)
    divergence_negative_weight: float = 0.4   # Output diverged AWAY (asymmetric heavier)
    divergence_positive_weight: float = 0.1   # Output exceeded same direction (soft inform)
    # AD-722a-5: in-memory ring buffer for the divergence history surface.
    # Volatile (restart wipes). Per-agent. Size 0 disables history capture
    # entirely (the surface degrades to an empty list + 0% aggregate).
    divergence_history_size: int = 100
    # AD-722a-5: window walked by the aggregate-metric calculation.
    # Clamped at read time to min(window, len(history)).
    divergence_aggregate_window: int = 50
    # AD-722a-4: auto-correction loop on high-magnitude divergence.
    # Default OFF — INVERTS the AD-727 rule #1 read-only contract for the
    # MODULATION path (aesthetic judgment influences prosody output).
    # Carve-out is intentionally narrow: re-modulation does NOT rewrite
    # response_text; only the prosody parameters consumed by TTS change.
    auto_correct_enabled: bool = False
    # Magnitude above which a re-modulation attempt fires. Higher than
    # divergence_negative_threshold (0.3) to avoid retry storms on mild
    # misses. Operator can tune downward at their own risk.
    auto_correct_threshold: float = 0.6
    # Per-utterance budget. Set to 0 to disable corrections without flipping
    # auto_correct_enabled (useful for A/B comparison runs).
    max_corrections_per_utterance: int = 1
    # Multiplicative factor applied to Piper noise_scale during correction.
    # Higher noise = more prosodic variation; correction nudges TOWARD the
    # intended emotion's expressive profile (verified by AD-738e-1 deltas).
    correction_noise_factor: float = 1.15
    # Multiplicative factor applied to Piper length_scale during correction.
    # Lower length = faster speech; correction profile mirrors AD-738e-1's
    # excited (faster) vs. concerned (slower) intent direction.
    correction_length_factor: float = 0.92
    # AD-722c: append-only JSONL persistence under {history_dir}/<agent_id>.jsonl.
    # Operator opt-out via history_enabled=False. Retention is enforced lazily
    # at query time (rows older than now - history_retention_days are
    # filtered out; on-disk pruning is deferred to AD-722c-1 forward marker).
    history_enabled: bool = True
    history_retention_days: int = 30
    history_dir: str = "data/avatar_telemetry"
    # AD-722d: auto-write significant telemetry events to Ship's Records.
    # Default OFF — Records is a durable git-backed ledger; the Captain
    # opts in. v1 vocabulary covers three event names; unknown event
    # names in records_significant_events are silently ignored.
    records_auto_write_enabled: bool = False
    records_throttle_seconds: int = 3600           # max 1 Records entry per agent per hour
    records_significant_events: list[str] = Field(
        default_factory=lambda: [
            "emotion_divergence_high",
            "working_state_transition_to_blocked",
            "sustained_silence",
        ],
    )
    sustained_silence_seconds: int = 1800          # 30 min
    # AD-722b-3: WS frame diffing. Default ON — pure additive perf win.
    # Disable to revert to AD-722b's always-full-snapshot behavior.
    ws_diff_enabled: bool = True
    # Relative-change threshold for numeric fields. Below this, the field
    # is treated as unchanged for diff purposes (frame is suppressed if
    # all numeric deltas are sub-threshold AND no non-numeric changes).
    ws_diff_threshold: float = 0.05
    # Send a full snapshot every N publish-loop wakes regardless of diff,
    # so late-arriving subscribers and any browser that missed a diff
    # reconcile. Set to 1 to disable diff entirely (behaves as full).
    ws_full_snapshot_every_n: int = 10
    # AD-722b-4: fleet-level telemetry stream — one WS, fan-out by agent_id.
    # Default-ON: zero behavior change for operators because no UI consumer
    # ships in v1; setting False mutes the endpoint (returns 1008 close).
    fleet_stream_enabled: bool = True

    @field_validator("mouth_active_window_seconds")
    @classmethod
    def _bound_mouth_window(cls, v: float) -> float:
        if v <= 0:
            raise ValueError(f"mouth_active_window_seconds must be > 0, got {v}")
        return v

    @field_validator("polling_interval_ms")
    @classmethod
    def _bound_polling(cls, v: int) -> int:
        if v < 250:
            raise ValueError(f"polling_interval_ms must be >= 250 to prevent UI hammering, got {v}")
        return v

    @field_validator("max_connections_per_agent")
    @classmethod
    def _bound_max_connections(cls, v: int) -> int:
        if v < 1:
            raise ValueError(
                f"max_connections_per_agent must be >= 1, got {v}"
            )
        return v

    @field_validator(
        "divergence_negative_threshold",
        "divergence_positive_threshold",
        "divergence_negative_weight",
        "divergence_positive_weight",
    )
    @classmethod
    def _bound_divergence_weights(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError(
                f"divergence weight/threshold fields must be in [0.0, 1.0], got {v}"
            )
        return v

    @field_validator("divergence_history_size", "divergence_aggregate_window")
    @classmethod
    def _bound_divergence_history_counts(cls, v: int) -> int:
        if v < 0:
            raise ValueError(
                f"divergence_history_size / divergence_aggregate_window must be >= 0, got {v}"
            )
        return v

    @field_validator("history_retention_days")
    @classmethod
    def _bound_history_retention_days(cls, v: int) -> int:
        if v < 1:
            raise ValueError(
                f"history_retention_days must be >= 1, got {v}"
            )
        return v

    @field_validator("records_throttle_seconds")
    @classmethod
    def _bound_records_throttle_seconds(cls, v: int) -> int:
        if v < 1:
            raise ValueError(
                f"records_throttle_seconds must be >= 1, got {v}"
            )
        return v

    @field_validator("sustained_silence_seconds")
    @classmethod
    def _bound_sustained_silence_seconds(cls, v: int) -> int:
        if v < 60:
            raise ValueError(
                f"sustained_silence_seconds must be >= 60, got {v}"
            )
        return v

    @field_validator("ws_diff_threshold")
    @classmethod
    def _bound_ws_diff_threshold(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError(
                f"ws_diff_threshold must be in [0.0, 1.0], got {v}"
            )
        return v

    @field_validator("ws_full_snapshot_every_n")
    @classmethod
    def _bound_ws_full_snapshot_every_n(cls, v: int) -> int:
        if v < 1:
            raise ValueError(
                f"ws_full_snapshot_every_n must be >= 1, got {v}"
            )
        return v


class CloudPickersConfig(BaseModel):
    """AD-720c: cloud file picker config (OAuth-bound). Default OFF."""

    enabled: bool = Field(default=False, description="AD-720c master switch.")
    max_file_size_bytes: int = Field(default=50_000_000, ge=1)
    state_ttl_seconds: int = Field(
        default=300,
        ge=30,
        description="AD-720c: CSRF state-token TTL (seconds).",
    )
    google_drive: CloudPickerProviderConfig = Field(
        default_factory=CloudPickerProviderConfig
    )
    onedrive: CloudPickerProviderConfig = Field(
        default_factory=CloudPickerProviderConfig
    )
    dropbox: CloudPickerProviderConfig = Field(
        default_factory=CloudPickerProviderConfig
    )


class PerceptionConfig(BaseModel):
    """AD-733: visual sensor input from operator-side capture devices."""

    enabled: bool = False
    """Master switch for the entire perception subsystem."""

    camera: CameraStreamConfig = Field(default_factory=CameraStreamConfig)

    # AD-733-2: screen-source sub-block. Mirrors camera.* shape; default-OFF.
    screen: ScreenStreamConfig = Field(default_factory=ScreenStreamConfig)

    # AD-744: master switch for the Captain-initiated "Share to agent"
    # surface. Default-ON is safe: the underlying getDisplayMedia API
    # requires a fresh browser-prompt consent on every click; this toggle
    # exists for operators who want to disable the surface entirely
    # (e.g. kiosk mode).
    explicit_share_enabled: bool = Field(default=True,
        description=(
            "AD-744: master switch for Captain-initiated 'Share to agent' "
            "shortcuts. Default-ON because getDisplayMedia requires a fresh "
            "browser-prompt consent on every invocation; toggle off for "
            "kiosk mode."
        ),
    )

    camera_max_fps_server: int = Field(default=4, ge=1, le=10,
        description="Server-side hard cap on frame ingestion rate per session.",
    )

    # AD-733-2: server-side fps cap on screen frames. Independent bucket
    # from camera_max_fps_server — operator can throttle screen-share
    # without affecting the camera stream.
    screen_max_fps_server: int = Field(default=2, ge=1, le=4,
        description=(
            "AD-733-2: server-side hard cap on screen-frame ingestion rate "
            "per session. Independent of camera cap."
        ),
    )

    frame_max_size_bytes: int = Field(default=512 * 1024, ge=4096, le=5 * 1024 * 1024,
        description="Reject frame uploads larger than this. Default 512 KB.",
    )

    # AD-733-1: ephemeral-frame retention. Perception frames are
    # content-addressed and written to the AttachmentStore for the
    # VisionConsumer's working-memory + force-describe cache, but they
    # are NOT operator intent -- they expire shortly after capture. The
    # reaper sweeps origin=perception_frame entries older than this.
    frame_retention_seconds: int = Field(default=300, ge=30, le=86400,
        description=(
            "AD-733-1: TTL for perception-origin attachments. Default 5 min -- "
            "covers VisionConsumer WM window + AD-733c-1 force-describe cache."
        ),
    )

    reaper_interval_seconds: int = Field(default=60, ge=10, le=3600,
        description=(
            "AD-733-1: how often the AttachmentReaper sweeps. Default 60s -- "
            "produces at most one full directory scan per minute."
        ),
    )

    # AD-733a (Wave 171): VisionConsumer cost-discipline + buffer sizing.
    vision_consumer_enabled: bool = Field(default=True,
        description="Run the VisionConsumer that calls the vision LLM on supervisor-flagged frames.",
    )
    vision_min_interval_seconds: float = Field(default=3.0, ge=1.0, le=120.0,
        description="Minimum seconds between vision LLM calls per session. Cost-discipline floor.",
    )
    vision_novelty_threshold: float = Field(default=0.08, ge=0.0, le=1.0,
        description="Perceptual aHash diff threshold above which a frame is flagged as novel. Lower = more sensitive to small scene changes. BF-307: 0.08 default after empirical evidence that 0.15 was too high for static-camera setups.",
    )
    vision_baseline_max_age_seconds: float = Field(default=30.0, ge=0.0, le=600.0,
        description="BF-309: after this many seconds with no admit, the supervisor re-baselines on the next frame. Prevents static-scene anchoring where a steady pose makes every later frame look low-novelty against a stale baseline. 0 = disable.",
    )
    vision_supervisor_strategy: str = Field(default="ahash",
        description="AD-742d: frame-admission strategy. 'ahash' (default, perceptual-hash diff), 'motion' (per-pixel diff), 'scene_change' (HSV histogram delta), 'never' (drop all frames; describe only on force / DM), 'always' (admit all; debug/test only). Restart required to swap.",
    )
    working_memory_capacity: int = Field(default=8, ge=1, le=64,
        description="Per-agent vision working memory ring buffer size.",
    )
    wm_persistence_enabled: bool = Field(default=True,
        description="AD-742f: persist VisionWorkingMemory rings to data/perception_wm.db so Captain's per-agent visual history survives restart. Set False to operate in-memory only (legacy behavior).",
    )
    vision_tier: str = Field(default="vision",
        description="LLM tier name for narrative / proactive-observer vision calls (AD-733b scene-introduction + high-novelty triggers). Falls back to standard/deep behavior if vision_fast is unset.",
    )
    vision_fast_tier: str = Field(default="vision_fast",
        description="AD-742a (Wave 174): LLM tier for per-frame supervisor-flagged describe calls. Falls back to vision_tier when unconfigured (which itself honest-degrades).",
    )

    # AD-733c-1 (Wave 172): DM-receive force-describe of the latest cached frame.
    # BF-932 (#1670): the DM route starts it in the background and the reply
    # never waits for it; 4s wall-clock deadline enforced by
    # VisionConsumer.force_describe_current_frame. A group round still awaits
    # it. Default True so the subsystem benefits from fresh-frame grounding out
    # of the box; operator can disable for cost-discipline experiments.
    dm_force_describe_enabled: bool = Field(default=True,
        description="On every DM, start a describe of the latest captured frame in the background; the reply never waits for it (4s deadline). A group round still awaits it.",
    )

    # AD-1055 (Wave): prompt-injection freshness window. A latest vision
    # observation older than this (seconds) is treated as "camera off" and the
    # agent gets the no-data sentinel instead of a stale scene. The AD-742f ring
    # is disk-persisted across restart, so without this guard a prior session's
    # frame leaks into a new chat where the camera is off (the BF-624 class).
    prompt_freshness_seconds: float = Field(default=120.0, ge=0.0, le=86400.0,
        description="A vision observation older than this many seconds is treated as no-current-data (camera off) for prompt injection. 0 = disable the freshness guard (legacy behavior).",
    )

    # AD-733c-4 (Wave 172): idle drop-back thresholds. ENGAGED -> AMBIENT
    # after engaged_idle_seconds of no DM activity. AMBIENT -> DORMANT
    # after ambient_idle_seconds since entering AMBIENT (AMBIENT-entry is
    # tracked via the controller's mode_since timestamp).
    engaged_idle_seconds: float = Field(default=300.0, ge=30.0, le=3600.0,
        description="ENGAGED -> AMBIENT after this many seconds of no DM activity. Default 5 min.",
    )
    ambient_idle_seconds: float = Field(default=1800.0, ge=60.0, le=86400.0,
        description="AMBIENT -> DORMANT after this many seconds in AMBIENT with no engagement signal. Default 30 min.",
    )
    idle_watchdog_tick_seconds: float = Field(default=30.0, ge=5.0, le=300.0,
        description="How often the controller's idle watchdog polls. Default 30s.",
    )

    # AD-733b (Wave 171): Captain reference avatar SHA in AttachmentStore.
    # DEPRECATED by AD-742b; retained for backwards-compat. If
    # ``data/captain_identity.json`` exists, that takes precedence.
    captain_avatar_ref: str = Field(default="",
        description="DEPRECATED (AD-742b): SHA-256 of a reference photo of the Captain in AttachmentStore. Use face-embedding enrollment instead.",
    )

    # AD-742b (Wave 174): face-embedding identity recognition.
    identity_match_threshold: float = Field(default=0.6, ge=0.0, le=2.0,
        description="Cosine distance threshold for face-embedding identity match. Smaller = stricter. facenet-pytorch VGGFace2-pretrained default: 0.6. Operator-tunable.",
    )
    # #1905 F14 (the Captain, 2026-12-02): face identity is opt-in; THIRD_PARTY_LICENSES.md (facenet-pytorch) says why.
    identity_resolver_enabled: bool = Field(default=False,
        description=(
            "AD-742b: use face-embedding identity resolution. Off by default (#1905 F14): turning it on accepts "
            "facenet-pytorch weights with no stated licence, trained on VGGFace2, whose download is no longer offered, "
            "and biometric processing of the people on camera (THIRD_PARTY_LICENSES.md). False = no face match; the "
            "AD-733b LLM-prompt path (deprecated, expensive) runs only when captain_avatar_ref is set."
        ),
    )

    # AD-733b: proactive observer budget.
    proactive_observer_enabled: bool = Field(default=True,
        description="Allow the agent to proactively surface novel visual scenes in a DM.",
    )
    proactive_max_emissions: int = Field(default=3, ge=0, le=20,
        description="Maximum proactive vision DMs per session.",
    )
    proactive_dwell_seconds: float = Field(default=30.0, ge=5.0, le=600.0,
        description="Minimum seconds between consecutive proactive vision DMs.",
    )
    proactive_novelty_threshold: float = Field(default=0.50, ge=0.0, le=1.0,
        description="Minimum novelty score for a high-novelty proactive trigger (separate from supervisor admission threshold).",
    )

    # AD-733c-6 (Wave 175): engaged-mode vision LLM call budget.
    # AD-742e ships the counters; this section ships the enforcement.
    engaged_budget_enforcement: bool = Field(default=True,
        description="AD-733c-6: when True, exceeding the per-session or per-day vision call cap in ENGAGED mode auto-drops to AMBIENT. False = counters-only behavior (AD-742e baseline).",
    )
    engaged_call_cap_per_session: int = Field(default=200, ge=10, le=10000,
        description="AD-733c-6: vision LLM calls per session in ENGAGED mode before auto-drop to AMBIENT. Captain default 200; tune via Settings or BF-308 hot-reload.",
    )
    engaged_call_cap_per_day: int = Field(default=2000, ge=50, le=100000,
        description="AD-733c-6: vision LLM calls per UTC day before auto-drop to AMBIENT. Captain default 2000.",
    )

    # AD-733c-7: Silero VAD secondary engagement trigger. Off by default
    # (convention #14 transitional gate). Browser-side VAD pulls from the
    # existing wake-word getUserMedia stream and POSTs only a boolean
    # speech-detected event to /api/perception/voice-activity. Audio
    # bytes NEVER leave the browser.
    vad_engagement_enabled: bool = Field(default=False,
        description="AD-733c-7: enable Silero VAD as a secondary engagement trigger. Default OFF — endpoint exists but the browser never calls it. When enabled, browser POSTs speech-detected events to /api/perception/voice-activity which routes through the per-agent PerceptionEngagementRegistry (AD-733c-5).",
    )
    vad_min_speech_duration_ms: int = Field(default=400, ge=100, le=2000,
        description="AD-733c-7: browser-side debounce floor before firing the voice-activity endpoint. Prevents single-syllable false positives.",
    )

    # AD-746 Layer 1: VisionAggregator debounce-fusion of camera +
    # screen sources. Default-ON because the symptom (budget burn 2x
    # when both sources stream concurrently) is material in production.
    # Honest-degrade: when False, the aggregator is bypassed and the
    # consumer subscribes directly to the bus (zero behavior delta vs
    # pre-AD-746).
    source_fusion_enabled: bool = Field(default=True,
        description=(
            "AD-746 Layer 1: when ON, ambient camera + screen frames "
            "are buffered within ``fusion_window_ms`` and forwarded as "
            "a single fused vision_observation. Reduces AD-733c-6 "
            "budget burn + AD-541b anchor noise when both sources "
            "stream. Hot-reload."
        ),
    )
    fusion_window_ms: int = Field(default=800, ge=100, le=5000,
        description=(
            "AD-746 Layer 1: debounce window for cross-source fusion. "
            "Pipecat default. Hot-reload."
        ),
    )

    @field_validator("vision_supervisor_strategy")
    @classmethod
    def _validate_supervisor_strategy(cls, v: str) -> str:
        allowed = {"ahash", "motion", "scene_change", "never", "always"}
        v = v.strip().lower()
        if v not in allowed:
            raise ValueError(
                f"vision_supervisor_strategy must be one of {sorted(allowed)}, got {v!r}"
            )
        return v


class FederationA2AConfig(BaseModel):
    """AD-480d / AD-480e: Inbound A2A server + outbound A2A clients."""

    # BF-876: declared before ``enabled`` so the enabled check can read it without echoing it.
    auth_token: str = Field(
        default="",
        repr=False,
        description=(
            "BF-876: the static bearer token every inbound A2A request must present. Required "
            "when enabled: at least 32 visible ASCII characters, no spaces. Never one of the "
            "outbound_peers tokens, which are what this ship presents to its peers. A secret: "
            "set it in system.yaml; it is never logged."
        ),
    )
    enabled: bool = False  # Default-False per AD-695 + W82 + W88 precedent
    bind_host: str = "127.0.0.1"
    bind_port: int = Field(default=8766, ge=1, le=65535)
    agent_card_path: str = "/.well-known/agent.json"
    exposed_intents: list[str] = Field(
        default_factory=list,
        description=(
            "BF-876: the only intents an authenticated A2A caller may run with tasks/send, and "
            "the only skills the agent card lists. An intent that no agent declares, or that "
            "requires consensus, is never dispatched even if listed. Empty (the default) "
            "exposes no intents."
        ),
    )
    outbound_peers: list[A2APeerConfig] = Field(default_factory=list)

    @field_validator("auth_token", mode="before")
    @classmethod
    def _report_a_non_string_token_as_none(cls, value: object) -> object:
        # BF-876: pydantic's type error prints its input; None reports a mistyped token without it.
        return value if isinstance(value, str) else None

    @field_validator("enabled")
    @classmethod
    def _require_auth_token_when_enabled(cls, enabled: bool, info: Any) -> bool:
        # BF-876: BF-875's rule, spelled without ``re`` so the probos.config facade gains no name.
        token = info.data.get("auth_token", "")
        if enabled and not (len(token) >= 32 and all("!" <= ch <= "~" for ch in token)):
            raise ValueError(
                "federation.a2a.enabled requires auth_token: at least 32 visible ASCII "
                "characters with no spaces (BF-876)"
            )
        return enabled


class FederationConfig(BaseModel):
    """Multi-node federation configuration."""

    enabled: bool = False  # Disabled by default — single-node is still the default
    node_id: str = "node-1"
    bind_address: str = "tcp://127.0.0.1:5555"  # This node's ZeroMQ ROUTER address
    peers: list[PeerConfig] = []  # Static peer list
    forward_timeout_ms: int = 5000  # Timeout waiting for peer responses
    gossip_interval_seconds: float = 10.0  # How often to broadcast self-model to peers
    validate_remote_results: bool = True  # Pass remote results through local consensus
    # AD-443c: Memory portability tier for incoming agent transfers.
    # CLEAN_ROOM (default) means foreign agents arrive with sovereign identity
    # but zero episodic memory — safest default. SELECTIVE filters by tag.
    # FULL accepts all episodes verbatim. Per-agent overrides via Standing Orders.
    memory_policy: str = Field(default="clean_room", description="Inert: no production code reads this field to act on it (BF-926, #1656). No transfer path applies it (apply_memory_policy has no caller); the validator still rejects an unknown policy. A candidate for #1659.")
    # AD-443c: Tag whitelist for SELECTIVE memory policy. Ignored for the
    # other two policies. Empty list with SELECTIVE means no episodes pass.
    memory_policy_selective_tags: list[str] = Field(default=[], description="Inert: no production code reads this field to act on it (BF-926, #1656); it belongs to memory_policy, which nothing applies. A candidate for #1659.")

    # AD-480: Cross-ecosystem federation adapters.
    mcp_server: FederationMCPServerConfig = Field(
        default_factory=FederationMCPServerConfig
    )
    a2a: FederationA2AConfig = Field(default_factory=FederationA2AConfig)
    # AD-1040: ARD envelope integration surface (default-OFF, types-only ship).
    ard: FederationArdConfig = Field(default_factory=FederationArdConfig)
    peer_trust: FederationPeerTrustConfig = Field(
        default_factory=FederationPeerTrustConfig
    )
    # AD-479f / AD-479g / AD-479h: hardening surfaces (all default-False or
    # additive-only).
    tls: FederationTLSConfig = Field(default_factory=FederationTLSConfig)
    discovery: FederationDiscoveryConfig = Field(
        default_factory=FederationDiscoveryConfig
    )
    cluster_monitor: FederationClusterMonitorConfig = Field(
        default_factory=FederationClusterMonitorConfig
    )
    # AD-479b ranking gate (default 0.0 keeps W87/W89 baseline behavior).
    min_peer_trust_score: float = Field(default=0.0, description="Inert: no production code reads this field to act on it (BF-926, #1656). This floor ranks or refuses no peer; a candidate for #1659.")
    # AD-607g federation outbound privacy filter. Default ``shared_trust``
    # honors the AD-479b peer-trust ranking surface that W91 shipped.
    memory_access_policy: str = "shared_trust"
    shared_trust_min_score: float = Field(default=0.5, ge=0.0, le=1.0, description="Inert: no production code reads this field to act on it (BF-926, #1656). The shared_trust policy filters by episode classification only, with no trust floor; a candidate for #1659.")
    dp_min_cohort_size: int = Field(default=3, ge=1)
    # AD-1196: bind the ship DID to an Ed25519 key and sign the certificates it
    # anchors. Default-OFF: off is byte-identical and never touches the OS keyring.
    identity_keys_enabled: bool = False
    # AD-1196: where the identity private key lives. "keyring" is the OS keyring
    # through a recommended (secure) backend only; "plaintext_dev" writes the key
    # UNENCRYPTED to files for development and is never a fallback.
    identity_key_store: Literal["keyring", "plaintext_dev"] = "keyring"
    # AD-1196: the Captain's recovery PUBLIC key (base64 raw Ed25519, or empty).
    # Its private half stays off the vessel; inception commits this public half.
    identity_recovery_public_key: str = ""
    # AD-1197: sign every federation envelope with the ship key and verify peers'
    # envelopes with replay protection. Needs identity_keys_enabled. Default-OFF:
    # off is byte-identical (no wrapper, no store, no "auth" member on the wire).
    envelope_signing_enabled: bool = False
    # AD-1197: "sign" signs when the key is active (unsigned otherwise, warned) and
    # accepts unsigned envelopes only from peers never seen signing; "require"
    # sends and accepts nothing unsigned.
    envelope_policy: Literal["sign", "require"] = "sign"
    # AD-1198: admit only the configured peers. Unconfigured sources are refused before
    # any envelope state is read or written; a peer with pinned_public_key must sign and
    # present a key history that introduced that key; a broadcast speaks only for its
    # sender; ZeroMQ routing ids are hardened. Needs envelope_signing_enabled; under
    # policy "require" every peer must be pinned. Default-OFF: off is byte-identical.
    peer_admission_enabled: bool = False

    @field_validator("memory_access_policy")
    @classmethod
    def _validate_memory_access_policy(cls, v: str) -> str:
        """AD-607g: validate federation outbound privacy policy values."""
        valid = {"public", "shared_trust", "private"}
        if v not in valid:
            raise ValueError(
                f"memory_access_policy must be one of {sorted(valid)}; got {v!r}"
            )
        return v

    @field_validator("memory_policy")
    @classmethod
    def _validate_memory_policy(cls, v: str) -> str:
        from probos.mobility import MemoryPolicy
        valid = {p.value for p in MemoryPolicy}
        if v not in valid:
            raise ValueError(
                f"memory_policy must be one of {sorted(valid)}; got {v!r}"
            )
        return v

    @field_validator("identity_recovery_public_key")
    @classmethod
    def _validate_identity_recovery_public_key(cls, v: str) -> str:
        """AD-1196: empty, or a base64 raw 32-byte Ed25519 public key."""
        if not v:
            return v
        from probos.substrate.device_pairing import decode_public_key

        decode_public_key(v)  # ValueError: refused at parse time
        return v

    @model_validator(mode="after")
    def _validate_envelope_signing(self) -> "FederationConfig":
        """AD-1197: envelopes are signed with the ship key, so signing needs the key binding."""
        if self.envelope_signing_enabled and not self.identity_keys_enabled:  # AD-1197 signing needs the ship key
            raise ValueError("federation.envelope_signing_enabled requires federation.identity_keys_enabled")
        return self

    @model_validator(mode="after")
    def _validate_peer_admission(self) -> "FederationConfig":
        """AD-1198: admission judges signed envelopes from a bounded, unambiguous peer list."""
        if not self.peer_admission_enabled:
            return self
        if not self.envelope_signing_enabled:  # AD-1198 admission needs signed envelopes
            raise ValueError("federation.peer_admission_enabled requires federation.envelope_signing_enabled")
        ids = [peer.node_id for peer in self.peers]
        if len(ids) != len(set(ids)):  # AD-1198 one entry per peer
            raise ValueError("federation.peer_admission_enabled needs each peer node_id at most once")
        if self.node_id in ids:  # AD-1198 a node is not its own peer
            raise ValueError("federation.peer_admission_enabled: federation.node_id must not be one of its peers")
        if len(ids) > 256:  # AD-1198 at most MAX_HELD_SENDERS peers
            raise ValueError("federation.peer_admission_enabled supports at most 256 peers")
        if any(not 1 <= len(node_id) <= 256 for node_id in (self.node_id, *ids)):  # AD-1198 node ids fit a signed envelope
            raise ValueError("federation.peer_admission_enabled needs node ids of 1 to 256 characters")
        if self.envelope_policy == "require" and any(not peer.pinned_public_key for peer in self.peers):  # AD-1198 require: every peer is pinned
            raise ValueError("federation.envelope_policy 'require' with peer admission needs pinned_public_key on every peer")
        return self


class SkillsMarketplaceConfig(BaseModel):
    """AD-813: remote skill/pack marketplace BROWSE (read-only, default-OFF).

    Fetches an operator-configured registry index so the operator can browse
    available packs/skills. BROWSE ONLY — nothing downloaded/written/loaded/
    executed (install deferred to AD-813b behind the trust gate). SSRF guard:
    the registry URL comes ONLY from registry_url (operator config), NEVER from
    the request. Disabled when enabled=False OR registry_url empty (no HTTP).
    """

    enabled: bool = False
    registry_url: str = ""
    timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    max_bytes: int = Field(default=2_000_000, gt=0)
    max_results: int = Field(default=100, ge=1, le=1000)
    default_page_size: int = Field(default=20, ge=1, le=100)

    @field_validator("registry_url")
    @classmethod
    def _validate_scheme(cls, v: str) -> str:
        v = v.strip()
        if v and urllib.parse.urlparse(v).scheme not in ("http", "https"):
            raise ValueError("registry_url must be http(s) or empty")
        return v


def resolve_archive_db_path(archive: ArchiveConfig) -> Path:
    """Effective location of the Ship's Archive database (AD-524 / AD-1265).

    ``db_path`` is operator-overridable; only when it is empty does the
    platform-branched default apply. AD-1265 needs this because the archive
    lives *outside* ``data_dir`` and so has to be declared as its own backup
    root -- and recomputing the platform default there would silently leave
    an operator's overridden path unbacked.
    """
    import sys

    if archive.db_path:
        return Path(archive.db_path)
    if sys.platform == "win32":
        base = Path.home() / "AppData" / "Local" / "ProbOS" / "archive"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "ProbOS" / "archive"
    else:
        xdg_data_home = os.environ.get("XDG_DATA_HOME")
        base = (
            Path(xdg_data_home) / "ProbOS" / "archive"
            if xdg_data_home
            else Path.home() / ".local" / "share" / "ProbOS" / "archive"
        )
    return base / "archive.db"


def resolve_records_repo_path(records: RecordsConfig, data_dir: Path) -> Path:
    """Effective location of Ship's Records (AD-434), shared by startup and ``probos reset`` (AD-1341).

    ``repo_path`` is operator-overridable; empty means ``{data_dir}/ship-records``. One function, so the
    reset's promotion reads the records this vessel writes rather than a path computed a second time.
    """
    if records.repo_path:
        return Path(records.repo_path)
    return Path(data_dir) / "ship-records"


class SensoriumConfig(BaseModel):
    """AD-666/AD-1122: Agent Sensorium tracking configuration."""

    enabled: bool = True
    warning_chars: int = Field(
        default=10000,
        validation_alias=AliasChoices("warning_chars", "token_budget_warning"),
    )
    warning_cooldown_seconds: float = 21600.0
    warning_rearm_ratio: float = 0.90
    warning_escalation_ratio: float = 1.25
    top_contributors: int = 5

    @field_validator(
        "warning_chars",
        "warning_cooldown_seconds",
        "warning_rearm_ratio",
        "warning_escalation_ratio",
        "top_contributors",
        mode="before",
    )
    @classmethod
    def _reject_sensorium_bool(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("sensorium numeric settings must not be boolean")
        return value

    @field_validator("warning_chars")
    @classmethod
    def _validate_warning_chars(cls, value: int) -> int:
        if value < 1:
            raise ValueError("warning_chars must be at least 1")
        return value

    @field_validator("warning_cooldown_seconds")
    @classmethod
    def _validate_warning_cooldown_seconds(cls, value: float) -> float:
        if not math.isfinite(value) or value < 0:
            raise ValueError("warning_cooldown_seconds must be finite and non-negative")
        return value

    @field_validator("warning_rearm_ratio")
    @classmethod
    def _validate_warning_rearm_ratio(cls, value: float) -> float:
        if not math.isfinite(value) or not 0 < value < 1:
            raise ValueError("warning_rearm_ratio must be finite and between 0 and 1")
        return value

    @field_validator("warning_escalation_ratio")
    @classmethod
    def _validate_warning_escalation_ratio(cls, value: float) -> float:
        if not math.isfinite(value) or value < 1:
            raise ValueError("warning_escalation_ratio must be finite and at least 1")
        return value

    @field_validator("top_contributors")
    @classmethod
    def _validate_top_contributors(cls, value: int) -> int:
        if value < 0:
            raise ValueError("top_contributors must be non-negative")
        return value

    @property
    def token_budget_warning(self) -> int:
        """Read-only compatibility view of the former configuration key."""
        return self.warning_chars


class DepartmentProfilesConfig(BaseModel):
    """AD-656: dict of department-name -> DepartmentCognitiveProfile."""

    profiles: dict[str, DepartmentCognitiveProfile] = Field(default_factory=dict)


class EPSConfig(BaseModel):
    """EPS - Compute/Token Distribution (AD-469)."""

    enabled: bool = True
    window_seconds: float = Field(default=60.0, ge=10.0)
    over_budget_threshold: float = Field(default=1.25, ge=1.0, le=10.0)
    departments: list[EPSDepartmentConfig] = Field(
        default_factory=lambda: [
            EPSDepartmentConfig(name="engineering", percent=0.30, priority=3),
            EPSDepartmentConfig(name="science", percent=0.20, priority=4),
            EPSDepartmentConfig(name="medical", percent=0.15, priority=2),
            EPSDepartmentConfig(name="security", percent=0.15, priority=2),
            EPSDepartmentConfig(name="operations", percent=0.10, priority=4),
            EPSDepartmentConfig(name="other", percent=0.10, priority=6),
        ]
    )


class MCPConfig(BaseModel):
    """MCP Bridge configuration (AD-449; AD-1014 stdio)."""

    enabled: bool = True
    request_timeout_seconds: float = Field(default=30.0, ge=1.0)
    servers: list[MCPServerConfig] = Field(default_factory=list)
    # AD-1014: default-OFF gate for the whole subprocess-launch capability.
    stdio_enabled: bool = False
    # AD-1014: bounds *what* may be spawned (primary guard). Non-allowlisted
    # commands are refused before any subprocess is created.
    command_allowlist: list[str] = Field(
        default_factory=lambda: ["uvx", "npx", "python", "node", "docker"]
    )
    # AD-1015: default-OFF gate for the runtime-mutable MCP server management
    # store + CRUD API (routers/mcp_servers.py). When False the router 404s and
    # no store is constructed/seeded — byte-identical to prior behavior.
    management_enabled: bool = False
    # AD-1019c: default-OFF gate for making MCP tools agent-callable (lazy
    # adapters, find_mcp_tool, the warm workbench + idle-TTL reaper, and the
    # tier-enforced invoke path). When False no adapters are registered,
    # find_mcp_tool is absent and the reaper never starts — byte-identical to
    # AD-1019b. Convention #14 transitional flag.
    #
    # BF-756: what is and is not independent of management_enabled. Tool
    # DISCOVERY AND INVOCATION are: either flag builds the server/grant/risk
    # stores the workbench reads, so this flag works alone. The CRUD API is
    # NOT: /api/mcp/servers and /api/mcp/departments stay 404 feature_disabled
    # unless management_enabled is set. Setting this alone gives agents the
    # servers declared in mcp.servers with no runtime mutation ENDPOINTS.
    #
    # Not "no writes", though: boot still creates mcp_servers.db,
    # department_tool_grants.db and mcp_tool_risk.db under the data dir and
    # seeds the first from mcp.servers, and those files outlive the process.
    # The distinction review asked for: no API through which anything can be
    # mutated at runtime, versus deterministic boot-time persistence of state
    # the operator already declared in config.
    agent_tools_enabled: bool = False
    # AD-1019c: idle time-to-live (seconds) before a warm workbench adapter is
    # unloaded back to the toolbox. Default 24h.
    agent_tool_idle_ttl_seconds: float = Field(default=86_400.0, ge=1.0)
    # AD-1019c: how often the workbench reaper sweeps for idle adapters. Default
    # 1h.
    agent_tool_reaper_interval_seconds: float = Field(default=3_600.0, ge=1.0)
    # AD-1239: how many OPEN-risk authorized MCP tools to offer an agent BY NAME
    # each turn, instead of only behind the find_mcp_tool search hop.
    #
    # A search tool is not a capability an agent can see. Offered only
    # find_mcp_tool, a counselor asked a documentation question reached for the
    # browser -- which advertises a concrete 20-action vocabulary -- and never
    # searched for the docs server sitting one call away. Naming the tools is
    # what makes MCP the obvious path.
    #
    # The bound is a real decision, not a default that calcified: every offered
    # tool costs prompt tokens on every turn, so this trades context budget for
    # discoverability. 24 fits the handful of servers a vessel typically runs
    # while leaving room for the mesh, skill and browser offers. Raise it if
    # your servers expose more and the tool list still fits; set 0 to restore
    # search-only behaviour.
    #
    # CONFIRM- and CONSENSUS-risk tools are deliberately excluded regardless of
    # this value. Making a destructive tool invocable is a deliberate act, and
    # the search hop is what makes it deliberate.
    max_directly_offered_tools: int = Field(default=24, ge=0)


class SecurityInfraConfig(BaseModel):
    """Security infrastructure configuration (AD-456 + AD-456b).

    Distinct from ``SecurityConfig`` (AD-455) which configures threat detection,
    input validation, trust integrity, and red-team coordination.
    """

    secrets_persistence_enabled: bool = True
    secrets_store_filename: str = "secrets.json"
    egress_enabled: bool = True
    egress_deny_by_default: bool = True  # v1: real-signal default per no-theater
    # BF-751: hosts the ship may reach. Until this existed the allowlist was the
    # hardcoded loopback triple in security/egress.py with no operator surface,
    # so with egress_enabled + deny_by_default the MCP bridge -- which consults
    # the policy unconditionally -- could never reach ANY external server, and
    # there was no supported way to permit one. Registration, the server store,
    # risk tiers and the grant model all sat above a gate nothing could open.
    #
    # Default is exactly the old hardcoded triple, so an unset value is
    # byte-identical to prior behaviour.
    #
    # Patterns match a host or a dot-suffixed parent (``example.com`` matches
    # ``api.example.com``). Add the host of every MCP server you register --
    # registering one is a statement of intent that this list has to agree with.
    egress_allowlist: list[str] = Field(
        default_factory=lambda: ["127.0.0.1", "localhost", "::1"]
    )
    audit_enabled: bool = True

    # BF-758: optional confinement for the filesystem intents reachable from
    # agent-authored text (`read_file`, `stat_file`, `list_directory`,
    # `search_files`, `search_content`). EMPTY = no confinement, which is the
    # shipped default because reading a path the Captain names is ordinary work.
    # Setting it restricts those intents to these roots plus the agent
    # workspace. Independent of the floor: the runtime data directory is refused
    # whatever this says, so widening it cannot hand out the credential vault.
    # BF-944: the pool agents behind those intents apply it as well. The bundled todo, note and scheduler agents read their
    # files in ~/.probos through read_file and list_directory, so list that directory here: a refused read of the todo or
    # reminder file makes those agents answer that the list could not be read, and write nothing (BF-961).
    read_roots: list[str] = Field(default_factory=list)

    # AD-456b: Runtime Sandboxing
    sandbox_enabled: bool = True
    sandbox_default_wall_timeout_seconds: float = 30.0
    sandbox_default_memory_peak_mb: float = 256.0
    # AD-456b: Egress active enforcement (v1 default False — preserves AD-456
    # consultation-only behavior on existing deployments; flip to True at upgrade
    # time after reviewing allowlist coverage. AD-456b-7 will flip default to True
    # once fleet-wide allowlist coverage is verified.).
    #
    # BF-751: note the asymmetry this creates, because it is not obvious and it
    # bit us. HttpFetchAgent consults the policy ONLY when this is True, but
    # mcp_bridge/transport.py consults it unconditionally whenever a policy
    # exists. So with the shipped defaults the ship ENFORCES egress on its most
    # governed path (MCP: audited, consent-gated, risk-tiered) while leaving
    # http_fetch unenforced. An agent asked for documentation was therefore
    # denied the structured source and fell back to raw fetching of the same
    # domain. Kept as-is rather than flipped, because flipping it silently
    # firewalls every existing http_fetch caller against a loopback-only
    # allowlist -- but it is a stated asymmetry now, not an accidental one.
    egress_active_enforcement: bool = False

    # AD-456c: Per-tier credential lookup gate (v1 default False — preserves
    # AD-456 ungated-lookup behavior on existing deployments; flip to True at
    # upgrade time after reviewing per-spec ``min_tier`` coverage. AD-456c-5
    # will flip default to True once fleet-wide ``min_tier`` coverage is
    # verified AND caller-side ``tier=`` argument propagation (AD-456c-2)
    # has landed in all production credential-using agent paths.).
    credential_tier_enforcement: bool = False

    # AD-456d: AuditLog SQLite persistence.
    #
    # AD-1278 (BF-780) flipped this ON, landing the AD-456d-1 shutdown flush it
    # was waiting for in the same change. BF-763 removed the quorum gate on
    # `run_python` in exchange for a per-execution audit record; a record that
    # dies with the process is not the thing that was traded for. The posture is
    # durable-PREFERRED, not durable-required: a sink that fails degrades the
    # run to an in-memory record which labels itself, rather than refusing to
    # execute -- see `security/audit.py`.
    audit_persistence_enabled: bool = True
    audit_persistence_filename: str = "audit_log.db"
    audit_retention_days: int = 90
    # AD-1278: memory bound on the in-process chain -- NOT a retention policy,
    # and not a disk bound. Only entries the sink has confirmed are evicted, so
    # with persistence off the list grows past this and logs pressure rather
    # than destroying the only copy of an accountability record. <= 0 disables.
    # ~10,000 rows is ~6 MB by the #1243 measurement.
    audit_max_entries: int = 10_000
    # AD-1278: how long shutdown waits for the audit writer to flush. Small on
    # purpose -- `__main__.py` gives the WHOLE teardown one budget, so a drain that
    # hangs shutdown is a worse defect than the tail it saves. Deliberately NOT
    # `shutdown_drain_timeout_s` (30.0), which is half of that budget.
    audit_drain_timeout_s: float = 2.0
    # AD-1278: bound on entries awaiting the sink, replacing one task per
    # append. A full queue holds the entry in an overflow buffer and says so; it
    # never blocks the caller, never fails an append, and never DROPS -- a
    # dropped sequence would leave the next persisted row chained to a row that
    # is not there.
    audit_write_queue_maxsize: int = 1000
    # AD-1278: consecutive failures tolerated on ONE batch before the durable
    # stream is ended rather than continued past the gap. Terminating is
    # deliberate: a persisted chain with a hole reports itself broken at every
    # future boot, while one that stops says plainly where it ended.
    audit_write_max_retries: int = 3
    # BF-861 (#1331): ceiling on the overflow buffer that holds entries the
    # write queue could not take. Reaching it means the sink is not merely
    # slow, so the durable stream ENDS rather than shedding entries -- dropping
    # would restore the chain hole the buffer exists to prevent. The resulting
    # memory bound is this plus `audit_write_queue_maxsize` unpersisted entries
    # on top of `audit_max_entries`, because an unpersisted entry is not
    # evictable. `<= 0` removes the ceiling and restores unbounded growth.
    audit_spill_maxsize: int = 10_000


class AuthConfig(BaseModel):
    """AD-722b-1: minimal crew-scope authentication.

    v1 is single-secret. ``crew_scope_token`` empty (default) disables
    auth entirely - backward-compatible with single-operator HXI installs.
    """

    crew_scope_token: str = Field(
        default="",
        description=(
            "Shared bearer token for crew-scope auth on telemetry surfaces. "
            "Empty string disables auth. Set via config/system.yaml to opt in."
        ),
    )


class SecurityConfig(BaseModel):
    """Security Team configuration (AD-455). The RedTeamLead pool-health monitor runs; InputValidator, ThreatDetector and TrustIntegrityMonitor are built, not invoked, so nothing screens inbound input (BF-927, #1657).

    AD-711 (Wave 130): adds ``profile`` and ``permissions`` fields for
    claude-bootstrap-derived secure-by-default init wizard. ``profile`` is
    a declarative marker; ``permissions.deny`` is consumed at the wizard +
    doctor layer today and at the runtime enforcement layer in AD-711-1.
    """

    enabled: bool = True
    max_payload_bytes: int = Field(default=65536, ge=1024)
    rate_window_seconds: float = Field(default=60.0, ge=1.0)
    rate_max_requests: int = Field(default=60, ge=1)
    max_threat_severity: float = Field(default=0.80, ge=0.0, le=1.0)
    burst_window_seconds: float = Field(default=60.0, ge=1.0)
    burst_threshold: int = Field(default=20, ge=2)
    campaign_interval_seconds: float = Field(default=3600.0, ge=60.0)
    # AD-607: Memory security framework (Wave 92).
    memory: "MemorySecurityConfig" = Field(default_factory=lambda: MemorySecurityConfig())
    # AD-711: claude-bootstrap-derived security profile + permissions deny-list.
    profile: Literal["strict", "relaxed"] = "strict"
    permissions: PermissionsConfig = Field(default_factory=PermissionsConfig)
    # AD-753: unattended permission posture for personal-desktop scope.
    permission_mode: Literal["manual", "autopilot"] = Field(default="manual", description="Inert: no production code reads this field to act on it (BF-926, BF-927; #1656, #1657). The AD-753 gate (vote_on_intent) has no caller, so no mode gates any intent; a candidate for #1659.")
    policy_engine_class: str = Field(default="NullPolicyEngine", description="Inert: no production code reads this field to act on it (BF-926, BF-927; #1656, #1657). No engine is loaded from it and the AD-753 gate has no caller; a candidate for #1659.")


class AgenticLoopConfig(BaseModel):
    """AD-1146: configuration shared by every ``AgenticLoop``.

    The loop is constructed from two places — the conversational/crew path
    (``cognitive/agentic_dispatch.py``) and the native SWE harness
    (``swe_harness/native_builder.py``) — so these settings live in their own
    section rather than under either caller's config. Both read the same keys,
    which keeps the two paths from diverging.

    Holds the AD-1146 wire-protocol flag, the AD-1148 tool-result bounds, the
    AD-1147 parallel-tool-execution settings and the AD-1151 durable-trace
    bounds. The AD-1148 and AD-1151 bounds are separate concerns — the former
    caps what reaches the model, the latter caps what reaches the audit trail.

    There is deliberately NO cross-field validator relating the two. A
    validator cannot express "the durable cap must be at least the context
    cap" soundly here: ``routers/config.py`` writes config by
    ``model_dump() -> _deep_merge -> SystemConfig(**merged)``, which marks
    every field explicitly set, so a ``model_fields_set``-scoped raise turns
    any unrelated ``POST /config`` into a 422 and can then materialise a
    combination that refuses to boot. ``model_copy(update=...)`` skips
    validators outright, so the guarantee would not even hold. The invariant
    is enforced instead by an upward clamp in ``resolve_tool_trace_bounds``
    (``swe_harness/agentic_loop.py``), which is monotone, survives a
    dump/revalidate round trip, and cannot brick a config.
    """

    structured_tool_messages: bool = Field(
        default=False,
        description=(
            "AD-1146: emit the provider's real multi-turn message array "
            "(assistant.tool_calls + role:'tool' results keyed by "
            "tool_call_id) instead of flattening the transcript into one "
            "prompt string. Default-OFF per convention #14 — the flattened "
            "AD-545 path stays byte-identical until the operator opts in."
        ),
    )
    tool_result_max_chars: int = Field(
        default=0,
        ge=0,
        description=(
            "AD-1148: maximum characters of a single tool result allowed into "
            "the loop's message history. 0 = unbounded (default-OFF), which "
            "keeps message content byte-identical. Applies to both the legacy "
            "flattened path and the AD-1146 structured path, and to error "
            "results. The durable tool trace is unaffected — bounding is a "
            "working-context concern only."
        ),
    )
    tool_result_head_chars: int = Field(
        default=4000,
        ge=0,
        description=(
            "AD-1148: characters kept from the START of a bounded tool result. "
            "Mirrors TOOL_RESULT_HEAD_CHARS in swe_harness/agentic_loop.py. "
            "Head and tail are both preserved because many tools print their "
            "header first and their summary line last. Shrunk proportionally "
            "when tool_result_max_chars cannot hold head + tail + the elision "
            "marker. Only consulted once tool_result_max_chars is non-zero."
        ),
    )
    tool_result_tail_chars: int = Field(
        default=2000,
        ge=0,
        description=(
            "AD-1148: characters kept from the END of a bounded tool result. "
            "Mirrors TOOL_RESULT_TAIL_CHARS in swe_harness/agentic_loop.py. "
            "Only consulted once tool_result_max_chars is non-zero."
        ),
    )
    parallel_tool_calls_enabled: bool = Field(
        default=False,
        description=(
            "AD-1147: execute the read-only tool calls from a single LLM "
            "response concurrently instead of one at a time. Default-OFF per "
            "convention #14 — the AD-545 sequential loop stays byte-identical "
            "until the operator opts in. Only tool ids on the "
            "PARALLEL_SAFE_TOOL_IDS allowlist in swe_harness/agentic_loop.py "
            "ever run concurrently; mutating tools and unrecognised tool ids "
            "stay sequential. That allowlist is deliberately NOT configurable "
            "— it is a safety property, not a tuning knob."
        ),
    )
    max_parallel_tool_calls: int = Field(
        default=3,
        ge=1,
        le=16,
        description=(
            "AD-1147: ceiling on concurrently in-flight tool calls within one "
            "LLM response. Mirrors PARALLEL_TOOL_CALLS_DEFAULT / "
            "PARALLEL_TOOL_CALLS_MAX in swe_harness/agentic_loop.py and the "
            "AgenticDispatchConfig.max_parallel_subtasks default — fan-out is "
            "a Safety Budget concern, so it is bounded rather than unlimited. "
            "Only consulted once parallel_tool_calls_enabled is True."
        ),
    )
    tool_trace_output_max_chars: int = Field(
        default=8192,
        ge=0,
        description=(
            "AD-1151: maximum characters of a single tool OUTPUT persisted into "
            "the durable tool trace. 0 = do not persist outputs at all, which "
            "yields a blob byte-identical to the pre-AD-1151 trace. Mirrors "
            "TOOL_TRACE_OUTPUT_MAX_CHARS in swe_harness/agentic_loop.py. The "
            "durable head/tail split is derived from THIS cap (2:1, the AD-1148 "
            "ratio), not from tool_result_head_chars / tool_result_tail_chars. "
            "resolve_tool_trace_bounds clamps the effective value UP to "
            "tool_result_max_chars when a non-zero context cap exceeds it, so "
            "the trace is never bounded tighter than the transcript the model "
            "already saw. The clamp is skipped when this field is 0, which "
            "stays an explicit opt-out rather than being silently re-enabled. "
            "HONEST SCOPE: this closes the gap only against a BOUNDED context. "
            "tool_result_max_chars ships at 0 (unbounded), and no finite "
            "durable cap can retain more than an unbounded transcript — so on "
            "the shipped defaults the trace still records LESS than the model "
            "saw. What it does guarantee is that the output survives the "
            "conversation at all, which is what did not happen before. "
            "BF-760 (#1218): for a STRUCTURED tool result, raising this above "
            "tool_result_max_chars retains nothing extra either — the BF-728 "
            "context rendering happens before the result reaches the trace, so "
            "only that rendering and its length are available. The entry "
            "carries source_chars so the loss is visible. Retaining the tool's "
            "own value is AD-1240 (#1239). "
            "DEFAULT-ON: an explicit, documented carve-out from convention #14 "
            "(default-OFF on transitional flags), granted on the same grounds as "
            "warm_boot.enabled — an audit trail that is off by default does not "
            "audit. The carve-out is NOT precedent for a non-guarantee feature: "
            "the cost is bounded by tool_trace_max_bytes and the array shape "
            "plus every legacy key are preserved either way, so nothing breaks "
            "when it is on."
        ),
    )
    tool_trace_max_bytes: int = Field(
        default=262_144,
        ge=0,
        description=(
            "AD-1151: ceiling on the whole encoded tool-trace blob, in bytes "
            "(256 KiB). 0 = no total cap. Mirrors TOOL_TRACE_MAX_BYTES in "
            "swe_harness/agentic_loop.py. Deliberately conservative against the "
            "5 GiB attachments.max_store_bytes default: AttachmentStore.write "
            "can raise AttachmentStoreFullError, which honest-degrades the WHOLE "
            "trace to None, call records included — so a smaller blob protects "
            "the request records this AD must not regress. When the cap binds, "
            "later outputs are elided whole and marked; call records are never "
            "dropped."
        ),
    )


    event_correlation_enabled: bool = Field(
        default=False,
        description=(
            "AD-1152: correlate agentic events by fresh run identity and original "
            "tool-call index, and persist qualified crew execution token usage. "
            "Default-OFF preserves legacy payloads and evidence bytes. Restart "
            "to activate across startup-owned consumers; disabling keeps the "
            "compatible reader for already-written provenance."
        ),
    )


class NativeSWEHarnessConfig(BaseModel):
    """AD-549: Configuration for the native SWE agentic harness.

    Default-False on ``enabled`` per AD-695 transitional-flag precedent —
    pool wiring + tool registration happen unconditionally, but route
    selection in ``SoftwareEngineerAgent.perceive()`` requires opt-in.
    """

    enabled: bool = Field(
        default=False,
        description="Master gate. When False, builds route to existing native/visiting paths.",
    )
    eligibility_modify_only: bool = Field(
        default=True,
        description="Phase α default. Only modify-only builds (all targets exist) eligible.",
    )
    max_iterations: int = Field(default=25, ge=1, le=200)
    max_fix_iterations: int = Field(default=5, ge=1, le=20)
    token_budget: int | None = Field(default=None, ge=1024)
    compaction_threshold_pct: float = Field(default=0.8, ge=0.1, le=0.95)
    blocked_paths: list[str] = Field(
        default_factory=lambda: [
            "src/probos/security/",
            ".env",
            "config/sealed_modules.yaml",
        ],
        description="AD-548: Pre-hook denies tool calls touching these path substrings.",
    )


class DutyScheduleConfig(BaseModel):
    """Duty schedule definitions per agent type (AD-419)."""
    enabled: bool = True
    schedules: dict[str, list[DutyDefinition]] = {}
    use_work_items: bool = False  # AD-500: opt-in for duty WorkItem producer; flips to True in AD-500a-1


class DutyPolicyConfig(BaseModel):
    """Captain-configured work-hours/quiet-hours policy for proactive scans."""

    work_hours: PolicyWindowConfig = Field(default_factory=PolicyWindowConfig)
    quiet_hours: PolicyWindowConfig = Field(
        default_factory=lambda: PolicyWindowConfig(start_time="19:00", end_time="08:00", days=[])
    )
    scan_throttle_sec: dict[str, int] = Field(
        default_factory=lambda: {
            "inbox": 300,
            "calendar": 600,
            "teams": 900,
        }
    )
    daily_briefing_time: str = Field(default="08:00")
    briefing_reminder_throttle_sec: int = Field(default=3600)

    @field_validator("daily_briefing_time")
    @classmethod
    def _validate_daily_briefing_time(cls, value: str) -> str:
        parts = value.split(":")
        if len(parts) != 2:
            raise ValueError("daily_briefing_time must be HH:MM")
        hour = int(parts[0])
        minute = int(parts[1])
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError("daily_briefing_time must be HH:MM")
        return f"{hour:02d}:{minute:02d}"


class ProactiveCognitiveConfig(BaseModel):
    """Proactive Cognitive Loop — periodic idle-think (Phase 28b)."""
    enabled: bool = False
    interval_seconds: float = 120.0
    cooldown_seconds: float = 300.0
    # AD-414: Trust signal weights for proactive thinks
    trust_reward_weight: float = 0.1        # Trust signal for successful proactive think (posted to Ward Room)
    trust_no_response_weight: float = 0.0   # Trust signal for [NO_RESPONSE] (0 = no signal, silence is fine)
    trust_duty_bonus: float = 0.1           # Additional trust weight when completing a scheduled duty
    duty_schedule: DutyScheduleConfig = DutyScheduleConfig()
    # AD-636: Stagger proactive agent dispatch across cycle interval
    stagger_enabled: bool = True
    min_stagger_seconds: float = 5.0
    # AD-766: YeomanAgent proactive-scan digest aggregation window. Multiple
    # proactive_scan emissions arriving within this window are collapsed into
    # one Captain notification (AD-323 queue; BF-1059). Set <= 0 to flush each
    # scan immediately.
    yeoman_digest_window_seconds: float = 60.0
    # AD-1228 (#1201): standing interests -- an agent registers interest in one declared
    # condition and is told in its next proactive think when it becomes true (no polling).
    standing_interests_enabled: bool = Field(
        default=False,
        description=(
            "AD-1228: let crew agents register a standing interest in one declared condition "
            "(their own work item finishing, or -- for the Counselor and clinical-grant holders -- "
            "a crew member's falling trust or high self-similarity) and be told when it becomes "
            "true. Delivery is in the agent's next proactive think, so it needs "
            "proactive_cognitive.enabled and a Ward Room. Off means no store, service, tool or "
            "listener exists."
        ),
    )
    standing_interest_max_per_agent: int = Field(
        default=12, ge=1, le=32,
        description=(
            "AD-1228: most live standing interests one agent may hold; a new one past it is "
            "refused and a renewal is not."
        ),
    )
    standing_interest_default_ttl_hours: int = Field(
        default=24, ge=1, le=720,
        description=(
            "AD-1228: how long a standing interest lasts when none is asked for. Clamped to "
            "standing_interest_max_ttl_hours."
        ),
    )
    standing_interest_max_ttl_hours: int = Field(
        default=168, ge=1, le=720,
        description=(
            "AD-1228: ceiling on a standing interest's lifetime. A longer request is clamped, not "
            "rejected; expires_at is NOT NULL in the standing_interests schema."
        ),
    )
    standing_interest_min_fire_interval_seconds: int = Field(
        default=3600, ge=60, le=86_400,
        description=(
            "AD-1228: the shortest time between two notices from one standing interest."
        ),
    )
    ward_room_read_positions: Literal["off", "count", "saved"] = Field(
        default="off",
        description=(
            "AD-1438: off counts nothing, unless perception_receipts_enabled is on, which needs the counts. "
            "count records, per think, how many Ward Room posts an agent's read marker "
            "passed without the agent being shown them, in the cognitive journal's ward_room_reads table (read it at "
            "/api/journal/ward-room-reads). It changes no marker and no prompt. BF-1174: saved counts too, and reads "
            "each channel from the agent's saved position, says how many posts were left out, and saves the position "
            "only after the think has answered."
        ),
    )
    context_ages_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "AD-1444: when on, each Ward Room item, bridge alert and system event in a crew member's proactive review "
            "prompt shows how long ago it was made, and a source whose read failed is named under its heading. It adds "
            "one short mark per item and no model call. Off: those sections are unchanged and a failed read leaves no "
            "trace in the prompt."
        ),
    )
    perception_receipts_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "AD-1454: when on, thinks of the agents leave receipts in the cognitive journal's ward_room_reads table. A "
            "proactive think has a row for the Ward Room, the bridge alerts and the system events: when each was read, "
            "whether the read failed, and how many items were shown and left out. AD-1457: a think outside the "
            "proactive loop (the answer to a Ward Room notice, a direct message, a game's move) has a row for the "
            "thread or the history that came with it, or for the request alone. It has that row if the ship still has "
            "the writer of receipts when the think ends: the writer is there before the first agent is made, and the "
            "stop of the ship takes it away just before it stops the journal. AD-1459: a receipt also has a row for each "
            "source that the agent added itself (memories, look-ups, orders, notices, its own reads), and a label that "
            "is equal for equal items. A write that fails is logged: it was not confirmed, and its rows may be there all "
            "the same. Ids, times, counts and labels, never text. "
            "Read them at /api/journal/perception-receipts. A receipt is one write per think. Where "
            "ward_room_read_positions is off, this setting also runs that counter, with its reads and its own write. It "
            "adds no model call and changes no prompt."
        ),
    )
    recall_rank: Literal["unranked", "live"] = Field(
        default="unranked",
        description=(
            "BF-1210: whether a crew member's rank counts for how much it recalls for a proactive think. unranked: the "
            "rank is the agent's rank attribute, as before. Normally there is none, and the recall tier is then "
            "enhanced, or higher by the clearance of its post or a grant of the Captain. live: the rank is that of "
            "its trust at that think, as it is for the tier of a direct message. It gives full for a Commander and "
            "oracle for a Senior (the numbers are in memory.recall_tiers), and the highest of rank, post and "
            "grant wins. A higher tier can put more memories into the prompt of each proactive think of that member. "
            "It adds no model call."
        ),
    )


class ProactiveScanConfig(BaseModel):
    """AD-763: scoping config for proactive scans (folders, calendars, filters).

    v1 scope: operator-tunable scoping for inbox and calendar connectors.
    Per-scan-type intervals are deferred to AD-763d (forward marker).
    """

    inbox: ProactiveScanInboxConfig = Field(default_factory=ProactiveScanInboxConfig)
    calendar: ProactiveScanCalendarConfig = Field(default_factory=ProactiveScanCalendarConfig)


class ChannelsConfig(BaseModel):
    """Channel adapter configurations."""

    discord: DiscordConfig = DiscordConfig()
    slack: SlackConfig = SlackConfig()
    webhook: WebhookConfig = WebhookConfig()


class CaptainsLogConfig(BaseModel):
    """Captain's Log daily-narrative configuration (AD-477)."""

    enabled: bool = True
    output_dir: Path = Path("data/captains_log")
    end_of_day_hour: int = 23  # local hour to trigger generation
    top_episodes_count: int = 5
    importance_threshold: int = 5


class PlanOfDayConfig(BaseModel):
    """Plan of the Day morning-summary configuration (AD-477)."""

    enabled: bool = True
    output_dir: Path = Path("data/plan_of_day")
    start_of_day_hour: int = 8
    include_alert_conditions: bool = True


class NavalOrganizationConfig(BaseModel):
    """Naval Organization Protocols (AD-477) — v1 ships Captain's Log + Plan of the Day."""

    captains_log: CaptainsLogConfig = Field(default_factory=CaptainsLogConfig)
    plan_of_day: PlanOfDayConfig = Field(default_factory=PlanOfDayConfig)


class KnowledgeEdgesConfig(BaseModel):
    """Knowledge Edge Store — typed-triple graph (AD-687).

    Default ``enabled=True`` is intentional and DEVIATES from the Wave-10
    transitional-flag convention. Rationale: this v1 ships an empty,
    write-only-when-called-by-consumers SQLite table. Consumers (Oracle
    Tier 6, Hebbian backfill, Dream Step 10) arrive in AD-688/689/690. With
    no consumers the store costs one CREATE TABLE IF NOT EXISTS at boot —
    invisible at runtime. Same precedent: ``CognitiveJournalConfig`` (also
    enabled=True for an infrastructure store).
    """
    enabled: bool = True
    db_path: str = "data/knowledge_edges.sqlite"
    max_traverse_hops: int = 3

    @field_validator("max_traverse_hops")
    @classmethod
    def _cap_hops(cls, v: int) -> int:
        if v < 1 or v > 3:
            raise ValueError(
                "knowledge_edges.max_traverse_hops must be in [1, 3] "
                "(MAX_HOPS_CEILING; research §Phase 1)"
            )
        return v


class KnowledgeEdgeClassificationConfig(BaseModel):
    """AD-692: Classification enforcement on knowledge graph edges.

    OSS extension point. Default ``enabled=True`` follows the same precedent
    as ``KnowledgeEdgesConfig`` — the wrapper is a transparent pass-through
    when ``requester_agent_id`` is ``None`` (system/internal callers,
    backward-compatible with Wave 37/38/39/40). Filtering only applies once
    consumers (Oracle Tier 6 via AD-688 plumbing) supply a requester id.
    """
    enabled: bool = True
    default_classification: str = "private"

    @field_validator("default_classification")
    @classmethod
    def _validate_default(cls, v: str) -> str:
        allowed = {"private", "department", "ship", "fleet"}
        if v.lower() not in allowed:
            raise ValueError(
                f"knowledge_edge_classification.default_classification "
                f"must be one of {sorted(allowed)}, got {v!r}"
            )
        return v.lower()


class EdgeBackfillConfig(BaseModel):
    """AD-689: One-shot backfill of ``knowledge_edges`` from existing data.

    Default ``enabled=True`` follows the same precedent as
    ``KnowledgeEdgesConfig`` — the warm-boot wirer is a no-op once the table
    has any rows (idempotency-by-row-count guard). The first cold boot after
    AD-689 lands populates the graph from ontology/Hebbian/episodes/DECISIONS;
    subsequent boots see ``find_edges(limit=1) != []`` and skip.
    """
    enabled: bool = True
    run_on_warm_boot: bool = True
    hebbian_threshold: float = 0.5
    force: bool = False
    decisions_paths: list[str] = Field(
        default_factory=lambda: [
            "DECISIONS.md",
            "decisions-era-1-genesis.md",
            "decisions-era-2-emergence.md",
            "decisions-era-3-product.md",
            "decisions-era-4-evolution.md",
        ]
    )

    @field_validator("hebbian_threshold")
    @classmethod
    def _check_threshold(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError("edge_backfill.hebbian_threshold must be in [0.0, 1.0]")
        return v


class ConsultationWorkspaceConfig(BaseModel):
    """AD-594a v1: Session-scoped consultation workspace registry.

    Default-True is intentional — the registry is read-only on boot (constructs
    an empty in-memory cache and ensures the ``consultations/`` subdir exists
    in Ship's Records). No automatic side effects until an agent calls
    ``runtime.consultation_workspaces.create(...)``. Same precedent as
    ``KnowledgeEdgesConfig`` / ``EdgeBackfillConfig``.
    """
    enabled: bool = True
    root_path: str = "consultations"
    input_processor: str = "passthrough"


class ConsultationDeliveryConfig(BaseModel):
    """AD-594d v1: Consultation delivery pipeline.

    Default-True is intentional — pipeline construction is read-only on boot
    (registers built-in adapters into an in-memory dict; no IO). Workspaces
    consume the pipeline only when an agent calls ``runtime.consultation_delivery
    .deliver(...)``. Same precedent as ``ConsultationWorkspaceConfig``.
    """
    enabled: bool = True
    # Adapter enablement — operators can disable individual adapters without
    # disabling the pipeline. Disabled adapters are not registered.
    local_file_enabled: bool = True
    github_enabled: bool = True
    # LocalFileAdapter: list of allowed destination root paths (absolute or
    # tilde-expandable). Empty = LocalFileAdapter registered with no roots
    # (rejects every delivery with "no allowed_roots configured").
    local_file_allowed_roots: list[str] = Field(default_factory=list)
    # GitHubAdapter: env var name from which the token is read at delivery time.
    github_token_env: str = "GITHUB_TOKEN"
    # Default approval requirement — used when a request does not specify
    # requires_approval explicitly via the dataclass default of False.
    default_requires_approval: bool = False


class ConsultationDispatchConfig(BaseModel):
    """AD-594c v1: Parallel execution dispatch.

    Default-True is intentional — dispatcher construction is read-only on boot
    (no IO; only resolves runtime.work_item_store + runtime.consultation_workspaces
    references). Side effects only fire when an agent calls
    ``runtime.consultation_dispatcher.dispatch(...)``. Same precedent as
    ``ConsultationWorkspaceConfig`` / ``ConsultationDeliveryConfig``.
    """
    enabled: bool = True
    # Default work_type used for WorkItems created by the dispatcher when a
    # plan spec does not specify one. "duty" is registered in the WorkTypeRegistry.
    default_work_type: str = "duty"
    # Tags applied to every dispatched WorkItem in addition to the workspace_id
    # tag — used by get_progress to scope list_work_items queries.
    default_tags: list[str] = Field(default_factory=lambda: ["consultation"])
    # Blocker escalation: emit PARALLEL_DISPATCH_BLOCKED when a spec's depends_on
    # set has been unmet for at least this many seconds since dispatch.
    blocker_threshold_seconds: float = 600.0
    # Progress event emission cadence (caller-driven; no internal timer in v1).
    # When True, get_progress() emits PARALLEL_DISPATCH_PROGRESS on each call.
    progress_subscription_enabled: bool = True
    # AD-858: pluggable plan decomposer. "markdown" preserves the v1
    # MarkdownPlanDecomposer behaviour; "llm" selects the semantic
    # LLMPlanDecomposer (single goal -> validated WorkItemSpec DAG).
    decomposer: Literal["markdown", "llm"] = "markdown"
    # AD-858: Safety Budget cap on how many sub-tasks the LLM decomposer may
    # emit for a single goal. Bounds unbounded fan-out.
    max_subtasks: int = 12
    # AD-858: LLM tier used by the semantic decomposer.
    decomposer_tier: str = "standard"


class HybridDispatchConfig(BaseModel):
    """AD-581 v1: Hybrid dispatch routing policy (581a + 581d).

    Default-True is intentional — DepartmentDispatcher construction is
    read-only on boot (no IO; only resolves runtime.hebbian_router +
    runtime.ontology references). The WorkItemRouter side-effect path
    activates only when a WORK_ITEM_CREATED event fires. Same precedent
    as ConsultationDispatchConfig / ConsultationDeliveryConfig.

    AD-581b order protocol additions are unconditional — declining or
    refusing an order is always available on OrderManager regardless of
    this config; the gate here governs the auto-routing layer only.
    """

    enabled: bool = True

    # AD-581d: Routing confidence thresholds.
    confidence_threshold: float = 0.4
    confidence_margin: float = 0.05
    min_hebbian_weight: float = 0.05

    # AD-581d: Per-(intent_type, agent_id) success-rate ring buffer.
    success_rate_window: int = 50
    min_samples_for_routing: int = 3

    # AD-581a: WorkItemRouter activation criteria.
    dispatchable_tags: list[str] = Field(default_factory=lambda: ["consultation"])

    @field_validator("confidence_threshold", "confidence_margin", "min_hebbian_weight")
    @classmethod
    def _weight_in_unit(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("weight must be in [0.0, 1.0]")
        return v

    @field_validator("success_rate_window")
    @classmethod
    def _window_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("success_rate_window must be >= 1")
        return v

    @field_validator("min_samples_for_routing")
    @classmethod
    def _min_samples_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("min_samples_for_routing must be >= 1")
        return v


class WorkBoardReconcilerConfig(BaseModel):
    """AD-876: periodic + warm-boot work-board reconciliation (Quartermaster).

    Requires ``hybrid_dispatch`` enabled — the reconciler re-dispatches through
    ``runtime.work_item_router``, which only exists when hybrid dispatch is
    wired. Default ``enabled=False`` is load-bearing: unlike
    ``HybridDispatchConfig.enabled`` (a read-only boot path), this gate guards a
    side-effecting ticker that unassigns / re-dispatches work items, so it ships
    off and is flipped by operator config.
    """

    enabled: bool = False  # transitional flag — default False (conv #14)
    interval_seconds: int = Field(default=300, ge=30, le=3600)
    warm_boot: bool = True
    scan_limit: int = Field(default=200, ge=1, le=2000)
    # AD-877: thrash guard — bounded re-route attempts before dead-letter
    # quarantine (metadata flag), and a per-item backoff between sweeps.
    max_reconcile_attempts: int = Field(default=3, ge=1, le=20)
    reconcile_backoff_seconds: int = Field(default=600, ge=0, le=86400)
    # AD-878: boot-race grace period — skip items younger than this age so a
    # mid-first-dispatch item is not reclaimed by the warm-boot sweep.
    min_item_age_seconds: int = Field(default=30, ge=0, le=600)
    # AD-880: reactive reclaim — subscribe to AGENT_REMOVED and reclaim the dead
    # agent's items immediately (additive to the periodic sweep). Default off.
    reactive_reclaim: bool = False  # transitional flag — default False (conv #14)
    # AD-881: live-but-stalled reroute — an in_progress item whose live assignee
    # made no board progress within this window is rerouted. updated_at is
    # last-mutation (not a heartbeat), so this is a coarse signal — default off.
    stall_timeout_seconds: int = Field(default=0, ge=0, le=86400)  # 0 = disabled
    # BF-752: the same staleness question for an in_progress item the router may
    # never dispatch — an AD-1165 promoted turn. Separate from the field above
    # because the risk is not symmetric. Rerouting a live-but-quiet DISPATCHABLE
    # item can replay work that was actually still running, which is why that one
    # is off by default. A non-dispatchable one is different: BF-730 already
    # established it can never be dispatched at all, so the only outcome is
    # ``strand_terminal`` — status ``failed`` with a recorded reason. That turns
    # an eternal ``in_progress`` into an honest ending and can replay nothing.
    #
    # Left at 0 the strand path is unreachable, which is how a work item that
    # died in a 2.5-minute LLM outage sat in_progress with nothing able to end
    # it. BF-730 measured stranded items idle between 23.5h and 182h.
    #
    # 4h, not minutes: updated_at is last board-mutation, so a promoted turn
    # doing long quiet work must not be declared dead. Well inside BF-730's
    # measured range, far outside any plausible live turn.
    strand_timeout_seconds: int = Field(default=14_400, ge=0, le=604_800)


class WorkforceConfig(BaseModel):
    """Workforce Scheduling Engine configuration (AD-496)."""
    enabled: bool = False
    tick_interval_seconds: float = 10.0
    default_capacity: int = 1           # Default concurrent task limit per agent
    custom_work_types: list[dict] = []
    custom_templates: list[dict] = []
    template_config_path: str = "config/work_templates.yaml"


class AdmissionConfig(BaseModel):
    """AD-1346 M3c (#1604): the switch of the shadow admission decision (epic #1601).

    While ``shadow_enabled`` is true (the default), ``ProbOSRuntime.start`` builds the shadow admission
    store, its recorder and the service; while it is false the runtime builds none of them. Shadow mode
    never blocks and never charges (#1604 property 6). Read once, by ``ProbOSRuntime.start``; a change
    takes effect at the next start.
    """

    shadow_enabled: bool = True


class AgentWorkConfig(BaseModel):
    """AD-1347 S1 (#1627): work crew agents create for themselves and request from colleagues.

    Default off: while off the runtime builds no service and workforce.db gains no table. Every count
    is of work items; open means not done, cancelled or failed. The rate counts items created in the
    trailing hour, whatever their status. The TTL applies to every agent-created item.
    """

    enabled: bool = False
    max_open_per_agent: int = Field(default=3, ge=1, le=50)
    max_open_per_department: int = Field(default=8, ge=1, le=200)
    max_open_ship: int = Field(default=24, ge=1, le=500)
    max_created_per_agent_per_hour: int = Field(default=6, ge=1, le=100)
    ttl_seconds: int = Field(default=86_400, ge=60, le=604_800)
    max_depth: int = Field(default=2, ge=1, le=5)

    @model_validator(mode="after")
    def _validate_caps_fit_the_ship(self) -> "AgentWorkConfig":
        """A per-agent or per-department cap above the ship cap could never be reached."""
        if self.max_open_per_agent > self.max_open_ship or self.max_open_per_department > self.max_open_ship:
            raise ValueError("agent_work: max_open_per_agent and max_open_per_department cannot exceed max_open_ship")
        return self


class ArchivePromotionConfig(BaseModel):
    """AD-1341 S5 (#1569): continuous promotion into the Ship's Archive, a dream step.

    Default off, so the criteria can be calibrated (#1569 Decision 7): while off, the archive is written only by
    ``probos reset``. ``settle_hours`` keeps the Captain's review (``probos archive pending``, ``probos archive veto``)
    open for that long after a source's last update; ``max_per_cycle`` bounds the new entries one full dream cycle
    writes.
    """

    enabled: bool = False
    settle_hours: float = Field(default=24.0, ge=0.0, le=720.0)
    max_per_cycle: int = Field(default=8, ge=1, le=100)


class QualificationConfig(BaseModel):
    """Configuration for the Crew Qualification Battery (AD-566)."""

    enabled: bool = True
    baseline_auto_capture: bool = True
    significance_threshold: float = 0.15
    test_timeout_seconds: float = 60.0

    # AD-595e: Qualification Gate Enforcement
    enforcement_enabled: bool = False
    enforcement_log_only: bool = True

    # AD-642: Communication Quality Benchmarks
    communication_benchmarks: CommunicationBenchmarksConfig = CommunicationBenchmarksConfig()

    # AD-566c: Drift Detection Pipeline
    drift_check_enabled: bool = True
    # BF-1019: the interval between crew-wide checks, in vessel-active seconds (1 week).
    drift_check_interval_seconds: float = Field(default=604800.0, gt=0.0)
    drift_warning_sigma: float = 2.0    # Counselor alert threshold
    drift_critical_sigma: float = 3.0   # Bridge/Captain alert threshold
    drift_min_samples: int = 3          # Minimum data points before drift analysis
    drift_history_window: int = 20      # Max historical results for stats
    drift_cooldown_seconds: float = 3600.0  # Min time between alerts per agent+test
    drift_check_tiers: list[int] = [1, 2, 3]  # AD-566d/e: Which tiers the drift scheduler runs
    # BF-1019: each boot looks first after this many seconds; an overdue check starts then.
    drift_check_settle_seconds: float = Field(default=900.0, gt=0.0, le=86400.0)
    # BF-1019: the scheduler starts a due crew-wide check itself only when this is true. A
    # qualification test reaches the crew without the trial disclosure AD-1374 (#1929) adds,
    # so the default is false; /qualify run starts a check by hand.
    drift_check_auto_run: bool = False
    # AD-1374 S1 (#1929): when true, a qualification session tells the agent it is a test and each
    # result row records whether its probes carried that notice. Conditions: the module docstring of
    # probos.cognitive.qualification_notice. Arming it changes what the crew is shown: the Captain's call.
    session_notice_enabled: bool = False
    # AD-1428 S4 (#2076): when true, the runtime registers the hidden-profile trial probe (tier 3), so a crew-wide
    # check that runs tier 3 runs it. It sends prompts only inside a qualification session, so it also needs
    # session_notice_enabled. Conditions: the module docstring of probos.cognitive.hidden_profile_probe. Arming it
    # sends trial prompts to three crew members: the Captain's call.
    hidden_profile_probe_enabled: bool = False
    # AD-1362 (#1859): when true, the runtime registers the answer arm of the near-miss recall probes (tier 2): about
    # 18 prompts to an agent in each run. It sends them only inside a qualification session, so it also needs
    # session_notice_enabled. Conditions: the docstring of probos.cognitive.memory_probes.DistractorAnswerProbe.
    # Arming it sends trial prompts to the crew: the Captain's call.
    distractor_answer_probe_enabled: bool = False

    # AD-729b: peer-observation conduct training module path + gate.
    peer_observation_module_path: str = Field(
        default="config/manuals/peer_observation_conduct.yaml",
        description=(
            "AD-729b: training module YAML path. Loaded at Boot Camp graduation "
            "gate when peer_observation_certification_required is True."
        ),
    )
    peer_observation_certification_required: bool = Field(
        default=False,
        description=(
            "AD-729b: when True, Boot Camp / Qualification gates block "
            "advancement unless the peer-observation conduct module is "
            "passed. Default False — flips to True after AD-729a Standing "
            "Orders ship."
        ),
    )


class NatsConfig(BaseModel):
    """NATS event bus configuration (AD-637)."""

    enabled: bool = Field(
        default=False,
        validate_default=True,
        description="Enable NATS event bus. Overridden by PROBOS_NATS_ENABLED env var.",
    )

    @field_validator("enabled", mode="before")
    @classmethod
    def _env_override_enabled(cls, v: Any) -> Any:
        """BF-245: Allow env var to force-disable NATS in test workers."""
        env_val = os.environ.get("PROBOS_NATS_ENABLED")
        if env_val is not None:
            return env_val.lower() in ("true", "1", "yes")
        return v

    url: str = "nats://localhost:4222"
    connect_timeout_seconds: float = 5.0
    max_reconnect_attempts: int = 60
    reconnect_time_wait_seconds: float = 2.0
    drain_timeout_seconds: float = 5.0

    # JetStream
    jetstream_enabled: bool = True
    jetstream_domain: str | None = None  # For leaf node isolation

    # Subject prefix — derived from ship DID at runtime, fallback for local
    subject_prefix: str = "probos.local"

    # BF-230: JetStream publish timeout (seconds) — raised from nats-py default
    # to tolerate CPU load spikes. Applied per-publish, not connection-level.
    js_publish_timeout: float = 5.0


class SelfDistillationConfig(BaseModel):
    """Configuration for AD-487 self-distillation v1 (Map step only)."""

    enabled: bool = True
    rate_limit_hours: int = 24
    llm_timeout_seconds: float = 30.0
    max_sub_topics: int = 5
    db_path: Path = Path("data/agent_probes.db")
    # v1: pattern set is hardcoded; register_pattern is runtime-only.
    # v1: 5 federation-tier boundaries + 6 detection patterns are hardcoded.
    # register_pattern is runtime-only. Active blocking is AD-511b.
    # v1: 9 default modules are hardcoded. register_module is runtime-only.
    # Progression tracking, competency assessment, and Standing Orders
    # integration are deferred to AD-507b/c/d.


class SelfContradictionRecallConfig(BaseModel):  # AD-1293 (#1200)
    """Whether an episode contradicted by its own act-record is offered as evidence.

    Default ON for the reason ``WriteClaimGuardConfig`` above already records:
    this is a safety control, not a capability, and a default-OFF control
    defends nothing (#13(a), the AD-1157 failure mode). Safe on because the
    marker is empty unless a durable-write channel actually ran and wrote
    nothing, so a ship with no such channel wired recalls byte-identically.

    The episode is never deleted or rewritten -- it stays reachable by id
    through ``get_by_ids`` and every HISTORY surface. This repo supersedes.
    """

    enabled: bool = Field(
        default=True,
        description=(
            "AD-1293 (#1200): exclude episodes whose own write ledger "
            "contradicted them from EVIDENCE recall (anything whose result can "
            "reach an LLM prompt), while keeping them retrievable as history. "
            "Reads no reply text -- the marker is structural, stamped at encode "
            "time from the turn's WriteLedger. Turning this off restores "
            "pre-AD-1293 recall exactly."
        ),
    )


class DmMeshSynthesisConfig(BaseModel):  # BF-629
    """BF-629: after a requires_reflect inline mesh read (web_search / read_page)
    on the conversational path, make ONE LLM pass so the originating agent
    REASONS over the result in its own voice (search -> reason -> answer), like an
    agentic tool-use loop, instead of pasting raw links/page dumps verbatim.

    Default OFF in the model (deterministic tests + safe-by-default); enabled in
    config/system.yaml so the running instance gets the Copilot-parity behavior
    (the AD-935 pattern). Honest-degrade: a missing client / empty / raised
    response keeps the verbatim render, so a degraded LLM never drops the
    Captain's results."""
    enabled: bool = False
    tier: str = "standard"
    max_tokens: int = 700


class M365Config(BaseModel):
    """AD-749: Microsoft 365 integration configuration.
    
    OSS (personal): single-user OAuth device-code flow with local token caching.
    Commercial: multi-tenant SSO + enterprise policy extensions (not in OSS).
    """

    enabled: bool = False
    client_id: str | None = None
    authority: str = "https://login.microsoftonline.com/common"
    scopes: list[str] = Field(
        default_factory=lambda: ["https://graph.microsoft.com/.default"]
    )
    cache_dir: str = "~/.probos/m365_cache"

    @field_validator("cache_dir")
    @classmethod
    def _expand_cache_dir(cls, v: str) -> str:
        return os.path.expanduser(v)


class OfficeSkillsConfig(BaseModel):
    """AD-755: Local office-document skills and template registry config."""

    enabled: bool = False
    template_dir: str = "~/.probos/templates"
    output_dir: str = "~/.probos/output"

    @field_validator("template_dir")
    @classmethod
    def _expand_template_dir(cls, v: str) -> str:
        return os.path.expanduser(v)

    @field_validator("output_dir")
    @classmethod
    def _expand_output_dir(cls, v: str) -> str:
        return os.path.expanduser(v)


class DependencyConfig(BaseModel):
    """AD-838c: Dynamic dependency installation for the task path.

    Distinct from SelfModConfig — this governs whether runtime task execution
    may install missing third-party packages (Copilot-style ask-before-install),
    independent of the self-modification pipeline.

    AD-1222: the auto-approve tier is declared HERE rather than borrowed from
    ``self_mod.allowed_imports``. Those lists answer different questions —
    *which imports may appear in generated code* is a code-safety allowlist,
    *which packages install without asking the Captain* is an authority grant —
    and reusing one for the other meant nobody ever chose the second. Measured
    2026-08-07: the borrowed list carried 16 third-party entries, 5 of them not
    installed, so enabling dynamic install silently granted no-prompt
    installation of feedparser, chardet, toml, markdown and psutil. Benign
    packages, unchosen authority. Design Principle 13(a): a capability ceiling
    must be a decision, never an inheritance.
    """

    dynamic_install_enabled: bool = False
    dynamic_install_policy: Literal["whitelist", "prompt_unlisted"] = "prompt_unlisted"
    dynamic_install_deny: list[str] = Field(default_factory=list)
    auto_approve_imports: list[str] = Field(
        default_factory=lambda: [
            # Standard library only. Anything else asks the Captain, which is
            # what ``prompt_unlisted`` already promises. Kept explicit rather
            # than derived from ``sys.stdlib_module_names`` so that widening
            # the tier is a visible edit in a diff, not a Python version bump.
            "asyncio", "base64", "calendar", "collections", "contextlib",
            "copy", "csv", "dataclasses", "datetime", "decimal", "difflib",
            "enum", "fnmatch", "fractions", "functools", "glob", "hashlib",
            "html", "io", "itertools", "json", "logging", "math", "os",
            "pathlib", "pprint", "random", "re", "secrets", "shutil",
            "statistics", "string", "struct", "sys", "tempfile", "textwrap",
            "time", "typing", "urllib", "uuid", "xml",
        ],
        description=(
            "AD-1222: packages that install with no Captain prompt. Everything "
            "else files an install request (AD-1220). Stdlib-only by default: "
            "installing a third-party package is an authority grant and should "
            "be asked for, not inherited from the self-mod import allowlist."
        ),
    )


class DeviceConfig(BaseModel):
    """AD-843b: probationary Beta trust prior for paired devices (brain->limb tier).

    Mirrors ``FederationPeerTrustConfig``. Default Beta(1, 3) -> E[trust] = 0.25.
    Consumed when AD-843c constructs the ``DeviceNodeRegistry`` with a real
    ``TrustNetwork``; inert until then (no registry is wired in 843b).
    """

    enabled: bool = False  # AD-843c-1: gate device.notify bus subscription (default OFF)
    probationary_alpha: float = Field(default=1.0, gt=0.0)
    probationary_beta: float = Field(default=3.0, gt=0.0)


class ProtectedExecutionConfig(BaseModel):
    """Default-off strict protected-execution authority configuration."""

    enabled: bool = False
    profile: Literal["ordinary", "strict"] = "ordinary"
    witness_filename: str = "execution_authority.db"
    witness_busy_timeout_ms: int = Field(default=5000, ge=1, le=60000)
    protected_installation_root: str = ""
    policy_path: str = ""
    worker_write_roots: list[str] = Field(default_factory=list)
    effect_broker_enabled: bool = False
    effect_lease_seconds: int = Field(default=120, ge=1, le=3600)
    effect_max_attempts: int = Field(default=3, ge=1, le=10)

    @field_validator("witness_filename")
    @classmethod
    def validate_witness_filename(cls, value: str) -> str:
        candidate = Path(value)
        if (
            not value
            or candidate.is_absolute()
            or candidate.name != value
            or not value.endswith(".db")
            or ".." in candidate.parts
        ):
            raise ValueError(
                "witness_filename must be a basename ending in .db"
            )
        return value

    @model_validator(mode="after")
    def validate_strict_profile(self) -> "ProtectedExecutionConfig":
        if self.effect_broker_enabled and self.profile != "strict":
            raise ValueError(
                "effect_broker_enabled requires strict protected execution"
            )
        if self.profile != "strict":
            return self
        if not self.enabled:
            raise ValueError("strict protected execution requires enabled=true")
        for field_name in ("protected_installation_root", "policy_path"):
            value = getattr(self, field_name)
            if not value or not Path(value).is_absolute():
                raise ValueError(
                    f"strict protected execution requires absolute {field_name}"
                )
        return self


class SystemConfig(BaseModel):
    """Root configuration model."""

    system: SystemInfo = SystemInfo()
    pools: PoolConfig = PoolConfig()
    mesh: MeshConfig = MeshConfig()
    consensus: ConsensusConfig = ConsensusConfig()
    cognitive: CognitiveConfig = CognitiveConfig()
    health_probe_interval_seconds: float = 30.0  # BF-246: Periodic LLM connectivity probe
    memory: MemoryConfig = MemoryConfig()
    dreaming: DreamingConfig = DreamingConfig()
    dream_wm: DreamWMConfig = DreamWMConfig()  # AD-671
    scaling: ScalingConfig = ScalingConfig()
    federation: FederationConfig = FederationConfig()
    self_mod: SelfModConfig = SelfModConfig()
    device: DeviceConfig = DeviceConfig()  # AD-843b (probationary device trust prior)
    os_activity: OSActivityConfig = Field(default_factory=OSActivityConfig)  # AD-1054 (default OFF)
    grounding: GroundingConfig = Field(default_factory=GroundingConfig)  # AD-1119 (default OFF)
    dependency: DependencyConfig = Field(default_factory=DependencyConfig)  # AD-838c
    execution: ExecutionConfig = ExecutionConfig()  # AD-993/994 (default OFF)
    protected_execution: ProtectedExecutionConfig = Field(
        default_factory=ProtectedExecutionConfig
    )
    hooks: HooksConfig = HooksConfig()  # AD-1004 (default OFF)
    packs: PacksConfig = Field(default_factory=lambda: PacksConfig())  # AD-1003c (default OFF)
    skills_marketplace: SkillsMarketplaceConfig = Field(default_factory=SkillsMarketplaceConfig)  # AD-813 (default OFF)
    workstations: WorkstationsConfig = Field(default_factory=WorkstationsConfig)  # AD-1022 (default OFF)
    qa: QAConfig = QAConfig()
    knowledge: KnowledgeConfig = KnowledgeConfig()
    records: RecordsConfig = RecordsConfig()
    archive: ArchiveConfig = ArchiveConfig()
    telemetry: TelemetryConfig = TelemetryConfig()  # AD-461
    post_budget_telemetry: PostBudgetTelemetryConfig = PostBudgetTelemetryConfig()  # BF-238
    confidence: ConfidenceConfig = ConfidenceConfig()  # AD-444
    belief_revision: BeliefRevisionConfig = BeliefRevisionConfig()  # AD-1426 (default OFF)
    lint: LintConfig = LintConfig()  # AD-563
    quality_trigger: QualityTriggerConfig = QualityTriggerConfig()  # AD-564
    quality_router: QualityRouterConfig = QualityRouterConfig()  # AD-565
    onboarding: OnboardingConfig = OnboardingConfig()
    holodeck_scenarios: HolodeckScenarioConfig = HolodeckScenarioConfig()
    team_simulations: HolodeckTeamSimulationConfig = HolodeckTeamSimulationConfig()
    skill_requests: SkillRequestConfig = SkillRequestConfig()  # AD-906
    naming: NamingConfig = NamingConfig()  # AD-499
    runtime_overrides: RuntimeOverridesConfig = RuntimeOverridesConfig()  # AD-468
    utility_agents: UtilityAgentsConfig = UtilityAgentsConfig()
    swe_specialists: SoftwareEngineerSpecialistsConfig = Field(
        default_factory=SoftwareEngineerSpecialistsConfig
    )
    native_swe_harness: NativeSWEHarnessConfig = Field(
        default_factory=NativeSWEHarnessConfig,
        description="AD-549: Native SWE agentic harness configuration.",
    )
    agentic_loop: AgenticLoopConfig = Field(
        default_factory=AgenticLoopConfig,
        description="AD-1146: AgenticLoop wire-protocol configuration.",
    )
    ward_room: WardRoomConfig = WardRoomConfig()
    group_chat: GroupChatConfig = GroupChatConfig()  # AD-915
    visiting_officers: VisitingOfficersConfig = VisitingOfficersConfig()  # AD-701
    workflow_cron: WorkflowCronTriggerConfig = WorkflowCronTriggerConfig()  # AD-707
    query_planner: QueryPlannerConfig = QueryPlannerConfig()  # Memvid pattern 1
    assignments: AssignmentConfig = AssignmentConfig()
    bridge_alerts: BridgeAlertConfig = BridgeAlertConfig()
    firewall: FirewallConfig = FirewallConfig()
    security: SecurityConfig = SecurityConfig()  # AD-455
    auth: AuthConfig = Field(default_factory=AuthConfig)  # AD-722b-1 (Wave 161)
    emergent_detector: EmergentDetectorConfig = EmergentDetectorConfig()
    emergence_collector: "EmergenceCollectorConfig" = Field(
        default_factory=lambda: EmergenceCollectorConfig()
    )  # AD-454
    novelty_gate: NoveltyGateConfig = NoveltyGateConfig()
    earned_agency: EarnedAgencyConfig = EarnedAgencyConfig()
    duty_schedule: DutyPolicyConfig = Field(default_factory=DutyPolicyConfig)
    proactive_cognitive: ProactiveCognitiveConfig = ProactiveCognitiveConfig()
    proactive_scan: ProactiveScanConfig = Field(default_factory=ProactiveScanConfig)  # AD-763
    persistent_tasks: PersistentTasksConfig = PersistentTasksConfig()
    channels: ChannelsConfig = ChannelsConfig()
    m365: M365Config = Field(default_factory=M365Config)  # AD-749
    office_skills: OfficeSkillsConfig = Field(default_factory=OfficeSkillsConfig)  # AD-755
    medical: MedicalConfig = MedicalConfig()
    counselor: CounselorConfig = CounselorConfig()
    circuit_breaker: CircuitBreakerConfig = CircuitBreakerConfig()
    trait_adaptive: TraitAdaptiveConfig = TraitAdaptiveConfig()  # AD-494
    concurrency: ConcurrencyConfig = ConcurrencyConfig()  # AD-672
    trust_dampening: TrustDampeningConfig = TrustDampeningConfig()
    emergence_metrics: EmergenceMetricsConfig = EmergenceMetricsConfig()
    emergent_leadership: EmergentLeadershipConfig = EmergentLeadershipConfig()  # AD-439
    orders: OrdersConfig = OrdersConfig()  # AD-440
    validation_framework: ValidationFrameworkConfig = ValidationFrameworkConfig()  # AD-451
    pre_flight: PreFlightConfig = PreFlightConfig()  # AD-458
    engineering: EngineeringConfig = EngineeringConfig()  # AD-457
    degradation: DegradationConfig = DegradationConfig()  # AD-459
    infodynamic: InfodynamicConfig = InfodynamicConfig()  # AD-491
    infrastructure: InfrastructureConfig = InfrastructureConfig()  # AD-466
    security_infra: SecurityInfraConfig = SecurityInfraConfig()  # AD-456
    ground_truth: GroundTruthConfig = GroundTruthConfig()  # AD-528
    operations: OperationsConfig = OperationsConfig()  # AD-467
    model_routing: ModelRoutingConfig = ModelRoutingConfig()  # AD-463
    ready_room: ReadyRoomConfig = ReadyRoomConfig()  # AD-475
    dept_profiles: DepartmentProfilesConfig = DepartmentProfilesConfig()  # AD-656
    eps: EPSConfig = EPSConfig()  # AD-469
    mcp: MCPConfig = MCPConfig()  # AD-449
    mcp_app_host: MCPAppHostConfig = Field(default_factory=MCPAppHostConfig)  # AD-597
    browser_tool: BrowserToolConfig = Field(default_factory=BrowserToolConfig)  # AD-706
    avatars: AvatarsConfig = Field(default_factory=AvatarsConfig)  # AD-721
    avatar_telemetry: AvatarTelemetryConfig = Field(default_factory=AvatarTelemetryConfig)  # AD-722
    dm_sanity_gate: DmSanityGateConfig = Field(default_factory=DmSanityGateConfig)  # AD-724
    dm_targeted_lookup: DmTargetedLookupConfig = Field(default_factory=DmTargetedLookupConfig)  # AD-725 (Wave 159)
    dm_deliberate: DmDeliberateConfig = Field(default_factory=DmDeliberateConfig)  # AD-934
    dm_agentic: DmAgenticConfig = Field(default_factory=DmAgenticConfig)  # AD-1065
    write_claim_guard: WriteClaimGuardConfig = Field(default_factory=WriteClaimGuardConfig)  # AD-1285 (#1087)
    self_contradiction_recall: SelfContradictionRecallConfig = Field(default_factory=SelfContradictionRecallConfig)  # AD-1293 (#1200)
    agentic_tools: AgenticToolsConfig = Field(default_factory=AgenticToolsConfig)  # AD-1072
    repair: RepairConfig = Field(default_factory=RepairConfig)  # AD-1172
    approval_inbox: ApprovalInboxConfig = Field(default_factory=ApprovalInboxConfig)  # AD-1154
    dm_mesh_synthesis: DmMeshSynthesisConfig = Field(default_factory=DmMeshSynthesisConfig)  # BF-629
    attachments: AttachmentsConfig = Field(default_factory=AttachmentsConfig)  # AD-720
    cloud_pickers: CloudPickersConfig = Field(default_factory=CloudPickersConfig)  # AD-720c
    lipsync: LipSyncConfig = Field(default_factory=LipSyncConfig)  # AD-721b-1 (Wave 155)
    tts: TTSConfig = Field(default_factory=TTSConfig)  # AD-738 (Wave 157)
    music: MusicConfig = Field(default_factory=MusicConfig)  # AD-1378 (#1935), off by default
    hearing: HearingConfig = Field(default_factory=HearingConfig)  # AD-1378 S1 (#1935), off by default
    lessons: LessonsConfig = Field(default_factory=LessonsConfig)  # AD-1378 S2 (#1935), off by default
    spatial_explorer: SpatialExplorerConfig = Field(default_factory=SpatialExplorerConfig)  # AD-520
    knowledge_browser: KnowledgeBrowserConfig = Field(default_factory=KnowledgeBrowserConfig)  # AD-562
    extensions: ExtensionsConfig = Field(default_factory=ExtensionsConfig)  # AD-481
    observability_bridge: ObservabilityBridgeConfig = Field(default_factory=ObservabilityBridgeConfig)  # AD-641a
    threshold_alerts: ThresholdAlertConfig = Field(default_factory=ThresholdAlertConfig)  # AD-695
    ward_room_hebbian: WardRoomHebbianConfig = Field(default_factory=WardRoomHebbianConfig)  # AD-641b
    perception: PerceptionConfig = Field(default_factory=PerceptionConfig)  # AD-733 (Wave 170)
    wake_word: WakeWordConfig = Field(default_factory=WakeWordConfig)  # AD-705c (Wave 179)
    engineering_sensors: EngineeringSensorsConfig = Field(default_factory=EngineeringSensorsConfig)  # AD-641f
    learned_shortcuts: LearnedShortcutsConfig = Field(default_factory=LearnedShortcutsConfig)  # AD-641e
    thread_priority: ThreadPriorityConfig = Field(default_factory=ThreadPriorityConfig)  # AD-641c
    deliberation: DeliberationConfig = Field(default_factory=DeliberationConfig)  # AD-641d
    behavioral_metrics: BehavioralMetricsConfig = BehavioralMetricsConfig()
    event_log: EventLogConfig = EventLogConfig()
    cognitive_journal: CognitiveJournalConfig = CognitiveJournalConfig()
    knowledge_edges: KnowledgeEdgesConfig = Field(default_factory=KnowledgeEdgesConfig)  # AD-687
    knowledge_edge_classification: KnowledgeEdgeClassificationConfig = Field(
        default_factory=KnowledgeEdgeClassificationConfig
    )  # AD-692
    edge_backfill: EdgeBackfillConfig = Field(default_factory=EdgeBackfillConfig)  # AD-689
    communications: CommunicationsConfig = CommunicationsConfig()
    workforce: WorkforceConfig = WorkforceConfig()
    admission: AdmissionConfig = Field(default_factory=AdmissionConfig)  # AD-1346 M3c (#1604): the shadow admission switch
    agent_work: AgentWorkConfig = Field(default_factory=AgentWorkConfig)  # AD-1347 S1 (#1627)
    archive_promotion: ArchivePromotionConfig = Field(default_factory=ArchivePromotionConfig)  # AD-1341 S5 (default OFF)
    temporal: TemporalConfig = TemporalConfig()
    qualification: QualificationConfig = QualificationConfig()
    orientation: OrientationConfig = OrientationConfig()
    social_verification: SocialVerificationConfig = SocialVerificationConfig()
    anomaly_window: AnomalyWindowConfig = AnomalyWindowConfig()  # AD-673
    working_memory: WorkingMemoryConfig = WorkingMemoryConfig()
    predictive_branching: PredictiveBranchingConfig = PredictiveBranchingConfig()  # AD-633
    self_improvement: SelfImprovementConfig = SelfImprovementConfig()  # AD-482
    memory_budget: MemoryBudgetConfig = MemoryBudgetConfig()  # AD-573
    metabolism: MetabolismConfig = MetabolismConfig()  # AD-670
    pinned_knowledge: PinnedKnowledgeConfig = PinnedKnowledgeConfig()  # AD-579a
    temporal_validity: TemporalValidityConfig = TemporalValidityConfig()  # AD-579b
    task_context: TaskContextConfig = TaskContextConfig()  # AD-586
    question_adaptive: QuestionAdaptiveConfig = QuestionAdaptiveConfig()  # AD-602
    storage_gate: StorageGateConfig = StorageGateConfig()  # AD-610
    salience: SalienceConfig = SalienceConfig()  # AD-668
    sensorium: SensoriumConfig = SensoriumConfig()  # AD-666
    source_tracing: SourceTracingConfig = SourceTracingConfig()
    observable_state: ObservableStateConfig = ObservableStateConfig()
    llm_rate: LLMRateConfig = LLMRateConfig()  # AD-617
    sub_task: SubTaskConfig = SubTaskConfig()  # AD-632a
    boot_camp: BootCampConfig = BootCampConfig()  # AD-638
    ship_state_snapshot: ShipStateSnapshotConfig = Field(
        default_factory=ShipStateSnapshotConfig
    )  # AD-683
    tiered_trust: TieredTrustConfig = TieredTrustConfig()  # AD-640
    chain_tuning: ChainTuningConfig = ChainTuningConfig()  # AD-639
    chain_optimizer: ChainOptimizerConfig = ChainOptimizerConfig()  # AD-659
    chain_optimizer_counselor: ChainOptimizerCounselorConfig = ChainOptimizerCounselorConfig()  # AD-659c
    causal_reasoning: CausalReasoningConfig = CausalReasoningConfig()  # AD-660
    diagnostic_context: DiagnosticContextConfig = Field(
        default_factory=DiagnosticContextConfig
    )  # AD-661
    nl_graph_query: NLGraphQueryConfig = Field(
        default_factory=NLGraphQueryConfig
    )  # AD-691
    clinical_telemetry: ClinicalTelemetryConfig = Field(
        default_factory=ClinicalTelemetryConfig
    )  # AD-635
    consultation_workspaces: ConsultationWorkspaceConfig = Field(
        default_factory=ConsultationWorkspaceConfig
    )  # AD-594a
    consultation_delivery: ConsultationDeliveryConfig = Field(
        default_factory=ConsultationDeliveryConfig
    )  # AD-594d
    consultation_dispatch: ConsultationDispatchConfig = Field(
        default_factory=ConsultationDispatchConfig
    )  # AD-594c
    capability_triage: CapabilityTriageConfig = Field(
        default_factory=CapabilityTriageConfig
    )  # AD-854
    agentic_dispatch: AgenticDispatchConfig = Field(
        default_factory=AgenticDispatchConfig
    )  # AD-856
    hybrid_dispatch: HybridDispatchConfig = Field(
        default_factory=HybridDispatchConfig
    )  # AD-581 v1 (sub-ADs 581a/b/d)
    work_board_reconciler: WorkBoardReconcilerConfig = Field(
        default_factory=WorkBoardReconcilerConfig
    )  # AD-876
    process_chain_registry: ProcessChainRegistryConfig = Field(
        default_factory=ProcessChainRegistryConfig
    )  # AD-647b
    knowledge_loading: KnowledgeLoadingConfig = KnowledgeLoadingConfig()  # AD-585
    step_instruction: StepInstructionConfig = StepInstructionConfig()  # AD-651
    agent_tiers: AgentTierConfig = AgentTierConfig()  # AD-571
    operational_status: OperationalStatusConfig = OperationalStatusConfig()  # AD-571b
    risk_tiers: RiskTierConfig = RiskTierConfig()  # AD-676
    procedural_bridge: BridgeConfig = BridgeConfig()  # AD-572
    nats: NatsConfig = NatsConfig()  # AD-637
    bill: BillConfig = BillConfig()  # AD-618b
    consultation: ConsultationConfig = ConsultationConfig()  # AD-594
    expertise: ExpertiseConfig = ExpertiseConfig()  # AD-600
    creative_expression: CreativeExpressionConfig = Field(default_factory=CreativeExpressionConfig)  # AD-525
    classification_gate: ClassificationGateConfig = Field(default_factory=ClassificationGateConfig)  # AD-530
    autonomy_boundaries: AutonomyBoundariesConfig = Field(default_factory=AutonomyBoundariesConfig)  # AD-511
    crew_development: CrewDevelopmentConfig = Field(default_factory=CrewDevelopmentConfig)  # AD-507
    # AD-1270 (#1324): boot_camp_phase (AD-509) was removed; a config that still sets it loads.
    discovery_learning: DiscoveryLearningConfig = Field(default_factory=DiscoveryLearningConfig)  # AD-512
    scoped_cognition: ScopedCognitionConfig = Field(default_factory=ScopedCognitionConfig)  # AD-508
    workspace_ontology: WorkspaceOntologyConfig = Field(default_factory=WorkspaceOntologyConfig)  # AD-478
    gap_pipeline_extensions: GapPipelineExtensionsConfig = Field(default_factory=GapPipelineExtensionsConfig)  # AD-539c/d
    spreading_activation: SpreadingActivationConfig = SpreadingActivationConfig()  # AD-604
    thought_store: ThoughtStoreConfig = ThoughtStoreConfig()  # AD-606
    retroactive: RetroactiveConfig = RetroactiveConfig()  # AD-608
    distillation: DistillationConfig = DistillationConfig()  # AD-609
    reconsolidation: ReconsolidationConfig = ReconsolidationConfig()  # AD-574
    naval_organization: NavalOrganizationConfig = Field(default_factory=NavalOrganizationConfig)  # AD-477
    self_distillation: SelfDistillationConfig = SelfDistillationConfig()  # AD-487
    spc: SPCConfig = Field(default_factory=SPCConfig)  # AD-522 v1
    desktop: DesktopConfig = Field(default_factory=DesktopConfig)  # AD-751
    discovery: DiscoveryConfig = Field(default_factory=DiscoveryConfig)  # AD-708e

    @field_validator("health_probe_interval_seconds")
    @classmethod
    def _validate_probe_interval(cls, v: float) -> float:
        if v < 5.0:
            raise ValueError(
                "health_probe_interval_seconds must be >= 5.0 to avoid hammering a recovering proxy"
            )
        return v


def drop_null_sections(document: dict[str, Any]) -> dict[str, Any]:
    """Return ``document`` without its top-level ``None`` values.

    YAML sections with all values commented out parse as key: None; dropping them lets pydantic use
    the section's defaults instead of failing validation. load_config and the HXI config save
    (routers/config.py, #1414 item 3) share this rule.
    """
    return {k: v for k, v in document.items() if v is not None}


def load_config(path: str | Path) -> SystemConfig:
    """Load and validate system config from a YAML file."""
    path = Path(path)
    if not path.exists():
        return SystemConfig()
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return SystemConfig.model_validate(drop_null_sections(raw))
