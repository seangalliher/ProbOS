"""AD-1393 S3a (#1973): the crew attention policy, evaluated in shadow: what the three-class budget (AD-1395) and the
reaction admission rules (AD-1396) would decide for one would-be cognitive cycle.

``AttentionPolicy.evaluate(ledger, would_be)`` reads an ``AttentionLedger`` and returns a ``Decision``;
``AttentionLedger.record(would_be, decision)`` then updates the ledger. Neither does I/O, reads a clock or awaits: the
time is the would-be cycle's ``at``. The online shadow (``crew_attention_shadow``) and the replay (AD-1393 S3b) make the
same two calls, so a replay of recorded inputs with the same parameters gives the same decisions.

The ledger is counterfactual: it charges a cycle's cost only when the decision is ``admit``, as an enforcing scheduler
would; the real cycle runs whatever the decision. The parameters are provisional (``PARAMS_VERSION``), starting points
for the shadow data to set. Not built here: digest delivery, lag repayment, extensions and ship conditions.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, fields, replace
from typing import Any, Final

from probos.cognitive.cycle_cause import CAUSE_CALL, CAUSE_DUTY, CAUSE_FREE, CAUSE_PRIORITY, CAUSE_REACTION

DECISION_ADMIT: Final = "admit"
DECISION_DEFER: Final = "defer"
DECISION_DIGEST: Final = "digest"
DECISION_DROP: Final = "drop"
DECISIONS: Final = (DECISION_ADMIT, DECISION_DEFER, DECISION_DIGEST, DECISION_DROP)

REASON_BYPASS: Final = "bypass"
REASON_DUTY: Final = "duty"
REASON_FREE_FLOOR: Final = "free_floor"
REASON_FREE_BORROW: Final = "free_borrow"
REASON_REACTION: Final = "reaction"
REASON_PRIORITY_LANE: Final = "priority_lane"
REASON_LOOP_SIGNATURE: Final = "loop_signature"
REASON_REACTION_TO_REACTION: Final = "reaction_to_reaction"
REASON_ONCE_PER_THREAD: Final = "once_per_thread"
REASON_REACTION_BUCKET: Final = "reaction_bucket"
REASON_PRIORITY_BUCKET: Final = "priority_bucket"
REASON_UNCLASSED: Final = "unclassed"

BUCKET_REACTION: Final = "reaction"
BUCKET_PRIORITY: Final = "priority"
#: The priority sub-kinds that draw on the small priority bucket; the others bypass.
PRIORITY_LANE_SUB_KINDS: Final = ("mention", "crew_dm")
#: The author id of the Captain's posts; a trigger by it, or by no one, is not an agent's.
CAPTAIN_AUTHOR: Final = "captain"
#: Stored on each shadow row: the parameter set the decision was made with.
PARAMS_VERSION: Final = "provisional-1"
#: A map keyed by thread holds at most this many keys; the key written longest ago is dropped first.
MAX_KEYS: Final = 10_000
#: The largest value any ``ShadowParams`` field takes: tokens, tokens an hour, seconds, a share or a count. The
#: defaults are at most 260,000; at this bound every product the ledger computes stays a finite float.
MAX_PARAMETER: Final = 10**12
#: The columns of a ``crew_attention_shadow`` row, in table order; ``run_id`` is AD-1393 S3c's run marker.
SHADOW_COLUMNS: Final = (
    "at", "seam", "agent_id", "cause", "sub_kind", "intent_id", "thread_id", "trigger_post_id", "trigger_author_id",
    "duty_id", "decision", "reason", "cost_tokens", "params", "run_id",
)


@dataclass(frozen=True)
class ShadowParams:
    """The policy's parameters; provisional values (see the AD-1393 S3a contract, D3). Raises ValueError for a value
    that is not an int or a float (a bool is neither), a value outside 0 to ``MAX_PARAMETER`` (a NaN or an infinite
    float is outside), a ``free_floor`` above 1 or a ``loop_max_notices`` below 1."""

    reaction_cost_tokens: int = 52_000
    priority_cost_tokens: int = 52_000
    proactive_cost_tokens: int = 23_000
    reaction_tokens_per_hour: int = 174_000
    reaction_burst_tokens: int = 260_000
    priority_tokens_per_hour: int = 52_000
    priority_burst_tokens: int = 156_000
    free_floor: float = 0.2
    spend_window_seconds: float = 86_400.0
    thread_window_seconds: float = 600.0
    chain_window_seconds: float = 600.0
    loop_window_seconds: float = 300.0
    loop_max_notices: int = 20

    def __post_init__(self) -> None:
        for item in fields(self):
            value = getattr(self, item.name)
            if type(value) not in (int, float) or not 0 <= value <= MAX_PARAMETER:
                raise ValueError(f"{item.name} must be a number from 0 to {MAX_PARAMETER}, not {value!r}")
        if self.free_floor > 1.0:
            raise ValueError("free_floor must be at most 1")
        if self.loop_max_notices < 1:
            raise ValueError("loop_max_notices must be at least 1")

    def with_overrides(self, overrides: Mapping[str, object]) -> ShadowParams:
        """These parameters with ``overrides`` applied. Raises ValueError for a name that is not a parameter, a value
        for an int parameter that is not exactly an int, or a value the parameters refuse."""
        kinds = {item.name: item.type for item in fields(self)}
        for name, value in overrides.items():
            if name not in kinds:
                raise ValueError(f"unknown parameter {name!r}")
            if kinds[name] == "int" and type(value) is not int:
                raise ValueError(f"{name} must be an int, not {value!r}")
        return replace(self, **dict(overrides))


@dataclass(frozen=True)
class WouldBe:
    """One would-be cycle: who, when, its cause (``classify_cause``'s) and the ids of what set it off.

    ``cost_tokens`` None charges the parameters' estimate for the class; a replay may set a measured cost.
    """

    at: float
    agent_id: str
    cause: str
    sub_kind: str = ""
    intent_id: str = ""
    thread_id: str = ""
    trigger_post_id: str = ""
    trigger_author_id: str = ""
    duty_id: str = ""
    cost_tokens: int | None = None

    @property
    def by_agent(self) -> bool:
        """True when the trigger's author is an agent: neither the Captain nor no one."""
        return self.trigger_author_id not in ("", CAPTAIN_AUTHOR)


@dataclass(frozen=True)
class Decision:
    """The policy's word and reason; an ``admit`` charges ``cost_tokens`` to ``cls`` and draws them from ``bucket``."""

    decision: str
    reason: str
    cls: str = ""
    cost_tokens: int = 0
    bucket: str = ""


def _put(store: dict[Any, Any], key: Any, value: Any) -> None:
    store.pop(key, None)
    store[key] = value
    if len(store) > MAX_KEYS:
        del store[next(iter(store))]


class AttentionLedger:
    """What the policy reads. Per agent: admitted spend by class over ``spend_window_seconds`` and two token buckets.
    Per thread: reaction would-bes of any decision over ``loop_window_seconds``, and per (thread, agent) the time of the
    latest reaction would-be and of the latest admitted reaction. Reads expire old entries and change no answer."""

    def __init__(self, params: ShadowParams) -> None:
        self._params = params
        self._spend: dict[str, deque[tuple[float, str, int]]] = {}
        self._sums: dict[str, dict[str, int]] = {}
        self._buckets: dict[tuple[str, str], tuple[float, float]] = {}
        self._thread_notices: dict[str, deque[float]] = {}
        self._last_reaction: dict[tuple[str, str], float] = {}
        self._last_admitted: dict[tuple[str, str], float] = {}

    def _expire(self, agent_id: str, now: float) -> dict[str, int]:
        spend = self._spend.setdefault(agent_id, deque())
        sums = self._sums.setdefault(agent_id, {})
        horizon = now - self._params.spend_window_seconds
        while spend and spend[0][0] < horizon:
            _, cls, tokens = spend.popleft()
            sums[cls] -= tokens
        return sums

    def spent(self, agent_id: str, cls: str, now: float) -> int:
        """The agent's admitted tokens of ``cls`` in the window ending at ``now``."""
        return self._expire(agent_id, now).get(cls, 0)

    def total_spent(self, agent_id: str, now: float) -> int:
        """The agent's admitted tokens of every class in the window ending at ``now``."""
        return sum(self._expire(agent_id, now).values())

    def bucket_level(self, agent_id: str, bucket: str, now: float) -> float:
        """The tokens in the agent's ``bucket`` at ``now``: full at first, refilled at its hourly rate up to its burst."""
        p = self._params
        rate, burst = (
            (p.priority_tokens_per_hour, p.priority_burst_tokens) if bucket == BUCKET_PRIORITY
            else (p.reaction_tokens_per_hour, p.reaction_burst_tokens)
        )
        level, at = self._buckets.get((agent_id, bucket), (float(burst), now))
        return min(float(burst), level + rate * max(0.0, now - at) / 3600.0)

    def thread_notices(self, thread_id: str, now: float) -> int:
        """The thread's reaction would-bes, of any decision, in the loop window ending at ``now``."""
        notices = self._thread_notices.get(thread_id)
        if notices is None:
            return 0
        horizon = now - self._params.loop_window_seconds
        while notices and notices[0] < horizon:
            notices.popleft()
        return len(notices)

    def reacted_within(self, thread_id: str, agent_id: str, now: float, seconds: float) -> bool:
        """Whether the agent had a reaction would-be, of any decision, in the thread within ``seconds`` before ``now``."""
        at = self._last_reaction.get((thread_id, agent_id))
        return at is not None and now - at <= seconds

    def admitted_within(self, thread_id: str, agent_id: str, now: float, seconds: float) -> bool:
        """Whether the agent had an admitted reaction in the thread within ``seconds`` before ``now``."""
        at = self._last_admitted.get((thread_id, agent_id))
        return at is not None and now - at <= seconds

    def record(self, would_be: WouldBe, decision: Decision) -> None:
        """Charge an admitted decision and remember a reaction would-be."""
        now, agent_id = would_be.at, would_be.agent_id
        admitted = decision.decision == DECISION_ADMIT
        if admitted and decision.cls:
            sums = self._expire(agent_id, now)
            self._spend[agent_id].append((now, decision.cls, decision.cost_tokens))
            sums[decision.cls] = sums.get(decision.cls, 0) + decision.cost_tokens
            if decision.bucket:
                level = self.bucket_level(agent_id, decision.bucket, now)
                self._buckets[(agent_id, decision.bucket)] = (level - decision.cost_tokens, now)
        if would_be.cause == CAUSE_REACTION and would_be.thread_id:
            key = (would_be.thread_id, agent_id)
            notices = self._thread_notices.get(would_be.thread_id) or deque()
            notices.append(now)
            _put(self._thread_notices, would_be.thread_id, notices)
            _put(self._last_reaction, key, now)
            if admitted:
                _put(self._last_admitted, key, now)


class AttentionPolicy:
    """The rules of the AD-1393 S3a contract (D4), in order, at ``params``."""

    def __init__(self, params: ShadowParams) -> None:
        self.params = params

    def _cost(self, would_be: WouldBe, estimate: int) -> int:
        return estimate if would_be.cost_tokens is None else would_be.cost_tokens

    def evaluate(self, ledger: AttentionLedger, would_be: WouldBe) -> Decision:
        """The decision on ``would_be`` given ``ledger``; reads the ledger and changes nothing."""
        p, cause, now, agent = self.params, would_be.cause, would_be.at, would_be.agent_id
        if cause == CAUSE_PRIORITY and would_be.sub_kind in PRIORITY_LANE_SUB_KINDS:
            cost = self._cost(would_be, p.priority_cost_tokens)
            if ledger.bucket_level(agent, BUCKET_PRIORITY, now) < cost:
                return Decision(DECISION_DEFER, REASON_PRIORITY_BUCKET, CAUSE_PRIORITY, cost)
            return Decision(DECISION_ADMIT, REASON_PRIORITY_LANE, CAUSE_PRIORITY, cost, BUCKET_PRIORITY)
        if cause in (CAUSE_PRIORITY, CAUSE_CALL):
            return Decision(DECISION_ADMIT, REASON_BYPASS, CAUSE_PRIORITY, self._cost(would_be, p.priority_cost_tokens))
        if cause == CAUSE_FREE:
            cost = self._cost(would_be, p.proactive_cost_tokens)
            if would_be.sub_kind == "game":
                return Decision(DECISION_ADMIT, REASON_BYPASS, CAUSE_FREE, cost)
            total = ledger.total_spent(agent, now)
            below = total == 0 or ledger.spent(agent, CAUSE_FREE, now) < p.free_floor * total
            return Decision(DECISION_ADMIT, REASON_FREE_FLOOR if below else REASON_FREE_BORROW, CAUSE_FREE, cost)
        if cause == CAUSE_DUTY:
            return Decision(DECISION_ADMIT, REASON_DUTY, CAUSE_DUTY, self._cost(would_be, p.proactive_cost_tokens))
        if cause == CAUSE_REACTION:
            cost = self._cost(would_be, p.reaction_cost_tokens)
            thread = would_be.thread_id
            if thread:
                if ledger.thread_notices(thread, now) >= p.loop_max_notices:
                    return Decision(DECISION_DROP, REASON_LOOP_SIGNATURE, CAUSE_REACTION, cost)
                if would_be.by_agent and ledger.reacted_within(
                    thread, would_be.trigger_author_id, now, p.chain_window_seconds,
                ):
                    return Decision(DECISION_DIGEST, REASON_REACTION_TO_REACTION, CAUSE_REACTION, cost)
                if ledger.admitted_within(thread, agent, now, p.thread_window_seconds):
                    return Decision(DECISION_DEFER, REASON_ONCE_PER_THREAD, CAUSE_REACTION, cost)
            if ledger.bucket_level(agent, BUCKET_REACTION, now) < cost:
                return Decision(DECISION_DEFER, REASON_REACTION_BUCKET, CAUSE_REACTION, cost)
            return Decision(DECISION_ADMIT, REASON_REACTION, CAUSE_REACTION, cost, BUCKET_REACTION)
        return Decision(DECISION_ADMIT, REASON_UNCLASSED)


def would_be_from_cause(cause: Any, *, agent_id: str, at: float) -> WouldBe:
    """The would-be cycle of ``agent_id`` at ``at`` whose cause is ``cause`` (a ``cycle_cause.CycleCause``)."""
    return WouldBe(
        at=at, agent_id=agent_id, cause=cause.cause, sub_kind=cause.sub_kind, intent_id=cause.intent_id,
        thread_id=cause.trigger_thread_id, trigger_post_id=cause.trigger_post_id,
        trigger_author_id=cause.trigger_author_id, duty_id=cause.duty_id,
    )


def shadow_row(
    would_be: WouldBe, decision: Decision, *, seam: str, params_version: str, run_id: str = "",
) -> dict[str, Any]:
    """The ``crew_attention_shadow`` row of one decision (``SHADOW_COLUMNS``); ``run_id`` is the marker of the shadow
    that made it (AD-1393 S3c), '' for a row without one."""
    return {
        "at": would_be.at, "seam": seam, "agent_id": would_be.agent_id, "cause": would_be.cause,
        "sub_kind": would_be.sub_kind, "intent_id": would_be.intent_id, "thread_id": would_be.thread_id,
        "trigger_post_id": would_be.trigger_post_id, "trigger_author_id": would_be.trigger_author_id,
        "duty_id": would_be.duty_id, "decision": decision.decision, "reason": decision.reason,
        "cost_tokens": decision.cost_tokens, "params": params_version, "run_id": run_id,
    }


def would_be_from_row(row: Mapping[str, Any]) -> WouldBe:
    """The would-be cycle a ``crew_attention_shadow`` row records (its estimate is charged again on replay)."""
    return WouldBe(
        at=row["at"], agent_id=row["agent_id"], cause=row["cause"], sub_kind=row["sub_kind"],
        intent_id=row["intent_id"], thread_id=row["thread_id"], trigger_post_id=row["trigger_post_id"],
        trigger_author_id=row["trigger_author_id"], duty_id=row["duty_id"],
    )
