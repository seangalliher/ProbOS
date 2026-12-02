"""AD-1378 S2 (#1935): the HXI's signal for when a spoken reply sounds.

    POST /api/audio/tts-playback    an utterance started or stopped sounding

The HXI posts each utterance's ``start`` and ``end`` here, and the route forwards them to the audio floor's ``tts_started`` and
``tts_ended`` (S2 D10, D11); the floor's speech wait reads them. A ``start`` for an utterance id that already holds a lease renews
it with the new ``expected_s`` (A18: the HXI posts each sentence of a pipelined reply under the reply's id, AD-1071); that is the
floor's own rule, pinned through this route.

The route is under ``require_crew_scope`` and answers 204, or 503 ``audio_floor_unavailable`` while ``runtime.audio_floor`` is not
set (the HXI stops posting on a 404 or a 503). The 503 comes before the body's schema is checked. A body that fails its schema answers 422
with a list ``detail`` of FastAPI's ``type``, ``loc`` and ``msg`` (without its ``input``). The route emits nothing.
"""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field

from probos.routers.auth import require_crew_scope
from probos.routers.deps import get_runtime


class _RefusalRoute(APIRoute):
    """A route that answers a request its schema refuses with 422 and a list ``detail``, each item holding the error's ``type``,
    ``loc`` and ``msg``. FastAPI's own answer also echoes each refused ``input``, and a body that holds NaN or an infinity cannot
    be written back as JSON, so the request would end in a 500. The other copy is ``_RefusalRoute`` in ``routers/lessons.py``."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def answer(request: Request) -> Response:
            try:
                return await handle(request)
            except RequestValidationError as refused:
                detail = [{"type": item["type"], "loc": list(item["loc"]), "msg": item["msg"]} for item in refused.errors()]
                return JSONResponse(status_code=422, content={"detail": detail})

        return answer


router = APIRouter(prefix="/api/audio", tags=["audio"], route_class=_RefusalRoute)

_UNAVAILABLE = "audio_floor_unavailable"


class TtsPlaybackBody(BaseModel):
    """One utterance's start or end, as the HXI posts it: the four keys and no more, strict types (a boolean is no number)."""

    model_config = ConfigDict(extra="forbid", strict=True)

    agent_id: str | None = Field(max_length=256)
    utterance_id: str = Field(min_length=1, max_length=128)
    state: Literal["start", "end"]
    expected_s: float | None = Field(ge=0, le=600, allow_inf_nan=False)


async def _floor(runtime: Any = Depends(get_runtime)) -> Any:
    """The audio floor, or 503 while the runtime has none."""
    floor = getattr(runtime, "audio_floor", None)
    if floor is None:
        raise HTTPException(status_code=503, detail=_UNAVAILABLE)
    return floor


@router.post("/tts-playback", status_code=204, dependencies=[Depends(require_crew_scope)])
async def post_tts_playback(body: TtsPlaybackBody, floor: Any = Depends(_floor)) -> Response:
    """``start`` calls the floor's ``tts_started`` with the utterance, its agent and its announced length, and ``end`` calls
    ``tts_ended``. The handler is a coroutine function, so the floor (an object of the event loop) is only touched on the loop."""
    if body.state == "start":
        floor.tts_started(utterance_id=body.utterance_id, agent_id=body.agent_id, expected_s=body.expected_s)
    else:
        floor.tts_ended(utterance_id=body.utterance_id)
    return Response(status_code=204)
