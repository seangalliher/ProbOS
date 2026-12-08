"""Typed result dataclasses for startup phase outputs (AD-517).

Each phase function returns one of these so ProbOSRuntime.start() can
assign created services to ``self``.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.execution.workspace_results import UnavailableWorkspaceResults, WorkspaceResults

if TYPE_CHECKING:
    from probos.acm import AgentCapitalService
    from probos.agent_onboarding import AgentOnboardingService
    from probos.approval_authority import ApprovalAuthorityStore
    from probos.decision_pre_clearance import DecisionPreClearanceStore
    from probos.continue_extension_permits import SqliteContinueExtensionPermitStore
    from probos.execution.command_approvals import SqliteCommandApprovalStore  # AD-1328 S2b
    from probos.assignment import AssignmentService
    from probos.bridge_alerts import BridgeAlertService
    from probos.build_dispatcher import BuildDispatcher
    from probos.build_queue import BuildQueue
    from probos.capability_request import CapabilityRequestStore
    from probos.fault_report import FaultReportStore
    from probos.clearance_grants import ClearanceGrantStore
    from probos.cognitive.agent_patcher import AgentPatcher
    from probos.cognitive.behavioral_monitor import BehavioralMonitor
    from probos.cognitive.clinical_notes_store import ClinicalNotesStore
    from probos.cognitive.codebase_index import CodebaseIndex
    from probos.cognitive.correction_detector import CorrectionDetector
    from probos.cognitive.dreaming import DreamingEngine, DreamScheduler
    from probos.cognitive.emergent_detector import EmergentDetector
    from probos.cognitive.emergence_metrics import EmergenceMetricsEngine
    from probos.cognitive.feedback import FeedbackEngine
    from probos.cognitive.journal import CognitiveJournal
    from probos.knowledge.edges import SQLiteKnowledgeEdgeStore
    from probos.cognitive.consultation import ConsultationProtocol
    from probos.cognitive.self_mod import SelfModificationPipeline
    from probos.cognitive.strategy_advisor import StrategyAdvisor
    from probos.cognitive.task_scheduler import TaskScheduler
    from probos.conn import ConnManager
    from probos.directive_store import DirectiveStore
    from probos.dream_adapter import DreamAdapter
    from probos.identity import AgentIdentityRegistry
    from probos.identity_key_binding import IdentityKeyBinding
    from probos.execution.authority import ProtectedExecutionAuthorityProtocol
    from probos.execution.effect_types import GovernedEffectBrokerProtocol
    from probos.initiative import InitiativeEngine
    from probos.knowledge.records_store import RecordsStore
    from probos.knowledge.semantic import SemanticKnowledgeLayer
    from probos.knowledge.store import KnowledgeStore
    from probos.ontology import VesselOntologyService
    from probos.persistent_tasks import PersistentTaskStore
    from probos.proactive import ProactiveCognitiveLoop
    from probos.self_mod_manager import SelfModManager
    from probos.service_profile import ServiceProfileStore
    from probos.sif import StructuralIntegrityField
    from probos.cognitive.skill_catalog import CognitiveSkillCatalog
    from probos.cognitive.skill_grants import SkillGrantStore
    from probos.cognitive.intent_grants import IntentGrantStore
    from probos.tools.action_approvals import ActionApprovalStore
    from probos.hooks.bus import HookBus
    from probos.skill_framework import AgentSkillService, SkillRegistry
    from probos.skill_request import SkillRequestStore  # AD-906
    from probos.substrate.scaler import PoolScaler
    from probos.substrate.vessel_clock import StasisInterval  # BF-1033
    from probos.tools.permissions import ToolPermissionStore
    from probos.tools.registry import ToolRegistry
    from probos.ward_room import WardRoomService
    from probos.ward_room_router import WardRoomRouter
    from probos.warm_boot import WarmBootService
    from probos.watch_rotation import NightOrdersManager, WatchManager
    from probos.workforce import WorkItemStore


@dataclass
class InfrastructureResult:
    """Services created by the infrastructure boot phase."""

    identity_registry: "AgentIdentityRegistry"
    event_prune_task: asyncio.Task[None]
    identity_key_binding: "IdentityKeyBinding | None" = None  # AD-1196
    execution_authority: "ProtectedExecutionAuthorityProtocol | None" = None
    effect_broker: "GovernedEffectBrokerProtocol | None" = None
    # AD-1240: the started workspace tool-result store, or the typed unavailable owner.
    # Last, so every existing positional or keyword construction keeps working.
    workspace_results: WorkspaceResults = field(default_factory=UnavailableWorkspaceResults)


@dataclass
class AgentFleetResult:
    """Services created by the agent fleet creation phase."""

    onboarding_service: "AgentOnboardingService"
    codebase_index: "CodebaseIndex"
    red_team_agents: list[Any]


@dataclass
class FleetOrganizationResult:
    """Services created by the fleet organization phase."""

    pool_scaler: "PoolScaler | None"
    federation_bridge: Any  # FederationBridge | None
    federation_transport: Any  # FederationTransport | None
    federation_peer_requests: Any = None  # AD-1198 PeerRequests | None (armed peer admission only)
    federation_identity_exchange: Any = None  # AD-1198 slice 2a IdentityExchange | None (armed peer admission only)


@dataclass
class CognitiveServicesResult:
    """Services created by the cognitive services phase."""

    self_mod_pipeline: "SelfModificationPipeline | None"
    behavioral_monitor: "BehavioralMonitor | None"
    system_qa: Any  # SystemQAAgent | None
    feedback_engine: "FeedbackEngine"
    correction_detector: "CorrectionDetector"
    agent_patcher: "AgentPatcher | None"
    knowledge_store: "KnowledgeStore | None"
    warm_boot_service: "WarmBootService | None"
    records_store: "RecordsStore | None"
    strategy_advisor: "StrategyAdvisor | None"
    cold_start: bool
    fresh_boot: bool
    lifecycle_state: str
    stasis_duration: float
    previous_session: dict[str, Any] | None
    semantic_layer: "SemanticKnowledgeLayer | None"
    activation_tracker: Any = None  # AD-567d
    stasis_interval: "StasisInterval | None" = None  # BF-1033: the one interval the stasis record shows
    social_verification: Any = None  # AD-567f
    orientation_service: Any = None  # AD-567g
    oracle_service: Any = None  # AD-462e
    consultation_protocol: "ConsultationProtocol | None" = None  # AD-594
    expertise_directory: Any = None  # AD-600
    telemetry_service: Any = None  # AD-461
    archive_store: Any = None  # AD-524
    dependency_resolver: Any = None  # AD-838c
    schema_version_store: Any = None  # AD-818


@dataclass
class DreamingResult:
    """Services created by the dreaming & detection phase."""

    dream_scheduler: "DreamScheduler | None"
    dreaming_engine: "DreamingEngine | None"
    emergent_detector: "EmergentDetector"
    emergence_metrics_engine: "EmergenceMetricsEngine"
    task_scheduler: "TaskScheduler"
    flush_task: asyncio.Task[None]
    notebook_quality_engine: Any = None  # AD-555
    retrieval_practice_engine: Any = None  # AD-541c
    behavioral_metrics_engine: Any = None  # AD-569
    quality_router: Any = None  # AD-565


@dataclass
class StructuralServicesResult:
    """Services created by the structural services phase."""

    sif: "StructuralIntegrityField"
    initiative: "InitiativeEngine"
    build_queue: "BuildQueue"
    build_dispatcher: "BuildDispatcher"
    service_profiles: "ServiceProfileStore"
    directive_store: "DirectiveStore | None"
    bill_runtime: Any = None  # AD-618d


@dataclass
class CommunicationResult:
    """Services created by the communication phase."""

    persistent_task_store: "PersistentTaskStore | None"
    work_item_store: "WorkItemStore | None"
    ward_room: "WardRoomService | None"
    assignment_service: "AssignmentService | None"
    bridge_alerts: "BridgeAlertService | None"
    cognitive_journal: "CognitiveJournal | None"
    knowledge_edges: "SQLiteKnowledgeEdgeStore | None"  # AD-687
    skill_registry: "SkillRegistry"
    skill_service: "AgentSkillService"
    acm: "AgentCapitalService"
    ontology: "VesselOntologyService | None"
    clearance_grant_store: "ClearanceGrantStore | None"
    clinical_notes_store: "ClinicalNotesStore | None"  # AD-904
    capability_request_store: "CapabilityRequestStore | None"  # AD-853
    fault_report_store: "FaultReportStore | None"  # AD-1169
    skill_request_store: "SkillRequestStore | None"  # AD-906
    tool_registry: "ToolRegistry | None"
    tool_permission_store: "ToolPermissionStore | None"
    cognitive_skill_catalog: "CognitiveSkillCatalog | None"
    skill_grant_store: "SkillGrantStore | None" = None  # AD-983b
    intent_grant_store: "IntentGrantStore | None" = None  # AD-1005/AD-1007
    action_approval_store: "ActionApprovalStore | None" = None  # AD-1154
    hook_bus: "HookBus | None" = None  # AD-1004 substrate / AD-1012 wiring
    approval_authority_store: "ApprovalAuthorityStore | None" = None  # AD-1213
    decision_pre_clearance_store: "DecisionPreClearanceStore | None" = None  # AD-1214
    continue_extension_permit_store: "SqliteContinueExtensionPermitStore | None" = None  # AD-1323
    command_approval_store: "SqliteCommandApprovalStore | None" = None  # AD-1328 S2b


@dataclass
class FinalizationResult:
    """Services created by the finalization phase."""

    conn_manager: "ConnManager | None"
    night_orders_mgr: "NightOrdersManager | None"
    watch_manager: "WatchManager | None"
    proactive_loop: "ProactiveCognitiveLoop | None"
    ward_room_router: "WardRoomRouter | None"
    self_mod_manager: "SelfModManager | None"
    dream_adapter: "DreamAdapter"
