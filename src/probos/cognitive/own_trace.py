"""AD-1421 S1 (#2066): the agent's own recent tool trace, as one section of its direct-message prompt.

An agent asked why it did something used to answer from memory, while the ship held the record of the calls. This
module reads that record and returns it as prompt lines.

Scope: one conversation. Of its newest ``_MESSAGES_READ`` rows, those this agent wrote as an agent and that carry a
valid AD-1203 ``tool_trace_ref``; the newest ``OWN_REPLIES`` of them. No row, no section. Nothing here decides whether
the Captain's message is a question about the agent, and no other agent's trace is read.

Text: each request line is ``trace_evidence.build_consulted_receipt``'s, the shared AD-1243 policy, which masks
sensitive values on the full value before it shortens them. Outputs and error texts are never shown; one outcome word
is. Whole lines are left out when the limits are reached, and the section says how many (SD-8).

The trace records calls and not reasons, and only the last tool run of a reply. The section says both, and asks the
agent to cite the trace and to call an unsupported reason a hypothesis. The wording avoids the phrases of
``decomposer._CAPABILITY_GAP_RE``, so a reply that repeats it is not read as a capability gap.

``own_trace_for_prompt`` is the prompt builder's one call. Each read of the agent, the params and the observation stands
inside its guard, so an ``Exception`` from any of them gives no section, one warning, and today's prompt. An attribute
read with a default is different for one error: an ``AttributeError`` means "absent", so there is no section and no
warning. A trace that cannot be loaded is named in the section as unreadable. A cancellation passes through.

No row and no file is written. The attachment store is obtained only once a traced reply is found: a runtime that has
not built its store yet builds it then, which creates the configured directory when it is absent.

S3 (#2066), :func:`own_work_trace_for_prompt`: the same record for agent work, in a Ward Room prompt, when the thread
names work that this agent ran. There, a trace that cannot be loaded leaves the section out.

Layer: COGNITIVE. Imports the stdlib, ``probos.cognitive.trace_analysis``, ``probos.cognitive.trace_evidence``,
``probos.utils`` and, at use, ``probos.agent_work_runner``.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any

from probos.cognitive.trace_analysis import load_trace, quote_for_prose
from probos.cognitive.trace_evidence import build_consulted_receipt
from probos.utils import format_duration

__all__ = [
    "OWN_REPLIES", "own_trace_enabled", "own_trace_for_prompt", "own_trace_segments", "own_work_trace_for_prompt",
]

logger = logging.getLogger(__name__)

#: How many of the agent's traced replies are listed, newest first.
OWN_REPLIES = 3
#: One bounded query: the conversation's newest rows.
_MESSAGES_READ = 12
#: Characters of call lines over all listed replies; the newest reply is served first.
_CALL_TEXT_MAX = 3_000
_EXCERPT_MAX = 120
_REF_SHOWN = 12
_TRACE_REF = re.compile(r"[0-9a-f]{64}")

_HEADER = "=== YOUR TOOL TRACE FOR RECENT REPLIES HERE ==="
_INTRO = (
    "The ship recorded these calls as you made them; this is the record, not your memory. Newest reply first. "
    "Values are masked or shortened, and results are not shown. Each trace holds the last tool run of its reply."
)
_RULE = (
    "Asked what you did in one of these replies, or why, answer from these lines and cite the trace and the call "
    "number. They record calls, not reasons: when no line supports a reason you give, call it your hypothesis. When "
    "the reply you are asked about is not listed, say that its trace is not shown to you."
)
_END = "=== END ==="
_EMPTY = "    This trace holds zero calls."
_UNREAD = "    This trace could not be read, so its calls are unknown."
_STRICT = "    This trace keeps no names and no arguments."

#: S3: how many distinct work item ids are looked up for one prompt, the one named last first.
_WORK_ITEMS_READ = 6
#: S3: seconds that a turn waits for the reads of its section.
_WORK_READ_SECONDS = 3.0
#: S3: reads that were told to stop and have not ended. While one is here, a new section starts no read.
_LEFT_BEHIND: set[asyncio.Task[list[str]]] = set()
#: S3: a ``WorkItem`` id (12 hex characters) that is not part of a longer id.
_WORK_ITEM_ID = re.compile(r"(?<![0-9A-Za-z-])[0-9a-f]{12}(?![0-9A-Za-z-])")
_WORK_HEADER = "=== YOUR TOOL TRACE FOR AGENT WORK NAMED IN THIS THREAD ==="
_WORK_INTRO = (
    "The ship recorded these calls as you made them; this is the record, not your memory. Values are masked or "
    "shortened, and results are not shown. Each trace holds the last run of its work item."
)
_WORK_RULE = (
    "Asked what you did in this work, or why, answer from these lines and cite the work item, the trace and the call "
    "number. They record calls, not reasons: when no line supports a reason you give, call it your hypothesis. When "
    "the work you are asked about is not listed, say that its trace is not shown to you."
)


def own_trace_enabled(runtime: Any) -> bool:
    """True only when ``dm_agentic.own_trace_context_enabled`` is the literal ``True``.

    An absent attribute counts as off, quietly, and so does an ``AttributeError`` from an accessor. Any other
    ``Exception`` counts as off, with one warning for each prompt. The handler reads the error's type name and writes
    that warning unguarded: an ``Exception`` from either leaves this helper, and its two callers catch it.
    """
    try:
        config = getattr(getattr(runtime, "config", None), "dm_agentic", None)
        return getattr(config, "own_trace_context_enabled", False) is True
    except Exception as exc:
        logger.warning("AD-1421: the own-trace switch could not be read (%s); it counts as off", type(exc).__name__)
        return False


def _own_ref(row: Any, agent_id: str) -> str | None:
    """The trace ref of a row this agent wrote as an agent, or None."""
    if row.role != "agent" or row.author_id != agent_id:
        return None
    metadata = row.metadata if type(row.metadata) is dict else {}
    ref = metadata.get("tool_trace_ref")
    if type(ref) is not str or _TRACE_REF.fullmatch(ref) is None:
        return None
    return ref


def _outcome(call: dict[str, Any]) -> str:
    """One word for how a recorded call ended; an absent ``is_error`` is unknown, not a success."""
    value = call.get("is_error")
    if value is True:
        return "failed"
    if value is False:
        return "no error"
    return "outcome not recorded"


def _reply_lines(row: Any, ref: str, entries: list[Any] | None, *, now: float, budget: int) -> tuple[list[str], int]:
    """The lines for one reply, and the characters of call lines they used."""
    excerpt = " ".join(str(row.body).split())[:_EXCERPT_MAX]
    age = format_duration(now - row.created_at)
    heading = f"  Reply {age} ago, beginning {quote_for_prose(excerpt)} (trace {ref[:_REF_SHOWN]}):"
    return _call_lines(heading, ref, entries, budget=budget, what="reply")


def _call_lines(
    heading: str, ref: str, entries: list[Any] | None, *, budget: int, what: str,
) -> tuple[list[str], int]:
    """``heading`` and the lines for one trace, and the characters of call lines they used."""
    if entries is None:
        return [heading, _UNREAD], 0
    if not entries:
        return [heading, _EMPTY], 0
    receipt = build_consulted_receipt(entries, ref)
    # The receipt lists dict entries only, in order, and drops lines only from the end: the two lists pair by place.
    calls = [entry for entry in entries if isinstance(entry, dict)]
    lines = [heading]
    if any("tool_digest" in call and "name" not in call for call in calls):
        lines.append(_STRICT)
    used = shown = 0
    for request, call in zip(receipt["requests"], calls):
        line = f"    {shown + 1}. {request} -> {_outcome(call)}"
        if used + len(line) > budget:
            break
        lines.append(line)
        used += len(line)
        shown += 1
    hidden = receipt["requests_total"] - shown
    if hidden > 0:
        lines.append(f"    {hidden} more calls of this {what} are not shown here.")
    if receipt["invalid_entries"]:
        lines.append(f"    {receipt['invalid_entries']} entries of this trace could not be read.")
    return lines, used


async def own_trace_segments(
    runtime: Any, *, thread_id: Any, agent_id: Any, now: float | None = None,
) -> list[str]:
    """The prompt lines for ``agent_id``'s recent traced replies in ``thread_id``, or ``[]``.

    The caller has checked :func:`own_trace_enabled`. Both stores are read inside the ``try``, the conversation first:
    ``attachment_store`` is a runtime property that builds the store on first use, which creates its directory and can
    raise, so it is read only when there is a trace to load. ``ChatThreadStore`` is synchronous, so its one query runs
    in a worker thread. At most ``OWN_REPLIES`` traces are read. Never raises an ``Exception``.
    """
    if type(thread_id) is not str or not thread_id or type(agent_id) is not str or not agent_id:
        return []
    try:
        thread_store = getattr(runtime, "chat_thread_store", None)
        if thread_store is None:
            return []
        rows = await asyncio.to_thread(thread_store.list_messages, thread_id, limit=_MESSAGES_READ, newest=True)
        traced: list[tuple[Any, str]] = []
        for row in reversed(rows):
            ref = _own_ref(row, agent_id)
            if ref is not None:
                traced.append((row, ref))
        if not traced:
            return []
        attachment_store = getattr(runtime, "attachment_store", None)
        if attachment_store is None:
            return []
        current = time.time() if now is None else now
        blocks: list[str] = []
        budget = _CALL_TEXT_MAX
        for row, ref in traced[:OWN_REPLIES]:
            entries = await load_trace(attachment_store, ref)
            lines, used = _reply_lines(row, ref, entries, now=current, budget=budget)
            blocks.extend(lines)
            budget -= used
        return [_HEADER, _INTRO, *blocks, _RULE, _END, ""]
    except Exception:
        logger.warning(
            "AD-1421: the own-trace section failed for agent=%s thread=%s; the prompt is built without it",
            agent_id, thread_id, exc_info=True,
        )
        return []  # today's prompt


async def own_trace_for_prompt(agent: Any, params: Any, observation: Any) -> list[str]:
    """The own-trace section for ``agent``'s direct-message prompt, or ``[]``: the prompt builder's one call.

    The builder passes objects that it holds and reads nothing of them for this section. Every read is inside this
    ``try``, the switch first: while it is off, ``params`` and ``observation`` are not touched. The handler reads
    nothing of the error itself. Never raises an ``Exception``.
    """
    try:
        runtime = getattr(agent, "_runtime", None)
        if not own_trace_enabled(runtime):
            return []
        if params.get("is_group_chat"):
            return []
        thread_id = observation.get("thread_id")
        return await own_trace_segments(runtime, thread_id=thread_id, agent_id=getattr(agent, "id", ""))
    except Exception:  # the one guard
        logger.warning("AD-1421: the own-trace section is left out of this prompt: a read failed", exc_info=True)
        return []


def _own_work_ref(item: Any, agent_id: str) -> str | None:
    """The trace ref of this work item's result when the result names ``agent_id`` as the one that ran it, or None."""
    from probos.agent_work_runner import RESULT_METADATA_KEY

    metadata = item.metadata if type(item.metadata) is dict else {}
    result = metadata.get(RESULT_METADATA_KEY)
    if type(result) is not dict or result.get("executor_id") != agent_id:
        return None
    ref = result.get("trace")
    return ref if type(ref) is str and _TRACE_REF.fullmatch(ref) is not None else None


async def _own_work_segments(runtime: Any, *, text: Any, agent_id: Any) -> list[str]:
    """The prompt lines for the work items that ``text`` names and ``agent_id`` ran, or ``[]``.

    A store that raises, and a trace that :func:`load_trace` cannot read, leave as an ``Exception``.
    """
    if type(text) is not str or type(agent_id) is not str or not agent_id:
        return []
    named = list(dict.fromkeys(reversed(_WORK_ITEM_ID.findall(text))))[:_WORK_ITEMS_READ]
    work_store = getattr(runtime, "work_item_store", None)
    if not named or work_store is None:
        return []
    if _LEFT_BEHIND:
        raise TimeoutError("an earlier read for such a section has not ended")
    traced: list[tuple[Any, str]] = []
    for work_item_id in named:
        item = await work_store.get_work_item(work_item_id)
        ref = None if item is None else _own_work_ref(item, agent_id)
        if ref is not None:
            traced.append((item, ref))
    attachment_store = getattr(runtime, "attachment_store", None) if traced else None
    if attachment_store is None:
        return []
    blocks: list[str] = []
    budget = _CALL_TEXT_MAX
    for item, ref in traced[:OWN_REPLIES]:
        entries = await load_trace(attachment_store, ref)
        if entries is None:
            raise RuntimeError(f"trace {ref[:_REF_SHOWN]} of work item {item.id} could not be read")
        title = " ".join(str(item.title).split())[:_EXCERPT_MAX]
        heading = f"  Work item {item.id}, {quote_for_prose(title)}, {item.status} (trace {ref[:_REF_SHOWN]}):"
        lines, used = _call_lines(heading, ref, entries, budget=budget, what="run")
        blocks.extend(lines)
        budget -= used
    return [_WORK_HEADER, _WORK_INTRO, *blocks, _WORK_RULE, _END]


def _read_ended(task: asyncio.Task[list[str]]) -> None:
    """Let the read go, and take its error, so that asyncio does not report one that nobody read."""
    _LEFT_BEHIND.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.debug("AD-1421: a read for an agent-work trace section ended with an error", exc_info=task.exception())


async def own_work_trace_for_prompt(agent: Any, observation: Any) -> list[str]:
    """The section for the agent work that ``agent`` ran and a Ward Room notice names, or ``[]``.

    Behind :func:`own_trace_enabled`. When a read fails, or the reads have not ended after a wait of
    ``_WORK_READ_SECONDS``, there is no section and one warning from here. A cancellation passes through.

    The attachment store ends a cancelled call only once its thread has ended (BF-918 M4). So the reads run in a task
    of their own: one that has not ended when this call returns is told to stop and kept in ``_LEFT_BEHIND``.
    """
    try:
        runtime = getattr(agent, "_runtime", None)
        if not own_trace_enabled(runtime) or observation.get("intent") != "ward_room_notification":
            return []
        reading = asyncio.create_task(
            _own_work_segments(runtime, text=observation.get("context"), agent_id=getattr(agent, "id", "")),
        )
        try:
            await asyncio.wait({reading}, timeout=_WORK_READ_SECONDS)
            if not reading.done():
                raise TimeoutError(f"the reads have not ended after {_WORK_READ_SECONDS} s")
            return reading.result()
        finally:
            if not reading.done():
                _LEFT_BEHIND.add(reading)
                reading.cancel()
            reading.add_done_callback(_read_ended)
    except Exception:  # the one guard of slice 3
        logger.warning("AD-1421: the agent-work trace section is left out of this prompt: a read failed", exc_info=True)
        return []
