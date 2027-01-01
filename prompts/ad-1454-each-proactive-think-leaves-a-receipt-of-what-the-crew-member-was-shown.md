# AD-1454: each proactive think leaves a receipt of what the crew member was shown

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect`, 2027-01-01, against AD-1453 candidate r2 and the decisions of dnext5
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01, after review rounds 1 and 2 (nine findings repaired in round 1, one in round 2)
**Status:** drafted by reading. I ran no test and imported nothing: expected results, line numbers and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2325 (part of the epic #2310). **This change does not end it:** it is slice S1 of three (section 2.1).
**Dependencies:** AD-1453 (slice A2a of #2316) must be under it: 11 of its blocks stand on that contract's text (section 3, the table of `proactive.py`). AD-1451, AD-1452 and AD-1455 may be under it or not. **Read at:** commit `2e2e8f2fe82dfbba9fb72e8f89acf4be239bb8e7`, tree `401e887464a69797a458a9bc7e96dd2084570f6f`, and candidate r2 of AD-1453 on that commit, `214e41f6b273c763f99a09da746e462fad3dce21`, tree `75c9d286b010d668f4509445e2e5486fb4993106`, in `G:\tmp\bld-ad1453b`. AD-1453 is final at `cf6f0a3278a522ed0b61d80a1d7997a2b318b441`, tree `eddb961d30cbed9ee250b615ecf1758bf1e71341`: from candidate r2 to it no file under `src/` changed (section 13), so the line numbers of r2 hold. **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid (for `proactive.py` and `finalize.py`, lines of candidate r2).
**Number:** AD-1454, from `scripts/ad_ceiling.py` (ceiling AD-1453). The later slices take no number here.
**Kind:** one slice. One new source module, six changed ones, one hand-edited document, three generated documents, one new test file, two changed test files, six added columns in an existing table, one route that reads, one setting (off). **Size:** 42 edit blocks, 2 tracker blocks, 2 new files (the test file has 26 test functions, 48 cases).

Design: holds: the loop already notes each source once for AD-1453 and already hands the counter of AD-1438 what a think showed, so a receipt is one write of what is there, beside the counter's rows in the table that is there, and no source is read again for it. Review round 1 found no defect that traces back to that choice.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

The Cognitive Journal keeps a hash of each prompt. The hash shows that a prompt existed. It does not say which sources the crew member was shown, how far each was read, or what was left out.

One table has part of it. `ward_room_reads` (AD-1438) holds, for each think and Ward Room channel, how many posts were shown, left out, pushed and missed. It has no row for the bridge alerts or the system events, none for a channel without news, no position, and no id of the cycle that it belongs to. So "what did she know when she wrote that?" has no answer in the ship.

AD-1453 makes the missing half while it gathers, when each source was read and whether the read failed. It forgets it after the think.

## 2. Decisions

### 2.1 The slices of #2325

"Done when" lines: (1) every think writes a receipt, off by default and unchanged when off; (2) a receipt names each source, its position and what was left out; (3) the #2311 count from receipts alone; (4) equal views have equal fingerprints; (5) erasing an item leaves nothing of it in a receipt.

| Slice | Scope | "Done when" lines | Shown by |
|---|---|---|---|
| **S1, this one (AD-1454)** | A receipt for each proactive think: the Ward Room (as a whole and by channel), the bridge alerts, the system events | **3, whole,** from one answer of the receipts' route, which also gives the counter's rows that belong to no receipt (section 2.3); 1, 2 and 5 for these thinks and sources | T-1 |
| S2 | The other thinks: an answer to a Ward Room notice, a direct message, a chat turn. Each builds its view in another place, and its sources are a thread and a history | 1, whole, with a census of the places that start a think; 2 and 5 for them | one case for each entry |
| S3, the last | The other sections of a view as sources: recalled memories, orders, notices from standing interests, by count and never by text. And the newest item that each source held, for the label of line 4 | 2, whole; 4, whole; 5 for them | one case for each section; equal and unequal views; one cycle followed by its id from its receipt to its cause, model call and post |

**S2 and S3 are two reviews and one gate.** They share a seam: `_run_cycle_bound_lifecycle` of `cognitive_agent.py` has the cycle's id and its outcome, and writes its cause. S2's census of thinks has to cover the one direct call of `_run_cognitive_lifecycle` that does not pass through it (section 13).

**S3 ends the issue.** Line 4 is the one that needs a word (decided 2027-01-01):

- **The record.** The issue's comment (the Captain's session, 2026-12-30) says to ship the receipt first without head hashes and fingerprints, because "until something verifies the hashes they add size and prove nothing". So this slice has none.
- **What was found.** The fingerprint was designed as the set of head hashes. Six modules of the ship hold a hash chain and the Ward Room is not one of them (section 14), so head hashes alone would not tell a view from before a new post from one after it. That takes a position from the source itself, such as its newest item.
- **How S3 meets it.** It adds one column for the newest item that each source held, by id or time. The fingerprint is computed from those when a receipt is read and is not stored. It is called a label and not a proof, so the objection of the comment does not reach it. `read_up_to` cannot serve for a source: it is the time of a reading and differs between two thinks that saw the same.
- **If the newest item needs a second read,** S3's drafter files an issue for the chain-head log and line 4 moves there.
- **What the ending comment then says:** "Lines 1 to 5 are met, each with its test. The count of line 3 comes from one answer of the receipts' route; a skipped think and a correction are in it beside the receipts, and are none. The fingerprint is a label computed from source positions; it proves nothing. Proof waits for the chain-head log, which is not filed. The 'used' proxy is on #2310. Receipts are off by default."

**No slice for a timeline or for use.** An earlier plan had a fourth. No "Done when" line asks for either. The cycle's id, which this slice writes, makes the timeline a join, and S3 tests it once. The measure of use goes to the epic (section 2.5).

**Why this order.** S1 first, because the data is there and the counter's table is there. S2 before S3, because reactions were most of the model calls when they were last counted (#1972), and a receipt for the smaller part misleads for longest.

### 2.2 The premise check: what #2312 gives and does not give

| | Given | Not given |
|---|---|---|
| Built (BF-1174, merged, off) | In the mode `saved`: a position for each channel that moves only after an answer, a count of what was left out, and a mark for a list that was full at 500 | The mode is off by default, and its live counts are not in |
| In the modes `off` and `count` | The counter of AD-1438 says what the read marker passed and was never shown | The marker still moves to the present time in the gather |

"A receipt of a view that misreports what was read would certify something false" is why the issue depends on #2312. **S1 does not wait for the live counts, and it certifies nothing false,** because it says different things in the two modes:

- **In `saved`,** a channel's position is the newest item that was read, and `left_out` is what she was told was left out.
- **In the other modes,** the same column holds where her marker stands, and `missed`, in the same row, says how many posts it passed unshown. The row of the Ward Room as a whole says "not known" for what stands behind its list (`at_limit` is NULL).

No name, text or docstring of this slice says that a crew member has seen everything. The first stop condition of the ranking (a claim of completeness for the Ward Room) is not met. Neither is the second (a second table), nor the third (a prompt that changes when off; T-1: `test_on_the_agent_gets_what_it_gets_when_off`).

### 2.3 What a receipt is

The rows of `ward_room_reads` that share `agent_id` and `read_at`:

- **one row for each source that the gather read or tried to read,** with no channel;
- **one row for each Ward Room channel whose marker passed something that waited,** which is the counter's row as today, with the cycle, the time of the read, and the position.

| Added column | Type | What it says | Why it is not content |
|---|---|---|---|
| `source` | TEXT, `'ward_room'` | `ward_room`, `alerts` or `events` | one of three words |
| `cycle_id` | TEXT, `''` | the cycle, as in `journal.correlation_id`; empty when no result came | an id made by the ship |
| `read_at` | REAL, NULL | when the gather began to read; NULL marks a row that is no receipt | a time |
| `read_up_to` | REAL, NULL | for a source: the last reading without an error (AD-1453); for a channel: where the read marker stands after the think | a time |
| `read_failed` | INTEGER, 0 | 1 when the read failed | a flag |
| `at_limit` | INTEGER, NULL | 1 when the list was as long as it can be, so that older items may stand behind it uncounted; NULL when the row cannot say. A channel's row takes the gather's word too: a list that was full then is full here, also when retention or an erase shortened it during the think | a flag |

The counts stay what they are. In a source's row `items` is what was gathered plus what was counted as left out, `shown` and `left_out` are 0 when no answer came (as in the counter), and `pushed`, `missed` and `recovered` are 0, because those are counted by channel.

- **What was left out of the alerts and events** is not counted by any read today: the gather takes the newest 5 and 10. The receipt says that the list was full and does not make up a number. Counting would cost a second read for each think.
- **A source that was not read has no row** (no department, no event log).
- **A think that was skipped has no receipt:** nobody was asked. The counter's row for it stays.
- **A think that failed has one,** with the outcome `failed` and nothing shown.
- **No id of a post is kept.** It would be a reference, but 5 to 10 of them for each think are most of the size, and no slice reads them. S3 may keep one for each source, its newest item (section 2.1).

**The rows that are no receipt, and line 3.** The count of #2311 holds two things that no receipt can hold: posts that a marker passed for a think that was then skipped, and corrections, which take an earlier miss back when the post is shown or pushed later. So the route gives them in a part of their own, `without_receipt`, with the counter's rows from a time when receipts were off. A skipped think is not called a receipt there. The channel rows of both parts, summed for each agent and channel, are the numbers of #2311's report (T-1: `test_the_count_of_missed_posts_comes_from_the_receipts_route`, for an answered think, a skipped one, and a miss that is shown later). `limit` counts the rows of both parts, and `limit_reached` says when older ones may be missing; the sums are whole only when it is false. The method of the journal takes any limit.

The other reading of line 3, that the one setting merely turns the counter on, was not taken. The issue says that the count "becomes a query over receipts", and the wider answer costs one column more in the SELECT and two lines in the route.

### 2.4 Its own switch, and the counter with it

`proactive_cognitive.perception_receipts_enabled`, off by default. It does three things: the loop notes the readings of AD-1453 even when the ages are off, the receipt is written, and **the counter of AD-1438 runs even when `ward_room_read_positions` is `off`,** because the channel rows are its rows. Otherwise the Captain would need two settings for one thing, and line 3 would hold only with both.

The ages stay a setting of their own. With receipts on and ages off, the line for a failed source is taken out of the context before the agent gets it, in the one place where the readings are taken out.

### 2.5 The proxy for "used": a line on the epic, no slice of this issue

S1 records none, and neither do S2 and S3. It becomes one line on #2310 (section 9). What makes one possible is the cycle id: `cycle_posts` (AD-1393) already holds the cycle, the thread and the parent of each post, so "she posted in a channel that she was shown" is a join, without a new write. What counts as use, and for a silent think, needs its own decision, and a column that nobody reads would be a guess. When it comes, its name says proxy.

### 2.6 Erasure, sovereignty, retention, size

- **Erasure (AD-754).** A receipt holds ids of a channel, a cycle and an agent, times, counts, flags and set words (`source`, `outcome`). No title, text, author or post id. So an erase has nothing to do here (T-1: `test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt`).
- **Sovereignty.** No tool and no cognitive module reads the table (section 14). Its readers are two GET routes of `routers/journal.py`, the one of AD-1438 and the one of this slice, for the Captain's screens. That is the whole boundary, as for the rest of the journal: whoever can reach the ship's API can read it, and a program that runs on the host could open the file. This slice changes neither.
- **Retention is #2323's and stays out.** Receipts live as long as the other rows of the table: 14 days of operation and the same cap on rows.
- **Size.** An estimate from the columns: a row of about 115 bytes with its index entry, three rows for a think, about 150 more for each channel with news. T-1 measures the growth of a real database file over 1,000 receipts and holds its average under 600 bytes for the three rows, with an agent id of 30 characters and a cycle id of 12 (`test_a_receipt_stays_small`). That is an average and no limit for one write. **A forecast for a made-up workload:** 288 thinks of one crew member in 24 hours of operation, one for each default cooldown of 300 s, would be 173 KB at that average, or 2.4 MB in 14 days, without the channel rows. Nothing enforces 288: a think that fails or ends in [NO_RESPONSE] does not start the cooldown (section 13), so a crew member can think more often. What bounds the table is the age and the row cap of its retention.

### 2.7 The migration on a live ship

On the first start the journal adds the six columns, one `ALTER TABLE` each. SQLite writes the new column into the table's definition and rewrites no row, so the time does not depend on how many rows there are. An old row reads as a Ward Room row without a receipt, which is what it is. It happens with the setting off too: the store does not know the settings.

- **A new journal takes the same steps** (the table, then the columns), so the two cannot differ.
- **If it fails,** the journal goes on starting, a warning says so, the counter writes its ten columns as today, and no receipt is written. The next start adds what is missing.
- **Going back.** The older code names its ten columns in each INSERT, so it writes to the wider table. Its report would show a channel with an empty name for the rows of sources while they last. A restore of the backup from before undoes everything.

**The declaration stays true as it stands:** "One row for each read. The retention pass leaves no marker." (`history`, AD-1448). A source's row is one read of one source. No text of a declaration changes. **The trace report changes in one sentence,** its count of statements that are "handed over in a name or by an expression": S-1.4 runs each `ALTER TABLE` by `await self._db.execute(statement)`, which is one call more of that kind. Its tables stay, because the scan lists what removes or changes a row and does not look at `ALTER TABLE`. So the report is regenerated (section 3).

### 2.8 What it costs

| | On | Off |
|---|---|---|
| Prompt | none | none |
| Writes, the receipt | one INSERT and its commit for each think | none |
| Reads, the receipt | none (T-1: `test_the_receipt_itself_adds_one_write_and_no_read`, with the counter on in both arms) | none |
| The counter, where `ward_room_read_positions` is `off` and this setting brings it | her positions, read before the gather and after the think; one list for each channel whose marker moved; one INSERT and its commit when it has a row (T-1: `test_the_one_setting_also_brings_the_counters_reads_and_write`, through the startup's own wiring) | none |
| Table | section 2.6 | six more columns in each counter row, with set values |
| Time | both writes are awaited after the answer, before the think's posts go out, and a stop of the loop waits for them (section 2.10). Not measured | none |

These are counts of statements, not times. With both settings at their defaults and then receipts on, a think with news costs two writes and not one.

### 2.9 Rejected, each heavier than the issue needs

- A table of its own: the issue forbids it, and the counter's row would then be there twice.
- One write for the receipt and the counter's rows together: a counter that fails would take the receipt with it.
- A count of older alerts and events: a second read for each think (section 2.3).
- Ids of the posts shown: section 2.3. Considered, deferred to the slice that needs them.
- A row for each channel without news: two or three more rows in most thinks, which say what the row of the whole Ward Room says.
- Head hashes, or a fingerprint that is stored: section 2.1.
- A new name for the table: it would be a rewrite and break the older code. Its name says less than it holds; the comment above the schema says so.
- A receipt that may be lost when the think is cancelled, with a note that says so: a stop of the ship and a pause under load cancel this loop as a matter of course, and the wait that prevents the loss is there already (section 2.10).
- Pages in the route: `hours`, `agent_id` and `limit_reached` are enough to ask for a smaller part.

### 2.10 What a cancellation can still skip after the answer

`ProactiveCognitiveLoop.stop` cancels the think that runs and waits for it, at a stop of the ship and when shedding pauses the loop. The ship ends the journal later, and the journal ends without a commit, so an INSERT that waits for one is lost (section 13). With receipts on, the receipt and the counter's rows therefore run in a task that the think owns, and `await_result_task` (BF-1180's shared wait) lets a cancellation through only after both are done. The stop waits that long; the wait has no limit of its own, as the writes have none without a stop. With receipts off the counter is awaited as today.

Read from the return of the model to the end of `_think_for_agent`, with receipts on:

| Statement | What a cancellation there skips | Why that is right |
|---|---|---|
| the end of `handle_intent`, after the model answered | the result | the loop has no answer. The receipt is written and says `failed` and nothing shown, which is what the loop knows |
| `SourceReadings.keep` (AD-1453) | nothing: no await stands between the result and it | |
| `_settle_standing_interest_notices` | the settling of notices | the `finally` gives them back (AD-1228), and she gets them again. The receipt is written, with `thought` |
| `_save_read_positions` | the positions of some channels | their posts are shown again (BF-1174). The receipt is written; a channel whose marker did not move has no row |
| the `finally`: `restore_notices` | nothing: it awaits nothing | |
| the `finally`: the receipt and the counter's rows | nothing (T-1: `test_a_stop_of_the_loop_waits_for_both_records_of_a_think`) | |
| all below the `finally`: the model link's status, the duty's record, trust and episode of a silence, the actions, the gates for repeats, the post, `settle_intended_actions`, `_last_proactive`, the circuit breaker | what comes of the answer | as today. A receipt says what she was given, not what became of her answer |

Two things stay as they are, also with receipts on. The counter's rows of a think that was skipped are written before anybody is asked, outside this wait; a cancellation there can lose them, which AD-1438 accepted. And a process that is killed loses what was not committed.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-7, D-1, T-1 to T-3 and the three generated documents, subject `AD-1454: each proactive think leaves a receipt of what the crew member was shown (#2325)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2325.`

**Generated documents of C1, each once, in this order, after its blocks are applied and the new files are staged; then stage all three:**

1. `PY scripts/gen_config_reference.py`. Expected: one new row, and the changed text of `ward_room_read_positions`.
2. `PY scripts/check_config_facade.py --update-baseline`. Expected: one new field, `field_definitions` 1949 to 1950, `canonical_dump_leaves` 1951 to 1952, and the digests that follow.
3. `PY scripts/check_store_traces.py --write`. Expected: the one sentence of `docs/development/store-trace-report.md` that counts the statements "handed over in a name or by an expression" (section 2.7). The new number is read from R2's tree. No row of its tables and no number under "Counts" changes.

Anything else in one of the three diffs is a stop.

**The lines of `proactive.py` that AD-1453 and this contract both edit.** If a repair of AD-1453 changes one of these lines, only the block named here needs its SEARCH text again.

| Block here | Line of candidate r2 | AD-1453's block | What changes |
|---|---|---|---|
| S-4.1 | `:36`, the import from `context_ages` | S-2.1 | one more name, and one import below it |
| S-4.3 | `:825`, `self._source_readings = SourceReadings()` | S-2.3 (its comment is new in r2) | the comment |
| S-4.7 | `:1585`, `_readings = context_parts.pop(` | S-2.5 | the condition, and two lines below |
| S-4.9 | `:2505`, `_read_at = time.time()` | S-2.7 | the condition |
| S-4.10 | `:2525`, the alerts were read | S-2.8 | the condition |
| S-4.11 | `:2529`, the alerts were not read | S-2.8 (a line that it keeps from AD-1444) | the condition |
| S-4.12 | `:2549`, `rt.event_log.is_open` | S-2.9 | the condition |
| S-4.13 | `:2567`, the events were read | S-2.10 | the condition |
| S-4.14 | `:2571`, the events were not read | S-2.10 (kept from AD-1444) | the condition |
| S-4.15 | `:2714`, the Ward Room was read | S-2.11 | the condition |
| S-4.16 | `:2718`, the Ward Room was not read in full | S-2.11 (kept from AD-1444) | the condition |

S-4.2, S-4.4, S-4.5, S-4.6 and S-4.8 stand on text that AD-1453 does not touch. So does every block of the other files. AD-1453 keeps its readings at `:1671-1673`, straight after the retry loop; no block here stands there, and the receipt of S-4.8 is written later, in the `finally`. This contract uses `SourceReading` with `read_at`, `failed` and `read_up_to`, `ContextSource`, `READINGS_KEY` and `NOT_READ_KEY` of AD-1453.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test outside T-2 and T-3 that needs a change to pass; an import cycle; a change in a generated document that this section does not name.

### S-1: `src/probos/cognitive/journal.py` (7 blocks)

S-1.1, the columns (base `:290-292`).

SEARCH:
```python
_WARD_ROOM_READ_COLUMNS = (
    "at", "agent_id", "channel_id", "outcome", "items", "shown", "left_out", "pushed", "missed", "recovered",
)
```
REPLACE:
```python
_WARD_ROOM_READ_COLUMNS = (
    "at", "agent_id", "channel_id", "outcome", "items", "shown", "left_out", "pushed", "missed", "recovered",
)
# AD-1454 (#2325): what a perception receipt adds to that table, which then holds rows for other sources than the Ward
# Room too: the column, the statement that adds it, and its value in a row that belongs to no receipt. Ids, times, flags
# and one of three words; no text of a post, an alert or an event. ``start`` adds them to a new table and to an older one.
_RECEIPT_COLUMNS: tuple[tuple[str, str, Any], ...] = (
    ("source", "ALTER TABLE ward_room_reads ADD COLUMN source TEXT NOT NULL DEFAULT 'ward_room'", "ward_room"),
    ("cycle_id", "ALTER TABLE ward_room_reads ADD COLUMN cycle_id TEXT NOT NULL DEFAULT ''", ""),
    ("read_at", "ALTER TABLE ward_room_reads ADD COLUMN read_at REAL", None),
    ("read_up_to", "ALTER TABLE ward_room_reads ADD COLUMN read_up_to REAL", None),
    ("read_failed", "ALTER TABLE ward_room_reads ADD COLUMN read_failed INTEGER NOT NULL DEFAULT 0", 0),
    ("at_limit", "ALTER TABLE ward_room_reads ADD COLUMN at_limit INTEGER", None),
)
_RECEIPT_DEFAULTS: dict[str, Any] = {name: default for name, _statement, default in _RECEIPT_COLUMNS}
```

S-1.2, the flag (base `:298-299`).

SEARCH:
```python
    #: AD-1438 (#2311): True once start() has made the ward_room_reads table; without it nothing is written or pruned there.
    _has_ward_room_reads = False
```
REPLACE:
```python
    #: AD-1438 (#2311): True once start() has made the ward_room_reads table; without it nothing is written or pruned there.
    _has_ward_room_reads = False
    #: AD-1454 (#2325): True once that table has the columns of a perception receipt; without them none is written.
    _has_receipt_columns = False
```

S-1.3, the start (base `:384-385`).

SEARCH:
```python
            logger.warning("AD-1438: the ward_room_reads table could not be made; no read is counted", exc_info=True)
```
REPLACE:
```python
            logger.warning("AD-1438: the ward_room_reads table could not be made; no read is counted", exc_info=True)
        await self._add_receipt_columns()
```

S-1.4, the migration (base `:388`).

SEARCH:
```python
    async def _migrate_ad700b(self) -> None:
```
REPLACE:
```python
    async def _add_receipt_columns(self) -> None:
        """AD-1454 (#2325): give ward_room_reads the columns of a perception receipt that it does not have yet.

        A new journal and an older one take the same steps, and ``start`` commits. On a failure the journal goes on
        starting: the read counts of AD-1438 are written as before, and no receipt is.
        """
        self._has_receipt_columns = False
        if not self._has_ward_room_reads:
            return
        try:
            cursor = await self._db.execute("PRAGMA table_info(ward_room_reads)")
            present = {row[1] for row in await cursor.fetchall()}
            for name, statement, _default in _RECEIPT_COLUMNS:
                if name not in present:
                    await self._db.execute(statement)
            self._has_receipt_columns = True
        except Exception:
            logger.warning(
                "AD-1454: ward_room_reads could not take the columns of a receipt; no perception receipt is written",
                exc_info=True,
            )

    async def _migrate_ad700b(self) -> None:
```

S-1.5, the write (base `:783-786`).

SEARCH:
```python
        one_row = "(" + ", ".join("?" * len(_WARD_ROOM_READ_COLUMNS)) + ")"
        head = "INSERT INTO ward_room_reads (" + ", ".join(_WARD_ROOM_READ_COLUMNS) + ") VALUES "
        try:
            values = [row[column] for row in rows for column in _WARD_ROOM_READ_COLUMNS]
```
REPLACE:
```python
        columns: tuple[str, ...] = _WARD_ROOM_READ_COLUMNS
        if self._has_receipt_columns and any(_RECEIPT_DEFAULTS.keys() & row.keys() for row in rows):
            columns += tuple(_RECEIPT_DEFAULTS)  # AD-1454: at least one of the rows belongs to a receipt
            rows = [{**_RECEIPT_DEFAULTS, **row} for row in rows]
        one_row = "(" + ", ".join("?" * len(columns)) + ")"
        head = "INSERT INTO ward_room_reads (" + ", ".join(columns) + ") VALUES "
        try:
            values = [row[column] for row in rows for column in columns]
```

S-1.6, the receipt's write and read (base `:794`).

SEARCH:
```python
    async def get_ward_room_read_totals(self, since: float, until: float) -> list[dict[str, Any]] | None:
```
REPLACE:
```python
    async def record_perception_receipts(self, rows: list[dict[str, Any]]) -> int:
        """AD-1454 (#2325): append one think's receipt, a row for each source, in one statement; returns how many rows
        were written. As ``record_ward_room_reads``, and 0 when the table does not have the columns of a receipt."""
        return await self.record_ward_room_reads(rows) if self._has_receipt_columns else 0

    async def get_perception_rows(
        self, since: float, until: float, *, agent_id: str = "", limit: int = 200,
    ) -> list[dict[str, Any]] | None:
        """AD-1454 (#2325): the rows of ward_room_reads of ``since`` to ``until``, the newest first.

        The rows of one receipt share ``agent_id`` and ``read_at``. A row without a channel is one source, and a row with
        one is a Ward Room channel, from the counter (AD-1438). A row whose ``read_at`` is None belongs to no receipt: a
        think that was skipped, or that ended while receipts were off, or a correction. ``agent_id`` "" means every agent.
        ``limit`` counts rows, so the last receipt can be cut. None without a started journal, without the columns of a
        receipt, or when the SELECT raises (logged at DEBUG).
        """
        if not self._db or not self._has_receipt_columns:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT at, agent_id, cycle_id, outcome, source, channel_id, read_at, read_up_to, read_failed, items,
                          shown, left_out, at_limit, pushed, missed, recovered
                   FROM ward_room_reads
                   WHERE at >= ? AND at < ? AND (? = '' OR agent_id = ?)
                   ORDER BY at DESC, rowid ASC
                   LIMIT ?""",
                (since, until, agent_id, agent_id, limit),
            )
            return [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1454: the perception receipts query failed; they are given as unavailable", exc_info=True)
            return None

    async def get_ward_room_read_totals(self, since: float, until: float) -> list[dict[str, Any]] | None:
```

S-1.7, the totals of #2311 count channels (base `:807-809`).

SEARCH:
```python
                   FROM ward_room_reads
                   WHERE at >= ? AND at < ?
                   GROUP BY agent_id, channel_id
```
REPLACE:
```python
                   FROM ward_room_reads
                   WHERE at >= ? AND at < ? AND channel_id != ''
                   GROUP BY agent_id, channel_id
```

### S-2: `src/probos/cognitive/ward_room_read_shadow.py` (6 blocks)

S-2.1, the import (base `:24`).

SEARCH:
```python
from probos.ward_room.unread import ResponseLog, awaiting_items
```
REPLACE:
```python
from probos.ward_room.unread import MAX_WINDOW_ITEMS, ResponseLog, awaiting_items
```

S-2.2, the row, which the receipts use too (base `:47-50`).

SEARCH:
```python
def _row(at: float, agent_id: str, channel_id: str, outcome: str, **counts: int) -> dict[str, Any]:
    """One row for ``CognitiveJournal.record_ward_room_reads``; a count that is not given is 0."""
    ids = {"at": at, "agent_id": agent_id, "channel_id": channel_id, "outcome": outcome}
    return {**ids, **dict.fromkeys(_COUNTS, 0), **counts}
```
REPLACE:
```python
def read_row(at: float, agent_id: str, channel_id: str, outcome: str, **values: Any) -> dict[str, Any]:
    """One row for ``CognitiveJournal.record_ward_room_reads``; a count that is not given is 0.

    AD-1454: ``values`` can also hold columns of a perception receipt.
    """
    ids = {"at": at, "agent_id": agent_id, "channel_id": channel_id, "outcome": outcome}
    return {**ids, **dict.fromkeys(_COUNTS, 0), **values}
```

S-2.3, the parameter (base `:96-97`).

SEARCH:
```python
        floors: Mapping[str, tuple[float, str]] | None = None,
    ) -> None:
```
REPLACE:
```python
        floors: Mapping[str, tuple[float, str]] | None = None,
        receipt: Mapping[str, Any] | None = None,
    ) -> None:
```

S-2.4, its words (base `:106`).

SEARCH:
```python
        agent was told that nothing older was counted. Neither kind is counted. Any other post still is.
```
REPLACE:
```python
        agent was told that nothing older was counted. Neither kind is counted. Any other post still is.

        ``receipt`` (AD-1454, #2325) holds the columns that the rows of this think's perception receipt share. Each row
        then also says where the marker stands now, and whether the list was full, here or in the gather (``floors``), so
        that older items were not counted. None, and a correction, leave those columns at their defaults.
```

S-2.5, the channel's row (base `:130`).

SEARCH:
```python
                rows.append(_row(now, agent_id, channel_id, outcome, **counts))
```
REPLACE:
```python
                place = {} if receipt is None else {
                    **receipt, "read_up_to": new,
                    "at_limit": int(floor is not None or len(items) >= MAX_WINDOW_ITEMS),
                }
                rows.append(read_row(now, agent_id, channel_id, outcome, **counts, **place))
```

S-2.6, the correction's row (base `:146`).

SEARCH:
```python
            _row(at, agent_id, channel_id, READ_RECOVERY, recovered=count)
```
REPLACE:
```python
            read_row(at, agent_id, channel_id, READ_RECOVERY, recovered=count)
```

### S-3: new file `src/probos/cognitive/perception_receipts.py`

```python
"""AD-1454 (#2325): a receipt of what a crew member's proactive think was given, in the journal's ward_room_reads table.

``ProactiveCognitiveLoop._think_for_agent`` hands over what its gather noted of each source (``SourceReading``, AD-1453)
once the think has ended. ``record`` writes one row for each source: when it was read and up to when, whether the read
failed, how many items were shown, how many were left out, and whether the list was full. The rows of the Ward Room's
channels come from the counter (``WardRoomReadShadow``, AD-1438), which ``record`` gives the columns that they share.

A receipt holds ids, times, counts and flags, and no title, text or author, so that an erase has nothing to take from it.
It does not say that the agent was shown all that was in a source: what stands behind a full list is not counted, and
``at_limit`` says that the list was full. It changes no prompt.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, Final, Protocol

from probos.cognitive.context_ages import ContextSource, SourceReading
from probos.cognitive.ward_room_read_shadow import READ_THOUGHT, read_row

if TYPE_CHECKING:
    from probos.ward_room.unread import ReadUpTo

logger = logging.getLogger(__name__)

#: The context key under which the gather puts the items of a source.
ITEM_KEYS: Final[Mapping[ContextSource, str]] = {
    "ward_room": "ward_room_activity", "alerts": "recent_alerts", "events": "recent_events",
}
#: The most items the gather takes of a source with one list. The Ward Room has a limit for each channel.
LIST_LIMITS: Final[Mapping[ContextSource, int]] = {"alerts": 5, "events": 10}


def _source_values(
    source: ContextSource, reading: SourceReading, context_parts: Mapping[str, Any], read: ReadUpTo | None, *,
    answered: bool,
) -> dict[str, Any]:
    """The columns of one source's row. ``read`` is what was read from the saved positions (BF-1174), or None.

    ``at_limit`` is None where this row cannot say whether the list was full: after a failed read, and for the Ward Room
    without saved positions, where the rows of its channels say what was missed.
    """
    gathered = len(context_parts.get(ITEM_KEYS[source], ()))
    waiting = len(read.left_out) if source == "ward_room" and read is not None else 0
    at_limit: int | None
    if reading.failed:
        at_limit = None
    elif source == "ward_room":
        at_limit = None if read is None else int(bool(read.floors))
    else:
        at_limit = int(gathered >= LIST_LIMITS[source])
    return {
        "source": source,
        "read_up_to": reading.read_up_to,
        "read_failed": int(reading.failed),
        "items": gathered + waiting,
        "shown": gathered if answered else 0,
        "left_out": waiting if answered else 0,
        "at_limit": at_limit,
    }


class ReceiptJournal(Protocol):
    """What the writer needs of the cognitive journal."""

    async def record_perception_receipts(self, rows: list[dict[str, Any]]) -> int:
        """Append the rows; returns how many were kept."""
        ...


class PerceptionReceipts:
    """Writes the receipt of each proactive think."""

    def __init__(self, *, journal: ReceiptJournal, clock: Callable[[], float] = time.time) -> None:
        self._journal = journal
        self._clock = clock
        self._failed = False

    async def record(
        self,
        agent_id: str,
        *,
        readings: Mapping[ContextSource, SourceReading],
        context_parts: Mapping[str, Any],
        read: ReadUpTo | None,
        outcome: str,
        cycle_id: str,
    ) -> dict[str, Any]:
        """Write one row for each of ``readings`` (at least one); returns the columns that the think's rows share.

        ``outcome`` is READ_THOUGHT or READ_FAILED of the counter; a think without an answer was shown nothing. An
        ``Exception`` of the write is contained: the first is logged at WARNING and later ones at DEBUG.
        """
        shared: dict[str, Any] = {"cycle_id": cycle_id, "read_at": next(iter(readings.values())).read_at}
        try:
            now = self._clock()
            answered = outcome == READ_THOUGHT
            rows = [
                read_row(
                    now, agent_id, "", outcome, **shared,
                    **_source_values(source, reading, context_parts, read, answered=answered),
                )
                for source, reading in readings.items()
            ]
            if await self._journal.record_perception_receipts(rows) != len(rows):
                raise RuntimeError("the journal did not keep the rows")
        except Exception:
            log = logger.debug if self._failed else logger.warning
            self._failed = True
            log("AD-1454: the perception receipt of %s was not written; the think goes on", agent_id, exc_info=True)
        return shared
```

### S-4: `src/probos/proactive.py` (16 blocks)

S-4.1, the import (r2 `:36`).

SEARCH:
```python
from probos.cognitive.context_ages import READINGS_KEY, SourceReadings, add_ages  # AD-1444, AD-1453 (#2316)
```
REPLACE:
```python
from probos.cognitive.context_ages import (  # AD-1444, AD-1453 (#2316); AD-1454 (#2325)
    NOT_READ_KEY,
    READINGS_KEY,
    SourceReadings,
    add_ages,
)
from probos.execution.workspace_results import await_result_task  # BF-1180: the shared wait that outlasts a cancel
```

S-4.2, the type (r2 `:84-85`).

SEARCH:
```python
    from probos.cognitive.novelty_gate import NoveltyGate
    from probos.cognitive.standing_interests import StandingInterestService
```
REPLACE:
```python
    from probos.cognitive.novelty_gate import NoveltyGate
    from probos.cognitive.perception_receipts import PerceptionReceipts
    from probos.cognitive.standing_interests import StandingInterestService
```

S-4.3, a comment that would become false (r2 `:825`).

SEARCH:
```python
        self._source_readings = SourceReadings()  # AD-1453 (#2316): empty until a think answers with the ages on
```
REPLACE:
```python
        self._source_readings = SourceReadings()  # AD-1453 (#2316): empty until an answer with ages or receipts on
```

S-4.4, the writer and the one condition (r2 `:879-880`).

SEARCH:
```python
    #: AD-1444 (#2316): give each gathered item its age and note a source that could not be read; False adds neither.
    _context_ages: bool = False
```
REPLACE:
```python
    #: AD-1454 (#2325): writes a receipt of what each think was given; None (the default) writes none.
    _perception_receipts: PerceptionReceipts | None = None

    def set_perception_receipts(self, receipts: PerceptionReceipts | None) -> None:
        """AD-1454: attach the writer of perception receipts (None detaches). Public setter (LoD)."""
        self._perception_receipts = receipts

    @property
    def _notes_readings(self) -> bool:
        """AD-1454: the gather notes when each source was read, for the line of a failed one (AD-1453) or a receipt."""
        return self._context_ages or self._perception_receipts is not None

    #: AD-1444 (#2316): give each gathered item its age and note a source that could not be read; False adds neither.
    _context_ages: bool = False
```

S-4.5, the receipt's step, and the counter's new parameter (r2 `:982-986`).

SEARCH:
```python
    async def _settle_ward_room_reads(
        self, agent: Any, marks: dict[str, float], outcome: str, context_parts: dict[str, Any],
        *, read: ReadUpTo | None = None,
    ) -> None:
```
REPLACE:
```python
    async def _write_receipt(
        self, agent_id: str, readings: dict[Any, Any], context_parts: dict[str, Any], read: ReadUpTo | None, result: Any,
    ) -> dict[str, Any] | None:
        """AD-1454 (#2325): write the receipt of one think; returns the columns that its other rows share.

        None while receipts are off, and for a think whose gather read none of the sources.
        """
        if self._perception_receipts is None or not readings:
            return None
        return await self._perception_receipts.record(
            agent_id, readings=readings, context_parts=context_parts, read=read,
            outcome=READ_THOUGHT if self._was_answered(result) else READ_FAILED,
            cycle_id=result_cycle_id(result),
        )

    async def _record_think(
        self, agent: Any, marks: dict[str, float] | None, readings: dict[Any, Any], context_parts: dict[str, Any],
        read: ReadUpTo | None, result: Any,
    ) -> None:
        """AD-1454 (#2325): the records of a think that has ended: its receipt, then the counter's rows (AD-1438)."""
        receipt = await self._write_receipt(agent.id, readings, context_parts, read, result)
        if marks is not None:  # AD-1438: a think without an answer showed nothing
            await self._settle_ward_room_reads(
                agent, marks, READ_THOUGHT if self._was_answered(result) else READ_FAILED, context_parts,
                read=read, receipt=receipt,
            )

    async def _settle_ward_room_reads(
        self, agent: Any, marks: dict[str, float], outcome: str, context_parts: dict[str, Any],
        *, read: ReadUpTo | None = None, receipt: dict[str, Any] | None = None,
    ) -> None:
```

S-4.6, the counter gets it (r2 `:997`).

SEARCH:
```python
            left_out=told.left_out, not_waiting=told.not_waiting, floors=told.floors,
```
REPLACE:
```python
            left_out=told.left_out, not_waiting=told.not_waiting, floors=told.floors,
            receipt=receipt,  # AD-1454 (#2325): None while receipts are off, and for a think that was skipped
```

S-4.7, the think takes the readings (r2 `:1585`).

SEARCH:
```python
        _readings = context_parts.pop(READINGS_KEY, {}) if self._context_ages else {}
```
REPLACE:
```python
        _readings = context_parts.pop(READINGS_KEY, {}) if self._notes_readings else {}
        if self._notes_readings and not self._context_ages:
            context_parts.pop(NOT_READ_KEY, None)  # AD-1454: noted for the receipt; only the ages tell the agent
```

S-4.8, the end of the think (r2 `:1681-1685`).

SEARCH:
```python
            if _marks is not None:  # AD-1438: a think without an answer showed nothing
                await self._settle_ward_room_reads(
                    agent, _marks, READ_THOUGHT if self._was_answered(result) else READ_FAILED, context_parts,
                    read=_read,
                )
```
REPLACE:
```python
            _records = self._record_think(agent, _marks, _readings, context_parts, _read, result)
            if self._perception_receipts is None:
                await _records
            else:  # AD-1454 (#2325): a stop of this loop waits here until the receipt and the counts are written
                await await_result_task(asyncio.create_task(_records, name="ad1454-think-records"))
```

S-4.9, the time of the readings (r2 `:2505`).

SEARCH:
```python
        _read_at = time.time() if self._context_ages else 0.0
```
REPLACE:
```python
        _read_at = time.time() if self._notes_readings else 0.0
```

S-4.10 (r2 `:2525`).

SEARCH:
```python
                if self._context_ages:  # AD-1453: the alerts were read
```
REPLACE:
```python
                if self._notes_readings:  # AD-1453: the alerts were read
```

S-4.11 (r2 `:2529`).

SEARCH:
```python
                if self._context_ages:  # AD-1444: the alerts were not read
```
REPLACE:
```python
                if self._notes_readings:  # AD-1444: the alerts were not read
```

S-4.12 (r2 `:2549`).

SEARCH:
```python
                if self._context_ages and not rt.event_log.is_open:
```
REPLACE:
```python
                if self._notes_readings and not rt.event_log.is_open:
```

S-4.13 (r2 `:2567`).

SEARCH:
```python
                if self._context_ages:  # AD-1453: the events were read
```
REPLACE:
```python
                if self._notes_readings:  # AD-1453: the events were read
```

S-4.14 (r2 `:2571`).

SEARCH:
```python
                if self._context_ages:  # AD-1444: the events were not read
```
REPLACE:
```python
                if self._notes_readings:  # AD-1444: the events were not read
```

S-4.15 (r2 `:2714`).

SEARCH:
```python
                    if self._context_ages:  # AD-1453: the Ward Room was read; an agent without a department reads none
```
REPLACE:
```python
                    if self._notes_readings:  # AD-1453: the Ward Room was read; an agent without a department reads none
```

S-4.16 (r2 `:2718`).

SEARCH:
```python
                if self._context_ages:  # AD-1444: the Ward Room was not read in full
```
REPLACE:
```python
                if self._notes_readings:  # AD-1444: the Ward Room was not read in full
```

The three lines that write the ages (`# AD-1444: the alerts' ages`, `the events' ages`, `the posts' ages`) stay on `_context_ages`.

### S-5: `src/probos/config.py` (2 blocks)

S-5.1, `off` with receipts on (base `:3283`).

SEARCH:
```python
            "AD-1438: off counts nothing. count records, per think, how many Ward Room posts an agent's read marker "
```
REPLACE:
```python
            "AD-1438: off counts nothing, unless perception_receipts_enabled is on, which needs the counts. "
            "count records, per think, how many Ward Room posts an agent's read marker "
```

S-5.2, the setting (base `:3296-3299`).

SEARCH:
```python
            "one short mark per item and no model call. Off: those sections are unchanged and a failed read leaves no "
            "trace in the prompt."
        ),
    )
```
REPLACE:
```python
            "one short mark per item and no model call. Off: those sections are unchanged and a failed read leaves no "
            "trace in the prompt."
        ),
    )
    perception_receipts_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "AD-1454: when on, each proactive think of a crew member leaves a receipt in the cognitive journal's "
            "ward_room_reads table: for the Ward Room, the bridge alerts and the system events, when each was read, "
            "whether the read failed, and how many items were shown and left out. Ids, times and counts, never text. "
            "Read them at /api/journal/perception-receipts. A receipt is one write per think. Where "
            "ward_room_read_positions is off, this setting also runs that counter, with its reads and its own write. It "
            "adds no model call and changes no prompt."
        ),
    )
```

### S-6: `src/probos/startup/finalize.py` (3 blocks)

S-6.1, the counter with the receipts (r2 `:4564-4565`).

SEARCH:
```python
    if config.proactive_cognitive.ward_room_read_positions not in ("count", "saved"):
        return None
```
REPLACE:
```python
    # AD-1454 (#2325): a perception receipt takes the rows of the channels from this counter, so it is wanted then too.
    wanted = config.proactive_cognitive
    if wanted.ward_room_read_positions not in ("count", "saved") and wanted.perception_receipts_enabled is not True:
        return None
```

S-6.2, the writer (r2 `:4571`).

SEARCH:
```python
    return WardRoomReadShadow(journal=journal, ward_room=runtime.ward_room)
```
REPLACE:
```python
    return WardRoomReadShadow(journal=journal, ward_room=runtime.ward_room)


def _wire_perception_receipts(*, runtime: Any, config: "SystemConfig") -> Any:
    """AD-1454 (#2325): the writer of receipts, when ``proactive_cognitive.perception_receipts_enabled`` is True.

    Needs a real ``CognitiveJournal`` (a mock is not one). Returns None otherwise, and then no receipt is written.
    """
    from probos.cognitive.journal import CognitiveJournal
    from probos.cognitive.perception_receipts import PerceptionReceipts

    if config.proactive_cognitive.perception_receipts_enabled is not True:
        return None
    journal = getattr(runtime, "cognitive_journal", None)
    if not issubclass(type(journal), CognitiveJournal):
        logger.warning("AD-1454: perception receipts are on, but there is no cognitive journal; none are written")
        return None
    logger.info("AD-1454: each proactive think leaves a perception receipt (/api/journal/perception-receipts)")
    return PerceptionReceipts(journal=journal)
```

S-6.3, the loop gets it before it starts (r2 `:4917`).

SEARCH:
```python
        # BF-1174 (#2312): only "saved" reads from the saved position; it does not need the counter to be there.
```
REPLACE:
```python
        # AD-1454 (#2325): None (the default setting) writes no receipt.
        proactive_loop.set_perception_receipts(_wire_perception_receipts(runtime=runtime, config=config))
        # BF-1174 (#2312): only "saved" reads from the saved position; it does not need the counter to be there.
```

### S-7: `src/probos/routers/journal.py` (2 blocks)

S-7.1, the mode in the report of #2311 (base `:96-97`).

SEARCH:
```python
    passed more of them is undercounted. ``mode`` is the setting now: ``off`` adds no count, so zeros under it mean
    nothing. Rows made before it was turned off stay in the journal until it prunes them as usual, but only the rows it
```
REPLACE:
```python
    passed more of them is undercounted. ``mode`` is the setting now: ``off`` adds no count unless perception receipts
    are on (AD-1454), so zeros under it mean nothing without them. Rows made before it was turned off stay in the
    journal until it prunes them as usual, but only the rows it
```

S-7.2, the route (base `:122`).

SEARCH:
```python
@router.get("/crew-attention")
```
REPLACE:
```python
@router.get("/perception-receipts")
async def journal_perception_receipts(
    hours: int = Query(24, ge=1, le=MAX_WINDOW_HOURS),
    agent_id: str = Query("", max_length=200),
    limit: int = Query(200, ge=1, le=1000),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1454 (#2325): what each proactive think of the last ``hours`` (1 to 168, default 24) was given, newest first.

    In ``receipts`` a think has one row for each source that was read (``source``, an empty ``channel_id``) and one for
    each Ward Room channel with posts that waited. ``read_up_to`` of a source is its last reading without an error, and of
    a channel where the read marker stands; ``missed`` says what that marker passed unshown. ``at_limit`` is 1 when the
    list was full, so that older items may stand behind it, and null when the row cannot say. ``cycle_id`` is the
    ``correlation_id`` of the journal's model calls.

    ``without_receipt`` holds the counter's other rows, which are no receipts: of a think that was skipped or that ended
    while receipts were off, and corrections (``recovery``), whose ``recovered`` takes misses back at the time of the row
    that recorded them. The channel rows of both parts, summed per agent and channel, are the numbers of
    /ward-room-reads for the same window, as long as ``limit_reached`` is False: ``limit`` counts the rows of both parts,
    and True means that older ones may be missing.

    ``enabled`` is the setting now. ``available`` is False without a started journal, without the columns of a receipt,
    or when the read raises.
    """
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    rows = await journal.get_perception_rows(since, until, agent_id=agent_id, limit=limit) if journal else None
    found = rows or []
    return {
        "hours": hours,
        "window": {"since": since, "until": until},
        "enabled": runtime.config.proactive_cognitive.perception_receipts_enabled,
        "available": rows is not None,
        "limit_reached": len(found) >= limit,
        "receipts": [row for row in found if row["read_at"] is not None],
        "without_receipt": [row for row in found if row["read_at"] is None],
    }


@router.get("/crew-attention")
```

### D-1: `docs/development/config-profiles.yaml` (4 blocks, by hand)

D-1.1 (base `:15-17`).

SEARCH:
```yaml
  measured_at_commit: AD-1444 (issue 2316) adds proactive_cognitive.context_ages_enabled, off by
    default and armed nowhere, to the counts of AD-1443 (issue 2320); every other count is unchanged
    (that entry measured 470, 250, 220, 85 and 165)
```
REPLACE:
```yaml
  measured_at_commit: AD-1454 (issue 2325) adds proactive_cognitive.perception_receipts_enabled, off
    by default and armed nowhere, to the counts of AD-1444 (issue 2316); every other count is unchanged
    (that entry measured 471, 251, 220, 85 and 166)
```

D-1.2 (base `:21-22`).

SEARCH:
```yaml
  boolean_fields_reachable: 471
  default_false: 251
```
REPLACE:
```yaml
  boolean_fields_reachable: 472
  default_false: 252
```

D-1.3 (base `:25`).

SEARCH:
```yaml
  default_false_never_armed: 166
```
REPLACE:
```yaml
  default_false_never_armed: 167
```

D-1.4 (base `:182-187`, after the row of `proactive_cognitive.context_ages_enabled`).

SEARCH:
```yaml
    tests/test_ad1444_context_ages.py shows that the sections are unchanged while it is off and that
    the ages and the line for a failed source reach both prompts while it is on.
  external_dependency: null
  requires:
  - proactive_cognitive.enabled
  conflicts_with: []
```
REPLACE:
```yaml
    tests/test_ad1444_context_ages.py shows that the sections are unchanged while it is off and that
    the ages and the line for a failed source reach both prompts while it is on.
  external_dependency: null
  requires:
  - proactive_cognitive.enabled
  conflicts_with: []
- path: proactive_cognitive.perception_receipts_enabled
  kind: consent-gate
  profiles: []
  evidence_to_promote: Not promotable by a test. Arming it keeps a record of what each crew member was
    shown in each proactive think. That is one write for each think and, where
    ward_room_read_positions is off, the reads and the write of that counter too. Whether the record
    is worth its size on the running ship is for the Captain, who reads it on issue 2325.
    tests/test_ad1454_perception_receipts.py shows that nothing is written and no prompt changes while
    it is off, and what each think leaves while it is on.
  external_dependency: null
  requires:
  - proactive_cognitive.enabled
  conflicts_with: []
```

### T-1: new file `tests/test_ad1454_perception_receipts.py`

```python
"""AD-1454 (#2325): each proactive think leaves a receipt of what the crew member was shown, and no text in it.

Real objects: WardRoomService, CognitiveJournal, ProactiveCognitiveLoop, BridgeAlertService, EventLog, the counter of
AD-1438 and the journal's routes. The ship, its clock and its stand-in runtime are those of
tests/test_ad1438_ward_room_read_shadow.py, stocked by tests/test_ad1444_context_ages.py with one post, one alert and one
event of known ages. The agent records what it is given and answers; no model runs and nothing sleeps.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import aiosqlite
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from pydantic import ValidationError

from probos.cognitive import journal as journal_module
from probos.cognitive.journal import CognitiveJournal
from probos.config import ProactiveCognitiveConfig, SystemConfig
from probos.proactive import ProactiveCognitiveLoop
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.startup import finalize as finalize_module
from probos.ward_room.unread import MAX_WINDOW_ITEMS
from tests.test_ad1438_ward_room_read_shadow import (
    AGENT,
    DEPARTMENT,
    START,
    Agent,
    Ship,
    _get,
    _journal_row,
    _vessel,
    answer,
    one_slot_agent,
    open_ship,
)
from tests.test_ad1444_context_ages import EVENT_AGE, POST_AGE, _break, _prompts, _stocked_ship
from tests.test_bf925_event_log_window import _write_at

WRITER = "probos.cognitive.perception_receipts"
#: What the columns of a receipt hold in a row that belongs to none.
NO_RECEIPT = {
    "source": "ward_room", "cycle_id": "", "read_at": None, "read_up_to": None, "read_failed": 0, "at_limit": None,
}
COUNTS = ("items", "shown", "left_out", "pushed", "missed", "recovered")
COUNTER_INSERT = (
    "INSERT INTO ward_room_reads (at, agent_id, channel_id, outcome, items, shown, left_out, pushed, missed, recovered) "
    "VALUES ("
)


def _turn_on(ship: Ship) -> None:
    """Attach the writer. Imported late, so that a tree without the change fails case by case."""
    from probos.cognitive.perception_receipts import PerceptionReceipts

    ship.loop.set_perception_receipts(PerceptionReceipts(journal=ship.journal, clock=ship.clock))


@asynccontextmanager
async def _ship(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, on: bool = True, saved: bool = False, ages: bool = False,
) -> AsyncIterator[Ship]:
    """The stocked ship with the counter on, an agent that records its contexts, and, with ``on``, the receipts."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=ages) as (ship, _llm):
        ship.agent = Agent()
        ship.loop.set_ward_room_read_shadow(ship.shadow)
        ship.loop.set_read_from_saved_position(saved)
        if on:
            _turn_on(ship)
        yield ship


def _answer_of_cycle(cycle_id: str) -> SimpleNamespace:
    reply = answer()
    reply.metadata = {"correlation_id": cycle_id}
    return reply


async def _rows(ship: Ship) -> list[dict[str, Any]]:
    cursor = await ship.journal._db.execute("SELECT * FROM ward_room_reads ORDER BY rowid")
    return [dict(row) for row in await cursor.fetchall()]


def _sources(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The rows of whole sources, by source."""
    return {row["source"]: row for row in rows if not row["channel_id"]}


async def _receipts(vessel: SimpleNamespace, query: str = "") -> Response:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: vessel
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.get("/api/journal/perception-receipts" + query)


def _report_from(body: dict[str, Any]) -> dict[tuple[str, str], dict[str, int]]:
    """#2311's numbers for each agent and channel, from one answer of the receipts' route and nothing else."""
    sums: dict[tuple[str, str], dict[str, int]] = {}
    for row in body["receipts"] + body["without_receipt"]:
        if row["channel_id"]:
            found = sums.setdefault((row["agent_id"], row["channel_id"]), dict.fromkeys((*COUNTS, "missed_no_think"), 0))
            for name in COUNTS:
                found[name] += row[name]
            found["missed_no_think"] += 0 if row["outcome"] == "thought" else row["missed"]
    return {key: {**found, "never_shown": max(0, found["missed"] - found["recovered"])} for key, found in sums.items()}


async def _statements(ship: Ship) -> dict[str, Counter[str]]:
    """One think: its statements by their first word, in the journal, the Ward Room and the event log."""
    stores = {"journal": ship.journal, "ward_room": ship.ward_room, "event_log": ship.runtime.event_log}
    sent: dict[str, list[str]] = {name: [] for name in stores}
    for name, store in stores.items():
        await store._db.set_trace_callback(sent[name].append)
    await ship.think()
    return {name: Counter(text.split()[0] for text in texts) for name, texts in sent.items()}


async def _committed(tmp_path: Path) -> list[dict[str, Any]]:
    """The rows that a second connection to the journal's file sees: what was committed."""
    async with aiosqlite.connect(tmp_path / "cognitive_journal.db") as other:
        other.row_factory = aiosqlite.Row
        cursor = await other.execute("SELECT * FROM ward_room_reads ORDER BY rowid")
        return [dict(row) for row in await cursor.fetchall()]


@pytest.mark.parametrize(("saved", "at_limit", "marker_age"), [
    pytest.param(False, None, 0.0, id="one-cooldown-back"),
    pytest.param(True, 0, POST_AGE, id="from-the-saved-position"),
])
async def test_a_think_writes_one_row_for_each_source_and_channel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, saved: bool, at_limit: int | None, marker_age: float,
) -> None:
    """Every column. The marker stands at the post that was read, or, without saved positions, at the time of the read."""
    async with _ship(tmp_path, monkeypatch, saved=saved) as ship:
        ship.agent.answers = [_answer_of_cycle("cycle-1")]
        read_at = ship.clock.now
        await ship.think()

        def row(source: str, channel_id: str, read_up_to: float, limit: int | None) -> dict[str, Any]:
            return {
                "at": read_at, "agent_id": AGENT, "channel_id": channel_id, "outcome": "thought", "items": 1, "shown": 1,
                "left_out": 0, "pushed": 0, "missed": 0, "recovered": 0, "source": source, "cycle_id": "cycle-1",
                "read_at": read_at, "read_up_to": read_up_to, "read_failed": 0, "at_limit": limit,
            }

        assert await _rows(ship) == [
            row("alerts", "", read_at, 0),
            row("events", "", read_at, 0),
            row("ward_room", "", read_at, at_limit),
            row("ward_room", ship.channels[DEPARTMENT].id, read_at - marker_age, 0),
        ]


async def test_a_receipt_says_what_was_left_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """13 posts, 12 alerts and 12 events. The numbers of alerts and events shown are the gather's own limits."""
    async with _ship(tmp_path, monkeypatch, saved=True) as ship:
        for number in range(12):
            await ship.thread(DEPARTMENT, f"T{number}")
        alerts = ship.runtime.bridge_alerts
        for _ in range(11):
            alerts._record(alerts.get_recent_alerts()[0])
            await _write_at(ship.runtime.event_log, ship.clock.now - EVENT_AGE)
        await ship.think()
        found = {
            (row["source"], bool(row["channel_id"])):
                (row["items"], row["shown"], row["left_out"], row["missed"], row["at_limit"])
            for row in await _rows(ship)
        }
        assert found == {
            ("alerts", False): (5, 5, 0, 0, 1),
            ("events", False): (10, 10, 0, 0, 1),
            ("ward_room", False): (13, 5, 8, 0, 0),
            ("ward_room", True): (13, 5, 8, 0, 0),
        }


@pytest.mark.parametrize(("saved", "shortened", "whole"), [
    pytest.param(False, False, None, id="one-cooldown-back"),
    pytest.param(True, False, 1, id="from-the-saved-position"),
    pytest.param(True, True, 1, id="shortened-during-the-think"),
])
async def test_a_channel_with_more_than_one_list_holds_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, saved: bool, shortened: bool, whole: int | None,
) -> None:
    """At most the newest 500 items of a channel are listed, and what stands behind them is not counted. In the last case
    retention takes ten of them during the think, so the counter's own list, made after it, is no longer full."""
    async with _ship(tmp_path, monkeypatch, saved=saved) as ship:
        made = await ship.fill(DEPARTMENT, MAX_WINDOW_ITEMS + 3)
        old = made[10:20]
        store = ship.ward_room._db
        await store.execute(f"UPDATE threads SET pinned = 1 WHERE id NOT IN ({', '.join('?' * len(old))})", old)
        await store.commit()

        async def _retention() -> None:
            pruned = await ship.ward_room.prune_old_threads(retention_days=0)
            assert set(pruned["pruned_thread_ids"]) == set(old), "premise: ten listed threads are deleted"

        if shortened:
            ship.agent.during = _retention
        await ship.think()
        limits = {bool(row["channel_id"]): row["at_limit"] for row in await _rows(ship) if row["source"] == "ward_room"}
        assert limits == {False: whole, True: 1}


@pytest.mark.parametrize(("source", "how"), [
    pytest.param("alerts", "alerts", id="alerts"),
    pytest.param("events", "events", id="events"),
    pytest.param("ward_room", "ward-room", id="ward-room"),
    pytest.param("events", "stopped", id="events-not-open"),
])
async def test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str, how: str,
) -> None:
    async with _ship(tmp_path, monkeypatch) as ship:
        read_at = ship.clock.now
        await ship.think()
        before = len(await _rows(ship))
        now = ship.clock.now = read_at + 600
        if how == "stopped":
            await ship.runtime.event_log.stop()
        else:
            _break(ship, monkeypatch, how)
        await ship.think()
        found = _sources((await _rows(ship))[before:])
        good = {"alerts": (0, now, 0), "events": (0, now, 0), "ward_room": (0, now, None)}
        assert {name: (row["read_failed"], row["read_up_to"], row["at_limit"]) for name, row in found.items()} == {
            **good, source: (1, read_at, None),
        }


async def test_a_source_that_was_never_read_without_an_error_has_no_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _ship(tmp_path, monkeypatch) as ship:
        _break(ship, monkeypatch, "alerts")
        await ship.think()
        row = _sources(await _rows(ship))["alerts"]
        assert (row["read_failed"], row["read_up_to"]) == (1, None)


@pytest.mark.parametrize("ending", ["no-answer", "raises"])
async def test_a_think_without_an_answer_was_shown_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ending: str,
) -> None:
    """Eight posts wait, five are gathered. Nothing was shown and nobody was told of the other three."""
    async with _ship(tmp_path, monkeypatch, saved=True) as ship:
        for number in range(7):
            await ship.thread(DEPARTMENT, f"T{number}")
        if ending == "raises":
            ship.agent.answers = [ValueError("the think broke")]
            with pytest.raises(ValueError):
                await ship.think()
        else:
            ship.agent.answers = [answer("", success=False)]
            await ship.think()
        rows = await _rows(ship)
        assert {(row["outcome"], row["cycle_id"]) for row in rows} == {("failed", "")}
        assert {name: (row["items"], row["shown"], row["left_out"]) for name, row in _sources(rows).items()} == {
            "alerts": (1, 0, 0), "events": (1, 0, 0), "ward_room": (8, 0, 0),
        }
        assert len(rows) == 3, "premise: no marker moved, so the counter has nothing to say"


async def test_a_think_that_is_skipped_has_no_receipt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nobody was asked. The counter's row, for the marker that moved in the gather, stays what it was."""
    async with _ship(tmp_path, monkeypatch) as ship:
        ship.make_idle()
        await ship.think()
        (row,) = await _rows(ship)
        assert row["outcome"] == "skipped" and {name: row[name] for name in NO_RECEIPT} == NO_RECEIPT
        body = (await _receipts(_vessel(ship))).json()
        assert body["receipts"] == [] and [found["outcome"] for found in body["without_receipt"]] == ["skipped"]


async def test_a_source_that_is_not_read_has_no_row(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A ship without bridge alerts, and an agent without a department, for whom the Ward Room is not read."""
    async with _ship(tmp_path, monkeypatch) as ship:
        ship.runtime.bridge_alerts = None
        ship.runtime.ontology.get_agent_department = lambda _type: None
        monkeypatch.setattr("probos.cognitive.standing_orders.get_department", lambda _type: None)
        await ship.think()
        assert [row["source"] for row in await _rows(ship)] == ["events"]


@pytest.mark.parametrize("broken", ["nothing", "alerts", "events", "ward-room"])
async def test_on_the_agent_gets_what_it_gets_when_off(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: str,
) -> None:
    """Two thinks at one time, first off and then on: the same context, and the same two prompts from it."""
    async with _ship(tmp_path, monkeypatch, on=False) as ship:
        if broken != "nothing":
            _break(ship, monkeypatch, broken)
        now = ship.clock.now
        await ship.think()
        _turn_on(ship)
        ship.clock.now = now
        await ship.think()
        off, on = ship.agent.contexts
        assert on == off
        ship.agent, _llm = one_slot_agent()
        await _prompts(ship, off)  # the first rendering may note things in the agent's working memory
        assert await _prompts(ship, on) == await _prompts(ship, off)


async def test_off_the_counter_writes_the_statement_of_today(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _ship(tmp_path, monkeypatch, on=False) as ship:
        sent: list[str] = []
        await ship.journal._db.set_trace_callback(sent.append)
        await ship.think()
        (statement,) = [text for text in sent if text.startswith("INSERT")]
        assert statement.startswith(COUNTER_INSERT)


async def test_the_receipt_itself_adds_one_write_and_no_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The counter runs in both arms, so the difference is the receipt alone."""
    counts: list[dict[str, Counter[str]]] = []
    for on in (False, True):
        folder = tmp_path / str(on)
        folder.mkdir()
        async with _ship(folder, monkeypatch, on=on) as ship:
            counts.append(await _statements(ship))
    off, on_counts = counts
    assert off["ward_room"] and off["event_log"], "premise: both were read"
    assert (on_counts["ward_room"], on_counts["event_log"]) == (off["ward_room"], off["event_log"])
    assert on_counts["journal"]["INSERT"] - off["journal"]["INSERT"] == 1
    assert on_counts["journal"]["SELECT"] == off["journal"]["SELECT"]


async def test_the_one_setting_also_brings_the_counters_reads_and_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The startup's own wiring, with ``ward_room_read_positions`` off in both arms: the whole difference of the setting.
    The counter reads the positions twice and lists each channel whose marker moved (that statement begins with WITH)."""
    counts: list[dict[str, Counter[str]]] = []
    moved = 0
    for on in (False, True):
        folder = tmp_path / str(on)
        folder.mkdir()
        async with _ship(folder, monkeypatch, on=False) as ship:
            config = SystemConfig()
            if on:
                config.proactive_cognitive.perception_receipts_enabled = True
            vessel = _vessel(ship, config=config)
            ship.loop.set_perception_receipts(finalize_module._wire_perception_receipts(runtime=vessel, config=config))
            ship.loop.set_ward_room_read_shadow(finalize_module._wire_ward_room_read_shadow(runtime=vessel, config=config))
            before = await ship.ward_room.get_last_seen(AGENT)
            counts.append(await _statements(ship))
            after = await ship.ward_room.get_last_seen(AGENT)
            moved = sum(after[channel_id] > before[channel_id] for channel_id in before)
    off, on_counts = counts
    assert moved and off["ward_room"] and off["event_log"], "premise: both were read, and a marker moved"
    assert off["journal"] == Counter()
    assert on_counts["journal"] == Counter(BEGIN=2, INSERT=2, COMMIT=2)
    assert on_counts["ward_room"] - off["ward_room"] == Counter(SELECT=2, WITH=moved)
    assert on_counts["event_log"] == off["event_log"]


async def test_with_the_ages_on_the_line_for_a_failed_source_stays(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _ship(tmp_path, monkeypatch, ages=True) as ship:
        _break(ship, monkeypatch, "alerts")
        await ship.think()
        (context,) = ship.agent.contexts
        assert context["sources_not_read"] == {"alerts": "none since the ship started"}
        assert _sources(await _rows(ship))["alerts"]["read_failed"] == 1


@pytest.mark.parametrize(("case", "expected"), [
    pytest.param("answered", (8, 8, []), id="answered"),
    pytest.param("skipped", (13, 0, ["skipped"]), id="skipped"),
    pytest.param("shown-later", (8, 13, ["recovery"]), id="shown-later"),
])
async def test_the_count_of_missed_posts_comes_from_the_receipts_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, expected: tuple[int, int, list[str]],
) -> None:
    """#2311's report with its own setting off, and the same numbers from one answer of the receipts' route alone.

    13 posts wait. A think that answers is shown five. A skipped one is shown none. In the last case the first think
    fails, and the next one is shown five of its misses. ``expected``: the posts never shown, the misses that stand in
    receipts, and the outcomes of the rows that belong to none.
    """
    async with _ship(tmp_path, monkeypatch) as ship:
        config = SystemConfig()
        config.proactive_cognitive.perception_receipts_enabled = True
        assert config.proactive_cognitive.ward_room_read_positions == "off"
        vessel = _vessel(ship, config=config)
        counter = finalize_module._wire_ward_room_read_shadow(runtime=vessel, config=config)
        counter._clock = ship.clock
        ship.loop.set_ward_room_read_shadow(counter)
        for number in range(12):
            await ship.thread(DEPARTMENT, f"T{number}")
        if case == "skipped":
            ship.make_idle()
        elif case == "shown-later":
            ship.agent.answers = [answer("", success=False)]
            await ship.think()
        await ship.think()
        report = (await _get(vessel)).json()
        body = (await _receipts(vessel)).json()
        assert [(row["channel"], row["items"]) for row in report["channels"]] == [(DEPARTMENT, 13)]
        assert _report_from(body) == {
            (row["agent_id"], row["channel_id"]): {name: row[name] for name in (*COUNTS, "missed_no_think", "never_shown")}
            for row in report["channels"]
        }
        assert body["limit_reached"] is False
        in_receipts = sum(row["missed"] for row in body["receipts"])
        others = [row["outcome"] for row in body["without_receipt"]]
        assert (report["never_shown"], in_receipts, others) == expected


async def test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Captain's own erase, after a think that was shown the thread, an alert and an event."""
    async with _ship(tmp_path, monkeypatch) as ship:
        made = await ship.thread(DEPARTMENT, "Heliotrope", author="zenobia")
        await ship.think()
        assert "Heliotrope" in repr(ship.agent.contexts), "premise: it was shown"
        ship.ward_room._threads._archive_dir = tmp_path / "archive"
        report = await ship.ward_room.erase_record("thread", made.id)
        assert report is not None and report.threads == 1, "premise: it was erased"
        rows = await _rows(ship)
        assert set(_sources(rows)) == {"alerts", "events", "ward_room"}
        kept = repr(rows)
        for word in (made.id, "Heliotrope", "zenobia", "Relay", "peer", "Trust drop", "trust_network", "backdated"):
            assert word not in kept


async def _columns(journal: CognitiveJournal) -> list[tuple[Any, ...]]:
    """Name, type, not-null and default of each column, in table order."""
    cursor = await journal._db.execute("PRAGMA table_info(ward_room_reads)")
    return [tuple(row)[1:5] for row in await cursor.fetchall()]


@pytest.mark.parametrize("had", [pytest.param(0, id="none-of-the-columns"), pytest.param(2, id="two-of-the-columns")])
async def test_an_older_journal_gains_the_columns_and_keeps_its_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, had: int,
) -> None:
    """The older journal has the table of AD-1438 and one row, or its first start with the change failed at the third
    column. It is started twice, and then looks like a new one."""
    older = CognitiveJournal(db_path=str(tmp_path / "older.db"))
    fresh = CognitiveJournal(db_path=str(tmp_path / "fresh.db"))
    try:
        with monkeypatch.context() as patched:
            begun = journal_module._RECEIPT_COLUMNS[:had]
            broken = (("broken", "NOT A STATEMENT", ""),) if had else ()
            patched.setattr(journal_module, "_RECEIPT_COLUMNS", begun + broken)
            await older.start()
            names = [column[0] for column in await _columns(older)]
            assert names == [
                *journal_module._WARD_ROOM_READ_COLUMNS, *(column[0] for column in begun),
            ], "premise: the table as it was"
            assert await older.record_ward_room_reads([_journal_row(START)]) == 1
        for _ in range(2):
            await older.stop()
            await older.start()
        await fresh.start()
        assert await _columns(older) == await _columns(fresh)
        cursor = await older._db.execute("SELECT * FROM ward_room_reads")
        (row,) = [dict(found) for found in await cursor.fetchall()]
        assert row == {**_journal_row(START), **NO_RECEIPT}
        assert [found["read_at"] for found in await older.get_perception_rows(0.0, START + 1)] == [None]
    finally:
        await older.stop()
        await fresh.stop()


async def test_without_the_columns_the_counter_goes_on_and_no_receipt_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(journal_module, "_RECEIPT_COLUMNS", (("source", "NOT A STATEMENT", ""),))
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    row = {**_journal_row(START), "read_at": START}
    try:
        with caplog.at_level(logging.WARNING, logger=journal_module.__name__):
            await journal.start()
        assert [record.getMessage()[:7] for record in caplog.records if record.name == journal_module.__name__] == [
            "AD-1454",
        ]
        assert await journal.record_perception_receipts([row]) == 0
        assert await journal.record_ward_room_reads([row]) == 1
        assert await journal.get_perception_rows(0.0, START + 1) is None
    finally:
        await journal.stop()


@pytest.mark.parametrize("failure", ["raises", "kept-nothing"])
async def test_a_receipt_that_cannot_be_written_changes_no_think_and_warns_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failure: str,
) -> None:
    """The counter's row of the first think is still written, with the time of its read."""
    async with _ship(tmp_path, monkeypatch) as ship:
        broken = AsyncMock(side_effect=RuntimeError("no store")) if failure == "raises" else AsyncMock(return_value=0)
        monkeypatch.setattr(ship.journal, "record_perception_receipts", broken)
        first = ship.clock.now
        with caplog.at_level(logging.DEBUG, logger=WRITER):
            for _ in range(2):
                await ship.think()
        assert len(ship.agent.contexts) == 2
        assert [record.levelno for record in caplog.records if record.name == WRITER] == [logging.WARNING, logging.DEBUG]
        assert [row["read_at"] for row in await _rows(ship)] == [first]


@pytest.mark.parametrize(("on", "held"), [
    pytest.param(True, 1, id="the-receipt"),
    pytest.param(True, 2, id="the-channel-rows"),
    pytest.param(False, 1, id="off"),
])
async def test_a_stop_of_the_loop_waits_for_both_records_of_a_think(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, on: bool, held: int,
) -> None:
    """The loop is stopped after an answer, between the INSERT of one record and its commit (the first is the receipt's,
    the second the counter's). With receipts on, both are committed before the think ends as cancelled. Off, there is the
    counter alone, and the stop does not wait for it, as before this change."""
    async with _ship(tmp_path, monkeypatch, on=on) as ship:
        reached, go = asyncio.Event(), asyncio.Event()
        commit = ship.journal._db.commit
        commits: list[int] = []

        async def _held_commit() -> None:
            commits.append(len(commits) + 1)
            if len(commits) == held:
                reached.set()
                await go.wait()
            await commit()

        monkeypatch.setattr(ship.journal._db, "commit", _held_commit)
        task = ship.loop._task = asyncio.create_task(ship.think())
        stop: asyncio.Task[None] | None = None
        try:
            await asyncio.wait_for(reached.wait(), 30)
            stop = asyncio.create_task(ship.loop.stop())
            for _ in range(20):  # the cancellation lands while the commit waits
                await asyncio.sleep(0)
            assert stop.done() is not on
        finally:
            go.set()
            await (stop or asyncio.create_task(ship.loop.stop()))
        assert task.cancelled(), "the cancellation still ends the think"
        assert len(ship.agent.contexts) == 1, "premise: cancelled after the one answer"
        kept = [(row["source"], bool(row["channel_id"]), row["read_at"] is not None) for row in await _committed(tmp_path)]
        assert kept == ([
            ("alerts", False, True), ("events", False, True), ("ward_room", False, True), ("ward_room", True, True),
        ] if on else [])


async def test_the_captain_reads_the_receipts_newest_first(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _ship(tmp_path, monkeypatch) as ship:
        for number in range(2):
            ship.agent.answers.append(_answer_of_cycle(f"cycle-{number}"))
            await ship.think()
        vessel = _vessel(ship)
        vessel.config.proactive_cognitive.perception_receipts_enabled = True
        body = (await _receipts(vessel, "?hours=1")).json()
        assert (body["enabled"], body["available"], body["hours"]) == (True, True, 1)
        assert (body["limit_reached"], body["without_receipt"]) == (False, [])
        assert [(row["cycle_id"], row["source"], row["channel_id"]) for row in body["receipts"]] == [
            ("cycle-1", "alerts", ""), ("cycle-1", "events", ""), ("cycle-1", "ward_room", ""),
            ("cycle-0", "alerts", ""), ("cycle-0", "events", ""), ("cycle-0", "ward_room", ""),
            ("cycle-0", "ward_room", ship.channels[DEPARTMENT].id),
        ]
        cut = (await _receipts(vessel, "?limit=1")).json()
        assert (len(cut["receipts"]), cut["limit_reached"]) == (1, True)
        assert (await _receipts(vessel, "?agent_id=nobody")).json()["receipts"] == []


@pytest.mark.parametrize("case", ["no-journal", "the-query-fails"])
async def test_the_route_says_when_it_has_no_receipts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, case: str,
) -> None:
    """The query fails because the table is gone; the log then says what the caller gets instead."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        if case == "the-query-fails":
            await ship.journal._db.execute("DROP TABLE ward_room_reads")
        vessel = _vessel(ship, **({"cognitive_journal": None} if case == "no-journal" else {}))
        with caplog.at_level(logging.DEBUG, logger=journal_module.__name__):
            body = (await _receipts(vessel)).json()
    assert (body["available"], body["enabled"], body["limit_reached"]) == (False, False, False)
    assert (body["receipts"], body["without_receipt"]) == ([], [])
    told = [record.getMessage() for record in caplog.records if record.getMessage().startswith("AD-1454")]
    assert ["given as unavailable" in text for text in told] == ([True] if case == "the-query-fails" else [])


@pytest.mark.parametrize("query", ["?hours=0", "?hours=169", "?limit=0", "?limit=1001"])
async def test_the_route_refuses_a_value_out_of_range(query: str) -> None:
    assert (await _receipts(SimpleNamespace(), query)).status_code == 422


async def test_a_receipt_stays_small(tmp_path: Path) -> None:
    """The average growth of a real database file over 1,000 receipts of three rows, with ids of the usual length."""
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))

    async def _size() -> int:
        pages = await (await journal._db.execute("PRAGMA page_count")).fetchone()
        page = await (await journal._db.execute("PRAGMA page_size")).fetchone()
        return int(pages[0]) * int(page[0])

    await journal.start()
    try:
        before = await _size()
        for batch in range(10):
            rows = [
                {
                    **_journal_row(at), "agent_id": "a" * 30, "channel_id": "", "items": 7, "shown": 5, "left_out": 2,
                    "source": source, "cycle_id": "c" * 12, "read_at": at, "read_up_to": at, "at_limit": 0,
                }
                for at in (START + batch * 100 + number for number in range(100))
                for source in ("alerts", "events", "ward_room")
            ]
            assert await journal.record_perception_receipts(rows) == 300
        cursor = await journal._db.execute("SELECT COUNT(*) FROM (SELECT DISTINCT agent_id, read_at FROM ward_room_reads)")
        assert (await cursor.fetchone())[0] == 1000, "premise: 1,000 receipts"
        grown = (await _size() - before) / 1000
        assert 0 < grown <= 600, f"{grown} bytes for each receipt"
    finally:
        await journal.stop()


def test_the_setting_is_off_and_takes_only_a_boolean() -> None:
    assert ProactiveCognitiveConfig().perception_receipts_enabled is False
    for value in (1, "yes", None):
        with pytest.raises(ValidationError):
            ProactiveCognitiveConfig(perception_receipts_enabled=value)


@pytest.mark.parametrize("case", ["off", "on", "on-without-a-journal"])
async def test_the_wiring_needs_the_setting_and_a_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """The writer and the counter come together, with the counter's own setting off."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        config = SystemConfig()
        if case != "off":
            config.proactive_cognitive.perception_receipts_enabled = True
        vessel = _vessel(ship, config=config, **({"cognitive_journal": None} if "without" in case else {}))
        writer = finalize_module._wire_perception_receipts(runtime=vessel, config=config)
        counter = finalize_module._wire_ward_room_read_shadow(runtime=vessel, config=config)
        assert (writer is not None, counter is not None) == (case == "on", case == "on")


def test_startup_hands_the_writer_to_the_loop_before_it_starts() -> None:
    loop = ProactiveCognitiveLoop()
    assert loop._perception_receipts is None
    writer = SimpleNamespace()
    loop.set_perception_receipts(writer)
    assert loop._perception_receipts is writer
    source = inspect.getsource(finalize_module.finalize_startup)
    calls = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Call)]
    given = [node for node in calls if getattr(node.func, "attr", None) == "set_perception_receipts"]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    assert len(given) == 1 and given[0].lineno < starts[0].lineno
    assert ast.unparse(given[0].args[0]) == "_wire_perception_receipts(runtime=runtime, config=config)"
```

### T-2: `tests/test_ad1270e1_config_facade.py` (1 block)

Base `:1623`.

SEARCH:
```python
    assert counts["field_definitions"] == 1949  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1454 (#2325) adds ProactiveCognitiveConfig.perception_receipts_enabled (1949 -> 1950).
    assert counts["field_definitions"] == 1950  # AD-1206 intentionally adds github_repository.
```

### T-3: `tests/test_ad1152_agentic_correlation.py` (1 block)

Base `:297`.

SEARCH:
```python
    # AD-1229's inert ward_room flag was added after this capture too.
```
REPLACE:
```python
    # AD-1454 (#2325) adds the switch for perception receipts, off, after this capture.
    assert config["proactive_cognitive"].pop("perception_receipts_enabled") is False
    # AD-1229's inert ward_room flag was added after this capture too.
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

**AD-1454 (YYYY-MM-DD), #2325 -- each proactive think can leave a receipt of what the crew member was shown.** Slice S1; #2325 stays open.
- **Why.** The journal kept a hash of each prompt. It did not say which sources a crew member was shown, how far they were read, or what was left out.
- **Change.** Six columns in `ward_room_reads` (AD-1438) and one row for each source of a think: when it was read and up to when, whether the read failed, how many items were shown and left out, whether the list was full, and the cycle. The Ward Room's channel rows are the counter's. Ids, times and counts, never text.
- **Setting.** `proactive_cognitive.perception_receipts_enabled`, off by default. It changes no prompt. It also turns the counter of #2311 on.
- **Read it at** `GET /api/journal/perception-receipts`. Beside the receipts it gives the counter's rows that belong to none (a skipped think, a correction), so that the count of #2311 comes from one answer.
- **Cost.** One write for each think, and, where `ward_room_read_positions` is off, that counter's reads and its write. A stop of the loop waits for both writes.
- **Limits.** Proactive thinks and three sources only. Older alerts and events behind a full list are not counted. No fingerprint and no proof.
- **Left on the issue.** The other thinks (S2); memories, orders and notices as sources, and a label that is equal for equal views (S3, the last).
- **Shown by.** `tests/test_ad1454_perception_receipts.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1454 -- a perception receipt is a set of rows in the table that counts Ward Room reads (YYYY-MM-DD, #2325)

**Decision.** What a proactive think was given is recorded in `ward_room_reads`: one row for each source, and the counter's row for each channel. The rows of a think share the agent and the time of the read, and carry the cycle's id. There is no second table. A think that was skipped has no receipt; its counts are read beside the receipts, in a part of their own.

**It is a record and no proof.** No hash is stored, and no fingerprint. The Ward Room has no hash chain, so a log of chain heads alone would not tell two views of it apart. The last slice of the issue takes the newest item of each source and computes a label from those when a receipt is read: equal for equal views, not stored, and no proof.

**It claims no completeness.** A full list is marked as full, and what stands behind it is not counted. Without saved read positions, a channel's row says where the marker stands and how many posts it passed unshown.

**Ids, times and counts, never text.** An erase has nothing to take from a receipt. No crew tool reads it.

**Rejected.** A table of its own; a second read that counts older alerts and events; the ids of the posts shown; a measure of use, which is left to the epic (#2310).

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1454_perception_receipts.py -n 0 -q -rf` | 46 failed, 2 passed (section 5) |
| R2 | C1 | the same; then `PY scripts/check_store_traces.py --check`, and the report's one changed sentence is noted | 48 passed; exit 0 |
| R3 | C1 | `tests/test_ad1438_ward_room_read_shadow.py`, `tests/test_bf1174_saved_read_position.py`, `tests/test_ad1444_context_ages.py`, `tests/test_ad1453_source_readings.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |
| R6 (the size) | C1 in a scratch tree, with `<= 600` in `test_a_receipt_stays_small` changed to `<= 0` | that one test | it fails and prints the bytes for each receipt; then revert. The number goes into section 9 |

Every run here has `PROBOS_NATS_ENABLED` unset or `false`.

**What each red case of R1 fails on first** (a reading, to be compared with the run; 30 + 8 + 2 + 2 + 4 = 46):

- **`ModuleNotFoundError`** for `probos.cognitive.perception_receipts`, 30 cases: each case that turns the receipts on by `_turn_on`.
- **`AttributeError`, 8 cases:** the older journal (2), the journal without the columns, the size, the setting, the wiring when off, the startup, and the cost of the one setting (its first arm is off and already asks for the new wiring).
- **`ValueError`, 2 cases:** the wiring when on, with and without a journal (the settings object refuses a field that it does not have).
- **`KeyError`, 2 cases:** the route without a journal and with a query that fails (the answer is a 404).
- **`AssertionError`, 4 cases:** the values out of range (404 and not 422).

The two that pass are the counter's statement with receipts off, and the stop of the loop with receipts off: both say what is so today.

A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_a_think_writes_one_row_for_each_source_and_channel` (`one-cooldown-back`, `from-the-saved-position`) | 2 | **red** | issue lines 1 and 2: each column |
| `test_a_receipt_says_what_was_left_out` | 1 | **red** | issue line 2, and that the limits in the new module are the gather's |
| `test_a_channel_with_more_than_one_list_holds_says_so` (`one-cooldown-back`, `from-the-saved-position`, `shortened-during-the-think`) | 3 | **red** | no completeness past 500 items, also when retention shortens the list during the think |
| `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had` (`alerts`, `events`, `ward-room`, `events-not-open`) | 4 | **red** | issue line 2, with the ages off |
| `test_a_source_that_was_never_read_without_an_error_has_no_time` | 1 | **red** | no time is made up |
| `test_a_think_without_an_answer_was_shown_nothing` (`no-answer`, `raises`) | 2 | **red** | issue line 1 for a think that fails |
| `test_a_think_that_is_skipped_has_no_receipt` | 1 | **red** | 2.3 |
| `test_a_source_that_is_not_read_has_no_row` | 1 | **red** | 2.3 |
| `test_on_the_agent_gets_what_it_gets_when_off` (`nothing`, `alerts`, `events`, `ward-room`) | 4 | **red** | the prompts are unchanged, on and off |
| `test_off_the_counter_writes_the_statement_of_today` | 1 | green | issue line 1, off |
| `test_the_receipt_itself_adds_one_write_and_no_read` | 1 | **red** | the receipt's own cost (2.8) |
| `test_the_one_setting_also_brings_the_counters_reads_and_write` | 1 | **red** | the whole cost of the setting with the counter's own off (2.8) |
| `test_with_the_ages_on_the_line_for_a_failed_source_stays` | 1 | **red** | AD-1453 with both settings on |
| `test_the_count_of_missed_posts_comes_from_the_receipts_route` (`answered`, `skipped`, `shown-later`) | 3 | **red** | issue line 3: each number of #2311's report, from one answer of the new route |
| `test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt` | 1 | **red** | issue line 5 |
| `test_an_older_journal_gains_the_columns_and_keeps_its_rows` (`none-of-the-columns`, `two-of-the-columns`) | 2 | **red** | the migration, a second start, and a start after one that failed in the middle |
| `test_without_the_columns_the_counter_goes_on_and_no_receipt_is_written` | 1 | **red** | the migration that fails |
| `test_a_receipt_that_cannot_be_written_changes_no_think_and_warns_once` (`raises`, `kept-nothing`) | 2 | **red** | log and go on |
| `test_a_stop_of_the_loop_waits_for_both_records_of_a_think` (`the-receipt`, `the-channel-rows`, `off`) | 3 | 2 **red**, `off` green | a cancellation between an INSERT and its commit loses neither record (2.10); off, as today |
| `test_the_captain_reads_the_receipts_newest_first` | 1 | **red** | the route, its limit and its filter |
| `test_the_route_says_when_it_has_no_receipts` (`no-journal`, `the-query-fails`) | 2 | **red** | the route without a journal and after a failed query, which is logged with what the caller gets |
| `test_the_route_refuses_a_value_out_of_range` (`?hours=0`, `?hours=169`, `?limit=0`, `?limit=1001`) | 4 | **red** | the route's input |
| `test_a_receipt_stays_small` | 1 | **red** | the average size over 1,000 receipts, on a real file |
| `test_the_setting_is_off_and_takes_only_a_boolean` | 1 | **red** | the default |
| `test_the_wiring_needs_the_setting_and_a_journal` (`off`, `on`, `on-without-a-journal`) | 3 | **red** | one setting for writer and counter |
| `test_startup_hands_the_writer_to_the_loop_before_it_starts` | 1 | **red** | the wiring |

Twenty-six functions, 48 cases: 46 red and 2 green on the base.

**Existing tests that change:** T-2 (one more field) and T-3 (the field is taken off before the digest).

**Existing tests that were checked and stay** (searches in section 13):

| Test | Why it stays |
|---|---|
| `tests/test_ad1438_ward_room_read_shadow.py` | it reads `SELECT *` of the table and looks at named columns only; no case compares a whole row or the list of columns. Its older-journal case drops the table, and a start makes it again with all columns. Its case of a table that cannot be made expects one warning that begins with AD-1438, and then the new step says nothing. Its wiring case with `off` has receipts off |
| `tests/test_bf1174_saved_read_position.py` | named columns only |
| `tests/test_ad1448_store_trace_report.py` | the kind `history`, which stays. Its `test_the_committed_report_is_current` compares the whole committed report with a new scan, so it passes only with the report of section 3 regenerated and staged; it failed on candidate r1, where it was not |
| `tests/test_ad1393_s3c_shadow_atomic_write_and_run.py` and the other readers of a `PRAGMA table_info` in journal tests | each names another table |
| `tests/test_ad1453_source_readings.py`, `tests/test_ad1444_context_ages.py` | they set `_context_ages` directly, and the one condition still follows it |
| `tests/test_ad1347_s4_chain_lookup.py` | its hit is the name of a function, not the table |

**What is not tested:** a whole ship at startup (two halves hold it, as in AD-1453); that the cycle id of a real agent's result is the one of its journal rows, which AD-1360's tests hold, and that a receipt's id then leads to the cycle's posts, which is S3's last test (section 2.1); two agents in one run, whose rows differ by `agent_id` (the loop takes them one after another); a cancellation in the two steps before the records, which AD-1453's case drives without receipts; an `agent_id` of more than 200 characters in the route.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/perception_receipts.py` | `"alerts": 5` | `"alerts": 6` | `test_a_receipt_says_what_was_left_out` |
| M2 | `src/probos/cognitive/perception_receipts.py` | `"events": 10` | `"events": 11` | `test_a_receipt_says_what_was_left_out` |
| M3 | `src/probos/cognitive/perception_receipts.py` | `if reading.failed:` | `if False:` | `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had` (`alerts`, `events`, `events-not-open`) |
| M4 | `src/probos/cognitive/perception_receipts.py` | `int(bool(read.floors))` | `0` | `test_a_channel_with_more_than_one_list_holds_says_so` (`from-the-saved-position`, `shortened-during-the-think`) |
| M5 | `src/probos/cognitive/perception_receipts.py` | `"shown": gathered if answered else 0,` | `"shown": gathered,` | `test_a_think_without_an_answer_was_shown_nothing` |
| M6 | `src/probos/cognitive/perception_receipts.py` | `"left_out": waiting if answered else 0,` | `"left_out": waiting,` | `test_a_think_without_an_answer_was_shown_nothing` |
| M7 | `src/probos/cognitive/perception_receipts.py` | `"items": gathered + waiting,` | `"items": gathered,` | `test_a_receipt_says_what_was_left_out`, `test_a_think_without_an_answer_was_shown_nothing` |
| M8 | `src/probos/cognitive/perception_receipts.py` | `at_limit = None if read is None else` | `at_limit = 0 if read is None else` | `test_a_think_writes_one_row_for_each_source_and_channel` (`one-cooldown-back`), `test_a_channel_with_more_than_one_list_holds_says_so` (`one-cooldown-back`), `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had` (`alerts`, `events`, `events-not-open`) |
| M9 | `src/probos/cognitive/perception_receipts.py` | `"read_up_to": reading.read_up_to,` | `"read_up_to": reading.read_at,` | `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had`, `test_a_source_that_was_never_read_without_an_error_has_no_time` |
| M10 | `src/probos/cognitive/perception_receipts.py` | `"read_failed": int(reading.failed),` | `"read_failed": 0,` | `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had`, `test_a_source_that_was_never_read_without_an_error_has_no_time`, `test_with_the_ages_on_the_line_for_a_failed_source_stays` |
| M11 | `src/probos/cognitive/perception_receipts.py` | `raise RuntimeError("the journal did not keep the rows")` | `pass` | `test_a_receipt_that_cannot_be_written_changes_no_think_and_warns_once` (`kept-nothing`) |
| M12 | `src/probos/cognitive/perception_receipts.py` | `{"cycle_id": cycle_id,` | `{"cycle_id": "",` | `test_a_think_writes_one_row_for_each_source_and_channel`, `test_the_captain_reads_the_receipts_newest_first` |
| M13 | `src/probos/cognitive/perception_receipts.py` | `log = logger.debug if self._failed else logger.warning` | `log = logger.warning` | `test_a_receipt_that_cannot_be_written_changes_no_think_and_warns_once` |
| M14 | `src/probos/cognitive/ward_room_read_shadow.py` | `"read_up_to": new,` | `"read_up_to": old,` | `test_a_think_writes_one_row_for_each_source_and_channel` |
| M15 | `src/probos/cognitive/ward_room_read_shadow.py` | `int(floor is not None or len(items) >= MAX_WINDOW_ITEMS)` | `0` | `test_a_channel_with_more_than_one_list_holds_says_so` |
| M16 | `src/probos/cognitive/journal.py` | `WHERE at >= ? AND at < ? AND channel_id != ''` | `WHERE at >= ? AND at < ?` | `test_the_count_of_missed_posts_comes_from_the_receipts_route` (`answered`, `shown-later`) |
| M17 | `src/probos/cognitive/journal.py` | `if self._has_receipt_columns and any(` | `if any(` | `test_without_the_columns_the_counter_goes_on_and_no_receipt_is_written` |
| M18 | `src/probos/cognitive/journal.py` | `return await self.record_ward_room_reads(rows) if self._has_receipt_columns else 0` | `return await self.record_ward_room_reads(rows)` | `test_without_the_columns_the_counter_goes_on_and_no_receipt_is_written` |
| M19 | `src/probos/cognitive/journal.py` | `if name not in present:` | `if True:` | `test_an_older_journal_gains_the_columns_and_keeps_its_rows` |
| M20 | `src/probos/routers/journal.py` | `[row for row in found if row["read_at"] is not None]` | `found` | `test_a_think_that_is_skipped_has_no_receipt`, `test_the_count_of_missed_posts_comes_from_the_receipts_route` (`skipped`, `shown-later`) |
| M21 | `src/probos/cognitive/journal.py` | `ORDER BY at DESC, rowid ASC` | `ORDER BY at, rowid ASC` | `test_the_captain_reads_the_receipts_newest_first` |
| M22 | `src/probos/cognitive/journal.py` | `(? = '' OR agent_id = ?)` | `(? = '' OR ? != '')` | `test_the_captain_reads_the_receipts_newest_first` |
| M23 | `src/probos/proactive.py` | `return self._context_ages or self._perception_receipts is not None` | `return self._context_ages` | `test_a_think_writes_one_row_for_each_source_and_channel`, `test_a_receipt_says_what_was_left_out`, `test_a_channel_with_more_than_one_list_holds_says_so`, `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had`, `test_a_source_that_was_never_read_without_an_error_has_no_time`, `test_a_think_without_an_answer_was_shown_nothing`, `test_a_source_that_is_not_read_has_no_row`, `test_the_receipt_itself_adds_one_write_and_no_read`, `test_the_one_setting_also_brings_the_counters_reads_and_write`, `test_a_stop_of_the_loop_waits_for_both_records_of_a_think` (`the-receipt`, `the-channel-rows`), `test_the_count_of_missed_posts_comes_from_the_receipts_route` (`answered`, `shown-later`), `test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt`, `test_a_receipt_that_cannot_be_written_changes_no_think_and_warns_once`, `test_the_captain_reads_the_receipts_newest_first` |
| M24 | `src/probos/proactive.py` | `if self._notes_readings and not self._context_ages:` | `if False:` | `test_on_the_agent_gets_what_it_gets_when_off` (`alerts`, `events`, `ward-room`) |
| M25 | `src/probos/proactive.py` | `and not self._context_ages:` | `and True:` | `test_with_the_ages_on_the_line_for_a_failed_source_stays` |
| M26 | `src/probos/proactive.py` | `read=read, receipt=receipt,` | `read=read,` | `test_a_think_writes_one_row_for_each_source_and_channel`, `test_a_receipt_says_what_was_left_out`, `test_a_channel_with_more_than_one_list_holds_says_so`, `test_a_stop_of_the_loop_waits_for_both_records_of_a_think` (`the-receipt`, `the-channel-rows`), `test_the_count_of_missed_posts_comes_from_the_receipts_route` (`answered`, `shown-later`), `test_a_receipt_that_cannot_be_written_changes_no_think_and_warns_once`, `test_the_captain_reads_the_receipts_newest_first` |
| M27 | `src/probos/proactive.py` | `outcome=READ_THOUGHT if self._was_answered(result) else READ_FAILED,` | `outcome=READ_THOUGHT,` | `test_a_think_without_an_answer_was_shown_nothing` |
| M28 | `src/probos/proactive.py` | `_read_at = time.time() if self._notes_readings else 0.0` | `_read_at = time.time() if self._context_ages else 0.0` | `test_a_think_writes_one_row_for_each_source_and_channel`, `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had`, `test_a_receipt_that_cannot_be_written_changes_no_think_and_warns_once` |
| M29 | `src/probos/proactive.py` | `if self._notes_readings:  # AD-1453: the alerts were read` | `if self._context_ages:` | `test_a_think_writes_one_row_for_each_source_and_channel`, `test_a_receipt_says_what_was_left_out`, `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had`, `test_a_think_without_an_answer_was_shown_nothing`, `test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt`, `test_the_captain_reads_the_receipts_newest_first`, `test_a_stop_of_the_loop_waits_for_both_records_of_a_think` (`the-receipt`, `the-channel-rows`) |
| M30 | `src/probos/proactive.py` | `if self._notes_readings:  # AD-1453: the events were read` | `if self._context_ages:` | `test_a_think_writes_one_row_for_each_source_and_channel`, `test_a_receipt_says_what_was_left_out`, `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had`, `test_a_think_without_an_answer_was_shown_nothing`, `test_a_source_that_is_not_read_has_no_row`, `test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt`, `test_the_captain_reads_the_receipts_newest_first`, `test_a_stop_of_the_loop_waits_for_both_records_of_a_think` (`the-receipt`, `the-channel-rows`) |
| M31 | `src/probos/proactive.py` | `if self._notes_readings:  # AD-1453: the Ward Room was read; an agent without a department reads none` | `if self._context_ages:` | `test_a_think_writes_one_row_for_each_source_and_channel`, `test_a_receipt_says_what_was_left_out`, `test_a_channel_with_more_than_one_list_holds_says_so`, `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had`, `test_a_think_without_an_answer_was_shown_nothing`, `test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt`, `test_the_captain_reads_the_receipts_newest_first`, `test_a_stop_of_the_loop_waits_for_both_records_of_a_think` (`the-receipt`, `the-channel-rows`) |
| M32 | `src/probos/proactive.py` | `if self._notes_readings:  # AD-1444: the alerts were not read` | `if self._context_ages:` | `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had` (`alerts`), `test_a_source_that_was_never_read_without_an_error_has_no_time` |
| M33 | `src/probos/proactive.py` | `if self._notes_readings:  # AD-1444: the events were not read` | `if self._context_ages:` | `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had` (`events`, `events-not-open`) |
| M34 | `src/probos/proactive.py` | `if self._notes_readings:  # AD-1444: the Ward Room was not read in full` | `if self._context_ages:` | `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had` (`ward-room`) |
| M35 | `src/probos/proactive.py` | `if self._notes_readings and not rt.event_log.is_open:` | `if self._context_ages and not rt.event_log.is_open:` | `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had` (`events-not-open`) |
| M36 | `src/probos/proactive.py` | `self._perception_receipts = receipts` | `self._perception_receipts = None` | `test_a_think_writes_one_row_for_each_source_and_channel`, `test_a_receipt_says_what_was_left_out`, `test_a_channel_with_more_than_one_list_holds_says_so`, `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had`, `test_a_source_that_was_never_read_without_an_error_has_no_time`, `test_a_think_without_an_answer_was_shown_nothing`, `test_a_source_that_is_not_read_has_no_row`, `test_the_receipt_itself_adds_one_write_and_no_read`, `test_the_one_setting_also_brings_the_counters_reads_and_write`, `test_with_the_ages_on_the_line_for_a_failed_source_stays`, `test_a_stop_of_the_loop_waits_for_both_records_of_a_think` (`the-receipt`, `the-channel-rows`), `test_the_count_of_missed_posts_comes_from_the_receipts_route` (`answered`, `shown-later`), `test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt`, `test_a_receipt_that_cannot_be_written_changes_no_think_and_warns_once`, `test_the_captain_reads_the_receipts_newest_first`, `test_startup_hands_the_writer_to_the_loop_before_it_starts` |
| M37 | `src/probos/startup/finalize.py` | `and wanted.perception_receipts_enabled is not True:` | `and True:` | `test_the_count_of_missed_posts_comes_from_the_receipts_route`, `test_the_one_setting_also_brings_the_counters_reads_and_write`, `test_the_wiring_needs_the_setting_and_a_journal` (`on`) |
| M38 | `src/probos/startup/finalize.py` | `if config.proactive_cognitive.perception_receipts_enabled is not True:` | `if False:` | `test_the_wiring_needs_the_setting_and_a_journal` (`off`), `test_the_one_setting_also_brings_the_counters_reads_and_write` |
| M39 | `src/probos/startup/finalize.py` | `proactive_loop.set_perception_receipts(_wire_perception_receipts(runtime=runtime, config=config))` | `proactive_loop.set_perception_receipts(None)` | `test_startup_hands_the_writer_to_the_loop_before_it_starts` |
| M40 | `src/probos/routers/journal.py` | `agent_id=agent_id, limit=limit) if journal else None` | `agent_id=agent_id) if journal else None` | `test_the_captain_reads_the_receipts_newest_first` |
| M41 | `src/probos/routers/journal.py` | `"available": rows is not None,` | `"available": True,` | `test_the_route_says_when_it_has_no_receipts` |
| M42 | `src/probos/proactive.py` | `await await_result_task(asyncio.create_task(_records, name="ad1454-think-records"))` | `await _records` | `test_a_stop_of_the_loop_waits_for_both_records_of_a_think` (`the-receipt`, `the-channel-rows`) |
| M43 | `src/probos/proactive.py` | `if self._perception_receipts is None:` | `if False:` | `test_a_stop_of_the_loop_waits_for_both_records_of_a_think` (`off`) |
| M44 | `src/probos/cognitive/ward_room_read_shadow.py` | `int(floor is not None or len(items)` | `int(len(items)` | `test_a_channel_with_more_than_one_list_holds_says_so` (`shortened-during-the-think`) |
| M45 | `src/probos/routers/journal.py` | `[row for row in found if row["read_at"] is None]` | `[]` | `test_a_think_that_is_skipped_has_no_receipt`, `test_the_count_of_missed_posts_comes_from_the_receipts_route` (`skipped`, `shown-later`) |
| M46 | `src/probos/routers/journal.py` | `"limit_reached": len(found) >= limit,` | `"limit_reached": False,` | `test_the_captain_reads_the_receipts_newest_first` |
| control | `src/probos/cognitive/perception_receipts.py` | `#: The context key under which the gather puts the items of a source.` | `#: The context key that holds the items of a source.` | `none` |

Forty-six mutants and the control; no two have the same Old text. The places are not apart: M24 and M25 change the same condition, M15 and M44 the same expression, and other pairs share a line. That is why each is applied alone. In M23 and M36, `the-channel-rows` goes red by its 30 s wait for a second commit that does not come. The Red column is a reading, and names what was found, not all that could go red: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the seven source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the gather | `test_ad1454_perception_receipts`, `test_ad1438_ward_room_read_shadow`, `test_bf1174_saved_read_position`, `test_ad1453_source_readings`, `test_ad1444_context_ages`, `test_proactive`, `test_ad577_temporal_sequence`, `test_ad576_llm_unavailability`, `test_ad630_leadership_feedback`, `test_ad635f_clinical_proactive_context`, `test_bf1020_s1_cut_notices`, `test_bf1020_s2_whole_post_lookup`, `test_bf034_cold_start`, `test_ad1195_durable_event_seam`, `test_ad1228_standing_interest_e2e` |
| G2 the journal, its routes and its declaration | `test_cognitive_journal`, `test_bf901_s2_journal_token_provenance`, `test_bf901_s3_token_accounting_view`, `test_bf1158_chain_step_journal_rows`, `test_ad700b_journal_level_tag`, `test_ad658_chain_harness_metrics`, `test_ad658a_chain_trace_token_split`, `test_ad659c_optimization_counselor`, `test_ad660_causal_reasoning`, `test_ad660b_causal_auto_emergence`, `test_ad1393_s1a_cycle_causes`, `test_ad1393_s1b_cycle_posts`, `test_ad1393_s2a_crew_attention_metrics`, `test_ad1393_s2b_crew_attention_conversation`, `test_ad1393_s3a_shadow_attention_policy`, `test_ad1393_s3b_attention_replay_report`, `test_ad1393_s3c_shadow_atomic_write_and_run`, `test_bf1180_retention_counts_the_time_the_ship_ran`, `test_ad1448_store_trace_report`, `test_ad1256_store_registry`, `test_ad1265_backup_coverage` |
| G3 the setting and the startup | `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1152_agentic_correlation`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_bf926_config_readers`, `test_ad1228_standing_interest_store`, `test_ad1273_agent_rehydration`, `test_ad1270a_startup_receipts`, `test_ad1427_s2a_divergence_conflicts` |
| G4 the tests that read the loop's file by path | `test_combo_a_ad576b_retry`, `test_bf949_notebook_reader_identity`, `test_bf925_event_log_window`, `test_bf791_bf792_bypass_egress`, `test_bf257_dm_receive_rate_limiter`, `test_bf156_dm_delivery`, `test_bf163_dm_send_flood`, `test_bf164_stale_unread_dm`, `test_ad631_skill_effectiveness`, `test_ad617b_per_agent_token_budget`, `test_ad614_dm_conversation_termination`, `test_ad590_composite_score_floor`, `test_ad591_quality_aware_budget`, `test_ad1428_s2_credit_census`, `test_ad1427_s2b3_episode_citations`, `test_ad1379_s1_a_skill_says_whether_it_was_exercised`, `test_ad1355_birth_chamber_removed`, `test_ad1346_admission_service`, `test_ad1025b_path_anchoring` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_effect_census`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad680_public_runtime_api`, `test_ad1337_secret_masking`, `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers.** Grep over `tests/` of the tree in the header, listing files. (1) For the journal, by path, by source text and by module: `journal\.py|cognitive_journal\.(db|py)|CognitiveJournal\)|getsource\(.*[jJ]ournal|ward_room_read_shadow|routers.journal|config-reference|storage_declarations`: 37 files, two of them data. G1, G2 and G3 hold the ones about the journal's tables, the routes, the setting and the declaration; the rest name the journal as a service or a path in a list, and the broad gate runs them. (2) For the table: `ward_room_reads`, which has three files, all read for section 5. (3) For the loop's file by path, AD-1453's own search and its G4, less the two files that stand in G3 here. (4) For the loop by name (`_gather_context|_think_for_agent|` and others): G1 is a choice from it, not the full set.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the three of section 3 is out of date, or one of the three after its own command ran, stop and say which. The gate's own preflight does not run the trace check; this list and AD-1448's test do.

**Reviewer's checklist (properties to verify).** (a) Off, the loop notes no reading unless the ages are on, no receipt is written, and the counter's INSERT names the ten columns of AD-1438. (b) On with the ages off, the agent gets the context that it gets when off, also when a source fails. (c) No column can hold a title, a text, an author or the id of a post. (d) The report of #2311 sums channel rows only, and its numbers are those of the counter. (e) A think that failed or raised has a receipt with nothing shown; a skipped one has none. (f) A write that fails changes no think and is logged once at WARNING. (g) No docstring, name or text says that an agent has seen all of a source, in any mode. (h) The migration adds columns and changes no row, can be run again, and its failure leaves the counter working. (i) No read, query or model call is added to a think by the receipt itself; what the counter adds when the setting brings it is said wherever the cost is stated. (j) `cognitive_agent.py` is not in the diff. (k) With receipts on, a cancellation that lands in the receipt's write or in the counter's settlement lets both finish and then ends the think as cancelled; with receipts off, the settlement is awaited as before, and `SourceReadings.keep` stands where AD-1453 put it. (l) A channel's `at_limit` is 1 when the gather's list or the counter's was full. (m) The channel rows of one answer of the new route, both parts together, give each number of #2311's report while `limit_reached` is false, and no row of a skipped think or of a correction stands in `receipts`. (n) The writer depends on one method of the journal. (o) The trace report's diff is the one sentence of section 3.

## 8. Pull request paragraph

> **Each proactive think can leave a receipt of what the crew member was shown.** With `proactive_cognitive.perception_receipts_enabled` on, the cognitive journal gets one row for each source of a think (the Ward Room, the bridge alerts, the system events): when it was read and up to when, whether the read failed, how many items were shown and left out, and whether the list was full. Each Ward Room channel with posts that waited has its own row, from the counter of #2311.
>
> The rows are in `ward_room_reads`, which gains six columns on the first start; no row is rewritten, and no second table is added. They hold ids, times and counts and never a text, so an erase has nothing to take from them. `GET /api/journal/perception-receipts` reads them, and gives the counter's rows that belong to no receipt (a skipped think, a correction) in a part of their own, so that the count of #2311 comes from one answer.
>
> Off by default. On, each think makes one write for its receipt. Where `ward_room_read_positions` is off, the setting also brings the counter of #2311: it reads the positions twice, lists each channel whose marker moved, and makes a write of its own. No model call is added and no prompt changes. A stop of the loop waits until both writes of the running think are done. The report of #2311 now counts channel rows only.
>
> A receipt is a record and no proof: it has no hash and no fingerprint. It says when a source was read, and not that the agent saw all of it.
>
> AD-1454, slice S1 of three of #2325, which stays open. Refs #2325.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> **Progress: slice S1 is merged** by pull request [number], merge commit [commit] (AD-1454). This issue stays open.
>
> - **"The #2311 count can be computed from receipts alone": met, from one answer of the receipts' route.** With receipts on and the counter's own setting off, each number of #2311's report comes out of `GET /api/journal/perception-receipts` (tested for a think that answers, one that is skipped, and a miss that is shown later). Two kinds of row in that answer are no receipts and stand apart: a skipped think, because nobody was asked, and a correction. The sums are whole while the answer's `limit_reached` is false.
> - **"Every think writes a receipt, off by default and byte-identical when off": met for proactive thinks.** Answers to Ward Room notices, direct messages and chat turns are S2.
> - **"A receipt names each source, its position and what was left out": met for the Ward Room, the bridge alerts and the system events.** For alerts and events it says that the list was full, and not how many stood behind it: no read counts them. Recalled memories, orders and notices are S3.
> - **"Erasing an item leaves no content from it in any receipt": met for these receipts.** They hold ids, times and counts.
> - **"Two views built from the same state carry the same fingerprint": not built yet,** as the comment of 2026-12-30 asks for the first slice. Found on the way: the Ward Room has no hash chain, so a log of chain heads alone would not meet this line for a new post. S3 meets it here: it keeps the newest item that each source held, and computes the fingerprint from those when a receipt is read. It is not stored, and it is a label and no proof.
> - **The dependency on #2312.** Its repair is merged and off. A receipt is honest in both modes: with saved positions it holds where the reading ended; without them, where the marker stands and how many posts it passed unshown.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Size.** [read from R6] bytes for a receipt of three rows, the average over 1,000 on a test database; a test holds that average under 600. As an example and no limit: 288 thinks in 24 hours of operation, one for each default cooldown, would be up to 173 KB for a crew member, without the channel rows. The journal keeps 14 days.
>
> **Cost.** One write for each receipt. Where `ward_room_read_positions` is off, the counter comes with the setting: two reads of the positions, a list for each channel whose marker moved, and its own write. These are counts of statements; no time was measured. A stop of the ship waits for the writes of the running think.
>
> **The first start after the update** adds six columns to one table of the journal, with the setting on or off. A restore of the backup from before undoes it.
>
> **What is left, in order:** S2, the other thinks; S3, the other sources of a view, the label for equal views, and a test that follows one cycle from its receipt to its post. They are reviewed apart and share a gate, and S3 ends this issue. A measure of what was used is not part of it; it is a line on #2310.
>
> **For the Captain: one setting, not urgent.** `proactive_cognitive.perception_receipts_enabled: true` in `config/system.yaml`, then a restart. Nothing changes in how the crew behave. After an hour, `GET /api/journal/perception-receipts` shows what each crew member was given in each think, newest first, and `GET /api/journal/ward-room-reads` counts as if `ward_room_read_positions: count` were set. Until then nothing is written.

The orchestrator then writes the remaining slices (S2, S3) and the note on the fingerprint at the top of #2325, and one line on the epic #2310:

> **Use, as a proxy.** Nothing measures what a crew member used of what she was shown. With the receipts of #2325 a first proxy is a join by the cycle's id: she posted in a channel that the same think was shown. What counts as use, and what a silent think means, needs its own decision. Its name has to say proxy.

There is no section for #2333: this slice records no defect that it leaves, and each finding of review round 1 was of ordinary reach and is repaired here.

## 10. Acceptance criteria

- [ ] **Issue line 3, whole,** from one answer of the receipts' route (T-1: `test_the_count_of_missed_posts_comes_from_the_receipts_route`).
- [ ] A stop of the loop loses neither record of an answered think (T-1: `test_a_stop_of_the_loop_waits_for_both_records_of_a_think`).
- [ ] **Issue line 1, for proactive thinks** (T-1: `test_a_think_writes_one_row_for_each_source_and_channel`, `test_a_think_without_an_answer_was_shown_nothing`, `test_on_the_agent_gets_what_it_gets_when_off`, `test_off_the_counter_writes_the_statement_of_today`).
- [ ] **Issue line 2, for three sources** (T-1: `test_a_receipt_says_what_was_left_out`, `test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had`).
- [ ] **Issue line 5, for these receipts** (T-1: `test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt`).
- [ ] **Issue line 4 is not met by this slice,** and no text says otherwise. S3 meets it (section 2.1).
- [ ] An older journal gains the columns and keeps its rows (T-1: `test_an_older_journal_gains_the_columns_and_keeps_its_rows`).
- [ ] The runs R1 to R6 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows 15 paths: this contract, seven under `src/`, four under `docs/`, three under `tests/`. `config/system.yaml` is not among them.
- [ ] The three generated documents hold what section 3 names and nothing else new; the trace report's diff is one sentence.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2325 stays open, with the comment of section 9, and #2310 has its line.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 44 SEARCH/REPLACE blocks: 42 edit blocks and 2 trackers (Q-GK1, Q-GK2). The edit blocks: 36 in `src/` (S-1 seven, S-2 six, S-4 sixteen, S-5 two, S-6 three, S-7 two), 4 in `docs/` (D-1), 2 in `tests/` (T-2 one, T-3 one). Two new files beside this contract (S-3, T-1), which the script's verdict does not count as edit blocks.

- **Paths:** 15 in C1, four in C2, 19 in all. C1 is this contract; `src/probos/cognitive/journal.py`, `src/probos/cognitive/ward_room_read_shadow.py`, `src/probos/cognitive/perception_receipts.py`, `src/probos/proactive.py`, `src/probos/config.py`, `src/probos/startup/finalize.py`, `src/probos/routers/journal.py`; `docs/development/config-profiles.yaml`, `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`, `docs/development/store-trace-report.md`; `tests/test_ad1454_perception_receipts.py`, `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1152_agentic_correlation.py`.
- **Generated:** 3 in C1, each by its command of section 3 in this order: `docs/development/config-reference.md` (`PY scripts/gen_config_reference.py`), `docs/development/config-facade-baseline.yaml` (`PY scripts/check_config_facade.py --update-baseline`), `docs/development/store-trace-report.md` (`PY scripts/check_store_traces.py --write`; one sentence, its number read from R2). In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders: 2, one in each tracker block.
- **Tests:** T-1 26 functions, 48 cases (46 red, 2 green on the base); two existing test files change, by one block each; slow 0.
- **Mutants:** 46 (M1 to M46; each Old text is one line or a part of one, and no two are the same), control 1. Since candidate r1: M42 to M46 are new; M15, M20 and M26 have a new Old text, and M20 another file.
- **Focused groups:** 6 (G1 to G6), with 15, 21, 11, 19, 15 and 1 files.

**Batching:** it goes on top of AD-1453 and shares one gate with it. AD-1451 and AD-1452 have a gate of their own; AD-1452 changes declaration texts of other tables, and no block here stands on one.

**With AD-1452 and AD-1455 (#2327), and with AD-1451, either order is exact.** By the path lists of the contracts, five paths are shared: in C2 `PROGRESS.md` and `DECISIONS.md`, where each puts its entry under the same heading, which none changes, and the two generated ledger documents; in C1 the generated `docs/development/store-trace-report.md`. No path that this contract edits by hand in C1 is in one of their C1 lists (section 13), so no edit block here stands on a text of theirs, and none of theirs on a text of this one. The script regenerates the report for each, on the tree that it is built on, so the last one built holds the changes of all. The path list of AD-1456 was compared too: the same five paths are shared, and no other. A number that AD-1452 or AD-1455 gives for that report is the number of the base it names: with this contract under it, the sentence on statements "handed over in a name or by an expression" counts one call more. AD-1455 gives `ward_room_reads` no new record: it has one since AD-1448, and so has each table of the Ward Room's own store. This contract adds no table, so `docs/development/store-baseline.yaml` does not change by it. Whichever comes later runs `gen_ad_ledger.py` and both store checks again on its own tree.

## 11. What this does not change

What the gather reads, how many items it takes and in which order; the read positions; what the counter counts; each prompt; the ages and the line for a failed source (AD-1444, AD-1453); the answers to Ward Room notices, direct messages and chat turns; the other tables of the journal; retention and its limits; the declarations of stores; the erase; tools; trust; the screens; `config/system.yaml`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01, commit `2e2e8f2fe82dfbba9fb72e8f89acf4be239bb8e7`, tree `401e887464a69797a458a9bc7e96dd2084570f6f`)

Read in the work tree of that commit, `G:\tmp\wt-batch2`; the rows marked r2 in AD-1453's candidate, `G:\tmp\bld-ad1453b`. `git log -1 --format="%H %T"` of the commit gave the tree above.

The same tree is now `origin/main`: `9face592abba4494143e0fe1adebd77ea6799612`, whose second parent is that commit (`git log -1 --format="%H %T %P"`). For the revision, each SEARCH text of section 3 was looked up again in candidate r2, where each stands once; S-4.3 was the only one that had changed. The Old texts of section 6 were compared with the same tree and the blocks: each stands once.

For the repair after review round 1, the rows marked r1 were read in this contract's candidate r1, `G:\tmp\bld-ad1454a`, ref `refs/tmp/ad1454-review-r1`, `8c5b8d342ab383be8255329dd1f512c49ca03214`. No SEARCH text changed, and candidate r1 applied all of them to AD-1453's final head. The new Old texts of section 6 were compared with the changed blocks and candidate r1.

| Claim | Evidence (file: search string) |
|---|---|
| The table, its ten columns and no cycle id | `src/probos/cognitive/journal.py`: `CREATE TABLE IF NOT EXISTS ward_room_reads`, `_WARD_ROOM_READ_COLUMNS = (` |
| A column is added to an older table at the start, and a failure lets the journal go on | the same file: `_MIGRATION_CREW_ATTENTION_SHADOW_RUN`, `AD-1393 S3c: adding run_id to crew_attention_shadow failed` |
| A new and an older journal taking the same `ALTER TABLE` has an example | the same file: `f"ALTER TABLE journal ADD COLUMN {col} {typedef}"` |
| The table is pruned by `at` and by the cap, with the other tables | the same file: `DELETE FROM ward_room_reads WHERE at < ?`, `SELECT COUNT(*) FROM ward_room_reads`; `retention_days: int = 14, max_rows: int = 500_000` |
| The counter writes a row only for a channel whose marker moved over something that waited | `src/probos/cognitive/ward_room_read_shadow.py`: `if new <= old:`, `if not waiting:` |
| It reads at most 500 items of a channel | `src/probos/ward_room/unread.py`: `MAX_WINDOW_ITEMS: Final = 500`; `src/probos/ward_room/threads.py`: `ORDER BY 5 DESC, 1 DESC LIMIT ?` |
| The saved mode gives positions, what was left out and the full lists | `src/probos/ward_room/unread.py`: `class ReadUpTo:`; `src/probos/proactive.py`: `floors[channel.id] = (items[0]["created_at"], items[0]["post_id"])` |
| Without it the marker moves in the gather to the present time | `src/probos/proactive.py`: `await rt.ward_room.update_last_seen(agent.id, dept_channel.id)`; `src/probos/ward_room/messages.py`: `"""Set last_seen to now (marks all as read)` |
| The gather takes 5 alerts and 10 events | `src/probos/proactive.py`: `get_recent_alerts(limit=5)`, `event_log.query(limit=10, exclude_category=ROUTED_CATEGORY)` |
| The readings of a think, and that they are there until it ends | r2 `src/probos/proactive.py`: `_readings = context_parts.pop(READINGS_KEY, {})`; r2 `src/probos/cognitive/context_ages.py`: `class SourceReading:`, `def note(` |
| The seam that S2 and S3 share, and the call that passes it by | `src/probos/cognitive/cognitive_agent.py`: `async def _run_cycle_bound_lifecycle(` (`:8003`, with `await record_cycle_cause(`), `return await self._run_cognitive_lifecycle(` (`:8574`) |
| AD-1455 has one C1 path in common with this contract, the generated `docs/development/store-trace-report.md`, and none that either edits by hand; the same holds for AD-1451, AD-1452 and AD-1456 | the `**Paths:**` line in section 10 of each draft as it stood on 2027-01-01 (C1: AD-1455 seventeen, AD-1451 thirteen, AD-1452 eleven, AD-1456 seventeen), each compared with the 15 of section 10 here; in each, the `**Generated:**` line names the report |
| A failed source is noted in the context by the same call | r2 `src/probos/cognitive/context_ages.py`: `context.setdefault(NOT_READ_KEY, {})[source] = last` |
| The gather has one caller | Grep `_gather_context\(` in `src/probos`: one call, `src/probos/proactive.py`: `context_parts = await self._gather_context(agent, trust_score)` |
| The cycle's id is in the result, and empty without one | `src/probos/cycle_trace.py`: `def result_cycle_id`; `src/probos/cognitive/cognitive_agent.py`: `metadata["correlation_id"] = cycle_id[:64]` |
| The counter's wiring and its setting | `src/probos/startup/finalize.py`: `def _wire_ward_room_read_shadow`; `src/probos/config.py`: `ward_room_read_positions: Literal["off", "count", "saved"]` |
| The report of #2311 | `src/probos/routers/journal.py`: `@router.get("/ward-room-reads")` |
| The declaration of the table | `src/probos/cognitive/storage_declarations.py`: `("ward_room_reads", "history", "One row for each read. The retention pass leaves no marker.")` |
| The trace report lists two deletes for it, and the scan passes over `ALTER TABLE` | `docs/development/store-trace-report.md`: `ward_room_reads`, two rows; `scripts/check_store_traces.py`: `ALTER TABLE is not looked at` |
| The report counts a call whose statement is a name | `scripts/check_store_traces.py`: `if node.args and _render(node.args[0], []) is None:`; r1 `src/probos/cognitive/journal.py`: `await self._db.execute(statement)`; the report: `The statement is handed over in a name or by an expression` |
| AD-1453's final head has the source of candidate r2 | `git diff --stat 214e41f6b273c763f99a09da746e462fad3dce21 cf6f0a3278a522ed0b61d80a1d7997a2b318b441 -- src tests scripts docs config`: two ledger documents and `tests/test_ad1453_source_readings.py` |
| The shared wait that outlasts a cancellation, and its use by the Ward Room | `src/probos/execution/workspace_results.py`: `async def await_result_task(`; `src/probos/ward_room/threads.py`: `from probos.execution.workspace_results import await_result_task`. `proactive.py` loads the package `probos.ward_room` already, and that module imports the standard library alone |
| The loop's stop cancels the think and waits; the ship then ends the journal, without a commit | `src/probos/proactive.py`: `self._task.cancel()`, `await self._task`; `src/probos/startup/shutdown.py`: `await runtime.proactive_loop.stop()`; `src/probos/cognitive/journal.py`: `async def stop(self)`, which ends the connection and commits nothing |
| The gather keeps a full list's floor, and the counter takes it | r1 `src/probos/proactive.py`: `floors[channel.id] =`; r1 `src/probos/cognitive/ward_room_read_shadow.py`: `floor = (floors or {}).get(channel_id)` |
| The source's row reads the same floors, from the gather, so a shorter list later does not reach it | r1 `src/probos/cognitive/perception_receipts.py`: `int(bool(read.floors))` |
| A think that fails or stays silent does not start the cooldown | r1 `src/probos/proactive.py`: `self._last_proactive[agent.id] = time.monotonic()`, the one assignment to it, after `_post_to_ward_room`; the two earlier returns stand above it |
| A skipped think and a correction have no `read_at` | r1 `src/probos/proactive.py`: `READ_SKIPPED, context_parts)`, twice and without `receipt`; r1 `src/probos/cognitive/ward_room_read_shadow.py`: `READ_RECOVERY, recovered=count)` |
| The counter's reads: one SELECT for the positions, one statement WITH for a list | `src/probos/ward_room/messages.py`: `SELECT channel_id, last_seen FROM memberships`; `src/probos/ward_room/threads.py`: `"WITH newest AS ("` |
| The ids of a cycle's posts are kept with the cycle | `src/probos/cognitive/journal.py`: `CREATE TABLE IF NOT EXISTS cycle_posts` |
| The Captain's erase by id, and what it needs | `src/probos/ward_room/service.py`: `async def erase_record`, `PRAGMA secure_delete=ON`; `src/probos/ward_room/erase.py`: `if not root.exists():  # nothing was ever pruned` |
| The counts of the facade and the profiles | `docs/development/config-facade-baseline.yaml`: `field_definitions: 1949`, `canonical_dump_leaves: 1951`; `docs/development/config-profiles.yaml`: `boolean_fields_reachable: 471` |
| The default cooldown and interval | `src/probos/config.py`: `cooldown_seconds: float = 300.0`, `interval_seconds: float = 120.0` |
| The stand-ins of T-1 | `tests/test_ad1438_ward_room_read_shadow.py`: `class Agent:`, `def answer(`, `def _vessel(`, `async def _get(`, `def _journal_row(`; `tests/test_ad1444_context_ages.py`: `async def _stocked_ship`, `async def _prompts`, `def _break`; `tests/test_bf925_event_log_window.py`: `async def _write_at` |
| AD-1451 adds no setting; its count of fields does not meet T-2's | its contract's header: `no new setting, no route, no event type` |

## 14. Absence Verified (2027-01-01)

Each search is over the tree of the header unless it says r2.

```
CLAIM: nothing writes or reads the table but the journal's own methods, the counter and one route
RUN:   Grep, r2 src, pattern: ward_room_reads|read_receipt|ReadReceipt|ward_room_read
       Grep, src tests scripts, pattern: \.settle\(|read_shadow\b|_settle_ward_room_reads|get_ward_room_read_totals|
       record_ward_room_reads|WardRoomReadShadow\(
FOUND: journal.py, ward_room_read_shadow.py, proactive.py, ward_room_router.py (note_pushed), finalize.py,
       routers/journal.py, config.py and the declaration; in tests AD-1438's and BF-1174's files
HOLDS: yes

CLAIM: no crew tool reads the journal, and no cognitive module reads this table
RUN:   Grep, src/probos/tools, case ignored, pattern: ward_room_reads|perception|journal
       Grep, tools agents routers mcp and five modules of cognitive, pattern: cognitive_journal\b
FOUND: in tools three times the PRAGMA journal_mode and one comment; elsewhere calls of other methods of the journal
       (record, get_recent_chain_traces, get_reasoning_chain and the like)
HOLDS: yes, for a tool and a method of the ship; not looked at: what a program that a crew member runs can open, and
       whether one could call the ship's own API

CLAIM: the Ward Room has no hash chain
RUN:   Grep, src/probos, pattern: row_hash|prev_hash, listing files
FOUND: workforce.py, tools/executor.py, substrate/event_log.py, identity.py, cognitive/crew_session.py,
       cognitive/crew_orchestrator.py
HOLDS: yes, for these names; the security audit log has its own names and is no source of a think

CLAIM: no existing test compares a whole row or the columns of the table
RUN:   Grep, tests, pattern: ward_room_reads (three files); and for sqlite_master|PRAGMA table_info|SELECT \* in the
       journal's test files
FOUND: AD-1438's file (SELECT *, then named columns), AD-1448's (the kind), AD-1347 S4's (a function's name); the
       others name other tables
HOLDS: yes, for these searches; the broad gate covers the rest

CLAIM: the new names are free
RUN:   Grep, r2 src, pattern: ITEM_KEYS|perception_receipt|PerceptionReceipt|_notes_readings|read_row\b|LIST_LIMITS|
       _write_receipt|_RECEIPT_COLUMNS|has_receipt_columns|read_failed\b|at_limit
FOUND: read_failed of the records watch and its command, and error codes that end in read_failed (three routers, one
       tool, the workspace store); nothing else
HOLDS: yes

CLAIM: the names of the repair are free
RUN:   Grep, r1 src, pattern: get_perception_rows|without_receipt|_record_think|ReceiptJournal|ad1454-think-records
FOUND: nothing
HOLDS: yes. `limit_reached` is a word of other reports too (cognitive/run_evidence.py); here it is a key of one answer

CLAIM: no test builds a settings object by hand that the changed condition in finalize would break
RUN:   Grep, tests, pattern: ward_room_read_positions|proactive_cognitive=SimpleNamespace|
       proactive_cognitive = SimpleNamespace
FOUND: real SystemConfig objects only
HOLDS: yes, for these spellings; a mock's value is not True, and the condition asks for that

CLAIM: the number is free
RUN:   scripts/ad_ceiling.py; git log --all --oneline --grep=AD-1454
FOUND: CEILING AD-1453, NEXT AD-1454; no commit
HOLDS: yes
```

**Not verified:** I ran nothing, so each result above is a reading. The bytes of a row are an estimate until R6. Which digests of the facade baseline change with the reworded description is not known; a changed description alone may or may not move one. How long a commit of the journal takes on the vessel was not measured, and no live data was read. That two thinks at one time give equal contexts is read from the gather; if `test_on_the_agent_gets_what_it_gets_when_off` fails for `nothing`, look first at which key differs, because then the rig and not the change is the cause.

**If the build fails,** the first search: `grep -n "_context_ages" src/probos/proactive.py` in the base that was found. In candidate r2 it shows 15 lines: three for the setting itself, nine conditions in the table of section 3, and three that write the ages and stay. A repair of AD-1453 that moved one shows there.

**Existing names that hold one of the letter groups this contract avoids:** one, pytest's own type of `caplog`, `pytest.LogCaptureFixture`, in three signatures of T-1.

## 15. Prior Art and Blind Spots

**Inside.** AD-1438 (the table, the counter and its rig), AD-1453 (the readings; its section 10a was written for this slice), BF-1174 (positions), AD-1393 (a cycle's cause and posts, which the last test of S3 follows), AD-1360 (the cycle's id), AD-1448 (the declaration), AD-1445 (the erase). `docs/development/ship-ledger.md` is taken from the issue's own account of it. `docs/research/reference-projects.md`: considered, deferred; this slice is plumbing between two parts of the ship.

**Outside,** two searches, read from search results only. The OpenTelemetry conventions for generative AI mark the text of messages as opt-in, because it can hold personal data ([spans](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/index.md)). **Adopted:** a receipt has no text at all, so nobody has to opt out. [Provena](https://pypi.org/project/provena/) records each call that adds to a context with a hash of its content and chains the records. **Not taken:** a hash of a short text can be tested against a guess, which an erase should rule out, and the issue's comment puts the proof later. A survey of provenance for agents ([arXiv 2606.04990](https://arxiv.org/html/2606.04990)) treats retrieved documents and memory reads as parts of one trace. **Considered, deferred:** memories as a source are S3.

**Blind spots, and what was decided:**

- **A receipt says what was handed over, not what was attended to.** The names say "shown"; use is not measured here, and a proxy for it is left to the epic (section 2.5).
- **A think that is cancelled after its answer,** while its notices or read positions are being settled, still leaves a receipt with the outcome `thought`: the write stands in the `finally`, and AD-1453 has kept the readings by then. That part is read from the code. What T-1 drives is a cancellation inside the records themselves, between an INSERT and its commit, for each of the two (section 2.10).
- **A stop waits for the records.** With receipts on, a stop of the loop takes as long as two writes and the counter's lists. That was not measured. Today it waits for none of it when the cancellation lands there.
- **The gather finds a full list, and each post it chose is gone at its second read.** BF-1174 then passes nothing and keeps no floor, so the source's row says `at_limit` 0 for a view in which nothing of that channel was shown. It needs an erase of the newest posts between two reads that follow each other; retention takes old ones. Left as it is: the marker does not move, and the next think reads the channel again.
- **A retry after an error of the model link** gives the same context again. There is one receipt, with the outcome of the last try.
- **The context can be cut later,** when a prompt is over its limit. `shown` is what the gather handed over. No cut of these sections was looked for; S3 should look.
- **Two thinks of one agent at the same instant** would share `agent_id` and `read_at`. The loop takes its agents one after another; the cycle's id tells them apart where an answer came.
- **A clock that was set back** can make `read_up_to` of a failed source later than `read_at`. AD-1453's line then says "age unknown" to the agent; the receipt keeps both times as they were read, and `read_failed` does not depend on them.
- **A correction row** (AD-1438) belongs to no think and carries no receipt columns. The report of #2311 is unchanged by that, and the new route gives the row in `without_receipt`, with its `recovered`.
- **The number of values in one INSERT** grows from 10 to 16 for each row. With the counter's 64 corrections and a dozen channels that is about 1,200, over the limit of SQLite before 3.32 (999) and far under the present one (32,766).
- **Two settings for one counter** could surprise: receipts on with `ward_room_read_positions: off` counts. The setting's text and the route's say so.
