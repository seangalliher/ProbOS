"""AD-1378 (#1935): whether a tool call is made inside a conversation the agent is in (S1 contract section 8, D-H5-1).

``play_synth_phrase`` (S0) and ``listen_to_sound`` (S1) make this check before they act: ``thread_id`` names a stored chat
thread whose roster includes the agent. It lives here so the hearing tool imports no S0 module; ``synth_phrase_tool``
imports it from here, so S0's tests still reach it under its old home.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger("probos.tools.synth_phrase_tool")  # the name the check's one warning had while it lived there: S0's tests read it by that name


async def in_conversation_thread(runtime: Any, agent_id: str, thread_id: object) -> bool:
    """D12: ``thread_id`` names a stored chat thread the agent is in; false for anything unreadable (it fails closed)."""
    store = getattr(runtime, "chat_thread_store", None)
    if store is None or type(agent_id) is not str or not agent_id or type(thread_id) is not str or not thread_id:
        return False
    try:
        thread = await asyncio.to_thread(store.get_thread, thread_id)
    except Exception:
        logger.warning("AD-1378: thread %s could not be read to confirm the conversation; nothing is played", thread_id, exc_info=True)
        return False
    if thread is None:
        return False
    from probos.threads import thread_includes_agent

    return thread_includes_agent(thread, agent_id)
