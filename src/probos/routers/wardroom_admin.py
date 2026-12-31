"""ProbOS API — Ward Room admin routes (AD-416)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from probos.api_models import WardRoomPruneRequest
from probos.routers.deps import get_runtime

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ward-room", tags=["wardroom-admin"])


@router.get("/stats")
async def ward_room_stats(runtime: Any = Depends(get_runtime)):
    if not runtime.ward_room:
        return JSONResponse({"error": "Ward Room not enabled"}, status_code=503)
    stats = await runtime.ward_room.get_stats()
    config = runtime.config.ward_room
    pruneable = await runtime.ward_room.count_pruneable(
        config.retention_days, config.retention_days_endorsed, config.retention_days_captain,
    )
    stats["pruneable_threads"] = pruneable
    stats["retention_days"] = config.retention_days
    stats["retention_days_endorsed"] = config.retention_days_endorsed
    return stats


@router.get("/prune-report", response_model=None)
async def ward_room_prune_report(runtime: Any = Depends(get_runtime)) -> dict[str, Any] | JSONResponse:
    """BF-1180 (#2337): what the next retention pass would move. Reads only."""
    if not runtime.ward_room:
        return JSONResponse({"error": "Ward Room not enabled"}, status_code=503)
    return await runtime.ward_room.prune_report()


@router.post("/prune", response_model=None)
async def ward_room_prune(
    req: WardRoomPruneRequest | None = None, runtime: Any = Depends(get_runtime),
) -> dict[str, Any] | JSONResponse:
    """Run a retention pass now. BF-1180: the ship's first pass needs ``approve_up_to``, else 409 with its report."""
    if not runtime.ward_room:
        return JSONResponse({"error": "Ward Room not enabled"}, status_code=503)
    result = await runtime.ward_room.run_prune(approve_up_to=req.approve_up_to if req else None)
    result.pop("pruned_thread_ids", None)
    if result["status"] != "completed":
        return JSONResponse(result, status_code=409)
    return result
