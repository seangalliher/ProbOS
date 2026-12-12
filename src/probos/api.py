"""ProbOS HTTP + WebSocket API server (AD-247, AD-254).

FastAPI application providing REST endpoints and a WebSocket event
stream for programmatic access to a running ProbOS runtime.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from pathlib import Path
from typing import Any

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from probos.mesh.intent import IntentAuthorizationDenied
from probos.routers.auth import verify_ws_token
from probos.visiting_officers import VisitorScopeRefused
from probos.ws_event_stream import WSEventStreamHub

# AD-516: Models moved to api_models.py — re-export for backwards compatibility
from probos.api_models import (  # noqa: F401
    ChatMessage, ChatRequest, ChatResponse,
    SelfModRequest, EnrichRequest,
    BuildRequest, BuildApproveRequest, BuildResolveRequest,
    BuildQueueApproveRequest, BuildQueueRejectRequest, BuildEnqueueRequest,
    DesignRequest, DesignApproveRequest,
    AgentChatRequest,
    CreateChannelRequest, CreateThreadRequest, UpdateThreadRequest,
    CreatePostRequest, EndorseRequest, ShutdownRequest, SubscribeRequest,
    SkillAssessmentRequest, SkillCommissionRequest,
    CreateAssignmentRequest, ModifyMembersRequest,
    ScheduledTaskRequest, UpdateAgentHintRequest,
)

logger = logging.getLogger(__name__)


# Commands that should NOT be available via the API
# AD-1341 S4: /stand-down gives every crew agent a model turn for minutes. The HXI chat and the channel adapters reach
# this function without the Captain's console, so it runs only at the console (probos serve --interactive).
# AD-1341 S5: /after-action is the Captain's order for up to three model turns and a crew report bound for canon.
_BLOCKED_COMMANDS = {'/quit', '/debug', '/stand-down', '/after-action'}

# Cache for failed build contexts — enables resolution endpoint (AD-345)
_pending_failures: dict[str, dict] = {}
_FAILURE_CACHE_TTL = 1800  # 30 minutes


def _clean_expired_failures() -> None:
    """Remove expired entries from the pending failures cache."""
    now = time.time()
    expired = [k for k, v in _pending_failures.items() if now - v.get("timestamp", 0) > _FAILURE_CACHE_TTL]
    for k in expired:
        del _pending_failures[k]


def _strip_rich_formatting(text: str) -> str:
    """Strip Rich panel/table box-drawing characters for clean text output."""
    text = re.sub(r'[─━│┃┌┐└┘├┤┬┴┼╭╮╰╯╋╸╹╺╻═║╔╗╚╝╠╣╦╩╬]', '', text)
    text = re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', text)
    text = re.sub(r'  +', '  ', text)
    lines = [line.strip() for line in text.split('\n')]
    cleaned: list[str] = []
    for line in lines:
        if line or (cleaned and cleaned[-1]):
            cleaned.append(line)
    return '\n'.join(cleaned).strip()


async def _handle_slash_command(text: str, runtime: Any) -> dict[str, Any]:
    """Handle slash commands via the API by delegating to the shell.

    Reuses the existing ProbOSShell command handlers so all 27 slash commands
    work identically in the HXI chat and the CLI terminal.
    """
    parts = text.split(None, 1)
    cmd = parts[0].lower()

    if cmd in _BLOCKED_COMMANDS:
        return {
            "response": f"{cmd} is only available in the CLI terminal, not the HXI chat.",
            "dag": None,
            "results": None,
        }

    from io import StringIO

    try:
        from rich.console import Console
        from probos.experience.shell import ProbOSShell

        output = StringIO()
        console = Console(file=output, force_terminal=False, no_color=True, width=120)
        shell = ProbOSShell(runtime=runtime, console=console)

        await shell.execute_command(text)

        response_text = _strip_rich_formatting(output.getvalue().strip())
        if not response_text:
            response_text = f"Command {text.split()[0]} executed."
    except Exception as e:
        logger.warning("Slash command failed: %s — %s", text, e)
        response_text = f"Command error: {e}"

    return {"response": response_text, "dag": None, "results": None}


# ------------------------------------------------------------------
# HXI bundle cache policy (BF-281, BF-1014)
# ------------------------------------------------------------------

#: The built HXI bundle that ``create_app`` serves at ``/`` when it exists.
HXI_DIST_DIR = Path(__file__).resolve().parent.parent.parent / "ui" / "dist"

#: The root document: the browser revalidates it on every load and so learns the current bundle names.
HXI_NO_CACHE = "no-cache, no-store, must-revalidate"
#: A Vite file under ``assets/``: its name carries its content hash, so the browser keeps it for a year.
HXI_IMMUTABLE = "public, max-age=31536000, immutable"

#: The served paths of the root document as ``StaticFiles.get_path`` gives them: ``.`` is ``/``.
_HXI_ROOT_DOCUMENTS = frozenset({".", "index.html"})
#: The hashed file types under ``assets/`` that take ``HXI_IMMUTABLE``.
_HXI_HASHED_EXTENSIONS = (".js", ".css", ".woff", ".woff2")


def hxi_cache_policy(path: str) -> str | None:
    """The ``Cache-Control`` value for the served path *path*, or None for Starlette's default.

    *path* is what ``StaticFiles.get_path`` returns: ``os.path.normpath`` of the route path, so ``.`` for
    ``/`` on every OS and ``assets\\<name>`` on Windows. A backslash is read as a separator on every OS,
    and the match ignores case.
    """
    served = path.replace("\\", "/").lower()
    if served in _HXI_ROOT_DOCUMENTS:
        return HXI_NO_CACHE
    if served.startswith("assets/") and served.endswith(_HXI_HASHED_EXTENSIONS):
        return HXI_IMMUTABLE
    return None


class CacheAwareStaticFiles(StaticFiles):
    """The HXI bundle's ``StaticFiles``: ``hxi_cache_policy`` sets ``Cache-Control`` on a served file.

    The policy goes on a 200 (a whole file, or a range that Starlette sends as 206) and on a 304 (a
    conditional request whose ETag matches). A redirect and the ``html=True`` 404 page carry none; a
    missing file without a 404 page raises before any response exists. The May 12-13 stale-bundle
    incident (BF-279, BF-281, AD-738) is the case study: see ``DECISIONS.md``.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        policy = hxi_cache_policy(path)
        if policy is not None and response.status_code in (200, 304):
            response.headers["Cache-Control"] = policy
        return response


def create_app(runtime: Any, *, ui_dist: Path | None = None) -> FastAPI:
    """Build the FastAPI application wired to *runtime*.

    *ui_dist* is the built HXI bundle to serve at ``/``; None means ``HXI_DIST_DIR``.
    """

    event_hub = WSEventStreamHub(runtime)
    event_listener = event_hub.ingress

    @asynccontextmanager
    async def _lifespan(app_instance: FastAPI):
        """Application lifespan — own the event hub and background tasks."""
        listener_handle = None
        try:
            await event_hub.start()
            listener_handle = await runtime.register_live_event_listener(
                event_listener,
            )
            app_instance.state.broadcast_event = event_listener
            yield
        finally:
            event_hub.close_admission()
            try:
                if listener_handle is not None:
                    await listener_handle.stop()
            finally:
                await event_hub.stop()
                if _background_tasks:
                    logger.info(
                        "Shutting down: cancelling %d background task(s)",
                        len(_background_tasks),
                    )
                    for task in _background_tasks:
                        task.cancel()
                    await asyncio.gather(*_background_tasks, return_exceptions=True)
                    _background_tasks.clear()

    app = FastAPI(title="ProbOS", version="0.1.0", lifespan=_lifespan)

    # BF-771: a pre-intent authorization denial is a POLICY outcome, not a
    # server fault, so a route that opts in to `raise_on_denial` renders 403
    # instead of letting the exception escape as a 500. Registered app-wide
    # rather than per-route so a route opting in later cannot reintroduce the
    # 500 by omission.
    #
    # SCOPE: only routes that pass `raise_on_denial=True` reach this, because
    # the bus returns its ordinary refusal shape by default. BF-790 (#1254)
    # opted the two single-agent chat routes in -- /api/agent/{id}/chat and the
    # inline-callsign branch of /api/chat -- so a denial there now renders 403
    # instead of 200 with an empty reply.
    #
    # Deliberately NOT reaching here: the multi-mention fan-out branch of
    # /api/chat catches the denial itself and returns a per-recipient refusal,
    # because one recipient's denial must not 403 a request whose other
    # recipients were authorised and did reply. Also uncovered: a route that
    # catches the denial itself (see system.py) and any WebSocket, which never
    # reaches an exception handler at all.
    @app.exception_handler(IntentAuthorizationDenied)
    async def _denied(_request: Request, exc: IntentAuthorizationDenied) -> JSONResponse:
        logger.info(
            "BF-771: intent %s denied by '%s' (via %s) at the API boundary",
            exc.intent_name, exc.reason, exc.entry_point,
        )
        return JSONResponse(
            status_code=403,
            content={
                "error": "intent_denied",
                # Coerced: a hook name is caller-supplied and reaches us
                # unvalidated, and a non-serialisable one would turn the 403
                # this exists to produce back into a 500.
                "intent": str(exc.intent_name),
                "reason": str(exc.reason),
            },
        )

    # BF-903 (#1581): a visiting officer refused by AD-701's seam is a policy outcome, as BF-771's
    # denial is, so a route that reaches a guarded Ward Room entry answers 403 with the reason.
    @app.exception_handler(VisitorScopeRefused)
    async def _visitor_refused(_request: Request, exc: VisitorScopeRefused) -> JSONResponse:
        logger.info("BF-903: %s at the API boundary", exc)
        return JSONResponse(
            status_code=403,
            content={
                "error": "visitor_scope_refused",
                "capability": exc.capability,
                "reason": exc.reason,
                "surface": exc.surface,
            },
        )

    # CORS for HXI dev server (AD-260)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                        "http://localhost:18900", "http://127.0.0.1:18900"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Pending architect proposals awaiting Captain approval (AD-308)
    _pending_designs: dict[str, dict[str, Any]] = {}

    # Managed background tasks (AD-326) — track all fire-and-forget pipelines
    _background_tasks: set[asyncio.Task] = set()  # type: ignore[type-arg]

    def _track_task(coro: Any, *, name: str | None = None) -> asyncio.Task:
        """Create a background task and track it in _background_tasks.

        The task is automatically removed from the set when it completes,
        whether by success, failure, or cancellation.
        """
        task = asyncio.create_task(coro, name=name)
        _background_tasks.add(task)
        task.add_done_callback(_background_tasks.discard)
        return task

    # AD-516: Expose shared state for router dependency injection
    app.state.runtime = runtime
    app.state.track_task = _track_task
    app.state.pending_designs = _pending_designs
    app.state.broadcast_event = None
    app.state.event_stream_hub = event_hub

    # ------------------------------------------------------------------
    # REST endpoints
    # ------------------------------------------------------------------

    # AD-516: /api/tasks stays in api.py (uses _background_tasks and _pending_designs closures)
    @app.get("/api/tasks")
    async def list_tasks() -> dict[str, Any]:
        """List active background tasks (builds, designs, self-mod)."""
        tasks = []
        for task in _background_tasks:
            tasks.append({
                "name": task.get_name() or "unnamed",
                "done": task.done(),
            })
        return {
            "active_count": sum(1 for t in _background_tasks if not t.done()),
            "total_tracked": len(_background_tasks),
            "pending_designs": len(_pending_designs),
            "tasks": tasks,
        }

    # ── Router registrations (AD-516) ─────────────────────────────────
    from probos.routers import (
        ontology, system, wardroom, wardroom_admin, records, identity,
        agents, journal, skills, acm, assignments, scheduled_tasks,
        workforce, build, design, chat, chain_traces, chain_optimizer,
        clinical, counselor, procedures, gaps,
        recreation, memory_graph, bills, emergent_leadership, orders,
        infodynamic, diagnostic_context, nl_graph_query,
        avatars,  # AD-721b-1 (Wave 155): /api/avatars/lipsync
        browser_stream,  # AD-706a: Captain-watch MJPEG streaming
        browser_recordings,  # AD-706b: session recording admin endpoints
        cloud_pickers,  # AD-720c (Wave 168): OAuth cloud file picker
        config as config_router,  # AD-741 (Wave 170): /api/config for HXI Settings
        perception,  # AD-733 (Wave 170): camera frame ingestion
        agent_actions,  # AD-745 (Wave 178): conversation -> action dispatch
        voice,  # AD-705c (Wave 179): wake-word training endpoints
        auth_m365,  # AD-749: M365 OAuth auth endpoints
        work,  # AD-750: Semantic work layer endpoints
        security,  # AD-754: data hardening + forget-this endpoint
        connectors,  # AD-763: M365 connector scoping + scan-config
        threads,  # AD-791 (Wave 193): chat-threads substrate
        artifacts as artifacts_router,  # AD-797 (Wave 195): artifacts pane
        teams_webhook,  # AD-805 (Wave 198): Teams Bot Framework receiver
        task_sessions as task_sessions_router,  # AD-815a (Wave 200): TaskSession
        insights as insights_router,  # AD-810: operator-facing recent-activity summary
        schedule_nl as schedule_nl_router,  # AD-812: NL scheduled actions
        projects as projects_router,  # AD-793 (Wave 196): projects substrate
        capability_requests as capability_requests_router,  # AD-857: capability-request decision surface
        skill_requests as skill_requests_router,  # AD-908: skill-request decision surface
        crew_tasks as crew_tasks_router,  # AD-862: crew-collaboration surface
        crew as crew_router,  # AD-892: crew personnel roster + service record
        tools as tools_router,  # AD-894: tool asset catalog
        packs as packs_router,  # AD-1003c: installed Capability-Pack inventory
        mcp_servers as mcp_servers_router,  # AD-1015: MCP server CRUD management API
        mcp_departments as mcp_departments_router,  # AD-1019e: MCP department-locker authoring API
        workstations as workstations_router,  # AD-1022: workstation-type catalog
        mcp_apps as mcp_apps_router,  # AD-1024: MCP-app gallery read API
        ard as ard_router,  # AD-1042: ARD ai-catalog well-known endpoint (epic #989)
        federation_attachments as federation_attachments_router,  # AD-731a-1: cross-host attachment serving (#638)
        marketplace as marketplace_router,  # AD-813: read-only skill/pack marketplace BROWSE
        desktop as desktop_router,  # AD-841: read-only desktop integration status console
        traces as traces_router,  # AD-1203: read the persisted tool traces (#1147)
        faults as faults_router,  # AD-1207: bounded fault observations (#1152)
        approval_authority as approval_authority_router,  # AD-1213: the Captain's approval-authority controls
        decision_pre_clearances as decision_pre_clearances_router,  # AD-1214: the Captain's decision pre-clearances
        agent_stop as agent_stop_router,  # AD-1343: the Captain's stop for one agent
        hearing as hearing_router,  # AD-1378 S1: the Captain's mute and the hearing state
        lessons as lessons_router,  # AD-1378 S2: the Captain's lessons and the recordings they keep
        audio as audio_router,  # AD-1378 S2: the HXI's speech signal for the audio floor
    )
    for r in (
        ontology, system, wardroom, wardroom_admin, records, identity,
        agents, journal, skills, acm, assignments, scheduled_tasks,
        workforce, build, design, chat, chain_traces, chain_optimizer,
        clinical, counselor, procedures, gaps,
        recreation, memory_graph, bills, emergent_leadership, orders,
        infodynamic, diagnostic_context, nl_graph_query,
        avatars,
        browser_stream,
        browser_recordings,
        cloud_pickers,
        config_router,
        perception,
        agent_actions,
        voice,
        auth_m365,
        work,
        security,
        connectors,
        threads,
        artifacts_router,
        teams_webhook,
        task_sessions_router,
        insights_router,
        schedule_nl_router,
        projects_router,
        capability_requests_router,
        skill_requests_router,
        crew_tasks_router,
        crew_router,
        tools_router,
        packs_router,
        mcp_servers_router,
        mcp_departments_router,
        workstations_router,
        mcp_apps_router,
        ard_router,  # AD-1042: ARD ai-catalog well-known endpoint (epic #989)
        federation_attachments_router,  # AD-731a-1: cross-host attachment serving (#638)
        marketplace_router,  # AD-813: read-only skill/pack marketplace BROWSE
        desktop_router,  # AD-841: read-only desktop integration status console
        traces_router,  # AD-1203: read the persisted tool traces (#1147)
        faults_router,  # AD-1207: bounded fault observations (#1152)
        approval_authority_router,  # AD-1213: the Captain's approval-authority controls
        decision_pre_clearances_router,  # AD-1214: the Captain's decision pre-clearances
        agent_stop_router,  # AD-1343: the Captain's stop for one agent
        hearing_router,  # AD-1378 S1: the Captain's mute and the hearing state
        lessons_router,  # AD-1378 S2: the Captain's lessons and the recordings they keep
        audio_router,  # AD-1378 S2: the HXI's speech signal for the audio floor
    ):
        app.include_router(r.router)
    if federation_attachments_router.peer_requests_armed(getattr(runtime, "config", None)):  # AD-1198 the signed peer route is served only while admission is armed
        app.include_router(federation_attachments_router.peer_router)

    # ------------------------------------------------------------------
    # WebSocket event stream
    # ------------------------------------------------------------------

    @app.websocket("/ws/events")
    async def ws_events(websocket: WebSocket) -> None:
        if not await verify_ws_token(websocket, runtime):
            return
        await event_hub.serve(websocket)

    # ------------------------------------------------------------------
    # Static file serving for HXI frontend (AD-260)
    # ------------------------------------------------------------------

    _ui_dist = HXI_DIST_DIR if ui_dist is None else ui_dist

    # BF-305: serve operator-pulled browser-side ML model artifacts under
    # ``/data/<class>/...`` so the UI can fetch Silero VAD + whisper.cpp WASM +
    # ggml model bytes via the same origin as the bundle. Registered BEFORE the
    # HXI bundle catch-all AND independently of whether ``ui/dist`` was built, so
    # the mounts are alive even in a headless / API-only deployment (a built UI
    # is NOT a prerequisite for serving model artifacts — CI runs without a built
    # bundle). Only whitelisted subdirs of the data dir are exposed — the rest of
    # the data dir contains SQLite stores (trust, events, episodes, etc.) which
    # must NEVER be reachable over HTTP.
    try:
        _data_dir = getattr(runtime, "_data_dir", None) or getattr(runtime, "data_dir", None)
    except Exception:
        _data_dir = None
    if _data_dir is not None:
        _data_dir = Path(_data_dir)
        for _model_subdir in ("silero-vad", "whisper"):
            _model_path = _data_dir / _model_subdir
            # check_dir=False keeps the mount alive even when the operator
            # hasn't pulled the model yet — fetches just 404 cleanly.
            try:
                _model_path.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
            app.mount(
                f"/data/{_model_subdir}",
                StaticFiles(directory=str(_model_path), check_dir=False),
                name=f"data-{_model_subdir}",
            )

    if _ui_dist.is_dir():
        app.mount("/", CacheAwareStaticFiles(directory=str(_ui_dist), html=True), name="hxi")
    else:
        from fastapi.responses import HTMLResponse

        @app.get("/")
        async def hxi_fallback() -> HTMLResponse:
            return HTMLResponse(
                "<html><body style='background:#0a0a12;color:#e0dcd4;font-family:monospace;"
                "display:flex;align-items:center;justify-content:center;height:100vh;margin:0'>"
                "<div style='text-align:center'>"
                "<h1>ProbOS HXI</h1>"
                "<p>Frontend not built. Run:</p>"
                "<pre style='color:#f0b060'>cd ui && npm install && npm run build</pre>"
                "<p style='color:#8888a0'>API endpoints are available at /api/*</p>"
                "</div></body></html>"
            )

    return app
