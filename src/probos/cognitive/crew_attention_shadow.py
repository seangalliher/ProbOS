"""AD-1393 S3a (#1973): the crew attention policy online, in shadow: one decision per would-be cycle at two seams,
recorded in the cognitive journal and changing nothing.

``observe_attention(shadow, intent, seam=...)`` is the statement the Ward Room router and the proactive loop add: for an
exact ``CrewAttentionShadow`` it calls ``observe``; for None or any other object it does nothing. ``observe`` classifies
the intent with ``cycle_cause.classify_cause``, evaluates ``AttentionPolicy`` on the ledger, records the decision in the
ledger and appends one row to a bounded buffer. It awaits nothing, does no I/O and returns None, so the seam has no
result to act on. It contains every ``Exception``: each is counted in ``failures``, the first logged at WARNING and later
ones at DEBUG. ``run`` writes the buffer through the journal every ``FLUSH_INTERVAL_SECONDS``; rows the journal does not
report written are counted in ``lost``, and rows still buffered when the task is cancelled at shutdown are not written.
AD-1393 S3c: each row carries the shadow's ``run_id``, a new ``uuid4`` hex for a shadow built without one, which the
replay keys on (``crew_attention_replay.replay_report``).
AD-1460: ``has_room_for_reaction`` is the one question whose answer is acted on, by the invitations of a group chat.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections import deque
from collections.abc import Callable
from typing import Any, Final

from probos.cognitive.crew_attention_policy import (
    DECISION_ADMIT,
    PARAMS_VERSION,
    AttentionLedger,
    AttentionPolicy,
    ShadowParams,
    WouldBe,
    shadow_row,
    would_be_from_cause,
)
from probos.cognitive.cycle_cause import CAUSE_REACTION, classify_cause
from probos.cognitive.journal import CognitiveJournal

logger = logging.getLogger(__name__)

ATTENTION_SEAM_WARD_ROOM: Final = "ward_room"
ATTENTION_SEAM_PROACTIVE: Final = "proactive"
FLUSH_INTERVAL_SECONDS: Final = 30.0
#: Rows waiting for the next flush; past this the oldest is dropped (counted in ``dropped``).
MAX_BUFFERED_ROWS: Final = 10_000
#: AD-1393 S3c: the longest run marker a shadow takes; its own is 32 hex digits.
MAX_RUN_ID_CHARS: Final = 64


class CrewAttentionShadow:
    """The shadow policy's state: its parameters, policy, ledger and the rows waiting to be written."""

    def __init__(
        self,
        *,
        journal: CognitiveJournal,
        params: ShadowParams | None = None,
        policy: AttentionPolicy | None = None,
        clock: Callable[[], float] = time.time,
        run_id: str | None = None,
    ) -> None:
        """``run_id`` None takes a new ``uuid.uuid4().hex`` (AD-1393 S3c). Raises ValueError for a ``run_id`` that is
        not a str of 1 to ``MAX_RUN_ID_CHARS`` characters."""
        if run_id is None:
            run_id = uuid.uuid4().hex
        if type(run_id) is not str or not 0 < len(run_id) <= MAX_RUN_ID_CHARS:
            raise ValueError(f"run_id must be a str of 1 to {MAX_RUN_ID_CHARS} characters, not {run_id!r:.80}")
        self._run_id = run_id
        self._journal = journal
        self._params = params or ShadowParams()
        self._policy = policy or AttentionPolicy(self._params)
        self._ledger = AttentionLedger(self._params)
        self._clock = clock
        self._buffer: deque[dict[str, Any]] = deque()
        self._counts = {"observed": 0, "dropped": 0, "failures": 0, "written": 0, "lost": 0}

    def observe(self, intent: object, *, seam: str) -> None:
        """Evaluate and buffer the would-be cycle ``intent`` starts for its target agent; an intent without a str
        target agent is passed over. Returns None; contains every Exception."""
        try:
            agent_id = getattr(intent, "target_agent_id", None)
            if type(agent_id) is not str or not agent_id:
                return
            would_be = would_be_from_cause(classify_cause(intent), agent_id=agent_id, at=self._clock())
            decision = self._policy.evaluate(self._ledger, would_be)
            self._ledger.record(would_be, decision)
            if len(self._buffer) >= MAX_BUFFERED_ROWS:
                self._buffer.popleft()
                self._counts["dropped"] += 1
            self._buffer.append(
                shadow_row(would_be, decision, seam=seam, params_version=PARAMS_VERSION, run_id=self._run_id)
            )
            self._counts["observed"] += 1
        except Exception:
            self._counts["failures"] += 1
            log = logger.warning if self._counts["failures"] == 1 else logger.debug
            log("AD-1393 S3a: the shadow attention policy failed on a would-be cycle; dispatch goes on", exc_info=True)

    def has_room_for_reaction(self, agent_id: str, *, thread_id: str) -> bool:
        """AD-1460 (#2343): whether the policy would admit one more reaction of ``agent_id`` in ``thread_id`` now. It
        records and charges nothing. An Exception is logged, and the answer is then False."""
        try:
            would_be = WouldBe(at=self._clock(), agent_id=agent_id, cause=CAUSE_REACTION, thread_id=thread_id)
            return self._policy.evaluate(self._ledger, would_be).decision == DECISION_ADMIT
        except Exception:
            logger.warning("AD-1460: the attention ledger could not be read; the member is not invited", exc_info=True)
            return False

    async def flush(self) -> int:
        """Write the buffered rows through the journal; returns how many it wrote."""
        if not self._buffer:
            return 0
        rows = list(self._buffer)
        self._buffer.clear()
        written = await self._journal.record_crew_attention_shadow(rows)
        self._counts["written"] += written
        self._counts["lost"] += len(rows) - written
        return written

    async def run(self, interval: float = FLUSH_INTERVAL_SECONDS) -> None:
        """Flush every ``interval`` seconds until cancelled (AD-824: the shutdown sweep cancels it)."""
        try:
            while True:
                await asyncio.sleep(interval)
                try:
                    await self.flush()
                except Exception:
                    logger.debug("AD-1393 S3a: crew attention shadow flush failed", exc_info=True)
        except asyncio.CancelledError:
            logger.debug("AD-1393 S3a: crew attention shadow flush loop cancelled")
            raise

    @property
    def run_id(self) -> str:
        """The marker on each row this shadow buffers (AD-1393 S3c)."""
        return self._run_id

    def stats(self) -> dict[str, int]:
        """Counts since start: observed, dropped, failures, written, lost, and the rows buffered now."""
        return {**self._counts, "buffered": len(self._buffer)}


def observe_attention(shadow: object, intent: object, *, seam: str) -> None:
    """The statement a seam adds: ``shadow.observe`` for an exact ``CrewAttentionShadow``, else nothing. Returns None."""
    if type(shadow) is CrewAttentionShadow:
        shadow.observe(intent, seam=seam)
