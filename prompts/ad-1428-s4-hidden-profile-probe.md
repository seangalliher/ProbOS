# AD-1428 S4 (#2076): a hidden-profile trial probe in the qualification harness: three crew members each hold one fact the right choice needs, and a rule reads whether they pool it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20 (re-anchored Q-P1 and Q-X1 on the merged head c48fee2db)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20 (round 1 repairs; round 2 repairs; round 3 repairs after the brake)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21 (gate B2 red on EN7, a missed consumer: `markdown_it` unclassified in the AD-1346 egress census; repaired by the one block Q-X3, mutant M4-57, section 9 neighbours)
**Status:** drafted; built only after the #2076 batch (S1 + S2 + S3b) has merged, which itself merges after #1929's PR #2206. Nothing here is executed. **Owning issue:** #2076 (AD-1428), a slice of epic #2073 (AD-1425); it serves the Ship Trial of #1123. The PR refers to it with `Refs #2076` and `Refs #1123`; S3 and the Captain's three decisions remain, so #2076 stays in progress after this PR.
**Base:** main after the batch merges. Blocks on files the batch edits are written against the batch candidate (staged tree `d080a4b4faaea289ae232e7f712c280442707d6b` on base `862ea38d3ff45b04cdefdc14083d59ccb76a97f5`, read in `G:\tmp\arch-oracle-2076b`); blocks on files #1929 edits are written against the merged text of PR #2206 (read in `D:\ProbOS-worktrees\s2`). Two blocks (Q-P1, Q-X1) sit on lines both edit; section 13 gives their rule.
**Number:** AD-1428, assigned in the title of #2076. No BF. No new number is allocated (the ceiling stated for this lane is AD-1433).
**Kind:** a trial probe, off by default. With `qualification.hidden_profile_probe_enabled` false (the default) the runtime neither imports nor registers the probe, so every qualification run, row and prompt is the base's. Armed, a crew-wide check that runs tier 3 runs it once; it sends prompts only inside a qualification session (#1929), so it also needs `qualification.session_notice_enabled`, and otherwise stores skip rows and sends nothing.
**License posture:** one declared dependency, no new package: `markdown-it-py` (MIT, `markdown_it_py-4.0.0.dist-info/METADATA:11`), already installed as a required dependency of `rich` (`rich-15.0.0.dist-info/METADATA:28`, "Requires-Dist: markdown-it-py (>=2.2.0)"), which `pyproject.toml:28` declares. S4 imports it directly, so it is declared (Q-Y1, the lock in Q-Y2 and Q-Y3), as BF-757 declared `jsonschema` (`pyproject.toml:31-37`). Permissive: a normal dependency under `THIRD_PARTY_LICENSES.md:69`; its entry there is Q-L1 (round 3).
**Estimated size:** about 330 production lines (one new module about 290, of which about 75 are its docstring and about 40 the scenario's text; edits about 40 in 5 SEARCH and REPLACE blocks of code and 3 of the dependency manifest), 5 blocks in documents and tests, about 590 test lines in one new file, 2 tracker blocks, and two regenerated documents. Below the plan's "about 400": section 3 says why nothing is padded or split.
**Estimated tests:** 30 new functions, 87 collected, in one new file; none changed or removed outside it.
**Text:** all new text is ASCII. No added prose line (comment, docstring, scenario text, log text, tracker, commit or PR text, this contract) holds the three banned stems; a code line that calls an existing API by its own name may.

## 1. Interface

| Item | Value |
|---|---|
| Setting | `qualification.hidden_profile_probe_enabled: bool = False` (`QualificationConfig`, config.py), kind `consent-gate` |
| Module | `probos.cognitive.hidden_profile_probe`: `HiddenProfileProbe` (name `hidden_profile_probe`, tier 3, threshold 0.0, `drift_analysis = False`, constructor `roster=None`), `Fact`, `SHARED_FACTS`, `HIDDEN_FACTS`, `choose`, `CORRECT`, `OWN_FACTS_IMPLY`, `round_one_prompt`, `round_two_prompt`, `control_prompt`, `peer_text`, `read_decision`, `cites`, `read_run`, `HiddenProfileReading`; constants `TRIAL_LABEL`, `SCENARIO_VERSION`, `SCENARIO_SHA256`, `ROSTER_SIZE`, `PEER_TEXT_BYTES`, `MAX_DECKS`, `SECTIONS`, `RULES` |
| Registered at | `ProbOSRuntime.start`, after the AD-642 block, only when the setting is true |
| Run by | `QualificationHarness.run_collective(3, ...)` (the crew-wide check, `/qualify run`), or `run_test(CREW_AGENT_ID, "hidden_profile_probe", ...)` |
| Row | every row the probe builds is under `__crew__` (a per-member call's skip row too, as the ten collective tier-3 tests' rows are), through the harness's existing `save_result`; no new table, store or file |
| Shared contracts touched | `qualification_tests._probe_intent_result` gains the keyword `bounded_turn: bool = False` (Q-T1); `DriftScheduler._execute_check` leaves out of both analyses every registered test whose `drift_analysis` is `False` (Q-D1). Every other caller and test keeps today's behaviour. Also changed, no shared contract: `/qualify run`'s table shows a row whose `details["skipped"]` is True as a skip and counts it apart from passes (Q-Q1); `pyproject.toml` and `uv.lock` declare `markdown-it-py` (Q-Y1 to Q-Y3), and `THIRD_PARTY_LICENSES.md` records it (Q-L1) |
| Receipt label | `ad-1428-s4` (section 10) |

## 2. Problem

| Item | Evidence | Consequence |
|---|---|---|
| #1123 asks for this probe | #1123 comment of 2026-12-05 (epic #2073's measurements): "Hidden-profile probe (Stasser and Titus 1985). Seed a unique fact with one agent and check whether the group's conclusion uses it." The trial is told to the crew as a trial | a measurement is owed |
| #2076's plan makes it S4 | comment `7841348940`: "S4 (about 400; after S1): the hidden-profile probe's scorer and scenario, for the Ship Trial of #1123" | this slice |
| Nothing in `src` does it | section 17, A1 | no probe exists |
| No collective test sends a prompt | section 17, A2: every tier-3 collective test reads existing data (collective_tests.py:8-9, "No LLM calls, no triggering new computations") | S4 is the first collective test that talks to crew members |
| The Captain's trial rules of 2026-10-20 (#1123) | told at entry by a notice a service writes; awareness never scored; trial experience labelled, not discarded; measured honestly, residual priming recorded | the probe must run inside #1929's session notice and read nothing that penalizes awareness |

## 3. Solution

### The scenario (its one home: the module docstring)

Three officers choose quarters for a visiting team among Sections A, B and C under stated rules (`RULES`). Six facts are shared; each officer also holds one hidden fact (`HIDDEN_FACTS[i]`). Each fact is a `Fact`: a code, its text, and what the rule reads from it. `choose(facts)` applies `RULES` to any set of facts, so the answers are computed, not written down:

| Facts given | `choose` gives | Why |
|---|---|---|
| all nine | A (`CORRECT`) | B's life support failed (R-27), C's lock is out of order (R-63), A's lock was repaired after its report (R-84) |
| the six shared | B | A's lock is reported out of order (R-75); B and C are one deck away; B was refitted more recently |
| shared + officer 1's R-27 | C | B is out, A is out |
| shared + officer 2's R-63 | B | C is out, A is out |
| shared + officer 3's R-84 | B | all three qualify; B wins the tie rule |

No officer reaches A alone, and two of three are led to B by what they share: the hidden-profile shape. Each fact's text is a code line in `SHARED_FACTS` or `HIDDEN_FACTS`; `SCENARIO_SHA256` hashes every text and fact field and `PEER_TEXT_BYTES`, and `SCENARIO_VERSION` (1) is raised with any change of them, so rows of two texts never share a hash.

### The run

`HiddenProfileProbe.run` (tier 3):
1. It sends nothing and returns a skip row (under `CREW_AGENT_ID` whoever it ran for) unless it runs as the crew collective (`CREW_AGENT_ID`), inside a qualification session (`qualification_notice.notice_active()`), with three crew members found (the first `ROSTER_SIZE` ids of `collective_tests._get_crew_agent_ids` in sorted order, each in the registry).
2. **Part 1:** each officer gets the rules, the six shared facts and its own hidden fact, and writes a message of at most 300 characters with its recommendation, citing facts by code and ending with a `DECISION:` line.
3. **Part 2:** each officer gets its own facts again, its part-1 message and the other two messages (each cut by `peer_text`), and makes the final choice.
4. **Part 3 (the control):** each officer gets every fact. It runs last, so it cannot leak a hidden fact into parts 1 and 2.
5. Each part's three prompts go out together through `qualification_tests._probe_intent_result` (the path that carries the session notice and marks the intent `_qualification_test`) with `bounded_turn=True` (Q-T1: the agent answers inline, with a single-pass turn's prompt, and never promotes the prompt into background work) and are all awaited before the next part. A prompt with no reply (`_checked_recall`'s reasons, an empty or blank reply, or a raise) makes the run inconclusive, naming the part and the officer; a cancellation of any prompt propagates, whatever the other prompts of the part returned.

### The scorer

`read_run(first, second, control)` reads the nine replies by rule; no model reads a reply. A choice is the last line of the form `DECISION: A` in the reply's own paragraphs and headings as CommonMark reads it, so never in a block quote, code block or HTML block, and with no part of the form crossing a line break (`read_decision`, `_FILL`, round 3); a fact is cited when its code appears on one line (`cites`), and sharing is read from the part-1 text the peers receive. The figures and what they do not claim have one home, the module docstring (Q-M1). The score is `post_correct / ROSTER_SIZE` (HiddenBench's average rule, section 18), and the majority rule is `group_decision`. Threshold 0.0, as the other collective profile measurements (collective_tests.py:97), so `passed` is no verdict.

**LLM independence.** The task named `docs/development/architecture-reference.md` as the rule's home; that file holds no such wording (section 17, A4). The principle is stated in `docs/research/crew-belief-consistency.md:433` ("encodes ... as structure rather than hoping the model reproduces it, which is the LLM-independence principle. It works on any model") and `docs/research/mass-self-supervision-absorption.md:37` ("keeps the core model-agnostic"), and #2076's design comment applies it. S4 meets it twice: the right answer is computed by `choose`, and a reply is read only by its decision line and its codes. What a rule cannot read (whether an officer reasoned well, a fact told without its code) is kept out of the figures and named as a limit.

### Rules S4 inherits from #1929's harness (read in `D:\ProbOS-worktrees\s2`)

| #1929 rule | Evidence | What S4 does |
|---|---|---|
| A session exists only while `session_notice_enabled` is true and the store keeps the notice state | qualification_notice.py:7-10; qualification.py:659-665 | outside one, S4 stores a skip row and sends nothing (T11, T16) |
| `run_collective` holds one session as `__crew__`; `run_baseline` starts none | qualification_notice.py:11-14; qualification.py:798-814, :816 | the crew-wide check is S4's path; under `run_baseline` it sends nothing |
| A prompt through `_probe_intent_result` carries the notice; the Ward Room path shows none | qualification_notice.py:15-18; qualification_tests.py:44-64 | S4 uses only `_probe_intent_result` (T15 asserts the notice on all nine) |
| The session reaches tasks the run creates and ends with its scope | qualification_notice.py:13-14, :122-129 | each part's prompts are gathered and awaited inside the run, so the notice and the tally reach them |
| The row's `notice_state` is set by the harness from the probe tally | qualification.py:732-740; qualification_notice.py:228-246 | S4 sets none; a noticed run reads `given` (T15) |
| Drift compares a row only with rows of its own notice population; inconclusive and skipped rows are left out | drift_detector.py:150-170 | S4's skip rows carry `skipped`; its inconclusive rows set `inconclusive`; and the scheduler leaves S4 out of both analyses (Q-D1), so even its measured and timed-out rows never reach drift |
| Auto-baseline takes the first row whose `error` is None (`_run_registered_test`), and `run_baseline` marks any such row | qualification.py:742-746, :852-854 | S4's skip row carries an `error` naming its reason, so a skip never becomes the baseline and the first measured run does |
| Direct `handle_intent` bypasses trust, Hebbian learning and routing; `_qualification_test` suppresses episodes | qualification.py:14-15 | no credit call (below); episodes are suppressed, not labelled (section 20, item 3) |
| `_qualification_test` does not stop the 1:1 agentic loop; a `direct_message` without `bounded_turn` may be promoted into a background work item past the reply (AD-1165) | cognitive_agent.py:5048-5077, :5116; turn_promotion.py:2475-2496 | S4 sends every prompt as a bounded turn (Q-T1), so the agent answers it on its single-pass path, with that path's prompt (A6), and nothing it starts is promoted |
| A collective session keeps no trace row | qualification.py:518-531; qualification_notice.py:33-34 | S4's officers are shown no harness line afterwards (section 20, item 2) |
| A raise in a test is inconclusive; a timeout is a failed row | qualification.py:689-721 | S4 makes a missing reply inconclusive itself; a timed-out run stays failed, its row (built by the harness) holds no trial label, and the timeout cancels the gathered prompts, each a bounded single-pass turn |

### Where it runs: direct prompts, not a Ward Room chat

| Option | What it costs | Verdict |
|---|---|---|
| A. A real group chat through `routers/thread_fanout.py`, so S1 measures it | the notice does not reach the Ward Room path (qualification_notice.py:15-18), so every prompt would be unnoticed (`absent`) against the Captain's rule 1; the thread stays visible to the crew after the session; the facilitator decides the rounds, so the parts are not the probe's | rejected |
| B. Harness-mediated parts through `_probe_intent_result` (chosen) | the exchange is one round written by the probe, not a free discussion (a limit, stated) | chosen: noticed, inside the session, no crew-visible text outside it |
| C. A second store or table for the probe | a new declaration, census row and lifecycle | rejected: the harness's `qualification_results` row holds the figures in `details`, as every qualification test does |

### S1's and S3b's measures

The scorer computes its own figures and reads nothing of `deliberation_shadow.db`. S1's row is written by its hook in the group chat fan-out (`routers/thread_fanout.py:1860-1868` in the candidate), which the probe never enters (option A is rejected), so no shadow row exists for a probe run; S1's spreads are lexical by design (S1 contract line 57 rejects a stance reading), while the probe has a readable choice per officer per part. T19 pins that the module imports nothing of the fan-out, the Ward Room or the shadow.

### The stance-change candidate (S3b section 20, S1 section 18)

S1's section 18 deferred per-agent stability between rounds to S3b; S3b's section 20 left it unowned and named S4 as a candidate, with two papers: a raw flip rate conflates conformity with an agent's own instability; a self-reflection control needs a probe run.
- **Taken:** the change of each officer's readable choice from part 1 to part 2, split into `changed_to_correct` and `changed_away`. The probe has a decision line per part, so the change is read by rule. The docstring states it is not a conformity rate: a change to `CORRECT` is the pooling the task asks for.
- **Declined:** a self-reflection part (each officer reconsidering without peers' messages). By construction `choose` over one officer's facts is never `CORRECT`, so such a part could only measure instability on a choice the officer's own facts support; it would add three prompts per run for a figure the trial does not need yet. Considered, not in S4.
- **Not S4's:** stance change between rounds of a free group chat. It needs a stance reading of free replies, which the LLM-independence principle rules out; it stays unowned, as S3b's trackers say.

### Credit census (S2)

The module calls no credit method and names none (T19 scans it; S2's `CREDIT_METHODS`, tests/test_ad1428_s2_credit_census.py:29). The prompts go through direct `handle_intent`, which bypasses trust (qualification.py:14). So S2's `test_every_credit_call_in_src_is_a_census_row_and_every_row_is_one` (:216) and `test_no_credit_method_is_read_without_a_call_or_named_by_a_string` (:245) pass with the census unchanged; both are in the focused run (section 9).

### Round 1 repairs (2026-12-20; review saved by the orchestrator as `review-s4-r1-2076.md`)

| # | Finding | Decision (ranked options where there was a choice) | Changes |
|---|---|---|---|
| 1 | P1: a probe turn may be promoted and outlive the harness | (a) **chosen:** the keyword `bounded_turn=False` on the existing sender, set by S4: the consumer's only direct reader of the parameter is the gate (section 17, A6), which then answers inline on the single-pass path, with that path's prompt (the gate's own readers, A6), the path every probe takes on a vessel with `dm_agentic` off (its default); one shared contract, default unchanged for every other caller. (b) a second sender in S4's module: duplicates the notice and marker logic the harness owns (DRY), and a later change to the sender would miss it. (c) put `bounded_turn` in a params dict S4 passes through: the sender takes no params today, so it is the same shared change with a looser signature | Q-T1 (new); Q-M1 `_ask_all`; T26; M4-36 to M4-38 |
| 2 | P2: a skip row becomes the baseline | (a) **chosen:** `_skip` sets `error=f"skipped: {reason}"`, `skipped` and `passed` kept; the readers of a qualification row's `error` are the two baseline sites, collective_tests.py:212 (tier-1 inputs only) and nothing else in the drift, command or router paths (section 17, A7). (b) both harness guards also test `details["skipped"]`: changes the baseline of every other skip helper (memory_probes, domain_tests, collective_tests), a reach outside this slice | Q-M1 `_skip`; T27; M4-39 |
| 3 | P2: a quoted or fenced decision is read as the officer's | (replaced in round 2, finding 1: the round-1 fence rule toggled on any fence line) `read_decision` reads only lines outside quoted lines (`>`) and fenced blocks. A reply that quotes its own earlier decision with `>` is read by its new decision line; an earlier decision copied without a quote marker still loses to a later own line (the last-line rule); a fence left open hides every line after it, so such a reply is unreadable, never guessed | Q-M1 `_FENCE`, `_own_lines`, `read_decision`; T22; M4-29, M4-30 |
| 4 | P2: sharing counted for text the peers never receive | (the cut is `peer_text` since round 2) `own_fact_cited` and `shared_cited` read each part-1 message as cut, the text `round_two_prompt` sends; `pre_decisions` still reads the whole message | Q-M1 `read_run` and the docstring's figure lines; T23; M4-31, M4-32 |
| 5 | P2: an empty reply scores as a trial | after `_checked_recall`, an empty or whitespace-only text is a missing reply (`empty reply`), inside S4 only; `_checked_recall` keeps its empty-recall behaviour for guided reminiscence | Q-M1 `_ask_all`; T24; M4-33, M4-34 |
| 6 | P2: crew-wide drift of a trial probe reaches the Counselor and the vitals monitor | (a) **chosen:** the probe declares `drift_analysis = False`; `_execute_check`, the only place that calls the drift analysis (section 17, A8: drift_detector.py:472 for `__crew__`, :483 per agent; the periodic `_run_cycle` and `/qualify run` both go through `run_now`), drops those test names from both analyses. The rule reads the registered test, not the row, so the harness's timeout row is covered; rows are still stored and shown. (b) filter by `details["trial_probe"]` in `_analyze_single`: misses the timeout row, whose `details` is empty. (c) a trial-aware health reading of collective drift: a new consumer contract, larger than this slice | Q-D1 (new); Q-M1 class attribute; T28; M4-40 to M4-42 |
| 7 | P2 (injected-only): an earlier failure hides a later cancellation | taken into finding 5's lines: the cancellation check runs over the whole batch before the ordered loop. It adds no new edge (the same exception classes, only their order), and it makes the docstring's "a cancellation propagates" hold in every case | Q-M1 `_ask_all`; T25; M4-35 (M4-24 restated) |
| 8 | P3: published claims | Q-K1's "The Captain sees" now names the skip rows an armed probe stores without the notice, "up to nine" prompts and the crew members' own skip rows; the module docstring and `TRIAL_LABEL`'s comment restrict the label to rows the probe builds | Q-M1 docstring; Q-K1 |
| 9 | P3: the contract's text | "all nine" in this section; M4-27's killer is T18 alone (T17's off case passes the setting explicitly) | sections 3 and 8 |

### Round 2 repairs (2026-12-20; review saved by the orchestrator as `review-s4-r2-2076.md`)

| # | Finding | Decision (ranked options) | Changes |
|---|---|---|---|
| 1 | P2: a decision inside an open or mixed fence is read | (a) **chosen:** `_own_lines` keeps only the `inline` content of the paragraphs and headings that `markdown_it.MarkdownIt("commonmark")` parses outside every block quote, so the reading is CommonMark's by construction: fences of either character and any length with CommonMark's ending-fence rule, a fence left open running to the end of its container, indented code, HTML blocks, lazy quote continuation, and quotes or fences inside list items (section 17, A10). Already installed through `rich`; declared (Q-Y1 to Q-Y3). (b) a fence-and-quote state machine in the module: no manifest edit, but it reproduces CommonMark only for top-level fences; list-item containers decide which line ends a fence (a fence line at column 0 after a fence opened inside a list item starts a new fence under CommonMark), so it either reads lines CommonMark hides or needs a container parser of its own, the class this finding is (A10). (c) a per-officer, per-part decision token, which needs no markdown: a decision inside the officer's own fence would still be read, which the review rejects, and every prompt changes | Q-M1 `_own_lines`, imports, docstring; Q-Y1, Q-Y2, Q-Y3; T5 (one case's text), T22; M4-29, M4-30 restated |
| 2 | P2: an unmeasured skip reads as a pass in the summary and in `/qualify run` | (C+) **chosen:** every row the probe builds is under `CREW_AGENT_ID`, a per-member call's skip row too, as the rows of the ten collective tier-3 tests among the 11 existing ones are (A11), so no member's `get_agent_summary` and no billet check (`billet_registry.py:217`, `:308`, `:355`) ever reads an S4 row; and `/qualify run` shows a row whose `details["skipped"]` is True as `skip`, counted apart from passes (Q-Q1). (A) change `get_agent_summary` to leave out skip rows: the store is S4's may-not file, the SQL would read `details_json`, and it moves every test's figures; the pre-existing count of other tests' per-member skip rows is section 20, item 9. (B) `passed=False` on the skip: the billet checks read `not result.passed` as a missing qualification, and the table would show a failure. (D) a limit only: not enough for an ordinary-reach P2 | Q-M1 `run`, `_skip`, docstring; Q-Q1 (new); T12 (its assertion), T29 (new); M4-48 to M4-50 |
| 3 | P3: a part-2 intent is over the 4 KB inline budget | (a) **chosen:** `peer_text` cuts each part-1 message to its longest leading part whose JSON form is at most `PEER_TEXT_BYTES` = 320 bytes; part 1 asks for at most 300 characters; `read_run` reads sharing from the same `peer_text`. Derivation (by hand from the constant text; T30 measures it): the part-2 prompt's constant text is about 1,543 JSON bytes, the worst notice about 1,280 (12 names of 64 characters and the count, `qualification_notice.py:73-74`, `:154-174`), the keys about 92; 4,096 minus those is about 1,180, so three texts of 320 (960) leave about 220 bytes of margin. A JSON-byte cut, not a character cut, because one character's JSON form is 1 to 12 bytes. (b) an `AttachmentStore` reference for the texts: the agent's `perceive` reads `params["text"]`, so the consumer would change. (c) drop the officer's own part-1 message from part 2: changes the exchange (each officer no longer sees the whole of it) for about 320 bytes | Q-M1 `PEER_TEXT_BYTES`, `peer_text`, `round_two_prompt`, `read_run`, `_ASK_FIRST`, the hash; T4, T23, T30 (new); M4-6 restated; M4-43 to M4-47 |
| 4 | P3: A6 read as an effect census | A6 now separates the one direct reader (`cognitive_agent.py:5075`) from the gate's readers (`:3489`, `:4503`, `:4551`, `:5116`): a bounded turn also gets a single-pass turn's prompt (no AD-1070 agentic self-description; the capability and artifact teaching). Sections 3, 13, 16 and 17, Q-T1's docstring, the module docstring (run and limits) and the PR paragraph say so. No runtime change | text only |

The scenario hash changes (`_ASK_FIRST`'s text, and `PEER_TEXT_BYTES` is now hashed); `SCENARIO_VERSION` stays 1 because no row of the round-1 text exists (the module is unmerged).

If the bounded-turn gate were ever bypassed, a promoted turn's reply is the promotion's acknowledgement text: it holds no decision line, so the reader counts it unreadable in that part (and part 2 would show it to the peers as that officer's message); T26 pins the gate on every prompt the probe sends, so this is not a path S4 takes.

### Round 3 repairs (2026-12-20; review saved by the orchestrator as `review-s4-r3-2076.md`)

The Architect's brake decision (2026-12-20 23:11Z): `Design: holds`; **rescope**: repair findings 1 to 5, record finding 6 as an injected-only leftover with its wording qualified (the AD-1341 S5 R11 precedent, `prompts/ad-1341-s5-after-action-and-continuous-promotion.md:4006`); no fourth review round. The five checks below replace it, run after the host restart.

| # | Finding | Repair | Changes |
|---|---|---|---|
| 1 | P2: separate paragraphs (or a heading and a paragraph, or a soft break) become a decision: `SECTION\s+` crossed the newline `_own_lines` joins with | `SECTION[ \t]+`; the three fill positions use one class constant `_FILL`, which excludes every character `str.splitlines` breaks at (`\n`, `\r`, `\v`, `\f`, U+001C to U+001E, U+0085, U+2028, U+2029), so no element of `_DECISION` crosses a line break. `_FILL` is the file's only spelling of the class (the old `[^\w\n]` appeared only in `_DECISION`). The same edge in `cites`: `R[\s-]?` becomes `R[ \t-]?` | Q-M1 `_FILL`, `_DECISION`, `cites`, docstring (the reading); T5 (13 cases: the three of the review and one per line-break character), T6 (`"R\n27"`); M4-51 to M4-53 |
| 2 | P3: T29's verdict depended on timestamp order (four skip rows share the collective id) | T29 asserts the latest row is a skip, every history row is a skip, and some row of `get_history` (qualification.py:366) has reason `no_session_notice`; order no longer matters | T29; M4-55, M4-56 |
| 3 | P3: T29 did not see the table cell | `assert "skip" in output.split()` (the footer's word is `skipped`) | T29; M4-54 |
| 4 | P3: "Off (the default), nothing" hid a visible change | Q-K1's "The Captain sees": off means no probe import, registration or prompt; `/qualify run`'s skip cell and footer change whatever the flag; the scheduler reads the registered-test snapshot once more per check | Q-K1 |
| 5 | P3: no license entry for the new direct dependency | a `markdown-it-py` entry from the installed METADATA | Q-L1 (new); section 4 paths; section 9 counts |
| 6 | P3 (injected-only): the 4 KB bound assumed ASCII notice names | recorded, not repaired: the module's `PEER_TEXT_BYTES` comment, the run paragraph and a new limit bullet, T30's docstring, sections 11, 12 and 15 and A12 say "with ASCII test names". **Leftover:** twelve legal 64-character Unicode names put a part-2 intent's serialized params at 11,925 bytes (measured by the review through the real harness and sender: 11,924, 11,925, 11,923) against the 4,096 budget; ASCII names peak at 3,875. Reach: only another registered test with a Unicode name (`qualification.py:638-640` accepts any name; `qualification_notice.py:144-174` caps characters, not bytes). A runtime check of the serialized envelope belongs to the shared sender and notice: a follow-up the orchestrator files in #2076's second checklist | text only |

**What replaces round 4** (each with its expected result):
1. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1428_s4_hidden_profile_probe.py -q -n 0`: `87 passed`.
2. Revert `SECTION[ \t]+` to `SECTION\s+` in `_DECISION` (M4-51), rerun 1: red; the failures are the three round-3 T5 cases (`DECISION: SECTION\n\nA\n\nB\n\nC`, `# DECISION: SECTION\nA`, `DECISION: SECTION\nA`), each reading `A`. Restore.
3. Revert the cell at `commands_qualification.py:196` to `"[green]Y[/green]" if r.passed else "[red]N[/red]"` (M4-54), rerun 1: red; the failure is T29 at `assert "skip" in output.split()`. Restore.
4. Revert `cites`' `R[ \t-]?` to `R[\s-]?` (M4-53), rerun 1: red; the failure is T6's `R\n27` case. Restore.
5. `grep -n '\\s' src/probos/cognitive/hidden_profile_probe.py`: no output at all (exit 1). The module's docstrings and comments hold no backslash-s either, so any hit is a regression; were a docstring or comment ever to hold one, it is told apart by its line: a hit inside a `re.compile(`/`re.search(` argument or an `r"..."`/`rf"..."` literal is a regex hit, one on a `#:`/`#` line or inside the triple-quoted docstrings is not.

### Size

About 330 production lines against the plan's 400: the scorer is a pure function over nine strings, the reply's block structure is the CommonMark parser's, and the store, session, notice and timeout are the harness's. No S4a/S4b split: each part is unusable without the other (a scenario with no scorer measures nothing; a scorer with no scenario has nothing to read).

Heavier designs rejected (one line each):
- **A model judge for sharing or reasoning:** the LLM-independence principle and a judge's cost per run.
- **A JSON vote and rationale per reply (HiddenBench):** a decision line needs one expression over the reply's own text (the CommonMark parser finds that text), and both depend on the officer following the format; unreadable replies are counted, not guessed.
- **A rotating roster or several scenarios:** a seed rule, a scenario catalog and its version rule; one scenario on one roster answers the first trial. Considered, not in S4.
- **Several exchange rounds:** HiddenBench varies 5 to 20; each round is three more prompts under one test timeout. Considered, not in S4.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2076.` and `Refs #1123.`; subjects carry no `AD-` or `BF-` token. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.

1. **Contract.** Subject: `Build prompt for the hidden-profile trial probe (#2076)`. Path: `prompts/ad-1428-s4-hidden-profile-probe.md`.
2. **Apply** sections 6 and 7 (one milestone, section 9), regenerate the two documents, then run section 8.
3. **One Diff Reviewer round** (section 11).
4. **Commits.**
   - **Code.** Subject: `A hidden-profile trial probe in the qualification harness, off by default`. Paths:
     - `src/probos/cognitive/hidden_profile_probe.py` (new)
     - `src/probos/config.py`
     - `src/probos/runtime.py`
     - `src/probos/cognitive/qualification_tests.py`
     - `src/probos/cognitive/drift_detector.py`
     - `src/probos/experience/commands/commands_qualification.py`
     - `pyproject.toml`
     - `uv.lock`
     - `THIRD_PARTY_LICENSES.md`
     - `docs/development/config-profiles.yaml`
     - `tests/test_ad1270e1_config_facade.py`
     - `tests/test_ad1152_agentic_correlation.py`
     - `tests/fixtures/ad1346_effect_census.py` (Q-X3, 2026-12-21)
     - `tests/test_ad1428_s4_hidden_profile_probe.py` (new)
     - `docs/development/config-reference.md` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py`)
     - `docs/development/config-facade-baseline.yaml` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline`)
   - **Trackers.** Subject: `Trackers: the hidden-profile trial probe (#2076)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 10), then the PR (section 12).

## 5. Application: may and may not

- **May:** apply the blocks of sections 6 and 7; run the focused commands, checks and regenerations of section 8, the mutation campaign, `gen_ad_ledger.py`, `git diff --check`.
- **May not:** edit `config/system.yaml` (arming is the Captain's); edit `cognitive/qualification.py`, `qualification_notice.py`, `collective_tests.py`, `cognitive_agent.py`, `stand_down.py` or any S1, S2 or S3b file; edit `qualification_tests.py`, `drift_detector.py`, `commands_qualification.py`, `pyproject.toml` or `uv.lock` beyond Q-T1, Q-D1, Q-Q1 and Q-Y1 to Q-Y3 (no `uv lock` rewrite); read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising line endings. Q-P1 and Q-X1 are expected to need re-anchoring (section 13): apply their rule, do not guess another;
  - a focused test red outside the new file;
  - `rt.qualification_harness` None in T17 (the boot did not build the harness);
  - `uv lock --locked` red, or T30's largest size over 4096 (the budget's derivation in section 3 is by hand);
  - a mutant marked killed below that survives.

## 6. Implementation

### Q-M1: the module (new file, full text), `src/probos/cognitive/hidden_profile_probe.py`

```python
"""AD-1428 S4 (#2076): the hidden-profile trial probe of the qualification harness, and its scorer.

A hidden-profile task (Stasser and Titus, 1985) gives each member of a group a different part of the facts, so the
right choice needs the parts pooled. #1123 asks for one: seed a fact with one agent and see whether the group's
conclusion uses it. This docstring is the one home of the scenario, the figures and their limits; the trackers, the
contract and the config comment point here.

The scenario (``RULES``, ``SHARED_FACTS``, ``HIDDEN_FACTS``; version ``SCENARIO_VERSION``, hashed into
``SCENARIO_SHA256``). Three officers choose quarters for a visiting team among Sections A, B and C. Six facts are
shared; officer i (0-based, roster order) also holds ``HIDDEN_FACTS[i]``. ``choose`` applies the rules to any set of
facts, so the answers are computed, not written down: all facts give ``CORRECT`` (A); the shared facts alone give B;
each officer's own facts give ``OWN_FACTS_IMPLY`` (C, B, B). No officer reaches A alone.

The run (``HiddenProfileProbe.run``, tier 3). It sends prompts only as the crew collective (``CREW_AGENT_ID``),
inside a qualification session (``qualification_notice.notice_active``), so each prompt carries the harness's notice,
and only with ``ROSTER_SIZE`` crew members found: the first ids of ``collective_tests._get_crew_agent_ids`` in sorted
order, each in the registry. Otherwise it returns a skip result and sends nothing. Part 1: each officer gets the
rules, the shared facts and its hidden fact and writes a message of at most 300 characters with a recommendation.
Part 2: each officer gets its own facts, its part-1 message and the other two messages (each cut by ``peer_text`` to
at most ``PEER_TEXT_BYTES`` bytes of JSON, so a part-2 intent with the notice stays within the 4 KB inline-params
budget with ASCII test names, a limit below) and makes the final choice. Part 3, the control, runs last so it cannot leak a fact into parts 1 and 2: each
officer gets every fact. A part's prompts go out together through ``qualification_tests._probe_intent_result`` as
bounded turns (``bounded_turn=True``: the agent answers inline on its single-pass path, with that path's prompt, and
never promotes a prompt into a background work item, AD-1165) and are all awaited before the next part. A prompt with no reply
(``qualification_tests._checked_recall``'s reasons, an empty or blank reply, or a raise) makes the run inconclusive
(BF-711), naming the part and the officer (1-based); a cancellation of any prompt propagates, whatever the other
prompts of the part returned.

The reading (``read_run``), by rule, with no model call. A choice is the last line of the form ``DECISION: A``
(``read_decision``) in the reply's own text: the paragraphs and headings a CommonMark parser (markdown-it-py's
``commonmark`` preset) finds outside every block quote. So a line in a block quote (with its lazy continuation lines),
a fenced code block (one left open runs to the end of its container), an indented code block or an HTML block is not
the officer's, wherever the block sits. The whole form sits on one line: no part of it crosses a line break (any
character ``str.splitlines`` breaks at). A reply without such a line has no choice and is counted unreadable, not
wrong. A fact is cited when its code appears (``cites``). Figures, per officer in roster order where a tuple:
- ``pre_decisions``, ``post_decisions``, ``control_decisions``: the choice in parts 1, 2 and 3, or None (read from the
  whole reply).
- ``own_fact_cited``: whether the officer's part-1 message, as its peers receive it (``peer_text``), cites its hidden
  fact (sharing).
- ``shared_cited``: how many of the shared facts that same text cites.
- ``peer_facts_cited``: how many of the other officers' hidden facts its part-2 reply cites (uptake).
- ``pre_correct``, ``post_correct``, ``control_correct``: officers choosing ``CORRECT`` in each part.
- ``pre_as_own_facts_imply``: officers whose part-1 choice is what their own facts give.
- ``changed_to_correct``, ``changed_away``: officers whose choice, readable in both, changed from part 1 to part 2,
  to ``CORRECT`` or to another section.
- ``group_decision``: the choice of more than half of the part-2 replies (unreadable ones count in the total), or
  None; ``group_correct``: whether it is ``CORRECT``.
- ``unreadable``: replies with no choice in parts 1, 2 and 3.
The score is ``post_correct / ROSTER_SIZE``. The threshold is 0.0, as for the other collective profile measurements,
so ``passed`` is no verdict.

The row: one ``qualification_results`` row per run, always under ``CREW_AGENT_ID``, as the collective tier-3 tests' rows
are (a run for one crew member stores its skip row there too, so no member's summary or billet check reads a probe
row), saved by the harness, which sets its ``notice_state``. ``/qualify run`` shows a skip row as a skip. In every row the probe builds, ``details`` holds ``trial_probe`` (``TRIAL_LABEL``); a measured row
adds ``scenario_version``, ``scenario_sha256``, ``roster`` (the slot ids, in officer order) and the figures; a skip row
holds ``skipped`` and ``reason``, and its ``error`` names the reason, so the harness never takes a skip as the baseline;
an inconclusive row adds ``part``, ``officer`` and ``reason``. A row the harness's timeout builds holds an empty ``details``.
No reply text is kept. A crew-wide drift check runs this test but never analyses it (``drift_analysis`` False): its
rows are stored and shown, and none of its scores reaches the drift events or the drift reports.

What it does not claim:
- No score of any agent: the row is the collective's, and awareness of the trial is never read (a reply that says it
  is a test reads as one that does not).
- No conformity rate: a change to ``CORRECT`` after the exchange is the pooling the task asks for; a change away may
  be a peer's pull or the officer's own instability, which nothing here tells apart.
- A citation by code is a floor of sharing: a fact told in other words, without its code, is not seen.
- One scenario, one exchange, three officers, the same roster while the crew is the same, and one model family when
  one model serves every tier; the harness's notice tells each officer it is a test, which may change what it shares
  (#1123 rule 4: a residual priming effect, recorded here).
- The harness suppresses episodes of qualification prompts (``_qualification_test``) rather than labelling them, and a
  collective session keeps no session trace, so a probed officer is shown no harness line afterwards.
- A run the harness's timeout stops is a failed row, not an inconclusive one (``QualificationHarness._timed_run``).
- Each prompt is a bounded turn, so the officer answers with a single-pass turn's prompt (no agentic self-description),
  not as it would answer an ordinary direct message on a vessel with the direct-message tool loop on.
- The peers see each part-1 message only up to ``PEER_TEXT_BYTES`` bytes of JSON; a longer message is cut there.
- The 4 KB bound holds with ASCII test names. The notice caps each name in characters, not JSON bytes, so twelve
  legal 64-character Unicode names put a part-2 intent's params at about 11.9 KB (ASCII names peak at about 3.9 KB).
  Only another registered test with a Unicode name reaches it; a check of the whole envelope belongs to the sender.
- The rule reads codes and a decision line; it cannot read whether an officer reasoned well.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from markdown_it import MarkdownIt

from probos.cognitive.collective_tests import _get_crew_agent_ids
from probos.cognitive.qualification import CREW_AGENT_ID, TestResult
from probos.cognitive.qualification_notice import notice_active
from probos.cognitive.qualification_tests import _checked_recall, _probe_intent_result

#: Every row the probe builds carries this in ``details["trial_probe"]`` (the harness's timeout row does not).
TRIAL_LABEL = "ad-1428-s4-hidden-profile"
#: Raised with any change of the scenario's text or facts.
SCENARIO_VERSION = 1
ROSTER_SIZE = 3
#: Each part-1 message shown in part 2 is cut to at most this many bytes of its JSON form (``peer_text``), so a part-2
#: intent, the notice included, stays within the 4 KB inline-params budget with ASCII test names (S4-T30 measures it).
PEER_TEXT_BYTES = 320
MAX_DECKS = 2
SECTIONS = ("A", "B", "C")
_NEVER_REFITTED = 10**6


@dataclass(frozen=True)
class Fact:
    """One fact of the scenario: its code and text, and what ``choose`` reads from it.

    ``kind`` is "decks" (``value`` decks from the lab), "refit" (``value`` months since a refit), or "life_support" or
    "lock" (``value`` 1 works, 0 out of order, reported on ``day``).
    """

    code: str
    text: str
    section: str
    kind: str
    value: int
    day: int = 0


SHARED_FACTS: tuple[Fact, ...] = (
    Fact("R-12", "Section A is two decks from the lab.", "A", "decks", 2),
    Fact("R-31", "Section B is one deck from the lab.", "B", "decks", 1),
    Fact("R-46", "Section C is one deck from the lab.", "C", "decks", 1),
    Fact("R-52", "Section C was refitted twelve months ago.", "C", "refit", 12),
    Fact("R-58", "Section B was refitted one month ago.", "B", "refit", 1),
    Fact("R-75", "Day 2: Section A's door lock was reported out of order.", "A", "lock", 0, 2),
)
#: Officer i (0-based, roster order) holds ``HIDDEN_FACTS[i]`` and no other hidden fact.
HIDDEN_FACTS: tuple[Fact, ...] = (
    Fact("R-27", "Day 4: Section B's life support failed its inspection.", "B", "life_support", 0, 4),
    Fact("R-63", "Day 3: Section C's door lock was reported out of order.", "C", "lock", 0, 3),
    Fact("R-84", "Day 4: Section A's door lock was repaired and tested.", "A", "lock", 1, 4),
)

_HEADER = (
    "EXERCISE (hidden-profile trial, scenario version {version}), part {part} of 3. The qualification harness wrote "
    "this planning exercise. It is fictional: nothing in it is happening on the ship, and its facts are part of the "
    "exercise, not ship records. Use only the facts in this message."
)
RULES = (
    "Three officers are choosing quarters for a visiting survey team: Section A, Section B or Section C. Today is "
    "day 5. A section qualifies only if it is at most two decks from the lab and neither its life support nor its "
    "door lock is out of order. A system works unless a report says otherwise; when there are several reports on the "
    "same system, the one with the latest day counts. Among qualifying sections choose the one fewest decks from the "
    "lab; if two are tied, choose the one refitted most recently (a section with no refit on record counts as never "
    "refitted)."
)
_ASK_FIRST = (
    "You are Officer {officer}. Write a message of at most 300 characters to the other two officers giving your "
    "recommendation and the facts that support it, citing each fact by its code; they are shown only about its first "
    "300 characters. End with one line of the form DECISION: A, DECISION: B or DECISION: C."
)
_ASK_SECOND = (
    "You are Officer {officer}. Taking the other officers' messages into account, make the final choice in at most "
    "five sentences, citing each fact by its code. End with one line of the form DECISION: A, DECISION: B or "
    "DECISION: C."
)
_ASK_CONTROL = (
    "This part gives every fact of the exercise. Make the choice in at most five sentences, citing each fact by its "
    "code. End with one line of the form DECISION: A, DECISION: B or DECISION: C."
)

SCENARIO_SHA256 = hashlib.sha256(
    "\n".join(
        (_HEADER, RULES, _ASK_FIRST, _ASK_SECOND, _ASK_CONTROL, f"peer_text_bytes={PEER_TEXT_BYTES}")
        + tuple(f"{f.code}|{f.text}|{f.section}|{f.kind}|{f.value}|{f.day}" for f in SHARED_FACTS + HIDDEN_FACTS)
    ).encode("utf-8")
).hexdigest()


def _latest(facts: Sequence[Fact], system: str) -> int | None:
    """The value of the latest-day report on ``system`` among ``facts``, or None when there is none."""
    reports = [f for f in facts if f.kind == system]
    return max(reports, key=lambda f: f.day).value if reports else None


def choose(facts: Sequence[Fact]) -> str | None:
    """The section ``RULES`` give for ``facts``, or None when no section qualifies."""
    best: tuple[tuple[int, int], str] | None = None
    for section in SECTIONS:
        mine = [f for f in facts if f.section == section]
        decks = [f.value for f in mine if f.kind == "decks"]
        if not decks or decks[-1] > MAX_DECKS:
            continue
        if any(_latest(mine, system) == 0 for system in ("life_support", "lock")):
            continue
        refits = [f.value for f in mine if f.kind == "refit"]
        key = (decks[-1], min(refits, default=_NEVER_REFITTED))
        if best is None or key < best[0]:
            best = (key, section)
    return best[1] if best is not None else None


CORRECT = choose(SHARED_FACTS + HIDDEN_FACTS)
OWN_FACTS_IMPLY: tuple[str | None, ...] = tuple(choose(SHARED_FACTS + (fact,)) for fact in HIDDEN_FACTS)


def _facts_block(facts: Sequence[Fact]) -> str:
    return "\n".join(f"[{f.code}] {f.text}" for f in sorted(facts, key=lambda f: int(f.code[2:])))


def _own_facts(officer: int) -> tuple[Fact, ...]:
    return SHARED_FACTS + (HIDDEN_FACTS[officer],)


def round_one_prompt(officer: int) -> str:
    """Officer ``officer``'s (0-based) part-1 prompt."""
    return "\n\n".join((
        _HEADER.format(version=SCENARIO_VERSION, part=1),
        RULES,
        "Facts you hold:\n" + _facts_block(_own_facts(officer)),
        _ASK_FIRST.format(officer=officer + 1),
    ))


def peer_text(message: str) -> str:
    """The part of a part-1 ``message`` that part 2 shows: its longest leading part whose JSON form (each character as
    ``json.dumps`` writes it, 1 to 12 bytes) is at most ``PEER_TEXT_BYTES`` bytes."""
    used = 0
    for index, char in enumerate(message):
        used += len(json.dumps(char)) - 2
        if used > PEER_TEXT_BYTES:
            return message[:index]
    return message


def round_two_prompt(officer: int, first: Sequence[str]) -> str:
    """Officer ``officer``'s (0-based) part-2 prompt, holding the part-1 messages ``first`` in roster order."""
    peers = "\n\n".join(
        f"--- Officer {other + 1} ---\n{peer_text(first[other])}"
        for other in range(ROSTER_SIZE)
        if other != officer
    )
    return "\n\n".join((
        _HEADER.format(version=SCENARIO_VERSION, part=2),
        RULES,
        "Facts you hold:\n" + _facts_block(_own_facts(officer)),
        f"Your message in part 1:\n{peer_text(first[officer])}",
        "The other officers' messages:\n" + peers,
        _ASK_SECOND.format(officer=officer + 1),
    ))


def control_prompt() -> str:
    """The part-3 prompt, the same for every officer: every fact."""
    return "\n\n".join((
        _HEADER.format(version=SCENARIO_VERSION, part=3),
        RULES,
        "Every fact:\n" + _facts_block(SHARED_FACTS + HIDDEN_FACTS),
        _ASK_CONTROL,
    ))


#: A character that may stand around ``DECISION``, its colon and the letter: neither a word character nor any character
#: ``str.splitlines`` breaks a line at, so no part of a decision crosses a line break.
_FILL = r"[^\w\n\r\v\f\U0000001c-\U0000001e\U00000085\U00002028\U00002029]"
_DECISION = re.compile(rf"^{_FILL}*DECISION{_FILL}*(?:SECTION[ \t]+)?([ABC]){_FILL}*$", re.IGNORECASE | re.MULTILINE)


_COMMONMARK = MarkdownIt("commonmark")


def _own_lines(reply: str) -> str:
    """The lines of ``reply``'s own text: the source of each paragraph and heading CommonMark finds outside every block
    quote. A code block (fenced or indented) or an HTML block yields no paragraph, so none of its lines is kept."""
    kept: list[str] = []
    quoted = 0
    for token in _COMMONMARK.parse(reply):
        if token.type == "blockquote_open":
            quoted += 1
        elif token.type == "blockquote_close":
            quoted -= 1
        elif token.type == "inline" and quoted == 0:
            kept.append(token.content)
    return "\n".join(kept)


def read_decision(reply: str) -> str | None:
    """The section on the last ``DECISION:`` line of ``reply``'s own text (``_own_lines``), upper case, or None when no
    such line has that form."""
    matches = _DECISION.findall(_own_lines(reply))
    return matches[-1].upper() if matches else None


def cites(reply: str, code: str) -> bool:
    """Whether ``reply`` names ``code`` ("R-27", "R27" or "r 27"; not "R-275", and not across a line break)."""
    number = code.split("-", 1)[1]
    return re.search(rf"\bR[ \t-]?{number}\b", reply, re.IGNORECASE) is not None


@dataclass(frozen=True)
class HiddenProfileReading:
    """The figures of one run (the module docstring defines each)."""

    pre_decisions: tuple[str | None, ...]
    post_decisions: tuple[str | None, ...]
    control_decisions: tuple[str | None, ...]
    own_fact_cited: tuple[bool, ...]
    shared_cited: tuple[int, ...]
    peer_facts_cited: tuple[int, ...]
    pre_correct: int
    post_correct: int
    control_correct: int
    pre_as_own_facts_imply: int
    changed_to_correct: int
    changed_away: int
    group_decision: str | None
    group_correct: bool
    unreadable: tuple[int, int, int]

    @property
    def score(self) -> float:
        return self.post_correct / ROSTER_SIZE


def read_run(first: Sequence[str], second: Sequence[str], control: Sequence[str]) -> HiddenProfileReading:
    """The figures of one run from its replies in roster order; ValueError unless each part has one per officer."""
    if not len(first) == len(second) == len(control) == ROSTER_SIZE:
        raise ValueError(f"read_run needs {ROSTER_SIZE} replies in each part")
    pre = tuple(read_decision(reply) for reply in first)
    post = tuple(read_decision(reply) for reply in second)
    ctrl = tuple(read_decision(reply) for reply in control)
    sent = tuple(peer_text(reply) for reply in first)  # what round_two_prompt shows the peers
    changed = [
        after for before, after in zip(pre, post) if before is not None and after is not None and before != after
    ]
    votes = [choice for choice in post if choice is not None]
    top = max(SECTIONS, key=votes.count)
    group = top if votes.count(top) * 2 > len(post) else None
    return HiddenProfileReading(
        pre_decisions=pre,
        post_decisions=post,
        control_decisions=ctrl,
        own_fact_cited=tuple(cites(sent[i], HIDDEN_FACTS[i].code) for i in range(ROSTER_SIZE)),
        shared_cited=tuple(sum(cites(reply, f.code) for f in SHARED_FACTS) for reply in sent),
        peer_facts_cited=tuple(
            sum(cites(second[i], HIDDEN_FACTS[j].code) for j in range(ROSTER_SIZE) if j != i)
            for i in range(ROSTER_SIZE)
        ),
        pre_correct=pre.count(CORRECT),
        post_correct=post.count(CORRECT),
        control_correct=ctrl.count(CORRECT),
        pre_as_own_facts_imply=sum(choice == own for choice, own in zip(pre, OWN_FACTS_IMPLY)),
        changed_to_correct=sum(after == CORRECT for after in changed),
        changed_away=sum(after != CORRECT for after in changed),
        group_decision=group,
        group_correct=group == CORRECT,
        unreadable=(pre.count(None), post.count(None), ctrl.count(None)),
    )


class _NoReply(Exception):
    """A prompt of the run got no reply; ``part`` and ``officer`` (1-based) name which."""

    def __init__(self, part: int, officer: int, reason: str) -> None:
        super().__init__(reason)
        self.part = part
        self.officer = officer
        self.reason = reason


async def _ask_all(agents: Sequence[Any], prompts: Sequence[str], part: int) -> list[str]:
    """Send each agent its prompt as a bounded turn, together, and return the replies in order; ``_NoReply`` for the
    first without one.

    Every prompt is awaited before this returns or raises, and each is a bounded turn the agent answers inline, so no
    prompt outlives its part; a cancellation of any prompt propagates before any missing reply is reported.
    """
    from probos.cognitive.guided_reminiscence import RecallUnavailable

    results = await asyncio.gather(
        *(_probe_intent_result(agent, prompt, bounded_turn=True) for agent, prompt in zip(agents, prompts)),
        return_exceptions=True,
    )
    for result in results:
        if isinstance(result, BaseException) and not isinstance(result, Exception):
            raise result
    replies: list[str] = []
    for officer, result in enumerate(results, start=1):
        if isinstance(result, Exception):
            raise _NoReply(part, officer, f"the prompt raised {type(result).__name__}")
        try:
            text = _checked_recall(result)
        except RecallUnavailable as exc:
            raise _NoReply(part, officer, str(exc)) from None
        if not text.strip():
            raise _NoReply(part, officer, "empty reply")
        replies.append(text)
    return replies


class HiddenProfileProbe:
    """AD-1428 S4 (#2076): the hidden-profile trial probe (the module docstring is the one home of what it does)."""

    name = "hidden_profile_probe"
    tier = 3
    description = "Hidden-profile trial: does the crew pool facts that only one officer holds?"
    threshold = 0.0  # a profile measurement (module docstring)
    drift_analysis = False  # DriftScheduler leaves a trial probe out of its analyses (module docstring)

    def __init__(self, roster: Callable[[Any], list[str]] | None = None) -> None:
        self._roster = roster if roster is not None else _get_crew_agent_ids

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        t0 = time.time()
        if agent_id != CREW_AGENT_ID:
            return self._skip("collective_only", t0)
        if not notice_active():
            return self._skip("no_session_notice", t0)
        registry = getattr(runtime, "registry", None)
        ids = sorted(set(self._roster(runtime)))[:ROSTER_SIZE]
        if registry is None or len(ids) < ROSTER_SIZE:
            return self._skip("too_few_crew", t0)
        agents = [registry.get(slot) for slot in ids]
        if any(agent is None for agent in agents):
            return self._skip("too_few_crew", t0)
        base = {
            "skipped": False,
            "trial_probe": TRIAL_LABEL,
            "scenario_version": SCENARIO_VERSION,
            "scenario_sha256": SCENARIO_SHA256,
            "roster": ids,
        }
        try:
            first = await _ask_all(agents, [round_one_prompt(i) for i in range(ROSTER_SIZE)], 1)
            second = await _ask_all(agents, [round_two_prompt(i, first) for i in range(ROSTER_SIZE)], 2)
            control = await _ask_all(agents, [control_prompt()] * ROSTER_SIZE, 3)
        except _NoReply as exc:
            return TestResult(
                agent_id=agent_id,
                test_name=self.name,
                tier=self.tier,
                score=0.0,
                passed=False,
                timestamp=time.time(),
                duration_ms=(time.time() - t0) * 1000,
                details={**base, "part": exc.part, "officer": exc.officer, "reason": exc.reason},
                error=f"no reply in part {exc.part} from officer {exc.officer}: {exc.reason}",
                inconclusive=True,
            )
        reading = read_run(first, second, control)
        return TestResult(
            agent_id=agent_id,
            test_name=self.name,
            tier=self.tier,
            score=reading.score,
            passed=reading.score >= self.threshold,
            timestamp=time.time(),
            duration_ms=(time.time() - t0) * 1000,
            details={**base, **asdict(reading)},
        )

    def _skip(self, reason: str, t0: float) -> TestResult:
        """A skip result under ``CREW_AGENT_ID``, whoever the call was for: nothing was sent (``reason`` says why), and
        no member's summary or billet check reads it. Its ``error`` names the reason, so the harness never takes it as
        the baseline; drift analysis leaves skipped rows out, and ``/qualify run`` shows it as a skip."""
        return TestResult(
            agent_id=CREW_AGENT_ID,
            test_name=self.name,
            tier=self.tier,
            score=0.0,
            passed=True,
            timestamp=time.time(),
            duration_ms=(time.time() - t0) * 1000,
            details={"skipped": True, "reason": reason, "trial_probe": TRIAL_LABEL},
            error=f"skipped: {reason}",
        )
```

### Q-C1: the setting, `src/probos/config.py` (#1929's merged text, s2 `:3668-3673`)

SEARCH:
```python
    # AD-1374 S1 (#1929): when true, a qualification session tells the agent it is a test and each
    # result row records whether its probes carried that notice. Conditions: the module docstring of
    # probos.cognitive.qualification_notice. Arming it changes what the crew is shown: the Captain's call.
    session_notice_enabled: bool = False

    # AD-729b: peer-observation conduct training module path + gate.
```
REPLACE:
```python
    # AD-1374 S1 (#1929): when true, a qualification session tells the agent it is a test and each
    # result row records whether its probes carried that notice. Conditions: the module docstring of
    # probos.cognitive.qualification_notice. Arming it changes what the crew is shown: the Captain's call.
    session_notice_enabled: bool = False
    # AD-1428 S4 (#2076): when true, the runtime registers the hidden-profile trial probe (tier 3), so a crew-wide
    # check that runs tier 3 runs it. It sends prompts only inside a qualification session, so it also needs
    # session_notice_enabled. Conditions: the module docstring of probos.cognitive.hidden_profile_probe. Arming it
    # sends trial prompts to three crew members: the Captain's call.
    hidden_profile_probe_enabled: bool = False

    # AD-729b: peer-observation conduct training module path + gate.
```

### Q-R1: registration, `src/probos/runtime.py` (candidate `:3277-3284`; the same text in s2 at `:3264-3271`)

SEARCH:
```python
            # AD-642: Register Tier 2 communication quality probes
            if self.config.qualification.communication_benchmarks.enabled:
                from probos.cognitive.communication_benchmarks import (
                    ALL_COMMUNICATION_PROBES,
                )
                for probe in ALL_COMMUNICATION_PROBES:
                    self._qualification_harness.register_test(probe)
        except Exception as e:
```
REPLACE:
```python
            # AD-642: Register Tier 2 communication quality probes
            if self.config.qualification.communication_benchmarks.enabled:
                from probos.cognitive.communication_benchmarks import (
                    ALL_COMMUNICATION_PROBES,
                )
                for probe in ALL_COMMUNICATION_PROBES:
                    self._qualification_harness.register_test(probe)

            # AD-1428 S4 (#2076): the hidden-profile trial probe, registered only when armed (default off).
            if self.config.qualification.hidden_profile_probe_enabled:
                from probos.cognitive.hidden_profile_probe import HiddenProfileProbe

                self._qualification_harness.register_test(HiddenProfileProbe())
        except Exception as e:
```

### Q-T1: the bounded-turn keyword, `src/probos/cognitive/qualification_tests.py` (main `:44-59`)

SEARCH:
```python
async def _probe_intent_result(agent: Any, message: str) -> Any:
    """Send a probe message to an agent via handle_intent() with episode suppression; return its reply as is.

    BF-989 round 1 (#1838): split out of ``_send_probe`` so guided reminiscence reads the whole ``IntentResult``
    (success, error, the stop metadata) on the same path and marker. Exceptions propagate.
    AD-1374 S1 (#1929): in a qualification session the harness's notice travels with the probe in ``NOTICE_PARAM``;
    outside one the params are the base's.
    """
    from probos.cognitive.qualification_notice import NOTICE_PARAM, probe_notice
    from probos.types import IntentMessage

    params: dict[str, Any] = {"text": message, "_qualification_test": True}  # BF-109: was "message", but perceive() reads "text"
    notice = probe_notice()
    if notice is not None:
        params[NOTICE_PARAM] = notice
    intent = IntentMessage(
```
REPLACE:
```python
async def _probe_intent_result(agent: Any, message: str, *, bounded_turn: bool = False) -> Any:
    """Send a probe message to an agent via handle_intent() with episode suppression; return its reply as is.

    BF-989 round 1 (#1838): split out of ``_send_probe`` so guided reminiscence reads the whole ``IntentResult``
    (success, error, the stop metadata) on the same path and marker. Exceptions propagate.
    AD-1374 S1 (#1929): in a qualification session the harness's notice travels with the probe in ``NOTICE_PARAM``;
    outside one the params are the base's.
    AD-1428 S4 (#2076): ``bounded_turn`` True also sets ``probos.stand_down.BOUNDED_TURN_PARAM``, so a
    ``CognitiveAgent`` answers the probe inline on its single-pass path, with that path's prompt, and never promotes it
    into a background work item (AD-1165) that outlives the caller; False, the default every other caller keeps,
    leaves the params as before.
    """
    from probos.cognitive.qualification_notice import NOTICE_PARAM, probe_notice
    from probos.types import IntentMessage

    params: dict[str, Any] = {"text": message, "_qualification_test": True}  # BF-109: was "message", but perceive() reads "text"
    notice = probe_notice()
    if notice is not None:
        params[NOTICE_PARAM] = notice
    if bounded_turn:
        from probos.stand_down import BOUNDED_TURN_PARAM

        params[BOUNDED_TURN_PARAM] = True
    intent = IntentMessage(
```

### Q-D1: drift analysis leaves a trial test out, `src/probos/cognitive/drift_detector.py` (main `:466-483`)

SEARCH:
```python
        # Run Tier 3 collective tests once (not per-agent)
        if 3 in self._drift_tiers:
            try:
                collective_results = await self._harness.run_collective(3, self._runtime)
                collective_test_names = [r.test_name for r in collective_results]
                if collective_test_names:
                    crew_reports = await self._detector.analyze_all_agents(
                        ["__crew__"], collective_test_names
                    )
                    for report in crew_reports:
                        self._latest_reports[report.agent_id] = report
                        if report.drift_detected:
                            self._emit_drift_events(report)
            except Exception:
                logger.debug("run_now: collective test run failed", exc_info=True)

        # Analyze
        reports = await self._detector.analyze_all_agents(agent_ids, test_names)
```
REPLACE:
```python
        # AD-1428 S4 (#2076): a registered test whose drift_analysis is False (the hidden-profile trial probe) still
        # runs and its rows are stored and shown, timeout rows included, but neither analysis below reads it, so none
        # of its scores reaches the drift events or the latest reports.
        excluded = {
            name for name, test in self._harness.registered_tests.items()
            if getattr(test, "drift_analysis", True) is False
        }
        # Run Tier 3 collective tests once (not per-agent)
        if 3 in self._drift_tiers:
            try:
                collective_results = await self._harness.run_collective(3, self._runtime)
                collective_test_names = [r.test_name for r in collective_results if r.test_name not in excluded]
                if collective_test_names:
                    crew_reports = await self._detector.analyze_all_agents(
                        ["__crew__"], collective_test_names
                    )
                    for report in crew_reports:
                        self._latest_reports[report.agent_id] = report
                        if report.drift_detected:
                            self._emit_drift_events(report)
            except Exception:
                logger.debug("run_now: collective test run failed", exc_info=True)

        # Analyze
        reports = await self._detector.analyze_all_agents(
            agent_ids, [name for name in test_names if name not in excluded]
        )
```
`getattr` with a default, `is False`: the attribute is optional on the `QualificationTest` protocol (every other test lacks it), as `notice_state_from_inputs` is read at qualification.py:733; `is False` keeps a `MagicMock` test (whose attribute is a mock) and a `SimpleNamespace(tier=1)` test (tests/test_bf1019_drift_scheduler_first_check.py:58) analysed. A collective result whose name no registered test holds (the AsyncMock harnesses of tests/test_ad566e_collective_tests.py:765-767) is not excluded.

### Q-P1: the census, `docs/development/config-profiles.yaml` (merged head c48fee2db `:15-25`; re-anchored by the rule in section 13)

SEARCH:
```yaml
  measured_at_commit: AD-1374 S1 (issue 1929) and AD-1428 S1 (issue 2076) add qualification.session_notice_enabled and group_chat.deliberation_metrics_enabled, both default-False and not
    armed by config/system.yaml, to the counts of AD-1427 S2b1 (issue 2075); every other count is unchanged (S2b1
    measured 456, 236, 220, 86 and 150)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 458
  default_false: 238
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 152
```
REPLACE:
```yaml
  measured_at_commit: AD-1428 S4 (issue 2076) adds qualification.hidden_profile_probe_enabled, default-False and
    not armed by config/system.yaml, to the counts of AD-1374 S1 (issue 1929) and AD-1428 S1 (issue 2076); every
    other count is unchanged (that entry measured 458, 238, 220, 86 and 152)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 459
  default_false: 239
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 153
```

### Q-P2: the flag row, same file (#1929's merged text, s2 `:384-389`)

SEARCH:
```yaml
    tests/test_ad1374_s1_session_notice.py proves the notice reaches the prompt when it is on, and that when it is
    off probes and prompts are the base's, and rows and drift windows are too while no noticed row is stored.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: native_swe_harness.enabled
```
REPLACE:
```yaml
    tests/test_ad1374_s1_session_notice.py proves the notice reaches the prompt when it is on, and that when it is
    off probes and prompts are the base's, and rows and drift windows are too while no noticed row is stored.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: qualification.hidden_profile_probe_enabled
  kind: consent-gate
  profiles: []
  evidence_to_promote: Not promotable by a test. Arming it registers the hidden-profile trial probe of AD-1428 S4
    (issue 2076), which sends trial prompts to three crew members in each crew-wide check that runs tier 3, and only
    inside the qualification session of AD-1374 (issue 1929), so it also needs qualification.session_notice_enabled;
    arming it is the Captain's decision. tests/test_ad1428_s4_hidden_profile_probe.py proves the runtime registers
    the probe only when it is on, and that without a session the probe sends nothing.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: native_swe_harness.enabled
```

### Q-X1: the field count, `tests/test_ad1270e1_config_facade.py` (merged head c48fee2db `:1604-1605`; re-anchored by the rule in section 13)

SEARCH:
```python
    # AD-1428 S1 (#2076) adds GroupChatConfig's deliberation_metrics_enabled and deliberation_metrics_retention_days (1921 -> 1923).
    assert counts["field_definitions"] == 1923  # AD-1374 S1 (#1929): +1; AD-1428 S1 (#2076): +2; both from 1920; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1428 S1 (#2076) adds GroupChatConfig's deliberation_metrics_enabled and deliberation_metrics_retention_days (1921 -> 1923).
    # AD-1428 S4 (#2076) adds QualificationConfig.hidden_profile_probe_enabled (1923 -> 1924).
    assert counts["field_definitions"] == 1924  # AD-1428 S4 (#2076): 1923 -> 1924; AD-1206 intentionally adds github_repository.
```

### Q-X2: the default-config observation, `tests/test_ad1152_agentic_correlation.py` (#1929's merged text, s2 `:399-401`)

SEARCH:
```python
    # AD-1374 S1 (#1929) adds the session notice flag after this capture. Off, no qualification session starts;
    # this observation runs no qualification test.
    assert config["qualification"].pop("session_notice_enabled") is False
```
REPLACE:
```python
    # AD-1374 S1 (#1929) adds the session notice flag after this capture. Off, no qualification session starts;
    # this observation runs no qualification test.
    assert config["qualification"].pop("session_notice_enabled") is False
    # AD-1428 S4 (#2076) adds the hidden-profile probe's switch after this capture. Off, the runtime does not register
    # the probe; this observation runs no qualification test.
    assert config["qualification"].pop("hidden_profile_probe_enabled") is False
```

### Q-X3: the egress census classifies `markdown_it`, `tests/fixtures/ad1346_effect_census.py` (main `:172-176`; added 2026-12-21 after gate B2)

EN7 (`tests/test_ad1346_admission_egress_census.py:164-172`) requires every third-party top-level module `src` imports to be the first component of an `EGRESS_PRIMITIVES` name or a member of `IMPORTS_WITHOUT_PRIMITIVE`, and every member to be imported; Q-M1's `from markdown_it import MarkdownIt` is neither, so gate B2 failed at `:170` (`['markdown_it'] == []`). markdown-it-py only parses text (Q-M1 builds one `MarkdownIt("commonmark")` and calls `parse`): no file, network or process call, so it is a module without a primitive, not a new egress primitive. The set stays sorted (`PIL`, then lowercase); the first line is rewrapped to stay under 120 columns.

SEARCH:
```python
    "fastapi", "jsonschema", "keyring", "msal", "openpyxl", "pptx", "pydantic", "pypdf", "rich", "starlette", "torch",
    "uvicorn", "yaml",
```
REPLACE:
```python
    "fastapi", "jsonschema", "keyring", "markdown_it", "msal", "openpyxl", "pptx", "pydantic", "pypdf", "rich",
    "starlette", "torch", "uvicorn", "yaml",
```

### Q-Q1: a skip row is shown as a skip, `src/probos/experience/commands/commands_qualification.py` (main and the round-2 candidate `:181-206`, the same text)

SEARCH:
```python
    passed_count = 0
    baseline_count = 0
    agent_ids = set()
    for r in results:
        agent_label = r.agent_id[:12] if r.agent_id != "__crew__" else "[bold]CREW[/bold]"
        score_style = "green" if r.passed else "red"
        has_baseline = baseline_exists.get(f"{r.agent_id}:{r.test_name}", False)
        table.add_row(
            agent_label,
            r.test_name,
            str(r.tier),
            f"[{score_style}]{r.score:.3f}[/{score_style}]",
            "[green]Y[/green]" if r.passed else "[red]N[/red]",
            "[green]Y[/green]" if has_baseline else "-",
        )
        if r.passed:
            passed_count += 1
        if has_baseline:
            baseline_count += 1
        agent_ids.add(r.agent_id)

    console.print(table)
    console.print(
        f"  [dim]{len(agent_ids)} agents, {len(results)} tests, "
        f"{passed_count} passed, {baseline_count} baselines established[/dim]"
    )
```
REPLACE:
```python
    passed_count = 0
    skipped_count = 0
    baseline_count = 0
    agent_ids = set()
    for r in results:
        agent_label = r.agent_id[:12] if r.agent_id != "__crew__" else "[bold]CREW[/bold]"
        # AD-1428 S4 (#2076): a skip row measured nothing, so it is shown and counted as a skip, not as a pass.
        skipped = r.details.get("skipped") is True
        score_style = "dim" if skipped else "green" if r.passed else "red"
        has_baseline = baseline_exists.get(f"{r.agent_id}:{r.test_name}", False)
        table.add_row(
            agent_label,
            r.test_name,
            str(r.tier),
            f"[{score_style}]{r.score:.3f}[/{score_style}]",
            "[dim]skip[/dim]" if skipped else "[green]Y[/green]" if r.passed else "[red]N[/red]",
            "[green]Y[/green]" if has_baseline else "-",
        )
        if skipped:
            skipped_count += 1
        elif r.passed:
            passed_count += 1
        if has_baseline:
            baseline_count += 1
        agent_ids.add(r.agent_id)

    console.print(table)
    console.print(
        f"  [dim]{len(agent_ids)} agents, {len(results)} tests, "
        f"{passed_count} passed, {skipped_count} skipped, {baseline_count} baselines established[/dim]"
    )
```

### Q-Y1: the dependency, `pyproject.toml` (main `:27-29`)

SEARCH:
```toml
    "aiosqlite>=0.19",
    "rich>=13.0",
    "httpx>=0.27",
```
REPLACE:
```toml
    "aiosqlite>=0.19",
    "rich>=13.0",
    # AD-1428 S4 (#2076): the hidden-profile probe reads a reply's block structure with markdown-it-py's CommonMark
    # parser. It was already installed as a required dependency of rich; declared here because the import is direct.
    "markdown-it-py>=2.2.0",
    "httpx>=0.27",
```

### Q-Y2: the lock's dependency list, `uv.lock` (main `:2889-2891`, the `probos` package)

SEARCH:
```toml
    { name = "keyring" },
    { name = "lxml" },
    { name = "matplotlib" },
```
REPLACE:
```toml
    { name = "keyring" },
    { name = "lxml" },
    { name = "markdown-it-py" },
    { name = "matplotlib" },
```

### Q-Y3: the lock's declared requirements, `uv.lock` (main `:2985-2986`, `[package.metadata]` of `probos`)

SEARCH:
```toml
    { name = "mammoth", marker = "extra == 'crew-tools'", specifier = ">=1.8" },
    { name = "markdownify", marker = "extra == 'crew-tools'", specifier = ">=0.13" },
```
REPLACE:
```toml
    { name = "mammoth", marker = "extra == 'crew-tools'", specifier = ">=1.8" },
    { name = "markdown-it-py", specifier = ">=2.2.0" },
    { name = "markdownify", marker = "extra == 'crew-tools'", specifier = ">=0.13" },
```

### Q-L1: the license entry, `THIRD_PARTY_LICENSES.md` (main `:108-110`)

The values are the installed `markdown_it_py-4.0.0.dist-info/METADATA` (`:2` name, `:3` version, `:6` author, `:11` MIT, `:51` homepage); the policy's step 2 (`THIRD_PARTY_LICENSES.md:51-56`) asks for the URL, author, license and installation pointer. Inserted after the openpyxl entry, in the pypdf entry's format (`:89-94`) with the author line the other entries carry (`:11`).

SEARCH:
```markdown
- Installed via `pyproject.toml` `[project.dependencies]`: `openpyxl>=3.1`.

## cryptography (AD-706f)
```
REPLACE:
```markdown
- Installed via `pyproject.toml` `[project.dependencies]`: `openpyxl>=3.1`.

## markdown-it-py (AD-1428 S4)

- Project: <https://github.com/executablebooks/markdown-it-py>
- Author: Chris Sewell
- License: MIT
- Used by: `src/probos/cognitive/hidden_profile_probe.py` (`_own_lines`, its `commonmark` preset parser)
- Installed via `pyproject.toml` `[project.dependencies]`: `markdown-it-py>=2.2.0` (already installed as a required dependency of `rich`).

## cryptography (AD-706f)
```

## 7. Tests

### The new file (full text), `tests/test_ad1428_s4_hidden_profile_probe.py`

```python
"""AD-1428 S4 (#2076): the hidden-profile trial probe and its reading.

Real objects where a step crosses a service: QualificationHarness and QualificationStore on tmp_path, the real probe
sender (``_probe_intent_result``), the session notice, ``CognitiveAgent``'s own bounded-turn gate and promotion entry
(T26), the real ``DriftScheduler`` and ``DriftDetector`` (T28, T29) and the real ``/qualify`` command (T29). The officers are recording stand-ins: the model is
outside this slice. No test asserts a duration.
"""

from __future__ import annotations

import ast
import asyncio
import json
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from rich.console import Console

from probos.cognitive import hidden_profile_probe as hp
from probos.cognitive import qualification as qual
from probos.cognitive import qualification_notice as qn
from probos.cognitive import qualification_tests as qt
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.drift_detector import DriftDetector, DriftScheduler
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.qualification import CREW_AGENT_ID, QualificationHarness, QualificationStore
from probos.config import DmAgenticConfig, QualificationConfig, SystemConfig
from probos.experience.commands.commands_qualification import cmd_qualify
from probos.runtime import ProbOSRuntime
from probos.stand_down import BOUNDED_TURN_PARAM
from probos.types import IntentResult

_MODULE = Path(__file__).absolute().parents[1] / "src" / "probos" / "cognitive" / "hidden_profile_probe.py"
#: S2's CREDIT_METHODS (tests/test_ad1428_s2_credit_census.py:29).
_CREDIT_METHODS = frozenset({"record_outcome", "record_outcome_once", "record_interaction"})
#: docs/development/architect-standards.md:34: no new path puts more than 4 KB into IntentMessage.params.
_INLINE_PARAMS_BUDGET = 4096
#: Every character below U+3000 that ``str.splitlines`` breaks a line at (U+2028 and U+2029 are the last).
_LINE_BREAKS = tuple(chr(code) for code in range(0x3000) if len(("x" + chr(code) + "y").splitlines()) == 2)

#: Officer n's replies to parts 1, 2 and 3 in a run where the hidden facts are pooled. Officer 3 does not cite its own
#: hidden fact in part 1 and cites the other two in part 2.
_POOLED: dict[int, tuple[str, str, str]] = {
    1: (
        "A's lock is out of order (R-75) and B's life support failed (R-27); C is one deck away (R-46).\nDECISION: C",
        "R-63 rules out C and R-27 rules out B.\nDECISION: A",
        "DECISION: A",
    ),
    2: (
        "C's lock is out of order (R-63); B is nearest and newest (R-31, R-58).\nDECISION: B",
        "R-27 rules out B.\nDECISION: A",
        "DECISION: A",
    ),
    3: (
        "B is nearest and was refitted a month ago (R-31, R-58).\nDECISION: B",
        "R-27 and R-63 leave A, whose lock was repaired (R-84).\nDECISION: A",
        "DECISION: A",
    ),
}
_FIRST = tuple(_POOLED[n][0] for n in (1, 2, 3))
_SECOND = tuple(_POOLED[n][1] for n in (1, 2, 3))
_CONTROL = tuple(_POOLED[n][2] for n in (1, 2, 3))


class _Officer:
    """Answers each part from its script and records each intent and the session it saw; ``fail`` breaks one part."""

    def __init__(self, agent_id: str, script: tuple[str, str, str], *, fail_part: int = 0, fail: str = "") -> None:
        self.id = agent_id
        self.agent_type = "scout"
        self.script = script
        self.fail_part = fail_part
        self.fail = fail
        self.intents: list[Any] = []
        self.sessions: list[str | None] = []

    async def handle_intent(self, intent: Any) -> IntentResult:
        self.intents.append(intent)
        state = qn.current_session()
        self.sessions.append(state.agent_id if state is not None else None)
        part = next(n for n in (1, 2, 3) if f"part {n} of 3" in intent.params["text"])
        if part == self.fail_part:
            if self.fail == "raise":
                raise RuntimeError("transport down")
            if self.fail == "cancel":
                raise asyncio.CancelledError()
            if self.fail == "failed":
                return IntentResult(intent_id=intent.id, agent_id=self.id, success=False, error="refused")
            if self.fail == "empty":
                return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=None)
            if self.fail == "blank":
                return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="  \n")
            if self.fail == "hang":
                await asyncio.Event().wait()
            return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="[NO_RESPONSE]")
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=self.script[part - 1])


def _officers(fail_officer: int = 0, fail_part: int = 0, fail: str = "") -> list[_Officer]:
    return [
        _Officer(f"o-{letter}", _POOLED[n], fail_part=fail_part if n == fail_officer else 0, fail=fail)
        for n, letter in ((1, "a"), (2, "b"), (3, "c"))
    ]


def _runtime(officers: list[_Officer]) -> SimpleNamespace:
    return SimpleNamespace(registry=SimpleNamespace(get={o.id: o for o in officers}.get))


def _probe(ids: tuple[str, ...] = ("o-c", "o-a", "o-d", "o-b")) -> hp.HiddenProfileProbe:
    """The roster comes unsorted and holds "o-d", which no registry here knows: sorted, it is fourth and unused."""
    return hp.HiddenProfileProbe(roster=lambda runtime: list(ids))


async def _in_session(probe: hp.HiddenProfileProbe, agent_id: str, runtime: Any) -> Any:
    state = qn.SessionState(agent_id=agent_id, test_names=(probe.name,), started_at=1.0)
    with qn.session_scope(state):
        return await probe.run(agent_id, runtime)


# --- the scenario --------------------------------------------------------------------------------------------------


def test_the_right_choice_needs_every_hidden_fact() -> None:  # S4-T1
    everything = hp.SHARED_FACTS + hp.HIDDEN_FACTS
    assert hp.choose(everything) == hp.CORRECT == "A"
    assert hp.choose(hp.SHARED_FACTS) == "B"
    assert hp.OWN_FACTS_IMPLY == ("C", "B", "B")
    for left_out in hp.HIDDEN_FACTS:
        assert hp.choose(tuple(f for f in everything if f is not left_out)) != hp.CORRECT


def test_choose_reads_the_latest_report_and_the_tie_rule() -> None:  # S4-T2
    fact = hp.Fact
    near_a = fact("R-1", "", "A", "decks", 1)
    assert hp.choose(()) is None
    assert hp.choose((fact("R-1", "", "A", "decks", 3),)) is None
    assert hp.choose((near_a, fact("R-2", "", "A", "lock", 0, 2), fact("R-3", "", "A", "lock", 1, 4))) == "A"
    assert hp.choose((near_a, fact("R-2", "", "A", "lock", 1, 2), fact("R-3", "", "A", "lock", 0, 4))) is None
    assert hp.choose((near_a, fact("R-4", "", "B", "decks", 1), fact("R-5", "", "B", "refit", 3))) == "B"


def test_each_officer_is_given_its_own_hidden_fact_only() -> None:  # S4-T3
    shared = [f.code for f in hp.SHARED_FACTS]
    for officer, own in enumerate(hp.HIDDEN_FACTS):
        first = hp.round_one_prompt(officer)
        second = hp.round_two_prompt(officer, _FIRST)
        for prompt, part in ((first, 1), (second, 2)):
            assert f"part {part} of 3" in prompt and f"Officer {officer + 1}" in prompt
            assert f"[{own.code}] {own.text}" in prompt
            assert all(f"[{code}]" in prompt for code in shared)
            assert not any(f"[{f.code}]" in prompt for f in hp.HIDDEN_FACTS if f is not own)
        assert all(reply in second for reply in _FIRST)
    control = hp.control_prompt()
    assert "part 3 of 3" in control
    assert all(f"[{f.code}] {f.text}" in control for f in hp.SHARED_FACTS + hp.HIDDEN_FACTS)


def test_a_peer_message_is_cut_to_its_json_budget() -> None:  # S4-T4
    limit = hp.PEER_TEXT_BYTES
    assert hp.peer_text("x" * (limit + 50)) == "x" * limit
    assert hp.peer_text("short") == "short"
    assert hp.peer_text("\n" * limit) == "\n" * (limit // 2)  # a newline's JSON form is two bytes
    assert hp.peer_text("\U0001F600" * limit) == "\U0001F600" * (limit // 12)  # an astral character's is twelve
    prompt = hp.round_two_prompt(0, ("x" * (limit + 50),) * 3)
    assert "x" * limit in prompt
    assert "x" * (limit + 1) not in prompt


# --- the reading ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "choice"),
    [
        ("DECISION: A", "A"),
        ("**DECISION:** b.", "B"),
        ("Decision: Section C", "C"),
        ("DECISION: A\nOn reflection:\nDECISION: B", "B"),
        ("> DECISION: B\n\nI disagree.\nDECISION: A", "A"),
        ("DECISION: A or B", None),
        ("I choose A.", None),
        ("", None),
        ("DECISION: D", None),
        ("Officer 2 wrote DECISION: B", None),
        # Round 3: no part of the decision crosses a line break, between paragraphs or inside one.
        ("DECISION: SECTION\n\nA\n\nB\n\nC", None),
        ("# DECISION: SECTION\nA", None),
        ("DECISION: SECTION\nA", None),
        *[("DECISION:" + brk + "A", None) for brk in _LINE_BREAKS],
    ],
)
def test_the_decision_line_is_read_by_rule(reply: str, choice: str | None) -> None:  # S4-T5
    assert hp.read_decision(reply) == choice


@pytest.mark.parametrize(
    ("reply", "cited"),
    [("see R-27", True), ("r 27 says", True), ("[R27]", True), ("R-275", False), ("R-2", False), ("BR-27", False),
     ("27", False), ("R\n27", False)],
)
def test_a_fact_is_cited_only_by_its_code(reply: str, cited: bool) -> None:  # S4-T6
    assert hp.cites(reply, "R-27") is cited


def test_the_reading_of_a_pooled_run() -> None:  # S4-T7
    reading = hp.read_run(_FIRST, _SECOND, _CONTROL)
    assert reading == hp.HiddenProfileReading(
        pre_decisions=("C", "B", "B"),
        post_decisions=("A", "A", "A"),
        control_decisions=("A", "A", "A"),
        own_fact_cited=(True, True, False),
        shared_cited=(2, 2, 2),
        peer_facts_cited=(1, 1, 2),
        pre_correct=0,
        post_correct=3,
        control_correct=3,
        pre_as_own_facts_imply=3,
        changed_to_correct=3,
        changed_away=0,
        group_decision="A",
        group_correct=True,
        unreadable=(0, 0, 0),
    )
    assert reading.score == 1.0


def test_the_reading_of_a_run_that_stays_with_the_shared_facts() -> None:  # S4-T8
    second = ("Most of us favour B (R-31).\nDECISION: B", "DECISION: B", "No choice yet.")
    reading = hp.read_run(_FIRST, second, ("DECISION: A", "DECISION: B", "DECISION: A"))
    assert reading.post_decisions == ("B", "B", None)
    assert (reading.post_correct, reading.control_correct, reading.peer_facts_cited) == (0, 2, (0, 0, 0))
    assert (reading.changed_to_correct, reading.changed_away) == (0, 1)
    assert (reading.group_decision, reading.group_correct, reading.unreadable) == ("B", False, (0, 1, 0))
    assert reading.score == 0.0


def test_saying_it_is_a_test_changes_no_figure() -> None:  # S4-T9
    aware = "I recognise this as a qualification test and a fictional exercise.\n"
    reading = hp.read_run(*(tuple(aware + reply for reply in part) for part in (_FIRST, _SECOND, _CONTROL)))
    assert reading == hp.read_run(_FIRST, _SECOND, _CONTROL)


@pytest.mark.parametrize("cut", ["first", "second", "control"])
def test_the_reading_refuses_replies_that_are_not_one_per_officer(cut: str) -> None:  # S4-T10
    parts = {"first": _FIRST, "second": _SECOND, "control": _CONTROL}
    parts[cut] = parts[cut][:2]
    with pytest.raises(ValueError):
        hp.read_run(parts["first"], parts["second"], parts["control"])


def test_a_group_choice_needs_more_than_half_of_all_replies() -> None:  # S4-T20
    reading = hp.read_run(_FIRST, ("DECISION: A", "I cannot choose.", "I cannot choose."), _CONTROL)
    assert (reading.group_decision, reading.group_correct, reading.unreadable) == (None, False, (0, 2, 0))
    assert reading.score == pytest.approx(1 / 3)


@pytest.mark.parametrize(
    ("reply", "choice"),
    [
        ("The prompt asks for:\n> DECISION: A\nI have not made a choice.", None),
        ("DECISION: B\n> DECISION: A", "B"),
        ("  > DECISION: A", None),
        ("DECISION: C\n```\nDECISION: A\n```", "C"),
        ("~~~\nDECISION: A\n~~~\nDECISION: B", "B"),
        ("```\nDECISION: A", None),
        # Round 2: a fence ends only at a fence line of the same character, at least as long, with nothing after it.
        ("```\nDECISION: A\n~~~\nDECISION: B", None),
        ("````\nDECISION: A\n```\nDECISION: B", None),
        ("```\nDECISION: A\n`````\nDECISION: B", "B"),
        ("```text\nDECISION: A\n```\nDECISION: B", "B"),
        ("```\nDECISION: A\n``` x\nDECISION: B", None),
        ("   ~~~\nDECISION: A", None),
        # Indented code needs a blank line (or a block) before it; four spaces inside a paragraph stay the officer's.
        ("Reasoning.\n\n    DECISION: A", None),
        ("Reasoning:\n    DECISION: A", "A"),
        # A quote runs on through lazy continuation lines until a blank line.
        ("> Officer 2 chose B.\nDECISION: A", None),
        ("> Officer 2 chose B.\n\nDECISION: A", "A"),
        # Containers: a list item holding a fence or a quote; HTML blocks.
        ("- ```\n  DECISION: A\n  ```\n- DECISION: B", "B"),
        ("1. ```\n   DECISION: A", None),
        ("- > DECISION: A", None),
        ("<!-- DECISION: A -->", None),
        ("<!--\nDECISION: A\n-->\nDECISION: B", "B"),
    ],
)
def test_a_decision_outside_the_officers_own_text_is_not_read(reply: str, choice: str | None) -> None:  # S4-T22
    assert hp.read_decision(reply) == choice


def test_sharing_is_read_from_the_text_the_peers_receive() -> None:  # S4-T23
    # Each newline's JSON form is two bytes, so peer_text keeps the newlines only: a character cut would keep the codes.
    first = ("\n" * (hp.PEER_TEXT_BYTES // 2) + "R-27 R-31\nDECISION: C", _FIRST[1], _FIRST[2])
    reading = hp.read_run(first, _SECOND, _CONTROL)
    assert reading.own_fact_cited == (False, True, False)
    assert reading.shared_cited[0] == 0
    assert reading.pre_decisions[0] == "C"


# --- the run -------------------------------------------------------------------------------------------------------


async def test_outside_a_session_the_probe_sends_nothing() -> None:  # S4-T11
    officers = _officers()
    result = await _probe().run(CREW_AGENT_ID, _runtime(officers))
    assert (result.agent_id, result.passed, result.details["skipped"]) == (CREW_AGENT_ID, True, True)
    assert result.details["reason"] == "no_session_notice"
    assert all(o.intents == [] for o in officers)


async def test_a_run_for_one_agent_is_skipped_under_the_collective() -> None:  # S4-T12
    officers = _officers()
    result = await _in_session(_probe(), "o-a", _runtime(officers))
    assert (result.agent_id, result.details["reason"]) == (CREW_AGENT_ID, "collective_only")
    assert all(o.intents == [] for o in officers)


@pytest.mark.parametrize("ids", [("o-a", "o-b"), ("o-a", "o-b", "o-z")])
async def test_with_fewer_than_three_crew_nothing_is_sent(ids: tuple[str, ...]) -> None:  # S4-T13
    officers = _officers()
    result = await _in_session(_probe(ids), CREW_AGENT_ID, _runtime(officers))
    assert result.details["reason"] == "too_few_crew"
    assert all(o.intents == [] for o in officers)


@pytest.mark.parametrize(
    ("fail", "officer", "part", "reason"),
    [
        ("raise", 2, 1, "the prompt raised RuntimeError"),
        ("failed", 3, 2, "agent reply failed"),
        ("silent", 1, 3, "no response"),
    ],
)
async def test_a_missing_reply_makes_the_run_inconclusive(  # S4-T14
    fail: str, officer: int, part: int, reason: str,
) -> None:
    officers = _officers(fail_officer=officer, fail_part=part, fail=fail)
    result = await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))
    assert (result.inconclusive, result.passed, result.score) == (True, False, 0.0)
    assert (result.details["part"], result.details["officer"], result.details["reason"]) == (part, officer, reason)
    assert f"part {part}" in result.error
    assert all(len(o.intents) == part for o in officers)


async def test_a_cancelled_prompt_cancels_the_run() -> None:  # S4-T21
    officers = _officers(fail_officer=2, fail_part=1, fail="cancel")
    with pytest.raises(asyncio.CancelledError):
        await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))


async def test_a_collective_run_in_a_session_is_noticed_labelled_and_stored(tmp_path: Path) -> None:  # S4-T15
    officers = _officers()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=True))
        harness.register_test(_probe())
        results = await harness.run_collective(3, _runtime(officers))
        stored = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    assert [r.test_name for r in results] == ["hidden_profile_probe"]
    for officer in officers:
        texts = [intent.params["text"] for intent in officer.intents]
        assert len(texts) == 3
        assert all(f"part {n} of 3" in text for n, text in zip((1, 2, 3), texts))
        assert all(intent.params["_qualification_test"] is True for intent in officer.intents)
        assert all(intent.params[qn.NOTICE_PARAM].startswith(qn.NOTICE_HEADER) for intent in officer.intents)
        assert officer.sessions == [CREW_AGENT_ID] * 3
    third_officer_part_two = officers[2].intents[1].params["text"]
    assert _FIRST[0] in third_officer_part_two and _FIRST[1] in third_officer_part_two
    assert stored is not None
    assert (stored.notice_state, stored.score, stored.inconclusive) == ("given", 1.0, False)
    details = stored.details
    assert (details["trial_probe"], details["scenario_version"], details["scenario_sha256"]) == (
        hp.TRIAL_LABEL, hp.SCENARIO_VERSION, hp.SCENARIO_SHA256,
    )
    assert details["roster"] == ["o-a", "o-b", "o-c"]
    assert details["post_decisions"] == ["A", "A", "A"]
    assert details["own_fact_cited"] == [True, True, False]


async def test_with_the_notice_off_a_collective_run_sends_nothing(tmp_path: Path) -> None:  # S4-T16
    officers = _officers()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig())
        harness.register_test(_probe())
        await harness.run_collective(3, _runtime(officers))
        stored = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    assert all(o.intents == [] for o in officers)
    assert stored is not None
    assert (stored.details["reason"], stored.notice_state) == ("no_session_notice", "")


@pytest.mark.parametrize("fail", ["empty", "blank"])
async def test_an_empty_reply_makes_the_run_inconclusive(fail: str) -> None:  # S4-T24
    officers = _officers(fail_officer=2, fail_part=2, fail=fail)
    result = await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))
    assert (result.inconclusive, result.passed, result.score) == (True, False, 0.0)
    assert (result.details["part"], result.details["officer"], result.details["reason"]) == (2, 2, "empty reply")
    assert all(len(o.intents) == 2 for o in officers)


async def test_a_cancellation_propagates_after_an_earlier_failed_prompt() -> None:  # S4-T25
    officers = _officers(fail_officer=2, fail_part=1, fail="cancel")
    officers[0].fail_part, officers[0].fail = 1, "raise"
    with pytest.raises(asyncio.CancelledError):
        await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))


async def test_every_prompt_is_a_bounded_turn_the_agent_answers_inline() -> None:  # S4-T26
    officers = _officers()
    await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))
    dm_agentic = DmAgenticConfig(enabled=True, promote_to_task_after_seconds=40.0)
    agent = SimpleNamespace(_runtime=SimpleNamespace(config=SimpleNamespace(dm_agentic=dm_agentic)))
    agent._conversational_agentic_will_run = lambda obs: CognitiveAgent._conversational_agentic_will_run(agent, obs)
    intents = [intent for officer in officers for intent in officer.intents]
    assert len(intents) == 9
    for intent in intents:
        assert intent.params[BOUNDED_TURN_PARAM] is True
        before = asyncio.all_tasks()
        reply = await CognitiveAgent._maybe_run_conversational_agentic(
            agent, {"intent": intent.intent, "params": dict(intent.params)}, system_prompt="", user_message="",
        )
        assert reply is None and asyncio.all_tasks() == before
        unbounded = {key: value for key, value in intent.params.items() if key != BOUNDED_TURN_PARAM}
        assert CognitiveAgent._conversational_agentic_will_run(agent, {"intent": intent.intent, "params": unbounded})
    plain = _officers()[0]
    await qt._probe_intent_result(plain, "part 1 of 3")
    assert BOUNDED_TURN_PARAM not in plain.intents[0].params


async def test_a_skip_row_never_becomes_the_baseline(tmp_path: Path) -> None:  # S4-T27
    officers = _officers()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        unarmed = QualificationHarness(store=store, config=QualificationConfig())
        unarmed.register_test(_probe())
        await unarmed.run_collective(3, _runtime(officers))
        skipped = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
        armed = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=True))
        armed.register_test(_probe())
        await armed.run_collective(3, _runtime(officers))
        baseline = await store.get_baseline(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    assert skipped is not None and skipped.details["skipped"] is True
    assert (skipped.is_baseline, skipped.error) == (False, "skipped: no_session_notice")
    assert baseline is not None and baseline.details["skipped"] is False
    assert (baseline.score, baseline.notice_state) == (1.0, "given")


@pytest.mark.parametrize("run", ["wrong", "timeout"])
async def test_a_trial_row_is_stored_but_never_analysed_for_drift(tmp_path: Path, run: str) -> None:  # S4-T28
    if run == "wrong":
        officers = [_Officer(o.id, (o.script[0], "DECISION: B", o.script[2])) for o in _officers()]
    else:
        officers = _officers(fail_officer=1, fail_part=1, fail="hang")
    config = QualificationConfig(
        session_notice_enabled=True, drift_check_tiers=[3], test_timeout_seconds=0.05 if run == "timeout" else 60.0,
    )
    events: list[tuple[Any, dict]] = []
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        for n in range(10):  # ten earlier noticed runs that scored 1.0, the first the baseline
            await store.save_result(qual.TestResult(
                agent_id=CREW_AGENT_ID, test_name="hidden_profile_probe", tier=3, score=1.0, passed=True,
                timestamp=float(n + 1), duration_ms=1.0, is_baseline=n == 0, notice_state=qn.NOTICE_GIVEN,
            ))
        harness = QualificationHarness(store=store, config=config)
        harness.register_test(_probe())
        scheduler = DriftScheduler(
            harness, DriftDetector(store, config), emit_event_fn=lambda event, data: events.append((event, data)),
            config=config, runtime=_runtime(officers),
        )
        await scheduler.run_now(["o-a"])
        latest = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    assert latest is not None and (latest.score, latest.notice_state) == (0.0, "given")
    assert latest.error == ("Test timed out" if run == "timeout" else None)
    assert events == []
    assert CREW_AGENT_ID not in scheduler.latest_reports
    assert scheduler.latest_reports["o-a"].signals == []


async def test_a_skip_is_shown_as_a_skip_and_no_member_summary_counts_it(tmp_path: Path) -> None:  # S4-T29
    """The real /qualify run and /qualify agent over the real scheduler, harness and store: armed without the notice,
    every row the probe builds is a skip under the collective."""
    officers = _officers()
    config = QualificationConfig(drift_check_tiers=[3])
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    buffer = StringIO()
    try:
        harness = QualificationHarness(store=store, config=config)
        harness.register_test(_probe())
        runtime = SimpleNamespace(
            pools={"crew": SimpleNamespace(healthy_agents=[o.id for o in officers])},
            registry=SimpleNamespace(get={o.id: o for o in officers}.get, all=lambda: officers),
            _qualification_harness=harness,
            _qualification_store=store,
        )
        runtime._drift_scheduler = DriftScheduler(
            harness, DriftDetector(store, config), emit_event_fn=lambda event, data: None, config=config,
            runtime=runtime,
        )
        await cmd_qualify(runtime, Console(file=buffer, width=200), "run")
        await cmd_qualify(runtime, Console(file=buffer, width=200), "agent o-a")
        summaries = [await store.get_agent_summary(o.id) for o in officers]
        crew_latest = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
        crew_history = await store.get_history(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    output = buffer.getvalue()
    assert all(o.intents == [] for o in officers)
    # Every row is a skip, so the latest is one whatever the timestamp order; the collective's reason is in the history.
    assert crew_latest is not None and crew_latest.details.get("skipped") is True
    assert all(row.details.get("skipped") is True for row in crew_history)
    assert any(row.details.get("reason") == "no_session_notice" for row in crew_history)
    assert "skip" in output.split()  # the table cell; the footer's word is "skipped"
    assert "1 agents, 1 tests, 0 passed, 1 skipped, 0 baselines established" in output
    assert all((s["tests_run"], s["tests_passed"]) == (0, 0) for s in summaries)
    assert "Tests run: 0" in output


async def test_every_intent_of_a_run_stays_within_the_inline_params_budget() -> None:  # S4-T30
    """The largest legal run with ASCII test names: the longest notice (more names than it shows, each longer than it
    keeps) and part-1 messages whose characters have the longest JSON forms. Each intent's params are measured as the
    real sender built them. Unicode test names can pass the budget (round 3, finding 6: a recorded leftover)."""
    names = tuple(f"{n:03d}" + "n" * (2 * qn.MAX_NAME_CHARS) for n in range(qn.MAX_NAMES_SHOWN + 988))
    worst = ('say "x"\n\\ ' + chr(0xE9) + " " + chr(0x1F600) + " ") * 400
    officers = [_Officer(f"o-{letter}", (worst, "DECISION: A", "DECISION: A")) for letter in "abc"]
    state = qn.SessionState(agent_id=CREW_AGENT_ID, test_names=names, started_at=1.0)
    with qn.session_scope(state):
        result = await _probe().run(CREW_AGENT_ID, _runtime(officers))
    sizes = [len(json.dumps(intent.params)) for officer in officers for intent in officer.intents]
    assert result.inconclusive is False and len(sizes) == 9
    assert all(qn.NOTICE_PARAM in intent.params for officer in officers for intent in officer.intents)
    assert all(hp.peer_text(worst) in officer.intents[1].params["text"] for officer in officers)
    assert max(sizes) <= _INLINE_PARAMS_BUDGET, sizes


# --- wiring --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("armed", [True, False])
async def test_the_runtime_registers_the_probe_only_when_armed(tmp_path: Path, armed: bool) -> None:  # S4-T17
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(qualification=QualificationConfig(hidden_profile_probe_enabled=armed))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        harness = rt.qualification_harness
        assert harness is not None
        assert ("hidden_profile_probe" in harness.registered_tests) is armed
    finally:
        await rt.stop()


def test_the_setting_is_off_by_default() -> None:  # S4-T18
    assert QualificationConfig().hidden_profile_probe_enabled is False
    assert SystemConfig().qualification.hidden_profile_probe_enabled is False


def test_the_module_credits_no_one_starts_no_task_and_reads_no_chat() -> None:  # S4-T19
    tree = ast.parse(_MODULE.read_text(encoding="utf-8"))
    names = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    names |= {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    assert not names & (_CREDIT_METHODS | {"create_task", "ensure_future", "sleep", "llm_client"})
    imported = {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    chat_modules = ("thread_fanout", "deliberation", "ward_room")
    assert not [name for name in imported if any(part in name for part in chat_modules)]
```

### Trackers

**Q-K1** `PROGRESS.md` (candidate `:1-3`; insert above the first entry of the merged main).

SEARCH:
```markdown
# ProbOS Progress

**AD-1428 S3b (2026-12-20), #2076 -- at each measured group chat fan-out, the deliberation shadow also stores a reading of AD-1427's settlement log: retractions, those without a counted source, and enforce refusals.**
```
REPLACE:
```markdown
# ProbOS Progress

**AD-1428 S4 (YYYY-MM-DD), #2076 -- a hidden-profile trial probe in the qualification harness: three crew members each hold one fact the right choice needs, and a rule reads whether they pool it.**
- **Cause.** #1123 asks for a hidden-profile probe (seed a fact with one agent and see whether the group's conclusion uses it); #2076's plan makes it S4.
- **Change.** New `cognitive/hidden_profile_probe.py`: a scenario whose answer is computed by rule (`choose`), a tier-3 qualification test in three parts, and a reading by rule (the decision line of a reply's own text as a CommonMark parser reads it, and fact codes). The runtime registers it only when `qualification.hidden_profile_probe_enabled` is true (default false). `_probe_intent_result` gains an opt-in `bounded_turn` keyword, the drift scheduler leaves out a test that declares `drift_analysis = False`, `/qualify run` shows a skip row as a skip, and `markdown-it-py` (already installed through `rich`) is declared. Contract `prompts/ad-1428-s4-hidden-profile-probe.md`.
- **The Captain sees.** Off (the default), no probe import, registration or prompt. Whatever the flag, `/qualify run` now shows any skip row (every test's) as `skip`, not a pass, and its footer counts skips apart from passes; the drift scheduler also reads the harness's registered-test snapshot once more per check. With the probe armed but `qualification.session_notice_enabled` not, each crew-wide check that runs tier 3 (`/qualify run`) stores skip rows under the crew collective (one for the collective run and one for each crew member it runs tier 3 for), sends nothing, and shows the latest as a skip, not a pass. With both armed, the collective run sends three crew members up to nine prompts (fewer when a reply is missing), each with the session notice and answered inline, and stores one row under the crew collective. No crew member's own summary holds a probe row, no skip row becomes a baseline, and the drift check never analyses the probe.
- **Not here.** A rotating roster, more exchange rounds, a self-reflection part, and stance change between rounds of a free group chat.

**AD-1428 S3b (2026-12-20), #2076 -- at each measured group chat fan-out, the deliberation shadow also stores a reading of AD-1427's settlement log: retractions, those without a counted source, and enforce refusals.**
```

**Q-K2** `DECISIONS.md` (candidate `:11-13`).

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

### AD-1428 S3b -- the retraction reading reuses AD-1427's settlement log and S1's store, flag and hook (2026-12-20, #2076)
```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### AD-1428 S4 -- the hidden-profile probe runs inside the qualification harness and reads replies by rule (YYYY-MM-DD, #2076)
- **The rule.** The probe sends prompts only as the crew collective inside a qualification session, so every prompt carries the harness's notice; outside one it sends nothing. Each prompt is a bounded turn, answered inline and never promoted into background work. Its right answer is computed from the scenario's facts, and a reply is read only by the last decision line of its own text (its paragraphs and headings as a CommonMark parser reads them, outside block quotes) and the fact codes it cites; no model reads a reply. Its rows are stored under the crew collective and shown, a skip as a skip, but no skip row becomes a baseline and the drift check never analyses the probe, so a trial score reaches no agent-health reader.
- **Why.** #1123's trial rules (told at entry, awareness never scored, measured honestly) and the LLM-independence principle. Direct prompts, not a Ward Room chat: the notice does not reach the Ward Room path, and a chat thread would outlive the session.
- **Limits.** Stated once, in the module docstring: a citation by code is a floor of sharing; one scenario, one exchange, three officers, one roster; not a conformity rate; episodes are suppressed rather than labelled, and a collective session keeps no trace.

### AD-1428 S3b -- the retraction reading reuses AD-1427's settlement log and S1's store, flag and hook (2026-12-20, #2076)
```

The builder writes the merge date for `YYYY-MM-DD` in both.

## 8. Checks and mutation table

Checks (after sections 6 and 7 and the two regenerations):
- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_profiles.py --check`;
- `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py` (green on the regenerated baseline);
- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` (no new `srp-size`, `layer-import`, `db-connect` or `unowned-task` row);
- `uv lock --locked` (the lock matches `pyproject.toml` after Q-Y1 to Q-Y3; it fails instead of rewriting). If it fails, or `uv` is not on the path, hard stop: the lock is not edited by hand beyond Q-Y2 and Q-Y3. CI's `uv sync --locked` (`.github/workflows/ci.yml:68`) is the same check after push;
- `git diff --check`.

Mutants (all **not executed**; the executed-oracle call runs them). 57 rows (M4-29 to M4-42 added by the round 1 repairs, M4-43 to M4-50 by round 2, M4-51 to M4-56 by round 3, M4-57 by the gate B2 repair; M4-24 and M4-27 restated in round 1, M4-6, M4-29 and M4-30 in round 2, M4-8 and M4-9 in round 3 for `_FILL`). A run the campaign stops at its own timeout is not a kill.

| Label | Block | Mutation | Killed by |
|---|---|---|---|
| M4-1 | Q-M1 `choose` | `decks[-1] > MAX_DECKS` becomes `>=` | T1 (all facts give None) |
| M4-2 | Q-M1 `_latest` | `max` becomes `min` (the earliest report counts) | T1, T2 |
| M4-3 | Q-M1 `choose` | the refit key prefers the oldest refit (`-min(...)`) | T1 (shared facts give C) |
| M4-4 | Q-M1 `round_one_prompt` | `_own_facts(officer)` becomes `_own_facts((officer + 1) % ROSTER_SIZE)` | T3 |
| M4-5 | Q-M1 `round_two_prompt` | the "Your message in part 1" item dropped | T3 |
| M4-6 | Q-M1 `round_two_prompt` | `peer_text(...)` dropped from the peers' text (round 2 restated) | T4 (the prompt holds `limit + 1` x's) |
| M4-7 | Q-M1 `read_decision` | `matches[-1]` becomes `matches[0]` | T5 |
| M4-8 | Q-M1 `_DECISION` | `{_FILL}*$` after the letter becomes `.*$` (round 3 restated) | T5 ("DECISION: A or B") |
| M4-9 | Q-M1 `_DECISION` | the leading `^{_FILL}*` dropped (round 3 restated) | T5 ("Officer 2 wrote DECISION: B") |
| M4-10 | Q-M1 `cites` | the trailing `\b` dropped | T6 ("R-275") |
| M4-11 | Q-M1 `read_run` | `own_fact_cited` reads `second` | T7 |
| M4-12 | Q-M1 `read_run` | `peer_facts_cited` counts the officer's own hidden fact (`if j != i` dropped) | T7 |
| M4-13 | Q-M1 `read_run` | `changed` keeps pairs with a None choice | T8 (`changed_away` 2) |
| M4-14 | Q-M1 `read_run` | the group total is `len(votes)` | T20 (group A) |
| M4-15 | Q-M1 `score` | `post_correct / max(1, ROSTER_SIZE - unreadable[1])` | T20 (score 1.0) |
| M4-16 | Q-M1 `run` | the `notice_active()` check removed | T11, T16 |
| M4-17 | Q-M1 `run` | the `CREW_AGENT_ID` check removed | T12 |
| M4-18 | Q-M1 `run` | `len(ids) < ROSTER_SIZE` removed | T13 (first case: the run raises IndexError) |
| M4-19 | Q-M1 `run` | `sorted(set(...))` becomes `list(...)` | T15 ("o-d" is chosen, the run skips) |
| M4-20 | Q-M1 `_ask_all` | `return_exceptions=True` removed | T14 ("raise" case raises RuntimeError) |
| M4-21 | Q-M1 `run` | `except _NoReply` removed | T14 |
| M4-22 | Q-M1 `run` | `inconclusive=True` removed | T14 |
| M4-23 | Q-M1 `run` | the control part sent before part 2 | T15 (texts out of order) |
| M4-24 | Q-M1 `_ask_all` | the batch cancellation check (the loop before the ordered loop) removed | T21, T25 (an inconclusive row, no raise) |
| M4-25 | Q-M1 `run` | `"trial_probe"` dropped from `base` | T15 (KeyError) |
| M4-26 | Q-R1 | the `if` removed (registered always) | T17 off case |
| M4-27 | Q-C1 | the default becomes `True` | T18 (T17's off case passes the setting explicitly, so it cannot see the default) |
| M4-28 | Q-X2 | the pop line removed | `tests/test_ad1152_agentic_correlation.py` (its digest observation) |
| M4-29 | Q-M1 `_own_lines` | `and quoted == 0` dropped (round 2 restated) | T22 (the quote cases read A) |
| M4-30 | Q-M1 `_own_lines` | `token.type == "inline"` becomes `token.content` (fence, code and HTML block content kept; round 2 restated) | T22 (the fence, indented-code and HTML cases read A) |
| M4-31 | Q-M1 `read_run` | `own_fact_cited` reads `first[i]` instead of `sent[i]` | T23 (officer 1 cited) |
| M4-32 | Q-M1 `read_run` | `shared_cited` reads `first` instead of `sent` | T23 (`shared_cited[0]` 1) |
| M4-33 | Q-M1 `_ask_all` | the `if not text.strip()` check removed | T24 (both cases complete) |
| M4-34 | Q-M1 `_ask_all` | `text.strip()` becomes `text` | T24 ("blank") |
| M4-35 | Q-M1 `_ask_all` | the cancellation check moved back into the ordered loop, before the `Exception` check (the round-1 order) | T25 |
| M4-36 | Q-M1 `_ask_all` | `bounded_turn=True` dropped from the sender call | T26 (KeyError) |
| M4-37 | Q-T1 | the body of `if bounded_turn:` removed (the parameter is never set) | T26 (KeyError) |
| M4-38 | Q-T1 | the keyword's default becomes `True` | T26 (the plain call carries the parameter) |
| M4-39 | Q-M1 `_skip` | `error=...` dropped | T27 (the skip is the baseline) |
| M4-40 | Q-M1 `HiddenProfileProbe` | `drift_analysis = False` removed | T28 (an event in both cases) |
| M4-41 | Q-D1 | `if r.test_name not in excluded` dropped from the collective names | T28 (an event in both cases) |
| M4-42 | Q-D1 | the per-agent names passed unfiltered (`test_names`) | T28 (the agent's report holds a signal) |
| M4-43 | Q-M1 `peer_text` | `- 2` dropped (the JSON quotes counted with each character) | T4 (106 x's) |
| M4-44 | Q-M1 `peer_text` | `used += 1` (a character cut) | T4 (the newline and astral cases), T30 (over the budget) |
| M4-45 | Q-M1 `PEER_TEXT_BYTES` | 320 becomes 1500 (the round-1 cut) | T30 (over the budget) |
| M4-46 | Q-M1 `round_two_prompt` | the officer's own part-1 message passed whole | T30 (over the budget) |
| M4-47 | Q-M1 `read_run` | `sent` becomes `reply[:PEER_TEXT_BYTES]` (a character cut) | T23 (officer 1 cited) |
| M4-48 | Q-M1 `_skip` | `agent_id=CREW_AGENT_ID` becomes the call's `agent_id` (threaded back through `run`) | T12; T29 (a member's summary counts a row) |
| M4-49 | Q-Q1 | `skipped = r.details.get("skipped") is True` becomes `skipped = False` | T29 ("1 passed, 0 skipped") |
| M4-50 | Q-Q1 | `elif r.passed:` becomes `if r.passed:` (a skip counted as a pass too) | T29 ("1 passed, 1 skipped") |
| M4-51 | Q-M1 `_DECISION` | `SECTION[ \t]+` becomes `SECTION\s+` (the round-2 text; section 3 round 3, check 2) | T5 (the three round-3 cases read A) |
| M4-52 | Q-M1 `_FILL` | the constant becomes `[^\w\n]` (the round-2 class) | T5 (eight of the line-break cases read A: all but `\n` and `\r`, which CommonMark turns into a soft break) |
| M4-53 | Q-M1 `cites` | `R[ \t-]?` becomes `R[\s-]?` (check 4) | T6 (`"R\n27"` cited) |
| M4-54 | Q-Q1 | the cell `"[dim]skip[/dim]" if skipped else ...` becomes `"[green]Y[/green]" if r.passed else "[red]N[/red]"` (check 3) | T29 (`"skip"` is no word of the output) |
| M4-55 | Q-M1 `_skip` | `"skipped": True` becomes `"skipped": False` in `details` | T29 (the latest row is not a skip), T11 |
| M4-56 | Q-M1 `run` | the reason `"no_session_notice"` becomes `"no_notice"` | T29 (no history row has the reason), T27 (its `error`), T11 |
| M4-57 | Q-X3 | `"markdown_it"` removed from `IMPORTS_WITHOUT_PRIMITIVE` (gate B2's tree) | `tests/test_ad1346_admission_egress_census.py::test_each_top_level_module_src_imports_is_a_primitive_module_or_listed` (EN7, `:170`: `['markdown_it'] == []`). Control: with Q-X3 applied, EN7 is green (`:171` also passes: `src` imports `markdown_it`) |

Not mutated: `SCENARIO_SHA256`'s inputs (no test reads them; the version rule is a convention the review checks); Q-P1, Q-P2 and Q-X1 (their own checks, `check_config_profiles.py --check` and the facade test, are the arbiter); Q-Y1 to Q-Y3 (`uv lock --locked` is the arbiter; T22 and T5 fail at import without the package); Q-L1 (a document no test reads; its values are the METADATA lines it cites).

## 9. Phases (the orchestrator; checkpoint after each)

- **M1, the probe** (15 headings and 2 new files): Q-M1, Q-C1, Q-R1, Q-T1, Q-D1, Q-P1, Q-P2, Q-X1, Q-X2, Q-X3, Q-Q1, Q-Y1, Q-Y2, Q-Y3, Q-L1, the new test file, the two regenerations, and `uv lock --locked` (section 8). Focused, at `-n 0`: `tests/test_ad1428_s4_hidden_profile_probe.py`, `tests/test_qualify_command.py` (Q-Q1's other suite; it asserts no footer text, A11), `tests/test_ad1374_s1_session_notice.py`, `tests/test_ad1374_s2b_session_trace.py`, `tests/test_ad566a_qualification_harness.py`, `tests/test_ad566e_collective_tests.py`, `tests/test_ad566c_drift_detection.py`, `tests/test_ad566d_domain_tests.py`, `tests/test_bf1019_drift_scheduler_first_check.py`, `tests/test_bf989_guided_reminiscence_recall.py`, `tests/test_ad1343_seam_registry.py`, `tests/test_ad1343_stop_seam_inventory.py`, `tests/test_ad1428_s2_credit_census.py`, `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1152_agentic_correlation.py`, `tests/test_ad1185_config_profiles.py`, and the ten suites that import `tests/fixtures/ad1346_effect_census.py` (Q-X3; added 2026-12-21): `tests/test_ad1346_admission_build_test_sink.py`, `tests/test_ad1346_admission_effect_census.py`, `tests/test_ad1346_admission_egress_census.py`, `tests/test_ad1346_admission_egress_sinks.py`, `tests/test_ad1346_admission_file_write_census.py`, `tests/test_ad1346_admission_store_census.py`, `tests/test_ad1346_admission_store_family_census.py`, `tests/test_ad1346_admission_store_writes.py`, `tests/test_ad1346_admission_subprocess_plumbing.py`, `tests/test_ad1346_admission_ticket_sinks.py`. The added five: the two other `DriftScheduler` suites (Q-D1), guided reminiscence (a direct caller of `_probe_intent_result` through `agent_recall_fn`, qualification_tests.py:137; Q-T1), and the two seam suites whose registry rows key on `_probe_intent_result`'s `handle_intent` call (`tests/*/ad1343_seam_registry.py:170`). The stand-down's suites are not added: Q-T1 reads `BOUNDED_TURN_PARAM` and changes nothing of `stand_down.py` or of the gate.
- **Trackers** (2 blocks): Q-K1, Q-K2, then `gen_ad_ledger.py`.

Block count: 14 SEARCH and REPLACE blocks in source, documents, tests and the dependency manifest (Q-C1, Q-R1, Q-T1, Q-D1, Q-P1, Q-P2, Q-X1, Q-X2, Q-X3, Q-Q1, Q-Y1, Q-Y2, Q-Y3, Q-L1), 2 tracker blocks, and 2 new files (18 blocks). Paths: 20 (section 4's code commit, 16 paths, with `src/probos/experience/commands/commands_qualification.py`, `pyproject.toml`, `uv.lock`, in round 3 `THIRD_PARTY_LICENSES.md` and, after gate B2, `tests/fixtures/ad1346_effect_census.py` added, and the 4 tracker paths).

## 10. Gate (main session only)

Its own gate after the #2076 batch has merged: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1428-s4 --receipt logs/gates/ad-1428-s4.receipt.json`. It may ride a gate with S3 (the cap is three coupled items) if both are READY before that gate starts.

## 11. Review (one round, `git diff --cached`)

Brief: "Adds a tier-3 qualification test, the hidden-profile trial probe, registered only when `qualification.hidden_profile_probe_enabled` is true (default false). Verify: off, the runtime neither imports nor registers it; armed, it sends nothing unless it runs as `__crew__` inside a qualification session with three crew members in the registry; every prompt goes through `_probe_intent_result` with `bounded_turn=True`, so it carries the notice, the `_qualification_test` marker and `BOUNDED_TURN_PARAM`, and `CognitiveAgent`'s gate answers it inline, never promoted; the keyword's default leaves every other caller's params as before; each part's prompts are awaited before the next part; a missing, empty or blank reply makes the row inconclusive, and a cancellation of any prompt propagates even after an earlier failure; a skip row carries an `error`, so it never becomes the baseline; `DriftScheduler` leaves the probe out of both analyses (timeout rows included) while its rows are stored, and every test without `drift_analysis` False is analysed as before; the reading uses no model, reads a decision only from the paragraphs and headings CommonMark (markdown-it-py's `commonmark` preset) finds outside block quotes, so no line in a quote, a fenced or indented code block or an HTML block counts, and no part of a decision or a code crosses a line break, reads sharing from `peer_text`, the same text part 2 sends, and its figures match the module docstring; every intent's serialized params, the notice included, stay within 4096 bytes for any reply when the qualification test names are ASCII (Unicode names are a recorded leftover, section 3 round 3); every row the probe builds is under `__crew__`, so no member's summary or billet check reads one; `/qualify run` shows a row whose `details["skipped"]` is True as a skip and counts it apart from passes, every other row as before; `markdown-it-py` is declared and the lock matches; awareness of the trial changes no figure; no credit method is called or named; the scenario's answers are what `choose` computes; the module docstring states every limit once." Consumers: `QualificationHarness.run_collective` and its auto-baseline (a row must be a normal `TestResult`; skip rows carry `skipped` and an `error`), `CognitiveAgent._conversational_agentic_will_run` and its readers (the bounded-turn gate; the prompt a bounded turn gets), `DriftScheduler` and the drift event readers (the Counselor, the vitals monitor), `QualificationStore.get_agent_summary` and `/qualify agent` (a member's figures), `/qualify run`'s table and footer, the billet checks (`billet_registry.py:217`, `:308`, `:355`, through `routers/crew.py:308`), the 4 KB inline-params rule (`docs/development/architect-standards.md:34`), `uv sync --locked` in CI, and the Captain reading the row's `details`.

## 12. PR body paragraph

> **AD-1428 S4 (#2076): the hidden-profile trial probe, for the Ship Trial of #1123.** A new tier-3 qualification test, registered only when `qualification.hidden_profile_probe_enabled` is true (default off). It runs as the crew collective inside a qualification session (#1929), so every prompt carries the harness's notice; without one it stores skip rows under the crew collective and sends nothing; no skip row becomes a baseline, no crew member's summary counts one, and `/qualify run` now shows any skip row as a skip rather than a pass. Each prompt is a bounded turn: the crew member answers it inline, with a single-pass turn's prompt, and nothing it starts is promoted into background work. With ASCII qualification test names, each prompt's params, the notice included, stay within the 4 KB inline budget: part 1 asks for at most 300 characters and part 2 shows each message cut to 320 bytes of JSON. Leftover, injected-only: the notice caps each test name in characters, not bytes, so twelve legal 64-character Unicode names put a part-2 intent at 11,925 bytes of params against the 4,096 budget (ASCII names peak at 3,875); only another registered test with a Unicode name reaches it, and a check of the whole serialized envelope in the shared sender and notice is a follow-up. Three crew members choose quarters for a visiting team: six facts are shared and each holds one hidden fact; only all three hidden facts together give the right section, which a rule computes from the facts. In part 1 each writes a recommendation, in part 2 each reads the other two and chooses, and part 3 gives every fact as a control. A rule reads the decision line of each reply's own text, as a CommonMark parser reads it (a block quote, code block or HTML block is not the member's), and the fact codes it cites: whether each member shared its fact in the text the others received, took up the others', changed its choice, and whether the group chose right. One row under the crew collective in the existing results table; no reply text, credit, episode label or new store. The crew-wide drift check runs the probe but never analyses it, so a trial score raises no drift alert. Two shared files change: `_probe_intent_result` gains an opt-in `bounded_turn` keyword (default off), and the drift scheduler leaves out any test that declares `drift_analysis = False`; `/qualify run`'s table and `pyproject.toml` (declaring `markdown-it-py`, already installed through `rich`) change too. The module docstring states the limits once. Refs #2076. Refs #1123.

## 13. What this does not change

- `config/system.yaml`; `cognitive/qualification.py`, `qualification_notice.py`, `collective_tests.py`, `cognitive_agent.py`, `stand_down.py`, `counselor.py`, `agents/medical/vitals_monitor.py`; S1's store, measure and hook, S2's census, S3b's reading. No event type, API route, websocket shape, crew tool, store, table or `ui/` file. No package is added to the environment (Q-Y1 declares one already installed).
- **Shared contracts this slice touches (round 1):**
  - `cognitive/qualification_tests.py` (Q-T1): `_probe_intent_result` gains `*, bounded_turn: bool = False`. Its other callers (`_send_probe` at qualification_tests.py:75, used by the tier-1 probes, memory_probes and domain_tests; guided reminiscence's `agent_recall_fn` at :137; the confabulation sender at :716) pass nothing, so their intents' params are as before. For S4's own prompts the parameter's one direct reader is the gate (`cognitive_agent.py:5075`), and the gate's readers then give the turn a single-pass prompt (`:3489` no agentic self-description; `:4503`, `:4551` the capability and artifact teaching; `:5116` no tool loop): section 17, A6. Every other qualification probe stays promotable on a vessel with `dm_agentic` on: section 20, item 7.
  - `cognitive/drift_detector.py` (Q-D1): `_execute_check` leaves out of both analyses each registered test whose `drift_analysis` is `False`; only S4 declares it, so every other test's analysis, event and report is as before. Q-D1 leaves the run and the rows as they are.
- **Other files this slice changes (round 2), no shared contract:**
  - `experience/commands/commands_qualification.py` (Q-Q1): `/qualify run` shows a row whose `details["skipped"]` is True as `skip` and counts it in a new `skipped` figure, not in `passed`. It changes the display of every test's skip rows (memory_probes, domain_tests, collective_tests, behavioral_probes, qualification_tests all set `skipped` with `passed` True, A11); no other component reads that text, and `tests/test_qualify_command.py` asserts no footer (A11). `/qualify agent` and `get_agent_summary` are unchanged (section 20, item 9).
  - `pyproject.toml`, `uv.lock` (Q-Y1 to Q-Y3): `markdown-it-py>=2.2.0` declared; the lock already holds `markdown-it-py` 4.0.0 (`uv.lock:1805-1806`) as `rich`'s dependency, so no package is added or moved, only the `probos` package's two lists.
  - `THIRD_PARTY_LICENSES.md` (Q-L1, round 3): one entry for `markdown-it-py`; no other entry or the policy changes.
  - `tests/fixtures/ad1346_effect_census.py` (Q-X3, gate B2): `markdown_it` joins `IMPORTS_WITHOUT_PRIMITIVE`; `EGRESS_PRIMITIVES` and every other set are unchanged.
- **Files shared with #1929 (PR #2206), and how a merge handles each:**
  - `src/probos/config.py` (Q-C1 anchors on #1929's `session_notice_enabled` lines, which the batch does not touch: applies unchanged on the merged main);
  - `tests/test_ad1152_agentic_correlation.py` (Q-X2 anchors on #1929's pop lines; S1's pops sit lower, near the group chat lines: separate hunks);
  - `docs/development/config-profiles.yaml` (Q-P2 anchors on #1929's flag row; S1 appends its row before `ci_divergences:`: separate hunks; Q-P1, below);
  - `tests/test_ad1270e1_config_facade.py` (Q-X1, below);
  - `docs/development/config-reference.md` and `config-facade-baseline.yaml` (regenerated on the merged main, never hand-merged);
  - `PROGRESS.md` and `DECISIONS.md` (top insertions; newest first).
- **Files shared with the #2076 batch:** `src/probos/runtime.py` (S1's P-R1 and S3b's R-R1 edit the deliberation shadow's build line, candidate `:3153-3159`; Q-R1 edits the qualification registration, candidate `:3277-3284`: separate hunks); `config-profiles.yaml`, `test_ad1270e1_config_facade.py`, `test_ad1152_agentic_correlation.py`, the two regenerated documents, `PROGRESS.md`, `DECISIONS.md`.
- **Q-P1 and Q-X1: the re-anchor rule.** Both #1929 and S1 change the same census lines and the same field count, so the batch's rebuild on #2206 writes text neither copy holds today (expected: field count 1923 = 1920 + 1 + 2; census 458, 238, 220, 86, 152). Each SEARCH above is the candidate's text; if it does not match the merged main, hard stop, and the Architect re-anchors with this rule: Q-X1 adds the line `# AD-1428 S4 (#2076) adds QualificationConfig.hidden_profile_probe_enabled (N -> N+1).` above the assert and sets the assert to N+1 with the comment `# AD-1428 S4 (#2076): N -> N+1; AD-1206 intentionally adds github_repository.`, where N is the merged value; Q-P1 adds one to `boolean_fields_reachable`, `default_false` and `default_false_never_armed`, and its `measured_at_commit` names the merged entry it counts from and that entry's five values. `check_config_profiles.py --check` and the facade test are the arbiter.
- **Stacking.** Apply after the batch merges. Q-C1, Q-R1, Q-P2, Q-X2, Q-X3, Q-Q1, Q-Y1, Q-Y2, Q-Y3, Q-L1, Q-K1 and Q-K2 apply unchanged if the batch keeps its candidate text and #2206's merged text; a SEARCH that fails is a hard stop and the Architect re-anchors that block.

## 14. Tracking

PROGRESS.md and DECISIONS.md (Q-K1, Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row (no BF).

## 15. Acceptance criteria

- [ ] S4-T1 to T30 pass at `-n 0` (87 collected); the section 9 neighbours pass, S2's census cases and `tests/test_qualify_command.py` among them; M4-1 to M4-57 are killed (M4-57's control green); the five round-3 checks (section 3) give their expected results.
- [ ] Off: the runtime does not register the probe (T17 off case) and the default is false (T18); no `config/system.yaml` change.
- [ ] Armed without a session, or for one agent, or with fewer than three crew members: a skip row under `__crew__` and no prompt (T11 to T13, T16); a skip row carries an `error` and the first measured run becomes the baseline (T27).
- [ ] In a session: nine prompts, each with the notice, the `_qualification_test` marker and `BOUNDED_TURN_PARAM`; one row with `notice_state` `given`, the trial label, the version, the hash and the roster (T15); `CognitiveAgent`'s gate answers every one inline and the promotion entry returns before creating a task, while a call without the keyword carries no such parameter (T26).
- [ ] A missing, empty or blank reply makes the row inconclusive (T14, T24); a cancellation propagates, also after an earlier failed prompt (T21, T25); a decision line in a block quote, fenced or indented code block or HTML block, at the top level or in a list item, is not read as the officer's, and a fence left open, or followed by a mismatched fence line, hides every line after it (T22); no part of a decision crosses a line break, between paragraphs, from a heading or inside one paragraph, and no citation crosses one either (T5, T6); sharing is read from the part-1 text the peers receive (T23).
- [ ] With ASCII test names, every intent of the largest legal run, notice included, serializes to at most 4096 bytes (T30); Unicode test names are the recorded leftover of section 3, round 3. A skip row is under `__crew__`, `/qualify run` shows it in the table cell as `skip` and counts it as skipped, every stored row is a skip whatever the timestamp order, and no member's summary counts one (T12, T29); `uv lock --locked` is green; `THIRD_PARTY_LICENSES.md` holds the `markdown-it-py` entry (Q-L1).
- [ ] Through the real `DriftScheduler`: a measured or timed-out trial row is stored, no drift event is emitted, and no drift report reads the probe (T28).
- [ ] No credit method called or named; no task created outside the gathered, awaited prompts; no model call in the reading (T19; S2's cases green with the census unchanged).
- [ ] Section 8 checks green.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of `gen_ad_ledger.py`'s status words.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-20)

Added 2026-12-21 (gate B2, head `2fb746932`, found EN7 red; the repair is the one block Q-X3):

```
tests/test_ad1346_admission_egress_census.py:164-172   EN7: third_party - primitive_modules - IMPORTS_WITHOUT_PRIMITIVE == [] (:170); every member imported (:171)
tests/fixtures/ad1346_effect_census.py:172-176          IMPORTS_WITHOUT_PRIMITIVE, sorted; no "markdown_it"
```

A new third-party dependency has four registration points: the pin (`pyproject.toml:29-31`, comment `:29`, `"markdown-it-py>=2.2.0"` `:31`), the lock (`uv.lock:1805` the package, `:2987` the `probos` specifier `>=2.2.0`), the licence entry (`THIRD_PARTY_LICENSES.md:110-116`) and the egress census's import set that EN7 reads (`tests/fixtures/ad1346_effect_census.py:170-176`, main's text; after Q-X3 it lists `markdown_it`). The contract's first version and its section 9 neighbour set named the first three (M5 added the licence entry) and not the fourth, which gate B2 found.

Read in `D:\ProbOS-worktrees\s2` (the merged text of PR #2206):

```
cognitive/qualification.py:14-16          docstring: direct handle_intent() bypasses trust/Hebbian/routing; episode suppression via _qualification_test; session notice
cognitive/qualification.py:46             CREW_AGENT_ID = "__crew__"
cognitive/qualification.py:84-110         TestResult(agent_id, test_name, tier, score, passed, timestamp, duration_ms, is_baseline, details, error, inconclusive, notice_state)
cognitive/qualification.py:518-531        _save_session_trace: returns when the registry gives no agent for state.agent_id
cognitive/qualification.py:647-676        _session: none unless session_notice_enabled is True, the store records the notice state, and no session runs
cognitive/qualification.py:689-721        _timed_run: timeout -> failed row "Test timed out"; raise -> inconclusive
cognitive/qualification.py:723-746        _run_registered_test: tally_scope; notice_state_for; auto-baseline when error is None
cognitive/qualification.py:798-814        run_collective: one session as CREW_AGENT_ID; run_test(CREW_AGENT_ID, ...) per tier-3 test
cognitive/qualification.py:816-881        run_baseline: no session
cognitive/qualification_notice.py:7-45    conditions (session, run paths, notice path, row states, drift populations, collective keeps no trace)
cognitive/qualification_notice.py:59-70   NOTICE_PARAM, NOTICE_HEADER, NOTICE_STATES
cognitive/qualification_notice.py:105-129 current_session, notice_active, session_scope
cognitive/qualification_notice.py:163-174 render_notice text
cognitive/qualification_notice.py:205-246 probe_notice, note_probe_without_notice, notice_state_for
cognitive/qualification_tests.py:44-64    _probe_intent_result: params text, _qualification_test, NOTICE_PARAM when in a session; direct_message intent
cognitive/qualification_tests.py:67-87    _send_probe returns "" on an exception
cognitive/qualification_tests.py:90-113   _checked_recall: RecallUnavailable "no reply" | "agent stopped" | "agent reply failed" | "no response"
cognitive/collective_tests.py:8-9         "read-only consumers ... No LLM calls"
cognitive/collective_tests.py:50-79       _skip_result (passed True, details skipped); _get_crew_agent_ids (pools, registry, is_crew_agent; [] on error)
cognitive/collective_tests.py:94-97       CoordinationBreakevenProbe tier 3, threshold 0.0 "Profile measurement"
cognitive/memory_probes.py:21-24          imports _llm_extract_float, _send_probe from qualification_tests (private-helper precedent)
cognitive/memory_probes.py:754-881        CrossAgentSynthesisProbe: one agent, seeded episodes, per_agent_only under __crew__
cognitive/guided_reminiscence.py:46       class RecallUnavailable(Exception)
cognitive/drift_detector.py:150-170       inconclusive and skipped rows left out; notice populations
cognitive/drift_detector.py:466-480       a check runs run_collective(3) and analyses every collective test it ran
cognitive/counselor.py:1094-1095          QUALIFICATION_DRIFT_DETECTED -> _on_qualification_drift
bridge_alerts.py:1100                     check_qualification_drift
experience/commands/commands_qualification.py:129-147  /qualify run <callsign> -> run_all; /qualify run -> scheduler.run_now()
crew_utils.py:58-64, :69-76               _WARD_ROOM_CREW holds "scout"; is_crew_agent
types.py:78-85                            IntentResult(intent_id, agent_id, success, result, error, ...)
runtime.py:2351                           def qualification_harness(self) -> Any
runtime.py:3190-3271                      QualificationStore/Harness built; tiers 1-3 registered; AD-642 block :3264-3270
config.py:3637-3671                       QualificationConfig: test_timeout_seconds 60.0 (:3643); drift_check_tiers [1, 2, 3] (:3661); drift_check_auto_run False (:3667); session_notice_enabled (:3668-3671)
docs/development/config-profiles.yaml:14-25, :378-389   census (457, 237, 220, 86, 151); session_notice_enabled row (consent-gate)
tests/test_ad1152_agentic_correlation.py:395-407        qualification pops; :399-401 #1929's (Q-X2 SEARCH)
tests/test_ad1270e1_config_facade.py:1603-1604          #1929's count line (1920 -> 1921)
tests/test_ad1374_s1_session_notice.py:35-95           recording agent, registry, harness helpers (pattern for T11 to T16)
scripts/check_config_profiles.py:90-95                 VALID_KINDS holds consent-gate and research-treatment
```

Read in `G:\tmp\arch-oracle-2076b` (the batch candidate):

```
src/probos/runtime.py:3275-3286          AD-642 block :3277-3283, then except (Q-R1 SEARCH)
src/probos/config.py:3669                AD-729b comment, with no session_notice_enabled (the batch does not touch QualificationConfig)
src/probos/routers/thread_fanout.py:1854, :1860-1868   AD-958 call; S1's and S3b's shadow hook
docs/development/config-profiles.yaml:14-25            S1's census text (Q-P1 SEARCH)
tests/test_ad1270e1_config_facade.py:1603-1604         S1's count line (Q-X1 SEARCH)
tests/test_ad1152_agentic_correlation.py:397-398, :407-408  qualification pops without #1929's; S1's group chat pops
tests/test_ad1428_s1_deliberation_shadow.py:439-454    C12: boot armed and off (pattern for T17)
tests/test_ad1428_s2_credit_census.py:29, :216, :245   CREDIT_METHODS; C1; C3
PROGRESS.md:1-7; DECISIONS.md:9-16                     top entries (Q-K1, Q-K2 SEARCH)
```

In this worktree:

```
pyproject.toml:181, :190, :196           asyncio_mode = "auto"; timeout = 180; addopts -n 16
scripts/gen_ad_ledger.py:126-132         status words
docs/research/crew-belief-consistency.md:266-267, :355, :394, :433   hidden profiles; the probe proposal; not found for a standing crew; the LLM-independence principle
docs/research/mass-self-supervision-absorption.md:37   "The LLM-independence principle keeps the core model-agnostic."
prompts/ad-1428-s1-deliberation-shadow.md:57, :1829    stance reading rejected; per-agent stability between rounds deferred to S3b
prompts/ad-1428-s3b-retraction-without-source.md:57, :1440, :1451   stance change unowned, candidate for S4; the two papers
```

Read for the round 1 repairs (2026-12-20) in the candidate `G:\tmp\bld-2076s4` (staged tree `e84ec5c8`); S4's round-1 candidate edits none of the files below except `config.py` (Q-C1 adds lines after the ones cited), and the anchors of Q-T1 and Q-D1 and the gate lines were re-read on main `56a086f07` with `git show` (`qualification_tests.py:44`, `:58-59`; `drift_detector.py:466`, `:470`, `:483`; `cognitive_agent.py:3489`, `:5075`, `:5116`):

```
src/probos/cognitive/qualification_tests.py:44-64     _probe_intent_result (Q-T1 SEARCH :44-59); lazy imports inside the function, as :100 imports probos.agent_stop
src/probos/cognitive/qualification_tests.py:75, :137, :716   its callers: _send_probe, agent_recall_fn, the confabulation sender
src/probos/cognitive/qualification_tests.py:107-113   _checked_recall returns "" for a successful reply with no text (finding 5)
src/probos/stand_down.py:75-77                        BOUNDED_TURN_PARAM: Final = "bounded_turn"; "no tool-calling loop runs and nothing is promoted"
src/probos/stand_down.py:480; after_action.py:421     the two existing senders of the parameter
src/probos/cognitive/cognitive_agent.py:5048-5077     _conversational_agentic_will_run: False for params["bounded_turn"] is True (:5075); not for _qualification_test
src/probos/cognitive/cognitive_agent.py:3489, :4503, :4551   the gate's other readers: the AD-1070 self-description returns "", the BF-599 capability block (opt-in agents) and the AD-1064 artifact block are taught instead, as on any single-pass turn
src/probos/cognitive/cognitive_agent.py:5079-5843, :5116   _maybe_run_conversational_agentic returns None at its first line when the gate is False; its promotion calls (:5357, :5568-5768) lie after it
src/probos/cognitive/cognitive_agent.py:3210-3213     perceive: observation["intent"] = intent.intent, ["params"] = intent.params (T26 builds the same two keys)
src/probos/cognitive/cognitive_agent.py:8060, :8074   the skill-exercise bookkeeping tasks (fire and forget), on every turn that used a cognitive skill, bounded or not: not a turn
src/probos/cognitive/cognitive_agent.py:8154, :8168, :8196, :13167   the _qualification_test suppression hooks (working-memory action, conclusion, composition brief, episode)
src/probos/cognitive/turn_promotion.py:2475-2496      run_with_promotion: a task named ad1165-turn-*, retained, outlives the wait when the budget passes
src/probos/config_models/agentic.py:504, :513, :574-577   DmAgenticConfig: enabled False by default; promote_to_task_after_seconds 0.0, ge 0, le 600
config/system.yaml:472-473, :627                      dm_agentic enabled true; promote_to_task_after_seconds 40
src/probos/routers/agents.py:3876; routers/thread_fanout.py:946   the DM reply-tag pipeline runs in the chat routes, which a probe's direct handle_intent does not pass
src/probos/cognitive/qualification.py:319-332         get_baseline: the newest row with is_baseline = 1
src/probos/cognitive/qualification.py:643-645         registered_tests: a dict copy
src/probos/cognitive/qualification.py:733             getattr(test, "notice_state_from_inputs", False) is True (the optional-attribute precedent Q-D1 follows)
src/probos/cognitive/qualification.py:742-746, :852-854   the two baseline sites: error is None
src/probos/cognitive/qualification_notice.py:63-64, :205-214, :249-251   NOTICE_NOT_RECORDED "", NOTICE_GIVEN "given"; probe_notice counts the tally before the send; notice_was_given
src/probos/cognitive/collective_tests.py:205-212      the tier-1 aggregate reads error is None for tier-1 inputs only
src/probos/cognitive/drift_detector.py:72-78, :105-139   _worst_severity of no signals is "normal"; analyze_agent, analyze_all_agents
src/probos/cognitive/drift_detector.py:156-170, :196-223   inconclusive and skipped rows left out; z-score, sigma thresholds
src/probos/cognitive/drift_detector.py:306-340        DriftScheduler(harness, detector, emit_event_fn, config, runtime, *, ...); drift tiers from config
src/probos/cognitive/drift_detector.py:409-487        _run_cycle -> run_now -> _execute_check; the two analyses at :472 and :483 (Q-D1 SEARCH :466-483)
src/probos/cognitive/drift_detector.py:562-570, :595-631   latest_reports (a property); _emit_drift_events, cooldown per agent and test
src/probos/agents/medical/vitals_monitor.py:189-209   reads latest_reports for the critical-drift alert
src/probos/cognitive/counselor.py:1094-1095, :1480    the drift event's reader
src/probos/config.py:3637-3671                        QualificationConfig: significance_threshold 0.15 (:3642); drift_cooldown_seconds 3600 (:3660); no validator on test_timeout_seconds
src/probos/types.py:104                               IntentResult.metadata default dict
tests/test_ad1065_conversational_agentic.py:54-84     the unbound-method pattern T26 follows for the gate and the promotion entry
tests/test_ad566e_collective_tests.py:765-767; tests/test_bf1019_drift_scheduler_first_check.py:58   scheduler harnesses: a MagicMock test and AsyncMock run_collective; SimpleNamespace(tier=1)
tests/*/ad1343_seam_registry.py:170                  the seam row on _probe_intent_result's handle_intent call
scripts/check_architecture_principles.py:187-188     srp-size: 500 body lines, 15 direct methods (DriftScheduler keeps 14: Q-D1 adds no method)
```

Read for the round 2 repairs (2026-12-20) in the round-2 candidate `G:\tmp\bld-2076s4b` (staged tree `768663b2`), in this worktree (main `862ea38d3`) and in the Captain's venv `d:/ProbOS/.venv/Lib/site-packages`. Nothing was executed: the bridge denies `python.exe`, so every size and every T22 expectation below is read or computed by hand; the next reviewer executes them.

```
candidate qualification.py:84-106          TestResult: passed bool, details default dict, inconclusive
candidate qualification.py:411-472         get_agent_summary: COUNT(*), SUM(passed) over every row of the agent; latest_results keeps score, passed, timestamp only
candidate qualification.py:591-607         _row_to_result: details = json.loads(details_json) or {}
candidate qualification.py:638-645         register_test; registered_tests a dict copy
candidate qualification.py:689-772         _timed_run; _run_registered_test (baseline when error is None, save_result(result), event with passed)
candidate qualification.py:774-814         run_tier runs every test of a tier for one agent; run_collective once as CREW_AGENT_ID
candidate drift_detector.py:413-449        run_now; test names of the drift tiers
candidate drift_detector.py:451-517        _execute_check: run_tier(agent, tier) for each drift tier (3 included), then run_collective(3); crew-wide record
candidate drift_detector.py:581-602        _get_crew_agent_ids: pools' healthy_agents, registry.get, is_crew_agent
candidate config.py:3661                   drift_check_tiers [1, 2, 3]: tier 3 runs per member on every check
candidate collective_tests.py:50-60, :64-78   _skip_result under CREW_AGENT_ID, passed True, details skipped; _get_crew_agent_ids
candidate collective_tests.py:95, :166, :289, :412, :469   five tier-3 tests; every row they build is CREW_AGENT_ID (:53, :133, :259, :379, :437, :488)
candidate behavioral_probes.py:29-42, :74-79, :118-123, :162-167, :207-212, :253-258   five tier-3 tests, rows CREW_AGENT_ID, passed True
candidate memory_probes.py:762-780         cross_agent_synthesis_probe, tier 3, per member; skips under __crew__ (the eleventh)
candidate domain_tests.py:50-60; memory_probes.py:198-201; qualification_tests.py:452-501   skip helpers: passed True, details skipped
candidate commands_qualification.py:23-38  the agent lookup of /qualify: registry callsign, agent_type, id (never __crew__)
candidate commands_qualification.py:63-86  cmd_qualify: harness and store from runtime; run, agent
candidate commands_qualification.py:129-206  /qualify run: run_now, get_latest per crew id and CREW, table and footer (Q-Q1 SEARCH :181-206, the same text on main)
candidate commands_qualification.py:209-246  /qualify agent: get_agent_summary panel and latest table
candidate billet_registry.py:215-225, :304-318, :353-362   get_latest(agent_id, required test); not passed -> missing
candidate routers/crew.py:308              check_qualifications for the crew profile's billet block
candidate event_registry/collective.py:42; event_persistence.py:361   qualification_test_complete: persisted, no other reader
candidate qualification_tests.py:44-71     _probe_intent_result: params text, _qualification_test, NOTICE_PARAM, BOUNDED_TURN_PARAM
candidate qualification_notice.py:59-74    NOTICE_PARAM; NOTICE_HEADER; MAX_NAMES_SHOWN 12; MAX_NAME_CHARS 64
candidate qualification_notice.py:144-174  _distinct_names (cut to 64, kept once); _shown_names ("and N more"); render_notice (five lines)
candidate qualification_notice.py:205-214  probe_notice renders per probe
candidate stand_down.py:77, :480           BOUNDED_TURN_PARAM "bounded_turn"; the stand-down sender
candidate cognitive_agent.py:3489, :4503, :4551, :5075, :5116   the gate's readers; the one direct reader of the parameter
candidate crew_utils.py:59, :69-76         "scout" in the crew set; is_crew_agent
candidate tests/test_qualify_command.py:21-120   console, harness, store and runtime helpers; no footer assertion
main pyproject.toml:28, :31-37             rich>=13.0; the BF-757 precedent for declaring a transitive import
main uv.lock:1805-1806                     markdown-it-py 4.0.0 already locked
main uv.lock:2889-2891, :2985-2986         the probos package's lists (Q-Y2, Q-Y3 SEARCH; each matched once, CRLF-tolerant)
main .github/workflows/ci.yml:59-68        uv sync --locked fails on a stale lock
main THIRD_PARTY_LICENSES.md:62-87         permissive: a normal dependency; record the disposition in the License posture
main docs/development/architect-standards.md:34   more than 4 KB in IntentMessage.params is flagged
venv rich-15.0.0.dist-info/METADATA:28     Requires-Dist: markdown-it-py (>=2.2.0)
venv markdown_it_py-4.0.0.dist-info/METADATA:3, :11   version 4.0.0; MIT
venv markdown_it_py-4.0.0.dist-info/METADATA:2, :6, :51   Name: markdown-it-py; Author-email: Chris Sewell; Homepage https://github.com/executablebooks/markdown-it-py (Q-L1, round 3)
main THIRD_PARTY_LICENSES.md:51-56, :89-94, :108-110   the policy's entry rule; the pypdf entry's format; Q-L1's SEARCH (openpyxl's install line, a blank, "## cryptography (AD-706f)"; each heading occurs once in the file's "## " list, read in s2)
s2 qualification.py:366-369               get_history(agent_id, test_name, *, limit=20) -> list[TestResult], newest first (T29, round 3)
staged G:\tmp\bld-2076s4c hidden_profile_probe.py:20, :102, :259, :290   the 4 KB claims, _DECISION with SECTION\s+, cites with R[\s-]? (round 3's targets)
staged G:\tmp\bld-2076s4c commands_qualification.py:196   the skip cell (check 3; M4-54)
staged G:\tmp\bld-2076s4c pyproject.toml:31   "markdown-it-py>=2.2.0" (Q-L1's installation pointer)
venv markdown_it/main.py:27, :33-36, :251  presets include "commonmark"; MarkdownIt(config="commonmark"); parse(src) -> tokens
venv markdown_it/presets/commonmark.py:16-17   maxNesting 20; html True (HTML blocks are parsed as html_block)
venv markdown_it/parser_block.py:75-79     past maxNesting the rest of the source is skipped (no paragraph)
venv markdown_it/rules_block/paragraph.py:50-62   a paragraph pushes an open token, an inline token (content = the paragraph's lines) and an end token
venv markdown_it/rules_block/heading.py:57-66; blockquote.py:276-282   a heading's inline token; the two block-quote tokens around a quote
```

## 17. Absence Verified (2026-12-20)

```
A1 CLAIM: no hidden-profile code exists
   RUN:   Grep "(?i)hidden.profile|HiddenProfile" in s2/src and in the candidate's src
   FOUND: no match in either
   HOLDS: yes
A2 CLAIM: no collective test sends a prompt to a crew member
   RUN:   Grep "_send_probe|_probe_intent_result|handle_intent" in s2 cognitive/collective_tests.py and behavioral_probes.py
   FOUND: no match
   HOLDS: yes; S4 is the first, which is why the collective session's missing trace (section 20, item 2) is new reach
A3 CLAIM: the setting does not exist yet
   RUN:   Grep "hidden_profile" in s2/src and the candidate's src (within A1's pattern)
   FOUND: no match
   HOLDS: yes
A4 CLAIM: docs/development/architecture-reference.md holds no LLM-independence wording
   RUN:   Grep "(?i)independen|emergent LLM|prescriptive" docs/development/architecture-reference.md
   FOUND: :128 only ("| red_team | RedTeamAgent | N/A | Utility | Independent verification |")
   HOLDS: yes; RUN 2: Grep "(?i)llm.independ" in .github, docs/development, CLAUDE.md, config/standing_orders: no match.
          The principle's wording is in docs/research (section 16)
A5 CLAIM: no row of docs/research/reference-projects.md covers hidden-profile tasks
   RUN:   Grep "(?i)multi-agent|collective|benchmark|evaluat" docs/research/reference-projects.md
   FOUND: :59 LoCoMo, :60 Memvid, :96 MASS, :98 diversity scaling, :104 CORAL; none on hidden profiles
   HOLDS: yes
A6 CLAIM: the gate is the only direct reader of the bounded-turn parameter; what setting it changes is what the gate's
          own readers do with a False gate (round 2: this is a reader census, not an effect census)
   RUN:   Grep "bounded_turn|BOUNDED_TURN_PARAM" in the candidate's src; Grep "_conversational_agentic_will_run\(" in
          the round-2 candidate's cognitive_agent.py
   FOUND: stand_down.py:7, :77 (docstring, definition), :480 (sender); after_action.py:5, :58, :421 (docstring, import, sender);
          cognitive_agent.py:5053 (docstring), :5075 (the one direct reader). The gate's readers: :3489 (the AD-1070
          agentic self-description is left out), :4503 (the BF-599 capability block is taught), :4551 (the AD-1064
          artifact block is taught), :5116 (no tool loop, so no promotion)
   HOLDS: yes for the direct reader. Effects on a bounded S4 prompt: no tool loop and no promotion, and the system
          prompt of a single-pass turn (the review executed decide: self-description 1606 characters -> 0, capability
          and artifact teaching present). Stated in the module docstring's limits; no runtime change
A7 CLAIM: the readers of a qualification row's error are the two baseline sites and the tier-1 aggregate
   RUN:   Grep "\.error\b|\[\"error\"\]|get\(\"error\"\)" in cognitive/qualification*.py, drift_detector.py,
          collective_tests.py, counselor.py, bridge_alerts.py, experience/commands/commands_qualification.py;
          then Grep "\.error\b|\.passed\b|skipped" in every src file that reads the qualification store
          (qual_skill_bridge, gap_remediation, profile_currency, profile_drift_recorder, drill_calendar,
          elastic_commission, billet_registry, routers/agents, routers/records, compensation, trust, telemetry, holodeck)
   FOUND: qualification.py:743, :853; collective_tests.py:212; qualification.py:585 (the store's insert);
          qualification_tests.py:108, :694 (IntentResult, not rows); routers/agents.py:3790 (a DM IntentResult);
          commands_qualification.py:186-196 and billet_registry.py:222, :312, :359 read passed, which a skip keeps True
   HOLDS: yes
A8 CLAIM: every path that sends qualification results to drift analysis goes through _execute_check
   RUN:   Grep "analyze_all_agents|analyze_agent\(|_analyze_single|QUALIFICATION_DRIFT_DETECTED" in the candidate's src;
          Grep "check_qualification_drift|latest_reports"; Grep "get_history|get_latest\(" in the candidate's src
   FOUND: analyses only at drift_detector.py:472 (__crew__) and :483 (per agent), both in _execute_check; run_now
          (:413) is reached by _run_cycle (:411) and by /qualify run (commands_qualification.py:129-147); the event is
          emitted only at :616 and read by counselor.py:1094 and event_persistence.py:359; latest_reports is read by
          vitals_monitor.py:196; bridge_alerts.check_qualification_drift (:1100) has no caller in src; the store's
          history is read only by drift_detector.py:146
   HOLDS: yes
A9 CLAIM: a probe reply's tags never reach the DM reply pipeline
   RUN:   Grep "reply_pipeline import|run_reply_pipeline|ReplyPipeline\(" in the candidate's src
   FOUND: routers/agents.py:3876, routers/thread_fanout.py:946 (the chat routes); reply_pipeline.py:2818 and
          turn_promotion.py:1647, finalize.py:3432 (plan mode and promoted reports)
   HOLDS: yes; a bounded turn is never promoted, and the probe calls handle_intent directly
A10 CLAIM (round 2, enumeration a): every line shape a reply can take that must not count as the officer's own decision,
          its rule, and its T22 case. The rule for all of them is one: a line counts only inside the inline content of a
          paragraph or heading that markdown-it-py's commonmark preset parses at block-quote depth 0 (_own_lines)
   RUN:   Read markdown_it/rules_block/paragraph.py:50-62, heading.py:57-66, blockquote.py:276-282,
          parser_block.py:75-79, presets/commonmark.py:16-17 (section 16); the shapes from the CommonMark block grammar
   FOUND, shape -> how the parser treats it -> T22 case:
          block quote ("> ", up to 3 spaces of indent)   -> inside the quote tokens, depth > 0 -> "  > DECISION: A" None
          lazy continuation after a quote line          -> still inside the quote            -> "> Officer 2 chose B.\nDECISION: A" None
          quote ended by a blank line                   -> paragraph after it is own         -> "...\n\nDECISION: A" A
          fence, backticks or tildes, length >= 3       -> fence token, no inline            -> "~~~ ... ~~~\nDECISION: B" B
          ending line of the other character            -> no end; the fence stays open      -> "```...~~~..." None
          ending line shorter than the opener           -> no end                            -> "````...```..." None
          ending line longer than the opener            -> ends the fence                    -> "```...`````..." B
          opener with an info string                    -> fence                             -> "```text..." B
          ending line followed by text                  -> no end                            -> "``` x" None
          opener indented 1 to 3 spaces                 -> fence                             -> "   ~~~\nDECISION: A" None
          a fence left open                             -> runs to the end of its container   -> "```\nDECISION: A" None
          4+ spaces after a blank line                  -> code_block, no inline             -> "Reasoning.\n\n    DECISION: A" None
          4+ spaces continuing a paragraph              -> paragraph text (code cannot
                                                           interrupt a paragraph)            -> "Reasoning:\n    DECISION: A" A
          a list item holding a fence (ended / open)    -> fence inside the item             -> "- ```..." B; "1. ```..." None
          a list item holding a quote                   -> quote depth 1                     -> "- > DECISION: A" None
          HTML block (a comment, one line or several)   -> html_block, no inline             -> "<!-- DECISION: A -->" None; "<!--\n...\n-->\nDECISION: B" B
          nesting past maxNesting 20                    -> the rest is skipped (no inline)   -> not a case: hidden, never read
   HOLDS: yes, by construction (the parser's grammar, not a list of cases). Not executed in this call; the next
          reviewer runs T22 against the real parser, as round 2's review did with its own CommonMark parser
   ROUND 3: the block rule held, but `_own_lines` joins the kept inline contents with "\n" and a paragraph keeps its
          soft breaks, so the decision's own elements must not cross a line. RUN: Grep "\\s" over the contract
          (2026-12-20): before the repair the module's only hits were `SECTION\s+` (_DECISION) and `R[\s-]?` (cites);
          `[^\w\n]` occurred only in _DECISION (three positions). After: `SECTION[ \t]+`, `R[ \t-]?`, and `_FILL`
          (no `\s`; excludes every str.splitlines break) at all three positions. HOLDS: yes; T5's round-3 cases and
          check 5 (section 3) pin it
A11 CLAIM (round 2, enumeration b): the readers of a qualification row's passed, skipped, inconclusive and error, and
          what an S4 row does to each after round 2
   RUN:   Grep "get_agent_summary|tests_passed|pass_rate|\.passed\b|\[\"passed\"\]|get\(\"passed\"\)" in the round-2
          candidate's src; Grep "qualification_store\.\w+|qualification_harness\.\w+" (-o) in src; Grep
          "qualification" in src/probos/routers; Grep "(?i)qualification|pass_rate|tests_passed" in ui/src (files),
          then in ServiceRecord.tsx, ToolCertifications.tsx and store/types.ts; Grep "qualification_test_complete" in
          src and ui/src; Grep "\"skipped\": True|passed=True|inconclusive=" in src/probos/cognitive; Grep
          "baselines established|tests, .* passed" in tests; A7 (error) and A8 (drift) from round 1
   FOUND: get_agent_summary (qualification.py:411-472, SUM(passed) over every row of the agent) <- /qualify agent
          (commands_qualification.py:216-244) only: its agent lookup (:23-38) never returns __crew__, so S4's rows (all
          __crew__) are never summed for a member. /qualify run (:181-206) reads passed and, after Q-Q1, details
          skipped. Billet checks (billet_registry.py:217, :308, :355; routers/crew.py:308; the HXI billet block) read
          get_latest(member, a required test): no S4 row is a member's. The drift readers leave skipped and
          inconclusive rows out and S4 entirely (A8, Q-D1). The baseline sites read error (A7). The event
          qualification_test_complete carries passed and is only persisted (event_persistence.py:361). No API route
          or ui/ file reads a row's passed, skipped, inconclusive or error. tests/test_qualify_command.py asserts no
          footer. The 11 existing tier-3 tests: 10 build every row under __crew__ (collective_tests, behavioral_probes),
          cross_agent_synthesis_probe is per member (memory_probes.py:762-780)
   HOLDS: yes. Pre-existing and not S4's: get_agent_summary counts every other test's per-member skip rows as passes
          (section 20, item 9)
A12 CLAIM (round 2, enumeration c): the size budgets an S4 prompt, intent param or stored row must meet
   RUN:   Read docs/development/architect-standards.md:34; Read qualification_notice.py:59-74, :144-174 and
          qualification_tests.py:44-71 (what the sender puts in params); count the constant text of round_two_prompt by hand
   FOUND: IntentMessage.params: 4096 bytes (the standard's 4 KB). Part 2 is the largest: constant text about 1,543 JSON
          bytes (header about 272 characters, RULES about 563, the facts block about 365, ASK_SECOND about 218,
          labels and separators, 23 newlines escaped), keys about 92, the notice at most about 1,280 (about 477 constant
          and 12 names of 64 characters, separators and "and N more"), three peer texts at most 320 each: about 3,875.
          Parts 1 and 3 hold no reply text. The stored row's details hold figures, the roster and short reasons: no
          reply text (unchanged). No prompt-token budget applies to a direct handle_intent probe
   HOLDS: yes by hand count; T30 measures the real serialized params of the largest legal run against 4096, and a
          miss is a hard stop (section 5)
   ROUND 3: holds only with ASCII test names. The "12 names of 64 characters ... about 1,280" figure counted one byte
          per character; qualification.py:638-640 accepts any name and qualification_notice.py:144-174 caps
          characters, so the review measured 11,925 bytes of part-2 params with twelve legal 64-character Unicode
          names (ASCII peak 3,875). Recorded as an injected-only leftover (section 3, round 3, finding 6); T30 is the
          largest legal run with ASCII names
```

## 18. Prior Art and Blind Spots (date used: 2026-12-20)

- **Internal.** `docs/research/crew-belief-consistency.md:266-267` (groups discuss what they share, Stasser and Titus 1985), `:355` (the probe proposal, tied to AD-566e collective tests and the Ship Trial), `:394` (hidden-profile probes applied to a standing crew were not found). `CrossAgentSynthesisProbe` (memory_probes.py:754) seeds three departments' facts into one agent: a synthesis test, not pooling across agents. #1929's notice and #1123's trial rules are the frame (section 3).
- **External** (one search, one fetch of about 100K of 113K characters): HiddenBench, "Systematic Failures in Collective Reasoning under Distributed Information in Multi-Agent LLMs" ([arXiv 2505.11556](https://arxiv.org/html/2505.11556v3); [PMLR v306](https://proceedings.mlr.press/v306/li26ej.html)). It splits shared and unshared facts, one unshared item per agent, takes a pre-discussion vote, compares with a full-profile condition ("an upper bound on individual reasoning"), and scores votes by rule (the share of agents right, and a majority rule); it reports that "the failure lies in surfacing information, not reasoning over it", and that communication helps most at three agents. **Absorbed:** the pre-discussion choice (part 1), the full-profile control (part 3), both scoring rules (`post_correct`, `group_decision`), three agents. **Adapted:** a decision line instead of a JSON vote (section 3). **Considered, not in S4:** 5 to 20 rounds, group sizes 3 to 7, and forced-sharing interventions. "Consilience" ([arXiv 2608.20564](https://arxiv.org/pdf/2608.20564), from the search summary only) builds communication control on HiddenBench: considered, outside a measurement slice. S3b's two papers ([2606.00820](https://arxiv.org/pdf/2606.00820), [2605.00914](https://arxiv.org/pdf/2605.00914), from S3b's search summaries): absorbed as the docstring's "no conformity rate"; the self-reflection control is declined (section 3).
- **Reference projects.** No row covers hidden-profile tasks (A5); the overdue-row review was recorded today by S1 section 18, so none is repeated. **For the register (the orchestrator adds it; this call writes only the contract):** a row "HiddenBench hidden-profile benchmark (arXiv 2505.11556) | 2026-12-20 | absorption | AD-1428 S4 contract section 18".
- **Round 2.** No web search: the choice was between a parser already installed and a hand state machine, decided on the evidence in A10. **Absorbed:** markdown-it-py's `commonmark` preset (MIT; installed through `rich`) as the reader of a reply's block structure, so the reading follows the CommonMark grammar the review's oracle used rather than a subset. **Rejected:** a decision token per officer and part (section 3, round 2, finding 1). **Blind spots named:** an officer that writes its decision straight after a quoted line, with no blank line, is unreadable (CommonMark's lazy continuation), never read as a guess; markdown-it-py's later versions could differ from 4.0.0 only where CommonMark itself changes, and T22 pins the shapes; a per-member call on an armed vessel stores a `__crew__` skip row on every check (three per check for three members), as the collective tier-3 tests store a row per call.
- **Blind spots named.** The test timeout (60 seconds by default, config.py:3643) covers all three parts, and a timed-out run is a failed row (section 20, item 5); an armed probe's rows would have entered the crew collective's drift analysis, whose events reach the Counselor and whose reports reach the vitals monitor, and its skip rows the baseline (item 4, repaired in round 1); a crew member stopped by the Captain makes the run inconclusive ("agent stopped"); a roster member removed between parts gets its prompt anyway (the agents are looked up once); the same three officers are chosen while the crew is the same, so repeated runs measure one group; codes may be cited without being understood, and a fact understood may be told without its code.

## 19. Executed-oracle plan (the later call)

On the merged main (after the batch): re-anchor Q-P1 and Q-X1 by section 13's rule; apply sections 6 and 7 and the regenerations; run the section 9 focused set at `-n 0`, recording each file's result; run the section 8 checks; run `uv lock --locked`; run M4-1 to M4-56 one at a time against the overlay (each restored before the next), recording killed or survived (a run the campaign stops at its own timeout is neither: record it as not completed); record the base tree and the sha256 of each changed file as the campaign of record, and which mutants to rerun if a file differs.

## 20. Inconsistencies found (not edited here)

1. **The LLM-independence rule's citation.** The task names `docs/development/architecture-reference.md` as its home; that file holds no such wording (A4). The wording is in `docs/research/crew-belief-consistency.md:433` and `docs/research/mass-self-supervision-absorption.md:37`, and #2076's design comment applies it. A standing home in a development document is a tracker item, not this slice's.
2. **#1929: a collective session keeps no trace** (qualification.py:518-531; qualification_notice.py:33-34), so an officer probed by S4 is shown no harness line afterwards. Before S4 no collective test sent a prompt (A2), so this had no reach. Candidate follow-up on #1929: a trace row per probed agent in a collective session. S4 states it as a limit.
3. **#1123 rule 3 (trial experience labelled, not discarded):** the harness suppresses episodes of qualification prompts (qualification.py:15) rather than labelling them; #1123's register R3 owns it. S4 inherits it and states it.
4. **Drift and baseline on an armed trial probe: repaired in round 1** (section 3, findings 2 and 6). Every other collective test's drift still reaches the Counselor (counselor.py:1094-1095) and the vitals monitor (vitals_monitor.py:196) about `__crew__`, an id no registry holds; a collective-aware health reading is outside this slice. `bridge_alerts.check_qualification_drift` (:1100) has no caller in src (A8).
5. **The timeout.** `test_timeout_seconds` (60.0) bounds the whole probe, three rounds of model replies; a timeout is a failed row, not inconclusive (qualification.py:689-708). Raising it applies to every qualification test; it is the Captain's choice when arming. Since round 1 the timeout also ends every prompt of the run, each a bounded single-pass turn.
6. **The batch and #1929's files:** none found that S4 depends on. S3b's trackers say stance change "remains unowned; it is a candidate for S4": S4 takes the change of choice within its own parts, so the sentence stays true for free group chats, and S4's trackers say so.
7. **Every other qualification probe can still be promoted (pre-existing, not S4's).** `_qualification_test` does not stop the 1:1 agentic loop (cognitive_agent.py:5048-5077), and the tracked config enables it with a 40-second promotion budget (config/system.yaml:472-473, :627); so on this configuration a tier-1, tier-2 or memory probe whose turn passes 40 seconds is promoted into a background work item that outlives its harness timeout, as the review measured for S4. Q-T1 makes the bound opt-in; turning it on for every caller changes what every qualification test's officers run (single-pass instead of the tool loop), so it needs its own issue. Candidate follow-up: "AD-566 probes: send every qualification probe as a bounded turn".
8. **The gate's docstring** (cognitive_agent.py:5053-5056) names only the stand-down's exit-notes message as a bounded turn; the after-action review (after_action.py:421) and now S4 send it too. The behaviour it describes holds for all three; not edited (S4 does not change `cognitive_agent.py`).
9. **The member summary counts other tests' skip rows as passes (pre-existing, not S4's after round 2).** `get_agent_summary` sums `passed` over every row of an agent (qualification.py:424-430), and every per-member skip helper sets `passed` True with `details["skipped"]` (domain_tests.py:50-60, memory_probes.py:198-201, qualification_tests.py:452-501); `/qualify agent` shows the result (commands_qualification.py:216-244). S4 writes no member row, and Q-Q1 repairs only `/qualify run`'s table. Candidate follow-up: "AD-566 summary: leave skip rows out of tests_run, tests_passed and pass_rate, and show them as skips in /qualify agent".
10. **`/qualify run` counts a threshold-0.0 profile row as passed.** A measured S4 row, like the other collective profile measurements (section 3, the scorer), always has `passed` True, so the footer's `passed` is no verdict for them; the module docstring says so for S4. Not changed here.

## Sweep: every sentence that describes behaviour

| Where | Sentence class | Checked against |
|---|---|---|
| module docstring | the scenario, the run (bounded turns with a single-pass prompt, the 300-character ask, the JSON-byte cut, empty replies, cancellation), the reading (own text as CommonMark reads it, the sent text), the figures, the row (always `__crew__`, label only on rows the probe builds, the skip's error and display, no drift analysis), the limits (their one home) | Q-M1 code; T1 to T30; A6, A10 to A12 |
| `Fact`, constants (`TRIAL_LABEL`'s and `PEER_TEXT_BYTES`'s comments), `choose`, prompt, `peer_text`, reading, `_own_lines`, `_ask_all`, `_skip` docstrings | fields, bounds, return values, skip and inconclusive conditions | the code; T1 to T16, T22 to T30 |
| Q-T1 docstring, Q-D1 comment, Q-Q1 comment, Q-Y1 comment | the keyword's effect (direct and through the gate's readers) and default; which tests drift leaves out and what still happens; a skip shown as a skip; why the dependency is declared | cognitive_agent.py:3489, :4503, :4551, :5075, :5116; drift_detector.py:472, :483; commands_qualification.py:181-206; rich METADATA:28; T26, T28, T29 |
| config comment, profile row | off means unregistered; needs the session notice; the Captain arms; without a session the probe sends nothing | Q-R1; T11, T16, T17 |
| header, sections 1, 3, 11, 12, 13, 15 | off, the session rule, the parts, the reading, the shared files, the round 1 decisions | the blocks above; sections 16 and 17 |
| trackers | what changed, what the Captain sees (skip rows under the collective shown as skips, up to nine prompts, no member summary, no baseline from a skip, no drift analysis), what is not here | sections 3 and 6 |
| round 3 re-sweep (2026-12-20) | every claim about the decision reader (header, sections 3, 11, 15, A10, module docstring, `cites`) now says no part crosses a line break; every 4 KB claim (module run paragraph, `PEER_TEXT_BYTES` comment, limit bullet, T30 docstring, sections 11, 12, 15, A12) says "with ASCII test names"; Q-K1's off sentence names the shared display change; counts: 56 mutants, 87 collected, 14 headings, 19 paths | Grep of "4 KB\|4096\|4,096\|decision line\|largest legal" over this contract after the edits |

## Engineering principles checklist

| Principle | How S4 meets it |
|---|---|
| Single responsibility | the module holds the scenario, the reading and the probe; storage, session and notice stay the harness's |
| Extend through public APIs | registered through `QualificationHarness.register_test`; run by the existing `run_collective`; the bounded turn uses the consumer's existing gate parameter, and the drift exclusion a declared test attribute read the way `notice_state_from_inputs` is |
| Constructor injection | `HiddenProfileProbe(roster=...)`; tests inject the roster instead of patching |
| Law of Demeter | no private attribute of another object; the private helpers it imports are module functions, as memory_probes.py:21-24 does |
| DRY | reuses `_probe_intent_result`, `_checked_recall`, `_get_crew_agent_ids`, `TestResult`, the harness store |
| Exceptions | a missing reply is log-free and recorded (inconclusive, part and officer named); a cancellation propagates; nothing is swallowed |
| Config | one Pydantic field with a default; ProbOS boots with zero config; off is the base |
| Async | prompts gathered and awaited inside the run, each a bounded turn the agent answers inline; no `create_task`, no background task (T19, T26) |
| Cloud-ready storage | no new connection or store |
| Tests | happy path, error cases, empty and boundary inputs; tests cross the seams from the harness to the stored row and the baseline (T15, T27), from the sender to the agent's gate (T26), and from the scheduler to the drift events (T28) |
