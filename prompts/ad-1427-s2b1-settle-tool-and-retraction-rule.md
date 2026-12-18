# AD-1427 S2b1 (#2075): a crew member settles a held belief conflict through a crew tool, and adopting the other claim needs a cited source that counts

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (review round 1: section 20, findings R1-1 to R1-6)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (review round 2: section 21, findings R2-1 to R2-5)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (review round 3: section 22, findings R3-1 and R3-2)

**Status:** revised after review round 3 (NOT READY, `gpt-6.1-sol`; round four limited to R3-1 and R3-2, delta review); the round-3 repair was run as targeted tests and two mutants in the oracle tree (section 22); **the full oracle of the repaired candidate was executed on 2026-12-18** (section 23, in two calls, the first stopped by the host's governor after items 1 and 7: collection 60; the new file 59 passed, 1 skipped (no symlink privilege); the mutation campaign of record 48 mutants, 47 killed, M39 survived as equivalent on Windows (killed on POSIX by reasoning, not run); the probes 10 passed; the census sweep 921 passed, 12 skipped; the public-text scan clean; the oracle files equal the committed ones at the end; item 3 was run by the orchestrator on the combined head). The first oracle (section 18) and the partial round-1 results (section 20) stand for every line the repairs leave unchanged. **Oracle: executed 2026-12-18** (section 18: results, the mutation campaign of record and Revision notes O1 to O5). The drafting call ran nothing; the oracle call ran every test, probe and mutant named here on an oracle tree with S1, S2a and this slice applied. What only the orchestrator can run is listed at the end of section 18. **Owning issue:** #2075 (AD-1427), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2075`. **Dependencies:** AD-1427 S1 (`prompts/ad-1427-s1-held-conflicts-working-memory.md`) and S2a (`prompts/ad-1427-s2a-divergence-held-in-working-memory.md`), built first and second in the same batch. This slice imports S1's `cognitive/open_conflicts.py` and S2a's holder (in its tests), and its SEARCH blocks in six files anchor on S1's and S2a's REPLACE text (section 6 says which). It uses `MemorySource.UNKNOWN` and `normalize_episode_source`, which BF-1043 slice 2 (#2072) adds (`types.py:524`, `:790`). **Base:** BF-1043 slice 2's head `dfa27abda58f652cf16c91d31736d29d0f9d7275` (the tree main will have), plus S1 and S2a applied. **Size:** two new modules (374 and 255 lines, measured in the oracle tree after review round 3), the edit blocks of sections 3 to 6a in eight files, a new test file of 787 lines (25 test functions, 60 cases). About 1,480 in all, above the 600-line guide: section 3, "Size". No new AD or BF number: AD-1427 is allocated (#2075).

---

## 0. What the design consult decided, cited and not re-decided

From the slicing comment 7832751423 on #2075, S1 sections 0 and 1, and S2a sections 0 and 1:

- S2 adds a crew tool, the retraction rule (`belief_revision.retraction_rule`: off, shadow, enforce) and a settlement log that carries the source. S2a R1 cut S2 into S2a (built) and S2b (this). Acceptance line 2 of #2075 ("an unsourced correction does not settle it and a sourced one does, logged with the source") is S2b's.
- Who sends a correction never counts as a source. A cited source is an episode whose `source` is neither "unknown" nor a secondhand episode that cites nothing, a Ship's Records path, an event id, or a StateProvider read (S4's). An unsourced correction, including one in the Captain's name, leaves the conflict held. Settling in favour of the other claim needs a cited source; keeping one's own claim and holding are not judged. The rule covers factual claims, never orders.
- S1 R3: states `held` and `settled`; "open" appears in code identifiers and in the S2a flag's name only. A tool registers only while `belief_revision.open_conflicts_enabled` is on (the AD-1426 S4 pattern under `belief_revision.enabled`).
- S2a R4: would-refuse rows cannot go into the belief shadow ledger as it stands (`belief_shadow_store.py:48-50` admits three triggers; `:35`, `:171-177` refuse any schema version but 1). This contract decides the log (R3).
- No EventType is added, so there is no Section 0 of event types.

**Refinements this contract makes, each with its evidence (the Architect's, inside the envelope):**

- **R1. S2b is cut in two; this contract is S2b1.** The census puts the whole of S2b at about 1,150 lines (the tool's three actions, the rule with four source kinds, the log, two config fields, five registration and census edits, and tests that cross each seam). So:
  - **S2b1 (this):** the rule, the log, the Captain field, and the crew tool `belief_conflicts` with one action, `settle`. It stands alone: S2a's holder creates entries in a running vessel (S2a section 3), so an agent can settle them, and acceptance line 2 is met through the real path (S2a holder, then the tool through `ToolRegistry.check_and_invoke` and the agentic executor, then the rule, the entry and the EventLog row).
  - **S2b2 (named, not drafted):** the tool's `hold` action (an agent holds a correction it meets, the 2026-11-28 scenario) and its `list` action (every held entry with its sources, past S1's three rendered lines), and a way for the agent to name the episode of a message it received as `episode:<id>` (the oracle found no prompt path that shows agents their episode ids, section 19 item f).
  - **Why settle goes first, with the rule, and not hold first:** a settle action without the rule is the failure #2075 exists to prevent (five crew retracted correct figures on an unsourced correction in the Captain's name), so the two ship together; the example cut "the tool and settle without the rule, then the rule" is rejected for that reason. Hold and list without settle would be safe, but S2a already gives entries, and acceptance line 2 needs settle.
- **R2. The counted episode is defined by what the code can read, and three message cases the decided wording leaves open are named.**
  - *Episode has no citation field* (`types.py:696-756`, read whole: no field records what an episode cites). So "a secondhand episode that cites nothing" cannot be told from one that cites something: **every secondhand episode reads `secondhand` and does not count.** Stricter than the wording; the agent can cite the original instead.
  - *Labels outside `MemorySource` reach episodes*: `thread_fanout.py:1195` stores `source="group_chat_fanout"`, and `normalize_episode_source` returns such a label as given (`types.py:795-796`). **A counted episode has `source` `direct`, `ship_records`, `briefing` or `reflection`** (the `MemorySource` members other than `secondhand` and `unknown`, `types.py:517-524`); any other label reads `unrecognised_label`.
  - *A message episode carries `source="direct"`*: the three DM writers store `source="direct"` with channel `dm` (`session.py:181-188`, `reply_pipeline.py:2647-2653`, `turn_promotion.py:1615-1620`). "Direct" there means the agent received a message, not that it saw the fact. Under the decided wording a message would count, against "who sends a correction never counts". **An episode on the `dm`, `ward_room` or `chat` channel, or with trigger type `direct_message`, reads `message`.**
  - *A Captain correction already counts under the wording*: `feedback.py:272-274` and `:434-436` store Captain corrections (channel `feedback`, trigger types `human_correction`, `human_feedback`, trigger agent `captain`) with a source that is not secondhand. Without a rule for them the Captain's question would be answered "yes" for corrections by default. **An episode with trigger agent `captain` on the `dm` or `feedback` channel reads `captain_not_counted` unless the Captain's field is true (R4).**
  - The channel is required, not the trigger agent alone: `cognitive_agent.py:13224-13228` stores an action episode whose trigger agent is the intent's `params["from"]`, so `captain` there is not authenticated. Channel `dm` is written at three literal sites and `feedback` at two (Absence A3).
- **R3. One log for settlements, refusals and shadow verdicts: the hash-chained `EventLog`, not the belief shadow ledger.** One row per settle call the tool reaches with a held entry and a mode other than off: category `belief_revision`, event `held_conflict_settle` (module constants), written by `RetractionRule.record` through `EventLog.log(category, event, agent_id, ..., detail=, data=)` (`event_log.py:624-636`). Evidence for the choice:
  - No schema change: the shadow ledger needs a version-2 file (S2a R4); `EventLog` takes a new pair with no migration. Its pair census (`test_ad1195_eventlog_pair_freeze.py:88-123`) takes one new row (section 6, Section 7).
  - Who reads it: the Captain, with `/log belief_revision` in the shell (`commands_introspection.py:95-101`, last 20 rows; `panels.py:476-500` shows the detail cut to 60 characters, so the detail is at most about 40); agents granted `event_log_query`, which is registered for engineering, science and security (`communication.py:63-75`), through governed queries that return the data (`event_log.py:967-1013`); and every agent's proactive context, which lists the category and event of the ten newest rows, not their agent or data (`proactive.py:2337-2349`).
  - Retention and bound: `EventLogConfig.retention_days = 7` and `max_rows = 100_000` (`config_models/core.py:146-150`), pruned by `runtime.py:4227-4231`. Long enough for a Ship Trial; S4 or a later slice can move rows elsewhere if a longer record is needed. A row carries at most 16 sources cut to 96 characters, and its JSON, measured as the governed query measures a row (`event_log.py:319-327`: UTF-8, no ASCII escaping), is kept at most `MAX_ROW_BYTES` (3,840) by blanking the last source texts first, under the 4,096-byte cut (`event_log.py:36`, `:330-349`) that otherwise replaces the whole data with `{"_truncated": true}` (review round 1, finding 4: characters were bounded, bytes were not). The measure is of the row as the reader hands it on: each value through the public `bounded_json_payload` (`event_log.py:269-271`), the redaction and 512-character string cap `query_governed` applies to the data before its byte cap (`:1047`, `:285`, `:140-147`, `:1061`) (review round 2, finding 3: redaction can lengthen a text). The row test reads it back through `query_governed`.
  - **AD-541's recall cross-check is not changed** (review round 2, section 21, R2-D): it marks an episode verified when the agent's newest persisted row other than an `intended_actions` row (BF-934; `limit=1`, `cognitive_agent.py:12527-12541`) lies within 120 s of it, whatever the row records, and every tool call the executor wires writes such rows (`tool_started`, `tool_invoked`, `executor.py:1422-1426`, `:1326-1332`); a settle call adds nothing of a different kind.
  - What a row carries: the agent id (column), the conflict id, the mode, the side kept, the outcome (`settled` or `refused`), the judgement (`counted`, `no_counted_source` or `not_judged`), the count of counted sources, and each source as given (cut), with its kind and reason. **No claim value and no topic**: the readers above include other agents (rule n). The entry itself keeps the full source ids (S1's `settled_source_ids`).
  - A failed write is log-and-degrade: the outcome stands. After a settlement the tool says the row was not written and the entry keeps the sources; after a refusal it says only that the refusal was not written (nothing keeps a refused call's sources).
- **R4. The Captain's question becomes one boolean, `belief_revision.captain_counts_as_source: bool = False`, read by the rule.** Evidence of how his message is recorded today: a Captain direct message leaves an episode in the agent's own memory, written by the runtime's DM paths with channel `dm`, trigger type `direct_message`, trigger agent `captain` and `source="direct"` (the three sites in R2); a Captain correction leaves one on channel `feedback` (`feedback.py:272-274`). A relayed or attributed correction ("the Captain says ...") is a Ward Room post or another agent's message: its episode's trigger agent is that agent (`ward_room/threads.py:688`, `ward_room/messages.py:377`), so it reads `message` whatever the field says. **The Captain's message is cited as its episode** (`episode:<id>`), not as an event id: the episode is the record the agent holds; no EventLog row is needed. The field is the smallest shape: one value the Captain sets with no code change. The comment's recommendation ("yes, as an event id") is carried as "yes, as the episode of his message" (section 19). **Such an episode is Captain-labelled, not authenticated** (review round 1, finding 5): the runtime writes `trigger_agent="captain"` itself (`reply_pipeline.py:2650-2652`) for whatever reached the chat route, which carries no authentication dependency (section 19, item d). The code, the tool text and the field description say "Captain-labelled" or "labelled as the Captain's", never "from the Captain".
- **R5. The rule checks kind, existence and the agent's right to read; it does not check relevance.** A cited row or record may say nothing about the claim. The module docstring, the tool text and the trackers say so. S4's independent reader is the place for relevance.
- **R6. Records under `notebooks/` read `notebook` and do not count.** A notebook entry records what a crew member wrote (the author is the sender); S2a's entries cite both agents' notebook paths (S2a section 3, "Claims"), so without this rule an agent could adopt the other claim by citing the other agent's own note. Other records (manuals, logs, reports, the Captain's log) count when the agent may read them. **The identity judged is the file, not the spelling** (review round 1, finding 1): `RecordsStore` resolves a path through the filesystem (`_safe_path`, `records_store.py:1923-1934`), so on Windows `Notebooks/...`, `notebooks./...` and an 8.3 name reach the same file, and a link can reach it from anywhere in the tree. The rule takes the path itself under the public `RecordsStore.repo_path` (`:724-726`) through `os.path.realpath` (what `Path.resolve` calls; the method name holds a substring section 4 keeps out of new source), following links; a file whose first directory under the tree is the same directory as `<repo_path>/notebooks` (compared by device and file id, `os.path.samestat`) reads `notebook`, so a directory spelled `NoteBooks` on disk is the notebook directory on a case-folding filesystem and another directory on a case-sensitive one (review round 2, finding 1: `realpath` keeps the spelling on disk, so a string comparison was case-sensitive). It then reads the record by its canonical relative path. The identity is the path: a copy or a hard link of a notebook file under another directory is judged as that file (content provenance is outside R6). No public `RecordsStore` method returns a canonical identity (`read_entry` returns the path as given, `:1567`; Absence A10), and `records_store.py` is outside this slice's files, so a new accessor is rejected for now ("considered, deferred": a `canonical_entry_path` on the store, shared with `_safe_path`).
- **R7. Where the tool sits in the existing tables.** Not in `PLAN_MODE_TOOL_IDS` (`agent_mode.py:68-86`): it writes, so plan mode withholds it by omission. Not in the effect table (`effect_tiers.py:29-48`): a tool the table does not list is critical (`:51-59`), so agent work does not call it directly. In `_GATED_TOOL_IDS` (`agentic_dispatch.py:152-160`) with its own offer block checked at WRITE, as `publish_finding` is (`:3734-3743`): a raw Captain grant cannot route around the department and rank gate. Registered for the six crew departments with write for every rank. The executor and the registry invoke at READ by default (`executor.py:843`, `registry.py:370`), and `ToolContext.invoke` reaches the tool with no offer (`tools/context.py:131`), so the offer's WRITE check alone would not hold (review round 1, finding 2): the tool itself refuses a call whose stamped `context["permission"]` (`registry.py:500`) is not write or full, as `standing_interest` does (`standing_interest_tool.py:142`, `:159`).

## 1. Interface (named first): what S2b2, S3 and S4 call, so their contracts need no change to S2b1

| Caller (later slice) | Call | Returns | Errors |
|---|---|---|---|
| S2b2 (hold and list actions) | `BeliefConflictsTool` gains actions; `input_schema["properties"]["action"]["enum"]` grows from `["settle"]` | | |
| S4 (settlement by record or reader) | `await rule.judge(agent_id, own_ids, source_ids) -> Judgement` | `Judgement(verdicts: tuple[SourceVerdict, ...], judged=True)`; `.counted` (int), `.label` | a lookup that raises gives `Reason.LOOKUP_FAILED` for its source |
| S4 (a StateProvider read) | adds `state:` to `classify` and a branch in `RetractionRule._reason` | a new `SourceKind` member and `Reason` values | S4 changes this module by design; `Judgement`, the row and the tool need no change |
| S4 (log its own settlement) | `await rule.record(*, agent_id, conflict_id, kept, outcome, judgement) -> bool` | True when the EventLog returned a row id | catches `Exception`; False |
| S4, S2b2 (no judgement) | `not_judged(source_ids) -> Judgement` | each source with its kind and `NOT_JUDGED` | |
| S3 (alert hold) | nothing from S2b1: S3 reads S1's `entry.state` and the report of the scan that raised the alert (S2a's `HeldReport.divergence_key`, that scan's full alert key, and `HeldReport.unchanged`) | | |
| Readers of the log | category `SETTLEMENT_CATEGORY` (`"belief_revision"`), event `SETTLEMENT_EVENT` (`"held_conflict_settle"`) | row data keys: `conflict_id`, `mode`, `kept`, `outcome`, `judgement`, `counted`, `sources` (a source text `""` did not fit `MAX_ROW_BYTES`; its kind and reason are kept) | AD-541's cross-check takes the agent's newest persisted row other than an `intended_actions` row, a settlement row as much as any tool call's `tool_started` or `tool_invoked` row, as corroboration of an episode within 120 s of it (section 21, R2-D; section 22, R3-2) |

**What S2b1 needs from S1 and S2a that they do not give: nothing.** It calls S1's `HeldConflicts.get`, `settle`, `ConflictState`, `ClaimSide`, `MAX_CONFLICT_ID_CHARS`, `MAX_SOURCE_IDS`, `MAX_SOURCE_ID_CHARS` (S1 section 1, module constants `:147-158` of S1's block) and, in tests, S2a's `DivergenceConflicts` (S2a section 1). It amends the text of S2a's field description (section 6, P-C1), which is a SEARCH on S2a's REPLACE, not a change to S2a's contract. **No S1 or S2a amendment.**

## 2. Problem

After S2a an agent's working memory holds the conflict of each AD-554 divergence it is part of, and the agent is shown it (S2a section 3). Nothing lets the agent settle it, and nothing stops the failure #2075 records: an agent adopting the other claim on a correction with no source (#2075 "Observed behaviour"; `docs/research/crew-belief-consistency.md:83`, `:199`). S1's `settle` judges nothing (S1 block `:444-464`: "this judges none of them"). The decided rule needs a judge for each source kind, a mode for a trial before it is enforced, and a record of each settlement with its sources.

## 3. Solution (the decision; its conditions are stated here and in the two module docstrings only)

- **The rule.** New module `cognitive/retraction_rule.py`: `classify`, `SourceKind`, `Reason`, `SourceVerdict`, `Judgement`, `not_judged` and `RetractionRule` (`judge`, `record`). Its conditions (modes, sources, episodes, records, events, lookups, the row) are stated once, in its module docstring.
- **The tool.** New module `tools/belief_conflicts_tool.py`: `BeliefConflictsTool` (`belief_conflicts`, action `settle`) and `register_belief_conflicts_tool`. Its conditions (the calling agent, the inputs, the refusals) are in its module docstring and the method docstrings.
- **Modes** (`belief_revision.retraction_rule: Literal["off", "shadow", "enforce"] = "off"`, the precedent `emergence.py:188`): off, the tool settles nothing (it reads no working memory); shadow, the settlement applies and the row records the judgement; enforce, adopting the other claim with no counted source is refused and the entry stays held. Keeping one's own claim is not judged.
- **The Captain field** (`belief_revision.captain_counts_as_source: bool = False`, R4).
- **Registration.** `runtime.py`, right after the AD-1426 S4 registration and before Phase 8 (`runtime.py:3785-3801`): the tool is registered while `open_conflicts_enabled` is true, with a rule built from the runtime's episodic memory, records store, records reader (`oracle_service.records_reader_for`, `:142-162`) and event log. Start order: the event log starts in `boot_infrastructure` (`runtime.py:2902-2904`, `infrastructure.py:80`), the records store is set at `runtime.py:3119`, the tool registry at `:3503`, the ontology at `:3581`, all before `:3785`. The executor offers the tool from its own block (R7). A call before registration finds no tool: `check_and_invoke` answers "Tool 'belief_conflicts' not found" (T13).
- **Bounds.** At most 16 sources (S1's `MAX_SOURCE_IDS`), each at most 256 characters, refused above. One `get_by_ids` call for all episode sources; one `read_entry` per record source whose path resolves to a file in the tree outside `notebooks/`; one `get_event_chain(n, max_depth=1)` per well-formed event source (the source table counts them: 1, 2 and 3 for 31 sources; Oracle: pending). The row's JSON is at most `MAX_ROW_BYTES` bytes as the governed query shows (redacts) and measures it.
- **Permission.** The tool refuses (`NO_WRITE`) a call whose `context["permission"]` is not write or full, before the off mode and before any working memory is read (R7). The tool text measures at most 801 characters, 200.25 estimated tokens at `len / 4`, under the 260 its test pins (section 21, probe R2-P1: enforce with the Captain field true).
- **Failure.** Each lookup is log-and-degrade to "counts nothing", the identity of a record's first directory and of the notebooks directory included (`lookup_failed`; a notebooks directory that does not exist holds no file, R3-1). A judgement that raises leaves the entry as it was (`UNAVAILABLE`). A row that cannot be written leaves the outcome, and the notice promises only what holds (R3).
- **The corroboration reader** is not changed (section 21, R2-D; Section 6b records why).
- **Privacy (rule n).** The agent is `context["agent_id"]`, set by `ToolRegistry.check_and_invoke` (`registry.py:495-501`); the parameters name no agent, and the tool reads the working memory of that agent alone (`self._agents.get(agent_id)`). The tool reads no settlement row. An episode counts only from the agent's own memory (its `agent_ids` hold the agent's slot or sovereign id; another agent's episode reads `not_found`, the same as a missing one). A record counts only when the agent's records reader may read it (`read_entry` and `record_is_readable`, as `read_record` reads, `read_record_tool.py:307-333`); one it may not read reads `not_found`, as a missing one does. The rows are readable by the readers R3 lists.
- **Persisted data (rule j).** No new stored format and no migration. The settled entry is S1's record in the AD-573 blob (`kept`, `settled_source_ids`; T17). Rows are EventLog rows in a new category; a warm boot leaves them as they are, and an older build reads them as rows of a category it does not write (its `/log` and governed query show them; nothing in it acts on them).
- **Every flag off (rule k).** `open_conflicts_enabled` false: `register_belief_conflicts_tool` returns False and registers nothing; the dispatch block finds no tool and offers nothing (T13's `before` turn: `tools == []`), so every existing caller is as at the base. The two new fields change no path while the tool is not registered.
- **Size.** About 1,480 lines: the three new files measure 374, 255 and 787 lines in the oracle tree after review round 3 (round 2: 360, 255 and 722; the earlier "about 1,065" undercounted them). S2b is already cut (R1). Not cut further after rounds 2 and 3: every repair sits in the two new modules and the new test file, and round 2 removed the one edit outside them that round 1 added (Section 6b). The test file carries the stores harness (a real EpisodicMemory, RecordsStore and EventLog), the executor harness of AD-1426 S4 (`test_ad1426_s4_corroboration_tool.py:159-177`) and a real runtime start (as `:247-281`). Where to cut further if it must be smaller: move the `event:` kind to S2b2 (about 30 lines). Not recommended: an event id is one of the decided source kinds, and the shadow trial would then mis-read every event citation as `unclassified`.

**Rejected:**
- A settle action without the rule, and hold or list before settle (R1).
- The belief shadow ledger as the log (S2a R4; R3).
- A separate settlement store: a new store with its own retention and census, for rows `EventLog` already holds hash-chained.
- Judging relevance (R5).
- An event id for the Captain's message (R4).
- A row that carries the claim values or the topic (other agents read rows, R3).
- `retraction_rule` defaulting to shadow: every default is off (the Captain arms).

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2075.`. Subjects follow `#2075: <text> (Refs #2075)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for settling held belief conflicts under the retraction rule`. Path: `prompts/ad-1427-s2b1-settle-tool-and-retraction-rule.md`.
2. **Apply** section 6, Sections 1 to 7, then run section 7's commands.
3. **Review** (section 10).
4. **Commits.**
   - **Code.** Text: `A crew member settles a held belief conflict through a crew tool, under a retraction rule that is off by default`. Paths (13):
     - `src/probos/cognitive/retraction_rule.py` (new)
     - `src/probos/tools/belief_conflicts_tool.py` (new)
     - `src/probos/runtime.py`
     - `src/probos/cognitive/agentic_dispatch.py`
     - `src/probos/config_models/knowledge.py`
     - `docs/development/config-profiles.yaml`
     - `docs/development/config-reference.md` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py`)
     - `docs/development/config-facade-baseline.yaml` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline`)
     - `tests/test_ad1427_s2b1_settle_and_retraction_rule.py` (new)
     - `tests/test_ad1270e1_config_facade.py`
     - `tests/test_ad1152_agentic_correlation.py`
     - `tests/test_ad1195_eventlog_pair_freeze.py`
     - `tests/test_ad1156_plan_execute_mode.py` (Section 6a; Revision note O1)
     - (one more only if a census finds a pin to update; report it)
   - **Trackers.** Text: `Trackers: settling held belief conflicts`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py` after Section 8, then `--check`).
5. **Gate** (section 9), then the PR (section 11).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (retired, abandoned, withdrawn, superseded, deferred, postponed, closed, shipped, staged, landed, open), in any case, as a word. The flag's name `open_conflicts_enabled` may appear (S2a section 4: `_` is a word character, so `\bOPEN\b` does not match). New source and test text avoids the three substrings: the code says "tag", never the word for a leading string part, and it reads the sovereign id with `getattr(agent, "sovereign_id", None) or agent_id` (the semantics of `episodic.py:473-479`) because that helper's name holds a rejected substring. The oracle greps both new files and the new test (section 18). The test file uses no `pytest.fixture` decorator.

## 5. Application: may and may not

- **May:** apply the blocks of section 6; run the two regenerators named in section 4, the focused command, the preflight, the mutation reruns of section 7 if a file differs, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `config/system.yaml`, S1's and S2a's new files (`open_conflicts.py`, `divergence_conflicts.py`), `agent_working_memory.py`, `event_log.py`, `episodic.py`, `records_store.py`, `belief_shadow*.py`, `agent_mode.py`, `effect_tiers.py`, `ui/`, `tests/bf934_world.py` (imported, not changed), `cognitive_agent.py` (round 1's P-A1 is dropped, Section 6b), or any file not in section 4. Do not read or write `%LOCALAPPDATA%\ProbOS\data`. Do not arm a flag anywhere. Do not run the broad gate except as section 9 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once (six of them anchor on S1's or S2a's REPLACE text: if S2a's oracle revised that text, report the revised text);
  - a focused test red outside the new file;
  - a red preflight check that its regenerator does not clear;
  - a census in `config-profiles.yaml` that `check_config_profiles.py --check` measures differently from P-C2 (report the measured numbers);
  - `test_resolved_pairs_are_frozen` red after P-E1 (it would mean the census reads the write differently);
  - a new file other than its fenced block;
  - a mutant marked killed below that survives.

## 6. Implementation

### Section 1: the rule (`src/probos/cognitive/retraction_rule.py`, new file, full text)

```python
"""AD-1427 S2b1 (#2075): the retraction rule and the settlement log for held belief conflicts.

The crew tool ``belief_conflicts`` (``tools/belief_conflicts_tool.py``) settles a conflict held in an agent's
working memory (AD-1427 S1). ``RetractionRule.judge`` decides, source by source, whether each source cited for
adopting the other claim counts, and ``RetractionRule.record`` writes one EventLog row for each settle call the tool
makes with a held entry while the rule is not off. The rule checks that a source is of a counted kind, exists and
is the agent's to read; it does not check that the source supports the claim.

The conditions, stated here once:

- **Modes** (``belief_revision.retraction_rule``). ``off``: the tool settles nothing. ``shadow``: a settlement
  applies whatever the judgement, and its row records the judgement. ``enforce``: adopting the other claim with no
  counted source is refused, the entry stays held, and the row records the refusal. Keeping one's own claim is not
  judged in either mode.
- **A source** is a string that starts with a tag: ``episode:<id>``, ``record:<path>`` or ``event:<row id>``. Any
  other string reads ``unclassified``; a tag with nothing after it reads ``malformed``. Neither counts.
- **An episode** counts when ``EpisodicMemory.get_by_ids(..., for_evidence=True)`` returns it, its ``agent_ids``
  hold one of the calling agent's ids, it has no message anchor and its ``source`` label is ``direct``,
  ``ship_records``, ``briefing`` or ``reflection``. An episode with trigger agent ``captain`` on the ``dm`` or
  ``feedback`` channel is Captain-labelled: the runtime wrote that label, and no check authenticates the sender. It
  counts while ``captain_counts`` is true and reads ``captain_not_counted`` otherwise. Any other episode on the
  ``dm``, ``ward_room`` or ``chat`` channel, or with trigger type ``direct_message``, records who said something,
  and reads ``message``. A ``secondhand`` label reads ``secondhand``, ``unknown`` reads ``no_source_recorded`` and
  any other label ``unrecognised_label``. An episode of another agent reads ``not_found``, as a missing one does.
- **A record** is judged by the file its path reaches. A path that starts with ``/`` or holds ``:`` (a backslash
  read as ``/``) reads ``not_found``. Otherwise the path is taken under ``RecordsStore.repo_path`` through
  ``os.path.realpath``, following links, and reads ``not_found`` when it reaches no file or a file outside that
  tree. A file whose first directory under the tree is the directory ``notebooks`` names there reads ``notebook``
  (a notebook entry records what a crew member wrote), whatever spelling the given path used: the two directories
  are compared by device and file id (``os.path.samestat``), so on a case-folding filesystem ``NoteBooks`` is that
  directory and on a case-sensitive one it is another. The identity is the path, not the content: a copy or a hard
  link of a notebook file under another directory is judged as that other file. A failure to read either
  directory's identity, other than a notebooks directory that does not exist, reads ``lookup_failed`` and is
  logged at WARNING. Otherwise the record counts when
  ``RecordsStore.read_entry`` returns it, read by its canonical path relative to the tree, to the agent's records
  reader, and ``record_is_readable`` admits its frontmatter. A record the agent may not read reads ``not_found``,
  as a missing one does. A reader that cannot be named, or that names the unrestricted reader, reads as the
  anonymous reader.
- **An event** counts when an EventLog row has that id and the row is not a settlement row (``settlement_row``).
- **A lookup** that is not wired reads ``lookup_unavailable``; one that raises reads ``lookup_failed`` and is logged
  at WARNING. Neither counts.
- **The row** (category ``SETTLEMENT_CATEGORY``, event ``SETTLEMENT_EVENT``) carries the agent id, the conflict id,
  the mode, the side kept, the outcome, the judgement, the number of counted sources and each source as given, cut
  to ``MAX_LOGGED_ID_CHARS`` characters, with its kind and reason. It is measured as the governed query hands it
  on: each value through ``bounded_json_payload`` (that query's redaction and string cap), then as UTF-8 JSON. While
  that measure exceeds ``MAX_ROW_BYTES``, the text of the last source still shown is replaced by ``""``; every
  source keeps its kind and reason. It carries no claim value and no topic. A row that cannot be written is logged
  at WARNING and the outcome stands.
- **Readers of the row.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
  recalled episode verified when the agent's newest EventLog row other than an ``intended_actions`` row lies within
  120 s of it, whatever that row records: this row and the executor's ``tool_started`` and ``tool_invoked`` rows of
  any tool call alike. This module does not change that reader.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.knowledge.records_store import record_is_readable
from probos.substrate.event_log import bounded_json_payload
from probos.types import MemorySource, normalize_episode_source

if TYPE_CHECKING:
    from probos.cognitive.episodic import EpisodicMemory
    from probos.knowledge.records_store import RecordsStore
    from probos.substrate.event_log import EventLog

logger = logging.getLogger(__name__)

SETTLEMENT_CATEGORY = "belief_revision"
SETTLEMENT_EVENT = "held_conflict_settle"
MODES = ("off", "shadow", "enforce")
MAX_LOGGED_ID_CHARS = 96
MAX_ROW_BYTES = 3_840  # the governed query keeps a row whole up to 4,096 bytes (event_log.py:36); 256 for the log's columns
NOTEBOOKS_DIR = "notebooks"  # RecordsStore.write_notebook writes notebooks/{callsign}/{topic_slug}.md
EPISODE_TAG = "episode:"
RECORD_TAG = "record:"
EVENT_TAG = "event:"
_COUNTED_LABELS = frozenset({
    MemorySource.DIRECT.value, MemorySource.SHIP_RECORDS.value, MemorySource.BRIEFING.value,
    MemorySource.REFLECTION.value,
})
_CAPTAIN_CHANNELS = frozenset({"dm", "feedback"})
_MESSAGE_CHANNELS = frozenset({"dm", "ward_room", "chat"})
_UNRESTRICTED_READER = "captain"  # records_store._UNRESTRICTED_READER: read_entry applies no gate to it
_MAX_EVENT_DIGITS = 18


class SourceKind(StrEnum):
    EPISODE = "episode"
    RECORD = "record"
    EVENT = "event"
    UNCLASSIFIED = "unclassified"


class Reason(StrEnum):
    COUNTED = "counted"
    NOT_FOUND = "not_found"
    SECONDHAND = "secondhand"
    NO_SOURCE_RECORDED = "no_source_recorded"
    UNRECOGNISED_LABEL = "unrecognised_label"
    MESSAGE = "message"
    CAPTAIN_NOT_COUNTED = "captain_not_counted"
    NOTEBOOK = "notebook"
    SETTLEMENT_ROW = "settlement_row"
    MALFORMED = "malformed"
    UNCLASSIFIED = "unclassified"
    LOOKUP_UNAVAILABLE = "lookup_unavailable"
    LOOKUP_FAILED = "lookup_failed"
    NOT_JUDGED = "not_judged"


@dataclass(frozen=True)
class SourceVerdict:
    """One source as given, its kind and the reason it counts or does not."""

    source_id: str
    kind: SourceKind
    reason: Reason


@dataclass(frozen=True)
class Judgement:
    """The verdict of each source, in the order given; ``judged`` is False when the rule looked none up."""

    verdicts: tuple[SourceVerdict, ...] = ()
    judged: bool = True

    @property
    def counted(self) -> int:
        return sum(1 for verdict in self.verdicts if verdict.reason is Reason.COUNTED)

    @property
    def label(self) -> str:
        if not self.judged:
            return "not_judged"
        return "counted" if self.counted else "no_counted_source"


def classify(source_id: str) -> tuple[SourceKind, str]:
    """The kind a source's tag names and the text after the tag, stripped; ``UNCLASSIFIED`` and the source itself
    when it starts with no known tag."""
    for kind, tag in ((SourceKind.EPISODE, EPISODE_TAG), (SourceKind.RECORD, RECORD_TAG), (SourceKind.EVENT, EVENT_TAG)):
        if source_id.startswith(tag):
            return kind, source_id[len(tag):].strip()
    return SourceKind.UNCLASSIFIED, source_id


def not_judged(source_ids: Iterable[str]) -> Judgement:
    """A judgement that looked nothing up: each source with its kind and ``NOT_JUDGED``."""
    return Judgement(
        tuple(SourceVerdict(source_id, classify(source_id)[0], Reason.NOT_JUDGED) for source_id in source_ids),
        judged=False,
    )


def _row_bytes(agent_id: str, detail: str, data: Mapping[str, Any]) -> int:
    """The UTF-8 bytes of the row's JSON as the governed query hands it on: each value through
    ``bounded_json_payload`` (``event_log.py:269-271``: the redaction and string cap ``query_governed`` applies before
    its byte cap), then measured as that query measures a row (``event_log.py:319-327``: sorted keys, no ASCII
    escaping, compact), less the columns the event log adds (id, timestamp and four empty ones)."""
    row = {"agent_id": agent_id, "category": SETTLEMENT_CATEGORY, "data": data, "detail": detail, "event": SETTLEMENT_EVENT}
    shown = {key: bounded_json_payload(value)[0] for key, value in row.items()}
    text = json.dumps(shown, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return len(text.encode("utf-8", "surrogatepass"))


def _in_notebooks(target: Path, root: Path) -> bool:
    """True when the first directory of ``target`` under ``root`` is the directory ``root / NOTEBOOKS_DIR`` names,
    compared by device and file id. Both paths are canonical (``realpath``), so no link lies between them. A notebooks
    directory that does not exist (``FileNotFoundError``, ``NotADirectoryError``) holds no file; any other failure to
    read either identity raises ``OSError`` for the caller to read as a failed lookup."""
    parts = target.relative_to(root).parts
    if len(parts) < 2:
        return False
    first = os.stat(root / parts[0])  # target lies under it, so any OSError here is a failed lookup
    try:
        notebooks = os.stat(root / NOTEBOOKS_DIR)
    except (FileNotFoundError, NotADirectoryError):  # no notebooks directory under the tree: no file is in it
        return False
    return os.path.samestat(first, notebooks)


def _episode_reason(episode: Any, own_ids: frozenset[str], captain_counts: bool) -> Reason:
    """The module docstring's "An episode", for an episode ``get_by_ids`` returned."""
    if own_ids.isdisjoint(getattr(episode, "agent_ids", None) or ()):
        return Reason.NOT_FOUND
    anchors = getattr(episode, "anchors", None)
    channel = getattr(anchors, "channel", "")
    trigger_type = getattr(anchors, "trigger_type", "")
    if channel in _CAPTAIN_CHANNELS and getattr(anchors, "trigger_agent", "") == "captain":
        return Reason.COUNTED if captain_counts else Reason.CAPTAIN_NOT_COUNTED
    if channel in _MESSAGE_CHANNELS or trigger_type == "direct_message":
        return Reason.MESSAGE
    label = normalize_episode_source(getattr(episode, "source", None))
    if label == MemorySource.SECONDHAND.value:
        return Reason.SECONDHAND
    if label == MemorySource.UNKNOWN.value:
        return Reason.NO_SOURCE_RECORDED
    return Reason.COUNTED if label in _COUNTED_LABELS else Reason.UNRECOGNISED_LABEL


class RetractionRule:
    """Judges the sources of a settlement and records it; the module docstring states the conditions."""

    def __init__(
        self,
        *,
        mode: str,
        captain_counts: bool,
        episodic_memory: EpisodicMemory | None,
        records_store: RecordsStore | None,
        reader: Callable[[str], tuple[str, str]] | None,
        event_log: EventLog | None,
    ) -> None:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {', '.join(MODES)}")
        self.mode = mode
        self.captain_counts = captain_counts is True
        self._episodes = episodic_memory
        self._records = records_store
        self._reader = reader
        self._event_log = event_log

    async def judge(self, agent_id: str, own_ids: Iterable[str], source_ids: Iterable[str]) -> Judgement:
        """Each source's verdict, in the order given. ``own_ids`` are the ids the agent's episodes may carry."""
        own = frozenset(item for item in own_ids if isinstance(item, str) and item)
        classified = [(source_id, *classify(source_id)) for source_id in source_ids]
        found = await self._fetch_episodes([body for _, kind, body in classified if kind is SourceKind.EPISODE and body])
        verdicts = [
            SourceVerdict(source_id, kind, await self._reason(agent_id, own, kind, body, found))
            for source_id, kind, body in classified
        ]
        return Judgement(tuple(verdicts))

    async def _fetch_episodes(self, ids: list[str]) -> Mapping[str, Any] | None:
        """One ``get_by_ids`` call for every episode source; None when it raised."""
        if not ids or self._episodes is None:
            return {}
        try:
            episodes = await self._episodes.get_by_ids(list(dict.fromkeys(ids)), for_evidence=True)
            return {episode.id: episode for episode in episodes}
        except Exception:
            logger.warning("AD-1427: the episode lookup for a settlement failed", exc_info=True)
            return None

    async def _reason(
        self, agent_id: str, own: frozenset[str], kind: SourceKind, body: str, found: Mapping[str, Any] | None,
    ) -> Reason:
        if kind is SourceKind.UNCLASSIFIED:
            return Reason.UNCLASSIFIED
        if not body:
            return Reason.MALFORMED
        if kind is SourceKind.EPISODE:
            if self._episodes is None:
                return Reason.LOOKUP_UNAVAILABLE
            if found is None:
                return Reason.LOOKUP_FAILED
            episode = found.get(body)
            if episode is None:
                return Reason.NOT_FOUND
            try:
                return _episode_reason(episode, own, self.captain_counts)
            except Exception:
                logger.warning("AD-1427: episode %s could not be judged", body[:MAX_LOGGED_ID_CHARS], exc_info=True)
                return Reason.LOOKUP_FAILED
        if kind is SourceKind.RECORD:
            return await self._record_reason(agent_id, body)
        return await self._event_reason(body)

    def _reader_for(self, agent_id: str) -> tuple[str, str]:
        """The agent's records reader, or the anonymous reader ("", "") (the module docstring's "A record")."""
        try:
            reader = self._reader(agent_id) if self._reader is not None else None
        except Exception:
            logger.warning("AD-1427: no records reader for agent %s", agent_id[:64], exc_info=True)
            reader = None
        if (
            type(reader) is not tuple or len(reader) != 2 or not all(type(part) is str for part in reader)
            or reader[0] == _UNRESTRICTED_READER
        ):
            return "", ""
        return reader[0], reader[1]

    async def _record_reason(self, agent_id: str, body: str) -> Reason:
        if self._records is None:
            return Reason.LOOKUP_UNAVAILABLE
        path = body.replace("\\", "/")
        if path.startswith("/") or ":" in path:
            return Reason.NOT_FOUND
        try:
            root = Path(os.path.realpath(self._records.repo_path))
        except Exception:
            logger.warning("AD-1427: the records tree could not be located for a settlement", exc_info=True)
            return Reason.LOOKUP_FAILED
        try:
            target = Path(os.path.realpath(root / path))  # links followed; on Windows case, trailing dots, 8.3 names folded
        except (OSError, RuntimeError, ValueError):  # a name the filesystem refuses (a NUL), a link loop
            return Reason.NOT_FOUND
        if not target.is_relative_to(root) or not target.is_file():
            return Reason.NOT_FOUND
        canonical = target.relative_to(root).as_posix()
        try:
            in_notebooks = _in_notebooks(target, root)
        except OSError:
            logger.warning(
                "AD-1427: whether record %s is a notebook could not be read for a settlement",
                canonical[:MAX_LOGGED_ID_CHARS], exc_info=True,
            )
            return Reason.LOOKUP_FAILED
        if in_notebooks:
            return Reason.NOTEBOOK
        reader_id, department = self._reader_for(agent_id)
        try:
            entry = await self._records.read_entry(canonical, reader_id, department)
        except Exception:
            logger.warning("AD-1427: record %s could not be read for a settlement", canonical[:MAX_LOGGED_ID_CHARS], exc_info=True)
            return Reason.LOOKUP_FAILED
        frontmatter = entry.get("frontmatter") if type(entry) is dict else None
        if not isinstance(frontmatter, dict) or not record_is_readable(
            frontmatter, scope="fleet", reader_id=reader_id, reader_department=department,
        ):
            return Reason.NOT_FOUND
        return Reason.COUNTED

    async def _event_reason(self, body: str) -> Reason:
        if self._event_log is None:
            return Reason.LOOKUP_UNAVAILABLE
        if not (body.isascii() and body.isdigit()) or len(body) > _MAX_EVENT_DIGITS:
            return Reason.MALFORMED
        try:
            rows = await self._event_log.get_event_chain(int(body), max_depth=1)
        except Exception:
            logger.warning("AD-1427: event %s could not be read for a settlement", body, exc_info=True)
            return Reason.LOOKUP_FAILED
        if not rows:
            return Reason.NOT_FOUND
        return Reason.SETTLEMENT_ROW if rows[-1].get("category") == SETTLEMENT_CATEGORY else Reason.COUNTED

    async def record(self, *, agent_id: str, conflict_id: str, kept: str, outcome: str, judgement: Judgement) -> bool:
        """Write the settlement row (the module docstring's "The row"). True when the EventLog returned a row id."""
        if self._event_log is None:
            return False
        sources = [
            [verdict.source_id[:MAX_LOGGED_ID_CHARS], verdict.kind.value, verdict.reason.value]
            for verdict in judgement.verdicts
        ]
        data = {
            "conflict_id": conflict_id,
            "mode": self.mode,
            "kept": kept,
            "outcome": outcome,
            "judgement": judgement.label,
            "counted": judgement.counted,
            "sources": sources,
        }
        detail = f"{outcome} {kept} {judgement.label} {judgement.counted}/{len(judgement.verdicts)}"
        try:
            shown = len(sources)
            while shown and _row_bytes(agent_id, detail, data) > MAX_ROW_BYTES:
                shown -= 1
                sources[shown][0] = ""
            row = await self._event_log.log(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, agent_id, detail=detail, data=data)
        except Exception:
            logger.warning("AD-1427: the settlement row for %s was not written", conflict_id[:64], exc_info=True)
            return False
        return row is not None
```

### Section 2: the tool (`src/probos/tools/belief_conflicts_tool.py`, new file, full text)

```python
"""AD-1427 S2b1 (#2075): ``belief_conflicts``, the crew tool that settles a held belief conflict.

One action, ``settle``: the calling agent settles a conflict held in its own working memory (AD-1427 S1) in favour
of its own claim or of the other claim, citing sources. The agent is ``context["agent_id"]``, which
``ToolRegistry.check_and_invoke`` sets (``tools/registry.py:495-501``); the parameters name no agent, and the tool
reads the working memory of that agent alone and no settlement row. Settling changes that working memory, so a call
whose ``context["permission"]`` (the effective permission the registry stamps, ``registry.py:500``) is not write or
full is refused before any working memory is read, whatever the executor offered. Whether adopting the other claim needs a counted
source, how each source is judged and what is logged are the retraction rule's: the module docstring of
``cognitive/retraction_rule.py`` states the conditions. ``register_belief_conflicts_tool`` registers the tool while
``belief_revision.open_conflicts_enabled`` is true.
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.open_conflicts import (
    MAX_CONFLICT_ID_CHARS,
    MAX_SOURCE_ID_CHARS,
    MAX_SOURCE_IDS,
    ClaimSide,
    ConflictState,
)
from probos.cognitive.retraction_rule import Judgement, RetractionRule, not_judged
from probos.tools.protocol import ToolPermission, ToolResult, ToolType, refuse_undeclared_params

if TYPE_CHECKING:
    from probos.substrate.registry import AgentRegistry
    from probos.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

TOOL_ID = "belief_conflicts"
DEPARTMENTS = ("engineering", "science", "medical", "security", "operations", "bridge")
RANK_PERMISSIONS = {"ensign": "write", "lieutenant": "write", "commander": "write", "senior_officer": "write"}
_SHOWN_SOURCE_CHARS = 64  # a source as a refusal shows it
_WRITE_GRANTS = frozenset({ToolPermission.WRITE.value, ToolPermission.FULL.value})

# tools/protocol.py:95-103: "<tool id>_invalid:" marks the caller's input error, "<tool id> refused: " the policy's answer.
UNKNOWN_PARAMETER = f"{TOOL_ID}_invalid: this tool takes action, conflict_id, kept and sources; remove any other parameter."
INVALID_ACTION = f"{TOOL_ID}_invalid: action must be settle."
INVALID_ID = (
    f"{TOOL_ID}_invalid: conflict_id must be the id shown in brackets in your held belief conflicts "
    f"(1 to {MAX_CONFLICT_ID_CHARS} characters)."
)
INVALID_KEPT = f"{TOOL_ID}_invalid: kept must be own (keep your claim) or other (adopt the other claim)."
INVALID_SOURCES = (
    f"{TOOL_ID}_invalid: sources must be a list of at most {MAX_SOURCE_IDS} strings of at most "
    f"{MAX_SOURCE_ID_CHARS} characters each."
)
NOT_HELD = f"{TOOL_ID}_invalid: no conflict with that id is held in your working memory."
SETTLE_OFF = f"{TOOL_ID} refused: settling is not available while belief_revision.retraction_rule is off."
NO_COUNTED_SOURCE = (
    f"{TOOL_ID} refused: adopting the other claim needs at least one source that counts; the conflict stays held."
)
NO_WRITE = f"{TOOL_ID} refused: settling changes your working memory, and this call does not carry write access to this tool."
NO_AGENT = f"{TOOL_ID} could not run: the call named no agent, so no working memory could be read."
NO_MEMORY = f"{TOOL_ID} could not run: no working memory that can hold belief conflicts was found for you."
UNAVAILABLE = (
    f"{TOOL_ID} could not run: judging the sources failed (the error is in the vessel log); the conflict is as it was."
)
LOG_NOT_WRITTEN = "The settlement row was not written to the event log; the entry keeps the sources."
REFUSAL_NOT_LOGGED = "The refusal was not written to the event log."


def _elapsed(started: float) -> float:
    return (time.monotonic() - started) * 1000.0


def _sources(value: object) -> tuple[str, ...] | None:
    """Distinct stripped sources in the order given, blanks left out; None past the bounds or for a non-str."""
    if type(value) is not list or len(value) > MAX_SOURCE_IDS:
        return None
    found: list[str] = []
    for item in value:
        if type(item) is not str:
            return None
        text = item.strip()
        if len(text) > MAX_SOURCE_ID_CHARS:
            return None
        if text and text not in found:
            found.append(text)
    return tuple(found)


def _shown(judgement: Judgement) -> str:
    if not judgement.verdicts:
        return "Sources: none given."
    return "Sources: " + "; ".join(
        f"{verdict.source_id[:_SHOWN_SOURCE_CHARS]} -> {verdict.reason.value}" for verdict in judgement.verdicts
    ) + "."


class BeliefConflictsTool:
    """AD-1427 S2b1: settle a held belief conflict (module docstring). Satisfies the AD-423a ``Tool`` protocol
    structurally. ``agents`` is the runtime's agent registry; ``rule`` the retraction rule built from config."""

    def __init__(self, *, agents: AgentRegistry, rule: RetractionRule) -> None:
        self._agents = agents
        self._rule = rule

    @property
    def tool_id(self) -> str:
        return TOOL_ID

    @property
    def name(self) -> str:
        return "Belief Conflicts"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        messages = (
            "a direct message or correction labelled as the Captain's counts; any other direct message"
            if self._rule.captain_counts else "a direct message, one labelled as the Captain's included"
        )
        text = (
            "Settle a belief conflict held in your own working memory, listed under 'Held belief conflicts' with its "
            "id in brackets. action: settle. conflict_id: that id. kept: own keeps your claim, other adopts the other "
            f"claim. sources: at most {MAX_SOURCE_IDS}, each written episode:<id of one of your episodes>, "
            "record:<Ship's Records path> or event:<event log row id>. Who sent a correction is not a source: "
            f"{messages}, a Ward Room post, a chat message or a crew notebook entry does not count. A source that does "
            "not exist or is not yours to read does not count, and whether a source supports the claim is not checked."
        )
        if self._rule.mode == "enforce":
            return text + (
                " Adopting the other claim needs at least one source that counts, or the conflict stays held; "
                "keeping your own claim needs none."
            )
        if self._rule.mode == "shadow":
            return text + " The settlement applies, and how each source was judged is recorded with it."
        return text + " Settling is not available at present."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["action", "conflict_id", "kept"],
            "properties": {
                "action": {"type": "string", "enum": ["settle"]},
                "conflict_id": {
                    "type": "string", "minLength": 1, "maxLength": MAX_CONFLICT_ID_CHARS,
                    "description": "The id in brackets of a conflict held in your working memory.",
                },
                "kept": {"type": "string", "enum": ["own", "other"]},
                "sources": {
                    "type": "array", "maxItems": MAX_SOURCE_IDS,
                    "items": {"type": "string", "maxLength": MAX_SOURCE_ID_CHARS},
                    "description": "Each source as episode:<id>, record:<path> or event:<row id>.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "string", "description": "One line: the conflict settled and the number of sources recorded."}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        """One settle call. Each refusal returns before the working memory changes; the input checks, the agent and
        permission checks and the off mode return before any working memory is read."""
        started = time.monotonic()
        if refuse_undeclared_params(self, params) is not None:
            return ToolResult(error=UNKNOWN_PARAMETER, duration_ms=_elapsed(started))
        raw = params if type(params) is dict else {}
        if raw.get("action") != "settle":
            return ToolResult(error=INVALID_ACTION, duration_ms=_elapsed(started))
        requested = raw.get("conflict_id")
        if type(requested) is not str or not requested.strip() or len(requested.strip()) > MAX_CONFLICT_ID_CHARS:
            return ToolResult(error=INVALID_ID, duration_ms=_elapsed(started))
        kept = raw.get("kept")
        if type(kept) is not str or kept not in ("own", "other"):
            return ToolResult(error=INVALID_KEPT, duration_ms=_elapsed(started))
        sources = _sources(raw.get("sources", []))
        if sources is None:
            return ToolResult(error=INVALID_SOURCES, duration_ms=_elapsed(started))
        agent_id = context.get("agent_id") if type(context) is dict else None
        if type(agent_id) is not str or not agent_id:
            return ToolResult(error=NO_AGENT, duration_ms=_elapsed(started))
        if context.get("permission") not in _WRITE_GRANTS:
            return ToolResult(error=NO_WRITE, duration_ms=_elapsed(started))
        if self._rule.mode == "off":
            return ToolResult(error=SETTLE_OFF, duration_ms=_elapsed(started))
        agent = self._agents.get(agent_id)
        memory = getattr(agent, "working_memory", None)
        if not isinstance(memory, AgentWorkingMemory):
            return ToolResult(error=NO_MEMORY, duration_ms=_elapsed(started))
        entry = memory.held_conflicts.get(requested)
        if entry is None or entry.state is not ConflictState.HELD:
            return ToolResult(error=NOT_HELD, duration_ms=_elapsed(started))
        side = ClaimSide(kept)
        if side is ClaimSide.OTHER:
            try:
                judgement = await self._rule.judge(
                    agent_id, (agent_id, getattr(agent, "sovereign_id", None) or agent_id), sources,
                )
            except Exception:
                logger.warning("AD-1427: the sources of a settlement by %s were not judged", agent_id[:64], exc_info=True)
                return ToolResult(error=UNAVAILABLE, duration_ms=_elapsed(started))
        else:
            judgement = not_judged(sources)
        cid = entry.conflict_id
        if self._rule.mode == "enforce" and side is ClaimSide.OTHER and not judgement.counted:
            logged = await self._rule.record(
                agent_id=agent_id, conflict_id=cid, kept=side.value, outcome="refused", judgement=judgement,
            )
            lines = [NO_COUNTED_SOURCE, _shown(judgement)] + ([] if logged else [REFUSAL_NOT_LOGGED])
            return ToolResult(error="\n".join(lines), duration_ms=_elapsed(started))
        if memory.held_conflicts.settle(cid, kept=side, source_ids=sources) is None:
            return ToolResult(error=NOT_HELD, duration_ms=_elapsed(started))
        logged = await self._rule.record(
            agent_id=agent_id, conflict_id=cid, kept=side.value, outcome="settled", judgement=judgement,
        )
        claim = "your claim" if side is ClaimSide.OWN else "the other claim"
        lines = [f"Settled [{cid}] in favour of {claim}; sources recorded with it: {len(sources)}."]
        if not logged:
            lines.append(LOG_NOT_WRITTEN)
        return ToolResult(
            output="\n".join(lines),
            duration_ms=_elapsed(started),
            metadata={"conflict_id": cid, "kept": side.value, "sources": len(sources)},
        )


def register_belief_conflicts_tool(
    tool_registry: ToolRegistry | None,
    *,
    enabled: bool,
    agents: AgentRegistry | None,
    rule: RetractionRule | None,
) -> bool:
    """AD-1427 S2b1: register ``belief_conflicts``. False, registering nothing, when ``enabled`` is not True (the
    runtime passes ``belief_revision.open_conflicts_enabled``), ``tool_registry``, ``agents`` or ``rule`` is None, or
    the registry already holds ``TOOL_ID``; True otherwise. The scope is ``DEPARTMENTS`` with write for every rank in
    ``RANK_PERMISSIONS``."""
    if enabled is not True or tool_registry is None or agents is None or rule is None:
        return False
    if tool_registry.get(TOOL_ID) is not None:
        return False
    tool_registry.register(
        BeliefConflictsTool(agents=agents, rule=rule),
        provider="belief_revision",
        tags=[TOOL_ID, "belief_revision"],
        allowed_departments=DEPARTMENTS,
        default_permissions=dict(RANK_PERMISSIONS),
    )
    logger.info("AD-1427: %s registered for the six crew departments (retraction rule %s)", TOOL_ID, rule.mode)
    return True
```

### Section 3: registration (`src/probos/runtime.py`, 1 block; this worktree's text, `:3789-3798`)

**P-R1.** SEARCH:

```python
            identity_registry=self.identity_registry,
            callsign_registry=self.callsign_registry,
            ontology=self.ontology,
        )

        # Phase 8: Finalization (AD-517)
```

REPLACE:

```python
            identity_registry=self.identity_registry,
            callsign_registry=self.callsign_registry,
            ontology=self.ontology,
        )

        # AD-1427 S2b1 (#2075): the crew tool that settles a held belief conflict (register_belief_conflicts_tool's
        # docstring says when it is registered; cognitive/retraction_rule.py states the rule). Here, before Phase 8.
        from functools import partial

        from probos.cognitive.oracle_service import records_reader_for
        from probos.cognitive.retraction_rule import RetractionRule
        from probos.tools.belief_conflicts_tool import register_belief_conflicts_tool

        register_belief_conflicts_tool(
            self.tool_registry,
            enabled=self.config.belief_revision.open_conflicts_enabled,
            agents=self.registry,
            rule=RetractionRule(
                mode=self.config.belief_revision.retraction_rule,
                captain_counts=self.config.belief_revision.captain_counts_as_source,
                episodic_memory=self.episodic_memory,
                records_store=self._records_store,
                reader=partial(records_reader_for, self),
                event_log=self.event_log,
            ),
        )

        # Phase 8: Finalization (AD-517)
```

### Section 4: the offer (`src/probos/cognitive/agentic_dispatch.py`, 3 blocks; this worktree's text)

**P-D1** (`:157-160`). SEARCH:

```python
        "drill_query",  # AD-628i S3
        "corroboration_query",  # AD-1426 S4
    }
)
```

REPLACE:

```python
        "drill_query",  # AD-628i S3
        "corroboration_query",  # AD-1426 S4
        "belief_conflicts",  # AD-1427 S2b1
    }
)
```

**P-D2** (`:3724-3728`). SEARCH:

```python
                corroboration_ids = ["corroboration_query"]

        # AD-1140: offer the commons-write tool when startup registered it
```

REPLACE:

```python
                corroboration_ids = ["corroboration_query"]

        # AD-1427 S2b1 (#2075): offer the belief-conflict settle tool when the runtime registered it
        # (belief_revision.open_conflicts_enabled). It changes the caller's own working memory, so it is
        # permission-checked at WRITE, like publish_finding; an agent outside its departments does not see it.
        belief_conflict_ids: list[str] = []
        if registry is not None and registry.get("belief_conflicts") is not None:
            if registry.check_permission(
                agent_id,
                "belief_conflicts",
                ToolPermission.WRITE,
                agent_department=department,
                agent_rank=rank,
            ):
                belief_conflict_ids = ["belief_conflicts"]

        # AD-1140: offer the commons-write tool when startup registered it
```

**P-D3** (`:3846-3848`). SEARCH:

```python
                *search_ids, *delegate_ids, *event_log_ids, *oracle_ids, *read_record_ids,
                *drill_query_ids, *corroboration_ids,
                *publish_ids, *work_pull_ids, *browser_ids, *self_query_ids,
```

REPLACE:

```python
                *search_ids, *delegate_ids, *event_log_ids, *oracle_ids, *read_record_ids,
                *drill_query_ids, *corroboration_ids, *belief_conflict_ids,
                *publish_ids, *work_pull_ids, *browser_ids, *self_query_ids,
```

### Section 5: config and the profile row (P-C1 to P-C5)

**P-C1** (`src/probos/config_models/knowledge.py`; **anchors on S2a's P-C1 REPLACE text**). SEARCH:

```python
    open_conflicts_enabled: bool = Field(
        default=False,
        description=(
            "AD-1427 S2a (#2075): when an AD-554 notebook divergence is detected, hold it as a belief conflict in "
            "the working memory of the agents of each divergent pair, with both entries' Ship's Records paths as "
            "the sources, and show each agent its held conflicts in its working-memory context. Off (the default) "
            "holds no new conflict and shows none; conflicts already stored are kept. The conditions are in the "
            "module docstring of probos/cognitive/divergence_conflicts.py."
        ),
    )
```

REPLACE:

```python
    open_conflicts_enabled: bool = Field(
        default=False,
        description=(
            "AD-1427 S2a (#2075): when an AD-554 notebook divergence is detected, hold it as a belief conflict in "
            "the working memory of the agents of each divergent pair, with both entries' Ship's Records paths as "
            "the sources, and show each agent its held conflicts in its working-memory context. Off (the default) "
            "holds no new conflict and shows none; conflicts already stored are kept. The conditions are in the "
            "module docstring of probos/cognitive/divergence_conflicts.py. Armed, the crew tool belief_conflicts "
            "(AD-1427 S2b1) is also registered for the six crew departments: a crew member settles a conflict held "
            "in its own working memory, under retraction_rule."
        ),
    )
    retraction_rule: Literal["off", "shadow", "enforce"] = Field(
        default="off",
        description=(
            "AD-1427 S2b1 (#2075): the rule for settling a held belief conflict through the crew tool "
            "belief_conflicts. off (the default): the tool settles nothing. shadow: a settlement applies, and its "
            "row in the event log records whether its sources would have counted. enforce: adopting the other claim "
            "with no counted source is refused and the conflict stays held. The conditions are in the module "
            "docstring of probos/cognitive/retraction_rule.py."
        ),
    )
    captain_counts_as_source: bool = Field(
        default=False,
        description=(
            "AD-1427 S2b1 (#2075): whether the agent's own Captain-labelled episode of a direct message or a "
            "correction (the runtime's label; the sender is not authenticated) counts as a source under "
            "retraction_rule. False (the default): it does not count, as no other message does. The Captain decides "
            "it; the conditions are in probos/cognitive/retraction_rule.py."
        ),
    )
```

**P-C1b** (`knowledge.py:8-10`; this worktree's text, unchanged by S2a). SEARCH:

```python
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator
```

REPLACE:

```python
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator
```

**P-C2** (`docs/development/config-profiles.yaml`; **anchors on S2a's P-C2 REPLACE text**; the counts are measured in the oracle, `test_ad1185_config_profiles.py` green with them (section 18): one new default-false boolean, `captain_counts_as_source`; `retraction_rule` is a string, and the manifest classifies booleans only, `check_config_profiles.py:9-14`, `:283-287`, so it takes no row). If S2a's oracle revised S2a's numbers, use S2a's measured numbers here, plus 1, 1, 0, 0 and 1. SEARCH:

```yaml
  measured_at_commit: AD-1427 S2a (issue 2075) adds belief_revision.open_conflicts_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1393 S3a (issue 1973); every other count is unchanged (the base
    measured 454, 234, 220, 86 and 148)
```

REPLACE:

```yaml
  measured_at_commit: AD-1427 S2b1 (issue 2075) adds belief_revision.captain_counts_as_source, default-False and not
    armed by config/system.yaml, to the counts of AD-1427 S2a (issue 2075); every other count is unchanged (S2a
    measured 455, 235, 220, 86 and 149)
```

SEARCH:

```yaml
  boolean_fields_reachable: 455
  default_false: 235
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 149
```

REPLACE:

```yaml
  boolean_fields_reachable: 456
  default_false: 236
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 150
```

**P-C3** (the profile row, after S2a's row; **anchors on S2a's P-C3 REPLACE text**). SEARCH:

```yaml
    shown each cycle, and no path in AD-1427 S2a settles an entry (the crew tool and the retraction rule are S2b),
    so no profile arms it; supported cannot (research-treatment). The Captain decides when it is armed.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```

REPLACE:

```yaml
    shown each cycle, and no path in AD-1427 S2a settles an entry (the crew tool and the retraction rule are S2b),
    so no profile arms it; supported cannot (research-treatment). The Captain decides when it is armed.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: belief_revision.captain_counts_as_source
  kind: research-treatment
  profiles: []
  evidence_to_promote: tests/test_ad1427_s2b1_settle_and_retraction_rule.py::test_a_captain_message_counts_only_while_its_field_is_true
    -- the agent's own Captain-labelled episode of a direct message or a correction counts as a source under the
    retraction rule while the field is true and does not count while it is false, and a crew member's direct message
    and an action episode that names the Captain do not count either way. The label is the runtime's, not an
    authenticated sender. It answers a question the Captain decides (does a message labelled as his count as a cited
    source), so no profile arms it.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```

**P-C4** (`tests/test_ad1270e1_config_facade.py`; **anchors on S2a's P-C4 REPLACE text**). SEARCH:

```python
    # AD-1427 S2a (#2075) adds BeliefRevisionConfig.open_conflicts_enabled (1917 -> 1918).
    assert counts["field_definitions"] == 1918  # AD-1427 S2a (#2075): 1917 -> 1918; AD-1206 intentionally adds github_repository.
```

REPLACE:

```python
    # AD-1427 S2a (#2075) adds BeliefRevisionConfig.open_conflicts_enabled (1917 -> 1918).
    # AD-1427 S2b1 (#2075) adds BeliefRevisionConfig.retraction_rule and captain_counts_as_source (1918 -> 1920).
    assert counts["field_definitions"] == 1920  # AD-1427 S2b1 (#2075): 1918 -> 1920; AD-1206 intentionally adds github_repository.
```

**P-C5** (`tests/test_ad1152_agentic_correlation.py`; **anchors on S2a's P-C5 REPLACE text**). SEARCH:

```python
    # AD-1427 S2a (#2075) adds open_conflicts_enabled, default off: no holder is built and no switch is set true.
    assert config.pop("belief_revision") == {"enabled": False, "shadow_retention_days": 90, "open_conflicts_enabled": False}
```

REPLACE:

```python
    # AD-1427 S2a (#2075) adds open_conflicts_enabled, default off: no holder is built and no switch is set true.
    # AD-1427 S2b1 (#2075) adds retraction_rule ("off": the tool settles nothing) and captain_counts_as_source (False).
    assert config.pop("belief_revision") == {
        "enabled": False, "shadow_retention_days": 90, "open_conflicts_enabled": False, "retraction_rule": "off",
        "captain_counts_as_source": False,
    }
```

Then regenerate the reference and the facade baseline (section 4's two commands). Against the baseline S2a's regeneration writes, the facade check names seven differences, and the regenerator records all seven: `field_definitions` 1918 -> 1920, `canonical_dump_leaves` 1916 -> 1918, the field rows `BeliefRevisionConfig.retraction_rule` and `.captain_counts_as_source`, the `BeliefRevisionConfig` and `SystemConfig` schema digests, and the canonical-dump digest. No other count moves: the `Literal` field adds no model and no public name. (Executed on the oracle tree, whose baseline is still the base's: eight differences, S2a's and these together, Revision note O2.)

### Section 6: the EventLog pair census (`tests/test_ad1195_eventlog_pair_freeze.py`, 1 block; this worktree's text, `:93-94`)

**P-E1.** SEARCH:

```python
    ('backup', 'backup_complete'),
    ('backup', 'backup_failed'),
```

REPLACE:

```python
    ('backup', 'backup_complete'),
    ('backup', 'backup_failed'),
    # AD-1427 S2b1 (#2075): a belief-conflict settlement or refusal, through SETTLEMENT_CATEGORY and SETTLEMENT_EVENT.
    # Best effort: the settled entry in the agent's working memory keeps its sources.
    ('belief_revision', 'held_conflict_settle'),
```

The write passes category and event positionally through module names each bound once to a string literal, which the census resolves (`test_ad1195_eventlog_pair_freeze.py:12-14`; DRIFT-2). `held_conflict_settle` is no EventType value (A1), so `test_owner_pairs_are_written_and_no_routed_value_is_a_written_event` is unchanged.

### Section 6a: the plan-mode classification census (`tests/test_ad1156_plan_execute_mode.py`, 1 block; this worktree's text, `:81-84`; Revision note O1)

`test_every_tool_the_executor_can_offer_is_classified` (`:936-950`) scans `_run_reserved` for `<name>_ids = ["<tool>"]` and requires every offered id to be in `PLAN_MODE_TOOL_IDS` or in the file's `_WITHHELD`. P-D2's `belief_conflict_ids = ["belief_conflicts"]` is such an offer, and R7 withholds the tool in plan mode, so it joins `_WITHHELD` (as `publish_finding`, the other WRITE-checked offer, is there). Executed in the oracle: red without this block (`Extra items in the left set: 'belief_conflicts'` at `:948`), green with it.

**P-W1.** SEARCH:

```python
_WITHHELD = frozenset({
    "run_python", "browser", "delegate_task", "publish_finding",
    "claim_work_item", "standing_interest", "find_mcp_tool",
})
```

REPLACE:

```python
_WITHHELD = frozenset({
    "run_python", "browser", "delegate_task", "publish_finding",
    "claim_work_item", "standing_interest", "find_mcp_tool",
    "belief_conflicts",  # AD-1427 S2b1: settling changes the caller's working memory
})
```

### Section 6b: removed in review round 2 (`cognitive_agent.py` is not changed; Revision note R2-D, section 21)

Review round 1 put a filter in AD-541's cross-check (`cognitive_agent.py:12523-12545`) that skipped settlement rows; review round 2 showed it incomplete (the executor's `tool_started` and `tool_invoked` rows of the same call still corroborate) and itself a regression (16 newer excluded rows hid a legitimate one). The cross-check marks a recalled episode verified when the agent's newest row that is not an `intended_actions` row lies within 120 s of it, whatever that row records; the executor writes `tool_started` and `tool_invoked` rows with the agent's id for every tool call it wires (`executor.py:1422-1426`, `:1326-1332`, `:1172-1176`; wired for every tool by `agentic_dispatch.py:3125-3128`). A settle call is therefore no different in kind from any other tool call there, and this slice leaves the reader as it is (the module docstring's "Readers of the row"). Round 1's block (P-A1) is dropped from this contract and must not be applied; a built candidate that holds it reverts `cognitive_agent.py` to the base (`git checkout <base> -- src/probos/cognitive/cognitive_agent.py`). The general allow-list for AD-541 is a follow-up on #2075's list (section 21).

### Section 7: the tests (`tests/test_ad1427_s2b1_settle_and_retraction_rule.py`, new file, full text)

```python
"""AD-1427 S2b1 (#2075): the crew tool belief_conflicts settles a held belief conflict under the retraction rule.

Acceptance line 2 of #2075: an unsourced correction does not settle a held conflict, a sourced one does, and the
settlement is logged with its sources. Where a step crosses a store the real one is used: a ChromaDB-backed
EpisodicMemory, a RecordsStore over files and a started EventLog, all under tmp_path. The conflicts are held by
AD-1427 S2a's holder, and the tool is reached through ToolRegistry.check_and_invoke and the agentic executor. The row
is read back through the governed query, as the event_log_query tool reads it (redaction included).
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import yaml
from pydantic import ValidationError

import probos.startup.finalize as finalize_module
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.agentic_dispatch import _GATED_TOOL_IDS, WorkItemAgenticExecutor
from probos.cognitive.divergence_conflicts import DivergenceConflicts
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.open_conflicts import ConflictClaim, ConflictState
from probos.cognitive.retraction_rule import (
    MAX_LOGGED_ID_CHARS,
    SETTLEMENT_CATEGORY,
    SETTLEMENT_EVENT,
    Judgement,
    Reason,
    RetractionRule,
    SourceKind,
    SourceVerdict,
)
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import BeliefRevisionConfig, SystemConfig
from probos.knowledge.records_store import RecordsStore
from probos.protocols import EventLogQuerySpec
from probos.runtime import ProbOSRuntime
from probos.substrate.event_log import EventLog, bounded_json_payload
from probos.substrate.registry import AgentRegistry
from probos.tools.belief_conflicts_tool import (
    INVALID_ACTION,
    INVALID_ID,
    INVALID_KEPT,
    INVALID_SOURCES,
    LOG_NOT_WRITTEN,
    NO_AGENT,
    NO_COUNTED_SOURCE,
    NO_MEMORY,
    NO_WRITE,
    NOT_HELD,
    REFUSAL_NOT_LOGGED,
    SETTLE_OFF,
    TOOL_ID,
    UNAVAILABLE,
    UNKNOWN_PARAMETER,
    BeliefConflictsTool,
    register_belief_conflicts_tool,
)
from probos.tools.effect_tiers import TIER_CRITICAL, tool_tier
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, is_caller_input_error
from probos.tools.registry import ToolRegistry
from probos.types import AnchorFrame, Episode, LLMResponse, MemorySource
from tests.test_ad1139_oracle_query_tool import _NoToolLLM, _agentic_runtime

BONES, BONES_UUID, REYES = "bones-0", "bones-uuid", "reyes-0"
CTX = {"agent_id": BONES, "permission": "write"}  # what check_and_invoke stamps for an ensign (registry.py:495-500)
ANCHOR = "notebooks/Bones/warp-core.md"
PEER = "notebooks/Reyes/warp-core.md"
MANUAL = "manuals/coolant.md"
DIVERGENCE = {
    "divergence_detected": True, "divergence_topic": "warp-core", "divergence_agents": ["Bones", "Reyes"],
    "divergence_matches": [{"path": PEER, "callsign": "Reyes", "similarity": 0.1}],
}
READERS = {BONES: ("Bones", "medical"), REYES: ("Reyes", "engineering")}


def _episode(episode_id: str, owner: str = BONES_UUID, source: str = "direct", **anchor: str) -> Episode:
    return Episode(
        id=episode_id, timestamp=1_000.0, user_input=f"coolant reading {episode_id}", reflection=episode_id,
        agent_ids=[owner], source=source, anchors=AnchorFrame(**anchor),
    )


EPISODES = (
    _episode("ep-direct", channel="duty_report", trigger_type="duty_cycle"),
    _episode("ep-secondhand", source="secondhand"),
    _episode("ep-unsourced", source=""),
    _episode("ep-ward", channel="ward_room", trigger_agent="Reyes"),
    _episode("ep-crew-dm", channel="dm", trigger_type="direct_message", trigger_agent="Reyes"),
    _episode("ep-captain-dm", channel="dm", trigger_type="direct_message", trigger_agent="captain"),
    _episode("ep-captain-feedback", channel="feedback", trigger_type="human_correction", trigger_agent="captain"),
    _episode("ep-action-from-captain", channel="action", trigger_type="direct_message", trigger_agent="captain"),
    _episode("ep-reyes", owner=REYES),
)


def _crew(agent_id: str, callsign: str, sovereign_id: str = "") -> SimpleNamespace:
    return SimpleNamespace(
        id=agent_id, sovereign_id=sovereign_id, callsign=callsign, agent_type="crew", pool="crew", is_alive=True,
        working_memory=AgentWorkingMemory(show_held_conflicts=True),
    )


def _record(root: Path, path: str, author: str, classification: str, department: str | None = "engineering") -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    front = {"author": author, "classification": classification, "status": "draft"}
    if department is not None:
        front["department"] = department
    target.write_text(f"---\n{yaml.dump(front, sort_keys=False)}---\n\ncoolant flow figures", encoding="utf-8")


def _bare(mode: str, *, captain: bool = False) -> RetractionRule:
    return RetractionRule(
        mode=mode, captain_counts=captain, episodic_memory=None, records_store=None, reader=None, event_log=None,
    )


def _settle(conflict_id: Any, kept: Any = "other", sources: Any = (), **changes: Any) -> dict[str, Any]:
    return {"action": "settle", "conflict_id": conflict_id, "kept": kept, "sources": list(sources), **changes}


def _alone(rule: RetractionRule) -> tuple[BeliefConflictsTool, AgentWorkingMemory, str]:
    """A tool over one agent (BONES) whose working memory holds one conflict, and that conflict's id."""
    memory = AgentWorkingMemory()
    entry = memory.held_conflicts.hold(BONES, "warp-core", ConflictClaim("mine"), ConflictClaim("theirs")).entry
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(id=BONES, sovereign_id="", working_memory=memory)
    return BeliefConflictsTool(agents=agents, rule=rule), memory, entry.conflict_id


@asynccontextmanager
async def _stores(tmp_path: Path, *, episodes: tuple[Episode, ...] = ()) -> AsyncIterator[SimpleNamespace]:
    root = tmp_path / "records"
    _record(root, MANUAL, "Scotty", "ship")
    _record(root, PEER, "Reyes", "ship")
    _record(root, "reports/private-log.md", "Reyes", "private")
    _record(root, "reports/dept-note.md", "Reyes", "department", department=None)
    _record(tmp_path, "outside.md", "Scotty", "ship")  # a readable file beside the records tree, not in it
    cfg = MagicMock()
    cfg.repo_path = str(root)
    cfg.auto_commit = False
    records = RecordsStore(cfg)
    memory = EpisodicMemory(db_path=tmp_path / "episodes.db", max_episodes=200, relevance_threshold=0.3)
    log = EventLog(db_path=tmp_path / "events.db")
    await memory.start()
    await log.start()
    try:
        if episodes:
            assert await memory.seed(list(episodes)) == len(episodes)  # premise
        agents = AgentRegistry()
        bones, reyes = _crew(BONES, "Bones", BONES_UUID), _crew(REYES, "Reyes")
        await agents.register(bones)
        await agents.register(reyes)

        def rule(mode: str, *, captain: bool = False, reader: tuple[str, str] | None = None) -> RetractionRule:
            return RetractionRule(
                mode=mode, captain_counts=captain, episodic_memory=memory, records_store=records,
                reader=(lambda _agent: reader) if reader is not None else (lambda agent: READERS.get(agent, ("", ""))),
                event_log=log,
            )

        async def rows() -> list[dict[str, Any]]:
            return list(reversed(await log.query(category=SETTLEMENT_CATEGORY)))

        def hold() -> str:
            report = DivergenceConflicts(registry=agents).hold_from_divergence(
                DIVERGENCE, anchor_path=ANCHOR, anchor_holder="Bones",
            )
            assert len(report.outcomes) == 2  # premise: S2a's holder holds it for both agents
            (entry,) = bones.working_memory.held_conflicts.held()
            return entry.conflict_id

        yield SimpleNamespace(
            records=records, memory=memory, log=log, agents=agents, bones=bones, reyes=reyes, rule=rule, rows=rows,
            hold=hold,
        )
    finally:
        await log.stop()
        await memory.stop()


# --- acceptance line 2 of #2075, through S2a's holder and the registry ---------------------------------------------


async def test_an_unsourced_correction_leaves_the_entry_held_and_a_sourced_one_settles_it_logged_with_the_source(
    tmp_path: Path,
) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))

        async def call(sources: list[str]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, _settle(cid, sources=sources), agent_department="medical")

        unsourced = await call([])
        notebook = await call([f"record:{PEER}"])
        memory = s.bones.working_memory
        held_after_refusals = memory.held_conflicts.get(cid).state
        shown_after_refusals = "Held belief conflicts" in memory.render_context()
        sourced = await call([f"record:{MANUAL}", f"record:{PEER}"])
        rows = await s.rows()
    assert unsourced.error.splitlines() == [NO_COUNTED_SOURCE, "Sources: none given."]
    assert notebook.error.splitlines() == [NO_COUNTED_SOURCE, f"Sources: record:{PEER} -> notebook."]
    assert is_caller_input_error(TOOL_ID, unsourced.error)
    assert held_after_refusals is ConflictState.HELD and shown_after_refusals
    assert sourced.error is None and sourced.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 2."
    settled = memory.held_conflicts.get(cid)
    assert (settled.state, settled.kept.value) == (ConflictState.SETTLED, "other")
    assert settled.settled_source_ids == (f"record:{MANUAL}", f"record:{PEER}")
    assert "Held belief conflicts" not in memory.render_context()
    assert [(r["agent_id"], r["data"]["outcome"], r["data"]["judgement"]) for r in rows] == [
        (BONES, "refused", "no_counted_source"), (BONES, "refused", "no_counted_source"), (BONES, "settled", "counted"),
    ]
    assert rows[2]["data"]["sources"] == [[f"record:{MANUAL}", "record", "counted"], [f"record:{PEER}", "record", "notebook"]]
    assert rows[2]["detail"] == "settled other counted 1/2" and rows[2]["event"] == SETTLEMENT_EVENT


# --- the rule, source by source, on real stores (rules e, f) -------------------------------------------------------


async def test_each_source_is_judged_as_the_module_docstring_states(tmp_path: Path) -> None:
    async with _stores(tmp_path, episodes=EPISODES) as s:
        started = await s.log.log("system", "started")
        settlement = await s.log.log(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, BONES)
        root = s.records.repo_path
        manual = Path(os.path.realpath(root / MANUAL)).as_posix()  # absolute: "C:/..." on Windows, "/..." elsewhere
        rooted = "/" + manual.split(":", 1)[-1].lstrip("/")  # absolute without a drive: "/..." on every platform
        # an alias spelling names the notebook entry only where the filesystem folds case or trailing dots (Windows)
        folded = "notebook" if (root / "NOTEBOOKS").exists() else "not_found"
        dotted = "notebook" if (root / "notebooks.").exists() else "not_found"
        table = [
            ("episode:ep-direct", "episode", "counted"),
            ("episode:ep-secondhand", "episode", "secondhand"),
            ("episode:ep-unsourced", "episode", "no_source_recorded"),
            ("episode:ep-ward", "episode", "message"),
            ("episode:ep-crew-dm", "episode", "message"),
            ("episode:ep-captain-dm", "episode", "captain_not_counted"),
            ("episode:ep-captain-feedback", "episode", "captain_not_counted"),
            ("episode:ep-action-from-captain", "episode", "message"),
            ("episode:ep-reyes", "episode", "not_found"),
            ("episode:ep-missing", "episode", "not_found"),
            ("episode:", "episode", "malformed"),
            (f"record:{MANUAL}", "record", "counted"),
            (f"record:{PEER}", "record", "notebook"),
            ("record:./notebooks/Reyes/../Reyes/warp-core.md", "record", "notebook"),
            ("record:manuals/../notebooks/Reyes/warp-core.md", "record", "notebook"),
            ("record:Notebooks/Reyes/warp-core.md", "record", folded),
            ("record:NOTEBOOKS/Reyes/WARP-CORE.md", "record", folded),
            ("record:notebooks./Reyes/warp-core.md", "record", dotted),
            ("record:reports/private-log.md", "record", "not_found"),
            ("record:../outside.md", "record", "not_found"),
            ("record:manuals/none.md", "record", "not_found"),
            ("record:manuals", "record", "not_found"),
            ("record:manuals/a\x00b.md", "record", "not_found"),
            (f"record:{manual}", "record", "not_found"),
            (f"record:{rooted}", "record", "not_found"),
            (f"event:{started}", "event", "counted"),
            (f"event:{settlement}", "event", "settlement_row"),
            ("event:999999", "event", "not_found"),
            ("event:12a", "event", "malformed"),
            ("event:\u00b2", "event", "malformed"),
            ("the Captain said so", "unclassified", "unclassified"),
        ]
        with (
            patch.object(s.memory, "get_by_ids", wraps=s.memory.get_by_ids) as by_ids,
            patch.object(s.records, "read_entry", wraps=s.records.read_entry) as reads,
            patch.object(s.log, "get_event_chain", wraps=s.log.get_event_chain) as chains,
        ):
            judgement = await s.rule("enforce").judge(BONES, (BONES, BONES_UUID), [row[0] for row in table])
        anonymous = await s.rule("enforce", reader=("Nobody", "")).judge(BONES, (BONES,), ["record:reports/dept-note.md"])
    assert [(v.source_id, v.kind.value, v.reason.value) for v in judgement.verdicts] == table
    assert (judgement.counted, judgement.label) == (3, "counted")
    assert by_ids.await_count == 1 and len(by_ids.await_args.args[0]) == 10
    assert by_ids.await_args.kwargs == {"for_evidence": True}
    assert (reads.await_count, chains.await_count) == (2, 3)  # rule f: the path, resolution and digit checks read nothing
    assert {call.args[0] for call in reads.await_args_list} == {MANUAL, "reports/private-log.md"}  # the canonical paths
    assert [v.reason for v in anonymous.verdicts] == [Reason.NOT_FOUND]  # read_entry admits it; record_is_readable does not


@pytest.mark.parametrize("captain", [False, True], ids=["field-false", "field-true"])
async def test_a_captain_message_counts_only_while_its_field_is_true(tmp_path: Path, captain: bool) -> None:
    sources = ["episode:ep-captain-dm", "episode:ep-captain-feedback", "episode:ep-action-from-captain", "episode:ep-crew-dm"]
    async with _stores(tmp_path, episodes=EPISODES) as s:
        judgement = await s.rule("enforce", captain=captain).judge(BONES, (BONES, BONES_UUID), sources)
    captain_reason = Reason.COUNTED if captain else Reason.CAPTAIN_NOT_COUNTED
    assert [v.reason for v in judgement.verdicts] == [captain_reason, captain_reason, Reason.MESSAGE, Reason.MESSAGE]


async def test_an_unrecognised_label_does_not_count_and_a_member_label_does() -> None:
    memory = SimpleNamespace(get_by_ids=AsyncMock(return_value=[
        Episode(id="g", agent_ids=[BONES], source="group_chat_fanout"),
        Episode(id="m", agent_ids=[BONES], source=MemorySource.DIRECT),
        Episode(id="r", agent_ids=[BONES], source=MemorySource.REFLECTION.value),
    ]))
    rule = RetractionRule(
        mode="enforce", captain_counts=False, episodic_memory=memory, records_store=None, reader=None, event_log=None,
    )
    judgement = await rule.judge(BONES, (BONES,), ["episode:g", "episode:m", "episode:r"])
    assert [v.reason for v in judgement.verdicts] == [Reason.UNRECOGNISED_LABEL, Reason.COUNTED, Reason.COUNTED]


async def test_unwired_or_raising_lookups_count_nothing_and_enforce_keeps_the_entry_held(tmp_path: Path) -> None:
    sources = ["episode:e1", f"record:{MANUAL}", "event:1"]
    _record(tmp_path, MANUAL, "Scotty", "ship")  # the path reaches a file, so the read is reached and raises
    events = SimpleNamespace(get_event_chain=AsyncMock(side_effect=RuntimeError("down")), log=AsyncMock(return_value=7))
    raising = RetractionRule(
        mode="enforce", captain_counts=False,
        episodic_memory=SimpleNamespace(get_by_ids=AsyncMock(side_effect=RuntimeError("down"))),
        records_store=SimpleNamespace(repo_path=tmp_path, read_entry=AsyncMock(side_effect=OSError("down"))),
        reader=MagicMock(side_effect=RuntimeError("down")), event_log=events,
    )
    unwired = await _bare("enforce").judge(BONES, (BONES,), sources)
    judged = await raising.judge(BONES, (BONES,), sources)
    tool, memory, cid = _alone(raising)
    result = await tool.invoke(_settle(cid, sources=sources), CTX)
    assert [v.reason for v in unwired.verdicts] == [Reason.LOOKUP_UNAVAILABLE] * 3
    assert [v.reason for v in judged.verdicts] == [Reason.LOOKUP_FAILED] * 3
    assert result.error.splitlines()[0] == NO_COUNTED_SOURCE
    assert memory.held_conflicts.get(cid).state is ConflictState.HELD
    assert events.log.await_count == 1 and events.log.await_args.kwargs["data"]["outcome"] == "refused"


# --- the modes ----------------------------------------------------------------------------------------------------


async def test_shadow_settles_whatever_the_judgement_and_the_row_records_it(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        tool = BeliefConflictsTool(agents=s.agents, rule=s.rule("shadow"))
        result = await tool.invoke(_settle(cid, sources=[f"record:{PEER}"]), CTX)
        rows = await s.rows()
        state = s.bones.working_memory.held_conflicts.get(cid).state
    assert result.error is None and result.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."
    assert state is ConflictState.SETTLED
    assert [(r["data"]["mode"], r["data"]["outcome"], r["data"]["judgement"], r["data"]["sources"]) for r in rows] == [
        ("shadow", "settled", "no_counted_source", [[f"record:{PEER}", "record", "notebook"]]),
    ]


async def test_off_settles_nothing_and_reads_no_working_memory() -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("off")).invoke(_settle("abc", kept="own"), CTX)
    assert result.error == SETTLE_OFF and is_caller_input_error(TOOL_ID, result.error)
    assert agents.get.call_count == 0


async def test_keeping_your_own_claim_is_not_judged_reads_no_store_and_judges_a_repeat_once(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        tool = BeliefConflictsTool(agents=s.agents, rule=s.rule("enforce"))
        with (
            patch.object(s.memory, "get_by_ids", wraps=s.memory.get_by_ids) as by_ids,
            patch.object(s.records, "read_entry", wraps=s.records.read_entry) as reads,
            patch.object(s.log, "get_event_chain", wraps=s.log.get_event_chain) as chains,
        ):
            result = await tool.invoke(_settle(cid, kept="own", sources=["episode:x", " episode:x ", "", "  "]), CTX)
        rows = await s.rows()
        settled = s.bones.working_memory.held_conflicts.get(cid)
    assert result.output == f"Settled [{cid}] in favour of your claim; sources recorded with it: 1."
    assert (by_ids.await_count, reads.await_count, chains.await_count) == (0, 0, 0)
    assert (settled.kept.value, settled.settled_source_ids) == ("own", ("episode:x",))
    assert rows[0]["data"]["sources"] == [["episode:x", "episode", "not_judged"]]
    assert rows[0]["detail"] == "settled own not_judged 0/1"


# --- the calling agent (rule n) -----------------------------------------------------------------------------------


async def test_an_agent_settles_only_in_its_own_working_memory(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        (theirs,) = s.reyes.working_memory.held_conflicts.held()
        tool = BeliefConflictsTool(agents=s.agents, rule=s.rule("shadow"))
        across = await tool.invoke(_settle(theirs.conflict_id, kept="own"), CTX)
        stranger = await tool.invoke(_settle(cid, kept="own"), {"agent_id": "ghost-1", "permission": "write"})
        rows = await s.rows()
        states = (s.bones.working_memory.held_conflicts.get(cid).state, s.reyes.working_memory.held_conflicts.get(theirs.conflict_id).state)
    assert theirs.conflict_id != cid  # premise: the id hashes the agent
    assert across.error == NOT_HELD and stranger.error == NO_MEMORY
    assert states == (ConflictState.HELD, ConflictState.HELD) and rows == []


# --- inputs (rule e), refused before any working memory is read --------------------------------------------------

_REFUSED = [
    (_settle("abc", extra=1), UNKNOWN_PARAMETER),
    ({}, INVALID_ACTION),
    (_settle("abc", action="hold"), INVALID_ACTION),
    (_settle("abc", action=["settle"]), INVALID_ACTION),
    ({"action": "settle", "kept": "own"}, INVALID_ID),
    (_settle(None), INVALID_ID),
    (_settle("   "), INVALID_ID),
    (_settle(12), INVALID_ID),
    (_settle("x" * 65), INVALID_ID),
    ({"action": "settle", "conflict_id": "abc"}, INVALID_KEPT),
    (_settle("abc", kept="both"), INVALID_KEPT),
    (_settle("abc", kept="OWN"), INVALID_KEPT),
    ({**_settle("abc"), "sources": "record:x"}, INVALID_SOURCES),
    ({**_settle("abc"), "sources": None}, INVALID_SOURCES),
    (_settle("abc", sources=[1]), INVALID_SOURCES),
    (_settle("abc", sources=["x" * 257]), INVALID_SOURCES),
    (_settle("abc", sources=[f"event:{n}" for n in range(17)]), INVALID_SOURCES),
    (_settle("abc", sources=[f"event:{n}" for n in range(64)]), INVALID_SOURCES),
]


@pytest.mark.parametrize(
    ("params", "error"), _REFUSED,
    ids=[
        "extra", "empty", "hold", "action-list", "no-id", "id-none", "id-blank", "id-int", "id-65", "no-kept",
        "kept-both", "kept-upper", "sources-str", "sources-none", "source-int", "source-257", "17-sources", "64-sources",
    ],
)
async def test_a_bad_input_is_refused_before_any_working_memory_is_read(params: dict[str, Any], error: str) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(params, CTX)
    assert result.error == error and is_caller_input_error(TOOL_ID, error) and agents.get.call_count == 0


@pytest.mark.parametrize(
    ("context", "found", "error"),
    [
        (None, None, NO_AGENT), ({}, None, NO_AGENT), ({"agent_id": ""}, None, NO_AGENT), ({"agent_id": 7}, None, NO_AGENT),
        ({"agent_id": BONES}, None, NO_WRITE), ({"agent_id": BONES, "permission": "read"}, None, NO_WRITE),
        (CTX, SimpleNamespace(working_memory=None), NO_MEMORY),
    ],
    ids=["no-context", "empty-context", "blank-agent", "int-agent", "no-permission", "read-permission", "no-working-memory"],
)
async def test_a_call_without_an_agent_write_access_or_working_memory_changes_nothing(
    context: Any, found: Any, error: str,
) -> None:
    agents = MagicMock()
    agents.get.return_value = found
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(_settle("abc"), context)
    assert result.error == error and is_caller_input_error(TOOL_ID, error) is (error == NO_WRITE)
    assert agents.get.call_count == (1 if error == NO_MEMORY else 0)  # refused before any working memory is read


async def test_settling_needs_write_access_at_the_call_whatever_was_offered(tmp_path: Path) -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _stores(tmp_path) as s:
            cid = s.hold()
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))
            offered = registry.check_permission(
                BONES, TOOL_ID, ToolPermission.WRITE, agent_department="medical", agent_rank="ensign",
            )
            await permissions.issue_grant(BONES, TOOL_ID, ToolPermission.READ, is_restriction=True, reason="after the offer")
            restricted = await registry.check_and_invoke(BONES, TOOL_ID, _settle(cid, kept="own"), agent_department="medical")
            direct = await registry.get_tool(TOOL_ID).invoke(_settle(cid, kept="own"), {"agent_id": BONES})
            state = s.bones.working_memory.held_conflicts.get(cid).state
            rows = await s.rows()
    finally:
        await permissions.stop()
    assert offered  # premise: the executor's WRITE check would have offered it
    assert restricted.error == NO_WRITE and direct.error == NO_WRITE  # the registry's READ default let both through
    assert state is ConflictState.HELD and rows == []


# --- failure ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("sources", [[f"record:{MANUAL}"], []], ids=["settled", "refused"])
async def test_a_row_that_cannot_be_written_leaves_the_outcome_and_says_only_what_holds(
    tmp_path: Path, sources: list[str],
) -> None:
    async with _stores(tmp_path) as s:
        cid = s.hold()
        tool = BeliefConflictsTool(agents=s.agents, rule=s.rule("enforce"))
        with patch.object(s.log, "log", AsyncMock(side_effect=TimeoutError("busy"))):
            result = await tool.invoke(_settle(cid, sources=sources), CTX)
        entry = s.bones.working_memory.held_conflicts.get(cid)
    if sources:
        assert result.output.splitlines() == [f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1.", LOG_NOT_WRITTEN]
        assert entry.state is ConflictState.SETTLED
    else:  # a refusal keeps no sources anywhere, so its notice promises none
        assert result.error.splitlines() == [NO_COUNTED_SOURCE, "Sources: none given.", REFUSAL_NOT_LOGGED]
        assert (entry.state, entry.settled_source_ids) == (ConflictState.HELD, ())


async def test_a_judgement_that_raises_leaves_the_conflict_as_it_was() -> None:
    rule = _bare("enforce")
    tool, memory, cid = _alone(rule)
    with patch.object(rule, "judge", AsyncMock(side_effect=RuntimeError("defect"))):
        result = await tool.invoke(_settle(cid, sources=["event:1"]), CTX)
    assert result.error == UNAVAILABLE and memory.held_conflicts.get(cid).state is ConflictState.HELD


# --- the row (rule n, bounds) and persistence (rule j) -------------------------------------------------------------


_WORST = chr(0x1F4A1) + chr(0xE9) + '"' + chr(0x5C) + chr(0x01)  # 4, 2, 2, 2 and 6 bytes in the governed query's JSON
_TOKEN_LIKE = 'token=""' * 12  # the governed query's redaction writes each as token="[REDACTED]": the shown text grows


@pytest.mark.parametrize(
    ("text", "shown"),
    [("x" * 300, 16), (chr(0xE9) * 64, 16), (_WORST * 40, None), (_TOKEN_LIKE, None)],
    ids=["ascii", "two-byte", "worst", "token-like"],
)
async def test_the_row_reaches_the_governed_query_whole_and_carries_no_claim_value_or_topic(
    tmp_path: Path, text: str, shown: int | None,
) -> None:
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        rule = RetractionRule(
            mode="enforce", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
        verdicts = tuple(SourceVerdict(f"record:{n:02d}" + text, SourceKind.RECORD, Reason.NOT_FOUND) for n in range(16))
        assert await rule.record(agent_id=BONES, conflict_id="a" * 64, kept="other", outcome="refused", judgement=Judgement(verdicts))
        now = datetime.now(timezone.utc)
        batch = await log.query_governed(EventLogQuerySpec(  # what event_log_query hands an agent (event_log_query_tool.py:568)
            start_time=now - timedelta(hours=1), end_time=now + timedelta(minutes=1), category=SETTLEMENT_CATEGORY,
            event=SETTLEMENT_EVENT, correlation_id=None, agent_id=None, limit=10, order="oldest_first", aggregate="none"))
    finally:
        await log.stop()
    (row,) = batch.rows
    data = json.loads(json.dumps(row.data))
    assert batch.truncated is False and "_truncated" not in data  # the row's 4,096-byte cut (event_log.py:36) left it whole
    assert (row.event, row.agent_id, row.detail) == (SETTLEMENT_EVENT, BONES, "refused other no_counted_source 0/16")
    assert set(data) == {"conflict_id", "mode", "kept", "outcome", "judgement", "counted", "sources"}
    assert (data["conflict_id"], data["judgement"], data["counted"]) == ("a" * 64, "no_counted_source", 0)
    assert [source[1:] for source in data["sources"]] == [["record", "not_found"]] * 16  # every verdict, always
    given = [verdict.source_id[:MAX_LOGGED_ID_CHARS] for verdict in verdicts]
    texts = [source[0] for source in data["sources"]]
    kept = sum(1 for item in texts if item)
    shown_as = [bounded_json_payload(item)[0] for item in given]  # as the governed query shows a text (redacted)
    assert texts == shown_as[:kept] + [""] * (16 - kept)  # the last texts give way first; the rest as given, cut
    assert kept == shown if shown is not None else 0 < kept < 16


async def test_a_record_reached_through_a_link_is_judged_as_the_file_it_reaches(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        link = s.records.repo_path / "manuals" / "peer-alias.md"
        try:
            link.symlink_to(s.records.repo_path / PEER)
        except (OSError, NotImplementedError):
            pytest.skip("this host cannot create a symbolic link")
        judgement = await s.rule("enforce").judge(BONES, (BONES,), ["record:manuals/peer-alias.md"])
    assert [v.reason for v in judgement.verdicts] == [Reason.NOTEBOOK]


async def test_a_notebook_entry_whose_directory_is_spelled_otherwise_on_disk_reads_notebook(tmp_path: Path) -> None:
    root = tmp_path / "mixed"
    (root / "NoteBooks").mkdir(parents=True)  # the directory's spelling on disk; the store writes "notebooks/..."
    _record(root, MANUAL, "Scotty", "ship")
    cfg = MagicMock()
    cfg.repo_path = str(root)
    cfg.auto_commit = False
    records = RecordsStore(cfg)
    written = await records.write_notebook("Reyes", "warp-core", "coolant flow figures", department="engineering", classification="ship")
    folds = os.path.samestat(os.stat(root / "NoteBooks"), os.stat(root / "notebooks"))  # True where the filesystem folds case
    on_disk = Path(os.path.realpath(root / written)).relative_to(Path(os.path.realpath(root))).parts[0]
    rule = RetractionRule(
        mode="enforce", captain_counts=False, episodic_memory=None, records_store=records,
        reader=lambda _agent: ("Bones", "medical"), event_log=None,
    )
    judgement = await rule.judge(BONES, (BONES,), [f"record:{written}", "record:NoteBooks/Reyes/warp-core.md", f"record:{MANUAL}"])
    assert written == PEER  # premise: the real writer returns the lower-case spelling
    assert on_disk == ("NoteBooks" if folds else "notebooks")  # premise: realpath keeps the spelling on disk
    assert [v.reason for v in judgement.verdicts] == [
        Reason.NOTEBOOK, Reason.NOTEBOOK if folds else Reason.NOT_FOUND, Reason.COUNTED,
    ]


def _refuse_stat_of(monkeypatch: pytest.MonkeyPatch, blocked: Path) -> None:
    """``os.stat`` raises PermissionError for ``blocked`` alone and reads every other path as the real function does."""
    real = os.stat

    def stat(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
        if isinstance(path, (str, os.PathLike)) and Path(path) == blocked:
            raise PermissionError(13, "denied", str(path))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(os, "stat", stat)


async def test_notebook_identity_lookup_failure_reads_lookup_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    async with _stores(tmp_path) as s:
        written = await s.records.write_notebook(
            "Reyes", "coolant-flow", "coolant flow figures", department="engineering", classification="ship",
        )
        root = Path(os.path.realpath(s.records.repo_path))
        rule = s.rule("enforce")
        tool, memory, cid = _alone(rule)
        caplog.set_level(logging.WARNING, logger="probos.cognitive.retraction_rule")
        _refuse_stat_of(monkeypatch, root / "notebooks")
        judgement = await rule.judge(BONES, (BONES,), [f"record:{written}"])
        result = await tool.invoke(_settle(cid, sources=[f"record:{written}"]), CTX)
        monkeypatch.undo()
        rows = await s.rows()
    assert written.startswith("notebooks/")  # premise: the real writer put it under notebooks/
    assert [v.reason for v in judgement.verdicts] == [Reason.LOOKUP_FAILED] and judgement.counted == 0
    assert result.error.splitlines()[0] == NO_COUNTED_SOURCE
    assert memory.held_conflicts.get(cid).state is ConflictState.HELD
    assert [(r["data"]["outcome"], r["data"]["counted"]) for r in rows] == [("refused", 0)]
    warned = [r for r in caplog.records if r.levelno == logging.WARNING and "is a notebook" in r.getMessage()]
    assert len(warned) == 2 and written in warned[0].getMessage()


@pytest.mark.parametrize("blocked", ["manuals", "notebooks"])  # the record's first directory; the notebooks directory
async def test_an_identity_failure_for_an_ordinary_record_reads_lookup_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, blocked: str,
) -> None:
    async with _stores(tmp_path) as s:
        root = Path(os.path.realpath(s.records.repo_path))
        _refuse_stat_of(monkeypatch, root / blocked)
        judgement = await s.rule("enforce").judge(BONES, (BONES,), [f"record:{MANUAL}"])
        monkeypatch.undo()
    assert [v.reason for v in judgement.verdicts] == [Reason.LOOKUP_FAILED] and judgement.counted == 0


async def test_absent_notebooks_directory_lets_record_count(tmp_path: Path) -> None:
    root = tmp_path / "plain"
    _record(root, MANUAL, "Scotty", "ship")
    cfg = MagicMock()
    cfg.repo_path = str(root)
    cfg.auto_commit = False
    rule = RetractionRule(
        mode="enforce", captain_counts=False, episodic_memory=None, records_store=RecordsStore(cfg),
        reader=lambda _agent: ("Bones", "medical"), event_log=None,
    )
    judgement = await rule.judge(BONES, (BONES,), [f"record:{MANUAL}"])
    assert not (root / "notebooks").exists()  # premise: the tree has no notebooks directory
    assert [v.reason for v in judgement.verdicts] == [Reason.COUNTED]


async def test_a_settled_entry_keeps_its_side_and_sources_through_the_freeze_and_restore() -> None:
    tool, memory, cid = _alone(_bare("shadow"))
    result = await tool.invoke(_settle(cid, sources=["event:3"]), CTX)
    restored = AgentWorkingMemory.from_dict(memory.to_dict()).held_conflicts.get(cid)
    assert result.output.splitlines()[1] == LOG_NOT_WRITTEN  # no event log in this rule
    assert (restored.state, restored.kept.value, restored.settled_source_ids) == (ConflictState.SETTLED, "other", ("event:3",))


# --- the consumer: the agentic executor's offer, and wiring (rules d, h, k) ----------------------------------------


class _SettleLLM:
    """One settle call adopting the other claim on the manual, then a final answer."""

    def __init__(self, conflict_id: str) -> None:
        self.conflict_id, self.requests = conflict_id, []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments=_settle(self.conflict_id, sources=[f"record:{MANUAL}"]), id="settle-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="settled", tokens_used=1, content_blocks=[TextBlock(text="settled")])


async def _turn(llm: Any, runtime: Any, agent_id: str, department: str) -> Any:
    return await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id=agent_id, instructions="Work the task.", task_text="Settle the held conflict.",
        runtime=runtime, department=department, rank="ensign", max_iterations=3, tier="standard",
    )


async def test_the_executor_offers_the_tool_once_registered_and_hands_its_answer_on(tmp_path: Path) -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _stores(tmp_path) as s:
            cid = s.hold()
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)
            before = _NoToolLLM()
            await _turn(before, runtime, BONES, "medical")
            missing = await registry.check_and_invoke(BONES, TOOL_ID, _settle(cid), agent_department="medical")
            assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))
            llm = _SettleLLM(cid)
            outcome = await _turn(llm, runtime, BONES, "medical")
            outsider = _NoToolLLM()
            await _turn(outsider, runtime, "guest-1", "hospitality")
            state = s.bones.working_memory.held_conflicts.get(cid).state
    finally:
        await permissions.stop()
    assert before.requests[0].tools == []  # not registered (the flag off): not offered
    assert missing.error == f"Tool '{TOOL_ID}' not found"
    offered = {tool["function"]["name"]: tool["function"]["description"] for tool in llm.requests[0].tools}
    assert offered[TOOL_ID].endswith("keeping your own claim needs none.")
    assert f"Settled [{cid}] in favour of the other claim" in llm.requests[1].prompt
    assert outcome.denied_tools == [] and outcome.stopped_reason == "complete" and state is ConflictState.SETTLED
    assert outsider.requests[0].tools == []
    assert TOOL_ID in _GATED_TOOL_IDS and TOOL_ID not in PLAN_MODE_TOOL_IDS
    assert tool_tier(TOOL_ID, reads_confined=True) == TIER_CRITICAL


@pytest.mark.parametrize("armed", [True, False], ids=["armed", "off"])
async def test_the_runtime_registers_the_tool_before_phase_8_only_when_armed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, armed: bool,
) -> None:
    seen: list[bool] = []
    original = finalize_module.finalize_startup

    async def _recording(*, runtime: Any, config: Any) -> Any:
        seen.append(runtime.tool_registry.get(TOOL_ID) is not None)
        return await original(runtime=runtime, config=config)

    monkeypatch.setattr(finalize_module, "finalize_startup", _recording)
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    memory.get_by_ids = AsyncMock(return_value=[])
    config = SystemConfig(belief_revision=BeliefRevisionConfig(open_conflicts_enabled=armed, retraction_rule="enforce"))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        assert seen == [armed]  # at Phase 8's entry, before the proactive loop starts
        registration = rt.tool_registry.get(TOOL_ID)
        assert (registration is not None) is armed
        if armed:
            agent = next(a for a in rt.registry.all() if isinstance(getattr(a, "working_memory", None), AgentWorkingMemory))
            held = agent.working_memory.held_conflicts.hold(agent.id, "warp-core", ConflictClaim("mine"), ConflictClaim("theirs"))
            reads_before = memory.get_by_ids.await_count
            result = await registration.tool.invoke(
                _settle(held.entry.conflict_id, sources=["episode:e1"]), {"agent_id": agent.id, "permission": "write"},
            )
            assert result.error.splitlines()[0] == NO_COUNTED_SOURCE  # enforce, read from the config
            assert memory.get_by_ids.await_count == reads_before + 1  # the runtime's episodic memory
            (row,) = await rt.event_log.query(category=SETTLEMENT_CATEGORY)  # the runtime's event log
            assert row["agent_id"] == agent.id
    finally:
        await rt.stop()


async def test_the_fields_default_off_refuse_other_values_and_registration_refuses_what_it_should() -> None:
    config = BeliefRevisionConfig()
    assert (config.retraction_rule, config.captain_counts_as_source) == ("off", False)
    for value in ("on", "", "Shadow", None, 1):
        with pytest.raises(ValidationError):
            BeliefRevisionConfig(retraction_rule=value)
    with pytest.raises(ValidationError):
        BeliefRevisionConfig(captain_counts_as_source="maybe")
    with pytest.raises(ValueError):
        _bare("on")
    agents, rule = AgentRegistry(), _bare("enforce")
    registry = ToolRegistry()
    assert register_belief_conflicts_tool(registry, enabled=False, agents=agents, rule=rule) is False
    assert register_belief_conflicts_tool(registry, enabled=MagicMock(), agents=agents, rule=rule) is False
    assert register_belief_conflicts_tool(None, enabled=True, agents=agents, rule=rule) is False
    assert register_belief_conflicts_tool(registry, enabled=True, agents=None, rule=rule) is False
    assert register_belief_conflicts_tool(registry, enabled=True, agents=agents, rule=None) is False
    assert registry.get(TOOL_ID) is None
    assert register_belief_conflicts_tool(registry, enabled=True, agents=agents, rule=rule) is True
    assert register_belief_conflicts_tool(registry, enabled=True, agents=agents, rule=rule) is False


@pytest.mark.parametrize("captain", [False, True], ids=["field-false", "field-true"])
@pytest.mark.parametrize("mode", ["off", "shadow", "enforce"])
def test_the_description_states_the_mode_and_costs_at_most_260_tokens(mode: str, captain: bool) -> None:
    text = BeliefConflictsTool(agents=MagicMock(), rule=_bare(mode, captain=captain)).description
    ending = {
        "off": "Settling is not available at present.",
        "shadow": "how each source was judged is recorded with it.",
        "enforce": "keeping your own claim needs none.",
    }[mode]
    assert text.endswith(ending)
    assert ("a direct message or correction labelled as the Captain's counts" in text) is captain
    assert "from the Captain" not in text  # a label, not an authenticated sender (review round 1, finding 5)
    assert len(text) / 4 <= 260  # agent_working_memory.CHARS_PER_TOKEN
```

### Section 8: trackers (P-T1, P-T2)

These anchor exactly as S1's and S2a's do (S1 section 6, Section 4; S2a section 6, Section 8): each SEARCH is the heading and its blank line, and each REPLACE keeps it, so S2b1's entry lands above S2a's and S1's. S1 and S2a are applied first in this batch.

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1427 S2b1 (YYYY-MM-DD), #2075 -- a crew member settles a held belief conflict through a crew tool, and adopting the other claim needs a cited source that counts, behind settings that are off.**
- **Change.** New crew tool `belief_conflicts` (`tools/belief_conflicts_tool.py`), action `settle`, registered while `belief_revision.open_conflicts_enabled` is true and offered to the six crew departments. New module `cognitive/retraction_rule.py`: it judges each cited source (an episode of the agent's own, a Ship's Records path, an event log row), and writes one event log row per settle call (category `belief_revision`, event `held_conflict_settle`) with each source as given and how it was judged. New settings `belief_revision.retraction_rule` (off, shadow, enforce; off by default) and `belief_revision.captain_counts_as_source` (false by default). The rule checks kind, existence and the agent's right to read, not relevance; a record is judged by the file its path reaches, so another spelling of a notebook path still reads as a notebook entry, and a record whose directory identity cannot be read does not count. The tool refuses a call that does not carry write access to it. The row is kept within the governed query's row size as that query shows it, redaction included. Conditions: the module docstrings of both new modules. Contract `prompts/ad-1427-s2b1-settle-tool-and-retraction-rule.md`.
- **The Captain sees.** Nothing while `belief_revision.open_conflicts_enabled` is false (the default). Armed with `retraction_rule` at off, crew members are offered the tool and settling is refused. At shadow, settlements apply and `/log belief_revision` in the shell lists their rows, each with a detail such as "settled other no_counted_source 0/1". At enforce, adopting the other claim with no counted source is refused and the conflict stays held. The hold and list actions are slice 2b2.
- Tests `tests/test_ad1427_s2b1_settle_and_retraction_rule.py` (25 functions, 60 cases, new); pins updated in `tests/test_ad1270e1_config_facade.py` (field definitions 1918 to 1920), `tests/test_ad1152_agentic_correlation.py` (the section's two new fields), `tests/test_ad1195_eventlog_pair_freeze.py` (the new event log pair) and `tests/test_ad1156_plan_execute_mode.py` (the tool is withheld in plan mode).

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1427 S2b1 -- settling a held belief conflict needs a cited source that counts (YYYY-MM-DD, #2075)
- **The rule.** Adopting the other claim of a held conflict needs a cited source that counts; keeping one's own claim is not judged. An episode counts from the agent's own memory when it is not a message and its source label is direct, ship_records, briefing or reflection; a Captain-labelled direct message or correction (the runtime's label, not an authenticated sender) counts only while `belief_revision.captain_counts_as_source` is true. A Ship's Records path counts when the agent may read the file it reaches and that file is not a crew notebook entry. An event log row counts when it exists and is not a settlement row. Modes: off, shadow, enforce. Conditions: the module docstring of `cognitive/retraction_rule.py`.
- **Why.** Acceptance line 2 of #2075: the 2026-11-28 failure was crew adopting a correction that cited nothing. Who sent a correction is not its source, so messages, Ward Room posts, chat and notebook entries do not count, and every secondhand episode reads secondhand because no episode field records what it cites.
- **The log.** The hash-chained event log, not the belief shadow ledger (whose trigger check and schema version would need a version-2 file). Rows carry the agent, the conflict id, the mode, the side, the outcome and each source as given with its verdict, and no claim value or topic, because agents granted `event_log_query` can read them. AD-541's recall cross-check is unchanged: it marks a recalled episode verified when the agent's newest persisted EventLog row other than an `intended_actions` row lies within 120 s of it, whatever that row records (a settlement row as much as the `tool_started` and `tool_invoked` rows of any tool call); an older row inside the window does not count, and an agent with only `intended_actions` rows has none; an allow-list of action categories for it is a follow-up on #2075.
- **Rejected.** A settle action without the rule; the belief shadow ledger or a new store as the log; judging relevance; an event id for the Captain's message (his message is recorded as an episode in the agent's own memory); `retraction_rule` defaulting to shadow.

```

## 7. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check with S1's and S2a's; executed in the oracle, section 18: 40 files, 2,779 tests in three processes, about 10.5 minutes at `-n 0`; before the two regenerators exactly three tests are red, named in section 18. Run it with a bound of 20 minutes, split in two processes if a tool limit needs it, Revision note O3):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1427_s2a_divergence_conflicts.py tests/test_ad1427_s1_held_conflicts.py tests/test_ad1426_s1_belief_shadow.py tests/test_ad1426_s2_episode_contradictions.py tests/test_ad1426_s3_observable_mismatch.py tests/test_ad1426_s4_corroboration_tool.py tests/test_ad1139_oracle_query_tool.py tests/test_ad1140_publish_finding.py tests/test_ad1153_browser_agentic_loop.py tests/test_ad628i_drill_query_tool.py tests/test_bf1015_s1_read_record.py tests/test_ad1356_s2_tool_effect_table.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1156_plan_mode_scope.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad1195_durable_event_seam.py tests/test_bf984_recall_gate_coverage.py tests/test_ad1270e1_config_facade.py tests/test_ad1185_config_profiles.py tests/test_config_reference_current.py tests/test_ad1270e2f_knowledge_models.py tests/test_ad1152_agentic_correlation.py tests/test_layer_boundaries.py tests/test_ad1375_s1a_conclusions_and_census.py tests/test_ad1184_ad_ledger.py tests/test_ad521_swe_pipeline_separation.py tests/test_ad566e_collective_tests.py tests/test_ad566d_domain_tests.py tests/test_ad722b_5a_federation_telemetry_relay.py tests/test_ad731a_1c_auto_resolve.py tests/test_ad828_startup_incomplete.py tests/test_bf908_crew_scope_token.py tests/test_issue1419_failed_start_rollback.py tests/test_ad1360_s1_cycle_trace.py tests/test_ad1375_s1b_recall_and_practice.py tests/test_bf1019_drift_scheduler_first_check.py tests/test_ad1239_mcp_before_the_browser.py tests/test_ad1279_fault_finds_its_trace.py tests/test_ad1190_delegation_tree_budget.py -q -n 0 -p no:randomly
```

(Review round 1 added six AD-541 and BF-934 recall files for Section 6b; review round 2 drops them with Section 6b: `cognitive_agent.py` is not changed. The command lists 40 files again.)

**How the set is built** (rules h, i and l):
- the new file; S1's and S2a's files (the consumers of `settle` and the holder the new tests drive);
- every test file that constructs `BeliefRevisionConfig` (the four AD-1426 files, S2a's) or pins its dump (`test_ad1152_agentic_correlation.py`, updated by P-C5);
- every test file that imports `_GATED_TOOL_IDS` (5 files, A8) and the AD-1426 S4 file (the runtime site and the dispatch block next to the new ones); `test_ad1139_oracle_query_tool.py` (its harness is imported);
- the tool tables: `test_ad1356_s2_tool_effect_table.py` (the new id is in no set, so critical), the two plan-mode files (the id is not in `PLAN_MODE_TOOL_IDS`);
- the EventLog censuses: `test_ad1195_eventlog_pair_freeze.py` (P-E1) and `test_ad1195_durable_event_seam.py` (the routed pairs);
- `test_bf984_recall_gate_coverage.py` (a census of production calls by name; the new `get_by_ids` call is not one of the names it pins, A9);
- the config gates, the layer test (`cognitive` imports `knowledge` and `types`, allowed, `test_layer_boundaries.py:45-57`; `tools` is no layer in `LAYER_MAP`, `:16-27`), the stasis census (the new code computes no wall age) and the ledger test;
- (added by the oracle, O3) every test that reads the source of the two edited functions: `inspect.getsource(ProbOSRuntime.start)` (8 files), an AST of `runtime.py` (3 files) and `inspect.getsource(WorkItemAgenticExecutor._run_reserved)` or of the class (3 files; the fourth, `test_ad1156_plan_execute_mode.py`, is above).

**Rule (l): literals added or whose meaning changes, each grepped in `tests/` and `src/`:**

| Literal | Hits before this slice | Disposition |
|---|---|---|
| `belief_conflicts`, `retraction_rule`, `captain_counts_as_source`, `RetractionRule`, `held_conflict_settle` | none (A1) | new |
| `belief_revision` as an EventLog category | none: every `event_log.log` pair is in the census (`test_ad1195_eventlog_pair_freeze.py:47-136`) and none uses it | new pair, frozen by P-E1 |
| a config field count | `test_ad1270e1_config_facade.py` (`field_definitions == 1918` after S2a) | updated to 1920 (P-C4) |
| model and name counts | `test_ad1270e1_config_facade.py:1539-1542`, `:1608-1609`, `:1851` (S2a's census) | unchanged: no new model or public name. Executed: the facade check moves only `field_definitions` and `canonical_dump_leaves` among the counts (section 6, Section 5) |
| default-false boolean census | `config-profiles.yaml` (after S2a) | updated (P-C2), with a row (P-C3) |
| `_GATED_TOOL_IDS` membership | 5 test files, each a membership or subset assertion (A8) | unchanged; the new file asserts the new member |
| the offered tool list | tests that assert `tools == []` with nothing registered | unchanged: the new block adds only when the tool is registered |
| `bounded_json_payload` (review round 2: a new caller in `retraction_rule.py`) | `substrate/durable_events.py:39`, `:591` (its one `src` caller before this slice; Grep `bounded_json_payload` over `src`); `tests/test_ad1195_durable_event_seam.py:49`, `:303`, `:878`, `:1691`, `:1829` (direct uses); no test counts its callers | unchanged; the new row test calls it to state what the reader shows |
| plan-mode and effect-table sets | `agent_mode.py:68-86`, `effect_tiers.py:34-48` and their tests | the two source sets unchanged by design (R7). The plan-mode census `test_ad1156_plan_execute_mode.py:936-950` requires each offered id to be allowed or listed in its `_WITHHELD` (`:81-84`): updated by P-W1 (Section 6a; O1) |

**Census tests that could change their count (rule i):** no test counts modules under `src` or tools in a registry with every flag off (the registration returns False). The EventLog census changes and is updated (P-E1). The `Episode(` censuses (`test_bf938_episode_source_guard.py`, `test_ad1360_s2b_direct_producer_guard.py`) count production constructions; the new source constructs none. `test_bf984_recall_gate_coverage.py:152-196` pins callers of `recall_for_agent_scored` only.

**Preflight:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1427-s2b1`, after the regenerators. What this slice changes:

| Check | Expected (the orchestrator runs the preflight; the bridge denies it to the oracle) |
|---|---|
| import origin | unchanged |
| config reference | changes: regenerated with the two new fields and the amended description |
| config profiles | changes: P-C2 census and P-C3 row; `check_config_profiles.py:233` requires the `evidence_to_promote` P-C3 gives; `retraction_rule` is a string and takes no row (`:283-287`) |
| config facade | changes: baseline regenerated (the seven differences of section 6, Section 5; `field_definitions` 1920); its count test updated (P-C4) |
| AD ledger | green after `gen_ad_ledger.py` (Section 8 adds two entries) |
| seam contracts | unchanged: nothing under `docs/development/seams` names the gated tools, `BeliefRevisionConfig` or an EventLog write (A4) |
| architecture fitness | no new row: `WorkItemAgenticExecutor` and `ProbOSRuntime` already carry their size rows (`architecture-baseline.yaml:366-372` for the first); the new classes are small; no `connect`, no `create_task` |
| store registry | unchanged: no new store; rows go to the existing EventLog |
| compile | green |

**B1, red on base** (the new test file against the tree with S1 and S2a applied and this slice not): executed; collection fails with `ModuleNotFoundError: No module named 'probos.cognitive.retraction_rule'` at the test file's line 31, as predicted (the S2a import at line 22 succeeds).

**Mutation table** (executed in the oracle call, on the oracle tree with S1, S2a and this slice applied: the campaign of record, section 18, Table O-M). Each mutant replaces the anchor text in place and is restored before the next. K1: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2b1_settle_and_retraction_rule.py -q -n 0 -p no:randomly --tb=no -rf --timeout=60`. "Killed by" below was the prediction; Table O-M gives the executed killers (every prediction held; M8 is retired, O4).

| # | File | Anchor (unique) | Mutant | Property | Killed by (predicted) |
|---|---|---|---|---|---|
| M1 | retraction_rule.py | `if mode not in MODES:` + its raise | drop both lines | an unknown mode is refused | fields test |
| M2 | retraction_rule.py | `if own_ids.isdisjoint(getattr(episode, "agent_ids", None) or ()):` + return | drop both | another agent's episode is not found | source table (`ep-reyes`) |
| M3 | retraction_rule.py | `if channel in _CAPTAIN_CHANNELS and getattr(anchors, "trigger_agent", "") == "captain":` | `if getattr(anchors, "trigger_agent", "") == "captain":` | the Captain needs his channel | source table, Captain test (`ep-action-from-captain`) |
| M4 | retraction_rule.py | `return Reason.COUNTED if captain_counts else Reason.CAPTAIN_NOT_COUNTED` | `return Reason.COUNTED` | **the Captain's field** | source table, Captain test [field-false] |
| M5 | retraction_rule.py | `if channel in _MESSAGE_CHANNELS or trigger_type == "direct_message":` | `if channel in _MESSAGE_CHANNELS:` | a direct-message trigger is a message | source table (`ep-action-from-captain`) |
| M6 | retraction_rule.py | `_MESSAGE_CHANNELS = frozenset({"dm", "ward_room", "chat"})` | drop `"ward_room", ` | a Ward Room episode is a message | source table (`ep-ward`) |
| M7 | retraction_rule.py | `if label == MemorySource.SECONDHAND.value:` + return | drop both | secondhand reads secondhand | source table |
| M8 | retraction_rule.py | ~~`label = label.value if isinstance(label, MemorySource) else label`~~ | retired: the line is removed from Section 1 (O4) | (a member label counts by value: holds without the line; the label test's `m` case pins it) | survived as an equivalent mutant |
| M9 | retraction_rule.py | `MemorySource.DIRECT.value, MemorySource.SHIP_RECORDS.value,` | drop `MemorySource.DIRECT.value, ` | direct counts | source table (`ep-direct`) |
| M10 | retraction_rule.py | `if path.startswith("/") or ":" in path:` + return (R1-1) | drop both | an absolute or drive path reads nothing | source table (`manual`, `rooted` count) |
| M10a | same line | drop `path.startswith("/") or ` | a path rooted without a drive reads nothing | source table (`rooted`, every platform) |
| M10b | same line | drop ` or ":" in path` | a drive path reads nothing | source table (`manual`; Windows only: elsewhere `manual` starts with `/`) |
| M11 | retraction_rule.py | `in_notebooks = _in_notebooks(target, root)` (R1-1, R2-1; anchor moved by R3-1) | `in_notebooks = target.relative_to(root).as_posix().startswith("notebooks/")` (round 1's check) | **the notebook check judges the directory, not its spelling on disk** | mixed-case test (Windows: the directory spelled `NoteBooks` on disk; elsewhere the mutant is equivalent, the store writing a separate `notebooks`). Executed in the round-2 call: killed by that test alone |
| M11a | retraction_rule.py | `return os.path.samestat(first, notebooks)` (R2-1; split by R3-1) | `return parts[0] == NOTEBOOKS_DIR` | the comparison is by file identity, not by name | mixed-case test (Windows) |
| M12 | retraction_rule.py | `if in_notebooks:` + `return Reason.NOTEBOOK` | drop both | **a notebook entry does not count** | acceptance test (`notebook` refusal), shadow test, source table |
| M13 | retraction_rule.py | `not record_is_readable(` clause | drop the clause (keep the dict check) | the frontmatter rule applies | source table (`anonymous`, dept-note) |
| M14 | retraction_rule.py | `if not (body.isascii() and body.isdigit())` | `if not body.isdigit()` | an ASCII digit id only | source table (`event:²`) |
| M15 | retraction_rule.py | `return Reason.SETTLEMENT_ROW if rows[-1].get("category") == SETTLEMENT_CATEGORY else Reason.COUNTED` | `return Reason.COUNTED` | a settlement row is no source | source table |
| M16 | retraction_rule.py | `episodes = await self._episodes.get_by_ids(list(dict.fromkeys(ids)), for_evidence=True)` | drop `, for_evidence=True` | the evidence filter applies | source table (kwargs) |
| M17 | retraction_rule.py | `except Exception:` in `_fetch_episodes` | `except ZeroDivisionError:` | a failed lookup counts nothing | lookups test |
| M18 | retraction_rule.py | `[verdict.source_id[:MAX_LOGGED_ID_CHARS], verdict.kind.value, verdict.reason.value]` | drop `[:MAX_LOGGED_ID_CHARS]` | the row is bounded | row test [ascii] (texts uncut, then blanked: not 16 shown) |
| M19 | retraction_rule.py | `except Exception:` in `record` | `except ZeroDivisionError:` | a failed row leaves the settlement | row-failure test |
| M20 | belief_conflicts_tool.py | `if self._rule.mode == "off":` + return | drop both | **off settles nothing** | off test |
| M21 | belief_conflicts_tool.py | `if self._rule.mode == "enforce" and side is ClaimSide.OTHER and not judgement.counted:` | `if False:` | **enforce refuses an unsourced correction** | acceptance test, lookups test |
| M22 | same line | drop `side is ClaimSide.OTHER and ` | keeping one's own claim is not refused | keep-own test |
| M23 | belief_conflicts_tool.py | `judgement = not_judged(sources)` | `judgement = await self._rule.judge(agent_id, (agent_id,), sources)` | keeping one's own claim reads no store | keep-own test (counts) |
| M24 | belief_conflicts_tool.py | `agent = self._agents.get(agent_id)` | `agent = next(iter(self._agents.all()), None)` | **the calling agent's memory alone** | own-memory test (`stranger`) |
| M25 | belief_conflicts_tool.py | `if text and text not in found:` | `if text:` | a repeated source is judged once | keep-own test |
| M26 | belief_conflicts_tool.py | `if type(value) is not list or len(value) > MAX_SOURCE_IDS:` | `if type(value) is not list:` | at most 16 sources | inputs [17-sources], [64-sources] |
| M27 | belief_conflicts_tool.py | `except Exception:` around `judge` | `except ZeroDivisionError:` | a judgement that raises changes nothing | judge-raises test |
| M28 | belief_conflicts_tool.py | `if enabled is not True or tool_registry is None or agents is None or rule is None:` | `if tool_registry is None or agents is None or rule is None:` | **registered only while armed** | fields test |
| M29 | belief_conflicts_tool.py | `if self._rule.captain_counts else "a direct message, one labelled as the Captain's included"` (anchor as R1-5 left it) | swap the arms | the text states the field | description test |
| M30 | agentic_dispatch.py | the P-D2 block | delete the `if` block, keep `belief_conflict_ids: list[str] = []` | **the executor offers it** | executor test |
| M31 | runtime.py | `enabled=self.config.belief_revision.open_conflicts_enabled,` | `enabled=True,` | registered only while armed | runtime test [off] |
| M32 | runtime.py | `mode=self.config.belief_revision.retraction_rule,` | `mode="shadow",` | the mode is the config's | runtime test [armed] |
| M33 | runtime.py | `episodic_memory=self.episodic_memory,` | `episodic_memory=None,` | the runtime's episodic memory | runtime test [armed] |
| M34 | runtime.py | `event_log=self.event_log,` | `event_log=None,` | the runtime's event log | runtime test [armed] |
| M35 | knowledge.py | `retraction_rule: Literal[...]` + `default="off",` | `default="enforce",` | **off by default** | fields test |
| M36 | knowledge.py | `captain_counts_as_source: bool = Field(` + `default=False,` | `default=True,` | false by default | fields test |
| M37 | retraction_rule.py | `if not target.is_relative_to(root) or not target.is_file():` (R1-1) | drop `not target.is_relative_to(root) or ` | a file outside the tree reads nothing | source table (`../outside.md`: `relative_to` raises) |
| M38 | same line | drop ` or not target.is_file()` | a directory reads nothing | source table (`record:manuals`: the read raises, `lookup_failed`) |
| M39 | retraction_rule.py | the `try:` around `target = Path(os.path.realpath(root / path))` and its `except (OSError, RuntimeError, ValueError):` + return (R1-1) | keep only the assignment | a name the filesystem refuses reads nothing | source table (the NUL row). Executed in section 23: **survived** on Windows, where it is equivalent (`ntpath.realpath` does not raise for a NUL, and `is_file()` is False); on POSIX `realpath` raises `ValueError` (section 20, 5a), so the NUL row would fail there (reasoned, not run) |
| M40 | retraction_rule.py | `while shown and _row_bytes(agent_id, detail, data) > MAX_ROW_BYTES:` (R1-4) | `while False:` | **the row reaches the governed query whole** | row test [worst] |
| M41 | retraction_rule.py | `text = json.dumps(shown, ensure_ascii=False, sort_keys=True, separators=(",", ":"))` (R1-4; R2-3 renamed `row` to `shown`) | `ensure_ascii=True` | the row is measured as the reader measures it | row test [two-byte]. Executed in the round-2 call: killed by [two-byte] alone |
| M42 | retraction_rule.py | `sources[shown][0] = ""` (R1-4) | `sources[0][0] = ""` | the last texts give way first, every verdict kept | row test [worst] |
| M43 | belief_conflicts_tool.py | `if context.get("permission") not in _WRITE_GRANTS:` + return (R1-2) | drop both | **settling needs write access at the call** | permission test; no-agent [no-permission], [read-permission] |
| M44 | belief_conflicts_tool.py | `_WRITE_GRANTS = frozenset({ToolPermission.WRITE.value, ToolPermission.FULL.value})` | drop `ToolPermission.WRITE.value, ` | write is enough | acceptance test, every test that passes `CTX` |
| M45 | belief_conflicts_tool.py | `[] if logged else [REFUSAL_NOT_LOGGED]` (R1-6) | `[] if logged else [LOG_NOT_WRITTEN]` | a refusal's notice promises nothing | row-failure [refused] |
| M46 | belief_conflicts_tool.py | `"a direct message or correction labelled as the Captain's counts; any other direct message"` (R1-5) | `"a direct message or correction from the Captain counts; any other direct message"` | the text says label, not sender | description test [field-true] |
| M47 to M49 | ~~cognitive_agent.py~~ | retired: Section 6b is dropped in review round 2 (R2-D) | | | |
| M50 | retraction_rule.py | `shown = {key: bounded_json_payload(value)[0] for key, value in row.items()}` (R2-3) | `shown = row` (round 1's measure) | **the row is measured as the reader shows it, redaction included** | row test [token-like]. Executed in the round-2 call: killed by [token-like] alone, the reader returning `data={'_truncated': True}`, `truncated=True` |
| M51 | retraction_rule.py | `except (FileNotFoundError, NotADirectoryError):` in `_in_notebooks` (R3-1) | `except OSError:` (round 2's clause) | **only a notebooks directory that does not exist reads "no notebook"; any other failure to read its identity is a failed lookup** | `test_an_identity_failure_for_an_ordinary_record_reads_lookup_failed[notebooks]`. Executed in the round-3 call: killed by that case alone (`counted` for `lookup_failed`). Not by `test_notebook_identity_lookup_failure_reads_lookup_failed`: for a notebook entry the first directory is the notebooks directory, so the unguarded first `os.stat` raises before the clause (measured: M51 survived a run whose only new killer was that test) |
| M52 | retraction_rule.py | `return Reason.LOOKUP_FAILED` after the WARNING in `_record_reason`'s `except OSError:` (R3-1) | `return Reason.COUNTED` | **a directory identity that cannot be read counts nothing** | `test_notebook_identity_lookup_failure_reads_lookup_failed`, `test_an_identity_failure_for_an_ordinary_record_reads_lookup_failed[manuals]` and `[notebooks]`. Executed in the round-3 call: killed by those three cases |

Not in the table, with the reason:
- `records_store=self._records_store` and `reader=partial(records_reader_for, self)` in `runtime.py`: the runtime test drives an episode source only, and a started test runtime's records store is not seeded. Review property 4 (section 10) covers both.
- `or reader[0] == _UNRESTRICTED_READER` in `_reader_for`: equivalent while `record_is_readable` gates every record the reader reads (`read_record_tool.py:6-9`: never looser than `read_entry`); kept as a guard, mirroring `read_record_tool.py:273-278`.
- the log lines: no property rests on their text, except that the R3-1 WARNING names the record (`test_notebook_identity_lookup_failure_reads_lookup_failed` finds it by the words `is a notebook` and the record's path).
- (R1-1) the `try`/`except Exception` around `Path(os.path.realpath(self._records.repo_path))`: dropping it turns `lookup_failed` into the tool's `UNAVAILABLE` for a store whose tree cannot be located; both leave the entry held and count nothing, and no property rests on the difference. `read_entry(canonical, ...)` rather than the given spelling: equivalent, because `read_entry` resolves the same file (`records_store.py:1541`, `:1928`); the canonical path is passed so the file read is the file judged.
- (R1-4) the value of `MAX_ROW_BYTES` (3,840): the row test pins that the worst row reaches the reader whole and that ASCII and two-byte rows keep all 16 texts; a mutant that moves the value by a few bytes is not separable without a row tuned to the boundary. `"surrogatepass"` in `_row_bytes`: it keeps a lone surrogate in a source from raising inside `record` (where `except Exception` would catch it and the row would go unwritten); no test supplies one (section 20, item 6).
- (R2-1) `if len(parts) < 2: return False` in `_in_notebooks`: equivalent, because a file directly under the tree is not the notebooks directory, so `samestat` is False for it anyway; kept to skip two `stat` calls. (R3-1) The `return False` under `except (FileNotFoundError, NotADirectoryError):`: its mutant `return True` would read every record in a tree without a notebooks directory as `notebook` (the refusing direction, never a count); `test_absent_notebooks_directory_lets_record_count` asserts `counted` in such a tree, so it would fail under that mutant (reasoned from the test, not run in the round-3 call: the call ran M51 and M52 only).

**Operation counts (rule f).** The source table counts one `get_by_ids` call for ten episode sources, two `read_entry` calls (the canonical paths `manuals/coolant.md` and `reports/private-log.md`) and three `get_event_chain` calls for 31 sources; the keep-own test counts none of the three. Inputs past 16 sources (17 and 64, four times the 16 expected) are refused before any read.

## 8. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** S1 and S2a are applied and their focused commands green. `git rev-parse HEAD`; `git diff --stat HEAD` shows only S1's and S2a's files, the three contracts and any batch-mate's files. A Glob for `src/probos/cognitive/retraction_rule.py`, `src/probos/tools/belief_conflicts_tool.py` and `tests/test_ad1427_s2b1*` returns nothing. A Grep for `belief_conflicts|retraction_rule|captain_counts_as_source|held_conflict_settle` in `src`, `tests` and `docs/development` returns nothing (A1).
2. **Apply** Sections 1 to 8. Checkpoint: `pytest --collect-only -q tests/test_ad1427_s2b1_settle_and_retraction_rule.py` lists 56.
3. **Regenerate** the config reference and the facade baseline (section 4).
4. **Focused command and preflight** (section 7).
5. **Mutation campaign** only for a source file that differs from its block (section 7).
6. **Trackers.** Substitute `YYYY-MM-DD` in P-T1 and P-T2. Run `gen_ad_ledger.py`, then `--check`, then `git diff --check`.
7. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 17 files (13 code, config, docs and test, 4 trackers), none with more than 200 deletions.

## 9. Gate (main session only)

1. Merge main into the branch first. Then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command on the frozen candidate (with S1's and S2a's, as one consolidated check for the batch).
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label <batch label>` and repair each cheap failure. Then make the commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label <batch label> --receipt logs/gates/<batch label>.receipt.json`, once for the batch.
5. Before the merge into main, run `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it.

## 10. Review (`git diff --cached`)

Brief the Diff Reviewer (security and data-integrity sensitive: also the Copilot `Diff Reviewer`) with properties to verify:
1. With `open_conflicts_enabled` false (the default): `register_belief_conflicts_tool` returns False before touching the registry, the dispatch block finds no tool, and no existing caller's output changes.
2. With `retraction_rule` off: `invoke` returns `SETTLE_OFF` before any working memory is read. With enforce: adopting the other claim with zero counted sources returns the refusal, the entry stays held and one row is written; keeping one's own claim is not judged in any mode.
3. The tool reads the working memory of `context["agent_id"]` alone (`self._agents.get(agent_id)`), no parameter names an agent, and the tool reads no EventLog row. An episode counts only when its `agent_ids` hold the agent's slot or sovereign id; a record only through `read_entry` plus `record_is_readable` with the agent's reader, never the unrestricted reader.
4. `runtime.py` passes the runtime's own episodic memory, records store, `records_reader_for` bound to the runtime, and event log; the registration sits after AD-1426 S4's and before Phase 8.
5. A Captain-labelled episode counts only on the `dm` or `feedback` channel with trigger agent `captain`, and only while `captain_counts_as_source` is true; every other message channel, and `direct_message` on any channel, reads `message`. No text calls the label an authenticated sender.
6. A record is judged by the file its path reaches (resolved under `RecordsStore.repo_path`, links followed): every spelling of a notebook entry's path, a link to it included, reads `notebook`, and so does a file under a notebook directory spelled otherwise on disk where the filesystem folds case (the directory compared by device and file id, `os.path.samestat`, not by name); a failure to read either directory's identity, other than a notebooks directory that does not exist, reads `lookup_failed` and is logged at WARNING, never `counted` (R3-1); a path outside the tree, absolute, with a drive or reaching no file is not read; `read_entry` reads the canonical path.
7. The row carries no claim value or topic; each source is cut to 96 characters, and the row reaches `query_governed` whole (its JSON at most `MAX_ROW_BYTES` as that reader shows and measures it, each value through `bounded_json_payload` first, so redaction that lengthens a text is counted; the last texts blanked first, every verdict kept); a failed write leaves the outcome, and only a settlement's notice says the entry keeps the sources.
10. **The tool refuses a call without write or full in `context["permission"]`** before reading any working memory, whether it came through the executor, `check_and_invoke` or `ToolContext.invoke`, and whatever the offer saw.
11. **`cognitive_agent.py` is not in the diff** (Section 6b dropped, R2-D); AD-541's cross-check reads the agent's newest persisted row other than an `intended_actions` row as at the base.
8. Every condition stated in a docstring, comment, config description, the tool text, tracker or PR text is the check the code makes (rules a and m). No "never", "only" or "cannot" without a cited line.
9. The consumers that must accept the change: S1's `HeldConflicts.get` and `settle` (S1 block `:382-464`) and render; `ToolRegistry.check_and_invoke` (`registry.py:364-501`) and the executor's offer (`agentic_dispatch.py:3715-3853`); `EventLog.log`, `EventLog.query_governed` (its redaction, `event_log.py:140-147`, and its 4,096-byte row cut, `:330-349`) and the AD-1195 pair census; `RecordsStore.read_entry` and `repo_path`; the config gates.

## 11. PR body

> AD-1427 S2b1 (`Refs #2075`). New crew tool `belief_conflicts` (action `settle`): a crew member settles a belief conflict held in its own working memory in favour of its own claim or the other claim, citing sources. New `cognitive/retraction_rule.py` judges each source (an episode of the agent's own, a Ship's Records path, an event log row) by kind, existence and the agent's right to read, not by relevance, and writes one event log row per settle call (category `belief_revision`, event `held_conflict_settle`) with each source as given and its verdict. New settings `belief_revision.retraction_rule` (off, shadow, enforce; default off) and `belief_revision.captain_counts_as_source` (default false). The tool is registered while `belief_revision.open_conflicts_enabled` is true. The conditions are in the two module docstrings. Acceptance line 2 of #2075 is tested through slice 2a's holder, the tool registry and the agentic executor. The hold and list actions are slice 2b2. A record is judged by the file its path reaches; the tool refuses a call without write access; the row fits the governed query as that query shows it, redaction included. AD-541's recall cross-check is unchanged: a settle call's rows count there as any tool call's do (an allow-list for it is a follow-up on #2075). Tests: `tests/test_ad1427_s2b1_settle_and_retraction_rule.py` (25 functions, 60 cases); pins updated in `test_ad1270e1_config_facade.py`, `test_ad1152_agentic_correlation.py`, `test_ad1195_eventlog_pair_freeze.py` and `test_ad1156_plan_execute_mode.py`; config reference, facade baseline and profile manifest regenerated or extended. Review: <rounds and outcome>. Gate: `<batch label>`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/<batch label>.receipt.json`. **The Captain sees nothing after the merge until he arms `open_conflicts_enabled`, and no settlement applies until he also sets `retraction_rule`.** Needs the Captain before the rule is armed: whether a Captain-labelled direct message or correction (the runtime's label, not an authenticated sender) counts as a cited source (`captain_counts_as_source`).

## 12. What this does not change

- S1's and S2a's files and tests (except the pinned texts named in section 6, Section 5).
- The hold and list actions (S2b2); the alert hold in `check_divergence` (S3); settlement by record or reader and the crash-safe freeze (S4).
- `event_log.py`, `episodic.py`, `records_store.py`, `read_record_tool.py`, `belief_shadow*.py`; the belief shadow ledger's schema.
- `cognitive_agent.py`: AD-541's cross-check is as at the base; it counts a settle call's rows as it counts any tool call's `tool_started` and `tool_invoked` rows (R2-D).
- The chat route's authentication (section 19, item d): the label stays the runtime's; endpoint authentication is a separate matter.
- `agent_mode.py`'s plan-mode set and `effect_tiers.py`'s table (R7).
- `config/system.yaml`, `ui/`, `types.py`.

## 13. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated, not edited by hand).
- `docs/development/roadmap.md`: no row (no BF).
- #2075: after the merge the orchestrator records on the slicing comment that S2b is cut into S2b1 and S2b2 (R1), ticks S2b1, and records acceptance line 2 as met by the acceptance test. The Captain's decision (section 19) is recorded on the issue.

## 14. Acceptance criteria

- The 60 new cases pass (the link case may skip on a host that cannot create a symbolic link, as it does on the Captain's host: WinError 1314) and every focused file stays green.
- **Review round 1:** every notebook spelling and a link read `notebook` (M11, M12); a call without write access is refused (M43); the worst row reaches `query_governed` whole (M40, M41); a refusal's notice promises nothing (M45); no text says "from the Captain" (M46).
- **Review round 2:** a notebook directory spelled otherwise on disk is still the notebook directory where the filesystem folds case (M11, M11a); the row reaches `query_governed` whole after redaction (M50); `cognitive_agent.py` is not in the diff.
- **Review round 3:** a directory identity that cannot be read (other than an absent notebooks directory) reads `lookup_failed`, logged at WARNING, and enforce keeps the entry held (M51, M52); a tree with no notebooks directory still counts a readable record (absent-notebooks test).
- **#2075 acceptance line 2, through the real path:** an entry held by S2a's holder is not settled by an unsourced correction or one citing the other agent's notebook entry, and is settled by one citing a readable record, logged with each source and its verdict (acceptance test; M12, M21 killed).
- **Rule k:** with every flag off nothing is registered or offered (executor test `before`, runtime test [off]; M28, M31, M35, M36 killed).
- **Rule d:** registered before Phase 8 with the runtime's mode, episodic memory and event log (runtime test; M32 to M34 killed); a call before registration finds no tool (executor test).
- **Rule e:** every input row (inputs tests; M25, M26 killed).
- **Rules f and g:** one episode read for all episode sources, one read per record or event source that passes its checks; 17 and 64 sources refused before any read (source table, inputs tests; M10, M26 killed).
- **Rule n:** the tool settles in the caller's own working memory alone (own-memory test; M24 killed); another agent's episode reads as not found (M2 killed); the row carries no claim value or topic (row test).
- The preflight is green after the two regenerators.
- M1 to M46, M11a, M50, M51 and M52 KILLED (M10a, M10b included; M10b, M11 and M11a on Windows), except M8, retired with the line it mutated (O4); M47 to M49 retired with Section 6b (R2-D).
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-18, `dfa27abda`; S1's and S2a's text read in their contracts in this worktree)

```
Read src/probos/tools/corroboration_tool.py (whole, 249 lines): the tool pattern
  37: TOOL_ID = "corroboration_query"; 160-187: invoke reads context.get("agent_id");
  219-249: register_corroboration_tool(tool_registry, *, enabled, ...) -> bool; register(..., provider=, tags=,
  allowed_departments=, default_permissions=)
grep -n "corroboration_query" src/ tests/
  agent_mode.py:81, agentic_dispatch.py:158, :3718, :3721, :3726, effect_tiers.py:32, :38, runtime.py:3785-3789,
  test_ad1356_s2_tool_effect_table.py:46, test_ad1426_s4_corroboration_tool.py (many)
Read src/probos/tools/registry.py:425-501
  495: ctx = dict(context or {}); 496: ctx["agent_id"] = agent_id; 501: return await tool.invoke(params, ctx)
grep -n "check_and_invoke|required = " src/probos/tools
  registry.py:364 async def check_and_invoke(; :370 required: ToolPermission = ToolPermission.READ
  executor.py:843 required = kwargs.get("required", ToolPermission.READ)
Read src/probos/tools/protocol.py:53-56, 81-87, 95-116, 196-208
  53 permission_includes; 84-87 ToolResult output/error/duration_ms/metadata; 97 CALLER_INPUT_ERROR_MARK = "_invalid:";
  103 POLICY_REFUSAL_MARK = " refused: "; 106 is_caller_input_error; 196 refuse_undeclared_params
Read src/probos/cognitive/agentic_dispatch.py:130-175, 3660-3860
  152-160 _GATED_TOOL_IDS; 3715-3726 corroboration offer block; 3734-3743 publish_finding at ToolPermission.WRITE;
  3842-3853 tool_ids list (3847: *drill_query_ids, *corroboration_ids,)
Read src/probos/cognitive/agent_mode.py:55-94    68-86 PLAN_MODE_TOOL_IDS
Read src/probos/tools/effect_tiers.py:1-80        34-39 ROUTINE_TOOL_IDS; 46-48 ELEVATED; 51-59 tool_tier (unlisted -> critical)
Read src/probos/runtime.py:3755-3804              3785-3796 register_corroboration_tool(...); 3798 "# Phase 8: Finalization (AD-517)"
grep -n "self\.(event_log|registry|episodic_memory|_records_store|ontology|tool_registry) =" src/probos/runtime.py
  697 registry; 738 event_log = EventLog(...); 1106 episodic_memory; 3119 _records_store = cog.records_store;
  3503 tool_registry = comm.tool_registry; 3581 ontology = comm.ontology
grep -n "boot_infrastructure" src/probos/runtime.py      2902-2904;   startup/infrastructure.py:80 await event_log.start()
Read src/probos/substrate/event_log.py:30-36, 624-669, 872-917, 967-1013, 1177-1226
  36 _MAX_SERIALIZED_ROW_BYTES = 4_096; 624-636 log(category, event, agent_id, agent_type, pool, detail, *, ..., data);
  872 query(category, agent_id, limit, *, exclude_category) newest first, data parsed; 1177 get_event_chain(event_id, max_depth)
grep -n "retention_days|max_rows" src/probos/config_models/core.py      146-150 EventLogConfig 7 days, 100_000 rows
grep -n "event_log\.prune\(" src/probos      runtime.py:4229-4231
Read src/probos/experience/commands/commands_introspection.py:95-101   /log [category], limit=20
Read src/probos/experience/panels.py:476-500   detail cut to 60 characters
Read src/probos/proactive.py:2336-2351         recent_events: category, event, agent_type of 10 newest rows
grep -n "EventLogQueryTool\(" src/probos      startup/communication.py:63-75 allowed_departments=("engineering", "science", "security")
Read tests/test_ad1195_eventlog_pair_freeze.py:1-181, 355-424
  12-18 resolution rules; 47-85 37 literal pairs; 88-123 _RESOLVED_PAIRS (93-94 backup rows); 360-375 owner/routed contract
Read src/probos/types.py:515-526, 528-568, 693-817
  517-524 MemorySource (524 UNKNOWN); 543 channel, 549 trigger_agent, 552 trigger_type; 696-756 Episode fields;
  708 source: str = "direct"; 790-800 normalize_episode_source (795-796: other str returned as given)
Read src/probos/cognitive/episodic.py:473-506, 2443-2495
  473-479 resolve_sovereign_id = getattr(agent, 'sovereign_id', None) or agent.id; 2443 get_by_ids(episode_ids, *, for_evidence=False)
grep -n "channel=\"dm\"|channel=\"feedback\"" src/probos
  session.py:184, turn_promotion.py:1617, reply_pipeline.py:2650, feedback.py:272, feedback.py:434
grep -n "trigger_agent=\"captain\"" src/probos
  session.py:187, reply_pipeline.py:2652, feedback.py:274, feedback.py:436, routers/agents.py:526, routers/perception.py:119,
  turn_promotion.py:1619
grep -n "trigger_agent=[^\"']" src/probos      15 dynamic sites, among them cognitive_agent.py:13228 (params.get("from", "")),
  ward_room/threads.py:688, ward_room/messages.py:377 (author_callsign or author_id), thread_fanout.py:1200
Read src/probos/cognitive/cognitive_agent.py:13205-13236   13224-13228 channel="action", trigger_agent=params.get("from", "")
Read src/probos/routers/thread_fanout.py:1170-1205         1195 source="group_chat_fanout"; 1197 channel="chat"
Read src/probos/proactive.py:1585-1609                     1599 source=MemorySource.DIRECT; 1602 channel="duty_report"
Read src/probos/knowledge/records_store.py:106, 153-160, 1526-1567
  106 _UNRESTRICTED_READER = "captain"; 153 record_is_readable(frontmatter, *, scope, reader_id, reader_department);
  1526 read_entry(path, reader_id, reader_department) -> dict | None
Read src/probos/tools/read_record_tool.py:240-334          255-279 reader rules; 307-333 read_entry then record_is_readable(scope="fleet")
Read src/probos/cognitive/oracle_service.py:95-162         142 records_reader_for(runtime, agent_id) -> tuple[str, str]
grep -n "def (get|all)\(" src/probos/substrate/registry.py  58 get(agent_id); 71 all()
Read src/probos/config_models/knowledge.py:1-20, 418-445   10 pydantic import; 424-444 BeliefRevisionConfig
grep -n ": Literal\[" src/probos/config_models            emergence.py:188 initiative_calibration: Literal["off", "shadow", "on"]
Read scripts/check_config_profiles.py:1-60, 265-354         9-14 flags classify booleans; 233 evidence_to_promote; 283-287 require_bool
Read tests/test_layer_boundaries.py:14-83                   16-27 LAYER_MAP (no "tools"); 45-57 ALLOWED_IMPORTS (cognitive -> knowledge)
grep -n "agentic_dispatch" docs/development/architecture-baseline.yaml   366-372 WorkItemAgenticExecutor (lines trigger)
Read tests/test_ad1426_s4_corroboration_tool.py:1-294       harness patterns: 159-177 _AskLLM/_turn; 210-241 executor; 247-281 runtime start
grep -n "^def _agentic_runtime|^class _NoToolLLM" tests/test_ad1139_oracle_query_tool.py    119, 231
S1 contract: section 1 table (lines 29-37); store block lines 100-529 (constants 147-158, get 382-386, settle 444-464)
S2a contract: section 1 (29-39), holder block 107-295, P-C1..P-C5 568-703, trackers 1233-1273

Review round 1 (2026-12-18, this worktree at `dfa27abda`):
Read src/probos/knowledge/records_store.py:709-727, 1026-1041, 1526-1567, 1923-1934
  724-726 repo_path property (public); 1040 write_notebook writes notebooks/{callsign}/{topic_slug}.md;
  1541 file_path = self._safe_path(path); 1567 return {..., "path": path} (the path as given);
  1928 resolved = (self._repo_path / user_path).resolve(); 1931 is_relative_to(repo_resolved)
Read src/probos/tools/registry.py:364-501
  370 required: ToolPermission = ToolPermission.READ; 421-427 held = resolve_permission(...); 500 ctx["permission"] = held.value
grep -n 'get("permission")|\["permission"\]' src/probos
  standing_interest_tool.py:142 (159: refuses unless in _WRITE_PERMISSIONS); event_log_query_tool.py:654; registry.py:500
Read src/probos/tools/context.py:107-135     131 return await registry.check_and_invoke(... ) (no offer)
Read src/probos/tools/protocol.py:29-58, 94-116    36-40 NONE..FULL; 53 permission_includes; 103 POLICY_REFUSAL_MARK; 106-115
Read src/probos/tools/permissions.py:118-168      issue_grant(agent_id, tool_id, permission, *, is_restriction, reason, ...)
Read src/probos/cognitive/cognitive_agent.py:12490-12547
  12523-12545 AD-541 cross-check: query(agent_id=ep.agent_ids[0], limit=1, exclude_category=INTENDED_ACTIONS_CATEGORY),
  verified when |row time - episode time| < 120; 33 INTENDED_ACTIONS_CATEGORY import
Read src/probos/substrate/event_log.py:30-39, 303-349, 624-636, 659, 872-911, 998-1013
  35 _MAX_RAW_DATA_BYTES = 16_384; 36 _MAX_SERIALIZED_ROW_BYTES = 4_096; 319-327 _canonical_json_size (ensure_ascii=False,
  sort_keys, compact, utf-8); 330-349 _fit_row_to_byte_cap (data -> {"_truncated": True}); 659 stored json.dumps(data,
  sort_keys=True, default=str); 878 exclude_category: str | None (one category); 1006-1009 raw data over 16,384 -> truncated
Read src/probos/protocols.py:110-160       EventLogQuerySpec, EventLogQueryRow, EventLogQueryBatch (truncated)
Read tests/bf934_world.py:105-195          world(tmp_path, *, event_log=False); crew(w, intended, answer) -> (Crew, Model)
Read tests/test_bf934_s3_intended_actions_ledger.py:258-300   the row -> recall -> prompt pattern; query_governed read-back
Read tests/test_memory_integrity.py:126-200 AD-541 tests mock query rows {"timestamp": ...} (no category)
grep -n 'trigger_agent="captain"|channel="dm"' src/probos/cognitive/dm/reply_pipeline.py   2650, 2652
grep -n 'host=|127\.0\.0\.1' src/probos/__main__.py   879 host default "127.0.0.1" (round 1 also cited 434: that line is
  the NATS auto-start's host check, not the HTTP binding; corrected in review round 2, below)
Read scripts/check_architecture_principles.py:40-60   57-59 CognitiveAgent frozen by triggers [lines, methods], no magnitude
grep -n 'requires-python' pyproject.toml   9 ">=3.12"

Review round 2 (2026-12-18, oracle tree G:\tmp\arch-oracle-2075s2b-r2, the S2b1 candidate staged; files named as there):
grep -n "0\.0\.0\.0|127\.0\.0\.1|uvicorn\.(run|Config)|host=" src/probos/__main__.py
  434 if host not in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):  (NATS auto-start; 472 "-a", host)
  875-879 async def _serve(..., host: str = "127.0.0.1"); 1023-1024 uvicorn.Config(app, host=host, ...);
  4712 serve_parser.add_argument("--host", type=str, default="127.0.0.1"); 4865 host=args.host
Read src/probos/substrate/event_log.py:30-49, 136-395
  34 _MAX_JSON_STRING_CHARS = 512; 36 _MAX_SERIALIZED_ROW_BYTES = 4_096; 140-147 _bounded_redacted_text
  (PIIRedactor.redact_all, then the cap); 204 strings in data through it; 269-271 bounded_json_payload (public);
  285 _decode_event_data detaches the data; 319-327 _canonical_json_size; 330-349 _fit_row_to_byte_cap
grep -n "_decode_event_data|_fit_row_to_byte_cap|_bounded_optional_text\(raw_row" src/probos/substrate/event_log.py
  1040 agent_id, 1043 detail (redacted, capped 256 and 512); 1047 data; 1061 the byte cap
Read src/probos/security/pii_redaction.py:10-73   17-24 _TOKEN_PATTERN (token= followed by a quoted or bare value);
  57 a quoted value becomes "[REDACTED]" in its quotes; 66-73 redact_all
grep -n "bounded_json_payload" src/ tests/
  event_log.py:269; durable_events.py:39, :591; test_ad1195_durable_event_seam.py:49, :303, :878, :1691, :1829
Read src/probos/tools/executor.py:1043-1078, 1162-1188, 1310-1340, 1369-1434, 1542-1582
  1060-1061 metadata agent_id and tool_id; 1172-1176 ordinary record: agent column = metadata agent_id, detail = tool_id;
  1326-1332 TOOL_INVOKED row; 1386-1426 start hook (no tool filter) writes TOOL_STARTED; 1554-1565 wire_durable_tool_records
Read src/probos/cognitive/agentic_dispatch.py:3105-3140   3125-3128 wire_durable_tool_records(executor, event_log=runtime.event_log)
Read src/probos/substrate/event_log.py:872-916   query(category, agent_id, limit, *, exclude_category): one excluded category
Read src/probos/cognitive/cognitive_agent.py:12523-12545   (after reverting P-A1) query(..., limit=1, exclude_category=...)
grep -n '"notebooks"' src/probos/knowledge/records_store.py   46, 149, 1260, 1345; 1065 write_notebook path f"notebooks/{callsign}/..."
grep -n "MAX_CONFLICT_ID_CHARS\s*=|MAX_SOURCE_ID_CHARS\s*=|MAX_SOURCE_IDS\s*=" src/probos/cognitive/open_conflicts.py
  56 MAX_SOURCE_IDS = 16; 57 MAX_SOURCE_ID_CHARS = 256; 59 MAX_CONFLICT_ID_CHARS = 64
Read tests/test_layer_boundaries.py:14-60   51 "cognitive": {"knowledge", "substrate", "mesh"} (the new import is allowed)

Review round 3 (2026-12-18, oracle tree G:\tmp\arch-oracle-2075s2b-r2 after the R3-1 repair; cognitive_agent.py equal to HEAD):
Read src/probos/cognitive/cognitive_agent.py:12523-12547
  12527-12531 corroborating = await event_log.query(agent_id=ep.agent_ids[0], limit=1,
              exclude_category=INTENDED_ACTIONS_CATEGORY)  # BF-934
  12532-12541 for evt in corroborating: ... if abs(evt_time - ep.timestamp) < 120: mem["verified"] = True; break
grep -n "_in_notebooks|first = os.stat|except \(FileNotFoundError|return os.path.samestat|canonical = " src/probos/cognitive/retraction_rule.py
  175 def _in_notebooks; 183 first = os.stat(root / parts[0]); 186 except (FileNotFoundError, NotADirectoryError):;
  188 return os.path.samestat(first, notebooks); 309 canonical = ...; 311 in_notebooks = _in_notebooks(target, root)
  (the one caller); 312-317 except OSError: WARNING, return Reason.LOOKUP_FAILED; 318-319 if in_notebooks: NOTEBOOK
grep -n "A failure to read either" src/probos/cognitive/retraction_rule.py   32 (module docstring "A record", 32-34)
grep -c "^" src/probos/cognitive/retraction_rule.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py src/probos/tools/belief_conflicts_tool.py
  374; 787; 255
grep -c "^(async )?def test_" tests/test_ad1427_s2b1_settle_and_retraction_rule.py   25
pytest --collect-only -q tests/test_ad1427_s2b1_settle_and_retraction_rule.py   60 tests collected
```

## 16. Absence Verified (2026-12-18 at `dfa27abda`)

```
A1 CLAIM: none of the new names exists before this slice
   RUN:   Grep "belief_conflicts|retraction_rule|captain_dm_counts|held_conflict_settle" in {src,tests,config,docs,scripts}
          Grep "captain_counts|belief_conflict|RetractionRule|retraction_rule" in {src,tests,docs,scripts,config}
   FOUND: no matches (both); Grep "belief_revision" in src/probos/events.py: 0
   HOLDS: yes (S1 and S2a add none of them; their contracts were read)

A2 CLAIM: Episode has no field that records what it cites
   RUN:   Read types.py:693-756 (the dataclass whole)
   FOUND: id, timestamp, user_input, dag_summary, outcomes, reflection, agent_ids, duration_ms, embedding, shapley_values,
          trust_deltas, source, anchors, importance, correlation_id, valid_from, valid_until, source_type, confidence,
          verification_count, contradicted_by, self_contradicted_channels, failed_tool_names, failed_tool_call_count,
          strength, stability, affect_salience, stored_at, correlation_verdict
   HOLDS: yes: contradicted_by lists contradicting episodes, not citations

A3 CLAIM: the dm channel is written at three literal sites and the feedback channel at two
   RUN:   Grep 'channel="feedback"|channel=f?["']dm["']' in src/probos
   FOUND: session.py:184, turn_promotion.py:1617, reply_pipeline.py:2650, feedback.py:272, feedback.py:434
   HOLDS: for literal sites; dynamic channel values (anchors copied, e.g. cognitive_agent.py:12899-12928) were not
          enumerated (section 19, not verified)

A4 CLAIM: no seam contract names the touched surfaces
   RUN:   Grep "GATED_TOOL|corroboration|BeliefRevision|EventLog\.log|event_log\.log|tool_registry\.register" docs/development/seams
   FOUND: no files
   HOLDS: yes

A5 CLAIM: no test pins the S2a field description this slice amends
   RUN:   Grep "\.description|model_fields\[|divergence_conflicts\.py\." in the S2a contract
   FOUND: only the description text itself (line 595)
   HOLDS: yes

A6 CLAIM: the new tool is not in the plan-mode set and not in the effect table
   RUN:   Read agent_mode.py:68-86, effect_tiers.py:34-48
   FOUND: neither lists it (this slice adds it to neither)
   HOLDS: yes

A8 CLAIM: tests that use _GATED_TOOL_IDS assert membership or subsets only
   RUN:   Grep "_GATED_TOOL_IDS|corroboration_ids|drill_query_ids" tests/
   FOUND: test_ad1140_publish_finding.py:26, :1115, :1116, :1238; test_ad1153_browser_agentic_loop.py:31, :622;
          test_ad1426_s4_corroboration_tool.py:26, :408; test_ad628i_drill_query_tool.py:20, :525;
          test_bf1015_s1_read_record.py:26, :862
   HOLDS: yes: no equality with a full set

A9 CLAIM: no test pins the production callers of get_by_ids, read_entry or get_event_chain
   RUN:   Grep '"get_by_ids"|'get_by_ids'|"get_event_chain"|"read_entry"' tests/; Grep "calls_named\(" test_bf984
   FOUND: direct uses in test bodies (ad1340_s1:215, :249; ad1358_s1; bf1076; bf932; bf966; bf984:276-280);
          test_ad1426_s2_episode_contradictions.py:520 is the call-name set of one function in another module;
          calls_named is used for recall_for_agent_scored only (bf984:196)
   HOLDS: yes

A10 CLAIM: no public RecordsStore method returns a record's canonical relative identity (review round 1)
   RUN:   Grep "def |resolve\(|relative_to" src/probos/knowledge/records_store.py
   FOUND: read_entry returns "path": path as given (:1567); entry_fingerprint returns a digest (:1569-1582);
          _safe_path resolves but is private (:1923); list_entries/search compute rel paths internally (:1621-1634,
          :1797); repo_path is the public tree root (:724-726)
   HOLDS: yes: the rule resolves under repo_path itself (R6)

A11 CLAIM: AD-541's cross-check is the only src reader that takes an agent's EventLog rows as evidence (review round 1)
   RUN:   Grep "_log\.query\(" src/probos; Grep "query_structured\(|query_governed\(" src/probos
   FOUND: commands_introspection.py:100 (/log, by category); proactive.py:2340 (10 newest, no agent filter, shown as
          category and event); cognitive_agent.py:12527 (by agent: the corroboration); observability/bridge.py:169 and
          thread_priority/service.py:196 (query_structured by event name); durable_events.py:532, :538 (by routed key);
          event_log_query_tool.py:568 (query_governed, shown to the agent)
   HOLDS: yes for these entry points: none but :12527 turns a row into a verdict about an episode

A12 CLAIM: the executor's durable lifecycle rows are written for every tool, with no tool filter (review round 2)
   RUN:   Read executor.py:1369-1434 (make_start_hook), 1246-1340 (make_audit_hook's durable write), 1542-1565
          (wire_durable_tool_records); Grep "tool_started|tool_invoked" src/probos
   FOUND: the start hook returns early only on an already-started invocation or a spent run budget (1390-1410);
          no branch reads the tool id to decide whether to write (1422-1426, 1326-1332; 1298 reads it only to attach
          run_command's policy record); the wiring adds the hooks with no
          predicate (1556-1564); the only other hits are the event registry and the persistence table
          (event_registry/tool_use.py:29, :31; event_persistence.py:110-111) and executor.py:1139 (a strict reason code)
   HOLDS: yes: a settle call's tool_started/tool_invoked rows are those of any tool call

A13 CLAIM: no test counts the callers of bounded_json_payload (review round 2)
   RUN:   Grep "bounded_json_payload" tests/
   FOUND: test_ad1195_durable_event_seam.py:49, :303, :878, :1691, :1829 (direct uses); the new test file
   HOLDS: yes

A14 CLAIM: _in_notebooks has one caller, so its new OSError reaches only _record_reason's handler (review round 3)
   RUN:   Grep "_in_notebooks" G:\tmp\arch-oracle-2075s2b-r2\src
   FOUND: retraction_rule.py:175 (the definition), :311 (the call, inside try/except OSError at :310-317)
   HOLDS: yes
```

## 17. Prior Art and Blind Spots (date used: 2026-12-18)

- **Internal.** `docs/research/crew-belief-consistency.md`: §3 line 83 (the five retractions on an authoritative but wrong correction), §199 "Retraction needs as much grounding as assertion" (Forge's norm), §124-126 (TMS, ATMS, AGM), §136 (provenance-capped updating). S1 section 17 and S2a section 17 cover the store and the holder; S2a deferred the outside search to this slice.
- **External** (one search, standard):
  - *Provenance-capped updating* (arXiv 2606.22030, [paper](https://arxiv.org/pdf/2606.22030)): trust derived from source provenance rather than content, because content-inferred trust can be gamed. **Absorbed:** the rule judges a source's kind and existence, never the correction's wording.
  - *Agent Zero Memory* (arXiv 2608.29606, [paper](https://arxiv.org/pdf/2608.29606)): an answer may cite only items the reader actually opened. **Adapted:** a source counts only when the agent may read it (own episode, readable record).
  - *MoM / P-Mem* (arXiv 2609.25054, [paper](https://arxiv.org/pdf/2609.25054)): keep displaced values rather than overwrite. **Already held:** S1 keeps a settled entry with its side and sources; nothing is deleted.
  - *MemSyco-Bench* ([paper](https://arxiv.org/pdf/2607.01071)) and memory-sycophancy work ([ICLR 2026](https://www.iclr.cc/virtual/2026/10016383)): correct memories can still induce agreement. **Considered, deferred:** a measurement for the Ship Trial of #1123, not this slice.
  - `docs/research/reference-projects.md`: the memory rows read (Letta, LoCoMo, the memory survey, MeMo, Governed Collaborative Memory); none concerns provenance-gated revision, so no row is examined or updated.
- **Blind spots named:**
  - **Relevance is not checked** (R5): an agent can cite any existing row or readable record. Measured in the shadow trial; S4's independent reader is the place for it.
  - **`direct` and `reflection` are broad.** An agent's own duty-report and proactive-think episodes are `direct` on the `duty_report` channel (`proactive.py:1599-1605`), and AD-599 reflections are syntheses of its own episodes (`types.py:523`). Both count under the decided wording. Considered, deferred: the shadow trial counts how often they are cited before the rule is narrowed.
  - **Episode ids are not visible to agents** (the oracle, section 19 item f): no production prompt path shows an agent its episode ids, so `record:` and `event:` carry the rule until slice 2b2 shows the id of the episode of a received message.
  - **A Captain Ward Room post** counts under the field only if its episode's trigger agent is the literal `captain` on the `dm` or `feedback` channel; a Ward Room post is on `ward_room`, so it reads `message` either way.
  - **Rows reach other agents.** Agents granted `event_log_query` read the data, and every agent's proactive context names the category and event of recent rows (R3). The row carries no claim text; the source ids as given can hold whatever an agent wrote there (96 characters at most).
  - **A race between judging and settling:** the entry can change while the rule awaits its lookups (S2a's holder can update the claims). `settle` then applies to the entry as it is; the judged sources are the correction's, not the entry's. Not mitigated.
  - **(Review round 1) A race between resolving and reading a record:** the rule resolves the path, then `read_entry` resolves the canonical path again. A rename or a new link between the two could make the file read differ from the file judged. No crew tool creates links or renames under the records tree; not mitigated.
  - **(Review rounds 1 and 2) AD-541's cross-check is broad on its own:** the agent's newest persisted row other than an `intended_actions` row corroborates an episode within 120 s of it, whatever the row records (`cognitive_agent.py:12527-12541`; an older row inside the window does not count, R3-2), and every tool call the executor wires writes two such rows (`executor.py:1422-1426`, `:1326-1332`). A settle call is one tool call among all of them; excluding this tool's rows alone at the consumer was leaky (round 2: lifecycle rows, and a newer-row window). Considered, deferred: an allow-list of categories that record an action, owned by AD-541's reader, as a follow-up on #2075's list (section 21).
  - **(Review round 3) A directory whose identity cannot be read:** a permission or I/O error on `os.stat` of the record's first directory or of `<repo_path>/notebooks` reads `lookup_failed` (logged at WARNING), so an unreadable notebooks directory never turns a notebook entry into a counted source; only a notebooks directory that does not exist (`FileNotFoundError`, `NotADirectoryError`) reads "no notebook" (R3-1).

## 18. Oracle: executed 2026-12-18 (the commands as drafted, then the results and Revision notes)

Run in an oracle worktree at `dfa27abda` with S1, then S2a, then this contract applied (each SEARCH checked once; six of this slice's anchor on S1's or S2a's REPLACE text):

1. `pytest --collect-only -q tests/test_ad1427_s2b1_settle_and_retraction_rule.py`: expect 47.
2. B1: the new file before Sections 1 to 6 of this slice: collection error for `probos.cognitive.retraction_rule`.
3. The new file: 47 passed. Then the focused command (section 7).
4. Regenerators, then `scripts/run_test_gate.py --preflight-only --label ad-1427-s2b1`; `scripts/check_config_profiles.py --check` (report the five counts); `scripts/check_config_facade.py` (report `field_definitions` and every other count that moved).
5. The mutation campaign, M1 to M36, with K1.
6. Probes (decisions, not only code):
   - P1, the tool text's cost: `len(BeliefConflictsTool(agents=None, rule=RetractionRule(mode=m, captain_counts=c, episodic_memory=None, records_store=None, reader=None, event_log=None)).description)` for the six (mode, field) pairs, divided by 4; and the longest refusal text (16 sources of 256 characters, all `not_found`).
   - P2, the row size: `len(json.dumps(data))` for the row test's row, and for a row of 16 real-length sources.
   - P3, the source table: the source table test's verdicts, printed, for an episode id, a records path, an event id, an unknown string, an empty list, a repeat, and 16 sources.
   - P4, the tool when the working memory is absent (`NO_MEMORY`), when the store is at S1's limit of 20 held entries (settle one: it leaves the held list at 19), and when the conflict is already settled (`NOT_HELD`).
7. The public-text scan: grep the two new modules and the new test for `fix`, `clos`, `resolv` in any case; grep P-T1, P-T2 and section 11 for the ledger's status words as words.
8. Rule (l) re-check on the applied tree: Grep `1918`, `retraction_rule`, `captain_counts_as_source`, `belief_conflicts` and `held_conflict_settle` in `tests/` and `src/`.

The orchestrator must run afterwards (the bridge denies these here): the two config regenerators, `check_config_profiles.py --check`, the preflight, `gen_ad_ledger.py` and `--check`, and `git diff --check`.

### Results (oracle tree `G:\tmp\arch-oracle-2075s2b`, detached at `88e0deaaa` (main, whose tree equals `dfa27abda`'s) with S1 and S2a applied from S2a's oracle; probe directory `G:\tmp\arch-probe-2075s2b`; `d:/ProbOS/.venv/Scripts/pytest.exe <targets> -o pythonpath=G:/tmp/arch-oracle-2075s2b/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/arch-oracle-2075s2b`, one process at a time)

**Application.** Section 7's test file was written first (B1). Then Sections 1 and 2 from their fenced blocks, and all 14 SEARCH/REPLACE blocks of Sections 3 to 6a (P-R1, P-D1 to P-D3, P-C1, P-C1b, P-C2 twice, P-C3, P-C4, P-C5, P-E1, P-W1) with an exact-match edit that refuses a SEARCH found zero times or more than once: each matched exactly once, the six on S2a's REPLACE text included. Section 8 was not applied (dates are the Builder's; its two anchors are S1's and S2a's). Each new file equals its fenced block (line counts 301, 248 and the test file; the rule's restored lines re-read after the campaign). The regenerators were not run (the bridge denies them).

| Item | Result |
|---|---|
| B1 | red: `ModuleNotFoundError: No module named 'probos.cognitive.retraction_rule'` at the test file's line 31, as predicted |
| New tests | 47 collected, 47 passed, 32 s (24-42 s on each K1 run) |
| Focused command, part A (12 files: the new file, S2a, S1, AD-1426 x4, the five `_GATED_TOOL_IDS` files) | 520 passed, 137 s |
| Focused command, part B (14 files: tool tables, EventLog censuses, config gates, layers, stasis census, ledger) | 1,257 passed, 4 failed, 144 s. Three read an artifact the regenerators write (below). The fourth, `test_ad1156_plan_execute_mode.py::test_every_tool_the_executor_can_offer_is_classified`, was a pin this contract missed: P-W1 added (O1); the two plan-mode files then 157 passed |
| Focused command, part C (14 files added by O3: the source scans of `ProbOSRuntime.start`, `runtime.py` and `_run_reserved`) | 998 passed, 349 s |
| Census sweep, not in the fence (27 whole-`src` census files that could see a new tool, EventLog write, records read or episode read: `test_bf949`, the five `test_ad1346_*`, `test_ad680`, `test_ad620`, `test_ad1265`, `test_ad1433`, `test_bf925`, `test_bf927`, `test_ad1270a`, `test_ad1180`, `test_ad1320`, `test_ad1337_executor_seam`, `test_ad1248_slice_b`, `_slice_c_one_shape`, `test_ad1156_plan_mode_learning`, `test_bf938`, `test_ad1360_s2b`, `test_bf987`, `test_bf781`, `test_bf810_811`, `test_ad1271`, `test_ad1240_workspace_result_lifecycle`, `test_ad1328_s1`) | 847 passed, 12 skipped (static skips), 286 s |
| P-C2, the census | `test_ad1185_config_profiles.py` green in part B: `checker.main(["--check"]) == 0` (`:841`) and the header's `default_false` equals `len(default_false_flags())` (`:866`), so 456, 236, 220, 86 and 150 are the measured counts; the P-C3 row's node id resolves |
| Every process | printed its summary and exited |

**Table O-M: the mutation campaign of record** (K1 after each mutant; every mutant restored by the inverse exact-match edit before the next; after the last restore K1 gave 47 passed, a Grep found no mutant text left in the four edited source files, and the restored lines were re-read against the blocks). The bridge denies hashing, so the record is text equality with this contract's blocks. If a Builder's file differs from its block, rerun that file's rows.

| # | Killed | Killing tests (executed) |
|---|---|---|
| M1 | yes | fields test |
| M2 | yes | source table |
| M3 | yes | source table; Captain test [field-false], [field-true] |
| M4 | yes | source table; Captain test [field-false] |
| M5 | yes | source table; Captain test [field-false], [field-true] |
| M6 | yes | source table |
| M7 | yes | source table (run twice: before and after O4's change) |
| M8 | retired | survived: equivalent (O4) |
| M9 | yes | source table; label test |
| M10 | yes | source table |
| M11 | yes | source table |
| M12 | yes | acceptance test; source table; shadow test |
| M13 | yes | source table |
| M14 | yes | source table |
| M15 | yes | source table |
| M16 | yes | source table |
| M17 | yes | lookups test |
| M18 | yes | row test |
| M19 | yes | row-failure test |
| M20 | yes | off test |
| M21 | yes | acceptance test; lookups test; runtime test [armed] |
| M22 | yes | keep-own test |
| M23 | yes | keep-own test |
| M24 | yes | own-memory test; lookups test; judge-raises test; freeze-restore test; runtime test [armed] |
| M25 | yes | keep-own test |
| M26 | yes | inputs [17-sources], [64-sources] |
| M27 | yes | judge-raises test |
| M28 | yes | fields test; runtime test [off] |
| M29 | yes | description test, all six cases |
| M30 | yes | executor test |
| M31 | yes | runtime test [off] |
| M32 | yes | runtime test [armed] |
| M33 | yes | runtime test [armed] |
| M34 | yes | runtime test [armed] |
| M35 | yes | fields test |
| M36 | yes | fields test |

**What each artifact test reports, before and after the orchestrator's steps** (on the real branch, where S2a's regeneration has already run):
- `test_ad1270e1_config_facade.py::test_committed_baseline_records_the_measured_surface`: red before the facade regenerator (the baseline says 1918, P-C4 pins 1920; in the oracle, whose baseline is the base's, `assert 1917 == 1920` at `:1603`); green after it.
- `test_ad1270e1_config_facade.py::test_check_is_green_on_the_committed_baseline`: red before it with exactly the seven differences section 6, Section 5 lists (the oracle showed eight, S2a's field included, O2); green after it. Any other difference is a defect.
- `test_config_reference_current.py::test_the_reference_matches_the_models`: STALE before `gen_config_reference.py`; green after it.
- `test_ad1185_config_profiles.py`: green before and after (P-C2 and P-C3 are hand edits; measured green in the oracle).
- `test_ad1184_ad_ledger.py`: green with Section 8 not applied (measured, part B). After Section 8 and before `gen_ad_ledger.py`, `test_check_passes_against_the_committed_report` may be red because the snapshot is stale: not a defect. Green after `gen_ad_ledger.py`.

### Revision notes (2026-12-18, the oracle)

- **O1 (a missed pin: the plan-mode census).** `test_ad1156_plan_execute_mode.py::test_every_tool_the_executor_can_offer_is_classified` (`:936-950`) failed with `Extra items in the left set: 'belief_conflicts'`: it requires every id `_run_reserved` offers to be in `PLAN_MODE_TOOL_IDS` or in the file's `_WITHHELD`. Section 6a (P-W1) adds the tool to `_WITHHELD`; section 4 lists the file (13 code paths, 17 staged), the rule (l) table, P-T1 and section 11 name it. No source block changed.
- **O2 (the facade's differences).** Section 6, Section 5 named two baseline changes. The executed check names, for this slice, seven: also `canonical_dump_leaves`, the two schema digests and the canonical-dump digest. No other count moves. The sentence now lists the seven. No block changed.
- **O3 (the focused command).** The fence gains the 14 files that read the source of `ProbOSRuntime.start`, `runtime.py` or `_run_reserved` (part C, green), consumers the set did not name. The tool's 10-minute limit split the run into three processes (A, B, C); the fence is their union. Run it bounded at 20 minutes, in two processes if a tool limit needs it.
- **O4 (M8 was an equivalent mutant; its line is removed).** `MemorySource` is `class MemorySource(str, Enum)` (`types.py:517`), so `str.__hash__` and `str.__eq__` come first in its MRO and a member is found in a frozenset of plain strings: deleting `label = label.value if isinstance(label, MemorySource) else label` left all 47 green, and the label test's `m` case (`source=MemorySource.DIRECT` counted) is the executed witness. The line's comment ("a member hashes by its name, not its value") was false for this enum (rule a). Section 1's block drops the line; the oracle's file equals the revised block; M7 and K1 were rerun on it. M8 is retired.
- **O5 (K1's bound).** K1 carries `--timeout=60`, the bound every mutant ran with.

**Probes** (`G:\tmp\arch-probe-2075s2b\test_probe_s2b1.py`, run with `-s`, `-o asyncio_mode=auto` and the oracle root on the path):

| Probe | Result |
|---|---|
| P1, the tool text | off 663 / 703 characters (field false / true), shadow 701 / 741, enforce 752 / 792: at most 198 tokens (`len / 4`) against T16's 260. The longest refusal (16 sources of 256 characters, all `not_found`; each shown cut to 64): 1,387 characters, about 347 tokens, one tool result |
| P2, the row | the row test's row (16 sources of 300+ characters, cut to 96): 2,150 bytes of JSON; 16 real-length sources (episode ids, notebook paths, event ids): 1,182 bytes. Both under the governed query's 4,096-byte row cut |
| P3, the source cases (enforce, real stores) | `episode:ep-direct` counted; `record:manuals/coolant.md` counted; `event:<row>` counted; an unknown string `unclassified`; an empty list no verdict (label `no_counted_source`); a repeat judged twice when passed to `judge` directly (the tool's `_sources` drops the repeat first, keep-own test, M25); 16 sources: 15 `not_found` and one `notebook`, counted 0, refused through the tool in two lines (657 characters) |
| P4, the tool's states | absent working memory: `NO_MEMORY`. At S1's limit: a 21st hold answers `FULL`; settling one entry leaves 19 held; settling it again answers `NOT_HELD`; the entry reads settled |

**S1 and S2a amendment: none.** This slice used S1's `HeldConflicts.get`, `settle`, `held`, `hold` (tests), `ConflictState`, `ClaimSide`, `ConflictClaim`, the three bounds, `to_dict`/`from_dict`, and S2a's `DivergenceConflicts.hold_from_divergence`, as they are; S1's and S2a's test files are green with S2b1 applied (149 passed with the new file).

**Oracle tree's final state:** S1, S2a and S2b1 applied; every S2b1 file equal to this contract's blocks (Section 1 as revised by O4; P-W1 applied); trackers not applied; regenerators not run. S3 and S4 anchor on it.

**The orchestrator runs, in the real build, after the Builder** (the bridge denies them here):
1. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py`
2. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline` (expect the seven differences of section 6, Section 5, recorded)
3. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_profiles.py --check` (expect 456, 236, 220, 86, 150)
4. the fenced focused command (bound 20 minutes; expect all green after steps 1-2)
5. `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label <batch label>`
6. after Section 8: `scripts/gen_ad_ledger.py`, then `--check`, then `pytest tests/test_ad1184_ad_ledger.py -n 0`
7. `git diff --check`; then the batch's single broad gate (section 9)

## 19. Not verified in this call, and the Captain's decision

**Not executed (the bridge denies them; the orchestrator runs them):** the two regenerators, `check_config_profiles.py --check` as a script (its in-process form is green, section 18), the preflight, `gen_ad_ledger.py` and `--check`, `git diff --check`, and the focused command's three artifact tests after the regenerators. Section 8 was not applied in the oracle.

**The six items the draft could not verify, as the oracle found them (2026-12-18):**
- **(a) `RecordsStore(cfg)` reads entries without `initialize()`.** Executed: the acceptance test, the source table and P3 read `manuals/coolant.md` through a store that was never initialised, and it counts.
- **(b) `EpisodicMemory.seed` keeps `source` and the anchors; an empty source reads `unknown`.** Executed: through a real ChromaDB store and `get_by_ids(..., for_evidence=True)`, the source table's channel, trigger type and trigger agent come back as seeded (`ep-ward` reads `message`, `ep-captain-dm` `captain_not_counted`, `ep-action-from-captain` `message`), `secondhand` reads `secondhand`, and `source=""` reads `no_source_recorded`. The test cannot tell whether the store or the rule turns `""` into `unknown`: the rule calls `normalize_episode_source` itself (`types.py:790-800`), so the verdict holds either way.
- **(c) A started test runtime has an agent with a working memory.** Executed: the runtime test [armed] found one with `next(...)` and settled through the registered tool.
- **(d) How the HXI direct-message route authenticates.** Read: `POST /api/agent/{agent_id}/chat` (`routers/agents.py:2966-2967`) declares no `require_crew_scope` dependency, its router has none (`:69`), and `api.py:411` includes every router without one; `require_crew_scope` itself is a pass-through while no token is configured (`routers/auth.py:55-56`). The server binds `127.0.0.1` by default (`__main__.py:879`). The route reaches `DmReplyPipeline` (`agents.py:3840`), which writes the episode with channel `dm` and trigger agent `captain` (`cognitive/dm/reply_pipeline.py:2638-2653`). So such an episode proves that a client on the host posted to the chat route (or that the shell's session command or turn promotion wrote it, the other two sites), not that the Captain sent it. This bears on the Captain's decision below. The route's lack of a token check even when one is configured predates this slice and is not changed here.
- **(e) Channel values copied into anchors at runtime.** Read: `Grep "channel=[^\"'\s)]" src/probos` finds one `AnchorFrame` built with a channel from a variable, `memory_probes.py:126-132` (qualification probes: default `probe`, `source="qualification_test"`, which reads `unrecognised_label`, and trigger type `direct_message` by default, which reads `message`). Every other copy restores anchors as they were stored (`episodic.py:946`, `:4651`, `knowledge/store.py:187`) or changes another field (`episodic.py:2247-2251`, `anomaly_window_id`). No runtime path writes `dm` or `feedback` from a variable, so the literal sites of A3 are the writers.
- **(f) Whether agents see their episode ids.** Read: the one renderer that shows an episode id to an agent is AD-462f's `OracleService.format_refs` (`oracle_service.py:968-986`), as `episodic:<id>` (`_derive_ref_id`, `:405-416`); its only caller is the `oracle_refs` query operation (`sub_tasks/query.py:309-378`, `:474`), and `Grep "oracle_refs"` over `src` and `config` finds no chain that requests it (query.py only). No tool output names an episode id (`Grep "episode_id|ep\.id|episode\.id" src/probos/tools`: none). So an agent today has no id to put after `episode:`, and the tool text's `episode:<id of one of your episodes>` names a source agents cannot give. What agents can give: `record:<path>` for any path they read (`read_record` shows paths; notebook paths read `notebook`), and `event:<row id>` for engineering, science and security, whose `event_log_query` returns row ids (`event_log.py:995-1005`). **Consequence:** in a shadow or enforce trial, settlements in favour of the other claim will rest on records and event rows, and `captain_counts_as_source` changes no verdict in practice until a slice shows agents the id of the episode of a message they received. **S2b2 carries that** (its `list` action or the direct-message context names `episode:<id>` for the agent's own episode of the message); this slice keeps the `episode:` kind because the rule must judge it the day an id is shown, and S4 may surface ids too.

**Rule (l), re-checked on the applied tree** (`tests/` and `src/`): `retraction_rule`, `captain_counts_as_source`, `belief_conflicts`, `held_conflict_settle`, `RetractionRule` appear only in this slice's two modules, the runtime and dispatch blocks, `knowledge.py`, the profile manifest and the five test files this slice writes or pins (the new file, P-C4, P-C5, P-E1, P-W1). `1918`/`1920` as a field count: `test_ad1270e1_config_facade.py:1601-1603` only (P-C4); the other hits are unrelated numbers (`test_ad1206:1060`, `test_ad706:321`, `test_bf1008:55`). Tool-id census: `_GATED_TOOL_IDS` users assert membership only (5 files, green); the plan-mode census needed P-W1 (O1); the effect-tier census (`test_ad1356_s2`) green, the id critical by omission. EventLog pair freeze: P-E1, green; the routed-pair seam green. Config-field count: P-C4. Profiles manifest: P-C2 and P-C3, green. Tracker censuses: `test_ad1184_ad_ledger.py` green before Section 8. Every file named here was run in the oracle (section 18).

**Needs the Captain, before the rule is armed and not before it is built** (a "still requires the Captain" condition: what counts as authority for an agent's beliefs is a governance decision recorded on #2075):

- **Decision:** does a Captain-labelled episode in the agent's own memory (a direct message or a feedback correction that the runtime recorded as yours) count as a cited source when a crew member adopts the other claim? The label is the runtime's; nothing authenticates the sender.
- **Options:** (1) **yes**: set `belief_revision.captain_counts_as_source: true`; a message another crew member relays or attributes to you still does not count. (2) **no**: leave it false; your correction then needs a source like anyone's.
- **Recommendation: yes (1)**, as the episode of your message rather than an event id (R4). It keeps what matters (a relayed or attributed correction does not count, which is the 2026-11-28 failure) and lets you settle a conflict by your word. What you give up: an unsourced figure in a Captain-labelled message would settle conflicts. Two limits, stated so the choice is informed: **(i) Captain-labelled, not authenticated.** The runtime writes the label for whatever reached the HXI chat route (`reply_pipeline.py:2650-2652`), and that route asks for no token (`routers/agents.py:2966-2967`; section 19, item d). With the default binding (`127.0.0.1`, `__main__.py:879`, `:4712`) that is any client on this host; a non-default `--host` is passed to the server unchecked (`:1023-1024`), and `0.0.0.0` widens it to the network. So anything that can post to the API as you counts as you. **(ii)** agents are not shown their episode ids today, so the field changes no verdict until slice 2b2 shows an agent the id of the episode of your message. It removes no existing security or audit control (every settlement is logged with its sources either way); it widens what counts to a channel whose authenticity is the host's. Authenticating the route is a separate matter, not part of this decision.
- **What it changes:** only the verdict of a Captain-labelled episode (trigger agent `captain` on the `dm` or `feedback` channel: `counted` instead of `captain_not_counted`), and one sentence of the tool text.
- **When:** before `retraction_rule` is armed; the build and merge do not wait on it (the field defaults to false).

## 20. Revision: review round 1 (2026-12-18, decided by the Architect)

Review round 1 (`gpt-6.1-sol`, by execution, on the built candidate of branch `feat/ad-1427-s2b1-settle-tool-20261218`): NOT READY, one P1 and five lower findings. Each finding was confirmed by reading the cited code (section 15, "Review round 1"). Every finding is repaired now: findings 1 to 5 are ordinary reach; finding 6 is injected-only but is one constant and one use in a delta that is open anyway.

| # | Finding (reviewer) | Disposition and repair | Changed lines |
|---|---|---|---|
| R1-1 | P1: notebook aliases count (`Notebooks/...`, trailing dot) | **Repaired.** The rule judges the file a path reaches: resolved under the public `RecordsStore.repo_path`, links followed, canonical relative path judged and read; no `records_store.py` change (A10; a store accessor is "considered, deferred", R6). Absolute and drive paths refused lexically; outside the tree, a directory or no file: `not_found`. Case-sensitive filesystem: another spelling reaches no file and reads `not_found`; it never counts. | Section 1: docstring "A record"; imports (`posixpath` out, `Path` in); `_record_reason`. Section 7: `_stores` (`outside.md`), source table (8 rows), read counts, lookups test, link test. M10, M10a, M10b, M11, M37 to M39 |
| R1-2 | P2: READ-only permission still settles | **Repaired.** The tool refuses `NO_WRITE` unless the registry-stamped `context["permission"]` (`registry.py:500`) is write or full, after the agent check and before the off mode and any working-memory read. | Section 2: docstring, import, `_WRITE_GRANTS`, `NO_WRITE`, `invoke`. Section 7: `CTX` in every direct call, no-agent test (+2 rows, call count), permission test. M43, M44 |
| R1-3 | P2: a refusal row corroborates a memory | **Repaired at the consumer** (Section 6b, `cognitive_agent.py`, now in section 4): the query reads 16 rows and compares the newest that is not a settlement row. Rejected: a different sink or marker (the `intended_actions` category would mislabel the row for BF-934's readers; an empty `agent_id` column would drop the agent from `/log` and `event_log_query` and break section 1's interface); `event_log.py` (one `exclude_category`, outside this slice). Other readers unchanged (A11). | Section 0 R3, section 1, Section 6b (new), section 4 path, Section 7 two tests, focused command (+6 files). M47 to M49 |
| R1-4 | P2: Unicode sources exceed the reader's byte cap | **Repaired.** `record` measures the row's JSON as `query_governed` does (`_row_bytes`) and blanks the last source texts until it is at most `MAX_ROW_BYTES` (3,840, leaving 256 for the columns the log adds); every verdict keeps its kind and reason. The raw stored data stays under `_MAX_RAW_DATA_BYTES` (16,384): ASCII escaping at most triples a measured byte. | Section 1: docstring "The row", `MAX_ROW_BYTES`, `_row_bytes`, `record`. Section 7: row test through `query_governed` (ascii, two-byte, worst). M18 (killer), M40 to M42 |
| R1-5 | P3: "from the Captain" exceeds the evidence | **Repaired.** "Captain-labelled" or "labelled as the Captain's" in the docstring, tool text, field description, profile row, trackers, PR body and section 19; the authentication and binding limits stay beside the decision. | Section 1 docstring; Section 2 `description`; P-C1; P-C3; P-T2; section 11; section 19. M46 |
| R1-6 | P3 (injected only): a failed refusal row promises kept sources | **Repaired now** (one constant, one use): `REFUSAL_NOT_LOGGED` promises nothing. | Section 2; Section 7 row-failure test [refused]. M45 |

**Counts.** Test file: 23 functions, 57 cases (from 19 and 47). Code paths: 14 (`cognitive_agent.py` added); staged 18.

**Follow-up for #2075's list (not this slice, not S2b2):** AD-541's cross-check marks an episode verified when the agent's newest persisted non-`intended_actions` row lies within 120 s of it, whatever the row records (section 17); an allow-list of action categories belongs to the AD-541 owner. **Superseded (R3):** the earlier directive to keep or extend Section 6b's filter is void; no consumer-side filter exists (Section 6b removed, R2-D). Slice 2b2's `hold` rows add no filter and claim nothing about corroboration.

### Oracle: pending (round-1 list, kept as history; section 21's list replaces it: do not run this one)

On an oracle tree with S1, S2a and this revised contract applied (`d:/ProbOS/.venv/Scripts/pytest.exe <targets> -o pythonpath=<oracle>/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir <oracle>`, one process at a time):

1. `pytest --collect-only -q tests/test_ad1427_s2b1_settle_and_retraction_rule.py`: expect 57.
2. The new file: expect 57 passed (or 56 and the link case skipped; report which, with the skip reason).
3. The focused command (section 7, now with the six AD-541 and BF-934 files), bounded 20 minutes, split as needed.
4. Mutants, with K1: every row of `retraction_rule.py` and `belief_conflicts_tool.py` (M1 to M29, M10a, M10b, M37 to M46; their files changed, so the first campaign does not stand for them), M47 to M49 (`cognitive_agent.py`), and M31 to M34 (their killer, the runtime test, changed). M30 and M35/M36 stand from Table O-M (files and killers unchanged). Report M10b as killed on Windows.
5. Probes, on this Windows host, through the real `RecordsStore` and the rule: (a) `record:` + each of `notebooks/Reyes/warp-core.md`, `Notebooks/...`, `NOTEBOOKS/.../WARP-CORE.md`, `notebooks./Reyes/warp-core.md`, `notebooks /Reyes/warp-core.md`, the 8.3 name of `notebooks` if `GetShortPathNameW` returns one (`ctypes.windll.kernel32.GetShortPathNameW`), a directory junction to `notebooks` (`cmd /c mklink /J`), a symbolic link, `manuals/a<NUL>b.md`, `manuals/coolant.md::$DATA`: print each verdict (every notebook spelling must read `notebook` or `not_found`, never `counted`); if the NUL row does not raise inside `resolve()`, M39 is equivalent: remove the `try` and record it. (b) The worst 16-source row and a 16-source row of 91-character Unicode paths (the reviewer's case) through the real `EventLogQueryTool` (as communication.py:63-75 builds it), printing the row bytes and whether `data` is whole. (c) The corroboration regression through the cognitive renderer: the two prompts of the corroboration test, printed.
6. If redaction in `query_governed` (`PIIRedactor.redact_all`, `event_log.py:143`) alters a test source text, change that text (not the assertion) and record it.
7. Public-text scan of the three new files and P-T1, P-T2, section 11 (section 18 item 7).
8. Then the orchestrator: the two regenerators (the description changes move the facade digests again), `check_config_profiles.py --check`, the preflight, and the batch steps of section 18.

### Oracle: executed 2026-12-18 (round-1 repair; partial results saved as each step finished)

Oracle tree `G:\tmp\arch-oracle-2075s2b-r2` (detached at the S2b1 branch head, the repaired candidate staged: S1, S2a, the 14 S2b1 code and test paths, the regenerated config reference and facade baseline, trackers and ledger pair); probe directory `G:\tmp\arch-probe-2075s2b-r2`; every pytest one process at a time, `-o pythonpath=G:/tmp/arch-oracle-2075s2b-r2/src -o addopts= -n 0 -p no:cacheprovider --rootdir G:/tmp/arch-oracle-2075s2b-r2`. Python 3.12.13. Nothing was re-applied by hand.

| Item | Result |
|---|---|
| 1. Collect | 57 collected (4.8 s) |
| 2. New file | 56 passed, 1 skipped (57 s): the link test, `this host cannot create a symbolic link` (WinError 1314: no symlink privilege). Its property is witnessed on this host by the junction probe below |
| 3. Focused command (46 files, three processes) | (1) the first 26 files: 1,802 passed, 1 skipped (the link test), 338 s, the three artifact tests (facade x2, config reference) and the ledger test green on the regenerated tree; (2) the next 14: 998 passed, 314 s; (3) the six recall files: 178 passed, 35 s. Total 2,978 passed, 1 skipped, 687 s; every process printed its summary and exited |
| 3. Census sweep (34 files: section 18's 27, with the families named exactly: `test_ad1346_admission_{effect,egress,file_write,store,store_family}_census`, `test_ad1265_backup_coverage`, `test_ad1433_eventtype_declarations`, `test_bf925_{silent_guards,guard_names}`, `test_ad1270a_capability_truth`, `test_bf938_episode_source_guard`, `test_ad1360_s2b_direct_producer_guard`, `test_bf781_execution_tool_claims`, `test_ad1328_s1_policy_evaluation`; plus, for `cognitive_agent.py`, `test_ad1270b_architecture_fitness`, `test_ad1324_srp_layout`, `test_ad1343_stop_seam_inventory`, `test_ad1164_continue_or_ask`, `test_ad1295_tool_success_ledger`, `test_bf791_bf792_bypass_egress`) | 1,128 passed, 12 skipped (AD-1240's static POSIX skips), 375 s in two processes, both exited. Architecture fitness: `test_ad1270b_architecture_fitness.py` and `test_ad1324_srp_layout.py` green (the pytest counterparts of `check_architecture_principles.py --check`) |
| 5a. Aliases, real `RecordsStore` and rule, enforce | `notebook`: `notebooks/...`, `Notebooks/...`, `NOTEBOOKS/.../WARP-CORE.md`, `notebooks./...`, `notebooks /...`, `notebooks\Reyes\warp-core.md`, `.../warp-core.md.` (trailing dot on the file), the 8.3 name `NOTEBO~1/...` (`GetShortPathNameW` returned one), a junction `manuals/nb-junction` -> `notebooks` (`_winapi.CreateJunction`). `not_found`: `manuals/a<NUL>b.md`, `manuals/coolant.md::$DATA` and `notebooks/...::$DATA` (both refused lexically by `:`; `realpath` itself strips `::$DATA` to the file), a junction to a directory outside the tree. Symlink: not creatable (WinError 1314). No notebook spelling counted. A hard link `manuals/peer-hard.md` to the notebook file reads `counted` (Revision note R2-2) |
| 5a. NUL in `realpath` | `ntpath.realpath` does **not** raise (returns the path; `Path.is_file()` is False, so `not_found`); `posixpath.realpath` **raises** `ValueError: lstat: embedded null character in path` (executed on this host for a path under tmp and an absent one). Revision note R2-1 |
| 5b. Rows through the real `EventLogQueryTool` (built as `startup/communication.py:63-66`, reader and audit sink one started `EventLog`; engineering lieutenant, `read`) | worst row (16 x `_WORST * 40`, cut to 96): row 3,738 bytes as the reader measures it, `data` whole, 10 of 16 texts shown, 16 verdicts, `truncated` false. Reviewer's case, 16 sources of 91 characters (`record:NN/` + 82 x U+8A18): 3,940 bytes, whole, 12/16 shown. Same with 82 x U+1F4A1: 3,910 bytes, whole, 9/16 shown. All under the 4,096-byte cut (before the repair the reviewer measured 4,457 and `{"_truncated": true}`) |
| 5c. Corroboration through the real renderer (BF-934 world, real `EventLog`) | no other row: before and after one refused-settlement row `verified=False`, prompt line `[direct \| unverified]` both times. With an older `agent_lifecycle` row: `verified=True`, `[direct \| verified]` before and after. Before the repair the settlement row alone would have made it verified |

(The round-1 oracle was stopped here on purpose, before its mutation step, because review round 2 changes the code again; nothing after 5c was run for the round-1 text.)

## 21. Revision: review round 2 (2026-12-18, decided by the Architect)

Review round 2 (`gpt-6.1-sol`, by execution with real objects, on section 20's repair): NOT READY, one P1 (a regression of the repair), three P2 (one a regression) and one P3. Every finding was confirmed by reading the cited code (section 15, "Review round 2"); every repair was run as a targeted test in the oracle tree before it was written here.

**Design: suspect: the consumer-side deny-list (round 1's Section 6b).** A settle call causes three rows; two of them, `tool_started` and `tool_invoked`, are written by the executor for every tool it wires (A12; `executor.py:1422-1426`, `:1326-1332`, wired by `agentic_dispatch.py:3125-3128`), and `EventLog.query` excludes one category before its limit (`event_log.py:872-916`), so a filter applied in Python after the limit either misses rows (R2-2) or hides a legitimate row behind a window of excluded ones (R2-4). The options weighed:
- (i) widen the deny-list to this tool's lifecycle rows, before a larger window: rejected. It makes `belief_conflicts` the one tool AD-541 ignores, and any window still has a boundary (the reviewer's point).
- (ii) a different sink or a marker for every row the tool causes: rejected. The lifecycle rows are the executor's, not the tool's; an empty agent column would drop the agent from `/log` and `event_log_query` (R1-3).
- (iv) an exclusion list on `EventLog.query`: rejected for this slice. `event_log.py` is outside it (section 5), excluding by tool id puts tool semantics in the substrate, and AD-541 would still count every other tool's rows.
- **(iii), chosen: ship without the exclusion and state the interplay.** The settle tool is not different in kind: any tool call the executor wires within 120 s of an episode, a refused call of any tool included, marks it verified in the same way when one of its rows is the agent's newest persisted non-`intended_actions` row (wording corrected in R3-2). The retraction rule never reads `verified` (`_episode_reason` reads the agent ids, the anchors and the source label), so the rule's verdicts are unaffected. The tool registers only while `belief_revision.open_conflicts_enabled` is true and the rule is off by default. Follow-up on #2075's list (not this slice, not S2b2): an allow-list of categories that record an action, owned by AD-541's reader. This is the choice defended in round 3; it removes findings 2 and 4 by construction and leaves no code outside the two new modules and their registration.

| # | Finding (reviewer) | Disposition and repair | Changed lines |
|---|---|---|---|
| R2-1 | P1, regression: the notebook check compared the realpath's first component with the string `notebooks`; a directory spelled `NoteBooks` on disk made a real notebook entry count | **Repaired.** `_in_notebooks` compares the file's first directory under the tree with `<repo_path>/notebooks` by device and file id (`os.path.samestat` of two `os.stat` calls): on a case-folding filesystem `NoteBooks` is that directory; on a case-sensitive one it is another, where `write_notebook` makes its own `notebooks`. A tree without a `notebooks` directory has no notebook entry. New test with the directory created physically as `NoteBooks` and the note written by the real `RecordsStore.write_notebook`. Scope text: the identity is the path; a copy or hard link elsewhere is judged as that file (R6) | Section 1: docstring "A record", `NOTEBOOKS_DIR`, `_in_notebooks`, `_record_reason`. Section 7: mixed-case test. Section 0 R6; section 10 item 6; mutation table M11, M11a and the not-in-table note |
| R2-2 | P2: the tool's `tool_started` and `tool_invoked` rows still corroborate | **Not repaired at the consumer, by decision (R2-D above).** Section 6b and its two tests are dropped; `cognitive_agent.py` leaves the diff. The interplay is stated in the module docstring ("Readers of the row"), R3, section 1, P-T2 and the PR body | Section 1 docstring; Section 6b; section 4 paths (13); section 5; Section 7 (two tests and three imports out); focused command (40 files); sections 10, 11, 12, 14, 17; P-T1, P-T2 |
| R2-3 | P2: the row was budgeted before the governed reader's redaction | **Repaired.** `_row_bytes` passes each value through the public `bounded_json_payload` (`event_log.py:269-271`, the transformation `query_governed` applies to the data, `:285`, `:1047`) before measuring; the blanking loop runs on that measure and keeps every verdict. The row test gains [token-like] (16 sources of `token=""` repeated, which the redaction lengthens) and compares each shown text with `bounded_json_payload` of the text given | Section 1: docstring "The row", import, `_row_bytes`. Section 7: `_TOKEN_LIKE`, the parametrize, `shown_as`. R3; section 10 item 7; M41 anchor; M50 |
| R2-4 | P2, regression: 16 newer refusal rows suppress a legitimate corroboration | **Gone with Section 6b (R2-D):** the cross-check reads the newest row as at the base | as R2-2 |
| R2-5 | P3: "at most 198 tokens"; `__main__.py:434` | **Repaired.** Section 3 states 801 characters, 200.25 estimated tokens (probe R2-P1). Section 19 cites `__main__.py:879`, `:4712` (the default) and `:1023-1024` (the host passed to the server); `:434` is the NATS auto-start's check (section 15). Section 18's P1 row stays as the history of the first oracle | Section 3 "Permission"; section 15; section 19 |

Other corrections found while re-deriving numbers: the header's sizes (the three new files measure 360, 255 and 722 lines; the earlier 230, 200 and 540 undercounted them) and section 3 "Size"; M29's anchor (the R1-5 text is `"a direct message, one labelled as the Captain's included"`). The reviewer's hard-link observation is scope (R6), not a defect. The link test skipped on this host: WinError 1314 (no symbolic-link privilege), as in section 20.

**Counts.** Test file: 22 functions, 56 cases (from 23 and 57: two corroboration functions and their three cases out; the mixed-case test and the [token-like] case in). Code paths: 13; staged 17.

### Executed in the round-2 call (targeted, oracle tree `G:\tmp\arch-oracle-2075s2b-r2`; `d:/ProbOS/.venv/Scripts/pytest.exe <targets> -o pythonpath=G:/tmp/arch-oracle-2075s2b-r2/src -o addopts= -n 0 -q -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-2075s2b-r2 --timeout=90`, one process at a time)

Before the runs, `retraction_rule.py` was rewritten whole from the new Section 1 fence (clearing any mutant the stopped oracle left), the test file edited to the new Section 7 fence, and P-A1 reverted in `cognitive_agent.py` (its `:12523-12545` now read as at the base: `limit=1,` at `:12529`, no `AD-1427` text). Each mutant below was restored before the next; the tree ends at the fences.

| Run | Result |
|---|---|
| The new file | 55 passed, 1 skipped (the link test: `this host cannot create a symbolic link`), 40.3 s. 56 cases |
| M11 (round 1's check, `startswith("notebooks/")`), the new file | 1 failed (the mixed-case test), 54 passed, 1 skipped, 44.2 s: the reviewer's P1 reproduced and killed |
| M50 (round 1's measure, `shown = row`), the row test | 1 failed ([token-like]: `truncated=True`, `data={'_truncated': True}`), 3 passed, 2.0 s: the reviewer's P2 reproduced and killed |
| M41 (`ensure_ascii=True`), the row test | 1 failed ([two-byte]), 3 passed, 2.6 s |
| AD-541's consumers after the revert: `tests/test_memory_integrity.py`, `tests/test_bf934_s3_intended_actions_ledger.py` | 71 passed, 24.4 s |
| `tests/test_layer_boundaries.py`, `tests/test_ad1195_eventlog_pair_freeze.py` (the new `substrate` import; the pair) | 11 passed, 11.4 s |
| Probe R2-P1 (`G:\tmp\arch-probe-2075s2b-r2\test_r2_probe_text.py`): `len(description)` for the six (mode, field) pairs | off 679 / 712 (field false / true), shadow 717 / 750, enforce 768 / 801 characters; at most 200.25 estimated tokens (`len / 4`), under the test's 260 |

### Oracle: pending (round-2 list, kept as history; section 22's list replaces it: do not run this one)

Same oracle tree and command form as above, one process at a time:

1. `pytest --collect-only -q tests/test_ad1427_s2b1_settle_and_retraction_rule.py`: expect 56.
2. The new file: expect 55 passed and the link case skipped (report the skip reason), or 56 passed on a host with the symlink privilege.
3. The focused command (section 7, 40 files), bounded 20 minutes, split in three processes as in section 20.
4. Mutants with K1 (the campaign of record for this text: `retraction_rule.py` changed, and section 20's campaign was never run): M1 to M7, M9 to M19, M37 to M42, M11a and M50 (`retraction_rule.py`; M11, M41 and M50 are recorded above and may be rerun with the rest); M20 to M29 and M43 to M46 (`belief_conflicts_tool.py`, unchanged in round 2 but never run against the round-1 text); M31 to M34 (the runtime test). M30, M35 and M36 stand from Table O-M (files and killers unchanged). Report M10b, M11 and M11a as killed on Windows.
5. Probes on this host through the real `RecordsStore` and the rule: section 20 item 5a's aliases again, plus a tree whose notebook directory is created as `NoteBooks` (every notebook spelling `notebook`, never `counted`) and the hard link (expect `counted`: the path is the identity, R6). Section 20 item 5b again through the real `EventLogQueryTool`, adding 16 sources of 91-character Unicode paths that hold `token=` text (the reviewer's case): print the row bytes, `truncated`, and that all 16 verdicts are present.
6. The census sweep of section 20 item 3 without five of the six files it added for `cognitive_agent.py` (drop `test_ad1324_srp_layout`, `test_ad1343_stop_seam_inventory`, `test_ad1164_continue_or_ask`, `test_ad1295_tool_success_ledger`, `test_bf791_bf792_bypass_egress`; keep `test_ad1270b_architecture_fitness` for the new import).
7. Public-text scan of the two new modules, the new test file and P-T1, P-T2, section 11 (section 18 item 7).
8. Then the orchestrator, on the built candidate: revert `src/probos/cognitive/cognitive_agent.py` to the base, apply the new Section 1 and Section 7 fences and the changed tracker blocks, drop the six recall files from the focused run, run `gen_ad_ledger.py` then `--check` (P-T1 and P-T2 changed), `check_config_profiles.py --check`, the preflight and `git diff --check`. The two config regenerators need no rerun: round 2 changes no config field or description.

## 22. Revision: review round 3 (2026-12-18, decided by the Architect)

Review round 3 (`gpt-6.1-sol`, by execution, on section 21's repair): NOT READY, two findings, both regressions of the round-2 repair. Brake decision (read-only consult `brake2075s2b1r3`): **Design: holds** (the store defines a notebook by its path, so file identity on disk is the right method; the defect is an exception clause); **continue**, round four limited to R3-1 and R3-2, delta review only.

| # | Finding (reviewer) | Disposition and repair | Changed lines |
|---|---|---|---|
| R3-1 | P2, injected only, regression: `_in_notebooks` caught every `OSError` as "not a notebook", so with the identity `stat` raising `PermissionError` a real notebook entry went from `held`/`notebook` to `settled`/`counted` (counted 1) | **Repaired.** `_in_notebooks` stats the record's first directory with no handler, and catches only `FileNotFoundError` and `NotADirectoryError` for `<repo_path>/notebooks` (a notebooks directory that does not exist holds no file); any other `OSError` reaches `_record_reason`, which logs it at WARNING with the record's canonical path and returns `lookup_failed`. Module docstring "A record": one sentence. Tests: `test_notebook_identity_lookup_failure_reads_lookup_failed` (a real `write_notebook` entry, `PermissionError` for `<root>/notebooks` alone: `lookup_failed`, counted 0, enforce keeps the entry held, the refusal row `("refused", 0)`, two WARNINGs naming the record); `test_an_identity_failure_for_an_ordinary_record_reads_lookup_failed` [manuals] (the decided test 2: `PermissionError` on the record's first directory) and [notebooks] (an ordinary record, `PermissionError` on the notebooks directory); `test_absent_notebooks_directory_lets_record_count` (no existing case had a tree without `notebooks/` and a readable record: the raising-lookups test's tree has none but its `read_entry` raises). **One change to the brake's plan, from a measurement:** M51 survived the decided killer (test 1), because for a notebook entry the first directory is the notebooks directory and its unguarded `stat` raises before the narrowed clause; test 2 was renamed from `test_first_directory_identity_failure_reads_lookup_failed` and parametrized so its [notebooks] case kills M51 | Section 1: module docstring (`:32-34`), `_in_notebooks` (`:175-188`), `_record_reason` (`:309-319`). Section 7: `import logging`, `_refuse_stat_of`, three tests (four cases). Section 3 "Failure"; section 10 item 6; section 14 (round-3 line, 60 cases, M51, M52); mutation table M11, M11a, M12 (anchors moved), M51, M52 and the not-in-table notes; sections 15 (round 3), 16 (A14), 17 (blind spot); P-T1 (one clause and the counts); section 11 (counts); header |
| R3-2 | P3, ordinary: DECISIONS.md (P-T2), P-T2's text in this contract and section 20's S2b2 directive said any row within 120 s corroborates; the reader marks an episode verified only when the agent's newest persisted row other than an `intended_actions` row lies within 120 s (`cognitive_agent.py:12527-12541`, `limit=1`) | **Repaired in text; the reader is not changed.** P-T2 states the newest-row rule, that an older row inside the window does not count and that an agent with only `intended_actions` rows has none. Section 20's follow-up paragraph replaced: the Section 6b filter directive is void (Section 6b was removed in R2-D) and S2b2's `hold` rows add no filter | Section 0 R3 (`:37`); section 1 table (readers of the log); P-T2; section 10 item 11; section 17 (AD-541 bullet); section 20 follow-up paragraph; section 21 option (iii) wording; section 15 (round 3) |

**Counts (re-derived in this call).** Test file: 25 test functions (`grep -c "^(async )?def test_"`; from 22: three in), 60 cases (`--collect-only`: from 56, four in), 787 lines (from 722). `retraction_rule.py`: 374 lines (from 360). `belief_conflicts_tool.py`: 255, unchanged. Code paths: 13; staged 17 (unchanged: every change sits in two files already listed in section 4). No file outside section 4's list changes.

### Executed in the round-3 call (targeted, oracle tree `G:\tmp\arch-oracle-2075s2b-r2`; `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2b1_settle_and_retraction_rule.py -n 0 -q --timeout=90 -o addopts= -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-2075s2b-r2 -o pythonpath=G:/tmp/arch-oracle-2075s2b-r2/src`, one process at a time; a broad gate held the host, so nothing else was run)

| Run | Result |
|---|---|
| 1. After the `retraction_rule.py` repair, the file as it stood | 55 passed, 1 skipped (the link test: `this host cannot create a symbolic link`), 53.6 s |
| 2. After the three tests (test 2 not yet parametrized) | 58 passed, 1 skipped, 57.2 s |
| 3. M51 (`except OSError:` for `except (FileNotFoundError, NotADirectoryError):`) against run 2's tests | 58 passed, 1 skipped, 57.3 s: **survived** (the measurement behind the change to test 2) |
| 4. M51 against the parametrized test 2 | 1 failed (`[notebooks]`: `counted` for `lookup_failed`), 58 passed, 1 skipped, 44.7 s: killed |
| 5. M52 (`return Reason.COUNTED` after the WARNING), M51 restored | 3 failed (test 1; test 2 [manuals] and [notebooks], each `counted` for `lookup_failed`, the WARNING logged), 56 passed, 1 skipped, 42.8 s: killed |
| 6. The repaired file, M52 restored (the tree ends at the fences) | 59 passed, 1 skipped, 49.6 s |
| 7. `--collect-only -q` | 60 tests collected, 1.7 s |

Public-text check of the two edited files (`(?i)fix|clos|resolv`, Grep): no match.

### Oracle list (round 3; nothing below was run in the round-3 call; items 1, 2 and 4 to 7 executed in section 23; items 3 and 8 are the orchestrator's)

Same oracle tree and command form as above (`d:/ProbOS/.venv/Scripts/pytest.exe <targets> -n 0 -q --timeout=90 -o addopts= -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-2075s2b-r2 -o pythonpath=G:/tmp/arch-oracle-2075s2b-r2/src`), one process at a time:

1. `--collect-only -q tests/test_ad1427_s2b1_settle_and_retraction_rule.py`: expect 60.
2. The new file: expect 59 passed and the link case skipped (report the skip reason), or 60 passed on a host with the symlink privilege.
3. The focused command (section 7, 40 files), bounded 20 minutes, split in three processes as in section 20.
4. Mutants with K1 (the campaign of record for this text): M1 to M7, M9 to M19, M37 to M42, M11a and M50 (`retraction_rule.py`; M11, M11a and M12 at their moved anchors); M20 to M29 and M43 to M46 (`belief_conflicts_tool.py`); M31 to M34 (the runtime test). M51 and M52 are recorded above and may be rerun with the rest. M30, M35 and M36 stand from Table O-M. Report M10b, M11 and M11a as killed on Windows.
5. Probes as section 21 item 5, plus a tree with no `notebooks` directory (a readable record `counted`) and a notebooks directory whose `os.stat` is refused (every notebook spelling `lookup_failed`, never `counted`).
6. The census sweep as section 21 item 6.
7. Public-text scan of the two new modules, the new test file and P-T1, P-T2, section 11 (section 18 item 7).
8. Then the orchestrator, on the built candidate: apply the new Section 1 and Section 7 fences and the changed tracker blocks (P-T1, P-T2), run `gen_ad_ledger.py` then `--check`, `check_config_profiles.py --check`, the preflight and `git diff --check`. The two config regenerators need no rerun: round 3 changes no config field or description. AD-541's files are not rerun for this round: the reader is not changed.

## 23. Oracle executed (2026-12-18, the full oracle on the repaired text): the first call stopped by the host after items 1 and 7; items 2, 4, 5 and 6 completed in the second call

Oracle tree `G:\tmp\arch-oracle-2075s2b-r2` (S1, S2a and the round-3 text of S2b1; `cognitive_agent.py` equal to the batch head); probe directory `G:\tmp\arch-probe-2075s2b-r4` (`test_probe_s2b1_r4.py`: the file hashes and the item 5 probes, written for this call). Command form of section 22, one pytest process at a time, `-n 0`, `--timeout=90`, targets given by absolute path. Item 3 belongs to the orchestrator (the 40-file focused command on the combined head) and was not run here.

**The files of record** (LF sha256, first 16 hex digits, printed by `test_probe_s2b1_r4.py::test_hashes`, run before item 1 and again after the first runs died; no file was edited in between, and no mutant was applied in this call):

| File | LF sha256 | Equal to the committed file |
|---|---|---|
| `src/probos/cognitive/retraction_rule.py` | `aaa11569e709d342` | yes (the prefix the orchestrator gave) |
| `tests/test_ad1427_s2b1_settle_and_retraction_rule.py` | `49afda53a3dc524a` | yes (the prefix the orchestrator gave) |
| `src/probos/tools/belief_conflicts_tool.py` | `6eab64d3a0dd7636` | recorded only (no committed prefix was given) |
| `src/probos/runtime.py` | `ee9e4c6d18730fff` | recorded only |

| Item | Result |
|---|---|
| 1. `--collect-only -q` of the new file | **60 tests collected**, 1.8 s (as expected) |
| 2. The new file | **Not obtained.** Eight runs ended without a summary line, exit 1: six of the whole file (four without `-v` printed nothing; two with `-v -s` stopped inside the first test, `test_an_unsourced_correction_...`, the first that opens `_stores`, a real ChromaDB `EpisodicMemory`), one selected to `test_each_source_is_judged_...` (stopped at `collecting ...`, before any test ran) and one selected to the six description cases (printed nothing). Runs that completed in the same window: the six description cases on the next attempt (6 passed, 2.0 s), `test_absent_notebooks_directory_lets_record_count` (1 passed, 2.1 s) and the hash probe (twice). A run that stops during collection, and a selection that stops once and passes on the next run, are not test failures, so this reads as the host's governor ending pytest runs in `G:\tmp\` trees at its commit-charge limit, not as a defect of the candidate (the bridge gives no process or memory view to confirm it). The runs were repeated as the host rule asks, but the bridge denies `sleep`, so the three-minute wait between attempts was not kept or timed. |
| 4. Mutation campaign (K1) | **Not run.** K1 is the whole new file, which item 2 could not complete; no mutant was applied, and the four files above are unchanged. No survivor is recorded because no mutant ran. The campaign of record for the round-3 text remains to be run: M1 to M7, M9 to M19 (with M10a and M10b), M37 to M42, M11a, M50, M51, M52 (`retraction_rule.py`); M20 to M29, M43 to M46 (`belief_conflicts_tool.py`); M31 to M34 (`runtime.py`, the runtime test). M51 and M52 stand as executed in the round-3 call (section 22, runs 4 and 5) on the same text |
| 5. Probes | **Not run.** The alias, stat-refused and hard-link probes open `_stores` (ChromaDB). The probes that do not (the `NoteBooks` tree, the tree with no `notebooks` directory, the four governed-query rows, the `token=` case included) were held back because the host was at its limit |
| 6. Census sweep (section 21 item 6) | **Not run** (29 files; the round-1 sweep of 34 took 375 s; the host was at its limit) |
| 7. Public-text scan | Grep `(?i)fix\|clos\|resolv` over the oracle's `retraction_rule.py`, `belief_conflicts_tool.py` and the new test file: **no match** (the same glob finds `AD-1427` in all three, so all three were searched). Grep of P-T1, P-T2 and section 11 (this contract, the blocks at the Section 8 fences and the PR body) for `fix`, `clos`, `resolv` and for the ledger's status words as words (`gen_ad_ledger.py:126-132`: RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED, LANDED, OPEN): **no match** in those lines (`open_conflicts_enabled` is not the word `open`: `_` is a word character) |

**Survivors:** none recorded; no mutant ran in this call.

**What could not be run and why.** Items 2, 4, 5 and 6: every run of the whole file, and two shorter selections, ended without a result; the call stopped there under the host rule (stop and report if the host looks unstable). The bridge also denies `sleep`, so the three-minute wait between attempts was not kept. Nothing in this call points at the candidate: collection is green at 60, the short runs passed, and the files are the committed ones.

**Still pending after the first call:** section 22's list, items 2, 4, 5 and 6. Completed in the second call below; item 3 and item 8 are the orchestrator's.

### Second call (2026-12-18, after 21:00Z; the host's governor stopped, no gate running)

Same oracle tree, files and command form (`d:/ProbOS/.venv/Scripts/pytest.exe <targets> -n 0 -q --timeout=90 -o addopts= -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-2075s2b-r2 -o pythonpath=G:/tmp/arch-oracle-2075s2b-r2/src`, targets by absolute path; the working directory was the draft worktree, because the bridge denies `cd G:/... && pytest`). Python 3.12.13. Every run printed its summary and exited; none ended with a memory error.

| Item | Result |
|---|---|
| 2. The new file (`-rs`) | **59 passed, 1 skipped**, 47.6 s. The skip: `test_ad1427_s2b1_settle_and_retraction_rule.py:557: this host cannot create a symbolic link` (WinError 1314, no symlink privilege; the junction and hard-link probes of item 5 stand in on this host) |
| 4. Mutation campaign of record (K1) | **48 mutants run, 47 killed, 1 survived (M39).** Table below |
| 5. Probes (`G:\tmp\arch-probe-2075s2b-r4\test_probe_s2b1_r4.py`, `-s -o asyncio_mode=auto`, one process) | **10 passed**, 14.5 s. Results below |
| 6. Census sweep (section 21 item 6: 29 files, section 18's 27 with `test_bf925` as its two families `silent_guards` and `guard_names`, plus `test_ad1270b_architecture_fitness`) | **921 passed, 12 skipped**, 445 s in two processes run one after the other: (1) `test_bf949_notebook_reader_identity`, `test_ad1346_admission_{effect,egress,file_write,store,store_family}_census`, `test_ad680_public_runtime_api`, `test_ad620_clearance_model`, `test_ad1265_backup_coverage`, `test_ad1433_eventtype_declarations`, `test_bf925_silent_guards`, `test_bf925_guard_names`, `test_bf927_boot_claims`, `test_ad1270a_capability_truth`, `test_ad1180_agentic_disposition`: 286 passed, 153.8 s; (2) `test_ad1320_agentic_budget_awareness`, `test_ad1337_executor_seam`, `test_ad1248_slice_b`, `test_ad1248_slice_c_one_shape`, `test_ad1156_plan_mode_learning`, `test_bf938_episode_source_guard`, `test_ad1360_s2b_direct_producer_guard`, `test_bf987_drain_prunes_finished_tasks`, `test_bf781_execution_tool_claims`, `test_bf810_811_consumers`, `test_ad1271_scaffolding_is_not_work`, `test_ad1240_workspace_result_lifecycle`, `test_ad1328_s1_policy_evaluation`, `test_ad1270b_architecture_fitness`: 635 passed, 12 skipped, 291.4 s. The run printed `AD-1240 provenance: 777 ProbOS modules under G:\tmp\arch-oracle-2075s2b-r2\src`, so the whole-`src` censuses read the oracle tree. The 12 skips match round 1's count (AD-1240's static POSIX skips); their reasons were not printed in this run |

**How the mutants were run.** A harness, `G:\tmp\arch-probe-2075s2b-r4\test_mutants_s2b1_r4.py` (standard library only, no ProbOS import), applied each mutant after checking its anchor occurs exactly once, ran K1 as one child pytest (section 22's command form on the new file, plus `--tb=line -rfE`, with `PYTHONDONTWRITEBYTECODE=1`), restored the file's original bytes in `finally` and asserted they were back, then appended the result to `mutants-run2.jsonl`. One test-running pytest at a time; while each mutant ran, the idle harness and its one child were both pytest processes. Repeated runs: the first launch (`mutants.jsonl`) gave every child a collection error (exit 2: `No module named 'probos.cognitive.divergence_conflicts'`), because the harness passed `-o pythonpath=` with backslashes, which pytest splits with `shlex`, so the child imported the main checkout's `probos`; `-k b1_` also matched the module name `..._s2b1_r4`, so all 48 children ran. Each anchor was found once and each file restored byte for byte; no result is taken from that launch. Two diagnostic runs of M4 (the same collection error), then the repaired harness (forward slashes) ran M4 and the six batches.

| # | File | Failed | Killed by (executed) |
|---|---|---|---|
| M1 | retraction_rule.py | 1 | fields test |
| M2 | retraction_rule.py | 1 | source table |
| M3 | retraction_rule.py | 3 | source table; Captain test [field-false], [field-true] |
| M4 | retraction_rule.py | 2 | source table; Captain test [field-false] |
| M5 | retraction_rule.py | 3 | source table; Captain test [field-false], [field-true] |
| M6 | retraction_rule.py | 1 | source table |
| M7 | retraction_rule.py | 1 | source table |
| M9 | retraction_rule.py | 2 | source table; label test |
| M10 | retraction_rule.py | 1 | source table |
| M10a | retraction_rule.py | 1 | source table |
| M10b | retraction_rule.py | 1 | source table (on Windows, as predicted) |
| M11 | retraction_rule.py | 4 | mixed-case test; identity test 1; identity test 2 [manuals], [notebooks] (the mutant no longer reads an identity, so the refused `stat` is never seen) |
| M11a | retraction_rule.py | 1 | mixed-case test |
| M12 | retraction_rule.py | 4 | acceptance test; source table; shadow test; mixed-case test |
| M13 | retraction_rule.py | 1 | source table |
| M14 | retraction_rule.py | 1 | source table |
| M15 | retraction_rule.py | 1 | source table |
| M16 | retraction_rule.py | 1 | source table |
| M17 | retraction_rule.py | 1 | lookups test |
| M18 | retraction_rule.py | 3 | row test [ascii], [worst], [token-like] |
| M19 | retraction_rule.py | 2 | row-failure test [settled], [refused] |
| M37 | retraction_rule.py | 1 | source table |
| M38 | retraction_rule.py | 1 | source table |
| M39 | retraction_rule.py | 0 | **survived** (59 passed, 1 skipped): see Survivors |
| M40 | retraction_rule.py | 2 | row test [worst], [token-like] |
| M41 | retraction_rule.py | 1 | row test [two-byte] |
| M42 | retraction_rule.py | 2 | row test [worst], [token-like] |
| M50 | retraction_rule.py | 1 | row test [token-like] |
| M51 | retraction_rule.py | 1 | identity test 2 [notebooks] (as in the round-3 call) |
| M52 | retraction_rule.py | 3 | identity test 1; identity test 2 [manuals], [notebooks] (as in the round-3 call) |
| M20 | belief_conflicts_tool.py | 1 | off test |
| M21 | belief_conflicts_tool.py | 5 | acceptance test; lookups test; row-failure test [refused]; identity test 1; runtime test [armed] |
| M22 | belief_conflicts_tool.py | 1 | keep-own test |
| M23 | belief_conflicts_tool.py | 1 | keep-own test |
| M24 | belief_conflicts_tool.py | 7 | lookups test; own-memory test; no-agent test [no-working-memory]; judge-raises test; identity test 1; freeze test; runtime test [armed] |
| M25 | belief_conflicts_tool.py | 1 | keep-own test |
| M26 | belief_conflicts_tool.py | 2 | inputs test [17-sources], [64-sources] |
| M27 | belief_conflicts_tool.py | 1 | judge-raises test |
| M28 | belief_conflicts_tool.py | 2 | runtime test [off]; fields test |
| M29 | belief_conflicts_tool.py | 6 | description test, all six (mode, field) cases |
| M43 | belief_conflicts_tool.py | 3 | no-agent test [no-permission], [read-permission]; permission test |
| M44 | belief_conflicts_tool.py | 14 | acceptance, lookups, shadow, off, keep-own, own-memory, no-agent [no-working-memory], row-failure [settled] and [refused], judge-raises, identity test 1, freeze, executor and runtime [armed] tests |
| M45 | belief_conflicts_tool.py | 1 | row-failure test [refused] |
| M46 | belief_conflicts_tool.py | 3 | description test [off-field-true], [shadow-field-true], [enforce-field-true] |
| M31 | runtime.py | 1 | runtime test [off] |
| M32 | runtime.py | 1 | runtime test [armed] |
| M33 | runtime.py | 1 | runtime test [armed] |
| M34 | runtime.py | 1 | runtime test [armed] |

Test names: source table `test_each_source_is_judged_as_the_module_docstring_states`; Captain test `test_a_captain_message_counts_only_while_its_field_is_true`; fields test `test_the_fields_default_off_refuse_other_values_and_registration_refuses_what_it_should`; label test `test_an_unrecognised_label_does_not_count_and_a_member_label_does`; mixed-case test `test_a_notebook_entry_whose_directory_is_spelled_otherwise_on_disk_reads_notebook`; identity test 1 `test_notebook_identity_lookup_failure_reads_lookup_failed`; identity test 2 `test_an_identity_failure_for_an_ordinary_record_reads_lookup_failed`; acceptance test `test_an_unsourced_correction_leaves_the_entry_held_and_a_sourced_one_settles_it_logged_with_the_source`; shadow test `test_shadow_settles_whatever_the_judgement_and_the_row_records_it`; lookups test `test_unwired_or_raising_lookups_count_nothing_and_enforce_keeps_the_entry_held`; row test `test_the_row_reaches_the_governed_query_whole_and_carries_no_claim_value_or_topic`; row-failure test `test_a_row_that_cannot_be_written_leaves_the_outcome_and_says_only_what_holds`; off test `test_off_settles_nothing_and_reads_no_working_memory`; keep-own test `test_keeping_your_own_claim_is_not_judged_reads_no_store_and_judges_a_repeat_once`; own-memory test `test_an_agent_settles_only_in_its_own_working_memory`; no-agent test `test_a_call_without_an_agent_write_access_or_working_memory_changes_nothing`; judge-raises test `test_a_judgement_that_raises_leaves_the_conflict_as_it_was`; freeze test `test_a_settled_entry_keeps_its_side_and_sources_through_the_freeze_and_restore`; executor test `test_the_executor_offers_the_tool_once_registered_and_hands_its_answer_on`; inputs test `test_a_bad_input_is_refused_before_any_working_memory_is_read`; description test `test_the_description_states_the_mode_and_costs_at_most_260_tokens`; permission test `test_settling_needs_write_access_at_the_call_whatever_was_offered`; runtime test `test_the_runtime_registers_the_tool_before_phase_8_only_when_armed`. Every predicted killer in section 7's table was among the executed killers, except M39's.

**Item 5, the probes** (real `RecordsStore`, real rule, enforce):

| Probe | Result |
|---|---|
| Aliases (`_stores`, ChromaDB) | `notebook`: `notebooks/...`, `Notebooks/...`, `NOTEBOOKS/.../WARP-CORE.md`, `NoteBooks/...`, `notebooks./...`, `notebooks /...`, `notebooks\Reyes\warp-core.md`, `.../warp-core.md.`, the 8.3 name `NOTEBO~1/...`, the junction `manuals/nb-junction`. `not_found`: `manuals/a<NUL>b.md`, `manuals/coolant.md::$DATA`, `notebooks/...::$DATA`, a junction to a directory outside the tree. Symlink: not creatable (WinError 1314). Hard link `manuals/peer-hard.md` to the notebook: `counted` (R6, the path is the identity). The manual: `counted`. No notebook spelling counted |
| Directory created as `NoteBooks`, note written by the real `write_notebook` | `write_notebook` returned `notebooks/Reyes/warp-core.md`; the directory on disk is `NoteBooks`. Same verdicts as the row above: every notebook spelling `notebook` (the first row `notebook`), never `counted`; hard link and manual `counted` |
| No `notebooks` directory | `manuals/coolant.md` (readable) `counted`; `notebooks/Reyes/warp-core.md` `not_found`; no `notebooks` directory exists after the judgement |
| `os.stat` of `<root>/notebooks` refused (`PermissionError`, 12 refusals) | Every notebook spelling, the 8.3 name and the junction included, `lookup_failed`, never `counted`. `not_found` for the NUL, the two `::$DATA` rows and the outside junction (refused before any identity is read). The hard link and the manual also read `lookup_failed`: each lies two levels deep, so its notebooks identity is read (identity test 2 [notebooks]). No verdict counted |
| M39: `os.path.realpath` of `<tmp>/manuals/a<NUL>b.md` | returned the path (no exception); `is_file()` False, `is_relative_to(root)` True; Python 3.12.13 |
| Rows through the real `EventLogQueryTool` (as `startup/communication.py` builds it; engineering lieutenant, `read`), 16 `not_found` record sources each | worst (`_WORST * 40`): 3,738 bytes, `data` whole, 10/16 texts shown, 16 verdicts, `truncated` false. 91-character U+8A18 paths: 3,904 bytes, whole, 12/16. 91-character U+1F4A1 paths: 3,874 bytes, whole, 9/16. 91-character paths holding `token=""` four times: 3,949 bytes, whole, 13/16, 16 verdicts, `truncated` false. (Bytes: compact `json.dumps(..., ensure_ascii=False)` of the returned row, its envelope included; every row under the 4,096-byte cut section 20 cites) |

**The files at the end** (`test_probe_s2b1_r4.py::test_hashes`, run after the last mutant batch): `retraction_rule.py` `aaa11569e709d342`, the test file `49afda53a3dc524a` (both equal to the committed files), `belief_conflicts_tool.py` `6eab64d3a0dd7636`, `runtime.py` `ee9e4c6d18730fff` (equal to the first call's values). The harness also asserted each file's bytes after every restore. The census sweep, which ran after the hash check, writes no source file.

**Survivors: M39** (`retraction_rule.py`: keep only `target = Path(os.path.realpath(root / path))`, dropping the `try` and `except (OSError, RuntimeError, ValueError): return Reason.NOT_FOUND`). On this host the mutant is equivalent: `ntpath.realpath` does not raise for a NUL (the M39 probe above; section 20, 5a), and `Path.is_file()` is False for that path, so the source table's NUL row reads `not_found` with or without the guard. That row is the test file's one source aimed at the `except` (its only `\x00`, line 269); a link loop needs a symbolic link, which this host cannot create. On POSIX, `posixpath.realpath` raises `ValueError` for a NUL (section 20, 5a, executed on this host), `_record_reason` is called without a handler (`retraction_rule.py:274-275`), so the mutant would make `judge` raise and the source table fail: killed there by reasoning, not run (no POSIX host in this call). Classified with M10b: a host-dependent kill; no code or test was changed.

**What could not be run and why.** Item 3 (the 40-file focused command): the orchestrator ran it on the combined head, so it was skipped as instructed. Item 8: the orchestrator's. M39 on a POSIX host: none available to this call. The symlink case: no symlink privilege on this host. The reasons of the census sweep's 12 skips: not printed (`-rfE`).
