"""ProbOS API — Agent routes (AD-406, AD-430b, AD-431, AD-441, AD-497)."""

from __future__ import annotations

import asyncio
import logging
import math
import re
import time
import uuid
from typing import Any, Protocol

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from probos.api_models import (
    AgentChatRequest,
    ApproveVisionCapability,
    MediateAppearanceRevision,
    PreviewAppearanceRequest,
    ProposeAppearanceRequest,
    ProposeAppearanceResponse,
    ProposeVisionCapability,
    ProposeVoiceProfileRequest,
    ProposeVoiceProfileResponse,
    SetAppearanceRequest,
    SetCapability,
    SetCooldownRequest,
    SetVisionCapability,
    SetVoiceProfileRequest,
    TrustChange,
    TrustHistoryResponse,
    VisionCapabilityProposalResponse,
    WorkspaceFileWriteRequest,
    WorkspaceSuggestionCreate,
)
from probos.config import format_trust
from probos.consensus.trust_history import MAX_HISTORY_SEQ, TRUST_RULES
from probos import work_item_steps as owned_steps
from probos.cognitive.introspective_telemetry import (
    IntrospectiveTelemetryService,
    MEMORY_POPULATION,
    MEMORY_SOURCE,
    UPTIME_POPULATION,
    UPTIME_SOURCE,
)
from probos.admission.seam import shadow_at  # AD-1346 M3c
from probos.agent_stop import SEAM_DM_ROUTE, active_stop
from probos.cognitive.context_manifest import context_manifest_metadata  # AD-1357
from probos.cognitive.live_call import VISUAL_FOLLOW_THROUGH_PARAM, live_call_started_after, mark_live_call  # AD-1436
from probos.crew_utils import is_crew_agent
from probos.execution.turn_provenance import CAPTAIN_UTTERANCE_PARAM, captain_conversation
from probos.mesh.intent import IntentAuthorizationDenied
from probos.cognitive.commands.personality_command import (
    handle_personality_command,
    is_personality_command,
)
from probos.cognitive.agent_mode import (
    AGENT_MODE_FLOOR_PARAM,
    agent_modes_enabled,
    dm_agentic_loop_enabled,
    open_plan_mode_reply_gate,
)
from probos.cognitive.commands.mode_command import handle_mode_command, is_mode_command
from probos.threads.agent_mode import AGENT_MODE_PLAN
from probos.routers.deps import get_runtime
from probos.routers.auth import require_crew_scope, verify_ws_token

from probos.utils.step_timing import emit_line, ms_between

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/agent", tags=["agents"])

_STEPS_COMMAND_RE = re.compile(r"^\s*/steps(?:\s+(\S+))?\s*$", re.IGNORECASE)


async def _capture_owned_steps_turn(
    runtime: Any,
    *,
    agent_id: str,
    thread: Any,
    message: str,
) -> tuple[
    Any,
    owned_steps.OwnedStepsActualContext,
    owned_steps.OwnedStepsViewReference,
] | None:
    task_id = getattr(thread, "task_id", None)
    if type(task_id) is not str or not task_id:
        return None
    owner = getattr(runtime, "crew_orchestrator", None)
    service = getattr(runtime, "crew_session_service", None)
    if owner is None or service is None:
        return None
    match = _STEPS_COMMAND_RE.fullmatch(message or "")
    cursor = match.group(1) if match is not None else None
    turn_id = uuid.uuid4().hex
    try:
        actual_context = await owner.owned_steps_actual_context(
            service.agent_principal(agent_id),
            work_item_id=task_id,
            turn_id=turn_id,
        )
        reference = await owner.capture_owned_steps_view(
            actual_context,
            requested_item_id=task_id,
            cursor=cursor,
        )
    except owned_steps.OwnedStepsError:
        if match is not None:
            raise
        return None
    return owner, actual_context, reference


async def _expire_owned_steps_turns(
    turns: list[
        tuple[
            Any,
            owned_steps.OwnedStepsActualContext,
            owned_steps.OwnedStepsViewReference,
        ]
    ],
) -> None:
    for owner, actual_context, reference in turns:
        try:
            await owner.expire_owned_steps_views(
                actual_context,
            )
        except Exception:
            logger.warning(
                "Owned-steps view cleanup failed for parent=%s view=%s; "
                "the bounded registry will evict it and restart removes authority",
                reference.parent_id,
                reference.view_id,
                exc_info=True,
            )


class _ProfileTelemetry(Protocol):
    async def get_memory_state(self, agent_id: str) -> dict[str, Any]: ...

    async def get_temporal_state(self, agent_id: str) -> dict[str, Any]: ...


async def _profile_measurements(runtime: Any, agent_id: str) -> dict[str, Any]:
    result: dict[str, Any] = {"memoryCount": None, "uptime": None}
    for field, subject, population, unit, source in (
        ("memoryCount", None, MEMORY_POPULATION, "episodes", MEMORY_SOURCE),
        ("uptime", "system", UPTIME_POPULATION, "seconds", UPTIME_SOURCE),
    ):
        result[f"{field}Metadata"] = {
            "subjectId": subject, "population": population, "unit": unit,
            "source": source, "sampleStartedAt": None, "sampleCompletedAt": None,
            "status": "failed",
        }
    try:
        telemetry: _ProfileTelemetry | None = getattr(runtime, "introspective_telemetry", None)
        if telemetry is None:
            telemetry = IntrospectiveTelemetryService(runtime=runtime)
    except Exception:
        logger.warning(
            "Profile telemetry accessor failed; measurements are unknown, "
            "returning remaining profile fields"
        )
        return result
    for field, getter_name, value_key, metadata_key in (
        ("memoryCount", "get_memory_state", "episode_count", "measurement"),
        ("uptime", "get_temporal_state", "system_uptime_seconds", "uptime_measurement"),
    ):
        try:
            domain = await getattr(telemetry, getter_name)(agent_id)
            metadata = domain[metadata_key]
            projected = {
                "subjectId": metadata["subject_id"],
                "population": metadata["population"],
                "unit": metadata["unit"],
                "source": metadata["source"],
                "sampleStartedAt": metadata["sample_started_at"],
                "sampleCompletedAt": metadata["sample_completed_at"],
                "status": metadata["status"],
            }
            value = domain.get(value_key)
            if metadata["status"] == "available":
                valid_type = type(value) is int if field == "memoryCount" else type(value) in (int, float)
                if not valid_type or not math.isfinite(value) or value < 0:
                    raise ValueError("Invalid profile measurement")
                result[field] = value
            result[f"{field}Metadata"] = projected
        except Exception:
            logger.warning(
                "Profile %s measurement failed; value is unknown, "
                "preserving other measurements and profile fields", field,
            )
    return result


@router.get("/{agent_id}/identity")
async def get_agent_identity(agent_id: str, runtime: Any = Depends(get_runtime)) -> Any:
    """Return the agent's birth certificate and DID -- and, for a record whose incoming transfer the chain identity.db
    stores for its origin no longer supports, that transfer's marks (AD-1198 slice 2b-ii); ``transfer_marks`` is
    ``null`` while the marks are not loaded (A-1: not known, never shown as none)."""
    if not runtime.identity_registry:
        return JSONResponse({"error": "Identity registry not available"}, status_code=503)

    cert = runtime.identity_registry.get_by_slot(agent_id)
    if not cert:
        return JSONResponse({"error": "No birth certificate found"}, status_code=404)

    body: dict[str, Any] = {
        "sovereign_id": cert.agent_uuid,
        "did": cert.did,
        "birth_certificate": cert.to_verifiable_credential(),
    }
    marks = runtime.identity_registry.transfer_marks(cert.did)
    if marks is None:  # AD-1198 slice 2b-ii A-1 the marks are not loaded: shown as not known (null), never as none
        body["transfer_marks"] = None
    elif marks:  # AD-1198 slice 2b-ii shown for a marked record; an unmarked record's answer is as before
        from dataclasses import asdict

        body["transfer_marks"] = [asdict(mark) for mark in marks]
    return body


@router.get("/{agent_id}/profile")
async def agent_profile(agent_id: str, runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Get detailed profile for a specific agent."""
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    # Basic info
    callsign = ""
    department = ""
    rank = "ensign"
    display_name = ""
    personality: dict[str, float] = {}
    specialization: list[str] = []

    # Crew profile from YAML seed data
    if hasattr(runtime, 'callsign_registry'):
        callsign = runtime.callsign_registry.get_callsign(agent.agent_type)
        resolved = runtime.callsign_registry.resolve(callsign) if callsign else None
        if resolved:
            department = resolved.get("department", "")
            display_name = resolved.get("display_name", "")

    # Load full seed profile for personality
    from probos.crew_profile import load_seed_profile_async, Rank
    seed = await load_seed_profile_async(agent.agent_type)
    if seed:
        personality = seed.get("personality", {})
        specialization = seed.get("specialization", [])
        display_name = display_name or seed.get("display_name", "")
        department = department or seed.get("department", "")

    # Trust
    from probos.config import TRUST_DEFAULT
    trust_score = TRUST_DEFAULT
    trust_history: list[float] = []
    agency_level = "ensign"
    if hasattr(runtime, 'trust_network'):
        trust_score = runtime.trust_network.get_score(agent.id)
        rank = Rank.from_trust(trust_score).value
        from probos.earned_agency import agency_from_rank
        agency_level = agency_from_rank(Rank.from_trust(trust_score)).value
        trust_history = runtime.trust_network.get_history(agent.id, limit=20)  # BF-924 (#1654): the guard here hid that the method did not exist

    # Hebbian connections
    hebbian_connections: list[dict[str, Any]] = []
    if hasattr(runtime, 'hebbian_router'):
        for (source, target, rel_type), weight in runtime.hebbian_router.all_weights_typed().items():
            if source == agent.id or target == agent.id:
                other_id = target if source == agent.id else source
                hebbian_connections.append({
                    "targetId": other_id,
                    "weight": format_trust(weight),
                    "relType": rel_type,
                })
        hebbian_connections.sort(key=lambda c: c["weight"], reverse=True)
        hebbian_connections = hebbian_connections[:10]

    measurements = await _profile_measurements(runtime, agent.id)

    # BF-017: Only crew agents get personality and proactive controls
    is_crew = is_crew_agent(agent, runtime.ontology)

    # AD-718: per-agent voice profile (live ProfileStore takes precedence over seed defaults).
    from probos.voice_profile_defaults import default_voice_for
    voice_profile_dict: dict[str, Any]
    live_profile = None
    if hasattr(runtime, 'profile_store') and runtime.profile_store is not None:
        live_profile = runtime.profile_store.get(agent.id)
    if live_profile is not None:
        voice_profile_dict = live_profile.voice.to_dict()
    elif seed and isinstance(seed.get("voice"), dict):
        voice_profile_dict = seed["voice"]
    else:
        voice_profile_dict = default_voice_for(agent.agent_type).to_dict()

    # AD-721 per-agent appearance profile (live ProfileStore → seed → empty default).
    # AD-721d BF (2026-05-10): live ProfileStore wins, but missing fields fall
    # through to seed so DSL approval doesn't drop the seed vrm_url. Without
    # this, post-approval avatars regress to ParametricAvatar (solid amber).
    appearance_dict: dict[str, Any]
    if live_profile is not None:
        appearance_dict = live_profile.appearance.to_dict()
        if seed and isinstance(seed.get("appearance"), dict):
            seed_app = seed["appearance"]
            if not appearance_dict.get("vrm_url") and seed_app.get("vrm_url"):
                appearance_dict["vrm_url"] = seed_app["vrm_url"]
            if not appearance_dict.get("color_palette_hint") and seed_app.get("color_palette_hint"):
                appearance_dict["color_palette_hint"] = seed_app["color_palette_hint"]
    elif seed and isinstance(seed.get("appearance"), dict):
        appearance_dict = seed["appearance"]
    else:
        appearance_dict = {
            "vrm_url": "",
            "expression_overrides": {},
            "color_palette_hint": "",
        }

    # AD-721d D8: synthesise vrm_url from rendered cache when DSL is set but
    # vrm_url is empty. Pure read-path synthesis — no file write here.
    try:
        if (
            not appearance_dict.get("vrm_url")
            and isinstance(appearance_dict.get("dsl"), dict)
            and getattr(runtime, "config", None) is not None
            and getattr(runtime.config, "avatars", None) is not None
        ):
            from pathlib import Path as _Path
            from probos.routers.system import _resolve_avatars_dir
            avatars_dir = _resolve_avatars_dir(runtime.config.avatars.avatars_dir)
            cached = avatars_dir / f"{agent.id}.vrm"
            if cached.exists() and cached.is_file():
                appearance_dict["vrm_url"] = f"{agent.id}.vrm"
    except Exception:  # defense-in-depth: cache synthesis must never break the read path
        logger.warning(
            "AD-721d: avatar cache synthesis failed for %s; "
            "falling back to parametric (vrm_url left empty)",
            agent.id,
            exc_info=True,
        )

    # AD-721g: per-rank baseline VRM fallback (between cache synthesis and parametric).
    # Only fires when no vrm_url is set by the seed profile, no DSL cache exists,
    # and the operator has configured a non-empty filename for this rank under
    # ``<avatars_dir>/_baselines/``. License-clean: no bytes ship in the repo.
    try:
        if (
            not appearance_dict.get("vrm_url")
            and getattr(runtime, "config", None) is not None
            and getattr(runtime.config, "avatars", None) is not None
        ):
            from probos.avatars.baseline_resolver import (
                _BASELINES_SUBDIR,
                resolve_baseline_vrm_path,
            )
            from probos.routers.system import _resolve_avatars_dir

            avatars_cfg = runtime.config.avatars
            avatars_dir = _resolve_avatars_dir(avatars_cfg.avatars_dir)
            rank_obj = Rank.from_trust(trust_score)
            baseline_path = resolve_baseline_vrm_path(
                rank_obj, avatars_cfg.baseline_vrms, avatars_dir
            )
            if baseline_path is not None:
                appearance_dict["vrm_url"] = f"{_BASELINES_SUBDIR}/{baseline_path.name}"
    except Exception:
        logger.debug(
            "AD-721g: baseline VRM resolution failed for %s; "
            "falling back to parametric",
            agent.id, exc_info=True,
        )

    profile_data = {
        "id": agent.id,
        "sovereignId": getattr(agent, 'sovereign_id', ''),
        "did": getattr(agent, 'did', ''),
        "agentType": agent.agent_type,
        "callsign": callsign,
        "displayName": display_name,
        "rank": rank,
        "agencyLevel": agency_level,
        "department": department,
        "personality": personality if is_crew else {},
        "specialization": specialization,
        "trust": format_trust(trust_score),
        "trustHistory": trust_history,
        "confidence": format_trust(agent.confidence),
        "state": agent.state.value if hasattr(agent.state, 'value') else str(agent.state),
        "tier": agent.tier if hasattr(agent, 'tier') else "domain",
        "pool": agent.pool,
        "hebbianConnections": hebbian_connections,
        **measurements,
        "voiceProfile": voice_profile_dict,
        "appearance": appearance_dict,
        "isCrew": is_crew,
        "proactiveCooldown": runtime.proactive_loop.get_agent_cooldown(agent.id) if is_crew and hasattr(runtime, 'proactive_loop') and runtime.proactive_loop else None,
    }

    # AD-982a: surface the LIVE vision-capability gate (registry profile, which
    # reflects boot-applied persistent overrides) so the profile-card toggle can
    # render current state. Read from the live registry, not the seed YAML.
    vision_capable = False
    try:
        if hasattr(runtime, "callsign_registry"):
            _vprof = runtime.callsign_registry._type_to_profile.get(agent.agent_type, {})
            vision_capable = bool(_vprof.get("vision_capable", False))
    except Exception:
        logger.debug("AD-982a: vision_capable lookup failed for %s", agent.id, exc_info=True)
    profile_data["visionCapable"] = vision_capable

    # AD-497: Include workforce data
    if runtime.work_item_store:
        agent_uuid = getattr(agent, 'uuid', agent.id)
        active_items = await runtime.work_item_store.list_work_items(
            assigned_to=agent_uuid, status=None, limit=50,
        )
        profile_data["work_items"] = [wi.to_dict() for wi in active_items]
        bookings = await runtime.work_item_store.list_bookings(
            resource_id=agent_uuid, limit=20,
        )
        profile_data["bookings"] = [b.to_dict() for b in bookings]

    return profile_data


@router.put("/{agent_id}/proactive-cooldown")
async def set_agent_proactive_cooldown(agent_id: str, req: SetCooldownRequest, runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Set per-agent proactive cooldown (seconds). Range: 60-1800."""
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    if not is_crew_agent(agent, runtime.ontology):
        raise HTTPException(status_code=400, detail=f"Agent {agent_id} is not a crew agent")
    cooldown = req.cooldown
    if cooldown < 60 or cooldown > 1800:
        raise HTTPException(status_code=400, detail=f"Cooldown must be between 60 and 1800 seconds, got {cooldown}")
    if hasattr(runtime, 'proactive_loop') and runtime.proactive_loop:
        runtime.proactive_loop.set_agent_cooldown(agent_id, cooldown)
    return {"agentId": agent_id, "cooldown": runtime.proactive_loop.get_agent_cooldown(agent_id) if runtime.proactive_loop else 300.0}


@router.put("/{agent_id}/voice-profile")
async def set_agent_voice_profile(
    agent_id: str,
    req: SetVoiceProfileRequest,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-718: Update per-agent voice profile (browser SpeechSynthesis).

    AD-718a: when ``proposal_rationale`` is non-empty, write an episode
    capturing the approve-from-proposal event (the rationale IS the
    learning signal). Hand-edits with empty rationale follow the existing
    path unchanged.
    """
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    from probos.crew_profile import VoiceProfile
    try:
        new_profile = VoiceProfile(
            voice_name=req.voice_name,
            pitch=req.pitch,
            rate=req.rate,
            volume=req.volume,
            wake_phrase=req.wake_phrase,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    old_voice_dict: dict[str, Any] = {}
    if hasattr(runtime, "profile_store") and runtime.profile_store is not None:
        crew = runtime.profile_store.get_or_create(
            agent.id, agent_type=agent.agent_type, pool=agent.pool,
        )
        try:
            old_voice_dict = crew.voice.to_dict()
        except Exception:  # pragma: no cover — defensive
            old_voice_dict = {}
        crew.voice = new_profile
        runtime.profile_store.update(crew)
    else:
        logger.warning(
            "AD-718: profile_store not present on runtime; voice profile for %s not persisted",
            agent_id,
        )

    # AD-718a: episode write on approve-from-proposal path only.
    if (
        req.proposal_rationale
        and hasattr(runtime, "episodic_memory")
        and runtime.episodic_memory is not None
    ):
        try:
            import time as _time
            from probos.cognitive.episodic import resolve_sovereign_id
            from probos.cycle_trace import issue_entry_id  # AD-1360 S2b (#1828)
            from probos.types import AnchorFrame, Episode
            sovereign_id = resolve_sovereign_id(agent)
            new_voice_dict = new_profile.to_dict()
            episode = Episode(
                user_input=(
                    f"[voice approval] Captain approved voice proposal for "
                    f"{agent_id}: {req.proposal_rationale[:200]}"
                ),
                timestamp=_time.time(),
                agent_ids=[sovereign_id],
                outcomes=[{
                    "intent": "voice_profile_change",
                    "success": True,
                    "old_voice": old_voice_dict,
                    "new_voice": new_voice_dict,
                    "rationale": req.proposal_rationale,
                    "agent_id": agent_id,
                }],
                reflection=(
                    f"Captain approved an agent-authored voice proposal for "
                    f"{agent_id}; rationale recorded for learning."
                ),
                source="direct",
                # AD-1360 S2b (#1828): the Captain's approval is an HXI request outside any cycle; its own id.
                correlation_id=issue_entry_id(getattr(runtime, "cycle_registry", None), kind="hxi_request"),
                anchors=AnchorFrame(
                    channel="hxi_profile",
                    trigger_type="voice_profile_change",
                    trigger_agent="captain",
                    participants=["captain", agent_id],
                ),
            )
            await runtime.episodic_memory.store(episode)
        except Exception:
            logger.debug(
                "AD-718a: failed to store voice-approval episode for %s",
                agent_id, exc_info=True,
            )

    return {"agentId": agent_id, "voiceProfile": new_profile.to_dict()}


@router.post("/{agent_id}/voice-profile/propose", response_model=ProposeVoiceProfileResponse)
async def propose_agent_voice_profile(
    agent_id: str,
    req: ProposeVoiceProfileRequest | None = None,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-718a: trigger ``CognitiveAgent.propose_voice_profile`` and return
    the candidate ``VoiceProfile`` for Captain review. NOT persisted —
    caller must follow up with ``PUT /{agent_id}/voice-profile`` (carrying
    ``proposal_rationale``) once the Captain approves.
    """
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    if not hasattr(agent, "propose_voice_profile"):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Agent {agent_id} does not support voice proposal "
                "(not a CognitiveAgent subclass)"
            ),
        )

    from probos.voice.proposal import VoiceProposalError

    captain_note = (req.captain_note if req else "") or ""
    try:
        profile, rationale = await agent.propose_voice_profile(captain_note=captain_note)
    except VoiceProposalError as exc:
        logger.warning(
            "AD-718a: voice proposal rejected for %s: reason=%s detail=%s; "
            "no profile persisted, Captain may retry",
            agent_id, exc.reason, exc.detail,
        )
        raise HTTPException(
            status_code=422,
            detail={"reason": exc.reason, "detail": exc.detail},
        )
    return {
        "agent_id": agent_id,
        "voice_profile": profile.to_dict(),
        "rationale": rationale,
    }


# ── AD-721d: agent-authored appearance pipeline ─────────────────────────


def _avatars_feature_check(runtime: Any) -> None:
    """Raise HTTP 503 if avatars are disabled in config."""
    cfg = getattr(runtime, "config", None)
    enabled = bool(cfg and getattr(cfg, "avatars", None) and cfg.avatars.enabled)
    if not enabled:
        raise HTTPException(
            status_code=503,
            detail="avatars feature disabled in config (cfg.avatars.enabled=False)",
        )


@router.post("/{agent_id}/appearance/propose", response_model=ProposeAppearanceResponse)
async def propose_agent_appearance(
    agent_id: str,
    req: ProposeAppearanceRequest | None = None,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-721d D7 + AD-721d-1: trigger ``CognitiveAgent.propose_appearance``
    and return the proposed DSL for Captain review. NOT persisted — caller
    must follow up with ``PUT /{agent_id}/appearance`` once the Captain
    approves.

    AD-721d-1: supports up to ``cfg.avatars.max_proposal_iterations``
    revisions per agent. Iteration count is server-side in-memory
    (cleared on approve / DELETE /appearance/proposal-history). At the
    cap the endpoint returns HTTP 429 with structured detail.
    """
    _avatars_feature_check(runtime)
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    if not hasattr(agent, "propose_appearance"):
        raise HTTPException(
            status_code=400,
            detail=f"Agent {agent_id} does not support appearance proposal "
                   "(not a CognitiveAgent subclass)",
        )

    from probos.avatars.dsl import AppearanceProposalError, AvatarDSL
    from probos.avatars import proposal_history

    captain_note = (req.captain_note if req else "") or ""
    previous_dsl_raw = (req.previous_dsl if req else None)

    # AD-721d-1: validate previous_dsl shape BEFORE incrementing the counter.
    # Malformed previous_dsl must NOT consume an iteration slot.
    if previous_dsl_raw is not None:
        try:
            AvatarDSL.model_validate(previous_dsl_raw)
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail={"reason": "invalid_previous_dsl", "detail": str(exc)},
            )

    # AD-721d-1: iteration cap. Reading BEFORE the LLM call ensures we don't
    # spend a $LLM_call when we're going to 429 anyway.
    cfg_max = int(getattr(runtime.config.avatars, "max_proposal_iterations", 3))
    current_iterations = proposal_history.iteration_count(agent_id)
    if current_iterations + 1 > cfg_max:
        raise HTTPException(
            status_code=429,
            detail={
                "reason": "iteration_cap_reached",
                "detail": (
                    f"Maximum {cfg_max} proposal iterations reached for "
                    f"{agent_id}. Approve, reject, or DELETE the proposal "
                    "history to start a new session."
                ),
                "iteration": current_iterations,
                "max_iterations": cfg_max,
            },
        )

    try:
        dsl = await agent.propose_appearance(captain_note=captain_note)
    except AppearanceProposalError as exc:
        logger.warning(
            "AD-721d: appearance proposal rejected for %s: reason=%s detail=%s; "
            "no DSL persisted, Captain may retry",
            agent_id, exc.reason, exc.detail,
        )
        raise HTTPException(
            status_code=422,
            detail={"reason": exc.reason, "detail": exc.detail},
        )

    dsl_dict = dsl.model_dump()
    new_iteration = proposal_history.append(agent_id, dsl_dict, captain_note)

    # AD-721d-1: audit event — string-keyed, not a new EventType enum value.
    try:
        runtime.emit_event(
            "appearance_proposal",
            {
                "agent_id": agent_id,
                "iteration": new_iteration,
                "has_captain_note": bool(captain_note),
                "captain_note_len": len(captain_note),
            },
        )
    except Exception:
        # Tier-2 log-and-degrade: audit failure must not block the Captain.
        logger.warning(
            "AD-721d-1: emit_event('appearance_proposal') failed for %s; "
            "proposal returned to Captain but audit lost",
            agent_id, exc_info=True,
        )

    return {
        "agent_id": agent_id,
        "dsl": dsl_dict,
        "proposal_iteration": new_iteration,
        "max_iterations": cfg_max,
    }


@router.post("/{agent_id}/appearance/preview")
async def preview_agent_appearance(
    agent_id: str,
    req: PreviewAppearanceRequest,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-721d-3: render an unpersisted AvatarDSL to a draft VRM and return
    a SHA-256 AttachmentStore ref for client-side three.js rendering.

    Does NOT persist. Does NOT consume an iteration slot. Does NOT touch
    the canonical ``<avatars_dir>/<agent_id>.vrm`` cache. Honest-degrades
    to 503 when ``renderer_enabled=False`` or Blender is unavailable; the
    HXI keeps the parametric capsule fallback.

    AD-731 invariant: rendered VRM bytes ride ``AttachmentStore.write(sha,
    blob, mime)``, never inlined in the HTTP response body.
    """
    _avatars_feature_check(runtime)
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    avatars_cfg = runtime.config.avatars
    if not getattr(avatars_cfg, "renderer_enabled", False):
        raise HTTPException(
            status_code=503,
            detail={"reason": "renderer_unavailable", "detail": "renderer_enabled=False"},
        )

    from probos.avatars.dsl import AvatarDSL
    try:
        dsl = AvatarDSL.model_validate(req.dsl)
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail={"reason": "schema_violation", "detail": str(exc)},
        )

    from probos.avatars.blender_renderer import (
        BlenderNotFoundError,
        BlenderRenderError,
        BlenderRenderer,
    )
    from probos.routers.system import _resolve_avatars_dir
    avatars_dir = _resolve_avatars_dir(avatars_cfg.avatars_dir)
    drafts_dir = _resolve_avatars_dir(avatars_cfg.dsl_drafts_dir)

    renderer = BlenderRenderer(
        blender_path=avatars_cfg.blender_path or None,
        timeout_s=int(avatars_cfg.blender_render_timeout_s),
        drafts_dir=drafts_dir,
        max_vrm_size_bytes=int(avatars_cfg.max_vrm_size_bytes),
        avatars_dir=avatars_dir,
        procedural_fallback=bool(avatars_cfg.procedural_base_mesh_fallback),
    )

    try:
        vrm_path = await renderer.render(dsl, agent_id)
    except BlenderNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail={"reason": "blender_not_found", "detail": str(exc)},
        )
    except BlenderRenderError as exc:
        raise HTTPException(
            status_code=502,
            detail={"reason": "render_failed", "detail": str(exc)},
        )

    # AD-731 invariant: bytes through AttachmentStore SHA-256 refs.
    import hashlib
    blob = vrm_path.read_bytes()
    max_bytes = int(avatars_cfg.max_vrm_size_bytes)
    if len(blob) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail={"reason": "preview_too_large", "detail": f"{len(blob)} > {max_bytes}"},
        )
    sha = hashlib.sha256(blob).hexdigest()
    from probos.routers.chat import _get_attachment_store
    store = _get_attachment_store(runtime)
    await store.write(sha, blob, "model/gltf-binary")

    try:
        runtime.emit_event(
            "appearance_preview_rendered",
            {"agent_id": agent_id, "attachment_id": sha, "bytes": len(blob)},
        )
    except Exception:
        logger.warning(
            "AD-721d-3: emit_event('appearance_preview_rendered') failed for %s; "
            "preview ref returned but audit lost",
            agent_id, exc_info=True,
        )

    return {"agent_id": agent_id, "attachment_id": sha, "size_bytes": len(blob)}


@router.put("/{agent_id}/appearance")
async def set_agent_appearance(
    agent_id: str,
    req: SetAppearanceRequest,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-721d D7: persist an approved AvatarDSL on ``AppearanceProfile.dsl``.

    Re-validates the DSL with Pydantic BEFORE writing. Round-trips through the
    existing ``ProfileStore`` JSON-blob column — no new SQLite table.
    """
    _avatars_feature_check(runtime)
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    from probos.avatars.dsl import AvatarDSL

    try:
        dsl = AvatarDSL.model_validate(req.dsl)
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail={"reason": "schema_violation", "detail": str(exc)},
        )

    if hasattr(runtime, "profile_store") and runtime.profile_store is not None:
        crew = runtime.profile_store.get_or_create(
            agent.id, agent_type=agent.agent_type, pool=agent.pool,
        )
        # AD-721d BF (2026-05-10): when the live profile is freshly created
        # by get_or_create(), AppearanceProfile defaults to empty vrm_url
        # which causes the read path to fall back to ParametricAvatar (a
        # solid amber capsule) for any crew that previously rendered fine
        # from a seed-YAML vrm_url (e.g. Ezri.vrm). Hydrate vrm_url and
        # color_palette_hint from the seed if the live profile doesn't
        # already have them set, so DSL approval doesn't regress the avatar.
        if not crew.appearance.vrm_url or not crew.appearance.color_palette_hint:
            try:
                from probos.crew_profile import load_seed_profile_async
                seed = await load_seed_profile_async(agent.agent_type) or {}
                seed_app = seed.get("appearance") if isinstance(seed.get("appearance"), dict) else None
                if seed_app:
                    if not crew.appearance.vrm_url and seed_app.get("vrm_url"):
                        crew.appearance.vrm_url = seed_app["vrm_url"]
                    if not crew.appearance.color_palette_hint and seed_app.get("color_palette_hint"):
                        crew.appearance.color_palette_hint = seed_app["color_palette_hint"]
            except Exception:
                logger.debug(
                    "AD-721d: seed-profile hydration failed for %s; "
                    "DSL approval proceeding without seed-vrm fallback",
                    agent_id,
                    exc_info=True,
                )
        crew.appearance.dsl = dsl.model_dump()
        runtime.profile_store.update(crew)
    else:
        logger.warning(
            "AD-721d: profile_store not present on runtime; "
            "appearance DSL for %s not persisted (Captain approval lost)",
            agent_id,
        )

    # AD-721d-1: clear proposal history + emit audit event on approve.
    from probos.avatars import proposal_history
    iterations_used = proposal_history.clear(agent_id)
    try:
        runtime.emit_event(
            "appearance_approved",
            {"agent_id": agent_id, "iterations_used": iterations_used},
        )
    except Exception:
        logger.warning(
            "AD-721d-1: emit_event('appearance_approved') failed for %s; "
            "approval persisted but audit lost",
            agent_id, exc_info=True,
        )

    return {"agentId": agent_id, "dsl": dsl.model_dump()}


@router.post("/{agent_id}/appearance/vrm")
async def upload_agent_vrm(
    agent_id: str,
    file: UploadFile = File(...),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-721h: Captain-driven VRM upload for an existing agent.

    Multipart. Bytes are stored content-addressably via ``AttachmentStore``
    (AD-731 invariant) AND copied to the named avatar cache
    ``<avatars_dir>/<agent_id>.vrm`` so the existing
    ``/system/avatars/{filename}`` serve route can dispatch. The
    ``ProfileStore`` ``vrm_url`` field is updated so the read path picks
    it up on the next request.

    Defense-in-depth: glTF binary magic bytes verified before storage;
    size cap mirrors ``cfg.avatars.max_vrm_size_bytes``; path-traversal
    guard via ``Path.resolve().relative_to(avatars_dir.resolve())``.
    """
    _avatars_feature_check(runtime)
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    avatars_cfg = runtime.config.avatars
    max_bytes = int(avatars_cfg.max_vrm_size_bytes)
    blob = await file.read()
    if len(blob) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail={"reason": "too_large", "size": len(blob), "max": max_bytes},
        )
    if len(blob) < 12:
        raise HTTPException(status_code=400, detail={"reason": "too_small"})

    # glTF binary magic = b"glTF" at offset 0 (VRM 1.0 = glTF binary container).
    # Defense-in-depth security check: reject anything that isn't a glTF binary
    # before we store the bytes anywhere.
    if blob[:4] != b"glTF":
        raise HTTPException(
            status_code=415,
            detail={"reason": "not_a_vrm", "detail": "missing glTF magic bytes"},
        )

    # AD-731: content-addressed write first.
    import hashlib
    sha = hashlib.sha256(blob).hexdigest()
    from probos.routers.chat import _get_attachment_store
    store = _get_attachment_store(runtime)
    await store.write(sha, blob, "model/gltf-binary")

    # Atomic named copy → <avatars_dir>/<agent_id>.vrm.
    from probos.routers.system import _resolve_avatars_dir
    avatars_dir = _resolve_avatars_dir(avatars_cfg.avatars_dir)
    avatars_dir.mkdir(parents=True, exist_ok=True)
    target = avatars_dir / f"{agent_id}.vrm"
    try:
        target.resolve().relative_to(avatars_dir.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid agent_id")
    import os
    tmp = target.with_suffix(".vrm.tmp")
    tmp.write_bytes(blob)
    os.replace(tmp, target)

    # Persist vrm_url so the read path resolves it without a re-render.
    if hasattr(runtime, "profile_store") and runtime.profile_store is not None:
        crew = runtime.profile_store.get_or_create(
            agent.id, agent_type=agent.agent_type, pool=agent.pool,
        )
        crew.appearance.vrm_url = f"{agent_id}.vrm"
        runtime.profile_store.update(crew)

    try:
        runtime.emit_event(
            "appearance_vrm_uploaded",
            {"agent_id": agent_id, "attachment_id": sha, "bytes": len(blob)},
        )
    except Exception:
        logger.warning(
            "AD-721h: emit_event('appearance_vrm_uploaded') failed for %s; "
            "upload persisted but audit lost",
            agent_id, exc_info=True,
        )

    return {
        "agent_id": agent_id,
        "attachment_id": sha,
        "vrm_url": f"{agent_id}.vrm",
        "bytes": len(blob),
    }


@router.delete("/{agent_id}/appearance/proposal-history")
async def clear_agent_appearance_proposal_history(
    agent_id: str,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-721d-1: explicitly drop the in-memory proposal-history for
    ``agent_id``. Used when the Captain rejects a proposal mid-session, or
    when an operator wants to reset the iteration counter without
    approving anything.

    Idempotent: returns ``{"agent_id": ..., "cleared_iterations": N}``
    where N is the prior iteration count (0 if no history existed).
    """
    _avatars_feature_check(runtime)
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    from probos.avatars import proposal_history
    cleared = proposal_history.clear(agent_id)
    try:
        runtime.emit_event(
            "appearance_history_cleared",
            {"agent_id": agent_id, "reason": "delete"},
        )
    except Exception:
        logger.warning(
            "AD-721d-1: emit_event('appearance_history_cleared') failed for %s",
            agent_id, exc_info=True,
        )
    return {"agent_id": agent_id, "cleared_iterations": cleared}


# ── AD-720d-2.1: Captain vision-capability approval ──────────────

@router.post(
    "/{agent_id}/vision-capability/propose",
    response_model=VisionCapabilityProposalResponse,
)
async def propose_vision_capability(
    agent_id: str,
    req: ProposeVisionCapability,
    runtime: Any = Depends(get_runtime),
) -> VisionCapabilityProposalResponse:
    """AD-720d-2.1: agent requests vision capability.

    Captain reviews and approves/denies via the companion endpoint. The
    proposal is recorded in the AD-720d-2.1 history sidecar (in-memory
    + on-disk JSON).
    """
    import time as _time
    import uuid as _uuid
    from probos.avatars import vision_proposal_history as _vph
    from probos.avatars.vision_proposal_history import VisionProposalEntry
    from probos.events import EventType

    if runtime.registry.get(agent_id) is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    entry = VisionProposalEntry(
        proposal_id=str(_uuid.uuid4()),
        agent_id=agent_id,
        rationale=req.rationale,
        proposed_at=_time.time(),
    )
    _vph.append(entry)

    try:
        runtime.emit_event(
            EventType.VISION_CAPABILITY_PROPOSED,
            {
                "agent_id": agent_id,
                "proposal_id": entry.proposal_id,
                "rationale": req.rationale,
            },
        )
    except Exception:
        logger.warning(
            "AD-720d-2.1: emit_event(VISION_CAPABILITY_PROPOSED) failed for %s; "
            "proposal recorded but audit lost",
            agent_id, exc_info=True,
        )

    return VisionCapabilityProposalResponse(
        agent_id=agent_id,
        rationale=req.rationale,
        proposal_id=entry.proposal_id,
        proposed_at=entry.proposed_at,
    )


def _apply_vision_to_observers(runtime: Any, agent_id: str, enabled: bool) -> None:
    """BF-1026 (#1960): a grant or a revoke reaches the running vision consumer, not only the next start.

    The setting is held per agent type, so every registered agent of that type starts or stops receiving described
    frames, as at startup (``startup/finalize.py``). Without a consumer (perception off) there is nothing to update.
    """
    consumer = getattr(runtime, "vision_consumer", None)
    if consumer is None:
        return
    agent_type = runtime.registry.get(agent_id).agent_type
    for member in runtime.registry.all():
        if member.agent_type == agent_type:
            if enabled:
                consumer.register_observer(member.id)
            else:
                consumer.unregister_observer(member.id)


@router.post("/{agent_id}/vision-capability/approve")
async def approve_vision_capability(
    agent_id: str,
    proposal_id: str,
    req: ApproveVisionCapability,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-720d-2.1: Captain approves or denies a pending vision-capability
    proposal. On approve, the agent's registry profile flips
    ``vision_capable=True``; on deny, the registry is unchanged. Either
    way, the proposal is marked resolved and persisted.
    """
    from probos.avatars import vision_proposal_history as _vph
    from probos.events import EventType

    resolution = "approved" if req.approve else "denied"
    resolved = _vph.resolve(proposal_id, resolution, req.reason)
    if resolved is None:
        raise HTTPException(
            status_code=404,
            detail="proposal_id not found or already resolved",
        )
    if resolved.agent_id != agent_id:
        raise HTTPException(
            status_code=400,
            detail="proposal_id agent mismatch",
        )

    if req.approve:
        ok = runtime.callsign_registry.set_vision_capable(
            agent_id, True, reason=req.reason,
        )
        if not ok:
            raise HTTPException(
                status_code=404,
                detail=f"Agent {agent_id} not found in registry",
            )
        _apply_vision_to_observers(runtime, agent_id, True)  # BF-1026 (#1960): the running consumer too

    try:
        runtime.emit_event(
            EventType.VISION_CAPABILITY_RESOLVED,
            {
                "agent_id": agent_id,
                "proposal_id": proposal_id,
                "approved": req.approve,
                "reason": req.reason,
            },
        )
    except Exception:
        logger.warning(
            "AD-720d-2.1: emit_event(VISION_CAPABILITY_RESOLVED) failed for %s",
            agent_id, exc_info=True,
        )

    return {"ok": True, "resolution": resolution, "approved": req.approve}


@router.get("/{agent_id}/vision-capability/history")
async def vision_capability_history(
    agent_id: str,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-720d-2.1: list prior vision-capability proposals for ``agent_id``.

    Mirrors AD-721d-1 ``appearance/proposal-history`` shape. Returns
    entries in chronological order with resolution metadata.
    """
    from dataclasses import asdict
    from probos.avatars import vision_proposal_history as _vph

    entries = _vph.list_for_agent(agent_id)
    return {
        "agent_id": agent_id,
        "entries": [asdict(e) for e in entries],
    }


@router.post("/{agent_id}/vision-capability/set")
async def set_vision_capability(
    agent_id: str,
    req: SetVisionCapability,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-982a: Captain directly grants or revokes an agent's vision capability.

    Flips the live registry AND records a persistent data-dir override (keyed by
    agent_type, matching the gate) so the grant survives restart without
    mutating the tracked crew-profile YAML. Distinct from the agent-initiated
    propose/approve flow (AD-720d-2.1), which remains for agent-requested grants.
    Audit-logged via VISION_CAPABILITY_RESOLVED.
    """
    from probos.events import EventType
    from probos.perception import vision_overrides as _vov

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    agent_type = getattr(agent, "agent_type", "") or ""

    # 1) live flip (in-memory registry gate).
    ok = runtime.callsign_registry.set_vision_capable(
        agent_id, req.enabled, reason=req.reason or "captain_set",
    )
    if not ok:
        raise HTTPException(
            status_code=404,
            detail=f"Agent {agent_id} not found in registry",
        )
    _apply_vision_to_observers(runtime, agent_id, req.enabled)  # BF-1026 (#1960): the running consumer too
    # 2) persist the override (survives restart; re-applied at boot).
    _vov.set_override(agent_type, req.enabled)

    try:
        runtime.emit_event(
            EventType.VISION_CAPABILITY_RESOLVED,
            {
                "agent_id": agent_id,
                "agent_type": agent_type,
                "resolution": "captain_granted" if req.enabled else "captain_revoked",
                "reason": req.reason,
                "source": "captain_set",
            },
        )
    except Exception:
        logger.warning(
            "AD-982a: emit_event(VISION_CAPABILITY_RESOLVED) failed for %s; "
            "grant applied but audit lost", agent_id, exc_info=True,
        )

    return {
        "agent_id": agent_id,
        "agent_type": agent_type,
        "vision_capable": req.enabled,
        "persisted": True,
    }


# ── AD-983b: per-agent capability enablement (tools + cognitive skills) ──────
def _tool_origin(tool_type: str, provider: str) -> str:
    """AD-1000a: classify a tool by *source* (provenance), aligning with the
    GitHub Copilot / Claude Code / VS Code taxonomy: ``built_in`` / ``mcp`` /
    ``extension``. Orthogonal to the AD-422 ``ToolType`` (which classifies by
    *function*). MCP-server tools are ``mcp``; tools contributed by the
    sealed-core extension path (AD-481 — self-designed agents/skills, providers
    tagged ``extension``/``designed``) are ``extension``; everything that ships
    with ProbOS is ``built_in``.
    """
    if tool_type == "mcp_server":
        return "mcp"
    if provider and provider.lower() in ("extension", "designed", "self_designed", "plugin"):
        return "extension"
    return "built_in"


@router.get("/{agent_id}/capabilities")
async def get_agent_capabilities(
    agent_id: str,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-983b: the agent's effective tools + cognitive skills, with provenance.

    Unified read surface for the Capability panel (AD-983c). Each entry carries
    ``granted`` and ``source`` (``grant`` / ``restriction`` / ``role_default``
    for tools; ``grant`` / ``restriction`` / ``dept_default`` for skills) so the
    UI can distinguish an explicit Captain grant from a role/department default.
    Honest-degrades to empty lists when a store is unavailable.
    """
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    # --- Tools (ToolPermissionStore + ToolRegistry, AD-423b/AD-894) ---
    tools: list[dict[str, Any]] = []
    perms = getattr(runtime, "tool_permission_store", None)
    tool_registry = getattr(runtime, "tool_registry", None)
    if perms is not None:
        for grant in perms.get_active_grants_sync(agent_id):
            meta = tool_registry.get(grant.tool_id) if tool_registry is not None else None
            md = meta.to_dict() if meta is not None else None
            tools.append({
                "id": grant.tool_id,
                "name": (md or {}).get("name", grant.tool_id),
                "description": (md or {}).get("description", ""),
                "origin": _tool_origin((md or {}).get("tool_type", ""), (md or {}).get("provider", "")),
                "permission": grant.permission.value,
                "granted": not grant.is_restriction,
                "source": "restriction" if grant.is_restriction else "grant",
                "grant_id": grant.id,
                "reason": grant.reason,
            })

    # --- Cognitive skills (CognitiveSkillCatalog + SkillGrantStore, AD-983b) ---
    skills: list[dict[str, Any]] = []
    catalog = getattr(runtime, "cognitive_skill_catalog", None)
    grant_store = getattr(runtime, "skill_grant_store", None)
    if catalog is not None:
        # BF-1069 (#2143 J2): the shared standing read the skill loaders make
        # (department from the ontology, rank from live trust), each half
        # degrading on its own to None, meaning no filter on that half.
        from probos.cognitive.skill_catalog import read_runtime_skill_standing

        dept, rank = read_runtime_skill_standing(
            runtime, agent_type=getattr(agent, "agent_type", ""), agent_id=agent_id,
        )
        # Explicit grants/restrictions for source tagging.
        explicit_grant: set[str] = set()
        explicit_restrict: set[str] = set()
        if grant_store is not None:
            try:
                for g in grant_store.get_active_grants_sync(agent_id):
                    (explicit_restrict if g.is_restriction else explicit_grant).add(g.skill_name)
            except Exception:
                logger.debug("AD-983b: skill grant read failed for %s", agent_id, exc_info=True)
        effective = catalog.effective_entries_for_agent(
            agent_id, department=dept, min_rank=rank,
        )
        for entry in effective:
            source = "grant" if entry.name in explicit_grant else "dept_default"
            skills.append({
                "id": entry.name,
                "name": entry.name,
                "description": entry.description,
                "granted": True,
                "source": source,
                "department": entry.department,
                "min_rank": entry.min_rank,
            })
        # Surface active restrictions too (granted=False) so the UI can show a
        # skill the agent would otherwise hold but has been turned off.
        for name in explicit_restrict:
            entry = catalog.get_entry(name)
            skills.append({
                "id": name,
                "name": name,
                "description": entry.description if entry is not None else "",
                "granted": False,
                "source": "restriction",
                "department": entry.department if entry is not None else "*",
                "min_rank": entry.min_rank if entry is not None else "ensign",
            })

    # AD-1006: tag which mesh intents THIS agent SERVES (its own specialty, from
    # its ``intent_descriptors``) vs the ship-wide reachable set. The capability
    # axis is pool-served, so the SAME intents are reachable by every agent — but
    # only the declaring agent serves each one (e.g. only the Counselor serves
    # ``counselor_wellness_report``). Surfacing "serves" vs "can request" resolves
    # the "83 identical capabilities on every card" confusion: the list is the
    # ship's surface, not the agent's role. Read-only; no gating change.
    served_names = {
        getattr(d, "name", "")
        for d in (getattr(agent, "intent_descriptors", None) or [])
    }
    mesh = _mesh_intents(runtime)
    # AD-1007: per-agent capability enablement state for the toggle. An explicit
    # Captain restriction disables the capability for this agent (agent-precedence
    # over the role/ship default); a grant re-enables it. ``no_opinion`` falls
    # back to the role default, which today is "enabled" (reachable). Honest-
    # degrade: no store -> every capability reads as role-default enabled.
    igs = getattr(runtime, "intent_grant_store", None)
    for mi in mesh:
        mi["served"] = mi["id"] in served_names
        res = igs.resolve_sync(agent_id, mi["id"]) if igs is not None else "no_opinion"
        mi["granted"] = res != "restricted"
        mi["source"] = {"granted": "grant", "restricted": "restriction"}.get(res, "role_default")

    return {"agent_id": agent_id, "tools": tools, "skills": skills, "mesh_intents": mesh}


def _mesh_intents(runtime: Any) -> list[dict[str, Any]]:
    """AD-1000a: the live mesh-intent capabilities reachable on the ship — the
    third capability axis (alongside tools + skills) surfaced for visibility.

    Walks the live registry and collects every registered agent's
    ``intent_descriptors`` (deduped by name), each with its description,
    usage hint, consensus requirement, and tier. These are *pool-served*
    capabilities (e.g. ``run_python`` served by the CodeRunnerAgent pool), so
    the reachable set is ship-wide rather than per-agent — ``reachable`` reflects
    that a live pool serves the intent right now. Read-only visibility; per-agent
    gating of write intents is a separate design (epic #944). Honest-degrade:
    ``[]`` on no runtime / no registry / any failure.
    """
    registry = getattr(runtime, "registry", None)
    if registry is None:
        return []
    out: dict[str, dict[str, Any]] = {}
    try:
        for agent in registry.all():
            for desc in getattr(agent, "intent_descriptors", None) or []:
                name = getattr(desc, "name", "")
                if not name or name in out:
                    continue
                out[name] = {
                    "id": name,
                    "name": name,
                    "description": getattr(desc, "description", ""),
                    "usage_hint": getattr(desc, "usage_hint", ""),
                    "requires_consensus": bool(getattr(desc, "requires_consensus", False)),
                    "tier": getattr(desc, "tier", "domain"),
                    "origin": "built_in",
                    "reachable": True,
                }
    except Exception:
        logger.debug("AD-1000a: mesh-intent collection failed", exc_info=True)
        return []
    return sorted(out.values(), key=lambda d: d["name"])


@router.get("/{agent_id}/workspace")
async def get_agent_workspace(
    agent_id: str,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-998: the agent's code-execution working folder + its contents.

    Surfaces the AD-997 per-agent persistent working folder for the profile-card
    Work tab. The folder is resolved by the SAME key the ``CodeRunnerAgent``
    writes under (``WorkspaceManager.key_for_agent``), so the view matches where
    the agent actually works. Honest-degrades: reports ``enabled=False`` when
    code execution is off, ``persistent=False`` when workspaces are ephemeral
    (nothing to show between runs), and an empty file list for an agent that
    has not run code yet. Read-only.
    """
    from probos.execution.workspace import WorkspaceManager

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    cfg = getattr(getattr(runtime, "config", None), "execution", None)
    enabled = bool(getattr(cfg, "enabled", False))
    persistent = bool(getattr(cfg, "persistent_workspaces", False))
    root = getattr(cfg, "workspace_root", "") if cfg is not None else ""

    base: dict[str, Any] = {
        "agent_id": agent_id,
        "enabled": enabled,
        "persistent": persistent,
        "root": root,
        "path": None,
        "owner": None,
        "exists": False,
        "files": [],
        "total_bytes": 0,
    }
    # Only persistent + enabled execution has a stable folder worth showing.
    if cfg is None or not enabled or not persistent or not root:
        return base

    try:
        mgr = WorkspaceManager(root)
        owner = mgr.key_for_agent(agent)
        path = mgr.resolve(owner)
        files = mgr.list_files(owner)
        base.update({
            "path": str(path),
            "owner": owner,
            "exists": path.is_dir(),
            "files": [
                {
                    "name": f.name,
                    "is_dir": f.is_dir,
                    "size_bytes": f.size_bytes,
                    "modified": f.modified,
                }
                for f in files
            ],
            "total_bytes": mgr.total_bytes(owner),
        })
    except Exception:
        logger.debug("AD-998: workspace resolve failed for %s", agent_id, exc_info=True)
    return base


@router.get("/{agent_id}/workspace/file")
async def read_agent_workspace_file(
    agent_id: str,
    path: str = Query(..., description="Workspace-relative file path to read"),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1021b: read one confined file from the agent's workspace folder.

    The read half of the Monaco workstation write-through. Same AD-998 gate
    (``enabled`` ∧ ``persistent_workspaces`` ∧ ``workspace_root``) as
    ``GET /workspace``; honest-degrades to ``found=false`` when execution is off,
    the folder is ephemeral, the file is absent, or it is larger than the write
    cap (too large to surface). A path that escapes the agent's folder is a hard
    400 — confinement runs HERE *and* inside ``resolve_file`` (DD-3
    defense-in-depth). Read-only; decodes UTF-8 with ``errors="replace"``.
    """
    from probos.execution.workspace import WorkspaceManager, _MAX_WRITE_BYTES

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    cfg = getattr(getattr(runtime, "config", None), "execution", None)
    enabled = bool(getattr(cfg, "enabled", False))
    persistent = bool(getattr(cfg, "persistent_workspaces", False))
    root = getattr(cfg, "workspace_root", "") if cfg is not None else ""

    base: dict[str, Any] = {
        "agent_id": agent_id,
        "path": path,
        "found": False,
        "content": None,
        "size_bytes": 0,
        "too_large": False,
    }
    if cfg is None or not enabled or not persistent or not root:
        return base

    mgr = WorkspaceManager(root)
    owner = mgr.key_for_agent(agent)
    target = mgr.resolve_file(owner, path)
    if target is None:
        raise HTTPException(status_code=400, detail="Path escapes the agent workspace folder")

    if not target.is_file():
        return base
    try:
        size = target.stat().st_size
    except OSError:
        return base
    if size > _MAX_WRITE_BYTES:
        base.update({"found": True, "too_large": True, "size_bytes": size})
        return base
    try:
        content = target.read_bytes().decode("utf-8", errors="replace")
    except OSError:
        logger.debug("AD-1021b: workspace read failed for %s", target, exc_info=True)
        return base
    base.update({"found": True, "content": content, "size_bytes": size})
    return base


@router.post("/{agent_id}/workspace/file")
async def write_agent_workspace_file(
    agent_id: str,
    req: WorkspaceFileWriteRequest,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1021b: governed write-through for the Monaco workstation Save path.

    Default-OFF (``execution.workspace_write_enabled``). The write is NEVER
    performed in the router — it routes through
    ``runtime.submit_write_with_consensus`` (the CONSENSUS-tier governed write:
    ``FileWriterAgent`` proposes, quorum + red-team verification gate the commit).
    Path confinement runs at BOTH the API boundary (here) and inside
    ``resolve_file`` (DD-3), and MUST precede governance so a traversal never
    reaches the write primitive. Consensus is synchronous + terminal (no
    PENDING): the response is ``committed`` or ``refused`` (carrying the consensus
    outcome + approval ratio). Never raises 500 — a governance exception
    honest-degrades to ``refused``.
    """
    from probos.execution.workspace import WorkspaceManager, _MAX_WRITE_BYTES

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    cfg = getattr(getattr(runtime, "config", None), "execution", None)
    write_enabled = bool(getattr(cfg, "workspace_write_enabled", False))
    persistent = bool(getattr(cfg, "persistent_workspaces", False))
    root = getattr(cfg, "workspace_root", "") if cfg is not None else ""

    # Default-OFF master switch + a stable per-agent folder to write into.
    if cfg is None or not write_enabled or not persistent or not root:
        raise HTTPException(status_code=503, detail="Workspace write is disabled")

    # Size cap BEFORE governance (413 — never broadcast a megabyte write intent).
    if len(req.content.encode("utf-8")) > _MAX_WRITE_BYTES:
        raise HTTPException(status_code=413, detail="Content exceeds the workspace write cap")

    # Path confinement at the API boundary — MUST precede the governed write so a
    # traversal is rejected without ever calling submit_write_with_consensus.
    mgr = WorkspaceManager(root)
    owner = mgr.key_for_agent(agent)
    target = mgr.resolve_file(owner, req.path, create_parents=True)
    if target is None:
        raise HTTPException(status_code=400, detail="Path escapes the agent workspace folder")

    try:
        result = await runtime.submit_write_with_consensus(
            path=str(target), content=req.content
        )
    except Exception:
        logger.warning(
            "AD-1021b: governed write raised for agent=%s path=%s; reporting refused",
            agent_id, req.path, exc_info=True,
        )
        return {
            "agent_id": agent_id,
            "path": req.path,
            "outcome": "refused",
            "consensus_outcome": "error",
        }

    if isinstance(result, dict) and result.get("committed"):
        return {"agent_id": agent_id, "path": req.path, "outcome": "committed"}

    consensus = result.get("consensus") if isinstance(result, dict) else None
    return {
        "agent_id": agent_id,
        "path": req.path,
        "outcome": "refused",
        "consensus_outcome": getattr(getattr(consensus, "outcome", None), "value", "unknown"),
        "approval_ratio": getattr(consensus, "approval_ratio", 0.0),
    }


@router.get("/{agent_id}/workspace/suggestions")
async def list_workspace_suggestions(
    agent_id: str,
    path: str = Query(..., description="Workspace-relative file path to list suggestions for"),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1021c: list pending agent suggestions for one workspace file.

    The READ half of the Monaco co-edit surface. The WHOLE co-edit surface is
    gated on the EXISTING ``execution.workspace_write_enabled`` master switch
    (no new flag) — Accept routes through the AD-1021b governed write, so the
    same switch governs proposing, viewing, and accepting. Mirrors the AD-1021b
    read/write asymmetry: the read honest-degrades to ``[]`` when the switch is
    off / the folder is ephemeral / unrooted; a path that escapes the agent's
    folder is a hard 400 — confinement (``resolve_file``) runs BEFORE the store
    is touched so a traversal never reaches it.
    """
    from probos.execution.workspace import WorkspaceManager

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    cfg = getattr(getattr(runtime, "config", None), "execution", None)
    write_enabled = bool(getattr(cfg, "workspace_write_enabled", False))
    persistent = bool(getattr(cfg, "persistent_workspaces", False))
    root = getattr(cfg, "workspace_root", "") if cfg is not None else ""

    base: dict[str, Any] = {"agent_id": agent_id, "path": path, "suggestions": []}
    if cfg is None or not write_enabled or not persistent or not root:
        return base

    mgr = WorkspaceManager(root)
    owner = mgr.key_for_agent(agent)
    target = mgr.resolve_file(owner, path)
    if target is None:
        raise HTTPException(status_code=400, detail="Path escapes the agent workspace folder")

    store = runtime.workspace_suggestions
    base["suggestions"] = [s.to_public() for s in store.list(owner, path)]
    return base


@router.post("/{agent_id}/workspace/suggestions")
async def create_workspace_suggestion(
    agent_id: str,
    req: WorkspaceSuggestionCreate,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1021c: record an agent's proposed full-content change for one file.

    Default-OFF (``execution.workspace_write_enabled``) — ``503`` when the
    switch is off / the folder is ephemeral / unrooted. ``413`` over the 1 MiB
    ``_MAX_WRITE_BYTES`` cap (never queue a megabyte proposal). Path confinement
    (``resolve_file``) runs at the API boundary and MUST precede the store so a
    traversal returns ``400`` and never enters ``WorkspaceSuggestionStore.add``.
    The suggestion is a proposal only — it is NEVER written here; the human
    Accepts it through the AD-1021b governed write or Dismisses it.
    """
    from probos.execution.workspace import WorkspaceManager, _MAX_WRITE_BYTES

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    cfg = getattr(getattr(runtime, "config", None), "execution", None)
    write_enabled = bool(getattr(cfg, "workspace_write_enabled", False))
    persistent = bool(getattr(cfg, "persistent_workspaces", False))
    root = getattr(cfg, "workspace_root", "") if cfg is not None else ""

    if cfg is None or not write_enabled or not persistent or not root:
        raise HTTPException(status_code=503, detail="Workspace co-edit is disabled")

    if len(req.content.encode("utf-8")) > _MAX_WRITE_BYTES:
        raise HTTPException(status_code=413, detail="Suggestion exceeds the workspace write cap")

    # Confine BEFORE touching the store — a traversal must never be queued.
    mgr = WorkspaceManager(root)
    owner = mgr.key_for_agent(agent)
    target = mgr.resolve_file(owner, req.path)
    if target is None:
        raise HTTPException(status_code=400, detail="Path escapes the agent workspace folder")

    suggestion = runtime.workspace_suggestions.add(
        owner, req.path, req.content, req.author_id, req.author_callsign, req.note
    )
    return {"agent_id": agent_id, "suggestion": suggestion.to_public()}


@router.post("/{agent_id}/workspace/suggestions/{suggestion_id}/dismiss")
async def dismiss_workspace_suggestion(
    agent_id: str,
    suggestion_id: str,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1021c: dismiss one pending suggestion (the human declines it).

    Default-OFF (``execution.workspace_write_enabled``) — ``503`` when off /
    ephemeral / unrooted, mirroring the write half of the surface. Carries no
    path (the HXI dismisses by id); returns ``{dismissed: bool}`` — ``false``
    when no suggestion with that id exists for the agent (honest-degrade, not a
    404 — a stale dismiss is a no-op, not an error).
    """
    from probos.execution.workspace import WorkspaceManager

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    cfg = getattr(getattr(runtime, "config", None), "execution", None)
    write_enabled = bool(getattr(cfg, "workspace_write_enabled", False))
    persistent = bool(getattr(cfg, "persistent_workspaces", False))
    root = getattr(cfg, "workspace_root", "") if cfg is not None else ""

    if cfg is None or not write_enabled or not persistent or not root:
        raise HTTPException(status_code=503, detail="Workspace co-edit is disabled")

    mgr = WorkspaceManager(root)
    owner = mgr.key_for_agent(agent)
    dismissed = runtime.workspace_suggestions.dismiss(owner, suggestion_id)
    return {"agent_id": agent_id, "suggestion_id": suggestion_id, "dismissed": dismissed}


@router.get("/{agent_id}/instructions")
async def get_agent_instructions(
    agent_id: str,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1002: the agent's behavioral instructions + model tier (read-only).

    The Instructions + Model axes of the Service Configuration hub (the VS Code
    "Instructions" + "Language model" equivalents, ProbOS-idiom). Surfaces:

    * ``instructions`` — the agent's hardcoded class-level identity string
      (present + length + a short preview; the full system prompt is not dumped).
    * ``standing_order_tiers`` — the four composing tiers (federation / ship /
      department / agent) via ``get_order_tiers``, each ``{tier, source_file,
      present, char_count}``. Char counts only — the tier text is not returned
      (it can be large and is the system prompt). This is the "which instruction
      files shape this agent" view.
    * ``model`` — the agent's resolved default LLM tier + the configured tiers.
      Honest about the architecture: tier selection is per-agent-resolved
      (``_resolve_tier``, default ``standard``) and globally configured (Settings
      → LLM Tiers); per-call routing can differ (vision, deep for some intents).

    Read-only. Honest-degrades around each axis independently.
    """
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    agent_type = getattr(agent, "agent_type", "") or ""

    # --- Identity instructions (hardcoded class-level string) ---
    hardcoded = getattr(agent, "instructions", "") or ""
    instructions = {
        "present": bool(hardcoded.strip()),
        "char_count": len(hardcoded),
        "preview": hardcoded.strip()[:240],
    }

    # --- Standing-order tiers (federation / ship / department / agent) ---
    tiers: list[dict[str, Any]] = []
    department: str | None = None
    try:
        from probos.cognitive.standing_orders import get_department, get_order_tiers
        department = get_department(agent_type)
        for t in get_order_tiers(agent_type):
            tiers.append({
                "tier": t["tier"],
                "source_file": t["source_file"],
                "present": t["present"],
                "char_count": len(t.get("text", "")),
            })
    except Exception:
        logger.debug("AD-1002: standing-order tiers failed for %s", agent_id, exc_info=True)

    # --- Model (LLM tier) ---
    resolved_tier = "standard"
    try:
        if hasattr(agent, "_resolve_tier"):
            resolved_tier = agent._resolve_tier()
    except Exception:
        logger.debug("AD-1002: tier resolve failed for %s", agent_id, exc_info=True)
    from probos.cognitive.llm_client import _LLM_TIERS  # AD-732: single source of truth
    available_tiers: list[str] = []
    cog = getattr(getattr(runtime, "config", None), "cognitive", None)
    for tier_name in _LLM_TIERS:
        if cog is not None and getattr(cog, f"llm_model_{tier_name}", ""):
            available_tiers.append(tier_name)
    model = {
        "resolved_tier": resolved_tier,
        "available_tiers": available_tiers,
        "note": (
            "Tier is resolved per agent (default 'standard') and configured "
            "globally in Settings -> LLM Tiers. Per-call routing can differ "
            "(vision for images, deeper tiers for some intents)."
        ),
    }

    return {
        "agent_id": agent_id,
        "agent_type": agent_type,
        "department": department,
        "instructions": instructions,
        "standing_order_tiers": tiers,
        "model": model,
    }


async def _revoke_superseded(store: Any, rows: list[Any]) -> list[str]:
    """BF-1061: soft-revoke the rows a Captain switch supersedes; return the ids revoked.

    ``store`` is a ``ToolPermissionStore``, ``SkillGrantStore`` or
    ``IntentGrantStore``; each has ``revoke_grant(grant_id) -> bool``. An
    on-disk store (the kind production opens) keeps the revoked row for audit;
    a DB-less store keeps no row, it only drops the id from its cache (BF-1066,
    #2143 G4). With an on-disk store, a row another writer
    revoked first returns ``False`` and is not reported. A DB-less store
    (``db_path=""``) answers ``True`` for any id, so there an already-revoked
    row is reported. A store exception propagates (Tier 3).
    """
    revoked: list[str] = []
    for row in rows:
        if await store.revoke_grant(row.id):
            revoked.append(row.id)
    return revoked


@router.post("/{agent_id}/capabilities/set")
async def set_agent_capability(
    agent_id: str,
    req: SetCapability,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-983b: Captain enables/disables a tool or cognitive skill on an agent.

    BF-1061: each switch writes one new row that carries the reason, then
    soft-revokes the rows it supersedes, so the stored decision is what the
    switch shows. Off is a restriction (for a tool at ``none``, the AD-909
    off-switch) and supersedes every earlier grant or restriction for the
    item. On is a standing grant (for a tool at ``read``) and supersedes every
    restriction and every grant not above it; a tool grant above ``read`` is
    kept, so On never lowers access. The new row is written before the
    revocations, and ``grant_id`` is that row. The store rows are the durable
    record; ``CAPABILITY_ACCESS_RESOLVED`` (live dispatch only: AD-1195
    grandfathered) also names the new row and the revoked rows. For a skill
    the switch sets the per-agent effective set (``effective_entries_for_agent``).
    The generalization of the AD-982 vision ``set`` endpoint to the full
    tool/skill set.
    """
    from probos.events import EventType

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    reason = req.reason or "captain_set"
    if req.kind == "tool":
        perms = getattr(runtime, "tool_permission_store", None)
        if perms is None:
            raise HTTPException(status_code=503, detail="tool_permission_store_unavailable")
        tool_registry = getattr(runtime, "tool_registry", None)
        if tool_registry is not None and tool_registry.get(req.id) is None:
            raise HTTPException(status_code=404, detail=f"Tool not found: {req.id}")
        from probos.tools.protocol import ToolPermission, permission_includes
        tool_rows = perms.get_active_grants_sync(agent_id, req.id)
        # BF-1061: each switch writes one new row that carries the reason (the
        # store row is the durable record; the event is not persisted). Off is
        # a restriction at NONE (one at READ left a READ-for-all tool usable);
        # On is a standing grant at READ. Written first, so a failed revoke on
        # Off leaves the tool off, in this process and after a restart: the
        # Captain layer applies rows in issue order and the Off is the newest
        # row (BF-1066, #2143 G4), unless the wall clock stepped back between
        # the writes.
        grant = await perms.issue_grant(
            agent_id, req.id,
            ToolPermission.READ if req.enabled else ToolPermission.NONE,
            is_restriction=not req.enabled, reason=reason, issued_by="captain",
        )
        if req.enabled:
            # On supersedes every restriction and every grant that does not
            # exceed READ; a grant above READ (a Tool Certifications WRITE
            # grant) is kept, so On never lowers access.
            tool_superseded = [
                g for g in tool_rows
                if g.is_restriction
                or not permission_includes(g.permission, ToolPermission.WRITE)
            ]
        else:
            # Off supersedes every earlier grant or restriction, so the readers
            # of grant rows agree with resolve_permission.
            tool_superseded = tool_rows
        revoked_ids = await _revoke_superseded(perms, tool_superseded)
        grant_id = grant.id
    elif req.kind == "skill":
        grant_store = getattr(runtime, "skill_grant_store", None)
        if grant_store is None:
            raise HTTPException(status_code=503, detail="skill_grant_store_unavailable")
        catalog = getattr(runtime, "cognitive_skill_catalog", None)
        if catalog is not None and catalog.get_entry(req.id) is None:
            raise HTTPException(status_code=404, detail=f"Skill not found: {req.id}")
        skill_rows = grant_store.get_active_grants_sync(agent_id, req.id)
        # BF-1061: a restriction wins over a grant in
        # effective_entries_for_agent, and this route is the only writer of
        # skill rows, so each switch writes one new row that carries the reason
        # and then revokes every earlier row: one live decision per skill.
        grant = await grant_store.issue_grant(
            agent_id, req.id,
            is_restriction=not req.enabled, reason=reason, issued_by="captain",
        )
        revoked_ids = await _revoke_superseded(grant_store, skill_rows)
        grant_id = grant.id
    else:  # capability (AD-1007: per-agent mesh-capability gate)
        store = getattr(runtime, "intent_grant_store", None)
        if store is None:
            raise HTTPException(status_code=503, detail="intent_grant_store_unavailable")
        # Validate the id is a real, reachable mesh capability.
        reachable = {mi["id"] for mi in _mesh_intents(runtime)}
        if req.id not in reachable:
            raise HTTPException(status_code=404, detail=f"Capability not found: {req.id}")
        # One active decision per (agent, capability): revoke any prior
        # grant/restriction first so the AD-1007 resolver stays unambiguous
        # (agent-precedence — the latest Captain decision is the only one live).
        revoked_ids = await _revoke_superseded(
            store, store.get_active_grants_sync(agent_id, req.id),
        )
        grant = await store.issue_grant(
            agent_id, req.id,
            is_restriction=not req.enabled, reason=reason, issued_by="captain",
        )
        grant_id = grant.id

    try:
        runtime.emit_event(
            EventType.CAPABILITY_ACCESS_RESOLVED,
            {
                "agent_id": agent_id,
                "kind": req.kind,
                "capability_id": req.id,
                "resolution": "captain_granted" if req.enabled else "captain_restricted",
                "reason": req.reason,
                "source": "captain_set",
                # BF-1061: the row that carries the decision and the rows it superseded.
                "grant_id": grant_id,
                "revoked_grant_ids": revoked_ids,
            },
        )
    except Exception:
        logger.warning(
            "AD-983b: emit_event(CAPABILITY_ACCESS_RESOLVED) failed for %s; "
            "grant applied but audit lost", agent_id, exc_info=True,
        )

    return {
        "agent_id": agent_id,
        "kind": req.kind,
        "id": req.id,
        "enabled": req.enabled,
        "grant_id": grant_id,
    }


# ── AD-721d-2: Counselor-mediated avatar revision ──────────────

@router.post("/{agent_id}/appearance/mediate")
async def mediate_appearance_revision(
    agent_id: str,
    req: MediateAppearanceRevision,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-721d-2: route a Captain's revision hint through a mediator agent.

    The mediator's agent_id is in the path (typically the Counselor). Body
    carries ``target_agent_id`` + ``captain_hint``. Uses the targeted-RPC
    primitive ``IntentBus.send(IntentMessage(target_agent_id=...))``, NOT
    broadcast — broadcast would fan out to all subscribers and re-trigger
    the mediator multiple times.
    """
    from probos.types import IntentMessage

    msg = IntentMessage(
        intent="mediate_appearance_revision",
        target_agent_id=agent_id,
        params={
            "target_agent_id": req.target_agent_id,
            "captain_hint": req.captain_hint,
        },
    )
    try:
        # BF-771: opt in to the raise so a denial is distinguishable here; the
        # default None is indistinguishable from an unreachable mediator.
        intent_result = await runtime.intent_bus.send(msg, raise_on_denial=True)
    except IntentAuthorizationDenied:
        # BF-771: a policy denial is not an unreachable mediator. Re-raised so
        # the app-wide handler renders 403; the broad catch below would report
        # 503 "mediator_unreachable", which sends the operator to diagnose an
        # outage that is not happening.
        raise
    except Exception:
        logger.warning(
            "AD-721d-2: intent_bus.send failed mediator=%s",
            agent_id, exc_info=True,
        )
        raise HTTPException(status_code=503, detail="mediator_unreachable")

    if intent_result is None:
        raise HTTPException(status_code=503, detail="mediator_unreachable")
    payload = getattr(intent_result, "result", None)
    if payload is None and isinstance(intent_result, dict):
        payload = intent_result.get("result")
    if not isinstance(payload, dict) or not payload.get("ok"):
        reason = (
            payload.get("reason")
            if isinstance(payload, dict)
            else "mediation_failed"
        ) or "mediation_failed"
        raise HTTPException(status_code=422, detail=reason)
    return payload


@router.get("/{agent_id}/avatar-telemetry")
async def agent_avatar_telemetry(
    agent_id: str,
    runtime: Any = Depends(get_runtime),
    _: None = Depends(require_crew_scope),
) -> dict[str, Any]:
    """AD-722: read-only avatar telemetry snapshot.

    Reuses the AD-721 ``_avatars_feature_check`` for the 3D-avatar gate
    (503 when avatars disabled), plus an AD-722-specific ``avatar_telemetry.enabled``
    gate. Returns 404 when the agent is missing. Never returns 422 — malformed
    persisted DSL becomes a degraded field with a 200 response (degraded_reasons).
    """
    _avatars_feature_check(runtime)

    cfg = getattr(runtime, "config", None)
    telemetry_cfg = getattr(cfg, "avatar_telemetry", None)
    if telemetry_cfg is None or not telemetry_cfg.enabled:
        raise HTTPException(status_code=503, detail="avatar_telemetry_disabled")

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    from probos.avatars.telemetry import build_telemetry_snapshot
    snap = await build_telemetry_snapshot(agent_id, runtime)
    return snap.to_dict()


@router.get("/{agent_id}/avatar-telemetry/history")
async def agent_avatar_telemetry_history(
    agent_id: str,
    limit: int = 100,
    since: float | None = None,
    runtime: Any = Depends(get_runtime),
    _: None = Depends(require_crew_scope),
) -> dict[str, Any]:
    """AD-722c: query persisted telemetry snapshots for an agent.

    Returns {"agent_id": ..., "rows": [{"ts": float, "snap": {...}}, ...]}.
    Empty `rows` when feature disabled, agent not found, or no history yet.
    """
    cfg = getattr(runtime, "config", None)
    telemetry_cfg = getattr(cfg, "avatar_telemetry", None)
    if telemetry_cfg is None or not telemetry_cfg.enabled:
        raise HTTPException(status_code=503, detail="avatar_telemetry_disabled")
    if not telemetry_cfg.history_enabled:
        return {"agent_id": agent_id, "rows": []}

    # Boundary defense — clamp limit. Don't 4xx; just clamp.
    limit = max(1, min(int(limit), 1000))

    writer = getattr(runtime, "avatar_telemetry_history", None)
    if writer is None:
        return {"agent_id": agent_id, "rows": []}

    rows = await writer.query(
        agent_id,
        limit=limit,
        since=since,
        retention_days=telemetry_cfg.history_retention_days,
    )
    return {"agent_id": agent_id, "rows": rows}


async def _safe_ws_close(websocket: WebSocket, *, code: int, reason: str) -> None:
    """Close a WebSocket without surfacing close-time races as ASGI errors.

    BF-626: when the peer has already disconnected — common during the boot
    window when the HXI opens the telemetry socket before crew agents finish
    registering, then reconnects — the underlying ``websockets`` legacy
    protocol can raise ``AttributeError: 'WebSocketProtocol' object has no
    attribute 'transfer_data_task'`` (or ``RuntimeError``) from inside
    ``close()`` because the data-transfer task was never created. The
    connection is going away regardless, so a failed close has no functional
    impact; swallow it (Tier-2 honest-degrade) rather than letting it bubble
    up as an unhandled ASGI exception in the server log.
    """
    try:
        await websocket.close(code=code, reason=reason)
    except Exception:
        logger.debug(
            "BF-626: WS close raced with peer disconnect "
            "(code=%s reason=%s); ignoring",
            code,
            reason,
            exc_info=True,
        )


@router.websocket("/{agent_id}/avatar-telemetry-stream")
async def agent_avatar_telemetry_stream(
    websocket: WebSocket,
    agent_id: str,
) -> None:
    """AD-722b: WebSocket push channel for avatar telemetry.

    Same feature gates as the GET endpoint. Subscribe → tier flip to
    HIGH via ``avatar_sampling_state.enter_popout``; disconnect → flip
    back via ``exit_popout``. Publish loop awaits both an interval timer
    (rate from ``current_rate_ms``) and a per-agent event (set by trigger
    surfaces). On either wake, builds + sends a fresh snapshot.

    Authentication: feature-gate-only — same model as the GET endpoint.
    Forward marker AD-722b-1 covers crew-scoped auth.
    """
    runtime = websocket.app.state.runtime
    # AD-722b-1: crew-scope auth gate (pre-accept). Pass-through when
    # ``auth.crew_scope_token`` is empty (default-OFF, backward-compat).
    if not await verify_ws_token(websocket, runtime):
        return
    cfg = getattr(runtime, "config", None)
    avatars_cfg = getattr(cfg, "avatars", None)
    telemetry_cfg = getattr(cfg, "avatar_telemetry", None)

    # Feature gate 1: avatars system disabled — close before accept.
    if avatars_cfg is None or not avatars_cfg.enabled:
        await _safe_ws_close(websocket, code=1008, reason="avatars_disabled")
        return
    # Feature gate 2: avatar telemetry disabled.
    if telemetry_cfg is None or not telemetry_cfg.enabled:
        await _safe_ws_close(websocket, code=1008, reason="avatar_telemetry_disabled")
        return
    # Agent existence check.
    agent = runtime.registry.get(agent_id)
    if agent is None:
        await _safe_ws_close(websocket, code=1008, reason="agent_not_found")
        return

    # Accept the handshake.
    await websocket.accept()

    # Max-connections enforcement — accept-then-immediate-close so the
    # client receives a structured close frame.
    from probos.avatars.ws_connection_manager import MaxConnectionsExceeded
    conn_manager = getattr(
        runtime, "avatar_telemetry_connection_manager", None,
    )
    sampling_state = getattr(runtime, "avatar_sampling_state", None)
    event_bus = getattr(runtime, "avatar_event_bus", None)
    if conn_manager is None or sampling_state is None or event_bus is None:
        await websocket.send_json(
            {"type": "error", "reason": "telemetry_runtime_unavailable"},
        )
        await _safe_ws_close(websocket, code=1011, reason="runtime_unavailable")
        return

    try:
        connection_id = conn_manager.register(agent_id, websocket)
    except MaxConnectionsExceeded:
        await websocket.send_json(
            {"type": "error", "reason": "max_connections_exceeded"},
        )
        await _safe_ws_close(websocket, code=1008, reason="max_connections_exceeded")
        return

    sampling_state.enter_popout(agent_id)
    event = event_bus.subscribe(agent_id)
    publish_task: asyncio.Task | None = None
    receive_task: asyncio.Task | None = None
    # AD-722b-3: per-connection diff state. Each WS connection has its
    # own "last sent" tracker so reconnects (which receive the full
    # initial snapshot) don't depend on cross-connection memory.
    last_sent_snap_dict: dict[str, Any] | None = None
    tick_count = 0
    try:
        from probos.avatars.telemetry import build_telemetry_snapshot
        from probos.avatars.telemetry_frames import (
            avatar_telemetry_frame_to_ws,
            select_avatar_telemetry_frame,
        )

        # Send an initial snapshot immediately on connect (UI populates fast).
        # AD-722b-2: also write to agent._last_self_avatar_snap so the agent's
        # own sensorium (INTEROCEPTION) stays fresh without re-polling.
        try:
            initial = await build_telemetry_snapshot(agent_id, runtime)
            agent._last_self_avatar_snap = initial
            initial_frame, last_sent_snap_dict = select_avatar_telemetry_frame(
                initial,
                previous_snapshot=None,
                tick_count=0,
                diff_enabled=telemetry_cfg.ws_diff_enabled,
                diff_threshold=telemetry_cfg.ws_diff_threshold,
                full_every_n=telemetry_cfg.ws_full_snapshot_every_n,
                force_full=True,
            )
            if initial_frame is not None:
                await websocket.send_json(
                    avatar_telemetry_frame_to_ws(initial_frame),
                )
            # AD-722c: best-effort persistence. Never blocks the publish.
            _hist = getattr(runtime, "avatar_telemetry_history", None)
            if _hist is not None:
                try:
                    await _hist.append(initial)
                except Exception:
                    logger.debug(
                        "AD-722c: history append raised on initial send",
                        exc_info=True,
                    )
            # AD-722d: best-effort Records significance write.
            _rw = getattr(runtime, "avatar_telemetry_records_writer", None)
            if _rw is not None:
                try:
                    await _rw.observe(initial)
                except Exception:
                    logger.debug(
                        "AD-722d: records writer raised on initial send",
                        exc_info=True,
                    )
        except Exception:
            logger.warning(
                "AD-722b: initial snapshot send failed for agent=%s",
                agent_id, exc_info=True,
            )

        async def _publish_loop() -> None:
            """Per-connection publish loop. Sleep-or-event-driven."""
            nonlocal tick_count, last_sent_snap_dict
            while True:
                rate_ms = sampling_state.current_rate_ms(agent_id)
                interval_s = max(0.05, float(rate_ms) / 1000.0)
                event.clear()
                # Race the timer against the event.
                wait_event = asyncio.create_task(event.wait())
                wait_timer = asyncio.create_task(asyncio.sleep(interval_s))
                try:
                    await asyncio.wait(
                        {wait_event, wait_timer},
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                finally:
                    for t in (wait_event, wait_timer):
                        if not t.done():
                            t.cancel()
                # Build + send.
                # AD-722b-2: same side-effect as initial — keep agent cache fresh.
                snap = await build_telemetry_snapshot(agent_id, runtime)
                agent._last_self_avatar_snap = snap
                tick_count += 1
                cfg_t = getattr(runtime.config, "avatar_telemetry", None)
                frame, last_sent_snap_dict = select_avatar_telemetry_frame(
                    snap,
                    previous_snapshot=last_sent_snap_dict,
                    tick_count=tick_count,
                    diff_enabled=(
                        cfg_t is not None and cfg_t.ws_diff_enabled
                    ),
                    diff_threshold=(
                        cfg_t.ws_diff_threshold if cfg_t is not None else 0.05
                    ),
                    full_every_n=(
                        cfg_t.ws_full_snapshot_every_n
                        if cfg_t is not None else 1
                    ),
                )
                if frame is not None:
                    await websocket.send_json(
                        avatar_telemetry_frame_to_ws(frame),
                    )
                # AD-722c: best-effort persistence. Never blocks the publish.
                _hist = getattr(runtime, "avatar_telemetry_history", None)
                if _hist is not None:
                    try:
                        await _hist.append(snap)
                    except Exception:
                        logger.debug(
                            "AD-722c: history append raised in publish loop",
                            exc_info=True,
                        )
                # AD-722d: best-effort Records significance write.
                _rw = getattr(runtime, "avatar_telemetry_records_writer", None)
                if _rw is not None:
                    try:
                        await _rw.observe(snap)
                    except Exception:
                        logger.debug(
                            "AD-722d: records writer raised in publish loop",
                            exc_info=True,
                        )

        async def _receive_loop() -> None:
            """Drain client messages so WebSocketDisconnect surfaces.

            v1 ignores client message content (no client-driven commands);
            the loop exists solely to detect disconnect. 30 s heartbeat
            ping is sent by this side when no other receive arrives.
            """
            while True:
                try:
                    await asyncio.wait_for(
                        websocket.receive_text(), timeout=30.0,
                    )
                except asyncio.TimeoutError:
                    await websocket.send_json(
                        {"type": "ping", "timestamp": time.time()},
                    )

        publish_task = asyncio.create_task(_publish_loop())
        receive_task = asyncio.create_task(_receive_loop())

        # Whichever finishes first ends the connection.
        done, pending = await asyncio.wait(
            {publish_task, receive_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for t in pending:
            t.cancel()
        # Surface any non-disconnect exception from the completed task.
        for t in done:
            exc = t.exception()
            if exc is not None and not isinstance(exc, WebSocketDisconnect):
                logger.warning(
                    "AD-722b: WS task ended for agent=%s with %s",
                    agent_id, type(exc).__name__, exc_info=exc,
                )

    except WebSocketDisconnect:
        pass
    except Exception:
        logger.warning(
            "AD-722b: WS handler error for agent=%s",
            agent_id, exc_info=True,
        )
    finally:
        # Cleanup MUST always run.
        if publish_task is not None and not publish_task.done():
            publish_task.cancel()
        if receive_task is not None and not receive_task.done():
            receive_task.cancel()
        try:
            event_bus.unsubscribe(agent_id, event)
        except Exception:
            logger.debug(
                "AD-722b: unsubscribe failed for agent=%s",
                agent_id, exc_info=True,
            )
        try:
            sampling_state.exit_popout(agent_id)
        except Exception:
            logger.debug(
                "AD-722b: exit_popout failed for agent=%s",
                agent_id, exc_info=True,
            )
        try:
            conn_manager.deregister(agent_id, connection_id)
        except Exception:
            logger.debug(
                "AD-722b: deregister failed for agent=%s",
                agent_id, exc_info=True,
            )


# AD-722b-4: fleet-level avatar telemetry stream.
# Same feature gates as the per-agent endpoint. Adds an additional
# fleet_stream_enabled gate. Iterates all crew agents on accept and
# fans out per-agent publish loops over a single WS connection.
# Every frame carries an explicit "agent_id" field (the per-agent
# endpoint omits it; HXI hooks distinguish by endpoint URL).
@router.websocket("/avatar-telemetry/stream")
async def fleet_avatar_telemetry_stream(websocket: WebSocket) -> None:
    runtime = websocket.app.state.runtime
    # AD-722b-1: crew-scope auth gate (pre-accept). Pass-through when
    # ``auth.crew_scope_token`` is empty (default-OFF, backward-compat).
    if not await verify_ws_token(websocket, runtime):
        return
    cfg = getattr(runtime, "config", None)
    avatars_cfg = getattr(cfg, "avatars", None)
    telemetry_cfg = getattr(cfg, "avatar_telemetry", None)

    if avatars_cfg is None or not avatars_cfg.enabled:
        await _safe_ws_close(websocket, code=1008, reason="avatars_disabled")
        return
    if telemetry_cfg is None or not telemetry_cfg.enabled:
        await _safe_ws_close(websocket, code=1008, reason="avatar_telemetry_disabled")
        return
    if not getattr(telemetry_cfg, "fleet_stream_enabled", True):
        await _safe_ws_close(websocket, code=1008, reason="fleet_stream_disabled")
        return

    await websocket.accept()

    sampling_state = getattr(runtime, "avatar_sampling_state", None)
    event_bus = getattr(runtime, "avatar_event_bus", None)
    if sampling_state is None or event_bus is None:
        await websocket.send_json(
            {"type": "error", "reason": "telemetry_runtime_unavailable"},
        )
        await _safe_ws_close(websocket, code=1011, reason="runtime_unavailable")
        return

    # Build the per-agent task set on accept. Discovery is a snapshot;
    # newly-spawned crew during the connection lifetime are NOT picked
    # up until the client reconnects. v1 simplification — AD-722b-4-1
    # forward marker for dynamic membership.
    crew_agents: list[tuple[str, Any]] = []
    for agent in runtime.registry.all():
        try:
            if is_crew_agent(agent, runtime.ontology):
                crew_agents.append((agent.agent_id, agent))
        except Exception:
            logger.debug(
                "AD-722b-4: crew discovery skipped agent during fleet accept",
                exc_info=True,
            )

    if not crew_agents:
        # Honest-degrade: no crew yet → close cleanly.
        await _safe_ws_close(websocket, code=1008, reason="no_crew_agents")
        return

    events: dict[str, asyncio.Event] = {}
    last_sent: dict[str, dict[str, Any] | None] = {}
    tick_counts: dict[str, int] = {}

    from probos.avatars.telemetry import build_telemetry_snapshot
    from probos.avatars.telemetry_frames import (
        avatar_telemetry_frame_to_ws,
        select_avatar_telemetry_frame,
    )

    for agent_id, _agent in crew_agents:
        sampling_state.enter_popout(agent_id)
        events[agent_id] = event_bus.subscribe(agent_id)
        last_sent[agent_id] = None
        tick_counts[agent_id] = 0

    publish_tasks: list[asyncio.Task] = []
    receive_task: asyncio.Task | None = None
    try:
        # Initial snapshot per agent.
        for agent_id, agent in crew_agents:
            try:
                initial = await build_telemetry_snapshot(agent_id, runtime)
                agent._last_self_avatar_snap = initial
                initial_frame, last_sent[agent_id] = (
                    select_avatar_telemetry_frame(
                        initial,
                        previous_snapshot=None,
                        tick_count=0,
                        diff_enabled=telemetry_cfg.ws_diff_enabled,
                        diff_threshold=telemetry_cfg.ws_diff_threshold,
                        full_every_n=telemetry_cfg.ws_full_snapshot_every_n,
                        force_full=True,
                    )
                )
                if initial_frame is not None:
                    await websocket.send_json(
                        avatar_telemetry_frame_to_ws(initial_frame),
                    )
                _hist = getattr(runtime, "avatar_telemetry_history", None)
                if _hist is not None:
                    try:
                        await _hist.append(initial)
                    except Exception:
                        logger.debug(
                            "AD-722b-4: history append raised on initial for %s",
                            agent_id, exc_info=True,
                        )
                _rw = getattr(runtime, "avatar_telemetry_records_writer", None)
                if _rw is not None:
                    try:
                        await _rw.observe(initial)
                    except Exception:
                        logger.debug(
                            "AD-722b-4: records writer raised on initial for %s",
                            agent_id, exc_info=True,
                        )
            except Exception:
                logger.warning(
                    "AD-722b-4: initial snapshot failed for agent=%s",
                    agent_id, exc_info=True,
                )

        async def _publish_one(agent_id: str, agent: Any) -> None:
            """Per-agent publish loop, mirroring the per-agent endpoint."""
            event = events[agent_id]
            while True:
                rate_ms = sampling_state.current_rate_ms(agent_id)
                interval_s = max(0.05, float(rate_ms) / 1000.0)
                event.clear()
                wait_event = asyncio.create_task(event.wait())
                wait_timer = asyncio.create_task(asyncio.sleep(interval_s))
                try:
                    await asyncio.wait(
                        {wait_event, wait_timer},
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                finally:
                    for t in (wait_event, wait_timer):
                        if not t.done():
                            t.cancel()
                snap = await build_telemetry_snapshot(agent_id, runtime)
                agent._last_self_avatar_snap = snap
                tick_counts[agent_id] += 1
                cfg_t = getattr(runtime.config, "avatar_telemetry", None)
                frame, last_sent[agent_id] = select_avatar_telemetry_frame(
                    snap,
                    previous_snapshot=last_sent[agent_id],
                    tick_count=tick_counts[agent_id],
                    diff_enabled=(
                        cfg_t is not None
                        and getattr(cfg_t, "ws_diff_enabled", False)
                    ),
                    diff_threshold=(
                        cfg_t.ws_diff_threshold if cfg_t is not None else 0.05
                    ),
                    full_every_n=(
                        cfg_t.ws_full_snapshot_every_n
                        if cfg_t is not None else 1
                    ),
                )
                if frame is not None:
                    await websocket.send_json(
                        avatar_telemetry_frame_to_ws(frame),
                    )
                _hist = getattr(runtime, "avatar_telemetry_history", None)
                if _hist is not None:
                    try:
                        await _hist.append(snap)
                    except Exception:
                        logger.debug(
                            "AD-722b-4: history append raised for %s",
                            agent_id, exc_info=True,
                        )
                _rw = getattr(runtime, "avatar_telemetry_records_writer", None)
                if _rw is not None:
                    try:
                        await _rw.observe(snap)
                    except Exception:
                        logger.debug(
                            "AD-722b-4: records writer raised for %s",
                            agent_id, exc_info=True,
                        )

        async def _receive_loop() -> None:
            while True:
                try:
                    await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                except asyncio.TimeoutError:
                    await websocket.send_json(
                        {"type": "ping", "timestamp": time.time()},
                    )

        for agent_id, agent in crew_agents:
            publish_tasks.append(asyncio.create_task(_publish_one(agent_id, agent)))
        receive_task = asyncio.create_task(_receive_loop())

        done, pending = await asyncio.wait(
            {*publish_tasks, receive_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for t in pending:
            t.cancel()
        for t in done:
            exc = t.exception()
            if exc is not None and not isinstance(exc, WebSocketDisconnect):
                logger.warning(
                    "AD-722b-4: fleet WS task ended with %s",
                    type(exc).__name__, exc_info=exc,
                )

    except WebSocketDisconnect:
        pass
    except Exception:
        logger.warning("AD-722b-4: fleet WS handler error", exc_info=True)
    finally:
        for t in publish_tasks:
            if not t.done():
                t.cancel()
        if receive_task is not None and not receive_task.done():
            receive_task.cancel()
        for agent_id in list(events):
            try:
                event_bus.unsubscribe(agent_id, events[agent_id])
            except Exception:
                logger.debug(
                    "AD-722b-4: unsubscribe failed for %s", agent_id, exc_info=True,
                )
            try:
                sampling_state.exit_popout(agent_id)
            except Exception:
                logger.debug(
                    "AD-722b-4: exit_popout failed for %s", agent_id, exc_info=True,
                )


@router.get("/{agent_id}/avatar-telemetry/divergence-history")
async def agent_avatar_divergence_history(
    agent_id: str,
    limit: int = 20,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-722a-5: read-only divergence history for one agent.

    Per-agent only (cross-crew is forward marker AD-722a-6 / #615).
    Most-recent-first. Returns ``history`` (capped at min(limit, ring_size))
    + ``aggregate`` (count + percentage walked over the configured window).

    Feature gate: ``avatar_telemetry.divergence_detection`` -- 503 when off,
    so the UI panel auto-hides without a separate capability probe.
    """
    _avatars_feature_check(runtime)

    cfg = getattr(runtime, "config", None)
    telemetry_cfg = getattr(cfg, "avatar_telemetry", None)
    if telemetry_cfg is None or not telemetry_cfg.enabled:
        raise HTTPException(status_code=503, detail="avatar_telemetry_disabled")
    if not getattr(telemetry_cfg, "divergence_detection", False):
        raise HTTPException(status_code=503, detail="divergence_detection_disabled")

    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    # Read-side clamp on limit (defense in depth -- caller-provided integer).
    if limit < 1:
        limit = 1
    history_map = getattr(runtime, "divergence_history", {}) or {}
    bucket = history_map.get(agent_id)
    entries = list(bucket) if bucket is not None else []

    # Most-recent-first.
    entries_reversed = list(reversed(entries))
    history_payload = [e.to_dict() for e in entries_reversed[:limit]]

    # Aggregate over the configured window (clamped to actual length).
    window_size = int(getattr(
        telemetry_cfg, "divergence_aggregate_window", 50,
    ))
    if window_size < 0:
        window_size = 0
    walked = entries_reversed[:window_size]
    total = len(walked)
    diverged = sum(1 for e in walked if e.result.magnitude > 0.0)
    percentage = (diverged / total) if total > 0 else 0.0

    return {
        "agent_id": agent_id,
        "history": history_payload,
        "aggregate": {
            "window_size": total,
            "total": total,
            "diverged": diverged,
            "percentage": percentage,
        },
    }


_LLM_DEGRADE_FALLBACK = (
    "(no reply — agent's LLM endpoint returned empty content; "
    "check upstream proxy/endpoint at the configured tier)"
)


def _llm_degrade_detail(runtime: Any) -> str:
    """Return "``overall``: ``per-tier detail``", or "" when undiagnosable.

    Empty is meaningful: it means the runtime has no evidence about *why* the
    reply was empty, which is exactly the case in which AD-1230 must not hold
    the turn. A retry is only worth promising against a diagnosis.

    ``get_health_status`` is on the client protocol, so this reads a supported
    surface rather than private state. Never raises: this runs on a path that
    has already failed, and a formatting error must not replace a diagnosis with
    a traceback.
    """
    client = getattr(runtime, "llm_client", None)
    getter = getattr(client, "get_health_status", None)
    if not callable(getter):
        return ""
    try:
        health = getter() or {}
        tiers = health.get("tiers") or {}
        if not isinstance(tiers, dict) or not tiers:
            return ""

        cooling: list[str] = []
        failing: list[str] = []
        for name, info in tiers.items():
            if not isinstance(info, dict):
                continue
            remaining = float(info.get("endpoint_cooldown_remaining_seconds", 0.0) or 0.0)
            if remaining > 0.0:
                cooling.append(f"{name} recovering in {remaining:.0f}s")
            elif str(info.get("status", "")) not in ("operational", ""):
                fails = int(info.get("consecutive_failures", 0) or 0)
                failing.append(
                    f"{name} {info.get('status')}"
                    + (f" after {fails} failures" if fails else "")
                )

        detail = "; ".join(cooling + failing)
        if not detail:
            return ""
        overall = str(health.get("overall", "") or "degraded")
        return f"{overall}: {detail}"
    except Exception:
        logger.warning(
            "BF-714: could not render the LLM health diagnosis for the degrade "
            "reply; falling back to the generic message",
            exc_info=True,
        )
        return ""


def _llm_degrade_message(runtime: Any) -> str:
    """BF-714: tell the Captain what the runtime already diagnosed.

    When a tier degrades, BF-612 recycles the pool, BF-674 opens a cooldown with
    a countdown, and BF-680 records the exhaustion — all correctly, all to a
    console the Captain cannot see from the HXI. The reply said "check upstream
    proxy/endpoint", which is an instruction to go and rediscover what the ship
    already knew.
    """
    detail = _llm_degrade_detail(runtime)
    if not detail:
        return _LLM_DEGRADE_FALLBACK
    # Leads with the recovery countdown when there is one, because that is
    # the only part the Captain can act on: wait, or don't.
    #
    # It then says to send the message again, because nothing will retry it.
    # The turn completed -- the router received a result and appended it --
    # so this message is spent. The first wording said "I'll answer normally
    # once it recovers", which reads as a promise to answer THIS message and
    # is false; the Captain reasonably asked whether a reply would arrive on
    # its own. An agent must not describe a recovery the system does not
    # perform. AD-1230 makes the promise available by making it true.
    return (
        f"(no reply — my language model is {detail}. "
        "Send that again once it recovers; this turn will not retry itself.)"
    )


def _decline_while_holding(runtime: Any, *, thread: Any) -> str:
    """AD-1230: refuse a new turn while this thread's earlier one is still held.

    Returns "" when the thread is free, so the handler dispatches normally.

    Checked BEFORE dispatch, which is the point: a thread whose turn is waiting
    on the model is waiting because the model is down, so the new turn would
    spend a call on an endpoint already in cooldown and come back empty. This
    costs nothing while it binds — once health returns the drain reopens the
    thread within a poll plus the settle delay — and it removes the one
    abandonment path that used to be silent, where a follow-up destroyed the
    question it followed up on.
    """
    queue = getattr(runtime, "deferred_turn_queue", None)
    if queue is None or thread is None:
        return ""
    try:
        waited = queue.held_for(thread.id)
    except Exception:
        logger.warning(
            "AD-1230: could not read the hold state for thread %s; the turn is "
            "dispatched normally rather than being refused on a failed read",
            getattr(thread, "id", "?"), exc_info=True,
        )
        return ""
    if waited is None:
        return ""
    # Only a real finite number is evidence of a hold. Anything else means the
    # read did not answer the question, and blocking a thread on that is worse
    # than dispatching -- so an unexpected value degrades to pre-AD-1230
    # behaviour rather than silently gagging the agent.
    if isinstance(waited, bool) or not isinstance(waited, (int, float)):
        logger.warning(
            "AD-1230: hold state for thread %s came back as %s, not a wait in "
            "seconds; dispatching the turn normally",
            getattr(thread, "id", "?"), type(waited).__name__,
        )
        return ""
    if not math.isfinite(waited):
        return ""
    from probos.cognitive.deferred_turns import format_ago

    detail = _llm_degrade_detail(runtime)
    state = f"my language model is {detail}" if detail else "the model is still down"
    # Says plainly that THIS message is not also queued. A Captain who thought
    # both were waiting would sit through the outage expecting two answers.
    return (
        f"(I'm still holding your message from {format_ago(waited)} and I answer "
        f"that one first — {state}. This message is not queued; send it again "
        "after I reply.)"
    )


def _hold_degraded_turn(
    runtime: Any,
    *,
    agent_id: str,
    thread: Any,
    params: dict[str, Any],
) -> str:
    """AD-1230: hold this turn for the model, returning the reply to send now.

    Returns "" when the turn was NOT held, so the caller falls through to the
    BF-714 resend wording. The two messages differ by exactly one promise and
    the queue's admission decision is what picks between them — a refusal must
    never be able to surface as "I'll answer this later".
    """
    queue = getattr(runtime, "deferred_turn_queue", None)
    if queue is None or thread is None:
        return ""
    detail = _llm_degrade_detail(runtime)
    if not detail:
        # No diagnosis means no evidence a retry would land differently.
        return ""
    try:
        if not queue.offer(thread_id=thread.id, agent_id=agent_id, params=params):
            return ""
    except Exception:
        logger.warning(
            "AD-1230: offering the degraded turn to the hold queue failed; "
            "the Captain is told to resend instead",
            exc_info=True,
        )
        return ""
    return (
        f"(holding that — my language model is {detail}. "
        "I'll answer it here once the model recovers.)"
    )


def _cancel_pending_follow_up(runtime: Any, agent_id: str) -> None:
    """AD-743: a Captain message cancels the agent's pending pacing follow-up, so
    the synthesized user-turn does not double-fire after it. Tier-2: a scheduler
    that raises is logged and the message proceeds."""
    _pacing = getattr(runtime, "conversation_pacing_scheduler", None)
    if _pacing is not None:
        try:
            _pacing.cancel_for_conversation(agent_id)
        except Exception:
            logger.debug(
                "AD-743: pacing cancel_for_conversation raised for agent=%s",
                agent_id, exc_info=True,
            )


class _DmSamplingGuard:
    """BF-813: one owner for the AD-722f HIGH-tier DM sampling bracket.

    The bracket used to be split across modules -- ``agent_chat`` entered, and
    step 8 of ``DmReplyPipeline`` exited -- so anything that stopped the route
    reaching that step orphaned the refcount permanently. The spurious-exit
    clamp does not cover it: the clamp only fires when the count is already
    <= 0, so an enter that is never matched never reaches it. Measured, all of
    them silent: a 403 left ``{'dm': 1}`` tier ``high``; so did a cancellation
    before dispatch, an error while shaping the response (HTTP 500), and a
    ``mark_reply_emitted`` that raised inside step 8 (HTTP 200).

    Held by the route, released in a ``finally``. ``release`` is one-shot and
    a no-op if ``enter`` never ran, so the early-return paths that deliberately
    never enter -- AD-732's honest-degrade, the crew gate -- cannot decrement a
    concurrent request's count.
    """

    __slots__ = ("_agent_id", "_bus", "_entered", "_state")

    def __init__(self, runtime: Any, agent_id: str) -> None:
        self._state = getattr(runtime, "avatar_sampling_state", None)
        self._bus = getattr(runtime, "avatar_event_bus", None)
        self._agent_id = agent_id
        self._entered = False

    def enter(self) -> None:
        if self._entered:
            return
        if self._state is not None:
            self._state.enter_dm(self._agent_id)
            self._entered = True
        if self._bus is not None:
            # AD-722b: wake WS publish loop — DM in-flight is a state change.
            self._bus.notify(self._agent_id)

    def release(self) -> None:
        """Guarded: this runs in a ``finally``, often with an exception in
        flight, and must never replace it with a less useful one."""
        if not self._entered:
            return
        self._entered = False
        try:
            if self._state is not None:
                self._state.exit_dm(self._agent_id)
            if self._bus is not None:
                # AD-722b: DM-exit is a state change ('responding' -> 'idle').
                self._bus.notify(self._agent_id)
        except Exception:
            logger.debug(
                "BF-813: could not release DM sampling for agent=%s; the count "
                "stays one too high for the life of the process, so this "
                "agent's telemetry samples at HIGH tier until restart",
                self._agent_id, exc_info=True,
            )


def _build_reply_metadata(
    intent_id: str, result: Any, response: dict[str, Any] | None,
) -> dict[str, Any]:
    """Metadata for the persisted agent reply row.

    Extracted from the append site so it can be tested against real values;
    inline, the only reachable assertion was that some assignment existed,
    which survives being given the wrong source (BF-766 review).

    A key is added only when its value is non-empty, so a turn carrying
    neither is byte-identical to before either was introduced.
    """
    meta: dict[str, Any] = {"intent_id": intent_id}
    # AD-1203: bind the claim to the calls behind it. Absent on a non-agentic
    # turn, and a fake runtime can return any shape, so never raise here — this
    # must not break the append that carries the Captain's reply.
    try:
        ref = str((getattr(result, "metadata", None) or {}).get("tool_trace_ref", "") or "")
    except Exception:
        ref = ""
    if ref:
        meta["tool_trace_ref"] = ref
    # BF-766: the AD-738e-1 emotion rode only on the HTTP response body, but the
    # server emits CHAT_THREAD_MESSAGE_APPENDED before returning it, so the
    # transcript usually wins the shared speech claim and spoke flat. On the row
    # it reaches whichever speaker wins.
    try:
        emotion = str((response or {}).get("emotion", "") or "")
    except Exception:
        emotion = ""
    if emotion:
        meta["emotion"] = emotion
    # AD-1357 (#1749): what the reply was given, beside it. Absent when the agent
    # recorded none, so such a turn's metadata is unchanged.
    meta.update(context_manifest_metadata(result))
    return meta


def _captain_message_count(store: Any, thread_id: str) -> int | None:
    """BF-1023 (#1956): how many messages the Captain has in the thread; None when the store gives no count."""
    try:
        return store.count_messages(thread_id, role="captain")
    except Exception:
        logger.warning(
            "BF-1023: could not count the Captain's messages in thread=%s; this check for words spoken over the call "
            "greeting has no result",
            thread_id, exc_info=True,
        )
        return None  # BF-1023: unknown, not zero


def _captain_spoke_since(store: Any, thread: Any, before: int | None) -> bool:
    """BF-1023: whether the Captain wrote in the thread after ``before`` was counted. False when a count is missing."""
    if before is None:
        return False
    now = _captain_message_count(store, thread.id)
    return now is not None and now > before


def _visual_ask_still_counts(store: Any, thread: Any, current: Any) -> bool:
    """BF-1028 S2 (#1963): whether one of the Captain's last messages in this live call asked about what he shows.

    "Try again" and "Try it now" follow such a question and name nothing visual themselves. His messages are read in the
    order they were stored, from the start of the running call up to ``current``, the one being answered: what he says
    while it waits for its attachment belongs to later turns. The clock says only how old a question is. A work item an
    agent wrote is stored under his role too (AD-839) and is left out. False outside a call, for a call whose start was
    not stored, for a turn that stored no message, and when the thread or one of those questions cannot be used.
    """
    from probos.cognitive.salience import VISUAL_FOLLOW_THROUGH_SECONDS, VISUAL_FOLLOW_THROUGH_TURNS, visual_ask

    after = live_call_started_after(thread) if current is not None else None
    if after is None:
        return False
    try:
        rows = store.messages_after(thread.id, after, role="captain", through=current.id)
        said = [row for row in rows if (row.metadata or {}).get("source") != "work_item_dispatch"]
        now = time.time()
        return any(
            visual_ask(row.body) and 0 <= now - row.created_at <= VISUAL_FOLLOW_THROUGH_SECONDS
            for row in said[-(VISUAL_FOLLOW_THROUGH_TURNS + 1):]
        )
    except Exception:
        logger.warning(
            "BF-1028: could not read or use thread=%s for a visual question in the Captain's last messages; the camera scene "
            "is weighed on this message alone",
            thread.id, exc_info=True,
        )
        return False


def _unheard_greeting(agent_id: str, callsign: str, thread: Any) -> dict[str, Any]:
    """BF-1023: the answer to a call greeting the Captain spoke over. ``system`` tells the HXI to show and say nothing."""
    logger.info("BF-1023: the Captain spoke before the call greeting of agent=%s was ready; it is not saved", agent_id)
    return {
        "response": "", "callsign": callsign, "agentId": agent_id, "system": True,
        "thread_id": thread.id, "title": thread.title,
    }


@router.post("/{agent_id}/thread")
async def get_or_create_agent_thread(
    agent_id: str, runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1058: get-or-create the implicit default 1:1 thread for a crew agent.

    Lets the HXI materialize the canonical 1:1 thread WITHOUT sending a message
    — e.g. to start a call from a fresh chat. Returns the SAME race-safe
    ``get_or_create_default_for_agent`` thread the first DM would resolve to (the
    AD-791a default-thread convention), so a later message reconciles to it
    rather than forking a parallel thread. Crew-only, mirroring ``agent_chat``.
    """
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    if not is_crew_agent(agent, runtime.ontology):
        raise HTTPException(
            status_code=400,
            detail=f"Agent {agent_id} is not a crew agent — direct chat is crew-only",
        )
    store = getattr(runtime, "chat_thread_store", None)
    if store is None:
        raise HTTPException(status_code=503, detail="chat thread store unavailable")
    callsign = ""
    if hasattr(runtime, "callsign_registry"):
        try:
            callsign = runtime.callsign_registry.get_callsign(agent.agent_type) or ""
        except Exception:
            callsign = ""
    thread = store.get_or_create_default_for_agent(agent_id, callsign or agent_id)
    return thread.to_dict()


@router.post("/{agent_id}/chat")
async def agent_chat(agent_id: str, req: AgentChatRequest, runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Send a direct message to a specific agent and get their response.

    BF-813: this exists only to own the AD-722f DM-sampling bracket end to end.
    A ``finally`` here is the one place that survives every way the handler can
    stop -- a 403, a cancellation, an error shaping the response, a pipeline
    step that raises -- each of which previously left the refcount elevated for
    the life of the process. The guard is one-shot and a no-op when the handler
    returned before entering, so the deliberate never-enter paths (the crew
    gate, AD-732 honest-degrade) cannot decrement a concurrent request.
    """
    _dm_guard = _DmSamplingGuard(runtime, agent_id)
    _owned_steps_turns: list[
        tuple[
            Any,
            owned_steps.OwnedStepsActualContext,
            owned_steps.OwnedStepsViewReference,
        ]
    ] = []
    try:
        return await _agent_chat_impl(
            agent_id,
            req,
            runtime,
            _dm_guard,
            _owned_steps_turns,
        )
    finally:
        await _expire_owned_steps_turns(_owned_steps_turns)
        _dm_guard.release()


async def _agent_chat_impl(
    agent_id: str,
    req: AgentChatRequest,
    runtime: Any,
    _dm_guard: _DmSamplingGuard,
    _owned_steps_turns: list[
        tuple[
            Any,
            owned_steps.OwnedStepsActualContext,
            owned_steps.OwnedStepsViewReference,
        ]
    ],
) -> dict[str, Any]:
    """The agent-chat handler proper. See `agent_chat` for why it is split."""
    # BF-932: log-only stamps of the Captain-DM timeline (``time.perf_counter``); one line is written after the send.
    _t_entry = time.perf_counter()
    _t_thread = _t_vision = _t_hook0 = _t_hook1 = _t_entry
    _hook = "skipped"
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    if not is_crew_agent(agent, runtime.ontology):
        raise HTTPException(status_code=400, detail=f"Agent {agent_id} is not a crew agent — direct chat is crew-only")

    # AD-1343: a stopped agent takes no DM turn. Refused before the thread, the owned-steps
    # capture, the send and the reply pipeline, so nothing is held, stored or replayed.
    _stopped = active_stop(getattr(runtime, "agent_stops", None), agent_id, SEAM_DM_ROUTE)
    # AD-1346 M3c: the shadow decision beside the check, with what the check did; it blocks nothing.
    shadow_at(getattr(runtime, "admission_service", None), presented_id=agent_id, work_kind="direct_message", seam=SEAM_DM_ROUTE, origin="system" if getattr(req, "system_trigger", False) is True else "captain", origin_id="dm_route", refused=_stopped is not None)
    if _stopped is not None:
        raise HTTPException(status_code=409, detail=_stopped.sender_detail())

    # AD-791a: resolve (or create) the implicit default 1:1 thread for this
    # agent. The chat-thread substrate exists since AD-791; AD-791a wires
    # it into the actual turn flow. ``get_or_create_default_for_agent`` is
    # race-safe via BEGIN IMMEDIATE so two concurrent first-turn requests
    # can't both insert. Tier-2 log-and-degrade: a missing store (early
    # boot / test runtime) yields ``thread = None`` and the rest of the
    # handler proceeds without thread wiring — backward-compatible with
    # any caller that never sees chat_thread_store.
    _thread_store = getattr(runtime, "chat_thread_store", None)
    thread = None
    if _thread_store is not None:
        try:
            _callsign_for_thread = ""
            if hasattr(runtime, "callsign_registry"):
                try:
                    _callsign_for_thread = (
                        runtime.callsign_registry.get_callsign(agent.agent_type) or ""
                    )
                except Exception:
                    _callsign_for_thread = ""
            _title = _callsign_for_thread or agent_id
            # AD-791a: optional explicit thread_id override (forward-compat
            # with AD-792 sidebar). When set, must reference an existing
            # thread that includes this agent in its participants list.
            _explicit_id = getattr(req, "thread_id", None)
            if _explicit_id:
                _explicit = _thread_store.get_thread(_explicit_id)
                if _explicit is None or agent_id not in _explicit.participants:
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid thread_id for this agent",
                    )
                thread = _explicit
            else:
                thread = _thread_store.get_or_create_default_for_agent(
                    agent_id, _title,
                )
            # AD-794/AD-809: the captain-message append happens AFTER
            # the /personality slash-command guard + maybe_auto_name
            # below — the slash-command handler logs the captain side
            # itself, and auto-name needs to see the original title.
        except HTTPException:
            raise
        except Exception:
            logger.warning(
                "AD-791a: chat-thread resolve failed for agent=%s; "
                "continuing without thread wiring",
                agent_id, exc_info=True,
            )
            thread = None

    # AD-809: /personality slash command — pure thread-state op. Runs
    # BEFORE auto-name (so the slash-command syntax never names the
    # thread) and BEFORE the captain-message append (the handler logs
    # both the captain command and the system reply itself). Early-
    # return short-circuits IntentBus dispatch and the agent turn.
    if (
        _thread_store is not None
        and thread is not None
        and is_personality_command(req.message)
    ):
        try:
            _personality_result = handle_personality_command(
                req.message,
                thread_id=thread.id,
                store=_thread_store,
            )
            _thread_store.append_message(
                thread.id,
                author_id="captain",
                role="captain",
                body=req.message,
                metadata={"slash_command": "personality"},
            )
            _thread_store.append_message(
                thread.id,
                author_id="system",
                role="system",
                body=_personality_result["system_reply"],
                metadata={
                    "slash_command": "personality",
                    "applied": _personality_result["applied"],
                },
            )
        except Exception:
            logger.warning(
                "AD-809: /personality handler failed for thread=%s agent=%s",
                thread.id, agent_id, exc_info=True,
            )
            _personality_result = {
                "system_reply": "Personality command failed; please try again.",
                "applied": None,
            }
        return {
            "response": _personality_result["system_reply"],
            "thread_id": thread.id,
            "system": True,
            "applied": _personality_result.get("applied"),
            "dag": None,
            "results": None,
        }

    # AD-1156: /mode -- the one writer of this conversation's plan/execute
    # mode. Default-OFF (``dm_agentic.agent_modes_enabled``): off, a message
    # starting /mode reaches the agent as ordinary text, exactly as before.
    # Same place and contract as /personality above: before auto-name and the
    # captain append (the handler logs both sides itself), and an early
    # return, so the command is never dispatched to the agent.
    if (
        _thread_store is not None
        and thread is not None
        and not req.system_trigger
        and agent_modes_enabled(runtime)
        and is_mode_command(req.message)
    ):
        # A-3: /mode is a Captain message too, so it cancels a pending AD-743
        # follow-up as every other message does: one an execute-mode reply
        # scheduled must not run after the Captain chose plan mode.
        _cancel_pending_follow_up(runtime, agent_id)
        return await handle_mode_command(
            req.message,
            thread=thread,
            agent_id=agent_id,
            store=_thread_store,
            loop_enabled=dm_agentic_loop_enabled(runtime),
            event_log=getattr(runtime, "event_log", None),
        )

    # AD-794: first-turn auto-name from the message body. Idempotent;
    # returns None when the thread is locked, already renamed, or the
    # heuristic produced no useful title. Refresh the local ``thread``
    # var after so downstream code sees the new title. AD-1062: a system
    # trigger (e.g. a call-open greeting) carries synthetic stage-direction
    # text — never name the thread from it.
    if _thread_store is not None and thread is not None and not req.system_trigger:
        try:
            _renamed = _thread_store.maybe_auto_name(thread.id, req.message)
            if _renamed is not None:
                thread = _renamed
        except Exception:
            logger.warning(
                "AD-794: maybe_auto_name failed for thread=%s agent=%s",
                thread.id, agent_id, exc_info=True,
            )

    # AD-791a: log the captain side of the turn before dispatch so the
    # message log reflects the operator's input even if the downstream
    # pipeline raises. (Moved below the /personality guard + auto-name
    # per AD-794 Section 2 ordering.) AD-1062: a system trigger (call-open
    # greeting) is NOT a Captain utterance — skip logging it so only the
    # agent's greeting reply lands in the transcript.
    _captain_row = None  # BF-1028 S2: the message this turn stored; later ones can be stored before this turn is answered
    if _thread_store is not None and thread is not None and not req.system_trigger:
        try:
            _captain_row = _thread_store.append_message(
                thread.id,
                author_id="captain",
                role="captain",
                body=req.message,
                metadata={},
            )
        except Exception:
            logger.warning(
                "AD-791a: append captain message failed for thread=%s agent=%s",
                thread.id, agent_id, exc_info=True,
            )

    # BF-1023 (#1956): a call greeting notes how many messages the Captain had in the thread when it began.
    _said_before = (
        _captain_message_count(_thread_store, thread.id)
        if thread is not None and req.system_trigger is True else None
    )

    _t_thread = time.perf_counter()  # BF-932: log-only; the thread-store calls above run synchronously on the event loop

    # AD-743: Captain interruption cancels any pending pacing follow-up so the
    # synthesized user-turn doesn't double-fire after a fresh Captain message.
    _cancel_pending_follow_up(runtime, agent_id)

    # AD-725 (Wave 159): targeted sub-intent dispatch (DM one-shot pre-LLM
    # lookup). Tier-2 — never blocks the DM. When the classifier matches and
    # the lookup returns content, the recall block prepends message_text so
    # the receiving agent's LLM call sees it as part of the user message.
    # Default config: dm_targeted_lookup.enabled=False — opt-in only.
    targeted_recall_block: str | None = None
    try:
        _dm_cfg = getattr(runtime.config, "dm_targeted_lookup", None)
        if _dm_cfg is not None and _dm_cfg.enabled:
            from probos.cognitive.dm_targeted_lookup import LookupDispatcher
            _dispatcher = LookupDispatcher(runtime=runtime, config=_dm_cfg)
            _result = await _dispatcher.maybe_lookup(
                req.message, agent_id=agent_id,
            )
            if _result is not None and _result.content:
                targeted_recall_block = (
                    f"--- Targeted Recall ({_result.lookup_type}) ---\n"
                    f"{_result.content}\n"
                    f"--- End Recall ---"
                )
                logger.info(
                    "AD-725: agent=%s lookup_type=%s elapsed_ms=%.1f chars=%d",
                    agent_id, _result.lookup_type,
                    _result.elapsed_ms, len(_result.content),
                )
    except Exception:
        logger.debug("AD-725: dispatcher branch failed", exc_info=True)

    # AD-730 (Wave 151): vision pipe-through for per-agent DMs.
    # When req.attachment_ids includes an image MIME AND attachments.vision_tier
    # is operational, build the Anthropic-shape multimodal messages array and
    # pass it through IntentMessage.params['vision_messages']. The receiving
    # agent's direct_message handler routes that to LLMRequest(messages=...)
    # via the configured vision tier. When images are absent OR vision tier is
    # degraded, fall back to AD-720d's text-only augmentation (markers + extracted
    # text) so the agent at least sees the attachment names.
    # Tier-2 log-and-degrade throughout: failures revert to the original message.
    message_text = req.message
    vision_messages: list[dict[str, object]] | None = None
    # AD-720d-1: per-attachment timing list; populated when the vision branch
    # builds the multimodal messages. Stays empty for non-attachment DMs so
    # the episode outcome block at lines ~1228-1252 always sees a list.
    per_attachment: list[dict[str, object]] = []
    has_image_attachment = False
    if req.attachment_ids:
        cfg_attach = getattr(runtime.config, "attachments", None)
        if cfg_attach is not None and getattr(cfg_attach, "enabled", False):
            try:
                from probos.cognitive.vision_dispatch import (
                    augment_prompt_with_attachment_text,
                    build_multimodal_messages,
                )
                from probos.routers.chat import _get_attachment_store

                store = _get_attachment_store(runtime)

                async def _mime_lookup(content_hash: str) -> str | None:
                    return await store.mime_for(content_hash)

                # Build the multimodal array once; we may use either the
                # vision-tier path (image_ids present + tier operational) or
                # fall back to the text-only augmentation.
                messages, image_ids, per_attachment = await build_multimodal_messages(
                    prompt=req.message,
                    attachment_ids=list(req.attachment_ids),
                    store=store,
                    mime_lookup=_mime_lookup,
                    text_extraction_max_bytes=cfg_attach.text_extraction_max_bytes,
                    pdf_extraction_enabled=cfg_attach.pdf_extraction_enabled,
                )

                # AD-720d-1: soft warning when image count exceeds the operator
                # threshold. Log-only; never blocks or truncates. Cap the
                # logged attachment_ids list at the first 10 entries.
                warn_threshold = getattr(cfg_attach, "multi_image_warn_threshold", 0)
                if image_ids and warn_threshold and len(image_ids) > warn_threshold:
                    capped = list(req.attachment_ids)[:10]
                    logger.warning(
                        "AD-720d-1: per-agent DM vision turn includes %d images "
                        "(threshold=%d); proceeding without truncation. "
                        "agent_id=%s attachment_ids[:10]=%s",
                        len(image_ids), warn_threshold, agent_id, capped,
                    )

                # AD-730-2: hard cap + downscale + budget gates.
                # Order: cap check first (cheapest), then downscale
                # (rebuilds image_ids when any image was resized), then
                # budget (after downscale because budget tracks final
                # delivered images, not pre-compression count).
                if image_ids:
                    from probos.attachments.image_policy import (
                        ImagePolicyEnforcer, ImagePolicyError,
                    )
                    _enforcer = ImagePolicyEnforcer(runtime, cfg_attach)
                    try:
                        _enforcer.check_hard_cap(len(image_ids))
                    except ImagePolicyError as e:
                        raise HTTPException(
                            status_code=e.status_code, detail=e.detail,
                        )
                    _downscaled = await _enforcer.downscale_if_needed(
                        image_ids, store,
                    )
                    if _downscaled != image_ids:
                        # Rebuild the multimodal payload with the downscaled
                        # hashes substituted for the originals. Walk the
                        # caller's attachment_ids; only IMAGE hashes change.
                        _trans = dict(zip(image_ids, _downscaled))
                        _new_attach_ids = [
                            _trans.get(a, a) for a in req.attachment_ids
                        ]
                        messages, image_ids, per_attachment = await build_multimodal_messages(
                            prompt=req.message,
                            attachment_ids=_new_attach_ids,
                            store=store,
                            mime_lookup=_mime_lookup,
                            text_extraction_max_bytes=cfg_attach.text_extraction_max_bytes,
                            pdf_extraction_enabled=cfg_attach.pdf_extraction_enabled,
                        )
                    # Budget last — operates on the final delivered count.
                    _captain_id = getattr(runtime, "captain_id", None) or "default"
                    try:
                        _enforcer.check_budget(_captain_id, len(image_ids))
                    except ImagePolicyError as e:
                        headers: dict[str, str] = {}
                        if e.retry_after_seconds is not None:
                            headers["Retry-After"] = str(int(e.retry_after_seconds))
                        raise HTTPException(
                            status_code=e.status_code,
                            detail=e.detail,
                            headers=headers,
                        )

                if image_ids:
                    # AD-720d-2: vision_capable gate. If the receiving
                    # agent's CrewProfile.vision_capable is False, demote
                    # this turn to the text-only fallback path. The Captain
                    # attached the image deliberately — we surface attachment
                    # markers, NOT an honest-degrade refusal (that's
                    # AD-732's job for unconfigured/unhealthy *tiers*, a
                    # different failure mode).
                    _prof = runtime.callsign_registry.get_profile(
                        agent.agent_type
                    )
                    if not (_prof or {}).get("vision_capable", False):
                        logger.info(
                            "AD-720d-2: agent_id=%s vision_capable=False; "
                            "routing image attachment through text-only "
                            "fallback (attachment_ids=%s)",
                            agent_id, list(req.attachment_ids),
                        )
                        image_ids = []

                if image_ids:
                    tier = cfg_attach.vision_tier
                    # AD-730-5: per-agent_type override resolves to a
                    # specialized vision tier when configured; otherwise
                    # returns the default. Pure function.
                    from probos.cognitive.vision_dispatch import (
                        resolve_vision_tier_for_agent,
                    )
                    _override = resolve_vision_tier_for_agent(
                        cfg_attach, agent.agent_type, tier
                    )
                    health = runtime.llm_client.get_health_status()
                    if _override != tier and _override not in (
                        health.get("tiers", {}) or {}
                    ):
                        logger.warning(
                            "AD-730-5: vision_tier_overrides[%s]=%s not "
                            "registered in LLM client; falling back to "
                            "default tier=%s",
                            agent.agent_type, _override, tier,
                        )
                    else:
                        tier = _override
                    tier_status = (
                        health.get("tiers", {}).get(tier) or {}
                    ).get("status")
                    from probos.cognitive.vision_dispatch import (
                        VISION_UNCONFIGURED_MESSAGE,
                        VISION_UNHEALTHY_MESSAGE,
                        is_vision_tier_configured,
                    )
                    # AD-732: honest-degrade fires for unconfigured OR
                    # unhealthy vision. Early-return BEFORE
                    # _sampling_state.enter_dm + intent_bus.send so
                    # never-enter → never-exit holds (no DM refcount leak).
                    # The agent has no way to surface a missing endpoint
                    # to the crew; the OS speaks for itself.
                    configured = is_vision_tier_configured(
                        runtime.config.cognitive, tier
                    )
                    # BF-271 (2026-05-12): 'recovering' is operational. It
                    # means the tier has had recent successes but hasn't yet
                    # met the dwell-time threshold to clear its failure
                    # counter. The endpoint IS working — refusing to use it
                    # is over-cautious and produces honest-degrade messages
                    # for a working tier. AD-732's gate fires only on
                    # 'degraded'/'unreachable' (real failures).
                    if not configured or tier_status not in ("operational", "recovering"):
                        # callsign_registry is a stable runtime attribute
                        # (initialized in ProbOSRuntime.__init__); no guard.
                        _callsign = runtime.callsign_registry.get_callsign(
                            agent.agent_type
                        )
                        if not configured:
                            logger.info(
                                "AD-732: agent_chat vision DM unconfigured "
                                "for %s; honest-degrade. attachment_ids=%s",
                                agent_id, list(req.attachment_ids),
                            )
                            return {
                                "response": VISION_UNCONFIGURED_MESSAGE,
                                "callsign": _callsign,
                                "agentId": agent_id,
                            }
                        logger.warning(
                            "AD-732: agent_chat vision tier=%s unhealthy "
                            "(status=%s) for %s; honest-degrade. "
                            "attachment_ids=%s",
                            tier, tier_status, agent_id, list(req.attachment_ids),
                        )
                        return {
                            "response": VISION_UNHEALTHY_MESSAGE,
                            "callsign": _callsign,
                            "agentId": agent_id,
                        }
                    vision_messages = messages
                    has_image_attachment = True
                    # Keep message_text as the original Captain text so
                    # episodic memory remains search-friendly; the LLM
                    # sees the full multimodal array via vision_messages.

                if vision_messages is None:
                    # Text-only path: either no images, or vision degraded.
                    message_text = await augment_prompt_with_attachment_text(
                        prompt=req.message,
                        attachment_ids=list(req.attachment_ids),
                        store=store,
                        mime_lookup=_mime_lookup,
                        text_extraction_max_bytes=cfg_attach.text_extraction_max_bytes,
                        pdf_extraction_enabled=cfg_attach.pdf_extraction_enabled,
                    )
            except Exception as e:
                logger.warning(
                    "agent_chat attachment augmentation failed for %s: %s: %s; "
                    "falling back to text-only message",
                    agent_id, type(e).__name__, e,
                )

    from probos.types import IntentMessage
    # AD-725 (Wave 159): prepend the targeted recall block so the receiving
    # agent's LLM call sees it as part of the user message.
    if targeted_recall_block is not None:
        message_text = f"{targeted_recall_block}\n\n{message_text}"

    # AD-793 (Wave 196): project preamble. When the thread belongs to a
    # project with a non-empty description, prepend the Captain-authored
    # "what this project is about" framing. Inserts BETWEEN recall and
    # visual prepend so the final on-the-wire order is:
    #     visual → project → recall → user
    # Tier-2 honest-degrade: missing store / deleted project / empty
    # description silently omit the block (no crash, no fabrication).
    # Delimiter framing matches AD-733a / BF-294 provenance pattern.
    _project_preamble: str | None = None
    try:
        _project_id = getattr(thread, "project_id", None) if thread else None
        # Type-guard: real ChatThread.project_id is str | None. Defends
        # against MagicMock-auto-attribute test stubs (BF-287 / phantom-
        # via-MagicMock pattern) where attribute access returns a
        # truthy mock that would otherwise inject a garbage preamble.
        if isinstance(_project_id, str) and _project_id:
            _project_store = getattr(runtime, "project_store", None)
            if _project_store is not None:
                _project = _project_store.get_project(_project_id)
                if (
                    _project is not None
                    and isinstance(getattr(_project, "description", None), str)
                    and _project.description.strip()
                    and isinstance(getattr(_project, "name", None), str)
                ):
                    _project_preamble = (
                        f"--- Project: {_project.name} ---\n"
                        f"{_project.description.strip()}\n"
                        f"--- End Project Context ---"
                    )
    except Exception:
        logger.debug("AD-793: project preamble lookup failed", exc_info=True)
    if _project_preamble is not None:
        message_text = f"{_project_preamble}\n\n{message_text}"

    # AD-1031: camera/visual scene as a salience-gated bid. When
    # ``camera_scene_bid_enabled`` is ON, the scene is NOT prepended onto
    # ``message_text`` below; instead it is handed to the agent via params so
    # the agent bids it salience-gated (PROMINENT only when the Captain
    # referenced vision / the frame materially changed / it's a visual task).
    # Default-OFF ⇒ these capture vars stay None/0.0 and the AD-733a prepend
    # runs exactly as today (byte-identical). Read defensively (getattr chain).
    _visual_scene_for_bid: str | None = None
    _visual_novelty_for_bid: float = 0.0
    _visual_summary_for_bid: str = ""
    _visual_follow_through: bool = False  # BF-1028 S2: an earlier visual question of this call speaks for this turn
    _camera_scene_bid_on = bool(
        getattr(
            getattr(
                getattr(getattr(runtime, "config", None), "memory", None),
                "attention",
                None,
            ),
            "camera_scene_bid_enabled",
            False,
        )
    )

    _t_vision = time.perf_counter()  # BF-932: log-only

    # AD-733a (Wave 171): prepend the agent's current visual context.
    # Confabulation guard (BF-294 lesson): render_for_prompt returns a
    # non-empty "no data" sentinel when the buffer is empty, so the agent
    # never silently invents a scene. Tier-2 — failure logs at debug and
    # drops the visual block; the DM still goes through. The injection is
    # gated on perception.enabled so disabling the subsystem cleanly
    # removes the block from every DM (BF-294: silent-omit is acceptable
    # when the subsystem is off; the agent has no vision expectation).
    try:
        _perception_cfg = getattr(getattr(runtime, "config", None), "perception", None)
        if _perception_cfg is not None and getattr(_perception_cfg, "enabled", False):
            # AD-733c-1: force-describe the latest captured frame. BF-932
            # (#1670): the describe is started, not awaited (bounded at 4 s
            # inside VisionConsumer.force_describe_current_frame); this reply
            # renders whatever the WM already contains. The fresh description
            # is present once the describe lands in working memory; an
            # immediate second DM may still get the sentinel.
            _consumer = getattr(runtime, "vision_consumer", None)
            if _consumer is not None and getattr(
                _perception_cfg, "dm_force_describe_enabled", True,
            ):
                _t_hook0 = time.perf_counter()
                try:
                    from probos.perception.consumer import refresh_scene_in_background

                    refresh_scene_in_background(_consumer, timeout_s=4.0)
                    _hook = "scheduled"  # BF-932: log-only; set once the describe is started
                except Exception:
                    _hook = "failed"  # BF-932: log-only; starting the describe raised, nothing runs
                    logger.debug(
                        "AD-733c-1: force_describe raised for %s",
                        agent_id, exc_info=True,
                    )
                _t_hook1 = time.perf_counter()
            # AD-733c-2: notify the mode controller of DM activity so the
            # AMBIENT -> ENGAGED transition (and ENGAGED freshness) tracks
            # the real conversational tempo.
            _mode_ctrl = getattr(runtime, "perception_mode_controller", None)
            # AD-733c-5: prefer per-agent controller via the registry so
            # DMs to one agent don't transition the whole mesh.
            _engagement = getattr(runtime, "perception_engagement_registry", None)
            if _engagement is not None:
                _per_agent_ctrl = _engagement.get(agent_id)
                if _per_agent_ctrl is not None:
                    _mode_ctrl = _per_agent_ctrl
            if _mode_ctrl is not None:
                try:
                    _mode_ctrl.note_dm_activity()
                except Exception:
                    logger.debug(
                        "AD-733c-2: note_dm_activity raised", exc_info=True,
                    )
            from probos.perception.consumer import get_or_create_working_memory
            _wm = get_or_create_working_memory(agent_id)
            # AD-1055: a stale (camera-off) frame renders as the no-data
            # sentinel, not a carried-over scene from a prior session.
            _scene_block = _wm.render_for_prompt(
                freshness_s=getattr(_perception_cfg, "prompt_freshness_seconds", None),
            )
            if _camera_scene_bid_on:
                # AD-1031 ON: hand the rendered scene + change signals to the
                # agent for a salience-gated bid (do NOT prepend onto the
                # Captain turn). force-describe + note_dm_activity above STILL
                # ran (those are side effects, not prompt content).
                if _scene_block:
                    _lat = _wm.latest()
                    if "Camera not active" in _scene_block:
                        # AD-1060: a no-data sentinel (empty OR AD-1055-stale)
                        # surfaces PROMINENTLY — never as a "live camera"
                        # one-liner built from a stale description. An empty
                        # summary forces the agent's prominent branch.
                        _visual_scene_for_bid = _scene_block
                        _visual_novelty_for_bid = 0.0
                        _visual_summary_for_bid = ""
                    else:
                        from probos.cognitive.salience import (
                            suppress_visual_injection,
                            visual_reference_score,
                        )
                        _raw_novelty = (
                            _lat.novelty_score if _lat is not None else 0.0
                        )
                        _att = getattr(
                            getattr(getattr(runtime, "config", None), "memory", None),
                            "attention", None,
                        )
                        # AD-1060: adaptive injection frequency — fade the feed to
                        # background once the decayed novelty settles low (unless
                        # the Captain referenced vision, it's a visual task, or the
                        # latest frame materially changed). Default threshold 0.0
                        # ⇒ never suppress ⇒ byte-identical to AD-1031.
                        _visual_referenced = visual_reference_score(req.message) > 0.0
                        # BF-1028 S2: read only when this message names nothing visual itself.
                        _visual_follow_through = not _visual_referenced and _visual_ask_still_counts(
                            _thread_store, thread, _captain_row
                        )
                        _suppress = suppress_visual_injection(
                            referenced=_visual_referenced or _visual_follow_through,
                            is_visual_task=vision_messages is not None,
                            raw_novelty=_raw_novelty,
                            decayed_novelty=_wm.decayed_novelty(
                                alpha=float(
                                    getattr(_att, "camera_novelty_ema_alpha", 0.3) or 0.3
                                ),
                                freshness_s=getattr(
                                    _perception_cfg, "prompt_freshness_seconds", None,
                                ),
                            ),
                            novelty_minimum=float(
                                getattr(_att, "camera_novelty_minimum", 0.3) or 0.0
                            ),
                            suppress_threshold=float(
                                getattr(_att, "camera_recessive_suppress_threshold", 0.0) or 0.0
                            ),
                        )
                        if not _suppress:
                            _visual_scene_for_bid = _scene_block
                            _visual_novelty_for_bid = _raw_novelty
                            _visual_summary_for_bid = (
                                _lat.description if _lat is not None else ""
                            )
            elif _scene_block:
                # AD-1031 OFF (default): byte-identical AD-733a prepend.
                message_text = f"{_scene_block}\n\n{message_text}"
    except Exception:
        logger.debug(
            "AD-733a: scene-context injection failed for %s",
            agent_id, exc_info=True,
        )
    # AD-1378 S0: a system-originated trigger (the call-open greeting) is not a Captain utterance.
    _captain_utterance = req.system_trigger is not True
    _params: dict[str, object] = {
        "text": message_text,
        # BF-632: the RAW Captain message, BEFORE the HXI router prepends the
        # visual-context block (AD-733a), project preamble (AD-793), and
        # targeted-recall block (AD-725) onto ``text``. The per-message episodic
        # recall query must be what the Captain actually SAID, not the visual
        # scene description that now leads ``text`` — otherwise ``text[:200]``
        # makes recall search for the room instead of the Captain's words.
        "captain_message": req.message,
        "from": "hxi_profile",
        "session": bool(req.history),
        "session_history": req.history[-10:] if req.history else [],
    }
    # AD-1457 (#2325): what this cut left out, for the receipt of the turn. What the browser did not send is not known.
    from probos.cognitive.perception_receipts import history_note

    _params.update(history_note(
        runtime, shown=min(10, len(req.history)), left_out=max(0, len(req.history) - 10),
    ))
    # AD-730: thread vision messages through to the agent's LLM-call site.
    # When present, the agent routes to attachments.vision_tier with
    # LLMRequest(messages=vision_messages); otherwise the standard text path.
    if vision_messages is not None:
        _params["vision_messages"] = vision_messages
        _params["has_image_attachment"] = True
    # AD-1031: when the camera-scene-bid is ON, pass the rendered scene + change
    # signals through params for the agent's salience-gated bid (the router did
    # NOT prepend them onto ``text``). OFF (default) ⇒ _visual_scene_for_bid is
    # None ⇒ nothing added ⇒ byte-identical. ``captain_message`` stays RAW so
    # the per-message recall query is unaffected (BF-632).
    if _visual_scene_for_bid is not None:
        _params["_visual_scene"] = _visual_scene_for_bid
        _params["_visual_novelty"] = _visual_novelty_for_bid
        _params["_visual_summary"] = _visual_summary_for_bid
        if _visual_follow_through:
            _params[VISUAL_FOLLOW_THROUGH_PARAM] = True  # BF-1028 S2: the agent scores this message alone
    _owned_steps_capture_feedback: str | None = None
    try:
        _owned_steps_turn = await _capture_owned_steps_turn(
            runtime,
            agent_id=agent_id,
            thread=thread,
            message=req.message,
        )
    except owned_steps.OwnedStepsError as exc:
        _owned_steps_turn = None
        _owned_steps_capture_feedback = owned_steps.render_owned_steps_feedback(
            exc
        )
    if _owned_steps_turn is not None:
        _owned_steps_turns.append(_owned_steps_turn)
        _params["owned_steps_view"] = _owned_steps_turn[2].model_dump(
            mode="json"
        )
    intent = IntentMessage(
        intent="direct_message",
        params=_params,
        target_agent_id=agent_id,
        ttl_seconds=60.0,  # AD-636: Extended TTL for Captain DMs
        thread_id=thread.id if thread is not None else None,  # AD-791a
    )

    # AD-722 BF (2026-05-10): refresh self-avatar snapshot before the agent
    # perceives the DM, so the INTEROCEPTION sensorium block has fresh data
    # when prompt assembly runs. Tier-2 log-and-degrade — telemetry must
    # never block a reply. No-op when avatar_telemetry.enabled is False
    # (build_telemetry_snapshot itself short-circuits gracefully).
    #
    # AD-722f: bracket the DM with HIGH-tier sampling.
    #
    # BF-813: the bracket is owned end to end by ``agent_chat``'s ``finally``
    # (see ``_DmSamplingGuard``). It used to be closed by step 8 of the reply
    # pipeline, one module away and near the end of a 22-step chain, so four
    # separate ways of not reaching that step each leaked the refcount silently.
    _dm_guard.enter()
    _sampling_state = getattr(runtime, 'avatar_sampling_state', None)
    _avatar_event_bus = getattr(runtime, 'avatar_event_bus', None)
    if hasattr(agent, 'observe_self_avatar'):
        try:
            await agent.observe_self_avatar()
        except Exception:
            logger.debug(
                "AD-722: self-avatar snapshot refresh failed for %s; "
                "INTEROCEPTION block will use stale or empty data",
                agent_id,
                exc_info=True,
            )

    # AD-1156: plan mode holds the reply to its conversation. The mode is read
    # here, before the agent runs, and again when the reply pipeline first reaches
    # a step that could act outside it, so a turn plan mode touched at any point
    # stays held. ``None`` -- nothing read, the pipeline unchanged -- unless agent
    # modes and the dm_agentic loop are both on and a thread store exists; a
    # thread the route could not resolve holds the reply. A-9: both reads name the
    # agent this route admitted, so a thread that changes hands after the admission
    # above -- there are awaits between -- gives this turn no other agent's mode.
    _plan_mode_gate = open_plan_mode_reply_gate(runtime, _thread_store, thread, agent_id=agent_id)
    # A-3: a turn dispatched in plan mode stays in plan mode for every agent pass
    # it causes -- the sanity-gate retry, a replay of a held turn -- whatever the
    # thread says by then. ``_params`` is the one dict the intent, the reply
    # context and a held turn all carry.
    if _plan_mode_gate is not None and _plan_mode_gate.planned_at_dispatch:
        _params[AGENT_MODE_FLOOR_PARAM] = AGENT_MODE_PLAN
    # AD-1378 S0: the held turn carries whether it was a Captain utterance, so its replay marks the same way.
    if _captain_utterance:
        _params[CAPTAIN_UTTERANCE_PARAM] = True
    # AD-1436 (#2262): the reply is spoken when the thread read above is in a live
    # call, the greeting included.
    mark_live_call(_params, thread)

    # AD-1230: a thread whose earlier turn is still held takes no new work. The
    # check is here rather than after the send so a blocked thread does not
    # spend an LLM call on an endpoint that is already in cooldown.
    _held_notice = _decline_while_holding(runtime, thread=thread)
    # BF-790: opt in to the raise. The default denial shape is ``None``, which
    # this route renders as "(no reply -- agent did not respond to intent)" with
    # HTTP 200 -- telling the Captain the agent had nothing to say when the truth
    # is the request was refused. DP 13(c): a refusal must not wear an outage
    # costume. The app-wide handler renders 403; the only ``except Exception``
    # below this point wraps the thread append, so the denial reaches it.
    _t_send0 = time.perf_counter()  # BF-932: log-only
    # BF-977: the line is written whether the send returns or raises. ``sent`` is yes, no (a held thread: nothing
    # sent) or raised (a denial or any other exception, which propagates unchanged).
    _sent = "raised"
    try:
        if _held_notice:
            result = None
        else:
            with captain_conversation(agent_id if _captain_utterance else None):
                result = await runtime.intent_bus.send(
                    intent, raise_on_denial=True,
                )
        _sent = "no" if _held_notice else "yes"
    finally:
        _t_send1 = time.perf_counter()
        # BF-932: one line per Captain DM: where its time went before the agent's turn and during it (milliseconds,
        # monotonic clock). ``intent`` is the id the agent's own ``BF-932: dm turn`` line carries.
        emit_line(
            logger,
            "BF-932: dm route intent=%s agent=%s thread_ms=%.0f prep_ms=%.0f hook=%s hook_ms=%.0f dispatch_ms=%.0f "
            "send_ms=%.0f total_ms=%.0f sent=%s",
            intent.id[:8], agent_id[:12], ms_between(_t_entry, _t_thread), ms_between(_t_thread, _t_vision), _hook,
            ms_between(_t_hook0, _t_hook1), ms_between(_t_vision, _t_send0) - ms_between(_t_hook0, _t_hook1),
            ms_between(_t_send0, _t_send1), ms_between(_t_entry, _t_send1), _sent,
        )

    callsign = ""
    if hasattr(runtime, 'callsign_registry'):
        callsign = runtime.callsign_registry.get_callsign(agent.agent_type)

    if _captain_spoke_since(_thread_store, thread, _said_before):  # BF-1023: before the hold and the reply steps
        return _unheard_greeting(agent_id, callsign, thread)

    response_text = ""
    if _held_notice:
        response_text = _held_notice
    elif result and result.result:
        response_text = str(result.result)
    elif result and result.error:
        response_text = f"(error: {result.error})"
    elif result is None:
        # BF-289: intent bus returned no result envelope — handler timed out or
        # the agent has no subscriber for ``direct_message``. Distinct from the
        # empty-content path so the Captain can tell "DM never reached the
        # agent" from "agent's LLM tier returned empty content."
        response_text = "(no reply — agent did not respond to intent)"
        logger.warning(
            "BF-289: agent=%s direct_message returned no IntentResult — "
            "either no subscriber registered or handler timed out",
            agent_id,
        )
    else:
        # BF-289: result envelope present but ``result.result`` is empty AND
        # ``result.error`` is empty. Almost always: the agent's LLM tier
        # endpoint (Copilot proxy, local Ollama, etc.) returned an empty
        # completion. Surface that explicitly so the Captain knows to check
        # upstream rather than chasing an in-runtime bug.
        #
        # AD-1230: when the runtime can diagnose the degrade, hold the turn and
        # answer it once the model recovers instead of spending it.
        response_text = _hold_degraded_turn(
            runtime, agent_id=agent_id, thread=thread, params=_params
        ) or _llm_degrade_message(runtime)

    # BF-622: strip any echoed visual-context scaffolding from the 1:1 reply
    # (same risk as the group path — a degraded LLM proxy can echo its input,
    # which AD-733a prepends the scene block to). Guarded on the marker so a
    # normal reply is untouched; an emptied reply degrades to a non-reply note.
    if "Current Visual Context" in response_text:
        from probos.perception.working_memory import strip_visual_context_block
        response_text = strip_visual_context_block(response_text) or (
            _llm_degrade_message(runtime)
        )
        logger.warning(
            "BF-289: agent=%s direct_message returned empty content "
            "(no error, no result) — likely LLM endpoint issue at the "
            "agent's configured tier (Copilot proxy at 127.0.0.1:8080 by default)",
            agent_id,
        )

    # AD-726: post-LLM cleanup pipeline (AD-724/AD-572/AD-430b/AD-573/AD-722a/
    # AD-722f/AD-722b/AD-738e-1 cascade extracted into DmReplyPipeline). Each
    # step preserves its prior Tier-2 boundary; the top-level run() guard is
    # belt-and-braces. Behavior is byte-identical to pre-AD-726 inline form.
    # ``sanity_gate`` is resolved here (NOT inside the pipeline) so that step_1
    # AND step_2/step_3 (which also call extract_challenge / extract_move) all
    # see the same instance via ``self.ctx.sanity_gate``.
    sanity_gate = getattr(runtime, "dm_sanity_gate", None)
    from probos.cognitive.dm import DmReplyContext, DmReplyPipeline
    from probos.cycle_trace import issue_entry_id, result_cycle_id  # AD-1360 (#1828)
    from probos.dm_reply import DmReply, ToolInvocations, require_rendered  # AD-1248
    _owned_steps_view = None
    _owned_steps_views: dict[
        str,
        tuple[
            owned_steps.OwnedStepsView,
            owned_steps.OwnedStepsViewReference,
        ],
    ] = {}
    if _owned_steps_turn is not None:
        _owned_steps_view = await _owned_steps_turn[0].resolve_owned_steps_view(
            _owned_steps_turn[2],
            _owned_steps_turn[1],
        )
        _owned_steps_views[_owned_steps_view.view_id] = (
            _owned_steps_view,
            _owned_steps_turn[2],
        )
        metadata = getattr(result, "metadata", None)
        descriptors = (
            metadata.get("owned_steps_view_references", ())
            if type(metadata) is dict
            else ()
        )
        if type(descriptors) is list:
            for descriptor in descriptors[:8]:
                reference = owned_steps.OwnedStepsViewReference.model_validate(
                    descriptor
                )
                view = await _owned_steps_turn[0].resolve_owned_steps_view(
                    reference,
                    _owned_steps_turn[1],
                )
                _owned_steps_views[view.view_id] = (view, reference)
    pipeline = DmReplyPipeline(DmReplyContext(
        runtime=runtime,
        agent=agent,
        agent_id=agent_id,
        callsign=callsign,
        req_message=req.message,
        # AD-1248: reconstruct the value from the result rather than taking the
        # bare string, so the run's tool failures survive the 34 body rewrites
        # the pipeline performs and reach both sinks on this route.
        reply=DmReply.from_intent_result(result).with_body(response_text),
        has_image_attachment=has_image_attachment,
        per_attachment=per_attachment,
        sanity_gate=sanity_gate,
        params=_params,
        message_text=message_text,
        sampling_state=_sampling_state,
        avatar_event_bus=_avatar_event_bus,
        chat_thread_id=thread.id if thread is not None else "",  # AD-791a
        # AD-1295 (#1087): the tool loop's own record of which tools ran and
        # which succeeded. The pipeline has no other access to it -- the loop
        # sits upstream of the agent boundary and its record reaches here only
        # on ``IntentResult.metadata``. ``None`` on a held turn, a non-agentic
        # turn, or a turn that returned no result, all of which are "the loop
        # did not run" and must not be confused with "it ran and wrote nothing".
        tool_invocations=ToolInvocations.from_intent_result(result),
        owned_steps_view=_owned_steps_view,
        owned_steps_reference=(
            _owned_steps_turn[2] if _owned_steps_turn is not None else None
        ),
        owned_steps_actual_context=(
            _owned_steps_turn[1] if _owned_steps_turn is not None else None
        ),
        owned_steps_owner=(
            _owned_steps_turn[0] if _owned_steps_turn is not None else None
        ),
        owned_steps_views=_owned_steps_views,
        owned_steps_feedback=_owned_steps_capture_feedback,
        plan_mode_gate=_plan_mode_gate,  # AD-1156
        # AD-1360 (#1828): the agent cycle this reply came from; S2b: the route's own id when no cycle's id came back
        # (a held turn, no reply, or a non-cognitive result).
        cycle_id=result_cycle_id(result) or issue_entry_id(getattr(runtime, "cycle_registry", None), kind="hxi_dm"),
    ))
    await pipeline.run()
    response = pipeline.build_response()
    if _captain_spoke_since(_thread_store, thread, _said_before):  # BF-1023: again, the reply steps can wait
        return _unheard_greeting(agent_id, callsign, thread)
    # AD-791a: append the agent's reply to the thread message log and
    # surface the thread_id on the response dict. Both steps are
    # log-and-degrade so an outage in the thread store cannot block a
    # successful DM round-trip.
    if thread is not None:
        # AD-1248 sink 1 / DD-12 layer 2. Deliberately OUTSIDE the
        # log-and-degrade catch below: that catch exists for a thread-store
        # OUTAGE, and swallowing an egress-contract violation there is what made
        # the first version of this bug invisible -- the append raised, the
        # except logged, and the Captain's transcript silently lost the reply
        # while the HTTP call still returned 200. A marker that eroded on the
        # way here is a programming error and must be loud.
        _rendered = require_rendered(
            response.get("response", ""), sink="chat_thread_append",
        )
        try:
            # AD-1203: bind the claim to the calls behind it. The agentic run
            # already persists a crew_trace blob; without the ref here there was
            # no way, from outside the process, to resolve what the agent said
            # to what it did. Absent on a non-agentic turn, so the metadata is
            # byte-identical for those.
            _reply_meta = _build_reply_metadata(intent.id, result, response)
            # The store validates with ``type(body) is not str``, which a
            # subclass fails, so flatten AFTER verifying. The token is an
            # admission credential for this boundary, not a value that travels
            # into storage.
            _thread_store.append_message(
                thread.id,
                author_id=agent_id,
                role="agent",
                body=str(_rendered),
                metadata=_reply_meta,
            )
        except Exception:
            logger.warning(
                "AD-791a: append agent reply failed for thread=%s agent=%s",
                thread.id, agent_id, exc_info=True,
            )
        response["thread_id"] = thread.id
        # AD-794: surface the current thread title on the response so
        # the UI can update its chatThreads map without an extra
        # /api/threads/{id} round-trip. Cheap — already in memory.
        response["title"] = thread.title
    return response


@router.get("/{agent_id}/chat/history")
async def agent_chat_history(agent_id: str, runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Recall past 1:1 interactions with this agent for session seeding."""
    memories: list[dict[str, str]] = []
    if hasattr(runtime, 'episodic_memory') and runtime.episodic_memory:
        try:
            from probos.cognitive.episodic import resolve_sovereign_id
            agent = runtime.registry.get(agent_id)
            sovereign_id = resolve_sovereign_id(agent) if agent else agent_id
            episodes = await runtime.episodic_memory.recall_for_agent(
                sovereign_id, "1:1 conversation with Captain", k=3
            )
            if not episodes and hasattr(runtime.episodic_memory, 'recent_for_agent'):
                episodes = await runtime.episodic_memory.recent_for_agent(
                    sovereign_id, k=3
                )
            for ep in episodes:
                memories.append({
                    "role": "system",
                    "text": f"[Previous conversation] {ep.user_input}",
                })
        except Exception:
            logger.debug("Failed to load HXI conversation history", exc_info=True)
    return {"memories": memories}


@router.get("/{agent_id}/journal")
async def agent_journal(
    agent_id: str, limit: int = 20,
    since: float | None = None, until: float | None = None,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-431: Agent reasoning chain from Cognitive Journal."""
    if not runtime.cognitive_journal:
        return {"entries": []}
    entries = await runtime.cognitive_journal.get_reasoning_chain(
        agent_id, limit=min(limit, 100), since=since, until=until,
    )
    return {"agent_id": agent_id, "entries": entries}


@router.get("/{agent_id}/trust-history", response_model=TrustHistoryResponse)
async def agent_trust_history(
    agent_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    before: int | None = Query(default=None, ge=1, le=MAX_HISTORY_SEQ),
    runtime: Any = Depends(get_runtime),
    _: None = Depends(require_crew_scope),
) -> TrustHistoryResponse:
    """AD-1439 (#2344): the changes of an agent's trust, newest first; ``before`` is the ``seq`` to page from.

    An agent that is gone still has its history, so an unknown id is an empty list and no error.
    """
    network = getattr(runtime, "trust_network", None)
    if network is None:
        raise HTTPException(status_code=503, detail="trust_network_unavailable")
    rows = await network.read_history(agent_id, limit=limit, before=before)
    clock = runtime.vessel_clock
    changes = [TrustChange.model_validate(row, from_attributes=True) for row in rows]
    if clock is not None and clock.ready:  # BF-1180: without its ledger the clock would give the wall time back
        changes = [change.model_copy(update={"active_at": clock.to_active(change.at)}) for change in changes]
    return TrustHistoryResponse(agent_id=agent_id, rules=TRUST_RULES, changes=changes)


@router.get("/{agent_id}/working-memory")
async def agent_working_memory(
    agent_id: str, runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-645: Return agent's working memory state including composition briefs."""
    agent = runtime.registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

    wm = getattr(agent, '_working_memory', None)
    if wm is None:
        return {"agent_id": agent_id, "working_memory": None}

    return {"agent_id": agent_id, "working_memory": wm.to_dict()}
