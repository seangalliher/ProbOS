# AD-1447: a Ward Room reply can name an event of the event log as its source

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect`, 2027-01-01, after review round 1
**Revised by:** `claude-architect`, 2027-01-01, after review round 2
**Revised by:** `claude-architect`, 2027-01-01, a last repair of wording before review round 3
**Status:** drafted by reading. I ran no test and imported nothing: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2320 (part of the epic #2310). **This change ends it:** it is slice 2, after AD-1443.
**Dependencies:** AD-1445 and AD-1446 (#2359), whose merges must be in the base. **Read at:** commit `35c0c8518e6fa98e1e3f14c1a186293d338f38f3`, tree `3aaf410a54139e1c4fdab1cad22da0eb5426225d` (2026-12-31), which is AD-1446 as a candidate. **The builder records the tree id of the base it finds first.** That base is allowed if every existing path of C1 is the same there as at the commit above and each SEARCH matches once; the trackers are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1447, given by the orchestrator (AD-1446 is the highest one drafted; section 14).
**Kind:** one slice. Ten changed source files, two generated documents, one new test file, one changed test file, no new setting, no table, no column. **Size:** 35 edit blocks in `src/`, 2 in `tests/`, 2 tracker blocks, 1 new file (20 test functions, 33 cases).

Design: holds: the event is read by the governed read that the agent's own tool uses, for the caller that the tool registry would name, so this change decides nothing about who may read the event log.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

A reply can name a post or a record as its source (AD-1443). It cannot name an event, although #2320 asks for "the post, record or event the claim came from". A crew member who read in the event log that a relay tripped can only say so, and the next reader cannot check it. An `event:` reference is refused today, because no governed read gives one event by its id.

## 2. Decisions

### 2.1 The form

`event:<id>`, where the id is the number that `event_log_query` gives as a row's `id`: a whole number of 1 to 18 digits, without a leading zero. It is stored in `posts.origin_ref` as `event:<id>`. The column holds text already, so nothing migrates.

- **An older post** is unchanged and reads as before. The one exception is a well-formed `event:` text in its column: it read as unseen and is now shown to those who may read that event. No write through the Ward Room could store one before this change, because the write refused it.
- **A stored `event:` text that is malformed,** or one on a vessel without this read, gives the line of an unseen source and raises nothing (T-1: `test_a_stored_event_reference_never_breaks_a_lookup`, green on the base too: the code of today reads an `event:` text in the same way).

### 2.2 An id can name two events, and how that is handled

The table is `events`, its id `INTEGER PRIMARY KEY AUTOINCREMENT`. The prune and `wipe` delete rows and leave the counter, so within one file no id is used twice. **But a soft reset deletes the file `events.db` and keeps `ward_room.db`** (`RESET_TIERS`, tier 1). The new log counts from 1 again, and an old `event:12` would show a stranger's event. My consult had missed this.

**So an event that is later than the reply that names it is no source of it.** Every event of a new log is later than every reply from before the reset. The reply's own time is stored already, so nothing more is kept (T-1: `test_an_event_of_a_later_log_is_not_the_source`). "Later" means by more than a millisecond: the log rounds its times and the reply does not, so an event and a reply of one clock tick can differ either way. **Limit:** the two times come from the host's clock. If it was set back between the event and the reply, the source reads as unseen; if it was set back after a reset, an old reply could show a new event.

### 2.3 Who may see it: no second rule

`GovernedEventLogRead` gains `read_event(event_id, caller=...)` beside `read`. It calls the same `event_log_refusal`, hands on a row in the same bounded and redacted form, and asks for the same audit. Without a committed audit row no event is given.

**Who the reader is to the event log** is established as for the tool:

| What | For the agent's own tool | For a reply's source |
|---|---|---|
| department, rank | `resolve_agentic_identity` (registry, ontology, trust) | the same function |
| permission held | `ToolRegistry.resolve_permission` on `event_log_query`, with the Captain's grants and switch-offs | the same method |
| the rule | `event_log_refusal` | the same function |
| without the tool (`agentic_dispatch.orchestrator_enabled` off) | no tool | no event can be named or shown, and none is read |

AD-1443's lookup knows a reader by its Ward Room id alone. It learns nothing more: the id goes to the reader of sources, which asks the two services above.

T-1 compares the two answers for 72 agents, each department with each rank and each word of the Captain, through the real registry and the real tool (`test_a_reply_shows_an_event_to_exactly_those_whose_own_tool_gives_it`), and for the rule's own inputs (`test_one_event_is_refused_and_answered_as_a_window_is`).

**Two differences from a tool call, neither about access.** The Captain's stop refuses a stopped agent's tool calls; it is not asked here, as it is not for the other sources. A refusal here raises no `TOOL_PERMISSION_DENIED` event: the agent asked for a reply and not for a tool, and that event feeds the signal for missing tools.

**Why beside `read` and not a request key.** A key `event_id` in the shared request would reach `OracleService.read_event_log` and the tool, and would change what the tool accepts. The method has one caller.

### 2.4 When the rule is asked

As for the other sources, by the one function `_origin_of`: for the author at the write, and for each reader at each lookup. A write by the API asks once. A crew reply asks at most twice, the second time only if the first accepted the reference (AD-1443; 2.6). A lookup of a reply asks at most once.

- **At the write:** the one text `ORIGIN_REFUSED` for an event that is hidden, missing or malformed. Its words now name the third form.
- **At the read:** the one line of an unseen source for an event that this reader may not read, that was pruned, or whose log is not open. The line keeps its words, "no post or record you can see matches it": an event is a record of the log, and a line of its own would tell the reader which kind was hidden.

**The rule comes before the row.** A refused reader costs no query, and the audit attempt says `denied` whether or not the event exists. The time is not equal, as AD-1443 says of the other sources.

**What is new: a lookup can write.** For a reply whose source is an event, a lookup makes at most one governed read: at most one content query by the exact id (none for a refused reader) and at most one audit attempt. For another reply it makes none (T-1: `test_other_sources_ask_the_event_log_nothing`).

**An audit attempt is not yet a row.** The attempt is one call of `audit_governed_query`, which appends to the event log: a transaction that reads the tail of the chain, inserts and commits. `GovernedEventLogRead.read_event` makes one for each read that it refuses, that fails or that it answers, and none when the store says that the log is not open. An attempt that does not commit leaves no row; a refusal stays a refusal then, and an answer is withheld (T-1: `test_a_read_that_goes_wrong_shows_none_and_logs_no_content`, `no-audit`). **So no audit row is written** when the reader's id is no registered agent, when the vessel has no reader of events, when the stored text is malformed, when the log is not open, or when the append fails; no event is shown in any of these cases.

The row holds the reader's id, department and rank, the outcome, the parameter name `event_id`, counts and whether the row was cut. It does not hold the number of the event that was asked for, or any text of it (T-1: `test_neither_the_post_nor_the_log_holds_the_event`, for the text). An audit of a refusal under `event_log_query` can therefore come from a lookup; that name tells the two apart.

### 2.5 What the reader sees

```text
Source: event 42 (system/relay_tripped), agent forge-1, at 2026-12-31 22:10 UTC. The event log has the whole row.
Source text: Relay 4 is at 93 percent of its rated load. {"load": 93}
```

Id, category, name, agent, time, detail and data, as the governed read gives them. What follows `Source: ` and what follows `Source text: ` are each cut to 400 characters. Not shown: agent type, pool, correlation id and parent event; the reader's own tool has them. `cite` is empty, as for a record: the content firewall asks where a hexadecimal id or a `thread <id>` comes from, and a decimal number is neither.

**Known secrets are masked first, and the line is cut after that.** `_event_origin` hands the name and the agent on as the governed read gave them, `masked_lookup` masks the whole line, and `_origin_lines` cuts it. A cut in `_event_origin` would come before the masking and could leave the first characters of a secret (review round 1, F1; T-1: `test_a_known_secret_is_masked_before_a_long_label_is_shown`).

- **The two labels stay bounded without a cut of their own.** `_governed_row` gives at most 128 characters each of category and event, and 256 of the agent (S-2.1), so the name is at most 257 long.
- **Where the last sentence goes when the line is cut.** The line's own words take 76 characters and the id at most 18, so name and agent together can take 306 after masking before anything is lost. Beyond that the end of the line goes first: the sentence "The event log has the whole row.", then the time, and the line ends in `...`. That is accepted: the id stands at the start of the line, and a reader who sees the event can ask its own tool for the rest.
- **Limit.** The governed read's own bounds (128, 256, and 512 for the detail) are applied in the event log, before any masking. A secret that lies across one of them is cut there, in the reader's own `event_log_query` as well. Recorded as R2 in section 9a.

### 2.6 No new setting, and the note names the form

`ward_room.reply_source_enabled` gates the teaching, and the event rule gates the reading. A second switch would protect nothing. **The note changes,** because a form that no one is told of would stay unused: with the setting on, the one paragraph of AD-1443 names the third form. **With the setting off the prompt is byte-identical** (AD-1443's `test_the_prompt_names_sources_only_where_a_tag_is_read`, unchanged).

**What "off" means, and what it does not.** Off keeps the prompt as it was and teaches nothing. The reading and the tags work as they do for posts and records since AD-1443, whatever the setting is: `take_source` and `readable_origin` do not ask it. So with the setting off, a `[SOURCE event:42]` that a model writes untaught is taken off the reply's text, where it stayed in before this change. It is checked for its author and stored if that author may read the event; if not, the reply is posted without a source.

**That check is at most two governed reads.** The extractor makes the first (`proactive.py`: `readable_origin`). It hands the reference to `create_post` only if the first accepted it, and only then does the write make the second (`ward_room/service.py`: `_checked_origin` returns at once without a reference).

- A refused author or a missing event costs one governed read, and there is no second.
- An author id that is no registered agent, or a vessel without a reader of events, costs none.
- If the second refuses after the first accepted, because the event went or the second audit did not commit, the reply is posted without a source and nothing is read a third time.

Each governed read makes at most one audit attempt, and an attempt is not yet a row (2.4).

**This needs no case of its own.** `test_a_crew_reply_names_an_event_and_another_reader_sees_it` runs in that state already: the configuration that AD-1443's `_crew_says` gives the extractor has no `reply_source_enabled`, which counts as off. It is red on the base, and it would turn red if the tag were ever read only while the setting is on.

### 2.7 What keeps the files of AD-1445 and AD-1446 untouched

`ward_room/service.py` takes one reader of sources, by `attach_record_origins`. `RecordOrigins` gains an optional reader of events, so the service is not edited. **The price:** the method's name and docstring still speak of records only. The next change of that file can put the words right; nothing depends on them.

### 2.8 Rejected, each heavier than the issue needs

- **A wider access for replies:** who reads the event log is the Captain's decision (#1982). This change does not touch it.
- **The event's text stored with the reply:** a copy would outlive the prune and the rule.
- **The event's time or hash inside the reference:** the reply's own time answers the same question (2.2).
- **The `get_event_chain` read:** it asks no rule and redacts nothing.
- **A link to the stop or to the tool's whole call path:** see 2.3.
- **Separate fields for the name and the agent in `OriginView`,** each masked and then cut: it would keep the last sentence in every case, at the price of two fields, two more maskings and a second form of the line. The one cut that exists already is enough (2.5).
- **The same repair for a post's line in this change:** `_post_origin` of AD-1443 cuts the author and the channel's name before the masking too. Without those two cuts, every label of every source would be cut once, after the masking. It would cost one more block, a test and two mutants, in a function that this change does not touch. Recorded as R3 in section 9a. A record's line has no cut of its own.

### 2.9 Why it is one slice

One read, one form, one wiring; no table, no route, no setting, no screen. It fits one gate and leaves nothing of the issue.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-10, T-1, T-2 and the two generated documents, subject `AD-1447: a Ward Room reply can name an event of the event log as its source (#2320)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2320.`

**Generated documents, after the blocks of C1 (two):** `PY scripts/gen_config_reference.py`, then `PY scripts/check_config_facade.py --update-baseline`. Expected:

- **`docs/development/config-reference.md`:** one changed row, `reply_source_enabled`, with the words of S-9.
- **`docs/development/config-facade-baseline.yaml`:** exactly two changed lines, the `schema_sha256` of `SystemConfig` and of `WardRoomConfig`. That digest is taken over the model's JSON schema, which holds each field's description. `field_definitions`, `canonical_dump_leaves` and `canonical_dump_sha256` stay (the orchestrator's build r2c, tree `28bb12b923b971a038fd7a96e7b972142ae54b77`, shows these two lines and no other).

Anything else in these two diffs is a stop. Two tests of G3 hold them: `test_config_reference_current` and, in `test_ad1270e1_config_facade`, `test_check_is_green_on_the_committed_baseline`. No other generated document or baseline of C1 moves, the profiles and the store baseline included: no setting, table, route, event type or SQL write is added, and section 14 lists what reads a setting's words.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than the two blocks of T-2, that needs a change to pass; an import cycle; any run that would touch the vessel's live data.

### S-1: `src/probos/protocols.py` (1 block)

Base `:179`. The protocol of the window read is extended; a second, narrow protocol would have the same one implementer, `EventLog`, and the same one caller, `GovernedEventLogRead`, so it would separate nothing. What this means for the stand-ins in `tests` is in section 14.

SEARCH:
```python
    async def query_governed(self, spec: EventLogQuerySpec) -> EventLogQueryBatch: ...
```
REPLACE:
```python
    async def query_governed(self, spec: EventLogQuerySpec) -> EventLogQueryBatch: ...

    async def query_governed_event(self, event_id: int) -> EventLogQueryBatch: ...  # AD-1447 (#2320)
```

### S-2: `src/probos/substrate/event_log.py` (4 blocks)

The columns and the handling of one stored row move out of `query_governed`, so that the read by id gives the same row. What `query_governed` returns does not change. The moved code has the same steps in the same order, and it is not the same text: lines are wrapped differently, and the nine "was it cut" flags of a row are joined inside `_governed_row` before the window joins them to its own. Existing tests hold the window's answers, among them `test_query_governed_conjoins_filters_normalizes_utc_and_orders_ties`, `test_query_governed_normal_and_aggregate_use_201st_row_sentinel` and `test_tool_projects_exact_rows_redacts_and_caps_raw_and_serialized_data` in `tests/test_ad1129_eventlog_query_tool.py`, and `tests/test_ad1400_a3_a_lone_surrogate_in_a_stored_row.py` (G2).

S-2.1, the two shared parts (base `:391`).

SEARCH:
```python
def _validate_governed_spec(
    spec: EventLogQuerySpec,
```
REPLACE:
```python
#: AD-1447: the columns of a governed read, each cut in SQL before it is loaded. A condition follows.
_GOVERNED_SELECT = (
    "SELECT id, "
    "substr(timestamp, 1, 65) AS timestamp, "
    "substr(category, 1, 129) AS category, "
    "substr(event, 1, 129) AS event, "
    "substr(agent_id, 1, 257) AS agent_id, "
    "substr(agent_type, 1, 129) AS agent_type, "
    "substr(pool, 1, 129) AS pool, "
    "substr(detail, 1, 513) AS detail, "
    "substr(correlation_id, 1, 257) AS correlation_id, "
    "parent_event_id, "
    "CASE "
    "WHEN data IS NULL THEN NULL "
    f"WHEN length(CAST(data AS BLOB)) <= {_MAX_RAW_DATA_BYTES} THEN data "
    "ELSE '{\"_truncated\":true}' END AS data "
    "FROM events WHERE "
)


def _governed_row(raw_row: tuple[object, ...]) -> tuple[EventLogQueryRow, object, bool]:
    """AD-1447: one row of ``_GOVERNED_SELECT``, bounded and redacted; its decoded data; and whether it was cut."""
    if len(raw_row) != 11:
        raise ValueError("event_log_query_invalid:stored_row")
    row_id = raw_row[0]
    parent_event_id = raw_row[9]
    if type(row_id) is not int:
        raise ValueError("event_log_query_invalid:stored_id")
    if parent_event_id is not None and type(parent_event_id) is not int:
        raise ValueError("event_log_query_invalid:stored_parent_id")
    category, category_truncated = _bounded_redacted_text(raw_row[2], 128)
    event, event_truncated = _bounded_redacted_text(raw_row[3], 128)
    agent_id, agent_id_truncated = _bounded_optional_text(raw_row[4], 256)
    agent_type, agent_type_truncated = _bounded_optional_text(raw_row[5], 128)
    pool, pool_truncated = _bounded_optional_text(raw_row[6], 128)
    detail, detail_truncated = _bounded_optional_text(raw_row[7], 512)
    correlation_id, correlation_truncated = _bounded_optional_text(raw_row[8], 256)
    decoded, data, data_truncated = _decode_event_data(raw_row[10])
    row = EventLogQueryRow(
        id=row_id,
        timestamp=_parse_stored_timestamp(raw_row[1]),
        category=category,
        event=event,
        agent_id=agent_id,
        agent_type=agent_type,
        pool=pool,
        detail=detail,
        correlation_id=correlation_id,
        parent_event_id=parent_event_id,
        data=data,
    )
    row, row_truncated = _fit_row_to_byte_cap(row)
    return row, decoded, any(
        (
            category_truncated,
            event_truncated,
            agent_id_truncated,
            agent_type_truncated,
            pool_truncated,
            detail_truncated,
            correlation_truncated,
            data_truncated,
            row_truncated,
        )
    )


def _validate_governed_spec(
    spec: EventLogQuerySpec,
```

S-2.2, the window's statement (base `:996-1014`).

SEARCH:
```python
        sql = (
            "SELECT id, "
            "substr(timestamp, 1, 65) AS timestamp, "
            "substr(category, 1, 129) AS category, "
            "substr(event, 1, 129) AS event, "
            "substr(agent_id, 1, 257) AS agent_id, "
            "substr(agent_type, 1, 129) AS agent_type, "
            "substr(pool, 1, 129) AS pool, "
            "substr(detail, 1, 513) AS detail, "
            "substr(correlation_id, 1, 257) AS correlation_id, "
            "parent_event_id, "
            "CASE "
            "WHEN data IS NULL THEN NULL "
            f"WHEN length(CAST(data AS BLOB)) <= {_MAX_RAW_DATA_BYTES} THEN data "
            "ELSE '{\"_truncated\":true}' END AS data "
            "FROM events WHERE "
            + " AND ".join(conditions)
            + f" ORDER BY timestamp {direction}, id {direction} LIMIT ?"
        )
```
REPLACE:
```python
        sql = (
            _GOVERNED_SELECT
            + " AND ".join(conditions)
            + f" ORDER BY timestamp {direction}, id {direction} LIMIT ?"
        )
```

S-2.3, the window's rows (base `:1030-1075`).

SEARCH:
```python
        for raw_row in usable_rows:
            if len(raw_row) != 11:
                raise ValueError("event_log_query_invalid:stored_row")
            row_id = raw_row[0]
            parent_event_id = raw_row[9]
            if type(row_id) is not int:
                raise ValueError("event_log_query_invalid:stored_id")
            if parent_event_id is not None and type(parent_event_id) is not int:
                raise ValueError("event_log_query_invalid:stored_parent_id")
            category, category_truncated = _bounded_redacted_text(raw_row[2], 128)
            event, event_truncated = _bounded_redacted_text(raw_row[3], 128)
            agent_id, agent_id_truncated = _bounded_optional_text(raw_row[4], 256)
            agent_type, agent_type_truncated = _bounded_optional_text(raw_row[5], 128)
            pool, pool_truncated = _bounded_optional_text(raw_row[6], 128)
            detail, detail_truncated = _bounded_optional_text(raw_row[7], 512)
            correlation_id, correlation_truncated = _bounded_optional_text(
                raw_row[8], 256
            )
            decoded, data, data_truncated = _decode_event_data(raw_row[10])
            row = EventLogQueryRow(
                id=row_id,
                timestamp=_parse_stored_timestamp(raw_row[1]),
                category=category,
                event=event,
                agent_id=agent_id,
                agent_type=agent_type,
                pool=pool,
                detail=detail,
                correlation_id=correlation_id,
                parent_event_id=parent_event_id,
                data=data,
            )
            row, row_truncated = _fit_row_to_byte_cap(row)
            truncated = truncated or any(
                (
                    category_truncated,
                    event_truncated,
                    agent_id_truncated,
                    agent_type_truncated,
                    pool_truncated,
                    detail_truncated,
                    correlation_truncated,
                    data_truncated,
                    row_truncated,
                )
            )
```
REPLACE:
```python
        for raw_row in usable_rows:
            row, decoded, row_truncated = _governed_row(raw_row)
            truncated = truncated or row_truncated
```

S-2.4, the read by id (base `:1118`).

SEARCH:
```python
    async def audit_governed_query(self, audit: EventLogQueryAudit) -> bool:
        """Append content-free governance metadata for one query attempt."""
```
REPLACE:
```python
    async def query_governed_event(self, event_id: int) -> EventLogQueryBatch:
        """AD-1447 (#2320): the event with this id as ``query_governed`` gives a row, or a batch without rows.

        It asks no access rule, as ``query_governed`` asks none: ``GovernedEventLogRead`` stands in front of both.
        """
        if type(event_id) is not int or not 1 <= event_id <= _INT64_MAX:
            raise ValueError("event_log_query_invalid:event_id")
        rows: tuple[EventLogQueryRow, ...] = ()
        truncated = False
        if self._db is not None:
            async with self._db.execute(_GOVERNED_SELECT + "id = ?", (event_id,)) as cursor:
                raw_row = await cursor.fetchone()
            if raw_row is not None:
                row, _, truncated = _governed_row(tuple(raw_row))
                rows = (row,)
        return EventLogQueryBatch(
            available=self._db is not None,
            rows=rows,
            matched_count=len(rows),
            scanned_count=len(rows),
            truncated=truncated,
            aggregate=None,
        )

    async def audit_governed_query(self, audit: EventLogQueryAudit) -> bool:
        """Append content-free governance metadata for one query attempt."""
```

### S-3: `src/probos/tools/event_log_access.py` (1 block)

Base `:4`.

SEARCH:
```python
``GovernedEventLogRead`` checks it again for every caller of ``OracleService.read_event_log``.
```
REPLACE:
```python
``GovernedEventLogRead`` checks it again for every caller of ``OracleService.read_event_log``, and each time it is asked
for an event that a Ward Room reply names as its source (AD-1447).
```

### S-4: `src/probos/tools/event_log_query_tool.py` (1 block)

Base `:410-415`. The end of `read` becomes `_audited`, which both reads use; its lines after the block stay as they are.

SEARCH:
```python
            returned_count=int(output["returned_count"]),
            truncated=bool(output["truncated"]),
        )
        try:
            if await self._audit_sink.audit_governed_query(audit) is not True:
                raise RuntimeError("governance audit did not commit")
```
REPLACE:
```python
            returned_count=int(output["returned_count"]),
            truncated=bool(output["truncated"]),
        )
        return await self._audited(audit, output)

    async def read_event(self, event_id: int, *, caller: EventLogCaller) -> EventLogReadResult:
        """AD-1447 (#2320): one event by its id for ``caller``, by the rule, the bounds and the audit of ``read``.

        The output is ``{"event": row}``, the row as ``read`` gives it, or ``{"event": None}`` when the log holds no such
        event. The rule is asked before the row, so a refusal says nothing about what exists.
        """
        denied = event_log_refusal(caller.department, caller.rank, caller.held)
        if denied is not None:
            await self._record_attempt(caller, "denied", ("event_id",))
            return EventLogReadResult.refused("denied", denied)
        try:
            batch = await self._reader.query_governed_event(event_id)
            if not batch.available:
                return EventLogReadResult.failed("unavailable", "the EventLog has not started")
            row = _row_to_output(batch.rows[0]) if batch.rows else None
        except Exception as exc:
            logger.warning(
                "AD-1447: the governed read of one event did not complete (%s); no event is returned",
                type(exc).__name__,
            )
            await self._record_attempt(caller, "failed", ("event_id",))
            return EventLogReadResult.failed("failed", f"the EventLog query did not complete ({type(exc).__name__})")
        audit = EventLogQueryAudit(
            actor_id=caller.actor_id,
            department=caller.department,
            rank=caller.rank,
            outcome="success",
            parameter_names=("event_id",),
            window_seconds=None,
            aggregate="none",
            matched_count=batch.matched_count,
            returned_count=len(batch.rows),
            truncated=batch.truncated,
        )
        return await self._audited(audit, {"event": row})

    async def _audited(self, audit: EventLogQueryAudit, output: dict[str, object]) -> EventLogReadResult:
        """``output`` once its audit is recorded. Without that record the rows are withheld."""
        try:
            if await self._audit_sink.audit_governed_query(audit) is not True:
                raise RuntimeError("governance audit did not commit")
```

### S-5: `src/probos/ward_room/origins.py` (12 blocks)

S-5.1, the docstring and the imports (base `:3-19`).

SEARCH:
```python
A reply can name one source: ``post:<id>`` (a reply, or a thread by its opening post) or ``record:<path>`` with an
optional ``@<revision>`` (Ship's Records, the form of AD-1145). This module holds the forms, the tag a crew member puts
into its ``[REPLY]`` block, the reader of records and the note that teaches the tag. Whether a reader may see a source is
decided by ``ward_room/lookup.py``, which asks the same question when a reply is written and when it is read.

An event is no source yet: no governed read gives one event by its id.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final, Protocol
```
REPLACE:
```python
A reply can name one source: ``post:<id>`` (a reply, or a thread by its opening post), ``record:<path>`` with an
optional ``@<revision>`` (Ship's Records, the form of AD-1145) or ``event:<id>`` (the EventLog, AD-1447). This module
holds the forms, the tag a crew member puts into its ``[REPLY]`` block, the readers of records and events and the note
that teaches the tag. Whether a reader may see a source is decided by ``ward_room/lookup.py``, which asks the same
question when a reply is written and when it is read.

An event is read by the governed read of ``tools/event_log_query_tool.py``, for the caller that the agent's own
``event_log_query`` would see. Nothing here decides who may read the EventLog.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final, Protocol

if TYPE_CHECKING:
    from probos.tools.event_log_access import EventLogCaller, EventLogReadResult
```

S-5.2, the kind (base `:26`).

SEARCH:
```python
ORIGIN_RECORD: Final = "record"
```
REPLACE:
```python
ORIGIN_RECORD: Final = "record"
ORIGIN_EVENT: Final = "event"  # AD-1447
```

S-5.3, the refusal (base `:34`).

SEARCH:
```python
    "origin_ref names no post or record that this author can read; give post:<id> or record:<path>"
```
REPLACE:
```python
    "origin_ref names no post, record or event that this author can read; give post:<id>, record:<path> or event:<id>"
```

S-5.4, the note (base `:38-42`).

SEARCH:
```python
    "**Name your source.** If the claim in your reply comes from one post, thread or Ship's Records entry, put one line "
    "inside the [REPLY] block that names it: [SOURCE post:<id>] with the id of that post or thread (at least its first 8 "
    "characters), or [SOURCE record:<path>] with the path, which ends in .md. A reply without that line is shown as "
    "having no source, which is the honest answer when there is none."
```
REPLACE:
```python
    "**Name your source.** If the claim in your reply comes from one post, thread, Ship's Records entry or event of the "
    "event log, put one line inside the [REPLY] block that names it: [SOURCE post:<id>] with the id of that post or "
    "thread (at least its first 8 characters), [SOURCE record:<path>] with the path, which ends in .md, or "
    "[SOURCE event:<id>] with the number that event_log_query gave you as the event's id. A reply without that line is "
    "shown as having no source, which is the honest answer when there is none."
```

S-5.5, the tag (base `:46-48`).

SEARCH:
```python
#: Only the two forms are taken, so ``[source needed]`` and a tag for an event stay in the text. Models wrap tags in
#: backticks and asterisks (BF-120), so those go with it.
_SOURCE_TAG_RE = re.compile(r"[`*]{0,3}\[SOURCE\s+((?:post|record):[^\]\n]+)\][`*]{0,3}", re.IGNORECASE)
```
REPLACE:
```python
#: AD-1447: an EventLog id as the log gives it. Eighteen digits stay below the largest id that SQLite can hold.
_EVENT_RE = re.compile(r"event:\s*(?P<id>[1-9][0-9]{0,17})", re.IGNORECASE)
_TAG_KINDS: Final = (ORIGIN_POST, ORIGIN_RECORD, ORIGIN_EVENT)
#: Only these forms are taken, so ``[source needed]`` stays in the text. Models wrap tags in backticks and asterisks
#: (BF-120), so those go with it.
_SOURCE_TAG_RE = re.compile(
    r"[`*]{0,3}\[SOURCE\s+((?:" + "|".join(_TAG_KINDS) + r"):[^\]\n]+)\][`*]{0,3}", re.IGNORECASE,
)
```

S-5.6, an event as one reader may read it (base `:64-66`).

SEARCH:
```python
    path: str
    revision: int
    text: str
```
REPLACE:
```python
    path: str
    revision: int
    text: str


@dataclass(frozen=True)
class EventOrigin:
    """AD-1447: an event as one reader may read it now: ``name`` is its category and event, ``text`` detail and data."""

    name: str
    agent_id: str
    written_at: float
    text: str
```

S-5.7, what may be cited (base `:74`).

SEARCH:
```python
    now cite in a post of its own, or "" for a record.
```
REPLACE:
```python
    now cite in a post of its own, or "" for a record or an event (the content firewall asks about neither).
```

S-5.8, the reader's protocol (base `:84-87`).

SEARCH:
```python
class RecordOriginReader(Protocol):
    """Reads one record for one Ward Room id, or answers None when that id may not read it or it is not there."""

    async def read(self, reader_id: str, path: str) -> RecordOrigin | None: ...
```
REPLACE:
```python
class RecordOriginReader(Protocol):
    """Reads what a reply can name outside the Ward Room, for one Ward Room id: one record, or one event (AD-1447).

    Each answers None when that id may not read it or it is not there.
    """

    async def read(self, reader_id: str, path: str) -> RecordOrigin | None: ...

    async def read_event(self, reader_id: str, event_id: int) -> EventOrigin | None: ...
```

S-5.9, the parser's docstring (base `:91`).

SEARCH:
```python
    """The reference ``raw`` names, or None when it has neither form. It does not say whether the source exists."""
```
REPLACE:
```python
    """The reference ``raw`` names, or None when it has none of the forms. It does not say whether the source exists."""
```

S-5.10, the parser (base `:101`).

SEARCH:
```python
    kind, _, key = text.partition(":")
```
REPLACE:
```python
    event = _EVENT_RE.fullmatch(text)
    if event is not None:
        return AskedOrigin(ORIGIN_EVENT, event["id"])
    kind, _, key = text.partition(":")
```

S-5.11, the two readers (base `:121-126`).

SEARCH:
```python
class RecordOrigins:
    """``RecordOriginReader`` over Ship's Records: the store's own rules, for the reader that BF-679 gives an id."""

    def __init__(self, *, records: Any, reader_of: Callable[[str], tuple[str, str]]) -> None:
        self._records = records
        self._reader_of = reader_of
```
REPLACE:
```python
def _shown_fields(row: dict[str, Any]) -> EventOrigin:
    """AD-1447: what a reply's reader is shown of a row of the governed read."""
    texts = [row["detail"]] if row["detail"] else []
    if row["data"] is not None:
        texts.append(json.dumps(row["data"], ensure_ascii=False))
    return EventOrigin(
        name=f"{row['category']}/{row['event']}",
        agent_id=row["agent_id"] or "",
        written_at=datetime.fromisoformat(row["timestamp"]).timestamp(),
        text=" ".join(texts) or "(the event has no text)",
    )


class EventOrigins:
    """AD-1447 (#2320): one event of the EventLog for a Ward Room id.

    ``caller_of`` says who that id is to the EventLog, or None for one that is no agent. ``read`` is
    ``GovernedEventLogRead.read_event``: it applies the access rule and gives no event without a committed audit row.
    """

    def __init__(
        self,
        *,
        read: Callable[..., Awaitable[EventLogReadResult]],
        caller_of: Callable[[str], EventLogCaller | None],
    ) -> None:
        self._read = read
        self._caller_of = caller_of

    async def read_event(self, reader_id: str, event_id: int) -> EventOrigin | None:
        """The event as ``reader_id`` may read it. An exception is logged by its type alone and reads as no event."""
        try:
            caller = self._caller_of(reader_id)
            if caller is None:
                return None
            result = await self._read(event_id, caller=caller)
            row: Any = result.output["event"] if result.output is not None else None
            return _shown_fields(row) if row is not None else None
        except Exception as exc:
            logger.warning(
                "AD-1447: the event %s could not be read as a source for %s (%s)",
                event_id, reader_id, type(exc).__name__,
            )
            return None


class RecordOrigins:
    """``RecordOriginReader`` over Ship's Records: the store's own rules, for the reader that BF-679 gives an id.

    AD-1447: ``events`` reads the other kind. A vessel can have either without the other: ``records`` or ``events`` is
    then None, and nothing of that kind is there.
    """

    def __init__(
        self, *, records: Any, reader_of: Callable[[str], tuple[str, str]], events: EventOrigins | None = None,
    ) -> None:
        self._records = records
        self._reader_of = reader_of
        self._events = events

    async def read_event(self, reader_id: str, event_id: int) -> EventOrigin | None:
        """AD-1447: the event as ``reader_id`` may read it, or None."""
        return await self._events.read_event(reader_id, event_id) if self._events is not None else None
```

S-5.12, a vessel without records (base `:133`).

SEARCH:
```python
        if not record_path_accepted(path):
```
REPLACE:
```python
        if self._records is None or not record_path_accepted(path):
```

### S-6: `src/probos/ward_room/lookup.py` (9 blocks)

S-6.1, what a lookup writes (base `:22`).

SEARCH:
```python
A search that stops at a bound says so. Read-only: it writes nothing and emits no event.
```
REPLACE:
```python
A search that stops at a bound says so. Read-only: it writes nothing and emits no event, save at most one audit row in
the EventLog for a reply whose source is an event (AD-1447).
```

S-6.2, the sources (base `:38-40`).

SEARCH:
```python
AD-1443 (#2320): a found reply shows its source above its text, and what it said before its edits below it. The source is
asked for as this reader, by the rules that guard a post or a record (``_origin_of``): one the reader may not see and one
that is gone give the same line. ``readable_origin`` is the same question for an author who names a source.
```
REPLACE:
```python
AD-1443 (#2320): a found reply shows its source above its text, and what it said before its edits below it. The source is
asked for as this reader, by the rules that guard a post or a record (``_origin_of``): one the reader may not see and one
that is gone give the same line. ``readable_origin`` is the same question for an author who names a source.

AD-1447 (#2320): a source can be an event. The EventLog's governed read decides, and it leaves at most one audit row in
the EventLog for each such read. An event later than the reply that names it is no source of it.
```

S-6.3, the import (base `:59-60`).

SEARCH:
```python
from probos.ward_room.origins import (
    ORIGIN_NONE,
```
REPLACE:
```python
from probos.ward_room.origins import (
    ORIGIN_EVENT,
    ORIGIN_NONE,
```

S-6.4, the line of an unseen source keeps its words (base `:154`).

SEARCH:
```python
# AD-1443 (#2320): a reply's source, above its text, and its earlier texts, below it.
```
REPLACE:
```python
#: AD-1447: an event this much later than a reply is not yet later. The EventLog rounds its time to a microsecond, and a
#: reply's time is a float, so two times of one clock tick can differ either way.
_SAME_MOMENT_SECONDS = 0.001

# AD-1443 (#2320): a reply's source, above its text, and its earlier texts, below it. AD-1447: an event counts as a record
# in the line of an unseen source, so that line does not say which kind was given.
```

S-6.5, the reader of both kinds (base `:998`).

SEARCH:
```python
        self._records = records  # AD-1443: None: no record can be named or shown as a source
```
REPLACE:
```python
        self._records = records  # AD-1443, AD-1447: None: no record and no event can be named or shown as a source
```

S-6.6, the time of the reply goes along (base `:1100`).

SEARCH:
```python
        return replace(result, origin=await self._origin_of(requester, reply.origin_ref, archive_dir))
```
REPLACE:
```python
        named_at = reply.created_at or 0.0  # AD-1447: without a time no event can be shown to be earlier
        return replace(result, origin=await self._origin_of(requester, reply.origin_ref, archive_dir, named_at))
```

S-6.7, the one question (base `:1102-1103`).

SEARCH:
```python
    async def _origin_of(self, reader: str, origin_ref: object, archive_dir: Any) -> OriginView:
        """What ``reader`` sees under ``origin_ref``. Hidden, gone and malformed are one answer."""
```
REPLACE:
```python
    async def _origin_of(
        self, reader: str, origin_ref: object, archive_dir: Any, named_at: float = math.inf,
    ) -> OriginView:
        """What ``reader`` sees under ``origin_ref``. Hidden, gone and malformed are one answer.

        ``named_at`` is when the reply that holds it was written; a reply that is being written now gives none.
        """
```

S-6.8, the third kind (base `:1110-1111`).

SEARCH:
```python
        elif asked is not None:
            view = await self._record_origin(reader, asked.key, asked.revision)
```
REPLACE:
```python
        elif asked is not None and asked.kind == ORIGIN_EVENT:
            view = await self._event_origin(reader, int(asked.key), named_at)
        elif asked is not None:
            view = await self._record_origin(reader, asked.key, asked.revision)
```

S-6.9, the event (base `:1161`).

SEARCH:
```python
    async def _visible(self, requester: str, candidates: list[LookupCandidate]) -> list[LookupMatch]:
```
REPLACE:
```python
    async def _event_origin(self, reader: str, event_id: int, named_at: float) -> OriginView | None:
        """AD-1447: the event with this id as ``reader`` may read it now, if it is not later than ``named_at``.

        A soft reset deletes the EventLog and keeps the Ward Room. The new log counts from 1 again, so an old reply's id
        can come to name another event, and that one is later than the reply.
        """
        event = await self._records.read_event(reader, event_id) if self._records is not None else None
        if event is None or event.written_at - named_at > _SAME_MOMENT_SECONDS:
            return None
        who = f", agent {event.agent_id}" if event.agent_id else ""
        return OriginView(
            ORIGIN_SHOWN,
            ref=f"{ORIGIN_EVENT}:{event_id}",
            # Nothing is cut here: ``masked_lookup`` masks the line first, and ``_origin_lines`` cuts it after that.
            place=(
                f"event {event_id} ({event.name}){who}, at {_utc(event.written_at)}. "
                "The event log has the whole row."
            ),
            text=event.text,
        )

    async def _visible(self, requester: str, candidates: list[LookupCandidate]) -> list[LookupMatch]:
```

### S-7: `src/probos/startup/communication.py` (4 blocks)

**The construction of the readers is not guarded, on purpose.** Its neighbours are built in the same way: the three functions that register the tools for the event log, the Oracle and the records, and the `RecordOrigins` of AD-1443 that stood in this place. The constructors store what they are given, so only a coding defect or an injected fault makes one raise. The ship's start then stops and says so. A read that fails later is logged and reads as no event (T-1: `test_a_read_that_goes_wrong_shows_none_and_logs_no_content`). Recorded as R1 in section 9a.

S-7.1, a type (base `:29-30`).

SEARCH:
```python
    from probos.security.secret_masking import SecretMasker
    from probos.substrate.registry import AgentRegistry
```
REPLACE:
```python
    from probos.security.secret_masking import SecretMasker
    from probos.substrate.registry import AgentRegistry
    from probos.tools.event_log_access import EventLogCaller
```

S-7.2, who a reader is, and the wiring (base `:88-89`).

SEARCH:
```python
def _register_oracle_query_tool(
    *,
```
REPLACE:
```python
def _event_log_caller_of(
    *, registry: "AgentRegistry", ontology: Any, trust_network: Any, tool_registry: "ToolRegistry",
) -> "Callable[[str], EventLogCaller | None]":
    """AD-1447 (#2320): who a Ward Room id is to the EventLog, or None for one that is no registered agent.

    The department and the rank are those of an agentic run, and the permission is the one that the tool registry finds
    on ``event_log_query``, the Captain's grants and switch-offs included: what the agent's own call of that tool has.
    """
    from probos.cognitive.agentic_dispatch import AgenticIdentityUnresolved, resolve_agentic_identity
    from probos.tools.event_log_access import EventLogCaller

    def caller_of(agent_id: str) -> EventLogCaller | None:
        try:
            identity = resolve_agentic_identity(
                agent_id=agent_id, agent_registry=registry, ontology=ontology, trust_network=trust_network,
            )
        except AgenticIdentityUnresolved:
            return None
        held = tool_registry.resolve_permission(
            agent_id, "event_log_query",
            agent_department=identity.department, agent_rank=identity.rank, agent_types=[identity.agent_type],
        )
        return EventLogCaller(actor_id=agent_id, department=identity.department, rank=identity.rank, held=held)

    return caller_of


def _attach_reply_sources(
    *,
    ward_room: Any,
    tool_registry: "ToolRegistry",
    event_log_reader: "EventLogReaderProtocol | None",
    event_log_audit_sink: "EventLogQueryAuditSink | None",
    records_store: Any,
    registry: "AgentRegistry",
    ontology: Any,
    trust_network: Any,
) -> None:
    """AD-1443, AD-1447 (#2320): give the Ward Room what a reply can name as its source beside a post.

    A record is read under BF-679's reader identity. An event is read by the governed read, for the caller that the
    reader's own ``event_log_query`` would see; on a vessel without that tool no event can be named.
    """
    if ward_room is None or ontology is None:
        return
    from probos.cognitive.oracle_service import make_reader_identity_resolver
    from probos.tools.event_log_query_tool import GovernedEventLogRead
    from probos.ward_room.origins import EventOrigins, RecordOrigins

    events: EventOrigins | None = None
    if (
        event_log_reader is not None
        and event_log_audit_sink is not None
        and trust_network is not None
        and tool_registry.get("event_log_query") is not None
    ):
        events = EventOrigins(
            read=GovernedEventLogRead(reader=event_log_reader, audit_sink=event_log_audit_sink).read_event,
            caller_of=_event_log_caller_of(
                registry=registry, ontology=ontology, trust_network=trust_network, tool_registry=tool_registry,
            ),
        )
    if records_store is None and events is None:
        return
    ward_room.attach_record_origins(
        RecordOrigins(
            records=records_store,
            reader_of=make_reader_identity_resolver(registry=registry, ontology=ontology),
            events=events,
        ),
    )


def _register_oracle_query_tool(
    *,
```

S-7.3, the parameter (base `:395`).

SEARCH:
```python
    vessel_clock: Any = None,  # BF-1180 (#2337): the runtime's VesselClock, for the Ward Room's retention age
```
REPLACE:
```python
    vessel_clock: Any = None,  # BF-1180 (#2337): the runtime's VesselClock, for the Ward Room's retention age
    trust_network: Any = None,  # AD-1447 (#2320): the rank of a reader of events; None: no reply can name an event
```

S-7.4, the call (base `:914-924`), after the event log's tool is registered.

SEARCH:
```python
    if ward_room is not None and records_store is not None and ontology is not None:
        # AD-1443 (#2320): a reply can name a record as its source, read under BF-679's reader identity.
        from probos.cognitive.oracle_service import make_reader_identity_resolver
        from probos.ward_room.origins import RecordOrigins

        ward_room.attach_record_origins(
            RecordOrigins(
                records=records_store,
                reader_of=make_reader_identity_resolver(registry=registry, ontology=ontology),
            ),
        )
```
REPLACE:
```python
    _attach_reply_sources(
        ward_room=ward_room,
        tool_registry=tool_registry,
        event_log_reader=event_log_reader,
        event_log_audit_sink=event_log_audit_sink,
        records_store=records_store,
        registry=registry,
        ontology=ontology,
        trust_network=trust_network,  # AD-1447: from the runtime
    )
```

### S-8: `src/probos/runtime.py` (1 block)

Base `:3480`.

SEARCH:
```python
            vessel_clock=self.vessel_clock,  # BF-1180: the Ward Room's retention age; started in Phase 4
```
REPLACE:
```python
            vessel_clock=self.vessel_clock,  # BF-1180: the Ward Room's retention age; started in Phase 4
            trust_network=self.trust_network,  # AD-1447 (#2320): the rank of a reader of events
```

### S-9: `src/probos/config_models/crew.py` (1 block)

Base `:356-357`. The words of a setting that exists; its default and type stay.

SEARCH:
```python
            "the post or record its claim comes from. It adds one paragraph to that one prompt and no model call. Off: "
            "that prompt is unchanged. The lookup of a reply shows its source, or that none was given, either way."
```
REPLACE:
```python
            "the post, record or event its claim comes from. It adds one paragraph to that one prompt and no model "
            "call. Off: that prompt is unchanged. The lookup of a reply shows its source, or that none was given, "
            "either way."
```

### S-10: `src/probos/api_models.py` (1 block)

Base `:238`.

SEARCH:
```python
    origin_ref: str | None = None  # AD-1443 (#2320): post:<id> or record:<path>; 400 if the author cannot read it
```
REPLACE:
```python
    # AD-1443, AD-1447 (#2320): post:<id>, record:<path> or event:<id>; 400 if the author cannot read it
    origin_ref: str | None = None
```

### T-1: new file `tests/test_ad1447_an_event_as_a_source.py`

```python
"""AD-1447 (#2320): a Ward Room reply can name an event of the EventLog as its source.

A real ``WardRoomService`` and a real ``EventLog`` in ``tmp_path``, a real tool registry, and the wiring that startup
uses. Who an agent is comes from one stand-in for the agent registry, the ontology and the trust network. One test starts
a ship. No model runs. Does not prove: how often a crew member names an event, or whether the event supports the claim.
"""

from __future__ import annotations

import importlib
import logging
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.llm_client import MockLLMClient
from probos.config import NatsConfig, SystemConfig
from probos.crew_profile import Rank
from probos.runtime import ProbOSRuntime
from probos.startup import communication
from probos.substrate.event_log import EventLog
from probos.tools.event_log_access import (
    EVENT_LOG_DEPARTMENTS,
    EVENT_LOG_RANK_PERMISSIONS,
    EventLogCaller,
    event_log_refusal,
)
from probos.tools.event_log_query_tool import GovernedEventLogRead
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission
from probos.tools.registry import ToolPermissionDenied, ToolRegistry
from tests.test_ad1337_render_seam import _real_masker
from tests.test_ad1337_secret_masking import _no_builtin_env  # noqa: F401 -- autouse: no real value is known
from tests.test_ad1443_reply_source_and_edit_history import (
    CHAPEL,
    CLAIM,
    FORGE,
    LAFORGE,
    NONE_GIVEN,
    RECORD,
    UNSEEN,
    VALUE,
    _crew_says,
    _look,
    _reply,
    _rows,
    _run,
    _ship,
    _thread,
)

TOOL = "event_log_query"
SHOWN = f"Source text: {CLAIM}"
RANKS = {"ensign": 0.4, "lieutenant": 0.6, "commander": 0.75, "senior_officer": 0.9}
DEPARTMENTS = ("engineering", "science", "security", "medical", "operations", "bridge")


def _origins() -> Any:
    return importlib.import_module("probos.ward_room.origins")


class _Crew:
    """Who is aboard, as the agent registry, the ontology and the trust network would say it."""

    def __init__(self) -> None:
        self._known: dict[str, tuple[str, float]] = {}

    def add(self, agent_id: str, department: str, score: float) -> None:
        self._known[agent_id] = (department, score)

    def get(self, agent_id: str) -> Any:
        if agent_id not in self._known:
            return None
        return SimpleNamespace(id=agent_id, agent_type=f"type of {agent_id}", callsign="")

    def all(self) -> list[Any]:
        return []

    def get_agent_department(self, agent_type: str) -> str | None:
        for agent_id, (department, _) in self._known.items():
            if agent_type == f"type of {agent_id}":
                return department
        return None

    def get_score(self, agent_id: str) -> float:
        return self._known[agent_id][1]


def _crew() -> _Crew:
    """Two engineers who may read the EventLog, and a medical officer who may not."""
    crew = _Crew()
    crew.add(FORGE, "engineering", 0.6)
    crew.add(LAFORGE, "engineering", 0.6)
    crew.add(CHAPEL, "medical", 0.9)
    return crew


@asynccontextmanager
async def _log(tmp_path: Path, name: str = "events.db") -> AsyncIterator[EventLog]:
    log = EventLog(tmp_path / name)
    await log.start()
    try:
        yield log
    finally:
        await log.stop()


async def _happened(log: EventLog, **changes: Any) -> int:
    """An event in the log, and its id."""
    event = {"category": "system", "event": "relay_tripped", "agent_id": FORGE, "detail": CLAIM, **changes}
    event_id = await log.log(**event)
    assert event_id is not None, "premise: the event is stored"
    return event_id


def _wire(
    ward_room: Any, log: EventLog, crew: _Crew, *, permissions: ToolPermissionStore | None = None, tool: bool = True,
) -> ToolRegistry:
    """The tool and the reader of sources, registered and attached by startup's own functions. No Ship's Records."""
    tools = ToolRegistry()
    if permissions is not None:
        tools.set_permission_store(permissions)
    communication._register_event_log_query_tool(
        tool_registry=tools, enabled=tool, event_log_reader=log, event_log_audit_sink=log,
    )
    communication._attach_reply_sources(
        ward_room=ward_room, tool_registry=tools, event_log_reader=log, event_log_audit_sink=log, records_store=None,
        registry=crew, ontology=crew, trust_network=crew,
    )
    return tools


def _attach(ward_room: Any, log: EventLog, caller_of: Callable[[str], Any]) -> None:
    """The reader of sources with a given answer to who is asking."""
    origins = _origins()
    ward_room.attach_record_origins(
        origins.RecordOrigins(
            records=None, reader_of=lambda _id: ("", ""),
            events=origins.EventOrigins(
                read=GovernedEventLogRead(reader=log, audit_sink=log).read_event, caller_of=caller_of,
            ),
        ),
    )


async def _audits(log: EventLog) -> list[dict[str, Any]]:
    """What the log recorded about governed reads of itself."""
    return [row["data"] for row in await log.query_structured(category="audit", event=TOOL, limit=500)]


def _window() -> dict[str, object]:
    """A request of the tool for the events of ``_happened``, an hour either way."""
    now = datetime.now(timezone.utc)
    start, end = ((now + timedelta(hours=hours)).isoformat().replace("+00:00", "Z") for hours in (-1, 1))
    return {"start_time": start, "end_time": end, "category": "system", "event": "relay_tripped"}


# -- A reply names an event ------------------------------------------------------------------------------------------------


async def test_a_reply_names_an_event_and_the_next_reader_sees_it(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log, data={"load": 93})
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
        assert citing.origin_ref == f"event:{event_id}"
        lines = (await _look(ward_room, LAFORGE, citing.id)).split("\n")
        [place] = [line for line in lines if line.startswith("Source: ")]
        assert place.startswith(f"Source: event {event_id} (system/relay_tripped), agent {FORGE}, at ")
        assert re.search(r", at \d{4}-\d\d-\d\d \d\d:\d\d UTC\. The event log has the whole row\.$", place)
        assert f'{SHOWN} {{"load": 93}}' in lines
        assert lines[-1] == "It tripped.", "the reply's own text stays last"


async def test_a_crew_reply_names_an_event_and_another_reader_sees_it(tmp_path: Path) -> None:
    """The whole path: the crew member's text, the stored reply, the next reader's lookup."""
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        medical = await _thread(ward_room, "medical", "Is the relay safe?")
        await _crew_says(
            ward_room, LAFORGE, f"[REPLY {medical.id}]\nIt tripped, so keep clear.\n[SOURCE event:{event_id}]\n[/REPLY]",
        )
        [(reply_id, body, origin_ref)] = await _rows(
            ward_room, "SELECT id, body, origin_ref FROM posts WHERE thread_id = ?", medical.id,
        )
        assert (body, origin_ref) == ("It tripped, so keep clear.", f"event:{event_id}")
        assert SHOWN in (await _look(ward_room, FORGE, reply_id)).split("\n")


# -- Who may name one, and who may see one ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("department", "rank", "held", "word"),
    [
        pytest.param("medical", "commander", ToolPermission.READ, "department", id="department"),
        pytest.param("engineering", "captain", ToolPermission.READ, "rank", id="rank"),
        pytest.param("engineering", "ensign", ToolPermission.NONE, "permission", id="permission"),
    ],
)
async def test_a_reader_whom_the_rule_refuses_sees_none_and_names_none(
    tmp_path: Path, department: str, rank: str, held: ToolPermission, word: str,
) -> None:
    refusal = event_log_refusal(department, rank, held)
    assert refusal is not None and refusal.startswith(f"{word}: "), "premise: this is the rule that refuses"
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
        caller = EventLogCaller(actor_id=LAFORGE, department=department, rank=rank, held=held)
        _attach(ward_room, log, lambda _id: caller)
        text = await _look(ward_room, LAFORGE, citing.id)
        assert UNSEEN in text.split("\n")
        for told in (CLAIM, "relay_tripped", f"event {event_id}", f"event:{event_id}"):
            assert told not in text, told
        with pytest.raises(ValueError) as refused:
            await _reply(ward_room, thread.id, "So I hear.", LAFORGE, origin_ref=f"event:{event_id}")
        assert str(refused.value) == _origins().ORIGIN_REFUSED
        audits = await _audits(log)
        assert sorted(audit["outcome"] for audit in audits) == ["denied", "denied", "success"]
        assert all(audit["parameter_names"] == ["event_id"] for audit in audits)


async def test_a_reply_shows_an_event_to_exactly_those_whose_own_tool_gives_it(tmp_path: Path) -> None:
    """Each department with each rank and each word of the Captain, through the real registry and the real tool."""
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        permissions = ToolPermissionStore()
        await permissions.start()
        try:
            crew = _crew()
            tools = _wire(ward_room, log, crew, permissions=permissions)
            event_id = await _happened(log)
            thread = await _thread(ward_room, body="Status?")
            citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
            given = 0
            for department, rank, captain in product(DEPARTMENTS, RANKS, ("says nothing", "grants", "turns off")):
                reader = f"{department}/{rank}/{captain}"
                crew.add(reader, department, RANKS[rank])
                await ward_room.subscribe(reader, thread.channel_id)
                if captain == "grants":
                    await permissions.issue_grant(reader, TOOL, ToolPermission.READ)
                elif captain == "turns off":
                    await permissions.issue_grant(reader, TOOL, ToolPermission.NONE, is_restriction=True)
                try:
                    answer = await tools.check_and_invoke(
                        reader, TOOL, _window(), agent_department=department, agent_rank=rank,
                    )
                    assert answer.error is None, reader
                    own = [row["id"] for row in answer.output["rows"]] == [event_id]
                except ToolPermissionDenied:
                    own = False
                lines = (await _look(ward_room, reader, citing.id)).split("\n")
                assert (SHOWN in lines, UNSEEN in lines) == (own, not own), reader
                given += own
            assert given == 21, "premise: three departments, each with four ranks by grant and three by default"
        finally:
            await permissions.stop()


async def test_one_event_is_refused_and_answered_as_a_window_is(tmp_path: Path) -> None:
    """The rule's own inputs, the ones that no registered agent has included: one answer for both reads."""
    async with _log(tmp_path) as log:
        event_id = await _happened(log, data={"load": 93, "path": ["a", {"b": 1}]})
        sink = SimpleNamespace(audit_governed_query=AsyncMock(return_value=True))
        governed = GovernedEventLogRead(reader=log, audit_sink=sink)
        answered = 0
        for department, rank, held in product(
            (*EVENT_LOG_DEPARTMENTS, "medical", ""),
            (*EVENT_LOG_RANK_PERMISSIONS, "captain", ""),
            (*ToolPermission, None),
        ):
            caller = EventLogCaller(actor_id=FORGE, department=department, rank=rank, held=held)
            window = await governed.read(_window(), caller=caller)
            one = await governed.read_event(event_id, caller=caller)
            assert (one.status, one.code, one.reason) == (window.status, window.code, window.reason), caller
            if window.output is not None:
                assert one.output == {"event": window.output["rows"][0]}
                answered += 1
            else:
                assert one.output is None
        assert answered == 36, "premise: three departments, four ranks, and read, write or full"


async def test_a_name_that_is_no_agent_reads_no_event(tmp_path: Path) -> None:
    """An author id is a claim: the word captain reads no event by it."""
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        for name in ("captain", "nobody-1"):
            assert await ward_room.readable_origin(name, f"event:{event_id}") is None, name
        assert await _audits(log) == []
        assert await ward_room.readable_origin(FORGE, f"event:{event_id}") == f"event:{event_id}"


@pytest.mark.parametrize("case", ["hidden", "missing"])
async def test_an_author_gets_one_text_for_a_hidden_and_a_missing_event(tmp_path: Path, case: str) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        author, asked = (CHAPEL, event_id) if case == "hidden" else (FORGE, event_id + 1000)
        thread = await _thread(ward_room)
        with pytest.raises(ValueError) as refused:
            await _reply(ward_room, thread.id, "So I hear.", author, origin_ref=f"event:{asked}")
        assert str(refused.value) == _origins().ORIGIN_REFUSED
        assert await _rows(ward_room, "SELECT id FROM posts") == [], "nothing is stored"


@pytest.mark.parametrize(
    "origin_ref",
    [
        pytest.param("event:", id="empty"),
        pytest.param("event:relay", id="a-word"),
        pytest.param("event:0", id="zero"),
        pytest.param("event:007", id="leading-zero"),
        pytest.param("event:12 13", id="two-numbers"),
        pytest.param("event:" + "9" * 19, id="nineteen-digits"),
    ],
)
async def test_a_reference_that_is_no_event_id_is_refused_before_any_read(tmp_path: Path, origin_ref: str) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        thread = await _thread(ward_room)
        with pytest.raises(ValueError) as refused:
            await _reply(ward_room, thread.id, "So I hear.", origin_ref=origin_ref)
        assert str(refused.value) == _origins().ORIGIN_REFUSED
        assert await _audits(log) == [], "no audit row is written"


async def test_without_the_tool_no_event_is_named_and_none_is_read(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew(), tool=False)
        event_id = await _happened(log)
        assert await ward_room.readable_origin(FORGE, f"event:{event_id}") is None
        assert await _audits(log) == []


# -- An event that is gone ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["pruned", "wiped", "log-not-open"])
async def test_a_gone_event_reads_as_a_hidden_one(tmp_path: Path, how: str) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
        assert SHOWN in (await _look(ward_room, FORGE, citing.id)).split("\n"), "premise: it is there"
        hidden = await _look(ward_room, CHAPEL, citing.id)
        assert UNSEEN in hidden.split("\n"), "premise: a medical officer may not read it"
        if how == "pruned":
            await _happened(log, event="later")
            assert await log.prune(retention_days=0, max_rows=1) > 0, "premise: the prune took it"
        elif how == "wiped":
            await log.wipe()
        else:
            await log.stop()
        assert await _look(ward_room, FORGE, citing.id) == hidden
        if how != "log-not-open":
            assert await _happened(log) > event_id, "within one file no id is used twice"


async def test_an_event_of_a_later_log_is_not_the_source(tmp_path: Path) -> None:
    """A soft reset deletes the EventLog's file and keeps the Ward Room; the new log counts from 1."""
    async with _ship(tmp_path) as ward_room:
        thread = await _thread(ward_room, body="Status?")
        async with _log(tmp_path) as log:
            _wire(ward_room, log, _crew())
            event_id = await _happened(log)
            citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
            assert SHOWN in (await _look(ward_room, LAFORGE, citing.id)).split("\n")
        # A minute passes before the reset, so that no clock tick decides this test.
        await _run(ward_room, "UPDATE posts SET created_at = created_at - 60 WHERE id = ?", citing.id)
        async with _log(tmp_path, "after_the_reset.db") as log:
            _wire(ward_room, log, _crew())
            assert await _happened(log, detail="Another matter.") == event_id, "premise: the same id again"
            text = await _look(ward_room, LAFORGE, citing.id)
            assert UNSEEN in text.split("\n") and "Another matter." not in text
            later = await _reply(ward_room, thread.id, "That one.", origin_ref=f"event:{event_id}")
            [event] = (await log.query_governed_event(event_id)).rows
            same_moment = event.timestamp.timestamp() - 0.0005
            await _run(ward_room, "UPDATE posts SET created_at = ? WHERE id = ?", same_moment, later.id)
            assert "Source text: Another matter." in (await _look(ward_room, LAFORGE, later.id)).split("\n")


@pytest.mark.parametrize(
    "stored", [pytest.param("event:12", id="nothing-attached"), pytest.param("event:relay four", id="malformed")],
)
async def test_a_stored_event_reference_never_breaks_a_lookup(tmp_path: Path, stored: str) -> None:
    """On a vessel that reads no events the reference reads as unseen. This held before the change too."""
    async with _ship(tmp_path) as ward_room:
        reply = await _reply(ward_room, (await _thread(ward_room)).id, "It tripped.")
        await _run(ward_room, "UPDATE posts SET origin_ref = ? WHERE id = ?", stored, reply.id)
        assert UNSEEN in (await _look(ward_room, FORGE, reply.id)).split("\n")


# -- What is recorded, and what is not ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["no-audit", "who-asks-fails"])
async def test_a_read_that_goes_wrong_shows_none_and_logs_no_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, how: str,
) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
        if how == "no-audit":
            monkeypatch.setattr(log, "audit_governed_query", AsyncMock(return_value=False))
        else:
            def fails(_id: str) -> Any:
                raise RuntimeError(CLAIM)

            _attach(ward_room, log, fails)
        with caplog.at_level(logging.DEBUG, logger="probos"):
            text = await _look(ward_room, FORGE, citing.id)
        assert UNSEEN in text.split("\n") and CLAIM not in text
        assert CLAIM not in caplog.text
        assert any(record.levelno == logging.WARNING for record in caplog.records), "the failure is said"


async def test_neither_the_post_nor_the_log_holds_the_event(tmp_path: Path, caplog: Any) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log)
        with caplog.at_level(logging.DEBUG, logger="probos"):
            thread = await _thread(ward_room, body="Status?")
            citing = await _reply(ward_room, thread.id, "It tripped.", origin_ref=f"event:{event_id}")
            assert SHOWN in (await _look(ward_room, LAFORGE, citing.id)).split("\n")
        stored = repr(await _rows(ward_room, "SELECT * FROM posts"))
        assert f"'event:{event_id}'" in stored
        audits = await _audits(log)
        assert [audit["outcome"] for audit in audits] == ["success", "success"], "the write and the lookup"
        for told in (CLAIM, "relay_tripped"):
            assert told not in stored and told not in caplog.text and told not in repr(audits), told


async def test_a_known_secret_in_an_event_is_masked(tmp_path: Path) -> None:
    masker = _real_masker(tmp_path / "masker", gate=VALUE)
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log, detail=f"The gate opens with {VALUE} today.", data={"gate": VALUE})
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It opened.", origin_ref=f"event:{event_id}")
        assert (await _look(ward_room, LAFORGE, citing.id)).count(VALUE) == 2, "premise: detail and data hold it"
        text = await _look(ward_room, LAFORGE, citing.id, masker=masker)
        assert VALUE not in text and "Source text: The gate opens with " in text


@pytest.mark.parametrize(
    ("label", "before"), [pytest.param("agent_id", 70, id="agent"), pytest.param("event", 103, id="name")],
)
async def test_a_known_secret_is_masked_before_a_long_label_is_shown(tmp_path: Path, label: str, before: int) -> None:
    """A cut of the agent at 80 characters, or of ``system/`` and the event at 120, would fall inside the secret."""
    masker = _real_masker(tmp_path / "masker", gate=VALUE)
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        event_id = await _happened(log, **{label: "a" * before + VALUE})
        [row] = (await log.query_governed_event(event_id)).rows
        assert VALUE in f"{row.event} {row.agent_id}", "premise: the governed read gives the label whole"
        thread = await _thread(ward_room, body="Status?")
        citing = await _reply(ward_room, thread.id, "It happened.", origin_ref=f"event:{event_id}")
        text = await _look(ward_room, LAFORGE, citing.id, masker=masker)
        assert VALUE[:4] not in text, "no first part of the secret is left at a cut"
        [place] = [line for line in text.split("\n") if line.startswith("Source: ")]
        assert "a" * before + "<secret:gate>" in place
        assert place.endswith(" UTC. The event log has the whole row.")


async def test_other_sources_ask_the_event_log_nothing(tmp_path: Path) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        thread = await _thread(ward_room)
        plain = await _reply(ward_room, thread.id, "Noted.")
        citing = await _reply(ward_room, thread.id, "It runs hot.", origin_ref=f"post:{thread.id}")
        assert NONE_GIVEN in (await _look(ward_room, FORGE, plain.id)).split("\n")
        assert SHOWN in (await _look(ward_room, FORGE, citing.id)).split("\n")
        assert await _audits(log) == []


async def test_a_vessel_without_records_refuses_a_record_quietly(tmp_path: Path, caplog: Any) -> None:
    async with _ship(tmp_path) as ward_room, _log(tmp_path) as log:
        _wire(ward_room, log, _crew())
        with caplog.at_level(logging.WARNING, logger="probos.ward_room.origins"):
            assert await ward_room.readable_origin(FORGE, f"record:{RECORD}") is None
        assert [record for record in caplog.records if record.name == "probos.ward_room.origins"] == []


async def test_the_store_gives_one_event_by_a_whole_id_only(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        event_id = await _happened(log)
        assert [row.id for row in (await log.query_governed_event(event_id)).rows] == [event_id]
        missing = await log.query_governed_event(event_id + 1)
        assert (missing.available, missing.rows) == (True, ())
        for no_id in (0, -1, True, 2**63, str(event_id)):
            with pytest.raises(ValueError, match="event_log_query_invalid:event_id"):
                await log.query_governed_event(no_id)  # type: ignore[arg-type]
    assert (await log.query_governed_event(event_id)).available is False


# -- The start -----------------------------------------------------------------------------------------------------------------


async def test_a_started_ship_takes_an_event_as_a_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The start hands its own log, agents and trust to the wiring.

    A default start registers no EventLog tool, so the tool is registered here and the same wiring runs once more with
    what the start gave it.
    """
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    wire = communication._attach_reply_sources
    given: list[dict[str, Any]] = []

    def watched(**services: Any) -> None:
        given.append(services)
        wire(**services)

    monkeypatch.setattr(communication, "_attach_reply_sources", watched)
    config = SystemConfig()
    config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
    config.ward_room.enabled = True
    config.onboarding.naming_ceremony = False
    config.proactive_cognitive.enabled = False
    config.qa.enabled = False
    assert config.nats.enabled is False, "premise: this start contacts no broker"
    runtime = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient())
    try:
        await runtime.start()
        [services] = given
        assert services["trust_network"] is runtime.trust_network
        assert services["event_log_reader"] is runtime.event_log and services["registry"] is runtime.registry
        tools = services["tool_registry"]
        communication._register_event_log_query_tool(
            tool_registry=tools, enabled=True,
            event_log_reader=runtime.event_log, event_log_audit_sink=runtime.event_log,
        )
        wire(**services)
        readers = [
            agent.id for agent in runtime.registry.all()
            if tools.resolve_permission(
                agent.id, TOOL, agent_department=services["ontology"].get_agent_department(agent.agent_type),
                agent_rank=Rank.from_trust(runtime.trust_network.get_score(agent.id)).value,
            ) is ToolPermission.READ
        ]
        assert readers, "premise: someone aboard may read the event log"
        event_id = await _happened(runtime.event_log)
        channel = await runtime.ward_room.get_channel_by_name("All Hands")
        thread = await runtime.ward_room.create_thread(channel.id, "captain", "Relay", "Status?")
        post = await runtime.ward_room.create_post(
            thread.id, readers[0], "It tripped.", origin_ref=f"event:{event_id}",
        )
        assert post.origin_ref == f"event:{event_id}"
    finally:
        await runtime.stop()
```

### T-2: `tests/test_ad1443_reply_source_and_edit_history.py` (2 blocks)

T-2.1, a tag for an event is taken now (base `:269`). The second case keeps the older point: another kind stays in the text.

SEARCH:
```python
        pytest.param("It runs hot. [SOURCE event:42]", "It runs hot. [SOURCE event:42]", None, id="event"),
```
REPLACE:
```python
        pytest.param("It runs hot. [SOURCE event:42]", "It runs hot.", "event:42", id="event"),  # AD-1447
        pytest.param("It runs hot. [SOURCE memory:42]", "It runs hot. [SOURCE memory:42]", None, id="another-kind"),
```

T-2.2, the note teaches three forms (base `:601-603`).

SEARCH:
```python
    assert len(forms) == 2
    for form in forms:
        tag = form.replace("<id>", "51d91a7d").replace("<path>", RECORD)
```
REPLACE:
```python
    assert len(forms) == 3  # AD-1447 adds the event
    for form in forms:
        tag = form.replace("event:<id>", "event:42").replace("<id>", "51d91a7d").replace("<path>", RECORD)
```

**The other places of that file that name an event stay as they are and still pass:** the case `event` of `test_a_source_the_author_cannot_read_is_refused_in_one_text` and the `event:42` of the route's test attach no event log, so the reference is refused, and both compare with the constant `ORIGIN_REFUSED`. That case `event` no longer pins that the form is unknown: it pins that a vessel with records and without a reader of events refuses an event in the one text and stores nothing.

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1447 (YYYY-MM-DD), #2320 -- a Ward Room reply can name an event of the event log as its source.** Slice 2; it ends #2320.
- **Why.** A reply could name a post or a record as its source, and no event: no governed read gave one event by its id.
- **Change.** `event:<id>` is a third form of `posts.origin_ref`, in the crew's `[SOURCE ...]` tag and in the API. `ward_room_lookup` of the reply shows the event's name, agent and time in one line and its detail and data in another, each cut to 400 characters after known secrets are masked.
- **Who sees it.** Those whose own `event_log_query` gives them that event, and no one else: the same rule, the same identity and the same permission, asked for the author at the write and for each reader at each lookup. No event is shown without an audit row in the event log.
- **Limits.** Once the event log's pruning pass has removed an event (`event_log` in `config/system.yaml`: about once an hour, older than 7 days of running time or beyond the newest 100,000 rows), the source reads as unseen. An event later than the reply is no source of it, because a soft reset starts the ids again.
- **The setting.** None is new. `ward_room.reply_source_enabled`, still off, teaches the third form with the other two. Off changes the prompt only: a tag that a crew member writes untaught is read, as for posts and records.
- **Shown by.** `tests/test_ad1447_an_event_as_a_source.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1447 -- an event named in a reply is read by the event log's own rule, and a later event is not the source (YYYY-MM-DD, #2320)

**Decision.** `GovernedEventLogRead.read_event` reads one event by its id with the rule, the bounds and the audit of the window read. A reply's source uses it for the caller that the reader's own `event_log_query` would have: the identity of an agentic run and the permission that the tool registry finds. Who may read the event log is unchanged; widening it stays the Captain's decision (#1982).

**The time of the reply guards the id.** Within one file the log uses no id twice, but a soft reset deletes `events.db` and keeps the Ward Room, and the new log counts from 1. An event that is later than the reply that names it is therefore no source of it.

**A lookup can write one row.** A governed read gives no event without a committed audit row, so a lookup of a reply whose source is an event adds at most one audit row to the event log, also when the reader is refused. It adds none when the reader is no registered agent, the vessel has no reader of events, the log is not open or the append fails, and none for any other reply. A crew reply that names an event is checked at most twice, the second time only if the first accepted it, with at most one row for each check.

**Rejected.** A key for the id in the tool's shared request; the event's text or time stored with the reply; `get_event_chain`, which asks no rule; a setting of its own.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1447_an_event_as_a_source.py -n 0 -q -rf` | 31 failed, 2 passed (section 5) |
| R2 | C1 | the same | 33 passed |
| R3 | C1 | `tests/test_ad1443_reply_source_and_edit_history.py`, `-n 0 -q` | 42 passed |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

Every run here has `PROBOS_NATS_ENABLED` unset or `false` (section 7).

**What each red case of R1 fails on first** (a reading, to be compared with the run; 29 + 1 + 1 = 31). All are `AttributeError`:

- **The module `probos.startup.communication` has no `_attach_reply_sources`, 29 cases:** every red case but the two below.
- **`GovernedEventLogRead` has no `read_event`, 1 case:** `test_one_event_is_refused_and_answered_as_a_window_is`.
- **`EventLog` has no `query_governed_event`, 1 case:** `test_the_store_gives_one_event_by_a_whole_id_only`.

These show that the read and its wiring are missing, and nothing about access or masking: the base refuses every event, so a test of a refusal alone would pass there. That a rule is enforced is shown by the mutants M1 to M23 of section 6, each for the rule it breaks, and not by the number of red cases.

**The two cases of `test_a_known_secret_is_masked_before_a_long_label_is_shown`** are red on candidate r1 too (by reading): its cuts kept 77 characters of the agent and 117 of the name, so seven characters of the secret stayed in the line and the assertion on `VALUE[:4]` fails. M22 and M23 repeat that.

**T-2 on the base:** its case `event` and `test_the_note_teaches_only_forms_that_are_taken` fail, the case `another-kind` passes.

A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_a_reply_names_an_event_and_the_next_reader_sees_it` | 1 | **red** | the form, the stored text, the fields shown |
| `test_a_crew_reply_names_an_event_and_another_reader_sees_it` | 1 | **red** | the chain from the crew's text to the next reader |
| `test_a_reader_whom_the_rule_refuses_sees_none_and_names_none` (`department`, `rank`, `permission`) | 3 | **red** | one case for each word of the rule, read and write |
| `test_a_reply_shows_an_event_to_exactly_those_whose_own_tool_gives_it` | 1 | **red** | no wider and no narrower than the tool, for 72 agents |
| `test_one_event_is_refused_and_answered_as_a_window_is` | 1 | **red** | the same rule, reason and row for all inputs of the rule |
| `test_a_name_that_is_no_agent_reads_no_event` | 1 | **red** | `captain` as an author id reads nothing |
| `test_an_author_gets_one_text_for_a_hidden_and_a_missing_event` (`hidden`, `missing`) | 2 | **red** | the refusal at the write |
| `test_a_reference_that_is_no_event_id_is_refused_before_any_read` (`empty`, `a-word`, `zero`, `leading-zero`, `two-numbers`, `nineteen-digits`) | 6 | **red** | malformed ids |
| `test_without_the_tool_no_event_is_named_and_none_is_read` | 1 | **red** | a vessel without the tool |
| `test_a_gone_event_reads_as_a_hidden_one` (`pruned`, `wiped`, `log-not-open`) | 3 | **red** | hidden and gone are one text; no id twice in one file |
| `test_an_event_of_a_later_log_is_not_the_source` | 1 | **red** | a soft reset (2.2) |
| `test_a_stored_event_reference_never_breaks_a_lookup` (`nothing-attached`, `malformed`) | 2 | green | compatibility |
| `test_a_read_that_goes_wrong_shows_none_and_logs_no_content` (`no-audit`, `who-asks-fails`) | 2 | **red** | no row without its audit; no content in the log |
| `test_neither_the_post_nor_the_log_holds_the_event` | 1 | **red** | only the reference is stored |
| `test_a_known_secret_in_an_event_is_masked` | 1 | **red** | masking of detail and data |
| `test_a_known_secret_is_masked_before_a_long_label_is_shown` (`agent`, `name`) | 2 | **red** | the agent and the name are masked before the line is cut (F1) |
| `test_other_sources_ask_the_event_log_nothing` | 1 | **red** | no new read for other replies |
| `test_a_vessel_without_records_refuses_a_record_quietly` | 1 | **red** | events without records |
| `test_the_store_gives_one_event_by_a_whole_id_only` | 1 | **red** | the store's read |
| `test_a_started_ship_takes_an_event_as_a_source` | 1 | **red** | the start gives the log, the agents and the trust |

Twenty functions, 33 cases: 31 red and 2 green on the base. The two green ones pin what an `event:` text does today.

**The setting off** needs no new case: T-2's file holds the byte-identical prompt, `test_a_crew_reply_names_an_event_and_another_reader_sees_it` reads a tag in that state (2.6), and a reply without an `event:` reference asks the event log nothing (`test_other_sources_ask_the_event_log_nothing`).

**What the tests replace:** the three services that say who an agent is (not in the started ship), the audit's answer in one case, and the audit's sink in `test_one_event_is_refused_and_answered_as_a_window_is`. No test sleeps.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert: that run proves nothing, and the mutant is not counted as killed.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/substrate/event_log.py` | `if type(event_id) is not int or not 1 <= event_id <= _INT64_MAX:` | `if type(event_id) is not int:` | `test_the_store_gives_one_event_by_a_whole_id_only` |
| M2 | `src/probos/tools/event_log_query_tool.py` | `denied = event_log_refusal(caller.department, caller.rank, caller.held)` | `denied = None` | `test_a_reader_whom_the_rule_refuses_sees_none_and_names_none`, `test_a_reply_shows_an_event_to_exactly_those_whose_own_tool_gives_it`, `test_one_event_is_refused_and_answered_as_a_window_is`, `test_an_author_gets_one_text_for_a_hidden_and_a_missing_event` (`hidden`), `test_a_gone_event_reads_as_a_hidden_one` |
| M3 | `src/probos/tools/event_log_query_tool.py` | `await self._record_attempt(caller, "denied", ("event_id",))` | `pass` | `test_a_reader_whom_the_rule_refuses_sees_none_and_names_none` |
| M4 | `src/probos/tools/event_log_query_tool.py` | `return await self._audited(audit, {"event": row})` | `return EventLogReadResult.answered({"event": row})` | `test_a_read_that_goes_wrong_shows_none_and_logs_no_content` (`no-audit`), `test_a_reader_whom_the_rule_refuses_sees_none_and_names_none`, `test_neither_the_post_nor_the_log_holds_the_event` |
| M5 | `src/probos/startup/communication.py` | `return EventLogCaller(actor_id=agent_id, department=identity.department, rank=identity.rank, held=held)` | `return EventLogCaller(actor_id=agent_id, department=identity.department, rank=identity.rank, held="read")` | `test_a_reply_shows_an_event_to_exactly_those_whose_own_tool_gives_it` |
| M6 | `src/probos/startup/communication.py` | `agent_department=identity.department, agent_rank=identity.rank, agent_types=[identity.agent_type],` | `agent_department=identity.department, agent_rank="lieutenant", agent_types=[identity.agent_type],` | `test_a_reply_shows_an_event_to_exactly_those_whose_own_tool_gives_it` |
| M7 | `src/probos/startup/communication.py` | `and tool_registry.get("event_log_query") is not None` | `and True` | `test_without_the_tool_no_event_is_named_and_none_is_read` |
| M8 | `src/probos/ward_room/origins.py` | `_TAG_KINDS: Final = (ORIGIN_POST, ORIGIN_RECORD, ORIGIN_EVENT)` | `_TAG_KINDS: Final = (ORIGIN_POST, ORIGIN_RECORD)` | `test_a_crew_reply_names_an_event_and_another_reader_sees_it` |
| M9 | `src/probos/ward_room/origins.py` | `return AskedOrigin(ORIGIN_EVENT, event["id"])` | `return None` | `test_a_reply_names_an_event_and_the_next_reader_sees_it`, `test_a_crew_reply_names_an_event_and_another_reader_sees_it`, `test_a_reader_whom_the_rule_refuses_sees_none_and_names_none`, `test_a_reply_shows_an_event_to_exactly_those_whose_own_tool_gives_it`, `test_a_name_that_is_no_agent_reads_no_event`, `test_a_gone_event_reads_as_a_hidden_one`, `test_an_event_of_a_later_log_is_not_the_source`, `test_a_read_that_goes_wrong_shows_none_and_logs_no_content`, `test_neither_the_post_nor_the_log_holds_the_event`, `test_a_known_secret_in_an_event_is_masked`, `test_a_known_secret_is_masked_before_a_long_label_is_shown`, `test_a_started_ship_takes_an_event_as_a_source` |
| M10 | `src/probos/ward_room/origins.py` | `event_id, reader_id, type(exc).__name__,` | `event_id, reader_id, exc,` | `test_a_read_that_goes_wrong_shows_none_and_logs_no_content` (`who-asks-fails`) |
| M11 | `src/probos/ward_room/origins.py` | `texts.append(json.dumps(row["data"], ensure_ascii=False))` | `pass` | `test_a_reply_names_an_event_and_the_next_reader_sees_it`, `test_a_known_secret_in_an_event_is_masked` |
| M12 | `src/probos/ward_room/origins.py` | `if self._records is None or not record_path_accepted(path):` | `if not record_path_accepted(path):` | `test_a_vessel_without_records_refuses_a_record_quietly` |
| M13 | `src/probos/ward_room/origins.py` | `_EVENT_RE = re.compile(r"event:\s*(?P<id>[1-9][0-9]{0,17})", re.IGNORECASE)` | `_EVENT_RE = re.compile(r"event:\s*(?P<id>[1-9][0-9]{0,18})", re.IGNORECASE)` | `test_a_reference_that_is_no_event_id_is_refused_before_any_read` (`nineteen-digits`) |
| M14 | `src/probos/ward_room/origins.py` | `_EVENT_RE = re.compile(r"event:\s*(?P<id>[1-9][0-9]{0,17})", re.IGNORECASE)` | `_EVENT_RE = re.compile(r"event:\s*(?P<id>[0-9]{1,18})", re.IGNORECASE)` | `test_a_reference_that_is_no_event_id_is_refused_before_any_read` (`zero`, `leading-zero`) |
| M15 | `src/probos/ward_room/lookup.py` | `if event is None or event.written_at - named_at > _SAME_MOMENT_SECONDS:` | `if event is None:` | `test_an_event_of_a_later_log_is_not_the_source` |
| M16 | `src/probos/ward_room/lookup.py` | `named_at = reply.created_at or 0.0  # AD-1447: without a time no event can be shown to be earlier` | `named_at = math.inf` | `test_an_event_of_a_later_log_is_not_the_source` |
| M17 | `src/probos/ward_room/lookup.py` | `who = f", agent {event.agent_id}" if event.agent_id else ""` | `who = ""` | `test_a_reply_names_an_event_and_the_next_reader_sees_it`, `test_a_known_secret_is_masked_before_a_long_label_is_shown` (`agent`) |
| M18 | `src/probos/ward_room/lookup.py` | `origin = replace(origin, place=shown(origin.place), text=shown(origin.text))` | `pass` | `test_a_known_secret_in_an_event_is_masked`, `test_a_known_secret_is_masked_before_a_long_label_is_shown` |
| M19 | `src/probos/runtime.py` | `trust_network=self.trust_network,  # AD-1447 (#2320): the rank of a reader of events` | `trust_network=None,` | `test_a_started_ship_takes_an_event_as_a_source` |
| M20 | `src/probos/startup/communication.py` | `trust_network=trust_network,  # AD-1447: from the runtime` | `trust_network=None,` | `test_a_started_ship_takes_an_event_as_a_source` |
| M21 | `src/probos/ward_room/lookup.py` | `_SAME_MOMENT_SECONDS = 0.001` | `_SAME_MOMENT_SECONDS = 0.0` | `test_an_event_of_a_later_log_is_not_the_source` |
| M22 | `src/probos/ward_room/lookup.py` | `f"event {event_id} ({event.name}){who}, at {_utc(event.written_at)}. "` | `f"event {event_id} ({_clip(event.name, 120)}){who}, at {_utc(event.written_at)}. "` | `test_a_known_secret_is_masked_before_a_long_label_is_shown` (`name`) |
| M23 | `src/probos/ward_room/lookup.py` | `who = f", agent {event.agent_id}" if event.agent_id else ""` | `who = f", agent {_clip(event.agent_id, 80)}" if event.agent_id else ""` | `test_a_known_secret_is_masked_before_a_long_label_is_shown` (`agent`) |
| control | `src/probos/ward_room/origins.py` | `#: The longest reference taken.` | `#: The longest reference that is taken.` | `none` |

Twenty-three mutants and the control (M13 and M14 share an anchor, and so do M17 and M23). M2, M5 and M6 are the ones about access, M18, M22 and M23 the ones about masking. Four rules have no mutant. A wrong department in the caller changes nothing that can be seen, because the registry has refused the permission already and the rule asks for both. The same holds for a wrong rank in the caller. That a log which is not open is not asked for an audit changes no answer. And the words of the note are held by T-2, which the campaign does not run. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the ten source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command. **`PROBOS_NATS_ENABLED` is unset or `false` for every command of sections 4 and 7:** `tests/conftest.py` keeps a value that it finds, and some files of these groups start a whole ship.

| Group | Files |
|---|---|
| G1 the change and the Ward Room | `test_ad1447_an_event_as_a_source`, `test_ad1443_reply_source_and_edit_history`, `test_ad1347_s4_ward_room_lookup`, `test_ad1347_s4_chain_lookup`, `test_ad1440_look_into_an_open_room`, `test_bf1020_s2_whole_post_lookup`, `test_bf1020_s3_episode_sources`, `test_bf1180_retention_counts_the_time_the_ship_ran`, `test_ad1445_ward_room_erase`, `test_ad1446_ward_room_text_finder`, `test_ward_room`, `test_ad529_contagion_firewall`, `test_bf1021_content_firewall_ids` |
| G2 the event log and its governed read | `test_event_log`, `test_ad1129_eventlog_query_tool`, `test_ad1400_sa_the_oracle_reads_the_eventlog`, `test_ad1400_a3_a_lone_surrogate_in_a_stored_row`, `test_ad664_eventlog_diagnostic`, `test_ad490_eventlog_hash_chain`, `test_bf942_eventlog_truncation_anchor`, `test_bf980_eventlog_anchor_restart`, `test_bf873_event_log_chain_concurrency`, `test_bf925_event_log_window`, `test_ad1195_durable_event_seam`, `test_ad1195_eventlog_pair_freeze`, `test_ad1195_durable_producers`, `test_ad1224_durable_tool_start`, `test_ad1356_s1_input_errors`, `test_ad1427_s2b1_settle_and_retraction_rule`, `test_ad1427_s2b2_hold_and_list_actions`, `test_ad1427_s4_support_reader`, `test_bf934_s3_intended_actions_ledger`, `test_bf976_withdrawal_ledger`, `test_ad1179_tool_schema_golden`, `test_ad1179_vocabulary_constants`, `test_ad1179_schema_vocabulary_guards`, `test_database_retention`, `test_database_abstraction` |
| G3 the start and the setting's words | `test_ad1187_agent_work_pull`, `test_bf1017_alert_persistence`, `test_bf1076_readers_take_the_ontology_department`, `test_bf1015_s1_read_record`, `test_ad1140_publish_finding`, `test_ad1139_oracle_query_tool`, `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2g_crew_models`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_ad1152_agentic_correlation` |
| G4 the tests that read the changed files as text or as a tree | `test_ad1393_s3c_shadow_atomic_write_and_run`, `test_ad616_router_hot_path`, `test_ad1346_admission_service`, `test_ad1346_admission_store_writes`, `test_ad1346_admission_store_census`, `test_ad1346_admission_effect_census`, `test_ad1360_s1_cycle_trace`, `test_ad1360_s2b_direct_producer_guard`, `test_ad1375_s1b_recall_and_practice`, `test_ad1337_executor_seam`, `test_ad680_public_runtime_api`, `test_ad1234_captain_card_contract`, `test_ad1341_s2_inherited_label`, `test_bf877_unapproved_design_is_refused`, `test_ad1428_s2_credit_census`, `test_ad1328_s1_policy_evaluation` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_family_census`, `test_ad1256_store_registry`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad1337_secret_masking`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers, all in `tests/`.** (1) By name: `query_governed`, `EventLogReaderProtocol`, `audit_governed_query`, `GovernedEventLogRead`, `read_event_log`, `event_log_query`, `RecordOrigins`, `REPLY_SOURCE_NOTE`, `init_communication`. (2) By path: `event_log.py`, `event_log_query_tool`, `event_log_access`, `protocols.py`, `communication.py`, `runtime.py`, and `getsource(` and `ast.parse` on them. The search ran in the drafting worktree, which is older than the tip; the files that came after it were found by the diff from there to the tip.

**What it does not cover.** The groups are a choice, not the full set: many more files build an `EventLog`. The broad gate runs them all.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the two of section 3 is out of date, stop and report which. The settings snapshot of the UI's end-to-end tests is left alone, as in AD-1443: it holds no description of this setting (section 14).

**Reviewer's checklist (properties to verify).** (a) No path reaches a row of `events` for a reply's source without `event_log_refusal`. (b) Department, rank and permission come from the two functions that the tool's own path uses, and no default fills a gap: an id that is no registered agent reads nothing. (c) `query_governed` returns what it returned before: the moved code of S-2.1 has the same steps in the same order, with other line breaks and the flags of one row joined first. (d) The tool, its schema and `OracleService.read_event_log` accept what they accepted. (e) A hidden event, a missing one and one whose log is not open give one text at the write and one line at the read. (f) No event text reaches a log call, an audit row or the Ward Room's tables. (g) An event later than the reply is not shown. (h) No file that AD-1445 or AD-1446 changed is touched. (i) With the setting off each prompt is unchanged; the tags and the reading do not depend on the setting (2.6). (j) No text says that access to the event log is wider, or that an event stays readable for longer than the log keeps it. (k) Between the governed read and `masked_lookup` nothing cuts a text of the event.

## 8. Pull request paragraph

> **A Ward Room reply can name an event of the event log as its source.** A reply could name a post or a record, and no event, because no governed read gave one event by its id.
>
> `event:<id>` is a third form beside `post:<id>` and `record:<path>`, in the crew's `[SOURCE ...]` tag and in the API. `ward_room_lookup` of the reply shows the event's name, agent and time in one line and its detail and data in another. Known secrets are masked, and then each is cut to 400 characters.
>
> Who may see it is decided by the event log's own rule, with the department, the rank and the permission that the reader's own `event_log_query` would have. A test compares the two for 72 agents. Nobody reads more of the event log than before. An event that a reader may not see, one that was pruned and one whose log is not open give the same line.
>
> A soft reset deletes the event log and keeps the Ward Room, so ids start again. An event that is later than the reply is therefore not shown as its source.
>
> A lookup of such a reply records at most one audit row in the event log, also when the reader is refused, because a governed read gives no event without it. It records none when the reader is no registered agent, when the vessel has no reader of events, when the log is not open or when the append fails, and it shows no event then. A crew reply that names an event is checked at most twice, with at most one row for each check.
>
> There is no new setting and no migration. `ward_room.reply_source_enabled`, off by default, now teaches three forms in place of two. Off keeps the prompt as it was. The tags are read either way, as for posts and records: a `[SOURCE event:<id>]` that a crew member writes untaught now comes off the text and is checked, where it stayed in before.
>
> AD-1447. Refs #2320.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **Slice 2 is in, and this issue ends.** The change list asked for "the post, record or event the claim came from"; the event was the word that was left.
>
> - **A post can carry an origin reference, and reading it returns the original: met,** for replies. Slice 1 did it for posts and records, this one for events.
> - **An edited post keeps its earlier bodies: met** by slice 1.
> - **A reference above the reader's level is refused: met** by slice 1 for posts and records, and here for events.
> - **Existing posts and the migration are unaffected: met** by slice 1. This slice changes no table.
>
> [read from R1] of the [read from R2] new cases failed before the change, because the read and its wiring were not there. That the rules are enforced is shown by the mutants: each of [read from R4] turned the named tests red.
>
> **Who sees an event.** Those whose own `event_log_query` gives it to them: in Engineering, Science and Security, by default from lieutenant up, and an ensign that you granted; an agent that you switched off sees none. For anyone else the line says that a source was given and that they can see none. No event is shown without an audit row in the event log.
>
> **Limits.** While the ship runs, a pruning pass about once an hour removes the oldest events: those older than seven days of the ship's running time, and those beyond the newest 100,000 rows (`event_log` in `config/system.yaml`). Once an event is removed, the source reads as unseen, as a hidden one does. A thread's opening post cannot name a source, and no screen shows one. An event is not checked for whether it supports the claim.
>
> **For the Captain: nothing is needed.** `ward_room.reply_source_enabled` is still off. When you turn it on and restart, the crew is told of all three forms. Off means that nobody is told; a tag that a crew member writes all the same is read, and the API takes all three forms now.
>
> **Elsewhere.** A wider access to the event log is #1982, and a reply's source follows that rule when it changes. Counting claims by their source is #2318, and passing a claim on is #2321.

The orchestrator appends section 9a to #2333 first, then ends #2320.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Why R1 to R3 are recorded and not repaired here.** R1 is reached only by an injected fault or a coding defect, and no repair brought it in. The engineering principles name log-and-degrade as the default, and a guard here would be short. But it would be the only one among like neighbours, it would turn a coding defect into one line of the log and a missing function, and it needs a test and another review of its own. R2 is the event log's own bound, as old as its governed read, and a reply's reader gets no more from it than that reader's own tool gives. R3 is older than this change.

```markdown
## From AD-1447 (#2320, a Ward Room reply can name an event of the event log as its source)

- [ ] **R1, P2, injected-only, in the new wiring, by reading only: a failure to construct the optional reader of events stops the ship's start.** `_attach_reply_sources` (`startup/communication.py`, search `def _attach_reply_sources`) imports and builds `GovernedEventLogRead`, `EventOrigins` and the function of `_event_log_caller_of` without an exception boundary, and its call has none. An exception there ends `init_communication`, and the start is rolled back (`startup/rollback.py`). Reach: the constructors store their arguments, so it takes a coding defect or an injected fault. The neighbours are built in the same way (search `_register_event_log_query_tool`, `_register_oracle_query_tool`, `_register_read_record_tool`). Smallest repair: one boundary around the block that builds `events`, which logs a WARNING with the exception and leaves `events` None, so that records stay attached; decide at the same time whether the three neighbours get one. Case: replace `EventOrigins` with one that raises, call the function with a records store, and assert that it returns, that a record can still be named, and that the WARNING is there.
- [ ] **R2, P3, ordinary reach, on the base and not caused by AD-1447, by reading only: the governed read of the event log cuts a text before any known secret is masked.** `_governed_row` (`substrate/event_log.py`, search `def _governed_row`) keeps 128 characters of the category and of the event, 256 of the agent and 512 of the detail, and the SQL of `_GOVERNED_SELECT` cuts one character later. Secrets by pattern are redacted there; the values of the credential store are not known to it. A known value that lies across one of these bounds reaches the reader as its first characters, in `event_log_query` and in the source line of a reply. Reach: a credential in a category, an event's name or an agent id, or in a detail, where it lies across the bound. Smallest repair: none that is short. Either the governed read gets the masker and loads more than it shows, or a text that was cut loses its last word. Case: an event name with a known value across character 128; assert that no first part of the value is in the tool's masked output.
- [ ] **R3, P2, ordinary reach, on the base and not caused by AD-1447 (AD-1443), by reading only: the line of a post as a source cuts two labels before they are masked.** `_post_origin` (`ward_room/lookup.py`, search `async def _post_origin`) cuts the author and the channel's name to 80 characters each, and `masked_lookup` masks the line after that. Reach: a known credential in a callsign or in a channel's name, across the cut; `create_channel` sets no limit on a name's length (`ward_room/channels.py`, search `async def create_channel`). Smallest repair: take the two cuts out, as AD-1447 did for an event; the whole line is cut to 400 characters after the masking (search `def _origin_lines`). A very long channel name then costs the line's last sentence. Case: a channel whose name holds a known value across character 77, a reply that names a post there, and a lookup with the masker; assert that no first part of the value is shown.
```

## 10. Acceptance criteria

**The issue's "Done when" lines, and the test that holds each:**

- [ ] **A post can carry an origin reference, and reading it returns the original.** Posts and records, in AD-1443's file: `test_a_reply_names_a_post_and_the_next_reader_gets_the_original`, `test_a_reply_names_a_record_and_its_revision`, `test_a_crew_reply_names_its_source_and_another_reader_sees_it`. Events, in T-1: `test_a_reply_names_an_event_and_the_next_reader_sees_it`, `test_a_crew_reply_names_an_event_and_another_reader_sees_it`.
- [ ] **An edited post keeps its earlier bodies.** AD-1443's file: `test_an_edit_keeps_every_earlier_text_and_the_lookup_shows_the_newest`, `test_the_new_text_and_the_earlier_one_are_committed_together`.
- [ ] **A reference above the reader's level is refused.** AD-1443's file: `test_a_source_the_author_cannot_read_is_refused_in_one_text`, `test_a_hidden_source_reads_exactly_as_one_that_is_gone`. T-1: `test_a_reader_whom_the_rule_refuses_sees_none_and_names_none`, `test_an_author_gets_one_text_for_a_hidden_and_a_missing_event`.
- [ ] **Existing posts and the migration are unaffected.** AD-1443's file: `test_an_older_vessel_keeps_its_posts_and_gains_both`. T-1: `test_a_stored_event_reference_never_breaks_a_lookup`.

**Met with a limit, stated plainly:** "a post" is a reply. A thread's opening post names no source, which the order of work on the issue set as the scope. The first line holds for an event as long as the event log keeps it.

**This slice:**

- [ ] **No one reads more of the event log** (T-1: `test_a_reply_shows_an_event_to_exactly_those_whose_own_tool_gives_it`, `test_one_event_is_refused_and_answered_as_a_window_is`).
- [ ] An old reply does not show an event of a new log (T-1: `test_an_event_of_a_later_log_is_not_the_source`).
- [ ] No content in the log or the post, and no row without its audit (T-1: `test_neither_the_post_nor_the_log_holds_the_event`, `test_a_read_that_goes_wrong_shows_none_and_logs_no_content`).
- [ ] A known secret in an event's name, agent, detail or data is masked before the lookup cuts it (T-1: `test_a_known_secret_is_masked_before_a_long_label_is_shown`, `test_a_known_secret_in_an_event_is_masked`).
- [ ] The runs R1 to R5 of section 4 gave the named results; the mutation table held.
- [ ] #2333 holds the section "From AD-1447" with its items R1 to R3 (section 9a) before #2320 ends.
- [ ] `git diff --cached --stat` over C1 shows fifteen paths: this contract, ten under `src/`, two under `docs/`, two under `tests/`. `config/system.yaml` and the files that AD-1445 and AD-1446 changed are not among them.
- [ ] The two generated documents changed as section 3 says and in nothing else: one row of the reference, two lines of the facade baseline.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2320 ends with the comment of section 9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 39 SEARCH/REPLACE blocks: 35 in `src/` (S-1 one, S-2 four, S-3 one, S-4 one, S-5 twelve, S-6 nine, S-7 four, S-8 one, S-9 one, S-10 one), 0 in `docs/`, 2 in `tests/` (T-2) and 2 trackers (Q-GK1, Q-GK2). One new file beside this contract (T-1). Paths: fifteen in C1 (this contract, ten under `src/`, two under `docs/`, two under `tests/`), four in C2, nineteen in all. Generated files in C1: two (`docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`). Date placeholders 2 in the tracker blocks. T-1 20 functions, 33 cases (31 red, 2 green on the base); T-2's file 42 cases after the change (41 before); mutants 23 (M1 to M23; every anchor is one line; M13 and M14 share one, M17 and M23 share one), control 1, slow 0. Focused groups 6 (G1 to G6), with 13, 25, 12, 16, 14 and 1 files.

**Batching:** it can share a gate with an item that does not touch its files; it needs AD-1445 and AD-1446 in the base.

## 11. What this does not change

Who may read the event log, by what rule, and through which tool; the tool's request, schema and answers; what `query_governed` returns; the log's retention, its hash chain and `get_event_chain`; who may see a post or a record; the line of an unseen source; the opening posts of threads; the erase and the finder of #2359; the prompts while the setting is off; trust; the screens; `config/system.yaml`.

**What does change while the setting is off:** a tag for an event is read, and a stored `event:` reference is shown to those who may read the event (2.1, 2.6).

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-31, commit `35c0c8518e6fa98e1e3f14c1a186293d338f38f3`, tree `3aaf410a54139e1c4fdab1cad22da0eb5426225d`)

Every file that a block changes was read with `git show` at that commit. A search over all of `src/probos` or `tests` ran in the older worktree (`106281711`); `git diff --stat` from there to the tip shows what differs.

**For the revision after review round 1** the built files were read at `refs/tmp/ad1447-review-r1` (commit `5815ca879f42e0092f1d428a9f7aed91f2ea5227`, on the base `cb47438076d139b1d9a7223e5b402c5dbefbf0cb`).

**For the revision after review round 2** they were read at `refs/tmp/ad1447-review-r2` (tree `52ed3f4f3ef25ce748b11d32a48c3146729ea2c3`), and the searches over the whole tree ran in the orchestrator's build r2c (tree `28bb12b923b971a038fd7a96e7b972142ae54b77`). `git diff` between the two trees shows the two lines of the facade baseline and the capture times of the ledger, and nothing else.

| Claim | Evidence (file: search string) |
|---|---|
| The ids of events, and what the prune and `wipe` delete | `substrate/event_log.py`: `id              INTEGER PRIMARY KEY AUTOINCREMENT`, `DELETE FROM events WHERE id <= ?`, `await self._db.execute("DELETE FROM events")`; no statement names SQLite's own counter table |
| A soft reset deletes the log and keeps the Ward Room | `__main__.py`, `RESET_TIERS`: tier 1 `"files": ["scheduled_tasks.db", "events.db"]`; `ward_room.db` is in tier 3 |
| How long an event is kept | `config_models/core.py`, `class EventLogConfig`; `config/system.yaml`: `event_log:`; `runtime.py`: `clock=self.vessel_clock` under `await self.event_log.prune(` |
| The prune is a pass and not a rule of each append: it waits, then deletes from the oldest row on | `runtime.py`, `_event_log_prune_loop`: `await asyncio.sleep(cfg.prune_interval_seconds)` before each `prune`; `substrate/event_log.py`, `async def prune`: the age stage, then `if total > max_rows:`, each by `_delete_head` |
| An ensign with the Captain's grant may read the event log | `tools/event_log_access.py`: `event_log_refusal` asks for the permission held and not for a rank of its own; `EVENT_LOG_RANK_PERMISSIONS` gives an ensign `none` by default |
| The setting is asked by COMPOSE alone | `cognitive/sub_tasks/compose.py`: `if reply_source_enabled(self._runtime):`; `proactive.py`: `take_source(match.group(2).strip())` and `readable_origin(agent.id, source)` with no such question |
| The one read by id today asks no rule | `substrate/event_log.py`: `async def get_event_chain`, `"FROM events WHERE id = ?"` |
| The rule, its words and its inputs | `tools/event_log_access.py`: `def event_log_refusal` |
| The governed read: the order of rule, request, query and audit | `tools/event_log_query_tool.py`: `class GovernedEventLogRead`, `async def read`, `_record_attempt` |
| What calls that read | `OracleService.read_event_log` and `EventLogQueryTool.__init__`; attached in `startup/communication.py`: `oracle.attach_event_log_read(` |
| How a run establishes department and rank | `cognitive/agentic_dispatch.py`: `def resolve_agentic_identity`, called under `department, rank = _resolve_agentic_identity(` |
| How the registry finds the permission, and what it hands to the tool | `tools/registry.py`: `def resolve_permission`; `ctx["permission"] = held.value` |
| A refused call of the tool emits an event; the plain question does not | `tools/registry.py`: `self._emit_event(EventType.TOOL_PERMISSION_DENIED, payload)` in `check_and_invoke` only |
| The tool is registered only with the orchestrator on | `startup/communication.py`: `enabled=config.agentic_dispatch.orchestrator_enabled`; its default is False in `config_models/agentic.py` |
| The tool is registered before the sources are attached | `startup/communication.py`: `:894` and `:914` |
| `init_communication` has no trust network today, and the runtime has one by then | `startup/communication.py`: its parameters, `:369-396`; `runtime.py`: `self.trust_network = TrustNetwork(` at `:789`, the call at `:3460` |
| One question for the author and the reader | `ward_room/lookup.py`: `_origin_of` is called in `readable_origin` and `_with_origin` |
| An `event:` text today is no source and raises nothing | `ward_room/origins.py`, `parse_origin`: the last `return None`; `ward_room/lookup.py`: `OriginView(ORIGIN_UNSEEN)` |
| The line of an unseen source stands in a test of AD-1445 | `tests/test_ad1445_ward_room_erase.py:49` |
| A source's place and text are masked, and cut after that | `ward_room/lookup.py`: `origin = replace(origin, place=shown(origin.place)`; `cognitive/sub_tasks/query.py`: `masked_lookup`, then `render_lookup`; the cut is in `_origin_lines`, `_clip(origin.place, MAX_BODY_CHARS)` |
| The content firewall asks nothing of a decimal number | `cognitive/output_grounding.py`: `_CITED_ID` needs a letter from a to f; `ward_room/content_firewall.py`: `_PHANTOM_THREAD_RE` needs the word thread |
| The service passes one reader of sources on | `ward_room/service.py`: `records=self._record_origins,`, `def attach_record_origins` |
| The setting's words move two generated documents | `docs/development/config-reference.md:927` holds them (`scripts/gen_config_reference.py:170`: `field.description`); `docs/development/config-facade-baseline.yaml` holds a digest over them (`scripts/check_config_facade.py:976-981`: `model.model_json_schema(`, `digest(schema)`; compared at `:1275-1282`). What else was searched is in section 14 |
| A crew reply is checked at most twice, and the second check needs the first | `proactive.py:4534`: `readable_origin(agent.id, source) if source else None`; `:4545`: `**({"origin_ref": origin} if origin else {})`; `ward_room/service.py`, `_checked_origin`: `if not origin_ref:` returns None; after a refusal by `create_post` the reply is posted again without a reference |
| A write by the API is checked once | `routers/wardroom.py:360`: `origin_ref=req.origin_ref`; a search in `routers`, `cognitive`, `tools`, `startup` and `experience` finds no other place that passes one |
| One governed read makes at most one audit attempt | `tools/event_log_query_tool.py`, `async def read_event`: `_record_attempt` with `denied` or `failed`, or `_audited` for an answer; `if not batch.available:` returns before any |
| An attempt can leave no row | the same file: `_audited` withholds the output unless `audit_governed_query` gives True; `_record_attempt` logs a WARNING and keeps the refusal |
| The docstrings of S-3, S-5.11, S-6.1 and S-6.2 say no more than 2.4 | the same file, `async def read_event`: `event_log_refusal` is its first call, each of its paths makes at most one audit attempt, and it answers only through `_audited`; `ward_room/lookup.py`: a lookup asks `_origin_of` once, in `_with_origin` |
| Class sizes | `scripts/check_architecture_principles.py`: `SRP_MAX_DIRECT_METHODS = 15`; `WardRoomRecordLookup` goes from 13 to 14 methods; `EventLog` has a reviewed row in `architecture-baseline.yaml` for both triggers |
| A rank follows from a score | `crew_profile.py`: `def from_trust`; `config.py`: 0.5, 0.7 and 0.85 |
| What overlaps with the slices before | S-5, S-6, S-7.4, S-9, S-10 and T-2 change lines of AD-1443. `git diff --stat` from `95c3a5695` to the tip lists no file of a block here, so nothing overlaps with AD-1445 and AD-1446 |

## 14. Absence Verified (2026-12-31)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No governed read gives one event by its id | search in `substrate/event_log.py` at the tip for `WHERE id`, and for each `async def`; `_ALLOWED_KEYS` in the tool | `get_event_chain` (no rule) and the prune's delete; no key for an id | yes |
| No other code implements the reader's protocol in `src` | search in `src/probos` for `query_governed` and `EventLogReaderProtocol` | the protocol, `EventLog`, the tool, startup, and a docstring in `cognitive/retraction_rule.py` | yes |
| No runtime check of that protocol refuses a stand-in with one method | search in `src` and `tests` for `isinstance(` with `EventLogReaderProtocol` | one, in `tests/test_ad1129_eventlog_query_tool.py:1505`, of a real `EventLog` | yes |
| The new names are free | search in `src/probos` at the tip for `query_governed_event`, `read_event(`, `EventOrigins`, `_attach_reply_sources`, `_event_log_caller_of` in the files of section 3 | none | yes, for those files; the older worktree has none elsewhere |
| No test but T-2's holds the old refusal, note or tag | the diff of `tests`, `ui`, `docs` and `scripts` from the worktree to the tip, searched for `post or record`, `origin_ref names` and `REPLY_SOURCE_NOTE` | AD-1443's file, the reference document, and the unseen line in AD-1445's file, which stays | yes |
| The number is free | `git log --all --oneline --grep=AD-1447`; the files `prompts/ad-144*` | no hit; the highest is AD-1446 | yes; issue titles were enumerated by the orchestrator |

**What reads a setting's words (after review round 2).** The draft said that the facade check reads no description. That was false, and no search stood behind it. This one was run in the build r2c: in `scripts` for `description`, `model_json_schema`, `schema` and `model_fields`, and each check of section 7 read where it looks at `config_models`:

| Script | Reads a setting's description or type | What S-9 moves |
|---|---|---|
| `gen_config_reference.py` | description and type: it prints both (`:165-173`) | one row, section 3 |
| `check_config_facade.py` | both, by the digest of the JSON schema (`:976-981`) | two lines, section 3 |
| `check_config_profiles.py` | the type and the default (`annotation is bool`, `:161-170`), and reads of the environment by AST; no description | nothing; passed on r2 |
| `gen_capability_truth.py` | neither: it loads the configuration and follows each `configured_when` path to a value (`maturity/report.py`, the axis `configured`) | nothing, by reading |
| `check_architecture_principles.py` | neither: imports, attributes, calls, and the lines and methods of each class. S-9 makes `WardRoomConfig` one line longer, and the class has about 60 against a bound of 500 | nothing; passed on r2 |
| `check_seam_contracts.py` | neither: the names that modules and classes define, and the strings under `seam_ids` in the maturity declarations | nothing; passed on r2 |
| `check_store_registry.py` | neither: string constants only where they are bound to a name or passed to an `execute` call, and a `Field(...)` is neither | nothing; passed on r2 |
| `check_dormant_classes.py` | the description as one string constant among all others, and of that only what follows its last period or colon (`_uses`), to be matched with a class name. That is empty for the old words and for the new ones, since both end in a period | nothing, by reading |
| `check_config_readers.py` (report-only, not in section 7) | the description, for the one phrase of `INERT_MARKER` | nothing: neither text has the phrase |

Elsewhere, searched in the same tree:

- **The words themselves** (`its claim comes from`, `how to name the`): `config_models/crew.py`, the reference document, and a comment in `ward_room/models.py` about the column. No test holds them.
- **Tests that read the facade baseline:** `test_ad1270e1_config_facade` and the nine files `test_ad1270e2*`. Only the first has `schema_sha256`, and it runs the check itself; the nine have no digest and do not run it. The other tests that the search shows with `model_json_schema` or a field's `.description` ask other models.
- **`src/probos`:** no `model_json_schema` and no read of a setting's description. The descriptions that the settings screen shows are written by hand in `settings/section_registry.py`, which has no entry for `reply_source_enabled`.
- **The settings snapshot** of the UI's end-to-end tests (`ad1312s3-config-snapshot.json` under `ui/e2e`) holds values and the hand-written descriptions. `reply_source_enabled` stands nowhere in it, so S-9 cannot make it stale.
- **Workflows:** nothing under `.github` names these scripts or documents.

**What the code's own words say of reads, checks and audit rows (the last repair before review round 3).** This contract was searched, in any case, for `audit`, `one row`, `one read`, `each read`, `every read`, `once`, `twice`, `at most`, `two checks`, `records that` and `always writes`, and each comment and docstring of the REPLACE blocks S-1 to S-10, of T-1 and of T-2 was read:

- **Changed, because the old words promised a row or a check without the exceptions of 2.4:** the docstrings of S-3, S-5.11 (`EventOrigins`), S-6.1 and S-6.2, and one message of T-1 (`test_a_reference_that_is_no_event_id_is_refused_before_any_read`), which read more out of an empty audit than that no row is there.
- **Left, because they are true as they stand:** `read_event` in S-4 names the audit of `read` and gives no count, and the docstring of `read` has the exceptions; `_audited` says that the rows are withheld without the record; `query_governed_event` in S-2.4 says that it asks no rule; S-7 speaks of who the caller is, and of no count. In T-1, `"the write and the lookup"` names the two rows that the same line asserts, and "the same wiring runs once more" is about the wiring.

**The stand-ins in `tests` are not complete readers any more.** `_AvailableReader`, `_CountingReader`, `_FailureReader` and `_CancellationReader` in `tests/test_ad1129_eventlog_query_tool.py` have no `query_governed_event`, so a type checker would not accept them as an `EventLogReaderProtocol`. Nothing checks it: only window reads go through them, the one `isinstance` question is asked of a real `EventLog`, and no workflow under `.github/workflows` runs a type checker (the orchestrator's search). The two stand-ins of `tests/test_ad1400_sa_the_oracle_reads_the_eventlog.py` are subclasses of `EventLog` and have the method.

**Not verified:** I ran nothing, so every result above is a reading. I read no live data: how often the crew reads the event log, and how many replies could name an event, is not known. That an agent of a default start holds the permission is a reading of the default trust (0.5, a lieutenant); the started-ship test names it as a premise. Whether the tool registry's stop is asked elsewhere before a stopped agent's lookup was not traced.

**Existing names that hold one of the letter groups this contract avoids:** `resolve_agentic_identity`, `_resolve_agentic_identity`, `AgenticIdentityUnresolved`, `resolve_permission` and `make_reader_identity_resolver` (S-7, T-1, sections 2.3 and 13).

## 15. Prior Art and Blind Spots

Two outside searches, read from the search results only. SQLite keeps the counter of such ids in a table of the database itself ([AUTOINCREMENT](https://sqlite.org/autoinc.html)), so it goes with the file; that is the ground of 2.2. An audit log that is read by entry id commonly asks for the permission of the one who reads ([Camunda](https://docs.camunda.io/docs/next/components/audit-log/overview/access-control), [Dynatrace](https://docs.dynatrace.com/docs/dynatrace-api/environment-api/audit-logs/get-entry)). **Adopted:** the reader's permission decides, not the author's. No source was found on a reference that outlives its log entry. From inside: AD-1443 (one question for the author and for each reader), AD-1400 (one source of the rule), AD-1129 (no content without a committed audit row), BF-942 (the prune cuts the head only). `docs/research/reference-projects.md` was not examined; considered, deferred.

- **An event source is short-lived.** The event log's pruning pass aims at seven days, the Ward Room keeps far more. An old reply then says that a source was given and cannot be seen. That is true, and a copy of the event would pass by the rule and the prune. Considered, deferred: a longer life for events that are cited.
- **Most of the crew sees no event.** A medical officer who reads the reply learns only that it has a source that is hidden from it. Who should see more is #1982.
- **A lookup under a refused reader can write one row `denied` in the audit,** if the append commits (2.4). Someone who counts refusals of `event_log_query` should leave out those with the single name `event_id`.
- **The event log's own audit rows are events too,** and a reply can name one. The tool shows them to the same readers today.
- **A true event can still not support the claim.** The next reader sees both, which is the control.
