"""AD-1375 (#1932) slice S1c: AD-670's decay ages a restored working-memory entry in vessel-active time.

#2116 Part B item B2. With ``working_memory.cognition_enabled`` on (default off), the first metabolism cycle after a
stasis forgot the entries the AD-573 restore had kept, because the decay read wall time. Startup now hands the
runtime's clock to the engine. The first case crosses the startup seam: the restore, ``_start_working_memory_cognition``,
the real driver and the real engine.
"""

from __future__ import annotations

import asyncio
import math
import time
from collections import deque
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.agent_working_memory import AgentWorkingMemory, WorkingMemoryEntry
from probos.cognitive.memory_metabolism import MemoryMetabolism
from probos.config import SystemConfig
from probos.startup import finalize as finalize_module
from probos.substrate.vessel_clock import VesselClock

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0
_ACTIONS = [f"logged the deck {n} pressure check" for n in range(1, 6)]


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _on() -> SystemConfig:
    return SystemConfig.model_validate({"working_memory": {"cognition_enabled": True}})


def _frozen(stop: float) -> dict[str, Any]:
    """Five actions recorded one to five minutes before the stop, as AD-573 freezes them."""
    return {
        "recent_actions": [
            {
                "content": content, "category": "action", "source_pathway": "proactive",
                "timestamp": stop - 60.0 * (n + 1), "metadata": {}, "knowledge_source": "unknown",
            }
            for n, content in enumerate(_ACTIONS)
        ],
    }


@pytest.mark.parametrize(("with_clock", "forgotten"), [(True, 0), (False, 3)], ids=["vessel-clock", "wall-premise"])
async def test_a_restored_memory_keeps_its_entries_through_the_first_cycle_after_a_stasis(
    with_clock: bool, forgotten: int,
) -> None:
    now0 = time.time()
    stop = now0 - 3 * DAY
    clock = VesselClock(wall_fn=_Wall(now0))
    await clock.start(previous_shutdown_wall=stop)
    try:
        restored = AgentWorkingMemory.from_dict(_frozen(stop), stale_threshold_seconds=24 * HOUR, clock=clock)
        assert [e["content"] for e in restored.to_dict()["recent_actions"]] == _ACTIONS  # premise: all five kept
        agent = SimpleNamespace(id="crew-1", agent_type="counselor", working_memory=restored)
        runtime = SimpleNamespace(
            registry=SimpleNamespace(all=lambda: [agent]), ontology=None,
            vessel_clock=clock if with_clock else None,
        )
        await finalize_module._start_working_memory_cognition(runtime=runtime, config=_on())
        cognition = runtime.working_memory_cognition
        assert cognition is not None
        try:
            tick = cognition.tick_once()
        finally:
            await asyncio.wait_for(cognition.stop(), timeout=2)
        assert tick.forgotten == forgotten
        assert len(restored.to_dict()["recent_actions"]) == len(_ACTIONS) - forgotten
    finally:
        await clock.stop()


def test_the_decay_score_is_unchanged_without_a_clock_and_with_an_empty_ledger() -> None:
    def entry() -> WorkingMemoryEntry:
        return WorkingMemoryEntry(content="a", category="action", source_pathway="dm", timestamp=B0 - 1800.0)

    on_wall, on_empty_ledger = entry(), entry()
    MemoryMetabolism().decay(deque([on_wall]), now=B0)
    MemoryMetabolism(clock=VesselClock(wall_fn=_Wall(B0))).decay(deque([on_empty_ledger]), now=B0)
    expected = round(math.exp(-1800.0 * math.log(2) / 3600.0), 6)
    assert on_wall.metadata["_decay_score"] == on_empty_ledger.metadata["_decay_score"] == expected


async def test_a_startup_double_without_a_clock_starts_cognition_on_wall_time() -> None:
    runtime = SimpleNamespace(registry=SimpleNamespace(all=lambda: []), ontology=None)  # no vessel_clock attribute
    await finalize_module._start_working_memory_cognition(runtime=runtime, config=_on())
    cognition = runtime.working_memory_cognition
    assert cognition is not None
    await asyncio.wait_for(cognition.stop(), timeout=2)
