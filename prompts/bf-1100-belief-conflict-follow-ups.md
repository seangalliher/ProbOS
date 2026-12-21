# BF-1100 (#2200, slice S1): belief-conflict follow-ups F1 to F6, N1, N4, N5

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21: after F1 failed on three cases of the existing `s2b2` list-by-id test, adds Q-19 (that test rewritten and renamed), a repository-wide consumer search (section 4, item 7; section 15, A6 to A8) and the counts, kills, brief, PR, tracker and acceptance lines Q-19 moves.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21: after review round 1, re-takes the census counts of section 4 (items 6 and 7) and section 15 (A6 to A8) on a clean checkout of `feba719de` and corrects them and the AD-1428 test descriptions; scopes the "Text" line to hand-authored additions; states F3's narrowing (section 2); qualifies the `list_text` encoding sentences of sections 2 and 16; adds the restored-id exception to section 11. After review round 2, replaces the list of the unbounded `conflict_id` extra lines in section 4, item 7 with per-tree totals and the kinds of name matched, and adds the s2b2:488 stored-entry note to A7.
**Status:** ready to build. Nothing in this contract was executed while drafting it: no pytest, no python. Expected values in the tests were derived by reading; the executed oracle and the mutation campaign run later in separate calls, and a value that differs is a hard stop to the Architect. **Owning issue:** #2200 (slice S1; S2, qualification and the ledger, is a later contract). Commit bodies end with `Refs #2200.`
**Base:** main `feba719de1b8c773c27d518b413bef879a430a2e`. The orchestrator states the files of this slice have not changed since `0a9c0a363`; this call read them in the draft worktree at `862ea38d3` and confirmed with `git diff --stat 0a9c0a363 feba719de -- <the four source files> tests/` (only `test_bf1093_*` and `test_bf1096_*` differ, neither in this slice) and `git diff --stat feba719de HEAD -- src tests` (none of the three source files or the two edited test files listed). Reader enumeration was also run in `G:\tmp\main-read-0a9c0a363` (section 4, item 6). Line numbers below are on that state.
**Number:** BF-1100, from the orchestrator's enumeration (2026-12-21 16:28Z). This call checked: `git log --all -i --grep=BF-1100` returns nothing; Grep `BF-1100` over the worktree returns nothing. No new AD.
**Kind:** one slice: three source files, one new test file, two assertions and one parametrized test rewritten in two existing test files, one tracker. One review, one gate, one PR.
**Text:** every hand-authored addition (test strings, comments, docstrings, the tracker entry, commit and PR text) is ASCII; test strings that need other code points build them with `chr()`. Generated output is outside this line: `scripts/gen_ad_ledger.py` writes the BF-1100 row of `docs/development/open-ads-report.md` with a U+2014, and that row is not hand-edited. No added prose line holds the three banned stems.

## 1. Problem

#2200 carries nine S1 items from #2075's review rounds (issue body, sections "Carried from #2075's follow-up list" and "New from slices 2b3 and 4"). Each is decided in section 2; five are repairs, four are limits accepted and written down.

## 2. Decisions, item by item

**F1, repair (P3, injected-only).** `_render_line` (`cognitive/open_conflicts.py:266-274`) returns stored text raw, and `AgentWorkingMemory.render_context` (`agent_working_memory.py:790-792`) puts it into the prompt. A surrogate code point there makes the request body raise `UnicodeEncodeError` (the premise `tests/test_ad1427_s2b2_hold_and_list_actions.py:769-770` pins). *Can stored values carry one?* The writers of held entries: `HeldConflicts.hold` (no encoding check: `_text`, `:86-93`), called by the tool (`belief_conflicts_tool.py:397`, which refuses non-UTF-8 text first, `:162-177`) and by S2a (`divergence_conflicts.py:170-173`); `from_records` (`open_conflicts.py:394-433`, the AD-573 restore). S2a's values: the topic is `anchor_topic_slug` (`records_store.py:1518`), which `_NOTEBOOK_PATTERN` limits to `[\w-]+` (`proactive.py:238-239`; `\w` admits no surrogate), and the claim value `"notebook entry of {}"` (`divergence_conflicts.py:55`, `:97`) takes the peer's callsign, which is a directory name from `iterdir()` (`records_store.py:1358-1361`), and the source id `notebooks/<dir>/<file>` (`:1404`). A surrogate enters only through a directory or file name written outside ProbOS (on POSIX an undecodable byte reads as a surrogate escape), or a hand-edited stasis file read by `from_records`. Not reachable in ordinary use, so P3. The repair is bounded at the request boundary: `_render_line` replaces any character that does not encode with `?`, an identity on every encodable line. The `list` answer already escapes such a character in the topic, claims, `settles_by` and sources (`_quoted`, `belief_conflicts_tool.py:202-210`: `isprintable()` is False for a surrogate); it does not escape the entry's id, which `list_text` interpolates raw (base `:229`), so a surrogate-bearing id restored by `from_records` (base `open_conflicts.py:233` checks type, blankness and length only) still makes a `list` reply unencodable. That path is pre-existing and injected-only, and is not repaired here (section 11).

**F2 and F3, repair together (input checks, one helper area).** F2: `list` (`:421-425`) and `settle` (`:445-447`) check `conflict_id` for type, blankness and length only. A new `_conflict_id_given` adds `isprintable()` and is used by both, so an id with NUL, a line break, an escape or a surrogate is `INVALID_ID` before the registry is read. F3: `settle`'s sources pass `_sources` only (`:451`) and are stored in `settled_source_ids` (`open_conflicts.py:367-369`) and the row (`retraction_rule.py:513-516`). They now pass `_printable` too, as `hold`'s do (`:382-383`); `INVALID_SOURCES` says "printable". This narrows what `settle` accepts: `str.isprintable()` is False for every character outside ASCII space in the categories Cc, Cf, Cs, Co, Cn, Zs, Zl and Zp, among them NBSP (U+00A0) and the other non-ASCII spaces, the zero-width space, joiner and non-joiner (U+200B to U+200D), the soft hyphen (U+00AD), the BOM (U+FEFF), the bidi controls and U+2028/U+2029. A settle source naming a real store path that holds one of them settled on the base and is refused as `INVALID_SOURCES` now (the reviewer of round 1 ran it for NBSP and U+200B); the same source was already refused by `hold`. Whether a ProbOS writer gives such a path was not checked. One existing test pinned F2's limit: `test_a_conflict_id_that_names_no_held_entry_is_looked_up_once_and_answers_not_held` (`test_ad1427_s2b2_hold_and_list_actions.py:463-471`) expected `NOT_HELD` after one registry read for its `nul`, `newline` and `escape` ids. Q-19 rewrites it as `test_list_by_an_unknown_conflict_id_reads_the_store_once_and_by_an_unprintable_one_not_at_all`: those three expect `INVALID_ID` with no registry read, and `unknown` keeps its old expectation.

**F4, repair.** `RetractionRule.record` returns `row is not None` (`retraction_rule.py:548`) with no warning for a returned None. It now logs one WARNING for both a raise (with traceback, as now) and a None (no traceback), as `record_hold` does (`:558-571`).

**F6, repair.** `_shown` (`belief_conflicts_tool.py:194-199`) joins raw source ids with "; " and " -> ". Each source is now shown through the module's `_cut` (`:213-216`): a JSON string, past `_SHOWN_SOURCE_CHARS` (64) characters its first 61 quoted and `...` after the last quote. Two existing assertions pin the old line and are rewritten (Q-16, Q-17).

**F5, accept and write down.** Paging needs a new parameter and schema for a case that needs one entry holding many long ids; S2a entries hold one id a side (`divergence_conflicts.py:96-97`), and an agent can cite an id it gave itself. Stated in the tool's module docstring, `list` bullet (Q-3).

**N1, accept and write down.** The eleven `exc_info=True` warnings, plus `record_hold`'s `exc_info=error` (`retraction_rule.py:569`) and S2a's (`divergence_conflicts.py:190`), serve diagnosing a store failure; their messages carry ids and paths. Slice 4's two lines log the class alone because their input is a source's content. Converting them would also rewrite `test_ad1427_s2b2_hold_and_list_actions.py:642`, which pins a traceback on a raised hold-row write. Stated as a new "Failure lines" bullet in `retraction_rule.py`'s module docstring (Q-13).

**N4, accept and write down.** Every episode id writer found in `src/` gives an id of the citable form (section 15, A4): `Episode`'s default `uuid.uuid4().hex` (`types.py:696`), dreaming's `f"reflection-{content_hash}"` with 16 hex digits (`dreaming.py:3166-3167`), the memory probes' `_qtest_<name>_<n>` (`memory_probes.py:284`, `:450`, `:459`, `:603`, `:799`, `:933`, `:1086`); the other `id=` sites re-read stored ids (`episodic.py:949`, `:4719`, `knowledge/store.py:189`). Stated in the "Citable episodes" bullet (Q-12).

**N5, accept and write down.** The docstring already states `3.5` versus `3.50` and `1,234` (`retraction_rule.py:55-57`). A normalisation is not safe as one line: trailing zeros can mark precision, and a comma is a decimal point in some locales. Q-11 adds numbers written in words and names S4b (the model reader, already on #2200's Deferred list) as the later remedy.

**N2, move (not built here).** An `experience/panels.py` display change for the Ship Trial's readings is a new surface outside the belief-conflict tools. The orchestrator moves it.

**No DECISIONS entry.** Each accepted limit is stated in the module docstring that owns it; no rule a later change could silently reverse is introduced.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; every body ends with `Refs #2200.`. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.

0. **C0, the contract.** Subject: `Build prompt for the belief-conflict follow-ups of #2200, slice 1`. Path: `prompts/bf-1100-belief-conflict-follow-ups.md`.
1. **C1, the change and its tests.** Apply Q-1 to Q-19. Run F1 and F2 (section 7). Subject: `Belief-conflict tools: held lines always encode, printable ids and sources, quoted refusal sources (#2200)`. Body: the renderer replaces a character that does not encode; list and settle refuse an unprintable conflict id and settle an unprintable source; the settle refusal quotes each source; a settlement row with no row id is logged; four limits written into the module docstrings; seven new test functions; the list-by-id test now expects the unprintable ids refused. Paths: `src/probos/cognitive/open_conflicts.py`, `src/probos/tools/belief_conflicts_tool.py`, `src/probos/cognitive/retraction_rule.py`, `tests/test_bf1100_belief_conflict_follow_ups.py`, `tests/test_ad1427_s2b1_settle_and_retraction_rule.py`, `tests/test_ad1427_s2b2_hold_and_list_actions.py`.
2. **C2, the trackers.** Apply Q-K1 (replace `YYYY-MM-DD` with the commit date), regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: belief-conflict follow-ups, slice 1 (#2200)`. Paths: `PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
3. **One Diff Reviewer round** over C1 and C2 (section 8), then the gate, then the PR (section 10).

**May not:** edit `cognitive/divergence_conflicts.py`, `cognitive/agent_working_memory.py`, `knowledge/records_store.py`, any qualification or ledger file (S2), or any test other than the new file, the two assertions of Q-16 and Q-17, and the one test of Q-19 (`s2b2:463-471`).

**Hard stops (to the Architect):** a SEARCH that does not match exactly once after normalising line endings; a new or rewritten test whose expected value differs from section 9; a mutant marked killed in section 6 that survives; any focused test red outside the new file, the two rewritten assertions and the Q-19 test.

## 4. Check: the consumer census

Enumerated in this call (each search named):

1. **`_render_line` and `render`.** Grep `_render_line|held_conflicts\.render|\.render\(` in `open_conflicts.py` and `agent_working_memory.py`: `_render_line` is called only by `HeldConflicts.render` (`open_conflicts.py:382-385`), which `render_context` calls (`agent_working_memory.py:791-792`). The new `.encode("utf-8", "replace").decode("utf-8")` is the identity on a line that encodes, so every S1 render assertion (`tests/test_ad1427_s1_held_conflicts.py`) and the s2b2 chain test (`:744-774`, whose texts all encode) are unchanged. Grep `surrogate|\\ud[89a-f]|UnicodeEncodeError` in `tests/test_ad1427*`: no S1 test renders a surrogate.
2. **`_shown`.** Called once (`belief_conflicts_tool.py:484`). Grep `Sources: ` over `tests/`: `test_ad1427_s2b1_settle_and_retraction_rule.py:217` and `:495` ("none given", unchanged), `:218` and `test_ad1427_s2b2_hold_and_list_actions.py:678` (rewritten, Q-16 and Q-17), `test_ad1208_cost_bounded_turns.py:1973,1989` (an unrelated model reply). Grep `-> (notebook|settlement_row|unclassified|not_found|lookup_|counted|message|malformed|secondhand|captain_not)` over `tests/`: the same two lines plus an unrelated comment (`test_ad911_yeoman_notebook.py:260`).
3. **The id checks.** The existing refusal tables keep their answers: `test_ad1427_s2b1...:405-409` (no id, None, blank, int, 65 characters) and `test_ad1427_s2b2...:344-346` (blank, None, 65): the helper keeps the type, blank and length checks. The draft's claim that every other test passes a printable `conflict_id` was wrong: `s2b2:463-471` passes `"x\x00y"`, `"a\nb"` and `"\x1b[31m"` to `list` and expected `NOT_HELD` (F1 run of 2026-12-21: those three failed). Q-19 rewrites it; item 7 is the repository-wide search that replaces this item's earlier reading.
4. **Settle sources.** Grep `_settle\(.*(\\x|chr\(|\\n|\\u|\\U|_WORST)` in `tests/test_ad1427*`: none. The `_WORST` text (`s2b1:510`, holds `chr(0x01)`) reaches `rule.record` directly (`:528-529`), not the tool, so F3 does not touch it. `test_ad1427_s2b3...:75-81` and `:217-223` test `episode_citation` and `is_episode_citation`, not the tool.
5. **`record`.** Called by the tool (`:481`, `:488`). The row, its bytes and its return value for a written row are unchanged; a raise still returns False with the same message and a traceback. Grep `return_value=None|settlement row for` in `tests/test_ad1427*`: only the hold-row test (`s2b2:633`); no test counts warnings of `record`. Row readers on main (Grep in `G:\tmp\main-read-0a9c0a363\src`): `deliberation_shadow_store.py:63`, `retraction_measure.py:41` import the category and event names only.
6. **Readers of the three modules, on main.** Grep `open_conflicts import|belief_conflicts_tool|retraction_rule import|divergence_conflicts import|<the three file names>` in `G:\tmp\main-read-0a9c0a363\tests`: 10 files, the 7 `test_ad1427_*` files and `test_ad1428_s1_deliberation_shadow.py:38`, `test_ad1428_s3_independent_convergence.py:41`, `test_ad1428_s3b_retraction_measure.py:27`. Of these three, `s3` imports `episode_citation` only; `s1` (`:678-682`) and `s3b` (`:61`, `:77-81`) construct a `RetractionRule` and call the real `record` and `record_hold` with a real event log (item 7), so they are recording-path consumers, not name importers. Source-text readers: `test_ad1427_s2b3...:401-427` scans `src/` for the literal `"episode_citation"` and asserts it is spelled only in `retraction_rule.py`; the docstring edits add no such literal. `test_ad1152_agentic_correlation.py:380-383` and `test_ad1270e1_config_facade.py` name the config fields only. F1 runs all 10 plus the new file.
7. **Repository-wide re-run (2026-12-21, after F1's three failures; Grep over all of `tests/`, `src/`, `config/`, `docs/`, `prompts/`).**
   - The `conflict_id` counts of the next bullet, the escape count and the constructor and file counts below were re-taken in the round 1 repair with the Grep tool (ripgrep line counts) over `tests/` and `src/` of the clean checkout of `feba719de` at `G:\tmp\main-read-feba719de`; every other count and the call reads are from the draft.
   - `\bconflict_id\b` over `tests/`: 111 lines in 9 files: the 7 `test_ad1427_*` (s1 22, s2a 6, s2b1 15, s2b2 38, s2b3 3, s3 1, s4 20), `test_ad1428_s1_deliberation_shadow.py` 1 (`:682`) and `test_ad1428_s3b_retraction_measure.py` 5 (`:77-81`). The two AD-1428 files pass `"c1"` to `"c5"` to `RetractionRule.record` and `record_hold` directly, not to the tool. Over `src/`: 46 lines in 3 files (`open_conflicts.py` 18, `belief_conflicts_tool.py` 21, `retraction_rule.py` 7). The unbounded `conflict_id` over both: 164 lines in 14 files (`src/` 50 in 4, `tests/` 114 in 10); the 7 extra lines name `belief_conflict_ids`, `conflict_id_of`, `conflict_identity` or a test function, none of them a consumer of the changed behaviour.
   - Values reaching the tool's `list` or `settle` as `conflict_id` (read at each hit; `_settle` is used in 2 files, s2b1 33 hits and s2b3 3): store ids (`metadata["conflict_id"]`, `entry.conflict_id`), `"abc"`, `"0" * 12`, and the refusal-table values `None`, `" "`, `"   "`, `12`, `"c" * 65`, `"x" * 65` (type, blank, length: unchanged answers). The only unprintable ones are `s2b2:463`'s three (Q-19). Calls: s2b1 `:208`, `:330`, `:345`, `:357`, `:371`, `:389-390`, `:401-418`, `:449`, `:467-468`, `:489`, `:503`, `:610`, `:651`, `:669`, `:692`, `:743`; s2b2 `:278-281`, `:301`, `:342-349`, `:469`, `:670-671`, `:702`, `:734`; s2b3 `:445`, `:504`; s4 `:285`, `:308-314`, `:467`.
   - `HeldConflicts.get` in `src/`: called only at `belief_conflicts_tool.py:437` (list) and `:465` (settle), both behind the new helper. Tests that call `held_conflicts.get` directly (e.g. s2b2 `:228`, `:300`; s2b1 `:392`) bypass the tool; the store is not changed.
   - Settle `sources` (every hit above, read): s2b1 `:208-215`, `:297`, `:318`, `:345`, `:371` (`" episode:x "`, `""`, `"  "`: stripped or dropped by `_sources` before `_printable`), `:413-418` (refused by `_sources` already), `:481`, `:503`, `:610`, `:651`, `:669`, `:743`; s2b2 `:670-671`, `:702`, `:734` (ids at `:719`: `"; "`, a quote and a bracket, all printable); s2b3 `:444` (regex `[0-9A-Za-z_-]`), `:504`; s4 `:284`, `:465`. None unprintable. Grep `\\x|\\u|\\U|\\N\{|chr\(` over `tests/test_ad142[78]*.py` at `feba719de`: 39 lines in 6 files (s1 2, s2b1 4, s2b2 24, s2b3 2, s4 4, `test_ad1428_s4_hidden_profile_probe.py` 3, the last naming no belief-conflict module). Read line by line: the unprintable source ids are at s2b1 `:269` (`rule.judge` directly, `:284`, not the tool) and s2b2 `:371-374` (`hold`, already `_printable`); s2b2 `:463` is Q-19's `conflict_id` cases; the rest are topics, claims, `list_text` texts, citation-form, support-reader or probe inputs, or printable characters.
   - Tests that construct the tool or the rule (`RetractionRule(`, `BeliefConflictsTool(`, `register_belief_conflicts_tool(`): 48 lines in 6 files over `tests/` (s2b1 26, s2b2 11, s2b3 3, s4 6, `test_ad1428_s1_deliberation_shadow.py:678` 1, `test_ad1428_s3b_retraction_measure.py:61` 1), all in F1; over `src/`, 4 more (`runtime.py` 2, `belief_conflicts_tool.py` 2). Files naming `belief_conflicts|open_conflicts|retraction_rule|held_conflicts` in `tests/`: 13; the 7 `test_ad1427_*` and the 3 `test_ad1428_*` of item 6 (F1; `s1` and `s3b` call the real recording methods, `s3` imports `episode_citation` only), and `test_ad1152_agentic_correlation.py:380-383`, `test_ad1270e1_config_facade.py:1601-1602` (config fields), `test_ad1156_plan_execute_mode.py:84` (the tool id in a list): those last three name only and run in the gate only.
   - Agent-facing text: `belief_conflicts|conflict_id` over `config/`: 0. `sources must be a list|-> (settlement_row|notebook|unclassified|not_found)|"Sources: "` outside `tests/` and this contract: `belief_conflicts_tool.py:98`, `:197` (changed here) and the built contracts `prompts/ad-1427-s2b1-*.md`, `ad-1427-s2b2-*.md`, `ad-1427-s4-*.md` (history, not read by an agent); `docs/`: 0. `INVALID_ID`'s text (`:92-95`) does not change.
   - F4's warning count: `caplog` on `probos.cognitive.retraction_rule` in s2b1 `:607` (counts "is a notebook" lines only), s2b3 `:252` (`episode_citation`, no `record`), s2b2 `:636-642` (the hold row), s4 `:427`, `:466-481` (real `EventLog`, a row id is returned). `return_value=None` on an event log: only s2b2 `:633` (hold row). `_bare` rules have `event_log=None`, and `record` returns before the write (`retraction_rule.py:511`). No other test counts `record`'s warnings.
   - F1's render line: `_render_line|held_conflicts\.render\(|Held belief conflicts` in `src/`, `tests/`, `config/`: `open_conflicts.py` 3, `agent_working_memory.py:792`, `belief_conflicts_tool.py:306` (description text), `provider_setup.py` 4 (its own `_render_line`, unrelated); tests s1 2, s2b1 2 (`:214`, encodable), s2b2 1. The change is the identity on an encodable line.
   - **Run where:** every test that passes a `conflict_id` or settle `sources`, counts `record`'s warnings or renders a held line is in F1's 11 files; the gate alone runs `test_ad1152_*`, `test_ad1156_plan_execute_mode.py` and `test_ad1270e1_*`, which name config fields or the tool id only.

## 5. Check: what each new test proves

| Test | Proves |
|---|---|
| T1 | F1 across the seam: S2a holds a peer whose records directory name carries a surrogate escape, `render_context()` shows it as `?`, and the real OpenAI-compatible client sends that text as built |
| T2 (10 cases) | F2: an id with NUL, a line break, an escape, a line separator or a surrogate is `INVALID_ID` for `list` and for `settle`, before the registry is read |
| T3 (2 cases) | F2's boundary: a printable id with a space still reaches the working memory (`NOT_HELD`, one registry read) for both actions |
| T4 (4 cases) | F3: `settle` refuses a source with a line break, NUL, surrogate or zero-width character (the second of two) as `INVALID_SOURCES`, before the registry is read |
| T5 | F3's boundary: a printable non-ASCII source still settles and is stored as given |
| T6 (2 cases) | F4: a settlement row the event log does not write (raises, or returns no row id) is logged once at WARNING, with a traceback only when it raised, and the answer says the row was not written |
| T7 | F6: the refusal shows each source as a JSON string ("; " and " -> " inside one stay inside its quotes, a quote is escaped, a long one is cut with `...` after its last quote) |

7 functions, 21 collected cases. **Rewritten (Q-19):** the `s2b2` list-by-id test, 4 cases: `nul`, `newline`, `escape` prove F2 for `list` in a memory that holds an entry (no registry or store read); `unknown` keeps the old guard (one lookup, `NOT_HELD`, a caller input error). **Campaign of record:** record the C1 tree id and the sha256 of the six C1 files with the oracle and mutation results; a later Builder whose files match does not repeat section 6.

## 6. Mutation table (run on the C1 tree; each mutant alone, then reverted)

Each old text occurs once in its C1 file.

| Label | Path | Old text | New text | Killed by |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/open_conflicts.py` | `return line[:MAX_LINE_CHARS].encode("utf-8", "replace").decode("utf-8")` | `return line[:MAX_LINE_CHARS]` | T1 (the client raises `UnicodeEncodeError`) |
| M2 | `src/probos/tools/belief_conflicts_tool.py` | `len(text) <= MAX_CONFLICT_ID_CHARS and text.isprintable() else None` | `len(text) <= MAX_CONFLICT_ID_CHARS else None` | T2 (all 10: `NOT_HELD` or `NO_MEMORY`, one registry read); also Q-19 `nul`, `newline`, `escape` (by reading: `NOT_HELD`, counts `(2, 1, 0)`) |
| M3 | `src/probos/tools/belief_conflicts_tool.py` | `if "conflict_id" in raw and _conflict_id_given(requested) is None:` | `if "conflict_id" in raw and type(requested) is not str:` | T2 (5 list cases); also s2b2 `list-id-blank`, `list-id-65`; also Q-19 `nul`, `newline`, `escape` (by reading: `NOT_HELD`, counts `(2, 1, 0)`) |
| M4 | `src/probos/tools/belief_conflicts_tool.py` | `        if _conflict_id_given(requested) is None:` | `        if type(requested) is not str:` | T2 (5 settle cases); also s2b1 `id-blank`, `id-65` |
| M5 | `src/probos/tools/belief_conflicts_tool.py` | `sources = _printable(_sources(raw.get("sources", [])))` | `sources = _sources(raw.get("sources", []))` | T4 (all 4) |
| M6 | `src/probos/tools/belief_conflicts_tool.py` | `f"{_cut(verdict.source_id, _SHOWN_SOURCE_CHARS)} -> {verdict.reason.value}"` | `f"{verdict.source_id[:_SHOWN_SOURCE_CHARS]} -> {verdict.reason.value}"` | T7; Q-16's and Q-17's assertions |
| M7 | `src/probos/cognitive/retraction_rule.py` | `if row is None:  # BF-1100` | `if row is None and error is not None:  # BF-1100` | T6 `no-row-id` (no warning, and `record` returns True so the answer lacks `LOG_NOT_WRITTEN`) |
| M8 | `src/probos/cognitive/retraction_rule.py` | `conflict_id[:64], exc_info=error)` | `conflict_id[:64], exc_info=True)` | T6 `no-row-id` (`exc_info=True` outside an `except` stores `(None, None, None)`, which is not None) |

8 mutants, 8 expected killed, no accepted survivor. Q-19 calls `list` only, so it does not kill M4 (settle); its kills of M2 and M3 are by reading and were not executed in the harness call running on the earlier candidate. The docstring blocks (Q-1, Q-3, Q-7, Q-10 to Q-14) carry no behaviour and have no mutant.

## 7. Focused commands, gate

Single-process windows, from the worktree root:

- **F1 (C1):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1100_belief_conflict_follow_ups.py tests/test_ad1427_s1_held_conflicts.py tests/test_ad1427_s2a_divergence_conflicts.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1427_s2b2_hold_and_list_actions.py tests/test_ad1427_s2b3_episode_citations.py tests/test_ad1427_s3_alert_hold.py tests/test_ad1427_s4_support_reader.py tests/test_ad1428_s1_deliberation_shadow.py tests/test_ad1428_s3_independent_convergence.py tests/test_ad1428_s3b_retraction_measure.py -q -n 0` (11 files: the new file and the 10 readers of census item 6).
- **F2 (C1), architecture:** `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` (no config field, store or registry change).
- **F3 (C2):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Gate (main session):** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1100 --receipt logs/gates/bf-1100.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate.

## 8. Review brief (one round over C1 and C2)

"#2200 slice S1: five repairs and four written limits in the belief-conflict tools. Repairs: S1's held-conflict line replaces a character that does not encode as UTF-8 with `?` (F1); `list` and `settle` refuse a `conflict_id` that is not printable through one helper (F2); `settle` refuses a source that is not printable, as `hold` does (F3); `RetractionRule.record` logs one WARNING when the event log returns no row id (F4); the settle refusal shows each source as a JSON string (F6). Limits written into docstrings: no paging of one entry's ids (F5, the tool's `list` bullet), the store-failure warnings keep tracebacks (N1, `retraction_rule.py` "Failure lines"), episode ids of the citable form (N4, "Citable episodes"), figures compared as written (N5, "The support reader"). Verify: the render change is the identity on an encodable line; the id helper keeps the type, blank and length answers of the existing refusal tables; the settle row's content and bytes are unchanged and a raised write still logs with a traceback; only three places in existing tests are rewritten (the refusal-line assertions at s2b1 `:218` and s2b2 `:678`, and the s2b2 list-by-id test at `:463-471`, whose `unknown` case keeps its old expectation); each docstring sentence is true of the code it describes; tracker and commit text hold none of gen_ad_ledger.py's status words."

**Consumers that must accept it:** the model request body (`render_context`, `agent_working_memory.py:790-792`); the agent reading `list` and `settle` answers; the settlement row readers (`deliberation_shadow_store.py`, `retraction_measure.py` on main), whose rows do not change.

## 9. Implementation

### Q-1: `src/probos/cognitive/open_conflicts.py` (base `:25-27`, the "Rendering" condition; commit C1)

SEARCH:
```python
- **Rendering.** ``render`` shows at most ``MAX_RENDERED`` held entries, oldest ``opened_at``
  first, each line cut to ``MAX_LINE_CHARS`` characters, then one "+N more held" line.
"""
```
REPLACE:
```python
- **Rendering.** ``render`` shows at most ``MAX_RENDERED`` held entries, oldest ``opened_at``
  first, each line cut to ``MAX_LINE_CHARS`` characters, then one "+N more held" line. A character
  that does not encode as UTF-8 (a surrogate code point, which S2a can store from a records name
  written outside ProbOS) is shown as ``?``, so the text always encodes for a request body (BF-1100).
"""
```

### Q-2: `src/probos/cognitive/open_conflicts.py` (base `:272-274`, `_render_line`'s end; commit C1)

SEARCH:
```python
        f" settles by: {_cut(entry.settles_by or 'not named', _RENDER_SETTLES_BY)} (held {format_age(age_seconds)})"
    )
    return line[:MAX_LINE_CHARS]
```
REPLACE:
```python
        f" settles by: {_cut(entry.settles_by or 'not named', _RENDER_SETTLES_BY)} (held {format_age(age_seconds)})"
    )
    # BF-1100 (#2200): a character that does not encode (a surrogate) reads "?"; the identity on any other line.
    return line[:MAX_LINE_CHARS].encode("utf-8", "replace").decode("utf-8")
```

### Q-3: `src/probos/tools/belief_conflicts_tool.py` (base `:14-20`, the `list` and `settle` bullets; commit C1)

SEARCH:
```python
- ``list`` (S2b2) answers ``list_text`` of the held entries, oldest first, or of the one held entry ``conflict_id``
  names (checked for type, blankness and length, as ``settle`` checks it; an id that names no held entry is
  ``NOT_HELD``). Each text and source id is shown as a JSON string, so no value reads as the answer's structure, and
  a source id is shown whole or counted as not shown, never cut. It writes no row.
- ``settle`` (S2b1) settles a held entry in favour of the agent's own claim or the other claim, citing sources.
  Whether adopting the other claim needs a counted source, how each source is judged and what is logged are the
  retraction rule's: the module docstring of ``cognitive/retraction_rule.py`` states the conditions.
```
REPLACE:
```python
- ``list`` (S2b2) answers ``list_text`` of the held entries, oldest first, or of the one held entry ``conflict_id``
  names (checked for type, blankness, length and printability, as ``settle`` checks it; an id that names no held
  entry is ``NOT_HELD``). Each text and source id is shown as a JSON string, so no value reads as the answer's
  structure, and a source id is shown whole or counted as not shown, never cut. It writes no row. There is no paging:
  ids of one entry that do not fit in ``MAX_LIST_CHARS`` are counted, not listed (at S1's bounds, 16 ids of 256
  characters on each side, not all 32 fit); an agent can still cite an id it gave (#2200, F5).
- ``settle`` (S2b1) settles a held entry in favour of the agent's own claim or the other claim, citing sources.
  Whether adopting the other claim needs a counted source, how each source is judged and what is logged are the
  retraction rule's: the module docstring of ``cognitive/retraction_rule.py`` states the conditions. Each cited
  source must be printable, as a hold's sources must (BF-1100); a refusal shows each source as a JSON string.
```

### Q-4: `src/probos/tools/belief_conflicts_tool.py` (base `:97-100`, `INVALID_SOURCES`; commit C1)

SEARCH:
```python
INVALID_SOURCES = (
    f"{TOOL_ID}_invalid: sources must be a list of at most {MAX_SOURCE_IDS} strings of at most "
    f"{MAX_SOURCE_ID_CHARS} characters each."
)
```
REPLACE:
```python
INVALID_SOURCES = (
    f"{TOOL_ID}_invalid: sources must be a list of at most {MAX_SOURCE_IDS} printable strings of at most "
    f"{MAX_SOURCE_ID_CHARS} characters each."
)
```

### Q-5: `src/probos/tools/belief_conflicts_tool.py` (base `:176-180`, after `_said`; commit C1)

SEARCH:
```python
    text = " ".join(value.split())
    return text if text and len(text) <= limit and _encodes(text) else None


def _caller(context: object) -> str | None:
```
REPLACE:
```python
    text = " ".join(value.split())
    return text if text and len(text) <= limit and _encodes(text) else None


def _conflict_id_given(value: object) -> str | None:
    """A ``conflict_id`` parameter stripped, as ``HeldConflicts.get`` reads it; None for a non-str, a blank id, one
    longer than ``MAX_CONFLICT_ID_CHARS`` or one holding a character that is not printable (a line break, NUL, escape
    or surrogate), so ``list`` and ``settle`` refuse it before any working memory is read (BF-1100, #2200)."""
    if type(value) is not str:
        return None
    text = value.strip()
    return text if text and len(text) <= MAX_CONFLICT_ID_CHARS and text.isprintable() else None


def _caller(context: object) -> str | None:
```

### Q-6: `src/probos/tools/belief_conflicts_tool.py` (base `:194-199`, `_shown`; commit C1)

SEARCH:
```python
def _shown(judgement: Judgement) -> str:
    if not judgement.verdicts:
        return "Sources: none given."
    return "Sources: " + "; ".join(
        f"{verdict.source_id[:_SHOWN_SOURCE_CHARS]} -> {verdict.reason.value}" for verdict in judgement.verdicts
    ) + "."
```
REPLACE:
```python
def _shown(judgement: Judgement) -> str:
    """The refusal's line of sources. Each source is a JSON string (``_cut``: past ``_SHOWN_SOURCE_CHARS`` characters
    its first ones quoted, then ``...`` after the last quote), so a "; " or " -> " inside a source stays inside its
    quotes (BF-1100, #2200)."""
    if not judgement.verdicts:
        return "Sources: none given."
    return "Sources: " + "; ".join(
        f"{_cut(verdict.source_id, _SHOWN_SOURCE_CHARS)} -> {verdict.reason.value}" for verdict in judgement.verdicts
    ) + "."
```

### Q-7: `src/probos/tools/belief_conflicts_tool.py` (base `:205-207`, `_quoted`'s docstring; commit C1)

SEARCH:
```python
    whitespace-normalized and encoding as UTF-8, sources printable), ``json.loads`` returns ``text``. Text written
    straight into S1 outside that domain (a surrogate code point, from S2a or a direct store call) is the renderer
    follow-up's on #2075."""
```
REPLACE:
```python
    whitespace-normalized and encoding as UTF-8, sources printable), ``json.loads`` returns ``text``. Text written
    straight into S1 outside that domain (a surrogate code point, from S2a or a direct store call) is escaped as any
    character that is not printable is; S1's ``render`` shows it as ``?`` (BF-1100)."""
```

### Q-8: `src/probos/tools/belief_conflicts_tool.py` (base `:420-425`, `_list`'s id check; commit C1)

SEARCH:
```python
        """S2b2: the held entries of the calling agent, or the held entry ``conflict_id`` names (``list_text``)."""
        requested = raw.get("conflict_id")
        if "conflict_id" in raw and (
            type(requested) is not str or not requested.strip() or len(requested.strip()) > MAX_CONFLICT_ID_CHARS
        ):
            return ToolResult(error=INVALID_ID, duration_ms=_elapsed(started))
```
REPLACE:
```python
        """S2b2: the held entries of the calling agent, or the held entry ``conflict_id`` names (``list_text``)."""
        requested = raw.get("conflict_id")
        if "conflict_id" in raw and _conflict_id_given(requested) is None:
            return ToolResult(error=INVALID_ID, duration_ms=_elapsed(started))
```

### Q-9: `src/probos/tools/belief_conflicts_tool.py` (base `:444-452`, `_settle`'s input checks; commit C1)

SEARCH:
```python
        """S2b1: one settle call (the module docstring's ``settle``), unchanged in S2b2 but for its place."""
        requested = raw.get("conflict_id")
        if type(requested) is not str or not requested.strip() or len(requested.strip()) > MAX_CONFLICT_ID_CHARS:
            return ToolResult(error=INVALID_ID, duration_ms=_elapsed(started))
        kept = raw.get("kept")
        if type(kept) is not str or kept not in ("own", "other"):
            return ToolResult(error=INVALID_KEPT, duration_ms=_elapsed(started))
        sources = _sources(raw.get("sources", []))
```
REPLACE:
```python
        """S2b1: one settle call (the module docstring's ``settle``), unchanged in S2b2 but for its place."""
        requested = raw.get("conflict_id")
        if _conflict_id_given(requested) is None:
            return ToolResult(error=INVALID_ID, duration_ms=_elapsed(started))
        kept = raw.get("kept")
        if type(kept) is not str or kept not in ("own", "other"):
            return ToolResult(error=INVALID_KEPT, duration_ms=_elapsed(started))
        sources = _printable(_sources(raw.get("sources", [])))  # BF-1100: printable, as a hold's sources are
```

### Q-10: `src/probos/cognitive/retraction_rule.py` (base `:48-50`, "The row"; commit C1)

SEARCH:
```python
  that measure exceeds ``MAX_ROW_BYTES``, the text of the last source still shown is replaced by ``""``; every
  source keeps its kind and reason. It carries no claim value and no topic. A row that cannot be written is logged
  at WARNING and the outcome stands.
```
REPLACE:
```python
  that measure exceeds ``MAX_ROW_BYTES``, the text of the last source still shown is replaced by ``""``; every
  source keeps its kind and reason. It carries no claim value and no topic. A row the EventLog does not write (the
  call raises or returns no row id) is logged at WARNING once, and the outcome stands (BF-1100).
```

### Q-11: `src/probos/cognitive/retraction_rule.py` (base `:56-58`, "The support reader"; commit C1)

SEARCH:
```python
  at most one decimal point followed by more digits, read left to right and compared as written: ``3.5`` is not
  ``3.50``, and ``1,234`` reads as ``1`` and ``234``. A claim with no figure reads ``no_figure``; one each of whose
  figures is a figure of the source's text reads ``contains``; any other reads ``lacks``. The text is, for an
```
REPLACE:
```python
  at most one decimal point followed by more digits, read left to right and compared as written: ``3.5`` is not
  ``3.50``, ``1,234`` reads as ``1`` and ``234``, and a number written in words is no figure, so a source that gives
  the claim's figure another way reads ``lacks`` (#2200, N5: no normalisation here; S4b's model reader is the later
  remedy). A claim with no figure reads ``no_figure``; one each of whose
  figures is a figure of the source's text reads ``contains``; any other reads ``lacks``. The text is, for an
```

### Q-12: `src/probos/cognitive/retraction_rule.py` (base `:79-81`, "Citable episodes"; commit C1)

SEARCH:
```python
  ``episode_citation``'s value: ``episode:<id>`` when "An episode" above reads it ``counted`` for that agent's ids at
  recall time under ``captain_counts_as_source``, and its id is 1 to 64 ASCII letters, digits, ``_`` or ``-``; no
  key otherwise. ``CognitiveAgent._format_memory_section`` shows a value ``is_episode_citation`` accepts in that
```
REPLACE:
```python
  ``episode_citation``'s value: ``episode:<id>`` when "An episode" above reads it ``counted`` for that agent's ids at
  recall time under ``captain_counts_as_source``, and its id is 1 to 64 ASCII letters, digits, ``_`` or ``-``; no
  key otherwise. The ids the episode writers give (``Episode``'s default uuid4 hex, dreaming's ``reflection-`` and
  16 hex digits, the memory probes' ``_qtest_<name>_<n>``) have that form; an id of another form comes only from a
  store written another way (#2200, N4). ``CognitiveAgent._format_memory_section`` shows a value
  ``is_episode_citation`` accepts in that
```

### Q-13: `src/probos/cognitive/retraction_rule.py` (base `:86-90`, "Readers of the rows" and the docstring's end; commit C1)

SEARCH:
```python
- **Readers of the rows.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
  recalled episode verified when the agent's newest EventLog row other than an ``intended_actions`` row lies within
  120 s of it, whatever that row records: a settlement or hold row and the executor's ``tool_started`` and
  ``tool_invoked`` rows of any tool call alike. This module does not change that reader.
"""
```
REPLACE:
```python
- **Readers of the rows.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
  recalled episode verified when the agent's newest EventLog row other than an ``intended_actions`` row lies within
  120 s of it, whatever that row records: a settlement or hold row and the executor's ``tool_started`` and
  ``tool_invoked`` rows of any tool call alike. This module does not change that reader.
- **Failure lines** (#2200, N1, accepted). The WARNING lines for a lookup, an episode judgement, a citation judgement
  or a records reader that raised, and for a settlement or hold row whose write raised, carry the exception's text
  and traceback, as do ``belief_conflicts``'s lines for a hold the store refused and for sources that were not
  judged, and S2a's line for a divergence that was not held: they serve diagnosing a store failure, and that text is
  whatever the store's exception says. The support reader's two lines log the class alone, because the text they
  handle is a source's content.
"""
```

### Q-14: `src/probos/cognitive/retraction_rule.py` (base `:506-510`, `record`'s docstring; commit C1)

SEARCH:
```python
    async def record(
        self, *, agent_id: str, conflict_id: str, kept: str, outcome: str, judgement: Judgement, claim: str | None = None,
    ) -> bool:
        """Write the settlement row (the module docstring's "The row" and "The support reader"). True when the EventLog
        returned a row id. ``claim`` is the adopted claim's value; without it the support reader reads nothing."""
```
REPLACE:
```python
    async def record(
        self, *, agent_id: str, conflict_id: str, kept: str, outcome: str, judgement: Judgement, claim: str | None = None,
    ) -> bool:
        """Write the settlement row (the module docstring's "The row" and "The support reader"). True when the EventLog
        returned a row id; False, logged at WARNING once, when the call raised or returned none; False, writing
        nothing, without an EventLog. ``claim`` is the adopted claim's value; without it the support reader reads
        nothing."""
```

### Q-15: `src/probos/cognitive/retraction_rule.py` (base `:538-548`, `record`'s write; commit C1)

SEARCH:
```python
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
REPLACE:
```python
        detail = f"{outcome} {kept} {judgement.label} {judgement.counted}/{len(judgement.verdicts)}"
        error: Exception | None = None
        try:
            shown = len(sources)
            while shown and _row_bytes(agent_id, detail, data) > MAX_ROW_BYTES:
                shown -= 1
                sources[shown][0] = ""
            row = await self._event_log.log(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, agent_id, detail=detail, data=data)
        except Exception as exc:
            row, error = None, exc
        if row is None:  # BF-1100 (#2200): no row id is logged as a raised write is, without a traceback
            logger.warning("AD-1427: the settlement row for %s was not written", conflict_id[:64], exc_info=error)
            return False
        return True
```

### Q-16: `tests/test_ad1427_s2b1_settle_and_retraction_rule.py` (base `:217-219`; commit C1)

SEARCH:
```python
    assert unsourced.error.splitlines() == [NO_COUNTED_SOURCE, "Sources: none given."]
    assert notebook.error.splitlines() == [NO_COUNTED_SOURCE, f"Sources: record:{PEER} -> notebook."]
    assert is_caller_input_error(TOOL_ID, unsourced.error)
```
REPLACE:
```python
    assert unsourced.error.splitlines() == [NO_COUNTED_SOURCE, "Sources: none given."]
    # BF-1100 (#2200): the refusal shows each source as a JSON string
    assert notebook.error.splitlines() == [NO_COUNTED_SOURCE, f"Sources: \"record:{PEER}\" -> notebook."]
    assert is_caller_input_error(TOOL_ID, unsourced.error)
```

### Q-17: `tests/test_ad1427_s2b2_hold_and_list_actions.py` (base `:677-679`; commit C1)

SEARCH:
```python
    assert f'[{cid}] "coolant flow"' in listed.output and f'  other sources: ["record:{MANUAL}"]' in listed.output
    assert on_row.error.splitlines()[1] == f"Sources: event:{hold_row['id']} -> settlement_row."
    assert on_manual.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."
```
REPLACE:
```python
    assert f'[{cid}] "coolant flow"' in listed.output and f'  other sources: ["record:{MANUAL}"]' in listed.output
    # BF-1100 (#2200): the refusal shows each source as a JSON string
    assert on_row.error.splitlines()[1] == f"Sources: \"event:{hold_row['id']}\" -> settlement_row."
    assert on_manual.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."
```

### Q-18: `tests/test_bf1100_belief_conflict_follow_ups.py` (new file; commit C1)

```python
"""BF-1100 (#2200, slice S1): follow-ups of AD-1427's belief-conflict tools.

F1: a held line whose stored text holds a surrogate (S2a, from a records name written outside ProbOS) reaches the
model's request body shown as "?". F2: list and settle refuse a conflict_id that is not printable before the registry
is read. F3: settle refuses a source that is not printable. F4: a settlement row the event log does not write is
logged once at WARNING. F6: the settle refusal shows each source as a JSON string.
"""

from __future__ import annotations

import json
import logging
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from probos.cognitive.divergence_conflicts import DivergenceConflicts
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.cognitive.open_conflicts import ConflictState, HoldOutcome
from probos.cognitive.retraction_rule import RetractionRule
from probos.substrate.registry import AgentRegistry
from probos.tools.belief_conflicts_tool import (
    INVALID_ID,
    INVALID_SOURCES,
    LOG_NOT_WRITTEN,
    NO_COUNTED_SOURCE,
    NOT_HELD,
    REFUSAL_NOT_LOGGED,
    BeliefConflictsTool,
)
from probos.types import LLMRequest
from tests.test_ad1427_s2b1_settle_and_retraction_rule import (
    ANCHOR,
    BONES,
    BONES_UUID,
    CTX,
    _alone,
    _bare,
    _crew,
    _settle,
)
from tests.test_ad1427_s2b2_hold_and_list_actions import _tool

# A records directory name holding an undecodable byte, as iterdir() gives it on POSIX (a surrogate escape).
PEER_NAME = "Re" + chr(0xDC80) + "yes"


# --- T1, F1: the held line reaches the request body ------------------------------------------------------------------


async def test_a_divergence_peer_whose_name_does_not_encode_reaches_the_request_body_shown_as_a_question_mark() -> None:
    agents = AgentRegistry()
    bones = _crew(BONES, "Bones", BONES_UUID)
    await agents.register(bones)
    report = DivergenceConflicts(registry=agents).hold_from_divergence(
        {
            "divergence_detected": True, "divergence_topic": "warp-core",
            "divergence_matches": [{"path": f"notebooks/{PEER_NAME}/warp-core.md", "callsign": PEER_NAME}],
        },
        anchor_path=ANCHOR, anchor_holder="Bones",
    )
    text = bones.working_memory.render_context()
    bodies: list[bytes] = []

    def model(request: httpx.Request) -> httpx.Response:  # the model's side of the real HTTPX client
        bodies.append(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = OpenAICompatibleClient()
    async with httpx.AsyncClient(transport=httpx.MockTransport(model), base_url="http://llm.test/v1/") as http:
        answer = (await client._call_openai(LLMRequest(prompt=text), "m", http, timeout=1.0)).content
    (entry,) = bones.working_memory.held_conflicts.held()
    assert [outcome for _, outcome in report.outcomes] == [HoldOutcome.ADDED] and report.unmatched == 1  # premise
    assert entry.other.value == f"notebook entry of {PEER_NAME}"  # premise: the store keeps the value as given
    assert 'vs "notebook entry of Re?yes"' in text and chr(0xDC80) not in text
    assert answer == "ok" and json.loads(bodies[0])["messages"][-1]["content"] == text


# --- T2 and T3, F2: the conflict_id of list and settle ---------------------------------------------------------------

_UNPRINTABLE_IDS = [
    pytest.param("0123" + chr(0) + "abcd", id="nul"),
    pytest.param("0123" + chr(10) + "abcd", id="newline"),
    pytest.param(chr(0x1B) + "[31m0123", id="escape"),
    pytest.param("0123" + chr(0x2028) + "abcd", id="line-separator"),
    pytest.param("0123" + chr(0xD800) + "abcd", id="surrogate"),
]


def _call(action: str, requested: Any) -> dict[str, Any]:
    return {"action": "list", "conflict_id": requested} if action == "list" else _settle(requested, kept="own")


@pytest.mark.parametrize("action", ["list", "settle"])
@pytest.mark.parametrize("requested", _UNPRINTABLE_IDS)
async def test_a_conflict_id_that_is_not_printable_is_refused_by_list_and_settle_before_the_registry_is_read(
    action: str, requested: str,
) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("shadow")).invoke(_call(action, requested), CTX)
    assert result.error == INVALID_ID and agents.get.call_count == 0


@pytest.mark.parametrize("action", ["list", "settle"])
async def test_a_printable_conflict_id_with_a_space_still_reaches_the_working_memory(action: str) -> None:
    tool, _memory, agents = _tool(_bare("shadow"))
    result = await tool.invoke(_call(action, "abc def"), CTX)
    assert result.error == NOT_HELD and agents.get.call_count == 1


# --- T4 and T5, F3: settle's sources ---------------------------------------------------------------------------------

_UNPRINTABLE_SOURCES = [
    pytest.param(["record:a" + chr(10) + "b.md"], id="newline"),
    pytest.param(["record:a" + chr(0) + "b.md"], id="nul"),
    pytest.param(["record:" + chr(0xD800) + ".md"], id="surrogate"),
    pytest.param(["event:1", "record:a" + chr(0x200B) + "b.md"], id="zero-width-second"),
]


@pytest.mark.parametrize("sources", _UNPRINTABLE_SOURCES)
async def test_settle_refuses_a_source_that_is_not_printable_before_the_registry_is_read(sources: list[str]) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("shadow")).invoke(
        _settle("abc", kept="own", sources=sources), CTX,
    )
    assert result.error == INVALID_SOURCES and agents.get.call_count == 0


async def test_settle_stores_a_printable_non_ascii_source_as_given() -> None:
    tool, memory, cid = _alone(_bare("shadow"))
    source = "record:caf" + chr(0xE9) + ".md"
    result = await tool.invoke(_settle(cid, kept="own", sources=[source]), CTX)
    entry = memory.held_conflicts.get(cid)
    assert result.output.startswith(f"Settled [{cid}] in favour of your claim")
    assert (entry.state, entry.settled_source_ids) == (ConflictState.SETTLED, (source,))


# --- T6, F4: a settlement row the event log does not write ------------------------------------------------------------


@pytest.mark.parametrize("failure", ["raises", "no-row-id"])
async def test_a_settlement_row_the_event_log_does_not_write_is_logged_once_at_warning(caplog: Any, failure: str) -> None:
    log = MagicMock()
    log.log = AsyncMock(side_effect=TimeoutError("busy")) if failure == "raises" else AsyncMock(return_value=None)
    rule = RetractionRule(
        mode="shadow", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
    )
    tool, memory, cid = _alone(rule)
    caplog.set_level(logging.WARNING, logger="probos.cognitive.retraction_rule")
    result = await tool.invoke(_settle(cid, kept="own"), CTX)
    warned = [r for r in caplog.records if r.name == "probos.cognitive.retraction_rule" and r.levelno == logging.WARNING]
    assert result.output.splitlines() == [
        f"Settled [{cid}] in favour of your claim; sources recorded with it: 0.", LOG_NOT_WRITTEN,
    ]
    assert memory.held_conflicts.get(cid).state is ConflictState.SETTLED and log.log.await_count == 1
    assert len(warned) == 1 and warned[0].getMessage() == f"AD-1427: the settlement row for {cid} was not written"
    assert (warned[0].exc_info is not None) is (failure == "raises")  # a traceback only when the write raised


# --- T7, F6: the refusal's sources -----------------------------------------------------------------------------------


async def test_the_settle_refusal_shows_each_source_as_a_json_string_cut_after_its_last_quote() -> None:
    tool, memory, cid = _alone(_bare("enforce"))
    long_source = "record:" + "x" * 93  # 100 characters: past the 64 a refusal shows
    result = await tool.invoke(_settle(cid, sources=["a; b -> counted", 'event:"7"', long_source]), CTX)
    assert result.error.splitlines() == [
        NO_COUNTED_SOURCE,
        'Sources: "a; b -> counted" -> unclassified; "event:\\"7\\"" -> lookup_unavailable; '
        '"record:' + "x" * 54 + '"... -> lookup_unavailable.',
        REFUSAL_NOT_LOGGED,  # this rule has no event log
    ]
    assert memory.held_conflicts.get(cid).state is ConflictState.HELD
```

Expected values, by reading. T1: S2a holds Bones's side (`ADDED`) and counts the peer unmatched (no agent has that callsign, `divergence_conflicts.py:164-167`); the other claim's value is 24 characters, under `_RENDER_VALUE` (32), so it shows whole; `ship_records` is 12 characters, at `_RENDER_LABEL`. T2: each id is a str, non-blank after `strip()`, at most 64 characters, and not printable. T3: `_tool`'s memory is empty, so `get("abc def")` is None (`NOT_HELD`) for both actions; `list` accepts write permission (`_READ_GRANTS`, `:69`). T6: `_alone`'s hold calls the store directly (no hold row); settle `kept="own"` is not judged, applies in shadow, and `record` is awaited once. T7: in `_bare("enforce")` no store is wired, so the three sources read `unclassified` (no tag), `lookup_unavailable` (`_event_reason`, `retraction_rule.py:491-492`, before the digit check) and `lookup_unavailable` (`_record_reason`, `:450-451`); none counts, so enforce refuses and `record` returns False without an EventLog (`:511-512`); `_cut(long_source, 64)` quotes the first 61 characters (`record:` and 54 `x`) and appends `...`.

### Q-19: `tests/test_ad1427_s2b2_hold_and_list_actions.py` (base `:463-471`, the list-by-id test; commit C1)

The old test pinned F2's limit (an id with NUL, a line break or an escape cost one registry read and answered `NOT_HELD`). Its three unprintable cases now expect `INVALID_ID` with no registry read; the `unknown` case keeps its old expectation (looked up once, `NOT_HELD`, a caller input error). The test is renamed so its name stays true. The escapes below are the file's own ASCII spelling; keep them as written.

SEARCH:
```python
@pytest.mark.parametrize("requested", ["x\x00y", "a\nb", "\x1b[31m", "0" * 12], ids=["nul", "newline", "escape", "unknown"])
async def test_a_conflict_id_that_names_no_held_entry_is_looked_up_once_and_answers_not_held(requested: str) -> None:
    tool, memory, agents = _tool(_bare("off"))
    await tool.invoke(_hold(), CTX)
    store = memory.held_conflicts
    with patch.object(store, "get", wraps=store.get) as get, patch.object(store, "held", wraps=store.held) as held:
        result = await tool.invoke({"action": "list", "conflict_id": requested}, READ_CTX)
    assert result.error == NOT_HELD and is_caller_input_error(TOOL_ID, NOT_HELD)
    assert (agents.get.call_count, get.call_count, held.call_count) == (2, 1, 0)  # one hold, then one list by id
```
REPLACE:
```python
@pytest.mark.parametrize(
    ("requested", "error", "reads"),
    [
        ("x\x00y", INVALID_ID, (1, 0, 0)),  # BF-1100 (#2200): an unprintable id is refused before the registry is read
        ("a\nb", INVALID_ID, (1, 0, 0)),
        ("\x1b[31m", INVALID_ID, (1, 0, 0)),
        ("0" * 12, NOT_HELD, (2, 1, 0)),  # an unknown printable id is looked up once
    ],
    ids=["nul", "newline", "escape", "unknown"],
)
async def test_list_by_an_unknown_conflict_id_reads_the_store_once_and_by_an_unprintable_one_not_at_all(
    requested: str, error: str, reads: tuple[int, int, int],
) -> None:
    tool, memory, agents = _tool(_bare("off"))
    await tool.invoke(_hold(), CTX)
    store = memory.held_conflicts
    with patch.object(store, "get", wraps=store.get) as get, patch.object(store, "held", wraps=store.held) as held:
        result = await tool.invoke({"action": "list", "conflict_id": requested}, READ_CTX)
    assert result.error == error and is_caller_input_error(TOOL_ID, error)
    assert (agents.get.call_count, get.call_count, held.call_count) == reads  # the hold's registry read, then the list's
```

Expected values, by reading. `_tool` returns a `MagicMock` registry; the hold reads it once (`agents.get` 1). For the three unprintable ids `_list` returns `INVALID_ID` at Q-8's check, before `_caller` and `self._agents.get` (base `belief_conflicts_tool.py:421-431`), so the counts stay `(1, 0, 0)`; `INVALID_ID` is a caller input error (the refusal table asserts it for `list-id-blank`, `s2b2:344`, `:382`). For `"0" * 12` the id passes the helper, the registry is read a second time and `HeldConflicts.get` once (`:437`), which finds nothing: `NOT_HELD`, `(2, 1, 0)`, as before.

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1100 (YYYY-MM-DD), #2200 -- belief-conflict tools: held lines always encode for a request body, unprintable ids and settle sources are refused, a settle refusal quotes each source, and a settlement row with no row id is logged.**
- **Cause.** Items F1 to F4 and F6 of #2200, carried from #2075's review rounds: a surrogate that S2a stores from a records name written outside ProbOS made `render_context()` text no request body can encode; `conflict_id` and settle's sources had no printability check; the refusal joined raw sources with "; "; `RetractionRule.record` returned False with no warning when the event log gave no row id.
- **Change.** S1's held line replaces a character that does not encode with `?`; `list` and `settle` share `_conflict_id_given`; settle's sources pass `_printable`; the refusal shows each source as a JSON string; `record` logs one WARNING for a raise or a missing row id. Seven new test functions (21 cases) in `tests/test_bf1100_belief_conflict_follow_ups.py`; two assertions in the S2b1 and S2b2 tests read the quoted refusal line, and the S2b2 list-by-id test expects its unprintable ids refused. Written into docstrings instead of built: F5 (no paging of one entry's ids), N1 (store-failure warnings keep their tracebacks), N4 (episode ids have the citable form), N5 (figures compared as written). Contract `prompts/bf-1100-belief-conflict-follow-ups.md`.

```

## 10. PR body paragraph

> **BF-1100 (#2200, slice S1): belief-conflict follow-ups.** Five repairs in AD-1427's tools: S1's held line replaces a character that does not encode as UTF-8 with `?`, so a surrogate S2a stores from a records name written outside ProbOS no longer breaks the model request (F1, P3, injected-only); `list` and `settle` refuse a `conflict_id` that is not printable before the registry is read (F2); `settle` refuses a source that is not printable, as `hold` does (F3); `RetractionRule.record` logs one WARNING when the event log returns no row id (F4); the settle refusal shows each source as a JSON string (F6). Four limits written into the module docstrings: no paging of one entry's ids (F5), store-failure warnings keep their tracebacks (N1), episode ids have the citable form (N4), figures are compared as written (N5). Seven new test functions (21 cases); two assertions rewritten for the quoted refusal line, and the existing list-by-id test now expects its three unprintable ids refused before the registry is read. No config field, schema, row content or public signature changes. Refs #2200.

## 11. What this does not change

- `cognitive/divergence_conflicts.py`, `cognitive/agent_working_memory.py`, `knowledge/records_store.py`, `HeldConflicts.hold` and `from_records` (no check is added to the store; the request boundary is the render).
- The settlement and hold rows (content, bytes, category, event); `record_hold`; every `exc_info` warning other than `record`'s (N1 accepted).
- `list_text`, the hold action's checks, the tool's schema and description, the retraction rule's judgement.
- A restored entry id that is not printable: `from_records` still accepts it (candidate `open_conflicts.py:235`) and `list_text` still interpolates it without `_quoted` (candidate `belief_conflicts_tool.py:245`), so a surrogate in it makes the next request raise `UnicodeEncodeError`, on the base as on the candidate (review round 1, item 3). Pre-existing and injected-only (a hand-edited stasis file); recorded on #2200 for a later slice.
- F7, F8, N3 (by design; the orchestrator ticks them with pointers), N2 (moved), F9 and G11 (moved), S2's items.
- **Shared files:** `PROGRESS.md` and the ledger pair: top insertion; regenerate the pair after any merge, never hand-merge.

## 12. Tracking

`PROGRESS.md` (Q-K1); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No DECISIONS entry (section 2, last line). No roadmap row. No new AD.

## 13. Acceptance criteria

- [ ] A held conflict whose stored text holds a surrogate reaches the request body with `?` in its place (T1).
- [ ] `list` and `settle` refuse an unprintable `conflict_id` before the registry is read, and a printable one still reaches the memory (T2, T3).
- [ ] The rewritten s2b2 list-by-id test passes all 4 cases: `nul`, `newline`, `escape` as `INVALID_ID` with counts `(1, 0, 0)`, `unknown` as `NOT_HELD` with `(2, 1, 0)` (Q-19).
- [ ] `settle` refuses an unprintable source before the registry is read, and a printable non-ASCII one is stored as given (T4, T5).
- [ ] A settlement row the event log does not write is logged once at WARNING, a traceback only for a raise (T6).
- [ ] The settle refusal shows each source as a JSON string (T7, Q-16, Q-17).
- [ ] M1 to M8 killed as section 6 states; results recorded with the C1 tree id and the six files' sha256.
- [ ] F1, F2 and F3 green; `gen_ad_ledger.py --check` current; the gate green.
- [ ] Only the six C1 paths and the three C2 paths staged.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** One shared helper for both id checks (DRY); the existing `_printable` and `_cut` reused; no private attribute across a module boundary (the test calls `OpenAICompatibleClient._call_openai` as the S2b2 chain test does, `s2b2:767`); log-and-degrade tier kept for the row write; tests are order-independent (each builds its own registry, memory and mocks); boundary cases: each unprintable class, a printable id with a space, a printable non-ASCII source, a raise and a missing row id.

**Counts for the build script:** 20 `Q-` headings (Q-1 to Q-19, Q-K1): 19 SEARCH/REPLACE blocks (Q-1 to Q-17, Q-19, Q-K1) and 1 new file (Q-18). Staged paths: C1 6 (Q-19 edits the same file as Q-17), C2 3. Tests: 7 new functions, 21 collected cases (T1 1, T2 10, T3 2, T4 4, T5 1, T6 2, T7 1); 2 existing assertions rewritten (Q-16, Q-17); 1 existing test rewritten and renamed (Q-19), its 4 collected cases unchanged in number. Mutants: 8, 8 expected killed.

## 14. Verified Against Codebase (2026-12-21; read in the draft worktree, files equal to main `feba719de` per the header's diffs)

```
src/probos/cognitive/open_conflicts.py:25-27        "Rendering" condition and the docstring's end (Q-1)
src/probos/cognitive/open_conflicts.py:86-93        _text: str check, whitespace collapse, no encoding check
src/probos/cognitive/open_conflicts.py:262-274      _cut; _render_line returns line[:MAX_LINE_CHARS] raw (Q-2 anchor :272-274)
src/probos/cognitive/open_conflicts.py:302-349      hold: no encoding check
src/probos/cognitive/open_conflicts.py:373-388      render calls _render_line for held[:MAX_RENDERED]
src/probos/cognitive/open_conflicts.py:394-433      from_records (the AD-573 restore)
src/probos/cognitive/agent_working_memory.py:790-792  render_context shows held conflicts while show_held_conflicts
src/probos/cognitive/divergence_conflicts.py:55,96-97  _VALUE "notebook entry of {}"; _claim(callsign, path)
src/probos/cognitive/divergence_conflicts.py:150-177   pairs; unmatched side counted; hold per side
src/probos/cognitive/divergence_conflicts.py:190       exc_info=True (S2a's failure line)
src/probos/knowledge/records_store.py:1358-1361,1404-1410,1518  callsign = agent_dir.name; path f"notebooks/{callsign}/{file}"; divergence_topic = anchor_topic_slug
src/probos/proactive.py:238-239                     _NOTEBOOK_PATTERN topic slug ([\w-]+)
src/probos/proactive.py:3543-3547                   check_cross_agent_convergence(anchor_topic_slug=topic_slug)
src/probos/tools/belief_conflicts_tool.py:14-20     list and settle bullets (Q-3)
src/probos/tools/belief_conflicts_tool.py:66        _SHOWN_SOURCE_CHARS = 64
src/probos/tools/belief_conflicts_tool.py:97-100    INVALID_SOURCES (Q-4)
src/probos/tools/belief_conflicts_tool.py:155-177   _printable, _encodes, _said (Q-5 anchor :176-180)
src/probos/tools/belief_conflicts_tool.py:194-199   _shown (Q-6)
src/probos/tools/belief_conflicts_tool.py:202-216   _quoted (escapes non-printable), _cut (Q-7 anchor :205-207)
src/probos/tools/belief_conflicts_tool.py:382-383   hold's sources pass _printable
src/probos/tools/belief_conflicts_tool.py:403,475   exc_info=True (N1)
src/probos/tools/belief_conflicts_tool.py:420-425   _list id check (Q-8)
src/probos/tools/belief_conflicts_tool.py:444-452   _settle id, kept, sources checks (Q-9)
src/probos/tools/belief_conflicts_tool.py:480-491   enforce refusal: record then NO_COUNTED_SOURCE, _shown, REFUSAL_NOT_LOGGED
src/probos/cognitive/retraction_rule.py:48-50       "The row" failure sentence (Q-10)
src/probos/cognitive/retraction_rule.py:55-58       figures compared as written; 3.5 vs 3.50; 1,234 (Q-11 anchor :56-58)
src/probos/cognitive/retraction_rule.py:79-81       citable id form (Q-12)
src/probos/cognitive/retraction_rule.py:86-90       "Readers of the rows" and the docstring's end (Q-13)
src/probos/cognitive/retraction_rule.py:139         _CITABLE_ID = [0-9A-Za-z_-]{1,64}
src/probos/cognitive/retraction_rule.py:252-255,534-537  slice 4's two class-only warnings
src/probos/cognitive/retraction_rule.py:349,405,428,440,458,472,481,498,546  exc_info=True (N1)
src/probos/cognitive/retraction_rule.py:450-451,491-492  record / event lookup unavailable without a store
src/probos/cognitive/retraction_rule.py:506-510     record signature and docstring (Q-14)
src/probos/cognitive/retraction_rule.py:511-512     record returns False without an EventLog
src/probos/cognitive/retraction_rule.py:538-548     record's write; return row is not None (Q-15)
src/probos/cognitive/retraction_rule.py:558-571     record_hold: one WARNING for a raise or None, exc_info=error
src/probos/types.py:696                             Episode.id default uuid.uuid4().hex
src/probos/cognitive/dreaming.py:3166-3167,3175     reflection-<16 hex> episode id
src/probos/cognitive/memory_probes.py:284,450,459,603,799,933,1086  _qtest_<name>_<n> episode ids
src/probos/cognitive/episodic.py:949,4719; src/probos/knowledge/store.py:189  Episode ids re-read from stores
tests/test_ad1427_s2b1_settle_and_retraction_rule.py:78-82,110-114,126-142  BONES, BONES_UUID, CTX, ANCHOR, _crew, _bare, _settle, _alone
tests/test_ad1427_s2b1_settle_and_retraction_rule.py:217-219  refusal line pins (Q-16 anchor)
tests/test_ad1427_s2b1_settle_and_retraction_rule.py:400-419  settle refusal table
tests/test_ad1427_s2b2_hold_and_list_actions.py:84-89  _tool (memory shows held conflicts; agents MagicMock)
tests/test_ad1427_s2b2_hold_and_list_actions.py:334-382  hold/list refusal table; agents.get.call_count == 0
tests/test_ad1427_s2b2_hold_and_list_actions.py:629-642  hold-row warning test; traceback pinned on a raise
tests/test_ad1427_s2b2_hold_and_list_actions.py:677-679  refusal line pin (Q-17 anchor)
tests/test_ad1427_s2b2_hold_and_list_actions.py:744-774  render_context and list to the request body; UnicodeEncodeError premise
tests/test_ad1427_s2b3_episode_citations.py:401-427  scan for the literal "episode_citation"
PROGRESS.md:1-3                                     # ProbOS Progress / blank / first entry
scripts/gen_ad_ledger.py:126-132                    status patterns (retired, superseded, deferred, shipped, allocated-open)
```

Re-read in this worktree on 2026-12-21 for Q-19 (the revision):

```
tests/test_ad1427_s2b2_hold_and_list_actions.py:463-471  list-by-id test; ids nul, newline, escape, unknown; expects NOT_HELD, (2, 1, 0) (Q-19 SEARCH)
tests/test_ad1427_s2b2_hold_and_list_actions.py:50,59,69,75  INVALID_ID, NOT_HELD, is_caller_input_error, READ_CTX imported or defined
tests/test_ad1427_s2b2_hold_and_list_actions.py:344,378-382  list-id-blank -> INVALID_ID; is_caller_input_error(TOOL_ID, error) asserted
src/probos/tools/belief_conflicts_tool.py:419-441   _list: id check before _caller and self._agents.get; get(requested) -> NOT_HELD
src/probos/tools/belief_conflicts_tool.py:465,486   settle: held_conflicts.get, held_conflicts.settle
src/probos/tools/belief_conflicts_tool.py:139-159   _sources strips and drops blanks; _printable on the stripped tuple
src/probos/cognitive/retraction_rule.py:511         record returns before the write when event_log is None
tests/test_ad1427_s2b1_settle_and_retraction_rule.py:126-129  _bare: event_log=None
```

## 15. Absence Verified (2026-12-21)

```
A1  CLAIM: only two existing assertions pin the settle refusal's source line
    RUN:   Grep "Sources: " over tests/; Grep "-> (notebook|settlement_row|unclassified|not_found|lookup_|counted|
           message|malformed|secondhand|captain_not)" over tests/
    FOUND: s2b1:217,218,495; s2b2:678; test_ad1208_cost_bounded_turns.py:1973,1989 (unrelated); test_ad911:260 (comment)
    HOLDS: yes; :217 and :495 are "none given" (unchanged); :218 and :678 rewritten

A2  CLAIM: no test passes an unprintable source to the tool's settle
    RUN:   Grep "_settle\(.*(\\x|chr\(|\\n|\\u|\\U|_WORST)|\"settle\".*(\\x|chr\(|\\n|\\U)" in tests/test_ad1427*
    FOUND: nothing; _WORST (s2b1:510) reaches rule.record directly (:528-529)
    HOLDS: yes

A3  CLAIM: no test counts the warnings of record, and no S1 test renders a surrogate
    RUN:   Grep "return_value=None|return_value = None|settlement row for" in tests/test_ad1427*;
           Grep "surrogate|\\ud[89a-f]|\\udc|UnicodeEncodeError" in tests/test_ad1427*
    FOUND: s2b2:633 (the hold row); surrogate hits in s2b2 (hold refusals, the chain premise), s2b3 (citation form), s4 (support reader)
    HOLDS: yes; none in test_ad1427_s1_held_conflicts.py

A4  CLAIM: no episode writer in src gives an id outside [0-9A-Za-z_-]{1,64}
    RUN:   Grep "Episode\(\s*$|Episode\([^)]*\bid=" over src/probos (count: 40 in 28 files); Grep "^\s+id=|Episode\(id=|
           \bEpisode\([^)]*[,(]\s*id=" over src/probos; Grep ",\s*id=" over the 28 Episode-constructing files;
           Grep "_qtest_|episode_id=f|ep_id=f|id=f\"" over src/probos; Grep "(ep|episode|_ep)\w*\.id\s*=[^=]|replace\([^)]*\bid="
    FOUND: episode ids: types.py:696 (uuid4 hex), dreaming.py:3167 (reflection-<16 hex>), memory_probes.py _qtest_* ids,
           episodic.py:949,4719 and knowledge/store.py:189 (stored ids re-read); the other id= hits in those files construct
           alerts, tasks or Ward Room objects (counselor.py:2285,2644 and proactive.py:5345-5375 are BridgeAlert); no
           ", id=" hit; no reassignment of an episode id
    HOLDS: yes, for writers in src; an id of another form needs a store written another way (stated in Q-12)

A5  CLAIM: nothing in ProbOS writes a surrogate into a held entry in ordinary use
    RUN:   read every writer: the tool (refuses, belief_conflicts_tool.py:162-177, :375-385), S2a (topic from
           [\w-]+, proactive.py:239; callsign and path from directory and file names, records_store.py:1358-1404),
           from_records (a stasis file)
    HOLDS: yes; only a records name written outside ProbOS or a hand-edited stasis file can carry one (F1 is P3)
```

Added 2026-12-21 with Q-19 (section 4, item 7 has every search and count):

```
A6  CLAIM: no test other than s2b2:463-471 passes an unprintable conflict_id to list or settle
    RUN:   Grep "\bconflict_id\b" at feba719de over tests/ (111 lines in 9 files) and src/ (46 in 3); read each tool call;
           Grep "\b_settle\b|\b_call\(" in test_ad142*.py (s2b1 33, s2b3 3)
    FOUND: unprintable only at s2b2:463 (nul, newline, escape); the rest are store ids, "abc", "0" * 12 or the
           type/blank/length refusal values; the two test_ad1428 files pass "c1" to "c5" to record and
           record_hold directly, not to the tool
    HOLDS: yes; the A2 grep of the draft did not cover list or the conflict_id argument (the miss)

A7  CLAIM: no test passes settle a source that _printable refuses
    RUN:   read every settle sources hit; Grep "\\x|\\u|\\U|\\N\{|chr\(" in tests/test_ad142[78]*.py at feba719de
           (39 lines in 6 files)
    FOUND: unprintable sources only at s2b1:269 (rule.judge, :284) and s2b2:371-374 (hold); s2b2:488 builds
           unprintable source ids into a stored entry for the list text, not a settle source
    HOLDS: yes

A8  CLAIM: no test outside F1 exercises the changed behaviour, and no agent-facing text outside src shows it
    RUN:   Grep "belief_conflicts|open_conflicts|retraction_rule|held_conflicts" over tests/ at feba719de (13 files);
           Grep "RetractionRule\(|BeliefConflictsTool\(|register_belief_conflicts_tool\(" over tests/ at
           feba719de (48 lines in 6 files, all in F1);
           Grep the refusal patterns outside tests/ and this contract; Grep config/ for belief_conflicts|conflict_id (0)
    FOUND: in F1: the 7 test_ad1427 files and the 3 test_ad1428 files (s1 and s3b call record and record_hold);
           outside F1: test_ad1152 :380-383, test_ad1270e1 :1601-1602, test_ad1156_plan_execute_mode :84 (names only);
           refusal text only in belief_conflicts_tool.py and built ad-1427 contracts
    HOLDS: yes
```

## 16. Prior Art and Blind Spots

ProbOS-specific plumbing (input checks, a render boundary, a log line); no external search, and `docs/research/reference-projects.md` was not consulted. Blind spots, decided:
- **Other unencodable sinks.** The repair covers `render`; `list_text` already escapes such characters (`_quoted`) in every field but the entry id, which it interpolates raw: a restored unprintable id is the exception review round 1 found (section 11; review round 1, item 3). A held text reaches no other model-facing path found in this call (census item 1). Not widened.
- **A stored conflict id that is not printable** (a hand-edited stasis record; `from_records` accepts any str of at most 64 characters, `open_conflicts.py:233`) can no longer be named through the tool. The ids ProbOS gives are 12 hex digits (`:157`); accepted.
- **Windows names.** NTFS admits unpaired UTF-16 surrogates, which Python reads as surrogate code points; the same render repair covers them.
