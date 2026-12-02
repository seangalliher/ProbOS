"""AD-1378 S2 (#1935): the Captain's lessons, and the recordings they keep.

    GET  /api/lessons/status                           whether lessons are on, who they are for, the open lesson, the floor, the bytes kept
    POST /api/lessons/{agent_id}/start                 start a lesson for one agent (slot id, certificate UUID or did:probos DID)
    POST /api/lessons/{lesson_id}/next-round           close the open round early and open the next
    POST /api/lessons/{lesson_id}/skip-retention       skip the retention check
    POST /api/lessons/{lesson_id}/end                  end the lesson
    GET  /api/lessons                                  the lessons that are written
    GET  /api/lessons/progress                         one agent's progress on one phrase
    GET  /api/lessons/recordings                       the recordings the lessons kept, grouped by lesson
    GET  /api/lessons/recordings/{recording_id}/audio  one recording's audio
    POST /api/lessons/recordings/delete                remove recordings at the Captain's word

Every route is under ``require_crew_scope``. Behind it a request is checked in this order: 503 ``lessons_unavailable`` (every route
but ``/status``) while the lesson service or its recording store is not wired; then the resource or the token (``start``: 404
``agent_not_found`` or 422 ``not_enabled_for_agent`` for its agent; the removal, a Captain order: 403
``lesson_delete_requires_crew_scope_token`` while no crew-scope token is configured, AD-1343's rule: no Captain order through an
open gate); then the schema of a body or a query; then the service. FastAPI reads and decodes a body sent as JSON to a route that
declares one before it solves any dependency, so a body it cannot read is refused first: 422 ``json_invalid`` for text that decodes
but is not JSON, 400 for bytes it cannot decode. ``next-round``, ``skip-retention`` and ``end`` declare no body and refuse one, 422
``body_not_allowed``, right after the 503 (an ignored body could drop a flag a client thinks it sent; the HXI sends none). The routes
emit nothing: ``LessonService`` is the one owner of ``lesson_changed`` and ``lesson_recordings_removed`` (Section 0). They call the
recording store through ``list_recordings``, ``total_bytes`` and ``audio_path`` only; a listing also finishes an unlink that an
earlier removal left pending (the store's own clean-up), and the routes never order a removal (the service does).

A refusal of the service answers through ``REFUSAL_STATUS``: ``{"detail": "<code>"}``, or for ``hearing_muted`` ``{"detail":
{"code": "hearing_muted", "message": "<the service's sentence>"}}``, which the HXI shows as it is (A16). A body or a query that
fails its schema answers 422 with a list ``detail`` (each item the ``type``, ``loc`` and ``msg`` FastAPI gives, without the
``input`` it echoes), and so does a body an action route refuses: a stated exception to that shape. The recordings answer copies no
file name or path of a recording.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Coroutine
from contextlib import aclosing
from typing import Annotated, Any, Literal, NamedTuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.routing import APIRoute
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StrictBool

from probos.audio.recordings import RecordingMeta, RecordingNotFound, RecordingRemoved, RecordingStore
from probos.credential_store import crew_scope_token
from probos.crew_utils import is_crew_agent
from probos.routers.auth import require_crew_scope
from probos.routers.deps import get_runtime
from probos.skills.violin.lesson import MAX_LIST, MAX_REMOVE, LessonService, normalise_timeline
from probos.tools.lesson_port import LessonRefusal

logger = logging.getLogger(__name__)


class _RefusalRoute(APIRoute):
    """A route that answers a request its schema refuses with 422 and a list ``detail``, each item holding the error's ``type``,
    ``loc`` and ``msg``. FastAPI's own answer also echoes each refused ``input``, and a body that holds NaN or an infinity cannot
    be written back as JSON, so the request would end in a 500. The other copy is ``_RefusalRoute`` in ``routers/audio.py``."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def answer(request: Request) -> Response:
            try:
                return await handle(request)
            except RequestValidationError as refused:
                detail = [{"type": item["type"], "loc": list(item["loc"]), "msg": item["msg"]} for item in refused.errors()]
                return JSONResponse(status_code=422, content={"detail": detail})

        return answer


router = APIRouter(prefix="/api/lessons", tags=["lessons"], route_class=_RefusalRoute)

# The status of every code a route here answers: the service's refusals and the routes' own. A code with no row raises KeyError (there
# is no default branch), and ``test_every_refusal_code_has_a_status`` holds every code ``lesson.py`` constructs to a row.
REFUSAL_STATUS: dict[str, int] = {
    "agent_not_found": 404,
    "not_enabled_for_agent": 422,
    "thread_not_with_agent": 422,
    "bad_label": 422,
    "lesson_in_progress": 409,
    "hearing_muted": 409,
    "lesson_not_found": 404,
    "not_allowed_now": 409,
    "beat_in_progress": 409,
    "lesson_elsewhere": 409,
    "busy": 409,
    "out_of_turn": 409,
    "lesson_not_saved": 503,
    "lessons_unavailable": 503,
    "recording_removed": 410,
    "recording_not_found": 404,
    "recordings_remove_failed": 503,
    "bad_recording_ids": 422,
    "lesson_delete_requires_crew_scope_token": 403,
}
SENTENCE_CODES = frozenset({"hearing_muted"})  # answered with the service's own sentence beside the code
UNLABELLED_RECORDING = "A lesson recording (its beat did not complete)"  # the label of a recording whose sidecar carries none
_UNREADABLE = "This lesson record could not be read. It was not changed."  # the sentence ``LessonService.list_lessons`` gives its own
_TEXT_MAX = 256  # an id or a label in a body or a query; the service's own rules decide what is a good one
_CREW = ("current", "earlier", "not_attributed")
_MISSING = object()


class StartBody(BaseModel):
    """The Captain's start of a lesson: the conversation it is in, its label and whether it opens with a retention check."""

    model_config = ConfigDict(extra="forbid", strict=True)

    thread_id: str = Field(min_length=1, max_length=_TEXT_MAX)
    phrase_label: str = Field(min_length=1, max_length=_TEXT_MAX)  # the service's ``bad_label`` is the one 1-to-60 rule
    retention_check: bool = True


def _is_true(value: bool) -> bool:
    if value is not True:
        raise ValueError("the removal is confirmed by the value true")
    return value


class DeleteBody(BaseModel):
    """The Captain's removal: at most ``MAX_REMOVE`` recording ids, and ``confirmed`` as the JSON value true (a ``1`` is refused)."""

    model_config = ConfigDict(extra="forbid", strict=True)

    recording_ids: list[Annotated[str, Field(min_length=1, max_length=64)]] = Field(min_length=1, max_length=MAX_REMOVE)
    confirmed: Annotated[StrictBool, AfterValidator(_is_true)]


class _Wired(NamedTuple):
    lessons: LessonService
    recordings: RecordingStore


def _fail(code: str) -> HTTPException:
    return HTTPException(status_code=REFUSAL_STATUS[code], detail=code)


def _refused(refusal: LessonRefusal) -> HTTPException:
    detail = {"code": refusal.code, "message": refusal.message} if refusal.code in SENTENCE_CODES else refusal.code
    return HTTPException(status_code=REFUSAL_STATUS[refusal.code], detail=detail)


def _answered(answer: dict[str, Any] | LessonRefusal) -> dict[str, Any]:
    """The service's answer as it is, or the refusal it gave."""
    if isinstance(answer, LessonRefusal):
        raise _refused(answer)
    return answer


def _wired(runtime: Any) -> _Wired | None:
    lessons = getattr(runtime, "lessons", None)
    recordings = getattr(runtime, "lesson_recordings", None)
    return None if lessons is None or recordings is None else _Wired(lessons, recordings)


async def _available(runtime: Any = Depends(get_runtime)) -> _Wired:
    """The lesson service and its recording store, or 503 ``lessons_unavailable`` while either is not set on the runtime."""
    wired = _wired(runtime)
    if wired is None:
        raise _fail("lessons_unavailable")
    return wired


async def _captain_lessons(wired: _Wired = Depends(_available), runtime: Any = Depends(get_runtime)) -> _Wired:
    """The service and the store for a Captain order (modelled on ``agent_stop._captain_stops``): 503 while they are unavailable,
    then 403 while no crew-scope token is configured (BF-908: ``crew_scope_token`` is the one accessor)."""
    if not crew_scope_token(runtime):
        raise _fail("lesson_delete_requires_crew_scope_token")
    return wired


async def _no_body(request: Request) -> None:
    """For a route that takes no body (FastAPI would ignore one, and a client could think a flag it sent had been kept): 422
    ``body_not_allowed`` with a list ``detail`` like the schema's. No body, or an empty one, passes; the stream is read up to its
    first non-empty chunk, so a large body is never buffered."""
    async with aclosing(request.stream()) as chunks:
        async for chunk in chunks:
            if chunk:
                detail = [{"type": "body_not_allowed", "loc": ["body"], "msg": "This route takes no body."}]
                raise HTTPException(status_code=422, detail=detail)


def _slot_id(runtime: Any, agent_id: str) -> str:
    """The slot id an agent id, certificate UUID or did:probos DID names (BF-907 resolver). The other copies are ``_slot_id`` in
    ``routers/hearing.py`` and in ``routers/agent_stop.py``; a shared resolver is a follow-up."""
    identities = getattr(runtime, "identity_registry", None)
    slot = identities.resolve_slot_id(agent_id) if identities is not None else None
    return slot or agent_id


def _enabled_for(runtime: Any, agent_type: object) -> bool:
    config = runtime.config
    return all(agent_type in section.crew_allowlist for section in (config.lessons, config.music, config.hearing))


async def _lesson_agent(agent_id: str, _ready: _Wired = Depends(_available), runtime: Any = Depends(get_runtime)) -> Any:
    """The agent a lesson can start for, as a dependency of ``start`` (after ``_available``, before the body's schema): 404 for no
    such agent, 422 for one whose type is not on the lessons, music and hearing allowlists."""
    # ``_ready`` is unused on purpose: depending on ``_available`` is what makes its 503 come first.
    agent = runtime.registry.get(_slot_id(runtime, agent_id))
    if agent is None:
        raise _fail("agent_not_found")
    if not _enabled_for(runtime, getattr(agent, "agent_type", None)):
        raise _fail("not_enabled_for_agent")
    return agent


def _read_filter(runtime: Any, agent_id: str | None) -> str | None:
    """The agent a read route filters by: a known id is resolved as ``start`` resolves it and an unknown one is used as given, never
    a 404 (an earlier crew's agent may be gone)."""
    return None if agent_id is None else _slot_id(runtime, agent_id)


def _crew_agents(runtime: Any) -> list[dict[str, Any]]:
    ontology = getattr(runtime, "ontology", None)
    crew = [
        agent
        for agent in runtime.registry.all()
        if _enabled_for(runtime, getattr(agent, "agent_type", None)) and is_crew_agent(agent, ontology)
    ]
    return [
        {
            "agent_id": agent.id,
            "callsign": runtime.callsign_registry.get_callsign(agent.agent_type) or agent.agent_type,
            "slot_id": agent.id,
            "hearing": "muted" if runtime.hearing_control.muted(agent.id) else "on",
        }
        for agent in sorted(crew, key=lambda agent: agent.id)
    ]


def _timeline_id(runtime: Any) -> str | None:
    """The timeline lessons are judged against, as the service reads it (``None``: crew not attributed)."""
    try:
        return normalise_timeline(runtime.ontology.get_vessel_identity().instance_id)
    except Exception:  # tier 2: the status is shown with no crew attributed rather than not at all
        logger.warning("AD-1378 S2: the vessel's instance id could not be read, so the lesson status shows no timeline", exc_info=True)
        return None


def _floor_state(runtime: Any) -> dict[str, Any] | None:
    floor = getattr(runtime, "audio_floor", None)
    if floor is None:
        return None
    snapshot = floor.snapshot()
    return {"held": snapshot["held"], "signal_seen": snapshot["signal_seen"]}


def _row_shown(row: Any) -> bool:
    """Whether a list row passes the rules of the HXI's ``isLessonSummary`` (``lessonsApi.ts``), which refuses the whole list for
    one row that fails them; ``rounds_completed`` is held to a whole number, as the service writes it. A key the row lacks fails,
    even one that may be null."""
    if not isinstance(row, dict):
        return False
    return (
        isinstance(row.get("lesson_id"), str)
        and row["lesson_id"] != ""
        and all(isinstance(row.get(key), str) for key in ("agent_id", "phrase_key", "phrase_label", "started_at", "status"))
        and all(isinstance(row.get(key, _MISSING), (str, type(None))) for key in ("ended_at", "timeline_id"))
        and row.get("crew") in _CREW
        and type(row.get("rounds_completed")) is int
    )


def _listing(answer: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The rows of a ``list_lessons`` answer that pass ``_row_shown``, and its ``unreadable`` entries with one added for each row
    that does not."""
    shown: list[dict[str, Any]] = []
    unreadable = list(answer["unreadable"])
    for row in answer["lessons"]:
        if _row_shown(row):
            shown.append(row)
            continue
        named = row.get("lesson_id") if isinstance(row, dict) else None
        unreadable.append({"lesson_id": named if isinstance(named, str) and named else None, "problem": _UNREADABLE})
    return shown, unreadable


def _status_of(meta: RecordingMeta) -> str:
    if meta.removed_by_captain_at is None:
        return "kept"
    return "pending_unlink" if meta.pending_unlink else "removed"


def _entry(meta: RecordingMeta) -> dict[str, Any]:
    """One recording as the HXI lists it: the sidecar's id, label, kind, figures and removal stamp, and not its ``source`` or
    ``note``."""
    return {
        "recording_id": meta.recording_id,
        "label": meta.label or UNLABELLED_RECORDING,
        "kind": meta.kind or "unknown",
        "round": meta.round,
        "beat": meta.beat,
        "seconds": meta.seconds,
        "bytes": meta.bytes,
        "created_at": meta.created_at,
        "status": _status_of(meta),
        "removed_by_captain_at": meta.removed_by_captain_at,
        "removed_note": None,  # the sidecar's ``note`` describes the capture, not its removal
    }


def _group(row: dict[str, Any], metas: list[RecordingMeta]) -> dict[str, Any]:
    named = [meta for meta in metas if meta.callsign is not None]
    newest = max(named, key=lambda meta: (meta.created_at, meta.recording_id), default=None)
    return {
        "lesson_id": row["lesson_id"],
        "phrase_label": row["phrase_label"],
        "started_at": row["started_at"],
        "timeline_id": row["timeline_id"],
        "crew": row["crew"],
        "callsign": "" if newest is None else newest.callsign,
        # ordered by (created_at, recording_id): the HXI lists a group's entries as given, and its fixture is in this order
        "recordings": [_entry(meta) for meta in sorted(metas, key=lambda meta: (meta.created_at, meta.recording_id))],
    }


@router.get("/status", dependencies=[Depends(require_crew_scope)])
async def get_lesson_status(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """Whether lessons are on, the crew a lesson can start for (their hearing as ``HearingControl`` reads it), the timeline, the
    open lesson's snapshot, the floor and the bytes the recordings take. With lessons unavailable it still answers 200, with
    ``enabled`` false, no agents, no lesson and no bytes: the one route here that does not answer 503."""
    wired = _wired(runtime)
    return {
        "enabled": wired is not None,
        "agents": [] if wired is None else _crew_agents(runtime),
        "timeline_id": _timeline_id(runtime),
        "lesson": None if wired is None else await wired.lessons.snapshot(),
        "floor": _floor_state(runtime),
        "recordings_bytes": 0 if wired is None else await wired.recordings.total_bytes(),
    }


@router.post("/{agent_id}/start", dependencies=[Depends(require_crew_scope)])
async def start_lesson(body: StartBody, wired: _Wired = Depends(_available), agent: Any = Depends(_lesson_agent)) -> dict[str, Any]:
    """Start the Captain's lesson for one agent: ``LessonService.start`` for the runtime agent the id names (``_lesson_agent``: 404
    for none, 422 for one whose type is not on the lessons, music and hearing allowlists; both come before the body's schema is
    checked, and after FastAPI's refusal of a body it cannot read, 422 or 400). The service's snapshot is returned as it is, and a
    refusal of the service through ``REFUSAL_STATUS``."""
    return _answered(
        await wired.lessons.start(
            agent_id=agent.id,
            agent_type=agent.agent_type,
            thread_id=body.thread_id,
            phrase_label=body.phrase_label,
            retention_check=body.retention_check,
        )
    )


@router.post("/{lesson_id}/next-round", dependencies=[Depends(require_crew_scope)])
async def next_lesson_round(lesson_id: str, wired: _Wired = Depends(_available), _body: None = Depends(_no_body)) -> dict[str, Any]:
    """``LessonService.next_round`` for the id as given: the snapshot it returns, or its refusal through ``REFUSAL_STATUS``. The
    request takes no body (``_no_body``, after the 503 and before the service): the HXI sends none."""
    return _answered(await wired.lessons.next_round(lesson_id))


@router.post("/{lesson_id}/skip-retention", dependencies=[Depends(require_crew_scope)])
async def skip_lesson_retention(lesson_id: str, wired: _Wired = Depends(_available), _body: None = Depends(_no_body)) -> dict[str, Any]:
    """``LessonService.skip_retention`` for the id as given: the snapshot it returns, or its refusal through ``REFUSAL_STATUS``. The
    request takes no body (``_no_body``, after the 503 and before the service): the HXI sends none."""
    return _answered(await wired.lessons.skip_retention(lesson_id))


@router.post("/{lesson_id}/end", dependencies=[Depends(require_crew_scope)])
async def end_lesson(lesson_id: str, wired: _Wired = Depends(_available), _body: None = Depends(_no_body)) -> dict[str, Any]:
    """``LessonService.end`` for the id as given: the snapshot it returns, or its refusal through ``REFUSAL_STATUS``. The request
    takes no body (``_no_body``, after the 503 and before the service): the HXI sends none."""
    return _answered(await wired.lessons.end(lesson_id))


@router.get("", dependencies=[Depends(require_crew_scope)])
async def get_lessons(
    agent_id: str | None = Query(default=None, max_length=_TEXT_MAX),
    limit: int = Query(default=MAX_LIST, ge=1, le=MAX_LIST),
    wired: _Wired = Depends(_available),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """``LessonService.list_lessons``, for one agent when ``agent_id`` is given. A row that fails ``_row_shown`` (the HXI refuses the
    whole list for one) is not a row of ``lessons``: it is named in ``unreadable``, beside the files the service could not read."""
    shown, unreadable = _listing(await wired.lessons.list_lessons(agent_id=_read_filter(runtime, agent_id), limit=limit))
    return {"lessons": shown, "unreadable": unreadable}


@router.get("/progress", dependencies=[Depends(require_crew_scope)])
async def get_lesson_progress(
    agent_id: str = Query(max_length=_TEXT_MAX),
    phrase_key: str = Query(min_length=1, max_length=_TEXT_MAX),
    timeline: Literal["current", "all"] = Query(default="current"),
    wired: _Wired = Depends(_available),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """``LessonService.progress`` for one agent and phrase, its answer as it is."""
    return await wired.lessons.progress(agent_id=_slot_id(runtime, agent_id), phrase_key=phrase_key, timeline=timeline)


@router.get("/recordings", dependencies=[Depends(require_crew_scope)])
async def get_lesson_recordings(
    agent_id: str | None = Query(default=None, max_length=_TEXT_MAX),
    lesson_id: str | None = Query(default=None, max_length=_TEXT_MAX),
    wired: _Wired = Depends(_available),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """The recordings the store lists, grouped under the lessons ``GET /api/lessons`` shows (``lesson_id`` narrows it to one), with
    ``unreadable`` as that route has it. The store is asked for every recording, not one agent's, so a capture a restart adopted
    (which names no agent) is listed under its lesson's group when that lesson is a row ``_listing`` shows: one of the lessons
    ``list_lessons`` lists for the agent (the route asks for at most ``MAX_LIST``, newest first) and not one ``_listing`` moves to
    ``unreadable``. A lesson with no recording has no group. The groups come newest lesson first, and a group's recordings by
    ``(created_at, recording_id)``, oldest first."""
    shown, unreadable = _listing(await wired.lessons.list_lessons(agent_id=_read_filter(runtime, agent_id), limit=MAX_LIST))
    by_lesson: dict[str, list[RecordingMeta]] = {}
    for meta in await wired.recordings.list_recordings():
        by_lesson.setdefault(meta.lesson_id, []).append(meta)
    groups = [
        _group(row, by_lesson[row["lesson_id"]])
        for row in shown
        if row["lesson_id"] in by_lesson and lesson_id in (None, row["lesson_id"])
    ]
    return {"lessons": groups, "unreadable": unreadable}


@router.get("/recordings/{recording_id}/audio", dependencies=[Depends(require_crew_scope)])
async def get_recording_audio(recording_id: str, wired: _Wired = Depends(_available)) -> FileResponse:
    """The WAV the store's ``audio_path`` names, as ``audio/wav`` with ``Cache-Control: no-store``. ``RecordingRemoved`` (the Captain
    removed it) answers 410, and ``RecordingNotFound`` (no such recording, an unreadable sidecar, or no audio file) answers 404 (D9).

    Two residuals, stated and not coded around: a removal that lands after ``audio_path`` answered and before the response's own
    ``stat`` makes the answer 500 with nothing served; and on Windows a removal while a response holds the file open leaves the
    recording ``pending_unlink``, which a later listing completes."""
    try:
        path = await wired.recordings.audio_path(recording_id)
    except RecordingRemoved:
        raise _fail("recording_removed") from None
    except RecordingNotFound:
        raise _fail("recording_not_found") from None
    return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.post("/recordings/delete", dependencies=[Depends(require_crew_scope)])
async def delete_recordings(body: DeleteBody, wired: _Wired = Depends(_captain_lessons)) -> dict[str, Any]:
    """The Captain's removal (D9): ``LessonService.remove_recordings`` for the ids, answering ``{"results": {id: outcome}}``. A
    ``ValueError`` of the service answers 422 ``bad_recording_ids`` and any other ``Exception`` is logged and answers 503
    ``recordings_remove_failed``, with no outcomes; a cancellation is never caught."""
    try:
        results = await wired.lessons.remove_recordings(body.recording_ids)
    except ValueError:
        raise _fail("bad_recording_ids") from None
    except Exception:
        logger.error(
            "AD-1378 S2: removing %d recording(s) failed, so the request answers 503 and no outcomes",
            len(body.recording_ids),
            exc_info=True,
        )
        raise _fail("recordings_remove_failed") from None
    return {"results": results}
