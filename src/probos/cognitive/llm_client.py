"""LLM client abstraction with tiered routing and fallback chain."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import re
import time
import uuid
from abc import ABC, abstractmethod
from collections import OrderedDict, deque
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, NamedTuple

import httpx

from probos.types import LLMRequest, LLMResponse, Priority
from probos.attachments.store import AttachmentStore
from probos.admission import AdmissionService
from probos.admission.seam import check_at
from probos.admission.taxonomy import SEAM_MODEL_CALL
from probos.knowledge.claim_currency import mark_shown  # AD-1302 S1

if TYPE_CHECKING:
    from probos.cognitive.model_router import CrewModelProfiles, RoutingDecision

logger = logging.getLogger(__name__)


_ENDPOINT_GOVERNED: ContextVar[bool] = ContextVar(
    "probos_llm_endpoint_governed", default=True
)


# AD-732: single source of truth for the LLM tier set. State-init loops, health
# probes, and per-tier dict construction MUST iterate this constant. The
# fallback chain (``_TIER_ORDER`` below) is a SEPARATE concern — vision,
# compute_use, and image_gen deliberately do NOT participate in fallback
# because fallback exists for text-completion graceful degrade, and text
# tiers cannot see images or generate images. Vision/compute_use/image_gen
# failures route to honest-degrade messages defined in
# cognitive/vision_dispatch.py and cognitive/image_gen_dispatch.py.
# AD-1327: the crew verifier's judge tier. A peer in ``_LLM_TIERS`` (per-tier state,
# probes, its own endpoint) but outside ``_TIER_ORDER``: AD-1324's tier choice and
# stakes floor rank ``TEXT_TIERS`` only, so neither can select it. A request for
# it falls back to standard, fast, deep (``_complete_inner``).
VERIFIER_TIER: str = "verifier"
_LLM_TIERS: tuple[str, ...] = ("fast", "standard", "deep", "vision", "vision_fast", "compute_use", "image_gen", VERIFIER_TIER)

# AD-706c-2: fallback chain is text-only. ``vision``, ``compute_use``, and
# ``image_gen`` are excluded — text tiers silently drop image content (BF-269)
# and image generation has no text-tier substitute. Module-level so
# source-scan tests can assert membership without scanning function bodies.
_TIER_ORDER: tuple[str, ...] = ("fast", "standard", "deep")
# BF-886 A-1: the public name for the text tiers -- the ones the model router
# governs. An alias of ``_TIER_ORDER``, never a copy of its literal.
TEXT_TIERS: tuple[str, ...] = _TIER_ORDER


class CostCeilingExclusion(Exception):
    """BF-886: the model router excluded a text tier under the operator's cost ceiling.

    Raised by ``OpenAICompatibleClient._resolve_model_for_tier`` and caught by
    the completion loop, which treats the tier attempt as unavailable and
    continues its fallback chain, and (A-1) by ``_probe_model`` for the
    connectivity probe, which then is not sent -- so no request goes to a model
    the ceiling excludes. The message carries the router's reason, which
    names the ceiling.
    """


class TierFloorExclusion(Exception):
    """AD-1324: the router found no admissible model at or above the stakes floor.

    Raised by ``_resolve_model_for_tier`` and caught by the completion loop, which
    treats the attempt as unavailable. Never a licence to send a lower tier.
    """


class TierRouteFault(Exception):
    """AD-1324 amendment 2: a strict (floor or exact) route could not be verified.

    Raised when ``ModelRouter.choose`` itself fails for a request that carries a stakes floor
    or an exact tier. Falling back to the configured model there could send a model the router
    excluded, so the attempt is refused instead.
    """


class RouteResult(NamedTuple):
    """The model a route chose and the tier whose model serves the attempt (None = not stated).

    Returned by value so provenance is request-local: nothing here lives on the client.
    """

    model: str | None
    served_tier: str | None


class TierExactExclusion(Exception):
    """AD-1324 amendment 1: an exact-tier request found no model registered for its tier.

    Never a licence to send another tier's model: the caller refuses the attempt.
    """


def _pool_base(tc: Mapping[str, Any]) -> str:
    return f"{tc['base_url']}|{tc.get('api_format', 'openai')}"


def _client_pool_key(tier_configs: Mapping[str, Mapping[str, Any]], tier: str) -> str:
    """The httpx pool a tier uses: ``base_url|api_format``.

    AD-1327: a pool's Authorization header is the key of the tier that last built it
    (``_build_client``): ``__init__`` builds it for the first tier in ``_LLM_TIERS``
    order, and ``_refresh_client`` rebuilds it for whichever tier is recovering (BF-612),
    which can be any tier on the pool. So a configured verifier tier shares a pool only
    when every other tier on that ``base_url|api_format`` has the verifier's key, and no
    build of the pool can carry another key; otherwise it gets its own pool,
    ``base_url|api_format|verifier``, whose requests, probe, refresh generation, in-flight
    cap and breaker use its own key. The suffix is a constant; no key, or anything derived
    from one, is part of a pool name (pool names are logged). Every other tier, and an
    unset verifier, keeps the pool it had.
    """
    tc = tier_configs[tier]
    base = _pool_base(tc)
    if tier != VERIFIER_TIER or not tc.get("model"):
        return base
    key = tc.get("api_key") or ""
    for other in _LLM_TIERS:
        oc = tier_configs[other]
        if other != VERIFIER_TIER and _pool_base(oc) == base and (oc.get("api_key") or "") != key:
            return f"{base}|{VERIFIER_TIER}"
    return base


def _echoed_model(data: Any) -> str:
    """AD-1327: the model id a provider's reply body names (its ``model`` field), verbatim.

    ``""`` when the body names none or names something that is not text. The consumer
    that persists it bounds it (``VerifierJudgePolicy.provenance``).
    """
    value = data.get("model") if isinstance(data, dict) else None
    return value if type(value) is str else ""


def _cache_put(client: Any, key: str, response: Any, served_tier: str | None) -> None:
    """Store ``response`` with the tier that SERVED it (None = unknown); LRU-evict both maps together.

    Works on a client built with ``__new__`` (no ``_cache_provenance`` yet).
    """
    provenance = getattr(client, "_cache_provenance", None)
    if provenance is None:
        provenance = client._cache_provenance = {}
    client._cache[key] = response
    if served_tier:
        provenance[key] = served_tier
    else:
        provenance.pop(key, None)
    client._cache.move_to_end(key)  # AD-617: LRU
    limit = getattr(client, "_cache_max_entries", None)
    if limit is not None:
        while len(client._cache) > limit:
            evicted, _ = client._cache.popitem(last=False)
            provenance.pop(evicted, None)


def _cache_get(client: Any, key: str, *, floor: str | None, exact: str | None) -> Any:
    """The cached response for ``key``, or None when its provenance does not satisfy the request.

    With neither a floor nor an exact tier this is the legacy lookup. A floor needs known
    provenance at or above it; an exact tier needs provenance equal to it. Absent provenance
    is a MISS for either: an entry of unknown origin must not satisfy a stakes-bound request.
    """
    cached = client._cache.get(key)
    if cached is None or (floor is None and exact is None):
        return cached
    served = getattr(client, "_cache_provenance", {}).get(key, "")
    if not served:
        return None
    if exact is not None and served != exact:
        return None
    return cached if _floor_ok(served, floor) else None


def _floor_ok(tier_name: str, min_tier: str | None) -> bool:
    """AD-1324: whether ``tier_name`` satisfies ``min_tier`` (None satisfies all)."""
    if min_tier is None:
        return True
    try:
        return TEXT_TIERS.index(tier_name) >= TEXT_TIERS.index(min_tier)
    except ValueError:
        return False


@dataclass(frozen=True, slots=True)
class _ClientLease:
    """Immutable snapshot of one pooled-client generation."""

    client_key: str
    generation: int
    client: httpx.AsyncClient


@dataclass(slots=True)
class _ClientPoolState:
    """Endpoint-keyed ownership state for pooled LLM clients."""

    generation: int = 0
    state_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    refresh_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    borrowers: dict[int, int] = field(default_factory=dict)
    retired: dict[int, httpx.AsyncClient] = field(default_factory=dict)
    borrowers_zero: asyncio.Event = field(default_factory=asyncio.Event)
    retirement_closes: dict[int, asyncio.Event] = field(default_factory=dict)
    closing: bool = False
    closed: bool = False

    def __post_init__(self) -> None:
        self.borrowers_zero.set()


@dataclass(frozen=True, slots=True)
class _EndpointAdmission:
    """One completion attempt's endpoint-cooldown admission decision."""

    allowed: bool
    epoch: int
    governed: bool
    recovery_probe: bool = False
    cooldown_remaining_seconds: float = 0.0


@dataclass(slots=True)
class _EndpointFailureState:
    """Endpoint-keyed empty-response breaker state."""

    epoch: int = 0
    failures: int = 0
    cooldown_until: float = 0.0
    recovery_probe_inflight: bool = False
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class BaseLLMClient(ABC):
    """Abstract LLM client interface."""

    @abstractmethod
    async def complete(self, request: LLMRequest, *, priority: Priority = Priority.NORMAL) -> LLMResponse:
        """Send a completion request and return the response."""

    def get_health_status(self) -> dict[str, Any]:
        """Return per-tier and overall LLM health status.

        Default implementation returns all-operational for subclasses
        that don't track health (e.g., MockLLMClient).
        """
        tiers = {t: {"status": "operational", "consecutive_failures": 0,
                      "last_success": None, "last_failure": None}
                 for t in _LLM_TIERS}
        return {"tiers": tiers, "overall": "operational"}

    async def close(self) -> None:
        """Clean up resources."""


class OpenAICompatibleClient(BaseLLMClient):
    """Multi-endpoint OpenAI-compatible LLM client with per-tier routing.

    Each tier (fast/standard/deep/vision) can have its own:
    - base_url (different server)
    - api_key (different auth)
    - model (different model name)
    - timeout (different latency budget)
    - httpx.AsyncClient (separate connection pool)

    AD-732: the vision tier is a peer of the text tiers but does NOT
    participate in the fast→standard→deep fallback chain because
    text-only tiers cannot see images. Vision failures degrade to the
    honest-degrade message at the call site, not by quietly falling
    back to a blind tier.

    When per-tier config is not specified, falls back to shared values.
    Tiers sharing the same base_url share the same httpx.AsyncClient
    (no duplicate connection pools for the same server).
    """

    _UNREACHABLE_THRESHOLD = 3  # BF-069: consecutive failures before tier is unreachable
    _admission: AdmissionService | None = None  # AD-1346 M3d3a (set_admission): None checks nothing

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080/v1",
        api_key: str = "",
        models: dict[str, str] | None = None,
        timeout: float = 30.0,
        default_tier: str = "standard",
        config: Any = None,  # CognitiveConfig — optional, overrides all above
        rate_config: Any = None,  # AD-617: LLMRateConfig — optional
        *,
        model_router: Any = None,  # AD-463: ModelRouter — optional override
        attachment_store: AttachmentStore | None = None,  # AD-731: optional, enables vision ref resolution
    ) -> None:
        # AD-463: public attribute (not _-prefixed) so finalize.py can rewire
        # post-construction without touching protected internals.
        self.model_router = model_router
        # AD-731: optional AttachmentStore for resolving attachment_ref
        # source blocks to base64 just before the HTTP POST. None disables
        # resolution (no-op pass-through) so legacy tests/callers that
        # construct without the store still work. Dependency Inversion:
        # we depend on the AttachmentStore Protocol, not on the concrete
        # FilesystemAttachmentStore implementation.
        self._attachment_store: AttachmentStore | None = attachment_store
        from probos.config import CognitiveConfig

        if config is not None and isinstance(config, CognitiveConfig):
            self._config = config
        else:
            # Build a CognitiveConfig from legacy keyword args
            models = models or {
                "fast": "claude-sonnet-4-6",
                "standard": "claude-sonnet-4-6",
                "deep": "claude-sonnet-5.5",
            }
            self._config = CognitiveConfig(
                llm_base_url=base_url,
                llm_api_key=api_key,
                llm_model_fast=models.get("fast", "claude-sonnet-4-6"),
                llm_model_standard=models.get("standard", "claude-sonnet-4-6"),
                llm_model_deep=models.get("deep", "claude-sonnet-5.5"),
                llm_timeout_seconds=timeout,
            )

        self.default_tier = self._config.default_llm_tier if hasattr(self._config, 'default_llm_tier') else default_tier

        # Resolve per-tier configs
        self._tier_configs: dict[str, dict] = {}
        for tier in _LLM_TIERS:
            self._tier_configs[tier] = self._config.tier_config(tier)

        # Create httpx clients, deduplicated by (base_url, api_key)
        self._clients: dict[str, httpx.AsyncClient] = {}  # base_url → client
        self._tier_status: dict[str, bool] = {}
        for tier in _LLM_TIERS:
            # Deduplicate clients by (url, format) — same Ollama server could
            # be used for both native and OpenAI endpoints, needing separate
            # clients. BF-612: construction is centralised in ``_build_client``
            # so ``_refresh_client`` can rebuild a tier's pool identically.
            client_key = self._client_key(tier)
            if client_key not in self._clients:
                self._clients[client_key] = self._build_client(tier)

        # BF-665: generation metadata lives beside the compatibility client
        # map. Sibling tiers that share one base_url|format share one state.
        self._client_pool_states: dict[str, _ClientPoolState] = {
            client_key: _ClientPoolState()
            for client_key in self._clients
        }
        self._closing = False
        self._closed = False
        self._close_lock = asyncio.Lock()
        self._close_task: asyncio.Task[None] | None = None

        # Ephemeral fallback cache; nonempty system instructions are isolated.
        self._cache: OrderedDict[str, LLMResponse] = OrderedDict()  # AD-617: LRU eviction
        self._cache_max_entries: int = 500  # AD-617: default, overridden by rate_config
        # AD-1324: the tier whose model actually answered a cached entry. The response's own
        # ``tier`` is the requested one, so a floored lookup cannot trust it.
        self._cache_provenance: dict[str, str] = {}

        # BF-069: Per-tier failure tracking for health monitoring
        self._consecutive_failures: dict[str, int] = {t: 0 for t in _LLM_TIERS}
        self._last_success: dict[str, float] = {}  # tier -> monotonic timestamp
        self._last_failure: dict[str, float] = {}  # tier -> monotonic timestamp

        # BF-240: Dwell-time recovery tracking
        self._consecutive_successes: dict[str, int] = {t: 0 for t in _LLM_TIERS}
        self._min_consecutive_healthy: int = getattr(
            self._config, "llm_health_min_consecutive_healthy", 3
        )

        # BF-246: Periodic health probe for recovery from extended outages
        self._health_probe_task: asyncio.Task | None = None
        self._health_probe_emit: Callable[[str, dict], None] | None = None

        # Ollama keep_alive to prevent model unloading during idle periods
        self._ollama_keep_alive: str = getattr(self._config, "ollama_keep_alive", "30m")

        # AD-617: Rate governance config
        self._rate_config = rate_config
        if rate_config and hasattr(rate_config, 'cache_max_entries'):
            self._cache_max_entries = rate_config.cache_max_entries

        # AD-617: Per-tier token bucket rate limiting
        self._request_timestamps: dict[str, deque[float]] = {
            t: deque() for t in _LLM_TIERS
        }

        # AD-617: Per-tier 429 consecutive counter for exponential backoff
        self._consecutive_429s: dict[str, int] = {t: 0 for t in _LLM_TIERS}

        # AD-636: Priority-lane concurrency semaphores
        _max_concurrent = 6
        _interactive_reserved = 2
        if rate_config:
            if hasattr(rate_config, 'max_concurrent_calls'):
                _max_concurrent = rate_config.max_concurrent_calls
            if hasattr(rate_config, 'interactive_reserved_slots'):
                _interactive_reserved = rate_config.interactive_reserved_slots
        _background_slots = max(1, _max_concurrent - _interactive_reserved)
        self._interactive_semaphore = asyncio.Semaphore(_interactive_reserved)
        self._background_semaphore = asyncio.Semaphore(_background_slots)

        # BF-654: per-endpoint in-flight cap. One asyncio.Semaphore per distinct
        # upstream (keyed by _client_key = base_url|api_format, matching the
        # httpx pool grouping in self._clients) bounds TOTAL simultaneous
        # requests to each endpoint — the hard backstop the AD-636 lane
        # fail-open lacks. Text tiers (fast/standard/deep) share one key
        # (the Copilot proxy) and thus one cap; vision/ollama get their own,
        # so a saturated proxy never starves vision and vice-versa. Constructed
        # here (no running loop needed on 3.10+, exactly like the AD-636
        # semaphores above). <= 0 disables the feature (dict stays empty =>
        # _endpoint_permit() is a no-op => pre-BF-654 byte-identical).
        _max_inflight = 8
        if rate_config and hasattr(rate_config, "max_inflight_per_endpoint"):
            _max_inflight = rate_config.max_inflight_per_endpoint
        self._endpoint_semaphores: dict[str, asyncio.Semaphore] = {}
        if _max_inflight and _max_inflight > 0:
            for tier in _LLM_TIERS:
                key = self._client_key(tier)
                if key not in self._endpoint_semaphores:
                    self._endpoint_semaphores[key] = asyncio.Semaphore(_max_inflight)
        self._endpoint_failopen_jitter_seconds: float = 0.5

        # BF-674: empty HTTP 200s can originate inside the shared proxy while
        # its upstream model/session list refreshes. Recycling sockets cannot
        # repair that endpoint-wide condition; without a breaker every queued
        # background call retries standard -> fast -> deep and amplifies the
        # outage. Track one state per real endpoint, not per alias tier.
        self._endpoint_failure_cooldown_seconds = 15.0
        if rate_config and hasattr(
            rate_config, "endpoint_failure_cooldown_seconds"
        ):
            self._endpoint_failure_cooldown_seconds = float(
                rate_config.endpoint_failure_cooldown_seconds
            )
        self._endpoint_failure_states: dict[str, _EndpointFailureState] = {
            key: _EndpointFailureState() for key in self._clients
        }
        # BF-686: endpoint key -> the breaker epoch whose first refusal has
        # already been reported, plus a running total of calls that
        # honest-degraded because the breaker was open. The counter is the
        # volume the log no longer carries, so it is surfaced in
        # ``get_health_status`` rather than lost.
        self._reported_exhaustion_epochs: dict[str, int] = {}
        self._breaker_suppressed_exhaustions: int = 0

    # Backward-compat properties
    @property
    def base_url(self) -> str:
        return self._config.llm_base_url

    @property
    def api_key(self) -> str:
        return self._config.llm_api_key

    @property
    def timeout(self) -> float:
        return self._config.llm_timeout_seconds

    @property
    def models(self) -> dict[str, str]:
        return {
            tier: self._tier_configs[tier]["model"]
            for tier in _LLM_TIERS
        }

    def _client_key(self, tier: str) -> str:
        """Return the client lookup key for a tier (``_client_pool_key``; AD-1327 verifier credential)."""
        return _client_pool_key(self._tier_configs, tier)

    async def _claim_endpoint_admission(
        self,
        attempt_tier: str,
    ) -> _EndpointAdmission:
        """Admit normal traffic or one half-open background recovery probe."""
        key = self._client_key(attempt_tier)
        state = self._endpoint_failure_states[key]
        governed = _ENDPOINT_GOVERNED.get()
        now = time.monotonic()
        async with state.lock:
            epoch = state.epoch
            if not governed or self._endpoint_failure_cooldown_seconds <= 0.0:
                return _EndpointAdmission(
                    allowed=True,
                    epoch=epoch,
                    governed=governed,
                )
            remaining = state.cooldown_until - now
            if remaining > 0.0:
                return _EndpointAdmission(
                    allowed=False,
                    epoch=epoch,
                    governed=governed,
                    cooldown_remaining_seconds=remaining,
                )
            if state.cooldown_until <= 0.0:
                return _EndpointAdmission(
                    allowed=True,
                    epoch=epoch,
                    governed=governed,
                )
            if state.recovery_probe_inflight:
                return _EndpointAdmission(
                    allowed=False,
                    epoch=epoch,
                    governed=governed,
                )
            state.recovery_probe_inflight = True

        logger.info(
            "BF-674: LLM endpoint %s cooldown elapsed; allowing one "
            "background recovery probe while queued calls continue to degrade",
            key,
        )
        return _EndpointAdmission(
            allowed=True,
            epoch=epoch,
            governed=governed,
            recovery_probe=True,
        )

    async def _release_endpoint_admission(
        self,
        attempt_tier: str,
        admission: _EndpointAdmission,
    ) -> None:
        """Release half-open probe ownership after every terminal path."""
        if not admission.recovery_probe:
            return
        state = self._endpoint_failure_states[self._client_key(attempt_tier)]
        async with state.lock:
            if state.epoch == admission.epoch:
                state.recovery_probe_inflight = False

    async def _release_endpoint_admission_owned(
        self,
        attempt_tier: str,
        admission: _EndpointAdmission,
    ) -> None:
        """Drain half-open ownership cleanup even under repeated cancellation."""
        if not admission.recovery_probe:
            return
        cleanup_task = asyncio.create_task(
            self._release_endpoint_admission(attempt_tier, admission),
            name="probos-llm-endpoint-admission-release",
        )
        await self._await_cleanup_task(cleanup_task)

    async def _record_endpoint_failure(
        self,
        attempt_tier: str,
        admission: _EndpointAdmission,
        *,
        count_when_closed: bool,
    ) -> bool:
        """Record one current-epoch failure; return True when fallback must stop."""
        if self._endpoint_failure_cooldown_seconds <= 0.0:
            return False
        key = self._client_key(attempt_tier)
        state = self._endpoint_failure_states[key]
        now = time.monotonic()
        opened = False
        failure_count = 0
        async with state.lock:
            if state.epoch != admission.epoch:
                return False
            if admission.recovery_probe:
                state.epoch += 1
                state.failures = self._UNREACHABLE_THRESHOLD
                state.cooldown_until = (
                    now + self._endpoint_failure_cooldown_seconds
                )
                state.recovery_probe_inflight = False
                opened = True
                failure_count = state.failures
            elif state.cooldown_until > 0.0 or not count_when_closed:
                return False
            else:
                state.failures += 1
                failure_count = state.failures
                if state.failures >= self._UNREACHABLE_THRESHOLD:
                    state.epoch += 1
                    state.cooldown_until = (
                        now + self._endpoint_failure_cooldown_seconds
                    )
                    state.recovery_probe_inflight = False
                    opened = True
        if opened:
            logger.warning(
                "BF-674: LLM endpoint %s entered %.1fs background cooldown "
                "after %d persistent empty responses; queued background calls "
                "will use cache or honest-degrade, critical calls remain available, "
                "and one half-open probe will test recovery",
                key,
                self._endpoint_failure_cooldown_seconds,
                failure_count,
            )
        return opened

    async def _record_endpoint_success(
        self,
        attempt_tier: str,
        admission: _EndpointAdmission,
    ) -> None:
        """Close the breaker on a probe/critical success or reset closed state."""
        if self._endpoint_failure_cooldown_seconds <= 0.0:
            return
        key = self._client_key(attempt_tier)
        state = self._endpoint_failure_states[key]
        recovered = False
        async with state.lock:
            if state.epoch != admission.epoch:
                return
            breaker_exists = state.cooldown_until > 0.0
            if breaker_exists and admission.governed and not admission.recovery_probe:
                return
            recovered = breaker_exists
            if recovered or state.failures > 0:
                state.epoch += 1
            state.failures = 0
            state.cooldown_until = 0.0
            state.recovery_probe_inflight = False
        if recovered:
            logger.info(
                "BF-674: LLM endpoint %s recovered with non-empty content; "
                "background traffic resumed",
                key,
            )

    @asynccontextmanager
    async def _endpoint_permit(
        self,
        attempt_tier: str,
        *,
        respect_cooldown: bool = False,
    ) -> AsyncIterator[_EndpointAdmission]:
        """Hold endpoint capacity and optional outage-recovery admission."""
        admission = (
            await self._claim_endpoint_admission(attempt_tier)
            if respect_cooldown
            else _EndpointAdmission(
                allowed=True,
                epoch=0,
                governed=_ENDPOINT_GOVERNED.get(),
            )
        )
        if not admission.allowed:
            yield admission
            return

        endpoint_semaphores = getattr(self, "_endpoint_semaphores", {})
        if not _ENDPOINT_GOVERNED.get() or not endpoint_semaphores:
            try:
                yield admission
            finally:
                await self._release_endpoint_admission_owned(
                    attempt_tier,
                    admission,
                )
            return

        endpoint_sem = endpoint_semaphores[self._client_key(attempt_tier)]
        acquired = False
        try:
            await endpoint_sem.acquire()
            acquired = True
            yield admission
        finally:
            if acquired:
                endpoint_sem.release()
            await self._release_endpoint_admission_owned(
                attempt_tier,
                admission,
            )

    @staticmethod
    async def _await_cleanup_task(task: asyncio.Task[Any]) -> Any:
        """Shield and drain owned cleanup before propagating cancellation."""
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError as cancellation:
            current_task = asyncio.current_task()
            if current_task is None or current_task.cancelling() == 0:
                return task.result()
            while not task.done():
                try:
                    await asyncio.shield(task)
                except asyncio.CancelledError:
                    continue
                except BaseException:
                    break
            try:
                task.result()
            except BaseException as task_error:
                raise cancellation from task_error
            raise cancellation

    @staticmethod
    def _claim_retired_locked(
        state: _ClientPoolState,
    ) -> list[tuple[int, httpx.AsyncClient, asyncio.Event]]:
        """Claim every zero-borrower retired generation while holding S."""
        claims: list[tuple[int, httpx.AsyncClient, asyncio.Event]] = []
        for generation, client in list(state.retired.items()):
            if state.borrowers.get(generation, 0) != 0:
                continue
            if generation in state.retirement_closes:
                continue
            close_event = asyncio.Event()
            state.retirement_closes[generation] = close_event
            state.retired.pop(generation)
            claims.append((generation, client, close_event))
        return claims

    async def _close_retired_claims(
        self,
        client_key: str,
        state: _ClientPoolState,
        claims: list[tuple[int, httpx.AsyncClient, asyncio.Event]],
    ) -> None:
        """Close claimed distinct clients outside locks and signal ownership."""
        by_client: dict[
            int, tuple[httpx.AsyncClient, list[tuple[int, asyncio.Event]]]
        ] = {}
        for generation, client, close_event in claims:
            client_id = id(client)
            if client_id not in by_client:
                by_client[client_id] = (client, [])
            by_client[client_id][1].append((generation, close_event))

        for client, generation_events in by_client.values():
            try:
                await client.aclose()
            except Exception:
                logger.warning(
                    "BF-665: failed to close retired LLM client for endpoint=%s "
                    "generations=%s; ownership is released and shutdown will continue",
                    client_key,
                    [generation for generation, _ in generation_events],
                    exc_info=True,
                )
            finally:
                for _, close_event in generation_events:
                    close_event.set()
                async with state.state_lock:
                    for generation, close_event in generation_events:
                        if state.retirement_closes.get(generation) is close_event:
                            state.retirement_closes.pop(generation)

    async def _drain_retired_claims(
        self,
        client_key: str,
        state: _ClientPoolState,
        claims: list[tuple[int, httpx.AsyncClient, asyncio.Event]],
    ) -> None:
        """Run locally-owned retirement cleanup to completion."""
        if not claims:
            return
        cleanup_task = asyncio.create_task(
            self._close_retired_claims(client_key, state, claims),
            name="probos-llm-client-retirement-cleanup",
        )
        await self._await_cleanup_task(cleanup_task)

    async def _close_unpublished_client(
        self,
        client_key: str,
        observed_generation: int,
        client: httpx.AsyncClient,
    ) -> None:
        """Close a replacement that never entered generation ownership."""
        try:
            await client.aclose()
        except Exception:
            logger.warning(
                "BF-665: failed to close unpublished replacement for endpoint=%s "
                "observed_generation=%d; publication stayed rolled back and "
                "the current generation remains active",
                client_key,
                observed_generation,
                exc_info=True,
            )

    async def _release_client_lease(
        self,
        lease: _ClientLease,
        state: _ClientPoolState,
    ) -> None:
        """Release one borrower and close its retired generation if final."""
        async with state.state_lock:
            borrower_count = state.borrowers.get(lease.generation, 0)
            if borrower_count <= 0:
                raise RuntimeError(
                    "BF-665 client lease release has no matching borrower "
                    f"for endpoint={lease.client_key} generation={lease.generation}"
                )
            if borrower_count == 1:
                state.borrowers.pop(lease.generation)
            else:
                state.borrowers[lease.generation] = borrower_count - 1
            claims = self._claim_retired_locked(state)
            if not state.borrowers and not claims:
                # Close ownership is visible in retirement_closes before the
                # zero-borrower barrier opens.
                state.borrowers_zero.set()
        await self._drain_retired_claims(lease.client_key, state, claims)
        if claims:
            async with state.state_lock:
                if not state.borrowers:
                    state.borrowers_zero.set()

    @asynccontextmanager
    async def _client_lease(self, tier: str) -> AsyncIterator[_ClientLease]:
        """Lease the current pooled-client generation for one transport."""
        client_key = self._client_key(tier)
        state = self._client_pool_states[client_key]
        if self._closing:
            raise RuntimeError(
                f"BF-665 LLM client is closing; refusing lease for endpoint={client_key}"
            )
        async with state.state_lock:
            if self._closing or state.closing or state.closed:
                raise RuntimeError(
                    f"BF-665 LLM client is closing; refusing lease for endpoint={client_key}"
                )
            generation = state.generation
            client = self._clients[client_key]
            if not state.borrowers:
                state.borrowers_zero.clear()
            state.borrowers[generation] = state.borrowers.get(generation, 0) + 1
            lease = _ClientLease(
                client_key=client_key,
                generation=generation,
                client=client,
            )
        try:
            yield lease
        finally:
            release_task = asyncio.create_task(
                self._release_client_lease(lease, state),
                name="probos-llm-client-lease-release",
            )
            await self._await_cleanup_task(release_task)

    def _build_client(self, tier: str) -> httpx.AsyncClient:
        """Construct a fresh httpx client for a tier's base_url|format pool.

        Single source of truth for client construction, shared by ``__init__``
        and ``_refresh_client`` (BF-612). Both the Ollama-native and OpenAI
        paths normalise the base URL to a trailing slash so relative request
        paths (``chat/completions``) resolve correctly.
        """
        tc = self._tier_configs[tier]
        normalized = tc["base_url"].rstrip("/") + "/"
        headers = {"Content-Type": "application/json"}
        if tc["api_key"]:
            headers["Authorization"] = f"Bearer {tc['api_key']}"
        return httpx.AsyncClient(
            base_url=normalized,
            headers=headers,
            timeout=tc["timeout"],
        )

    async def _refresh_client(
        self,
        tier: str,
        *,
        observed_generation: int,
    ) -> bool:
        """BF-612: recycle a tier's httpx connection pool on a fresh socket.

        An HTTP 200 with empty content from the upstream proxy is a transient
        failure: the pooled keep-alive socket is healthy at the HTTP layer
        (``raise_for_status`` passes) but is bound to a rotated-out upstream
        session inside the proxy. Under continuous proactive load the socket
        never idles past the keep-alive expiry, so it is reused indefinitely
        and every call on it returns empty — the symptom a proxy restart
        "fixes" by force-closing all sockets. Closing and rebuilding the
        client achieves the same effect without restarting the proxy or the
        runtime. Tiers sharing a ``base_url|format`` share one generation, so
        they recover together. BF-665 installs at most one replacement for the
        observed generation and retires the old client until its final borrower
        releases. Tier-2 log-and-degrade: close failures release ownership after
        logging; the published fresh generation remains current.
        """
        client_key = self._client_key(tier)
        state = self._client_pool_states[client_key]
        claims: list[tuple[int, httpx.AsyncClient, asyncio.Event]] = []
        discard_new: httpx.AsyncClient | None = None
        installed = False

        async with state.refresh_lock:
            async with state.state_lock:
                if (
                    self._closing
                    or state.closing
                    or state.closed
                    or state.generation != observed_generation
                ):
                    return False
                try:
                    new_client = self._build_client(tier)
                except Exception:
                    logger.warning(
                        "BF-665: failed to build replacement LLM client for "
                        "endpoint=%s generation=%d; the current generation remains active",
                        client_key,
                        observed_generation,
                        exc_info=True,
                    )
                    return False

                old_client = self._clients[client_key]
                retired_before = dict(state.retired)
                retirement_closes_before = dict(state.retirement_closes)
                try:
                    self._clients[client_key] = new_client
                    state.generation = observed_generation + 1
                    state.retired[observed_generation] = old_client
                    claims = self._claim_retired_locked(state)
                    installed = True
                except Exception:
                    self._clients[client_key] = old_client
                    state.generation = observed_generation
                    state.retired = retired_before
                    state.retirement_closes = retirement_closes_before
                    claims = []
                    discard_new = new_client
                    logger.warning(
                        "BF-665: replacement publication rolled back for endpoint=%s "
                        "generation=%d; the current generation remains active",
                        client_key,
                        observed_generation,
                        exc_info=True,
                    )

        if discard_new is not None:
            discard_task = asyncio.create_task(
                self._close_unpublished_client(
                    client_key,
                    observed_generation,
                    discard_new,
                ),
                name="probos-llm-client-unpublished-close",
            )
            await self._await_cleanup_task(discard_task)
        await self._drain_retired_claims(client_key, state, claims)
        return installed

    def _resolve_model_for_tier(self, tier: str, **kwargs: Any) -> str | None:
        """AD-463: the model name ``_resolve_route_for_tier`` chooses (see it for the contract)."""
        return self._resolve_route_for_tier(tier, **kwargs).model

    def _resolve_route_for_tier(
        self,
        tier: str,
        *,
        min_tier: str | None = None,
        correlation: Mapping[str, Any] | None = None,
        exact_tier: bool = False,
        strict: bool = False,
    ) -> RouteResult:
        """AD-463: consult ModelRouter if wired, else a route naming no model (existing path).

        Returns a ``RouteResult``:
          - ``model``: the chosen model name (str) when ModelRouter overrides the default
            tier->model mapping. Empty-string responses from the router are
            converted to None so the existing ``tc["model"]`` path runs.
            None when no router is wired, a non-strict router fails, or the router
            returns an empty model name.
          - ``served_tier``: AD-1324 amendment 2 -- the tier whose model serves this
            attempt: the router's ``chosen_tier`` when it decided, ``tier`` when no router
            is wired, None when a router is wired but states nothing. It is a local value
            the caller reads before any await, never instance state, so concurrent requests
            cannot overwrite each other's provenance.

        Raises:
          TierRouteFault: AD-1324 amendment 2 -- the router failed for a strict request
            (``strict``, an exact tier, or a ``min_tier``): nothing may be sent, because
            the configured model could be one the router excludes. A request with neither
            keeps the legacy degrade-to-configured.
          CostCeilingExclusion: BF-886 -- the router reports that the
            operator's cost ceiling leaves the tier no admissible model. The
            caller must treat the tier attempt as unavailable.
          TierFloorExclusion: AD-1324 -- the stakes floor leaves the attempt no
            admissible model. ``min_tier`` and ``correlation`` reach the router
            only when set, so a router that takes only ``tier`` still works.

        BF-886: startup wiring seeds the router's registry from the configured
        tier models, so for a text tier the router's choice is the configured
        model unless the cost ceiling excludes it.

        v1 only overrides the model NAME; ``base_url``, ``api_key``, ``timeout``,
        and ``rate_config`` remain the existing per-tier values.
        Provider-routing (different base_url per provider) is deferred to AD-463b.

        BF-273 (2026-05-12): vision tier ALWAYS uses the configured
        ``llm_model_vision``. ModelRouter is text-tier cost optimization
        infrastructure (AD-463) — its registry has no vision-tier entries,
        so ``by_tier("vision")`` falls through to "pick first available
        text model" and the runtime then POSTs the wrong model name to
        the vision endpoint. The result is a 404 from Ollama on a model
        name that only exists in the Copilot proxy (`claude-sonnet-4-6-fast`),
        and the loop falls through to "All LLM tiers unavailable" returned
        as a 16ms (no response) at the agent surface. Skip the router for
        vision; the explicit tier config is authoritative.
        """
        if tier in ("vision", "vision_fast", "compute_use"):
            # AD-706c-2 + AD-742a: vision_fast joins vision/compute_use in
            # router bypass — the AD-463 ModelRouter registry has no entries
            # for these tiers and would otherwise fall through to "pick first
            # available text model", routing requests to an endpoint that
            # cannot fulfill them.
            return RouteResult(None, None)
        # Defensive: tests that construct via __new__ (bypassing __init__) won't
        # have the model_router attribute. Treat that the same as not wired.
        router = getattr(self, "model_router", None)
        if router is None:
            return RouteResult(None, tier)
        strict = strict or exact_tier or min_tier is not None
        try:
            if exact_tier:
                decision = router.choose(
                    tier=tier, min_tier=min_tier, correlation=correlation, exact_tier=True,
                )
            elif min_tier is None and correlation is None:
                decision = router.choose(tier=tier)
            else:
                decision = router.choose(tier=tier, min_tier=min_tier, correlation=correlation)
            chosen = decision.chosen_model or None
            served_tier = getattr(decision, "chosen_tier", "") or (tier if chosen is None else None)
            exact_excluded = getattr(decision, "excluded_exact", False) is True
            # BF-886: the router is duck-typed (``model_router: Any``); only a
            # decision whose exclusion flag is the bool True excludes the tier.
            excluded = getattr(decision, "excluded_by_cost_ceiling", False) is True
            floor_excluded = getattr(decision, "excluded_by_floor", False) is True
        except Exception as exc:
            if strict:
                logger.warning(
                    "AD-1324: ModelRouter.choose failed for a floor/exact request (tier=%s); "
                    "nothing will be sent, because the configured model may be one the router excludes",
                    tier, exc_info=True,
                )
                raise TierRouteFault(f"model routing failed: {type(exc).__name__}") from exc
            logger.warning(
                "AD-463: ModelRouter.choose failed; falling back to default "
                "tier mapping (tier=%s)",
                tier, exc_info=True,
            )
            return RouteResult(None, None)
        if exact_excluded:
            raise TierExactExclusion(f"model routing: {decision.reason}")
        if floor_excluded:
            raise TierFloorExclusion(f"model routing: {decision.reason}")
        if excluded:
            raise CostCeilingExclusion(f"model routing: {decision.reason}")
        return RouteResult(chosen, served_tier)

    def _crew_route(
        self, request: LLMRequest, tier: str, floor: str | None, exact: bool,
    ) -> tuple[CrewModelProfiles, RoutingDecision] | None:
        """AD-1351: what the model profile of the request's agent says for this request, and the profiles it is from.

        None when the request names no agent or no text tier, no router is wired, she has no profile, or the stakes
        floor admits no tier. The profile is asked for the first tier the floor admits. That is the chain's first tier,
        so her model never stands in for a higher one. A decision without a model leaves the call to the ship's chain.
        """
        if not request.agent_id or tier not in TEXT_TIERS:
            return None
        from probos.cognitive.model_router import ModelRouter  # at use: that module reads this one's tiers

        router = getattr(self, "model_router", None)
        if not isinstance(router, ModelRouter):
            return None
        order = (tier,) if exact else (tier, *TEXT_TIERS)
        first = next((t for t in order if _floor_ok(t, floor)), None)
        decision = None if first is None else router.profiles.decide(agent_id=request.agent_id, tier=first)
        return None if decision is None else (router.profiles, decision)

    def _count_tier_failure(self, tier: str, *, own: bool) -> None:
        """One failed attempt in the tier's health. AD-1351: a crew profile's model is not the tier's own, so not hers."""
        if own:
            return
        self._consecutive_failures[tier] += 1
        self._consecutive_successes[tier] = 0  # BF-240: Reset dwell counter
        self._last_failure[tier] = time.monotonic()

    def _probe_model(self, tier: str) -> str | None:
        """BF-886 A-1: the model a connectivity probe of ``tier`` sends.

        A probe is a generation request, so for a text tier, and for the verifier
        tier (AD-1327, previewed ``exact_tier``), it obeys the wired router's cost
        ceiling as a completion does: it sends the model the router would choose,
        previewed without logging or events. Other tiers, no router, or a router
        without ``preview`` keep the configured model.

        Raises:
          CostCeilingExclusion: the ceiling leaves the tier no admissible
            model, or the preview failed -- the probe is then not sent, and
            the tier is neither reachable nor unreachable for it.
        """
        configured = self._tier_configs[tier]["model"]
        if tier not in TEXT_TIERS and tier != VERIFIER_TIER:
            return configured
        preview = getattr(getattr(self, "model_router", None), "preview", None)
        if preview is None:
            return configured
        refusal = ""
        try:
            decision = preview(tier=tier) if tier in TEXT_TIERS else preview(tier=tier, exact_tier=True)
            if getattr(decision, "excluded_by_cost_ceiling", False) is True:
                refusal = decision.reason
            chosen = decision.chosen_model or configured
        except Exception:
            logger.warning(
                "BF-886: ModelRouter.preview failed for tier=%s; its connectivity "
                "probe is withheld, because the cost ceiling could not be checked",
                tier, exc_info=True,
            )
            refusal = f"the cost ceiling could not be checked for tier '{tier}'"
        if refusal:
            raise CostCeilingExclusion(f"model routing refused the probe: {refusal}")
        return chosen

    def _cache_key(
        self, tier: str, prompt: str, system_prompt: str | None = None, model: str = "",
    ) -> str:
        """The reply cache's key. ``model`` (AD-1351) is the crew profile's model the request asks first, or ""."""
        if not system_prompt:
            key = f"{tier}:{hash(prompt)}"
        else:
            material = json.dumps([prompt, system_prompt], separators=(",", ":"))
            key = f"{tier}:system-v1:{hashlib.sha256(material.encode('utf-8')).hexdigest()}"
        return f"{key}:model={model}" if model else key

    async def _wait_for_rate_limit(self, tier: str, rpm_limits: dict[str, int], max_wait: float = 30.0) -> bool:
        """AD-617: Token bucket rate limiter. Returns True if allowed, False if budget exhausted.

        Sliding window: count requests in the last 60 seconds.
        If at capacity, sleep until a slot opens (up to max_wait seconds).
        """
        limit = rpm_limits.get(tier, 60)
        if limit <= 0:
            return True  # Disabled

        timestamps = self._request_timestamps[tier]
        now = time.monotonic()

        # Evict expired entries (older than 60s)
        while timestamps and now - timestamps[0] > 60.0:
            timestamps.popleft()

        if len(timestamps) < limit:
            timestamps.append(now)
            return True

        # At capacity — compute wait time
        wait_until = timestamps[0] + 60.0
        wait_seconds = wait_until - now

        if wait_seconds > max_wait:
            logger.warning(
                "LLM rate limit exceeded (tier=%s, rpm=%d, wait=%.1fs > max=%.1fs)",
                tier, limit, wait_seconds, max_wait,
            )
            return False

        logger.info(
            "LLM rate limit backpressure: waiting %.1fs (tier=%s, rpm=%d)",
            wait_seconds, tier, limit,
        )
        await asyncio.sleep(wait_seconds)
        # Re-evict and add
        now = time.monotonic()
        while timestamps and now - timestamps[0] > 60.0:
            timestamps.popleft()
        timestamps.append(now)
        return True

    async def check_connectivity(
        self,
        *,
        respect_cooldown: bool = False,
    ) -> dict[str, bool]:
        """Check connectivity for each tier independently.

        Returns {"fast": True/False, "standard": True/False, "deep": True/False,
        "vision": True/False}. Tiers sharing the same endpoint share the result
        (no duplicate checks). AD-732: the vision tier short-circuits to False
        without an HTTP call when llm_model_vision is unset/empty.

        ``respect_cooldown`` is reserved for the periodic BF-246 recovery loop.
        Boot/doctor checks remain observational; the periodic loop shares the
        BF-674 half-open claim so it cannot race a completion recovery probe.

        BF-886 A-1: a text tier the model router's cost ceiling leaves no
        admissible model is not probed and is absent from the result -- a
        budget exclusion is not an outage -- and a probed text tier sends the
        model the router would choose (``_probe_model``). A tier with no model
        of its own does not probe, in their place, an endpoint whose text tiers
        were withheld.
        """
        results: dict[str, bool] = {}
        checked_endpoints: dict[str, bool] = {}
        # BF-886 A-1: endpoints whose text tiers the cost ceiling kept from probing.
        denied_endpoints: set[str] = set()

        for tier in _LLM_TIERS:
            tc = self._tier_configs[tier]
            # AD-732 + AD-742a: vision/vision_fast tier unconfigured
            # short-circuit. We never probe a default base URL with no
            # model name — the operator either configures the tier or
            # accepts the honest-degrade fallback (vision_fast falls back
            # to vision; vision honest-degrades to the system message).
            # AD-1327: an unconfigured verifier tier is not probed either; its requests
            # go down the standard chain.
            if tier in ("vision", "vision_fast", VERIFIER_TIER) and not tc.get("model"):
                results[tier] = False
                self._tier_status[tier] = False
                continue
            # BF-886 A-1: a probe is a generation request. A tier the cost
            # ceiling leaves no model is not probed, and its exclusion is not
            # an outage: it gets no result here and keeps its status.
            try:
                probe_model = self._probe_model(tier)
            except CostCeilingExclusion:
                denied_endpoints.add(self._client_key(tier))
                continue
            endpoint_key = self._client_key(tier)
            if endpoint_key in checked_endpoints:
                results[tier] = checked_endpoints[endpoint_key]
            elif not probe_model and endpoint_key in denied_endpoints:
                # BF-886 A-1: a tier with no model of its own does not probe,
                # with no model, an endpoint whose text tiers were withheld.
                continue
            else:
                if respect_cooldown:
                    reachable = await self._check_endpoint(
                        tier,
                        respect_cooldown=True,
                    )
                else:
                    reachable = await self._check_endpoint(tier)
                checked_endpoints[endpoint_key] = reachable
                results[tier] = reachable
            self._tier_status[tier] = results[tier]
            # BF-240: Dwell-time recovery for connectivity checks
            if results[tier]:
                self._consecutive_successes[tier] += 1
                self._last_success[tier] = time.monotonic()
                if self._consecutive_successes[tier] >= self._min_consecutive_healthy:
                    self._consecutive_failures[tier] = 0
            else:
                # BF-665: a false probe is not a completion failure sample,
                # but it invalidates any partial healthy dwell.
                self._consecutive_successes[tier] = 0

        return results

    async def start_health_probe(
        self,
        interval_seconds: float = 30.0,
        emit_fn: Callable[[str, dict], None] | None = None,
    ) -> None:
        """BF-246: Periodic connectivity probe for recovery from extended outages."""
        self._health_probe_emit = emit_fn
        self._health_probe_task = asyncio.create_task(
            self._health_probe_loop(interval_seconds),
            name="llm-health-probe",
        )

    async def _health_probe_loop(self, interval: float) -> None:
        """Background loop: probe unreachable/degraded tiers."""
        try:
            while True:
                await asyncio.sleep(interval)

                health = self.get_health_status()
                unhealthy_tiers = [
                    tier for tier, info in health["tiers"].items()
                    if info["status"] != "operational"
                ]
                if not unhealthy_tiers:
                    continue

                old_overall = health["overall"]
                await self.check_connectivity(respect_cooldown=True)
                new_health = self.get_health_status()
                new_overall = new_health["overall"]

                if old_overall != new_overall:
                    logger.info(
                        "BF-246: LLM health probe detected transition: %s -> %s (probed tiers: %s)",
                        old_overall,
                        new_overall,
                        unhealthy_tiers,
                    )
                    if self._health_probe_emit is not None:
                        try:
                            self._health_probe_emit(
                                "llm_health_changed",
                                {
                                    "old_status": old_overall,
                                    "new_status": new_overall,
                                    "source": "bf246_probe",
                                },
                            )
                        except Exception as exc:
                            logger.warning(
                                "BF-246: LLM health probe event emission failed; "
                                "transition was logged and probe will continue: %s",
                                exc,
                            )
        except asyncio.CancelledError:
            raise

    async def stop_health_probe(self) -> None:
        """BF-246: Cancel the background health probe."""
        if self._health_probe_task and not self._health_probe_task.done():
            self._health_probe_task.cancel()
            try:
                await self._health_probe_task
            except asyncio.CancelledError:
                pass

    async def _check_endpoint(
        self,
        tier: str,
        *,
        respect_cooldown: bool = False,
    ) -> bool:
        """Check if a tier's endpoint is reachable.

        Sends a minimal completion request and treats any response below
        HTTP 500 as proof the server is up.

        BF-270 (2026-05-12): probe timeout is min(tier_timeout, 30s) rather
        than a hardcoded 5s. Local vision endpoints (Ollama + qwen3.6:27b
        on cold start) routinely take 10-15s for the first ping; a 5s
        probe ceiling marked vision permanently degraded after every model
        unload, then BF-269 honest-degrade tripped on real requests
        because the tier was flagged unhealthy. The tier's own configured
        timeout is the right ceiling — operators who run slow local models
        already set llm_timeout_vision high enough; capping at 30s keeps
        unreachable cloud endpoints from holding the probe forever.

        BF-886 A-1: the probe sends ``_probe_model(tier)``; when the cost
        ceiling leaves the tier no admissible model it sends nothing and
        returns False (``check_connectivity`` never asks for such a tier).
        """
        tc = self._tier_configs[tier]
        try:
            model = self._probe_model(tier)
        except CostCeilingExclusion:
            return False
        api_format = tc.get("api_format", "openai")
        probe_timeout = min(float(tc.get("timeout") or 5.0), 30.0)
        governance_token = _ENDPOINT_GOVERNED.set(True)
        try:
            async with self._endpoint_permit(
                tier,
                respect_cooldown=respect_cooldown,
            ) as admission:
                if not admission.allowed:
                    return False
                try:
                    async with self._client_lease(tier) as lease:
                        if api_format == "ollama":
                            resp = await lease.client.post(
                                "api/chat",
                                json={
                                    "model": model,
                                    "messages": [
                                        {"role": "user", "content": "ping"}
                                    ],
                                    "stream": False,
                                    "think": False,
                                    "keep_alive": self._ollama_keep_alive,
                                },
                                timeout=probe_timeout,
                            )
                        else:
                            resp = await lease.client.post(
                                "chat/completions",
                                json={
                                    "model": model,
                                    "messages": [
                                        {"role": "user", "content": "ping"}
                                    ],
                                    "max_tokens": 1,
                                },
                                timeout=probe_timeout,
                            )
                except (httpx.ConnectError, httpx.TimeoutException, OSError) as exc:
                    if respect_cooldown:
                        await self._record_endpoint_failure(
                            tier,
                            admission,
                            count_when_closed=False,
                        )
                    logger.warning(
                        "LLM health check failed for tier=%s model=%s url=%s "
                        "with %s: %s; the tier remains degraded and the next "
                        "probe will retry",
                        tier,
                        model,
                        tc["base_url"],
                        type(exc).__name__,
                        exc,
                    )
                    return False

                if resp.status_code >= 500:
                    if respect_cooldown:
                        await self._record_endpoint_failure(
                            tier,
                            admission,
                            count_when_closed=False,
                        )
                    logger.warning(
                        "LLM health check failed for tier=%s model=%s with "
                        "status=%d; the tier remains degraded and the next "
                        "probe will retry",
                        tier,
                        model,
                        resp.status_code,
                    )
                    return False
                if resp.status_code != 200:
                    if respect_cooldown:
                        await self._record_endpoint_failure(
                            tier,
                            admission,
                            count_when_closed=False,
                        )
                        return False
                    return True
                try:
                    data = resp.json()
                    if api_format == "ollama":
                        content = data["message"].get("content")
                    else:
                        message = data["choices"][0]["message"]
                        content = message.get("content") or message.get("reasoning")
                except (AttributeError, IndexError, KeyError, TypeError, ValueError):
                    if respect_cooldown:
                        await self._record_endpoint_failure(
                            tier,
                            admission,
                            count_when_closed=False,
                        )
                    logger.warning(
                        "LLM health check received malformed HTTP 200 for "
                        "tier=%s model=%s; the tier remains degraded and the "
                        "next probe will retry",
                        tier,
                        model,
                        exc_info=True,
                    )
                    return False
                if isinstance(content, str) and content.strip():
                    if respect_cooldown:
                        await self._record_endpoint_success(tier, admission)
                    return True
                if respect_cooldown:
                    await self._record_endpoint_failure(
                        tier,
                        admission,
                        count_when_closed=False,
                    )
                logger.warning(
                    "LLM health check received empty HTTP 200 for tier=%s "
                    "model=%s; the tier remains degraded and the next probe "
                    "will retry",
                    tier,
                    model,
                )
                return False
        finally:
            _ENDPOINT_GOVERNED.reset(governance_token)

    async def complete(self, request: LLMRequest, *, priority: Priority = Priority.NORMAL) -> LLMResponse:
        """Send a completion request with fallback chain.

        Routes to the appropriate tier's endpoint and client.
        Fallback order: requested tier → next available tier → cache → error.
        Tier fallback: fast → standard → deep.

        AD-636/637f: Priority.CRITICAL uses reserved interactive slots
        (Captain DMs, @mentions). NORMAL and LOW share background capacity.
        LOW is an observability label — same semaphore as NORMAL.
        """
        check_at(self._admission, effect=SEAM_MODEL_CALL, presented_id=getattr(request, "agent_id", None))  # AD-1346 M3d3a: the model gateway's sink check of the carried work ticket, in shadow; it blocks nothing (getattr: D127).
        # AD-637f: CRITICAL uses reserved interactive slots; NORMAL and LOW share background
        is_critical = priority == Priority.CRITICAL
        sem = self._interactive_semaphore if is_critical else self._background_semaphore
        lane_acquired = False
        try:
            try:
                await asyncio.wait_for(sem.acquire(), timeout=30.0)
                lane_acquired = True
            except asyncio.TimeoutError:
                # Fail-open: if semaphore times out, proceed without it (degrade, don't block Captain)
                logger.warning(
                    "AD-636: %s semaphore acquisition timed out, proceeding without",
                    priority,
                )
            token = _ENDPOINT_GOVERNED.set(not is_critical)
            try:
                return await self._complete_inner(request)
            finally:
                _ENDPOINT_GOVERNED.reset(token)
        finally:
            if lane_acquired:
                sem.release()

    async def _complete_inner(self, request: LLMRequest) -> LLMResponse:
        """Inner completion logic (separated from semaphore for AD-636)."""
        tier = request.tier or self.default_tier
        # AD-1324: the stakes floor binds text tiers only; None is today's path.
        floor = request.min_tier if tier in TEXT_TIERS else None
        # AD-1324 amendment 1: an exact request is served by ITS tier or refused.
        exact = request.exact_tier is True and tier in TEXT_TIERS
        exact_tier = tier if exact else None
        correlation: dict[str, Any] | None = None
        if any(
            v is not None
            for v in (request.agent_id, request.work_item_id, request.min_tier, request.tier_choice_reason)
        ):
            correlation = {
                "request_id": request.id,
                "agent_id": request.agent_id,
                "work_item_id": request.work_item_id,
                "tier_reason": request.tier_choice_reason,
            }
        crew = self._crew_route(request, tier, floor, exact)  # AD-1351: None without a model profile
        own_model = crew[1].chosen_model if crew is not None else ""

        # AD-617: Rate limit check before dispatch
        if hasattr(self, '_rate_config') and self._rate_config:
            rpm_limits = {
                "fast": self._rate_config.rpm_fast,
                "standard": self._rate_config.rpm_standard,
                "deep": self._rate_config.rpm_deep,
            }
            if not await self._wait_for_rate_limit(tier, rpm_limits, self._rate_config.max_wait_seconds):
                # Budget exhausted — try cache (text-only), then return error.
                # BF-272: multimodal requests bypass the cache (degenerate key).
                if request.messages is None:
                    cache_key = self._cache_key(tier, request.prompt, request.system_prompt, own_model)
                    cached = _cache_get(self, cache_key, floor=floor, exact=exact_tier)
                    if cached is not None:
                        if crew is not None:
                            crew[0].report_cached(crew[1], cached, correlation=correlation, min_tier=floor)
                        return LLMResponse(
                            content=cached.content, model=cached.model, tier=tier,
                            answered_tier=cached.answered_tier, answered_model=cached.answered_model,
                            applied_system_suffix=cached.applied_system_suffix,  # BF-922: kept on a replay
                            tokens_used=cached.tokens_used, cached=True, request_id=request.id,
                        )
                return LLMResponse(
                    content="", model="", tier=tier,
                    error=f"LLM rate limit exceeded for tier {tier}",
                    request_id=request.id,
                )

        # Build fallback chain: requested tier first, then others in order.
        # BF-269: vision tier must NEVER fall back to text tiers — they
        # silently drop image content (BF-268 finding: Copilot proxy passes
        # text but discards the unknown image_url block, returning a coherent
        # but image-blind reply). Falling back is worse than failing because
        # the agent receives plausible no-image text and surfaces it to the
        # Captain as if vision had been attempted. When the requested tier
        # is vision, the chain is vision-only — failures propagate to the
        # honest-degrade gate at the router boundary.
        # AD-706c-2: vision + compute_use never fall back to text tiers
        # (BF-269 lesson: text tiers can't see images and would silently
        # return image-blind text; coordinate predictions must honest-degrade,
        # never confident wrong clicks).
        if tier in ("vision", "compute_use"):
            fallback_tiers = [tier]
        elif tier == "vision_fast":
            # AD-742a: vision_fast falls back to vision (NOT to text tiers
            # — BF-269 invariant). If the operator's fast vision model is
            # unreachable, the deeper 27B narrative tier is still vision-
            # capable and produces a correct (slower) describe.
            fallback_tiers = ["vision_fast", "vision"]
        elif tier == VERIFIER_TIER:
            # AD-1327: the verifier tier falls back to the chain the crew verifier used
            # before it existed: standard, then fast and deep. An unconfigured verifier
            # tier (no model) is skipped, so its request goes down the standard chain.
            verifier_first = [tier] if self._tier_configs[tier].get("model") else []
            fallback_tiers = [*verifier_first, "standard", *(t for t in _TIER_ORDER if t != "standard")]
        elif exact:
            fallback_tiers = [tier]
        else:
            fallback_tiers = [tier] + [t for t in _TIER_ORDER if t != tier]
        floor_filtered = False
        if floor is not None:
            # AD-1324: the floor only removes tiers; order is preserved.
            kept = [t for t in fallback_tiers if _floor_ok(t, floor)]
            floor_filtered = len(kept) != len(fallback_tiers)
            fallback_tiers = kept

        last_error = ""
        # BF-665: one refresh budget per shared endpoint generation. Sibling
        # tiers cannot rebuild the same observed generation twice.
        _refreshed_generations: set[tuple[str, int]] = set()
        stopped_endpoint_keys: set[str] = set()
        # BF-686: endpoint keys whose breaker refused this call outright, and
        # whether any tier got far enough to actually attempt transport. An
        # exhaustion where nothing was attempted is the BF-674 breaker doing
        # exactly its job, not a new fault.
        breaker_refused_keys: set[str] = set()
        attempted_transport = False
        # BF-886 A-1: tiers the cost ceiling refused. When it refused every
        # tier of the chain, the exhaustion is a budget decision, not an outage.
        ceiling_refusals = 0
        floor_refusals = 0
        exact_refusals = 0
        route_faults = 0
        # AD-1351: a crew profile's model is one attempt in front of the chain; what follows is the ship's own chain.
        attempts = [(t, False) for t in fallback_tiers]
        if crew is not None and own_model:
            attempts.insert(0, (crew[1].requested_tier, True))
        for attempt_tier, own in attempts:
            tc = self._tier_configs.get(attempt_tier, self._tier_configs["standard"])
            endpoint_key = self._client_key(attempt_tier)
            if endpoint_key in stopped_endpoint_keys:
                continue
            # AD-463: ModelRouter override (caller-optional; absent = existing path)
            try:
                # AD-1324 amendment 2: the served tier is a local read with the route, before any await.
                if own:
                    _override, _served = own_model, attempt_tier
                elif exact:
                    _override, _served = self._resolve_route_for_tier(
                        attempt_tier, min_tier=floor, correlation=correlation, exact_tier=True,
                    )
                elif attempt_tier == VERIFIER_TIER:
                    # AD-1327: the verifier attempt is served by the verifier model or refused
                    # (TierExactExclusion skips it); the router never substitutes a crew tier's
                    # model on the verifier endpoint, and the cost ceiling still applies.
                    _override, _served = self._resolve_route_for_tier(attempt_tier, exact_tier=True)
                elif floor is None and correlation is None:
                    _override = self._resolve_model_for_tier(attempt_tier)
                    _served = attempt_tier if getattr(self, "model_router", None) is None else None
                else:
                    _override, _served = self._resolve_route_for_tier(
                        attempt_tier, min_tier=floor, correlation=correlation,
                    )
            except TierRouteFault as exc:
                # AD-1324 amendment 2: the route could not be verified, so nothing is sent for this
                # attempt and the configured model is not tried in its place.
                last_error = str(exc)
                route_faults += 1
                continue
            except TierExactExclusion as exc:
                last_error = str(exc)
                exact_refusals += 1
                continue
            except TierFloorExclusion as exc:
                # AD-1324: no admissible model at or above the floor for this
                # attempt: nothing is sent, and no lower tier is substituted.
                last_error = str(exc)
                floor_refusals += 1
                continue
            except CostCeilingExclusion as exc:
                # BF-886: the operator's cost ceiling excludes this tier's
                # model, so the attempt is unavailable: nothing is sent and the
                # existing fallback chain continues. The router has already
                # logged the choice and emitted MODEL_FALLBACK.
                last_error = str(exc)
                ceiling_refusals += 1
                continue
            model = _override or tc["model"]
            api_format = tc.get("api_format", "openai")
            tier_timeout = tc["timeout"]

            # Skip tiers known to be unreachable at boot
            if self._tier_status.get(attempt_tier) is False and attempt_tier != tier:
                continue

            # Apply tier-level sampling defaults (caller override wins)
            effective_temp = request.temperature
            if effective_temp == 0.0 and tc.get("temperature") is not None:
                effective_temp = tc["temperature"]

            effective_top_p = request.top_p
            if effective_top_p is None and tc.get("top_p") is not None:
                effective_top_p = tc["top_p"]

            # Per-tier max_tokens override (tier-level wins over the
            # request default; explicit caller overrides via
            # LLMRequest.max_tokens still beat the tier override because
            # they are non-default). Thinking models (qwen3.6, etc.) need
            # generous budgets so the reasoning trace doesn't starve the
            # final answer.
            effective_max_tokens = request.max_tokens
            if effective_max_tokens == 2048 and tc.get("max_tokens") is not None:
                effective_max_tokens = tc["max_tokens"]

            # AD-835: per-tier system-prompt suffix follows the ATTEMPT tier
            # (the suffix that ships is the one for the tier that actually
            # serves the request during fallback). None = no-op. Resolved
            # here where the tier config is in scope and threaded down — the
            # transport layer never reads global tier state (DIP).
            effective_system_suffix = tc.get("system_prompt_suffix")

            stop_endpoint_fallback = False
            async with self._endpoint_permit(
                attempt_tier,
                respect_cooldown=True,
            ) as endpoint_admission:
                if not endpoint_admission.allowed:
                    last_error = (
                        "LLM endpoint background cooldown active for "
                        f"{endpoint_admission.cooldown_remaining_seconds:.1f}s "
                        f"at {self._client_key(attempt_tier)}"
                    )
                    breaker_refused_keys.add(endpoint_key)  # BF-686
                    continue
                attempted_transport = True  # BF-686
                # AD-617: Inner retry loop for 429 backpressure (stays on same tier)
                _max_429_retries = 5
                for _429_attempt in range(_max_429_retries):
                    try:
                        async with self._client_lease(attempt_tier) as lease:
                            response = await self._call_api(
                                request, model, lease.client, api_format=api_format,
                                timeout=tier_timeout,
                                effective_temp=effective_temp,
                                effective_top_p=effective_top_p,
                                effective_max_tokens=effective_max_tokens,
                                effective_system_suffix=effective_system_suffix,
                            )
                            observed_client_key = lease.client_key
                            observed_generation = lease.generation
                        # BF-612: empty-content 200 → recycle the socket and retry
                        # once on this tier. A degraded keep-alive connection to the
                        # proxy returns HTTP 200 with empty content (no error, so the
                        # transport raises nothing). The pooled socket is bound to a
                        # rotated-out upstream session and never self-heals under
                        # continuous load — the failure a proxy restart "fixes". A
                        # fresh socket reproduces that fix in-process. Guarded to one
                        # refresh per tier per call so a genuinely empty upstream
                        # (or a tool-only / multimodal response that legitimately has
                        # no text) does not spin: tool-call replies carry
                        # ``content_blocks`` and are never treated as empty here.
                        if (
                            not response.content
                            and not response.content_blocks
                            and not response.error
                            and api_format != "ollama"
                        ):
                            refresh_budget = (
                                observed_client_key,
                                observed_generation,
                            )
                            if refresh_budget not in _refreshed_generations:
                                _refreshed_generations.add(refresh_budget)
                                prompt_tokens_valid = (
                                    type(response.prompt_tokens) is int and response.prompt_tokens >= 0
                                )
                                logger.warning(
                                    "BF-612: empty content from tier=%s (model=%s, "
                                    "prompt_tokens=%d, prompt_tokens_valid=%s) — recycling connection pool and "
                                    "retrying once on a fresh socket",
                                    attempt_tier, model,
                                    response.prompt_tokens if prompt_tokens_valid else 0,
                                    prompt_tokens_valid,
                                )
                                # BF-654: de-sync a synchronized empty-200 herd so
                                # retries do not hit the proxy in lockstep. E remains
                                # held, but no client generation is leased here.
                                if self._endpoint_semaphores:
                                    await asyncio.sleep(
                                        random.uniform(
                                            0.0,
                                            self._endpoint_failopen_jitter_seconds,
                                        )
                                    )
                                await self._refresh_client(
                                    attempt_tier,
                                    observed_generation=observed_generation,
                                )
                                async with self._client_lease(attempt_tier) as retry_lease:
                                    if retry_lease.generation != observed_generation:
                                        response = await self._call_api(
                                            request,
                                            model,
                                            retry_lease.client,
                                            api_format=api_format,
                                            timeout=tier_timeout,
                                            effective_temp=effective_temp,
                                            effective_top_p=effective_top_p,
                                            effective_max_tokens=effective_max_tokens,
                                            effective_system_suffix=effective_system_suffix,
                                        )
                                        if response.content:
                                            logger.info(
                                                "BF-612: tier=%s recovered after "
                                                "connection pool recycle (model=%s)",
                                                attempt_tier,
                                                model,
                                            )
                        if (
                            not response.content
                            and not response.content_blocks
                            and not response.error
                            and (own or api_format != "ollama")  # AD-1351: an empty reply of hers is no answer
                        ):
                            stop_endpoint_fallback = (
                                await self._record_endpoint_failure(
                                    attempt_tier,
                                    endpoint_admission,
                                    count_when_closed=not own,
                                )
                            )
                            last_error = (
                                "Persistent empty LLM response for "
                                f"tier={attempt_tier} model={model}"
                            )
                            self._count_tier_failure(attempt_tier, own=own)
                            logger.warning(
                                "%s (consecutive_failures=%d/%d); "
                                "attempting the existing fallback chain",
                                last_error,
                                self._consecutive_failures[attempt_tier],
                                self._UNREACHABLE_THRESHOLD,
                            )
                            break
                        if response.error:
                            last_error = (
                                "LLM response error for "
                                f"tier={attempt_tier} model={model}: "
                                f"{response.error}"
                            )
                            stop_endpoint_fallback = (
                                await self._record_endpoint_failure(
                                    attempt_tier,
                                    endpoint_admission,
                                    count_when_closed=False,
                                )
                            )
                            self._count_tier_failure(attempt_tier, own=own)
                            logger.warning(
                                "LLM response error (tier=%s, model=%s, consecutive_failures=%d/%d); attempting "
                                "the existing fallback chain",
                                attempt_tier, model,
                                self._consecutive_failures[attempt_tier],
                                self._UNREACHABLE_THRESHOLD,
                            )
                            break
                        # Cache successful non-empty responses (keyed by original
                        # tier + prompt + system instructions). BF-272: empty content is
                        # never cached — it poisons all future calls with the same
                        # cache key. Multimodal requests carry their content in
                        # ``messages`` not ``prompt``, so they share a degenerate
                        # cache key ('vision:hash("")') and would always collide.
                        # The multimodal-skip below handles that lookup-side; this
                        # write-side guard catches any tier that returns empty.
                        # AD-1327: the tier whose attempt answered (its endpoint and route), on the
                        # returned response and the cached entry, so a replay still says who answered.
                        response = replace(response, answered_tier=attempt_tier)
                        if request.messages is None and response.content:
                            cache_key = self._cache_key(tier, request.prompt, request.system_prompt, own_model)
                            # Provenance is the tier whose model SERVED THIS request, read with its
                            # route (never shared client state); None when a wired router did not say.
                            _cache_put(self, cache_key, response, _served)
                        # BF-240: Dwell-time recovery — track consecutive successes
                        await self._record_endpoint_success(
                            attempt_tier,
                            endpoint_admission,
                        )
                        if crew is not None:
                            crew[0].report_answer(
                                crew[1], own=own, correlation=correlation, min_tier=floor, sent_model=model,
                                answered_tier=attempt_tier, answered_model=response.answered_model,
                            )
                        if own:
                            # AD-1351: her model's answer does not show that the tier's own model is well.
                            self._consecutive_429s[attempt_tier] = 0
                            return response
                        prev_failures = self._consecutive_failures[attempt_tier]
                        self._consecutive_successes[attempt_tier] += 1
                        self._last_success[attempt_tier] = time.monotonic()
                        self._consecutive_429s[attempt_tier] = 0  # AD-617: Reset 429 backoff

                        if self._consecutive_successes[attempt_tier] >= self._min_consecutive_healthy:
                            self._consecutive_failures[attempt_tier] = 0
                            if prev_failures > 0:
                                logger.info(
                                    "LLM tier %s recovered after %d consecutive failures "
                                    "(dwell: %d consecutive healthy, threshold: %d, model=%s)",
                                    attempt_tier, prev_failures,
                                    self._consecutive_successes[attempt_tier],
                                    self._min_consecutive_healthy, model,
                                )
                        elif prev_failures > 0:
                            logger.debug(
                                "LLM tier %s healthy check %d/%d (model=%s)",
                                attempt_tier,
                                self._consecutive_successes[attempt_tier],
                                self._min_consecutive_healthy, model,
                            )
                        if attempt_tier != tier:
                            logger.info(
                                "LLM tier fallback: %s → %s (model=%s)",
                                tier, attempt_tier, model,
                            )
                        return response
                    except httpx.ConnectError:
                        last_error = f"LLM endpoint unreachable at {tc['base_url']}"
                        stop_endpoint_fallback = (
                            await self._record_endpoint_failure(
                                attempt_tier,
                                endpoint_admission,
                                count_when_closed=False,
                            )
                        )
                        self._count_tier_failure(attempt_tier, own=own)
                        logger.warning(
                            "%s (tier=%s, model=%s, consecutive_failures=%d/%d)",
                            last_error, attempt_tier, model,
                            self._consecutive_failures[attempt_tier],
                            self._UNREACHABLE_THRESHOLD,
                        )
                        break  # Move to next tier
                    except httpx.TimeoutException:
                        last_error = f"LLM request timed out after {tc['timeout']:.0f}s"
                        stop_endpoint_fallback = (
                            await self._record_endpoint_failure(
                                attempt_tier,
                                endpoint_admission,
                                count_when_closed=False,
                            )
                        )
                        self._count_tier_failure(attempt_tier, own=own)
                        logger.warning(
                            "%s (tier=%s, model=%s, consecutive_failures=%d/%d)",
                            last_error, attempt_tier, model,
                            self._consecutive_failures[attempt_tier],
                            self._UNREACHABLE_THRESHOLD,
                        )
                        break  # Move to next tier
                    except httpx.HTTPStatusError as e:
                        status_code = e.response.status_code
                        if status_code == 429:
                            # AD-617: Specific 429 handling with exponential backoff
                            retry_after = e.response.headers.get("Retry-After")
                            if retry_after:
                                try:
                                    wait = float(retry_after)
                                except ValueError:
                                    wait = 2.0
                            else:
                                # Exponential backoff: track consecutive 429s per tier
                                c429 = self._consecutive_429s.get(attempt_tier, 0) + 1
                                self._consecutive_429s[attempt_tier] = c429
                                wait = min(2 ** c429, 8.0)  # 2s, 4s, 8s, cap at 8

                            logger.warning(
                                "LLM endpoint returned 429 (tier=%s, wait=%.1fs); retrying within the existing limit",
                                attempt_tier, wait,
                            )
                            await asyncio.sleep(wait)
                            if _429_attempt == _max_429_retries - 1:
                                last_error = (
                                    "LLM endpoint remained rate limited after "
                                    f"{_max_429_retries} attempts"
                                )
                                stop_endpoint_fallback = (
                                    await self._record_endpoint_failure(
                                        attempt_tier,
                                        endpoint_admission,
                                        count_when_closed=False,
                                    )
                                )
                                break
                            # Don't count 429 as a tier failure — retry same tier
                            continue
                        else:
                            last_error = f"LLM endpoint returned HTTP {status_code}"
                            stop_endpoint_fallback = (
                                await self._record_endpoint_failure(
                                    attempt_tier,
                                    endpoint_admission,
                                    count_when_closed=False,
                                )
                            )
                            self._count_tier_failure(attempt_tier, own=own)
                            logger.warning(
                                "%s (tier=%s, model=%s, consecutive_failures=%d/%d); "
                                "attempting the existing fallback chain",
                                last_error, attempt_tier, model,
                                self._consecutive_failures[attempt_tier],
                                self._UNREACHABLE_THRESHOLD,
                            )
                            break  # Move to next tier
                    except Exception as e:
                        last_error = f"{type(e).__name__}: {e}"
                        stop_endpoint_fallback = (
                            await self._record_endpoint_failure(
                                attempt_tier,
                                endpoint_admission,
                                count_when_closed=False,
                            )
                        )
                        self._count_tier_failure(attempt_tier, own=own)
                        logger.warning(
                            "LLM call failed (tier=%s, model=%s, consecutive_failures=%d/%d, exception_type=%s); "
                            "attempting the existing fallback chain",
                            attempt_tier, model,
                            self._consecutive_failures[attempt_tier],
                            self._UNREACHABLE_THRESHOLD,
                            type(e).__name__,
                        )
                        break  # Move to next tier

            if stop_endpoint_fallback:
                stopped_endpoint_keys.add(endpoint_key)

        # Try cache (keyed by original tier).
        # BF-272: multimodal requests bypass the cache — their content lives
        # in ``messages``, not ``prompt``, so the (tier, hash(prompt)) key is
        # degenerate ('vision:hash("")') and collisions cause cross-image
        # response poisoning.
        if request.messages is None:
            cache_key = self._cache_key(tier, request.prompt, request.system_prompt, own_model)
            cached = _cache_get(self, cache_key, floor=floor, exact=exact_tier)
            if cached is not None:
                if crew is not None:
                    crew[0].report_cached(crew[1], cached, correlation=correlation, min_tier=floor)
                logger.debug("Using cached LLM response for request %s", request.id[:8])
                return LLMResponse(
                    content=cached.content,
                    model=cached.model,
                    answered_tier=cached.answered_tier,
                    answered_model=cached.answered_model,
                    applied_system_suffix=cached.applied_system_suffix,  # BF-922: what the answering attempt appended
                    tier=tier,
                    tokens_used=cached.tokens_used,
                    cached=True,
                    request_id=request.id,
                )

        if route_faults and (floor is not None or exact):
            # AD-1324 amendment 2: a route that could not be verified is an infrastructure fault,
            # not a floor shortfall; nothing was sent for it and no other model stands in.
            logger.warning(
                "AD-1324: the model route for request %s could not be verified (%s); "
                "nothing was sent for it and no other model was substituted",
                request.id[:8], last_error or "route fault",
            )
            return LLMResponse(
                content="", model="", tier=tier, error="tier route unverifiable",
                error_kind="tier_route_unverifiable", refusal_cause="route_unverifiable",
                request_id=request.id,
            )

        # AD-1324: nothing at or above the stakes floor answered, and no transport
        # was attempted or breaker-refused: the floor, not an outage, is the cause.
        if (
            floor is not None
            and (floor_filtered or floor_refusals or exact_refusals or ceiling_refusals)
            and not attempted_transport and not breaker_refused_keys
        ):
            logger.warning(
                "AD-1324: no model at or above the '%s' stakes floor is available for request %s "
                "(%s); nothing was sent and no lower tier was substituted",
                floor, request.id[:8], last_error or "no tier left after the floor",
            )
            return LLMResponse(
                content="", model="", tier=tier, error="tier floor unmet",
                error_kind="tier_floor_unmet", request_id=request.id,
                refusal_cause=(
                    "floor_unmet" if (floor_filtered or floor_refusals or not (exact_refusals or ceiling_refusals))
                    else "exact_unavailable" if exact_refusals else "ceiling"
                ),
            )

        if exact:
            # AD-1324 amendment 1: the chosen tier could not serve (transport, breaker, 5xx, or no
            # model, with no stakes floor to blame). No other tier is tried; the caller refuses.
            logger.warning(
                "AD-1324: exact tier '%s' could not serve request %s (%s); no other tier was tried",
                tier, request.id[:8], last_error or "no response",
            )
            return LLMResponse(
                content="", model="", tier=tier, error="tier unavailable",
                error_kind="tier_unavailable", refusal_cause="exact_unavailable", request_id=request.id,
            )

        # Final fallback: error response
        # BF-686: severity follows attribution, not outcome. When no tier ever
        # reached transport because the BF-674 breaker refused every one, this
        # exhaustion *is* the breaker working — the endpoint condition was
        # already reported in full when the cooldown opened, and repeating it
        # per call says nothing new. On the reference vessel that produced
        # 2,025 ERROR lines describing 19 endpoint events (a ~107:1
        # amplification) which drowned every other ERROR in the log, including
        # the ones worth reading.
        #
        # Reported once per breaker epoch rather than suppressed outright: the
        # epoch already exists on ``_EndpointFailureState`` and increments on
        # each new cooldown, so it bounds the volume at one line per real
        # event while keeping every distinct outage visible. Anything that
        # actually attempted transport and failed keeps ERROR.
        if breaker_refused_keys and not attempted_transport:
            self._report_breaker_suppressed_exhaustion(
                breaker_refused_keys, request.id[:8], last_error,
            )
        elif ceiling_refusals == len(fallback_tiers) and not attempted_transport:
            # BF-886 A-1: the cost ceiling refused every tier this call could
            # use, so nothing was sent and no endpoint failed. The router
            # reported each refusal (the first at WARNING) and wiring logged
            # each such tier at ERROR, so the call itself adds DEBUG only.
            logger.debug(
                "BF-886: request %s refused by the model routing cost ceiling on "
                "every tier it could use (%s); no request was sent",
                request.id[:8], last_error,
            )
        else:
            logger.error("All LLM tiers unavailable and no cached response for request %s", request.id[:8])
        return LLMResponse(
            content="",
            model="",
            tier=tier,
            error=f"All LLM tiers unavailable ({last_error})",
            request_id=request.id,
        )

    def _report_breaker_suppressed_exhaustion(
        self,
        endpoint_keys: set[str],
        request_id: str,
        last_error: str,
    ) -> None:
        """BF-686: log one WARNING per breaker epoch, DEBUG for the rest.

        The first call refused by a given cooldown carries the WARNING and the
        running suppressed count; every later call in that same epoch is DEBUG.
        A new cooldown bumps the epoch and earns a fresh line, so the operator
        sees one entry per outage instead of one per queued background call.

        Never raises: this sits on the honest-degrade path, and a failure to
        *describe* an outage must not become a second outage.
        """
        try:
            # BF-686: defensive reads. Several suites build this client
            # bypassing ``__init__`` (``object.__new__``), so new instance
            # attributes are absent there. Same idiom as the BF-241
            # ``_knowledge_edges`` read — a diagnostics counter must not be the
            # thing that breaks a client that is otherwise fine.
            self._breaker_suppressed_exhaustions = (
                getattr(self, "_breaker_suppressed_exhaustions", 0) + 1
            )
            reported = getattr(self, "_reported_exhaustion_epochs", None)
            if not isinstance(reported, dict):
                reported = {}
                self._reported_exhaustion_epochs = reported
            states = getattr(self, "_endpoint_failure_states", {}) or {}
            newly_reported: list[str] = []
            for key in sorted(endpoint_keys):
                state = states.get(key)
                epoch = state.epoch if state is not None else -1
                if reported.get(key) != epoch:
                    reported[key] = epoch
                    newly_reported.append(f"{key}@epoch{epoch}")
            if newly_reported:
                logger.warning(
                    "BF-674 breaker is refusing background LLM calls at %s; "
                    "callers honest-degrade until the endpoint recovers. "
                    "Further refusals in this epoch log at DEBUG "
                    "(%d suppressed since start). Last: %s",
                    ", ".join(newly_reported),
                    self._breaker_suppressed_exhaustions,
                    last_error,
                )
            else:
                logger.debug(
                    "BF-674 breaker refused request %s (%s)",
                    request_id, last_error,
                )
        except Exception:  # pragma: no cover - diagnostics must not escalate
            logger.debug(
                "BF-686: failed to report a breaker-suppressed exhaustion",
                exc_info=True,
            )

    async def _call_api(
        self, request: LLMRequest, model: str, client: httpx.AsyncClient,
        *, api_format: str = "openai", timeout: float = 30.0,
        effective_temp: float | None = None, effective_top_p: float | None = None,
        effective_max_tokens: int | None = None,
        effective_system_suffix: str | None = None,
    ) -> LLMResponse:
        """Make the actual API call, routing by api_format."""
        if api_format == "ollama":
            return await self._call_ollama_native(
                request, model, client, timeout=timeout,
                effective_temp=effective_temp, effective_top_p=effective_top_p,
                effective_max_tokens=effective_max_tokens,
            )
        return await self._call_openai(
            request, model, client, timeout=timeout,
            effective_temp=effective_temp, effective_top_p=effective_top_p,
            effective_max_tokens=effective_max_tokens,
            effective_system_suffix=effective_system_suffix,
        )

    def set_admission(self, service: AdmissionService | None) -> None:
        """AD-1346 M3d3a: late-bind the shadow admission service whose sink check ``complete`` makes first; None checks nothing.

        The runtime passes the service it built, or None when ``admission.shadow_enabled`` is false or the service was
        not built. The check blocks nothing and changes no request or response.
        """
        self._admission = service

    def set_attachment_store(self, store: AttachmentStore | None) -> None:
        """AD-731: deferred setter for the AttachmentStore.

        Used when the LLM client is constructed before the runtime exists
        (the LLM client is created during ``_create_llm_client`` and the
        runtime is built afterwards). Passing ``None`` disables ref
        resolution (no-op pass-through).
        """
        self._attachment_store = store

    async def _resolve_attachment_refs_for_openai(
        self, messages: list[dict]
    ) -> list[dict]:
        """AD-731 + BF-268: resolve ``attachment_ref`` source blocks to the
        OpenAI chat-completions vision shape (``image_url`` + data URL) just
        before the HTTP POST.

        Walks each message's ``content`` array. For each image content block
        whose ``source.type == "attachment_ref"``, reads bytes from
        ``self._attachment_store`` and replaces the block with an
        ``{"type": "image_url", "image_url": {"url": "data:<mime>;base64,..."}}``
        block. Other blocks pass through unchanged.

        BF-268 (2026-05-11): originally emitted Anthropic ``source.base64``
        shape, which the Copilot proxy silently dropped (proxy speaks OpenAI
        chat-completions). Adaptation belongs at the vendor boundary — this
        method targets OpenAI-compatible endpoints by name.

        Tier-2 log-and-degrade: a missing attachment is replaced with a
        ``failed_to_load`` text marker and a warning is logged. Never raises.

        Returns a NEW messages list — does not mutate the input.

        No-op when ``self._attachment_store is None`` (returns the input as-is).
        """
        if self._attachment_store is None:
            return messages
        import base64
        resolved_messages: list[dict] = []
        resolved_count = 0
        for msg in messages:
            content = msg.get("content")
            if not isinstance(content, list):
                resolved_messages.append(msg)
                continue
            new_content: list[dict] = []
            for block in content:
                if (
                    isinstance(block, dict)
                    and block.get("type") == "image"
                    and isinstance(block.get("source"), dict)
                    and block["source"].get("type") == "attachment_ref"
                ):
                    sha = block["source"].get("sha256", "")
                    mime = block["source"].get("media_type", "")
                    try:
                        blob = await self._attachment_store.read(sha)
                        # BF-268: emit OpenAI chat-completions vision shape
                        # (image_url + data URL), NOT Anthropic source.base64.
                        # _call_openai targets OpenAI-compatible endpoints
                        # (Copilot proxy, Ollama OpenAI compat, OpenAI proper).
                        # The Copilot proxy silently dropped the Anthropic-
                        # shape block, the model saw text only, and the agent
                        # returned (no response). Anthropic-native callers
                        # that want the source.base64 shape live behind a
                        # different transport — adaptation belongs at the
                        # vendor boundary, not on the bus (AD-731 invariant).
                        data_url = (
                            f"data:{mime};base64,"
                            + base64.b64encode(blob).decode("ascii")
                        )
                        new_content.append({
                            "type": "image_url",
                            "image_url": {"url": data_url},
                        })
                        resolved_count += 1
                    except FileNotFoundError:
                        logger.warning(
                            "AD-731: attachment_ref %s not found in store; "
                            "replacing image block with failed_to_load text marker",
                            sha[:16],
                        )
                        new_content.append({
                            "type": "text",
                            "text": (
                                f'<ATTACHMENT id="{sha}" mime="{mime}" '
                                f'note="failed_to_load_at_dereference" />'
                            ),
                        })
                else:
                    new_content.append(block)
            resolved_messages.append({**msg, "content": new_content})
        if resolved_count:
            logger.info(
                "AD-731: resolved %d attachment_ref(s) to base64 for LLM call",
                resolved_count,
            )
        return resolved_messages

    async def _call_openai(
        self, request: LLMRequest, model: str, client: httpx.AsyncClient,
        *, timeout: float = 30.0,
        effective_temp: float | None = None, effective_top_p: float | None = None,
        effective_max_tokens: int | None = None,
        effective_system_suffix: str | None = None,
    ) -> LLMResponse:
        """OpenAI-compatible chat/completions call.

        AD-835 (Wave 202): ``effective_system_suffix`` is the per-tier
        system-prompt adaptation hook. It is resolved at the call site from
        the ATTEMPT tier's config and threaded down — this method never
        reads global tier state (Dependency Inversion). When non-empty, the
        suffix is appended to the composed system message only; None/empty
        leaves the payload byte-identical to pre-AD-835 behaviour.

        AD-835b forward marker: per-tier *tool-format* remapping (e.g. a
        tier that wants Anthropic-shape tool blocks instead of OpenAI
        ``tools``/``tool_choice``) is the planned extension. It will hook the
        SAME ``tc``-threaded path — a new ``effective_*`` parameter resolved
        at the call site and passed in here — NOT a new global lookup. Keep
        adaptation flowing through the call-site tier config so the transport
        stays a pure function of its arguments.
        """
        if effective_temp is None:
            effective_temp = request.temperature
        if effective_max_tokens is None:
            effective_max_tokens = request.max_tokens
        # AD-720d (Wave 139): multimodal turns provide a pre-built ``messages``
        # array; when present, skip the prompt-shape synthesis below.
        if request.messages is not None:
            messages = list(request.messages)
            # AD-731: resolve attachment_ref source blocks to base64 just
            # before the HTTP POST. No-op when attachment_store is unwired
            # (e.g., unit tests constructing OpenAICompatibleClient directly).
            messages = await self._resolve_attachment_refs_for_openai(messages)
            if request.system_prompt and not (messages and messages[0].get("role") == "system"):
                messages.insert(0, {"role": "system", "content": request.system_prompt})
        else:
            messages = []
            if request.system_prompt:
                messages.append({"role": "system", "content": request.system_prompt})
            messages.append({"role": "user", "content": request.prompt})

        # AD-835: append the per-tier system-prompt suffix to the composed
        # system message only — never to user or tool messages. Applies to
        # BOTH the pre-built ``request.messages`` branch and the prompt-
        # synthesis ``else`` branch above (both converge on ``messages``).
        # When no system message exists, the suffix becomes a fresh system
        # message at the head. Replaces (does not mutate) ``messages[0]`` so
        # the caller's original message dicts are never altered.
        # BF-922 (#1639): what this call appended, reported on the response (``applied_system_suffix``)
        # so a caller can ground on the text the answering attempt was sent; "" when nothing was.
        applied_suffix = ""
        if effective_system_suffix:
            applied_suffix = effective_system_suffix
            if messages and messages[0].get("role") == "system":
                base = messages[0].get("content")
                if isinstance(base, str):
                    messages[0] = {
                        **messages[0],
                        "content": f"{base}\n\n{effective_system_suffix}",
                    }
                elif isinstance(base, list):
                    messages[0] = {
                        **messages[0],
                        "content": [*base, {"type": "text", "text": effective_system_suffix}],
                    }
                else:
                    applied_suffix = ""  # a system message of no known shape is sent unchanged
            else:
                messages.insert(0, {"role": "system", "content": effective_system_suffix})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": effective_temp,
            "max_tokens": effective_max_tokens,
        }
        if effective_top_p is not None:
            payload["top_p"] = effective_top_p

        # AD-543: Forward tools + tool_choice when caller requested tool-aware completion.
        if request.tools is not None:
            payload["tools"] = request.tools
            payload["tool_choice"] = request.tool_choice

        logger.debug(
            "LLM request (openai): model=%s messages=%d tools=%d; sending completion request",
            model, len(messages), len(request.tools or ()),
        )

        resp = await client.post("chat/completions", json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()

        mark_shown(messages)  # AD-1302 S1: the history this endpoint took
        logger.debug("LLM response (openai): model=%s; parsing completion", model)

        message = data["choices"][0]["message"]
        content = message.get("content") or ""

        # Some models (e.g. qwen3 via Ollama's OpenAI compat) put output
        # in a "reasoning" field when content is empty.  Fall back to it
        # so callers still receive usable text.
        if not content and message.get("reasoning"):
            logger.debug("content empty, falling back to reasoning field")
            content = message["reasoning"]

        # AD-543: Parse tool_calls into ContentBlock list when tools were active.
        content_blocks_list: list = []
        stop_reason_value = data["choices"][0].get("finish_reason", "stop") or "stop"
        if request.tools is not None:
            from probos.cognitive.swe_harness.tool_call import (
                TextBlock,
                ToolCallRequest,
                ToolUseBlock,
            )
            raw_tool_calls = message.get("tool_calls") or []
            if content:
                content_blocks_list.append(TextBlock(text=content))
            for tc in raw_tool_calls:
                fn = tc.get("function", {}) or {}
                args_raw = fn.get("arguments", "{}")
                try:
                    args_parsed = (
                        json.loads(args_raw)
                        if isinstance(args_raw, str)
                        else (args_raw or {})
                    )
                except (ValueError, TypeError):
                    logger.warning(
                        "AD-543: Failed to parse tool_call.function.arguments; "
                        "treating as empty dict",
                    )
                    args_parsed = {}
                content_blocks_list.append(
                    ToolUseBlock(
                        tool_call=ToolCallRequest(
                            id=tc.get("id", uuid.uuid4().hex),
                            name=fn.get("name", ""),
                            arguments=args_parsed,
                        )
                    )
                )

        usage = data.get("usage", {})
        tokens_used = usage.get("total_tokens", 0)
        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)
        # BF-901: whether the reply carried a total at all; the counts above stay as reported.
        usage_reported = "total_tokens" in usage

        return LLMResponse(
            content=content,
            model=model,
            tier=request.tier or self.default_tier,
            tokens_used=tokens_used,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cached=False,
            request_id=request.id,
            content_blocks=content_blocks_list,
            stop_reason=stop_reason_value,
            answered_model=_echoed_model(data),
            usage_reported=usage_reported,
            applied_system_suffix=applied_suffix,
        )

    async def _call_ollama_native(
        self, request: LLMRequest, model: str, client: httpx.AsyncClient,
        *, timeout: float = 30.0,
        effective_temp: float | None = None, effective_top_p: float | None = None,
        effective_max_tokens: int | None = None,
    ) -> LLMResponse:
        """Native Ollama /api/chat call with think disabled."""
        if effective_temp is None:
            effective_temp = request.temperature
        if effective_max_tokens is None:
            effective_max_tokens = request.max_tokens
        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})

        payload: dict = {
            "model": model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": self._ollama_keep_alive,
        }
        if effective_max_tokens:
            payload.setdefault("options", {})["num_predict"] = effective_max_tokens
        if effective_temp is not None:
            payload.setdefault("options", {})["temperature"] = effective_temp
        if effective_top_p is not None:
            payload.setdefault("options", {})["top_p"] = effective_top_p

        logger.debug(
            "LLM request (ollama): model=%s messages=%d; sending completion request",
            model, len(messages),
        )

        resp = await client.post("api/chat", json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()

        mark_shown(messages)  # AD-1302 S1: the history Ollama took
        logger.debug("LLM response (ollama): model=%s; parsing completion", model)

        message = data.get("message", {})
        content = message.get("content") or ""

        prompt_tokens = data.get("prompt_eval_count", 0)
        completion_tokens = data.get("eval_count", 0)
        tokens_used = prompt_tokens + completion_tokens
        # BF-901: reported only when both counts are present (Ollama can omit ``prompt_eval_count``, for
        # example on a cached prompt prefix); the counts above stay as reported.
        usage_reported = "prompt_eval_count" in data and "eval_count" in data

        return LLMResponse(
            content=content,
            model=model,
            tier=request.tier or self.default_tier,
            tokens_used=tokens_used,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cached=False,
            request_id=request.id,
            answered_model=_echoed_model(data),
            usage_reported=usage_reported,
        )

    def tier_info(self) -> dict[str, dict]:
        """Return per-tier config for /model display.

        Returns {"fast": {"base_url": ..., "model": ..., "reachable": ...}, ...}
        """
        info = {}
        for tier in _LLM_TIERS:
            tc = self._tier_configs[tier]
            info[tier] = {
                "base_url": tc["base_url"],
                "model": tc["model"],
                "timeout": tc["timeout"],
                "api_format": tc.get("api_format", "openai"),
                "reachable": self._tier_status.get(tier),
                "temperature": tc.get("temperature"),
                "top_p": tc.get("top_p"),
            }
        return info

    def _endpoint_cooldown_remaining(self, tier: str) -> float:
        """Return cooldown telemetry without requiring a fully initialized client."""
        states = getattr(self, "_endpoint_failure_states", {})
        tier_configs = getattr(self, "_tier_configs", {})
        if tier not in tier_configs:
            return 0.0
        state = states.get(self._client_key(tier))
        if state is None:
            return 0.0
        return max(0.0, state.cooldown_until - time.monotonic())

    def get_health_status(self) -> dict[str, Any]:
        """BF-069: Return per-tier and overall LLM health status.

        Per-tier status:
        - "operational": 0 consecutive failures
        - "degraded": 1-2 consecutive failures
        - "unreachable": 3+ consecutive failures

        Overall status:
        - "operational": all tiers operational
        - "degraded": at least one tier operational, at least one not
        - "offline": all tiers unreachable
        """
        tiers: dict[str, dict[str, Any]] = {}
        for tier in _LLM_TIERS:
            failures = self._consecutive_failures.get(tier, 0)
            successes = self._consecutive_successes.get(tier, 0)
            if failures == 0:
                status = "operational"
            elif failures < self._UNREACHABLE_THRESHOLD:
                if successes > 0:
                    status = "recovering"  # BF-240: Has recent successes but hasn't met dwell threshold
                else:
                    status = "degraded"
                    # Note: only log when not recovering — a tier that flips
                    # degraded→recovering→degraded won't re-log. This is intentional:
                    # the recovering→degraded transition means successes reset, so the
                    # original degraded log from when failures first crossed threshold
                    # is still the relevant diagnostic entry.
                    logger.info(
                        "LLM tier %s degraded: %d consecutive failures (threshold=%d)",
                        tier, failures, self._UNREACHABLE_THRESHOLD,
                    )
            else:
                if successes > 0:
                    status = "recovering"  # BF-240: Unreachable but accumulating healthy checks
                else:
                    status = "unreachable"
                    logger.warning(
                        "LLM tier %s unreachable: %d consecutive failures (threshold=%d), "
                        "last_success=%.1fs ago, last_failure=%.1fs ago",
                        tier, failures, self._UNREACHABLE_THRESHOLD,
                        time.monotonic() - self._last_success.get(tier, 0) if self._last_success.get(tier) else -1,
                        time.monotonic() - self._last_failure.get(tier, 0) if self._last_failure.get(tier) else -1,
                    )
            tiers[tier] = {
                "status": status,
                "consecutive_failures": failures,
                "consecutive_successes": successes,  # BF-240
                "last_success": self._last_success.get(tier),
                "last_failure": self._last_failure.get(tier),
                "endpoint_cooldown_remaining_seconds": (
                    self._endpoint_cooldown_remaining(tier)
                ),
            }

        statuses = [t["status"] for t in tiers.values()]
        if all(s == "operational" for s in statuses):
            overall = "operational"
        elif all(s in ("unreachable", "offline") for s in statuses):
            overall = "offline"
        elif any(s == "recovering" for s in statuses):
            overall = "recovering"  # BF-240
        else:
            overall = "degraded"

        return {
            "tiers": tiers,
            "overall": overall,
            # BF-686: calls that honest-degraded because the BF-674 breaker was
            # open. These no longer emit one ERROR each, so the volume is
            # surfaced here instead of being lost with the log lines.
            # Defensive read: suites that bypass ``__init__`` still get a
            # well-formed health payload.
            "breaker_suppressed_exhaustions": getattr(
                self, "_breaker_suppressed_exhaustions", 0
            ),
        }

    async def close(self) -> None:
        """Drain pooled-client generations and cancel background tasks."""
        async with self._close_lock:
            if self._close_task is None:
                self._close_task = asyncio.create_task(
                    self._close_owned_clients(),
                    name="probos-llm-client-close",
                )
            close_task = self._close_task
        await self._await_cleanup_task(close_task)

    async def _close_owned_clients(self) -> None:
        """Close lease admission, drain borrowers, and release all ownership."""
        if self._closed:
            return
        await self.stop_health_probe()
        self._closing = True

        states = list(self._client_pool_states.items())
        for _, state in states:
            async with state.state_lock:
                state.closing = True

        for client_key, state in states:
            async with state.refresh_lock:
                async with state.state_lock:
                    current = self._clients.pop(client_key, None)
                    if current is not None:
                        existing = state.retired.get(state.generation)
                        if existing is not None and existing is not current:
                            raise RuntimeError(
                                "BF-665 close found conflicting current and retired "
                                f"clients for endpoint={client_key} "
                                f"generation={state.generation}"
                            )
                        state.retired[state.generation] = current
                    immediate_claims = self._claim_retired_locked(state)

            await self._drain_retired_claims(
                client_key,
                state,
                immediate_claims,
            )
            await state.borrowers_zero.wait()

            async with state.state_lock:
                final_claims = self._claim_retired_locked(state)
                outstanding_closes = list(state.retirement_closes.values())
            await self._drain_retired_claims(client_key, state, final_claims)
            for close_event in outstanding_closes:
                await close_event.wait()

            async with state.state_lock:
                if state.borrowers or state.retired or state.retirement_closes:
                    raise RuntimeError(
                        "BF-665 close retained client ownership for "
                        f"endpoint={client_key}: borrowers={state.borrowers} "
                        f"retired={list(state.retired)} "
                        f"closing={list(state.retirement_closes)}"
                    )
                state.closed = True

        self._closed = True


class MockLLMClient(BaseLLMClient):
    """Deterministic mock LLM client for testing.

    Returns canned responses based on input pattern matching.
    Patterns are checked in order; first match wins.
    """

    def __init__(self) -> None:
        self._patterns: list[tuple[str, str]] = []
        self._call_log: list[LLMRequest] = []
        self._default_response: str = '{"intents": []}'
        # AD-543: Scripted ContentBlock sequences for tool-aware tests.
        self._scripted_content_blocks: list[list] = []
        self._register_defaults()

    def script_content_blocks(self, blocks: list) -> None:
        """AD-543: Queue a scripted ContentBlock-list response for the next complete() call.

        Tests call this before invoking a code path that issues a tool-aware
        LLMRequest. The next complete() call returns content_blocks=blocks.
        Calls beyond the queue length fall back to the existing scripted/default
        text response.
        """
        self._scripted_content_blocks.append(list(blocks))

    def get_health_status(self) -> dict[str, Any]:
        """BF-108: Report honestly — MockLLMClient has no real LLM.

        AD-732: vision tier is reported as 'operational' so test scaffolding
        that constructs MockLLMClient passes the vision-path operational
        check. The text tiers remain 'offline' (BF-108 invariant).
        """
        tiers: dict[str, dict[str, Any]] = {
            t: {"status": "offline", "consecutive_failures": 0,
                "last_success": None, "last_failure": None}
            for t in ("fast", "standard", "deep")
        }
        tiers["vision"] = {
            "status": "operational", "consecutive_failures": 0,
            "last_success": None, "last_failure": None,
        }
        return {"tiers": tiers, "overall": "mock"}

    def _register_defaults(self) -> None:
        """Register default pattern → response mappings.

        Order matters — first match wins. New expansion patterns
        are registered before read/write to avoid false matches
        (e.g., "what files are in /tmp" matching read_file).
        """

        # --- Expansion agent patterns (registered first) ---

        # --- Introspection patterns (before expansion to catch NL queries) ---

        # explain_last
        self.add_pattern(
            r"what (?:just )?happened|explain.*(last|previous)|what did you (?:just )?do",
            self._make_explain_last_response,
        )

        # system_health
        self.add_pattern(
            r"how healthy|system (?:health|status)|are you ok",
            self._make_system_health_response,
        )

        # agent_info
        self.add_pattern(
            r"tell me about (.+) agents?|info.*(agent|file_reader|file_writer)",
            self._make_agent_info_response,
        )

        # why
        self.add_pattern(
            r"why did you|why.*(choose|pick|use|select)",
            self._make_why_response,
        )

        # introspect_memory
        self.add_pattern(
            r"do you have memory|memory status|how many.*remember|episodic|introspect.*memory",
            self._make_introspect_memory_response,
        )

        # introspect_system
        self.add_pattern(
            r"introspect.*system|system overview|describe.*system|how is the system",
            self._make_introspect_system_response,
        )

        # system_anomalies
        self.add_pattern(
            r"anomal|system anomal|are there any anomalies|detect.*anomal",
            self._make_system_anomalies_response,
        )

        # emergent_patterns
        self.add_pattern(
            r"emergent|show emergent|emergent pattern|cooperation cluster|tc_n",
            self._make_emergent_patterns_response,
        )

        # search_knowledge
        self.add_pattern(
            r"search (?:for|knowledge|across)|find in knowledge|what do you know about",
            self._make_search_knowledge_response,
        )

        # --- Bundled agent patterns (AD-252, registered last to avoid shadowing) ---

        # web_search
        self.add_pattern(
            r"search (?:the )?web (?:for )?|google|duckduckgo|look up online",
            self._make_web_search_response,
        )

        # read_page
        self.add_pattern(
            r"read (?:this )?(?:web ?)?page|summarize (?:this )?url|open (?:this )?link",
            self._make_read_page_response,
        )

        # get_weather
        self.add_pattern(
            r"weather (?:in|for|at)|what.s the weather|temperature (?:in|at)",
            self._make_get_weather_response,
        )

        # get_news
        self.add_pattern(
            r"news|headlines|current events|what.s happening",
            self._make_get_news_response,
        )

        # translate_text
        self.add_pattern(
            r"translate|translation|in (?:spanish|french|german|chinese|japanese)",
            self._make_translate_response,
        )

        # summarize_text
        self.add_pattern(
            r"summarize|summary|tldr|tl;dr|give me (?:the )?gist",
            self._make_summarize_response,
        )

        # calculate
        self.add_pattern(
            r"calculate|compute|what is \d|how much is|convert \d|math",
            self._make_calculate_response,
        )

        # manage_todo
        self.add_pattern(
            r"todo|to-do|task list|add.* to (?:my )?list",
            self._make_manage_todo_response,
        )

        # manage_notes
        self.add_pattern(
            r"(?:save|take|write|create|find|search) (?:a )?note|my notes",
            self._make_manage_notes_response,
        )

        # manage_schedule
        self.add_pattern(
            r"remind(?:er| me)|(?:set|create) (?:a )?reminder|schedule|(?:my )?calendar|upcoming|what.s (?:coming )?up",
            self._make_manage_schedule_response,
        )

        # HTTP fetch — must be before read_file (both can match URLs)
        self.add_pattern(
            r"fetch\s+(https?://[\w./\-:?&=%]+)",
            self._make_http_fetch_response,
        )

        # Run shell command
        self.add_pattern(
            r"run\s+(?:the\s+)?(?:command|cmd)\s+(.+)",
            self._make_run_command_response,
        )

        # Search files — must be before list_directory (both use paths)
        self.add_pattern(
            r"(?:find|search)\s+.*?files?\s+.*?((?:/|[A-Za-z]:\\)[\w./\\\-]+)",
            self._make_search_files_response,
        )

        # List directory — must be before read_file
        self.add_pattern(
            r"(?:list|what\s+files|files\s+in|what(?:'s|\s+is)\s+in)\s+.*?((?:/|[A-Za-z]:\\)[\w./\\\-]+)",
            self._make_list_directory_response,
        )

        # --- Original patterns ---

        # Single read_file intent
        self.add_pattern(
            r"read.*file.*((?:/|[A-Za-z]:\\)[\w./\\]+)",
            self._make_read_response,
        )

        # Multiple file reads (parallel)
        self.add_pattern(
            r"read.*(?:/|[A-Za-z]:\\)[\w./\\]+.*and.*(?:/|[A-Za-z]:\\)[\w./\\]+",
            self._make_parallel_read_response,
        )

        # Write file intent
        self.add_pattern(
            r"write.*(?:to|into)\s+((?:/|[A-Za-z]:\\)[\w./\\]+)",
            self._make_write_response,
        )

    def add_pattern(self, pattern: str, handler: Any) -> None:
        """Register a regex pattern with a handler (string or callable)."""
        self._patterns.append((pattern, handler))

    def set_default_response(self, response: str) -> None:
        """Set the response for unmatched inputs."""
        self._default_response = response

    async def complete(self, request: LLMRequest, *, priority: Priority = Priority.NORMAL) -> LLMResponse:
        """Match input against patterns and return canned response."""
        self._call_log.append(request)

        # AD-543: Scripted content_blocks queue takes precedence when tools active.
        if request.tools is not None and self._scripted_content_blocks:
            from probos.cognitive.swe_harness.tool_call import (
                TextBlock,
                ToolUseBlock,
            )
            blocks = self._scripted_content_blocks.pop(0)
            text_parts = [b.text for b in blocks if isinstance(b, TextBlock)]
            content = "\n".join(text_parts)
            stop_reason = (
                "tool_use"
                if any(isinstance(b, ToolUseBlock) for b in blocks)
                else "stop"
            )
            return LLMResponse(
                content=content,
                model="mock",
                tier=request.tier,
                tokens_used=max(1, len(content) // 4),
                cached=False,
                request_id=request.id,
                content_blocks=list(blocks),
                stop_reason=stop_reason,
            )

        # Detect escalation arbitration requests
        if (
            request.system_prompt
            and "escalation arbiter" in request.system_prompt
        ):
            content = json.dumps({
                "action": "reject",
                "reason": "MockLLMClient cannot arbitrate — escalating to user",
            })
            return LLMResponse(
                content=content,
                model="mock",
                tier=request.tier,
                tokens_used=len(content) // 4,
                cached=False,
                request_id=request.id,
            )

        # Detect reflection requests (uses REFLECT_PROMPT as system prompt)
        if (
            request.system_prompt
            and "analyzing results returned by ProbOS agents" in request.system_prompt
        ):
            content = self._make_reflect_response(request.prompt)
            return LLMResponse(
                content=content,
                model="mock",
                tier=request.tier,
                tokens_used=len(content) // 4,
                cached=False,
                request_id=request.id,
            )

        # Detect agent design requests (AGENT_DESIGN_PROMPT signature)
        if "UNHANDLED INTENT:" in request.prompt and "CognitiveAgent" in request.prompt:
            content = self._make_agent_design_response(request.prompt)
            return LLMResponse(
                content=content,
                model="mock",
                tier=request.tier,
                tokens_used=len(content) // 4,
                cached=False,
                request_id=request.id,
            )

        # Detect skill design requests (SKILL_DESIGN_PROMPT signature)
        if "SKILL TO CREATE:" in request.prompt and "handle_" in request.prompt:
            content = self._make_skill_design_response(request.prompt)
            return LLMResponse(
                content=content,
                model="mock",
                tier=request.tier,
                tokens_used=len(content) // 4,
                cached=False,
                request_id=request.id,
            )

        # Detect research query generation requests
        if "INTENT TO BUILD:" in request.prompt and "search queries" in request.prompt:
            content = json.dumps(["python library docs", "API reference example"])
            return LLMResponse(
                content=content,
                model="mock",
                tier=request.tier,
                tokens_used=len(content) // 4,
                cached=False,
                request_id=request.id,
            )

        # Detect research synthesis requests
        if "DOCUMENTATION FETCHED:" in request.prompt and "reference section" in request.prompt:
            content = "Reference: Use the json module for parsing. Example: json.loads(data)."
            return LLMResponse(
                content=content,
                model="mock",
                tier=request.tier,
                tokens_used=len(content) // 4,
                cached=False,
                request_id=request.id,
            )

        # Detect cognitive agent decide() calls — CognitiveAgent sends
        # instructions as system_prompt and observation as user prompt.
        # Must be after escalation/reflect/design/skill/research detectors.
        if (
            request.system_prompt
            and "Intent:" in request.prompt
            and "UNHANDLED INTENT:" not in request.prompt
        ):
            content = self._make_cognitive_decide_response(request)
            return LLMResponse(
                content=content,
                model="mock",
                tier=request.tier,
                tokens_used=len(content) // 4,
                cached=False,
                request_id=request.id,
            )

        # Detect intent extraction requests
        if "no existing agent can handle it" in request.prompt and "intent_name_snake_case" in request.prompt:
            content = self._make_intent_extraction_response(request.prompt)
            return LLMResponse(
                content=content,
                model="mock",
                tier=request.tier,
                tokens_used=len(content) // 4,
                cached=False,
                request_id=request.id,
            )

        prompt = request.prompt.lower()

        # When the decomposer wraps the user text in system state context,
        # only pattern-match against the "User request: ..." portion to avoid
        # false positives from pool names and capability listings.
        user_req_marker = "user request: "
        marker_pos = prompt.rfind(user_req_marker)
        match_text = prompt[marker_pos + len(user_req_marker):] if marker_pos >= 0 else prompt

        for pattern, handler in self._patterns:
            match = re.search(pattern, match_text, re.IGNORECASE)
            if match:
                if callable(handler):
                    content = handler(prompt, match)
                else:
                    content = handler
                return LLMResponse(
                    content=content,
                    model="mock",
                    tier=request.tier,
                    tokens_used=len(content) // 4,
                    cached=False,
                    request_id=request.id,
                )

        return LLMResponse(
            content=self._default_response,
            model="mock",
            tier=request.tier,
            tokens_used=len(self._default_response) // 4,
            cached=False,
            request_id=request.id,
        )

    @property
    def call_count(self) -> int:
        return len(self._call_log)

    @property
    def last_request(self) -> LLMRequest | None:
        return self._call_log[-1] if self._call_log else None

    # Regex for extracting file paths (Unix and Windows)
    _PATH_WITH_EXT = re.compile(r'((?:/|[A-Za-z]:\\)[\w./\\\-]+\.[\w]+)')
    _PATH_ANY = re.compile(r'((?:/|[A-Za-z]:\\)[\w./\\\-]+)')

    def _extract_paths(self, text: str) -> list[str]:
        """Extract file paths from text, supporting both Unix and Windows."""
        paths = self._PATH_WITH_EXT.findall(text)
        if not paths:
            paths = self._PATH_ANY.findall(text)
        return paths

    def _make_read_response(self, prompt: str, match: re.Match) -> str:
        """Generate a read_file intent response."""
        paths = self._extract_paths(prompt)

        if len(paths) == 1:
            return json.dumps({
                "intents": [
                    {
                        "id": "t1",
                        "intent": "read_file",
                        "params": {"path": paths[0]},
                        "depends_on": [],
                        "use_consensus": False,
                    }
                ]
            })

        # Multiple paths — parallel reads
        intents = []
        for i, path in enumerate(paths):
            intents.append({
                "id": f"t{i + 1}",
                "intent": "read_file",
                "params": {"path": path},
                "depends_on": [],
                "use_consensus": False,
            })
        return json.dumps({"intents": intents})

    def _make_parallel_read_response(self, prompt: str, match: re.Match) -> str:
        """Generate parallel read_file intents."""
        paths = self._extract_paths(prompt)

        intents = []
        for i, path in enumerate(paths):
            intents.append({
                "id": f"t{i + 1}",
                "intent": "read_file",
                "params": {"path": path},
                "depends_on": [],
                "use_consensus": False,
            })
        return json.dumps({"intents": intents})

    def _make_write_response(self, prompt: str, match: re.Match) -> str:
        """Generate a write_file intent response."""
        paths = self._extract_paths(prompt)
        path = paths[0] if paths else "/tmp/output.txt"

        # Try to extract content — look for quoted strings or "write X to"
        content_match = re.search(
            r'write\s+["\']?(.+?)["\']?\s+(?:to|into)\s+(?:/|[A-Za-z]:\\)',
            prompt,
            re.IGNORECASE,
        )
        content = content_match.group(1).strip().strip("'\"") if content_match else "content"

        return json.dumps({
            "intents": [
                {
                    "id": "t1",
                    "intent": "write_file",
                    "params": {"path": path, "content": content},
                    "depends_on": [],
                    "use_consensus": True,
                }
            ]
        })

    def _make_list_directory_response(self, prompt: str, match: re.Match) -> str:
        """Generate a list_directory intent response."""
        paths = self._extract_paths(prompt)
        path = paths[0] if paths else match.group(1)
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "list_directory",
                "params": {"path": path},
                "depends_on": [],
                "use_consensus": False,
            }]
        })

    def _make_search_files_response(self, prompt: str, match: re.Match) -> str:
        """Generate a search_files intent response."""
        # Extract glob pattern from the prompt
        pattern_match = re.search(r'(?:named|matching|called)\s+(\S+)', prompt, re.IGNORECASE)
        if pattern_match:
            pattern = pattern_match.group(1)
        else:
            # Fallback: look for *.ext patterns
            glob_match = re.search(r'(\*[\w.*]+)', prompt)
            pattern = glob_match.group(1) if glob_match else "*"

        paths = self._extract_paths(prompt)
        path = paths[-1] if paths else match.group(1)

        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "search_files",
                "params": {"path": path, "pattern": pattern},
                "depends_on": [],
                "use_consensus": False,
            }]
        })

    def _make_run_command_response(self, prompt: str, match: re.Match) -> str:
        """Generate a run_command intent response."""
        command = match.group(1).strip().strip("'\"")
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "run_command",
                "params": {"command": command},
                "depends_on": [],
                "use_consensus": True,
            }]
        })

    def _make_http_fetch_response(self, prompt: str, match: re.Match) -> str:
        """Generate an http_fetch intent response."""
        url = match.group(1)
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "http_fetch",
                "params": {"url": url, "method": "GET"},
                "depends_on": [],
                "use_consensus": True,
            }]
        })

    def _make_reflect_response(self, prompt: str) -> str:
        """Generate a canned reflection synthesis from agent results."""
        return "Based on the agent results: The operation completed successfully."

    def _make_explain_last_response(self, prompt: str, match: re.Match) -> str:
        """Generate an explain_last intent response."""
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "explain_last",
                "params": {},
                "depends_on": [],
                "use_consensus": False,
            }],
            "reflect": True,
        })

    def _make_system_health_response(self, prompt: str, match: re.Match) -> str:
        """Generate a system_health intent response."""
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "system_health",
                "params": {},
                "depends_on": [],
                "use_consensus": False,
            }],
            "reflect": True,
        })

    def _make_agent_info_response(self, prompt: str, match: re.Match) -> str:
        """Generate an agent_info intent response."""
        # Try to extract agent type from the prompt
        type_match = re.search(r"about\s+(\w+)\s+agents?", prompt, re.IGNORECASE)
        agent_type = type_match.group(1) if type_match else "file_reader"
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "agent_info",
                "params": {"agent_type": agent_type},
                "depends_on": [],
                "use_consensus": False,
            }],
            "reflect": True,
        })

    def _make_why_response(self, prompt: str, match: re.Match) -> str:
        """Generate a why intent response."""
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "why",
                "params": {"question": prompt},
                "depends_on": [],
                "use_consensus": False,
            }],
            "reflect": True,
        })

    def _make_introspect_memory_response(self, prompt: str, match: re.Match) -> str:
        """Generate an introspect_memory intent response."""
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "introspect_memory",
                "params": {},
                "depends_on": [],
                "use_consensus": False,
            }],
            "reflect": True,
        })

    def _make_introspect_system_response(self, prompt: str, match: re.Match) -> str:
        """Generate an introspect_system intent response."""
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "introspect_system",
                "params": {},
                "depends_on": [],
                "use_consensus": False,
            }],
            "reflect": True,
        })

    def _make_system_anomalies_response(self, prompt: str, match: re.Match) -> str:
        """Generate a system_anomalies intent response."""
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "system_anomalies",
                "params": {},
                "depends_on": [],
                "use_consensus": False,
            }],
            "reflect": True,
        })

    def _make_emergent_patterns_response(self, prompt: str, match: re.Match) -> str:
        """Generate an emergent_patterns intent response."""
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "emergent_patterns",
                "params": {},
                "depends_on": [],
                "use_consensus": False,
            }],
            "reflect": True,
        })

    def _make_search_knowledge_response(self, prompt: str, match: re.Match) -> str:
        """Generate a search_knowledge intent response."""
        # Extract search query from the prompt
        query = prompt.strip()
        return json.dumps({
            "intents": [{
                "id": "t1",
                "intent": "search_knowledge",
                "params": {"query": query},
                "depends_on": [],
                "use_consensus": False,
            }],
            "reflect": True,
        })

    # --- Bundled agent response handlers (AD-252) ---

    def _make_web_search_response(self, prompt: str, match: re.Match) -> str:
        query = prompt.strip()
        return json.dumps({
            "intents": [{"id": "t1", "intent": "web_search", "params": {"query": query}, "depends_on": [], "use_consensus": False}],
            "reflect": True,
        })

    def _make_read_page_response(self, prompt: str, match: re.Match) -> str:
        url_match = re.search(r'(https?://\S+)', prompt)
        url = url_match.group(1) if url_match else "https://example.com"
        return json.dumps({
            "intents": [{"id": "t1", "intent": "read_page", "params": {"url": url}, "depends_on": [], "use_consensus": False}],
            "reflect": True,
        })

    def _make_get_weather_response(self, prompt: str, match: re.Match) -> str:
        location = prompt.strip().split()[-1] if prompt.strip() else "London"
        return json.dumps({
            "intents": [{"id": "t1", "intent": "get_weather", "params": {"location": location}, "depends_on": [], "use_consensus": False}],
            "reflect": True,
        })

    def _make_get_news_response(self, prompt: str, match: re.Match) -> str:
        return json.dumps({
            "intents": [{"id": "t1", "intent": "get_news", "params": {"source": "reuters"}, "depends_on": [], "use_consensus": False}],
            "reflect": True,
        })

    def _make_translate_response(self, prompt: str, match: re.Match) -> str:
        return json.dumps({
            "intents": [{"id": "t1", "intent": "translate_text", "params": {"text": prompt.strip(), "target_language": "Spanish"}, "depends_on": [], "use_consensus": False}],
            "reflect": True,
        })

    def _make_summarize_response(self, prompt: str, match: re.Match) -> str:
        return json.dumps({
            "intents": [{"id": "t1", "intent": "summarize_text", "params": {"text": prompt.strip()}, "depends_on": [], "use_consensus": False}],
            "reflect": True,
        })

    def _make_calculate_response(self, prompt: str, match: re.Match) -> str:
        expr_match = re.search(r'[\d+\-*/().]+', prompt)
        expr = expr_match.group(0) if expr_match else "2+2"
        return json.dumps({
            "intents": [{"id": "t1", "intent": "calculate", "params": {"expression": expr}, "depends_on": [], "use_consensus": False}],
        })

    def _make_manage_todo_response(self, prompt: str, match: re.Match) -> str:
        return json.dumps({
            "intents": [{"id": "t1", "intent": "manage_todo", "params": {"action": "list"}, "depends_on": [], "use_consensus": False}],
        })

    def _make_manage_notes_response(self, prompt: str, match: re.Match) -> str:
        return json.dumps({
            "intents": [{"id": "t1", "intent": "manage_notes", "params": {"action": "list"}, "depends_on": [], "use_consensus": False}],
        })

    def _make_manage_schedule_response(self, prompt: str, match: re.Match) -> str:
        return json.dumps({
            "intents": [{"id": "t1", "intent": "manage_schedule", "params": {"action": "list"}, "depends_on": [], "use_consensus": False}],
            "reflect": True,
        })

    def _make_agent_design_response(self, prompt: str) -> str:
        """Generate a valid CognitiveAgent subclass for an agent design request.

        Parses the intent name from the prompt and returns minimal valid
        CognitiveAgent subclass Python source code.
        """
        # Extract intent name from the prompt
        name_match = re.search(r'Name:\s*(\w+)', prompt)
        intent_name = name_match.group(1) if name_match else "count_words"

        # Build class name
        parts = intent_name.split("_")
        class_name = "".join(p.capitalize() for p in parts) + "Agent"

        return (
            'from probos.cognitive.cognitive_agent import CognitiveAgent\n'
            'from probos.types import IntentDescriptor\n'
            '\n'
            f'class {class_name}(CognitiveAgent):\n'
            f'    """Cognitive agent for {intent_name}."""\n'
            '\n'
            f'    agent_type = "{intent_name}"\n'
            f'    _handled_intents = {{"{intent_name}"}}\n'
            '    instructions = (\n'
            f'        "You are a specialist for {intent_name} tasks. "\n'
            '        "Given the input parameters, produce a clear, structured response. "\n'
            '        "Be concise and accurate."\n'
            '    )\n'
            '    intent_descriptors = [\n'
            '        IntentDescriptor(\n'
            f'            name="{intent_name}",\n'
            '            params={"text": "input text"},\n'
            f'            description="Handle {intent_name} intent",\n'
            '            requires_consensus=False,\n'
            '            requires_reflect=True,\n'
            '            tier="domain",\n'
            '        )\n'
            '    ]\n'
            '\n'
            '    async def act(self, decision: dict) -> dict:\n'
            '        if decision.get("action") == "error":\n'
            '            return {"success": False, "error": decision.get("reason")}\n'
            '        llm_output = decision.get("llm_output", "")\n'
            '        return {"success": True, "result": llm_output}\n'
        )

    def _make_skill_design_response(self, prompt: str) -> str:
        """Generate a valid skill handler function for a skill design request.

        Parses the intent name from the prompt and returns minimal valid
        skill handler Python source code.
        """
        # Extract intent name from the prompt
        name_match = re.search(r'Name:\s*(\w+)', prompt)
        intent_name = name_match.group(1) if name_match else "custom_task"

        return (
            'from probos.types import IntentMessage, IntentResult, LLMRequest\n'
            '\n'
            f'async def handle_{intent_name}(intent: IntentMessage, llm_client=None) -> IntentResult:\n'
            f'    """Handle {intent_name} intent."""\n'
            '    params = intent.params\n'
            '    text = params.get("text", "")\n'
            '    result_data = {"result": f"Processed: {text}"}\n'
            '    if llm_client:\n'
            '        request = LLMRequest(prompt=f"Process: {text}", tier="fast")\n'
            '        response = await llm_client.complete(request)\n'
            '        result_data = {"result": response.content}\n'
            '    return IntentResult(\n'
            '        intent_id=intent.id,\n'
            '        agent_id="skill",\n'
            '        success=True,\n'
            '        result=result_data,\n'
            '    )\n'
        )

    def _make_intent_extraction_response(self, prompt: str) -> str:
        """Generate a valid JSON intent extraction response.

        Parses the user request text from the prompt and returns
        a synthetic intent name.
        """
        # Extract user request text
        req_match = re.search(r'User request:\s*"(.+?)"', prompt)
        user_text = req_match.group(1) if req_match else "count words"

        # Derive a simple intent name from the user text
        words = re.findall(r'[a-z]+', user_text.lower())
        intent_name = "_".join(words[:3]) if words else "custom_task"

        return json.dumps({
            "name": intent_name,
            "description": f"Handle the request: {user_text}",
            "parameters": {"text": "input text"},
            "actual_values": {"text": user_text},
            "requires_consensus": False,
        })

    def _make_cognitive_decide_response(self, request: LLMRequest) -> str:
        """Generate a mock response for CognitiveAgent.decide() calls.

        The request has instructions as system_prompt and an observation
        as user prompt.  Returns a reasonable mock output that the
        agent's act() can parse.
        """
        # Extract the intent name from the user prompt
        intent_match = re.search(r'Intent:\s*(\w+)', request.prompt)
        intent_name = intent_match.group(1) if intent_match else "unknown"
        return f"Mock cognitive response for {intent_name}: processed successfully."
