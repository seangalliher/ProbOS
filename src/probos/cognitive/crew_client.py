"""AD-1351 (#1650): the ship's LLM client as one crew member uses it.

A crew member can have a model profile (the crew map of the ``model_routing`` settings). The router finds it by the
``agent_id`` of a request. ``crew_client`` gives the client to send her requests with: the ship's own client object when
she has no profile, so nothing about her requests changes, or a wrapper that puts her id on them.

Use it wherever a request speaks for one crew member and the client at hand is the ship's. An agent's own client
(``CognitiveAgent``) is already hers. Ship services keep the ship's client.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from probos.cognitive.llm_client import BaseLLMClient
from probos.cognitive.model_router import ModelRouter
from probos.types import LLMRequest, LLMResponse, Priority


class CrewModelClient(BaseLLMClient):
    """The ship's client with one crew member's id on each request that names no agent; all else is the ship's."""

    def __init__(self, ship: Any, agent_id: str) -> None:
        self.ship = ship
        self._agent_id = agent_id

    async def complete(self, request: LLMRequest, *, priority: Priority = Priority.NORMAL) -> LLMResponse:
        if request.agent_id is None:
            request = replace(request, agent_id=self._agent_id)
        return await self.ship.complete(request, priority=priority)

    def get_health_status(self) -> dict[str, Any]:
        return self.ship.get_health_status()

    async def close(self) -> None:
        """Nothing: the ship owns its client."""

    def __getattr__(self, name: str) -> Any:
        if name == "ship":  # not set yet (a copy being built): no endless lookup
            raise AttributeError(name)
        return getattr(self.ship, name)


def crew_client(client: Any, agent_id: str) -> Any:
    """The client for requests of the member ``agent_id``; the ship's own when she has no model profile.

    A wrapper of another member is taken off first, so a delegate or a reviewer never speaks with the caller's model.
    """
    ship = client.ship if isinstance(client, CrewModelClient) else client
    router = getattr(ship, "model_router", None)
    if isinstance(router, ModelRouter) and router.profiles.has_profile(agent_id):
        return CrewModelClient(ship, agent_id)
    return ship
