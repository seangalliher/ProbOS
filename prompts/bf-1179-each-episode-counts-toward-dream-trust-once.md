# BF-1179: each episode counts toward dream trust consolidation at most once

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30, after review round 1 (section 2.5); again after review round 2, the published guarantees only (sections 2.2 and 2.3)
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2341 (part of #2076). **This change ends it (section 9).**
**Dependencies:** none. **Base:** `origin/main`, commit `55aac7794f38c76cb372070294cbbec7b111fbaf`, tree `50139ed19e87267b3f746baa62bc9f68cbbbf7c2`. The change is built again on this base, not on round 1's candidate. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1179, given by the orchestrator (claimed on #2173). A defect and not a feature: a score that says "observed successes" counts the same success many times.
**Kind:** four source files, one reviewed baseline row, one new test file, one line in each of two existing test files, no setting. **Size:** 20 edit blocks in `src/`, 1 in `docs/`, 2 in `tests/`, 2 tracker blocks, 1 new file of 22 test functions (33 cases).
**The next review is a whole review:** what a durable trust write and the Knowledge Store's copy hold is a shared contract, and it changes (section 2.4).

Design: holds: `TrustNetwork.record_outcome` is the one place where a dream's credit is written or refused, and `trust.db` is the one store that is saved with the scores. Round 1 showed that the marks need one rule more: no score becomes durable before the marks of the credits in it. All writers of a durable score are in `trust.py`, and the two copies go through it now.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

Each full dream reads the latest 50 episodes and gives one trust outcome to every agent that two or more of them name as successful. Nothing records which episodes were counted. While the ship is idle the same 50 are read again at the next dream, so the same work is credited again. Failures repeat in the same way.

## 2. Decisions

### 2.1 Is the premise true, and how far does it reach

Yes, and on a live ship it is worse than the issue says.

| Question | Answer |
|---|---|
| Who consolidates trust | `_consolidate_trust` (`cognitive/dreaming.py:2763-2827`), called by the full dream (`:541`) and by the shutdown path (`:436`). No other caller in `src`, `scripts` or `config` |
| How often a full dream runs | The monitor loop: idle for 300 s and 600 s since the last dream (`:3501-3505`; `config/system.yaml:219-220`), so about six an hour. `force_dream` (`/dream now`, the Surgeon, the Counselor) comes on top, without the interval |
| Is there a guard against a repeat | No. The micro-dream's manifest (AD-538b) filters Step 0 only (`:297-305`). Step 3 reads `recent(50)` afresh (`:526`) |
| What a refused write looks like | `record_outcome` raises `RuntimeError("trust_write_in_progress")` as its first act (`consensus/trust.py:388`, `:400-405`). The dream logs a WARNING and goes on |
| When scores reach the disk today | `trust.db`: at the stop (`trust.py:341`); between stops only a crew-session outcome (`:754-765`) or an identity merge (`:1308-1313`) writes rows. The Knowledge Store gets a copy of the live scores every 60 s (`dream_adapter.py:327-329`) and at the stop, before `trust.db` is saved (`startup/shutdown.py:2325-2327`, `:2355`) |
| Which of the two a boot believes | The copy: `trust.db` is loaded first (`startup/infrastructure.py:120`), then warm boot puts the copy over it, agent by agent (`warm_boot.py:91-100`). An agent without an entry in the copy keeps its score from `trust.db`; so does every agent when there is no copy |

**The issue's table, by the code's constants** (`trust_boost` 0.1; factors 1.0, 0.75, 0.5, 0.25; at least 0.5 while alpha + beta is under 20; `config_models/emergence.py:295-312`):

| Dream | Factor | Alpha | The issue |
|---|---|---|---|
| 1 | 1.0 | 2.100 | 2.10 |
| 2 | 0.75 | 2.175 | 2.18 |
| 3 | 0.5 | 2.225 | 2.23 |
| 4 to 6 | 0.25, raised to 0.5 | 2.275, 2.325, 2.375 | 2.27, 2.32, 2.37 |

It agrees.

**What contradicts the issue: "Dampening makes the repeats smaller."** True in its reproduction, where the dreams follow at once. Not true of idle dreams on a ship. Dampening counts outcomes within 300 s of the first one of a run (`trust.py:446-454`). Idle dreams are at least 600 s apart, so each one starts a new run and its repeat has the full weight: up to 0.6 alpha in an idle hour, for one pair of old episodes.

**Found on the way: one episode can pass the threshold alone.** `build_episode` adds an agent once for each step it carried out (`dream_adapter.py:370-387`), and the count goes up once for each time the agent is named. A command with two steps by one agent is one episode that counts as two. That is the same defect inside one dream, so it is repaired here.

### 2.2 The repair

**The rule.** An agent that two or more episodes of the window name with the same outcome, at least one of them not counted for that agent yet, gets one outcome; those uncounted episodes are then counted.

| The window holds, for one agent | Outcome | Counted afterwards |
|---|---|---|
| Two new successes | one credit (`trust_boost`) | both |
| One new success and one counted success | one credit | both |
| One new success alone | none | nothing: it waits, and the next success brings the credit for both |
| Two counted successes | none | as before |
| Two successes and two failures, all new | one credit and one penalty | all four |
| One success and one failure | none | nothing: each waits for a second of its kind |
| An episode with a success and a failure inside | none, as before | nothing |
| Failures | the same rule, with `trust_penalty` | the same |

"Counted" is kept for each agent: an episode can be counted for one agent and still wait for another. Several new episodes in one dream give one credit, as now.

**Choice 1: where the mark lives.** Ranked:

1. **Chosen: a table in `trust.db`, written in the same transaction as the scores.** After a crash the file holds both or neither. It goes with the scores in a reset (`__main__.py:3016`), it uses the connection factory that the store has, and #2344 wants its history in the same transaction. No new store, no wiring.
2. A second manifest of the same kind (a JSON file). It is written at once, while the scores wait: a crash keeps the mark and loses the credit. It rewrites the whole file for each episode, survives a reset of the scores, and must be bound late.
3. A field on the episode. It writes the episodic collection, which the shutdown path must not do (`dreaming.py:393-396`), and an episode has several agents.
4. Memory only. It fails the second acceptance line.

**Choice 2: the unit of persistence** (new after round 1). **The rule: a score becomes durable only together with, or after, the marks of the credits in it.** Ranked:

1. **Chosen: `trust.db` is saved first, and the copy is made from what that save wrote.** The dream changes memory only, as on the base. The flush, each 60 s, and the stop call `save_and_copy`: one transaction writes scores and marks, and the Knowledge Store then gets exactly the scores of that transaction. The two other writers of a durable score, the crew-session outcome and the identity merge, first save what is pending, under the lock they already hold. One rule covers every writer of a durable score. Four source files, one line in each of the two that make a copy; the copy's JSON format, its loader and warm boot stay as they are. Reversible: the old code ignores the new tables. Tests: one real crash and boot, one real stop.
2. The dream saves at once, and the trust network keeps a second set of "last committed" scores for the copy. Every durable writer has to maintain that set, and an ordinary outcome between two saves would never reach the copy unless the flush saved as well. Then the dream's own save adds nothing but a window in which a crash keeps the mark and can lose the credit.
3. The copy holds scores and marks as a pair, and warm boot restores the pair. It changes the JSON format, which `warm_boot.py` and `tiered_knowledge.py` read and git keeps; the file would grow with every counted episode and be written again each minute. The crew-session half (F3) would still be open.
4. `trust.db` wins at a boot. It changes which store wins on every ship; on a ship from before this change the copy is the newer one after a crash. The crew-session half would still be open.
5. The dream writes outcome and marks in a transaction before anything reads them. `record_outcome` is synchronous with many callers; this needs a second, asynchronous path that refuses all other outcomes meanwhile.

What follows from the choice:

| Moment of the crash | What the next boot finds | The credit |
|---|---|---|
| After the dream, before the next save | neither the credit nor the marks | the next dream gives it, once |
| After the save, before the copy is written | the marks and the saved scores; an older copy then overwrites the score of each agent it holds | may be lost: it is lost when an older copy overwrites that agent's score, and kept when there is no copy (a new ship) or the copy holds no entry for that agent. The copy follows the save at once; if writing the copy fails, the window lasts until one succeeds |
| After a crew-session outcome or a merge, before the next copy | the same | the same. It holds for that outcome itself too, as on the base; a merge that the older copy undoes is done again at the start |
| After the copy | both | kept, and not given again |

A credit can be lost in a short window, and only when an older copy overwrites that agent's score at the next start. In no case does dream consolidation count the same episodes for the same agent twice. "At most once" is what the issue asks for. The rule is about what a dream counts, not about every way a score can move: one merge over an older copy can add old evidence again, as it can on the base (2.3, review round 2).

**A save that fails** leaves the copy as it was, with a WARNING; the scores and the marks stay in memory, and the next flush tries again. On the base the copy would have been made anyway. The trade: while `trust.db` cannot be written, the copy does not advance either, and a crash then loses what came since. A copy that runs ahead of the marks is the defect that round 1 found.

**A cancelled save.** The stop cancels the flush, so a save can be cancelled. On the base that leaves the transaction open, and every later save fails, the one at the stop included. The save now ends its transaction on a cancel too, and passes the cancel on. That is a cleanup and not a promise that nothing was written: aiosqlite runs a statement that is already in its queue, so a COMMIT there still takes effect. Both ends are safe: the marks stay pending until the save returns, and `INSERT OR IGNORE` writes them again without harm.

**One moment.** The save takes the scores and the marks together before its first statement. A credit that arrives while it waits goes whole into the next save, and is not in this copy.

**What it costs.** A dream adds no database call. Each save makes N + 4 awaited calls for N score rows (BEGIN, DELETE, N inserts, one `executemany`, COMMIT), and there is now one a minute where there was one a session. The calls run on the connection's own thread, so the event loop is not held; ordinary outcomes do not wait for it; a crew-session outcome waits for the lock, as it does at a save today. The base already writes the whole table as JSON each minute. I judge it unimportant for a table with one row an agent; nobody measured it. The inserts stay single statements because `test_trust_concurrency.py:148-179` counts them.

**Choice 3: what "two episodes" means.** Ranked:

1. **Chosen: the rule above.** The threshold still asks for a track record of two, and a counted episode may be part of it. No dream gives a credit or a penalty that the base would not have given in the same dream, so the change can only take repeats away.
2. The same, with counted episodes that have left the window. It would never leave a new success waiting for an experienced agent. It would also punish each single failure of an agent that once had two, which no dream does today.
3. Two new episodes each time. It loses the third acceptance line.
4. No threshold: every new episode counts. One lucky or unlucky episode would move a score, which the threshold is there to prevent.

**Its limit:** a lone success that is pushed out of the 50 before a second one comes earns nothing, as today.

**Choice 4: a refused write.** The dream hands the uncounted ids to `record_outcome`, which marks them after its refusal check, between the plan of the new score and its publication. Refused: nothing is marked, and the next dream tries again. Rejected: marking in the engine after the call, because a listener that raises there would leave a credited episode unmarked. A penalty that the hard floor absorbs was taken, not refused, so it is counted; the same holds for an outcome for a core-tier agent, whose score never moves.

**Choice 5: the first dream after this is installed** (changed after round 1). Ranked:

1. **Chosen: the first start with this rule writes its own time, once, on every ship.** An older episode earns nothing new and still counts as track record. No existing score moves, whenever the first dream runs.
2. The same, but the time is 0 when no scores are found, decided after warm boot. Round 1's candidate decided it at the load of `trust.db`, before warm boot had brought the scores back, and so took an old ship for a new one. Deciding later needs a new call from warm boot into the trust network, and it buys nothing: a new ship has no episode from before its first start.
3. Mark the whole window at the first dream. It would also mark what was done between the start and that dream, and lose it.
4. Accept one more credit. At most 0.1 for each agent, but certainly a repeat: every clean stop consolidates (`shutdown.py:1408`).

| Ship at its first start with this rule | Start time | Its old episodes |
|---|---|---|
| Scores in `trust.db` | now | earn nothing new |
| No scores in `trust.db`, scores in the Knowledge Store's copy (unclean stops) | now | earn nothing new |
| New ship, or one after a reset | now | a new ship has none |

**Choice 6: no setting.** It repairs how a score accrues. A switch could only bring the repeats back. No generated configuration document changes: not the config reference, the facade baseline or the profiles.

**What the Captain would notice.** Trust scores stop rising while the ship is idle, and the dream report shows 0 trust adjustments for a dream that found nothing new. Scores that exist stay as they are.

### 2.3 Out of scope, recorded

- **Correcting existing scores** is the Captain's decision (#2345). Nothing here does it.
- **#2342 (group replies).** It decides which episodes enter `_consolidate_trust`. A filter there works as it does now; an episode it leaves out is not marked.
- **#2344 (history).** `record_outcome` now gets the ids it counted, and the save is one transaction of one moment, which is where that issue wants its rows. It touches this schema next, and is the better time to declare `trust.db` in the store registry (the checker asks for that when a table is added); here the reviewed baseline row gets the two names.
- **#2345 (recalibration)** scales alpha and beta. The marks hold no score, so they stay valid.
- **Skill exercises repeat too.** `_reinforce_skills_for_episodes` (`dreaming.py:543`, `:2709-2761`) reads the same window at every dream and would record an exercise each time. It is the same class on another record, but latent: it returns at once unless the engine has a skill service and a non-empty intent map (`dreaming.py:2723-2726`), the only production construction of the engine passes neither (`startup/dreaming.py`), and `config/system.yaml:16` holds `intent_skill_map: {}`. It is recorded on #2333 and not repaired here.
- **"Unusual trust adjustments"** (`emergent_detector.py:1094-1107`). With idle dreams at 0 the average falls, so a dream with 10 or more real adjustments can be reported more easily. The floor of 10 (`config/system.yaml:988`) stays.
- **A ship without a Knowledge Store** has no flush, so `trust.db` is saved at the stop, and before a crew-session outcome or a merge when marks are pending. A crash loses the credits since the last save together with their marks. A saved credit is kept, because no copy overwrites it.

#### Review round 2: a merge over an older copy (one line for #2333)

**Decision: recorded, not repaired here.** The finding (R2-1) is P2, only injected state reaches it, and the addition is the same on the base, so the convergence rule records it. Its repair belongs in warm boot, which this change leaves as it is.

**The qualification.** An older copy that holds an identity-keyed source record, and not the slot record it was merged into, brings the source back beside the merged score. The next start merges it again and adds its evidence above the prior a second time. No dream does this and no episode is counted again: the marks stay as they are. A copy that holds both records is harmless, because the slot's score goes back too and the merge gives the same values (`tests/test_bf907_trust_identity.py:1217-1278`). For that reason the repair must not drop every source that the ledger lists: in the harmless case that would lose the evidence, and that test would fail.

The line for #2333:

> - [ ] **R2-1, P2, injected-only (no ordinary sequence found), older than BF-1179 and not a regression, by reading only: an older trust copy can make a start add a merged record's evidence a second time.** Warm boot puts the Knowledge Store's copy over the scores agent by agent (`warm_boot.py:91-100`), so a copy from before an identity merge brings the merged source record back. The start then merges it again (`startup/trust_identity.py:51-67`), and `merge_identity_records` (`consensus/trust.py:1240-1342`) adds the source's evidence above the prior (`:1272-1287`) without asking whether that source was merged before. It writes the `trust_key_merges` ledger (`:1314-1326`), and nothing in `src/` or `scripts/` reads it. The defect needs a copy that holds the source and not its target: with the source at alpha 2.1 and the merged target at 2.1, the next start makes 2.2. When the copy holds both, the target goes back too and the merge gives the same values, which `tests/test_bf907_trust_identity.py:1217-1278` holds. Line numbers of commit `55aac7794`. Found in review round 2 of BF-1179. Smallest repair: warm boot leaves out an entry of the copy whose key the ledger lists as a merged source when the copy has no entry for that merge's target, with a case that restores such a stale copy. Do not drop every source in the ledger: when the copy holds both, that would lose the evidence.

### 2.4 Consumers and tests

**The shared contract that changes.** The Knowledge Store's trust copy used to be the live scores and is now the scores of the last save. Its format and its two writers' schedule stay.

| Consumer | Effect |
|---|---|
| Writers of the copy: `dream_adapter.py:327`, `startup/shutdown.py:2325` | both call `save_and_copy` (Q-3, Q-4) |
| `warm_boot.py:91-100` | unchanged; it replaces only the scores of the agents the copy holds, and what it restores has its marks in `trust.db` |
| `cognitive/tiered_knowledge.py:78`, `:239` | unchanged; the same moment as before, to within one save |
| `raw_scores()`: `emergent_detector.py:732`, `:1151`, `routers/counselor.py:603`, `startup/trust_identity.py:54`, `:127` | unchanged; the live scores |
| `record_outcome_once`: `cognitive/crew_trust.py:545` | the same results. When marks are pending it saves first; if that save fails, the effect stays in its outbox and is tried again, as after any storage failure (`:570-579`) |
| `merge_identity_records`: `startup/trust_identity.py:67` | the same results, over an older copy too (2.3, review round 2), and the counted episodes go with the score |
| `trust.db` readers outside `trust.py` | none in `src` or `scripts`, but the reset, which deletes the file |

**Two existing tests change by one line each.** Neither changes what it asserts.

- `test_bf907_trust_identity.py:903` dates its two episodes to 1970, on a `trust.db` that starts now. An episode from before the start earns nothing new, so they get a time after it. The test is about which record a sovereign id moves (Q-6).
- `test_issue1419_failed_start_rollback.py:550` gives its trust double the method that the stop calls: `save_and_copy` in place of `raw_scores` (Q-7).

No other test has to change. Read for this: `test_dreaming.py:189-251` and `:940-961`, `test_ad959_shutdown_light_consolidation.py` (its episodes have no `timestamp`; a network without a store has the start time 0 and never reads it), `test_trust_concurrency.py`, `test_ad1130_outcome_only_room_trust.py` (no marks are pending in it, so nothing is saved first), `test_ad1156_plan_mode_learning.py:799-811`, `:878-904` (the list of functions that read `_outcome_evidence`: unchanged). No test calls `periodic_flush`. A `MagicMock` trust network answers with an object that is true, so those engines go on crediting.

**The credit census** (`tests/test_ad1428_s2_credit_census.py:73-75`): the row stays, two calls, and its reason is still true. Nothing changes there.

### 2.5 Review round 1 (candidate tree `05a03eb3454a79cd26e51f24182d5f2fdcf224ed`)

| # | Holds? | Evidence | Decision |
|---|---|---|---|
| F1 | yes | the load is at `infrastructure.py:120`, the copy comes back later (`cognitive_services.py:619`, `warm_boot.py:91-100`) | choice 5: the time is always now |
| F2 | yes, and also at the stop | `dream_adapter.py:327-329`; `shutdown.py:2325-2327` copies before `:2355` saves, so a stop that is killed in between is the same case | choice 2: save, then copy what was saved |
| F3 | yes, both branches | `trust.py:754-765` writes the live score; `:736-737` replaces memory from the file | choice 2: pending marks are saved first |
| F4 | yes | by reading round 1's test file | every patch is undone by a context manager, and the owned task is awaited in `finally` |
| F5 | yes for round 1; the first half ends by design | `dreaming.py:372-400` says "in-memory" and "well under a second"; a queued statement runs after a cancel (`aiosqlite/core.py:57-66`, `:156-160`) | the shutdown consolidation is memory only again, so its description is true and stays; the wording on a cancel is corrected here |
| F6 | yes; no ordinary sequence found | `trust.py:1298-1339` moves scores only | repaired in the same pass: the rule of choice 2 needs the merge to save first anyway, and the pairs then take one statement and one set update |

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, Q-1 to Q-7 and T-1, subject `BF-1179: each episode counts toward dream trust consolidation at most once (#2341)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2341.`

Q-5 is the row that `scripts/check_store_registry.py --update-baseline` would write; `--check` must pass on it.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test, other than the two of Q-6 and Q-7, that needs a change to pass; a fifth file under `src/`; an import cycle.

### Q-1: `src/probos/consensus/trust.py` (fourteen blocks, base `:10`, `:18`, `:62`, `:268`, `:329`, `:380-388`, `:398-400`, `:407-409`, `:707-709`, `:1212-1234`, `:1236-1238`, `:1301-1303`, `:1315`, `:1331-1332`)

SEARCH:
```python
from collections import deque
```
REPLACE:
```python
from collections import deque
from collections.abc import Awaitable, Sequence
```

SEARCH:
```python
from probos.types import AgentID
```
REPLACE:
```python
from probos.types import AgentID, Episode
```

SEARCH:
```sql
-- BF-907: one row per record merged from a sovereign-identity key into its slot record.
```
REPLACE:
```sql
-- BF-1179: the episodes that dream consolidation has counted toward the score of an agent, written in the same
-- transaction as the scores. No row is removed: an old episode can come back among the recent ones.
CREATE TABLE IF NOT EXISTS trust_counted_episodes (
    agent_id   TEXT NOT NULL,
    episode_id TEXT NOT NULL,
    counted_at TEXT NOT NULL,
    PRIMARY KEY (agent_id, episode_id)
);

-- BF-1179: one row, written once: the time of the first start with this rule. An episode older than that was left to
-- the rule before BF-1179 and earns nothing new.
CREATE TABLE IF NOT EXISTS trust_counting_start (
    id    INTEGER PRIMARY KEY CHECK (id = 1),
    since REAL NOT NULL
);

-- BF-907: one row per record merged from a sovereign-identity key into its slot record.
```

SEARCH:
```python
        self._outcome_reconciliation: _OutcomeReconciliation | None = None
```
REPLACE:
```python
        self._outcome_reconciliation: _OutcomeReconciliation | None = None
        # BF-1179 (#2341): the (agent, episode) pairs that dream consolidation has counted, those of them that are not
        # in trust.db yet, and the time of trust_counting_start (0.0 without a store: every episode can count).
        self._counted_episodes: set[tuple[AgentID, str]] = set()
        self._unsaved_counts: list[tuple[AgentID, str]] = []
        self._counting_since: float = 0.0
```

SEARCH:
```python
            await self._load_from_db()
```
REPLACE:
```python
            await self._load_from_db()
            await self._load_counted_episodes()
```

SEARCH:
```python
        source: str = "verification",
    ) -> float:
        """Record an observation and return the updated trust score.

        A successful outcome increases alpha. A failure increases beta.
        The weight parameter scales the update (partial trust/distrust).
        AD-558: Applies progressive dampening, hard floor, and cascade dampening.
        """
```
REPLACE:
```python
        source: str = "verification",
        counted_episodes: Sequence[str] = (),
    ) -> float:
        """Record an observation and return the updated trust score.

        A successful outcome increases alpha. A failure increases beta.
        The weight parameter scales the update (partial trust/distrust).
        AD-558: Applies progressive dampening, hard floor, and cascade dampening.
        BF-1179: ``counted_episodes`` are the episodes this outcome stands for. They are marked with the write, so
        ``uncounted_episodes`` leaves them out from then on; a refused write marks none.
        """
```

SEARCH:
```python
        return self._record_outcome_now(outcome)

    def _require_sync_mutation_available(self) -> None:
```
REPLACE:
```python
        return self._record_outcome_now(outcome, counted_episodes)

    def uncounted_episodes(self, agent_id: AgentID, episodes: Sequence[Episode]) -> tuple[str, ...]:
        """BF-1179 (#2341): the ids of those ``episodes`` that can still count toward this agent's trust.

        Left out: an episode that an earlier ``record_outcome`` counted for the agent, before a restart too, and one
        that is older than the first start of this store with this rule.
        """
        slot = self._canonical_key(agent_id)
        return tuple(
            episode.id
            for episode in episodes
            if (slot, episode.id) not in self._counted_episodes
            and not (self._counting_since and episode.timestamp < self._counting_since)
        )

    def _require_sync_mutation_available(self) -> None:
```

SEARCH:
```python
    def _record_outcome_now(self, outcome: _TrustOutcomeInput) -> float:
        plan = self._plan_outcome(outcome)
        self._publish_outcome_plan(plan)
```
REPLACE:
```python
    def _record_outcome_now(self, outcome: _TrustOutcomeInput, counted_episodes: Sequence[str]) -> float:
        plan = self._plan_outcome(outcome)
        # BF-1179: before the publication, which calls a listener: if that raises, the score has moved all the same.
        for episode_id in counted_episodes:
            pair = (plan.agent_id, episode_id)
            if pair not in self._counted_episodes:
                self._counted_episodes.add(pair)
                self._unsaved_counts.append(pair)
        self._publish_outcome_plan(plan)
```

SEARCH:
```python
                    return await self._reconcile_reserved_outcome(reservation)
                return await self._record_outcome_once_locked(
```
REPLACE:
```python
                    return await self._reconcile_reserved_outcome(reservation)
                if self._unsaved_counts:
                    await self._save_locked(self._db)  # BF-1179: below, the file and memory get each other's score
                return await self._record_outcome_once_locked(
```

SEARCH:
```python
    async def _save_to_db(self) -> None:
        if self._outcome_reconciliation is not None:
            raise RuntimeError("trust_outcome_reconciliation_required")
        if not self._db:
            return
        now = datetime.now(timezone.utc).isoformat()
        async with self._lock:
            if self._outcome_reconciliation is not None:
                raise RuntimeError("trust_outcome_reconciliation_required")
            await self._db.execute("BEGIN IMMEDIATE")
            try:
                await self._db.execute("DELETE FROM trust_scores")
                for record in self._records.values():
                    await self._db.execute(
                        "INSERT INTO trust_scores (agent_id, alpha, beta, updated) "
                        "VALUES (?, ?, ?, ?)",
                        (record.agent_id, record.alpha, record.beta, now),
                    )
                await self._db.commit()
            except Exception:
                await self._db.execute("ROLLBACK")
                raise
        logger.debug("Saved %d trust records to disk", len(self._records))
```
REPLACE:
```python
    async def _load_counted_episodes(self) -> None:
        """BF-1179 (#2341): read what was counted, and write the start time on the first start with this rule.

        The time is now on every ship, with scores in this file or without: a ship whose stops were unclean has them
        in the Knowledge Store only, and warm boot brings them back after this. A new ship has no older episode.
        """
        if not self._db:
            return
        await self._db.execute(
            "INSERT OR IGNORE INTO trust_counting_start (id, since) VALUES (1, ?)",
            (time.time(),),
        )
        await self._db.commit()
        async with self._db.execute("SELECT since FROM trust_counting_start") as cursor:
            async for row in cursor:
                self._counting_since = float(row[0])
        async with self._db.execute("SELECT agent_id, episode_id FROM trust_counted_episodes") as cursor:
            async for row in cursor:
                self._counted_episodes.add((row[0], row[1]))

    async def _save_to_db(self) -> dict[AgentID, dict[str, float]]:
        """Save, and return the raw scores that were saved (without a store: the current ones)."""
        if self._outcome_reconciliation is not None:
            raise RuntimeError("trust_outcome_reconciliation_required")
        if not self._db:
            return self.raw_scores()
        async with self._lock:
            if self._outcome_reconciliation is not None:
                raise RuntimeError("trust_outcome_reconciliation_required")
            return await self._save_locked(self._db)

    async def _save_locked(self, database: DatabaseConnection) -> dict[AgentID, dict[str, float]]:
        """BF-1179 (#2341): write the scores and the counted episodes in one transaction. The caller holds the lock.

        Every other writer of a durable score calls this first when counted episodes are pending: a score holds the
        credits of its counted episodes, so it must not reach the disk before them.
        """
        now = datetime.now(timezone.utc).isoformat()
        # BF-1179: the scores and the counted episodes of one moment. An outcome that is recorded while the
        # statements below wait goes into the next save, whole.
        scores = self.raw_scores()
        counted = [(agent_id, episode_id, now) for agent_id, episode_id in self._unsaved_counts]
        try:
            await database.execute("BEGIN IMMEDIATE")
            await database.execute("DELETE FROM trust_scores")
            for agent_id, raw in scores.items():
                await database.execute(
                    "INSERT INTO trust_scores (agent_id, alpha, beta, updated) "
                    "VALUES (?, ?, ?, ?)",
                    (agent_id, raw["alpha"], raw["beta"], now),
                )
            await database.executemany(
                "INSERT OR IGNORE INTO trust_counted_episodes (agent_id, episode_id, counted_at) "
                "VALUES (?, ?, ?)",
                counted,
            )
            await database.commit()
        except BaseException:  # BF-1179: a stop can cancel this save, and an open transaction refuses the next one
            try:
                await database.execute("ROLLBACK")
            except Exception:
                logger.debug("BF-1179: no trust save transaction was open to roll back", exc_info=True)
            raise
        del self._unsaved_counts[:len(counted)]
        logger.debug("Saved %d trust records to disk", len(scores))
        return scores
```

SEARCH:
```python
        """Manually trigger a save to disk."""
        await self._save_to_db()
```
REPLACE:
```python
        """Manually trigger a save to disk."""
        await self._save_to_db()

    async def save_and_copy(
        self, store_copy: Callable[[dict[AgentID, dict[str, float]]], Awaitable[None]],
    ) -> None:
        """BF-1179 (#2341): save to trust.db, then hand ``store_copy`` the scores of that save.

        A boot puts the Knowledge Store's copy over the scores of trust.db. A copy that is ahead of trust.db could
        hold a credit whose counted episodes were never saved, and the next dream would give it again. So a save that
        fails makes no copy.
        """
        try:
            scores = await self._save_to_db()
        except Exception:
            logger.warning(
                "BF-1179: trust.db was not saved, so the Knowledge Store keeps the scores of an earlier save; the "
                "current ones stay in memory, and the next save tries again",
                exc_info=True,
            )
            return  # what the Knowledge Store holds belongs to a save that succeeded
        await store_copy(scores)
```

SEARCH:
```python
                await self._db.execute("BEGIN IMMEDIATE")
                try:
                    await self._db.executemany(
```
REPLACE:
```python
                if self._unsaved_counts:
                    await self._save_locked(self._db)  # BF-1179: the merge copies the counted episodes of the file
                await self._db.execute("BEGIN IMMEDIATE")
                try:
                    await self._db.executemany(
```

SEARCH:
```python
                        await self._db.execute("DELETE FROM trust_scores WHERE agent_id = ?", (merge.source_key,))
```
REPLACE:
```python
                        await self._db.execute("DELETE FROM trust_scores WHERE agent_id = ?", (merge.source_key,))
                        await self._db.execute(  # BF-1179: what is counted goes where the score goes
                            "INSERT OR IGNORE INTO trust_counted_episodes (agent_id, episode_id, counted_at) "
                            "SELECT ?, episode_id, counted_at FROM trust_counted_episodes WHERE agent_id = ?",
                            (merge.target_key, merge.source_key),
                        )
```

SEARCH:
```python
                for merge in merges:
                    self._records.pop(merge.source_key, None)
```
REPLACE:
```python
                for merge in merges:
                    self._records.pop(merge.source_key, None)
                    self._counted_episodes |= {
                        (merge.target_key, episode_id)
                        for agent_id, episode_id in self._counted_episodes
                        if agent_id == merge.source_key
                    }
```

### Q-2: `src/probos/cognitive/dreaming.py` (four blocks, base `:2763-2771`, `:2777-2781`, `:2786-2794`, `:2807-2815`)

SEARCH:
```python
        Agents with many successes get a trust boost (alpha increment).
        Agents with many failures get a trust penalty (beta increment).
        """
        # Count successes and failures per agent across episodes
        agent_successes: Counter[str] = Counter()
        agent_failures: Counter[str] = Counter()
```
REPLACE:
```python
        Agents with many successes get a trust boost (alpha increment).
        Agents with many failures get a trust penalty (beta increment).

        BF-1179 (#2341): each episode counts at most once for each agent. An agent needs two episodes with the same
        outcome here, and at least one of them not counted yet; counted ones are part of the track record. A single
        new episode waits, uncounted, for a second. If the trust network refuses the write, nothing is counted.
        This changes memory only: the trust network saves the scores and the counted episodes together.
        """
        # The successful and the failed episodes of each agent
        agent_successes: dict[str, list[Episode]] = {}
        agent_failures: dict[str, list[Episode]] = {}
```

SEARCH:
```python
            for agent_id in episode.agent_ids:
                if all_success:
                    agent_successes[agent_id] += 1
                if all_failed:
                    agent_failures[agent_id] += 1
```
REPLACE:
```python
            # BF-1179: an episode names an agent once for each step it carried out, and is still one episode.
            for agent_id in dict.fromkeys(episode.agent_ids):
                if all_success:
                    agent_successes.setdefault(agent_id, []).append(episode)
                if all_failed:
                    agent_failures.setdefault(agent_id, []).append(episode)
```

SEARCH:
```python
        for agent_id, count in agent_successes.items():
            if count > 1:
                try:
                    self.trust_network.record_outcome(
                        agent_id,
                        success=True,
                        weight=self.config.trust_boost,
                        source="dream_consolidation",
                    )
```
REPLACE:
```python
        for agent_id, seen in agent_successes.items():
            uncounted = self.trust_network.uncounted_episodes(agent_id, seen)
            if len(seen) > 1 and uncounted:
                try:
                    self.trust_network.record_outcome(
                        agent_id,
                        success=True,
                        weight=self.config.trust_boost,
                        source="dream_consolidation",
                        counted_episodes=uncounted,
                    )
```

SEARCH:
```python
        for agent_id, count in agent_failures.items():
            if count > 1:
                try:
                    self.trust_network.record_outcome(
                        agent_id,
                        success=False,
                        weight=self.config.trust_penalty,
                        source="dream_consolidation",
                    )
```
REPLACE:
```python
        for agent_id, failed in agent_failures.items():
            uncounted_failures = self.trust_network.uncounted_episodes(agent_id, failed)
            if len(failed) > 1 and uncounted_failures:
                try:
                    self.trust_network.record_outcome(
                        agent_id,
                        success=False,
                        weight=self.config.trust_penalty,
                        source="dream_consolidation",
                        counted_episodes=uncounted_failures,
                    )
```

### Q-3: `src/probos/dream_adapter.py` (one block, base `:327-329`)

SEARCH:
```python
            await self._knowledge_store.store_trust_snapshot(
                self._trust_network.raw_scores()
            )
```
REPLACE:
```python
            await self._trust_network.save_and_copy(self._knowledge_store.store_trust_snapshot)
```

### Q-4: `src/probos/startup/shutdown.py` (one block, base `:2325-2327`)

SEARCH:
```python
            await runtime._knowledge_store.store_trust_snapshot(
                runtime.trust_network.raw_scores()
            )
```
REPLACE:
```python
            await runtime.trust_network.save_and_copy(runtime._knowledge_store.store_trust_snapshot)
```

### Q-5: `docs/development/store-baseline.yaml` (one block, base `:76`)

SEARCH:
```yaml
  - trust_key_merges
```
REPLACE:
```yaml
  - trust_counted_episodes
  - trust_counting_start
  - trust_key_merges
```

### Q-6: `tests/test_bf907_trust_identity.py` (one block, base `:903`)

SEARCH:
```python
            user_input=f"bf907 task {n}", timestamp=float(n), agent_ids=[cert.agent_uuid],
```
REPLACE:
```python
            # BF-1179: after the start of this trust.db; an episode from before it earns nothing new
            user_input=f"bf907 task {n}", timestamp=4_000_000_000.0 + n, agent_ids=[cert.agent_uuid],
```

### Q-7: `tests/test_issue1419_failed_start_rollback.py` (one block, base `:550`)

SEARCH:
```python
    runtime.trust_network.raw_scores = lambda: {}
```
REPLACE:
```python
    runtime.trust_network.save_and_copy = lambda store_copy: store_copy({})  # BF-1179: what the stop calls
```

### T-1: new file `tests/test_bf1179_each_episode_counts_toward_trust_once.py`

```python
"""BF-1179 (#2341): an episode counts toward dream trust consolidation at most once, for each agent.

A real DreamingEngine, TrustNetwork and HebbianRouter over MockEpisodicMemory; the flush, the warm boot and the stop are
the real ones too. Nothing sleeps and nothing polls. The dreams of one test follow each other at once, so AD-558 dampens
a second outcome in the same direction to 0.75 of its weight.
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import pytest

import probos.consensus.trust as trust_module
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.config import DreamingConfig, MemoryConfig, SystemConfig
from probos.consensus.crew_trust_effect import CrewTrustEffect
from probos.consensus.trust import TrustNetwork
from probos.dream_adapter import DreamAdapter
from probos.mesh.routing import HebbianRouter
from probos.startup import shutdown as shutdown_module
from probos.types import Episode
from probos.warm_boot import WarmBootService
from tests.fixtures.runtime_lifecycle import BareRuntime

AGENT = "agent-a"
OTHER = "agent-b"
BOTH_COUNTED = {(AGENT, "ep-1"), (AGENT, "ep-2")}
EARLIER = 1_000.0  # an episode from before any start in these tests
LATER = 4_000_000_000.0  # and one from after it


def _episode(number: int, *agents: str, success: bool = True, at: float = LATER, **changes: Any) -> Episode:
    fields: dict[str, Any] = {
        "id": f"ep-{number}",
        "timestamp": at,
        "user_input": f"task {number}",
        "outcomes": [{"intent": "read_file", "success": success}],
        "agent_ids": list(agents or (AGENT,)),
    }
    return Episode(**{**fields, **changes})


async def _memory(*episodes: Episode) -> MockEpisodicMemory:
    memory = MockEpisodicMemory(relevance_threshold=0.3)
    for episode in episodes:
        await memory.store(episode)
    return memory


def _engine(network: TrustNetwork, memory: MockEpisodicMemory) -> DreamingEngine:
    return DreamingEngine(HebbianRouter(), network, memory, DreamingConfig())


async def _dreams(engine: DreamingEngine, times: int = 1, path: str = "dream_cycle") -> list[int]:
    """The trust adjustments that each of ``times`` dreams reports."""
    return [(await getattr(engine, path)()).trust_adjustments for _ in range(times)]


def _credit(network: TrustNetwork) -> int:
    """The one step of a dream that credits: ``AGENT`` for the episodes 1 and 2. Nothing is saved by it."""
    engine = _engine(network, MockEpisodicMemory(relevance_threshold=0.3))
    return engine._consolidate_trust([_episode(1), _episode(2)])


def _pair(network: TrustNetwork, agent: str = AGENT) -> tuple[float, float]:
    record = network.get_record(agent)
    return (2.0, 2.0) if record is None else (record.alpha, record.beta)


def _near(alpha: float, beta: float) -> Any:
    return pytest.approx((alpha, beta))


async def _started(tmp_path: Path) -> TrustNetwork:
    network = TrustNetwork(db_path=str(tmp_path / "trust.db"))
    await network.start()
    return network


async def _stored(tmp_path: Path) -> tuple[dict[str, tuple[float, float]], set[tuple[str, str]]]:
    """The scores and the counted episodes as trust.db holds them, read through a connection of its own."""
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as reader:
        scores = await reader.execute_fetchall("SELECT agent_id, alpha, beta FROM trust_scores")
        counted = await reader.execute_fetchall("SELECT agent_id, episode_id FROM trust_counted_episodes")
    return {row[0]: (row[1], row[2]) for row in scores}, {(row[0], row[1]) for row in counted}


class _KnowledgeCopy:
    """What a flush, a warm boot and a stop use of the Knowledge Store: the trust copy (the real one commits to git)."""

    def __init__(self, scores: dict[str, dict[str, float]] | None = None) -> None:
        self.scores = scores

    async def store_trust_snapshot(self, raw_scores: dict[str, dict[str, float]]) -> None:
        self.scores = {agent: dict(raw) for agent, raw in raw_scores.items()}

    async def load_trust_snapshot(self) -> dict[str, dict[str, float]] | None:
        return self.scores

    async def _nothing(self, *_args: Any, **_kwargs: Any) -> None:
        return None

    store_manifest = store_routing_weights = store_workflows = flush = _nothing
    load_routing_weights = load_agents = load_skills = load_workflows = load_qa_reports = _nothing

    def pairs(self) -> dict[str, tuple[float, float]]:
        return {agent: (raw["alpha"], raw["beta"]) for agent, raw in (self.scores or {}).items()}


async def _flush(network: TrustNetwork, knowledge: _KnowledgeCopy) -> None:
    """One round of the ship's flush, which runs every 60 s."""
    absent: Any = None
    adapter = DreamAdapter(
        dream_scheduler=None, emergent_detector=None, episodic_memory=None, knowledge_store=knowledge,  # type: ignore[arg-type]
        hebbian_router=HebbianRouter(), trust_network=network, event_emitter=absent, self_mod_pipeline=None,
        bridge_alerts=None, ward_room=None, registry=absent, event_log=None, config=absent, pools={},
    )
    await adapter.periodic_flush()


async def _warm_boot(network: TrustNetwork, knowledge: _KnowledgeCopy) -> None:
    """A boot puts the copy, if there is one, over what trust.db held."""
    await WarmBootService(
        knowledge_store=knowledge, trust_network=network, hebbian_router=HebbianRouter(), episodic_memory=None,
        workflow_cache=None, config=SystemConfig(), register_designed_agent_fn=None, create_designed_pool_fn=None,
        add_skill_to_agents_fn=None, qa_reports={}, pools={},
    ).restore()


@pytest.mark.parametrize(
    ("path", "success", "alpha", "beta"),
    [
        pytest.param("dream_cycle", True, 2.1, 2.0, id="dream_success"),
        pytest.param("dream_cycle", False, 2.0, 2.1, id="dream_failure"),
        pytest.param("consolidate_for_shutdown", True, 2.1, 2.0, id="shutdown_success"),
        pytest.param("consolidate_for_shutdown", False, 2.0, 2.1, id="shutdown_failure"),
    ],
)
async def test_six_dreams_over_the_same_two_episodes_count_them_once(
    path: str, success: bool, alpha: float, beta: float,
) -> None:
    network = TrustNetwork()
    engine = _engine(network, await _memory(_episode(1, success=success), _episode(2, success=success)))

    assert await _dreams(engine, 6, path) == [1, 0, 0, 0, 0, 0]
    assert _pair(network) == _near(alpha, beta)


@pytest.mark.parametrize("ending", ["stopped", "crashed_after_the_copy"])
async def test_a_restart_between_dreams_counts_nothing_again(tmp_path: Path, ending: str) -> None:
    """The crash: the first network never gets to its stop before the second one reads, and warm boot takes the copy."""
    knowledge = _KnowledgeCopy()
    first = await _started(tmp_path)
    second: TrustNetwork | None = None
    try:
        assert _credit(first) == 1  # premise
        if ending == "stopped":
            await first.stop()
        else:
            await _flush(first, knowledge)

        second = await _started(tmp_path)
        await _warm_boot(second, knowledge)

        assert await _dreams(_engine(second, await _memory(_episode(1), _episode(2)))) == [0]
        assert _pair(second) == _near(2.1, 2.0)
    finally:
        if second is not None:
            await second.stop()
        await first.stop()


@pytest.mark.parametrize("path", ["dream_cycle", "consolidate_for_shutdown"])
async def test_a_crash_before_any_save_loses_the_credit_with_its_episodes(tmp_path: Path, path: str) -> None:
    """Nothing of the first dream reached the disk, so the dream after the crash gives the credit: once in all."""
    memory = await _memory(_episode(1), _episode(2))
    first = await _started(tmp_path)
    second: TrustNetwork | None = None
    try:
        assert await _dreams(_engine(first, memory), path=path) == [1]  # premise

        second = await _started(tmp_path)

        assert await _dreams(_engine(second, memory)) == [1]
        assert _pair(second) == _near(2.1, 2.0)
    finally:
        if second is not None:
            await second.stop()
        await first.stop()


@pytest.mark.parametrize(
    ("success", "alpha", "beta"),
    [pytest.param(True, 2.175, 2.0, id="success"), pytest.param(False, 2.0, 2.175, id="failure")],
)
async def test_a_new_outcome_after_a_counted_one_is_counted_once(success: bool, alpha: float, beta: float) -> None:
    network = TrustNetwork()
    memory = await _memory(_episode(1, success=success), _episode(2, success=success))
    engine = _engine(network, memory)
    assert await _dreams(engine) == [1]  # premise

    await memory.store(_episode(3, success=success))

    assert await _dreams(engine, 3) == [1, 0, 0]
    assert _pair(network) == _near(alpha, beta)


async def test_a_success_that_came_alone_waits_for_the_next_one() -> None:
    network = TrustNetwork()
    memory = await _memory(_episode(1))
    engine = _engine(network, memory)
    alone = await _dreams(engine)

    await memory.store(_episode(2))

    assert alone + await _dreams(engine, 2) == [0, 1, 0]
    assert _pair(network) == _near(2.1, 2.0)


async def test_an_episode_counted_for_one_agent_still_waits_for_another() -> None:
    network = TrustNetwork()
    memory = await _memory(_episode(1, AGENT, OTHER), _episode(2, AGENT))
    engine = _engine(network, memory)
    assert await _dreams(engine) == [1]
    assert _pair(network, OTHER) == (2.0, 2.0)

    await memory.store(_episode(3, OTHER))

    assert await _dreams(engine) == [1]
    assert (_pair(network), _pair(network, OTHER)) == (_near(2.1, 2.0), _near(2.1, 2.0))


async def test_successes_and_failures_are_counted_side_by_side() -> None:
    """The fifth episode holds a success and a failure: neither side takes it, as before."""
    network = TrustNetwork()
    both = [{"intent": "read_file", "success": True}, {"intent": "write_file", "success": False}]
    engine = _engine(network, await _memory(
        _episode(1), _episode(2), _episode(3, success=False), _episode(4, success=False), _episode(5, outcomes=both),
    ))

    assert await _dreams(engine, 2) == [2, 0]
    assert _pair(network) == _near(2.1, 2.1)


@pytest.mark.parametrize(
    ("success", "alpha", "beta"),
    [pytest.param(True, 2.1, 2.0, id="success"), pytest.param(False, 2.0, 2.1, id="failure")],
)
async def test_a_refused_write_leaves_the_episodes_uncounted(success: bool, alpha: float, beta: float) -> None:
    network = TrustNetwork()
    engine = _engine(network, await _memory(_episode(1, success=success), _episode(2, success=success)))
    network._outcome_transaction_inflight = True  # as record_outcome_once holds it while its transaction is open
    refused = await _dreams(engine)
    network._outcome_transaction_inflight = False

    assert refused + await _dreams(engine, 2) == [0, 1, 0]
    assert _pair(network) == _near(alpha, beta)


@pytest.mark.parametrize("scores_in", ["file", "copy"])
async def test_the_first_dream_after_the_repair_is_installed_moves_no_score(tmp_path: Path, scores_in: str) -> None:
    """A ship from before BF-1179; a restart comes before the first dream.

    ``file``: its last stop was clean, and trust.db holds the scores. ``copy``: its stops were unclean, trust.db holds
    none, and warm boot brings them back from the Knowledge Store.
    """
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as old:
        await old.execute(
            "CREATE TABLE trust_scores (agent_id TEXT PRIMARY KEY, alpha REAL NOT NULL DEFAULT 2.0, "
            "beta REAL NOT NULL DEFAULT 2.0, updated TEXT NOT NULL)"
        )
        if scores_in == "file":
            await old.execute("INSERT INTO trust_scores VALUES (?, ?, ?, ?)", (AGENT, 176.0, 2.0, "old"))
        await old.commit()
    held = {AGENT: {"alpha": 176.0, "beta": 2.0, "observations": 174.0}}
    knowledge = _KnowledgeCopy(held if scores_in == "copy" else None)
    installed = await _started(tmp_path)
    await _warm_boot(installed, knowledge)
    await installed.stop()
    memory = await _memory(_episode(1, at=EARLIER), _episode(2, at=EARLIER))
    network = await _started(tmp_path)
    try:
        await _warm_boot(network, knowledge)
        engine = _engine(network, memory)

        assert await _dreams(engine) == [0]
        assert _pair(network) == (176.0, 2.0)

        await memory.store(_episode(3))
        assert await _dreams(engine, 2) == [1, 0]
        assert _pair(network) == _near(176.1, 2.0)
    finally:
        await network.stop()


def _set_clock(monkeypatch: pytest.MonkeyPatch, now: float) -> None:
    """The wall time that ``trust.py`` reads. Its monotonic clock stays real, and no other module sees this."""
    monkeypatch.setattr(trust_module, "time", SimpleNamespace(time=lambda: now, monotonic=time.monotonic))


async def test_a_ship_that_starts_with_the_repair_counts_from_its_first_episode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The start time is written once: what was done between the first start and the second one still counts."""
    _set_clock(monkeypatch, 2_000.0)
    first = await _started(tmp_path)
    first.record_outcome(OTHER, True)
    await first.stop()
    _set_clock(monkeypatch, 4_000.0)
    network = await _started(tmp_path)
    try:
        engine = _engine(network, await _memory(_episode(1, at=3_000.0), _episode(2, at=3_000.0)))

        assert await _dreams(engine) == [1]
        assert _pair(network) == _near(2.1, 2.0)
    finally:
        await network.stop()


@pytest.mark.parametrize(
    ("success", "alpha", "beta"),
    [pytest.param(True, 2.1, 2.0, id="success"), pytest.param(False, 2.0, 2.1, id="failure")],
)
async def test_the_first_outcome_is_what_it_was(success: bool, alpha: float, beta: float) -> None:
    """Three new episodes in one dream give one outcome of the configured weight."""
    network = TrustNetwork()
    engine = _engine(network, await _memory(*(_episode(n, success=success) for n in (1, 2, 3))))

    assert await _dreams(engine) == [1]
    assert _pair(network) == _near(alpha, beta)


@pytest.mark.parametrize("success", [pytest.param(True, id="success"), pytest.param(False, id="failure")])
async def test_one_episode_alone_moves_nothing(success: bool) -> None:
    network = TrustNetwork()
    engine = _engine(network, await _memory(_episode(1, success=success)))

    assert await _dreams(engine, 3) == [0, 0, 0]
    assert _pair(network) == (2.0, 2.0)


async def test_an_episode_that_names_an_agent_twice_is_one_episode() -> None:
    network = TrustNetwork()
    engine = _engine(network, await _memory(_episode(1, AGENT, AGENT)))

    assert await _dreams(engine) == [0]
    assert _pair(network) == (2.0, 2.0)


async def test_two_names_of_one_agent_count_an_episode_once() -> None:
    """``cert-a`` is the certificate id of ``AGENT`` (BF-907)."""
    network = TrustNetwork()
    network.set_identity_resolver({"cert-a": AGENT}.get)
    engine = _engine(network, await _memory(_episode(1, "cert-a", AGENT), _episode(2, "cert-a", AGENT)))

    assert await _dreams(engine, 2) == [1, 0]
    assert _pair(network) == _near(2.1, 2.0)


async def test_a_penalty_that_the_floor_absorbs_is_counted() -> None:
    network = TrustNetwork()
    network.create_with_prior(AGENT, 1.0, 30.0)
    engine = _engine(network, await _memory(_episode(1, success=False), _episode(2, success=False)))

    assert await _dreams(engine, 2) == [1, 0]
    assert _pair(network) == (1.0, 30.0)


async def test_a_listener_that_raises_leaves_the_credited_episodes_counted() -> None:
    def refuse(_event_type: str, _payload: Any) -> None:
        raise ValueError("listener")

    network = TrustNetwork()
    network.set_event_callback(refuse)
    with pytest.raises(ValueError, match="listener"):
        _credit(network)
    assert _pair(network) == _near(2.1, 2.0)  # premise: the score moved before the listener raised
    network.set_event_callback(lambda *_: None)

    assert _credit(network) == 0
    assert _pair(network) == _near(2.1, 2.0)


async def test_a_failed_save_makes_no_copy_and_the_next_flush_saves_both(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    async def refuse(_sql: str, _rows: Any) -> None:
        raise sqlite3.OperationalError("disk I/O error (made by the test)")

    knowledge = _KnowledgeCopy()
    network = await _started(tmp_path)
    try:
        assert _credit(network) == 1  # premise
        with monkeypatch.context() as patched, caplog.at_level(logging.WARNING, logger="probos.consensus.trust"):
            patched.setattr(network._db, "executemany", refuse)
            await _flush(network, knowledge)

        assert knowledge.scores is None
        assert any("BF-1179" in record.getMessage() for record in caplog.records)
        assert await _stored(tmp_path) == ({}, set())

        await _flush(network, knowledge)

        assert await _stored(tmp_path) == ({AGENT: _near(2.1, 2.0)}, BOTH_COUNTED)
        assert knowledge.pairs() == {AGENT: _near(2.1, 2.0)}
    finally:
        await network.stop()


async def test_a_cancelled_save_leaves_the_store_usable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    network = await _started(tmp_path)
    try:
        assert _credit(network) == 1  # premise
        original = network._db.execute  # type: ignore[union-attr]
        entered = asyncio.Event()

        async def held(sql: str, parameters: Any = ()) -> Any:
            if sql.startswith("INSERT INTO trust_scores"):
                entered.set()
                await asyncio.Event().wait()
            return await original(sql, parameters)

        with monkeypatch.context() as patched:
            patched.setattr(network._db, "execute", held)
            save = asyncio.create_task(network.save())
            reached = asyncio.create_task(entered.wait())
            try:
                await asyncio.wait({save, reached}, return_when=asyncio.FIRST_COMPLETED)
            finally:
                save.cancel()
                reached.cancel()
                ended = await asyncio.gather(save, reached, return_exceptions=True)
        assert entered.is_set() and isinstance(ended[0], asyncio.CancelledError)  # premise: cancelled in mid-transaction

        await network.save()

        assert await _stored(tmp_path) == ({AGENT: _near(2.1, 2.0)}, BOTH_COUNTED)
    finally:
        await network.stop()


async def test_an_outcome_recorded_during_a_save_goes_whole_into_the_next_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whole: neither its score, nor its episodes, nor its place in the copy comes before the rest of it."""
    knowledge = _KnowledgeCopy()
    network = await _started(tmp_path)
    try:
        network.record_outcome(OTHER, True, weight=0.1)
        given: list[int] = []
        original = network._db.execute  # type: ignore[union-attr]

        async def credited_meanwhile(sql: str, parameters: Any = ()) -> Any:
            if sql.startswith("DELETE FROM trust_scores"):
                given.append(_credit(network))
            return await original(sql, parameters)

        with monkeypatch.context() as patched:
            patched.setattr(network._db, "execute", credited_meanwhile)
            await _flush(network, knowledge)

        assert given == [1]  # the flush saves, and the credit came while it did
        assert await _stored(tmp_path) == ({OTHER: _near(2.1, 2.0)}, set())
        assert knowledge.pairs() == {OTHER: _near(2.1, 2.0)}

        await _flush(network, knowledge)

        both = {OTHER: _near(2.1, 2.0), AGENT: _near(2.1, 2.0)}
        assert await _stored(tmp_path) == (both, BOTH_COUNTED)
        assert knowledge.pairs() == both
    finally:
        await network.stop()


@pytest.mark.parametrize(
    ("earlier_deliveries", "alpha"), [pytest.param(0, 2.85, id="new"), pytest.param(1, 3.075, id="duplicate")],
)
async def test_a_crew_session_outcome_keeps_a_pending_credit_and_its_episodes_together(
    tmp_path: Path, earlier_deliveries: int, alpha: float,
) -> None:
    """A new outcome writes the live score to the file; a duplicate takes the file's score into memory."""
    effect = CrewTrustEffect.create(
        session_id="session-1", session_revision=1, evidence_sha256="a" * 64, agent_id=AGENT, role="child_producer",
        work_item_id="child-1", result_revision=1, success=True, weight=1.0, intent_type="crew_session_child",
        verifier_id="verifier-1",
    )
    first = await _started(tmp_path)
    second: TrustNetwork | None = None
    try:
        for _ in range(earlier_deliveries):
            await first.record_outcome_once(effect)
        assert _credit(first) == 1  # premise

        await first.record_outcome_once(effect)

        assert _pair(first) == _near(alpha, 2.0)
        second = await _started(tmp_path)  # after a crash
        assert await _dreams(_engine(second, await _memory(_episode(1), _episode(2)))) == [0]
        assert _pair(second) == _near(alpha, 2.0)
    finally:
        if second is not None:
            await second.stop()
        await first.stop()


async def test_a_merge_of_two_names_takes_the_counted_episodes_along(tmp_path: Path) -> None:
    """The credit went to ``cert-a`` before anything knew that it is ``AGENT`` (BF-907)."""
    names = {"cert-a": AGENT}
    memory = await _memory(_episode(1, "cert-a"), _episode(2, "cert-a"))
    first = await _started(tmp_path)
    second: TrustNetwork | None = None
    try:
        engine = _engine(first, memory)
        assert await _dreams(engine) == [1]  # premise

        await first.merge_identity_records(names)
        first.set_identity_resolver(names.get)

        assert await _dreams(engine) == [0]
        second = await _started(tmp_path)  # after a crash
        second.set_identity_resolver(names.get)
        assert await _dreams(_engine(second, memory)) == [0]
        assert (_pair(first), _pair(second)) == (_near(2.1, 2.0), _near(2.1, 2.0))
    finally:
        if second is not None:
            await second.stop()
        await first.stop()


async def test_the_stop_copies_scores_whose_episodes_are_already_saved(tmp_path: Path) -> None:
    """A stop can be killed between the copy and the end of the trust network, so trust.db holds both by then."""
    at_the_copy: list[Any] = []

    class _Witness(_KnowledgeCopy):
        async def store_trust_snapshot(self, raw_scores: dict[str, dict[str, float]]) -> None:
            at_the_copy.append(await _stored(tmp_path))
            await super().store_trust_snapshot(raw_scores)

    knowledge = _Witness()
    network = await _started(tmp_path)
    try:
        assert _credit(network) == 1  # premise
        no_waits = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
        runtime: Any = BareRuntime(tmp_path / "data", config=no_waits)
        runtime.trust_network = network
        runtime._knowledge_store = knowledge
        runtime._build_manifest = dict
        runtime.hebbian_router.all_weights_typed = dict
        runtime.workflow_cache = SimpleNamespace(export_all=list)

        await shutdown_module.shutdown(runtime, reason="test")

        assert at_the_copy == [({AGENT: _near(2.1, 2.0)}, BOTH_COUNTED)]
        assert knowledge.pairs() == {AGENT: _near(2.1, 2.0)}
    finally:
        await network.stop()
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

**BF-1179 (YYYY-MM-DD), #2341 -- each episode counts toward dream trust consolidation at most once.** Ends #2341.
- **Why.** Each full dream reads the latest 50 episodes and gave one trust outcome to every agent named in two of them. Nothing recorded what was counted, so an idle ship credited, or punished, the same work about every ten minutes, and at full weight, because the dampening window is shorter than the time between dreams.
- **Change.** `trust.db` keeps which episodes were counted for which agent, in the same transaction as the scores. A dream gives an outcome only when at least one of the two or more episodes is new; a single new one waits. A refused write counts nothing.
- **Saving.** No score reaches the disk before the counted episodes of the credits in it. The flush each minute, and the stop, save `trust.db` and then give the Knowledge Store the scores of that save. If the save fails, the copy stays as it was, with a warning. A crew-session outcome and an identity merge save what is pending first. A save that is cancelled ends its transaction, so the next one works.
- **Limit.** A crash between a save and its copy may lose a credit: it is lost when an older copy overwrites that agent's score at the next start, and kept when there is no copy or the copy holds no entry for that agent. In no case does a dream count the same episodes for the same agent twice. Recorded on #2333 and not changed: a merge of an identity-keyed trust record over an older copy can add that record's evidence again, as before.
- **Installing it** moves no score: an episode from before the first start with this rule earns nothing new, also on a ship whose scores were only in the Knowledge Store. No setting. Whether to correct existing scores stays the Captain's decision.
- **Shown by.** `tests/test_bf1179_each_episode_counts_toward_trust_once.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1179 -- a dream counts each episode once, and the mark lives with the score (YYYY-MM-DD, #2341)

**Decision.** The trust network keeps which episodes were counted for which agent, in `trust.db`, and writes them in the same transaction as the scores. `record_outcome` marks the episodes it is given, after its refusal check, so the mark follows the write and not the attempt. The micro-dream manifest stays separate: it says what was replayed, not what trust has counted.

**The unit of persistence.** A score becomes durable only together with, or after, the counted episodes of the credits in it. A boot puts the Knowledge Store's copy over `trust.db`, agent by agent, so the copy is made from what a save wrote and never from the live scores: `save_and_copy`, each minute and at the stop. A new writer of a durable trust score has to save what is pending first, as the crew-session outcome and the identity merge do. The price: while `trust.db` cannot be written, the copy does not advance either. A crash between a save and its copy may lose a credit, when an older copy overwrites that agent's score; with no copy, or no entry for that agent, the credit is kept. In no case does a dream count the same episodes for the same agent twice. That is a rule for dreams only: a merge of an identity-keyed record over an older copy can add its evidence again, as before (recorded on #2333).

**The threshold of two.** It asks for a track record: two episodes with the same outcome among the recent ones, of which at least one is new. Counted ones are part of the record, and a lone new one waits. No dream gives an outcome that the earlier rule would not have given in that dream.

**The first dream after installing.** An episode older than the first start with this rule earns nothing new, so no existing score moves. The time is written on every ship. Whether a ship is new cannot be read from `trust.db` at its start: after unclean stops the scores are in the Knowledge Store only. Correcting scores is not part of this.

**Rejected.** A second JSON manifest (a crash would keep the mark and lose the credit); a field on the episode (the shutdown path writes no episodes); the marks inside the Knowledge Store's copy (its format has other readers, and it would grow with every episode); a save in each dream (it adds only a window in which a crash can lose the credit); a threshold of two new episodes (a single new success would be lost); a setting (it could only bring the repeats back).

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1179_each_episode_counts_toward_trust_once.py -n 0 -q -rf` | 26 failed, 7 passed (section 5) |
| R2 | round 1's candidate `05a03eb3`, with T-1's file in place of its own | the same | 10 failed, 23 passed (section 5) |
| R3 | C1 | the same | 33 passed |
| R4 | C1 | section 6, each mutant alone | the Red column |
| R5 | C1 | G1 to G4 of section 7 | all pass |

What each red case fails on in R1: the repeats at the list of adjustments (`[1, 1, ...]` where `[1, 0, ...]` is expected, or `[1]` where `[0]` is), the listener case at `== 0`, the failed save at `knowledge.scores is None`, the cancelled save with "cannot start a transaction within a transaction", the outcome during a save at `given == [1]` (the base's flush does not save), the duplicate crew-session outcome at the first score (3.0 where 3.075 is expected), the stop at the empty list (the base has no table of counted episodes, and the stop logs that). A failure on a line marked "premise" says nothing about the defect: stop, and bring the output to the Architect.

## 5. Tests

"Round 1" is the candidate tree `05a03eb3`.

| T-1 function | Cases | On F0 | On round 1 | Finding |
|---|---|---|---|---|
| `test_six_dreams_over_the_same_two_episodes_count_them_once` (`dream_success`, `dream_failure`, `shutdown_success`, `shutdown_failure`) | 4 | **red** | green | |
| `test_a_restart_between_dreams_counts_nothing_again` (`stopped`, `crashed_after_the_copy`) | 2 | **red** | `stopped` green, `crashed_after_the_copy` **red** | F2 |
| `test_a_crash_before_any_save_loses_the_credit_with_its_episodes` (`dream_cycle`, `consolidate_for_shutdown`) | 2 | green | **red** (its dream saved at once) | F2 |
| `test_a_new_outcome_after_a_counted_one_is_counted_once` (`success`, `failure`) | 2 | **red** | green | |
| `test_a_success_that_came_alone_waits_for_the_next_one` | 1 | **red** | green | |
| `test_an_episode_counted_for_one_agent_still_waits_for_another` | 1 | **red** | green | |
| `test_successes_and_failures_are_counted_side_by_side` | 1 | **red** | green | |
| `test_a_refused_write_leaves_the_episodes_uncounted` (`success`, `failure`) | 2 | **red** | green | |
| `test_the_first_dream_after_the_repair_is_installed_moves_no_score` (`file`, `copy`) | 2 | **red** | `file` green, `copy` **red** | F1 |
| `test_a_ship_that_starts_with_the_repair_counts_from_its_first_episode` | 1 | green | green | |
| `test_the_first_outcome_is_what_it_was` (`success`, `failure`) | 2 | green | green | |
| `test_one_episode_alone_moves_nothing` (`success`, `failure`) | 2 | green | green | |
| `test_an_episode_that_names_an_agent_twice_is_one_episode` | 1 | **red** | green | |
| `test_two_names_of_one_agent_count_an_episode_once` | 1 | **red** | green | |
| `test_a_penalty_that_the_floor_absorbs_is_counted` | 1 | **red** | green | |
| `test_a_listener_that_raises_leaves_the_credited_episodes_counted` | 1 | **red** | green | |
| `test_a_failed_save_makes_no_copy_and_the_next_flush_saves_both` | 1 | **red** | **red** | F2 |
| `test_a_cancelled_save_leaves_the_store_usable` | 1 | **red** | green | F4, F5 |
| `test_an_outcome_recorded_during_a_save_goes_whole_into_the_next_one` | 1 | **red** | **red** | F2 |
| `test_a_crew_session_outcome_keeps_a_pending_credit_and_its_episodes_together` (`new`, `duplicate`) | 2 | **red** | **red** | F3 |
| `test_a_merge_of_two_names_takes_the_counted_episodes_along` | 1 | **red** | **red** | F6 |
| `test_the_stop_copies_scores_whose_episodes_are_already_saved` | 1 | **red** | **red** | F2 |

Twenty-two functions, 33 cases: 26 red and 7 green on the base; 10 red and 23 green on round 1.

**F4 and F5 have no case that is red on round 1.** F4 is a defect of the test file itself and changes no product behaviour; its repair is the shape of the three tests that patch the connection. F5 is wording; the half about the dream ends because the dream saves nothing.

**What changed against round 1's file:** its `crashed` and `killed_in_shutdown` cases of the restart test asked for a save inside the dream. They are now `crashed_after_the_copy`, the crash before any save (a function of its own) and the stop. The installation test has two cases. Three functions are new besides (crew session, merge, stop). Round 1 had 18 functions and 27 cases, 22 red and 5 green on the base.

**Traced by reading.** A second outcome in the same direction within 300 s has the factor 0.75, so 0.1 becomes 0.075 and the third episode ends at 2.175. In the side-by-side case the direction turns between the credit and the penalty, so both have the factor 1.0. At alpha 176 the first outcome of a run has the factor 1.0. Alpha 1 and beta 30 is a score of 0.032, under the floor of 0.05. Crew session, new: 2.0 + 0.1 + 0.75 = 2.85; duplicate: 2.0 + 1.0 + 0.075 = 3.075.

**The rigs.** Dreams run through `dream_cycle()` or `consolidate_for_shutdown()`; where a test needs the exact moment between a credit and anything else, `_credit` calls `_consolidate_trust`. The flush is `DreamAdapter.periodic_flush`, the boot `WarmBootService.restore`, the stop `shutdown()` over the bare runtime of the lifecycle tests; only the Knowledge Store is a double, because the real one commits to git. A crash is a second network over the same file while the first was never stopped.

**The clock.** Nothing sleeps and nothing polls. Real time enters in two places, and neither decides a case: the 300 s window, which the dreams of one test stay inside, and the start time, which lies between the years 1970 and 2096 of the two test times. The one test about two starts sets the time that `trust.py` reads.

**Not covered here:** the monitor loop's timing (BF-930's and BF-1145's tests); that a repeat after 600 s has the full weight on the base (a reading, 2.1); a cancel that meets the COMMIT (2.2, a reading); the real Knowledge Store's file (`test_knowledge_store.py`).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks. Each mutant runs T-1's file. In the Red column a test without a case list means all its cases.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/dreaming.py` | `if len(seen) > 1 and uncounted:` | `if len(seen) > 1:` | `test_six_dreams_over_the_same_two_episodes_count_them_once` (`dream_success`, `shutdown_success`), `test_a_restart_between_dreams_counts_nothing_again`, `test_a_new_outcome_after_a_counted_one_is_counted_once` (`success`), `test_a_success_that_came_alone_waits_for_the_next_one`, `test_an_episode_counted_for_one_agent_still_waits_for_another`, `test_successes_and_failures_are_counted_side_by_side`, `test_a_refused_write_leaves_the_episodes_uncounted` (`success`), `test_the_first_dream_after_the_repair_is_installed_moves_no_score`, `test_two_names_of_one_agent_count_an_episode_once`, `test_a_listener_that_raises_leaves_the_credited_episodes_counted`, `test_a_crew_session_outcome_keeps_a_pending_credit_and_its_episodes_together`, `test_a_merge_of_two_names_takes_the_counted_episodes_along` |
| M2 | `src/probos/cognitive/dreaming.py` | `if len(failed) > 1 and uncounted_failures:` | `if len(failed) > 1:` | `test_six_dreams_over_the_same_two_episodes_count_them_once` (`dream_failure`, `shutdown_failure`), `test_a_new_outcome_after_a_counted_one_is_counted_once` (`failure`), `test_successes_and_failures_are_counted_side_by_side`, `test_a_refused_write_leaves_the_episodes_uncounted` (`failure`), `test_a_penalty_that_the_floor_absorbs_is_counted` |
| M3 | `src/probos/cognitive/dreaming.py` | `if len(seen) > 1 and uncounted:` | `if len(uncounted) > 1:` | `test_a_new_outcome_after_a_counted_one_is_counted_once` (`success`), `test_the_first_dream_after_the_repair_is_installed_moves_no_score` |
| M4 | `src/probos/cognitive/dreaming.py` | `if len(seen) > 1 and uncounted:` | `if uncounted:` | `test_one_episode_alone_moves_nothing` (`success`), `test_a_success_that_came_alone_waits_for_the_next_one`, `test_an_episode_that_names_an_agent_twice_is_one_episode`, `test_an_episode_counted_for_one_agent_still_waits_for_another` |
| M5 | `src/probos/cognitive/dreaming.py` | `counted_episodes=uncounted,` | `counted_episodes=(),` | `test_six_dreams_over_the_same_two_episodes_count_them_once` (`dream_success`, `shutdown_success`), `test_a_restart_between_dreams_counts_nothing_again`, `test_a_new_outcome_after_a_counted_one_is_counted_once` (`success`), `test_a_success_that_came_alone_waits_for_the_next_one`, `test_an_episode_counted_for_one_agent_still_waits_for_another`, `test_successes_and_failures_are_counted_side_by_side`, `test_a_refused_write_leaves_the_episodes_uncounted` (`success`), `test_the_first_dream_after_the_repair_is_installed_moves_no_score`, `test_two_names_of_one_agent_count_an_episode_once`, `test_a_listener_that_raises_leaves_the_credited_episodes_counted`, `test_a_failed_save_makes_no_copy_and_the_next_flush_saves_both`, `test_a_cancelled_save_leaves_the_store_usable`, `test_an_outcome_recorded_during_a_save_goes_whole_into_the_next_one`, `test_a_crew_session_outcome_keeps_a_pending_credit_and_its_episodes_together`, `test_a_merge_of_two_names_takes_the_counted_episodes_along`, `test_the_stop_copies_scores_whose_episodes_are_already_saved` |
| M6 | `src/probos/cognitive/dreaming.py` | `counted_episodes=uncounted_failures,` | `counted_episodes=(),` | `test_six_dreams_over_the_same_two_episodes_count_them_once` (`dream_failure`, `shutdown_failure`), `test_a_new_outcome_after_a_counted_one_is_counted_once` (`failure`), `test_successes_and_failures_are_counted_side_by_side`, `test_a_refused_write_leaves_the_episodes_uncounted` (`failure`), `test_a_penalty_that_the_floor_absorbs_is_counted` |
| M7 | `src/probos/cognitive/dreaming.py` | `dict.fromkeys(episode.agent_ids)` | `episode.agent_ids` | `test_an_episode_that_names_an_agent_twice_is_one_episode` |
| M8 | `src/probos/dream_adapter.py` | `await self._trust_network.save_and_copy(self._knowledge_store.store_trust_snapshot)` | `await self._knowledge_store.store_trust_snapshot(self._trust_network.raw_scores())` | `test_a_restart_between_dreams_counts_nothing_again` (`crashed_after_the_copy`), `test_a_failed_save_makes_no_copy_and_the_next_flush_saves_both`, `test_an_outcome_recorded_during_a_save_goes_whole_into_the_next_one` |
| M9 | `src/probos/startup/shutdown.py` | `await runtime.trust_network.save_and_copy(runtime._knowledge_store.store_trust_snapshot)` | `await runtime._knowledge_store.store_trust_snapshot(runtime.trust_network.raw_scores())` | `test_the_stop_copies_scores_whose_episodes_are_already_saved` |
| M10 | `src/probos/consensus/trust.py` | `episode.timestamp < self._counting_since` | `False` | `test_the_first_dream_after_the_repair_is_installed_moves_no_score` |
| M11 | `src/probos/consensus/trust.py` | `if (slot, episode.id) not in self._counted_episodes` | `if True` | `test_six_dreams_over_the_same_two_episodes_count_them_once`, `test_a_restart_between_dreams_counts_nothing_again`, `test_a_new_outcome_after_a_counted_one_is_counted_once`, `test_a_success_that_came_alone_waits_for_the_next_one`, `test_an_episode_counted_for_one_agent_still_waits_for_another`, `test_successes_and_failures_are_counted_side_by_side`, `test_a_refused_write_leaves_the_episodes_uncounted`, `test_the_first_dream_after_the_repair_is_installed_moves_no_score`, `test_two_names_of_one_agent_count_an_episode_once`, `test_a_penalty_that_the_floor_absorbs_is_counted`, `test_a_listener_that_raises_leaves_the_credited_episodes_counted`, `test_a_crew_session_outcome_keeps_a_pending_credit_and_its_episodes_together`, `test_a_merge_of_two_names_takes_the_counted_episodes_along` |
| M12 | `src/probos/consensus/trust.py` | `slot = self._canonical_key(agent_id)` | `slot = agent_id` | `test_two_names_of_one_agent_count_an_episode_once` |
| M13 | `src/probos/consensus/trust.py` | `counted = [(agent_id, episode_id, now) for agent_id, episode_id in self._unsaved_counts]` | `counted = []` | `test_a_restart_between_dreams_counts_nothing_again`, `test_a_failed_save_makes_no_copy_and_the_next_flush_saves_both`, `test_a_cancelled_save_leaves_the_store_usable`, `test_an_outcome_recorded_during_a_save_goes_whole_into_the_next_one`, `test_a_crew_session_outcome_keeps_a_pending_credit_and_its_episodes_together`, `test_a_merge_of_two_names_takes_the_counted_episodes_along`, `test_the_stop_copies_scores_whose_episodes_are_already_saved` |
| M14 | `src/probos/consensus/trust.py` | `except BaseException:  # BF-1179: a stop can cancel this save, and an open transaction refuses the next one` | `except Exception:` | `test_a_cancelled_save_leaves_the_store_usable` |
| M15 | `src/probos/consensus/trust.py` | `(time.time(),),` | `(0.0,),` | `test_the_first_dream_after_the_repair_is_installed_moves_no_score` |
| M16 | `src/probos/consensus/trust.py` | `(time.time(),),` | `(time.time() if self._records else 0.0,),` | `test_the_first_dream_after_the_repair_is_installed_moves_no_score` (`copy`) |
| M17 | `src/probos/consensus/trust.py` | `INSERT OR IGNORE INTO trust_counting_start` | `INSERT OR REPLACE INTO trust_counting_start` | `test_a_ship_that_starts_with_the_repair_counts_from_its_first_episode` |
| M18 | `src/probos/consensus/trust.py` | `self._counted_episodes.add((row[0], row[1]))` | `pass` | `test_a_restart_between_dreams_counts_nothing_again`, `test_a_crew_session_outcome_keeps_a_pending_credit_and_its_episodes_together`, `test_a_merge_of_two_names_takes_the_counted_episodes_along` |
| M19 | `src/probos/consensus/trust.py` | `for agent_id, raw in scores.items():` | `for agent_id, raw in self.raw_scores().items():` | `test_an_outcome_recorded_during_a_save_goes_whole_into_the_next_one` |
| M20 | `src/probos/consensus/trust.py` | `del self._unsaved_counts[:len(counted)]` | `self._unsaved_counts.clear()` | `test_an_outcome_recorded_during_a_save_goes_whole_into_the_next_one` |
| M21 | `src/probos/consensus/trust.py` | `return scores` | `return self.raw_scores()` | `test_an_outcome_recorded_during_a_save_goes_whole_into_the_next_one` |
| M22 | `src/probos/consensus/trust.py` | `await self._save_locked(self._db)  # BF-1179: below, the file and memory get each other's score` | `pass` | `test_a_crew_session_outcome_keeps_a_pending_credit_and_its_episodes_together` |
| M23 | `src/probos/consensus/trust.py` | `await self._save_locked(self._db)  # BF-1179: the merge copies the counted episodes of the file` | `pass` | `test_a_merge_of_two_names_takes_the_counted_episodes_along` |
| M24 | `src/probos/consensus/trust.py` | `FROM trust_counted_episodes WHERE agent_id = ?",` | `FROM trust_counted_episodes WHERE agent_id = ? AND 0",` | `test_a_merge_of_two_names_takes_the_counted_episodes_along` |
| M25 | `src/probos/consensus/trust.py` | `if agent_id == merge.source_key` | `if False` | `test_a_merge_of_two_names_takes_the_counted_episodes_along` |
| M26 | `src/probos/consensus/trust.py` | `return  # what the Knowledge Store holds belongs to a save that succeeded` | `scores = self.raw_scores()` | `test_a_failed_save_makes_no_copy_and_the_next_flush_saves_both` |
| control | `src/probos/consensus/trust.py` | `# BF-1179: the scores and the counted episodes of one moment.` | `# BF-1179: scores and counted episodes of one moment.` | `none` |

Twenty-six mutants and the control; none is slow. M16 is round 1's rule for the start time.

**Campaign of record:** one run, with C1's tree id and the sha256 of the four source files and T-1's file. Round 1's campaign does not carry over.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 dreaming | `test_bf1179_each_episode_counts_toward_trust_once`, `test_dreaming`, `test_ad959_shutdown_light_consolidation`, `test_ad1156_plan_mode_learning`, `test_ad1156_plan_mode_scope`, `test_ad1326_dreaming_challenger`, `test_ad1390_episode_scans_off_loop`, `test_ad1426_s2_episode_contradictions`, `test_ad567d_dream_provenance`, `test_ad572_procedural_bridge`, `test_ad574_reconsolidation`, `test_ad579c_validity_dream`, `test_ad599_reflection_episodes`, `test_ad671_dream_wm_integration`, `test_ad873_episode_decay`, `test_ad980b_dream_attribution`, `test_bf1002_full_dream_complete_event`, `test_bf1018_vessel_clock`, `test_bf1018_s2_record_a_past_stasis`, `test_bf932_d1_dream_yields`, `test_combo_a_ad538b_manifest`, `test_episode_clustering`, `test_gap_dream_integration` |
| G2 trust | `test_trust`, `test_trust_concurrency`, `test_trust_dampening`, `test_trust_events`, `test_trust_reconcile`, `test_bf907_trust_identity`, `test_bf879_designed_agents_start_probationary`, `test_ad1130_outcome_only_room_trust`, `test_ad1244_verdict_criteria`, `test_ad1282_verifier_credit_full_chain`, `test_ad1343_stop_crossing_finalizer`, `test_ad640_tiered_trust`, `test_database_hardening`, `test_public_apis` |
| G3 the copy and the stop | `test_issue1419_failed_start_rollback`, `test_knowledge_store`, `test_bf960_knowledge_flush_race`, `test_ad585_tiered_knowledge`, `test_bf207_shutdown_episodic_integrity`, `test_bf296_shutdown_phase_ordering`, `test_bf598_shutdown_idempotency`, `test_bf1041_unclean_stop`, `test_bf1047_s2b_the_stop_has_time_to_end`, `test_ad1278_audit_durability`, `test_persistent_identity` |
| G4 censuses and registries | `test_ad1428_s2_credit_census`, `test_ad1256_store_registry`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_store_writes`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1324_srp_layout`, `test_ad1391_s6_bf_corpus`, `test_layer_boundaries` |
| G5 ledger (C2) | `test_ad1184_ad_ledger` |

**Census: what names the source files.** `docs/development/store-baseline.yaml:74-79` lists the tables of `trust.py`: Q-5. `tests/fixtures/ad1346_store_census.py:155` has one row for the whole of `trust.py` ("trust records"): unchanged. `docs/development/architecture-baseline.yaml:536`, `:674` list both classes for lines and methods already, and `:1112` one other method of the adapter: unchanged. `docs/development/bf-mutation-corpus-v1.json:275`, `:942` quote two places of `dreaming.py` that no block touches, and nothing of the adapter or of the stop. `docs/development/seams/p0-manifest.yaml:113` names `record_outcome_once`: unchanged.

**Repository checks:** `compileall`; `scripts/check_store_registry.py --check`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes.

**Reviewer's checklist (properties to verify).** (a) No path marks an episode without an accepted outcome, or records a dream's outcome without marking. (b) A dream never gives an outcome that the base would not have given in that dream. (c) The scores and the marks of one save are of one moment, and the copy holds exactly the scores of a save that succeeded; at the next start it replaces only the scores of the agents it holds. (d) After a save that fails or is cancelled, the next save works and holds everything. (e) `record_outcome` without `counted_episodes`, `record_outcome_once` and `merge_identity_records` without pending marks do what they did. (f) No existing score moves at the first start or at the first dream, wherever the scores were. (g) No writer puts a score on the disk before the marks of its credits: enumerate the writers of `trust_scores` and of the copy. So a crash may lose a credit where an older copy overwrites that agent's score, and no dream counts the same episodes for the same agent twice. A merge over an older copy is outside this property and recorded on #2333 (2.3).

## 8. Pull request paragraph

> **Each episode counts toward dream trust consolidation at most once.** Every full dream reads the latest 50 episodes and gave a trust outcome to each agent named in two of them, without recording what it had counted. An idle ship therefore credited, or punished, the same work about every ten minutes. The trust store now keeps which episodes were counted for which agent, in the same transaction as the scores. A dream gives an outcome only when at least one of an agent's two or more episodes is new; a single new success waits for the next one. A refused trust write counts nothing. The minute's flush, and the stop, save the trust store first and then give the Knowledge Store the scores of that save, so after a crash no dream counts the same episodes for the same agent a second time. A crash between the two may lose a credit, when an older copy overwrites that agent's score at the next start; with no copy, or no entry for that agent, the credit is kept. If the save fails, the copy stays as it was, with a warning. A save that is cancelled ends its transaction, so the next one works. An episode from before the first start with this rule earns nothing new, so installing it moves no score. There is no new setting. Whether to correct existing scores stays the Captain's decision.
>
> Not changed here: a merge of an identity-keyed trust record over an older copy can add that record's evidence again, as it could before. No dream is part of that, and it is recorded on #2333.
>
> BF-1179. Refs #2341.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **All four acceptance lines are met, and this issue ends here.**
>
> - **Six dreams over the same two episodes give one credit,** and one penalty for failures, for the idle dream and for the shutdown path.
> - **A restart between dreams does not credit them again:** after a clean stop, after a crash, and when the stop itself is killed. A crash before the next save loses the credit together with the record of its episodes, and the next dream gives it then. A crash between a save and the Knowledge Store's copy may lose a credit for good: it is lost when an older copy overwrites that agent's score at the next start, and kept when there is no copy or the copy holds no entry for that agent. In no case does a dream count the same episodes for the same agent twice.
> - **A new success after a counted one is credited once.** The threshold still asks for two episodes, and a counted one may be the other. A new success that comes alone waits for the next one. If 50 newer episodes push it out first, it earns nothing, as before.
> - **Existing scores are not changed.** An episode from before the first start with this rule earns nothing new. That holds also for a ship whose scores were only in the Knowledge Store after unclean stops. Whether to correct the scores stays the Captain's decision (#2345).
>
> [26] of the [33] new cases failed before the change, and each of [26] mutants turned the named tests red.
>
> **What else is different (BF-1179):** the trust store is saved every minute now and not only at the stop. The Knowledge Store gets the scores of that save. If the trust store cannot be written, the copy stays as it was, with a warning.
>
> **One correction to the issue:** on a running ship dampening did not make the repeats smaller. Its window is 300 seconds and idle dreams are at least 600 seconds apart, so each repeat had the full weight.
>
> **Found on the way:** an episode in which one agent carried out two steps counted as two episodes. It counts as one now. A skill exercise that a dream could record again for the same episodes is not reached today; it is recorded on #2333 and is not changed here. So is a merge of an identity-keyed trust record over an older copy: it can add that record's evidence again, as it could before, and no dream is part of it.

The orchestrator then ends #2341 and ticks its line on #2076 if there is one.

## 10. Acceptance criteria

- [ ] **Issue line 1:** six dreams, one outcome, for successes and failures (T-1).
- [ ] **Issue line 2:** after a restart no dream counts the same episodes for the same agent again (T-1: a clean stop, a crash after the copy, a crash before any save, the stop's copy).
- [ ] **Issue line 3:** a new success after a counted one is credited once (T-1).
- [ ] **Issue line 4:** no existing score moves (T-1, the first dream after the installation, scores in the file and in the copy only); no correction is built.
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows nine paths: this contract, four under `src/`, one under `docs/`, three under `tests/`.
- [ ] The repository checks of section 7 and G5 pass.
- [ ] A whole review of the new candidate, not a delta review.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2341 is ended by the orchestrator after the merge, with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 25 SEARCH/REPLACE blocks: 20 in `src/` (Q-1 fourteen, Q-2 four, Q-3 one, Q-4 one), 1 in `docs/` (Q-5), 2 in `tests/` (Q-6, Q-7) and 2 trackers (Q-GK1, Q-GK2). One new file beside this contract (T-1). Generated files in C1: none (Q-5 edits a reviewed baseline by hand). Date placeholders 2 in the tracker blocks. T-1 22 functions, 33 cases (26 red, 7 green on the base; 10 red, 23 green on round 1); mutants 26 (M1 to M26), control 1, slow 0.

**Batching:** it stands alone, one gate and one pull request.

**What the Captain would notice:** trust scores stop rising while the ship is idle, and a dream that found nothing new reports 0 trust adjustments. Nothing has to be set.

## 11. What this does not change

The window of 50; the weights; the dampening, the hard floor and the cascade breaker; the micro-dream and its manifest; which episodes are left out for plan mode; what the shutdown consolidation does (memory only); `record_outcome` for every other caller; the receipts of `record_outcome_once`; the format of the Knowledge Store's copy, its schedule and warm boot; any existing score; any setting.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30)

Read at commit `106281711`; `git diff --stat` to `55aac7794` shows no change in `consensus/`, `cognitive/dreaming.py`, `dream_adapter.py`, `warm_boot.py`, `knowledge/`, `startup/shutdown.py` or the store baseline.

| Claim | Evidence |
|---|---|
| The window, the two callers, the credit and the penalty | `cognitive/dreaming.py:431`, `:436`, `:526`, `:541`, `:2773-2827` |
| When an idle dream runs; forced dreams | `cognitive/dreaming.py:3501-3520`, `:3406-3426`; `config/system.yaml:219-221`, `:225-226` |
| The manifest serves the micro-dream only, and is bound late | `cognitive/dreaming.py:297-318`; `cognitive/dream_manifest.py:57-79`; `startup/finalize.py:5398-5416` |
| Refusal is the first act of a write; no await between check, plan and publication | `consensus/trust.py:388`, `:400-410` |
| The listener runs after the score has moved | `consensus/trust.py:627-633`, `:659-661` |
| The dampening window, factors and cold-start floor | `consensus/trust.py:446-464`; `config_models/emergence.py:295-312`; `config/system.yaml:1197-1213` |
| A record is kept by slot id, whatever form the caller holds | `consensus/trust.py:311-317`, `:390` |
| The writers of `trust_scores` | `consensus/trust.py:755` (crew session), `:1223-1229` (save), `:1310`, `:1315` (merge) |
| A crew-session outcome holds the lock and refuses other outcomes; a duplicate replaces memory from the file | `consensus/trust.py:693-714`, `:729-742`, `:1003-1015` |
| No marks can be pending while a crew-session outcome waits for its reconciliation | the reservation is set only after `:708`, past the new save, and `:400-405` refuses every outcome from then on |
| The save: one transaction, `except Exception`; the pattern for a cancel | `consensus/trust.py:1212-1234`; `:785-789` |
| Who saves: the stop | `consensus/trust.py:341`; `startup/shutdown.py:2355` |
| The flush and the loop that runs it; the stop cancels it and waits | `dream_adapter.py:322-346`; `startup/finalize.py:6732-6734`; `startup/shutdown.py:1256-1267` |
| The copy at the stop comes before the trust network's stop | `startup/shutdown.py:2320-2341`, `:2354-2355` |
| `trust.db` is loaded before warm boot restores | `startup/infrastructure.py:120`; `startup/cognitive_services.py:602-619`; `warm_boot.py:89-101` |
| Warm boot replaces scores agent by agent, and only when the copy is not empty | `warm_boot.py:91-100` |
| A merge adds the source's evidence without asking whether it was merged before; a copy with both records gives the same values | `consensus/trust.py:1264-1295`; `startup/trust_identity.py:51-67`; `tests/test_bf907_trust_identity.py:1217-1278` |
| A queued statement runs after its waiter is cancelled | `aiosqlite/core.py:32-41`, `:57-66`, `:156-160` |
| A clean stop consolidates | `startup/shutdown.py:1393-1415` |
| An agent is named once for each step | `dream_adapter.py:370-387` |
| `Episode.timestamp` is wall time, set by every producer in `src` that a search for the constructor showed | `types.py:697`; for example `cognitive_agent.py:13426`, `routers/thread_fanout.py:1208`, `dream_adapter.py:409` |
| `executemany` is part of the connection protocol and used in this file | `protocols.py:340`; `consensus/trust.py:1303` |
| A reset removes `trust.db` | `__main__.py:3016`, `:3125` |
| The baseline row, and what the checker says when a table is added | `docs/development/store-baseline.yaml:74-79`; `scripts/check_store_registry.py:1084-1092` |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Two callers in `src`, none in `scripts` or `config` | Grep `_consolidate_trust` in `*.py`, `*.yaml`, `*.json`, `*.toml` under `src`, `tests`, `scripts`, `config`; the name in `docs` | `dreaming.py:436`, `:541`, the definition; the direct calls of five test files; three documents that mention it | yes |
| Nothing records what trust has counted | the whole of `_consolidate_trust`; Grep `is_processed`, `mark_processed` through the manifest search | the micro-dream's step `"consolidate"` only | yes |
| No periodic save of `trust.db` on the base | Grep `trust_network.save(`, `_save_to_db` in `src` and `tests` | `trust.py:341`, `:1238`; the callers of `save()` are tests | yes |
| Two writers of the trust copy, three readers | Grep `store_trust_snapshot`, `load_trust_snapshot` in `src` and `scripts` | `dream_adapter.py:327`, `shutdown.py:2325`; `warm_boot.py:91`, `tiered_knowledge.py:78`, `:239`; the store and two protocols | yes |
| Nothing outside `trust.py` opens `trust.db` | Grep `trust\.db` and `trust_scores` in `src` and `scripts` | the path in `runtime.py:792`, the reset, comments, and unrelated variables of that name | yes |
| No test calls the flush | Grep `periodic_flush` in `tests` | four files that give a wiring function an idle `periodic_flush_loop_fn` | yes |
| One test double of the stop gives `raw_scores` to a Knowledge Store double | Grep `_knowledge_store *=` and `raw_scores` in `tests` | `test_issue1419_failed_start_rollback.py:540-550`; the others are `None`, belong to other parts, or are real stores | yes, for what the search can see |
| No other test runs a dream over a stored trust network with a pinned adjustment and old episodes | Grep `trust_adjustments` with a comparison, `_consolidate_trust`, and `TrustNetwork(` in the files that match | `test_bf907_trust_identity.py:909` only; the others have no store, or are runtimes whose episodes are made after the start | yes, for what the search can see |
| `_record_outcome_now` has one caller | the same search | `trust.py:398` | yes |
| Nothing in `src` or `scripts` reads the merge ledger | Grep `trust_key_merges` in `src`, `scripts`, `tests`, `config` | the table (`trust.py:63`), the insert (`:1317`), one log text (`trust_identity.py:109`), and tests | yes |
| The two table names and `uncounted_episodes`, `counted_episodes`, `save_and_copy`, `_save_locked` are new | Grep `trust_scores`, `trust_snapshots`, `trust.db` and the whole of `trust.py` | no such name | yes |
| No test holds the signature of `record_outcome` or the list of trust tables | Grep `getsource(` and `"tables"` with these names in `tests` | none but the store registry's own check, and `test_trust_concurrency.py:402-406`, which reads the default of `source` | yes, for what the search can see |

**Not verified:** nothing was run. I did not open every test that boots a runtime or scans `src/probos`. I did not check that every imported or restored episode carries a true time. The live numbers in the issue are the issue's; I read no live data, and I did not count the score rows of the live ship.

## 15. Prior Art and Blind Spots

One outside search. The [idempotent consumer pattern](https://microservices.io/patterns/communication-style/idempotent-consumer) records the ids of handled messages in the database and drops a repeat; writing them in the same transaction as the change is what makes it safe ([one description](https://dev.to/actor-dev/inbox-pattern-51af)). Adopted: choice 1 is that pattern. Its known cost, a table that grows, is taken up below. Choice 2 is the same rule for a second store: a copy is made from what was committed. From inside: AD-538b (a manifest that survives a restart), AD-1130 (receipts written with the score in `trust.db`), BF-907 (one record for each slot), AD-959 (the shutdown path writes no episodes).

- **Growth.** One small row, and one entry in memory, for each agent of a counted episode: fewer than the episodes themselves, which are far larger. I could not measure it on the live ship. No limit is built, because an old episode comes back into the window when newer ones are archived. #2344 states growth for the same file and can settle both.
- **A correct result that is lost.** Four are held by tests: a cancelled save would have refused every later save, the one at the stop included; the results of a session before its first dream would have been lost by marking the whole window; a duplicate crew-session outcome would have taken a pending credit out of memory and left its marks; and the results between two starts would be lost if the start time were written again.
- **An identity merge** moves the counted episodes with the score. The rows under the old name stay, as a record. Over an older copy the merge can add the source's evidence again, as on the base (2.3, review round 2).
- **An agent that is removed** (`remove_agent`, the startup reconcile) loses its score and keeps its marks. If it returns under the same id, its old episodes earn nothing new.
- **Going back to the old version and forward again.** The old version ignores the new tables and repeats as before. What it counted in between is not marked, so one more credit is possible afterwards.
- **An episode that is imported or restored** with a time from before the first start earns nothing. It is not new work.
- **A clock that was wrong** at the first start: if it was ahead, episodes earn nothing until the true time passes that point.
- **Considered, deferred:** counted episodes outside the window as track record (choice 3, option 2); declaring `trust.db` in the store registry (#2344); the skill exercises (2.3); a boot that takes the newer of the two stores, which would remove the last window in which a credit can be lost (choice 2, option 4).
