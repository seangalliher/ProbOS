# BF-1015 S3 (#1904 slice 3 of 3): an agent asked to read a long web page reads every section in one turn, stops at a stated point, and says it read summaries

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (b1015s3ro), saved by the orchestrator
**Status:** Ready to build. **Base:** BF-1015 S2's candidate head `d186da29` (S2 is in review; this branch is stacked on it, and the two slices are one batch under the orchestrator's batching rule). **Amended by:** the orchestrator, 2026-12-06: the contract was drafted on main `a59f5781` (S1 merged as PR #2062, tree `949cd798`) for a build after S2 merges; see "Re-verified on the S2 candidate head" at the end. S2 does not touch `web_agents.py`. S2 does touch `agentic_dispatch.py` (an import and one context key, away from the site S3 edits), so S3's `agentic_dispatch.py` citations are listed in their own block under Verified Against Codebase; their line numbers are one higher after S2's import at `:95`.
**Number:** a slice of BF-1015. No new number is allocated.
**Dependencies:** BF-889 (paged `read_page`), AD-1208 (tier-1 steps not counted while a DM turn is armed). Neither is changed.
**Estimated tests:** 13 test functions (14 cases; 11 and 12 at round 0) in `tests/test_bf1015_s3_finish_paged_read.py`. One existing pin test is edited.

---

## 1. Problem

Ezri's thread shows the same pattern three times (2026-10-30, 11-04 and 11-28). She read section 1 of a long page, said how much she had not read, and stopped. Once, when told "you can read the rest", she called `read_page` at offsets 8,000, 16,000 and 24,000 in one turn. Paging works (BF-889). The problem is that nothing tells the agent when to keep reading:

- **The tool description says how to continue, not when.** `_MESH_TOOL_SPECS` `read_page` (`cognitive/agentic_dispatch.py:2012-2033`; description at `:2016`): "...calling read_page again with that offset reads the next section." `register_mesh_intent_tools` passes it to the model unchanged (`:2070-2082`).
- **The header says the same.**
  - `_SECTION_HEADER_MORE` (`agents/utility/web_agents.py:139-143`): "More follows: call read_page again with the same url and offset={end} to read the next section."
  - `_SECTION_HEADER_END` (`:144-147`) and `_SECTION_HEADER_END_FETCH_CUT` (`:148-152`).
  - `_section_header` picks one of them (`:206-215`). `_read_section` stores the header (`:720-722`). `act` puts it ahead of the summary (`:390-391`).
- **Each section is a summary, not the text.** `PageReaderAgent` declares `requires_reflect=True` (`:662`) and summarises every section. Nothing tells the agent to say so when it reports on a page (Fix 5).
- **AD-1208's accounting allows a whole read.**
  - `read_page` is in `PARALLEL_SAFE_TOOL_IDS` (`cognitive/swe_harness/agentic_loop.py:157-165`), so it is tier 1 (`:738-750`).
  - An armed step whose every call is tier 1 is not counted (`:770-778`, `:2346-2352`). The ceiling is `max_total_iterations` (`:1717-1719`).
  - The vessel is armed: `max_iterations: 25` (`config/system.yaml:525`), `token_budget: 500000` (`:552`), `max_total_iterations: 50` (`:564`).
  - Nothing bounds how many sections of one page a turn reads, other than those two ceilings.

## 2. Solution

1. **The finish rule is stated in the description and in each "more" header.** Asked to read, review, summarise or compare the page, the agent reads on now, in this turn, to the end or to a section that says to stop. It stops sooner only when the part it has read answers the question, and then it says how far it read. It also says how far it read if `read_page` is not among its tools (the AD-869 `[MESH]` path, `cognitive/dm/reply_pipeline.py:117-119`, `:1594-1596`, which has no tool loop).
2. **A stateless stopping point every 8 sections.** A section that leaves more to read and reaches or crosses a multiple of 64,000 characters (8 x 8,000) gets a new header, `_SECTION_HEADER_STOP`. It says to read no further this turn, to say how far the read went (in sections, from summaries), and to ask whether to read on from the stated offset.
   - From offset 0, or from the offset a stop header gave, the next one is 8 sections on.
   - From another start, such as a more header's offset on a read that began unaligned, it comes within 8 sections (H3).
   - On a page the fetch limit cut, the more and stop headers count the text retrieved and say the page goes on past it (Section 10).
   - A later turn that reads on from the stated offset meets its next stopping point 8 sections later. No state is kept.
3. **Fix 5 is said in every header.** Every section header ends its facts with "Each section comes back as a summary, not as its text." The end header, the fetch-cut end header and the stop header tell the reply to say the page was read "in sections, from summaries". So does the description.
4. **No loop, executor, config or allowlist change.** AD-1208's `max_total_iterations` and `token_budget` stay the hard backstops.

**Heavier designs rejected:**
- *A per-page section counter in the loop or executor (the bound enforced in code).* It would couple AD-1208's safety loop to one tool's semantics and needs per-turn state keyed by URL. The positional stopping point needs no state, and the existing ceilings already bound a model that ignores it.
- *A standing-order line on reading.* It would be sent to every agent on every cycle. The rule belongs at the point of use (the billet principle), which is the description and the header. No standing order mentions `read_page` today (Absence Verified).
- *A config field for the bound.* The number also appears in a literal tool description (the cognitive layer does not import the agents layer). A tunable that the description cannot follow would make them drift. A module constant plus a drift test is enough. Considered, deferred.
- *Adding the rule to `read_record` (S1), or putting `read_record` in `PARALLEL_SAFE_TOOL_IDS`.* `read_record` sections are raw text, so Fix 5 does not apply to them. Its description already says "whole". No evidence shows the failure on it. The allowlist is a safety property (`agentic_loop.py:152-156`) and needs its own decision. Deferred.

## 3. Decisions

**(a) The rule and its exact text.**
- **Trigger.** Finish when the request is to read, review, summarise or compare the page. Stop early only when the part already read answers the question. Report how far the read went only when the end was not reached: on an early stop, at a stopping point, or when `read_page` is not among the agent's tools.
- **Header texts.** Section 1, verbatim. Each keeps BF-889's prefix byte for byte, so `"offset=8000 "` (with its trailing space) and `"reaches the end of the page text"` still match the BF-889 tests.
- **Description.** `DESC` below, verbatim. It keeps BF-889's first two sentences and appends the rule, the stopping point and the summary note:

```
DESC = "Fetch a web page by URL and return a summary of its text. A long page is read in sections of 8,000 characters: the result then starts with a note giving the next offset, and calling read_page again with that offset reads the next section. When you are asked to read, review, summarise or compare a page, read every section in the same turn, following each note's offset, to the end or to a section whose note says to stop (a stopping point comes at most every 8 sections, 64,000 characters). Stop sooner only when the part you have read answers the question, and then say how far you read. Each section comes back as a summary, not as its text: when you report on a page read in sections, say that you read it in sections, from summaries, not word for word."
```

- **At the bound,** the stop header asks the reply to "say that you read up to character {end} of {total}, in sections, from summaries, and ask whether to read on from offset={end}".
- **Words.** No new text uses a word of `decomposer._CAPABILITY_GAP_RE` (`cognitive/decomposer.py:52-59`). The regex catches "cannot", "can't", "unable to", "no tool", "not available", "lack" and similar words. H5 and H7 check every string.

**(b) The bound: 8 sections (64,000 characters) per turn, checked against AD-1208.**
- **Where it lives.** `web_agents._READ_ON_SECTIONS = 8` and `_STOP_EVERY_CHARS = _READ_ON_SECTIONS * _SECTION_CHARS` (8 x 8,000 = 64,000).
- **How it is enforced.** A positional header that the model follows: the model does not count anything; the header itself says to stop. AD-1208's ceilings are unchanged and remain the hard backstops.
- **The arithmetic.**
  - Steps: a read of n sections plus the reply is n + 1 iterations. The n read steps are uncounted (tier 1), so the read uses none of `max_iterations: 25`.
  - Tokens: every iteration re-sends the history (`config/system.yaml:488-492`). So tokens(n) = (n+1) x B + s x n(n+1)/2, where:
    - B, the first call, is 16,500 to 23,000 tokens (`system.yaml:557`);
    - s, one section result in the history, is between about 400 tokens (an assumed summary of about 1,000 characters plus a header of about 500, at about 4 characters a token) and 1,500 tokens (the `tool_result_max_chars: 6000` cap at `system.yaml:2469`, divided by 4).

| n | iterations | of 50 | tokens, low (B 16,500, s 400) | tokens, high (B 23,000, s 1,500) | high, of 500,000 |
|---|---|---|---|---|---|
| 5 (the issue's 33,000-character page) | 6 | 12% | 6x16,500 + 15x400 = 105,000 | 6x23,000 + 15x1,500 = 160,500 | 32% |
| **8 (chosen)** | 9 | 18% | 9x16,500 + 36x400 = 162,900 | 9x23,000 + 36x1,500 = 261,000 | 52% |
| 10 (the issue's example) | 11 | 22% | 11x16,500 + 55x400 = 203,500 | 11x23,000 + 55x1,500 = 335,500 | 67% |
| 12 (the earlier outline) | 13 | 26% | 13x16,500 + 78x400 = 245,700 | 13x23,000 + 78x1,500 = 416,000 | 83% |

- **Why 8.**
  - It leaves about half of a neutral-trust turn for the answer and any other work.
  - At the reference vessel's trust (about 2x, `system.yaml:542-545`) the high case is about 26% of about 1,000,000.
  - The Done-when page (5 sections) fits with 3 sections to spare.
  - The earlier outline's figure of 200k to 280k tokens for 12 sections left out the s x n(n+1)/2 term, the tool results that are re-sent.
- **Compaction does not run.** At n = 8 in the high case, the last call's context is about 23,000 + 8 x 1,500 = 35,000 tokens, below `compaction_threshold_tokens: 60000` (`system.yaml:532`).
- **Outside the budget.** The page reader's summariser calls are not counted (`config_models/agentic.py:745-747`). Each sends one section of 8,000 characters (about 2,000 tokens) plus instructions. The default fleet declares two page readers (`startup/agent_fleet.py:103`), each subscribed to the bus (`agent_onboarding.py:231`); the round-1 reviewer's default-fleet probe counted 16 summariser `complete()` calls for 8 reads. Those are invocations; provider round trips were not measured.
- **Lowest trust (0.5x, 250,000 tokens), high case.**
  - After the 8th call (the request for section 8) the estimate is 226,000 (8 x 23,000 + 28 x 1,500), below the budget, so the 8th read runs.
  - The 9th call, the reply after the stop header, takes it to 261,000. While the turn is armed, a response with no tool call and non-empty text completes past the budget (`swe_harness/agentic_loop.py:2108-2119`); a response with a tool call pending stops with `token_budget` (`:2115-2127`). Recorded, not changed.

**(c) Fix 5: where it is said.**
- **Every header** (more, stop, end, fetch-cut end) contains `_SECTION_IS_SUMMARY = "Each section comes back as a summary, not as its text."`.
- **The end, fetch-cut end and stop headers** contain "in sections, from summaries" in the instruction for the reply. So does the description.
- **Not in a standing order** (see 2).
- **Tests:** H5 (headers), H7 (description), L1 (the end header reaches the model). A test can pin only the text the model is given. Whether Ezri says it is shown only by the live run (Section 4, Closure).

**(d) Census:** Section 3.3. **(e) Tests:** Section 3. **(f) Trackers, Window and closure:** Section 4.

**Split: no.** The bound is one pure function of six lines in the producer, with no loop or executor logic. One slice touches two source files.

---

## Section 1: `src/probos/agents/utility/web_agents.py`

### 1a. The bound (after `_SECTION_CHARS`, `:121`)

SEARCH:
```python
#: rest of a page is reachable with ``read_page``'s ``offset``.
_SECTION_CHARS = 8000

#: Said to the summarising model when it holds one section of a longer text.
```
REPLACE:
```python
#: rest of a page is reachable with ``read_page``'s ``offset``.
_SECTION_CHARS = 8000

#: BF-1015 S3 (#1904): how many sections of one page a read runs in one turn before a header says
#: to stop and ask. Set against AD-1208's armed DM turn (config/system.yaml dm_agentic): 8 uncounted
#: read steps and the reply are 9 of max_total_iterations 50, and their re-sent history is estimated
#: at 163k-261k tokens of the 500,000 budget at neutral trust (contract bf-1015-s3, Decision b).
#: Mirrored in the read_page description (cognitive/agentic_dispatch.py); a test holds the two equal.
_READ_ON_SECTIONS = 8
#: A section that leaves more to read and reaches or crosses a multiple of this many characters is
#: a stopping point. From offset 0, or from the offset a stop header gave, the next one is 8 sections
#: on; from another start it comes within 8 (test H3). Stateless: a function of the section's
#: start, end and total (_is_stopping_point).
_STOP_EVERY_CHARS = _READ_ON_SECTIONS * _SECTION_CHARS

#: Said to the summarising model when it holds one section of a longer text.
```

### 1b. The headers (`:135-152`)

SEARCH:
```python
#: the first 1,500 characters, so a trailing note could be cut. Plain integers
#: because the caller copies ``offset=`` back verbatim.
_SECTION_HEADER_MORE = (
    "[read_page section: characters {start} to {end} of {total} of the page "
    "text. More follows: call read_page again with the same url and "
    "offset={end} to read the next section.]"
)
_SECTION_HEADER_END = (
    "[read_page section: characters {start} to {end} of {total} of the page "
    "text. This section reaches the end of the page text.]"
)
_SECTION_HEADER_END_FETCH_CUT = (
    "[read_page section: characters {start} to {end} of {total} of the text "
    "that was retrieved. The source was larger than the fetch limit, so this "
    "is the end of what was retrieved and the page itself goes on.]"
)
```
REPLACE:
```python
#: the first 1,500 characters, so a trailing note could be cut. Plain integers
#: because the caller copies ``offset=`` back verbatim.
#: BF-1015 S3 (#1904): each header also says when to read on (the issue's Fix 4)
#: and that a section is a summary (Fix 5). BF-889's opening text is unchanged.
#: No sentence uses a word of ``_CAPABILITY_GAP_RE``, and each formatted header
#: stays at or under 600 characters, leaving at least 900 of the AD-869 chat
#: render's 1,500 for the summary. Tests check both.
_SECTION_IS_SUMMARY = "Each section comes back as a summary, not as its text."
_SECTION_HEADER_MORE = (
    "[read_page section: characters {start} to {end} of {total} of the page "
    "text. More follows: call read_page again with the same url and "
    "offset={end} to read the next section. Asked to read, review, summarise "
    "or compare the page? Then read on now, in this turn, to the end or to a "
    "section that says to stop. Stop sooner only when the part you have read "
    "answers the question, and then say how far you read; say so too if "
    "read_page is not among your tools now. " + _SECTION_IS_SUMMARY + "]"
)
_SECTION_HEADER_STOP = (
    "[read_page section: characters {start} to {end} of {total} of the page "
    "text. More follows: call read_page again with the same url and "
    "offset={end} to read the next section. This section is a stopping point: "
    "read no further in this turn. Reply with what you have read, say that you "
    "read up to character {end} of {total}, in sections, from summaries, and "
    "ask whether to read on from offset={end}. " + _SECTION_IS_SUMMARY + "]"
)
_SECTION_HEADER_END = (
    "[read_page section: characters {start} to {end} of {total} of the page "
    "text. This section reaches the end of the page text. "
    + _SECTION_IS_SUMMARY
    + " When your reply covers the page, say that you read it in sections, "
    "from summaries, not word for word.]"
)
_SECTION_HEADER_END_FETCH_CUT = (
    "[read_page section: characters {start} to {end} of {total} of the text "
    "that was retrieved. The source was larger than the fetch limit, so this "
    "is the end of what was retrieved and the page itself goes on. "
    + _SECTION_IS_SUMMARY
    + " When your reply covers the page, say that you read the retrieved part "
    "in sections, from summaries, and that the page goes on past it.]"
)
```
Note: adjacent string literals join at parse time, before `+`, so each template is one `str`. H5 formats each header with its fields at 9 digits and checks it is at most 600 characters. Measured in round 1: MORE 523, STOP 472, END 289, FETCH_CUT 402.

### 1c. The stopping point (`:206-215`)

SEARCH:
```python
def _section_header(section: TextSection, outcome: FetchOutcome) -> str:
    """What the caller is told about the section it got; "" for a whole text."""
    if section.is_whole:
        return ""
    fields = {"start": section.start, "end": section.end, "total": section.total}
    if not section.reaches_end:
        return _SECTION_HEADER_MORE.format(**fields)
```
REPLACE:
```python
def _is_stopping_point(section: TextSection) -> bool:
    """BF-1015 S3: does this section end a turn's read (see :data:`_STOP_EVERY_CHARS`)?

    Only a section that leaves more to read can be one: the end of the text wins.
    """
    if section.reaches_end:
        return False
    return section.start // _STOP_EVERY_CHARS < section.end // _STOP_EVERY_CHARS


def _section_header(section: TextSection, outcome: FetchOutcome) -> str:
    """What the caller is told about the section it got; "" for a whole text."""
    if section.is_whole:
        return ""
    fields = {"start": section.start, "end": section.end, "total": section.total}
    if not section.reaches_end:
        if _is_stopping_point(section):
            return _SECTION_HEADER_STOP.format(**fields)
        return _SECTION_HEADER_MORE.format(**fields)
```
The rest of the function (`:213-215`) is unchanged.

## Section 2: `src/probos/cognitive/agentic_dispatch.py` (S2 also edits this file; re-check on the new main)

SEARCH (the `read_page` entry of `_MESH_TOOL_SPECS`, `:2012-2016` on `a59f5781`):
```python
    (
        "read_page",
        "read_page",
        "Read Page",
        "Fetch a web page by URL and return a summary of its text. A long page is read in sections of 8,000 characters: the result then starts with a note giving the next offset, and calling read_page again with that offset reads the next section.",
```
REPLACE:
```python
    (
        "read_page",
        "read_page",
        "Read Page",
        # BF-1015 S3 (#1904): when to read on, the stopping point, and what a section is. The figures mirror
        # web_agents._SECTION_CHARS and _READ_ON_SECTIONS (this layer does not import the agents layer); a
        # test holds them equal.
        (
            "Fetch a web page by URL and return a summary of its text. A long page is read in sections of 8,000 "
            "characters: the result then starts with a note giving the next offset, and calling read_page again "
            "with that offset reads the next section. When you are asked to read, review, summarise or compare "
            "a page, read every section in the same turn, following each note's offset, to the end or to a "
            "section whose note says to stop (a stopping point comes at most every 8 sections, 64,000 "
            "characters). Stop sooner only when the part you have read answers the question, and then say how "
            "far you read. Each section comes back as a summary, not as its text: when you report on a page "
            "read in sections, say that you read it in sections, from summaries, not word for word."
        ),
```
The joined literal must equal `DESC` (Decision a) character for character. H7 checks it. The `offset` schema (`:2017-2032`) is unchanged.

---

## Section 3: Tests

### 3.1 New file `tests/test_bf1015_s3_finish_paged_read.py`

**Imports and helpers.**
- From `tests.test_bf889_read_page_sections`: `_agent`, `_Runtime` (through `_agent`) and `_read`.
- From `tests.test_ad1139_oracle_query_tool`: `_agentic_runtime`.
- Real: `ToolRegistry`, `ToolPermissionStore` (`start`/`stop`, as S2's fixture), `WorkItemAgenticExecutor`, `PageReaderAgent`, `FetchOutcome`, `html_to_text`, `_CAPABILITY_GAP_RE`, `_MESH_TOOL_SPECS`, `_MESH_READ_RENDER_MAX_CHARS` (`cognitive/dm/reply_pipeline.py:119`), `ToolCallRequest`, `ToolUseBlock`, `TextBlock` and `LLMResponse`.
- Every new name is imported **inside the test**, so the file collects on the base and each test fails on its own: `_READ_ON_SECTIONS`, `_STOP_EVERY_CHARS`, `_SECTION_HEADER_STOP`, `_SECTION_IS_SUMMARY`, `_is_stopping_point`.
- `DESC`: the string of Decision (a), as a module literal.
- `_URL = "https://e.co/paged"`.
- `_coded(n)`: `"".join(f"P{p:08d}." for p in range(0, n, 10))`. Each token is 10 characters (1 + 8 + 1) and codes its own position. The helper asserts `n % 10 == 0` and `len(text) == n`.
- `_page(n)`: `f"<html><body><p>{_coded(n)}</p></body></html>"`.
- `_SectionSummariser`: the page reader's LLM, built like BF-889's `_RecordingLLM` (a `MagicMock` response with `content`, `tokens_used=10` and `tier="fast"`).
  - `tokens = re.findall(r"P(\d{8})\.", prompt + "\n" + (system_prompt or ""))`.
  - `content = f"SUMMARY P{tokens[0]} to P{tokens[-1]}"`, or `"SUMMARY none"`.
  - So a section from 8,000 is summarised as `SUMMARY P00008000 to P00015990` (the last token starts at 16,000 - 10).
- `_PageBus(agent)`: `async def broadcast(self, message, **_kw)` returns `[r]` for `r = await agent.handle_intent(message)`, or `[]` when `r` is None. `_MeshIntentTool.invoke` (`agentic_dispatch.py:1652-1665`) calls it.
- `_PagingLLM(url, *, mode="whole", start=None)`: the model. It records `requests` and the `calls` it makes (argument dicts). `_HEADER_RE = re.compile(r"\[read_page section: [^\]]*\]")`. On each request:
  - No header in `request.prompt` yet: call `read_page` with `{"url": url}`, plus `"offset": start` when `start` is not None.
  - Otherwise let `last` be the last header match.
  - In mode `"whole"`, if `re.search(r"offset=(\d+) to read the next section", last)` matches and `"stopping point" not in last`: call `read_page` with `{"url": url, "offset": int(n)}`.
  - Else return the text `last`.
  - Calls are `LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=ToolCallRequest(name="read_page", arguments=args, id=f"read-{len(self.requests)}"))])`. Texts are `LLMResponse(content=t, tokens_used=1, content_blocks=[TextBlock(text=t)])`.
  - It obeys the text it is shown. What this proves is the plumbing (the rule reaches the model; offsets, iterations), not a model's judgement. That judgement is the live run's (Section 4).
- `_run(monkeypatch, store, n, llm, **loop)`:
  1. `agent = _agent(PageReaderAgent, monkeypatch, FetchOutcome(body=_page(n), status_code=200))`, then `agent._llm_client = _SectionSummariser()`.
  2. `registry = ToolRegistry(); registry.set_permission_store(store)`; `runtime = _agentic_runtime(tool_registry=registry, permission_store=store)`; `runtime.intent_bus = _PageBus(agent)`. The executor registers the mesh tools itself (`agentic_dispatch.py:3117-3120`).
  3. `await WorkItemAgenticExecutor(llm_client=llm).run(agent_id="agent-ezri", instructions="Answer the Captain.", task_text=f"Read this article and review it: {_URL}", runtime=runtime, department="medical", rank="ensign", tier="standard", **loop)`.
- `VESSEL = {"max_iterations": 25, "token_budget": 500_000, "max_total_iterations": 50}` (`config/system.yaml:525`, `:552`, `:564`).

Lengths used below:
- 33,000 = 3,300 tokens x 10 = 4 x 8,000 + 1,000, so 5 sections.
- 100,000 = 10,000 tokens x 10.
- 200,000 = 25 x 8,000, so 25 sections.

| # | Test | Asserts |
|---|---|---|
| H1 | `test_the_bound_is_eight_sections_of_8000_characters` | `_READ_ON_SECTIONS == 8`; `_STOP_EVERY_CHARS == 64_000 == 8 * _SECTION_CHARS`; `_SECTION_CHARS == 8_000`. |
| H2 | `test_from_offset_0_a_stopping_point_falls_every_eight_sections` | A 200,000-character text, walked from offset 0 by `_text_section` / `_section_header` (outcome `FetchOutcome(body="x")`) to the end, 25 sections. The stop header is on exactly the sections ending 64,000, 128,000 and 192,000. The end header is on the 25th (192,000 to 200,000). Every other section has the more header. 21 + 3 + 1 = 25. |
| H3 | `test_from_any_start_a_stopping_point_comes_within_eight_sections` | For every `start in range(0, 128_001, 500)` (257 starts) on a 300,000-character text: count sections from `start`, following `section.end`, until the first stop header. Let `n` be that count. Then `n == -(-(64_000 - start % 64_000) // 8_000)` and `1 <= n <= 8`. Examples: 0 gives 8; 500 gives 8; 56,000 gives 1; 60,000 gives 1; 64,000 gives 8. Stated once: from a multiple of 64,000 it is exactly 8; nothing is ever more than 8. |
| H4 | `test_the_end_wins_over_a_stopping_point` | 64,000 characters: the section 56,000 to 64,000 has the **end** header and `_is_stopping_point` is False. 64,001 characters: that section has the stop header with `offset=64000 `, and 64,000 to 64,001 has the end header. 64,000 characters with `FetchOutcome(body="x", truncated=True, total_bytes=2_000_000)`: that section has the fetch-cut header. |
| H5 | `test_every_header_says_a_section_is_a_summary_and_stays_short` | Each of MORE, STOP, END, FETCH_CUT, MORE_FETCH_CUT and STOP_FETCH_CUT, formatted with `start=999_991_999, end=999_999_999, total=999_999_999` (9 digits, the most `_OFFSET_RE` allows). Each contains `_SECTION_IS_SUMMARY`, has `_CAPABILITY_GAP_RE.search(...) is None`, and has `len(...) <= 600`. `_MESH_READ_RENDER_MAX_CHARS - 600 >= 900` (1,500 - 600 = 900). STOP, STOP_FETCH_CUT, END and FETCH_CUT contain `"in sections, from summaries"`. MORE, STOP, MORE_FETCH_CUT and STOP_FETCH_CUT contain `"offset=999999999 "` (BF-889's regex needs the space). END and FETCH_CUT contain no `"offset="`. FETCH_CUT does not contain `"reaches the end of the page text"`. |
| H6 | `test_the_more_and_stop_headers_carry_the_rule` | MORE (fields 0/8000/33000) contains `"Asked to read, review, summarise or compare the page? Then read on now, in this turn, to the end or to a section that says to stop."` and `"Stop sooner only when the part you have read answers the question, and then say how far you read;"` and `"read_page is not among your tools now."`. STOP (56000/64000/100000) contains `"read no further in this turn"`, `"read up to character 64000 of 100000, in sections, from summaries"` and `"ask whether to read on from offset=64000."`. |
| H7 | `test_the_description_teaches_the_rule_and_matches_the_reader` | The `read_page` spec's description `== DESC`. Drift checks: `f"sections of {_SECTION_CHARS:,} characters"` is in it, and so is `f"at most every {_READ_ON_SECTIONS} sections, {_STOP_EVERY_CHARS:,} characters"`. `_SECTION_IS_SUMMARY[:-1]` and `"in sections, from summaries"` are in it. `_CAPABILITY_GAP_RE.search(DESC) is None`. |
| H8 | `test_a_page_the_fetch_limit_cut_counts_the_text_retrieved_before_the_end` | 100,000 characters, `FetchOutcome(body="x", truncated=True, total_bytes=2_000_000)`: 0 to 8,000 gets MORE_FETCH_CUT, 56,000 to 64,000 gets STOP_FETCH_CUT, 96,000 to 100,000 gets END_FETCH_CUT. MORE and STOP cut contain "of 100000 of the text retrieved. " and "The fetch limit cut the source, so the page goes on past it.", and not "of the page text". STOP cut asks to say "read up to character 64000 of the 100000 retrieved, in sections, from summaries, that the page goes on". With `FetchOutcome(body="x")` the 56,000 section gets STOP. |
| L1 | `test_asked_to_read_a_33000_character_page_the_agent_reads_every_section_in_one_turn` | Premise: `html_to_text(_page(33_000)) == _coded(33_000)`. If it fails, stop and report; do not change the arithmetic. `_run(..., 33_000, _PagingLLM(_URL), **VESSEL)`. The offered `read_page` definition (by `d["function"]["name"]` in `llm.requests[0].tools`) has description `== DESC`. `[c.get("offset") for c in llm.calls] == [None, 8000, 16000, 24000, 32000]`. For k in 1..5, `llm.requests[k].prompt` contains `f"SUMMARY P{8000*(k-1):08d} to P{min(8000*k, 33000) - 10:08d}"`. Headers 1 to 4 that the model saw contain the H6 MORE sentence. The 5th header `== _SECTION_HEADER_END.format(start=32000, end=33000, total=33000)`. `outcome.stopped_reason == "complete"`; `len(llm.requests) == 6` (5 reads + 1 reply); `outcome.iterations == 6` (premise: AD-1190's count equals the requests; if not, report). `outcome.final_text` is that END header. |
| L2 | `test_read_page_steps_do_not_count_while_the_turn_is_armed` (parametrised `armed` True/False) | `max_iterations=1`, on the 33,000-character page. Armed (`token_budget=500_000, max_total_iterations=50`): `"complete"`, 6 requests, 5 reads. Unarmed: `stopped_reason == "max_iterations"`, 1 request, 1 read. Passes on the base: it is the premise S3's bound rests on (AD-1208). |
| L3 | `test_a_longer_page_stops_at_the_stopping_point_and_a_later_turn_reads_on` | 100,000 characters. **Run 1** `_PagingLLM(_URL)`, VESSEL: the offsets are `[None, 8000, ..., 56000]` (8 calls). `len(llm.requests) == 9`. `outcome.final_text == _SECTION_HEADER_STOP.format(start=56000, end=64000, total=100000)`. No call has an offset of 64,000 or more. **Run 2** (a new executor run, a new `_PagingLLM(_URL, start=64_000)`, the same agent): the offsets are `[64000, 72000, 80000, 88000, 96000]`, the last header is END for 96,000 to 100,000, `"complete"`, 6 requests. Arithmetic: 100,000 - 64,000 = 36,000 = 4 x 8,000 + 4,000, so 5 sections, ending before the next stopping point at 128,000. |
| L4 | `test_a_question_answered_by_the_first_section_stops_early` | `_PagingLLM(_URL, mode="part")`, 33,000 characters, VESSEL: 1 read, `"complete"`, 2 requests. `llm.requests[1].prompt` contains `"Stop sooner only when the part you have read answers the question"`. Nothing in the loop forces a second read. |
| L5 | `test_a_long_page_the_fetch_limit_cut_stops_with_the_cut_in_the_header` | 100,000 characters, the reader's fetch `truncated=True, total_bytes=2_000_000`, VESSEL: offsets `[None, 8000, ..., 56000]`; headers 1 to 7 equal MORE_FETCH_CUT, header 8 and `final_text` equal STOP_FETCH_CUT for 56,000 to 64,000; `"complete"`, 9 requests. |

L1 to L4 cross the producer-to-model seam with real objects: the real `PageReaderAgent` (perceive, decide, act, header), the real mesh adapter and its description, the real `ToolRegistry`, executor and `AgenticLoop`. Only the fetch, the two LLMs and the bus are stubbed.

**B1, on the base (S2 merged, S3 not applied):**
- H1 to H6 fail at their in-test import (`ImportError`).
- H7 fails its equality.
- L1 fails: the description is not `DESC` (the reads themselves complete).
- L3 fails: there is no stopping point, so run 1 reads 13 sections (100,000 = 12 x 8,000 + 4,000).
- H8 fails at its first cut check. L5 fails its offsets (13 reads).
- L4 fails: the header lacks the rule.
- L2 passes (the premise).
- The edited pin (3.3) fails its equality on the base.

**Mutation table.** The Builder runs it once, on the final tree, and records it as the campaign of record: the base sha and the sha256 of the 2 source files. A file that later differs means rerunning the mutants that touch it. Every mutant must be killed by the named test.

| M | Mutant | Killed by |
|---|---|---|
| M1 | `_READ_ON_SECTIONS = 10` | H1, L3 |
| M2 | `_is_stopping_point` as `section.end % _STOP_EVERY_CHARS == 0` | H3 (start 500) |
| M3 | Drop `if section.reaches_end: return False` and test the stop before `reaches_end` in `_section_header` | H4 |
| M4 | `<` becomes `<=` in `_is_stopping_point` | H2, L1 |
| M5 | MORE without the "Asked to read..." and "Stop sooner..." sentences | H6, L1, L4 |
| M6 | END without "in sections, from summaries" | H5 |
| M7 | `_SECTION_IS_SUMMARY` left out of FETCH_CUT | H5 |
| M8 | STOP asks to read on from `offset={start}` | H6, L3 |
| M9 | The description put back to BF-889's text | H7, L1 |
| M10 | The description says "every 10 sections, 80,000 characters" | H7 |
| M11 | `_is_stopping_point` returns False | H2, L3, L5 |
| M12 | STOP says "you cannot read further in this turn" | H5 |
| M13 | `_section_header`'s stop branch returns STOP when `outcome.truncated` | H8, L5 |
| M14 | `_section_header`'s more branch returns MORE when `outcome.truncated` | H8, L5 |
| M15 | MORE_FETCH_CUT says "of the page text." for "of the text retrieved." | H8 |
| M16 | STOP_FETCH_CUT without "that the page goes on, " | H8 |
| M17 | STOP_FETCH_CUT says "you cannot read further in this turn" | H5 |

### 3.2 What the new file does not do

- It starts no live vessel and reads no `%LOCALAPPDATA%` data.
- It patches no private attribute, except BF-889's own `_agent` harness (`web_agents._mesh_fetch_detailed`, `agent._runtime`, `agent._llm_client`).
- It builds no file system path at all. It makes no symlink or junction and calls nothing Windows-only. The Linux CI runs the whole file.
- It does not run the conversational wrapper (`CognitiveAgent._maybe_run_conversational_agentic`). That path passes the same `token_budget` / `max_total_iterations` to the same executor. The live run covers it.

### 3.3 Edits to existing tests (census, by search)

- `tests/test_ad1258_self_knowledge.py:1182-1199`: `_BF889_READ_PAGE_AFTER["description"]` becomes `DESC`, split into adjacent literals. The comment at `:1182-1184` becomes: "BF-889 (#1515) changed one entry of the offer captured above: read_page gained an optional ``offset`` and a description that teaches it; BF-1015 S3 (#1904) appended the finish rule, the stopping point and the summary note to that description. The two pairs below are frozen text, not read from the code under test." `_BF889_READ_PAGE_BEFORE` and the `parameters` value are unchanged. The carve-out (`:1220-1248`) still restores the pre-BF-889 entry, so the digest is unchanged.
- Checked by search, unchanged:
  - `test_bf889_read_page_sections.py`. The substring checks still hold, because each header keeps BF-889's prefix: `:468`, `:488-489` (`"offset=8000 "`), `:495-496` (END has no `offset=`), `:501-502` (FETCH_CUT does not say "reaches the end of the page text"), `:504-512` (gap regex over three templates formatted with `start`/`end`/`total`, the only fields any template uses), `:560-562` (the prefix, with the offset within the first 400 characters), `:573` (`offset=(\d+) `), `:580`, `:588`, `:627`, `:655`. `_long_page` extracts to 24,000 to 28,000 characters (`:120`), below 64,000, so no stop header appears in `:564-580`. `:775-778` checks for "section" and "offset" in the description, which still holds.
  - `test_ad1179_tool_schema_golden.py`: `read_page` is not in `EXPECTED_TOOL_IDS` (`:48-75`).
  - `test_ad1179_vocabulary_constants.py`, `test_ad909_mesh_intent_catalog.py:47` (ids only), `test_ad983a_capability_affordances.py` (`usage_hint`, unchanged), `test_ad1152` golden fixture (no description text).
  - `test_ad1324_srp_layout.py:48`: S3 adds no method to `WorkItemAgenticExecutor`.

### 3.4 Builder commands (PowerShell, from the worktree root)

```
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
d:/ProbOS/.venv/Scripts/python.exe -c "import probos.agents.utility.web_agents, probos.cognitive.agentic_dispatch"
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1015_s3_finish_paged_read.py -v -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf889_read_page_sections.py tests/test_ad1258_self_knowledge.py tests/test_ad869_mesh_read_inline.py tests/test_bf629_mesh_synthesis.py tests/test_bf807_truncation_reaches_readers.py tests/test_ad909_mesh_intent_catalog.py tests/test_ad983a_capability_affordances.py tests/test_utility_agents.py tests/test_ad1208_cost_bounded_turns.py tests/test_ad1147_parallel_tools.py tests/test_ad1148_tool_result_bounds.py tests/test_ad1356_s2_tool_effect_table.py tests/test_ad1156_plan_mode_scope.py tests/test_ad1179_tool_schema_golden.py tests/test_ad1179_vocabulary_constants.py tests/test_layer_boundaries.py tests/test_ad1324_srp_layout.py tests/test_bf1015_s1_read_record.py tests/test_bf1015_s2_cut_notices.py -q -n 0
```
- Print no environment variable other than this one.
- Run no broad gate, and run nothing while another lane's broad gate holds the host.
- Do not commit. The orchestrator commits by plumbing.
- Stage by explicit path only. No file in scope is expected to hold unrelated Captain work.

---

## Section 4: Trackers, Window and closure

- **PROGRESS.md**: a new head above the BF-1015 S2 head (line 3 once S2 merges). Its first 120 characters must not contain shipped, closed, landed or staged.
  ```
  **BF-1015 S3 (<date>), #1904 -- open, slice 3 of 3: an agent asked to read a long web page reads every section in one turn and says it read summaries.**
  - **The change.** read_page's description and its section headers say when to read on: asked to read, review, summarise or compare the page, the agent reads on in the same turn to the end or to a stopping point, and stops sooner only when part of the page answers the question, saying how far it read. Every header says a section is a summary; the end and stop headers ask the reply to say the page was read in sections, from summaries.
  - **The bound.** A stopping point every 8 sections (64,000 characters) from offset 0, stateless; its header asks before reading on and gives the offset. Set against AD-1208's armed turn: 9 of 50 iterations, an estimated 163k-261k tokens of the 500,000 neutral budget.
  - **Recorded limits.** The model must follow the text; AD-1208's ceilings stay the backstop. A response that requests sections ahead of their headers can pass a stopping point. At the lowest trust the high-case estimate passes the 250,000 budget on the reply after section 8; AD-1208 completes an armed turn's reply that has text past the budget. An unarmed vessel counts each read step (the default max_iterations is 5). The read_page description grows from 238 to 757 characters, an estimated 130 tokens on each agentic call that offers read_page. read_record and the [MESH] usage hint are unchanged.
  - **Tests.** `tests/test_bf1015_s3_finish_paged_read.py`: the real page reader, mesh adapter, registry and executor read a 33,000-character page in one turn (5 sections), stop a 100,000-character page at 64,000 and read on in a later turn.
  - **Next.** #1904 stays open for the issue's last Done-when line: the Captain repeats the read with Ezri. Contract `prompts/bf-1015-s3-finish-paged-read.md`.
  ```
- **DECISIONS.md**: above `### #1904 S2`:
  ```
  ### #1904 S3 -- BF-1015: a paged read_page finishes in one turn up to a stopping point every 8 sections, and says it read summaries (<date>, #1904)

  - *Scope.* `agents/utility/web_agents.py` (the bound, a stop header, the rule and the summary note in every header) and `cognitive/agentic_dispatch.py` (the read_page description). Contract `prompts/bf-1015-s3-finish-paged-read.md`.
  - *Bound in the header, not the loop.* A section that reaches or crosses a multiple of 64,000 characters without reaching the end tells the agent to stop and ask. It is stateless and needs no counter in AD-1208's loop; max_total_iterations and token_budget stay the backstops.
  - *8, not 10 or 12.* tokens(n) = (n+1)B + s n(n+1)/2: the high case for 8 is 261,000 of 500,000; for 10 it is 335,500 and for 12 it is 416,000.
  - *Fix 5 at the point of use.* The headers and the description say a section is a summary; no standing order is edited.
  - *Not changed.* PARALLEL_SAFE_TOOL_IDS, read_record, section size, per-section summaries, the [MESH] usage hint.
  ```
- **docs/research/reference-projects.md**: on the Claude Code row, set *Last reviewed* to the build date and add to *Where recorded*: "BF-1015 S3 (#1904) Prior Art, `prompts/bf-1015-s3-finish-paged-read.md` (WebFetch answers a caller-given prompt with a small model over the fetched page and takes an offset to read on, per its own tool definition; the question-directed reader is deferred)".
- **Commit subject** (the orchestrator commits): `#1904 S3: a paged read_page finishes in one turn and says it read section summaries`. **PR title:** `#1904 S3: finish a paged read in one turn, with a stopping point every 8 sections`. Neither has an AD- or BF- token. ASCII only. The PR body says `Refs #1904`, never `Fixes`, `Closes` or `Resolves`.
- **Ledger pair.** Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`) after the tracker edits. Expected diff:
  - `ad-ledger-snapshot.json` changes its `git` header only;
  - `open-ads-report.md` keeps BF-1015 allocated-open;
  - no other row changes state.

  If BF-1015 shows as shipped, fix the text, not the generator.
- **roadmap.md:** no row. The issue is the tracker.
- **Closure: #1904 does not close when S3 merges.** Its Done-when has two lines:
  - **(1) The test.** The repository proves it: L1 and L3 (and B1 and the mutation campaign), plus S1's and S2's acceptance lines.
  - **(2) The live read.** "The Captain repeats the copilot-forever or AD-1371 read with Ezri, and she covers the whole page." Only a live run proves it, after a vessel restart on the merged main. The closure evidence is Ezri's DM turn, read through the thread API and its `tool_trace_ref` attachment:
    - `read_page` calls at offsets 0, 8,000, ... in one turn, up to the end header or a stop header;
    - a reply that covers the whole page and says it was read in sections, from summaries.
  - The orchestrator closes #1904 only on that evidence, posted on the issue. A turn that stops after section 1 again is a new finding on #1904, not a reason to close it.
- **Window.**
  - One lane's frozen broad gate runs at a time; the gate lock is shared by every worktree of `D:\ProbOS` (`docs/development/nightly-gate.md:8`).
  - No broad gate starts in a nightly window: the nightly run stage holds or waits on that lock until 05:00 local (`nightly-gate.md:7-8`).
  - The orchestrator runs `scripts/run_test_gate.py --preflight-only` and the receipted broad gate. The Builder runs focused tests only, and none while another lane's broad gate holds the host.

## What This Does NOT Change

- `_SECTION_CHARS`, `_SECTION_NOTICE`, `_text_section`, `_with_section_notice`, `_parse_offset` and `PageReaderAgent`'s instructions, descriptor, `usage_hint` and per-section summaries.
- `PARALLEL_SAFE_TOOL_IDS`, `is_tier_1_tool_call`, the AgenticLoop, `WorkItemAgenticExecutor`, `DmAgenticConfig` and `config/system.yaml`.
- `read_record` (S1), `oracle_query` and S2's notices. The `read_page` `offset` schema, `web_search` and `http_fetch`.
- No standing order, config field, event type, effect-table row or plan-mode entry.

## Acceptance Criteria

1. Asked to read a 33,000-character page, the agent reads all 5 sections in one turn without asking, through the real page reader, mesh adapter and executor. The rule reaches it in the description and in each header (L1).
2. On the armed vessel numbers, the read steps are not counted (L2). A 100,000-character page stops at 64,000 with `offset=64000` stated, and a later turn reads on to the end (L3). A question answered by section 1 stops there (L4).
3. Every header says a section is a summary, and the end, stop and fetch-cut headers and the description ask the reply to say "in sections, from summaries" (H5, H7). No new text matches `_CAPABILITY_GAP_RE`. Every header is at or under 600 characters.
4. The stopping point comes every 8 sections from offset 0 and within 8 from any start, and the end of the text wins (H2 to H4).
5. B1 holds, every mutant is killed, and the commands in 3.4 pass.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, main `a59f5781`)

```
src/probos/agents/utility/web_agents.py
  121: _SECTION_CHARS = 8000
  128-133: _SECTION_NOTICE (unchanged)
  135-152: comment, _SECTION_HEADER_MORE / _SECTION_HEADER_END / _SECTION_HEADER_END_FETCH_CUT (text quoted in 1b)
  157-172: TextSection(text, start, end, total); is_whole; reaches_end
  175-184: _text_section clamps offset into [0, len(text)]
  206-215: _section_header (quoted in 1c)
  309-316: _RESULT_HEADER_KEY = "result_header"
  378-381: decide copies the header into the decision; 389-392: act puts "{header}\n\n{output}"
  641-667: PageReaderAgent; 662: requires_reflect=True; 663: usage_hint with [MESH read_page url=<url> offset=<n>]
  709-722: offset past the end is refused; section = _text_section(text, offset); header stored
src/probos/cognitive/swe_harness/agentic_loop.py
  126: TOOL_RESULT_HEAD_CHARS = 4000
  157-165: PARALLEL_SAFE_TOOL_IDS = {web_search, read_page, http_fetch, search_capabilities, event_log_query}
  738-750: is_tier_1_tool_call: name in PARALLEL_SAFE_TOOL_IDS -> True
  770-778: _counts_toward_max_iterations
  781-801: _resolve_max_total_iterations (needs 1 <= max_iterations <= value and an int token_budget)
  1714-1724: counted_iterations; iteration_ceiling = max_total_iter when armed
  2346-2352: counted only when a step is not all tier 1
config/system.yaml
  488-492: each extra step re-pays for every step before it
  525: max_iterations: 25    532: compaction_threshold_tokens: 60000
  542-545: 500000 is the budget at neutral trust; trust scales 0.5x-2x; officers near 2x
  552: token_budget: 500000    557: first call estimated at 16.5k-23k tokens
  564: max_total_iterations: 50    2469: tool_result_max_chars: 6000
src/probos/config_models/agentic.py
  513-516: DmAgenticConfig enabled False, max_iterations default 5
  729-730: token_budget default None; 745-747: tool model calls (read_page) not counted
  751-753: max_total_iterations default 100
src/probos/cognitive/dm/reply_pipeline.py
  117: _MESH_READ_SYNTHESIZE_INTENTS = {"web_search", "read_page"}; 119: _MESH_READ_RENDER_MAX_CHARS = 1500
  1594-1596: the render is cut at 1,500
src/probos/cognitive/decomposer.py
  52-59: _CAPABILITY_GAP_RE (cannot|can't|unable to|no ... tool|not available|lack...)
src/probos/tools/read_record_tool.py
  69-78: read_record headers (unchanged); 177-184: description (unchanged)
tests/test_ad1139_oracle_query_tool.py
  86-116: _ScriptedLLM pattern; 218-228: ToolRegistry(); set_permission_store; 231-256: _agentic_runtime (intent_bus=None)
  760: offered = {tool["function"]["name"] for tool in llm.requests[0].tools}
tests/test_bf889_read_page_sections.py
  60-67: _long_page; 76-111: _Runtime, _RecordingLLM, _agent, _read; 120: 24,000-28,000 extracted
tests/test_ad1258_self_knowledge.py
  1182-1217: _BF889_READ_PAGE_BEFORE / _AFTER / _CARVED_FIELDS; 1220-1248: carve-out
docs/development/nightly-gate.md
  7-8: the nightly launcher and run stage
```

### S2-touched file: check these again on the new main

```
src/probos/cognitive/agentic_dispatch.py (S2 adds an import and one context key elsewhere in this file)
  1588-1670: _MeshIntentTool; 1652-1665: IntentMessage(params) -> intent_bus.broadcast -> ToolResult(output=res.result)
  2000-2033: _MESH_TOOL_SPECS; 2016: the read_page description (the SEARCH block of Section 2)
  2048-2083: register_mesh_intent_tools passes spec[3] as description
  2426-2496: WorkItemAgenticOutcome (final_text, stopped_reason, iterations)
  2927, 2941: run(... token_budget, ... max_total_iterations)
  3117-3120: the executor registers mesh tools from runtime.intent_bus
```

## Absence Verified (2026-12-06)

```
CLAIM: no standing order mentions read_page, paged reading or offsets
RUN:   rg -n 'read_page|in sections|sections of' config/ ; rg -n -i '\bsections?\b|offset|read_record' config/standing_orders/
FOUND: config/system.yaml:536, :555, :1664 (comments only); standing orders: unrelated "section" only
       (federation.md:42, :233; counselor.md:115-121; peer_observation.md:14-45; ship.md:257, :291)
HOLDS: yes

CLAIM: no source parses the read_page header text
RUN:   rg -n 'More follows|read_page section|reaches the end of' src/
FOUND: web_agents.py:140-149 (the definitions); read_record_tool.py:71, :75; swe_harness/tools.py:304, :308 (other tools' own)
HOLDS: yes

CLAIM: only test_bf889 and test_ad1258 pin read_page description or header text
RUN:   rg -l 'Fetch a web page|read_page section' .
FOUND: agentic_dispatch.py, web_agents.py, tests/test_bf889_read_page_sections.py, tests/test_ad1258_self_knowledge.py, prompts/bf-889-read-page-text-and-sections.md
HOLDS: yes

CLAIM: no __new__ double or other test reaches the section functions
RUN:   rg -l '(PageReaderAgent|_MeshIntentTool|TextSection)\.__new__|_section_header|_text_section|_SECTION_CHARS' tests/
FOUND: tests/test_bf889_read_page_sections.py only
HOLDS: yes

CLAIM: no test pins a header's exact ending or calls its format
RUN:   rg -n 'next section\.\]|end of the page text\.\]|_SECTION_HEADER_MORE\.format|_section_header\(' tests/
FOUND: tests/test_bf889_read_page_sections.py:460, :467, :487, :492, :500 (substring checks only)
HOLDS: yes

CLAIM: read_page is not in the AD-1179 golden
RUN:   read tests/test_ad1179_tool_schema_golden.py:48-75 (EXPECTED_TOOL_IDS)
FOUND: 23 ids, no read_page
HOLDS: yes

CLAIM: the loop has no repeated-call guard that would stop a paged read
RUN:   rg -n -i 'identical (tool )?call|repeated (tool )?call|same call|_REPEAT|loop_detect|stuck' src/probos/cognitive/swe_harness/agentic_loop.py
FOUND: none
HOLDS: yes, in the loop; L1 runs the real executor, so a guard elsewhere would fail it

CLAIM: S2 does not edit web_agents.py
RUN:   not run (the drafting bridge refused git -C on the S2 worktree); taken from the orchestrator's list of S2's files
HOLDS: to re-check: `git diff <main-before-S2> <new-main> --stat` must not list web_agents.py
```

## Prior Art and Blind Spots

- **Internal.**
  - BF-889 (`prompts/bf-889-read-page-text-and-sections.md`) built the paging. S3 adds when to use it and keeps its headers' opening text.
  - AD-1208 (`DECISIONS.md:13102`) sets the bound's arithmetic (Decision b).
  - AD-1361 (`prompts/ad-1361-tool-results-state-the-whole-and-refusals-name-the-next-action.md`): a tool result states the whole and the next action. Adopted: the stop header states how far the read went and the next offset.
  - AD-540 (`config/standing_orders/federation.md:220`), knowledge-source attribution, is the general rule. Fix 5 applies it where the read happens, not as a new standing order (the billet principle).
- **External** (two searches and one first-hand definition; date used 2026-12-06).
  - Claude Code's WebFetch, from its own tool definition: a small model answers a caller-given prompt over the fetched page, and the tool takes an offset to read on. This confirms the summary-not-text framing (adopted as Fix 5). A question-directed reader would let the reader judge "answered by part" itself, but it changes `read_page`'s schema. Considered, deferred.
  - Paging guides (Vercel, "tool output design": a truncated result must say so; the CLI agent spec: has-more and next-cursor fields) cover how to continue, which BF-889 already does. None covers when to continue. https://vercel.com/academy/build-ai-agent-harness/tool-output-design ; https://cli-agent-spec.github.io/challenges/04-critical-output-and-parsing/05-high-pagination/
  - Early-stopping research ("Language Models (Mostly) Know When to Stop Reading", arXiv 2502.01025; a chunked reader with a convergence stop, arXiv 2609.34590) supports "stop sooner when the part answers the question". Adopted as the early-stop clause, as text only.
  - Reports of agents judging themselves done too soon (WebCanvas, arXiv 2406.12373; a LangChain thread on text-only replies ending a loop) match Ezri's pattern. Adopted: the finish rule is said where the agent decides, in each header.
  - Overdue reference rows, judged at 2026-12-06: Hermes Agent and AgentSkills.io (2026-06-06, 180 days), MCP Apps (2026-04-08), AG-UI (never). None bears on paged reading. Considered, deferred. Claude Code (2026-10-16, 90 days) is not overdue; its row is updated in Section 4.
- **Blind spots.**
  1. *Batched offsets.* The offsets are predictable, so a model may request several sections in one response and pass a stopping point inside it. AD-1208 F-5 bounds concurrency, not count. Recorded. AD-1208's ceilings bound it.
  2. *The [MESH] path* has no tool loop. The more header's "say so too if read_page is not among your tools now" keeps the synthesis from promising a read it cannot make. Its 1,500-character render keeps at least 900 characters for the summary (H5).
  3. *An unaligned start* meets its stopping point within 8 sections (H3; as few as 1). From the offset a stop header gives, the next one is 8 sections on (H3 at 64,000 and 64,500); a more header's offset on a read that began unaligned can meet it sooner (from 8,500: 7, H3).
  4. *Zero-config and unarmed vessels.* DM agentic is off by default, and with it on the default `max_iterations` is 5 with no budget. Each read step counts, so 5 sections use every step and the reply waits for AD-1164's continuation. Not S3's to change.
  5. *Cost on each agentic call that offers `read_page`.* The description grows from 238 to 757 characters (+519, measured in round 1; an estimated 130 tokens at four characters a token). Accepted, because it is the rule's only carrier outside the headers.
  6. *What discards a correct result.* The AD-1148 bound (6,000 characters) keeps the head of a result, and the header is at the head. The 1,500-character chat render also keeps the head. Neither can cut the rule.

---

## Re-verified on the S2 candidate head `d186da29` (2026-12-06, the orchestrator)

The contract was drafted on main `a59f5781`. This branch is stacked on BF-1015 S2's candidate head `d186da29` (S2: 8 commits on main, in review round 2 at this point; its repair may add commits that touch `oracle_service.py`, the S2 tests, the trackers and the S2 contract only).

- **Blocks.** `check_bf1015_s2_blocks.py d186da29 <this contract>`: 4 of 4 SEARCH/REPLACE pairs match once (Section 1: three pairs in `web_agents.py`; Section 2: one pair in `agentic_dispatch.py`) and both files compile.
- **S2's files.** `git diff --numstat a59f5781 d186da29` lists no path under `src/probos/agents/` and no S3 test file. Its `agentic_dispatch.py` entry is `+5/-0` (the import at `:95` and the context key near `:4254`), so every `agentic_dispatch.py` line citation in this contract is one higher, and the anchor text of Section 2's block is unchanged.
- **Trackers.** Section 4's tracker edits are applied on the head the batch has when S3 is frozen (S2's final head), because both slices edit `PROGRESS.md`, `DECISIONS.md` and the ledger pair. The S2 head in `PROGRESS.md` line 3 is the one Section 4 says to put the S3 head above.

---

## Section 10: Round-1 repair (2026-12-06)

**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult b1015s3r1, saved by the orchestrator. Blocks are against committed head `19f5e006`. Section 4's tracker drafts are the round-0 text; the committed trackers take 10.4. Round 2 (consult b1015s3r2) edited S1, T7, T9, C11, B1 and 10.5 in place.

**Decision.** Finding 1: option B (cut variants of the more and stop headers). Findings 2, 3, 4 and 6: text. Finding 5: a test reordering. Finding 7: a deletion.

### 10.1 Source: `src/probos/agents/utility/web_agents.py`

**S1 (finding 2, `:129-131`)**
SEARCH:
```python
#: A section that leaves more to read and reaches or crosses a multiple of this many characters is
#: a stopping point: every 8 sections from offset 0 or from any offset a header gave, and within 8
#: sections from any other start. Stateless, so a later turn that reads on meets the next one 8 on.
```
REPLACE:
```python
#: A section that leaves more to read and reaches or crosses a multiple of this many characters is
#: a stopping point. From offset 0, or from the offset a stop header gave, the next one is 8 sections
#: on; from another start it comes within 8 (test H3). Stateless: a function of the section's
#: start, end and total (_is_stopping_point).
```

**S2 (finding 1, after `:187`)**
SEARCH:
```python
    + " When your reply covers the page, say that you read the retrieved part "
    "in sections, from summaries, and that the page goes on past it.]"
)

_OFFSET_RE = re.compile(r"[0-9]{1,9}")
```
REPLACE:
```python
    + " When your reply covers the page, say that you read the retrieved part "
    "in sections, from summaries, and that the page goes on past it.]"
)
#: BF-1015 S3 round 1 (#1904): on a page the fetch limit cut, ``{total}`` counts the text retrieved.
#: These two say so, and that the page goes on past it; ``_section_header`` picks them when
#: ``outcome.truncated``. BF-889's opening up to "of {total} " and the "offset={end} " text are kept.
_SECTION_HEADER_MORE_FETCH_CUT = (
    "[read_page section: characters {start} to {end} of {total} of the text "
    "retrieved. The fetch limit cut the source, so the page goes on past it. "
    "More follows: call read_page again with the same url and "
    "offset={end} to read the next section. Asked to read, review, summarise "
    "or compare the page? Then read on now, in this turn, to the end or to a "
    "section that says to stop. Stop sooner only when the part you have read "
    "answers the question, and then say how far you read; say so too if "
    "read_page is not among your tools now. " + _SECTION_IS_SUMMARY + "]"
)
_SECTION_HEADER_STOP_FETCH_CUT = (
    "[read_page section: characters {start} to {end} of {total} of the text "
    "retrieved. The fetch limit cut the source, so the page goes on past it. "
    "More follows: call read_page again with the same url and "
    "offset={end} to read the next section. This section is a stopping point: "
    "read no further in this turn. Reply with what you have read, say that you "
    "read up to character {end} of the {total} retrieved, in sections, from "
    "summaries, that the page goes on, and ask whether to read on from "
    "offset={end}. " + _SECTION_IS_SUMMARY + "]"
)

_OFFSET_RE = re.compile(r"[0-9]{1,9}")
```

**S3 (finding 1, `:256-259`)**
SEARCH:
```python
    if not section.reaches_end:
        if _is_stopping_point(section):
            return _SECTION_HEADER_STOP.format(**fields)
        return _SECTION_HEADER_MORE.format(**fields)
```
REPLACE:
```python
    if not section.reaches_end:
        if _is_stopping_point(section):
            if outcome.truncated:
                return _SECTION_HEADER_STOP_FETCH_CUT.format(**fields)
            return _SECTION_HEADER_STOP.format(**fields)
        if outcome.truncated:
            return _SECTION_HEADER_MORE_FETCH_CUT.format(**fields)
        return _SECTION_HEADER_MORE.format(**fields)
```

### 10.2 Tests: `tests/test_bf1015_s3_finish_paged_read.py`

**T1 (docstring, `:3-4`).** SEARCH `Section 3. H1-H7 pin` REPLACE `Section 3. H1-H8 pin`; SEARCH `read_page description. L1-L4 cross` REPLACE `read_page description. L1-L5 cross`.

**T2 (docstring, `:6-7`).** SEARCH `so L1-L4 prove the plumbing` REPLACE `so L1-L5 prove the plumbing`.

**T3 (finding 7, `:90-95`)**
SEARCH:
```python
        self._agent = agent
        self.messages: list[Any] = []

    async def broadcast(self, message: Any, **_kw: Any) -> list[Any]:
        self.messages.append(message)
        result = await self._agent.handle_intent(message)
```
REPLACE:
```python
        self._agent = agent

    async def broadcast(self, message: Any, **_kw: Any) -> list[Any]:
        result = await self._agent.handle_intent(message)
```

**T4 (`_reader`, `:139-141`)**
SEARCH:
```python
def _reader(monkeypatch: pytest.MonkeyPatch, n: int) -> PageReaderAgent:
    """A real PageReaderAgent over an n-character page, summarising each section with ``_SectionSummariser``."""
    agent = _agent(PageReaderAgent, monkeypatch, FetchOutcome(body=_page(n), status_code=200))
```
REPLACE:
```python
def _reader(monkeypatch: pytest.MonkeyPatch, n: int, **fetch: Any) -> PageReaderAgent:
    """A real PageReaderAgent over an n-character page, summarising each section with ``_SectionSummariser``.

    ``fetch`` adds ``FetchOutcome`` fields: L5 passes ``truncated`` and ``total_bytes`` for a page the fetch limit cut.
    """
    agent = _agent(PageReaderAgent, monkeypatch, FetchOutcome(body=_page(n), status_code=200, **fetch))
```

**T5 (H5, `:271-288`)**
SEARCH:
```python
def test_every_header_says_a_section_is_a_summary_and_stays_short() -> None:  # H5
    from probos.agents.utility.web_agents import _SECTION_HEADER_STOP, _SECTION_IS_SUMMARY

    fields = {"start": 999_991_999, "end": 999_999_999, "total": 999_999_999}  # 9 digits: the most _OFFSET_RE allows
    more = _SECTION_HEADER_MORE.format(**fields)
    stop = _SECTION_HEADER_STOP.format(**fields)
    end = _SECTION_HEADER_END.format(**fields)
    fetch_cut = _SECTION_HEADER_END_FETCH_CUT.format(**fields)

    for header in (more, stop, end, fetch_cut):
        assert _SECTION_IS_SUMMARY in header
        assert _CAPABILITY_GAP_RE.search(header) is None, header
        assert len(header) <= 600
    assert _MESH_READ_RENDER_MAX_CHARS - 600 >= 900  # the chat render keeps 900 or more characters of the summary
    for header in (stop, end, fetch_cut):
        assert "in sections, from summaries" in header
    for header in (more, stop):
        assert "offset=999999999 " in header  # BF-889's regex needs the space after the offset
```
REPLACE:
```python
def test_every_header_says_a_section_is_a_summary_and_stays_short() -> None:  # H5
    from probos.agents.utility.web_agents import (
        _SECTION_HEADER_MORE_FETCH_CUT,
        _SECTION_HEADER_STOP,
        _SECTION_HEADER_STOP_FETCH_CUT,
        _SECTION_IS_SUMMARY,
    )

    fields = {"start": 999_991_999, "end": 999_999_999, "total": 999_999_999}  # 9 digits: the most _OFFSET_RE allows
    more = _SECTION_HEADER_MORE.format(**fields)
    stop = _SECTION_HEADER_STOP.format(**fields)
    end = _SECTION_HEADER_END.format(**fields)
    fetch_cut = _SECTION_HEADER_END_FETCH_CUT.format(**fields)
    more_cut = _SECTION_HEADER_MORE_FETCH_CUT.format(**fields)
    stop_cut = _SECTION_HEADER_STOP_FETCH_CUT.format(**fields)

    for header in (more, stop, end, fetch_cut, more_cut, stop_cut):
        assert _SECTION_IS_SUMMARY in header
        assert _CAPABILITY_GAP_RE.search(header) is None, header
        assert len(header) <= 600
    assert _MESH_READ_RENDER_MAX_CHARS - 600 >= 900  # the chat render keeps 900 or more characters of the summary
    for header in (stop, end, fetch_cut, stop_cut):
        assert "in sections, from summaries" in header
    for header in (more, stop, more_cut, stop_cut):
        assert "offset=999999999 " in header  # BF-889's regex needs the space after the offset
```

**T6 (finding 5, H7, `:308-315`)**
SEARCH:
```python
def test_the_description_teaches_the_rule_and_matches_the_reader() -> None:  # H7
    from probos.agents.utility.web_agents import _READ_ON_SECTIONS, _SECTION_IS_SUMMARY, _STOP_EVERY_CHARS

    descriptions = {tool_id: description for tool_id, _intent, _name, description, _schema in _MESH_TOOL_SPECS}
    description = descriptions["read_page"]

    assert description == DESC
    assert f"sections of {_SECTION_CHARS:,} characters" in description
```
REPLACE:
```python
def test_the_description_teaches_the_rule_and_matches_the_reader() -> None:  # H7
    descriptions = {tool_id: description for tool_id, _intent, _name, description, _schema in _MESH_TOOL_SPECS}
    description = descriptions["read_page"]

    assert description == DESC
    # Imported after the equality, so on the base source H7 fails there (round 1).
    from probos.agents.utility.web_agents import _READ_ON_SECTIONS, _SECTION_IS_SUMMARY, _STOP_EVERY_CHARS

    assert f"sections of {_SECTION_CHARS:,} characters" in description
```

**T7 (new H8, after H7, `:318-322`)**
SEARCH:
```python
    assert "in sections, from summaries" in description
    assert _CAPABILITY_GAP_RE.search(DESC) is None


# -- L: the producer-to-model seam,
```
REPLACE:
```python
    assert "in sections, from summaries" in description
    assert _CAPABILITY_GAP_RE.search(DESC) is None


def test_a_page_the_fetch_limit_cut_counts_the_text_retrieved_before_the_end() -> None:  # H8
    text = "x" * 100_000
    cut = FetchOutcome(body="x", truncated=True, total_bytes=2_000_000)

    more = _section_header(_text_section(text, 0), cut)
    stop = _section_header(_text_section(text, 56_000), cut)
    end = _section_header(_text_section(text, 96_000), cut)
    for header in (more, stop):
        assert "of 100000 of the text retrieved. " in header
        assert "The fetch limit cut the source, so the page goes on past it." in header
        assert "of the page text" not in header
    assert _READ_ON_SENTENCE in more
    assert "offset=8000 to read the next section" in more
    assert "stopping point" not in more
    assert "This section is a stopping point: read no further in this turn." in stop
    assert (
        "read up to character 64000 of the 100000 retrieved, in sections, from summaries, "
        "that the page goes on, and ask whether to read on from offset=64000." in stop
    )
    # Imported after the cut checks, so they run without the cut constants.
    from probos.agents.utility.web_agents import (
        _SECTION_HEADER_MORE_FETCH_CUT,
        _SECTION_HEADER_STOP,
        _SECTION_HEADER_STOP_FETCH_CUT,
    )

    assert more == _SECTION_HEADER_MORE_FETCH_CUT.format(start=0, end=8000, total=100000)
    assert stop == _SECTION_HEADER_STOP_FETCH_CUT.format(start=56000, end=64000, total=100000)
    assert end == _SECTION_HEADER_END_FETCH_CUT.format(start=96000, end=100000, total=100000)

    plain = FetchOutcome(body="x")
    assert _section_header(_text_section(text, 56_000), plain) == _SECTION_HEADER_STOP.format(
        start=56000, end=64000, total=100000
    )


# -- L: the producer-to-model seam,
```

**T8 (finding 5, L3, `:367-377`)**
SEARCH:
```python
) -> None:  # L3
    from probos.agents.utility.web_agents import _SECTION_HEADER_STOP

    agent = _reader(monkeypatch, 100_000)  # 100,000 = 12 x 8,000 + 4,000

    # Run 1: the read starts at 0 and the header at 56,000 to 64,000 says to stop.
    first = _PagingLLM(_URL)
    outcome = await _run(monkeypatch, store, 100_000, first, agent=agent, **VESSEL)

    assert [c.get("offset") for c in first.calls] == [None, 8000, 16000, 24000, 32000, 40000, 48000, 56000]
    assert len(first.requests) == 9
```
REPLACE:
```python
) -> None:  # L3
    agent = _reader(monkeypatch, 100_000)  # 100,000 = 12 x 8,000 + 4,000

    # Run 1: the read starts at 0 and the header at 56,000 to 64,000 says to stop.
    first = _PagingLLM(_URL)
    outcome = await _run(monkeypatch, store, 100_000, first, agent=agent, **VESSEL)

    assert [c.get("offset") for c in first.calls] == [None, 8000, 16000, 24000, 32000, 40000, 48000, 56000]
    # Imported after the offsets, so on the base source L3 fails there (round 1).
    from probos.agents.utility.web_agents import _SECTION_HEADER_STOP

    assert len(first.requests) == 9
```

**T9 (new L5, end of file, after `:402-403`)**
SEARCH:
```python
    assert len(llm.requests) == 2
    assert "Stop sooner only when the part you have read answers the question" in llm.requests[1].prompt
```
REPLACE:
```python
    assert len(llm.requests) == 2
    assert "Stop sooner only when the part you have read answers the question" in llm.requests[1].prompt


async def test_a_long_page_the_fetch_limit_cut_stops_with_the_cut_in_the_header(
    monkeypatch: pytest.MonkeyPatch, store: ToolPermissionStore,
) -> None:  # L5
    agent = _reader(monkeypatch, 100_000, truncated=True, total_bytes=2_000_000)
    llm = _PagingLLM(_URL)

    outcome = await _run(monkeypatch, store, 100_000, llm, agent=agent, **VESSEL)

    assert [c.get("offset") for c in llm.calls] == [None, 8000, 16000, 24000, 32000, 40000, 48000, 56000]
    assert len(llm.headers) == 8
    for header in llm.headers:
        assert "The fetch limit cut the source, so the page goes on past it." in header
    # Imported after the cut checks, so they run without the cut constants.
    from probos.agents.utility.web_agents import _SECTION_HEADER_MORE_FETCH_CUT, _SECTION_HEADER_STOP_FETCH_CUT

    for k, header in enumerate(llm.headers[:7]):
        assert header == _SECTION_HEADER_MORE_FETCH_CUT.format(start=8000 * k, end=8000 * (k + 1), total=100_000)
    stop = _SECTION_HEADER_STOP_FETCH_CUT.format(start=56_000, end=64_000, total=100_000)
    assert llm.headers[7] == stop
    assert outcome.final_text == stop
    assert outcome.stopped_reason == "complete"
    assert len(llm.requests) == 9
```

The file ends with 13 functions and 14 cases (L2 has two).

### 10.3 Contract text (this file)

**C1 (`:7`).** SEARCH `**Estimated tests:** 11 new test functions (about 14 cases) in` REPLACE `**Estimated tests:** 13 test functions (14 cases; 11 and 12 at round 0) in`.

**C2 (`:31-32`)**
SEARCH:
```
   - From offset 0, or from any offset a header gave, this is exactly every 8 sections.
   - From any other start it comes within 8 sections.
```
REPLACE:
```
   - From offset 0, or from the offset a stop header gave, the next one is 8 sections on.
   - From another start, such as a more header's offset on a read that began unaligned, it comes within 8 sections (H3).
   - On a page the fetch limit cut, the more and stop headers count the text retrieved and say the page goes on past it (Section 10).
```

**C3 (finding 4, `:79`)**
SEARCH: `- **Outside the budget.** The 8 summariser calls are not counted (`config_models/agentic.py:745-747`). Each sends one section of 8,000 characters (about 2,000 tokens) plus instructions.`
REPLACE: `- **Outside the budget.** The page reader's summariser calls are not counted (`config_models/agentic.py:745-747`). Each sends one section of 8,000 characters (about 2,000 tokens) plus instructions. The default fleet declares two page readers (`startup/agent_fleet.py:103`), each subscribed to the bus (`agent_onboarding.py:231`); the round-1 reviewer's default-fleet probe counted 16 summariser `complete()` calls for 8 reads. Those are invocations; provider round trips were not measured.`

**C4 (finding 3, `:80-83`)**
SEARCH:
```
- **Lowest trust (0.5x, 250,000 tokens).**
  - In the high case the budget binds at n = 8 (261,000).
  - n = 7 fits: 8 x 23,000 + 28 x 1,500 = 226,000.
  - The turn then stops with AD-1208's own notice. Recorded, not changed.
```
REPLACE:
```
- **Lowest trust (0.5x, 250,000 tokens), high case.**
  - After the 8th call (the request for section 8) the estimate is 226,000 (8 x 23,000 + 28 x 1,500), below the budget, so the 8th read runs.
  - The 9th call, the reply after the stop header, takes it to 261,000. While the turn is armed, a response with no tool call and non-empty text completes past the budget (`swe_harness/agentic_loop.py:2108-2119`); a response with a tool call pending stops with `token_budget` (`:2115-2127`). Recorded, not changed.
```

**C5 (`:119-121`, Section 1a's copy of the comment).** Same SEARCH and REPLACE as S1.

**C6 (finding 6, `:191`)**
SEARCH: `Lengths with every field at 9 digits (Builder: H5 measures them; these are the drafter's counts): MORE 488 + 4 x 9 = 524; STOP 409 + 7 x 9 = 472; END 262 + 3 x 9 = 289; FETCH_CUT 374 + 3 x 9 = 401. All are at or under 600.`
REPLACE: `H5 formats each header with its fields at 9 digits and checks it is at most 600 characters. Measured in round 1: MORE 523, STOP 472, END 289, FETCH_CUT 402.`

**C7 (finding 7, `:280`).** SEARCH `` `async def broadcast(self, message, **_kw)` appends the message to `self.messages` and returns `` REPLACE `` `async def broadcast(self, message, **_kw)` returns ``.

**C8 (H5 row, `:305`).** SEARCH `Each of MORE, STOP, END and FETCH_CUT, formatted with` REPLACE `Each of MORE, STOP, END, FETCH_CUT, MORE_FETCH_CUT and STOP_FETCH_CUT, formatted with`. SEARCH `STOP, END and FETCH_CUT contain `"in sections, from summaries"`. MORE and STOP contain` REPLACE `STOP, STOP_FETCH_CUT, END and FETCH_CUT contain `"in sections, from summaries"`. MORE, STOP, MORE_FETCH_CUT and STOP_FETCH_CUT contain`.

**C9 (H8 row, before the L1 row, `:308`).** SEARCH `| L1 | `test_asked_to_read_a_33000_character_page` REPLACE:
```
| H8 | `test_a_page_the_fetch_limit_cut_counts_the_text_retrieved_before_the_end` | 100,000 characters, `FetchOutcome(body="x", truncated=True, total_bytes=2_000_000)`: 0 to 8,000 gets MORE_FETCH_CUT, 56,000 to 64,000 gets STOP_FETCH_CUT, 96,000 to 100,000 gets END_FETCH_CUT. MORE and STOP cut contain "of 100000 of the text retrieved. " and "The fetch limit cut the source, so the page goes on past it.", and not "of the page text". STOP cut asks to say "read up to character 64000 of the 100000 retrieved, in sections, from summaries, that the page goes on". With `FetchOutcome(body="x")` the 56,000 section gets STOP. |
| L1 | `test_asked_to_read_a_33000_character_page
```

**C10 (L5 row, after the L4 row, `:311`).** SEARCH `Nothing in the loop forces a second read. |` REPLACE:
```
Nothing in the loop forces a second read. |
| L5 | `test_a_long_page_the_fetch_limit_cut_stops_with_the_cut_in_the_header` | 100,000 characters, the reader's fetch `truncated=True, total_bytes=2_000_000`, VESSEL: offsets `[None, 8000, ..., 56000]`; headers 1 to 7 equal MORE_FETCH_CUT, header 8 and `final_text` equal STOP_FETCH_CUT for 56,000 to 64,000; `"complete"`, 9 requests. |
```

**C11 (finding 5, B1, `:319`).** SEARCH `- L3 fails: there is no stopping point, so run 1 reads 13 sections (100,000 = 12 x 8,000 + 4,000).` REPLACE:
```
- L3 fails: there is no stopping point, so run 1 reads 13 sections (100,000 = 12 x 8,000 + 4,000).
- H8 fails at its first cut check. L5 fails its offsets (13 reads).
```

**C12 (mutants, `:338-339`).** SEARCH `| M11 | `_section_header` never returns STOP | H2, L3 |` REPLACE `| M11 | `_is_stopping_point` returns False | H2, L3, L5 |`. SEARCH `| M12 | STOP says "you cannot read further in this turn" | H5 |` REPLACE:
```
| M12 | STOP says "you cannot read further in this turn" | H5 |
| M13 | `_section_header`'s stop branch returns STOP when `outcome.truncated` | H8, L5 |
| M14 | `_section_header`'s more branch returns MORE when `outcome.truncated` | H8, L5 |
| M15 | MORE_FETCH_CUT says "of the page text." for "of the text retrieved." | H8 |
| M16 | STOP_FETCH_CUT without "that the page goes on, " | H8 |
| M17 | STOP_FETCH_CUT says "you cannot read further in this turn" | H5 |
```

**C13 (`:379`, Section 4's PROGRESS draft).** The two pairs of P2.

**C14 (finding 2, `:551`).** SEARCH `3. *An unaligned start* meets its stopping point sooner (as few as 1 section, H3). It is never later than 8 sections. Offsets that headers give are aligned.` REPLACE `3. *An unaligned start* meets its stopping point within 8 sections (H3; as few as 1). From the offset a stop header gives, the next one is 8 sections on (H3 at 64,000 and 64,500); a more header's offset on a read that began unaligned can meet it sooner (from 8,500: 7, H3).`

**C15 (finding 6, `:553`).** SEARCH `5. *Cost on every agentic call.* The longer description adds about 420 characters (about 110 tokens) to each call that offers `read_page`.` REPLACE `5. *Cost on each agentic call that offers `read_page`.* The description grows from 238 to 757 characters (+519, measured in round 1; an estimated 130 tokens at four characters a token).`

### 10.4 Trackers

**P1 (`PROGRESS.md:4`).** SEARCH `the end and stop headers ask the reply to say the page was read in sections, from summaries.` REPLACE `the end and stop headers ask the reply to say the page was read in sections, from summaries. On a page the fetch limit cut, the more and stop headers count the text retrieved and say the page goes on past it.`

**P2 (`PROGRESS.md:6`).** SEARCH `At the lowest trust the worst case binds near section 8.` REPLACE `At the lowest trust the high-case estimate passes the 250,000 budget on the reply after section 8; AD-1208 completes an armed turn's reply that has text past the budget.` SEARCH `The description adds about 110 tokens to every agentic call.` REPLACE `The read_page description grows from 238 to 757 characters, an estimated 130 tokens on each agentic call that offers read_page.`

**P3 (`PROGRESS.md:7`).** SEARCH `stop a 100,000-character page at 64,000 and read on in a later turn.` REPLACE `stop a 100,000-character page at 64,000 and read on in a later turn, and stop a page the fetch limit cut at 64,000 with that fact in the stop header.`

**D1 (`DECISIONS.md:18`).** SEARCH `- *Fix 5 at the point of use.* The headers and the description say a section is a summary; no standing order is edited.` REPLACE:
```
- *Fix 5 at the point of use.* The headers and the description say a section is a summary; no standing order is edited.
- *A cut page says so before its end.* On a page the fetch limit cut, the more and stop headers count the text retrieved and say the page goes on past it (`_section_header`). The summariser's input carries BF-807's notice (`_with_truncation_notice`); the header is the text that instructs the reply.
```

Ledger pair: rerun `scripts/gen_ad_ledger.py` (not `--online`) after P1 to P3 and D1; expected diff as in Section 4.

### 10.5 Campaign and checks (after the host frees)

- **Rerun:** M1 to M8, M11 and M12, because `web_agents.py` changes (the line 324 rule), plus M13 to M17. M9 and M10 touch `agentic_dispatch.py`, which is unchanged, so they are not rerun. Record the new campaign of record with the base sha and both source sha256s.
- **Focused tests:** Section 3.4's two pytest commands.
- **Figure checks (no pytest):**
  - `d:/ProbOS/.venv/Scripts/python.exe -c "import probos.agents.utility.web_agents as w; f=dict(start=999991999,end=999999999,total=999999999); print([len(getattr(w,n).format(**f)) for n in ('_SECTION_HEADER_MORE','_SECTION_HEADER_STOP','_SECTION_HEADER_END','_SECTION_HEADER_END_FETCH_CUT','_SECTION_HEADER_MORE_FETCH_CUT','_SECTION_HEADER_STOP_FETCH_CUT')])"`. Expected `[523, 472, 289, 402, 589, 575]`: the first four are the reviewer's measurement, the last two the drafter's count. Above 600 is a hard stop.
  - `d:/ProbOS/.venv/Scripts/python.exe -c "from probos.cognitive.agentic_dispatch import _MESH_TOOL_SPECS as s; print([len(d) for t,_i,_n,d,_s in s if t=='read_page'])"`. Expected `[757]`. If it differs, the Builder reports the figure and C15 and P2 take it.

| Test | Base source (S2 head; S3 not applied) | Committed `19f5e006` + 10.2 only | Repaired head |
|---|---|---|---|
| H5 | ImportError (in-test import) | ImportError (`_SECTION_HEADER_MORE_FETCH_CUT`) | pass |
| H7 | AssertionError at `description == DESC` | pass | pass |
| H8 | AssertionError at the first cut check | AssertionError at the first cut check | pass |
| L3 | AssertionError at the run-1 offsets (13 reads) | pass | pass |
| L5 | AssertionError at the offsets (13 reads) | AssertionError at the cut sentence | pass |
| H1-H4, H6, L1, L2 (x2), L4 | as round 0 | pass | pass |

### 10.6 Verified Against Codebase (2026-12-06, head `19f5e006`)

```
web_agents.py:72      truncated: bool = False
web_agents.py:129-131 the stopping-point comment (S1)
web_agents.py:146-149 header prepended: "the summary is model output and may drop the note"
web_agents.py:180-187 _SECTION_HEADER_END_FETCH_CUT
web_agents.py:241-248 _is_stopping_point
web_agents.py:251-262 _section_header; :260 outcome.truncated read on the END branch
web_agents.py:764,767 _with_truncation_notice into the summariser input; _section_header(section, outcome)
agentic_loop.py:2108-2127 armed completion past budget / token_budget stop
agent_fleet.py:103    ("page_reader", "page_reader", 2)
agent_onboarding.py:231 self._intent_bus.subscribe(
agentic.py:745-747    "calls, and model calls a tool makes itself (read_page, ..." not counted
reply_pipeline.py:119,1588-1596 _MESH_READ_RENDER_MAX_CHARS = 1500; render cut
decomposer.py:52-59   _CAPABILITY_GAP_RE
test_bf889_read_page_sections.py:468,560,588,627 prefix checks end at "of " / "of 5 "
test_bf889_read_page_sections.py:499-502,650-655 truncated reads reach END_FETCH_CUT
test_bf807_truncation_reaches_readers.py: rg '\["result"\]|startswith|More follows' -> no match
PROGRESS.md:4,6,7; DECISIONS.md:18
```
