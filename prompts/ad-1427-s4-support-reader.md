# AD-1427 S4 (#2075): the support reader records, in each settlement row that adopts the other claim, whether each counted source's text holds that claim's figures

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19

**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19 (R9 to R14: review round 1)

**Status:** drafted; **Oracle: executed 2026-12-19** for R1 to R8 (section 18: results O1 to O11; one block changed, T7's pin, R4), and in a second call for R9 to R14 (results O12 to O17; no block changed). **Revised after review round 1 (R9 to R14: blocks P-RR2, P-RR5, P-RR6, P-RR8, P-RR9, P-RR10 and the test file) and review round 2 (R15 to R19: text only).** **Size after R9:** O12. **Owning issue:** #2075 (AD-1427), a slice of epic #2073 (AD-1425); the PR says `Refs #2075`. **Dependencies:** the batch S3 + S2b2 of #2075 (head `25223f471b9e9f0d9abec11e9c2753d6087a11cf`, tree `e18106d839643fa53df9ef5b50941df4fbb85dfe`), then **slice 2b3** (`prompts/ad-1427-s2b3-episode-ids-for-agents.md`, drafted, oracle pending), whose commits come first; this contract's blocks apply on the tree after S2b3's (section 6 says which S2b3 block each one relies on). **Size before R9** (R1 measured: `retraction_rule.py` +82 lines net, the tool +2 -1, the test file 380 lines; about 515 changed lines). **After R9** at least 610 changed lines (O12; the added and removed split is the orchestrator's `git diff --numstat`): over the 600-line guide by the review round's tests, kept as one Builder milestone because the three repairs touch the same functions and the slice is at review. One enum, one field, seven functions (`figures`, `support`, `_joined`, `_text_of`, `_record_text`, `_episode_text`, `_event_text`), and `judge`, `_reason`, `_record_reason`, `_event_reason` and `record` returning or writing the text and `support`. **No new AD or BF number** (AD-1427 is allocated, #2075). **No new config field, EventType, store, tool, module or source kind.**

---

## 0. What is decided already, cited and not re-decided

- The slicing comment 7832751423 on #2075: S4 is "settlement by the record (a StateProvider) or by an independent reader, and a crash-safe freeze of working memory", about 450 lines, after S2.
- S2b1 section 1: S4 calls `await rule.judge(agent_id, own_ids, source_ids) -> Judgement` and logs with `await rule.record(...)`; a `state:` source, if S4 adds one, is a new `SourceKind` and new `Reason` values in `classify` and `_reason`, and "S4 changes this module by design". S2b1 R5: the rule checks kind, existence and the agent's right to read, not relevance; "S4's independent reader is the place for relevance".
- What the rule judges today (S1 to S2b2): `retraction_rule.py:15-42` (this tree). Modes `off`, `shadow`, `enforce` (`:11-14`, `:86`). Settings `belief_revision.open_conflicts_enabled`, `retraction_rule`, `captain_counts_as_source`, all off by default (`runtime.py:3806-3818` builds the rule once).
- S2b3 (drafted beside this contract): shows an agent the id of its own recalled episodes that the rule would count; it changes `retraction_rule.py` (P-RR1 to P-RR4), `cognitive_agent.py`, `proactive.py`; it does not change the tool, the judgement, the modes or the rows.
- Not in S4 (#2075's follow-up list, named, not built): S1's renderer hardening, a printability check of `conflict_id`, an encoding check of `settle`'s cited sources, paging of one entry's sources, an AD-541 allow-list.
- No EventType is added, so there is no Section 0 of event types.

**Decisions this contract makes (the Architect's, inside the envelope; the census is section 3's first table):**

- **D1. S4 builds the independent reader in its deterministic form: the support reader, recording only.** When a settlement adopts the other claim and at least one cited source counts, the row also records, source by source, whether that source's text holds every figure of the adopted claim (`contains`, `lacks`, `no_figure` when the claim has no figure, `not_read` for a source that did not count). It is independent of the claimant (a fixed rule over the stored text, no model), deterministic, costs no model call, and reads only the text the rule's existing lookup already returned. It changes no judgement, no outcome and no answer to the agent, in either mode. Why this and not a gate: the rule today counts any readable record or any non-settlement event row whatever it says (S2b1 R5); whether counted-but-unrelated citations happen is unmeasured. The reader measures exactly that in the Ship Trial, and the decision to gate on it, or to fund a model reader, is taken on that data (section 19).
- **D2. No `state:` source kind in S4.** No StateProvider an agent could cite exists. The two AD-583f providers (`observable_state.py:100`, `:190`) classify free claim text by keyword in two domains (games, trust), return a `VerificationResult` with no id (`:20-28`), are built only in `finalize.py:6519-6529` and are called only from the Ward Room echo path (`ward_room/_helpers.py:141-193`). The read is recorded nowhere an agent can name: `OBSERVABLE_STATE_MISMATCH` is in the event-persistence `GRANDFATHERED` set, not persisted (`event_persistence.py:119`, `:317`), and the AD-1426 S3 recorder writes to the belief-shadow store, not the EventLog (`belief_shadow.py:212`). A `state:` name with no addressable read would be a constant that exists whenever the provider does, so it would count for any claim. The issue's "the record settles it where a StateProvider exists" is met today through `record:` (Ship's Records) and `event:` (EventLog rows), which already count (`retraction_rule.py:25-40`). The issue's pointer, AD-1421 (#2066), has no build yet: it asks whether an agent sees its own trace. A `state:` kind is named here as S4c (section 3, "The rest") and waits for an addressable read.
- **D3. The crash-safe freeze is #2106's (BF-1047), not #2075's.** The freeze and its restore are the stop's and the boot's lifecycle (AD-573: freeze `shutdown.py:2162-2181`, restore `finalize.py:6831-6869`, only while `_lifecycle_state == "stasis_recovery"`). #2106 owns the stop's order and its bound, and its step 3 is "Move the working-memory freeze into Phase 1, or raise the bound; decide after step 1 has run for a few stops" (issue body); DECISIONS.md BF-1047: "Whether the AD-573 freeze moves into Phase 1 or the bound changes: slice 2, on the lines of a few live stops". One lifecycle owner for the freeze (Durable Workflow Architecture, item 1). S4 records the dependency (section 19) and builds nothing there.
- **D4. No new setting.** The reader runs wherever `record` writes a settlement row that meets its conditions, which is only while the rule is not off and the tool is registered (both default off). Its output is one more key in a row that exists only when armed. An own field would add a row to the config reference, the facade baseline and its count test and the profiles manifest, for a measurement that changes no outcome.
- **D5. Figures only, compared as written.** A figure is a run of ASCII digits with at most one decimal point followed by more digits. No unit, sign, thousands-separator or value normalisation: `3.5` is not `3.50`, `1,234` is two figures. The trial scenario (2026-11-28) disputed a figure (a stasis Duration). A claim without a figure reads `no_figure`, never a guess. Every limit of this reading is stated in the module docstring.
- **D6. The text stays on the verdict.** The text is carried on `SourceVerdict.text` (no part in equality or `repr`; `None` when its preparation raised, R10), read by `record` to compute `support`; the support reader writes it to no row and no log line (its two warnings carry a kind or a conflict id and an exception's class name, R11). The row gains only fixed ASCII codes. So no new string class reaches the governed query, a prompt or a model request (rule o).
- **D7. The tool's description changes by one word, not by a sentence.** "whether a source supports the claim is not checked" becomes "... is not judged": after S4 the claim's figures are read, but support takes no part in the judgement. That is 1 character fewer (measured on the two strings by hand; T10 pins the sentence and the 280-token bound). The agent is not told about the reader: it cannot change a source's text, and the reader changes nothing it is answered.
- **D8. The conditions are stated once**, in `retraction_rule.py`'s module docstring ("The support reader", P-RR2). Docstrings, trackers and the PR point to it.

## 1. Interface (named first)

| Caller | Call | Returns | Errors |
|---|---|---|---|
| the tool (`_settle`, settled branch) | `await rule.record(*, agent_id, conflict_id, kept, outcome, judgement, claim: str \| None = None) -> bool` | as before; the row gains `support` under the docstring's conditions | as before; a failure to compute `support` is one WARNING (the conflict id and the exception's class) and the row is written without it |
| the rule | `await rule.judge(agent_id, own_ids, source_ids) -> Judgement` | as before; each counted verdict's `text` is its source's text as cut (the docstring), or `None` when preparing it raised (one WARNING: the kind and the exception's class); every other verdict's is `""` | as before (a text that cannot be prepared changes no reason) |
| any | `figures(text: str) -> frozenset[str]` | the figures of a `str`; empty for any other value | none |
| any | `support(claim: str, text: str) -> Support` | `NO_FIGURE`, `CONTAINS` or `LACKS` | none (a non-`str` reads as having no figure) |
| constants | `Support` (`contains`, `lacks`, `no_figure`, `not_read`), `MAX_READ_CHARS = 65_536` | | |
| `SourceVerdict` | new field `text: str \| None = ""` (`compare=False`, `repr=False`) | | positional construction with three arguments is unchanged (`test_ad1427_s2b1...:528`) |
| readers of the log | category `belief_revision`, event `held_conflict_settle`, data key `support` (a list, one code per entry of `sources`) | | absent from every row written before S4 and from any row that does not meet the conditions |

**What S4 needs from earlier slices that they do not give:** nothing that amends their contracts. It uses S2b1's `judge`, `record`, `SourceVerdict`, `Judgement`, `_reason` and S1's `OpenConflict.other.value` (`open_conflicts.py:164`, `:194`), and S2b3's `import re` (S2b3 P-RR2). It changes `_reason`, `_record_reason` and `_event_reason` to return the counted source's text alongside the reason, inside S2b1's module, "by design" (S2b1 section 1).

## 2. Problem

After S2b3, an agent can cite `episode:<id>`, `record:<path>` or `event:<row id>`, and the rule counts a source that exists, is of a counted kind and is the agent's to read (`retraction_rule.py:15-42`). It does not read what the source says (S2b1 R5; the tool's description says so, `belief_conflicts_tool.py:313`). So in `enforce` an agent can adopt the other claim on any readable record or any non-settlement event row, for instance `event:1` on any vessel whose log holds a row 1 that is not a settlement row. Whether this happens in practice is unknown, and the issue's "independent reader" (its Design, "Resolution path") is the place to find out. Neither a `state:` source (D2) nor the freeze (D3) is buildable in #2075 as the census stands.

## 3. Solution (the decision; its conditions are in `retraction_rule.py`'s module docstring only)

**Census (question 1), every line grepped in this tree (section 15):**

| Item | Where | What it is | For S4 |
|---|---|---|---|
| `classify`, `_reason`, `judge`, `record`, `record_hold`, modes | `retraction_rule.py:154-160`, `:261-283`, `:239-248`, `:354-381`, `:383-405`, `:86` | tag, then kind, existence and right to read; one row per settle call | `judge` keeps each counted source's text; `record` adds `support` |
| StateProvider protocol and providers | `observable_state.py:32-44`, `RecreationStateProvider` `:100`, `TrustStateProvider` `:190` | keyword classifiers of claim text; result has no id | not citable (D2) |
| who registers them | `startup/finalize.py:6519-6529` (verifier only while `observable_state.verification_enabled`), late-bound to the Ward Room `:6541-6550` | | |
| who calls them | `ward_room/_helpers.py:141-193`, echo chains of 3 or more posts | emits `OBSERVABLE_STATE_MISMATCH` (not persisted, `event_persistence.py:317` in `GRANDFATHERED` `:119`), a Bridge alert, the AD-1426 S3 shadow row | no EventLog row an agent could cite |
| `SocialVerificationService` | `cognitive/social_verification.py:345`; the crew tool `corroboration_query` (`tools/corroboration_tool.py:1-18`) | crew corroboration of a claim by recall similarity; answers whether others hold it, not what a source says | not a source (agreement among crew is the echo the 2026-11-28 norm guards against) |
| Captain's direct message | route `routers/agents.py:2966-2967` (no `require_crew_scope` dependency; the router is included without dependencies, `api.py:411`); episode written in `cognitive/dm/reply_pipeline.py:2638-2657` with `channel="dm"`, `trigger_agent="captain"` | the label is the runtime's; the crew-scope token is optional (`routers/auth.py:55-56`: empty token, no check) and this route does not ask for it | unchanged; counts only while `captain_counts_as_source` (S2b1); decision 8 is the Captain's (section 19) |
| working-memory freeze | `startup/shutdown.py:2162-2181` (late in Phase 2, crew agents only) | one `save_all` at a stop that reaches it | #2106 (D3) |
| working-memory restore | `startup/finalize.py:6831-6869`, only when `_lifecycle_state == "stasis_recovery"`, set when `session_last.json` reads (`startup/cognitive_services.py:636-645`) | restores the last frozen snapshot | a crash restores the last snapshot a stop froze, if the session record of an earlier stop remains (BF-1047's "What it costs") |
| BF-1047 remaining scope | #2106 (pending), its change steps 1 to 3; DECISIONS.md `:576-581` (slice 1) | the bound's log line, the second request, then the freeze's place | not in #2075 |

**The reader (D1, D5, D6).**
- **Where.** `judge` already fetches each source: one `get_by_ids` for the episodes (`:250-259`), `read_entry` for a record (`:329`), `get_event_chain(id, max_depth=1)` for an event (`:346`). `_reason` and its two helpers return `(reason, text)`; the text is `""` unless the reason is `counted`. For an episode it is `user_input` and `reflection` joined by a line break (each only when a `str`); for a record, the `content` `read_entry` returned (`records_store.py:1567`); for an event, `detail` and `data` as JSON (`ensure_ascii=False`, sorted keys, `default=str`; data that cannot be dumped is left out). A text longer than `MAX_READ_CHARS` (65,536) characters is cut to that many and the run of digits and points it then ends in is dropped (R9: the as-built cut read `3.5` from `3.50`). Each text is prepared through `_text_of`, which returns `None` and logs one WARNING (the kind and the exception's class) when preparation raises, so the reason, and with it the judgement, is unchanged (R10). No lookup is added.
- **What is recorded.** `record(..., claim=entry.other.value)` (the tool passes it on the settled branch only; a refused row has no counted source by the tool's condition, `belief_conflicts_tool.py:480`). When `kept == "other"`, `judgement.judged`, `judgement.counted >= 1` and `type(claim) is str`, `data["support"]` is a list aligned with `data["sources"]`: `not_read` for a verdict that did not count or whose text is not a `str` (preparation raised), otherwise `support(claim, verdict.text).value`. The computation runs in its own `try`, before the row's: a failure is one WARNING (the conflict id and the exception's class, no traceback) and the row is written without the key (T8). A text that could not be prepared costs that source's reading only; the list keeps one code per source, so the row's bound and T7's counts are unchanged.
- **Flags at their defaults (rule k), as the code proves.** With `open_conflicts_enabled` false (its default) the tool is not registered (`belief_conflicts_tool.py:513-514`), so nothing of this slice reaches a prompt, an answer, a row or a log line. With it true the tool is registered whatever the rule's mode, and its description carries the one-word change (D7; T10 `[off]` cases), so the offered tool text changes even while `retraction_rule` is off. With `retraction_rule` off (its default) `settle` returns before any lookup (`:459-460`), so no answer, row or log line of a settlement changes. No other caller of `judge` or `record` exists in `src` (A1). S2b1's tests of the flag-off paths (its `test_off_settles_nothing_and_reads_no_working_memory`, its runtime registration test `[off]`, and the executor test's `before` turn) are in the focused command and are not edited.
- **Armed, what is unchanged (rule k for the armed paths).** The agent's answer (T4 asserts the base sentence); the row's `detail` (T4); the row of a refusal, of keeping one's own claim, and of a settlement with no counted source (exactly the seven base keys, T5); every judgement and outcome (`support` is read after `judge` and is not an input to the tool's condition).
- **Bounds and counts (rules f, g; R12).** No added lookup or row. Per settle: at most 16 sources, because `_settle` refuses a `sources` list longer than `MAX_SOURCE_IDS` (16, `open_conflicts.py:56`) before `judge` (`belief_conflicts_tool.py:141`, `:451-453`). For each counted source whose text was prepared, `support` runs up to two regex scans: one over the claim (at most 300 characters, `MAX_VALUE_CHARS` `:52`) and, only when the claim has a figure, one over the kept text (at most 65,536 characters). The scan counts per settle: O14. **Bounded:** what is kept and scanned. **Not bounded by this slice:** what is built before the cut: a record's whole file (`read_entry` reads it, `records_store.py:1545`, the base's read), an episode's whole `user_input` and `reflection`, and for an event `json.dumps` of the row's whole `data` (new work the base did not do) and `_joined`'s join of the whole text. *Measured* (R3, the probe, not a bound), median per settle of 16 texts at the bound: 1.6 ms (one digit run) to 34.5 ms (a figure every two characters), 8.8 ms for prose, synchronous, once per armed settle that meets the docstring's conditions. In memory, the judgement keeps at most 16 x 65,536 characters of text until the tool call returns.
- **The row's bound.** `support` adds at most 16 codes and its key (sizes: O14) to the row; `_row_bytes` already measures the whole `data`, and `record`'s existing loop blanks source texts from the last while the row exceeds `MAX_ROW_BYTES`. T7 drives 16 counted sources with the S2b1 worst texts through the governed query (`query_governed`, as `event_log_query` hands a row on) and checks the row is whole.
- **What reaches a model (rule o).** The four codes are ASCII constants. The text read stays on the verdict (D6): no new class of string reaches the row, `render_context()` or a request body; T7 asserts a marker in every verdict's text is absent from the row. The two warnings this slice adds carry a constant text, a source kind (one of three constants) or a conflict id (cut to 64 characters), and an exception's class name (cut to 64), never the exception's message or a traceback: T8 and the preparation test raise an exception whose message holds a marker and check the formatted record. The warnings at most: 16 per settle (O16). The base's warnings are unchanged (R11). The tool's answer text is unchanged (T4).
- **Persisted data (rule j).** No stored format changes. Rows written before S4 have no `support` key; nothing in `src` reads the key (A2). A warm boot restores nothing of the reader.
- **Wiring (rule d).** No attach point: the reader is code inside the rule the runtime already builds (`runtime.py:3810-3817`) and the tool already holds. S2b1's runtime test (armed) is in the focused command; T4 drives the registered tool through `ToolRegistry.check_and_invoke` on real stores.
- **Privacy.** The row carries four fixed codes per source, no text. The text was already the agent's to read (the rule counted it).
- **Token cost.** The description loses 1 character on every turn the tool is offered (registered while `open_conflicts_enabled` is true, whatever the mode); the schema is unchanged; the answer is unchanged. Apart from that word, nothing of this slice reaches a prompt.

**The rest of S4 (named, not built; the cut is safe because no acceptance line of #2075 needs any of it, section 19):**
- **S4b, a model reader** (relevance beyond figures), about 500 lines *estimated*: a second model reads the claim and each counted source and answers whether the source supports it; default off, shadow first (a row key, as here), a per-call budget, a refusal or `not_read` when the model is unavailable. Its trigger: the trial's `support` column shows counted sources that `lack` the adopted figure or claims with no figure in most settlements. Arming it is new model spending per settlement (about one request per counted source, at most 16 per settle).
- **S4c, a `state:` source kind**, about 350 lines *estimated*: waits for a state read an agent can name and the rule can repeat at settle time (AD-1421 #2066, or a registry of named, deterministic reads such as the vessel clock's recorded stasis intervals, `substrate/vessel_clock.py:146`). It is not needed while `record:` and `event:` reach the record.
- **The freeze**: #2106's slices (D3).

**Rejected (one line each):**
- A `state:` kind over the AD-583f providers: they classify claim text and keep no read; a constant name would count for any claim (D2).
- A `state:stasis` read of the vessel clock now: one constant name exists after every boot from stasis, so it would count for any claim; it waits for an addressable read with the claim's subject (S4c).
- Gating `enforce` on `contains` now: false negatives (a figure written another way) would refuse correct settlements before any data says how often; the Captain decides after the trial (section 19).
- A model reader now (S4b): new spending, a prompt to govern and a nondeterministic judge, before the deterministic measure says it is needed.
- `corroboration_query` as a reader: it measures agreement among crew, not what a cited source says.
- A second lookup in `record` instead of carrying the text: doubles every read and duplicates the record path's canonicalisation (`:302-316`).
- Logging the matched text or the figures: puts claim values in a row agents can read (S2b1 R3).
- An own config field: a row in four config artefacts for a measurement that changes no outcome (D4).
- Telling the agent about the reader in the description: about 30 tokens on every offered turn for something the agent cannot act on (D7).
- Value normalisation (units, separators, `3.5` = `3.50`): a parser of units and locales; out of a measurement slice (D5).

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions (`retraction_rule.py` grows by 112 lines net, O12; its removed lines are the orchestrator's `git diff --numstat`: report the numbers). Every commit body ends with `Refs #2075.`. Subjects follow `#2075: <text> (Refs #2075)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for the support reader of settlement rows`. Path: `prompts/ad-1427-s4-support-reader.md`.
2. **Apply** section 6, Sections 1 to 3, on the tree with S2b3 applied; run section 7's focused command.
3. **Review** (section 10).
4. **Commits** (after S2b3's commits when batched).
   - **Code.** Text: `Settlement rows record whether each counted source holds the adopted claim's figures`. Paths (3): `src/probos/cognitive/retraction_rule.py`, `src/probos/tools/belief_conflicts_tool.py`, `tests/test_ad1427_s4_support_reader.py` (new).
   - **Trackers.** Text: `Trackers: the support reader of settlement rows`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 9), then the PR (section 11).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any ledger status word as a word in any case (open, closed, staged, deferred, retired, superseded, landed, shipped, postponed, withdrawn, abandoned; write "pending"). The flag name `open_conflicts_enabled` may appear. New source and test text avoids the three substrings: no "prefix", "suffix", "fixture", "close", "resolve", no `pytest.fixture`, no `LogCaptureFixture` annotation (`caplog: Any`). The test file is ASCII only: every non-ASCII character is an escape (S2b2 O32).

## 5. Application: may and may not

- **May:** apply section 6's blocks; run the focused command, the preflight, `gen_ad_ledger.py` (then `--check`), `git diff --check`, and the mutation reruns section 7 names if a file differs from the campaign of record.
- **May not:** edit `config/system.yaml`, `ui/`, any `config_models/` file, `runtime.py`, `agentic_dispatch.py`, `open_conflicts.py`, `agent_working_memory.py`, `cognitive_agent.py`, `proactive.py`, `event_log.py`, `observable_state.py`, any `startup/` file, any existing test file, or any file not in section 4. Do not read or write `%LOCALAPPDATA%\ProbOS\data`. Do not arm a flag.
- **Hard stops (to the Architect):** a SEARCH that does not match exactly once (in particular P-RR3, which holds S2b3's `import re`: S2b3 not applied first); a focused test red outside the new file; a premise in the new file red (a reason other than the one asserted: report the case and the reason); a red preflight check; a mutant marked killed that survives; the description over 280 tokens.

## 6. Implementation

### Section 1: the rule (`src/probos/cognitive/retraction_rule.py`, 10 blocks)

S2b3 changes this module first (its P-RR1 to P-RR4). Of those, **P-RR3 below relies on S2b3's P-RR2** (`import re`); no other block's SEARCH holds S2b3 text, and none overlaps an S2b3 hunk (S2b3's docstring bullet sits after "The hold row"; its constants after `_MAX_EVENT_DIGITS`; its functions after `_episode_reason`).

**P-RR1** (module docstring, the summary). SEARCH:

```python
makes with a held entry while the rule is not off. The rule checks that a source is of a counted kind, exists and
is the agent's to read; it does not check that the source supports the claim.
```

REPLACE:

```python
makes with a held entry while the rule is not off. The rule checks that a source is of a counted kind, exists and
is the agent's to read. Whether a counted source supports the claim takes no part in that judgement; the support
reader (below, AD-1427 S4) records in the row whether a counted source's text holds the adopted claim's figures.
```

**P-RR2** (module docstring, the conditions, stated once). SEARCH:

```python
  that measure exceeds ``MAX_ROW_BYTES``, the text of the last source still shown is replaced by ``""``; every
  source keeps its kind and reason. It carries no claim value and no topic. A row that cannot be written is logged
  at WARNING and the outcome stands.
- **The hold row** (AD-1427 S2b2; the same category, event ``HOLD_EVENT``). ``record_hold`` writes it for each
```

REPLACE:

```python
  that measure exceeds ``MAX_ROW_BYTES``, the text of the last source still shown is replaced by ``""``; every
  source keeps its kind and reason. It carries no claim value and no topic. A row that cannot be written is logged
  at WARNING and the outcome stands.
- **The support reader** (AD-1427 S4). ``record`` adds the key ``support`` to the row when ``kept`` is ``other``,
  the judgement looked its sources up (``judged``), at least one source counted, and the caller passes the adopted
  claim's value as a ``str`` (``claim``). ``support`` holds one value per source, in the order of ``sources``: a
  source that did not count, or a counted one whose text could not be prepared, reads ``not_read``; any other
  counted one reads ``support(claim, text)``. A claim's figures (``figures``) are its runs of ASCII digits, each with
  at most one decimal point followed by more digits, read left to right and compared as written: ``3.5`` is not
  ``3.50``, and ``1,234`` reads as ``1`` and ``234``. A claim with no figure reads ``no_figure``; one each of whose
  figures is a figure of the source's text reads ``contains``; any other reads ``lacks``. The text is, for an
  episode, its ``user_input`` and ``reflection``; for a record, the ``content`` that ``RecordsStore.read_entry``
  returned; for an event, the row's ``detail`` and its ``data`` as JSON; the parts joined by a line break. A text
  longer than ``MAX_READ_CHARS`` characters is cut to that many, and the run of digits and points at the end of what
  remains is dropped: a figure that occurs only past the cut, or only in the dropped run, reads as absent, and every
  figure read is a figure of the whole text. The whole text is built before the cut: ``MAX_READ_CHARS`` bounds what
  is kept and scanned, not what is built. The text comes from the lookup ``judge`` makes and is kept on the verdict
  in memory; the support reader writes it to no row and no log line. ``support`` changes no judgement, no outcome
  and no answer to the agent, in either mode. A text that cannot be prepared is logged at WARNING with the source's
  kind and the exception's class; a failure to compute ``support`` is logged at WARNING with the conflict's id and
  the exception's class, and the row is written without ``support``. Neither line carries the exception's message
  or traceback.
- **The hold row** (AD-1427 S2b2; the same category, event ``HOLD_EVENT``). ``record_hold`` writes it for each
```

**P-RR3** (import; the SEARCH holds S2b3 P-RR2's `import re`). SEARCH:

```python
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
```

REPLACE:

```python
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
```

**P-RR4** (constants). SEARCH:

```python
MAX_ROW_BYTES = 3_840  # the governed query keeps a row whole up to 4,096 bytes (event_log.py:36); 256 for the log's columns
NOTEBOOKS_DIR = "notebooks"  # RecordsStore.write_notebook writes notebooks/{callsign}/{topic_slug}.md
```

REPLACE:

```python
MAX_ROW_BYTES = 3_840  # the governed query keeps a row whole up to 4,096 bytes (event_log.py:36); 256 for the log's columns
MAX_READ_CHARS = 65_536  # AD-1427 S4: the characters of a counted source's text the support reader reads (docstring)
_FIGURE = re.compile(r"[0-9]+(?:\.[0-9]+)?")  # AD-1427 S4: one figure (docstring, "The support reader")
NOTEBOOKS_DIR = "notebooks"  # RecordsStore.write_notebook writes notebooks/{callsign}/{topic_slug}.md
```

**P-RR5** (the enum and the verdict's field). SEARCH:

```python
    LOOKUP_FAILED = "lookup_failed"
    NOT_JUDGED = "not_judged"


@dataclass(frozen=True)
class SourceVerdict:
    """One source as given, its kind and the reason it counts or does not."""

    source_id: str
    kind: SourceKind
    reason: Reason
```

REPLACE:

```python
    LOOKUP_FAILED = "lookup_failed"
    NOT_JUDGED = "not_judged"


class Support(StrEnum):
    """AD-1427 S4: what the support reader records for one source (the module docstring's "The support reader")."""

    CONTAINS = "contains"
    LACKS = "lacks"
    NO_FIGURE = "no_figure"
    NOT_READ = "not_read"


@dataclass(frozen=True)
class SourceVerdict:
    """One source as given, its kind and the reason it counts or does not. ``text`` is a counted source's text for the
    support reader, None when that text could not be prepared, "" for any other source; it takes no part in equality
    or ``repr``, and ``record`` does not write it."""

    source_id: str
    kind: SourceKind
    reason: Reason
    text: str | None = field(default="", compare=False, repr=False)
```

**P-RR6** (the reader's functions, after `not_judged`). SEARCH:

```python
def not_judged(source_ids: Iterable[str]) -> Judgement:
    """A judgement that looked nothing up: each source with its kind and ``NOT_JUDGED``."""
    return Judgement(
        tuple(SourceVerdict(source_id, classify(source_id)[0], Reason.NOT_JUDGED) for source_id in source_ids),
        judged=False,
    )
```

REPLACE:

```python
def not_judged(source_ids: Iterable[str]) -> Judgement:
    """A judgement that looked nothing up: each source with its kind and ``NOT_JUDGED``."""
    return Judgement(
        tuple(SourceVerdict(source_id, classify(source_id)[0], Reason.NOT_JUDGED) for source_id in source_ids),
        judged=False,
    )


def figures(text: str) -> frozenset[str]:
    """AD-1427 S4: the figures of ``text`` as written (the module docstring's "The support reader"); none for a value
    that is not a ``str``."""
    return frozenset(_FIGURE.findall(text)) if type(text) is str else frozenset()


def support(claim: str, text: str) -> Support:
    """AD-1427 S4: ``NO_FIGURE`` when ``claim`` has no figure; ``CONTAINS`` when each of its figures is a figure of
    ``text``; ``LACKS`` otherwise. A value that is not a ``str`` has no figure."""
    wanted = figures(claim)
    if not wanted:
        return Support.NO_FIGURE
    return Support.CONTAINS if wanted <= figures(text) else Support.LACKS


def _joined(*parts: Any) -> str:
    """The ``str`` parts joined by a line break (a part of any other type is left out). A text longer than
    ``MAX_READ_CHARS`` is cut to that many characters and the run of digits and points it then ends in is dropped, so
    no figure the cut shortened is read (the module docstring's "The support reader")."""
    text = "\n".join(part for part in parts if type(part) is str)
    return text if len(text) <= MAX_READ_CHARS else text[:MAX_READ_CHARS].rstrip("0123456789.")


def _text_of(kind: SourceKind, make: Callable[[Any], str], value: Any) -> str | None:
    """AD-1427 S4: ``make(value)``, a counted source's text for the support reader; None when ``make`` raises, with one
    WARNING that names the source's kind and the exception's class only (no message, no traceback)."""
    try:
        return make(value)
    except Exception as error:
        logger.warning(
            "AD-1427: the support reader could not prepare the text of a counted %s source (%s)",
            kind.value, type(error).__name__[:64],
        )
        return None


def _record_text(entry: Mapping[str, Any]) -> str:
    """AD-1427 S4: a record's text for the support reader: the ``content`` that ``read_entry`` returned."""
    return _joined(entry.get("content"))


def _episode_text(episode: Any) -> str:
    """AD-1427 S4: an episode's text for the support reader: its ``user_input`` and ``reflection``."""
    return _joined(getattr(episode, "user_input", None), getattr(episode, "reflection", None))


def _event_text(row: Mapping[str, Any]) -> str:
    """AD-1427 S4: an event row's text for the support reader: its ``detail`` and its ``data`` as JSON (sorted keys,
    no ASCII escaping); data that cannot be written as JSON is left out."""
    data = row.get("data")
    try:
        shown = None if data is None else json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)
    except (TypeError, ValueError):
        shown = None
    return _joined(row.get("detail"), shown)
```

**P-RR7** (`judge`). SEARCH:

```python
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
```

REPLACE:

```python
    async def judge(self, agent_id: str, own_ids: Iterable[str], source_ids: Iterable[str]) -> Judgement:
        """Each source's verdict, in the order given. ``own_ids`` are the ids the agent's episodes may carry. A counted
        source's verdict carries its text (the module docstring's "The support reader")."""
        own = frozenset(item for item in own_ids if isinstance(item, str) and item)
        classified = [(source_id, *classify(source_id)) for source_id in source_ids]
        found = await self._fetch_episodes([body for _, kind, body in classified if kind is SourceKind.EPISODE and body])
        verdicts: list[SourceVerdict] = []
        for source_id, kind, body in classified:
            reason, text = await self._reason(agent_id, own, kind, body, found)
            verdicts.append(SourceVerdict(source_id, kind, reason, text))
        return Judgement(tuple(verdicts))
```

**P-RR8** (`_reason`). SEARCH:

```python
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
```

REPLACE:

```python
    async def _reason(
        self, agent_id: str, own: frozenset[str], kind: SourceKind, body: str, found: Mapping[str, Any] | None,
    ) -> tuple[Reason, str | None]:
        """The source's reason, and its text when the reason is ``COUNTED`` (None if it could not be prepared; ""
        for any other reason)."""
        if kind is SourceKind.UNCLASSIFIED:
            return Reason.UNCLASSIFIED, ""
        if not body:
            return Reason.MALFORMED, ""
        if kind is SourceKind.EPISODE:
            if self._episodes is None:
                return Reason.LOOKUP_UNAVAILABLE, ""
            if found is None:
                return Reason.LOOKUP_FAILED, ""
            episode = found.get(body)
            if episode is None:
                return Reason.NOT_FOUND, ""
            try:
                reason = _episode_reason(episode, own, self.captain_counts)
            except Exception:
                logger.warning("AD-1427: episode %s could not be judged", body[:MAX_LOGGED_ID_CHARS], exc_info=True)
                return Reason.LOOKUP_FAILED, ""
            return reason, _text_of(kind, _episode_text, episode) if reason is Reason.COUNTED else ""
        if kind is SourceKind.RECORD:
            return await self._record_reason(agent_id, body)
        return await self._event_reason(body)
```

**P-RR9** (`_record_reason`). SEARCH:

```python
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
```

REPLACE:

```python
    async def _record_reason(self, agent_id: str, body: str) -> tuple[Reason, str | None]:
        if self._records is None:
            return Reason.LOOKUP_UNAVAILABLE, ""
        path = body.replace("\\", "/")
        if path.startswith("/") or ":" in path:
            return Reason.NOT_FOUND, ""
        try:
            root = Path(os.path.realpath(self._records.repo_path))
        except Exception:
            logger.warning("AD-1427: the records tree could not be located for a settlement", exc_info=True)
            return Reason.LOOKUP_FAILED, ""
        try:
            target = Path(os.path.realpath(root / path))  # links followed; on Windows case, trailing dots, 8.3 names folded
        except (OSError, RuntimeError, ValueError):  # a name the filesystem refuses (a NUL), a link loop
            return Reason.NOT_FOUND, ""
        if not target.is_relative_to(root) or not target.is_file():
            return Reason.NOT_FOUND, ""
        canonical = target.relative_to(root).as_posix()
        try:
            in_notebooks = _in_notebooks(target, root)
        except OSError:
            logger.warning(
                "AD-1427: whether record %s is a notebook could not be read for a settlement",
                canonical[:MAX_LOGGED_ID_CHARS], exc_info=True,
            )
            return Reason.LOOKUP_FAILED, ""
        if in_notebooks:
            return Reason.NOTEBOOK, ""
        reader_id, department = self._reader_for(agent_id)
        try:
            entry = await self._records.read_entry(canonical, reader_id, department)
        except Exception:
            logger.warning("AD-1427: record %s could not be read for a settlement", canonical[:MAX_LOGGED_ID_CHARS], exc_info=True)
            return Reason.LOOKUP_FAILED, ""
        frontmatter = entry.get("frontmatter") if type(entry) is dict else None
        if not isinstance(frontmatter, dict) or not record_is_readable(
            frontmatter, scope="fleet", reader_id=reader_id, reader_department=department,
        ):
            return Reason.NOT_FOUND, ""
        return Reason.COUNTED, _text_of(SourceKind.RECORD, _record_text, entry)
```

**P-RR10** (`_event_reason` and `record`). SEARCH:

```python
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
```

REPLACE:

```python
    async def _event_reason(self, body: str) -> tuple[Reason, str | None]:
        if self._event_log is None:
            return Reason.LOOKUP_UNAVAILABLE, ""
        if not (body.isascii() and body.isdigit()) or len(body) > _MAX_EVENT_DIGITS:
            return Reason.MALFORMED, ""
        try:
            rows = await self._event_log.get_event_chain(int(body), max_depth=1)
        except Exception:
            logger.warning("AD-1427: event %s could not be read for a settlement", body, exc_info=True)
            return Reason.LOOKUP_FAILED, ""
        if not rows:
            return Reason.NOT_FOUND, ""
        if rows[-1].get("category") == SETTLEMENT_CATEGORY:
            return Reason.SETTLEMENT_ROW, ""
        return Reason.COUNTED, _text_of(SourceKind.EVENT, _event_text, rows[-1])

    async def record(
        self, *, agent_id: str, conflict_id: str, kept: str, outcome: str, judgement: Judgement, claim: str | None = None,
    ) -> bool:
        """Write the settlement row (the module docstring's "The row" and "The support reader"). True when the EventLog
        returned a row id. ``claim`` is the adopted claim's value; without it the support reader reads nothing."""
        if self._event_log is None:
            return False
        sources = [
            [verdict.source_id[:MAX_LOGGED_ID_CHARS], verdict.kind.value, verdict.reason.value]
            for verdict in judgement.verdicts
        ]
        data: dict[str, Any] = {
            "conflict_id": conflict_id,
            "mode": self.mode,
            "kept": kept,
            "outcome": outcome,
            "judgement": judgement.label,
            "counted": judgement.counted,
            "sources": sources,
        }
        if kept == "other" and judgement.judged and judgement.counted and type(claim) is str:
            try:
                data["support"] = [
                    support(claim, verdict.text).value
                    if verdict.reason is Reason.COUNTED and type(verdict.text) is str else Support.NOT_READ.value
                    for verdict in judgement.verdicts
                ]
            except Exception as error:
                logger.warning(
                    "AD-1427: the support of the sources for %s was not read (%s); the row is written without it",
                    conflict_id[:64], type(error).__name__[:64],
                )
        detail = f"{outcome} {kept} {judgement.label} {judgement.counted}/{len(judgement.verdicts)}"
```

### Section 2: the tool (`src/probos/tools/belief_conflicts_tool.py`, 2 blocks; S2b3 does not touch this file)

**P-BC1** (description, `:313`). SEARCH:

```python
            "not exist or is not yours to read does not count, and whether a source supports the claim is not checked."
```

REPLACE:

```python
            "not exist or is not yours to read does not count, and whether a source supports the claim is not judged."
```

**P-BC2** (`_settle`, the settled branch, `:488-490`). SEARCH:

```python
        logged = await self._rule.record(
            agent_id=agent_id, conflict_id=cid, kept=side.value, outcome="settled", judgement=judgement,
        )
```

REPLACE:

```python
        logged = await self._rule.record(
            agent_id=agent_id, conflict_id=cid, kept=side.value, outcome="settled", judgement=judgement,
            claim=entry.other.value,  # AD-1427 S4: the support reader (retraction_rule's docstring)
        )
```

### Section 3: the tests (`tests/test_ad1427_s4_support_reader.py`, new file, full text; ASCII only)

```python
"""AD-1427 S4 (#2075): the support reader. A settlement row that adopts the other claim records, for each counted
source, whether its text holds every figure of that claim. The conditions are stated once, in the module docstring of
``probos.cognitive.retraction_rule`` ("The support reader")."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
import yaml

import probos.cognitive.retraction_rule as retraction_rule
from probos.cognitive.open_conflicts import ConflictState
from probos.cognitive.retraction_rule import (
    MAX_LOGGED_ID_CHARS,
    MAX_READ_CHARS,
    SETTLEMENT_CATEGORY,
    SETTLEMENT_EVENT,
    Judgement,
    Reason,
    RetractionRule,
    SourceKind,
    SourceVerdict,
    Support,
    figures,
    support,
)
from probos.protocols import EventLogQuerySpec
from probos.substrate.event_log import EventLog, bounded_json_payload
from probos.tools.belief_conflicts_tool import TOOL_ID, BeliefConflictsTool, register_belief_conflicts_tool
from probos.tools.registry import ToolRegistry
from probos.types import AnchorFrame, Episode
from tests.test_ad1427_s2b1_settle_and_retraction_rule import (
    BONES,
    BONES_UUID,
    CTX,
    MANUAL,
    PEER,
    _TOKEN_LIKE,
    _WORST,
    _bare,
    _stores,
)
from tests.test_ad1427_s2b2_hold_and_list_actions import _hold

FLOW = "manuals/flow-38.md"
LONG = "manuals/long-log.md"
SECRET = "SECRET-TEXT-1427"
BASE_KEYS = {"conflict_id", "mode", "kept", "outcome", "judgement", "counted", "sources"}
DUTY = {"channel": "duty_report", "trigger_type": "duty_cycle"}
FIGURE_EPISODE = Episode(
    id="ep-figure", timestamp=1_000.0, user_input="flow read at the panel", reflection="38 litres a minute",
    agent_ids=[BONES_UUID], source="direct", anchors=AnchorFrame(**DUTY),
)
TOLD_EPISODE = Episode(
    id="ep-told", timestamp=1_000.0, user_input="told 38 litres a minute", reflection="",
    agent_ids=[BONES_UUID], source="secondhand", anchors=AnchorFrame(**DUTY),
)


def _note(root: Path, path: str, body: str) -> None:
    """A ship record by Scotty that Bones may read (as S2b1's ``_record``), with ``body`` as its content."""
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    front = {"author": "Scotty", "classification": "ship", "status": "draft", "department": "engineering"}
    target.write_text(f"---\n{yaml.dump(front, sort_keys=False)}---\n\n{body}", encoding="utf-8")


def _logged_rule(log: EventLog, mode: str = "shadow") -> RetractionRule:
    return RetractionRule(mode=mode, captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log)


# --- T1, T2: figures and support (rule e) -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", set()),
        ("38 litres a minute", {"38"}),
        ("3.5 hours", {"3.5"}),
        ("3.50 hours", {"3.50"}),
        ("1,234 metres", {"1", "234"}),
        ("flow 112", {"112"}),
        ("v2.0.1", {"2.0", "1"}),
        ("2026-11-28", {"2026", "11", "28"}),
        ("-5 degrees", {"5"}),
        ("3. then .5", {"3", "5"}),
        ("\U00000663\U00000668 and \U0000FF13\U0000FF18", set()),
        ("\ud800 7", {"7"}),
        ("9" * 20_000, {"9" * 20_000}),
    ],
    ids=["empty", "integer", "decimal", "decimal-as-written", "separator", "no-inner-match", "version", "date",
         "sign", "lone-points", "non-ascii-digits", "lone-surrogate", "long-run"],
)
def test_figures_are_runs_of_ascii_digits_read_as_written(text: str, expected: set[str]) -> None:
    assert figures(text) == frozenset(expected)


@pytest.mark.parametrize("value", [None, 38, b"38", ["38"]], ids=["none", "int", "bytes", "list"])
def test_a_value_that_is_not_text_has_no_figure(value: Any) -> None:
    assert figures(value) == frozenset()
    assert support(value, "38") is Support.NO_FIGURE
    assert support("38", value) is Support.LACKS


@pytest.mark.parametrize(
    ("claim", "text", "expected"),
    [
        ("38 litres a minute", "flow 38 litres", Support.CONTAINS),
        ("38 litres a minute", "flow 138 litres", Support.LACKS),
        ("38 litres a minute", "flow 3.8 litres", Support.LACKS),
        ("3.5 hours", "3.50 hours", Support.LACKS),
        ("12 then 7", "7, and later 12", Support.CONTAINS),
        ("12 then 7", "12 alone", Support.LACKS),
        ("38", "", Support.LACKS),
        ("no figure here", "38", Support.NO_FIGURE),
        ("", "38", Support.NO_FIGURE),
        ("38 and 38", "38", Support.CONTAINS),
    ],
    ids=["contains", "inside-a-longer-run", "split-by-a-point", "as-written", "every-figure", "one-of-two",
         "empty-text", "no-figure", "empty-claim", "repeated"],
)
def test_support_needs_every_figure_of_the_claim_in_the_text(claim: str, text: str, expected: Support) -> None:
    assert support(claim, text) is expected


# --- T3: the text each verdict carries, on real stores (rule h) ----------------------------------------------------


async def test_judge_gives_each_counted_source_its_text_and_every_other_source_none(tmp_path: Path) -> None:
    async with _stores(tmp_path, episodes=(FIGURE_EPISODE, TOLD_EPISODE)) as s:
        root = tmp_path / "records"
        _note(root, FLOW, "measured flow: 38 litres a minute")
        _note(root, LONG, "7 " * 40_000)
        row_id = await s.log.log("engineering", "flow_reading", BONES, detail="flow reading", data={"litres_a_minute": 38})
        rule = s.rule("shadow")
        assert await rule.record_hold(agent_id=BONES, conflict_id="c" * 12, outcome="added", own_sources=0, other_sources=0)
        (hold_row,) = await s.rows()
        judgement = await rule.judge(BONES, (BONES, BONES_UUID), [
            f"record:{FLOW}", f"record:{PEER}", "episode:ep-figure", "episode:ep-told", f"event:{row_id}",
            f"event:{hold_row['id']}", "record:missing.md", f"record:{LONG}", "unclassified text",
        ])
    reasons = [verdict.reason for verdict in judgement.verdicts]
    texts = [verdict.text for verdict in judgement.verdicts]
    assert reasons == [  # premise: each source reads as S2b1 judges it
        Reason.COUNTED, Reason.NOTEBOOK, Reason.COUNTED, Reason.SECONDHAND, Reason.COUNTED, Reason.SETTLEMENT_ROW,
        Reason.NOT_FOUND, Reason.COUNTED, Reason.UNCLASSIFIED,
    ]
    assert texts[0].endswith("measured flow: 38 litres a minute")
    assert texts[2] == "flow read at the panel\n38 litres a minute"
    assert texts[4] == 'flow reading\n{"litres_a_minute": 38}'
    assert len(texts[7]) == MAX_READ_CHARS and set(texts[7].split()) == {"7"}  # the cut ends on a space: no run dropped
    assert [texts[n] for n in (1, 3, 5, 6, 8)] == [""] * 5


def test_a_verdict_text_takes_no_part_in_equality_or_repr() -> None:
    with_text = SourceVerdict("record:a.md", SourceKind.RECORD, Reason.COUNTED, SECRET)
    assert with_text == SourceVerdict("record:a.md", SourceKind.RECORD, Reason.COUNTED)
    assert SECRET not in repr(with_text) and SECRET not in repr(Judgement((with_text,)))


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        ({"detail": "flow 38", "data": None}, "flow 38"),
        ({"detail": None, "data": {"b": 2, "a": "\U0001F4A1"}}, '{"a": "\U0001F4A1", "b": 2}'),
        ({"detail": 38, "data": "38 as text"}, '"38 as text"'),
        ({"detail": "x", "data": {1: "a", "b": 2}}, "x"),
        ({}, ""),
        ({"detail": "x" * (MAX_READ_CHARS + 10)}, "x" * MAX_READ_CHARS),
    ],
    ids=["detail-only", "data-sorted", "non-str-detail", "unsortable-data", "empty", "long"],
)
def test_an_event_row_text_is_its_detail_and_data_as_json_within_the_bound(row: dict[Any, Any], expected: str) -> None:
    assert retraction_rule._event_text(row) == expected


@pytest.mark.parametrize(
    ("episode", "expected"),
    [
        (SimpleNamespace(user_input="a", reflection="b"), "a\nb"),
        (SimpleNamespace(user_input="a", reflection=None), "a"),
        (SimpleNamespace(user_input=None, reflection=38), ""),
        (SimpleNamespace(), ""),
        (SimpleNamespace(user_input="\ud800", reflection=""), "\ud800\n"),
        (SimpleNamespace(user_input="y" * (MAX_READ_CHARS + 1), reflection="38"), "y" * MAX_READ_CHARS),
    ],
    ids=["both", "no-reflection", "non-str", "no-fields", "lone-surrogate", "long"],
)
def test_an_episode_text_is_its_input_and_reflection_within_the_bound(episode: Any, expected: str) -> None:
    assert retraction_rule._episode_text(episode) == expected


N = MAX_READ_CHARS


@pytest.mark.parametrize(
    ("parts", "expected"),
    [
        (("",), ""),
        ((None, 38, b"7"), ""),
        (("a" * (N - 2) + "38",), "a" * (N - 2) + "38"),
        (("a" * (N - 2) + "380",), "a" * (N - 2)),
        (("a" * (N - 2) + "3.", "50"), "a" * (N - 2)),
        (("a" * (N - 1) + ".5",), "a" * (N - 1)),
        (("9" * (N + 1),), ""),
        (("a" * (N - 3) + "38 end",), "a" * (N - 3) + "38 "),
        (("x" * N, "38"), "x" * N),
    ],
    ids=["empty", "not-text", "at-the-bound", "cut-in-a-run", "cut-after-a-point", "point-at-the-cut", "all-digits",
         "figure-before-the-cut", "figure-past-the-cut"],
)
def test_a_cut_text_drops_the_run_of_digits_and_points_it_ends_in(parts: tuple[Any, ...], expected: str) -> None:
    assert retraction_rule._joined(*parts) == expected


# (case, the whole text, the claim, the support read). The as-built cut, which kept the run, read "contains" in the
# four cases marked *: it kept 3.5 of 3.50, 3 of 3.50, 123 of a 20-digit run, and 38 that ends exactly at the cut.
CUTS = [
    ("well-inside", "flow 38 " + "a" * N, "38", "contains"),
    ("past-the-cut", "a" * N + " 38 end", "38", "lacks"),  # the stated limit: a figure past the cut is absent
    ("one-short", "a" * (N - 3) + "3.50 end", "3.5", "lacks"),  # * the whole text says 3.50
    ("after-the-point", "a" * (N - 2) + "3.50 end", "3", "lacks"),  # * the whole text says 3.50
    ("inside-a-run", "a" * (N - 3) + "12345678901234567890 end", "123", "lacks"),  # * the whole text has no 123
    ("ends-at-the-cut", "a" * (N - 2) + "38 end", "38", "lacks"),  # * the stated loss: a complete figure in the run
]


@pytest.mark.parametrize("mode", ["shadow", "enforce"])
async def test_a_figure_the_read_bound_reaches_is_not_read_as_a_shorter_figure(tmp_path: Path, mode: str) -> None:
    episodes = tuple(
        Episode(
            id=f"ep-cut-{n}", timestamp=1_000.0, user_input=whole, reflection=None, agent_ids=[BONES_UUID],
            source="direct", anchors=AnchorFrame(**DUTY),
        )
        for n, (_, whole, _, _) in enumerate(CUTS)
    )
    async with _stores(tmp_path, episodes=episodes) as s:
        rule = s.rule(mode)
        for n, (_, whole, claim, _) in enumerate(CUTS):
            _note(tmp_path / "records", f"manuals/cut-{n}.md", whole)
            row_id = await s.log.log("engineering", "flow_reading", BONES, detail=whole)
            judgement = await rule.judge(
                BONES, (BONES, BONES_UUID), [f"episode:ep-cut-{n}", f"record:manuals/cut-{n}.md", f"event:{row_id}"],
            )
            assert [verdict.reason for verdict in judgement.verdicts] == [Reason.COUNTED] * 3  # premise
            for verdict in judgement.verdicts:  # premise: each store hands back the whole text, then the cut applies
                assert type(verdict.text) is str and whole.startswith(verdict.text) and len(verdict.text) > N - 4
            assert await rule.record(
                agent_id=BONES, conflict_id=f"cut-{n}", kept="other", outcome="settled", judgement=judgement,
                claim=claim,
            )
        rows = [item for item in await s.rows() if item["event"] == SETTLEMENT_EVENT]
    assert [row["data"]["conflict_id"] for row in rows] == [f"cut-{n}" for n in range(len(CUTS))]
    assert {case: row["data"]["support"] for (case, *_), row in zip(CUTS, rows, strict=True)} == {
        case: [expected] * 3 for case, _, _, expected in CUTS
    }
    assert [row["data"]["mode"] for row in rows] == [mode] * len(CUTS)


# --- T4, T5: through the registered tool on real stores (rules h, k) ------------------------------------------------


@pytest.mark.parametrize("mode", ["shadow", "enforce"])
async def test_a_settlement_adopting_the_other_claim_records_the_support_of_each_source(tmp_path: Path, mode: str) -> None:
    async with _stores(tmp_path, episodes=(FIGURE_EPISODE,)) as s:
        _note(tmp_path / "records", FLOW, "measured flow: 38 litres a minute")
        row_id = await s.log.log("engineering", "flow_reading", BONES, detail="flow reading", data={"litres_a_minute": 38})
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule(mode))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=[f"record:{FLOW}"]))  # own "42 litres a minute", other "38 litres a minute"
        cid = held.metadata["conflict_id"]
        cited = [f"record:{FLOW}", f"record:{MANUAL}", f"record:{PEER}", f"event:{row_id}", "episode:ep-figure"]
        settled = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": cited})
        (row,) = [item for item in await s.rows() if item["event"] == SETTLEMENT_EVENT]
        entry = s.bones.working_memory.held_conflicts.get(cid)
    assert settled.error is None
    assert settled.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 5."  # as before
    assert [source[2] for source in row["data"]["sources"]] == ["counted", "counted", "notebook", "counted", "counted"]
    assert row["data"]["support"] == ["contains", "lacks", "not_read", "contains", "contains"]
    assert row["detail"] == "settled other counted 4/5" and set(row["data"]) == BASE_KEYS | {"support"}
    assert entry.state is ConflictState.SETTLED


async def test_no_support_is_recorded_when_nothing_counts_or_the_agent_keeps_its_claim(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        _note(tmp_path / "records", FLOW, "measured flow: 38 litres a minute")
        divergence = s.hold()  # S2a's entry; its other claim, "notebook entry of Reyes", holds no figure
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        first = (await call(_hold(topic="coolant flow"))).metadata["conflict_id"]
        second = (await call(_hold(topic="coolant pressure"))).metadata["conflict_id"]
        refused = await call({"action": "settle", "conflict_id": first, "kept": "other", "sources": [f"record:{PEER}"]})
        kept_own = await call({"action": "settle", "conflict_id": first, "kept": "own", "sources": [f"record:{FLOW}"]})
        on_divergence = await call(
            {"action": "settle", "conflict_id": divergence, "kept": "other", "sources": [f"record:{FLOW}"]},
        )
        shadow = BeliefConflictsTool(agents=s.agents, rule=s.rule("shadow"))
        unsourced = await shadow.invoke({"action": "settle", "conflict_id": second, "kept": "other", "sources": []}, CTX)
        rows = [item for item in await s.rows() if item["event"] == SETTLEMENT_EVENT]
    assert refused.error is not None and kept_own.error is None and on_divergence.error is None and unsourced.error is None
    assert [(r["data"]["mode"], r["data"]["outcome"], r["data"]["kept"]) for r in rows] == [
        ("enforce", "refused", "other"), ("enforce", "settled", "own"), ("enforce", "settled", "other"),
        ("shadow", "settled", "other"),
    ]
    assert [set(rows[n]["data"]) for n in (0, 1, 3)] == [BASE_KEYS] * 3
    assert rows[2]["data"]["support"] == ["no_figure"]


# --- T6 to T9: the row (rules e, f, g, o) and failure --------------------------------------------------------------


@pytest.mark.parametrize(
    ("kept", "judged", "claim", "expected"),
    [
        ("other", True, "38 litres", ["contains"]),
        ("other", True, "", ["no_figure"]),
        ("other", True, None, None),
        ("other", True, 38, None),
        ("other", True, b"38", None),
        ("own", True, "38 litres", None),
        ("other", False, "38 litres", None),
    ],
    ids=["text", "empty", "none", "int", "bytes", "own", "not-judged"],
)
async def test_the_row_reads_support_only_for_the_other_claim_given_as_text(
    tmp_path: Path, kept: str, judged: bool, claim: Any, expected: list[str] | None,
) -> None:
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        verdict = SourceVerdict("record:a.md", SourceKind.RECORD, Reason.COUNTED, "flow 38")
        assert await _logged_rule(log).record(
            agent_id=BONES, conflict_id="c" * 12, kept=kept, outcome="settled",
            judgement=Judgement((verdict,), judged=judged), claim=claim,
        )
        (row,) = await log.query(category=SETTLEMENT_CATEGORY)
    finally:
        await log.stop()
    assert row["data"].get("support") == expected


@pytest.mark.parametrize(
    ("text", "shown"), [("x" * 300, 16), (_WORST * 40, 10), (_TOKEN_LIKE, 13)], ids=["ascii", "worst", "token-like"],
)
async def test_a_row_with_support_reaches_the_governed_query_whole_and_carries_no_source_text(
    tmp_path: Path, text: str, shown: int,
) -> None:
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        verdicts = tuple(
            SourceVerdict(f"record:{n:02d}" + text, SourceKind.RECORD, Reason.COUNTED, f"{SECRET} flow 38")
            for n in range(16)
        )
        assert await _logged_rule(log).record(
            agent_id=BONES, conflict_id="a" * 64, kept="other", outcome="settled", judgement=Judgement(verdicts),
            claim="38 litres a minute",
        )
        now = datetime.now(timezone.utc)
        batch = await log.query_governed(EventLogQuerySpec(  # what event_log_query hands an agent
            start_time=now - timedelta(hours=1), end_time=now + timedelta(minutes=1), category=SETTLEMENT_CATEGORY,
            event=SETTLEMENT_EVENT, correlation_id=None, agent_id=None, limit=10, order="oldest_first", aggregate="none"))
    finally:
        await log.stop()
    (row,) = batch.rows
    data = json.loads(json.dumps(row.data))
    assert batch.truncated is False and "_truncated" not in data
    assert set(data) == BASE_KEYS | {"support"} and data["support"] == ["contains"] * 16
    assert [source[1:] for source in data["sources"]] == [["record", "counted"]] * 16
    assert SECRET not in json.dumps(data) and SECRET not in row.detail
    given = [verdict.source_id[:MAX_LOGGED_ID_CHARS] for verdict in verdicts]
    texts = [source[0] for source in data["sources"]]
    kept = sum(1 for item in texts if item)
    assert texts == [bounded_json_payload(item)[0] for item in given][:kept] + [""] * (16 - kept)
    assert kept == shown  # measured (section 18, R4): the key costs token-like one shown text, 14 without it


async def test_sixteen_counted_sources_at_the_read_bound_each_get_their_support(tmp_path: Path) -> None:
    claim = " ".join(str(n) for n in range(80))
    every = ((claim + " ") * 400)[:MAX_READ_CHARS]
    short_of_one = ((" ".join(str(n) for n in range(79)) + " ") * 400)[:MAX_READ_CHARS]
    texts = [every] * 15 + [short_of_one]
    assert all(len(item) == MAX_READ_CHARS for item in texts)  # premise
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        verdicts = tuple(
            SourceVerdict(f"record:{n:02d}.md", SourceKind.RECORD, Reason.COUNTED, item) for n, item in enumerate(texts)
        )
        assert await _logged_rule(log, "enforce").record(
            agent_id=BONES, conflict_id="b" * 12, kept="other", outcome="settled", judgement=Judgement(verdicts),
            claim=claim,
        )
        (row,) = await log.query(category=SETTLEMENT_CATEGORY)
    finally:
        await log.stop()
    assert row["data"]["support"] == ["contains"] * 15 + ["lacks"]


async def test_a_support_reader_that_raises_leaves_the_row_written_without_support(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    def broken(claim: Any, text: Any) -> Support:
        raise RuntimeError(f"{SECRET} {text}")  # an exception that carries source text

    monkeypatch.setattr(retraction_rule, "support", broken)
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        verdict = SourceVerdict("record:a.md", SourceKind.RECORD, Reason.COUNTED, "flow 38")
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.retraction_rule"):
            written = await _logged_rule(log).record(
                agent_id=BONES, conflict_id="d" * 12, kept="other", outcome="settled",
                judgement=Judgement((verdict,)), claim="38",
            )
        (row,) = await log.query(category=SETTLEMENT_CATEGORY)
    finally:
        await log.stop()
    assert written is True and set(row["data"]) == BASE_KEYS and row["data"]["judgement"] == "counted"
    (warned,) = [record for record in caplog.records if "support" in record.getMessage()]
    shown = logging.Formatter().format(warned)  # the message with any traceback the record carries
    assert warned.exc_info is None and warned.stack_info is None and "RuntimeError" in shown
    assert SECRET not in shown and "flow 38" not in shown


@pytest.mark.parametrize("mode", ["shadow", "enforce"])
@pytest.mark.parametrize(
    ("broken", "kind", "at"),
    [("_record_text", "record", 0), ("_event_text", "event", 1), ("_episode_text", "episode", 2)],
    ids=["record", "event", "episode"],
)
async def test_a_text_that_cannot_be_prepared_reads_not_read_and_changes_nothing_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, broken: str, kind: str, at: int, mode: str,
) -> None:
    def raising(value: Any) -> str:
        raise RuntimeError(f"{SECRET} 38")  # an exception that carries source text

    async with _stores(tmp_path, episodes=(FIGURE_EPISODE,)) as s:
        _note(tmp_path / "records", FLOW, "measured flow: 38 litres a minute")
        row_id = await s.log.log("engineering", "flow_reading", BONES, detail="flow reading", data={"litres_a_minute": 38})
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule(mode))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        cid = (await call(_hold(other_sources=[f"record:{FLOW}"]))).metadata["conflict_id"]
        monkeypatch.setattr(retraction_rule, broken, raising)
        cited = [f"record:{FLOW}", f"event:{row_id}", "episode:ep-figure"]
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.retraction_rule"):
            settled = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": cited})
        (row,) = [item for item in await s.rows() if item["event"] == SETTLEMENT_EVENT]
        entry = s.bones.working_memory.held_conflicts.get(cid)
    expected = ["contains"] * 3
    expected[at] = "not_read"
    assert settled.error is None  # as the base: its judge prepared no text
    assert settled.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 3."
    assert {key: settled.metadata[key] for key in ("conflict_id", "kept", "sources")} == {
        "conflict_id": cid, "kept": "other", "sources": 3,
    }
    assert entry.state is ConflictState.SETTLED
    assert row["detail"] == "settled other counted 3/3" and row["data"]["judgement"] == "counted"
    assert [source[2] for source in row["data"]["sources"]] == ["counted"] * 3
    assert row["data"]["support"] == expected  # the other sources keep their reading
    (warned,) = [record for record in caplog.records if record.name == "probos.cognitive.retraction_rule"]
    shown = logging.Formatter().format(warned)
    assert f"counted {kind} source (RuntimeError)" in shown and warned.exc_info is None and warned.stack_info is None
    assert SECRET not in shown


# --- T10: the surface an LLM agent reads ---------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["off", "shadow", "enforce"])
@pytest.mark.parametrize("captain", [False, True])
def test_the_description_says_support_is_not_judged_within_its_pin(mode: str, captain: bool) -> None:
    text = BeliefConflictsTool(agents=MagicMock(), rule=_bare(mode, captain=captain)).description
    assert "whether a source supports the claim is not judged." in text and "is not checked" not in text
    assert len(text) / 4 <= 280
```

*Collected (O12):* 17 test functions (`test_figures_...` 13 cases, `test_a_value_...` 4, `test_support_...` 10, T3 1, the verdict test 1, the event-text test 6, the episode-text test 6, the cut test 9, the boundary test 2, T4 2, T5 1, the claim-type test 7, the governed-query test 3, the bound test 1, the failure test (T8) 1, the preparation test 6, T10 6): 79 cases. The file is 495 lines (O17; 380 before).

### Section 4: trackers (P-T1, P-T2)

Each SEARCH is the heading and its blank line; each REPLACE keeps it, so this entry lands above S2b3's (whose P-T1 and P-T2 use the same SEARCH).

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`; the counts are the oracle's, R1):

```markdown
# ProbOS Progress

**AD-1427 S4 (YYYY-MM-DD), #2075 -- settlement rows record whether each counted source holds the adopted claim's figures, behind the settings that are off.**
- **Change.** When a held belief conflict is settled in favour of the other claim and a cited source counts, the settlement row also carries `support`: per source, `contains`, `lacks`, `no_figure` (the claim holds no figure) or `not_read` (the source did not count). It reads the text the retraction rule's lookup already returned and changes no judgement, outcome or answer. `cognitive/retraction_rule.py` gains `Support`, `figures`, `support` and `MAX_READ_CHARS`; the tool passes the adopted claim. Conditions: that module's docstring, "The support reader". Contract `prompts/ad-1427-s4-support-reader.md`.
- **Not built in #2075, by decision.** A `state:` source kind (no state read exists that an agent could cite; the record already counts through `record:` and `event:`), a model reader (it waits on the trial's `support` data), and a working-memory freeze that survives a crash (#2106, BF-1047).
- **The Captain sees.** Nothing while both settings are at their defaults. With `open_conflicts_enabled` on, the tool's description reads "is not judged" for "is not checked", whatever the rule's mode. Armed, each settlement row that adopts the other claim on a counted source carries `support` in its data beside `sources`, read through an agent's `event_log_query` answer or the `data` column of the EventLog's `events` table; `/log` shows the row's detail, not its data. A figure that occurs only past the read bound, or only in the run the cut drops, reads as absent, and a counted source whose text could not be prepared reads `not_read`. Acceptance line 4 of #2075 (the Ship Trial) is measured under #1123.
- Tests `tests/test_ad1427_s4_support_reader.py` (17 functions, 79 cases, new).

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1427 S4 -- the support reader records whether a counted source holds the adopted claim's figures (YYYY-MM-DD, #2075)
- **Recording, not judging.** The independent reader is built in its deterministic form: one stated rule over the text the retraction rule already read, no model. It writes `support` in the settlement row and changes no judgement, outcome or answer in either mode. Gating `enforce` on it, or a model reader, is decided on the Ship Trial's data. Conditions: `cognitive/retraction_rule.py`, "The support reader".
- **Figures as written.** Runs of ASCII digits with at most one decimal point; no unit or value normalisation; a claim with no figure reads `no_figure`.
- **No `state:` source.** The AD-583f providers classify claim text and keep no read an agent could name, so a `state:` name would count for any claim. Settlement by the record is the `record:` and `event:` sources.
- **The freeze is #2106's.** The working-memory freeze and its restore belong to the stop and the boot; BF-1047 decides the freeze's place after live stops.
- **Rejected.** A gate on `contains` now (refusals from figures written another way, before any data); a model reader now (spending before the measure); a second lookup in `record` (doubles every read); logging the matched text (claim values in rows agents read); an own config field.

```

## 7. Checks and mutation table

**Rule (l): every value this slice adds or whose meaning changes, grepped in `tests/` and `src/` (2026-12-19, this tree):**

| Literal or value | Hits | Disposition |
|---|---|---|
| `Support`, `figures`, `support`, `_joined`, `_episode_text`, `_event_text`, `MAX_READ_CHARS`, `"no_figure"`, `"not_read"` | none as a name or value in `src/probos/cognitive` (two unrelated words "Support" in comments, `insights.py:314`, `scout.py:39`); none in `tests/` | new |
| the row key `support` and the row's data keys | readers of settlement rows: only tests (A2): `test_ad1427_s2b1...:229` (`["sources"]` of a row with a counted source), `:350` (four fields), `:377` (`not_judged`), `:540` (`set(data)` of a row with 16 `not_found`: no counted source, so no key), `:542-548`; `test_ad1427_s2b2...:246` (a hold row), `:711` (`settlement_row`) | none asserts absence of a key on a row that gains one; all unchanged and in the focused command |
| the description sentence "is not checked" | none in `tests/` (`Grep "is not checked" tests` finds two unrelated census strings in `tests/fixtures/ad1346_store_census.py:138-139`); S2b1's T15 pins the 280-token bound (`test_ad1427_s2b1...:777-787`) | T10 pins the new sentence; S2b1's test in the focused command |
| `SourceVerdict(...)` constructed in tests | `test_ad1427_s2b1...:528` (three positional arguments) | the new field has a default: unchanged |
| `_reason`, `_record_reason`, `_event_reason` called by tests | none (`Grep` found only unrelated `_record_reasoning` names) | return type changes freely |
| `rule.record(` callers | `src`: `belief_conflicts_tool.py:481`, `:488` (A1); tests: S2b1, S2b2 | the new keyword has a default |
| imported test helpers | `tests.test_ad1427_s2b1...` (`BONES`, `BONES_UUID`, `CTX`, `MANUAL`, `PEER`, `_TOKEN_LIKE`, `_WORST`, `_bare`, `_stores`), `tests.test_ad1427_s2b2...` (`_hold`) | imported, not edited; both files in the focused command |
| S2b3's file sharing (`retraction_rule.py`) | `tests/test_ad1427_s2b3_episode_citations.py` (S2b3's new file) | in the focused command |
| config | `test_ad1270e1_config_facade.py:1602`, `test_ad1152_agentic_correlation.py:381-383` read the field names and defaults | no field changes: unaffected, not in the focused command |

**Rule (i):** no test in the focused command counts modules, tools, fields or log calls this slice changes: `test_ad1195_eventlog_pair_freeze.py` freezes `EventLog.log` call sites by their literal category and event pairs, and this slice adds no call (the row is written by `record`'s existing call); it is in the focused command as a check.

**Focused command** (one process; its result after R9: O13):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s4_support_reader.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1427_s2b2_hold_and_list_actions.py tests/test_ad1427_s3_alert_hold.py tests/test_ad1427_s2b3_episode_citations.py tests/test_ad1195_eventlog_pair_freeze.py -n 0 -q --timeout=120
```

Batched with S2b3, the consolidated check is S2b3's focused command plus `tests/test_ad1427_s4_support_reader.py` and `tests/test_ad1195_eventlog_pair_freeze.py` (one process).

**Mutation table** (campaign of record for M1 to M27 after R9: section 18 O15; each mutant applied alone in memory, its killer run alone; the campaign before R9, O9, is superseded by it). If the Builder's file differs from the campaign's: `retraction_rule.py` reruns M1 to M13, M16 to M27; `belief_conflicts_tool.py` M14, M15; the test file all. **Absence-only cases and their killers (R13, R17):** claim-type `[none]` M22, `[int]` and `[bytes]` M12 and M22, `[own]` M11, `[not-judged]` M18; T5 M10. T5's row 1 (a settle that keeps the agent's own claim) has no single killer: R17.

| # | File and mutant | Killer |
|---|---|---|
| M1 | rule `_FIGURE`: `r"[0-9]+"` (no decimal part) | T1 `[decimal]`, `[decimal-as-written]`, `[version]` |
| M2 | rule `_FIGURE`: `r"\d+(?:\.\d+)?"` (Unicode digits) | T1 `[non-ascii-digits]` |
| M3 | rule `support`: `wanted <= figures(text)` -> `wanted & figures(text)` | T2 `[one-of-two]` |
| M4 | rule `support`: the `if not wanted` branch removed | T2 `[no-figure]`, `[empty-claim]`; T5 (`no_figure`) |
| M5 | rule `_event_reason`: `return Reason.SETTLEMENT_ROW, _event_text(rows[-1])` | T3 (`texts[5]`) |
| M6 | rule `_reason`: `return reason, _episode_text(episode)` (any reason) | T3 (`texts[3]`, secondhand) |
| M7 | rule `_joined`: returns the whole joined text (no cut, no drop) | T3 (`texts[7]`), event-text `[long]`, episode-text `[long]`, the cut test `[cut-in-a-run]` |
| M8 | rule `_episode_text`: `reflection` left out | T3 (`texts[2]`), T4 (episode `lacks`) |
| M9 | rule `_event_text`: `data` left out | T3 (`texts[4]`), T4 (event `lacks`) |
| M10 | rule `record`: `and judgement.counted` removed | T5 (rows 0 and 3 gain the key) |
| M11 | rule `record`: `kept == "other" and` removed | claim-type test `[own]` |
| M12 | rule `record`: `type(claim) is str` -> `claim is not None` | claim-type test `[int]`, `[bytes]` |
| M13 | rule `record`: the inner `try`/`except` removed | T8, the failure test (`RuntimeError` out of `record`) |
| M14 | tool `_settle`: `claim=entry.own.value` | T4 (`FLOW` holds 38, not 42: `lacks`) |
| M15 | tool description: "is not judged." -> "is not checked." | T10 |
| M16 | rule `record`: `support(claim, verdict.text).value` for every verdict (no `not_read`) | T4 (`PEER` reads `lacks`) |
| M17 | rule `SourceVerdict.text`: `compare=False` removed | the verdict test |
| M18 | rule `record`: `judgement.judged and` removed | claim-type test `[not-judged]` |
| M19 | rule `_joined`: `text[:MAX_READ_CHARS]` without `.rstrip(...)` (the build as reviewed in round 1) | the boundary test `[shadow]` (`one-short` reads `contains`), the cut test `[cut-in-a-run]` |
| M20 | rule `_joined`: the run dropped whether or not the text was cut | the cut test `[at-the-bound]`, event-text `[detail-only]` |
| M21 | rule `_joined`: `.rstrip("0123456789")` (points kept) | the cut test `[cut-after-a-point]`, `[point-at-the-cut]`; the boundary test (`after-the-point` reads `contains`) |
| M22 | rule `record`: `and type(claim) is str` removed | claim-type test `[none]` (`support(None, ...)` reads `no_figure`) |
| M23 | rule `_text_of`: the `try`/`except` removed | the preparation test (all six: no settlement row is written) |
| M24 | rule `_text_of`: returns `""` instead of `None` on failure | the preparation test (the broken source reads `lacks`) |
| M25 | rule `record`: `and type(verdict.text) is str` removed | the preparation test (`support(claim, None)` reads `lacks`) |
| M26 | rule `record`: the support warning logs with `exc_info=True` | T8 (the marker is in the formatted record) |
| M27 | rule `_text_of`: the warning logs with `exc_info=True` | the preparation test (the marker is in the formatted record) |

## 8. Phases (the orchestrator; checkpoint after each)

1. After S2b3's build is applied (and its oracle has not changed P-RR2's `import re`; otherwise send the revision request), the tree is S2b3's.
2. Builder: section 6, Sections 1 to 3; the focused command; report counts.
3. The trackers (P-T1, P-T2, after section 11; the date and the oracle's counts substituted); `scripts/gen_ad_ledger.py`, then `--check`; the preflight; `git diff --check`.
4. Diff Reviewer (section 10); repair; commit (section 4).
5. Broad gate once, with S2b3 when batched (section 9); push; one PR (section 11), or one PR for both.

## 9. Gate (main session only)

1. Merge main first; a base that moves after the gate invalidates it.
2. Run the focused command on the frozen candidate (with S2b3's when batched, as one consolidated check).
3. `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label 2075-s2b3-s4 --receipt logs/gates/2075-s2b3-s4.receipt.json` (S4 alone: `--label 2075-s4`). The preflight's nine checks: this slice changes the **AD ledger** (trackers, regenerated) and the **compile** set (two modules); **import origin** and **architecture fitness** see no new import (the `field` name from `dataclasses`; `re` is S2b3's); **config reference**, **config profiles** and **config facade** unchanged (no field); **store registry** unchanged (no store); **seam contracts** unchanged (`docs/development/seams/` names no `retraction_rule` symbol, A3). Expected green, not executed.

## 10. Review (`git diff --cached`)

Brief the reviewer with these properties. The consumers that must accept the change: the event log's governed query (what `event_log_query` and the Captain read), and the tool's caller (the agent), whose answer must not change.

1. With `open_conflicts_enabled` false or `retraction_rule` off, `judge` and `record` are not reached (`belief_conflicts_tool.py:459-460`, `:513-514`); S2b1's flag-off tests are unchanged and green. With `open_conflicts_enabled` true and the rule off, the only change an agent can see is the description's one word (T10 `[off]`).
2. Armed, every judgement, outcome, answer text and `detail` is as before (T4, T5), including when a counted source's text cannot be prepared (the preparation test, three kinds, both modes); a row gains `support` only under the docstring's four conditions (T5, claim-type test).
3. `judge` makes no lookup it did not make before; each counted verdict carries the text that lookup returned, cut as the docstring states, or `None` when preparing it raised; every other verdict carries `""` (T3).
4. **A cut never makes a figure:** every figure read from a cut text is a figure of the whole text (the run of digits and points the cut text ends in is dropped); every figure that occurs only in the dropped run reads as absent, as stated (R15; the cut test; the boundary test through a real episode, record and event row, both modes).
5. No source text reaches the row, a prompt or a request body, and the support reader writes none to a log line: the row gains fixed ASCII codes only (T7's marker); `SourceVerdict.text` is out of equality and `repr`; the two warnings this slice adds carry no exception message and no traceback, checked on the formatted record (T8, the preparation test).
6. A failure to compute `support` cannot lose the row (T8); a failure to prepare a text costs that source's reading only (`not_read`) and cannot stop the settlement (the preparation test); the row stays within the governed query's 4,096 bytes (T7).
7. `figures` reads ASCII digits only and compares as written; every limit is in the module docstring (T1, T2).
8. Every public sentence added (the docstring bullet and summary, the function and class docstrings, the comments, P-T1, P-T2, section 11) is no stronger than a cited line; every cost sentence says what is bounded (kept and scanned text) and what is not (the text built before the cut); the public-text scan finds no fix, clos or resolv substring; tracker and PR text hold no ledger status word.
9. The description changes by one word and stays within its 280-token pin (T10).
10. Each absence-only case has a mutant that writes `support` there and is killed by it (section 7, R13).

## 11. PR body

```markdown
#2075 (AD-1427 slice 4): a settlement row that adopts the other claim records, for each counted source, whether the source's text holds every figure of that claim. Every setting keeps its default (off).

- Armed (`belief_revision.open_conflicts_enabled` true and `retraction_rule` shadow or enforce), the row carries `support` beside `sources`: `contains`, `lacks`, `no_figure` (the claim holds no figure) or `not_read` (the source did not count, or its text could not be prepared). It reads the text the rule's lookup already returned; no judgement, outcome or answer changes, and no source text is written to the row or by the reader to a log line. A text longer than 65,536 characters is cut and the run of digits and points it ends in is dropped, so no figure the cut shortened is read.
- With `open_conflicts_enabled` false (the default) the tool is not registered and nothing changes. With it true and `retraction_rule` off, `settle` settles nothing, as before; the description's one-word change is the only change of this slice an agent sees.
- Conditions: the module docstring of `cognitive/retraction_rule.py`, "The support reader". Contract: `prompts/ad-1427-s4-support-reader.md` (section 19 says what is not built in #2075 and why: a `state:` source, a model reader, the crash-safe freeze, which is #2106's).
- The tool's description changes one word ("not checked" to "not judged"); its schema, the rule's modes and config are unchanged.
- Reading `support`: an agent's `event_log_query` answer, or the `data` column of the EventLog's `events` table; `/log` shows a row's detail, not its data.

Tests: `tests/test_ad1427_s4_support_reader.py` (17 functions, 79 cases).

Refs #2075

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

## 12. What this does not change

- The rule's judgement, reasons, kinds, modes and the meaning of `captain_counts_as_source`; the hold row; `record`'s existing keys and `detail`.
- The tool's actions, answers, schema, registration, offer and permission level; `runtime.py`.
- The AD-583f providers, the AD-1426 shadow recorder, `SocialVerificationService` and `corroboration_query`.
- The AD-573 freeze and restore, the stop's order and bound (#2106).
- Config: no field; nothing in `config/system.yaml`; no flag armed.
- #2075's follow-up list (S1's renderer hardening, `conflict_id` printability, the encoding of `settle`'s sources, paging of one entry's sources, the AD-541 allow-list).

## 13. Tracking

`PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), and the ledger pair regenerated by `scripts/gen_ad_ledger.py` (not hand-edited). No roadmap row (no BF). On merge, the orchestrator records on #2075 (section 19, "What completes #2075"): acceptance lines 1 to 3 met by S1 to S3 (S3's evidence on its PR), line 4 measured under #1123, the persistence design line limited by #2106, and S4b and S4c as named, pending follow-ups.

## 14. Acceptance criteria

- A settlement that adopts the other claim on at least one counted source writes `support`, aligned with `sources`, as the docstring states (T4, through the registry on real stores, in both modes).
- No row of a refusal, of keeping one's own claim, or of a settlement with no counted source gains a key (T5); the agent's answer and the row's `detail` are as before (T4).
- No source text reaches the row (T7); a failure to read support leaves the row written (T8); the row stays whole under the governed query (T7).
- A cut text reads no figure the whole text does not hold (the cut test, the boundary test in both modes); a text that cannot be prepared reads `not_read` and changes no answer, judgement or row field but that source's code (the preparation test); the two added warnings carry no exception message or traceback (T8, the preparation test, on the formatted record).
- Flags off: S2b1's flag-off tests are unchanged and green.
- The mutation campaign of section 7 kills M1 to M27.
- The public-text scan is clean; the description stays within 280 tokens.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-19, `25223f471`, tree `e18106d83`; this worktree, detached and clean)

```
git log -1 --format="%H %T"
  25223f471b9e9f0d9abec11e9c2753d6087a11cf e18106d839643fa53df9ef5b50941df4fbb85dfe

Read src/probos/cognitive/retraction_rule.py (405 lines)
  6-7:    "is the agent's to read; it does not check that the source supports the claim."
  43-49:  "- **The row** (category ``SETTLEMENT_CATEGORY``, ... at WARNING and the outcome stands."
  50:     "- **The hold row** (AD-1427 S2b2; ..."
  63-67:  import json / logging / os / from collections.abc import Callable, Iterable, Mapping / from dataclasses import dataclass
  86:     MODES = ("off", "shadow", "enforce")
  88-89:  MAX_ROW_BYTES = 3_840 ... / NOTEBOOKS_DIR = "notebooks" ...
  110-124: class Reason ... NOT_JUDGED = "not_judged"
  127-133: class SourceVerdict: source_id / kind / reason
  163-168: def not_judged(...)
  171-179: def _row_bytes(...)  (measures the whole data)
  239-248: async def judge(...)
  250-259: async def _fetch_episodes(...) (one get_by_ids)
  261-283: async def _reason(...) -> Reason
  299-338: async def _record_reason(...) -> Reason (read_entry :329)
  340-352: async def _event_reason(...) -> Reason (get_event_chain :346)
  354-381: async def record(...) (the trimming loop :373-376)
  383-405: async def record_hold(...)

Read D:/ProbOS-worktrees/draft-2075-s2b3/prompts/ad-1427-s2b3-episode-ids-for-agents.md:103-228
  P-RR1 inserts "Citable episodes" before "- **Readers of the rows.**"
  P-RR2 adds "import re" after "import os"
  P-RR3 appends after "_MAX_EVENT_DIGITS = 18"
  P-RR4 inserts three functions before "class RetractionRule:"

grep -n "support" src/probos/tools/belief_conflicts_tool.py
  313: "not exist or is not yours to read does not count, and whether a source supports the claim is not checked."
Read src/probos/tools/belief_conflicts_tool.py:443-524
  459-460: if self._rule.mode == "off": return ToolResult(error=SETTLE_OFF, ...)
  465:     entry = memory.held_conflicts.get(requested)
  480:     if self._rule.mode == "enforce" and side is ClaimSide.OTHER and not judgement.counted:
  488-490: logged = await self._rule.record( ... outcome="settled", judgement=judgement, )
  513-514: if enabled is not True or tool_registry is None or agents is None or rule is None: return False
grep -n "def _shown" -A 6 src/probos/tools/belief_conflicts_tool.py
  194-199: _shown reads verdict.source_id and verdict.reason only

grep -n "^class \|^    value: \|^    other: \|^MAX_" src/probos/cognitive/open_conflicts.py
  52: MAX_VALUE_CHARS = 300      56: MAX_SOURCE_IDS = 16
  161: class ConflictClaim       164: value: str
  188: class OpenConflict        194: other: ConflictClaim

grep -n "RetractionRule(" -A 8 src/probos/runtime.py
  3806-3818: register_belief_conflicts_tool(... rule=RetractionRule(mode=..., captain_counts=..., episodic_memory=..., records_store=..., reader=..., event_log=self.event_log))

grep -n "async def read_entry\|return {\"frontmatter\"" src/probos/knowledge/records_store.py
  1526: async def read_entry(      1567: return {"frontmatter": frontmatter, "content": content, "path": path}
Read src/probos/substrate/event_log.py:624-636, 1177-1226
  624-636: async def log(self, category, event, agent_id=None, agent_type=None, pool=None, detail=None, *, correlation_id=None, parent_event_id=None, data=None) -> int | None
  1177-1204: get_event_chain: root-to-leaf list
  1207-1226: _row_to_dict: "detail": row[7], "data": data_parsed (json.loads or None)
grep -n "^class Episode\|user_input\|reflection" src/probos/types.py
  693: class Episode   698: user_input: str = ""   701: reflection: str | None = None

Read src/probos/cognitive/observable_state.py (258 lines)
  20-28: VerificationResult(provider_name, claim_text, verified, ground_truth_summary, confidence)  (no id)
  32-44: class StateProvider(Protocol): name; async check(claim_text, context)
  100: class RecreationStateProvider    113-115: keyword gate on claim words
  190: class TrustStateProvider         203-205: keyword gate
Read src/probos/startup/finalize.py:6507-6553
  6519-6529: providers built; ObservableStateVerifier only if providers and obs_cfg.verification_enabled
  6541-6550: runtime.ward_room.set_echo_services(... observable_state_verifier=..., belief_shadow=...)
Read src/probos/ward_room/_helpers.py:100-197
  141-193: verify_claims on echo chains >= 3; emit OBSERVABLE_STATE_MISMATCH; Bridge alert; belief_shadow.record_observable_mismatch
grep -n "OBSERVABLE_STATE_MISMATCH" src/probos/event_persistence.py ; grep -n "^GRANDFATHERED" ...
  119: GRANDFATHERED: frozenset[str] = frozenset({     317: "OBSERVABLE_STATE_MISMATCH",
grep -n "record_observable_mismatch" src/probos
  cognitive/belief_shadow.py:212: async def record_observable_mismatch(
Read src/probos/tools/corroboration_tool.py:1-18 (crew corroboration; reads no episode text)

grep -n 'trigger_agent="captain"' src/probos
  cognitive/dm/reply_pipeline.py:2652 (and session.py:187, routers/agents.py:526, feedback.py:274, :436, perception.py:119, turn_promotion.py:1619)
Read src/probos/cognitive/dm/reply_pipeline.py:2638-2657 (Episode: channel="dm", trigger_type="direct_message", trigger_agent="captain", source="direct")
Read src/probos/routers/agents.py:2966-2967
  @router.post("/{agent_id}/chat") / async def agent_chat(agent_id, req, runtime=Depends(get_runtime))
grep -n "require_crew_scope" src/probos/routers/agents.py
  63 (import), 2002, 2033  (not on agent_chat)
grep -n "include_router" src/probos/api.py
  411: app.include_router(r.router)   (no dependencies)
Read src/probos/routers/auth.py:31-72
  52-56: if crew_scope_locked(runtime): raise 403 / expected = crew_scope_token(runtime) / if not expected: return  # auth disabled

Read src/probos/startup/shutdown.py:2162-2181 (AD-573 freeze, crew agents, save_all)
Read src/probos/startup/finalize.py:6831-6872 (AD-573 restore only when _lifecycle_state == "stasis_recovery"; S2a switch after)
Read src/probos/startup/cognitive_services.py:632-693
  636-645: session_last.json read -> lifecycle_state = "stasis_recovery"
grep -n "def " src/probos/cognitive/working_memory_store.py
  59 save, 76 save_all, 94 load, 108 load_all, 125 clear
gh issue view 2106: pending; change steps 1-3; step 3 "Move the working-memory freeze into Phase 1, or raise the bound; decide after step 1 has run for a few stops."
Read DECISIONS.md:576-581 (BF-1047 slice 1; "Not decided here. Whether the AD-573 freeze moves into Phase 1 ...: slice 2")
gh issue view 2075 (acceptance lines 1-4; Design "Resolution path. The record settles it where a StateProvider exists (AD-1421, #2066). Otherwise an independent reader settles it, or it stays open.")
gh issue view 2066: AD-1421, pending; about an agent's own trace, not a StateProvider
Read src/probos/substrate/vessel_clock.py:45-159 (stasis_interval table; intervals() :146)

grep -n "is not checked\|supports the claim\|\._reason(\|SourceVerdict(" tests
  tests/test_ad1427_s2b1_settle_and_retraction_rule.py:528 (SourceVerdict, 3 positional args); two unrelated fixtures-file strings
grep -n '\["sources"\]\|data) == \|set(.*\["data"\])' tests/test_ad1427_*.py   (section 7's table)
Read tests/test_ad1427_s2b1_settle_and_retraction_rule.py:76-235, 505-549, 777-787 (helpers _episode, _record, _bare, _stores; the row test; the description pin)
Read tests/test_ad1427_s2b2_hold_and_list_actions.py:73-81 (imports; _hold own "42 litres a minute", other "38 litres a minute"), 657-681
grep -n "^## \|^### AD-1427" DECISIONS.md
  11: ## Era V — Civilization (Phases 31-36)     13: ### AD-1427 S2b2 ...
grep -n "^# ProbOS Progress" PROGRESS.md
  1: # ProbOS Progress
```

## 16. Absence Verified (2026-12-19 at `25223f471`)

```
A1 CLAIM: no caller of RetractionRule.judge or .record exists in src outside the tool
   RUN:   Grep "rule\.judge|rule\.record\(|self\._rule\." src/probos/tools/belief_conflicts_tool.py; Grep "SourceVerdict|Judgement\b" src (files)
   FOUND: belief_conflicts_tool.py:471 (judge), :481, :488 (record), :405 (record_hold); files: belief_conflicts_tool.py, retraction_rule.py,
          procedure_judge.py (its own unrelated Judgement class; Grep "SourceVerdict|retraction_rule" in it: no match)
   HOLDS: yes

A2 CLAIM: nothing in src reads settlement rows' data keys
   RUN:   Grep "SETTLEMENT_EVENT|SETTLEMENT_CATEGORY|held_conflict_settle" src; Grep "category\s*=\s*[\"']belief_revision[\"']" src
   FOUND: retraction_rule.py only (:39, :43, :83, :84, :176, :352, :377, :394); second grep: none
   HOLDS: yes

A3 CLAIM: no seam contract names a retraction_rule symbol
   RUN:   Grep "probos\.cognitive\.retraction_rule|retraction_rule" docs/development/seams (count)
   FOUND: 0
   HOLDS: yes

A4 CLAIM: no StateProvider read is recorded where an agent can cite it
   RUN:   Grep "class \w*StateProvider|StateProvider\b" src; Grep "observable_state_mismatch|OBSERVABLE_STATE_MISMATCH" src
   FOUND: providers only in observable_state.py, built only in finalize.py:6512-6524; the event emitted in _helpers.py:171 is in
          event_persistence GRANDFATHERED (:317), i.e. not persisted by the router; bridge_alerts.py:888 (an alert type), counselor.py:732, :1102 (a subscriber)
   HOLDS: yes (no EventLog row or Ship's Records file holds a provider's read)

A5 CLAIM: no tool or path lets an agent invoke a StateProvider
   RUN:   Grep "observable_state|ObservableStateVerifier|_observable_state_verifier" src (files)
   FOUND: ward_room/{threads,service,messages,_helpers}.py, startup/finalize.py, event_registry/tool_use.py (the EventType), events.py, config.py,
          cognitive/self_improvement/grounding.py (a docstring naming the shape), cognitive/observable_state.py, belief_shadow.py, behavioral_metrics.py, bridge_alerts.py
   HOLDS: yes (no file under src/probos/tools/)

A6 CLAIM: the HXI direct-message route has no crew-scope dependency
   RUN:   Grep "require_crew_scope|@router.post..." src/probos/routers/agents.py; Grep "include_router" src/probos/api.py; Grep "add_middleware" src/probos/api.py
   FOUND: require_crew_scope at :63 (import), :2002, :2033 only; agent_chat at :2966-2967 without it; api.py:411 include_router(r.router) without
          dependencies; one middleware, CORS (:258-265)
   HOLDS: yes

A7 CLAIM: no name this slice adds exists in src/probos/cognitive or tests
   RUN:   Grep "def (support|figures|_joined|_episode_text|_event_text)\(|\bSupport\b" src/probos/cognitive; Grep "\"no_figure\"|\"not_read\"|\bclass Support\b|MAX_READ_CHARS" {src,tests}
   FOUND: two comment words (insights.py:314, scout.py:39); second grep: none
   HOLDS: yes

A8 CLAIM: no test calls _reason, _record_reason or _event_reason
   RUN:   Grep "_record_reason|_event_reason|\._reason\b" tests
   FOUND: test_ad645_phase3_metacognitive.py:21, test_agent_working_memory.py:351 (both "_record_reasoning", unrelated)
   HOLDS: yes

A9 CLAIM: the proactive context's recent events show no row id
   RUN:   Read src/probos/proactive.py:2343-2356
   FOUND: category, event, agent_type only
   HOLDS: yes (an agent learns a row id from event_log_query, not from its context)

A10 (2026-12-19, R11) CLAIM: the warnings this slice adds carry no exc_info; every other exc_info in its blocks is a base line
   RUN:   Grep "exc_info|logger\." G:/tmp/arch-oracle-2075s4/src/probos/cognitive/retraction_rule.py (after R9 to R11)
   FOUND: the two added warnings (_text_of; record's support warning) without exc_info; exc_info=True at the base's
          episode lookup, episode judged, records reader, records tree, notebook check, read_entry, event read, row write,
          and S2b3's citation warning (not in this slice's blocks); record_hold's exc_info=error (S2b2)
   HOLDS: yes (oracle copy; the build's copy is the orchestrator's hash comparison)

A11 (R12) CLAIM: /log does not show a row's data
   RUN:   Grep "def cmd_log" -A 6 src/probos/experience; Read src/probos/experience/panels.py:476-495
   FOUND: cmd_log -> event_log.query(category, limit=20) -> render_event_log_table; columns Time, Category, Event, Agent, Detail
   HOLDS: yes

A12 (R10, R18) CLAIM: no caller of _episode_text, _event_text, _record_text or _joined reaches them outside _text_of, apart from _joined's three callers
   RUN:   Grep "_joined\(|_episode_text\(|_event_text\(|_record_text\(" src/probos (after R9 to R11, oracle copy)
   FOUND: retraction_rule.py only: the definitions, _joined in _record_text, _episode_text and _event_text, and the three
          names passed (not called) to _text_of
   HOLDS: yes (re-run 2026-12-19 in the oracle copy, which equals the blocks, O17: _joined( at retraction_rule.py:261, :266, :277)
```

## 17. Prior Art and Blind Spots (date used: 2026-12-19)

**Internal.** `docs/research/crew-belief-consistency.md` is named by #2075 as its source and is not on this branch (the issue says branch `docs/crew-belief-consistency-20261205`, not pushed): not read. S2b1 R5 and section 1 set the reader's place; S2b3 section 17 blind spot 4 names "the share of `not_found` episode sources in settlement rows" as the trial's measure. This slice adds the measure of counted-but-unrelated sources beside it. AD-583f (`observable_state.py`) and AD-1426 S4 (`corroboration_tool.py`) were weighed and not used (section 3, Rejected).

**External (two searches; summaries only, no paper fetched).** Attribution evaluation (AIS, Rashkin et al., *Computational Linguistics* 2023, [ACL Anthology](https://aclanthology.org/2023.cl-4.2/)) asks whether a statement is supported "according to" a given source; ALCE and AutoAIS score this with an NLI model, and later work reports NLI as an imperfect proxy with low recall against human judgement ([CiteEval, arXiv 2506.01829](https://arxiv.org/html/2506.01829v1); [ExpertQA, arXiv 2309.07852](https://arxiv.org/pdf/2309.07852)). **Adopted:** per-citation support, scored separately from whether the citation exists (citation precision, not just recall). **Rejected for now:** a model judge (S4b): spending and nondeterminism before the deterministic measure says it is needed. Numeric claims are checked deterministically against evidence in "proof-carrying numbers" and research-log verifiers (search summary of [arXiv 2509.06902](https://arxiv.org/pdf/2509.06902v1); not fetched, so the attribution is the search engine's) and financial attribution work notes citation alone is insufficient when the claim is numeric. **Adopted:** the deterministic check of figures. **Adapted:** no tolerance or unit normalisation (D5), and recording only. `docs/research/reference-projects.md`: S2b3 checked it on the same date (2026-12-19): Hermes Agent, AgentSkills.io and MCP Apps are overdue and not relevant to citation support; considered, deferred. No row update.

**Blind spots (named; each decided):**
1. **Figures written another way** (`3.5` vs `3.50`, `1,234` vs `1234`, "thirty-eight") read `lacks`. Recording only, so no settlement is refused; the trial reads them by hand. Normalisation is S4b's or a follow-up's.
2. **A figure past 65,536 characters** of a long record, when it occurs only there, reads as absent, and so does a figure that occurs only in the run of digits and points the cut text ends in (R9: the run is dropped so that no figure the cut shortened is read). Stated in the docstring.
3. **A source can hold the figure and not support the claim** (the figure appears in another context). `contains` is necessary, not sufficient: the docstring says "holds the figures", never "supports".
4. **Small event ids are guessable** (`event:1`), and any readable record counts. The reader shows such citations as `lacks` when the claim has a figure. Gating is the Captain's decision after the trial (section 19).
5. **Stale restore after a crash** (BF-1047): a conflict settled after the last freeze can be restored as held, and a second settlement then writes a second row for the same `conflict_id`. The rows show both. Not guarded here (#2106 owns the freeze).
6. **Config read at startup** (S2b3 blind spot 2): the rule is built once, so a mode change needs a restart; the reader follows the rule.
7. **A claim of only figures in a divergence entry**: S2a's claims are "notebook entry of <callsign>" and read `no_figure`. Divergence settlements measure nothing until crew holds with figures exist.

## 18. Oracle: executed 2026-12-19 in two calls (one pytest process at a time, `-n 0`; results O1 to O17 and Revision notes R1 to R19 after the plan)

Oracle tree `G:\tmp\arch-oracle-2075s4` (the orchestrator makes it at `25223f471`, tree `e18106d83`); probe directory `G:\tmp\arch-probe-2075s4`. Command form: `d:/ProbOS/.venv/Scripts/pytest.exe <targets> -o "pythonpath=G:/tmp/arch-oracle-2075s4/src G:/tmp/arch-oracle-2075s4" -o addopts= -n 0 -q -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-2075s4 --timeout=120`, targets by absolute path (the root on `pythonpath` because the new file imports `tests.*`). Times are *estimates* for this host with no gate running.

1. **Apply S2b3 first** (its P-RR1 to P-RR4, P-CA1 to P-CA4, P-PR1, P-PR2 and its test file, as its section 18 item 1), then this contract's P-RR1 to P-RR10 and P-BC1, P-BC2 with exact-match edits (each SEARCH must match once), and write the test file from its block. Record each changed file's line count and `git diff --numstat` against the S2b3 state.
2. **Collection** of the new file (`--collect-only -q`): expect 14 functions, 62 cases (hand count). Seconds.
3. **Red before:** the new file against the S2b3-only state: expect `ImportError: cannot import name 'MAX_READ_CHARS'`. Seconds.
4. **Green:** the new file alone (*estimated* 20 to 60 s: four real `_stores` contexts, five real EventLogs). Every premise must pass; a reason other than the one T3 asserts is a contract defect to report with the case id.
5. **Focused command** (section 7), one process (*estimated* 2 to 4 minutes); then the neighbours `test_ad1270b_architecture_fitness.py test_layer_boundaries.py` (*estimated* 3 to 4 minutes, S2b2 measured 203 to 219 s with two more files).
6. **Probe (rules f, g),** `G:\tmp\arch-probe-2075s4\test_probe_s4.py`, run with `-c G:/tmp/arch-oracle-2075s4/pyproject.toml`: time `support(claim, text)` for a 300-character claim of figures against 16 texts of 65,536 characters (the bound) and of 262,144 characters (4x), 20 repetitions, and record the median per settle; record for T7's three cases the row's UTF-8 size as `_row_bytes` measures it and the count of source texts kept; record `len()` of the old and new description in all six combinations (expected 1 fewer each).
7. **Mutation campaign of record** M1 to M18 (section 7), each applied in memory by an import-hook harness as S2b2's `mut\conftest.py` (no oracle file edited), its killer's node id alone, `--timeout=60`, a control run without a mutant first; record each result. Mark it the campaign of record with the base tree and each file's sha256 (the orchestrator hashes; the bridge denies hashing).
8. **Public-text scan:** Grep case-insensitive `fix|clos|resolv` in the two modules' added lines, the new test file, P-T1, P-T2 and section 11; and the ledger status words as words in P-T1, P-T2 and section 11.
9. **Final state:** a grep for every mutant's text finds none; the oracle's files equal this contract's blocks.

**The orchestrator, in the real build (the bridge denies these):** the focused command after the Builder; `Get-FileHash -Algorithm SHA256` of the three files of section 4 in the build tree and the oracle tree (equal: the campaign stands; otherwise rerun the mutants section 7 names); `ruff check` on the three files if a ruff is available, and `git diff --check`; after P-T1 and P-T2, `scripts/gen_ad_ledger.py`, then `--check`; then the nine-check preflight. **No config regeneration:** no field changes, so `gen_config_reference.py`, `check_config_facade.py --update-baseline` and `check_config_profiles.py` are not needed.

**Results (oracle tree `G:\tmp\arch-oracle-2075s4` at `cf1ffd30b1a4`, tree `a9b3a3d4873f`; probes and harness in `G:\tmp\arch-probe-2075s4`):**
- **O1. Apply.** S2b3's P-RR1 to P-RR4, P-CA1 to P-CA4, P-PR1, P-PR2 and its test file (its file carries Revision notes R1 to R6 and no block change), then this contract's P-RR1 to P-RR10, P-BC1, P-BC2 and the test file: each SEARCH matched exactly once (P-RR3 on S2b3's `import re`); each new file written from its block. Then S2b3's P-T1, P-T2 and this contract's P-T1, P-T2: each SEARCH matched once, S4's entries above S2b3's. No S2b3 block S4 anchors on changed, so no S4 block changes for the batch.
- **O2. Collection:** 14 functions, 62 cases, as counted.
- **O3. Red before** (the new file against S2b3's oracle tree, S2b3 applied, S4 not): `ImportError: cannot import name 'MAX_READ_CHARS'`.
- **O4. Green:** 62 passed, 13.7 s; every premise of T3 and T4 holds (R5).
- **O5. Focused command:** 351 passed, 1 skipped, 69 s. Neighbours `test_ad1270b_architecture_fitness.py test_layer_boundaries.py`: 66 passed, 113 s. Rule (l) beyond section 7's list: `test_ad1156_plan_execute_mode.py` (the tool's name in the write-tool list, `:84`), `test_memory_integrity.py` (AD-541's cross-check reads a row's time, not its data, and S4 adds no row), `test_ad1129_eventlog_query_tool.py` and `test_ad1179_tool_schema_golden.py` (the generic readers of any row's data; this tool is not in the golden): 183 passed, 6 s. *Corrected in R12b (the round-1 reviewer rendered a row through `cmd_log`):* `/log` (`commands_introspection.py:95-101`, `experience/shell.py:592-593`) renders `panels.render_event_log_table` (`panels.py:476-483`): Time, Category, Event, Agent and Detail, not `data`. `event_log_query`'s answer carries each row's whole bounded `data` (`event_log_query_tool.py:206-221`, `"data"` at `:220`). None of them reads a key of `data` by name.
- **O6. Probe (rules f, g).** Timings, sizes and the description: R2 to R4.
- **O7. The chain on real stores, before and after** (`test_probe_chain.py`, run once on S2b3's tree and once on this one): a conflict held through the registered tool, settled through `ToolRegistry.check_and_invoke` in shadow and in enforce, 13 cases (a record that holds the figure, one that lacks it, a claim with no figure, a notebook that does not count, a record whose `read_entry` raises, that one beside a counted one, records of 65,536 and of 262,144 characters with the figure first or last, an event row, an episode, six mixed sources), plus one settlement through `WorkItemAgenticExecutor` and the registry: with `support` removed, every answer, error, entry state, row detail and row `data` equal the base in all 28 runs; the base writes no `support` key. S4's `support`: `contains`, `lacks`, `no_figure`, none (refused in enforce, no counted source in shadow), none (raised: refused in enforce, nothing counted in shadow), `not_read, contains`, `contains` (65,536, figure last), `contains` (figure first), `lacks` (262,144, figure last: past the cut), `contains` (figure first), `contains`, `contains`, `contains, lacks, not_read, contains, contains, not_read`; executor `contains, lacks`. The only AD-1427 WARNING in both trees is the existing `record manuals/raise.md could not be read`. The row read back through `query_governed` with `support` is T7's.
- **O8. Strings (rule o).** `figures` of: a lone surrogate beside `38` gives `38`; control characters `\x00\x01 38\x1b[31m 7\x7f` give `31`, `38`, `7` (an escape sequence's digits are figures, as stated); `1,234` gives `1`, `234`; `3,5` gives `3`, `5`; `+5` and `-5` give `5`; `1e5 and 2.5E-3` give `1`, `5`, `2.5`, `3`; `0x1F` gives `0`, `1`; full-width, Arabic-Indic and superscript digits give none; `1.2.3.4` gives `1.2`, `3.4`; `38.` gives `38`; a 200,000-digit run is one figure, 0.53 ms. The four codes are ASCII printable constants. A marker in an episode's input, a record's content and an event row's data reached no settlement row and no log line of any `probos` logger at DEBUG, in either tree (O7).
- **O9. Mutation campaign of record**, harness `G:\tmp\arch-probe-2075s4\mut` (S2b2 O33's import hook; no oracle file edited; its own check confirms the mutated module loaded in every run). Control without a mutant: 43 passed. M1 `[decimal]`, M2 `[non-ascii-digits]`, M3 `[one-of-two]`, M4 `[no-figure]`, M5 T3 (`texts[5]` holds the hold row's text), M6 T3 (`texts[3]`), M7 T3 (79,999 != 65,536), M8 T3 (`texts[2]`), M9 T3 (`texts[4]`), M10 T5 (row 3 gains the key), M11 `[own]`, M12 `[int]`, M13 the failure test (`RuntimeError: reader down`), M14 T4 `[shadow]` (all `lacks`), M15 T10 `[False-off]`, M16 T4 `[shadow]` (`lacks` for `not_read`), M17 the verdict test, M18 `[not-judged]`: 18 of 18 killed. Base tree: `cf1ffd30b1a4` with S2b3's and this contract's blocks applied; file hashes are the orchestrator's (the bridge denies hashing).
- **O10. Public-text scan:** no `fix`, `clos` or `resolv` in the two modules, the new test file, P-T1, P-T2 or section 11; no ledger status word as a word in P-T1, P-T2 or section 11.
- **O11. Final state:** no mutant's text in the oracle's modules; the oracle's S2b3 and S4 files equal their blocks (T7 as revised, R4).

**Revision notes:**
- **R1. Sizes.** 14 functions and 62 cases as counted; the test file is 380 lines (estimated 378; R4 adds two). `retraction_rule.py` grows by 82 lines net (542 after, 460 after S2b3 alone; estimated +78 net); the tool +2 -1. The added and removed split is the orchestrator's `git diff --numstat` (the bridge denies `git -C`). P-T1's counts filled in (14 functions, 62 cases).
- **R2. The description.** Lengths after S4: 970, 1,008, 1,059 (`captain_counts` false: off, shadow, enforce) and 1,003, 1,041, 1,092 (true), each exactly 1 character fewer than before; the largest, divided by 4, is 273.0 against the pin of 280. D7 stands.
- **R3. Timing at the bound** (section 3 corrected: its "a few milliseconds" was wrong for figure-dense text). Median per settle, 16 texts, a 300-character claim of figures, 20 repetitions: at 65,536 characters, 1.57 ms (one digit run), 8.8 ms (prose), 31.3 ms (figure-dense), 34.5 ms (a single digit every two characters); at 262,144 characters, 7.3, 35.6, 182 and 195 ms, a size `record` never sees, since each text is cut to `MAX_READ_CHARS` before it is kept. The work is synchronous, once per armed settle that adopts the other claim on a counted source; accepted (a rare agent tool call whose lookup already does synchronous file checks).
- **R4. T7's pin (block changed, re-run green).** The kept source texts, previously pinned `>= 1`, are now pinned as measured: ascii 16 (2,417 bytes as `_row_bytes` measures), worst 10 (3,751), token-like 13 (3,676). Without the key the same rows keep 16, 10 and 14 (2,229, 3,563, 3,703 bytes): the `support` key (its size: O14) can cost a row near the bound one shown source text, under the docstring's existing rule ("The row"); every source keeps its kind and reason, and `support` is never cut.
- **R5. Premises, executed.** `read_entry`'s `content` for `_note`'s file ends with the body; it is the body with trailing whitespace stripped (the 80,000-character body `"7 " * 40_000` reads 79,999 characters, M7's output). An 80,000-character record reads `counted` and its text is cut to 65,536. `s.rows()` holds exactly one row after `record_hold`. The enforce settle in T4 passes through `check_and_invoke`.
- **R6. Durations.** The new file was estimated at 20 to 60 s and took 13.7 s. The focused command was estimated at 2 to 4 minutes and took 69 s. The neighbours took 113 s (estimated 3 to 4 minutes).
- **R7. Method.** As S2b3's R3: runs whose targets lie outside the oracle tree (the probes, the harness) take `-c G:/tmp/arch-oracle-2075s4/pyproject.toml`. The red-before run and the "before" half of O7 used S2b3's oracle tree (`G:\tmp\arch-oracle-2075s2b3`: S2b3 applied, S4 not), which changes no judgement, outcome or row.
- **R8. Oracle base.** Section 18 named `25223f471`. The oracle ran on `cf1ffd30b1a4` (tree `a9b3a3d4873f`), the merge of #2197. Its source and test files equal `25223f471`'s (the orchestrator's check). P-T1 and P-T2 each matched once there, after S2b3's.
- **R9 (2026-12-19, review round 1, finding 1, P2). The cut read a shorter figure.** `_joined` cut the joined text and `figures` read the cut text, so `3.50` cut after `3.5` read `3.5`, and a digit run cut after three digits read its first three. Decision (B): when a text is longer than `MAX_READ_CHARS`, `_joined` drops the run of digits and points the cut text ends in (P-RR6). Every figure read is then a figure of the whole text: the kept text ends in a character no figure can hold, so each match in it is the whole text's match at the same place. The cost is stated: every complete figure that occurs only in that run reads as absent, and the run can hold several (R15), at most one run per text. Rejected (A), a look past the cut: the first character after it does not decide (`3` then `.` then a space is complete; `3` then `.5` is not), so it needs a second look or a regex over the uncut text, more lines for the figures of the one run B gives up. The information stays in `_joined`, the one function that cuts; `figures` and `support` do not change. The absent figure reads `lacks` (or `no_figure` for a claim without one), as a figure past the cut did before; the code set is not widened. Tests: the cut test (9 cases) and the boundary test (6 positions through a real episode, record and event row, both modes).
- **R10 (finding 2, P2). Preparing a text could stop the settlement.** The three call sites now prepare the text through `_text_of(kind, make, value)` (P-RR6, P-RR8 to P-RR10), which returns `None` and logs one WARNING (the kind and the exception's class) when `make` raises; the reason is computed before and does not change. `_record_text` (new, P-RR6) holds the record's `_joined(entry.get("content"))`, so each kind's preparation is one module function. `None` and not `""`: `""` is a real empty text and reads `lacks` for a claim with a figure. `record` writes `not_read` for a counted verdict whose text is not a `str` (P-RR10): the other sources keep their reading, the list keeps one code per source, so the row's bound (R4) and T7's counts are unchanged; omitting the whole key would need a flag on `Judgement` and would lose the other sources' readings. Warnings: at most one per counted source, so at most 16 per settle (`_sources`, `belief_conflicts_tool.py:141`). Test: the preparation test (three kinds, both modes), separate from T8.
- **R11 (finding 3, P2). A reader exception could put source text in the log.** Both warnings this slice adds log a fixed text with the kind or the conflict id and `type(error).__name__[:64]`, without `exc_info` (P-RR6, P-RR10). T8 now raises an exception whose message holds the marker and the text, and checks `logging.Formatter().format(record)`, `exc_info` and `stack_info`; the preparation test does the same. The base warnings P-RR8 to P-RR10 reproduce keep `exc_info=True`; their messages carry ids (`body[:MAX_LOGGED_ID_CHARS]`, `canonical[:MAX_LOGGED_ID_CHARS]`, the event's digits, `conflict_id[:64]`), their tracebacks are the base's, and this slice adds no read to them. The docstring now says "the support reader writes it to no row and no log line" (was "is not written to the row or to a log line", stronger than the base warnings prove).
- **R12 (corrections a and b, P3).** (a) Section 3 said one claim scan per settle. `support` scans the claim once per counted source whose text was prepared (the scan counts: O14). Text corrected rather than the code: hoisting the claim's figures changes `support`'s signature or adds a function, for scans of at most 300 characters each. Section 3's cost sentence now says what is bounded (kept and scanned text) and what is not (the whole text built before the cut; the event's `json.dumps` of the whole `data` is new work). (b) O5 said the generic readers show a row's data keys; `/log` does not (O5 corrected in place, cited). How the operator reads `support`: section 19. A display of `support` in `/log` is a candidate for #2075's follow-up list, not built here. S2b3's P-T1 had the same error about /log; S2b3 owns that text.
- **R13 (correction c, P3, and the absence-only cases).** "No prompt changes while either setting is at its default" was too broad: with `open_conflicts_enabled` true and the rule off the tool is registered and its description carries the one word (T10 `[off]`). Narrowed in section 3 ("Flags at their defaults", "Token cost"), section 10 item 1, section 11, P-T1. Mutation table: M22 (`type(claim) is str` removed) added as the killer of the claim-type `[none]` case, which no mutant killed; every absence-only case is now tied to a killer (section 7).
- **R14 (sizes and status).** Blocks changed: P-RR2, P-RR5, P-RR6, P-RR8, P-RR9, P-RR10 and the test file; the tool's blocks did not change. Trackers: P-T1 changed (the Captain-sees bullet, the counts); P-T2 did not. Counts: O12, O17. No config field, store or module is added (rule c): the blocks add three functions inside `retraction_rule.py`. Executed in the second oracle call: O12 to O17.

**Results of the second oracle call (2026-12-19, after R9 to R14; the same oracle tree, which holds main `cf1ffd30` with S2b3's and this contract's blocks; the command form above; probes in `G:\tmp\arch-probe-2075s4`):**
- **O12. Collection and sizes.** `--collect-only`: 17 functions, 79 cases. `retraction_rule.py` is 460 lines with S2b3 applied and 572 with S4 (+112 net), read at each file's last line; the test file: O17.
- **O13. Green, red before, focused.** The new file: 79 passed, 16.8 s. Red before, against the round-1 rule (`old\retraction_rule.round1.py`, loaded in place of the module by the harness's `--mutant=ROUND1`; no oracle file edited): 13 failed. They are the cut test `[cut-in-a-run]`, `[cut-after-a-point]`, `[point-at-the-cut]` and `[all-digits]`; the boundary test in both modes, where `one-short`, `after-the-point`, `inside-a-run` and `ends-at-the-cut` read `contains` for all three kinds and the two other positions match; T8 at `warned.exc_info is None` (the record carries the `RuntimeError` with the marker); and the preparation test in all six cases: `record` by `AttributeError` (the round-1 rule has no `_record_text`), `event` and `episode` because no settlement row is written. Control: the round-1 test file against the round-1 rule, 62 passed. The focused command (section 7): 368 passed, 1 skipped (S2b1's symbolic-link case, `test_ad1427_s2b1...:557`, "this host cannot create a symbolic link"), 54.9 s.
- **O14. Probes** (`test_probe_r15_s4.py`). The text `"a" * (MAX_READ_CHARS - 7) + "1.2.3.4 end"` cuts to its 65,529 `a` alone: its figures `1.2` and `3.4` read `contains` on the whole text and `lacks` after the cut. Each code with quotes and comma, compact as `_row_bytes` measures: `no_figure` 12 bytes, `contains` and `not_read` 11, `lacks` 8; sixteen `no_figure` codes make a 193-byte list, and the key adds at most 204 bytes to `_row_bytes` (sixteen `no_figure`). The regex scans of one `record` with 16 counted prepared texts, counted at `_FIGURE.findall`: 16 for a claim with no figure, 32 for a claim with one.
- **O15. Mutation campaign of record, M1 to M27** (harness `mut\conftest.py`, brought to the R9 code: M5, M6, M7, M13, M16 and M17 follow the revised blocks, M19 to M27 are added; its own check passed in every run). Control without a mutant: the new file and the harness check, 80 passed. Each mutant was run with its killer alone; all 27 were killed: M1 `[decimal]`, `[decimal-as-written]`, `[version]`; M2 `[non-ascii-digits]`; M3 `[one-of-two]`; M4 `[no-figure]`, `[empty-claim]`, T5; M5 and M6 T3; M7 T3, event-text `[long]`, episode-text `[long]`, cut `[cut-in-a-run]`; M8 and M9 T3, T4 in both modes; M10 T5; M11 `[own]`; M12 `[int]`, `[bytes]`; M13 T8 (the `RuntimeError` leaves `record`); M14 T4 in both modes (all `lacks`); M15 T10, all six; M16 T4 in both modes; M17 the verdict test; M18 `[not-judged]`; M19 boundary `[shadow]`, cut `[cut-in-a-run]`; M20 cut `[at-the-bound]`, event-text `[detail-only]`; M21 cut `[cut-after-a-point]`, `[point-at-the-cut]`, boundary `[shadow]` (`after-the-point` reads `contains`); M22 `[none]`, `[int]`, `[bytes]`; M23 the preparation test, all six (no settlement row); M24 and M25 the preparation test, all six (the row's `support`); M26 T8 (`exc_info` set); M27 the preparation test, all six (the traceback with the marker). M11 against T5 survives: R17. Base tree: `cf1ffd30` with S2b3's and this contract's blocks. File hashes are the orchestrator's (the bridge denies hashing): it reported the oracle's three files equal to the build's staged tree `c16aa364`.
- **O16. The chain on real stores** (`test_probe_r15_chain.py`, run on S2b3's oracle tree `G:\tmp\arch-oracle-2075s2b3` and on this one, compared by `test_probe_r15_compare.py`). Each mode ran 13 cases, each settled through `WorkItemAgenticExecutor` and `ToolRegistry.check_and_invoke`: a record, an event row and an episode for each of the boundary test's six texts; one case each with `_record_text`, `_event_text` or `_episode_text` raising; 16 records whose preparation raises; 15 such records plus one prepared record with `support` raising; 16 records at the source bound without a failure; and 17 sources. With `support` removed, every answer (output, error, metadata), entry state, kept side, row detail and row data equals the base in all 26 runs, and the base writes no `support`. S4's `support`:
  - `well-inside` reads `contains` for all three kinds; the five other positions read `lacks`.
  - Each raising kind reads `not_read` in its own place and `contains` for the other two.
  - 16 raising: 16 `not_read`. 15 raising with `support` raising: no key.
  - 16 at the bound: 16 `contains`.
  - 17 sources: refused before `judge` (`belief_conflicts_invalid: sources must be a list of at most 16 ...`, `_sources`, `belief_conflicts_tool.py:141`), and no row is written.

  WARNING lines of the rule in one settle: 16 in each of the two cases above, 1 for each single raising kind, 0 otherwise; the base writes 0 in every case. Each line carries the kind or the conflict id and `(RuntimeError)`. No warning line and no row carries the marker.
- **O17. Public text and final state.** The public-text scan (O10's terms) finds none in the rule, the test file, P-T1, P-T2 or section 11; no ledger status word in P-T1, P-T2 or section 11. `test_probe_final_state.py` confirms three things: each of the 12 REPLACE blocks of Sections 1 and 2 is in its oracle file; the test file equals Section 3's block (495 lines, ASCII only); and no mutant's text is in the two modules.

**Revision notes of review round 2 (text only; no block changed):**
- **R15 (item 1). The cut drops one run, which can hold several figures.** The run of digits and points the cut text ends in can hold several complete figures, and each that occurs nowhere else in the kept text reads as absent (O14). R9 and section 10 item 4 now say so. The statements of the cut's loss are worded again in R20. No case with several figures is added to the cut test: it would change the case count and the test file after the campaign of record. The behaviour's executed home is O14.
- **R16 (items 2 and 3). Bytes, scans and warnings.** R4's key size and section 3's code size are corrected to O14's. A prepared source costs up to two regex scans: the text is not scanned for a claim with no figure (O14). Section 3's warning count, "16, plus one if `support` raises", is at most 16 (O16): the support warning needs a prepared text, so at most 15 preparation warnings come with it.
- **R17 (found by this oracle). T5's row 1 has no single killer.** T5's row 1 keeps the agent's own claim. The tool judges only a settle that adopts the other claim (`belief_conflicts_tool.py:469`, `:478`), so `judged` guards that row as well as `kept`, and M11 alone leaves it without the key. M11 is killed by the claim-type `[own]` case, which calls `record` with a judged judgement (O15). Section 7's absence list is corrected. The preparation test's red-before and M23 read "no settlement row is written" (O13, O15). The earlier "`settled.error` is `UNAVAILABLE`" is deleted: the row assertion fails first, and the tool's error was not observed.
- **R18 (item 4). `_joined` has three callers.** They are `_record_text`, `_episode_text` and `_event_text` (`retraction_rule.py:261`, `:266`, `:277` in the oracle copy), not two. A12 is corrected; its FOUND already named three.
- **R19 (status, rule (l), the base's warnings).** The header, the test count and section 7 point to O12, O13 and O17; the counts in section 6, P-T1 and the PR body match O12.
  - Rule (l), Grep of the oracle's `src/` and `tests/`: `_text_of`, `_record_text` and the two new warning texts appear only in `retraction_rule.py` and the new test file. `SourceVerdict(` appears in other tests only at `test_ad1427_s2b1...:528` (three positional arguments, in the focused command, green). The other `_episode_text` (`test_ad1156_plan_mode_learning.py:303`) and `_joined` (`test_ad1198_peer_reset.py:142`, `test_bf885_identity_db_units.py`) are local helpers of those modules.
  - The base's `exc_info=True` warnings: a candidate for #2075's follow-up list (R11).
  - Batch: S4's P-T1 and P-T2 anchor only on the two headings, so the revision of S2b3's P-T1 changes no S4 block.

**Revision note of review round 3 (text only; one docstring phrase in P-RR2):**
- **R20.** The statements of the cut's loss (P-RR2's docstring, P-T1, section 10 item 4, section 17 item 2, R9, R15) now speak of a figure that occurs only past the cut or only in the dropped run. Section 3's bound and warning sentences, R4, R14, R16 and R19 point to O12, O14, O17 or R11 instead of restating them; section 3's line anchors are replaced by the function names; R19's base-warning bullet is reduced to a pointer; O17 points to O10's terms. Then: R15's "unchanged" sentence is replaced by a pointer to this note; P-T1's sentence on the cut's loss takes the docstring's words; section 3's scan counts and R12 (a)'s counts point to O14; R12's S2b3 sentence is a pointer with no example string.

## 19. Not verified in this call, and decisions

**Not executed (the bridge denies these; the orchestrator runs them on the build):** the added and removed split of `git diff --numstat`, the sha256 of the three files, `ruff check`, `git diff --check`, `gen_ad_ledger.py` with `--check`, and the nine-check preflight. No test in the focused command reads `PROGRESS.md`, `DECISIONS.md` or the ledger pair (grep of the six files: none), so the regeneration changes none of their results. **Not established:** whether `docs/research/crew-belief-consistency.md` (unpushed) holds anything on the reader.

**What S4 shares with S2b3, and the batch (question 6).** Shared files: `src/probos/cognitive/retraction_rule.py`, `PROGRESS.md`, `DECISIONS.md`, and the regenerated ledger pair. Not shared: `cognitive_agent.py`, `proactive.py` (S2b3's), `tools/belief_conflicts_tool.py` (S4's). S4 relies on S2b3's **P-RR2** (`import re`, held in S4's P-RR3 SEARCH) and on nothing else of S2b3. No S4 hunk overlaps an S2b3 hunk, and S4's tracker blocks use the same SEARCH as S2b3's, so S4's entries land above them. Order: S2b3's commits, then S4's; one gate (`2075-s2b3-s4`) and one PR for both is the recommendation (two coupled slices of one AD, Batched execution). If S2b3's oracle changes its P-RR2, only S4's P-RR3 needs a revision.

**What completes #2075 (question 4).**
- Acceptance line 1 (hold both, shown next cycle): S2b2 (its T1 through the agentic executor). Line 2 (unsourced does not settle; sourced does, logged with the source): S2b1 (its acceptance test, through S2a's holder and the registry). Line 3 (the divergence advisory not raised again for an open, unchanged pair): S3 (in the frozen batch; its evidence is on its PR).
- Line 4 (a Ship Trial against the 2026-11-28 retraction scenario): measurable only in the Ship Trial of #1123. **Decision (inside the envelope; no "still requires the Captain" condition is met: the trial is still required, only its owner changes):** on S4's merge the orchestrator records on #2075 that line 4 is measured under #1123, links the trial's setup (all three settings armed: `open_conflicts_enabled` true, `retraction_rule` shadow, then enforce), and names what to read: settlement rows' `sources` reasons (S2b1), the share of `not_found` episode sources (S2b3), and `support` (this slice).
- The issue's Design line "Persistence: it survives a restart and stasis": met for a stop that reaches the AD-573 freeze (S1's entries freeze with working memory, S2b1's test `test_a_settled_entry_keeps_its_side_and_sources_through_the_freeze_and_restore`). Not met for a crash or for the ten of 22 logged stops BF-1047 counted. That is #2106's; #2075 records the dependency and does not wait on it, since no acceptance line names it.
- Still unbuilt of the issue's Design after S4: "an independent reader settles it" in its settling form (S4b, gated on the trial's data) and a `state:` source (S4c). Neither is in an acceptance line. **Recommendation:** after S2b3 and S4 merge, complete #2075 with the evidence above, and file S4b and S4c as their own issues only when their triggers hold (S4b: the trial's `support` data; S4c: an addressable state read, AD-1421 or a vessel-clock read), rather than keeping #2075 pending on them.

**What a crash loses today, and what the Captain sees (question 5, the freeze).** Held conflicts live in working memory and freeze with it at a stop that reaches `shutdown.py:2162-2181`. A crash, or a stop that ends before the freeze, loses every hold and settlement of that session from working memory. The next boot restores the last frozen snapshot (`finalize.py:6831-6869`) if a session record from an earlier stop remains. A conflict settled after that snapshot can then show as held again (blind spot 5). The settlement and hold rows in the EventLog are not lost, since each row is written at the time of the call. The Captain sees the restored list in the crew's context and the full history in the event log; after #2068 the stasis record says when the previous stop was unclean.

**What the Captain sees and does after the merge (question 5).** Every flag off: nothing changes. Armed for the trial (`belief_revision.open_conflicts_enabled: true`, `retraction_rule: shadow`): each settlement row that adopts the other claim on a counted source carries `support` beside `sources` in its `data` (category `belief_revision`, event `held_conflict_settle`). Where to read it (R12): an agent's `event_log_query` answer (each row's `data`, `event_log_query_tool.py:220`), or the `data` column of the `events` table in the vessel's EventLog database (`event_log.py:78`, `:570`); `/log belief_revision` shows each row's detail (`settled other counted 4/5`), not `support` (`panels.py:476-483`). Reading it: `contains` beside a counted source is a citation that at least holds the figure; `lacks` is a counted citation that does not hold it (the R5 gap), the share to watch; `no_figure` means the claim had no figure to check; `not_read` beside a `counted` source means its text could not be prepared (a WARNING names the kind). A follow-up candidate, not built: `support` in `/log`'s table.

**Decisions that meet a "still requires the Captain" condition.**
1. **None in this slice's build.** It weakens no control (the reader only records), adds no spending or dependency, and changes no persisted schema incompatibly (one optional key in rows of an existing event).
2. **After the trial, for the Captain (not now):** whether `enforce` should also refuse a settlement whose counted sources all `lack` a figure-bearing claim. This would tighten what `enforce` refuses, and arming it is the Captain's like every mode. **Recommendation:** decide on the trial's `support` counts; if `lacks` is common among counted sources, a deterministic gate before any model reader (S4b), because it costs nothing per call.
3. **Pending since S2b1, unchanged (packet decision 8): whether a Captain-labelled message counts as a source** (`captain_counts_as_source`). New fact for that decision: the HXI direct-message route `POST /api/agent/{agent_id}/chat` (`routers/agents.py:2966-2967`) has no `require_crew_scope` dependency (A6), so the runtime's `captain` label is written for any caller that reaches the API, even when a crew-scope token is configured. "Authenticated" is not available as a narrower variant today. **Recommendation:** keep the default false. The orchestrator should check whether this route's lack of a crew-scope check is already tracked, and file it if not (it is outside #2075). This contract does not change it.

**Required of the orchestrator after this call:** create the oracle tree and run section 18; on the build, the focused command, the hashes, `gen_ad_ledger.py` (then `--check`) and the preflight. No config regeneration (no field).
