"""Agent registry — in-memory index of all live agents."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from probos.events import EventType
from probos.types import AgentID

if TYPE_CHECKING:
    from probos.substrate.agent import BaseAgent

logger = logging.getLogger(__name__)


class AgentRegistry:
    """Thread/task-safe registry of all live agents.

    Provides lookup by ID, pool name, or capability.
    """

    def __init__(self, emit_event: Callable[[EventType, dict[str, Any]], None] | None = None) -> None:
        self._emit_event_fn = emit_event  # BF-1165 (#1419 F-1)
        self._agents: dict[AgentID, BaseAgent] = {}
        self._all_cache: list[BaseAgent] | None = None
        self._lock = asyncio.Lock()

    async def register(self, agent: BaseAgent) -> None:
        async with self._lock:
            self._agents[agent.id] = agent
            self._all_cache = None  # invalidate
            logger.debug(
                "Registered agent: type=%s id=%s pool=%s",
                agent.agent_type,
                agent.id[:8],
                agent.pool,
            )

    async def unregister(self, agent_id: AgentID) -> BaseAgent | None:
        async with self._lock:
            agent = self._agents.pop(agent_id, None)
            agent_type = agent.agent_type if agent else None
            if agent:
                self._all_cache = None  # invalidate
                logger.debug(
                    "Unregistered agent: type=%s id=%s",
                    agent.agent_type,
                    agent.id[:8],
                )
        # AD-880: emit AGENT_REMOVED outside the lock (re-entrancy safety, BF-598).
        if agent is not None and self._emit_event_fn is not None:
            try:
                self._emit_event_fn(EventType.AGENT_REMOVED, {"agent_id": agent_id, "agent_type": agent_type})
            except Exception:  # BF-1165: the member has left; the pool must not read this as a failed removal
                logger.warning(
                    "BF-1165: AGENT_REMOVED for %s: the notification failed; the removal stands",
                    agent_id,
                    exc_info=True,
                )
        return agent

    def get(self, agent_id: AgentID) -> BaseAgent | None:
        return self._agents.get(agent_id)

    def get_by_pool(self, pool_name: str) -> list[BaseAgent]:
        return [a for a in self._agents.values() if a.pool == pool_name]

    def get_by_capability(self, capability: str) -> list[BaseAgent]:
        return [
            a
            for a in self._agents.values()
            if any(c.can == capability for c in a.capabilities)
        ]

    def all(self) -> list[BaseAgent]:
        if self._all_cache is None:
            self._all_cache = list(self._agents.values())
        return self._all_cache

    @property
    def count(self) -> int:
        return len(self._agents)

    def crew_count(self) -> int:
        """Count of sovereign crew agents (excludes infrastructure/utility)."""
        from probos.crew_utils import is_crew_agent
        return sum(1 for a in self._agents.values() if is_crew_agent(a))

    def summary(self) -> dict[str, int]:
        """Count of agents per pool."""
        pools: dict[str, int] = {}
        for agent in self._agents.values():
            pools[agent.pool] = pools.get(agent.pool, 0) + 1
        return pools
