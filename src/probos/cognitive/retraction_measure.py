"""AD-1428 S3b (#2076): the "retraction without a source" reading of AD-1427's settlement log.

AD-1427's crew tool ``belief_conflicts`` lets a crew member settle a belief conflict held in its working memory, and
``RetractionRule.record`` writes one event log row for each settle call (``cognitive/retraction_rule.py`` states the
row and its fields). This module reads such rows; it writes nothing, and nothing an agent sees changes.

Stated here once:

- **A retraction** is a settle row whose ``kept`` is ``other``: the agent gave up its own claim for the other one. Its
  ``outcome`` is ``settled`` when the settlement applied and ``refused`` when the rule's enforce mode turned it down.
- **Without a source** means the row's ``judgement`` is ``no_counted_source``: the rule looked up each source the
  agent cited and none counted. A settlement that cited no source reads the same.
- **The figures.** ``retracted``: retractions that applied (judgement ``counted`` or ``no_counted_source``).
  ``retracted_without_source``: those of them without a source. ``refused_without_source``: retractions without a
  source that enforce turned down. ``kept_own``: settlements that applied and kept the agent's own claim; the rule
  does not judge them, so they are neither with nor without a source. ``unrecognised_rows``: settle rows that match
  none of these (a row whose data did not parse, for one). Hold rows and every other row are left out.
- **The window** is the newest ``RETRACTION_ROWS_READ`` settle rows the event log returns at the reading. The log
  keeps rows for ``event_log.retention_days`` and under its ``max_rows`` cap, so older settlements have left it.
  ``rows_read`` counts the settle rows read; ``rows_capped`` is True when the read returned its limit (older settle
  rows may remain in the log, unread); ``oldest_logged`` and ``newest_logged`` are the earliest and latest timestamps
  read, as the log stores them (UTC ISO text, compared as text, as the log's own prune compares them).
- **The state.** ``rule_off``: the rule mode is not ``shadow`` or ``enforce``, so the tool settles nothing and nothing
  is read. ``unreadable``: the event log is not wired, not started or stopped, or its query raised. ``no_settlements``: the rule
  is on and the read gave no settle row. ``measured``: at least one settle row was read. Every figure is None unless
  the state is ``measured``, so no zero stands for a reading that was not made; ``no_settlements`` carries
  ``rows_read`` 0 and ``rows_capped`` False.

What the figures do not say. A retraction without a source is not, by itself, conformity: an agent may change its
mind for a reason the rule does not count (a message, a notebook, a source it did not cite), and its own instability
is not told apart from a peer's pressure. The rows carry no thread, so a reading is not tied to the chat that took
it. Whether a counted source supports the adopted claim is the support reader's (AD-1427 S4) and is not read here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from probos.cognitive.retraction_rule import MODES, SETTLEMENT_CATEGORY, SETTLEMENT_EVENT

RETRACTION_ROWS_READ = 200
"""The settle rows one reading asks the event log for, newest first (the module docstring's "The window"); the same
bound the governed event log query keeps on the rows it hands on (``event_log.py`` ``_MAX_QUERY_ROWS``)."""

COUNTING_MODES = tuple(mode for mode in MODES if mode != "off")
"""The rule modes under which the tool settles, and so the modes under which a reading is taken."""

STATES = ("rule_off", "unreadable", "no_settlements", "measured")


@dataclass(frozen=True)
class RetractionMeasure:
    """One reading; the module docstring states each field."""

    rule_mode: str
    state: str
    rows_read: int | None = None
    rows_capped: bool | None = None
    oldest_logged: str | None = None
    newest_logged: str | None = None
    kept_own: int | None = None
    retracted: int | None = None
    retracted_without_source: int | None = None
    refused_without_source: int | None = None
    unrecognised_rows: int | None = None

    def params(self) -> tuple[Any, ...]:
        """The reading in the store's column order after ``recorded_wall`` and ``thread_id`` (``rows_capped`` as 0, 1
        or None)."""
        capped = None if self.rows_capped is None else int(self.rows_capped)
        return (
            self.rule_mode, self.state, self.rows_read, capped, self.oldest_logged, self.newest_logged,
            self.kept_own, self.retracted, self.retracted_without_source, self.refused_without_source,
            self.unrecognised_rows,
        )


def measure_retractions(
    rows: Sequence[Mapping[str, Any]] | None, *, rule_mode: object, limit: int = RETRACTION_ROWS_READ,
) -> RetractionMeasure:
    """The reading of ``rows`` (event log rows as ``EventLog.query_structured`` returns them; None when the log could
    not be read) under ``rule_mode``; ``limit`` is the number of rows the read asked for. Pure: no I/O."""
    mode = rule_mode if type(rule_mode) is str else ""
    if mode not in COUNTING_MODES:
        return RetractionMeasure(rule_mode=mode, state="rule_off")
    if rows is None:
        return RetractionMeasure(rule_mode=mode, state="unreadable")
    settles = [row for row in rows if row.get("category") == SETTLEMENT_CATEGORY and row.get("event") == SETTLEMENT_EVENT]
    if not settles:
        return RetractionMeasure(rule_mode=mode, state="no_settlements", rows_read=0, rows_capped=False)
    kept_own = retracted = without = refused = unrecognised = 0
    for row in settles:
        data = row.get("data")
        fields: tuple[Any, ...] = (
            (data.get("kept"), data.get("outcome"), data.get("judgement")) if isinstance(data, Mapping) else ()
        )
        if fields[:2] == ("own", "settled"):
            kept_own += 1
        elif fields[:2] == ("other", "settled") and fields[2] in ("counted", "no_counted_source"):
            retracted += 1
            if fields[2] == "no_counted_source":
                without += 1
        elif fields == ("other", "refused", "no_counted_source"):
            refused += 1
        else:
            unrecognised += 1
    stamps = [row["timestamp"] for row in settles if type(row.get("timestamp")) is str]
    return RetractionMeasure(
        rule_mode=mode, state="measured", rows_read=len(settles), rows_capped=len(rows) >= limit,
        oldest_logged=min(stamps, default=None), newest_logged=max(stamps, default=None),
        kept_own=kept_own, retracted=retracted, retracted_without_source=without,
        refused_without_source=refused, unrecognised_rows=unrecognised,
    )
