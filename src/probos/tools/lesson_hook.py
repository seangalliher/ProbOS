"""AD-1378 S2 (L4c1): what the two lesson hooks share, the audio floor's hold and a call to the lesson service.

``listen_to_sound`` and ``play_synth_phrase`` look up ``runtime.lessons`` and ``runtime.audio_floor`` as each step needs them, and each
says what it needs of them in its own module; this one holds the two pieces both hooks make of them, so neither is written twice. It
imports nothing of this repository but the audio floor: the hooks may not reach the skill that holds the service (S1's boundary test),
and the service is known to them through ``probos.tools.lesson_port`` only.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable
from typing import TYPE_CHECKING, TypeVar

if TYPE_CHECKING:
    from probos.audio.floor import AudioFloor, FloorGrant

logger = logging.getLogger(__name__)

_T = TypeVar("_T")


def hold_floor(floor: AudioFloor | None, kind: str, agent_id: str) -> contextlib.AbstractAsyncContextManager[FloorGrant | None]:
    """The hold of ``kind`` on ``floor``, which yields its ``FloorGrant`` and raises ``FloorBusy`` when the floor is taken, or a hold
    that yields ``None`` and waits for nothing when there is no floor (a vessel that wired none behaves as before the floor)."""
    return contextlib.nullcontext(None) if floor is None else floor.hold(kind, agent_id=agent_id)


async def lesson_call(work: Awaitable[_T]) -> _T | None:
    """Await one call to the lesson service: what it answered, or ``None`` when it raised an ``Exception``, which is logged at ERROR,
    so that the tool goes on without a ``lesson`` block and says what it did before lessons.

    A cancellation of the caller always passes through. The service raises the caller's cancellation only once its own clean-up is
    done, and a clean-up that fails raises that failure instead (``_settle_beat``): so when the caller was cancelled during the
    call, the failure is not the answer, and the cancellation is raised in its place. Without this a tool would turn a cancelled
    call into a result, and the caller's cancellation would be swallowed.
    """
    task = asyncio.current_task()
    asked = 0 if task is None else task.cancelling()  # cancellations asked of the caller before this call are not this call's
    try:
        return await work
    except Exception:
        logger.error(
            "AD-1378 S2: the lesson service raised in %s; the tool goes on without a lesson block",
            getattr(work, "__qualname__", "a call"),
            exc_info=True,
        )
        if task is not None and task.cancelling() > asked:
            raise asyncio.CancelledError
        return None
