"""Graceful shutdown sequence (AD-518).

Extracted from ProbOSRuntime.stop() — handles ordered teardown of all
services, persistence of knowledge artifacts, and session record writing.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import logging
import math
import sqlite3
import sys
import time
from collections.abc import Awaitable, Callable, Iterator
from typing import TYPE_CHECKING, Any

from probos.crew_utils import is_crew_agent
from probos.audio.expressive.host_client import MusicHostClient
from probos.audio.hearing.control import HearingControl
from probos.audio.hearing.listener import HearingListener
from probos.audio.recordings import FilesystemRecordingStore
from probos.audio.tts.resident import VoiceSynthesisService
from probos.execution.long_runs import LONG_RUN_SETTLE_SECONDS, LongRunService
from probos.execution.workspace_results import resolve_workspace_results

if TYPE_CHECKING:
    from probos.runtime import ProbOSRuntime

logger = logging.getLogger(__name__)

# AD-1270f (P1.2): the two fixed shutdown waits. They are also the maximums of
# MemoryConfig.shutdown_write_grace_s / shutdown_dispatch_grace_s, so an
# unreadable or out-of-range config always falls back to today's timing.
# AD-435 runs after crew scheduling, confab probes and long runs have closed,
# and before the periodic flush and the remaining write-holding services are
# quiesced.
SHUTDOWN_WRITE_GRACE_S: float = 1.0  # AD-435
SHUTDOWN_DISPATCH_GRACE_S: float = 2.0  # BF-296 Phase A: after the bus closes

# BF-882: the bound on the last-resort close of one aiosqlite connection by a startup rollback.
# A rollback has to end so that the start() error can reach its caller, and a close waits
# behind the statement in flight on the connection's worker thread, which can run for as long
# as it likes. It is not a tuning knob: it only has to be longer than a healthy close and
# shorter than a hang. A close that is not done by then is cancelled and abandoned, never
# awaited (``_RollbackSteps._bounded``).
_LAST_RESORT_SECONDS: float = 5.0

# bf-985 F3 (#1820): how long a startup rollback waits for a knowledge-store commit that the
# store's debounce timer had already started (``KnowledgeStore.cancel_pending_commit``). The
# commit is never cancelled and each of its git commands is bounded by the store's own 30 s
# timeout, so this only decides how long the start() error waits for it. A healthy add and
# commit take well under a second; 30 s is one hung git command's bound, and above two git
# processes at the slowest process end measured on the gate host (about 9.6 s, BF-1035). A
# shorter wait would let a slow but healthy commit run on into the next boot. Not a tuning knob.
_KNOWLEDGE_COMMIT_WAIT_SECONDS: float = 30.0

# BF-882: the last-resort closes the rollback abandoned. The event loop holds a task only
# weakly, and an abandoned aiosqlite close still has a ``finally`` to run (it stops the worker
# thread once the statement it was queued behind has finished), so each is held here until it
# ends. Each ends at once when the loop shuts down: ``asyncio.run`` cancels and awaits every
# pending task, and a close awaits a plain future, so that cancellation interrupts it. Nothing
# else is ever abandoned: a coroutine that ignores cancellation here would keep the loop, and
# so the interpreter, from ending, which is why a stop() that failed is never called again.
_abandoned_tasks: set[asyncio.Task[Any]] = set()


async def _close_crew_session_delivery(runtime: Any) -> None:
    listener = getattr(runtime, "crew_session_delivery_listener", None)
    remove_listener = getattr(runtime, "remove_event_listener", None)
    if callable(listener) and callable(remove_listener):
        try:
            remove_listener(listener)
        except Exception:
            logger.warning(
                "AD-1131: CrewSession delivery listener removal failed; the "
                "service admission gate will still close before workforce "
                "storage shutdown",
                exc_info=True,
            )
    runtime.crew_session_delivery_listener = None

    service = getattr(runtime, "crew_session_delivery_service", None)
    close = getattr(service, "close", None) if service is not None else None
    try:
        if callable(close):
            await close()
    finally:
        runtime.crew_session_delivery_service = None


def _release_order_reviews(runtime: Any) -> None:
    """AD-1382 (#1948): end the order reviews, and drop them and their event listener. Raises no ``Exception``.

    They read the directive store, so this comes before the store goes, in a normal stop and in a rollback. They are
    ended first, because the NATS subscription of the listener lasts until NATS stops, which is later.
    """
    reviews = getattr(runtime, "order_reviews", None)
    if reviews is not None:
        reviews.end()
    listener = getattr(runtime, "order_reviews_listener", None)
    if listener is not None:
        try:
            runtime.remove_event_listener(listener)
        except Exception:
            logger.warning(
                "AD-1382: the listener of the order reviews was not removed; it does nothing any more",
                exc_info=True,
            )
    runtime.order_reviews_listener = None
    runtime.order_reviews = None


async def _stop_working_memory_cognition(runtime: Any) -> None:
    """AD-1270 (#1324): stop the working-memory cognition cycle. Raises no ``Exception``.

    Called before working memory is frozen. A runtime that never started it (the flag is off,
    or startup refused a value) has nothing to stop, and an object that is not a
    ``WorkingMemoryCognition`` is left alone. The stop goes through BF-881's
    ``_stop_held_start_service``: shutdown is typically awaited from a task the operator's
    Ctrl+C already cancelled (BF-303), and that helper absorbs only the cycle's own
    cancellation, logs any other failure and clears the attribute on every path. A
    cancellation that arrives during the stop propagates. Once
    ``WorkingMemoryCognition.stop()`` has returned, or that cancellation has propagated, the
    cycle task has ended. A stop that raises an ``Exception`` is only logged: its loop may
    still be running, and a cycle can run during the freeze.
    """
    from probos.cognitive.working_memory_cognition import WorkingMemoryCognition

    cognition = getattr(runtime, "working_memory_cognition", None)
    if not isinstance(cognition, WorkingMemoryCognition):
        return
    await _stop_held_start_service(
        runtime,
        service_attr="working_memory_cognition",
        start_task_attr=None,
        label="AD-1270 WorkingMemoryCognition",
    )


async def _freeze_working_memory(runtime: Any, *, rollback: bool, early: bool) -> None:
    """AD-573: write every crew member's working memory to its store. Raises no ``Exception``.

    BF-1047 slice 2a (#2106): ``shutdown()`` calls this twice. The early write runs after the
    session record, the crew orchestrator's stop, the long-run settle (at most 2 s) and the
    ``stopping`` event row, and before the Ward Room post, the grace waits and Phase 1. A stop that
    is cut short after it keeps this session; one that ends before it is not covered. The later
    write, after the crew's turns have ended, replaces every row. Only the later line says "Froze":
    the count of those lines is the count of stops that got that far. A rollback writes nothing: a
    boot that never completed has no session state to keep (BF-882).
    """
    if rollback or not getattr(runtime, "working_memory_store", None):
        return
    if early:
        done = "AD-573: Saved working memory of %d agents at the start of the stop"
        failed = "AD-573: Working memory save at the start of the stop failed: %s"
    else:
        done = "AD-573: Froze working memory for %d agents"
        failed = "AD-573: Working memory freeze failed: %s"
    try:
        states: dict[str, dict[str, Any]] = {}
        for agent in runtime.registry.all():
            # BF-127: Only persist working memory for sovereign crew agents
            if not is_crew_agent(agent, getattr(runtime, "ontology", None)):
                continue
            wm = getattr(agent, "working_memory", None)
            if wm:
                states[agent.id] = wm.to_dict()
        if states:
            # No timeout: the store rolls back on an Exception, not on a cancellation, so a write
            # that is cancelled half way would leave its transaction in the way of the next one.
            await runtime.working_memory_store.save_all(states)
            logger.info(done, len(states))
    except Exception as exc:  # a cancellation is no Exception: it ends the stop
        logger.warning(failed, exc)


def _close_voice_synthesis(runtime: Any) -> None:
    """BF-918: stop the resident Piper processes and the voice executor.

    Synchronous and idempotent; never raises (a spoken reply is not worth a
    failed shutdown). A runtime without the service has nothing to stop.
    """
    voice_service = getattr(runtime, "voice_synthesis", None)
    if not isinstance(voice_service, VoiceSynthesisService):
        return
    try:
        voice_service.close()
    except Exception:
        logger.warning("BF-918: voice synthesis close failed", exc_info=True)


def _close_music_host(runtime: Any) -> None:
    """AD-1378 S0 (#1935): stop the music host's worker, the pipes and the client's threads.

    Synchronous and idempotent; never raises (a phrase is not worth a failed shutdown). A phrase in flight answers
    ``cancelled``. A runtime without the client, or with music off, has nothing to stop.
    """
    client = getattr(runtime, "music_host", None)
    if not isinstance(client, MusicHostClient):
        return
    try:
        client.close()
    except Exception:
        logger.warning("AD-1378: music host close failed", exc_info=True)


def _close_hearing(runtime: Any) -> None:
    """AD-1378 S1 (#1935): end a listen in flight, then stop the hearing listener.

    Synchronous and idempotent; never raises, and a failure to close the control does not skip the listener. The control
    goes first: it kills the live listen and reports ``listening: false`` with ``ended_by: "shutdown"``. The Captain's mute
    is not touched. A runtime without them (hearing off) has nothing to stop.
    """
    for part, kind in ((getattr(runtime, "hearing_control", None), HearingControl), (getattr(runtime, "hearing_listener", None), HearingListener)):
        if not isinstance(part, kind):
            continue
        try:
            part.close()
        except Exception:
            logger.warning("AD-1378 S1: hearing %s close failed", kind.__name__, exc_info=True)


def _close_lessons(runtime: Any) -> None:
    """AD-1378 S2 (#1935): close the lesson recording store. Writes nothing (D18).

    Synchronous and idempotent; never raises (a lesson is not worth a failed shutdown). A lesson that is open stays open in its
    record. A runtime without the store, or one whose ``lesson_recordings`` is not a store, has nothing to close.
    """
    store = getattr(runtime, "lesson_recordings", None)
    if not isinstance(store, FilesystemRecordingStore):
        return
    try:
        store.close()
    except Exception:
        logger.warning("AD-1378 S2: lesson recording store close failed", exc_info=True)


def _close_attachment_store(runtime: Any) -> None:
    """BF-918 M4 (#1626): stop the attachment store's own I/O threads. Never raises.

    Builds no store. Only ``probos.routers.chat`` builds one, so when that module
    was never imported there is nothing to close (importing it here would load the
    HTTP layer during shutdown for nothing). The store's later users, such as the
    routes and crew work until the pools stop, run on asyncio's default pool.
    """
    chat_router = sys.modules.get("probos.routers.chat")
    if chat_router is None:
        return
    try:
        chat_router.close_attachment_store(runtime)
    except Exception:
        logger.warning("BF-918: attachment store close failed", exc_info=True)


def _memory_field(runtime: Any, name: str, default: float) -> float:
    """BF-291: defensively read a MemoryConfig field with a fallback.

    Direct attribute access raises ``AttributeError`` on Pydantic v2 models
    when the field is absent — which happens transitionally when a process
    started before a new field was added is shutting down with newer
    ``shutdown.py`` code on disk. The ``getattr``-with-default form skips
    Pydantic's strict ``__getattr__`` path entirely.
    """
    cfg = getattr(getattr(runtime, "config", None), "memory", None)
    if cfg is None:
        return default
    return float(getattr(cfg, name, default))


def _grace_seconds(runtime: Any, name: str, default: float) -> float:
    """AD-1270f: strictly read a shutdown grace, in seconds, from MemoryConfig.

    Deliberately not ``_memory_field``: its ``float()`` conversion turns a mock
    config's 2.0 s grace into 1.0 s (``float(MagicMock()) == 1.0``). Only a
    plain, finite ``int`` or ``float`` inside ``[0, default]`` is honoured. A
    missing or unreadable config, a ``bool``, ``nan``, ``inf``, a negative and a
    value above ``default`` all return ``default``, so today's wait is the only
    fallback and a config can shorten it but never extend it. Never raises.

    ``MemoryConfig`` already rejects a non-number when it is validated; this
    read-site check is the second layer, for a mock, a value assigned after
    validation and a process that started before the fields existed.
    """
    try:
        cfg = getattr(getattr(runtime, "config", None), "memory", None)
        value = getattr(cfg, name, default)
    except Exception:
        logger.debug(
            "AD-1270f: memory.%s could not be read; using the %gs default",
            name, default, exc_info=True,
        )
        return default
    if type(value) in (int, float) and 0.0 <= value <= default and math.isfinite(value):
        return float(value)
    logger.debug(
        "AD-1270f: memory.%s (%s) is not a finite number in [0, %g]; using the "
        "%gs default",
        name, type(value).__name__, default, default,
    )
    return default


def _security_field(runtime: Any, name: str, default: float) -> float:
    """AD-1278: the ``_memory_field`` shape for ``SecurityInfraConfig``.

    Same reason as BF-291: a process that started before a field existed is
    shutting down against newer ``shutdown.py`` code on disk, and direct
    attribute access on a Pydantic v2 model raises for the absent field.
    """
    cfg = getattr(getattr(runtime, "config", None), "security_infra", None)
    if cfg is None:
        return default
    return float(getattr(cfg, name, default))


async def _flush_audit_log(runtime: Any) -> None:
    """AD-1278 (BF-780) phase 1: get the bulk of the trail onto disk, EARLY.

    Registration deliberately stays open. ``AuditLog.drain`` closes it, and
    everything that runs after this point -- the pool scaler, the pools and
    intent bus, the knowledge store, the mesh services, the semantic layer --
    can still produce an audit-worthy event. Closing registration here would
    make the most failure-prone stretch of the run the one stretch with no
    durable record, which is where a durability control is least allowed to be
    absent.

    Budget: HALF of ``security_infra.audit_drain_timeout_s``, because phase 2
    gets the full value afterwards and the whole teardown has one budget
    (``_RUNTIME_STOP_BOUND_S`` in ``__main__.py``). On expiry ``flush`` logs and
    returns; phase 2 tries again.
    """
    audit_log = getattr(runtime, "audit_log", None)
    if audit_log is None or not callable(getattr(audit_log, "flush", None)):
        return
    try:
        await audit_log.flush(
            timeout_seconds=_security_field(
                runtime, "audit_drain_timeout_s", 2.0,
            ) / 2.0,
        )
    except Exception:
        logger.warning(
            "AD-1278: the early audit flush failed; the shutdown drain still "
            "gets a full attempt at the same entries.",
            exc_info=True,
        )


async def _drain_audit_log(runtime: Any) -> None:
    """AD-1278 (BF-780) phase 2: flush the audit chain, then close its SQLite handle.

    BF-763 removed the quorum gate on ``run_python`` in exchange for a
    per-execution audit record. Until now nothing drained the writer, so the
    tail of that record died with the process -- the trail was best-effort in
    exactly the moment it was most likely to matter.

    Placed after ``_semantic_layer.stop()`` and before ``runtime._started =
    False``, which is the last point at which anything can append; this is the
    call that closes registration, so nothing that could still append may run
    after it.

    Bounded by ``security_infra.audit_drain_timeout_s`` and log-and-degrade
    throughout: the whole teardown shares one budget (``_RUNTIME_STOP_BOUND_S``
    in ``__main__.py``), and a drain that hangs shutdown is a worse defect than
    the tail it saves.
    ``CancelledError`` is deliberately not caught -- it belongs to the shutdown.
    """
    audit_log = getattr(runtime, "audit_log", None)
    if audit_log is not None and callable(getattr(audit_log, "drain", None)):
        try:
            await audit_log.drain(
                timeout_seconds=_security_field(
                    runtime, "audit_drain_timeout_s", 2.0,
                ),
            )
        except Exception:
            logger.warning(
                "AD-1278: the audit drain failed; entries that had not reached "
                "SQLite are lost at exit. The persistence handle is still "
                "closed below.",
                exc_info=True,
            )
    persistence = getattr(runtime, "audit_log_persistence", None)
    if persistence is None:
        return
    try:
        await persistence.stop()
    except Exception:
        logger.warning(
            "AD-456d: AuditLogPersistence failed to close during shutdown; the "
            "SQLite handle is released at process exit",
            exc_info=True,
        )
    finally:
        runtime.audit_log_persistence = None


async def _cancel_confab_probe_tasks(runtime: Any) -> None:
    """BF-663: cancel and reap every one-shot probe before LLM shutdown.

    Probe tasks depend on ``runtime.llm_client`` and therefore must not be
    folded into the earlier bounded background-task sweep, which can abandon
    tasks after five seconds. Cancellation is unbounded here by design: the
    client remains open until every probe has run its ``finally`` cleanup.
    The production caller closes probe admission synchronously at shutdown
    entry; this helper retains missing-registry tolerance for partial runtimes.
    """
    registry = getattr(runtime, "confab_probe_tasks", None)
    if not registry:
        return

    tasks = tuple(registry)
    cancelled = 0
    for task in tasks:
        if not task.done() and task.cancelling() == 0:
            task.cancel()
            cancelled += 1
    logger.info(
        "BF-663: cancelling and awaiting %d confab probe task(s) before LLM "
        "client shutdown (unfinished=%d)",
        len(tasks), cancelled,
    )

    async def _drain_snapshot() -> list[Any]:
        return await asyncio.gather(*tasks, return_exceptions=True)

    drain_task = asyncio.create_task(
        _drain_snapshot(),
        name="bf663-confab-probe-shutdown-drain",
    )
    try:
        try:
            results = await asyncio.shield(drain_task)
        except asyncio.CancelledError:
            # Preserve the original snapshot drain across outer shutdown
            # cancellation. Re-await the SAME shielded drain without issuing a
            # second cancel to probes already running awaited finally cleanup,
            # then propagate the outer cancellation only after they finish.
            while True:
                try:
                    await asyncio.shield(drain_task)
                    break
                except asyncio.CancelledError:
                    continue
            raise
    finally:
        for task in tasks:
            registry.discard(task)

    failures = [
        result
        for result in results
        if isinstance(result, BaseException)
        and not isinstance(result, asyncio.CancelledError)
    ]
    if failures:
        logger.warning(
            "BF-663: %d confab probe task(s) failed during shutdown cleanup; "
            "all probes are reaped and LLM shutdown will continue",
            len(failures),
        )
    logger.debug(
        "BF-663: reaped %d confab probe task(s) before LLM shutdown "
        "(cancelled=%d failures=%d)",
        len(tasks), cancelled, len(failures),
    )


async def _close_llm_client_after_confab_probes(runtime: Any) -> None:
    """Close the LLM only after the stable confab-probe registry is drained."""
    await _cancel_confab_probe_tasks(runtime)
    await runtime.llm_client.close()


async def _stop_runtime_sqlite_sidecars(
    runtime: Any,
    on_failure: Callable[[str, Any], None] | None = None,
) -> None:
    """Close runtime-owned SQLite services without another lifecycle owner.

    A service whose ``stop()`` raises is logged and the rest are still closed. The runtime
    drops its reference to every one of them either way, so ``on_failure(label, service)``
    is how a startup rollback (BF-882) keeps a failed one, so that the connections it holds
    can be closed from outside; it is None in a normal stop, which behaves as it always did.
    """
    services = (
        ("capability_request_store", "capability request store"),
        ("fault_report_store", "fault report store"),  # AD-1169
        ("approval_authority_store", "approval authority store"),  # AD-1213
        ("decision_pre_clearance_store", "decision pre-clearance store"),  # AD-1214
        ("continue_extension_permit_store", "continue extension permit store"),  # AD-1323
        ("standing_interest_store", "standing interest store"),  # AD-1228
        ("elastic_team_store", "elastic team store"),  # AD-1286
        ("knowledge_edges", "knowledge edge store"),
        ("personal_ontology_prober", "personal ontology prober"),
        ("rejection_cache", "relationship rejection cache"),
    )
    for attribute, label in services:
        service = getattr(runtime, attribute, None)
        if service is None:
            continue
        # BF-1047: a stop that hangs here names the sidecar it was stopping (shutdown_step_reached).
        _record_step_reached(runtime, f"{label} stop")
        try:
            await service.stop()
        except Exception:
            logger.warning(
                "BF-662: failed to close %s during runtime shutdown; "
                "remaining sidecars will still be closed",
                label,
                exc_info=True,
            )
            if on_failure is not None:
                on_failure(label, service)
        finally:
            setattr(runtime, attribute, None)


def _close_sync_store(
    store: Any,
    label: str,
    on_failure: Callable[[str, Any], None] | None = None,
) -> None:
    """BF-881 (#1452): close a SQLite store opened synchronously; log-and-degrade.

    ``ProfileStore`` (``ProbOSRuntime.__init__``), ``ServiceProfileStore`` and
    ``SemanticStore`` each had a ``close()`` that nothing called, so their handles
    stayed open (a held file on Windows) until a garbage collection. A failing close
    must not stop the rest of the teardown. ``on_failure(label, store)`` is how a startup
    rollback (BF-882) keeps a store whose close failed; it is None in a normal stop.
    """
    if store is None:
        return
    try:
        store.close()
    except Exception:
        logger.warning(
            "BF-881: %s failed to close during shutdown; its SQLite handle stays open "
            "until the store is collected. Shutdown continues.",
            label,
            exc_info=True,
        )
        if on_failure is not None:
            on_failure(label, store)


async def _stop_held_start_service(
    runtime: Any,
    *,
    service_attr: str | None,
    start_task_attr: str | None,
    label: str,
) -> None:
    """BF-881 (#1452): stop a service nothing stopped, and the task that started it.

    The AD-641a bridge and the AD-477 Captain's Log and Plan of the Day each have a
    ``stop()`` that no shutdown step called, and the AD-733c-5 repoint dropped the only
    reference to the AD-733c-2 ship-level perception controller, so five loops outlived
    ``stop()``. A pending start task is cancelled first, so a service that has not begun
    never does. ``stop()`` is awaited only when it is a coroutine function, which skips a
    ``MagicMock`` runtime double (BF-254).

    AD-477's ``stop()`` cancels its loop and awaits it, so the loop's own
    ``CancelledError`` propagates out of ``stop()`` by contract. That one is swallowed. A
    cancellation that arrives while this runs is not: the running task's cancel count is
    compared with its count at entry, because ``stop()`` is typically awaited from a task
    that was already cancelled (BF-303: the operator's Ctrl+C), whose count is above zero
    for the whole teardown. Any other failure is logged and shutdown continues. Both
    attributes are cleared either way.
    """
    # AD-738g S2 (#1662): no service_attr for a task that has no service (the Kokoro warm-up).
    service = getattr(runtime, service_attr, None) if service_attr else None
    start_task = getattr(runtime, start_task_attr, None) if start_task_attr else None
    stop = getattr(service, "stop", None)
    start_pending = isinstance(start_task, asyncio.Task) and not start_task.done()
    stop_awaitable = inspect.iscoroutinefunction(stop)
    # AD-738g S2 (#1662): a task-only row (no service) reaches the finally even when its task has
    # ended, so the attribute is cleared; there is nothing to cancel, await or stop.
    task_only = service_attr is None and start_task is not None
    if not (start_pending or stop_awaitable or task_only):
        return

    current = asyncio.current_task()
    cancelling_at_entry = current.cancelling() if current is not None else 0

    def _outer_cancel_arrived() -> bool:
        return current is not None and current.cancelling() > cancelling_at_entry

    try:
        if start_pending:
            start_task.cancel()
            try:
                await start_task
            except asyncio.CancelledError:
                if _outer_cancel_arrived():
                    raise
            except Exception:
                logger.warning(
                    "BF-881: the %s start task failed while it was cancelled for "
                    "shutdown; stop() is still attempted",
                    label,
                    exc_info=True,
                )
        if stop_awaitable:
            try:
                await stop()
            except asyncio.CancelledError:
                if _outer_cancel_arrived():
                    raise
            except Exception:
                logger.warning(
                    "BF-881: %s.stop() failed during shutdown; its background loop may "
                    "run until the event loop closes. Shutdown continues.",
                    label,
                    exc_info=True,
                )
    finally:
        if service is not None and service_attr:
            setattr(runtime, service_attr, None)
        if start_task is not None and start_task_attr:
            setattr(runtime, start_task_attr, None)


def _direct_connections(
    component: Any,
) -> tuple[list[tuple[str, Any]], list[tuple[str, Any]]]:
    """The sqlite connections ``component`` holds as plain attributes: (aiosqlite, raw sqlite3).

    One level, no deeper. A deliberate failure-path exception to the rule that nothing reads
    another object's private attributes (Open/Closed, Law of Demeter). Only a startup
    rollback uses it, for a component whose ``stop()`` has failed and is never asked again
    (see ``_RollbackSteps``), so what it holds can only be released from outside. An aiosqlite
    connection's worker thread is non-daemon: left open it keeps the interpreter from exiting
    and holds the database file (a lock, on Windows), so the rollback closes it through its
    own public ``close()``, which aiosqlite runs on that worker thread after any statement in
    flight. A raw ``sqlite3.Connection`` is only reported: it has no thread, and closing it
    from the event-loop thread while a statement runs on another thread crashed the
    interpreter (an access violation), so it is never closed here. Nothing is traversed: a
    connection held deeper than one attribute level (inside another object, a list or a dict)
    is not found, and neither is any resource that is not a sqlite connection, or a component
    that has no ``__dict__``.
    """
    import aiosqlite  # here, not at module level: only a failed rollback needs it

    # Deliberate failure-path exception to the no-private-attribute rule: this component's
    # own stop() has failed, so what it holds is read off it instead of asked for.
    try:
        attributes = list(vars(component).items())
    except TypeError:  # no ``__dict__`` (a ``__slots__`` class): nothing to scan
        return [], []
    closable = [(name, value) for name, value in attributes if isinstance(value, aiosqlite.Connection)]
    raw = [(name, value) for name, value in attributes if isinstance(value, sqlite3.Connection)]
    return closable, raw


async def _await_it(awaitable: Awaitable[Any]) -> Any:
    """A coroutine around any awaitable: ``create_task`` takes only a coroutine."""
    return await awaitable


def _reap_abandoned(task: asyncio.Task[Any]) -> None:
    """Done-callback of an abandoned task: let go of it and read its outcome.

    Nobody awaits an abandoned task, and an exception nobody retrieves is only logged when
    the task is garbage collected. A task that ends in an error is named in a warning.
    """
    _abandoned_tasks.discard(task)
    if task.cancelled():
        return
    error = task.exception()
    if error is not None:
        logger.warning(
            "BF-882: the abandoned rollback action %r ended later with %s: %s; the rollback "
            "had already gone on without it.",
            task.get_name(), type(error).__name__, error,
        )


def _abandon_last_resort(task: asyncio.Task[Any], what: str, reason: str) -> None:
    """Give up on a last-resort close: ask it to cancel, do not wait for it, keep it alive.

    The cancellation is requested and never awaited, because the ``finally`` of an aiosqlite
    ``close()`` queued behind a running statement blocks until that statement ends, which
    would otherwise hold the whole rollback. The task stays in ``_abandoned_tasks`` until it
    ends, so the loop's weak reference is not all that holds it. It is cooperative: it awaits
    a plain future, so a second cancellation, which is what ``asyncio.run`` sends every
    pending task when the loop shuts down, ends it at once. Only a caller that has let this
    cancellation be delivered first can rely on that (see ``_RollbackSteps._bounded``).
    """
    if task.done():
        _reap_abandoned(task)
        return
    task.cancel()
    _abandoned_tasks.add(task)
    task.add_done_callback(_reap_abandoned)
    logger.warning(
        "BF-882: %s was abandoned: %s. Its cancellation was requested but is not awaited, "
        "so it may still be running; what it holds stays held until it ends. The rollback "
        "goes on without it.",
        what, reason,
    )


def _record_step_reached(runtime: Any, step: str) -> None:
    """BF-1047 (#2106): keep on the runtime the name of the teardown step shutdown() is entering.

    ``_RollbackSteps`` calls it for every named step it guards and ``_stop_runtime_sqlite_sidecars``
    for each sidecar it stops, so the name is that of the last step entered, finished or not.
    """
    runtime._shutdown_step_reached = step


def shutdown_step_reached(runtime: Any) -> str:
    """BF-1047 (#2106): the last named teardown step ``shutdown()`` entered on ``runtime``.

    The names are the labels of the ``steps(...)`` guards in ``shutdown()`` and ``"<label> stop"`` for
    each runtime SQLite sidecar. Work outside those guards (the Phase 1 waits and consolidation, the
    AD-825 drain, the AD-824 sweep, the AD-820 marker, the AD-573 freeze) has no name here; its INFO
    lines in probos.log place it. Returns "" when the attribute is absent or is not a str: a runtime
    whose shutdown() has entered no named step, or a test double that answers every name.
    """
    step = getattr(runtime, "_shutdown_step_reached", "")
    return step if isinstance(step, str) else ""


def shutdown_has_started(runtime: Any) -> bool:
    """BF-1047 (#2106): True once a ``shutdown()`` of ``runtime`` has passed its BF-598 guard.

    ``shutdown()`` sets ``_shutdown_started`` before its first await, so of the callers that read False
    and then call ``runtime.stop()`` with no await in between, exactly one runs the teardown. Only the
    bool True counts: a runtime built before the field existed, or a test double that answers every
    name, reads False.
    """
    return getattr(runtime, "_shutdown_started", False) is True


class _RollbackSteps:
    """BF-882 (#1419): ``shutdown()``'s steps, best-effort in a rollback, transparent otherwise.

    ``with steps("name", component):`` around one teardown step records the step's name on the
    runtime given to the guard (``shutdown_step_reached``, BF-1047) and does nothing else when
    ``rollback`` is False, so a normal stop is the function it was: a failing step
    propagates, with the same traceback and the same log lines. In a rollback a step that
    raises is logged, naming the step and the exception, and the rollback goes on to the
    next one. A rollback tears down a boot that failed halfway, so any component may be
    half built; one that cannot stop must not leave every later store, pool and agent
    running, because their non-daemon aiosqlite workers keep the interpreter from exiting
    and a Yeoman that never stops keeps the AD-766 slot.

    The component of a failed step is kept on a list this object owns, once per component.
    ``shutdown()`` drops the runtime's own reference to a component whether or not its stop
    succeeded, which would leave nobody able to release one that failed. A stop() that failed
    is untrusted and is never called again: it can hang, and one that ignores cancellation
    can never be ended, which keeps ``asyncio.run`` (it cancels and awaits every pending task
    when it shuts the loop down) and so the interpreter from ending. What the component
    holds is released from outside instead. After the last step, ``settle_failed`` closes the
    aiosqlite connections the component holds directly as attributes, so their non-daemon
    worker threads cannot keep the process alive. Each close runs as a task of its own for at
    most ``_LAST_RESORT_SECONDS`` and is abandoned, not awaited, when that is up
    (``_bounded``), so no component can hold the rollback.

    Residual, by design: a component whose ``stop()`` fails is not retried, and only its
    directly held aiosqlite connections are closed. One that holds its connection deeper than
    one attribute level (inside another object, a list or a dict), or a resource that is not an
    aiosqlite connection (a thread, a task, a file), is not released, and a non-daemon thread
    among it can still keep the process alive. A raw ``sqlite3.Connection`` held directly by
    such a component is reported and left open: closing it from the event-loop thread while a
    statement runs on another thread crashed the interpreter. It has no worker thread, so it
    cannot keep the process alive; its file stays held until the connection is collected or
    the process exits. An abandoned close keeps running until its statement ends. Each such
    component is named in a warning.

    Cancellation follows the BF-881 rule. The cancel count of the running task is taken
    when the teardown begins. A ``CancelledError`` while that count is unchanged is not a
    request to stop this task (a component re-raising its own loop's cancellation, as
    AD-477's ``stop()`` does by contract), so it is logged like any other failure. One that
    arrives after the count has risen is the caller's cancellation and propagates.
    """

    def __init__(self, rollback: bool, runtime: Any = None) -> None:
        self._rollback = rollback
        # BF-1047: the runtime whose step record each named step updates, in a normal stop and in a
        # rollback alike. None (a guard built on its own, as some tests do) records nothing.
        self._runtime = runtime
        # Only a rollback reads the running task: a normal stop must not depend on it.
        self._task = asyncio.current_task() if rollback else None
        self._cancelling_at_entry = (
            self._task.cancelling() if self._task is not None else 0
        )
        # (step, component) of each step that failed, once per component, in the order they failed.
        self._failed: list[tuple[str, Any]] = []

    def __call__(
        self, step: str, component: Any = None,
    ) -> contextlib.AbstractContextManager[None]:
        if self._runtime is not None:
            _record_step_reached(self._runtime, step)
        if not self._rollback:
            return contextlib.nullcontext()
        return self._best_effort(step, component)

    def keep_failed(self, step: str, component: Any) -> None:
        """Keep a component whose failed stop the caller logged and swallowed itself."""
        if self._rollback:
            self._remember(step, component)

    def failure_sink(
        self, *, action: str = "stop",
    ) -> Callable[[str, Any], None] | None:
        """The callback for a helper that logs and swallows a failed stop itself.

        ``action`` is the verb of the step's name (``"<label> <action>"``). None outside a
        rollback, so the helper then behaves exactly as it always did.
        """
        if not self._rollback:
            return None

        def keep(label: str, component: Any) -> None:
            self._remember(f"{label} {action}", component)

        return keep

    def _remember(self, step: str, component: Any) -> None:
        if component is None or any(kept is component for _, kept in self._failed):
            return
        self._failed.append((step, component))

    def _outer_cancel_arrived(self) -> bool:
        return (
            self._task is not None
            and self._task.cancelling() > self._cancelling_at_entry
        )

    @contextlib.contextmanager
    def _best_effort(
        self, step: str, component: Any = None,
    ) -> Iterator[None]:
        try:
            yield
        except asyncio.CancelledError:
            if self._outer_cancel_arrived():
                raise
            self._remember(step, component)
            logger.warning(
                "BF-882: startup rollback step %r ended in a CancelledError nobody asked "
                "this task for; it may not have released everything. The rollback "
                "continues with the next step.",
                step,
                exc_info=True,
            )
        except Exception as error:
            self._remember(step, component)
            logger.warning(
                "BF-882: startup rollback step %r raised %s: %s; it may not have "
                "released everything. The rollback continues with the next step.",
                step,
                type(error).__name__,
                error,
                exc_info=True,
            )

    async def settle_failed(self) -> None:
        """After the last step: close the aiosqlite connections each failed component holds directly.

        A component whose stop() failed is never asked again (see the class docstring); what
        it holds is released from outside. Each aiosqlite connection it holds directly is
        closed, the close bounded, abandoned if it is not done in time, and logged by
        component, step and attribute; a raw sqlite3 connection is reported and left open.
        Only the caller's own cancellation escapes this.
        """
        failed, self._failed = self._failed, []
        for step, component in failed:
            await self._close_direct_connections(step, component)

    async def _bounded(self, awaitable: Awaitable[Any], what: str) -> bool:
        """Await ``awaitable`` for at most ``_LAST_RESORT_SECONDS``: True if it finished, False if abandoned.

        It runs as a task of its own and is waited for with ``asyncio.wait``, which stops
        waiting when the time is up and never waits for the task to finish cancelling.
        ``asyncio.wait_for`` does wait for that, and the ``finally`` of an aiosqlite close
        queued behind a running statement blocks until the statement ends, so the whole
        rollback (the audit drain, ``_started = False``) waited as long as the statement ran.
        When the time is up the task is cancelled but not awaited, kept in ``_abandoned_tasks``
        until it ends, and named in a warning. A task that finished gives its own outcome
        here: its exception, or ``CancelledError`` if it ended cancelled by itself. A
        ``CancelledError`` from the wait itself is the caller's own cancellation: the task is
        abandoned and it propagates.

        Only for an awaitable that honours cancellation: the abandoned task outlives the
        rollback, and ``asyncio.run`` cancels and awaits every pending task when it shuts the
        loop down, so one that ignored it would keep the interpreter from exiting.
        """
        task = asyncio.create_task(_await_it(awaitable), name=f"bf882-last-resort {what}")
        try:
            await asyncio.wait({task}, timeout=_LAST_RESORT_SECONDS)
        except asyncio.CancelledError:
            _abandon_last_resort(task, what, "the rollback itself was cancelled while waiting for it")
            raise
        if not task.done():
            _abandon_last_resort(task, what, f"it did not finish within {_LAST_RESORT_SECONDS:g}s")
            # One loop iteration so the cancellation just requested is DELIVERED now: two that
            # arrive before the task runs are folded into one, and the close would then block in
            # its finally, which the cancellation the loop's shutdown sends could no longer end.
            await asyncio.sleep(0)
            return False
        task.result()
        return True

    async def close_if_left_open(self, step: str, component: Any) -> None:
        """Close any aiosqlite connection ``component`` still holds directly, silently if it holds none.

        For a component whose stop is made inside a helper that swallows the failure and then
        drops the runtime's reference, at a call site that cannot hand the failure over (the
        audit log's persistence, whose call AD-1278 pins). Capture the component before the helper
        runs and call this after it: a component that stopped holds no connection and costs nothing.
        """
        if self._rollback and component is not None:
            await self._close_direct_connections(
                step, component, why="left its connection open", quiet=True,
            )

    async def _close_direct_connections(
        self, step: str, component: Any, *, why: str = "failed", quiet: bool = False,
    ) -> None:
        name = type(component).__name__
        closable, raw = _direct_connections(component)
        if not quiet:
            for attribute, connection in raw:
                logger.warning(
                    "BF-882: last-resort leaves %s.%s open: it is a raw %s.%s and rollback "
                    "step %r %s. A raw sqlite3 connection is never closed from the event-loop "
                    "thread, because a statement may be running on another thread and closing "
                    "the connection under it crashes the interpreter. It has no worker thread, "
                    "so it cannot keep the process alive; its file stays held until the "
                    "connection is collected or the process exits.",
                    name, attribute, type(connection).__module__, type(connection).__name__,
                    step, why,
                )
        if not closable:
            if not quiet:
                logger.warning(
                    "BF-882: rollback step %r %s and %s holds no aiosqlite connection as "
                    "a direct attribute to close. Anything else it holds (a raw sqlite3 "
                    "connection, a connection deeper than one attribute level, a thread, a "
                    "task, another resource) stays held until the process exits, and a "
                    "non-daemon worker thread among it can keep the process from exiting.",
                    step, why, name,
                )
            return
        for attribute, connection in closable:
            logger.warning(
                "BF-882: last-resort close of %s.%s (%s.%s): rollback step %r %s, so its "
                "connection is closed directly instead of being left open with its worker "
                "thread.",
                name, attribute, type(connection).__module__, type(connection).__name__,
                step, why,
            )
            what = f"last-resort close of {name}.{attribute} (after step {step!r})"
            with self._best_effort(what):
                await self._bounded(connection.close(), what)


async def _quiesce_surviving_agents(runtime: Any, steps: _RollbackSteps) -> None:
    """BF-882 (#1419): stop every agent a failed pool stop left running. Rollback only.

    ``ResourcePool`` unwires an agent from the mesh before it stops it and keeps
    ownership when the unwire fails, so such an agent (the singleton YeomanAgent among
    them) survives ``_stop_pools_and_drain_intent_bus`` still running and still holding
    whatever it holds. A rollback has no later retry, so each is stopped here, and only
    then can its own ``stop()`` release what only it can (the Yeoman slot is freed after
    the agent has stopped, never before). The ownership policy is unchanged: nothing is
    unregistered and the pool is retained. A failing stop is logged, the next agent is
    still stopped, and the agent is kept with every other component whose stop failed, so
    that the aiosqlite connections it holds directly are closed at the end of the rollback.
    It is not asked to stop again.
    """
    for agent in list(runtime.registry.all()):
        if not getattr(agent, "is_alive", False):
            continue
        with steps(
            f"force-stop agent {getattr(agent, 'id', '?')} "
            f"({getattr(agent, 'agent_type', '?')})",
            agent,
        ):
            await agent.stop()


async def _cancel_knowledge_store_commit(runtime: Any, steps: _RollbackSteps) -> None:
    """bf-985 F3 (#1820, #1967): cancel the store's armed commit timer; wait, bounded. Rollback only.

    A normal stop's ``flush()`` cancels the knowledge store's debounce timer and waits for the
    commit the timer started before it commits the session. A rollback persists nothing (BF-882),
    so it skips ``flush()``, and before F3 it left the timer armed: a write in the failed boot then
    fired its commit up to ``commit_debounce_seconds`` later, into whatever ran next in the process,
    on the repository the next boot uses. This cancels the timer without committing and waits, at
    most ``_KNOWLEDGE_COMMIT_WAIT_SECONDS``, for a commit already started. It never cancels that
    commit: past the bound it warns and the commit runs on after ``start()`` re-raises. A write
    after this call, from a task the runtime does not own or stops later (a designed agent's QA
    run, the task scheduler), arms a new timer, as after ``flush()`` (#1820). It is a function of
    its own, as ``_quiesce_surviving_agents`` is, because only a rollback runs it.
    """
    store = runtime._knowledge_store
    if not store:
        return
    with steps("knowledge store commit cancel", store):
        await store.cancel_pending_commit(timeout_seconds=_KNOWLEDGE_COMMIT_WAIT_SECONDS)


async def _stop_pools_and_drain_intent_bus(
    runtime: Any,
) -> asyncio.CancelledError | None:
    """Stop every pool and always drain IntentBus before transport shutdown."""
    deferred_cancellation: asyncio.CancelledError | None = None
    for name, pool in list(runtime.pools.items()):
        try:
            await pool.stop()
        except asyncio.CancelledError as exc:
            deferred_cancellation = exc
            logger.warning(
                "Pool %r completed its cancellation-safe stop but shutdown "
                "cancellation is deferred until transport teardown completes",
                name,
            )
        except Exception:
            logger.exception(
                "Pool %r failed to stop; retaining runtime ownership while "
                "remaining pools and transport teardown continue",
                name,
            )
        else:
            runtime.pools.pop(name, None)

    intent_bus = getattr(runtime, "intent_bus", None)
    if intent_bus is not None and hasattr(intent_bus, "drain_pending_tasks"):
        try:
            await intent_bus.drain_pending_tasks(timeout_seconds=5.0)
        except asyncio.CancelledError as exc:
            deferred_cancellation = deferred_cancellation or exc
            logger.warning(
                "IntentBus cleanup drain was cancelled; deferring cancellation "
                "until transport teardown completes"
            )
        except Exception:
            logger.warning(
                "IntentBus cleanup drain failed before NATS shutdown; "
                "continuing transport teardown",
                exc_info=True,
            )
    return deferred_cancellation


async def shutdown(
    runtime: ProbOSRuntime, reason: str = "", *, rollback: bool = False,
) -> None:
    """Graceful shutdown of all pools, mesh services, and persistence.

    ``rollback=True`` (BF-882, #1419) is the teardown of a ``start()`` that failed or was
    cancelled (``startup/rollback.py``). It releases everything the partial boot started,
    in this same order, and persists nothing: no session consolidation, no AD-820
    integrity marker, no knowledge-store or working-memory write, no "Entering Stasis"
    post, no proactive-cooldown write, no Bridge Alert ``save_state()`` and no Night Orders
    expiry, because none of those is a release and a boot that never completed has no
    session to record. (A write the Bridge Alert service makes itself during the rollback,
    at a Captain's change or a reported post, stands: BF-1017 S4.) The one record it
    does touch is ``session_last.json``: refreshed when it exists (BF-137, a failed start
    must not leave the previous session's timestamp to inflate the next stasis) and never
    created, because the next boot reads ANY record as a stasis recovery. Everything else
    runs: both waits, the BF-296 and BF-602 quiesce, the AD-824/825 sweeps, the AD-1278
    flush and drain, the event-log rows and the LLM close. Every step is best-effort
    (``_RollbackSteps``): one that raises is logged by name and the rollback goes on,
    because a half-built component may not be able to stop and must not leave every later
    store, pool and agent running. The component of a failed step is kept (this function
    drops the runtime's own reference to every component, stopped or not) and, at the end
    of the rollback, has the aiosqlite connections it holds directly as attributes closed as
    a last resort, so that their non-daemon worker threads cannot keep the process alive. A
    stop() that failed is never called again: it is untrusted, and one that ignores
    cancellation can never be ended, which keeps ``asyncio.run`` (it cancels and awaits every
    pending task when it shuts the loop down) and so the interpreter from ending. Each close
    runs as a task of its own, bounded and abandoned (not awaited) when the time is up, so
    none can hold the rollback. Residual: a component whose stop() fails is not retried, and
    only its directly held aiosqlite connections are closed. One that also holds its
    connection deeper than one attribute level, or a resource that is not an aiosqlite
    connection, can still keep the process alive (a non-daemon thread among it); a raw
    ``sqlite3.Connection`` it holds is reported and left open (closing one from the loop
    thread while a statement runs on another thread crashed the interpreter; it has no
    thread, so it only holds its file until it is collected or the process exits). Each is
    named in a warning. The BF-598 and ``_started`` guards are bypassed, because the
    runtime a rollback tears down is by definition one ``stop()`` would skip.
    ``rollback=False`` (the default) is the unchanged shutdown.
    """
    # BF-598: idempotency guard. A second shutdown() invocation (a duplicate
    # SIGTERM during Windows sleep/wake, or a retried stop()) must NOT re-run
    # teardown. The first invocation already consolidated and wrote the AD-820
    # integrity marker; re-running finds the cognitive subsystems torn down,
    # skips consolidation, and would DOWNGRADE the clean marker to partial —
    # the root cause of the recurring boot refusal. Use getattr-with-default so
    # a process that started before this field existed still degrades safely.
    if getattr(runtime, "_shutdown_started", False) and not rollback:
        logger.info(
            "BF-598: shutdown() re-entered (reason=%r); first invocation already "
            "ran — skipping teardown and preserving the AD-820 marker.",
            reason,
        )
        return
    runtime._shutdown_started = True
    deferred_shutdown_cancellation: asyncio.CancelledError | None = None
    steps = _RollbackSteps(rollback, runtime=runtime)
    if rollback:
        # A rollback is the teardown of a start that failed. Set here as well as by
        # rollback_failed_start so that a direct call is flagged too: two steps below must
        # keep their AST shape (tests/test_ad654d_internal_emitters.py executes them with
        # only ``runtime``, ``logger`` and ``asyncio``), so they read this instead of ``steps``.
        runtime._start_failed = True

    crew_orchestrator = getattr(runtime, "crew_orchestrator", None)
    crew_close = (
        getattr(crew_orchestrator, "close_scheduling", None)
        if crew_orchestrator is not None
        else None
    )
    crew_stop = (
        getattr(crew_orchestrator, "stop", None)
        if crew_orchestrator is not None
        else None
    )
    if callable(crew_close):
        with steps("crew scheduling close"):
            crew_close()

    # BF-663: close the public probe-scheduling gate synchronously at shutdown
    # entry, before the first await. This makes the later registry snapshot a
    # stable shutdown barrier instead of a point-in-time view that fan-out can
    # append to while teardown is in progress. The method also requests
    # cancellation immediately, preventing a registered-but-not-started probe
    # from beginning after shutdown starts.
    with steps("confab probe scheduling close"):
        runtime.close_confab_probe_scheduling()

    # AD-1246 / #1417: fire the kill switch of every run_python child the service
    # tracks, long and inline, before anything awaits, and refuse any new one. A
    # sandbox child survives its parent's os._exit, and nothing later tries to
    # stop it. The kill reaches what SubprocessSandbox._kill reaches; on Windows
    # a process the child started itself survives it.
    long_runs = getattr(runtime, "execution_long_runs", None)
    if isinstance(long_runs, LongRunService):
        with steps("run_python long-run close"):
            long_runs.close("shutdown")

    # BF-135: Persist session record FIRST — synchronous file write, microseconds.
    # Must happen before any async operations (Ward Room, event log) because
    # __main__.py enforces a 60s timeout on stop() (`_RUNTIME_STOP_BOUND_S`; the
    # 5s there bounds `adapter.stop()`, a different call). If Ward Room
    # create_thread() or event log writes are slow, the timeout cancels stop()
    # and the session record is never written — causing stale stasis duration on
    # next boot.
    # BF-137: Write session record even on partial boots (before _started guard)
    # so that failed startups don't leave a stale timestamp that inflates
    # stasis duration on the next successful boot.
    # BF-065: Write to runtime._data_dir directly (not knowledge_store).
    try:
        session_path = runtime._data_dir / "session_last.json"
        if rollback and not session_path.exists():
            # BF-882: a rollback refreshes a session record that exists (BF-137: a failed
            # start must not leave the previous session's timestamp to inflate the next
            # boot's stasis) but never creates one. cognitive_services reads ANY record
            # as a stasis recovery, so one written by a boot that never completed would
            # turn a maiden voyage into one.
            logger.info(
                "BF-882: startup rollback found no session record and does not create "
                "one; the next boot is still a first boot."
            )
        else:
            session_record = {
                "session_id": runtime._session_id,
                "start_time_utc": runtime._start_time_wall,
                "shutdown_time_utc": time.time(),
                "uptime_seconds": time.monotonic() - runtime._start_time,
                "agent_count": len([a for a in runtime.registry.all() if is_crew_agent(a, runtime.ontology)]),
                "reason": reason,
            }
            session_path.write_text(json.dumps(session_record, indent=2))
    except Exception as e:
        logger.debug("AD-502: Session record persistence failed: %s", e)

    if crew_stop is not None and asyncio.iscoroutinefunction(crew_stop):
        with steps("crew orchestrator stop", crew_orchestrator):
            await crew_stop()

    # AD-1246: bounded, and returns without suspending when no tracked run is in flight.
    if isinstance(long_runs, LongRunService):
        with steps("run_python long-run settle"):
            await long_runs.wait_settled(LONG_RUN_SETTLE_SECONDS)

    if not runtime._started and not rollback:
        return

    if rollback:
        logger.info(
            "BF-882: rolling back a failed start (reason=%r); stopping everything the "
            "partial boot started. Nothing is persisted and no shutdown marker is written.",
            reason,
        )
    else:
        logger.info("ProbOS shutting down...")

    try:
        await runtime.event_log.log(category="system", event="stopping")
    except (asyncio.CancelledError, Exception):
        pass  # event log may be unavailable during shutdown

    # BF-1047 slice 2a (#2106): save working memory here, before the Ward Room post, the grace waits
    # and Phase 1. A stop that ends in the steps above is not covered. Live stops ended in Phase 1
    # and in Phase 2, before the freeze near the end was reached.
    await _freeze_working_memory(runtime, rollback=rollback, early=True)

    # AD-435 + AD-502: Announce shutdown to Ward Room (stasis protocol). Not in a
    # rollback (BF-882): a boot that never completed has no session to put into stasis.
    if not rollback and runtime.ward_room and runtime.ward_room.is_started:
        try:
            all_hands = await runtime.ward_room.get_channel_by_name("All Hands")
            if all_hands:
                    msg = (
                        "Attention all hands: The ship is entering stasis. "
                        "All cognitive processes will be suspended. "
                        "Your memories and identity will be preserved. "
                        "When the system resumes, you will be informed of the stasis duration."
                    )
                    if reason:
                        msg += f" Reason: {reason}"
                    await runtime.ward_room.create_thread(
                        channel_id=all_hands.id,
                        author_id="system",
                        author_callsign="Ship's Computer",
                        title="Entering Stasis",
                        body=msg,
                        thread_mode="announce",
                        max_responders=0,
                    )
        except Exception:
            pass  # Shutdown cleanup — don't block shutdown

    # AD-435: Grace period for in-flight DB writes to complete.
    # AD-1270f: MemoryConfig.shutdown_write_grace_s; its default (1.0) is also its
    # maximum, so production timing is unchanged.
    _write_grace = _grace_seconds(
        runtime, "shutdown_write_grace_s", SHUTDOWN_WRITE_GRACE_S,
    )
    logger.info("Shutdown grace period (%gs)...", _write_grace)
    await asyncio.sleep(_write_grace)

    # Cancel periodic flush — BF-099: await cancellation before trust writes
    if hasattr(runtime, '_flush_task'):
        flush_cancelled = False
        with steps("periodic flush task cancel"):
            runtime._flush_task.cancel()
            flush_cancelled = True
        # Not awaited when the cancel itself failed in a rollback: the task would still be
        # running, and waiting for it would hang the very teardown that must end.
        if flush_cancelled:
            try:
                await runtime._flush_task
            except (asyncio.CancelledError, Exception):
                pass

    # ── Phase 1: Critical Persistence ──────────────────────────────────
    # Dream consolidation + episodic memory close MUST complete before the
    # __main__.py timeout expires. Moved ahead of service stops (BF-207).
    # AD-820: consolidation timeout is now configurable (default 30s, was a
    # hardcoded 2s that tore ChromaDB's HNSW index when the dream cycle had
    # real work — see #750). The status of this phase is written to
    # shutdown_status.json at the end so the next boot can refuse to start
    # if consolidation didn't complete.
    import time as _time
    _phase1_start = _time.monotonic()
    # AD-820: track whether consolidation completed fully so we can stamp
    # the right integrity marker before exit.
    _consolidation_result: str = "skipped"

    _shutdown_consolidation_timeout = _memory_field(
        runtime, "shutdown_consolidation_timeout_s", 30.0,
    )

    # BF-296 Phase A: close the IntentBus to new dispatches BEFORE the
    # DreamScheduler quiesce + explicit dream_cycle below. Without this,
    # cognitive agent action loops continue to receive proactive_think /
    # ward_room_notification intents during consolidation. Their writes
    # to ChromaDB / Ward Room / Notebook stores compete with dream_cycle's
    # consolidation writes → torn HNSW → AD-820 ``consolidation_result=failed``
    # (see #771, 2026-05-23 10:39 UTC partial-shutdown reproduction).
    #
    # Honest-degrade: if the bus or method is absent (transitional running
    # processes started before BF-296 shipped), we log and proceed — the
    # AD-825 quiesce + AD-824 cancel sweep below remain the fallback.
    try:
        intent_bus = getattr(runtime, "intent_bus", None)
        if intent_bus is not None and hasattr(intent_bus, "close_to_new_dispatches"):
            intent_bus.close_to_new_dispatches()
            # Brief grace so already-fanned-out broadcast() handlers and
            # in-flight cognitive queue items finish their writes before
            # consolidation starts. AD-1270f: MemoryConfig.shutdown_dispatch_grace_s;
            # its default (2.0) is also its maximum, so production timing is unchanged.
            _dispatch_grace = _grace_seconds(
                runtime, "shutdown_dispatch_grace_s", SHUTDOWN_DISPATCH_GRACE_S,
            )
            await asyncio.sleep(_dispatch_grace)
            logger.info(
                "BF-296 Phase A: intent dispatch closed; "
                "%gs grace for in-flight handlers complete",
                _dispatch_grace,
            )
    except Exception:
        logger.warning(
            "BF-296 Phase A: failed to close intent bus; "
            "proceeding to consolidation (concurrent-write hazard)",
            exc_info=True,
        )

    # BF-602: Quiesce Ward Room routing alongside the intent-dispatch close.
    # The explicit dream_cycle below makes agents post to the Ward Room during
    # consolidation; each post schedules a coalesce timer (AD-616) that fires
    # ~200ms later. If the ward_room DB connection is torn down before the timer
    # fires, route_event() crashes inside aiosqlite ("no active connection") as
    # an unretrieved fire-and-forget task exception. stop() sets the suppression
    # flag and cancels all pending coalesce timers + in-flight _fire() tasks.
    # Honest-degrade: absent on transitional procs started before BF-602.
    try:
        _wrr = getattr(runtime, "ward_room_router", None)
        if _wrr is not None and hasattr(_wrr, "stop"):
            _wrr.stop()
            logger.info("BF-602: Ward Room routing quiesced for shutdown")
    except Exception:
        logger.warning(
            "BF-602: failed to quiesce Ward Room routing; "
            "proceeding (coalesce-timer race hazard)",
            exc_info=True,
        )

    # AD-825: quiesce the DreamScheduler monitor loop BEFORE the
    # explicit dream_cycle below. Without this, the monitor loop can
    # run its own dream_cycle concurrently with the explicit one, and
    # the two writers collide on the same Chroma collection — torn
    # HNSW index → AD-820 ``consolidation_result=failed``. We give it
    # the configured drain budget; if it doesn't exit cleanly we log
    # and proceed (the AD-824 cancel sweep will reap it later).
    if runtime.dream_scheduler:
        try:
            _drain_budget = _memory_field(
                runtime, "shutdown_drain_timeout_s", 30.0,
            )
            _ok = await runtime.dream_scheduler.stop_gracefully(
                timeout=_drain_budget,
            )
            if _ok:
                logger.info(
                    "AD-825: DreamScheduler quiesced within %.1fs", _drain_budget,
                )
            else:
                logger.warning(
                    "AD-825: DreamScheduler did not quiesce within %.1fs; "
                    "proceeding to explicit consolidation (concurrent-write hazard)",
                    _drain_budget,
                )
        except Exception:
            logger.warning(
                "AD-825: DreamScheduler.stop_gracefully raised; "
                "proceeding to explicit consolidation",
                exc_info=True,
            )

    # Tier 3: Shutdown consolidation — flush remaining episodes (AD-288)
    # Must run BEFORE pools stop (consolidation may trigger Ward Room
    # notifications) and BEFORE the LLM client is closed.
    # AD-959: call the LEAN ``consolidate_for_shutdown`` path, NOT the full
    # ``dream_cycle``. The full cycle's per-cluster LLM calls (procedure
    # extraction, spaced-retrieval therapy, …) routinely overran the 30s
    # budget at real episode volume, leaving an AD-820 ``partial`` marker
    # that refuses the next boot (and historically tore the HNSW index,
    # #750). The lean path runs only the cheap in-memory learning-weight
    # updates (micro-dream Hebbian replay + prune + trust) and makes no
    # episodic-collection writes, so it finishes well under budget; the
    # deferred idle-time steps re-run on the next dream cycle.
    if rollback:
        # BF-882: a boot that never completed has no session to consolidate, and the
        # AD-820 marker below describes that consolidation, so neither runs.
        logger.info(
            "BF-882: startup rollback skips session consolidation and the AD-820 "
            "integrity marker."
        )
    elif runtime.dream_scheduler and runtime.episodic_memory:
        logger.info(
            "Consolidating session memories (lean, budget=%.0fs)...",
            _shutdown_consolidation_timeout,
        )
        try:
            # BF-303: shutdown() is typically awaited from a task that's
            # already in cancelled state (operator Ctrl+C cancels the outer
            # server task; the `finally:` block then awaits us). Every await
            # in a cancelled task re-raises CancelledError, which kills the
            # consolidation's in-flight writes. Spawn it in a FRESH task and
            # shield the await so it runs to completion independent of the
            # outer cancel state. The wait_for still bounds total time via
            # the configured budget (now a safety net the lean path won't hit).
            _dream_task = asyncio.create_task(
                runtime.dream_scheduler.engine.consolidate_for_shutdown(),
                name="shutdown-dream-cycle",
            )
            try:
                report = await asyncio.wait_for(
                    asyncio.shield(_dream_task),
                    timeout=_shutdown_consolidation_timeout,
                )
            except asyncio.CancelledError:
                # Outer task cancelled us; let consolidation finish (shield
                # gave us this chance). Wait for it to complete, but bound
                # by the same budget so a stuck consolidation doesn't hang
                # shutdown indefinitely.
                logger.info(
                    "BF-303: shutdown task cancelled mid-consolidation; "
                    "awaiting consolidation completion under the same %.0fs budget",
                    _shutdown_consolidation_timeout,
                )
                try:
                    report = await asyncio.wait_for(
                        _dream_task, timeout=_shutdown_consolidation_timeout,
                    )
                except asyncio.TimeoutError:
                    _dream_task.cancel()
                    raise
            logger.info(
                "Session consolidation complete: replayed=%d strengthened=%d pruned=%d",
                report.episodes_replayed,
                report.weights_strengthened,
                report.weights_pruned,
            )
            _consolidation_result = "full"
        except asyncio.TimeoutError:
            logger.warning(
                "Shutdown consolidation timed out (%.0fs limit) — "
                "partial consolidation completed",
                _shutdown_consolidation_timeout,
            )
            _consolidation_result = "partial"
        except (asyncio.CancelledError, Exception) as e:
            # BF-302: include exc_info so we can see WHAT inside consolidation
            # actually fails. Previously this swallowed the traceback and
            # only logged the exception's str(), which is empty for many
            # exception types (KeyError, AssertionError without msg, etc.).
            logger.warning(
                "Shutdown consolidation failed: %s",
                e or type(e).__name__,
                exc_info=True,
            )
            _consolidation_result = "failed"

    else:
        # AD-828a: the consolidation gate skipped. Log WHICH component was
        # absent so the next recurrence is diagnosable instead of silent.
        _ds_present = runtime.dream_scheduler is not None
        _em_present = getattr(runtime, "episodic_memory", None) is not None
        # AD-828b: distinguish "killed before the cognitive layer was wired"
        # (startup_incomplete — recoverable, the shutdown handler below still
        # closes episodic memory cleanly and AD-822b's HNSW probe is the boot
        # backstop) from a deliberately disabled subsystem (leave "skipped").
        _startup_done = getattr(runtime, "_startup_complete", True)
        if not _startup_done:
            _consolidation_result = "startup_incomplete"
            logger.warning(
                "AD-828: consolidation skipped because startup never completed "
                "(dream_scheduler=%s episodic_memory=%s, _startup_complete=False). "
                "Classifying as startup_incomplete — boot will be permitted; the "
                "AD-822b HNSW structural probe remains the integrity backstop.",
                _ds_present, _em_present,
            )
        else:
            logger.warning(
                "AD-828: consolidation skipped with startup complete "
                "(dream_scheduler=%s episodic_memory=%s). Leaving "
                "consolidation_result=%r — subsystem appears disabled or "
                "torn down early.",
                _ds_present, _em_present, _consolidation_result,
            )

    # BF-662: EvolutionStore may own a second PersistentClient on the same data
    # root. Release it before episodic Chroma shutdown so Windows does not retain
    # a competing handle during critical persistence cleanup.
    if getattr(runtime, "evolution_store", None) is not None:
        try:
            runtime.evolution_store.stop()
        except Exception:
            logger.warning(
                "BF-662: EvolutionStore stop failed before episodic shutdown; "
                "critical persistence cleanup will continue",
                exc_info=True,
            )
        runtime.evolution_store = None

    # BF-207: Close episodic memory (ChromaDB) immediately after dream
    # consolidation — this is the critical operation that caused hash mismatches
    # when it was positioned after ~25 service stops.
    if runtime.episodic_memory:
        with steps("episodic memory stop", runtime.episodic_memory):
            await runtime.episodic_memory.stop()

    # AD-455: stop red team campaign loop
    if hasattr(runtime, "red_team_lead") and runtime.red_team_lead is not None:
        with steps("red team lead stop", runtime.red_team_lead):
            await runtime.red_team_lead.stop()

    # AD-541f: Stop eviction audit log (companion to episodic memory)
    _eviction_audit = getattr(runtime, "_eviction_audit", None)
    if _eviction_audit is not None:
        with steps("eviction audit log stop", _eviction_audit):
            await _eviction_audit.stop()
        runtime._eviction_audit = None

    _phase1_elapsed = _time.monotonic() - _phase1_start
    logger.info("BF-207: Phase 1 (Critical Persistence) completed in %.1fs", _phase1_elapsed)

    # AD-825: drain phase — let write-holding background loops finish
    # their current operation (Chroma add/upsert, SQLite checkpoint,
    # tar snapshot) before the AD-824 cancel sweep below force-cancels
    # them. Tasks that don't drain within the budget fall through to
    # cancel — drain is best-effort, cancel is the fallback. The drain
    # phase must NEVER raise out of shutdown(); on error we log and
    # proceed so the AD-820 marker still gets written.
    drain_tasks = getattr(runtime, "_drain_tasks", None)
    if drain_tasks:
        try:
            runtime._signal_drain_stop()
            pending_snapshot = list(drain_tasks)
            if pending_snapshot:
                _drain_budget = _memory_field(
                    runtime, "shutdown_drain_timeout_s", 30.0,
                )
                logger.info(
                    "AD-825: draining %d write-holding task(s) (budget=%.1fs)",
                    len(pending_snapshot), _drain_budget,
                )
                _, _pending = await asyncio.wait(
                    pending_snapshot, timeout=_drain_budget,
                )
                for _task in _pending:
                    logger.warning(
                        "AD-825: drain task %s did not exit within %.1fs; "
                        "falling through to AD-824 cancel sweep",
                        _task.get_name(), _drain_budget,
                    )
        except Exception:
            # Drain must never block the AD-820 marker — log and proceed
            # to the cancel sweep.
            logger.warning(
                "AD-825: drain phase raised; proceeding to cancel sweep",
                exc_info=True,
            )

    # AD-824: cancel registered long-lived background loops so the
    # AD-820 marker write below is never blocked by a stuck task. We
    # snapshot the set into a list because the done-callback mutates it.
    # AD-825: this also catches any drain-tagged tasks that didn't exit
    # cleanly within the drain budget — drain was best-effort, this is
    # the fallback. We sweep _drain_tasks here too for that reason.
    background_tasks = getattr(runtime, "_background_tasks", None)
    drain_tasks_remaining = getattr(runtime, "_drain_tasks", None)
    pending_snapshot: list[asyncio.Task] = []
    if background_tasks:
        pending_snapshot.extend(background_tasks)
    if drain_tasks_remaining:
        pending_snapshot.extend(drain_tasks_remaining)
    # AD-1240: the workspace result store drains its own reaper when it is stopped, after
    # the pools (its publishers) have stopped. Cancelling the reaper here would latch the
    # store unavailable while they still run, so its tasks are not part of this sweep. The
    # owner is read once: the one excluded here is the one stopped below.
    workspace_results = resolve_workspace_results(runtime)
    workspace_tasks = workspace_results.background_tasks
    pending_snapshot = [task for task in pending_snapshot if task not in workspace_tasks]
    if pending_snapshot:
        for _task in pending_snapshot:
            _task.cancel()
        try:
            _, _pending = await asyncio.wait(pending_snapshot, timeout=5.0)
            for _task in _pending:
                logger.warning(
                    "AD-824: background task %s did not exit within 5s; abandoning",
                    _task.get_name(),
                )
        except Exception:
            # Sweep must never block the AD-820 marker — log and move on.
            logger.warning("AD-824: background-task sweep raised", exc_info=True)

    # AD-820: write shutdown integrity marker so the next boot can detect a
    # clean vs. partial shutdown BEFORE opening ChromaDB. If consolidation
    # was 'full', the marker is 'clean'; otherwise 'partial' and the next
    # boot refuses to start unless --force-unclean is passed.
    try:
        from probos.shutdown_integrity import (
            mark_clean_shutdown,
            mark_dirty_shutdown,
            read_shutdown_status,
        )
        _data_dir = getattr(runtime, "_data_dir", None)
        if _data_dir is not None and not rollback:
            if _consolidation_result == "full":
                mark_clean_shutdown(
                    _data_dir,
                    consolidation_result="full",
                    note="phase1_ok",
                )
            elif _consolidation_result == "skipped":
                # BF-598: a SKIP means the cognitive subsystems were absent, so
                # nothing was written to the HNSW index — this event cannot
                # corrupt it. Never let a skip DOWNGRADE an existing
                # clean/rebuilt marker (that is the recurring boot-refusal bug).
                # If no clean marker exists, fall through to the dirty write so a
                # genuinely-disabled-episodic first boot still surfaces honestly.
                _existing = read_shutdown_status(_data_dir)
                if _existing.get("status") == "clean" or _existing.get(
                    "consolidation_result"
                ) in ("full", "rebuilt"):
                    logger.info(
                        "BF-598: consolidation skipped but a clean marker already "
                        "exists (consolidation=%s); preserving it — a skip cannot "
                        "tear the index.",
                        _existing.get("consolidation_result"),
                    )
                else:
                    mark_dirty_shutdown(
                        _data_dir,
                        consolidation_result="skipped",
                        note=f"phase1_elapsed={_phase1_elapsed:.1f}s",
                    )
            else:
                # partial / failed / startup_incomplete → unchanged behaviour
                mark_dirty_shutdown(
                    _data_dir,
                    consolidation_result=_consolidation_result,  # type: ignore[arg-type]
                    note=f"phase1_elapsed={_phase1_elapsed:.1f}s",
                )
    except Exception:
        logger.warning(
            "AD-820: failed to record shutdown integrity marker (continuing)",
            exc_info=True,
        )

    # ── Phase 2: Service Cleanup ───────────────────────────────────────

    # BF-662 lifecycle: these runtime-owned SQLite services were
    # opened during startup but had no shutdown owner. Their non-daemon
    # aiosqlite workers kept pytest alive after all assertions completed.
    with steps("runtime SQLite sidecars stop"):
        await _stop_runtime_sqlite_sidecars(runtime, on_failure=steps.failure_sink())

    # Stop ACM (AD-427)
    if runtime.acm:
        with steps("ACM stop", runtime.acm):
            await runtime.acm.stop()
        runtime.acm = None

    # Close the Captain's stop record (AD-1343). The runtime keeps the service: its
    # in-memory view goes on refusing a stopped agent until the process ends.
    agent_stops = getattr(runtime, "agent_stops", None)
    if agent_stops is not None:
        with steps("agent stop record stop", agent_stops):
            await agent_stops.stop()

    # Stop Visiting Officer registry (AD-701)
    vo_registry = getattr(runtime, "visiting_officers", None)
    if vo_registry is not None:
        with steps("visiting officer registry stop", vo_registry):
            await vo_registry.stop()
        runtime.visiting_officers = None

    # Stop Workflow Cron scheduler (AD-707)
    wfc = getattr(runtime, "workflow_cron", None)
    if wfc is not None:
        with steps("workflow cron stop", wfc):
            await wfc.stop()
        runtime.workflow_cron = None

    # AD-1346 M3c (R6, D61): the shadow service is closed first, so from here on a shadow call returns None
    # without deciding, counting or offering; each seam's own stop check is unaffected. Then the recorder's
    # last flush, then the store it writes (AD-1346 M3b). Each is read with getattr, as agent_stops is above,
    # so a runtime without them closes and stops nothing here.
    shadow_service = getattr(runtime, "admission_service", None)
    if shadow_service is not None:
        shadow_service.close()
    shadow_recorder = getattr(runtime, "admission_shadow_recorder", None)
    if shadow_recorder is not None:
        with steps("admission shadow recorder stop", shadow_recorder):
            await shadow_recorder.stop()
        runtime.admission_shadow_recorder = None
    shadow_store = getattr(runtime, "admission_shadow_store", None)
    if shadow_store is not None:
        with steps("admission shadow store stop", shadow_store):
            await shadow_store.stop()
        runtime.admission_shadow_store = None

    # Stop Identity Registry (AD-441)
    if runtime.identity_registry:
        with steps("identity registry stop", runtime.identity_registry):
            await runtime.identity_registry.stop()
        runtime.identity_registry = None
        runtime.identity_service = None  # AD-1346 M1a: the facade holds the registry; released with it
        runtime.admission_service = None  # AD-1346 M3a: the service holds the facade; released with it

    # Stop SIF (AD-370)
    if runtime.sif:
        with steps("SIF stop", runtime.sif):
            await runtime.sif.stop()
        runtime.sif = None

    # Stop InitiativeEngine (AD-381)
    if runtime.initiative:
        with steps("initiative engine stop", runtime.initiative):
            await runtime.initiative.stop()
        runtime.initiative = None

    from probos.recreation.turns import RecreationTurns

    # BF-882: these two statements are best-effort in a rollback, like every other step,
    # but they are executed on their own by tests/test_ad654d_internal_emitters.py with
    # only ``runtime``, ``logger`` and ``asyncio`` in scope, so they read the runtime's own flag
    # (set by the rollback) instead of the ``steps`` guard. A CancelledError is never
    # swallowed here: turns.stop() does synchronous work and AgentCognitiveQueue.shutdown()
    # waits with asyncio.wait, so neither re-raises a cancellation of its own, and the only
    # one that can arrive is the caller's.
    recreation = getattr(runtime, "recreation_service", None)
    if recreation is not None:
        turns: RecreationTurns = recreation.turns
        try:
            await turns.stop()
        except Exception:
            if not getattr(runtime, "_start_failed", False):
                raise
            logger.warning(
                "BF-882: startup rollback step 'recreation turns stop' raised; it may "
                "not have released everything. The rollback continues with the next step.",
                exc_info=True,
            )

    # AD-654b: Shutdown cognitive queues (before proactive loop stops). BF-1047 slice 2b (#2106): tell
    # all of them first, without an await in between, so that the turn in flight is each member's last;
    # then wait for all of them at once. Each gives its turn 10 s and then 5 s to end; one after another,
    # those waits added up with the number of busy crew members. A queue that raises is reported after
    # all of them have stopped.
    if hasattr(runtime, 'intent_bus') and runtime.intent_bus:
        queues = list(runtime.intent_bus._agent_queues.items())
        for _, queue in queues:
            # A console that started before this build loads this code only now, at its stop, and its queues
            # have no such method (BF-291 has the same for config fields): only their shutdown() tells them, so
            # such a queue can still start waiting turns until that first runs, in the wait below.
            request = getattr(queue, "request_shutdown", None)
            if request is not None:
                request()
        outcomes = await asyncio.gather(
            *(queue.shutdown() for _, queue in queues), return_exceptions=True,
        )
        for (agent_id, _), outcome in zip(queues, outcomes, strict=True):
            if not isinstance(outcome, BaseException):
                continue
            if not isinstance(outcome, Exception) or not getattr(runtime, "_start_failed", False):
                raise outcome
            logger.warning(
                "BF-882: startup rollback step 'cognitive queue shutdown' raised for "
                "agent %s; it may not have released everything. The rollback continues "
                "with the next step.",
                agent_id,
                exc_info=outcome,
            )
        logger.info("Shutdown: cognitive queues stopped")

    # AD-743: Stop ConversationPacingScheduler (cancels any pending follow-ups)
    _pacing = getattr(runtime, "conversation_pacing_scheduler", None)
    if _pacing is not None:
        try:
            await _pacing.stop()
        except Exception:
            logger.warning(
                "AD-743: ConversationPacingScheduler stop failed", exc_info=True
            )
        runtime.conversation_pacing_scheduler = None

    # BF-881 (#1452): the AD-641a bridge and the AD-477 Captain's Log and Plan of the
    # Day each have a stop() that no step here called, so their loops (and a start task
    # that had not run yet) outlived the runtime.
    for _service_attr, _start_task_attr, _service_label in (
        ("observability_bridge", "observability_bridge_start_task",
         "AD-641a ObservabilityBridge"),
        ("captains_log_service", "captains_log_start_task",
         "AD-477 CaptainsLogService"),
        ("plan_of_day_service", "plan_of_day_start_task",
         "AD-477 PlanOfDayService"),
        # AD-738g S2 (#1662): the Kokoro warm-up has no service to stop. Its task is cancelled and
        # awaited here, before _close_voice_synthesis below stops the worker it may be talking to.
        (None, "voice_prewarm_task", "AD-738g S2 Kokoro prewarm"),
    ):
        await _stop_held_start_service(
            runtime,
            service_attr=_service_attr,
            start_task_attr=_start_task_attr,
            label=_service_label,
        )

    # Stop Proactive Cognitive Loop (Phase 28b)
    if runtime.proactive_loop:
        # AD-415: Persist proactive cooldown overrides before stopping (not in a rollback)
        if not rollback and runtime._knowledge_store and runtime.proactive_loop._agent_cooldowns:
            try:
                await runtime._knowledge_store.store_cooldowns(runtime.proactive_loop._agent_cooldowns.copy())
            except Exception:
                logger.warning("Failed to persist proactive cooldowns", exc_info=True)
        with steps("proactive loop stop", runtime.proactive_loop):
            await runtime.proactive_loop.stop()
        runtime.proactive_loop = None

    # BF-1017 S4 (#1909): write the Bridge Alert state after the proactive loop, the divergence producer, has stopped.
    # Not in a rollback (see the docstring). getattr: ProbOSRuntime.stop() imports this module inside the function
    # (runtime.py), so the first stop after an upgrade runs this code against the BridgeAlertService class the
    # vessel booted with, which has no save_state; that stop writes no state file and goes on (the BF-291 case).
    _save_bridge_alert_state = getattr(getattr(runtime, "bridge_alerts", None), "save_state", None)
    if not rollback and callable(_save_bridge_alert_state):
        _save_bridge_alert_state()

    # AD-471: Stop watch manager and expire Night Orders
    if hasattr(runtime, 'watch_manager') and runtime.watch_manager:
        with steps("watch manager stop", runtime.watch_manager):
            await runtime.watch_manager.stop()
        runtime.watch_manager = None
    if not rollback and hasattr(runtime, '_night_orders_mgr') and runtime._night_orders_mgr:
        if runtime._night_orders_mgr.active:
            runtime._night_orders_mgr.expire()

    # AD-733c-2: stop the perception mode controller's idle watchdog.
    if (
        hasattr(runtime, 'perception_mode_controller')
        and runtime.perception_mode_controller is not None
    ):
        try:
            await runtime.perception_mode_controller.stop()
        except Exception:
            logger.warning("AD-733c-2: mode_controller.stop() failed", exc_info=True)
        runtime.perception_mode_controller = None

    # AD-733c-5: stop per-agent engagement controllers.
    _engagement = getattr(runtime, 'perception_engagement_registry', None)
    if _engagement is not None:
        for _aid, _ctrl in _engagement.all_controllers().items():
            try:
                await _ctrl.stop()
            except Exception:
                logger.warning(
                    "AD-733c-5: per-agent controller stop failed agent=%s",
                    _aid, exc_info=True,
                )
        runtime.perception_engagement_registry = None

    # BF-881 (#1452): the AD-733c-5 repoint above replaces the singleton the block before
    # it stopped, so the ship-level AD-733c-2 controller (kept on this attribute by
    # finalize) had no other owner and its idle watchdog outlived the runtime.
    await _stop_held_start_service(
        runtime,
        service_attr="perception_default_controller",
        start_task_attr=None,
        label="AD-733c-2 ship-level perception controller",
    )

    # AD-706b: Stop browser recording reaper (background retention sweeper)
    if hasattr(runtime, 'recording_reaper') and runtime.recording_reaper is not None:
        try:
            await runtime.recording_reaper.stop()
        except Exception:
            logger.warning("AD-706b: recording_reaper.stop() failed", exc_info=True)
        runtime.recording_reaper = None

    # BF-918: stop the resident Piper processes and the voice executor.
    _close_voice_synthesis(runtime)
    _close_music_host(runtime)
    _close_hearing(runtime)  # the control first: it ends a listen in flight; the listener's worker dies with it
    _close_lessons(runtime)  # closes the recording store and writes nothing (D18)

    # AD-733-1: Stop attachment retention reaper.
    if hasattr(runtime, 'attachment_reaper') and runtime.attachment_reaper is not None:
        try:
            await runtime.attachment_reaper.stop()
        except Exception:
            logger.warning("AD-733-1: attachment_reaper.stop() failed", exc_info=True)

    # BF-918 M4 (#1626): then the store's own I/O threads. Its later users (routes,
    # crew work until the pools stop) run on asyncio's default pool.
    _close_attachment_store(runtime)

    # AD-1019c: Stop MCP workbench idle-TTL reaper (before the bridge/stores it
    # drives are torn down). Idempotent; honest-degrade on failure.
    if getattr(runtime, 'mcp_workbench_reaper', None) is not None:
        try:
            await runtime.mcp_workbench_reaper.stop()
        except Exception:
            logger.warning(
                "AD-1019c: mcp_workbench_reaper.stop() failed", exc_info=True
            )
        runtime.mcp_workbench_reaper = None
        runtime.mcp_workbench = None

    # AD-986d: Stop transcript retention reaper.
    if hasattr(runtime, 'transcript_reaper') and runtime.transcript_reaper is not None:
        try:
            await runtime.transcript_reaper.stop()
        except Exception:
            logger.warning("AD-986d: transcript_reaper.stop() failed", exc_info=True)
        runtime.transcript_reaper = None

    # BF-1009 (#1895): stop the Ship's Records history watch. A reading already in its thread finishes there.
    # Read with getattr, as its neighbours are: shutdown's hosts include partially built runtimes.
    records_watch = getattr(runtime, "records_history_watch", None)
    if records_watch is not None:
        try:
            await records_watch.stop()
        except Exception:
            logger.warning("BF-1009: records_history_watch.stop() failed", exc_info=True)
        runtime.records_history_watch = None

    # AD-1449 (#1949): stop the alerts of second instances before the Ward Room that they post to. A delivery in progress is
    # cancelled; what the start found and nobody was told stays owed in the witness. getattr, as its neighbours.
    instance_alerts = getattr(runtime, "instance_alerts", None)
    if instance_alerts is not None:
        try:
            await instance_alerts.stop()
        except Exception:
            logger.warning("AD-1449: instance_alerts.stop() failed", exc_info=True)
        runtime.instance_alerts = None

    # AD-628i S2 (#1928): stop the drill due check before the Ward Room it posts to and the store it writes. A
    # pass in progress is cancelled; a drill it was executing stays scheduled.
    _drill_due_checker = getattr(runtime, "drill_due_checker", None)
    if _drill_due_checker is not None:
        with steps("drill due checker stop", _drill_due_checker):
            await _drill_due_checker.stop()
        runtime.drill_due_checker = None

    # AD-1270 (#1324): stop the working-memory cognition cycle before working memory is frozen below.
    await _stop_working_memory_cognition(runtime)

    # AD-876: Stop the board-reconciler cadence ticker (Quartermaster).
    if getattr(runtime, "board_reconciler_ticker", None) is not None:
        try:
            await runtime.board_reconciler_ticker.stop()
        except Exception:
            logger.warning(
                "AD-876: board_reconciler_ticker.stop() failed", exc_info=True
            )
        runtime.board_reconciler_ticker = None

    # BF-1165 (#1419 F-1): end the board passes that others began (a removal's event, local or over NATS; an intent)
    # before the store they write is stopped below. NATS stops later than the store, so the Quartermaster itself
    # refuses what still arrives.
    quartermaster = getattr(runtime, "board_quartermaster", None)
    if quartermaster is not None:
        try:
            await quartermaster.stop_passes()
        except Exception:
            logger.warning(
                "BF-1165: board_quartermaster.stop_passes() failed; a board pass may outlive its store", exc_info=True
            )
        runtime.board_quartermaster = None

    # AD-1230: stop holding degraded turns. ``stop()`` posts into every thread
    # that is still waiting — the Captain was promised an answer, so a restart
    # must say so rather than drop the promise silently.
    if getattr(runtime, "deferred_turn_queue", None) is not None:
        try:
            await runtime.deferred_turn_queue.stop()
        except Exception:
            logger.warning(
                "AD-1230: deferred_turn_queue.stop() failed; held turns may not "
                "have been reported into their threads", exc_info=True
            )
        runtime.deferred_turn_queue = None

    # AD-818 (#751): Stop schema-version sidecar (R2). Unlike ParticipantIndex
    # (owned by EpisodicMemory.stop()), this store has no owner — left unstopped
    # its aiosqlite WAL connection holds schema_versions.db-wal/-shm locks, a
    # real test-isolation hazard on Windows.
    if getattr(runtime, "schema_version_store", None) is not None:
        try:
            await runtime.schema_version_store.stop()
        except Exception:
            logger.warning("AD-818: schema_version_store.stop() failed", exc_info=True)
            steps.keep_failed("schema version store stop", runtime.schema_version_store)

    # AD-751: Stop desktop UX surface (tray, hotkey, autostart, notifications)
    if hasattr(runtime, 'hotkey_listener') and runtime.hotkey_listener is not None:
        try:
            await runtime.hotkey_listener.stop_listening()
        except Exception:
            logger.warning("AD-751: hotkey_listener.stop_listening() failed", exc_info=True)
        runtime.hotkey_listener = None
    
    if hasattr(runtime, 'desktop_lifecycle') and runtime.desktop_lifecycle is not None:
        try:
            await runtime.desktop_lifecycle.release_lock()
        except Exception:
            logger.warning("AD-751: desktop_lifecycle.release_lock() failed", exc_info=True)
        runtime.desktop_lifecycle = None
        runtime.attachment_reaper = None

    # Stop Persistent Task Store (Phase 25a)
    if runtime.persistent_task_store:
        with steps("persistent task store stop", runtime.persistent_task_store):
            await runtime.persistent_task_store.stop()
        runtime.persistent_task_store = None

    # Stop Workforce Scheduling Engine (AD-496)
    if runtime.work_item_store:
        with steps(
            "crew session delivery close",
            getattr(runtime, "crew_session_delivery_service", None),
        ):
            await _close_crew_session_delivery(runtime)
        work_runner = getattr(runtime, "agent_work_runner", None)
        if work_runner is not None:
            with steps("agent work runner stop", work_runner):
                await work_runner.stop()
            runtime.agent_work_runner = None  # AD-1347 S3: its runs end before the store they write closes
        with steps("workforce store stop", runtime.work_item_store):
            await runtime.work_item_store.stop()
        runtime.work_item_store = None
        runtime.agent_work = None  # AD-1347 S1: the service holds the store; released with it

    # Stop build dispatcher (AD-375)
    if runtime.build_dispatcher:
        with steps("build dispatcher stop", runtime.build_dispatcher):
            await runtime.build_dispatcher.stop()
        runtime.build_dispatcher = None
        runtime.build_queue = None

    # Disconnect service profiles (AD-382)
    from probos.agents.http_fetch import HttpFetchAgent
    from probos.cognitive.standing_orders import set_directive_store

    HttpFetchAgent.set_admission(None)  # AD-1346 M3e3b (D203): the egress sink's class-level service, released with the runtime's
    HttpFetchAgent.set_profile_store(None)
    # BF-881 (#1452): HttpFetchAgent was disconnected above and reads the store only in
    # synchronous code, so nothing can reach the store once it is closed.
    _close_sync_store(
        getattr(runtime, "service_profiles", None),
        "AD-382 ServiceProfileStore",
        on_failure=steps.failure_sink(action="close"),
    )
    runtime.service_profiles = None

    _release_order_reviews(runtime)  # AD-1382: before the store they read goes

    # Disconnect directive store (AD-386)
    if runtime.directive_store:
        set_directive_store(None)
        with steps("directive store close", runtime.directive_store):
            runtime.directive_store.close()
        runtime.directive_store = None

    # AD-596b: Disconnect cognitive skill catalog from standing orders
    from probos.cognitive.standing_orders import set_skill_catalog
    set_skill_catalog(None)

    # AD-596c: Clear skill bridge reference (stateless, no teardown needed)
    runtime.skill_bridge = None

    # Stop Ward Room (AD-407)
    if runtime.ward_room:
        with steps("ward room prune loop stop", runtime.ward_room):
            await runtime.ward_room.stop_prune_loop()
        with steps("ward room stop", runtime.ward_room):
            await runtime.ward_room.stop()
        runtime.ward_room = None

    # Stop Drift Scheduler (AD-566c) -- before the qualification store and (AD-1457, #2325) before the journal: a check that
    # is cancelled within a crew member's turn still writes the receipt of that turn.
    drift_sched = getattr(runtime, "_drift_scheduler", None)
    if drift_sched is not None:
        with steps("drift scheduler stop", drift_sched):
            await drift_sched.stop()
        runtime._drift_scheduler = None

    # Stop Cognitive Journal (AD-431). The writer of receipts goes first (AD-1457): a turn that still runs finds none at
    # its end. Then the receipts that are being written are waited for: no queue holds a chat or a peer's request.
    from probos.cognitive.perception_receipts import perception_receipts_of

    receipts = perception_receipts_of(runtime)
    runtime.perception_receipts = None
    if receipts is not None:
        await receipts.drain()  # bounded, and it raises nothing of its own
    if runtime.cognitive_journal:
        with steps("cognitive journal stop", runtime.cognitive_journal):
            await runtime.cognitive_journal.stop()
        runtime.cognitive_journal = None

    # AD-622: Clearance grant store
    if hasattr(runtime, 'clearance_grant_store') and runtime.clearance_grant_store:
        with steps("clearance grant store stop", runtime.clearance_grant_store):
            await runtime.clearance_grant_store.stop()
        runtime.clearance_grant_store = None

    # AD-904: Clinical notes store
    if hasattr(runtime, 'clinical_notes_store') and runtime.clinical_notes_store:
        with steps("clinical notes store stop", runtime.clinical_notes_store):
            await runtime.clinical_notes_store.stop()
        runtime.clinical_notes_store = None

    # AD-423b: Tool permission store
    if hasattr(runtime, 'tool_permission_store') and runtime.tool_permission_store:
        with steps("tool permission store stop", runtime.tool_permission_store):
            await runtime.tool_permission_store.stop()
        runtime.tool_permission_store = None

    # AD-1278 phase 1: get the bulk of the audit trail onto disk while the
    # system is still fully alive. Registration stays OPEN -- pools, the intent
    # bus and the mesh services all tear down below and can still append.
    with steps("AD-1278 early audit flush"):
        await _flush_audit_log(runtime)

    # AD-983b: Skill grant store (per-agent cognitive-skill grants)
    if getattr(runtime, 'skill_grant_store', None):
        with steps("skill grant store stop", runtime.skill_grant_store):
            await runtime.skill_grant_store.stop()
        runtime.skill_grant_store = None

    # AD-1005/AD-1007: Intent grant store (per-agent mesh-capability grants)
    if getattr(runtime, 'intent_grant_store', None):
        with steps("intent grant store stop", runtime.intent_grant_store):
            await runtime.intent_grant_store.stop()
        runtime.intent_grant_store = None
        runtime.hook_bus = None  # AD-1012

    # AD-1328 S2b: command approval store (approvals of escalated commands and their runs)
    if getattr(runtime, 'command_approval_store', None):
        with steps("command approval store stop", runtime.command_approval_store):
            await runtime.command_approval_store.stop()
        runtime.command_approval_store = None
        runtime.command_escalations = None

    # AD-1154: Action approval store (standing, TTL-bounded action approvals)
    if getattr(runtime, 'action_approval_store', None):
        with steps("action approval store stop", runtime.action_approval_store):
            await runtime.action_approval_store.stop()
        runtime.action_approval_store = None

    # AD-1015: MCP server registration store (runtime-mutable MCP registrations)
    if getattr(runtime, 'mcp_server_store', None):
        with steps("MCP server store stop", runtime.mcp_server_store):
            await runtime.mcp_server_store.stop()
        runtime.mcp_server_store = None

    # AD-1019b: department-tier grant + tool-risk stores
    if getattr(runtime, 'department_tool_grant_store', None):
        with steps("department tool grant store stop", runtime.department_tool_grant_store):
            await runtime.department_tool_grant_store.stop()
        runtime.department_tool_grant_store = None
    if getattr(runtime, 'mcp_tool_risk_store', None):
        with steps("MCP tool risk store stop", runtime.mcp_tool_risk_store):
            await runtime.mcp_tool_risk_store.stop()
        runtime.mcp_tool_risk_store = None

    # Stop Counselor Profile Store (AD-503)
    if runtime._counselor_profile_store:
        with steps("counselor profile store stop", runtime._counselor_profile_store):
            await runtime._counselor_profile_store.stop()
        runtime._counselor_profile_store = None

    # Stop Procedure Store (AD-533)
    if runtime._procedure_store:
        with steps("procedure store stop", runtime._procedure_store):
            await runtime._procedure_store.stop()
        runtime._procedure_store = None

    # Stop Drift Scheduler (AD-566c) — before qualification store
    # -- done further up (AD-1457), before the journal stops.

    # AD-628i: stop the drill calendar's store: the queued change-record rows are committed, then the
    # handle is released. The calendar and LIMDU keep their in-memory drills.
    _drill_calendar_store = getattr(runtime, "drill_calendar_store", None)
    if _drill_calendar_store is not None:
        with steps("drill calendar store stop", _drill_calendar_store):
            await _drill_calendar_store.stop()
        runtime.drill_calendar_store = None

    # Stop Qualification Store (AD-566a)
    qual_store = getattr(runtime, "_qualification_store", None)
    if qual_store is not None:
        with steps("qualification store stop", qual_store):
            await qual_store.stop()
        runtime._qualification_store = None
        runtime._qualification_harness = None

    # Stop Retrieval Practice Engine (AD-541c)
    if hasattr(runtime, '_retrieval_practice_engine') and runtime._retrieval_practice_engine:
        with steps("retrieval practice engine stop", runtime._retrieval_practice_engine):
            await runtime._retrieval_practice_engine.stop()
        runtime._retrieval_practice_engine = None

    # Stop Activation Tracker (AD-567d)
    _activation_tracker = getattr(runtime, "_activation_tracker", None)
    if _activation_tracker is not None:
        with steps("activation tracker stop", _activation_tracker):
            await _activation_tracker.stop()
        runtime._activation_tracker = None

    # Stop Cognitive Skill Catalog (AD-596a)
    if runtime.cognitive_skill_catalog:
        with steps("cognitive skill catalog stop", runtime.cognitive_skill_catalog):
            await runtime.cognitive_skill_catalog.stop()
        runtime.cognitive_skill_catalog = None

    # Stop Skill Framework (AD-428)
    if runtime.skill_service:
        with steps("skill service stop", runtime.skill_service):
            await runtime.skill_service.stop()
        runtime.skill_service = None
    if runtime.skill_registry:
        with steps("skill registry stop", runtime.skill_registry):
            await runtime.skill_registry.stop()
        runtime.skill_registry = None

    # Stop Assignment Service (AD-408)
    if runtime.assignment_service:
        with steps("assignment service stop", runtime.assignment_service):
            await runtime.assignment_service.stop()
        runtime.assignment_service = None

    # Stop red team agents
    for agent in runtime.red_team_agents:
        with steps(f"red team agent {agent.id} stop", agent):
            await agent.stop()
        with steps(f"red team agent {agent.id} unregister"):
            await runtime.registry.unregister(agent.id)
    runtime.red_team_agents.clear()

    # Stop pool scaler before stopping pools
    if runtime.pool_scaler:
        with steps("pool scaler stop", runtime.pool_scaler):
            await runtime.pool_scaler.stop()
        runtime.pool_scaler = None

    # Stop federation
    federation_telemetry_relay = getattr(
        runtime,
        "federation_telemetry_relay",
        None,
    )
    if federation_telemetry_relay:
        with steps("federation telemetry relay stop", federation_telemetry_relay):
            await federation_telemetry_relay.stop()
        runtime.federation_telemetry_relay = None
    identity_exchange = getattr(runtime, "federation_identity_exchange", None)
    if identity_exchange is not None:  # AD-1198 slice 2a: no resync outlives the bridge and the transport it uses
        with steps("federation identity exchange stop", identity_exchange):
            await identity_exchange.stop()
        runtime.federation_identity_exchange = None
    if runtime.federation_bridge:
        with steps("federation bridge stop", runtime.federation_bridge):
            await runtime.federation_bridge.stop()
        runtime.federation_bridge = None
    remote_avatar_telemetry_cache = getattr(
        runtime,
        "remote_avatar_telemetry_cache",
        None,
    )
    if remote_avatar_telemetry_cache:
        with steps("remote avatar telemetry cache clear"):
            remote_avatar_telemetry_cache.clear()
    if runtime._federation_transport:
        with steps("federation transport stop", runtime._federation_transport):
            await runtime._federation_transport.stop()
        runtime._federation_transport = None
    runtime.federation_peer_requests = None  # AD-1198 nothing is signed or admitted over a stopped seam

    # AD-573: Freeze all agent working memory before pools stop. BF-1047 slice 2a (#2106): this is
    # the second write of the stop. It replaces what the early one saved, so a stop that gets here
    # keeps what the last turns added.
    await _freeze_working_memory(runtime, rollback=rollback, early=False)

    # BF-1018: stop the vessel clock: the heartbeat ends and a final last-alive mark is written.
    # BF-1041: the same commit marks this run's stop clean, so the step follows the working-memory
    # freeze above: a stop that ends before the freeze leaves the run marked running, and the next
    # boot reads it as unclean. The runtime drops its reference, as for every component; a consumer
    # that holds the clock keeps converting from the intervals in memory.
    _vessel_clock = getattr(runtime, "vessel_clock", None)
    if _vessel_clock is not None:
        with steps("vessel clock stop", _vessel_clock):
            await _vessel_clock.stop()
        runtime.vessel_clock = None

    # Stop all pools, then drain any previously scheduled or concurrent
    # IntentBus work while NATS is still available. Failures retain the pool
    # owner but cannot bypass the remaining transport teardown.
    with steps("pools stop and intent bus drain"):
        # AD-1240: the workspace result store stops once the pools (its publishers) have,
        # and also when the pool step raises: a store left running keeps its reaper and its
        # worker threads alive past teardown. Its stop drains them before it lets a
        # cancellation through, so the cancellation is deferred like the pools': the rest
        # of the teardown still runs. It shares this guard: BF-882 pins the guarded steps.
        try:
            deferred_shutdown_cancellation = await _stop_pools_and_drain_intent_bus(
                runtime
            )
        finally:
            try:
                await workspace_results.stop()
            except asyncio.CancelledError as exc:
                deferred_shutdown_cancellation = deferred_shutdown_cancellation or exc
                logger.warning(
                    "Workspace result store completed its drain-safe stop but shutdown "
                    "cancellation is deferred until transport teardown completes"
                )

    # BF-882: a pool that could not unwire an agent keeps it, running. A rollback has no
    # later retry, so stop what is still alive before the transport below is torn down.
    if rollback:
        await _quiesce_surviving_agents(runtime, steps)

    # BF-881 (#1452): three standing-orders module globals (single-runtime state, like
    # the two cleared earlier) were never cleared. ``_billet_registry`` reaches the runtime
    # through ``BilletRegistry._emit_event_fn``, so the whole stopped runtime stayed alive
    # until the next one overwrote it. Cleared HERE, after the pools stop and the
    # IntentBus drain, and not with the two above: a dispatch admitted before the bus
    # closed is still running until the drain completes, and composes its prompt from
    # these (sub_tasks/compose.py, analyze.py), which silently degrades without them.
    with steps("standing-orders globals clear"):
        from probos.cognitive.standing_orders import (
            set_billet_registry,
            set_step_router,
            set_task_context,
        )
        set_billet_registry(None)
        set_step_router(None)
        set_task_context(None)

    # Persist knowledge store artifacts before stopping services
    # (not in a rollback: BF-882 persists nothing a completed session would)
    if runtime._knowledge_store and not rollback:
        try:
            # Persist agent manifest (Phase 14c)
            await runtime._knowledge_store.store_manifest(runtime._build_manifest())
            # Persist trust snapshot (raw alpha/beta — AD-168)
            await runtime.trust_network.save_and_copy(runtime._knowledge_store.store_trust_snapshot)
            # Persist routing weights
            weights = [
                {"source": s, "target": t, "rel_type": rt_type, "weight": w}
                for (s, t, rt_type), w in runtime.hebbian_router.all_weights_typed().items()
            ]
            await runtime._knowledge_store.store_routing_weights(weights)
            # Persist workflow cache
            await runtime._knowledge_store.store_workflows(
                runtime.workflow_cache.export_all()
            )
            # Flush all pending commits
            await runtime._knowledge_store.flush()
        except Exception as e:
            logger.warning("Knowledge store shutdown persistence failed: %s", e)
    # bf-985 F3 (#1820): a rollback commits nothing (above), but it cancels the store's armed
    # debounce timer and waits, at most the bound and never cancelling, for a commit already started.
    if rollback:  # bf-985 F3: only a rollback skips flush(), so only it cancels
        await _cancel_knowledge_store_commit(runtime, steps)

    # Stop mesh and consensus services
    with steps("gossip protocol stop", runtime.gossip):
        await runtime.gossip.stop()
    with steps("signal manager stop", runtime.signal_manager):
        await runtime.signal_manager.stop()
    with steps("Hebbian router stop", runtime.hebbian_router):
        await runtime.hebbian_router.stop()
    with steps("trust network stop", runtime.trust_network):
        await runtime.trust_network.stop()

    # AD-637: Stop NATS event bus
    if getattr(runtime, 'nats_bus', None):
        try:
            await runtime.nats_bus.stop()
            runtime.nats_bus = None
            logger.info("NATS event bus stopped")
        except Exception as e:
            logger.warning("NATS shutdown error: %s", e)

    # AD-573: Stop working memory store
    if hasattr(runtime, 'working_memory_store') and runtime.working_memory_store:
        try:
            await runtime.working_memory_store.stop()
        except Exception:
            steps.keep_failed("working memory store stop", runtime.working_memory_store)

    # AD-524: Close Ship's Archive store
    if getattr(runtime, "_archive_store", None):
        try:
            await runtime._archive_store.close()
            runtime._archive_store = None
        except Exception as e:
            logger.warning(
                "AD-524: ArchiveStore shutdown close failed; shutdown continues "
                "and the OS will reclaim the connection if needed: %s",
                e,
            )
            steps.keep_failed("ship's archive store close", runtime._archive_store)

    # BF-881 (#1452): two more synchronous SQLite handles with a close() nothing called.
    # SemanticStore (AD-750) is dropped after the close; ProfileStore keeps its attribute,
    # because close() is idempotent and a closed store's _persist does nothing.
    _semantic_store = getattr(runtime, "_semantic_store", None)
    if _semantic_store is not None:
        _close_sync_store(
            _semantic_store, "AD-750 SemanticStore",
            on_failure=steps.failure_sink(action="close"),
        )
        runtime._semantic_store = None
    _close_sync_store(
        getattr(runtime, "profile_store", None), "crew ProfileStore",
        on_failure=steps.failure_sink(action="close"),
    )

    # AD-1195: flush queued durable rows while the EventLog is still open, so
    # they land before the stopped row. A runtime double whose attribute is
    # not a coroutine function (a MagicMock) is skipped silently (BF-254).
    drain = getattr(runtime, "drain_durable_events", None)
    if drain is not None and inspect.iscoroutinefunction(drain):
        try:
            await drain()
        except Exception:
            logger.warning(
                "AD-1195: durable event drain failed; queued durable rows may be lost and shutdown continues",
                exc_info=True,
            )

    # AD-1316: disarm dispatch before closing the broker and its authority.
    effect_broker = getattr(runtime, "effect_broker", None)
    if effect_broker is not None:
        tool_registry = getattr(runtime, "tool_registry", None)
        if tool_registry is not None:
            tool_registry.disarm_effect_broker()
        try:
            await effect_broker.stop()
        except Exception:
            logger.error(
                "effect broker close failed operation=shutdown "
                "reason_code=close_failed; dispatch remains disabled and "
                "ordinary resource shutdown continues",
                exc_info=True,
            )
        finally:
            runtime.effect_broker = None

    # AD-1315: disable strict admission immediately before the EventLog's
    # terminal row. All effect-producing and background services have already
    # stopped, and rollback uses this same owned shutdown path.
    execution_authority = getattr(runtime, "execution_authority", None)
    if execution_authority is not None:
        try:
            await execution_authority.stop()
        except Exception:
            logger.error(
                "protected authority close failed operation=shutdown "
                "attempt_id=none manifest_id=none generation=unknown "
                "reason_code=close_failed; admission remains disabled and "
                "ordinary resource shutdown continues",
                exc_info=True,
            )
        finally:
            runtime.execution_authority = None

    try:
        await runtime.event_log.log(category="system", event="stopped")
    except (asyncio.CancelledError, Exception):
        pass
    with steps("event log stop", runtime.event_log):
        await runtime.event_log.stop()

    # BF-663: one-shot confab probes use the LLM but are not part of the generic
    # background registry. The production close seam drains the now-stable
    # registry before closing its dependency, so no evidence or notification can
    # arrive after shutdown. Dream consolidation remains earlier in the order.
    with steps("LLM client close"):
        await _close_llm_client_after_confab_probes(runtime)

    # Stop dreaming scheduler
    if runtime.dream_scheduler:
        with steps("dream scheduler stop", runtime.dream_scheduler):
            await runtime.dream_scheduler.stop()
        runtime.dream_scheduler = None

    # Stop task scheduler (AD-282)
    if runtime.task_scheduler:
        with steps("task scheduler stop", runtime.task_scheduler):
            await runtime.task_scheduler.stop()
        runtime.task_scheduler = None

    try:
        # Stop semantic knowledge layer (AD-243)
        if runtime._semantic_layer:
            with steps("semantic knowledge layer stop", runtime._semantic_layer):
                await runtime._semantic_layer.stop()
            runtime._semantic_layer = None
        # BF-882: the last step of a rollback. Every component whose stop failed was kept
        # (the runtime's own reference to it is gone by now), so close the aiosqlite
        # connections it holds directly, each close bounded and abandoned if it is not done
        # in time. A failed stop() is never called again: it is untrusted, and one that
        # ignores cancellation would keep the loop, and so the interpreter, from ending.
        # Above the audit drain, which stays the last point at which anything can append.
        if rollback:
            await steps.settle_failed()
    finally:
        # AD-1278 phase 2: the authoritative drain. Here rather than with the
        # other stores because `drain()` closes registration, and this is the
        # last point at which anything can append -- only a log line and the
        # return follow. Above the deferred-cancellation re-raise below, so a
        # cancellation carried over from pool teardown cannot skip it.
        #
        # In a `finally` because review reproduced the skip: a raising
        # `_semantic_layer.stop()` gave `drain_called=False`, losing the tail on
        # exactly the failure path an investigator most wants the record for.
        #
        # BF-882: the drain also stops the audit log's persistence, logs a failure to do
        # so and drops the runtime's reference, at a call site AD-1278 pins. In a rollback
        # the persistence is captured first and closed afterwards if it was left open.
        audit_persistence = getattr(runtime, "audit_log_persistence", None) if rollback else None
        with steps("AD-1278 audit drain"):
            await _drain_audit_log(runtime)
        await steps.close_if_left_open("AD-456d audit log persistence stop", audit_persistence)

    runtime._started = False
    if rollback:
        logger.info(
            "BF-882: startup rollback complete. Final agent count: %d",
            runtime.registry.count,
        )
    else:
        logger.info("ProbOS shutdown complete. Final agent count: %d", runtime.registry.count)
    if deferred_shutdown_cancellation is not None:
        raise deferred_shutdown_cancellation
