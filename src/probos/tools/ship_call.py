"""AD-1333 (#1537): a script run by ``run_python`` calls the ship's read-only tools.

The script asks over the run's own loopback relay (AD-1221). Each call goes through the calling agent's own executor,
with that agent's identity, and only for a tool that is both in ``SCRIPT_READ_TOOL_IDS`` and in the agent's offer for
this run. The script holds no authority of its own. Any other tool needs a grant as well: the ``run_python`` call names
it in ``ship_tools`` (``execution.ship_call_grants_enabled``), and it must be in the offer too.

This governs ``ship.call`` and nothing else: a Tier-1 script keeps the host account's file access and sockets.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from textwrap import shorten
from typing import Any, Final

from probos.execution.fetch_broker import SandboxFetchBroker
from probos.execution.long_runs import EXECUTION_LONG_RUN_GRANT_KEY
from probos.repository_instructions import InstructionObservation, merge_instruction_observations
from probos.security.secret_masking import MASKING_FAILED_TEXT, RouteTextMask, secret_masker_of
from probos.tools.delegation_evidence import DelegatedToolResult
from probos.tools.effect_tiers import ROUTINE_TOOL_IDS
from probos.tools.executor import tool_call_scope, tool_recording_scope
from probos.tools.protocol import ToolResult
from probos.tools.registry import ToolPermissionDenied

logger = logging.getLogger(__name__)

SCRIPT_TOOL_ID: Final = "run_python"
#: The key under which the agentic loop hands ``run_python`` its ``ShipCalls``.
SHIP_CALLS_KEY: Final = "_ship_calls"
#: The tools a script may call without a grant: the routine tools (each reads and stays on the ship), less the two that
#: act on the conversation itself.
SCRIPT_READ_TOOL_IDS: Final[frozenset[str]] = ROUTINE_TOOL_IDS - {"load_tools", "read_owned_steps"}

#: What belongs to the ``run_python`` call and not to a call made inside it.
_KEPT_OUT: Final[frozenset[str]] = frozenset({
    EXECUTION_LONG_RUN_GRANT_KEY, "_workspace_read", "_tool_result_presentation", "iteration",
})
_ENDED: Final = "this script has ended"
_UNFINISHED: Final = "the ship could not finish this call; any result is withheld"
_STOPPED: Final = "the ship has stopped answering this script's calls"
_STANDS: Final = ". The call had begun, and what it did stands: check before you repeat it"
_END_SECONDS: Final = 5.0
#: How much of the names and counts of the granted calls the model is shown.
_TOLD_CHARS: Final = 500
#: The parameter of ``run_python`` that names the other tools its script may call.
SHIP_TOOLS_PARAM: Final = "ship_tools"
#: Workers whose script has ended, until they end themselves: the event loop holds a task only weakly.
_ENDING: Final[set[asyncio.Task[None]]] = set()
_MAX_ERROR_CHARS: Final = 2_000
_SHOWN_ID_CHARS: Final = 80


@dataclass(frozen=True)
class ShipCallLimits:
    """What one script may spend."""

    max_calls: int
    max_result_bytes: int
    call_seconds: float
    total_seconds: float

    @classmethod
    def from_config(cls, cfg: Any) -> ShipCallLimits:
        return cls(
            max_calls=cfg.ship_call_max_calls, max_result_bytes=cfg.ship_call_max_result_bytes,
            call_seconds=cfg.ship_call_timeout_seconds, total_seconds=cfg.ship_call_max_seconds,
        )


class ShipCalls:
    """One script's calls to the ship's tools: the agent's executor, offer and identity, and what the script has spent.

    The agentic loop makes one for each ``run_python`` call. It does nothing until ``start_serving``.
    """

    def __init__(
        self, executor: Any, offered: frozenset[str], *, agent_id: str, department: Any, rank: Any,
        context: dict[str, Any],
    ) -> None:
        self.run_id = uuid.uuid4().hex
        #: The repository guidance of the files this script read (AD-1200). The loop hands it on with its result.
        self.instructions: InstructionObservation | None = None
        #: The other tools this script may call: what the ``run_python`` call named in ``ship_tools``.
        self.granted: frozenset[str] = frozenset()
        self._executor = executor
        self._masker = secret_masker_of(executor)
        self._offered = offered
        self._agent_id = agent_id
        self._department = department
        self._rank = rank
        self._context = {key: value for key, value in context.items() if key not in _KEPT_OUT}
        self._context["_agentic_run_id"] = self.run_id
        self._registry: Any = None
        self._limits = ShipCallLimits(0, 0, 0.0, 0.0)
        self._queue: asyncio.Queue[tuple[asyncio.Future[dict[str, Any]], Any, Any]] = asyncio.Queue()
        self._waiting: set[asyncio.Future[dict[str, Any]]] = set()
        self._worker: asyncio.Task[None] | None = None
        self._refused_from_now: str | None = None
        self._made = 0
        self._bytes = 0
        self._seconds = 0.0
        self._granted_calls: Counter[str] = Counter()
        self._untold = False  # a granted call has begun, and nothing yet tells the script how it ended

    def start_serving(self, limits: ShipCallLimits, registry: Any) -> None:
        """Start serving. Called inside ``run_python``, so the worker inherits that call as the parent of its rows."""
        self._limits = limits
        self._registry = registry
        self._worker = asyncio.create_task(self._serve(), name="ship-calls")
        self._worker.add_done_callback(self._let_go)

    async def close(self) -> None:
        """Answer whoever waits, and end the call in progress. Safe to call twice and before ``start_serving``."""
        worker, self._worker = self._worker, None
        if worker is None:
            return
        _ENDING.add(worker)
        worker.add_done_callback(_ENDING.discard)
        worker.cancel()
        for answer in self._waiting:
            if not answer.done():
                answer.set_result({"error": _ENDED})
        _, running = await asyncio.wait({worker}, timeout=_END_SECONDS)
        if running:
            logger.warning(
                "AD-1333: a tool called from a script did not end within %.0f s of the script's end; its answer goes "
                "nowhere, and the script's own result is unaffected", _END_SECONDS,
            )
        logger.info(
            "AD-1333: a script made %d tool calls in %.1f s and took %d result bytes",
            self._made, self._seconds, self._bytes,
        )

    def tools(self) -> str:
        """JSON text: the tools this script may call, with their parameters."""
        # Imported here, as the executor does for the same rule.
        from probos.cognitive.swe_harness.tool_call import llm_function_name_claimants

        listed = []
        known = [] if self._registry is None else self._registry.list_ids()
        for tool_id in sorted((SCRIPT_READ_TOOL_IDS | self.granted) & (self._offered - {SCRIPT_TOOL_ID})):
            # An offered name may be a provider's alias of the tool's id (BF-754). Two tools may claim one (BF-757).
            claimants = llm_function_name_claimants(tool_id, known)
            tool = self._registry.get_tool(claimants[0]) if len(claimants) == 1 else None
            if tool is not None:
                listed.append({
                    "tool_id": tool_id, "description": tool.description, "input_schema": tool.input_schema,
                })
        return json.dumps(listed, default=str)

    async def call(self, tool_id: Any, params: Any) -> dict[str, Any]:
        """The reply to one ``ship.call``. Calls run one at a time, in the order they arrive."""
        if self._worker is None:
            return {"error": _ENDED}
        if self._worker.done():
            return {"error": _STOPPED}
        answer: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._waiting.add(answer)
        self._queue.put_nowait((answer, tool_id, params))
        try:
            return await answer
        finally:
            self._waiting.discard(answer)

    async def _serve(self) -> None:
        with tool_recording_scope():  # a script spends its own budget of tool rows, not the agent's
            while self._worker is not None:  # a tool may outlast its script; nothing is served after it
                answer, tool_id, params = await self._queue.get()
                if answer.done():
                    continue
                reply: dict[str, Any] = {"error": _UNFINISHED}
                try:
                    reply = await self._run(tool_id, params)
                except (Exception, asyncio.CancelledError) as exc:
                    worker = asyncio.current_task()
                    if isinstance(exc, asyncio.CancelledError) and (worker is None or worker.cancelling()):
                        raise  # the worker is to end; any other cancellation is the tool's own
                    logger.warning(
                        "AD-1333: %s ended the answer to a call of %s by a script of agent %s; any result is withheld, "
                        "and the script gets an error and goes on", type(exc).__name__, tool_id, self._agent_id[:12],
                    )
                finally:  # also when the worker ends here: its caller does not go on waiting
                    if self._untold:
                        self._untold = False
                        reply = {"error": reply["error"] + _STANDS}
                    if not answer.done():
                        answer.set_result(reply)

    def _let_go(self, worker: asyncio.Task[None]) -> None:
        """The worker has ended: whoever still waits is answered."""
        for answer in self._waiting:
            if not answer.done():
                answer.set_result({"error": _STOPPED})
        if not worker.cancelled() and worker.exception() is not None:
            logger.error(
                "AD-1333: %s ended the worker that answers a script of agent %s; the script's later calls are refused",
                type(worker.exception()).__name__, self._agent_id[:12],
            )

    async def _run(self, tool_id: Any, params: Any) -> dict[str, Any]:
        limits = self._limits
        if self._refused_from_now is not None:
            return {"error": self._refused_from_now}
        if self._made >= limits.max_calls:
            return self._refuse_from_now(f"this script has used its {limits.max_calls} tool calls")
        left = limits.total_seconds - self._seconds
        if left <= 0:
            return self._out_of_time(tool_id, left)
        self._made += 1
        refusal = self._refusal(tool_id, params)
        if refusal is not None:
            return {"error": refusal}
        seconds = min(limits.call_seconds, left)
        if tool_id not in SCRIPT_READ_TOOL_IDS:  # a granted call
            self._granted_calls[tool_id] += 1
            self._untold = True
        result: Any = None
        failure: str | None = None
        started = time.monotonic()
        try:
            with tool_call_scope(self.run_id, f"ship-{self._made}", delegated=True):
                async with asyncio.timeout(seconds) as clock:
                    result = await self._executor.invoke(
                        agent_id=self._agent_id, tool_id=tool_id, params=params,
                        agent_department=self._department, agent_rank=self._rank, context=dict(self._context),
                    )
        except ToolPermissionDenied as exc:
            self._untold = False  # refused before the tool ran
            failure = self._masked(str(exc))
        except Exception as exc:
            if isinstance(exc, TimeoutError) and clock.expired():
                return self._out_of_time(tool_id, left)
            # The text of an exception has not been masked, so only its type leaves the ship.
            logger.warning(
                "AD-1333: %s raised %s when a script of agent %s called it; the script gets an error and goes on",
                tool_id, type(exc).__name__, self._agent_id[:12],
            )
            failure = f"{tool_id} raised {type(exc).__name__}"
        finally:
            spent = time.monotonic() - started
            self._seconds += spent
        # Guidance follows the read, whatever the script is sent. The typed result belongs to the cognitive layer, so
        # the observation is read by its own type.
        observed = getattr(result, "repository_instructions", None)
        if type(observed) is InstructionObservation and result.error is None:
            self.instructions = merge_instruction_observations(
                self.instructions or InstructionObservation(), observed,
            )
        if spent > seconds:  # a tool that never waits cannot be cut short: what it returns or raises late is dropped
            return self._out_of_time(tool_id, left)
        if failure is not None:
            return {"error": failure}
        if result.error:
            shown = self._masked(str(result.error))[:_MAX_ERROR_CHARS]
            self._untold = False  # the tool's own answer
            return {"error": shown}
        try:
            text = json.dumps(_shown(result), default=str)
        except Exception:
            logger.warning(
                "AD-1333: a result of %s has no JSON form; the script gets an error and goes on", tool_id,
            )
            return {"error": f"the result of {tool_id} has no JSON form"}
        sent = self._masked(text)
        if sent is not text and not _is_json(sent):
            logger.warning(
                "AD-1333: a result of %s could not be masked and stay JSON; it is withheld from the script", tool_id,
            )
            return {"error": MASKING_FAILED_TEXT}
        if self._bytes + len(sent) > limits.max_result_bytes:  # ASCII, so characters are bytes
            return self._refuse_from_now(f"this script has used its {limits.max_result_bytes} bytes of tool results")
        self._bytes += len(sent)
        self._untold = False  # the script has the result
        return {"result": sent}

    def _masked(self, text: str) -> str:
        """``text`` after the pass the loop makes over a direct result's text (AD-1337 S3), with the same masker.

        The executor's own pass leaves dictionary keys and what is past its bounds. ``text`` itself when it holds no
        known value; ``MASKING_FAILED_TEXT`` when the pass fails. A masker that raises is answered for by ``_serve``.
        """
        mask = RouteTextMask(self._masker, route="ship_call")
        sent = mask(text)
        mask.settle()  # logs the labels, or that the pass failed
        return sent

    def _out_of_time(self, tool_id: Any, left: float) -> dict[str, Any]:
        """The answer to a call that ran past its cap, or that had no time left; ``left`` is what the script had."""
        limits = self._limits
        if left <= limits.call_seconds:
            return self._refuse_from_now(f"this script has used its {limits.total_seconds:g} s of tool time")
        return {"error": f"{tool_id} did not answer within {limits.call_seconds:g} s"}

    def _refusal(self, tool_id: Any, params: Any) -> str | None:
        if type(tool_id) is not str:
            return "a tool id is text"
        shown = repr(tool_id[:_SHOWN_ID_CHARS])
        if tool_id == SCRIPT_TOOL_ID:
            return "a script may not start another script"
        if tool_id not in SCRIPT_READ_TOOL_IDS and tool_id not in self.granted:
            return f"{shown} is not one of the read-only tools a script may call; ship.tools() lists them"
        if tool_id not in self._offered:
            return f"{shown} is not one of your tools in this run"
        if type(params) is not dict:
            return "params is a dict"
        return None

    def _refuse_from_now(self, reason: str) -> dict[str, Any]:
        """A spent cap: this call and every later one gets the same answer."""
        self._refused_from_now = reason
        return {"error": reason}

    def told(self) -> str:
        """The line the model is shown after the script's result: the granted calls that began, by tool.

        Empty when none did. A script may print nothing about a call, or be stopped in the middle of one.
        """
        if not self._granted_calls:
            return ""
        made = ", ".join(f"{tool_id} {count}" for tool_id, count in self._granted_calls.items())
        shown = shorten(self._masked(made), _TOLD_CHARS, placeholder=" ...")
        return f"\n[calls made with ship_tools: {shown}. What they did stands, however the script ended]"


def _shown(result: ToolResult) -> Any:
    """What a script gets of ``result``: its output, with a delegation's evidence, which the loop shows beside it."""
    if isinstance(result, DelegatedToolResult) and isinstance(result.output, dict):
        return {**result.output, "evidence": result.evidence.model_dump(mode="json")}
    return result.output


def _is_json(text: str) -> bool:
    try:
        json.loads(text)
    except (ValueError, RecursionError):
        return False
    return True


class ShipBroker(SandboxFetchBroker):
    """The AD-1221 relay, answering a script's tool calls as well."""

    def __init__(self, calls: ShipCalls, *, fetch: Any = None) -> None:
        super().__init__(fetch=_no_fetch if fetch is None else fetch)
        self._calls = calls
        #: Whether ``ship.fetch`` has a fetcher behind it in this run.
        self.fetches = fetch is not None

    async def _answer(self, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
        op = payload.get("op")
        if op == "call":
            return await self._calls.call(payload.get("tool_id"), payload.get("params")), 0
        if op == "tools":
            return {"result": self._calls.tools()}, 0
        return await super()._answer(payload)

    async def stop(self) -> None:
        try:
            await self._calls.close()
        finally:
            await super().stop()


async def _no_fetch(url: str, method: str) -> dict[str, Any]:
    return {"error": "the ship's fetch relay is not available in this run"}


def ship_grants_on(cfg: Any) -> bool:
    """Whether a ``run_python`` call may name other tools for its script."""
    return all(getattr(cfg, name, False) is True for name in ("ship_call_enabled", "ship_call_grants_enabled"))


def named_ship_tools(params: dict[str, Any] | None) -> frozenset[str] | None:
    """The tools a ``run_python`` call names for its script. None when what it gives is no list of names."""
    named = (params or {}).get(SHIP_TOOLS_PARAM, [])
    if not isinstance(named, list) or not all(type(name) is str for name in named):
        return None
    return frozenset(named)


def armed_ship_calls(
    cfg: Any, context: dict[str, Any], granted: frozenset[str] = frozenset(),
) -> tuple[ShipCalls, ...]:
    """The loop's ``ShipCalls`` when the operator turned the capability on, with what this call grants. Else nothing."""
    held = context.get(SHIP_CALLS_KEY)
    if getattr(cfg, "ship_call_enabled", False) is True and type(held) is ShipCalls:
        held.granted = granted
        return (held,)
    return ()


#: Prompt text. Its wording stays clear of ``decomposer._CAPABILITY_GAP_RE``.
SHIP_CALL_CLAUSE: Final = (
    " READ-ONLY SHIP TOOLS FROM A SCRIPT: `import ship; ship.call(tool_id, params)` runs one of your own read-only "
    "tools and returns its output, and `ship.tools()` lists the ones you may call, with their parameters. Use it when "
    "a question needs many reads: loop and filter here, and print only the answer. The same permissions apply as when "
    "you call the tool yourself. A refusal or a tool error raises ship.ShipError."
)

#: Prompt text, after ``SHIP_CALL_CLAUSE`` when grants are on. The same wording rule.
SHIP_GRANT_CLAUSE: Final = (
    " To let the script call your other tools as well, name them in `ship_tools`, as they are named to you. Such a call "
    "takes the route your own call takes. One that needs an approval is not waited for: the script gets the refusal, "
    "with its reference if one was filed, and goes on. What a call did stands, also when the script ends early."
)

#: Appended to ``SANDBOX_HELPER_SOURCE`` (AD-1221) for an armed run. Standard library only.
SHIP_CALL_HELPER_SOURCE: Final = '''

__all__ += ["call", "tools", "ShipError"]


class ShipError(RuntimeError):
    """The ship refused the call, or the tool gave an error. The text is the reason."""


def _ask(request):
    host = os.environ.get("PROBOS_FETCH_HOST")
    port = os.environ.get("PROBOS_FETCH_PORT")
    token = os.environ.get("PROBOS_FETCH_TOKEN")
    if not (host and port and token):
        raise ShipError("the ship's tools are not available in this run")
    try:
        line = json.dumps({"token": token, **request}).encode("utf-8") + b"\\n"
    except (TypeError, ValueError) as exc:
        raise ShipError("params must be JSON: %s" % exc)
    if len(line) > 8192:
        raise ShipError("this call is %d bytes; a call holds at most 8192" % len(line))
    chunks = []
    try:
        with socket.create_connection((host, int(port)), timeout=30) as sock:
            sock.settimeout(None)
            sock.sendall(line)
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
    except OSError as exc:
        raise ShipError("the ship did not answer: %s" % exc)
    try:
        payload = json.loads(b"".join(chunks).decode("utf-8"))
    except ValueError:
        raise ShipError("the ship gave no readable answer")
    if "error" in payload:
        raise ShipError(str(payload["error"]))
    return json.loads(payload["result"])


def call(tool_id, params=None):
    """Run one of the tools `tools()` lists and return its output. Raises ShipError with the reason."""
    return _ask({"op": "call", "tool_id": tool_id, "params": {} if params is None else params})


def tools():
    """The tools this script may call: a list of dicts with `tool_id`, `description` and `input_schema`."""
    return _ask({"op": "tools"})
'''
