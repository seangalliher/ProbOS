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
  carries none (its Ward Room path does not show it) and, in a session, is counted as sent without it.
- A result row records ``given`` (each probe the test sent carried the notice), ``partial`` (some did), ``absent``
  (none did), ``no_probe`` (the test sent none), or "" (no session ran). ``run_test`` keeps a test's own value only
  for a test that declares ``notice_state_from_inputs = True``, a declaration that it sends no probe: an aggregate of
  stored results (``collective_tests.ScaffoldDecompositionProbe``) records the population of the results it counted
  (``notice_state_of_inputs``), in a session or not. On a store that does not keep the notice state, that aggregate's
  row reads back "" whatever it counted; when no input was inconclusive and it counted a noticed result, it returns a
  skip result instead, which carries an error text; with an inconclusive input it returns BF-988's inconclusive
  result. ``run_baseline`` bypasses notice stamping but still marks a result without an error as a baseline.
- Drift analysis compares the newest result only with stored results of its own population (``notice_was_given``),
  whatever the setting: rows measured with the notice stay a population of their own after it is turned off.
- The notice holds the session's start time and test names and the sentences ``render_notice`` writes; it holds no
  probe text.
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


def _shown_names(test_names: Iterable[Any]) -> str:
    names: list[str] = []
    for raw in test_names:
        name = " ".join(str(raw).split())[:MAX_NAME_CHARS]
        if name and name not in names:
            names.append(name)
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
    """Count a probe sent now without the notice; nothing outside a session."""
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
    sent none.
    """
    if not tally.noticed and not tally.unnoticed and supplied in (NOTICE_GIVEN, NOTICE_PARTIAL):
        return supplied
    if not session_active:
        return NOTICE_NOT_RECORDED
    if tally.noticed and tally.unnoticed:
        return NOTICE_PARTIAL
    if tally.noticed:
        return NOTICE_GIVEN
    if tally.unnoticed:
        return NOTICE_ABSENT
    return NOTICE_NO_PROBE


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
