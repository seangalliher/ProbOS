"""BF-1164 (#1419 F-9): ``GET /api/infodynamic`` answers when the event log has rows.

The contract is ``prompts/bf-1164-the-infodynamic-route-answers-when-the-event-log-has-rows.md``. Real objects: the
event log on tmp_path, the probe, the router. The vessel is a namespace with the three attributes the probe reads.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from probos.cognitive.infodynamic import InfodynamicProbe
from probos.routers.infodynamic import router
from probos.substrate.event_log import EventLog


@contextlib.asynccontextmanager
async def _event_log(tmp_path: Path) -> AsyncIterator[EventLog]:
    log = EventLog(tmp_path / "events.db")
    await log.start()
    try:
        yield log
    finally:
        await log.stop()


async def _event_signal(log: EventLog) -> dict[str, Any]:
    """Ask the route, with a window of one hour, and return its signal over the event log."""
    vessel = SimpleNamespace(event_log=log, trust_network=None, registry=None)
    vessel.infodynamic_probe = InfodynamicProbe(runtime=vessel, event_window_seconds=3600.0)
    app = FastAPI()
    app.include_router(router)
    app.state.runtime = vessel
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        answer = await client.get("/api/infodynamic")
    assert answer.status_code == 200
    [signal] = [s for s in answer.json()["signals"] if s["name"] == "event_log_category"]
    return signal


async def _age(log: EventLog, event: str, minutes: int) -> None:
    """Give the stored row of this event an earlier time, in the form the log writes on an exact second."""
    stamp = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).replace(microsecond=0).isoformat()
    await log._db.execute("UPDATE events SET timestamp = ? WHERE event = ?", (stamp, event))
    await log._db.commit()


async def test_the_route_answers_over_stored_rows(tmp_path: Path) -> None:
    """Four rows of two categories, written by the log itself: one bit of entropy."""
    async with _event_log(tmp_path) as log:
        for index in range(2):
            await log.log("system", f"system_{index}")
            await log.log("mesh", f"mesh_{index}")

        signal = await _event_signal(log)

    assert signal["entropy"] == pytest.approx(1.0)
    assert (signal["sample_size"], signal["bucket_count"]) == (4, 2)


async def test_only_the_rows_of_the_window_count(tmp_path: Path) -> None:
    """A row of now and one of 30 minutes ago count; one of 90 minutes ago does not."""
    async with _event_log(tmp_path) as log:
        await log.log("system", "outside")
        await log.log("system", "inside")
        await log.log("mesh", "now")
        await _age(log, "outside", 90)
        await _age(log, "inside", 30)

        signal = await _event_signal(log)

    assert signal["entropy"] == pytest.approx(1.0)
    assert (signal["sample_size"], signal["bucket_count"]) == (2, 2)


async def test_an_empty_log_still_reads_as_zero(tmp_path: Path) -> None:
    """What stays: no row, no entropy, and an answer."""
    async with _event_log(tmp_path) as log:
        signal = await _event_signal(log)

    assert (signal["entropy"], signal["sample_size"], signal["bucket_count"]) == (0.0, 0, 0)
