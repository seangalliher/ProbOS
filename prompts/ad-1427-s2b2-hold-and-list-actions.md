# AD-1427 S2b2 (#2075): a crew member holds a contradicting claim and lists its held belief conflicts through the crew tool `belief_conflicts`

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18

**Status:** drafted; **Oracle: executed 2026-12-19** in `G:\tmp\arch-oracle-2075s2b2` (a clean checkout of `2dab537d8`, tree `28809b7ff`), section 18 items 1 to 9; results in sections 18 and 19, corrections in section 19's Revision notes O1 to O7. **Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19 (UTC), after review round 1 (two P2 findings in `list_text`): Revision notes O10 to O16, **oracle re-run 2026-12-19** (section 18, items 10 to 15). **Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19 (UTC), after review round 2 (two P2, two P3): Revision notes O19 to O25, **oracle re-run 2026-12-19** (section 18, items 16 to 22). **Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19 (UTC), after review round 3 (one P2, three P3) and the brake's decision (continue, one round 4): Revision notes O27 to O34, **oracle re-run 2026-12-19** (section 18, items 23 to 31). The drafting call ran no test; every count below is now an executed result unless it says *estimated*. **Owning issue:** #2075 (AD-1427), a slice of epic #2073 (AD-1425); the PR says `Refs #2075`. **Dependencies:** the batch S1 + S2a + S2b1 of #2075 (head `2dab537d8fa8157289dee8793872bead8a4119a6`, tree `28809b7ff23e3154cde02165c6921a1a6ea84325`), merged into main first. This slice edits S2b1's two modules and S2b1's test file as code on main, not as amendments to their contracts. **Base:** that head (or main after the batch merges, whose tree is the same). **Size (measured by the oracle):** one rewritten module (`tools/belief_conflicts_tool.py`, 255 to 513 lines after O19, 525 after O27), 27 added lines in `cognitive/retraction_rule.py` (31 after O22, 35 after O30, *estimated* +35 -4), four edited lines in S2b1's test file (three blocks), three added lines in the census test, and a new test file of 788 lines (24 functions, 79 cases; 683, 21 and 63 before O31). Before O10 the build measured 726 changed lines (`git diff --numstat`: +698 -28); after O10 874 (+846 -28, O18); after O19 1,027 (+999 -28, read back by the orchestrator, O26); after O27 to O31 *estimated* 1,148 (+1,120 -28: the tool +12, the rule +4, the test file +105), over the 600-line guide by the test file; kept as one Builder milestone (section 19, O6, O24, O34). **No new AD or BF number:** AD-1427 is allocated (#2075). **No new config field, EventType or store.**

---

## 0. What is decided already, cited and not re-decided

- The slicing comment 7832751423 on #2075 and the decisions record 7850425501 ("2b2 (the tool's hold and list actions)"); S2b1 section 0, R1: S2b2 is "the tool's `hold` action (an agent holds a correction it meets, the 2026-11-28 scenario) and its `list` action (every held entry with its sources, past S1's three rendered lines), and a way for the agent to name the episode of a message it received as `episode:<id>`".
- S1: `HeldConflicts.hold` stores both claims as given and judges no source (`open_conflicts.py:6-7`); identity is agent + topic + source ids, not the claim values (`:13-16`, `:149-157`); a repeat with the same values is `UNCHANGED` (`:17-18`, `:326-327`); at the store's limit with no settled entry `hold` returns `FULL` and stores nothing (`:19-21`, `:342-346`).
- S2b1: the rule judges only the sources cited when the other claim is adopted (`retraction_rule.py:4-7`, `:11-14`); it never reads a claim's label (Absence A4). An event source whose row has category `belief_revision` reads `settlement_row` (`:345`). The tool is registered while `belief_revision.open_conflicts_enabled` is true (`belief_conflicts_tool.py:243-253`) and offered at WRITE to the six crew departments (`agentic_dispatch.py`, S2b1 P-D2).
- No EventType is added, so there is no Section 0 of event types.

**Refinements this contract makes (the Architect's, inside the envelope):**

- **R1. S2b2 is cut in two; this contract is S2b2 = the actions `hold` and `list`.** The episode-id visibility is **slice 2b3**, named here and not drafted. Why the cut, from the census:
  - Showing an id touches two recall builders, `cognitive_agent.py:12495-12547` (`_recall_relevant_memories`) and `proactive.py:2229-2250` (the proactive path), and the one renderer `_format_memory_section` (`cognitive_agent.py:10825-10889`), which five prompt paths call (`:6457`, `:6684`, `:11227`, `:11568`, `:11777`). Each needs a flag-off byte-equal test through the real renderer, and the AD-979d peer path (`:12794-12815`) must be left out (another agent's episode reads `not_found` and is not the agent's to cite). With hold and list that is well over the 600-line guide.
  - S3 changes `proactive.py` in the same batch window (S3 section 6, Section 3), so 2b3 would share a file with S3; S2b2 as cut shares only the tracker files with S3 (section 3, "The batch").
  - **The cut is safe:** acceptance line 1 of #2075 ("an agent shown a contradicting figure with a source can hold both and is shown the entry next cycle") needs no episode id, because a hold judges no source (S1 `:6-7`); the agent states the source as it has it. Acceptance line 2 is S2b1's and is met through `record:` sources (S2b1 section 19, item f). What 2b3 adds is the ability to cite `episode:<id>`, which also makes `captain_counts_as_source` effective (S2b1 section 19, limit ii).
- **R2. `hold` judges nothing and writes one event log row.** A hold is the agent's own working-memory note, not a belief change; the rule judges at settle time (S2b1). The row exists so the Captain can read a trial: the executor's own tool rows name the tool and the parameter *names* only (`executor.py:1148-1154`: `tool_id`, `parameter_names`), so without a row a hold, a list and a settle look alike in the log. The row is in the settlement category, so a hold row cited as an event source reads `settlement_row` and does not count (`retraction_rule.py:345`; T14). The writer is `RetractionRule.record_hold`, beside `record`, so one module owns every write to that category (the single event-emission owner rule) and the tool needs no new constructor argument, the runtime block (`runtime.py:3798-3818`) is unchanged.
- **R3. Both claims of a crew hold carry the label `unknown`.** The rule never reads a label (A4); `render` shows it (`open_conflicts.py:270-271`). Agent-given labels were considered: two parameters with a six-value enum cost an estimated 80 tokens on every offered turn (description and schema) for a value nothing judges. The render shows "N src" beside the label, so the agent still sees that it cited a source.
- **R4. `list` needs read; `hold` and `settle` need write.** `list` changes nothing. The precedent is `standing_interest`, whose `list` skips the write check (`standing_interest_tool.py:158-159`); this tool asks read, write or full for `list`, so `observe` and `none` are refused. The executor's offer stays at WRITE (S2b1 P-D2), so an agent with read alone is not offered the tool; `list` at read is reachable through `ToolRegistry.check_and_invoke` (which stamps the held permission, `registry.py:500`) and `ToolContext.invoke`.
- **R5. A parameter of another action is refused, not ignored** (AD-1179's reason, `protocol.py:199-203`): `hold` with `sources` would otherwise store an entry without the sources the agent meant to give.
- **R6. Over-long text is refused, not cut.** S1 cuts a topic at 200 and a value at 300 characters (`open_conflicts.py:93`, `:169`, `:321`). The tool refuses past those bounds instead, so what the agent wrote is what is held. A topic or claim that does not encode as UTF-8 (strict) is refused as well, never rewritten (O27). A source with a line break or other control character is refused (`str.isprintable`), so what an agent holds it can write back as given; the `list` answer does not depend on this check, because S2a's sources are not checked and the answer escapes every text (O19).

## 1. Interface (named first)

| Caller | Call | Returns | Errors |
|---|---|---|---|
| crew agent (LLM) | `belief_conflicts` `{"action": "hold", "topic", "own_claim", "other_claim", "own_sources"?, "other_sources"?}` | one line per outcome (`_HELD`), plus `HOLD_LOG_NOT_WRITTEN` when the row failed; `metadata = {"conflict_id", "outcome"}` | `INVALID_TOPIC`, `INVALID_CLAIM` (each also for a text that does not encode as UTF-8, O27), `INVALID_HOLD_SOURCES`, wrong-action parameters, `NO_AGENT`, `NO_HOLD_WRITE`, `NO_MEMORY`, `STORE_FULL`, `HOLD_FAILED` |
| crew agent (LLM) | `belief_conflicts` `{"action": "list", "conflict_id"?}` | `list_text(held)`, or `list_text([entry])` for the held entry `conflict_id` names; `metadata = {"held": n}` (the entries handed to `list_text`) | wrong-action parameters, `INVALID_ID` (not text, blank, or past 64 characters: the rule `settle` applies), `NO_AGENT`, `NO_READ`, `NO_MEMORY`, `NOT_HELD` (any other id that names no held entry) |
| crew agent (LLM) | `belief_conflicts` `{"action": "settle", ...}` | S2b1's, unchanged | S2b1's, plus wrong-action parameters |
| any | `list_text(entries: Sequence[OpenConflict]) -> str` | the list answer (section 3, "Encoding") | none |
| the tool | `await rule.record_hold(*, agent_id, conflict_id, outcome, own_sources: int, other_sources: int) -> bool` | True when the EventLog returned a row id | catches `Exception`, and takes a returned None alike: one WARNING with the outcome that stands, False (O30); a rule built without an EventLog: False, no log |
| readers of the log | category `SETTLEMENT_CATEGORY` (`"belief_revision"`), event `HOLD_EVENT` (`"held_conflict_hold"`) | data keys `conflict_id`, `outcome`, `own_sources`, `other_sources`; detail `hold <outcome> <own>/<other>` | |
| S3 | nothing new: S3 reads S2a's `HeldReport` (S3 section 1) | | |
| S4 | may call `record_hold` or `list_text`; needs neither | | |

**What S2b2 needs from S1, S2a or S2b1 that they do not give: nothing that requires amending their contracts.** It uses S1's public `HeldConflicts.hold`, `held`, `get`, `conflict_id`, `ConflictClaim`, `HoldOutcome`, `OpenConflict` and the constants `MAX_TOPIC_CHARS`, `MAX_VALUE_CHARS`, `MAX_SOURCE_IDS`, `MAX_SOURCE_ID_CHARS` (`open_conflicts.py:48-59`). It adds `HOLD_EVENT` and `record_hold` to S2b1's `retraction_rule.py` and three actions' dispatch to S2b1's tool module, in this slice's own pull request.

## 2. Problem

After the batch, an agent's working memory holds the conflict of each AD-554 notebook divergence it is part of (S2a), and the agent can settle it (S2b1). The agent cannot hold a conflict it meets itself (the 2026-11-28 scenario: a crew member is told a contradicting figure with a source), which is acceptance line 1's "can hold both"; and it sees at most three held entries, each with source counts and no source text (`open_conflicts.py:49`, `:266-274`), so it cannot copy a held source into a settle call.

## 3. Solution (the decision; its conditions are stated in the two module docstrings only)

- **`hold`.** The tool builds two `ConflictClaim`s (label `unknown`, R3) from `own_claim`, `other_claim` and the optional `own_sources` and `other_sources` as given, and calls `memory.held_conflicts.hold(agent_id, topic, own, other)` on the calling agent's working memory. `settles_by` is left empty (rendered "not named"). The outcome is the store's: added, unchanged, updated, renewed, or full (refused; the store is unchanged). One row per call the store answers (R2). The retraction rule's mode does not gate `hold`. **`topic` and each claim must encode as UTF-8 (strict) once collapsed** (O27): a surrogate code point, alone or as an adjacent pair of code points, is refused through `INVALID_TOPIC` or `INVALID_CLAIM`, because the context it would reach is sent to the model as a UTF-8 request body (`render_context()`, then `httpx`'s `encode_json`, which raises `UnicodeEncodeError`; T24); what is stored is never rewritten. A pair escaped in the call's JSON arguments arrives as one character and is stored. Sources were already refused unless printable, and a surrogate is not printable. What `hold` stores, then: a whitespace-normalized `str` that encodes as UTF-8 for the topic and each claim (NUL, other control characters, zero-width and bidi characters kept; U+2028, U+0085 and the C0 separators are whitespace and collapse), and printable sources (T23, T5).
- **`list`.** `list_text(memory.held_conflicts.held())`, or, with `conflict_id`, `list_text([entry])` for that held entry. `conflict_id` is checked for type, blankness and length before the agent and memory (`INVALID_ID`), the rule `settle` applies to the same parameter; any other value is looked up once with `get()` and answers `NOT_HELD` when it names no held entry, a control character included (O20). A header, then one block of three lines per entry, oldest first: id, topic, both claims, `settles_by`, then each claim's source ids, every text encoded as the next bullet says. **A source id is never cut** (O10): the whole answer, its last line included, is at most `MAX_LIST_CHARS` (6,000), and ids come before sources. Pass 1 admits entries in order with no source shown (`[] +3 not shown`) while they fit, keeping room for the last line at its longest (`+N more held, not shown: ...`, counted over all entries). Pass 2 spends what is left on source ids in entry order, own claim then other, each id whole or not at all, measured as encoded, and each claim's line ends with the count it leaves out (` +2 not shown`). Every id shown can be copied into `settle`; every omission is counted; `list` with the entry's id shows that entry alone with as many of its sources as fit. No row.
- **Encoding of the list answer (O19, one rule for every string a store holds).** Each text is shown as a JSON string: `json.dumps(text, ensure_ascii=False)`, then every character that is not printable escaped as well (`\u2028`, `\x85`, DEL, a lone surrogate, a format character), so every line holds printable characters alone, no text breaks a line, and each text ends at its last quote. A text past its cut length shows its first length - 3 characters quoted and `...` after the last quote. Each claim's source ids are one JSON list (`["a", "b"]`, `[]` for none), with ` +N not shown` after the `]`. An agent cites a source as written: the tool call's arguments are JSON, so the list element, quotes and escapes included, is the string to put in `sources` (the header says so: "Texts are JSON strings; cite a source as written in its list."). Every embedded string:

  | String | Its writers | Shown as | Can a value read as structure? |
  |---|---|---|---|
  | the id in brackets | S1's `hold` alone: `sha256(...)[:12]` (`open_conflicts.py:157`, stored at `:332`, `:340`, `:348`); `settle` keeps the id (`:370`); restore keeps a stored id (`:233`, `:427`), which `to_records` wrote | `[` id `] `, not quoted | No: 12 hex characters; a hand-edited blob is not a supported writer (O25) |
  | topic | the agent (`hold`, whitespace collapsed), S2a, restore (`_text`, collapsed, `:90`) | JSON string, cut at 64 | No: `" vs other "`, `: yours `, a bracket or a newline is quoted or escaped |
  | own and other claim values | the same; `ConflictClaim` collapses whitespace (`:169`) | JSON string, cut at 120 | No |
  | `settles_by` | S2a's constant, restore | JSON string, cut at 64; `not named`, unquoted, when empty | No: the text "not named" shows quoted |
  | each source id | the agent (printable, `hold`), S2a (notebook paths, unchecked), restore (stripped only, `:122`) | element of the claim's JSON list | No: `; `, `, `, `]`, a quote, a newline or a count's text is inside the element's quotes or escaped |
  | the count of ids not shown | `list_text` | ` +N not shown` after the list's `]` | No: outside the list; an id equal to it is quoted inside the list |
  | the cut marker | `list_text` | `...` after a text's last quote | No: a text's own `...` is inside its quotes |
  | the header and the last line (`+N more held, ...`) | constants | not quoted | No: a block's lines start with `[` or two spaces, the last line with `+` |

  The reference reader of the test file (`_parsed`) reads structure only outside quoted texts and recovers every shown id and every text, whole or cut, over 168 lists of adversarial values (T22) and through the real tool (T19). **The round-trip claim's domain (O28):** for the text `hold` stores (topic and claims whitespace-normalized and encoding as UTF-8, sources printable), `json.loads` of a shown text returns the stored text (T23, T22). Every line stays printable for any `str` (a lone surrogate is escaped as six ASCII characters), but an adjacent pair of surrogate code points is escaped one by one and `json.loads` joins the two escapes into one character: such text, written straight into S1 by S2a or a direct store call, is outside the domain and is the renderer follow-up's (section 13).
- **`settle`.** S2b1's body, moved into `_settle` unchanged.
- **Dispatch.** `refuse_undeclared_params`; then `action` must be `hold`, `list` or `settle`; then a parameter of another action is refused (R5); then the action's own checks. Each refusal returns before the working memory changes; input, agent and permission checks return before any working memory is read. `list`'s `NOT_HELD` comes after one registry read and one `get()` (O20).
- **Bounds and counts (rule f).** A hold reads the agent registry once, calls `hold` once and writes one row; it calls no `judge`, no episodic, records or event-chain lookup (T9). A list reads the registry once and writes no row (T9); without `conflict_id` it calls `held()` once, with it `get()` once and `held()` never (T21, O21). Input bounds: topic 200, each claim 300, at most 16 sources per claim of at most 256 characters (S1's constants). The store holds at most 20 entries (`MAX_ENTRIES`, `open_conflicts.py:48`; `AgentWorkingMemory` builds it with the default, `agent_working_memory.py:324`). One entry at every bound carries 2 x 16 x 256 characters of ids, more than 6,000, so the bound is held by omission, not by a block size (O10). Measured (section 18, item 19): one such entry lists in 5,794 characters (all 16 own ids and 4 of 16 other ids whole, ` +12 not shown`); 20 and 80 such entries in 5,841 and 5,842 (11 entries shown, the first with one source id, the others `[] +16 not shown` on each claim line); round 1's case (20 entries) in 5,964 (14 shown, `+6 more held`); 400 mixed lists and 168 adversarial lists at most 6,000 (T10, T18, T22); a genuinely all-escaped answer (T10's `_escaped`: topic, two differing claims, `settles_by` and 16 distinct ids a claim, every character outside the BMP and not printable, so 12 characters once escaped) lists one entry in 4,528 (its first line 4,339, every id counted) and 20 or 80 entries in 4,590 (one shown, `+19` or `+79 more held`), pinned in T10 (O29). Cost: for an entry shown, `_sources_line` renders each claim n + 3 times (n its ids: once in the bare block, n + 1 candidates, once in the final block), at most 19 a claim and 38 an entry; for an entry not shown, once a claim; linear in the entries (O21).
- **Token cost (measured by the oracle, probes a and b; O19 re-run).** The description grows from at most 801 characters (S2b1) to at most 1,093 (273.25 tokens at `len / 4`; 971 to 1,093 over the six mode and Captain combinations); S2b1's pin moves from 260 to 280. O10's `conflict_id` on `list` costs 33 characters of description ("; with conflict_id, only that one", about 8 tokens) and nothing in the schema, which already declares `conflict_id` for settle: still 925 characters of `json.dumps` (pinned at 1,000 in T15). O19 changes neither: the citation rule is in the list's header (121 characters, 62 more than before, about 15 tokens on each list answer only). Both description and schema are sent on each turn the tool is offered, so armed crew turns cost the description's 292 more characters (about 73 tokens) plus the schema's growth over S2b1's (S2b1's schema length was not measured; the whole new schema is about 231 tokens). A list answer costs nothing until an agent asks; one entry with one source is 266 characters with the header, the bound 6,000 (about 1,500 tokens), for the whole answer.
- **Every flag off (rule k).** `open_conflicts_enabled` false: the tool is not registered (`belief_conflicts_tool.py:243-244`), so no caller reaches either action, and no file of any recall path, of the runtime, of the dispatch offer or of config is in this slice's diff (section 4's path list). The flag-off behaviour of every existing caller is the batch's, proven by S2b1's T13 (`test_the_executor_offers_the_tool_once_registered_and_hands_its_answer_on`, its `before` turn) and its runtime test (`test_the_runtime_registers_the_tool_before_phase_8_only_when_armed[off]`), both in the focused command.
- **Persisted data (rule j).** No new stored format. A crew hold is an S1 entry in the AD-573 blob (`agent_working_memory.py:1021-1022`, `:1113-1114`), restored like a divergence entry (T1 restores it). Hold rows are EventLog rows of a new event in an existing category; an older build shows them in `/log` and its rule reads one cited as an event as `settlement_row` (category check, `retraction_rule.py:345`).
- **Wiring (rule d).** No attach point is added: the tool is built and registered where S2b1 registers it (`runtime.py:3798-3818`, after the event log, records store and tool registry; S2b1 section 3, "Registration"), and the rule it already holds carries the event log. The runtime test of S2b1 (armed) proves the object graph; T1 proves the executor reaches `hold` on the registered tool.
- **Privacy (rule n, AD-567f).** The agent is `context["agent_id"]`; no parameter names an agent; `list` reads that agent's working memory alone (`self._agents.get(agent_id)`). The hold row carries the agent id (column), the conflict id (a 12-hex hash), the outcome and two counts: no claim value, topic or source text, because agents granted `event_log_query` read rows (S2b1 R3) and every agent's proactive context lists the category and event of the newest rows (`proactive.py:2337-2349`, cited in S2b1 R3).

**Rejected (one line each):**
- Episode-id visibility in this slice: over the size guide; its recall renderers need their own byte-equal proof (R1, slice 2b3).
- Agent-given labels: an estimated 80 tokens per offered turn for a value nothing judges (R3).
- A hold judged like a settlement: a hold changes no belief; S1 and S2b1 put judgement at settle.
- A new constructor argument (event log) for the tool: it would change the runtime block; the rule already holds the log (R2).
- Silent cutting of an over-long topic or claim: refused instead (R6).
- Cutting a source id to fit (the round 1 design): a cut id cannot be cited (review round 1, finding 1); ids are shown whole or counted (O10).
- Sources before ids (each entry whole, later entries left out): one entry at the bounds fills the list, and an entry left out has no id to settle or to list by; ids first, sources reachable through `list` with `conflict_id` (O10).
- Paging the sources of one entry (an offset parameter): reaches the last ids of an entry whose ids pass about 5,400 characters, which needs more than 21 ids of 256 characters; an estimated 25 more tokens per offered turn for that case; considered, deferred (O11).
- An answer bound above 6,000 for `list` with `conflict_id`: one entry at the bounds needs about 8,700 characters; one bound for both forms keeps the cost to a reader predictable.
- One source id per line (O19, option 2): settles the separator but not a newline in an S2a or restored id, nor `" vs other "` inside a value on line 1, and a count line equal to an id stays ambiguous.
- A bespoke escape for the separator (option 3): a grammar the agent must learn; JSON is the grammar it already writes tool arguments in.
- Refusing list punctuation at `hold` (option 4): S2a's and restored text bypass the tool's checks, and topics and claims would still need it (review round 2's point).
- `ensure_ascii=True`: escapes every non-ASCII character (a degree sign becomes six characters); escaping only what is not printable keeps lines printable and text readable.
- A printability check on `list`'s `conflict_id` alone: it would split one parameter's input rule by action; settle's rule is S2b1's on main (O20).

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions (the tool module is rewritten whole, but git keeps 235 of its 255 base lines: `git diff --numstat` showed +263 -20 for it after O10 (O18), and O19 adds about 15 lines and removes none of the base's, so no file is near 200 deletions; report the numbers). Every commit body ends with `Refs #2075.`. Subjects follow `#2075: <text> (Refs #2075)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for holding and listing held belief conflicts`. Path: `prompts/ad-1427-s2b2-hold-and-list-actions.md`.
2. **Apply** section 6, Sections 1 to 5; run section 7's focused command.
3. **Review** (section 10).
4. **Commits.**
   - **Code.** Text: `A crew member holds a contradicting claim and lists its held belief conflicts through the crew tool`. Paths (5):
     - `src/probos/tools/belief_conflicts_tool.py`
     - `src/probos/cognitive/retraction_rule.py`
     - `tests/test_ad1427_s2b2_hold_and_list_actions.py` (new)
     - `tests/test_ad1427_s2b1_settle_and_retraction_rule.py`
     - `tests/test_ad1195_eventlog_pair_freeze.py`
   - **Trackers.** Text: `Trackers: holding and listing held belief conflicts`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 9), then the PR (section 11).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any ledger status word as a word in any case (open, closed, staged, deferred, retired, superseded, landed, shipped, postponed, withdrawn, abandoned; write "pending"). The flag name `open_conflicts_enabled` may appear (`_` is a word character). New source and test text avoids the three substrings (no "prefix", "suffix", "fixture", "close", "closing", "resolve", "disclose", no `removeprefix`); the test file uses no `pytest.fixture` decorator.

## 5. Application: may and may not

- **May:** apply the blocks of section 6; run the focused command, the preflight, `gen_ad_ledger.py` (then `--check`), `git diff --check`, and the mutation reruns of section 7 if a file differs from the campaign of record.
- **May not:** edit `config/system.yaml`, `ui/`, `runtime.py`, `agentic_dispatch.py`, any `config_models/` file, `open_conflicts.py`, `divergence_conflicts.py`, `agent_working_memory.py`, `cognitive_agent.py`, `proactive.py`, `event_log.py`, `bridge_alerts.py`, or any file not in section 4. Do not read or write `%LOCALAPPDATA%\ProbOS\data`. Do not arm a flag. Do not run the broad gate except as section 9 says.
- **Hard stops (to the Architect):** a SEARCH that does not match exactly once; a focused test red outside the new file; a red preflight check; a mutant marked killed that survives; the description test or T15 over its pin (report the measured length; the pin is the Architect's to move).

## 6. Implementation

### Section 1: the hold row (`src/probos/cognitive/retraction_rule.py`, 4 blocks; this tree's text; O22 changes the REPLACE text of P-RR2 and P-RR4 only, and O30 again: P-RR2's sentence on a row not written, P-RR4's `record_hold` docstring and its returned-None branch)

**P-RR1** (`:39`). SEARCH:

```python
- **An event** counts when an EventLog row has that id and the row is not a settlement row (``settlement_row``).
```

REPLACE:

```python
- **An event** counts when an EventLog row has that id and the row's category is not ``SETTLEMENT_CATEGORY``: a
  settlement row and a hold row (below) read ``settlement_row``.
```

**P-RR2** (`:47-53`). SEARCH:

```python
  source keeps its kind and reason. It carries no claim value and no topic. A row that cannot be written is logged
  at WARNING and the outcome stands.
- **Readers of the row.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
  recalled episode verified when the agent's newest EventLog row other than an ``intended_actions`` row lies within
  120 s of it, whatever that row records: this row and the executor's ``tool_started`` and ``tool_invoked`` rows of
  any tool call alike. This module does not change that reader.
"""
```

REPLACE:

```python
  source keeps its kind and reason. It carries no claim value and no topic. A row that cannot be written is logged
  at WARNING and the outcome stands.
- **The hold row** (AD-1427 S2b2; the same category, event ``HOLD_EVENT``). ``record_hold`` writes it for each
  hold call of the tool that ``HeldConflicts.hold`` answers, whatever the mode: the agent id, the conflict id, the
  outcome ``hold`` returned and the number of source ids of each claim. It carries no claim value, no topic and no
  source text. A row the EventLog does not write (the call raises or returns no row id) is logged at WARNING; the
  store's outcome stands, and the tool's answer says the row was not written.
- **Readers of the rows.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
  recalled episode verified when the agent's newest EventLog row other than an ``intended_actions`` row lies within
  120 s of it, whatever that row records: a settlement or hold row and the executor's ``tool_started`` and
  ``tool_invoked`` rows of any tool call alike. This module does not change that reader.
"""
```

**P-RR3** (`:77-78`). SEARCH:

```python
SETTLEMENT_CATEGORY = "belief_revision"
SETTLEMENT_EVENT = "held_conflict_settle"
```

REPLACE:

```python
SETTLEMENT_CATEGORY = "belief_revision"
SETTLEMENT_EVENT = "held_conflict_settle"
HOLD_EVENT = "held_conflict_hold"  # AD-1427 S2b2: the hold row (module docstring)
```

**P-RR4** (`:371-374`). SEARCH:

```python
        except Exception:
            logger.warning("AD-1427: the settlement row for %s was not written", conflict_id[:64], exc_info=True)
            return False
        return row is not None
```

REPLACE:

```python
        except Exception:
            logger.warning("AD-1427: the settlement row for %s was not written", conflict_id[:64], exc_info=True)
            return False
        return row is not None

    async def record_hold(
        self, *, agent_id: str, conflict_id: str, outcome: str, own_sources: int, other_sources: int,
    ) -> bool:
        """Write the hold row (the module docstring's "The hold row"). True when the EventLog returned a row id; False,
        logged at WARNING once, when the call raised or returned none; False, writing nothing, without an EventLog."""
        if self._event_log is None:
            return False
        data = {"conflict_id": conflict_id, "outcome": outcome, "own_sources": own_sources, "other_sources": other_sources}
        error: Exception | None = None
        try:
            row = await self._event_log.log(
                SETTLEMENT_CATEGORY, HOLD_EVENT, agent_id,
                detail=f"hold {outcome} {own_sources}/{other_sources}", data=data,
            )
        except Exception as exc:
            row, error = None, exc
        if row is None:
            logger.warning(
                "AD-1427: the hold row for %s (outcome %s) was not written; that outcome stands and the tool tells "
                "the caller the row is missing", conflict_id[:64], outcome[:16], exc_info=error,
            )
            return False
        return True
```

### Section 2: the tool (`src/probos/tools/belief_conflicts_tool.py`, whole file replaced; full text)

`_settle` is S2b1's `invoke` body from `requested = raw.get("conflict_id")` to the final `return ToolResult(...)` (`:175-229`), unchanged but for its place (review property 1). Every other line not marked new here is S2b1's. O19 to O21 change lines 14-17 (the `list` bullet), 31 (`import json`), 67 (a comment), 123-126 (`LIST_HEADER`), 193-221 (`_quoted` and `_cut` replace `_clip`; `_sources_line`, `_entry_block`), 229-236 (`list_text`'s docstring) and 252-254 (pass 2 renders each count once) of the 513-line result; O10's file was 498 lines. O27 and O28 change lines 9-13 (the `hold` bullet: text that encodes as UTF-8), 162-177 (`_encodes`, new, 162-168, and `_said`, 171-177) and 202-207 (`_quoted`'s docstring: the round-trip claim's domain) of the 525-line result; nothing else in the file moves but by those 12 lines.

```python
"""AD-1427 S2b1, S2b2 (#2075): ``belief_conflicts``, the crew tool for belief conflicts held in a working memory.

Three actions on the working memory (AD-1427 S1) of the calling agent, which is ``context["agent_id"]``, set by
``ToolRegistry.check_and_invoke`` (``tools/registry.py:495-501``). The parameters name no agent; the tool reads the
working memory of that agent alone, and no event log row.

- ``hold`` (S2b2) hands ``HeldConflicts.hold`` the agent's own claim and the other claim, each with the source ids
  the agent gives, as given: no source is judged. Both claims carry the label ``unknown``: the agent names none.
  ``topic`` and each claim must be text that encodes as UTF-8 (strict: no surrogate code point) of at most
  ``MAX_TOPIC_CHARS`` and ``MAX_VALUE_CHARS`` characters once its whitespace runs are collapsed (refused past that,
  not cut), the two claims must differ casefolded, and each source must be printable. The store decides a repeat and
  its limit (S1's module docstring: "Identity", "Unchanged", "Capacity"); at the limit the tool refuses and the store
  is unchanged. ``RetractionRule.record_hold`` writes one row for each hold call the store answers.
- ``list`` (S2b2) answers ``list_text`` of the held entries, oldest first, or of the one held entry ``conflict_id``
  names (checked for type, blankness and length, as ``settle`` checks it; an id that names no held entry is
  ``NOT_HELD``). Each text and source id is shown as a JSON string, so no value reads as the answer's structure, and
  a source id is shown whole or counted as not shown, never cut. It writes no row.
- ``settle`` (S2b1) settles a held entry in favour of the agent's own claim or the other claim, citing sources.
  Whether adopting the other claim needs a counted source, how each source is judged and what is logged are the
  retraction rule's: the module docstring of ``cognitive/retraction_rule.py`` states the conditions.

A parameter of another action is refused, not ignored. ``hold`` and ``settle`` change that working memory, so a call
whose ``context["permission"]`` (the effective permission the registry stamps, ``registry.py:500``) is not write or
full is refused before any working memory is read, whatever the executor offered; ``list`` needs read, write or full.
The retraction rule's mode governs ``settle`` alone. ``register_belief_conflicts_tool`` registers the tool while
``belief_revision.open_conflicts_enabled`` is true.
"""

from __future__ import annotations

import json
import logging
import time
from typing import TYPE_CHECKING, Any

from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.open_conflicts import (
    MAX_CONFLICT_ID_CHARS,
    MAX_SOURCE_ID_CHARS,
    MAX_SOURCE_IDS,
    MAX_TOPIC_CHARS,
    MAX_VALUE_CHARS,
    ClaimSide,
    ConflictClaim,
    ConflictState,
    HoldOutcome,
    conflict_id as conflict_id_of,
)
from probos.cognitive.retraction_rule import Judgement, RetractionRule, not_judged
from probos.tools.protocol import ToolPermission, ToolResult, ToolType, refuse_undeclared_params
from probos.types import MemorySource

if TYPE_CHECKING:
    from collections.abc import Sequence

    from probos.cognitive.open_conflicts import OpenConflict
    from probos.substrate.registry import AgentRegistry
    from probos.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

TOOL_ID = "belief_conflicts"
DEPARTMENTS = ("engineering", "science", "medical", "security", "operations", "bridge")
RANK_PERMISSIONS = {"ensign": "write", "lieutenant": "write", "commander": "write", "senior_officer": "write"}
MAX_LIST_CHARS = 6_000  # list_text: the whole answer, the line that counts the entries not shown included
_SHOWN_SOURCE_CHARS = 64  # a source as a refusal shows it
_LIST_TOPIC, _LIST_VALUE, _LIST_SETTLES_BY = 64, 120, 64  # list_text cuts each past this length; a source id is never cut
_WRITE_GRANTS = frozenset({ToolPermission.WRITE.value, ToolPermission.FULL.value})
_READ_GRANTS = _WRITE_GRANTS | {ToolPermission.READ.value}
_ACTION_PARAMS: dict[str, tuple[str, ...]] = {
    "hold": ("action", "topic", "own_claim", "other_claim", "own_sources", "other_sources"),
    "list": ("action", "conflict_id"),
    "settle": ("action", "conflict_id", "kept", "sources"),
}
_NO_LABEL = MemorySource.UNKNOWN.value  # a held claim's label: the agent names none

# tools/protocol.py:95-103: "<tool id>_invalid:" marks the caller's input error, "<tool id> refused: " the policy's answer.
UNKNOWN_PARAMETER = (
    f"{TOOL_ID}_invalid: this tool takes action, topic, own_claim, other_claim, own_sources, other_sources, "
    "conflict_id, kept and sources; remove any other parameter."
)
INVALID_ACTION = f"{TOOL_ID}_invalid: action must be hold, list or settle."
INVALID_TOPIC = f"{TOOL_ID}_invalid: topic must be text of 1 to {MAX_TOPIC_CHARS} characters."
INVALID_CLAIM = (
    f"{TOOL_ID}_invalid: own_claim and other_claim must each be text of 1 to {MAX_VALUE_CHARS} characters, "
    "and must differ."
)
INVALID_HOLD_SOURCES = (
    f"{TOOL_ID}_invalid: own_sources and other_sources must each be a list of at most {MAX_SOURCE_IDS} printable "
    f"strings of at most {MAX_SOURCE_ID_CHARS} characters each."
)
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
NO_HOLD_WRITE = f"{TOOL_ID} refused: holding changes your working memory, and this call does not carry write access to this tool."
NO_READ = f"{TOOL_ID} refused: listing reads your working memory, and this call does not carry read access to this tool."
STORE_FULL = (
    f"{TOOL_ID} refused: your working memory holds as many belief conflicts as it can and none of them is settled; "
    "settle one, then hold this again."
)
NO_AGENT = f"{TOOL_ID} could not run: the call named no agent, so no working memory could be read."
NO_MEMORY = f"{TOOL_ID} could not run: no working memory that can hold belief conflicts was found for you."
UNAVAILABLE = (
    f"{TOOL_ID} could not run: judging the sources failed (the error is in the vessel log); the conflict is as it was."
)
HOLD_FAILED = f"{TOOL_ID} could not run: the conflict could not be held (the error is in the vessel log); nothing changed."
LOG_NOT_WRITTEN = "The settlement row was not written to the event log; the entry keeps the sources."
HOLD_LOG_NOT_WRITTEN = "The hold row was not written to the event log; the hold stands."
REFUSAL_NOT_LOGGED = "The refusal was not written to the event log."
NONE_HELD = "No belief conflict is held in your working memory."
LIST_HEADER = (
    "Belief conflicts held in your working memory, oldest first. Texts are JSON strings; cite a source as written in "
    "its list."
)
_HELD = {
    HoldOutcome.ADDED: "Holding [{cid}]: both claims are kept in your working memory as a held belief conflict.",
    HoldOutcome.UNCHANGED: "[{cid}] is already held with these two claims; nothing changed.",
    HoldOutcome.UPDATED: "[{cid}] was already held for this topic and these sources; its two claims are now the ones given.",
    HoldOutcome.RENEWED: "[{cid}] had been settled; it is held again with the claims given.",
}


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


def _printable(sources: tuple[str, ...] | None) -> tuple[str, ...] | None:
    """``sources`` when every one is printable (no line break or other control character); None otherwise."""
    if sources is None or not all(source.isprintable() for source in sources):
        return None
    return sources


def _encodes(text: str) -> bool:
    """Whether ``text`` encodes as UTF-8 (strict), as a request body to a model must: False for a surrogate code point."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _said(value: object, limit: int) -> str | None:
    """``value`` with its whitespace runs collapsed to one space, as S1 stores text; None for a non-str, an empty text,
    one longer than ``limit`` or one that does not encode as UTF-8 (``_encodes``)."""
    if type(value) is not str:
        return None
    text = " ".join(value.split())
    return text if text and len(text) <= limit and _encodes(text) else None


def _caller(context: object) -> str | None:
    agent_id = context.get("agent_id") if type(context) is dict else None
    return agent_id if type(agent_id) is str and agent_id else None


def _working_memory(agent: object) -> AgentWorkingMemory | None:
    memory = getattr(agent, "working_memory", None)
    return memory if isinstance(memory, AgentWorkingMemory) else None


def _other_action_params(action: str, given: list[str]) -> str:
    return f"{TOOL_ID}_invalid: action {action} takes {', '.join(_ACTION_PARAMS[action])}; remove {', '.join(given)}."


def _shown(judgement: Judgement) -> str:
    if not judgement.verdicts:
        return "Sources: none given."
    return "Sources: " + "; ".join(
        f"{verdict.source_id[:_SHOWN_SOURCE_CHARS]} -> {verdict.reason.value}" for verdict in judgement.verdicts
    ) + "."


def _quoted(text: str) -> str:
    """``text`` as a JSON string with every character that is not printable escaped too, so a list line holds printable
    characters alone and each text ends at its last quote. For the text ``hold`` stores (topic and claims
    whitespace-normalized and encoding as UTF-8, sources printable), ``json.loads`` returns ``text``. Text written
    straight into S1 outside that domain (a surrogate code point, from S2a or a direct store call) is the renderer
    follow-up's on #2075."""
    return "".join(
        char if char.isprintable() else json.dumps(char)[1:-1] for char in json.dumps(text, ensure_ascii=False)
    )


def _cut(text: str, limit: int) -> str:
    """``text`` quoted whole, or past ``limit`` characters its first ``limit - 3`` quoted, then ``...`` after the last
    quote (a text's own ``...`` stays inside the quotes)."""
    return _quoted(text) if len(text) <= limit else _quoted(text[: limit - 3]) + "..."


def _sources_line(source_ids: tuple[str, ...], shown: int) -> str:
    """The first ``shown`` source ids, each whole, as a JSON list, then `` +N not shown`` when ``N`` are left out."""
    left = len(source_ids) - shown
    listed = "[" + ", ".join(_quoted(source_id) for source_id in source_ids[:shown]) + "]"
    return listed + (f" +{left} not shown" if left else "")


def _entry_block(entry: OpenConflict, own: int = 0, other: int = 0) -> str:
    settles_by = _cut(entry.settles_by, _LIST_SETTLES_BY) if entry.settles_by else "not named"
    return "\n".join((
        f"[{entry.conflict_id}] {_cut(entry.topic, _LIST_TOPIC)}: yours {_cut(entry.own.value, _LIST_VALUE)} "
        f"vs other {_cut(entry.other.value, _LIST_VALUE)}; settles by: {settles_by}",
        f"  your sources: {_sources_line(entry.own.source_ids, own)}",
        f"  other sources: {_sources_line(entry.other.source_ids, other)}",
    ))


def _more_held(count: int) -> str:
    return f"+{count} more held, not shown: this list stops at {MAX_LIST_CHARS} characters."


def list_text(entries: Sequence[OpenConflict]) -> str:
    """The ``list`` answer, at most ``MAX_LIST_CHARS`` characters in all. ``NONE_HELD`` for no entry; otherwise
    ``LIST_HEADER``, then one block of three lines per entry in the order given: its id in brackets, then topic, both
    claims and ``settles_by`` (``not named`` when empty), each a JSON string cut past its length with ``...`` after its
    last quote; then each claim's source ids as a JSON list, `` +N not shown`` after it for the ones left out. Every
    character that is not printable is escaped, so no text breaks a line or reads as structure. Ids come before
    sources: blocks that show no source are admitted in order while they fit, keeping room for a last line that counts
    the entries not shown. The room left then shows source ids in entry order, each whole or not at all, measured as
    encoded. A source id is never cut, so one shown can be cited as it is written."""
    if not entries:
        return NONE_HELD
    bare = [len(_entry_block(entry)) for entry in entries]
    shown, size = len(entries), len(LIST_HEADER) + sum(1 + length for length in bare)
    if size > MAX_LIST_CHARS:
        room = MAX_LIST_CHARS - 1 - len(_more_held(len(entries)))  # the last line at its longest
        shown, size = 0, len(LIST_HEADER)
        while shown < len(entries) and size + 1 + bare[shown] <= room:
            shown, size = shown + 1, size + 1 + bare[shown]
        size += 1 + len(_more_held(len(entries) - shown))
    spare = MAX_LIST_CHARS - size
    lines = [LIST_HEADER]
    for entry in entries[:shown]:
        counts: list[int] = []
        for source_ids in (entry.own.source_ids, entry.other.source_ids):
            lengths = [len(_sources_line(source_ids, k)) for k in range(len(source_ids) + 1)]
            counts.append(max(k for k, length in enumerate(lengths) if length - lengths[0] <= spare))
            spare -= lengths[counts[-1]] - lengths[0]
        lines.append(_entry_block(entry, *counts))
    if shown < len(entries):
        lines.append(_more_held(len(entries) - shown))
    return "\n".join(lines)


def _source_list() -> dict[str, Any]:
    return {"type": "array", "maxItems": MAX_SOURCE_IDS, "items": {"type": "string", "maxLength": MAX_SOURCE_ID_CHARS}}


class BeliefConflictsTool:
    """AD-1427 S2b1, S2b2: hold, list and settle held belief conflicts (module docstring). Satisfies the AD-423a
    ``Tool`` protocol structurally. ``agents`` is the runtime's agent registry; ``rule`` the retraction rule built from
    config, which judges settlements and writes the settlement and hold rows."""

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
            "Hold, list or settle belief conflicts in your own working memory. action list shows the ones you hold, "
            "each with its id in brackets and its sources (up to three also show under 'Held belief conflicts'); with conflict_id, only that one. "
            "action hold keeps two contradicting claims as a held conflict: topic; own_claim and other_claim; "
            "own_sources and other_sources, written as for settle. Holding judges no source. action settle: "
            "conflict_id: that id. kept: own keeps your claim, other adopts the other "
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
            "required": ["action"],
            "properties": {
                "action": {"type": "string", "enum": ["hold", "list", "settle"]},
                "topic": {"type": "string", "minLength": 1, "maxLength": MAX_TOPIC_CHARS},
                "own_claim": {"type": "string", "minLength": 1, "maxLength": MAX_VALUE_CHARS},
                "other_claim": {"type": "string", "minLength": 1, "maxLength": MAX_VALUE_CHARS},
                "own_sources": _source_list(),
                "other_sources": _source_list(),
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
        return {"type": "string", "description": "hold and settle: one or two lines; list: the held conflicts."}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        """One call. Each refusal returns before the working memory changes; the input checks and the agent and
        permission checks (and, for settle, the off mode) return before any working memory is read."""
        started = time.monotonic()
        if refuse_undeclared_params(self, params) is not None:
            return ToolResult(error=UNKNOWN_PARAMETER, duration_ms=_elapsed(started))
        raw = params if type(params) is dict else {}
        action = raw.get("action")
        if type(action) is not str or action not in _ACTION_PARAMS:
            return ToolResult(error=INVALID_ACTION, duration_ms=_elapsed(started))
        given = sorted(key for key in raw if key not in _ACTION_PARAMS[action])
        if given:
            return ToolResult(error=_other_action_params(action, given), duration_ms=_elapsed(started))
        if action == "hold":
            return await self._hold(raw, context, started)
        if action == "list":
            return await self._list(raw, context, started)
        return await self._settle(raw, context, started)

    async def _hold(self, raw: dict[str, Any], context: Any, started: float) -> ToolResult:
        """S2b2: hold both claims (the module docstring's ``hold``)."""
        topic = _said(raw.get("topic"), MAX_TOPIC_CHARS)
        if topic is None:
            return ToolResult(error=INVALID_TOPIC, duration_ms=_elapsed(started))
        own_value = _said(raw.get("own_claim"), MAX_VALUE_CHARS)
        other_value = _said(raw.get("other_claim"), MAX_VALUE_CHARS)
        if own_value is None or other_value is None or own_value.casefold() == other_value.casefold():
            return ToolResult(error=INVALID_CLAIM, duration_ms=_elapsed(started))
        own_sources = _printable(_sources(raw.get("own_sources", [])))
        other_sources = _printable(_sources(raw.get("other_sources", [])))
        if own_sources is None or other_sources is None:
            return ToolResult(error=INVALID_HOLD_SOURCES, duration_ms=_elapsed(started))
        agent_id = _caller(context)
        if agent_id is None:
            return ToolResult(error=NO_AGENT, duration_ms=_elapsed(started))
        if context.get("permission") not in _WRITE_GRANTS:
            return ToolResult(error=NO_HOLD_WRITE, duration_ms=_elapsed(started))
        memory = _working_memory(self._agents.get(agent_id))
        if memory is None:
            return ToolResult(error=NO_MEMORY, duration_ms=_elapsed(started))
        try:
            own = ConflictClaim(own_value, _NO_LABEL, own_sources)
            other = ConflictClaim(other_value, _NO_LABEL, other_sources)
            result = memory.held_conflicts.hold(agent_id, topic, own, other)
            cid = (
                result.entry.conflict_id if result.entry is not None
                else conflict_id_of(agent_id, topic, own_sources, other_sources)
            )
        except ValueError:
            logger.warning("AD-1427: a hold by %s was not stored", agent_id[:64], exc_info=True)
            return ToolResult(error=HOLD_FAILED, duration_ms=_elapsed(started))
        logged = await self._rule.record_hold(
            agent_id=agent_id, conflict_id=cid, outcome=result.outcome.value,
            own_sources=len(own_sources), other_sources=len(other_sources),
        )
        if result.outcome is HoldOutcome.FULL:
            lines = [STORE_FULL] + ([] if logged else [REFUSAL_NOT_LOGGED])
            return ToolResult(error="\n".join(lines), duration_ms=_elapsed(started))
        lines = [_HELD[result.outcome].format(cid=cid)] + ([] if logged else [HOLD_LOG_NOT_WRITTEN])
        return ToolResult(
            output="\n".join(lines),
            duration_ms=_elapsed(started),
            metadata={"conflict_id": cid, "outcome": result.outcome.value},
        )

    async def _list(self, raw: dict[str, Any], context: Any, started: float) -> ToolResult:
        """S2b2: the held entries of the calling agent, or the held entry ``conflict_id`` names (``list_text``)."""
        requested = raw.get("conflict_id")
        if "conflict_id" in raw and (
            type(requested) is not str or not requested.strip() or len(requested.strip()) > MAX_CONFLICT_ID_CHARS
        ):
            return ToolResult(error=INVALID_ID, duration_ms=_elapsed(started))
        agent_id = _caller(context)
        if agent_id is None:
            return ToolResult(error=NO_AGENT, duration_ms=_elapsed(started))
        if context.get("permission") not in _READ_GRANTS:
            return ToolResult(error=NO_READ, duration_ms=_elapsed(started))
        memory = _working_memory(self._agents.get(agent_id))
        if memory is None:
            return ToolResult(error=NO_MEMORY, duration_ms=_elapsed(started))
        if requested is None:
            held = memory.held_conflicts.held()
        else:
            entry = memory.held_conflicts.get(requested)
            if entry is None or entry.state is not ConflictState.HELD:
                return ToolResult(error=NOT_HELD, duration_ms=_elapsed(started))
            held = [entry]
        return ToolResult(output=list_text(held), duration_ms=_elapsed(started), metadata={"held": len(held)})

    async def _settle(self, raw: dict[str, Any], context: Any, started: float) -> ToolResult:
        """S2b1: one settle call (the module docstring's ``settle``), unchanged in S2b2 but for its place."""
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

The repository has no ruff configuration (no `[tool.ruff]` in `pyproject.toml`, no `ruff.toml`, no ruff in `.pre-commit-config.yaml`, `.github/workflows/` or the gate), so ruff runs its default rules, which do not include import sorting: `conflict_id as conflict_id_of` stays where the block puts it (section 19, O5). Do not split it into a second import of the same module.

### Section 3: S2b1's test file (`tests/test_ad1427_s2b1_settle_and_retraction_rule.py`, 3 blocks; each keeps its line count, so S3's citation of this file's line 180 stays valid)

**P-X1** (`:403`). SEARCH:

```python
    (_settle("abc", action="hold"), INVALID_ACTION),
```

REPLACE:

```python
    (_settle("abc", action="Settle"), INVALID_ACTION),  # AD-1427 S2b2: "hold" is an action now; a case variant is not
```

**P-X2** (`:425`). SEARCH:

```python
        "extra", "empty", "hold", "action-list", "no-id", "id-none", "id-blank", "id-int", "id-65", "no-kept",
```

REPLACE:

```python
        "extra", "empty", "action-case", "action-list", "no-id", "id-none", "id-blank", "id-int", "id-65", "no-kept",
```

**P-X3** (`:777`, `:787`; two lines in one block). SEARCH:

```python
def test_the_description_states_the_mode_and_costs_at_most_260_tokens(mode: str, captain: bool) -> None:
```

REPLACE:

```python
def test_the_description_states_the_mode_and_costs_at_most_280_tokens(mode: str, captain: bool) -> None:
```

and SEARCH:

```python
    assert len(text) / 4 <= 260  # agent_working_memory.CHARS_PER_TOKEN
```

REPLACE:

```python
    assert len(text) / 4 <= 280  # agent_working_memory.CHARS_PER_TOKEN; AD-1427 S2b2 adds hold and list (273.25 measured)
```

### Section 4: the EventLog pair census (`tests/test_ad1195_eventlog_pair_freeze.py`, 1 block; `:95-97`)

**P-E1.** SEARCH:

```python
    # AD-1427 S2b1 (#2075): a belief-conflict settlement or refusal, through SETTLEMENT_CATEGORY and SETTLEMENT_EVENT.
    # Best effort: the settled entry in the agent's working memory keeps its sources.
    ('belief_revision', 'held_conflict_settle'),
```

REPLACE:

```python
    # AD-1427 S2b2 (#2075): a crew member's hold of a belief conflict, through SETTLEMENT_CATEGORY and HOLD_EVENT.
    # Best effort: the held entry in the agent's working memory is authoritative.
    ('belief_revision', 'held_conflict_hold'),
    # AD-1427 S2b1 (#2075): a belief-conflict settlement or refusal, through SETTLEMENT_CATEGORY and SETTLEMENT_EVENT.
    # Best effort: the settled entry in the agent's working memory keeps its sources.
    ('belief_revision', 'held_conflict_settle'),
```

The census resolves `HOLD_EVENT` because it is a module-level name bound once to a string literal (the file's docstring, `:12-13`); the write is `self._event_log.log(...)`, a receiver the census counts (`:40-42`).

### Section 5: the tests (`tests/test_ad1427_s2b2_hold_and_list_actions.py`, new file, full text)

The list's numbers (T10's and T18's premises; hand-derived after O19, then measured by the oracle's probe c with the same result). Header 121. An entry's first line at the bounds: 1 + 12 + 2 + 66 (61 characters quoted, then `...`) + 8 + 122 + 10 + 122 + 14 + 66 = 423. With no source shown its claim lines are `  your sources: [] +16 not shown` (32) and `  other sources: [] +16 not shown` (33), so its block is 490. The last line at its longest (`+80 more held, ...`) is 61, so pass 1 has room for 6,000 - 1 - 61 = 5,938, which takes 11 blocks (121 + 11 x 491 = 5,522; 12 make 6,013) at both 20 and 80 entries, leaving 417 or 416 for ids: one 256-character id costs 258 encoded, so the first entry shows one own id and no more. One entry alone: spare 5,388; own 16 ids cost 4,144, leaving 1,244; other k = 4 costs 1,038, k = 5 costs 1,298: ` +12 not shown`, 5,794 in all. Round 1's case: block 327 + 1 + 31 + 1 + 32 = 392, 14 admitted (121 + 14 x 393 = 5,623), `+6 more held`, and the 316 left show five 69-character ids (56 each over `[] +1 not shown`). T18's `tight` case: topic 15, blocks of 118; 49 make 5,952 and leave no room for the last line (6,013), so 48 are shown and `+3 more held` (this case is what kills M20).

```python
"""AD-1427 S2b2 (#2075): the hold and list actions of the crew tool belief_conflicts.

Acceptance line 1 of #2075 through the agentic executor; the store's outcomes; the inputs, a text that does not encode
as UTF-8 among them; the permission of each action; the operation counts; the whole list answer within its bound at
mixed sizes, at four times the store's size and with every character escaped, every source id shown whole and every
omission counted; the list answer read back by a reference reader, every text and source id recovered whatever
punctuation or control character it holds; the hold row and its failure, each failure logged once; a hold, list and
settle chain across the retraction rule on real stores, citing sources as the list shows them; and an accepted hold
through render_context() and the list answer to the request body the model client sends.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from probos.cognitive.action_accounting import CATEGORY as INTENDED_ACTIONS_CATEGORY
from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.cognitive.open_conflicts import (
    MAX_ENTRIES,
    MAX_SOURCE_ID_CHARS,
    MAX_SOURCE_IDS,
    ConflictClaim,
    ConflictState,
    OpenConflict,
    conflict_id,
)
from probos.cognitive.retraction_rule import HOLD_EVENT, SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, RetractionRule
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.protocols import EventLogQuerySpec
from probos.substrate.event_log import EventLog
from probos.tools.belief_conflicts_tool import (
    HOLD_FAILED,
    HOLD_LOG_NOT_WRITTEN,
    INVALID_ACTION,
    INVALID_CLAIM,
    INVALID_HOLD_SOURCES,
    INVALID_ID,
    INVALID_TOPIC,
    LIST_HEADER,
    MAX_LIST_CHARS,
    NO_AGENT,
    NO_HOLD_WRITE,
    NO_MEMORY,
    NO_READ,
    NONE_HELD,
    NOT_HELD,
    REFUSAL_NOT_LOGGED,
    STORE_FULL,
    TOOL_ID,
    UNKNOWN_PARAMETER,
    BeliefConflictsTool,
    list_text,
    register_belief_conflicts_tool,
)
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import is_caller_input_error
from probos.tools.registry import ToolRegistry
from probos.types import LLMRequest, LLMResponse
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_ad1427_s2b1_settle_and_retraction_rule import BONES, CTX, MANUAL, PEER, _bare, _record, _stores, _turn

READ_CTX = {"agent_id": BONES, "permission": "read"}
HOLD_TAKES = "action, topic, own_claim, other_claim, own_sources, other_sources"


def _hold(topic: Any = "coolant flow", own: Any = "42 litres a minute", other: Any = "38 litres a minute", **sources: Any) -> dict[str, Any]:
    """A hold call; ``own_sources`` and ``other_sources`` pass as given."""
    return {"action": "hold", "topic": topic, "own_claim": own, "other_claim": other, **sources}


def _tool(rule: RetractionRule) -> tuple[BeliefConflictsTool, AgentWorkingMemory, MagicMock]:
    """A tool over one agent (BONES) with an empty working memory that shows held conflicts."""
    memory = AgentWorkingMemory(show_held_conflicts=True)
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(id=BONES, sovereign_id="", working_memory=memory)
    return BeliefConflictsTool(agents=agents, rule=rule), memory, agents


@asynccontextmanager
async def _logged(tmp_path: Path) -> AsyncIterator[tuple[EventLog, RetractionRule]]:
    """A real EventLog and a rule (mode off) that writes to it."""
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        yield log, RetractionRule(
            mode="off", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
    finally:
        await log.stop()


# --- the reference reader of a list answer -------------------------------------------------------------------------

_DECODER = json.JSONDecoder()
_CUT_AT = {"topic": 64, "own": 120, "other": 120, "settles_by": 64}  # list_text's cut lengths


def _more(rest: int) -> str:
    return f"+{rest} more held, not shown: this list stops at {MAX_LIST_CHARS} characters."


def _literal(line: str, at: int, text: str) -> int:
    assert line.startswith(text, at), (line, at, text)
    return at + len(text)


def _text_at(line: str, at: int) -> tuple[tuple[str, bool], int]:
    """The quoted text at ``at`` and whether ``...`` after its last quote marks it cut; the index after both."""
    assert line.startswith('"', at), (line, at)
    text, at = _DECODER.raw_decode(line, at)
    cut = line.startswith("...", at)
    return (text, cut), at + 3 * cut


def _ids_at(line: str, label: str) -> tuple[list[str], int]:
    """A claim's line: the source ids of its JSON list and the number counted as not shown."""
    at = _literal(line, 0, label)
    assert line.startswith("[", at), line
    ids, at = _DECODER.raw_decode(line, at)
    assert type(ids) is list and all(type(source) is str for source in ids)
    tail = line[at:]
    if not tail:
        return ids, 0
    assert tail.startswith(" +") and tail.endswith(" not shown"), line
    left = int(tail[2:-len(" not shown")])
    assert tail == f" +{left} not shown" and left > 0
    return ids, left


def _parsed(text: str) -> tuple[list[dict[str, Any]], int]:
    """A list answer read back: per block the id, the four texts (each with whether it was cut) and each claim's shown
    ids with the count not shown; and the count on the last line. Structure is read only outside the quoted texts, which
    ``json`` reads to their end quote, so no text a store holds can be read as structure."""
    lines = text.split("\n")
    assert lines == text.splitlines() and all(line.isprintable() for line in lines)  # no text breaks or bends a line
    assert lines[0] == LIST_HEADER
    rest = 0
    if lines[-1].startswith("+"):
        rest = int(lines[-1][1:lines[-1].index(" ")])
        last = lines.pop()
        assert last == _more(rest) and rest > 0
    assert len(lines) % 3 == 1
    blocks: list[dict[str, Any]] = []
    for at in range(1, len(lines), 3):
        head = lines[at]
        assert head.startswith("["), head
        end = head.index("] ")
        block: dict[str, Any] = {"id": head[1:end]}
        block["topic"], pos = _text_at(head, end + 2)
        block["own"], pos = _text_at(head, _literal(head, pos, ": yours "))
        block["other"], pos = _text_at(head, _literal(head, pos, " vs other "))
        pos = _literal(head, pos, "; settles by: ")
        if head.startswith('"', pos):
            block["settles_by"], pos = _text_at(head, pos)
        else:
            block["settles_by"], pos = ("", False), _literal(head, pos, "not named")
        assert pos == len(head), head
        block["own_ids"] = _ids_at(lines[at + 1], "  your sources: ")
        block["other_ids"] = _ids_at(lines[at + 2], "  other sources: ")
        blocks.append(block)
    return blocks, rest


def _shown_whole(entries: list[OpenConflict]) -> tuple[list[dict[str, Any]], int]:
    """``list_text(entries)`` read back by ``_parsed`` and checked: the whole answer within ``MAX_LIST_CHARS``; the
    entries shown first, oldest first, and the rest counted on the last line; each text whole, or past its cut length
    its first characters marked cut; on each claim's line every source shown a whole id of that claim, in order, and
    the rest counted."""
    text = list_text(entries)
    blocks, rest = _parsed(text)
    assert len(text) <= MAX_LIST_CHARS and len(blocks) + rest == len(entries)
    for entry, block in zip(entries, blocks):
        assert block["id"] == entry.conflict_id
        texts = {"topic": entry.topic, "own": entry.own.value, "other": entry.other.value, "settles_by": entry.settles_by}
        for name, value in texts.items():
            limit = _CUT_AT[name]
            assert block[name] == ((value[:limit - 3], True) if len(value) > limit else (value, False)), name
        for name, claim in (("own_ids", entry.own), ("other_ids", entry.other)):
            ids, left = block[name]
            assert tuple(ids) == claim.source_ids[:len(ids)] and len(ids) + left == len(claim.source_ids)
    return blocks, rest


# --- acceptance line 1 of #2075, through the agentic executor -----------------------------------------------------


class _HoldLLM:
    """One hold call (a contradicting figure with its source, the 2026-11-28 scenario), then a final answer."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments=_hold(other_sources=[f"record:{MANUAL}"]), id="hold-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="held", tokens_used=1, content_blocks=[TextBlock(text="held")])


async def test_an_agent_holds_a_contradicting_figure_with_its_source_and_is_shown_it_next_cycle(tmp_path: Path) -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _stores(tmp_path) as s:
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)
            assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("off"))
            llm = _HoldLLM()
            outcome = await _turn(llm, runtime, BONES, "medical")
            memory = s.bones.working_memory
            (entry,) = memory.held_conflicts.held()
            shown = memory.render_context()
            restored = AgentWorkingMemory.from_dict(memory.to_dict()).held_conflicts.get(entry.conflict_id)
            rows = await s.log.query(category=SETTLEMENT_CATEGORY)
    finally:
        await permissions.stop()
    cid = entry.conflict_id
    offered = {tool["function"]["name"]: tool["function"]["description"] for tool in llm.requests[0].tools}
    assert offered[TOOL_ID].startswith("Hold, list or settle")
    assert offered[TOOL_ID].endswith("Settling is not available at present.")  # holding is not gated by the mode
    assert f"Holding [{cid}]" in llm.requests[1].prompt
    assert outcome.denied_tools == [] and outcome.stopped_reason == "complete"
    assert (entry.topic, entry.own.value, entry.other.value) == ("coolant flow", "42 litres a minute", "38 litres a minute")
    assert (entry.own.source_ids, entry.other.source_ids) == ((), (f"record:{MANUAL}",))
    assert (entry.own.source_label, entry.other.source_label, entry.divergence_key) == ("unknown", "unknown", None)
    assert "Held belief conflicts" in shown and f"[{cid}] coolant flow" in shown  # what the next cycle's context shows
    assert restored is not None and restored.state is ConflictState.HELD
    assert restored.other.source_ids == (f"record:{MANUAL}",)  # through the AD-573 freeze and restore
    (row,) = rows
    assert (row["event"], row["agent_id"], row["detail"]) == (HOLD_EVENT, BONES, "hold added 0/1")
    assert row["data"] == {"conflict_id": cid, "outcome": "added", "own_sources": 0, "other_sources": 1}


# --- list, and the store's outcomes ---------------------------------------------------------------------------------


async def test_list_shows_each_held_entry_with_its_sources_past_the_three_the_context_shows() -> None:
    tool, memory, _agents = _tool(_bare("off"))
    for n in range(5):
        result = await tool.invoke(_hold(topic=f"coolant loop {n}", other_sources=[f"record:manuals/loop-{n}.md"]), CTX)
        assert result.output.splitlines()[1] == HOLD_LOG_NOT_WRITTEN  # premise: this rule has no event log
    listed = await tool.invoke({"action": "list"}, READ_CTX)
    held = memory.held_conflicts.held()
    lines = listed.output.splitlines()
    assert lines[0] == LIST_HEADER and len(lines) == 1 + 3 * 5 and listed.metadata == {"held": 5}
    assert lines[1:4] == [
        f'[{held[0].conflict_id}] "coolant loop 0": yours "42 litres a minute" vs other "38 litres a minute"; settles by: not named',
        "  your sources: []",
        '  other sources: ["record:manuals/loop-0.md"]',
    ]
    assert [line[1:13] for line in lines[1::3]] == [entry.conflict_id for entry in held]  # every one, oldest first
    assert "+ 2 more held" in memory.render_context()  # S1's render stops at three


async def test_list_with_a_conflict_id_shows_that_held_entry_alone_with_the_sources_the_full_list_leaves_out() -> None:
    tool, memory, _agents = _tool(_bare("shadow"))
    for n in range(MAX_ENTRIES):
        ids = [f"record:manuals/{n:02d}-{k}-".ljust(143, "x") for k in range(3)]
        assert (await tool.invoke(_hold(topic=f"loop {n}", own_sources=ids, other_sources=ids[::-1]), CTX)).error is None
    held = memory.held_conflicts.held()
    first, last = held[0], held[-1]
    full = await tool.invoke({"action": "list"}, READ_CTX)
    alone = await tool.invoke({"action": "list", "conflict_id": last.conflict_id}, READ_CTX)
    await tool.invoke({"action": "settle", "conflict_id": first.conflict_id, "kept": "own", "sources": []}, CTX)
    settled = await tool.invoke({"action": "list", "conflict_id": first.conflict_id}, READ_CTX)
    unknown = await tool.invoke({"action": "list", "conflict_id": "0" * 12}, READ_CTX)
    shown = full.output.splitlines()
    at = [line[1:13] for line in shown].index(last.conflict_id)
    assert shown[at + 1:at + 3] == ["  your sources: [] +3 not shown", "  other sources: [] +3 not shown"]  # premise: crowded out
    lines = alone.output.splitlines()
    assert lines[0] == LIST_HEADER and lines[1] == shown[at] and alone.metadata == {"held": 1}
    assert lines[2:] == [
        f"  your sources: {json.dumps(list(last.own.source_ids))}", f"  other sources: {json.dumps(list(last.other.source_ids))}",
    ]
    assert (settled.error, unknown.error) == (NOT_HELD, NOT_HELD)


async def test_holding_again_reports_what_the_store_did_and_list_shows_no_settled_entry() -> None:
    tool, memory, _agents = _tool(_bare("shadow"))
    first = await tool.invoke(_hold(), CTX)
    (entry,) = memory.held_conflicts.held()
    cid = entry.conflict_id
    again = await tool.invoke(_hold(own=" 42  litres a minute "), CTX)
    changed = await tool.invoke(_hold(other="40 litres a minute"), CTX)
    updated = memory.held_conflicts.get(cid)
    settled = await tool.invoke({"action": "settle", "conflict_id": cid, "kept": "own", "sources": []}, CTX)
    listed_after_settle = await tool.invoke({"action": "list"}, CTX)
    renewed = await tool.invoke(_hold(), CTX)
    calls = (first, again, changed, renewed)
    assert [call.output.splitlines()[0] for call in calls] == [
        f"Holding [{cid}]: both claims are kept in your working memory as a held belief conflict.",
        f"[{cid}] is already held with these two claims; nothing changed.",
        f"[{cid}] was already held for this topic and these sources; its two claims are now the ones given.",
        f"[{cid}] had been settled; it is held again with the claims given.",
    ]
    assert [call.metadata["outcome"] for call in calls] == ["added", "unchanged", "updated", "renewed"]
    assert (updated.other.value, updated.opened_at) == ("40 litres a minute", entry.opened_at)
    assert settled.output.startswith(f"Settled [{cid}] in favour of your claim")
    assert listed_after_settle.output == NONE_HELD
    assert memory.held_conflicts.get(cid).state is ConflictState.HELD and len(memory.held_conflicts) == 1


async def test_a_full_store_refuses_the_hold_changes_nothing_and_logs_the_refusal(tmp_path: Path) -> None:
    async with _logged(tmp_path) as (log, rule):
        tool, memory, _agents = _tool(rule)
        for n in range(MAX_ENTRIES):
            assert (await tool.invoke(_hold(topic=f"loop {n}"), CTX)).metadata["outcome"] == "added"
        before = memory.held_conflicts.to_records()
        refused = await tool.invoke(_hold(topic="one more", other_sources=["record:a.md"]), CTX)
        rows = await log.query(category=SETTLEMENT_CATEGORY)
    assert refused.error == STORE_FULL and is_caller_input_error(TOOL_ID, refused.error)
    assert memory.held_conflicts.to_records() == before
    assert len(rows) == MAX_ENTRIES + 1 and rows[0]["detail"] == "hold full 0/1"
    assert rows[0]["data"]["conflict_id"] == conflict_id(BONES, "one more", (), ("record:a.md",))


# --- inputs (rule e), refused before any working memory is read ----------------------------------------------------

_INPUTS = [
    pytest.param({**_hold(), "colour": 1}, UNKNOWN_PARAMETER, id="undeclared"),
    pytest.param({"action": "Hold"}, INVALID_ACTION, id="action-case"),
    pytest.param({"action": "delete"}, INVALID_ACTION, id="action-unknown"),
    pytest.param({"action": ""}, INVALID_ACTION, id="action-empty"),
    pytest.param({"action": None}, INVALID_ACTION, id="action-none"),
    pytest.param({"action": ["hold"]}, INVALID_ACTION, id="action-list"),
    pytest.param({**_hold(), "sources": ["record:x"]}, f"{TOOL_ID}_invalid: action hold takes {HOLD_TAKES}; remove sources.", id="hold-with-sources"),
    pytest.param({**_hold(), "kept": "own", "conflict_id": "abc"}, f"{TOOL_ID}_invalid: action hold takes {HOLD_TAKES}; remove conflict_id, kept.", id="hold-with-settle-params"),
    pytest.param({"action": "list", "topic": "t"}, f"{TOOL_ID}_invalid: action list takes action, conflict_id; remove topic.", id="list-with-topic"),
    pytest.param({"action": "list", "conflict_id": " "}, INVALID_ID, id="list-id-blank"),
    pytest.param({"action": "list", "conflict_id": None}, INVALID_ID, id="list-id-none"),
    pytest.param({"action": "list", "conflict_id": "c" * 65}, INVALID_ID, id="list-id-65"),
    pytest.param(
        {"action": "settle", "conflict_id": "abc", "kept": "own", "own_claim": "a"},
        f"{TOOL_ID}_invalid: action settle takes action, conflict_id, kept, sources; remove own_claim.", id="settle-with-claim",
    ),
    pytest.param({key: value for key, value in _hold().items() if key != "topic"}, INVALID_TOPIC, id="topic-missing"),
    pytest.param(_hold(topic=None), INVALID_TOPIC, id="topic-none"),
    pytest.param(_hold(topic=7), INVALID_TOPIC, id="topic-int"),
    pytest.param(_hold(topic=" \n\t "), INVALID_TOPIC, id="topic-blank"),
    pytest.param(_hold(topic="t" * 201), INVALID_TOPIC, id="topic-201"),
    pytest.param(_hold(own=None), INVALID_CLAIM, id="own-none"),
    pytest.param(_hold(own="   "), INVALID_CLAIM, id="own-blank"),
    pytest.param(_hold(other=42), INVALID_CLAIM, id="other-int"),
    pytest.param(_hold(other="x" * 301), INVALID_CLAIM, id="other-301"),
    pytest.param(_hold(own="Forty litres", other="forty  LITRES"), INVALID_CLAIM, id="claims-same-case"),
    pytest.param(_hold(own_sources="record:x"), INVALID_HOLD_SOURCES, id="own-sources-str"),
    pytest.param(_hold(other_sources=None), INVALID_HOLD_SOURCES, id="other-sources-none"),
    pytest.param(_hold(other_sources=[1]), INVALID_HOLD_SOURCES, id="source-int"),
    pytest.param(_hold(own_sources=["x" * 257]), INVALID_HOLD_SOURCES, id="source-257"),
    pytest.param(_hold(other_sources=[f"event:{n}" for n in range(17)]), INVALID_HOLD_SOURCES, id="17-sources"),
    pytest.param(_hold(other_sources=["record:a\nb"]), INVALID_HOLD_SOURCES, id="source-newline"),
    # review round 3: a text that does not encode as UTF-8 (strict) is refused; a source that is not printable already was
    pytest.param(_hold(topic="port \U0000d800 coolant"), INVALID_TOPIC, id="topic-lone-surrogate"),
    pytest.param(_hold(own="42 \U0000dfff litres"), INVALID_CLAIM, id="own-lone-surrogate"),
    pytest.param(_hold(other="38 \U0000d83d\U0000de00 litres"), INVALID_CLAIM, id="other-surrogate-pair"),
    pytest.param(_hold(own_sources=["record:\U0000d800.md"]), INVALID_HOLD_SOURCES, id="source-lone-surrogate"),
    pytest.param(_hold(other_sources=["record:a\x00b"]), INVALID_HOLD_SOURCES, id="source-nul"),
    pytest.param(_hold(other_sources=["record:a\U00002028b"]), INVALID_HOLD_SOURCES, id="source-line-separator"),
    pytest.param(_hold(own_sources=["record:a\U0000200bb"]), INVALID_HOLD_SOURCES, id="source-zero-width"),
]


@pytest.mark.parametrize(("params", "error"), _INPUTS)
async def test_a_bad_hold_or_list_input_is_refused_before_any_working_memory_is_read(params: dict[str, Any], error: str) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(params, CTX)
    assert result.error == error and is_caller_input_error(TOOL_ID, error) and agents.get.call_count == 0


_STORED = [  # (what the agent gives, what hold stores): text that encodes as UTF-8, its whitespace runs collapsed
    pytest.param("port \x00 coolant", "port \x00 coolant", id="nul"),
    pytest.param("a\x07\x1b[31m\x7f\x9fb", "a\x07\x1b[31m\x7f\x9fb", id="control-characters"),
    pytest.param("port\U00002028coolant\x85flow\x1fnow", "port coolant flow now", id="line-separators-collapse"),
    pytest.param("a\U0000200bb\U0000202ec\U00002066d", "a\U0000200bb\U0000202ec\U00002066d", id="zero-width-and-bidi"),
    pytest.param(json.loads(json.dumps("a\U0001f600b")), "a\U0001f600b", id="escaped-surrogate-pair"),  # one character
    pytest.param("\U0000202e" + "t" * 198 + "\U0000200b", "\U0000202e" + "t" * 198 + "\U0000200b", id="at-the-topic-limit"),
]


@pytest.mark.parametrize(("given", "stored"), _STORED)
async def test_hold_stores_text_that_encodes_as_utf8_and_list_shows_it_escaped_on_printable_lines(given: str, stored: str) -> None:
    tool, memory, _agents = _tool(_bare("off"))
    result = await tool.invoke(_hold(topic=given, own=f"o {given}", other=f"p {given}"), CTX)
    listed = await tool.invoke({"action": "list"}, READ_CTX)
    (entry,) = memory.held_conflicts.held()
    texts = (entry.topic, entry.own.value, entry.other.value)
    assert result.error is None and texts == (stored, f"o {stored}", f"p {stored}")
    assert all(text.encode("utf-8") for text in texts)  # every text hold stores encodes as UTF-8 (strict)
    assert listed.output == list_text([entry]) and listed.output.encode("utf-8")
    _shown_whole([entry])  # every line printable; each text a JSON string that reads back as stored, whole or cut


@pytest.mark.parametrize(
    ("params", "context", "error"),
    [
        pytest.param(_hold(), READ_CTX, NO_HOLD_WRITE, id="hold-read"),
        pytest.param(_hold(), {"agent_id": BONES}, NO_HOLD_WRITE, id="hold-no-permission"),
        pytest.param(_hold(), None, NO_AGENT, id="hold-no-context"),
        pytest.param(_hold(), {"agent_id": "", "permission": "write"}, NO_AGENT, id="hold-blank-agent"),
        pytest.param({"action": "list"}, {"agent_id": BONES, "permission": "observe"}, NO_READ, id="list-observe"),
        pytest.param({"action": "list"}, {"agent_id": BONES, "permission": "none"}, NO_READ, id="list-none"),
        pytest.param({"action": "list"}, {"agent_id": BONES}, NO_READ, id="list-no-permission"),
        pytest.param({"action": "list"}, {"agent_id": 7, "permission": "read"}, NO_AGENT, id="list-int-agent"),
    ],
)
async def test_hold_needs_write_and_list_needs_read_before_any_working_memory_is_read(
    params: dict[str, Any], context: Any, error: str,
) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(params, context)
    assert result.error == error and agents.get.call_count == 0
    assert is_caller_input_error(TOOL_ID, error) is (error in (NO_HOLD_WRITE, NO_READ))


@pytest.mark.parametrize("permission", ["read", "write", "full"])
async def test_list_answers_at_read_write_and_full(permission: str) -> None:
    tool, _memory, agents = _tool(_bare("off"))
    await tool.invoke(_hold(), CTX)
    listed = await tool.invoke({"action": "list"}, {"agent_id": BONES, "permission": permission})
    assert listed.output.splitlines()[0] == LIST_HEADER and agents.get.call_count == 2


@pytest.mark.parametrize("params", [_hold(), {"action": "list"}], ids=["hold", "list"])
async def test_an_agent_without_a_working_memory_that_holds_conflicts_changes_nothing(params: dict[str, Any]) -> None:
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(working_memory=None)
    result = await BeliefConflictsTool(agents=agents, rule=_bare("off")).invoke(params, CTX)
    assert result.error == NO_MEMORY and agents.get.call_count == 1


# --- bounds and counts (rules f, g) -------------------------------------------------------------------------------


async def test_a_hold_judges_nothing_reads_one_agent_and_writes_one_row_and_a_list_writes_none(tmp_path: Path) -> None:
    async with _logged(tmp_path) as (log, rule):
        tool, _memory, agents = _tool(rule)
        with patch.object(rule, "judge", AsyncMock()) as judge, patch.object(log, "log", wraps=log.log) as writes:
            held = await tool.invoke(_hold(own_sources=["record:a.md"], other_sources=["record:b.md", "record:c.md"]), CTX)
            hold_counts = (judge.await_count, agents.get.call_count, writes.await_count)
            listed = await tool.invoke({"action": "list"}, READ_CTX)
            list_counts = (agents.get.call_count - hold_counts[1], writes.await_count - hold_counts[2])
        rows = await log.query(category=SETTLEMENT_CATEGORY)
    assert held.error is None and listed.error is None
    assert hold_counts == (0, 1, 1) and list_counts == (1, 0)
    assert [row["detail"] for row in rows] == ["hold added 1/2"]


@pytest.mark.parametrize("requested", ["x\x00y", "a\nb", "\x1b[31m", "0" * 12], ids=["nul", "newline", "escape", "unknown"])
async def test_a_conflict_id_that_names_no_held_entry_is_looked_up_once_and_answers_not_held(requested: str) -> None:
    tool, memory, agents = _tool(_bare("off"))
    await tool.invoke(_hold(), CTX)
    store = memory.held_conflicts
    with patch.object(store, "get", wraps=store.get) as get, patch.object(store, "held", wraps=store.held) as held:
        result = await tool.invoke({"action": "list", "conflict_id": requested}, READ_CTX)
    assert result.error == NOT_HELD and is_caller_input_error(TOOL_ID, NOT_HELD)
    assert (agents.get.call_count, get.call_count, held.call_count) == (2, 1, 0)  # one hold, then one list by id


def _worst(n: int) -> OpenConflict:
    """An entry at every S1 bound: topic 200, values 300, settles_by 200, 16 distinct sources of 256 per claim."""
    sources = tuple(f"record:{n:03d}{i:02d}" + "x" * (MAX_SOURCE_ID_CHARS - 12) for i in range(MAX_SOURCE_IDS))
    return OpenConflict(
        conflict_id=f"{n:012x}", topic="t" * 200,
        own=ConflictClaim("o" * 300, "unknown", sources), other=ConflictClaim("p" * 300, "unknown", sources[::-1]),
        settles_by="s" * 200, opened_at=float(n),
    )


def _escaped(n: int) -> OpenConflict:
    """An entry at every S1 bound whose every character the list escapes to 12 (outside the BMP and not printable):
    topic, two differing claims, settles_by and 16 distinct source ids a claim (review round 3)."""
    tag, cancel = "\U000e0001", "\U000e007f"
    sources = tuple(chr(0xE0020 + i) * MAX_SOURCE_ID_CHARS for i in range(MAX_SOURCE_IDS))
    return OpenConflict(
        conflict_id=f"{n:012x}", topic=tag * 200, own=ConflictClaim(tag * 300, "unknown", sources),
        other=ConflictClaim(cancel * 300, "unknown", sources[::-1]), settles_by=tag * 200, opened_at=float(n),
    )


_TOPICS, _VALUES, _COUNTS, _LENGTHS = (1, 23, 64, 65, 200), (1, 117, 120, 121, 300), (0, 1, 3, 16), (13, 60, 143, 256)


def _ids(n: int, side: str, count: int, length: int) -> tuple[str, ...]:
    return tuple(f"record:{side}{n:03d}{k:02d}".ljust(length, "x") for k in range(count))


def _mixed(n: int, turn: int) -> OpenConflict:
    """Entry ``n`` of a list of mixed sizes: topic, values, settles_by and the number and length of the sources cycle
    at different periods, shifted by ``turn``."""
    i = n + turn
    length = _LENGTHS[(i // 3) % 4]
    return OpenConflict(
        conflict_id=f"{n:012x}", topic="t" * _TOPICS[i % 5],
        own=ConflictClaim("o" * _VALUES[(i // 2) % 5], "unknown", _ids(n, "o", _COUNTS[i % 4], length)),
        other=ConflictClaim("p" * _VALUES[(i // 5) % 5], "unknown", _ids(n, "p", _COUNTS[(i + 1) % 4], length)),
        settles_by="s" * _TOPICS[(i + 2) % 5], opened_at=float(n),
    )


def _reviewed(n: int) -> OpenConflict:
    """Review round 1's case: topic 25, values 121 or 122, one 67-character source a claim (6,060 characters before O10)."""
    return OpenConflict(
        conflict_id=f"{n:012x}", topic="t" * 23 + f"{n:02d}",
        own=ConflictClaim("o" * 120 + str(n), "unknown", ("record:" + "a" * 60,)),
        other=ConflictClaim("p" * 120 + str(n), "unknown", ("record:" + "b" * 60,)),
        settles_by="", opened_at=float(n),
    )


_ADVERSE = (
    '"', "\\", '" vs other "', "; settles by: ", "] ", "[000000000000] ", ", ", '": yours "', "...", '"...', "[]",
    '["x"]', "not named", "+1 not shown", " +3 not shown", _more(2), "a\nb", "\r", "\t", "\U00002028", "\x85", "\x00",
    "\x1b[31m", "\x7f", "\U0000200b", "\ud800", "\U000000b0C", "\U0001f680",
)
_SIZES = (1, 61, 64, 65, 117, 120, 121, 200)


def _adverse_ids(n: int, i: int, side: str, count: int) -> tuple[str, ...]:
    """``count`` source ids: the first one text of ``_ADVERSE`` alone (stripped, as S1 stores an id), each other one
    of them after a distinct tag, at the lengths of ``_LENGTHS``."""
    if not count:
        return ()
    first = _ADVERSE[i % len(_ADVERSE)].strip() or "blank"
    tagged = [(f"{side}{n}.{k} " + _ADVERSE[(i + k) % len(_ADVERSE)] * 64)[:_LENGTHS[(i + k) % 4]] for k in range(1, count)]
    return (first, *tagged)


def _adverse(n: int, turn: int) -> OpenConflict:
    """Entry ``n`` whose topic, claims, settles_by and source ids hold the texts of ``_ADVERSE`` at lengths on both
    sides of each cut, shifted by ``turn``."""
    i = n + turn

    def text(k: int) -> str:
        return ("v" + _ADVERSE[(i + k) % len(_ADVERSE)] * 200)[:_SIZES[(i + k) % len(_SIZES)]]

    return OpenConflict(
        conflict_id=f"{n:012x}", topic=text(0),
        own=ConflictClaim(text(1), "unknown", _adverse_ids(n, i, "o", _COUNTS[i % 4])),
        other=ConflictClaim(text(2), "unknown", _adverse_ids(n, i + 1, "p", _COUNTS[(i + 1) % 4])),
        settles_by=text(3) if i % 3 else "", opened_at=float(n),
    )


def test_the_whole_list_answer_stays_within_its_bound_at_every_s1_bound_and_shows_ids_before_sources() -> None:
    (one,), _ = _shown_whole([_worst(0)])
    store, store_rest = _shown_whole([_worst(n) for n in range(MAX_ENTRIES)])
    four, four_rest = _shown_whole([_worst(n) for n in range(4 * MAX_ENTRIES)])
    assert (len(one["own_ids"][0]), len(one["other_ids"][0]), one["other_ids"][1]) == (MAX_SOURCE_IDS, 4, 12)  # 20 of 32
    assert (len(store), store_rest, len(four), four_rest) == (11, 9, 11, 69)
    assert [len(block["own_ids"][0]) + len(block["other_ids"][0]) for block in four] == [1] + [0] * 10  # ids first
    escaped = [_escaped(n) for n in range(4 * MAX_ENTRIES)]  # every character escaped (review round 3)
    for count in (1, MAX_ENTRIES, 4 * MAX_ENTRIES):
        (block,), rest = _shown_whole(escaped[:count])
        assert rest == count - 1 and (block["own_ids"], block["other_ids"]) == (([], MAX_SOURCE_IDS), ([], MAX_SOURCE_IDS))
    sizes = [len(list_text(escaped[:count])) for count in (1, MAX_ENTRIES, 4 * MAX_ENTRIES)]
    assert (sizes, len(list_text(escaped[:1]).splitlines()[1])) == ([4_528, 4_590, 4_590], 4_339)
    assert list_text([]) == NONE_HELD


def test_the_whole_list_answer_stays_within_its_bound_at_mixed_sizes_and_counts_what_it_leaves_out() -> None:
    reviewed, rest = _shown_whole([_reviewed(n) for n in range(MAX_ENTRIES)])
    assert (len(reviewed), rest) == (14, 6)
    tight = [OpenConflict(f"{n:012x}", "t" * 15, ConflictClaim("o"), ConflictClaim("p"), "", float(n)) for n in range(51)]
    assert len(LIST_HEADER) + 49 * (1 + 118) == 5_952  # premise: 49 of these 118-character blocks fit, the last line does not
    assert _shown_whole(tight)[1] == 3
    for count in range(1, 4 * MAX_ENTRIES + 1):
        for turn in range(5):
            _shown_whole([_mixed(n, turn) for n in range(count)])


def test_every_text_and_source_id_reads_back_whole_or_cut_whatever_it_holds() -> None:
    for count in (1, 2, 3, 7, MAX_ENTRIES, 4 * MAX_ENTRIES):
        for turn in range(len(_ADVERSE)):
            _shown_whole([_adverse(n, turn) for n in range(count)])
    ids = ("record:manuals/port; starboard.md", "1 more not shown", '";', "+1 not shown")  # review round 2's cases
    entry = OpenConflict(
        "0" * 12, '"] t', ConflictClaim('a" vs other "b; settles by: c', "unknown", ids), ConflictClaim("...", "unknown", ids[:1]),
        "not named", 0.0,
    )
    (block,), rest = _shown_whole([entry])
    assert (block["own_ids"], block["other_ids"], rest) == ((list(ids), 0), ([ids[0]], 0), 0)
    assert (block["own"], block["settles_by"]) == (('a" vs other "b; settles by: c', False), ("not named", False))


async def test_the_largest_hold_is_accepted_whole() -> None:
    tool, memory, _agents = _tool(_bare("off"))
    sources = [f"record:{i:02d}" + "x" * (MAX_SOURCE_ID_CHARS - 9) for i in range(MAX_SOURCE_IDS)]
    result = await tool.invoke(
        _hold(topic="t" * 200, own="o" * 300, other="p" * 300, own_sources=sources, other_sources=sources[::-1]), CTX,
    )
    (entry,) = memory.held_conflicts.held()
    assert result.metadata["outcome"] == "added"
    assert (len(entry.topic), len(entry.own.value), entry.other.source_ids) == (200, 300, tuple(sources[::-1]))


# --- failure ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("full", [False, True], ids=["added", "full"])
async def test_a_hold_row_that_cannot_be_written_leaves_the_hold_and_says_only_what_holds(tmp_path: Path, full: bool) -> None:
    async with _logged(tmp_path) as (log, rule):
        tool, memory, _agents = _tool(rule)
        if full:
            for n in range(MAX_ENTRIES):
                await tool.invoke(_hold(topic=f"loop {n}"), CTX)
        with patch.object(log, "log", AsyncMock(side_effect=TimeoutError("busy"))):
            result = await tool.invoke(_hold(topic="the last"), CTX)
    if full:
        assert result.error.splitlines() == [STORE_FULL, REFUSAL_NOT_LOGGED] and len(memory.held_conflicts) == MAX_ENTRIES
    else:
        assert result.output.splitlines()[1] == HOLD_LOG_NOT_WRITTEN and len(memory.held_conflicts) == 1


@pytest.mark.parametrize("failure", ["raises", "no-row-id"])
async def test_a_hold_row_the_event_log_does_not_write_is_logged_once_at_warning(
    tmp_path: Path, caplog: Any, failure: str,
) -> None:
    write = AsyncMock(side_effect=TimeoutError("busy")) if failure == "raises" else AsyncMock(return_value=None)
    async with _logged(tmp_path) as (log, rule):
        tool, memory, _agents = _tool(rule)
        caplog.set_level(logging.WARNING, logger="probos.cognitive.retraction_rule")
        with patch.object(log, "log", write):
            result = await tool.invoke(_hold(), CTX)
    warned = [r for r in caplog.records if r.name == "probos.cognitive.retraction_rule" and r.levelno == logging.WARNING]
    assert result.output.splitlines()[1] == HOLD_LOG_NOT_WRITTEN and len(memory.held_conflicts) == 1
    assert len(warned) == 1 and "the hold row for" in warned[0].getMessage() and "(outcome added)" in warned[0].getMessage()
    assert (warned[0].exc_info is not None) is (failure == "raises")  # a traceback only when the write raised


async def test_a_hold_the_store_refuses_as_input_changes_nothing() -> None:
    memory = AgentWorkingMemory()
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(working_memory=memory)
    long_id = "a" * 300  # past S1's agent-id bound (open_conflicts.MAX_AGENT_ID_CHARS, 256)
    result = await BeliefConflictsTool(agents=agents, rule=_bare("off")).invoke(_hold(), {"agent_id": long_id, "permission": "write"})
    assert result.error == HOLD_FAILED and len(memory.held_conflicts) == 0


# --- the chain across the seam: hold, list, settle under the rule, on real stores (rule h) -------------------------


async def test_a_held_figure_is_listed_and_settled_on_a_counted_source_and_its_hold_row_is_no_source(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        divergence = s.hold()  # S2a's entry for the same agent
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=[f"record:{MANUAL}"]))
        cid = held.metadata["conflict_id"]
        listed = await call({"action": "list"})
        (hold_row,) = [row for row in await s.rows() if row["event"] == HOLD_EVENT]
        on_row = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [f"event:{hold_row['id']}"]})
        on_manual = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [f"record:{MANUAL}"]})
        events = [row["event"] for row in await s.rows()]
        mine = s.bones.working_memory.held_conflicts.get(cid)
        theirs = s.bones.working_memory.held_conflicts.get(divergence)
    assert cid != divergence
    assert f'[{divergence}] "warp-core' in listed.output and f'  other sources: ["{PEER}"]' in listed.output  # S2a's path as stored
    assert f'[{cid}] "coolant flow"' in listed.output and f'  other sources: ["record:{MANUAL}"]' in listed.output
    assert on_row.error.splitlines()[1] == f"Sources: event:{hold_row['id']} -> settlement_row."
    assert on_manual.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."
    assert (mine.state, theirs.state) == (ConflictState.SETTLED, ConflictState.HELD)
    assert events == [HOLD_EVENT, SETTLEMENT_EVENT, SETTLEMENT_EVENT]


async def test_a_hold_row_reads_back_through_the_governed_query_and_a_shadow_settlement_on_it_counts_nothing(
    tmp_path: Path,
) -> None:
    async with _stores(tmp_path) as s:
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("shadow"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=[f"record:{MANUAL}"]))
        cid = held.metadata["conflict_id"]
        now = datetime.now(timezone.utc)
        batch = await s.log.query_governed(EventLogQuerySpec(  # what event_log_query hands an agent
            start_time=now - timedelta(hours=1), end_time=now + timedelta(minutes=1), category=SETTLEMENT_CATEGORY,
            event=HOLD_EVENT, correlation_id=None, agent_id=None, limit=10, order="oldest_first", aggregate="none"))
        # AD-541's recall cross-check reads the agent's newest row outside intended_actions (cognitive_agent.py:12527-12541)
        (newest,) = await s.log.query(agent_id=BONES, limit=1, exclude_category=INTENDED_ACTIONS_CATEGORY)
        settled = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [f"event:{newest['id']}"]})
        (settlement,) = [row for row in await s.rows() if row["event"] == SETTLEMENT_EVENT]
    (row,) = batch.rows
    assert (row.event, row.agent_id, row.detail, batch.truncated) == (HOLD_EVENT, BONES, "hold added 0/1", False)
    assert json.loads(json.dumps(row.data)) == {"conflict_id": cid, "outcome": "added", "own_sources": 0, "other_sources": 1}
    assert newest["event"] == HOLD_EVENT  # a hold row is read like any row of the agent (the rule's docstring)
    assert abs(datetime.fromisoformat(newest["timestamp"]).timestamp() - time.time()) < 120
    assert settled.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."  # shadow applies
    assert (settlement["data"]["judgement"], settlement["data"]["counted"]) == ("no_counted_source", 0)
    assert settlement["data"]["sources"] == [[f"event:{newest['id']}", "event", "settlement_row"]]


async def test_long_and_punctuated_source_ids_are_listed_whole_and_settle_the_entry_when_cited_as_the_list_shows_them(
    tmp_path: Path,
) -> None:
    long_path = "manuals/" + "c" * 125 + ".md"  # record:<path> is 143 characters (round 1's case; the bound is 256)
    punctuated = "manuals/port; starboard.md"  # review round 2's case: the old list separator inside one id
    ids = [f"record:{long_path}", "record:" + "d" * (MAX_SOURCE_ID_CHARS - 7), f"record:{punctuated}", "1 more not shown", 'event:"7"]']
    async with _stores(tmp_path) as s:
        _record(tmp_path / "records", long_path, "Scotty", "ship")
        _record(tmp_path / "records", punctuated, "Scotty", "ship")
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=ids))
        cid = held.metadata["conflict_id"]
        listed = await call({"action": "list"})
        (block,), rest = _parsed(listed.output)
        shown, left = block["other_ids"]
        settled = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [shown[0], shown[2]]})
        (row,) = [row for row in await s.rows() if row["event"] == SETTLEMENT_EVENT]
    assert (shown, left, rest) == (ids, 0, 0) and [len(source) for source in shown[:2]] == [143, MAX_SOURCE_ID_CHARS]
    assert settled.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 2."
    assert row["data"]["counted"] == 2  # each id cited as shown is an id held


# --- the whole chain to the model: an accepted hold, render_context() and the list answer, the request body ---------


async def test_a_hold_reaches_the_model_request_through_render_context_and_the_list_and_a_surrogate_never_does() -> None:
    tool, memory, _agents = _tool(_bare("off"))
    refused = [
        await tool.invoke(_hold(topic="port \U0000d800 coolant"), CTX),
        await tool.invoke(_hold(own="42 \U0000dfff litres"), CTX),
        await tool.invoke(_hold(other="38 \U0000d83d\U0000de00 litres"), CTX),
    ]
    topic = "\x00\x07\x7f\x9f\U0000200b\U0000202e" + json.loads(json.dumps("\U0001f600")) + " coolant"
    held = await tool.invoke(
        _hold(topic=topic, own="42\U00002028litres\x85a minute", other="38 \U00002066litres\U00002069 a minute",
              other_sources=[f"record:{MANUAL}"]), CTX,
    )
    listed = await tool.invoke({"action": "list"}, READ_CTX)
    prompts = [memory.render_context(), listed.output]
    bodies: list[bytes] = []

    def model(request: httpx.Request) -> httpx.Response:  # the model's side of the real HTTPX client
        bodies.append(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = OpenAICompatibleClient()
    async with httpx.AsyncClient(transport=httpx.MockTransport(model), base_url="http://llm.test/v1/") as http:
        answers = [
            (await client._call_openai(LLMRequest(prompt=text), "m", http, timeout=1.0)).content for text in prompts
        ]
        with pytest.raises(UnicodeEncodeError):  # premise: what the refusals keep out of every request body
            await client._call_openai(LLMRequest(prompt="port \U0000d800 coolant"), "m", http, timeout=1.0)
    assert [result.error for result in refused] == [INVALID_TOPIC, INVALID_CLAIM, INVALID_CLAIM]
    assert held.error is None and len(memory.held_conflicts) == 1 and f"[{held.metadata['conflict_id']}]" in prompts[0]
    assert answers == ["ok", "ok"] and len(bodies) == 2
    assert [json.loads(body)["messages"][-1]["content"] for body in bodies] == prompts  # each prompt sent as built


# --- the surface an LLM agent reads --------------------------------------------------------------------------------


def test_the_schema_declares_each_action_s_parameters_and_stays_small() -> None:
    tool = BeliefConflictsTool(agents=MagicMock(), rule=_bare("enforce"))
    schema = tool.input_schema
    assert schema["required"] == ["action"] and schema["properties"]["action"]["enum"] == ["hold", "list", "settle"]
    assert set(schema["properties"]) == {
        "action", "topic", "own_claim", "other_claim", "own_sources", "other_sources", "conflict_id", "kept", "sources",
    }
    assert len(json.dumps(schema)) <= 1_000  # sent on each offered turn; 925 measured (the oracle, 2026-12-18)
    assert "Holding judges no source." in tool.description
```

**Counts (executed after O19: the file ran 63 passed in the oracle, 683 lines):** 21 test functions, 63 cases (T1 1, T2 1, T17 1, T3 1, T4 1, T5 29, T6 8, T7 3, T8 2, T9 1, T21 4, T10 1, T18 1, T22 1, T13 1, T11 2, T12 1, T14 1, T16 1, T19 1, T15 1, in file order). T16 is `test_a_hold_row_reads_back_through_the_governed_query_and_a_shadow_settlement_on_it_counts_nothing` (section 19, O2). O10 added T17 `test_list_with_a_conflict_id_shows_that_held_entry_alone_with_the_sources_the_full_list_leaves_out` and T18 `test_the_whole_list_answer_stays_within_its_bound_at_mixed_sizes_and_counts_what_it_leaves_out`. O19 adds the reference reader (`_parsed`, used by `_shown_whole` and T19), T21 `test_a_conflict_id_that_names_no_held_entry_is_looked_up_once_and_answers_not_held` (O20) and T22 `test_every_text_and_source_id_reads_back_whole_or_cut_whatever_it_holds`; renames T19 to `test_long_and_punctuated_source_ids_are_listed_whole_and_settle_the_entry_when_cited_as_the_list_shows_them` (it now also holds `record:manuals/port; starboard.md`, an id equal to a count's text and one holding a quote and a bracket, and cites two parsed ids: `counted` 2); and rewrites the expected lines of T2, T17, T14 and the numbers of T10 and T18. Against the base `src` the file stops at collection (`ImportError: cannot import name 'HOLD_EVENT'`): red before. Against O10's list code (O19's red before, executed): 7 of 63 failed, exactly T2, T17, T10, T18, T22, T14 and T19; T21 passed there too, because it pins behaviour O20 keeps.

**Counts after O31 (executed: 79 passed in the oracle, 788 lines, ASCII only):** 24 test functions, 79 cases (T1 1, T2 1, T17 1, T3 1, T4 1, T5 36, T23 6, T6 8, T7 3, T8 2, T9 1, T21 4, T10 1, T18 1, T22 1, T13 1, T11 2, T25 2, T12 1, T14 1, T16 1, T19 1, T24 1, T15 1, in file order). O31 adds seven T5 cases (`topic-lone-surrogate`, `own-lone-surrogate`, `other-surrogate-pair`: refused by O27; `source-lone-surrogate`, `source-nul`, `source-line-separator`, `source-zero-width`: refused by `_printable` already); T23 `test_hold_stores_text_that_encodes_as_utf8_and_list_shows_it_escaped_on_printable_lines` (review property 1 and 2: NUL, control characters, U+2028 / U+0085 / U+001F collapsing, zero-width and bidi characters, a JSON-escaped surrogate pair arriving as one character, a topic at its 200-character limit: each stored as given once collapsed, encoding as UTF-8, and read back from a list of printable lines); T25 `test_a_hold_row_the_event_log_does_not_write_is_logged_once_at_warning` (`[raises]`, `[no-row-id]`: exactly one WARNING, its traceback only when the write raised; O30); T24 `test_a_hold_reaches_the_model_request_through_render_context_and_the_list_and_a_surrogate_never_does` (review property 3, below); and T10 the genuinely all-escaped case (`_escaped`; 4,528, 4,590, 4,590, first line 4,339; O29). The non-ASCII characters of the block are written as eight-digit escapes (`\U00002028`, `\U0000200b`, `\U000000b0C`, `\U0000d800`, ...), so the file is ASCII and equal byte for byte to the oracle's (O32). **Red before (executed against O19's tool and rule):** 5 failed, 74 passed: T5 `[topic-lone-surrogate]`, `[own-lone-surrogate]`, `[other-surrogate-pair]`, T25 `[no-row-id]` (no warning) and T24 (`UnicodeEncodeError` at `httpx/_content.py:179`, the reviewer's reproduction); T23, T10's new lines and the four new source cases passed there, because they pin behaviour O19 already had.

**T24, the chain to the model (review property 3), with the real classes:** `BeliefConflictsTool` over a real `AgentWorkingMemory(show_held_conflicts=True)` (agent registry a `MagicMock`, as in `_tool`); three holds the tool refuses (a lone surrogate in the topic and in a claim, an adjacent pair in the other claim); one accepted hold whose topic and claims hold NUL, BEL, DEL, U+009F, a zero-width space, a bidi override and isolates, a JSON-escaped pair (one character), U+2028 and U+0085 (collapsed); `memory.render_context()` (S1's renderer, the text the next cycle's prompt carries) and the `list` answer; each sent as `LLMRequest(prompt=...)` through `OpenAICompatibleClient._call_openai` (the OpenAI-compatible request builder, `llm_client.py:2291-2383`) on a real `httpx.AsyncClient` whose transport is `httpx.MockTransport`, so `httpx` builds and encodes the body (`encode_json`, `ensure_ascii=False`, then `.encode("utf-8")`) before the transport answers. It asserts the refusals, that each body was built and decodes to the prompt as built, and, as its premise, that the same client raises `UnicodeEncodeError` for a prompt holding a lone surrogate. It needs no network, no runtime and no config, and runs in the focused command (it is in the new file).

### Section 6: trackers (P-T1, P-T2)

Each SEARCH is the heading and its blank line, and each REPLACE keeps it, so this entry lands above S2b1's (and above S3's if S3 is applied first: the anchors stay unique either way).

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1427 S2b2 (YYYY-MM-DD), #2075 -- a crew member holds a contradicting claim and lists its held belief conflicts through the crew tool `belief_conflicts`, behind the setting that is off.**
- **Change.** The tool `belief_conflicts` (`tools/belief_conflicts_tool.py`) gains the actions `hold` (the agent's claim and the contradicting claim, each with the sources the agent gives, held in its own working memory; no source is judged; a topic or claim that does not encode as UTF-8 is refused) and `list` (its held conflicts with their sources, each text and source id shown as a JSON string, each source id whole or counted as not shown, the whole answer at most 6,000 characters; with `conflict_id`, one held conflict alone). Each hold call the store answers writes one event log row (category `belief_revision`, event `held_conflict_hold`) with the conflict id, the outcome and the number of sources of each claim; `cognitive/retraction_rule.py` gains `record_hold`, and a hold row cited as an event source reads `settlement_row`, as a settlement row does. Conditions: the module docstrings of both modules. Contract `prompts/ad-1427-s2b2-hold-and-list-actions.md`.
- **The Captain sees.** Nothing while `belief_revision.open_conflicts_enabled` is false (the default). Armed, crew members in the six crew departments can hold and list in every retraction rule mode, and `/log belief_revision` in the shell lists hold rows, each with a detail such as "hold added 0/1", beside the settlement rows. Agents are not shown their episode ids, so `episode:` sources are pending slice 2b3.
- Tests `tests/test_ad1427_s2b2_hold_and_list_actions.py` (24 functions, 79 cases, new; one carries an accepted hold through the agent's context to the model request body); pins updated in `tests/test_ad1427_s2b1_settle_and_retraction_rule.py` (an action name that is valid now; the description's bound, 260 to 280 tokens, 273.25 measured) and `tests/test_ad1195_eventlog_pair_freeze.py` (the new event log pair).

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1427 S2b2 -- a crew member holds a contradicting claim and lists its held belief conflicts (YYYY-MM-DD, #2075)
- **Hold.** An agent holds its claim and the contradicting claim, each with the sources it gives, in its own working memory through `belief_conflicts` action `hold`. Nothing is judged at hold time: the retraction rule judges sources when the other claim is adopted (S2b1). Both claims carry the label `unknown`, because the agent names none. S1's identity, repeat and limit rules decide the outcome; at the limit the tool refuses. A topic or claim that does not encode as UTF-8 is refused, never rewritten, because the agent's context is sent to the model as UTF-8. Conditions: the module docstring of `tools/belief_conflicts_tool.py`.
- **List.** The held conflicts with their sources, so an agent can cite them when it settles. Every text and source id is shown as a JSON string, with any character that is not printable escaped, so a source id holding the list's punctuation reads as one id and is cited as written: the tool call's arguments are JSON too. A source id is shown whole or counted as not shown, never cut. The whole answer is bounded at 6,000 characters: ids come first, then as many source ids as fit, each claim's line counting the ones left out, and a last line counting the conflicts left out. `list` with a `conflict_id` shows that conflict alone, with as many of its sources as fit. Read access is enough for list; hold and settle need write.
- **The hold row.** One event log row per hold call the store answers, in the settlement rows' category, so a hold row cited as an event source does not count. It carries counts and no claim value, topic or source text.
- **Episode ids: slice 2b3.** Agents are not shown episode ids (S2b1 section 19, item f), so `episode:` sources stay out of their reach in this slice; acceptance line 1 needs none, because a hold judges no source. Slice 2b3 shows the id of the agent's own recalled episodes behind a switch, with its token cost measured.
- **Rejected.** Agent-given source labels (an estimated 80 tokens on every offered turn for a label the rule never reads); a hold judged like a settlement; cutting an over-long topic or claim without saying so (refused instead); cutting a source id in the list (a cut id cannot be cited); a separator of its own for the list's ids (JSON is the grammar an agent already writes tool arguments in); episode ids in recall in this slice (over the size guide; the recall renderers need their own byte-equal proof).

```

## 7. Checks and mutation table

**Rule (l): every value this slice adds or whose meaning changes, grepped in `tests/` and `src/` (2026-12-18, this tree):**

| Literal or value | Hits | Disposition |
|---|---|---|
| `"hold"` as an action of this tool | `test_ad1427_s2b1...:403` (`_settle("abc", action="hold")` expects `INVALID_ACTION`) | P-X1 changes it to a case variant; the old case moves to T5 (`hold-with-settle-params`) |
| `"list"` as an action | `{"action": "list"}` in five other tools' tests (`test_ad1213...`, `test_ad1228...` x2, `test_utility_agents.py`, `test_task_scheduler.py`, `test_note_taker_save.py`) | other tools; unaffected |
| `INVALID_ACTION`, `UNKNOWN_PARAMETER` (texts change) | `test_ad1427_s2b1...:53`, `:67`, `:401-404` (by constant); `test_ad1426_s4...`, `test_ad628i...`, `test_bf1015_s1...` import their own tools' constants | by constant: green; others unaffected |
| the description (grows) | `test_ad1427_s2b1...:777-787` (bound 260), `:704` (`endswith` enforce text) | P-X3 moves the bound to 280; `:704` unchanged and green (the mode text stays last) |
| `input_schema["required"]` (now `["action"]`) | no consumer reads `required` in `src/probos` (A5) | none |
| `held_conflict_hold`, `HOLD_EVENT`, `record_hold` | none (new) | P-E1 adds the pair |
| `belief_revision` category rows | `test_ad1427_s2b1...:177` (`s.rows()` by category), `:747` (`(row,) =` after one settle) | no S2b1 test calls `hold` through the tool, so neither sees a hold row; green |
| tool-id lists and counts (`_GATED_TOOL_IDS`, plan mode, effect tiers, agent-mode censuses) | `test_ad1156_plan_execute_mode.py:84` (`belief_conflicts` withheld) | the tool id and tool count do not change; the plan-mode withholding stays right (hold writes) |
| recall output (`[source \| verified]`) | `cognitive_agent.py:10866-10868` | not touched by this slice (no recall file in section 4) |
| *Oracle, rule (l) again (2026-12-19):* `belief_conflicts\|held_conflict_\|retraction_rule\|BeliefConflictsTool` in `tests/` outside the S2b files | `test_ad1152_agentic_correlation.py:381-383` and `test_ad1270e1_config_facade.py:1602` (config field values and counts), `test_ad1156...:84`, `test_ad1195...:97-100` | no config field changes: 1152 and 1270e1 unaffected; 1156 and 1195 ran green (209 with S1 and S2a) |
| the same literals in `src/` | `config_models/knowledge.py:454-456` (`open_conflicts_enabled`: "a crew member settles a conflict ..."), `:462-463` (`retraction_rule`: "off ... the tool settles nothing"), `retraction_rule.py:3`, `runtime.py:3798-3808`, `agentic_dispatch.py:159`, `:3733-3741` | each sentence stays true (settle is unchanged; hold and list are not gated by the mode); the config text does not name hold or list, left for 2b3, which may touch config for its switch (section 19, O7). The runtime and dispatch read only the tool id |
| a tool's description, schema or parameter names read by a census | `test_ad1179_parameter_vocabulary_guards.py`, `test_ad1205_fault_paths.py` (refuse_undeclared_params users); `test_ad1270b_architecture_fitness.py`, `test_layer_boundaries.py` (the new `probos.types` import in `tools/`) | ran green in the oracle: 310 and 66; after O10 as one run 376 passed (215.6 s); after O19 (a new `json` import in `tools/`, a standard-library module) 376 passed (203.4 s) |
| *O10:* `_LIST_SOURCE`, `_listed`, `list_text`, `MAX_LIST_CHARS`, `_entry_block` in `tests/` and `src/` (oracle tree) | the S2b2 tool and its test file only; `_listed` elsewhere is other modules' own helpers (`builder.py:1900`, `workspace_result_store.py:497`, three test files) | none outside S2b2 reads the changed names |
| *O10:* `"conflict_id"` as a `list` parameter | `_ACTION_PARAMS`; T5 `[list-with-topic]` (the refusal text names it) | the schema already declares it (settle), so the schema and AD-1179's vocabulary census are unchanged (376 passed) |
| *O19:* `LIST_HEADER` (text changes), `_clip` (removed), `_sources_line`, the list's line format (`"none"`, `"N not shown"`) in `tests/` and `src/` (oracle) | `LIST_HEADER` by constant in the S2b2 test file only; the other `_clip` are other modules' own (`ward_room/lookup.py:565`, `drill_query_tool.py:102`, `trace_analysis.py:175`, `routers/faults.py:200`, `scripts/_gate_timing.py:646`) | none outside S2b2 reads the changed format |
| *O22:* the hold row's warning text (`hold row for`, `was not written`) in `tests/` | no S2b test reads it (the `was not written` hits are other modules' own messages) | none |
| *O27 to O31:* `_said`, `_encodes`, `record_hold`'s returned-None branch, the warning text (`hold row for`) in `tests/` and `src/` (oracle) | `_said` and `_encodes` in the S2b2 tool only; `record_hold` in the tool and the S2b2 tests; the warning text now read by T25 alone | none outside S2b2; A8 is amended (section 16) |
| *O31:* `httpx`, `OpenAICompatibleClient._call_openai`, `LLMRequest` used by a test | already used so by `test_ad1146_multiturn_messages.py:367`, `test_ad543_tool_call_protocol.py:132`; `httpx.MockTransport` by 55 test files | a test-only use of public test patterns; no source change |
| `belief_revision` alone | `test_bf952...`, `test_bf940...` x2, `test_ad1426_s1..s4`, `test_ad1391_s3b_r3...`, `test_ad1378_s0..s2` | the AD-1426 config section and its own rows; none imports the changed modules (Absence A2) or calls hold, so none sees a hold row; not run |

**Rule (i):** `test_ad1195_eventlog_pair_freeze.py` scans `src/probos` for `.log(` writes; this slice adds one write and P-E1 adds its pair. No other census test counts tools, modules or fields this slice changes: no tool, module, config field or store is added.

**Focused command** (after applying, and as the consolidated focused check on the frozen candidate; one process, `-n 0`; executed in the oracle after O27 to O31 as this one command: **347 passed, 1 skipped in 49.5 s** = the new file 79 (T24, the chain to the request body, included), S2b1's file 59 passed and 1 skipped; after O19 it was 331 passed, 1 skipped in 42.7 s with the new file at 63. S2b1's skip is its symbolic-link case ( `:557`, a host limit that predates this slice), the other four 209):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2b2_hold_and_list_actions.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1427_s1_held_conflicts.py tests/test_ad1427_s2a_divergence_conflicts.py -n 0 -q --timeout=120
```

Why these six: the new file; the two files that import the changed modules (`Grep "belief_conflicts|BeliefConflictsTool|retraction_rule import|held_conflict_settle" tests` found three files: S2b1's, `test_ad1195`, `test_ad1156`); S1's and S2a's files, the store and the other writer this slice calls. No runtime, dispatch, config or recall file changes, so S2b1's 40-file runtime fence is not needed.

**Mutation table: the campaign of record** (base tree `28809b7ff`; each mutant applied alone to the oracle tree, its killer's node id run alone, `--timeout=60`, then restored). First campaign 2026-12-19, 24 of 24; O10 re-run 28 of 28. **O19 re-run 2026-12-19 on the revised files: M1 to M30 rerun (M10 and M22 included: P-RR4's block changed and T14's text changed) and M31 to M34 added, 34 of 34 killed** (M25 rerun alone after an incident, O23). **O27 to O31 re-run 2026-12-19, the campaign of record now: M1 to M34 rerun on the revised tool, rule and test file, M35 and M36 added, 36 of 36 killed** (section 18, item 30). Each mutant was applied in memory by the probe-side harness `G:\tmp\arch-probe-2075s2b2\mut\conftest.py` (an import hook that compiles the oracle module with the row's exact-match edits, each required to match once; no oracle file changes, so no restore can fail, O33), with `mut\test_mutant_applied.py` in the same run confirming the mutated module was the one loaded; a control run without a mutant was green. Its identity is the five files of section 4 equal to this contract's blocks; the bridge denies hashing, so the orchestrator records their sha256 from `G:\tmp\arch-oracle-2075s2b2` (section 18, item 1). If the Builder's file differs: `belief_conflicts_tool.py` reruns M1 to M9, M11 to M21, M23 to M35; `retraction_rule.py` reruns M10, M22, M36; the new test file reruns all 36; the other two files rerun none.

| # | File and mutant | Killer |
|---|---|---|
| M1 | tool `_hold`: `_WRITE_GRANTS` -> `_READ_GRANTS` | T6 `[hold-read]` |
| M2 | tool `_list`: `_READ_GRANTS` -> `_WRITE_GRANTS` | T7 `[read]` |
| M3 | tool `_list`: the permission check removed | T6 `[list-observe]` |
| M4 | tool `_printable` returns `sources` unchecked | T5 `[source-newline]` |
| M5 | tool `_hold`: the casefolded-equal check removed | T5 `[claims-same-case]` |
| M6 | tool `_said`: `len(text) <= limit` -> `<` | T13 (`test_the_largest_hold_is_accepted_whole`) |
| M7 | tool `_said`: no collapse (`text = value`) | T5 `[topic-blank]` (passes the input checks and answers `NO_MEMORY` after one registry read, the test's agent being a `MagicMock`; O4) |
| M8 | tool `invoke`: the other-action check removed | T5 `[hold-with-sources]` |
| M9 | tool `_hold`: `record_hold` not called (`logged = False`) | T1, T4 |
| M10 | rule `record_hold`: `HOLD_EVENT` -> `SETTLEMENT_EVENT` | T1 (`row["event"]`), T14 (`events`) |
| M11 | tool `_hold`: FULL returns `output=` instead of `error=` | T4 |
| M12 | tool `_NO_LABEL = "direct"` | T1 |
| M13 | tool `_hold`: own and other sources swapped | T1 |
| M14 | tool `list_text`: pass 1 removed (`if size > MAX_LIST_CHARS:` -> `if False:`, every entry admitted) | T10 |
| M15 | tool `_list`: `held()` -> every entry (`[memory.held_conflicts.get(r["conflict_id"]) for r in memory.held_conflicts.to_records()]`) | T3 (`listed_after_settle`) |
| M16 | tool `_hold`: `await self._rule.judge(agent_id, (agent_id,), other_sources)` before the hold | T9 |
| M17 | tool `_hold`: FULL's `cid = ""` | T4 |
| M18 | tool `_hold`: `HOLD_LOG_NOT_WRITTEN` never appended | T11 `[added]` |
| M19 | tool `_hold`: `except ValueError` removed (`except ZeroDivisionError`) | T12 (raises) |
| M20 | tool `list_text`: no room kept for the last line (`room = MAX_LIST_CHARS`) | T18 (`tight`: `ValueError` from `max()` once `spare` is negative) |
| M21 | tool `invoke`: the `hold` and `list` branches swapped | T1, T2 |
| M22 | rule `_event_reason`: `rows[-1].get("category") == SETTLEMENT_CATEGORY` -> `rows[-1].get("event") == SETTLEMENT_EVENT` | T14 (`on_row`: a hold row would count), T16 (`counted` 1) |
| M23 | tool `list_text`: `reversed(entries)` | T2 |
| M24 | tool `_caller`: accepts `""` | T6 `[hold-blank-agent]` |
| M25 | tool `list_text`: `spare` never reduced (`spare -= 0`) | T10 (one entry shows all 32 ids: 8,900 characters) |
| M26 | tool `_sources_line`: each id shown cut again (`_quoted(source_id[:128])`) | T19 |
| M27 | tool `_sources_line`: the count of ids left out dropped (`return listed`) | T18 |
| M28 | tool `_list`: `conflict_id` ignored (`if requested is None:` -> `if True:`) | T17 |
| M29 | tool `_list`: a settled entry listed by id (`or entry.state is not ConflictState.HELD` removed) | T17 |
| M30 | tool `_list`: the `conflict_id` input check removed (`if False and (`) | T5 `[list-id-blank]` |
| M31 | tool `_quoted`: no escape of the characters that are not printable (`char if True else ...`) | T22 (a line not printable) |
| M32 | tool `_sources_line`: ids joined with `"; "` (not a JSON list) | T19 (the reader cannot read the list) |
| M33 | tool `_cut`: the cut marker inside the quotes (`_quoted(text[: limit - 3] + "...")`) | T22 (a cut text read as whole) |
| M34 | tool `_list`: the id path reads `held()` (`next((held for held in memory.held_conflicts.held() if held.conflict_id == requested), None)`) | T21 `[unknown]` (`held()` called once) |
| M35 | tool `_said`: the UTF-8 check dropped (`and _encodes(text)` removed) | T5 `[topic-lone-surrogate]`; T24 (`UnicodeEncodeError` building the request body) |
| M36 | rule `record_hold`: a returned None logged below WARNING (`(logger.warning if error else logger.debug)(`) | T25 `[no-row-id]` (no WARNING) |

## 8. Phases (the orchestrator; checkpoint after each)

1. After the batch S1 + S2a + S2b1 merges, merge main into the branch (the base tree is `28809b7ff`).
2. Builder: section 6, Sections 1 to 5; the focused command; report counts and the measured description and schema lengths (T15, P-X3).
3. Section 6, Section 6 (trackers, the date substituted); the orchestrator runs `scripts/gen_ad_ledger.py`, then `--check`; the preflight; `git diff --check`.
4. Diff Reviewer (section 10); repair; commit (section 4).
5. Broad gate once, with S3 if batched (section 9); push; one PR (section 11).

## 9. Gate (main session only)

1. Merge main first; a base that moves after the gate invalidates it.
2. Run the focused command on the frozen candidate (with S3's focused command if batched, as one consolidated check).
3. `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label 2075-s2b2 --receipt logs/gates/2075-s2b2.receipt.json` (with S3: `--label 2075-s2b2-s3`). The preflight's nine checks: this slice changes the AD ledger (trackers, regenerated) and the compile set; it adds no config field (config reference, profiles and facade unchanged), no store (store registry unchanged), no seam (seam contracts unchanged); import origin and architecture fitness see one new import of `probos.types` and one of the standard-library `json` in a `tools/` module that already imports `probos.cognitive` (expected green; the preflight itself is the orchestrator's, section 18; the oracle ran the architecture-fitness and layer-boundary tests: green in the 376).

## 10. Review (`git diff --cached`)

Brief the reviewer with these properties (the consumer that must accept the change is the agentic executor and the LLM agent that reads the tool's description and answers):

1. `_settle` is S2b1's `invoke` body (`:175-229` of the base) unchanged; the diff of those lines shows only the new `def` line, its docstring and the moved indentation level (none: both are method bodies at the same depth).
2. Every refusal of `hold` and `list` returns before `self._agents.get` is called, except `NO_MEMORY` (one call), `list`'s `NOT_HELD` (one registry call and one `get()`) and `STORE_FULL`/`HOLD_FAILED` (after the store is asked).
3. The hold row carries no text the agent wrote: the conflict id is S1's hash; the detail is the outcome and two counts. Its failure is logged at WARNING with the outcome that stands.
4. A hold cannot make a source count: the hold row is in the settlement category (`retraction_rule.py:345`), and `hold` stores sources unjudged.
5. No file of the runtime, the dispatch offer, config, recall or the S1/S2a modules is in the diff.
6. Every public sentence added (both docstrings, the description, the messages, P-T1, P-T2, section 11) is no stronger than a cited line; the public-text scan finds no fix, clos or resolv substring and the tracker and PR text no ledger status word.
7. S2b1's test edits keep their line counts.
8. `list_text` (O10): every source id it shows is a whole id of that claim, in order; every id and entry it leaves out is counted in the answer; the whole answer, its last line included, is at most `MAX_LIST_CHARS` for every input within S1's bounds (pass 1 keeps the last line's room at its longest; pass 2 spends only `spare`, measured on the encoded text, which starts at or above 0 and never goes below it). `list`'s `conflict_id` input rule is the one `settle` applies to the same parameter: type, blankness, length (O20); not printability: any other value is looked up once and answers `NOT_HELD` when it names no held entry.
9. The list's encoding (O19): every text a store holds (topic, both claim values, `settles_by`, each source id) is a JSON string in which every character that is not printable is escaped, so every line is printable and no value can be read as structure; the cut marker and the count of ids not shown sit outside the quotes; the bracketed conflict id is S1's 12-hex hash. A reader that parses structure only outside quotes recovers every shown id and text (`_parsed`, T19, T22).
10. **What a stored string can contain (O27; round 4's property 1, pinned).** For each text `hold` stores, the stored value is a whitespace-normalized `str` that encodes as UTF-8 (topic, both claims) or a printable `str` (each source). The probes are tests: a lone surrogate and an adjacent pair of surrogate code points are refused (T5 three cases, T24); a JSON-escaped pair arrives as one character and is stored (T23); NUL and other control characters are stored in a topic or claim and refused in a source (T23, T5); U+2028 collapses in a topic or claim and is refused in a source; zero-width and bidi characters are stored in a topic or claim and refused in a source; text at the length limit is accepted whole (T23, T13). Stored text is never rewritten beyond S1's own whitespace collapse.
11. **What the answer emits (property 2, pinned).** Every text in the `list` answer is a JSON string of printable characters that `json.loads` returns as the stored text for that domain (T23, T22, through `_parsed`); the 6,000-character cap holds with every character escaped (T10's `_escaped`: 4,528, 4,590 and 4,590 for 1, 20 and 80 entries).
12. **The whole chain to the model (property 3, pinned).** T24 runs an accepted hold through `render_context()` and the `list` answer to the request body that `OpenAICompatibleClient._call_openai` builds on a real `httpx.AsyncClient` (transport `httpx.MockTransport`), without error and decoding to the prompt as built; the refused surrogates never reach it, and the same client raises `UnicodeEncodeError` on a lone surrogate (its premise).
13. **The hold row's failure (O30).** `record_hold` logs exactly one WARNING, with the outcome that stands, when the EventLog raises or returns None, and returns False; a traceback only when it raised (T25).

## 11. PR body

```markdown
#2075 (AD-1427 slice 2b2): a crew member holds a contradicting claim and lists its held belief conflicts through the crew tool `belief_conflicts`. Every setting stays off.

- `hold`: the agent's claim and the contradicting claim, each with the sources it gives, are held in its own working memory; no source is judged; a topic or claim that does not encode as UTF-8 is refused. One event log row per hold (category `belief_revision`, event `held_conflict_hold`, counts only).
- `list`: the agent's held conflicts with their sources, the whole answer bounded at 6,000 characters; each text and source id is shown as a JSON string, so an id holding the list's punctuation reads as one id and is cited as written; a source id is shown whole or counted as not shown, never cut, and `list` with `conflict_id` shows one held conflict alone.
- `settle` is unchanged. A hold row cited as an event source does not count.
- Conditions: the module docstrings of `tools/belief_conflicts_tool.py` and `cognitive/retraction_rule.py`. Contract: `prompts/ad-1427-s2b2-hold-and-list-actions.md`.
- Episode ids for agents are slice 2b3.

Tests: `tests/test_ad1427_s2b2_hold_and_list_actions.py` (24 functions, 79 cases); pins in the S2b1 test file and the EventLog pair census.

Refs #2075

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

## 12. What this does not change

- The settle path, the retraction rule's judgement, its modes and its settlement row; the Captain field.
- Registration, the offer and its permission level, plan mode, effect tiers (the tool id is unchanged).
- Any recall path or renderer; AD-541's cross-check; the AD-1426 `corroboration_query` tool (it shows no episode id, `corroboration_tool.py:14`).
- S1's store, S2a's holder, the alert hold (S3), settlement by record or reader and the crash-safe freeze (S4), the HXI chat route's authentication (pre-existing; S2b1 packet decision 8).
- Config: no field; nothing in `config/system.yaml`; no flag armed.
- S2b1's settle refusal line (`Sources: <id> -> <reason>; ...`, ids cut at 64 and joined with `"; "`): settle's text on main, not the list answer (O25).
- S1's renderer (`open_conflicts.py:262-274`), S2a's holder and S2b1's settle inputs: text other writers put into S1 reaches `render_context()` as stored; hardening that boundary is #2075's follow-up (section 13, O27), not this slice.

## 13. Tracking

- `PROGRESS.md`, `DECISIONS.md` (Section 6); the ledger pair regenerated by `gen_ad_ledger.py`.
- #2075: after the merge the orchestrator records on the slicing comment that S2b2 is cut into S2b2 (hold and list) and 2b3 (episode ids), ticks S2b2, and records acceptance line 1 as met by T1 for a crew member's own hold; and adds to #2075's follow-up list: S2b1's settle refusal line joins ids with `"; "` (O25), and whether `conflict_id` should be checked for printability in both `list` and `settle` together (O20). From review round 3 (O34), also for that list: **harden S1's renderer at the request boundary**: `open_conflicts.py:262-274` prints stored text raw into `render_context()`, so text that does not encode as UTF-8 and reaches S1 by another writer (S2a's divergence holds, a direct store call; `hold` refuses it since O27) would make the request body raise `UnicodeEncodeError`; first establish whether S2a's claim values can carry a lone surrogate (they come from notebook text, `divergence_conflicts.py:55`, `:82-83`), then set the severity; the repair's test runs hold or S2a's hold -> `render_context()` -> request serialization, as T24 does. Two smaller items to establish with it: S2b1's settle stores its cited `sources` unchecked for encoding in the settled entry and the settlement row (`_sources`, no `_printable`); and S2b1's `record` returns False on a returned None with no warning, as `record_hold` did before O30.

## 14. Acceptance criteria

- An agent offered the tool holds a contradicting figure with its source through the agentic executor, and the entry is in its next render and survives the freeze and restore (T1).
- `list` shows every held entry with its sources past S1's three rendered lines, oldest first (T2).
- Every source id `list` shows is whole and reads as one id: a 143-character and a 256-character source, `record:manuals/port; starboard.md`, an id equal to a count's text and one holding a quote and a bracket are listed whole, read back by the reference reader, and the two record ids cited as the list shows them settle the entry with `counted` 2 through the real registry and rule (T19).
- Every text and source id the answer embeds reads back whole or cut, and every line is printable, over 168 lists of values holding quotes, backslashes, brackets, the answer's own separators and count texts, line breaks, control and format characters and a lone surrogate (T22).
- The whole `list` answer, its last line included, is at most 6,000 characters at every S1 bound for 1, 20 and 80 entries, in round 1's case, in the `tight` case where the last line's room decides, and over 400 lists of 1 to 80 entries of mixed sizes; every id and entry left out is counted (T10, T18).
- `list` with `conflict_id` shows that held entry alone with the sources the full list leaves out; an unknown or settled id is `NOT_HELD`; a value that is not text, is blank or is over 64 characters is refused before any working memory is read; any other value, a control character included, is looked up once with `get()` and never with `held()` (T17, T5, T21).
- Repeats, changes, renewals and the full store behave as S1 decides, and the full store is refused unchanged (T3, T4).
- Each bad input, permission and missing memory is refused before any working memory is read (T5 to T8).
- A hold row cannot be cited as a counted source, in enforce or in shadow (T14, T16); it reads back through the governed query with counts only, and AD-541's cross-check reads it like any row of the agent (T16); a hold judges nothing (T9).
- A topic or claim that does not encode as UTF-8 (a lone surrogate, an adjacent pair of surrogate code points) is refused through `INVALID_TOPIC` or `INVALID_CLAIM` before any working memory is read; NUL, control, zero-width and bidi characters, a JSON-escaped pair and text at the limit are stored as given once collapsed and listed escaped on printable lines; a source that is not printable is refused (T5, T23).
- The cap holds for a genuinely all-escaped answer: 4,528 characters for one entry, 4,590 for 20 and 80 (T10).
- An accepted hold reaches the model: `render_context()` and the `list` answer each become an HTTPX request body through the OpenAI-compatible client without error (T24).
- A hold row the EventLog does not write, whether the call raises or returns None, is logged at WARNING exactly once and the tool says the row was not written (T25, T11).
- The 79 new cases pass and every focused file stays green.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-18, `2dab537d8`, tree `28809b7ff`; this worktree, detached and clean but for the read-only S3 contract copy)

```
git rev-parse HEAD HEAD^{tree}
  2dab537d8fa8157289dee8793872bead8a4119a6 / 28809b7ff23e3154cde02165c6921a1a6ea84325
read src/probos/tools/belief_conflicts_tool.py:1-255 (whole)
  37 TOOL_ID; 41 _WRITE_GRANTS; 44 UNKNOWN_PARAMETER; 45 INVALID_ACTION "action must be settle."; 74-87 _sources;
  119-139 description; 142-160 input_schema (required action, conflict_id, kept); 166-229 invoke; 232-255 register
read src/probos/cognitive/open_conflicts.py:1-433 (whole)
  48 MAX_ENTRIES = 20; 49 MAX_RENDERED = 3; 51 MAX_TOPIC_CHARS = 200; 52 MAX_VALUE_CHARS = 300; 55 MAX_AGENT_ID_CHARS = 256;
  56 MAX_SOURCE_IDS = 16; 57 MAX_SOURCE_ID_CHARS = 256; 59 MAX_CONFLICT_ID_CHARS = 64; 109 _label: "" -> "unknown";
  149-157 conflict_id (agent, topic, ids; values not hashed); 161-171 ConflictClaim; 219-224 HoldResult (entry None for FULL);
  302-349 hold (326-327 UNCHANGED, 328-333 UPDATED keeps opened_at, 338-341 RENEWED, 342-346 FULL); 373-388 render
read src/probos/cognitive/retraction_rule.py:1-235, 330-374
  39 "An event ... is not a settlement row"; 46-52 "The row" end and "Readers of the row"; 77-78 SETTLEMENT_*;
  213-230 RetractionRule.__init__ (self._event_log); 345 SETTLEMENT_ROW if rows[-1].get("category") == SETTLEMENT_CATEGORY;
  347-374 record (370 self._event_log.log(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, agent_id, detail=, data=))
grep -n "async def log(" src/probos/substrate/event_log.py
  624-636: log(category, event, agent_id=None, agent_type=None, pool=None, detail=None, *, correlation_id, parent_event_id, data)
grep -n "async def query(" src/probos/substrate/event_log.py      872-879: query(category, agent_id, limit=100, *, exclude_category)
grep -n '"id": ' src/probos/substrate/event_log.py                305, 1215
read src/probos/cognitive/divergence_conflicts.py:1-189
  55 _VALUE; 82-83 _claim(... SHIP_RECORDS ..., (path,)) untagged path; 156-159 hold(..., settles_by=SETTLES_BY, divergence_key=)
grep -n "held_conflicts|show_held_conflicts|open_conflicts" src
  agent_working_memory.py:324 HeldConflicts(); 790-796 render_context section; 1021-1022 to_dict; 1113-1114 from_dict;
  runtime.py:3808 enabled=...open_conflicts_enabled; agentic_dispatch.py:3730; finalize.py:1215, 4794, 6872
read src/probos/tools/registry.py:470-501        495-500 ctx agent_id ... permission = held.value
read src/probos/tools/protocol.py:90-115, grep ToolPermission   36-40 NONE, OBSERVE, READ, WRITE, FULL; 97 _invalid:; 103 refused:
grep -n "def refuse_undeclared_params" -A25 src/probos/tools/protocol.py     196-221 (declared params; unknown keys refused)
read src/probos/tools/standing_interest_tool.py:132-166      158-159 list skips the write check
read src/probos/tools/executor.py:1140-1159                  1148-1154 tool row: agent_id, tool_id, parameter_names
read src/probos/cognitive/cognitive_agent.py:10825-10889     10866-10868 "[{source} | {verified}]" header; no id
read src/probos/cognitive/cognitive_agent.py:12440-12549     12495-12547 own-episode mem dicts: no id key
read src/probos/cognitive/cognitive_agent.py:12770-12822     12794-12815 AD-979d peer mems (secondhand, another agent's)
grep -n "recent_memories" src/probos                         cognitive_agent.py 6454, 6681, 9833, 9857, 10007, 10089, 11214, 11556, 11774, 11993, 12549, 12583; proactive.py:2252
read src/probos/proactive.py:2195-2254                       2229-2250 proactive mem dicts: no id key
grep -n "\.render_context\(" src/probos                      cognitive_agent.py 9671, 11178, 11515, 11710
grep -n "def format_refs|def _derive_ref_id|oracle_refs" src/probos   oracle_service.py:405, 968; sub_tasks/query.py:309-378, 474 only
grep -n "episode|Episode" src/probos/tools/corroboration_tool.py      14: "reads no episode text, episode id, ..."
grep -n "^class Episode|^    id: str" src/probos/types.py           693, 696: uuid4().hex (32 characters)
read tests/test_ad1427_s2b1_settle_and_retraction_rule.py:35-225, 350-500, 649-787
  76 imports _NoToolLLM, _agentic_runtime; 78-79 BONES, CTX; 82 MANUAL; 81 PEER; 126 _bare; 146-193 _stores (rule, rows, hold);
  400-427 _REFUSED (403 action="hold"; 425 ids); 674-678 _turn; 704 endswith; 747 (row,) =; 777, 787 the 260 bound
read tests/test_ad1195_eventlog_pair_freeze.py:1-140        12-13 constant rule; 40-42 receivers; 95-97 S2b1 pair
grep -n "belief_conflicts" tests/test_ad1156_plan_execute_mode.py     84 withheld
grep "test_ad1427_s2b1" outside prompts/                    config-profiles.yaml:769 (a captain test, not renamed); PROGRESS.md:6
Glob tests/test_ad1427*                                     s1_held_conflicts, s2a_divergence_conflicts, s2b1_settle_and_retraction_rule
read D:\ProbOS-worktrees\draft-2075-s3\prompts\ad-1427-s3-alert-hold-for-held-conflicts.md:5, 18-67, headings
  files: bridge_alerts.py, divergence_conflicts.py, proactive.py, S1 contract, a new test file, PROGRESS.md, DECISIONS.md; 673 cites S2b1 test :180
read PROGRESS.md:1-6, DECISIONS.md:1-14                     anchors "# ProbOS Progress" + blank; "## Era V — Civilization (Phases 31-36)" + blank
(oracle, 2026-12-19, for T16)
grep -n "INTENDED_ACTIONS_CATEGORY" src/probos/cognitive/cognitive_agent.py   33: from probos.cognitive.action_accounting import CATEGORY as INTENDED_ACTIONS_CATEGORY
read src/probos/cognitive/cognitive_agent.py:12523-12545    event_log.query(agent_id=ep.agent_ids[0], limit=1, exclude_category=...); abs(evt_time - ep.timestamp) < 120
grep -n "async def query_governed" src/probos/substrate/event_log.py   967; protocols.py:110 class EventLogQuerySpec
read tests/test_ad1427_s2b1_settle_and_retraction_rule.py:531-541   the same EventLogQuerySpec call and row.data reading
grep -n "SETTLEMENT_ROW = |EVENT = \"event\"|no_counted_source" src/probos/cognitive/retraction_rule.py   118, 105, 150
grep "ruff" pyproject.toml .pre-commit-config.yaml .github/workflows/*.yml scripts/run_test_gate.py; Glob ruff.toml   no match
(O10, 2026-12-19, oracle tree)
grep -n "def get(|def held(" src/probos/cognitive/open_conflicts.py   289: get(conflict_id) -> OpenConflict | None; 295: held() -> list[OpenConflict]
grep -n "^    settles_by: str|^    opened_at: float" open_conflicts.py   195, 196 (OpenConflict's positional fields, T18's tight case)
grep -n "def _record(" tests/test_ad1427_s2b1_settle_and_retraction_rule.py   117 (root, path, author, classification, department)
grep -n "cfg.repo_path = str(root)" same file   154 (records root = tmp_path / "records"; T19 writes its record there)
grep -n "_LIST_SOURCE|_listed\(|_entry_block" src tests (oracle)   the S2b2 tool only (the other _listed are builder.py:1900, workspace_result_store.py:497, tests' own helpers)
(O19 to O22, 2026-12-19, oracle tree)
read src/probos/cognitive/open_conflicts.py:86-129, 160-216, 226-250, 395-432
  90 _text collapses whitespace runs; 122 _source_ids strips only (a stored id may hold an inner line break);
  169 ConflictClaim value through _text; 191-196 OpenConflict fields as given (topic, settles_by not normalised);
  233 restore: conflict_id a non-blank str of at most 64; 246 conflict_id=cid.strip(); 427 store._entries[entry.conflict_id]
grep -n "_entries\[[^\]]+\] = |conflict_id=" open_conflicts.py, divergence_conflicts.py, agent_working_memory.py
  open_conflicts.py 246 (restore), 332, 335, 340, 348 (hold, cid from conflict_id :157), 370 (settle, the same id), 427 (restore)
grep -n "def held_conflicts" src/probos/cognitive/agent_working_memory.py   382 (a property over self._held_conflicts, :324)
grep -n "hold row for|the hold stands" src/probos/cognitive/retraction_rule.py (oracle)   53 (P-RR2), 395 (P-RR4)
grep -n "was not written|_clip\(|_sources_line|LIST_HEADER" (oracle, *.py)   LIST_HEADER only in the S2b2 tool and its test file
(O27 to O31, 2026-12-19, oracle tree)
read src/probos/cognitive/llm_client.py:2290-2444   2291 async def _call_openai(self, request, model, client, *, timeout, ...);
  2330-2333 messages from request.system_prompt / request.prompt; 2383 resp = await client.post("chat/completions", json=payload, ...);
  2389 data["choices"][0]["message"]; 2436-2437 usage.get("total_tokens", 0)
grep -n "^class OpenAICompatibleClient|def __init__" llm_client.py   268; 292-304 (every argument defaulted)
grep -n "^class LLMRequest" src/probos/types.py     310; 313 prompt: str; 314 system_prompt: str = ""; 321 tools: ... = None
grep -n "def encode_json" -A3 .venv/Lib/site-packages/httpx/_content.py   176-179 json_dumps(json, ensure_ascii=False, ...).encode("utf-8")
grep -n "_call_openai\(" tests   test_ad1146_multiturn_messages.py:367, test_ad543_tool_call_protocol.py:132 (tests call it directly)
grep -n "^_RENDER_|^MAX_LINE_CHARS" open_conflicts.py   61 _RENDER_TOPIC = 32; 62 _RENDER_VALUE = 32; 50 MAX_LINE_CHARS = 240
read src/probos/cognitive/open_conflicts.py:262-274   _cut and _render_line: stored text printed raw (the follow-up's boundary)
read src/probos/cognitive/retraction_rule.py:354-401 (oracle, before O30)   377-381 record: a returned None -> False, no warning;
  391-401 record_hold: the same before O30
grep -n "caplog.set_level" tests/test_ad1427_s2b1_settle_and_retraction_rule.py   607 (the logger name probos.cognitive.retraction_rule)
grep -n "^logger" src/probos/cognitive/retraction_rule.py   81 logger = logging.getLogger(__name__)
```

## 16. Absence Verified (2026-12-18 at `2dab537d8`)

```
CLAIM A1: no prompt path shows an agent its episode ids (so `episode:` stays uncitable in this slice)
RUN:   Grep "def format_refs|def _derive_ref_id|oracle_refs" src/probos; Grep '"episode_id":|"id": ep\.id|ep\.id' cognitive_agent.py;
       read the two own-episode builders (cognitive_agent.py:12495-12547, proactive.py:2229-2250) and the renderer (:10825-10889)
FOUND: format_refs is called by the oracle_refs query operation only (query.py:309-378, :474); cognitive_agent.py has no ep.id in a
       memory dict (the three hits are "verified" lines 12524, 12540, 12805); neither builder sets an id key; the renderer reads none
HOLDS: yes (agrees with S2b1 section 19, item f)

CLAIM A2: only three test files reference the tool or the rule module, so the focused command covers the tool's consumers in tests
RUN:   Grep "belief_conflicts|BeliefConflictsTool|retraction_rule import|held_conflict_settle" tests (files)
FOUND: test_ad1427_s2b1_settle_and_retraction_rule.py, test_ad1195_eventlog_pair_freeze.py, test_ad1156_plan_execute_mode.py
HOLDS: yes

CLAIM A3: no existing test expects "hold" to be refused as an action except S2b1's line 403
RUN:   Grep 'action="hold"|"action": "hold"|held_conflict_hold|INVALID_ACTION|UNKNOWN_PARAMETER' tests
FOUND: S2b1 :53, :67, :401-404 (403 is the one "hold"); the other UNKNOWN_PARAMETER hits are other tools' own constants
HOLDS: yes

CLAIM A4: the retraction rule never reads a claim's label (so `unknown` labels change no verdict)
RUN:   Grep "source_label|\.own\b|\.other\b" src/probos/cognitive/retraction_rule.py
FOUND: no match
HOLDS: yes

CLAIM A5: nothing in src reads a tool's input_schema "required" (so ["action"] changes no validation)
RUN:   Grep '\["required"\]|get\("required"|jsonschema' src/probos
FOUND: ontology/loader.py:227 (templates), executor.py:843 (a permission kwarg named required), mcp_workbench.py:30 (MCP workbench)
HOLDS: yes: none reads a native tool's schema "required"

CLAIM A6: S3 and S2b2 share no code file
RUN:   read S3's section 4 and section 6 headings (S3 contract :52-58, :68, :124, :158, :238, :268, :612)
FOUND: S3 changes bridge_alerts.py, divergence_conflicts.py, proactive.py, S1's contract, tests/test_ad1427_s3_alert_hold.py, PROGRESS.md, DECISIONS.md
HOLDS: yes: shared are PROGRESS.md, DECISIONS.md and the regenerated ledger pair

CLAIM A7 (O19, 2026-12-19, oracle tree): no code writes a conflict id other than S1's hash, so the bracketed id needs no quoting
RUN:   Grep '_entries\[[^\]]+\] = |conflict_id=' open_conflicts.py, divergence_conflicts.py, agent_working_memory.py
FOUND: open_conflicts.py 332, 340, 348 (hold: cid = conflict_id(...) = sha256[:12], :157); 370 (settle: the entry's own id);
       246 and 427 (restore: the stored id, which to_records wrote from these entries)
HOLDS: yes, for every supported writer; a hand-edited AD-573 blob is not one (O25)

CLAIM A8 (O22, 2026-12-19, oracle tree): no test reads the hold row's warning text, so P-RR4's new text breaks no pin
RUN:   Grep "was not written|hold row for" in *.py (oracle)
FOUND: retraction_rule.py:378 (the settlement row), :395 (the hold row); every test hit is another module's own message
HOLDS: yes (amended by O31: T25 now reads "the hold row for" and "(outcome added)", the text P-RR4 writes)

CLAIM A9 (O27, 2026-12-19, oracle tree): sources were already refused when they hold a surrogate, so O27 needs only topic and claims
RUN:   read belief_conflicts_tool.py _printable (str.isprintable on every source) and T5 [source-lone-surrogate] (executed)
FOUND: a surrogate code point is category Cs, which str.isprintable rejects; T5 [source-lone-surrogate] passed before O27 (red-before run: 74 passed)
HOLDS: yes
```

## 17. Prior Art and Blind Spots (date used: 2026-12-18)

**Internal.** `docs/research/crew-belief-consistency.md` (cited by S2b1 section 2: the 2026-11-28 failure) is the scenario `hold` serves. S2b1's sections 0, 17 and 19 settle the rule; S1's "Capacity" rule decides the full store.

**External (bounded: one search).** Letta (MemGPT) lets an agent edit its own core-memory blocks through tools (`core_memory_append`, `core_memory_replace`, newer `memory_replace`), each block with a character limit ([Letta memory blocks](https://docs.letta.com/guides/agents/memory-blocks), [Letta base tools](https://docs.letta.com/guides/agents/base-tools)); how it behaves at the limit was not confirmed from its docs (one low-authority tutorial says it trims). **Adopted:** the shape (the agent writes its own working memory through a tool, bounded). **Adapted:** at the bound ProbOS refuses and says so (S1's `FULL`; AD-1179's "an error is correctable, a wrong answer that looks right is not", `protocol.py:199-203`) rather than trimming. `docs/research/reference-projects.md`: Letta's row (2026-10-17, interval 180 days) is not overdue; overdue rows on 2026-12-18 (Hermes Agent, AgentSkills.io, MCP Apps) are not relevant to this slice: considered, deferred. No row update. **O19 (no search):** the encoding is the JSON string grammar (RFC 8259, section 7), which the agent already writes for every tool call's arguments; escaping what is not printable beyond JSON's own escapes is Python's `str.isprintable`; no outside analogue needed.

**Blind spots (named; each decided):**
1. **A crew hold can update S2a's entry.** Identity hashes agent, topic and source ids, not values (`open_conflicts.py:149-157`). A hold with S2a's exact topic and the two untagged notebook paths as sources replaces S2a's claim values (`UPDATED`); S2a's next scan sets them back (`UPDATED` again), and S3's hold lifts for that scan. Unlikely (agents write tagged `record:` sources, T14 shows the two entries apart) and harmless; not guarded.
2. **Agents may invent episode ids.** The description still names `episode:<id of one of your episodes>` (S2b1's text, kept) while agents are not shown ids (A1). An invented id reads `not_found` and the settlement row shows it. Slice 2b3 gives real ids.
3. **Hold rows in every agent's proactive context.** The ten newest rows' category and event are listed to every agent (`proactive.py:2337-2349`, S2b1 R3), so frequent holds take some of those ten slots; they carry no agent or data there.
4. **Repeated identical holds write a row each** (`unchanged`). Bounded by the executor's iteration limit per turn; a trial reading the rows should count distinct conflict ids.
5. **AD-541 corroboration.** A hold row corroborates a recalled episode within 120 s like any row (the rule's docstring states it); the executor's tool rows already do, so this adds no new kind. The allow-list stays a follow-up on #2075 (S2b1 section 20).
6. **`list` at read is not offered.** The offer checks WRITE (S2b1 P-D2); an agent restricted to read is not offered the tool, though `list` would answer it. Not changed: the offer is S2b1's and moving it would split one tool's offer by action.
7. **Citing one's own `tool_invoked` row as `event:`.** S2b1's rule counts any row outside the settlement category; an agent with `event_log_query` could cite the executor's row of its own call. Relevance is out of scope by design (S2b1 R5); noted for #2075's follow-up list, not this slice.
8. **An agent copying an escaped id by eye (O19).** An id with a quote or backslash shows escaped (`\"`, `\\`); written into the JSON arguments as shown it is the held id. An agent that unescapes it by hand and then escapes again still writes the same JSON string; one that drops the backslashes cites an id that reads `not_found`. Only ids with those characters are affected (no supported writer makes them in practice: record paths and event ids hold none).
9. **Text that cannot be sent (O27, review round 3).** A Python `str` may hold surrogate code points, which no UTF-8 request body can carry; JSON text between systems must be UTF-8 (RFC 8259, section 8.1) and an escaped unpaired surrogate behaves unpredictably in readers (section 8.2). `hold` now refuses such a topic or claim at the input (the earliest point, and the one where the agent can correct its call); stored text from other writers reaches S1's renderer unchecked, which is the renderer follow-up's (section 13). No search: the rule is the RFC's and `str.encode`'s.

**Facts for slice 2b3 (named, not drafted):** show `episode:<id>` for the agent's own recalled episodes, in the header line next to `[source | verified]` (`cognitive_agent.py:10868`), set by the two own-episode builders (`:12495-12547`, `proactive.py:2229-2250`) and never by the AD-979d peer path (`:12794-12815`). Cost: `episode:` + 32 hex characters (`types.py:696`) = 40 characters, an estimated 10 tokens per recalled episode. Recommendation for its switch: none new if it shows ids while `open_conflicts_enabled` is true and `retraction_rule` is not off (ids serve settle alone); its own field only if the Captain wants it trialled apart. Narrower variant to weigh: ids only for episodes the rule could count (not a message, not secondhand), which also covers Captain-labelled direct messages. It must prove flag-off byte equality through `_format_memory_section` for every caller (`:6457`, `:6684`, `:11227`, `:11568`, `:11777`) and the proactive path, and it builds after S3 (S3 changes `proactive.py`).

## 18. Oracle: executed 2026-12-19 (commands, then results)

Oracle tree `G:\tmp\arch-oracle-2075s2b2` (the orchestrator makes it at `2dab537d8`, or at main after the batch merge with the same tree); probe directory `G:\tmp\arch-probe-2075s2b2`. **One pytest process at a time**; command form: `d:/ProbOS/.venv/Scripts/pytest.exe <targets> -o pythonpath=G:/tmp/arch-oracle-2075s2b2/src -o addopts= -n 0 -q -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-2075s2b2 --timeout=120`, targets by absolute path. Estimated times are for this host when no gate runs.

**Results (executed 2026-12-19; each item in the order above; command form as stated, plus `-c G:/tmp/arch-oracle-2075s2b2/pyproject.toml` for the probe file outside the tree, with the tree's root added to `pythonpath` when a probe imports the test file):**

1. **Applied.** P-RR1 to P-RR4, P-X1 to P-X3 and P-E1 each matched exactly once (applied with an exact-match edit that refuses a SEARCH matching zero or several times); the tool module and the new test file written from their fenced blocks. The tree's final state is S1 + S2a + S2b1 + S2b2, every S2b2 file equal to its block after O1 to O3 (S2b3 anchors on it). sha256: **not taken, the bridge denies hashing** (the orchestrator records it, below).
2. **Collection:** 52 (after O2; 51 before T16 was added).
3. **The new file:** 52 passed (about 20 s; 51 passed before O2). Red before: against the base `src` (this worktree, clean at `2dab537d8`) the file stops at collection, `ImportError: cannot import name 'HOLD_EVENT'`.
4. **S2b1's file with P-X1 to P-X3:** 59 passed, 1 skipped (`:557`, the host cannot create a symbolic link; predates this slice), 50 s.
5. **Census and neighbours:** `test_ad1195`, `test_ad1156`, S1's and S2a's files 209 passed (14 s); beyond the floor (rule l): `test_ad1270b_architecture_fitness.py` + `test_layer_boundaries.py` 66 passed; `test_ad1179_parameter_vocabulary_guards.py` + `test_ad1205_fault_paths.py` 310 passed.
6. **Probes** (`G:\tmp\arch-probe-2075s2b2\test_probe_s2b2.py`, 3 passed): (a) description 938 / 971 (off, Captain false / true), 976 / 1,009 (shadow), 1,027 / 1,060 (enforce): at most 265.0 tokens, under the 280 pin; (b) schema 925 (O1); (c) one worst entry 4,670 with the header, block 4,610 (lines 419, 2,094, 2,095), 80 worst entries 4,732 ending `+79 more held, not shown: this list stops at 6000 characters.`; (d) `query_governed` returns the hold row as event `held_conflict_hold`, detail `hold added 0/1`, data `{"conflict_id", "other_sources": 1, "outcome": "added", "own_sources": 0}`, not truncated; the AD-541 query (`agent_id`, `limit=1`, `exclude_category` intended_actions) returns it as the agent's newest row, 0.016 s old; the list answer of one entry is 200 characters.
7. **Mutation campaign of record:** 24 of 24 killed (section 7). Each killer ran alone in 1.6 to 13 s.
8. **Public-text scan:** no `fix`, `clos` or `resolv` in the two modules, the new test file or S2b1's changed lines; no ledger status word as a word in P-T1, P-T2 or section 11 (the scan's hits are in this contract's own process text: sections 4, 6 Section 4, 10, 17, 18).
9. **Final state:** after the campaign a grep for every mutant's text found none; the last runs of items 3 and 4 were on the restored files.

**O10 re-run (executed 2026-12-19, same command form; the oracle tree started equal to the round 1 blocks):**

10. **Applied** O10 to the oracle tree with exact-match edits: the tool (lines 14-15, 62, 64, 69, 191-243, 279, 343, 392-414 of the 498-line result), the new test file (549 lines), and P-X3's comment in S2b1's test file (one line, `:787`, line count kept). The same edit strings were then applied to this contract's blocks, so each S2b2 file of the oracle tree equals its block. sha256: not taken (bridge).
11. **Red before, green after.** The revised test file against the round 1 tool: 8 failed, 50 passed (the 8 listed in Section 5's counts of that round; the 6,060 case reproduced as `assert (6060 <= 6000)` and the cut ids as `[128, 128] == [143, 256]`). With the revised tool: 58 passed (14.1 s); after the `tight` case (O12): 58 passed (8.7 s).
12. **Probes** (3 passed): (a) description 971 / 1,004 (off, Captain false / true), 1,009 / 1,042 (shadow), 1,060 / 1,093 (enforce): at most 273.25 tokens, under the 280 pin; (b) schema 925, unchanged; (c) one worst entry 5,947 (lines 59, 419, 4,142, 1,324), 20 worst 5,868 and 80 worst 5,869 (12 shown each, last lines `+8 more held, ...` and `+68 more held, ...`), round 1's case 5,977 (15 shown), 400 mixed lists at most 6,000 and at least 230; (d) unchanged: the hold row via `query_governed`, the AD-541 query returns it 0.005 s old, the one-entry list answer 200 characters.
13. **Focused command** (section 7, one process): 326 passed, 1 skipped, 53.7 s.
14. **Rule (l) neighbours:** `test_ad1179_parameter_vocabulary_guards.py`, `test_ad1205_fault_paths.py`, `test_ad1270b_architecture_fitness.py`, `test_layer_boundaries.py` in one run: 376 passed, 215.6 s.
15. **Mutation rows:** 28 of 28 killed (section 7), each killer 1.5 to 13 s; a grep for every mutant's text afterwards found none, and the 58-case run of item 11 was on the restored files. P-X3's comment edit came after items 13 and 14 (a comment; no rerun).

**O19 re-run (executed 2026-12-19, same command form; the oracle tree started at O10's blocks plus O17's line):**

16. **Applied** O19 to O22 with exact-match edits: the tool (lines 14-17, 31, 67, 123-126, 193-221, 229-236, 252-254 of the 513-line result), `retraction_rule.py` (P-RR2's sentence, `:53-54`; P-RR4's warning, four lines), and the new test file written whole (683 lines). This contract's blocks hold the same text, so each S2b2 file of the oracle tree equals its block. sha256: not taken (bridge).
17. **Red before, green after.** The revised test file against O10's list code (`LIST_HEADER`, `_clip`, `_sources_line` and `_entry_block` put back for the run, then restored): 7 failed, 56 passed (T2, T17, T10, T18, T22, T14, T19; T21 passed, O20). With the revised tool: 63 passed (19.2 s, then 12.8 s on the restored files after the campaign).
18. **Focused command** (section 7, one process): 331 passed, 1 skipped, 42.7 s.
19. **Probes** (3 passed): (a) unchanged: 971 / 1,004 / 1,009 / 1,042 / 1,060 / 1,093, at most 273.25 tokens; (b) schema 925; (c) one worst entry 5,794 (lines 121, 423, 4,176, 1,071), 20 worst 5,841 and 80 worst 5,842 (11 shown each, `+9 more held, ...` and `+69 more held, ...`), round 1's case 5,964 (14 shown), 400 mixed lists at most 6,000 and at least 298, 168 adversarial lists (`_adverse`) at most 6,000 and at least 424; probe c's near-all-escaped case, described as the probe runs it (O29): topic, own claim and `settles_by` every character U+E0001 (12 characters once escaped), the other claim `p` followed by 299 of U+E0001 (so one character is not escaped), each source id five digits followed by 251 of U+E0001: 1 entry 4,517 (line 1 4,328, ids counted), 20 and 80 entries 4,579 (1 shown); round 3 showed this is not every character escaped, and item 26 gives the genuinely all-escaped figures; (d) unchanged but the list answer of one entry, now 266 characters (the header and the quotes).
20. **Rule (l) neighbours** (the same four files, one run): 376 passed, 203.4 s.
21. **Mutation rows:** 34 of 34 killed (section 7), each killer 1.5 to 8.2 s. O23 records one incident (M23's restore). Afterwards a grep for every mutant's text found none, and the 63-case run of item 17 was on the restored files.
22. **Public-text scan:** no `fix`, `clos` or `resolv` in the tool, the rule or the new test file (the first draft's docstrings said "closing quote"; changed to "last quote" before any run).

**O27 to O33 re-run (executed 2026-12-19, same command form; the oracle tree started at O19's blocks):**

23. **Applied** with exact-match edits, the same edit strings applied to this contract's blocks: the tool (lines 9-13, 162-177, 202-207 of the 525-line result), `retraction_rule.py` (P-RR2's sentence; P-RR4's `record_hold`, 23 lines), the new test file (788 lines). The test file's two lines that held literal characters (O26) now hold eight-digit escapes, as the block does, and the file holds no non-ASCII character (Grep `[^\x00-\x7F]`: no match); the contract's only non-ASCII characters are the two em dashes of P-T2's anchor, the one in section 15's anchor line and the PR body's robot sign. sha256: not taken (bridge).
24. **Red before** (the revised test file against O19's tool and rule): 5 failed, 74 passed, 20.0 s: T5 `[topic-lone-surrogate]`, `[own-lone-surrogate]`, `[other-surrogate-pair]`, T25 `[no-row-id]`, T24 (`UnicodeEncodeError`, `httpx/_content.py:179`).
25. **Green after:** 79 passed, 17.9 s.
26. **Probes** (3 passed, 6.6 s): (a) unchanged: 971 / 1,004 / 1,009 / 1,042 / 1,060 / 1,093, at most 273.25 tokens; (b) schema 925; (c) unchanged from item 19 (5,794; 5,841; 5,842; 5,964; 400 mixed at most 6,000, at least 298; 168 adversarial at most 6,000, at least 424; the near-all-escaped probe 4,517 / 4,579 with line 1 4,328), and the **genuinely all-escaped case** (`_escaped` of the test file: topic, own claim and `settles_by` every character U+E0001, the other claim every character U+E007F, each claim's 16 ids 256 characters of U+E0020 + i, all 12 characters once escaped): 1 entry 4,528 (lines 121, 4,339, 32, 33), 20 and 80 entries 4,590 (1 shown, last line `+19` / `+79 more held, ...`), every line printable and the answer ASCII; (d) unchanged (the one-entry list answer 266 characters).
27. **Focused command** (section 7, one process): 347 passed, 1 skipped, 49.5 s.
28. **Rule (l) neighbours** (the same four files, one run): 376 passed, 219.1 s.
29. **Control:** the mutation harness with no mutant, T1 and the harness check: 2 passed.
30. **Mutation rows:** 36 of 36 killed (section 7), each a run of its killer and the harness check, `--timeout=60`, every result `1 failed, 1 passed` (M35: its two killers both failed), 1.8 to 14.0 s. No oracle file was edited by the campaign (O33).
31. **Final state:** every S2b2 file of the oracle tree equals its block (the tool, the rule's four blocks, the new test file; S2b1's test file and the census file unchanged since item 16). Two of the 36 runs (M7 and M8) were issued as one batch of tool calls, so they may have overlapped as two pytest processes; both completed in under 2 s with the expected result.
32. **Public-text scan:** no `fix`, `clos` or `resolv` in the tool or the rule; in the test file one hit, T25's annotation `pytest.LogCaptureFixture` (it holds `fix`), replaced by `Any`, as S2b1's test annotates `caplog`. On that final file: the new file 79 passed (29.0 s) and M36's killer rerun, killed; an annotation changes no other killer's behaviour, so items 27 and 30 stand for the other rows.

**The orchestrator, in the real build (the bridge denies these):**
- After the Builder: the focused command (section 7), one process.
- `Get-FileHash -Algorithm SHA256` of the five files of section 4 in the build tree and in `G:\tmp\arch-oracle-2075s2b2`; equal means the campaign of record holds, otherwise rerun the mutants section 7 names for that file.
- `ruff check` on the five files with whichever ruff the orchestrator has (none is installed in `d:/ProbOS/.venv/Scripts`, Glob `ruff*.exe`: no match; default rules, O5); `git diff --check`.
- After P-T1 and P-T2: `scripts/gen_ad_ledger.py`, then `scripts/gen_ad_ledger.py --check`; then the nine-check preflight. No test in the focused command reads `PROGRESS.md`, `DECISIONS.md`, the ledger pair, `config/system.yaml` or the profiles manifest (Grep of the six files: no match), so the focused command reports the same before and after the tracker commit; only `--check` and the preflight's ledger check read them (red until the ledger pair is regenerated, green after).
- No config regeneration: no field changes, so `gen_config_reference.py`, `check_config_facade.py --update-baseline` and `check_config_profiles.py` are not needed.

## 19. Not verified in this call, and decisions

**Not executed by the oracle (and why):** the sha256 of the five files (the bridge denies hashing); ruff, `git diff --check`, the ledger regeneration and the preflight (the bridge denies those executables; section 18 gives the commands); the diff's exact changed-line count (`git -C` is denied; *estimated* about 730 from line counts). S2b1's schema length before this slice (not needed by any pin). After O10: the sha256 of the revised files, ruff and `git diff --check` on them, and the diff's changed-line count (874, read back from the built tree: O18) are the orchestrator's; M10 and M22 not rerun (their file and killers are unchanged). After O19: the sha256 of the revised files, ruff and `git diff --check` on them, and the diff's changed-line count (*estimated* 1,027, +999 -28) are the orchestrator's; S2b1's file and the census file were not re-run on their own (they are in the focused command, item 18). After O27 to O33: the sha256 of the revised files (the oracle's test file is now ASCII and should equal the block byte for byte), ruff and `git diff --check` on them, the changed-line count (*estimated* 1,148, +1,120 -28) and the preflight are the orchestrator's; the focused command and the neighbours ran before item 32's annotation change (the new file was rerun after it: 79 passed). Not established in this call: whether S2a's claim values can carry a lone surrogate (the renderer follow-up's first step, section 13).

**Revision notes (the oracle's corrections; each changed block was re-run green):**
- **O1. Schema length.** Measured 925 characters, not the estimated 1,020. T15's pin moves from 1,200 to 1,000 (its comment says 925 measured); section 3's token bullet states the measured numbers.
- **O2. T16 added** (task item 3: the chain on real stores had no shadow settle, no `query_governed` read-back and no AD-541 check). `test_a_hold_row_reads_back_through_the_governed_query_and_a_shadow_settlement_on_it_counts_nothing`: a hold through the registry, its row through `query_governed` (counts only, not truncated), the AD-541 query returning it within 120 s (the documented behaviour; an allow-list is the follow-up on #2075), and a shadow settle citing it that applies with the source read `settlement_row` and `counted` 0. Four imports added (`time`, `datetime`, `INTENDED_ACTIONS_CATEGORY`, `EventLogQuerySpec`). Counts 15/51 move to 16/52 in the header, section 6 Section 5, P-T1, sections 11 and 14. It also kills M22.
- **O3. P-X3's comment** says 265 measured, not estimated.
- **O4. M7's path.** The mutant answers `NO_MEMORY` after one registry read, not `HOLD_FAILED`: killed by the same test, table text corrected.
- **O5. Import order.** The repository configures no ruff and runs none in pre-commit, CI or the gate, so ruff's defaults apply (no isort rule) and `conflict_id as conflict_id_of` stays where it is; the note after Section 2's block is replaced.
- **O6. Size.** The tool is 462 lines (estimated 390) and the new test file 437 (estimated 340), about 730 changed lines against the 600-line guide. It stays one milestone: 437 of those lines are one test file, the code diff is under 300 lines, and cutting the tests from the code would break the rule that a change and its tests land together.
- **O7. Config text (rule l, considered, not changed).** `config_models/knowledge.py:454-456` and `:462-463` describe settle only. Each sentence stays true; naming hold and list there would put a config file and the config reference regeneration in this slice. Recorded for 2b3, which may add its switch there.
- **O8. Dates of the run (the orchestrator, before the build).** The Architect's session stamps its local date; the oracle ran on 2026-12-19 between 04:06Z and 04:30Z, so the dates of the run are now 2026-12-19, in UTC like the trackers. The comment in T15's block ("the oracle, 2026-12-18") is left as run, so that the test file stays byte-equal to the oracle's and the campaign of record stands; the drafting and codebase-verification dates (2026-12-18) are the days those were done.
- **O9. Counts read back from the built tree (the orchestrator, before review).** `git diff --numstat`: `retraction_rule.py` +27 -4, `belief_conflicts_tool.py` +227 -20, S2b1's test file +4 -4, the census test +3 -0, the new test file +437: 726 changed lines in all. The header's "three one-line test edits and one two-line census edit" and section 4's "about 255 deletions" in the tool module are corrected to those numbers. Prose citations of `retraction_rule.py` lines are to the base tree; after P-RR1 to P-RR3 the category check cited as `:345` sits at `:351`.
- Unchanged by measurement: the description (1,060 characters, 265.0 tokens, as hand-counted), the longest list block (4,610 / 4,670), the mutation killers other than M7's path and M22's second killer. *(Superseded by O10: the description is now 1,093 at most and the block numbers are section 6, Section 5's.)*
- **O10. The `list` answer (review round 1, findings 1 and 2, both upheld).** Round 1 cut each source id at 128 characters, although S1 accepts 256, so a listed id could not be cited (finding 1), and its admission check left the last line out, so the answer reached 6,060 (finding 2). The premise "one block always fits" was false once ids are whole (one entry at the bounds carries 8,192 characters of ids). Decided, ranked: (1) **whole ids with omission counted per claim line, ids before sources, the last line's room reserved, plus `conflict_id` on `list`** (adopted: every shown id citable, every omission counted, bound proven by construction; 33 characters of description, no schema change because settle already declares `conflict_id`); (2) the same without `conflict_id` (correct, 0 tokens, but in a crowded list the sources of later entries are reachable by no call: rejected); (3) an entry shown with fewer sources and the rest counted per entry (same mechanism as (1), but the agent cannot tell which claim the missing ids belong to); (4) `conflict_id` alone, one entry in full (incorrect: one entry can pass 6,000). Changed: Section 2 (the tool, lines named in section 18, item 10), Section 3's P-X3 comment, Section 5 (T5 four cases, T10 rewritten, T17, T18, T19 added), section 1's `list` row, section 3's `list`, bounds and token bullets and rejected list, sections 7, 10, 11, 14, P-T1, P-T2, the header.
- **O11. Reach that stays out.** At the bounds, `list` with `conflict_id` shows 21 of an entry's 32 ids (16 + 5); the rest are counted, not reachable. Reaching them needs paging (an offset parameter), an estimated 25 tokens per offered turn for entries with more than about 5,400 characters of ids; considered, deferred (section 3, rejected). The sources an agent cites at settle need not be the held ones (the rule judges what is cited, S2b1), so an id not shown blocks no settlement. *(After O19: 20 of 32, 16 + 4, the header and the quotes taking the room of one id.)*
- **O12. M20 survived the first grid.** No list in T18's 400 mixed lists or round 1's case made the reserved room decide (pass 1 admitted the same entries with or without it). The `tight` case (51 blocks of 117 characters; 50 fit only without the last line) was added to T18 and kills M20; recorded as the kind of case a mixed grid misses. *(After O19: topic 15, blocks of 118, 48 shown, `+3 more held`; still the M20 killer.)*
- **O13. One mutant ran twice.** M4's restore edit matched two places and did not apply, so M5's first run had M4 in as well; M4 was restored, the grep confirmed the file, and M5 was rerun alone: killed.
- **O14. P-X3's comment** says 273.25 measured (the enforce, Captain-true description, 1,093 characters); one line of S2b1's test file, its line count kept, so S3's citation of that file's line 180 stays valid.
- **O15. A source id holding `"; "`** is accepted by `hold` (printable) and reads as two ids on a list line. This predates O10 (round 1 joined with the same separator); T18's ids hold none. Considered, deferred: refusing it changes `hold`'s input rule, beyond the two findings; an agent copying the line still sees the whole text. *(Replaced by O19: review round 2 upheld it as a defect of the answer, not of `hold`; the answer's encoding now settles it for every string, and `hold`'s inputs do not change.)*
- **O16. Size.** The tool grows from 462 to 498 lines and the test file from 437 to 549; changed lines *estimated* about 875 (no `git diff` in this call). Still one Builder milestone (O6's reason: a change and its tests land together). The Builder re-applies Section 2 (whole file), P-X3 (Section 3) and Section 5 (whole file); P-T1 and P-T2 change in text only (their anchors stay); P-RR1 to P-RR4, P-X1, P-X2 and P-E1 are unchanged.
- **O17. One string method replaced (the orchestrator, before the repair build).** T19's block read the shown ids with the standard-library method `removeprefix`, which holds the banned substring `fix`: the Builder stopped on it, as this contract's own rule (section 4) requires. The line is now `shown = listed.output.splitlines()[3][len("  other sources: "):].split("; ")`, in the block above and in the oracle tree's test file, so the two stay equal. The behaviour is identical (the prefix is present by construction), so the mutation campaign stands, and item 8 of section 18 holds for the file as built. *(Superseded by O19: T19 now reads the list through `_parsed`.)*
- **O18. Counts read back from the repaired build (the orchestrator).** `git diff --numstat` of the five files: `retraction_rule.py` +27 -4, `belief_conflicts_tool.py` +263 -20, S2b1's test file +4 -4, the census test +3 -0, the new test file +549: 874 changed lines (+846 -28), so the header's and O16's "about 875" are 874; the new test file has 19 functions (AST) in 549 lines; the five files are hash-equal to the oracle tree's (LF-normalised sha256 prefixes `c20849a5` `66181dd7` `02c60539` `4d811828` `fcdddad7`).
- **O19. The list answer's encoding (review round 2, finding 1, upheld; one decision for every string the answer embeds).** Round 1 found the answer's truncation and budget, round 2 its separator: `_sources_line` joined ids with `"; "` unquoted, so `record:manuals/port; starboard.md` read as two ids, and an id equal to the count's text could not be told from it. The same class reached line 1 (a value holding `" vs other "` or `; settles by: `, a topic holding a bracket) and every line (a line break in an S2a or restored id, which `_source_ids` strips only at the ends, `open_conflicts.py:122`). Decided, ranked: (1) **every text a store holds shown as a JSON string, characters that are not printable escaped as well, each claim's ids one JSON list, the count and the cut marker outside the quotes** (adopted: unambiguous by construction for every value, the agent's citation grammar is the one it writes tool arguments in, the budget measured on the encoded text, 0 tokens of description; the header carries the citation sentence, 62 characters on each list answer); (2) one id per line (does not cover line 1 or a line break inside an id); (3) a bespoke escape (a grammar to learn); (4) refusing punctuation at `hold` (S2a and restore bypass it; the reviewer's point). Section 3's table enumerates every embedded string and why none can read as structure; the bracketed id stays unquoted (A7). Tests: the reference reader `_parsed` replaces the split on `"; "`; T22 (168 adversarial lists and the reviewer's cases); T19 holds and cites the punctuated id through the real registry, rule and records store (`counted` 2); T2, T17, T14 expect the encoded lines; T10 and T18 the new numbers (section 6, Section 5's numbers). Changed: Section 2 (lines in section 18, item 16), Section 5 (whole), section 1, section 3 (`list`, the encoding table, bounds, token bullets, rejected list), R6, sections 7, 10, 11, 12, 13, 14, 15, 16, 17, P-T1, P-T2, the header.
- **O20. `list`'s `conflict_id` input rule (review round 2, finding 2: decided on its merits, no check added).** The contract never promised printability for `conflict_id` (R6 and section 3 promise it for sources; S2b1's `settle` checks type, blankness and length). Adding it to `list` alone would give one parameter two input rules by action; adding it to `settle` changes S2b1's text on main, outside this slice. A control character in an id is a well-typed value that names no held entry: one `get()` on the caller's own store, the true answer `NOT_HELD`, no other agent's data reachable (the store is the caller's, R4). The refusal-ordering property now reads: input checks (for `conflict_id`: type, blankness, length), agent and permission checks return before any working memory is read; `list`'s `NOT_HELD` comes after one registry read and one `get()`. T21 pins it (NUL, newline, escape, an unknown id: registry 2 with the hold, `get()` 1, `held()` 0). If the Captain or a later review wants printable ids, both actions take it in one change (#2075 follow-up, section 13).
- **O21. Operation counts (review round 2, finding 3).** Section 3 said "at most 17 renders" and "every list calls `held()` once"; the code rendered a claim 20 times (bare block, baseline, 17 candidates, final block) and the id path calls `get()`, not `held()`. Pass 2 now takes the baseline from its own candidates (`lengths[0]`), so a claim renders n + 3 times, at most 19; the statements say so, and the id path's counts are stated and pinned (T21). No optimisation beyond dropping the duplicate render.
- **O22. The hold row's warning (review round 2, finding 4; block P-RR4).** It now names the outcome and what the caller is told: "the hold row for %s (outcome %s) was not written; that outcome stands and the tool tells the caller the row is missing". P-RR2's docstring said "and the hold stands", false for `full` (nothing was held): it now says the store's outcome stands and the tool's answer says the row was not written.
- **O23. One mutant's restore did not apply.** M23's apply edit dropped a trailing space, so its restore matched nothing and M24 and M25 ran with M23 in. M24's killer never calls `list_text` (its kill stands); M23 was restored, and M25 was rerun alone: killed (8,900 > 6,000). The grep afterwards found no mutant text.
- **O24. Size.** The tool grows from 498 to 513 lines, the rule's addition from 27 to 31 lines, the test file from 549 to 683; changed lines *estimated* 1,027 (+999 -28). Still one Builder milestone (O6's reason); 683 of those lines are one test file, about 120 of its new lines the reference reader and the adversarial grid that this round's finding needs. The Builder re-applies Section 1's P-RR2 and P-RR4, Section 2 (whole file) and Section 5 (whole file); P-T1 and P-T2 change in text only; P-RR1, P-RR3, P-X1 to P-X3 and P-E1 are unchanged.
- **O25. What the encoding leaves, each decided.** (a) The bracketed conflict id is shown unquoted: every writer stores S1's 12-hex hash (A7); a hand-edited AD-573 blob could restore an id of up to 64 printable or other characters, which is not a supported writer. (b) An id whose escaped form is longer than the room (possible only for ids of characters that are not printable, which `hold` refuses; S2a's paths are printable) is counted and never shown: probe c's encoded worst case. (c) S2b1's settle refusal line (`Sources: <id> -> <reason>; ...`) joins ids cut at 64 with `"; "`: settle's text on main, not the list answer, and it reports a verdict rather than offering ids to cite; for #2075's follow-up list (section 13), not this slice.
- **O26. Counts read back from the second repair's build (the orchestrator).** `git diff --numstat` of the five files: `retraction_rule.py` +31 -4, `belief_conflicts_tool.py` +278 -20, S2b1's test file +4 -4, the census test +3 -0, the new test file +683: 1,027 changed lines (+999 -28), as O24 estimated; the new test file has 21 functions (AST) in 683 lines, so the 874 of O18 belongs to the earlier tree. Four of the five files are hash-equal to the oracle tree's (LF-normalised sha256 prefixes `ee403928` `19edc886` `02c60539` `4d811828`); the new test file differs from the oracle tree's in two lines of T22's value grid, where this block (and the built file, which must be ASCII) writes `\u2028`, `\u200b` and `\u00b0C` as escapes and the oracle tree's file holds the characters themselves: the strings are the same.
- **O27. `hold` refuses text that does not encode as UTF-8 (review round 3, finding 1, P2; the brake's decision: continue, one round 4).** `_said("port \ud800 coolant", 300)` returned the text, `HeldConflicts.hold` stored it, and `render_context()` then gave the model client a prompt whose body `httpx` cannot encode (`UnicodeEncodeError` before transport; reproduced by T24's red-before run). `_said` now also requires `_encodes(text)` (a strict `str.encode("utf-8")`), so a topic or claim with a surrogate code point, alone or as an adjacent pair of code points, is refused through the existing `INVALID_TOPIC` and `INVALID_CLAIM` answers (texts unchanged); stored text is never rewritten. Sources were already refused (`_printable`; A9). The module docstring's `hold` bullet says so (lines 9-13). Tests: T5 seven cases, T23, T24.
- **O28. The round-trip claim's domain (finding 2, P3).** `_quoted`'s docstring and section 3 now state that `json.loads` returns the shown text for the text `hold` stores (topic and claims whitespace-normalized and encoding as UTF-8, sources printable), and that text written straight into S1 outside that domain is the renderer follow-up's; an adjacent pair of surrogate code points is the case that does not round-trip (each escaped alone, then joined by `json.loads`).
- **O29. The all-escaped evidence (finding 3, P3).** Section 3 and item 19 said "every character expands to 12" for probe c's case, whose other claim begins with an unescaped `p` and whose ids begin with five digits. Item 19 now describes that probe exactly as it runs (4,517 / 4,328 / 4,579 stand for it), and the genuinely all-escaped case (`_escaped`, every character of every text and id outside the BMP and not printable) is measured by the probe and pinned in T10: 4,528 for one entry (first line 4,339), 4,590 for 20 and 80, the reviewer's figures.
- **O30. A returned None is logged (finding 4, P3).** `record_hold` reached `return row is not None` with no warning when the EventLog returned None. Now the call's exception and a returned None take one path: one WARNING with the outcome that stands (a traceback only for the exception), then False (P-RR4, 23 lines); P-RR2's sentence and the method's docstring say which failures are logged. A rule built without an EventLog still returns False without a log: only tests build one (the runtime passes its event log, `runtime.py:3816`). T25 counts exactly one warning for each failure. S2b1's `record` has the same returned-None path; it is S2b1's settle row, outside this finding, and goes to section 13's list.
- **O31. Tests for round 4's three properties (section 10, items 10 to 13).** T5 seven cases, T23 (6), T25 (2), T24 (1), T10's escaped case: 24 functions, 79 cases, 788 lines (section 6, Section 5's counts after O31).
- **O32. ASCII only.** The test block writes every non-ASCII character as an eight-digit escape (`\U00002028`, `\U0000200b`, `\U000000b0C`, `\U0000d800`, `\U000e0001`, ...): the drafting tools turn a four-digit escape into the character itself (the cause of O26's difference), and an eight-digit one they keep. The oracle's test file was made equal (item 23).
- **O33. The mutation harness.** The campaign now applies each mutant in memory (section 7), so the restore incidents of O13 and O23 cannot recur and the oracle tree's files are never edited by a mutant.
- **O34. Size and the follow-up list.** The tool grows from 513 to 525 lines, the rule's addition from 31 to 35, the test file from 683 to 788; changed lines *estimated* 1,148 (+1,120 -28). Still one Builder milestone (O6's reason). The Builder re-applies Section 1's P-RR2 and P-RR4, Section 2 (whole file) and Section 5 (whole file); P-T1 and P-T2 change in text only; P-RR1, P-RR3, P-X1 to P-X3 and P-E1 are unchanged. Section 13 adds to #2075's follow-up list: S1's renderer at the request boundary (S2a's reach to be established first), settle's cited sources unchecked for encoding, and S2b1's `record` on a returned None.
- **O35. Counts read back from the round-4 build (the orchestrator).** `git diff --numstat` of the five files: `retraction_rule.py` +35 -4, `belief_conflicts_tool.py` +290 -20, S2b1's test file +4 -4, the census test +3 -0, the new test file +788: 1,148 changed lines (+1,120 -28), as O34 estimated; the new test file has 24 functions (AST) in 788 lines. All five files are hash-equal to the oracle tree's (LF-normalised sha256 prefixes `1ae74268` `6d9f0e9f` `02c60539` `4d811828` `d10c37cd`); with O32's `\U0000XXXX` escapes the build's test file and the oracle's are byte-equal, so O26's difference is gone.

**Needs the Captain: nothing in this slice.** No security, governance or audit control changes: hold and list act on the caller's own working memory, under the write and read permissions the registry stamps; every hold is logged; the rule and its modes are unchanged. The pending Captain decision on `captain_counts_as_source` (S2b1 section 19) is unchanged; it becomes effective in practice with slice 2b3.
