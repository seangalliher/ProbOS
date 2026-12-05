"""BF-1013 S2 (#1900): did one of this agent's recent replies in this thread run a lookup?

AD-1358 S2's guard (``lookup_claim.py``) appends ``LOOKUP_DISCLOSURE`` when the reply's wording claims a search or
lookup and this turn's tool record holds no call. A reply that reports the lookup an earlier turn ran ("The lookup
returned the entry's title...") trips it, because the guard reads only this turn's record: the sentence is still true
of this turn, but the claim is not about this turn. ``step_4m_write_claim_guard`` calls ``earlier_turn_lookup`` only
after the guard has found a claim, and leaves the sentence off when it returns a tool name. The guard's warning is
logged either way.

Scope: this thread only (``ChatThreadStore.list_messages`` filters on it); rows this agent wrote as an agent; the last
``EARLIER_TURNS`` of them among the thread's newest ``_MESSAGES_READ`` rows. The history read runs in a worker thread:
``ChatThreadStore`` is synchronous and asks async callers to offload it, as the room code does (``room_inputs.py``).
A row's trace is the AD-1203 ``tool_trace_ref`` the route stores on it, read with ``trace_analysis.load_trace``. A
lookup is a call, failed or not, to a tool the effect table lists as a read (``LOOKUP_TOOL_IDS``); a tool outside the
table, an ``mcp:`` tool for one, is not counted. Only that tool name leaves this module.

Every failure keeps today's behaviour: no store, a store accessor that raises, an empty id, a row without a valid ref,
a missing or undecodable trace, or any error answers None, so the sentence is appended. The caller passes the runtime,
not the stores, so no store is read outside this module's ``try``. A strict-profile trace records a digest, not a name, so
it shows no lookup.

Layer: COGNITIVE. Imports the stdlib, ``probos.cognitive.trace_analysis`` and ``probos.tools.effect_tiers``.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from probos.cognitive.trace_analysis import analyse_trace, load_trace
from probos.tools.effect_tiers import ELEVATED_TOOL_IDS, ROUTINE_TOOL_IDS

__all__ = ["EARLIER_TURNS", "LOOKUP_TOOL_IDS", "earlier_turn_lookup"]

logger = logging.getLogger(__name__)

#: The tools whose call is a search or lookup: the effect table's routine and elevated sets, each of which reads
#: (``tools/effect_tiers.py``). A tool added to the table is counted here with no second edit. A tool callable outside
#: the table (an ``mcp:`` tool, tiered by ``filed_call_tier``) is not in it, so a lookup through one keeps today's sentence.
LOOKUP_TOOL_IDS: frozenset[str] = ROUTINE_TOOL_IDS | ELEVATED_TOOL_IDS
#: How many of the agent's own replies are looked at, newest first (#1900).
EARLIER_TURNS = 3
#: One bounded query: the thread's newest rows, room for three replies with the Captain's turns and another agent's
#: replies between them.
_MESSAGES_READ = 12
_TRACE_REF = re.compile(r"[0-9a-f]{64}")


def _lookup_in_trace(entries: object) -> str | None:
    """The first ``LOOKUP_TOOL_IDS`` tool a decoded trace called, failed calls included, or None."""
    for name in analyse_trace(entries).tools_used:
        if name in LOOKUP_TOOL_IDS:
            return name
    return None


async def earlier_turn_lookup(runtime: Any, *, thread_id: str, agent_id: str) -> str | None:
    """The lookup tool one of ``agent_id``'s last ``EARLIER_TURNS`` replies in ``thread_id`` called, or None.

    Reads ``runtime.chat_thread_store`` and ``runtime.attachment_store`` inside its own ``try``: the second is a
    property that builds the filesystem store on first use and can raise more than ``AttributeError``
    (``runtime.py:2354-2362``). At most one ``list_messages`` call, made in a worker thread, and ``EARLIER_TURNS``
    trace reads. Never raises an ``Exception``.
    """
    if not thread_id or not agent_id:
        return None
    try:
        thread_store = getattr(runtime, "chat_thread_store", None)
        attachment_store = getattr(runtime, "attachment_store", None)
        if thread_store is None or attachment_store is None:
            return None
        rows = await asyncio.to_thread(
            thread_store.list_messages, thread_id, limit=_MESSAGES_READ, newest=True,
        )
        replies = [row for row in reversed(rows) if row.role == "agent" and row.author_id == agent_id]
        for row in replies[:EARLIER_TURNS]:
            metadata = row.metadata if type(row.metadata) is dict else {}
            ref = metadata.get("tool_trace_ref")
            if type(ref) is not str or _TRACE_REF.fullmatch(ref) is None:
                continue
            name = _lookup_in_trace(await load_trace(attachment_store, ref))
            if name is not None:
                return name
    except Exception:
        logger.warning(
            "BF-1013: the earlier-turn lookup check failed for agent=%s thread=%s; the lookup sentence is "
            "appended as before",
            agent_id, thread_id, exc_info=True,
        )
    return None
