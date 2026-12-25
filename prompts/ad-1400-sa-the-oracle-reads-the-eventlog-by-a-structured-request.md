# AD-1400 slice A (#1982): the Oracle reads the EventLog by a structured request

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 (v2, after review round 1; v3, after review round 2)
**Status:** v3, ready to build. It answers review round 2 of v2's candidate (tree `15d72d6769d41d4156cd302f6af797fdf3cb83b8`). Nothing was executed: every count here comes from reading. **Owning issue:** #1982 (AD-1400), which stays with the backlog after this slice for slices B to F. The authored part of each commit body ends with `Refs #1982.`; only the repository's standing attribution trailer follows it.
**Dependencies:** AD-1129 (the governed query and its tool), AD-1139 (startup already hands the Oracle to the tool registration step), both in the base.
**Base:** main `3f7f8ecb523fec320f1e7418fee51151870981e6` (`3f7f8ecb5`), read at `G:\tmp\read-main-3f7f`. v1 stood on `3f860171c`; of the files this slice touches, only the trackers moved since. While v3 was written main moved to `b4e96d1c6` (#2270, the other lane's AD-1364 S1): `git diff --stat` names 18 files, all under `ui/` or `prompts/` but the two trackers and the two ledger files. No product or Python test file moved, the anchors of Q-K1 and Q-K2 are still there, and every line and count here holds on it too. Merge it before the gate and regenerate the ledger files. Every SEARCH anchors on text; `base :N` is a reading aid.
**Number:** AD-1400, existing. This is slice A of #1982. No new AD, BF or issue.
**Decision:** one structured read on the Oracle beside `query()`; the crew's `event_log_query` tool asks the Oracle (consults of 2026-12-24 22:12Z, 2026-12-25 02:03Z and 07:51Z, narrowed in section 2).
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR.
**Size:** product: one new module `tools/event_log_access.py` and hunks in `tools/event_log_query_tool.py`, `cognitive/oracle_service.py`, `startup/communication.py`; one new test file. No existing test changes. Estimated tests: 51 nodes. All counts stand once, at the end of section 13.
**Text:** all new text is ASCII and holds none of the three word stems the request names; tracker and commit text hold none of the status words of `_STATUS_PATTERNS` (`scripts/gen_ad_ledger.py:137`); commit subjects carry no `AD-` or `BF-` token.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

**What v3 changes, and why (review round 2, each finding confirmed by reading the code and the reviewer's probe):**

| Finding | Verdict | Change |
|---|---|---|
| 1, P2, accepted request input alone: a filter text holding a lone surrogate (what the JSON text `"\ud800"` decodes to) is accepted, breaks in SQLite, and counts as a tool fault | confirmed. v2 listed it in section 11 as something not repaired; that was wrong, because nothing has to be injected | D13; new block Q-15; T5 (4 nodes), T13 (1), T16 (the control) |
| 1, wider than reported: the same text as a **key** of the request | found while listing where request text can go. The request is refused as `unknown_parameter`, but the key's name goes into the audit row, and from then on **every read that covers that row fails**, for every reader, until the row is pruned. The base has the same defect | D14; new blocks Q-16 and Q-17; T14 (3 nodes) |
| 2, P3, injected-only: property (b) and a docstring promise more than the read does when an audit is not recorded | confirmed; the behaviour stays | property (b), section 4 and the docstring of Q-4 now say the same; T17 (2 nodes) holds it |
| Both rounds found one input class the parser had missed | the class is now covered as a whole and not case by case | D15; T15 (1 node) sends 206 odd requests through the real store and allows no failure |

Blocks changed against v2: Q-4 (one docstring), Q-13, Q-K1, Q-K2. New: Q-15, Q-16, Q-17. The others are v2's, unchanged.

**What v2 changed, and why (review round 1; round 2 found all four settled by execution):**

| Finding | Verdict | Change |
|---|---|---|
| 1, P2, ordinary: a date whose UTC form is outside the calendar raises out of the read | confirmed, and wider than reported: the same date beside another error (an unknown key) raises from the audit details of the refusal, so a repair in the query parser alone would miss it. The base has the same defect | D11; new block Q-14; T5 (3 nodes), T10 (1), T13 (2), one line in T2 |
| 2, P2, injected-only: an audit failure does not name its error's type | confirmed | repaired now: property (b) promises it and it is one line. Q-4; T4 (1 node, and a type for each) |
| 3, P3, ordinary: the PR paragraph has no date | confirmed | section 10, with the rule in section 3 step 4 |
| 4, P3, injected-only: the result type accepts an unknown status, and an answer with a code or a reason | confirmed; an answer with a reason only passes as well | repaired now: D4 promises it, and slice B will store this type. Q-1; T12 (3 nodes) |

Blocks changed against v1: Q-1, Q-4, Q-13, Q-K1, Q-K2. New: Q-14. Q-2, Q-3 and Q-5 to Q-12 are v1's, unchanged. T5 also asserts now that an invalid request is audited, and M18 and M19 have a longer Old text, because the type name now stands in two messages.

## 1. Problem

Twice the crew stalled for want of one EventLog read (#1982). On 2026-11-29 they sent the Captain 11 DMs and exchanged about 90 crew-to-crew DMs. On 2026-12-24 five crew each said they could not run a pull that one read-only query answered. The Captain chose the route: the crew ask the Ship's Computer, and it uses the Oracle.

- **The Oracle has no EventLog read.** `OracleService.query()` takes free text and merges seven tiers (`oracle_service.py:669-833`). None of them is the EventLog.
- **The governed read exists, inside one tool.** `EventLogQueryTool.invoke` (`event_log_query_tool.py:517-615`) holds the access check, the parser, the bound and the audit in one body. No other caller can use them without copying them.
- **The access rule stands twice.** The departments are typed in `event_log_query_tool.py:31` and again in `startup/communication.py:74`. If the Captain widens access, both must change, and nothing says so.
- **`OracleService` drops failures.** In `query()` a tier that raises is logged at debug and leaves no result (`:733-734`, `:754-755`), so a failed read looks the same as an empty one. That is what an EventLog read must not do.
- **A wrong date can look like a broken tool (found in review round 1).** `0001-01-01T00:00:00+00:01` is well formed, but its UTC form lies before year 1, so `_parse_rfc3339` (`event_log_query_tool.py:97`) raises `OverflowError`. The caller gets `Tool event_log_query failed: date value out of range` and no audit row, and two such calls in one run count as a tool fault. The base does this too; the moved code would carry it into the Oracle.
- **So can a wrong text (found in review round 2 and in this revision).** JSON can carry half of a surrogate pair, and Python decodes it to a character that UTF-8 cannot encode. As a filter it passes the schema and the parser, SQLite refuses it with `UnicodeEncodeError`, and the caller's mistake is recorded as a failure of the tool. As an unknown key it is refused, but its name is stored in the audit row as a JSON escape; `query_governed` decodes the row, encodes it again to measure it (`event_log.py:319-327`), and raises. One such call makes every later read of the audit rows fail while that row is in the window.

**Reach:** ordinary for the path (each `event_log_query` call in a 1:1 chat or a work item goes through the Oracle after this slice). The visible effect for the crew is small; see section 4.

**What the live log would show, and was not read:** the issue's counts (11 DMs, about 90 crew DMs, 5 crew) are quoted from its comments. Governed reads leave rows in the live EventLog itself, category `audit`, event `event_log_query`, with the actor, department, rank and outcome. They would say how often each crew member has read it. Nothing here depends on that number.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | The method | **`OracleService.read_event_log(request, *, caller)`**, beside `query()`. It is not a tier: no tier runs it and it runs none. |
| D2 | The request | **The mapping the tool takes today:** `start_time`, `end_time` (at most 7 days apart), at least one of `category`, `event`, `correlation_id`, `agent_id`, then `limit` (1 to 200), `order`, `aggregate`. Any other key is refused, so free text has no way in. |
| D3 | Choosing fields | **Not in this slice.** A row has the same eleven fields for everyone. See below the table. |
| D4 | The answer | **`EventLogReadResult`**: `answered` with the output, `refused` with a code and a reason, or `failed` with a code and a reason. These three and no other status can be built: an answer has an output and neither code nor reason; the other two have both and no output. |
| D5 | The access rule | **One module, `tools/event_log_access.py`.** Startup registers the tool from it and the read checks it again. Today's scope, word for word: Engineering, Science and Security; read by default from lieutenant up; the Captain's grants and restrictions as before. |
| D6 | Who the caller is | **`EventLogCaller(actor_id, department, rank, held)`**, filled by the tool from the context that `ToolRegistry.check_and_invoke` writes (`registry.py:503-508`). A caller cannot name itself. |
| D7 | The real caller | **The `event_log_query` tool.** It hands every request to the Oracle. Ranked below. |
| D8 | Where the read's code lives | **`GovernedEventLogRead`, beside the parser it uses** in `event_log_query_tool.py`: the body of today's `invoke`, moved. The Oracle holds a reference to it, so `oracle_service.py` gets three small hunks. |
| D9 | No Oracle at startup | `cognitive_services.py:797-819` lets the vessel start without one. The tool then runs the same governed read directly, as today. One class does the work either way. |
| D10 | The tool's words | **Unchanged:** `event_log_query_denied`, `_invalid:<code>`, `_unavailable`, `_failed`. Fault filing reads them (`tools/protocol.py:94-115`), and tests pin them. The reason stays on the Oracle's result. Two requests change their answer: the date of D11 gets `_invalid:start_time` or `_invalid:end_time`, where the base raised, and the text of D13 gets `_invalid:<filter>`, where the base said `_failed`. |
| D11 | A date outside the calendar | **A request that is not valid, said by the date parser itself:** `_parse_rfc3339` turns the `OverflowError` of its UTC conversion into `_InvalidRequest(field)`. Ranked below. |
| D12 | What a failure says | **The type name of its error, never the text,** for a query that raised and for an audit that was not recorded. A sink that answers `False` counts as the read's own `RuntimeError`. |
| D13 | A filter text that UTF-8 cannot encode | **A request that is not valid, said where the filter texts are checked:** the loop over `_FILTER_FIELDS` in `_parse_query` encodes each text once and turns `UnicodeEncodeError` into `_InvalidRequest(name)`. All four filters, one place. Ranked below. |
| D14 | A key that UTF-8 cannot encode | **Refused as `unknown_parameter`, as before; the audit row keeps it with `?` for the bad character.** One helper, `_storable_name`, used by both ways a key's name gets into an audit row: `_parameter_names` (denied and invalid requests) and `audit_denied_invocation` (the registry's denial). Ranked below. |
| D15 | One validation step, or a translation for each case | **One step, and it is the parser:** `_parse_query` is the only way from a request to the store. What was missing was a statement of what may leave it, and a test of that statement. Both are below. |
| D16 | What the audit guarantees | **A success is answered only when its audit row is recorded.** For a refusal or a failed query the audit is attempted: when it is not recorded a warning is logged and the result stands, because there are no rows to withhold and a refusal must not turn into a failure of the tool. An unavailable log gets no attempt. As on the base. |

**D3, why no field choice.** The request for this contract lists "fields". I leave it out. The issue wants many analysts to share one pull of the same data; if each may pick fields, the same window becomes several different results and slice B's sharing key splits. It would also change the tool definition the crew see, which `test_ad1179_tool_schema_golden.py` and `test_ad1129_eventlog_query_tool.py:1483` pin. If output size becomes a problem, it can be added with B's key in view.

**D7, options for the real caller, ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | `event_log_query` asks the Oracle | live today in 1:1 chats (`cognitive_agent.py:5144`) and work items (`:2679`); the caller's department, rank and permission are already established; one path; no change to what the model sees |
| 2 | The `oracle_query` tool also takes an EventLog request | six departments and ensigns hold it, so a refusal would be seen; but its permission is not the EventLog's, its definition is pinned, and its contract is "shared knowledge" |
| 3 | The Ward Room lookup (`sub_tasks/query.py:238`) | takes free text, needs the top recall tier, and carries no department or rank; this is slice D |

**D11, where to translate the error, ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | in `_parse_rfc3339`, around the conversion | all four calls of the parser are covered, two in `_parse_query` and two in `_raw_audit_details`; the code names the field; the audit path is the existing one |
| 2 | in `_parse_query`, once around both dates | misses the audit details: a request refused for another cause would still raise there |
| 3 | catch every exception of the parser in `read()` | a defect of our own would be reported as the caller's mistake, and no field is named |
| 4 | refuse years outside a range we choose | a new rule that the schema does not state; it would refuse windows that today answer with zero rows |

**The date arithmetic of a request, enumerated.** One place is enough, because one operation can leave the calendar:

| Operation | Can it raise on a request? |
|---|---|
| `datetime.fromisoformat` (`:92`) | `ValueError` only, translated since AD-1129 (month 13, year 0, an offset of a day or more) |
| `parsed.astimezone(timezone.utc)` (`:97`) | **yes, `OverflowError`:** a positive offset at the start of year 1, a negative one at the end of year 9999. D11 |
| `start_time >= end_time`; `end_time - start_time` (`:128`, `:130`, `:190`) | no: both are in UTC, and the widest difference, 9,999 years, is far inside `timedelta`. The seven-day limit compares seconds; nothing is added to a date |
| `int(window_seconds)` (`:174`, `:192`) | no: at most 604,800 |
| `astimezone` in `_validate_governed_spec` (`substrate/event_log.py:404-405`) | no: the values are already in UTC, and it runs inside the guarded query |
| `isoformat()` in `_build_output` (`:279-282`) | no: a UTC date inside the calendar |
| `row.timestamp.astimezone` (`:209`) | not from the request; a bad stored row gives `failed`, as before |

**D13, where to refuse the text, ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | in `_parse_query`, beside the type and length check of the filters | all four filters, the code names the filter, no query runs, and the invalid-request audit is the existing one, which holds names and never values |
| 2 | catch `UnicodeEncodeError` around the query in `read()` | the query has already run, no filter is named, and a stored row that cannot be encoded raises the same error, so a real failure would be blamed on the caller |
| 3 | in the store's own check (`_validate_governed_spec`) | it raises `ValueError`, which the read must keep treating as a failure; it would need a translation as well |
| 4 | a `pattern` in the tool's schema | changes the definition the crew see, which is pinned; and nothing on this path validates arguments against the schema |
| 5 | replace the bad character and query on | answers a question nobody asked |

**D14, where to make the key's name storable, ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | in the tool's module, where a key's name becomes an audit name (two places, one helper) | covers every request; the store and its other readers stay as they are. `cognitive/capability_triage.py:283-285` does the same with the same `?` |
| 2 | in the store, `_bounded_redacted_text` (`event_log.py:140`) | one line, and it would also heal rows that other writers stored; but the durable events (`durable_events.py:591`) and the retraction rule (`retraction_rule.py:297`) read through it too, so it is a change to three subsystems. It is worth an issue of its own (section 11) |
| 3 | drop such a key from the audit | the row would no longer show that a key was there |
| 4 | record the escape, `\ud800` as six characters | says more, but the cap of 64 then needs a second cut |

**D15, what may leave the parser.** A request value reaches the store only inside the `EventLogQuerySpec` that `_parse_query` builds (`:161-172`). With Q-14 and Q-15 every part of it is of a kind the store accepts:

| Part | What the parser lets through | Why the store cannot refuse it |
|---|---|---|
| `start_time`, `end_time` | a UTC date inside the calendar, in order, at most 7 days apart | bound as ASCII text |
| `category`, `event`, `correlation_id`, `agent_id` | absent, or 1 to the cap of characters **that UTF-8 can encode** (Q-15). A NUL is allowed and matches no row | bound as text; compared with `=`, never as a pattern |
| `limit` | an `int` from 1 to 200, no `bool` | bound as `limit + 1` |
| `order`, `aggregate` | one of our own constants | `order` picks one of two literals; `aggregate` is never bound |

Request text also goes to these places, and no other:

| Place | What gets there |
|---|---|
| the audit row (`event_log.py:1157-1174`) | key names, at most 10 of 64 characters (Q-16, Q-17); the window in seconds; the aggregate, only when it is one of ours. Never a filter value |
| the reason and the tool's error | the code, which is one of our own words: `unknown_parameter` does not repeat the key |
| the tool-call rows of AD-1224 (`tools/executor.py:187-200`) | our own key names; any other key as a keyed hash; no values |
| the caller (`actor_id`, department, rank) | nothing: the registry writes them. The request's `agent_id` is a filter only |

**Is one bounded step for every string and date the better shape?** Yes as a rule, and the parser already is that step; so the design stays. A separate sweep over all strings before the parser would add nothing: dates must match an ASCII-shaped pattern, `order` and `aggregate` must equal our constants, an unknown key is refused by name, and a sweep would not have caught the calendar edge, which is well-formed text. What was wrong in both rounds was the claim "the parser covers it" without a list and without a test. T15 is that test: 22 odd JSON values in each of the nine keys, and 8 odd bodies, through the real store; none may end as a failure or an exception, and each leaves an audit row.

Heavier designs rejected, one line each:
- **An EventLog tier inside `query()`:** free text cannot name a window, and #1966 S2 to S7 will change how tiers run.
- **A department and rank gate for the whole Oracle:** nothing else in it needs one now.
- **A reason in the registry's own denial:** it would reach no crew member, because the agentic loop refuses a tool outside the offer first (`agentic_loop.py:2651-2657`).
- **Moving the parser to a new module:** a 300-line move with no gain; `test_ad1179_vocabulary_constants.py:131-138` reads it where it is.
- **Correcting the standing-orders line in this slice:** see section 11.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Get-Item .\src).FullName` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

0. **C0, the contract.** Subject: `Build prompt for a structured EventLog read through the Oracle (#1982)`. Path: this file.
1. **C1, the change.** Create Q-13's file first and run it on the unchanged product (F0): 50 nodes fail and 1 passes. Then apply Q-1 to Q-12 and Q-14 to Q-17 and run F1. Subject: `The Oracle reads the EventLog by a structured request (#1982)`. Paths: `src/probos/tools/event_log_access.py`, `src/probos/tools/event_log_query_tool.py`, `src/probos/cognitive/oracle_service.py`, `src/probos/startup/communication.py`, `tests/test_ad1400_sa_the_oracle_reads_the_eventlog.py`.
2. **Mutants (section 6)** in a detached scratch worktree of C1, removed afterwards.
3. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: the Oracle reads the EventLog (#1982)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. Diff Reviewer (section 8), the gate (section 7), the PR (section 10). If C2 is made on a day other than 2026-12-25, put that day in the PR paragraph too.

**May not:** edit `OracleService.query()` or any `_query_*` tier, `substrate/event_log.py`, `protocols.py`, `tools/registry.py`, `tools/protocol.py`, `cognitive_agent.py`, `cognitive/sub_tasks/`, `ward_room/`, a configuration file, a standing order, an existing test or any file under `ui/`; add a dependency.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- F0 gives anything but 50 failed and 1 passed.
- A mutant cell differs from section 6, or a focused test is red.
- An existing test needs a change.
- "Access is denied (os error 5)" before a command starts.

## 4. Captain boundary and licence posture

- **No Captain decision is needed for this slice.** It keeps today's access, spends nothing, and changes no default, setting, schema or stored row.
- **One question stays with the Captain on #1982, and this slice does not depend on it:** may Medical, Operations and Bridge read the EventLog, read-only, from lieutenant up? The recommendation stands: yes, after a look at how sensitive the rows are. Slice D needs the answer, and the acceptance replay cannot pass without it. After this slice his "yes" is one line in one module.
- **What he will notice: almost nothing.** The same crew can read the same rows. An Engineering, Science or Security officer in a 1:1 chat gets the answer they got before, now by way of the Oracle. Of the 16 default crew posts, 7 are in those departments (2 Engineering, 4 Science, 1 Security).
- **Said plainly:** this slice alone would not have prevented 2026-12-24. Nova, Tucker, Reed and Ezri are outside the three departments, and Ward Room turns do not get the read until slice D.
- **His to do:** restart the vessel. If he wants to see it: ask an Engineering officer in a 1:1 chat for the last `system` / `stopping` event of the past week.
- **It would need the Captain** to widen the departments or ranks, or to post rows where more crew can read them.
- **License posture.** No new dependency. Nothing crosses the OSS/commercial boundary.

**Consumer trace: from an agent's tool call to the answer and each refusal**

| Step or case | What happens |
|---|---|
| Offer | `agentic_dispatch.py:3662-3671` offers `event_log_query` only when the registry says the agent may read. Unchanged. |
| An agent without access names the tool anyway | the loop answers with its "not in your current tool list" text; neither the registry nor the Oracle is asked. Unchanged. |
| The registry denies (another caller of the registry, or access switched off during a run) | `ToolPermissionDenied`; its audit is attempted through `audit_denied_invocation` (`registry.py:437-452`). Unchanged, but for the key names of D14 (Q-17). T14 |
| Request with rows | registry, tool, `oracle.read_event_log`, `GovernedEventLogRead.read`, `EventLog.query_governed`; `answered` with the envelope the tool returned before. T1, T11 |
| Request with no rows | `answered`, `matched_count` 0, `rows` empty. T2, with a control in the same window |
| Caller without access at the Oracle | `refused`, code `denied`, the reason names department, rank or permission; no query runs; its audit is attempted. T3 |
| Request that is not valid | `refused`, code `invalid:<what>`; no query runs; its audit is attempted. T5 |
| The audit of a refusal is not recorded (the sink raises, or answers `False`) | the refusal stands, with a warning in the log (D16). T17 |
| A filter text holding a lone surrogate, such as the JSON `"\ud800"` | the model's reply is parsed with `json.loads` (`llm_client.py:2418`), which lets it through; the loop, the registry and the tool pass it on. `refused`, `invalid:<filter>`, no query. The tool answers `event_log_query_invalid:category`; `is_caller_input_error` knows the mark, so neither fault detector counts it, however often it repeats in a run. On the base and on v2: `event_log_query_failed`, and two such calls were a tool fault. T5, T13; T16 is the control: a whole pair is one character, and it is found |
| A key holding a lone surrogate | `refused`, `invalid:unknown_parameter`, or `denied` for a caller without access, here or at the registry. The audit row holds the name with `?`, and later reads of the audit rows are answered. On the base and on v2 each later read that covers the row fails. T14 |
| A date whose UTC form is outside the calendar, such as `0001-01-01T00:00:00+00:01` or `9999-12-31T23:59:59-00:01` | the same refusal: `invalid:start_time` or `invalid:end_time`, its audit attempted, no query. The tool answers `event_log_query_invalid:start_time`, `is_caller_input_error` knows that mark, and `detect_tool_defect` does not count it, however often it repeats in a run. On the base and on v1 the tool raised, and two such calls were a tool fault. T5, T10, T13 |
| The query raises | `failed`, with the error's type name and never its text; its audit is attempted. T4. Twice in one run it is still a tool fault. T13 |
| The EventLog has not started, or no read is attached | `failed`, code `unavailable`. T4 |
| The audit row of a **successful** read is not written (the sink raises, or answers `False`) | `failed`; the reason holds the error's type name (`RuntimeError` for `False`) and never its text; the rows are withheld, as today. The tool answers `event_log_query_failed`, as before. T4 |
| `oracle_query`, the passive recall, the Ward Room lookup, `GET /api/oracle` | call `query()` as before and cannot reach the EventLog. T8 |

**A limit, stated so nobody assumes otherwise.** In this slice the Oracle's own access refusal is a second check behind the offer and the registry, so no crew member sees its reason yet. Its first live reader is slice D, whose callers do not pass through the tool registry. The answered, not-valid and failed branches are live now.

## 5. Tests

New file `tests/test_ad1400_sa_the_oracle_reads_the_eventlog.py` (Q-13). Everything is real unless named: `EventLog` on a temporary database with a seeded `system` / `stopping` row, `OracleService`, `ToolRegistry`, the registration step, the agentic executor (T1, T13) and `init_communication` (T11). Stand-ins: a scripted model, a store that raises, an audit sink that refuses, an audit sink that raises.

"On v2" is the reviewed candidate, tree `15d72d67`, with only the test file replaced by v3's. It shows that the new nodes see what the review found; it is not a step of the build.

| Id | Node(s) | Claim | On the base | On v2 |
|---|---|---|---|---|
| T1 (1) | `test_a_crew_request_reaches_the_log_through_the_oracle` | D7: an Engineering agent's tool call runs once through the Oracle, and the model's next request holds the row | 1 fails | passes |
| T2 (1) | `test_a_window_without_such_a_row_is_an_answer` | D4: zero rows is `answered`; a control in the same window shows its row; the first minute of year 1 is a window like any other | 1 fails | passes |
| T3 (7) | `test_who_may_not_read_is_refused_with_a_reason_and_no_rows[medical]`, `[operations]`, `[bridge]`, `[nobody]`, `[unknown_rank]`, `[ensign]`, `[no_permission]` | D5, D6: refused with the right reason, no query run, the refusal in the audit rows; the same request by an Engineering lieutenant is answered | 7 fail | pass |
| T4 (5) | `test_a_failed_read_is_never_shown_as_zero_rows[query_raises]`, `[audit_refused]`, `[audit_raises]`, `[not_started]`, `[unattached]` | D4, D12: `failed`, a reason, no output, no error text; for the first three the reason holds the error's type name | 5 fail | pass |
| T5 (11) | `test_a_request_that_is_not_structured_is_refused[free_text]`, `[no_filter]`, `[eight_days]`, `[too_many]`, `[before_the_calendar]`, `[after_the_calendar]`, `[unknown_key_and_early_date]`, `[category_not_text]`, `[event_not_text]`, `[correlation_id_not_text]`, `[agent_id_not_text]` | D2, D11, D13: refused with the code, no query, one audit row `invalid` without the text. The last four are decoded from JSON: a high half, a low half at the end, a pair in the wrong order, a cut pair | 11 fail | 4 fail: the last four |
| T6 (1) | `test_a_read_returns_no_more_than_its_limit` | the row bound, and `truncated` says so | 1 fails | passes |
| T7 (1) | `test_the_access_rule_has_one_source` | D5: change the rule in its module, and the registration and the Oracle both follow | 1 fails | passes |
| T8 (1) | `test_the_read_runs_no_tier_and_no_tier_runs_it` | D1, both directions, with a control that the tiers do touch the stores | 1 fails | passes |
| T9 (1) | `test_without_an_oracle_the_tool_still_reads` | D9 | 1 passes | passes |
| T10 (5) | `test_the_tool_answers_in_the_words_it_had[medical]`, `[limit]`, `[date]`, `[not_started]`, `[query_raises]` | D10, D11, through the Oracle | 5 fail | pass |
| T11 (1) | `test_startup_gives_the_tool_the_oracle` | the wiring, through the real `init_communication` | 1 fails | passes |
| T12 (6) | `test_a_result_says_one_thing[failure_with_rows]`, `[refusal_without_a_reason]`, `[answer_without_output]`, `[unknown_status]`, `[answer_with_a_code]`, `[answer_with_a_reason]` | D4 | 6 fail | pass |
| T13 (3) | `test_only_a_real_failure_counts_as_a_tool_fault[early_date]`, `[lone_surrogate]`, `[query_raises]` | D11, D13, the whole path: the model asks twice in one turn; an early date and a decoded lone surrogate are each audited as `invalid` twice and are no tool fault; the control, a query that raises, is a fault with a count of 2 | 3 fail | 1 fails: `lone_surrogate` |
| T14 (3) | `test_a_refused_request_leaves_an_audit_that_can_be_read[invalid]`, `[denied]`, `[registry]` | D14: a key holding a lone surrogate, refused by the parser, by the read's access check and by the registry; the next read of the audit rows is answered and shows the refused attempt | 3 fail | 3 fail |
| T15 (1) | `test_no_request_ends_as_a_failure` | D15: 206 requests with odd values, keys and shapes; each is answered or refused, both occur, and each leaves an audit row | 1 fails | 1 fails |
| T16 (1) | `test_text_in_any_script_is_a_filter` | D13, the control: four filters outside ASCII, one of them a whole surrogate pair in the JSON, find their row | 1 fails | passes |
| T17 (2) | `test_a_refusal_stands_when_its_audit_is_not_recorded[audit_refused]`, `[audit_raises]` | D16: a denied and an invalid request stay `refused` | 2 fail | pass |

On the base: 50 failed, 1 passed. On v2: 9 failed, 42 passed. On v3: 51 passed. The imports of new names sit inside helpers, so the file is collected on the base and each node fails by itself: the new module is missing, the Oracle has no `attach_event_log_read`, or the registration step and `init_communication` do not pass the Oracle on. T9 is the regression guard. `test_ad1129_eventlog_query_tool.py` is the rest of it: it runs the moved code without an Oracle, unchanged.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once; the script asserts the count before writing. No row spans lines. Tags: **ACC** `src/probos/tools/event_log_access.py`, **TOO** `src/probos/tools/event_log_query_tool.py`, **ORA** `src/probos/cognitive/oracle_service.py`, **COM** `src/probos/startup/communication.py`. One command for every row and for F0:

`PY -m pytest tests/test_ad1400_sa_the_oracle_reads_the_eventlog.py -q -n 0`

It collects 51 nodes.

| Mutant | File | Old | New | Expected red |
|---|---|---|---|---|
| M1 any department reads | ACC | `if department not in EVENT_LOG_DEPARTMENTS:` | `if False:` | T3 medical, operations, bridge, nobody; T7; T10 medical; T14 denied; T17 (2): 9 |
| M2 any rank reads | ACC | `if rank not in EVENT_LOG_RANK_PERMISSIONS:` | `if False:` | T3 unknown_rank: 1 |
| M3 no permission needed | ACC | `if held is None or not permission_includes(held, ToolPermission.READ):` | `if False:` | T3 ensign, no_permission: 2 |
| M4 the refusal is ignored | TOO | `if refusal is not None:` | `if False:` | T3 (7), T7, T10 medical, T14 denied, T17 (2): 12 |
| M5 a failed query is shown as zero rows | TOO | `return EventLogReadResult.failed("failed", f"the EventLog query did not complete ({type(exc).__name__})")` | `return EventLogReadResult.answered({"status": "ok", "matched_count": 0, "rows": []})` | T4 query_raises, T10 query_raises, T13 query_raises: 3 |
| M6 a log that has not started is queried on | TOO | `if not batch.available:` | `if False:` | T4 not_started, T10 not_started: 2 |
| M7 an unrecorded read returns its rows | TOO | `raise RuntimeError("governance audit did not commit")` | `pass` | T4 audit_refused: 1 |
| M8 the tool goes round the Oracle | TOO | `if oracle is None` | `if True` | T1, T11, T13 (3): 5 |
| M9 startup does not pass the Oracle | COM | `oracle=oracle,  # AD-1400 slice A` | `oracle=None,` | T11: 1 |
| M10 the read is not attached | COM | `if oracle is not None:` | `if False:` | T1, T7, T11, T13 (3), T14 (3): 9 |
| M11 startup types its own departments | COM | `allowed_departments=EVENT_LOG_DEPARTMENTS,` | `allowed_departments=("engineering", "science", "security"),` | T7: 1 |
| M12 startup types its own ranks | COM | `default_permissions=dict(EVENT_LOG_RANK_PERMISSIONS),` | `default_permissions={"ensign": "none", "lieutenant": "read", "commander": "read", "senior_officer": "read"},` | T7: 1 |
| M13 an unattached read is an answer | ORA | `return EventLogReadResult.failed("unavailable", "no EventLog read is attached to the Oracle")` | `return EventLogReadResult.answered({"rows": []})` | T4 unattached: 1 |
| M14 the read runs the tiers too | ORA | `return await self._event_log_read(request, caller=caller)` | `return (await self.query("event log"), await self._event_log_read(request, caller=caller))[1]` | T8: 1 |
| M15 the tiers run the read | ORA | `mark_stage("oracle_expand")` | `mark_stage("oracle_expand"); await self.read_event_log({}, caller=None)` | T8: 1 |
| M16 the limit is not honoured | TOO | `limit=limit,` | `limit=200,` | T6: 1 |
| M17 a result may contradict itself | ACC | `raise ValueError("event_log_read_result_invalid")` | `pass` | T12 (6): 6 |
| M18 the query's error is not named | TOO | `the EventLog query did not complete ({type(exc).__name__})` | `the EventLog query did not complete (error)` | T4 query_raises: 1 |
| M19 the query's error text gets out | TOO | `the EventLog query did not complete ({type(exc).__name__})` | `the EventLog query did not complete ({exc})` | T4 query_raises: 1 |
| M20 the tool shows every failure as empty | TOO | `return ToolResult(error=f"event_log_query_{result.code}")` | `return ToolResult(output={"rows": []})` | T10 (5), T13 (3): 8 |
| M21 the audit's error is not named | TOO | `the read was not recorded for audit ({type(exc).__name__})` | `the read was not recorded for audit (error)` | T4 audit_refused, audit_raises: 2 |
| M22 the audit's error text gets out | TOO | `the read was not recorded for audit ({type(exc).__name__})` | `the read was not recorded for audit ({exc})` | T4 audit_refused, audit_raises: 2 |
| M23 a date outside the calendar raises | TOO | `except OverflowError as exc:` | `except KeyError as exc:` | T5 before_the_calendar, after_the_calendar, unknown_key_and_early_date; T10 date; T13 early_date; T15: 6 |
| M24 an invalid request is not audited | TOO | `await self._record_attempt(caller, "invalid", names, window_seconds, aggregate)` | `pass` | T5 (11), T13 early_date, lone_surrogate; T14 invalid; T15: 15 |
| M25 any status is accepted | ACC | `elif self.status in ("refused", "failed"):` | `elif True:` | T12 unknown_status: 1 |
| M26 an answer may carry a code or a reason | ACC | `consistent = self.output is not None and not self.code and not self.reason` | `consistent = self.output is not None` | T12 answer_with_a_code, answer_with_a_reason: 2 |
| M27 a filter that is no text goes to the store | TOO | `value.encode("utf-8")` | `pass` | T5 category, event, correlation_id, agent_id `_not_text`; T13 lone_surrogate; T15: 6 |
| M28 only ASCII filters are taken | TOO | `value.encode("utf-8")` | `value.encode("ascii")` | T16: 1 |
| M29 a key's name is stored as it came | TOO | `return name[:64].encode("utf-8", "replace").decode("utf-8")` | `return name[:64]` | T14 (3): 3 |
| M30 the registry's denial stores the name as it came | TOO | `parameter_names=tuple(sorted(_storable_name(name) for name in parameter_names[:10])),` | `parameter_names=tuple(sorted(parameter_names[:10])),` | T14 registry: 1 |
| M31 the refusal does not name the filter | TOO | `raise _InvalidRequest(name) from exc` | `raise _InvalidRequest("filter") from exc` | T5 (the four of M27), T13 lone_surrogate: 5 |
| M32 an audit error of a refusal gets out | TOO | `except Exception:` | `except OSError:` | T17 audit_raises: 1 |
| N1 no-op control | ORA | `logger = logging.getLogger(__name__)` | the same with `  # control` after it | 0 |
| N2 no-op control | TOO | `logger = logging.getLogger(__name__)` | the same with `  # control` after it | 0 |

**Why some cells hold what they hold.** M1: `nobody` still fails on the rank check, but with the wrong reason, and so does T7's Engineering officer, because T7's rank table holds ensigns only. M6: the audit on a log that has not started is refused, so the read still fails, but with the wrong code. M8: T7 and T10 stay green, because the same governed read answers either way; only the count of Oracle requests can tell, in T1, T11 and T13. M10: T13's two calls are then both `unavailable`, which is a fault, but not the one either node names. M22: for `audit_refused` the text is the read's own ("governance audit did not commit"), so that node fails for want of the type name. M23: `unknown_key_and_early_date` is refused for its key, and raises from the audit details; it is the node that tells D11's first option from its second. M1 and M4: T14's denied caller is then refused for the key, so the audit says `invalid` and not `denied`; T17's Medical caller gets a query, whose audit is refused. M10: T14 finds no read attached. M24: T14's audit read is then answered without a row. M29: T15 stays green, because its window does not cover the audit rows; T14 is the node that reads them. M32: `except Exception:` stands once in the file after Q-6 and Q-7; the other two handlers bind the error.

**Campaign of record:** one run of the whole table on C1, with the C1 tree id and the sha256 of the four product files and the test file. If one product file differs later, rerun that file's rows; if the test file or `event_log_access.py` differs, all.

## 7. Focused commands, gate

One process at a time on a quiet host. **Run every group before the gate.** If one group passes 10 minutes, split it by file.

- **F0 (the unchanged product plus Q-13's file):** the command of section 6. 50 failed, 1 passed.
- **F1-A, the EventLog, its tool and what reads the tool's answers (44 files):** `PY -m pytest tests/test_ad1400_sa_the_oracle_reads_the_eventlog.py tests/test_ad1129_eventlog_query_tool.py tests/test_event_log.py tests/test_ad664_eventlog_diagnostic.py tests/test_bf925_event_log_window.py tests/test_ad1179_parameter_vocabulary_guards.py tests/test_ad1179_schema_vocabulary_guards.py tests/test_ad1179_tool_schema_golden.py tests/test_ad1179_vocabulary_constants.py tests/test_ad1147_parallel_tools.py tests/test_ad1177_crew_agency.py tests/test_ad1187_agent_work_pull.py tests/test_ad1195_durable_event_seam.py tests/test_ad1195_durable_producers.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad1224_durable_tool_start.py tests/test_ad1240_tool_result_delivery.py tests/test_ad1347_s1_agent_work.py tests/test_ad1347_s2_chain_tags.py tests/test_ad1347_s3_execution.py tests/test_ad1356_replay_approval_tiers.py tests/test_ad1356_s1_input_errors.py tests/test_ad1356_s1_unknown_tools.py tests/test_ad1356_s2_tool_effect_table.py tests/test_ad1356_s4_who_decides.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1427_s2b2_hold_and_list_actions.py tests/test_ad1427_s4_support_reader.py tests/test_bf1010_fault_resolution.py tests/test_bf1058_fault_resolution_durable.py tests/test_bf1056_thread_creation_responder_cap.py tests/test_bf1057_registry_aware_mentions.py tests/test_bf1072_ward_room_cap_mentions_mode.py tests/test_bf1074_fanout_log_level_announce_name_queue_order.py tests/test_bf934_s3_intended_actions_ledger.py tests/test_bf946_read_only_delivery_failures.py tests/test_bf947_confinement_answer.py tests/test_bf948_list_files_read_policy.py tests/test_bf976_withdrawal_ledger.py tests/test_bf1017_alert_persistence.py tests/test_bf1076_readers_take_the_ontology_department.py tests/test_ad1194_unified_capability_triage.py tests/test_ad456d_audit_log_persistence.py tests/test_ad1428_s3b_retraction_measure.py -q -n 0`
- **F1-B, the Oracle (51 files):** `PY -m pytest tests/test_ad462f_memory_refs.py tests/test_ad524_ships_archive.py tests/test_ad590_composite_score_floor.py tests/test_ad600_transactive_memory.py tests/test_ad607_memory_security.py tests/test_ad619_counselor_awareness.py tests/test_ad620_clearance_model.py tests/test_ad641a_observability_bridge.py tests/test_ad641c_thread_priority.py tests/test_ad686_oracle_semantic_tier.py tests/test_ad686b_oracle_write_semantic.py tests/test_ad686c_semantic_stats.py tests/test_ad688_oracle_graph_integration.py tests/test_ad692_classification_enforcement.py tests/test_ad695_ship_health_oracle.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_ad725_dm_targeted_lookup.py tests/test_ad988_retrieval_reason.py tests/test_ad1119_referent_gate.py tests/test_ad1120_ground_before_collaborate.py tests/test_ad1138_records_semantic_index.py tests/test_ad1139_oracle_query_tool.py tests/test_ad1140_publish_finding.py tests/test_ad1141_crew_loop_sigma.py tests/test_ad1293_turn_record_reaches_episode.py tests/test_ad1294_read_provenance_rendering.py tests/test_ad1302_s1_claim_currency.py tests/test_ad1341_s1_archive_store.py tests/test_ad1341_s1_promotion.py tests/test_ad1341_s1_reset_and_erase.py tests/test_ad1341_s2_inherited_label.py tests/test_ad1341_s3_review_cli.py tests/test_ad1341_s4_lessons.py tests/test_ad1341_s5_after_action_format.py tests/test_ad1341_s5_continuous_promotion.py tests/test_ad1341_s6_nature_description.py tests/test_ad1341_s6_records_snapshot.py tests/test_ad1357_context_manifest.py tests/test_ad1358_s1_head_to_head.py tests/test_ad1378_s2_lesson_service.py tests/test_ad1390_call_turn_stages.py tests/test_bf675_oracle_tier5_sovereignty.py tests/test_bf679_oracle_records_reader_identity.py tests/test_bf684_records_index_coverage.py tests/test_bf949_notebook_reader_identity.py tests/test_bf950_oracle_result_age.py tests/test_bf952_records_keyword_search.py tests/test_bf1015_s1_read_record.py tests/test_bf1015_s2_cut_notices.py tests/test_bf906_crew_enrollment_boot.py tests/test_memory_architecture.py -q -n 0`
- **F1-C, the structure guards, the censuses that walk `src/`, and the registry (37 files):** `PY -m pytest tests/test_ad1270b_architecture_fitness.py tests/test_ad1270b_seam_contracts.py tests/test_ad1324_srp_layout.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1337_render_seam.py tests/test_ad1346_admission_service.py tests/test_ad1346_admission_service_boot.py tests/test_ad1346_admission_ticket_issue.py tests/test_ad1346_admission_ticket_sinks.py tests/test_ad1346_admission_tickets.py tests/test_ad1346_admission_sink_wiring.py tests/test_ad1346_admission_store_writes.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_store_family_census.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1346_admission_effect_census.py tests/test_ad1346_admission_egress_census.py tests/test_ad1256_store_registry.py tests/test_ad423a_tool_foundation.py tests/test_ad423b_tool_permissions.py tests/test_ad423c_tool_context.py tests/test_ad616_router_hot_path.py tests/test_ad628i_drill_query_tool.py tests/test_ad856_agentic_dispatch.py tests/test_ad859a_agentic_executor.py tests/test_ad1152_agentic_correlation.py tests/test_ad1189_deferred_tool_schemas.py tests/test_ad1213_delegated_approvals.py tests/test_ad1316_governed_effect_broker.py tests/test_ad1316_real_effect_routes.py tests/test_ad1426_s4_corroboration_tool.py tests/test_bf925_guard_names.py tests/test_bf1016_one_decision_per_think.py tests/test_bf1016_s2_compose_reads_the_decision.py tests/test_phantom_api_precheck_kwargs.py tests/test_phantom_api_precheck_method_calls.py -q -n 0`
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**The census behind F1 (from the test side, Grep over `tests/`, 2026-12-25).** v1 ran it on `3f860171c`. For v2 the two wide patterns ran again on `3f7f8ecb5`, joined in one: the same 92 test files, two JSON files and `sigma_rig.py`. Only four test files differ between the two trees; two are new, `test_ad1340_s1b_erasure_reaches_the_knowledge_store.py` and `test_bf1018_s3_seed_leaves_archived_episodes.py`, and neither matches a pattern. So the groups and their files are v1's. v3 stands on the same tree and touches the same files, so that count stands; for its three new blocks the rows marked v3 were run on `3f7f8ecb5`. They bring no new group and no new file.

| Pattern | What it found |
|---|---|
| `event_log_query`, `EventLogQuery`, `query_governed`, `_ALLOWED_DEPARTMENTS` | 35 test files and one golden JSON. All 35 are in F1 |
| `event_log_query`, `EventLogQuery`, `oracle_service`, `OracleService`, `query_structured`, `count_structured` | 92 test files, two JSON files and `tests/ablation/sigma_rig.py` (not a test). All 92 are in F1 |
| `event_log_query_tool`, `EventLogQueryTool`, `_register_event_log_query_tool` | constructor calls with `reader=` and `audit_sink=` only, registration calls with four keywords: both forms keep working |
| `event_log_query_(denied, failed, unavailable, invalid)` | compared with `==` in `test_ad1129`, `test_ad1179_parameter_vocabulary_guards`, `test_ad1356_s1_input_errors`: the reason for D10 |
| `oracle_service.py`, `event_log_query_tool.py`, `event_log.py`, `startup/communication.py` as text | `test_ad590` (no `composite_score_floor` in the Oracle file: none added), `test_ad616`, `test_bf949`, the AD-1346 store tables; all in F1 |
| `_ORACLE_CALL` (`test_ad1302_s1_claim_currency.py:101`) | counts `oracle*.query(`, `.query_formatted(`, `.query_refs(` by file; `oracle.read_event_log` is not one of them, so its table does not change |
| `init_communication(` | three tests, each with `event_log_reader=None`: the registration step returns before it touches the Oracle |
| `_reader`, `_best_effort_audit`, `_authorization_context`, the three WARNING texts | no test reads them from the tool |
| v2: `_parse_rfc3339`, `_InvalidRequest`, `_raw_audit_details` | `test_ad1179_vocabulary_constants.py:126-131` only, which reads the source of `_parse_query` and `_raw_audit_details` for their vocabularies; Q-14 touches neither |
| v2: `OverflowError`, `0001-01-01`, `9999-12-31`, `out of range` | no test of this tool: no existing test holds the old behaviour. The tool's wrong dates are pinned at `test_ad1129_eventlog_query_tool.py:1000-1014` and keep their codes |
| v2: `is_caller_input_error` | 11 test files name it. `tools/protocol.py` does not change; the two about this tool's own mark, `test_ad1356_s1_input_errors.py` and `test_bf1058_fault_resolution_durable.py`, are in F1-A |
| v3: `_parameter_names`, `audit_denied_invocation` | no test names either. The registry's denial is exercised by `test_ad1129_eventlog_query_tool.py:1320-1370`, which pins the names `["category"]`: plain names are stored as before |
| v3: `_bounded_redacted_text`, `bounded_json_payload`, `_detach_json_value` | `test_ad1129`, `test_ad1195_durable_event_seam`, `test_ad1427_s2b1`, `test_ad1427_s4`: the readers that D14's second option would touch. The store does not change |
| v3: `getsource` of `_parse_query` | `test_ad1179_vocabulary_constants.py:131-138` wants `_AGGREGATIONS` in it and no typed aggregate tuple; Q-15 changes neither. In F1-A |
| the architecture baseline | `OracleService` already carries both size triggers; `EventLogQueryTool` is not listed and gets shorter; no row changes |

**Gate (main session):** one full canonical broad gate over all three commits, `PY scripts/run_test_gate.py --label ad-1400-sa --receipt logs/gates/ad-1400-sa.receipt.json`, at the count **Gate workers** sets. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`).

## 8. Review brief (GPT Diff Reviewer)

"Item #1982 (AD-1400), slice A: three commits (contract, change, trackers). The Oracle gets one structured EventLog read, `OracleService.read_event_log(request, *, caller)`, and the crew's `event_log_query` tool now hands its requests to it. The governed read itself (access, request, query, bound, audit) is the body of the tool's old `invoke`, moved into `GovernedEventLogRead`; the access rule moved into `tools/event_log_access.py`. Access is the same as before. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) A department, rank or permission without access gets `refused` with a reason that names which of the three it was, no rows, and no query is run; the audit of the refusal is attempted and holds no filter value. (b) A failed read is never shown as zero rows: a query that raises, a log that has not started, a successful query whose audit is not recorded (its rows are withheld) and an Oracle with no read attached each give `failed` with a reason and no output. The audit guarantee is for a SUCCESSFUL read only: it is answered only when its audit row is recorded. The audit of a refusal, an invalid request or a failed query is attempted, best effort: when it is not recorded a warning is logged and the result keeps its status and code; an unavailable log gets no attempt. Where an error was raised, in the query or in the audit, the reason holds its type name and never its text; an audit sink that answers False is named `RuntimeError`. (c) Zero matching rows is `answered` with a count of 0. (d) The new method runs no tier, and no tier, `query_formatted`, `query_refs` or `query_with_provenance` runs it; `query()` is unchanged. (e) The access rule has one source: the registration in `startup/communication.py` and the check in the read both take it from `tools/event_log_access.py`, and no other product file types the departments for the EventLog. (f) The scope equals the base's scope: three departments, read from lieutenant up, the Captain's grants and restrictions honoured, the same four rank names. (g) The caller's identity in the read is the one the tool registry wrote into the context, not anything in the request. (h) The tool's definition, its output envelope, its four error forms, its audit rows and its cancellation behaviour are the same as on the base, with the intended differences of (l), (n) and (o). (i) With no Oracle at startup the tool reads as before; with the tool's flag off nothing is attached. (j) At most `limit` rows (200 at most) and 65,536 bytes come back, and `truncated` says when rows were left out. (k) The tracker entries and the PR paragraph claim no more than the diff does and carry the commit date. (l) Every request, whatever JSON it was decoded from, ends in a result and never in an exception, and no request by itself makes the read fail: the parser is the one validation step, and what leaves it is of a kind the store accepts (contract section 2, D15). A date whose UTC form is before year 1 or after year 9999 is `refused` with `invalid:start_time` or `invalid:end_time`, its audit attempted, with no query, also when the request is refused for another cause; the tool answers `event_log_query_invalid:...`, which fault filing takes as the caller's error and does not count. A date at the edge that does have a UTC form is an ordinary window. (m) `EventLogReadResult` can hold three states only: `answered` with an output and neither code nor reason, `refused` and `failed` with both and no output; any other status or mix raises `ValueError`. (n) A filter text that UTF-8 cannot encode (a lone surrogate, in any of the four filters) is `refused` with `invalid:<filter>` and no query; the tool answers `event_log_query_invalid:<filter>`, and neither fault detector counts it, however often it repeats. Every text that UTF-8 can encode, in any script and within the cap of characters, is still a filter and finds its rows. (o) The key names of a refused request, whether the parser, the read's access check or the registry refused it, are recorded so that later reads of the audit rows are answered: a character UTF-8 cannot encode is stored as `?`, any other name as on the base. This is review round 3. Round 2 found (n) and the wording of (b) wanting; (o) was found while repairing (n); round 1's findings on (b), (k), (l) and (m) were settled in round 2. The table at the head of the contract says what changed. Intended effects: in this slice no crew member sees the Oracle's access reason, because the offer and the registry refuse first (contract section 4); the tool's error still carries the code and not the reason. Consumers: `EventLogQueryTool`, `ToolRegistry.check_and_invoke`, the agentic loop, fault filing, later slices B to F. Out of scope: field choice, a stored or shared result, single flight, caching, Ward Room and proactive reach, posting, the content firewall, budgets, wider access, the standing-orders line, and rows that other writers stored with a lone surrogate in their data (a defect of the store on the base, contract section 11). Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 9. Implementation

### Q-1: `src/probos/tools/event_log_access.py` (new file)

```python
"""AD-1400 slice A (#1982): who may read the EventLog, and what a governed read of it answers.

The access rule has this one source. ``startup/communication.py`` registers ``event_log_query`` from it, and
``GovernedEventLogRead`` checks it again for every caller of ``OracleService.read_event_log``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from probos.tools.protocol import ToolPermission, permission_includes

#: The departments that read the EventLog. Widening this is the Captain's decision (#1982).
EVENT_LOG_DEPARTMENTS: tuple[str, ...] = ("engineering", "science", "security")

#: The permission each rank holds by default; a Captain's grant or restriction changes it for one agent.
EVENT_LOG_RANK_PERMISSIONS: Mapping[str, str] = {
    "ensign": "none",
    "lieutenant": "read",
    "commander": "read",
    "senior_officer": "read",
}

EventLogReadStatus = Literal["answered", "refused", "failed"]


@dataclass(frozen=True)
class EventLogCaller:
    """Who asks, as the tool registry established it; ``held`` is the permission it found on ``event_log_query``."""

    actor_id: str
    department: str
    rank: str
    held: ToolPermission | None


@dataclass(frozen=True)
class EventLogReadResult:
    """How one read ended: ``answered`` with an output, or ``refused`` or ``failed`` with a code and a reason.

    A refusal or a failure never carries an output, so neither can be taken for a window with no rows.
    """

    status: EventLogReadStatus
    code: str = ""
    reason: str = ""
    output: dict[str, object] | None = None

    def __post_init__(self) -> None:
        if self.status == "answered":
            consistent = self.output is not None and not self.code and not self.reason
        elif self.status in ("refused", "failed"):
            consistent = self.output is None and bool(self.code) and bool(self.reason)
        else:
            consistent = False
        if not consistent:
            raise ValueError("event_log_read_result_invalid")

    @classmethod
    def answered(cls, output: dict[str, object]) -> "EventLogReadResult":
        return cls(status="answered", output=output)

    @classmethod
    def refused(cls, code: str, reason: str) -> "EventLogReadResult":
        return cls(status="refused", code=code, reason=reason)

    @classmethod
    def failed(cls, code: str, reason: str) -> "EventLogReadResult":
        return cls(status="failed", code=code, reason=reason)


class EventLogRead(Protocol):
    """One governed read: ``GovernedEventLogRead.read``, or ``OracleService.read_event_log`` in front of it."""

    async def __call__(self, request: object, *, caller: EventLogCaller) -> EventLogReadResult: ...


def event_log_refusal(department: str, rank: str, held: ToolPermission | None) -> str | None:
    """Why this caller may not read the EventLog, or ``None`` when it may. The word before the colon says which rule."""
    if department not in EVENT_LOG_DEPARTMENTS:
        return f"department: the EventLog is read by {', '.join(EVENT_LOG_DEPARTMENTS)} only"
    if rank not in EVENT_LOG_RANK_PERMISSIONS:
        return f"rank: the EventLog read knows these ranks only: {', '.join(EVENT_LOG_RANK_PERMISSIONS)}"
    if held is None or not permission_includes(held, ToolPermission.READ):
        readers = ", ".join(
            name for name, level in EVENT_LOG_RANK_PERMISSIONS.items() if level == ToolPermission.READ.value
        )
        return f"permission: read is held by default by {readers}; the Captain can grant it or switch it off"
    return None
```

### Q-2: `src/probos/tools/event_log_query_tool.py` (base `:13-27`, the imports)

SEARCH:
```python
    EventLogAggregateKind,
    EventLogJsonValue,
    EventLogQueryAudit,
    EventLogQueryAuditSink,
    EventLogQueryBatch,
    EventLogQueryRow,
    EventLogQuerySpec,
    EventLogReaderProtocol,
)
from probos.tools.protocol import (
    ToolPermission,
    ToolResult,
    ToolType,
    permission_includes,
)
```
REPLACE:
```python
    EventLogAggregateKind,
    EventLogAuditOutcome,
    EventLogJsonValue,
    EventLogQueryAudit,
    EventLogQueryAuditSink,
    EventLogQueryBatch,
    EventLogQueryRow,
    EventLogQuerySpec,
    EventLogReaderProtocol,
)
from probos.tools.event_log_access import (  # AD-1400 slice A: the access rule and the read's result
    EventLogCaller,
    EventLogRead,
    EventLogReadResult,
    event_log_refusal,
)
from probos.tools.protocol import ToolPermission, ToolResult, ToolType
```

### Q-3: `src/probos/tools/event_log_query_tool.py` (base `:31-35`, the second copy of the rule goes)

SEARCH:
```python
_ALLOWED_DEPARTMENTS = frozenset({"engineering", "science", "security"})
_ALLOWED_RANKS = frozenset(
    {"ensign", "lieutenant", "commander", "senior_officer"}
)
_ALLOWED_KEYS = frozenset(
```
REPLACE:
```python
_ALLOWED_KEYS = frozenset(
```

### Q-4: `src/probos/tools/event_log_query_tool.py` (base `:342-352`, the governed read and the constructor)

SEARCH:
```python
class EventLogQueryTool:
    """Read-only governed EventLog query surface for authorized agents."""

    def __init__(
        self,
        *,
        reader: EventLogReaderProtocol,
        audit_sink: EventLogQueryAuditSink,
    ) -> None:
        self._reader = reader
        self._audit_sink = audit_sink
```
REPLACE:
```python
class GovernedEventLogRead:
    """AD-1400 slice A: the governed EventLog read: access, request, query, bound and audit, in that order.

    ``OracleService.read_event_log`` runs it for its callers; ``EventLogQueryTool`` is the first of them. A refusal
    and a failure carry a reason and no rows, so neither can be taken for a window with no rows.
    """

    def __init__(self, *, reader: EventLogReaderProtocol, audit_sink: EventLogQueryAuditSink) -> None:
        self._reader = reader
        self._audit_sink = audit_sink

    async def read(self, request: object, *, caller: EventLogCaller) -> EventLogReadResult:
        """One bounded, redacted read for ``caller``. Rows are returned only when the read's audit is recorded.

        For a refusal or a failed query the audit is attempted, and the result stands without it; a log that is
        unavailable gets no attempt.
        """
        refusal = event_log_refusal(caller.department, caller.rank, caller.held)
        if refusal is not None:
            await self._record_attempt(caller, "denied", _parameter_names(request, 10))
            return EventLogReadResult.refused("denied", refusal)

        try:
            parsed = _parse_query(request)
        except _InvalidRequest as exc:
            names, window_seconds, aggregate = _raw_audit_details(request)
            await self._record_attempt(caller, "invalid", names, window_seconds, aggregate)
            return EventLogReadResult.refused(f"invalid:{exc.code}", f"request: {exc.code} is not valid")

        try:
            batch = await self._reader.query_governed(parsed.spec)
            if not batch.available:
                return EventLogReadResult.failed("unavailable", "the EventLog has not started")
            output = _build_output(parsed, batch)
        except Exception as exc:
            logger.warning(
                "Governed EventLog query failed before return; suppressing all "
                "rows and returning the stable failure code"
            )
            await self._record_attempt(
                caller, "failed", parsed.parameter_names, parsed.window_seconds, parsed.spec.aggregate,
            )
            return EventLogReadResult.failed("failed", f"the EventLog query did not complete ({type(exc).__name__})")

        audit = EventLogQueryAudit(
            actor_id=caller.actor_id,
            department=caller.department,
            rank=caller.rank,
            outcome="success",
            parameter_names=parsed.parameter_names,
            window_seconds=parsed.window_seconds,
            aggregate=parsed.spec.aggregate,
            matched_count=batch.matched_count,
            returned_count=int(output["returned_count"]),
            truncated=bool(output["truncated"]),
        )
        try:
            if await self._audit_sink.audit_governed_query(audit) is not True:
                raise RuntimeError("governance audit did not commit")
        except Exception as exc:
            logger.warning(
                "Governed EventLog success audit failed; suppressing all rows "
                "and returning the stable failure code"
            )
            return EventLogReadResult.failed(
                "failed",
                f"the read was not recorded for audit ({type(exc).__name__}), so its rows are withheld",
            )
        return EventLogReadResult.answered(output)

    async def _record_attempt(
        self,
        caller: EventLogCaller,
        outcome: EventLogAuditOutcome,
        parameter_names: tuple[str, ...],
        window_seconds: int | None = None,
        aggregate: EventLogAggregateKind = "none",
    ) -> None:
        """Audit an attempt that returns no rows. A failure to record it is logged and does not change the result."""
        audit = EventLogQueryAudit(
            actor_id=caller.actor_id,
            department=caller.department,
            rank=caller.rank,
            outcome=outcome,
            parameter_names=parameter_names,
            window_seconds=window_seconds,
            aggregate=aggregate,
            matched_count=0,
            returned_count=0,
            truncated=False,
        )
        try:
            if await self._audit_sink.audit_governed_query(audit) is not True:
                logger.warning(
                    "Governed EventLog attempt audit was unavailable; preserving "
                    "the stable denied, invalid, or failed result"
                )
        except Exception:
            logger.warning(
                "Governed EventLog attempt audit failed; preserving the "
                "stable denied, invalid, or failed result"
            )


class EventLogQueryTool:
    """Read-only governed EventLog query surface for authorized agents.

    AD-1400 slice A: each call is a read of the Oracle. A vessel that started without its Oracle (startup goes on
    without one) runs the same governed read directly.
    """

    def __init__(
        self,
        *,
        reader: EventLogReaderProtocol,
        audit_sink: EventLogQueryAuditSink,
        oracle: Any = None,
    ) -> None:
        self._audit_sink = audit_sink
        self._read: EventLogRead = (
            GovernedEventLogRead(reader=reader, audit_sink=audit_sink).read
            if oracle is None
            else oracle.read_event_log
        )
```

### Q-5: `src/probos/tools/event_log_query_tool.py` (base `:9`, the `Any` of Q-4)

SEARCH:
```python
from datetime import datetime, timezone

from probos.protocols import (
```
REPLACE:
```python
from datetime import datetime, timezone
from typing import Any

from probos.protocols import (
```

### Q-6: `src/probos/tools/event_log_query_tool.py` (base `:522-615`, the body of `invoke`)

SEARCH:
```python
        actor_id, department, rank, held = self._authorization_context(context)
        if (
            department not in _ALLOWED_DEPARTMENTS
            or rank not in _ALLOWED_RANKS
            or held is None
            or not permission_includes(held, ToolPermission.READ)
        ):
            await self._best_effort_audit(
                EventLogQueryAudit(
                    actor_id=actor_id,
                    department=department,
                    rank=rank,
                    outcome="denied",
                    parameter_names=_parameter_names(params, 10),
                    window_seconds=None,
                    aggregate="none",
                    matched_count=0,
                    returned_count=0,
                    truncated=False,
                ),
                log_failure=True,
            )
            return ToolResult(error="event_log_query_denied")

        try:
            parsed = _parse_query(params)
        except _InvalidRequest as exc:
            names, window_seconds, aggregate = _raw_audit_details(params)
            await self._best_effort_audit(
                EventLogQueryAudit(
                    actor_id=actor_id,
                    department=department,
                    rank=rank,
                    outcome="invalid",
                    parameter_names=names,
                    window_seconds=window_seconds,
                    aggregate=aggregate,
                    matched_count=0,
                    returned_count=0,
                    truncated=False,
                ),
                log_failure=True,
            )
            return ToolResult(error=f"event_log_query_invalid:{exc.code}")

        try:
            batch = await self._reader.query_governed(parsed.spec)
            if not batch.available:
                return ToolResult(error="event_log_query_unavailable")
            output = _build_output(parsed, batch)
        except Exception:
            logger.warning(
                "Governed EventLog query failed before return; suppressing all "
                "rows and returning the stable failure code"
            )
            await self._best_effort_audit(
                EventLogQueryAudit(
                    actor_id=actor_id,
                    department=department,
                    rank=rank,
                    outcome="failed",
                    parameter_names=parsed.parameter_names,
                    window_seconds=parsed.window_seconds,
                    aggregate=parsed.spec.aggregate,
                    matched_count=0,
                    returned_count=0,
                    truncated=False,
                ),
                log_failure=True,
            )
            return ToolResult(error="event_log_query_failed")

        audit = EventLogQueryAudit(
            actor_id=actor_id,
            department=department,
            rank=rank,
            outcome="success",
            parameter_names=parsed.parameter_names,
            window_seconds=parsed.window_seconds,
            aggregate=parsed.spec.aggregate,
            matched_count=batch.matched_count,
            returned_count=int(output["returned_count"]),
            truncated=bool(output["truncated"]),
        )
        try:
            if await self._audit_sink.audit_governed_query(audit) is not True:
                raise RuntimeError("governance audit did not commit")
        except Exception:
            logger.warning(
                "Governed EventLog success audit failed; suppressing all rows "
                "and returning the stable failure code"
            )
            return ToolResult(error="event_log_query_failed")
        return ToolResult(output=output)
```
REPLACE:
```python
        actor_id, department, rank, held = self._authorization_context(context)
        result = await self._read(
            params, caller=EventLogCaller(actor_id=actor_id, department=department, rank=rank, held=held),
        )
        if result.output is not None:
            return ToolResult(output=result.output)
        # The code is one of denied, invalid:<what>, unavailable or failed: the error texts AD-1129 gave this tool.
        return ToolResult(error=f"event_log_query_{result.code}")
```

### Q-7: `src/probos/tools/event_log_query_tool.py` (base `:664-684`, the attempt audit moved to Q-4)

SEARCH:
```python
        return actor, department_value, rank_value, held

    async def _best_effort_audit(
        self,
        audit: EventLogQueryAudit,
        *,
        log_failure: bool,
    ) -> None:
        try:
            committed = await self._audit_sink.audit_governed_query(audit)
            if committed is not True and log_failure:
                logger.warning(
                    "Governed EventLog attempt audit was unavailable; preserving "
                    "the stable denied, invalid, or failed result"
                )
        except Exception:
            if log_failure:
                logger.warning(
                    "Governed EventLog attempt audit failed; preserving the "
                    "stable denied, invalid, or failed result"
                )
```
REPLACE:
```python
        return actor, department_value, rank_value, held
```

### Q-8: `src/probos/cognitive/oracle_service.py` (base `:29`, the import)

SEARCH:
```python
from probos.types import (  # AD-462f (types.py has no reverse dep on oracle_service)
```
REPLACE:
```python
from probos.tools.event_log_access import EventLogCaller, EventLogRead, EventLogReadResult  # AD-1400 slice A
from probos.types import (  # AD-462f (types.py has no reverse dep on oracle_service)
```

### Q-9: `src/probos/cognitive/oracle_service.py` (base `:489`, the reference)

SEARCH:
```python
        self._current_timeline = ""
```
REPLACE:
```python
        self._current_timeline = ""
        self._event_log_read: EventLogRead | None = None  # AD-1400 slice A: not a tier; see read_event_log
```

### Q-10: `src/probos/cognitive/oracle_service.py` (base `:624`, the two methods go above this one)

SEARCH:
```python
    def attach_health_provider(self, health_provider: Any) -> None:
```
REPLACE:
```python
    def attach_event_log_read(self, read: EventLogRead) -> None:
        """AD-1400 slice A: Late-bind the governed EventLog read. Last write wins, as for the other stores.

        The communication phase attaches it, where the ``event_log_query`` tool is registered and under its flag.
        """
        self._event_log_read = read

    async def read_event_log(self, request: object, *, caller: EventLogCaller) -> EventLogReadResult:
        """AD-1400 slice A (#1982): one structured, bounded EventLog read for ``caller``.

        ``request`` is a mapping: a window (``start_time``, ``end_time``), at least one filter (``category``,
        ``event``, ``correlation_id``, ``agent_id``) and optionally ``limit``, ``order`` and ``aggregate``. There is
        no free text, so this is not a tier: ``query()`` never runs it and it runs no tier. The result says whether
        the read was answered, refused (with the reason) or failed (with the reason); only an answer has rows.
        """
        if self._event_log_read is None:
            return EventLogReadResult.failed("unavailable", "no EventLog read is attached to the Oracle")
        return await self._event_log_read(request, caller=caller)

    def attach_health_provider(self, health_provider: Any) -> None:
```

### Q-11: `src/probos/startup/communication.py` (base `:51-81`, the registration step)

SEARCH:
```python
    event_log_audit_sink: "EventLogQueryAuditSink | None",
) -> None:
    if (
        not enabled
        or event_log_reader is None
        or event_log_audit_sink is None
        or tool_registry.get("event_log_query") is not None
    ):
        return
    from probos.tools.event_log_query_tool import EventLogQueryTool

    tool_registry.register(
        EventLogQueryTool(
            reader=event_log_reader,
            audit_sink=event_log_audit_sink,
        ),
        provider="event_log",
        tags=[
            "event_log_query",
            "event_log",
            "diagnostics",
            "read_only",
        ],
        allowed_departments=("engineering", "science", "security"),
        default_permissions={
            "ensign": "none",
            "lieutenant": "read",
            "commander": "read",
            "senior_officer": "read",
        },
    )
```
REPLACE:
```python
    event_log_audit_sink: "EventLogQueryAuditSink | None",
    oracle: Any = None,
) -> None:
    """AD-1129; AD-1400 slice A: the tool reads through ``oracle``, which is given the governed read here."""
    if (
        not enabled
        or event_log_reader is None
        or event_log_audit_sink is None
        or tool_registry.get("event_log_query") is not None
    ):
        return
    from probos.tools.event_log_access import EVENT_LOG_DEPARTMENTS, EVENT_LOG_RANK_PERMISSIONS
    from probos.tools.event_log_query_tool import EventLogQueryTool, GovernedEventLogRead

    if oracle is not None:
        oracle.attach_event_log_read(
            GovernedEventLogRead(reader=event_log_reader, audit_sink=event_log_audit_sink).read
        )
    tool_registry.register(
        EventLogQueryTool(
            reader=event_log_reader,
            audit_sink=event_log_audit_sink,
            oracle=oracle,
        ),
        provider="event_log",
        tags=[
            "event_log_query",
            "event_log",
            "diagnostics",
            "read_only",
        ],
        allowed_departments=EVENT_LOG_DEPARTMENTS,
        default_permissions=dict(EVENT_LOG_RANK_PERMISSIONS),
    )
```

### Q-12: `src/probos/startup/communication.py` (base `:889-891`, the call of the registration step)

SEARCH:
```python
        event_log_audit_sink=event_log_audit_sink,
    )
    _register_oracle_query_tool(
```
REPLACE:
```python
        event_log_audit_sink=event_log_audit_sink,
        oracle=oracle,  # AD-1400 slice A
    )
    _register_oracle_query_tool(
```

### Q-13: `tests/test_ad1400_sa_the_oracle_reads_the_eventlog.py` (new file)

```python
"""AD-1400 slice A (#1982): a crew member's EventLog query is a structured read of the Oracle, and says how it ended.

Real services throughout: ``EventLog`` on a temporary database, ``OracleService``, ``ToolRegistry``, the registration
step of startup, the agentic executor (T1, T13) and ``init_communication`` (T11). Every window holds one seeded
``system`` / ``stopping`` row, so a count of zero is never read without a control that shows a row. The new names are
imported inside the helpers, so that on the base each node fails by itself.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.engineering_officer import EngineeringAgent
from probos.cognitive.oracle_service import OracleService
from probos.config import SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.protocols import EventLogQueryAudit, EventLogQueryBatch, EventLogQuerySpec
from probos.startup.communication import _register_event_log_query_tool, init_communication
from probos.substrate.event_log import EventLog
from probos.substrate.registry import AgentRegistry
from probos.tools.event_log_query_tool import EventLogQueryTool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission
from probos.tools.registry import ToolPermissionDenied, ToolRegistry
from tests.test_ad1129_eventlog_query_tool import (
    _START,
    _agentic_runtime,
    _AggregateScriptedLLM,
    _EngineeringOntology,
    _params,
    _seed_records,
)

_STOPPING: dict[str, object] = {
    "timestamp": _START + timedelta(hours=1), "category": "system", "event": "stopping", "detail": "a stop was asked for",
}
#: Well formed, but in UTC the start lies before year 1; the end of the second window lies after year 9999.
_EARLY: dict[str, object] = {"start_time": "0001-01-01T00:00:00+00:01", "end_time": "0001-01-01T00:02:00+00:01"}
_LATE: dict[str, object] = {"start_time": "9999-12-31T23:00:00Z", "end_time": "9999-12-31T23:59:59-00:01"}


def _decoded(escapes: str) -> str:
    """The text that a JSON argument written with these escapes decodes to."""
    return json.loads(f'"{escapes}"')


#: Text that JSON can carry and UTF-8 cannot: a high half, a low half, a pair in the wrong order, a cut pair.
_LONE: dict[str, str] = {
    "category": _decoded(r"\ud800"), "event": _decoded(r"stopping\udfff"),
    "correlation_id": _decoded(r"\udd00\ud83d"), "agent_id": _decoded(r"forge-1\ud83d"),
}
#: What an argument can decode to beyond what the schema asks for.
_ODD_VALUES: list[Any] = json.loads(
    r"""[null, true, 0, -1, 201, 1180591620717411303424, 0.5, NaN, "", " ", "\u0000", "\ud800", "stopping\udfff",
    "\udd00\ud83d", "\ud83d\udd00", "0001-01-01T00:00:00+00:01", "9999-12-31T23:59:59-00:01",
    "2026-07-13T00:00:00+24:00", "\u0662\u0660\u0662\u0666-07-13T00:00:00Z", [], ["\ud800"], {"\ud800": 1}]"""
)


class _Log(EventLog):
    """The real EventLog; it keeps the governed queries that reached it."""

    def __init__(self, db_path: Path) -> None:
        super().__init__(db_path)
        self.queries: list[EventLogQuerySpec] = []

    async def query_governed(self, spec: EventLogQuerySpec) -> EventLogQueryBatch:
        self.queries.append(spec)
        return await super().query_governed(spec)


class _RaisingLog(_Log):
    async def query_governed(self, spec: EventLogQuerySpec) -> EventLogQueryBatch:
        raise RuntimeError("store-password=must-not-leak")


class _RefusingSink:
    async def audit_governed_query(self, audit: EventLogQueryAudit) -> bool:
        return False


class _RaisingSink:
    async def audit_governed_query(self, audit: EventLogQueryAudit) -> bool:
        raise KeyError("audit-password=must-not-leak")


class _AskingTwice(_AggregateScriptedLLM):
    """The scripted model, making its call twice in one turn: two like failures are what counts as a tool fault."""

    async def complete(self, request: Any, **kwargs: object) -> Any:
        response = await super().complete(request, **kwargs)
        if len(self.requests) == 1:
            [first] = response.content_blocks
            again = dataclasses.replace(first.tool_call, id="event-log-call-again")
            response.content_blocks = [first, dataclasses.replace(first, tool_call=again)]
        return response


class _Oracle(OracleService):
    """The real Oracle; it keeps the requests made to the new read."""

    def __init__(self, **stores: Any) -> None:
        super().__init__(**stores)
        self.requests: list[tuple[Any, Any]] = []

    async def read_event_log(self, request: Any, *, caller: Any) -> Any:
        self.requests.append((request, caller))
        return await super().read_event_log(request, caller=caller)


class _Tripwire:
    """A store that keeps the name of whatever is asked of it, and raises."""

    def __init__(self) -> None:
        self.touched: list[str] = []

    def __getattr__(self, name: str) -> Any:
        self.touched.append(name)
        raise RuntimeError(f"tier store touched: {name}")


@asynccontextmanager
async def _log(tmp_path: Path, kind: type[_Log] = _Log) -> AsyncIterator[_Log]:
    log = kind(tmp_path / "events.db")
    await log.start()
    try:
        await _seed_records(log, [_STOPPING])
        yield log
    finally:
        await log.stop()


def _request(**changes: object) -> dict[str, object]:
    return {**_params(category="system", event="stopping"), **changes}


def _caller(
    department: str = "engineering", rank: str = "lieutenant", held: ToolPermission | None = ToolPermission.READ,
) -> Any:
    from probos.tools.event_log_access import EventLogCaller

    return EventLogCaller(actor_id="forge-1", department=department, rank=rank, held=held)


def _attached(log: EventLog, sink: Any = None, **stores: Any) -> _Oracle:
    from probos.tools.event_log_query_tool import GovernedEventLogRead

    oracle = _Oracle(**stores)
    oracle.attach_event_log_read(GovernedEventLogRead(reader=log, audit_sink=log if sink is None else sink).read)
    return oracle


def _registered(log: EventLog, oracle: _Oracle | None = None, store: ToolPermissionStore | None = None) -> ToolRegistry:
    registry = ToolRegistry()
    if store is not None:
        registry.set_permission_store(store)
    _register_event_log_query_tool(
        tool_registry=registry, enabled=True, event_log_reader=log, event_log_audit_sink=log,
        **({} if oracle is None else {"oracle": oracle}),
    )
    return registry


async def _audits(log: EventLog, limit: int = 20) -> list[dict[str, Any]]:
    rows = await log.query_structured(category="audit", event="event_log_query", limit=limit)
    return [row["data"] for row in rows]


async def _agent_run(log: _Log, oracle: _Oracle, llm: _AggregateScriptedLLM) -> Any:
    """One agentic run of the Engineering agent ``forge-1`` (a lieutenant by its trust), and its outcome."""
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        agents = AgentRegistry()
        runtime = _agentic_runtime(
            tool_registry=_registered(log, oracle, permissions), permission_store=permissions,
            identity_services={
                "registry": agents, "ontology": _EngineeringOntology(), "trust_network": TrustNetwork(),
            },
        )
        forge = EngineeringAgent(agent_id="forge-1", llm_client=llm, runtime=runtime)
        await agents.register(forge)
        return await WorkItemAgenticExecutor(llm_client=llm).run(
            agent_id=forge.id, instructions="Use the log.", task_text="When did the vessel stop?", runtime=runtime,
            max_iterations=3, tier="standard",
        )
    finally:
        await permissions.stop()


# T1
async def test_a_crew_request_reaches_the_log_through_the_oracle(tmp_path: Path) -> None:
    """The path of a 1:1 chat and a work item: offer, registry, tool, Oracle, EventLog, and back to the model."""
    async with _log(tmp_path) as log:
        oracle = _Oracle()
        llm = _AggregateScriptedLLM(_request())
        await _agent_run(log, oracle, llm)

        assert len(oracle.requests) == len(log.queries) == 1
        _, caller = oracle.requests[0]
        assert (caller.actor_id, caller.department, caller.rank, caller.held) == (
            "forge-1", "engineering", "lieutenant", ToolPermission.READ,
        )
        shown = llm.requests[1].prompt
        assert "'matched_count': 1" in shown and "'event': 'stopping'" in shown
        [audit] = await _audits(log)
        assert (audit["outcome"], audit["actor_id"], audit["returned_count"]) == ("success", "forge-1", 1)


# T2
async def test_a_window_without_such_a_row_is_an_answer(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        oracle = _attached(log)
        control = await oracle.read_event_log(_request(), caller=_caller())
        empty = await oracle.read_event_log(_request(event="never_written"), caller=_caller())
        # One minute later than _EARLY the start does have a UTC form: the first moment of year 1.
        first = await oracle.read_event_log(
            _request(**{**_EARLY, "start_time": "0001-01-01T00:01:00+00:01"}), caller=_caller(),
        )
    assert control.status == "answered" and control.output["matched_count"] == 1
    assert [row["event"] for row in control.output["rows"]] == ["stopping"]
    assert empty.status == "answered" and empty.output["matched_count"] == 0
    assert empty.output["rows"] == [] and empty.output["truncated"] is False
    assert first.status == "answered" and first.output["matched_count"] == 0


# T3
@pytest.mark.parametrize(
    ("department", "rank", "held", "word"),
    [
        ("medical", "commander", ToolPermission.READ, "department"),
        ("operations", "lieutenant", ToolPermission.READ, "department"),
        ("bridge", "senior_officer", ToolPermission.FULL, "department"),
        ("", "", None, "department"),
        ("engineering", "captain", ToolPermission.READ, "rank"),
        ("engineering", "ensign", ToolPermission.NONE, "permission"),
        ("science", "lieutenant", None, "permission"),
    ],
    ids=["medical", "operations", "bridge", "nobody", "unknown_rank", "ensign", "no_permission"],
)
async def test_who_may_not_read_is_refused_with_a_reason_and_no_rows(
    tmp_path: Path, department: str, rank: str, held: ToolPermission | None, word: str,
) -> None:
    async with _log(tmp_path) as log:
        oracle = _attached(log)
        refused = await oracle.read_event_log(_request(), caller=_caller(department, rank, held))
        assert (refused.status, refused.code, refused.output) == ("refused", "denied", None)
        assert refused.reason.startswith(f"{word}: ") and not is_capability_gap(refused.reason)
        assert log.queries == []
        [audit] = await _audits(log)
        assert (audit["outcome"], audit["department"], audit["rank"]) == ("denied", department, rank)
        assert "stopping" not in repr(audit)
        control = await oracle.read_event_log(_request(), caller=_caller())
        assert control.status == "answered" and control.output["returned_count"] == 1


# T4
@pytest.mark.parametrize(
    ("how", "code", "named"),
    [
        ("query_raises", "failed", "RuntimeError"), ("audit_refused", "failed", "RuntimeError"),
        ("audit_raises", "failed", "KeyError"),
        ("not_started", "unavailable", ""), ("unattached", "unavailable", ""),
    ],
    ids=["query_raises", "audit_refused", "audit_raises", "not_started", "unattached"],
)
async def test_a_failed_read_is_never_shown_as_zero_rows(tmp_path: Path, how: str, code: str, named: str) -> None:
    async with _log(tmp_path, _RaisingLog if how == "query_raises" else _Log) as log:
        if how == "unattached":
            oracle = _Oracle()
        elif how == "not_started":
            oracle = _attached(_Log(tmp_path / "idle.db"))
        elif how == "audit_refused":
            oracle = _attached(log, _RefusingSink())
        elif how == "audit_raises":
            oracle = _attached(log, _RaisingSink())
        else:
            oracle = _attached(log)
        result = await oracle.read_event_log(_request(), caller=_caller())
    assert (result.status, result.code, result.output) == ("failed", code, None)
    assert result.reason and named in result.reason and "password" not in result.reason


# T5
@pytest.mark.parametrize(
    ("request_body", "code"),
    [
        ({"query": "what stopped the ship?"}, "unknown_parameter"),
        ({key: _params()[key] for key in ("start_time", "end_time")}, "filter_required"),
        (_params(category="system", end_time=_START + timedelta(days=8)), "window"),
        (_params(category="system", limit=201), "limit"),
        ({**_params(category="system"), **_EARLY}, "start_time"),
        ({**_params(category="system"), **_LATE}, "end_time"),
        ({**_params(category="system"), **_EARLY, "query": "what stopped the ship?"}, "unknown_parameter"),
        *(({**_params(category="system"), name: text}, name) for name, text in _LONE.items()),
    ],
    ids=[
        "free_text", "no_filter", "eight_days", "too_many",
        "before_the_calendar", "after_the_calendar", "unknown_key_and_early_date",
        "category_not_text", "event_not_text", "correlation_id_not_text", "agent_id_not_text",
    ],
)
async def test_a_request_that_is_not_structured_is_refused(
    tmp_path: Path, request_body: dict[str, object], code: str,
) -> None:
    async with _log(tmp_path) as log:
        result = await _attached(log).read_event_log(request_body, caller=_caller())
        assert (result.status, result.code, result.output) == ("refused", f"invalid:{code}", None)
        assert code in result.reason
        assert log.queries == []
        [audit] = await _audits(log)
        assert audit["outcome"] == "invalid" and r"\ud" not in repr(audit)


# T6
async def test_a_read_returns_no_more_than_its_limit(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        await _seed_records(log, [{**_STOPPING, "timestamp": _START + timedelta(hours=hour)} for hour in range(2, 6)])
        oracle = _attached(log)
        cut = await oracle.read_event_log(_request(limit=3), caller=_caller())
        whole = await oracle.read_event_log(_request(limit=5), caller=_caller())
    assert (len(cut.output["rows"]), cut.output["returned_count"], cut.output["truncated"]) == (3, 3, True)
    assert (len(whole.output["rows"]), whole.output["returned_count"], whole.output["truncated"]) == (5, 5, False)


# T7
async def test_the_access_rule_has_one_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The rule is changed in its module only; the registration and the Oracle's own check both follow it."""
    from probos.tools import event_log_access

    monkeypatch.setattr(event_log_access, "EVENT_LOG_DEPARTMENTS", ("medical",))
    monkeypatch.setattr(event_log_access, "EVENT_LOG_RANK_PERMISSIONS", {"ensign": "read"})
    async with _log(tmp_path) as log:
        oracle = _Oracle()
        registry = _registered(log, oracle)
        read = await registry.check_and_invoke(
            "chapel-1", "event_log_query", _request(), agent_department="medical", agent_rank="ensign",
        )
        assert read.error is None and read.output["returned_count"] == 1
        with pytest.raises(ToolPermissionDenied):
            await registry.check_and_invoke(
                "forge-1", "event_log_query", _request(), agent_department="engineering", agent_rank="lieutenant",
            )
        refused = await oracle.read_event_log(_request(), caller=_caller())
        assert refused.status == "refused" and refused.reason.startswith("department: ")


# T8
async def test_the_read_runs_no_tier_and_no_tier_runs_it(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        store = _Tripwire()
        oracle = _attached(log, episodic_memory=store, records_store=store, knowledge_store=store, archive_store=store)
        result = await oracle.read_event_log(_request(), caller=_caller())
        assert result.status == "answered" and store.touched == []

        await oracle.query("when did the vessel stop?")
        assert store.touched  # control: the tiers do ask these stores
        assert len(oracle.requests) == len(log.queries) == 1


# T9
async def test_without_an_oracle_the_tool_still_reads(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        result = await _registered(log).check_and_invoke(
            "forge-1", "event_log_query", _request(), agent_department="engineering", agent_rank="lieutenant",
        )
    assert result.error is None and [row["event"] for row in result.output["rows"]] == ["stopping"]


# T10
@pytest.mark.parametrize(
    ("how", "error"),
    [
        ("medical", "event_log_query_denied"),
        ("limit", "event_log_query_invalid:limit"),
        ("date", "event_log_query_invalid:start_time"),
        ("not_started", "event_log_query_unavailable"),
        ("query_raises", "event_log_query_failed"),
    ],
    ids=["medical", "limit", "date", "not_started", "query_raises"],
)
async def test_the_tool_answers_in_the_words_it_had(tmp_path: Path, how: str, error: str) -> None:
    async with _log(tmp_path, _RaisingLog if how == "query_raises" else _Log) as log:
        source = _Log(tmp_path / "idle.db") if how == "not_started" else log
        tool = EventLogQueryTool(reader=source, audit_sink=source, oracle=_attached(source))
        result = await tool.invoke(
            _request(**({"limit": 201} if how == "limit" else _EARLY if how == "date" else {})),
            {
                "agent_id": "forge-1", "agent_department": "medical" if how == "medical" else "engineering",
                "agent_rank": "lieutenant", "permission": "read",
            },
        )
    assert (result.error, result.output) == (error, None)


# T11
async def test_startup_gives_the_tool_the_oracle(tmp_path: Path) -> None:
    config = SystemConfig()
    config.agentic_dispatch.orchestrator_enabled = True
    for section in (
        "workforce", "persistent_tasks", "ward_room", "assignments", "cognitive_journal", "knowledge_edges",
        "skill_requests",
    ):
        getattr(config, section).enabled = False

    async def unused(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("unrelated startup activity must stay disabled")

    async with _log(tmp_path) as log:
        oracle = _Oracle()
        comm = await init_communication(
            config=config, data_dir=tmp_path, checkpoint_dir=tmp_path / "checkpoints",
            registry=AgentRegistry(), identity_registry=None, episodic_memory=None, hebbian_router=None,
            emit_event_fn=lambda *args, **kwargs: None, process_natural_language_fn=unused,
            register_workforce_resources_fn=unused, journal_prune_loop_fn=unused,
            event_log_reader=log, event_log_audit_sink=log, oracle=oracle,
        )
        try:
            result = await comm.tool_registry.check_and_invoke(
                "forge-1", "event_log_query", _request(), agent_department="engineering", agent_rank="lieutenant",
            )
            assert result.error is None and result.output["returned_count"] == 1
            assert len(oracle.requests) == 1
        finally:
            for item in reversed(dataclasses.fields(comm)):
                stop = getattr(getattr(comm, item.name), "stop", None)
                if callable(stop):
                    await stop()


# T12
@pytest.mark.parametrize(
    "parts",
    [
        {"status": "failed", "code": "failed", "reason": "it broke", "output": {"rows": []}},
        {"status": "refused", "code": "denied"},
        {"status": "answered"},
        {"status": "other", "code": "denied", "reason": "why"},
        {"status": "answered", "code": "failed", "output": {"rows": []}},
        {"status": "answered", "reason": "why", "output": {"rows": []}},
    ],
    ids=[
        "failure_with_rows", "refusal_without_a_reason", "answer_without_output",
        "unknown_status", "answer_with_a_code", "answer_with_a_reason",
    ],
)
def test_a_result_says_one_thing(parts: dict[str, Any]) -> None:
    from probos.tools.event_log_access import EventLogReadResult

    with pytest.raises(ValueError, match="event_log_read_result_invalid"):
        EventLogReadResult(**parts)


# T13
@pytest.mark.parametrize(
    ("kind", "changes", "error", "recorded", "fault"),
    [
        (_Log, _EARLY, "event_log_query_invalid:start_time", "invalid", None),
        (_Log, {"category": _LONE["category"]}, "event_log_query_invalid:category", "invalid", None),
        (
            _RaisingLog, {}, "event_log_query_failed", "failed",
            ("event_log_query", "event_log_query_failed", 2),
        ),
    ],
    ids=["early_date", "lone_surrogate", "query_raises"],
)
async def test_only_a_real_failure_counts_as_a_tool_fault(
    tmp_path: Path, kind: type[_Log], changes: dict[str, object], error: str, recorded: str,
    fault: tuple[str, str, int] | None,
) -> None:
    """The agent makes the same call twice in a run, which is what fault filing counts; the raise is the control."""
    async with _log(tmp_path, kind) as log:
        oracle = _Oracle()
        llm = _AskingTwice(_request(**changes))
        outcome = await _agent_run(log, oracle, llm)
        assert len(oracle.requests) == 2 and log.queries == []
        assert error in llm.requests[1].prompt
        assert [audit["outcome"] for audit in await _audits(log)] == [recorded, recorded]
    assert outcome.tool_defect_evaluated is True
    found = outcome.tool_defect
    assert (None if found is None else (found.tool_id, found.error_text, found.count)) == fault


# T14
@pytest.mark.parametrize("by", ["invalid", "denied", "registry"])
async def test_a_refused_request_leaves_an_audit_that_can_be_read(tmp_path: Path, by: str) -> None:
    """A refused request's key names are stored with its audit; one that is no text must not make later reads fail."""
    request_body = {**_request(), _LONE["category"]: "x"}
    async with _log(tmp_path) as log:
        oracle = _Oracle()
        registry = _registered(log, oracle)
        if by == "registry":
            with pytest.raises(ToolPermissionDenied):
                await registry.check_and_invoke(
                    "chapel-1", "event_log_query", request_body, agent_department="medical", agent_rank="lieutenant",
                )
        else:
            caller = _caller("medical" if by == "denied" else "engineering")
            refused = await oracle.read_event_log(request_body, caller=caller)
            assert refused.status == "refused"
        now = datetime.now(timezone.utc)  # the audit rows carry the real time, not that of the seeded row
        audit = await oracle.read_event_log(
            _params(category="audit", start_time=now - timedelta(hours=1), end_time=now + timedelta(hours=1)),
            caller=_caller(),
        )
    assert audit.status == "answered", audit.reason
    [row] = audit.output["rows"]
    assert row["data"]["outcome"] == ("invalid" if by == "invalid" else "denied")
    assert "?" in row["data"]["parameter_names"] and "start_time" in row["data"]["parameter_names"]


# T15
async def test_no_request_ends_as_a_failure(tmp_path: Path) -> None:
    """The parser is the one step between a request and the store: whatever JSON holds, it is answered or refused."""
    names = (
        "start_time", "end_time", "category", "event", "correlation_id", "agent_id", "limit", "order", "aggregate",
    )
    bodies: list[Any] = [
        None, [], "what stopped the ship?", {}, {7: "x"}, {str(number): "x" for number in range(12)},
        {**_request(), _LONE["category"]: "x"}, {**_request(), "\x00": "x"},
        *({**_request(), name: value} for name in names for value in _ODD_VALUES),
    ]
    async with _log(tmp_path) as log:
        oracle = _attached(log)
        results = [(body, await oracle.read_event_log(body, caller=_caller())) for body in bodies]
        audits = await _audits(log, limit=len(bodies) + 1)
    assert [(body, result.reason) for body, result in results if result.status == "failed"] == []
    assert {result.status for _, result in results} == {"answered", "refused"}
    assert len(audits) == len(bodies)


# T16
async def test_text_in_any_script_is_a_filter(tmp_path: Path) -> None:
    """The control of the lone surrogates: written as a whole pair they are one character, stored and found."""
    names = {
        "category": _decoded(r"syst\u00e8me"), "event": _decoded(r"\u505c\u6b62"),
        "correlation_id": _decoded(r"\ud83d\udd00"), "agent_id": _decoded(r"forge-\u00e9"),
    }
    async with _log(tmp_path) as log:
        await _seed_records(log, [{**_STOPPING, **names}])
        found = await _attached(log).read_event_log(_request(**names), caller=_caller())
    assert found.status == "answered", found.reason
    assert [{name: row[name] for name in names} for row in found.output["rows"]] == [names]


# T17
@pytest.mark.parametrize("sink", [_RefusingSink, _RaisingSink], ids=["audit_refused", "audit_raises"])
async def test_a_refusal_stands_when_its_audit_is_not_recorded(tmp_path: Path, sink: type[Any]) -> None:
    """Only a successful read depends on its audit (T4); a refusal has no rows to withhold and stays a refusal."""
    async with _log(tmp_path) as log:
        oracle = _attached(log, sink())
        denied = await oracle.read_event_log(_request(), caller=_caller("medical"))
        invalid = await oracle.read_event_log(_request(limit=201), caller=_caller())
        assert log.queries == []
    assert [(result.status, result.code, result.output) for result in (denied, invalid)] == [
        ("refused", "denied", None), ("refused", "invalid:limit", None),
    ]
```

### Q-14: `src/probos/tools/event_log_query_tool.py` (base `:95-97`, a date outside the calendar is an invalid request)

SEARCH:
```python
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise _InvalidRequest(field)
    return parsed.astimezone(timezone.utc)
```
REPLACE:
```python
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise _InvalidRequest(field)
    try:
        return parsed.astimezone(timezone.utc)
    except OverflowError as exc:  # AD-1400 slice A: the offset moves the date before year 1 or after year 9999
        raise _InvalidRequest(field) from exc
```

### Q-15: `src/probos/tools/event_log_query_tool.py` (base `:139-142`, a filter that UTF-8 cannot encode is an invalid request)

SEARCH:
```python
        value = params[name]
        if type(value) is not str or not value or len(value) > cap:
            raise _InvalidRequest(name)
        filters[name] = value
```
REPLACE:
```python
        value = params[name]
        if type(value) is not str or not value or len(value) > cap:
            raise _InvalidRequest(name)
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as exc:  # AD-1400 slice A: JSON can carry a lone surrogate; SQLite cannot bind it
            raise _InvalidRequest(name) from exc
        filters[name] = value
```

### Q-16: `src/probos/tools/event_log_query_tool.py` (base `:100-109`, a refused request's key names are storable text)

SEARCH:
```python
def _parameter_names(params: object, limit: int) -> tuple[str, ...]:
    if type(params) is not dict:
        return ()
    names: list[str] = []
    for index, key in enumerate(params):
        if index >= limit:
            break
        if type(key) is str:
            names.append(key[:64])
    return tuple(sorted(names))
```
REPLACE:
```python
def _storable_name(name: str) -> str:
    """AD-1400 slice A: a request's key as its audit row keeps it: at most 64 characters, a lone surrogate as ``?``.

    The row's JSON would accept the surrogate, and then every read that covers the row would fail on it.
    """
    return name[:64].encode("utf-8", "replace").decode("utf-8")


def _parameter_names(params: object, limit: int) -> tuple[str, ...]:
    if type(params) is not dict:
        return ()
    names: list[str] = []
    for index, key in enumerate(params):
        if index >= limit:
            break
        if type(key) is str:
            names.append(_storable_name(key))
    return tuple(sorted(names))
```

### Q-17: `src/probos/tools/event_log_query_tool.py` (base `:631-633`, the same for the registry's denial)

SEARCH:
```python
            outcome="denied",
            parameter_names=tuple(sorted(parameter_names[:10])),
            window_seconds=None,
```
REPLACE:
```python
            outcome="denied",
            parameter_names=tuple(sorted(_storable_name(name) for name in parameter_names[:10])),
            window_seconds=None,
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1982 (YYYY-MM-DD), AD-1400 slice A -- the Oracle reads the EventLog by a structured request, and the crew's EventLog query goes through it.**
- **Cause.** Two crew investigations stalled for want of one EventLog read. The Captain chose the route: the crew ask the Ship's Computer, which uses the Oracle. The Oracle had no such read, and the governed one sat inside a single tool, with its list of departments typed in two places.
- **Change.** `OracleService.read_event_log` takes a window, filters and a row limit, never free text. It answers, refuses with a reason, or fails with a reason; a failed read is never shown as zero rows, and when an error was raised the reason names its type, never its text. The `event_log_query` tool hands each call to it. Who may read has one source, `tools/event_log_access.py`. A date whose UTC form lies before year 1 or after year 9999, and a filter text that UTF-8 cannot encode, are now invalid requests; before, the tool raised or failed, and two such calls in one run counted as a tool fault. A key that UTF-8 cannot encode is recorded in the audit row with `?`; before, one such row made every later read that covered it fail. Restart; no new setting. Tests: `tests/test_ad1400_sa_the_oracle_reads_the_eventlog.py`. Contract `prompts/ad-1400-sa-the-oracle-reads-the-eventlog-by-a-structured-request.md`.
- **Unchanged.** Who can read: Engineering, Science and Security, from lieutenant up. The tool's definition, and its answers and error texts apart from those requests. The Oracle's tiers and `query()`.
- **Not in this slice.** Alone it gives no crew member new access, and Ward Room turns still cannot read the log. Slices B to F stay on #1982: a stored, shared result; one run for identical requests; Ward Room reach; citations; cost. Whether Medical, Operations and Bridge may read is a question for the Captain there.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1982 -- AD-1400 slice A: an EventLog read is its own method of the Oracle, not a tier (YYYY-MM-DD, #1982)
- **The rule.** The crew reach the EventLog through the Oracle, by a structured request: a window, filters, a limit. Free text cannot name a window, so it is a method beside `query()`; no tier runs it and it runs none.
- **Three endings.** Answered, refused with a reason, failed with a reason. Only an answer carries rows, and the result type does not allow anything else, so "no rows" always means that the query ran. A request that is wrong is refused as the caller's mistake and does not raise, because an exception there is counted as a fault of the tool. The parser is the one step between a request and the store, and only values the store accepts leave it.
- **Audit.** Rows are returned only when the read's audit is recorded. The audit of a refusal or a failure is attempted, and the result stands without it.
- **One source for access.** `tools/event_log_access.py` says who may read. Startup registers the tool from it and the read checks it again, because later callers will not pass through the tool registry. Widening it is the Captain's decision.
- **One path.** The `event_log_query` tool is the first caller. The governed read behind it was moved, not written again; without an Oracle the tool runs it directly.
- **Rejected.** Letting each analyst pick fields: the same window would become several different results, which works against one shared pull. A gate for the whole Oracle: nothing else in it needs one.

```

## 10. PR body paragraph

The date below is the date of commit C2; section 3 step 4 says what to do if that day is another one.

> **AD-1400 slice A (#1982, 2026-12-25): the Oracle reads the EventLog by a structured request.** Two crew investigations stalled for want of one EventLog read, and the Captain chose the route: the crew ask the Ship's Computer, which uses the Oracle. This slice adds `OracleService.read_event_log(request, *, caller)`: a window of at most seven days, at least one filter, a limit of at most 200 rows, and no free text. The result is answered, refused with a reason, or failed with a reason, and only an answer carries rows, so a failed read cannot be taken for an empty one. The crew's `event_log_query` tool, live in 1:1 chats and work items, now hands each call to it. The governed read itself (access, parser, bound, redaction, audit) is the tool's old code, moved. Who may read now has one source, `tools/event_log_access.py`, which both the registration and the read use; before, the departments were typed twice. Access is the same: Engineering, Science and Security, from lieutenant up. The tool's definition, answers and error texts, the Oracle's tiers and `query()` are unchanged, with two exceptions, both requests that are now refused as invalid: a date whose UTC form lies before year 1 or after year 9999, where the tool used to raise, and a filter text that UTF-8 cannot encode (a lone surrogate), where the query used to fail; two such calls in one run counted as a tool fault. A key that UTF-8 cannot encode is now recorded in the audit row with `?`; before, one such row made every later read that covered it fail. Rows are returned only when the read's audit is recorded; for a refusal or a failure the audit is attempted, as before. No existing test changed. Alone, this gives no crew member new access and does not reach Ward Room turns; slices B to F stay on #1982, as does the Captain's question whether Medical, Operations and Bridge may read. Refs #1982.

## 11. What this does not change

What a reader of #1982 might expect, and does not get here:

- **New readers.** Medical, Operations and Bridge still cannot read the EventLog, and neither can ensigns without a grant.
- **Ward Room, crew-to-crew DM, group and proactive turns.** They have no EventLog read. The Ward Room lookup still sends free text to `query()`, and below the top recall tier it still returns nothing and gives no reason (`sub_tasks/query.py:258-262`). Slice D.
- **A visible refusal.** An agent without access is not offered the tool and is told only that it is not in its list. The Oracle's reason has no live reader until slice D.
- **A result the crew can share or cite.** No reference id, no stored record, nothing posted. Slices B, D and E.
- **One run for identical requests, or a cache.** Each call runs its own query. Slice C.
- **Choice of fields** (D3), and a budget (slice F).
- **How long rows last.** The log keeps 7 days or 100,000 rows (`config/system.yaml:1845-1847`). Rows of the 2026-12-18 stop may be pruned from about 22:12Z on 2026-12-25.
- **The false address in the standing orders.** `config/standing_orders/ship.md:119` tells the crew to query `/api/system/events`, which does not exist. My premise check of 02:03Z put its correction in this slice. I take it out: `ship.md` is part of every crew prompt, and its text is captured in the AD-1152 golden, whose digests must be measured by a run (BF-936 had to refresh that golden and the AD-1200 one). It also needs no code from here. **Text for #1982, if wanted:** "By reading: `ship.md:119` names `/api/system/events` and `:122` names `/api/system/trust`; no router serves either. Suggested for `:119`: 'Read it with the `event_log_query` tool when it is in your tool list; if it is not, say so and ask a crew member who has it.' No department list there, so the access rule keeps one source. Needs the AD-1152 and AD-1200 golden digests measured again."
- `EventLog.query()` and `query_structured()` return an empty list when the log has not started (`event_log.py:888-889`, `:934-935`). Their callers are the vessel's own services; this slice does not touch them.
- **Rows that some other writer stored with a lone surrogate in their data.** `EventLog.log` writes `data` as escaped JSON, so such a row is stored, and a governed read that covers it answers `failed`: the store encodes each row to measure it (`event_log.py:319-333`). This slice stops requests from writing such a row; it does not heal rows of other writers, or audit rows written before the restart, which are pruned after 7 days. By reading; whether any such row exists was not looked for. **It should have an issue of its own,** because the place for it (`_bounded_redacted_text`, `event_log.py:140-147`: encode with `"replace"` before the redaction, one line) also serves the durable events and the retraction rule. Until then the answer is honest: it is a failure, it says so, and it is not blamed on the caller.
- **Work in flight.** #1963 slice 2 (`cognitive/salience.py`, `cognitive/live_call.py`, `threads/__init__.py`, `routers/agents.py`, `cognitive/cognitive_agent.py`), #2106 slice 2b (`startup/shutdown.py`, `__main__.py`, `execution/long_runs.py`, `config.py`, `security/audit.py`) and the other lane's work under `ui/` share no file with this slice except the two trackers, whose SEARCH anchors are the headings. Batch 2 (#2269) is in the base. #1966 S2 to S7 will change the tiers in `oracle_service.py`; the three hunks here sit in the imports, the end of `__init__` and the attach methods.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#1982`, as the entries of #1966 (AD-1390 S0 and S1) do, so `scripts/gen_ad_ledger.py` reads neither as an entry head and AD-1400 is not reported as finished. No roadmap row. On #1982 after the merge: record slice A as done, post section 11's text on the standing orders, and keep the Captain's access question in view.

## 13. Acceptance criteria

- [ ] F0 gave 50 failed and 1 passed; every Q block applied, each SEARCH matched once.
- [ ] A crew agent's `event_log_query` call goes through `OracleService.read_event_log` and its rows reach the model (T1), also as startup wires it (T11).
- [ ] A caller without access gets a reason and no rows, and no query runs (T3).
- [ ] No failure is shown as zero rows, and each names its error's type and never its text (T4); zero rows is an answer (T2).
- [ ] A date outside the calendar and a filter holding a lone surrogate are refused as the caller's error and not counted as a tool fault (T5, T10, T13); text in any script is still a filter (T16).
- [ ] No request ends as a failure or an exception (T15), and no refused request spoils a later read of the audit rows (T14).
- [ ] The brief, the contract and the docstrings say the same about the audit: recorded for a success, attempted for the rest (T4, T17).
- [ ] A result can hold the three states of D4 and nothing else (T12).
- [ ] The PR paragraph carries the date of C2.
- [ ] The access rule has one source (T7); the departments and ranks are the base's.
- [ ] `query()` and the tiers are untouched (T8 and the diff).
- [ ] The new file collects 51 nodes and passes; F1-A, F1-B and F1-C each green before the gate; no existing test changed.
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] No file under `ui/`, `config/`, `substrate/` or `ward_room/` in the diff.
- [ ] The trackers carry the commit date and hold none of the status words; `--check` passes.
- [ ] #1982 keeps slices B to F after the merge, with section 12's record.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 19 `Q-` headings in document order (Q-1 to Q-17, Q-K1, Q-K2), one block each: 17 SEARCH/REPLACE blocks and 2 new files (Q-1, Q-13). Blocks per file: `event_log_query_tool.py` 10 (Q-2 to Q-7, Q-14 to Q-17); `oracle_service.py` 3; `communication.py` 2; `PROGRESS.md` 1; `DECISIONS.md` 1. Every SEARCH is unique on the base and stays unique when the blocks are applied in document order. Paths per commit: C0 1; C1 5; C2 4. Placeholders: the date in C2 (2). New test functions 17, new nodes 51; existing test functions changed 0. Red-before: 50 failed, 1 passed (on v2's candidate: 9 failed, 42 passed). Mutants 32, no-op controls 2. F0: 1 file. F1: 3 groups, 132 files (A 44, B 51, C 37). F2: 2 files. Scripts outside the repository: 0.

## 14. Verified Against Codebase (2026-12-25; main `3f7f8ecb5`, read at `G:\tmp\read-main-3f7f`)

The list was read on `3f860171c` for v1. `git diff --stat 3f860171c 3f7f8ecb5` names 14 files: the two trackers, the two ledger files, two contracts, `cognitive/episodic.py`, `knowledge/erasure.py`, `knowledge/store.py`, `routers/security.py` and four test files. No file in the list is among them, so its lines stand.

Read again or for the first time for v3:

```
src/probos/tools/event_log_query_tool.py
  :100-109 _parameter_names (the SEARCH of Q-16, once)   :115-123 keys: exact str, name cut to 64, unknown refused
  :134-144 the filter loop; :139-142 the SEARCH of Q-15 (once)   :146-159 limit, order, aggregate   :161-172 the spec
  :617-643 audit_denied_invocation; :631-633 the SEARCH of Q-17 (once)
src/probos/substrate/event_log.py
  :140-147 _bounded_redacted_text   :186-266 _detach_json_value keeps a lone surrogate   :281 json.loads of the stored data
  :319-327 _canonical_json_size: ensure_ascii=False, then encode("utf-8")   :333 run for every row   :659 log() writes escaped JSON
  :967-1014 the query: every filter bound with "="   :1151-1174 the audit row's names, through _bounded_redacted_text
src/probos/tools/registry.py          :48-57 _bounded_parameter_names keeps a name as it came   :435-446 the denial audit
src/probos/tools/executor.py          :187-200 _key_labels: a known key by name, any other as a keyed hash
src/probos/cognitive/llm_client.py    :2418 json.loads(args_raw), no filter on the text
src/probos/security/pii_redaction.py  :65-73 redact_all: patterns only, no encoding
src/probos/substrate/durable_events.py :591, src/probos/cognitive/retraction_rule.py :297   the other users of the store's bound
src/probos/agent_work.py :97-108, src/probos/cognitive/crew_verdict.py :109-124   the same check, private to each
src/probos/cognitive/capability_triage.py :283-285   the same "?" for text that is stored
tests/test_ad1129_eventlog_query_tool.py :325-373 _seed_records passes all four filter columns   :1320-1370 the registry's denial, its names pinned

v2's candidate, G:\tmp\bld-ad1400sa (tree 15d72d67)
  event_log_query_tool.py :141-144 type and length only   :110 and :657 the names as they came   :356 "is audited"   :410-441 best effort
The reviewer's probes, read and not run
  probe_input_classification.py :111-122 (the store's error), :134-151 (the loop and both detectors)
  probe_cancellation_and_attempts.py :115-135 (a refusal keeps its status under both sinks)   probe_repair_boundaries.py
```

Read again or for the first time for v2:

```
src/probos/tools/event_log_query_tool.py
  :86-97   _parse_rfc3339: :92 fromisoformat, :93 except ValueError, :95-97 the SEARCH of Q-14 (once), :97 the conversion outside any try
  :126-127, :188-189  its four calls   :130, :190 the subtractions   :193 except _InvalidRequest in _raw_audit_details
src/probos/substrate/event_log.py
  :404-408 the store's own check of the window   :1117-1175 audit_governed_query raises ValueError or answers row_id is not None
src/probos/tools/protocol.py
  :97 CALLER_INPUT_ERROR_MARK = "_invalid:"   :106-115 is_caller_input_error
src/probos/fault_report.py
  :198 _DEFECT_MIN_OCCURRENCES = 2   :401 a marked result is skipped   :417-426 ToolDefect(tool_id, error_text, count, observed_as)
src/probos/cognitive/agentic_dispatch.py
  :4688-4693 tool_defect and tool_defect_evaluated on the outcome
src/probos/cognitive/swe_harness/tool_call.py   :669-676 ToolCallRequest, frozen   :922-927 ToolUseBlock, frozen
src/probos/types.py                             :337-351 LLMResponse, not frozen, content_blocks: list
tests/test_ad1129_eventlog_query_tool.py        :161-196 the scripted model gives one tool call in its first answer   :1000-1014 the wrong dates it pins
PROGRESS.md   :1 the heading (once); the first entry is now #1568      DECISIONS.md   :11 the heading of Era V (once); likewise #1568
D:\ProbOS\.venv\pyvenv.cfg   version_info = 3.12.13

v1's candidate, G:\tmp\bld-ad1400sa (tree fa6485c5)
  event_log_query_tool.py :96 the conversion   :359-364 only _InvalidRequest is caught, and :362 calls the parser again   :396-401 the exception is not bound
  tools/event_log_access.py  the guard: status "other" with code and reason passes; "answered" with an output and only one of code and reason passes
The reviewer's probes, read and not run
  consumer-r1/probe_fault_consumer.py :63, :76   audit-check-r1/probe_audit_reason.py :42-51   static-r1/probe_static_invariants.py :18-24, :33
```

Read for v1:

```
src/probos/tools/event_log_query_tool.py
  :31      _ALLOWED_DEPARTMENTS = frozenset({"engineering", "science", "security"})
  :32-34   _ALLOWED_RANKS (four ranks, ensign among them: a Captain's grant can lift one)
  :112     def _parse_query   :178 def _raw_audit_details   :258 def _build_output   :70 _MAX_OUTPUT_BYTES = 65_536
  :345     __init__(*, reader, audit_sink)   :517-615 invoke   :617 audit_denied_invocation   :666 _best_effort_audit
src/probos/startup/communication.py
  :46-81   _register_event_log_query_tool; :74 allowed_departments=("engineering", "science", "security"); :76 "ensign": "none"
  :885-890 its call, enabled=config.agentic_dispatch.orchestrator_enabled   :380 oracle: Any = None   :891-895 the Oracle tool's call
src/probos/runtime.py
  :3442-3446  event_log_reader=self.event_log, event_log_audit_sink=self.event_log, oracle=self.oracle
src/probos/startup/cognitive_services.py
  :797-819 oracle_service = None; try ... except: "continuing without"
src/probos/cognitive/oracle_service.py
  :29 the types import   :448-492 __init__   :489 self._current_timeline = ""   :624 attach_health_provider   :669-833 query
  :733-734, :754-755  a tier that raises is logged at debug
src/probos/tools/registry.py
  :283-350 permission by department, rank, then the Captain's grants   :435-476 denial, audited, raises   :503-508 the context it writes
src/probos/cognitive/agentic_dispatch.py
  :3662-3671 the offer, permission-checked   :152-154 the gated ids
src/probos/cognitive/cognitive_agent.py
  :2679, :5144, :5987  WorkItemAgenticExecutor (work item, 1:1 chat, and a third agentic path)
src/probos/cognitive/swe_harness/agentic_loop.py
  :2651-2657 a call outside the offer is refused before the executor   :180-184 its text
src/probos/substrate/event_log.py
  :967-977 query_governed answers available=False when not started   :1014 LIMIT row_limit + 1   :1117-1175 audit_governed_query, False when no row was written
src/probos/tools/protocol.py
  :53 permission_includes   :94-115 the caller-error mark fault filing reads
src/probos/protocols.py
  :95-97 the literals, EventLogAuditOutcome among them   :177-184 the reader and sink protocols
config/system.yaml
  :2411 orchestrator_enabled: true   :676 oracle_query_enabled: true   :472 dm_agentic   :1845-1847 retention_days: 7, max_rows: 100000
config/standing_orders/ship.md
  :119 "Query via `/api/system/events`"
docs/development/architecture-baseline.yaml
  :613-617 OracleService: lines, methods
scripts/check_architecture_principles.py
  :82-88 a package outside the ranked layers, such as tools, is neither source nor target of the layer rule   :187-188 500 lines, 15 methods
tests/test_ad1129_eventlog_query_tool.py
  :161-196 _AggregateScriptedLLM   :316 the EventLog setup   :325 _seed_records   :401 _params   :464 _agentic_runtime   :1469-1479 the registered scope, pinned
tests/test_bf1076_readers_take_the_ontology_department.py
  :149-181 init_communication with real services, the pattern T11 follows   :37-44 the 16 posts by department
```

**Premises of the earlier notes, checked again:**

| Premise | Verdict |
|---|---|
| The Oracle has no role or rank gate to reuse | confirmed for `query()`: it takes an agent id and no rank or department. Its records tier does filter by reader (BF-679), which is about records only |
| The tool admits Engineering, Science and Security from lieutenant up; ensigns get none | confirmed, with a refinement: the tool itself accepts an ensign who holds read, so a Captain's grant can lift one. Kept |
| The Oracle holds no EventLog data | confirmed |
| Below its top tier the Oracle returns nothing and gives no reason | confirmed for the Ward Room lookup (`sub_tasks/query.py:258-262`); the passive recall does give the graph tier to the two tiers below (`cognitive_agent.py:12448-12474`) |
| References are in memory only | confirmed (`oracle_service.py:490-492`) |
| "A gives almost nobody new access" | corrected: it gives nobody new access |
| A includes the corrected standing-orders line | taken out, section 11 |
| A refusal with a reason reaches the asking crew member in this slice | not so: the offer and the loop refuse first (section 4) |

## 15. Absence Verified (2026-12-25; the first three for v3 and the next two for v2 over `3f7f8ecb5`, the others for v1 over `3f860171c`; the files they name did not move)

```
CLAIM: with Q-14 and Q-15 no request value reaches the store in a form it refuses
RUN:   event_log_query_tool.py read at :86-195, substrate/event_log.py at :390-446 and :967-1115
FOUND: one constructor of EventLogQuerySpec in the tool (:162), nine fields; section 2 D15 lists what each can hold
HOLDS: yes, by reading; T15 checks it by execution

CLAIM: a request's own text is stored in one place only, the audit row's parameter_names
RUN:   Grep _parameter_names|audit_denied_invocation|parameter_names[:10] in src and tests; Grep the row writes and the shape digest in tools/executor.py; audit_governed_query read
FOUND: event_log_query_tool.py :108 (names for :181 and :535), :121 (allowed keys only by the time it is used), :632; executor.py hashes a key it does not know
HOLDS: yes for the EventLog. Traces and conversation records of the agentic loop keep the call's arguments, as for every tool; they are not read here

CLAIM: no existing test sends this tool a lone surrogate
RUN:   Grep surrogate|\\ud[89a-f]|UnicodeEncodeError over tests, files only
FOUND: 64 test files; the tool's own file, test_ad1129_eventlog_query_tool.py, is not among them.
       Nine of the 64 in F1-A were searched for the tool's name beside such text (output cut at 60 lines): test_ad1224 and
       test_ad1347_s1 name both, but the text is an identity (:2386) and a work item's field (:779), not an argument of the read
HOLDS: for the tool's own tests, yes; for the rest by that search only. A refusal is what the new code gives such a call

CLAIM: only the UTC conversion of _parse_rfc3339 can raise something other than _InvalidRequest on a request's dates
RUN:   Grep astimezone( and _parse_rfc3339( in event_log_query_tool.py; Grep start_time|end_time|astimezone|timedelta|fromisoformat in substrate/event_log.py; both read
FOUND: tool: one conversion in the parser, four calls of the parser, one conversion of a stored row; store: :404-408 on dates already in UTC; timedelta only in pruning (:1364-1365)
HOLDS: yes, by reading; section 2 lists each operation

CLAIM: no existing test holds the old behaviour for a date outside the calendar
RUN:   Grep OverflowError|0001-01-01|9999-12-31|out of range over tests
FOUND: 16 test files and one helper module (duration_scheduler.py), none of them about this tool
HOLDS: yes

CLAIM: the Oracle does not read the EventLog
RUN:   Grep EventLog|event_log|\bquery\( in src/probos, counted by file, then oracle_service.py read at :448-833 and its method list :448-1712
FOUND: oracle_service.py 3 hits, all of them query( ; tiers: episodic, records, operational, archive, semantic, graph, health
HOLDS: yes

CLAIM: query_governed has one product caller
RUN:   Grep query_governed|EventLogQuery|event_log_query in src/probos
FOUND: tools/event_log_query_tool.py:568 (the call), protocols.py:179, substrate/event_log.py:967 (the definitions)
HOLDS: yes

CLAIM: the EventLog's departments are typed in two product files and nowhere else
RUN:   Grep allowed_departments|"engineering", "science", "security" in src/probos
FOUND: startup/communication.py:74 and event_log_query_tool.py:31; the other hits are other tools' own lists and the registry
HOLDS: yes

CLAIM: no router serves /api/system/events or /api/system/trust
RUN:   Grep /events|system/events over src/probos/*.py; Grep /system/ over routers; Grep "/trust or "/events in route form
FOUND: /ws/events only; /system/ routes: extensions, services, llm-health, circuit-breakers, shutdown, conn, night-orders, watch, communications/settings, avatars
HOLDS: yes for these forms; a route built from joined strings would not be found

CLAIM: no test, fake or product code depends on the tool's private members that move or go
RUN:   Grep _reader|_best_effort_audit|_authorization_context and the WARNING texts over tests; Grep _ALLOWED_DEPARTMENTS over tests
FOUND: unrelated names in four test files; no hit in the tool's own tests
HOLDS: yes

CLAIM: AD-1400 has no entry yet
RUN:   Grep AD-1400|AD-1401 in docs/development/open-ads-report.md; Grep AD-1400|1982 over *.md, *.py, *.yaml (first 20 hits)
FOUND: one mention, prompts/bf-1020-s2-whole-post-lookup.md:1934
HOLDS: for the report; the wider search was cut at 20 hits, so for the trackers it rests on their first entries read here and on the 12-24 consult
```

## 16. Prior Art and Blind Spots

**Internal.** AD-1129 (#1048) built the governed query, its bounds and its audit: used as it is. AD-1139 set the pattern of a tool that is handed the Oracle: followed. AD-1361 and BF-948 say what a refusal and a policy answer look like to the agent: the tool's words stay. AD-1302 S1 counts who calls the Oracle's `query` methods: the new method is outside that ledger, because an EventLog row is not a borrowed claim from Ship's Records. `docs/research/` was searched for "EventLog" and only the first 30 matching lines were seen, none of the notes read: `crew-belief-consistency.md` calls the EventLog the record that outranks any agent's figure, which is the reason a read must say when it failed. No line seen designs a read through the Oracle. For D11: AD-1341 S1 treats an id too large for SQLite as a missing id instead of letting `OverflowError` out (`knowledge/archive_store.py:387`), and `execution/workspace_results.py:53` and `:65` translate the same error where it arises. Followed. For D13 and D14: AD-1347's `_encodable` (`agent_work.py:97`) and AD-1327's `is_persistable_judge_model` (`crew_verdict.py:109`) refuse the same text where a request comes in, and BF-854 (#1323) and BF-775 (#1232) met it in a dedup key and in a stored trace. The pattern is followed: refuse it on the way in, and store `?` where a record must be kept. Both checks are private or about another subject, so the four lines stand in the parser. No outside search was made for v2 or v3: the changes are a few lines of our own parser and result type.

**External, two searches (2026-12-25).**
- **MCP tool errors** ([Python SDK, handling errors](https://py.sdk.modelcontextprotocol.io/v2/servers/handling-errors/)): a tool failure is returned to the model marked as an error, apart from a successful result. Adopted already: `ToolResult.error` does that here; D4 carries the same split to callers that are not tools.
- **Policy decision logs** ([Open Policy Agent, decision logs](https://www.openpolicyagent.org/docs/management-decision-logs)): each decision is logged for audit, and sensitive input can be masked first. Same shape as AD-1129's audit, which records filter names and never their values. A separate policy engine: rejected, one rule in one module needs none.
- Neither page was opened; both rest on the search summaries. `docs/research/reference-projects.md` was searched for MCP and event entries only and none was examined, so no row changes.

**Blind spots considered.**
- **A record of a bad request can be worse than the request.** The lone surrogate as a key was refused correctly and still broke later reads through its audit row. Slices B and D will store requests and results, so they must run a stored request through the same parser first.
- **A NUL in a filter** is text for UTF-8 and for SQLite's bind; it matches no row and answers with zero rows. T15 covers it.
- **Reading the log writes to it.** Each read appends one `audit` row, in the same table and under the same retention. True today; it will matter for slice C, where a cached answer must still record who read it.
- **Windows and pruning.** A window can lie partly before the oldest kept row and then answers with fewer rows than were written. The answer does not say so. True today; considered, for slice B, which should record the oldest row present.
- **`truncated` covers two things:** rows beyond the limit, and a long value cut inside a row. As today; B's query record should keep them apart.
- **Identity.** The caller is trusted because the registry wrote it. Slice D must fill `EventLogCaller` from the runtime's own identity lookup, never from model output.
- **Import direction.** `oracle_service.py` now imports from `probos.tools`; `event_log_access.py` imports only `tools/protocol.py`, which imports nothing from the package, so no cycle arises.
