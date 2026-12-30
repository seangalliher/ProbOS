"""AD-1382 (#1948): ``flag_order``, how an agent says that an order's premise seems gone.

The agent names the order as it reads it and says what has changed. The flag goes on the Captain's list
(``OrderReviews``) and to the order's owner, as an improvement proposal in the Ward Room that mentions the owner. It has
no other effect: the order stands, for this agent and for everyone, until its owner changes it.
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any, Protocol

from probos.tools.drill_query_tool import DEPARTMENTS
from probos.tools.protocol import ToolPermission, ToolResult, ToolType, refuse_undeclared_params

if TYPE_CHECKING:
    from probos.order_reviews import OrderReviews
    from probos.substrate.agent import BaseAgent
    from probos.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

TOOL_ID = "flag_order"
RANK_PERMISSIONS = {"ensign": "write", "lieutenant": "write", "commander": "write", "senior_officer": "write"}
MAX_ORDER_CHARS = 300
MIN_WHY_CHARS, MAX_WHY_CHARS = 10, 600
_WRITE_GRANTS = frozenset({ToolPermission.WRITE.value, ToolPermission.FULL.value})

# tools/protocol.py: an error that starts with "flag_order_invalid:" is the caller's, not a tool defect.
UNKNOWN_PARAMETER = "flag_order_invalid: this tool takes only order and why; remove any other parameter."
INVALID_ORDER = f"flag_order_invalid: order must be a non-empty string of at most {MAX_ORDER_CHARS} characters."
INVALID_WHY = f"flag_order_invalid: why must be a string of {MIN_WHY_CHARS} to {MAX_WHY_CHARS} characters."
UNKNOWN_ORDER = (
    "flag_order_invalid: none of your orders has that name. Give the heading of a section of your standing orders, or "
    "at least twelve characters of an active directive, exactly as you read it."
)
SHARED_NAME = "flag_order_invalid: more than one of your orders matches; give one of these instead: "
NO_WRITE = "flag_order refused: your permission for this tool is read-only."
NO_AGENT = "flag_order could not tell which agent called it; nothing was recorded."


class _AgentDirectory(Protocol):
    def get(self, agent_id: str) -> BaseAgent | None: ...


class _CallsignDirectory(Protocol):
    def get_callsign(self, agent_type: str) -> str: ...


class _ProposalRouter(Protocol):
    async def handle_propose_improvement(self, intent: Any, agent: Any) -> dict[str, Any]: ...


class FlagOrderTool:
    """AD-1382: records one flag and tells the order's owner (module docstring)."""

    def __init__(
        self,
        *,
        reviews: OrderReviews,
        agents: _AgentDirectory,
        callsigns: _CallsignDirectory | None,
        router: _ProposalRouter | None,
    ) -> None:
        self._reviews = reviews
        self._agents = agents
        self._callsigns = callsigns
        self._router = router

    @property
    def tool_id(self) -> str:
        return TOOL_ID

    @property
    def name(self) -> str:
        return "Flag Order"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.COMMUNICATION

    @property
    def description(self) -> str:
        return (
            "Say that a standing order or directive you were given seems to rest on something that is no longer true: "
            "it names a tool, a file or a post that is gone, or the situation it was written for has passed. Use it "
            "instead of following such an order in silence or ignoring it. Your note goes to the order's owner and to "
            "the Captain's list. The order stands until its owner changes it, so keep following it."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["order", "why"],
            "properties": {
                "order": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_ORDER_CHARS,
                    "description": "The section's heading as you read it, or the words of a directive.",
                },
                "why": {
                    "type": "string",
                    "minLength": MIN_WHY_CHARS,
                    "maxLength": MAX_WHY_CHARS,
                    "description": "What has changed, and how you know.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "string", "description": "What was recorded and who was told."}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        """Record one flag. A refused input gives an error that starts ``flag_order_invalid:`` and stores nothing."""
        started = time.monotonic()
        output, error = await self._flag(params, context if type(context) is dict else {})
        return ToolResult(output=output, error=error, duration_ms=(time.monotonic() - started) * 1000.0)

    async def _flag(self, params: Any, context: dict[str, Any]) -> tuple[str | None, str | None]:
        """(output, error): one of them is None."""
        if type(params) is not dict or refuse_undeclared_params(self, params) is not None:
            return None, UNKNOWN_PARAMETER
        order, why = params.get("order"), params.get("why")
        if type(order) is not str or not order.strip() or len(order) > MAX_ORDER_CHARS:
            return None, INVALID_ORDER
        if type(why) is not str or not MIN_WHY_CHARS <= len(why.strip()) <= MAX_WHY_CHARS:
            return None, INVALID_WHY
        if context.get("permission") not in _WRITE_GRANTS:
            return None, NO_WRITE
        agent = self._agents.get(context.get("agent_id"))
        if agent is None:
            return None, NO_AGENT
        matches = self._reviews.match(order, agent.agent_type)
        if not matches:
            return None, UNKNOWN_ORDER
        if len(matches) > 1:
            return None, SHARED_NAME + "; ".join(key for key, _owner in matches)
        key, owner = matches[0]
        why = " ".join(why.split())
        self._reviews.store.add_flag(key, agent.agent_type, why)
        logger.info("AD-1382: %s flagged %s for its owner %s", agent.agent_type, key, owner)
        told = await self._tell(agent, key, owner, why)
        return f"Flagged {key}. It is on the Captain's list; its owner is {owner}. {told} The order stands.", None

    async def _tell(self, agent: BaseAgent, key: str, owner: str, why: str) -> str:
        """Post the flag as an improvement proposal, and say whether it was posted."""
        if self._router is None:
            return "It was not posted to the Ward Room, which is off."
        callsign = self._callsigns.get_callsign(owner) if self._callsigns is not None else ""
        addressed = f"Owner: @{callsign}" if callsign else f"Owner: {owner}"
        try:
            posted = await self._router.handle_propose_improvement(
                {"params": {
                    "title": f"Look again at {key}",
                    "rationale": f"{why}\n\n{addressed}",
                    "affected_systems": [key],
                }},
                agent,
            )
        except Exception:
            logger.warning("AD-1382: the flag of %s was recorded and not posted to its owner", key, exc_info=True)
            return "It was not posted to the Ward Room."
        if posted.get("success") is not True:
            return f"It was not posted to the Ward Room: {posted.get('error', 'refused')}."
        return "It is posted under Improvement Proposals."


def register_flag_order_tool(
    tool_registry: ToolRegistry | None,
    *,
    reviews: OrderReviews,
    agents: _AgentDirectory,
    callsigns: _CallsignDirectory | None,
    router: _ProposalRouter | None,
) -> bool:
    """Register ``flag_order`` for the six crew departments, write from ensign up. False, registering nothing, when
    ``tool_registry`` is None or already holds it."""
    if tool_registry is None or tool_registry.get(TOOL_ID) is not None:
        return False
    tool_registry.register(
        FlagOrderTool(reviews=reviews, agents=agents, callsigns=callsigns, router=router),
        provider="order_reviews",
        tags=[TOOL_ID, "standing_orders"],
        allowed_departments=DEPARTMENTS,
        default_permissions=dict(RANK_PERMISSIONS),
    )
    return True
