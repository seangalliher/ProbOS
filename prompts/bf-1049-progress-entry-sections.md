# #2127 BF-1049: a design request reaches the PROGRESS.md entries it describes -- each bold entry line is a section, an entry log is scored on its text as well as its headline, and a request's stop words name no section

**Drafted by:** `Architect` (GitHub Copilot; the Claude Code Architect bridge's login is still expired, so this is the fallback pass), 2026-12-12 -- read-only consult, to be saved by the orchestrator as `prompts/bf-1049-progress-entry-sections.md`
**Revised by:** orchestrator (main lane), 2026-12-12 -- after review rounds 1, 2 and 3 (two findings, two findings and one): the format canary T14 no longer asserts which entry comes first when the file is read by the newest entry's own headline words: that claim kept needing a new premise (a headline of stop words alone, such as `**No more.**`, names nothing and reads the top of the file; a heading that ties the newest entry comes before it; a budget of 50 lines can exclude every entry behind a long heading section or a long preamble; a file whose newest entry line is its last line and has no final line break has the next section joined to that line), and the order is pinned on constructed test documents (T5, T9, T10, T15); T14 reads with `max_lines` equal to the file's own line count, which cannot cut because sections are disjoint line ranges, and asserts that the text read holds the newest entry's line, which holds for every document that passes the assertions above it (the entry holds every word of its own headline in its name, so it scores and is read; a headline of stop words alone names nothing, and then the whole file is read), and it imports nothing new (the P-T-1 block, the T14 row of section 5); the consumer inventory of sections 4, 11 and 14 is corrected: four archived prompts name the reader (not five); no test or script asserts on `codebase_index.py`'s text by name, while generic scanners that walk every module read it (the examples named in sections 4 and 11, not a complete list), and the Architect's context renders the source of up to twelve selected files within 2,000 lines (the fast tier selects at most eight, then hint files and imports are added up to twelve), not eight. After the Captain's direction of 2026-12-12 (the corrections that followed the audit of the fallback Architect's work by `claude-architect`), T14's premise is at least one entry (`len(bold) >= 1`), no longer more than 100: PROGRESS.md has been rotated into era files five times (`progress-era-1-genesis.md` to `progress-era-5-unification.md`), and the next rotation would fail the test on its premise, not on a defect (the P-T-1 block, the T14 row of section 5 and the last bullets of section 12). No production block (P-CI-1 to P-CI-7) changed.
**Design verdict (the consult's first line):** `Design: suspect`. The slice is still one slice, one PR and one canonical gate, inside the reader, with no Captain decision. What is suspect is one clause of the brief, "when the request names them". An entry's bold headline is short and a request says what the entry holds, so entries that are sections but are matched on their names (option a) do not fix the issue's first reproduction: on the real PROGRESS.md the AD-1312 slice 1a entry that the 23-word request describes holds 14 of the request's 16 meaningful words in its text and 2 in its headline, so with names alone it comes 8th of 13 sections (BF-982 first), and without word hygiene not at all (section 2). The chosen design scores every section of an entry-log document on its name and its text, and drops a request's stop words for every document; with it the entry comes first. The choice that was open is how an entry is matched (headline or text); it is inside the reader and inside the issue's own fix direction ("match the keywords against section content as well as names").
**Status:** Ready to build from main `b57877af7473c266439183e94d2b7a317b8ba0be` (PR #2131, BF-1051, merged). The change in review (#2129) shares only the four tracker files with this one (section 12).
**Number:** BF-1049, allocated on #2127 (section 11, A6: no ref, subject, prompt or roadmap row uses it; the live issue titles could not be re-enumerated here because `gh` was not run). The code comments cite `BF-1049, #2127`.
**Dependencies:** none for the code and tests; the tracker commit is built after #2129 merges.
**Estimated tests:** 15 new test functions in one new file; no existing test changes.
**Scope:** one PR, three commits: this prompt (the orchestrator saves it); the code and tests (one commit: sections 1 and 2); the trackers (section 14). One review, one canonical full gate. One production file changes (`src/probos/cognitive/codebase_index.py`): seven blocks, two module-level helpers and one stdlib import, no new method on `CodebaseIndex`, no config field, no route, no UI file.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for `src/probos/cognitive/codebase_index.py` (the one existing file with blocks) and for the four tracker files (`PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`). Blocks are LF; match after normalising. The new test file is LF. All new text is ASCII. **This contract file itself** was written with CRLF line endings by the editing tool; the blocks are LF in intent, so normalise `\r\n` to `\n` when extracting them (the in-memory oracle of section 12 read the file in text mode, which does that).

## 1. Problem

- **The reader** (`src/probos/cognitive/codebase_index.py:387-442`) reads `meta["sections"]`, which `_analyze_doc` (`:582-609`) fills from `##` and `###` lines only (`:598`). It scores each section's name against the request's words with a substring test (`score = sum(1 for kw in keywords if kw in name_lower)`, `:410`); with no match it returns the first `max_lines` lines (`:415-417`); otherwise it slices the matched sections, best first (`:419-442`).
- **PROGRESS.md at the base** is 1,898,358 bytes in 2,442 lines. It has six heading lines: `# ProbOS Progress` at `:1` (the title) and `##`/`###` at `:2379, :2381, :2413, :2422, :2428`, so five sections, all in the last 64 lines. It has 843 lines that start with `**` at column 0: 774 start `**AD-` or `**BF-`, 69 do not (`**#2089 slice 2 ...`, `**Gate reliability ...`, bold paragraphs of older entries). None is a section. The newest entries are at the top: line 3 is BF-1051 (2026-12-12), line 10 AD-1312 slice 1a, line 22 AD-1375 S1; the file is in the order the entries were recorded, newest first (800 of the 843 lead-ins carry a date; 18 of 799 adjacent dated pairs are out of date order, for example line 10, 2026-12-07, above line 22, 2026-12-10).
- **Measured at the base** (a throwaway stdlib script that loaded the base module text and called `_analyze_doc` and `read_doc_sections` on the real PROGRESS.md as the issue's reproduction does; nothing written, no test run; `max_lines=50`): the 23-word request returns `### What landed (this era)` first, 50 lines and 3,143 characters, with no entry in them; the same words about AD-1375 S1 return the same section; a request of the stop words `a by in` returns tail sections too (50 lines, 8,231 characters); the rare word `crewtruth` (it is on line 14, in AD-1312 slice 1a's bullets) and an absent word reach the entries only through the fallback, the first 50 lines (23,624 characters), which hold the title, BF-1051 (line 3), AD-1312 slice 1a (10), AD-1375 S1 (22), AD-1373 (28), BF-1048 (34), BF-1036 (41) and the first three lines of AD-1393 S1a (48-50).
- **The defect is two, and the issue names both.** No entry is a section, so no keyword filter can reach one by name. And a short word is a substring of every heading, so a natural-language request ranks the tail by noise. A third fact, which the issue's fix direction names as the second option and its reproduction needs: the words of a request come from what an entry says (its bullets), not from its headline. AD-1312 slice 1a's headline is `find a collaborator, and tell unknown from none; UI only.`; the request's words about the roster, the rank and the offline reading are in its bullets (lines 11-12).

**Premise check of #2127** (each statement re-read at the base; line numbers of the issue are older readings):

| Statement | Verdict |
|---|---|
| `read_doc_sections` is at `codebase_index.py:387-445` | corrected: `:387-442` (`find_callers` starts at `:444`) |
| it builds sections from `##` and `###` lines only (`:584-612`) | confirmed; that is `_analyze_doc`, `:582-609`, the heading test `:598` |
| it scores the heading name with a substring test (`:410`) | confirmed |
| no match: read the first `max_lines` lines (`:415-417`) | confirmed |
| 773 bold `**AD-` and `**BF-` lines against 6 headings | corrected for the base: 774 (BF-1051 is new) against 6 heading lines (the title and five sections); 843 lines start with `**` in all |
| the newest entries are reached only through the fallback | confirmed; the newest is now BF-1051 (line 3); AD-1312 slice 1a is line 10 and AD-1375 S1 line 22 (the issue read lines 3 and 15) |
| "a", "by", "in" score every heading and a tail section comes back | confirmed on the real file: the 23-word request returns `### What landed (this era)` first, 50 lines, no entry |
| `ArchitectAgent.perceive()` is the caller (`architect.py:524-532`; `routers/design.py:110`) | confirmed, and it reads the roadmap with the same words just before (`:511-519`, `max_lines=100`), so the short-word defect also governs the Roadmap Context (section 4) |
| `introspect.py:890` and `:958` call the same reader | confirmed, and refined: both pass keywords that `_STOP_WORDS` and `len(w) > 1` have already filtered (`:875-883`, `:945-949`), so the short-word defect does not reach them; "no entry is a section" does |
| a rare keyword (`crewtruth`) falls back to the first 50 lines and the newest entry is there | confirmed at the base; under this design the word, which is in the text of one entry, returns that entry alone (12 lines) |
| a request in words about AD-1375 S1 returns the same section and not that entry | confirmed at the base (3,143 characters of tail) |
| do not turn an entry into a heading: `scripts/gen_ad_ledger.py` parses PROGRESS entries as bold lines | confirmed: `parse_entry_lines` (`scripts/gen_ad_ledger.py:187-231`) probes each line after stripping leading markup for an `AD-`/`BF-` prefix; this change edits no tracker line's shape |
| fix direction: a boundary for PROGRESS-style documents, or match on content | confirmed, and neither alone is enough: a boundary matched on names leaves reproduction 1 unfixed; content on its own needs the boundary (section 2) |

## 2. Solution

Three parts, all in `codebase_index.py`. Every name below that is new is new at the base (A9): `_ENTRY_LOG_DOCS`, `_ENTRY_LINE_RE`, `_KEYWORD_PUNCTUATION`, `_MAX_SECTION_KEYWORDS`, `_section_keywords`, `_section_texts`, and the dict keys `entry` and `entry_log`; each is added by a block of section 6.

1. **Entries are sections, in a registered entry-log document only.** `_ENTRY_LOG_DOCS = frozenset({"PROGRESS.md"})`. In such a document a line that starts with `**` at column 0, then a character that is neither a space nor `*`, and has a closing `**` on the line, starts a section named by the lead-in between the markers. The document's metadata gains `entry_log` (true there) and each entry section gains `"entry": True`. `classes`, which `query()` ranks documents by, stays the headings only.
2. **An entry log is scored on its text too.** For such a document each section's score is, per request word, one point if the word is in the section's name and one if it is in the section's text (from its line to the line before the next section's). Every other document is scored on names alone, as before.
3. **A request's words are cleaned for every document.** `_section_keywords`: lower-cased, trimmed of surrounding punctuation, minus the stop words and single characters that `query()` and both `introspect` callers already drop, each word once, at most 32 of them.

The order, `max_lines` and the fallback (no section matched: the first `max_lines` lines, which for PROGRESS.md are the newest entries) are unchanged: best score first, equal scores in document order.

**Options, ranked** (measured on the real PROGRESS.md at the base, `max_lines=50`; the variants are the design with one part switched off in memory; "pos" is the 1-based place of the entry among the sections returned):

| Rank | Option | 23-word request -> AD-1312 slice 1a | AD-1375 S1 in words -> AD-1375 S1 | `crewtruth` | `ad-1375` | `bf-1048` | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | **(d) entries + name-and-text scoring (PROGRESS.md) + word hygiene (all)** | pos 1 of 8 (50 lines, 55,504 chars) | pos 1 of 12 (50 lines, 35,960) | that entry alone (12 lines, 7,820) | that entry alone (6 lines, 1,691) | that entry alone (7 lines, 2,868) | **Chosen** |
| 2 | (a)+(b) entries + text, no hygiene | pos 1 of 11 | pos 1 of 9 | alone | alone | alone | Loses: it passes this request by margin, not by design; every stop word is in nearly every entry's text, so it adds up to two points to each section, and the roadmap read keeps the short-word defect |
| 3 | (a)+(c) entries by name + hygiene | pos 8 of 13 (BF-982 first) | pos 1 of 10 | fallback (pos 2 of the 7 sections in the top 50 lines) | pos 1 of 1 | pos 1 of 1 | Loses: the headline of the entry the request describes holds 2 of the 16 words, and an older entry's headline holds 3 |
| 4 | (a) entries by name alone | not returned (9 sections, none is it) | pos 1 of 9 | fallback | pos 1 of 1 | pos 1 of 1 | Loses |
| 5 | (c) hygiene alone | not returned: one tail heading, `What's open ...` (9 lines), because "open" matches | not reached; the fallback happens to hold it, pos 3 of 7 | fallback | fallback | fallback | Loses: no entry is a section |
| base | nothing | not returned (tail section, 3,143 chars) | not returned (same) | fallback, pos 2 of 7 | fallback, pos 3 of 7 | fallback, pos 5 of 7 | |

Not chosen, and why:

- **(b) content scoring for every document.** `DECISIONS.md` is 4,130,104 bytes with 986 headings; scoring it on content would lower-case and scan it on every read that reaches it (introspect reads the top three files `query()` ranks, documents included) and change what seven other documents return, none of it in the issue. Heading documents are scored on names by design (AD-300, `prompts/archive/codebase-section-read.md`). In an entry log the headline is a one-line summary of a long body, which is the case content scoring serves.
- **Content only, names not counted (the text score alone).** An exact AD number is then a tie between the entry headed by it and every newer entry that mentions it in its body, and the newer one wins the tie. Counting the name once more puts the entry headed by the number first (T9).
- **A shape test instead of a registered list** (an entry-log document is one whose bold lines outnumber its headings by some factor). Bold lines against headings does separate `PROGRESS.md` (843 to 5) from `DECISIONS.md` (3,599 to 986, about 3.6 to 1), but only by a threshold chosen on today's files, and a threshold makes what a request reads depend on a ratio of files that change every day. Counting only AD/BF-led bold lines separates them without a threshold (774 against 5; 108 against 986) but ties the rule to a naming convention. A constant is explicit, cheap and one line to extend.
- **The fix at the caller** (`perceive()` filters its keywords as introspect does). It leaves the reader's defect for the next caller, edits `ArchitectAgent` (a frozen over-size class in the baseline, `architecture-baseline.yaml:374-380`), and does not make an entry a section.
- **A bold line as a boundary in every document.** In `DECISIONS.md`, the roadmap and the era archives a line starting `**` is a field label inside a heading's section (`**Date:**` 273 times, `**Decision.**` 214 times in `DECISIONS.md`); every heading section would shrink to its heading line.

**Inside the delegation envelope, and what is not.** No config field, flag, schema, route, UI file or new dependency (`re` is the standard library). Every other registered document is indexed to the same structure: `_analyze_doc`'s output for the other seven documents is identical to the base's except for one new key, `entry_log: false` (measured over the real files, section 13). Those documents are scored on names as before; what changes for them is the cleaning of the request's words (a stop word, a single character, a repeat or the 33rd distinct word no longer counts; case and surrounding punctuation no longer hide a match). What is not defaults-preserving, and is the issue's point: **what a design request reads changes.** `ArchitectAgent.perceive()` puts the reader's text into `codebase_context` (`architect.py:519, 532, 547`), which `_build_user_message` hands to the model (`:560-566`); nothing in that path truncates it (A16). Before, the Progress Context for a request in words was a tail era table or the first 50 lines; after, it is the best-matching entries (50 lines at most, the same bound), or the first 50 lines when nothing matches. Its Roadmap Context is chosen by the same cleaned words. Section 4 gives the sizes and the consumers; section 14 the rollout.

## 3. Decisions

- **D1. Which documents.** `PROGRESS.md` only, by the constant `_ENTRY_LOG_DOCS`, matched on the path under the project root that `build()` passes (`codebase_index.py:191-196`). Evidence (`rg -c` over the eight registered documents, A11): `PROGRESS.md` has 774 lines starting `**AD-` or `**BF-` and 5 `##`/`###` headings; `DECISIONS.md` 108 and 986; `progress-era-4-evolution.md` 1 and 98; the roadmap 2 and 15; `progress-era-1-genesis.md`, `-2-emergence.md`, `-3-product.md` and `contributing.md` none. A bold line at column 0 in the others is a field label.
- **D2. What an entry is.** `_ENTRY_LINE_RE = \*\*([^\s*].*?)\*\*` matched at column 0 of the raw line (not the stripped one: `- **Cause.**` bullets and indented lines are not entries). The first character after the opening marker is neither a space nor `*`; the lead-in runs to the next `**`, so a single `*` of emphasis inside it is allowed; a line with no closing `**` is not an entry. On the real file all 843 lines starting `**` match, none starts `** `, none is inside a code fence, and the lead-in is 20 to 698 characters (median 133).
- **D3. The name is the lead-in, stripped.** For the newest entries (`**BF-1051 (2026-12-12), #2116 G1 ... -- ...**`) the lead-in is the whole headline; for the older bold paragraphs (`**AD-1192 R2 projection repair, #1129.** Independent review ...`) it is the short bold head, and the body on the line is text, not name. The AD or BF number, the issue number and the date are in the lead-in, so an exact reference matches by name.
- **D4. Score an entry log on name and text.** One point per distinct request word for the name and one for the text (the text includes the headline line). Why: AD-1312 slice 1a holds 14 of the 23-word request's 16 meaningful words in its text and 2 in its headline; the next best entry by text holds 9 (measured, section 13); by names alone BF-982 leads with 3. Why the name counts again: so that an entry headed by a number outranks the entries that mention it (T9). Heading documents keep the name score alone (`kw in name_lower`, as before).
- **D5. Clean the request's words, for every document.** Lower-case; trim `.,;:!?()[]{}"'` and the backtick from both ends (the Architect passes `feature.lower().split()`, so a word arrives as `name,` or `(offline)`); drop `_STOP_WORDS` and words of one character, the filter `query()` (`:245-250`) and both `introspect` callers (`:880-883`, `:946-949`) already apply; keep each word once; keep the first 32 distinct words. The last two are for cost: an entry log is scanned for every word and `DesignRequest.feature` is a bare `str` (`api_models.py:167-170`), so the bytes scanned per read are at most 32 times the document (32 x 1,887,755 characters, about 60 million), where an unbounded request would be unbounded. The 32 is a module constant beside `_MAX_TESTS_PER_FILE` (`:76`), not a config field: it bounds the work of a read and has no meaning for an operator. Phrases are kept: `phase 31`, appended by `perceive()`, is one word with a space and is matched as a substring.
- **D6. `classes` stays headings only.** `query()` adds 2 points per class name that holds a request word (`:259-268`) and `architect.py:400-401, 418-419` read `classes` for every selected path; with 843 entry names in it, `docs:PROGRESS.md` would gain 2 points for every headline that holds a word, so it would climb in `query()`'s ranking for any such word and could change which three documents introspect reads. T4 pins it.
- **D7. Order, bound and fallback unchanged.** `scored.sort(key=lambda t: -t[0])` is stable, so equal scores keep document order, newest first for PROGRESS.md; `max_lines` truncates the joined text; no match returns `read_source(file_path, end_line=max_lines)`.
- **D8. Two of the real file's heading sections shrink.** A bold line inside a heading's region now starts its own section (the existing model: a section ends at the next section's start, `:419-433`; a `##` already ends at its first `###`). On the real file: `What landed (this era)` ends at line 2410 and not 2412 (`**Net new tests this era:**`, lines 2411-2412, is its own section), and `Ordinary implementation -- 2026-09-18` is lines 2428-2429 and not 2428-2442, its seven AD-1200 paragraphs (`:2430-2442`) now sections of their own. Measured (section 13). Reaching them by the heading's name no longer returns them; reaching them by their own words or numbers does.
- **D9. No new method on `CodebaseIndex`.** The class is over both SRP limits (500 lines, 15 methods: `scripts/check_architecture_principles.py:187-188`) and frozen in the baseline with triggers `lines` and `methods` (`architecture-baseline.yaml:415-422`); the checker reports a trigger drift only when that set changes (`:937-943`), so growth in a frozen row does not fail it, but the two helpers are module-level functions beside `_suite_root` and `_list_test_files`. Measured: 23 direct methods before and after; the class spans 620 lines (140-759) before and 643 (179-821) after.
- **D10. Substring semantics stay.** A word matches inside longer words (`collaborator` in `collaborators`) and inside a longer number (`ad-137` in AD-1375). Recorded, not changed: a whole-word or digit-boundary rule would change heading documents too. No AD or BF number in the registered documents has five digits (A12), so a request that names a full number (`ad-1375`) is exact; a shorter prefix is not.
- **D11. No character bound.** `max_lines` bounds lines; an entry's lines are long. Measured sizes in section 4. A bound would add a parameter and a caller change; recorded in section 13.
- **D12. Trackers** in a separate commit with PROGRESS.md and DECISIONS.md entries (the BF-1048 precedent, `87b6e05c6`: those two files and the generated ledger pair); no roadmap row (A7).

## 4. Consumers

- **The producer.** `CodebaseIndex.build()` runs `_analyze_doc` over `_PROJECT_DOCS` (`codebase_index.py:63-72`, `:191-196`): `DECISIONS.md`, `PROGRESS.md`, `progress-era-1-genesis.md` to `progress-era-4-evolution.md`, `docs/development/roadmap.md`, `docs/development/contributing.md`. The vessel builds the index once at boot (`startup/agent_fleet.py:333-334`; `runtime.py:3030`). `progress-era-5-unification.md` and the `decisions-era-*.md` files are not registered.
- **The registered documents, by shape** (`rg -c` at the base):

| Document | Bytes | Lines | `##`/`###` | Lines starting `**` | of them `**AD-`/`**BF-` | Entry log? |
|---|---|---|---|---|---|---|
| `PROGRESS.md` | 1,898,358 | 2,442 | 5 | 843 | 774 | yes |
| `DECISIONS.md` | 4,130,104 | 14,772 | 986 | 3,599 | 108 | no (labels) |
| `progress-era-1-genesis.md` | 69,159 | 625 | 27 | 1 | 0 | no |
| `progress-era-2-emergence.md` | 30,228 | 507 | 11 | 0 | 0 | no |
| `progress-era-3-product.md` | 36,269 | 399 | 28 | 38 | 0 | no (labels) |
| `progress-era-4-evolution.md` | 80,394 | 893 | 98 | 267 | 1 | no (labels) |
| `docs/development/roadmap.md` | 272,694 | 1,154 | 15 | 46 | 2 | no (labels) |
| `docs/development/contributing.md` | 13,003 | 231 | 24 | 4 | 0 | no |

- **Callers of `read_doc_sections`** (`git grep -n read_doc_sections` over the whole tracked tree, 14 files; A1): in `src`, `cognitive/architect.py:515` (roadmap, `max_lines=100`) and `:528` (PROGRESS.md, `max_lines=50`) and `agents/introspect.py:890` (`search_knowledge`) and `:958` (`_introspect_design`), both with the default `max_lines=200`. In `tests`: `test_codebase_index.py:245-279` (four tests on a temporary `DECISIONS.md`: keywords `["medical"]`, `["security", "team"]`, `["nonexistent"]`, `["long"]`; none holds a stop word, a single character, a repeat or punctuation, so none changes), `test_architect_agent.py:332, 455, 665, 702, 741` and `test_introspect_design.py:209-227` (all on a `MagicMock` index). In prose: `decisions-era-3-product.md:512`, `progress-era-3-product.md:275-282`, `docs/development/architecture-reference.md:195` ("targeted doc reading": still true), `docs/development/roadmap-era-5-completed.md:178`, and four archived prompts under `prompts/archive/`. No script calls it.
- **Tests that cover the reader and the section builder** (`git grep` of `read_doc_sections` and `_analyze_doc` over `tests`; A1, A15). `tests/test_codebase_index.py`: `test_build_indexes_project_docs` (`:154-168`: the documents appear as `docs:` keys; the title, `classes` holding the headings `AD-100: Trust Scoring` and `AD-200: Medical Team`, type `doc`), `test_query_matches_doc_sections` (`:170-177`: `query("medical team")` lists the documents whose headings hold the words), `test_analyze_doc_stores_section_lines` (`:231-243`: a temporary document of three `##` headings gives exactly three sections with names and increasing lines: **the only pinned section count, and a heading-only reading of a document with no bold line**, so it passes unchanged), and the four reader tests (`:245-281`: `["medical"]` returns the medical section only; `["security", "team"]` returns the security section first; `["nonexistent"]` returns the top of the file; `["long"]` with `max_lines=10` returns at most ten lines). `_analyze_doc` is named in no other test. No test pins a section count or a `classes` list of a real document. The Architect and introspect tests mock the index (`test_architect_agent.py`, `test_introspect_design.py:197-227`: they assert the call and the text passed through, not the reader).
- **Readers of the structure it builds** (A2, A3): `meta["sections"]` of a document is read by `read_doc_sections` (`:402`) and by `test_codebase_index.py:234-243` (a temporary three-heading document; it expects `len(sections) == 3` and names and lines, unchanged); `meta["classes"]` of a document by `query()` (`:259`), by `architect.py:400-401, 418-419` and by `test_codebase_index.py:166-167`; no script and no other test reads either. The new key `entry_log` has one reader, the reader.
- **What `perceive()` does with the text.** It appends `## Roadmap Context\n{sections}` and `## Progress Context\n{progress_sections}` to `context_parts` (`architect.py:518-519, 531-532`), each read inside `try/except Exception` with a debug line (`:520-521, 533-534`), joins them (`:547`), and `_build_user_message` puts the result in the prompt (`:560-566`). Nothing in that path bounds its length (A16). The context also carries the whole file tree, the source of the files the fast tier selects (at most eight, `:319`; the top five keyword matches when it selects none, `:326`) with hint files and the imports of the selected files added up to twelve (`:348`), each cut to 300 lines (`:365`) and all to a budget of 2,000 lines (`:354`), and the last 40 lines of `DECISIONS.md` (`:536-543`). **Sizes** (section 13, base PROGRESS.md; the reader's text, to which `perceive()` adds a heading): for the 23-word request it was 3,143 characters and is 55,504; for a request in words about AD-1375 S1 3,143 and 35,960 (the drafting consult's figure; the request's text was not kept, so the build did not reproduce this one); for a rare word nothing holds, 23,624 before and after; the file's largest run of 50 consecutive lines is 99,341 characters and the 50 longest lines sum to 246,797 (the ceiling). The Roadmap Context stays within 100 lines (8,823 to 4,579 characters for the same request). Not verified: the deep tier's context window.
- **The decision cache** keys on `codebase_context` (`cognitive_agent.py:13352`, `_CACHE_KEY_FIELDS`), so a changed context changes the key, which is what the field is for; the cache is off by default (`config.py:769-770`).
- **Introspect.** Both sites filter the request first (`:875-883`, `:945-949`), query the index, take `matching_files[:3]` and, for `docs:` paths, call the reader (`:889-890`, `:957-958`). `query()` ranks by `classes`, unchanged (D6), so the top three are the same. For `docs:PROGRESS.md` the reader now returns the best entries (up to 200 lines) in place of a tail heading or the first 200 lines. Downstream: `search_knowledge`'s doc snippets are clipped to 1,500 characters each (`decomposer.py:747-750`) and the reflect prompt is cut to its payload budget of 12,000 characters (`:461-462, 495-497`); `_introspect_design`'s result goes through `clip(str(data), 500)` (`:771-773`, the generic dict branch), so neither shows more than the best entry's first lines.
- **The AD-1270f memo** (`tests/fixtures/codebase_index_memo.py`): serves a deep copy of one real build of the real tree (`:172-211`); it digests every `_PROJECT_DOCS` document (`:71-74`), compares every class attribute and module global by identity (`:144-169`), and derives its direct dependencies from the module's own source (`:92-110`), so the new `re` dependency (`re.compile`) is tracked automatically; `tests/test_ad1270f_codebase_index_memo.py:160-166` asserts a subset of pairs and is unaffected. The deep copy now carries 848 sections for PROGRESS.md in place of 5 (about 843 more small dicts; the strings are shared). A test over a `tmp_path` tree is never served from the memo (`:206-211`), so every test of this change builds for real.
- **`find_tests_for`** ranks `tests/test_codebase_index.py` first for `cognitive/codebase_index.py` (exact name, `:473-498`; `tests/test_bf880_codebase_index_test_discovery.py:80-86`); the new file `test_bf1049_progress_entry_sections.py` has the subject `bf1049_progress_entry_sections`, which does not hold the module name as a word, so it is not listed and the assertion cannot change.
- **Source scans and censuses that could read the changed file** (A4, A5): no test or script asserts on `codebase_index.py`'s text by name, and generic scanners that walk every module read it (examples, not a complete list): the AD-1270f memo reads it once to derive the module's direct imports (`tests/fixtures/codebase_index_memo.py:100`; the new `re` import is picked up by construction), the AD-1346 censuses read every module under `src/probos` through `src_sources()` (`tests/fixtures/ad1346_effect_census.py:252-254`), the AD-1343 seam census reads each module's bytes (`tests/fixtures/ad1343_seam_census.py:112`) and the architecture checker reads each module's text (`scripts/check_architecture_principles.py:397`); `tests/test_bf880_...` and `tests/fixtures/file_durations.json:1241` name it only as a path; the AD-1343 seam census and the AD-1346 effect and store censuses count model calls, subprocess launches, egress and SQL write statements (their module docstrings), and the blocks add none of those (section 12). **None of them can fail on this change.** The checks that do read what this change touches are named in the next bullet: the memo's identity checks track the new module globals and the new `re` dependency by construction, the architecture checker reads the frozen row (D9), and the ledger check reads the tracker files after the tracker commit.
- **Golden and consumer checks to run** (section 5, focused): `tests/test_codebase_index.py`, `tests/test_architect_agent.py`, `tests/test_introspect_design.py`, `tests/test_ad1270f_codebase_index_memo.py`, `tests/test_bf880_codebase_index_test_discovery.py`, `tests/test_bf_codebase_index_config_models.py`, the five `tests/test_ad1270e2e` to `e2i` model tests that import `CodebaseIndex`, `tests/test_api_system.py`, `tests/test_copilot_adapter.py`, `tests/test_medical_team.py`, `tests/test_ad1270b_architecture_fitness.py` and `scripts/check_architecture_principles.py --check`, and after the tracker commit `scripts/gen_ad_ledger.py --check` (`tests/test_ad1184_ad_ledger.py`).

## 5. Tests

All in the new file `tests/test_bf1049_progress_entry_sections.py` (P-T-1). The fixture is a `PROGRESS.md`-shaped document with invented numbers (a title, four bold entries newest first with bullets, an archive line, era headings with tables, a bold line inside an era); the newest entry's headline is short and its bullets carry the request's words, and an older entry's headline shares more of them, as in the real file.

| # | Name | Asserts | Boundary |
|---|---|---|---|
| T1 | `test_a_bold_entry_line_of_progress_md_is_a_section_named_by_its_lead_in` | the sections are, in line order, the four entries, the archive line, the era headings and the bold line inside an era, each with its lead-in as name, its line, and `entry` true only for the bold lines; `entry_log` true; the title is `ProbOS Progress` | real `build()`, real `_analyze_doc`; nothing faked |
| T2 | `test_only_a_bold_line_at_column_0_with_a_closing_marker_is_an_entry` | of ten shapes (a real entry with inner `*emphasis*`, a `- **` bullet, an indented bold, `** spaced`, `***bold italic***`, no closing marker, bold mid-line, a second entry) only the two real entries are sections | same |
| T3 | `test_a_bold_label_in_another_document_is_not_a_section_and_its_sections_are_scored_on_their_names` | in a heading document with `**Date:**` and `**Decision.**` lines, the sections and `classes` are the two headings; `["medical"]` returns the heading with its labels; `["vitals"]` (a word only in text) returns the top of the document | same; guards the default for the other seven documents (passes on the base) |
| T4 | `test_the_entries_never_enter_the_names_that_query_ranks_documents_by` | `classes` is the four headings; `query("roster")` does not list `docs:PROGRESS.md` | real `query()` (passes on the base) |
| T5 | `test_a_long_request_that_describes_an_entry_reaches_it_through_its_text` | the issue's 23-word request returns exactly `_E1 + _E3 + _E4 + _OPEN_SECTION`: the newest entry (16 points: 2 by name, 14 by text) first, then the older entry that shares 5 words in its headline (10), then the two single-word matches in document order | real reader; the whole output is compared, so a stop word's noise cannot pass |
| T6 | `test_a_request_that_names_nothing_reads_the_newest_entries` | six requests that name nothing (an absent word, an absent number, no words, stop words only, a single character, stop words with punctuation) return the first seven lines | real reader |
| T7 | `test_a_request_in_words_about_an_older_entry_reaches_that_entry` | the words of the middle entry's headline return that entry alone | real reader |
| T8 | `test_a_word_in_an_entrys_text_but_not_its_headline_reaches_the_entry` | `vessel-active` (a bullet of the middle entry) returns that entry; `overlay` (the last bullet of the file) returns the last section, whose text runs to the end | real reader |
| T9 | `test_a_request_that_names_a_number_reaches_the_entry_headed_by_it_first` | `ad-9002` returns the entry headed by it, then the newer entry that only mentions it; `#9001` returns its entry alone; `ad-9002` with `s1` returns the same two | real reader |
| T10 | `test_matches_come_back_best_first_then_newest_first_within_max_lines` | `crew` and `callsign` return the oldest entry (4 points), the older (2), the newest (1); `max_lines=10` returns the first ten of those lines | real reader |
| T11 | `test_a_request_word_is_matched_without_its_case_or_surrounding_punctuation` | `(CALLSIGN).`, `AD-9002,` and `"Stasis";` reach their entries | real reader |
| T12 | `test_a_stop_word_or_single_character_names_no_section_of_a_heading_document` | in a heading document, a request of `a`, `by` and `me` (`me` is a stop word and a substring of "Medical") returns the whole top of the document, and `a` with `medical` returns only the medical section | real reader (the base returns both sections) |
| T13 | `test_a_request_counts_each_distinct_word_once_and_at_most_32_of_them` | forty repeats of `crew` plus `callsign` equal `crew` plus `callsign`; the 32nd distinct word still counts; the 33rd does not | real reader |
| T14 | `test_the_repositorys_own_progress_md_is_read_entry_by_entry` | the repository's `PROGRESS.md`, copied into a temporary project and built: every line starting `**` is an entry section and no other line is; `classes` holds the headings; the first entry's lead-in is the text between its markers; the text read by that lead-in's own words, with `max_lines` equal to the file's own line count (a budget that cannot cut), holds that entry's line (a lead-in of stop words alone, as in `**No more.**`, names nothing, and then the whole file is read; which entry comes first is not asserted: T5, T9 and T10 pin the order on constructed test documents; the premise is one entry or more, not a count, because PROGRESS.md has been rotated into era files five times and a rotation that leaves it fewer than a hundred entries must not fail this test without a defect) | real file, real `build()`; the format canary: a future bold line the rule does not index fails here |
| T15 | `test_a_design_request_reaches_the_entries_it_describes_through_perceive` | `ArchitectAgent.perceive()` over the real index and the 23-word request puts `_E1 + _E3 + _E4 + _OPEN_SECTION` in its Progress Context and the Crew Structure section first in its Roadmap Context | real index and agent; faked: the runtime (`MagicMock(spec=ProbOSRuntime)`) and the LLM client, as `tests/test_architect_agent.py` fakes them |

**Red on the base** (the Builder's first check, section 9): with only P-T-1 applied, T1, T2 and T5 to T15 fail; T3 and T4 pass (they guard the unchanged defaults: the other documents' structure and `classes`). T6 fails on its stop-word and single-character requests; T12 fails on both of its assertions.

**Why nothing faked can hide the defect again.** The defect was a mismatch between what the reader assumes of a document (headings) and the shape of the one file that mattered (bold lines under five headings), and a request that describes an entry. Every test builds a document of that shape through the real `build()` and reads it through the real reader; the expected outputs are the fixture's own line blocks, not the reader's functions; T14 reads the repository's file; T15 crosses file, index, reader and agent. What T15 fakes (the runtime, the model client) is never touched on the path from the document to the Progress Context.

**Focused check** (`-n 0`, the form of `engineering-principles.md:48`):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1049_progress_entry_sections.py tests/test_codebase_index.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_architect_agent.py tests/test_introspect_design.py tests/test_ad1270f_codebase_index_memo.py tests/test_bf880_codebase_index_test_discovery.py tests/test_bf_codebase_index_config_models.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1270e2e_operations_models.py tests/test_ad1270e2f_knowledge_models.py tests/test_ad1270e2g_crew_models.py tests/test_ad1270e2h_emergence_models.py tests/test_ad1270e2i_agentic_models.py tests/test_api_system.py tests/test_copilot_adapter.py tests/test_medical_team.py tests/test_ad1270b_architecture_fitness.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
```
After the tracker commit: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check` (the form `tests/test_ad1184_ad_ledger.py` runs). No config model changes, so `check_config_profiles.py`, `check_config_facade.py` and `gen_config_reference.py` are not affected. **None of the commands in this section was run by this consult** (it may not run tests, gates or generators), so no output of any of them is claimed.

**Diff Reviewer properties:**
1. Entries are sections of `PROGRESS.md` only; every other document's sections, `classes` and scoring are as before (T3, section 13).
2. An entry line is a raw line starting `**` then a non-space, non-`*` character, with a closing `**`; the name is the stripped lead-in.
3. An entry log is scored on name plus text; a heading document on name alone.
4. `classes` never holds an entry.
5. The words are lower-cased, trimmed, stripped of stop words and single characters, distinct, at most 32.
6. Order, `max_lines` and the fallback are unchanged.
7. `CodebaseIndex` still has 23 direct methods; the two helpers are module-level; no config, route, UI or event change.

## 6. Implementation

Commit plan: commit 1 is this prompt (the orchestrator saves it); commit 2 is sections 1 and 2; commit 3 is the trackers (section 14).

### Section 1 (commit 2): `src/probos/cognitive/codebase_index.py`

**P-CI-1** (`src/probos/cognitive/codebase_index.py`)

SEARCH:
```python
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)
```
REPLACE:
```python
import logging
import os
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)
```

**P-CI-2** (`src/probos/cognitive/codebase_index.py`)

SEARCH:
```python
    "docs/development/roadmap.md",
    "docs/development/contributing.md",
]

# The project's test suite, listed by name only and kept out of _file_tree (#1444)
```
REPLACE:
```python
    "docs/development/roadmap.md",
    "docs/development/contributing.md",
]

# Documents that are a log of bold entry lines under a few headings, not a tree of headings (BF-1049, #2127).
# PROGRESS.md records every change as one line at column 0, `**AD-1312 slice 1a (2026-12-07), #1366 -- ...**`,
# in the order the changes were recorded, newest first. In these documents (by path under the project root) such
# a line starts a section, so a request can name an entry, and every section is scored on its text as well as its
# name. In every other document a bold line at column 0 is a field label inside a heading's section
# (`**Date:**`, `**Decision.**`): the heading stays the section, scored on its name alone.
_ENTRY_LOG_DOCS = frozenset({"PROGRESS.md"})

# A bold entry line: `**` at column 0, then a lead-in that starts with a visible character and runs to the next
# `**` (a single `*` of emphasis inside it is fine). The lead-in is the section's name.
_ENTRY_LINE_RE = re.compile(r"\*\*([^\s*].*?)\*\*")

# What a word of a request carries when it is split on whitespace ("name,", "(offline)") and a heading never does.
_KEYWORD_PUNCTUATION = ".,;:!?()[]{}\"'`"

# The most distinct words of a request that a read counts. An entry log is scanned for each of them and a request
# has no length limit (``DesignRequest.feature`` is a bare ``str``), so the work of a read grows with the words.
_MAX_SECTION_KEYWORDS = 32

# The project's test suite, listed by name only and kept out of _file_tree (#1444)
```

**P-CI-3** (`src/probos/cognitive/codebase_index.py`)

SEARCH:
```python
    return tuple(f"{_TESTS_DIR}/{name}" for name in names)


class CodebaseIndex:
```
REPLACE:
```python
    return tuple(f"{_TESTS_DIR}/{name}" for name in names)


def _section_keywords(keywords: list[str]) -> list[str]:
    """The words of a request that can name a section (BF-1049, #2127).

    Lower-cased and trimmed of surrounding punctuation, minus the stop words and single characters that
    ``query()`` and both ``introspect`` callers drop before they ask, each word once, and at most
    ``_MAX_SECTION_KEYWORDS`` of them: a substring test would otherwise match "a", "by" or "in" against every
    heading and every entry.
    """
    trimmed = (kw.lower().strip(_KEYWORD_PUNCTUATION) for kw in keywords)
    words = dict.fromkeys(kw for kw in trimmed if len(kw) > 1 and kw not in _STOP_WORDS)
    return list(words)[:_MAX_SECTION_KEYWORDS]


def _section_texts(file_lines: list[str], sections: list[dict[str, Any]]) -> list[str]:
    """The lower-cased text of each section, in section order: from its line to the line before the next one's."""
    ends = [sec["line"] - 1 for sec in sections[1:]] + [len(file_lines)]
    return ["".join(file_lines[sec["line"] - 1:end]).lower() for sec, end in zip(sections, ends)]


class CodebaseIndex:
```

**P-CI-4** (`src/probos/cognitive/codebase_index.py`)

SEARCH:
```python
        """Read sections of a doc file that match the given keywords.

        Returns concatenated text of matching sections, up to max_lines total.
        Falls back to reading the first max_lines if no sections match.
        """
```
REPLACE:
```python
        """Read sections of a doc file that match the given keywords.

        Returns concatenated text of matching sections, up to max_lines total.
        Falls back to reading the first max_lines if no sections match.

        A section is a heading or, in a document of ``_ENTRY_LOG_DOCS``, a bold entry line. A heading is scored
        on its name; in an entry log every section is scored on its name and its text, one point for each word
        in each. Sections come back best match first and, among equal matches, in document order: newest first
        for PROGRESS.md. Only the words that can name a section count (``_section_keywords``), so a request that
        names nothing reads the top of the document: the newest entries of PROGRESS.md.
        """
```

**P-CI-5** (`src/probos/cognitive/codebase_index.py`)

SEARCH:
```python
        # Score each section by keyword matches
        scored: list[tuple[int, dict[str, Any]]] = []
        for sec in sections:
            name_lower = sec["name"].lower()
            score = sum(1 for kw in keywords if kw in name_lower)
            if score > 0:
                scored.append((score, sec))
```
REPLACE:
```python
        # Only words that can name a section count (BF-1049, #2127)
        keywords = _section_keywords(keywords)

        # An entry log is scored on each section's text as well as its name: a request says what an entry holds
        # far more often than it repeats the headline, so its file is read before the scoring (BF-1049)
        full_text = self.read_source(file_path) if meta.get("entry_log") else ""
        texts = _section_texts(full_text.splitlines(keepends=True), sections) if full_text else [""] * len(sections)

        # Score each section by keyword matches: one point for the name and one for the text
        scored: list[tuple[int, dict[str, Any]]] = []
        for sec, text_lower in zip(sections, texts):
            name_lower = sec["name"].lower()
            score = sum((kw in name_lower) + (kw in text_lower) for kw in keywords)
            if score > 0:
                scored.append((score, sec))
```

**P-CI-6** (`src/probos/cognitive/codebase_index.py`)

SEARCH:
```python
        # Read the full file to slice sections
        full_text = self.read_source(file_path)
        if not full_text:
            return ""
```
REPLACE:
```python
        # Read the full file to slice sections (an entry log's was read for the scoring)
        full_text = full_text or self.read_source(file_path)
        if not full_text:
            return ""
```

**P-CI-7** (`src/probos/cognitive/codebase_index.py`)

SEARCH:
```python
        # First # heading is the title (equivalent to docstring)
        title: str | None = None
        sections: list[dict[str, Any]] = []  # AD-300: section name + line number
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("# ") and title is None:
                title = stripped[2:].strip()
            elif stripped.startswith("## ") or stripped.startswith("### "):
                sections.append({
                    "name": stripped.lstrip("#").strip(),
                    "line": i + 1,  # 1-indexed
                })

        return {
            "docstring": title,
            "classes": [s["name"] for s in sections],  # keep for backward compat with query()
            "sections": sections,  # AD-300: structured section data
            "type": "doc",
        }
```
REPLACE:
```python
        # First # heading is the title (equivalent to docstring)
        title: str | None = None
        sections: list[dict[str, Any]] = []  # AD-300: section name + line number
        entry_log = rel in _ENTRY_LOG_DOCS  # BF-1049: in a log of bold entry lines, each one starts a section
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("# ") and title is None:
                title = stripped[2:].strip()
            elif stripped.startswith("## ") or stripped.startswith("### "):
                sections.append({
                    "name": stripped.lstrip("#").strip(),
                    "line": i + 1,  # 1-indexed
                })
            elif entry_log and (entry := _ENTRY_LINE_RE.match(line)):
                sections.append({
                    "name": entry.group(1).strip(),
                    "line": i + 1,  # 1-indexed
                    "entry": True,
                })

        return {
            "docstring": title,
            # keep for backward compat with query(): the headings only, so that no entry enters query()'s ranking
            "classes": [s["name"] for s in sections if not s.get("entry")],
            "sections": sections,  # AD-300: structured section data
            "entry_log": entry_log,  # BF-1049: read_doc_sections scores such a document's sections on their text
            "type": "doc",
        }
```

### Section 2 (commit 2): `tests/test_bf1049_progress_entry_sections.py`

**P-T-1**: CREATE: `tests/test_bf1049_progress_entry_sections.py`
```python
"""BF-1049 (#2127): a design request reaches the entries of PROGRESS.md that it describes.

``CodebaseIndex.read_doc_sections`` built a document's sections from its ``##`` and ``###`` lines and scored each
section's heading against the request's words with a substring test. PROGRESS.md records every change as one bold
line at column 0 under a handful of era headings, so no entry was a section, and a short word of a natural-language
request ("a", "by", "in") matched every heading and returned a tail section in place of the entries. An entry's bold
headline is short and a request says what the entry holds, so an entry log is scored on each section's text as well.

Real here: ``CodebaseIndex.build()`` over a temporary project whose ``PROGRESS.md`` has the real file's shape (a
title, bold entry lines newest first with bullets under each, then era headings with tables), the real
``read_doc_sections`` and ``query``, ``ArchitectAgent.perceive`` over that index, and the repository's own
``PROGRESS.md`` copied into a temporary project. Faked: the agent's runtime and LLM client, as in
``tests/test_architect_agent.py``. Nothing is faked between the document and the text the reader returns, and no
test builds a list of sections by hand.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive.architect import ArchitectAgent
from probos.cognitive.codebase_index import CodebaseIndex
from probos.cognitive.llm_client import BaseLLMClient
from probos.runtime import ProbOSRuntime
from probos.types import IntentMessage

_REPO_PROGRESS = Path(__file__).resolve().parent.parent / "PROGRESS.md"

# The issue's 23-word request; ArchitectAgent.perceive() hands the reader ``feature.lower().split()``.
_REQUEST = (
    "a searchable crew roster that finds a collaborator by name, post, department, rank and open work, "
    "and shows availability unknown instead of offline"
)

# A PROGRESS.md-shaped document with invented numbers: a title, bold entry lines newest first (each with bullets
# under it and a blank line after it), then era headings with tables. As in the real file, the newest entry's
# headline is short and its bullets say what it did, and an older entry's headline shares more of the request's
# words than the newest entry's does.
_NEWEST = "BF-9003 (2026-12-12), #9003 -- find a collaborator, and tell unknown from none; UI only."
_MIDDLE = (
    "AD-9002 S1 (2026-12-10), #9002 -- after a stasis a restored conclusion stays visible; "
    "recall recency does not shrink."
)
_OLDER = "AD-9001 (2026-12-09), #9001 -- the crew roster report finds each post and name once."
_OLDEST = "AD-9000 (2026-12-08), #9000 -- the crew list is sorted by callsign."
_ARCHIVED = "Recent eras (archived):"
_COMMERCIAL = "Era VI -- Commercial Bridge (Waves 105-128, May 2026)"
_LANDED = "What landed (this era)"
_NET_NEW = "Net new tests this era:"
_OPEN = "What's open (forcing-function deferrals)"
_CLOSING = "Era VI -- Closing Notes"

_E1 = [
    f"**{_NEWEST}**",
    "- **A crew roster that can be searched and does not guess.** The Crew roster has a labelled search over name, "
    "post, department, rank and open work. A failed crew-list read now says so, with Retry, instead of waiting for "
    'ever. A crew member with no presence reading shows "Availability unknown", never "Offline".',
    "- **Shared pieces.** One wording for loading, empty and failed reads, from AD-9002 S1.",
    "- Tests `tests/test_bf9003_roster.py` (4).",
    "",
]
_E2 = [
    f"**{_MIDDLE}**",
    "- **Readers.** An age is counted in vessel-active time.",
    "- **Kept on wall time.** Every age label.",
    "",
]
_E3 = [
    f"**{_OLDER}**",
    "- **Change.** One report.",
    "- Tests `tests/test_ad9001_report.py` (2).",
    "",
]
_E4 = [
    f"**{_OLDEST}**",
    "- **Change.** One sort key.",
    "",
]
_ARCHIVE = [f"**{_ARCHIVED}**", "- [Era I -- Genesis](progress-era-1-genesis.md)", "", "----", ""]
_COMMERCIAL_SECTION = [f"## {_COMMERCIAL}", ""]
_LANDED_SECTION = [
    f"### {_LANDED}",
    "",
    "| Wave | AD/BF | Summary |",
    "|------|-------|---------|",
    "| 105 | AD-641g v1 | pipeline foundation |",
    "",
]
_NET_NEW_SECTION = [f"**{_NET_NEW}** about 145.", ""]
_OPEN_SECTION = [
    f"### {_OPEN}",
    "",
    "| AD | Forcing function |",
    "|----|------------------|",
    "| AD-574c-ii | DM conversation convergence |",
    "",
]
_CLOSING_SECTION = [f"## {_CLOSING}", "", "- **Commercial overlay seam is live.** The registry state is exposed."]
_PROGRESS = (
    ["# ProbOS Progress", ""]
    + _E1 + _E2 + _E3 + _E4 + _ARCHIVE
    + _COMMERCIAL_SECTION + _LANDED_SECTION + _NET_NEW_SECTION + _OPEN_SECTION + _CLOSING_SECTION
)

# A heading document whose sections hold bold field labels, as DECISIONS.md and the roadmap do.
_MEDICAL = [
    "## AD-1: Medical Team",
    "",
    "**Date:** 2026-01-01",
    "**Decision.** The medical team reads vitals from the sensors.",
    "",
]
_SECURITY = ["## AD-2: Security Team", "", "**Date:** 2026-01-02", "**Decision.** The security team handles threats."]
_DECISIONS = ["# Architecture Decisions", ""] + _MEDICAL + _SECURITY

# Shapes of line that are and are not entries.
_SHAPES = [
    "# Log",
    "",
    "**AD-1 (2026-01-01) -- a real entry with *emphasis* inside.** A body on the same line.",
    "- **Cause.** a bullet label",
    "  **Indented bold.** text",
    "** spaced marker**",
    "***bold italic***",
    "**no closing marker on this line",
    "text with **bold** in the middle",
    "**AD-2 (2026-01-02) -- the last entry.**",
]

_CREW_STRUCTURE = ["## Crew Structure", "", "The crew is organised in departments.", ""]
_ROADMAP = ["# Roadmap", ""] + _CREW_STRUCTURE + ["## Build Phases", "", "Phase 31 -- Security Team."]


def _text(lines: list[str]) -> str:
    return "\n".join(lines) + "\n"


def _line(lines: list[str], raw: str) -> int:
    """The 1-indexed number of the line ``raw`` in ``lines``."""
    return lines.index(raw) + 1


def _project(tmp_path: Path, documents: dict[str, str]) -> CodebaseIndex:
    """A project root holding the given documents, indexed by the real ``build()``."""
    source_root = tmp_path / "src" / "probos"
    source_root.mkdir(parents=True)
    (source_root / "__init__.py").write_text('"""Init."""\n', encoding="utf-8")
    for rel, text in documents.items():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    index = CodebaseIndex(source_root=source_root)
    index.build()
    return index


def _read(index: CodebaseIndex, document: str, words: list[str], max_lines: int = 50) -> list[str]:
    """The lines ``read_doc_sections`` returns for ``words`` from the project's ``document``."""
    return index.read_doc_sections(f"docs:{document}", words, max_lines=max_lines).splitlines()


def test_a_bold_entry_line_of_progress_md_is_a_section_named_by_its_lead_in(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    meta = index._file_tree["docs:PROGRESS.md"]

    assert meta["docstring"] == "ProbOS Progress"
    assert meta["entry_log"] is True
    assert [(s["name"], s["line"], s.get("entry", False)) for s in meta["sections"]] == [
        (_NEWEST, _line(_PROGRESS, f"**{_NEWEST}**"), True),
        (_MIDDLE, _line(_PROGRESS, f"**{_MIDDLE}**"), True),
        (_OLDER, _line(_PROGRESS, f"**{_OLDER}**"), True),
        (_OLDEST, _line(_PROGRESS, f"**{_OLDEST}**"), True),
        (_ARCHIVED, _line(_PROGRESS, f"**{_ARCHIVED}**"), True),
        (_COMMERCIAL, _line(_PROGRESS, f"## {_COMMERCIAL}"), False),
        (_LANDED, _line(_PROGRESS, f"### {_LANDED}"), False),
        (_NET_NEW, _line(_PROGRESS, f"**{_NET_NEW}** about 145."), True),
        (_OPEN, _line(_PROGRESS, f"### {_OPEN}"), False),
        (_CLOSING, _line(_PROGRESS, f"## {_CLOSING}"), False),
    ]


def test_only_a_bold_line_at_column_0_with_a_closing_marker_is_an_entry(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_SHAPES)})

    sections = index._file_tree["docs:PROGRESS.md"]["sections"]

    assert [(s["name"], s["line"]) for s in sections] == [
        ("AD-1 (2026-01-01) -- a real entry with *emphasis* inside.", 3),
        ("AD-2 (2026-01-02) -- the last entry.", 10),
    ]


def test_a_bold_label_in_another_document_is_not_a_section_and_its_sections_are_scored_on_their_names(
    tmp_path: Path,
) -> None:
    index = _project(tmp_path, {"DECISIONS.md": _text(_DECISIONS)})

    meta = index._file_tree["docs:DECISIONS.md"]

    assert [(s["name"], s["line"]) for s in meta["sections"]] == [("AD-1: Medical Team", 3), ("AD-2: Security Team", 8)]
    assert meta["classes"] == ["AD-1: Medical Team", "AD-2: Security Team"]
    assert _read(index, "DECISIONS.md", ["medical"]) == _MEDICAL
    # "vitals" is in the medical section's text and in no name: a heading document is scored on names alone.
    assert _read(index, "DECISIONS.md", ["vitals"]) == _DECISIONS


def test_the_entries_never_enter_the_names_that_query_ranks_documents_by(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    meta = index._file_tree["docs:PROGRESS.md"]
    paths = [f["path"] for f in index.query("roster")["matching_files"]]

    assert meta["classes"] == [_COMMERCIAL, _LANDED, _OPEN, _CLOSING]
    assert "docs:PROGRESS.md" not in paths


def test_a_long_request_that_describes_an_entry_reaches_it_through_its_text(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    lines = _read(index, "PROGRESS.md", _REQUEST.lower().split())

    # The newest entry's headline holds two of the request's sixteen meaningful words and its bullets fourteen (16
    # points); the older entry's headline holds five (10 points); the oldest entry and the one heading that holds
    # "open" hold one each (2 points). Short words name nothing.
    assert lines == _E1 + _E3 + _E4 + _OPEN_SECTION


def test_a_request_that_names_nothing_reads_the_newest_entries(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    for words in (["zzqqxx"], ["ad-9999"], [], ["a", "by", "in"], ["e"], ["the,", "(a)", "'of'"]):
        assert _read(index, "PROGRESS.md", words, max_lines=7) == _PROGRESS[:7], words


def test_a_request_in_words_about_an_older_entry_reaches_that_entry(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    assert _read(index, "PROGRESS.md", "after a stasis a restored conclusion stays visible".split()) == _E2


def test_a_word_in_an_entrys_text_but_not_its_headline_reaches_the_entry(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    assert _read(index, "PROGRESS.md", ["vessel-active"]) == _E2
    # The last section of the file: its text runs to the end of the file.
    assert _read(index, "PROGRESS.md", ["overlay"]) == _CLOSING_SECTION


def test_a_request_that_names_a_number_reaches_the_entry_headed_by_it_first(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    # The newest entry only mentions AD-9002 in a bullet: the entry headed by it comes first although it is older.
    assert _read(index, "PROGRESS.md", ["ad-9002"]) == _E2 + _E1
    assert _read(index, "PROGRESS.md", ["#9001"]) == _E3
    assert _read(index, "PROGRESS.md", ["ad-9002", "s1"]) == _E2 + _E1


def test_matches_come_back_best_first_then_newest_first_within_max_lines(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})
    words = ["crew", "callsign"]

    # The oldest entry holds both words in its headline and its text (4 points), the older entry one (2), the
    # newest one in its bullets (1).
    expected = _E4 + _E3 + _E1
    assert _read(index, "PROGRESS.md", words) == expected
    assert _read(index, "PROGRESS.md", words, max_lines=10) == expected[:10]


def test_a_request_word_is_matched_without_its_case_or_surrounding_punctuation(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})

    assert _read(index, "PROGRESS.md", ["(CALLSIGN)."]) == _E4
    assert _read(index, "PROGRESS.md", ["AD-9002,"]) == _E2 + _E1
    assert _read(index, "PROGRESS.md", ['"Stasis";']) == _E2


def test_a_stop_word_or_single_character_names_no_section_of_a_heading_document(tmp_path: Path) -> None:
    index = _project(tmp_path, {"DECISIONS.md": _text(_DECISIONS)})

    # Nothing meaningful is asked: the top of the document, not the sections whose names hold an "a" or a "me".
    assert _read(index, "DECISIONS.md", ["a", "by", "me"]) == _DECISIONS
    # One meaningful word and one short one: only the section the meaningful word names.
    assert _read(index, "DECISIONS.md", ["a", "medical"]) == _MEDICAL


def test_a_request_counts_each_distinct_word_once_and_at_most_32_of_them(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS)})
    filler = [f"zz{n}" for n in range(32)]

    def read(words: list[str]) -> list[str]:
        return _read(index, "PROGRESS.md", words, max_lines=len(_PROGRESS))

    # Forty repeats of one word are one word: "callsign" is the second distinct word, not the forty-first.
    assert read(["crew"] * 40 + ["callsign"]) == _E4 + _E3 + _E1
    # The 32nd distinct word still counts; the 33rd does not, so nothing matches and the document's top is read.
    assert read(filler[:31] + ["callsign"]) == _E4
    assert read(filler + ["callsign"]) == _PROGRESS


def test_the_repositorys_own_progress_md_is_read_entry_by_entry(tmp_path: Path) -> None:
    shutil.copyfile(_REPO_PROGRESS, tmp_path / "PROGRESS.md")
    index = _project(tmp_path, {})
    lines = (tmp_path / "PROGRESS.md").read_text(encoding="utf-8", errors="replace").splitlines()
    bold = [number for number, line in enumerate(lines, start=1) if line.startswith("**")]

    meta = index._file_tree["docs:PROGRESS.md"]
    entries = [s for s in meta["sections"] if s.get("entry")]

    assert len(bold) >= 1, "premise: PROGRESS.md has an entry line; if the entries moved, point this canary at them"
    assert [s["line"] for s in entries] == bold, (
        "PROGRESS.md has a line at column 0 starting with ** that is not indexed as an entry, or an entry that is not "
        "such a line: fix the line, or the rule in _ENTRY_LINE_RE (BF-1049)"
    )
    assert len(meta["classes"]) == len(meta["sections"]) - len(entries)
    newest = lines[bold[0] - 1]
    assert entries[0]["name"] == newest[2 : newest.index("**", 2)].strip()
    text = index.read_doc_sections("docs:PROGRESS.md", entries[0]["name"].lower().split(), max_lines=len(lines))
    # The newest entry holds every word of its own headline in its name, so it scores and is read (a headline of stop
    # words alone has no word that can name a section, and then the whole file is read); a budget of the file's own
    # line count cannot cut, because sections are disjoint line ranges. Which entry comes first is not asserted here:
    # T5, T9 and T10 pin the order on constructed documents.
    assert newest in text, "the newest entry is not among the lines read by its own headline's words (BF-1049)"


@pytest.mark.asyncio
async def test_a_design_request_reaches_the_entries_it_describes_through_perceive(tmp_path: Path) -> None:
    index = _project(tmp_path, {"PROGRESS.md": _text(_PROGRESS), "docs/development/roadmap.md": _text(_ROADMAP)})
    runtime = MagicMock(spec=ProbOSRuntime)
    runtime.codebase_index = index
    llm = AsyncMock(spec=BaseLLMClient)
    llm.complete.return_value = MagicMock(content="")
    agent = ArchitectAgent(agent_id="test-arch-bf1049", llm_client=llm, runtime=runtime)

    observation = await agent.perceive(
        IntentMessage(intent="design_feature", params={"feature": _REQUEST, "phase": ""})
    )

    context = observation["codebase_context"]
    roadmap = context.split("## Roadmap Context\n", 1)[1].split("\n\n## Progress Context\n", 1)[0]
    progress = context.split("## Progress Context\n", 1)[1]
    assert roadmap.splitlines() == _CREW_STRUCTURE
    assert progress.splitlines() == _E1 + _E3 + _E4 + _OPEN_SECTION
```

## 7. Mutation table (to execute; not run, because this consult was read-only)

Standards for the run (`engineering-principles.md:41-47`): run the unmutated baseline first and abort if it is red; mutate in place with a `.mutbak` sibling and restore in `finally`; every anchor below is one line (a CRLF tree); an anchor that is not found is an INERT mutant, not a killed one; a timeout is INVALID, not SURVIVED; check that a survivor's mutant reaches the behaviour it claims to break. **Campaign of record:** none yet. **Dry run by this consult (not the campaign):** the REPLACE text of every block was applied in memory and each mutant below was applied to it, then evaluated against a mirror of the new tests' assertions (the same expected values, over an in-memory document and the real PROGRESS.md; no test function was executed). On that mirror the unmutated blocks pass T1 to T15, the base passes T3 and T4 only, and each mutant fails exactly the tests listed. The Builder's run of the real tests is the evidence; whoever executes this table first records here the base tree (`b57877af`, or the merge it was built on) and the sha256 of `src/probos/cognitive/codebase_index.py` and `tests/test_bf1049_progress_entry_sections.py` as built, and the mutants to rerun if a file differs; a Builder whose files match does not repeat it.

All mutants are in the REPLACE text of P-CI-2, P-CI-3, P-CI-5, P-CI-6 and P-CI-7 (anchor = that line).

| # | Mutant | Killed by (mirror dry run) |
|---|---|---|
| M1 | `_ENTRY_LOG_DOCS = frozenset({"PROGRESS.md"})` -> `frozenset()` | T1, T2, T5, T7 to T11, T13, T14, T15 |
| M2 | `entry_log = rel in _ENTRY_LOG_DOCS ...` -> `entry_log = True` (every document) | T3, T12 |
| M3 | `_ENTRY_LINE_RE = re.compile(r"\*\*([^\s*].*?)\*\*")` -> `r"\*\*(.*?)\*\*"` (a space or star may follow) | T2 |
| M4 | `_ENTRY_LINE_RE.match(line)` -> `_ENTRY_LINE_RE.search(line)` (not anchored at column 0: every `- **` bullet becomes a section) | T1, T2, T5, T7 to T11, T13, T14, T15 |
| M5 | `"name": entry.group(1).strip(),` -> `"name": line,` | T1, T2, T14 |
| M6 | `"classes": [s["name"] for s in sections if not s.get("entry")],` -> `[s["name"] for s in sections]` | T4, T14 |
| M7 | the `"entry": True,` line removed | T1, T4, T14 |
| M8 | `full_text = self.read_source(file_path) if meta.get("entry_log") else ""` -> `if False else ""` (names alone) | T5, T8, T9, T10, T11, T13, T15 |
| M9 | `score = sum((kw in name_lower) + (kw in text_lower) for kw in keywords)` -> `sum((kw in text_lower) for kw in keywords)` (the name not counted; heading documents lose their score) | T3, T9, T10, T11, T12, T13, T15 |
| M10 | `trimmed = (kw.lower().strip(_KEYWORD_PUNCTUATION) ...)` -> `(kw.strip(_KEYWORD_PUNCTUATION) ...)` (no lower-casing) | T11 |
| M11 | same line -> `(kw.lower() for kw in keywords)` (no trimming) | T11 |
| M12 | `words = dict.fromkeys(kw for kw in trimmed if len(kw) > 1 and kw not in _STOP_WORDS)` -> drop `and kw not in _STOP_WORDS` | T5, T6, T12, T15 |
| M13 | same line -> drop `len(kw) > 1 and` | T6 (`["e"]`) |
| M14 | same two lines -> `words = [kw for kw in trimmed if ...]` and `return words[:_MAX_SECTION_KEYWORDS]` (repeats kept) | T13 |
| M15 | `return list(words)[:_MAX_SECTION_KEYWORDS]` -> `[:33]`, `[:31]`, or no slice (three mutants) | T13 (each) |
| M16 | `ends = [sec["line"] - 1 for sec in sections[1:]] + [len(file_lines)]` -> `+ [0]` (the last section has no text) | T8 (`overlay`) |
| M17 | `file_lines[sec["line"] - 1:end]` -> `file_lines[sec["line"]:end]` (a section's text starts a line late) | T9, T10, T11, T13 |
| M18 | `scored.sort(key=lambda t: -t[0])` (unchanged base line) -> `key=lambda t: (-t[0], -t[1]["line"])` (equal scores, newest last) | T5, T15 |
| M19 | `keywords = _section_keywords(keywords)` -> `keywords = list(keywords)` (raw words) | T5, T6, T7, T11, T12, T13, T15 |
| M20 | the whole REPLACE set reverted to the base's SEARCH text (the defect) | T1, T2, T5 to T15 |

Survivors by design (equivalent or unpinned): `full_text = full_text or self.read_source(file_path)` -> `full_text = self.read_source(file_path)` (the same text read a second time); `entry.group(1).strip()` -> `entry.group(1)` (no lead-in of the real file, and none of the fixtures, has whitespace inside its markers; the `.strip()` is for a hand-written line); the exact punctuation set beyond the six characters T11 uses (a mutant that drops `'` or the backtick survives); the wording of comments and docstrings; moving the `entry_log` branch before the heading branch (a heading line cannot start `**`).

## 8. What This Does NOT Change

- `ArchitectAgent` and `IntrospectionAgent`: no caller, keyword or `max_lines` changes (`architect.py:511-543`, `introspect.py:875-962`); the `DECISIONS.md` tail read (`architect.py:536-543`) stays (section 13).
- `CodebaseIndex.query()`, `read_source()`, `find_callers()`, `find_tests_for()`, `build()` and the layer, import and agent maps; `_PROJECT_DOCS`; `_STOP_WORDS` (reused, not copied); the three inline copies of the stop-word filter in `query()` and `introspect.py` (section 13).
- Every document other than `PROGRESS.md`: its sections, its `classes`, its scoring on names; `scripts/gen_ad_ledger.py` and the shape of every PROGRESS.md and DECISIONS.md line; `docs/development/architecture-baseline.yaml`; `tests/test_codebase_index.py` and every other existing test; `tests/fixtures/file_durations.json` (a test file missing from it is estimated from its test count, `tests/fixtures/duration_scheduler.py:95-96`).
- No config field, flag, event, route, UI file, schema or dependency (`pyproject.toml`, `uv.lock` and `THIRD_PARTY_LICENSES.md` do not change); the live data directory is not read or written.

## 9. Acceptance Criteria

- Red first: with only P-T-1 applied, T1, T2 and T5 to T15 fail and T3 and T4 pass. Then P-CI-1 to P-CI-7 are applied and everything is green.
- The focused check is green; M1 to M20 are killed (or a survivor is argued, section 7).
- `CodebaseIndex` keeps 23 direct methods; `scripts/check_architecture_principles.py --check` passes with no new row and no changed row (the frozen row's triggers `lines` and `methods` still hold).
- Every document other than `PROGRESS.md` indexes to the same sections and `classes` as the base (T3; section 13's measurement).
- The tracker commit leaves `scripts/gen_ad_ledger.py --check` green.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
- **License posture:** no new dependency. `re` is the standard library; the new test imports the standard library, `pytest` and `probos` modules already used by `tests/test_architect_agent.py`; `pyproject.toml`, `uv.lock` and `THIRD_PARTY_LICENSES.md` do not change.

## 10. Verified Against Codebase (2026-12-12, base `b57877af`; line numbers are the base's)

```
src/probos/cognitive/codebase_index.py (blob 10d8dd4e2c8c; 759 lines; i/lf w/crlf)
  8-15: imports (annotations, ast, inspect, logging, os, Path, Any); no `re`; 31-44: _STOP_WORDS; 62-72: _PROJECT_DOCS (eight documents)
  75-76: _TESTS_DIR, _MAX_TESTS_PER_FILE; 79: _suite_root; 99: _list_test_files; 140: class CodebaseIndex (23 direct methods; span 620 = 140-759)
  161: build; 191-196: for doc_rel in _PROJECT_DOCS: _analyze_doc(doc_path, doc_rel) -> _file_tree["docs:" + doc_rel]
  243: query; 245-250: keyword filter (stop words, len > 1); 255-259: classes read (cls_names_lower)
  328: read_source; 340-346: the docs: branch; 387-442: read_doc_sections; 398-405: early returns; 409-411: scoring (410 the score line)
  413: scored.sort(key=lambda t: -t[0]); 415-417: the fallback; 419-433: ranges; 423: full_text = self.read_source(file_path); 438-442: truncation and join
  444: find_callers; 473: find_tests_for; 582-609: _analyze_doc; 596-603: title and headings; 604-609: the returned dict
src/probos/cognitive/architect.py (blob eca38e1f91d1)
  511-519: Roadmap Context (read_doc_sections, max_lines=100); 524-532: Progress Context (max_lines=50); 533-534: except Exception, logger.debug
  536-543: DECISIONS.md read_source, last 40 lines; 547: obs["codebase_context"]; 560-566: _build_user_message; 400-401, 418-419: meta.get("classes")
src/probos/agents/introspect.py (blob 409c3e0c6847)
  875-883: _STOP_WORDS import and query_keywords (search_knowledge); 889-890: docs: -> read_doc_sections; 945-949: the same for _introspect_design; 957-958: the call
src/probos/routers/design.py: 109-113: IntentMessage(intent="design_feature", params={"feature", "phase"}); src/probos/api_models.py:167-170: DesignRequest(feature: str, phase: str = "")
src/probos/cognitive/decomposer.py: 461-462: REFLECT_PAYLOAD_BUDGET = 12000; 739-750: doc_snippets clipped to 1500 each
src/probos/cognitive/cognitive_agent.py:13352: "codebase_context" in _CACHE_KEY_FIELDS; src/probos/config.py:769-770: decision_cache_enabled default False
src/probos/startup/agent_fleet.py:333-334: CodebaseIndex(source_root=...).build(); src/probos/runtime.py:3030: self.codebase_index = fleet.codebase_index
tests/test_codebase_index.py (blob 658b2f5fb470): 115-207 TestProjectDocs; 209-282 TestSectionTargetedReading; 231-243 section structure; 245-282 four reader tests
tests/fixtures/codebase_index_memo.py: 56-57 _digest; 60-78 build_inputs_fingerprint (_PROJECT_DOCS at 71-74); 92-110 _direct_dependencies; 116-169 _BuildEnvironment; 172-211 the memo
tests/test_ad1270f_codebase_index_memo.py:160-166: the subset assertion on derived dependency pairs
tests/test_bf880_codebase_index_test_discovery.py:80-86: find_tests_for("cognitive/codebase_index.py")[0] == "tests/test_codebase_index.py"
tests/test_architect_agent.py: 318-361 perceive with a MagicMock(spec=CodebaseIndex) (TestPerceiveWithRuntime); 449-485 _make_mock_index, _make_agent, _make_intent; the construction ArchitectAgent(agent_id=, llm_client=, runtime=)
scripts/check_architecture_principles.py: 187-188: SRP_MAX_BODY_LINES 500, SRP_MAX_DIRECT_METHODS 15; 557-571: srp-size; 937-943: TRIGGER DRIFT
docs/development/architecture-baseline.yaml: 374-380: ArchitectAgent row (lines); 415-422: CodebaseIndex row (triggers lines, methods)
scripts/gen_ad_ledger.py: 113: _TOKEN_RE; 122: _LEADING_MARKUP_RE; 187-231: parse_entry_lines; 249-278: parse_local_authorities (PROGRESS.md and DECISIONS.md plus era files)
docs/development/engineering-principles.md: 13-26 Additional Engineering Principles (Fail Fast 16-23, DRY 25); 36-57 Testing Standards (mutation 41-47; focused command 48)
PROGRESS.md (blob 37d1077d94d9; 1,898,358 bytes; 2,442 lines): 1 title; 3 BF-1051; 10 AD-1312 slice 1a; 22 AD-1375 S1; 2379/2381/2413/2422/2428 the five headings
DECISIONS.md (blob dddd7f90f234; 14,772 lines): 11 "## Era V"; 13 BF-1051 (newest); last headings 14695, 14712, 14726 (2026-10-08 to 10-12)
pyproject.toml: 9 requires-python >=3.12; no ruff, flake8 or mypy section; no lint step in .github/workflows
87b6e05c6: the BF-1048 tracker commit: DECISIONS.md, PROGRESS.md, docs/development/ad-ledger-snapshot.json, docs/development/open-ads-report.md
```

## 11. Absence Verified (2026-12-12)

Every search below was run over the base worktree (`b57877af`, clean) and covers the paths named.

| # | Claim | Search (scope) | Found | Holds |
|---|---|---|---|---|
| A1 | The callers of `read_doc_sections` are the ones listed | `git grep -n read_doc_sections` over the whole tracked tree | `architect.py:515, 528`; `introspect.py:890, 958`; the definition; tests `test_architect_agent.py:332, 455, 665, 702, 741`, `test_codebase_index.py:245-279`, `test_introspect_design.py:197-226`; prose in `decisions-era-3-product.md`, `progress-era-3-product.md`, `docs/development/architecture-reference.md:195`, `docs/development/roadmap-era-5-completed.md:178`, four prompts under `prompts/archive/`. Nothing in `scripts`, `config`, `.github`, `ui` | yes |
| A2 | Nothing but the reader (and one test) reads a document's `sections` metadata | `["sections"]`, `['sections']`, `"sections"` over `src tests scripts` | `codebase_index.py:402, 587, 607`; the other hits are different structures (`builder.py:2246, 2272` an LLM reply, `context_manifest.py:386`, `peer_observation_training.py:85, 109`, `routers/config.py:241`, and their tests); `tests/test_codebase_index.py:234` reads it (a temporary document) | yes |
| A3 | Only `query()`, `architect.py` and two tests read a document's `classes` | `\["classes"\]` and `get("classes"` over `src tests scripts` | `codebase_index.py:259, 552`; `architect.py:401, 419`; `test_codebase_index.py:166-167`; `test_ad1270f_codebase_index_memo.py:73-95` (a source file's); `scripts/check_dormant_classes.py:272` (a different JSON document) | yes |
| A4 | No test or script asserts on the text of `codebase_index.py` by name; generic scanners that walk every module read it | `codebase_index\.py`, `cognitive/codebase_index`, `"codebase_index"` over `tests scripts config .github` and the tracked yaml and json; the readers of every module's text or bytes in `tests/fixtures` and `scripts` (`read_text` of a module's `__file__`, `src_sources()`, `rglob("*.py")` over `src/probos`) | `tests/test_bf880_...:80-86, 262-266` (the path as a `find_tests_for` argument), `tests/fixtures/file_durations.json:1241`, `architecture-baseline.yaml:415`, `prompts/wave-plan.yaml:4551`; examples of the generic scanners, not a complete list: `tests/fixtures/codebase_index_memo.py:100` (the module once, for its direct imports), `src_sources()` at `tests/fixtures/ad1346_effect_census.py:252-254` (every module under `src/probos`, used by the AD-1346 censuses), `tests/fixtures/ad1343_seam_census.py:112` and `scripts/check_architecture_principles.py:397` | yes (corrected in review rounds 1 and 2: the first reading said no test or script reads the text, and the second named two readers as if they were all) |
| A5 | The censuses count nothing the blocks add | the module docstrings of `tests/fixtures/ad1343_seam_census.py`, `ad1346_effect_census.py`, `ad1346_store_census.py` (model calls, subprocess launches, egress, SQL write statements); the blocks searched for `.complete(`, `subprocess`, `socket`, `INSERT`, `UPDATE`, `DELETE` | none in the blocks | yes |
| A6 | BF-1049 is free | `git log --all --format=%s` for `BF-1049`; `git ls-files 'prompts/bf-10*'` and `git log --all --name-only -- 'prompts/bf-1049*' 'prompts/bf-105*'`; `git grep -n 'BF-1049'` over the tracked tree excluding `logs`; `git branch -a --list '*1049*'`; the pinned `open-issues.json` | no subject; highest tracked prompt `bf-1048`, and `bf-1050` on a ref (the change in review); the only text hit is a search string in `prompts/bf-1030-s3b-stall-test-dump-phase.md:426`; no branch; the snapshot stops at #2119. The highest BF subject is BF-1051 (merged). **Not run:** `gh`, so issue titles of all states were not re-enumerated; the number is the one #2127 carries | partly (the allocation stands) |
| A7 | No roadmap row for a repaired bug | `BF-10[0-9][0-9]` in `docs/development/roadmap.md` | none | yes |
| A8 | #2127's body has no task list | `^\s*[-*] \[[ xX]\]` over `logs/architect/inputs/issue-2127-body.md` | 0 matches (the body ends `Refs #1366.`) | yes |
| A9 | The new identifiers are free | whole-word `_ENTRY_LOG_DOCS`, `_ENTRY_LINE_RE`, `_KEYWORD_PUNCTUATION`, `_MAX_SECTION_KEYWORDS`, `_section_keywords`, `_section_texts`, `entry_log` over the tracked tree excluding `logs`; `Test-Path` of `tests/test_bf1049_progress_entry_sections.py` and `prompts/bf-1049-progress-entry-sections.md` | no hit; neither path exists | yes |
| A10 | No unmerged ref touches this change's code files; the HXI lane builds no backend | `git log --branches --remotes --not b57877af -- src/probos/cognitive/codebase_index.py tests/test_codebase_index.py src/probos/cognitive/architect.py src/probos/agents/introspect.py`; `git diff --name-only b57877af...feat/ad-1312-s1b-20261212` | the log prints nothing (local refs as fetched, not re-fetched); the lane diff is 22 files, all under `ui/` plus `prompts/ad-1312-s1b-the-records-say-what-they-do-not-know.md` | yes |
| A11 | No other registered document has the entry shape | `rg -c` of `^(##\|###) `, `^\*\*`, `^\*\*(AD\|BF)-` over the eight registered documents (section 4's table) | only `PROGRESS.md`: 774 AD/BF bold lines against 5 headings; the next is `DECISIONS.md` with 108 against 986 | yes |
| A12 | No AD or BF number in the registered documents has five digits, so a full number is exact under substring matching (D10) | `rg -o '\b(AD\|BF)-[0-9]{5,}'` over each of the eight registered documents; the longest `(AD\|BF)-[0-9]+` in `PROGRESS.md` and `DECISIONS.md` | 0 matches in each of the eight; the longest number has 4 digits (the generator's own pattern allows 1 to 5, `gen_ad_ledger.py:113`) | yes |
| A13 | The stop-word filter exists in three inline copies, and `_STOP_WORDS` is imported by `introspect.py` only | `_STOP_WORDS` over `src tests` | `codebase_index.py:32, 248`; `introspect.py:875, 882, 945, 948`; the other `_STOP_WORDS` names are different sets in `episodic_mock.py`, `gap_predictor.py`, `knowledge/embeddings.py`, `memory_probes.py`, `referent_gate.py` | yes |
| A14 | No lint gate constrains line length beyond the file's own style | `line-length`, `[tool.ruff`, `ruff`, `flake8`, `mypy` over `pyproject.toml` and `.github/workflows`; the longest line of `codebase_index.py` | no hit; the longest line is 118 characters | yes |
| A15 | `_analyze_doc` is named in one test only, and no test pins a section count or a `classes` list of a real document | `git grep -n _analyze_doc` over the tracked tree; `docs:(PROGRESS\|DECISIONS\|progress\|docs/\|decisions)`, `["sections"]` and `["classes"]` over `tests` (A2, A3) | in `tests`: `test_codebase_index.py:231-232` (a test name and its docstring); `docs:PROGRESS.md` only at `test_ad1270f_codebase_index_memo.py:252` (a fingerprint key) and in the temporary fixtures of `test_codebase_index.py`; the `classes` hits in the memo test are a source file's | yes |
| A16 | Nothing on the path from `perceive()` to the prompt truncates `codebase_context` | `codebase_context` over `src`; `truncat`, `max_prompt`, `MAX_PROMPT`, `context_window`, `prompt[:`, `len(prompt)`, `max_input` over `src/probos/cognitive/llm_client.py` | `architect.py:547` (the join), `:560, 566` (the prompt), `cognitive_agent.py:13352` (the cache-key allowlist); no hit in `llm_client.py`. A provider's own limit is **not verified** | yes (in the code searched) |

## 12. Check again at build time

- **In-memory oracle** (run during this consult, section 13): the seven production blocks were read from this file in text mode and applied in order to the LF-normalised base; each SEARCH matched exactly once; the result parses (759 lines become 821); the test file parses and defines the fifteen functions of section 5; every block is ASCII and no line of the patched module exceeds the file's longest (118 characters) or of the test file 120; no import is unused in the new test file; no block text contains a model call, subprocess, socket or SQL write; the base file text had no `re` import; every label matches the oracle's pattern (`P-CI-1` to `P-CI-7`, `P-T-1`). A mirror of the tests' assertions evaluated on the patched module passes T1 to T15, and on the base passes T3 and T4 only (section 7). **No test, gate, generator or `gh` was run.** Whoever builds this repeats the oracle on the tree they build on.
- **Base blobs:** `git rev-parse b57877af:src/probos/cognitive/codebase_index.py` should print `10d8dd4e2c8c...`; `tests/test_codebase_index.py` `658b2f5fb470...`. If the first differs, re-run the uniqueness of the seven SEARCH blocks and the class measurement (23 methods) before building.
- **#2129 (batch 7)** changes `src/probos/acm.py`, `tests/test_acm.py`, a new test, its prompt and the four tracker files. Only the tracker files are shared. Build this tracker commit after it merges, put the entries at the top of each log, regenerate the ledger pair with `scripts/gen_ad_ledger.py` (never hand-merge), and run `scripts/gen_ad_ledger.py --check`.
- **The HXI lane** (`feat/ad-1312-s1b-20261212`) touches `ui/` and one prompt (A10): none of this change's files; the shared files are the tracker files only. A UI or route change cannot touch `codebase_index.py`.
- **Phantom-API pre-check:** it will flag the names this change adds, each said to be added in its block: `_ENTRY_LOG_DOCS`, `_ENTRY_LINE_RE`, `_KEYWORD_PUNCTUATION`, `_MAX_SECTION_KEYWORDS`, `_section_keywords`, `_section_texts`, the dict keys `entry` and `entry_log`; and in the test file the test-local names `_REPO_PROGRESS`, `_REQUEST`, `_NEWEST`, `_MIDDLE`, `_OLDER`, `_OLDEST`, `_ARCHIVED`, `_COMMERCIAL`, `_LANDED`, `_NET_NEW`, `_OPEN`, `_CLOSING`, `_E1` to `_E4`, `_ARCHIVE`, `_COMMERCIAL_SECTION`, `_LANDED_SECTION`, `_NET_NEW_SECTION`, `_OPEN_SECTION`, `_CLOSING_SECTION`, `_PROGRESS`, `_MEDICAL`, `_SECURITY`, `_DECISIONS`, `_SHAPES`, `_CREW_STRUCTURE`, `_ROADMAP`, `_text`, `_line`, `_project`, `_read`.
- **Size and method limits:** `CodebaseIndex` must still have 23 direct methods. It is over both limits already and frozen (`architecture-baseline.yaml:415-422`); if anything has added or removed a method since the base, re-run `scripts/check_architecture_principles.py --check` and read the trigger set.
- **If PROGRESS.md has a line starting `**` that does not match the rule** (T14 fails with its message), do not weaken T14: either the line is malformed (fix it) or the rule needs a case (a design decision).
- **If PROGRESS.md is rotated into era files again,** T14's premise (at least one entry) holds while the file keeps one entry, whatever the count. If it keeps none, the canary's subject moved: register the file that holds the entries in `_ENTRY_LOG_DOCS` and point T14 at it (a design decision, not a weakening).

## 13. Prior Art and Blind Spots

**Measurements behind this contract** (a throwaway stdlib script run by this consult; it loaded the base `codebase_index.py` text and this contract's blocks applied in memory, and called `_analyze_doc` and `read_doc_sections` on the real files at the base; nothing was written and no test was run; it is a model of the change, and the Builder's tests are the evidence of the build):

- Real PROGRESS.md, `max_lines=50`: sections 5 (base) and 848 (843 entries plus the 5 headings); `classes` 5 in both. The 23-word request: base `### What landed (this era)` first (3,143 chars, no entry); design: AD-1312 slice 1a first, then AD-1347 S1, BF-982, AD-1270 slice 4c, AD-1347 S2 and S3, AD-930 (50 lines, 55,504 chars). By lead-in, the entry holds 2 of the 16 words, BF-982 3; by text the entry holds 14, the next entry 9 (`Wave 167 in flight`, 24 lines), the next 8. The AD-1375 S1 request (in words; the consult's text was not kept): AD-1375 S1 first, then BF-1018, BF-984, BF-932, AD-1270b, AD-1179 (50 lines, 35,960 chars). `ad-1375`: AD-1375 S1 alone (6 lines, 1,691). `bf-1048`: BF-1048 alone (7 lines, 2,868). `crewtruth`: AD-1312 slice 1a alone (12 lines, 7,820). An absent word, stop words only, an empty list: the first 50 lines (23,624 chars). A request about the full dream's events: BF-1051 first.
- The seven other registered documents: `_analyze_doc`'s output under the design equals the base's except for `entry_log: False` (7 of 7). PROGRESS.md's heading subset equals the base's five sections.
- Tail sections under the design (D8): `What landed (this era)` lines 2381-2410 (base 2381-2412) and `Net new tests this era:` 2411-2412; `Ordinary implementation -- 2026-09-18` 2428-2429 (base 2428-2442) and seven AD-1200 sections at 2430-2442; thirteen sections from line 2379 where the base has five.
- The Roadmap Context for four sample requests (real roadmap.md, `max_lines=100`), base -> design: the 23-word request opened at `### Chain of Command` (100 lines, 8,823 chars) -> `## Crew Structure` then `### Capability Tiers (Crew, ...)` (61 lines, 4,579); a status-panel request opened at `### The Federation` -> `## Build Phases`; the AD-1375 words and a Ward Room digest request opened at a heading chosen by noise -> the first 100 lines (nothing in a heading's name matches).
- Cost, from the code (not timed): `_analyze_doc` gains one `_ENTRY_LINE_RE.match` for each of the 2,436 lines of PROGRESS.md that are neither the title nor a heading (1,593 fail at the first character; 843 match) and 843 more dicts (names 127,629 characters in all, 20 to 698 each, median 133). A read of an entry log reads the file once for scoring (1,898,358 bytes), builds 848 lower-cased texts (1,887,736 characters, the file's size again) and searches each distinct word (at most 32) in each: at most about 60 million characters scanned. When nothing matches it reads the file a second time for the fallback. A read of any other document does what it did.

**Prior art.** External prior art: skipped; an in-repo reader against an in-repo file. Internal sources applied: AD-300's design of `read_doc_sections` (`prompts/archive/codebase-section-read.md`; `decisions-era-3-product.md:512`), the stop-word filter of `query()` and of both `introspect` callers, the AD-1270f memo's identity checks, BF-880's `read_source` path rules (untouched), `gen_ad_ledger.py`'s own reading of the same lines.

**Same-class check (readers that miss the newest entries):**

- `architect.py:536-543` reads the last 40 lines of `DECISIONS.md` under "Recent Decisions". That file's newest entries are at its top (line 13 is BF-1051, 2026-12-12) and its last headings are AD-1320, AD-1321 and AD-1240 (lines 14695, 14712, 14726; 2026-10-08 to 10-12), so the 40 lines it reads are about two months old. It uses `read_source`, not the section reader, and is not changed here. Record it on #2127 and file or fold it under the wave's policy; it needs a decision (read the head, or the newest N headings).
- The stop-word filter now exists in four places (`query()`, both `introspect` sites, and `_section_keywords`). The three older copies lack the trimming, the repeat rule and the cap; moving them onto the helper would change `query()`'s ranking and introspect's keywords, so it is not done here.

**What discards a correct result** (the inverse of section 1's list of ways the entry is missed): the output is cut at `max_lines`, so a request that matches many entries returns the best few whole and the next one cut; `architect.py:533-534` swallows any exception of the Progress read at debug level, so a failure in the new code would silently drop the context (the reader reads and slices; it raises only if `read_source` does); a stale offset (below); an entry whose bold line has no closing `**` is not an entry and joins the previous section (T14 reports it).

**Blind spots, recorded and deferred:**

- **Offsets are fixed at boot.** `_analyze_doc` records line numbers when the index is built; `read_doc_sections` slices the file as it is when it is read. Every tracker commit inserts an entry at the top of PROGRESS.md, so an edit made while a vessel runs shifts every entry section by the lines inserted until the next restart: a read then returns text that starts mid-entry. The base has the same property for the headings of every document; with PROGRESS.md's five headings in its last 64 lines the exposure was small, and with 843 entry sections in a file that grows at its top it is not. The fallback reads the live file and stays right. Not repaired (a read-time check that a section's first line still has its marker is the repair; it needs a decision on what to do when it fails).
- **No character bound.** `max_lines` bounds lines, not characters; sizes in section 4. A character budget is a parameter and a caller change.
- **Substring matching** matches a word inside longer words and a number inside a longer number (D10); a bias toward long entries (they hold more distinct words); and a short word that is not a stop word (`ad`, `id`, `ui`) is a substring of many entries. None is a failure; all lower the ranking's precision.
- **The older bold paragraphs** (`**AD-1192 R2 projection repair, #1129.** ...`) have short names; they are reached by their number, date or the words of their head, and by text.
- **Heading sections that contain bold lines** shrink (D8): reaching `Ordinary implementation -- 2026-09-18` by name returns two lines now.
- **Not measured:** time, memory, the deep tier's context window, any live vessel.
- **Read beyond the named sections:** `engineering-principles.md:1-64` (the SOLID, Additional, Coding, Testing and Type sections, contiguous with the named range).

## 14. Rollout

**Tracking**, with the number BF-1049, in a separate tracker commit built after #2129 merges (the precedent is `87b6e05c6`: `PROGRESS.md`, `DECISIONS.md` and the generated ledger pair; there is no roadmap row, A7). Put each entry at the top of its log at build time (PROGRESS.md directly under `# ProbOS Progress`; DECISIONS.md directly under `## Era V -- Civilization (Phases 31-36)`), then run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`; commit whatever the generator writes. The PROGRESS.md entry is the shape this change indexes: one bold line at column 0 with bullets under it, and T14 reads it.

PROGRESS.md entry:
```
**BF-1049 (2026-12-12), #2127 -- a design request reaches the PROGRESS.md entries it describes: each bold entry line is a section, an entry log is scored on its text as well as its headline, and a request's stop words name no section.**
- **Cause.** `CodebaseIndex.read_doc_sections` built a document's sections from its `##` and `###` lines, and PROGRESS.md records every change as one bold line under five era headings, so no entry was a section. It scored a heading's name against the request's words with a substring test, so "a", "by" and "in" matched every heading. A design request in words therefore got a tail section (an era table) in place of the entries, and only a request that matched no heading reached the newest entries, through the fallback to the first lines. Found by the document review of AD-1312 slice 1a (#1366); reproduced on `fa3f8430b` (#2127).
- **Change.** In PROGRESS.md only (`_ENTRY_LOG_DOCS`), a line that starts with `**` at column 0 starts a section named by its bold lead-in, and every section there is scored on its name and its text, one point per request word for each. For every document a request's words are lower-cased, trimmed of surrounding punctuation and stripped of stop words, single characters and repeats, at most 32 of them (`query()` and both `introspect` callers already dropped the first two kinds). Matches come back best first, newest first among equals; a request that matches nothing reads the first `max_lines` lines, which are the newest entries. Entries stay out of `classes`, so `query()` ranks documents as before. No config, no flag, no UI.
- **The crew sees.** After the next restart the Architect's Progress Context for a design request is the entries that name or describe its words (50 lines at most, best match first), or the newest entries when none does, and its Roadmap Context is chosen by the same words, so a request no longer opens the roadmap at a section picked by its short words. `introspect`'s document search reads PROGRESS.md the same way (200 lines at most). A request that matches many entries makes the context larger than before: up to about 55,000 characters in the cases measured.
- **Recorded, not done.** Section offsets are fixed at boot, so an edit to PROGRESS.md while the vessel runs shifts every entry until the next restart; `perceive()` reads the last 40 lines of DECISIONS.md as its recent decisions and that file's newest entries are at its top; a keyword that ends in digits also matches longer numbers; the context has no character bound.
- Tests `tests/test_bf1049_progress_entry_sections.py` (15). Contract `prompts/bf-1049-progress-entry-sections.md`.
```

DECISIONS.md entry:
```
### BF-1049 -- a bold entry line of PROGRESS.md is a section, an entry log is scored on its text, and a request's stop words name no section (2026-12-12, #2127)

- **Which documents.** `PROGRESS.md` only, by a registered constant (`_ENTRY_LOG_DOCS`), not by shape and not for every document. In `DECISIONS.md`, the roadmap and the era archives a bold line at column 0 is a field label inside a heading's section (`**Date:**`, `**Decision.**`: 3,599 lines start `**` in `DECISIONS.md` against 986 headings), and turning those into sections would reduce every heading's section to its heading line. Rejected: every document; a shape test, which would make what a request reads depend on a ratio.
- **What an entry is, and how it is matched.** A line that starts with `**` at column 0, then a character that is neither a space nor `*`, and has a closing `**`; its name is the lead-in between the markers, and the rest of the line and the bullets under it are its text. In an entry log every section is scored on its name and its text, one point per request word for each. Chosen because a request describes what an entry holds and the headline is a one-line summary: on the real file the entry the issue's request describes holds 14 of the request's 16 meaningful words in its text and 2 in its headline, so matching names alone left the issue's first reproduction unfixed. The name counts again so that the entry headed by a number outranks the entries that mention it. Rejected: names only; the text alone; content scoring for every document (`DECISIONS.md` is 4.1 MB, and heading documents are scored on names by design).
- **Which words.** For every document the reader lower-cases a request's words, trims surrounding punctuation, and drops stop words, single characters and repeats (`_STOP_WORDS`, as `query()` and both `introspect` callers already did), at most 32 of them, because an entry log is scanned for each word and a design request has no length limit. So the Architect's Roadmap Context also stops opening at the section whose name holds the most "a"s.
- **Kept.** `classes` lists headings only, so entries never enter `query()`'s ranking; the order (best first, then document order, newest first for PROGRESS.md), `max_lines` and the fallback are unchanged; no new method on `CodebaseIndex`. A bold line inside a heading's region now starts its own section, as a `###` already ends a `##`: two heading sections of the real file get shorter.
- **Recorded, not repaired.** Offsets are fixed at build, and PROGRESS.md gets entries at its top, so a read after an edit made while the vessel runs is offset until the next restart; the context has no character bound; `perceive()` reads the wrong end of DECISIONS.md.
```

**The PR:** title `#2127: a design request reaches the PROGRESS.md entries it describes`; body `Refs #2127` (no closing keyword: the orchestrator marks the issue completed after the merge), the "proves" and "does not prove" paragraph below, and the focused and gate receipts. The PR carries `Refs #2127` only.

**After the merge:**
- #2127 has no checklist line to tick (A8): the orchestrator marks it completed with a comment that records, in this order: the premise corrections (section 1's table), the design finding (names alone do not fix the first reproduction; the entry holds 14 of 16 words in its text and 2 in its headline), what the PR proves and does not (below), and the three recorded siblings (the `DECISIONS.md` tail read, offsets fixed at boot, no character bound).
- Tell the Captain that a design request now carries a larger Progress Context in the cases measured (section 4).

**What the PR proves:** that, over a real `build()` of a PROGRESS.md-shaped document, a bold line is a section, an entry is reached by its text, its headline, its number or a word of its bullets, a request's stop words, single characters, repeats, case and punctuation do not change what is found, the other documents' sections and `classes` and `query()`'s ranking are unchanged, and the Architect's `perceive()` puts the entries a request describes in its Progress Context; and, for the repository's own PROGRESS.md at the time of the build, that every bold line is read as an entry. **What it does not prove:** that any running vessel shows it (nothing is deployed before the Captain's restart; no live data was read); what a deep-tier model does with the larger context or whether its window holds it; the time or memory of a read; that an edit made while a vessel runs leaves the sections right (it does not, section 13).

**Live check (Q4), after the Captain's next restart.** The index is built at boot (`startup/agent_fleet.py:333-334`), so a restarted vessel runs this code. The Progress Context is not exposed by a route, so the check runs the reader on the checkout the vessel runs from, in a separate process (read-only; it builds the index once, as a boot does; it reads no live data). From that checkout's project root, with the interpreter the vessel uses (`<the vessel's python>`; the path is the Captain's, not verified here):
```
<the vessel's python> -c "from pathlib import Path; from probos.cognitive.codebase_index import CodebaseIndex; i = CodebaseIndex(Path('src/probos')); i.build(); r = 'a searchable crew roster that finds a collaborator by name, post, department, rank and open work, and shows availability unknown instead of offline'; t = i.read_doc_sections('docs:PROGRESS.md', r.lower().split(), max_lines=50); print(t.splitlines()[0][:90]); print(len(t.splitlines()), len(t))"
```
Expected on the checkout of this change's merge: a first line that starts `**AD-1312 slice 1a (2026-12-07), #1366 -- find a collaborator`, then `50` and a few tens of thousands of characters (55,504 on the base's file; a newer entry that matches more of the words would come first, and the count moves as PROGRESS.md grows). On the base the same command prints `### What landed (this era)` and `50 3143`. The same command with `'zzqqxx'` in place of the request prints a first line of `# ProbOS Progress` (the top of the file). To see the vessel's own Architect use it, submit a design request about a recent change by its words or number (HXI, or `POST /api/design/submit` with `{"feature": "...", "phase": ""}`) and read the proposal's rationale: it is model output, so it is a smoke test and not a pass or fail.

**What could go wrong:**
1. **Indexing a 1.9 MB document with 843 more sections.** One regex match for each of the 2,436 non-heading lines and 843 more dicts (127,629 characters of names) at boot; the memo's deep copy per test boot copies the dicts and shares the strings. Not timed. A boot is unaffected in kind.
2. **A larger prompt.** The line bound is unchanged, the character count is not: 55,504 against 3,143 characters for the 23-word request, 35,960 for the AD-1375 words (the consult's figure); the file's worst 50 consecutive lines are 99,341 characters and the 50 longest lines sum to 246,797. Nothing in `perceive()` truncates it (A16), and the Architect's context already holds the whole file tree and the source of up to twelve files within 2,000 lines (`architect.py:319, 348, 354`). If the deep tier's window is close to its limit, a design request could fail at the model call (shown as "Design failed"); the repair is a character bound (section 13).
3. **A read after an edit.** Restart after pulling a PROGRESS.md change; until then entry sections are offset (section 13).
4. **A different Roadmap Context.** A request that no heading name matches now opens the roadmap at its top (the first 100 lines) instead of a heading chosen by its short words; a request whose words match a heading opens at that heading.
5. **A malformed bold line** in PROGRESS.md (no closing `**`, or `** ` with a space) joins the previous entry; T14 fails and says so.
6. **Ranking noise:** common words and two-letter words that are not stop words match many entries; the order is then by count and recency, which is a sensible default and not a defect.

**The contract must not claim:** that the running vessel shows the change before its restart; what a live Architect proposal looks like; the current content or length of the live PROGRESS.md; any time or memory figure; the deep tier's context limit; that the live check above shows the vessel's own process (it shows the code on the checkout).
