"""#2089 (the BF-1017 follow-up), A4 and B2: the divergence producer's report of each post it started.

``ProactiveCognitiveLoop._emit_divergence_bridge_alert`` reports a cancelled post to
``BridgeAlertService.record_divergence_post`` as not made (None) and lets the cancellation through, so the record the
raise replaced is the key's record again (A4). ``record_divergence_post`` re-points the in-flight entries of a raise
reported as not made while it iterates its map (B2): three unposted updates leave the posted record in every report
order. N1 runs the real loop, router, Ward Room (on a database under ``tmp_path``) and service; no test waits on a
clock.
"""

from __future__ import annotations

import asyncio
import itertools
from pathlib import Path
from typing import Any

import pytest

from probos.bridge_alerts import BridgeAlertService
from tests.test_bf1017_divergence_standing import _Clock
from tests.test_bf1017_thread_ownership import (
    TITLE,
    UPDATE_FROM_013,
    _GATE_WAIT,
    _ak,
    _captain_posts,
    _loop,
    _raise,
    _real_ward_room,
    _router,
    _ship_threads,
)

ORDERS = list(itertools.permutations(range(3)))  # the report orders of three updates


@pytest.mark.parametrize("held", ["create_thread", "create_post"], ids=["first_raise", "update"])
async def test_a_cancelled_post_puts_back_the_record_its_raise_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, held: str
) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, _, _ = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)
        if held == "create_post":
            await loop._emit_divergence_bridge_alert(_ak(0.13))  # the advisory's thread, raised at 0.13
            clock.advance(400.0)
        real = getattr(ward_room, held)
        entered, gate = asyncio.Event(), asyncio.Event()

        async def _held(*args: Any, **kwargs: Any) -> Any:
            entered.set()
            await gate.wait()  # never set: the task is cancelled while it waits here, before the write
            return await real(*args, **kwargs)

        monkeypatch.setattr(ward_room, held, _held)
        task = asyncio.create_task(loop._emit_divergence_bridge_alert(_ak(0.40)))
        await asyncio.wait_for(entered.wait(), timeout=_GATE_WAIT)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        monkeypatch.setattr(ward_room, held, real)
        clock.advance(400.0)

        await loop._emit_divergence_bridge_alert(_ak(0.40))  # the cancelled raise's record, had it stayed, holds this

        [thread] = await _ship_threads(ward_room)
        bodies = await _captain_posts(ward_room, thread.id)
        assert thread.title == TITLE
        if held == "create_post":
            assert len(bodies) == 1 and bodies[0].endswith(UPDATE_FROM_013)
        else:
            assert "[update" not in thread.body and bodies == []


@pytest.mark.parametrize("order", ORDERS, ids=["-".join(map(str, order)) for order in ORDERS])
def test_three_unposted_updates_put_back_the_posted_record_in_every_report_order(order: tuple[int, ...]) -> None:
    clock = _Clock()
    service = BridgeAlertService(cooldown_seconds=1.0, clock=clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    updates: list[Any] = []
    for similarity in (0.40, 0.70, 0.40):  # each moves more than the 0.15 band from the raise before it
        clock.advance(10.0)
        updates.append(_raise(service, _ak(similarity)))
    for index in order:
        service.record_divergence_post(updates[index], None)
    clock.advance(10.0)

    retry = _raise(service, _ak(0.40))

    assert (retry.thread_id, retry.detail.endswith(UPDATE_FROM_013)) == ("thread-1", True)
