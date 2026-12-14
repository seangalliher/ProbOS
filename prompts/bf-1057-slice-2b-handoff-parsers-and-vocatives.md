# BF-1057 slice 2b: an agent's "... O'Brien, your read?" addresses O'Brien; the hand-off parsers read whole callsigns (#2142)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14 (review rounds 1 and 2 and the round-three brake's redesign; see the Revision blocks)
**Number:** no new number. This is slice 2b of BF-1057 (#2142). `scripts/ad_ceiling.py` on this worktree: ceiling AD-1431 (GitHub issue titles), next AD-1432; not used.
**Status:** ready to build on the slice 2a head: main `b5cfc9a7` plus slice 2a's emit, the scratch commit `73a598e90` (never pushed). Every line number below is of that head. Slice 2b is gated with slice 2a as one batch.
**Decision source:** the Architect's decision on #2142, comment 7679411062 (slice 2b scope, P3, the vocative rule).
**Dependencies:** slice 2a (`prompts/bf-1057-slice-2a-captain-entry-points-callsign-grammar.md`, D1-D7, not re-decided here): its module `probos/callsign_grammar.py` (`mention_pattern`, `mention_name`, `find_mentions`) and its test helpers.
**Estimated tests:** 17 new test functions, 73 collected, in one new file. No existing test is edited, deleted or skipped.
**Scope:** one commit plus the trackers. Files: `src/probos/callsign_grammar.py`, `crew_profile.py`, `routers/thread_fanout.py`, `cognitive/conversation_trust.py`, `cognitive/source_governance.py`; new `tests/test_bf1057_s2b_handoff_parsers.py`; `PROGRESS.md`, `DECISIONS.md` and the ledger pair the generator writes. No config, event type, route, schema or `ui/` change.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for the five edited source files, `PROGRESS.md` and `DECISIONS.md`. The blocks are LF and ASCII; match after normalising line endings.
**Design verdict:** `Design: holds: every consumer of the hand-off parsers compares the lower-cased name with lower-cased participant callsigns (thread_fanout.py:273-276, :1626, :1764-1768; conversation_trust.py:159 keyed at :170) and the anchor trigger is matched exactly against stored callsigns (episodic.py:5262-5263), so reading "o'brien" where the parsers read "o" or nothing is the whole change; no consumer changes.`

---

## 1. Problem

The hand-off parsers and the group chat's mention scan read one word (`\w+`), which stops at an apostrophe or a space. Default crew callsigns `O'Brien` (`operations_officer.yaml:2`) and `Number One` (`architect.yaml:2`) are cut:

| Reader (this head) | Pattern | `... O'Brien, your read?` / `what do you think, Number One?` | `@O'Brien` |
|---|---|---|---|
| `extract_directed_callsign` `crew_profile.py:965-997` | `@(\w+)\b` `:990`; `(\w+)\s*[,:]` `:994` | `O'Brien, x` gives `None` (`O` then `'`) | `o` |
| `extract_handoff_callsign` `:1006-1069` | case 2 `@?(\w+)\s*[,:]` `:1049`; case 3 `,\s*@?(\w+)\s*$` `:1054`; case 4 `:1066` | both give `None` | `o` |
| `_assemble_speaker_signals` `thread_fanout.py:239-247` | leading run with no vocabulary `:242`; `re.findall(r"@(\w+)")` `:244` | -- | `@O'Brien @Tucker` gives `{"o", "tucker"}` |
| `detect_conversation_corrections` `conversation_trust.py:158` | `extract_directed_callsign(text)` | `O'Brien, that's not right` gives `None` | `o` |
| `parse_anchor_query` `source_governance.py:709` | `_re.search(r'@(\w+)', remaining)` | -- | trigger `O`, query keeps `'Brien` |

What each loses (derived by reading this head; the red-first in section 9 is the check):
- An agent's hand-off `The coolant drifted overnight. O'Brien, your read?` addresses no one (`:1748` adds nothing to `addressed`), so in a room where the cap binds (D1) the next round goes to the default pick (or, once the talk has converged, to no one), not O'Brien.
- The Captain's `@O'Brien @Tucker status?` hard-includes only Tucker (`:273-276` compares `"o'brien"` with `{"o", "tucker"}`).
- With the turn-mode policy on, the Captain's `O'Brien, what do you all think?` is classed broadcast, not directed (`:1624-1627`).
- With the correction observer on, `O'Brien, that's not right` is not detected (`:158-160`).
- A memory anchor query `what did @O'Brien report` filters on `trigger_agent="O"` (`:709-712`), which no episode carries.

## 2. Solution

One more pattern in slice 2a's grammar module, and an optional vocabulary for the two hand-off parsers:

- `callsign_grammar.address_pattern(known_callsigns, *, lead="", suffix="", at=False)`: the pattern of a name used to address someone. With no callsign it is the pre-change pattern (`(\w+)`, or `@?(\w+)` when `at`), wrapped in `lead` and `suffix`. With callsigns, a callsign **as registered** (capitalisation included) and not followed by a word character is tried first, then the word as before; when `at`, an `@` followed by a callsign in any case (slice 2a's mention grammar) is tried before both. Read with slice 2a's `mention_name`.
- `extract_directed_callsign` and `extract_handoff_callsign` gain `known_callsigns=None`, read once into a tuple; each of their patterns is built from it.
- Callers pass a vocabulary they already hold, or the registry's for a turn that holds an `@` (D4, D5).

**Heavier designs rejected (one line each):**
- Case-insensitive vocatives: `Number one priority, ...` would address Number One; the issue's decision forbids it.
- A first pass over the text for known names, then a second for the word: the alternation reads the same in one pass, because the regex backtracks from a callsign that fails its comma or colon into the word.
- The registry as the hand-off vocabulary: only a room member can take the next turn, and the room's callsigns are already in hand at `:1573`.
- Canonicalising an anchor trigger to the registered spelling (`@o'brien` to `O'Brien`): a change to anchor matching, not parsing; considered, deferred (F2).
- Folding `mention_pattern`'s name ordering into a shared helper: it would edit slice 2a's reviewed block; one line is duplicated instead (F3).

## 3. Decisions

- **D1 (what reaches the vessel).** Every caller of the changed readers, its gate, the Pydantic default and the tracked `config/system.yaml`:

  | Caller | Reader | Gate | Default (`config_models/experience.py`) | `config/system.yaml` | On the vessel |
  |---|---|---|---|---|---|
  | `_assemble_speaker_signals` `thread_fanout.py:239-247`, from `_fan_one_round:573-575` | leading run + mention scan | none: every fan-out round | -- | -- | **live**: runs in every group chat with 2+ crew; a mention puts that member in the facilitator's mentioned list, which the facilitator keeps past the cap of one where the cap binds and past the convergence gate (`cognitive/chat_facilitator.py:363-371`); who else answers follows the unchanged rules in the paragraph below the table |
  | `group_chat_fanout` `:1623-1627` | `extract_directed_callsign` | `turn_mode_policy_enabled` | `False` `:574` | absent | dormant |
  | `group_chat_fanout` `:1746-1750` | `extract_handoff_callsign` | `agent_reactivity_enabled` `:1689` and `agent_next_speaker_selection_enabled` `:1691`, `:1746` | `False` `:512`, `False` `:521` | `true` `:2493`, `true` `:2509` | **live**: puts a whole callsign in the cascade's `addressed` set in every group chat; who then answers follows the unchanged rules in the paragraph below the table |
  | `detect_conversation_corrections` `conversation_trust.py:158`, from `_observe_conversation_corrections` `thread_fanout.py:1263-1268` | `extract_directed_callsign` | `conversation_trust_correction_observe_enabled` | `False` `:493` | absent | dormant; observe-only log, no trust write (`:1254-1260`) |
  | `parse_anchor_query` `source_governance.py:707-712`, from `cognitive_agent.py:12720` (every recall, `:11934-11938`) and `proactive.py:2106` | inline `@` scan | none | -- | -- | **live** for recall from DM and Ward Room text; `proactive.py:2093`'s query (`"{agent_type} ... recent duty observations"`) holds no `@` |

  The positive trust credit (`_record_conversation_trust`, `:1185-1245`, `conversation_trust_enabled: true` at `system.yaml:2552`) reads no callsign and is unchanged. No `config/profiles/*.yaml` or other tracked yaml sets the two dormant flags (A2).

  **Who takes the next turn (unchanged, not claimed).** (Written at the round-three brake; it replaces round 1's room-size note and round 2's note on the recipient's previous round.) This slice changes which names reach two sets. An agent's hand-off now puts a whole callsign (`o'brien`, `number one`) in the cascade's `addressed` set (`thread_fanout.py:1745-1750`). The Captain's `@O'Brien` / `@Number One` now puts that member in the mention set. A member in either set counts as mentioned (`:272-276`); the facilitator keeps a mentioned member past the cap of one (`chat_facilitator.py:368-370`) and past the convergence gate (`:365-367`). Who then answers is decided by the cascade's existing eligibility, which this slice neither changes nor promises. The facts below use line numbers of slice 2a's head (the parent of this stack; the files cited are identical to the scratch commit `73a598e90` the Architect read), with this stack's head, which holds slice 2b, marked "candidate":
  - Each cascade round drops the last round's speakers from the candidate pool before the facilitator runs: `spoke_ids` `:1730`, `_exclude` `:1777`, `exclude_ids=_exclude` `:1782`, the pool `:552` (candidate `:1742`, `:1791`, `:1796`, `:563`). A speaker is a member who replied. A member who declined is not in `spoke_ids` and stays eligible.
  - On a broadcast turn, everyone who has spoken in the exchange is excluded (`broadcast_terminator_enabled: true`, `system.yaml:2537`; `classify_broadcast` of the Captain's text, `:1715-1718`). `broadcast_spoke` is seeded with round 0's speakers (`:1723-1725`) and grows each round (`:1803`). The exchange ends once every member has spoken (`:1761-1762`). Candidate lines: `:1735-1737`, `:1817`, `:1775`.
  - The tracked file sets `scale_aware_facilitation_enabled: true` and `facilitation_gate_threshold: 5` (`system.yaml:2543-2544`; Pydantic defaults `False` and `5`, `experience.py:590-591`). `facilitation_mode` returns `"gating"` when the room has at least the threshold, or at least `force_facilitation_min` when that is above 0 (tracked: 0, `system.yaml:2545`), and `"advisory"` otherwise (`chat_facilitator.py:188-193`). A room of 2-4 is advisory: `_speakers_override = 0` (`thread_fanout.py:1650-1651`, candidate `:1663`) lifts the cap, so every member MAY answer round 0. A gated room of five or more caps the non-mentioned speakers at `max_speakers_per_turn: 1` (`system.yaml:2503`; `chat_facilitator.py:368-370`; the BF-614 note, `system.yaml:2495-2502`).
  - A round with no reply ends the exchange (`:1798-1799`, candidate `:1812-1813`). That includes a round whose pool the exclusion emptied. A round with no speakers to react to also ends it (`:1731-1732`).
  - In discussion mode the round cap `max_agent_rounds` applies (`:1690`). Past the cap, AD-961's extension continues only for an address to a participant who did not just speak, and only while its budget lasts (`:1763-1771`, candidate `:1777-1785`).

  The reviewers ran these cases under `load_config()` with scripted replies (review rounds 1-3):
  - Four crew all answered round 0. The next round's pool was empty and no one replied.
  - Four crew, O'Brien declined round 0. He was eligible in round 1 and answered.
  - Five crew, the Captain's `@O'Brien @Tucker ...`. Both came into round 0, Tucker handed off to O'Brien, round 1 excluded `obrien1, tucker1`, and Bones answered.
  - A broadcast turn. O'Brien spoke in round 0, Tucker handed off to him in round 1, round 2 excluded `obrien1, tucker1`, and Bones answered.

  All of this is pre-existing: the exclusion since AD-935, the broadcast rule since AD-963a, the advisory widening since AD-956. It is the same for every callsign and no test pins it (section 8; #2143 F4).

  This paragraph replaces round 1's statement that in a room of 2-4 a hand-off finds no one, which holds only when every member answered round 0. The table's hand-off row carried that statement until the orchestrator's build-time correction of 2026-12-14 (last Revision block). The comment above `_GATED_ROOM` in P-NEW-1 (section 6; test file `:312-316`) still says the same without that premise. P-NEW-1 is frozen, so the comment stays as written and the #2143 follow-up text carries its correction (section 15, F6).

  **A Captain sees**, in any group chat: an agent's hand-off to `O'Brien` or `Number One` now addresses that member, as a hand-off to a single-word name always did. `@O'Brien @Tucker` brings in both, past the cap of one where the cap binds. Who answers next follows the unchanged rules above. One case the tests run: in a gated room of five under the tracked values, the Captain @-names only Tucker, Tucker hands off to O'Brien, and O'Brien takes round 1 (F7). The turn-mode and correction paths stay dormant.
- **D2 (the address grammar).** `address_pattern` in `callsign_grammar.py` (P-GRM-1). Callsigns sorted longest first, escaped, empties dropped, traversed once (as `mention_pattern`). The bare callsign branch is case-sensitive; the `@` branch is `(?i:...)`; the word branch is the pre-change one, so a single-word name reads as before in any case through the fallback. Input matrix (`extract_directed_callsign` with the default crew, V2; `extract_handoff_callsign`, V3):

  | Input | Reading | Why |
  |---|---|---|
  | `O'Brien, your read?` | `o'brien` | registered capitalisation |
  | `Number One: status?` / `Number One , status?` | `number one` | space; whitespace before the colon or comma is allowed, as today |
  | `Number one priority, the coolant.` | `None` | not as registered; the word `Number` has no comma after it |
  | `Number One priority, the coolant.` | `None` | as registered, but no comma or colon after the name |
  | `number one, status?` / `..., number one?` | `None` | not as registered (the cost of the rule; `@number one` reads) |
  | `O'Brien's read, please.` / `I trust O'Brien's read on this.` | `None` | a possessive is not an address |
  | `Tuckerman, status?` / `..., Tuckerman` | `tuckerman` | a name that starts a longer word is the word, as today |
  | `Number Ones, listen.` | `None` | a word character after the name |
  | `"O'Brien, stop," she said.` | `None` | inside quotes (as today for single-word names) |
  | `O'Brien, Tucker, your reads?` | `o'brien` | two names: the first, as today's leading rule |
  | `What do you think, O'Brien?` / `..., Number One?` | `o'brien` / `number one` | a name at the end of the text (case 3) |
  | `Picard, your orders?` / `tucker, status?` | `picard` / `tucker` | unknown name, single-word name in any case: the word, as today |
  | `@o'brien what now?` / `Good point, @o'brien` | `o'brien` | an `@` name in any case |
- **D3 (the two parsers).** `extract_directed_callsign(text, known_callsigns=None)` and `extract_handoff_callsign(text, known_callsigns=None)`. Each reads `tuple(known_callsigns or ())` once, after `if not text`, and builds every pattern from the tuple; `extract_handoff_callsign` passes the tuple to `extract_directed_callsign` (case 1) and builds the opening pattern once for cases 2 and 4. Without a vocabulary (None, empty, an empty iterator or generator, only empty strings): the `@` form is `mention_pattern(())`, `@(\w+)`, which matches exactly where `@(\w+)\b` does (the greedy `\w+` always ends at a word boundary); every other pattern is `address_pattern`'s pre-change text. V1 pins both bodies against copies of this head's bodies on 18 texts and five empty forms; V5 pins the pattern texts.
- **D4 (the vocabulary per caller).**

  | Caller | Vocabulary | Read from | Registry read? |
  |---|---|---|---|
  | `_assemble_speaker_signals` `:242`, `:244` | `runtime.callsign_registry.all_callsigns().values()` as a tuple | the registry whose `get_callsign` names the candidates (`:268-269`) | once per round whose trigger holds an `@` |
  | `:1624` turn mode | `_roster_callsigns.values()` | `_resolve_callsigns`, built once per fan-out `:1573` | no |
  | `:1748` hand-off | `_roster_callsigns.values()` | same | no |
  | `conversation_trust.py:158` | the batch's `callsign` fields, one tuple per call | the fan-out's replies (`thread_fanout.py:682`, `:1019`) | no |
  | `source_governance.py:709` | its `known_callsigns` argument | its callers (`cognitive_agent.py:12712-12718`, `proactive.py:2099-2105`) | no new read |

  `:242` **gets the vocabulary** (the open question of the scope). Its leading run is a subset of `:244`'s scan, but with no vocabulary it adds the fragment `number` for `@Number One`, which hard-includes a member called `Number` (F5). The room's callsigns are the registered spelling the vocative rule needs: `_resolve_callsigns` and the replies both come from `get_callsign` (`:379`, `:682`).
- **D5 (registry reads and cost).** `_assemble_speaker_signals` reads the roster only when the trigger holds an `@` (every mention begins with one), in its own `try` (Tier-2 log-and-degrade: a missing registry, a stand-in without `all_callsigns`, or a raising read gives `()`, and `@word` is read as before). A plain turn leaves the registry unread, as today (F4). No other caller adds a registry read. Each parser call sorts at most the room or the roster (15 default callsigns) per pattern it builds (at most four for a hand-off) and `re.compile` returns its cached object for the same pattern text. Agent replies arrive at model speed. Not measured.
- **D6 (slice 2a reused, not changed).** No slice 2a block changes. Reused, not copied: `mention_pattern`, `mention_name` (`callsign_grammar.py:23`, `:38`); the test names `_CREW`, `_EMPTY`, `_NAMED_FIRST`, `_registry` (`tests/test_bf1057_s2a_captain_entry_points.py:48`, `:55`, `:53`, `:214`); from `tests/test_ad951_next_speaker_selection.py`: `_build_env`, `_FakeAgent`, `_FakeRegistry` (`:85`, `:41`, `:46`). P-GRM-1 appends a function to the module slice 2a created and P-CRW-1 extends the import line slice 2a added; neither alters a line slice 2a's oracle compares.

The commit message, the PR text and both tracker entries point to D1-D6; they do not restate them.

## 4. Consumers

| Consumer | Must accept | Evidence |
|---|---|---|
| `_assemble_speaker_signals` hard-include | lower-case names in `mention_callsigns` and `addressed_callsigns` | `thread_fanout.py:272-276` |
| Turn mode | a lower-case name in the participant set | `:1625-1627` |
| Address extension (AD-961) | a lower-case name keyed in `_callsign_to_agent` | `:1701-1705`, `:1764-1768` |
| Hand-off self check | a lower-case name against the speaker's callsign | `:1749` |
| Correction attribution | a lower-case name keyed in `spoke_callsign` | `conversation_trust.py:159`, `:170-172` |
| Anchor recall | the trigger as written; matched exactly | `episodic.py:5262-5263` |
| Tests that pass no vocabulary | identical output | D3; V1; `test_bf619_handoff_callsign.py`, `test_bf635_handoff_window.py`, `test_ad951_next_speaker_selection.py:117-150` |
| Fan-out tests over a stand-in registry with only `get_callsign` | identical selection | D5; `test_ad951_next_speaker_selection.py:54-59` |

## 5. Tests

**New file `tests/test_bf1057_s2b_handoff_parsers.py`** (full code in section 6, P-NEW-1). Pure cases call the parsers, `address_pattern`, `detect_conversation_corrections` and `parse_anchor_query`. Fan-out cases run `group_chat_fanout` over `test_ad951`'s environment (real `ChatThreadStore`, real `IntentBus`, scripted agents) with slice 2a's real registry over the default crew in place of its stand-in. Room: `tucker1` (training_officer, Tucker), `bones1` (diagnostician, Bones), `obrien1` (operations_officer, O'Brien), `one1` (architect, Number One); F7 and F8 add `troi1` (counselor, Troi, `counselor.yaml:2`) for a room of five and run the tracked facilitation values (`scale_aware_facilitation_enabled=True`, `facilitation_gate_threshold=5`, `max_speakers_per_turn=1`, mirrored from `system.yaml:2503`, `:2543-2544`, not read from the file), with a premise assertion that the room is gated. F1-F3 keep scale-aware facilitation at its Pydantic default (off), where a room of four is capped too. Every type is in `_WARD_ROOM_CREW` (`crew_utils.py:58-66`). No test pins the room of 2-4 under the tracked values: that behaviour is pre-existing and its follow-up (F4) may change it. F1 and F7 send `@Tucker kick us off`, so the addressed member did not speak in round 0; no test pins who takes the turn in any other case (D1's paragraph "Who takes the next turn (unchanged, not claimed)"; F4), for the same reason. Selection is deterministic: equal scores tiebreak on participant order (`chat_facilitator.py:330`), mentioned speakers are kept past the cap (`:363-371`), and convergence needs four agent messages (`experience.py:454`).

| Id | Test | Holds |
|---|---|---|
| V1 | `test_without_known_callsigns_the_handoff_parsers_read_as_before` (18) | D3: no vocabulary, or any empty form, equals copies of this head's two bodies |
| V2 | `test_a_leading_address_reads_a_known_name_whole` (16) | D2 matrix for `extract_directed_callsign` |
| V3 | `test_a_handoff_reads_a_known_name_whole` (13) | D2 matrix for `extract_handoff_callsign`, cases 1-4 |
| V4 | `test_a_one_shot_vocabulary_is_read_once` (2) | D3: an iterator and a generator read as the tuple |
| V5 | `test_the_address_pattern_reads_as_the_rule_says` (1) | D2: pre-change pattern texts; bounded; longest first; escaped; `@` any case; bare as registered |
| P1 | `test_without_known_callsigns_the_anchor_query_reads_as_before` (2) | D3 for `parse_anchor_query`: `@O'Brien` with no vocabulary is still `O`; `@Worf` with one is `Worf` |
| A1 | `test_an_anchor_query_reads_a_whole_mention` (3) | **Anchor acceptance**: `@O'Brien`, `@Number One` whole, the query without them; an unknown `@picard` as before |
| T1 | `test_a_correction_addressed_to_a_whole_name_is_detected` (2) | **Correction acceptance**: `O'Brien, that's not right` and `Number One, you're mistaken` attribute to that speaker |
| T2 | `test_a_correction_needs_the_name_as_registered_and_a_prior_speaker` (2) | D2, D4: `Number one, ...` and a name not in the batch give no signal |
| F1 | `test_a_handoff_to_a_whole_name_gives_that_member_the_next_turn` (2) | **The issue's acceptance**: Tucker's `... O'Brien, your read?` / `What do you think, Number One?` give that member round 1 |
| F2 | `test_the_captain_brings_in_every_member_named` (4) | **Acceptance**: `@O'Brien @Tucker` both orders, a mention after prose, and `@Number One` alone |
| F3 | `test_a_captains_vocative_to_a_whole_name_is_a_directed_turn` (1) | D4 at `:1624`: `O'Brien, what do you all think ...` is directed, so the broadcast round-robin does not run |
| F4 | `test_the_roster_is_read_once_and_only_for_a_turn_with_an_at_sign` (1) | D5: a plain trigger reads the roster zero times; `@O'Brien @Tucker hi` reads it once and mentions both |
| F5 | `test_a_multi_word_name_does_not_also_mention_its_first_word` (1) | D4 at `:242`: with a member called `Number`, `@Number One` mentions only Number One |
| F6 | `test_a_failed_roster_read_keeps_reading_word_mentions` (1) | D5: a raising `all_callsigns` keeps `@Tucker` |
| F7 | `test_a_handoff_in_a_gated_room_gives_that_member_the_next_turn` (2) | **The issue's acceptance under the tracked facilitation values**: in a room of five, F1's two hand-offs give that member round 1 |
| F8 | `test_the_captain_brings_in_every_member_named_in_a_gated_room` (2) | **Acceptance under the tracked facilitation values**: `@O'Brien @Tucker` and a mention after prose bring in both past the cap in a room of five |

17 functions, 73 collected (18+16+13+2+1+2+3+2+2+2+4+1+1+1+1+2+2).

**Focused command** (Builder, after the slice):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1057_s2b_handoff_parsers.py tests/test_bf1057_s2a_captain_entry_points.py tests/test_bf1057_registry_aware_mentions.py tests/test_ad951_next_speaker_selection.py tests/test_bf619_handoff_callsign.py tests/test_bf635_handoff_window.py tests/test_ad958c_peer_correction.py tests/test_ad958_conversation_trust.py tests/test_ad570c_nl_anchor_query.py tests/test_bf147_temporal_probe.py tests/test_bf984_recall_gate_coverage.py tests/test_source_governance.py tests/test_ad914_group_chat_fanout.py tests/test_ad915_turn_taking_facilitator.py tests/test_ad933_group_chat_escalation.py tests/test_ad935_group_reactivity.py tests/test_ad956_scale_aware_facilitation.py tests/test_ad961_cascade_extend.py tests/test_ad963a_broadcast_terminator.py tests/test_ad963b_broadcast_weight_tilt.py tests/test_ad970_agent_kickoff.py tests/test_layer_boundaries.py -q -n 0
```

Why each: the new file; slice 2a's file and slice 1's (the grammar module and the reused helpers); every test file that names a changed reader (A3: `test_ad951`, `test_bf619`, `test_bf635`, `test_ad958c`, `test_ad958`, `test_ad570c`, `test_bf147`, `test_bf984`, `test_ad915`, `test_ad933`); `test_source_governance.py`; the fan-out files, because `_assemble_speaker_signals` runs in every round (`test_ad914`, `test_ad935`, `test_ad956`, `test_ad961`, `test_ad963a`, `test_ad963b`, `test_ad970`); the layer census for the two new imports of `probos.callsign_grammar`.

## 6. Implementation

### Section 1: `src/probos/callsign_grammar.py`

**P-GRM-1** (`:43-45`, append)

SEARCH:
```python
def find_mentions(text: str, known_callsigns: Iterable[str] | None = None) -> list[str]:
    """Every @mention in ``text``, in the order they appear, each as written, repeats kept."""
    return [mention_name(match) for match in mention_pattern(known_callsigns).finditer(text)]
```
REPLACE:
```python
def find_mentions(text: str, known_callsigns: Iterable[str] | None = None) -> list[str]:
    """Every @mention in ``text``, in the order they appear, each as written, repeats kept."""
    return [mention_name(match) for match in mention_pattern(known_callsigns).finditer(text)]


def address_pattern(
    known_callsigns: Iterable[str] | None = None, *, lead: str = "", suffix: str = "", at: bool = False,
) -> re.Pattern[str]:
    r"""The pattern of a name used to address someone, after ``lead`` and before ``suffix`` (regular expressions with
    no group; default nothing). BF-1057 (#2142) slice 2b (D2).

    With no non-empty callsign in ``known_callsigns`` the name is ``(\w+)``, or ``@?(\w+)`` when ``at``: the hand-off
    parsers' reading before slice 2b. Otherwise a callsign written as registered, capitalisation included, and not
    followed by a word character is tried first, then that word: ``O'Brien,`` and ``Number One:`` name those
    callsigns, while ``Number one priority,`` names no one. When ``at``, an ``@`` followed by a callsign in any case
    (the mention grammar) is tried before both. Read the name with :func:`mention_name`. ``known_callsigns`` is
    traversed exactly once.
    """
    names = sorted({name for name in known_callsigns or () if name}, key=lambda name: (-len(name), name.casefold()))
    word = r"@?(\w+)" if at else r"(\w+)"
    if not names:
        return re.compile(lead + word + suffix)
    alternatives = "|".join(re.escape(name) for name in names)
    mention = rf"@(?i:({alternatives}))(?!\w)|" if at else ""
    return re.compile(rf"{lead}(?:{mention}({alternatives})(?!\w)|{word}){suffix}")
```

Builder notes for P-GRM-1:
- The `names = sorted(...)` line repeats `mention_pattern`'s on purpose (D6, F3); do not edit `mention_pattern`.
- No `re.IGNORECASE` on the whole pattern: only the `@` branch ignores case (M5, V2 `number one, status?`).
- The callsign branches come before the word branch; the regex backtracks from a callsign that fails its suffix into the word.

### Section 2: `src/probos/crew_profile.py`

**P-CRW-1** (`:22-27`)

SEARCH:
```python
from pathlib import Path
from typing import Any, ClassVar, TYPE_CHECKING

from probos.callsign_grammar import mention_name, mention_pattern

if TYPE_CHECKING:
```
REPLACE:
```python
from pathlib import Path
from typing import Any, ClassVar, TYPE_CHECKING

from probos.callsign_grammar import address_pattern, mention_name, mention_pattern

if TYPE_CHECKING:
```

**P-CRW-2** (`:965-968`)

SEARCH:
```python
def extract_directed_callsign(text: str) -> str | None:
    r"""AD-951: the callsign a message is DIRECTED TO at its start, or None.

    Captures Conversation-Analysis turn-allocation rule 1a ("current speaker
```
REPLACE:
```python
def extract_directed_callsign(text: str, known_callsigns: Iterable[str] | None = None) -> str | None:
    r"""AD-951: the callsign a message is DIRECTED TO at its start, or None.

    Captures Conversation-Analysis turn-allocation rule 1a ("current speaker
```

**P-CRW-3** (`:983-997`)

SEARCH:
```python
    is harmlessly ignored there. Reuses the same @(\w+) word primitive as the
    other parsers in this module.
    """
    if not text:
        return None
    stripped = text.lstrip()
    # @ form first (directed-mention discipline: a LEADING @callsign).
    m = re.match(r'@(\w+)\b', stripped)
    if m:
        return m.group(1).lower()
    # Vocative form: a leading word immediately followed by ',' or ':'.
    m = re.match(r'(\w+)\s*[,:]', stripped)
    if m:
        return m.group(1).lower()
    return None
```
REPLACE:
```python
    is harmlessly ignored there. Reuses the same @(\w+) word primitive as the
    other parsers in this module.

    BF-1057 (#2142) slice 2b (D2-D3): with ``known_callsigns`` (the room's or the registry's callsigns) the @ form is
    read by the one grammar, ``probos.callsign_grammar`` (``@O'Brien`` gives ``o'brien``, in any case), and the
    vocative first tries those callsigns as registered, capitalisation included, then the word as before:
    ``O'Brien, ...`` and ``Number One: ...`` name them, ``Number one priority, ...`` names no one. Without them it
    reads as before. The vocabulary is read once.
    """
    if not text:
        return None
    known = tuple(known_callsigns or ())
    stripped = text.lstrip()
    # @ form first (directed-mention discipline: a LEADING @callsign).
    m = mention_pattern(known).match(stripped)
    if m:
        return mention_name(m).lower()
    # Vocative form: a leading word immediately followed by ',' or ':'.
    m = address_pattern(known, suffix=r'\s*[,:]').match(stripped)
    if m:
        return mention_name(m).lower()
    return None
```

**P-CRW-4** (`:1006-1009`)

SEARCH:
```python
def extract_handoff_callsign(text: str) -> str | None:
    r"""BF-619: the callsign an agent hands the turn to, at the START or END
    of its message, or None.

```
REPLACE:
```python
def extract_handoff_callsign(text: str, known_callsigns: Iterable[str] | None = None) -> str | None:
    r"""BF-619: the callsign an agent hands the turn to, at the START or END
    of its message, or None.

```

**P-CRW-5** (`:1033-1042`)

SEARCH:
```python
    the lower-cased callsign or None; resolution to an actual participant
    happens at the call site, so a false vocative ("Well,", "So,") is harmlessly
    ignored there.
    """
    if not text:
        return None
    # 1. leading address (the AD-951 strict form).
    leading = extract_directed_callsign(text)
    if leading:
        return leading
```
REPLACE:
```python
    the lower-cased callsign or None; resolution to an actual participant
    happens at the call site, so a false vocative ("Well,", "So,") is harmlessly
    ignored there.

    BF-1057 (#2142) slice 2b (D2-D3): with ``known_callsigns`` each case reads a known name whole, as
    ``extract_directed_callsign`` does: a bare name only as registered, capitalisation included (``... O'Brien, your
    read?``, ``what do you think, Number One?``), an ``@`` name in any case, and the word as before where no known
    name fits. Without them it reads as before. The vocabulary is read once.
    """
    if not text:
        return None
    known = tuple(known_callsigns or ())
    # 1. leading address (the AD-951 strict form).
    leading = extract_directed_callsign(text, known_callsigns=known)
    if leading:
        return leading
```

**P-CRW-6** (`:1047-1056`)

SEARCH:
```python
    last = sentences[-1]
    # 2. final sentence opening with a vocative ("Yeo, ..." / "@yeo ..." / "Yeo: ...").
    m = re.match(r'@?(\w+)\s*[,:]', last)
    if m:
        return m.group(1).lower()
    # 3. trailing comma-vocative ("..., Yeo"): a callsign as the LAST token,
    #    preceded by a comma (the comma rules out "with Yeo" / "told Yeo").
    m = re.search(r',\s*@?(\w+)\s*$', last)
    if m:
        return m.group(1).lower()
```
REPLACE:
```python
    last = sentences[-1]
    opening = address_pattern(known, suffix=r'\s*[,:]', at=True)
    # 2. final sentence opening with a vocative ("Yeo, ..." / "@yeo ..." / "Yeo: ...").
    m = opening.match(last)
    if m:
        return mention_name(m).lower()
    # 3. trailing comma-vocative ("..., Yeo"): a callsign as the LAST token,
    #    preceded by a comma (the comma rules out "with Yeo" / "told Yeo").
    m = address_pattern(known, lead=r',\s*', suffix=r'\s*$', at=True).search(last)
    if m:
        return mention_name(m).lower()
```

**P-CRW-7** (`:1065-1069`)

SEARCH:
```python
    for s in reversed(sentences[-(_HANDOFF_WINDOW + 1):-1]):
        m = re.match(r'@?(\w+)\s*[,:]', s)
        if m:
            return m.group(1).lower()
    return None
```
REPLACE:
```python
    for s in reversed(sentences[-(_HANDOFF_WINDOW + 1):-1]):
        m = opening.match(s)
        if m:
            return mention_name(m).lower()
    return None
```

Builder notes for P-CRW-1..7:
- P-CRW-3 and P-CRW-5 hold no non-ASCII character; the em dashes of both docstrings (`:971`, `:1031`) are outside every SEARCH and stay as they are.
- `re` stays imported (`re.sub` in `extract_callsign_mention`, `re.split` at `:1044`).
- Keep `known = tuple(...)` after `if not text` and before the first pattern (M10, M15).

### Section 3: `src/probos/routers/thread_fanout.py`

**P-FAN-1** (`:55-60`)

SEARCH:
```python
from probos.avatars.divergence_detector import strip_intent_self_tag
from probos.crew_profile import (
    extract_all_leading_callsign_mentions,
    extract_directed_callsign,
    extract_handoff_callsign,
)
```
REPLACE:
```python
from probos.avatars.divergence_detector import strip_intent_self_tag
from probos.callsign_grammar import find_mentions
from probos.crew_profile import (
    extract_all_leading_callsign_mentions,
    extract_directed_callsign,
    extract_handoff_callsign,
)
```

**P-FAN-2** (`:239-247`)

SEARCH:
```python
    # @-mentions in the Captain turn -> hard-include set (lower-cased callsigns).
    mention_callsigns: set[str] = set()
    try:
        leading, _ = extract_all_leading_callsign_mentions(captain_body or "")
        mention_callsigns.update(leading)
        for m in re.findall(r"@(\w+)", captain_body or ""):
            mention_callsigns.add(m.lower())
    except Exception:
        logger.debug("AD-915: mention parse failed", exc_info=True)
```
REPLACE:
```python
    # @-mentions in the Captain turn -> hard-include set (lower-cased callsigns).
    # BF-1057 (#2142) slice 2b (D4-D5): both readers use the one grammar with the registry's callsigns, so "@O'Brien"
    # and "@Number One" are whole names. Read only when the turn holds an "@" (every mention begins with one), so a
    # plain turn leaves the registry unread, as before. Tier-2: a missing registry or a failed read gives no
    # vocabulary, and "@word" is read as before.
    known_callsigns: tuple[str, ...] = ()
    if "@" in (captain_body or ""):
        try:
            known_callsigns = tuple(runtime.callsign_registry.all_callsigns().values())
        except Exception:
            logger.debug("BF-1057: callsign vocabulary unavailable; reading @word mentions", exc_info=True)
    mention_callsigns: set[str] = set()
    try:
        leading, _ = extract_all_leading_callsign_mentions(captain_body or "", known_callsigns=known_callsigns)
        mention_callsigns.update(leading)
        for m in find_mentions(captain_body or "", known_callsigns):
            mention_callsigns.add(m.lower())
    except Exception:
        logger.debug("AD-915: mention parse failed", exc_info=True)
```

**P-FAN-3** (`:1623-1625`)

SEARCH:
```python
    if policy_on:
        _leading = extract_directed_callsign(captain_body or "")
        _participant_cs = {c.lower() for c in _roster_callsigns.values() if c}
```
REPLACE:
```python
    if policy_on:
        # BF-1057 (#2142) slice 2b (D4): the room's callsigns, already in hand, so "O'Brien, ..." reads whole.
        _leading = extract_directed_callsign(captain_body or "", known_callsigns=_roster_callsigns.values())
        _participant_cs = {c.lower() for c in _roster_callsigns.values() if c}
```

**P-FAN-4** (`:1746-1749`)

SEARCH:
```python
            if next_speaker_sel:
                for r in last:
                    cs = extract_handoff_callsign(r.get("text") or "")
                    if cs and cs != (r.get("callsign") or "").lower():
```
REPLACE:
```python
            if next_speaker_sel:
                for r in last:
                    # BF-1057 (#2142) slice 2b (D4): the room's callsigns, already in hand, so "... O'Brien, your
                    # read?" and "what do you think, Number One?" hand the turn to that member.
                    cs = extract_handoff_callsign(r.get("text") or "", known_callsigns=_roster_callsigns.values())
                    if cs and cs != (r.get("callsign") or "").lower():
```

Builder notes for P-FAN-1..4:
- `re` stays imported (`:82`, `:83`, `:140`).
- Keep the vocabulary read in its own `try`, outside the mention-parse `try` (M27, F6), and behind the `"@"` test (M26, F4).

### Section 4: `src/probos/cognitive/conversation_trust.py`

**P-TRU-1** (`:150-158`)

SEARCH:
```python
    seen: set[tuple[str, str]] = set()
    out: list[ConversationCorrectionSignal] = []
    spoke_callsign: dict[str, str] = {}  # callsign.lower() -> most-recent prior agent_id
    for r in replies:
        corrector = r.get("agent_id", "")
        text = r.get("text", "")
        cue_m = _CORRECTION_CUE_RE.search(text or "")
        if cue_m and corrector:
            cs = extract_directed_callsign(text)
```
REPLACE:
```python
    seen: set[tuple[str, str]] = set()
    out: list[ConversationCorrectionSignal] = []
    spoke_callsign: dict[str, str] = {}  # callsign.lower() -> most-recent prior agent_id
    # BF-1057 (#2142) slice 2b (D4): the batch's own speaker callsigns, so "O'Brien, that's not right" names O'Brien.
    known_callsigns = tuple((r.get("callsign", "") or "") for r in replies)
    for r in replies:
        corrector = r.get("agent_id", "")
        text = r.get("text", "")
        cue_m = _CORRECTION_CUE_RE.search(text or "")
        if cue_m and corrector:
            cs = extract_directed_callsign(text, known_callsigns=known_callsigns)
```

### Section 5: `src/probos/cognitive/source_governance.py`

**P-SRC-1** (`:19-24`)

SEARCH:
```python
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)
```
REPLACE:
```python
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from probos.callsign_grammar import mention_name, mention_pattern

logger = logging.getLogger(__name__)
```

**P-SRC-2** (`:707-712`)

SEARCH:
```python
    # --- 3. Agent / participant pass ---
    # First try @callsign extraction
    _at_mention = _re.search(r'@(\w+)', remaining)
    if _at_mention:
        trigger_agent = _at_mention.group(1)
        remaining = remaining[:_at_mention.start()] + remaining[_at_mention.end():]
```
REPLACE:
```python
    # --- 3. Agent / participant pass ---
    # First try @callsign extraction
    # BF-1057 (#2142) slice 2b (D4): read by the one grammar with ``known_callsigns``, so "@O'Brien" and "@Number One"
    # are whole names, each as written; without them, "@word" as before.
    _at_mention = mention_pattern(known_callsigns).search(remaining)
    if _at_mention:
        trigger_agent = mention_name(_at_mention)
        remaining = remaining[:_at_mention.start()] + remaining[_at_mention.end():]
```

Builder note for P-SRC-1/2: `_re` stays imported (`:393`; used throughout). `known_callsigns` stays a list for the indicator pass (`:718-723`).

### Section 6: `tests/test_bf1057_s2b_handoff_parsers.py` (new file, full) (P-NEW-1)

```python
"""BF-1057 (#2142) slice 2b: an agent's "... O'Brien, your read?" addresses O'Brien.

Contract: prompts/bf-1057-slice-2b-handoff-parsers-and-vocatives.md (D1-D6). The parser cases are pure; V1 compares
the two hand-off parsers with copies of their bodies at the slice 2a head. The fan-out cases run group_chat_fanout over
test_ad951's environment (real ChatThreadStore, real IntentBus, scripted agents) with slice 2a's real CallsignRegistry
over the default crew in place of its stand-in; F7 and F8 run the tracked facilitation values in a gated room of five.
No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.chat_facilitator import facilitation_mode
from probos.cognitive.conversation_trust import detect_conversation_corrections
from probos.cognitive.source_governance import parse_anchor_query
from probos.config import GroupChatConfig
from probos.crew_profile import extract_directed_callsign, extract_handoff_callsign
from probos.routers.thread_fanout import _assemble_speaker_signals, group_chat_fanout
from tests.test_ad951_next_speaker_selection import (
    _build_env,
    _FakeAgent,
    _FakeRegistry,
)
from tests.test_bf1057_s2a_captain_entry_points import (
    _CREW,
    _EMPTY,
    _NAMED_FIRST,
    _registry,
)

# crew_profile._HANDOFF_WINDOW at the slice 2a head, frozen with the copies below.
_OLD_HANDOFF_WINDOW = 2


def _old_directed(text: str) -> str | None:
    """extract_directed_callsign at the slice 2a head (crew_profile.py:965-997): the no-vocabulary oracle."""
    if not text:
        return None
    stripped = text.lstrip()
    m = re.match(r'@(\w+)\b', stripped)
    if m:
        return m.group(1).lower()
    m = re.match(r'(\w+)\s*[,:]', stripped)
    if m:
        return m.group(1).lower()
    return None


def _old_handoff(text: str) -> str | None:
    """extract_handoff_callsign at the slice 2a head (crew_profile.py:1006-1069)."""
    if not text:
        return None
    leading = _old_directed(text)
    if leading:
        return leading
    sentences = [s.strip() for s in re.split(r'[.!?]+', text) if s.strip()]
    if not sentences:
        return None
    last = sentences[-1]
    m = re.match(r'@?(\w+)\s*[,:]', last)
    if m:
        return m.group(1).lower()
    m = re.search(r',\s*@?(\w+)\s*$', last)
    if m:
        return m.group(1).lower()
    for s in reversed(sentences[-(_OLD_HANDOFF_WINDOW + 1):-1]):
        m = re.match(r'@?(\w+)\s*[,:]', s)
        if m:
            return m.group(1).lower()
    return None


@pytest.mark.parametrize("text", [
    "@yeo what is your read?",
    "Yeo, what is your read?",
    "Yeo: what is your read?",
    "OPS, status please",
    "@Ops",
    "Data shows the variance is high",
    "I agree with @yeo on this",
    "",
    "   ",
    "Looking at the data. Yeo, anything on your end?",
    "What do you think, Yeo?",
    "The loop is warm. Anvil, you're in Engineering - is it fine? Then go.",
    "Looking at it. @yeo, your read?",
    "The coolant drifted overnight. O'Brien, your read?",
    "What do you think, Number One?",
    "@O'Brien, status?",
    "Number one priority, the coolant.",
    "I see it, ",
])
def test_without_known_callsigns_the_handoff_parsers_read_as_before(text: str) -> None:
    """D3: no vocabulary, or an empty one of any form, gives exactly what the slice 2a head's bodies give."""
    expected = (_old_directed(text), _old_handoff(text))
    assert (extract_directed_callsign(text), extract_handoff_callsign(text)) == expected
    for vocabulary in _EMPTY:
        got = (
            extract_directed_callsign(text, known_callsigns=vocabulary()),
            extract_handoff_callsign(text, known_callsigns=vocabulary()),
        )
        assert got == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("O'Brien, your read?", "o'brien"),  # registered capitalisation, an apostrophe
    ("Number One: status?", "number one"),  # a space; a colon
    ("Number One , status?", "number one"),  # whitespace before the comma
    ("Number one priority, the coolant.", None),  # not as registered: addresses no one
    ("Number One priority, the coolant.", None),  # as registered, but no comma or colon after the name
    ("number one, status?", None),  # not as registered
    ("O'Brien's read, please.", None),  # a possessive
    ("Tuckerman, status?", "tuckerman"),  # a name that starts a longer word: the word, as today
    ("Number Ones, listen.", None),  # a word character after the name
    ("\"O'Brien, stop,\" she said.", None),  # inside quotes
    ("O'Brien, Tucker, your reads?", "o'brien"),  # two names: the first
    ("tucker, status?", "tucker"),  # a single-word name in any case: the word, as today
    ("Picard, your orders?", "picard"),  # an unknown name, as today
    ("@o'brien what now?", "o'brien"),  # an @ name in any case
    ("@Number One", "number one"),  # an @ name at the end of the text
    ("I agree with O'Brien, mostly.", None),  # not leading
])
def test_a_leading_address_reads_a_known_name_whole(text: str, expected: str | None) -> None:
    """D2: extract_directed_callsign with the crew's callsigns."""
    assert extract_directed_callsign(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("The coolant drifted overnight. O'Brien, your read?", "o'brien"),  # case 2
    ("What do you think, O'Brien?", "o'brien"),  # case 3: a name at the end
    ("What do you think, Number One?", "number one"),  # case 3: a multi-word name at the end
    ("Loop B is warm. Number One, is that expected? Let me know.", "number one"),  # case 4
    ("O'Brien, loop B is warm. It rose overnight. The pumps are fine. Thoughts?", "o'brien"),  # case 1 only
    ("Over to you. @Number One, thoughts?", "number one"),  # case 2, an @ name
    ("Good point, @o'brien", "o'brien"),  # case 3, an @ name in any case
    ("Number one priority, the coolant.", None),  # not as registered
    ("What do you think, number one?", None),  # not as registered, at the end
    ("I trust O'Brien's read on this.", None),  # a possessive
    ("I told O'Brien. Then I left.", None),  # referential
    ("Loop B is warm, Tuckerman", "tuckerman"),  # a name that starts a longer word: the word, as today
    ("Picard, your orders?", "picard"),  # an unknown name, as today
])
def test_a_handoff_reads_a_known_name_whole(text: str, expected: str | None) -> None:
    """D2: extract_handoff_callsign with the crew's callsigns, cases 1-4."""
    assert extract_handoff_callsign(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("parse", "text", "expected"), [
    (extract_directed_callsign, "Number One, status?", "number one"),
    (extract_handoff_callsign, "Looking at the logs. O'Brien, your read?", "o'brien"),
], ids=["directed", "handoff"])
def test_a_one_shot_vocabulary_is_read_once(parse: Callable[..., Any], text: str, expected: str) -> None:
    """D3: the vocabulary may be any iterable and is traversed once, so an iterator or a generator reads as the tuple."""
    assert parse(text, known_callsigns=_NAMED_FIRST) == expected
    assert parse(text, known_callsigns=iter(_NAMED_FIRST)) == expected
    assert parse(text, known_callsigns=(name for name in _NAMED_FIRST)) == expected


def test_the_address_pattern_reads_as_the_rule_says() -> None:
    """D2: the pre-change pattern texts without callsigns; with them, bounded, longest first, escaped, an @ name in
    any case and a bare name only as registered."""
    from probos.callsign_grammar import address_pattern, mention_name

    assert address_pattern().pattern == r"(\w+)"
    assert address_pattern(at=True).pattern == r"@?(\w+)"
    assert address_pattern(["", ""], lead=r",\s*", suffix=r"\s*$", at=True).pattern == r",\s*@?(\w+)\s*$"

    def read(known: tuple[str, ...], text: str, *, at: bool = False) -> str:
        match = address_pattern(known, at=at).match(text)
        assert match is not None, text
        return mention_name(match)

    assert read(("Tucker",), "Tuckerman") == "Tuckerman"
    assert read(("Tucker",), "@Tuckerman", at=True) == "Tuckerman"
    assert read(("Number", "Number One"), "Number One") == "Number One"  # callsigns before the word (M7, M33)
    assert read(("Dr. Crusher",), "DrX Crusher") == "DrX"
    assert read(("O'Brien",), "@o'brien", at=True) == "o'brien"
    assert read(("O'Brien",), "o'brien") == "o"


@pytest.mark.parametrize(("query", "known", "trigger", "rest"), [
    ("what did @O'Brien report", None, "O", "what did 'Brien report"),
    ("what did @Worf observe", ["Worf"], "Worf", "what did observe"),
])
def test_without_known_callsigns_the_anchor_query_reads_as_before(
    query: str, known: list[str] | None, trigger: str, rest: str,
) -> None:
    """D3: parse_anchor_query reads @word without a vocabulary, and a single-word name the same with one."""
    anchor = parse_anchor_query(query, known_callsigns=known)
    assert (anchor.trigger_agent, anchor.semantic_query) == (trigger, rest)


@pytest.mark.parametrize(("query", "trigger", "rest"), [
    ("what did @O'Brien report about the coolant", "O'Brien", "what did report about the coolant"),
    ("what did @Number One decide about the coolant", "Number One", "what did decide about the coolant"),
    ("what did @picard say", "picard", "what did say"),
])
def test_an_anchor_query_reads_a_whole_mention(query: str, trigger: str, rest: str) -> None:
    """D4: the anchor query reads @O'Brien and @Number One whole, as written; an unknown name as before."""
    anchor = parse_anchor_query(query, known_callsigns=list(_CREW))
    assert (anchor.trigger_agent, anchor.semantic_query, anchor.has_anchor_signal) == (trigger, rest, True)


@pytest.mark.parametrize(("name", "correction"), [
    ("O'Brien", "O'Brien, that's not right: loop B reads 60."),
    ("Number One", "Number One, you're mistaken about the valves."),
])
def test_a_correction_addressed_to_a_whole_name_is_detected(name: str, correction: str) -> None:
    """D4: the detector reads its batch's speaker callsigns, so the correction is attributed to that speaker."""
    replies = [
        {"agent_id": "named1", "callsign": name, "text": "Loop B reads 40 and the valves are shut."},
        {"agent_id": "tucker1", "callsign": "Tucker", "text": correction},
    ]
    out = detect_conversation_corrections(replies, intent_type="coolant", max_signals=4)
    assert [(s.corrected_agent_id, s.corrector_id) for s in out] == [("named1", "tucker1")]


@pytest.mark.parametrize("replies", [
    [
        {"agent_id": "one1", "callsign": "Number One", "text": "Loop B reads 40."},
        {"agent_id": "tucker1", "callsign": "Tucker", "text": "Number one, you're mistaken about loop B."},
    ],
    [
        {"agent_id": "bones1", "callsign": "Bones", "text": "Loop B reads 40."},
        {"agent_id": "tucker1", "callsign": "Tucker", "text": "O'Brien, that's not right."},
    ],
], ids=["not-as-registered", "not-in-the-batch"])
def test_a_correction_needs_the_name_as_registered_and_a_prior_speaker(replies: list[dict[str, str]]) -> None:
    """D2, D4: a bare name not written as registered, or one no prior reply spoke as, gives no signal."""
    assert detect_conversation_corrections(replies, intent_type="coolant", max_signals=4) == []


_ROOM = {
    "tucker1": "training_officer", "bones1": "diagnostician", "obrien1": "operations_officer", "one1": "architect",
}
_QUIET = {
    "bones1": ["Crew vitals look steady."],
    "obrien1": ["Valves checked twice already."],
    "one1": ["Plan stands as briefed."],
}


def _room(
    tmp_path: Path, gc: GroupChatConfig, scripts: dict[str, list[str]], agents: dict[str, str] | None = None,
) -> tuple[Any, Any, list[str]]:
    """test_ad951's environment with the real registry over the default crew in place of its stand-in."""
    agents = agents or _ROOM
    store, runtime, _ = _build_env(tmp_path, agents=agents, callsigns={}, scripts=scripts, gc=gc)
    runtime.callsign_registry = _registry()
    return store, runtime, list(agents)


async def _fan(store: Any, runtime: Any, participants: list[str], body: str) -> list[str]:
    thread = store.create_thread(title="room", participants=participants)
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=body)
    replies = await group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=captain)
    return [reply["agent_id"] for reply in replies]


@pytest.mark.parametrize(("handoff", "addressed"), [
    ("The coolant drifted overnight. O'Brien, your read?", "obrien1"),
    ("Loop B reads warm. What do you think, Number One?", "one1"),
], ids=["apostrophe", "space"])
async def test_a_handoff_to_a_whole_name_gives_that_member_the_next_turn(
    tmp_path: Path, handoff: str, addressed: str,
) -> None:
    """The issue's acceptance in the fan-out: Tucker hands off, and the addressed member takes round 1. Without the
    vocabulary round 1 is the default pick, Bones (participant order). Scale-aware facilitation is at its Pydantic
    default (off), so the room of four is capped; F7 runs the tracked values."""
    gc = GroupChatConfig(
        agent_reactivity_enabled=True, max_agent_rounds=1,
        max_speakers_per_turn=1, agent_next_speaker_selection_enabled=True,
    )
    store, runtime, room = _room(tmp_path, gc, {"tucker1": [handoff], **_QUIET})
    assert await _fan(store, runtime, room, "@Tucker kick us off") == ["tucker1", addressed]


@pytest.mark.parametrize(("body", "expected"), [
    ("@O'Brien @Tucker status?", ["obrien1", "tucker1"]),
    ("@Tucker @O'Brien status?", ["obrien1", "tucker1"]),
    ("Status please, @O'Brien and @Tucker", ["obrien1", "tucker1"]),
    ("@Number One what is the plan?", ["one1"]),
], ids=["obrien-first", "tucker-first", "after-prose", "number-one"])
async def test_the_captain_brings_in_every_member_named(tmp_path: Path, body: str, expected: list[str]) -> None:
    """Acceptance: every member the Captain @-names is hard-included past the cap of one."""
    store, runtime, room = _room(tmp_path, GroupChatConfig(max_speakers_per_turn=1), {})
    assert sorted(await _fan(store, runtime, room, body)) == expected


async def test_a_captains_vocative_to_a_whole_name_is_a_directed_turn(tmp_path: Path) -> None:
    """D4 at the turn-mode read: a directed turn is not a broadcast, so the round-robin (every member once) does not
    run and the discussion cap of one extra round holds. Which member speaks is still the facilitator's: round 0
    hard-includes only @-mentions. Without the vocabulary the turn is classed broadcast and all three speak."""
    agents = {aid: _ROOM[aid] for aid in ("tucker1", "bones1", "obrien1")}
    gc = GroupChatConfig(
        agent_reactivity_enabled=True, max_agent_rounds=1, max_speakers_per_turn=1,
        turn_mode_policy_enabled=True, broadcast_terminator_enabled=True,
    )
    scripts = {"tucker1": ["Coolant loop alpha nominal."], **_QUIET}
    store, runtime, room = _room(tmp_path, gc, scripts, agents)
    body = "O'Brien, what do you all think about the coolant?"
    assert await _fan(store, runtime, room, body) == ["tucker1", "bones1"]


# A room of five under the tracked facilitation values. config/system.yaml sets
# scale_aware_facilitation_enabled: true and facilitation_gate_threshold: 5, so a room of five or more stays
# gated by max_speakers_per_turn: 1 (AD-956). A room of 2-4 is advisory there: every member may answer in
# round 0, and the next round, which excludes the last round's speakers, has no one left for a hand-off.
# That is pre-existing and not pinned here (contract section 15, F4).
_GATED_ROOM = {**_ROOM, "troi1": "counselor"}


def _tracked_facilitation(**flags: Any) -> GroupChatConfig:
    """The tracked file's facilitation values, mirrored rather than read from config/system.yaml, plus ``flags``."""
    gc = GroupChatConfig(
        max_speakers_per_turn=1, scale_aware_facilitation_enabled=True, facilitation_gate_threshold=5, **flags,
    )
    assert facilitation_mode(len(_GATED_ROOM), threshold=gc.facilitation_gate_threshold) == "gating"  # premise
    return gc


@pytest.mark.parametrize(("handoff", "addressed"), [
    ("The coolant drifted overnight. O'Brien, your read?", "obrien1"),
    ("Loop B reads warm. What do you think, Number One?", "one1"),
], ids=["apostrophe", "space"])
async def test_a_handoff_in_a_gated_room_gives_that_member_the_next_turn(
    tmp_path: Path, handoff: str, addressed: str,
) -> None:
    """The issue's acceptance under the tracked facilitation values: in a gated room of five, Tucker hands
    off and the addressed member takes round 1. Without the vocabulary round 1 is the default pick, Bones
    (participant order)."""
    gc = _tracked_facilitation(
        agent_reactivity_enabled=True, max_agent_rounds=1, agent_next_speaker_selection_enabled=True,
    )
    store, runtime, room = _room(tmp_path, gc, {"tucker1": [handoff], **_QUIET}, _GATED_ROOM)
    assert await _fan(store, runtime, room, "@Tucker kick us off") == ["tucker1", addressed]


@pytest.mark.parametrize("body", [
    "@O'Brien @Tucker status?",
    "Status please, @O'Brien and @Tucker",
], ids=["leading", "after-prose"])
async def test_the_captain_brings_in_every_member_named_in_a_gated_room(tmp_path: Path, body: str) -> None:
    """Acceptance under the tracked facilitation values: in a gated room of five, both members the Captain
    @-names are hard-included past the cap of one."""
    store, runtime, room = _room(tmp_path, _tracked_facilitation(), {}, _GATED_ROOM)
    assert sorted(await _fan(store, runtime, room, body)) == ["obrien1", "tucker1"]


class _CountingCallsigns:
    """The real registry over the default crew, counting reads of the whole roster; ``fail`` makes the read raise."""

    def __init__(self, *, fail: bool = False) -> None:
        self.inner = _registry()
        self.reads = 0
        self.fail = fail

    def get_callsign(self, agent_type: str) -> str:
        return self.inner.get_callsign(agent_type)

    def all_callsigns(self) -> dict[str, str]:
        self.reads += 1
        if self.fail:
            raise RuntimeError("roster unavailable")
        return self.inner.all_callsigns()


def _mentioned(callsigns: _CountingCallsigns, body: str, candidates: list[str]) -> dict[str, bool]:
    runtime = SimpleNamespace(
        registry=_FakeRegistry({aid: _FakeAgent(agent_type) for aid, agent_type in _ROOM.items()}),
        callsign_registry=callsigns,
        ontology=None,
    )
    return {s.agent_id: s.mentioned for s in _assemble_speaker_signals(runtime, body, candidates, [])}


def test_the_roster_is_read_once_and_only_for_a_turn_with_an_at_sign() -> None:
    """D5: a plain trigger leaves the registry unread; a trigger with an @ reads the roster once for both readers."""
    callsigns = _CountingCallsigns()
    room = ["tucker1", "obrien1", "bones1"]
    plain = _mentioned(callsigns, "Tucker: loop B is warm, O'Brien", room)
    assert plain == {"tucker1": False, "obrien1": False, "bones1": False}
    assert callsigns.reads == 0
    named = _mentioned(callsigns, "@O'Brien @Tucker hi", room)
    assert named == {"tucker1": True, "obrien1": True, "bones1": False}
    assert callsigns.reads == 1


def test_a_multi_word_name_does_not_also_mention_its_first_word() -> None:
    """D4: with a member called "Number" beside Number One, "@Number One" mentions only Number One (the leading run
    reads by the same vocabulary as the scan)."""
    callsigns = _CountingCallsigns()
    callsigns.inner.set_callsign("diagnostician", "Number")
    assert _mentioned(callsigns, "@Number One what is the plan?", ["bones1", "one1"]) == {
        "bones1": False, "one1": True,
    }


def test_a_failed_roster_read_keeps_reading_word_mentions() -> None:
    """D5: Tier-2: a raising roster read gives no vocabulary, and @Tucker is still read."""
    callsigns = _CountingCallsigns(fail=True)
    assert _mentioned(callsigns, "@Tucker hi", ["bones1", "tucker1"]) == {"bones1": False, "tucker1": True}
```

Builder notes for P-NEW-1:
- `address_pattern` is imported inside V5 so that, against the slice 2a head, only V5 fails on the import and every other case fails or passes on its own (the red-first in section 9).
- Import only the named helpers from the two test modules, never a `test_*` function (pytest would collect it twice).
- `asyncio_mode = "auto"` (`pyproject.toml:181`): the async tests need no mark.
- F7 and F8 mirror the tracked facilitation values; they do not read `config/system.yaml`. `_tracked_facilitation`'s premise assertion fails loudly if the room shrinks below the threshold (a room of 2-4 would be advisory and F7 would test nothing).

## 7. Mutation table (to execute; not run)

Anchors are on the post-change files. The campaign runs the focused command's files. Each mutant is applied alone. Ids without a file are tests in `tests/test_bf1057_s2b_handoff_parsers.py`.

| # | Mutant (anchor -> replacement) | Killed by |
|---|---|---|
| M1 | `callsign_grammar.py`: `word = r"@?(\w+)" if at else r"(\w+)"` -> `word = r"@?(\w+)"` | V5 (`address_pattern().pattern`) |
| M2 | same anchor -> `word = r"(\w+)"` | V1 `Looking at it. @yeo, your read?` (case 2 loses `yeo`); V5 |
| M3 | `callsign_grammar.py`: delete `    if not names:` and the `return re.compile(lead + word + suffix)` under it | V5 (pattern texts); V1 `I see it, ` (an empty alternation matches; `mention_name` raises `StopIteration`) |
| M4 | `callsign_grammar.py`: `({alternatives})(?!\w)\|{word}` -> `({alternatives})\|{word}` | V5 `Tuckerman` |
| M5 | `callsign_grammar.py`: `@(?i:({alternatives}))` -> `@({alternatives})` | V3 `Good point, @o'brien`; V5 `@o'brien` |
| M6 | `callsign_grammar.py`: `mention = rf"@(?i:({alternatives}))(?!\w)\|" if at else ""` -> `mention = ""` | V3 `Over to you. @Number One, thoughts?`, `Good point, @o'brien` |
| M7 | `callsign_grammar.py` (in `address_pattern`): `key=lambda name: (-len(name), name.casefold())` -> `key=lambda name: (len(name), name.casefold())` | V5 `Number One` |
| M8 | `callsign_grammar.py` (in `address_pattern`): `if name}` -> `}` | V1 `I see it, ` under `["", ""]` (`StopIteration`) |
| M9 | `callsign_grammar.py` (in `address_pattern`): `re.escape(name)` -> `name` | V5 `DrX Crusher` |
| M10 | `crew_profile.py` (directed): `known = tuple(known_callsigns or ())` -> `known = known_callsigns or ()` | V4 directed (the iterator is spent by the `@` pattern) |
| M11 | `crew_profile.py`: `m = mention_pattern(known).match(stripped)` -> `m = mention_pattern().match(stripped)` | V2 `@o'brien what now?`, `@Number One` |
| M12 | `crew_profile.py`: `m = address_pattern(known, suffix=r'\s*[,:]').match(stripped)` -> `m = address_pattern(suffix=r'\s*[,:]').match(stripped)` | V2 `O'Brien, your read?`, `Number One: status?`, `O'Brien, Tucker, ...`; V3 `O'Brien, loop B ...` |
| M13 | `crew_profile.py` (directed vocative): `        return mention_name(m).lower()` (second) -> `        return mention_name(m)` | V2 `O'Brien, your read?` |
| M14 | M12's anchor -> `.search(stripped)` | V2 `I agree with O'Brien, mostly.` (a search finds the mid-text vocative) |
| M15 | `crew_profile.py` (hand-off): `known = tuple(known_callsigns or ())` -> `known = known_callsigns or ()` | V4 hand-off (case 1 spends the iterator) |
| M16 | `crew_profile.py`: `leading = extract_directed_callsign(text, known_callsigns=known)` -> `leading = extract_directed_callsign(text)` | V3 `O'Brien, loop B is warm. It rose ...` |
| M17 | `crew_profile.py`: `opening = address_pattern(known, suffix=r'\s*[,:]', at=True)` -> `opening = address_pattern(suffix=r'\s*[,:]', at=True)` | V3 cases 1, 4, 6 |
| M18 | `crew_profile.py`: `address_pattern(known, lead=r',\s*', suffix=r'\s*$', at=True)` -> `address_pattern(lead=r',\s*', suffix=r'\s*$', at=True)` | V3 `What do you think, O'Brien?`, `..., Number One?`, `Good point, @o'brien` |
| M19 | M18's anchor -> `at=False)` | V3 `Good point, @o'brien` |
| M20 | M17's anchor -> `at=False)` | V1 `Looking at it. @yeo, your read?`; V3 `Over to you. @Number One, thoughts?` |
| M21 | `crew_profile.py`: `        m = opening.match(s)` -> `        m = address_pattern(suffix=r'\s*[,:]', at=True).match(s)` | V3 `Loop B is warm. Number One, is that expected? ...` |
| M22 | `conversation_trust.py`: `extract_directed_callsign(text, known_callsigns=known_callsigns)` -> `extract_directed_callsign(text)` | T1 (both) |
| M23 | `conversation_trust.py`: `r.get("callsign", "")` (in `known_callsigns`) -> `r.get("agent_id", "")` | T1 (both) |
| M24 | `source_governance.py`: `mention_pattern(known_callsigns).search(remaining)` -> `mention_pattern().search(remaining)` | A1 `@O'Brien`, `@Number One` |
| M25 | `source_governance.py`: `trigger_agent = mention_name(_at_mention)` -> `trigger_agent = _at_mention.group(1)` | A1 `@picard` (`None`) |
| M26 | `thread_fanout.py`: `    if "@" in (captain_body or ""):` -> `    if True:` | F4 (`reads == 0` fails) |
| M27 | `thread_fanout.py`: delete the vocabulary `try:` / `except Exception:` / `logger.debug(...)` lines and dedent the read | F6 (`RuntimeError` out of `_assemble_speaker_signals`) |
| M28 | `thread_fanout.py`: `extract_all_leading_callsign_mentions(captain_body or "", known_callsigns=known_callsigns)` -> `extract_all_leading_callsign_mentions(captain_body or "")` | F5 (`bones1` mentioned) |
| M29 | `thread_fanout.py`: `find_mentions(captain_body or "", known_callsigns)` -> `find_mentions(captain_body or "")` | F2 `after-prose`; F5; F8 `after-prose` |
| M30 | `thread_fanout.py`: `extract_directed_callsign(captain_body or "", known_callsigns=_roster_callsigns.values())` -> `extract_directed_callsign(captain_body or "")` | F3 (three replies) |
| M31 | `thread_fanout.py`: `extract_handoff_callsign(r.get("text") or "", known_callsigns=_roster_callsigns.values())` -> `extract_handoff_callsign(r.get("text") or "")` | F1 (both: round 1 is Bones); F7 (both) |
| M32 | `thread_fanout.py`: move `known_callsigns = tuple(...)` into the mention-parse `try:` (one `try` for both) | F6 (the raise empties the mention set: `tucker1` is `False`) |
| M33 | `callsign_grammar.py` (branch order, formerly SV1): `rf"{lead}(?:{mention}({alternatives})(?!\w)\|{word}){suffix}"` -> `rf"{lead}(?:{mention}{word}\|({alternatives})(?!\w)){suffix}"` | V5 `read(("Number", "Number One"), "Number One")` (gives `Number`: with an empty suffix the word branch succeeds first) |

M33's equivalence holds only in the parsers' use: every parser builds the pattern with a suffix (`\s*[,:]` or `\s*$`) that fails on the callsign's next character, so the regex backtracks from the word into the callsign branch and reads the same. V5 calls `address_pattern` directly with no suffix, which is where the order shows. The reviewer killed it in round 1 (`assert 'Number' == 'Number One'`).

**No mutant survives.** Cells not covered (each with its reason):
- **N1** The proactive caller of `parse_anchor_query` (`proactive.py:2093-2106`): its query holds no `@`, so the change cannot reach it; not tested.
- **N2** The correction observer through the fan-out (`thread_fanout.py:1263-1286`): the wiring passes `all_replies` unchanged and is not edited; T1 and T2 test the detector the wiring calls.
- **N3** The address extension past the round cap (`:1763-1771`) with a whole name: it reads the same `addressed` set F1 proves; not run separately.
- **N4** Callsigns holding `.`, `!` or `?`: the hand-off's sentence split (`:1044`) cuts them before any pattern runs; none in the default crew (blind spot 3).
- **N5** Who takes the turn after a hand-off, beyond F7's case: the unchanged scheduler (D1's paragraph "Who takes the next turn (unchanged, not claimed)"; #2143 F4). Not pinned, because a pin of today's behaviour would have to be deleted when F4 is decided. (N5 and N6 of round 2 were folded into this line at the round-three brake.)

## 8. What This Does NOT Change

- Slice 2a's blocks, its module's existing three functions and its tests (D6).
- `_record_conversation_trust` and the positive trust credit; the correction observer stays observe-only; no flag default changes.
- Who speaks in round 0 on a Captain's bare vocative (`O'Brien, ...` without `@`): only `@` mentions are hard-included, as before (blind spot 1).
- The anchor query's indicator pass (`_AGENT_INDICATORS`, `source_governance.py:600-602`, `:714-729`): `about O'Brien` still reads `O` there (F4).
- `CallsignRegistry`, `ChatFacilitator`, every route, event and response shape.
- Who may take a turn: AD-956's advisory widening (`thread_fanout.py:1643-1651`), the cascade's exclusion of the last round's speakers (`:1730`, `:1777`), the exclusion of every speaker so far on a broadcast turn (`:1723-1725`), the end of the exchange when a round has no reply, the round cap and AD-961's extension budget. This slice changes only which names reach the `addressed` and mention sets. Whether an addressed member then answers follows those unchanged rules: it may answer, or the exclusion may drop it, and if no eligible member remains no one answers (D1's paragraph "Who takes the next turn (unchanged, not claimed)"; F4).
- The level of the vocabulary-read degradation log (`logger.debug`, beside AD-915's `logger.debug` for a failed mention parse): recorded as F5.

## 9. Acceptance Criteria

1. `git diff` of the commit touches under `src/` only the blocks P-GRM-1, P-CRW-1..7, P-FAN-1..4, P-TRU-1, P-SRC-1/2.
2. The focused command (section 5) passes at `-n 0`, with the 17 new functions (73 collected) present and none skipped, and slice 2a's and slice 1's files unchanged and passing.
3. Red-first: the new file against the slice 2a head (`73a598e90`, `src/` unchanged): **67 failed, 6 passed** of 73. The four cases added in review round 1 all fail: F7 (2) with `["tucker1", "bones1"]` (round 1 goes to the default pick; `_tracked_facilitation`'s premise holds at the head, since `facilitation_mode` predates this slice) and F8 (2) with `["tucker1"]` each (derived by reading, as F1 and F2 below; the round-1 counts of 63/6 were run). The rest, unchanged from round 0: V1 (18), V2 (16), V3 (13) and V4 (2) fail with `TypeError` (unexpected keyword `known_callsigns`; V1 reaches it after its first, keyword-free assertion). V5 fails with `ImportError` (`address_pattern`). A1's O'Brien and Number One cases (2) fail (`trigger_agent` `O`, `Number`). T1 (2) fail (`[]`). F1 (2) fail (`["tucker1", "bones1"]`). F2 (4) fail (`["tucker1"]` each). F3 fails (`["tucker1", "bones1", "obrien1"]`). F4 fails (`obrien1` not mentioned). F5 fails (`bones1` mentioned, `one1` not). P1 (2), A1 `@picard`, T2 (2) and F6 pass (the same either way). Quote F1's O'Brien failure. Derived by reading, not run.
4. Lint is a delta against the slice 2a head: `uvx ruff check --no-cache --output-format concise` on the five edited source files reports no diagnostic the head does not (compare by rule and message, not line number), and on the new test file reports none. Do not add any `# noqa`.
5. Leftovers: `uvx pyflakes` on the five edited files at the head and after reports no new unused name. The change makes no name unused: `re` stays used in `thread_fanout.py` (`:82`), `crew_profile.py` and `conversation_trust.py` (`:105`); `_re` in `source_governance.py`.
6. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` (slice 2a's numbers, which it left unchanged). No class is touched: every edit is in a module-level function; `probos.callsign_grammar` is an unranked top-level module, so the two new importers (`routers`, `cognitive`) add no layer edge (slice 2a D1).
7. The mutation table is executed: M1-M33 killed by the named tests; no mutant survives (M33 was SV1 before review round 1).
8. PROGRESS.md and DECISIONS.md carry the entries in section 14, and `scripts/gen_ad_ledger.py --check` passes.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Wanted from the orchestrator (could not run under the bridge):** the oracle (each SEARCH once, files byte for byte); the red-first of acceptance 3; the ruff and pyflakes deltas of acceptance 4 and 5; the architecture check of acceptance 6; the campaign of acceptance 7.

## 10. Verified Against Codebase (2026-12-13, slice 2a head `73a598e90` on main `b5cfc9a7`)

```
git log --oneline -3
  73a598e90 scratch: main b5cfc9a7 plus the slice 2a emit, a base for drafting slice 2b (never pushed)
  b5cfc9a7b Merge pull request #2145 ...
git show --stat 73a598e90
  callsign_grammar.py +45; channels/base.py, crew_profile.py, session.py, shell.py, chat.py, ward_room/models.py;
  tests/test_bf1057_s2a_captain_entry_points.py +407. No tracker file (slice 2a's entries are not on this head).
Grep extract_directed_callsign|extract_handoff_callsign|extract_all_leading_callsign_mentions src
  crew_profile.py:965, :1006, :1040; thread_fanout.py:57-59, :242, :1624, :1748; conversation_trust.py:23, :158
src/probos/callsign_grammar.py
  :16-17 import re; from collections.abc import Iterable; :23 def mention_pattern(...); :38 def mention_name; :43-45 find_mentions (end of file, 45 lines)
src/probos/crew_profile.py
  :22-25 pathlib, typing, blank, from probos.callsign_grammar import mention_name, mention_pattern
  :701 class CallsignRegistry; :734 agent_type = yaml_file.stem; :775-781 get_callsign, all_callsigns (dict copy)
  :793-800 set_callsign writes both maps; :965-997 extract_directed_callsign (@(\w+)\b :990, (\w+)\s*[,:] :994)
  :1003 _HANDOFF_WINDOW = 2; :1006-1069 extract_handoff_callsign (:1040 case 1, :1044 split, :1049, :1054, :1065-1068)
config/standing_orders/crew_profiles/*.yaml :2
  operations_officer "O'Brien"; architect "Number One"; training_officer "Tucker"; diagnostician "Bones"
src/probos/routers/thread_fanout.py
  :21 import re; :55-60 imports; :82-83, :140 re.compile; :153-179 classify_broadcast, classify_turn_mode
  :226-247 _assemble_speaker_signals and its mention scan; :268-276 candidate callsign and the hard-include
  :366-384 _resolve_callsigns (get_callsign); :512 _fan_one_round; :573-575 _assemble_speaker_signals call
  :677-682 reply callsign from get_callsign; :1185-1245 _record_conversation_trust; :1248-1286 _observe_conversation_corrections
  :1573 _roster_callsigns; :1620-1628 turn mode; :1689-1705 reactivity, selection, _callsign_to_agent
  :1715-1718 broadcast_mode; :1745-1750 hand-off; :1760-1771 budget; :1802-1806 broadcast_spoke, rounds
src/probos/cognitive/conversation_trust.py
  :19 import re; :23 import extract_directed_callsign; :105 _CORRECTION_CUE_RE; :150-172 detector loop
src/probos/cognitive/source_governance.py
  :19-24 imports, logger; :393 import re as _re; :549-582 aliases, watch sections; :600-602 _AGENT_INDICATORS
  :617-620 parse_anchor_query(query, known_callsigns: list[str] | None = None); :707-729 @ scan, indicator pass
src/probos/config_models/experience.py
  :443 GroupChatConfig; :452-455 convergence (min_messages 4); :483 conversation_trust_enabled False
  :493 conversation_trust_correction_observe_enabled False; :512 agent_reactivity_enabled False
  :521 agent_next_speaker_selection_enabled False; :531 max_address_extensions 1; :574 turn_mode_policy_enabled False
config/system.yaml
  :2485 group_chat:; :2493 agent_reactivity_enabled: true; :2509 agent_next_speaker_selection_enabled: true
  :2537 broadcast_terminator_enabled: true; :2552 conversation_trust_enabled: true; :2553 desktop: (section ends)
src/probos/cognitive/cognitive_agent.py :11934-11938 _try_anchor_recall call; :12709-12720 known_callsigns, parse_anchor_query
src/probos/proactive.py :2093 query; :2098-2106 known_callsigns, parse_anchor_query
src/probos/cognitive/episodic.py :5262-5263 conditions.append({"anchor_trigger_agent": trigger_agent})
src/probos/cognitive/chat_facilitator.py :330 tiebreak; :354-371 facilitate (mentioned kept; cap on others)
src/probos/crew_utils.py :58-66 _WARD_ROOM_CREW holds training_officer, diagnostician, operations_officer, architect
tests/test_ad951_next_speaker_selection.py :41 _FakeAgent; :46 _FakeRegistry; :54-59 _FakeCallsigns (get_callsign only); :85-103 _build_env
tests/test_bf1057_s2a_captain_entry_points.py :48 _CREW; :53 _NAMED_FIRST; :55 _EMPTY; :207 _OnDuty; :214 _registry
tests/test_ad958c_peer_correction.py :47 reply dict shape {"agent_id", "callsign", "text"}
pyproject.toml :181 asyncio_mode = "auto"; no [tool.ruff] section (ruff defaults)
git ls-files --eol: the five source files, PROGRESS.md, DECISIONS.md are i/lf w/crlf
scripts/ad_ceiling.py: CEILING AD-1431 (GitHub issue titles), NEXT AD-1432 (not used)
```

## 11. Absence Verified (2026-12-13)

```
CLAIM: the only callers of the two hand-off parsers are thread_fanout :1624, :1748, conversation_trust :158 and
       extract_handoff_callsign's own case 1
RUN:   Grep extract_directed_callsign|extract_handoff_callsign src/ (content)
FOUND: crew_profile.py:965, :971 (docstring), :1006, :1010/:1017 (docstring), :1040; thread_fanout.py:58-59 (import),
       :1624, :1699/:1736 (comments), :1748; conversation_trust.py:23 (import), :142 (docstring), :158
HOLDS: yes

A2
CLAIM: no tracked yaml sets turn_mode_policy_enabled or conversation_trust_correction_observe_enabled
RUN:   Grep conversation_trust_correction_observe_enabled|turn_mode_policy_enabled|max_address_extensions
       over src/probos/config_models/experience.py and config/**/*.yaml
FOUND: experience.py:493, :531, :565 (comment), :574 only
HOLDS: yes (both stay False on the vessel unless the Captain's local config sets them; not read)

A3
CLAIM: no source-scan test pins a changed line, and the test files naming a changed reader are those in section 5
RUN:   Grep 'extract_handoff_callsign\(r\.get|re\.findall\(r"@|extract_directed_callsign\(captain_body|
       extract_directed_callsign\(text\)|_at_mention = ' tests/
FOUND: test_bf619_handoff_callsign.py:41, test_bf635_handoff_window.py:32, :60 (calls with no vocabulary, unchanged)
RUN:   Grep (count) extract_directed_callsign|extract_handoff_callsign|detect_conversation_corrections|
       parse_anchor_query|_assemble_speaker_signals tests/
FOUND: ad570c 19, ad915 6, ad933 4, ad951 16, ad958c 15, ad958 4, bf147 5, bf619 21, bf635 17, bf984 2
RUN:   Grep thread_fanout\.py|conversation_trust\.py|source_governance\.py tests/
FOUND: seam and census entries for _fan_one_round, _send_one, _dispatch_intent (ad1343 fixture, ad1156, ad1248,
       ad1346, ad1378, ad933, bf791, bf868, storage_gate); none for a function this slice edits
HOLDS: yes

A4
CLAIM: address_pattern and the new test file do not exist yet
RUN:   Grep address_pattern|test_bf1057_s2b (files, excluding prompts/)
FOUND: nothing
HOLDS: yes

A5
CLAIM: parse_anchor_query has two callers
RUN:   Grep 'parse_anchor_query\(' src/probos
FOUND: cognitive_agent.py:12720, proactive.py:2106 (and the definition source_governance.py:617)
HOLDS: yes

A6
CLAIM: no existing fan-out test's stand-in registry carries a multi-word or apostrophe callsign
RUN:   Grep O'Brien|Number One|known_callsigns|callsign_registry|"callsign" over test_ad951, ad958c, ad915, ad933, bf984
FOUND: _FakeCallsigns over {"scout": "Scout", "diagnostician": "Bones", "counselor": "Ops"} (ad951 :107-111),
       {t: t.title()} (ad958c :240), {"counselor": "Troi", "scout": "Scout"}, {"scout": "Scout"}, {"doctor": "Bones"}
       (ad915 :332-383), "Yeo" (ad933 :1608); parse_anchor_query(_ASK, known_callsigns=[]) (bf984 :389)
HOLDS: yes, so their readings are the single-word ones, unchanged by D2's fallback
```

## 12. Check again at build time

On the batch head at build time: every SEARCH block occurs exactly once in its file. Re-run A1 (a new caller of a hand-off parser needs D4's vocabulary decision), A2 (a yaml that turns on a dormant flag changes D1's vessel column) and A4.

## 13. Prior Art and Blind Spots

**Internal prior work:**
- Slice 2a (D1-D3): **adopted** as the mention grammar; `address_pattern` sits beside it and the `@` branch is that grammar.
- AD-951 (`extract_directed_callsign`), BF-619 and BF-635 (`extract_handoff_callsign`): **kept**, the four cases, their order and the comma or colon discriminator unchanged; a known name is one token in each.
- AD-963b (turn mode), AD-958c (correction observer), AD-570c (anchor query): **kept**; each passes a vocabulary it already holds.

**External prior art:** skipped. Addressee detection in multi-party chat is a research topic, but here the roster is known exactly and the rule is a spelling match; ProbOS plumbing. `docs/research/reference-projects.md` not consulted (a BF slice, not a design AD).

**Blind spots:**
1. **A Captain's bare vocative does not bring that member into round 0** (`O'Brien, what do you think?` with no `@`): only `@` mentions are hard-included. Pre-existing for every name; F3 shows the turn is directed while another member speaks. Follow-up F1.
2. **A leading false vocative still wins** (`Well, O'Brien, your read?` gives `well`, matched to no one): pre-existing for single-word names (AD-961's note at `thread_fanout.py:1697-1700`). Considered, deferred.
3. **Callsigns holding `.`, `!` or `?`** are cut by the hand-off's sentence split (N4). A profile YAML can carry one; none does.
4. **Case-sensitive vocatives miss a lower-case address** (`number one, status?`): the price of keeping `Number one priority` unaddressed. `@number one` still reads.
5. **Quoted speech is not an address** (`"O'Brien, stop," she said.`), as before for single-word names.
6. **Who answers an addressed member's turn belongs to the scheduler, not to this slice.** (Added in review round 1, widened in round 2, rewritten at the round-three brake.) The slice puts a whole name in the `addressed` and mention sets. Whether that member then speaks follows the unchanged eligibility in D1's paragraph "Who takes the next turn (unchanged, not claimed)", and those rules can leave an addressed member out. For example, in a room of five the Captain's `@O'Brien @Tucker` spends O'Brien's turn before Tucker hands off to him. Pre-existing, the same for every callsign. N5; follow-up F4.

## 14. Rollout

**Commits:** one commit with the source blocks and the new test file, then the trackers (or both in one). PROGRESS.md entry directly under `# ProbOS Progress`, above slice 2a's; DECISIONS.md entry directly under the `## Era V` heading (Civilization, Phases 31-36), above slice 2a's. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check` and commit what the generator writes. Stage explicit paths only. Commit subject form: `#2142 slice 2b: ...` (no AD- or BF- token in the subject).

PROGRESS.md entry:
```
**BF-1057 (2026-12-13), #2142 slice 2b -- an agent's "... O'Brien, your read?" now addresses O'Brien, and the Captain's "@O'Brien @Tucker" brings in both.**
- **Cause.** The hand-off parsers in `crew_profile.py` and the group chat's mention scan read one word, so a bare `O'Brien,` or `Number One,` gave nothing and `@O'Brien` was cut to `o`: an agent's hand-off to such a member was missed, `@O'Brien @Tucker` brought in only Tucker, a directed Captain turn to one was classed as broadcast, a peer correction addressed to one was not detected, and a memory anchor query read `@O'Brien` as `O`.
- **Change.** D1-D6 of `prompts/bf-1057-slice-2b-handoff-parsers-and-vocatives.md`: `address_pattern` joins `probos/callsign_grammar.py`; a bare name matches a known callsign only as registered, capitalisation included, then the word as before; the two parsers take an optional vocabulary; the group chat passes the room's callsigns for hand-offs and turn mode and the registry's for a turn holding an `@`; the correction detector passes its batch's speaker callsigns; the anchor query passes the callsigns it already has. Without a vocabulary every parser reads as before.
- **Recorded, not done.** A Captain's bare vocative does not bring that member into the first round; a leading false vocative still wins; callsigns holding `.`, `!` or `?`; one duplicated line of name ordering in `callsign_grammar.py`; who takes the turn after a hand-off is the group chat's existing eligibility, unchanged and not promised here (the last round's speakers are excluded, and on a broadcast turn every speaker so far; a room of 2-4 under the tracked scale-aware facilitation is advisory), so it can leave an addressed member out (pre-existing, every callsign, #2143); the vocabulary-read degradation logs at DEBUG (#2143).
- Tests `tests/test_bf1057_s2b_handoff_parsers.py` (17; 73 collected). Contract `prompts/bf-1057-slice-2b-handoff-parsers-and-vocatives.md`.
- **The Captain sees.** After the next restart, in a group chat (agent reactivity and next-speaker selection are on in `config/system.yaml`): an agent's "... O'Brien, your read?" or "what do you think, Number One?" now addresses that member, as a hand-off to a single-word name always did; `@O'Brien @Tucker` and "Status please, @O'Brien and @Tucker" bring in both, past the cap of one where it binds; "Number one priority, ..." still addresses no one. Who answers next follows the group chat's existing rules, unchanged by this slice; in the tests, a gated room of five where the Captain @-names only Tucker, Tucker's hand-off to O'Brien is answered by O'Brien. The turn-mode policy and the correction observer stay off.
```

DECISIONS.md entry:
```
### BF-1057 slice 2b -- the hand-off parsers and vocatives read whole callsigns (2026-12-13, #2142)

- **The rule.** D2-D3 of `prompts/bf-1057-slice-2b-handoff-parsers-and-vocatives.md`: a vocative (a name with no `@`) matches a known callsign only as registered, capitalisation included and not followed by a word character, then the word as before; an `@` name reads by the mention grammar in any case. `address_pattern` in `probos/callsign_grammar.py` holds it; without a vocabulary every pattern is the earlier one.
- **The callers.** D4-D5: the group chat's hand-off and turn-mode reads use the room's callsigns already in hand; its mention scan reads the registry only for a turn holding an `@`, and keeps reading `@word` if that read fails; the correction detector uses its batch's speaker callsigns; the anchor query uses the callsigns its callers already pass.
- **Rejected.** Case-insensitive vocatives (`Number one priority, ...` would address Number One); the registry as the hand-off vocabulary (only the room can take the turn, and its callsigns are in hand); a second pass for known names before the word (one alternation reads the same); rewriting an anchor trigger to the registered spelling (a matching change, not a parsing one).
```

**The PR:** one PR for the batch with slice 2a (the orchestrator's call). Lines for slice 2b: title part `#2142 slice 2b: an agent's "... O'Brien, your read?" addresses O'Brien; the hand-off parsers read whole callsigns`. Body: `Refs #2142`, "What the PR proves", the focused result, the red-first counts, the ruff and pyflakes deltas, the campaign record and the gate receipt. The body and commit text avoid the words the public-text scan rejects.

**What the PR proves:** through `group_chat_fanout` with the real registry over the default crew, where the Captain's turn @-names only Tucker, Tucker's "... O'Brien, your read?" and "What do you think, Number One?" address that member, and that member takes round 1, with scale-aware facilitation off (F1) and under the tracked facilitation values in a gated room of five (F7); the Captain's `@O'Brien @Tucker`, in both orders and after prose, brings in both past the cap of one, and `@Number One` brings in Number One (F2), and so does a room of five under the tracked values (F8); with the turn-mode policy on, "O'Brien, what do you all think ..." is a directed turn (F3); a plain turn leaves the registry unread and a turn with an `@` reads it once (F4); a member called "Number" is not mentioned by `@Number One` (F5); a failed roster read keeps `@Tucker` (F6); a correction addressed to O'Brien or Number One is attributed to that speaker (T1), and none for a name not as registered or not in the batch (T2); an anchor query reads `@O'Brien` and `@Number One` whole (A1); without a vocabulary both parsers equal the earlier bodies on 18 texts and five empty forms (V1, P1); the matrix of section 3 (V2, V3, V5). **What it does not prove:** anything on the running vessel; the correction observer through the fan-out (N2); the address extension past the cap (N3); who takes the turn after a hand-off, beyond F7's case (unchanged scheduler; #2143 F4) (N5).

**Live check (optional; not verified here).** After a restart, open a group chat with Tucker, O'Brien and three more crew members, five in all, and type `@Tucker ask O'Brien for his read on the coolant, by name, at the end of your reply.`
- **No pass or fail.** Record the thread and the time on #2142 for the Architect's triage.
- Whether O'Brien answers depends on the whole of Tucker's reply as well as this slice: one hand-off is read per reply, and a leading vocative wins (`crew_profile.py:1052-1055`, `thread_fanout.py:1762-1764`); a member the reply @-names is hard-included (D1). It also depends on the unchanged eligibility in D1's paragraph.
- The evidence for this slice is F1, F7 and F8.

Who may take the turn follows the unchanged rules in D1's paragraph "Who takes the next turn (unchanged, not claimed)" and #2143 F4.

**What this contract must not claim about the vessel:** any count of hand-offs; anything about `%LOCALAPPDATA%\ProbOS\data` or the Captain's local config, which were not read.

## 15. Follow-ups (not filed)

- F1: decide whether a Captain's leading vocative to a member (`O'Brien, ...`) hard-includes that member in the first round, as `@O'Brien` does.
- F2: decide whether the anchor query writes the trigger in the registered spelling (`@o'brien` to `O'Brien`), and whether its indicator pass (`about O'Brien`) reads whole names.
- F3: fold the name ordering `mention_pattern` and `address_pattern` share into one private helper when `callsign_grammar.py` is next touched.
- F4 (review round 1, F-1, widened in review round 2, R2-1, rewritten at the round-three brake; item text for #2143 below): the cascade's eligibility rules can leave a member addressed by a hand-off out. The item is the one place outside D1 where the full rules and the decision needed are written.
- F5 (review round 1, F-4; item text for #2143 below): the vocabulary-read degradation logs at DEBUG.
- F6 (the round-three brake; item text for #2143 below): the comment above `_GATED_ROOM` in the new test file states the small-room limitation without its premise; P-NEW-1 is frozen, so it is recorded, not edited.

**Item texts for the wave's follow-up issue #2143** (the orchestrator posts them; line numbers are of the slice 2b candidate):

> **Who takes the turn after a hand-off: the cascade's eligibility can leave an addressed member out (P3, pre-existing: the exclusion since AD-935, the broadcast rule since AD-963a, the advisory widening since AD-956; ordinary reach).** Since BF-1057 slice 2b, an agent's hand-off to a whole callsign ("... O'Brien, your read?", "what do you think, Number One?"; AD-951/BF-619) puts that name in the cascade's `addressed` set, and the Captain's `@O'Brien` puts that member in the mention set. Whether the addressed member then answers is decided by `group_chat_fanout` (`routers/thread_fanout.py`) by the rules below, unchanged and the same for every callsign (line numbers of the slice 2b candidate). (a) Each round drops the last round's speakers from the candidate pool before the facilitator runs (`spoke_ids` `:1742`, `exclude_ids=_exclude` `:1796`, the pool `:563`); a member who declined did not speak and stays eligible. (b) On a broadcast turn (`broadcast_terminator_enabled: true`, `config/system.yaml:2537`) everyone who has spoken in the exchange is excluded (`broadcast_spoke`, `:1735-1737`, `:1817`). (c) Under the tracked `scale_aware_facilitation_enabled: true`, `facilitation_gate_threshold: 5` and `force_facilitation_min: 0` (`system.yaml:2543-2545`), a room of 2-4 is advisory (`facilitation_mode`, `cognitive/chat_facilitator.py:167-193`; `_speakers_override = 0`, `:1663`), so every member may answer round 0; a gated room of five or more caps the non-mentioned speakers at one (`max_speakers_per_turn: 1`, `system.yaml:2503`). (d) A round with no reply ends the exchange, including a round whose pool the exclusion emptied (`:1812-1813`). (e) The discussion round cap `max_agent_rounds` and AD-961's extension budget apply (`:1777-1785`). The slice 2b reviewers ran these under `load_config()` with scripted replies. Four crew all answered round 0; round 1's pool was empty and no one answered. In a room of four where O'Brien declined round 0, he was eligible in round 1 and answered. In a room of five, the Captain's `@O'Brien @Tucker ...` brought both into round 0; Tucker handed off to O'Brien, round 1 excluded both, and Bones answered. On a broadcast turn, O'Brien spoke in round 0 and Tucker handed off to him in round 1; round 2 excluded both, and Bones answered. The hand-off reaches its member in a gated room of five when the Captain's turn @-names only the agent who hands off (BF-1057 slice 2b, test F7). Decision needed: may a member addressed by a hand-off answer the next round although the exclusion would drop that member (one bounded reply, still under `max_agent_rounds` and AD-961's extension budget, and whether a broadcast turn keeps its every-member-once rule), or is the exclusion accepted as it stands? Note: AD-956's threshold is described as ratified (`chat_facilitator.py:180`); a change to the advisory widening itself, rather than to the exclusion of an addressed member, may need the Captain.

> **Vocabulary-read degradation logs at DEBUG (P3, injected-only, not a regression).** `_assemble_speaker_signals` (`routers/thread_fanout.py:250` on the slice 2b candidate) catches a failed roster read (missing registry, a stand-in without `all_callsigns`, a raising read) with `logger.debug("BF-1057: callsign vocabulary unavailable; reading @word mentions", exc_info=True)` and keeps reading `@word` mentions, so a multi-word or apostrophe callsign is missed while single-word names still work. Its neighbour, AD-915's `logger.debug("AD-915: mention parse failed", exc_info=True)` (`:258`), and the other AD-915 resolve failures in the same function (`:282`, `:294`, `:302`) log at DEBUG too. Decision needed: raise the BF-1057 line to `logger.warning` (Tier-2 log-and-degrade with a visible degradation), alone or together with the AD-915 lines of the same function. Reached only by an injected failure; no production path is known to raise it.

> **A test comment states the small-room limitation without its premise (P3, comment only).** The comment above `_GATED_ROOM` in `tests/test_bf1057_s2b_handoff_parsers.py` (`:312-316`) says that in a room of 2-4 under the tracked facilitation values the next round has no one left for a hand-off. That holds only when every member answered round 0; a member who declined stays eligible (see the item above). Correct the comment when the test module is next touched.

## Revision (2026-12-13, build time, by the orchestrator: corrections before the build; no design change)

Measured by the orchestrator on 2026-12-13. The oracle applies section 6 to the slice 2a head (the scratch commit `73a598e90` named above: main `b5cfc9a7` plus slice 2a's emit as it stood before slice 2a's own build-time revision, which changes slice 2a's new test file only) as 15 edits and one new file; every SEARCH block occurs exactly once. Slice 2b is built on top of slice 2a's stack and gated with it as one batch, so its base at build time is slice 2a's head.

1. **Ruff (Acceptance 4; P-NEW-1).** `uvx ruff check --no-cache --output-format concise` on the five edited source files reports 44 diagnostics at the slice 2a head and 44 after the change, the same rules at the same counts (BLE001 6, F821 1, FURB167 13, I001 4, S110 2, TRY004 4, UP017 2, UP037 12). The draft's new test file reported 1, which Acceptance 4 forbids: I001, the `tests.test_ad951_next_speaker_selection` and `tests.test_bf1057_s2a_captain_entry_points` imports are longer than the line limit. P-NEW-1 is corrected: both imports are wrapped one name to a line. The oracle's emit differs from the draft's in this one file only (361 lines); with the change the new test file reports 0 under ruff and under pyflakes.
2. **Pyflakes (Acceptance 5).** 1 finding at the slice 2a head and 1 after, the same one: `undefined name 'CognitiveArchitectureManifest'` in `source_governance.py` (an annotation that exists at the head; its line moves from 865 to 869 with the added import and comment). The new files report none.
3. **Architecture (Acceptance 6).** `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` on the head.
4. **Red-first (Acceptance 3), run.** The new file against the slice 2a head's `src/` (a scratch checkout holding slice 2a's emit and the new file): 63 failed, 6 passed of 69, exactly the counts the contract derived. F1's O'Brien case fails with `assert ['tucker1', 'bones1'] == ['tucker1', 'obrien1']` (round 1 went to the default pick, Bones, not to the member Tucker addressed).
5. **The focused command (section 5)**, 22 files, `-n 0`, on a scratch checkout holding both emits: 575 passed in 55.3 s. The fan-out speaker orders of F1 to F3, which the draft derived by reading, all hold.
6. **The mutation campaign (Acceptance 7), run** on a scratch checkout holding both emits, with the new file (the one file that holds every named killer) for each mutant; the unmutated control: 69 passed. M1-M32 are all killed, every named kill test failing; SV1 is the one survivor by design.

**Unchanged:** D1-D6, every `src/` block, the other blocks of section 6, the tests' cases and counts (15 functions, 69 collected), the focused command, the mutation table and the acceptance criteria apart from the numbers above.

## Revision (2026-12-14, review round 1: NOT READY, F-1 to F-3; F-4 recorded)

By `claude-architect`, after the Diff Reviewer's round 1 (GPT-6.1 Sol, slice 2b's delta over slice 2a). **No `src/` block changed** (P-GRM-1, P-CRW-1..7, P-FAN-1..4, P-TRU-1, P-SRC-1/2 are byte for byte as in round 0). The repair is in P-NEW-1, the prose and the records. This block supersedes the counts in the orchestrator's block above (15/69, 63/6, M1-M32, SV1), which stays as the record of round 0.

1. **F-1 (P2 for the over-claim, P3 for the behaviour; ordinary reach; not a regression).** The rollout, the live check and its oracle promised the next turn in any group chat. Under the tracked `scale_aware_facilitation_enabled: true`, `facilitation_gate_threshold: 5`, a room of 2-4 is advisory, every member may answer round 0, and the cascade's next round excludes them, so a hand-off finds no one left; the indexed scheduler does the same for every callsign (the reviewer ran four crew under `load_config()`). F1-F3 never met it because they run scale-aware facilitation at its default, off. **Change (option A):** (a) every claim qualified to a room of five or more, with what a room of 2-4 does: D1 (the vessel column of two rows and a room-size note), section 1's first bullet, the title, the test module's docstring, the PROGRESS headline, "Recorded, not done" and "The Captain sees", the PR title part, "What the PR proves / does not prove", the live check (five participants; inconclusive outcomes named, a room of 2-4 named invalid), blind spot 6, section 8, N5. (b) P-NEW-1 gains F7 (2 cases) and F8 (2 cases) in a room of five (`troi1`, counselor, Troi) under the mirrored tracked values, with a premise assertion that the room is gated; F1's docstring says it runs the default. (c) Follow-up F4 and its #2143 text (section 15). **Not done:** a four-person test pinning the limitation (it would pin today's behaviour as the contract and have to be deleted when F4 is decided; N5 records it instead); reading `config/system.yaml` in a test (the values are mirrored, as the rest of the file mirrors config). **Option B** (letting an addressed member past the exclusion, or narrowing the advisory widening) is outside this slice's objective: it changes who speaks in every small room, for every callsign, and the widening rests on AD-956's threshold described as ratified (`chat_facilitator.py:180`). It goes to F4's decision.
2. **F-2 (P3, evidence record).** SV1 is not a survivor: with an empty suffix the word-first order reads `Number One` as `Number`, and V5's `read(("Number", "Number One"), "Number One")` kills it (the reviewer: `assert 'Number' == 'Number One'`). **Change:** SV1 becomes mutant M33 in section 7, its equivalence stated only for the parsers' suffixes; "No mutant survives"; acceptance 7 reads M1-M33; V5's line carries a comment naming M7 and M33.
3. **F-3 (P3, tracker text).** Section 14's Cause said `O'Brien,` gave `O`. The old `(\w+)\s*[,:]` gives nothing for a bare `O'Brien, ...` (`O` then `'` fails the suffix) and `@(\w+)\b` gives `o` for `@O'Brien`. **Change:** the Cause line now reads "a bare `O'Brien,` or `Number One,` gave nothing and `@O'Brien` was cut to `o`". **Sweep:** section 1's table and bullets, D2-D5, the design verdict ("read "o" or nothing"), blind spot 2 (`Well, O'Brien, ...` gives `well`), A1/P1 (`trigger_agent` `O`, case kept) and the orchestrator's block (F1 at the head gives Bones) state old results that match section 1's table; nothing else changed.
4. **F-4 (P3, injected-only, not a regression).** The vocabulary-read degradation logs at DEBUG (`thread_fanout.py:250` on the candidate), as its AD-915 neighbours do (`:258`). Recorded, not repaired, per the convergence rule; follow-up F5 and its #2143 text (section 15); section 8 names it.

**Numbers that move:** 17 functions, 73 collected (header, section 5, acceptance 2, PROGRESS). Red-first against the slice 2a head: 67 failed, 6 passed of 73; the four new cases fail (F7 with `["tucker1", "bones1"]`, F8 with `["tucker1"]`), derived by reading. Mutation table: M33 added; M29 adds F8 `after-prose`, M31 adds F7 as killers. The focused command's file list is unchanged.

**Verified (2026-12-14, on the slice 2a head in this worktree unless noted):**

```
grep -n "scale_aware_facilitation_enabled\|facilitation_gate_threshold\|max_speakers_per_turn" config/system.yaml
  2503:  max_speakers_per_turn: 1
  2543:  scale_aware_facilitation_enabled: true
  2544:  facilitation_gate_threshold: 5
grep -n "scale_aware_facilitation_enabled\|facilitation_gate_threshold\|force_facilitation_min" src/probos/config_models/experience.py
  590:    scale_aware_facilitation_enabled: bool = False
  591:    facilitation_gate_threshold: int = Field(default=5, ge=2)
  592:    force_facilitation_min: int = Field(default=0, ge=0)          (all in class GroupChatConfig, :443)
grep -n "def facilitation_mode\|if count >= int(threshold)" src/probos/cognitive/chat_facilitator.py
  167:def facilitation_mode(
  189:    if count >= int(threshold):            (190: return "gating"; 193: return "advisory")
  368-370: the cap bounds non-mentioned speakers: remaining = max(0, self._max_speakers - len(mentioned))
grep -n "_speakers_override\|spoke_ids = \|_exclude = \|exclude_ids=_exclude\|candidate_pool = " src/probos/routers/thread_fanout.py
  552:    candidate_pool = [a for a in candidate_ids if a not in exclude_ids]
  1650-1651:  if _mode == "advisory": _speakers_override = 0
  1730:            spoke_ids = {r["agent_id"] for r in last if r.get("agent_id")}
  1777:            _exclude = broadcast_spoke if broadcast_mode else spoke_ids
  1782:                    exclude_ids=_exclude,
grep -n "^callsign:" config/standing_orders/crew_profiles/counselor.yaml
  2:callsign: "Troi"
grep -n "counselor" src/probos/crew_utils.py
  59:    "architect", "scout", "counselor",     (_WARD_ROOM_CREW, :58)
grep -n "logger.debug" D:/ProbOS-worktrees/s2b-r1/src/probos/routers/thread_fanout.py   (the candidate)
  250:            logger.debug("BF-1057: callsign vocabulary unavailable; reading @word mentions", exc_info=True)
  258:        logger.debug("AD-915: mention parse failed", exc_info=True)
```

**Wanted from the orchestrator (not run here):** the oracle (each SEARCH once; the new file byte for byte); the new file (73 passed); the red-first (67 failed, 6 passed; F7 and F8 fail as stated); `uvx ruff` and `uvx pyflakes` on the new file (0 each); the static chain (unchanged `src/`, so acceptance 4-6 carry from round 0); the campaign M1-M33 against the new file, M33 as the former SV1.

## Revision (2026-12-14, review round 2: NOT READY, R2-1)

By `claude-architect`, after the Diff Reviewer's round 2 (GPT-6.1 Sol, a delta review of the round-1 block). **Prose only:** no `src/` block, no line of P-NEW-1 (code, docstrings or comments), no table, count (17 functions, 73 collected, red-first 67 failed and 6 passed, M1-M33) or the focused command changed. The blocks above stay as the record of their rounds.

**R2-1 (P2, ordinary reach, not a regression).** Round 1 qualified the hand-off promise to a room of five or more, but the precondition is the recipient's previous round, not the room: the next round excludes the last round's speakers in every room (`thread_fanout.py:1730`, `:1777`, `:1782` on this head; `:1742` [was `:1739`, corrected at the round-three brake, R3-4], `:1791`, `:1796` on the candidate), and every speaker so far on a broadcast turn (`:1723-1725`). The reviewer ran five crew under `load_config()`: the Captain's `@O'Brien @Tucker` brought both into round 0, Tucker handed off to O'Brien, round 1 excluded both and Bones answered. **Change (option A, as round 1):** every "gives that member the next turn" promise now reads "in a group chat of five or more, when that member did not speak in the round before", and the Captain's multi-mention is named as a case that spends the recipient's turn. Moved: D1 (a new note on the recipient's previous round after the room-size note; "A Captain sees"); section 5's prose (F1 and F7 send `@Tucker kick us off`); section 7 N6 (new, not pinned); section 8 (the exclusion in every room); blind spot 6 (the wider cause); section 14 (the PROGRESS headline, "Recorded, not done", "The Captain sees", "What the PR proves / does not prove", the live check: the message @-names only Tucker, his reply is the first and only answer, and naming O'Brien too spends his turn, inconclusive); section 15 (F4's line and its #2143 item, rewritten). **Not changed:** D1's table row (it points to the notes below it), section 5's F1/F7 rows and the test names and docstrings (their scenarios meet the precondition: the Captain names only Tucker), section 1's bullets (they state the old loss, which holds), the DECISIONS entry and the PR title part (they claim the parse, not the turn), the Cause line. **Not done:** a test pinning the exclusion (it would pin today's behaviour as the contract; N6 records it); option B (an addressed member past the exclusion) stays with F4's decision.

**Verified (2026-12-14, this worktree's head):**

```
grep -n "spoke_ids = |_exclude = broadcast_spoke|exclude_ids=_exclude" src/probos/routers/thread_fanout.py
  1730:            spoke_ids = {r["agent_id"] for r in last if r.get("agent_id")}
  1777:            _exclude = broadcast_spoke if broadcast_mode else spoke_ids
  1782:                    exclude_ids=_exclude,
read src/probos/routers/thread_fanout.py:1715-1725
  1715-1718: broadcast_mode = broadcast_terminator_enabled and (turn_mode == "broadcast" if policy_on else classify_broadcast(captain_body))
  1723-1725: broadcast_spoke seeded with round 0's speakers when broadcast_mode (cumulative)
grep -n "broadcast_terminator_enabled" config/system.yaml
  2537:  broadcast_terminator_enabled: true
```

The candidate's line numbers (`:1742` [was `:1739`, corrected at the round-three brake, R3-4], `:1791`, `:1796`) are the orchestrator's, read on the slice 2b candidate; not re-read here.

## Revision (2026-12-14, review round 3: NOT READY, R3-1 to R3-4; the redesign decided at the round-three brake)

By `claude-architect`, after the Diff Reviewer's round 3 (GPT-6.1 Sol) and the Architect's round-three brake decision (`Design: suspect`, **redesign**, prose only, same contract). This is the contract's first redesign. It reverses no Captain decision.

**The choice re-decided.** Through round 2 the slice promised who takes the next turn: "that member gets the next turn", qualified first by room size and then by the recipient's previous round. Each review found one more scheduler condition the promise had missed, so the promise could not be stated correctly. The slice now claims only recognition: the group chat recognises a whole callsign as addressed. A hand-off puts `o'brien` / `number one` in the cascade's `addressed` set. The Captain's `@O'Brien` / `@Number One` puts that member in the mention set, past the cap of one. Who then answers is decided by the cascade's existing, unchanged eligibility. That eligibility is described once (D1's paragraph "Who takes the next turn (unchanged, not claimed)", repeated in the #2143 F4 item) and is never promised. F7 is kept as the one positive example and F8 as the proof for bringing in both.

**Finding by finding.**
- **R3-1** (broadcast excludes every prior speaker): removed by construction. No promise depends on the scheduler. The broadcast rule is now one of the facts in D1's paragraph and in item (b) of F4.
- **R3-2** (an advisory room does not always empty the pool): removed by construction. D1's paragraph says a member who declined stays eligible. The table row of D1 and the frozen P-NEW-1 comment both state the limitation without the premise. Neither is edited: the paragraph supersedes both, and the follow-up text records the comment as F6.
- **R3-3** (the exclusion does not guarantee another member's reply): removed. Section 8's "still goes to another member" is gone, and D1's paragraph and F4 (d) state that a round with no reply ends the exchange.
- **R3-4** (wrong cite): corrected. In the round-2 block the candidate's `spoke_ids` now reads `:1742`, with an inline marker `[was :1739 ...]`, in its R2-1 line and its closing note. Those two cites are the only lines of an earlier block that changed.

**Regions changed** (line numbers of this file after the change):
- Header `:4` (provenance note).
- D1 `:64-81`: the round-1 room-size note and the round-2 recipient's-previous-round note are merged into one paragraph, "Who takes the next turn (unchanged, not claimed)". It adds the declined-member, emptied-pool, round-cap and AD-961 facts and the four runs from the reviewers. "A Captain sees" is rewritten as a recognition claim with F7 as its example.
- Section 5 prose `:131`: a reference changed to point at the new paragraph.
- Section 7 `:1049`: N5 and N6 are folded into one N5.
- Section 8 `:1058`: rewritten. The false "still goes to another member" (R3-3) is removed.
- Blind spot 6 `:1197`.
- Section 14: the PROGRESS headline `:1205` (now the brake's wording), "Recorded, not done" `:1208`, "The Captain sees" `:1210`, "What the PR proves / does not prove" `:1224`, and the live check `:1226-1231`. The live check is now pass / fail / every other outcome inconclusive, with the same message and the same five crew.
- Section 15: F4 `:1240` rewritten; F6 `:1242` added; the #2143 F4 item `:1246` rewritten as the one place outside D1 where the full rules and the decision live; the F6 item `:1250` added.
- Round-2 block: `:1312` and `:1328` (R3-4).

**Searched, not changed:**
- Section 2 `:46`, "only a room member can take the next turn": a reason for rejecting a design, not a promise.
- Section 1 `:29`, "the next round goes to the default pick": what happened before this slice. F1 and F7 show it at the head.
- D1's table rows `:56` and `:58` ("a hand-off finds no one"): table rows are frozen by this call; the new paragraph supersedes them.
- Section 5's F1 and F7 rows, and the test names and docstrings: these are scenarios the tests run, inside frozen text.
- Section 6 `:492`, "hand the turn": a comment inside P-FAN-4's REPLACE block. It is frozen code, so it stays as written. D1's paragraph states what the slice actually does there (it addresses the member; it does not hand over the turn).
- The PR title part: it already claims "addresses O'Brien".
- The DECISIONS entry: it claims the parse, not the turn.
- The earlier Revision blocks, apart from R3-4's two cites.

**Unchanged:**
- Every SEARCH/REPLACE block, and every line of P-NEW-1: code, docstrings and the comment above `_GATED_ROOM`.
- Every table row.
- Every count: 17 functions, 73 collected; red-first 67 failed and 6 passed; M1-M33.
- The mutation table, the focused command and the acceptance criteria.

The six emitted files must equal round 2's byte for byte.

**Verified (2026-12-14):** head = this worktree, `73a598e90`; candidate = `D:/ProbOS-worktrees/s2b-r1`, which holds the P-FAN-4 comment at `:1760`.

```
grep -n "spoke_ids = |broadcast_spoke|_exclude = |exclude_ids=_exclude|candidate_pool = |rounds_done = 0|_speakers_override = 0" src/probos/routers/thread_fanout.py   (head)
  552 candidate_pool; 1651 _speakers_override = 0; 1723 broadcast_spoke seeded; 1727 rounds_done = 0; 1730 spoke_ids;
  1761 len(broadcast_spoke) >= len(agent_ids); 1777 _exclude; 1782 exclude_ids=_exclude; 1803 broadcast_spoke |=
read head :1729-1804: 1731-1732 no speakers -> break; 1763-1771 round cap and AD-961 extension; 1798-1799 no reply -> break
same grep on the candidate
  563 candidate_pool; 1663 _speakers_override = 0; 1735 broadcast_spoke; 1739 rounds_done = 0; 1742 spoke_ids;
  1775 broadcast end; 1777 elif rounds_done >= max_rounds; 1791 _exclude; 1796 exclude_ids=_exclude;
  1813 break (no reply); 1817 broadcast_spoke |=
read head :272-276: addressed or mentioned counts as mentioned (kept past the cap)
grep -n "ratified|remaining = max(0, self._max_speakers" src/probos/cognitive/chat_facilitator.py
  180 ratified threshold; 369 remaining = max(0, self._max_speakers - len(mentioned))
P-NEW-1's first code line is this file's :585 [was :572, corrected by the orchestrator at build time] = test-file line 1: the _GATED_ROOM comment is test-file :312-316; F7 def :333; F8 def :350
```

The candidate test file in `s2b-r1` holds no `_GATED_ROOM`: it is the round-1 checkout, older than F7 and F8. The test-file lines above are derived from P-NEW-1's position in this file and match the round-3 review (`:315`) and the brake (`:333`, `:350`).

## Revision (2026-12-14, build time, before the round-four review)

By the orchestrator, after laying the redesigned contract as the stack's prompt commit and reading its cites and its table against the candidate. No `src/` block, no line of P-NEW-1, no count and no test changed; each edit stays inside one line, so the line numbers of the block above are unchanged.

- **D1's hand-off row (`:58`).** Its last cell still said "live in a room of five or more (gated); in a room of 2-4 a hand-off finds no one": the room-size choice the redesign replaced. The block above left it and said the paragraph supersedes it; a contract should not keep a statement it calls too broad. The cell now reads "live: puts a whole callsign in the cascade's `addressed` set in every group chat; who then answers follows the unchanged rules in the paragraph below the table". The paragraph's closing note (`:79`) is reworded to match: it replaces round 1's statement, which the row carried until this revision, and still names the P-NEW-1 comment (F6).
- **`facilitation_mode` (`:67`, `:1246` (c)).** "Returns `gating` iff the room has at least the threshold" ignored `force_facilitation_min`: the function's own docstring (`chat_facilitator.py:183-185`) also returns `gating` for a room of at least `force_facilitation_min` when that is above 0. It is 0 in the tracked file (`config/system.yaml:2545`). `:67` now says so, and (c) of the #2143 item names `force_facilitation_min: 0` among the tracked values (`system.yaml:2543-2545`).
- **The head label (`:64`).** "This head (`73a598e90`)" named the Architect's scratch checkout (main plus the slice 2a emit; it is in no pushed history). `git diff` over the files the paragraph cites (`routers/thread_fanout.py`, `cognitive/chat_facilitator.py`, `config/system.yaml`, `config_models/experience.py`, `crew_utils.py`, `counselor.yaml`) between that commit and slice 2a's head is empty, so the lines are the same; the paragraph now names slice 2a's head (this stack's parent), and the candidate as this stack's head. The `Verified` block above stays as the Architect's record of what it read.
- **A cite in the `Verified` block.** "P-NEW-1 opens at this file's `:572`" is `:585` (the first line of the test module after the fence at `:584`; `:572` is a comment inside P-SRC-2's REPLACE block). The derived test-file lines, `:312-316`, `:333` and `:350`, were right and are checked on the candidate's test file; the marker `[was :572, ...]` is inline.
- **Read and left unchanged (all verified on the candidate or on slice 2a's head):** every line cite of D1's paragraph and of the #2143 F4 and F6 items (head: `:552`, `:1643-1651`, `:1690`, `:1715-1725`, `:1730-1732`, `:1745-1750`, `:1761-1771`, `:1777`, `:1782`, `:1798-1799`, `:1803`, `:272-276`; candidate: `:563`, `:1663`, `:1735-1737`, `:1742`, `:1760`, `:1775`, `:1777-1785`, `:1791`, `:1796`, `:1812-1813`, `:1817`; `chat_facilitator.py:167-193`, `:330`, `:363-371`; `experience.py:454`, `:590-591`; `crew_utils.py:58-66`; `system.yaml:2495-2503`, `:2537`, `:2543-2545`; `counselor.yaml:2`), and the self-cites of the block above to this file's own lines.

## Revision (2026-12-14, build time, after review round 4 and the second brake)

By the orchestrator, from the Architect's decision at the second brake (`Design: holds`; continue; bridge session `c9ae1a5c`, read-only) after review round 4 (NOT READY: R4-1 and R4-2, both P3, ordinary reach, neither a regression; the scheduler facts, the citations, F7 and F8, the posting texts and the delta integrity all held). No `src/` block, no line of P-NEW-1, no count and no table total changed. Each edit stays inside the line or lines it names (the live check's three lines stay three), so the line numbers of the blocks above are unchanged.

- **R4-1 (the live check's verdict).** The Pass and Fail bullets (`:1227-1229`) said what O'Brien answering next proves. Whether he answers depends on the whole of Tucker's reply as well as this slice. `extract_handoff_callsign` reads one callsign per reply and a leading vocative wins (`crew_profile.py:1052-1055`), and the fan-out adds only that one (`thread_fanout.py:1762-1764`; lines of this stack's head), so "Bones, check the gauges. O'Brien, your read?" addresses Bones, and "Well, the coolant drifted. O'Brien, your read?" addresses no one (the limit recorded at `:1208`). A member the reply @-names is hard-included beside O'Brien: the reviewer's run, repeated by the orchestrator, gave the replies `tucker1, bones1, obrien1` for the reply "I asked @Bones to check the gauges. O'Brien, your read?" in a gated room of five under the tracked values. The check now has no verdict: it says to record the thread and the time on #2142 for triage, why the outcome depends on the whole reply, and that the evidence for this slice is F1, F7 and F8. `:1231` lost its second sentence (the fail case).
- **R4-2 (D1's first row).** `:56` said a hard-include changes who speaks only where the cap binds. The facilitator keeps a mentioned member past the convergence gate as well (`cognitive/chat_facilitator.py:365-367`, before the cap at `:368-370`), in any room. The cell now says so, and `:64` carries the same clause.
- **`:29` (found at the brake).** "In a room where the cap binds the next round goes to the default pick" is false once the talk has converged: the facilitator then returns only the mentioned list, which is empty there (`chat_facilitator.py:366-367`). The sentence now says "(or, once the talk has converged, to no one)".
- **Searched, not changed (the Architect's search, repeated):** `:81` and the PROGRESS entry's "past the cap of one where it binds" (true: they do not say "only", and a mention also passes the convergence gate, so "brings in both" holds in every room), `:67`, `:131`, `:1246`, the scoped test names and docstrings, the historical blocks, the DECISIONS entry and the three commit messages.
