# AD-1427 S2b3 (#2075): an agent is shown the id of its own recalled episodes that the retraction rule would count, so it can cite `episode:<id>` when it settles

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19

**Status:** drafted; **Oracle: executed 2026-12-19** (results O1 to O15 and Revision notes in section 18; no fenced block changed in the oracle). **Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19, after review round 1: text only (O13 to O15, R7 to R10); no code or test block changed. Revised again after review round 2: text only (R11 to R13); no code or test block changed. Revised again after review round 3: text only (R14); no code or test block changed. **Owning issue:** #2075 (AD-1427), a slice of epic #2073 (AD-1425); the PR says `Refs #2075`. **Dependencies:** the batch S3 + S2b2 of #2075 (head `25223f471b9e9f0d9abec11e9c2753d6087a11cf`, tree `e18106d839643fa53df9ef5b50941df4fbb85dfe`), merged into main first; this contract is anchored on that tree (this worktree, detached at that head and clean). **Size (measured in the oracle, R1):** 89 net lines of code in three modules (`cognitive/retraction_rule.py` 405 -> 460, +55; `cognitive/cognitive_agent.py` 13,605 -> 13,627, +23 -1; `proactive.py` 5,385 -> 5,397, +12) and one new test file of 511 lines (O2): 601 added and 1 removed (600 net), at the 600-line guide, one Builder milestone. Per file: `git diff --cached --numstat 253fb3d4a -- src tests` in the build worktree (equal: `git diff --numstat 253fb3d4a 4e85b6652 -- src tests`, round 3's staged tree). **No new AD or BF number** (AD-1427 is allocated, #2075). **No new config field, EventType, store, tool or module.**

---

## 0. What is decided already, cited and not re-decided

- S2b2 section 17, "Facts for slice 2b3" (`prompts/ad-1427-s2b2-hold-and-list-actions.md:1988`): show `episode:<id>` for the agent's own recalled episodes in the header line beside `[source | verified]`, set by the two own-episode builders and never by the AD-979d peer path; prove flag-off byte equality through `_format_memory_section` for every caller and the proactive path; recommended switch: none new; narrower variant to weigh: ids only for episodes the rule could count. S2b2's rejected list (`:1666`): episode ids were cut out of S2b2 because the recall renderers need their own byte-equal proof.
- S2b1: an `episode:` source counts when `get_by_ids(..., for_evidence=True)` returns it, it is the agent's own, it carries no message anchor and its label is `direct`, `ship_records`, `briefing` or `reflection`; a Captain-labelled `dm`/`feedback` episode counts while `captain_counts` is true (`retraction_rule.py:17-24`, `_episode_reason` `:198-214`). The tool's description already asks for `episode:<id of one of your episodes>` (`belief_conflicts_tool.py:310`) and its schema for `episode:<id>` (`:345`).
- The tool is registered while `belief_revision.open_conflicts_enabled` is true (`belief_conflicts_tool.py:513`), settles nothing while `retraction_rule` is off (`:102`), and is built once at startup with `captain_counts=belief_revision.captain_counts_as_source` (`runtime.py:3810-3817`).
- No EventType is added, so there is no Section 0 of event types.

**Decisions this contract makes (the Architect's, inside the envelope):**

- **D1. Narrow variant: an id is shown exactly where citing it can count.** A recalled episode carries `episode:<id>` when `_episode_reason` (the rule's own function, `retraction_rule.py:216` in the staged tree, base + this slice; `:198` at base) reads it `counted` for the agent's ids under the configured `captain_counts_as_source`. So a message episode (Ward Room, crew DM, chat) shows no id; a Captain-labelled DM or correction shows one only while `captain_counts_as_source` is true, and the setting is what decides; secondhand and unsourced episodes show none. One function decides both what is shown and what counts, so display and rule apply one test (T2, T13); where a recall-time display and a settle-time judgement can still differ: blind spots 1 and 2. Why not every own episode: an id that cannot count invites a citation the rule refuses (in `enforce`, a refused settle) and costs characters for nothing (section 3, Token cost).
- **D2. No new switch.** Ids are shown while `citations_shown(belief_revision)`: `open_conflicts_enabled is True` and `retraction_rule` is the str `shadow` or `enforce`, the exact condition under which the registered tool can settle (T1 checks parity against `register_belief_conflicts_tool` and the rule's mode for all 12 combinations). Ids serve settle alone. An own field would add a row to the config reference, the facade baseline and its count test and the profiles manifest, for a trial the two existing settings already scope.
- **D3. Spelling and place.** In the header line, inside the bracket: `  [direct | verified | episode:<id>] [2 hours ago | ...]`. The id is the whole stored id (`get_by_ids` takes whole ids, `retraction_rule.py:255`), shown only when it is 1 to 64 ASCII letters, digits, `_` or `-` (a `uuid4().hex`, `types.py:696`; a dream reflection's `reflection-<16 hex>`, `dreaming.py:3167`); any other id shows nothing. So the new text class is printable ASCII and cannot break a line, a bracket or a request body (rule o).
- **D4. One legend line, only above a section that shows an id.** `episode:<id> = that memory's id, to cite as a source when you settle a belief conflict.` (its length: O6), inserted after the two `Markers` lines. A section with no id has no legend, so it is byte-equal to the base section (rule k). The tool description is not changed (D5).
- **D5. The tool's description and schema are unchanged.** They already say `episode:<id ...>`; the pins leave 6.75 tokens and 75 characters (`test_ad1427_s2b1...`, S2b2 O14), and any growth is paid on every offered turn, while the legend is paid only where an id is shown.
- **D6. The key is a recall-dict key, as BF-1020 S3's is.** The builders set `mem[EPISODE_CITATION_KEY]` (`"episode_citation"`); the renderer shows a value `is_episode_citation` accepts and ignores any other, as it does for `MEMORY_SOURCE_KEY` (`cognitive_agent.py:10876-10878`). The renderer reads nothing from `self` beyond what it reads now, so AD-979d's holder contract (`test_ad979d_slice2_live_wiring.py:83-96`, `:239`) holds.
- **D7. The conditions are stated once**, in `retraction_rule.py`'s module docstring ("Citable episodes", P-RR1); comments, trackers and the PR point to it.

## 1. Interface (named first)

| Caller | Call | Returns | Errors |
|---|---|---|---|
| both own-episode builders | `citations_shown(belief_revision: Any) -> bool` | True only for `open_conflicts_enabled is True` and `retraction_rule` a str in (`shadow`, `enforce`) | none (getattr; any other value gives False) |
| both own-episode builders | `episode_citation(episode: Any, own_ids: Iterable[str], *, captain_counts: bool) -> str` | `"episode:<id>"` or `""` | catches `Exception`: one WARNING, `""` |
| the renderer | `is_episode_citation(value: Any) -> bool` | True for a `str` (exact type) of `EPISODE_TAG` + an id of the citable form | none |
| constants | `EPISODE_CITATION_KEY = "episode_citation"`, `EPISODE_CITATION_LEGEND` | | |
| LLM agent | reads the memory section | header `[<source> \| <verified> \| episode:<id>]`, the legend once | |
| S4 | may reuse the three functions; needs none | | |

**What S2b3 needs from earlier slices that they do not give: nothing that amends their contracts.** It calls S2b1's private `_episode_reason` from the same module, and `EPISODE_TAG` and `Reason` (`retraction_rule.py:90`, `:110`). The tool, the rule's judgement, its modes and rows are unchanged.

## 2. Problem

After the batch, an agent can settle a held conflict citing `episode:<id>` (S2b1), but no prompt shows it an episode id: the memory section's header is `  [{source} | {verified}]` plus anchors (`cognitive_agent.py:10866-10870`), and neither own-episode builder puts the id in the memory dict (`cognitive_agent.py:12496-12547`, `proactive.py:2229-2250`). An agent that cites an episode invents an id, which reads `not_found` (S2b2 blind spot 2, `:1979`). So the `episode:` path of the rule, and with it `captain_counts_as_source`, has no effect in practice (S2b1 section 19, limit ii).

## 3. Solution (the decision; its conditions are in `retraction_rule.py`'s module docstring only)

- **Builders.** `CognitiveAgent._recall_relevant_memories` (before its loop at `:12495`) and `ProactiveCognitiveLoop._gather_context` (before its loop at `proactive.py:2229`) read `runtime.config.belief_revision` once per recall, compute `citations_shown`, the Captain flag and the agent's ids `(agent id, sovereign id or agent id)` (the same pair the tool passes the rule, `belief_conflicts_tool.py:471-472`; `_mem_id` `:12093`, `_agent_mem_id` `proactive.py:2036`). Per episode, while armed: `episode_citation(ep, ids, captain_counts=...)`, and a non-empty result is set at `mem[EPISODE_CITATION_KEY]`. Off: the branch is not entered, so no key is added and the dicts are the base dicts (T8, T9).
- **The peer path** (`_maybe_cross_agent_recall`, `:12794-12815`) is not edited and builds its dicts literally; T11's census pins that the two builders are the only writers of the key in `src`.
- **Renderer.** `_format_memory_section` (`:10825`): if any memory carries a value `is_episode_citation` accepts, the legend is inserted before the blank line that ends the marker lines (`lines[-1:-1]`, both framings end that block with `""`, `:10838`, `:10847`); each such memory's header becomes `  [{source} | {verified} | {citation}]`. No other line changes.
- **What reaches the model (rule o).** The id text is ASCII `[0-9A-Za-z_-]{1,64}` after `episode:` (checked twice: by `episode_citation` at the builder, by `is_episode_citation` at the renderer); the legend is an ASCII constant. A lone surrogate, a line break, a space, a non-ASCII letter or an over-long id gives no id (T3, T4, T5). No new character class reaches the request body, so no request-body test is added (S2b2's T24 covers the client path for UTF-8 text).
- **Consumers of the rendered text, and what one more token per header does** (census, section 15). Line numbers: the two decision cache rows and the context manifest row cite the staged tree (base + this slice, R11); the other rows cite the base tree `25223f471`, as section 15 does.

  | Consumer | What it reads | Effect of the change |
  |---|---|---|
  | the five callers (`:6457`, `:6684`, `:11227`, `:11568`, `:11777`) | the lines | carry them as built |
  | ANALYZE and COMPOSE (`analyze.py:96-99`, `:324-327`, `:503-506`; `compose.py:476-478`) | `_formatted_memories` whole | embedded, not cut (A2) |
  | AD-1028 attention bid, DM and WR (`_emit`, `:11092-11113`) | `estimate_tokens(text)` of the whole section | cost grows by the added characters / 4; the budget is unbounded unless `memory.attention.enabled` (`:10928-10933`); armed, the section is one bid, so it competes whole, never one episode |
  | AD-1357 ledger (`_ledger.renderer`, `:11103`) | section name and length | length grows |
  | `recall_weighted`'s `context_budget` (`episodic.py:5164`) | episode text characters before rendering | unaffected: no episode drops because of the id |
  | AD-541 cross-check (`:12523-12545`) | event rows vs the episode timestamp | unaffected (sets `verified` before render) |
  | AD-568e faithfulness (`:12972-12989`) | `observation["memories"]` `user_input` | unaffected |
  | AD-607d leak check (`:13028-13048`) | recalled episodes' `user_input` overlap | unaffected |
  | decision cache key, direct message and Ward Room (`_CACHE_KEY_FIELDS` `:13520-13539`, `_compute_cache_key` `:13551-13556`) | allow-listed fields; the memories are the top-level `observation["recent_memories"]` (`:12571`), not allow-listed | unchanged (A3; O13: equal off and armed) |
  | decision cache key, proactive think (same; the memories travel in `params["context_parts"]["recent_memories"]`, `proactive.py:2264`, `:1466`) | `params` is allow-listed, so the memory dicts, the citation included, are hashed | an armed observation whose recall shows an id gets a different key from the same observation without one (A3; O13). Caching is off by default (`cognitive.decision_cache_enabled` `default=False`, `config.py:770-771`; read at `:3999`). Enabled, the effect is a miss where the off observation would have hit. A hit needs the equal key (`:4003`), and the key is the first 16 hex characters of a sha256 over the instructions and the allow-listed fields (`:13553-13556`), so a decision stored without the id is returned for an observation with it, or the reverse, only on a collision of those 16 characters |
  | AD-1357 context manifest, direct message (`record_manifest` calls `:4727`, `:4940`; the manifest's fields `context_manifest.py:383-394`, in `build_manifest` `:362`) | per section `name`, `chars` (`len(text)`, `context_manifest.py:128-136`), `kept`; the recall's episode ids (`note_episodes`, `:211-224`, already the ids, unchanged); `prompt_hash` = MD5 of the user message's first 500 characters (`turn_hash`, `:78-86`) | the `episodic` section's `chars` grows by the added characters; every other manifest field equal in the probe; `prompt_hash` changes only when the first changed character is within the first 500 (O15) |
  | BF-631 diagnostic log (`:12557-12565`) | `source`, `input` | unaffected |
  | source-attribution counters (`:9833-9836`, `:10007-10013`) | `len(memories)` | unaffected |
  | header parsers in `src` | none exist (A1) | |

- **Token cost (measured, section 18 O6 and O14; R2, R7).** Per marked episode: ` | ` + `episode:` + the id = `11 + len(id)` characters. Per section that marks any: the legend, 87 characters + one line break = 88. So a section grows by exactly `sum(11 + len(id) for each marked episode) + 88` when it marks any, and by 0 otherwise (O14: three ids of the shapes below and one unmarked episode, +244 = 43 + 38 + 75 + 88). By id shape, one marked episode (O14, through the real renderer, equal to `_section`):

  | Id shape | `len(id)` | Header | Section |
  |---|---|---|---|
  | `uuid4().hex` (`types.py:696`), the usual stored id | 32 | +43 (`estimate_tokens` about 11, `attention.py:48`, `(len + 3) // 4`) | +131 |
  | dream reflection `reflection-<16 hex>` (`dreaming.py:3167`) | 27 | +38 | +126 |
  | the longest accepted id | 64 | +75 | +163 |

  For 32-character ids, added characters at 0 / 3 / 10 / 50 / 200 marked episodes: 0 / 217 / 518 / 2,238 / 8,688, exactly `43 * n + 88` (0 / 54 / 129 / 559 / 2,172 `estimate_tokens` of the whole section); the bound for any accepted id is `75 * n + 88`. 50 is past any recall's size (tier `k` at most 10, `episodic.py:1234-1237`, 1.5x under DEEP, plus up to 10 anchor recalls in the proactive merge, `proactive.py:2133`): the 4x measure of rule (g). Unmarked episodes cost nothing; an armed agent whose recall has no countable episode pays nothing.
- **Every flag off (rule k).** With `open_conflicts_enabled` false or `retraction_rule` off (the defaults), no builder adds the key (T8 `[*-default]`, `[direct-mode-off]`, `[direct-disabled]`; T9 `[direct-off]`, `[direct-mode-off]`), and the renderer's output for memories without a valid key equals the base section: T5 renders through the holder contract against `_section`, a transcription of the base renderer that T6 anchors to the AD-1028 goldens (captured before this slice); T6 drives the DM (`:11227`) and Ward Room (`:11568`) callers against their goldens byte for byte; T7 the proactive single call (`:11777`); T10 the proactive chain's triage (`:6684`, ANALYZE) and phase 2 (`:6457` via `:6840`, COMPOSE). `test_ad1152_agentic_correlation.py`'s pinned default-off golden (which holds a memory header, its line 760) is in the focused command.
- **Persisted data (rule j).** No stored format changes. Episodes stored before this slice show their id when they count and their id has the citable form; one stored under another id form shows none (it reads as today).
- **Wiring (rule d).** No attach point: the builders read the runtime's config at recall time, the object the runtime builds before any agent; the rule is built from the same config at `runtime.py:3810-3817`. T1 pins that the display condition equals "registered and not off".
- **Privacy.** An id is shown only to its own agent, from its own recall; no other agent's id is shown (the rule's ownership check, `retraction_rule.py:200`). An id pasted into a post names nothing another agent can cite (it reads `not_found` for them).

**Rejected (one line each):**
- Every own episode shows its id: invites citations that read `message`, `secondhand` or `captain_not_counted` and costs characters for nothing (D1; section 3, Token cost).
- An own config field: config reference, facade baseline and count test, profiles manifest, for a scope the two settle settings already give (D2).
- Gating on the tool being offered to the agent (department and rank): needs the offer's permission check in two recall builders; the DM recall already runs for crew alone (`:12005-12007`).
- A description or schema change: paid on every offered turn, against the pin headroom (D5).
- A short id (first 8 hex): the rule looks up whole ids; a prefix lookup is a new read (D3).
- The id on its own line: one more line per episode, and it separates the id from the markers the legend explains.
- Config description text naming the ids: a config file and the config-reference regeneration in this slice for text the module docstring carries (S2b2 O7).

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions (report the numbers; the code commit's are in the header). Every commit body ends with `Refs #2075.`. Subjects follow `#2075: <text> (Refs #2075)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for showing an agent the ids of its own recalled episodes it can cite`. Path: `prompts/ad-1427-s2b3-episode-ids-for-agents.md`.
2. **Apply** section 6, Sections 1 to 4; run section 7's focused command.
3. **Review** (section 10).
4. **Commits.**
   - **Code.** Text: `An agent is shown the id of each recalled episode of its own that the retraction rule would count`. Paths (4): `src/probos/cognitive/retraction_rule.py`, `src/probos/cognitive/cognitive_agent.py`, `src/probos/proactive.py`, `tests/test_ad1427_s2b3_episode_citations.py` (new).
   - **Trackers.** Text: `Trackers: episode ids for agents to cite`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 9), then the PR (section 11).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any ledger status word as a word (open, closed, staged, deferred, retired, superseded, landed, shipped, postponed, withdrawn, abandoned; write "pending"). The flag name `open_conflicts_enabled` may appear. New source and test text avoids the three substrings: no "prefix", "suffix", "fixture" (the test file imports the golden helpers through `tests.test_ad1028_context_assembler`, not their module path, which holds that word), "close", "resolve", no `pytest.fixture`, no `LogCaptureFixture` annotation (`caplog: Any`). **Comments added to `cognitive_agent.py` must not name `_maybe_cross_agent_recall`, `_recall_confidence_probe` or `recall_confidence_gating_enabled`, nor contain `f"Ward Room`**: source-scan tests index the first occurrence of those strings in `_recall_relevant_memories` (rule l, section 7).

## 5. Application: may and may not

- **May:** apply section 6's blocks; run the focused command, the preflight, `gen_ad_ledger.py` (then `--check`), `git diff --check`, and the mutation reruns section 7 names if a file differs from the campaign of record.
- **May not:** edit `config/system.yaml`, `ui/`, any `config_models/` file, `runtime.py`, `agentic_dispatch.py`, `tools/belief_conflicts_tool.py`, `open_conflicts.py`, `divergence_conflicts.py`, `agent_working_memory.py`, `episodic.py`, `bridge_alerts.py`, any existing test file, or any file not in section 4. Do not read or write `%LOCALAPPDATA%\ProbOS\data`. Do not arm a flag.
- **Hard stops (to the Architect):** a SEARCH that does not match exactly once; a focused test red outside the new file; a premise assert in the new file red (a recall that does not return the stored episode: report which case and what came back); a red preflight check; a mutant marked killed that survives.

## 6. Implementation

### Section 1: the rule module (`src/probos/cognitive/retraction_rule.py`, 4 blocks)

**P-RR1** (module docstring: the conditions, stated once). SEARCH:

```python
  source text. A row the EventLog does not write (the call raises or returns no row id) is logged at WARNING; the
  store's outcome stands, and the tool's answer says the row was not written.
- **Readers of the rows.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
```

REPLACE:

```python
  source text. A row the EventLog does not write (the call raises or returns no row id) is logged at WARNING; the
  store's outcome stands, and the tool's answer says the row was not written.
- **Citable episodes** (AD-1427 S2b3). While ``citations_shown`` is true for ``belief_revision``
  (``open_conflicts_enabled`` is True and ``retraction_rule`` is ``shadow`` or ``enforce``), the two recall builders
  of an agent's own episodes (``CognitiveAgent._recall_relevant_memories`` and
  ``ProactiveCognitiveLoop._gather_context``) set ``EPISODE_CITATION_KEY`` on a recalled episode to
  ``episode_citation``'s value: ``episode:<id>`` when "An episode" above reads it ``counted`` for that agent's ids at
  recall time under ``captain_counts_as_source``, and its id is 1 to 64 ASCII letters, digits, ``_`` or ``-``; no
  key otherwise. ``CognitiveAgent._format_memory_section`` shows a value ``is_episode_citation`` accepts in that
  episode's header line, ``[direct | verified | episode:<id>]``, and ``EPISODE_CITATION_LEGEND`` once after the marker
  lines of a section that shows one; with no such value the section is as before. The settlement is judged by
  ``judge`` on the stores as they are at settle time, so an episode removed or marked in between reads as it reads
  then. The AD-979d peer recall sets no citation.
- **Readers of the rows.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
```

**P-RR2** (import). SEARCH:

```python
import json
import logging
import os
from collections.abc import Callable, Iterable, Mapping
```

REPLACE:

```python
import json
import logging
import os
import re
from collections.abc import Callable, Iterable, Mapping
```

**P-RR3** (constants). SEARCH:

```python
_UNRESTRICTED_READER = "captain"  # records_store._UNRESTRICTED_READER: read_entry applies no gate to it
_MAX_EVENT_DIGITS = 18
```

REPLACE:

```python
_UNRESTRICTED_READER = "captain"  # records_store._UNRESTRICTED_READER: read_entry applies no gate to it
_MAX_EVENT_DIGITS = 18
# AD-1427 S2b3: the recall memory key the own-episode builders set, the line a memory section shows once when an
# episode in it carries a citation, the form of an id shown, and the modes that settle (docstring, "Citable episodes").
EPISODE_CITATION_KEY = "episode_citation"
EPISODE_CITATION_LEGEND = "episode:<id> = that memory's id, to cite as a source when you settle a belief conflict."
_CITABLE_ID = re.compile(r"[0-9A-Za-z_-]{1,64}")
_CITING_MODES = ("shadow", "enforce")
```

**P-RR4** (the three functions, after `_episode_reason`). SEARCH:

```python
    if label == MemorySource.UNKNOWN.value:
        return Reason.NO_SOURCE_RECORDED
    return Reason.COUNTED if label in _COUNTED_LABELS else Reason.UNRECOGNISED_LABEL


class RetractionRule:
```

REPLACE:

```python
    if label == MemorySource.UNKNOWN.value:
        return Reason.NO_SOURCE_RECORDED
    return Reason.COUNTED if label in _COUNTED_LABELS else Reason.UNRECOGNISED_LABEL


def citations_shown(belief_revision: Any) -> bool:
    """AD-1427 S2b3: True when ``belief_revision.open_conflicts_enabled`` is True and its ``retraction_rule`` is the
    str ``shadow`` or ``enforce``; False for any other value, for None and for an object without those attributes."""
    mode = getattr(belief_revision, "retraction_rule", None)
    return (
        getattr(belief_revision, "open_conflicts_enabled", None) is True
        and type(mode) is str
        and mode in _CITING_MODES
    )


def episode_citation(episode: Any, own_ids: Iterable[str], *, captain_counts: bool) -> str:
    """AD-1427 S2b3: ``episode:<id>`` when ``_episode_reason`` reads ``episode`` counted for the non-empty str items of
    ``own_ids`` with ``captain_counts is True`` and the id has ``_CITABLE_ID``'s form; "" otherwise. A failure to judge
    the episode is logged at WARNING and gives ""."""
    try:
        episode_id = getattr(episode, "id", None)
        if type(episode_id) is not str or _CITABLE_ID.fullmatch(episode_id) is None:
            return ""
        own = frozenset(item for item in own_ids if isinstance(item, str) and item)
        if _episode_reason(episode, own, captain_counts is True) is not Reason.COUNTED:
            return ""
    except Exception:
        logger.warning("AD-1427: a recalled episode could not be judged for its citation; no id is shown", exc_info=True)
        return ""
    return EPISODE_TAG + episode_id


def is_episode_citation(value: Any) -> bool:
    """AD-1427 S2b3: True for a ``str`` (exactly) made of ``EPISODE_TAG`` and an id of ``_CITABLE_ID``'s form."""
    return (
        type(value) is str
        and value.startswith(EPISODE_TAG)
        and _CITABLE_ID.fullmatch(value[len(EPISODE_TAG):]) is not None
    )


class RetractionRule:
```

### Section 2: the direct-message builder and the renderer (`src/probos/cognitive/cognitive_agent.py`, 3 blocks)

**P-CA1** (renderer, legend). SEARCH:

```python
        # BF-1020 S3 (#1931): at use, as _sensorium_situation_ward_room_activity imports reader_line
        from probos.ward_room.cut_notice import MEMORY_SOURCE_KEY

        for mem in memories:
```

REPLACE:

```python
        # BF-1020 S3 (#1931): at use, as _sensorium_situation_ward_room_activity imports reader_line
        from probos.ward_room.cut_notice import MEMORY_SOURCE_KEY
        # AD-1427 S2b3 (#2075): at use, as above. A value is_episode_citation refuses adds nothing, so a section with
        # no citation is the section as before (retraction_rule.py, "Citable episodes").
        from probos.cognitive.retraction_rule import EPISODE_CITATION_KEY, EPISODE_CITATION_LEGEND, is_episode_citation

        if any(is_episode_citation(mem.get(EPISODE_CITATION_KEY)) for mem in memories):
            lines[-1:-1] = [EPISODE_CITATION_LEGEND]

        for mem in memories:
```

**P-CA2** (renderer, header). SEARCH:

```python
            source = mem.get("source", "direct")
            verified = "verified" if mem.get("verified") else "unverified"
            header = f"  [{source} | {verified}]"
```

REPLACE:

```python
            source = mem.get("source", "direct")
            verified = "verified" if mem.get("verified") else "unverified"
            citation = mem.get(EPISODE_CITATION_KEY)
            if is_episode_citation(citation):
                header = f"  [{source} | {verified} | {citation}]"
            else:
                header = f"  [{source} | {verified}]"
```

**P-CA3** (the direct-message builder; two hunks in one block pair, SEARCH and REPLACE each match once). SEARCH:

```python
                _outcome_refs_on = _recall_outcome_refs_on(self._runtime)
                # BF-1020 S3 (#1931): at use, as _sensorium_situation_ward_room_activity imports reader_line
                from probos.ward_room.cut_notice import MEMORY_SOURCE_KEY, episode_source_notice

                for ep in episodes:
```

REPLACE:

```python
                _outcome_refs_on = _recall_outcome_refs_on(self._runtime)
                # BF-1020 S3 (#1931): at use, as _sensorium_situation_ward_room_activity imports reader_line
                from probos.ward_room.cut_notice import MEMORY_SOURCE_KEY, episode_source_notice
                # AD-1427 S2b3 (#2075): an episode the retraction rule would count carries its citation while
                # citations_shown is true (retraction_rule.py, "Citable episodes"); otherwise no key is added.
                from probos.cognitive.retraction_rule import EPISODE_CITATION_KEY, citations_shown, episode_citation

                _belief = getattr(getattr(self._runtime, "config", None), "belief_revision", None)
                _cite = citations_shown(_belief)
                _cite_captain = getattr(_belief, "captain_counts_as_source", None) is True
                _cite_ids = (self.id, _mem_id)

                for ep in episodes:
```

**P-CA4.** SEARCH:

```python
                    source_line = episode_source_notice(ep, 200)
                    if source_line:
                        mem[MEMORY_SOURCE_KEY] = source_line

                    # AD-541 Pillar 1: Cross-check against EventLog
```

REPLACE:

```python
                    source_line = episode_source_notice(ep, 200)
                    if source_line:
                        mem[MEMORY_SOURCE_KEY] = source_line
                    if _cite:
                        _citation = episode_citation(ep, _cite_ids, captain_counts=_cite_captain)
                        if _citation:
                            mem[EPISODE_CITATION_KEY] = _citation

                    # AD-541 Pillar 1: Cross-check against EventLog
```

### Section 3: the proactive builder (`src/probos/proactive.py`, 2 blocks; S3's hunks are at `:3617-3644` and `:4151-4175`, not touched)

**P-PR1.** SEARCH:

```python
                    memory_list = []
                    for ep in episodes:
                        mem = {
                            "input": (ep.user_input[:500] + " [trimmed]") if ep.user_input and len(ep.user_input) > 500 else (ep.user_input or ""),
```

REPLACE:

```python
                    memory_list = []
                    # AD-1427 S2b3 (#2075): the citation, as CognitiveAgent._recall_relevant_memories sets it
                    # (retraction_rule.py, "Citable episodes"); otherwise no key is added.
                    from probos.cognitive.retraction_rule import EPISODE_CITATION_KEY, citations_shown, episode_citation

                    _belief = getattr(getattr(rt, "config", None), "belief_revision", None)
                    _cite = citations_shown(_belief)
                    _cite_captain = getattr(_belief, "captain_counts_as_source", None) is True
                    _cite_ids = (agent.id, _agent_mem_id)
                    for ep in episodes:
                        mem = {
                            "input": (ep.user_input[:500] + " [trimmed]") if ep.user_input and len(ep.user_input) > 500 else (ep.user_input or ""),
```

**P-PR2.** SEARCH:

```python
                        source_line = episode_source_notice(ep, 500)
                        if source_line:
                            mem[MEMORY_SOURCE_KEY] = source_line
                        memory_list.append(mem)
```

REPLACE:

```python
                        source_line = episode_source_notice(ep, 500)
                        if source_line:
                            mem[MEMORY_SOURCE_KEY] = source_line
                        if _cite:
                            _citation = episode_citation(ep, _cite_ids, captain_counts=_cite_captain)
                            if _citation:
                                mem[EPISODE_CITATION_KEY] = _citation
                        memory_list.append(mem)
```

### Section 4: the tests (`tests/test_ad1427_s2b3_episode_citations.py`, new file, full text; ASCII only: every non-ASCII character is an eight-digit escape, S2b2 O32)

```python
"""AD-1427 S2b3 (#2075): an agent is shown the id of its own recalled episodes that the retraction rule would count.

The switch against the registered tool; each episode kind against the real rule on a real EpisodicMemory; the inputs of
episode_citation and is_episode_citation; the memory section byte-equal to the base section without a citation,
through the renderer, the AD-1028 goldens of the direct message and Ward Room prompts, the proactive prompt and the
proactive chain's ANALYZE and COMPOSE steps; both own-episode recall builders off and armed; the census of the key's
writers; and the chain from a recalled episode shown with its id, through the agentic executor and the registry, to a
settlement row that counts it. No LLM runs.
"""

from __future__ import annotations

import ast
import logging
import re
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.open_conflicts import ConflictState
from probos.cognitive.retraction_rule import (
    EPISODE_CITATION_KEY,
    EPISODE_CITATION_LEGEND,
    Reason,
    citations_shown,
    episode_citation,
    is_episode_citation,
)
from probos.cognitive.source_governance import RetrievalStrategy, compute_source_framing
from probos.cognitive.sub_task import SubTaskType
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import BeliefRevisionConfig, SystemConfig
from probos.tools.belief_conflicts_tool import TOOL_ID, register_belief_conflicts_tool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.registry import ToolRegistry
from probos.types import IntentMessage, LLMResponse, RecallScore
from probos.ward_room.cut_notice import MEMORY_SOURCE_KEY
from tests.test_ad1028_context_assembler import (
    _GOLDEN_DIR,
    dm_observation,
    make_dm_agent,
    make_wr_agent,
    wr_observation,
)
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_ad1427_s2b1_settle_and_retraction_rule import (
    BONES,
    BONES_UUID,
    EPISODES,
    _bare,
    _episode,
    _settle,
    _stores,
)
from tests.test_bf1020_s3_episode_sources import _chain_agent, _Recaller
from tests.test_proactive import _make_loop, _make_mock_agent, _make_mock_runtime

BY_ID = {episode.id: episode for episode in EPISODES}
CITE = "episode:" + "0123456789abcdef" * 2  # a stored id's usual form: uuid4().hex, 32 characters (types.py:696)
MARKERS = "[verified] = corroborated by ship's log, [unverified] = not yet corroborated."
QUESTION = "Which coolant figure is right?"
_CITABLE = re.compile(r"episode:[0-9A-Za-z_-]{1,64}")
PLAIN = {"input": "Loop 4 reads 44 C.", "reflection": "", "source": "direct", "verified": True}
ANCHORED = {
    "input": "", "reflection": "Heard of a variance.", "source": "secondhand", "verified": False, "age": "2 hours",
    "anchor_channel": "engineering", "anchor_department": "engineering", "anchor_participants": "Reyes",
    "anchor_trigger": "duty_cycle", MEMORY_SOURCE_KEY: "[source: your post 1a2b3c4d.]",
}
NOT_CITATIONS: dict[str, Any] = {
    "none": None, "empty": "", "int": 7, "mock": MagicMock(), "tag-alone": "episode:", "id-65": "episode:" + "a" * 65,
    "space": "episode:ep 1", "newline": "episode:ep\n1", "trailing-newline": "episode:ep-1\n",
    "record": "record:manuals/coolant.md", "upper-tag": "EPISODE:ep-1", "lead-space": " episode:ep-1",
    "colon-in-id": "episode:ep:1", "surrogate": "episode:\U0000d800", "non-ascii": "episode:\U000000e9",
    "str-subclass": type("_Text", (str,), {})("episode:ep-1"),
}
CITATIONS = {"uuid-hex": CITE, "one": "episode:a", "id-64": "episode:" + "a" * 64, "dash-underscore": "episode:ep_1-A"}


def _armed(mode: str = "shadow", *, captain: bool = False, enabled: bool = True) -> BeliefRevisionConfig:
    return BeliefRevisionConfig(open_conflicts_enabled=enabled, retraction_rule=mode, captain_counts_as_source=captain)


def _cites(memory: dict[str, Any]) -> bool:
    value = memory.get(EPISODE_CITATION_KEY)
    return type(value) is str and _CITABLE.fullmatch(value) is not None


def _section(memories: list[dict[str, Any]], framing: Any = None) -> list[str]:
    """The memory section as the base renderer builds it (cognitive_agent.py:10825-10889 at 25223f471, transcribed,
    for memories with no AD-1226 ref), with this slice's decision for a valid citation: the id in its header and the
    legend once after the marker lines. Without a citation this is the base section: T6 holds it to the AD-1028
    goldens, captured from the renderer before this slice."""
    guard = CognitiveAgent._confabulation_guard
    if framing:
        lines = [framing.header, framing.instruction, guard(framing.authority)]
    else:
        lines = [
            "=== SHIP MEMORY (your experiences aboard this vessel) ===",
            "These are YOUR experiences. Do NOT confuse with training knowledge.",
            guard(None),
        ]
    legend = [EPISODE_CITATION_LEGEND] if any(_cites(memory) for memory in memories) else []
    lines += ["Markers: [direct] = you experienced it, [secondhand] = you heard about it.", MARKERS, *legend, ""]
    forms = (("anchor_channel", "{}"), ("anchor_department", "{} dept"), ("anchor_participants", "with {}"),
             ("anchor_trigger", "re: {}"))
    for memory in memories:
        parts = [f"{memory['age']} ago"] if memory.get("age") else []
        parts += [form.format(memory[key]) for key, form in forms if memory.get(key)]
        verified = "verified" if memory.get("verified") else "unverified"
        cited = f" | {memory[EPISODE_CITATION_KEY]}" if _cites(memory) else ""
        header = f"  [{memory.get('source', 'direct')} | {verified}{cited}]"
        lines.append(header + (f" [{' | '.join(parts)}]" if parts else ""))
        lines.append(f"    {memory.get('input', '') or memory.get('reflection', '')}")
        source_line = memory.get(MEMORY_SOURCE_KEY)
        if type(source_line) is str and source_line:
            lines.append(f"    {source_line}")
    return [*lines, "", "=== END SHIP MEMORY ==="]


def _without_age(memories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The memories without AD-502's age (a clock reading), for comparisons across two recalls."""
    return [{key: value for key, value in memory.items() if key != "age"} for memory in memories]


async def _dm_recall(memory: Any, belief: BeliefRevisionConfig | None = None) -> list[dict[str, Any]]:
    """BONES's real recall for a direct message, as tests/test_bf1020_s3_episode_sources.py drives it."""
    config = SystemConfig() if belief is None else SystemConfig(belief_revision=belief)
    runtime = SimpleNamespace(config=config, episodic_memory=memory, ontology=None, registry=None)
    agent = _Recaller.__new__(_Recaller)
    agent.id, agent.sovereign_id, agent.agent_type, agent._runtime = BONES, BONES_UUID, "recall_test", runtime
    agent._question_classifier = agent._retrieval_strategy_selector = agent._spreading_activation = None
    intent = IntentMessage(intent="direct_message", params={"text": QUESTION}, target_agent_id=BONES)
    with patch("probos.crew_utils.is_crew_agent", return_value=True):
        observation = await agent._recall_relevant_memories(intent, {"intent": "direct_message", "params": intent.params})
    return _without_age(observation.get("recent_memories") or [])


async def _gathered(episode: Any, belief: BeliefRevisionConfig | None) -> dict[str, Any]:
    """The real proactive context for BONES, the ranking call returning ``episode`` (as tests/test_proactive.py drives
    _gather_context); with ``belief`` None the runtime's config stays the MagicMock it is there."""
    agent = _make_mock_agent(agent_id=BONES)
    agent.sovereign_id = BONES_UUID
    rt = _make_mock_runtime(agents=[agent])
    if belief is not None:
        rt.config.belief_revision = belief
    rt.episodic_memory.count_for_agent = AsyncMock(return_value=1)
    rt.episodic_memory.recall_weighted = AsyncMock(return_value=[RecallScore(episode=episode, composite_score=0.5)])
    loop = _make_loop()
    loop.set_runtime(rt)
    return await loop._gather_context(agent, 0.7)


async def _read_back(tmp_path: Path, episode_id: str) -> Any:
    """The episode as a real EpisodicMemory stores it and reads it back."""
    async with _stores(tmp_path, episodes=(BY_ID[episode_id],)) as s:
        [episode] = await s.memory.get_by_ids([episode_id])
    return episode


# --- T1: the switch is the tool's ability to settle -----------------------------------------------------------------


@pytest.mark.parametrize("captain", [False, True], ids=["captain-false", "captain-true"])
@pytest.mark.parametrize("mode", ["off", "shadow", "enforce"])
@pytest.mark.parametrize("enabled", [True, False], ids=["enabled", "disabled"])
def test_citations_are_shown_exactly_while_the_registered_tool_can_settle(enabled: bool, mode: str, captain: bool) -> None:
    belief = _armed(mode, captain=captain, enabled=enabled)
    rule = _bare(mode, captain=captain)
    registered = register_belief_conflicts_tool(
        ToolRegistry(), enabled=belief.open_conflicts_enabled, agents=MagicMock(), rule=rule,
    )
    assert citations_shown(belief) is (registered and rule.mode != "off")
    assert citations_shown(SystemConfig(belief_revision=belief).belief_revision) is citations_shown(belief)


@pytest.mark.parametrize("belief", [
    None, MagicMock(), SimpleNamespace(),
    SimpleNamespace(open_conflicts_enabled=1, retraction_rule="shadow"),
    SimpleNamespace(open_conflicts_enabled="true", retraction_rule="enforce"),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule="SHADOW"),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule="shadow "),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule="armed"),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule=["shadow"]),
    SimpleNamespace(open_conflicts_enabled=True, retraction_rule=MagicMock()),
], ids=["none", "mock", "bare", "one-not-true", "str-true", "upper-mode", "spaced-mode", "unknown-mode", "list-mode",
        "mock-mode"])
def test_no_citation_is_shown_for_a_value_that_is_not_the_armed_setting(belief: Any) -> None:
    assert citations_shown(belief) is False


# --- T2: shown exactly where the real rule counts ------------------------------------------------------------------


@pytest.mark.parametrize("captain", [False, True], ids=["captain-false", "captain-true"])
async def test_an_episode_shows_its_citation_exactly_when_the_rule_counts_it(tmp_path: Path, captain: bool) -> None:
    ids = [episode.id for episode in EPISODES]
    async with _stores(tmp_path, episodes=EPISODES) as s:
        read = await s.memory.get_by_ids(ids, for_evidence=True)
        judgement = await s.rule("shadow", captain=captain).judge(BONES, (BONES, BONES_UUID), [f"episode:{i}" for i in ids])
    assert [episode.id for episode in read] == ids  # premise: each episode reads back as the rule reads it
    shown = {episode.id: episode_citation(episode, (BONES, BONES_UUID), captain_counts=captain) for episode in read}
    counted = {verdict.source_id[len("episode:"):] for verdict in judgement.verdicts if verdict.reason is Reason.COUNTED}
    expected = {"ep-direct", "ep-captain-dm", "ep-captain-feedback"} if captain else {"ep-direct"}
    assert {i for i, citation in shown.items() if citation} == counted == expected
    assert all(citation in ("", f"episode:{i}") for i, citation in shown.items())


# --- T3, T4: inputs (rule e) ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("episode_id", "shown"), [
    ("a" * 64, True), (uuid.UUID(int=1).hex, True), (str(uuid.UUID(int=1)), True), ("ep_1-A", True),
    ("reflection-0123456789abcdef", True),
    ("a" * 65, False), ("", False), (" ", False), ("ep 1", False), ("ep\n1", False), ("ep-1\n", False),
    ("ep:1", False), ("ep.1", False), ("\U000000e91", False), ("\U0000d800", False),
], ids=["id-64", "uuid-hex", "uuid-dashed", "dash-underscore", "reflection", "id-65", "empty", "blank", "space",
        "newline", "trailing-newline", "colon", "dot", "non-ascii", "surrogate"])
def test_an_episode_id_is_shown_only_in_the_citable_form(episode_id: str, shown: bool) -> None:
    episode = _episode(episode_id, channel="duty_report")
    assert episode_citation(episode, (BONES_UUID,), captain_counts=False) == (f"episode:{episode_id}" if shown else "")


class _Unreadable:
    id = "ep-1"

    @property
    def agent_ids(self) -> list[str]:
        raise RuntimeError("unreadable")


@pytest.mark.parametrize(("episode", "own_ids", "warned"), [
    (SimpleNamespace(id=None, agent_ids=[BONES_UUID], anchors=None, source="direct"), (BONES_UUID,), 0),
    (SimpleNamespace(id=7, agent_ids=[BONES_UUID], anchors=None, source="direct"), (BONES_UUID,), 0),
    (SimpleNamespace(id=MagicMock(), agent_ids=[BONES_UUID], anchors=None, source="direct"), (BONES_UUID,), 0),
    (_episode("ep-1"), (), 0),
    (_episode("ep-1"), (None, 5, ""), 0),
    (_episode("ep-1"), ("someone-else",), 0),
    (SimpleNamespace(id="ep-1", agent_ids=BONES_UUID, anchors=None, source="direct"), (BONES_UUID,), 0),
    (_episode("ep-1"), None, 1),
    (_Unreadable(), (BONES_UUID,), 1),
], ids=["id-none", "id-int", "id-mock", "no-own-ids", "own-ids-not-text", "another-agent", "agent-ids-a-str",
        "own-ids-none", "raising"])
def test_an_episode_that_is_not_the_agents_own_or_cannot_be_judged_shows_nothing(
    episode: Any, own_ids: Any, warned: int, caplog: Any,
) -> None:
    caplog.set_level(logging.WARNING, logger="probos.cognitive.retraction_rule")
    assert episode_citation(episode, own_ids, captain_counts=True) == ""
    assert len([record for record in caplog.records if record.levelno == logging.WARNING]) == warned


@pytest.mark.parametrize(("value", "expected"), [
    *((value, False) for value in NOT_CITATIONS.values()), *((value, True) for value in CITATIONS.values()),
], ids=[*NOT_CITATIONS, *CITATIONS])
def test_a_value_is_a_citation_only_in_the_citable_form(value: Any, expected: bool) -> None:
    assert is_episode_citation(value) is expected


# --- T5 to T7, T10: the renderer and its five callers (rule k) ------------------------------------------------------


@pytest.mark.parametrize("framed", [False, True], ids=["unframed", "framed"])
def test_the_memory_section_is_the_base_section_without_a_citation_and_adds_the_id_and_the_legend_with_one(
    framed: bool,
) -> None:
    """Rendered through AD-979d's holder contract: an object with ``_confabulation_guard`` and ``_runtime`` alone."""
    framing = compute_source_framing(strategy=RetrievalStrategy.NONE) if framed else None
    holder = SimpleNamespace(_confabulation_guard=CognitiveAgent._confabulation_guard, _runtime=None)

    def render(memories: list[dict[str, Any]]) -> list[str]:
        return CognitiveAgent._format_memory_section(holder, memories, source_framing=framing)

    base = render([PLAIN, ANCHORED])
    assert base == _section([PLAIN, ANCHORED], framing) and EPISODE_CITATION_LEGEND not in base
    for name, value in NOT_CITATIONS.items():
        assert render([{**PLAIN, EPISODE_CITATION_KEY: value}, ANCHORED]) == base, name
    one = [PLAIN, {**ANCHORED, EPISODE_CITATION_KEY: CITE}]
    cited = render(one)
    assert cited == _section(one, framing) and len(cited) == len(base) + 1
    at = cited.index(MARKERS)
    assert cited[at + 1 : at + 3] == [EPISODE_CITATION_LEGEND, ""] and cited.count(EPISODE_CITATION_LEGEND) == 1
    [header] = [line for line in cited if CITE in line]
    assert header == (
        f"  [secondhand | unverified | {CITE}] [2 hours ago | engineering | engineering dept | with Reyes | re: duty_cycle]"
    )
    assert len(header) - len(header.replace(f" | {CITE}", "")) == 43  # " | " and the 40-character citation
    both = [{**PLAIN, EPISODE_CITATION_KEY: "episode:ep-1"}, {**ANCHORED, EPISODE_CITATION_KEY: CITE}]
    assert render(both) == _section(both, framing) and render(both).count(EPISODE_CITATION_LEGEND) == 1
    assert EPISODE_CITATION_LEGEND.isascii() and EPISODE_CITATION_LEGEND.isprintable()
    assert len(EPISODE_CITATION_LEGEND) == 87


@pytest.mark.parametrize("path", ["dm", "wr"])
async def test_the_direct_message_and_ward_room_prompts_are_their_goldens_without_a_citation_and_cite_with_one(
    path: str,
) -> None:
    make, observe = (make_dm_agent, dm_observation) if path == "dm" else (make_wr_agent, wr_observation)
    golden = (_GOLDEN_DIR / f"{path}_golden.txt").read_text(encoding="utf-8")
    observation = observe()
    base_block = "\n".join(_section(observation["recent_memories"]))
    assert golden.count(base_block) == 1  # the transcription is the base renderer
    assert await make()._build_user_message(observation) == golden
    cited = observe()
    cited["recent_memories"][0][EPISODE_CITATION_KEY] = CITE
    cited_block = "\n".join(_section(cited["recent_memories"]))
    assert f"  [direct | verified | {CITE}]" in cited_block
    assert await make()._build_user_message(cited) == golden.replace(base_block, cited_block)


async def test_the_proactive_prompt_changes_by_the_cited_section_alone() -> None:
    def think(memories: list[dict[str, Any]]) -> dict[str, Any]:
        return {"intent": "proactive_think", "params": {
            "trust_score": 0.7, "agency_level": "suggestive", "rank": "ensign",
            "context_parts": {"recent_memories": memories},
        }}

    plain_memories = [PLAIN, ANCHORED]
    cited_memories = [PLAIN, {**ANCHORED, EPISODE_CITATION_KEY: CITE}]
    plain = await make_dm_agent()._build_user_message(think(plain_memories))
    cited = await make_dm_agent()._build_user_message(think(cited_memories))
    base_block, cited_block = "\n".join(_section(plain_memories)), "\n".join(_section(cited_memories))
    assert plain.count(base_block) == 1 and CITE not in plain and EPISODE_CITATION_LEGEND not in plain
    assert cited == plain.replace(base_block, cited_block)


@pytest.mark.parametrize("armed", [False, True], ids=["off", "armed"])
async def test_the_proactive_chain_shows_analyze_and_compose_the_section_its_context_holds(
    tmp_path: Path, armed: bool,
) -> None:
    """The real _gather_context builds the memory, the real perceive and _recall_relevant_memories carry it to the top
    level, and the real _execute_chain_with_intent_routing formats it for ANALYZE (triage, cognitive_agent.py:6684) and
    again for COMPOSE (phase 2, :6457 through :6840), as tests/test_bf1020_s3_episode_sources.py drives it."""
    episode = await _read_back(tmp_path, "ep-direct")
    context = await _gathered(episode, _armed() if armed else None)
    memories, framing = context["recent_memories"], context.get("_source_framing")
    chain_agent, steps = _chain_agent()
    message = IntentMessage(
        intent="proactive_think", params={"context_parts": context, "trust_score": 0.7}, target_agent_id=BONES,
    )
    observation = await chain_agent.perceive(message)
    observation = await chain_agent._recall_relevant_memories(message, observation)
    await chain_agent._execute_chain_with_intent_routing(observation)
    [analyzed] = steps[SubTaskType.ANALYZE].memories
    [composed] = steps[SubTaskType.COMPOSE].memories
    assert analyzed == composed == "\n".join(_section(memories, framing))
    assert ("| episode:ep-direct]" in analyzed) is armed and (EPISODE_CITATION_LEGEND in analyzed) is armed


# --- T8, T9: the two builders, off and armed -----------------------------------------------------------------------


@pytest.mark.parametrize(("episode_id", "belief", "shown"), [
    ("ep-direct", None, False),
    ("ep-direct", {"mode": "off"}, False),
    ("ep-direct", {"enabled": False}, False),
    ("ep-direct", {}, True),
    ("ep-direct", {"mode": "enforce"}, True),
    ("ep-crew-dm", {}, False),
    ("ep-secondhand", {}, False),
    ("ep-captain-dm", {"mode": "enforce"}, False),
    ("ep-captain-dm", {"mode": "enforce", "captain": True}, True),
], ids=["direct-default", "direct-mode-off", "direct-disabled", "direct-shadow", "direct-enforce", "crew-dm",
        "secondhand", "captain-dm-not-counted", "captain-dm-counted"])
async def test_the_direct_message_recall_sets_the_citation_only_while_armed_and_on_an_episode_the_rule_counts(
    tmp_path: Path, episode_id: str, belief: dict[str, Any] | None, shown: bool,
) -> None:
    async with _stores(tmp_path, episodes=(BY_ID[episode_id],)) as s:
        base = await _dm_recall(s.memory)
        recalled = await _dm_recall(s.memory, None if belief is None else _armed(**belief))
    assert [memory["input"] for memory in base] == [f"coolant reading {episode_id}"]  # premise: the episode is recalled
    assert all(EPISODE_CITATION_KEY not in memory for memory in base)
    assert recalled == ([{**base[0], EPISODE_CITATION_KEY: f"episode:{episode_id}"}] if shown else base)


@pytest.mark.parametrize(("episode_id", "belief", "shown"), [
    ("ep-direct", None, False),
    ("ep-direct", {"mode": "off"}, False),
    ("ep-direct", {}, True),
    ("ep-crew-dm", {}, False),
    ("ep-captain-dm", {}, False),
    ("ep-captain-dm", {"captain": True}, True),
], ids=["direct-off", "direct-mode-off", "direct-armed", "crew-dm", "captain-dm-not-counted", "captain-dm-counted"])
async def test_the_proactive_recall_sets_the_citation_as_the_direct_message_recall_does(
    tmp_path: Path, episode_id: str, belief: dict[str, Any] | None, shown: bool,
) -> None:
    episode = await _read_back(tmp_path, episode_id)
    [base] = _without_age((await _gathered(episode, None))["recent_memories"])
    case = _without_age((await _gathered(episode, None if belief is None else _armed(**belief)))["recent_memories"])
    assert base["input"] == f"coolant reading {episode_id}" and EPISODE_CITATION_KEY not in base  # premise
    assert case == [{**base, EPISODE_CITATION_KEY: f"episode:{episode_id}"} if shown else base]


# --- T11: the writers of the key (rule i) --------------------------------------------------------------------------


def test_only_the_two_own_episode_recall_builders_set_the_citation_key() -> None:
    """Every assignment in src to a subscript keyed by EPISODE_CITATION_KEY, by file and function, and every file that
    spells the key's value as a literal. The two own-episode builders are the only writers, so the AD-979d peer recall
    and every other memory dict carry no citation; a new writer changes this set and is added here with its reason.
    Files that name neither are not parsed."""
    root = Path(__file__).parents[1] / "src" / "probos"
    writers: set[tuple[str, str]] = set()
    spelled: set[str] = set()
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        name = path.relative_to(root).as_posix()
        if '"episode_citation"' in text:
            spelled.add(name)
        if "EPISODE_CITATION_KEY" not in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Assign) and any(
                    isinstance(target, ast.Subscript) and isinstance(target.slice, ast.Name)
                    and target.slice.id == "EPISODE_CITATION_KEY"
                    for target in inner.targets
                ):
                    writers.add((name, node.name))
    assert writers == {("cognitive/cognitive_agent.py", "_recall_relevant_memories"), ("proactive.py", "_gather_context")}
    assert spelled == {"cognitive/retraction_rule.py"}


# --- T12, T13: shown, cited, counted (rule h) ----------------------------------------------------------------------


class _CiteLLM:
    """Settles the held conflict citing the first episode citation in the prompt it is sent, then answers."""

    def __init__(self, conflict_id: str) -> None:
        self.conflict_id, self.requests, self.cited = conflict_id, [], None

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            found = re.search(r"\| (episode:[0-9A-Za-z_-]{1,64})\]", request.prompt)
            self.cited = found.group(1) if found else None
            sources = [self.cited] if self.cited else []
            call = ToolCallRequest(name=TOOL_ID, arguments=_settle(self.conflict_id, sources=sources), id="cite-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="settled", tokens_used=1, content_blocks=[TextBlock(text="settled")])


async def test_an_agent_shown_its_episode_id_cites_it_and_the_settlement_counts_it_through_the_executor(
    tmp_path: Path,
) -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _stores(tmp_path, episodes=(BY_ID["ep-direct"],)) as s:
            memories = await _dm_recall(s.memory, _armed("enforce"))
            section = "\n".join(make_dm_agent()._format_memory_section(memories))
            cid = s.hold()
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))
            llm = _CiteLLM(cid)
            outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
                agent_id=BONES, instructions="Work the task.", task_text=f"{section}\n\nSettle the held conflict.",
                runtime=_agentic_runtime(tool_registry=registry, permission_store=permissions),
                department="medical", rank="ensign", max_iterations=3, tier="standard",
            )
            entry = s.bones.working_memory.held_conflicts.get(cid)
            rows = await s.rows()
    finally:
        await permissions.stop()
    assert "| episode:ep-direct]" in section and EPISODE_CITATION_LEGEND in section
    assert llm.cited == "episode:ep-direct"
    assert outcome.stopped_reason == "complete" and outcome.denied_tools == []
    assert (entry.state, entry.kept.value) == (ConflictState.SETTLED, "other")
    assert rows[-1]["data"]["sources"] == [["episode:ep-direct", "episode", "counted"]]


@pytest.mark.parametrize(("episode_id", "captain", "reason"), [
    ("ep-direct", False, "counted"),
    ("ep-crew-dm", False, "message"),
    ("ep-ward", False, "message"),
    ("ep-secondhand", False, "secondhand"),
    ("ep-unsourced", False, "no_source_recorded"),
    ("ep-captain-dm", False, "captain_not_counted"),
    ("ep-captain-dm", True, "counted"),
    ("ep-captain-feedback", True, "counted"),
], ids=["direct", "crew-dm", "ward-room", "secondhand", "unsourced", "captain-dm-not-counted", "captain-dm-counted",
        "captain-feedback-counted"])
async def test_an_episode_is_shown_with_its_id_exactly_when_citing_it_counts(
    tmp_path: Path, episode_id: str, captain: bool, reason: str,
) -> None:
    """The agent cites the episode's real id whether or not it was shown (as an agent that had it from elsewhere
    would), so the rule's verdict is read for every kind."""
    async with _stores(tmp_path, episodes=(BY_ID[episode_id],)) as s:
        memories = await _dm_recall(s.memory, _armed("enforce", captain=captain))
        section = "\n".join(make_dm_agent()._format_memory_section(memories))
        cid = s.hold()
        registry = ToolRegistry()
        rule = s.rule("enforce", captain=captain)
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=rule)
        settled = await registry.check_and_invoke(
            BONES, TOOL_ID, _settle(cid, sources=[f"episode:{episode_id}"]), agent_department="medical",
        )
        rows = await s.rows()
    assert [memory["input"] for memory in memories] == [f"coolant reading {episode_id}"]  # premise: recalled
    shown = f" | episode:{episode_id}]" in section
    assert rows[-1]["data"]["sources"] == [[f"episode:{episode_id}", "episode", reason]]
    assert shown is (reason == "counted") and (EPISODE_CITATION_LEGEND in section) is shown
    assert (settled.error is None) is (reason == "counted")  # enforce: adopting the other claim needs a counted source
```

## 7. Checks and mutation table

**Rule (l): every value this slice adds or whose meaning changes, grepped in `tests/` and `src/` (2026-12-19, this tree):**

| Literal or value | Hits | Disposition |
|---|---|---|
| `EPISODE_CITATION_KEY`, `"episode_citation"`, `citations_shown`, `is_episode_citation`, `EPISODE_CITATION_LEGEND` | one test function *name* holding `per_episode_citation` (`test_bf939_shared_attachment_ownership.py:329`), no use | unaffected |
| the header `[<source> \| <verified>]` | `test_ad567b_anchor_recall.py:359`, `:379`; `test_ad979d_slice2_live_wiring.py:240`; `test_bf189_chain_memory_context.py:29`; `test_provenance_boundary.py:110`, `:112` (positional, `test_structure_order`); `test_bf934_s3_intended_actions_ledger.py:282`; `test_memory_integrity.py:284`, `:290`, `:304`, `:341-342` (the last two read standing-orders text); `test_ad1226_recall_artifact.py:260`; goldens `dm_golden.txt:11`, `:13`, `wr_golden.txt:14`, `ad1152_agentic_off_golden.json:760` | every one renders memories without the key (or default config): unchanged, all in the focused command |
| `_format_memory_section` called by tests | 15 files (`Grep _format_memory_section tests`): `test_source_governance`, `test_self_monitoring`, `test_provenance_boundary`, `test_memory_integrity`, `test_bf950_oracle_result_age`, `test_bf189_chain_memory_context`, `test_bf1020_s1_cut_notices`, `test_bf1020_s3_episode_sources`, `test_ad979d_slice2_live_wiring`, `test_ad666_sensorium`, `test_ad588_telemetry_introspection`, `test_ad575_self_awareness`, `test_ad567b_anchor_recall`, `test_ad1226_recall_artifact`, `test_ad1030_salience` | in the focused command |
| AD-979d holder (`CognitiveAgent._format_memory_section(holder, ...)`, holder with `id`, `_runtime`, `_confabulation_guard`) | `test_ad979d_slice2_live_wiring.py:83-96`, `:239` | the renderer reads nothing more from `self`; T5 renders through such a holder |
| source scans of `_recall_relevant_memories` | `test_ad584_recall_qa_fix.py:347-373` (`f"Ward Room` absent, `ward_room_notification` present); `test_ad979d_slice2_live_wiring.py:191-199` (first index of `_maybe_cross_agent_recall` after the guard); `test_ad981b_recall_confidence_gating.py:246-254` (first `recall_confidence_gating_enabled` before first `_recall_confidence_probe`) | the added comments name none of these strings (section 4); green |
| source scans of `proactive.py` | `test_ad591_quality_aware_budget.py:375-417` (`recall_weighted` kwargs), `test_bf164_stale_unread_dm.py:62-89`, `test_bf874_dm_callsign_and_fail_closed.py:568-582` (marker stripping calls), `test_bf925_event_log_window.py:123`, `test_combo_a_ad576b_retry.py:19-54`, `test_bf949_notebook_reader_identity.py:41`, `test_ad1025b_path_anchoring.py:65` | none reads the edited lines; `test_ad591`, `test_bf874` in the focused command |
| AD-1028 golden helpers and goldens | `test_ad1028_context_assembler.py:64-77`; importers `test_ad1029`, `test_ad1030`, `test_ad1031` (reads the golden dir), `test_ad1032`, `test_ad1035`, `test_ad1036`, `test_ad1038`, `test_ad1227`, `test_ad1270`, `test_ad1357` | memories without the key: unchanged; `test_ad1028`, `test_ad1029`, `test_ad1031` in the focused command |
| `retraction_rule` module | `test_ad1427_s2b1...`, `test_ad1427_s2b2...`, `test_ad1270e1_config_facade.py` (the field name), `test_ad1152...:381-383` (config defaults) | no field changes; S2b1's, S2b2's and `test_ad1152` in the focused command |
| imported test helpers | `tests.test_ad1028_context_assembler`, `tests.test_ad1139_oracle_query_tool`, `tests.test_ad1427_s2b1...`, `tests.test_bf1020_s3_episode_sources`, `tests.test_proactive` | imported, not edited; each is in the focused command so a change to a helper shows here |
| S3 (`proactive.py` shared) | `tests/test_ad1427_s3_alert_hold.py` | in the focused command |

**Focused command** (one process; the oracle's result: O5, its one skip S2b1's symbolic-link case on this host):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2b3_episode_citations.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1427_s2b2_hold_and_list_actions.py tests/test_ad1427_s3_alert_hold.py tests/test_ad1028_context_assembler.py tests/test_ad1029_attention_faculty.py tests/test_ad1031_camera_bid.py tests/test_bf1020_s3_episode_sources.py tests/test_bf1020_s1_cut_notices.py tests/test_ad979d_slice2_live_wiring.py tests/test_ad981b_recall_confidence_gating.py tests/test_ad584_recall_qa_fix.py tests/test_ad591_quality_aware_budget.py tests/test_bf874_dm_callsign_and_fail_closed.py tests/test_provenance_boundary.py tests/test_memory_integrity.py tests/test_ad567b_anchor_recall.py tests/test_bf189_chain_memory_context.py tests/test_ad1226_recall_artifact.py tests/test_bf934_s3_intended_actions_ledger.py tests/test_source_governance.py tests/test_self_monitoring.py tests/test_bf950_oracle_result_age.py tests/test_ad666_sensorium.py tests/test_ad588_telemetry_introspection.py tests/test_ad575_self_awareness.py tests/test_ad1030_salience.py tests/test_proactive.py tests/test_ad1152_agentic_correlation.py -n 0 -q --timeout=120
```

Neighbours, one separate run (import of `probos.cognitive.retraction_rule` from two modules): `tests/test_ad1270b_architecture_fitness.py tests/test_layer_boundaries.py` (the oracle's result: O5).

**Mutation table: campaign of record** (executed 2026-12-19 on `G:\tmp\arch-oracle-2075s2b3`: base `cd6d61b90` (tree `a9b3a3d48`) with this contract's blocks; results: section 18 O7). Its identity is the four files of section 4 equal to this contract's blocks; the bridge denies hashing, so the orchestrator records their sha256 from the oracle tree. If the Builder's file differs from the campaign's: `retraction_rule.py` reruns M1 to M9, M19; `cognitive_agent.py` M10 to M15, M20, M21; `proactive.py` M16 to M18; the test file all.

| # | File and mutant | Killer |
|---|---|---|
| M1 | rule `citations_shown`: `type(mode) is str and mode in _CITING_MODES` -> `mode != "off"` | T1b `[unknown-mode]`, `[mock-mode]` |
| M2 | rule `citations_shown`: `... is True` -> `bool(getattr(belief_revision, "open_conflicts_enabled", None))` | T1b `[one-not-true]`, `[str-true]` |
| M3 | rule `episode_citation`: the reason check removed | T2, T13 `[crew-dm]` |
| M4 | rule `episode_citation`: `captain_counts is True` -> `True` | T2 `[captain-false]`, T13 `[captain-dm-not-counted]` |
| M5 | rule `episode_citation`: `fullmatch` -> `match` | T3a `[id-65]`, `[trailing-newline]` |
| M6 | rule `_CITABLE_ID`: `{1,64}` -> `{1,}` | T3a `[id-65]`, T4 `[id-65]` |
| M7 | rule `episode_citation`: `except Exception` -> `except ZeroDivisionError` | T3b `[raising]`, `[own-ids-none]` |
| M8 | rule `is_episode_citation`: the id check removed | T4 `[tag-alone]`, `[space]`; T5 |
| M9 | rule `is_episode_citation`: `type(value) is str` -> `isinstance(value, str)` | T4 `[str-subclass]` |
| M10 | renderer: legend unconditional (`if any(...)` -> `if True`) | T6 `[dm]` (golden), T5, T7 |
| M11 | renderer: legend after the blank (`lines[-1:-1] = [...]` -> `lines.append(...)`) | T5, T6 |
| M12 | renderer: header check `is_episode_citation(citation)` -> `citation` | T5 (`mock`, `record`, `id-65` values) |
| M13 | DM builder: `if _cite:` -> `if True:` | T8 `[direct-default]`, `[direct-mode-off]` |
| M14 | DM builder: `_cite_ids = (self.id,)` | T8 `[direct-shadow]`, T12 |
| M15 | DM builder: `captain_counts=True` | T8 `[captain-dm-not-counted]`, T13 `[captain-dm-not-counted]` |
| M16 | proactive builder: `if _cite:` -> `if True:` | T9 `[direct-off]`, T10 `[off]` |
| M17 | proactive builder: `captain_counts=True` | T9 `[captain-dm-not-counted]` |
| M18 | proactive builder: the assignment removed | T9 `[direct-armed]`, T10 `[armed]` |
| M19 | rule `episode_citation`: returns `episode_id` without the tag | T2, T3a, T12 |
| M20 | renderer: the citation after the anchors (`header += f" [{citation}]"` after the anchor bracket) | T5, T6 |
| M21 | peer path (`_maybe_cross_agent_recall`): `mem[EPISODE_CITATION_KEY] = "episode:x"` added | T11 |

## 8. Phases (the orchestrator; checkpoint after each)

1. After the batch S3 + S2b2 merges, merge main into the branch (the base tree is `e18106d83`).
2. Builder: section 6, Sections 1 to 4; the focused command; report counts.
3. The trackers (P-T1, P-T2, after section 11; the date and the oracle's counts substituted); `scripts/gen_ad_ledger.py`, then `--check`; the preflight; `git diff --check`.
4. Diff Reviewer (section 10); repair; commit (section 4).
5. Broad gate once, with S4 if batched (section 9); push; one PR (section 11).

## 9. Gate (main session only)

1. Merge main first; a base that moves after the gate invalidates it.
2. Run the focused command on the frozen candidate (with S4's if batched, as one consolidated check).
3. `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label 2075-s2b3 --receipt logs/gates/2075-s2b3.receipt.json` (with S4: `--label 2075-s2b3-s4`). The preflight's nine checks: this slice changes the **AD ledger** (trackers, regenerated) and the **compile** set (three modules); **import origin** and **architecture fitness** see two at-use imports of `probos.cognitive.retraction_rule` (from `cognitive/cognitive_agent.py` and from `proactive.py`, which already imports `probos.cognitive.*` at module level, `proactive.py:45-52`) and one of the standard-library `re` (expected green, not executed); **config reference**, **config profiles** and **config facade** unchanged (no field); **store registry** unchanged (no store); **seam contracts** unchanged (`docs/development/seams/*.yaml` names none of the changed functions, A6).

## 10. Review (`git diff --cached`)

Brief the reviewer with these properties. The consumers that must accept the change: the LLM agent that reads the memory section, and the retraction rule that judges what it cites.

1. With `open_conflicts_enabled` false or `retraction_rule` off, no builder adds a key and every caller's memory section is byte-equal to the base (T5, T6 against the goldens, T7, T8, T9, T10; `test_ad1152`'s default-off golden).
2. An id is shown exactly when `judge` would count that episode for that agent with the same Captain setting, through one shared function (`_episode_reason`); T2 checks it against the real rule on a real store, T13 through recall, render, registry and rule; where a recall-time display and a settle-time judgement can still differ: blind spots 1 and 2.
3. What is shown is printable ASCII: `episode:` plus 1 to 64 of `[0-9A-Za-z_-]`, checked at the builder and again at the renderer; the legend is an ASCII constant; no other line changes.
4. The AD-979d peer path is not in the diff and builds its dicts literally; T11 pins the two builders as the only writers.
5. The renderer reads nothing from `self` it did not read before (AD-979d holder contract).
6. No change to the tool, its description, schema, registration or offer; the rule's judgement, modes and rows; config; `runtime.py`.
7. Every public sentence added (the docstring bullet, the three function docstrings, the comments, P-T1, P-T2, section 11) is no stronger than a cited line; the public-text scan finds no fix, clos or resolv substring; tracker and PR text hold no ledger status word.
8. The comments in `cognitive_agent.py` do not name the strings the three source-scan tests index (section 4).
9. Cost: section 3's Token cost bullet and table (O6, O14); what reads the rendered section and what reads episode text before rendering: section 3's consumer table. The decision cache key: section 3's table, A3 and blind spot 8.

## 11. PR body

```markdown
#2075 (AD-1427 slice 2b3): an agent is shown the id of each recalled episode of its own that the retraction rule would count, so it can cite `episode:<id>` when it settles a held belief conflict. Every setting stays off.

- Armed (`belief_revision.open_conflicts_enabled` true and `retraction_rule` shadow or enforce), the memory section shows `episode:<id>` in such an episode's header line, `[direct | verified | episode:<id>]`, and one line saying what the id is for. Message episodes, secondhand and unsourced ones show none; Captain-labelled direct messages and corrections show one when `captain_counts_as_source` is true. The AD-979d peer recall shows none.
- Off, every memory section is byte-equal to before (tested against the AD-1028 goldens and through each caller).
- Conditions: the module docstring of `cognitive/retraction_rule.py`, "Citable episodes". Contract: `prompts/ad-1427-s2b3-episode-ids-for-agents.md`.
- The tool, the rule's judgement, its modes and rows, and config are unchanged.

Tests: `tests/test_ad1427_s2b3_episode_citations.py` (15 functions, 100 cases).

Refs #2075

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

### Section 6 of the build: trackers (P-T1, P-T2)

Each SEARCH is the heading and its blank line; each REPLACE keeps it, so this entry lands above S2b2's.

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`; the counts are the oracle's):

```markdown
# ProbOS Progress

**AD-1427 S2b3 (YYYY-MM-DD), #2075 -- an agent is shown the id of each recalled episode of its own that the retraction rule would count, so it can cite `episode:<id>` when it settles, behind the settings that are off.**
- **Change.** While `belief_revision.open_conflicts_enabled` is true and `belief_revision.retraction_rule` is `shadow` or `enforce`, the two recall builders of an agent's own episodes (`CognitiveAgent._recall_relevant_memories`, `ProactiveCognitiveLoop._gather_context`) mark a recalled episode the rule would count, and the memory section shows its id in the episode's header line (`[direct | verified | episode:<id>]`) with one line saying what the id is for. Captain-labelled direct messages and corrections are marked when `captain_counts_as_source` is true; the AD-979d peer recall marks none. `cognitive/retraction_rule.py` gains `citations_shown`, `episode_citation` and `is_episode_citation`. Conditions: that module's docstring, "Citable episodes". Contract `prompts/ad-1427-s2b3-episode-ids-for-agents.md`.
- **The Captain sees.** Nothing while either setting is at its default: the memory sections are byte-equal to before. Armed, crew prompts show `episode:<id>` on recalled episodes that can count. A settlement row in `/log belief_revision` shows its detail (outcome, side kept, judgement and counted sources); its cited sources with each one's reason (`counted`, or `not_found` for an invented or vanished id) are in the row's data, read through an agent's `event_log_query` answer or the `data` column of the EventLog's `events` table; `/log` does not show a row's data. Cost: 11 characters plus the id's length per marked episode (43, about 11 tokens, for the usual 32-character id) and one line of 87 characters per memory section that marks any.
- Tests `tests/test_ad1427_s2b3_episode_citations.py` (15 functions, 100 cases, new).

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1427 S2b3 -- an agent can cite its own recalled episodes by id (YYYY-MM-DD, #2075)
- **Shown where citing counts.** A recalled episode of the agent's own shows `episode:<id>` exactly when the retraction rule would count it for that agent at recall time: one function decides both. Message episodes, secondhand and unsourced ones show none; a Captain-labelled direct message or correction shows one when `captain_counts_as_source` is true, so that setting is what decides. Conditions: `cognitive/retraction_rule.py`, "Citable episodes".
- **No new switch.** Ids are shown while the tool can settle (`open_conflicts_enabled` true, `retraction_rule` shadow or enforce): they serve settle alone.
- **Form.** The whole id inside the header bracket, `[direct | verified | episode:<id>]`, only when it is 1 to 64 ASCII letters, digits, `_` or `-`; one legend line, only in a section that shows an id, so a section without one is as before. The tool's description and schema are unchanged.
- **Rejected.** Ids on every own episode (citations that cannot count, 11 characters plus the id each, 43 for a 32-character id); an own config field; gating on the tool's offer; a description change (paid on every offered turn); a short id (the rule looks up whole ids); the id on its own line.

```

## 12. What this does not change

- The tool `belief_conflicts`: actions, description, schema, registration, offer and permission level.
- The retraction rule's judgement, modes, rows and the Captain field's meaning; `runtime.py`.
- The AD-979d peer recall, AD-541's cross-check, AD-1226's produced line, BF-1020 S3's source line, the AD-1426 `corroboration_query` tool.
- Recall selection and its budgets (`recall_weighted`, tier `k`, `context_budget`), the attention assembler.
- Config: no field; nothing in `config/system.yaml`; no flag armed.
- Settlement by record or reader and the crash-safe freeze (S4); the alert hold (S3); S1's renderer hardening and the printability of `conflict_id` (#2075's follow-up list); the AD-541 reader.

## 13. Tracking

- `PROGRESS.md`, `DECISIONS.md` (section 11's P-T1, P-T2); the ledger pair regenerated by `gen_ad_ledger.py`.
- #2075: after the merge the orchestrator ticks 2b3 on the slicing comment and notes that `captain_counts_as_source` now has an effect (its pending Captain decision is S2b1's, unchanged).

## 14. Acceptance criteria

- Off (either setting at its default), every caller of `_format_memory_section` renders a section byte-equal to the base: the DM and Ward Room prompts equal their AD-1028 goldens (T6), the proactive single call changes by nothing (T7), the proactive chain's ANALYZE and COMPOSE show the base section (T10 `[off]`), and neither builder adds a key (T8, T9).
- Armed, a recalled own episode shows `episode:<id>` exactly when the rule counts it, for every episode kind and both Captain settings (T2, T8, T9, T13); the legend shows once per section that shows an id (T5, T13).
- An agent shown its episode id cites it through the agentic executor and the settlement counts it (T12).
- The display condition equals "the registered tool can settle" for all 12 setting combinations, and is False for every other value (T1).
- Ids outside the citable form, other agents' episodes and unjudgeable episodes show nothing; a failure to judge is logged once at WARNING (T3); only exact `str` values of the form are citations (T4).
- The two own-episode builders are the only writers of the key in `src` (T11).
- The new cases pass and every focused file stays green.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-19, `25223f471`, tree `e18106d83`; this worktree, detached and clean)

```
Grep "def _format_memory_section|_format_memory_section\(" src
  cognitive_agent.py:6457, :6684 (chain: _execute_sub_task_chain, _execute_chain_with_intent_routing), :10825 (def),
  :11227 (DM), :11568 (WR), :11777 (proactive single call)
Read cognitive_agent.py:10825-10889
  :10838/:10847 marker block ends with ""; :10850 at-use import of MEMORY_SOURCE_KEY; :10866-10870 header;
  :10876-10878 source line only for a non-empty str; :10884 _format_produced_line(getattr(self, "_runtime", None), mem)
Read cognitive_agent.py:12470-12549  own-episode DM builder; :12493 at-use import; :12496-12500 mem; :12519-12521
  MEMORY_SOURCE_KEY set; :12524 verified; :12549 observation["recent_memories"]
Grep "_mem_id\s*=" src  -> cognitive_agent.py:12093 sovereign_id or self.id; proactive.py:2036 _agent_mem_id
Read cognitive_agent.py:12794-12816  AD-979d peer dicts built literally (source secondhand, verified False)
Read cognitive_agent.py:12576-12583  peer dicts appended to recent_memories when cross_agent_recall_enabled
Read cognitive_agent.py:11985-11996  proactive_think carries context_parts recent_memories and _source_framing
Grep "_execute_sub_task_chain" cognitive_agent.py -> :6840-6841 phase 2 with seed_results (formats at :6457)
Read proactive.py:2222-2252  proactive builder; :2229 loop; :2247-2249 MEMORY_SOURCE_KEY; :2252 context
git diff 480f7ed..HEAD -- src/probos/proactive.py  -> S3 hunks at :3617-3644, :4151-4175 only
Read types.py:693-708  Episode.id uuid4().hex (:696); source "direct" (:708); MemorySource :517-524
Read retraction_rule.py:1-160, :196-283  docstring; EPISODE_TAG :90; _COUNTED_LABELS :93-96; Reason :110-124;
  _episode_reason :198-214; judge :239-248; get_by_ids(..., for_evidence=True) :255
Grep "own_ids|judge\(" belief_conflicts_tool.py -> :471-472 (agent_id, sovereign_id or agent_id)
Read belief_conflicts_tool.py:299-322 description (:310 episode:<id of one of your episodes>), :345 schema; :502-525 register
Read runtime.py:3798-3818  rule built once from config (mode, captain_counts)
Read config_models/knowledge.py:447-477  the three belief_revision fields
Read episodic.py:2443-2495  get_by_ids; for_evidence drops self-contradicted and security anomalies
Grep "context_budget" episodic.py -> :1234-1237 tiers (k 3/5/8/10), :5164 character budget on episode text
Read cognitive_agent.py:11092-11113  _emit: one AttentionBid per section, token_cost=estimate_tokens(text)
Read cognitive_agent.py:10918-10933  unbounded budget unless memory.attention.enabled
Read attention.py:46-48  estimate_tokens = max(1, (len + 3) // 4)
Grep "_formatted_memories" src -> analyze.py:96-99, :324-327, :503-506; compose.py:476-478 (whole, no cut)
Read cognitive_agent.py:12947-13048  faithfulness reads observation["memories"]; leak check reads recalled episodes
--- R8/R9 evidence, re-read in the staged tree (base + this slice, the build tree ad1427d), R11 ---
Read cognitive_agent.py:13520-13556  _CACHE_KEY_FIELDS :13520-13539 without recent_memories, params allow-listed;
  BF-864 ceiling comment :13541-13549; _compute_cache_key :13551-13556, sha256 of instructions + fields, [:16]
Read cognitive_agent.py:3998-4005  cache consulted only when enabled (:3999); a hit needs the equal key (:4003)
Read cognitive_agent.py:12571  observation["recent_memories"] = memory_list (top level)
Read config.py:770-771  cognitive.decision_cache_enabled default=False
Read proactive.py:1466, :2264  proactive memories in params["context_parts"]["recent_memories"]
Read context_manifest.py:78-86, :128-148, :211-224, :362-395  turn_hash first 500 chars (:86); section chars =
  len(text) (:129); episode ids from note_episodes; build_manifest :362, its fields :383-394; record_manifest
  :398, called at cognitive_agent.py:4727, :4940 (file not edited by this slice: base and staged equal)
Read dreaming.py:3166-3167  reflection episode id "reflection-<16 hex>"
Read agentic_dispatch.py:3729-3741  belief_conflicts offered at WRITE when registered
Read cognitive_agent.py:12005-12007  DM recall runs for crew agents only
Read tests/fixtures/ad1028_golden/_capture_golden.py:45-130, dm_golden.txt, wr_golden.txt
Read tests/test_ad1028_context_assembler.py:28-35  imports dm_observation, make_dm_agent, make_wr_agent,
  wr_observation; _GOLDEN_DIR :35
Read tests/test_bf1020_s3_episode_sources.py:109-139, :385-449  _Recaller, _recall, _chain_agent, chain test
Read tests/test_proactive.py:82-170  _make_mock_agent (sovereign_id ""), _make_mock_runtime (config MagicMock)
Read tests/test_ad1427_s2b1_settle_and_retraction_rule.py:78-194, :660-710  BONES, BONES_UUID, EPISODES, _episode,
  _bare, _settle, _stores (s.memory, s.rule, s.rows, s.hold, s.bones, s.agents), _turn
Grep "_agentic_runtime" tests/test_ad1139_oracle_query_tool.py -> :231
Read tests/test_ad979d_slice2_live_wiring.py:83-96, :185-199, :239  holder; source scan
Read tests/test_ad981b_recall_confidence_gating.py:245-254; tests/test_ad584_recall_qa_fix.py:345-373  source scans
Grep "\| (un)?verified\]" tests -> the hits in section 7
Grep "BeliefRevisionConfig" src -> config.py:110 (exported), :3962 (SystemConfig.belief_revision)
Grep "^## Era V|^### AD-1427" DECISIONS.md -> :11, S2b2 at :13; PROGRESS.md:1-3
```

## 16. Absence Verified (2026-12-19 at `25223f471`)

```
CLAIM A1: no code in src parses the memory header
RUN:   Grep "\| (un)?verified\]|\\\[direct|\[direct \||\[secondhand \|" src/probos
FOUND: no match
HOLDS: yes

CLAIM A2: the chain steps embed _formatted_memories whole
RUN:   Grep "_formatted_memories" src/probos (-A 3 in sub_tasks)
FOUND: cognitive_agent.py:6458/6460/6685/6687 (writers); communication_benchmarks.py:429 (its own text);
       analyze.py:96, :324, :503; compose.py:476 (f-string embed, no slice)
HOLDS: yes

CLAIM A3 (revised R8): the decision cache key does not include the top-level recent_memories (direct message,
       Ward Room); it does include the proactive memories, which travel inside the allow-listed params
RUN:   (lines in the staged tree, base + this slice, R11) Read cognitive_agent.py:13520-13539, :13551-13556; Grep
       "recent_memories\"\] = memory_list|\"context_parts\": context_parts" src/probos; executed _compute_cache_key
       off vs armed (O13)
FOUND: intent, params, context, thread_id, codebase_context, file_context, target_context, fetched_content;
       cognitive_agent.py:12571 (top level); proactive.py:2264 (context dict) and :1466 (params["context_parts"]);
       O13: direct_message key equal, proactive_think key different
HOLDS: yes as revised (round 1 found the original "key unaffected" wrong for proactive thinks)

CLAIM A4: the writers of recent_memories are the two own-episode builders, the peer append and the proactive carry
RUN:   Grep "recent_memories" src/probos
FOUND: writers cognitive_agent.py:12549, :12583 (peer extend), :11993-11995 (carry from context_parts),
       proactive.py:2252; every other hit reads
HOLDS: yes

CLAIM A5: no name this slice adds is in use
RUN:   Grep "episode_citation|EPISODE_CITATION|citations_shown|is_episode_citation" *.py
FOUND: test_bf939_shared_attachment_ownership.py:329 (a test function name holding "per_episode_citation")
HOLDS: yes

CLAIM A6: no seam manifest names the changed functions
RUN:   Grep "format_memory_section|_recall_relevant_memories|_gather_context|retraction_rule|cognitive_agent"
       docs/development/seams
FOUND: no match
HOLDS: yes

CLAIM A7: exactly five callers of the renderer in src
RUN:   Grep "_format_memory_section\(" src
FOUND: cognitive_agent.py:6457, :6684, :11227, :11568, :11777 (plus the def :10825)
HOLDS: yes
```

## 17. Prior Art and Blind Spots (date used: 2026-12-19)

**Internal.** S2b1 section 19 (item f, limit ii) and S2b2 section 17 ("Facts for slice 2b3") set this slice's scope; BF-1020 S3 is the pattern for a recall-dict key the renderer shows only when valid (`cut_notice.py:113-114`, `cognitive_agent.py:10876-10878`); AD-979d's holder contract bounds what the renderer may read.

**External (two searches).** ALCE (Gao et al., EMNLP 2023, [arXiv 2305.14627](https://arxiv.org/abs/2305.14627), [code](https://github.com/fallcat/ALCE)) shows retrieved passages to the model with identifiers it cites, and reports that even the best systems leave many statements without full citation support. **Adopted:** show the identifier beside the evidence, in the form the model cites. **Adapted:** ProbOS does not trust the citation: the rule judges each cited id (S2b1), so a wrong or invented id reads `not_found` and does not count. Letta's archival memory search returns each passage with its id ([Letta passages API](https://docs.letta.com/api/resources/agents/subresources/passages/methods/search/index.md); one search, not verified against the live API). **Adopted:** the shape, a recalled memory carries the id that names it. `docs/research/reference-projects.md`: Letta (2026-10-17) and RAGFlow (2026-11-20) are within their 180-day interval; overdue rows on 2026-12-19 (Hermes Agent, AgentSkills.io, MCP Apps) are not relevant: considered, deferred. No row update.

**Blind spots (named; each decided):**
1. **Between recall and settle** the episode can be marked self-contradicted, a security anomaly, evicted or erased; `get_by_ids(for_evidence=True)` then omits it and it reads `not_found` (`episodic.py:2491-2495`). The docstring says the judgement is the rule's at settle time. Not guarded.
2. **Config read at recall, rule built at startup.** The builders read `belief_revision` on each recall; the rule takes `captain_counts` once (`runtime.py:3812`). If the setting changed without a restart, display and judgement would differ (O10). Established in the oracle (R5): no code in `src` writes `belief_revision` or replaces `runtime.config` after startup (Grep `setattr\([^)]*config|runtime\.config\s*=[^=]|\.belief_revision\.\w+\s*=[^=]` in `src/probos`: no match; `captain_counts_as_source` is read at `runtime.py:3812` and by the two builders only), so a change takes a restart, which rebuilds both. A documented limit, not a defect of this slice; no supported actor reaches it.
3. **An agent may paste an id into a post or reply.** It names an opaque id; another agent citing it reads `not_found` (ownership check). AD-607d's leak check reads text overlap and is unaffected.
4. **Invented ids remain possible**; now that real ids exist, the share of `not_found` episode sources in settlement rows is the trial's measure.
5. **Proactive sections can be larger** than DM ones (anchor merge up to 10 more episodes); the cost bound in section 3 covers 50.
6. **Ids of other forms** (a writer that stores an id outside `[0-9A-Za-z_-]{1,64}`) show nothing; whether any live writer does was not established (the known writers: `uuid4().hex`, `reflection-<hex>`).
7. **AD-1357 ledger and context-manifest lengths** grow when armed (the manifest's `episodic` `chars`, O15); a trial comparing section lengths across the switch should expect it.
8. **Decision cache, proactive thinks** (R8): with `cognitive.decision_cache_enabled` turned on (default off), an armed proactive observation whose recall shows an id hashes to a different key than the same observation without one, so arming can cost cache misses there; a stale hit would need a collision of the key's 16 hex characters (section 3 table). Direct-message and Ward Room keys do not include the top-level `recent_memories`, which is not in `_CACHE_KEY_FIELDS`, before and after this slice (BF-864's recorded ceiling, `cognitive_agent.py:13541-13549` in the staged tree).
9. **`/log` shows a settlement row's detail, not its `data`** (`panels.py:476-483`: Time, Category, Event, Agent, Detail; a detail past 60 characters is cut, `:499-500`). The detail is `f"{outcome} {kept} {judgement.label} {judgement.counted}/{len(judgement.verdicts)}"` (`retraction_rule.py:426` in the staged tree); the cited sources and their reasons are in the row's `data` (`:417-425`), read through an agent's `event_log_query` answer (`event_log_query_tool.py:220`) or the `data` column of the EventLog's `events` table. A `/log` view of a row's data is a follow-up candidate, not built here (S4 states the same for its rows).

## 18. Oracle: executed 2026-12-19 (one pytest process at a time, `-n 0`; results O1 to O15 and Revision notes R1 to R14 after the plan)

Oracle tree `G:\tmp\arch-oracle-2075s2b3` (made by the orchestrator at the head of PR #2197, `cd6d61b9007a`, tree `a9b3a3d4873f`: the batch S3 + S2b2 plus main's move; its source and test files equal `25223f471`'s, R6); probe directory `G:\tmp\arch-probe-2075s2b3`. Command form: `d:/ProbOS/.venv/Scripts/pytest.exe <targets> -o "pythonpath=G:/tmp/arch-oracle-2075s2b3/src G:/tmp/arch-oracle-2075s2b3" -o addopts= -n 0 -q -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-2075s2b3 --timeout=120`, targets by absolute path (the root on `pythonpath` because the new file imports `tests.*`). Times are *estimates* for this host with no gate running.

1. **Apply** P-RR1 to P-RR4, P-CA1 to P-CA4, P-PR1, P-PR2 with exact-match edits (each SEARCH must match once), and write the test file from its block. Record each changed file's line count.
2. **Collection** of the new file (`--collect-only -q`): expect 15 functions, about 100 cases (*estimated*). Seconds.
3. **Red before:** the new file against the base `src` (the oracle tree before step 1, or this worktree's `src`): expect collection to stop at `ImportError: cannot import name 'EPISODE_CITATION_KEY'`. Seconds.
4. **Green:** the new file alone (*estimated* 60 to 120 s: about 27 real EpisodicMemory stores). Every premise assert must pass; a recall that does not return the stored episode is a contract defect to report with the case id.
5. **Focused command** (section 7), one process (*estimated* 6 to 12 minutes); then the neighbours `test_ad1270b_architecture_fitness.py test_layer_boundaries.py` (*estimated* 3 to 4 minutes, S2b2 measured 203 to 219 s with two more files).
6. **Probe (token cost),** `G:\tmp\arch-probe-2075s2b3\test_probe_s2b3.py`, run with `-c G:/tmp/arch-oracle-2075s2b3/pyproject.toml`: for n in 0, 3, 10, 50, 200, render `n` memories `{"input": f"m{i}", "source": "direct", "verified": False}` with and without `EPISODE_CITATION_KEY: "episode:" + uuid4().hex` through `CognitiveAgent._format_memory_section(holder, ...)` (holder as T5), and record the characters and `estimate_tokens` of each section and their differences; assert the difference is `43 * n + 88` for n > 0 and 0 for n = 0; time `episode_citation` over 200 episodes (rule g, 4x of 50). Record `len(EPISODE_CITATION_LEGEND)` (expected 87).
7. **Mutation campaign of record** M1 to M21 (section 7), each applied in memory by an import-hook harness as S2b2's `mut\conftest.py` (no oracle file edited), its killer's node id alone, `--timeout=60`, a control run without a mutant first; record each result. Mark it the campaign of record with the base tree and each file's sha256 (the orchestrator hashes; the bridge denies hashing).
8. **Public-text scan:** Grep case-insensitive `fix|clos|resolv` in the three modules' added lines, the new test file, P-T1, P-T2 and section 11; and the ledger status words as words in P-T1, P-T2 and section 11.
9. **Final state:** a grep for every mutant's text finds none; the oracle's files equal this contract's blocks.

**The orchestrator, in the real build (the bridge denies these):** the focused command after the Builder; `Get-FileHash -Algorithm SHA256` of the four files of section 4 in the build tree and the oracle tree (equal: the campaign stands; otherwise rerun the mutants section 7 names); `ruff check` on the four files if a ruff is available, and `git diff --check`; after P-T1 and P-T2, `scripts/gen_ad_ledger.py`, then `--check`; then the nine-check preflight. **No config regeneration:** no field changes, so `gen_config_reference.py`, `check_config_facade.py --update-baseline` and `check_config_profiles.py` are not needed. **No focused or neighbour test reads a tracker or ledger artifact** (Grep `ad-ledger-snapshot|open-ads-report|PROGRESS\.md|DECISIONS\.md|config-reference|facade_baseline|profiles` over the 31 files: no match), so their results are the same before and after `gen_ad_ledger.py`; the ledger pair is checked by `--check` and the preflight's AD-ledger check alone.

**Results (executed 2026-12-19; command form above, `--timeout=120`, mutants `--timeout=60`; no gate process ran on the host during the call):**

- **O1. Apply.** P-RR1 to P-RR4, P-CA1 to P-CA4, P-PR1, P-PR2: each SEARCH matched exactly once (exact-match edits, which refuse a second match); the test file written from its block. Line counts: R1.
- **O2. Collection.** 15 functions, 100 cases, 5.7 s.
- **O3. Red before.** The new file against this worktree's `src` (`25223f471`): `ImportError: cannot import name 'EPISODE_CITATION_KEY'`, collection stops, 1.8 s. Each behaviour's red is the mutant that kills it (O7).
- **O4. Green.** The new file alone: 100 passed, 29 s. Every premise assert passed: the real DM recall returns each seeded kind (`ep-direct`, `ep-crew-dm`, `ep-ward`, `ep-secondhand`, `ep-unsourced`, `ep-captain-dm`, `ep-captain-feedback`; T8, T13), the proactive `_build_user_message` is identical across two calls (T7), the executor's first request carries the task text (T12; also O9).
- **O5. Focused command** 1,238 passed, 1 skipped, 134 s; neighbours 66 passed, 123 s. **Rule (l) census beyond the floor:** every test file that names `proactive.py`, `cognitive_agent.py` or `retraction_rule.py` as a path (31 files not in the focused command: `test_orientation`, `test_combo_a_ad576b_retry`, `test_bf949`, `test_bf925`, `test_bf798`, `test_bf791_bf792`, `test_bf257`, `test_bf156`, `test_bf157`, `test_bf163`, `test_bf164`, `test_ad927`, `test_ad928`, `test_ad722`, `test_ad721d`, `test_ad639`, `test_ad614`, `test_ad590`, `test_ad584c`, `test_ad1355`, `test_ad1346_admission_ticket_issue`, `test_ad1346_admission_service`, `test_ad1343_stop_seam_inventory`, `test_ad1270_boot_camp_trust`, `test_ad1270_boot_camp_orientation`, `test_ad1204`, `test_ad1195`, `test_ad1180`, `test_ad1164`, `test_ad1156`, `test_ad1025b`) plus `test_bf939` (the one name hit) and `test_ad1270e1_config_facade`, 33 files in one run: 1,321 passed, 143 s. The new literals (`episode_citation`, `EPISODE_CITATION`, `citations_shown`, `_CITABLE_ID`, `_CITING_MODES`, the legend text, the log reason, "Citable episodes") occur in `src` only in the three modules and in `tests` only in the new file and `test_bf939`'s function name. Every test file holding a memory header, the marker lines or `_format_memory_section` (20 files and the three goldens) is in the focused command.
- **O6. Probe (token cost),** `G:\tmp\arch-probe-2075s2b3\test_probe_s2b3.py`: `len(EPISODE_CITATION_LEGEND)` 87; sections of n plain / cited memories: n=0 712/712 characters; 3: 805/1,022 (+217); 10: 1,022/1,540 (+518); 50: 2,302/4,540 (+2,238); 200: 7,202/15,890 (+8,688); `estimate_tokens` differences 0/54/129/559/2,172; the difference equals `43 * n + 88` for each n > 0. `episode_citation` over 200 episodes: 0.196 ms (best of 5).
- **O7. Mutation campaign of record** (harness `G:\tmp\arch-probe-2075s2b3\mut\conftest.py`: an import hook compiles the oracle module with the row's exact-match edits, each required to match once, and `Path.read_text` of that file returns the mutated text so T11 reads it too (R3); `mut\test_mutant_applied.py` in each run confirms the mutated module was loaded). Control: 101 passed. Each row its killers selected with `-k`, alone: M1 2 failed (T1b `unknown-mode`, `mock-mode`); M2 2 (`one-not-true`, `str-true`); M3 3 (T2 both, T13 `crew-dm`); M4 2 (T2 `captain-false`, T13 `captain-dm-not-counted`); M5 2 (T3a `id-65`, `trailing-newline`); M6 2 (T3a, T4 `id-65`); M7 2 (T3b `raising`, `own-ids-none`); M8 4 (T4 `tag-alone`, `space`, T5 both); M9 1 (T4 `str-subclass`); M10 4 (T6 `dm`, T5 both, T7); M11 4 (T5 both, T6 both); M12 2 (T5 both); M13 2 (T8 `direct-default`, `direct-mode-off`); M14 2 (T8 `direct-shadow`, T12); M15 2 (T8, T13 `captain-dm-not-counted`); M16 2 (T9 `direct-off`, T10 `off`); M17 1 (T9 `captain-dm-not-counted`); M18 2 (T9 `direct-armed`, T10 `armed`); M19 4 (T2 both, T3a `id-64`, T12); M20 4 (T5 both, T6 both); M21 1 (T11). 21 of 21 killed, 1.5 to 9.1 s each; the harness check passed in every run. No oracle file was edited by the campaign.
- **O8. Strings (rule o).** At the builder (`episode_citation` on an own `duty_report` episode) and at the renderer (`is_episode_citation` and the rendered section against the base), for an id that is a lone surrogate, NUL, BEL, DEL, NEL, 65 characters, `\u00e9p`, a space, `]`, `[`, `|`, U+2028 or U+200B: the builder gives `""`, the renderer refuses the value and the section equals the base section; for 64 characters the builder gives `episode:` + the id, the renderer accepts it and the section changes. The request body (the real `OpenAICompatibleClient._call_openai` through an HTTPX mock transport) built from a section showing `episode:0123456789abcdef0123456789abcdef`: 991 bytes, the model's answer `ok`, the sent content equals the section, its header `  [direct | verified | episode:0123456789abcdef0123456789abcdef]`.
- **O9. The chain in shadow** (`G:\tmp\arch-probe-2075s2b3\test_probe_shadow.py`; T12 and T13 cover enforce): through the executor, the scripted model cites `episode:ep-direct`, the run stops `complete`, the first request carries the task text, the row reads `[["episode:ep-direct", "episode", "counted"]]`. Through the registry, per kind: `ep-direct` shown, `counted`; `ep-crew-dm` and `ep-ward` not shown, `message`; `ep-secondhand` not shown, `secondhand`; `ep-captain-dm` and `ep-captain-feedback` not shown and `captain_not_counted` with the Captain setting false, shown and `counted` with it true; every settle accepted (shadow). 9 passed, 16 s.
- **O10. A change of `captain_counts_as_source` between startup and recall** (probe): a recall with the setting true shows `| episode:ep-captain-dm]`; a rule built with it false reads `captain_not_counted`; a recall with it false shows no id. No writer of the setting after startup exists (R5).
- **O11. Public-text scan.** No `fix`, `clos` or `resolv` (case-insensitive) in the new test file, the three modules' added text, P-T1, P-T2 or section 11; no ledger status word as a word in P-T1, P-T2 or section 11.
- **O12. Final state.** A grep of the oracle's `src` for each mutant's distinctive text finds none; the four files equal this contract's blocks (S1, S2a, S2b1, S2b2, S3 and S2b3 applied: the state S4 anchors on).

**Results after review round 1 (executed 2026-12-19, `G:\tmp\arch-probe-2075s2b3\test_probe_r7.py`, same command form with `-c G:/tmp/arch-oracle-2075s2b3/pyproject.toml`, one process: 3 passed, 13.6 s; the oracle tree unchanged):**

- **O13. Decision cache key.** `CognitiveConfig().decision_cache_enabled` and `SystemConfig().cognitive.decision_cache_enabled` are `False`; `_CACHE_KEY_FIELDS` = `intent, params, context, thread_id, codebase_context, file_context, target_context, fetched_content`. Through the real builders (`_dm_recall` and `_gathered` of the new test file, the stored `ep-direct`, off = `open_conflicts_enabled` false, armed = shadow): DM memories off carry no key, armed `['episode:ep-direct']`; proactive the same. `make_dm_agent()._compute_cache_key`: direct message (memories top-level) off vs armed **equal**; proactive think (memories in `params.context_parts`, `age` removed as T9 does) off vs armed **different**; each repeated with the same memories equal.
- **O14. Header cost by id shape** (the real renderer, each section equal to `_section`): `uuid4().hex` 32 characters header +43, section +131; `reflection-` + 16 hex (27) +38, +126; 64 characters +75, +163. A section with those three ids and one unmarked episode: +244, equal to `sum(11 + len(id)) + 88`.
- **O15. Context manifest** (`dm_observation`, its first memory given a 32-character id, `_build_user_message` then `record_manifest`): the user message +131; manifest section diffs `[("episodic", 131)]`; `recall`, `lookups`, `prompt_hash`, `response_hash` and every other field equal; the first changed character at offset 768, past the 500 characters `turn_hash` reads.

**Revision notes (one per correction; no fenced code or test block changed):**

- **R1. Size.** Estimated `retraction_rule.py` +45 and `proactive.py` +14, test file about 510 lines; the measured sizes are in the header (R14). Header corrected.
- **R2. Token cost.** Estimated about 55 / 130 / 560 tokens; measured: O6. Section 3 corrected.
- **R3. Method: the mutation harness and the probe command.** T11 reads `src` from disk, so an import hook alone cannot apply M21; the harness also overlays `Path.read_text` for the mutated file. A run whose targets include a file outside the oracle tree (the probes, the harness) needs `-c G:/tmp/arch-oracle-2075s2b3/pyproject.toml`, or async tests do not run in auto mode. Section 7's table is unchanged.
- **R4. Durations.** Focused command estimated 6 to 12 minutes, neighbours 3 to 4 minutes, the new file 60 to 120 s; measured: O4, O5.
- **R5. Blind spot 2 established**: no live writer of the config; a documented limit (section 17).
- **R6. Oracle base.** Section 18 named `25223f471`; the oracle ran on `cd6d61b9007a` (tree `a9b3a3d4873f`), whose source and test files equal `25223f471`'s and whose trackers carry the HXI lane's entries below this batch's; P-T1 and P-T2 each match once there (the orchestrator's check, 13:27Z).
- **R7. Cost by id length (round 1, finding 1).** "43 characters per marked episode" held for 32-character ids only; the exact increase is in section 3's Token cost bullet (O14). D1, section 3 (bullet and table of shapes), the rejected list, section 10 item 9, P-T1 and P-T2 corrected; O6's `43 * n + 88` is a 32-character-id result and stands.
- **R8. Decision cache key (round 1, finding 2).** "Key unaffected" held for the top-level direct-message and Ward Room memories only; proactive memories are inside the allow-listed `params` (`proactive.py:2264`, `:1466`; staged-tree lines, R11), so an armed proactive key changes (O13). Caching is off by default; enabled, the change is a possible miss, and a stale hit would need a key collision (a hit needs the equal key, `cognitive_agent.py:4003`, `:13553-13556`; R13). Section 3 table split, A3 revised, section 10 item 9, blind spot 8 added.
- **R9. Context manifest (round 1, reviewer's note).** Row added to section 3's table and blind spot 7: the `episodic` section's `chars` grows, `prompt_hash` equal (O15).
- **R10. Scope of R7 to R9.** No fenced code or test block changed (the test's `== 43` at T5 is stated for its 32-character `CITE` and is exact); P-T1 and P-T2 each changed one clause, line counts unchanged; section 11 holds no cost or cache statement and is unchanged.
- **R11. Citations name the staged tree (round 2, F3).** Rounds 1 and 2's new citations named base lines (the contract's anchor tree) while the reviewer audits the staged tree; decision: every `file:line` on a line added or changed in rounds 1 and 2 names the staged tree (base + this slice, `ad1427d`), re-read there (not executed: no Python ran in this call). Changed: `_CACHE_KEY_FIELDS` 13498-13517 -> 13520-13539; `_compute_cache_key` 13529-13534 -> 13551-13556 (hashing 13531-13534 -> 13553-13556); top-level memories 12549 -> 12571; proactive memories `proactive.py:2252` -> `:2264`; BF-864 ceiling 13519-13527 -> 13541-13549; D1's `_episode_reason` `retraction_rule.py:198` -> `:216` (base kept beside it). Re-read and equal in both trees (before every hunk, or in a file the slice does not edit): `cognitive_agent.py:3998-4005`, `:3999`, `:4003`, `:4727`, `:4940`; `proactive.py:1466`, `:2133`; `config.py:770-771`; `context_manifest.py:78-86`, `:128-136`, `:211-224`, `:383-394` (the row now names `build_manifest` `:362`, where those fields are built, and the calls separately); `attention.py:48`; `types.py:696`; `dreaming.py:3167`. The older sections (0 to 2, the rest of 3, sections 15 and 16) cite the base tree `25223f471` on purpose: the header and the headings of sections 15 and 16 name it; section 3's table now says which rows name which tree, section 15's R8/R9 lines sit under their own staged-tree label, and A3 states its tree.
- **R12. `/log` (found by the slice-4 revision).** P-T1 and section 19 said `/log belief_revision` shows a settlement row's sources and reasons; `/log` shows Time, Category, Event, Agent and Detail (`panels.py:479-483`), and the detail is the short line of `retraction_rule.py:426` (staged tree); sources and reasons are in the row's `data` (`:417-425`), read through `event_log_query` (`event_log_query_tool.py:220`) or the `events` table's `data` column. P-T1's "The Captain sees" sentence and section 19's paragraph corrected, blind spot 9 added (a `/log` data view is a follow-up candidate), wording as S4's. P-T2, section 11 and section 3's table do not name `/log`; unchanged.
- **R13. Wording no stronger than the code (rule (a), the delta sweep).** "Never a stale hit" / "no stale hit is possible" (section 3 table, section 10 item 9, blind spot 8, R8) overstated: the key is the first 16 hex characters of a sha256 (`cognitive_agent.py:13556`), so a stale hit needs a collision; now said so. D1's "the two cannot drift" contradicted blind spot 2; now points to blind spots 1 and 2 (R14). Section 10 item 9's "no recall budget reads rendered text" now names the recall's budgets and the attention bid that does read the rendered section. Blind spot 8's "do not see the memories at all" now names what is excluded (the top-level `recent_memories`). No fenced code or test block changed; P-T2 and section 11 unchanged; P-T1 changed in one sentence (R12); its line count unchanged.
- **R14. One home per figure, example or condition (round 3, F4 to F6, and the delta sweep).** Deleted: P-T1's and blind spot 9's settlement examples; section 19's f-string, citation and examples (now a pointer to blind spot 9). D1 and section 10 item 2 now point to blind spots 1 and 2; R13 points here. The header states the code's additions and deletions and the command that shows them; R1 and section 4 point to it. Restated oracle results replaced by pointers to their O-result: the header's status, D4, section 3's manifest row, the rejected list, section 7 (focused command, neighbours, campaign), section 10 item 9, blind spots 2 and 7, R2, R4, R7, R9, section 19. No fenced code or test block changed; P-T2 and section 11 unchanged; P-T1 changed by one deleted clause.

## 19. Not verified in this call, and decisions

**Not executed (the bridge denies these; the orchestrator runs them in the real build):** the sha256 of the four files (campaign identity), `ruff check`, `git diff --check`, `gen_ad_ledger.py` and `--check`, the nine-check preflight, the broad gate. **Not established:** whether any live writer stores an episode id outside the citable form (blind spot 6).

**What S2b3 gives S4, and the batch.** S4 (settlement by record or reader, the crash-safe freeze) shares `cognitive/retraction_rule.py` and the tracker files with this slice. Build order: S2b3 first (it applies on the frozen batch's tree); S4's contract anchors on S2b3's blocks (P-RR1's docstring bullet sits between "The hold row" and "Readers of the rows"; P-RR3 after `_MAX_EVENT_DIGITS`; P-RR4 after `_episode_reason`). If the two share one gate and one PR, S2b3's commits come first and S4's focused command includes this slice's test file. S4 may reuse `citations_shown` and `episode_citation`; it needs neither. S2b3 shares no file with S3 beyond `proactive.py`, whose S3 hunks it does not touch.

**What the Captain sees and does after the merge.** Every flag off: nothing; prompts are byte-equal (the tests). To trial: set `belief_revision.open_conflicts_enabled: true` and `retraction_rule: shadow`; crew memory sections then carry `episode:<id>` on episodes that can count and the legend line; `/log belief_revision` shows each settlement row's detail (the short line of blind spot 9), and the row's `data` lists the `episode:<id>` sources with their reason (blind spots 1 and 4), read as blind spot 9 says (`/log` does not show a row's data). Setting `captain_counts_as_source: true` adds his own labelled DMs and corrections to what is shown and counted.

**Needs the Captain: nothing in this slice.** No security, governance or audit control changes: the rule, its modes and its rows are unchanged, and the display follows the settings the Captain already holds. The pending decision on `captain_counts_as_source` (S2b1 section 19) is unchanged; this slice makes it effective in practice.
