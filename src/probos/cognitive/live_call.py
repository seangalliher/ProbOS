"""AD-1436 (#2262): what a crew member is told when its reply is spoken on a live call.

A call is a thread whose ``metadata.meeting_active`` is true (AD-920): the HXI
sets it when the Captain starts a 1:1 or a group call and removes it at the end.
The DM route, the group fan-out, a mention in the main chat and the replay of a
held turn each read the turn's thread and put one key,
:data:`LIVE_CALL_PARAM`, in the turn's ``params`` while the call runs.
``CognitiveAgent._decide_via_llm`` then adds :data:`CALL_GUIDANCE` to the system
prompt, after its other conversational blocks and before the Captain's
``/personality`` overlay, which so has the last word. A new route that carries
the Captain's words on a thread should mark its turn too.

The text describes how to judge the moment. It gives no length on purpose: the
Captain asked for judgment, not for short replies, and nothing cuts a reply
after the model has written it. ``tests/test_ad1436_call_guidance.py`` refuses a
number or a limit in it.

Like ``agentic_disposition``, this module imports nothing from ProbOS, so the
routers, the startup wiring and the agent can all use it.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from typing import Any

LIVE_CALL_PARAM = "live_call"
# BF-1028 S2 (#1963): set beside it by the DM route. True: an earlier visual question of the call speaks for the turn.
# False: it did, and the call ended while the turn was held. Absent: no such question, or the call's state could not be read.
VISUAL_FOLLOW_THROUGH_PARAM = "_visual_follow_through"

CALL_GUIDANCE = (
    "You are on a live call with the Captain: what you write now is spoken "
    "aloud, and they are listening, not reading.\n\n"
    "Judge from the conversation how much this moment wants, the way people do "
    "when they talk. Weigh what the Captain is doing: chatting, asking for a "
    "fact, thinking something through, asking for a report, or ending the "
    "talk. Weigh what is at stake: an urgent, sensitive or uncertain matter "
    "earns more words. Weigh how they are engaging: a passing remark or a "
    "thank-you suggests winding down, and a follow-up question invites more. "
    "Weigh what has already been said: raise a minor item once, then leave it "
    "until they pick it up. Too little is a miss as much as too much.\n\n"
    "When you have more worth telling than the moment asked for, do not start "
    "telling it. Say that there is more and what it is about, and let the "
    "Captain choose; that offer is your forward move for this turn. When they "
    "have asked for the full picture, give all of it without asking first.\n\n"
    "Write it to be heard: plain spoken sentences, with no lists, headings or "
    "other formatting marks, and no trust scores, counts or other internal "
    "readings unless they asked for them or they matter to the answer. A long "
    "answer is fine when it fits, told the way you would tell it in person. "
    "Use the tags these instructions teach you as before.\n\n"
    "Always say what is urgent, and say plainly what you are unsure of, "
    "whatever the moment. Keep your own voice: if you are talkative by nature, "
    "stay so. What the Captain asks for comes before your own judgment here, "
    "and so does a style they have set for this conversation."
)


def is_live_call(thread: Any) -> bool:
    """Whether ``thread`` is in a live call now: its AD-920 flag is exactly true."""
    metadata = getattr(thread, "metadata", None)
    return isinstance(metadata, dict) and metadata.get("meeting_active") is True


def live_call_started_after(thread: Any) -> int | None:
    """BF-1028 S2 (#1963): the row number of the thread's newest message when its live call began, 0 if it had none.

    None outside a call, and for a call whose start was not stored (one that was running before the store kept it).
    """
    after = thread.metadata.get("meeting_started_after") if is_live_call(thread) else None
    return after if type(after) is int else None


def mark_live_call(params: MutableMapping[str, Any], thread: Any) -> None:
    """Say in a turn's ``params`` whether ``thread`` is in a live call now.

    Outside a call the key is absent, and one that a held turn brought along is
    taken out.
    """
    if is_live_call(thread):
        params[LIVE_CALL_PARAM] = True
    else:
        params.pop(LIVE_CALL_PARAM, None)
        # BF-1028 S2 (#1963): a question of a call that ended speaks for no turn after it. A thread that could not be read
        # does not say that the call ended, so its turn is weighed as if there had been no question.
        if thread is None:
            params.pop(VISUAL_FOLLOW_THROUGH_PARAM, None)
        elif VISUAL_FOLLOW_THROUGH_PARAM in params:
            params[VISUAL_FOLLOW_THROUGH_PARAM] = False


def live_call_block(observation: Mapping[str, Any]) -> str:
    """The guidance as a system-prompt block for a ``direct_message`` marked as in a call, else ``""``."""
    params = observation.get("params") or {}
    if observation.get("intent") != "direct_message" or params.get(LIVE_CALL_PARAM) is not True:
        return ""
    return "\n\n" + CALL_GUIDANCE


__all__ = [
    "CALL_GUIDANCE", "LIVE_CALL_PARAM", "VISUAL_FOLLOW_THROUGH_PARAM", "is_live_call", "live_call_block",
    "live_call_started_after", "mark_live_call",
]
