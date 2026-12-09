"""AD-1393 S1a (#1973): why each cognitive cycle ran, classified from its intent and kept in the cognitive journal.

The crew attention budget (AD-1392, #1972) is measured before anything changes. A cycle's id is issued and bound by
``CognitiveAgent._run_cycle_bound_lifecycle`` (AD-1360), and every journal row of the cycle carries it as
``correlation_id``, so a cycle's token cost is a join on that id (BF-901's ``total_tokens`` and ``token_source``), not
a column here. This module holds three parts:

* ``classify_cause`` maps an intent to a ``CycleCause``: the cause class, a sub-kind and the ids of what set it off.
  It counts exact types only (a subclass or a mock of one does not count), so a test runtime's MagicMock classifies
  as ``other``. It raises no ``Exception``: a field that is missing, or whose getter raises ``AttributeError``, reads
  as absent (``getattr``'s default); any other ``Exception`` while classifying gives ``other``; a time it cannot
  convert is 0.0.
* ``cycle_outcome`` names what the cycle returned in one word.
* ``record_cycle_cause`` writes the cycle's row through ``CognitiveJournal.record_cycle_cause``. It raises no Exception;
  a cancellation goes on.

Measurement only: nothing here admits, refuses or changes a cycle or what it returns; its one write is awaited inside
the cycle, as the journal's per-call rows are. ``call`` is reserved for AD-1390's call marker
(#1966); nothing classifies as it yet.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Final, cast

from probos.cognitive.journal import CognitiveJournal

logger = logging.getLogger(__name__)

CAUSE_REACTION: Final = "reaction"
CAUSE_DUTY: Final = "duty"
CAUSE_FREE: Final = "free"
CAUSE_PRIORITY: Final = "priority"
CAUSE_CALL: Final = "call"
CAUSE_OTHER: Final = "other"
#: Every cause a row may hold.
CAUSES: Final = (CAUSE_REACTION, CAUSE_DUTY, CAUSE_FREE, CAUSE_PRIORITY, CAUSE_CALL, CAUSE_OTHER)

OUTCOME_ANSWERED: Final = "answered"
OUTCOME_NO_RESPONSE: Final = "no_response"
OUTCOME_FAILED: Final = "failed"
OUTCOME_ERROR: Final = "error"
OUTCOME_NONE: Final = "none"

#: Ids, intent names and duty ids are cut to this many characters (ids are 12 to 36; the bound is a guard).
MAX_ID_CHARS: Final = 128


@dataclass(frozen=True)
class CycleCause:
    """Why one cognitive cycle ran: its cause class, a sub-kind, the intent and the ids of what set it off."""

    cause: str
    sub_kind: str = ""
    intent: str = ""
    intent_id: str = ""
    trigger_thread_id: str = ""
    trigger_post_id: str = ""
    trigger_author_id: str = ""
    duty_id: str = ""
    intent_created_at: float = 0.0


def _text(value: object) -> str:
    return value[:MAX_ID_CHARS] if type(value) is str else ""


def classify_cause(intent: object) -> CycleCause:
    """The cause of the cycle ``intent`` starts (the Architect's decision of 2026-11-30 on #1973).

    * ``ward_room_notification``: ``priority``/``captain`` when ``is_captain`` is True, else ``priority``/``mention``
      when ``was_mentioned`` is True, else ``priority``/``crew_dm`` when ``is_dm_channel`` is True, else ``reaction``.
      The thread, the author and ``trigger_post_id`` (AD-1393 S1b sets it) are kept.
    * ``proactive_think``: ``duty`` when ``params["duty"]`` is a non-empty dict (its ``duty_id`` kept), else ``free``.
    * ``move_required``: ``free``/``game``, with the game's thread.
    * ``direct_message``: ``priority``/``dm``.
    * anything else: ``other``; the intent column names it.

    Only exact types count: ``True`` (not a truthy value), a ``dict`` of params, a ``str`` id, a ``datetime`` (not a
    subclass or a mock of one). Raises no ``Exception``. A field that is missing, or whose getter raises
    ``AttributeError``, reads as absent, as ``getattr``'s default makes it (an empty name, so ``other``; empty params;
    an empty id; time 0.0). Any other ``Exception`` while classifying gives ``other`` (logged at DEBUG), and a time
    that does not convert is 0.0. A ``BaseException`` that is not an ``Exception`` goes on.
    """
    try:
        return _classify(intent)
    except Exception:
        logger.debug("AD-1393 S1a: an intent could not be classified; counted as other", exc_info=True)
        return CycleCause(cause=CAUSE_OTHER)


def _epoch(value: object) -> float:
    """``value`` as POSIX time when it is exactly a ``datetime``, else 0.0 with no call. 0.0 also when it does not
    convert: a naive ``datetime.min`` raises OSError on Windows, and a zone's ``utcoffset`` may raise."""
    if type(value) is datetime:
        try:
            return value.timestamp()
        except Exception:
            return 0.0
    return 0.0


def _classify(intent: object) -> CycleCause:
    name = _text(getattr(intent, "intent", None))
    raw = getattr(intent, "params", None)
    params = raw if type(raw) is dict else {}
    created_at = _epoch(getattr(intent, "created_at", None))
    thread = post = author = duty_id = ""
    if name == "ward_room_notification":
        thread = _text(params.get("thread_id"))
        post = _text(params.get("trigger_post_id"))
        author = _text(params.get("author_id"))
        if params.get("is_captain") is True:
            cause, sub_kind = CAUSE_PRIORITY, "captain"
        elif params.get("was_mentioned") is True:
            cause, sub_kind = CAUSE_PRIORITY, "mention"
        elif params.get("is_dm_channel") is True:
            cause, sub_kind = CAUSE_PRIORITY, "crew_dm"
        else:
            cause, sub_kind = CAUSE_REACTION, ""
    elif name == "proactive_think":
        duty = params.get("duty")
        if type(duty) is dict and duty:
            cause, sub_kind, duty_id = CAUSE_DUTY, "", _text(duty.get("duty_id"))
        else:
            cause, sub_kind = CAUSE_FREE, ""
    elif name == "move_required":
        cause, sub_kind, thread = CAUSE_FREE, "game", _text(params.get("thread_id"))
    elif name == "direct_message":
        cause, sub_kind = CAUSE_PRIORITY, "dm"
    else:
        cause, sub_kind = CAUSE_OTHER, ""
    return CycleCause(
        cause=cause,
        sub_kind=sub_kind,
        intent=name,
        intent_id=_text(getattr(intent, "id", None)),
        trigger_thread_id=thread,
        trigger_post_id=post,
        trigger_author_id=author,
        duty_id=duty_id,
        intent_created_at=created_at,
    )


def cycle_outcome(result: object) -> str:
    """``none`` for no result, ``failed`` unless ``success`` is True, ``no_response`` for a bare ``[NO_RESPONSE]``,
    else ``answered`` (whatever else the cycle returned: a reply, a post, an action or a report)."""
    if result is None:
        return OUTCOME_NONE
    if getattr(result, "success", None) is not True:
        return OUTCOME_FAILED
    body = getattr(result, "result", None)
    if type(body) is str and body.strip() == "[NO_RESPONSE]":
        return OUTCOME_NO_RESPONSE
    return OUTCOME_ANSWERED


async def record_cycle_cause(
    journal: object,
    *,
    cycle_id: str,
    agent_id: str,
    agent_type: str,
    cause: CycleCause,
    started_at: float,
    ended_at: float,
    outcome: str,
) -> None:
    """Write the finished cycle's row through ``journal``.

    Passed over, with no call, when ``journal`` is not a real ``CognitiveJournal`` (None, or a test runtime's mock,
    spec'd or not: the type is checked, not ``isinstance``) or ``cycle_id`` is blank. Raises no Exception: a failure is
    logged at DEBUG, as the journal's own rows are, and AD-1393 S2's count of untagged cycles shows it. A cancellation
    goes on.
    """
    if not issubclass(type(journal), CognitiveJournal) or type(cycle_id) is not str or not cycle_id:
        return
    try:
        await cast(CognitiveJournal, journal).record_cycle_cause(
            cycle_id=cycle_id,
            agent_id=agent_id,
            agent_type=agent_type,
            cause=cause,
            started_at=started_at,
            ended_at=ended_at,
            outcome=outcome,
        )
    except Exception:
        logger.debug("AD-1393 S1a: the cause of cycle %s was not recorded", cycle_id, exc_info=True)
