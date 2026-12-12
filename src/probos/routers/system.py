"""ProbOS API — System routes (AD-436, AD-471, AD-485, AD-488)."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from pathlib import Path
from typing import Any, Callable, NoReturn

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from probos.api_models import ShutdownRequest
from probos.config import SystemConfig
from probos.crew_session_live import LoadedCrewSessionProjection, load_crew_session_projection
from probos.crew_session_projection import CrewSessionProjectionError
from probos.events import OSActivityEvent
from probos.federation.mcp_server import is_json_media_type, parse_jsonrpc_request, read_bounded_body
from probos.mesh.intent import IntentAuthorizationDenied
from probos.notification_context import NotificationContextError, NotificationContextResolver
from probos.proactive import build_proactive_status_snapshot
from probos.routers.auth import require_crew_scope
from probos.routers.deps import get_runtime, get_task_tracker
from probos.routers.readiness import Feature, integration_availability
from probos.startup.shutdown import shutdown_has_started
from probos.types import IntentMessage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["system"])

# BF-1047 (#2106): the wait between the shutdown request's HTTP answer and the start of its stop, so
# that the answer reaches the caller first. Read at each request, so a test can set it to 0.
SHUTDOWN_START_DELAY_S: float = 1.0

# BF-1047 (#2106): how the shutdown route ends the process once runtime.stop() has returned. Read at the
# call, so a test replaces it instead of os._exit.
_exit_process: Callable[[int], NoReturn] = os._exit


@router.get("/health")
async def health(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Liveness and legacy agent telemetry, not an integration readiness gate.

    liveness means this handler answered. health_scope describes the unchanged
    mean confidence calculation; zero population is explicitly unmeasured.
    """
    status = runtime.status()
    population_count = runtime.registry.count
    return {
        "status": "ok",
        "crew_agents": status.get("crew_agents", 0),
        "agents": status.get("total_agents", 0),
        "health": round(
            sum(
                a.confidence
                for a in runtime.registry.all()
            ) / max(1, population_count),
            2,
        ),
        "liveness": True,
        "liveness_scope": "http_handler_response",
        "health_scope": {
            "metric": "mean_confidence",
            "population": "registered_agents",
            "population_count": population_count,
            "empty_population": population_count == 0,
            "integrations_assessed": False,
        },
    }


@router.get("/status")
async def status(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    return runtime.status()


@router.get("/proactive/status")
async def proactive_status(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-752: Captain-facing proactive automation status."""
    snapshot = build_proactive_status_snapshot(runtime)
    return {
        "next_inbox_scan": snapshot.next_inbox_scan,
        "next_calendar_scan": snapshot.next_calendar_scan,
        "work_hours_active": snapshot.work_hours_active,
        "quiet_hours_active": snapshot.quiet_hours_active,
        "last_scan_count": snapshot.last_scan_count,
    }


@router.get("/extensions")
async def extensions(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-697: read-only snapshot of overlay extensions registered with the runtime.

    HXI / external clients use this to gate UI affordances ("show
    upgrade prompt", "render Admin tab") without needing to import any
    commercial symbol.
    """
    from probos.extensions.overlay import registered_hook_names, registered_pre_intent_auth_hook_names
    return {
        "commercial_loaded": runtime.commercial_overlay_loaded,
        "providers": list(runtime.loaded_extension_providers),
        "hooks": list(registered_hook_names()),
        "pre_intent_auth_hooks": list(registered_pre_intent_auth_hook_names()),
    }


class SystemExtensionsResponse(BaseModel):
    """BF-321 (#790): response model for ``/api/system/extensions`` stub."""

    extensions: list[dict[str, Any]] = Field(default_factory=list)


@router.get("/system/extensions", response_model=SystemExtensionsResponse)
async def list_system_extensions() -> SystemExtensionsResponse:
    """BF-321 (#790): stub for the UI's extensions poller.

    Empty list until extension infrastructure lands (see roadmap #788
    absorption + future mcp-dynamic-registration AD). Exists solely to
    silence the 30s-interval ``/api/system/extensions`` 404 spam from
    ``CommercialOverlayBadge``.
    """
    return SystemExtensionsResponse(extensions=[])


@router.get("/causal-templates")
async def causal_templates(
    runtime: Any = Depends(get_runtime),
    agent_id: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """AD-660b: read-only access to recent causal-reasoning templates.

    Returns templates most-recent-first. Optional ``agent_id`` filter
    scopes to a single agent; otherwise ship-wide. Returns empty list
    when the journal is unavailable or causal reasoning is disabled.
    """
    journal = getattr(runtime, "cognitive_journal", None)
    if journal is None:
        return {"templates": [], "count": 0}
    try:
        rows = await journal.get_recent_causal_templates(
            limit=max(1, min(int(limit), 200)),
            agent_id=agent_id,
        )
    except Exception:
        logger.warning("AD-660b: causal-templates query failed", exc_info=True)
        return {"templates": [], "count": 0}
    return {"templates": list(rows or []), "count": len(rows or [])}


# AD-473d: Web Push subscription registry (lazy module-level singleton)
_PUSH_REGISTRY: Any = None


def _get_push_registry() -> Any:
    global _PUSH_REGISTRY
    if _PUSH_REGISTRY is None:
        from probos.web_push import PushSubscriptionRegistry
        _PUSH_REGISTRY = PushSubscriptionRegistry()
    return _PUSH_REGISTRY


@router.post("/push/subscribe")
async def push_subscribe(payload: dict[str, Any]) -> dict[str, Any]:
    """AD-473d: register a Web Push subscription.

    Expects W3C-shaped body: ``{endpoint, keys: {p256dh, auth}, subscriber_id?}``.
    Returns the registered subscription as a structured echo.
    """
    endpoint = (payload or {}).get("endpoint", "")
    keys = (payload or {}).get("keys", {}) or {}
    subscriber_id = (payload or {}).get("subscriber_id", "") or ""
    if not endpoint:
        return JSONResponse({"error": "endpoint required"}, status_code=400)
    registry = _get_push_registry()
    try:
        sub = registry.register(endpoint=endpoint, keys=keys, subscriber_id=subscriber_id)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"endpoint": sub.endpoint, "subscriber_id": sub.subscriber_id, "created_at": sub.created_at}


@router.post("/push/unsubscribe")
async def push_unsubscribe(payload: dict[str, Any]) -> dict[str, Any]:
    endpoint = (payload or {}).get("endpoint", "")
    if not endpoint:
        return JSONResponse({"error": "endpoint required"}, status_code=400)
    registry = _get_push_registry()
    removed = registry.unregister(endpoint)
    return {"removed": removed}


@router.get("/push/subscriptions")
async def push_list_subscriptions() -> dict[str, Any]:
    """AD-473d: count of active push subscriptions (no PII returned)."""
    registry = _get_push_registry()
    return {"count": registry.count()}


@router.get("/telemetry")
async def get_telemetry(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Return current telemetry report (AD-461)."""
    telemetry = getattr(runtime, "_telemetry_service", None)
    if not telemetry:
        return {"status": "disabled", "operations": {}}
    return telemetry.get_report()


@router.get("/disclosure-clearances")
async def get_disclosure_clearances(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Return disclosure clearance configuration (AD-679)."""
    disclosure_router = getattr(runtime, "_disclosure_router", None)
    if not disclosure_router:
        return {"status": "disabled"}
    return {
        "status": "active",
        "department_clearances": disclosure_router.get_clearance_map(),
    }


@router.get("/decision-queue")
async def get_decision_queue(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Return decision queue status (AD-445)."""
    queue = getattr(runtime, "_decision_queue", None)
    if not queue:
        return {"status": "disabled"}
    return {
        **queue.get_summary(),
        "decisions": [d.to_dict() for d in queue.get_all()],
    }


@router.post("/decision-queue/pause")
async def pause_decision_queue(
    body: dict[str, Any],
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """Pause the decision queue (AD-445)."""
    queue = getattr(runtime, "_decision_queue", None)
    if not queue:
        return {"status": "disabled"}
    reason = body.get("reason", "")
    queue.pause(reason)
    return {"status": "paused", "reason": reason}


@router.post("/decision-queue/resume")
async def resume_decision_queue(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Resume the decision queue (AD-445)."""
    queue = getattr(runtime, "_decision_queue", None)
    if not queue:
        return {"status": "disabled"}
    queue.resume()
    return {"status": "resumed"}


@router.get("/task-router")
async def get_task_router(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Return task routing configuration (AD-438)."""
    task_router = getattr(runtime, "_task_router", None)
    if not task_router:
        return {"status": "disabled", "mappings": {}}
    return {
        "status": "active",
        "mappings": task_router.list_mappings(),
    }


@router.get("/intent-metrics")
async def get_intent_metrics(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Return IntentBus metrics (AD-470)."""
    intent_bus = getattr(runtime, "intent_bus", None)
    if not intent_bus:
        return {"status": "disabled"}
    return {
        "metrics": intent_bus.get_metrics(),
        "subscribers": intent_bus.get_subscriber_map(),
        "subscriber_count": intent_bus.subscriber_count,
    }


@router.get("/system/services")
async def system_services(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Legacy services plus six request-local integration observations.

    services entries retain their legacy names/statuses. integrations entries
    carry id, state, scope, code, controlled message and retryable. Presence
    means initialized, never verified I/O. NATS ready is connection-only and
    ignores historical startup warnings; no active probes are performed.
    """
    services = []
    checks = [
        ("Ward Room", runtime.ward_room),
        ("Episodic Memory", runtime.episodic_memory),
        ("Trust Network", runtime.trust_network),
        ("Knowledge Store", getattr(runtime, '_knowledge_store', None)),
        ("Cognitive Journal", getattr(runtime, 'cognitive_journal', None)),
        ("Codebase Index", getattr(runtime, 'codebase_index', None)),
        ("Skill Framework", getattr(runtime, 'skill_registry', None)),
        ("Skill Service", getattr(runtime, 'skill_service', None)),
        ("ACM", getattr(runtime, 'acm', None)),
        ("Hebbian Router", getattr(runtime, 'hebbian_router', None)),
        ("Intent Bus", getattr(runtime, 'intent_bus', None)),
    ]
    for name, svc in checks:
        if svc is None:
            svc_status = "offline"
        else:
            svc_status = "online"
        services.append({"name": name, "status": svc_status})

    # BF-069: LLM proxy health
    llm_client = getattr(runtime, 'llm_client', None)
    if llm_client and hasattr(llm_client, 'get_health_status'):
        health = llm_client.get_health_status()
        overall = health.get("overall", "unknown")
        if overall == "operational":
            llm_status = "online"
        elif overall == "degraded":
            llm_status = "degraded"
        else:
            # BF-108: "mock" and "offline" both map to offline
            llm_status = "offline"
        services.append({"name": "LLM Proxy", "status": llm_status})
    else:
        services.append({"name": "LLM Proxy", "status": "offline"})

    config = getattr(runtime, "config", None)
    integration_dependencies: list[tuple[Feature, str]] = [
        ("records", "records_store"),
        ("knowledge_browser", "knowledge_browser"),
        ("skill_requests", "skill_request_store"),
        ("ontology_graph", "ontology"),
        ("spatial_explorer", "spatial_layout"),
    ]
    integrations = [
        integration_availability(
            config, feature, initialized=getattr(runtime, attribute, None) is not None,
        )
        for feature, attribute in integration_dependencies
    ]
    bus = getattr(runtime, "nats_bus", None)
    connected = None
    if bus is not None and isinstance(config, SystemConfig) and config.nats.enabled is True:
        try:
            observation = bus.connected
            if type(observation) is bool:
                connected = observation
        except Exception:
            logger.warning("NATS connection observation failed; connection state unknown; reporting unavailable")
    integrations.append(integration_availability(
        config, "nats", initialized=bus is not None, connected=connected,
    ))
    return {"services": services, "integrations": integrations}


@router.get("/system/llm-health")
async def llm_health(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """BF-069: Detailed LLM proxy health status per tier."""
    llm_client = getattr(runtime, 'llm_client', None)
    if llm_client and hasattr(llm_client, 'get_health_status'):
        return llm_client.get_health_status()
    return {"tiers": {}, "overall": "unknown"}


@router.get("/system/circuit-breakers")
async def system_circuit_breakers(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-488: Circuit breaker status for all tracked agents."""
    if not hasattr(runtime, 'proactive_loop') or not runtime.proactive_loop:
        return {"breakers": []}
    cb = runtime.proactive_loop.circuit_breaker
    statuses = cb.get_all_statuses()
    for s in statuses:
        agent = runtime.registry.get(s["agent_id"])
        if agent:
            s["callsign"] = getattr(agent, 'callsign', agent.agent_type)
    return {"breakers": statuses}


@router.post("/system/shutdown")
async def system_shutdown(
    req: ShutdownRequest,
    request: Request,
    runtime: Any = Depends(get_runtime),
    track_task: Callable = Depends(get_task_tracker),
) -> dict[str, Any]:
    """AD-436: Initiate system shutdown from HXI Bridge.

    BF (2026-05-12): Log loudly on both entry and just before os._exit so silent
    shutdowns no longer leave the operator guessing whether a kill came from
    inside (this endpoint) or outside (Stop-Process / taskkill).
    """
    client_host = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "unknown")
    reason = req.reason or "(no reason)"
    logger.warning(
        "/api/system/shutdown invoked: client=%s reason=%r user_agent=%r pid=%d",
        client_host, reason, user_agent, os.getpid(),
    )

    async def _do_shutdown() -> None:
        await asyncio.sleep(SHUTDOWN_START_DELAY_S)
        # BF-1047 (#2106): the process exit belongs to the path whose runtime.stop() entered shutdown()
        # first. A request that finds a stop already running (a second press of the Bridge button, or a
        # stop the console or server path began) calls neither runtime.stop() nor the exit: its stop()
        # would return at once through the BF-598 guard, and its exit would end the running stop before
        # the working-memory freeze. No await separates this check from runtime.stop(), and shutdown()
        # sets its flag before its first await, so one task passes it.
        if shutdown_has_started(runtime):
            logger.warning(
                "BF-1047: /api/system/shutdown found a stop already running: client=%s reason=%r "
                "pid=%d; this request neither stops the runtime nor ends the process, which the stop "
                "already running ends when runtime.stop() returns",
                client_host, reason, os.getpid(),
            )
            return
        try:
            await runtime.stop(reason=req.reason)
        except Exception:
            logger.exception("runtime.stop() raised during /system/shutdown")
        logger.warning(
            "/api/system/shutdown calling os._exit(0): client=%s reason=%r pid=%d",
            client_host, reason, os.getpid(),
        )
        # Flush stdlib logging so the warning above isn't lost across os._exit.
        for h in logging.getLogger().handlers:
            try:
                h.flush()
            except Exception:
                pass
        _exit_process(0)

    track_task(_do_shutdown(), name="system-shutdown")
    return {"status": "shutting_down", "reason": req.reason}


@router.get("/system/conn")
async def get_conn_status(runtime: Any = Depends(get_runtime)) -> Any:
    """Get current conn delegation status."""
    if not runtime.conn_manager:
        return JSONResponse({"active": False, "holder": None})
    return JSONResponse(runtime.conn_manager.get_status())


@router.get("/system/night-orders")
async def get_night_orders_status(runtime: Any = Depends(get_runtime)) -> Any:
    """Get current Night Orders status."""
    if not hasattr(runtime, '_night_orders_mgr') or not runtime._night_orders_mgr:
        return JSONResponse({"active": False})
    return JSONResponse(runtime._night_orders_mgr.get_status())


@router.get("/system/watch")
async def get_watch_status(runtime: Any = Depends(get_runtime)) -> Any:
    """Get watch bill status."""
    if not hasattr(runtime, 'watch_manager') or not runtime.watch_manager:
        return JSONResponse({"error": "Watch manager not initialized"}, status_code=404)
    return JSONResponse(runtime.watch_manager.get_watch_status())


@router.get("/system/communications/settings")
async def get_communications_settings(runtime: Any = Depends(get_runtime)):
    """Get current communications settings."""
    return {
        "dm_min_rank": runtime.config.communications.dm_min_rank,
        "recreation_min_rank": runtime.config.communications.recreation_min_rank,
    }


@router.patch("/system/communications/settings")
async def update_communications_settings(body: dict, runtime: Any = Depends(get_runtime)):
    """Update communications settings. Captain only."""
    valid_ranks = ["ensign", "lieutenant", "commander", "senior"]
    if "dm_min_rank" in body:
        rank_val = body["dm_min_rank"].lower()
        if rank_val not in valid_ranks:
            raise HTTPException(status_code=400, detail=f"Invalid rank. Must be one of: {valid_ranks}")
        runtime.config.communications.dm_min_rank = rank_val
    if "recreation_min_rank" in body:
        rank_val = body["recreation_min_rank"].lower()
        if rank_val not in valid_ranks:
            raise HTTPException(status_code=400, detail=f"Invalid rank. Must be one of: {valid_ranks}")
        runtime.config.communications.recreation_min_rank = rank_val
    return await get_communications_settings(runtime=runtime)


@router.get("/notifications/{notification_id}/context")
async def notification_context(
    notification_id: str,
    request: Request,
    runtime: Any = Depends(get_runtime),
) -> JSONResponse:
    """Resolve an exact durable delivery without acknowledging or executing it."""
    headers = {"Cache-Control": "no-store"}
    try:
        await require_crew_scope(
            request=request,
            authorization=request.headers.get("authorization"),
            runtime=runtime,
        )
    except HTTPException as exc:
        exc.headers = {**(exc.headers or {}), **headers}
        raise

    work = getattr(runtime, "work_item_store", None)
    service = getattr(runtime, "crew_session_service", None)

    async def load_current(parent_id: str) -> LoadedCrewSessionProjection | None:
        if await work.get_work_item(parent_id) is None:
            return None
        if await service.get_session(parent_id) is None:
            return None
        try:
            return await load_crew_session_projection(
                parent_id,
                crew_session_service=service,
                work_item_store=work,
            )
        except CrewSessionProjectionError:
            if await work.get_work_item(parent_id) is None:
                return None
            if await service.get_session(parent_id) is None:
                return None
            raise

    resolver = NotificationContextResolver(
        delivery_store=work,
        thread_store=getattr(runtime, "chat_thread_store", None),
        load_projection=load_current if work is not None and service is not None else None,
    )
    try:
        context = await resolver.resolve(notification_id)
    except NotificationContextError as exc:
        raise HTTPException(
            status_code=exc.status_code, detail=exc.detail, headers=headers,
        ) from exc
    return JSONResponse(context, headers=headers)


@router.post("/notifications/{notification_id}/ack")
async def ack_notification(notification_id: str, runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Acknowledge a single notification (AD-323)."""
    ok = runtime.notification_queue.acknowledge(notification_id)
    return {"acknowledged": ok}


@router.post("/notifications/ack-all")
async def ack_all_notifications(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Acknowledge all unread notifications (AD-323)."""
    count = runtime.notification_queue.acknowledge_all()
    return {"acknowledged": count}


@router.post("/notifications/{notification_id}/accept")
async def accept_notification(
    notification_id: str, runtime: Any = Depends(get_runtime)
) -> dict[str, Any]:
    """Accept an actionable notification: dispatch its suggested_action (AD-1053).

    Reads the PRE-AUTHORED ``suggested_action`` on the notification (the client
    cannot inject the intent — it only references an existing notification id),
    broadcasts it into the mesh, then acknowledges the notification. The dispatch
    still passes the AD-698 pre-intent-authorization seam + consensus gating (if
    the carried intent ``requires_consensus``). Honest-degrade: any missing piece
    returns ``{"dispatched": False, "reason": ...}`` with HTTP 200 — never a 500.
    """
    nq = getattr(runtime, "notification_queue", None)
    n = nq.get(notification_id) if nq is not None else None
    if n is None:
        return {"dispatched": False, "reason": "not_found"}
    action = n.suggested_action or {}
    intent_name = action.get("intent")
    if not intent_name:
        # Nothing to dispatch — treat Accept as an acknowledgement.
        if nq is not None:
            nq.acknowledge(notification_id)
        return {"dispatched": False, "reason": "no_action"}
    bus = getattr(runtime, "intent_bus", None)
    if bus is None:
        return {"dispatched": False, "reason": "no_bus"}
    msg = IntentMessage(
        intent=str(intent_name),
        params=dict(action.get("params") or {}),
        target_agent_id=action.get("target_agent_id"),
    )
    try:
        # broadcast() delegates to send() when target_agent_id is set (intent.py);
        # raise_on_denial propagates through that delegation.
        results = await bus.broadcast(msg, raise_on_denial=True)
    except IntentAuthorizationDenied as exc:
        # BF-771: a denial is NOT "no responders". Before this, authorization
        # returned an empty list, so this handler reported
        # {"dispatched": true, "responders": 0} and acknowledged the
        # notification -- the Captain watched a pending action recede although
        # nothing had run. Left unacknowledged so it stays actionable.
        logger.warning(
            "BF-771: dispatch of accepted notification %s (intent=%s) was "
            "DENIED by pre-intent authorization (%s); leaving it "
            "unacknowledged",
            notification_id, intent_name, exc.reason,
        )
        return {"dispatched": False, "reason": "denied"}
    except Exception:
        logger.warning(
            "AD-1053: dispatch of accepted notification %s (intent=%s) failed; "
            "leaving it unacknowledged for retry",
            notification_id, intent_name, exc_info=True,
        )
        return {"dispatched": False, "reason": "dispatch_error"}
    nq.acknowledge(notification_id)
    return {"dispatched": True, "intent": str(intent_name), "responders": len(results)}


class OSActivityIngest(BaseModel):
    """AD-1054: desktop OS-activity sensor payload -- active-window metadata only."""

    active_app: str = Field(min_length=1, max_length=256)
    window_title: str = Field(default="", max_length=1024)
    app_path: str | None = Field(default=None, max_length=2048)
    url: str | None = Field(default=None, max_length=2048)
    ts: float | None = None


@router.get("/os-activity")
async def os_activity_consent(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-1054: the desktop watcher's self-gate read.

    Returns ONLY ``{enabled, poll_interval_seconds}`` (no secrets) so the
    watcher can decide whether to start polling the active window WITHOUT
    crew-scope auth. The authoritative gate is the POST endpoint below.
    """
    cfg = getattr(runtime.config, "os_activity", None)
    if cfg is None:
        return {"enabled": False, "poll_interval_seconds": 5}
    return {
        "enabled": bool(cfg.enabled),
        "poll_interval_seconds": int(cfg.poll_interval_seconds),
    }


@router.post("/os-activity")
async def ingest_os_activity(
    body: OSActivityIngest, runtime: Any = Depends(get_runtime)
) -> dict[str, Any]:
    """AD-1054: consent-gated ingestion of a desktop foreground-window sample.

    OFF (default) -> no-op, NO event (byte-identical). ON -> emit ``OS_ACTIVITY``.
    Pure plumbing: the event is emitted in-process and NOT persisted/exported by
    this AD. Honest-degrade HTTP-200 -- never a 500.
    """
    cfg = getattr(runtime.config, "os_activity", None)
    if cfg is None or not cfg.enabled:
        # Default path: consent off -> the sensor signal is dropped, no event.
        return {"ingested": False, "reason": "disabled"}
    try:
        runtime.emit_event(
            OSActivityEvent(
                active_app=body.active_app,
                window_title=body.window_title,
                app_path=body.app_path or "",
                url=body.url or "",
                ts=body.ts if body.ts is not None else time.time(),
            )
        )
    except Exception:
        logger.warning(
            "AD-1054: emit OS_ACTIVITY failed; sample dropped", exc_info=True
        )
        return {"ingested": False, "reason": "emit_error"}
    return {"ingested": True}

@router.get("/emergence")
async def get_emergence_metrics(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-557: Return cached emergence metrics from last dream cycle."""
    engine = getattr(runtime, "emergence_metrics_engine", None)
    if not engine:
        return {"status": "not_available", "message": "Emergence metrics engine not wired"}
    snapshot = engine.latest_snapshot
    if not snapshot:
        return {"status": "no_data", "message": "No emergence metrics computed yet"}
    return {"status": "ok", **snapshot.to_dict()}


@router.get("/emergence/history")
async def get_emergence_history(
    limit: int = 20,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-557: Return emergence metrics time series."""
    engine = getattr(runtime, "emergence_metrics_engine", None)
    if not engine:
        return {"status": "not_available", "snapshots": []}
    snapshots = engine.snapshots
    return {
        "status": "ok",
        "count": len(snapshots),
        "snapshots": [s.to_dict() for s in snapshots[-limit:]],
    }


@router.get("/behavioral-metrics")
async def get_behavioral_metrics(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-569: Return cached behavioral metrics from last dream cycle."""
    engine = getattr(runtime, "_behavioral_metrics_engine", None)
    if not engine:
        return {"status": "not_available", "message": "Behavioral metrics engine not wired"}
    snapshot = engine.latest_snapshot
    if not snapshot:
        return {"status": "no_data", "message": "No behavioral metrics computed yet"}
    return {"status": "ok", **snapshot.to_dict()}


@router.get("/behavioral-metrics/history")
async def get_behavioral_metrics_history(
    limit: int = 20,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-569: Return behavioral metrics time series."""
    engine = getattr(runtime, "_behavioral_metrics_engine", None)
    if not engine:
        return {"status": "not_available", "snapshots": []}
    snapshots = engine.snapshots
    return {
        "status": "ok",
        "count": len(snapshots),
        "snapshots": [s.to_dict() for s in snapshots[-limit:]],
    }


@router.get("/oracle")
async def oracle_query(
    q: str,
    agent_id: str = "",
    k: int = 3,
    tiers: str = "",
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-462e: Cross-tier unified memory query."""
    oracle = getattr(runtime, "_oracle_service", None)
    if not oracle:
        return {"status": "not_available", "message": "Oracle service not wired"}
    tier_list = [t.strip() for t in tiers.split(",") if t.strip()] or None
    results = await oracle.query(q, agent_id=agent_id, k_per_tier=k, tiers=tier_list)
    return {
        "status": "ok",
        "count": len(results),
        "results": [
            {"source_tier": r.source_tier, "content": r.content[:500], "score": r.score,
             "provenance": r.provenance, "metadata": r.metadata}
            for r in results
        ],
    }


@router.get("/notebook-quality")
async def get_notebook_quality(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-555: Return cached notebook quality metrics from last dream cycle."""
    engine = getattr(runtime, "_notebook_quality_engine", None)
    if not engine:
        return {"status": "not_available", "message": "Notebook quality engine not initialized"}
    snapshot = engine.latest_snapshot
    if not snapshot:
        return {"status": "no_data", "message": "No quality metrics computed yet — next dream cycle will generate"}
    return {"status": "ok", **snapshot.to_dict()}


@router.get("/notebook-quality/history")
async def get_notebook_quality_history(
    limit: int = 20,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-555: Return notebook quality time series."""
    engine = getattr(runtime, "_notebook_quality_engine", None)
    if not engine:
        return {"status": "not_available", "snapshots": []}
    snaps = engine.snapshots
    limited = snaps[-limit:] if len(snaps) > limit else snaps
    return {
        "status": "ok",
        "count": len(limited),
        "snapshots": [s.to_dict() for s in limited],
    }


@router.get("/notebook-quality/agent/{callsign}")
async def get_agent_notebook_quality(
    callsign: str,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-555: Per-agent notebook quality from latest snapshot."""
    engine = getattr(runtime, "_notebook_quality_engine", None)
    if not engine or not engine.latest_snapshot:
        return {"status": "no_data"}
    for aq in engine.latest_snapshot.per_agent:
        if aq.callsign.lower() == callsign.lower():
            return {"status": "ok", **aq.to_dict()}
    return {"status": "not_found", "message": f"No quality data for {callsign}"}


# --- AD-580: Alert resolution feedback ---


@router.post("/alerts/dismiss")
async def dismiss_alert(
    body: dict[str, Any],
    runtime: Any = Depends(get_runtime),
) -> dict[str, str]:
    """AD-580: Dismiss an alert for a specified duration."""
    bas = getattr(runtime, "bridge_alerts", None)
    if not bas:
        raise HTTPException(404, "bridge_alerts not enabled")
    key = body.get("dedup_key", "")
    if not key:
        raise HTTPException(400, "dedup_key required")
    duration = body.get("duration_seconds")
    bas.dismiss_alert(key, duration)
    return {"status": "dismissed", "dedup_key": key}


@router.post("/alerts/resolve")
async def resolve_alert(
    body: dict[str, Any],
    runtime: Any = Depends(get_runtime),
) -> dict[str, str]:
    """AD-580: Mark an alert as resolved."""
    bas = getattr(runtime, "bridge_alerts", None)
    if not bas:
        raise HTTPException(404, "bridge_alerts not enabled")
    key = body.get("dedup_key", "")
    if not key:
        raise HTTPException(400, "dedup_key required")
    bas.resolve_alert(key)
    return {"status": "resolved", "dedup_key": key}


@router.post("/alerts/mute")
async def mute_alert(
    body: dict[str, Any],
    runtime: Any = Depends(get_runtime),
) -> dict[str, str]:
    """AD-580: Indefinitely mute an alert."""
    bas = getattr(runtime, "bridge_alerts", None)
    if not bas:
        raise HTTPException(404, "bridge_alerts not enabled")
    key = body.get("dedup_key", "")
    if not key:
        raise HTTPException(400, "dedup_key required")
    bas.mute_alert(key)
    return {"status": "muted", "dedup_key": key}


@router.post("/alerts/unmute")
async def unmute_alert(
    body: dict[str, Any],
    runtime: Any = Depends(get_runtime),
) -> dict[str, str]:
    """AD-580: Remove indefinite suppression for an alert."""
    bas = getattr(runtime, "bridge_alerts", None)
    if not bas:
        raise HTTPException(404, "bridge_alerts not enabled")
    key = body.get("dedup_key", "")
    if not key:
        raise HTTPException(400, "dedup_key required")
    bas.unmute_alert(key)
    return {"status": "unmuted", "dedup_key": key}


@router.get("/alerts/suppressed")
async def alerts_suppressed(
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-580: List all currently suppressed alerts."""
    bas = getattr(runtime, "bridge_alerts", None)
    if not bas:
        return {"status": "no_data", "suppressed": []}
    return {"status": "ok", "suppressed": bas.list_suppressed()}

# --- AD-597: MCP App Host endpoints ---


@router.post("/mcp/jsonrpc")
async def mcp_jsonrpc(request: Request, runtime: Any = Depends(get_runtime)):
    """AD-597a: forward MCP JSON-RPC payload to FederationMCPServer."""
    if getattr(runtime, "federation_mcp_server", None) is None:
        raise HTTPException(status_code=503, detail="MCP server not running")
    # BF-875: a text/plain post needs no CORS preflight, so any web page could send one.
    if not is_json_media_type(request.headers.get("content-type", "")):
        raise HTTPException(status_code=415, detail="Content-Type must be application/json")
    body = await read_bounded_body(request)
    if body is None:  # BF-875: Door B refuses an oversized body
        raise HTTPException(status_code=413, detail="Request body too large")
    payload, error = parse_jsonrpc_request(body)
    if error is not None:
        return JSONResponse(error, status_code=400)
    session_id = request.headers.get("mcp-session-id", "")
    # BF-875: no auth_header, so this HXI bridge reaches app tools and never an intent.
    response = await runtime.federation_mcp_server.handle_jsonrpc(
        payload, session_id=session_id
    )
    headers: dict[str, str] = {}
    assigned = response.pop("_assigned_session", None) if isinstance(response, dict) else None
    if assigned:
        headers["Mcp-Session-Id"] = assigned
    return JSONResponse(response, headers=headers)


@router.get("/mcp/resource")
async def mcp_resource(uri: str, runtime: Any = Depends(get_runtime)):
    """AD-597a: serve ui:// resource as HTTP for iframe embedding."""
    registry = getattr(runtime, "mcp_app_registry", None)
    if registry is None:
        raise HTTPException(status_code=503, detail="MCP App registry not running")
    result = await registry.read_resource(uri)
    if result is None:
        raise HTTPException(status_code=404, detail=f"resource not found: {uri}")
    contents = result.get("contents", []) if isinstance(result, dict) else []
    if not contents:
        raise HTTPException(status_code=404, detail="empty resource")
    body = contents[0].get("text", "") or ""
    mime = registry.get_resource_mime(uri) or "text/html"
    csp = registry.get_resource_csp(uri)
    headers = {"Content-Security-Policy": csp} if csp else {}
    return Response(content=body, media_type=mime, headers=headers)


# ── AD-721: 3D crew avatars ─────────────────────────────────────


@router.get("/system/avatars/{filename}")
async def get_avatar(filename: str, runtime: Any = Depends(get_runtime)) -> Any:
    """AD-721 D6: Serve a .vrm model from data/avatars/.

    Path-traversal defense: resolve the requested file under the configured
    avatars dir and reject anything outside it. Reject files larger than
    `avatars.max_vrm_size_bytes` (default 25 MB).

    BF #539: ``avatars_dir`` is rooted under ``_platform_data_dir()`` (matches
    BF-265 split-brain prevention) when relative, instead of process cwd. Absolute
    paths pass through unchanged. The default ``"data/avatars"`` resolves to
    ``<platform_data_dir>/avatars`` (since ``_platform_data_dir()`` already ends
    in ``/data``).
    """
    cfg = getattr(runtime, "config", None)
    if cfg is None or not getattr(cfg, "avatars", None) or not cfg.avatars.enabled:
        raise HTTPException(status_code=404, detail="avatars disabled")
    avatars_dir = _resolve_avatars_dir(cfg.avatars.avatars_dir)
    target = (avatars_dir / filename).resolve()
    try:
        target.relative_to(avatars_dir)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid path")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="avatar not found")
    if target.stat().st_size > cfg.avatars.max_vrm_size_bytes:
        raise HTTPException(status_code=413, detail="avatar exceeds size limit")
    return FileResponse(str(target), media_type="application/octet-stream")


def _resolve_avatars_dir(configured: str) -> Path:
    """BF #539: resolve avatars_dir consistently with the rest of ProbOS.

    Absolute path -> use as-is. Relative path -> root under the platform data
    dir (matching the BF-265 pattern other resources use). A leading ``data/``
    or ``data\\\\`` prefix in the configured value is stripped because
    ``_platform_data_dir()`` already terminates in ``/data``.
    """
    from probos.runtime import _platform_data_dir

    p = Path(configured)
    if p.is_absolute():
        return p.resolve()
    parts = p.parts
    if parts and parts[0].lower() == "data":
        # Strip the leading "data" segment to avoid <platform>/data/data/avatars
        parts = parts[1:]
    return (_platform_data_dir().joinpath(*parts) if parts else _platform_data_dir()).resolve()


@router.get("/config/avatars-enabled")
async def avatars_enabled(runtime: Any = Depends(get_runtime)) -> dict[str, bool]:
    """AD-721 D8: Surface the avatars feature-flag to the HXI."""
    cfg = getattr(runtime, "config", None)
    enabled = bool(cfg and getattr(cfg, "avatars", None) and cfg.avatars.enabled)
    return {"enabled": enabled}
