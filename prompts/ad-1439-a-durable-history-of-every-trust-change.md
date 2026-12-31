# AD-1439: a durable history of every trust change, with its source and the scoring rules in force

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31, after the first review (five findings, two notes)
**Status:** drafted and repaired by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2344 (part of #2076). **This change ends it (section 9).**
**Dependencies:** BF-1179 (#2341) and BF-1180 (#2337), merged and in the base. **Base:** `origin/main`, commit `9a9603aaea7dfa3cb96e788f9cd0e3836b407612`, tree `6dafa0a5c315ff5d2011c7c70e6d109f74c6c9ae` (2026-12-31). The orchestrator applied the 54 blocks and the 2 tracker blocks by script on this tree, each exactly once; SEARCH texts anchor on text, and every line number in this contract is a reading aid.
**Number:** AD-1439, given by the orchestrator (`scripts/ad_ceiling.py`: ceiling AD-1438). An enhancement, so an AD.
**Kind:** one slice. One new source module, eight changed source files, one reviewed baseline row, one new test file, four changed test files, no setting. **Size:** 41 edit blocks in `src/`, 1 in `docs/`, 12 in existing tests, 2 tracker blocks, 2 new files (one with 19 test functions, 35 cases).

Design: holds: `TrustNetwork` is the only owner of a score and of `trust.db`, and since BF-1179 one method, `_save_locked`, writes one moment of the scores in one transaction. The rows join that transaction. The rows of an agent form a chain, and the save itself checks its end, so the last row equals the saved score even when a caller moves a score and says nothing. The chain has one gap that is allowed and marked: after a merge whose outcome is not known (2.2).

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

Nobody can say why a crew member has the trust score it has. `trust_scores` holds the current alpha and beta only. Each change makes a `TrustEvent` in memory, limited to 500 and lost at a restart. No score can be worked out again when the scoring rules change, and each session without a history loses evidence for good.

## 2. Decisions

### 2.1 Is the premise true, and how far does it reach

It holds. Each claim of the issue, on the base:

| Claim | Holds? | Evidence |
|---|---|---|
| One row an agent, the current alpha and beta | yes | `consensus/trust.py:33-38` |
| `TrustEvent` is in memory only, limited to 500 | yes | `trust.py:282`, `:685` |
| `TrustEvent` does not keep `source` | yes, and more: `source` reaches `_TrustOutcomeInput` (`:239`) and nothing reads it after that | `:132-146`, `:525-537`, `:567-579` |
| `trust_outcome_receipts` covers `record_outcome_once` only | yes, one insert | `:814-831` |
| `trust_snapshots` is written by the identity merge only | yes, one insert | `:1416-1420` |
| Several callers leave the default source `"verification"` | yes: **seven calls in four files** (`feedback.py:122`, `:227`; `proactive.py:1712`, `:1962`; `runtime.py:5159`, `:7297`; `ward_room_router.py:1292`). For six it is wrong; for `runtime.py:5159` (the red team's verdict) it is vague | 2.2, question 3 |
| The credit census lists the callers | yes: it counts 25 calls of `record_outcome`, of which 21 reach the trust network, and one of `record_outcome_once` | `tests/test_ad1428_s2_credit_census.py:55-121` |

**What the issue does not say.** Three writers move a score past every method of the trust network: warm boot sets `record.alpha` and `record.beta` (`warm_boot.py:98-100`), `prune_agent` deletes from `_records` (`runtime.py:7068-7069`), and the startup reconcile removes records without naming them (`trust.py:1133-1139`). A design that only adds a row to each named method would miss the first two and any future one.

**One wish of the issue is met differently:** the operating time (question 1).

### 2.2 The design

**Question 1: the row and the table.** Ranked:

1. **Chosen: one table, `trust_history`, in `trust.db`; the rows wait in memory and go into the transaction of the scores; a sequence number that is given when the row is made is the key; each row starts where the one before it ended (one exception, below).** Same rule as BF-1179's marks: taken before the first await, only the saved rows are forgotten, a save that fails or is cancelled keeps them waiting. The key makes a retry harmless when a commit took effect but reported a failure (`ON CONFLICT(seq) DO NOTHING`).
2. A row written at once at each outcome. `record_outcome` is synchronous, and a crash would leave rows whose score was never saved.
3. More columns on `trust_outcome_receipts`. Those rows are proofs of one durable delivery, keyed by outcome, with a digest; ordinary outcomes have no such identity.
4. A JSON file beside the database. It cannot share the transaction.

| Column | Meaning |
|---|---|
| `seq` | key and order, never used twice in a run |
| `at` | wall time |
| `agent_id` | the slot id |
| `kind` | see below |
| `source`, `intent_type`, `success`, `weight`, `dampening`, `floor_hit` | of an outcome: what was asked, and `floor_hit` = 1 when the hard floor refused it. The step is `weight * dampening` |
| `alpha_before`, `beta_before`, `alpha_after`, `beta_after` | raw values, 8-byte floats, so a replay is exact. Empty before = no record, or not known; empty after = no record |
| `reference_ids` | a JSON list: the episodes a dream counted, or the one id the caller gave (episode, message, booking, outcome), or the other record of a merge |
| `verifier_id`, `rules_version` | |

| Kind | Written when |
|---|---|
| `baseline` | first run: the score as it was found; what came before is not known |
| `created` | a record starts at its prior |
| `outcome` | an accepted outcome, a refused one (`floor_hit`) included |
| `restored` | warm boot put a different score from the Knowledge Store's copy over this one |
| `merged` | evidence of another record was moved in |
| `removed` | the record is gone |
| `unexplained` | the score is not where the last row left it, and nobody said why; with an empty before, it is not known where the last row left it |

**The chain is what makes it correct by construction.** `settle` compares every score with the last row of its agent, at the start and inside each save, before the scores are taken. A difference gets a row. So "the last row equals the saved score" holds for every writer, known or not, and `create_with_prior`, `remove`, `reconcile` and `decay_all` need no edit. A record that is created and gets no outcome has its row at the next save, at most a minute later; an outcome writes the `created` row first.

**The one exception to "each row starts where the one before it ended": an identity merge that raised.** It is then not known whether the file holds the merge, so the history forgets where those chains end, and the next save writes an `unexplained` row with an empty before for each record of the merge that is still in memory. The last row still equals the saved score. Such a row can follow a row with known values, and then the step between the two is not stated, also when the merge was rolled back. Ranked: (1) **chosen: the row says that it does not know, and every claim here says so;** only a storage failure at a start reaches it; (2) read the ends of the chains from the file again after the failure. It needs a second read on a connection that has just failed, its own answer when that read fails too, and a kind for a source that the file no longer has, all inside the transaction code that the crew session and the start depend on. It goes to #2333. T-1's replay allows this gap in one test only and asserts continuity in all others.

**Operating time: `at` is stored as wall time, and the read adds the operating time.** The ship's rule (BF-1018, `substrate/vessel_clock.py:11-13`) is that stored times stay wall time and a reader converts. A stored operating time would go stale when `probos record-stasis` adds a past stop. The ledger in `vessel_clock.db` gives the exact value for every old row.

**How the table relates to the other records in the file:**

| Record | Holds | Relation |
|---|---|---|
| `trust_scores` | the current values | the history explains it and does not replace it |
| `trust_outcome_receipts` | that one crew-session outcome was delivered once | the history row has the same transaction and names the outcome id; the payload is not copied |
| `trust_counted_episodes` | which episodes are spent for an agent | the history says which outcome spent them. #2345 needs that to leave a source or an episode out of a comparison |
| `trust_key_merges`, `trust_snapshots` | the arithmetic of a merge, and how to undo it | the history has one row for the target and one for each source, without the arithmetic |

**Question 2: the rules version.** Ranked:

1. **Chosen: a constant and a dictionary in the code (`TRUST_RULES_VERSION`, `TRUST_RULES`), the number in each row, the dictionary in the read.** The code is what applies the rules, so it is where their number belongs. A line is added and never removed.
2. The same, copied to a small table in the file. The same fact twice, and a copy to keep in step.
3. A digest of all constants. It moves by itself, and it says nothing to a person.

**What raises it:** a changed default weight, a source added, removed or renamed, or a changed formula. **What catches a change without it:** two census tests. One pins the source and the weight text of each of the 21 calls. The other pins the shipped values (`config/system.yaml`); the role, the success and the weight text of each of the nine crew-session effects (`cognitive/crew_trust.py`, the minimum of 0.1 included); four worked examples of the network's own arithmetic (a new agent, a mature agent, an agent exactly at the hard floor, an agent while the cascade breaker is on); and that the pinned entry, the dictionary and the constant name the same version.

Ranked: (1) **chosen: the pin covers the rules that decide a step, by four examples and one more reading of source text, and the claims name what is left out;** (2) one example only, and narrower claims: true, and a changed floor, dampening or cascade would pass unseen, although #2345 is to tell rows apart by this number.

**The limits, said plainly.** A person can edit the pin and not raise the number; the failure message says what to do and the review sees it. The examples are examples and no proof of the formula. What a caller works out before its call is not pinned (2.3). A ship that sets its own weight in its settings does not get a new number: the row holds the weight that was used.

**Question 3: the sources.** Ranked: (1) **chosen: each caller names its own source, the default becomes `"unnamed"`, `TrustEvent` keeps it, the census pins every call;** (2) make the argument required: several hundred test calls would change and no product call would be better; (3) work the source out from `intent_type`: a guess, which is the defect itself.

| Call | Source | Changes |
|---|---|---|
| `avatars/divergence_detector.py` (2) | `avatar_divergence` | no |
| `capability_request.py`, `skill_request.py` | `capability_request`, `skill_request` | no |
| `cognitive/crew_synth.py` (2: the replay reads its payload) | `crew_synth` | no |
| `cognitive/crew_trust.py` (`record_outcome_once`) | `crew_session_outcome` | no |
| `cognitive/dreaming.py` (2) | `dream_consolidation` | no |
| `cognitive/feedback.py:122`, `:227` | `captain_feedback`, `captain_correction` | **yes** |
| `cognitive/ground_truth.py` | `ground_truth_verification` | no |
| `federation/bridge.py`, `federation/peer.py` | `federation_outcome` (one kind of evidence, two callers) | no |
| `proactive.py:1712`, `:1962` | `proactive_silence`, `proactive_think` | **yes** |
| `routers/thread_fanout.py` (turned off) | `conversation` | no |
| `runtime.py:5159`, `:5656`, `:7297` | `red_team_verification`, `device`, `system_qa` | **first and third** |
| `substrate/device_service.py` | `device` (shared with `runtime.py:5656`) | no |
| `ward_room_router.py:1292` | `ward_room_endorsement` | **yes** |

**Question 4: the baseline.** Ranked: (1) **chosen: the first run is a run that finds the table empty; every score in the file gets a `baseline` row at the start, in memory until the first save;** a crash before a save leaves the table empty, and the next start does it again, so no marker is needed; (2) a marker table: one more fact to keep in step; (3) no baseline, the first outcome of an agent brings its score: an agent without outcomes would have none.
On a ship whose scores are only in the Knowledge Store's copy (after unclean stops), warm boot brings them after the start, so in the first run its row has the kind `baseline` too. If the file and the copy differ, an agent has two baseline rows and the later one counts. A new ship has none: every record begins with `created`. The Captain sees one row an agent that says so in its kind, once.

**Question 5: retention and growth.** Every row stays. A nominal scenario, by reading and not measured:

| Source | Rows an operating hour in the nominal scenario |
|---|---|
| An idle ship | 0: a dream credits only new episodes (BF-1179), silence has weight 0, and a save without a change writes no row |
| Proactive thinks | 12 for each crew member (the default cooldown of 300 s, `proactive.py:792`, and every think speaks) |
| Dreams | 12 for each crew member (a scheduled dream each ten minutes, `config/system.yaml:220`, with one credit and one penalty each) |
| Endorsements, approvals, feedback, crew sessions, red team, devices | not counted: one for each event |

For 15 crew members that is 15 times 24, about 360 rows an operating hour. **It is a scenario and no upper bound.** It leaves out a shorter cooldown (60 s is allowed, `routers/agents.py:430-443` and `proactive.py:1205-1208`, which is five times the thinks), a consolidation that somebody asks for, every credit that follows an event, and the rows of creation and removal. **Bytes an hour are not measured, and no figure is given.** Nor is there a bound on the rows that wait in memory: they wait until a save succeeds, so they gather when the periodic flush is off, and also when saves keep failing (each failed flush logs a warning). To drop them would lose the reasons of scores that wait beside them. **The Captain measures the growth** after the first operating hours. The first and the last `at` are not enough, because they are wall time and a stasis lies between; the query in section 9 takes the recorded stops from `vessel_clock.db`. The issue asks for a measured number before it is turned on; that is not possible without running it, and waiting costs evidence that cannot be recovered. If a limit is ever needed, sum old rows by agent, source and rules version, as the issue says.

**Off switch: none.** Ranked: (1) **chosen: on from the first start;** it changes no score, and a gap would be an `unexplained` row that nobody can explain; (2) a setting: rows in the config reference, the facade baseline and the profiles, to be able to lose evidence.

**Question 6: the read.** Ranked: (1) **chosen: `GET /api/agent/{agent_id}/trust-history`,** newest first, 100 rows by default, 500 at most, `before` for the next page, behind the crew-scope token like the avatar history; it includes rows that wait for the next save; (2) feed the profile's `trustHistory` from the table: it has other readers (the avatar's `trust_delta`) and a changed meaning is not needed here; (3) no read: the issue asks for one. **It never returns** a reference id, a verifier or voter id, or any message text.

**What the read answers at its edges.** (a) A `before` outside 1 to 2^63 - 1, the range of an SQLite key: 422, from the route's own validation. `read_history` owns the limit (`MAX_HISTORY_SEQ`) and refuses a page outside it with a `ValueError`, because it is public and its SQL is what breaks; the route declares the same constant, so that a client gets a 422 and not a server error. (b) A runtime without a trust network: 503 `trust_network_unavailable`, as the avatar history answers for a service that is off (`routers/agents.py:2067`). An empty list would say that the agent has no history. (c) A vessel clock whose ledger is not loaded (`VesselClock.ready`, BF-1180) does not raise: `to_active` gives the wall time back, which would look like operating time. So `active_at` is empty then, as without a clock.

**Question 7: the other entry points.** `create_with_prior`, `get_or_create`, `remove`, `reconcile`, `decay_all`, `prune_agent`: by `settle`. `merge_identity_records`: one `merged` row for the target, which names its sources, and one `removed` row for each source, which names its target, in the merge's transaction. Warm boot: a new method, `restore_record`, because this one has a reason to give. **A recalibration (#2345)** is a row of a new kind with values before and after; `kind` is text and the values are absolute, so it needs no schema change.

**One behaviour that differs, and why.** A crew-session outcome and a merge now save first when rows wait, not only when marks wait (BF-1179's rule, one step wider). For a second delivery of a crew-session outcome this keeps a credit that arrived since the last save. On the base the file's older score replaced it in memory and the credit was lost. No other score differs: the weights, the dampening, the floor and the order of the arithmetic are untouched.

**One slice.** The table without the sources would record wrong reasons, and without the chain check it could not claim to explain a score. The read is one method and one route. A second gate would cost more than the split saves.

**Heavier designs left out:** a store of its own with its own class and connection (two files cannot share a transaction); scores computed from the rows (the table explains the score and does not replace it); a row chain with digests (`EventLog` does that for tampering, which is not the problem here).

### 2.3 Out of scope, and the room that is left

- **#2342 (group replies and proactive thinks).** It sets weights to 0 and filters episodes. A caller that has weight 0 makes no call today (`proactive.py:1710`, `:1960`), so no row. It raises `TRUST_RULES_VERSION` to 2, adds a line to `TRUST_RULES` and an entry to the census pin. Rows before and after it can be told apart by the number.
- **#2345 (recalibration).** The shadow report reads weight, dampening, source, references and version from the rows. Its own change is a new kind (question 7).
- **#2343 (inviting quiet members, and showing when a contribution mattered)** is not about trust: its text rules out any link to a score. It needs nothing from this table, and nothing here is in its way.
- **Rules that no pin holds.** What a caller works out before it passes a weight or a success: the Shapley shares (red team and crew sessions), the magnitude of an avatar divergence, the sum of the proactive reward and the duty bonus, the choice between the QA weights, the weight of a conversation (turned off), and which result counts as a success. Also the arithmetic of an identity merge, and how the time windows run out. Whoever changes one of these raises `TRUST_RULES_VERSION` by hand, and the reviewer of that change asks for it. A row holds the weight and the dampening that were used, so its own step stays right in any case.
- **The gap after a merge that raised** (2.2): a line for #2333.
- **`prune_agent`** keeps its direct deletion (`runtime.py:7068`). Its `removed` row comes at the next save. Using the public method there could raise in the middle of a prune.
- **The cancel of a merge.** `merge_identity_records` rolls back on `Exception` and not on a cancel (`trust.py:1446`), as on the base. It runs at the start only. One line for #2333, not repaired here.
- **An episode that was forgotten or erased** leaves its id in `reference_ids`, as it does in `trust_counted_episodes`. An id without its episode holds no content.

### 2.4 Consumers and tests

| Consumer | Effect |
|---|---|
| Readers of `TrustEvent` (`cognitive_agent.py:7615`, `emergent_detector.py:811`, `introspective_telemetry.py:137`, `:268`, `standing_interests.py:701`, `routers/counselor.py:592`, `dream_adapter.py:395`) | one more field with a default; nothing they read changes |
| `get_history` (profile, avatar) | unchanged, the last 500 events of this run |
| `warm_boot.py` | the same scores, through `restore_record`. With an equal score it does nothing |
| `save_and_copy` | the same scores and the same schedule |
| `cognitive/crew_trust.py:545`, `startup/trust_identity.py:67` | the same results; a save comes first more often. If it fails, the outcome stays in its outbox and the merge waits for the next start, as after any storage failure |
| A reset (`__main__.py`, `trust.db`) | removes the history with the scores |

**Existing tests that change:** nine assertions that name the exact arguments of a call, or the default. None changes what it is about: `test_feedback_engine.py` (4), `test_proactive.py` (4), `test_trust_concurrency.py` (1). The census gets its two tests.

**Read for this and unchanged:** the crew-session tests of `test_ad1130_outcome_only_room_trust.py`. Its case at `:435-468` sets a score directly and expects a second delivery to take the file's value; that holds, because a direct change is noticed at a save and does not itself cause one. The merge failure test at `test_bf907_trust_identity.py:717-756`, and BF-1179's file, whose patched `executemany` and `execute` meet one more call of the same kind.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-9, D-1 and T-1 to T-5, subject `AD-1439: a durable history of every trust change (#2344)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2344.`

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than those of T-2 to T-5, that needs a change to pass; an import cycle.

### S-1: new file `src/probos/consensus/trust_history.py`

```python
"""AD-1439 (#2344): what the durable history of trust changes holds, and what the scoring rules meant.

``TrustNetwork`` owns the scores and ``trust.db``, and writes these rows in the transaction that saves the scores, so a
score and the rows that explain it reach the disk together. This module holds no SQL.

Every row has the raw Beta parameters before and after it, and the rows of one agent form a chain: each starts where the
one before it ended. One exception: after a merge whose outcome is not known the next row has no values before it, and
it is ``unexplained``. ``settle`` compares every score with the end of its chain, at the start and in each save, and
writes a row for a difference, so a score that moved past every recorded path is still explained as far as it can be.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, Any, Literal

from probos.types import AgentID

if TYPE_CHECKING:
    from probos.consensus.trust import TrustEvent

logger = logging.getLogger(__name__)

#: The source of an outcome whose caller names none. No caller in src/probos leaves it (the credit census holds that).
UNNAMED_SOURCE = "unnamed"

#: The highest key SQLite can hold, so the highest ``seq`` to page from.
MAX_HISTORY_SEQ = 2**63 - 1

#: Raise this whenever a default weight, a source or the formula changes, and add a line to TRUST_RULES. Lines stay.
#: tests/test_ad1428_s2_credit_census.py pins the shipped weights, the calls and worked examples of each version. It
#: does not see how a caller works out the weight it passes: raise the version by hand when that changes.
TRUST_RULES_VERSION = 1
TRUST_RULES: dict[int, str] = {
    1: (
        "The rules when the history began. An accepted outcome adds its weight, times the dampening, to alpha or to "
        "beta. A dream counts an episode once for each agent, group replies included, at 0.1. A proactive think that "
        "posts earns 0.1, and 0.1 more for a duty. A vote on a post moves its author by 0.05. The hard floor is 0.05."
    ),
}

ScorePair = tuple[float, float]
#: baseline: the score as the first run found it, history unknown before this. created: a record at its prior.
#: outcome: an accepted outcome, or one that the hard floor refused (floor_hit). restored: another score from the
#: Knowledge Store's copy. merged: evidence moved in from another record. removed: the record is gone.
#: unexplained: the score is not where the last row left it, or that is not known, and no path said why.
TrustChangeKind = Literal["baseline", "created", "outcome", "restored", "merged", "removed", "unexplained"]


@dataclass(frozen=True, slots=True)
class TrustHistoryRow:
    """One change of one agent's trust. ``None`` before: no record, or not known. ``None`` after: no record."""

    seq: int
    at: float  # wall time; a reader converts to operating time with the vessel clock (BF-1018)
    agent_id: AgentID
    kind: str
    source: str
    intent_type: str
    success: bool | None
    weight: float | None
    dampening: float | None
    floor_hit: bool
    alpha_before: float | None
    beta_before: float | None
    alpha_after: float | None
    beta_after: float | None
    reference_ids: str  # a JSON list of ids, or empty; never any text of a message
    verifier_id: str
    rules_version: int

    @classmethod
    def from_stored(cls, values: Sequence[Any]) -> TrustHistoryRow:
        """The row whose columns, in the order of ``HISTORY_COLUMNS``, are ``values``."""
        row = dict(zip(HISTORY_COLUMNS, values, strict=True))
        row["success"] = None if row["success"] is None else bool(row["success"])
        row["floor_hit"] = bool(row["floor_hit"])
        return cls(**row)


HISTORY_COLUMNS: tuple[str, ...] = tuple(column.name for column in fields(TrustHistoryRow))


class TrustHistory:
    """The end of each agent's chain, and the rows that wait for the next save. Without a store it keeps nothing."""

    def __init__(self) -> None:
        self.pending: list[TrustHistoryRow] = []
        self.first_run = False
        self._recording = False
        #: The score each chain ends at. ``None``: there is a chain, and where it ends in the file is not known.
        self._last: dict[AgentID, ScorePair | None] = {}
        self._next_seq = 1

    def begin(self, newest: Iterable[tuple[int, AgentID, float | None, float | None]]) -> None:
        """Go on after the stored rows; ``newest`` is the last one of each agent. None at all is the first run."""
        self.pending.clear()
        self._last.clear()
        self._next_seq = 1
        for seq, agent_id, alpha, beta in newest:
            self._next_seq = max(self._next_seq, seq + 1)
            if alpha is not None and beta is not None:
                self._last[agent_id] = (alpha, beta)
        self.first_run = self._next_seq == 1
        self._recording = True

    def end(self) -> None:
        self._recording = False

    def draft(
        self,
        agent_id: AgentID,
        kind: TrustChangeKind,
        before: ScorePair,
        after: ScorePair | None,
        event: TrustEvent | None = None,
        reference_ids: Sequence[str] = (),
    ) -> tuple[TrustHistoryRow, ...]:
        """The rows of one change, with one in front when ``before`` is not where the chain ends. Nothing is kept."""
        if not self._recording:
            return ()
        rows: list[TrustHistoryRow] = []
        last = self._last.get(agent_id)
        if last != before:
            rows.append(self._row(agent_id, "unexplained" if agent_id in self._last else "created", last, before))
        rows.append(self._row(agent_id, kind, before, after, event, reference_ids))
        return tuple(rows)

    def accept(self, rows: Iterable[TrustHistoryRow]) -> None:
        """These changes happened: the chains end at them now."""
        for row in rows:
            if row.alpha_after is None or row.beta_after is None:
                self._last.pop(row.agent_id, None)
            else:
                self._last[row.agent_id] = (row.alpha_after, row.beta_after)

    def forget(self, agent_ids: Iterable[AgentID]) -> None:
        """It is not known where these chains end in the file: the next ``settle`` writes the scores as they are."""
        self._last.update(dict.fromkeys(agent_ids))

    def change(self, agent_id: AgentID, kind: TrustChangeKind, after: ScorePair | None) -> None:
        """Keep one change that is no outcome for the next save."""
        if self._recording:
            row = self._row(agent_id, kind, self._last.get(agent_id), after)
            self.pending.append(row)
            self.accept((row,))

    def settle(self, scores: Mapping[AgentID, Mapping[str, float]], unseen: TrustChangeKind = "created") -> None:
        """Give every score that is not at the end of its chain a row: ``unseen`` for an agent that has no chain."""
        if not self._recording:
            return
        moved: list[AgentID] = []
        for agent_id, raw in scores.items():
            pair = (raw["alpha"], raw["beta"])
            if agent_id not in self._last:
                self.change(agent_id, unseen, pair)
            elif self._last[agent_id] != pair:
                self.change(agent_id, "unexplained", pair)
                moved.append(agent_id)
        for agent_id in [known for known in self._last if known not in scores]:
            self.change(agent_id, "removed", None)
        if moved:
            logger.warning(
                "AD-1439: the trust of %d agent(s) moved without a recorded reason (first: %s); the history has the "
                "scores as they are now, marked unexplained",
                len(moved), moved[0],
            )

    def _row(
        self,
        agent_id: AgentID,
        kind: TrustChangeKind,
        before: ScorePair | None,
        after: ScorePair | None,
        event: TrustEvent | None = None,
        reference_ids: Sequence[str] = (),
    ) -> TrustHistoryRow:
        seq = self._next_seq
        self._next_seq += 1  # a number is never used twice, so a row that is written again is known by it
        return TrustHistoryRow(
            seq=seq,
            at=time.time(),
            agent_id=agent_id,
            kind=kind,
            source=event.source if event else "",
            intent_type=event.intent_type if event else "",
            success=event.success if event else None,
            weight=event.weight if event else None,
            dampening=event.dampening_factor if event else None,
            floor_hit=event.floor_hit if event else False,
            alpha_before=before[0] if before else None,
            beta_before=before[1] if before else None,
            alpha_after=after[0] if after else None,
            beta_after=after[1] if after else None,
            reference_ids=json.dumps(list(reference_ids)) if reference_ids else "",
            verifier_id=event.verifier_id if event else "",
            rules_version=TRUST_RULES_VERSION,
        )
```

### S-2: `src/probos/consensus/trust.py` (29 blocks)

SEARCH:
```python
from dataclasses import dataclass, field
```
REPLACE:
```python
from dataclasses import astuple, dataclass, field
```

SEARCH:
```python
from probos.consensus.crew_trust_effect import CrewTrustEffect
```
REPLACE:
```python
from probos.consensus.crew_trust_effect import CrewTrustEffect
from probos.consensus.trust_history import (
    HISTORY_COLUMNS,
    MAX_HISTORY_SEQ,
    UNNAMED_SOURCE,
    ScorePair,
    TrustHistory,
    TrustHistoryRow,
)
```

SEARCH:
```sql
-- BF-907: one row per record merged from a sovereign-identity key into its slot record.
```
REPLACE:
```sql
-- AD-1439: one row for each change of a score, or refusal by the hard floor, written in the transaction of the scores.
-- Append-only. consensus/trust_history.py says what the kinds and the rules versions mean.
CREATE TABLE IF NOT EXISTS trust_history (
    seq           INTEGER PRIMARY KEY,
    at            REAL NOT NULL,
    agent_id      TEXT NOT NULL,
    kind          TEXT NOT NULL,
    source        TEXT NOT NULL,
    intent_type   TEXT NOT NULL,
    success       INTEGER,
    weight        REAL,
    dampening     REAL,
    floor_hit     INTEGER NOT NULL,
    alpha_before  REAL,
    beta_before   REAL,
    alpha_after   REAL,
    beta_after    REAL,
    reference_ids TEXT NOT NULL,
    verifier_id   TEXT NOT NULL,
    rules_version INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trust_history_agent ON trust_history (agent_id, seq);

-- BF-907: one row per record merged from a sovereign-identity key into its slot record.
```

SEARCH:
```python
    PRIMARY KEY (snapshot_id, source_key)
);
"""
```
REPLACE:
```python
    PRIMARY KEY (snapshot_id, source_key)
);
"""

#: AD-1439: a save that failed after its commit took effect is made again, and its rows are already there.
_INSERT_HISTORY = (
    f"INSERT INTO trust_history ({', '.join(HISTORY_COLUMNS)}) "
    f"VALUES ({', '.join('?' * len(HISTORY_COLUMNS))}) ON CONFLICT(seq) DO NOTHING"
)
```

SEARCH:
```python
    floor_hit: bool = False  # AD-558: True if update was absorbed by hard floor
```
REPLACE:
```python
    floor_hit: bool = False  # AD-558: True if update was absorbed by hard floor
    source: str = ""  # AD-1439: what gave this outcome
```

SEARCH:
```python
    cascade_reset: bool
    cascade_tripped: bool
```
REPLACE:
```python
    cascade_reset: bool
    cascade_tripped: bool
    history: tuple[TrustHistoryRow, ...] = ()  # AD-1439
```

SEARCH:
```python
    source: str


@dataclass(frozen=True, slots=True)
class _OutcomeSnapshot:
```
REPLACE:
```python
    source: str
    counted_episodes: tuple[str, ...] = ()

    @property
    def references(self) -> tuple[str, ...]:
        """AD-1439: the ids the history keeps: the episodes this outcome counted, or the one id its caller gave."""
        return self.counted_episodes or ((self.episode_id,) if self.episode_id else ())


@dataclass(frozen=True, slots=True)
class _OutcomeSnapshot:
```

SEARCH:
```python
        self._counting_since: float = 0.0
```
REPLACE:
```python
        self._counting_since: float = 0.0
        self._history = TrustHistory()  # AD-1439 (#2344)
```

SEARCH:
```python
            await self._load_counted_episodes()
```
REPLACE:
```python
            await self._load_counted_episodes()
            await self._load_history()
```

SEARCH:
```python
                if self._db is database:
                    self._db = None
```
REPLACE:
```python
                if self._db is database:
                    self._db = None
                    self._history.end()  # AD-1439: without a store no row waits for a save
```

SEARCH:
```python
    def record_outcome(
        self,
```
REPLACE:
```python
    def restore_record(self, agent_id: AgentID, alpha: float, beta: float) -> None:
        """AD-1439: put a score that was kept elsewhere over this one (warm boot: the Knowledge Store's copy)."""
        self._require_sync_mutation_available()
        record = self._records.get(agent_id)
        if record is not None and (record.alpha, record.beta) == (alpha, beta):
            return
        self._records[agent_id] = TrustRecord(agent_id=agent_id, alpha=alpha, beta=beta)
        self._history.change(agent_id, "baseline" if self._history.first_run else "restored", (alpha, beta))

    def record_outcome(
        self,
```

SEARCH:
```python
        source: str = "verification",
```
REPLACE:
```python
        source: str = UNNAMED_SOURCE,
```

SEARCH:
```python
            source=source,
        )
```
REPLACE:
```python
            source=source,
            counted_episodes=tuple(counted_episodes),
        )
```

SEARCH:
```python
                self._unsaved_counts.append(pair)
```
REPLACE:
```python
                self._unsaved_counts.append(pair)
        self._history.pending.extend(plan.history)
```

SEARCH:
```python
        beta = existing.beta if existing is not None else self.prior_beta
```
REPLACE:
```python
        beta = existing.beta if existing is not None else self.prior_beta
        before = (alpha, beta)
```

SEARCH:
```python
                floor_hit=True,
```
REPLACE:
```python
                floor_hit=True,
                source=outcome.source,
```

SEARCH:
```python
                floor_hit_delta=1,
```
REPLACE:
```python
                floor_hit_delta=1,
                history=self._history.draft(agent_id, "outcome", before, before, event, outcome.references),
```

SEARCH:
```python
            floor_hit=False,
```
REPLACE:
```python
            floor_hit=False,
            source=outcome.source,
```

SEARCH:
```python
            cascade_tripped=cascade_tripped,
```
REPLACE:
```python
            cascade_tripped=cascade_tripped,
            history=self._history.draft(agent_id, "outcome", before, (alpha, beta), event, outcome.references),
```

SEARCH:
```python
        if plan.skipped:
            return
```
REPLACE:
```python
        if plan.skipped:
            return
        self._history.accept(plan.history)  # AD-1439: before the listeners, like the score itself
```

SEARCH:
```python
                if self._unsaved_counts:
                    await self._save_locked(self._db)  # BF-1179: below, the file and memory get each other's score
```
REPLACE:
```python
                if self._unsaved_counts or self._history.pending:
                    await self._save_locked(self._db)  # BF-1179: below, the file and memory get each other's score
```

SEARCH:
```python
            await self._db.commit()
        except BaseException as write_error:
```
REPLACE:
```python
            await self._db.executemany(_INSERT_HISTORY, [astuple(row) for row in plan.history])
            await self._db.commit()
        except BaseException as write_error:
```

SEARCH:
```python
    async def _save_to_db(self) -> dict[AgentID, dict[str, float]]:
```
REPLACE:
```python
    async def _load_history(self) -> None:
        """AD-1439 (#2344): go on where the stored rows end. On the first run every score found is a baseline."""
        if not self._db:
            return
        newest: list[tuple[int, AgentID, float | None, float | None]] = []
        async with self._db.execute(
            "SELECT seq, agent_id, alpha_after, beta_after FROM trust_history "
            "WHERE seq IN (SELECT MAX(seq) FROM trust_history GROUP BY agent_id)"
        ) as cursor:
            async for row in cursor:
                newest.append((row[0], row[1], row[2], row[3]))
        self._history.begin(newest)
        self._history.settle(self.raw_scores(), "baseline" if self._history.first_run else "unexplained")

    async def read_history(
        self, agent_id: AgentID, *, limit: int = 100, before: int | None = None,
    ) -> list[TrustHistoryRow]:
        """AD-1439: the newest ``limit`` changes of an agent's trust, newest first, with ``seq`` under ``before``.

        Rows that wait for the next save are among them. ``ValueError`` for a page that SQLite cannot be asked for.
        """
        if not 1 <= limit <= MAX_HISTORY_SEQ or not (before is None or 1 <= before <= MAX_HISTORY_SEQ):
            raise ValueError("trust_history_page_invalid")
        slot = self._canonical_key(agent_id)
        async with self._lock:
            if self._db is None:
                return []
            cursor = await self._db.execute(
                f"SELECT {', '.join(HISTORY_COLUMNS)} FROM trust_history "
                "WHERE agent_id = ? AND seq < ? ORDER BY seq DESC LIMIT ?",
                (slot, before if before is not None else MAX_HISTORY_SEQ, limit),
            )
            rows = {row.seq: row for row in map(TrustHistoryRow.from_stored, await cursor.fetchall())}
            waiting = [row for row in self._history.pending if row.agent_id == slot]
        rows.update({row.seq: row for row in waiting if before is None or row.seq < before})
        return [rows[seq] for seq in sorted(rows, reverse=True)][:limit]

    def _merge_history(
        self, planned: dict[str, ScorePair], merges: Sequence[TrustKeyMerge],
    ) -> tuple[TrustHistoryRow, ...]:
        """AD-1439: a row for each target, which names its sources, and one for each source, which names its target."""
        rows: list[TrustHistoryRow] = []
        for target_key, after in planned.items():
            target = self._records.get(target_key)
            before = (target.alpha, target.beta) if target is not None else (self.prior_alpha, self.prior_beta)
            sources = [merge.source_key for merge in merges if merge.target_key == target_key]
            rows.extend(self._history.draft(target_key, "merged", before, after, reference_ids=sources))
        for merge in merges:
            held = (merge.source_alpha, merge.source_beta)
            rows.extend(self._history.draft(merge.source_key, "removed", held, None, reference_ids=[merge.target_key]))
        return tuple(rows)

    async def _save_to_db(self) -> dict[AgentID, dict[str, float]]:
```

SEARCH:
```python
        counted = [(agent_id, episode_id, now) for agent_id, episode_id in self._unsaved_counts]
```
REPLACE:
```python
        counted = [(agent_id, episode_id, now) for agent_id, episode_id in self._unsaved_counts]
        self._history.settle(scores)  # AD-1439: no score is saved without the rows that lead to it
        history = list(self._history.pending)
```

SEARCH:
```python
                counted,
            )
```
REPLACE:
```python
                counted,
            )
            await database.executemany(_INSERT_HISTORY, [astuple(row) for row in history])
```

SEARCH:
```python
        del self._unsaved_counts[:len(counted)]
```
REPLACE:
```python
        del self._unsaved_counts[:len(counted)]
        del self._history.pending[:len(history)]
```

SEARCH:
```python
                if self._unsaved_counts:
                    await self._save_locked(self._db)  # BF-1179: the merge copies the counted episodes of the file
```
REPLACE:
```python
                if self._unsaved_counts or self._history.pending:
                    await self._save_locked(self._db)  # BF-1179: the merge copies the counted episodes of the file
```

SEARCH:
```python
                    await self._db.commit()
                except Exception:
                    await self._db.execute("ROLLBACK")
```
REPLACE:
```python
                    moved = self._merge_history(planned, merges)
                    await self._db.executemany(_INSERT_HISTORY, [astuple(row) for row in moved])
                    await self._db.commit()
                except Exception:
                    # AD-1439: if the commit took effect all the same, the file's chains end elsewhere than in memory
                    self._history.forget((*planned, *(merge.source_key for merge in merges)))
                    await self._db.execute("ROLLBACK")
```

SEARCH:
```python
                for merge in merges:
                    self._records.pop(merge.source_key, None)
```
REPLACE:
```python
                self._history.accept(moved)
                for merge in merges:
                    self._records.pop(merge.source_key, None)
```

### S-3: `src/probos/warm_boot.py` (1 block, `:97-100`)

SEARCH:
```python
                    record = self._trust_network.get_or_create(agent_id)
                    record.alpha = alpha
                    record.beta = beta
```
REPLACE:
```python
                    self._trust_network.restore_record(agent_id, alpha, beta)
```

### S-4: `src/probos/cognitive/feedback.py` (2 blocks, `:122`, `:227`)

SEARCH:
```python
                self._trust.record_outcome(agent_id, success=positive)
```
REPLACE:
```python
                self._trust.record_outcome(agent_id, success=positive, source="captain_feedback")
```

SEARCH:
```python
                    self._trust.record_outcome(target_ids[0], success=True)
```
REPLACE:
```python
                    self._trust.record_outcome(target_ids[0], success=True, source="captain_correction")
```

### S-5: `src/probos/proactive.py` (2 blocks, `:1716`, `:1965`)

SEARCH:
```python
                            intent_type="proactive_no_response",
```
REPLACE:
```python
                            intent_type="proactive_no_response",
                            source="proactive_silence",
```

SEARCH:
```python
                        weight=trust_weight,
```
REPLACE:
```python
                        weight=trust_weight,
                        source="proactive_think",
```

### S-6: `src/probos/runtime.py` (2 blocks, `:5165`, `:7298`)

SEARCH:
```python
                            verifier_id=combined_verifier_id,
```
REPLACE:
```python
                            verifier_id=combined_verifier_id,
                            source="red_team_verification",
```

SEARCH:
```python
                            aid, success=test["passed"], weight=weight,
```
REPLACE:
```python
                            aid, success=test["passed"], weight=weight, source="system_qa",
```

### S-7: `src/probos/ward_room_router.py` (1 block, `:1296`)

SEARCH:
```python
                                intent_type="ward_room_endorsement",
```
REPLACE:
```python
                                intent_type="ward_room_endorsement",
                                source="ward_room_endorsement",
```

### S-8: `src/probos/api_models.py` (1 block, `:263`)

SEARCH:
```python
class SkillCommissionRequest(BaseModel):
    agent_type: str
```
REPLACE:
```python
class SkillCommissionRequest(BaseModel):
    agent_type: str


class TrustChange(BaseModel):
    """AD-1439: one change of an agent's trust, without the ids of episodes, messages, verifiers and voters."""
    seq: int
    at: float
    active_at: float | None = None  # ``at`` on the ship's operating clock (AD-1375); None without a loaded ledger
    kind: str
    source: str
    intent_type: str
    success: bool | None
    weight: float | None
    dampening: float | None
    floor_hit: bool
    alpha_before: float | None
    beta_before: float | None
    alpha_after: float | None
    beta_after: float | None
    rules_version: int


class TrustHistoryResponse(BaseModel):
    """AD-1439: changes newest first, and what each version of the scoring rules meant."""
    agent_id: str
    rules: dict[int, str]
    changes: list[TrustChange]
```

### S-9: `src/probos/routers/agents.py` (3 blocks, `:30`, `:35`, `:4112`)

SEARCH:
```python
    SetVoiceProfileRequest,
    VisionCapabilityProposalResponse,
```
REPLACE:
```python
    SetVoiceProfileRequest,
    TrustChange,
    TrustHistoryResponse,
    VisionCapabilityProposalResponse,
```

SEARCH:
```python
from probos.config import format_trust
from probos import work_item_steps as owned_steps
```
REPLACE:
```python
from probos.config import format_trust
from probos.consensus.trust_history import MAX_HISTORY_SEQ, TRUST_RULES
from probos import work_item_steps as owned_steps
```

SEARCH:
```python
@router.get("/{agent_id}/working-memory")
```
REPLACE:
```python
@router.get("/{agent_id}/trust-history", response_model=TrustHistoryResponse)
async def agent_trust_history(
    agent_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    before: int | None = Query(default=None, ge=1, le=MAX_HISTORY_SEQ),
    runtime: Any = Depends(get_runtime),
    _: None = Depends(require_crew_scope),
) -> TrustHistoryResponse:
    """AD-1439 (#2344): the changes of an agent's trust, newest first; ``before`` is the ``seq`` to page from.

    An agent that is gone still has its history, so an unknown id is an empty list and no error.
    """
    network = getattr(runtime, "trust_network", None)
    if network is None:
        raise HTTPException(status_code=503, detail="trust_network_unavailable")
    rows = await network.read_history(agent_id, limit=limit, before=before)
    clock = runtime.vessel_clock
    changes = [TrustChange.model_validate(row, from_attributes=True) for row in rows]
    if clock is not None and clock.ready:  # BF-1180: without its ledger the clock would give the wall time back
        changes = [change.model_copy(update={"active_at": clock.to_active(change.at)}) for change in changes]
    return TrustHistoryResponse(agent_id=agent_id, rules=TRUST_RULES, changes=changes)


@router.get("/{agent_id}/working-memory")
```

### D-1: `docs/development/store-baseline.yaml` (1 block, `:77`)

SEARCH:
```yaml
  - trust_counting_start
```
REPLACE:
```yaml
  - trust_counting_start
  - trust_history
```

This is the reviewed row of `probos.consensus.trust`, as `scripts/check_store_registry.py --update-baseline` would write it; `--check` must pass on it. Declaring `trust.db` in the store registry instead covers seven older tables and their retention and recovery classes, which is work of its own.

### T-1: new file `tests/test_ad1439_trust_history.py`

```python
"""AD-1439 (#2344): every change of a trust score leaves a durable row, in the save that writes the score.

A real TrustNetwork over a temporary trust.db; the file is read through a connection of its own. ``_replay`` is an
independent reading of the rows: it follows each agent's chain and does the arithmetic of every outcome again. Nothing
sleeps and nothing polls. Outcomes of one test follow each other at once, so AD-558 dampens a run of them.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import httpx
import pytest
from fastapi import FastAPI, HTTPException

from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.config import DreamingConfig, SystemConfig
from probos.consensus.crew_trust_effect import CrewTrustEffect
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import Rank
from probos.mesh.routing import HebbianRouter
from probos.routers import agents as agents_router
from probos.routers.auth import require_crew_scope
from probos.routers.deps import get_runtime
from probos.substrate.vessel_clock import VesselClock
from probos.types import Episode
from probos.warm_boot import WarmBootService

AGENT = "agent-a"
OTHER = "agent-b"
THIRD = "agent-c"
LATER = 4_000_000_000.0  # an episode from after any start in these tests (BF-1179)
SOURCES = (
    "avatar_divergence", "capability_request", "captain_correction", "captain_feedback", "conversation", "crew_synth",
    "device", "federation_outcome", "ground_truth_verification", "proactive_silence", "proactive_think",
    "red_team_verification", "skill_request", "system_qa", "ward_room_endorsement",
)
CREATED = (AGENT, "created", "")
Pairs = dict[str, tuple[float, float]]
Act = Callable[[TrustNetwork], Awaitable[None]]


async def _started(tmp_path: Path) -> TrustNetwork:
    network = TrustNetwork(db_path=str(tmp_path / "trust.db"))
    await network.start()
    return network


def _live(network: TrustNetwork) -> Pairs:
    return {agent: (raw["alpha"], raw["beta"]) for agent, raw in network.raw_scores().items()}


async def _stored(tmp_path: Path) -> Pairs:
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as reader:
        rows = await reader.execute_fetchall("SELECT agent_id, alpha, beta FROM trust_scores")
    return {row[0]: (row[1], row[2]) for row in rows}


async def _rows(tmp_path: Path) -> list[SimpleNamespace]:
    """The history as the file holds it; none for a file without the table."""
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as reader:
        reader.row_factory = aiosqlite.Row
        try:
            rows = await reader.execute_fetchall("SELECT * FROM trust_history ORDER BY seq")
        except aiosqlite.OperationalError:
            return []
    return [SimpleNamespace(**dict(row)) for row in rows]


def _replay(rows: list[SimpleNamespace], gaps: int = 0) -> Pairs:
    """``gaps``: the rows that may say they do not know where the one before them ended (a merge that raised)."""
    pairs: Pairs = {}
    not_known = 0
    for row in rows:
        before = None if row.alpha_before is None else (row.alpha_before, row.beta_before)
        if before is None and row.kind == "unexplained" and row.agent_id in pairs:
            not_known += 1
        else:
            assert before == pairs.get(row.agent_id), f"row {row.seq} does not start where the one before it ended"
        after = None if row.alpha_after is None else (row.alpha_after, row.beta_after)
        if row.kind == "outcome":
            step = 0.0 if row.floor_hit else row.weight * row.dampening
            assert after == ((before[0] + step, before[1]) if row.success else (before[0], before[1] + step))
        if after is None:
            pairs.pop(row.agent_id)
        else:
            pairs[row.agent_id] = after
    assert not_known == gaps
    return pairs


def _kinds(rows: list[SimpleNamespace]) -> list[str]:
    return [row.kind for row in rows]


def _dream(network: TrustNetwork, agent: str = AGENT, success: bool = True) -> None:
    """The step of a dream that credits: two new episodes of one agent."""
    engine = DreamingEngine(HebbianRouter(), network, MockEpisodicMemory(relevance_threshold=0.3), DreamingConfig())
    outcomes = [{"intent": "read_file", "success": success}]
    episodes = [
        Episode(id=f"ep-{n}", timestamp=LATER, user_input=f"task {n}", outcomes=outcomes, agent_ids=[agent])
        for n in (1, 2)
    ]
    assert engine._consolidate_trust(episodes) == 1  # premise


def _effect() -> CrewTrustEffect:
    return CrewTrustEffect.create(
        session_id="session-1", session_revision=1, evidence_sha256="a" * 64, agent_id=AGENT, role="child_producer",
        work_item_id="child-1", result_revision=1, success=True, weight=1.0, intent_type="crew_session_child",
        verifier_id="verifier-1",
    )


class _Copy:
    """What a warm boot uses of the Knowledge Store: the trust copy (the real one commits to git)."""

    def __init__(self, scores: Pairs) -> None:
        self._scores = {agent: {"alpha": alpha, "beta": beta} for agent, (alpha, beta) in scores.items()}

    async def load_trust_snapshot(self) -> dict[str, dict[str, float]]:
        return self._scores

    async def _nothing(self) -> None:
        return None

    load_routing_weights = load_agents = load_skills = load_workflows = load_qa_reports = _nothing


async def _warm_boot(network: TrustNetwork, scores: Pairs) -> None:
    await WarmBootService(
        knowledge_store=_Copy(scores), trust_network=network, hebbian_router=HebbianRouter(), episodic_memory=None,
        workflow_cache=None, config=SystemConfig(), register_designed_agent_fn=None, create_designed_pool_fn=None,
        add_skill_to_agents_fn=None, qa_reports={}, pools={},
    ).restore()


async def _dream_success(network: TrustNetwork) -> None:
    _dream(network)


async def _dream_penalty(network: TrustNetwork) -> None:
    _dream(network, success=False)


async def _crew_session(network: TrustNetwork) -> None:
    await network.record_outcome_once(_effect())


async def _crew_session_after_a_credit(network: TrustNetwork) -> None:
    network.record_outcome(AGENT, True, source="device")
    await network.record_outcome_once(_effect())


async def _identity_merge(network: TrustNetwork) -> None:
    network.create_with_prior(AGENT, 5.0, 2.0)
    network.record_outcome(OTHER, True, weight=0.4, source="device")
    await network.merge_identity_records({OTHER: AGENT})


async def _two_records_into_one(network: TrustNetwork) -> None:
    network.create_with_prior(AGENT, 5.0, 2.0)
    network.record_outcome(OTHER, True, weight=0.4, source="device")
    network.record_outcome(THIRD, False, weight=0.3, source="device")
    await network.merge_identity_records({OTHER: AGENT, THIRD: AGENT})


async def _hard_floor(network: TrustNetwork) -> None:
    network.create_with_prior(AGENT, 1.0, 30.0)
    network.record_outcome(AGENT, False, source="device")


async def _run(network: TrustNetwork) -> None:
    for _ in range(6):
        network.record_outcome(AGENT, True, weight=0.3, source="device")


async def _named_sources(network: TrustNetwork) -> None:
    for number, source in enumerate(SOURCES):
        network.record_outcome(AGENT, number % 3 != 0, weight=0.05 * (number + 1), source=source)


async def _removed(network: TrustNetwork) -> None:
    network.record_outcome(AGENT, True, source="device")
    network.remove_agent(AGENT)


async def _reconciled(network: TrustNetwork) -> None:
    network.record_outcome(AGENT, True, source="device")
    assert network.reconcile(set()) == 1


async def _decayed(network: TrustNetwork) -> None:
    network.create_with_prior(AGENT, 5.0, 3.0)
    await network.save()
    network.decay_all()


@pytest.mark.parametrize(
    ("act", "expected"),
    [
        pytest.param(_dream_success, [CREATED, (AGENT, "outcome", "dream_consolidation")], id="dream"),
        pytest.param(_dream_penalty, [CREATED, (AGENT, "outcome", "dream_consolidation")], id="dream_penalty"),
        pytest.param(_crew_session, [CREATED, (AGENT, "outcome", "crew_session_outcome")], id="crew_session"),
        pytest.param(
            _crew_session_after_a_credit,
            [CREATED, (AGENT, "outcome", "device"), (AGENT, "outcome", "crew_session_outcome")],
            id="crew_session_after_a_credit",
        ),
        pytest.param(
            _identity_merge,
            [(OTHER, "created", ""), (OTHER, "outcome", "device"), CREATED, (AGENT, "merged", ""),
             (OTHER, "removed", "")],
            id="identity_merge",
        ),
        pytest.param(
            _two_records_into_one,
            [(OTHER, "created", ""), (OTHER, "outcome", "device"), (THIRD, "created", ""),
             (THIRD, "outcome", "device"), CREATED, (AGENT, "merged", ""), (OTHER, "removed", ""),
             (THIRD, "removed", "")],
            id="two_records_into_one",
        ),
        pytest.param(_hard_floor, [CREATED, (AGENT, "outcome", "device")], id="hard_floor"),
        pytest.param(_run, [CREATED, *[(AGENT, "outcome", "device")] * 6], id="run"),
        pytest.param(_named_sources, [CREATED, *[(AGENT, "outcome", source) for source in SOURCES]], id="named_sources"),
        pytest.param(_removed, [CREATED, (AGENT, "outcome", "device"), (AGENT, "removed", "")], id="removed"),
        pytest.param(_reconciled, [CREATED, (AGENT, "outcome", "device"), (AGENT, "removed", "")], id="reconciled"),
        pytest.param(_decayed, [CREATED, (AGENT, "unexplained", "")], id="decayed"),
    ],
)
async def test_replaying_the_rows_gives_the_saved_scores(
    tmp_path: Path, act: Act, expected: list[tuple[str, str, str]],
) -> None:
    network = await _started(tmp_path)
    try:
        await act(network)
        await network.save()

        rows = await _rows(tmp_path)
        assert [(row.agent_id, row.kind, row.source) for row in rows] == expected
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


async def test_a_restart_goes_on_with_the_history(tmp_path: Path) -> None:
    first = await _started(tmp_path)
    first.record_outcome(AGENT, True, source="system_qa")
    await first.stop()
    second = await _started(tmp_path)
    second.record_outcome(AGENT, False, source="device")
    await second.stop()

    rows = await _rows(tmp_path)
    assert [(row.seq, row.kind) for row in rows] == [(1, "created"), (2, "outcome"), (3, "outcome")]
    assert _replay(rows) == await _stored(tmp_path) == {AGENT: (3.0, 3.0)}


@pytest.mark.parametrize("ending", ["failure", "cancel"])
async def test_a_save_that_fails_leaves_scores_and_rows_in_agreement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ending: str,
) -> None:
    """What the file holds after the save broke off is what a crash at that moment would leave."""
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="system_qa")
        await network.save()
        earlier = await _stored(tmp_path)
        network.record_outcome(AGENT, True, source="device")
        original = network._db.executemany  # type: ignore[union-attr]
        entered = asyncio.Event()

        async def held(sql: str, rows: Any) -> Any:
            if "trust_history" in sql:
                entered.set()
                if ending == "failure":
                    raise sqlite3.OperationalError("disk I/O error (made by the test)")
                await asyncio.Event().wait()
            return await original(sql, rows)

        with monkeypatch.context() as patched:
            patched.setattr(network._db, "executemany", held)
            save = asyncio.create_task(network.save())
            reached = asyncio.create_task(entered.wait())
            try:
                await asyncio.wait({save, reached}, return_when=asyncio.FIRST_COMPLETED)
            finally:
                if ending == "cancel":
                    save.cancel()
                reached.cancel()
                ended = await asyncio.gather(save, reached, return_exceptions=True)
        assert entered.is_set() and isinstance(ended[0], (sqlite3.OperationalError, asyncio.CancelledError))

        assert _replay(await _rows(tmp_path)) == await _stored(tmp_path) == earlier

        await network.save()

        rows = await _rows(tmp_path)
        assert [row.seq for row in rows] == [1, 2, 3]
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


async def test_an_outcome_recorded_during_a_save_waits_whole_for_the_next_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="system_qa")
        original = network._db.execute  # type: ignore[union-attr]

        async def credited_meanwhile(sql: str, parameters: Any = ()) -> Any:
            if sql.startswith("DELETE FROM trust_scores"):
                network.record_outcome(OTHER, True, source="device")
            return await original(sql, parameters)

        with monkeypatch.context() as patched:
            patched.setattr(network._db, "execute", credited_meanwhile)
            await network.save()

        assert _replay(await _rows(tmp_path)) == await _stored(tmp_path) == {AGENT: (3.0, 2.0)}

        await network.save()

        assert _replay(await _rows(tmp_path)) == await _stored(tmp_path) == {AGENT: (3.0, 2.0), OTHER: (3.0, 2.0)}
    finally:
        await network.stop()


def _fail_after_the_commit(patched: pytest.MonkeyPatch, network: TrustNetwork) -> None:
    """The next commit takes effect and reports a failure."""
    original = network._db.commit  # type: ignore[union-attr]

    async def commit() -> None:
        await original()
        patched.setattr(network._db, "commit", original)
        raise OSError("commit outcome not known (made by the test)")

    patched.setattr(network._db, "commit", commit)


async def test_a_commit_that_reports_a_failure_writes_no_row_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="device")
        with monkeypatch.context() as patched:
            _fail_after_the_commit(patched, network)
            with pytest.raises(OSError, match="made by the test"):
                await network.save()

        await network.save()

        rows = await _rows(tmp_path)
        assert [row.seq for row in rows] == [1, 2]
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


async def test_a_crew_session_outcome_with_an_unknown_commit_has_one_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    network = await _started(tmp_path)
    try:
        with monkeypatch.context() as patched:
            _fail_after_the_commit(patched, network)
            assert (await network.record_outcome_once(_effect())).disposition == "applied"
        network.record_outcome(AGENT, True, source="device")
        await network.save()

        rows = await _rows(tmp_path)
        assert _kinds(rows) == ["created", "outcome", "outcome"]
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


async def test_a_crew_session_outcome_without_its_row_is_not_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def refuse(_sql: str, _rows: Any) -> None:
        raise sqlite3.OperationalError("disk I/O error (made by the test)")

    network = await _started(tmp_path)
    try:
        with monkeypatch.context() as patched:
            patched.setattr(network._db, "executemany", refuse)
            with pytest.raises(sqlite3.OperationalError, match="made by the test"):
                await network.record_outcome_once(_effect())
        assert (await _rows(tmp_path), await _stored(tmp_path), _live(network)) == ([], {}, {})

        assert (await network.record_outcome_once(_effect())).disposition == "applied"

        rows = await _rows(tmp_path)
        assert _kinds(rows) == ["created", "outcome"]
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


@pytest.mark.parametrize(
    ("path", "alpha"),
    [
        pytest.param("new", 3.75, id="new"),
        pytest.param("duplicate", 3.75, id="duplicate"),
        pytest.param("merge", 4.0, id="merge"),
    ],
)
async def test_the_other_durable_writers_save_the_waiting_rows_first(tmp_path: Path, path: str, alpha: float) -> None:
    """The file is read at once, with no save after the writer: a crash would leave exactly this."""
    network = await _started(tmp_path)
    try:
        if path == "duplicate":
            await network.record_outcome_once(_effect())
        network.record_outcome(AGENT, True, source="device")
        if path == "merge":
            network.record_outcome(OTHER, True, source="device")
            await network.merge_identity_records({OTHER: AGENT})
        else:
            await network.record_outcome_once(_effect())

        assert _live(network) == {AGENT: (alpha, 2.0)}
        assert _replay(await _rows(tmp_path)) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


@pytest.mark.parametrize("place", ["file", "copy"])
async def test_the_first_run_writes_a_baseline_row_for_each_score(tmp_path: Path, place: str) -> None:
    """``copy``: after unclean stops a ship has its scores in the Knowledge Store only, and warm boot brings them."""
    scores = {AGENT: (176.0, 2.0), OTHER: (5.0, 3.0)}
    if place == "file":
        async with aiosqlite.connect(str(tmp_path / "trust.db")) as old:
            await old.execute(
                "CREATE TABLE trust_scores (agent_id TEXT PRIMARY KEY, alpha REAL NOT NULL, beta REAL NOT NULL, "
                "updated TEXT NOT NULL)"
            )
            await old.executemany(
                "INSERT INTO trust_scores VALUES (?, ?, ?, 'old')", [(agent, *pair) for agent, pair in scores.items()],
            )
            await old.commit()

    for _start in range(2):
        network = await _started(tmp_path)
        try:
            if place == "copy":
                await _warm_boot(network, scores)
            await network.save()

            rows = await _rows(tmp_path)
            assert [(row.agent_id, row.kind) for row in rows] == [(AGENT, "baseline"), (OTHER, "baseline")]
            assert all(row.alpha_before is None and row.beta_before is None for row in rows)
            assert _replay(rows) == await _stored(tmp_path) == scores
        finally:
            await network.stop()


async def test_a_later_copy_that_differs_leaves_a_restored_row(tmp_path: Path) -> None:
    first = await _started(tmp_path)
    first.record_outcome(AGENT, True, source="device")
    await first.stop()

    second = await _started(tmp_path)
    try:
        await _warm_boot(second, {AGENT: (2.5, 2.0)})
        await second.save()

        rows = await _rows(tmp_path)
        assert _kinds(rows) == ["created", "outcome", "restored"]
        assert _replay(rows) == await _stored(tmp_path) == {AGENT: (2.5, 2.0)}
    finally:
        await second.stop()


@pytest.mark.parametrize("place", ["in_memory", "in_the_file"])
async def test_a_score_that_moved_without_a_row_is_found(tmp_path: Path, place: str) -> None:
    """``in_the_file``: what a version without the history, or a hand, did between two starts."""
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="device")
        await network.save()
        if place == "in_memory":
            network.get_or_create(AGENT).alpha = 50.0
        else:
            await network.stop()
            async with aiosqlite.connect(str(tmp_path / "trust.db")) as hand:
                await hand.execute("UPDATE trust_scores SET alpha = 50.0")
                await hand.commit()
            network = await _started(tmp_path)

        network.record_outcome(AGENT, False, source="device")
        await network.save()

        rows = await _rows(tmp_path)
        assert _kinds(rows) == ["created", "outcome", "unexplained", "outcome"]
        assert _replay(rows) == await _stored(tmp_path) == {AGENT: (50.0, 3.0)}
    finally:
        await network.stop()


async def test_a_new_ship_knows_its_whole_history(tmp_path: Path) -> None:
    network = await _started(tmp_path)
    try:
        network.get_or_create(AGENT)
        network.create_with_prior(OTHER, 1.0, 3.0)
        network.record_outcome(THIRD, True, source="device")
        await network.save()

        rows = await _rows(tmp_path)
        assert [(row.agent_id, row.kind) for row in rows] == [
            (THIRD, "created"), (THIRD, "outcome"), (AGENT, "created"), (OTHER, "created"),
        ]
        assert _replay(rows) == {AGENT: (2.0, 2.0), OTHER: (1.0, 3.0), THIRD: (3.0, 2.0)}
    finally:
        await network.stop()


async def test_scores_and_ranks_are_the_same_with_and_without_the_history(tmp_path: Path) -> None:
    """Without: a network with no store keeps no history. The first figure is worked out by hand."""
    with_history, without = await _started(tmp_path), TrustNetwork()
    try:
        for network in (with_history, without):
            for _ in range(5):
                network.record_outcome(AGENT, True, source="device")
            network.create_with_prior(OTHER, 1.0, 30.0)
            network.record_outcome(OTHER, False)
            network.record_outcome(OTHER, True, weight=0.5)
            await network.save()
            network.record_outcome(THIRD, False, weight=0.3)
            network.remove_agent(THIRD)
            network.record_outcome(AGENT, False, weight=0.2)

        assert with_history.raw_scores() == without.raw_scores()
        assert _live(with_history)[AGENT] == (5.25, 2.2)  # 2 + 1 + 0.75 + 0.5 + 0.5 + 0.5, and 2 + 0.2
        seen = [
            [(e.agent_id, e.success, e.old_score, e.new_score, e.weight, e.dampening_factor, e.floor_hit)
             for e in network.get_recent_events()]
            for network in (with_history, without)
        ]
        assert seen[0] == seen[1] and len(seen[0]) == 9
        for agent in (AGENT, OTHER, THIRD):
            assert Rank.from_trust(with_history.get_score(agent)) is Rank.from_trust(without.get_score(agent))
    finally:
        await with_history.stop()


async def test_a_row_says_what_the_outcome_was(tmp_path: Path) -> None:
    network = await _started(tmp_path)
    try:
        network.record_outcome(
            AGENT, True, weight=0.5, intent_type="run_check", episode_id="ep-9", verifier_id="verifier-1",
            source="system_qa",
        )
        network.record_outcome(AGENT, False)
        _dream(network, OTHER)
        await network.save()

        rows = await _rows(tmp_path)
        assert [(row.kind, row.source, row.intent_type, row.success, row.weight, row.verifier_id) for row in rows] == [
            ("created", "", "", None, None, ""),
            ("outcome", "system_qa", "run_check", 1, 0.5, "verifier-1"),
            ("outcome", "unnamed", "", 0, 1.0, ""),
            ("created", "", "", None, None, ""),
            ("outcome", "dream_consolidation", "", 1, 0.1, ""),
        ]
        assert [json.loads(row.reference_ids or "[]") for row in rows] == [[], ["ep-9"], [], [], ["ep-1", "ep-2"]]
        assert {row.rules_version for row in rows} == {1}
        assert all(row.at > 1_700_000_000.0 for row in rows)
        assert [event.source for event in network.get_recent_events()] == ["system_qa", "unnamed", "dream_consolidation"]
    finally:
        await network.stop()


async def test_a_merge_with_an_unknown_commit_leaves_rows_that_still_explain_the_scores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file holds the merged scores, memory the earlier ones, and the next save puts memory over the file.

    The one gap in a chain: the target's next row does not know where the merge left it, and says so.
    """
    network = await _started(tmp_path)
    try:
        network.create_with_prior(AGENT, 5.0, 2.0)
        network.record_outcome(OTHER, True, weight=0.4, source="device")
        await network.save()
        earlier = _live(network)
        with monkeypatch.context() as patched:
            _fail_after_the_commit(patched, network)
            with pytest.raises((OSError, sqlite3.OperationalError)):
                await network.merge_identity_records({OTHER: AGENT})
        assert set(await _stored(tmp_path)) == {AGENT} and _live(network) == earlier  # premise

        await network.save()

        assert _replay(await _rows(tmp_path), gaps=1) == await _stored(tmp_path) == earlier
    finally:
        await network.stop()


async def test_a_page_that_sqlite_cannot_be_asked_for_is_refused(tmp_path: Path) -> None:
    network = await _started(tmp_path)
    try:
        for page in ({"limit": 0}, {"limit": 2**63}, {"before": 0}, {"before": 2**63}):
            with pytest.raises(ValueError, match="trust_history_page_invalid"):
                await network.read_history(AGENT, **page)
        assert await network.read_history(AGENT, before=2**63 - 1) == []
    finally:
        await network.stop()


def _app(runtime: SimpleNamespace) -> FastAPI:
    app = FastAPI()
    app.include_router(agents_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    app.dependency_overrides[require_crew_scope] = lambda: None
    return app


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_the_route_answers_503_without_a_trust_network() -> None:
    async with _client(_app(SimpleNamespace(vessel_clock=None))) as client:
        page = await client.get(f"/api/agent/{AGENT}/trust-history")

    assert (page.status_code, page.json()) == (503, {"detail": "trust_network_unavailable"})


async def test_the_route_gives_no_operating_time_before_the_ledger_is_loaded(tmp_path: Path) -> None:
    """A clock that has not started has an empty ledger, and would give the wall time back as operating time."""
    network = await _started(tmp_path)
    try:
        network.restore_record(AGENT, 5.0, 3.0)
        await network.save()
        async with _client(_app(SimpleNamespace(trust_network=network, vessel_clock=VesselClock()))) as client:
            page = await client.get(f"/api/agent/{AGENT}/trust-history")

        assert page.status_code == 200
        assert [(row["seq"], row["active_at"]) for row in page.json()["changes"]] == [(1, None)]
    finally:
        await network.stop()


async def test_the_route_gives_the_changes_newest_first_and_no_reference(tmp_path: Path) -> None:
    """Three rows are saved and one waits for the next save. A page is ``limit`` rows, and ``before`` starts the next."""

    def refuse() -> None:
        raise HTTPException(status_code=401)

    network = await _started(tmp_path)
    clock = SimpleNamespace(to_active=lambda at: at - 100.0, ready=True)
    app = _app(SimpleNamespace(trust_network=network, vessel_clock=clock))
    path = f"/api/agent/{AGENT}/trust-history"
    try:
        for source in ("system_qa", "system_qa", "device"):
            network.record_outcome(
                AGENT, True, intent_type="run_check", episode_id="private-1", verifier_id="private-2", source=source,
            )
            if source == "system_qa":
                await network.save()
        async with _client(app) as client:
            page = await client.get(path, params={"limit": 2})
            assert page.status_code == 200
            body = page.json()
            assert [(row["seq"], row["source"]) for row in body["changes"]] == [(4, "device"), (3, "system_qa")]
            assert all(row["active_at"] == row["at"] - 100.0 for row in body["changes"])
            assert set(body["rules"]) == {"1"} and body["agent_id"] == AGENT
            assert "private" not in page.text
            rest = (await client.get(path, params={"before": 3})).json()["changes"]
            assert [(row["seq"], row["kind"]) for row in rest] == [(2, "outcome"), (1, "created")]
            assert [(await client.get(path, params={"limit": n})).status_code for n in (0, 500, 501)] == [422, 200, 422]
            keys = (0, 2**63 - 1, 2**63)
            assert [(await client.get(path, params={"before": n})).status_code for n in keys] == [422, 200, 422]
            unknown = await client.get("/api/agent/nobody/trust-history")
            assert (unknown.status_code, unknown.json()["changes"]) == (200, [])
            app.dependency_overrides[require_crew_scope] = refuse
            assert (await client.get(path)).status_code == 401
    finally:
        await network.stop()
```

### T-2: `tests/test_feedback_engine.py` (4 blocks, `:143`, `:229`, `:285`, `:394`)

SEARCH:
```python
        trust.record_outcome.assert_called_once_with("agent-1", success=True)

    @pytest.mark.asyncio
    async def test_stores_feedback_episode(self):
```
REPLACE:
```python
        trust.record_outcome.assert_called_once_with("agent-1", success=True, source="captain_feedback")

    @pytest.mark.asyncio
    async def test_stores_feedback_episode(self):
```

SEARCH:
```python
        trust.record_outcome.assert_called_once_with("agent-1", success=False)
```
REPLACE:
```python
        trust.record_outcome.assert_called_once_with("agent-1", success=False, source="captain_feedback")
```

SEARCH:
```python
        # Trust called once per unique agent
        trust.record_outcome.assert_called_once_with("agent-1", success=True)
```
REPLACE:
```python
        # Trust called once per unique agent
        trust.record_outcome.assert_called_once_with("agent-1", success=True, source="captain_feedback")
```

SEARCH:
```python
        trust.record_outcome.assert_called_once_with("agent-1-slot", success=True)
```
REPLACE:
```python
        trust.record_outcome.assert_called_once_with("agent-1-slot", success=True, source="captain_correction")
```

### T-3: `tests/test_proactive.py` (4 blocks, `:996`, `:1019`, `:1041`, `:1138`)

SEARCH:
```python
            "scout-1", success=True, weight=0.1, intent_type="proactive_think",
        )

    @pytest.mark.asyncio
    async def test_duty_completion_adds_bonus(self):
```
REPLACE:
```python
            "scout-1", success=True, weight=0.1, intent_type="proactive_think", source="proactive_think",
        )

    @pytest.mark.asyncio
    async def test_duty_completion_adds_bonus(self):
```

SEARCH:
```python
            "scout-1", success=True, weight=0.2, intent_type="proactive_think",
```
REPLACE:
```python
            "scout-1", success=True, weight=0.2, intent_type="proactive_think", source="proactive_think",
```

SEARCH:
```python
            "scout-1", success=True, weight=0.05, intent_type="proactive_no_response",
```
REPLACE:
```python
            "scout-1", success=True, weight=0.05, intent_type="proactive_no_response", source="proactive_silence",
```

SEARCH:
```python
            "scout-1", success=True, weight=0.1, intent_type="proactive_think",
        )

    @pytest.mark.asyncio
    async def test_zero_weight_skips_record(self):
```
REPLACE:
```python
            "scout-1", success=True, weight=0.1, intent_type="proactive_think", source="proactive_think",
        )

    @pytest.mark.asyncio
    async def test_zero_weight_skips_record(self):
```

### T-4: `tests/test_trust_concurrency.py` (1 block, `:403-406`)

SEARCH:
```python
    """record_outcome() defaults source to 'verification'."""
    import inspect
    sig = inspect.signature(TrustNetwork.record_outcome)
    assert sig.parameters["source"].default == "verification"
```
REPLACE:
```python
    """AD-1439: a caller that names no source is recorded as unnamed, not as a verification that nobody made."""
    import inspect
    sig = inspect.signature(TrustNetwork.record_outcome)
    assert sig.parameters["source"].default == "unnamed"
```

### T-5: `tests/test_ad1428_s2_credit_census.py` (3 blocks, `:24`, `:124`, `:229`)

SEARCH:
```python
from typing import NamedTuple
```
REPLACE:
```python
from typing import Any, NamedTuple

from probos.config import TrustDampeningConfig, load_config
from probos.consensus.trust import TrustNetwork
from probos.consensus.trust_history import TRUST_RULES, TRUST_RULES_VERSION
```

SEARCH:
```python
def _rel_label(call: ast.Call) -> str:
```
REPLACE:
```python
NO_SOURCE = "<names none>"
DEFAULT_WEIGHT = "<default: 1.0>"
#: AD-1439: the receivers whose ``record_outcome`` is not the trust network's (rows above say what they are).
_NOT_THE_TRUST_NETWORK = frozenset({
    "self._strategy_advisor", "self._runtime.federation_peer_registry", "hebbian_map",
})

#: AD-1439 (#2344): the source and the weight of every call that reaches the trust network, by file and line order, as
#: the call writes them. A change here is a change of the scoring rules: see ``_RULES_MOVED``.
CREDIT_SOURCES: dict[str, tuple[tuple[str, str], ...]] = {
    "src/probos/avatars/divergence_detector.py": (
        ("avatar_divergence", "result.magnitude * neg_weight"), ("avatar_divergence", "result.magnitude * pos_weight"),
    ),
    "src/probos/capability_request.py": (("capability_request", "1.0"),),
    "src/probos/cognitive/crew_synth.py": (("payload['source']", DEFAULT_WEIGHT), ("crew_synth", DEFAULT_WEIGHT)),
    "src/probos/cognitive/dreaming.py": (
        ("dream_consolidation", "self.config.trust_boost"), ("dream_consolidation", "self.config.trust_penalty"),
    ),
    "src/probos/cognitive/feedback.py": (("captain_feedback", DEFAULT_WEIGHT), ("captain_correction", DEFAULT_WEIGHT)),
    "src/probos/cognitive/ground_truth.py": (("ground_truth_verification", "weight"),),
    "src/probos/federation/bridge.py": (("federation_outcome", "1.0"),),
    "src/probos/federation/peer.py": (("federation_outcome", "1.0"),),
    "src/probos/proactive.py": (("proactive_silence", "no_response_weight"), ("proactive_think", "trust_weight")),
    _THREAD_FANOUT: (("conversation", "o.weight"),),
    "src/probos/runtime.py": (
        ("red_team_verification", "shapley_weight"), ("device", DEFAULT_WEIGHT), ("system_qa", "weight"),
    ),
    "src/probos/skill_request.py": (("skill_request", "1.0"),),
    "src/probos/substrate/device_service.py": (("device", DEFAULT_WEIGHT),),
    "src/probos/ward_room_router.py": (("ward_room_endorsement", "0.05"),),
}
#: One kind of evidence that two files record: a device's result, and a peer ship's.
SHARED_SOURCES = {"device": 2, "federation_outcome": 2}

#: AD-1439: what is pinned of each rules version: the shipped settings, the (role, success, weight) of each crew-session
#: effect as cognitive/crew_trust.py writes it, and worked examples of the network's arithmetic (``_worked_examples``).
#: Not pinned: what a caller works out before it passes a weight, such as a Shapley share or an avatar's divergence.
#: An entry is never edited after its version has shipped; a change is a new entry.
SHIPPED_RULES: dict[int, dict[str, Any]] = {
    1: {
        "prior": (2.0, 2.0),
        "dream": (0.1, 0.1),
        "proactive": (0.1, 0.0, 0.1),
        "qa": (1.0, 2.0),
        "avatar": (0.4, 0.1),
        "ground_truth": (1.0, 0.5),
        "dampening": {
            "dampening_window_seconds": 300.0,
            "dampening_geometric_factors": (1.0, 0.75, 0.5, 0.25),
            "dampening_floor": 0.25,
            "hard_trust_floor": 0.05,
            "cascade_agent_threshold": 3,
            "cascade_department_threshold": 2,
            "cascade_delta_threshold": 0.15,
            "cascade_window_seconds": 300.0,
            "cascade_global_dampening": 0.5,
            "cascade_cooldown_seconds": 600.0,
            "cold_start_observation_threshold": 20.0,
            "cold_start_dampening_floor": 0.5,
        },
        "crew_session": (
            ("child_producer", "True", "max(float(shapley.get(vote_key, 0.0)), 0.1)"),
            ("child_verifier", "True", "1.0"),
            ("facilitator", "True", "max(float(shapley.get(facilitator_vote_key, 0.0)), 0.1)"),
            ("final_verifier", "True", "1.0"),
            ("child_producer", "False", "1.0"),
            ("child_verifier", "True", "1.0"),
            ("child_verifier", "True", "1.0"),
            ("facilitator", "False", "1.0"),
            ("final_verifier", "True", "1.0"),
        ),
        "worked": {
            "new agent": (5.25, 3.0),
            "mature agent": (22.75, 11.0),
            "at the hard floor": (2.0, 19.0),
            "in a cascade": (2.5, 2.0),
        },
    },
}
_RULES_MOVED = (
    "The scoring rules moved. Raise TRUST_RULES_VERSION in consensus/trust_history.py, add a line to TRUST_RULES that "
    "says what the new version means, and add its entry to SHIPPED_RULES here (AD-1439, #2344)."
)


def credit_sources(source: str) -> tuple[tuple[str, str], ...]:
    """The (source, weight) of each ``record_outcome`` call in ``source`` that reaches the trust network, by line."""
    found: list[tuple[int, str, str]] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr != "record_outcome" or ast.unparse(node.func.value) in _NOT_THE_TRUST_NETWORK:
            continue
        passed = {
            kw.arg: kw.value.value
            if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str) else ast.unparse(kw.value)
            for kw in node.keywords
        }
        found.append((node.lineno, passed.get("source", NO_SOURCE), passed.get("weight", DEFAULT_WEIGHT)))
    return tuple((name, weight) for _line, name, weight in sorted(found))


def crew_session_weights(source: str) -> tuple[tuple[str, str, str], ...]:
    """The (role, success, weight) of each crew-session effect that ``source`` makes, by line, as it writes them."""
    found: list[tuple[int, str, str, str]] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "CrewTrustEffect.create":
            passed = {kw.arg: ast.unparse(kw.value) for kw in node.keywords}
            found.append((node.lineno, passed["role"].strip("'"), passed["success"], passed["weight"]))
    return tuple((role, success, weight) for _line, role, success, weight in sorted(found))


def _pair(network: TrustNetwork, agent: str) -> tuple[float, float]:
    raw = network.raw_scores()[agent]
    return raw["alpha"], raw["beta"]


def _worked_examples(dampening: TrustDampeningConfig) -> dict[str, tuple[float, float]]:
    """What the network makes of outcomes of full weight, + a success and - a failure, from a start that is given."""
    worked: dict[str, tuple[float, float]] = {}
    for example, alpha, beta, outcomes in (
        ("new agent", 2.0, 2.0, "+++++-"),
        ("mature agent", 20.0, 10.0, "+++++-"),  # no cold start: the fourth and the fifth success count a quarter
        ("at the hard floor", 1.0, 19.0, "-+"),  # a score of exactly 0.05: the failure moves nothing
    ):
        network = TrustNetwork(dampening_config=dampening)
        network.create_with_prior("agent-a", alpha, beta)
        for outcome in outcomes:
            network.record_outcome("agent-a", outcome == "+")
        worked[example] = _pair(network, "agent-a")

    network = TrustNetwork(dampening_config=dampening)
    network.set_department_lookup({"agent-a": "science", "agent-b": "science", "agent-c": "medical"}.get)
    for agent in ("agent-a", "agent-b", "agent-c"):
        network.record_outcome(agent, True, weight=2.0)  # each moves far enough to count, and the third trips it
    network.record_outcome("agent-d", True)
    worked["in a cascade"] = _pair(network, "agent-d")
    return worked


def _rel_label(call: ast.Call) -> str:
```

SEARCH:
```python
def test_the_scan_on_a_synthetic_module() -> None:
```
REPLACE:
```python
def test_every_credit_names_its_own_source() -> None:
    """AD-1439 acceptance line 4: no call leaves its source out or takes another caller's."""
    measured = {path: found for path, text in _sources().items() if (found := credit_sources(text))}
    assert measured == CREDIT_SOURCES, _RULES_MOVED
    assert sum(len(calls) for calls in CREDIT_SOURCES.values()) == 21
    owners: dict[str, set[str]] = {}
    for path, calls in CREDIT_SOURCES.items():
        for name, _weight in calls:
            assert name not in {NO_SOURCE, "unnamed", "verification"}, path
            owners.setdefault(name, set()).add(path)
    assert {name: len(paths) for name, paths in owners.items() if len(paths) > 1} == SHARED_SOURCES
    # The one source that is read at run time is written by the same file.
    assert _sources()["src/probos/cognitive/crew_synth.py"].count('"source": "crew_synth",') == 1


def test_the_rules_version_names_the_scoring_rules_in_force() -> None:
    """AD-1439: a change of what SHIPPED_RULES pins fails here until the version goes up and says what it means.

    That is the settings, the crew-session effects and four worked examples; its comment names what is not pinned.
    """
    assert sorted(TRUST_RULES) == list(range(1, TRUST_RULES_VERSION + 1)) == sorted(SHIPPED_RULES), _RULES_MOVED
    assert all(len(meaning) >= 40 for meaning in TRUST_RULES.values())
    config = load_config(_REPO / "config" / "system.yaml")
    measured = {
        "prior": (config.consensus.trust_prior_alpha, config.consensus.trust_prior_beta),
        "dream": (config.dreaming.trust_boost, config.dreaming.trust_penalty),
        "proactive": (
            config.proactive_cognitive.trust_reward_weight, config.proactive_cognitive.trust_no_response_weight,
            config.proactive_cognitive.trust_duty_bonus,
        ),
        "qa": (config.qa.trust_reward_weight, config.qa.trust_penalty_weight),
        "avatar": (
            config.avatar_telemetry.divergence_negative_weight, config.avatar_telemetry.divergence_positive_weight,
        ),
        "ground_truth": (
            config.ground_truth.trust_feedback_success_weight, config.ground_truth.trust_feedback_failure_weight,
        ),
        "dampening": config.trust_dampening.model_dump(),
        "crew_session": crew_session_weights(_sources()["src/probos/cognitive/crew_trust.py"]),
        "worked": _worked_examples(config.trust_dampening),
    }
    assert measured == SHIPPED_RULES[TRUST_RULES_VERSION], _RULES_MOVED


def test_the_scan_on_a_synthetic_module() -> None:
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1439 (YYYY-MM-DD), #2344 -- a durable history of every trust change.** Ends #2344.
- **Why.** A score had no explanation: the reasons were in memory only, and a restart lost them. No score could be worked out again after a change of the scoring rules.
- **Change.** `trust.db` has an append-only table with a row for each change of a score and for each outcome that the hard floor refused: the agent, the time, the weight, the dampening, alpha and beta before and after, the source, the references and the version of the scoring rules. The rows are written in the transaction that saves the scores. The rows of an agent form a chain, and each save checks it, so a score that moved without a reason gets a row that says so. One gap is possible: after an identity merge that raised, the next row says that it does not know where the one before it ended.
- **Sources.** Seven calls left the default source, "verification". Each caller names its own now, the default is "unnamed", and the credit census pins the source and the weight of all 21 calls.
- **Rules version.** It starts at 1. A test fails, and says how to raise it, when a shipped weight, a source, the weight of a crew-session effect or one of four worked examples of the formula changes. How a caller works out the weight it passes is not pinned.
- **Growth.** Not measured. Every row stays, and rows wait in memory until a save succeeds.
- **First start.** One baseline row an agent, marked as history unknown before this. No score moves, and there is no setting.
- **Read.** `GET /api/agent/{agent_id}/trust-history`, newest first, without the ids of episodes, messages, verifiers or voters. The operating time of a row is empty while the vessel clock has no loaded ledger.
- **Different from before.** A second delivery of a crew-session outcome keeps a credit that arrived since the last save. It was dropped before.
- **Shown by.** `tests/test_ad1439_trust_history.py` and the credit census.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1439 -- a trust score is saved together with the rows that explain it (YYYY-MM-DD, #2344)

**Decision.** `trust.db` keeps an append-only history of trust changes. The rows wait in memory and go into the transaction of the scores, under the rule that BF-1179 set for its marks. The table explains the score and does not replace it: `trust_scores` stays the value that the ship reads.

**The chain.** Each row has the values before and after it, and starts where the agent's last row ended. Every save compares each score with the end of its chain and writes a row for a difference. So the last row equals the saved score for every writer, also one that nobody listed: a warm boot, a prune, a decay, or an older version of the ship that ran in between. One exception to "starts where the last row ended": after an identity merge that raised, it is not known what the file holds, and the next row has no values before it and says `unexplained`. A new writer of a durable score saves what waits first, as the crew-session outcome and the identity merge do.

**The scoring rules have a number.** It is a constant in the code and it is in each row. It goes up when a default weight, a source or the formula changes, with a line that says what it means. The credit census pins the shipped settings, the source and weight of each call, the weights of the crew-session effects and four worked examples for each number. It does not pin what a caller works out before its call, such as a Shapley share: whoever changes that raises the number by hand. A weight that a ship sets for itself does not change the number, because the row holds the weight that was used.

**Time.** A row has wall time, and the read adds the operating time from the vessel clock. That is the rule of BF-1018: a stop that is recorded later would make a stored operating time wrong.

**Retention.** Every row is kept. An idle ship writes none. The growth of a busy one was not measured before the change, and nothing bounds it. Rows that wait for a save have no limit either: they stay in memory until a save succeeds. If a limit is ever needed, old rows are summed by agent, source and rules version, and not deleted.

**Rejected.** A row written at once (a crash would leave a reason for a score that was never saved); a second store (two files cannot share a transaction); a setting to turn it off (a gap cannot be filled afterwards); a stored operating time; a required source argument (hundreds of test calls would change and no product call would be better).

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1439_trust_history.py -n 0 -q -rf` | 34 failed, 1 passed (section 5) |
| R2 | C1 | the same | 35 passed |
| R3 | C1 | `PY -m pytest tests/test_ad1428_s2_credit_census.py -n 0 -q` | 8 passed |
| R4 | C1 | section 6, each mutant alone, with both files | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

What the red cases of R1 fail on: the file has no history, so the list of rows is empty; in the save that breaks off, and in the crew session without its row, nothing is refused because nothing writes to the table; the route answers 404; the trust network has no `read_history` and no `restore_record` (an `AttributeError` in the two cases that call them). An import error, or a failure on a line marked "premise", says nothing: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | Issue line |
|---|---|---|---|
| `test_replaying_the_rows_gives_the_saved_scores` (`dream`, `dream_penalty`, `crew_session`, `crew_session_after_a_credit`, `identity_merge`, `two_records_into_one`, `hard_floor`, `run`, `named_sources`, `removed`, `reconciled`, `decayed`) | 12 | **red** | 1 |
| `test_a_restart_goes_on_with_the_history` | 1 | **red** | 2 |
| `test_a_save_that_fails_leaves_scores_and_rows_in_agreement` (`failure`, `cancel`) | 2 | **red** | 3 |
| `test_an_outcome_recorded_during_a_save_waits_whole_for_the_next_one` | 1 | **red** | 3 |
| `test_a_commit_that_reports_a_failure_writes_no_row_twice` | 1 | **red** | 3 |
| `test_a_crew_session_outcome_with_an_unknown_commit_has_one_row` | 1 | **red** | 3 |
| `test_a_crew_session_outcome_without_its_row_is_not_saved` | 1 | **red** | 3 |
| `test_the_other_durable_writers_save_the_waiting_rows_first` (`new`, `duplicate`, `merge`) | 3 | **red** | 3 |
| `test_the_first_run_writes_a_baseline_row_for_each_score` (`file`, `copy`) | 2 | **red** | baseline |
| `test_a_later_copy_that_differs_leaves_a_restored_row` | 1 | **red** | 1 |
| `test_a_score_that_moved_without_a_row_is_found` (`in_memory`, `in_the_file`) | 2 | **red** | 1 |
| `test_a_new_ship_knows_its_whole_history` | 1 | **red** | baseline |
| `test_scores_and_ranks_are_the_same_with_and_without_the_history` | 1 | green | 5 |
| `test_a_row_says_what_the_outcome_was` | 1 | **red** | 4 |
| `test_a_merge_with_an_unknown_commit_leaves_rows_that_still_explain_the_scores` | 1 | **red** | 3 |
| `test_a_page_that_sqlite_cannot_be_asked_for_is_refused` | 1 | **red** | read |
| `test_the_route_answers_503_without_a_trust_network` | 1 | **red** | read |
| `test_the_route_gives_no_operating_time_before_the_ledger_is_loaded` | 1 | **red** | read |
| `test_the_route_gives_the_changes_newest_first_and_no_reference` | 1 | **red** | read |

Nineteen functions, 35 cases: 34 red and 1 green on the base. The census file goes from 6 functions to 8 with `test_every_credit_names_its_own_source` (issue line 4) and `test_the_rules_version_names_the_scoring_rules_in_force`; it cannot be imported on the base, because the module it reads is new.

**Traced by reading.** A second outcome in the same direction has the factor 0.75, the third 0.5, and from the fourth 0.25 raised to 0.5 while alpha + beta is under 20: five full successes end at 5.25. After the turn of direction the factor is 1.0. Crew session after a credit: 2 + 1 + 0.75 = 3.75, and a second delivery keeps the 0.75. The merge: 3.0 + (3.0 - 2.0) = 4.0. A score of 1/31 is under the floor of 0.05. The census examples: a mature agent (30 observations, no cold start) gets 1 + 0.75 + 0.5 + 0.25 + 0.25 = 2.75, so 22.75, and the failure after it a full 1.0; 1/20 is the same float as 0.05, so the failure is refused, and the success after it counts in full; a success of weight 2.0 moves a new agent from 0.5 to 2/3, more than 0.15, so the third agent in the second department trips the breaker, and the fourth agent gets 1.0 * 0.5. The merge that raised: the target's last row is `merged` and its next one has no values before it, one gap; the source's last row is `removed`, so its next one starts a chain.

**"Every credit path" is covered in two halves that meet:** T-1 replays the dream, the crew session, the merge, the floor and the run through the real code, and all fifteen names a caller passes; the census reads from the source that each of the 21 calls passes its name and weight. T-2 and T-3 hold the feedback engine and the proactive loop to the exact call.

**The clock.** Nothing sleeps. The dampening window of 300 s is not left inside a test, and no time decides a case.

**Not covered here:** the red team, the system QA and the endorsement by a run of their own (the census pins their call); the values that no pin holds (2.3); the growth on a live ship; a concurrent second process on the same `trust.db`, which the store does not support.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file and `tests/test_ad1428_s2_credit_census.py`)

Each Old text stands once in its file after the blocks. In the Red column a test without a case list means all its cases. Two red names live in the census, an existing test file that the runner takes as its extra file: `test_every_credit_names_its_own_source` and `test_the_rules_version_names_the_scoring_rules_in_force`. All others are in T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/consensus/trust.py` | `self._history.pending.extend(plan.history)` | `pass` | `test_replaying_the_rows_gives_the_saved_scores` (`dream`, `dream_penalty`, `crew_session_after_a_credit`, `identity_merge`, `two_records_into_one`, `hard_floor`, `run`, `named_sources`, `removed`, `reconciled`), `test_a_restart_goes_on_with_the_history`, `test_a_save_that_fails_leaves_scores_and_rows_in_agreement`, `test_an_outcome_recorded_during_a_save_waits_whole_for_the_next_one`, `test_a_commit_that_reports_a_failure_writes_no_row_twice`, `test_a_crew_session_outcome_with_an_unknown_commit_has_one_row`, `test_the_other_durable_writers_save_the_waiting_rows_first`, `test_a_later_copy_that_differs_leaves_a_restored_row`, `test_a_score_that_moved_without_a_row_is_found`, `test_a_new_ship_knows_its_whole_history`, `test_a_row_says_what_the_outcome_was`, `test_a_merge_with_an_unknown_commit_leaves_rows_that_still_explain_the_scores`, `test_the_route_gives_the_changes_newest_first_and_no_reference` |
| M2 | `src/probos/consensus/trust.py` | `del self._history.pending[:len(history)]` | `self._history.pending.clear()` | `test_an_outcome_recorded_during_a_save_waits_whole_for_the_next_one` |
| M3 | `src/probos/consensus/trust.py` | `) ON CONFLICT(seq) DO NOTHING"` | `)"` | `test_a_commit_that_reports_a_failure_writes_no_row_twice` |
| M4 | `src/probos/consensus/trust.py` | `if self._unsaved_counts or self._history.pending:<NL>                    await self._save_locked(self._db)  # BF-1179: below` | `if self._unsaved_counts:<NL>                    await self._save_locked(self._db)  # BF-1179: below` | `test_the_other_durable_writers_save_the_waiting_rows_first` (`new`, `duplicate`) |
| M5 | `src/probos/consensus/trust.py` | `if self._unsaved_counts or self._history.pending:<NL>                    await self._save_locked(self._db)  # BF-1179: the merge` | `if self._unsaved_counts:<NL>                    await self._save_locked(self._db)  # BF-1179: the merge` | `test_the_other_durable_writers_save_the_waiting_rows_first` (`merge`) |
| M6 | `src/probos/consensus/trust.py` | `await self._db.executemany(_INSERT_HISTORY, [astuple(row) for row in plan.history])` | `pass` | `test_replaying_the_rows_gives_the_saved_scores` (`crew_session`, `crew_session_after_a_credit`), `test_a_crew_session_outcome_with_an_unknown_commit_has_one_row`, `test_a_crew_session_outcome_without_its_row_is_not_saved`, `test_the_other_durable_writers_save_the_waiting_rows_first` (`new`, `duplicate`) |
| M7 | `src/probos/consensus/trust.py` | `await self._db.executemany(_INSERT_HISTORY, [astuple(row) for row in moved])` | `pass` | `test_replaying_the_rows_gives_the_saved_scores` (`identity_merge`, `two_records_into_one`), `test_the_other_durable_writers_save_the_waiting_rows_first` (`merge`) |
| M8 | `src/probos/consensus/trust.py` | `self._history.accept(moved)` | `pass` | `test_replaying_the_rows_gives_the_saved_scores` (`identity_merge`, `two_records_into_one`) |
| M9 | `src/probos/consensus/trust.py` | `self._history.forget((*planned, *(merge.source_key for merge in merges)))` | `pass` | `test_a_merge_with_an_unknown_commit_leaves_rows_that_still_explain_the_scores` |
| M10 | `src/probos/consensus/trust.py` | `self._history.settle(scores)  # AD-1439: no score is saved without the rows that lead to it` | `pass` | `test_replaying_the_rows_gives_the_saved_scores` (`removed`, `reconciled`, `decayed`), `test_a_new_ship_knows_its_whole_history`, `test_a_merge_with_an_unknown_commit_leaves_rows_that_still_explain_the_scores` |
| M11 | `src/probos/consensus/trust.py` | `self._history.settle(self.raw_scores(), "baseline" if self._history.first_run else "unexplained")` | `pass` | `test_the_first_run_writes_a_baseline_row_for_each_score` (`file`) |
| M12 | `src/probos/consensus/trust.py` | `"baseline" if self._history.first_run else "restored"` | `"restored"` | `test_the_first_run_writes_a_baseline_row_for_each_score` (`copy`) |
| M13 | `src/probos/consensus/trust.py` | `"baseline" if self._history.first_run else "restored"` | `"baseline"` | `test_a_later_copy_that_differs_leaves_a_restored_row` |
| M14 | `src/probos/consensus/trust.py` | `newest.append((row[0], row[1], row[2], row[3]))` | `pass` | `test_a_restart_goes_on_with_the_history`, `test_a_later_copy_that_differs_leaves_a_restored_row`, `test_a_score_that_moved_without_a_row_is_found` (`in_the_file`) |
| M15 | `src/probos/consensus/trust.py` | `counted_episodes=tuple(counted_episodes),` | `counted_episodes=(),` | `test_a_row_says_what_the_outcome_was` |
| M16 | `src/probos/consensus/trust.py` | `floor_hit=True,<NL>                source=outcome.source,` | `floor_hit=True,` | `test_replaying_the_rows_gives_the_saved_scores` (`hard_floor`) |
| M17 | `src/probos/consensus/trust.py` | `source: str = UNNAMED_SOURCE,` | `source: str = "verification",` | `test_a_row_says_what_the_outcome_was` |
| M18 | `src/probos/consensus/trust.py` | `ORDER BY seq DESC LIMIT ?` | `ORDER BY seq LIMIT ?` | `test_the_route_gives_the_changes_newest_first_and_no_reference` |
| M19 | `src/probos/consensus/trust.py` | `waiting = [row for row in self._history.pending if row.agent_id == slot]` | `waiting = []` | `test_the_route_gives_the_changes_newest_first_and_no_reference` |
| M20 | `src/probos/consensus/trust_history.py` | `if last != before:` | `if last is None:` | `test_a_score_that_moved_without_a_row_is_found` (`in_memory`) |
| M21 | `src/probos/consensus/trust_history.py` | `TRUST_RULES_VERSION = 1` | `TRUST_RULES_VERSION = 2` | `test_a_row_says_what_the_outcome_was`, `test_the_rules_version_names_the_scoring_rules_in_force` |
| M22 | `src/probos/routers/agents.py` | `runtime: Any = Depends(get_runtime),<NL>    _: None = Depends(require_crew_scope),<NL>) -> TrustHistoryResponse:` | `runtime: Any = Depends(get_runtime),<NL>) -> TrustHistoryResponse:` | `test_the_route_gives_the_changes_newest_first_and_no_reference` |
| M23 | `src/probos/proactive.py` | `source="proactive_think",` | `` | `test_every_credit_names_its_own_source` |
| M24 | `src/probos/runtime.py` | `source="system_qa",` | `source="red_team_verification",` | `test_every_credit_names_its_own_source` |
| M25 | `src/probos/ward_room_router.py` | `weight=0.05,` | `weight=0.06,` | `test_every_credit_names_its_own_source` |
| M26 | `config/system.yaml` | `trust_boost: 0.1` | `trust_boost: 0.2` | `test_the_rules_version_names_the_scoring_rules_in_force` |
| M27 | `src/probos/consensus/trust_history.py` | `row = self._row(agent_id, kind, self._last.get(agent_id), after)` | `row = self._row(agent_id, kind, None, after)` | `test_replaying_the_rows_gives_the_saved_scores` (`removed`, `reconciled`, `decayed`), `test_a_later_copy_that_differs_leaves_a_restored_row`, `test_a_score_that_moved_without_a_row_is_found` (`in_the_file`) |
| M28 | `src/probos/routers/agents.py` | `Query(default=None, ge=1, le=MAX_HISTORY_SEQ),` | `Query(default=None, ge=1),` | `test_the_route_gives_the_changes_newest_first_and_no_reference` |
| M29 | `src/probos/consensus/trust.py` | `raise ValueError("trust_history_page_invalid")` | `pass` | `test_a_page_that_sqlite_cannot_be_asked_for_is_refused` |
| M30 | `src/probos/routers/agents.py` | `if clock is not None and clock.ready:` | `if clock is not None:` | `test_the_route_gives_no_operating_time_before_the_ledger_is_loaded` |
| M31 | `src/probos/routers/agents.py` | `raise HTTPException(status_code=503, detail="trust_network_unavailable")` | `pass` | `test_the_route_answers_503_without_a_trust_network` |
| M32 | `src/probos/consensus/trust.py` | `return score <= self._dampening_config.hard_trust_floor` | `return score < self._dampening_config.hard_trust_floor` | `test_the_rules_version_names_the_scoring_rules_in_force` |
| M33 | `src/probos/consensus/trust.py` | `min(state.consecutive_count - 1, len(factors) - 1)` | `min(state.consecutive_count - 1, 2)` | `test_the_rules_version_names_the_scoring_rules_in_force` |
| M34 | `src/probos/consensus/trust.py` | `dampening_factor *= cfg.cascade_global_dampening` | `dampening_factor *= 1.0` | `test_the_rules_version_names_the_scoring_rules_in_force` |
| M35 | `src/probos/cognitive/crew_trust.py` | `weight=max(float(shapley.get(vote_key, 0.0)), 0.1),` | `weight=max(float(shapley.get(vote_key, 0.0)), 0.2),` | `test_the_rules_version_names_the_scoring_rules_in_force` |
| control | `src/probos/consensus/trust.py` | `# AD-1439: before the listeners, like the score itself` | `# AD-1439: before the listeners` | `none` |

Thirty-five mutants and the control; none is slow. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the changed files of `src/`, T-1's file and the census.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 trust | `test_ad1439_trust_history`, `test_ad1428_s2_credit_census`, `test_trust`, `test_trust_concurrency`, `test_trust_dampening`, `test_trust_events`, `test_trust_reconcile`, `test_bf1179_each_episode_counts_toward_trust_once`, `test_bf907_trust_identity`, `test_bf879_designed_agents_start_probationary`, `test_ad1130_outcome_only_room_trust`, `test_ad1244_verdict_criteria`, `test_ad1282_verifier_credit_full_chain`, `test_ad1343_stop_crossing_finalizer`, `test_ad640_tiered_trust`, `test_ad702_diplomatic_relations`, `test_ad588_telemetry_introspection`, `test_ad1258_self_knowledge`, `test_database_hardening`, `test_public_apis` |
| G2 callers | `test_feedback_engine`, `test_proactive`, `test_system_qa`, `test_bf934_s2_secondary_gates`, `test_ad528c_trust_feedback`, `test_ad853_capability_request`, `test_ad906_skill_request_store`, `test_ad843c1_device_actuation`, `test_ad843c2_device_consensus`, `test_ad480_federation_mcp_a2a`, `test_dreaming`, `test_ad959_shutdown_light_consolidation` |
| G3 the copy, the boot and the stop | `test_issue1419_failed_start_rollback`, `test_knowledge_store`, `test_ad585_tiered_knowledge`, `test_ad1340_s1b_erasure_reaches_the_knowledge_store`, `test_bf1018_s3_seed_leaves_archived_episodes`, `test_bf656_boot_log_hygiene`, `test_bf1047_s2b_the_stop_has_time_to_end`, `test_persistent_identity`, `test_reset_integration` |
| G4 routes | `test_ad1007_capability_gate`, `test_bf940_s3_route_serialisation`, `test_ad1378_s0_route_provenance`, `test_ad1192_owned_steps_dm` |
| G5 censuses and registries | `test_ad1256_store_registry`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_store_writes`, `test_ad1195_eventlog_pair_freeze`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1324_srp_layout`, `test_ad1391_s6_bf_corpus`, `test_layer_boundaries` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What names the changed files.** `docs/development/store-baseline.yaml:74-81` (D-1). The store census has one row for the whole of `trust.py`, "trust records": unchanged, and the new module writes no SQL. `docs/development/architecture-baseline.yaml:674`, `:1039` list `TrustNetwork` and `WarmBootService` for lines and methods already: unchanged. `docs/development/seams/p0-manifest.yaml:113` names a method of the trust network: unchanged.

**Repository checks:** `compileall`; `scripts/check_store_registry.py --check`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes, so the config reference, the facade baseline and the profiles stay. If a check says that a generated document is out of date, stop and report which.

**Reviewer's checklist (properties to verify).** (a) After any save, and after any durable write by the crew session or the merge, the last row of each agent equals its saved score. (b) A score never reaches the disk before the rows that lead to it; enumerate the writers of `trust_scores`. (c) After a save that fails, is cancelled, or fails after its commit, the next save works and no row is there twice. (d) No score, event, dampening state or rank differs from the base, except the kept credit at a second delivery (2.2). (e) Every caller names its own source. (f) The route returns no id of an episode, a message, a verifier or a voter, and it is behind the crew-scope token. (g) A network without a store keeps no rows in memory. (h) A row starts where the agent's row before it ended, except the `unexplained` row with an empty before that follows a merge that raised. (i) The route answers 422 for a key outside the range, 503 without a trust network, and no operating time while the clock's ledger is not loaded. (j) No text claims more of the rules version than the pin holds (2.2, question 2; 2.3).

## 8. Pull request paragraph

> **Every change of a trust score now leaves a durable record of why.** Until now the reasons were kept in memory and lost at a restart, so nobody could say why a crew member has its score, and no score could be worked out again when the scoring rules change. The trust store now has an append-only table. It has a row for each change, and for each outcome that the hard floor refused: the time, the weight, the dampening, alpha and beta before and after, the source, the references, and the version of the scoring rules. The rows are written in the same transaction as the scores, so the two agree after a crash. Each save also checks that every score is where its last row left it, and writes a row that says so when it is not. After an identity merge that raised, the next row cannot say where the one before it ended, and is marked so. Seven calls recorded the wrong or a vague source, and each caller now names its own; a census test pins them. The rules have a version, and a test asks for a new one when a shipped weight, a source, a crew-session weight or one of four worked examples of the formula changes; what a caller works out before its call is not pinned. The first start writes one baseline row an agent, marked as history unknown before this. `GET /api/agent/{agent_id}/trust-history` reads the changes, newest first, without the ids of episodes, messages, verifiers or voters.
>
> No weight, formula, score or rank changes, and there is no new setting. Every row is kept, and the growth was not measured. One loss ends: a second delivery of a crew-session outcome used to drop a credit that had arrived since the last save, and now keeps it.
>
> AD-1439. Refs #2344.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **All five acceptance lines are met, and this issue ends here.**
>
> - **Replaying an agent's rows gives its current alpha and beta,** exactly, for the dream, the crew session, the identity merge, the hard floor, a dampened run, every named source, removal and decay. Each save checks this for every agent, so a path that nobody listed leaves a row too. Each row starts where the one before it ended, with one exception: after an identity merge that raised, the next row says that it does not know (noted on #2333).
> - **The history survives a restart** and goes on where it ended.
> - **A save that fails, is cancelled, or fails after its commit** leaves scores and rows in agreement, and no row is written twice.
> - **Every caller names its own source.** Seven calls did not. The census pins the source and the weight of all 21.
> - **Scores and ranks are the same with and without the history.** No existing score moved.
>
> [34] of the [35] new cases failed before the change, and each of [35] mutants turned the named tests red.
>
> **Different from the issue:** the row has wall time, and the read adds the operating time. The ship's rule is that stored times stay wall time, because a stop can be recorded afterwards. **Growth was not measured.** An idle ship writes no rows. A nominal scenario is about 360 rows an operating hour: 15 crew members, the default cooldown of 300 s with every think speaking, and six scheduled dreams with one credit and one penalty each. It is no upper bound: a shorter cooldown (60 s is allowed), a consolidation that somebody asks for, credits that follow events, and rows of creation and removal come on top. Bytes an hour are not known. Rows that wait for a save have no limit either, so a ship whose saves keep failing gathers them in memory.
>
> **For the Captain:** there is nothing to set. The recording starts with the first start on this version, so each session on an older version is still lost. A reset that removes the scores removes the history too. To measure the growth, after some operating hours and with the ship stopped, open `trust.db` with `sqlite3` in the data folder and run the two statements below. The first and the last `at` alone are wall time and count every stasis, so the query takes the recorded stops from the ledger of the vessel clock. It subtracts only the part of each stop that lies between the first row and the last-alive mark of the clock. That matters at the first start: its rows get their time before the clock starts, and the clock records the stop before that start as lasting until then, so the first row can lie inside a recorded stop.
>
> ```sql
> ATTACH 'vessel_clock.db' AS clock;
> SELECT w.changes,
>        (w.last_alive - w.first_at
>         - (SELECT COALESCE(SUM(MAX(0, MIN(s.end_wall, w.last_alive) - MAX(s.start_wall, w.first_at))), 0)
>            FROM clock.stasis_interval AS s)) / 3600.0 AS operating_hours
> FROM (SELECT SUM(kind <> 'baseline') AS changes, MIN(at) AS first_at,
>              (SELECT last_alive_wall FROM clock.vessel_alive) AS last_alive
>       FROM trust_history) AS w;
> ```
>
> Changes divided by hours is the rate. A stop that was not clean is known to about a minute. The size of the file before and after gives the bytes.
>
> **For #2342 and #2345:** a change of a weight, a source or the formula raises the rules version. A test asks for it when a shipped weight, a source, a crew-session weight or a worked example of the formula changes. How a caller works out the weight it passes (a Shapley share, an avatar's divergence) is not pinned, and whoever changes that raises the version by hand. A recalibration is a row of a new kind and needs no change of the table.

The orchestrator then ends #2344, ticks its line on #2076 if there is one, and adds to #2333 the line on the cancel of a merge and the line on the gap after a merge that raised (2.3).

## 10. Acceptance criteria

- [ ] **Issue line 1:** replay equals the score for every credit path (T-1, and the census for each caller).
- [ ] **Issue line 2:** the history survives a restart (T-1).
- [ ] **Issue line 3:** scores and rows agree after a save that breaks off (T-1).
- [ ] **Issue line 4:** no caller records a source that is not its own (the census).
- [ ] **Issue line 5:** scores and ranks are the same with and without it (T-1).
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows sixteen paths: this contract, nine under `src/`, one under `docs/`, five under `tests/`.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] A whole review: what a durable trust write holds is a shared contract, and it gets a part more. Round 1 was that review; its repair changes no shared contract, so round 2 is a review of the delta.
- [ ] No claim is wider than its evidence: the chain (one gap), the growth (a scenario, not measured) and the rules version (what the pin holds) read the same in 2.2, 2.3, both tracker blocks, section 8 and section 9.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2344 is ended by the orchestrator after the merge, with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 56 SEARCH/REPLACE blocks: 41 in `src/` (S-2 twenty-nine, S-3 one, S-4 two, S-5 two, S-6 two, S-7 one, S-8 one, S-9 three), 1 in `docs/` (D-1), 12 in `tests/` (T-2 four, T-3 four, T-4 one, T-5 three) and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-1, T-1). Generated files in C1: none (D-1 edits a reviewed baseline by hand). Date placeholders 2 in the tracker blocks. T-1 19 functions, 35 cases (34 red, 1 green on the base); the census 8 functions (6 on the base); mutants 35 (M1 to M35), control 1, slow 0.

**Batching:** it stands alone, one gate and one pull request. It shares no file with #2338. BF-1180 is in the base; it changed `runtime.py`, `api_models.py` and `store-baseline.yaml` in other places, and every block still applied once.

## 11. What this does not change

Every weight, the dampening, the hard floor and the cascade breaker; any existing score or rank; the 500 events in memory and what the profile and the avatar read from them; the receipts, snapshots, merge records and counted episodes; the format and schedule of the Knowledge Store's copy; `prune_agent`; the reset; any setting.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `9a9603aaea7dfa3cb96e788f9cd0e3836b407612`, tree `6dafa0a5c315ff5d2011c7c70e6d109f74c6c9ae`)

The blocks were applied by script on this tree, each once. The first reading was on `47bbe55d4`; between the two, `git diff --stat` shows changes in these of the files named here: `runtime.py`, `api_models.py`, `config_models/emergence.py`, `substrate/vessel_clock.py` and `store-baseline.yaml`. Line numbers in them, and all others, are reading aids.

| Claim | Evidence |
|---|---|
| What `TrustEvent` keeps; `source` ends in the input object | `consensus/trust.py:132-146`, `:231-239`, `:415-423` |
| The refusal is the first act of an outcome; no await between plan, marks and publication | `trust.py:414`, `:440-456` |
| The step is weight times dampening, and the floor adds nothing | `trust.py:524-566` |
| A core-tier agent's outcome moves nothing | `trust.py:463-479` |
| The save: one moment, one transaction, a cancel ends it, only the saved marks go | `trust.py:1291-1325` |
| The crew session's transaction, its receipt, and the three ways it publishes | `trust.py:764-905` |
| A second delivery puts the file's score over memory | `trust.py:777-790`, `:1051-1063` |
| The merge: one transaction, `except Exception`, memory after the commit | `trust.py:1409-1465` |
| Writers of `trust_scores` | `trust.py:803`, `:1307`, `:1423`, `:1428` |
| Warm boot sets the two values itself | `warm_boot.py:94-100` |
| A prune deletes the record itself | `runtime.py:7068-7069` |
| The seven calls without a source | `cognitive/feedback.py:122`, `:227`; `proactive.py:1712-1717`, `:1962-1967`; `runtime.py:5159-5166`, `:7297-7299`; `ward_room_router.py:1292-1298` |
| The replay of the crew synthesis reads a source that the same file writes | `cognitive/crew_synth.py:428`, `:640` |
| The source of a crew-session effect is one constant | `consensus/crew_trust_effect.py:19`, `:109`, `:123` |
| Shipped weights | `config/system.yaml:27-28`, `:225-226`, `:766-767`, `:1038-1040`, `:1198-1213`, `:1328-1329`, `:1628-1629` |
| The dampening fields and defaults | `config_models/emergence.py:291-312` |
| Stored times stay wall time, and a reader converts | `substrate/vessel_clock.py:11-13`, `:200-206`, `:382-392` |
| A clock whose ledger is not loaded says so in `ready`, and its `to_active` returns the wall time without an error | `substrate/vessel_clock.py:176`, `:184-189`, `:200-206`, `:302` |
| The ledger's columns that section 9 reads | `substrate/vessel_clock.py:60-78` |
| A service that is off answers 503 on a neighbour route; a runtime has a trust network from its construction | `routers/agents.py:2067` (candidate); `runtime.py:789` |
| The nine crew-session effects, and the minimum of 0.1 | `cognitive/crew_trust.py:294-354`, `:384-396`, `:405-417`, `:445-484` |
| The floor, the dampening of a run, the cold start and the cascade | `consensus/trust.py:561-580`, `:583`, `:652-693`, `:1283-1289` (candidate) |
| The cooldown can be set to 60 s; dreams are scheduled each 600 s | `routers/agents.py:430-443`; `proactive.py:1166`, `:1205-1208`; `config/system.yaml:220` |
| The flush each 60 s, and the proactive cooldown | `dream_adapter.py:327`, `:337-342`; `proactive.py:792` |
| The crew-scope dependency on an agent route | `routers/agents.py:64`, `:2048-2055` |
| `executemany` is in the connection protocol | `protocols.py:340` |
| The baseline row and what the checker says about a new table | `docs/development/store-baseline.yaml:74-81`; `scripts/check_store_registry.py:1084-1092` |

## 14. Absence Verified (2026-12-31, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing durable holds the reasons | Grep `trust_history` and `TrustEvent(` in `src` | names of variables and a degraded reason of the avatar; two constructions in `trust.py` | yes |
| `restore_record`, `read_history` on the trust network and the table are new | Grep `restore_record`, `read_history`, `trust_history` in `src` | `read_history` belongs to the deferred turns only | yes |
| `decay_all` of the trust network has no caller in `src` | Grep `decay_all(` in `src` | `dreaming.py:2689` calls the router's | yes |
| No other code sets a record's alpha or beta | Grep `.alpha =`, `.beta =` in `src` | `trust.py`, `warm_boot.py:99-100` | yes |
| Every call of `record_outcome` on a trust network | Grep `record_outcome(` in `src`, and the census | the 21 calls of 2.2; the other receivers are the strategy advisor, the peer registry and the federation map | yes |
| Tests that hold the exact arguments of a changed call | Grep `record_outcome.assert_*with` and `call_args` in `tests` | four in `test_feedback_engine.py`, four in `test_proactive.py`; `test_ad528c_trust_feedback.py` holds a call that does not change | yes |
| A test double of a changed caller that would refuse `source` | Grep `def record_outcome(` in `tests` | doubles with keyword catch-alls or a `source` parameter; the narrower ones serve callers that do not change | yes, for what the search can see |
| No crew-session effect is made outside `cognitive/crew_trust.py` | Grep `CrewTrustEffect(.create)?(` in `src` | nine `create` calls there; `crew_finalizer.py:897` builds one again from a stored payload | yes |
| Only a merge that raised leaves an `unexplained` row with an empty before | Reading of S-1: `None` enters the ends of the chains by `forget` only, and Grep `forget(` in `consensus` | one call, in the merge | yes |
| No test holds the default source but one | Grep `"verification"` in `tests` | `test_trust_concurrency.py:406`; the others are doubles' own defaults | yes |

**Not verified:** nothing was run. I did not measure rows or bytes on a live ship and read no live data. I did not open every test that boots a runtime. The results of the worked examples, the red cases and the mutants are readings.

## 15. Prior Art and Blind Spots

Two outside searches. **Adopted:** writing an audit record in the same transaction as the change it describes, as [this account of an audit log](https://gaevoy.github.io/2021/03/18/audit-log-via-transactional-outbox.html) does; its author also names the weak point, that a developer can forget to record, and the chain check answers that here. **Adapted:** the snapshot and replay of [event sourcing](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing): the baseline is the snapshot, but the rows are not the source of the score. **Background:** the score is the mean of a beta distribution over counted outcomes, as in the [beta reputation system](https://mn.uio.no/ifi/english/people/aca/josang/publications/ji2002-bled.pdf); the search found nothing on versions of the scoring rules. From inside: BF-1179 (one moment, one transaction, a saved part only), AD-1130 (receipts beside the score), BF-907 (merges and snapshots), BF-1018 (times). `docs/research/reference-projects.md`: judged at 2026-12-31, no listed project was examined, because none is about reputation scores; considered, deferred.

- **A correct row that is lost.** Held by tests: a row that arrives during a save, a commit that took effect and reported a failure, a cancel, and a crew-session outcome whose commit is not known.
- **A number used twice** would drop a row without a sound, because a conflict is skipped. Numbers are never reused in a run, also after a draft that was not written, and the next run starts after the highest one in the file. Gaps in the numbers mean nothing.
- **Two processes on one `trust.db`** would skip each other's rows. The store does not support that today either: each save replaces the whole score table.
- **An older version that runs in between** leaves its changes as one `unexplained` row an agent at the next start of this version, with one warning in the log.
- **A crash while the copy is older.** Warm boot puts the older score back; the `restored` row says so, and the lost step is visible.
- **Going back to the old version:** it ignores the table. Nothing needs to be undone.
- **A ship without a Knowledge Store** has no flush each minute. Its rows wait in memory with the scores until the stop, and a crash loses both together. **A ship whose saves keep failing** gathers them in the same way, without a limit, until a save succeeds.
- **A merge that raised** leaves the one gap a chain can have (2.2). A restart reads the ends of the chains from the file again.
- **What a dampening of 0 or a weight of 0 does:** an outcome that moves nothing still has a row, because the trust network accepted it.
- **Privacy.** The table names which agent voted on a post (`verifier_id`). It is in the ship's own file, as the Ward Room's endorsement is, and the route leaves it out.
