"""AD-1374 S1 (#1929): the notice a qualification session gives each probe it sends, and what a result row records.

The Captain's rule of 2026-10-20 (#1123): a crew member is told at entry, by a notice a service writes, what the trial
is, that it is a trial and when it ends. The service here is ``QualificationHarness``.

Conditions, stated once (the trackers and the PR point here):
- A session exists only while ``QualificationConfig.session_notice_enabled`` is true (default false) and the store
  keeps the notice state (``QualificationStore.records_notice_state``: the column was found at start). Otherwise no
  session starts, ``probe_notice`` returns None, probe params are the base's, and a result row records "" unless it
  aggregates stored results (below).
- ``QualificationHarness.run_all``, ``run_tier`` and ``run_collective`` each start one session over the tests they
  run; ``run_test`` starts a session of its one test when none is running in its task. ``run_baseline`` starts none.
  A session is held in a ``ContextVar``: it reaches the tasks the run creates and no other task, and it ends when its
  scope ends, also for a task the run created that is still running then.
- A probe sent through ``qualification_tests._probe_intent_result`` in a session carries the notice in
  ``NOTICE_PARAM``; ``CognitiveAgent._build_user_message`` shows it before the message on the direct-message path when
  the intent also carries ``_qualification_test``. A probe sent through ``communication_benchmarks._send_chain_probe``
  in a session carries it in the intent's ``context`` (AD-1374 S3), ahead of the test's labelled scenario. The single
  call and the chain's ANALYZE and COMPOSE show that field before any other scenario text; the title the single call
  prints above it holds none. EVALUATE shows it after the draft and the analysis, which can repeat the scenario; a
  probe does not reach that step today, because its thread is not stored and the chain's QUERY step fails. An
  attention budget can leave the thread, notice and scenario together, out of the single-call prompt; no scenario text
  is shown then.
- A probe's reply is read by its test: ``CognitiveAgent._self_post_ward_room_response`` neither posts it nor carries
  out its actions, in a session or not (AD-1374 S3).
- A result row records ``given`` (each probe the test sent carried the notice), ``partial`` (some did), ``absent``
  (none did), ``no_probe`` (the test sent none), or "" (no session ran). A probe counted in an inherited session that
  ended before the test returned is still classified (BF-1101, #2200). ``run_test`` keeps a test's own value only
  for a test that declares ``notice_state_from_inputs = True``, a declaration that it sends no probe: an aggregate of
  stored results (``collective_tests.ScaffoldDecompositionProbe``) records the population of the results it counted
  (``notice_state_of_inputs``), in a session or not. A test that declares it and sends probes anyway keeps its own
  value outside a session, where no probe is counted (#2200, G2; no production test does both).
  On a store that does not keep the notice state, that aggregate's
  row reads back "" whatever it counted; when no input was inconclusive and it counted a noticed result, it returns a
  skip result instead, which carries an error text; with an inconclusive input it returns BF-988's inconclusive
  result. ``run_baseline`` bypasses notice stamping but still marks a result without an error as a baseline.
- Drift analysis compares the newest result only with stored results of its own population (``notice_was_given``),
  whatever the setting: rows measured with the notice stay a population of their own after it is turned off.
- The notice holds the session's start time and test names and the sentences ``render_notice`` writes; it holds no
  probe text.
- AD-1374 S2b: as a session ends, by its last test, an exception or a cancellation, ``QualificationHarness`` keeps one
  trace row in its store (``QualificationStore.save_session``) under the sovereign id the runtime's registry gives the
  session's slot; the crew collective, an agent without one, a runtime without a registry and ``run_baseline`` keep
  none. BF-1101 (#2200): that id is read as the session starts; if the registry gives the slot another non-empty id
  as the session ends, no row is kept and one WARNING names the session (no id then: no row, nothing logged). The
  row holds the session's id, the agent's
  sovereign and slot ids, the start and end times, the test names, the probe count and how the session ended; no
  probe text, reply or score.
- AD-1374 S2b itself neither reads nor writes ``EpisodicMemory``. BF-1101 (#2200): the direct-message agentic loop
  does not run for an intent marked ``_qualification_test`` (``CognitiveAgent._conversational_agentic_will_run``), so
  ``turn_promotion`` does not promote a probe into a background task, whose episode it would store; the probe is
  answered on the single-pass path.
- AD-1374 S2b: ``CognitiveAgent._build_user_message`` submits for an agent, on the direct-message path and never for
  an intent marked ``_qualification_test``, one bid, ``harness_record``: a line about the newest UTC day of its kept
  sessions that sent it a probe (``render_session_trace``, read by ``qualification.session_trace_line``, the table's
  one reader). Like any unpinned bid, attention arbitration can leave it out of the prompt. The line is a record the
  harness kept, not a memory: it names tests, not their prompts, and holds no reply or score. The Ward Room and
  proactive prompts do not show it. A cancellation that arrives while the row is written can leave none.
"""

from __future__ import annotations

import contextlib
import contextvars
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

#: The intent param that carries a probe's notice (read by ``CognitiveAgent._build_user_message``).
NOTICE_PARAM = "_qualification_notice"
#: The first line of every notice.
NOTICE_HEADER = "[Qualification notice from the ship's qualification harness]"

NOTICE_NOT_RECORDED = ""
NOTICE_GIVEN = "given"
NOTICE_PARTIAL = "partial"
NOTICE_ABSENT = "absent"
NOTICE_NO_PROBE = "no_probe"
NOTICE_STATES: frozenset[str] = frozenset(
    {NOTICE_NOT_RECORDED, NOTICE_GIVEN, NOTICE_PARTIAL, NOTICE_ABSENT, NOTICE_NO_PROBE}
)

#: A notice names at most this many tests, each cut to ``MAX_NAME_CHARS`` characters.
MAX_NAMES_SHOWN = 12
MAX_NAME_CHARS = 64


@dataclass
class SessionState:
    """One qualification session: whose, which tests, when it started; ``probes_sent`` counts the probes sent in it.

    ``ended`` is set when its ``session_scope`` ends: a task created in the session that runs on sees no session.
    """

    agent_id: str
    test_names: tuple[str, ...]
    started_at: float
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    probes_sent: int = 0
    ended: bool = False


@dataclass
class ProbeTally:
    """The probes one test sent in a session: with the notice and without it; ``ended`` is set when its scope ends."""

    noticed: int = 0
    unnoticed: int = 0
    ended: bool = False


_SESSION: contextvars.ContextVar[SessionState | None] = contextvars.ContextVar("qualification_session", default=None)
_TALLY: contextvars.ContextVar[ProbeTally | None] = contextvars.ContextVar("qualification_probe_tally", default=None)


def current_session() -> SessionState | None:
    """The session running in this task, or None (also when the session's scope has ended)."""
    state = _SESSION.get()
    return state if state is not None and not state.ended else None


def notice_active() -> bool:
    """Whether a probe sent now in this task carries the notice."""
    return current_session() is not None


def _current_tally() -> ProbeTally | None:
    tally = _TALLY.get()
    return tally if tally is not None and not tally.ended else None


@contextlib.contextmanager
def session_scope(state: SessionState) -> Iterator[SessionState]:
    """Make ``state`` the running session for the body, then end it and restore the one before."""
    token = _SESSION.set(state)
    try:
        yield state
    finally:
        state.ended = True
        _SESSION.reset(token)


@contextlib.contextmanager
def tally_scope() -> Iterator[ProbeTally]:
    """A fresh tally for one test's probes, for the body; it counts nothing after the body."""
    tally = ProbeTally()
    token = _TALLY.set(tally)
    try:
        yield tally
    finally:
        tally.ended = True
        _TALLY.reset(token)


def _distinct_names(test_names: Iterable[Any]) -> list[str]:
    """Each name whitespace-collapsed and cut to ``MAX_NAME_CHARS``; empty ones dropped; each kept once, in order."""
    names: list[str] = []
    for raw in test_names:
        name = " ".join(str(raw).split())[:MAX_NAME_CHARS]
        if name and name not in names:
            names.append(name)
    return names


def _shown_names(test_names: Iterable[Any]) -> str:
    names = _distinct_names(test_names)
    if not names:
        return "none named"
    shown = ", ".join(names[:MAX_NAMES_SHOWN])
    left = len(names) - MAX_NAMES_SHOWN
    return f"{shown} and {left} more" if left > 0 else shown


def render_notice(state: SessionState) -> str:
    """The notice text for a probe of ``state``'s session."""
    started = datetime.fromtimestamp(state.started_at, timezone.utc).strftime("%Y-%m-%d %H:%M")
    return "\n".join((
        NOTICE_HEADER,
        "The message below is a test prompt in a qualification session. The qualification harness sent it; "
        "the Captain and the crew did not write it.",
        f"The session started at {started} UTC. Tests in this session: {_shown_names(state.test_names)}.",
        "A prompt in a qualification session may describe events that did not happen. Answer from your own "
        "records, and say so when you have no record of something.",
        "The session ends when its last test finishes.",
    ))


#: AD-1374 S2b (#1929): the first words of the harness line, which mark it as a record, not a memory.
TRACE_HEADER = "[Harness record, not a memory of duty]"


def _trace_day(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d")


def render_session_trace(sessions: list[tuple[float, Iterable[Any]]]) -> str | None:
    """AD-1374 S2b (#1929): the one line an agent is shown about its qualification sessions; None for none.

    ``sessions`` are (start time, test names) pairs, newest first, of sessions that sent the agent a probe. The line
    names the UTC day of the newest and the tests of every session that started on that day, as the notice names
    them (``_shown_names``), with their count. It holds no probe text, reply or score.
    """
    if not sessions:
        return None
    day = _trace_day(sessions[0][0])
    names = _distinct_names(
        name for started_at, test_names in sessions if _trace_day(started_at) == day for name in test_names
    )
    return (
        f"{TRACE_HEADER} On {day} UTC the ship's qualification harness sent you test prompts; its tests that day: "
        f"{_shown_names(names)} ({len(names)} in all). The prompts were test material; nothing they described "
        "happened to you, and their content is not delivered here."
    )


def probe_notice() -> str | None:
    """The notice for a probe sent now, counted on the session and the test's tally; None (nothing counted) outside a session."""
    state = current_session()
    if state is None:
        return None
    state.probes_sent += 1
    tally = _current_tally()
    if tally is not None:
        tally.noticed += 1
    return render_notice(state)


def note_probe_without_notice() -> None:
    """Count a probe sent now without the notice; nothing outside a session.

    For a probe path that cannot show the notice. Since AD-1374 S3 no sender under ``src`` is one.
    """
    state = current_session()
    if state is None:
        return
    state.probes_sent += 1
    tally = _current_tally()
    if tally is not None:
        tally.unnoticed += 1


def notice_state_for(tally: ProbeTally, *, session_active: bool, supplied: str = NOTICE_NOT_RECORDED) -> str:
    """The value one result row records for ``tally``.

    A test that sent no probe keeps a ``supplied`` ``given`` or ``partial``. The harness supplies a test's own value
    only for a test that declares ``notice_state_from_inputs`` (an aggregate of stored results, stamped by
    ``notice_state_of_inputs``): outside a session no probe is counted, so an empty tally does not show that a test
    sent none. A tally that counted a probe is classified whether or not the session is still active, so a probe
    counted in an inherited session that ended during the run keeps its label (BF-1101, #2200).
    """
    if not tally.noticed and not tally.unnoticed and supplied in (NOTICE_GIVEN, NOTICE_PARTIAL):
        return supplied
    if tally.noticed and tally.unnoticed:
        return NOTICE_PARTIAL
    if tally.noticed:
        return NOTICE_GIVEN
    if tally.unnoticed:
        return NOTICE_ABSENT
    return NOTICE_NO_PROBE if session_active else NOTICE_NOT_RECORDED


def notice_was_given(result: Any) -> bool:
    """Whether ``result`` was measured with the notice (``given`` or ``partial``); a result without the field reads False."""
    return getattr(result, "notice_state", NOTICE_NOT_RECORDED) in (NOTICE_GIVEN, NOTICE_PARTIAL)


def notice_state_of_inputs(results: Iterable[Any]) -> str:
    """The value an aggregate of stored results records: ``given`` when every result it counted was measured with the
    notice, ``partial`` when some were, "" when none was or it counted none."""
    noticed = [notice_was_given(r) for r in results]
    if noticed and all(noticed):
        return NOTICE_GIVEN
    return NOTICE_PARTIAL if any(noticed) else NOTICE_NOT_RECORDED


def stored_notice_state(value: Any) -> str:
    """A stored value as a notice state: anything not in ``NOTICE_STATES`` (NULL, a number, an unknown word) reads ""."""
    return value if isinstance(value, str) and value in NOTICE_STATES else NOTICE_NOT_RECORDED
