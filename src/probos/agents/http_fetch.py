"""HTTP fetch agent — fetches URLs via HTTP."""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import time
import urllib.parse
from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from probos.admission.seam import check_at
from probos.admission.taxonomy import EFFECT_EGRESS
from probos.security.url_guard import (
    PinnedTarget,
    validate_and_pin_public_url,
    validate_public_url,
)
from probos.substrate.agent import BaseAgent
from probos.types import (
    CapabilityDescriptor,
    HandlerLatencyClass,
    IntentDescriptor,
    IntentMessage,
    IntentResult,
)

logger = logging.getLogger(__name__)

#: Exactly the set httpx's `Response.has_redirect_location` uses. 300 and 304
#: are deliberately absent: a 304 can legally carry a Location and is a cache
#: answer, not a redirect.
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})


def _is_plain_address(detail: str) -> bool:
    """An IP address without a scope: ``ipaddress`` accepts any text after ``%``, and the URL's writer chooses it."""
    try:
        ipaddress.ip_address(detail)
    except ValueError:
        return False
    return "%" not in detail


def _reported_refusal(reason: str, hop: int) -> str:
    """BF-1136: the guard's reason, without words that a redirect chose. Hop 0 is the caller's own URL.

    A host, a scheme or an address scope is text the server chose, and an error reaches the model outside the
    untrusted-data frame. The one detail of a refused redirect that is reported is a plain address.
    """
    kind, _, detail = reason.partition(": ")
    if hop == 0 or _is_plain_address(detail):
        return reason
    return f"{kind} (the target of a redirect)"

#: #1421: the only methods the governed fetch sends; both are safe (RFC 9110 9.2.1).
SAFE_FETCH_METHODS: frozenset[str] = frozenset({"GET", "HEAD"})

#: #1421: routes a refused request to the Captain (DP 13(c)); keep it gap-regex clean.
UNSAFE_METHOD_REFUSAL: str = (
    "The ship's HTTP fetch sends only GET and HEAD requests, so this request was "
    "not sent. A request that changes something on the server, such as POST, "
    "PUT, PATCH or DELETE, is the Captain's decision: ask the Captain, and name "
    "the URL and the method."
)


def safe_fetch_method(method: object) -> str | None:
    """#1421: the canonical safe method ``method`` names, or ``None`` to refuse it.

    Case-insensitive, as httpx is; the caller sends the returned string, never
    ``method``. ``str.upper`` is unbound so a ``str`` subclass cannot answer for itself.
    """
    if not isinstance(method, str):
        return None
    canonical = str.upper(method)
    return canonical if canonical in SAFE_FETCH_METHODS else None


@dataclass
class DomainRateState:
    """Per-domain rate-limit tracking (AD-270)."""

    last_request_time: float = 0.0
    min_interval_seconds: float = 2.0
    retry_after: float | None = None
    remaining: int | None = None
    reset_time: float | None = None
    consecutive_429s: int = 0


def vet_url(url: str) -> PinnedTarget:
    """BF-945: the fetch agent's judgement of a URL (the floor, then the egress consult) for a caller that is not the
    fetch agent: the approved addresses or the refusal. It reads the policy the fetch agent reads."""
    return HttpFetchAgent._validate_and_pin(url)


def pin_kwargs(
    logical: httpx.URL, addresses: tuple[str, ...]
) -> list[tuple[httpx.URL, dict[str, str], dict[str, str]]]:
    """BF-945: the fetch agent's pinned attempts (BF-821): connect to each approved address, speak to the name."""
    return HttpFetchAgent._pin_kwargs(logical, addresses)


async def request_pinned(
    client: httpx.AsyncClient,
    method: str,
    attempts: list[tuple[httpx.URL, dict[str, str], dict[str, str]]],
) -> httpx.Response:
    """BF-945: the fetch agent's request over those attempts, each approved address in order (BF-821).

    The fetch agent moves on only after a refused connection; the verifier also moves on after a connect that timed out,
    as httpx's own connect did when it was handed the name. Any other error (a read, write or pool timeout) is not a
    failed address and propagates, and so does the last address's error.
    """
    for url, headers, extensions in attempts[:-1]:
        try:
            return await HttpFetchAgent._request_pinned(client, method, [(url, headers, extensions)])
        except httpx.ConnectError:
            continue  # ``_request_pinned`` logged it (BF-821)
        except httpx.ConnectTimeout:
            logger.warning(
                "BF-945: approved address %s timed out connecting for %s; trying the next approved address",
                url.host, headers.get("Host", url.host),
            )
    return await HttpFetchAgent._request_pinned(client, method, attempts[-1:])


class HttpFetchAgent(BaseAgent):
    """Concrete agent that fetches URLs via HTTP.

    Sends only GET and HEAD, both safe methods (RFC 9110 9.2.1), which is why
    the intent needs no consensus; any other method is refused before any
    request (#1421). URL safety is the SSRF guard's, applied on every hop
    (BF-819, BF-821).

    Capabilities: http_fetch.
    """

    agent_type: str = "http_fetch"
    tier = "core"
    handler_latency_class: HandlerLatencyClass = HandlerLatencyClass.NETWORK
    default_capabilities = [
        CapabilityDescriptor(
            can="http_fetch",
            detail="Fetch a URL via HTTP and return the response",
        ),
    ]
    initial_confidence: float = 0.8
    intent_descriptors = [
        IntentDescriptor(name="http_fetch", params={"url": "<url>", "method": "GET"}, description="Fetch a URL", requires_consensus=False),
    ]

    _handled_intents = {"http_fetch"}

    # Security constants
    # Must be less than the DAG executor broadcast timeout (10s) so httpx
    # either completes or raises TimeoutException before asyncio.wait()
    # cancels the task.
    DEFAULT_TIMEOUT: float = 8.0
    # BF-819: what this defends and what it costs, per Design Principle 13(a).
    #
    # DEFENDS: bounded work per fetch. Redirects are now followed by hand so the
    # SSRF guard sees every hop, and a hand-rolled loop needs its own stop.
    #
    # COSTS: a chain longer than this fails rather than resolving. Five is above
    # what the paths we actually use need -- a DuckDuckGo bang is one hop, a
    # canonical-host plus http->https pairing is two -- and well under httpx's
    # own default of 20, which is sized for a browser rather than an agent.
    MAX_REDIRECTS: int = 5
    # BF-729: what this defends and what it costs, per Design Principle 13(a)
    # (a capability ceiling must be a decision, never an inheritance).
    #
    # DEFENDS: the fetched body is returned INLINE in this agent's result dict
    # and therefore crosses the intent bus as an ``IntentResult``. That is the
    # shape AD-731 exists to prevent -- the bus carries refs, the store carries
    # bytes -- after the 2026-05-11 OOM crash (#636). This cap is what keeps an
    # arbitrary remote response from becoming an arbitrary bus payload.
    #
    # COSTS: a JSON document larger than this arrives cut mid-structure, so it
    # no longer parses. Measured 2026-08-07: boto3's PyPI JSON is 3,233,027
    # bytes, and the agent could not read a version it had successfully
    # fetched (#1182).
    #
    # So do NOT raise this to widen capability -- that reintroduces #636. The
    # path for large bodies is AD-1221 (#1183), where the body never enters the
    # bus at all. Truncation is reported explicitly below so an agent can tell
    # a whole document from a prefix instead of inferring it from the size.
    MAX_BODY_BYTES: int = 1024 * 1024
    USER_AGENT: str = "ProbOS/0.1.0 (https://github.com/seangalliher/ProbOS)"

    # Only expose safe response headers
    _SAFE_HEADERS = frozenset({
        "content-type",
        "content-length",
        "server",
        "date",
        "last-modified",
        "retry-after",
        "x-ratelimit-remaining",
        "x-ratelimit-reset",
        "x-ratelimit-limit",
    })

    # Class-level shared state — all pool members share rate limit knowledge (AD-270)
    _domain_state: ClassVar[dict[str, DomainRateState]] = {}

    # BF-770: identical fetches in flight at the same moment, keyed by
    # (method, url, cap). CLASS-level, like `_domain_state`, because the
    # multiplier being fixed is across INSTANCES: `IntentBus.broadcast()`
    # invokes every subscriber, the fleet runs three HttpFetchAgents, and two
    # WebSearchAgents each broadcast -- so one Captain-visible search made six
    # outbound DuckDuckGo requests, and DDG blocks after roughly two. The rate
    # limit was self-inflicted.
    _inflight: ClassVar[dict[tuple[str, str, int], asyncio.Task]] = {}

    # How many callers are still awaiting each in-flight fetch. When the last
    # one leaves via cancellation the fetch is cancelled too: `asyncio.shield`
    # keeps one caller's exit from killing the request its peers need, but a
    # request nobody can still receive should not keep a socket or a rate slot.
    # Keyed by TASK rather than by request key: one key sees many flights, and
    # a shared counter would let a finished flight's waiters vouch for its
    # replacement.
    _waiters: ClassVar[dict[asyncio.Task, int]] = {}

    # BF-820: one lock per (event loop, domain), held across the WHOLE
    # reservation -- read, compute, sleep, and commit. Without it every
    # concurrent caller reads the same pre-sleep `last_request_time`, computes
    # the same delay, and wakes together: measured, three distinct URLs on one
    # host with a 50 ms interval went out with gaps [0.062, 0.0]. BF-770's
    # coalescing removes the identical-URL multiplier; this removes the
    # distinct-URL one, which is what a Captain issuing two searches produces.
    #
    # Keyed by the loop OBJECT, not by ``id(loop)``: ids are recycled once a
    # loop is collected, so an id key could hand a brand-new loop the previous
    # one's lock -- a lock belonging to a dead loop, which is worse than no lock
    # at all.
    #
    # A plain dict with an explicit sweep, deliberately. A ``WeakKeyDictionary``
    # looks like the right answer and cannot work here: once an ``asyncio.Lock``
    # has been contended it binds and strongly retains its loop, so the value
    # pins the key and the entry never expires. Measured -- after contention,
    # closing and collecting a loop left the entry in place, and a strong dict
    # behaved identically. Closed loops are dropped in ``_domain_lock`` instead.
    _domain_locks: ClassVar[dict[Any, dict[str, asyncio.Lock]]] = {}

    # Persistent service profile store (AD-382) — set via runtime wiring
    _profile_store: ClassVar[Any] = None

    @classmethod
    def set_profile_store(cls, store: Any) -> None:
        """Wire or disconnect the ServiceProfileStore."""
        cls._profile_store = store

    # AD-456b: Egress policy (active enforcement) — set via runtime wiring when
    # config.security_infra.egress_active_enforcement is True. Default None
    # preserves AD-456 v1 consultation-only behavior.
    _egress_policy: ClassVar[Any] = None

    @classmethod
    def set_egress_policy(cls, policy: Any) -> None:
        """Wire or disconnect the EgressPolicy for active SSRF enforcement."""
        cls._egress_policy = policy

    # AD-1346 M3e3b (#1604): the shadow admission service that the egress sink in ``_fetch_url`` hands ``check_at``.
    # Class-level, like ``_egress_policy``: ``ProbOSRuntime.start`` sets it and shutdown sets it back to None.
    _admission: ClassVar[Any] = None

    @classmethod
    def set_admission(cls, service: Any) -> None:
        """AD-1346 M3e3b: wire or disconnect the admission service of the egress sink in ``_fetch_url``."""
        cls._admission = service

    async def handle_intent(self, intent: IntentMessage) -> IntentResult | None:
        """Full lifecycle: perceive -> decide -> act -> report."""
        import time as _time
        _start = _time.monotonic()
        observation = await self.perceive(intent.__dict__)
        if observation is None:
            return None

        plan = await self.decide(observation)
        if plan is None:
            return None

        result = await self.act(plan)
        report = await self.report(result)

        success = report.get("success", False)
        self.update_confidence(success)

        # AD-571b: record operational call outcome on the runtime tracker.
        # self._runtime can be None in sandbox per repo-notes; in production it
        # is the live runtime and operational_status_tracker is guaranteed by
        # runtime.py:304. Telemetry must never break a fetch (swallow tier).
        _rt = getattr(self, "_runtime", None)
        if _rt is not None:
            try:
                _latency_ms = (_time.monotonic() - _start) * 1000.0
                _rt.operational_status_tracker.record_call(self.id, bool(success), _latency_ms)
            except Exception:
                pass  # AD-571b: telemetry must never break a fetch.

        return IntentResult(
            intent_id=intent.id,
            agent_id=self.id,
            success=success,
            result=report.get("data"),
            error=report.get("error"),
            confidence=self.confidence,
        )

    async def perceive(self, intent: dict[str, Any]) -> Any:
        """Check if this intent is something we handle."""
        intent_name = intent.get("intent", "")
        if intent_name not in self._handled_intents:
            return None
        return {
            "intent": intent_name,
            "params": intent.get("params", {}),
        }

    async def decide(self, observation: Any) -> Any:
        """Plan what to do based on the perceived intent."""
        params = observation["params"]
        url = params.get("url", "")
        method = params.get("method", "GET")

        if not url:
            return {"action": "error", "error": "No URL specified"}

        return {"action": "fetch", "url": url, "method": method}

    async def act(self, plan: Any) -> Any:
        """Execute the planned operation."""
        action = plan.get("action")

        if action == "error":
            return {"success": False, "error": plan["error"]}

        if action == "fetch":
            return await self._fetch_url(plan["url"], plan["method"])

        return {"success": False, "error": f"Unknown action: {action}"}

    async def report(self, result: Any) -> dict[str, Any]:
        """Package the result for the mesh."""
        return result

    # BF-743: the metadata-host list lives in security.url_guard now, so the
    # browser tool enforces the same one.

    def _validate_url(self, url: str) -> str | None:
        """Validate URL is safe to fetch. Returns error message or None if safe.

        BF-743: the scheme / metadata-host / DNS / private-address checks moved
        to ``security.url_guard`` so the browser tool enforces the identical
        floor. They were here and nowhere else, which made ``browser.goto`` a
        route around them. Refusal strings are unchanged.
        """
        error = validate_public_url(url)
        if error is not None:
            return error
        return self._check_egress(url)

    @classmethod
    def _check_egress(cls, url: str) -> str | None:  # BF-945: a classmethod, so ``vet_url`` needs no agent
        """AD-456b: Egress policy consultation (active enforcement).

        Defense in depth -- runs AFTER the scheme / host / private-address
        floor. EgressPolicy emits EGRESS_BLOCKED itself; we only surface the
        block to the caller. When ``_egress_policy`` is None (config.
        security_infra.egress_active_enforcement=False, the v1 default), this
        is a no-op and AD-456 consultation-only behaviour is preserved.

        Split out of :meth:`_validate_url` by BF-821 so the reason-only entry
        point and the pinning one apply the identical rule.
        """
        policy = cls._egress_policy
        if policy is not None:
            try:
                if not policy.is_allowed(url):
                    return "Egress policy: blocked by AD-456b runtime sandboxing"
            except Exception:
                logger.warning(
                    "AD-456b: EgressPolicy.is_allowed failed; allowing request",
                    exc_info=True,
                )

        return None

    @classmethod
    def _validate_and_pin(cls, url: str) -> PinnedTarget:  # BF-945: a classmethod, so ``vet_url`` needs no agent
        """The floor plus AD-456b egress, returning the addresses it approved.

        BF-821: ``_validate_url`` stays the reason-only entry point -- six tests
        patch or override it to suppress DNS and two more call it directly, and
        its ``str | None`` contract is unchanged.
        """
        target = validate_and_pin_public_url(url)
        if target.reason is not None:
            return target
        egress = cls._check_egress(url)
        return PinnedTarget(egress) if egress else target

    async def fetch_governed(
        self,
        url: str,
        method: str = "GET",
        *,
        max_body_bytes: int | None = None,
    ) -> dict[str, Any]:
        """Public governed fetch: GET and HEAD only (#1421), SSRF validation,
        per-domain rate limiting, 429 retry and profile recording, exactly as
        the ``http_fetch`` intent gets them.

        Exists so an in-process consumer (AD-1221's sandbox fetch broker) can
        reach the governed path without reaching into a private method, and
        without the body transiting the intent bus. ``max_body_bytes`` lets
        such a consumer choose its own cap: :attr:`MAX_BODY_BYTES` is sized to
        protect the bus (see its comment and the #636 OOM), and a caller that
        does not put the body on the bus is not the thing that cap defends.
        """
        return await self._fetch_url(url, method, max_body_bytes=max_body_bytes)

    async def _fetch_url(
        self, url: str, method: str, *, max_body_bytes: int | None = None
    ) -> dict[str, Any]:
        """Fetch a URL, sharing one outbound request across identical callers.

        BF-770: the N agents still each reason over the result -- best-of-N
        cognition is deliberate and preserved -- but ACQUISITION is single.
        Rate limiting stays inside the shared work, so one shared fetch consumes
        one slot rather than N.

        The key includes ``cap``: a caller asking for more body than an
        in-flight one must not be handed the shorter answer.

        A task belonging to a different (typically closed) event loop is never
        reused: the map is class-level and outlives any one loop, and awaiting
        a dead loop's task raises rather than fetching.
        """
        # #1421: before DNS, the limiter and coalescing; the canonical form is sent on.
        safe = safe_fetch_method(method)
        if safe is None:
            # The method is caller-supplied: any part of it in the log could leak
            # a host or forge a log line (review, 2026-09-25), so the line is fixed.
            logger.info(
                "#1421: refused an http_fetch whose method is not GET or HEAD; "
                "no request was made"
            )
            return {"success": False, "error": UNSAFE_METHOD_REFUSAL}
        method = safe
        check_at(self._admission, effect=EFFECT_EGRESS, presented_id=None)  # AD-1346 M3e3b: the egress sink, in shadow, in the awaiting task before the URL floor and the coalescing; it blocks nothing (D164: no principal)
        error = self._validate_url(url)
        if error:
            return {"success": False, "error": f"SSRF protection: {error}"}

        cap = self.MAX_BODY_BYTES if max_body_bytes is None else max_body_bytes
        key = (method, url, cap)

        task = self._inflight.get(key)
        if (
            task is None
            or task.done()
            or task.cancelling() > 0
            or task.get_loop() is not asyncio.get_running_loop()
        ):
            task = asyncio.create_task(self._fetch_url_uncoalesced(url, method, cap))
            self._inflight[key] = task
            # Cleared by the task itself, not by any awaiter: an awaiter that is
            # cancelled must not strand the entry for everyone else. Guarded on
            # identity -- a finished task's callback runs a tick later, by which
            # time a NEW task may hold the key, and an unguarded pop would evict
            # that live one and let the next caller start a duplicate fetch.
            def _release(finished: asyncio.Task, _k: Any = key) -> None:
                if self._inflight.get(_k) is finished:
                    del self._inflight[_k]

            task.add_done_callback(_release)

        # Shielded so one caller's cancellation does not cancel the fetch the
        # other callers are waiting on. Counted per TASK, not per key: a key
        # outlives the flight under it, so a shared counter would let one
        # generation's waiters vouch for the next one's.
        self._waiters[task] = self._waiters.get(task, 0) + 1
        try:
            result = await asyncio.shield(task)
        except asyncio.CancelledError:
            # The shield protects the fetch from ONE caller leaving; it must not
            # outlive ALL of them. `broadcast` cancels straggler handlers on
            # timeout, and an unobserved fetch would keep burning a socket and a
            # rate slot for a request nobody can still receive.
            if self._waiters.get(task, 0) <= 1:
                # Deregistered BEFORE cancelling, because `cancel()` is only a
                # REQUEST: until the task runs again `done()` is False, and a
                # fresh caller would attach to a doomed flight and be handed a
                # CancelledError instead of a fetch.
                if self._inflight.get(key) is task:
                    del self._inflight[key]
                task.cancel()
            raise
        finally:
            remaining = self._waiters.get(task, 0) - 1
            if remaining > 0:
                self._waiters[task] = remaining
            else:
                self._waiters.pop(task, None)

        # Copied per caller: the result is shared, and a consumer mutating its
        # own reply must not reach into another agent's. `headers` is nested one
        # deeper and needs its own copy, or the isolation is only claimed.
        copied = dict(result)
        data = copied.get("data")
        if isinstance(data, dict):
            data = dict(data)
            headers = data.get("headers")
            if isinstance(headers, dict):
                data["headers"] = dict(headers)
            copied["data"] = data
        return copied

    async def _fetch_url_uncoalesced(
        self, url: str, method: str, cap: int
    ) -> dict[str, Any]:
        """One real outbound request, with timeout, body capping and per-domain
        rate limiting. Callers go through ``_fetch_url``.

        BF-819: redirects are followed HERE rather than by httpx, because
        ``follow_redirects=True`` validated only the URL the caller submitted.
        Measured: ``https://example.com/`` redirecting to ``127.0.0.1``,
        ``169.254.169.254`` and ``[::1]`` all fetched successfully and returned
        the private body, while ``validate_public_url`` refused every one of
        them when asked. The guard was correct and simply never consulted past
        hop one. Each hop's URL is now validated before it is requested.

        What that does NOT close: the guard resolves the hostname, and httpx
        resolves it again when connecting, so a hostile nameserver can answer
        differently for the two lookups. Closing that needs the connection
        pinned to the address the guard approved -- tracked separately, and not
        claimed here.

        BF-821 closed it. ``_follow_and_fetch`` now pins each hop to an address
        the guard actually judged, so httpx receives a literal and never
        resolves the name a second time. Measured before the fix: the guard
        approved a public address and the connection landed on 127.0.0.1.

        Still NOT closed, and not implied by the above: ``BrowserTool``.
        Playwright resolves inside the browser process, and BF-822's
        ``context.route`` floor sees a URL rather than an address, so it has
        nothing to pin. A hostname that resolves to a private address -- or one
        that rebinds between lookups -- remains reachable through the browser.
        That gap is acknowledged, not fixed here.
        """
        domain, state = self._get_domain_state(url)

        # One budget for the whole chain, expressed once rather than per
        # request. Per-request timeouts stopped bounding this the moment a chain
        # could hold several requests plus a rate-limit wait before each: five
        # hops against a 2s-spaced host spends 10s sleeping, and the DAG
        # executor cancels the broadcast at 10s, so a legal chain vanished as
        # "no agent responded" rather than saying it had timed out. The comment
        # on DEFAULT_TIMEOUT states that invariant; this keeps it true.
        #
        # BF-820: the FIRST reservation is inside the budget too. It used to sit
        # outside, which was survivable while every caller computed its delay
        # from the same stale timestamp and slept concurrently. Now they queue,
        # so on a 2s-spaced host the fifth waiter reaches its slot at 10.02s --
        # past the DAG executor's own 10s cancel. Measured: the broadcast came
        # back with zero results while a request went out to the host anyway.
        # Inside the budget, a caller that cannot get a slot in time returns an
        # honest timeout instead of being cancelled into silence.
        try:
            async with asyncio.timeout(self.DEFAULT_TIMEOUT):
                delay = await self._wait_for_rate_limit(domain, state)
                return await self._follow_and_fetch(url, method, cap, domain, state, delay)
        except TimeoutError:
            return {
                "success": False,
                "error": (
                    f"Request timed out after {self.DEFAULT_TIMEOUT}s "
                    f"following redirects"
                ),
            }

    async def _follow_and_fetch(
        self,
        url: str,
        method: str,
        cap: int,
        domain: str,
        state: DomainRateState,
        delay: float,
    ) -> dict[str, Any]:
        """The redirect chain itself. Split out so one ``asyncio.timeout`` can
        bound every request and every rate-limit wait in it."""
        try:
            async with httpx.AsyncClient(
                timeout=self.DEFAULT_TIMEOUT,
                headers={"User-Agent": self.USER_AGENT},
                follow_redirects=False,
            ) as client:
                current = url
                for hop in range(self.MAX_REDIRECTS + 1):
                    # BF-821: judge and pin HERE, per hop, hop 0 included. Hop 0
                    # was already judged at the pre-coalescing gate in
                    # `_fetch_url`, so it resolves twice -- that is not the bug
                    # returning. The bug was that the address CONNECTED TO was
                    # never judged; this second lookup is both the judged one
                    # and the connected one, and the first is only an early
                    # reject that avoids paying for a coalescing slot.
                    #
                    # The pin is rebound at the top of every hop and never
                    # carried across one: hop N's approval says nothing about
                    # hop N+1's host.
                    target = self._validate_and_pin(current)
                    if target.reason:
                        return {
                            "success": False,
                            "error": f"SSRF protection: {_reported_refusal(target.reason, hop)}",
                        }
                    # `current` stays the NAME throughout: `previous.join` needs
                    # it to resolve a relative Location, `_get_domain_state`
                    # keys the limiter on it, and the reported url is it.
                    logical = httpx.URL(current)
                    attempts = self._pin_kwargs(logical, target.addresses)

                    req_start = time.monotonic()
                    response = await self._request_pinned(client, method, attempts)
                    latency_ms = (time.monotonic() - req_start) * 1000

                    self._update_rate_state(state, response)
                    self._record_to_profile(domain, latency_ms, response.status_code)

                    # Auto-retry once on 429 (AD-270)
                    if response.status_code == 429:
                        # BF-820: no commit here. ``_wait_for_rate_limit``
                        # already sets ``last_request_time`` as the last act of
                        # its critical section; writing it again out here races
                        # every other waiter on this domain for the one field
                        # the lock exists to protect.
                        retry_delay = await self._wait_for_rate_limit(domain, state)
                        req_start2 = time.monotonic()
                        # BF-821: the SAME pin. Re-validating would open a third
                        # lookup inside one hop, which is the defect itself.
                        response = await self._request_pinned(
                            client, method, attempts
                        )
                        latency_ms2 = (time.monotonic() - req_start2) * 1000
                        self._update_rate_state(state, response)
                        self._record_to_profile(
                            domain, latency_ms2, response.status_code
                        )
                        delay += retry_delay

                    # httpx's own predicate, spelled out rather than read off
                    # `response.has_redirect_location` so a duck-typed response
                    # still works. Same statuses, same Location requirement: a
                    # bare `300 <= code < 400` would also chase a 304, which
                    # httpx treats as a cache answer rather than a redirect.
                    if not (
                        response.status_code in _REDIRECT_STATUSES
                        and response.headers.get("location")
                    ):
                        break

                    if hop >= self.MAX_REDIRECTS:
                        return {
                            "success": False,
                            "error": (
                                f"Too many redirects (limit {self.MAX_REDIRECTS})"
                            ),
                        }

                    # Relative Locations are legal and common, and resolving them
                    # wrongly would hand the guard a string it cannot judge.
                    previous = httpx.URL(current)
                    current = str(previous.join(response.headers["location"]))

                    # BF-821: no validation here. The top of the loop pins the
                    # next hop before requesting it, which both judges it and
                    # decides what is connected to. Validating again here would
                    # be a third lookup whose answer nothing uses.

                    method = self._redirect_method(method, response.status_code)

                    # A new host is a new budget: charging the origin domain for
                    # a hop elsewhere is how a chain slips the limiter. A hop
                    # within the SAME host is not a new request to that host --
                    # it is the rest of the one already charged for, and pacing
                    # it again is what blew the deadline above.
                    next_domain, next_state = self._get_domain_state(current)
                    if next_domain != domain:
                        domain, state = next_domain, next_state
                        delay += await self._wait_for_rate_limit(domain, state)

                raw = response.content
                truncated = len(raw) > cap
                body = raw[:cap].decode("utf-8", errors="replace")

                safe_headers = {
                    k: v
                    for k, v in response.headers.items()
                    if k.lower() in self._SAFE_HEADERS
                }

                return {
                    "success": True,
                    "data": {
                        # BF-821: the LOGICAL url, not ``response.url``. The
                        # request url is the pinned address once the hop is
                        # rewritten, and a caller asked for a name.
                        "url": str(logical),
                        "status_code": response.status_code,
                        "headers": safe_headers,
                        "body": body,
                        "body_length": len(body),
                        # BF-729: state the truncation instead of leaving it to
                        # be inferred. Without these two an agent holding a
                        # 1,048,576-char prefix cannot tell it apart from a
                        # complete document, and on 2026-08-07 that produced a
                        # confident wrong explanation ("this sandbox has no
                        # network access") for data that had in fact arrived.
                        "truncated": truncated,
                        "total_bytes": len(raw),
                        "rate_limit_delay": round(delay, 2),
                    },
                }
        except httpx.ConnectError as e:
            return {"success": False, "error": f"Connection error: {e}"}
        except httpx.TimeoutException:
            return {
                "success": False,
                "error": f"Request timed out after {self.DEFAULT_TIMEOUT}s",
            }
        except Exception as e:
            # BF-1136: httpx and h11 quote the server's own bytes (a Location, a status line) in these messages.
            kind = type(e).__name__
            logger.warning("BF-1136: HTTP fetch by %s failed with %s; reporting the type only", self.id, kind)
            return {"success": False, "error": f"The request failed before an answer could be read ({kind})."}

    @staticmethod
    def _pin_kwargs(
        logical: httpx.URL, addresses: tuple[str, ...]
    ) -> list[tuple[httpx.URL, dict[str, str], dict[str, str]]]:
        """One attempt per approved address: connect to the address, speak to the name.

        BF-821: ``Host`` alone is NOT enough. Measured against httpx 0.28.1 --
        with only the header rewritten, TLS verifies the certificate against the
        literal address and a legitimate host fails to connect, trading SSRF for
        a broken chain. ``sni_hostname`` becomes ``server_hostname`` in
        httpcore's ``start_tls``, which is what the ssl module matches the
        certificate against, so the chain is still checked against the original
        name. On ``http://`` the extension is inert, so it is set unconditionally
        to keep one code path.

        An empty ``addresses`` means there is nothing to pin -- reachable only
        for a hostname-less URL, which ``check_url_shape`` refuses before this
        is called -- so the request goes out unchanged rather than being
        rewritten to nothing.
        """
        if not addresses:
            return [(logical, {}, {})]
        # httpx's ``netloc`` is host[:port] and already excludes userinfo;
        # stripping is belt-and-braces so credentials can never reach a Host
        # header if that ever changes.
        host_header = logical.netloc.decode("ascii").rpartition("@")[2]
        # ``raw_host``, NOT ``host``: for an internationalised name ``host`` is
        # the unicode form and ``raw_host`` is the IDNA/ASCII one. httpcore's
        # own default is ``origin.host.decode("ascii")``, which is the ASCII
        # form, so anything else would change what TLS is verified against for
        # exactly the hosts least likely to be tested.
        sni = logical.raw_host.decode("ascii")
        return [
            (
                logical.copy_with(host=addr),
                {"Host": host_header},
                {"sni_hostname": sni},
            )
            for addr in addresses
        ]

    @staticmethod  # BF-945: it reads no instance state
    async def _request_pinned(
        client: httpx.AsyncClient,
        method: str,
        attempts: list[tuple[httpx.URL, dict[str, str], dict[str, str]]],
    ) -> httpx.Response:
        """Try each approved address in order; fail closed when they are exhausted.

        BF-821: every address here came from the ONE judged lookup, so moving to
        the next is not a second rebinding window. Sequential rather than
        anyio's overlapped Happy Eyeballs, which pinning necessarily gives up: a
        blackholed first address costs one connect timeout instead of 0.25s,
        bounded by the chain's own ``asyncio.timeout``.
        """
        last: Exception | None = None
        for url, headers, extensions in attempts:
            try:
                return await client.request(
                    method, url, headers=headers, extensions=extensions
                )
            except httpx.ConnectError as e:
                last = e
                logger.warning(
                    "BF-821: approved address %s refused the connection for %s; "
                    "trying the next approved address (%s)",
                    url.host,
                    headers.get("Host", url.host),
                    e,
                )
        if last is not None:
            raise last
        raise httpx.ConnectError("No approved address to connect to")

    @staticmethod
    def _redirect_method(method: str, status_code: int) -> str:
        """The method for the next hop, mirroring ``httpx._client._redirect_method``.

        Kept identical to httpx rather than to a reading of RFC 9110, because
        following redirects by hand should change WHO validates the hop and
        nothing else. A hand-rolled rule that turned a HEAD into a GET, or a
        301-on-PUT into a GET, would be a silent behaviour change riding along
        with a security fix.
        """
        if status_code == 303 and method != "HEAD":
            return "GET"
        if status_code == 302 and method != "HEAD":
            return "GET"
        if status_code == 301 and method == "POST":
            return "GET"
        return method

    def _get_domain_state(self, url: str) -> tuple[str, DomainRateState]:
        """Look up or create rate-limit state for the URL's domain.

        BF-819: keyed on host[:port], NOT on ``netloc``. ``netloc`` carries any
        ``user:pass@`` prefix, so the same host under two credentials got two
        independent budgets -- a redirect chain varying the userinfo could pace
        itself out of the limiter entirely -- and the credentials were then
        written into the service-profile store as part of the key.
        """
        parsed = urllib.parse.urlparse(url)
        domain = parsed.netloc.rpartition("@")[2].lower()
        if domain not in self._domain_state:
            if self._profile_store:
                interval = self._profile_store.get_interval(domain)
            else:
                from probos.service_profile import DEFAULT_INTERVAL, _SEED_INTERVALS
                interval = _SEED_INTERVALS.get(domain, DEFAULT_INTERVAL)
            self._domain_state[domain] = DomainRateState(min_interval_seconds=interval)
        return domain, self._domain_state[domain]

    @classmethod
    def _domain_lock(cls, domain: str) -> asyncio.Lock:
        """BF-820: the per-loop lock guarding this domain's rate-limit slot.

        Created on first use for the RUNNING loop. A lock made on a dead loop
        would either never be waited on or raise when it was, and the state dict
        this guards is class-level, so it genuinely does see more than one loop
        across a process's life (tests, and warm reboot).

        Closed loops are dropped here. Nothing else will do it: a contended lock
        retains its own loop, so a weak-keyed table would keep an entry alive for
        exactly the loops that were used. The table only ever holds one entry per
        live loop, so the sweep is cheap.
        """
        loop = asyncio.get_running_loop()
        for known in list(cls._domain_locks):
            if known is not loop and known.is_closed():
                cls._domain_locks.pop(known, None)
        per_domain = cls._domain_locks.get(loop)
        if per_domain is None:
            per_domain = {}
            cls._domain_locks[loop] = per_domain
        lock = per_domain.get(domain)
        if lock is None:
            lock = asyncio.Lock()
            per_domain[domain] = lock
        return lock

    async def _wait_for_rate_limit(self, domain: str, state: DomainRateState) -> float:
        """Sleep if the domain was requested too recently. Returns delay in seconds.

        BF-820: the whole reservation is one critical section per domain. Reading
        ``last_request_time``, computing the delay, sleeping it, and committing
        the new time have to be indivisible, or concurrent callers all compute
        from the same stale value and wake together -- measured as gaps of
        ``[0.062, 0.0]`` for three distinct URLs on a 50 ms interval, a burst of
        two against a host the limiter had promised to space.

        The returned delay is the time this call really cost, queueing included.
        Reporting only the sleep after the lock was acquired understated it by
        most of the wait once callers started queueing -- measured, a third
        concurrent caller reported 0.050s having spent 0.125s -- and that number
        is what ``rate_limit_delay`` hands back to whoever asked.

        The per-waiter ``min(wait, 10.0)`` cap still bounds each SLEEP, but it no
        longer bounds the total time a caller spends here: N waiters on one
        domain now queue, so the last one waits roughly N x the interval. That is
        the point -- the alternative is the burst -- and ``_fetch_url`` runs this
        inside its own ``asyncio.timeout`` so a caller that cannot get a slot in
        time gets an honest error rather than being cancelled into silence.
        Cancellation while queued or sleeping releases the lock and commits
        nothing, so a caller giving up costs the next waiter nothing.
        """
        began = time.monotonic()
        async with self._domain_lock(domain):
            now = time.monotonic()

            # Respect Retry-After if set
            wait = 0.0
            claimed: float | None = None
            if state.retry_after is not None and state.retry_after > now:
                wait = state.retry_after - now
                claimed = state.retry_after
            elif state.last_request_time > 0:
                elapsed = now - state.last_request_time
                if elapsed < state.min_interval_seconds:
                    wait = state.min_interval_seconds - elapsed

            if wait > 0:
                wait = min(wait, 10.0)  # Never wait more than 10s — fail fast
                logger.debug("Rate limit courtesy delay: %.1fs for %s", wait, domain)
                await asyncio.sleep(wait)

            if claimed is not None and state.retry_after == claimed:
                # Cleared only once the wait has actually been served, and only
                # if nothing newer arrived meanwhile. Clearing it up front meant
                # a caller cancelled mid-sleep consumed the server's directive
                # without honouring it, and the next waiter went straight out.
                state.retry_after = None

            # Inside the lock deliberately. Committing just after releasing
            # happens to be equivalent today -- releasing an `asyncio.Lock` does
            # not yield, so the next waiter cannot run in between -- but that is
            # a property of the event loop, not of this code, and it is not
            # worth depending on for nothing.
            state.last_request_time = time.monotonic()
            return time.monotonic() - began

    def _update_rate_state(self, state: DomainRateState, response: httpx.Response) -> None:
        """Update domain rate state from response status and headers."""
        if response.status_code == 429:
            state.consecutive_429s = min(state.consecutive_429s + 1, 3)
            # Retry-After header (seconds or HTTP-date — we only handle seconds)
            retry_after = response.headers.get("retry-after")
            if retry_after:
                try:
                    state.retry_after = time.monotonic() + float(retry_after)
                except (ValueError, TypeError):
                    pass
            # Exponential backoff capped at 60s
            state.min_interval_seconds = min(2 ** state.consecutive_429s, 60)
        else:
            state.consecutive_429s = 0

        # X-RateLimit-Remaining: pre-emptively slow down when near limit
        remaining = response.headers.get("x-ratelimit-remaining")
        if remaining is not None:
            try:
                state.remaining = int(remaining)
                if state.remaining <= 2:
                    state.min_interval_seconds = max(state.min_interval_seconds, state.min_interval_seconds * 2)
            except (ValueError, TypeError):
                pass

        # X-RateLimit-Reset: Unix timestamp
        reset_hdr = response.headers.get("x-ratelimit-reset")
        if reset_hdr is not None:
            try:
                reset_unix = float(reset_hdr)
                now_unix = time.time()
                if reset_unix > now_unix:
                    state.reset_time = time.monotonic() + (reset_unix - now_unix)
            except (ValueError, TypeError):
                pass

    def _record_to_profile(self, domain: str, latency_ms: float, status_code: int) -> None:
        """Record request to persistent ServiceProfile (AD-382)."""
        if not self._profile_store:
            return
        try:
            profile = self._profile_store.get_or_create(domain)
            profile.record_request(latency_ms, status_code)
            self._profile_store.save(profile)
        except Exception:
            logger.debug("HTTP fetch context failed", exc_info=True)
